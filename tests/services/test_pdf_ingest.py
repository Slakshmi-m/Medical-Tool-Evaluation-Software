"""Tests for app.services.pdf_ingest -- PDF -> text extraction.

A blank page (no text layer) is a real, valid PDF and a legitimate test
of extract_text()'s happy path without needing a text-layout library as
a test dependency; the "garbage bytes" case tests the error path that
the upload endpoints rely on to return a clean 400 instead of a 500.
"""

import unittest
from io import BytesIO

from pypdf import PdfWriter

from app.services.pdf_ingest import extract_text


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


class TestExtractText(unittest.TestCase):
    def test_returns_a_string_for_a_valid_blank_pdf(self):
        result = extract_text(_blank_pdf_bytes())
        self.assertIsInstance(result, str)

    def test_blank_page_yields_no_meaningful_text(self):
        result = extract_text(_blank_pdf_bytes())
        self.assertEqual(result.strip(), "")

    def test_raises_on_garbage_bytes(self):
        with self.assertRaises(Exception):
            extract_text(b"this is definitely not a pdf")

    def test_multi_page_pdf_joins_pages_with_newline(self):
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.add_blank_page(width=200, height=200)
        buf = BytesIO()
        writer.write(buf)
        result = extract_text(buf.getvalue())
        # two blank pages -> one newline joining them, both empty
        self.assertEqual(result, "\n")


if __name__ == "__main__":
    unittest.main()
