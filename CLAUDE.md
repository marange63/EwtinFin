# EwtinFin - Personal Expense Tracker

## Overview
Local desktop expense tracking app built with Python, Streamlit, and SQLite.

## Tech Stack
- **Python 3.11+** (conda environment: `expense-tracker`)
- **Streamlit** - UI framework (multi-page app)
- **SQLite** - Database with WAL mode, stored at `data/expenses.db`
- **Pandas** - CSV import and report DataFrames
- **Decimal** - Money precision in Python layer

## Project Structure
```
src/expense_tracker/
  app.py          - Streamlit entry point, page navigation
  models.py       - Dataclasses (Expense, ExpenseType) and constants
  db.py           - Schema, connection, CRUD operations
  reports.py      - Parameterized query builder, report aggregation
  importer.py     - CSV import with validation, transactional safety
  pages/          - Streamlit UI pages (entry, types, query, import_csv)
tests/            - Pytest tests with in-memory SQLite fixture
data/             - SQLite DB and sample CSV
```

## Common Commands
```bash
# Run the app
streamlit run src/expense_tracker/app.py

# Run tests
pytest -v

# Install (dev)
pip install -e ".[dev]"
```

## Key Design Decisions
- SQL query builder uses a whitelist for GROUP BY columns; user input is never interpolated into SQL
- CSV import runs in a single transaction; any failure triggers full rollback
- Date formats supported: `YYYY-MM-DD` and `MM/DD/YYYY` (EU format intentionally removed)
- Valid frequencies: weekly, monthly, quarterly, annually
- Expense records have no notes field (intentionally removed)
- Expense types are seeded on first run (Groceries, Rent/Mortgage, Utilities, etc.)
- Deletion of expense types is blocked when expenses reference them (FK enforcement)

## Testing
- Tests use an in-memory SQLite database via the `conn` fixture in `tests/conftest.py`
- Test files: `test_db.py`, `test_importer.py`, `test_reports.py`