"""Shared test fixtures."""

import sqlite3

import pytest

from expense_tracker.db import init_db


@pytest.fixture
def conn() -> sqlite3.Connection:
    """In-memory SQLite database with schema initialized."""
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    init_db(c)
    yield c  # type: ignore[misc]
    c.close()
