"""Independent unit-economics calculation using CSV inputs and Decimal arithmetic."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any

from business_metrics import dec, hour_ist, is_night, read_csv

D = Decimal
LAUNCH_DATE = "2026-09-28"
END_DATE = "2026-11-23"


def calculate_unit_economics(root: Path) -> dict[str, Any]:
    clean = read_csv(root / "data/processed/orders_clean.csv")
    calendar = read_csv(root / "data/processed/store_night_calendar.csv")
    rates = {int(r["hour"]): dec(r["rider_cost_per_order"]) for r in read_csv(root / "data/raw/cost_rider_by_hour.csv")}
    costs = json.loads((root / "data/raw/cost_sheet.json").read_text())
    margin = dec(costs["gross_margin_on_goods"])
    packaging = dec(costs["packaging_cost_per_order"])
    refunds = defaultdict(lambda: {"gmv": D("0"), "discount": D("0"), "delivery_fee": D("0")})
    for row in clean:
        if row["status"] == "REFUNDED":
            p = refunds[row["cohort_order_id"]]
            p["gmv"] += dec(row["gmv"])
            p["discount"] += dec(row["discount"])
            p["delivery_fee"] += dec(row["delivery_fee"])

    launch_delivered = [r for r in clean if r["status"] == "DELIVERED" and LAUNCH_DATE <= r["cohort_created_at_ist"][:10] < END_DATE]
    night = [r for r in launch_delivered if is_night(r)]
    day = [r for r in launch_delivered if not is_night(r)]
    calendar_by_store_date = {(r["store_id"], r["night_start_date_ist"]): r for r in calendar}
    per_order = {}
    for order in launch_delivered:
        refund = refunds[order["order_id"]]
        revenue = margin * (dec(order["gmv"]) - dec(order["discount"]) + refund["gmv"] - refund["discount"]) + dec(order["delivery_fee"]) + refund["delivery_fee"]
        rider = rates[hour_ist(order)]
        store_cost = D("0")
        if is_night(order):
            night_record = calendar_by_store_date.get((order["store_id"], order["cohort_created_at_ist"][:10]))
            if night_record and int(night_record["delivered_night_order_count"]):
                store_cost = dec(night_record["fixed_store_night_cost_inr"]) / D(night_record["delivered_night_order_count"])
        per_order[order["order_id"]] = {"revenue": revenue, "rider": rider, "packaging": packaging, "base_contribution": revenue - rider - packaging, "store_cost_allocated": store_cost}

    # Subtract the entire calendar ledger, not just per-order allocations, so
    # an enabled store-night with no orders would still remain in total costs.
    all_fixed_cost = sum((dec(r["fixed_store_night_cost_inr"]) for r in calendar), D("0"))
    night_before_store = sum((per_order[r["order_id"]]["base_contribution"] for r in night), D("0"))
    day_contribution = sum((per_order[r["order_id"]]["base_contribution"] for r in day), D("0"))
    night_contribution = night_before_store - all_fixed_cost
    q6 = {
        "night": {"contribution": night_contribution, "orders": len(night), "per_order": night_contribution / D(len(night)),
                  "recognized_revenue": sum((per_order[r["order_id"]]["revenue"] for r in night), D("0")),
                  "rider_cost": sum((per_order[r["order_id"]]["rider"] for r in night), D("0")),
                  "packaging_cost": packaging * len(night), "store_cost": all_fixed_cost},
        "day": {"contribution": day_contribution, "orders": len(day), "per_order": day_contribution / D(len(day)),
                "recognized_revenue": sum((per_order[r["order_id"]]["revenue"] for r in day), D("0")),
                "rider_cost": sum((per_order[r["order_id"]]["rider"] for r in day), D("0")),
                "packaging_cost": packaging * len(day), "store_cost": D("0")},
        "units": "INR/order",
    }

    by_city = defaultdict(lambda: {"orders": 0, "night_orders": 0, "net_gmv": D("0"), "night_net_gmv": D("0"), "night_revenue": D("0"), "night_base": D("0"), "fixed": D("0")})
    for order in launch_delivered:
        c = by_city[order["city"]]
        refund = refunds[order["order_id"]]
        c["orders"] += 1
        c["net_gmv"] += dec(order["gmv"]) + refund["gmv"]
        if is_night(order):
            c["night_orders"] += 1
            c["night_net_gmv"] += dec(order["gmv"]) + refund["gmv"]
            c["night_revenue"] += per_order[order["order_id"]]["revenue"]
            c["night_base"] += per_order[order["order_id"]]["base_contribution"]
    for record in calendar:
        by_city[record["city"]]["fixed"] += dec(record["fixed_store_night_cost_inr"])
    city_economics = {}
    for city, c in by_city.items():
        contribution = c["night_base"] - c["fixed"]
        city_economics[city] = {"net_gmv": c["net_gmv"], "night_orders": c["night_orders"], "night_net_gmv": c["night_net_gmv"],
                                "night_recognized_net_revenue": c["night_revenue"], "night_contribution": contribution,
                                "night_contribution_per_order": contribution / D(c["night_orders"]) if c["night_orders"] else None,
                                "night_fixed_store_cost": c["fixed"]}

    hourly = []
    for hour in range(24):
        rows = [o for o in launch_delivered if hour_ist(o) == hour]
        n = len(rows)
        gross_gmv = D("0"); net_gmv = D("0"); revenue = D("0"); rider_sum = D("0"); store_alloc = D("0")
        for order in rows:
            refund = refunds[order["order_id"]]
            gross_gmv += dec(order["gmv"])
            net_gmv += dec(order["gmv"]) + refund["gmv"]
            revenue += per_order[order["order_id"]]["revenue"]
            rider_sum += per_order[order["order_id"]]["rider"]
            store_alloc += per_order[order["order_id"]]["store_cost_allocated"]
        pack_sum = packaging * n
        contribution = revenue - rider_sum - pack_sum - store_alloc
        hourly.append({"hour_ist": hour, "daypart": "night" if hour < 4 else "day", "orders": n,
                       "gmv_inr": gross_gmv, "net_gmv_inr": net_gmv, "recognized_net_revenue_inr": revenue,
                       "rider_cost_inr": rider_sum, "packaging_cost_inr": pack_sum,
                       "allocated_store_night_cost_inr": store_alloc, "contribution_inr": contribution,
                       "contribution_per_order_inr": contribution / D(n) if n else None})
    return {"q6": q6, "city_economics": city_economics, "hourly_economics": hourly}
