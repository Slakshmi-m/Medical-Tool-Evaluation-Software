"""Tests for app.controllers.evaluation_controller -- /parse, /evaluate/raw,
/evaluate/pdf, /evaluate/docx. Uses Flask's test client (no live server
process needed) and small in-memory PDF/DOCX fixtures generated with the
same libraries the services use, so these exercise the real extraction
path rather than mocking it away.
"""

import unittest
from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfWriter

from app import create_app

CLEAN_LOGS = Path(__file__).resolve().parents[2] / "data" / "clean_logs"

HEMORRHAGE_RAW_LOG = (
    "10:00:05 | 0:05 | Diane | Ansprache | Start |\n"
    "10:00:10 | 0:10 | Diane | Atemkontrolle | Start |\n"
    "10:00:20 | 0:20 | Diane | Puls messen | Start | Radialis"
)

HYPOGLYCEMIA_RAW_LOG = (
    "09:00:05 | 0:05 | Diane | Atemkontrolle | Start |\n"
    "09:00:20 | 0:20 | Diane | Blutzucker messen | Stop | 18 mg/dl\n"
    "09:00:40 | 0:40 | Diane | Traubenzucker | Start |"
)


def _docx_bytes(paragraphs):
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _blank_pdf_bytes():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    buf.seek(0)
    return buf


class TestParseEndpoint(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_missing_raw_log_returns_400(self):
        response = self.client.post("/parse", json={})
        self.assertEqual(response.status_code, 400)

    def test_returns_events_vital_log_and_talk_log(self):
        raw_log = (
            HEMORRHAGE_RAW_LOG
            + "\nVital Log:\nUhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA"
            + "\n10:00:10 | 0:10 | 13 | 87 | 26 | 93 | 82 | 94 | 67"
            + "\nPatient Talk Log:\n10:00:08 | 0:08 | Mir ist schwindelig."
        )
        response = self.client.post("/parse", json={"raw_log": raw_log})
        data = response.get_json()
        self.assertEqual(data["event_count"], 3)
        self.assertEqual(len(data["vital_log"]), 1)
        self.assertEqual(len(data["patient_talk_log"]), 1)


class TestEvaluateRawEndpoint(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_missing_scenario_id_returns_400(self):
        response = self.client.post("/evaluate/raw", json={"raw_log": HEMORRHAGE_RAW_LOG})
        self.assertEqual(response.status_code, 400)

    def test_missing_raw_log_returns_400(self):
        response = self.client.post("/evaluate/raw", json={"scenario_id": "hemorrhage_l3"})
        self.assertEqual(response.status_code, 400)

    def test_unknown_scenario_returns_404(self):
        response = self.client.post(
            "/evaluate/raw", json={"scenario_id": "not_real", "raw_log": HEMORRHAGE_RAW_LOG}
        )
        self.assertEqual(response.status_code, 404)

    def test_unparseable_raw_log_returns_400(self):
        response = self.client.post(
            "/evaluate/raw",
            json={"scenario_id": "hemorrhage_l3", "raw_log": "not a log line at all"},
        )
        self.assertEqual(response.status_code, 400)

    def test_successful_evaluation_returns_annotated_log(self):
        response = self.client.post(
            "/evaluate/raw", json={"scenario_id": "hemorrhage_l3", "raw_log": HEMORRHAGE_RAW_LOG}
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("annotated_log", data)
        self.assertIn("annotated_log_text", data)
        self.assertEqual(len(data["annotated_log"]), 3)
        self.assertTrue(all(e["feedback"] == "korrekt" for e in data["annotated_log"]))

    def test_every_response_carries_the_score(self):
        response = self.client.post(
            "/evaluate/raw", json={"scenario_id": "hemorrhage_l3", "raw_log": HEMORRHAGE_RAW_LOG}
        )
        data = response.get_json()
        self.assertEqual(data["score"]["total"], 100)
        self.assertEqual(data["overall_score"], 100)  # kept for older callers and the Word report
        self.assertEqual([e["step"] for e in data["annotated_log"]], ["A", "A", "C"])

    def test_score_adds_up_on_every_clean_log(self):
        for path in sorted(CLEAN_LOGS.glob("*.txt")):
            with self.subTest(log=path.name):
                data = self.client.post(
                    "/evaluate/txt", data={"file": (BytesIO(path.read_bytes()), path.name)}
                ).get_json()
                score = data["score"]
                self.assertEqual(sum(f["points"] for f in data["findings"]), 100 - score["total"])
                for group, totals in score["groups"].items():
                    in_group = [f for f in data["findings"] if f["group"] == group]
                    self.assertEqual(totals["findings"], len(in_group))
                    self.assertEqual(totals["deducted"], sum(f["points"] for f in in_group))

    def test_hypoglycemia_wrong_route_flagged_incorrect(self):
        """End-to-end regression test for the fixed rule_low_bg_route bug:
        real raw-log text (not hand-built JSON events) must trigger it."""
        response = self.client.post(
            "/evaluate/raw",
            json={"scenario_id": "hypoglycemia_l1", "raw_log": HYPOGLYCEMIA_RAW_LOG},
        )
        data = response.get_json()
        codes = [f["code"] for f in data["findings"]]
        self.assertIn("INCORRECT", codes)

    def test_vital_log_and_talk_log_extracted_from_combined_raw_log(self):
        raw_log = (
            HEMORRHAGE_RAW_LOG
            + "\nVital Log:\nUhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA"
            + "\n10:00:10 | 0:10 | 13 | 87 | 26 | 93 | 82 | 94 | 67"
            + "\nPatient Talk Log:\n10:00:08 | 0:08 | Mir ist schwindelig."
        )
        response = self.client.post(
            "/evaluate/raw", json={"scenario_id": "hemorrhage_l3", "raw_log": raw_log}
        )
        data = response.get_json()
        self.assertEqual(data["vital_log_readings_found"], 1)
        self.assertEqual(data["patient_talk_log_entries_found"], 1)


class TestEvaluatePdfEndpoint(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_missing_file_field_returns_400(self):
        response = self.client.post("/evaluate/pdf", data={})
        self.assertEqual(response.status_code, 400)

    def test_invalid_pdf_bytes_returns_400(self):
        response = self.client.post(
            "/evaluate/pdf",
            data={"file": (BytesIO(b"not a pdf"), "test.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)

    def test_blank_pdf_with_no_text_returns_422(self):
        response = self.client.post(
            "/evaluate/pdf",
            data={"file": (_blank_pdf_bytes(), "blank.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 422)


class TestEvaluateDocxEndpoint(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        self.docx_paragraphs = [
            "Modul: Station",
            "Patient: Blutung (Stufe 3)",
            "Datum: 01.01.2026",
            "Start: 10:00:00",
            "Ende: 10:05:00",
            "Dauer: 5:00",
            "Entscheidung: OP",
            "NPC Team: -",
            "Aktion Log:",
        ] + HEMORRHAGE_RAW_LOG.splitlines()

    def test_missing_file_field_returns_400(self):
        response = self.client.post("/evaluate/docx", data={})
        self.assertEqual(response.status_code, 400)

    def test_invalid_docx_bytes_returns_400(self):
        response = self.client.post(
            "/evaluate/docx",
            data={"file": (BytesIO(b"not a docx"), "test.docx")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)

    def test_scenario_auto_detected_from_header(self):
        response = self.client.post(
            "/evaluate/docx",
            data={"file": (_docx_bytes(self.docx_paragraphs), "test.docx")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["scenario_id_used"], "hemorrhage_l3")
        self.assertEqual(data["scenario_id_source"], "auto-detected from file header")

    def test_full_happy_path_returns_annotated_log(self):
        response = self.client.post(
            "/evaluate/docx",
            data={"file": (_docx_bytes(self.docx_paragraphs), "test.docx")},
            content_type="multipart/form-data",
        )
        data = response.get_json()
        # the three log lines, then the decision from the header ("Entscheidung: OP")
        self.assertEqual(len(data["annotated_log"]), 4)
        decision = data["annotated_log"][-1]
        self.assertEqual((decision["action"], decision["detail"]), ("decision", "OP"))
        self.assertEqual(decision["time_s"], 300)  # at "Dauer: 5:00"
        self.assertEqual(decision["feedback"], "korrekt")  # OP is right for a bleeding
        self.assertEqual(data["unmapped_actions"], [])

    def test_scenario_id_override_via_form_field(self):
        response = self.client.post(
            "/evaluate/docx",
            data={
                "file": (_docx_bytes(self.docx_paragraphs), "test.docx"),
                "scenario_id": "hemorrhage_l3",
            },
            content_type="multipart/form-data",
        )
        data = response.get_json()
        self.assertEqual(data["scenario_id_source"], "form field")

    def test_header_found_reflects_parsed_fields(self):
        response = self.client.post(
            "/evaluate/docx",
            data={"file": (_docx_bytes(self.docx_paragraphs), "test.docx")},
            content_type="multipart/form-data",
        )
        data = response.get_json()
        self.assertEqual(data["header_found"]["Patient"], "Blutung (Stufe 3)")


class TestEvaluateTxtEndpoint(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        lines = [
            "Modul: Station",
            "Patient: Blutung (Stufe 3)",
            "Datum: 01.01.2026",
            "Aktion Log:",
        ] + HEMORRHAGE_RAW_LOG.splitlines()
        # CRLF + cp1252, the way a German Windows "ANSI" export would arrive
        self.txt_bytes = "\r\n".join(lines).encode("cp1252")

    def _post(self, content, **form):
        return self.client.post(
            "/evaluate/txt",
            data={"file": (BytesIO(content), "test.txt"), **form},
            content_type="multipart/form-data",
        )

    def test_missing_file_field_returns_400(self):
        response = self.client.post("/evaluate/txt", data={})
        self.assertEqual(response.status_code, 400)

    def test_full_happy_path_auto_detects_scenario(self):
        response = self._post(self.txt_bytes)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["scenario_id_used"], "hemorrhage_l3")
        self.assertEqual(data["scenario_id_source"], "auto-detected from file header")
        self.assertEqual(len(data["annotated_log"]), 3)
        self.assertEqual(data["header_found"]["Patient"], "Blutung (Stufe 3)")

    def test_scenario_id_override_via_form_field(self):
        response = self._post(self.txt_bytes, scenario_id="hemorrhage_l3")
        self.assertEqual(response.get_json()["scenario_id_source"], "form field")

    def test_whitespace_only_txt_returns_422(self):
        response = self._post(b"  \r\n\r\n ")
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
