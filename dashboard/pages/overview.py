from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import BLUE, GRID, MUTED, RED, TEAL, polish
from dashboard.components.ui import info_banner, kpi_row, methodology, page_header, plot, section_heading
from dashboard.utils.data import filtered_city_table, headline_metrics
from dashboard.utils.formatting import inr, number, percent


def render(reports, orders, calendar, filters):
    page_header("Executive Overview", "A decision-ready view of demand, reliability and the economics of overnight delivery.")
    headline = headline_metrics(reports)
    kpi_row([
        {"label": "Delivered orders · 16 weeks", "value": number(headline["total_delivered_orders"]), "help": "Validated full reporting window"},
        {"label": "Net GMV · since launch", "value": inr(headline["net_gmv_since_launch"]), "help": "Linked refunds counted once"},
        {"label": "Average order value", "value": inr(headline["aov_since_launch"], 2), "help": "Gross GMV / delivered order"},
        {"label": "Night-order share", "value": percent(headline["night_order_share"], fraction=True), "help": "00:00–03:59 IST · since launch"},
    ], 4)
    kpi_row([
        {"label": "Night contribution / order", "value": inr(headline["night_contribution_per_order"], 2), "delta": "Negative after full store-night costs", "help": "Recognised net revenue less variable and fixed costs"},
        {"label": "Day contribution / order", "value": inr(headline["day_contribution_per_order"], 2), "help": "Since-launch day orders"},
        {"label": "Night repeat rate", "value": percent(headline["night_repeat_rate"], fraction=True), "help": "Night customers with 2+ night orders"},
        {"label": "On-time delivery", "value": percent(headline["on_time_pct"]), "help": "Weighted day and night order rate"},
    ], 4)
    info_banner("Night demand is meaningful, but it has not yet cleared the fixed store-night cost base: validated night contribution is negative while daytime contribution is positive.", "negative")
    st.markdown("<div class='decision-card'><div class='eyebrow'>MANAGEMENT RECOMMENDATION</div><h3>Protect the upside; do not scale on order lift alone.</h3><p>Night ordering contributes demand, but the validated since-launch margin is <strong>−₹24.36 per night order</strong> after rider, packaging and fixed store-night costs. Keep the current footprint targeted while testing discount, delivery-fee and store-level cost levers. Judge the next expansion on contribution per assigned customer and store-night, alongside on-time service.</p></div>", unsafe_allow_html=True)

    scoped = orders
    group = scoped.groupby("daypart", as_index=False).agg(
        orders=("order_id", "count"), gross_gmv=("gmv_num", "sum"), net_gmv=("net_gmv", "sum"),
        contribution=("contribution_inr", "sum"), recognized_revenue=("recognized_net_revenue", "sum"))
    group["aov"] = group["gross_gmv"] / group["orders"].replace(0, pd.NA)
    group["cm_per_order"] = group["contribution"] / group["orders"].replace(0, pd.NA)
    group["order_share_pct"] = 100 * group["orders"] / max(int(group["orders"].sum()), 1)
    section_heading("Night versus day", "Scope follows the global city, week, date, hour, assignment and daypart filters.")
    left, right = __import__("streamlit").columns(2, gap="large")
    with left:
        fig = px.bar(group, x="daypart", y="cm_per_order", color="daypart", color_discrete_map={"night": TEAL, "day": BLUE},
                     title="Contribution margin per delivered order", custom_data=["orders", "recognized_revenue", "contribution"])
        fig.update_traces(hovertemplate="%{x}<br>CM / order: ₹%{y:,.2f}<br>Orders: %{customdata[0]:,.0f}<br>Recognised revenue: ₹%{customdata[1]:,.0f}<br>Contribution: ₹%{customdata[2]:,.0f}<extra></extra>")
        fig.update_layout(showlegend=False, yaxis_title="INR / order", xaxis_title="")
        plot(polish(fig), 360)
    with right:
        fig = px.bar(group, x="daypart", y="order_share_pct", color="daypart", color_discrete_map={"night": TEAL, "day": BLUE},
                     title="Share of delivered orders", custom_data=["orders"])
        fig.update_traces(hovertemplate="%{x}<br>Share: %{y:.1f}%<br>Orders: %{customdata[0]:,.0f}<extra></extra>")
        fig.update_layout(showlegend=False, yaxis_title="Share of scoped orders (%)", xaxis_title="")
        plot(polish(fig), 360)

    section_heading("City demand and hourly shape", "City net GMV and hourly counts are based on delivered orders in the selected scope.")
    city_data = filtered_city_table(scoped, calendar)
    col_a, col_b = __import__("streamlit").columns([1.2, 1], gap="large")
    with col_a:
        city_fig = px.bar(city_data.sort_values("net_gmv_inr"), x="net_gmv_inr", y="city", orientation="h", color="night_contribution_inr",
                          color_continuous_scale=[[0, "#d97772"], [0.55, "#d9e3ed"], [1, TEAL]], title="Net GMV by city · INR",
                          custom_data=["delivered_orders", "night_orders", "night_contribution_inr"])
        city_fig.update_traces(hovertemplate="%{y}<br>Net GMV: ₹%{x:,.0f}<br>Orders: %{customdata[0]:,.0f}<br>Night orders: %{customdata[1]:,.0f}<br>Night contribution: ₹%{customdata[2]:,.0f}<extra></extra>")
        city_fig.update_layout(coloraxis_colorbar_title="Night CM (INR)", xaxis_title="Net GMV (INR)", yaxis_title="")
        plot(polish(city_fig), 390)
    with col_b:
        hourly = scoped.groupby("hour_ist", as_index=False).agg(orders=("order_id", "count"), cm=("contribution_inr", "sum"), gmv=("gmv_num", "sum"))
        hourly = pd.DataFrame({"hour_ist": range(24)}).merge(hourly, on="hour_ist", how="left").fillna(0)
        hourly["daypart"] = hourly["hour_ist"].map(lambda h: "Night" if h < 4 else "Day")
        fig = px.bar(hourly, x="hour_ist", y="orders", color="daypart", color_discrete_map={"Night": TEAL, "Day": BLUE},
                     title="Hourly demand · IST", custom_data=["gmv", "cm"])
        fig.update_traces(hovertemplate="%{x}:00 IST<br>Delivered orders: %{y:,.0f}<br>GMV: ₹%{customdata[0]:,.0f}<br>Contribution: ₹%{customdata[1]:,.0f}<extra></extra>")
        fig.update_layout(xaxis_title="Hour of day", yaxis_title="Delivered orders", bargap=.12)
        plot(polish(fig), 390)

    section_heading("Executive readout")
    night = group.loc[group["daypart"] == "night"]
    day = group.loc[group["daypart"] == "day"]
    night_cm = float(night["cm_per_order"].iloc[0]) if not night.empty and pd.notna(night["cm_per_order"].iloc[0]) else 0
    day_cm = float(day["cm_per_order"].iloc[0]) if not day.empty and pd.notna(day["cm_per_order"].iloc[0]) else 0
    summary_col, metric_col = __import__("streamlit").columns([1.35, 1], gap="large")
    with summary_col:
        if night_cm < 0:
            info_banner(f"Night contribution is {inr(night_cm, 2)} per order for the current selection. The fixed store-night cost is included; the data do not indicate a zero-order-night omission.", "negative")
        else:
            info_banner(f"Night contribution is {inr(night_cm, 2)} per order for the current selection, compared with {inr(day_cm, 2)} during day hours.", "success")
        st.markdown("Night orders have a lower average basket than daytime orders in the validated since-launch result. The commercial question is whether the incremental repeat demand can support a lower fixed-cost burden per night order.")
    with metric_col:
        st.dataframe(group.rename(columns={"daypart":"Daypart", "orders":"Delivered orders", "aov":"AOV (INR)", "cm_per_order":"CM / order (INR)", "order_share_pct":"Order share (%)"})[["Daypart", "Delivered orders", "AOV (INR)", "CM / order (INR)", "Order share (%)"]], hide_index=True, width="stretch", column_config={"AOV (INR)": st.column_config.NumberColumn(format="₹%.2f"), "CM / order (INR)": st.column_config.NumberColumn(format="₹%.2f"), "Order share (%)": st.column_config.NumberColumn(format="%.2f%%")})

    methodology("""
    - **Night:** 00:00 through 03:59 IST. **Day:** all other hours.
    - Executive headline cards use the validated `reports/answer_table.csv` and `reports/city_economics.csv`. The delivered-order card is the full 16-week count; the other financial cards are since-launch.
    - Detail charts use the existing DuckDB business views from `sql/schema.sql` and `sql/business_questions.sql`, filtered at order level. Refunds are linked to their delivered parent once.
    - Contribution margin subtracts the rider cost by IST hour, ₹7 packaging, and allocated fixed store-night costs.
    """)
