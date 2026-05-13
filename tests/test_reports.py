"""Tests for the reports query builder and aggregation."""

import sqlite3
from decimal import Decimal

import pytest

from expense_tracker.db import get_all_types, insert_expense
from expense_tracker.models import Expense
from expense_tracker.reports import (
    FilterParams,
    GroupingConfig,
    build_query,
    execute_report,
)


def _insert_sample_expenses(conn: sqlite3.Connection) -> None:
    """Insert a variety of expenses for testing."""
    types = get_all_types(conn)
    type_map = {t.name: t.id for t in types}

    expenses = [
        ("2024-01-15", "50.00", "Groceries", "weekly", "Whole Foods"),
        ("2024-02-20", "1200.00", "Rent/Mortgage", "monthly", "Main St Apt"),
        ("2024-03-10", "75.00", "Utilities", "monthly", "Electric"),
        ("2024-04-05", "30.00", "Transportation", "weekly", "Gas"),
        ("2024-06-15", "100.00", "Entertainment", "monthly", "Concert"),
        ("2024-07-01", "5000.00", "Federal Taxes", "quarterly", "Q2 Estimated"),
        ("2024-09-15", "200.00", "Healthcare", "annually", "Checkup"),
        ("2024-12-25", "45.00", "Dining", "weekly", "Restaurant"),
        ("2025-01-10", "60.00", "Groceries", "weekly", "Publix"),
        ("2025-03-15", "1200.00", "Rent/Mortgage", "monthly", "Main St Apt"),
        ("2025-06-01", "15.99", "Subscription", "monthly", "Netflix"),
        ("2025-09-20", "500.00", "Insurance", "quarterly", "Auto"),
    ]
    for date, amount, type_name, freq, subtype in expenses:
        insert_expense(
            conn,
            Expense(
                id=None,
                expense_date=date,
                amount=Decimal(amount),
                type_id=type_map[type_name],
                frequency=freq,
                subtype=subtype,
            ),
        )


# --- Filter tests ---


def test_filter_date_range(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    filters = FilterParams(date_from="2024-01-01", date_to="2024-06-30")
    df = execute_report(conn, filters, GroupingConfig())
    assert df["count"].iloc[0] == 5


def test_filter_amount_range(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    filters = FilterParams(amount_min=Decimal("100"), amount_max=Decimal("1200"))
    df = execute_report(conn, filters, GroupingConfig())
    assert df["count"].iloc[0] == 5  # 1200, 100, 5000->no, 200, 1200, 500


def test_filter_type_ids(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    types = get_all_types(conn)
    groceries_id = next(t.id for t in types if t.name == "Groceries")
    filters = FilterParams(type_ids=[groceries_id])
    df = execute_report(conn, filters, GroupingConfig())
    assert df["count"].iloc[0] == 2


def test_filter_frequencies(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    filters = FilterParams(frequencies=["weekly"])
    df = execute_report(conn, filters, GroupingConfig())
    assert df["count"].iloc[0] == 4


def test_filter_combined(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    types = get_all_types(conn)
    groceries_id = next(t.id for t in types if t.name == "Groceries")
    filters = FilterParams(
        date_from="2024-01-01",
        date_to="2024-12-31",
        type_ids=[groceries_id],
        frequencies=["weekly"],
    )
    df = execute_report(conn, filters, GroupingConfig())
    assert df["count"].iloc[0] == 1


def test_no_filters_returns_all(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig())
    assert df["count"].iloc[0] == 12


def test_empty_result(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    filters = FilterParams(date_from="2030-01-01")
    df = execute_report(conn, filters, GroupingConfig())
    # No grouping = single aggregate row; count should be 0
    assert df["count"].iloc[0] == 0


# --- Grouping tests ---


def test_group_by_type(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["type"]))
    assert "type" in df.columns
    assert len(df) > 1
    assert df["count"].sum() == 12


def test_group_by_subtype(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["subtype"]))
    assert "subtype" in df.columns
    assert df["count"].sum() == 12


def test_group_by_frequency(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["frequency"]))
    assert "frequency" in df.columns
    freqs = set(df["frequency"].tolist())
    assert "weekly" in freqs
    assert "monthly" in freqs


def test_group_by_month(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["month"]))
    assert "month" in df.columns
    assert "2024-01" in df["month"].values


def test_group_by_quarter(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["quarter"]))
    assert "quarter" in df.columns
    assert any("Q1" in str(v) for v in df["quarter"].values)


def test_group_by_year(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["year"]))
    assert "year" in df.columns
    years = set(df["year"].tolist())
    assert "2024" in years
    assert "2025" in years


# --- Multi-dimension grouping ---


def test_group_year_and_type(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["year", "type"]))
    assert "year" in df.columns
    assert "type" in df.columns
    assert df["count"].sum() == 12


def test_group_quarter_and_frequency(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(dimensions=["quarter", "frequency"]))
    assert "quarter" in df.columns
    assert "frequency" in df.columns
    assert df["count"].sum() == 12


def test_group_year_quarter_type(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(
        conn, FilterParams(), GroupingConfig(dimensions=["year", "quarter", "type"])
    )
    assert "year" in df.columns
    assert "quarter" in df.columns
    assert "type" in df.columns
    assert df["count"].sum() == 12


# --- Detail mode ---


def test_detail_mode_returns_individual_records(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    df = execute_report(conn, FilterParams(), GroupingConfig(detail=True))
    assert len(df) == 12
    assert list(df.columns) == ["id", "date", "amount", "type_id", "type", "subtype", "frequency"]


def test_detail_mode_with_filters(conn: sqlite3.Connection) -> None:
    _insert_sample_expenses(conn)
    filters = FilterParams(date_from="2024-01-01", date_to="2024-06-30")
    df = execute_report(conn, filters, GroupingConfig(detail=True))
    assert len(df) == 5
    assert all(df["date"] >= "2024-01-01")
    assert all(df["date"] <= "2024-06-30")


# --- Invalid grouping ---


def test_invalid_dimension_raises(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="Invalid grouping dimension"):
        build_query(FilterParams(), GroupingConfig(dimensions=["invalid"]))
