"""Tests for app.models.annotate -- the per-action feedback annotator that
is now the tool's primary output."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from app.models.annotate import (
    NOT_EVALUATED_NOTE,
    add_feedback_categories,
    build_annotated_log,
    feedback_category,
    render_annotated_text,
    summarize_annotated_log,
)
from app.models.scenario_config import get_scenario
from tests.helpers import ev


class TestFeedbackCategory(unittest.TestCase):
    def test_each_kind_of_feedback_gets_its_category(self):
        self.assertEqual(feedback_category(None), "none")
        self.assertEqual(feedback_category(""), "none")
        self.assertEqual(feedback_category("korrekt"), "korrekt")
        self.assertEqual(feedback_category(NOT_EVALUATED_NOTE), "not_evaluated")
        self.assertEqual(feedback_category("not evaluated - patient in cardiac arrest; ..."), "not_evaluated")
        self.assertEqual(feedback_category("oxygen flow set to 5L/min, but ..."), "flagged")

    def test_every_row_gets_a_category_and_keeps_its_fields(self):
        rows = [{"action": "pulse_check", "feedback": "korrekt"}, {"action": "patient_talk", "feedback": None}]
        self.assertEqual(
            add_feedback_categories(rows),
            [
                {"action": "pulse_check", "feedback": "korrekt", "category": "korrekt"},
                {"action": "patient_talk", "feedback": None, "category": "none"},
            ],
        )
        self.assertNotIn("category", rows[0])  # the input is left as it was


class TestBuildAnnotatedLog(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def test_korrekt_for_known_start_action_with_no_finding(self):
        events = [ev(0, "pulse_check")]
        annotated = build_annotated_log(events, [], self.config)
        self.assertEqual(annotated[0]["feedback"], "korrekt")
        self.assertEqual(annotated[0]["feedback_code"], "CORRECT_NO_ISSUE")

    def test_not_evaluated_for_unknown_action(self):
        events = [ev(0, "totally_unknown_action", action_raw="Totally Unknown")]
        annotated = build_annotated_log(events, [], self.config)
        self.assertEqual(annotated[0]["feedback"], NOT_EVALUATED_NOTE)
        self.assertIsNone(annotated[0]["feedback_code"])

    def test_no_feedback_for_non_start_status_with_no_finding(self):
        events = [ev(0, "pulse_check", status="stop")]
        annotated = build_annotated_log(events, [], self.config)
        self.assertIsNone(annotated[0]["feedback"])

    def test_finding_note_attached_to_matching_event(self):
        events = [ev(0, "pulse_check")]
        findings = [
            {
                "action": "pulse_check",
                "time_s": 0,
                "code": "CORRECT_BUT_MISORDERED",
                "note": "test note",
            }
        ]
        annotated = build_annotated_log(events, findings, self.config)
        self.assertEqual(annotated[0]["feedback"], "test note")
        self.assertEqual(annotated[0]["feedback_code"], "CORRECT_BUT_MISORDERED")

    def test_unresolved_omission_attached_to_first_event(self):
        events = [ev(5, "pulse_check"), ev(10, "gcs_check")]
        findings = [
            {
                "action": "address_patient",
                "time_s": None,
                "code": "OMISSION",
                "note": "missing airway step",
            }
        ]
        annotated = build_annotated_log(events, findings, self.config)
        self.assertIn("missing airway step", annotated[0]["feedback"])
        # the second event, unrelated, should be unaffected
        self.assertEqual(annotated[1]["feedback"], "korrekt")

    def test_multiple_findings_on_one_event_joined_and_most_severe_code_wins(self):
        events = [ev(0, "pulse_check")]
        findings = [
            {
                "action": "pulse_check",
                "time_s": 0,
                "code": "CORRECT_BUT_MISORDERED",
                "note": "note1",
            },
            {"action": "pulse_check", "time_s": 0, "code": "INCORRECT", "note": "note2"},
        ]
        annotated = build_annotated_log(events, findings, self.config)
        self.assertIn("note1", annotated[0]["feedback"])
        self.assertIn("note2", annotated[0]["feedback"])
        self.assertEqual(
            annotated[0]["feedback_code"], "INCORRECT"
        )  # higher severity than MISORDERED

    def test_preserves_original_event_fields(self):
        events = [ev(0, "pulse_check", actor="Siegrid", detail="Radialis")]
        annotated = build_annotated_log(events, [], self.config)
        self.assertEqual(annotated[0]["actor"], "Siegrid")
        self.assertEqual(annotated[0]["detail"], "Radialis")

    def test_does_not_mutate_input_events(self):
        events = [ev(0, "pulse_check")]
        build_annotated_log(events, [], self.config)
        self.assertNotIn("feedback", events[0])


class TestRenderAnnotatedText(unittest.TestCase):
    def test_renders_header_block_when_provided(self):
        header = {"Modul": "Station", "Patient": "Blutung (Stufe 3)"}
        text = render_annotated_text([], header)
        self.assertIn("Modul: Station", text)
        self.assertIn("Patient: Blutung (Stufe 3)", text)
        self.assertIn("Aktion Log:", text)

    def test_no_header_block_when_header_omitted(self):
        text = render_annotated_text([])
        self.assertEqual(text, "")

    def test_line_format_includes_all_fields(self):
        annotated = [
            {
                "time_s": 65,
                "actor": "Diane",
                "action": "pulse_check",
                "action_raw": "Puls messen",
                "status": "start",
                "detail": "Radialis",
                "feedback": None,
                "feedback_code": None,
            }
        ]
        text = render_annotated_text(annotated)
        self.assertIn("1:05", text)
        self.assertIn("Diane", text)
        self.assertIn("Puls messen", text)
        self.assertIn("Start", text)
        self.assertIn("Radialis", text)

    def test_feedback_appended_after_detail_with_space(self):
        annotated = [
            {
                "time_s": 0,
                "actor": "Diane",
                "action": "pulse_check",
                "action_raw": "Puls messen",
                "status": "start",
                "detail": "Radialis",
                "feedback": "korrekt",
                "feedback_code": "CORRECT_NO_ISSUE",
            }
        ]
        text = render_annotated_text(annotated)
        self.assertIn("Radialis korrekt", text)

    def test_feedback_becomes_detail_when_detail_empty(self):
        annotated = [
            {
                "time_s": 0,
                "actor": "Diane",
                "action": "pulse_check",
                "action_raw": "Puls messen",
                "status": "start",
                "detail": "",
                "feedback": "korrekt",
                "feedback_code": "CORRECT_NO_ISSUE",
            }
        ]
        text = render_annotated_text(annotated)
        lines = text.strip().splitlines()
        self.assertTrue(lines[-1].endswith("korrekt"))


class TestSummarizeAnnotatedLog(unittest.TestCase):
    def setUp(self):
        self.log = [
            {**ev(0, "pulse_check"), "feedback": "korrekt"},
            {**ev(5, "pulse_check", status="stop"), "feedback": None},
            {**ev(10, "airway_check"), "feedback": "misordered note"},
            {**ev(15, "oral_glucose"), "feedback": "wrong route"},
            {**ev(20, "mystery"), "feedback": NOT_EVALUATED_NOTE},
            {**ev(25, "patient_talk", actor="Patient", status=""), "feedback": None},
        ]

    def test_counts_each_category(self):
        counts = summarize_annotated_log(self.log)
        self.assertEqual(
            counts,
            {"total_actions": 5, "korrekt": 1, "flagged": 2, "not_evaluated": 1, "no_feedback": 1},
        )

    def test_patient_talk_rows_excluded(self):
        counts = summarize_annotated_log(self.log)
        self.assertEqual(counts["total_actions"], len(self.log) - 1)

    def test_categories_sum_to_total(self):
        counts = summarize_annotated_log(self.log)
        total = counts.pop("total_actions")
        self.assertEqual(sum(counts.values()), total)

    def test_empty_log(self):
        self.assertEqual(summarize_annotated_log([])["total_actions"], 0)


class TestDecisionAndCancelledRows(unittest.TestCase):
    def setUp(self):
        self.config = get_scenario("hemorrhage_l3")

    def test_judged_decision_without_finding_is_korrekt(self):
        events = [ev(480, "decision", action_raw="Entscheidung", detail="OP", judged=True)]
        self.assertEqual(build_annotated_log(events, [], self.config)[0]["feedback"], "korrekt")

    def test_unjudged_decision_is_only_shown(self):
        events = [ev(480, "decision", action_raw="Entscheidung", detail="X", judged=False)]
        row = build_annotated_log(events, [], self.config)[0]
        self.assertIsNone(row["feedback"])
        self.assertIsNone(row["feedback_code"])

    def test_cancelled_start_is_not_korrekt(self):
        events = [ev(10, "pulse_check", cancelled=True)]
        self.assertIsNone(build_annotated_log(events, [], self.config)[0]["feedback"])


if __name__ == "__main__":
    unittest.main()
