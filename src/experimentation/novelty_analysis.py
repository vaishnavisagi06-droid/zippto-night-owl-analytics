"""Weekly treatment effects and user-clustered novelty diagnostics."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from bootstrap import bootstrap_weekly_effects

LAUNCH = date(2026, 9, 28)


def analyze_novelty(treatment_users: list[dict[str, Any]], control_users: list[dict[str, Any]], replicates=10_000, seed=20261223):
    boot = bootstrap_weekly_effects(treatment_users, control_users, replicates=replicates, seed=seed)
    rows = []
    treatment_n, control_n = len(treatment_users), len(control_users)
    for w in range(8):
        start = LAUNCH + timedelta(days=7 * w)
        end = start + timedelta(days=7)
        tn = sum(u["weekly_night_orders"][w] for u in treatment_users)
        cn = sum(u["weekly_night_orders"][w] for u in control_users)
        tc = sum(u["weekly_night_conversion"][w] for u in treatment_users)
        cc = sum(u["weekly_night_conversion"][w] for u in control_users)
        tm = sum(float(u["weekly_contribution"][w]) for u in treatment_users) / treatment_n
        cm = sum(float(u["weekly_contribution"][w]) for u in control_users) / control_n
        tr = tn / treatment_n
        cr = cn / control_n
        lift = 100 * (tr / cr - 1) if cr else float("nan")
        rows.append({
            "week_number": w + 1, "week_start_ist": start.isoformat(), "week_end_exclusive_ist": end.isoformat(),
            "treatment_assigned_users": treatment_n, "control_assigned_users": control_n,
            "treatment_night_orders": tn, "control_night_orders": cn,
            "treatment_night_orders_per_assigned_user": tr, "control_night_orders_per_assigned_user": cr,
            "night_orders_per_user_effect": tr - cr, "night_orders_per_user_effect_ci_low": float(boot["weekly_order_diff_ci_low"][w]),
            "night_orders_per_user_effect_ci_high": float(boot["weekly_order_diff_ci_high"][w]),
            "treatment_night_conversion": tc / treatment_n, "control_night_conversion": cc / control_n,
            "night_conversion_effect_pp": 100 * (tc / treatment_n - cc / control_n),
            "night_conversion_effect_ci_low_pp": 100 * float(boot["weekly_conversion_diff_ci_low"][w]),
            "night_conversion_effect_ci_high_pp": 100 * float(boot["weekly_conversion_diff_ci_high"][w]),
            "weekly_treatment_lift_pct": lift,
            "weekly_treatment_lift_ci_low_pct": float(boot["weekly_order_lift_ci_low"][w]),
            "weekly_treatment_lift_ci_high_pct": float(boot["weekly_order_lift_ci_high"][w]),
            "treatment_contribution_per_assigned_user_inr": tm,
            "control_contribution_per_assigned_user_inr": cm,
            "contribution_per_user_effect_inr": tm - cm,
            "contribution_per_user_effect_ci_low_inr": float(boot["weekly_cm_diff_ci_low"][w]),
            "contribution_per_user_effect_ci_high_inr": float(boot["weekly_cm_diff_ci_high"][w]),
        })
    slope = boot["slope_orders_per_user_per_week"]
    if boot["slope_ci_low"] > 0:
        trend = "increasing"
    elif boot["slope_ci_high"] < 0:
        trend = "declining"
    else:
        trend = "no clear linear trend"
    first_later = boot["week1_minus_later_effect"]
    novelty = ("week 1 effect is significantly larger than weeks 2–8" if boot["week1_minus_later_ci_low"] > 0 else
               "week 1 effect is significantly smaller than weeks 2–8" if boot["week1_minus_later_ci_high"] < 0 else
               "no clear week 1 novelty spike relative to weeks 2–8")
    return rows, {
        "bootstrap_replicates": replicates, "bootstrap_seed": seed,
        "order_effect_slope_per_week": slope, "order_effect_slope_ci_low": boot["slope_ci_low"],
        "order_effect_slope_ci_high": boot["slope_ci_high"], "order_effect_slope_p_value": boot["slope_p_value"],
        "linear_trend_assessment": trend,
        "week1_minus_later_mean_effect": first_later,
        "week1_minus_later_ci_low": boot["week1_minus_later_ci_low"],
        "week1_minus_later_ci_high": boot["week1_minus_later_ci_high"],
        "week1_minus_later_p_value": boot["week1_minus_later_p_value"],
        "novelty_assessment": novelty,
        "positive_weekly_order_effects": sum(r["night_orders_per_user_effect"] > 0 for r in rows),
        "week_count": len(rows),
    }
