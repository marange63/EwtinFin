"""Query builder and report aggregations."""

import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal

import pandas as pd


GROUPING_COLUMNS: dict[str, str] = {
    "type": "et.name",
    "subtype": "e.subtype",
    "frequency": "e.frequency",
    "month": "strftime('%Y-%m', e.expense_date)",
    "quarter": (
        "strftime('%Y', e.expense_date) || '-Q' || "
        "CASE "
        "WHEN CAST(strftime('%m', e.expense_date) AS INTEGER) <= 3 THEN '1' "
        "WHEN CAST(strftime('%m', e.expense_date) AS INTEGER) <= 6 THEN '2' "
        "WHEN CAST(strftime('%m', e.expense_date) AS INTEGER) <= 9 THEN '3' "
        "ELSE '4' END"
    ),
    "year": "strftime('%Y', e.expense_date)",
}

GROUPING_ALIASES: dict[str, str] = {
    "type": "type",
    "subtype": "subtype",
    "frequency": "frequency",
    "month": "month",
    "quarter": "quarter",
    "year": "year",
}


@dataclass
class FilterParams:
    """Query filter parameters."""

    date_from: str | None = None
    date_to: str | None = None
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None
    type_ids: list[int] | None = None
    frequencies: list[str] | None = None
    subtype: str | None = None


@dataclass
class GroupingConfig:
    """Grouping dimensions for report output."""

    dimensions: list[str] = field(default_factory=list)
    detail: bool = False


def _build_where(filters: FilterParams) -> tuple[list[str], list]:
    """Build WHERE clauses and params from filters."""
    where_clauses: list[str] = []
    params: list = []

    if filters.date_from:
        where_clauses.append("e.expense_date >= ?")
        params.append(filters.date_from)
    if filters.date_to:
        where_clauses.append("e.expense_date <= ?")
        params.append(filters.date_to)
    if filters.amount_min is not None:
        where_clauses.append("e.amount >= ?")
        params.append(float(filters.amount_min))
    if filters.amount_max is not None:
        where_clauses.append("e.amount <= ?")
        params.append(float(filters.amount_max))
    if filters.type_ids:
        placeholders = ",".join("?" * len(filters.type_ids))
        where_clauses.append(f"e.type_id IN ({placeholders})")
        params.extend(filters.type_ids)
    if filters.frequencies:
        placeholders = ",".join("?" * len(filters.frequencies))
        where_clauses.append(f"e.frequency IN ({placeholders})")
        params.extend(filters.frequencies)
    if filters.subtype:
        where_clauses.append("e.subtype LIKE ?")
        params.append(f"%{filters.subtype}%")

    return where_clauses, params


def build_query(
    filters: FilterParams, grouping: GroupingConfig
) -> tuple[str, list]:
    """Build a parameterized SQL query for the report.

    Returns (sql_string, params_list). Never interpolates user values.
    """
    where_clauses, params = _build_where(filters)

    if grouping.detail:
        sql = (
            "SELECT e.id, e.expense_date AS date, e.amount, e.type_id, "
            "et.name AS type, e.subtype, e.frequency "
            "FROM expenses e JOIN expense_types et ON e.type_id = et.id"
        )
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        sql += " ORDER BY e.expense_date"
        return sql, params

    select_parts: list[str] = []
    group_by_parts: list[str] = []

    # Build SELECT and GROUP BY from dimensions
    for dim in grouping.dimensions:
        if dim not in GROUPING_COLUMNS:
            raise ValueError(f"Invalid grouping dimension: {dim}")
        expr = GROUPING_COLUMNS[dim]
        alias = GROUPING_ALIASES[dim]
        select_parts.append(f"{expr} AS {alias}")
        group_by_parts.append(expr)

    # Aggregation columns
    agg_cols = [
        "COUNT(*) AS count",
        "SUM(e.amount) AS sum",
        "MIN(e.amount) AS min",
        "MAX(e.amount) AS max",
        "AVG(e.amount) AS mean",
    ]

    # Build full query
    select_clause = ", ".join(select_parts + agg_cols) if select_parts else ", ".join(agg_cols)
    sql = f"SELECT {select_clause} FROM expenses e JOIN expense_types et ON e.type_id = et.id"

    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses)

    if group_by_parts:
        sql += " GROUP BY " + ", ".join(group_by_parts)
        sql += " ORDER BY " + ", ".join(group_by_parts)

    return sql, params


def execute_report(
    conn: sqlite3.Connection, filters: FilterParams, grouping: GroupingConfig
) -> pd.DataFrame:
    """Execute the report query and return a DataFrame with results."""
    sql, params = build_query(filters, grouping)
    df = pd.read_sql_query(sql, conn, params=params)

    if grouping.detail:
        if "amount" in df.columns:
            df["amount"] = df["amount"].apply(
                lambda x: Decimal(str(round(x, 2))) if pd.notna(x) else Decimal("0")
            )
        return df

    # Convert money columns to Decimal for display precision
    money_cols = ["sum", "min", "max", "mean"]
    for col in money_cols:
        if col in df.columns:
            df[col] = df[col].apply(
                lambda x: Decimal(str(round(x, 2))) if pd.notna(x) else Decimal("0")
            )

    return df
