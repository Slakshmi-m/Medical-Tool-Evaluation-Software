"""
Per-action feedback annotator - the primary output the tool now produces.

Instead of leading with a point score, this walks every logged action and
attaches a feedback comment, the same way the instructors' own reference
files do it inline ("GCS | Start | gut, besser vorher Ansprache und
Ueberpruefung der Atmung", "Palpation | Start | Abdomen korrekt, besser
vorher..."). An action with no issue gets "korrekt" (matching the
instructors' own shorthand); a flagged action gets the specific rule
finding's note instead.

Scoring (scoring.py) still exists and still works - it's just not the
headline output right now, per direction that the point system is a later
addition, not what's needed for this pass.
"""

from app.models.rules import known_actions_for_config

NOT_EVALUATED_NOTE = (
    "not evaluated - this action isn't recognized by the current scenario "
    "config, so no rule could check it"
)


def build_annotated_log(events: list[dict], findings: list[dict], config: dict) -> list[dict]:
    """Returns a copy of `events`, each with a `feedback` field (string or
    None) and a `feedback_code` field (a findings code, "CORRECT_NO_ISSUE",
    or None for actions not evaluated at all).

    Matching a finding back to the specific event it's about: findings
    with a time_s are matched to the event sharing that exact (action,
    time_s) pair - real log timestamps are second-resolution and distinct
    entries essentially never collide on both action and time_s in the
    same session. Findings with time_s=None (an omission, e.g. Airway
    never logged) can't attach to a real event - these are bundled onto
    the FIRST event's feedback instead, mirroring how the instructors
    themselves note a missing prior step as a comment on the next action
    that *was* taken, rather than inventing a fake log line for it.
    """
    findings_by_event: dict[tuple, list[dict]] = {}
    unresolved_findings = []
    for f in findings:
        if f["time_s"] is None:
            unresolved_findings.append(f)
        else:
            findings_by_event.setdefault((f["action"], f["time_s"]), []).append(f)

    known_actions = known_actions_for_config(config)

    annotated = []
    for i, e in enumerate(events):
        key = (e["action"], e["time_s"])
        notes = list(findings_by_event.get(key, []))
        if i == 0 and unresolved_findings:
            notes = list(unresolved_findings) + notes

        annotated_event = dict(e)
        if notes:
            annotated_event["feedback"] = "; ".join(n["note"] for n in notes)
            # if multiple findings landed on one event, lead with the most
            # severe code for anything that reads feedback_code programmatically
            severity_order = [
                "INCORRECT",
                "OMISSION",
                "CORRECT_BUT_DELAYED",
                "CORRECT_BUT_MISORDERED",
                "UNNECESSARY_OR_LOW_PRIORITY",
                "INSUFFICIENT",
            ]
            codes_present = {n["code"] for n in notes}
            annotated_event["feedback_code"] = next(
                (c for c in severity_order if c in codes_present), notes[0]["code"]
            )
        elif e["status"] == "start" and e["action"] in known_actions:
            annotated_event["feedback"] = "korrekt"
            annotated_event["feedback_code"] = "CORRECT_NO_ISSUE"
        elif e["action"] not in known_actions:
            annotated_event["feedback"] = NOT_EVALUATED_NOTE
            annotated_event["feedback_code"] = None
        else:
            # a non-Start status (Stop/Cancel/Warning/Info) on a known
            # action with nothing flagged -- the instructors' own logs
            # leave these uncommented too, so no feedback is attached.
            annotated_event["feedback"] = None
            annotated_event["feedback_code"] = None
        annotated.append(annotated_event)

    return annotated


def render_annotated_text(annotated_events: list[dict], header: dict | None = None) -> str:
    """Render the annotated log back into the same '<time> | <elapsed> |
    <actor> | <action> | <status> | <detail><feedback>' line format as the
    instructors' own reference exports, so it can be eyeballed side by
    side against a real annotated sample. Feedback is appended directly
    after detail with no separator, exactly matching how "korrekt" appears
    glued onto the end of the detail text in the real annotated PDFs/DOCX.
    """
    lines = []
    if header:
        for key in (
            "Modul",
            "Patient",
            "Datum",
            "Start",
            "Ende",
            "Dauer",
            "Entscheidung",
            "NPC Team",
        ):
            if key in header:
                lines.append(f"{key}: {header[key]}")
        lines.append("")
        lines.append("Aktion Log:")

    for e in annotated_events:
        elapsed = f"{e['time_s'] // 60}:{e['time_s'] % 60:02d}"
        detail = e.get("detail", "") or ""
        feedback = e.get("feedback")
        combined_detail = detail
        if feedback:
            combined_detail = f"{detail} {feedback}".strip() if detail else feedback
        status_display = e["status"].capitalize()
        lines.append(
            f"{elapsed} | {e['actor']} | {e['action_raw']} | {status_display} | {combined_detail}"
        )
    return "\n".join(lines)


def summarize_annotated_log(annotated_log: list[dict]) -> dict:
    """Counts for the summary panel, over action rows only (Patient Talk
    rows added by merge_patient_talk_log() aren't actions and are left
    out). The four categories are mutually exclusive and cover every
    feedback value, so they always sum exactly to total_actions. Mirrors
    the frontend's stat grid so the Word report shows the same numbers.
    """
    action_rows = [e for e in annotated_log if e.get("action") != "patient_talk"]
    counts = {
        "total_actions": len(action_rows),
        "korrekt": 0,
        "flagged": 0,
        "not_evaluated": 0,
        "no_feedback": 0,
    }
    for e in action_rows:
        feedback = e.get("feedback")
        if not feedback:
            counts["no_feedback"] += 1  # Stop/Cancel/Warning/Info with nothing flagged
        elif feedback == "korrekt":
            counts["korrekt"] += 1
        elif feedback.startswith("not evaluated"):
            counts["not_evaluated"] += 1
        else:
            counts["flagged"] += 1
    return counts


## To merge the Patient Talk Log into the annotated log ##
def merge_patient_talk_log(
    annotated_log: list[dict], patient_talk_log: list[dict] | None
) -> list[dict]:
    """Interleave Patient Talk Log entries into the annotated log by
    timestamp, if a Patient Talk Log is available. Each entry becomes a
    row with the same field shape as a regular annotated event, so both
    render_annotated_text() and the frontend's table rendering handle it
    with no changes: Actor 'Patient', Action 'Talking', the dialogue as
    detail, and status/feedback left blank since there's nothing to
    evaluate about what the patient said.
    """
    if not patient_talk_log:
        return annotated_log

    talk_rows = [
        {
            "time_s": entry["time_s"],
            "actor": "Patient",
            "action": "patient_talk",
            "action_raw": "Talking",
            "status": "",
            "detail": entry["text"],
            "feedback": None,
            "feedback_code": None,
        }
        for entry in patient_talk_log
    ]
    merged = annotated_log + talk_rows
    merged.sort(key=lambda e: e["time_s"])
    return merged
