"""Inference helpers for randomized user-level experiment outcomes."""
from __future__ import annotations

import math
from typing import Iterable


def wilson_interval(successes: int, total: int, alpha: float = 0.05) -> tuple[float, float]:
    if total <= 0:
        return (float("nan"), float("nan"))
    z = 1.959963984540054
    p = successes / total
    den = 1 + z * z / total
    center = (p + z * z / (2 * total)) / den
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / den
    return center - half, center + half


def two_proportion_test(t_success: int, t_n: int, c_success: int, c_n: int) -> dict[str, float]:
    pt, pc = t_success / t_n, c_success / c_n
    pooled = (t_success + c_success) / (t_n + c_n)
    se_null = math.sqrt(pooled * (1 - pooled) * (1 / t_n + 1 / c_n))
    z = (pt - pc) / se_null if se_null else 0.0
    p_value = math.erfc(abs(z) / math.sqrt(2))
    lt, ut = wilson_interval(t_success, t_n)
    lc, uc = wilson_interval(c_success, c_n)
    difference = pt - pc
    lower = difference - math.sqrt((pt - lt) ** 2 + (uc - pc) ** 2)
    upper = difference + math.sqrt((ut - pt) ** 2 + (pc - lc) ** 2)
    return {"difference": difference, "ci_low": lower, "ci_high": upper, "z_statistic": z, "p_value": p_value,
            "treatment_rate": pt, "control_rate": pc}


def holm_adjust(p_values: Iterable[float]) -> list[float]:
    values = list(p_values)
    order = sorted(range(len(values)), key=lambda i: values[i])
    adjusted = [0.0] * len(values)
    running = 0.0
    m = len(values)
    for rank, i in enumerate(order):
        candidate = min(1.0, (m - rank) * values[i])
        running = max(running, candidate)
        adjusted[i] = running
    return adjusted
