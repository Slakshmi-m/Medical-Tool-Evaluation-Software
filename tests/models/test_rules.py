"""Tests for app.models.rules -- Rules 1, 2, 4, 5, the low-BG-route check,
find_unmapped_actions, and the evaluate() orchestrator."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from app.models.rules import (
    evaluate,
    find_unmapped_actions,
    known_actions_for_config,
    rule1_expected_first_actions,
    rule2_abcde_ordering,
    rule3_contraindication,
    rule4_vital_response,
    rule_low_bg_route,
    rule_oxygen_flow_adequacy,
    special_rules,
)
from app.models.scenario_config import get_scenario
from tests.helpers import ev


class TestRule1ExpectedFirstActions(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def test_omission_when_none_of_group_logged(self):
        # "any of" logic: one OMISSION for the first action in the group when none were done
        events = [ev(10, "pulse_check")]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=[])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "OMISSION")
        self.assertEqual(findings[0]["action"], "address_patient")

    def test_no_finding_when_among_first_two_events(self):
        events = [ev(0, "address_patient"), ev(1, "check_breathing"), ev(5, "pulse_check")]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=[])
        self.assertEqual(findings, [])

    def test_misordered_when_earliest_match_too_late(self):
        # "any of" logic: flags the earliest matching action in the group
        events = [
            ev(0, "pulse_check"),
            ev(5, "gcs_check"),
            ev(10, "check_breathing"),
            ev(15, "address_patient"),
        ]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=[])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_MISORDERED")
        self.assertEqual(findings[0]["action"], "check_breathing")

    def test_missing_check_is_only_a_note_when_patient_talking(self):
        # R1a: speech proves a patent airway, so a missing check is a note, not falsch
        events = [ev(35, "pulse_check")]
        talk_log = [{"time_s": 38, "text": "Ich habe Schmerzen."}]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=talk_log)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_MISORDERED")
        self.assertEqual(findings[0]["msg"], "first_action_missing_talking")
        self.assertIsNone(findings[0]["time_s"])

    def test_late_check_is_still_flagged_when_patient_talking(self):
        # Dr. Adams, healthy log: breathing is possible, but the check still belongs at the start
        events = [ev(40, "neuro_exam"), ev(79, "check_breathing")]
        talk_log = [{"time_s": 31, "text": "Ach, Hallo."}]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=talk_log)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_MISORDERED")
        self.assertEqual(findings[0]["msg"], "first_action_late")
        self.assertEqual(findings[0]["params"]["before"], "neuro_exam")
        self.assertEqual(findings[0]["params"]["before_step"], "D")
        self.assertTrue(findings[0]["params"]["talking"])

    def test_logistics_before_the_check_do_not_count(self):
        # fetching the emergency kit, calling staff, undressing: no ABCDE letter
        events = [
            ev(0, "equipment_fetch"),
            ev(5, "call_staff"),
            ev(8, "undress_patient"),
            ev(12, "check_breathing"),
            ev(20, "pulse_check"),
        ]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=[])
        self.assertEqual(findings, [])

    def test_one_assessment_before_the_check_is_enough_to_flag(self):
        events = [ev(0, "pulse_check"), ev(5, "check_breathing")]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=[])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["params"]["before"], "pulse_check")
        self.assertEqual(findings[0]["params"]["before_step"], "C")
        self.assertFalse(findings[0]["params"]["talking"])

    def test_not_exempted_when_patient_talks_much_later(self):
        events = [ev(35, "pulse_check")]
        talk_log = [{"time_s": 500, "text": "Ich habe Schmerzen."}]
        findings = rule1_expected_first_actions(events, self.config, patient_talk_log=talk_log)
        self.assertTrue(any(f["code"] == "OMISSION" for f in findings))

    def test_no_findings_for_scenario_with_no_expected_first_actions(self):
        config = {"expected_first_actions": []}
        findings = rule1_expected_first_actions([ev(0, "anything")], config)
        self.assertEqual(findings, [])


class TestRule2AbcdeOrdering(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")  # address_patient=A, pulse_check=C

    def test_no_finding_when_already_in_order(self):
        events = [ev(0, "address_patient"), ev(5, "pulse_check")]
        self.assertEqual(rule2_abcde_ordering(events, self.config), [])

    def test_flags_later_letter_occurring_before_earlier_letter(self):
        events = [ev(0, "pulse_check"), ev(5, "address_patient")]  # C before A
        findings = rule2_abcde_ordering(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["action"], "pulse_check")
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_MISORDERED")

    def test_attaches_to_start_event_not_stop_event(self):
        """Regression test for the Rule 2 bug: a finding must land on the
        action's first (Start) occurrence, not a later Stop of the same
        action that happens to be time-adjacent to the next action."""
        events = [
            ev(0, "gcs_check", status="start"),
            ev(10, "gcs_check", status="stop"),
            ev(15, "pulse_check", status="start"),
        ]
        findings = rule2_abcde_ordering(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["action"], "gcs_check")
        self.assertEqual(findings[0]["time_s"], 0)  # the Start's time, not the Stop's (10)

    def test_actions_with_no_letter_are_ignored(self):
        events = [ev(0, "call_staff"), ev(5, "pulse_check")]  # call_staff maps to None
        self.assertEqual(rule2_abcde_ordering(events, self.config), [])


class TestRule3Contraindication(unittest.TestCase):
    # rule3_contraindication works purely off the config dicts, so these tests
    # use an inline config. Ketamine/sufentanil are handled context-sensitively
    # in resuscitation.py (not via contraindicated_actions in the scenario config).
    def setUp(self):
        self.config = {
            "contraindicated_actions": {
                "bad_drug": "contraindicated in this scenario",
            },
            "low_value_actions": {
                "wells_genfer_score": "not necessary in this scenario (Wells/Genfer is a PE risk score)",
            },
        }

    def test_contraindicated_action_flagged_incorrect(self):
        events = [ev(0, "bad_drug")]
        findings = rule3_contraindication(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "INCORRECT")

    def test_low_value_action_flagged_unnecessary(self):
        events = [ev(0, "wells_genfer_score")]
        findings = rule3_contraindication(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "UNNECESSARY_OR_LOW_PRIORITY")

    def test_repeated_contraindicated_action_flagged_once(self):
        events = [ev(0, "bad_drug", status="start"), ev(5, "bad_drug", status="stop")]
        findings = rule3_contraindication(events, self.config)
        self.assertEqual(len(findings), 1)

    def test_normal_action_not_flagged(self):
        events = [ev(0, "pulse_check")]
        self.assertEqual(rule3_contraindication(events, self.config), [])


class TestRule4VitalResponse(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")  # severity 3 -> 60s window

    def test_no_findings_without_vital_log(self):
        events = [ev(0, "oxygen")]
        self.assertEqual(rule4_vital_response(events, self.config, vital_log=None), [])

    def test_no_finding_when_response_within_window(self):
        vitals = [{"time_s": 10, "OXY": 85, "SYS": 100, "MEAN": 80, "HR": 90, "RR": 20, "GCS": 15}]
        events = [ev(30, "oxygen")]  # 20s after the abnormal reading, window is 60s
        self.assertEqual(rule4_vital_response(events, self.config, vitals), [])

    def test_delayed_response_flagged(self):
        vitals = [{"time_s": 10, "OXY": 85, "SYS": 100, "MEAN": 80, "HR": 90, "RR": 20, "GCS": 15}]
        events = [ev(200, "oxygen")]  # 190s after, window is 60s
        findings = rule4_vital_response(events, self.config, vitals)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_DELAYED")
        self.assertEqual(findings[0]["action"], "oxygen")

    def test_omission_when_never_responded(self):
        vitals = [{"time_s": 10, "OXY": 85, "SYS": 100, "MEAN": 80, "HR": 90, "RR": 20, "GCS": 15}]
        events = [ev(30, "pulse_check")]  # no oxygen given anywhere
        findings = rule4_vital_response(events, self.config, vitals)
        self.assertTrue(any(f["code"] == "OMISSION" and f["action"] == "oxygen" for f in findings))

    def test_proactive_response_before_abnormal_reading_not_flagged(self):
        vitals = [{"time_s": 60, "OXY": 85, "SYS": 100, "MEAN": 80, "HR": 90, "RR": 20, "GCS": 15}]
        events = [ev(5, "oxygen")]  # given well before the vital even turned abnormal
        self.assertEqual(rule4_vital_response(events, self.config, vitals), [])

    def test_normal_vitals_produce_no_findings(self):
        vitals = [
            {
                "time_s": 10,
                "OXY": 98,
                "SYS": 120,
                "MEAN": 85,
                "HR": 75,
                "RR": 15,
                "GCS": 15,
                "DIA": 70,
            }
        ]
        events = [ev(500, "pulse_check")]
        self.assertEqual(rule4_vital_response(events, self.config, vitals), [])

    def test_vital_with_empty_action_list_skipped(self):
        """A vital mapped to [] (pending clinical decision) must not generate
        any finding even when the reading is abnormal."""
        config = get_scenario("myocardial_infarction_l2")  # OXY -> []
        vitals = [
            {
                "time_s": 10,
                "OXY": 85,  # below threshold, but action list is []
                "SYS": 120,
                "MEAN": 85,
                "HR": 90,
                "RR": 15,
                "GCS": 15,
                "DIA": 70,
            }
        ]
        findings = rule4_vital_response([], config, vital_log=vitals)
        self.assertFalse(any(f.get("action") == "oxygen" for f in findings))

    def test_non_oxy_vitals_are_also_checked(self):
        vitals = [
            {
                "time_s": 10,
                "OXY": 98,
                "SYS": 120,
                "MEAN": 85,
                "HR": 140,
                "RR": 25,
                "GCS": 8,
                "DIA": 40,
            }
        ]
        events = [ev(500, "pulse_check")]
        findings = rule4_vital_response(events, self.config, vitals)
        flagged_vitals = {f["note"].split(" became")[0] for f in findings}
        self.assertEqual(flagged_vitals, {"HR", "RR", "GCS", "DIA"})


class TestSpecialRules(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario(
            "hemorrhage_l3"
        )  # ultrasound must follow chest/abdomen palpation

    def test_ultrasound_before_exam_flagged(self):
        events = [ev(0, "ultrasound"), ev(10, "chest_palpation")]
        findings = special_rules(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["action"], "ultrasound")

    def test_ultrasound_after_exam_not_flagged(self):
        events = [ev(0, "chest_palpation"), ev(10, "ultrasound")]
        self.assertEqual(special_rules(events, self.config), [])

    def test_ultrasound_with_no_exam_at_all_silently_skipped(self):
        """Documented current behavior: if neither prerequisite action ever
        happens, the rule has nothing to compare against and stays silent
        (not a false OMISSION for the prerequisite -- that's Rule 1/2's job)."""
        events = [ev(0, "ultrasound")]
        self.assertEqual(special_rules(events, self.config), [])


class TestRuleLowBgRoute(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hypoglycemia_l1")

    def test_incorrect_when_oral_route_used_at_critical_bz(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(40, "dextrose_tablets", action_raw="Traubenzucker"),
        ]
        findings = rule_low_bg_route(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "INCORRECT")
        self.assertEqual(findings[0]["action"], "dextrose_tablets")

    def test_no_finding_when_iv_route_used(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(40, "infusion", action_raw="Infusion", detail="Glukose 40%, 50ml"),
        ]
        self.assertEqual(rule_low_bg_route(events, self.config), [])

    def test_plain_infusion_without_glucose_keyword_does_not_count_as_correct_route(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(40, "infusion", action_raw="Infusion"),
        ]
        self.assertEqual(rule_low_bg_route(events, self.config), [])

    def test_omission_when_no_glucose_given_at_all(self):
        events = [ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0)]
        findings = rule_low_bg_route(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "OMISSION")

    def test_no_finding_when_bz_not_critically_low(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=90.0),
            ev(40, "dextrose_tablets", action_raw="Traubenzucker"),
        ]
        self.assertEqual(rule_low_bg_route(events, self.config), [])

    def test_no_finding_when_bz_never_measured(self):
        events = [ev(40, "dextrose_tablets", action_raw="Traubenzucker")]
        self.assertEqual(rule_low_bg_route(events, self.config), [])

    def test_scenario_without_check_configured_returns_empty(self):
        hemorrhage_config = get_scenario("hemorrhage_l3")
        events = [ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0)]
        self.assertEqual(rule_low_bg_route(events, hemorrhage_config), [])


class TestRuleOxygenFlowAdequacy(unittest.TestCase):
    """New rule, surfaced by a real log: oxygen flow >12L/min is
    expected for a critically unstable patient, not just 'oxygen given
    at some point'."""

    def setUp(self):
        self.config = get_scenario("pe_l2")
        self.critical_vitals = [
            {
                "time_s": 10,
                "OXY": 82,
                "SYS": 100,
                "MEAN": 80,
                "HR": 90,
                "RR": 20,
                "GCS": 15,
                "DIA": 70,
            }
        ]  # OXY critical

    def test_low_flow_flagged_insufficient_when_patient_critical(self):
        events = [
            ev(
                300,
                "oxygen",
                action_raw="Sauerstoffgabe",
                detail="Fluss 7,2",
                result_oxygen_flow_lmin=7.2,
            )
        ]
        findings = rule_oxygen_flow_adequacy(events, self.critical_vitals, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "INSUFFICIENT")

    def test_adequate_flow_not_flagged(self):
        events = [
            ev(
                300,
                "oxygen",
                action_raw="Sauerstoffgabe",
                detail="Fluss 14,0",
                result_oxygen_flow_lmin=14.0,
            )
        ]
        self.assertEqual(rule_oxygen_flow_adequacy(events, self.critical_vitals, self.config), [])

    def test_low_flow_not_flagged_when_patient_not_critical(self):
        normal_vitals = [
            {
                "time_s": 10,
                "OXY": 98,
                "SYS": 120,
                "MEAN": 85,
                "HR": 75,
                "RR": 15,
                "GCS": 15,
                "DIA": 70,
            }
        ]
        events = [
            ev(
                300,
                "oxygen",
                action_raw="Sauerstoffgabe",
                detail="Fluss 7,2",
                result_oxygen_flow_lmin=7.2,
            )
        ]
        self.assertEqual(rule_oxygen_flow_adequacy(events, normal_vitals, self.config), [])

    def test_no_findings_without_vital_log(self):
        events = [
            ev(
                300,
                "oxygen",
                action_raw="Sauerstoffgabe",
                detail="Fluss 7,2",
                result_oxygen_flow_lmin=7.2,
            )
        ]
        self.assertEqual(rule_oxygen_flow_adequacy(events, None, self.config), [])

    def test_no_findings_when_flow_rate_not_parsed(self):
        events = [
            ev(300, "oxygen", action_raw="Sauerstoffgabe", detail="Anlage Nasenbrille")
        ]  # no flow rate given
        self.assertEqual(rule_oxygen_flow_adequacy(events, self.critical_vitals, self.config), [])


class TestFindUnmappedActions(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def test_known_action_not_flagged(self):
        events = [ev(0, "pulse_check")]
        self.assertEqual(find_unmapped_actions(events, self.config), [])

    def test_unknown_action_flagged(self):
        events = [ev(0, "totally_unrecognized_action", action_raw="Totally Unrecognized")]
        unmapped = find_unmapped_actions(events, self.config)
        self.assertEqual(len(unmapped), 1)
        self.assertEqual(unmapped[0]["action"], "totally_unrecognized_action")

    def test_repeated_unknown_action_only_reported_once(self):
        events = [ev(0, "mystery_action"), ev(5, "mystery_action")]
        unmapped = find_unmapped_actions(events, self.config)
        self.assertEqual(len(unmapped), 1)

    def test_order_exempt_none_mapped_action_counts_as_known(self):
        events = [ev(0, "call_staff")]  # abcde_map value is None, but still a known key
        self.assertEqual(find_unmapped_actions(events, self.config), [])


class TestKnownActionsForConfig(unittest.TestCase):
    def test_includes_abcde_map_keys(self):
        config = get_scenario("hemorrhage_l3")
        known = known_actions_for_config(config)
        self.assertIn("pulse_check", known)
        self.assertIn("call_staff", known)  # None-mapped, still known

    def test_includes_low_bg_route_action_codes(self):
        config = get_scenario("hypoglycemia_l1")
        known = known_actions_for_config(config)
        self.assertIn("dextrose_tablets", known)
        self.assertIn("juice", known)
        self.assertIn("infusion", known)


class TestEvaluateOrchestrator(unittest.TestCase):
    def test_combines_findings_from_multiple_rules(self):
        config = get_scenario("hemorrhage_l3")
        events = [
            ev(0, "pulse_check"),  # C before A -> Rule 2 CORRECT_BUT_MISORDERED
            ev(5, "address_patient"),
            ev(10, "ketamine"),  # conscious patient -> resuscitation INCORRECT
        ]
        # GCS=15 makes the patient conscious; rule_induction_drugs_when_conscious
        # flags ketamine as INCORRECT (induction drugs require GCS <= 8).
        vital_log = [
            {"time_s": 5, "OXY": 98, "SYS": 120, "MEAN": 85, "HR": 75, "RR": 15, "GCS": 15}
        ]
        findings = evaluate(events, config, vital_log=vital_log)
        codes = {f["code"] for f in findings}
        self.assertIn("CORRECT_BUT_MISORDERED", codes)
        self.assertIn("INCORRECT", codes)

    def test_findings_with_time_sort_before_omissions_without_time(self):
        config = get_scenario("hemorrhage_l3")
        events = [ev(50, "pulse_check")]  # triggers address/breathing OMISSION (time_s=None)
        findings = evaluate(events, config)
        # OMISSION entries (time_s=None) should sort to the end, per the
        # (time_s is None, time_s) sort key.
        self.assertTrue(all(f["time_s"] is None for f in findings[-2:]))


if __name__ == "__main__":
    unittest.main()
