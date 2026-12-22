"""Independent validation of materialized Zippto Night Owl pipeline artifacts."""
import csv
import json
import unittest
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
IST = ZoneInfo("Asia/Kolkata")
START = datetime(2026, 8, 3, tzinfo=IST)
END = datetime(2026, 11, 23, tzinfo=IST)
LAUNCH = datetime(2026, 9, 28, tzinfo=IST)
CITY = {
    "bombay": "Mumbai", "mumbai": "Mumbai", "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru", "blr": "Bengaluru", "gurgaon": "Gurugram",
    "gurugram": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def independent_ist(raw, source_system):
    # Independently apply the approved source contracts, not cleaner helpers.
    if source_system == "legacy_pos":
        return datetime.fromisoformat(raw[:-1] + "+00:00").astimezone(IST).isoformat(timespec="seconds")
    return datetime.fromisoformat(raw).replace(tzinfo=IST).isoformat(timespec="seconds")


def independent_city(raw):
    trimmed = raw.strip()
    return CITY.get(trimmed.casefold(), trimmed)


class PipelineArtifactAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = read_csv(ROOT / "data/raw/orders.csv")
        cls.clean = read_csv(ROOT / "data/processed/orders_clean.csv")
        cls.disposition = read_csv(ROOT / "data/processed/row_disposition.csv")
        cls.refund_linkage = read_csv(ROOT / "data/processed/refund_linkage.csv")
        cls.refund_dupes = read_csv(ROOT / "data/processed/refund_duplicate_review.csv")
        cls.quarantine = read_csv(ROOT / "data/processed/quarantined_conflicts.csv")
        cls.calendar = read_csv(ROOT / "data/processed/store_night_calendar.csv")
        cls.summary = json.loads((ROOT / "data/processed/pipeline_summary.json").read_text())

    def test_disposition_reconciles_all_raw_rows(self):
        self.assertEqual(len(self.raw), 340249)
        self.assertEqual(len(self.disposition), len(self.raw))
        self.assertEqual(len({r["source_row_number"] for r in self.disposition}), len(self.raw))
        counts = Counter(r["disposition"] for r in self.disposition)
        self.assertEqual(counts, Counter({"included": 335647, "excluded_test": 917, "duplicate_copy_removed": 3685}))
        self.assertEqual(sum(counts.values()), 340249)
        self.assertEqual(len(self.clean), counts["included"])

    def test_removed_duplicate_copies_have_valid_canonical_rows(self):
        by_source = {int(r["source_row_number"]): r for r in self.disposition}
        clean_by_source = {int(r["source_row_number"]): r for r in self.clean}
        removed = [r for r in self.disposition if r["disposition"] == "duplicate_copy_removed"]
        self.assertEqual(len(removed), 3685)
        for r in removed:
            canonical_no = int(r["canonical_source_row"])
            self.assertIn(canonical_no, by_source)
            self.assertIn(canonical_no, clean_by_source)
            self.assertEqual(by_source[canonical_no]["disposition"], "included")
            self.assertEqual(by_source[canonical_no]["order_id"], r["order_id"])
            self.assertEqual(clean_by_source[canonical_no]["order_id"], r["order_id"])
            self.assertEqual(clean_by_source[canonical_no]["created_at_ist"], r["created_at_ist"])
            self.assertEqual(clean_by_source[canonical_no]["city"], r["city_normalized"])

    def test_source_timezone_conversion_and_provenance(self):
        source_counts = Counter(r["source_system"] for r in self.raw)
        self.assertEqual(source_counts, Counter({"app": 238025, "legacy_pos": 102224}))
        disposition_by_row = {int(r["source_row_number"]): r for r in self.disposition}
        source_timestamp_shapes = Counter()
        for line, raw in enumerate(self.raw, start=2):
            if raw["source_system"] == "legacy_pos":
                self.assertTrue(raw["created_at"].endswith("Z"), (line, raw["created_at"]))
                expected_provenance = "UTC_Z"
            else:
                self.assertFalse(raw["created_at"].endswith("Z"), (line, raw["created_at"]))
                expected_provenance = "ASSUMED_IST_APP_NAIVE"
            source_timestamp_shapes[(raw["source_system"], expected_provenance)] += 1
            observed = disposition_by_row[line]
            self.assertEqual(observed["timestamp_provenance"], expected_provenance)
            self.assertEqual(observed["created_at_ist"], independent_ist(raw["created_at"], raw["source_system"]))
        self.assertEqual(source_timestamp_shapes[("app", "ASSUMED_IST_APP_NAIVE")], 238025)
        self.assertEqual(source_timestamp_shapes[("legacy_pos", "UTC_Z")], 102224)
        # Independent cross-source evidence for app=IST.
        grouped = defaultdict(list)
        for r in self.raw:
            grouped[r["order_id"]].append(r)
        cross_source_pairs = []
        for group in grouped.values():
            if len(group) == 2 and {r["source_system"] for r in group} == {"app", "legacy_pos"}:
                cross_source_pairs.append(group)
        self.assertEqual(len(cross_source_pairs), 1547)
        for group in cross_source_pairs:
            self.assertEqual(independent_ist(group[0]["created_at"], group[0]["source_system"]), independent_ist(group[1]["created_at"], group[1]["source_system"]))

    def test_night_and_reporting_boundaries(self):
        def is_night(iso):
            return 0 <= datetime.fromisoformat(iso).hour < 4
        values = [
            ("2026-11-22T23:59:00+05:30", False),
            ("2026-11-23T00:00:00+05:30", True),
            ("2026-11-23T03:59:00+05:30", True),
            ("2026-11-23T04:00:00+05:30", False),
        ]
        for stamp, expected in values:
            self.assertEqual(is_night(stamp), expected, stamp)
        # Half-open reporting window start/end behavior.
        self.assertTrue(START <= datetime(2026, 8, 3, tzinfo=IST) < END)
        self.assertFalse(START <= datetime(2026, 11, 23, tzinfo=IST) < END)
        self.assertTrue(LAUNCH <= datetime(2026, 11, 22, 23, 59, tzinfo=IST) < END)
        self.assertFalse(LAUNCH <= datetime(2026, 11, 23, 0, 0, tzinfo=IST) < END)

    def test_test_and_out_of_window_rows(self):
        by_row = {int(r["source_row_number"]): r for r in self.disposition}
        test_rows = [(i, r) for i, r in enumerate(self.raw, 2) if r["is_test"] == "True"]
        self.assertEqual(len(test_rows), 917)
        self.assertTrue(all(by_row[i]["disposition"] == "excluded_test" for i, _ in test_rows))
        outside_event_non_test = []
        for i, r in enumerate(self.raw, 2):
            local = datetime.fromisoformat(independent_ist(r["created_at"], r["source_system"]))
            if r["is_test"] != "True" and not (START <= local < END):
                outside_event_non_test.append(i)
        self.assertEqual(len(outside_event_non_test), 36)
        self.assertTrue(all(self.raw[i - 2]["status"] == "REFUNDED" for i in outside_event_non_test))
        # The cohort boundary uses the linked parent's order timestamp, not
        # the later refund event timestamp. All 36 parents are in-window.
        self.assertTrue(all(by_row[i]["disposition"] == "included" for i in outside_event_non_test))
        self.assertTrue(all(by_row[i]["window_basis"] == "parent_order_created_at_ist" for i in outside_event_non_test))
        self.assertEqual(sum(r["disposition"] == "excluded_outside_reporting_window" for r in self.disposition), 0)

    def test_refund_parent_and_duplicate_monetary_reconciliation(self):
        raw_refunds = [r for r in self.raw if r["status"] == "REFUNDED"]
        self.assertEqual(len(raw_refunds), 10128)
        self.assertEqual(len(self.refund_linkage), len(raw_refunds))
        delivered_ids = {r["order_id"] for r in self.raw if r["status"] == "DELIVERED"}
        for link in self.refund_linkage:
            self.assertTrue(link["refund_order_id"].endswith("-R"))
            parent = link["refund_order_id"][:-2]
            self.assertEqual(link["parent_order_id"], parent)
            self.assertIn(parent, delivered_ids)
            self.assertEqual(link["parent_found_delivered"], "True")
        grouped = defaultdict(list)
        for r in raw_refunds:
            grouped[r["order_id"]].append(r)
        repeated = {k: v for k, v in grouped.items() if len(v) > 1}
        classes = Counter(r["classification"] for r in self.refund_dupes if r["source_row_number"] == min(x["source_row_number"] for x in self.refund_dupes if x["refund_order_id"] == r["refund_order_id"]))
        self.assertEqual(len(grouped), 10005)
        self.assertEqual(len(repeated), 123)
        self.assertEqual(classes, Counter({"exact_duplicate_refund_record": 42, "normalized_same_refund_event": 81}))
        # Every repeat group has two copies and a single GMV/discount/fee signature.
        for oid, group in repeated.items():
            self.assertEqual(len(group), 2, oid)
            self.assertEqual(len({(r["gmv"], r["discount"], r["delivery_fee"], r["status"]) for r in group}), 1, oid)
        raw_sum = sum(Decimal(r["gmv"]) for r in raw_refunds)
        unique_sum = sum(Decimal(group[0]["gmv"]) for group in grouped.values())
        duplicate_copy_sum = sum(Decimal(group[1]["gmv"]) for group in repeated.values())
        self.assertEqual(raw_sum, Decimal("-3414789.14"))
        self.assertEqual(raw_sum, unique_sum + duplicate_copy_sum)
        clean_refund_by_id = {r["order_id"]: r for r in self.clean if r["status"] == "REFUNDED"}
        raw_by_id = {r["order_id"]: r for r in self.raw if r["status"] == "DELIVERED"}
        in_window_unique = {oid: group[0] for oid, group in grouped.items() if START <= datetime.fromisoformat(independent_ist(raw_by_id[oid[:-2]]["created_at"], raw_by_id[oid[:-2]]["source_system"])) < END}
        self.assertEqual(set(clean_refund_by_id), set(in_window_unique))
        self.assertEqual(sum(Decimal(r["gmv"]) for r in clean_refund_by_id.values()), sum(Decimal(r["gmv"]) for r in in_window_unique.values()))

    def test_store_night_cartesian_cost_and_order_reconciliation(self):
        stores = read_csv(ROOT / "data/raw/stores.csv")
        enabled = {r["store_id"]: r["city"] for r in stores if r["night_enabled"] == "True"}
        dates = [(LAUNCH.date() + timedelta(days=i)).isoformat() for i in range(56)]
        self.assertEqual(len(enabled), 16)
        self.assertEqual(len(dates), 56)
        expected_keys = {(store, day) for store in enabled for day in dates}
        observed_keys = {(r["store_id"], r["night_start_date_ist"]) for r in self.calendar}
        self.assertEqual(len(self.calendar), 896)
        self.assertEqual(observed_keys, expected_keys)
        self.assertEqual(len(observed_keys), 896)
        counts = Counter()
        for r in self.clean:
            if r["status"] != "DELIVERED":
                continue
            dt = datetime.fromisoformat(r["created_at_ist"])
            if LAUNCH <= dt < END and dt.hour < 4:
                counts[(r["store_id"], dt.date().isoformat())] += 1
        for row in self.calendar:
            n = counts[(row["store_id"], row["night_start_date_ist"])]
            self.assertEqual(int(row["delivered_night_order_count"]), n)
            self.assertEqual(row["fixed_store_night_cost_inr"], "2300.00")
            if n:
                self.assertAlmostEqual(float(row["allocated_cost_per_delivered_night_order_inr"]), 2300 / n, places=7)
                self.assertEqual(row["zero_order_night_cost_retained_inr"], "0.00")
            else:
                self.assertEqual(row["allocated_cost_per_delivered_night_order_inr"], "")
                self.assertEqual(row["zero_order_night_cost_retained_inr"], "2300.00")
        self.assertEqual(sum(int(r["delivered_night_order_count"]) for r in self.calendar), sum(counts.values()))
        self.assertEqual(sum(Decimal(r["fixed_store_night_cost_inr"]) for r in self.calendar), Decimal("2060800.00"))
        self.assertEqual(sum(int(r["delivered_night_order_count"]) == 0 for r in self.calendar), 0)

    def test_city_mapping_and_no_business_conflicts(self):
        by_row = {int(r["source_row_number"]): r for r in self.disposition}
        for line, raw in enumerate(self.raw, 2):
            self.assertEqual(by_row[line]["city_normalized"], independent_city(raw["city"]))
        clean_sources = {int(r["source_row_number"]): r for r in self.clean}
        for source_no, row in clean_sources.items():
            raw = self.raw[source_no - 2]
            self.assertEqual(row["city_original"], raw["city"])
            self.assertEqual(row["city"], independent_city(raw["city"]))
        groups = defaultdict(list)
        for i, r in enumerate(self.raw, 2):
            if r["is_test"] != "True":
                groups[r["order_id"]].append((i, r))
        conflict_fields = []
        for oid, group in groups.items():
            if len(group) < 2:
                continue
            signatures = set()
            for _, r in group:
                signatures.add((r["order_id"], r["customer_id"], r["store_id"], r["rider_id"], independent_city(r["city"]), independent_ist(r["created_at"], r["source_system"]), r["status"], r["gmv"], r["discount"], r["delivery_fee"], r["promo_code"].strip(), r["promised_minutes"], r["delivered_minutes"], r["is_test"]))
            if len(signatures) > 1:
                conflict_fields.append(oid)
        self.assertEqual(conflict_fields, [])
        self.assertEqual(len(self.quarantine), 0)
        clean_ids = [r["order_id"] for r in self.clean]
        self.assertEqual(len(clean_ids), len(set(clean_ids)))

    def test_summary_matches_materialized_artifacts(self):
        self.assertEqual(self.summary["raw_order_rows"], len(self.raw))
        self.assertEqual(self.summary["clean_rows_written"], len(self.clean))
        self.assertEqual(self.summary["non_test_event_timestamps_outside_window"], 36)
        self.assertEqual(self.summary["non_test_cohort_timestamps_outside_window"], 0)
        self.assertEqual(self.summary["refund_parent_rows_matched"], 10128)
        self.assertEqual(self.summary["refund_duplicate_id_groups"], 123)
        self.assertEqual(self.summary["unresolved_conflict_groups"], 0)
        self.assertEqual(self.summary["unresolved_refund_conflict_groups"], 0)
        self.assertEqual(self.summary["store_night_calendar_rows"], 896)
        self.assertEqual(self.summary["zero_order_store_nights"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
