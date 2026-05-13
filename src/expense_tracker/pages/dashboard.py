"""Dashboard page — at-a-glance spending summary."""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import (
    get_month_expense_count,
    get_month_total,
    get_monthly_totals,
    get_top_categories,
)

conn = _get_db_connection()

st.header("Dashboard")

today = date.today()
current_month = today.strftime("%Y-%m")
prev_date = today.replace(day=1) - timedelta(days=1)
previous_month = prev_date.strftime("%Y-%m")

current_total = get_month_total(conn, current_month)
previous_total = get_month_total(conn, previous_month)
current_count = get_month_expense_count(conn, current_month)
delta = current_total - previous_total

# --- Metrics ---
col1, col2, col3 = st.columns(3)
with col1:
    st.metric(
        "Current Month Spending",
        f"${current_total:,.2f}",
        delta=f"${delta:,.2f}",
        delta_color="inverse",
    )
with col2:
    st.metric("Previous Month", f"${previous_total:,.2f}")
with col3:
    st.metric("Expenses This Month", current_count)

# --- Top Categories ---
st.subheader("Top Categories This Month")
top_cats = get_top_categories(conn, current_month)
if top_cats:
    cat_data = [
        {"Category": c["type_name"], "Amount": float(c["total"])}
        for c in top_cats
    ]
    st.dataframe(
        cat_data,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Amount": st.column_config.NumberColumn(format="$%,.2f"),
        },
    )
else:
    st.info("No expenses recorded this month.")

# --- Monthly Trend ---
st.subheader("Monthly Trend (12 Months)")
monthly = get_monthly_totals(conn, months=12)
if monthly:
    chart_df = pd.DataFrame(monthly)
    chart_df["total"] = chart_df["total"].apply(float)
    chart_df = chart_df.set_index("month")
    st.bar_chart(chart_df["total"])
else:
    st.info("No expense data available yet.")
