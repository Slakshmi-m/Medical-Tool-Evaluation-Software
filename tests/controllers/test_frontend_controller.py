"""Tests for app.controllers.frontend_controller."""

import unittest

from app import create_app


class TestFrontendController(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_unexpected_errors_are_escaped(self):
        html = self.client.get("/").data
        self.assertIn(b"escapeHtml(String(err))", html)

    def test_index_returns_200(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_stat_grid_has_no_no_feedback_card(self):
        response = self.client.get("/")
        self.assertNotIn(b"no feedback (stop/etc.)", response.data)
        self.assertIn(b"stat(actionRows.length - noFeedbackCount, s.statTotal, '')", response.data)
        self.assertIn(b"statTotal: 'total actions'", response.data)
        self.assertIn(b"statTotal: 'Aktionen gesamt'", response.data)

    def test_index_returns_html(self):
        response = self.client.get("/")
        self.assertIn(b"<!DOCTYPE html>", response.data)

    def test_feedback_column_uses_the_display_text(self):
        response = self.client.get("/")
        self.assertIn(b"escapeHtml(humanizeFeedback(e.feedback))", response.data)

    def test_index_contains_page_title(self):
        response = self.client.get("/")
        self.assertIn(b"VR Evaluation Tool", response.data)

    def test_table_has_filters_that_do_not_apply_when_printing(self):
        response = self.client.get("/")
        self.assertIn(b"filterButton('korrekt'", response.data)
        self.assertIn(b"filterButton('flagged'", response.data)
        self.assertIn(b"filterButton('not-evaluated'", response.data)
        self.assertIn(b"tr.filtered-out { display: table-row !important; }", response.data)

    def test_index_contains_upload_form_elements(self):
        response = self.client.get("/")
        self.assertIn(b'id="fileInput"', response.data)
        self.assertIn(b'id="submitBtn"', response.data)

    def test_student_summary_is_built_between_stats_and_table(self):
        html = self.client.get("/").data
        stats = html.index(b"html += stat(actionRows.length - noFeedbackCount")
        summary = html.index(b"html += buildStudentSummary(data, {")
        table = html.index(b"html += s.columns.map(")
        self.assertLess(stats, summary)
        self.assertLess(summary, table)
        self.assertIn(b"<h2>${s.summaryTitle}</h2>", html)

    def test_student_summary_covers_the_whole_session(self):
        html = self.client.get("/").data
        for key in (b"overview", b"done", b"results", b"arrest", b"wentWell", b"review"):
            self.assertIn(b"[s.sections." + key + b", summary", html)
        for title in (
            b"'Overview'",
            b"'What was done'",
            b"'Points to review'",
            b"'\xc3\x9cberblick'",
            b"'Verbesserungspunkte'",
        ):
            self.assertIn(title, html)

    def test_file_input_accepts_txt(self):
        response = self.client.get("/")
        self.assertIn(b'accept=".pdf,.docx,.txt"', response.data)

    def test_table_header_sticks_on_screen_but_not_when_printing(self):
        html = self.client.get("/").data
        self.assertIn(b"position: sticky", html)
        self.assertIn(b"th, th:nth-child(n) { position: static; width: auto; }", html)

    def test_folded_summary_still_prints_in_full(self):
        html = self.client.get("/").data
        self.assertIn(b".summary-body.collapsed { display: none; }", html)
        self.assertIn(b".summary-body.collapsed { display: block !important; }", html)

    def test_index_contains_download_menu_with_pdf_and_word_options(self):
        response = self.client.get("/")
        self.assertIn(b'id="downloadBtn"', response.data)
        self.assertIn(b'id="downloadPdfOption"', response.data)
        self.assertIn(b'id="downloadDocxOption"', response.data)

    def test_error_messages_and_scenario_name_are_escaped(self):
        html = self.client.get("/").data
        self.assertIn(b"escapeHtml(data.error || S().errRequest)", html)
        self.assertIn(b"escapeHtml(data.scenario || data.scenario_id_used || '?')", html)


if __name__ == "__main__":
    unittest.main()
