"""Expense Entry page."""

from datetime import date
from decimal import Decimal

import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import (
    find_duplicates,
    get_all_types,
    get_distinct_subtypes,
    get_recent_expenses,
    insert_expense,
)
from expense_tracker.models import Expense, VALID_FREQUENCIES

conn = _get_db_connection()

st.header("Add Expense")

with st.form("expense_form", clear_on_submit=True):
    col1, col2 = st.columns(2)

    with col1:
        expense_date = st.date_input("Date", value=date.today())
        amount_str = st.text_input("Amount ($)")

    with col2:
        types = get_all_types(conn)
        type_options = {t.name: t.id for t in types}
        selected_type = st.selectbox("Type", options=list(type_options.keys()))

        freq_display = [f.capitalize() for f in VALID_FREQUENCIES]
        selected_freq = st.selectbox(
            "Frequency", options=freq_display, index=freq_display.index("Ongoing")
        )

    # SubType: both widgets are always shown because st.form does not re-run on
    # inner widget changes, so a conditional "Enter new" text input would never
    # appear. If the user types a new value it wins; otherwise we use the
    # selected existing one.
    existing_subtypes = get_distinct_subtypes(conn)
    if existing_subtypes:
        sub_col1, sub_col2 = st.columns(2)
        with sub_col1:
            selected_subtype = st.selectbox(
                "SubType (existing)", options=[""] + existing_subtypes
            )
        with sub_col2:
            new_subtype = st.text_input("Or enter new SubType")
        subtype = new_subtype.strip() or selected_subtype
    else:
        subtype = st.text_input("SubType").strip()

    submitted = st.form_submit_button("Add Expense", use_container_width=True)

if submitted:
    # Validate amount
    amount_val = amount_str.strip().replace("$", "").replace(",", "")
    if not amount_val:
        st.error("Please enter an amount.")
    else:
        try:
            amount = Decimal(amount_val)
        except Exception:
            amount = None
            st.error(f"Invalid amount: '{amount_str}'")

        if amount is not None and amount == 0:
            st.error("Amount cannot be zero.")
        elif amount is not None and not selected_type:
            st.error("Please select an expense type.")
        elif amount is not None and not subtype:
            st.error("Please enter a subtype.")
        elif amount is not None:
            expense = Expense(
                id=None,
                expense_date=expense_date.isoformat(),
                amount=amount,
                type_id=type_options[selected_type],
                frequency=selected_freq.lower(),  # type: ignore[union-attr]
                subtype=subtype,
            )
            # Check for duplicates before inserting
            dupes = find_duplicates(
                conn, expense.expense_date, expense.amount, expense.type_id
            )
            if dupes:
                st.session_state["pending_expense"] = expense
                st.session_state["duplicate_matches"] = dupes
            else:
                try:
                    insert_expense(conn, expense)
                    st.success(f"Expense of ${amount:.2f} added successfully!")
                except Exception as e:
                    st.error(f"Error adding expense: {e}")

# Duplicate warning flow
if "pending_expense" in st.session_state:
    dupes = st.session_state["duplicate_matches"]
    st.warning(
        f"Found {len(dupes)} potential duplicate(s) with the same date, amount, and type:"
    )
    dupe_data = [
        {
            "Date": d.expense_date,
            "Amount": f"${d.amount:.2f}",
            "Type": d.type_name,
            "Frequency": d.frequency.capitalize(),
            "SubType": d.subtype,
        }
        for d in dupes
    ]
    st.dataframe(dupe_data, use_container_width=True, hide_index=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Submit Anyway", use_container_width=True):
            try:
                insert_expense(conn, st.session_state["pending_expense"])
                st.success(
                    f"Expense of ${st.session_state['pending_expense'].amount:.2f} added successfully!"
                )
            except Exception as e:
                st.error(f"Error adding expense: {e}")
            del st.session_state["pending_expense"]
            del st.session_state["duplicate_matches"]
            st.rerun()
    with col2:
        if st.button("Cancel", use_container_width=True):
            del st.session_state["pending_expense"]
            del st.session_state["duplicate_matches"]
            st.rerun()

# Show recent expenses
st.subheader("Recent Expenses")
recent = get_recent_expenses(conn, limit=10)
if recent:
    data = [
        {
            "Date": e.expense_date,
            "Amount": f"${e.amount:.2f}",
            "Type": e.type_name,
            "Frequency": e.frequency.capitalize(),
            "SubType": e.subtype,
        }
        for e in recent
    ]
    st.dataframe(data, use_container_width=True, hide_index=True)
else:
    st.info("No expenses recorded yet.")
