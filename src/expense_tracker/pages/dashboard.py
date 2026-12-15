"""Dashboard page — at-a-glance spending summary."""

from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import (
    get_daily_average,
    get_month_expense_count,
    get_month_total,
    get_monthly_totals,
    get_monthly_totals_by_type,
    get_top_categories,
)

conn = _get_db_connection()

header_col, refresh_col = st.columns([6, 1])
with header_col:
    st.header("Dashboard")
with refresh_col:
    st.write("")
    if st.button("Refresh", use_container_width=True):
        st.rerun()

today = date.today()
current_month = today.strftime("%Y-%m")
prev_date = today.replace(day=1) - timedelta(days=1)
previous_month = prev_date.strftime("%Y-%m")

current_total = get_month_total(conn, current_month)
previous_total = get_month_total(conn, previous_month)
current_count = get_month_expense_count(conn, current_month)
delta = current_total - previous_total

# --- Compute average of the last 12 completed months (fewer if less history) ---
# The window includes the current month, so fetch 13 to get 12 completed ones.
monthly_data = get_monthly_totals(conn, months=13)
completed_months = [r for r in monthly_data if r["month"] < current_month]
if completed_months:
    completed_avg = sum(float(r["total"]) for r in completed_months) / len(completed_months)
else:
    completed_avg = 0.0

daily = get_daily_average(conn, days=365)

# --- Metrics ---
col1, col2, col3, col4, col5 = st.columns(5)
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
    st.metric("Monthly Average", f"${completed_avg:,.2f}",
              help=f"Average of {len(completed_months)} completed month(s)")
with col4:
    if daily["days"]:
        st.metric("Daily Average", f"${daily['average']:,.2f}",
                  help=f"Average per day over the last {daily['days']} day(s), "
                       f"since {daily['start_date']:%m/%d/%Y}")
    else:
        st.metric("Daily Average", "$0.00", help="No expense history yet")
with col5:
    st.metric("Expenses This Month", current_count)

# --- Monthly Trend ---
st.subheader("Monthly Trend (12 Months)")
monthly_by_type = get_monthly_totals_by_type(conn, months=12)
monthly_totals = get_monthly_totals(conn, months=12)
if monthly_by_type:
    type_df = pd.DataFrame(monthly_by_type)
    month_order = [r["month"] for r in monthly_totals]

    # Order types by overall total (largest at bottom of stack, smallest at top)
    overall_totals = type_df.groupby("type")["total"].sum().sort_values(ascending=False)
    type_order = list(overall_totals.index)

    # Compute segment share and midpoint y-position for labels
    totals_map = {r["month"]: float(r["total"]) for r in monthly_totals}
    type_df["month_total"] = type_df["month"].map(totals_map)
    type_df["pct"] = type_df["total"] / type_df["month_total"]
    # Rank types by amount within each month (1 = largest); only label segments
    # that are both in the top 5 by amount AND at least 5% of the month total
    type_df["rank"] = type_df.groupby("month")["total"].rank(ascending=False, method="first")
    type_df["segment_label"] = type_df.apply(
        lambda r: r["type"] if r["rank"] <= 8 and r["pct"] >= 0.02 else "", axis=1
    )

    # Sort by the same type order Altair will use for stacking, then compute midpoints
    type_df["type_sort"] = type_df["type"].map({t: i for i, t in enumerate(type_order)})
    type_df = type_df.sort_values(["month", "type_sort"]).reset_index(drop=True)
    type_df["y_top"] = type_df.groupby("month")["total"].cumsum()
    type_df["y_mid"] = type_df["y_top"] - type_df["total"] / 2

    # Stacked bars colored by expense type
    bars = alt.Chart(type_df).mark_bar(
        stroke="black",
        strokeWidth=2,
        opacity=0.7,
    ).encode(
        x=alt.X("month:N", title="Month", sort=month_order,
                axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold")),
        y=alt.Y("total:Q", title="Total ($)", stack="zero",
                axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold"),
                scale=alt.Scale(padding=40)),
        color=alt.Color("type:N", title="Type", sort=type_order,
                        legend=alt.Legend(titleFontWeight="bold", labelFontWeight="bold")),
        order=alt.Order("type_sort:Q"),
    )

    # Type labels centered inside segments (only large enough segments)
    segment_labels = alt.Chart(type_df).mark_text(
        fontWeight="bold",
        fontSize=11,
        color="black",
    ).encode(
        x=alt.X("month:N", sort=month_order),
        y=alt.Y("y_mid:Q", title=""),
        text="segment_label:N",
    )

    # Monthly total labels on top of each stacked bar
    totals_df = pd.DataFrame(monthly_totals)
    totals_df["total"] = totals_df["total"].apply(float)
    totals_df["label"] = totals_df["total"].apply(lambda v: f"${v:,.0f}")

    top_labels = alt.Chart(totals_df).mark_text(
        dy=-14,
        fontWeight="bold",
        fontSize=24,
    ).encode(
        x=alt.X("month:N", sort=month_order),
        y=alt.Y("total:Q"),
        text="label:N",
    )

    # Horizontal average line for completed months
    avg_line = alt.Chart(pd.DataFrame({"avg": [completed_avg]})).mark_rule(
        color="black",
        strokeWidth=1.5,
        strokeDash=[6, 4],
    ).encode(
        y="avg:Q",
    )

    avg_label = alt.Chart(pd.DataFrame({"avg": [completed_avg], "label": [f"Avg: ${completed_avg:,.0f}"]})).mark_text(
        align="left",
        dx=5,
        fontWeight="bold",
        fontSize=13,
    ).encode(
        y="avg:Q",
        text="label:N",
    )

    chart = (bars + segment_labels + top_labels + avg_line + avg_label).properties(
        height=800,
    ).configure_view(
        stroke="black",
        strokeWidth=2,
    )

    st.altair_chart(chart, use_container_width=True)
else:
    st.info("No expense data available yet.")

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
