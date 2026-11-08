"""The page's German/English switch.

The texts are written by the page's JavaScript, so these tests run that script
in Node (see frontend_text_harness.js) on the evaluation results of every log
in data/clean_logs. They are skipped where Node isn't installed.
"""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from app import create_app
from app.models.annotate import summarize_annotated_log

ROOT = Path(__file__).resolve().parents[2]
INDEX_HTML = ROOT / "app" / "templates" / "index.html"
HARNESS = Path(__file__).with_name("frontend_text_harness.js")
CLEAN_LOGS = sorted((ROOT / "data" / "clean_logs").glob("*_clean.txt"))
NODE = shutil.which("node")

# Words that only appear in the page's text when an English sentence was left
# untranslated. The log's own content (details, names) is German. Case-sensitive
# and without "was", which German has too ("Was gut lief").
ENGLISH = re.compile(
    r"\b(The|the|were|should|expected|before|after|during|but|and|of|not evaluated|Not evaluated|"
    r"scenario|action|actions|given|started|spoke)\b"
)

# One note per template the backend writes that the clean logs don't produce
EXTRA_NOTES = [
    "expected one of ['check_breathing', 'address_patient'] early in the session, but none were ever logged",
    "'check_breathing' should be among the first actions, but occurred at position 4 (1:10)",
    "SYS became critically abnormal at 0:35 but none of ['infusion', 'iv_placement', 'norepinephrine'] were given during the session",
    "'ultrasound' occurred before any of ['chest_palpation', 'abdomen_palpation']; expected to follow them",
    "blood glucose was critically low; oral glucose is not sufficient - IV glucose/infusion is expected instead (BZ=18.0mg/dl at 6:42)",
    "BZ=28.0mg/dl is critically low but no glucose was administered by any route afterward",
    "giving fluids were considered first, before giving noradrenaline (fluids given so far: 500 ml, at least 1000 ml expected)",
    "induction drugs are only indicated for an unconscious patient (GCS <= 8); GCS was 13",
    "CPR started 95 s after the arrest signs appeared; it is expected within 60 s",
    "no CPR was started although the patient was in cardiac arrest",
    "adrenaline in cardiac arrest is 1 mg (given: 0.5 mg)",
    "no adrenaline was given during cardiac arrest (1 mg every 3-5 min is expected)",
    "first adrenaline dose given 400 s after CPR started; expected within 300 s",
    "adrenaline repeated only 60 s after the previous dose; the interval should be 3-5 min",
    "adrenaline repeated 400 s after the previous dose; the interval should be 3-5 min",
    "the next adrenaline dose was overdue: the last dose was at 11:14 and a new dose is due every 3-5 min",
    "no induction drugs are needed during cardiac arrest",
    "correct decision, but secondary priority compared to the core ABCDE steps",
    "correct but not strictly required in this scenario",
]


def _strip_tags(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


class _PageScriptCase(unittest.TestCase):
    """Evaluates every clean log once, and runs the page script on the results."""

    @classmethod
    def setUpClass(cls):
        client = create_app().test_client()
        cls.results = []
        for path in CLEAN_LOGS:
            with open(path, "rb") as fh:
                response = client.post(
                    "/evaluate/txt",
                    data={"file": (fh, path.name)},
                    content_type="multipart/form-data",
                )
            cls.results.append(response.get_json())

    def _run(self, lang: str, results=None, notes=None) -> dict:
        payload = json.dumps({"lang": lang, "results": results or [], "notes": notes or []})
        proc = subprocess.run(
            [NODE, str(HARNESS), str(INDEX_HTML)],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        return json.loads(proc.stdout)


@unittest.skipIf(NODE is None, "Node.js is not installed")
class TestFrontendLanguage(_PageScriptCase):
    def test_clean_logs_are_available(self):
        self.assertGreaterEqual(len(CLEAN_LOGS), 8)

    def test_german_feedback_has_no_english_left(self):
        out = self._run("de", results=self.results)
        for path, result in zip(CLEAN_LOGS, out["results"], strict=True):
            for text in result["feedback"]:
                with self.subTest(log=path.name, feedback=text):
                    self.assertIsNone(ENGLISH.search(text))

    def test_german_summary_has_no_english_left(self):
        out = self._run("de", results=self.results)
        for path, result in zip(CLEAN_LOGS, out["results"], strict=True):
            with self.subTest(log=path.name):
                text = _strip_tags(result["summary"])
                self.assertIn("Zusammenfassung", text)
                self.assertIsNone(ENGLISH.search(text), ENGLISH.search(text) and text)

    def test_every_backend_note_template_has_a_german_sentence(self):
        out = self._run("de", notes=EXTRA_NOTES)
        for note, text in zip(EXTRA_NOTES, out["notes"], strict=True):
            with self.subTest(note=note):
                self.assertIsNone(ENGLISH.search(text), text)

    def test_german_uses_a_decimal_comma(self):
        out = self._run(
            "de",
            notes=[
                "oxygen flow set to 9.1L/min, but a critically unstable patient should receive >12L/min via mask"
            ],
        )
        self.assertIn("9,1 L/min", out["notes"][0])

    def test_arrest_marker_row_is_translated_in_german_only(self):
        arrest_results = [
            r
            for r in self.results
            if any(e["action"] == "cardiac_arrest" for e in r["annotated_log"])
        ]
        self.assertTrue(arrest_results, "no clean log with a cardiac arrest")
        de_row = self._run("de", results=arrest_results)["results"][0]["arrest_rows"][0]
        en_row = self._run("en", results=arrest_results)["results"][0]["arrest_rows"][0]
        self.assertEqual(de_row["action_raw"], "Herzstillstand")
        self.assertTrue(de_row["detail"].startswith("Patient im Herzstillstand: "))
        self.assertEqual(en_row["action_raw"], "Cardiac arrest")
        self.assertTrue(en_row["detail"].startswith("Patient in cardiac arrest: "))

    def test_english_wording_is_unchanged(self):
        notes = [
            "'ecg_3lead' (C) should follow 'pulse_ox' (B) per ABCDE order, but occurred before it at 2:15",
            "not evaluated - patient in cardiac arrest; only CPR, adrenaline and drug choice are checked in the resuscitation phase",
        ]
        out = self._run("en", notes=notes)
        self.assertEqual(
            out["notes"][0],
            "3-lead ECG was started at 2:15, before pulse oximetry. The ABCDE order puts B steps before C steps.",
        )
        self.assertTrue(
            out["notes"][1].startswith("Not evaluated, because the patient was in cardiac arrest.")
        )
        summary = _strip_tags(self._run("en", results=self.results[:1])["results"][0]["summary"])
        self.assertIn("Student Summary", summary)
        self.assertIn("The student worked through the", summary)

    def test_korrekt_stays_korrekt_in_both_languages(self):
        for lang in ("de", "en"):
            self.assertEqual(self._run(lang, notes=["korrekt"])["notes"], ["korrekt"])

    def test_german_is_the_default_on_a_first_visit(self):
        self.assertEqual(self._run("en")["default_lang"], "de")

    def test_word_report_request_carries_the_language(self):
        for lang in ("de", "en"):
            out = self._run(lang, results=self.results[:1])
            self.assertEqual(out["results"][0]["report_lang"], lang)


@unittest.skipIf(NODE is None, "Node.js is not installed")
class TestPageAgreesWithBackend(_PageScriptCase):
    """The page counts, colors and filters rows by the 'category' the backend
    sends, so it must agree with the backend's own counts on every real log."""

    def test_page_counts_match_backend_counts(self):
        out = self._run("en", results=self.results)
        for path, data, page in zip(CLEAN_LOGS, self.results, out["results"], strict=True):
            with self.subTest(log=path.name):
                backend = summarize_annotated_log(data["annotated_log"])
                self.assertEqual(
                    page["counts"],
                    {
                        "korrekt": backend["korrekt"],
                        "flagged": backend["flagged"],
                        "notEvaluated": backend["not_evaluated"],
                        "noFeedback": backend["no_feedback"],
                        "total": backend["korrekt"] + backend["flagged"] + backend["not_evaluated"],
                    },
                )

    def test_row_colors_and_filters_follow_the_category(self):
        out = self._run("en", results=self.results)
        expected_filter = {
            "korrekt": "korrekt",
            "flagged": "flagged",
            "not_evaluated": "not-evaluated",
            "none": "",
        }
        for data, page in zip(self.results, out["results"], strict=True):
            for row, row_class, row_filter in zip(
                data["annotated_log"], page["row_classes"], page["filter_categories"], strict=True
            ):
                self.assertEqual(row_filter, expected_filter[row["category"]])
                if row["category"] == "flagged":
                    expected_class = (
                        "incorrect" if row["feedback_code"] == "INCORRECT" else "flagged"
                    )
                    self.assertEqual(row_class, expected_class)


class TestLanguageSwitchMarkup(unittest.TestCase):
    def setUp(self):
        self.html = create_app().test_client().get("/").data.decode("utf-8")

    def test_switch_offers_german_and_english(self):
        self.assertIn('data-lang="de"', self.html)
        self.assertIn('data-lang="en"', self.html)

    def test_switch_is_hidden_when_printing(self):
        self.assertIn(".lang-switch, .panel.upload-panel", self.html)


if __name__ == "__main__":
    unittest.main()
