from __future__ import annotations

import unittest
from pathlib import Path
from datetime import date

import pandas as pd

from dashboard.components.night_network import CITY_SCENES, _scene_html, network_payload, normalize_scene_selection
from dashboard.utils.data import filter_orders, load_order_economics, load_reports


class NightNetworkValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        filters = {"city": "All cities", "date_range": (date(2026, 9, 28), date(2026, 11, 22)),
                   "weeks": list(range(1, 9)), "hour_range": (0, 23), "daypart": "Both",
                   "experiment_group": "Both groups"}
        cls.orders = filter_orders(load_order_economics(), filters)
        cls.reports = load_reports()
        cls.stores = pd.read_csv("data/raw/stores.csv")

    def test_each_city_includes_enabled_stores_and_hour_totals_reconcile(self):
        for city in CITY_SCENES:
            with self.subTest(city=city):
                result = network_payload(self.orders, city)
                enabled = set(self.stores.loc[(self.stores.city == city) & self.stores.night_enabled, "store_id"])
                self.assertEqual(set(x["id"] for x in result["stores"]), enabled)
                self.assertEqual(sum(x["orders"] for x in result["hours"]), result["stats"]["nightOrders"])
                self.assertEqual(len(result["hours"]), 4)

    def test_city_night_contribution_matches_validated_report(self):
        report = self.reports["city"].set_index("city")
        for city in CITY_SCENES:
            result = network_payload(self.orders, city)
            self.assertAlmostEqual(result["stats"]["contribution"], float(report.loc[city, "night_contribution_inr"]), places=2)

    def test_scene_discloses_schematic_geography_and_uses_pinned_threejs(self):
        html = _scene_html({"city": "Bengaluru", "cities": {}, "selectedStore": "SBEN00", "selectedLandmark": "Vidhana Soudha"})
        self.assertIn("NOT GEO-LOCATED", html)
        self.assertIn("SCHEMATIC STORE NETWORK", html)
        self.assertIn("three@0.128.0", html)
        self.assertIn("OrbitControls", html)
        self.assertIn("TorusGeometry", html)
        self.assertIn("selectedLandmark", html)
        self.assertIn("3D view unavailable", html)

    def test_scene_supports_tap_selection_without_treating_camera_drags_as_picks(self):
        html = _scene_html({"city": "Bengaluru", "cities": {}, "selectedStore": None, "selectedLandmark": None})
        self.assertIn("addEventListener('pointerdown',onPointerDown)", html)
        self.assertIn("addEventListener('pointermove',onPointerMove)", html)
        self.assertIn("addEventListener('pointerup',onPointerUp)", html)
        self.assertIn("if(!start.moved&&Math.hypot(e.clientX-start.x,e.clientY-start.y)<=7)", html)
        self.assertIn("intersectObjects([...storeMeshes,...landmarkMeshes],true)", html)
        self.assertIn("focusTarget(selectedLandmark)", html)
        self.assertIn("renderer.domElement.style.touchAction='none'", html)

    def test_scene_has_responsive_layout_and_camera_controls(self):
        html = _scene_html({"city": "Hyderabad", "cities": {}, "selectedStore": None, "selectedLandmark": None})
        self.assertIn("@media(max-width:900px)", html)
        self.assertIn("@media(max-width:520px)", html)
        self.assertIn("controls.enablePan=true", html)
        self.assertIn("controls.enableZoom=true", html)
        self.assertIn("controls.minDistance=13", html)
        self.assertIn("function resetCamera()", html)
        self.assertIn("function focusTarget(id)", html)

    def test_mumbai_landmark_names_resolve_to_their_scene_focus_targets(self):
        html = _scene_html({"city": "Mumbai", "cities": {}, "selectedStore": None,
                            "selectedLandmark": "Chhatrapati Shivaji Maharaj Terminus"})
        self.assertIn("Chhatrapati Shivaji Maharaj Terminus", CITY_SCENES["Mumbai"]["landmarks"])
        self.assertIn("focusTargets['Chhatrapati Shivaji Maharaj Terminus']", html)
        self.assertIn("LANDMARK_DESCRIPTION", html)

    def test_city_state_is_single_source_and_invalid_focus_clears_on_city_change(self):
        selected = normalize_scene_selection("Mumbai", "Gateway of India", "SMUM00", {"SMUM00"})
        self.assertEqual(selected, {"city": "Mumbai", "landmark": "Gateway of India", "store": "SMUM00"})
        changed = normalize_scene_selection("Hyderabad", selected["landmark"], selected["store"], {"SHYD00"})
        self.assertEqual(changed, {"city": "Hyderabad", "landmark": None, "store": None})
        html = _scene_html({"city": "Mumbai", "cities": {}, "selectedStore": None, "selectedLandmark": None})
        self.assertIn("function cityData(){return DATA.cities[active]}", html)
        self.assertIn("active=next;selectedStore=null;selectedLandmark=null;hour=0", html)
        self.assertNotIn("selectbox", Path("dashboard/pages/night_network.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
