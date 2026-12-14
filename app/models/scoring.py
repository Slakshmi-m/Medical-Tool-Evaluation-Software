"""
The session score: 100 points minus a deduction for every finding, with each
finding filed under the ABCDE step it belongs to.

Why ABCDE: it is how Dr. Adams judges a session - "every right or wrong answer
you can find in this scheme" (docs/clinical_sources.md, R2). Why deductions:
every lost point belongs to exactly one finding the student can read, so the
score always explains itself and adds up (100 - the sum of all groups).

HYPOTHESIS: the points per finding code are a team proposal. Dr. Adams
confirmed the rules behind the findings, not these values. The order follows
the severity ranking the page already uses: a wrong action costs most, then a
missing or insufficient one, then one that came late or out of order, and a
merely unnecessary one least.

Not scored, on purpose: a step that was never examined at all. R2 says no step
may be skipped, but in his own annotations Dr. Adams flagged a missing
temperature check in one log and not in two others, so the page shows a
skipped step without deducting for it until he decides.

A finding with "no_deduction" is shown but costs nothing: a defensible order
(e.g. a pulse check before B is finished), a repeat of an order note already
counted once, a cancelled action never repeated (judged by its own rule), or a
rule the two annotators disagree on (a blood draw after the infusion).

HYPOTHESIS: the ABCDE order costs at most ORDER_DEDUCTION_CAP points per
session, as much as one wrong action. Both annotators comment on every action
out of order, but it is one habit, not one mistake per action; without a cap it
cost up to 40 points on the logs. Findings past the cap are still shown, at 0.
"""

DEDUCTIONS = {
    "INCORRECT": 15,
    "OMISSION": 10,
    "INSUFFICIENT": 10,
    "WRONG_DOSE": 5,
    "CORRECT_BUT_DELAYED": 5,
    "CORRECT_BUT_MISORDERED": 5,
    "UNNECESSARY_OR_LOW_PRIORITY": 3,
}

MAX_SCORE = 100

# The findings of the ABCDE-order rule (rules.rule2_abcde_ordering) and their cap
ORDER_MESSAGES = {"order_before_b", "order_b_late", "order_c_after_d"}
ORDER_DEDUCTION_CAP = 15

# The five steps, then the resuscitation phase (its own algorithm), then
# actions the scenario's ABCDE map has no letter for (e.g. ultrasound)
GROUPS = ("A", "B", "C", "D", "E", "resuscitation", "other")


def finding_group(finding: dict, abcde_map: dict, arrest: dict | None) -> str:
    in_arrest = arrest is not None and (
        finding.get("on_marker")
        or (finding.get("time_s") is not None and finding["time_s"] >= arrest["time_s"])
    )
    if in_arrest:
        return "resuscitation"
    return abcde_map.get(finding["action"]) or "other"


def score_findings(findings: list[dict], abcde_map: dict, arrest: dict | None):
    """Return (findings, score). Each finding comes back with its "group" and
    the "points" it cost; score is {"total", "max", "groups"}, where groups
    holds the points deducted and the findings counted per group."""
    scored = []
    groups = {g: {"deducted": 0, "findings": 0} for g in GROUPS}
    order_deducted = 0
    for f in findings:
        group = finding_group(f, abcde_map, arrest)
        points = 0 if f.get("no_deduction") else DEDUCTIONS.get(f["code"], 0)
        if f.get("msg") in ORDER_MESSAGES:
            points = min(points, ORDER_DEDUCTION_CAP - order_deducted)
            order_deducted += points
        scored.append({**f, "group": group, "points": points})
        groups[group]["deducted"] += points
        groups[group]["findings"] += 1
    total = max(0, MAX_SCORE - sum(g["deducted"] for g in groups.values()))
    return scored, {"total": total, "max": MAX_SCORE, "groups": groups}
