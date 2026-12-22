"""All-assigned-user panel and experiment outcomes from validated cleaned orders."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

D = Decimal
LAUNCH = date(2026, 9, 28)
END = date(2026, 11, 23)
PRE_START = date(2026, 8, 3)
WEEK_COUNT = 8


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def dec(value: str | int | Decimal) -> Decimal:
    return value if isinstance(value, Decimal) else D(str(value))


def make_user_panel(root: Path) -> list[dict[str, Any]]:
    assignments = read_csv(root / "data/raw/experiment_assignment.csv")
    customers = {r["customer_id"]: r for r in read_csv(root / "data/raw/customers.csv")}
    panel: dict[str, dict[str, Any]] = {}
    for assignment in assignments:
        cid = assignment["customer_id"]
        if cid in panel:
            raise ValueError(f"Duplicate experiment assignment for {cid}")
        customer = customers.get(cid)
        if customer is None:
            raise ValueError(f"Assigned customer {cid} missing from customer dimension")
        signup = date.fromisoformat(customer["signup_date"])
        assigned_at = date.fromisoformat(assignment["assigned_at"])
        age_days = (assigned_at - signup).days
        panel[cid] = {
            "customer_id": cid, "experiment_group": assignment["experiment_group"],
            "assigned_at": assignment["assigned_at"], "city": customer["city"],
            "signup_date": customer["signup_date"], "tenure_days": age_days,
            "prelaunch_orders": 0, "prelaunch_any_order": 0, "prelaunch_gmv": D("0"), "prelaunch_night_orders": 0,
            "night_orders": 0, "day_orders": 0, "total_orders": 0,
            "gross_gmv": D("0"), "discount": D("0"), "night_discount": D("0"), "day_discount": D("0"),
            "refund_abs_gmv": D("0"), "contribution": D("0"), "night_contribution": D("0"), "day_contribution": D("0"),
            "weekly_night_orders": [0] * WEEK_COUNT, "weekly_night_conversion": [0] * WEEK_COUNT,
            "weekly_contribution": [D("0")] * WEEK_COUNT,
        }
    clean = read_csv(root / "data/processed/orders_clean.csv")
    refund_by_parent: dict[str, dict[str, Decimal]] = defaultdict(lambda: {"gmv": D("0"), "discount": D("0"), "fee": D("0")})
    for row in clean:
        if row["status"] == "REFUNDED":
            refund = refund_by_parent[row["cohort_order_id"]]
            refund["gmv"] += dec(row["gmv"])
            refund["discount"] += dec(row["discount"])
            refund["fee"] += dec(row["delivery_fee"])

    costs = json.loads((root / "data/raw/cost_sheet.json").read_text())
    gross_margin = dec(costs["gross_margin_on_goods"])
    packaging = dec(costs["packaging_cost_per_order"])
    rates = {int(r["hour"]): dec(r["rider_cost_per_order"]) for r in read_csv(root / "data/raw/cost_rider_by_hour.csv")}
    calendar = {(r["store_id"], r["night_start_date_ist"]): r for r in read_csv(root / "data/processed/store_night_calendar.csv")}

    for order in clean:
        if order["status"] != "DELIVERED" or order["is_test"] != "False":
            continue
        cid = order["customer_id"]
        # Test rows were removed by the validated cleaner; all remaining delivered customers must be assigned.
        if cid not in panel:
            raise ValueError(f"Clean delivered order customer {cid} is not assigned")
        order_day = date.fromisoformat(order["cohort_created_at_ist"][:10])
        user = panel[cid]
        hour = int(order["created_at_ist"][11:13])
        night = hour < 4
        if PRE_START <= order_day < LAUNCH:
            user["prelaunch_orders"] += 1
            user["prelaunch_any_order"] = 1
            user["prelaunch_gmv"] += dec(order["gmv"])
            user["prelaunch_night_orders"] += int(night)
            continue
        if not LAUNCH <= order_day < END:
            continue
        user["total_orders"] += 1
        user["gross_gmv"] += dec(order["gmv"])
        user["discount"] += dec(order["discount"])
        if night:
            user["night_orders"] += 1
            user["night_discount"] += dec(order["discount"])
        else:
            user["day_orders"] += 1
            user["day_discount"] += dec(order["discount"])

        refund = refund_by_parent[order["order_id"]]
        recognized_net_revenue = gross_margin * (dec(order["gmv"]) - dec(order["discount"]) + refund["gmv"] - refund["discount"]) + dec(order["delivery_fee"]) + refund["fee"]
        rider = rates[hour]
        store_cost_allocation = D("0")
        if night:
            store_night = calendar.get((order["store_id"], order_day.isoformat()))
            if store_night is None:
                raise ValueError(f"Night delivered order missing store-night calendar row: {order['order_id']}")
            count = int(store_night["delivered_night_order_count"])
            if count > 0:
                store_cost_allocation = dec(store_night["fixed_store_night_cost_inr"]) / D(count)
        contribution = recognized_net_revenue - rider - packaging - store_cost_allocation
        user["contribution"] += contribution
        user["refund_abs_gmv"] += abs(refund["gmv"])
        if night:
            user["night_contribution"] += contribution
        else:
            user["day_contribution"] += contribution
        week = (order_day - LAUNCH).days // 7
        if 0 <= week < WEEK_COUNT:
            user["weekly_night_orders"][week] += int(night)
            user["weekly_contribution"][week] += contribution

    for user in panel.values():
        user["night_active"] = int(user["night_orders"] >= 1)
        user["night_repeat"] = int(user["night_orders"] >= 2)
        user["any_order"] = int(user["total_orders"] > 0)
        user["night_conversion"] = user["night_active"]
        user["weekly_night_conversion"] = [int(n > 0) for n in user["weekly_night_orders"]]
    return list(panel.values())


def summarize_group(users: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(users)
    if not n:
        raise ValueError("Empty experiment group")
    orders = sum(u["total_orders"] for u in users)
    night_orders = sum(u["night_orders"] for u in users)
    day_orders = sum(u["day_orders"] for u in users)
    gross_gmv = sum((u["gross_gmv"] for u in users), D("0"))
    cm = sum((u["contribution"] for u in users), D("0"))
    refunds = sum((u["refund_abs_gmv"] for u in users), D("0"))
    night_users = sum(u["night_active"] for u in users)
    repeat_users = sum(u["night_repeat"] for u in users)
    return {
        "assigned_users": n, "night_orders": night_orders, "night_conversion_rate": D(night_users) / D(n),
        "night_orders_per_assigned_user": D(night_orders) / D(n), "day_orders_per_assigned_user": D(day_orders) / D(n),
        "total_orders_per_assigned_user": D(orders) / D(n), "aov": gross_gmv / D(orders) if orders else None,
        "gmv_per_assigned_user": gross_gmv / D(n), "contribution_per_assigned_user": cm / D(n),
        "contribution_per_order": cm / D(orders) if orders else None,
        "refund_rate": refunds / gross_gmv if gross_gmv else None,
        "night_repeat_rate": D(repeat_users) / D(night_users) if night_users else None,
        "night_users": night_users, "repeat_night_users": repeat_users,
        "total_orders": orders, "day_orders": day_orders, "gross_gmv": gross_gmv,
        "discounts": sum((u["discount"] for u in users), D("0")),
        "night_discount": sum((u["night_discount"] for u in users), D("0")),
        "day_discount": sum((u["day_discount"] for u in users), D("0")),
        "contribution_total": cm,
        "night_contribution_total": sum((u["night_contribution"] for u in users), D("0")),
        "day_contribution_total": sum((u["day_contribution"] for u in users), D("0")),
        "night_contribution_per_assigned_user": sum((u["night_contribution"] for u in users), D("0")) / D(n),
        "day_contribution_per_assigned_user": sum((u["day_contribution"] for u in users), D("0")) / D(n),
        "discount_per_assigned_user": sum((u["discount"] for u in users), D("0")) / D(n),
        "night_discount_per_assigned_user": sum((u["night_discount"] for u in users), D("0")) / D(n),
    }
