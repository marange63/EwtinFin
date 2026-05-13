"""Query & Reports page."""

import io
from datetime import date, timedelta
from decimal import Decimal

import altair as alt
import pandas as pd
import streamlit as st

# CSS to center all dataframe cell text
st.markdown(
    """
    <style>
    [data-testid="stDataFrame"] td, [data-testid="stDataFrame"] th {
        text-align: center !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

from expense_tracker.app import _get_db_connection
from expense_tracker.db import get_all_types, get_distinct_subtypes, update_expense
from expense_tracker.models import Expense, VALID_FREQUENCIES
from expense_tracker.reports import FilterParams, GroupingConfig, execute_report

conn = _get_db_connection()


@st.dialog("Edit Expense")
def edit_expense_dialog(row_data: dict) -> None:
    """Modal dialog for editing an expense record."""
    types = get_all_types(conn)
    type_options = {t.name: t.id for t in types}
    type_names = list(type_options.keys())

    orig_date = row_data["date"]
    orig_amount = float(row_data["amount"])
    orig_type = row_data["type"]
    orig_subtype = row_data["subtype"]
    orig_frequency = row_data["frequency"]

    edit_date = st.date_input("Date", value=date.fromisoformat(orig_date))
    edit_amount = st.number_input("Amount ($)", value=orig_amount, step=0.01, format="%.2f")
    edit_type = st.selectbox("Type", options=type_names, index=type_names.index(orig_type))
    freq_options = [f.capitalize() for f in VALID_FREQUENCIES]
    edit_frequency = st.selectbox(
        "Frequency", options=freq_options,
        index=freq_options.index(orig_frequency.capitalize()),
    )
    edit_subtype = st.text_input("SubType", value=orig_subtype)

    has_changes = (
        edit_date.isoformat() != orig_date
        or edit_amount != orig_amount
        or edit_type != orig_type
        or edit_subtype != orig_subtype
        or edit_frequency.lower() != orig_frequency.lower()
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Commit", disabled=not has_changes, use_container_width=True, type="primary"):
            expense = Expense(
                id=int(row_data["id"]),
                expense_date=edit_date.isoformat(),
                amount=Decimal(str(edit_amount)),
                type_id=type_options[edit_type],
                frequency=edit_frequency.lower(),
                subtype=edit_subtype,
            )
            update_expense(conn, expense)
            del st.session_state["report_df"]
            st.session_state["edit_dismissed"] = True
            st.rerun()
    with col2:
        if st.button("Cancel", use_container_width=True):
            st.session_state["edit_dismissed"] = True
            st.rerun()


st.header("Query & Reports")

# --- Filters ---
with st.expander("Filters", expanded=True):
    # Date range presets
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

    col1, col2 = st.columns(2)

    if range_option == "Custom Range":
        with col1:
            date_from = st.date_input("Start date", value=date(today.year, 1, 1))
            date_to = st.date_input("End date", value=today)
    else:
        with col1:
            st.text(f"From: {date_from.isoformat()}")
            st.text(f"To: {date_to.isoformat()}")

    with col2:
        min_check_col, min_input_col = st.columns([1, 4])
        with min_check_col:
            st.write("")
            st.write("")
            use_amount_min = st.checkbox("Use", value=False, key="use_amount_min")
        with min_input_col:
            amount_min = st.number_input(
                "Min amount ($)", value=-20000.0, step=0.01, disabled=not use_amount_min,
            )

        max_check_col, max_input_col = st.columns([1, 4])
        with max_check_col:
            st.write("")
            st.write("")
            use_amount_max = st.checkbox("Use", value=False, key="use_amount_max")
        with max_input_col:
            amount_max = st.number_input(
                "Max amount ($)", value=20000.0, step=0.01, disabled=not use_amount_max,
            )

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

pivot_mode = False
if not detail_mode and len(selected_dimensions) >= 2:
    pivot_mode = st.checkbox("Pivot mode")

# --- Execute ---
if st.button("Run Report", use_container_width=True):
    # Build filter params
    filters = FilterParams(
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
        amount_min=Decimal(str(amount_min)) if use_amount_min else None,
        amount_max=Decimal(str(amount_max)) if use_amount_max else None,
        type_ids=[type_options[n] for n in selected_types] if selected_types else None,
        frequencies=[f.lower() for f in selected_freqs] if selected_freqs else None,
        subtype=subtype_filter.strip() or None,
    )

    grouping = GroupingConfig(
        dimensions=[d.lower() for d in selected_dimensions],
        detail=detail_mode,
    )

    df = execute_report(conn, filters, grouping)
    st.session_state["report_df"] = df
    st.session_state["report_detail"] = detail_mode
    st.session_state["report_dimensions"] = list(selected_dimensions)
    st.session_state["report_pivot"] = pivot_mode

# --- Display results from session state ---
df = st.session_state.get("report_df")
if df is not None:
    detail_mode = st.session_state["report_detail"]
    selected_dimensions = st.session_state["report_dimensions"]
    pivot_mode = st.session_state["report_pivot"]

    if df.empty:
        st.warning("No data matches the selected filters.")
    elif detail_mode:
        display_df = df.copy()
        if "amount" in display_df.columns:
            display_df["amount"] = display_df["amount"].apply(float)

        st.subheader(f"Results ({len(df)} record(s))")
        st.caption("Click a row to edit")
        # Clear selection if dialog was dismissed
        if st.session_state.pop("edit_dismissed", False):
            st.session_state["detail_table"] = {"selection": {"rows": [], "columns": []}}

        event = st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="detail_table",
            column_config={
                "id": None,
                "type_id": None,
                "amount": st.column_config.NumberColumn(format="$%,.2f"),
            },
        )

        # Open edit dialog when a row is selected
        selected_rows = event.selection.rows
        if selected_rows:
            row_idx = selected_rows[0]
            row_data = df.iloc[row_idx].to_dict()
            edit_expense_dialog(row_data)

        total_sum = Decimal(str(df["amount"].apply(float).sum()))
        st.markdown(f"**Total:** {len(df)} record(s) | Sum: ${total_sum:,.2f}")

        csv_data = df.to_csv(index=False)
        export_col1, export_col2 = st.columns(2)
        with export_col1:
            st.download_button(
                "Export to CSV",
                data=csv_data,
                file_name="expense_detail.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with export_col2:
            excel_buf = io.BytesIO()
            display_df.to_excel(excel_buf, index=False, engine="openpyxl")
            excel_buf.seek(0)
            st.download_button(
                "Export to Excel",
                data=excel_buf,
                file_name="expense_detail.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
    elif pivot_mode and len(selected_dimensions) >= 2:
        # --- Pivot mode ---
        dims_lower = [d.lower() for d in selected_dimensions]
        slicer_dims = dims_lower[:-2]
        row_dim = dims_lower[-2]
        col_dim = dims_lower[-1]

        pivot_df = df.copy()
        pivot_df["sum"] = pivot_df["sum"].apply(float)

        # Slicer dropdowns for dimensions before the last two
        if slicer_dims:
            st.subheader("Slice by")
            slicer_cols = st.columns(len(slicer_dims))
            for i, dim in enumerate(slicer_dims):
                with slicer_cols[i]:
                    unique_vals = sorted(pivot_df[dim].unique())
                    selected_val = st.selectbox(dim.capitalize(), options=unique_vals, key=f"slicer_{dim}")
                    pivot_df = pivot_df[pivot_df[dim] == selected_val]

        # Build pivot table
        pivot_table = pivot_df.pivot_table(
            index=row_dim, columns=col_dim, values="sum",
            aggfunc="sum", fill_value=0,
        )

        # Compute row and column totals for sorting
        row_totals = pivot_table.sum(axis=1)
        col_totals = pivot_table.sum(axis=0)

        # Sort rows and columns descending by total amount
        pivot_table = pivot_table.loc[row_totals.sort_values(ascending=False).index]
        pivot_table = pivot_table[col_totals.sort_values(ascending=False).index]

        # Compute totals for display
        has_row_totals = len(pivot_table.columns) > 1
        has_col_totals = len(pivot_table.index) > 1

        # Add row totals as first column (stays visible next to frozen index)
        if has_row_totals:
            pivot_table.insert(0, "Total", pivot_table.sum(axis=1))

        # Extract column totals row to display separately (always visible below table)
        col_totals_row = None
        if has_col_totals:
            col_totals_row = pivot_table.sum(axis=0)
            # If row totals column exists, recompute its value as grand total
            if has_row_totals:
                col_totals_row["Total"] = pivot_table.drop(columns=["Total"]).sum().sum()

        # Format main table as currency (zeros display as blank)
        fmt = lambda v: f"${v:,.2f}" if v != 0 else ""
        display_pivot = pivot_table.apply(lambda x: x.apply(fmt))

        st.subheader("Pivot Table")
        st.markdown(f"**Rows:** {row_dim.capitalize()} | **Columns:** {col_dim.capitalize()}")
        st.dataframe(display_pivot, use_container_width=True)

        # Column totals displayed below the table so they're always visible
        if col_totals_row is not None:
            display_totals = col_totals_row.to_frame("Total").T
            display_totals = display_totals.apply(lambda x: x.apply(fmt))
            st.dataframe(display_totals, use_container_width=True)

        # --- Chart ---
        st.subheader("Chart")
        if pivot_df.empty:
            st.info("No data for the selected slicer values.")
        else:
            chart_df = pivot_df[[row_dim, col_dim, "sum"]].copy()

            # Date dims (month/quarter/year) sort chronologically; others by total desc
            date_dims = {"month", "quarter", "year"}
            row_totals_chart = chart_df.groupby(row_dim)["sum"].sum()
            col_totals_chart = chart_df.groupby(col_dim)["sum"].sum()
            row_order = (
                sorted(row_totals_chart.index)
                if row_dim in date_dims
                else list(row_totals_chart.sort_values(ascending=False).index)
            )
            col_order = (
                sorted(col_totals_chart.index)
                if col_dim in date_dims
                else list(col_totals_chart.sort_values(ascending=False).index)
            )

            # Segment labels: top 8 by amount within row AND >= 2% of the row total
            chart_df["row_total"] = chart_df[row_dim].map(row_totals_chart)
            chart_df["pct"] = chart_df["sum"] / chart_df["row_total"]
            chart_df["rank"] = chart_df.groupby(row_dim)["sum"].rank(
                ascending=False, method="first"
            )
            chart_df["segment_label"] = chart_df.apply(
                lambda r: str(r[col_dim]) if r["rank"] <= 8 and r["pct"] >= 0.02 else "",
                axis=1,
            )

            # Stack order matches col_order so cumsum/midpoints line up with Altair
            chart_df["col_sort"] = chart_df[col_dim].map(
                {c: i for i, c in enumerate(col_order)}
            )
            chart_df = chart_df.sort_values([row_dim, "col_sort"]).reset_index(drop=True)
            chart_df["y_top"] = chart_df.groupby(row_dim)["sum"].cumsum()
            chart_df["y_mid"] = chart_df["y_top"] - chart_df["sum"] / 2

            bars = alt.Chart(chart_df).mark_bar(
                stroke="black",
                strokeWidth=1,
            ).encode(
                x=alt.X(f"{row_dim}:N", title=row_dim.capitalize(), sort=row_order,
                        axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold")),
                y=alt.Y("sum:Q", title="Total ($)", stack="zero",
                        axis=alt.Axis(labelFontWeight="bold", titleFontWeight="bold"),
                        scale=alt.Scale(padding=20)),
                color=alt.Color(f"{col_dim}:N", title=col_dim.capitalize(), sort=col_order,
                                legend=alt.Legend(titleFontWeight="bold",
                                                  labelFontWeight="bold")),
                order=alt.Order("col_sort:Q"),
            )

            segment_labels = alt.Chart(chart_df).mark_text(
                fontWeight="bold",
                fontSize=11,
                color="black",
            ).encode(
                x=alt.X(f"{row_dim}:N", sort=row_order),
                y=alt.Y("y_mid:Q", title=""),
                text="segment_label:N",
            )

            row_totals_df = row_totals_chart.reset_index()
            row_totals_df.columns = [row_dim, "total"]
            row_totals_df["label"] = row_totals_df["total"].apply(lambda v: f"${v:,.0f}")

            top_labels = alt.Chart(row_totals_df).mark_text(
                dy=-10,
                fontWeight="bold",
                fontSize=16,
            ).encode(
                x=alt.X(f"{row_dim}:N", sort=row_order),
                y=alt.Y("total:Q"),
                text="label:N",
            )

            chart = (bars + segment_labels + top_labels).properties(
                height=1000,
            ).configure_view(
                stroke="black",
                strokeWidth=2,
            )

            st.altair_chart(chart, use_container_width=True)

        # Export
        csv_data = pivot_table.to_csv()
        export_col1, export_col2 = st.columns(2)
        with export_col1:
            st.download_button(
                "Export to CSV",
                data=csv_data,
                file_name="expense_pivot.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with export_col2:
            excel_buf = io.BytesIO()
            pivot_table.to_excel(excel_buf, engine="openpyxl")
            excel_buf.seek(0)
            st.download_button(
                "Export to Excel",
                data=excel_buf,
                file_name="expense_pivot.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
    else:
        # --- Flat grouped table ---
        display_df = df.copy()
        money_cols = ["sum", "min", "max", "mean"]
        for col in money_cols:
            if col in display_df.columns:
                display_df[col] = display_df[col].apply(float)

        # Grand total row
        if not df.empty and "count" in df.columns:
            total_count = int(df["count"].sum())
            total_sum = Decimal(str(df["sum"].apply(float).sum()))
            total_min = Decimal(str(df["min"].apply(float).min()))
            total_max = Decimal(str(df["max"].apply(float).max()))
            total_mean = Decimal(str(round(df["mean"].apply(float).mean(), 2)))

            money_col_config = {
                col: st.column_config.NumberColumn(format="$%,.2f")
                for col in money_cols
                if col in display_df.columns
            }
            st.subheader("Results")
            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True,
                column_config=money_col_config,
            )

            st.markdown(
                f"**Grand Total:** Count: {total_count} | "
                f"Sum: ${total_sum:,.2f} | "
                f"Min: ${total_min:,.2f} | "
                f"Max: ${total_max:,.2f} | "
                f"Mean: ${total_mean:,.2f}"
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

        # Export
        csv_data = df.to_csv(index=False)
        export_col1, export_col2 = st.columns(2)
        with export_col1:
            st.download_button(
                "Export to CSV",
                data=csv_data,
                file_name="expense_report.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with export_col2:
            excel_buf = io.BytesIO()
            display_df.to_excel(excel_buf, index=False, engine="openpyxl")
            excel_buf.seek(0)
            st.download_button(
                "Export to Excel",
                data=excel_buf,
                file_name="expense_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
