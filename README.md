# Personal Expense Tracker

A local desktop application for tracking monthly personal expenses, built with Python, Streamlit, and SQLite.

## Setup

### Using conda (recommended)

```bash
conda env create -f environment.yml
conda activate expense-tracker
pip install -e .
```

### Using pip only

```bash
pip install -e ".[dev]"
```

## Running the App

```bash
streamlit run src/expense_tracker/app.py
```

The app will open in your browser at `http://localhost:8501`.

## Running Tests

```bash
pytest -v
```

## Features

### Expense Entry
Add expenses with date, amount, type, frequency, and optional notes. The 10 most recent entries are shown below the form.

### Type Management
Add, edit, or delete expense categories. Deletion is blocked for types with existing expenses.

### Query & Reports
Filter expenses by date range, amount range, types, and frequencies. Group results by any combination of Type, Frequency, Month, Quarter, and Year. Export results to CSV.

### CSV Import
Import expenses from CSV files with column mapping, preview, and validation. Optionally auto-create unknown expense types.

## CSV Format

```csv
date,amount,type,frequency,notes
2024-01-15,45.99,Groceries,weekly,Weekly groceries
2024-01-17,1200.00,Rent/Mortgage,monthly,January rent
```

- **date**: YYYY-MM-DD format (also accepts MM/DD/YYYY)
- **amount**: Non-negative decimal number
- **type**: Must match an existing expense type (or enable auto-create)
- **frequency**: One of: weekly, monthly, quarterly, annually
- **notes**: Optional free text

A sample CSV is provided at `data/sample_expenses.csv`.

## Architecture

- `src/expense_tracker/db.py` — Database schema, connection management, and CRUD
- `src/expense_tracker/models.py` — Data classes and constants
- `src/expense_tracker/reports.py` — Dynamic query builder with safe parameterization
- `src/expense_tracker/importer.py` — CSV import with validation and transactional safety
- `src/expense_tracker/pages/` — Streamlit UI pages

## Design Notes

- All money calculations use `Decimal` in Python to avoid float precision issues in totals.
- The query builder uses a whitelist approach for GROUP BY columns — user input is never interpolated into SQL.
- CSV import runs in a single transaction; any failure causes a full rollback.
- The database is auto-created on first run at `data/expenses.db`.
