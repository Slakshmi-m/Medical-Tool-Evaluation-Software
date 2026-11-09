"""Tests for app.services.docx_report -- evaluation result -> Word report.
Each test builds the .docx bytes and reopens them with python-docx, so the
output is checked as a real document rather than by inspecting the builder."""

import unittest
from datetime import datetime
from io import BytesIO

from docx import Document
from docx.enum.section import WD_ORIENT

from app.services.docx_report import RED, REPORT_TITLE, build_report_docx

RESULT = {
    "scenario": "Hemorrhage (Level 3)",
    "scenario_id_used": "hemorrhage_l3",
    "header_found": {"Patient": "Blutung (Stufe 3)", "Datum": "01.01.2026"},
    "unmapped_actions": [{"action_raw": "Mystery Action"}],
    "annotated_log": [
        {
            "time_s": 5,
            "actor": "Diane",
            "action": "talk_to_patient",
            "action_raw": "Ansprache",
            "status": "start",
            "detail": "",
            "feedback": "korrekt",
            "feedback_code": "CORRECT_NO_ISSUE",
        },
        {
            "time_s": 8,
            "actor": "Patient",
            "action": "patient_talk",
            "action_raw": "Talking",
            "status": "",
            "detail": "Mir ist schwindelig.",
            "feedback": None,
            "feedback_code": None,
        },
        {
            "time_s": 75,
            "actor": "Diane",
            "action": "oral_glucose",
            "action_raw": "Traubenzucker",
            "status": "start",
            "detail": "",
            "feedback": "wrong route",
            "feedback_code": "INCORRECT",
        },
    ],
}


def _open(result, **kwargs):
    return Document(BytesIO(build_report_docx(result, **kwargs)))


def _all_text(doc):
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(parts)


class TestBuildReportDocx(unittest.TestCase):
    def test_title_scenario_and_timestamp_present(self):
        doc = _open(RESULT, generated_at=datetime(2026, 9, 28, 14, 30))
        text = _all_text(doc)
        self.assertIn(REPORT_TITLE, text)
        self.assertIn("Hemorrhage (Level 3)", text)
        self.assertIn("2026-09-28 14:30", text)

    def test_annotated_table_has_header_plus_one_row_per_entry(self):
        doc = _open(RESULT)
        log_table = doc.tables[-1]
        self.assertEqual(len(log_table.rows), len(RESULT["annotated_log"]) + 1)
        self.assertEqual(
            [c.text for c in log_table.rows[0].cells],
            ["Time", "Actor", "Action", "Status", "Detail", "Feedback"],
        )

    def test_row_cells_match_entry(self):
        row = _open(RESULT).tables[-1].rows[3]
        self.assertEqual(
            [c.text for c in row.cells],
            ["1:15", "Diane", "Traubenzucker", "start", "", "wrong route"],
        )

    def test_feedback_uses_the_displayed_sentence_when_sent(self):
        rows = [{**RESULT["annotated_log"][2], "feedback_display": "Oral glucose was the wrong route."}]
        table = _open({**RESULT, "annotated_log": rows}).tables[-1]
        feedback_cell = table.rows[1].cells[-1]
        self.assertEqual(feedback_cell.text, "Oral glucose was the wrong route.")
        # The raw feedback still decides the row's look (INCORRECT is red)
        self.assertEqual(feedback_cell.paragraphs[0].runs[0].font.color.rgb, RED)

    def test_feedback_falls_back_to_the_raw_note(self):
        rows = [{**RESULT["annotated_log"][2], "feedback_display": ""}]
        table = _open({**RESULT, "annotated_log": rows}).tables[-1]
        self.assertEqual(table.rows[1].cells[-1].text, "wrong route")

    def test_feedback_and_patient_talk_present(self):
        text = _all_text(_open(RESULT))
        self.assertIn("korrekt", text)
        self.assertIn("wrong route", text)
        self.assertIn("Mir ist schwindelig.", text)

    def test_summary_counts_exclude_patient_talk(self):
        summary_numbers = [c.text for c in _open(RESULT).tables[0].rows[0].cells]
        # total, korrekt, flagged, not evaluated
        self.assertEqual(summary_numbers, ["2", "1", "1", "0"])

    def test_summary_leaves_out_rows_with_no_feedback(self):
        stop_row = {**RESULT["annotated_log"][0], "status": "stop", "feedback": None, "feedback_code": None}
        result = {**RESULT, "annotated_log": [*RESULT["annotated_log"], stop_row]}
        table = _open(result).tables[0]
        self.assertEqual([c.text for c in table.rows[0].cells], ["2", "1", "1", "0"])
        self.assertEqual(
            [c.text for c in table.rows[1].cells],
            ["total actions", "korrekt", "flagged", "not evaluated"],
        )

    def test_header_fields_and_unmapped_actions_present(self):
        text = _all_text(_open(RESULT))
        self.assertIn("Blutung (Stufe 3)", text)
        self.assertIn("01.01.2026", text)
        self.assertIn("Mystery Action", text)

    def test_student_summary_sits_between_summary_and_annotated_log(self):
        sections = [
            {"title": "Overview", "paragraphs": ["The student worked through it."], "items": []},
            {"title": "Points to review", "paragraphs": [], "items": ["Order of actions: too early."]},
        ]
        doc = _open({**RESULT, "summary_sections": sections})
        headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
        self.assertEqual(
            headings[headings.index("Summary") :],
            ["Summary", "Student Summary", "Overview", "Points to review", "Annotated log"],
        )
        bullet = next(p for p in doc.paragraphs if p.text == "Order of actions: too early.")
        self.assertEqual(bullet.style.name, "List Bullet")
        self.assertIn("The student worked through it.", _all_text(doc))

    def test_student_summary_left_out_when_not_sent_or_malformed(self):
        for sections in (None, [], "text", ["not an object"]):
            doc = _open({**RESULT, "summary_sections": sections})
            self.assertNotIn("Student Summary", _all_text(doc))
        doc = _open({**RESULT, "summary_sections": [{"title": "Overview", "paragraphs": 3, "items": "x"}]})
        self.assertIn("Overview", _all_text(doc))

    def test_score_shown_only_when_present(self):
        self.assertNotIn("Score:", _all_text(_open(RESULT)))
        self.assertIn("Score: 87", _all_text(_open({**RESULT, "overall_score": 87})))

    def test_score_is_shown_out_of_its_maximum(self):
        score = {"total": 85, "max": 100, "groups": {}}
        self.assertIn("Score: 85/100", _all_text(_open({**RESULT, "score": score, "overall_score": 85})))

    def test_landscape_page(self):
        section = _open(RESULT).sections[0]
        self.assertEqual(section.orientation, WD_ORIENT.LANDSCAPE)
        self.assertGreater(section.page_width, section.page_height)

    def test_minimal_result_without_optional_fields(self):
        doc = _open({"annotated_log": []})
        self.assertIn(REPORT_TITLE, _all_text(doc))
        self.assertEqual(len(doc.tables[-1].rows), 1)


class TestReportLanguage(unittest.TestCase):
    GENERATED = datetime(2026, 9, 28, 14, 30)

    def test_german_labels_when_the_page_was_in_german(self):
        sections = [{"title": "Überblick", "paragraphs": ["Bearbeitetes Szenario: Blutung."], "items": []}]
        doc = _open({**RESULT, "lang": "de", "summary_sections": sections}, generated_at=self.GENERATED)
        text = _all_text(doc)
        for label in ("VR-Bewertung — Auswertungsbericht", "Szenario: Hemorrhage", "Erstellt: 28.09.2026 14:30",
                      "Sitzung", "Übersicht", "Zusammenfassung", "Kommentiertes Log",
                      "Von der Szenario-Konfiguration nicht erkannt: Mystery Action"):
            self.assertIn(label, text)
        self.assertEqual([c.text for c in doc.tables[0].rows[1].cells],
                         ["Aktionen gesamt", "korrekt", "markiert", "nicht bewertet"])
        self.assertEqual([c.text for c in doc.tables[-1].rows[0].cells],
                         ["Zeit", "Akteur", "Aktion", "Status", "Detail", "Feedback"])
        self.assertNotIn("Annotated log", text)

    def test_english_when_requested_or_when_no_language_is_sent(self):
        for result in (RESULT, {**RESULT, "lang": "en"}, {**RESULT, "lang": "fr"}):
            text = _all_text(_open(result, generated_at=self.GENERATED))
            self.assertIn(REPORT_TITLE, text)
            self.assertIn("Generated: 2026-09-28 14:30", text)
            self.assertIn("Annotated log", text)


if __name__ == "__main__":
    unittest.main()
