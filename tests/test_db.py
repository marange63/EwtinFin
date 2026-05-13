"""Tests for database schema, seed data, and CRUD operations."""

import sqlite3
from decimal import Decimal

import pytest

from expense_tracker.db import (
    delete_expense,
    delete_expenses_by_date_range,
    delete_type,
    expense_count_for_type,
    find_duplicates,
    get_all_types,
    get_distinct_subtypes,
    get_recent_expenses,
    insert_expense,
    insert_type,
    type_has_expenses,
    update_expense,
    update_type,
)
from expense_tracker.models import Expense, SEED_TYPES


# --- Schema & Seed ---


def test_tables_exist(conn: sqlite3.Connection) -> None:
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    table_names = {r["name"] for r in tables}
    assert "expense_types" in table_names
    assert "expenses" in table_names


def test_indexes_exist(conn: sqlite3.Connection) -> None:
    indexes = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index'"
    ).fetchall()
    index_names = {r["name"] for r in indexes}
    assert "idx_expense_date" in index_names
    assert "idx_type_id" in index_names
    assert "idx_frequency" in index_names


def test_seed_types(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    names = {t.name for t in types}
    assert len(types) == len(SEED_TYPES)
    for seed in SEED_TYPES:
        assert seed in names


# --- Expense Types CRUD ---


def test_insert_type(conn: sqlite3.Connection) -> None:
    new_id = insert_type(conn, "Travel", "Work travel expenses")
    assert new_id is not None
    types = get_all_types(conn)
    names = {t.name for t in types}
    assert "Travel" in names


def test_insert_duplicate_type_fails(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert_type(conn, "Groceries")


def test_update_type(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = next(t for t in types if t.name == "Other")
    update_type(conn, t.id, "Miscellaneous", "Catch-all category")  # type: ignore[arg-type]
    updated = get_all_types(conn)
    misc = next(u for u in updated if u.id == t.id)
    assert misc.name == "Miscellaneous"
    assert misc.description == "Catch-all category"


def test_delete_type_success(conn: sqlite3.Connection) -> None:
    new_id = insert_type(conn, "Temp")
    delete_type(conn, new_id)
    names = {t.name for t in get_all_types(conn)}
    assert "Temp" not in names


def test_delete_type_with_expenses_blocked(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    insert_expense(
        conn,
        Expense(id=None, expense_date="2024-01-01", amount=Decimal("10.00"),
                type_id=t.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
    )
    with pytest.raises(ValueError, match="Cannot delete type"):
        delete_type(conn, t.id)  # type: ignore[arg-type]


def test_type_has_expenses(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    assert not type_has_expenses(conn, t.id)  # type: ignore[arg-type]
    insert_expense(
        conn,
        Expense(id=None, expense_date="2024-01-01", amount=Decimal("5.00"),
                type_id=t.id, frequency="weekly", subtype="General"),  # type: ignore[arg-type]
    )
    assert type_has_expenses(conn, t.id)  # type: ignore[arg-type]


def test_expense_count_for_type(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    assert expense_count_for_type(conn, t.id) == 0  # type: ignore[arg-type]
    for i in range(3):
        insert_expense(
            conn,
            Expense(id=None, expense_date=f"2024-01-0{i+1}", amount=Decimal("10.00"),
                    type_id=t.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
        )
    assert expense_count_for_type(conn, t.id) == 3  # type: ignore[arg-type]


# --- Expenses CRUD ---


def test_insert_expense(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    exp_id = insert_expense(
        conn,
        Expense(id=None, expense_date="2024-06-15", amount=Decimal("42.50"),
                type_id=t.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
    )
    assert exp_id is not None
    recent = get_recent_expenses(conn, limit=1)
    assert len(recent) == 1
    assert recent[0].amount == Decimal("42.5")
    assert recent[0].type_name == t.name
    assert recent[0].subtype == "General"


def test_insert_expense_with_subtype(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    exp_id = insert_expense(
        conn,
        Expense(id=None, expense_date="2024-06-15", amount=Decimal("42.50"),
                type_id=t.id, frequency="monthly", subtype="Whole Foods"),  # type: ignore[arg-type]
    )
    assert exp_id is not None
    recent = get_recent_expenses(conn, limit=1)
    assert recent[0].subtype == "Whole Foods"


def test_insert_expense_negative_amount(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    exp_id = insert_expense(
        conn,
        Expense(id=None, expense_date="2024-01-01", amount=Decimal("-5.00"),
                type_id=types[0].id, frequency="monthly", subtype="Refund"),  # type: ignore[arg-type]
    )
    assert exp_id is not None
    recent = get_recent_expenses(conn, limit=1)
    assert recent[0].amount == Decimal("-5.0")


def test_insert_expense_invalid_frequency_fails(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    with pytest.raises(sqlite3.IntegrityError):
        insert_expense(
            conn,
            Expense(id=None, expense_date="2024-01-01", amount=Decimal("10.00"),
                    type_id=types[0].id, frequency="daily", subtype="X"),  # type: ignore[arg-type]
        )


def test_insert_expense_bad_type_id_fails(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        insert_expense(
            conn,
            Expense(id=None, expense_date="2024-01-01", amount=Decimal("10.00"),
                    type_id=9999, frequency="monthly", subtype="X"),
        )


def test_update_expense(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    exp_id = insert_expense(
        conn,
        Expense(id=None, expense_date="2024-01-01", amount=Decimal("20.00"),
                type_id=t.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
    )
    update_expense(
        conn,
        Expense(id=exp_id, expense_date="2024-02-01", amount=Decimal("25.00"),
                type_id=t.id, frequency="quarterly", subtype="Updated Sub"),  # type: ignore[arg-type]
    )
    recent = get_recent_expenses(conn, limit=1)
    assert recent[0].amount == Decimal("25.0")
    assert recent[0].frequency == "quarterly"
    assert recent[0].subtype == "Updated Sub"


def test_delete_expense(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    exp_id = insert_expense(
        conn,
        Expense(id=None, expense_date="2024-01-01", amount=Decimal("10.00"),
                type_id=types[0].id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
    )
    delete_expense(conn, exp_id)
    assert len(get_recent_expenses(conn)) == 0


def test_get_recent_expenses_limit(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    for i in range(15):
        insert_expense(
            conn,
            Expense(id=None, expense_date=f"2024-01-{i+1:02d}", amount=Decimal("10.00"),
                    type_id=t.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
        )
    assert len(get_recent_expenses(conn, limit=10)) == 10
    assert len(get_recent_expenses(conn, limit=5)) == 5


def test_delete_expenses_by_date_range(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    for d in ["2024-01-15", "2024-02-10", "2024-03-20", "2024-04-05"]:
        insert_expense(
            conn,
            Expense(id=None, expense_date=d, amount=Decimal("10.00"),
                    type_id=t.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
        )
    deleted = delete_expenses_by_date_range(conn, "2024-02-01", "2024-03-31")
    assert deleted == 2
    remaining = get_recent_expenses(conn, limit=100)
    assert len(remaining) == 2
    dates = {e.expense_date for e in remaining}
    assert dates == {"2024-01-15", "2024-04-05"}


# --- Distinct Subtypes ---


def test_get_distinct_subtypes_empty(conn: sqlite3.Connection) -> None:
    assert get_distinct_subtypes(conn) == []


def test_get_distinct_subtypes_returns_sorted(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    for sub in ["Whole Foods", "Aldi", "Publix"]:
        insert_expense(
            conn,
            Expense(id=None, expense_date="2024-01-01", amount=Decimal("10.00"),
                    type_id=t.id, frequency="monthly", subtype=sub),  # type: ignore[arg-type]
        )
    # Insert duplicate subtype to verify DISTINCT
    insert_expense(
        conn,
        Expense(id=None, expense_date="2024-01-02", amount=Decimal("20.00"),
                type_id=t.id, frequency="monthly", subtype="Aldi"),  # type: ignore[arg-type]
    )
    result = get_distinct_subtypes(conn)
    assert result == ["Aldi", "Publix", "Whole Foods"]


# --- Duplicate Detection ---


def test_find_duplicates_none(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    result = find_duplicates(conn, "2024-01-01", Decimal("50.00"), types[0].id)  # type: ignore[arg-type]
    assert result == []


def test_find_duplicates_match(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t = types[0]
    insert_expense(
        conn,
        Expense(id=None, expense_date="2024-06-15", amount=Decimal("42.50"),
                type_id=t.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
    )
    dupes = find_duplicates(conn, "2024-06-15", Decimal("42.50"), t.id)  # type: ignore[arg-type]
    assert len(dupes) == 1
    assert dupes[0].amount == Decimal("42.5")
    assert dupes[0].type_name == t.name


def test_find_duplicates_different_type_no_match(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    t1, t2 = types[0], types[1]
    insert_expense(
        conn,
        Expense(id=None, expense_date="2024-06-15", amount=Decimal("42.50"),
                type_id=t1.id, frequency="monthly", subtype="General"),  # type: ignore[arg-type]
    )
    dupes = find_duplicates(conn, "2024-06-15", Decimal("42.50"), t2.id)  # type: ignore[arg-type]
    assert dupes == []
