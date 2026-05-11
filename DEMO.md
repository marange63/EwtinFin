# Demo: Example Queries & Expected Output

After importing `data/sample_expenses.csv`, try these reports.

## 1. Monthly Spending by Type (2024)

**Filters:** Date range 2024-01-01 to 2024-12-31
**Grouping:** Type

| type           | count | sum      | min     | max      | mean     |
|----------------|-------|----------|---------|----------|----------|
| Dining         | 1     | $85.00   | $85.00  | $85.00   | $85.00   |
| Entertainment  | 2     | $700.00  | $200.00 | $500.00  | $350.00  |
| Federal Taxes  | 2     | $6400.00 | $3200.00| $3200.00 | $3200.00 |
| Groceries      | 3     | $447.47  | $52.47  | $350.00  | $149.16  |
| Healthcare     | 1     | $150.00  | $150.00 | $150.00  | $150.00  |
| Insurance      | 1     | $850.00  | $850.00 | $850.00  | $850.00  |
| Rent/Mortgage  | 4     | $5800.00 | $1450.00| $1450.00 | $1450.00 |
| Subscriptions  | 1     | $14.99   | $14.99  | $14.99   | $14.99   |
| Transportation | 2     | $120.00  | $45.00  | $75.00   | $60.00   |
| Utilities      | 1     | $125.00  | $125.00 | $125.00  | $125.00  |

**Grand Total:** Count: 18 | Sum: $14,692.46

## 2. Quarterly Summary (All Years)

**Filters:** None
**Grouping:** Year, Quarter

| year | quarter | count | sum       | min    | max      | mean     |
|------|---------|-------|-----------|--------|----------|----------|
| 2024 | 2024-Q1 | 5     | $5,322.47 | $45.00 | $3200.00 | $1064.49 |
| 2024 | 2024-Q2 | 2     | $350.00   | $150.00| $200.00  | $175.00  |
| 2024 | 2024-Q3 | 3     | $4064.99  | $14.99 | $3200.00 | $1355.00 |
| 2024 | 2024-Q4 | 3     | $2375.00  | $75.00 | $1450.00 | $791.67  |
| 2025 | 2025-Q1 | 4     | $5085.00  | $55.00 | $3400.00 | $1271.25 |
| 2025 | 2025-Q2 | 2     | $942.00   | $0.00  | $900.00  | $471.00  |
| 2025 | 2025-Q3 | 1     | $1500.00  | $1500.00| $1500.00| $1500.00 |

## 3. Weekly Expenses Only, Grouped by Year

**Filters:** Frequency = Weekly
**Grouping:** Year

| year | count | sum      | min    | max    | mean    |
|------|-------|----------|--------|--------|---------|
| 2024 | 5     | $584.47  | $45.00 | $350.00| $116.89 |
| 2025 | 2     | $97.00   | $42.00 | $55.00 | $48.50  |

## 4. High-Value Expenses (> $1000)

**Filters:** Min amount = $1000
**Grouping:** Type, Frequency

| type          | frequency  | count | sum       | min      | max      | mean     |
|---------------|------------|-------|-----------|----------|----------|----------|
| Federal Taxes | quarterly  | 3     | $9,800.00 | $3200.00 | $3400.00 | $3266.67 |
| Rent/Mortgage | monthly    | 6     | $8,800.00 | $1450.00 | $1500.00 | $1466.67 |

---

## Running These Queries

1. Start the app: `streamlit run src/expense_tracker/app.py`
2. Go to **CSV Import** and import `data/sample_expenses.csv`
3. Navigate to **Query & Reports**
4. Set the filters and grouping as described above
5. Click **Run Report**
