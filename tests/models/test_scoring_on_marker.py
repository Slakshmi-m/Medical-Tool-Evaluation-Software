import unittest

from app.models.scoring import DEDUCTIONS, build_report


class TestScoringWithArrestFindings(unittest.TestCase):
    def test_wrong_dose_deducts_from_overall_and_safety(self):
        report = build_report([{"code": "WRONG_DOSE", "action": "epinephrine", "time_s": 5, "note": "dose"}], "S")
        self.assertEqual(report["overall_score"], 100 - DEDUCTIONS["WRONG_DOSE"])
        self.assertEqual(report["subscores"]["safety"], 100 - DEDUCTIONS["WRONG_DOSE"])

    def test_on_marker_omission_prints_its_note_not_the_generic_template(self):
        finding = {"code": "OMISSION", "action": "epinephrine", "time_s": 567, "on_marker": True,
                   "note": "no adrenaline was given during cardiac arrest"}
        line = build_report([finding], "S")["feedback"][0]
        self.assertIn("no adrenaline was given during cardiac arrest", line)
        self.assertNotIn("was never performed", line)

    def test_ordinary_omission_keeps_the_generic_template(self):
        finding = {"code": "OMISSION", "action": "check_breathing", "time_s": None, "note": "n"}
        self.assertIn("was never performed", build_report([finding], "S")["feedback"][0])


if __name__ == "__main__":
    unittest.main()
