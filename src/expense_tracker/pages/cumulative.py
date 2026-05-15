"""Cumulative Expenses page — running total + per-expense bar chart."""

from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import get_all_types, get_distinct_subtypes
from expense_tracker.reports import FilterParams, GroupingConfig, execute_report

conn = _get_db_connection()

st.header("Cumulative Expenses")

# --- Filters ---
with st.expander("Filters", expanded=True):
    today = date.today()
    range_option = st.selectbox(
        "Date range",
        options=["Year to Date", "Quarter to Date", "Month to Date", "Week to Date", "Custom Range"],
    )

    if range_option == "Year to Date":
        date_from = date(today.year, 1, 1)
        date_to = today
    elif range_option == "Quarter to Date":
        quarter_month = ((today.month - 1) // 3) * 3 + 1
        date_from = date(today.year, quarter_month, 1)
        date_to = today
    elif range_option == "Month to Date":
        date_from = date(today.year, today.month, 1)
        date_to = today
    elif range_option == "Week to Date":
        date_from = today - timedelta(days=today.weekday())
        date_to = today
    else:
        date_from = None
        date_to = None

    if range_option == "Custom Range":
        col1, col2 = st.columns(2)
        with col1:
            date_from = st.date_input("Start date", value=date(today.year, 1, 1))
        with col2:
            date_to = st.date_input("End date", value=today)
    else:
        st.text(f"From: {date_from.isoformat()}   To: {date_to.isoformat()}")

    # Type filter
    types = get_all_types(conn)
    type_options = {t.name: t.id for t in types}
    all_types = st.checkbox("All types", value=True)
    if all_types:
        selected_types: list[str] = []
    else:
        selected_types = st.multiselect("Select types", options=list(type_options.keys()))

    # Subtype filter
    existing_subtypes = get_distinct_subtypes(conn)
    if existing_subtypes:
        subtype_options = ["All subtypes"] + existing_subtypes + ["-- Custom filter --"]
        selected_subtype_filter = st.selectbox("SubType filter", options=subtype_options)
        if selected_subtype_filter == "All subtypes":
            subtype_filter = ""
        elif selected_subtype_filter == "-- Custom filter --":
            subtype_filter = st.text_input("Custom SubType filter", value="")
        else:
            subtype_filter = selected_subtype_filter
    else:
        subtype_filter = st.text_input("SubType filter", value="", help="Leave blank for all subtypes")

# --- Fetch data ---
filters = FilterParams(
    date_from=date_from.isoformat() if date_from else None,
    date_to=date_to.isoformat() if date_to else None,
    type_ids=[type_options[n] for n in selected_types] if selected_types else None,
    subtype=subtype_filter.strip() or None,
)
df = execute_report(conn, filters, GroupingConfig(detail=True))

if df.empty:
    st.info("No expenses match the selected filters.")
    st.stop()

# Prepare data
df = df.copy()
df["date"] = pd.to_datetime(df["date"])
df["amount"] = df["amount"].apply(float)

df_sorted = df.sort_values("date").reset_index(drop=True)
df_sorted["cumulative"] = df_sorted["amount"].cumsum()

# --- Top chart: cumulative line ---
st.subheader("Cumulative Total Over Time")
cum_line = alt.Chart(df_sorted).mark_line(
    point=True,
    strokeWidth=2,
    color="#1f4e79",
).encode(
    x=alt.X("date:T", title="Date",
            axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold")),
    y=alt.Y("cumulative:Q", title="Cumulative Total ($)",
            axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold")),
    tooltip=[
        alt.Tooltip("date:T", title="Date"),
        alt.Tooltip("type:N", title="Type"),
        alt.Tooltip("subtype:N", title="SubType"),
        alt.Tooltip("amount:Q", title="Amount", format="$,.2f"),
        alt.Tooltip("cumulative:Q", title="Running Total", format="$,.2f"),
    ],
)

# Label the final cumulative point with its dollar value
final_row = df_sorted.iloc[[-1]].copy()
final_row["label"] = final_row["cumulative"].apply(lambda v: f"${v:,.2f}")
final_label = alt.Chart(final_row).mark_text(
    align="right",
    dx=-8,
    dy=-12,
    fontWeight="bold",
    fontSize=14,
    color="#1f4e79",
).encode(
    x="date:T",
    y="cumulative:Q",
    text="label:N",
)

cum_chart = (cum_line + final_label).properties(height=400).configure_view(
    stroke="black",
    strokeWidth=2,
)

st.altair_chart(cum_chart, use_container_width=True)

# --- Bottom chart: per-expense bars stacked by type ---
st.subheader("Individual Expenses Over Time")
subtype_order = list(
    df.groupby("subtype")["amount"].sum().sort_values(ascending=False).index
)

bars = alt.Chart(df).mark_bar(
    opacity=0.7,
    stroke="black",
    strokeWidth=1,
).encode(
    x=alt.X("date:T", title="Date",
            axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold")),
    y=alt.Y("amount:Q", title="Expense Amount ($)", stack="zero",
            axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold")),
    color=alt.Color("subtype:N", title="SubType", sort=subtype_order,
                    legend=alt.Legend(titleFontWeight="bold", labelFontWeight="bold")),
    tooltip=[
        alt.Tooltip("date:T", title="Date"),
        alt.Tooltip("type:N", title="Type"),
        alt.Tooltip("subtype:N", title="SubType"),
        alt.Tooltip("amount:Q", title="Amount", format="$,.2f"),
    ],
).properties(height=400).configure_view(
    stroke="black",
    strokeWidth=2,
)

st.altair_chart(bars, use_container_width=True)

# --- Summary ---
total_amount = df["amount"].sum()
st.markdown(f"**{len(df)} expense(s)** | Total: ${total_amount:,.2f}")
