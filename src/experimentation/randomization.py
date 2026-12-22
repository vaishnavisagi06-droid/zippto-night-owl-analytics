"""Assignment integrity and baseline balance diagnostics."""
from __future__ import annotations

import csv
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

TREATMENT = "free_delivery"
CONTROL = "control"
IMBALANCE_THRESHOLD = 0.10


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def standardized_mean_difference(treatment: list[float], control: list[float], binary: bool = False) -> float | None:
    if not treatment or not control:
        return None
    mt = sum(treatment) / len(treatment)
    mc = sum(control) / len(control)
    if binary:
        vt = mt * (1 - mt)
        vc = mc * (1 - mc)
    else:
        vt = sum((x - mt) ** 2 for x in treatment) / max(len(treatment) - 1, 1)
        vc = sum((x - mc) ** 2 for x in control) / max(len(control) - 1, 1)
    pooled = ((vt + vc) / 2) ** 0.5
    return None if pooled == 0 else (mt - mc) / pooled


def validate_assignment(root: Path, panel: list[dict[str, Any]]) -> dict[str, Any]:
    assignments = read_csv(root / "data/raw/experiment_assignment.csv")
    customers = read_csv(root / "data/raw/customers.csv")
    ids = [r["customer_id"] for r in assignments]
    groups = Counter(r["experiment_group"] for r in assignments)
    customer_ids = {r["customer_id"] for r in customers}
    assigned_ids = set(ids)
    group_values = set(groups)
    assigned_dates = sorted({r["assigned_at"] for r in assignments})
    duplicate_assignment_ids = len(ids) - len(assigned_ids)
    unmatched_customers = assigned_ids - customer_ids
    customers_without_assignment = customer_ids - assigned_ids
    if duplicate_assignment_ids or unmatched_customers or group_values != {TREATMENT, CONTROL}:
        raise ValueError(f"Assignment integrity failed: duplicate IDs={duplicate_assignment_ids}, unmatched={len(unmatched_customers)}, groups={group_values}")
    if len(panel) != len(assignments) or {r["customer_id"] for r in panel} != assigned_ids:
        raise ValueError("User panel does not preserve every assigned customer exactly once")

    t = [r for r in panel if r["experiment_group"] == TREATMENT]
    c = [r for r in panel if r["experiment_group"] == CONTROL]
    balance = []
    def add(name, field, binary=False):
        tv = [float(r[field]) for r in t]
        cv = [float(r[field]) for r in c]
        smd = standardized_mean_difference(tv, cv, binary=binary)
        balance.append({"characteristic": name, "treatment_mean": sum(tv) / len(tv), "control_mean": sum(cv) / len(cv),
                        "smd_treatment_minus_control": smd, "absolute_smd": abs(smd) if smd is not None else None,
                        "imbalance_flag_abs_smd_ge_0_10": bool(smd is not None and abs(smd) >= IMBALANCE_THRESHOLD)})
    add("account tenure at assignment (days)", "tenure_days")
    for city in sorted({r["city"] for r in panel}):
        field = f"city_{city}"
        for row in panel:
            row[field] = int(row["city"] == city)
        add(f"customer city = {city}", field, binary=True)
    add("pre-launch any delivered order", "prelaunch_any_order", binary=True)
    add("pre-launch delivered orders per assigned user", "prelaunch_orders")
    add("pre-launch gross GMV per assigned user (INR)", "prelaunch_gmv")
    add("pre-launch night delivered orders per assigned user", "prelaunch_night_orders")
    max_abs = max((r["absolute_smd"] or 0 for r in balance), default=0)
    return {
        "assignment_rows": len(assignments), "unique_assigned_users": len(assigned_ids),
        "duplicate_assignment_ids": duplicate_assignment_ids, "treatment_users": groups[TREATMENT],
        "control_users": groups[CONTROL], "assignment_dates": assigned_dates,
        "customers_without_assignment": len(customers_without_assignment), "unmatched_assignment_customers": len(unmatched_customers),
        "max_abs_smd": max_abs, "smd_imbalance_threshold": IMBALANCE_THRESHOLD,
        "any_baseline_imbalance_flagged": any(r["imbalance_flag_abs_smd_ge_0_10"] for r in balance),
        "baseline_balance": balance,
    }
