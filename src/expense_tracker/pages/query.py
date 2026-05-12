"""Query & Reports page."""

from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import get_all_types
from expense_tracker.models import VALID_FREQUENCIES
from expense_tracker.reports import FilterParams, GroupingConfig, execute_report

conn = _get_db_connection()

st.header("Query & Reports")

# --- Filters ---
with st.expander("Filters", expanded=True):
    col1, col2 = st.columns(2)

    with col1:
        # Date range - default YTD
        current_year_start = date(date.today().year, 1, 1)
        date_from = st.date_input("Start date", value=current_year_start)
        date_to = st.date_input("End date", value=date.today())

    with col2:
        amount_min = st.number_input("Min amount ($)", min_value=0.0, value=0.0, step=0.01)
        amount_max = st.number_input("Max amount ($)", min_value=0.0, value=0.0, step=0.01,
                                     help="Leave at 0 for no upper limit")

    # Type filter
    types = get_all_types(conn)
    type_options = {t.name: t.id for t in types}
    all_types = st.checkbox("All types", value=True)
    if all_types:
        selected_types: list[str] = []
    else:
        selected_types = st.multiselect("Select types", options=list(type_options.keys()))

    # Frequency filter
    all_freqs = st.checkbox("All frequencies", value=True)
    if all_freqs:
        selected_freqs: list[str] = []
    else:
        selected_freqs = st.multiselect(
            "Select frequencies",
            options=[f.capitalize() for f in VALID_FREQUENCIES],
        )

# --- Grouping ---
st.subheader("Grouping")
detail_mode = st.checkbox("Show individual records (Detail)")

available_dimensions = ["Type", "SubType", "Frequency", "Month", "Quarter", "Year"]
if detail_mode:
    selected_dimensions: list[str] = []
else:
    selected_dimensions = st.multiselect(
        "Group by (order matters)",
        options=available_dimensions,
        default=[],
    )

# --- Execute ---
if st.button("Run Report", use_container_width=True):
    # Build filter params
    filters = FilterParams(
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
        amount_min=Decimal(str(amount_min)) if amount_min > 0 else None,
        amount_max=Decimal(str(amount_max)) if amount_max > 0 else None,
        type_ids=[type_options[n] for n in selected_types] if selected_types else None,
        frequencies=[f.lower() for f in selected_freqs] if selected_freqs else None,
    )

    grouping = GroupingConfig(
        dimensions=[d.lower() for d in selected_dimensions],
        detail=detail_mode,
    )

    df = execute_report(conn, filters, grouping)

    if df.empty:
        st.warning("No data matches the selected filters.")
    elif detail_mode:
        display_df = df.copy()
        if "amount" in display_df.columns:
            display_df["amount"] = display_df["amount"].apply(lambda x: f"${x:.2f}")

        st.subheader(f"Results ({len(df)} record(s))")
        st.dataframe(display_df, use_container_width=True, hide_index=True)

        total_sum = Decimal(str(df["amount"].apply(float).sum()))
        st.markdown(f"**Total:** {len(df)} record(s) | Sum: ${total_sum:.2f}")

        csv_data = df.to_csv(index=False)
        st.download_button(
            "Export results to CSV",
            data=csv_data,
            file_name="expense_detail.csv",
            mime="text/csv",
        )
    else:
        # Format money columns for display
        display_df = df.copy()
        money_cols = ["sum", "min", "max", "mean"]
        for col in money_cols:
            if col in display_df.columns:
                display_df[col] = display_df[col].apply(lambda x: f"${x:.2f}")

        # Grand total row
        if not df.empty and "count" in df.columns:
            total_count = int(df["count"].sum())
            total_sum = Decimal(str(df["sum"].apply(float).sum()))
            total_min = Decimal(str(df["min"].apply(float).min()))
            total_max = Decimal(str(df["max"].apply(float).max()))
            total_mean = Decimal(str(round(df["mean"].apply(float).mean(), 2)))

            st.subheader("Results")
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            st.markdown(
                f"**Grand Total:** Count: {total_count} | "
                f"Sum: ${total_sum:.2f} | "
                f"Min: ${total_min:.2f} | "
                f"Max: ${total_max:.2f} | "
                f"Mean: ${total_mean:.2f}"
            )

        # Chart
        st.subheader("Chart")
        if selected_dimensions:
            chart_df = df.copy()
            chart_df["sum"] = chart_df["sum"].apply(float)

            first_dim = selected_dimensions[0].lower()
            if first_dim in ("month", "quarter", "year"):
                # Time-based: line chart
                st.line_chart(chart_df.set_index(first_dim)["sum"])
            else:
                # Categorical: bar chart
                st.bar_chart(chart_df.set_index(first_dim)["sum"])
        else:
            st.info("Add grouping dimensions to see a chart.")

        # CSV Export
        csv_data = df.to_csv(index=False)
        st.download_button(
            "Export results to CSV",
            data=csv_data,
            file_name="expense_report.csv",
            mime="text/csv",
        )
