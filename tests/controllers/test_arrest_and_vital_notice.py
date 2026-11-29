import unittest

from app import create_app

ARREST_LOG = (
    "Aktion Log:\n"
    "10:00:05 | 0:05 | Character | Atmung prüfen | Start |\n"
    "10:00:30 | 0:30 | Character | CPR | Start |\n"
    "10:00:50 | 0:50 | Gabriel | Medikament | Start | Noradrenalin 20,0 µg\n"
    "Vital Log:\n"
    "Uhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA\n"
    "10:00:04 | 0:04 | 15 | 80 | 16 | 98 | 85 | 120 | 70\n"
    "10:00:34 | 0:34 | 3 | 91 | 0 | 95 | 9 | 10 | 9\n"
)
NO_VITALS_LOG = "Aktion Log:\n10:00:05 | 0:05 | Character | Atmung prüfen | Start |\n"


class TestArrestAndVitalNotice(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def evaluate(self, raw_log, scenario_id="hemorrhage_l3"):
        response = self.client.post("/evaluate/raw", json={"scenario_id": scenario_id, "raw_log": raw_log})
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def test_vital_log_missing_is_true_without_a_vital_log(self):
        self.assertTrue(self.evaluate(NO_VITALS_LOG)["vital_log_missing"])

    def test_vital_log_missing_is_false_with_a_vital_log(self):
        self.assertFalse(self.evaluate(ARREST_LOG)["vital_log_missing"])

    def test_arrest_is_reported_and_marked_in_the_annotated_log(self):
        data = self.evaluate(ARREST_LOG)
        self.assertEqual(data["arrest"]["signs"], ["RR 0", "systolic 10"])
        marker = [e for e in data["annotated_log"] if e["action"] == "cardiac_arrest"]
        self.assertEqual(len(marker), 1)
        self.assertEqual(marker[0]["time_s"], 30)

    def test_marker_appears_in_the_plain_text_rendering(self):
        self.assertIn("Cardiac arrest", self.evaluate(ARREST_LOG)["annotated_log_text"])

    def test_noradrenaline_during_cpr_is_flagged_in_the_response(self):
        findings = self.evaluate(ARREST_LOG)["findings"]
        self.assertIn(("INCORRECT", "norepinephrine"), {(f["code"], f["action"]) for f in findings})

    def test_arrest_is_none_for_a_normal_log(self):
        self.assertIsNone(self.evaluate(NO_VITALS_LOG)["arrest"])

    def test_arrest_findings_are_scored_under_the_resuscitation(self):
        data = self.evaluate(ARREST_LOG)
        arrest_time = data["arrest"]["time_s"]
        for f in data["findings"]:
            if f.get("on_marker") or (f["time_s"] is not None and f["time_s"] >= arrest_time):
                self.assertEqual(f["group"], "resuscitation")
        self.assertGreater(data["score"]["groups"]["resuscitation"]["findings"], 0)


if __name__ == "__main__":
    unittest.main()
