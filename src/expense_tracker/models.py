"""Data models for the expense tracker."""

from dataclasses import dataclass
from decimal import Decimal


VALID_FREQUENCIES: tuple[str, ...] = ("weekly", "monthly", "quarterly", "annually")

SEED_TYPES: list[str] = [
    "Groceries",
    "Rent/Mortgage",
    "Utilities",
    "Transportation",
    "Entertainment",
    "Federal Taxes",
    "Florida Taxes",
    "Healthcare",
    "Insurance",
    "Dining",
    "Subscriptions",
    "Other",
]


@dataclass(slots=True)
class ExpenseType:
    """An expense category."""

    id: int | None
    name: str
    description: str | None = None
    created_at: str | None = None


@dataclass(slots=True)
class Expense:
    """A single expense record."""

    id: int | None
    expense_date: str  # ISO format YYYY-MM-DD
    amount: Decimal
    type_id: int
    frequency: str  # one of VALID_FREQUENCIES
    notes: str | None = None
    created_at: str | None = None
    type_name: str | None = None  # populated on joined queries
