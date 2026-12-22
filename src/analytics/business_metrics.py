"""Independent CSV/Decimal implementation of Zippto Night Owl business metrics."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

START_DATE = "2026-08-03"
LAUNCH_DATE = "2026-09-28"
END_DATE = "2026-11-23"  # exclusive
NIGHT_END_HOUR = 4
D = Decimal


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def dec(value: str | int | float | Decimal) -> Decimal:
    return value if isinstance(value, Decimal) else D(str(value))


def cohort_date(row: dict[str, str]) -> str:
    return row["cohort_created_at_ist"][:10]


def hour_ist(row: dict[str, str]) -> int:
    return int(row["created_at_ist"][11:13])


def since_launch(row: dict[str, str]) -> bool:
    day = cohort_date(row)
    return LAUNCH_DATE <= day < END_DATE


def in_full_window(row: dict[str, str]) -> bool:
    day = cohort_date(row)
    return START_DATE <= day < END_DATE


def is_night(row: dict[str, str]) -> bool:
    return hour_ist(row) < NIGHT_END_HOUR


def load_inputs(root: Path) -> dict[str, Any]:
    clean = read_csv(root / "data/processed/orders_clean.csv")
    dispositions = read_csv(root / "data/processed/row_disposition.csv")
    raw_orders = read_csv(root / "data/raw/orders.csv")
    refunds_linkage = read_csv(root / "data/processed/refund_linkage.csv")
    calendar = read_csv(root / "data/processed/store_night_calendar.csv")
    rates = {int(r["hour"]): dec(r["rider_cost_per_order"]) for r in read_csv(root / "data/raw/cost_rider_by_hour.csv")}
    assignments = read_csv(root / "data/raw/experiment_assignment.csv")
    costs = __import__("json").loads((root / "data/raw/cost_sheet.json").read_text())
    return locals()


def calculate_business_metrics(root: Path) -> dict[str, Any]:
    x = load_inputs(root)
    clean, dispositions, raw_orders, calendar, rates, assignments, costs = (x[k] for k in ("clean", "dispositions", "raw_orders", "calendar", "rates", "assignments", "costs"))
    delivered = [r for r in clean if r["status"] == "DELIVERED" and r["is_test"] == "False" and in_full_window(r)]
    launch_orders = [r for r in delivered if since_launch(r)]
    refunds_by_parent: dict[str, dict[str, Decimal]] = defaultdict(lambda: {"gmv": D("0"), "discount": D("0"), "fee": D("0"), "count": D("0")})
    for r in clean:
        if r["status"] == "REFUNDED":
            p = refunds_by_parent[r["cohort_order_id"]]
            p["gmv"] += dec(r["gmv"])
            p["discount"] += dec(r["discount"])
            p["fee"] += dec(r["delivery_fee"])
            p["count"] += 1

    all_count = len(delivered)
    night_orders = [r for r in launch_orders if is_night(r)]
    day_orders = [r for r in launch_orders if not is_night(r)]
    city_net_gmv: dict[str, Decimal] = defaultdict(lambda: D("0"))
    for o in launch_orders:
        city_net_gmv[o["city"]] += dec(o["gmv"]) + refunds_by_parent[o["order_id"]]["gmv"]

    def sum_gmv(rows):
        return sum((dec(r["gmv"]) for r in rows), D("0"))

    def refund_abs(rows):
        return sum((abs(refunds_by_parent[r["order_id"]]["gmv"]) for r in rows), D("0"))

    def timely(rows):
        return sum(dec(r["delivered_minutes"]) <= dec(r["promised_minutes"]) for r in rows)

    assignment_counts = Counter(r["experiment_group"] for r in assignments)
    assignment_orders = Counter()
    for o in night_orders:
        assignment_orders[o["customer_id"]] += 1
    assignment_groups = {g: {"users": n, "orders": sum(assignment_orders[r["customer_id"]] for r in assignments if r["experiment_group"] == g)} for g, n in assignment_counts.items()}
    for g, item in assignment_groups.items():
        item["orders_per_user"] = D(item["orders"]) / D(item["users"])
    treatment = assignment_groups["free_delivery"]["orders_per_user"]
    control = assignment_groups["control"]["orders_per_user"]

    metrics = {
        "q1": {"value": all_count, "numerator": all_count, "denominator": None, "units": "delivered orders"},
        "q2": {"city_net_gmv": dict(city_net_gmv), "numerator": None, "denominator": None, "units": "INR"},
        "q3": {"night_orders": len(night_orders), "delivered_orders": len(launch_orders), "value_pct": D(100) * D(len(night_orders)) / D(len(launch_orders)), "units": "%"},
        "q4": {"night": {"gmv_sum": sum_gmv(night_orders), "orders": len(night_orders), "average": sum_gmv(night_orders) / D(len(night_orders))}, "day": {"gmv_sum": sum_gmv(day_orders), "orders": len(day_orders), "average": sum_gmv(day_orders) / D(len(day_orders))}, "units": "INR/order"},
        "q5": {"night": {"on_time": timely(night_orders), "orders": len(night_orders)}, "day": {"on_time": timely(day_orders), "orders": len(day_orders)}, "units": "%"},
        "q7": {"city_economics": {}},
        "q8": {},
        "q9": {"night": {"refund_gmv": refund_abs(night_orders), "gmv": sum_gmv(night_orders), "orders": len(night_orders)}, "day": {"refund_gmv": refund_abs(day_orders), "gmv": sum_gmv(day_orders), "orders": len(day_orders)}, "units": "%"},
        "q10": {"value": sum(r["disposition"] == "duplicate_copy_removed" for r in dispositions), "units": "duplicate source rows"},
        "q11": {"value": sum(r["created_at"].endswith("Z") for r in raw_orders), "denominator": len(raw_orders), "units": "raw UTC-stamped rows"},
        "q12": {"groups": assignment_groups, "lift_pct": D(100) * (treatment / control - D("1")), "units": "night orders/assigned user; % lift"},
        "_launch_orders": launch_orders,
        "_night_orders": night_orders,
        "_day_orders": day_orders,
        "_refunds_by_parent": refunds_by_parent,
        "_calendar": calendar,
        "_rates": rates,
        "_costs": costs,
        "_assignments": assignments,
        "_all_delivered": delivered,
    }
    repeat_counts = Counter()
    for o in night_orders:
        repeat_counts[o["customer_id"]] += 1
    eligible_night_customers = len(repeat_counts)
    repeated_night_customers = sum(n >= 2 for n in repeat_counts.values())
    metrics["q8"] = {"repeat_customers": repeated_night_customers, "eligible_night_customers": eligible_night_customers,
                      "value_pct": D(100) * D(repeated_night_customers) / D(eligible_night_customers), "units": "%"}
    for part, rows in (("night", night_orders), ("day", day_orders)):
        metrics["q5"][part]["value_pct"] = D(100) * D(metrics["q5"][part]["on_time"]) / D(metrics["q5"][part]["orders"])
        metrics["q9"][part]["value_pct"] = D(100) * metrics["q9"][part]["refund_gmv"] / metrics["q9"][part]["gmv"]

    # Per-order recognized revenue follows the documented goods-margin formula.
    margin = dec(costs["gross_margin_on_goods"])
    packaging = dec(costs["packaging_cost_per_order"])
    store_cost = dec(costs["night_store_cost_per_store_per_night_inr"])
    calendar_by_store_date = {(r["store_id"], r["night_start_date_ist"]): r for r in calendar}
    order_base_contribution: dict[str, Decimal] = {}
    order_net_revenue: dict[str, Decimal] = {}
    order_rider: dict[str, Decimal] = {}
    order_store_alloc: dict[str, Decimal] = {}
    for o in launch_orders:
        refund = refunds_by_parent[o["order_id"]]
        recognized = margin * (dec(o["gmv"]) - dec(o["discount"]) + refund["gmv"] - refund["discount"]) + dec(o["delivery_fee"]) + refund["fee"]
        rider = rates[hour_ist(o)]
        base = recognized - rider - packaging
        order_net_revenue[o["order_id"]] = recognized
        order_rider[o["order_id"]] = rider
        order_base_contribution[o["order_id"]] = base
        alloc = D("0")
        if is_night(o):
            cal = calendar_by_store_date.get((o["store_id"], cohort_date(o)))
            if cal and int(cal["delivered_night_order_count"]):
                alloc = dec(cal["fixed_store_night_cost_inr"]) / D(cal["delivered_night_order_count"])
        order_store_alloc[o["order_id"]] = alloc

    total_fixed_store_cost = sum((dec(r["fixed_store_night_cost_inr"]) for r in calendar), D("0"))
    night_base = sum((order_base_contribution[o["order_id"]] for o in night_orders), D("0"))
    day_base = sum((order_base_contribution[o["order_id"]] for o in day_orders), D("0"))
    night_contribution = night_base - total_fixed_store_cost
    day_contribution = day_base
    metrics["q6"] = {
        "night": {"contribution": night_contribution, "orders": len(night_orders), "per_order": night_contribution / D(len(night_orders)),
                  "recognized_revenue": sum((order_net_revenue[o["order_id"]] for o in night_orders), D("0")),
                  "rider_cost": sum((order_rider[o["order_id"]] for o in night_orders), D("0")),
                  "packaging_cost": packaging * len(night_orders), "store_cost": total_fixed_store_cost},
        "day": {"contribution": day_contribution, "orders": len(day_orders), "per_order": day_contribution / D(len(day_orders)),
                "recognized_revenue": sum((order_net_revenue[o["order_id"]] for o in day_orders), D("0")),
                "rider_cost": sum((order_rider[o["order_id"]] for o in day_orders), D("0")),
                "packaging_cost": packaging * len(day_orders), "store_cost": D("0")},
        "units": "INR/order",
    }

    city_night_counts = Counter(o["city"] for o in night_orders)
    city_night_base = defaultdict(lambda: D("0"))
    city_night_gmv = defaultdict(lambda: D("0"))
    city_night_revenue = defaultdict(lambda: D("0"))
    for o in night_orders:
        city_night_base[o["city"]] += order_base_contribution[o["order_id"]]
        city_night_gmv[o["city"]] += dec(o["gmv"]) + refunds_by_parent[o["order_id"]]["gmv"]
        city_night_revenue[o["city"]] += order_net_revenue[o["order_id"]]
    fixed_by_city = defaultdict(lambda: D("0"))
    for row in calendar:
        fixed_by_city[row["city"]] += dec(row["fixed_store_night_cost_inr"])
    city_econ = {}
    for city in sorted(set(city_net_gmv) | set(city_night_counts)):
        n = city_night_counts[city]
        cm = city_night_base[city] - fixed_by_city[city]
        city_econ[city] = {
            "net_gmv": city_net_gmv.get(city, D("0")), "night_orders": n,
            "night_net_gmv": city_night_gmv[city], "night_recognized_net_revenue": city_night_revenue[city],
            "night_contribution": cm, "night_contribution_per_order": cm / D(n) if n else None,
            "night_fixed_store_cost": fixed_by_city[city],
        }
    metrics["q7"]["city_economics"] = city_econ

    hourly = []
    for hour in range(24):
        rows = [o for o in launch_orders if hour_ist(o) == hour]
        n = len(rows)
        part = "night" if hour < 4 else "day"
        # Distribute fixed store-night cost over all delivered night orders at the same store/date.
        fixed_alloc = sum((order_store_alloc[o["order_id"]] for o in rows), D("0"))
        gross_margin_revenue = sum((order_net_revenue[o["order_id"]] for o in rows), D("0"))
        rider_sum = sum((order_rider[o["order_id"]] for o in rows), D("0"))
        pack_sum = packaging * n
        contribution = gross_margin_revenue - rider_sum - pack_sum - fixed_alloc
        hourly.append({"hour_ist": hour, "daypart": part, "orders": n, "gmv_inr": sum_gmv(rows),
                       "net_gmv_inr": sum((dec(o["gmv"]) + refunds_by_parent[o["order_id"]]["gmv"] for o in rows), D("0")),
                       "recognized_net_revenue_inr": gross_margin_revenue, "rider_cost_inr": rider_sum,
                       "packaging_cost_inr": pack_sum, "allocated_store_night_cost_inr": fixed_alloc,
                       "contribution_inr": contribution, "contribution_per_order_inr": contribution / D(n) if n else None})
    metrics["_city_economics"] = city_econ
    metrics["_hourly_economics"] = hourly
    return metrics
