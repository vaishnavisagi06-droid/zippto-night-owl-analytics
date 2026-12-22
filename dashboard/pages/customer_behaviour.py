from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import BLUE, MUTED, TEAL, polish
from dashboard.components.ui import info_banner, kpi_row, methodology, page_header, plot, section_heading
from dashboard.utils.data import customer_behavior
from dashboard.utils.formatting import number, percent


def render(reports, filters):
    page_header("Customer Behaviour", "Repeat ordering, daypart crossover and retention from the cleaned customer-order history.", "CLEANED ORDER COHORT")
    result = customer_behavior(filters)
    stats = result["night_behavior"].iloc[0]
    kpi_row([
        {"label": "Night customers", "value": number(stats["night_customers"]), "help": "At least one night delivered order"},
        {"label": "Night repeat rate", "value": percent(stats["night_repeat_rate_pct"]), "help": "2+ night orders / night customers"},
        {"label": "Night customers ordering by day", "value": percent(stats["day_active_share_pct"]), "help": "At least one daytime order in selected scope"},
        {"label": "Day orders / night customer", "value": number(stats["day_orders_per_night_customer"], 2), "help": "Average across night-active customers"},
    ], 4)
    info_banner("No separate bonus customer-retention report was present in the repository. The views below are computed from validated cleaned delivered orders and the complete assigned-customer list; zero-order users remain in customer-frequency denominators.", "info")

    section_heading("Night and day ordering patterns", "All assigned customers in the selected city and experiment group remain in the frequency distribution.")
    left, right = st.columns(2, gap="large")
    with left:
        freq = result["frequency"]
        fig = px.bar(freq, x="frequency_bucket", y="customers", color="customers", color_continuous_scale=[[0,"#dce8f2"],[1,TEAL]],
                     title="Delivered-order frequency per assigned customer", custom_data=["customers"])
        fig.update_traces(hovertemplate="Orders in selected period: %{x}<br>Assigned customers: %{y:,.0f}<extra></extra>")
        fig.update_layout(coloraxis_showscale=False, xaxis_title="Delivered orders per customer", yaxis_title="Assigned customers")
        plot(polish(fig), 360)
    with right:
        hourly = result["hourly"]
        fig = px.bar(hourly, x="hour_ist", y="delivered_orders", color="daypart", color_discrete_map={"Night":TEAL, "Day":BLUE},
                     title="Orders by hour · IST", custom_data=["active_customers"])
        fig.update_traces(hovertemplate="%{x}:00 IST<br>Delivered orders: %{y:,.0f}<br>Active customers: %{customdata[0]:,.0f}<extra></extra>")
        fig.update_layout(xaxis_title="Hour of day", yaxis_title="Delivered orders")
        plot(polish(fig), 360)

    section_heading("Day/night customer crossover", "Every assigned customer is placed in exactly one mutually exclusive cohort for the selected period.")
    users = result["users"]
    crossover = pd.DataFrame([
        {"segment":"No orders", "customers":int((users["total_orders"] == 0).sum())},
        {"segment":"Night only", "customers":int(((users["night_orders"] > 0) & (users["day_orders"] == 0)).sum())},
        {"segment":"Day only", "customers":int(((users["day_orders"] > 0) & (users["night_orders"] == 0)).sum())},
        {"segment":"Day and night", "customers":int(((users["day_orders"] > 0) & (users["night_orders"] > 0)).sum())},
    ])
    fig = px.bar(crossover, x="segment", y="customers", color="segment",
                 color_discrete_map={"No orders":MUTED,"Night only":TEAL,"Day only":BLUE,"Day and night":"#c2a9d2"},
                 title="Assigned-customer ordering crossover", text="customers")
    fig.update_traces(texttemplate="%{text:,}", textposition="outside", cliponaxis=False,
                      hovertemplate="%{x}<br>Assigned customers: %{y:,.0f}<extra></extra>")
    fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Assigned customers", yaxis_range=[0, max(crossover["customers"].max()*1.18, 1)], height=340)
    plot(polish(fig, 340, legend=False), 340)

    section_heading("Retention and customer cohorts", "Retention is the share of customers active in the earliest selected week who ordered again in each selected week.")
    col_a, col_b = st.columns(2, gap="large")
    with col_a:
        weekly = result["weekly"]
        if weekly.empty:
            st.info("No weekly customer activity matches the current global filters.")
        else:
            fig = px.line(weekly, x="week_label", y="retention_from_first_selected_week_pct", markers=True,
                          title="Weekly active-customer retention", custom_data=["active_customers", "delivered_orders"])
            fig.update_traces(line_color=TEAL, line_width=2.5, hovertemplate="%{x}<br>Retention: %{y:.1f}%<br>Active customers: %{customdata[0]:,.0f}<br>Orders: %{customdata[1]:,.0f}<extra></extra>")
            fig.update_layout(xaxis_title="Launch week", yaxis_title="Retained active customers (%)")
            plot(polish(fig), 375)
    with col_b:
        cohorts = result["cohorts"]
        fig = px.bar(cohorts, x="signup_cohort", y="orders_per_customer", color="night_customer_share_pct", color_continuous_scale=[[0,"#dce8f2"],[1,TEAL]],
                     title="Ordering frequency by signup cohort", custom_data=["assigned_customers", "active_rate_pct", "night_customer_share_pct"])
        fig.update_traces(hovertemplate="Signup month: %{x}<br>Orders/customer: %{y:.2f}<br>Customers: %{customdata[0]:,.0f}<br>Active rate: %{customdata[1]:.1f}%<br>Night customer share: %{customdata[2]:.1f}%<extra></extra>")
        fig.update_layout(coloraxis_colorbar_title="Night customer<br>share (%)", xaxis_title="Signup month", yaxis_title="Delivered orders / customer")
        plot(polish(fig), 375)

    section_heading("Cohort detail")
    display = result["cohorts"].rename(columns={"signup_cohort":"Signup cohort", "assigned_customers":"Customers", "active_customers":"Active customers",
        "night_customers":"Night customers", "orders":"Delivered orders", "night_orders":"Night orders", "day_orders":"Day orders",
        "active_rate_pct":"Active rate (%)", "orders_per_customer":"Orders / customer", "night_customer_share_pct":"Night customer share (%)"})
    st.dataframe(display, hide_index=True, width="stretch",
                 column_config={"Active rate (%)":st.column_config.NumberColumn(format="%.1f%%"), "Night customer share (%)":st.column_config.NumberColumn(format="%.1f%%"), "Orders / customer":st.column_config.NumberColumn(format="%.2f")})
    methodology("""
    This page uses `orders_clean.csv` through the existing DuckDB order-economics view and `customers.csv` joined to `experiment_assignment.csv`. Customer cohorts are signup month. Weekly retention uses the first active week inside the selected scope as the base cohort. Filters apply before aggregation; the first page KPI repeat rate is recalculated only for this customer behaviour view and is not a substitute for the unfiltered validated answer table value.
    """)
