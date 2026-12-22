from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "src/experimentation"
ANALYTICS = ROOT / "src/analytics"
sys.path.insert(0, str(EXP))
sys.path.insert(0, str(ANALYTICS))

from bootstrap import bootstrap_comparisons
from business_metrics import read_csv
from metrics import make_user_panel, summarize_group
from randomization import CONTROL, TREATMENT, validate_assignment
from unit_economics import calculate_unit_economics


class ExperimentPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = make_user_panel(ROOT)
        cls.assignment = validate_assignment(ROOT, cls.panel)

    def test_every_assigned_user_is_retained_once_including_zero_order_users(self):
        assignment = read_csv(ROOT / "data/raw/experiment_assignment.csv")
        ids = [r["customer_id"] for r in assignment]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(self.panel), len(ids))
        self.assertEqual({r["customer_id"] for r in self.panel}, set(ids))
        self.assertGreater(sum(r["total_orders"] == 0 for r in self.panel), 0)
        self.assertEqual(self.assignment["treatment_users"] + self.assignment["control_users"], len(ids))

    def test_group_outcomes_reconcile_to_validated_order_and_financial_totals(self):
        groups = {g: [r for r in self.panel if r["experiment_group"] == g] for g in (TREATMENT, CONTROL)}
        summary = {g: summarize_group(rows) for g, rows in groups.items()}
        delivered = [r for r in read_csv(ROOT / "data/processed/orders_clean.csv")
                     if r["status"] == "DELIVERED" and r["is_test"] == "False"
                     and "2026-09-28" <= r["cohort_created_at_ist"][:10] < "2026-11-23"]
        self.assertEqual(sum(summary[g]["total_orders"] for g in summary), len(delivered))
        self.assertEqual(sum(summary[g]["night_orders"] + summary[g]["day_orders"] for g in summary), len(delivered))
        financial = calculate_unit_economics(ROOT)["q6"]
        group_cm = sum((summary[g]["contribution_total"] for g in summary), start=0)
        validated_cm = financial["night"]["contribution"] + financial["day"]["contribution"]
        self.assertAlmostEqual(float(group_cm), float(validated_cm), places=7)
        self.assertEqual(sum(summary[g]["assigned_users"] for g in summary), 42000)

    def test_user_bootstrap_is_reproducible_and_includes_requested_metrics(self):
        groups = {g: [r for r in self.panel if r["experiment_group"] == g] for g in (TREATMENT, CONTROL)}
        summaries = {g: summarize_group(rows) for g, rows in groups.items()}
        first = bootstrap_comparisons(groups[TREATMENT], groups[CONTROL], summaries[TREATMENT], summaries[CONTROL],
                                      replicates=8, seed=709)
        second = bootstrap_comparisons(groups[TREATMENT], groups[CONTROL], summaries[TREATMENT], summaries[CONTROL],
                                       replicates=8, seed=709)
        self.assertEqual(first.keys(), second.keys())
        self.assertEqual(first["night_orders_per_assigned_user"], second["night_orders_per_assigned_user"])
        self.assertIn("contribution_per_assigned_user", first)
        self.assertIn("refund_rate", first)

    def test_randomization_check_covers_both_groups(self):
        self.assertEqual(self.assignment["unique_assigned_users"], len(self.panel))
        self.assertEqual(self.assignment["duplicate_assignment_ids"], 0)
        self.assertEqual(self.assignment["unmatched_assignment_customers"], 0)
        self.assertTrue(self.assignment["treatment_users"] > 0)
        self.assertTrue(self.assignment["control_users"] > 0)


if __name__ == "__main__":
    unittest.main()
