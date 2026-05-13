"""Tests for backup and restore functionality."""

import sqlite3
import time
from decimal import Decimal
from pathlib import Path

import pytest

from expense_tracker.db import (
    create_backup,
    delete_backup,
    get_connection,
    init_db,
    insert_expense,
    get_recent_expenses,
    list_backups,
    restore_backup,
)
from expense_tracker.models import Expense


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """Create a real SQLite database in a temp directory."""
    return tmp_path / "data" / "expenses.db"


@pytest.fixture
def real_conn(db_path: Path) -> sqlite3.Connection:
    """Create a real file-backed database connection."""
    conn = get_connection(db_path)
    init_db(conn)
    return conn


def _insert(conn: sqlite3.Connection, amount: str = "10.00") -> None:
    from expense_tracker.db import get_all_types
    types = get_all_types(conn)
    insert_expense(
        conn,
        Expense(id=None, expense_date="2024-01-01", amount=Decimal(amount),
                type_id=types[0].id, frequency="monthly", subtype="Test"),
    )


def test_create_backup(real_conn: sqlite3.Connection, db_path: Path) -> None:
    _insert(real_conn)
    backup_path = create_backup(real_conn, db_path=db_path)
    assert backup_path.exists()
    assert backup_path.name.startswith("expenses_")
    assert backup_path.name.endswith(".db")
    assert backup_path.parent == db_path.parent / "backups"


def test_list_backups_empty(db_path: Path) -> None:
    result = list_backups(db_path=db_path)
    assert result == []


def test_list_backups_ordering(real_conn: sqlite3.Connection, db_path: Path) -> None:
    _insert(real_conn)
    b1 = create_backup(real_conn, db_path=db_path)
    time.sleep(1.1)  # ensure different timestamp
    b2 = create_backup(real_conn, db_path=db_path)

    backups = list_backups(db_path=db_path)
    assert len(backups) == 2
    # Newest first
    assert backups[0]["filename"] == b2.name
    assert backups[1]["filename"] == b1.name


def test_restore_backup(real_conn: sqlite3.Connection, db_path: Path) -> None:
    # Insert data and backup
    _insert(real_conn, "100.00")
    backup_path = create_backup(real_conn, db_path=db_path)

    # Insert more data after backup
    _insert(real_conn, "200.00")
    assert len(get_recent_expenses(real_conn, limit=100)) == 2

    # Restore the backup
    restore_backup(real_conn, backup_path, db_path=db_path)

    # Reconnect to pick up restored data
    real_conn.close()
    restored_conn = get_connection(db_path)
    expenses = get_recent_expenses(restored_conn, limit=100)
    assert len(expenses) == 1
    assert expenses[0].amount == Decimal("100.0")
    restored_conn.close()


def test_restore_nonexistent_backup(real_conn: sqlite3.Connection, db_path: Path) -> None:
    fake_path = db_path.parent / "backups" / "nonexistent.db"
    with pytest.raises(FileNotFoundError):
        restore_backup(real_conn, fake_path, db_path=db_path)


def test_delete_backup(real_conn: sqlite3.Connection, db_path: Path) -> None:
    _insert(real_conn)
    backup_path = create_backup(real_conn, db_path=db_path)
    assert backup_path.exists()
    delete_backup(backup_path)
    assert not backup_path.exists()
