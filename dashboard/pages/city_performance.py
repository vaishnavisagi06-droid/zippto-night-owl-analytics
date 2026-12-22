from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import BLUE, GRID, MUTED, TEAL, polish
from dashboard.components.ui import methodology, page_header, plot, section_heading
from dashboard.utils.data import filtered_city_table
from dashboard.utils.formatting import inr


def render(reports, orders, calendar, filters):
    page_header("City Intelligence", "Compare demand, refunds and daypart economics across the four operating cities.")
    frame = orders
    start, end = filters["date_range"]
    cal = calendar.loc[calendar["night_start_date_ist"].dt.date.between(start, end)]
    if filters["city"] != "All cities":
        cal = cal.loc[cal["city"] == filters["city"]]
    if filters["weeks"]:
        week = ((cal["night_start_date_ist"] - pd.Timestamp("2026-09-28")).dt.days // 7) + 1
        cal = cal.loc[week.isin(filters["weeks"])]
    city = filtered_city_table(frame, cal)
    section_heading("City scorecard", "Amounts follow the selected date, week, hour, daypart and experiment-group scope.")
    financial = city[["city", "net_gmv_inr", "aov_inr", "refund_rate_pct"]].rename(columns={
        "city":"City", "net_gmv_inr":"Net GMV (INR)", "aov_inr":"AOV (INR)", "refund_rate_pct":"Refund rate (%)"})
    operating = city[["city", "delivered_orders", "night_orders", "night_share_pct", "night_contribution_inr", "day_contribution_inr"]].rename(columns={
        "city":"City", "delivered_orders":"Delivered orders", "night_orders":"Night orders", "night_share_pct":"Night share (%)",
        "night_contribution_inr":"Night contribution (INR)", "day_contribution_inr":"Day contribution (INR)"})
    st.markdown("**Demand and financial value**")
    st.dataframe(financial.sort_values("Net GMV (INR)", ascending=False), hide_index=True, width="stretch", height=220,
                 column_config={"Net GMV (INR)":st.column_config.NumberColumn(format="₹%,.0f"),
                                "AOV (INR)":st.column_config.NumberColumn(format="₹%.2f"),
                                "Refund rate (%)":st.column_config.NumberColumn(format="%.2f%%")})
    st.markdown("**Operating volume and contribution**")
    st.dataframe(operating.sort_values("Night contribution (INR)"), hide_index=True, width="stretch", height=220,
                 column_config={"Night share (%)":st.column_config.NumberColumn(format="%.2f%%"),
                                "Night contribution (INR)":st.column_config.NumberColumn(format="₹%,.0f"),
                                "Day contribution (INR)":st.column_config.NumberColumn(format="₹%,.0f")})
    section_heading("Comparative views")
    left, right = st.columns(2, gap="large")
    with left:
        melt = city.melt(id_vars="city", value_vars=["night_contribution_inr", "day_contribution_inr"], var_name="daypart", value_name="contribution")
        melt["daypart"] = melt["daypart"].map({"night_contribution_inr":"Night", "day_contribution_inr":"Day"})
        fig = px.bar(melt, x="contribution", y="city", orientation="h", color="daypart", barmode="group",
                     color_discrete_map={"Night":TEAL, "Day":BLUE}, title="Night and day contribution by city",
                     custom_data=["daypart"])
        fig.add_vline(x=0, line_color="#8a98a1", line_width=1)
        fig.update_traces(hovertemplate="%{y}<br>%{customdata[0]} contribution: ₹%{x:,.0f}<extra></extra>")
        fig.update_layout(xaxis_title="Contribution (INR)", yaxis_title="", height=430, bargap=.22, legend_title_text="")
        plot(polish(fig, 430), 430)
    with right:
        fig = px.scatter(city, x="night_orders", y="night_contribution_inr", size="delivered_orders", color="city", text="city",
                         title="Night order volume versus night contribution", custom_data=["night_share_pct", "night_calendar_cost_inr"])
        fig.add_hline(y=0, line_color="#66788d", line_width=1)
        fig.update_traces(hovertemplate="%{fullData.name}<br>Night orders: %{x:,.0f}<br>Night contribution: ₹%{y:,.0f}<br>Night share: %{customdata[0]:.1f}%<br>Calendar fixed cost: ₹%{customdata[1]:,.0f}<extra></extra>")
        fig.update_traces(textposition="top center", textfont_size=10)
        fig.update_layout(xaxis_title="Night delivered orders", yaxis_title="Night contribution (INR)", showlegend=False, height=430)
        plot(polish(fig, 430), 430)
    methodology("""
    City scorecard fields use the existing DuckDB financial views plus the validated full store-night calendar. Net GMV includes linked signed refunds once. Refund rate is absolute refund GMV divided by delivered GMV. AOV uses gross delivered GMV. City night contribution includes the fixed cost of each applicable store-night.
    """)
