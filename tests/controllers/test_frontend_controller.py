"""Tests for app.controllers.frontend_controller."""

import unittest

from app import create_app


class TestFrontendController(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_unexpected_errors_are_escaped(self):
        html = self.client.get("/").data
        self.assertIn(b"escapeHtml(String(err))", html)

    def test_upload_is_a_drop_zone_that_shows_its_state(self):
        html = self.client.get("/").data
        zone = html.index(b'id="dropZone"')
        self.assertLess(zone, html.index(b'id="fileInput"'))
        for state in (b"'empty'", b"'ready'", b"'processing'", b"'done'", b"'error'"):
            self.assertIn(b"setDropZone(" + state, html)

    def test_index_returns_200(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_stat_grid_has_no_no_feedback_card(self):
        response = self.client.get("/")
        self.assertNotIn(b"no feedback (stop/etc.)", response.data)
        self.assertIn(b"stat(actionRows.length - noFeedbackCount, s.statTotal, '')", response.data)
        self.assertIn(b"statTotal: 'total actions'", response.data)
        self.assertIn(b"statTotal: 'Aktionen gesamt'", response.data)

    def test_ratio_bar_uses_the_stat_card_counts_and_prints_in_colour(self):
        html = self.client.get("/").data
        self.assertIn(b"ratioBar(korrektCount, flaggedCount, notEvaluatedCount)", html)
        self.assertIn(b".ratio-bar, .ratio-swatch { -webkit-print-color-adjust: exact;", html)

    def test_index_returns_html(self):
        response = self.client.get("/")
        self.assertIn(b"<!DOCTYPE html>", response.data)

    def test_feedback_column_uses_the_display_text(self):
        response = self.client.get("/")
        self.assertIn(b"escapeHtml(feedbackText(e))", response.data)

    def test_status_and_feedback_are_badges_that_print_in_colour(self):
        html = self.client.get("/").data
        self.assertIn(b"addTableBadges();", html)
        self.assertIn(b"abbrechen: 'badge-cancel'", html)
        self.assertIn(b"korrekt: 'badge-korrekt'", html)
        self.assertIn(b".badge { padding: 0 7px; -webkit-print-color-adjust: exact;", html)

    def test_index_contains_page_title(self):
        response = self.client.get("/")
        self.assertIn(b"VR Evaluation Tool", response.data)

    def test_theme_switch_exists_and_dark_theme_stays_off_printed_reports(self):
        html = self.client.get("/").data
        self.assertIn(b'id="themeToggle" role="switch"', html)
        self.assertLess(html.index(b"localStorage.getItem('theme')"), html.index(b"<style>"))
        dark = html.index(b':root[data-theme="dark"]')
        self.assertIn(b"@media screen {", html[dark - 40:dark])

    def test_table_has_filters_that_do_not_apply_when_printing(self):
        response = self.client.get("/")
        self.assertIn(b"filterButton('korrekt'", response.data)
        self.assertIn(b"filterButton('flagged'", response.data)
        self.assertIn(b"filterButton('not-evaluated'", response.data)
        self.assertIn(b"tr.filtered-out { display: table-row !important; }", response.data)

    def test_scenario_is_a_list_with_auto_detect_as_the_default(self):
        html = self.client.get("/").data
        self.assertIn(b'<select id="scenarioOverride"', html)
        self.assertIn(b'<option value="" data-i18n="scenarioAuto">Auto-detect scenario from the file</option>', html)
        self.assertIn(b"fetch('/scenarios')", html)

    def test_used_scenario_does_not_carry_over_to_the_next_file(self):
        html = self.client.get("/").data
        self.assertIn(b"resetUsedScenario();", html)
        self.assertIn(b"scenarioWasUsed = Boolean(scenarioOverride.value);", html)

    def test_index_contains_upload_form_elements(self):
        response = self.client.get("/")
        self.assertIn(b'id="fileInput"', response.data)
        self.assertIn(b'id="submitBtn"', response.data)

    def test_stat_cards_and_legend_filter_the_table(self):
        html = self.client.get("/").data
        self.assertIn(b"addStatShortcuts();", html)
        self.assertIn(b'class="ratio-key" data-filter="${filter}"', html)

    def test_printed_report_shows_no_filter_as_selected(self):
        html = self.client.get("/").data
        self.assertIn(b".stat-button, .ratio-key, .ratio-segment, .summary-toggle { outline: none !important; }", html)

    def test_student_summary_is_built_between_stats_and_table(self):
        html = self.client.get("/").data
        stats = html.index(b"html += stat(actionRows.length - noFeedbackCount")
        summary = html.index(b"html += buildStudentSummary(data, {")
        table = html.index(b"html += s.columns.map(")
        self.assertLess(stats, summary)
        self.assertLess(summary, table)
        self.assertIn(b"<h2>${s.summaryTitle}</h2>", html)

    def test_timeline_is_added_above_the_table_filters(self):
        html = self.client.get("/").data
        self.assertLess(html.index(b"addTableFilters(korrektCount, flaggedCount, notEvaluatedCount);\n  addTimeline(log, data.findings || []);"), html.index(b"function stat(num, label, cls)"))

    def test_timeline_picks_the_tick_under_the_pointer(self):
        html = self.client.get("/").data
        self.assertIn(b"markAtPointer(track, e.clientX, e.clientY)", html)
        self.assertIn(b"background: none; z-index: 1; pointer-events: none;", html)

    def test_printed_report_shows_no_timeline_mark_as_focused(self):
        html = self.client.get("/").data
        self.assertIn(b".timeline-mark, tbody tr { outline: none !important; }", html)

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

    def test_page_uses_the_device_width_on_phones(self):
        html = self.client.get("/").data
        self.assertIn(b'<meta name="viewport" content="width=device-width, initial-scale=1">', html)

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
        self.assertIn(b": data.error || S().errRequest;", html)
        self.assertIn(b'output.innerHTML = `<div class="error">${escapeHtml(message)}</div>`;', html)
        self.assertIn(b"escapeHtml(data.scenario || data.scenario_id_used || '?')", html)


if __name__ == "__main__":
    unittest.main()
