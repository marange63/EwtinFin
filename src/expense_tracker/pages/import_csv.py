"""CSV Import page."""

import pandas as pd
import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.importer import ColumnMapping, import_csv, preview_csv

conn = _get_db_connection()

st.header("CSV Import")

uploaded_file = st.file_uploader("Upload CSV file", type=["csv"])

if uploaded_file is not None:
    # Read CSV headers
    try:
        df_full = pd.read_csv(uploaded_file)
        uploaded_file.seek(0)
    except Exception as e:
        st.error(f"Error reading CSV: {e}")
        st.stop()

    columns = list(df_full.columns)

    # Column mapping
    st.subheader("Column Mapping")
    col1, col2 = st.columns(2)

    with col1:
        date_col = st.selectbox("Date column", options=columns, index=0)
        amount_col = st.selectbox(
            "Amount column",
            options=columns,
            index=min(1, len(columns) - 1),
        )

    with col2:
        type_col = st.selectbox(
            "Type column",
            options=columns,
            index=min(2, len(columns) - 1),
        )
        frequency_col = st.selectbox(
            "Frequency column",
            options=columns,
            index=min(3, len(columns) - 1),
        )

    subtype_col = st.selectbox(
        "SubType column",
        options=columns,
        index=min(4, len(columns) - 1),
    )

    mapping = ColumnMapping(
        date_col=date_col,
        amount_col=amount_col,
        type_col=type_col,
        frequency_col=frequency_col,
        subtype_col=subtype_col,
    )

    # Preview
    st.subheader("Preview (first 10 rows)")
    try:
        preview_df = preview_csv(uploaded_file, mapping)
        st.dataframe(preview_df, use_container_width=True, hide_index=True)
    except Exception as e:
        st.error(f"Error generating preview: {e}")

    # Options
    auto_create = st.checkbox(
        "Auto-create missing expense types",
        value=False,
        help="If checked, unknown types in the CSV will be created automatically. "
        "Otherwise, rows with unknown types will be rejected.",
    )

    # Import
    if st.button("Import Data", use_container_width=True):
        with st.spinner("Importing..."):
            result = import_csv(conn, df_full, mapping, auto_create_types=auto_create)

        if result.errors:
            st.error(f"Import completed with errors ({len(result.errors)} issue(s)):")
            for err in result.errors[:50]:  # Show first 50 errors
                st.text(f"  - {err}")
            if len(result.errors) > 50:
                st.text(f"  ... and {len(result.errors) - 50} more errors")
        elif result.success_count > 0:
            st.success(f"Successfully imported {result.success_count} expense(s)!")

        if result.warnings:
            for warn in result.warnings:
                st.warning(warn)

        if result.created_types:
            st.info(f"Created new types: {', '.join(result.created_types)}")

        if result.success_count > 0:
            st.balloons()
else:
    st.info(
        "Upload a CSV file to get started. Expected format:\n\n"
        "```\ndate,amount,type,frequency,subtype\n"
        "2024-01-15,45.99,Groceries,weekly,Whole Foods\n```"
    )
