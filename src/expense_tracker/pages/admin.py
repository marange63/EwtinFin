"""Admin page."""

from datetime import date

import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import delete_expenses_by_date_range

conn = _get_db_connection()

st.header("Admin")

# --- Delete expenses by date range ---
st.subheader("Delete Expenses by Date Range")

col1, col2 = st.columns(2)
with col1:
    delete_from = st.date_input("From date", value=date.today())
with col2:
    delete_to = st.date_input("To date", value=date.today())

if delete_from > delete_to:
    st.error("'From date' must be on or before 'To date'.")

# Preview count before deleting
preview_row = conn.execute(
    "SELECT COUNT(*) as cnt FROM expenses WHERE expense_date >= ? AND expense_date <= ?",
    (delete_from.isoformat(), delete_to.isoformat()),
).fetchone()
match_count = preview_row["cnt"]

st.info(f"{match_count} expense(s) found in the selected date range.")

if match_count > 0:
    confirm = st.checkbox(
        f"I confirm I want to delete {match_count} expense(s) "
        f"from {delete_from.isoformat()} to {delete_to.isoformat()}"
    )
    if st.button("Delete Expenses", use_container_width=True, disabled=not confirm):
        deleted = delete_expenses_by_date_range(
            conn, delete_from.isoformat(), delete_to.isoformat()
        )
        st.success(f"Deleted {deleted} expense(s).")
        st.rerun()
