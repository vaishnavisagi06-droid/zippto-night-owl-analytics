#!/usr/bin/env python3
"""Normalize and deduplicate Zippto Night Owl rows under approved policies.

Raw files are read only. Outputs are written to data/processed/.
"""
import csv
import json
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "orders.csv"
OUT = ROOT / "data" / "processed"
IST = ZoneInfo("Asia/Kolkata")
WINDOW_START = datetime(2026, 8, 3, 0, 0, tzinfo=IST)
WINDOW_END = datetime(2026, 11, 23, 0, 0, tzinfo=IST)
LAUNCH_START = datetime(2026, 9, 28, 0, 0, tzinfo=IST)
CITY_MAP = {
    "bombay": "Mumbai", "mumbai": "Mumbai",
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "gurgaon": "Gurugram", "gurugram": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
# These fields define whether same-key rows are the same meaningful event after
# approved normalization. source_system is retained as provenance, not treated
# as a business-field conflict. Original values remain in output columns.
BUSINESS_FIELDS = (
    "order_id", "customer_id", "store_id", "rider_id", "city_normalized",
    "created_at_ist", "status", "gmv", "discount", "delivery_fee",
    "promo_code_normalized", "promised_minutes", "delivered_minutes", "is_test",
)


def normalize_timestamp(value: str) -> str:
    if value.endswith("Z"):
        dt = datetime.fromisoformat(value[:-1] + "+00:00").astimezone(IST)
    else:
        dt = datetime.fromisoformat(value).replace(tzinfo=IST)
    return dt.isoformat(timespec="seconds")


def normalize_city(value: str) -> str:
    trimmed = value.strip()
    return CITY_MAP.get(trimmed.casefold(), trimmed)


def in_reporting_window(value: str) -> bool:
    return WINDOW_START <= datetime.fromisoformat(value) < WINDOW_END


def read_orders():
    with RAW.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    raw_rows = read_orders()
    enriched = []
    groups = defaultdict(list)
    for source_row, row in enumerate(raw_rows, start=2):
        e = dict(row)
        e["source_row_number"] = source_row
        e["created_at_ist"] = normalize_timestamp(row["created_at"])
        e["timestamp_provenance"] = "UTC_Z" if row["created_at"].endswith("Z") else "ASSUMED_IST_APP_NAIVE"
        e["city_normalized"] = normalize_city(row["city"])
        e["promo_code_normalized"] = row["promo_code"].strip()
        e["has_promo"] = "False" if not e["promo_code_normalized"] else "True"
        enriched.append(e)
        groups[row["order_id"]].append(e)

    delivered_by_id = {r["order_id"]: r for r in enriched if r["status"] == "DELIVERED" and r["is_test"] != "True"}
    for r in enriched:
        parent_id = r["order_id"][:-2] if r["status"] == "REFUNDED" and r["order_id"].endswith("-R") else ""
        parent = delivered_by_id.get(parent_id)
        r["cohort_order_id"] = parent_id if parent else r["order_id"]
        r["cohort_created_at_ist"] = parent["created_at_ist"] if parent else r["created_at_ist"]
        r["window_basis"] = "parent_order_created_at_ist" if parent else "row_created_at_ist"

    dispositions = {}
    canonical = []
    quarantined = []
    duplicate_summary = []
    excluded_test_duplicate_groups = 0
    for oid, group in groups.items():
        group = sorted(group, key=lambda r: r["source_row_number"])
        if all(r["is_test"] == "True" for r in group):
            if len(group) > 1:
                excluded_test_duplicate_groups += 1
            for r in group:
                dispositions[r["source_row_number"]] = ("excluded_test", "is_test=True", "")
            continue
        # Test rows are excluded independently; mixed test/non-test IDs are not
        # expected, but are kept out of business comparison and surfaced.
        active = [r for r in group if r["is_test"] != "True"]
        for r in group:
            if r["is_test"] == "True":
                dispositions[r["source_row_number"]] = ("excluded_test", "is_test=True", "")
        if not active:
            continue
        if len(active) == 1:
            r = active[0]
            if in_reporting_window(r["cohort_created_at_ist"]):
                dispositions[r["source_row_number"]] = ("included", "unique non-test row in approved reporting cohort", str(r["source_row_number"]))
                canonical.append(r)
            else:
                dispositions[r["source_row_number"]] = ("excluded_outside_reporting_window", "row/parent order outside approved IST reporting window", "")
            continue
        signatures = {tuple(r[f] for f in BUSINESS_FIELDS) for r in active}
        if len(signatures) == 1:
            keep = active[0]
            keepno = str(keep["source_row_number"])
            keep_in_window = in_reporting_window(keep["cohort_created_at_ist"])
            if keep_in_window:
                canonical.append(keep)
            raw_exact = len({tuple(r[k] for k in raw_rows[0].keys()) for r in active}) == 1
            for r in active:
                if r is keep:
                    if keep_in_window:
                        dispositions[r["source_row_number"]] = ("included", "canonical after approved normalization in reporting cohort", keepno)
                    else:
                        dispositions[r["source_row_number"]] = ("excluded_outside_reporting_window", "canonical row/parent outside approved IST reporting window", "")
                else:
                    dispositions[r["source_row_number"]] = ("duplicate_copy_removed", "same business event after timestamp/city/promo normalization", keepno if keep_in_window else "")
            duplicate_summary.append({"order_id": oid, "row_count": str(len(active)), "raw_duplicate_class": "exact" if raw_exact else "conflicting", "classification": "resolved_same_event", "canonical_source_row": keepno if keep_in_window else "", "source_rows": ";".join(str(r["source_row_number"]) for r in active)})
        else:
            row_numbers = ";".join(str(r["source_row_number"]) for r in active)
            conflicts = sorted({f for f in BUSINESS_FIELDS if len({r[f] for r in active}) > 1})
            for r in active:
                dispositions[r["source_row_number"]] = ("quarantined_conflict", "business fields differ after normalization: " + ",".join(conflicts), "")
                quarantined.append(r)
            raw_exact = len({tuple(r[k] for k in raw_rows[0].keys()) for r in active}) == 1
            duplicate_summary.append({"order_id": oid, "row_count": str(len(active)), "raw_duplicate_class": "exact" if raw_exact else "conflicting", "classification": "unresolved_business_conflict", "canonical_source_row": "", "source_rows": row_numbers})

    # Validate expected one-to-one parent linkage at refund event ID grain.
    delivered_ids = {r["order_id"] for r in enriched if r["status"] == "DELIVERED" and r["is_test"] != "True"}
    refund_rows = [r for r in enriched if r["status"] == "REFUNDED"]
    refund_linkage = []
    for r in refund_rows:
        parent = r["order_id"][:-2] if r["order_id"].endswith("-R") else ""
        refund_linkage.append({
            "source_row_number": r["source_row_number"], "refund_order_id": r["order_id"],
            "parent_order_id": parent, "parent_found_delivered": str(parent in delivered_ids),
            "refund_gmv": r["gmv"], "city_original": r["city"], "city_normalized": r["city_normalized"],
            "created_at_original": r["created_at"], "created_at_ist": r["created_at_ist"],
            "timestamp_provenance": r["timestamp_provenance"],
            "parent_created_at_ist": delivered_by_id[parent]["created_at_ist"] if parent in delivered_by_id else "",
        })
    refund_groups = defaultdict(list)
    for r in refund_rows:
        refund_groups[r["order_id"]].append(r)
    refund_duplicate_rows = []
    for oid, group in refund_groups.items():
        if len(group) < 2:
            continue
        sigs = {tuple(r[f] for f in BUSINESS_FIELDS) for r in group}
        classification = "exact_duplicate_refund_record" if len({tuple(r[k] for k in raw_rows[0].keys()) for r in group}) == 1 else "normalized_same_refund_event" if len(sigs) == 1 else "unresolved_refund_business_conflict"
        for r in group:
            refund_duplicate_rows.append({"refund_order_id": oid, "source_row_number": r["source_row_number"], "classification": classification, "normalized_business_signature_count": str(len(sigs)), "source_system": r["source_system"], "gmv": r["gmv"], "discount": r["discount"], "delivery_fee": r["delivery_fee"], "city_original": r["city"], "city_normalized": r["city_normalized"], "created_at_original": r["created_at"], "created_at_ist": r["created_at_ist"]})

    # Add a disposition for any row not already handled (e.g. a mixed test ID's
    # test row is already excluded above).
    for r in enriched:
        if r["source_row_number"] not in dispositions:
            dispositions[r["source_row_number"]] = ("quarantined_unclassified", "pipeline did not assign disposition", "")

    canonical.sort(key=lambda r: r["source_row_number"])
    clean_fields = list(raw_rows[0].keys()) + ["source_row_number", "city_original", "city_normalized", "created_at_ist", "timestamp_provenance", "promo_code_normalized", "has_promo", "cohort_order_id", "cohort_created_at_ist", "window_basis"]
    clean_rows = []
    for r in canonical:
        out = dict(r)
        out["city_original"] = r["city"]
        out["city"] = r["city_normalized"]
        clean_rows.append(out)
    disposition_rows = []
    for r in enriched:
        d, reason, canonical_row = dispositions[r["source_row_number"]]
        disposition_rows.append({"source_row_number": r["source_row_number"], "order_id": r["order_id"], "status": r["status"], "is_test": r["is_test"], "source_system": r["source_system"], "created_at_original": r["created_at"], "created_at_ist": r["created_at_ist"], "timestamp_provenance": r["timestamp_provenance"], "city_original": r["city"], "city_normalized": r["city_normalized"], "cohort_order_id": r["cohort_order_id"], "cohort_created_at_ist": r["cohort_created_at_ist"], "window_basis": r["window_basis"], "disposition": d, "reason": reason, "canonical_source_row": canonical_row})
    write_csv(OUT / "orders_clean.csv", clean_rows, clean_fields)
    write_csv(OUT / "row_disposition.csv", disposition_rows, list(disposition_rows[0]))
    write_csv(OUT / "refund_linkage.csv", refund_linkage, list(refund_linkage[0]))
    write_csv(OUT / "refund_duplicate_review.csv", refund_duplicate_rows, list(refund_duplicate_rows[0]) if refund_duplicate_rows else ["refund_order_id", "source_row_number", "classification"])
    write_csv(OUT / "duplicate_group_review.csv", duplicate_summary, ["order_id", "row_count", "raw_duplicate_class", "classification", "canonical_source_row", "source_rows"])
    write_csv(OUT / "quarantined_conflicts.csv", quarantined, list(quarantined[0]) if quarantined else ["source_row_number", "order_id", "reason"])

    # Build all enabled-store night starts, including dates with no eligible
    # delivered night orders. Zero-order nights retain their full fixed cost.
    store_path = ROOT / "data" / "raw" / "stores.csv"
    with store_path.open(newline="", encoding="utf-8-sig") as f:
        stores = [r for r in csv.DictReader(f) if r["night_enabled"] == "True"]
    night_dates = [(LAUNCH_START.date() + __import__("datetime").timedelta(days=i)) for i in range(56)]
    night_counts = Counter()
    for r in canonical:
        local_dt = datetime.fromisoformat(r["created_at_ist"])
        if r["status"] == "DELIVERED" and 0 <= local_dt.hour < 4 and WINDOW_START <= local_dt < WINDOW_END:
            night_counts[(r["store_id"], local_dt.date().isoformat())] += 1
    store_nights = []
    for store in stores:
        for night_date in night_dates:
            date_text = night_date.isoformat()
            n = night_counts[(store["store_id"], date_text)]
            fixed = 2300.0
            store_nights.append({
                "store_id": store["store_id"], "city": store["city"],
                "night_start_date_ist": date_text, "night_enabled": "True",
                "delivered_night_order_count": str(n), "fixed_store_night_cost_inr": f"{fixed:.2f}",
                "allocated_cost_per_delivered_night_order_inr": f"{fixed / n:.8f}" if n else "",
                "zero_order_night_cost_retained_inr": f"{fixed:.2f}" if not n else "0.00",
            })
    write_csv(OUT / "store_night_calendar.csv", store_nights, list(store_nights[0]))

    counts = Counter(r["disposition"] for r in disposition_rows)
    refund_dupe_classes = Counter(r["classification"] for r in refund_duplicate_rows if r["source_row_number"] == next(x["source_row_number"] for x in refund_duplicate_rows if x["refund_order_id"] == r["refund_order_id"]))
    summary = {
        "raw_order_rows": len(raw_rows), "clean_rows_written": len(clean_rows),
        "disposition_counts": dict(counts), "duplicate_order_id_groups": sum(len(g) > 1 for g in groups.values()),
        "duplicate_groups_excluded_as_test": excluded_test_duplicate_groups,
        "duplicate_groups_after_normalization": dict(Counter(x["classification"] for x in duplicate_summary)),
        "refund_rows": len(refund_rows), "refund_distinct_ids": len(refund_groups),
        "refund_parent_rows_matched": sum(r["parent_found_delivered"] == "True" for r in refund_linkage),
        "refund_duplicate_id_groups": sum(len(g) > 1 for g in refund_groups.values()),
        "refund_duplicate_group_classes": dict(refund_dupe_classes),
        "unresolved_conflict_groups": sum(x["classification"] == "unresolved_business_conflict" for x in duplicate_summary),
        "unresolved_refund_conflict_groups": sum(1 for group in refund_groups.values() if len(group) > 1 and len({tuple(r[f] for f in BUSINESS_FIELDS) for r in group}) > 1),
        "non_test_event_timestamps_outside_window": sum(r["is_test"] != "True" and not in_reporting_window(r["created_at_ist"]) for r in enriched),
        "non_test_cohort_timestamps_outside_window": sum(r["is_test"] != "True" and not in_reporting_window(r["cohort_created_at_ist"]) for r in enriched),
        "reporting_window_ist": "[2026-08-03 00:00 IST, 2026-11-23 00:00 IST)",
        "since_launch_ist": "[2026-09-28 00:00 IST, 2026-11-23 00:00 IST)",
        "store_night_calendar_rows": len(store_nights),
        "zero_order_store_nights": sum(int(r["delivered_night_order_count"]) == 0 for r in store_nights),
        "outputs": ["orders_clean.csv", "row_disposition.csv", "refund_linkage.csv", "refund_duplicate_review.csv", "duplicate_group_review.csv", "quarantined_conflicts.csv", "store_night_calendar.csv"],
    }
    (OUT / "pipeline_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if summary["unresolved_conflict_groups"] or summary["unresolved_refund_conflict_groups"]:
        raise SystemExit("Pipeline stopped: unresolved business/financial conflicts are quarantined; inspect quarantined_conflicts.csv and duplicate review outputs.")

if __name__ == "__main__":
    main()
