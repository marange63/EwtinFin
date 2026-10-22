"""YTD Summary page — year-to-date spending by category and month."""

import calendar
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from expense_tracker.app import _get_db_connection
from expense_tracker.db import get_ytd_totals_by_type

conn = _get_db_connection()

header_col, refresh_col = st.columns([6, 1])
with header_col:
    st.header("Year to Date Summary")
with refresh_col:
    st.write("")
    if st.button("Refresh", width="stretch"):
        st.rerun()

today = date.today()
month_end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
ytd_rows = get_ytd_totals_by_type(conn, as_of=today)
if not ytd_rows:
    st.info(f"No expenses recorded in {today.year} yet.")
    st.stop()

df = pd.DataFrame(ytd_rows)

# Categories ordered by YTD total, largest first; shared by both charts
type_totals = df.groupby("type")["total"].sum().sort_values(ascending=False)
type_order = list(type_totals.index)
ytd_total = float(type_totals.sum())

st.markdown(
    f"**Total: ${ytd_total:,.2f}** &nbsp;|&nbsp; 01/01/{today.year} through {month_end:%m/%d/%Y}"
)

# --- Horizontal stacked bar: YTD total by category ---
st.subheader("Spending by Category")
bar_df = type_totals.reset_index()
bar_df["row"] = "YTD"
bar_df["order"] = range(len(bar_df))
bar_df["pct"] = bar_df["total"] / ytd_total
bar_df["x_mid"] = bar_df["total"].cumsum() - bar_df["total"] / 2
# Label only segments wide enough to hold the text
bar_df["label"] = bar_df.apply(
    lambda r: f"{r['type']}\n${r['total']:,.0f}" if r["pct"] >= 0.06 else "", axis=1
)

segments = alt.Chart(bar_df).mark_bar(
    stroke="black",
    strokeWidth=2,
    opacity=0.8,
).encode(
    x=alt.X("total:Q", title="YTD Total ($)", stack="zero",
            scale=alt.Scale(domain=[0, ytd_total], nice=False),
            axis=alt.Axis(format="$,.0f", labelFontWeight="bold", titleFontWeight="bold")),
    y=alt.Y("row:N", axis=None),
    color=alt.Color("type:N", title="Type",
                    scale=alt.Scale(domain=type_order, scheme="tableau20"),
                    legend=alt.Legend(orient="bottom", columns=5,
                                      titleFontWeight="bold", labelFontWeight="bold")),
    order=alt.Order("order:Q"),
    tooltip=[
        alt.Tooltip("type:N", title="Type"),
        alt.Tooltip("total:Q", title="YTD Total", format="$,.2f"),
        alt.Tooltip("pct:Q", title="Share", format=".1%"),
    ],
)

segment_labels = alt.Chart(bar_df).mark_text(
    fontWeight="bold",
    fontSize=12,
    color="black",
    lineBreak="\n",
).encode(
    x="x_mid:Q",
    y=alt.Y("row:N", axis=None),
    text="label:N",
)

# Streamlit defaults to autosize "fit", which squeezes the axis and legend into
# the height and collapses the bar; fit-x keeps a fixed bar height instead
fit_width = alt.AutoSizeParams(type="fit-x", contains="padding")

bar_chart = (segments + segment_labels).properties(
    height=100,
    autosize=fit_width,
).configure_view(
    stroke="black",
    strokeWidth=2,
)

st.altair_chart(bar_chart, width="stretch")

# --- Heatmap grid: categories x months ---
st.subheader("Monthly Breakdown")
months = [f"{today.year}-{m:02d}" for m in range(1, today.month + 1)]
month_labels = {m: date(today.year, int(m[5:]), 1).strftime("%b") for m in months}
total_col = "YTD Total"
total_row = "All Types"

grid = (
    df.pivot_table(index="type", columns="month", values="total", aggfunc="sum", fill_value=0)
    .reindex(index=type_order, columns=months, fill_value=0)
    .rename(columns=month_labels)
)
max_cell = float(grid.to_numpy().max())
grid[total_col] = grid.sum(axis=1)
grid.loc[total_row] = grid.sum(axis=0)

row_order = type_order + [total_row]
col_order = list(month_labels.values()) + [total_col]

cells = grid.reset_index(names="type").melt(id_vars="type", var_name="column", value_name="total")
cells["is_total"] = (cells["type"] == total_row) | (cells["column"] == total_col)
cells["label"] = cells["total"].apply(lambda v: f"${v:,.0f}" if v else "")

base = alt.Chart(cells).encode(
    x=alt.X("column:N", sort=col_order, title=None,
            axis=alt.Axis(orient="top", labelAngle=0, labelFontWeight="bold",
                          labelFontSize=13, ticks=False, domain=False)),
    y=alt.Y("type:N", sort=row_order, title=None,
            axis=alt.Axis(labelFontWeight="bold", labelFontSize=13, ticks=False, domain=False)),
    tooltip=[
        alt.Tooltip("type:N", title="Type"),
        alt.Tooltip("column:N", title="Month"),
        alt.Tooltip("total:Q", title="Total", format="$,.2f"),
    ],
)

# Month cells shaded by amount (empty months stay light gray); totals get a
# neutral fill so they don't swamp the color scale
month_cells = base.transform_filter("!datum.is_total").mark_rect(
    stroke="white",
    strokeWidth=2,
).encode(
    color=alt.condition(
        "datum.total > 0",
        alt.Color("total:Q", scale=alt.Scale(scheme="blues"), legend=None),
        alt.value("#f2f2f2"),
    ),
)

total_cells = base.transform_filter("datum.is_total").mark_rect(
    stroke="white",
    strokeWidth=2,
    color="#d9d9d9",
)

month_text = base.transform_filter("!datum.is_total").mark_text(fontSize=12).encode(
    text="label:N",
    color=alt.condition(f"datum.total > {max_cell * 0.6}", alt.value("white"), alt.value("black")),
)

total_text = base.transform_filter("datum.is_total").mark_text(
    fontSize=12,
    fontWeight="bold",
    color="black",
).encode(
    text="label:N",
)

heatmap = (month_cells + total_cells + month_text + total_text).properties(
    height=32 * len(row_order),
    autosize=fit_width,
).configure_view(
    strokeWidth=0,
)

st.altair_chart(heatmap, width="stretch")
