"""
Rule engine:

    CORRECT_NO_ISSUE, CORRECT_BUT_MISORDERED, CORRECT_BUT_DELAYED,
    UNNECESSARY_OR_LOW_PRIORITY, INSUFFICIENT, INCORRECT, OMISSION
"""

import re

from app.models.resuscitation import detect_arrest, evaluate_resuscitation
from app.models.scenario_config import (
    ALLOWED_AT_START,
    B_ASSESSMENT,
    ORDERED_ASSESSMENTS,
    ORDERED_TREATMENTS,
    OXYGEN_FLOW_THRESHOLD_LMIN,
    PATIENT_TALK_EXEMPTION_WINDOW_S,
    RESUSCITATION_ACTIONS,
    VITAL_RESPONSE_WINDOW_BY_SEVERITY,
    VITAL_THRESHOLDS,
)

GLUCOSE_PERCENT_RE = re.compile(r"glukose\w*\s+(\d+(?:[.,]\d+)?)\s*%", re.IGNORECASE)

# The line the controller adds for "Entscheidung: ..." in the log header.
DECISION_ACTION = "decision"
# Organising steps, not measures: a cancelled one is not reported as missing.
NOT_A_MEASURE = {"call_staff", "equipment_fetch", "leave_room", "patient_talk", DECISION_ACTION}


def _fmt_time(t):
    if t is None:
        return "?"
    return f"{t // 60}:{t % 60:02d}"


def _patient_already_talking(events: list[dict], patient_talk_log: list[dict]) -> bool:
    """R1a: the patient is already talking when the student starts, which
    proves a patent airway and that breathing is possible. 'Already
    talking' is approximated as: the earliest Patient Talk Log entry occurs
    at or before the first logged action's time plus a grace window
    (PATIENT_TALK_EXEMPTION_WINDOW_S) - a team assumption, not a cutoff
    from Dr. Adams.
    """
    if not patient_talk_log or not events:
        return False
    first_action_time = events[0]["time_s"]
    earliest_talk_time = patient_talk_log[0]["time_s"]
    return earliest_talk_time <= first_action_time + PATIENT_TALK_EXEMPTION_WINDOW_S


def rule1_expected_first_actions(
    events: list[dict], config: dict, patient_talk_log: list[dict] | None = None
) -> list[dict]:
    """R1, refined by R1a: the breathing check comes before the assessment
    of B to E. expected_first_actions is an "any of" group (addressing the
    patient or checking breathing).

    - Only clinical assessment counts as coming before it: actions the
      scenario maps to B-E. Logistics such as fetching the emergency kit,
      calling staff or undressing have no letter and do not count.
    - Late: CORRECT_BUT_MISORDERED, a note.
    - Never done: OMISSION, unless the patient was already talking. Speech
      proves a patent airway and that breathing is possible, so a missing
      check is then only a note. Dr. Adams on the healthy log, 1:19:
      "Atmung überprüfen sinnvoll zu Beginn, Einschränkung: Pat hat bereits
      am Anfang gesprochen, atmen ist daher möglich, der Vollständigkeit
      halber ist das hier aber korrekt".
    """
    findings = []
    expected_group = config.get("expected_first_actions", [])
    if not expected_group:
        return findings

    talking = _patient_already_talking(events, patient_talk_log or [])
    abcde_map = config.get("abcde_map", {})
    first_check = next((e for e in events if e["action"] in expected_group), None)
    first_assessment = next(
        (e for e in events if abcde_map.get(e["action"]) not in (None, "A")), None
    )

    if first_check is None:
        if talking:
            findings.append(
                {
                    "action": expected_group[0],
                    "time_s": None,
                    "code": "CORRECT_BUT_MISORDERED",
                    "msg": "first_action_missing_talking",
                    "params": {"expected": list(expected_group)},
                    "note": f"none of {expected_group} was logged; the patient had already spoken, "
                    "so breathing was possible, but for completeness the check belongs at the start",
                }
            )
        else:
            findings.append(
                {
                    "action": expected_group[0],
                    "time_s": None,
                    "code": "OMISSION",
                    "msg": "first_action_missing",
                    "params": {"expected": list(expected_group)},
                    "note": f"expected one of {expected_group} early in the session, but none were ever logged",
                }
            )
    elif first_assessment is not None and first_assessment["time_s"] < first_check["time_s"]:
        before_step = abcde_map[first_assessment["action"]]
        findings.append(
            {
                "action": first_check["action"],
                "time_s": first_check["time_s"],
                "code": "CORRECT_BUT_MISORDERED",
                "msg": "first_action_late",
                "params": {
                    "action": first_check["action"],
                    "time_s": first_check["time_s"],
                    "before": first_assessment["action"],
                    "before_step": before_step,
                    "talking": talking,
                },
                "note": f"'{first_check['action']}' came at {_fmt_time(first_check['time_s'])}, after "
                f"'{first_assessment['action']}' ({before_step}); it belongs before the assessment "
                "of B to E",
            }
        )
    return findings


def _done(e: dict) -> bool:
    """A Start row that really happened: not stopped by the game ("Abbrechen")
    and not only a preparation ("(Vorbereiten) ...")."""
    return e["status"] == "start" and not e.get("cancelled") and not _is_prepare_row(e)


def _misordered(e: dict, letter: str, msg: str, params: dict, note: str, deduct: bool) -> dict:
    finding = {
        "action": e["action"],
        "time_s": e["time_s"],
        "code": "CORRECT_BUT_MISORDERED",
        "msg": msg,
        "params": {"action": e["action"], "step": letter, "time_s": e["time_s"], **params},
        "note": note,
    }
    if not deduct:
        finding["no_deduction"] = True
    return finding


def rule2_abcde_ordering(events: list[dict], config: dict) -> list[dict]:
    """R2: the ABCDE order, judged by phase, as both annotators do it.

    The B assessment (B_ASSESSMENT: chest palpation, lung auscultation, pulse
    oximetry) is finished once the last of these that the student did at all was
    done. Then:

    1. Every C, D or E action (ORDERED_ASSESSMENTS, ORDERED_TREATMENTS) started
       before B was finished: "order_before_b". Pulse and capillary refill may
       come at the start (ALLOWED_AT_START): a note without points.
    2. A B item done only after such an action: "order_b_late", the same mistake
       seen from the other side, so a note without points.
    3. A C examination done for the first time only after the student had moved
       on to D or E (after B was finished): "order_c_after_d".

    Each action costs points for its order at most once; repeats are notes. An
    attempt the game cancelled still counts here: its place in the scheme was
    still chosen (Becker comments on such attempts too).
    """
    abcde_map = config.get("abcde_map", {})
    starts = [e for e in events if e["status"] == "start" and abcde_map.get(e["action"])]

    b_done: dict[str, int] = {}
    for e in starts:
        if e["action"] in B_ASSESSMENT and abcde_map[e["action"]] == "B" and _done(e):
            b_done.setdefault(e["action"], e["time_s"])
    b_finished = max(b_done.values(), default=None)

    findings = []
    deducted: set[str] = set()
    first_premature = None
    if b_finished is not None:
        for e in starts:
            letter = abcde_map[e["action"]]
            checked = ORDERED_ASSESSMENTS | ORDERED_TREATMENTS
            if letter not in ("C", "D", "E") or e["action"] not in checked:
                continue
            if e["time_s"] >= b_finished:
                continue
            missing = [b for b in B_ASSESSMENT if b in b_done and b_done[b] > e["time_s"]]
            allowed = e["action"] in ALLOWED_AT_START
            deduct = not allowed and e["action"] not in deducted
            if not allowed:
                deducted.add(e["action"])
                first_premature = first_premature or e
            findings.append(
                _misordered(
                    e,
                    letter,
                    "order_before_b",
                    {"missing": missing, "allowed_at_start": allowed},
                    f"'{e['action']}' ({letter}) at {_fmt_time(e['time_s'])} came before the B "
                    f"assessment was finished (still open: {missing})"
                    + ("; acceptable at the start" if allowed else ""),
                    deduct,
                )
            )
    if first_premature is not None:
        for action, time_s in b_done.items():
            if time_s > first_premature["time_s"]:
                e = next(x for x in starts if x["action"] == action and x["time_s"] == time_s)
                findings.append(
                    _misordered(
                        e,
                        "B",
                        "order_b_late",
                        {
                            "after": first_premature["action"],
                            "after_step": abcde_map[first_premature["action"]],
                        },
                        f"'{action}' (B) only at {_fmt_time(time_s)}, after "
                        f"'{first_premature['action']}' had already been started",
                        False,
                    )
                )

    moved_on = next(
        (
            e
            for e in starts
            if abcde_map[e["action"]] in ("D", "E")
            and e["action"] in ORDERED_ASSESSMENTS
            and (b_finished is None or e["time_s"] >= b_finished)
        ),
        None,
    )
    if moved_on is not None:
        first_done: dict[str, dict] = {}
        for e in starts:
            if _done(e):
                first_done.setdefault(e["action"], e)
        for action, e in first_done.items():
            if (
                abcde_map[action] == "C"
                and action in ORDERED_ASSESSMENTS
                and e["time_s"] > moved_on["time_s"]
            ):
                findings.append(
                    _misordered(
                        e,
                        "C",
                        "order_c_after_d",
                        {"after": moved_on["action"], "after_step": abcde_map[moved_on["action"]]},
                        f"'{action}' (C) only at {_fmt_time(e['time_s'])}, after "
                        f"'{moved_on['action']}' ({abcde_map[moved_on['action']]}) had begun",
                        action not in deducted,
                    )
                )
                deducted.add(action)
    return findings


def rule3_contraindication(events: list[dict], config: dict) -> list[dict]:
    """Contraindicated / low-value action check."""
    findings = []
    contraindicated = config.get("contraindicated_actions", {})
    low_value = config.get("low_value_actions", {})
    seen = set()
    for e in events:
        if e["action"] in contraindicated and e["action"] not in seen:
            findings.append(
                {
                    "action": e["action"],
                    "time_s": e["time_s"],
                    "code": "INCORRECT",
                    "msg": f"contraindicated.{e['action']}",  # text per action, from the config
                    "params": {},
                    "note": contraindicated[e["action"]],
                }
            )
            seen.add(e["action"])
        elif e["action"] in low_value and e["action"] not in seen:
            findings.append(
                {
                    "action": e["action"],
                    "time_s": e["time_s"],
                    "code": "UNNECESSARY_OR_LOW_PRIORITY",
                    "msg": f"low_value.{e['action']}",  # text per action, from the config
                    "params": {},
                    "note": low_value[e["action"]],
                }
            )
            seen.add(e["action"])
    return findings


def rule4_vital_response(
    events: list[dict], config: dict, vital_log: list[dict] | None = None
) -> list[dict]:
    """Q5: judge timing against the Vital Log, not a fixed number. For each
    vital this scenario's config maps to an expected response
    (vital_action_map), find the first reading where that vital crosses
    into 'abnormal' territory (VITAL_THRESHOLDS), then check whether one
    of the mapped actions occurred within a severity-scaled window after
    that. Three outcomes per (vital, first-abnormal-reading): responded in
    time (no finding), responded late (CORRECT_BUT_DELAYED), or never
    responded before the session ended (OMISSION).

    Only a treatment that was given counts as the response: not one the game
    cancelled ("Sauerstoffgabe | Abbrechen | Gegenstand nicht vorhanden" leaves
    the patient without oxygen) and not one that was only prepared. A scenario
    can require a word in the detail (vital_response_requires_detail: in
    hypoglycaemia only an infusion with glucose treats the cause).

    One finding per expected treatment, not per vital: when SpO2 and the
    respiratory rate both call for oxygen and oxygen is missing, that is one
    mistake (one deduction), and the finding lists both vitals. Its delay counts
    from the earliest of them. Different treatments stay separate findings.
    """
    findings = []
    missed: dict[str, dict] = {}  # first expected action -> merged OMISSION
    late: dict[str, dict] = {}  # the late action -> merged CORRECT_BUT_DELAYED
    vital_action_map = config.get("vital_action_map", {})
    if not vital_action_map or not vital_log:
        return findings

    severity = config.get("severity_level", 2)
    window_s = VITAL_RESPONSE_WINDOW_BY_SEVERITY.get(severity, 90)
    required_detail = config.get("vital_response_requires_detail", {})

    action_first_time = {}
    for e in events:
        keyword = required_detail.get(e["action"])
        if keyword and keyword not in (e.get("detail") or "").lower():
            continue
        if _done(e) and e["action"] not in action_first_time:
            action_first_time[e["action"]] = e["time_s"]

    for vital, expected_actions in vital_action_map.items():
        thresholds = VITAL_THRESHOLDS.get(vital)
        if not thresholds or not expected_actions:
            continue

        first_abnormal_time = None
        severity_label = None
        for reading in vital_log:
            value = reading.get(vital)
            if value is None:
                continue
            is_critical_low = "critical_low" in thresholds and value < thresholds["critical_low"]
            is_abnormal_low = "abnormal_low" in thresholds and value < thresholds["abnormal_low"]
            is_critical_high = "critical_high" in thresholds and value > thresholds["critical_high"]
            is_abnormal_high = "abnormal_high" in thresholds and value > thresholds["abnormal_high"]
            if is_critical_low or is_critical_high:
                first_abnormal_time = reading["time_s"]
                severity_label = "critically abnormal"
                break
            if (is_abnormal_low or is_abnormal_high) and first_abnormal_time is None:
                first_abnormal_time = reading["time_s"]
                severity_label = "abnormal"
                # keep scanning in case it goes critical shortly after --
                # critical takes priority as the trigger point.

        if first_abnormal_time is None:
            continue  # this vital stayed in range all session -- nothing to check

        response_time = None
        response_action = None
        for action in expected_actions:
            t = action_first_time.get(action)
            if t is not None and (response_time is None or t < response_time):
                response_time = t
                response_action = action

        critical = severity_label == "critically abnormal"
        if response_time is None:
            merged = missed.setdefault(
                expected_actions[0],
                {"vitals": [], "critical": False, "since_s": first_abnormal_time, "expected": []},
            )
            merged["expected"] += [a for a in expected_actions if a not in merged["expected"]]
        elif response_time < first_abnormal_time:
            continue  # given proactively before the vital even turned abnormal -- fine
        elif response_time - first_abnormal_time > window_s:
            merged = late.setdefault(
                response_action,
                {"vitals": [], "critical": False, "since_s": first_abnormal_time},
            )
            merged["time_s"] = response_time
        else:
            continue  # responded within the window -- no finding
        merged["vitals"].append(vital)
        merged["critical"] = merged["critical"] or critical
        merged["since_s"] = min(merged["since_s"], first_abnormal_time)

    for action, m in missed.items():
        state = "critically abnormal" if m["critical"] else "abnormal"
        findings.append(
            {
                "action": action,
                "time_s": m["since_s"],
                "code": "OMISSION",
                "msg": "vital_not_treated",
                "params": m,
                "note": f"{', '.join(m['vitals'])} became {state} at {_fmt_time(m['since_s'])} "
                f"but none of {m['expected']} were given during the session",
            }
        )
    for action, m in late.items():
        state = "critically abnormal" if m["critical"] else "abnormal"
        delay_s = m["time_s"] - m["since_s"]
        findings.append(
            {
                "action": action,
                "time_s": m["time_s"],
                "code": "CORRECT_BUT_DELAYED",
                "msg": "vital_treated_late",
                "params": {
                    **m,
                    "action": action,
                    "delay_s": delay_s,
                    "window_s": window_s,
                    "severity": severity,
                },
                "note": f"{', '.join(m['vitals'])} became {state} at {_fmt_time(m['since_s'])}; "
                f"'{action}' didn't follow until {_fmt_time(m['time_s'])} "
                f"({delay_s}s later, expected within ~{window_s}s "
                f"for a severity {severity} scenario)",
            }
        )
    return findings


def special_rules(events: list[dict], config: dict) -> list[dict]:
    """Scenario-specific one-off checks that don't fit the generic rules
    (e.g. 'ultrasound only after physical exam')."""
    findings = []
    first_time = {}
    first_index = {}
    for i, e in enumerate(events):
        if e["action"] not in first_index:
            first_index[e["action"]] = i
            first_time[e["action"]] = e["time_s"]

    for rule in config.get("special_rules", []):
        if rule["type"] == "must_follow_any":
            action = rule["action"]
            after = rule["after"]
            if action not in first_index:
                continue
            earliest_after_index = min(
                (first_index[a] for a in after if a in first_index), default=None
            )
            if earliest_after_index is None:
                continue
            if first_index[action] < earliest_after_index:
                findings.append(
                    {
                        "action": action,
                        "time_s": first_time[action],
                        "code": "CORRECT_BUT_MISORDERED",
                        "msg": rule.get("msg", "must_follow"),
                        "params": {"action": action, "after": list(after)},
                        "note": f"'{action}' occurred before any of {after}; expected to follow them",
                    }
                )
        elif rule["type"] == "must_precede_given":
            findings += _must_precede_given(events, rule)
    return findings


def _must_precede_given(events: list[dict], rule: dict) -> list[dict]:
    """Each of rule["actions"] belongs before rule["before"] was first given
    (e.g. blood for the lab before the infusion dilutes it). Flags the first
    occurrence of each action that came only after it; the rule costs points
    once, a second flagged action is a note. With rule["deduct"] False every
    finding is a note without points."""
    given = next((e for e in events if e["action"] == rule["before"] and _done(e)), None)
    if given is None:
        return []
    firsts = [
        next((e for e in events if e["action"] == action and e["status"] == "start"), None)
        for action in rule["actions"]
    ]
    late = sorted(
        (e for e in firsts if e is not None and e["time_s"] > given["time_s"]),
        key=lambda e: e["time_s"],
    )
    findings = []
    for first in late:  # in time order, so the earliest one costs the points
        action = first["action"]
        finding = {
            "action": action,
            "time_s": first["time_s"],
            "code": "CORRECT_BUT_MISORDERED",
            "msg": rule["msg"],
            "params": {"action": action, "before": rule["before"], "before_s": given["time_s"]},
            "note": f"'{action}' came after '{rule['before']}' had started at "
            f"{_fmt_time(given['time_s'])}; it belongs before it",
        }
        if findings or not rule.get("deduct", True):
            finding["no_deduction"] = True
        findings.append(finding)
    return findings


def _low_bg_trigger(events: list[dict], spec: dict) -> tuple[float, int] | None:
    """(value, time) of the first blood glucose reading, if it is critically low."""
    reading = next(
        (e for e in events if e["action"] == spec["trigger_action"] and "result_bz_mgdl" in e),
        None,
    )
    if reading is None or reading["result_bz_mgdl"] >= spec["trigger_below"]:
        return None
    return reading["result_bz_mgdl"], reading["time_s"]


def _has_glucose(e: dict, spec: dict) -> bool:
    keyword = spec.get("correct_route_requires_detail_keyword")
    return not keyword or keyword.lower() in (e.get("detail") or "").lower()


def _gcs_at(time_s: int, events: list[dict], vital_log: list[dict] | None) -> int | None:
    """The GCS at a moment: the last Vital Log reading at or before it, else the
    last GCS result logged by the student; None if neither is known."""
    reading = _latest_reading_before(vital_log, time_s)
    if reading is not None and reading.get("GCS") is not None:
        return reading["GCS"]
    logged = [e for e in events if "result_gcs" in e and e["time_s"] <= time_s]
    return logged[-1]["result_gcs"] if logged else None


def rule_low_bg_route(
    events: list[dict], config: dict, vital_log: list[dict] | None = None
) -> list[dict]:
    """R12: at a critically low blood glucose, oral glucose (juice, dextrose) is
    INCORRECT while the patient is not fully awake (GCS below
    wrong_route_below_gcs): swallowing and protective reflexes are not safe, IV
    glucose is expected. Once the GCS is back to 15, oral glucose is fine (Dr.
    Adams). One finding, on the first such attempt: the same mistake is not
    counted again on every later line. No finding if a glucose infusion was given.
    OMISSION if no glucose was given at all.

    "Traubenzucker" and "Saft" resolve to their own action codes
    (dextrose_tablets / juice) via ACTION_ALIASES, so the action code is matched.
    """
    spec = config.get("low_bg_route_check")
    trigger = _low_bg_trigger(events, spec) if spec else None
    if trigger is None:
        return []
    bz, trigger_time = trigger
    after = [e for e in events if e["time_s"] >= trigger_time and e["status"] == "start"]
    # IV glucose: a glucose infusion, or glucose given as a drug ("Medikament: Glukose")
    iv_glucose = [
        e
        for e in after
        if e["action"] == spec["action"]
        or (e["action"] in spec["correct_route_actions"] and _has_glucose(e, spec))
    ]
    oral = [e for e in after if e["action"] in spec["wrong_route_actions"]]

    if not any(_done(e) for e in iv_glucose + oral):
        return [
            {
                "action": spec["action"],
                "time_s": trigger_time,
                "code": "OMISSION",
                "msg": "glucose_not_given",
                "params": {"bz": bz},
                "note": f"BZ={bz}mg/dl is critically low but no glucose was administered "
                "by any route afterward",
            }
        ]
    if any(_done(e) for e in iv_glucose):
        return []
    below_gcs = spec.get("wrong_route_below_gcs")
    for e in oral:
        gcs = _gcs_at(e["time_s"], events, vital_log)
        if below_gcs is not None and gcs is not None and gcs >= below_gcs:
            continue  # awake: oral glucose is fine
        return [
            {
                "action": e["action"],
                "time_s": e["time_s"],
                "code": "INCORRECT",
                "msg": "oral_glucose_insufficient",
                "params": {"bz": bz, "time_s": trigger_time, "gcs": gcs},
                "note": f"{spec['note']} (BZ={bz}mg/dl at {_fmt_time(trigger_time)}, GCS {gcs})",
            }
        ]
    return []


def rule_infusion_before_glucose(events: list[dict], config: dict) -> list[dict]:
    """Hypoglycaemia: once a critically low blood glucose is known, an infusion
    without glucose (e.g. Vollelektrolytlösung) before any glucose was given is the
    wrong solution, and it delays the treatment of the cause (Amelie Becker,
    Hypoglykämie 1, 6:00: "Falsche Infusionslösung ausgewählt: korrekt wäre in
    diesem Fall G20%- oder G40%-Infusionslösung"). Flags the first such infusion,
    prepared or given."""
    spec = config.get("low_bg_route_check")
    trigger = _low_bg_trigger(events, spec) if spec else None
    if trigger is None:
        return []
    bz, trigger_time = trigger
    glucose_actions = set(spec["wrong_route_actions"]) | {spec["action"]}
    for e in events:
        if e["time_s"] < trigger_time or e["status"] != "start":
            continue
        is_glucose = e["action"] in glucose_actions or (
            e["action"] in spec["correct_route_actions"] and _has_glucose(e, spec)
        )
        if is_glucose and _done(e):
            return []  # glucose came first
        if e["action"] in spec["correct_route_actions"] and not is_glucose:
            return [
                {
                    "action": e["action"],
                    "time_s": e["time_s"],
                    "code": "INCORRECT",
                    "msg": "infusion_before_glucose",
                    "params": {"bz": bz, "time_s": trigger_time},
                    "note": f"an infusion without glucose was started at a blood glucose of "
                    f"{bz}mg/dl; the cause is treated with glucose (G20 or G40 IV)",
                }
            ]
    return []


def rule_bz_recheck(events: list[dict], config: dict) -> list[dict]:
    """R13: after glucose was given, the blood glucose is measured again to see
    whether the treatment worked (Dr. Adams agreed on 21 Sep; Amelie Becker,
    Hypoglykämie 2: "Fehlend: erneute Blutzuckermessungen zur Kontrolle eines
    möglichen Therapieerfolgs nach Glukosegabe"). OMISSION on the glucose line."""
    spec = config.get("low_bg_route_check")
    if not config.get("bz_recheck_after_glucose") or not spec:
        return []
    glucose = next(
        (
            e
            for e in events
            if _done(e)
            and (
                e["action"] in set(spec["wrong_route_actions"]) | {spec["action"]}
                or (e["action"] in spec["correct_route_actions"] and _has_glucose(e, spec))
            )
        ),
        None,
    )
    if glucose is None:
        return []
    measured_again = any(
        e["action"] == spec["trigger_action"]
        and e["time_s"] > glucose["time_s"]
        and ("result_bz_mgdl" in e or _done(e))
        for e in events
    )
    if measured_again:
        return []
    return [
        {
            "action": glucose["action"],
            "time_s": glucose["time_s"],
            "code": "OMISSION",
            "msg": "bz_recheck_missing",
            "params": {"time_s": glucose["time_s"]},
            "note": "the blood glucose was not measured again after the glucose was given",
        }
    ]


def _reading_is_critical(reading: dict) -> bool:
    """True if any vital in this single Vital Log row has crossed into
    'critical' territory (not just 'abnormal') per VITAL_THRESHOLDS."""
    for vital, value in reading.items():
        if vital == "time_s" or value is None:
            continue
        thresholds = VITAL_THRESHOLDS.get(vital)
        if not thresholds:
            continue
        if "critical_low" in thresholds and value < thresholds["critical_low"]:
            return True
        if "critical_high" in thresholds and value > thresholds["critical_high"]:
            return True
    return False


def rule_oxygen_flow_adequacy(
    events: list[dict], vital_log: list[dict] | None, config: dict
) -> list[dict]:
    """New rule, surfaced by a real annotated log: for a critically
    unstable patient, oxygen flow should be set above
    OXYGEN_FLOW_THRESHOLD_LMIN via mask - a token flow rate isn't enough
    even though giving oxygen at all is the right call. Only checked once
    the Vital Log shows a CRITICAL (not merely abnormal) reading at or
    before the oxygen action; a low flow rate on an otherwise-stable
    patient isn't flagged, since there's no instructor evidence that's
    wrong for a less urgent case.
    """
    findings = []
    if not vital_log:
        return findings
    for e in events:
        if e["action"] != "oxygen" or "result_oxygen_flow_lmin" not in e or e.get("cancelled"):
            continue
        patient_critical = any(
            r["time_s"] <= e["time_s"] and _reading_is_critical(r) for r in vital_log
        )
        if patient_critical and e["result_oxygen_flow_lmin"] < OXYGEN_FLOW_THRESHOLD_LMIN:
            findings.append(
                {
                    "action": "oxygen",
                    "time_s": e["time_s"],
                    "code": "INSUFFICIENT",
                    "msg": "oxygen_flow_low",
                    "params": {
                        "flow": e["result_oxygen_flow_lmin"],
                        "minimum": OXYGEN_FLOW_THRESHOLD_LMIN,
                    },
                    "note": f"oxygen flow set to {e['result_oxygen_flow_lmin']}L/min, but a critically "
                    f"unstable patient should receive >{OXYGEN_FLOW_THRESHOLD_LMIN}L/min via mask",
                }
            )
    return findings


def _is_prepare_row(e: dict) -> bool:
    return "(vorbereiten)" in (e.get("detail") or "").lower()


def _latest_reading_before(vital_log: list[dict] | None, time_s: int) -> dict | None:
    readings = [r for r in (vital_log or []) if r["time_s"] <= time_s]
    return max(readings, key=lambda r: r["time_s"]) if readings else None


def rule_oxygen_indication(
    events: list[dict], vital_log: list[dict] | None, config: dict
) -> list[dict]:
    """Oxygen given while SpO2 is above the scenario's limit is wrong (Dr.
    Adams for the acute coronary syndrome: no oxygen above 90 %). Judged on
    the first oxygen row, against the last Vital Log reading before it; with no
    reading before it nothing is flagged."""
    limit = config.get("oxygen_not_indicated_above_spo2")
    if limit is None:
        return []
    first = next((e for e in events if e["action"] == "oxygen" and _done(e)), None)
    if first is None:
        return []
    reading = _latest_reading_before(vital_log, first["time_s"])
    if reading is None or reading.get("OXY") is None or reading["OXY"] <= limit:
        return []
    return [
        {
            "action": "oxygen",
            "time_s": first["time_s"],
            "code": "INCORRECT",
            "msg": "oxygen_not_indicated",
            "params": {"spo2": reading["OXY"], "limit": limit},
            "note": f"oxygen was given at SpO2 {reading['OXY']} %, but it should not be given "
            f"above {limit} % in this scenario",
        }
    ]


def rule_max_dose(events: list[dict], config: dict) -> list[dict]:
    """A drug given above the scenario's maximum dose (e.g. ASS 250 mg in the
    acute coronary syndrome). Each row that gives the drug is checked; rows
    that only prepare it are not."""
    findings = []
    for action, max_mg in config.get("max_dose_mg", {}).items():
        for e in events:
            if e["action"] != action or e["status"] != "start" or _is_prepare_row(e):
                continue
            given = e.get("result_dose_mg")
            if given is not None and given > max_mg:
                findings.append(
                    {
                        "action": action,
                        "time_s": e["time_s"],
                        "code": "WRONG_DOSE",
                        "msg": "dose_too_high",
                        "params": {"action": action, "given_mg": given, "max_mg": max_mg},
                        "note": f"{action}: {given:g} mg given, the dose is {max_mg:g} mg",
                    }
                )
    return findings


def rule_glucose_infusion(events: list[dict], config: dict) -> list[dict]:
    """Glucose infusions in hypoglycaemia (Dr. Adams): a solution below 10 %
    (G5) is too weak, better G10, G20 or G40. Each row that gives glucose is
    checked."""
    spec = config.get("glucose_infusion_check")
    if not spec:
        return []
    findings = []
    for e in events:
        if e["action"] != "infusion" or e["status"] != "start":
            continue
        detail = e.get("detail") or ""
        percent_match = GLUCOSE_PERCENT_RE.search(detail)
        if not percent_match or "(gabe)" not in detail.lower():
            continue
        percent = float(percent_match.group(1).replace(",", "."))
        if percent < spec["min_concentration_pct"]:
            findings.append(
                {
                    "action": "infusion",
                    "time_s": e["time_s"],
                    "code": "INSUFFICIENT",
                    "msg": "glucose_too_weak",
                    "params": {"percent": percent, "minimum_pct": spec["min_concentration_pct"]},
                    "note": f"glucose {percent:g} % is too weak for hypoglycaemia; G10, G20 or G40 is "
                    "better (8-16 g of glucose initially)",
                }
            )
    return findings


def rule_cancelled_not_repeated(events: list[dict], config: dict) -> list[dict]:
    """An action the game cancelled ("Gegenstand nicht vorhanden", "Patient
    weigert sich") and that was never done in the whole session did not happen.
    A note on the cancelled line (Amelie Becker, Lungenarterienembolie 2, 3:44:
    "Gegenstand hätte geholt werden müssen, um die Maßnahme zeitnah
    durchzuführen"). No points: what the missing action means for the patient is
    judged by the rule it belongs to (e.g. rule 4: oxygen never given)."""
    findings = []
    done = {e["action"] for e in events if _done(e)}
    seen = set()
    for e in events:
        action = e["action"]
        if not e.get("cancelled") or action in done or action in seen:
            continue
        if action in NOT_A_MEASURE or action not in known_actions_for_config(config):
            continue
        seen.add(action)
        reason = e.get("cancel_reason") or ""
        findings.append(
            {
                "action": action,
                "time_s": e["time_s"],
                "code": "OMISSION",
                "msg": "cancelled_not_repeated",
                "params": {"action": action, "reason": reason},
                "note": f"'{action}' was cancelled ({reason or 'no reason given'}) and never "
                "done afterwards",
                "no_deduction": True,
            }
        )
    return findings


def _decision_condition(decision: dict, check: dict):
    """(True, condition) if the decision is one of the right ones, else (False, None)."""
    chosen = decision["detail"].strip().lower()
    for name, condition in check["correct"].items():
        if name.lower() == chosen:
            return True, condition or {}
    return False, None


def decision_verdict(decision: dict, config: dict, events: list[dict], vital_log) -> str | None:
    """'correct', 'wrong' or None (not judged) for the decision at the end of the
    session ("Entscheidung: ..."), from the scenario's decision_check:
    "correct" maps each right decision to a condition (None, or min_final_gcs:
    the patient's last GCS must be at least that), and "others_wrong" says
    whether any other decision is wrong or only shown."""
    check = config.get("decision_check")
    if not check:
        return None
    listed, condition = _decision_condition(decision, check)
    if not listed:
        return "wrong" if check.get("others_wrong") else None
    min_gcs = condition.get("min_final_gcs")
    if min_gcs is None:
        return "correct"
    gcs = _gcs_at(decision["time_s"], events, vital_log)
    if gcs is None:
        return None
    return "correct" if gcs >= min_gcs else "wrong"


def rule_decision(events: list[dict], config: dict, vital_log=None) -> list[dict]:
    """The decision at the end of the session, if the scenario defines which one
    is right (decision_check; sources quoted there). INCORRECT when wrong."""
    decision = next((e for e in events if e["action"] == DECISION_ACTION), None)
    if decision is None or decision_verdict(decision, config, events, vital_log) != "wrong":
        return []
    check = config["decision_check"]
    listed, condition = _decision_condition(decision, check)
    if listed:  # a right decision whose condition is not met (GCS too low)
        gcs = _gcs_at(decision["time_s"], events, vital_log)
        msg, params = "decision_needs_gcs", {"gcs": gcs, "min_gcs": condition["min_final_gcs"]}
    else:
        msg, params = "decision_wrong", {"expected": list(check["correct"])}
    return [
        {
            "action": DECISION_ACTION,
            "time_s": decision["time_s"],
            "code": "INCORRECT",
            "msg": msg,
            "params": {"decision": decision["detail"], **params},
            "note": f"decision '{decision['detail']}' is not right here ({msg})",
        }
    ]


def known_actions_for_config(config: dict) -> set:
    """Every action code this scenario's config recognizes in any capacity
    - ABCDE-mapped (including order-exempt None entries), a vital-response
    target, contraindicated/low-value, referenced by a special rule, or
    part of the low-BG-route check. Shared by find_unmapped_actions and
    annotate.build_annotated_log so both agree on what "known" means.
    """
    known = set(config.get("abcde_map", {}).keys())
    known |= set(config.get("contraindicated_actions", {}).keys())
    known |= set(config.get("low_value_actions", {}).keys())
    for actions in config.get("vital_action_map", {}).values():
        known.update(actions)
    for rule in config.get("special_rules", []):
        known.add(rule.get("action"))
        known.update(rule.get("after", []))
        known.update(rule.get("actions", []))
        known.add(rule.get("before"))
    spec = config.get("low_bg_route_check")
    if spec:
        known.add(spec.get("action"))
        known.add(spec.get("trigger_action"))
        known.update(spec.get("wrong_route_actions", set()))
        known.update(spec.get("correct_route_actions", set()))
    known |= RESUSCITATION_ACTIONS
    known.discard(None)
    known.add(DECISION_ACTION)  # shown in every scenario; judged only with a decision_check
    return known


def find_unmapped_actions(events: list[dict], config: dict) -> list[dict]:
    """Surface any action code that this scenario's config has never heard
    of - distinct from actions the config knows about but deliberately
    treats as order-exempt (abcde_map value None). Returns one entry per
    distinct unmapped action.
    """
    known = known_actions_for_config(config)

    seen = {}
    for e in events:
        action = e["action"]
        if action.endswith("_unspecified"):
            continue
        if action not in known and action not in seen:
            seen[action] = {
                "action": action,
                "action_raw": e.get("action_raw", action),
                "time_s": e["time_s"],
                "note": "not recognized by this scenario's config -- skipped by all rules, "
                "not scored or flagged. Add an alias in parser.py or a config entry "
                "in scenario_configs.py if this action matters.",
            }
    return list(seen.values())


def evaluate(
    events: list[dict],
    config: dict,
    vital_log: list[dict] | None = None,
    patient_talk_log: list[dict] | None = None,
) -> list[dict]:
    """Run all rules and return the combined findings list.

    If the patient goes into cardiac arrest, the scenario's own rules only see
    what happened BEFORE the arrest; from the arrest on, only the resuscitation
    rules (app/models/resuscitation.py) validate what the student does.
    """
    findings = []
    # An NPC's own line for an order is the same action, already on the order line
    events = [e for e in events if "executes_order_at" not in e]
    arrest = detect_arrest(events, vital_log)
    if arrest:
        scenario_events = [e for e in events if e["time_s"] < arrest["time_s"]]
        scenario_vitals = [r for r in (vital_log or []) if r["time_s"] < arrest["time_s"]]
    else:
        scenario_events, scenario_vitals = events, vital_log

    if scenario_events:
        findings += rule1_expected_first_actions(scenario_events, config, patient_talk_log)
        findings += rule2_abcde_ordering(scenario_events, config)
        findings += rule4_vital_response(scenario_events, config, scenario_vitals)
        findings += rule3_contraindication(scenario_events, config)
        findings += special_rules(scenario_events, config)
        findings += rule_low_bg_route(scenario_events, config, scenario_vitals)
        findings += rule_infusion_before_glucose(scenario_events, config)
        findings += rule_bz_recheck(scenario_events, config)
        findings += rule_oxygen_flow_adequacy(scenario_events, scenario_vitals, config)
        findings += rule_oxygen_indication(scenario_events, scenario_vitals, config)
        findings += rule_max_dose(scenario_events, config)
        findings += rule_glucose_infusion(scenario_events, config)
        findings += rule_cancelled_not_repeated(scenario_events, config)
    findings += rule_decision(events, config, vital_log)
    findings += evaluate_resuscitation(events, vital_log, arrest)
    findings.sort(key=lambda f: (f["time_s"] is None, f["time_s"]))
    return findings
