"""Tests for app.controllers.report_controller -- /report/docx. Uses Flask's
test client, and reopens the returned bytes with python-docx to confirm
they're a real Word document."""

import unittest
from io import BytesIO

from docx import Document

from app import create_app
from app.controllers.report_controller import DOCX_MIMETYPE

HEMORRHAGE_RAW_LOG = (
    "10:00:05 | 0:05 | Diane | Ansprache | Start |\n"
    "10:00:10 | 0:10 | Diane | Atemkontrolle | Start |\n"
    "10:00:20 | 0:20 | Diane | Puls messen | Start | Radialis"
)

MINIMAL_RESULT = {
    "scenario": "Hemorrhage (Level 3)",
    "scenario_id_used": "hemorrhage_l3",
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
    ],
}


class TestReportDocxEndpoint(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_valid_result_returns_docx_attachment(self):
        response = self.client.post("/report/docx", json=MINIMAL_RESULT)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, DOCX_MIMETYPE)
        disposition = response.headers["Content-Disposition"]
        self.assertIn("attachment", disposition)
        self.assertIn("evaluation_hemorrhage_l3_", disposition)
        self.assertIn(".docx", disposition)
        doc = Document(BytesIO(response.data))
        self.assertEqual(len(doc.tables[-1].rows), 2)

    def test_page_sends_its_display_text_with_the_word_report_request(self):
        html = self.client.get("/").data
        self.assertIn(b"body: JSON.stringify(wordReportData(lastResult))", html)
        self.assertIn(b"feedback_display: humanizeFeedback(e.feedback)", html)
        self.assertIn(b"summary_sections:", html)

    def test_filename_falls_back_when_no_scenario_id_used(self):
        result = {k: v for k, v in MINIMAL_RESULT.items() if k != "scenario_id_used"}
        response = self.client.post("/report/docx", json=result)
        self.assertIn("evaluation_report_", response.headers["Content-Disposition"])

    def test_missing_annotated_log_returns_400(self):
        response = self.client.post("/report/docx", json={"scenario": "x"})
        self.assertEqual(response.status_code, 400)

    def test_annotated_log_not_a_list_of_objects_returns_400(self):
        response = self.client.post("/report/docx", json={"annotated_log": ["not", "objects"]})
        self.assertEqual(response.status_code, 400)

    def test_non_json_body_returns_400(self):
        response = self.client.post("/report/docx", data="not json", content_type="text/plain")
        self.assertEqual(response.status_code, 400)

    def test_round_trip_from_evaluate_raw(self):
        evaluation = self.client.post(
            "/evaluate/raw", json={"scenario_id": "hemorrhage_l3", "raw_log": HEMORRHAGE_RAW_LOG}
        ).get_json()
        response = self.client.post("/report/docx", json=evaluation)
        self.assertEqual(response.status_code, 200)
        doc = Document(BytesIO(response.data))
        self.assertEqual(len(doc.tables[-1].rows), len(evaluation["annotated_log"]) + 1)


if __name__ == "__main__":
    unittest.main()
