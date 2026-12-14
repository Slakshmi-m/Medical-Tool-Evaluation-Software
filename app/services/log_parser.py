"""
Stage 1-2: raw Action Log lines -> structured event objects.

Real log lines look like (per the worked example in the rule-engine doc):

    11:05:54 | 0:02 | Diane | NPC beauftragen    | Start | NPC rufen: Pflege ()
    11:08:04 | 2:12 | Diane | Blutdruckmanschette| Start | Anlage rechts

Format: <wall_clock> | <m:ss elapsed> | <student> | <action (German)> | <Start/Stop> | <detail>

This parser is format-tolerant of the variants seen in the sample logs
(detail column may be empty; Vital Log / Patient Talk Log are not required).
"""

import re

# German action phrase (as it appears in the raw log) -> internal action code
# used by the scenario configs. Extend this as more scenario types / logs
# are confirmed with the lecturers.
ACTION_ALIASES = {
    "npc beauftragen": "call_staff",
    "patient entkleiden": "undress_patient",
    "puls messen": "pulse_check",
    "gcs": "gcs_check",
    "blutdruckmanschette": "bp_cuff",
    "pulsoxymetrie": "pulse_ox",
    "ekg 3-kanal": "ecg_3lead",
    "ekg 12-kanal": "ecg_12lead",
    "thoraxpalpation": "chest_palpation",
    "abdomenpalpation": "abdomen_palpation",
    "recap": "recap",
    "kapillarfüllzeit": "recap",
    "infusion": "infusion",
    "sauerstoffgabe": "oxygen",
    "norepinephrin": "norepinephrine",
    "lagerung": "repositioning",
    "schocklage": "repositioning",
    "umlagern": "repositioning",
    "sonographie": "ultrasound",
    "ultraschall": "ultrasound",
    "ketamin-s": "ketamine",
    "ketamin": "ketamine",
    "sufentanil": "sufentanil",
    "ansprache": "address_patient",
    "patient ansprechen": "address_patient",
    "atemkontrolle": "check_breathing",
    "atmung prüfen": "check_breathing",
    "auskultation": "auscultation",
    "pvk anlage": "iv_placement",
    "pvk": "iv_placement",
    "iv-zugang": "iv_placement",
    "neurologische untersuchung": "neuro_exam",
    "blutzucker messen": "blood_glucose_measurement",
    "bz messen": "blood_glucose_measurement",
    "glukosegabe": "glucose_administration",
    "traubenzucker": "dextrose_tablets",
    "saft": "juice",
    "blutentnahme": "blood_draw_abg",
    "bga": "blood_draw_abg",
    "monitoring anschliessen": "monitoring",
    "monitor anbauen": "monitoring",
    "material holen": "equipment_fetch",
    "hole gegenstand": "equipment_fetch",
    "wells/genfer-score": "wells_genfer_score",
    "raum verlassen": "leave_room",
    "temperatur messen": "temperature_check",
    "defibrillator": "defibrillator",
    # Generic actions that are disambiguated from `detail`, not the action
    # phrase itself -- see _disambiguate_generic_action(). Left mapped to a
    # neutral fallback here so an un-disambiguated case still gets *a* code
    # rather than a raw slug that silently varies by capitalization.
    "palpation": "palpation_unspecified",
    "medikament": "medication_unspecified",
    "pflaster": "patch_removal",
    "gabe traubenzucker/saft": "dextrose_tablets",
    "atemwegssicherung": "airway_management",
    "transfusion einleiten": "transfusion",
    "troponin t messen": "troponin_test",
}

# action (lowercased) -> list of (substring to look for in `detail`, target code)
# checked in order; first match wins. Used for actions where the real VR
# export names the action generically and puts the specific site/drug in
# the detail column (confirmed from real PDF exports -- the six-log
# excerpt in the draft doc had this collapsed already, which is why this
# wasn't caught until real data arrived).
GENERIC_ACTION_DETAIL_RULES = {
    "palpation": [
        ("thorax", "chest_palpation"),
        ("abdomen", "abdomen_palpation"),
        ("langer röhrenknochen", "long_bone_palpation"),
        ("becken", "pelvis_palpation"),
    ],
    # Listening to the lungs is B; heart and abdomen belong to C (Dr. Adams,
    # Blutung K_1: Auskultation Abdomen "Sollte unter C erfolgen"; Amelie Becker,
    # Hypoglykämie 1: "Auskultation Herz sollte als C-Maßnahme erst nach
    # abgeschlossenem B-Assessment erfolgen"). Any other site stays auscultation.
    "auskultation": [
        ("abdomen", "abdomen_auscultation"),
        ("herz", "heart_auscultation"),
    ],
    "medikament": [
        ("ketamin", "ketamine"),
        ("sufentanil", "sufentanil"),
        ("noradrenalin", "norepinephrine"),
        ("norepinephrin", "norepinephrine"),
        ("adrenalin", "epinephrine"),
        ("midazolam", "midazolam"),
        ("traubenzucker", "dextrose_tablets"),
        ("glukose", "glucose_administration"),
        ("aspirin", "aspirin"),
        ("ppsb", "ppsb"),
    ],
}

LINE_RE = re.compile(
    r"""^\s*
    (?P<wall_clock>\d{1,2}:\d{2}:\d{2})\s*\|\s*
    (?P<elapsed>\d{1,3}:\d{2})\s*\|\s*
    (?P<actor>[^|]+?)\s*\|\s*
    (?P<action_raw>[^|]+?)\s*\|\s*
    (?P<status_raw>Start|Stop|Cancel|Abbrechen|Warning|Info)\s*
    (\|\s*(?P<detail>.*))?
    $""",
    re.VERBOSE | re.IGNORECASE,
)

# Matches only the LEADING part of a log line (timestamp + elapsed), used
# to detect "this text line starts a new entry" vs. "this is a wrapped
# continuation of the previous entry's detail text" when reassembling
# PDF-extracted text (see reassemble_wrapped_lines).
ENTRY_START_RE = re.compile(r"^\s*\d{1,2}:\d{2}:\d{2}\s*\|\s*\d{1,3}:\d{2}\s*\|")

# An order to an NPC: "NPC beauftragen | Start | Kim -> PVK | Anlage links".
# The part after the status column names the NPC, the ordered action and its detail.
NPC_ORDER_RE = re.compile(
    r"^(?P<npc>[^|>]+?)\s*->\s*(?P<action>[^|]+?)\s*(?:\|\s*(?P<detail>.*))?$"
)
# Orders that are not an action, e.g. "Sascha -> Antwort: Ja" (a reply to an NPC)
NON_ACTION_ORDER_PREFIXES = ("antwort",)
# How long after an order the NPC's own line for it may follow. In the logs
# it is the same second or the next one.
ORDER_EXECUTION_WINDOW_S = 5

SECTION_END_MARKERS = ("vital log", "patient talk log", "voice control log", "vital-log")

GCS_RESULT_RE = re.compile(r"GCS\s*(\d+)", re.IGNORECASE)
BZ_RESULT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*mg\s*/?\s*dl", re.IGNORECASE)
OXYGEN_FLOW_RE = re.compile(r"Fluss\s+(\d+(?:[.,]\d+)?)", re.IGNORECASE)
DOSE_MG_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*mg(?!\s*/)", re.IGNORECASE)
VOLUME_ML_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*ml\b", re.IGNORECASE)


def _elapsed_to_seconds(elapsed: str) -> int:
    m, s = elapsed.split(":")
    return int(m) * 60 + int(s)


def normalize_action(action_raw: str) -> str:
    key = action_raw.strip().lower()
    # strip parenthetical / trailing qualifiers like "(Level 3)"
    key = re.sub(r"\(.*?\)", "", key).strip()
    return ACTION_ALIASES.get(key, key.replace(" ", "_").replace("/", "_"))


def _disambiguate_generic_action(action_code: str, action_raw: str, detail: str) -> str:
    """Some real actions (Palpation, Medikament) name the site/substance in
    `detail`, not in the action itself. Look it up there; fall back to the
    generic *_unspecified code (visible via unmapped_actions / scenario
    config rather than silently misfiled) if nothing matches.

    Picks whichever keyword occurs EARLIEST in the detail text, not the
    first one listed in the rule table -- a Stop/advisory comment can
    mention a different site in passing (e.g. "Abdomen korrekt, besser
    vorher ... Untersuchung des Thorax" is an abdomen palpation whose
    comment also mentions chest; matching "thorax" there would be wrong).
    """
    key = action_raw.strip().lower()
    key = re.sub(r"\(.*?\)", "", key).strip()
    rules = GENERIC_ACTION_DETAIL_RULES.get(key)
    if not rules:
        return action_code
    detail_lower = (detail or "").lower()
    best_index = None
    best_target = None
    for needle, target in rules:
        idx = detail_lower.find(needle)
        if idx != -1 and (best_index is None or idx < best_index):
            best_index = idx
            best_target = target
    return best_target if best_target is not None else action_code


def reassemble_wrapped_lines(raw_text: str) -> list[str]:
    """PDF text extraction hard-wraps mid-entry (a log line's detail text
    gets split across two physical lines with no reliable spacing). This
    joins continuation lines back onto the entry they belong to, using
    'does this line start with a timestamp+elapsed pair' as the signal
    for 'this is a new entry' vs. 'this is a wrapped continuation'.
    Stops collecting once a Vital Log / Patient Talk Log section header
    is reached (those are separate tables, not more action-log entries).
    """
    entries = []
    current = None
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lowered = line.lower()
        if any(
            lowered.startswith(marker) or marker in lowered[:30] for marker in SECTION_END_MARKERS
        ):
            break
        if ENTRY_START_RE.match(line):
            if current is not None:
                entries.append(current)
            current = line
        elif current is not None:
            # Continuation line -- join with a space. The original spacing
            # is lost in extraction (e.g. "Pflege \n(Sascha)korrekt"), so
            # this is a best-effort join, not a byte-exact reconstruction.
            current = current.rstrip() + " " + line
        # else: line before any entry started (header block) -- ignore here,
        # handled separately by parse_header().
    if current is not None:
        entries.append(current)
    return entries


def parse_action_log(raw_text: str) -> list[dict]:
    """Parse raw Action Log text (either already one-event-per-line, or
    PDF-extracted text with wrapped lines) into structured events, sorted
    by elapsed time. Unparseable lines are skipped, not raised on - a
    partial parse is more useful for a prototype than a hard failure.
    """
    events = []
    for entry_line in reassemble_wrapped_lines(raw_text):
        m = LINE_RE.match(entry_line)
        if not m:
            continue
        action_raw = m.group("action_raw")
        detail = (m.group("detail") or "").strip()
        action_code = normalize_action(action_raw)
        action_code = _disambiguate_generic_action(action_code, action_raw, detail)
        event = {
            "time_s": _elapsed_to_seconds(m.group("elapsed")),
            "actor": m.group("actor").strip(),
            "action": action_code,
            "action_raw": action_raw.strip(),
            "status": m.group("status_raw").lower(),
            "detail": detail,
        }
        result_text = detail
        order = _npc_order(action_code, detail)
        if order:
            npc, ordered_raw, result_text = order
            event["action"] = _disambiguate_generic_action(
                normalize_action(ordered_raw), ordered_raw, result_text
            )
            event["delegated_to"] = npc
            event["delegated_action_raw"] = ordered_raw
            event["delegated_detail"] = result_text
        gcs = GCS_RESULT_RE.search(result_text)
        if gcs:
            event["result_gcs"] = int(gcs.group(1))
        bz = BZ_RESULT_RE.search(result_text)
        if bz:
            event["result_bz_mgdl"] = float(bz.group(1).replace(",", "."))
        flow = OXYGEN_FLOW_RE.search(result_text)
        if flow:
            event["result_oxygen_flow_lmin"] = float(flow.group(1).replace(",", "."))
        dose = DOSE_MG_RE.search(result_text)
        if dose:
            event["result_dose_mg"] = float(dose.group(1).replace(",", "."))
        volume = VOLUME_ML_RE.search(result_text)
        if volume:
            event["result_volume_ml"] = float(volume.group(1).replace(",", "."))
        events.append(event)

    events.sort(key=lambda e: e["time_s"])
    _carry_forward_disambiguation(events)
    _link_order_executions(events)
    _mark_cancelled(events)
    return events


def _npc_order(action_code: str, detail: str) -> tuple[str, str, str] | None:
    """(npc, ordered action as logged, its detail) for an order to an NPC, else
    None. Dr. Adams judges an ordered action like one the student did himself
    and writes his comment on the order line (e.g. "Kim -> PVK": "sollte
    grundsätzlich unter C erfolgen"), so the order line is evaluated as that
    action. Calling an NPC ("NPC rufen: Pflege") and replies stay call_staff."""
    if action_code != "call_staff":
        return None
    m = NPC_ORDER_RE.match(detail)
    if not m:
        return None
    ordered_raw = m.group("action").strip()
    if ordered_raw.lower().startswith(NON_ACTION_ORDER_PREFIXES):
        return None
    return m.group("npc").strip(), ordered_raw, (m.group("detail") or "").strip()


def _link_order_executions(events: list[dict]) -> None:
    """In newer logs the NPC's own line follows each order ("Kim | PVK | Start"
    right after "Kim -> PVK"). That line is the same action, already judged on
    the order line, so it is marked to be left out of the rules: one action,
    one verdict. Mutates events in place."""
    for i, order in enumerate(events):
        if "delegated_to" not in order:
            continue
        for e in events[i + 1 :]:
            if e["time_s"] - order["time_s"] > ORDER_EXECUTION_WINDOW_S:
                break
            if (
                e["status"] == "start"
                and e["actor"] == order["delegated_to"]
                and e["action_raw"].lower() == order["delegated_action_raw"].lower()
                and "executes_order_at" not in e
            ):
                e["executes_order_at"] = order["time_s"]
                break


CANCEL_STATUSES = ("abbrechen", "cancel")


def _mark_cancelled(events: list[dict]) -> None:
    """A Start whose next line for the same actor and action is "Abbrechen"
    never happened: the game stopped it ("Gegenstand nicht vorhanden", "Patient
    weigert sich"). Such a Start gets cancelled=True and the game's reason as
    cancel_reason, and so does the order line when an NPC's line was cancelled.
    Rules that ask whether a treatment was given skip these rows; rules that judge
    the choice or the order of an action still see the attempt. Mutates events."""
    for i, start in enumerate(events):
        if start["status"] != "start":
            continue
        following = next(
            (
                e
                for e in events[i + 1 :]
                if e["actor"] == start["actor"]
                and e["action_raw"].lower() == start["action_raw"].lower()
            ),
            None,
        )
        if following is None or following["status"] not in CANCEL_STATUSES:
            continue
        cancelled = [start]
        if "executes_order_at" in start:
            cancelled += [
                e
                for e in events
                if e["time_s"] == start["executes_order_at"]
                and e.get("delegated_to") == start["actor"]
                and e["delegated_action_raw"].lower() == start["action_raw"].lower()
            ]
        for e in cancelled:
            e["cancelled"] = True
            e["cancel_reason"] = following.get("detail") or ""


_GENERIC_FALLBACK_SUFFIX = "_unspecified"


def _carry_forward_disambiguation(events: list[dict]) -> None:
    """Stop/Cancel/Warning/Info entries for a Palpation or Medikament often
    don't restate the site/drug (e.g. a Stop's detail is just 'weich').
    Once a Start on that (actor, action_raw) pair has been disambiguated,
    reuse it for later same-pair entries that fell back to *_unspecified.
    Mutates events in place.
    """
    last_resolved = {}  # (actor, action_raw_lower) -> resolved action code
    for e in events:
        base_raw_key = re.sub(r"\(.*?\)", "", e["action_raw"].strip().lower()).strip()
        pair_key = (e["actor"], base_raw_key)
        if base_raw_key not in GENERIC_ACTION_DETAIL_RULES:
            continue
        if e["action"].endswith(_GENERIC_FALLBACK_SUFFIX):
            if pair_key in last_resolved:
                e["action"] = last_resolved[pair_key]
                e["disambiguated_from_prior_event"] = True
        else:
            last_resolved[pair_key] = e["action"]


# Header field -> scenario_id, matched by substring on the "Patient:" line's
# condition name (case-insensitive) plus the "(Stufe N)" severity number.
# Add entries here as more scenario types are confirmed.
SCENARIO_HEADER_KEYWORDS = [
    ("blutung", "hemorrhage_l3"),
    ("lungenarterienembolie", "pe_l2"),
    ("lungenembolie", "pe_l2"),
    ("hypoglyk", "hypoglycemia_l1"),
    ("gesund", "healthy_l1"),
    ("myokardinfarkt", "myocardial_infarction_l2"),
    ("herzinfarkt", "myocardial_infarction_l2"),
    ("mediainfarkt", "stroke_l2"),
    ("schlaganfall", "stroke_l2"),
]

HEADER_FIELD_RE = re.compile(
    r"^(Modul|Patient|Datum|Start|Ende|Dauer|Entscheidung|NPC Team)\s*:\s*(.*)$"
)
PATIENT_LINE_RE = re.compile(
    r"^Patient\s*:\s*(?P<condition>.+?)\s*\(Stufe\s*(?P<level>\d+)\)\s*$", re.IGNORECASE
)


def parse_header(raw_text: str) -> dict:
    """Extract the header block (Modul/Patient/Dauer/Entscheidung/... lines
    that precede 'Aktion Log:' / 'Log:') as a flat dict of field -> value.
    """
    header = {}
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if ENTRY_START_RE.match(line):
            break  # reached the action log itself
        m = HEADER_FIELD_RE.match(line)
        if m:
            header[m.group(1)] = m.group(2).strip()
    return header


def decision_event(header: dict, events: list[dict]) -> dict | None:
    """The decision at the end of the session ("Entscheidung: OP" in the header)
    as one more log line, so it can be judged and commented like an action
    (both annotators comment on it). Placed at the session's end ("Dauer"),
    never before the last logged action. None without a decision or actions."""
    decision = (header or {}).get("Entscheidung", "").strip()
    if not decision or decision == "-" or not events:
        return None
    end = events[-1]["time_s"]
    duration = header.get("Dauer", "")
    if re.fullmatch(r"\d+:\d{2}", duration):
        end = max(end, _elapsed_to_seconds(duration))
    return {
        "time_s": end,
        "actor": events[0]["actor"],
        "action": "decision",
        "action_raw": "Entscheidung",
        "status": "start",
        "detail": decision,
    }


def detect_scenario_id(raw_text: str) -> str | None:
    """Best-effort scenario_id detection from the 'Patient: <condition>
    (Stufe N)' header line. Returns None if nothing matches -- caller
    should fall back to requiring an explicit scenario_id rather than
    guessing wrong."""
    header = parse_header(raw_text)
    patient_line = header.get("Patient", "")
    condition = patient_line.lower()
    for keyword, scenario_id in SCENARIO_HEADER_KEYWORDS:
        if keyword in condition:
            return scenario_id
    return None


VITAL_LOG_HEADER_RE = re.compile(r"^Uhrzeit\s*\|\s*Zeit\s*\|", re.IGNORECASE)
VITAL_LOG_ROW_RE = re.compile(
    r"""^\s*
    \d{1,2}:\d{2}:\d{2}\s*\|\s*
    (?P<elapsed>\d{1,3}:\d{2})\s*\|\s*
    (?P<gcs>\d+)\s*\|\s*
    (?P<hr>\d+)\s*\|\s*
    (?P<rr>\d+)\s*\|\s*
    (?P<oxy>\d+)\s*\|\s*
    (?P<mean>\d+)\s*\|\s*
    (?P<sys>\d+)\s*\|\s*
    (?P<dia>\d+)\s*$""",
    re.VERBOSE,
)


def parse_vital_log(raw_text: str) -> list[dict]:
    """Extract the 'Vital Log:' table (Uhrzeit | Zeit | GCS | HR | RR | OXY
    | MEAN | SYS | DIA rows) into a time-series list of dicts sorted by
    time_s. Returns [] if no Vital Log section is present -- callers
    (rule5_vital_response) must handle that gracefully rather than assume
    vitals are always available, since /evaluate and /evaluate/raw callers
    may not have one.
    """
    lines = raw_text.splitlines()
    readings = []
    in_section = False
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if not in_section:
            if VITAL_LOG_HEADER_RE.match(line) or line.lower().startswith("vital log"):
                in_section = True
            continue
        if line.lower().startswith(("patient talk log", "voice control log")):
            break
        m = VITAL_LOG_ROW_RE.match(line)
        if not m:
            # header row itself, or a trailing free-text line like
            # "Patient allzeit stabil" -- skip rather than abort.
            continue
        readings.append(
            {
                "time_s": _elapsed_to_seconds(m.group("elapsed")),
                "GCS": int(m.group("gcs")),
                "HR": int(m.group("hr")),
                "RR": int(m.group("rr")),
                "OXY": int(m.group("oxy")),
                "MEAN": int(m.group("mean")),
                "SYS": int(m.group("sys")),
                "DIA": int(m.group("dia")),
            }
        )
    readings.sort(key=lambda r: r["time_s"])
    return readings


PATIENT_TALK_ROW_RE = re.compile(
    r"^\s*\d{1,2}:\d{2}:\d{2}\s*\|\s*(?P<elapsed>\d{1,3}:\d{2})\s*\|\s*(?P<text>.*)$"
)


def parse_patient_talk_log(raw_text: str) -> list[dict]:
    """Extract the 'Patient Talk Log:' section (timestamp | elapsed | quote)
    into a list of {time_s, text} dicts sorted by time_s. Returns [] if no
    such section is present.
    """
    lines = raw_text.splitlines()
    entries = []
    in_section = False
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if not in_section:
            if line.lower().startswith("patient talk log"):
                in_section = True
            continue
        if line.lower().startswith(("vital log", "voice control log")):
            break
        m = PATIENT_TALK_ROW_RE.match(line)
        if not m:
            continue
        entries.append(
            {"time_s": _elapsed_to_seconds(m.group("elapsed")), "text": m.group("text").strip()}
        )
    entries.sort(key=lambda e: e["time_s"])
    return entries
