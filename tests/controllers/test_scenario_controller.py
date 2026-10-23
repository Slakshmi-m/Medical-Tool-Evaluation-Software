"""Tests for app.controllers.scenario_controller."""

import unittest

from app import create_app


class TestListScenarios(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_returns_200(self):
        response = self.client.get("/scenarios")
        self.assertEqual(response.status_code, 200)

    def test_returns_all_six_scenarios(self):
        response = self.client.get("/scenarios")
        ids = {s["scenario_id"] for s in response.get_json()}
        self.assertEqual(
            ids,
            {
                "hemorrhage_l3",
                "pe_l2",
                "hypoglycemia_l1",
                "healthy_l1",
                "myocardial_infarction_l2",
                "stroke_l2",
            },
        )

    def test_each_entry_has_expected_shape(self):
        response = self.client.get("/scenarios")
        for entry in response.get_json():
            self.assertIn("scenario_id", entry)
            self.assertIn("display_name", entry)
            self.assertIn("severity_level", entry)


class TestGetScenarioConfig(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_known_scenario_returns_full_config(self):
        response = self.client.get("/scenarios/hemorrhage_l3")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["scenario_id"], "hemorrhage_l3")
        self.assertIn("abcde_map", data)

    def test_unknown_scenario_returns_404(self):
        response = self.client.get("/scenarios/not_a_real_scenario")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.get_json())

    def test_every_scenario_config_serializes_without_error(self):
        for scenario_id in (
            "hemorrhage_l3",
            "pe_l2",
            "hypoglycemia_l1",
            "healthy_l1",
            "myocardial_infarction_l2",
            "stroke_l2",
        ):
            with self.subTest(scenario_id=scenario_id):
                response = self.client.get(f"/scenarios/{scenario_id}")
                self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
