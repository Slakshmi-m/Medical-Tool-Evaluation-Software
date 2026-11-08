"""
Cardiac arrest and the drug rules that depend on it, shared by EVERY scenario.

Agreed with the Uniklinik team:

* Arrest is recognised from the vitals (RR 0, HR < 30 or systolic < 20). A CPR
  entry that is not backed by arrest vitals (e.g. a 1-second CPR on a conscious
  patient) does not count. Without a Vital Log the arrest can only be recognised
  from a CPR entry.
* CPR is due within CPR_MAX_DELAY_S seconds of the first arrest reading.
* Adrenaline is wrong while there is circulation, and right in arrest: 1 mg,
  first dose within ADRENALINE_FIRST_DOSE_MAX_S of CPR starting, then every
  3-5 minutes.
* Noradrenaline is wrong in arrest. With circulation it needs fluids first
  (NOREPINEPHRINE_MIN_FLUID_ML); otherwise only a hint is given.
* Induction drugs (ketamine, sufentanil) are acceptable only in an unconscious
  patient (GCS <= UNCONSCIOUS_GCS_MAX) and wrong in arrest.
* From the arrest on, the scenario's own rules are suspended and only the
  resuscitation steps are validated (see evaluate() in rules.py).

This module imports only scenario_config, so rules.py can import it without a
circular import.
"""

from app.models.scenario_config import (
    ADRENALINE_DOSE_MG,
    ADRENALINE_FIRST_DOSE_MAX_S,
    ADRENALINE_MAX_INTERVAL_S,
    ADRENALINE_MIN_INTERVAL_S,
    ARREST_HR_BELOW,
    ARREST_RR_AT_OR_BELOW,
    ARREST_SYS_BELOW,
    CPR_CONFIRMATION_WINDOW_S,
    CPR_MAX_DELAY_S,
    INDUCTION_DRUGS,
    NOREPINEPHRINE_MIN_FLUID_ML,
    UNCONSCIOUS_GCS_MAX,
)


def _fmt(time_s: int) -> str:
    return f"{time_s // 60}:{time_s % 60:02d}"


def _adrenaline_schedule() -> dict:
    """Dose and repeat interval, as params for the adrenaline findings."""
    return {
        "dose_mg": ADRENALINE_DOSE_MG,
        "min_interval_min": ADRENALINE_MIN_INTERVAL_S // 60,
        "max_interval_min": ADRENALINE_MAX_INTERVAL_S // 60,
    }


def _is_prepare_row(event: dict) -> bool:
    """'(Vorbereiten)' rows are preparing a drug, not giving it."""
    return "(vorbereiten)" in (event.get("detail") or "").lower()


def _latest_reading_at(vital_log: list[dict], time_s: int) -> dict | None:
    earlier = [r for r in vital_log if r["time_s"] <= time_s]
    return max(earlier, key=lambda r: r["time_s"]) if earlier else None


def _in_arrest(arrest: dict | None, event: dict) -> bool:
    return arrest is not None and event["time_s"] >= arrest["time_s"]


# --------------------------------------------------------------------------
# Detecting the arrest
# --------------------------------------------------------------------------
def _arrest_vitals(reading: dict) -> dict:
    """The vitals in this reading that signal an arrest, e.g. {'RR': 0, 'SYS': 10}."""
    vitals = {}
    if reading.get("RR") is not None and reading["RR"] <= ARREST_RR_AT_OR_BELOW:
        vitals["RR"] = reading["RR"]
    if reading.get("HR") is not None and reading["HR"] < ARREST_HR_BELOW:
        vitals["HR"] = reading["HR"]
    if reading.get("SYS") is not None and reading["SYS"] < ARREST_SYS_BELOW:
        vitals["SYS"] = reading["SYS"]
    return vitals


SIGN_LABELS = {"RR": "RR", "HR": "HR", "SYS": "systolic"}


def detect_arrest(events: list[dict], vital_log: list[dict] | None) -> dict | None:
    """Return None, or a dict describing when the patient went into arrest:

      time_s          when the resuscitation phase starts (the marker row goes here)
      reading_time_s  first Vital Log reading showing arrest (None without a Vital Log)
      signs           e.g. ["RR 0", "systolic 10"]
      source          "vitals" or "cpr_entry"
      reason          human-readable text for the marker row

    With a Vital Log the vitals decide. If CPR was already started shortly
    before the first arrest reading, the phase starts at that CPR entry. A CPR
    entry with no arrest vitals around it is ignored. Without a Vital Log a CPR
    entry is all there is, so it is accepted.
    """
    cpr_starts = sorted(
        e["time_s"] for e in events if e["action"] == "cpr" and e["status"] == "start"
    )

    for reading in sorted(vital_log or [], key=lambda r: r["time_s"]):
        vitals = _arrest_vitals(reading)
        if not vitals:
            continue
        signs = [f"{SIGN_LABELS[vital]} {value}" for vital, value in vitals.items()]
        reading_t = reading["time_s"]
        earlier_cpr = [t for t in cpr_starts if reading_t - CPR_CONFIRMATION_WINDOW_S <= t < reading_t]
        return {
            "time_s": min(earlier_cpr) if earlier_cpr else reading_t,
            "reading_time_s": reading_t,
            "signs": signs,
            "vitals": vitals,
            "source": "vitals",
            "reason": f"{', '.join(signs)} (first reading {_fmt(reading_t)})",
        }

    if not vital_log and cpr_starts:
        return {
            "time_s": cpr_starts[0],
            "reading_time_s": None,
            "signs": [],
            "vitals": {},
            "source": "cpr_entry",
            "reason": "CPR started (no Vital Log, so the arrest could not be checked against the vitals)",
        }
    return None


# --------------------------------------------------------------------------
# Rules for the time BEFORE the arrest (patient still has circulation)
# --------------------------------------------------------------------------
def rule_adrenaline_with_circulation(events: list[dict], arrest: dict | None) -> list[dict]:
    """Adrenaline given/prepared while the patient still has a circulation is
    wrong. Every Start row is reported, so a repeated row never says 'korrekt'."""
    return [
        {
            "action": "epinephrine",
            "time_s": e["time_s"],
            "code": "INCORRECT",
            "msg": "adrenaline_with_circulation",
            "params": {},
            "note": "adrenaline is only indicated during cardiac arrest; while the patient has a "
            "circulation it is wrong (norepinephrine is the appropriate pressor)",
        }
        for e in events
        if e["action"] == "epinephrine" and e["status"] == "start" and not _in_arrest(arrest, e)
    ]


def rule_norepinephrine_needs_fluids(events: list[dict], arrest: dict | None) -> list[dict]:
    """Noradrenaline is appropriate once fluids (1-2 litres) have been tried.
    Given earlier, it is only a hint, not an error. Only rows that GIVE the
    drug are checked, not '(Vorbereiten)' rows; only '(Gabe)' infusions count
    as fluid, and glucose solutions do not."""
    findings = []
    for e in events:
        if e["action"] != "norepinephrine" or e["status"] != "start":
            continue
        if _is_prepare_row(e) or _in_arrest(arrest, e):
            continue
        given_ml = sum(
            x.get("result_volume_ml", 0)
            for x in events
            if x["action"] == "infusion"
            and x["status"] == "start"
            and x["time_s"] <= e["time_s"]
            and "(gabe)" in (x.get("detail") or "").lower()
            and "glukose" not in (x.get("detail") or "").lower()
        )
        if given_ml < NOREPINEPHRINE_MIN_FLUID_ML:
            findings.append(
                {
                    "action": "norepinephrine",
                    "time_s": e["time_s"],
                    "code": "CORRECT_BUT_MISORDERED",
                    "msg": "fluids_before_norepinephrine",
                    "params": {"given_ml": given_ml, "minimum_ml": NOREPINEPHRINE_MIN_FLUID_ML},
                    "note": "giving fluids were considered first, before giving noradrenaline "
                    f"(fluids given so far: {given_ml:g} ml, at least {NOREPINEPHRINE_MIN_FLUID_ML} ml expected)",
                }
            )
    return findings


def rule_induction_drugs_when_conscious(
    events: list[dict], vital_log: list[dict] | None, arrest: dict | None
) -> list[dict]:
    """Ketamine/sufentanil are acceptable before intubating an unconscious
    patient (GCS <= UNCONSCIOUS_GCS_MAX) and wrong in a conscious one. Needs a
    Vital Log to know the GCS; without one nothing is flagged."""
    if not vital_log:
        return []
    findings = []
    for e in events:
        if e["action"] not in INDUCTION_DRUGS or e["status"] != "start" or _in_arrest(arrest, e):
            continue
        reading = _latest_reading_at(vital_log, e["time_s"])
        if reading is None or reading.get("GCS") is None:
            continue
        if reading["GCS"] > UNCONSCIOUS_GCS_MAX:
            findings.append(
                {
                    "action": e["action"],
                    "time_s": e["time_s"],
                    "code": "INCORRECT",
                    "msg": "induction_when_conscious",
                    "params": {"gcs": reading["GCS"], "maximum": UNCONSCIOUS_GCS_MAX},
                    "note": f"induction drugs are only indicated for an unconscious patient "
                    f"(GCS <= {UNCONSCIOUS_GCS_MAX}); GCS was {reading['GCS']}",
                }
            )
    return findings


# --------------------------------------------------------------------------
# Rules for the resuscitation phase
# --------------------------------------------------------------------------
def _marker_finding(
    arrest: dict, action: str, code: str, msg: str, params: dict, note: str
) -> dict:
    """A finding about the arrest as a whole (a step that never happened).
    No real log line exists for it, so on_marker=True tells the annotator to
    show it on the 'cardiac arrest' marker row instead of matching it to an
    event, and tells the score report to print the note as it is."""
    return {
        "action": action,
        "time_s": arrest["time_s"],
        "code": code,
        "msg": msg,
        "params": params,
        "note": note,
        "on_marker": True,
    }


def _first_cpr_start(events: list[dict], arrest: dict) -> dict | None:
    return next(
        (e for e in sorted(events, key=lambda x: x["time_s"])
         if e["action"] == "cpr" and e["status"] == "start" and e["time_s"] >= arrest["time_s"]),
        None,
    )


def rule_cpr_timing(events: list[dict], arrest: dict) -> list[dict]:
    """CPR must start asap, within CPR_MAX_DELAY_S of the first arrest reading."""
    first_cpr = _first_cpr_start(events, arrest)
    if first_cpr is None:
        note = "no CPR was started although the patient was in cardiac arrest"
        return [_marker_finding(arrest, "cpr", "OMISSION", "cpr_missing", {}, note)]
    reference = arrest["reading_time_s"] if arrest["reading_time_s"] is not None else arrest["time_s"]
    delay = first_cpr["time_s"] - reference
    if delay > CPR_MAX_DELAY_S:
        return [
            {
                "action": "cpr",
                "time_s": first_cpr["time_s"],
                "code": "CORRECT_BUT_DELAYED",
                "msg": "cpr_late",
                "params": {"delay_s": delay, "limit_s": CPR_MAX_DELAY_S},
                "note": f"CPR started {delay} s after the arrest signs appeared; "
                f"it is expected within {CPR_MAX_DELAY_S} s",
            }
        ]
    return []


def rule_adrenaline_in_arrest(events: list[dict], arrest: dict, end_time_s: int) -> list[dict]:
    """1 mg, first dose within ADRENALINE_FIRST_DOSE_MAX_S of CPR starting, then
    every 3-5 minutes. '(Vorbereiten)' rows are checked for the dose but do not
    count as a dose given."""
    findings = []
    rows = sorted(
        (e for e in events
         if e["action"] == "epinephrine" and e["status"] == "start" and e["time_s"] >= arrest["time_s"]),
        key=lambda e: e["time_s"],
    )

    for e in rows:
        if "result_dose_mg" in e and abs(e["result_dose_mg"] - ADRENALINE_DOSE_MG) > 1e-6:
            findings.append(
                {
                    "action": "epinephrine",
                    "time_s": e["time_s"],
                    "code": "WRONG_DOSE",
                    "msg": "adrenaline_dose",
                    "params": {"dose_mg": ADRENALINE_DOSE_MG, "given_mg": e["result_dose_mg"]},
                    "note": f"adrenaline in cardiac arrest is {ADRENALINE_DOSE_MG:g} mg "
                    f"(given: {e['result_dose_mg']:g} mg)",
                }
            )

    given = [e for e in rows if not _is_prepare_row(e)]
    first_cpr = _first_cpr_start(events, arrest)
    clock_start = first_cpr["time_s"] if first_cpr else arrest["time_s"]

    if not given:
        if end_time_s - clock_start > ADRENALINE_FIRST_DOSE_MAX_S:
            findings.append(
                _marker_finding(
                    arrest,
                    "epinephrine",
                    "OMISSION",
                    "adrenaline_missing",
                    _adrenaline_schedule(),
                    f"no adrenaline was given during cardiac arrest "
                    f"({ADRENALINE_DOSE_MG:g} mg every {ADRENALINE_MIN_INTERVAL_S // 60}-"
                    f"{ADRENALINE_MAX_INTERVAL_S // 60} min is expected)",
                )
            )
        return findings

    first = given[0]
    if first["time_s"] - clock_start > ADRENALINE_FIRST_DOSE_MAX_S:
        findings.append(
            {
                "action": "epinephrine",
                "time_s": first["time_s"],
                "code": "CORRECT_BUT_DELAYED",
                "msg": "adrenaline_first_late",
                "params": {
                    "delay_s": first["time_s"] - clock_start,
                    "limit_s": ADRENALINE_FIRST_DOSE_MAX_S,
                },
                "note": f"first adrenaline dose given {first['time_s'] - clock_start} s after CPR started; "
                f"expected within {ADRENALINE_FIRST_DOSE_MAX_S} s",
            }
        )
    for previous, current in zip(given, given[1:], strict=False):  # consecutive pairs
        gap = current["time_s"] - previous["time_s"]
        if gap < ADRENALINE_MIN_INTERVAL_S:
            findings.append(
                {
                    "action": "epinephrine",
                    "time_s": current["time_s"],
                    "code": "WRONG_DOSE",
                    "msg": "adrenaline_repeated_early",
                    "params": {"gap_s": gap, **_adrenaline_schedule()},
                    "note": f"adrenaline repeated only {gap} s after the previous dose; "
                    f"the interval should be {ADRENALINE_MIN_INTERVAL_S // 60}-{ADRENALINE_MAX_INTERVAL_S // 60} min",
                }
            )
        elif gap > ADRENALINE_MAX_INTERVAL_S:
            findings.append(
                {
                    "action": "epinephrine",
                    "time_s": current["time_s"],
                    "code": "CORRECT_BUT_DELAYED",
                    "msg": "adrenaline_repeated_late",
                    "params": {"gap_s": gap, **_adrenaline_schedule()},
                    "note": f"adrenaline repeated {gap} s after the previous dose; "
                    f"the interval should be {ADRENALINE_MIN_INTERVAL_S // 60}-{ADRENALINE_MAX_INTERVAL_S // 60} min",
                }
            )
    if end_time_s - given[-1]["time_s"] > ADRENALINE_MAX_INTERVAL_S:
        findings.append(
            _marker_finding(
                arrest,
                "epinephrine",
                "OMISSION",
                "adrenaline_overdue",
                {"last_s": given[-1]["time_s"], **_adrenaline_schedule()},
                f"the next adrenaline dose was overdue: the last dose was at {_fmt(given[-1]['time_s'])} "
                f"and a new dose is due every {ADRENALINE_MIN_INTERVAL_S // 60}-{ADRENALINE_MAX_INTERVAL_S // 60} min",
            )
        )
    return findings


def rule_arrest_drug_contraindications(events: list[dict], arrest: dict) -> list[dict]:
    """Noradrenaline and induction drugs are wrong during cardiac arrest."""
    findings = []
    for e in events:
        if e["status"] != "start" or not _in_arrest(arrest, e):
            continue
        if e["action"] == "norepinephrine":
            msg = "norepinephrine_in_arrest"
            note = "norepinephrine is not indicated during CPR; adrenaline 1 mg every 3-5 min is"
        elif e["action"] in INDUCTION_DRUGS:
            msg = "induction_in_arrest"
            note = "no induction drugs are needed during cardiac arrest"
        else:
            continue
        findings.append(
            {
                "action": e["action"],
                "time_s": e["time_s"],
                "code": "INCORRECT",
                "msg": msg,
                "params": {},
                "note": note,
            }
        )
    return findings


def evaluate_resuscitation(
    events: list[dict], vital_log: list[dict] | None, arrest: dict | None
) -> list[dict]:
    """All findings that come from the arrest / drug rules in this module."""
    findings = []
    findings += rule_adrenaline_with_circulation(events, arrest)
    findings += rule_norepinephrine_needs_fluids(events, arrest)
    findings += rule_induction_drugs_when_conscious(events, vital_log, arrest)
    if arrest:
        end_time_s = max([e["time_s"] for e in events] + [r["time_s"] for r in (vital_log or [])])
        findings += rule_cpr_timing(events, arrest)
        findings += rule_adrenaline_in_arrest(events, arrest, end_time_s)
        findings += rule_arrest_drug_contraindications(events, arrest)
    return findings
