from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import BLUE, MUTED, TEAL, polish
from dashboard.components.ui import info_banner, kpi_row, methodology, page_header, plot, section_heading
from dashboard.utils.formatting import inr, number, percent


def _metric(metrics, key):
    row = metrics.loc[metrics["metric"] == key]
    return None if row.empty else row.iloc[0]


def _num(value):
    try:
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def render(reports, filters):
    page_header("Experiment Lab", "Free delivery versus control · assigned-user analysis, including customers with zero orders.")
    metrics = reports["experiment"].copy()
    weekly = reports["weekly"].copy()
    selected = filters["experiment_group"]
    night = _metric(metrics, "night_orders_per_assigned_user")
    conv = _metric(metrics, "night_conversion_rate")
    total_cm = _metric(metrics, "contribution_per_assigned_user")
    n_t, n_c = int(night["treatment_assigned_users"]), int(night["control_assigned_users"])
    treatment_total = float(_num(total_cm["absolute_effect_treatment_minus_control"]) * n_t)
    kpi_row([
        {"label": "Treatment assigned", "value": number(n_t), "help": "free_delivery arm"},
        {"label": "Control assigned", "value": number(n_c), "help": "control arm"},
        {"label": "Night orders / user lift", "value": percent(_num(night["relative_lift_pct"])), "delta": f"+{_num(night['absolute_effect_treatment_minus_control']):.4f} orders / user", "help": f"95% CI {night['relative_lift_ci95_low_pct']}% to {night['relative_lift_ci95_high_pct']}%"},
        {"label": "Night conversion difference", "value": f"{_num(conv['absolute_effect_treatment_minus_control']):+.2f} pp", "delta": "Not statistically significant", "help": f"p = {conv['p_value_unadjusted']} · 95% CI {conv['absolute_effect_ci95_low']} to {conv['absolute_effect_ci95_high']} pp"},
    ], 4)
    kpi_row([
        {"label": "Contribution margin / user", "value": inr(_num(total_cm["absolute_effect_treatment_minus_control"]), 2, signed=True), "help": f"Treatment {inr(_num(total_cm['treatment_value']), 2)} · control {inr(_num(total_cm['control_value']), 2)}"},
        {"label": "Estimated total contribution difference", "value": inr(treatment_total, 0, signed=True), "help": "Per-user contrast × 21,098 treatment users"},
        {"label": "Night repeat rate · treatment", "value": f"{_num(_metric(metrics, 'night_repeat_rate')['treatment_value']):.2f}%", "help": f"Control {_metric(metrics, 'night_repeat_rate')['control_value']}%"},
        {"label": "Night order conversion · treatment", "value": f"{_num(conv['treatment_value']):.2f}%", "help": f"Control {conv['control_value']}%"},
    ], 4)
    info_banner("These are assignment-group contrasts. The assignment file contains labels and dates, but not the randomisation protocol, treatment exposure or adherence. Do not interpret the contrast as causal without confirming allocation and implementation.", "warn")

    visible = metrics
    if selected == "free_delivery":
        visible = metrics[["metric", "metric_label", "units", "treatment_assigned_users", "treatment_value", "control_value", "absolute_effect_treatment_minus_control", "absolute_effect_ci95_low", "absolute_effect_ci95_high", "relative_lift_pct", "p_value_unadjusted", "p_value_holm_10_metrics", "significant_holm_0_05"]]
    elif selected == "control":
        visible = metrics[["metric", "metric_label", "units", "control_assigned_users", "control_value", "treatment_value", "absolute_effect_treatment_minus_control", "absolute_effect_ci95_low", "absolute_effect_ci95_high", "relative_lift_pct", "p_value_unadjusted", "p_value_holm_10_metrics", "significant_holm_0_05"]]
    section_heading("Primary metrics and inference", "Bootstrap intervals resample customers; conversion uses a two-proportion test and Newcombe–Wilson interval.")
    cols = ["metric_label", "units", "treatment_value", "control_value", "absolute_effect_treatment_minus_control", "absolute_effect_ci95_low", "absolute_effect_ci95_high", "relative_lift_pct", "p_value_unadjusted", "p_value_holm_10_metrics", "significant_holm_0_05"]
    rename = {"metric_label":"Metric", "units":"Units", "treatment_value":"Treatment", "control_value":"Control", "absolute_effect_treatment_minus_control":"Effect (T−C)",
              "absolute_effect_ci95_low":"95% CI low", "absolute_effect_ci95_high":"95% CI high", "relative_lift_pct":"Relative lift (%)",
              "p_value_unadjusted":"P-value", "p_value_holm_10_metrics":"Holm p (10 metrics)", "significant_holm_0_05":"Holm significant"}
    outcomes_tab, inference_tab = st.tabs(["Group values & absolute effects", "Uncertainty & significance"])
    with outcomes_tab:
        outcome_cols = ["Metric", "Units", "Treatment", "Control", "Effect (T−C)"]
        outcome_view = visible[cols].rename(columns=rename)[outcome_cols]
        st.dataframe(outcome_view, hide_index=True, width="stretch", height=450,
                     column_config={"Metric":st.column_config.TextColumn(width="large"),
                                    "Treatment":st.column_config.NumberColumn(format="%.4f"),
                                    "Control":st.column_config.NumberColumn(format="%.4f"),
                                    "Effect (T−C)":st.column_config.NumberColumn(format="%+.4f")})
    with inference_tab:
        inference_cols = ["Metric", "95% CI low", "95% CI high", "Relative lift (%)", "P-value", "Holm p (10 metrics)", "Holm significant"]
        inference_view = visible[cols].rename(columns=rename)[inference_cols]
        st.dataframe(inference_view, hide_index=True, width="stretch", height=450,
                     column_config={"Metric":st.column_config.TextColumn(width="large"),
                                    "95% CI low":st.column_config.NumberColumn(format="%+.4f"),
                                    "95% CI high":st.column_config.NumberColumn(format="%+.4f"),
                                    "Relative lift (%)":st.column_config.NumberColumn(format="%+.2f%%"),
                                    "P-value":st.column_config.NumberColumn(format="%.4g"),
                                    "Holm p (10 metrics)":st.column_config.NumberColumn(format="%.4g")})

    chart_options = ["night_conversion_rate", "night_orders_per_assigned_user", "total_orders_per_assigned_user", "aov",
                     "gmv_per_assigned_user", "contribution_per_assigned_user", "refund_rate", "night_repeat_rate"]
    chart_metric = st.selectbox("Comparison metric", chart_options, format_func=lambda key: str(_metric(metrics, key)["metric_label"]))
    chart_row = _metric(metrics, chart_metric)
    chart_label, chart_units = chart_row["metric_label"], chart_row["units"]
    if selected == "free_delivery":
        arms = [("Free delivery", TEAL, _num(chart_row["treatment_value"]))]
    elif selected == "control":
        arms = [("Control", MUTED, _num(chart_row["control_value"]))]
    else:
        arms = [("Control", MUTED, _num(chart_row["control_value"])), ("Free delivery", TEAL, _num(chart_row["treatment_value"]))]
    fig = go.Figure()
    for label, color, value in arms:
        fig.add_trace(go.Bar(x=[label], y=[value], name=label, marker_color=color,
                             hovertemplate=f"{chart_label}<br>{label}: %{{y:.4f}} {chart_units}<extra></extra>"))
    fig.update_layout(title=f"Treatment and control · {chart_label}", barmode="group", xaxis_title="", yaxis_title=chart_units, showlegend=False)
    plot(polish(fig, 350), 350)
    effect, low, high = (_num(chart_row[key]) for key in ("absolute_effect_treatment_minus_control", "absolute_effect_ci95_low", "absolute_effect_ci95_high"))
    fig = go.Figure(go.Scatter(x=[effect], y=[chart_label], mode="markers", marker={"color":TEAL,"size":12},
        error_x={"type":"data", "symmetric":False, "array":[high-effect], "arrayminus":[effect-low], "color":TEAL, "thickness":2},
        hovertemplate=f"Treatment effect: %{{x:.4f}} {chart_units}<br>95% CI: {low:.4f} to {high:.4f}<extra></extra>"))
    fig.add_vline(x=0, line_color="#64748b", line_width=1)
    fig.update_layout(title=f"Treatment effect · {chart_label} · 95% CI", xaxis_title=chart_units, yaxis_title="", showlegend=False)
    plot(polish(fig, 210, legend=False), 210)

    section_heading("Weekly novelty analysis", "Weekly order rates include every assigned customer in the arm denominator.")
    start, end = filters["date_range"]
    weekly["week_start_date"] = pd.to_datetime(weekly["week_start_ist"]).dt.date
    weekly = weekly.loc[weekly["week_start_date"].between(start, end)]
    if filters["weeks"]:
        weekly = weekly.loc[weekly["week_number"].isin(filters["weeks"])]
    if weekly.empty:
        st.info("No experiment weeks match the selected date and reporting-week filters.")
    else:
        left, right = st.columns(2, gap="large")
        with left:
            fig = go.Figure()
            for label, color, col in [("Control", MUTED, "control_night_orders_per_assigned_user"), ("Free delivery", TEAL, "treatment_night_orders_per_assigned_user")]:
                if selected != "Both groups" and label != ("Free delivery" if selected == "free_delivery" else "Control"):
                    continue
                fig.add_trace(go.Scatter(x=weekly["week_number"], y=weekly[col], name=label, mode="lines+markers", line={"color":color,"width":2.5},
                                         hovertemplate=f"Week %{{x}}<br>{label}: %{{y:.5f}} orders/user<extra></extra>"))
            fig.update_layout(title="Weekly night orders per assigned user", xaxis_title="Launch week", yaxis_title="Orders / user")
            plot(polish(fig), 365)
        with right:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=weekly["week_number"], y=weekly["weekly_treatment_lift_pct"], mode="lines+markers", name="Observed lift", line={"color":TEAL,"width":2.5},
                                     error_y={"type":"data", "symmetric":False, "array":weekly["weekly_treatment_lift_ci_high_pct"]-weekly["weekly_treatment_lift_pct"], "arrayminus":weekly["weekly_treatment_lift_pct"]-weekly["weekly_treatment_lift_ci_low_pct"], "color":TEAL},
                                     hovertemplate="Week %{x}<br>Lift: %{y:.2f}%<extra></extra>"))
            fig.add_hline(y=0, line_color="#64748b", line_width=1)
            fig.update_layout(title="Weekly treatment lift with 95% user-bootstrap CI", xaxis_title="Launch week", yaxis_title="Night orders/user lift (%)")
            plot(polish(fig), 365)
        contribution = go.Figure()
        contribution.add_trace(go.Scatter(x=weekly["week_number"], y=weekly["treatment_contribution_per_assigned_user_inr"], mode="lines+markers", name="Free delivery", line={"color":TEAL,"width":2.2}))
        contribution.add_trace(go.Scatter(x=weekly["week_number"], y=weekly["control_contribution_per_assigned_user_inr"], mode="lines+markers", name="Control", line={"color":MUTED,"width":2.2}))
        contribution.update_layout(title="Weekly contribution margin per assigned user", xaxis_title="Launch week", yaxis_title="INR / assigned user")
        plot(polish(contribution), 350)
    info_banner("The night-order lift tapers from 36.6% in week 1 to approximately 0% in week 8. The descriptive time pattern suggests a launch novelty spike; weekly comparisons are exploratory and are not a causal persistence estimate.", "info")
    methodology("""
    - All 42,000 assigned users remain in denominators, including zero-order customers.
    - Night conversion is a binary customer outcome; order frequency and monetary metrics use 10,000 fixed-seed customer-level bootstrap resamples.
    - Primary p-values are Holm-adjusted across the 10 requested metrics. Night repeat rate is repeat night customers (2+ orders) / night-active customers.
    - Experiment aggregates are supplied by `reports/experiment_metrics.csv` and `reports/experiment_weekly.csv`; city/hour filters cannot be applied to these pre-aggregated experiment artifacts.
    """)
