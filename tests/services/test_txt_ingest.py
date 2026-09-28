"""Tests for app.services.txt_ingest -- TXT -> text decoding."""

import codecs
import unittest

from app.services.txt_ingest import extract_text

LOG_LINE = "11:08:04 | 2:12 | Diane | Blutdruckmanschette | Start | Anlage rechts"
UMLAUT_LINE = "11:08:10 | 2:18 | Diane | Überprüfung | Start | Größe"


class TestExtractText(unittest.TestCase):
    def test_plain_utf8(self):
        self.assertEqual(extract_text(LOG_LINE.encode("utf-8")), LOG_LINE)

    def test_utf8_umlauts(self):
        self.assertEqual(extract_text(UMLAUT_LINE.encode("utf-8")), UMLAUT_LINE)

    def test_utf8_bom_is_stripped(self):
        result = extract_text(codecs.BOM_UTF8 + LOG_LINE.encode("utf-8"))
        self.assertEqual(result, LOG_LINE)

    def test_cp1252_umlauts_fall_back_correctly(self):
        self.assertEqual(extract_text(UMLAUT_LINE.encode("cp1252")), UMLAUT_LINE)

    def test_utf16_with_bom(self):
        # Python's "utf-16" codec writes a BOM, same as Notepad's "Unicode" save
        self.assertEqual(extract_text(UMLAUT_LINE.encode("utf-16")), UMLAUT_LINE)

    def test_crlf_lines_split_cleanly(self):
        content = b"Modul: Station\r\nPatient: Blutung (Stufe 3)\r\n"
        self.assertEqual(
            extract_text(content).splitlines(), ["Modul: Station", "Patient: Blutung (Stufe 3)"]
        )

    def test_empty_file_returns_empty_string(self):
        self.assertEqual(extract_text(b""), "")


if __name__ == "__main__":
    unittest.main()
