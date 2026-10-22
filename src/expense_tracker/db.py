"""Database schema, connection management, and CRUD operations."""

import shutil
import sqlite3
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from expense_tracker.models import Expense, ExpenseType, SEED_TYPES


def get_db_path() -> Path:
    """Return the path to the SQLite database file."""
    return Path(__file__).resolve().parent.parent.parent / "data" / "expenses.db"


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Create and return a database connection with proper settings."""
    if db_path is None:
        db_path = get_db_path()
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables, indexes, and seed data."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS expense_types (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_date DATE NOT NULL,
            amount REAL NOT NULL,
            type_id INTEGER NOT NULL REFERENCES expense_types(id),
            frequency TEXT NOT NULL CHECK (frequency IN ('weekly','monthly','quarterly','annually','ongoing')),
            subtype TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_expense_date ON expenses(expense_date);
        CREATE INDEX IF NOT EXISTS idx_type_id ON expenses(type_id);
        CREATE INDEX IF NOT EXISTS idx_frequency ON expenses(frequency);
    """)
    _seed_types(conn)


def _seed_types(conn: sqlite3.Connection) -> None:
    """Insert default expense types if they don't exist."""
    for name in SEED_TYPES:
        conn.execute(
            "INSERT OR IGNORE INTO expense_types (name) VALUES (?)",
            (name,),
        )
    conn.commit()


# --- Expense Types CRUD ---


def get_all_types(conn: sqlite3.Connection) -> list[ExpenseType]:
    """Return all expense types ordered by name."""
    rows = conn.execute(
        "SELECT id, name, description, created_at FROM expense_types ORDER BY name"
    ).fetchall()
    return [ExpenseType(id=r["id"], name=r["name"], description=r["description"],
                        created_at=r["created_at"]) for r in rows]


def insert_type(conn: sqlite3.Connection, name: str, description: str | None = None) -> int:
    """Insert a new expense type. Returns the new ID."""
    with conn:
        cursor = conn.execute(
            "INSERT INTO expense_types (name, description) VALUES (?, ?)",
            (name, description),
        )
        return cursor.lastrowid  # type: ignore[return-value]


def update_type(conn: sqlite3.Connection, type_id: int, name: str, description: str | None = None) -> None:
    """Update an existing expense type."""
    with conn:
        conn.execute(
            "UPDATE expense_types SET name = ?, description = ? WHERE id = ?",
            (name, description, type_id),
        )


def delete_type(conn: sqlite3.Connection, type_id: int) -> None:
    """Delete an expense type. Raises ValueError if it has expenses."""
    count = expense_count_for_type(conn, type_id)
    if count > 0:
        raise ValueError(
            f"Cannot delete type: {count} expense(s) reference it."
        )
    with conn:
        conn.execute("DELETE FROM expense_types WHERE id = ?", (type_id,))


def type_has_expenses(conn: sqlite3.Connection, type_id: int) -> bool:
    """Check if any expenses reference this type."""
    return expense_count_for_type(conn, type_id) > 0


def expense_count_for_type(conn: sqlite3.Connection, type_id: int) -> int:
    """Return the number of expenses referencing this type."""
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM expenses WHERE type_id = ?",
        (type_id,),
    ).fetchone()
    return row["cnt"]


# --- Expenses CRUD ---


def get_recent_expenses(conn: sqlite3.Connection, limit: int = 10) -> list[Expense]:
    """Return the most recent expenses with type names."""
    rows = conn.execute(
        """
        SELECT e.id, e.expense_date, e.amount, e.type_id, e.frequency,
               e.subtype, e.created_at, et.name as type_name
        FROM expenses e
        JOIN expense_types et ON e.type_id = et.id
        ORDER BY e.created_at DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [
        Expense(
            id=r["id"],
            expense_date=r["expense_date"],
            amount=Decimal(str(r["amount"])),
            type_id=r["type_id"],
            frequency=r["frequency"],
            subtype=r["subtype"],
            created_at=r["created_at"],
            type_name=r["type_name"],
        )
        for r in rows
    ]


def insert_expense(conn: sqlite3.Connection, expense: Expense) -> int:
    """Insert a new expense. Returns the new ID."""
    with conn:
        cursor = conn.execute(
            """
            INSERT INTO expenses (expense_date, amount, type_id, frequency, subtype)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                expense.expense_date,
                float(expense.amount),
                expense.type_id,
                expense.frequency,
                expense.subtype,
            ),
        )
        return cursor.lastrowid  # type: ignore[return-value]


def update_expense(conn: sqlite3.Connection, expense: Expense) -> None:
    """Update an existing expense."""
    with conn:
        conn.execute(
            """
            UPDATE expenses
            SET expense_date = ?, amount = ?, type_id = ?, frequency = ?, subtype = ?
            WHERE id = ?
            """,
            (
                expense.expense_date,
                float(expense.amount),
                expense.type_id,
                expense.frequency,
                expense.subtype,
                expense.id,
            ),
        )


def delete_expense(conn: sqlite3.Connection, expense_id: int) -> None:
    """Delete an expense by ID."""
    with conn:
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))


def delete_expenses_by_date_range(conn: sqlite3.Connection, date_from: str, date_to: str) -> int:
    """Delete all expenses within a date range (inclusive). Returns count deleted."""
    with conn:
        cursor = conn.execute(
            "DELETE FROM expenses WHERE expense_date >= ? AND expense_date <= ?",
            (date_from, date_to),
        )
        return cursor.rowcount


def get_distinct_subtypes(conn: sqlite3.Connection) -> list[str]:
    """Return all distinct non-empty subtypes, sorted alphabetically."""
    rows = conn.execute(
        "SELECT DISTINCT subtype FROM expenses WHERE subtype != '' ORDER BY subtype"
    ).fetchall()
    return [r["subtype"] for r in rows]


def find_duplicates(
    conn: sqlite3.Connection,
    expense_date: str,
    amount: Decimal,
    type_id: int,
) -> list[Expense]:
    """Find existing expenses matching date, amount, and type."""
    rows = conn.execute(
        """
        SELECT e.id, e.expense_date, e.amount, e.type_id, e.frequency,
               e.subtype, e.created_at, et.name as type_name
        FROM expenses e
        JOIN expense_types et ON e.type_id = et.id
        WHERE e.expense_date = ? AND e.amount = ? AND e.type_id = ?
        """,
        (expense_date, float(amount), type_id),
    ).fetchall()
    return [
        Expense(
            id=r["id"],
            expense_date=r["expense_date"],
            amount=Decimal(str(r["amount"])),
            type_id=r["type_id"],
            frequency=r["frequency"],
            subtype=r["subtype"],
            created_at=r["created_at"],
            type_name=r["type_name"],
        )
        for r in rows
    ]


# --- Dashboard queries ---


def get_monthly_totals(conn: sqlite3.Connection, months: int = 12) -> list[dict]:
    """Return total spending per month for the last N months."""
    cutoff = (date.today().replace(day=1) - timedelta(days=(months - 1) * 30)).replace(day=1)
    rows = conn.execute(
        """
        SELECT strftime('%Y-%m', expense_date) AS month, SUM(amount) AS total
        FROM expenses
        WHERE expense_date >= ?
        GROUP BY month
        ORDER BY month
        """,
        (cutoff.isoformat(),),
    ).fetchall()
    return [{"month": r["month"], "total": Decimal(str(r["total"]))} for r in rows]


def get_monthly_totals_by_type(conn: sqlite3.Connection, months: int = 12) -> list[dict]:
    """Return spending per month broken down by expense type."""
    cutoff = (date.today().replace(day=1) - timedelta(days=(months - 1) * 30)).replace(day=1)
    rows = conn.execute(
        """
        SELECT strftime('%Y-%m', e.expense_date) AS month,
               et.name AS type_name,
               SUM(e.amount) AS total
        FROM expenses e
        JOIN expense_types et ON e.type_id = et.id
        WHERE e.expense_date >= ?
        GROUP BY month, et.name
        ORDER BY month, et.name
        """,
        (cutoff.isoformat(),),
    ).fetchall()
    return [
        {"month": r["month"], "type": r["type_name"], "total": float(r["total"])}
        for r in rows
    ]


def get_ytd_totals_by_type(conn: sqlite3.Connection, as_of: date | None = None) -> list[dict]:
    """Return year-to-date spending per month broken down by expense type.

    Covers January 1 of as_of's year through the end of as_of's month, so
    future-dated expenses in the current month are included (matching the
    dashboard's current-month total); later months are excluded.
    """
    if as_of is None:
        as_of = date.today()
    if as_of.month == 12:
        next_month = date(as_of.year + 1, 1, 1)
    else:
        next_month = date(as_of.year, as_of.month + 1, 1)
    rows = conn.execute(
        """
        SELECT strftime('%Y-%m', e.expense_date) AS month,
               et.name AS type_name,
               SUM(e.amount) AS total
        FROM expenses e
        JOIN expense_types et ON e.type_id = et.id
        WHERE e.expense_date >= ? AND e.expense_date < ?
        GROUP BY month, et.name
        ORDER BY month, et.name
        """,
        (date(as_of.year, 1, 1).isoformat(), next_month.isoformat()),
    ).fetchall()
    return [
        {"month": r["month"], "type": r["type_name"], "total": float(r["total"])}
        for r in rows
    ]


def get_month_total(conn: sqlite3.Connection, year_month: str) -> Decimal:
    """Return total spending for a given YYYY-MM month string."""
    row = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE strftime('%Y-%m', expense_date) = ?
        """,
        (year_month,),
    ).fetchone()
    return Decimal(str(row["total"]))


def get_month_expense_count(conn: sqlite3.Connection, year_month: str) -> int:
    """Return number of expenses for a given YYYY-MM month string."""
    row = conn.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM expenses
        WHERE strftime('%Y-%m', expense_date) = ?
        """,
        (year_month,),
    ).fetchone()
    return row["cnt"]


def get_daily_average(conn: sqlite3.Connection, days: int = 365,
                      as_of: date | None = None) -> dict:
    """Return average spending per day over the trailing window ending on as_of.

    The window covers the last `days` days (inclusive of as_of), but is shortened
    to start at the earliest recorded expense when less history is available.
    Expenses dated after as_of are excluded.
    """
    if as_of is None:
        as_of = date.today()
    window_start = as_of - timedelta(days=days - 1)
    row = conn.execute(
        "SELECT MIN(expense_date) AS first_date FROM expenses WHERE expense_date <= ?",
        (as_of.isoformat(),),
    ).fetchone()
    if row["first_date"] is None:
        return {"average": Decimal("0"), "days": 0, "start_date": None}
    start = max(window_start, date.fromisoformat(row["first_date"]))
    row = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE expense_date >= ? AND expense_date <= ?
        """,
        (start.isoformat(), as_of.isoformat()),
    ).fetchone()
    day_count = (as_of - start).days + 1
    total = Decimal(str(row["total"]))
    return {"average": total / day_count, "days": day_count, "start_date": start}


def get_top_categories(conn: sqlite3.Connection, year_month: str, limit: int = 5) -> list[dict]:
    """Return top spending categories for a given month."""
    rows = conn.execute(
        """
        SELECT et.name AS type_name, SUM(e.amount) AS total
        FROM expenses e
        JOIN expense_types et ON e.type_id = et.id
        WHERE strftime('%Y-%m', e.expense_date) = ?
        GROUP BY et.name
        ORDER BY total DESC
        LIMIT ?
        """,
        (year_month, limit),
    ).fetchall()
    return [{"type_name": r["type_name"], "total": Decimal(str(r["total"]))} for r in rows]


# --- Backup / Restore ---


def get_backup_dir(db_path: Path | None = None) -> Path:
    """Return the backup directory, creating it if needed."""
    if db_path is None:
        db_path = get_db_path()
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


def create_backup(conn: sqlite3.Connection, db_path: Path | None = None) -> Path:
    """Checkpoint WAL and copy the database to the backup directory."""
    if db_path is None:
        db_path = get_db_path()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    backup_dir = get_backup_dir(db_path)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"expenses_{timestamp}.db"
    shutil.copy2(db_path, backup_path)
    return backup_path


def list_backups(db_path: Path | None = None) -> list[dict]:
    """List existing backups sorted newest-first."""
    if db_path is None:
        db_path = get_db_path()
    backup_dir = db_path.parent / "backups"
    if not backup_dir.exists():
        return []
    backups = []
    for f in sorted(backup_dir.glob("expenses_*.db"), reverse=True):
        stat = f.stat()
        backups.append({
            "filename": f.name,
            "path": f,
            "created": datetime.fromtimestamp(stat.st_mtime),
            "size_mb": stat.st_size / (1024 * 1024),
        })
    return backups


def restore_backup(conn: sqlite3.Connection, backup_path: Path,
                   db_path: Path | None = None) -> None:
    """Restore a backup over the current database."""
    if db_path is None:
        db_path = get_db_path()
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup not found: {backup_path}")
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    shutil.copy2(backup_path, db_path)


def delete_backup(backup_path: Path) -> None:
    """Delete a backup file."""
    if backup_path.exists():
        backup_path.unlink()
