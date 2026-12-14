"""Tests for app.models.scenario_config -- the domain data (ABCDE maps,
vital thresholds, severity windows) rather than logic, so these tests
mostly guard against accidental regressions when the configs are edited
(e.g. someone reverting address_patient back to "B" by mistake)."""

import unittest

from app.models.scenario_config import (
    ABCDE_RANK,
    ORDERED_TREATMENTS,
    PATIENT_TALK_EXEMPTION_WINDOW_S,
    SCENARIOS,
    VITAL_RESPONSE_WINDOW_BY_SEVERITY,
    VITAL_THRESHOLDS,
    get_scenario,
)


class TestScenarioRegistry(unittest.TestCase):
    def test_all_six_scenarios_registered(self):
        self.assertEqual(
            set(SCENARIOS.keys()),
            {
                "hemorrhage_l3",
                "pe_l2",
                "hypoglycemia_l1",
                "healthy_l1",
                "myocardial_infarction_l2",
                "stroke_l2",
            },
        )

    def test_get_scenario_returns_matching_config(self):
        cfg = get_scenario("hemorrhage_l3")
        self.assertEqual(cfg["scenario_id"], "hemorrhage_l3")
        self.assertEqual(cfg["severity_level"], 3)
        self.assertEqual(cfg["display_name"], "Blutung (Stufe 3)")

    def test_get_scenario_raises_keyerror_for_unknown_id(self):
        with self.assertRaises(KeyError):
            get_scenario("not_a_real_scenario")

    def test_every_scenario_has_required_top_level_keys(self):
        required = {"scenario_id", "display_name", "severity_level", "abcde_map"}
        for scenario_id, cfg in SCENARIOS.items():
            with self.subTest(scenario=scenario_id):
                self.assertTrue(required.issubset(cfg.keys()))


class TestAbcdeRank(unittest.TestCase):
    def test_letters_rank_in_correct_order(self):
        self.assertLess(ABCDE_RANK["A"], ABCDE_RANK["B"])
        self.assertLess(ABCDE_RANK["B"], ABCDE_RANK["C"])
        self.assertLess(ABCDE_RANK["C"], ABCDE_RANK["D"])
        self.assertLess(ABCDE_RANK["D"], ABCDE_RANK["E"])


class TestQ1AirwayMapping(unittest.TestCase):
    """Regression guard for Q1: address_patient/check_breathing must be
    'A' (Airway), not 'B' (Breathing), in every scenario that defines
    them."""

    def test_address_patient_and_check_breathing_are_airway_everywhere(self):
        for scenario_id, cfg in SCENARIOS.items():
            abcde_map = cfg["abcde_map"]
            with self.subTest(scenario=scenario_id):
                if "address_patient" in abcde_map:
                    self.assertEqual(abcde_map["address_patient"], "A")
                if "check_breathing" in abcde_map:
                    self.assertEqual(abcde_map["check_breathing"], "A")

    def test_patient_talk_exemption_window_is_positive(self):
        self.assertGreater(PATIENT_TALK_EXEMPTION_WINDOW_S, 0)


class TestVitalThresholds(unittest.TestCase):
    def test_every_threshold_entry_has_at_least_one_bound(self):
        bound_keys = {"abnormal_low", "critical_low", "abnormal_high", "critical_high"}
        for vital, thresholds in VITAL_THRESHOLDS.items():
            with self.subTest(vital=vital):
                self.assertTrue(bound_keys.intersection(thresholds.keys()))

    def test_critical_low_is_stricter_than_abnormal_low_where_both_exist(self):
        for vital, thresholds in VITAL_THRESHOLDS.items():
            if "abnormal_low" in thresholds and "critical_low" in thresholds:
                with self.subTest(vital=vital):
                    self.assertLess(thresholds["critical_low"], thresholds["abnormal_low"])

    def test_response_window_defined_for_every_severity_level(self):
        for severity in (1, 2, 3):
            self.assertIn(severity, VITAL_RESPONSE_WINDOW_BY_SEVERITY)

    def test_all_seven_vital_log_columns_have_thresholds(self):
        self.assertEqual(
            set(VITAL_THRESHOLDS.keys()), {"GCS", "HR", "RR", "OXY", "MEAN", "SYS", "DIA"}
        )


class TestVitalActionMapCoverage(unittest.TestCase):
    def test_every_scenario_maps_every_thresholded_vital(self):
        for scenario_id, cfg in SCENARIOS.items():
            with self.subTest(scenario=scenario_id):
                self.assertEqual(set(cfg["vital_action_map"].keys()), set(VITAL_THRESHOLDS.keys()))

    def test_every_mapped_action_list_is_non_empty(self):
        # MI and Stroke intentionally use [] to mark clinically unresolved
        # responses — only the original four scenarios are fully specified.
        fully_specified = {"hemorrhage_l3", "pe_l2", "hypoglycemia_l1", "healthy_l1"}
        for scenario_id in fully_specified:
            cfg = SCENARIOS[scenario_id]
            for vital, actions in cfg["vital_action_map"].items():
                with self.subTest(scenario=scenario_id, vital=vital):
                    self.assertTrue(len(actions) > 0)

    def test_new_scenarios_allow_empty_vital_action_lists(self):
        """[] entries mark vitals whose clinical response is pending decision."""
        mi_cfg = get_scenario("myocardial_infarction_l2")
        self.assertIn([], list(mi_cfg["vital_action_map"].values()))

        stroke_cfg = get_scenario("stroke_l2")
        self.assertTrue(all(v == [] for v in stroke_cfg["vital_action_map"].values()))

    def test_every_expected_treatment_has_an_abcde_step(self):
        """A vital response or an ordered treatment without a letter lands under
        "Weitere" on the summary board and escapes the ABCDE order check (the PE
        scenario once lacked "infusion")."""
        for scenario_id, cfg in SCENARIOS.items():
            used = {a for acts in cfg["vital_action_map"].values() for a in acts}
            used |= ORDERED_TREATMENTS
            for action in sorted(used):
                with self.subTest(scenario=scenario_id, action=action):
                    self.assertTrue(cfg["abcde_map"].get(action))


class TestNewScenariosSanity(unittest.TestCase):
    def test_myocardial_infarction_registered(self):
        cfg = get_scenario("myocardial_infarction_l2")
        self.assertEqual(cfg["severity_level"], 2)
        self.assertEqual(cfg["display_name"], "Myokardinfarkt (Stufe 2)")

    def test_stroke_registered(self):
        cfg = get_scenario("stroke_l2")
        self.assertEqual(cfg["severity_level"], 2)
        self.assertEqual(cfg["display_name"], "Mediainfarkt (Stufe 2)")

    def test_new_scenarios_vital_action_map_covers_all_thresholds(self):
        for scenario_id in ("myocardial_infarction_l2", "stroke_l2"):
            cfg = get_scenario(scenario_id)
            with self.subTest(scenario=scenario_id):
                self.assertEqual(
                    set(cfg["vital_action_map"].keys()), set(VITAL_THRESHOLDS.keys())
                )

    def test_myocardial_infarction_bp_actions_defined(self):
        cfg = get_scenario("myocardial_infarction_l2")
        for vital in ("SYS", "MEAN", "DIA"):
            with self.subTest(vital=vital):
                self.assertEqual(cfg["vital_action_map"][vital], ["infusion", "norepinephrine"])


class TestHypoglycemiaLowBgRouteCheck(unittest.TestCase):
    """Regression guard for Q2: the wrong/correct route sets must not
    overlap, and must reference action codes that log_parser.ACTION_ALIASES
    can actually produce (checked against real values, not re-derived, to
    avoid the exact bug found during raw-log testing)."""

    def setUp(self):
        self.spec = get_scenario("hypoglycemia_l1")["low_bg_route_check"]

    def test_wrong_and_correct_routes_do_not_overlap(self):
        wrong = set(self.spec["wrong_route_actions"])
        correct = set(self.spec["correct_route_actions"])
        self.assertEqual(set(), wrong & correct)

    def test_expected_route_action_codes(self):
        self.assertEqual(set(self.spec["wrong_route_actions"]), {"dextrose_tablets", "juice"})
        self.assertEqual(set(self.spec["correct_route_actions"]), {"infusion"})


if __name__ == "__main__":
    unittest.main()
