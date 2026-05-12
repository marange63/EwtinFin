"""CSV import with validation and transactional safety."""

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import StringIO
from typing import BinaryIO

import pandas as pd

from expense_tracker.db import get_all_types, insert_type
from expense_tracker.models import VALID_FREQUENCIES


@dataclass
class ColumnMapping:
    """Maps CSV column names to expense fields."""

    date_col: str
    amount_col: str
    type_col: str
    frequency_col: str
    subtype_col: str


@dataclass
class ImportResult:
    """Result of a CSV import operation."""

    success_count: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    created_types: list[str] = field(default_factory=list)


DATE_FORMATS: list[str] = ["%Y-%m-%d", "%m/%d/%Y"]


def _clean_amount(value: str) -> str:
    """Strip currency symbols, commas, and whitespace from an amount string."""
    return value.replace("$", "").replace(",", "").strip()


def _parse_date(value: str) -> str | None:
    """Try to parse a date string into ISO format. Returns None on failure."""
    value = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(value, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def preview_csv(file: BinaryIO | StringIO, mapping: ColumnMapping) -> pd.DataFrame:
    """Read CSV and return first 10 mapped rows as a preview."""
    if isinstance(file, BinaryIO) or hasattr(file, "read"):
        file.seek(0)  # type: ignore[union-attr]
    df = pd.read_csv(file, nrows=10)

    cols = {
        mapping.date_col: "date",
        mapping.amount_col: "amount",
        mapping.type_col: "type",
        mapping.frequency_col: "frequency",
        mapping.subtype_col: "subtype",
    }
    available = {k: v for k, v in cols.items() if k in df.columns}
    return df.rename(columns=available)[list(available.values())]


def validate_row(
    row_idx: int,
    row: dict,
    valid_type_names: set[str],
    auto_create: bool,
) -> list[str]:
    """Validate a single row. Returns list of error strings (empty = valid)."""
    errors: list[str] = []
    row_label = f"Row {row_idx + 1}"

    # Date
    date_val = str(row.get("date", "")).strip()
    if not date_val or date_val == "nan":
        errors.append(f"{row_label}: missing date")
    elif _parse_date(date_val) is None:
        errors.append(f"{row_label}: invalid date format '{date_val}'")

    # Amount
    raw_amount = str(row.get("amount", "")).strip()
    amount_val = _clean_amount(raw_amount)
    if not amount_val or amount_val == "nan":
        errors.append(f"{row_label}: missing amount")
    else:
        try:
            Decimal(amount_val)
        except InvalidOperation:
            errors.append(f"{row_label}: invalid amount '{raw_amount}'")

    # Type
    type_val = str(row.get("type", "")).strip()
    if not type_val or type_val == "nan":
        errors.append(f"{row_label}: missing type")
    elif type_val not in valid_type_names and not auto_create:
        errors.append(f"{row_label}: unknown type '{type_val}'")

    # Frequency
    freq_val = str(row.get("frequency", "")).strip().lower()
    if not freq_val or freq_val == "nan":
        errors.append(f"{row_label}: missing frequency")
    elif freq_val not in VALID_FREQUENCIES:
        errors.append(f"{row_label}: invalid frequency '{freq_val}'")

    # SubType
    subtype_val = str(row.get("subtype", "")).strip()
    if not subtype_val or subtype_val == "nan":
        errors.append(f"{row_label}: missing subtype")

    return errors


def import_csv(
    conn: sqlite3.Connection,
    df: pd.DataFrame,
    mapping: ColumnMapping,
    auto_create_types: bool,
) -> ImportResult:
    """Import CSV data into the database in a single transaction.

    The DataFrame should be the full CSV (not just preview).
    """
    result = ImportResult()

    # Rename columns to standard names
    col_map = {
        mapping.date_col: "date",
        mapping.amount_col: "amount",
        mapping.type_col: "type",
        mapping.frequency_col: "frequency",
    }
    col_map[mapping.subtype_col] = "subtype"
    df = df.rename(columns=col_map)

    # Get existing type names
    types = get_all_types(conn)
    type_name_to_id: dict[str, int] = {t.name: t.id for t in types}  # type: ignore[misc]
    valid_type_names = set(type_name_to_id.keys())

    # Validate all rows first
    all_errors: list[str] = []
    for idx, row in df.iterrows():
        row_errors = validate_row(int(idx), row.to_dict(), valid_type_names, auto_create_types)
        all_errors.extend(row_errors)

    if all_errors and not auto_create_types:
        # In reject mode, if there are any errors, return them all
        result.errors = all_errors
        return result

    # If auto-create mode, only non-type errors should block
    non_type_errors = [e for e in all_errors if "unknown type" not in e]
    if non_type_errors:
        result.errors = all_errors
        return result

    # Begin transaction
    try:
        conn.execute("BEGIN")

        # Auto-create missing types
        if auto_create_types:
            for _, row in df.iterrows():
                type_name = str(row["type"]).strip()
                if type_name and type_name != "nan" and type_name not in type_name_to_id:
                    new_id = conn.execute(
                        "INSERT INTO expense_types (name) VALUES (?)",
                        (type_name,),
                    ).lastrowid
                    type_name_to_id[type_name] = new_id  # type: ignore[assignment]
                    valid_type_names.add(type_name)
                    result.created_types.append(type_name)

        # Insert expenses
        for idx, row in df.iterrows():
            date_str = _parse_date(str(row["date"]).strip())
            amount = float(Decimal(_clean_amount(str(row["amount"]))))
            type_name = str(row["type"]).strip()
            frequency = str(row["frequency"]).strip().lower()
            subtype = str(row["subtype"]).strip()

            if amount == 0:
                result.warnings.append(
                    f"Row {int(idx) + 1}: skipped zero amount for type '{type_name}'"
                )
                continue

            type_id = type_name_to_id.get(type_name)
            if type_id is None:
                raise ValueError(f"Type '{type_name}' not found after auto-create")

            conn.execute(
                """
                INSERT INTO expenses (expense_date, amount, type_id, frequency, subtype)
                VALUES (?, ?, ?, ?, ?)
                """,
                (date_str, amount, type_id, frequency, subtype),
            )
            result.success_count += 1

        conn.execute("COMMIT")
    except Exception as e:
        conn.execute("ROLLBACK")
        result.success_count = 0
        result.created_types = []
        result.errors.append(f"Import failed, transaction rolled back: {e}")

    return result
