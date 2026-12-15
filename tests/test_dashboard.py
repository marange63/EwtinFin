"""Tests for dashboard query functions."""

import sqlite3
from datetime import date, timedelta
from decimal import Decimal

from expense_tracker.db import (
    get_all_types,
    get_daily_average,
    get_month_expense_count,
    get_month_total,
    get_monthly_totals,
    get_top_categories,
    get_ytd_totals_by_type,
    insert_expense,
)
from expense_tracker.models import Expense


def _insert(conn: sqlite3.Connection, expense_date: str, amount: str,
            type_idx: int = 0, subtype: str = "General") -> None:
    types = get_all_types(conn)
    insert_expense(
        conn,
        Expense(id=None, expense_date=expense_date, amount=Decimal(amount),
                type_id=types[type_idx].id, frequency="monthly", subtype=subtype),
    )


# --- get_monthly_totals ---


def test_get_monthly_totals_empty(conn: sqlite3.Connection) -> None:
    result = get_monthly_totals(conn, months=6)
    assert result == []


def test_get_monthly_totals_with_data(conn: sqlite3.Connection) -> None:
    today = date.today()
    current_month = today.strftime("%Y-%m")
    _insert(conn, today.isoformat(), "100.00")
    _insert(conn, today.isoformat(), "50.00")

    result = get_monthly_totals(conn, months=12)
    assert len(result) >= 1
    month_entry = next(r for r in result if r["month"] == current_month)
    assert month_entry["total"] == Decimal("150.0")


def test_get_monthly_totals_13_months_gives_12_completed(conn: sqlite3.Connection) -> None:
    first = date.today().replace(day=1)
    current_month = first.strftime("%Y-%m")
    months = []
    for _ in range(15):
        months.append(first.strftime("%Y-%m"))
        _insert(conn, first.isoformat(), "100.00")
        first = (first - timedelta(days=1)).replace(day=1)

    result = get_monthly_totals(conn, months=13)
    completed = [r["month"] for r in result if r["month"] < current_month]
    assert completed == sorted(months[1:13])


# --- get_month_total ---


def test_get_month_total_empty(conn: sqlite3.Connection) -> None:
    assert get_month_total(conn, "2020-01") == Decimal("0")


def test_get_month_total_with_data(conn: sqlite3.Connection) -> None:
    today = date.today()
    _insert(conn, today.isoformat(), "75.50")
    _insert(conn, today.isoformat(), "24.50")
    assert get_month_total(conn, today.strftime("%Y-%m")) == Decimal("100.0")


# --- get_month_expense_count ---


def test_get_month_expense_count(conn: sqlite3.Connection) -> None:
    today = date.today()
    assert get_month_expense_count(conn, today.strftime("%Y-%m")) == 0
    _insert(conn, today.isoformat(), "10.00")
    _insert(conn, today.isoformat(), "20.00")
    assert get_month_expense_count(conn, today.strftime("%Y-%m")) == 2


# --- get_top_categories ---


def test_get_top_categories_empty(conn: sqlite3.Connection) -> None:
    assert get_top_categories(conn, "2020-01") == []


def test_get_top_categories_ordering(conn: sqlite3.Connection) -> None:
    today = date.today()
    ym = today.strftime("%Y-%m")
    # Insert across different types (type indices 0, 1, 2)
    _insert(conn, today.isoformat(), "10.00", type_idx=0)
    _insert(conn, today.isoformat(), "200.00", type_idx=1)
    _insert(conn, today.isoformat(), "50.00", type_idx=2)

    result = get_top_categories(conn, ym, limit=5)
    assert len(result) == 3
    # First should be the largest
    assert result[0]["total"] == Decimal("200.0")
    # Verify descending order
    totals = [r["total"] for r in result]
    assert totals == sorted(totals, reverse=True)


def test_get_top_categories_respects_limit(conn: sqlite3.Connection) -> None:
    today = date.today()
    ym = today.strftime("%Y-%m")
    for i in range(4):
        _insert(conn, today.isoformat(), "10.00", type_idx=i)

    result = get_top_categories(conn, ym, limit=2)
    assert len(result) == 2


# --- get_daily_average ---


def test_get_daily_average_empty(conn: sqlite3.Connection) -> None:
    result = get_daily_average(conn)
    assert result == {"average": Decimal("0"), "days": 0, "start_date": None}


def test_get_daily_average_short_history(conn: sqlite3.Connection) -> None:
    as_of = date(2026, 10, 15)
    _insert(conn, "2026-10-06", "60.00")
    _insert(conn, "2026-10-15", "40.00")
    result = get_daily_average(conn, days=365, as_of=as_of)
    assert result["days"] == 10
    assert result["start_date"] == date(2026, 10, 6)
    assert result["average"] == Decimal("10")


def test_get_daily_average_full_window(conn: sqlite3.Connection) -> None:
    as_of = date(2026, 10, 15)
    start = as_of - timedelta(days=364)
    _insert(conn, (start - timedelta(days=1)).isoformat(), "999.00")  # outside window
    _insert(conn, start.isoformat(), "182.50")
    _insert(conn, as_of.isoformat(), "182.50")
    _insert(conn, (as_of + timedelta(days=1)).isoformat(), "999.00")  # future, excluded
    result = get_daily_average(conn, days=365, as_of=as_of)
    assert result["days"] == 365
    assert result["start_date"] == start
    assert result["average"] == Decimal("1")


# --- get_ytd_totals_by_type ---


def test_get_ytd_totals_by_type_empty(conn: sqlite3.Connection) -> None:
    assert get_ytd_totals_by_type(conn, as_of=date(2026, 10, 15)) == []


def test_get_ytd_totals_by_type_groups_and_bounds(conn: sqlite3.Connection) -> None:
    types = get_all_types(conn)
    as_of = date(2026, 10, 15)
    _insert(conn, "2025-12-31", "999.00")  # prior year, excluded
    _insert(conn, "2026-01-01", "10.00", type_idx=0)
    _insert(conn, "2026-01-20", "15.00", type_idx=0)
    _insert(conn, "2026-01-05", "40.00", type_idx=1)
    _insert(conn, "2026-10-15", "25.00", type_idx=1)
    _insert(conn, "2026-10-31", "5.00", type_idx=1)  # later this month, included
    _insert(conn, "2026-11-01", "999.00")  # future month, excluded
    result = get_ytd_totals_by_type(conn, as_of=as_of)
    assert result == [
        {"month": "2026-01", "type": types[0].name, "total": 25.0},
        {"month": "2026-01", "type": types[1].name, "total": 40.0},
        {"month": "2026-10", "type": types[1].name, "total": 30.0},
    ]


def test_get_ytd_totals_by_type_december(conn: sqlite3.Connection) -> None:
    _insert(conn, "2026-12-31", "20.00")
    _insert(conn, "2027-01-01", "999.00")  # next year, excluded
    result = get_ytd_totals_by_type(conn, as_of=date(2026, 12, 5))
    assert [r["total"] for r in result] == [20.0]
