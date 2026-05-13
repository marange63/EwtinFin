"""Admin page."""

from datetime import date

import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import (
    create_backup,
    delete_expenses_by_date_range,
    list_backups,
    restore_backup,
)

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

st.divider()

# --- Database Backup ---
st.subheader("Database Backup")

if st.button("Create Backup Now", use_container_width=True):
    backup_path = create_backup(conn)
    st.success(f"Backup created: {backup_path.name}")
    st.rerun()

# --- Existing Backups ---
st.subheader("Existing Backups")
backups = list_backups()

if backups:
    for b in backups:
        col1, col2, col3, col4 = st.columns([3, 2, 1, 1])
        with col1:
            st.text(b["filename"])
        with col2:
            st.text(b["created"].strftime("%Y-%m-%d %H:%M:%S"))
        with col3:
            st.text(f"{b['size_mb']:.2f} MB")
        with col4:
            if st.button("Restore", key=f"restore_{b['filename']}"):
                st.session_state["restore_target"] = b
else:
    st.info("No backups found.")


@st.dialog("Confirm Restore")
def confirm_restore_dialog(backup: dict) -> None:
    """Confirmation dialog for restoring a backup."""
    st.warning(f"This will replace the current database with: **{backup['filename']}**")
    st.warning("This action cannot be undone. Consider creating a backup first.")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Restore", type="primary", use_container_width=True):
            restore_backup(conn, backup["path"])
            st.cache_resource.clear()
            del st.session_state["restore_target"]
            st.success("Database restored successfully. Reloading...")
            st.rerun()
    with col2:
        if st.button("Cancel", use_container_width=True):
            del st.session_state["restore_target"]
            st.rerun()


if "restore_target" in st.session_state:
    confirm_restore_dialog(st.session_state["restore_target"])
