"""
Rule engine:

    CORRECT_NO_ISSUE, CORRECT_BUT_MISORDERED, CORRECT_BUT_DELAYED,
    UNNECESSARY_OR_LOW_PRIORITY, INSUFFICIENT, INCORRECT, OMISSION
"""

import re

from app.models.resuscitation import detect_arrest, evaluate_resuscitation
from app.models.scenario_config import (
    ABCDE_RANK,
    OXYGEN_FLOW_THRESHOLD_LMIN,
    PATIENT_TALK_EXEMPTION_WINDOW_S,
    RESUSCITATION_ACTIONS,
    VITAL_RESPONSE_WINDOW_BY_SEVERITY,
    VITAL_THRESHOLDS,
)

GLUCOSE_PERCENT_RE = re.compile(r"glukose\w*\s+(\d+(?:[.,]\d+)?)\s*%", re.IGNORECASE)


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


def rule2_abcde_ordering(events: list[dict], config: dict) -> list[dict]:
    """Consecutive-pair ABCDE ordering check: within each pass, an earlier
    letter should be completed/initiated before a later one.

    Uses only each action's FIRST occurrence (its Start, in practice) -
    not every status event for that action. Including Stop/Warning/Info
    events here would compare, e.g., "GCS's own Stop" against "the next
    action's Start" as if the Stop were a fresh occurrence needing
    reordering, which produces a nonsensical finding attached to a Stop
    line instead of the Start line the ordering issue is actually about.
    """
    findings = []
    abcde_map = config.get("abcde_map", {})

    first_seen = {}
    for e in events:
        letter = abcde_map.get(e["action"])
        if letter is not None and e["action"] not in first_seen:
            first_seen[e["action"]] = (e, letter)
    ranked_events = sorted(
        ((e, ABCDE_RANK[letter], letter) for e, letter in first_seen.values()),
        key=lambda item: item[0]["time_s"],
    )

    for i in range(len(ranked_events) - 1):
        a_event, a_rank, a_letter = ranked_events[i]
        b_event, b_rank, b_letter = ranked_events[i + 1]
        if a_rank > b_rank:
            findings.append(
                {
                    "action": a_event["action"],
                    "time_s": a_event["time_s"],
                    "code": "CORRECT_BUT_MISORDERED",
                    "msg": "abcde_order",
                    "params": {
                        "action": a_event["action"],
                        "step": a_letter,
                        "before": b_event["action"],
                        "before_step": b_letter,
                        "time_s": a_event["time_s"],
                    },
                    "note": f"'{a_event['action']}' ({a_letter}) should follow '{b_event['action']}' ({b_letter}) "
                    f"per ABCDE order, but occurred before it at {_fmt_time(a_event['time_s'])}",
                }
            )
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
    """Q4: judge timing against the Vital Log, not a fixed number. For each
    vital this scenario's config maps to an expected response
    (vital_action_map), find the first reading where that vital crosses
    into 'abnormal' territory (VITAL_THRESHOLDS), then check whether one
    of the mapped actions occurred within a severity-scaled window after
    that. Three outcomes per (vital, first-abnormal-reading): responded in
    time (no finding), responded late (CORRECT_BUT_DELAYED), or never
    responded before the session ended (OMISSION).
    """
    findings = []
    vital_action_map = config.get("vital_action_map", {})
    if not vital_action_map or not vital_log:
        return findings

    severity = config.get("severity_level", 2)
    window_s = VITAL_RESPONSE_WINDOW_BY_SEVERITY.get(severity, 90)

    action_first_time = {}
    for e in events:
        if e["action"] not in action_first_time:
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

        if response_time is None:
            findings.append(
                {
                    "action": expected_actions[0],
                    "time_s": first_abnormal_time,
                    "code": "OMISSION",
                    "msg": "vital_not_treated",
                    "params": {
                        "vital": vital,
                        "critical": severity_label == "critically abnormal",
                        "since_s": first_abnormal_time,
                        "expected": list(expected_actions),
                    },
                    "note": f"{vital} became {severity_label} at {_fmt_time(first_abnormal_time)} "
                    f"but none of {expected_actions} were given during the session",
                }
            )
        elif response_time < first_abnormal_time:
            continue  # given proactively before the vital even turned abnormal -- fine
        elif response_time - first_abnormal_time > window_s:
            findings.append(
                {
                    "action": response_action,
                    "time_s": response_time,
                    "code": "CORRECT_BUT_DELAYED",
                    "msg": "vital_treated_late",
                    "params": {
                        "vital": vital,
                        "critical": severity_label == "critically abnormal",
                        "since_s": first_abnormal_time,
                        "action": response_action,
                        "time_s": response_time,
                        "delay_s": response_time - first_abnormal_time,
                        "window_s": window_s,
                        "severity": severity,
                    },
                    "note": f"{vital} became {severity_label} at {_fmt_time(first_abnormal_time)}; "
                    f"'{response_action}' didn't follow until {_fmt_time(response_time)} "
                    f"({response_time - first_abnormal_time}s later, expected within ~{window_s}s "
                    f"for a severity {severity} scenario)",
                }
            )
        # else: responded within the window -- no finding.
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
    return findings


def rule_low_bg_route(events: list[dict], config: dict) -> list[dict]:
    """Q2: for a critically low blood glucose reading, oral glucose
    (juice/dextrose tablets) is INCORRECT - IV glucose/infusion is
    expected instead.

    Checks each event's `action` code directly against wrong_route_actions
    /correct_route_actions - on real raw-log input, "Traubenzucker" and
    "Saft" already resolve straight to their own action codes
    (dextrose_tablets / juice) via ACTION_ALIASES, they don't arrive as a
    generic "glucose_administration" action with the route hidden in
    action_raw, so that's what this needs to match against.
    """
    findings = []
    spec = config.get("low_bg_route_check")
    if not spec:
        return findings

    trigger_value = None
    trigger_time = None
    for e in events:
        if e["action"] == spec["trigger_action"] and "result_bz_mgdl" in e:
            trigger_value = e["result_bz_mgdl"]
            trigger_time = e["time_s"]
            break
    if trigger_value is None or trigger_value >= spec["trigger_below"]:
        return findings

    required_keyword = spec.get("correct_route_requires_detail_keyword")
    correct_route_attempted = False
    correct_route_given = False
    wrong_route_events = []
    for e in events:
        if e["time_s"] < trigger_time:
            continue
        if e["action"] in spec["correct_route_actions"]:
            correct_route_attempted = True
            if not required_keyword or required_keyword.lower() in (e.get("detail") or "").lower():
                correct_route_given = True
        elif e["action"] in spec["wrong_route_actions"]:
            wrong_route_events.append(e)

    if not correct_route_given:
        for e in wrong_route_events:
            findings.append(
                {
                    "action": e["action"],
                    "time_s": e["time_s"],
                    "code": "INCORRECT",
                    "msg": "oral_glucose_insufficient",
                    "params": {"bz": trigger_value, "time_s": trigger_time},
                    "note": f"{spec['note']} (BZ={trigger_value}mg/dl at {_fmt_time(trigger_time)})",
                }
            )
        if not wrong_route_events and not correct_route_attempted:
            findings.append(
                {
                    "action": spec["action"],
                    "time_s": trigger_time,
                    "code": "OMISSION",
                    "msg": "glucose_not_given",
                    "params": {"bz": trigger_value},
                    "note": f"BZ={trigger_value}mg/dl is critically low but no glucose was administered "
                    f"by any route afterward",
                }
            )
    return findings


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
        if e["action"] != "oxygen" or "result_oxygen_flow_lmin" not in e:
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
    first = next((e for e in events if e["action"] == "oxygen" and e["status"] == "start"), None)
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
    spec = config.get("low_bg_route_check")
    if spec:
        known.add(spec.get("action"))
        known.add(spec.get("trigger_action"))
        known.update(spec.get("wrong_route_actions", set()))
        known.update(spec.get("correct_route_actions", set()))
    known |= RESUSCITATION_ACTIONS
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
        findings += rule_low_bg_route(scenario_events, config)
        findings += rule_oxygen_flow_adequacy(scenario_events, scenario_vitals, config)
        findings += rule_oxygen_indication(scenario_events, scenario_vitals, config)
        findings += rule_max_dose(scenario_events, config)
        findings += rule_glucose_infusion(scenario_events, config)
    findings += evaluate_resuscitation(events, vital_log, arrest)
    findings.sort(key=lambda f: (f["time_s"] is None, f["time_s"]))
    return findings
