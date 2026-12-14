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
    rule_bz_recheck,
    rule_cancelled_not_repeated,
    rule_decision,
    rule_infusion_before_glucose,
    rule_low_bg_route,
    rule_oxygen_flow_adequacy,
    special_rules,
)
from app.models.scenario_config import BLOOD_DRAW_BEFORE_INFUSION, get_scenario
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


B_DONE = [ev(10, "chest_palpation"), ev(20, "auscultation"), ev(30, "pulse_ox")]


class TestRule2AbcdeOrdering(unittest.TestCase):
    """R2 by phase: B (chest palpation, auscultation, SpO2) is finished before
    C/D/E is examined, and C before D/E (Becker and Dr. Adams)."""

    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def _msgs(self, events):
        return [(f["action"], f["msg"]) for f in rule2_abcde_ordering(events, self.config)]

    def test_no_finding_when_in_order(self):
        events = [ev(0, "address_patient"), *B_DONE, ev(40, "bp_cuff"), ev(50, "gcs_check")]
        self.assertEqual(rule2_abcde_ordering(events, self.config), [])

    def test_order_within_b_is_free(self):
        events = [ev(0, "pulse_ox"), ev(5, "auscultation"), ev(9, "chest_palpation")]
        self.assertEqual(rule2_abcde_ordering(events, self.config), [])

    def test_c_before_b_is_finished_is_flagged_on_both_sides(self):
        events = [ev(10, "chest_palpation"), ev(15, "bp_cuff"), ev(20, "auscultation")]
        findings = rule2_abcde_ordering(events, self.config)
        self.assertEqual(
            [(f["action"], f["msg"]) for f in findings],
            [("bp_cuff", "order_before_b"), ("auscultation", "order_b_late")],
        )
        self.assertEqual(findings[0]["params"]["missing"], ["auscultation"])
        self.assertNotIn("no_deduction", findings[0])
        self.assertTrue(findings[1]["no_deduction"])  # the same mistake, seen from B

    def test_pulse_check_at_the_start_costs_nothing(self):
        events = [ev(0, "pulse_check"), *B_DONE]
        findings = rule2_abcde_ordering(events, self.config)
        self.assertEqual([f["msg"] for f in findings], ["order_before_b"])
        self.assertTrue(findings[0]["params"]["allowed_at_start"])
        self.assertTrue(findings[0]["no_deduction"])

    def test_each_action_costs_points_once(self):
        events = [ev(5, "infusion"), ev(8, "infusion"), *B_DONE]
        findings = [
            f for f in rule2_abcde_ordering(events, self.config) if f["msg"] == "order_before_b"
        ]
        self.assertEqual([f.get("no_deduction", False) for f in findings], [False, True])

    def test_attaches_to_start_event_not_stop_event(self):
        events = [
            ev(0, "gcs_check", status="start"),
            ev(5, "gcs_check", status="stop"),
            *B_DONE,
        ]
        findings = rule2_abcde_ordering(events, self.config)
        self.assertEqual([(f["action"], f["time_s"]) for f in findings][0], ("gcs_check", 0))

    def test_c_examined_only_after_d_is_flagged(self):
        events = [*B_DONE, ev(40, "gcs_check"), ev(50, "bp_cuff")]
        self.assertEqual(self._msgs(events), [("bp_cuff", "order_c_after_d")])

    def test_cancelled_b_item_does_not_finish_b(self):
        events = [
            ev(10, "chest_palpation"),
            ev(20, "auscultation", cancelled=True),
            ev(25, "bp_cuff"),
            ev(30, "auscultation"),
        ]
        self.assertIn(("bp_cuff", "order_before_b"), self._msgs(events))

    def test_actions_with_no_letter_are_ignored(self):
        events = [ev(0, "call_staff"), *B_DONE]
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
        flagged_vitals = {v for f in findings for v in f["params"]["vitals"]}
        self.assertEqual(flagged_vitals, {"HR", "RR", "GCS", "DIA"})

    def test_one_missing_treatment_is_one_finding(self):
        """SpO2 and RR both call for oxygen: no oxygen is one mistake, not two."""
        vitals = [{"time_s": 10, "OXY": 85, "SYS": 120, "MEAN": 85, "HR": 75, "RR": 28, "GCS": 15}]
        findings = rule4_vital_response([ev(30, "pulse_check")], self.config, vitals)
        oxygen = [f for f in findings if f["action"] == "oxygen"]
        self.assertEqual(len(oxygen), 1)
        self.assertEqual(oxygen[0]["code"], "OMISSION")
        self.assertEqual(oxygen[0]["params"]["vitals"], ["OXY", "RR"])

    def test_one_late_treatment_is_one_finding_timed_from_the_earliest_vital(self):
        vitals = [
            {"time_s": 10, "OXY": 85, "SYS": 120, "MEAN": 85, "HR": 75, "RR": 15, "GCS": 15},
            {"time_s": 40, "OXY": 85, "SYS": 120, "MEAN": 85, "HR": 75, "RR": 28, "GCS": 15},
        ]
        findings = rule4_vital_response([ev(200, "oxygen")], self.config, vitals)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_DELAYED")
        self.assertEqual(findings[0]["params"]["vitals"], ["OXY", "RR"])
        self.assertEqual(findings[0]["params"]["since_s"], 10)
        self.assertEqual(findings[0]["params"]["delay_s"], 190)

    def test_different_treatments_stay_separate_findings(self):
        vitals = [{"time_s": 10, "OXY": 85, "SYS": 70, "MEAN": 50, "HR": 75, "RR": 15, "GCS": 15}]
        findings = rule4_vital_response([ev(30, "pulse_check")], self.config, vitals)
        self.assertEqual(len({f["action"] for f in findings}), len(findings))
        self.assertGreaterEqual(len(findings), 2)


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

    def test_plain_infusion_without_glucose_keyword_does_not_count_as_glucose(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(40, "infusion", action_raw="Infusion"),
        ]
        findings = rule_low_bg_route(events, self.config)
        self.assertEqual([f["msg"] for f in findings], ["glucose_not_given"])

    def test_glucose_as_a_drug_counts_as_iv_glucose(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(40, "glucose_administration", detail="Glukose 40%"),
        ]
        self.assertEqual(rule_low_bg_route(events, self.config), [])

    def test_oral_glucose_is_fine_once_the_patient_is_awake(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(30, "gcs_check", status="stop", result_gcs=15),
            ev(40, "juice"),
        ]
        self.assertEqual(rule_low_bg_route(events, self.config), [])

    def test_oral_glucose_while_drowsy_is_one_finding(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(30, "gcs_check", status="stop", result_gcs=13),
            ev(40, "juice"),
            ev(60, "juice"),
        ]
        findings = rule_low_bg_route(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["params"]["gcs"], 13)

    def test_cancelled_oral_glucose_is_not_given(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(40, "juice", cancelled=True),
        ]
        findings = rule_low_bg_route(events, self.config)
        self.assertEqual([f["msg"] for f in findings], ["glucose_not_given"])

    def test_gcs_from_the_vital_log_wins(self):
        events = [
            ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0),
            ev(40, "juice"),
        ]
        vitals = [{"time_s": 35, "GCS": 15}]
        self.assertEqual(rule_low_bg_route(events, self.config, vitals), [])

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


class TestHypoglycemiaFollowUp(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hypoglycemia_l1")
        self.low = ev(20, "blood_glucose_measurement", status="stop", result_bz_mgdl=18.0)

    def test_infusion_without_glucose_first_is_wrong(self):
        events = [
            self.low,
            ev(40, "infusion", detail="Vollelektrolytlösung, 500ml"),
            ev(60, "infusion", detail="Glukose 40%"),
        ]
        findings = rule_infusion_before_glucose(events, self.config)
        self.assertEqual([(f["time_s"], f["code"]) for f in findings], [(40, "INCORRECT")])

    def test_infusion_after_glucose_is_fine(self):
        events = [
            self.low,
            ev(40, "infusion", detail="Glukose 40%"),
            ev(60, "infusion", detail="Vollelektrolytlösung"),
        ]
        self.assertEqual(rule_infusion_before_glucose(events, self.config), [])

    def test_recheck_missing_after_glucose(self):
        events = [self.low, ev(40, "infusion", detail="Glukose 40%")]
        findings = rule_bz_recheck(events, self.config)
        self.assertEqual([(f["msg"], f["time_s"]) for f in findings], [("bz_recheck_missing", 40)])

    def test_recheck_done(self):
        events = [
            self.low,
            ev(40, "infusion", detail="Glukose 40%"),
            ev(90, "blood_glucose_measurement", status="stop", result_bz_mgdl=80.0),
        ]
        self.assertEqual(rule_bz_recheck(events, self.config), [])

    def test_no_recheck_rule_without_glucose(self):
        self.assertEqual(rule_bz_recheck([self.low], self.config), [])


class TestCancelledNotRepeated(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("pe_l2")

    def test_cancelled_and_never_done(self):
        events = [ev(10, "oxygen", cancelled=True, cancel_reason="Gegenstand nicht vorhanden")]
        findings = rule_cancelled_not_repeated(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["params"]["reason"], "Gegenstand nicht vorhanden")
        self.assertTrue(findings[0]["no_deduction"])

    def test_cancelled_then_done(self):
        events = [ev(10, "oxygen", cancelled=True), ev(60, "oxygen")]
        self.assertEqual(rule_cancelled_not_repeated(events, self.config), [])

    def test_organising_steps_are_left_out(self):
        events = [ev(10, "equipment_fetch", cancelled=True)]
        self.assertEqual(rule_cancelled_not_repeated(events, self.config), [])


class TestRuleDecision(unittest.TestCase):
    def _decision(self, text, time_s=500):
        return ev(time_s, "decision", action_raw="Entscheidung", detail=text)

    def test_right_decision(self):
        config = get_scenario("pe_l2")
        self.assertEqual(rule_decision([self._decision("CT-Angiographie")], config), [])

    def test_wrong_decision_when_others_are_wrong(self):
        config = get_scenario("hemorrhage_l3")
        findings = rule_decision([self._decision("Intensivstation")], config)
        self.assertEqual(
            [(f["code"], f["msg"]) for f in findings], [("INCORRECT", "decision_wrong")]
        )

    def test_case_and_spaces_do_not_matter(self):
        config = get_scenario("hemorrhage_l3")
        self.assertEqual(rule_decision([self._decision("  op ")], config), [])

    def test_ward_needs_an_awake_patient(self):
        config = get_scenario("hypoglycemia_l1")
        events = [
            ev(100, "gcs_check", status="stop", result_gcs=13),
            self._decision("Auf Station belassen"),
        ]
        findings = rule_decision(events, config)
        self.assertEqual([f["msg"] for f in findings], ["decision_needs_gcs"])
        events[0]["result_gcs"] = 15
        self.assertEqual(rule_decision(events, config), [])

    def test_ward_without_a_known_gcs_is_not_judged(self):
        config = get_scenario("hypoglycemia_l1")
        self.assertEqual(rule_decision([self._decision("Auf Station belassen")], config), [])

    def test_other_decisions_not_judged_where_not_all_are_known(self):
        config = get_scenario("hypoglycemia_l1")
        self.assertEqual(rule_decision([self._decision("Intensivstation")], config), [])

    def test_no_decision_check_no_finding(self):
        config = get_scenario("healthy_l1")
        self.assertEqual(rule_decision([self._decision("Entlassen")], config), [])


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


class TestBloodDrawBeforeInfusion(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def test_blood_draw_after_infusion_is_a_note(self):
        events = [ev(10, "infusion"), ev(40, "bga_durchführen"), ev(50, "blood_draw_abg")]
        findings = [
            f for f in special_rules(events, self.config) if f["msg"] == "blood_draw_after_infusion"
        ]
        self.assertEqual([f["action"] for f in findings], ["bga_durchführen", "blood_draw_abg"])
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_MISORDERED")
        # the annotators disagree (C23): shown, but never deducted
        self.assertTrue(all(f["no_deduction"] for f in findings))

    def test_a_rule_that_deducts_costs_points_once(self):
        rule = {**BLOOD_DRAW_BEFORE_INFUSION, "deduct": True}
        events = [ev(10, "infusion"), ev(40, "bga_durchführen"), ev(50, "blood_draw_abg")]
        findings = special_rules(events, {"special_rules": [rule]})
        self.assertNotIn("no_deduction", findings[0])
        self.assertTrue(findings[1]["no_deduction"])

    def test_blood_draw_before_infusion_is_fine(self):
        events = [ev(10, "blood_draw_abg"), ev(40, "infusion")]
        self.assertFalse(
            [
                f
                for f in special_rules(events, self.config)
                if f["msg"] == "blood_draw_after_infusion"
            ]
        )

    def test_only_a_given_infusion_counts(self):
        events = [ev(10, "infusion", cancelled=True), ev(40, "blood_draw_abg")]
        self.assertFalse(
            [
                f
                for f in special_rules(events, self.config)
                if f["msg"] == "blood_draw_after_infusion"
            ]
        )


if __name__ == "__main__":
    unittest.main()
