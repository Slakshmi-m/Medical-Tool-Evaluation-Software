"""Tests for app.models.scoring: the ABCDE-grouped session score."""

import unittest

from app.models.scoring import (
    DEDUCTIONS,
    GROUPS,
    MAX_SCORE,
    ORDER_DEDUCTION_CAP,
    finding_group,
    score_findings,
)

ABCDE_MAP = {
    "address_patient": "A",
    "oxygen": "B",
    "ecg_3lead": "C",
    "gcs_check": "D",
    "ultrasound": None,
}
ARREST = {"time_s": 500}


def finding(code="INCORRECT", action="oxygen", time_s=100, **extra):
    return {"code": code, "action": action, "time_s": time_s, "note": "n", **extra}


class TestScore(unittest.TestCase):
    def test_no_findings_gives_full_marks_in_every_group(self):
        findings, score = score_findings([], ABCDE_MAP, None)
        self.assertEqual(findings, [])
        self.assertEqual(score["total"], MAX_SCORE)
        self.assertEqual(set(score["groups"]), set(GROUPS))
        self.assertTrue(all(g == {"deducted": 0, "findings": 0} for g in score["groups"].values()))

    def test_each_code_deducts_its_points(self):
        for code, points in DEDUCTIONS.items():
            with self.subTest(code=code):
                findings, score = score_findings([finding(code)], ABCDE_MAP, None)
                self.assertEqual(findings[0]["points"], points)
                self.assertEqual(score["total"], MAX_SCORE - points)

    def test_a_wrong_action_costs_most_and_an_unnecessary_one_least(self):
        self.assertEqual(max(DEDUCTIONS, key=DEDUCTIONS.get), "INCORRECT")
        self.assertEqual(min(DEDUCTIONS, key=DEDUCTIONS.get), "UNNECESSARY_OR_LOW_PRIORITY")

    def test_unknown_code_costs_nothing_but_is_still_listed(self):
        findings, score = score_findings([finding("SOME_FUTURE_CODE")], ABCDE_MAP, None)
        self.assertEqual(findings[0]["points"], 0)
        self.assertEqual(score["total"], MAX_SCORE)
        self.assertEqual(score["groups"]["B"]["findings"], 1)

    def test_score_never_goes_below_zero(self):
        _, score = score_findings([finding(time_s=i) for i in range(10)], ABCDE_MAP, None)
        self.assertEqual(score["total"], 0)

    def test_total_is_max_minus_every_group(self):
        many = [
            finding("INCORRECT", "oxygen"),
            finding("OMISSION", "address_patient", None),
            finding("CORRECT_BUT_MISORDERED", "ecg_3lead"),
            finding("UNNECESSARY_OR_LOW_PRIORITY", "ultrasound"),
        ]
        _, score = score_findings(many, ABCDE_MAP, None)
        self.assertEqual(
            score["total"], MAX_SCORE - sum(g["deducted"] for g in score["groups"].values())
        )
        self.assertEqual(score["groups"]["A"]["deducted"], DEDUCTIONS["OMISSION"])
        self.assertEqual(
            score["groups"]["other"]["deducted"], DEDUCTIONS["UNNECESSARY_OR_LOW_PRIORITY"]
        )

    def test_findings_keep_their_own_fields(self):
        original = finding(msg="abcde_order", params={"step": "C"})
        scored, _ = score_findings([original], ABCDE_MAP, None)
        self.assertEqual(scored[0]["msg"], "abcde_order")
        self.assertNotIn("group", original)  # the input is not changed


class TestFindingGroup(unittest.TestCase):
    def test_group_is_the_letter_of_the_finding_action(self):
        for action, letter in (
            ("address_patient", "A"),
            ("oxygen", "B"),
            ("ecg_3lead", "C"),
            ("gcs_check", "D"),
        ):
            with self.subTest(action=action):
                self.assertEqual(finding_group(finding(action=action), ABCDE_MAP, None), letter)

    def test_actions_without_a_letter_go_to_other(self):
        self.assertEqual(finding_group(finding(action="ultrasound"), ABCDE_MAP, None), "other")
        self.assertEqual(finding_group(finding(action="ketamine"), ABCDE_MAP, None), "other")

    def test_findings_from_the_arrest_on_belong_to_the_resuscitation(self):
        self.assertEqual(
            finding_group(finding(action="oxygen", time_s=500), ABCDE_MAP, ARREST), "resuscitation"
        )
        self.assertEqual(
            finding_group(finding(action="oxygen", time_s=499), ABCDE_MAP, ARREST), "B"
        )

    def test_marker_findings_belong_to_the_resuscitation(self):
        marker = finding("OMISSION", "cpr", time_s=None, on_marker=True)
        self.assertEqual(finding_group(marker, ABCDE_MAP, ARREST), "resuscitation")


class TestNoDeduction(unittest.TestCase):
    def test_a_note_is_listed_but_costs_nothing(self):
        findings, score = score_findings(
            [finding("CORRECT_BUT_MISORDERED", no_deduction=True), finding("INCORRECT")],
            ABCDE_MAP,
            None,
        )
        self.assertEqual([f["points"] for f in findings], [0, DEDUCTIONS["INCORRECT"]])
        self.assertEqual(score["groups"]["B"], {"deducted": DEDUCTIONS["INCORRECT"], "findings": 2})
        self.assertEqual(score["total"], MAX_SCORE - DEDUCTIONS["INCORRECT"])

    def test_the_abcde_order_costs_at_most_the_cap(self):
        order = [
            finding("CORRECT_BUT_MISORDERED", action="ecg_3lead", time_s=t, msg="order_before_b")
            for t in (10, 20, 30, 40, 50)
        ]
        findings, score = score_findings([*order, finding("INCORRECT")], ABCDE_MAP, None)
        self.assertEqual([f["points"] for f in findings], [5, 5, 5, 0, 0, DEDUCTIONS["INCORRECT"]])
        self.assertEqual(sum(f["points"] for f in findings[:5]), ORDER_DEDUCTION_CAP)
        self.assertEqual(score["total"], MAX_SCORE - ORDER_DEDUCTION_CAP - DEDUCTIONS["INCORRECT"])


if __name__ == "__main__":
    unittest.main()
