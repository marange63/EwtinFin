# EwtinFin - Personal Expense Tracker

## Overview
Local desktop expense tracking app built with Python, Streamlit, and SQLite.

## Tech Stack
- **Python 3.13** (conda environment: `EwtinFin`)
- **Streamlit 1.57** - UI framework (multi-page app via `st.navigation`, `@st.dialog` for modals)
- **SQLite** - Database with WAL mode + FK enforcement, stored at `data/expenses.db`
- **Pandas** - CSV import, report DataFrames, and pivot tables
- **Altair** - Stacked bar chart on the dashboard with custom segment/total labels and an average line
- **openpyxl** - Excel export from Query & Reports
- **Decimal** - Money precision in Python layer

## Project Structure
```
src/expense_tracker/
  app.py          - Streamlit entry point, page navigation
  models.py       - Dataclasses (Expense, ExpenseType) and constants
  db.py           - Schema, connection, CRUD, dashboard queries, backup/restore
  reports.py      - Parameterized query builder, report aggregation
  importer.py     - CSV import with validation, transactional safety
  pages/
    dashboard.py  - Dashboard landing page with metrics and trend chart
    entry.py      - Expense entry form with subtype autocomplete and duplicate detection
    types.py      - Expense type management (add/edit/delete)
    query.py      - Query & Reports: flat/pivot views, inline editing, CSV/Excel export
    ytd.py        - Year-to-date summary: category bar and category-by-month heatmap
    import_csv.py - CSV file import
    admin.py      - Admin utilities, database backup/restore
tests/            - Pytest tests with in-memory SQLite fixture
data/             - SQLite DB, sample CSV, and backups/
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

## Dashboard
- Default landing page showing at-a-glance spending summary
- **Metrics row (5 columns)**: Current month total (with delta vs previous month, red for increases), previous month total, monthly average across the last 12 completed months (fewer when less history exists), daily average over the trailing 365 days (shortened to start at the earliest expense when less history exists; future-dated expenses excluded), expense count this month
- **Monthly trend**: Altair stacked bar chart of the last 12 months, segmented by expense type. Stack order is by overall type total (largest at bottom). Each segment is labeled with its type name when it ranks in the top 8 for that month AND is at least 2% of the month total. Each bar has a bold dollar total above it, and a horizontal dashed average line (same value as the Monthly Average metric, so it can include one completed month older than the chart shows) is overlaid with a label
- **Top categories**: Top 5 spending categories for the current month, displayed below the chart
- Dashboard query functions in `db.py`: `get_month_total`, `get_month_expense_count`, `get_daily_average`, `get_monthly_totals`, `get_monthly_totals_by_type`, `get_top_categories`

## YTD Summary
- Page `pages/ytd.py`, covering Jan 1 of the current year through the end of the current month (future-dated expenses later this month are included to match the dashboard; later months excluded), data from `get_ytd_totals_by_type` in `db.py`
- **Category bar**: Single horizontal Altair stacked bar of YTD totals, segmented and colored by expense type (largest on the left, `tableau20` scheme); segments ≥6% of the total are labeled with type name and dollar amount
- **Monthly grid**: Altair heatmap with expense types as rows (32px each, sorted by YTD total) and Jan → current month as columns, shaded by amount (`blues` scheme, empty cells light gray); a gray "YTD Total" column and "All Types" row show totals without affecting the color scale

## Expense Entry Features
- **Subtype autocomplete**: Selectbox populated with all previously-used subtypes (via `get_distinct_subtypes`); "-- Enter new --" option reveals a text input for new values; falls back to plain text input when no subtypes exist yet
- **Duplicate detection**: Before inserting, checks for existing expenses with the same date, amount, and type (via `find_duplicates`); if found, shows a warning with the matches and "Submit Anyway" / "Cancel" buttons using `st.session_state`

## Query & Reports Features
- **Filters**: Date range (YTD / QTD / MTD / WTD presets + custom), amount range, type, frequency, subtype (selectbox from existing subtypes + "-- Custom filter --" text input)
- **Grouping**: Multi-dimension GROUP BY with order preserved; available: Type, SubType, Frequency, Month, Quarter, Year
- **Flat table**: Aggregated results with count/sum/min/max/mean and a grand-total line; followed by a chart driven by the first grouping dimension (line chart for Month/Quarter/Year, bar chart otherwise)
- **Pivot mode**: Toggle for 2+ dimensions; last two become row/column axes, preceding dimensions become slicer dropdowns; rows/columns sorted descending by total; a row-total column is inserted as the first column and a column-totals row is rendered as a separate dataframe below the main table so it stays visible while scrolling; zero values display as blank. Followed by an Altair stacked-bar chart (rows on x-axis, column dim as colored segments, sorted to match the table, with row-total labels above each bar and segment labels for the largest stacks) that respects all slicer selections
- **Detail mode**: Individual records with single-row selection; clicking a row opens `@st.dialog` edit panel with commit/cancel; commit disabled until a field changes; on commit the cached report DataFrame is cleared so the table reflects the edit
- **Centered cells**: A page-level CSS block centers all dataframe cell and header text
- **Export**: CSV and Excel (openpyxl) download buttons in all three display modes

## Admin Features
- **Delete by date range**: Preview count, checkbox confirmation, then delete
- **Database backup**: Creates timestamped copy in `data/backups/` after WAL checkpoint (`PRAGMA wal_checkpoint(TRUNCATE)`)
- **Backup list**: Shows all backups with filename, date, and size
- **Restore**: Per-backup restore button opens `@st.dialog` confirmation; restores by copying backup over DB, then clears `st.cache_resource` to force reconnection

## Database Schema
- **expense_types**: `id`, `name` (unique), `description`, `created_at`
- **expenses**: `id`, `expense_date`, `amount`, `type_id` (FK → expense_types), `frequency`, `subtype`, `created_at`
- Indexes on: `expense_date`, `type_id`, `frequency`

## Testing
- Tests use an in-memory SQLite database via the `conn` fixture in `tests/conftest.py`
- Backup tests use `tmp_path` fixture with real file-backed SQLite (not in-memory)
- Test files: `test_db.py`, `test_importer.py`, `test_reports.py`, `test_dashboard.py`, `test_backup.py`
