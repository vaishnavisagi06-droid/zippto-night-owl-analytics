"""Customer-level nonparametric bootstrap for arm contrasts and weekly trends."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np

BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20261222
BATCH_SIZE = 24
FEATURES = ["night_orders", "night_active", "day_orders", "total_orders", "gross_gmv", "contribution", "refund_abs_gmv", "night_repeat",
            "night_contribution", "day_contribution", "discount", "night_discount"]
METRICS = ["night_conversion_rate", "night_orders_per_assigned_user", "day_orders_per_assigned_user", "total_orders_per_assigned_user",
           "aov", "gmv_per_assigned_user", "contribution_per_assigned_user", "contribution_per_order", "refund_rate", "night_repeat_rate"]
SUPPLEMENTAL_METRICS = ["night_contribution_per_assigned_user", "day_contribution_per_assigned_user", "discount_per_assigned_user",
                        "night_discount_per_assigned_user"]
BOOT_METRICS = METRICS + SUPPLEMENTAL_METRICS


def _matrix(users):
    return np.asarray([[float(u[k]) for k in FEATURES] for u in users], dtype=np.float64)


def _derive(sums, n):
    night_orders = sums[:, 0]
    night_active = sums[:, 1]
    day_orders = sums[:, 2]
    total_orders = sums[:, 3]
    gmv = sums[:, 4]
    contribution = sums[:, 5]
    refund_abs = sums[:, 6]
    repeat = sums[:, 7]
    night_contribution = sums[:, 8]
    day_contribution = sums[:, 9]
    discount = sums[:, 10]
    night_discount = sums[:, 11]
    return {
        "night_conversion_rate": night_active / n,
        "night_orders_per_assigned_user": night_orders / n,
        "day_orders_per_assigned_user": day_orders / n,
        "total_orders_per_assigned_user": total_orders / n,
        "aov": gmv / np.maximum(total_orders, 1),
        "gmv_per_assigned_user": gmv / n,
        "contribution_per_assigned_user": contribution / n,
        "contribution_per_order": contribution / np.maximum(total_orders, 1),
        "refund_rate": refund_abs / np.maximum(gmv, 1e-12),
        "night_repeat_rate": repeat / np.maximum(night_active, 1),
        "night_contribution_per_assigned_user": night_contribution / n,
        "day_contribution_per_assigned_user": day_contribution / n,
        "discount_per_assigned_user": discount / n,
        "night_discount_per_assigned_user": night_discount / n,
    }


def _bootstrap_group(users, replicates, rng, batch_size=BATCH_SIZE):
    data = _matrix(users)
    n = len(data)
    out = {name: np.empty(replicates, dtype=np.float64) for name in BOOT_METRICS}
    cursor = 0
    while cursor < replicates:
        batch = min(batch_size, replicates - cursor)
        sample = rng.integers(0, n, size=(batch, n), endpoint=False)
        sums = data[sample].sum(axis=1)
        derived = _derive(sums, n)
        for name in BOOT_METRICS:
            out[name][cursor:cursor + batch] = derived[name]
        cursor += batch
    return out


def _centered_bootstrap_p(draws: np.ndarray, observed: float) -> float:
    null_draws = draws - observed
    return (1 + np.count_nonzero(np.abs(null_draws) >= abs(observed))) / (len(draws) + 1)


def bootstrap_comparisons(treatment_users, control_users, point_treatment: dict[str, Any], point_control: dict[str, Any],
                          replicates=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED) -> dict[str, dict[str, float]]:
    rng = np.random.default_rng(seed)
    t_boot = _bootstrap_group(treatment_users, replicates, rng)
    c_boot = _bootstrap_group(control_users, replicates, rng)
    results = {}
    for metric in BOOT_METRICS:
        t_point = float(point_treatment[metric])
        c_point = float(point_control[metric])
        effect = t_point - c_point
        effect_draws = t_boot[metric] - c_boot[metric]
        lift_draws = 100 * effect_draws / np.maximum(np.abs(c_boot[metric]), 1e-12)
        results[metric] = {
            "treatment": t_point, "control": c_point, "effect": effect,
            "ci_low": float(np.quantile(effect_draws, 0.025)), "ci_high": float(np.quantile(effect_draws, 0.975)),
            "relative_lift_pct": 100 * effect / abs(c_point) if c_point else float("nan"),
            "relative_lift_ci_low_pct": float(np.quantile(lift_draws, 0.025)),
            "relative_lift_ci_high_pct": float(np.quantile(lift_draws, 0.975)),
            "p_value": _centered_bootstrap_p(effect_draws, effect),
            "treatment_ci_low": float(np.quantile(t_boot[metric], 0.025)),
            "treatment_ci_high": float(np.quantile(t_boot[metric], 0.975)),
            "control_ci_low": float(np.quantile(c_boot[metric], 0.025)),
            "control_ci_high": float(np.quantile(c_boot[metric], 0.975)),
        }
    return results


def _weekly_matrix(users, key):
    return np.asarray([u[key] for u in users], dtype=np.float64)


def _bootstrap_week_group(users, replicates, rng, batch_size=BATCH_SIZE):
    night_orders = _weekly_matrix(users, "weekly_night_orders")
    converters = _weekly_matrix(users, "weekly_night_conversion")
    contribution = _weekly_matrix(users, "weekly_contribution")
    n = len(users)
    out_orders = np.empty((replicates, 8), dtype=np.float64)
    out_conversion = np.empty((replicates, 8), dtype=np.float64)
    out_contribution = np.empty((replicates, 8), dtype=np.float64)
    cursor = 0
    while cursor < replicates:
        batch = min(batch_size, replicates - cursor)
        idx = rng.integers(0, n, size=(batch, n), endpoint=False)
        out_orders[cursor:cursor + batch] = night_orders[idx].sum(axis=1) / n
        out_conversion[cursor:cursor + batch] = converters[idx].sum(axis=1) / n
        out_contribution[cursor:cursor + batch] = contribution[idx].sum(axis=1) / n
        cursor += batch
    return out_orders, out_conversion, out_contribution


def bootstrap_weekly_effects(treatment_users, control_users, replicates=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED + 1):
    rng = np.random.default_rng(seed)
    to, tc, tm = _bootstrap_week_group(treatment_users, replicates, rng)
    co, cc, cm = _bootstrap_week_group(control_users, replicates, rng)
    order_diff, conv_diff, cm_diff = to - co, tc - cc, tm - cm
    order_lift = 100 * order_diff / np.maximum(co, 1e-12)
    t = np.arange(8, dtype=np.float64)
    t_center = t - t.mean()
    denom = np.sum(t_center ** 2)
    slope_draws = order_diff @ t_center / denom
    point_t_order = _weekly_matrix(treatment_users, "weekly_night_orders").mean(axis=0)
    point_c_order = _weekly_matrix(control_users, "weekly_night_orders").mean(axis=0)
    point_diff = point_t_order - point_c_order
    point_slope = float(point_diff @ t_center / denom)
    novelty_draws = order_diff[:, 0] - order_diff[:, 1:].mean(axis=1)
    point_novelty = float(point_diff[0] - point_diff[1:].mean())
    return {
        "order_diff_draws": order_diff, "order_lift_draws": order_lift,
        "conversion_diff_draws": conv_diff, "cm_diff_draws": cm_diff,
        "slope_orders_per_user_per_week": point_slope,
        "slope_ci_low": float(np.quantile(slope_draws, 0.025)), "slope_ci_high": float(np.quantile(slope_draws, 0.975)),
        "slope_p_value": _centered_bootstrap_p(slope_draws, point_slope),
        "week1_minus_later_effect": point_novelty,
        "week1_minus_later_ci_low": float(np.quantile(novelty_draws, 0.025)),
        "week1_minus_later_ci_high": float(np.quantile(novelty_draws, 0.975)),
        "week1_minus_later_p_value": _centered_bootstrap_p(novelty_draws, point_novelty),
        "weekly_order_diff": point_diff,
        "weekly_treatment_order_rate": point_t_order,
        "weekly_control_order_rate": point_c_order,
        "weekly_treatment_conversion": _weekly_matrix(treatment_users, "weekly_night_conversion").mean(axis=0),
        "weekly_control_conversion": _weekly_matrix(control_users, "weekly_night_conversion").mean(axis=0),
        "weekly_treatment_cm": _weekly_matrix(treatment_users, "weekly_contribution").mean(axis=0),
        "weekly_control_cm": _weekly_matrix(control_users, "weekly_contribution").mean(axis=0),
        "weekly_order_diff_ci_low": np.quantile(order_diff, 0.025, axis=0),
        "weekly_order_diff_ci_high": np.quantile(order_diff, 0.975, axis=0),
        "weekly_order_lift_ci_low": np.quantile(order_lift, 0.025, axis=0),
        "weekly_order_lift_ci_high": np.quantile(order_lift, 0.975, axis=0),
        "weekly_conversion_diff_ci_low": np.quantile(conv_diff, 0.025, axis=0),
        "weekly_conversion_diff_ci_high": np.quantile(conv_diff, 0.975, axis=0),
        "weekly_cm_diff_ci_low": np.quantile(cm_diff, 0.025, axis=0),
        "weekly_cm_diff_ci_high": np.quantile(cm_diff, 0.975, axis=0),
    }
