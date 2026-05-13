# EwtinFin - Personal Expense Tracker

## Overview
Local desktop expense tracking app built with Python, Streamlit, and SQLite.

## Tech Stack
- **Python 3.13** (conda environment: `EwtinFin`)
- **Streamlit 1.57** - UI framework (multi-page app via `st.navigation`, `@st.dialog` for modals)
- **SQLite** - Database with WAL mode + FK enforcement, stored at `data/expenses.db`
- **Pandas** - CSV import, report DataFrames, and pivot tables
- **Decimal** - Money precision in Python layer

## Project Structure
```
src/expense_tracker/
  app.py          - Streamlit entry point, page navigation
  models.py       - Dataclasses (Expense, ExpenseType) and constants
  db.py           - Schema, connection, CRUD operations
  reports.py      - Parameterized query builder, report aggregation
  importer.py     - CSV import with validation, transactional safety
  pages/
    entry.py      - Expense entry form
    types.py      - Expense type management (add/edit/delete)
    query.py      - Query & Reports: flat/pivot views, inline row editing via @st.dialog
    import_csv.py - CSV file import
    admin.py      - Admin utilities
tests/            - Pytest tests with in-memory SQLite fixture
data/             - SQLite DB and sample CSV
launch.bat        - Double-click launcher (works from desktop shortcut)
```

## Common Commands
```bash
# Run the app
streamlit run src/expense_tracker/app.py
# Or double-click launch.bat / desktop shortcut

# Run tests
pytest -v

# Install (dev)
pip install -e ".[dev]"
```

## Key Design Decisions
- SQL query builder uses a whitelist for GROUP BY columns; user input is never interpolated into SQL
- CSV import runs in a single transaction; any failure triggers full rollback
- Date formats supported: `YYYY-MM-DD` and `MM/DD/YYYY` (EU format intentionally removed)
- Valid frequencies: weekly, monthly, quarterly, annually, ongoing
- Expense records have a `subtype` field (free-text) and no notes field (intentionally removed)
- Expense types are seeded on first run (Groceries, Rent/Mortgage, Utilities, Transportation, Entertainment, Federal Taxes, Florida Taxes, Healthcare, Insurance, Dining, Maintenance/Repair, Subscription, Other)
- Deletion of expense types is blocked when expenses reference them (FK enforcement)
- Money columns use `st.column_config.NumberColumn(format="$%,.2f")` to keep numeric sorting
- Report results stored in `st.session_state` so pivot slicers and edit dialogs survive reruns

## Query & Reports Features
- **Filters**: Date range (presets + custom), amount range, type, frequency, subtype (LIKE match)
- **Grouping**: Multi-dimension GROUP BY with order preserved; available: Type, SubType, Frequency, Month, Quarter, Year
- **Flat table**: Aggregated results with count/sum/min/max/mean and grand totals
- **Pivot mode**: Toggle for 2+ dimensions; last two become row/column axes, preceding dimensions become slicer dropdowns; rows/columns sorted descending by total; totals row displayed separately for scroll visibility
- **Detail mode**: Individual records with single-row selection; clicking a row opens `@st.dialog` edit panel with commit/cancel; commit disabled until a field changes

## Database Schema
- **expense_types**: `id`, `name` (unique), `description`, `created_at`
- **expenses**: `id`, `expense_date`, `amount`, `type_id` (FK → expense_types), `frequency`, `subtype`, `created_at`
- Indexes on: `expense_date`, `type_id`, `frequency`

## Testing
- Tests use an in-memory SQLite database via the `conn` fixture in `tests/conftest.py`
- Test files: `test_db.py`, `test_importer.py`, `test_reports.py`