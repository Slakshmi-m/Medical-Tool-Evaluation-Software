"""The page's German/English switch.

The texts are written by the page's JavaScript, so these tests run that script
in Node (see frontend_text_harness.js) on the evaluation results of every log
in data/clean_logs. They are skipped where Node isn't installed.
"""

import html
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from app import create_app
from app.models.annotate import summarize_annotated_log
from app.models.scenario_config import SCENARIOS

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

# Every message id the backend can send: the literal ids in app/models, plus one
# per contraindicated / low-value action in the scenario configs.
MESSAGE_ID_PATTERNS = [
    r'"msg": "([\w.]+)"',
    r'\bmsg = "([\w.]+)"',
    r'\bmsg, params = "([\w.]+)"',
    r'_misordered\(\s*\w+,\s*[\w"]+,\s*"([\w.]+)"',
    r'_not_evaluated\(\s*"([\w.]+)"',
    r'_marker_finding\(\s*arrest,\s*"\w+",\s*"\w+",\s*"([\w.]+)"',
    r'_rosc_finding\(\s*rosc,\s*"\w+",\s*"([\w.]+)"',
]


def backend_message_ids() -> set:
    ids = set()
    for path in (ROOT / "app" / "models").glob("*.py"):
        source = path.read_text(encoding="utf-8")
        for pattern in MESSAGE_ID_PATTERNS:
            ids.update(re.findall(pattern, source))
    for config in SCENARIOS.values():
        for kind in ("contraindicated", "low_value"):
            ids.update(f"{kind}.{action}" for action in config.get(f"{kind}_actions") or {})
    return ids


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

    def _run(self, lang: str, results=None, messages=None) -> dict:
        payload = json.dumps({"lang": lang, "results": results or [], "messages": messages or []})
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
                card = _strip_tags(result["score_card"])
                self.assertIsNone(ENGLISH.search(card), card)

    def test_summary_has_one_card_per_abcde_step_in_order(self):
        for lang in ("de", "en"):
            out = self._run(lang, results=self.results)
            for path, data, result in zip(CLEAN_LOGS, self.results, out["results"], strict=True):
                with self.subTest(lang=lang, log=path.name):
                    groups = re.findall(
                        r'<section class="step-card [^"]*" data-group="(\w+)"', result["summary"]
                    )
                    self.assertEqual(groups[:5], list("ABCDE"))
                    self.assertEqual(
                        groups[5:], [g for g in ("resuscitation", "other") if g in groups[5:]]
                    )
                    self.assertEqual("resuscitation" in groups, bool(data["arrest"]))

    def test_board_keeps_what_the_old_sections_listed(self):
        """Every result, cancellation and warning in the log, and every finding,
        still shows up somewhere on the board."""
        out = self._run("de", results=self.results)
        for path, data, result in zip(CLEAN_LOGS, self.results, out["results"], strict=True):
            summary = result["summary"]
            for e in data["annotated_log"]:
                if e["action"] in (
                    "patient_talk",
                    "cardiac_arrest",
                    "call_staff",
                    "equipment_fetch",
                ) or not e.get("detail"):
                    continue
                if e["status"] in ("stop", "cancel", "abbrechen", "warning"):
                    with self.subTest(log=path.name, row=e["time_s"], action=e["action"]):
                        self.assertIn(html.escape(e["detail"], quote=False), summary)
            numbers = re.findall(r'<span class="review-number">(\d+)</span>', summary)
            self.assertEqual(len(numbers), len(data["findings"]), path.name)

    def test_a_step_with_only_cancelled_actions_is_not_ok(self):
        """A cancelled action was not done (Becker): a step with nothing but
        cancelled actions is "not examined", or has a finding (the cancelled
        action never repeated), never "ok"."""
        out = self._run("de", results=self.results)
        seen = 0
        for path, result in zip(CLEAN_LOGS, out["results"], strict=True):
            cards = re.findall(
                r'<section class="step-card ([^"]*)" data-group="([A-E])">(.*?)</section>',
                result["summary"],
            )
            for cls, letter, body in cards:
                chips = re.findall(r'<span class="action-chip ([^"]*)">', body)
                if not chips:
                    continue
                done = any("chip-cancelled" not in c for c in chips)
                with self.subTest(log=path.name, step=letter):
                    if not done:
                        seen += 1
                        self.assertIn(cls, ("not-examined", "has-findings"))
                    elif "has-findings" not in cls:
                        self.assertEqual(cls, "ok")
        self.assertGreater(seen, 0)  # the clean logs do have such a step

    def test_points_to_review_are_grouped_and_numbered_in_order(self):
        order = ["A", "B", "C", "D", "E", "resuscitation", "other"]
        out = self._run("de", results=self.results)
        for path, data, result in zip(CLEAN_LOGS, self.results, out["results"], strict=True):
            with self.subTest(log=path.name):
                review = result["review"]
                self.assertEqual(
                    [r["number"] for r in review], list(range(1, len(data["findings"]) + 1))
                )
                ranks = [order.index(r["group"]) for r in review]
                self.assertEqual(ranks, sorted(ranks))  # grouped, A first
                self.assertEqual(
                    {r["group"] for r in review}, {f["group"] for f in data["findings"]}
                )
                shown = re.findall(r'<span class="review-number">(\d+)</span>', result["summary"])
                self.assertEqual([int(n) for n in shown], [r["number"] for r in review])

    def test_every_numbered_finding_with_a_time_points_at_its_flagged_row(self):
        out = self._run("de", results=self.results)
        for path, data, result in zip(CLEAN_LOGS, self.results, out["results"], strict=True):
            log = data["annotated_log"]
            for r in result["review"]:
                with self.subTest(log=path.name, number=r["number"]):
                    if r["row"] == -1:
                        continue  # an omission has no row, so no timeline mark
                    row = log[r["row"]]
                    self.assertTrue(
                        row["action"] == "cardiac_arrest" or row["category"] == "flagged", row
                    )

    def test_score_card_shows_the_total_and_every_step(self):
        out = self._run("de", results=self.results)
        for path, data, result in zip(CLEAN_LOGS, self.results, out["results"], strict=True):
            with self.subTest(log=path.name):
                card = result["score_card"]
                self.assertIn(f'<span class="score-num">{data["score"]["total"]}</span>', card)
                for letter in "ABCDE":
                    self.assertIn(f"<strong>{letter} – ", card)
                # the chip for a step says the same as its card below
                for letter in "ABCDE":
                    chip = re.search(
                        rf'<span class="score-chip ([^"]*)"[^>]*><strong>{letter} –', card
                    ).group(1)
                    step = re.search(
                        rf'<section class="step-card ([^"]*)" data-group="{letter}"',
                        result["summary"],
                    ).group(1)
                    self.assertEqual(chip, step, letter)

    def test_every_backend_message_has_a_sentence_in_both_languages(self):
        backend = backend_message_ids()
        self.assertGreaterEqual(len(backend), 25)  # the scan above still finds the ids
        page = self._run("en")["message_ids"]
        self.assertEqual(set(page["en"]), backend)  # none missing, none left over
        self.assertEqual(set(page["de"]), backend)

    def test_every_page_text_exists_in_both_languages(self):
        keys = self._run("en")["string_keys"]
        self.assertGreaterEqual(len(keys["en"]), 60)  # the harness still reads STRINGS
        self.assertEqual(set(keys["de"]), set(keys["en"]))

    def test_every_finding_on_the_real_logs_carries_a_message_id(self):
        known = backend_message_ids()
        for path, data in zip(CLEAN_LOGS, self.results, strict=True):
            with self.subTest(log=path.name):
                for finding in data["findings"]:
                    self.assertIn(finding["msg"], known)
                for row in data["annotated_log"]:
                    if row["category"] in ("flagged", "not_evaluated"):
                        self.assertTrue(row["messages"])
                        self.assertTrue(all(m["msg"] in known for m in row["messages"]))

    def test_german_uses_a_decimal_comma(self):
        out = self._run(
            "de", messages=[{"msg": "oxygen_flow_low", "params": {"flow": 9.1, "minimum": 12}}]
        )
        self.assertIn("9,1 L/min", out["messages"][0])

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
        abcde = {
            "action": "ecg_3lead",
            "step": "C",
            "missing": ["auscultation", "pulse_ox"],
            "allowed_at_start": False,
            "time_s": 135,
        }
        messages = [
            {"msg": "order_before_b", "params": abcde},
            {"msg": "not_evaluated_arrest", "params": {}},
        ]
        out = self._run("en", messages=messages)
        self.assertEqual(
            out["messages"][0],
            "3-lead ECG (C) was started at 2:15, before the B assessment was finished. Still "
            "open: auscultation and pulse oximetry.",
        )
        self.assertTrue(
            out["messages"][1].startswith(
                "Not evaluated, because the patient was in cardiac arrest."
            )
        )
        summary = _strip_tags(self._run("en", results=self.results[:1])["results"][0]["summary"])
        self.assertIn("Student Summary", summary)
        self.assertIn("The student worked through the", summary)

    def test_korrekt_stays_korrekt_in_both_languages(self):
        for lang in ("de", "en"):
            result = self._run(lang, results=self.results[:1])["results"][0]
            for row, text in zip(self.results[0]["annotated_log"], result["feedback"], strict=True):
                if row["category"] == "korrekt":
                    self.assertEqual(text, "korrekt")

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
