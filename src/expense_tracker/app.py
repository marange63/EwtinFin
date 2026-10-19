"""Streamlit application entry point."""

import streamlit as st

from expense_tracker.db import get_connection, init_db


@st.cache_resource
def _get_db_connection():
    """Get a cached database connection."""
    conn = get_connection()
    init_db(conn)
    return conn


def main() -> None:
    """Configure and run the multi-page Streamlit app."""
    st.set_page_config(
        page_title="Expense Tracker",
        page_icon="$",
        layout="wide",
    )

    # Initialize DB connection
    _get_db_connection()

    # Define pages
    dashboard_page = st.Page("pages/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True)
    entry_page = st.Page("pages/entry.py", title="Expense Entry", icon=":material/add_circle:")
    types_page = st.Page("pages/types.py", title="Type Management", icon=":material/category:")
    query_page = st.Page("pages/query.py", title="Query & Reports", icon=":material/bar_chart:")
    cumulative_page = st.Page("pages/cumulative.py", title="Cumulative", icon=":material/show_chart:")
    ytd_page = st.Page("pages/ytd.py", title="YTD Summary", icon=":material/calendar_month:")
    import_page = st.Page("pages/import_csv.py", title="CSV Import", icon=":material/upload_file:")
    admin_page = st.Page("pages/admin.py", title="Admin", icon=":material/settings:")

    nav = st.navigation([dashboard_page, entry_page, types_page, query_page, cumulative_page, ytd_page,
                         import_page, admin_page])
    nav.run()


if __name__ == "__main__":
    main()
