from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard.utils.data import (filter_orders, filtered_city_table, headline_metrics, load_order_economics,
                                  load_reports, load_store_calendar, load_quality_detail, customer_behavior)


def default_filters():
    return {"city":"All cities", "date_range":(date(2026,9,28),date(2026,11,22)), "weeks":list(range(1,9)),
            "hour_range":(0,23), "daypart":"Both", "experiment_group":"Both groups"}


class DashboardDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = load_reports()
        cls.orders = load_order_economics()
        cls.calendar = load_store_calendar()
        cls.filters = default_filters()
        cls.filtered = filter_orders(cls.orders, cls.filters)

    def test_headline_kpis_reconcile_to_validated_answer_table(self):
        kpis = headline_metrics(self.reports)
        answers = self.reports["answer"].set_index("question_number")
        self.assertEqual(kpis["total_delivered_orders"], int(str(answers.loc["1","answer"]).replace(",","")))
        self.assertAlmostEqual(kpis["net_gmv_since_launch"], self.reports["city"]["net_gmv_since_launch_inr"].sum(), places=2)
        self.assertAlmostEqual(kpis["night_contribution_per_order"], -24.36, places=2)
        self.assertAlmostEqual(kpis["day_contribution_per_order"], 94.88, places=2)

    def test_duckdb_order_view_matches_validated_population_and_city_economics(self):
        self.assertEqual(len(self.filtered), 173726)
        self.assertAlmostEqual(self.filtered["net_gmv"].sum(), self.reports["city"]["net_gmv_since_launch_inr"].sum(), places=2)
        cities = filtered_city_table(self.filtered, self.calendar)
        expected = self.reports["city"].set_index("city")
        actual = cities.set_index("city")
        for city in expected.index:
            self.assertAlmostEqual(actual.loc[city,"net_gmv_inr"], expected.loc[city,"net_gmv_since_launch_inr"], places=2)
            self.assertAlmostEqual(actual.loc[city,"night_contribution_inr"], expected.loc[city,"night_contribution_inr"], places=2)

    def test_global_filters_change_the_scoped_order_population(self):
        night = dict(self.filters, daypart="Night")
        hourly = dict(self.filters, hour_range=(0,3))
        city = dict(self.filters, city="Mumbai")
        treatment = dict(self.filters, experiment_group="free_delivery")
        week1 = dict(self.filters, weeks=[1])
        narrow_dates = dict(self.filters, date_range=(date(2026,9,28),date(2026,10,4)))
        self.assertEqual(len(filter_orders(self.orders, night)), 29343)
        self.assertEqual(len(filter_orders(self.orders, hourly)), 29343)
        self.assertEqual(len(filter_orders(self.orders, city)), int(self.orders.loc[self.orders["city"] == "Mumbai"].shape[0]))
        self.assertLess(len(filter_orders(self.orders, treatment)), len(self.filtered))
        self.assertLess(len(filter_orders(self.orders, week1)), len(self.filtered))
        self.assertEqual(len(filter_orders(self.orders, narrow_dates)), len(filter_orders(self.orders, week1)))

    def test_quality_summary_matches_row_disposition_and_cloud_config_is_at_repo_root(self):
        import duckdb
        quality = load_quality_detail()
        connection = duckdb.connect(database=":memory:")
        try:
            expected = connection.execute(
                """
                SELECT
                    COUNT(*) FILTER (WHERE ends_with(COALESCE(created_at_original, ''), 'Z')),
                    COUNT(*) FILTER (WHERE timestamp_provenance = 'ASSUMED_IST_APP_NAIVE'),
                    COUNT(*) FILTER (WHERE trim(COALESCE(city_original, '')) <> trim(COALESCE(city_normalized, ''))),
                    COUNT(*)
                FROM read_csv(?, header=true, all_varchar=true)
                """,
                [str(ROOT / "data/processed/row_disposition.csv")],
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(tuple(quality.values()), tuple(map(int, expected)))
        self.assertTrue((ROOT / ".streamlit/config.toml").is_file())
        self.assertFalse((ROOT / "dashboard/.streamlit/config.toml").exists())

    def test_experiment_values_and_all_assigned_customer_rows_are_preserved(self):
        exp = self.reports["experiment"].set_index("metric")
        self.assertEqual(int(exp.loc["night_orders_per_assigned_user","treatment_assigned_users"]), 21098)
        self.assertEqual(int(exp.loc["night_orders_per_assigned_user","control_assigned_users"]), 20902)
        self.assertAlmostEqual(float(exp.loc["night_orders_per_assigned_user","relative_lift_pct"]), 14.855, places=2)
        self.assertEqual(len(self.reports["weekly"]), 8)
        result = customer_behavior(self.filters)
        self.assertEqual(len(result["users"]), 42000)
        self.assertGreater(int((result["users"]["total_orders"] == 0).sum()), 0)
        self.assertAlmostEqual(float(result["weekly"].iloc[0]["retention_from_first_selected_week_pct"]), 100.0, places=6)
        self.assertLess(float(result["weekly"].iloc[-1]["retention_from_first_selected_week_pct"]), 100.0)


class DashboardPageSmokeTests(unittest.TestCase):
    def test_every_page_renders_without_exceptions(self):
        app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=120).run()
        self.assertEqual(len(app.exception), 0, [e.message for e in app.exception])
        for page in ["Executive Overview", "Night Network", "Unit Economics", "City Intelligence", "Experiment Lab", "Customer Behaviour", "Data Quality"]:
            app.sidebar.radio(key="page_navigation").set_value(page)
            app.run(timeout=120)
            self.assertEqual(len(app.exception), 0, f"{page}: {[e.message for e in app.exception]}")

    def test_all_global_filter_widgets_accept_scoped_values(self):
        app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=120).run()
        app.sidebar.selectbox(key="filter_city").set_value("Mumbai")
        app.sidebar.date_input(key="filter_date_range").set_value((date(2026,9,28),date(2026,10,4)))
        app.sidebar.multiselect(key="filter_weeks").set_value([1])
        app.sidebar.selectbox(key="filter_hour_band").set_value("Night · 00–03")
        app.sidebar.selectbox(key="filter_experiment_group").set_value("free_delivery")
        app.sidebar.selectbox(key="filter_daypart").set_value("Night")
        app.run(timeout=120)
        self.assertEqual(len(app.exception), 0, [e.message for e in app.exception])


if __name__ == "__main__":
    unittest.main()
