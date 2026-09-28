"""Tests for app.models.scoring -- opt-in only (?include_score=true) but
still fully functional, so it needs the same coverage as anything else."""

import unittest

from app.models.scoring import DEDUCTIONS, build_report


class TestBuildReport(unittest.TestCase):
    def test_no_findings_gives_perfect_score(self):
        report = build_report([], "Test Scenario")
        self.assertEqual(report["overall_score"], 100)
        for subscore in report["subscores"].values():
            self.assertEqual(subscore, 100)
        self.assertNotIn("warning", report)

    def test_incorrect_finding_deducts_from_overall_and_safety(self):
        findings = [{"code": "INCORRECT", "action": "ketamine", "time_s": 10, "note": "bad drug"}]
        report = build_report(findings, "Test Scenario")
        self.assertEqual(report["overall_score"], 100 - DEDUCTIONS["INCORRECT"])
        self.assertEqual(report["subscores"]["safety"], 100 - DEDUCTIONS["INCORRECT"])
        self.assertEqual(report["subscores"]["completeness"], 100)

    def test_omission_deducts_from_completeness_only(self):
        findings = [
            {"code": "OMISSION", "action": "address_patient", "time_s": None, "note": "missing"}
        ]
        report = build_report(findings, "Test Scenario")
        self.assertEqual(report["subscores"]["completeness"], 100 - DEDUCTIONS["OMISSION"])
        self.assertEqual(report["subscores"]["safety"], 100)

    def test_score_never_goes_below_zero(self):
        findings = [
            {"code": "INCORRECT", "action": "x", "time_s": i, "note": "n"} for i in range(10)
        ]
        report = build_report(findings, "Test Scenario")
        self.assertEqual(report["overall_score"], 0)

    def test_unmapped_actions_adds_warning_naming_them(self):
        unmapped = [{"action": "mystery", "action_raw": "Mystery Action", "time_s": 0, "note": "n"}]
        report = build_report([], "Test Scenario", unmapped)
        self.assertIn("warning", report)
        self.assertIn("Mystery Action", report["warning"])

    def test_no_warning_when_no_unmapped_actions(self):
        report = build_report([], "Test Scenario", [])
        self.assertNotIn("warning", report)

    def test_feedback_lines_include_time_prefix_when_time_known(self):
        findings = [{"code": "INCORRECT", "action": "ketamine", "time_s": 65, "note": "bad drug"}]
        report = build_report(findings, "Test Scenario")
        self.assertTrue(any("(1:05)" in line for line in report["feedback"]))

    def test_feedback_lines_omit_time_prefix_when_time_unknown(self):
        findings = [
            {"code": "OMISSION", "action": "address_patient", "time_s": None, "note": "missing"}
        ]
        report = build_report(findings, "Test Scenario")
        self.assertFalse(report["feedback"][0].startswith("("))

    def test_unknown_finding_code_deducts_nothing(self):
        findings = [{"code": "SOME_FUTURE_CODE", "action": "x", "time_s": 0, "note": "n"}]
        report = build_report(findings, "Test Scenario")
        self.assertEqual(report["overall_score"], 100)


if __name__ == "__main__":
    unittest.main()
