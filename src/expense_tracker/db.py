"""Database schema, connection management, and CRUD operations."""

import sqlite3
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
