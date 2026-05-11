"""Type Management page."""

import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import (
    delete_type,
    expense_count_for_type,
    get_all_types,
    insert_type,
    update_type,
)

conn = _get_db_connection()

st.header("Manage Expense Types")

# Add new type
st.subheader("Add New Type")
with st.form("add_type_form", clear_on_submit=True):
    new_name = st.text_input("Name (required)")
    new_desc = st.text_input("Description (optional)")
    add_submitted = st.form_submit_button("Add Type")

if add_submitted:
    if not new_name.strip():
        st.error("Name is required.")
    else:
        try:
            insert_type(conn, new_name.strip(), new_desc.strip() or None)
            st.success(f"Type '{new_name.strip()}' added!")
            st.rerun()
        except Exception as e:
            if "UNIQUE" in str(e):
                st.error(f"Type '{new_name.strip()}' already exists.")
            else:
                st.error(f"Error: {e}")

# List existing types
st.subheader("Existing Types")
types = get_all_types(conn)

if not types:
    st.info("No expense types found.")
else:
    for t in types:
        with st.expander(f"{t.name}", expanded=False):
            exp_count = expense_count_for_type(conn, t.id)  # type: ignore[arg-type]

            with st.form(f"edit_type_{t.id}"):
                edit_name = st.text_input("Name", value=t.name, key=f"name_{t.id}")
                edit_desc = st.text_input(
                    "Description", value=t.description or "", key=f"desc_{t.id}"
                )
                col1, col2 = st.columns(2)
                with col1:
                    save = st.form_submit_button("Save Changes")
                with col2:
                    delete = st.form_submit_button(
                        "Delete",
                        disabled=exp_count > 0,
                    )

            if exp_count > 0:
                st.caption(f"Cannot delete: {exp_count} expense(s) use this type.")

            if save:
                if not edit_name.strip():
                    st.error("Name cannot be empty.")
                else:
                    try:
                        update_type(conn, t.id, edit_name.strip(), edit_desc.strip() or None)  # type: ignore[arg-type]
                        st.success("Updated!")
                        st.rerun()
                    except Exception as e:
                        if "UNIQUE" in str(e):
                            st.error(f"Name '{edit_name.strip()}' already exists.")
                        else:
                            st.error(f"Error: {e}")

            if delete:
                try:
                    delete_type(conn, t.id)  # type: ignore[arg-type]
                    st.success(f"Type '{t.name}' deleted!")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
