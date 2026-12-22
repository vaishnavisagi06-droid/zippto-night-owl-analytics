from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import BLUE, GRID, MUTED, RED, TEAL, polish
from dashboard.components.ui import info_banner, kpi_row, methodology, page_header, plot, section_heading
from dashboard.utils.data import filtered_city_table
from dashboard.utils.formatting import inr, number

ROOT = Path(__file__).resolve().parents[2]


def _scope_calendar(calendar, filters):
    start, end = filters["date_range"]
    result = calendar.loc[calendar["night_start_date_ist"].dt.date.between(start, end)]
    if filters["city"] != "All cities":
        result = result.loc[result["city"] == filters["city"]]
    if filters["weeks"]:
        week = ((result["night_start_date_ist"] - pd.Timestamp("2026-09-28")).dt.days // 7) + 1
        result = result.loc[week.isin(filters["weeks"])]
    return result


def render(reports, orders, calendar, filters):
    page_header("Unit Economics", "Trace recognised revenue through variable cost, packaging and the complete fixed night-store ledger.")
    selected_calendar = _scope_calendar(calendar, filters)
    scope = orders
    n = len(scope)
    revenue = float(scope["recognized_net_revenue"].sum()) if n else 0
    rider = float(scope["rider_cost_inr"].sum()) if n else 0
    packaging = float(scope["packaging_cost_inr"].sum()) if n else 0
    allocated_store = float(scope["allocated_store_night_cost_inr"].sum()) if n else 0
    contribution = float(scope["contribution_inr"].sum()) if n else 0
    kpi_row([
        {"label": "Recognised net revenue", "value": inr(revenue), "help": "After discounts and linked refunds"},
        {"label": "Rider costs", "value": inr(rider), "help": "Hourly rider-rate schedule"},
        {"label": "Packaging", "value": inr(packaging), "help": "₹7 per delivered order"},
        {"label": "Allocated night store costs", "value": inr(allocated_store), "help": "Per-order allocation from selected store-nights"},
        {"label": "Contribution margin", "value": inr(contribution), "help": f"{number(n)} delivered orders"},
    ], 5)
    night = scope.loc[scope["daypart"] == "night"]
    night_cm_per = float(night["contribution_inr"].sum() / len(night)) if len(night) else None
    info_banner("Negative night economics are shown as observed. The cost calendar remains available below, including any store-night with no orders.", "negative" if night_cm_per is not None and night_cm_per < 0 else "info")

    section_heading("Revenue and contribution by daypart", "The selected scope is applied to order rows; fixed cost allocation stays linked to each original store-night.")
    parts = scope.groupby("daypart", as_index=False).agg(
        orders=("order_id", "count"), revenue=("recognized_net_revenue", "sum"), gmv=("gmv_num", "sum"),
        net_gmv=("net_gmv", "sum"), rider=("rider_cost_inr", "sum"), pack=("packaging_cost_inr", "sum"),
        store=("allocated_store_night_cost_inr", "sum"), contribution=("contribution_inr", "sum"))
    parts["contribution_per_order"] = parts["contribution"] / parts["orders"].replace(0, pd.NA)
    left, right = st.columns([1.2, 1], gap="large")
    with left:
        fig = go.Figure()
        colors = {"night": TEAL, "day": BLUE}
        for metric, label in [("revenue", "Recognised net revenue"), ("rider", "Rider costs"), ("pack", "Packaging"), ("store", "Night store costs"), ("contribution", "Contribution")]:
            fig.add_trace(go.Bar(name=label, x=parts["daypart"].str.title(), y=parts[metric], marker_color=colors["night"] if metric in ("store", "contribution") else colors["day"],
                                 offsetgroup=metric, hovertemplate=f"%{{x}}<br>{label}: ₹%{{y:,.0f}}<extra></extra>"))
        fig.update_layout(title="Recognised revenue and costs by daypart", barmode="group", xaxis_title="", yaxis_title="INR")
        plot(polish(fig), 400)
    with right:
        options = ["Night", "Day"]
        daypart_selected = st.segmented_control("Waterfall daypart", options, default="Night", key="waterfall_daypart")
        chosen = parts.loc[parts["daypart"] == str(daypart_selected).lower()]
        if chosen.empty:
            st.info("No orders match this daypart and global filter selection.")
        else:
            row = chosen.iloc[0]
            fig = go.Figure(go.Waterfall(
                name="Contribution bridge", orientation="v",
                measure=["absolute", "relative", "relative", "relative", "total"],
                x=["Net revenue", "Rider cost", "Packaging", "Store-night", "Contribution"],
                y=[row["revenue"], -row["rider"], -row["pack"], -row["store"], row["contribution"]],
                connector={"line": {"color": "#b9c5d3"}},
                increasing={"marker": {"color": TEAL}}, decreasing={"marker": {"color": RED}}, totals={"marker": {"color": BLUE}},
                hovertemplate="%{x}<br>₹%{y:,.2f}<extra></extra>"))
            fig.update_layout(title=f"{daypart_selected} contribution bridge", yaxis_title="INR", showlegend=False,
                              margin=dict(l=18,r=18,t=58,b=70), xaxis_tickangle=-22, waterfallgap=.28)
            plot(polish(fig, height=440, legend=False), 440)

    section_heading("Hourly profitability and city night margin", "Tooltip values preserve order volume and the exact contribution basis.")
    col1, col2 = st.columns(2, gap="large")
    with col1:
        hourly = scope.groupby("hour_ist", as_index=False).agg(
            orders=("order_id", "count"), revenue=("recognized_net_revenue", "sum"), rider=("rider_cost_inr", "sum"),
            pack=("packaging_cost_inr", "sum"), store=("allocated_store_night_cost_inr", "sum"), cm=("contribution_inr", "sum"))
        hourly["cm_per_order"] = hourly["cm"] / hourly["orders"].replace(0, pd.NA)
        fig = px.bar(hourly, x="hour_ist", y="cm_per_order", color="cm_per_order", color_continuous_scale=[[0, "#d77770"], [.5, "#e8edf3"], [1, TEAL]],
                     title="Contribution margin per order by IST hour", custom_data=["orders", "cm", "revenue", "store"])
        fig.add_hline(y=0, line_color="#6e7e91", line_width=1)
        fig.update_traces(hovertemplate="%{x}:00 IST<br>CM / order: ₹%{y:,.2f}<br>Orders: %{customdata[0]:,.0f}<br>Contribution: ₹%{customdata[1]:,.0f}<br>Revenue: ₹%{customdata[2]:,.0f}<br>Store cost: ₹%{customdata[3]:,.0f}<extra></extra>")
        fig.update_layout(coloraxis_showscale=False, xaxis_title="Hour of day", yaxis_title="INR / order")
        plot(polish(fig), 380)
    with col2:
        city_table = filtered_city_table(scope, selected_calendar)
        fig = px.bar(city_table.sort_values("night_contribution_inr"), x="night_contribution_inr", y="city", orientation="h", color="night_contribution_inr",
                     color_continuous_scale=[[0, "#d77770"], [.6, "#e8edf3"], [1, TEAL]], title="Night contribution by city",
                     custom_data=["night_orders", "night_calendar_cost_inr"])
        fig.add_vline(x=0, line_color="#6e7e91", line_width=1)
        fig.update_traces(hovertemplate="%{y}<br>Night contribution: ₹%{x:,.0f}<br>Night orders: %{customdata[0]:,.0f}<br>Calendar fixed cost: ₹%{customdata[1]:,.0f}<extra></extra>")
        fig.update_layout(coloraxis_showscale=False, xaxis_title="Contribution (INR)", yaxis_title="")
        plot(polish(fig), 380)

    section_heading("Break-even order density")
    nightly = scope.loc[scope["daypart"] == "night"]
    base_per_order = (nightly["recognized_net_revenue"] - nightly["rider_cost_inr"] - nightly["packaging_cost_inr"]).mean() if not nightly.empty else None
    store_nights = len(selected_calendar)
    fixed_cost = float(selected_calendar["fixed_store_night_cost_inr"].sum())
    fixed_per_night = fixed_cost / store_nights if store_nights else 0
    if base_per_order and base_per_order > 0 and store_nights:
        break_even_density = fixed_per_night / base_per_order
        text = f"At the selected pre-store contribution of {inr(base_per_order, 2)} per night order and fixed cost of {inr(fixed_per_night, 0)} per applicable store-night, break-even is approximately {break_even_density:.1f} night orders per store-night."
        info_banner(text, "info")
    else:
        info_banner("Break-even order density is unavailable for this selection because there is no positive pre-store contribution or no applicable store-night calendar row.", "warn")

    section_heading("Complete store-night cost allocation", f"{len(selected_calendar):,} applicable store-night records · {inr(fixed_cost)} fixed cost in the selected city/date scope.")
    cal_display = selected_calendar.rename(columns={"store_id": "Store", "city": "City", "night_start_date_ist": "Night start (IST)",
        "delivered_night_order_count": "Night orders", "fixed_store_night_cost_inr": "Fixed cost (INR)",
        "allocated_cost_per_delivered_night_order_inr": "Allocated / order (INR)", "zero_order_night_cost_retained_inr": "Zero-order cost retained (INR)"})
    cols = [c for c in ["Store", "City", "Night start (IST)", "Night orders", "Fixed cost (INR)", "Allocated / order (INR)", "Zero-order cost retained (INR)"] if c in cal_display]
    st.dataframe(cal_display[cols].sort_values(["Night start (IST)", "City", "Store"], ascending=[False, True, True]),
                 hide_index=True, width="stretch", height=340,
                 column_config={"Fixed cost (INR)": st.column_config.NumberColumn(format="₹%.2f"), "Allocated / order (INR)": st.column_config.NumberColumn(format="₹%.2f"), "Zero-order cost retained (INR)": st.column_config.NumberColumn(format="₹%.2f")})
    methodology("""
    **Recognised net revenue** = gross margin × (GMV − discount + signed linked refund GMV − refund discount) + delivered delivery fee + refund delivery fee.

    Contribution = recognised net revenue − rider cost by IST hour − packaging − store-night cost allocation. The full enabled-store × night-start-date calendar includes zero-order store-nights; those fixed costs remain in the ledger and are not dropped by order joins.
    """)
