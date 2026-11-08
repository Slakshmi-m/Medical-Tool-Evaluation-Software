"""Tests for app.models.resuscitation -- cardiac-arrest detection and the
adrenaline / noradrenaline / induction-drug rules agreed with the Uniklinik team."""

import unittest

from app.models.resuscitation import (
    detect_arrest,
    evaluate_resuscitation,
    rule_adrenaline_in_arrest,
    rule_adrenaline_with_circulation,
    rule_arrest_drug_contraindications,
    rule_cpr_timing,
    rule_induction_drugs_when_conscious,
    rule_norepinephrine_needs_fluids,
)
from app.models.rules import evaluate
from app.models.scenario_config import get_scenario
from tests.helpers import ev


def reading(time_s, **overrides):
    row = {"time_s": time_s, "GCS": 15, "HR": 80, "RR": 16, "OXY": 98, "MEAN": 85, "SYS": 120, "DIA": 70}
    row.update(overrides)
    return row


def arrest_at(time_s, reading_time_s=None):
    return {"time_s": time_s, "reading_time_s": time_s if reading_time_s is None else reading_time_s,
            "signs": ["RR 0"], "source": "vitals", "reason": "RR 0"}


class TestDetectArrest(unittest.TestCase):
    def test_no_arrest_with_normal_vitals(self):
        self.assertIsNone(detect_arrest([ev(10, "pulse_check")], [reading(0), reading(30)]))

    def test_respiratory_rate_zero_is_arrest(self):
        arrest = detect_arrest([], [reading(0), reading(30, RR=0)])
        self.assertEqual(arrest["time_s"], 30)
        self.assertEqual(arrest["signs"], ["RR 0"])

    def test_heart_rate_below_30_is_arrest(self):
        self.assertEqual(detect_arrest([], [reading(30, HR=25)])["signs"], ["HR 25"])

    def test_systolic_below_20_is_arrest(self):
        self.assertEqual(detect_arrest([], [reading(30, SYS=10)])["signs"], ["systolic 10"])

    def test_boundaries_are_not_arrest(self):
        self.assertIsNone(detect_arrest([], [reading(30, RR=1, HR=30, SYS=20)]))

    def test_reason_names_the_signs_and_first_reading(self):
        arrest = detect_arrest([], [reading(574, RR=0, SYS=10)])
        self.assertEqual(arrest["reason"], "RR 0, systolic 10 (first reading 9:34)")

    def test_first_reading_wins(self):
        arrest = detect_arrest([], [reading(30, RR=0), reading(60, RR=0)])
        self.assertEqual(arrest["reading_time_s"], 30)

    def test_cpr_just_before_the_first_arrest_reading_starts_the_phase(self):
        arrest = detect_arrest([ev(567, "cpr")], [reading(540), reading(574, RR=0)])
        self.assertEqual(arrest["time_s"], 567)
        self.assertEqual(arrest["reading_time_s"], 574)

    def test_cpr_long_before_the_arrest_reading_does_not_move_the_start(self):
        arrest = detect_arrest([ev(100, "cpr")], [reading(60), reading(574, RR=0)])
        self.assertEqual(arrest["time_s"], 574)

    def test_one_second_cpr_on_a_conscious_patient_is_ignored(self):
        events = [ev(125, "cpr"), ev(126, "cpr", status="stop")]
        self.assertIsNone(detect_arrest(events, [reading(95), reading(125), reading(155)]))

    def test_without_a_vital_log_a_cpr_entry_is_accepted(self):
        arrest = detect_arrest([ev(300, "cpr")], None)
        self.assertEqual(arrest["time_s"], 300)
        self.assertEqual(arrest["source"], "cpr_entry")
        self.assertIsNone(arrest["reading_time_s"])

    def test_without_a_vital_log_and_without_cpr_there_is_no_arrest(self):
        self.assertIsNone(detect_arrest([ev(10, "pulse_check")], None))


class TestAdrenalineWithCirculation(unittest.TestCase):
    def test_every_start_row_is_flagged(self):
        events = [ev(100, "epinephrine"), ev(150, "epinephrine")]
        findings = rule_adrenaline_with_circulation(events, None)
        self.assertEqual([f["time_s"] for f in findings], [100, 150])
        self.assertTrue(all(f["code"] == "INCORRECT" for f in findings))

    def test_prepare_rows_are_flagged_too(self):
        events = [ev(100, "epinephrine", detail="(Vorbereiten) Adrenalin 2,5 mg (Perfusor)")]
        self.assertEqual(len(rule_adrenaline_with_circulation(events, None)), 1)

    def test_not_flagged_once_the_patient_is_in_arrest(self):
        events = [ev(100, "epinephrine"), ev(700, "epinephrine")]
        findings = rule_adrenaline_with_circulation(events, arrest_at(567))
        self.assertEqual([f["time_s"] for f in findings], [100])

    def test_stop_rows_ignored(self):
        self.assertEqual(rule_adrenaline_with_circulation([ev(100, "epinephrine", status="stop")], None), [])


class TestNorepinephrineNeedsFluids(unittest.TestCase):
    def fluids(self, time_s, ml, text="Vollelektrolytlösung"):
        return ev(time_s, "infusion", detail=f"(Gabe) {text}, {ml}ml", result_volume_ml=float(ml))

    def test_given_before_any_fluids_is_a_hint(self):
        findings = rule_norepinephrine_needs_fluids([ev(100, "norepinephrine", detail="Noradrenalin 20,0 µg")], None)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_MISORDERED")
        self.assertIn("giving fluids were considered first, before giving noradrenaline", findings[0]["note"])

    def test_note_reports_the_volume_given_so_far(self):
        events = [self.fluids(10, 500), ev(100, "norepinephrine")]
        self.assertIn("500 ml", rule_norepinephrine_needs_fluids(events, None)[0]["note"])

    def test_one_litre_is_enough(self):
        events = [self.fluids(10, 1000), ev(100, "norepinephrine")]
        self.assertEqual(rule_norepinephrine_needs_fluids(events, None), [])

    def test_several_smaller_infusions_add_up(self):
        events = [self.fluids(10, 500), self.fluids(20, 500), ev(100, "norepinephrine")]
        self.assertEqual(rule_norepinephrine_needs_fluids(events, None), [])

    def test_fluids_given_after_the_drug_do_not_count(self):
        events = [ev(100, "norepinephrine"), self.fluids(200, 2000)]
        self.assertEqual(len(rule_norepinephrine_needs_fluids(events, None)), 1)

    def test_prepare_rows_are_not_checked(self):
        events = [ev(100, "norepinephrine", detail="(Vorbereiten) Noradrenalin 20,0 µg")]
        self.assertEqual(rule_norepinephrine_needs_fluids(events, None), [])

    def test_prepared_infusions_do_not_count_as_fluid(self):
        prepared = ev(10, "infusion", detail="(Vorbereiten) Vollelektrolytlösung, 2000ml", result_volume_ml=2000.0)
        self.assertEqual(len(rule_norepinephrine_needs_fluids([prepared, ev(100, "norepinephrine")], None)), 1)

    def test_glucose_solutions_do_not_count_as_fluid(self):
        events = [self.fluids(10, 1000, text="Glukoselösung 5%"), ev(100, "norepinephrine")]
        self.assertEqual(len(rule_norepinephrine_needs_fluids(events, None)), 1)

    def test_not_checked_during_arrest(self):
        self.assertEqual(rule_norepinephrine_needs_fluids([ev(700, "norepinephrine")], arrest_at(567)), [])


class TestInductionDrugsWhenConscious(unittest.TestCase):
    def test_flagged_when_conscious(self):
        findings = rule_induction_drugs_when_conscious([ev(100, "ketamine")], [reading(60, GCS=12)], None)
        self.assertEqual([f["code"] for f in findings], ["INCORRECT"])
        self.assertIn("GCS was 12", findings[0]["note"])

    def test_acceptable_when_unconscious(self):
        self.assertEqual(rule_induction_drugs_when_conscious([ev(100, "ketamine")], [reading(60, GCS=3)], None), [])

    def test_boundary_gcs_8_is_unconscious(self):
        self.assertEqual(rule_induction_drugs_when_conscious([ev(100, "sufentanil")], [reading(60, GCS=8)], None), [])

    def test_uses_latest_reading_at_or_before_the_drug(self):
        vitals = [reading(0, GCS=3), reading(60, GCS=14)]
        self.assertEqual(len(rule_induction_drugs_when_conscious([ev(100, "ketamine")], vitals, None)), 1)

    def test_skipped_without_a_vital_log(self):
        self.assertEqual(rule_induction_drugs_when_conscious([ev(100, "ketamine")], None, None), [])

    def test_not_checked_here_during_arrest(self):
        self.assertEqual(
            rule_induction_drugs_when_conscious([ev(700, "ketamine")], [reading(60, GCS=15)], arrest_at(567)), [])


class TestCprTiming(unittest.TestCase):
    def test_on_time(self):
        self.assertEqual(rule_cpr_timing([ev(570, "cpr")], arrest_at(567, 574)), [])

    def test_cpr_before_the_first_reading_is_on_time(self):
        self.assertEqual(rule_cpr_timing([ev(567, "cpr")], arrest_at(567, 574)), [])

    def test_exactly_ten_seconds_is_still_on_time(self):
        self.assertEqual(rule_cpr_timing([ev(584, "cpr")], arrest_at(574, 574)), [])

    def test_late_cpr_is_flagged_on_the_cpr_row(self):
        findings = rule_cpr_timing([ev(600, "cpr")], arrest_at(574, 574))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_DELAYED")
        self.assertEqual(findings[0]["time_s"], 600)
        self.assertIn("26 s", findings[0]["note"])

    def test_no_cpr_at_all_is_an_omission_shown_on_the_marker(self):
        findings = rule_cpr_timing([ev(10, "pulse_check")], arrest_at(574))
        self.assertEqual(findings[0]["code"], "OMISSION")
        self.assertTrue(findings[0]["on_marker"])

    def test_cpr_before_the_arrest_phase_does_not_count(self):
        self.assertEqual(rule_cpr_timing([ev(100, "cpr")], arrest_at(574))[0]["code"], "OMISSION")


class TestAdrenalineInArrest(unittest.TestCase):
    def dose(self, time_s, mg=1.0, prepare=False):
        prefix = "(Vorbereiten) " if prepare else ""
        return ev(time_s, "epinephrine", detail=f"{prefix}Adrenalin {mg:g} mg", result_dose_mg=float(mg))

    def run_rule(self, events, end=900, cpr_at=567):
        events = [ev(cpr_at, "cpr")] + events
        return rule_adrenaline_in_arrest(events, arrest_at(567, 574), end)

    def test_one_mg_within_three_minutes_is_fine(self):
        self.assertEqual(self.run_rule([self.dose(674)], end=814), [])

    def test_wrong_dose(self):
        findings = self.run_rule([self.dose(674, mg=2.5)], end=814)
        self.assertEqual([f["code"] for f in findings], ["WRONG_DOSE"])
        self.assertIn("2.5 mg", findings[0]["note"])

    def test_first_dose_late(self):
        findings = self.run_rule([self.dose(800)], end=900)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_DELAYED")

    def test_no_adrenaline_for_longer_than_three_minutes_is_an_omission(self):
        findings = self.run_rule([], end=900)
        self.assertEqual(findings[0]["code"], "OMISSION")
        self.assertTrue(findings[0]["on_marker"])
        self.assertEqual(findings[0]["action"], "epinephrine")

    def test_no_omission_while_the_arrest_is_still_young(self):
        self.assertEqual(self.run_rule([], end=700), [])

    def test_prepare_rows_do_not_count_as_a_dose_given(self):
        findings = self.run_rule([self.dose(600, prepare=True)], end=900)
        self.assertEqual(findings[0]["code"], "OMISSION")

    def test_prepare_rows_still_get_their_dose_checked(self):
        findings = self.run_rule([self.dose(600, mg=5, prepare=True), self.dose(650)], end=700)
        self.assertEqual([f["code"] for f in findings], ["WRONG_DOSE"])

    def test_second_dose_in_the_window_is_fine(self):
        self.assertEqual(self.run_rule([self.dose(674), self.dose(674 + 240)], end=950), [])

    def test_second_dose_too_early(self):
        findings = self.run_rule([self.dose(674), self.dose(674 + 120)], end=900)
        self.assertEqual(findings[0]["code"], "WRONG_DOSE")
        self.assertIn("120 s", findings[0]["note"])

    def test_second_dose_too_late(self):
        findings = self.run_rule([self.dose(674), self.dose(674 + 400)], end=1100)
        self.assertEqual(findings[0]["code"], "CORRECT_BUT_DELAYED")

    def test_next_dose_overdue_at_the_end_of_the_session(self):
        findings = self.run_rule([self.dose(674)], end=674 + 400)
        self.assertEqual(findings[0]["code"], "OMISSION")
        self.assertTrue(findings[0]["on_marker"])

    def test_first_dose_clock_starts_at_cpr_not_at_the_arrest(self):
        # arrest at 567, CPR only at 700: a dose at 850 is 150 s after CPR started -> fine
        self.assertEqual(self.run_rule([self.dose(850)], end=900, cpr_at=700), [])


class TestArrestDrugContraindications(unittest.TestCase):
    def test_norepinephrine_and_induction_drugs_are_wrong_in_arrest(self):
        events = [ev(600, "norepinephrine"), ev(610, "ketamine"), ev(620, "sufentanil")]
        findings = rule_arrest_drug_contraindications(events, arrest_at(567))
        self.assertEqual([f["action"] for f in findings], ["norepinephrine", "ketamine", "sufentanil"])
        self.assertTrue(all(f["code"] == "INCORRECT" for f in findings))

    def test_adrenaline_is_not_flagged(self):
        self.assertEqual(rule_arrest_drug_contraindications([ev(600, "epinephrine")], arrest_at(567)), [])

    def test_before_the_arrest_nothing_is_flagged_here(self):
        self.assertEqual(rule_arrest_drug_contraindications([ev(500, "norepinephrine")], arrest_at(567)), [])


class TestEvaluateWithArrest(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")
        self.vitals = [reading(0), reading(30), reading(60, RR=0, SYS=10)]

    def test_scenario_rules_only_see_what_happened_before_the_arrest(self):
        # pulse_check (C) before address_patient (A) is an ordering finding -- but only before the arrest
        events = [ev(5, "address_patient"), ev(10, "pulse_check"), ev(70, "cpr"),
                  ev(80, "pulse_check"), ev(90, "address_patient")]
        findings = evaluate(events, self.config, self.vitals)
        ordering = [f for f in findings if f["code"] == "CORRECT_BUT_MISORDERED"]
        self.assertEqual(ordering, [])

    def test_resuscitation_findings_are_included(self):
        events = [ev(5, "address_patient"), ev(70, "cpr"), ev(100, "norepinephrine")]
        findings = evaluate(events, self.config, self.vitals)
        self.assertIn(("INCORRECT", "norepinephrine"), {(f["code"], f["action"]) for f in findings})

    def test_without_an_arrest_the_scenario_rules_run_as_before(self):
        normal = [reading(0), reading(30)]
        events = [ev(0, "pulse_check"), ev(5, "address_patient"), ev(10, "check_breathing")]
        codes = {f["code"] for f in evaluate(events, self.config, normal)}
        self.assertIn("CORRECT_BUT_MISORDERED", codes)

    def test_arrest_at_the_very_start_does_not_crash(self):
        findings = evaluate([ev(0, "cpr")], self.config, [reading(0, RR=0)])
        self.assertIsInstance(findings, list)

    def test_rules_apply_to_every_scenario(self):
        for scenario_id in ("pe_l2", "myocardial_infarction_l2", "stroke_l2", "hypoglycemia_l1", "healthy_l1"):
            with self.subTest(scenario=scenario_id):
                findings = evaluate([ev(5, "address_patient"), ev(100, "epinephrine")],
                                    get_scenario(scenario_id), [reading(0)])
                self.assertIn(("INCORRECT", "epinephrine"), {(f["code"], f["action"]) for f in findings})


class TestEvaluateResuscitationEntryPoint(unittest.TestCase):
    def test_returns_nothing_for_a_log_without_any_of_these_drugs(self):
        self.assertEqual(evaluate_resuscitation([ev(5, "address_patient")], [reading(0)], None), [])


if __name__ == "__main__":
    unittest.main()
