"""
Stage 6: score & report generator. Aggregates findings into sub-scores +
an overall score, and renders feedback lines directly from reason codes --
templated, not free-generated.

Deduction weights are a first-pass guess -- the professor has confirmed
the RULE LOGIC behind most findings (Q1-Q5), but not these specific point
values. Worth flagging as still-adjustable if scoring precision matters
for grading, as opposed to just correctly identifying issues.
"""

DEDUCTIONS = {
    "OMISSION": 10,
    "CORRECT_BUT_MISORDERED": 5,
    "CORRECT_BUT_DELAYED": 5,
    "UNNECESSARY_OR_LOW_PRIORITY": 3,
    "INCORRECT": 15,
    "INSUFFICIENT": 10,  # kept for compatibility; rule_low_bg_route now emits
    # INCORRECT/OMISSION directly per the professor's Q2 answer
    "WRONG_DOSE": 5,
}

SUBSCORE_BUCKETS = {
    "completeness": {"OMISSION"},
    "sequence": {"CORRECT_BUT_MISORDERED"},
    "timing": {"CORRECT_BUT_DELAYED"},
    "safety": {"INCORRECT", "UNNECESSARY_OR_LOW_PRIORITY","WRONG_DOSE"},
}

FEEDBACK_TEMPLATES = {
    "OMISSION": "Expected action '{action}' was never performed.",
    "CORRECT_BUT_MISORDERED": "{note}",
    "CORRECT_BUT_DELAYED": "{note}",
    "UNNECESSARY_OR_LOW_PRIORITY": "'{action}' was not necessary here: {note}",
    "INCORRECT": "'{action}' was incorrect: {note}",
    "INSUFFICIENT": "'{action}' may not have been sufficient: {note} (unconfirmed rule, see open questions)",
}


def build_report(
    findings: list[dict], scenario_display_name: str, unmapped_actions: list[dict] | None = None
) -> dict:
    overall = 100
    subscores = {k: 100 for k in SUBSCORE_BUCKETS}

    for f in findings:
        code = f["code"]
        overall -= DEDUCTIONS.get(code, 0)
        for bucket, codes in SUBSCORE_BUCKETS.items():
            if code in codes:
                subscores[bucket] = max(0, subscores[bucket] - DEDUCTIONS.get(code, 0))

    overall = max(0, min(100, overall))

    feedback_lines = []
    for f in findings:
        template = "{note}" if f.get("on_marker") else FEEDBACK_TEMPLATES.get(f["code"], "{note}")
        line = template.format(action=f["action"], note=f.get("note", ""))
        prefix = f"({_fmt_time(f['time_s'])}) " if f["time_s"] is not None else ""
        tag = " [unconfirmed]" if f.get("low_confidence") else ""
        feedback_lines.append(f"{prefix}{line}{tag}")

    unmapped_actions = unmapped_actions or []
    report = {
        "scenario": scenario_display_name,
        "overall_score": overall,
        "subscores": subscores,
        "findings_count": len(findings),
        "findings": findings,
        "feedback": feedback_lines,
        "unmapped_actions": unmapped_actions,
    }
    if unmapped_actions:
        actions_list = ", ".join(f"'{a['action_raw']}'" for a in unmapped_actions)
        report["warning"] = (
            f"{len(unmapped_actions)} action(s) in this log were not recognized by the "
            f"scenario config and were SKIPPED by every rule (not scored, not flagged): "
            f"{actions_list}. The score above is NOT reliable until these are resolved."
        )
    return report


def _fmt_time(t):
    if t is None:
        return "?"
    return f"{t // 60}:{t % 60:02d}"
