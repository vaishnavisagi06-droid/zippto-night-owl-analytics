#!/usr/bin/env python3
"""Reproducible randomized-assignment analysis for Zippto Night Owl."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from bootstrap import BOOTSTRAP_REPLICATES, BOOTSTRAP_SEED, bootstrap_comparisons
from metrics import make_user_panel, summarize_group
from novelty_analysis import analyze_novelty
from randomization import CONTROL, TREATMENT, validate_assignment
from statistical_tests import holm_adjust, two_proportion_test, wilson_interval

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
VISUALS = REPORTS / "experiment_visuals"
PRIMARY_METRICS = ["night_conversion_rate", "night_orders_per_assigned_user", "day_orders_per_assigned_user", "total_orders_per_assigned_user",
                  "aov", "gmv_per_assigned_user", "contribution_per_assigned_user", "contribution_per_order", "refund_rate", "night_repeat_rate"]
SUPPLEMENTAL = ["night_contribution_per_assigned_user", "day_contribution_per_assigned_user", "discount_per_assigned_user",
                "night_discount_per_assigned_user"]
METRIC_LABELS = {
    "night_conversion_rate": ("Night conversion", "% of assigned users", True),
    "night_orders_per_assigned_user": ("Night orders per assigned user", "orders/user", False),
    "day_orders_per_assigned_user": ("Day orders per assigned user", "orders/user", False),
    "total_orders_per_assigned_user": ("Total orders per assigned user", "orders/user", False),
    "aov": ("Average order value", "INR/order", False),
    "gmv_per_assigned_user": ("GMV per assigned user", "INR/user", False),
    "contribution_per_assigned_user": ("Contribution margin per assigned user", "INR/user", False),
    "contribution_per_order": ("Contribution margin per order", "INR/order", False),
    "refund_rate": ("Refund rate", "% of GMV", True),
    "night_repeat_rate": ("Night repeat rate", "% of night customers", True),
    "night_contribution_per_assigned_user": ("Night contribution per assigned user", "INR/user", False),
    "day_contribution_per_assigned_user": ("Day contribution per assigned user", "INR/user", False),
    "discount_per_assigned_user": ("Discount per assigned user", "INR/user", False),
    "night_discount_per_assigned_user": ("Night discount per assigned user", "INR/user", False),
}
COLORS = {CONTROL: "#64748b", TREATMENT: "#0f766e"}


def fmt(value, digits=4):
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return ""
    return f"{float(value):,.{digits}f}"


def pformat(value):
    return "<0.0001" if value is not None and value < 0.0001 else f"{value:.4f}"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _make_primary_results(panel, group_summaries, boot):
    by_group = {TREATMENT: group_summaries[TREATMENT], CONTROL: group_summaries[CONTROL]}
    conv = two_proportion_test(by_group[TREATMENT]["night_users"], by_group[TREATMENT]["assigned_users"],
                               by_group[CONTROL]["night_users"], by_group[CONTROL]["assigned_users"])
    boot["night_conversion_rate"]["ci_low"] = conv["ci_low"]
    boot["night_conversion_rate"]["ci_high"] = conv["ci_high"]
    boot["night_conversion_rate"]["p_value"] = conv["p_value"]
    boot["night_conversion_rate"]["method"] = "two-proportion pooled z; Newcombe-Wilson difference CI"
    p_values = [boot[m]["p_value"] for m in PRIMARY_METRICS]
    adjusted = holm_adjust(p_values)
    results = []
    for ix, metric in enumerate(PRIMARY_METRICS):
        label, units, is_rate = METRIC_LABELS[metric]
        r = boot[metric]
        scale = 100 if is_rate else 1
        method = r.get("method", "customer-level nonparametric bootstrap; 10,000 resamples")
        results.append({
            "metric": metric, "metric_label": label, "units": units,
            "treatment_assigned_users": by_group[TREATMENT]["assigned_users"], "control_assigned_users": by_group[CONTROL]["assigned_users"],
            "treatment_value": fmt(r["treatment"] * scale, 4), "control_value": fmt(r["control"] * scale, 4),
            "absolute_effect_treatment_minus_control": fmt(r["effect"] * scale, 4),
            "absolute_effect_ci95_low": fmt(r["ci_low"] * scale, 4), "absolute_effect_ci95_high": fmt(r["ci_high"] * scale, 4),
            "relative_lift_pct": fmt(r["relative_lift_pct"], 3), "relative_lift_ci95_low_pct": fmt(r["relative_lift_ci_low_pct"], 3),
            "relative_lift_ci95_high_pct": fmt(r["relative_lift_ci_high_pct"], 3),
            "p_value_unadjusted": pformat(r["p_value"]), "p_value_holm_10_metrics": pformat(adjusted[ix]),
            "inference_method": method, "significant_holm_0_05": str(adjusted[ix] < 0.05),
            "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        })
    for metric in SUPPLEMENTAL:
        r = boot[metric]
        results.append({"metric": metric, "metric_label": METRIC_LABELS[metric][0], "units": METRIC_LABELS[metric][1],
                        "treatment_assigned_users": by_group[TREATMENT]["assigned_users"], "control_assigned_users": by_group[CONTROL]["assigned_users"],
                        "treatment_value": fmt(r["treatment"]), "control_value": fmt(r["control"]),
                        "absolute_effect_treatment_minus_control": fmt(r["effect"]), "absolute_effect_ci95_low": fmt(r["ci_low"]),
                        "absolute_effect_ci95_high": fmt(r["ci_high"]), "relative_lift_pct": fmt(r["relative_lift_pct"], 3),
                        "relative_lift_ci95_low_pct": fmt(r["relative_lift_ci_low_pct"], 3), "relative_lift_ci95_high_pct": fmt(r["relative_lift_ci_high_pct"], 3),
                        "p_value_unadjusted": pformat(r["p_value"]), "p_value_holm_10_metrics": "not in primary 10-metric family",
                        "inference_method": "customer-level bootstrap; commercial secondary metric", "significant_holm_0_05": "not assessed",
                        "bootstrap_replicates": BOOTSTRAP_REPLICATES})
    return results, conv


def _weekly_output(rows, novelty):
    return rows


def _charts(metrics_rows, group_summaries, boot, weekly, novelty):
    VISUALS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 12, "axes.labelsize": 10,
                         "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": "white", "axes.facecolor": "white"})
    treat, control = group_summaries[TREATMENT], group_summaries[CONTROL]
    # 1. High-level comparison in native units across three aligned panels.
    fig, axes = plt.subplots(1, 3, figsize=(12.4, 4.1), constrained_layout=True)
    panels = [
        (["Night orders/user", "Day orders/user", "Total orders/user"], [treat["night_orders_per_assigned_user"], treat["day_orders_per_assigned_user"], treat["total_orders_per_assigned_user"]], [control["night_orders_per_assigned_user"], control["day_orders_per_assigned_user"], control["total_orders_per_assigned_user"]], "Orders per assigned user"),
        (["GMV/user", "Contribution/user"], [treat["gmv_per_assigned_user"], treat["contribution_per_assigned_user"]], [control["gmv_per_assigned_user"], control["contribution_per_assigned_user"]], "INR per assigned user"),
        (["Night conversion", "Night repeat", "Refund rate"], [treat["night_conversion_rate"] * 100, treat["night_repeat_rate"] * 100, treat["refund_rate"] * 100], [control["night_conversion_rate"] * 100, control["night_repeat_rate"] * 100, control["refund_rate"] * 100], "Percent"),
    ]
    for ax, (labels, tv, cv, title) in zip(axes, panels):
        y = np.arange(len(labels)); height = 0.34
        ax.barh(y + height/2, cv, height, color=COLORS[CONTROL], label="Control")
        ax.barh(y - height/2, tv, height, color=COLORS[TREATMENT], label="Free delivery")
        ax.set_yticks(y, labels); ax.invert_yaxis(); ax.set_title(title, loc="left", weight="bold")
        ax.axvline(0, color="#334155", linewidth=0.8); ax.grid(axis="x", color="#e2e8f0", linewidth=0.7); ax.set_axisbelow(True)
    axes[0].legend(frameon=False, loc="lower right")
    fig.suptitle("Treatment and control outcomes", fontsize=15, weight="bold", x=0.02, ha="left")
    fig.savefig(VISUALS / "treatment-control-comparison.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    # 2. Conversion arm estimates with Wilson intervals.
    fig, ax = plt.subplots(figsize=(7.2, 4.4), constrained_layout=True)
    labels = ["Control", "Free delivery"]
    nums = [control["night_users"], treat["night_users"]]; ns = [control["assigned_users"], treat["assigned_users"]]
    vals = [100 * nums[i] / ns[i] for i in range(2)]
    cis = [wilson_interval(nums[i], ns[i]) for i in range(2)]
    y = np.arange(2); colors = [COLORS[CONTROL], COLORS[TREATMENT]]
    ax.barh(y, vals, color=colors, height=0.48)
    for i in range(2):
        ax.errorbar(vals[i], y[i], xerr=[[vals[i] - 100*cis[i][0]], [100*cis[i][1] - vals[i]]], fmt="none", ecolor="#0f172a", capsize=4, linewidth=1.4)
        ax.text(vals[i] + 0.25, y[i], f"{vals[i]:.2f}%  ({nums[i]:,}/{ns[i]:,})", va="center", fontsize=10)
    ax.set_yticks(y, labels); ax.invert_yaxis(); ax.set_xlabel("Night conversion rate (%)"); ax.set_title("Night conversion by assigned group", loc="left", weight="bold")
    ax.grid(axis="x", color="#e2e8f0"); ax.set_axisbelow(True); fig.savefig(VISUALS / "conversion-confidence-intervals.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    # 3. Night orders/user bootstrap arm confidence intervals.
    r = boot["night_orders_per_assigned_user"]
    fig, ax = plt.subplots(figsize=(7.2, 4.4), constrained_layout=True)
    vals = [r["control"], r["treatment"]]
    lows = [r["control_ci_low"], r["treatment_ci_low"]]; highs = [r["control_ci_high"], r["treatment_ci_high"]]
    y = np.arange(2); ax.barh(y, vals, color=[COLORS[CONTROL], COLORS[TREATMENT]], height=0.48)
    for i in range(2):
        ax.errorbar(vals[i], y[i], xerr=[[vals[i] - lows[i]], [highs[i] - vals[i]]], fmt="none", ecolor="#0f172a", capsize=4, linewidth=1.4)
        ax.text(highs[i] + 0.008, y[i], f"{vals[i]:.4f}", va="center")
    ax.set_yticks(y, ["Control", "Free delivery"]); ax.invert_yaxis(); ax.set_xlabel("Night delivered orders per assigned user")
    ax.set_title("Night orders per assigned user", loc="left", weight="bold"); ax.grid(axis="x", color="#e2e8f0"); ax.set_axisbelow(True)
    fig.savefig(VISUALS / "orders-per-user-confidence-intervals.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    # 4. Weekly treatment lift with user-clustered bootstrap intervals.
    x = np.arange(1, 9); lifts = np.array([w["weekly_treatment_lift_pct"] for w in weekly])
    lo = np.array([w["weekly_treatment_lift_ci_low_pct"] for w in weekly]); hi = np.array([w["weekly_treatment_lift_ci_high_pct"] for w in weekly])
    fig, ax = plt.subplots(figsize=(8.5, 4.6), constrained_layout=True)
    ax.axhline(0, color="#64748b", linewidth=1); ax.fill_between(x, lo, hi, color="#0f766e", alpha=0.16, linewidth=0)
    ax.plot(x, lifts, marker="o", color=COLORS[TREATMENT], linewidth=2.2)
    for i, v in enumerate(lifts): ax.annotate(f"{v:.1f}%", (x[i], v), xytext=(0, 8 if v >= 0 else -16), textcoords="offset points", ha="center", fontsize=8)
    ax.set_xticks(x, [f"W{i}" for i in x]); ax.set_ylabel("Treatment lift in night orders/user (%)")
    ax.set_title("Weekly night-order lift", loc="left", weight="bold"); ax.grid(axis="y", color="#e2e8f0"); ax.set_axisbelow(True)
    fig.savefig(VISUALS / "weekly-treatment-lift.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    # 5. Contribution margin/user with arm-level customer bootstrap intervals.
    r = boot["contribution_per_assigned_user"]
    fig, ax = plt.subplots(figsize=(7.2, 4.4), constrained_layout=True)
    vals = [r["control"], r["treatment"]]; lows = [r["control_ci_low"], r["treatment_ci_low"]]; highs = [r["control_ci_high"], r["treatment_ci_high"]]
    y = np.arange(2); ax.barh(y, vals, color=[COLORS[CONTROL], COLORS[TREATMENT]], height=0.48)
    ax.axvline(0, color="#0f172a", linewidth=1)
    for i in range(2):
        ax.errorbar(vals[i], y[i], xerr=[[vals[i] - lows[i]], [highs[i] - vals[i]]], fmt="none", ecolor="#0f172a", capsize=4, linewidth=1.4)
        ax.text(vals[i] + (5 if vals[i] >= 0 else -5), y[i], f"INR {vals[i]:.2f}", va="center", ha="left" if vals[i] >= 0 else "right")
    ax.set_yticks(y, ["Control", "Free delivery"]); ax.invert_yaxis(); ax.set_xlabel("Contribution margin per assigned user (INR)")
    ax.set_title("Contribution margin per assigned user", loc="left", weight="bold"); ax.grid(axis="x", color="#e2e8f0"); ax.set_axisbelow(True)
    fig.savefig(VISUALS / "contribution-margin-comparison.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    # 6. Novelty profile: week 1 contrasted with later weekly order rates.
    t_rates = np.array([w["treatment_night_orders_per_assigned_user"] for w in weekly])
    c_rates = np.array([w["control_night_orders_per_assigned_user"] for w in weekly])
    fig, ax = plt.subplots(figsize=(8.5, 4.8), constrained_layout=True)
    ax.axvspan(0.5, 1.5, color="#e2e8f0", alpha=0.6, label="Week 1")
    ax.plot(x, c_rates, marker="o", color=COLORS[CONTROL], linewidth=2, label="Control")
    ax.plot(x, t_rates, marker="o", color=COLORS[TREATMENT], linewidth=2, label="Free delivery")
    later_t, later_c = t_rates[1:].mean(), c_rates[1:].mean()
    ax.axhline(later_t, color=COLORS[TREATMENT], linestyle="--", alpha=0.6, linewidth=1)
    ax.axhline(later_c, color=COLORS[CONTROL], linestyle="--", alpha=0.6, linewidth=1)
    ax.set_xticks(x, [f"W{i}" for i in x]); ax.set_ylabel("Night orders per assigned user")
    ax.set_title("Night-order pattern: launch week and later weeks", loc="left", weight="bold")
    ax.legend(frameon=False, ncol=3, loc="upper right"); ax.grid(axis="y", color="#e2e8f0"); ax.set_axisbelow(True)
    fig.savefig(VISUALS / "novelty-effect-analysis.png", dpi=220, bbox_inches="tight"); plt.close(fig)


def _markdown_report(path: Path, randomization, metrics_rows, group_summaries, weekly_rows, novelty, commercial, bootstrap_seed):
    lines = ["# Zippto Night Owl experiment analysis", "",
             "**Assignment-period comparison:** 2026-09-28 through 2026-11-22 (end exclusive). All 42,000 assigned users are included, including users with zero orders.", "",
             "## Interpretation and randomisation status", "",
             f"Assignments are unique and cover {randomization['unique_assigned_users']:,} customers; treatment has {randomization['treatment_users']:,} and control has {randomization['control_users']:,}. Maximum absolute baseline SMD is {randomization['max_abs_smd']:.3f} (0.10 review threshold).",
             "", "The supplied files contain an assignment label and assignment date, but no randomisation algorithm, allocation log, exposure/redeeming status, or interference information. Baseline balance is evidence about observed covariates only; it does not prove assignment was random. Results are reported as treatment-assignment contrasts. A causal interpretation is conditional on the assignment process having been random and implementation being valid.", "",
             "## Randomisation and baseline checks", "",
             f"Assignment date(s): {', '.join(randomization['assignment_dates'])}. Duplicate assignments: {randomization['duplicate_assignment_ids']}. Assignment IDs missing from customers: {randomization['unmatched_assignment_customers']}. Customer records without an assignment: {randomization['customers_without_assignment']}.", "",
             "Baseline period: 2026-08-03 through 2026-09-27 inclusive (56 days available in the cleaned source). A user with no delivered order recorded in this observed period is assigned zero baseline orders; history before 2026-08-03 is unavailable.", "",
             "| Baseline characteristic | Treatment mean | Control mean | SMD (T−C) | Flag |", "|---|---:|---:|---:|---|"]
    for r in randomization["baseline_balance"]:
        smd_text = "NA (zero pooled variance)" if r["smd_treatment_minus_control"] is None else f"{r['smd_treatment_minus_control']:.4f}"
        lines.append(f"| {r['characteristic']} | {r['treatment_mean']:.4f} | {r['control_mean']:.4f} | {smd_text} | {'Yes' if r['imbalance_flag_abs_smd_ge_0_10'] else 'No'} |")
    lines += ["", "SMD ≥ 0.10 is used as a descriptive imbalance flag, not as a pass/fail test. Customer data contain city and signup date only; demographics and other potential prognostic variables are unavailable.", "",
              "## Statistical method", "",
              f"The independent sampling unit is the assigned customer. Binary night conversion uses a pooled two-proportion z test and Newcombe-Wilson 95% CI for the absolute difference. All other primary outcomes use nonparametric customer-level bootstrap resampling, preserving each user's repeated order history and ratio numerators/denominators. Bootstrap replicates: {BOOTSTRAP_REPLICATES:,}; fixed seed: {bootstrap_seed}.", "",
              "P-values for bootstrap metrics use the centered bootstrap distribution. Primary metric p-values are unadjusted and Holm-adjusted across the 10 requested metrics. Weekly repeated-measure inference resamples customers within assigned group while preserving each user's entire eight-week vector. Weekly p-values are exploratory and not adjusted for the many weekly comparisons. The experiment materials do not identify a pre-specified primary endpoint, so no single metric is elevated post hoc.", "",
              "A 95% interval excluding zero is evidence against a zero difference under the stated assignment and inference assumptions. Statistical significance does not by itself establish commercial importance or causality.", "",
              "## Primary and requested metrics", "",
              "For percentage outcomes, the absolute effect and CI are in percentage points. Relative lift is `(treatment / control − 1) × 100`.", "",
              "| Metric | Treatment | Control | Absolute effect (95% CI) | Relative lift (95% CI) | p | Holm p |", "|---|---:|---:|---:|---:|---:|---:|"]
    for r in metrics_rows:
        if r["metric"] not in ["night_conversion_rate", "night_orders_per_assigned_user", "day_orders_per_assigned_user", "total_orders_per_assigned_user", "aov", "gmv_per_assigned_user", "contribution_per_assigned_user", "contribution_per_order", "refund_rate", "night_repeat_rate"]:
            continue
        val_suffix = "%" if r["metric"] in ("night_conversion_rate", "refund_rate", "night_repeat_rate") else ""
        unit = r["units"]
        lines.append(f"| {r['metric_label']} ({unit}) | {r['treatment_value']} | {r['control_value']} | {r['absolute_effect_treatment_minus_control']} [{r['absolute_effect_ci95_low']}, {r['absolute_effect_ci95_high']}] | {r['relative_lift_pct']}% [{r['relative_lift_ci95_low_pct']}%, {r['relative_lift_ci95_high_pct']}%] | {r['p_value_unadjusted']} | {r['p_value_holm_10_metrics']} |")
    lines += ["", "Night repeat rate is the percentage of night-active customers with at least two night orders. Refund rate is absolute linked refund GMV divided by delivered GMV, assigned by the parent order's daypart. AOV uses gross delivered GMV and all delivered orders; refunds are reported separately and reduce contribution through the validated recognized-revenue formula.", "",
              "## Weekly novelty analysis", "",
              "Weekly windows are seven-day blocks beginning 2026-09-28. Each weekly rate uses every assigned user in its group as denominator, including users with zero orders in that week.", "",
              "| Week | Treatment orders/user | Control orders/user | Lift (95% cluster-bootstrap CI) | Treatment conversion | Control conversion | Treatment CM/user (INR) | Control CM/user (INR) |", "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for w in weekly_rows:
        lines.append(f"| {w['week_number']} | {w['treatment_night_orders_per_assigned_user']:.5f} | {w['control_night_orders_per_assigned_user']:.5f} | {w['weekly_treatment_lift_pct']:.2f}% [{w['weekly_treatment_lift_ci_low_pct']:.2f}%, {w['weekly_treatment_lift_ci_high_pct']:.2f}%] | {100*w['treatment_night_conversion']:.2f}% | {100*w['control_night_conversion']:.2f}% | {w['treatment_contribution_per_assigned_user_inr']:.2f} | {w['control_contribution_per_assigned_user_inr']:.2f} |")
    lines += ["", f"Weekly absolute order-rate effect trend: {novelty['order_effect_slope_per_week']:.5f} orders/user/week (95% customer-bootstrap CI {novelty['order_effect_slope_ci_low']:.5f}, {novelty['order_effect_slope_ci_high']:.5f}; p={pformat(novelty['order_effect_slope_p_value'])}): **{novelty['linear_trend_assessment']}**.",
              f"Week 1 minus the mean effect in weeks 2–8: {novelty['week1_minus_later_mean_effect']:.5f} orders/user (95% CI {novelty['week1_minus_later_ci_low']:.5f}, {novelty['week1_minus_later_ci_high']:.5f}; p={pformat(novelty['week1_minus_later_p_value'])}): **{novelty['novelty_assessment']}**.",
              f"The point effect is positive in {novelty['positive_weekly_order_effects']} of 8 weeks. Interpret the week-one contrast and slope as exploratory repeated-measure diagnostics, not a separately pre-registered test.", "",
              "## Commercial impact", "",
              "Incremental figures below scale the treatment-minus-control per-assigned-user contrast to the treatment arm's assigned-user count. They are assignment-based contrasts, conditional on valid randomisation, not a causal profit forecast.", "",
              "| Commercial measure | Estimate for treatment-sized population | 95% customer-bootstrap CI | Interpretation |", "|---|---:|---:|---|"]
    for item in commercial:
        lines.append(f"| {item['label']} | {item['estimate']:.2f} {item['unit']} | [{item['ci_low']:.2f}, {item['ci_high']:.2f}] {item['unit']} | {item['interpretation']} |")
    lines += ["", "Contribution margin per assigned user includes night and day orders. Discounts are already incorporated in recognized net revenue and contribution; incremental discount spend is shown separately as a diagnostic, not subtracted again from contribution.", "",
              "## Limitations", "",
              "- The assignment file has one assignment date per user but no randomization method, strata, treatment exposure, delivery-fee redemption, or adherence field. Baseline SMDs cannot validate the allocation mechanism or rule out post-assignment interference.",
              "- Available baseline covariates are customer city, signup date, and delivered-order history during the observed 56-day pre-launch period. Other demographics and earlier ordering history are unavailable.",
              "- No experiment power or sample-size plan or pre-specified primary endpoint was supplied. Ten metric tests use Holm adjustment; weekly novelty comparisons remain exploratory.",
              "- The contribution analysis uses the validated full fixed night-store cost ledger. It assumes the current 16 enabled stores and INR 2,300/store-night schedule apply equally to both assigned groups; cost changes caused by capacity or treatment exposure are not recorded.",
              "- Bootstrap intervals quantify customer-sampling uncertainty under the assigned-group comparison. They do not repair assignment bias, missing exposure data, or unmeasured interference.", "",
              "## Reproducibility", "",
              "Run `.venv/bin/python src/experimentation/experiment_pipeline.py`. The analysis uses 10,000 customer bootstrap resamples with fixed seeds; source and code hashes, seed, dependencies, randomization checks, and output files are recorded in `reports/experiment_lineage.json`.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def _make_charts_proxy(rows):
    return rows


def run():
    REPORTS.mkdir(parents=True, exist_ok=True)
    VISUALS.mkdir(parents=True, exist_ok=True)
    panel = make_user_panel(ROOT)
    randomization = validate_assignment(ROOT, panel)
    group_users = {g: [r for r in panel if r["experiment_group"] == g] for g in (TREATMENT, CONTROL)}
    group_summaries = {g: summarize_group(group_users[g]) for g in (TREATMENT, CONTROL)}
    boot = bootstrap_comparisons(group_users[TREATMENT], group_users[CONTROL], group_summaries[TREATMENT], group_summaries[CONTROL],
                                 replicates=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED)
    metric_rows, conv_test = _make_primary_results(panel, group_summaries, boot)
    weekly_rows, novelty = analyze_novelty(group_users[TREATMENT], group_users[CONTROL], replicates=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED + 1)

    treatment_n = group_summaries[TREATMENT]["assigned_users"]
    commercial = []
    def incremental(metric, label, unit, interpretation):
        r = boot[metric]
        commercial.append({"label": label, "estimate": r["effect"] * treatment_n,
                           "ci_low": r["ci_low"] * treatment_n, "ci_high": r["ci_high"] * treatment_n,
                           "unit": unit, "interpretation": interpretation})
    incremental("night_orders_per_assigned_user", "Incremental night orders", "orders", "Treatment rate less control rate × treatment users.")
    incremental("day_orders_per_assigned_user", "Incremental day orders", "orders", "Positive indicates daytime spillover; negative indicates cannibalisation.")
    incremental("total_orders_per_assigned_user", "Incremental total orders", "orders", "Day plus night order-rate difference scaled to treatment users.")
    incremental("discount_per_assigned_user", "Incremental discounts", "INR", "Additional delivered-order discounts implied by the per-user contrast; already reflected in margin.")
    incremental("night_discount_per_assigned_user", "Incremental night discounts", "INR", "Night-order discount contrast; already reflected in margin.")
    incremental("contribution_per_assigned_user", "Incremental total contribution", "INR", "All-day contribution difference scaled to treatment users.")
    incremental("night_contribution_per_assigned_user", "Incremental night contribution", "INR", "Night contribution difference scaled to treatment users.")
    incremental("day_contribution_per_assigned_user", "Incremental day contribution", "INR", "Day contribution difference scaled to treatment users.")

    baseline_rows = []
    for r in randomization["baseline_balance"]:
        baseline_rows.append({k: ("" if v is None else v) for k, v in r.items()})
    write_csv(REPORTS / "experiment_randomization.csv", baseline_rows)
    write_csv(REPORTS / "experiment_metrics.csv", metric_rows)
    write_csv(REPORTS / "experiment_weekly.csv", weekly_rows)

    _charts(metric_rows, group_summaries, boot, weekly_rows, novelty)
    _markdown_report(REPORTS / "experiment_analysis.md", randomization, metric_rows, group_summaries, weekly_rows, novelty, commercial, BOOTSTRAP_SEED)

    lineage_paths = ["data/raw/experiment_assignment.csv", "data/raw/customers.csv", "data/processed/orders_clean.csv", "data/processed/refund_linkage.csv",
                     "data/processed/store_night_calendar.csv", "data/raw/cost_sheet.json", "data/raw/cost_rider_by_hour.csv",
                     "src/experimentation/randomization.py", "src/experimentation/metrics.py", "src/experimentation/statistical_tests.py",
                     "src/experimentation/bootstrap.py", "src/experimentation/novelty_analysis.py", "src/experimentation/experiment_pipeline.py"]
    out_files = ["reports/experiment_analysis.md", "reports/experiment_metrics.csv", "reports/experiment_weekly.csv", "reports/experiment_randomization.csv"] + [f"reports/experiment_visuals/{p.name}" for p in sorted(VISUALS.glob("*.png"))]
    lineage = {"run_at_utc": datetime.now(timezone.utc).isoformat(), "experiment_period": "[2026-09-28, 2026-11-23) IST",
               "treatment_group": TREATMENT, "control_group": CONTROL, "assigned_users": randomization["unique_assigned_users"],
               "bootstrap_replicates": BOOTSTRAP_REPLICATES, "primary_bootstrap_seed": BOOTSTRAP_SEED, "weekly_bootstrap_seed": BOOTSTRAP_SEED + 1,
               "assignment_integrity": {k: v for k, v in randomization.items() if k != "baseline_balance"}, "baseline_balance": randomization["baseline_balance"],
               "randomization_validity_note": "Assignment labels and observed covariate balance checked; allocation mechanism/exposure compliance not present in supplied data.",
               "input_and_code_sha256": {p: sha256(ROOT / p) for p in lineage_paths},
               "outputs": out_files, "output_sha256": {p: sha256(ROOT / p) for p in out_files}}
    (REPORTS / "experiment_lineage.json").write_text(json.dumps(lineage, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"assigned_users": randomization["unique_assigned_users"], "treatment_users": randomization["treatment_users"],
                      "control_users": randomization["control_users"], "max_abs_baseline_smd": randomization["max_abs_smd"],
                      "night_orders_per_user_treatment": float(group_summaries[TREATMENT]["night_orders_per_assigned_user"]),
                      "night_orders_per_user_control": float(group_summaries[CONTROL]["night_orders_per_assigned_user"]),
                      "observed_lift_pct": float(boot["night_orders_per_assigned_user"]["relative_lift_pct"]),
                      "bootstrap_replicates": BOOTSTRAP_REPLICATES, "outputs": out_files}, indent=2))


if __name__ == "__main__":
    run()
