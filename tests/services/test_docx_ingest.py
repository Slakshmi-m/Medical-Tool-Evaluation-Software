"""Tests for app.services.docx_ingest -- DOCX -> text extraction."""

import unittest
from io import BytesIO

from docx import Document

from app.services.docx_ingest import extract_text


def _docx_bytes(paragraphs: list[str]) -> bytes:
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


class TestExtractText(unittest.TestCase):
    def test_extracts_paragraph_text_joined_by_newline(self):
        content = _docx_bytes(["Modul: Station", "Patient: Blutung (Stufe 3)"])
        result = extract_text(content)
        self.assertEqual(result, "Modul: Station\nPatient: Blutung (Stufe 3)")

    def test_preserves_paragraph_order(self):
        content = _docx_bytes(["first", "second", "third"])
        result = extract_text(content)
        self.assertEqual(result.splitlines(), ["first", "second", "third"])

    def test_empty_document_returns_empty_or_whitespace_only(self):
        content = _docx_bytes([])
        result = extract_text(content)
        self.assertEqual(result.strip(), "")

    def test_realistic_log_line_round_trips_exactly(self):
        line = "11:08:04 | 2:12 | Diane | Blutdruckmanschette | Start | Anlage rechts"
        content = _docx_bytes(["Aktion Log:", line])
        result = extract_text(content)
        self.assertIn(line, result)

    def test_raises_on_garbage_bytes(self):
        with self.assertRaises(Exception):
            extract_text(b"this is definitely not a docx")


if __name__ == "__main__":
    unittest.main()
