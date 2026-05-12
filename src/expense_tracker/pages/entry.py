"""Expense Entry page."""

from datetime import date
from decimal import Decimal

import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import get_all_types, get_recent_expenses, insert_expense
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
        selected_freq = st.selectbox("Frequency", options=freq_display)

    subtype = st.text_input("SubType")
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
            try:
                insert_expense(conn, expense)
                st.success(f"Expense of ${amount:.2f} added successfully!")
            except Exception as e:
                st.error(f"Error adding expense: {e}")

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
