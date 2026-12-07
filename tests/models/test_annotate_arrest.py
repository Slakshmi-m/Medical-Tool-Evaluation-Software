"""Tests for the cardiac-arrest handling in app.models.annotate."""

import unittest

from app.models.annotate import (
    CPR_WITHOUT_ARREST_NOTE,
    POST_ROSC_NOTE,
    RESUSCITATION_PHASE_NOTE,
    add_arrest_marker,
    build_annotated_log,
    merge_patient_talk_log,
    summarize_annotated_log,
)
from app.models.scenario_config import get_scenario
from tests.helpers import ev

ARREST = {"time_s": 100, "reading_time_s": 107, "signs": ["RR 0", "systolic 10"],
          "source": "vitals", "reason": "RR 0, systolic 10 (first reading 1:47)"}


class TestAddArrestMarker(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def annotated(self, events, findings=None, arrest=None):
        return build_annotated_log(events, findings or [], self.config, arrest)

    def test_no_arrest_leaves_the_log_unchanged(self):
        log = self.annotated([ev(5, "address_patient")])
        self.assertEqual(add_arrest_marker(log, None), log)

    def test_marker_row_has_the_agreed_shape(self):
        log = add_arrest_marker(self.annotated([ev(5, "address_patient")]), ARREST)
        marker = next(e for e in log if e["action"] == "cardiac_arrest")
        self.assertEqual(marker["actor"], "System")
        self.assertEqual(marker["action_raw"], "Cardiac arrest")
        self.assertEqual(marker["status"], "")
        self.assertEqual(marker["detail"], "Patient in cardiac arrest: RR 0, systolic 10 (first reading 1:47)")
        self.assertIsNone(marker["feedback"])

    def test_marker_is_placed_by_time(self):
        log = add_arrest_marker(self.annotated([ev(5, "address_patient"), ev(200, "cpr")]), ARREST)
        self.assertEqual([e["time_s"] for e in log], [5, 100, 200])

    def test_marker_comes_first_among_rows_at_the_same_second(self):
        log = add_arrest_marker(self.annotated([ev(100, "cpr")], arrest=ARREST), ARREST)
        self.assertEqual([e["action"] for e in log], ["cardiac_arrest", "cpr"])

    def test_marker_shows_findings_about_the_arrest_as_a_whole(self):
        findings = [{"action": "cpr", "time_s": 100, "code": "OMISSION", "on_marker": True,
                     "note": "no CPR was started although the patient was in cardiac arrest"}]
        marker = next(e for e in add_arrest_marker([], ARREST, findings) if e["action"] == "cardiac_arrest")
        self.assertIn("no CPR was started", marker["feedback"])
        self.assertEqual(marker["feedback_code"], "OMISSION")

    def test_on_marker_findings_are_not_matched_to_real_rows(self):
        """An on_marker finding for 'epinephrine' at the arrest second must not
        also appear on a real epinephrine row logged at that same second."""
        findings = [{"action": "epinephrine", "time_s": 100, "code": "OMISSION", "on_marker": True, "note": "overdue"}]
        log = self.annotated([ev(100, "epinephrine")], findings, ARREST)
        self.assertNotIn("overdue", log[0]["feedback"] or "")

    def test_the_marker_row_has_the_same_fields_as_an_annotated_event(self):
        log = add_arrest_marker(self.annotated([ev(5, "address_patient")]), ARREST)
        event_row = next(e for e in log if e["action"] == "address_patient")
        marker = next(e for e in log if e["action"] == "cardiac_arrest")
        for field in ("time_s", "actor", "action", "action_raw", "status", "detail", "feedback", "feedback_code"):
            self.assertIn(field, marker)
            self.assertIn(field, event_row)


class TestFeedbackInTheResuscitationPhase(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def feedback(self, events, arrest=ARREST, findings=None):
        return [e["feedback"] for e in build_annotated_log(events, findings or [], self.config, arrest)]

    def test_rows_before_the_arrest_are_judged_as_usual(self):
        self.assertEqual(self.feedback([ev(5, "address_patient")]), ["korrekt"])

    def test_rows_the_resuscitation_rules_do_not_check_say_so(self):
        self.assertEqual(self.feedback([ev(150, "oxygen")]), [RESUSCITATION_PHASE_NOTE])

    def test_unknown_actions_in_the_phase_also_get_the_resuscitation_note(self):
        self.assertEqual(self.feedback([ev(150, "some_new_action")]), [RESUSCITATION_PHASE_NOTE])

    def test_validated_actions_can_be_korrekt(self):
        self.assertEqual(self.feedback([ev(100, "cpr"), ev(150, "epinephrine")]), ["korrekt", "korrekt"])

    def test_stop_rows_stay_blank(self):
        self.assertEqual(self.feedback([ev(150, "oxygen", status="stop")]), [None])

    def test_a_finding_wins_over_the_generic_note(self):
        findings = [{"action": "norepinephrine", "time_s": 150, "code": "INCORRECT", "note": "wrong in CPR"}]
        self.assertEqual(self.feedback([ev(150, "norepinephrine")], findings=findings), ["wrong in CPR"])

    def test_the_note_counts_as_not_evaluated_in_the_summary(self):
        self.assertTrue(RESUSCITATION_PHASE_NOTE.startswith("not evaluated"))

    def test_cpr_without_any_arrest_is_not_korrekt(self):
        self.assertEqual(self.feedback([ev(10, "cpr")], arrest=None), [CPR_WITHOUT_ARREST_NOTE])

    def test_cpr_before_a_later_arrest_is_not_korrekt(self):
        self.assertEqual(self.feedback([ev(10, "cpr")], arrest=ARREST), [CPR_WITHOUT_ARREST_NOTE])

    def test_wrong_dose_outranks_omission_on_one_row(self):
        findings = [
            {"action": "epinephrine", "time_s": 150, "code": "OMISSION", "note": "n1"},
            {"action": "epinephrine", "time_s": 150, "code": "WRONG_DOSE", "note": "n2"},
        ]
        log = build_annotated_log([ev(150, "epinephrine")], findings, self.config, ARREST)
        self.assertEqual(log[0]["feedback_code"], "WRONG_DOSE")


class TestSummaryIgnoresTheMarker(unittest.TestCase):
    def test_marker_and_patient_talk_rows_are_not_counted_as_actions(self):
        config = get_scenario("hemorrhage_l3")
        log = build_annotated_log([ev(5, "address_patient"), ev(150, "oxygen")], [], config, ARREST)
        log = merge_patient_talk_log(log, [{"time_s": 7, "text": "Hilfe"}])
        log = add_arrest_marker(log, ARREST)
        counts = summarize_annotated_log(log)
        self.assertEqual(counts["total_actions"], 2)
        self.assertEqual(
            counts["korrekt"] + counts["flagged"] + counts["not_evaluated"] + counts["no_feedback"],
            counts["total_actions"],
        )


ROSC_ARREST = {**ARREST, "rosc": {"time_s": 200, "vitals": {"HR": 90, "SYS": 110, "RR": 14},
                                  "reason": "HR 90, systolic 110, RR 14 (first reading 3:20)"}}


class TestAfterRosc(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def feedback(self, event):
        return build_annotated_log([event], [], self.config, ROSC_ARREST)[0]["feedback"]

    def test_checked_steps_after_the_rosc_are_korrekt(self):
        for action in ("ecg_12lead", "oxygen", "intubation", "temperature_check", "norepinephrine"):
            with self.subTest(action=action):
                self.assertEqual(self.feedback(ev(250, action)), "korrekt")

    def test_other_actions_after_the_rosc_are_not_evaluated(self):
        self.assertEqual(self.feedback(ev(250, "abdomen_palpation")), POST_ROSC_NOTE)

    def test_between_arrest_and_rosc_the_arrest_note_still_applies(self):
        self.assertEqual(self.feedback(ev(150, "abdomen_palpation")), RESUSCITATION_PHASE_NOTE)

    def test_cpr_after_the_rosc_is_cpr_without_arrest(self):
        self.assertEqual(self.feedback(ev(250, "cpr")), CPR_WITHOUT_ARREST_NOTE)

    def test_rosc_marker_row_takes_only_the_rosc_findings(self):
        findings = [
            {"action": "cpr", "time_s": 100, "code": "OMISSION", "on_marker": True, "note": "no CPR"},
            {"action": "ecg_12lead", "time_s": 200, "code": "OMISSION", "on_marker": True,
             "marker": "rosc", "note": "no ECG"},
        ]
        log = add_arrest_marker([], ROSC_ARREST, findings)
        self.assertEqual([(e["action"], e["time_s"], e["feedback"]) for e in log],
                         [("cardiac_arrest", 100, "no CPR"), ("rosc", 200, "no ECG")])

    def test_rosc_marker_is_not_counted_as_an_action(self):
        log = add_arrest_marker([], ROSC_ARREST)
        self.assertEqual(summarize_annotated_log(log)["total_actions"], 0)


if __name__ == "__main__":
    unittest.main()
