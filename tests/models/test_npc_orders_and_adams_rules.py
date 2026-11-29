"""Tests for evaluating an order to an NPC as the ordered action, and for the
rules taken from Dr. Adams' own written comments (data/clean_logs/annotations.csv)."""

import unittest

from app.models.annotate import build_annotated_log
from app.models.rules import (
    evaluate,
    rule_glucose_infusion,
    rule_max_dose,
    rule_oxygen_indication,
    special_rules,
)
from app.models.scenario_config import get_scenario
from app.services.log_parser import parse_action_log
from tests.helpers import ev

ORDER_AND_EXECUTION = (
    "11:00:00 | 4:19 | Diane | NPC beauftragen | Start | Kim -> PVK | Anlage links\n"
    "11:00:00 | 4:19 | Kim | PVK | Start | Anlage links\n"
    "11:00:04 | 4:23 | Kim | PVK | Stop |\n"
)


class TestNpcOrderParsing(unittest.TestCase):
    def test_order_line_becomes_the_ordered_action(self):
        order = parse_action_log(ORDER_AND_EXECUTION)[0]
        self.assertEqual(order["action"], "iv_placement")
        self.assertEqual(order["action_raw"], "NPC beauftragen")  # shown as logged
        self.assertEqual(order["delegated_to"], "Kim")
        self.assertEqual(order["delegated_detail"], "Anlage links")

    def test_the_npcs_own_line_is_linked_to_the_order(self):
        events = parse_action_log(ORDER_AND_EXECUTION)
        self.assertNotIn("executes_order_at", events[0])
        self.assertEqual(events[1]["executes_order_at"], 259)
        self.assertNotIn("executes_order_at", events[2])  # the Stop row stays as it is

    def test_order_without_a_line_of_its_own_still_counts(self):
        events = parse_action_log(
            "11:00:00 | 5:12 | Diane | NPC beauftragen | Start | Robin -> EKG 12-Kanal |\n"
        )
        self.assertEqual(events[0]["action"], "ecg_12lead")

    def test_a_far_later_line_is_not_taken_for_the_execution(self):
        events = parse_action_log(
            "11:00:00 | 1:00 | Diane | NPC beauftragen | Start | Kim -> PVK |\n"
            "11:01:00 | 2:00 | Kim | PVK | Start |\n"
        )
        self.assertNotIn("executes_order_at", events[1])

    def test_ordered_medication_is_resolved_from_its_detail(self):
        order = parse_action_log(
            "11:00:00 | 8:39 | Diane | NPC beauftragen | Start | Gabriel -> Medikament | Aspirin 500,0 mg\n"
        )[0]
        self.assertEqual(order["action"], "aspirin")
        self.assertEqual(order["result_dose_mg"], 500.0)

    def test_calling_an_npc_and_replies_stay_call_staff(self):
        events = parse_action_log(
            "11:00:00 | 0:02 | Diane | NPC beauftragen | Start | NPC rufen: Pflege ()\n"
            "11:00:01 | 0:03 | Diane | NPC beauftragen | Start | Sascha -> Antwort: Ja\n"
        )
        self.assertEqual([e["action"] for e in events], ["call_staff", "call_staff"])
        self.assertTrue(all("delegated_to" not in e for e in events))


class TestNpcOrderEvaluation(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("healthy_l1")
        self.events = parse_action_log(
            "11:00:00 | 0:10 | Diane | Atmung prüfen | Start |\n"
            "11:00:00 | 0:20 | Diane | NPC beauftragen | Start | Kim -> PVK | Anlage links\n"
            "11:00:00 | 0:20 | Kim | PVK | Start | Anlage links\n"
            "11:00:00 | 0:40 | Diane | Pulsoxymetrie | Start |\n"
        )

    def test_finding_lands_on_the_order_line_only(self):
        findings = evaluate(self.events, self.config)
        order_findings = [f for f in findings if f["action"] == "iv_placement"]
        self.assertEqual(len(order_findings), 1)  # PVK (C) before pulse oximetry (B), once
        log = build_annotated_log(self.events, findings, self.config)
        order_row, execution_row = log[1], log[2]
        self.assertEqual(order_row["feedback_code"], "CORRECT_BUT_MISORDERED")
        self.assertIsNone(execution_row["feedback"])  # judged on the order line above


def _vitals(time_s, oxy):
    return {
        "time_s": time_s,
        "OXY": oxy,
        "HR": 90,
        "RR": 19,
        "SYS": 100,
        "MEAN": 82,
        "DIA": 62,
        "GCS": 15,
    }


class TestOxygenIndication(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("myocardial_infarction_l2")

    def test_oxygen_above_90_percent_is_incorrect(self):
        findings = rule_oxygen_indication([ev(324, "oxygen")], [_vitals(305, 94)], self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "INCORRECT")
        self.assertEqual(findings[0]["params"], {"spo2": 94, "limit": 90})

    def test_oxygen_at_or_below_90_percent_is_fine(self):
        self.assertEqual(
            rule_oxygen_indication([ev(324, "oxygen")], [_vitals(305, 90)], self.config), []
        )

    def test_no_reading_before_the_oxygen_means_no_finding(self):
        self.assertEqual(
            rule_oxygen_indication([ev(10, "oxygen")], [_vitals(35, 94)], self.config), []
        )

    def test_other_scenarios_are_not_checked(self):
        pe = get_scenario("pe_l2")
        self.assertEqual(rule_oxygen_indication([ev(324, "oxygen")], [_vitals(305, 94)], pe), [])


class TestMaxDose(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("myocardial_infarction_l2")

    def test_aspirin_above_250_mg_is_a_wrong_dose(self):
        findings = rule_max_dose([ev(519, "aspirin", result_dose_mg=500.0)], self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "WRONG_DOSE")
        self.assertEqual(
            findings[0]["params"], {"action": "aspirin", "given_mg": 500.0, "max_mg": 250}
        )

    def test_aspirin_250_mg_is_fine(self):
        self.assertEqual(rule_max_dose([ev(519, "aspirin", result_dose_mg=250.0)], self.config), [])

    def test_preparing_the_drug_is_not_judged(self):
        events = [ev(519, "aspirin", detail="(Vorbereiten) Aspirin 500,0 mg", result_dose_mg=500.0)]
        self.assertEqual(rule_max_dose(events, self.config), [])


class TestMyocardialInfarctionOrder(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("myocardial_infarction_l2")

    def test_12_lead_ecg_before_basic_monitoring(self):
        findings = special_rules([ev(193, "ecg_12lead"), ev(217, "monitoring")], self.config)
        self.assertEqual([f["msg"] for f in findings], ["ecg12_after_basic_monitoring"])

    def test_12_lead_ecg_after_basic_monitoring_is_fine(self):
        self.assertEqual(
            special_rules([ev(150, "pulse_ox"), ev(193, "ecg_12lead")], self.config), []
        )

    def test_aspirin_before_the_neurological_exam(self):
        findings = special_rules([ev(519, "aspirin"), ev(576, "neuro_exam")], self.config)
        self.assertEqual([f["msg"] for f in findings], ["neuro_exam_before_anticoagulant"])


class TestGlucoseInfusion(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hypoglycemia_l1")

    def test_g5_is_too_weak(self):
        events = [ev(466, "infusion", detail="Robin -> Infusion | (Gabe) Glukoselösung 5%, 1000ml")]
        findings = rule_glucose_infusion(events, self.config)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "INSUFFICIENT")
        self.assertEqual(findings[0]["params"]["percent"], 5.0)

    def test_g20_and_g40_are_fine_in_any_amount(self):
        # He called 100 ml of G40 "korrekt" in one log and "viel" in another,
        # so no upper limit is encoded.
        events = [
            ev(342, "infusion", detail="(Gabe) Glukoselösung 20%, 500ml"),
            ev(567, "infusion", detail="(Gabe) Glukoselösung 40%, 100ml"),
        ]
        self.assertEqual(rule_glucose_infusion(events, self.config), [])

    def test_other_infusions_and_preparing_are_not_judged(self):
        events = [
            ev(100, "infusion", detail="(Gabe) Vollelektrolytlösung, 500ml"),
            ev(110, "infusion", detail="(Vorbereiten) Glukoselösung 5%, 1000ml"),
        ]
        self.assertEqual(rule_glucose_infusion(events, self.config), [])


if __name__ == "__main__":
    unittest.main()
