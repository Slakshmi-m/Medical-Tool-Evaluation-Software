"""The ROSC end to end: the real haemorrhage log, whose patient stays in cardiac
arrest until the log ends, with circulation added back to its Vital Log. No
recorded session has a ROSC yet, so this is the closest to a real one."""

import json
import re
import subprocess
import unittest
from pathlib import Path

from app import create_app
from tests.controllers.test_frontend_language import ENGLISH, HARNESS, INDEX_HTML, NODE, _strip_tags

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "data" / "clean_logs" / "UKK_VR_LogExport_Stufe 3-Blutung K_1_clean.txt"
LAST_ARREST_READING = "11:24:38 | 13:34 | 3 | 91 | 0 | 95 | 9 | 10 | 9\n"
# Circulation back from 14:04 to 18:04: unconscious, SpO2 91 %, systolic 85
ROSC_READINGS = "".join(
    f"11:{25 + (i // 2):02d}:{8 if i % 2 == 0 else 38:02d} | {14 + i // 2}:{4 if i % 2 == 0 else 34:02d}"
    " | 3 | 110 | 14 | 91 | 65 | 85 | 55\n"
    for i in range(9)
)


def rosc_log() -> str:
    text = LOG.read_text(encoding="utf-8")
    assert text.count(LAST_ARREST_READING) == 1
    return text.replace(LAST_ARREST_READING, LAST_ARREST_READING + ROSC_READINGS)


class TestPostRoscEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        client = create_app().test_client()
        cls.data = client.post(
            "/evaluate/raw", json={"scenario_id": "hemorrhage_l3", "raw_log": rosc_log()}
        ).get_json()

    def test_the_rosc_is_recognised(self):
        self.assertEqual(self.data["arrest"]["rosc"]["time_s"], 14 * 60 + 4)

    def test_only_the_missing_steps_are_reported(self):
        """The tube from 12:24 is still in (SpO2 and airway fine), fluids ran during
        the CPR (pressure fine), the IV line is from 1:30. No 12-lead ECG and no
        temperature after the ROSC."""
        post = {f["msg"] for f in self.data["findings"] if f.get("marker") == "rosc"}
        self.assertEqual(post, {"rosc_ecg12_missing", "rosc_temperature_missing"})

    def test_rosc_marker_row_carries_its_findings_and_the_arrest_row_does_not(self):
        log = self.data["annotated_log"]
        rosc_row = next(e for e in log if e["action"] == "rosc")
        arrest_row = next(e for e in log if e["action"] == "cardiac_arrest")
        self.assertEqual(rosc_row["time_s"], 844)
        self.assertEqual(
            {m["msg"] for m in rosc_row["messages"]},
            {"rosc_ecg12_missing", "rosc_temperature_missing"},
        )
        self.assertNotIn("rosc_ecg12_missing", {m["msg"] for m in arrest_row["messages"]})

    def test_post_rosc_findings_count_for_the_resuscitation(self):
        groups = {f["group"] for f in self.data["findings"] if f.get("marker") == "rosc"}
        self.assertEqual(groups, {"resuscitation"})

    @unittest.skipIf(NODE is None, "Node.js is not installed")
    def test_page_shows_the_rosc_row_in_german_without_english(self):
        payload = json.dumps({"lang": "de", "results": [self.data], "messages": []})
        out = json.loads(
            subprocess.run(
                [NODE, str(HARNESS), str(INDEX_HTML)],
                input=payload,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            ).stdout
        )["results"][0]
        rosc_row = next(r for r in out["arrest_rows"] if r["action"] == "rosc")
        self.assertEqual(rosc_row["action_raw"], "ROSC")
        self.assertTrue(rosc_row["detail"].startswith("Spontankreislauf wieder vorhanden: HR 110"))
        summary = _strip_tags(out["summary"])
        self.assertIn("Ab 14:04 war wieder ein Spontankreislauf vorhanden (ROSC)", summary)
        self.assertIsNone(ENGLISH.search(summary), summary)
        for text in out["feedback"]:
            self.assertIsNone(ENGLISH.search(text), text)
        # the numbered ROSC findings point at the ROSC row
        log = self.data["annotated_log"]
        rows = {log[r["row"]]["action"] for r in out["review"] if r["row"] >= 0}
        self.assertIn("rosc", rows)
        self.assertIn("Nach der Rückkehr des Kreislaufs (ROSC)", _strip_tags(out["score_card"]))
        self.assertTrue(re.search(r"12-Kanal-EKG abgeleitet", summary))


if __name__ == "__main__":
    unittest.main()
