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

from app.models.resuscitation import phase_at
from app.models.rules import DECISION_ACTION, known_actions_for_config
from app.models.scenario_config import (
    ARREST_MARKER_ACTION,
    POST_ROSC_ACTIONS,
    RESUSCITATION_ACTIONS,
    ROSC_MARKER_ACTION,
)

NOT_EVALUATED_NOTE = (
    "not evaluated - this action isn't recognized by the current scenario "
    "config, so no rule could check it"
)

RESUSCITATION_PHASE_NOTE = (
    "not evaluated - patient in cardiac arrest; only CPR, adrenaline and "
    "drug choice are checked in the resuscitation phase"
)
POST_ROSC_NOTE = (
    "not evaluated - after the return of spontaneous circulation only the "
    "post-resuscitation steps are checked"
)
CPR_WITHOUT_ARREST_NOTE = "not evaluated - CPR was logged, but the vitals show no cardiac arrest"

# Actions a rule checks after the ROSC (resuscitation.evaluate_post_rosc and the
# drug rules that apply again once there is a circulation)
POST_ROSC_CHECKED_ACTIONS = POST_ROSC_ACTIONS | RESUSCITATION_ACTIONS

# Rows in the annotated log that are not student actions (excluded from counts).
NON_ACTION_ROWS = {"patient_talk", ARREST_MARKER_ACTION, ROSC_MARKER_ACTION}


def _messages(findings: list[dict]) -> list[dict]:
    """A row's feedback as data: per finding its message id and values (the
    page writes the sentence from these, in German or English) plus the
    English note as a fallback for a finding without an id."""
    return [
        {"msg": f.get("msg"), "params": f.get("params", {}), "note": f["note"]} for f in findings
    ]


def _not_evaluated(msg: str, note: str) -> list[dict]:
    return [{"msg": msg, "params": {}, "note": note}]


def build_annotated_log(
    events: list[dict], findings: list[dict], config: dict, arrest: dict | None = None
) -> list[dict]:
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
        if f.get("on_marker"):
            continue  # about the arrest or the ROSC as a whole; shown on its marker row instead
        if f["time_s"] is None:
            unresolved_findings.append(f)
        else:
            findings_by_event.setdefault((f["action"], f["time_s"]), []).append(f)

    known_actions = known_actions_for_config(config)

    annotated = []
    for i, e in enumerate(events):
        if "executes_order_at" in e:
            # the NPC carrying out an order: judged on the order line above
            annotated.append({**e, "feedback": None, "feedback_code": None})
            continue
        key = (e["action"], e["time_s"])
        notes = list(findings_by_event.get(key, []))
        phase = phase_at(arrest, e["time_s"])
        if i == 0 and unresolved_findings:
            notes = list(unresolved_findings) + notes

        annotated_event = dict(e)
        if notes:
            annotated_event["feedback"] = "; ".join(n["note"] for n in notes)
            annotated_event["messages"] = _messages(notes)
            # if multiple findings landed on one event, lead with the most
            # severe code for anything that reads feedback_code programmatically
            severity_order = [
                "INCORRECT",
                "WRONG_DOSE",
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
        elif e["action"] == DECISION_ACTION:
            # the decision at the end: "korrekt" only where the scenario says
            # which decision is right (decision_check), otherwise only shown
            judged = e.get("judged")
            annotated_event["feedback"] = "korrekt" if judged else None
            annotated_event["feedback_code"] = "CORRECT_NO_ISSUE" if judged else None
        elif e.get("cancelled"):
            # the game cancelled it: not done, so not "korrekt" (Amelie Becker:
            # "abgebrochen"); a missing repeat is reported by its own rule
            annotated_event["feedback"] = None
            annotated_event["feedback_code"] = None
        elif (
            phase == "post_rosc"
            and e["status"] == "start"
            and e["action"] not in POST_ROSC_CHECKED_ACTIONS
        ):
            annotated_event["feedback"] = POST_ROSC_NOTE
            annotated_event["feedback_code"] = None
            annotated_event["messages"] = _not_evaluated("not_evaluated_post_rosc", POST_ROSC_NOTE)
        elif (
            phase == "arrest"
            and e["status"] == "start"
            and e["action"] not in RESUSCITATION_ACTIONS
        ):
            annotated_event["feedback"] = RESUSCITATION_PHASE_NOTE
            annotated_event["feedback_code"] = None
            annotated_event["messages"] = _not_evaluated(
                "not_evaluated_arrest", RESUSCITATION_PHASE_NOTE
            )
        elif (
            e["status"] == "start"
            and e["action"] == "cpr"
            and phase != "arrest"
        ):
            annotated_event["feedback"] = CPR_WITHOUT_ARREST_NOTE
            annotated_event["feedback_code"] = None
            annotated_event["messages"] = _not_evaluated(
                "not_evaluated_cpr", CPR_WITHOUT_ARREST_NOTE
            )
        elif e["status"] == "start" and (e["action"] in known_actions or phase == "post_rosc"):
            annotated_event["feedback"] = "korrekt"
            annotated_event["feedback_code"] = "CORRECT_NO_ISSUE"
        elif e["action"] not in known_actions:
            annotated_event["feedback"] = NOT_EVALUATED_NOTE
            annotated_event["feedback_code"] = None
            annotated_event["messages"] = _not_evaluated(
                "not_evaluated_unknown", NOT_EVALUATED_NOTE
            )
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
    feedback value, so they always sum exactly to total_actions. The Word
    report and the frontend's stat grid both leave out no_feedback, showing
    total_actions - no_feedback as their total.
    """
    action_rows = [e for e in annotated_log if e.get("action") not in NON_ACTION_ROWS]
    counts = {
        "total_actions": len(action_rows),
        "korrekt": 0,
        "flagged": 0,
        "not_evaluated": 0,
        "no_feedback": 0,
    }
    count_key = {
        "none": "no_feedback",
        "korrekt": "korrekt",
        "flagged": "flagged",
        "not_evaluated": "not_evaluated",
    }
    for e in action_rows:
        counts[count_key[feedback_category(e.get("feedback"))]] += 1
    return counts


def feedback_category(feedback: str | None) -> str:
    """The one place that sorts a row's feedback into a category. The counts
    above, the page (via each row's 'category' field) and the Word report all
    use it, so they can't disagree:

      'none'           no feedback (Stop/Cancel/Warning/Info with nothing flagged)
      'korrekt'        checked, no finding
      'not_evaluated'  no rule could or did check it
      'flagged'        at least one finding
    """
    if not feedback:
        return "none"
    if feedback == "korrekt":
        return "korrekt"
    if feedback.startswith("not evaluated"):
        return "not_evaluated"
    return "flagged"


def add_feedback_categories(annotated_log: list[dict]) -> list[dict]:
    """Give every row its 'category' (see feedback_category). Run last, once all
    rows (patient talk, arrest marker) are in."""
    return [{**e, "category": feedback_category(e.get("feedback"))} for e in annotated_log]


def add_abcde_steps(annotated_log: list[dict], abcde_map: dict) -> list[dict]:
    """Give every row its ABCDE 'step' (A-E) from the scenario's map, or None for
    actions the map has no letter for (patient talk, call_staff, ultrasound ...)."""
    return [{**e, "step": abcde_map.get(e.get("action"))} for e in annotated_log]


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

def _marker_row(action: str, time_s: int, action_raw: str, detail: str, notes: list[dict]) -> dict:
    return {
        "time_s": time_s,
        "actor": "System",
        "action": action,
        "action_raw": action_raw,
        "status": "",
        "detail": detail,
        "feedback": "; ".join(f["note"] for f in notes) or None,
        "feedback_code": "OMISSION" if notes else None,
        "messages": _messages(notes),
    }


def add_arrest_marker(
    annotated_log: list[dict], arrest: dict | None, findings: list[dict] | None = None
) -> list[dict]:
    """Insert a row at the time the patient went into cardiac arrest, and one at the
    return of spontaneous circulation if there was one. Findings about the arrest or
    the ROSC as a whole (a step that never happened, flagged on_marker) are shown as
    that marker row's feedback, since no real log line exists for them."""
    if not arrest:
        return annotated_log
    on_marker = [f for f in (findings or []) if f.get("on_marker")]
    markers = [
        _marker_row(
            ARREST_MARKER_ACTION,
            arrest["time_s"],
            "Cardiac arrest",
            f"Patient in cardiac arrest: {arrest['reason']}",
            [f for f in on_marker if f.get("marker", ARREST_MARKER_ACTION) == ARREST_MARKER_ACTION],
        )
    ]
    rosc = arrest.get("rosc")
    if rosc:
        markers.append(
            _marker_row(
                ROSC_MARKER_ACTION,
                rosc["time_s"],
                "ROSC",
                f"Return of spontaneous circulation: {rosc['reason']}",
                [f for f in on_marker if f.get("marker") == ROSC_MARKER_ACTION],
            )
        )
    merged = markers + annotated_log  # markers first, so they also sort before rows at the same second
    merged.sort(key=lambda e: e["time_s"])
    return merged
