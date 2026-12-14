"""
Scenario config store.

This is still a first-pass config - the ABCDE letter assignments and
vital_action_map entries reflect the professor's general guidance plus
reasonable clinical judgment, not a line-by-line sign-off on every entry.
"""

ABCDE_RANK = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5}

# R2, as both annotators apply it (rules.rule2_abcde_ordering; quotes in
# docs/clinical_sources.md): the B assessment is finished before C, D and E
# begin, and C is finished before D. Dr. Adams: "sollte aber erst unter C, wenn A
# und B komplett"; Amelie Becker, 38 of her 94 comments: "C-Maßnahme ... vor
# Beendigung des B-Assessment".
# The B assessment: palpating the chest, listening to the lungs, pulse oximetry
# (Becker: "zuvor sollte z.B. Palpation des Thorax, Auskultation oder
# Pulsoxymetrie erfolgen"; Adams: "erst nach A und B (Lungenauskultation und
# Pulsoxymetrie)").
B_ASSESSMENT = ("chest_palpation", "auscultation", "pulse_ox")
# Examinations whose place in the scheme is checked. Their letter comes from each
# scenario's abcde_map.
ORDERED_ASSESSMENTS = {
    "pulse_check", "recap", "bp_cuff", "ecg_3lead", "ecg_12lead",
    "abdomen_palpation", "abdomen_auscultation", "heart_auscultation",
    "pelvis_palpation", "long_bone_palpation",
    "gcs_check", "neuro_exam", "blood_glucose_measurement", "temperature_check",
}
# Treatments Dr. Adams wants under C, after A and B (PVK: "sollte aber entsprechend
# des Schemas erst unter C, wenn A und B vervollständigt sind"; infusion: "sollte
# unter C erfolgen"). Only checked against an unfinished B: a treatment that
# follows a finding later is right, not late.
ORDERED_TREATMENTS = {"iv_placement", "infusion"}
# Pulse and capillary refill may come at the very start: only a note, no points.
# Adams: "Korrekt (kann entweder direkt am anfang oder unter C des ABCDE-Schemas erfolgen)";
# Becker, in all five logs: "in diesem Fall vertretbar".
ALLOWED_AT_START = {"pulse_check", "recap"}

# R1a: how long after the first logged action the patient's speech still
# counts as "already talking when the student enters". If so, a missing
# breathing check is only a note instead of an OMISSION (R1 is never
# skipped). Team assumption, not a value from Dr. Adams.
PATIENT_TALK_EXEMPTION_WINDOW_S = 30

# Approximate standard adult clinical reference ranges, used by
# rule5_vital_response to decide when a vital reading counts as
# "abnormal" and therefore expecting a response. These are common
# textbook ranges, not scenario-specific values confirmed by the
# professor - worth a sanity check if scoring looks off on a given vital.
VITAL_THRESHOLDS = {
    "OXY": {"abnormal_low": 94, "critical_low": 90},  # SpO2 %
    "SYS": {"abnormal_low": 90, "critical_low": 80},  # systolic BP
    "MEAN": {"abnormal_low": 65, "critical_low": 55},  # MAP
    "DIA": {"abnormal_low": 60, "critical_low": 50},  # diastolic BP  <- new
    "HR": {"abnormal_high": 100, "critical_high": 130, "abnormal_low": 50},
    "RR": {"abnormal_high": 20, "critical_high": 30, "abnormal_low": 10},
    "GCS": {"abnormal_low": 13, "critical_low": 8},
}

# How long the student has to respond once a vital first crosses into
# "abnormal" territory before it counts as delayed, in seconds.
# This varies by how urgent the scenario's severity level makes things,
# so it's keyed by severity here
# rather than being one constant. Still a first-pass estimate.
VITAL_RESPONSE_WINDOW_BY_SEVERITY = {3: 60, 2: 90, 1: 120}
OXYGEN_FLOW_THRESHOLD_LMIN = 12


# --------------------------------------------------------------------------
# Cardiac arrest and resuscitation - shared by EVERY scenario (agreed with
# the Uniklinik team; see app/models/resuscitation.py)
# --------------------------------------------------------------------------
ARREST_RR_AT_OR_BELOW = 0     # respiratory rate 0
ARREST_HR_BELOW = 30          # heart rate below 30
ARREST_SYS_BELOW = 20         # systolic blood pressure below 20

CPR_MAX_DELAY_S = 10               # CPR due within 10 s of the first arrest reading
CPR_CONFIRMATION_WINDOW_S = 30     # a CPR entry this close before the first arrest
                                   # reading counts as the start of the arrest

ADRENALINE_DOSE_MG = 1.0
ADRENALINE_FIRST_DOSE_MAX_S = 180  # first dose within 3 min of CPR starting
ADRENALINE_MIN_INTERVAL_S = 180    # then every 3-5 min
ADRENALINE_MAX_INTERVAL_S = 300

NOREPINEPHRINE_MIN_FLUID_ML = 1000   # "1 or 2 litres" read as: at least 1 litre

UNCONSCIOUS_GCS_MAX = 8
INDUCTION_DRUGS = ("ketamine", "sufentanil")

RESUSCITATION_ACTIONS = {"cpr", "epinephrine", "norepinephrine", "ketamine", "sufentanil"}
ARREST_MARKER_ACTION = "cardiac_arrest"

# --------------------------------------------------------------------------
# After the return of spontaneous circulation (ROSC) - shared by EVERY scenario.
# Source: ERC Guidelines 2025, post-resuscitation care algorithm, "Immediate
# treatment" block (sent by Dr. Adams on 7 Dec 2026; extract in
# docs/clinical_sources.md). Only the steps a VR log can show are encoded.
# --------------------------------------------------------------------------
POST_ROSC_SPO2_MIN = 94   # ERC: SpO2 target range 94-98 %
POST_ROSC_SYS_MIN = 100   # ERC: systolic target above 100 mmHg
# HYPOTHESIS (team): circulation counts as back once the vitals show no arrest
# sign from some reading to the end of the log, for at least this many readings
# (one reading every 30 s), so a single stray reading is not taken for a ROSC.
ROSC_MIN_READINGS = 2
# HYPOTHESIS (team): a missing step after the ROSC is only judged if the log goes
# on for at least this long after it (as the adrenaline rule waits 3 minutes),
# so a session that ends right after the ROSC is not blamed for what came next.
POST_ROSC_MIN_OBSERVATION_S = 180
# Actions the post-ROSC checks look at, besides RESUSCITATION_ACTIONS
POST_ROSC_ACTIONS = {
    "ecg_12lead", "iv_placement", "oxygen", "intubation", "infusion", "temperature_check",
}
ROSC_MARKER_ACTION = "rosc"

# Blood for the lab and the blood gas is drawn right after the IV line is placed,
# before the infusion runs: the infusion dilutes the blood and falsifies the values
# (Amelie Becker, Blutung and Lungenarterienembolie 1, quoted in the configs below).
# HYPOTHESIS: a note on the blood draw, as she writes it, but without points. Dr.
# Adams called both blood gases after the infusion in his PE logs right ("Sehr
# wichtig bei Luftnot, korrekt entscheidung", 5:15; "Korrekt, BGA bei Luftnot und
# Brustschmerz wichtig", 5:58), so the two annotators disagree (C23).
BLOOD_DRAW_BEFORE_INFUSION = {
    "type": "must_precede_given",
    "actions": ["blood_draw_abg", "bga_durchführen"],
    "before": "infusion",
    "msg": "blood_draw_after_infusion",
    "deduct": False,
}


# --------------------------------------------------------------------------
# 4.1 Hemorrhage (Level 3)
# --------------------------------------------------------------------------
HEMORRHAGE_L3 = {
    "scenario_id": "hemorrhage_l3",
    "display_name": "Blutung (Stufe 3)",
    "severity_level": 3,
    "expected_first_actions": ["address_patient", "check_breathing"],
    "abcde_map": {
        "address_patient": "A",
        "check_breathing": "A",
        "call_staff": None,
        "undress_patient": None,
        "pulse_check": "C",
        "auscultation": "B",
        "pulse_ox": "B",
        "bp_cuff": "C",
        "ecg_3lead": "C",
        "chest_palpation": "B",
        "abdomen_palpation": "C",
        "abdomen_auscultation": "C",
        "heart_auscultation": "C",
        "pelvis_palpation": "C",
        "long_bone_palpation": "C",
        "recap": "C",
        "infusion": "C",
        "oxygen": "B",
        "norepinephrine": "C",
        "repositioning": "C",
        "ultrasound": None,
        "gcs_check": "D",
        # Closed via unmapped_actions gaps found against real logs, using
        # the instructors' own "korrekt" comments on these actions where
        # available (their comment on Neurologische Untersuchung explicitly
        # says "besser nach strukturiertem ABC" - confirms D):
        "neuro_exam": "D",
        "iv_placement": "C",
        "ecg_12lead": "C",
        "monitoring": None,
        "leave_room": None,
        "equipment_fetch": None,
        "temperature_check": "E",
        "intubation": None,
        "blood_draw_abg": None,
        "bga_durchführen": None,
        "transfusion": "C",
        "cpr": None,
        "airway_management": None,
        "defibrillator": None,
        "ppsb": None,
    },
    "vital_action_map": {
        "OXY": ["oxygen"],
        "SYS": ["infusion", "norepinephrine"],
        "MEAN": ["infusion", "norepinephrine"],
        "DIA": ["infusion", "norepinephrine"],
        "HR": ["infusion", "norepinephrine"],
        "RR": ["oxygen"],
        "GCS": ["infusion", "norepinephrine"],
    },
    # Ketamine, sufentanil, adrenaline and noradrenaline depend on the situation, so they
    # are handled for ALL scenarios in app/models/resuscitation.py.
    "contraindicated_actions": {},
    "low_value_actions": {
        # instructor's own comment on this action: "hier nicht notwendig"
        # (not necessary here) -- Wells/Genfer is a PE risk score, not
        # relevant to a hemorrhage scenario.
        "wells_genfer_score": "not necessary in this scenario (Wells/Genfer is a PE risk score)",
        "patch_removal": "correct decision, but secondary priority compared to the core ABCDE steps",
    },
    "special_rules": [
        {
            "type": "must_follow_any",
            "action": "ultrasound",
            "after": ["chest_palpation", "abdomen_palpation"],
            "msg": "must_follow",
        },
        # Amelie Becker, Blutung, 6:24 and 7:06: "Blutentnahme & BGA so früh wie möglich
        # nach pVK-Anlage und vor Infusionsbeginn (CAVE: Verdünnungseffekte mit
        # Verfälschung von u.a. Hämoglobin)"
        BLOOD_DRAW_BEFORE_INFUSION,
    ],
    # Amelie Becker, Blutung: "korrekte Entscheidung" (OP); NBA target flow, C:
    # "definitive Blutungskontrolle organisieren (Re-OP)"
    "decision_check": {"correct": {"OP": None}, "others_wrong": True},
}

# --------------------------------------------------------------------------
# 4.2 Pulmonary Embolism (Level 2)
# --------------------------------------------------------------------------
PE_L2 = {
    "scenario_id": "pe_l2",
    "display_name": "Lungenembolie (Stufe 2)",
    "severity_level": 2,
    "expected_first_actions": ["address_patient", "check_breathing"],
    "abcde_map": {
        "address_patient": "A",
        "check_breathing": "A",
        "call_staff": None,
        "iv_placement": "C",
        "infusion": "C",  # was missing: as in every other scenario ("sollte unter C erfolgen")
        "norepinephrine": "C",
        "chest_palpation": "B",
        "abdomen_palpation": "C",
        "abdomen_auscultation": "C",
        "heart_auscultation": "C",
        "recap": "C",
        "pulse_check": "C",
        "neuro_exam": "D",
        "oxygen": "B",
        "ecg_12lead": "C",
        "auscultation": "B",
        "blood_draw_abg": "C",
        # Closed via unmapped_actions gaps found against real logs:
        "undress_patient": None,
        "bp_cuff": "C",
        "pulse_ox": "B",
        "ecg_3lead": "C",
        "monitoring": None,
        "equipment_fetch": None,
        "ultrasound": None,  # special_rules below: must follow physical exam
        "defibrillator": None,
        "wells_genfer_score": None,
        "leave_room": None,
        "midazolam": None,
        "temperature_check": "E",
        "gcs_check": "D",
        "repositioning": None,
        "bga_durchführen": None,
        "long_bone_palpation": "C",
        "pelvis_palpation": "C",
        "troponin_test": None,
        "cpr": None,
    },
    "vital_action_map": {
        "OXY": ["oxygen"],
        "SYS": ["infusion", "norepinephrine"],
        "MEAN": ["infusion", "norepinephrine"],
        "DIA": ["infusion", "norepinephrine"],
        "HR": ["oxygen", "infusion"],
        "RR": ["oxygen"],
        "GCS": ["oxygen", "infusion"],
    },
    "contraindicated_actions": {},
    "low_value_actions": {},
    "special_rules": [
        {
            "type": "must_follow_any",
            "action": "ultrasound",
            "after": ["chest_palpation", "abdomen_palpation"],
            "msg": "must_follow",
        },
        # Amelie Becker, Lungenarterienembolie 1, 3:45 and 6:11: "BGA & Blutentnahme so
        # früh wie möglich nach pVK-Anlage und vor Infusionsbeginn"
        BLOOD_DRAW_BEFORE_INFUSION,
    ],
    # Amelie Becker, Lungenarterienembolie 1: "bei dringendem V.a. Lungenarterienembolie
    # muss hier notfallmäßig eine CT-Angiographie durchgeführt werden" (on "Übergabe
    # Arzt"); Dr. Adams marked CT-Angiographie "korrekt" in both of his PE logs.
    "decision_check": {"correct": {"CT-Angiographie": None}, "others_wrong": True},
}

# --------------------------------------------------------------------------
# 4.3 Hypoglycemia (Level 1)
# --------------------------------------------------------------------------
HYPOGLYCEMIA_L1 = {
    "scenario_id": "hypoglycemia_l1",
    "display_name": "Hypoglykämie (Stufe 1)",
    "severity_level": 1,
    "expected_first_actions": ["address_patient", "check_breathing"],
    "abcde_map": {
        "address_patient": "A",
        "check_breathing": "A",
        "pulse_check": "C",
        "recap": "C",
        "call_staff": None,
        "blood_glucose_measurement": "D",
        "glucose_administration": "D",
        "dextrose_tablets": "D",  # oral glucose: the same step as glucose_administration
        "juice": "D",
        "auscultation": "B",
        "ultrasound": None,
        "chest_palpation": "B",
        "abdomen_palpation": "C",
        "abdomen_auscultation": "C",
        "heart_auscultation": "C",
        "undress_patient": None,
        "gcs_check": "D",
        "infusion": "C",
        "iv_placement": "C",
        "temperature_check": "E",
        "wells_genfer_score": None,
        "equipment_fetch": None,
        "monitoring": None,
        "pulse_ox": "B",
        "bp_cuff": "C",
        "ecg_3lead": "C",
        "blood_draw_abg": None,
        "bga_durchführen": None,
        "neuro_exam": "D",
        "ecg_12lead": "C",
        "oxygen": "B",  # same letter as in every other scenario
    },
    # Every abnormal vital here comes from the low blood glucose, so the response is
    # glucose by any route; whether the route was right is rule_low_bg_route's job.
    "vital_action_map": {
        vital: ["glucose_administration", "infusion", "dextrose_tablets", "juice"]
        for vital in ("GCS", "HR", "RR", "OXY", "SYS", "MEAN", "DIA")
    },
    # ... and an infusion only counts as that response if it contains glucose
    # (Amelie Becker, Hypoglykämie 1, 6:00: a Vollelektrolytlösung is the wrong solution)
    "vital_response_requires_detail": {"infusion": "glukose"},
    "contraindicated_actions": {},
    "low_value_actions": {
        "ultrasound": "correct but not strictly required in this scenario",
    },
    "special_rules": [],
    # R13, Dr. Adams agreed on 21 Sep; Amelie Becker, Hypoglykämie 2: "Fehlend: erneute
    # Blutzuckermessungen zur Kontrolle eines möglichen Therapieerfolgs nach Glukosegabe"
    "bz_recheck_after_glucose": True,
    # Amelie Becker, Hypoglykämie 1: "Korrekte Entscheidung, da Hypoglykämie behoben ist
    # und Pat. wieder GCS 15 hat"; Hypoglykämie 2: "Pat. mit persistierender quantitativer
    # Bewusstseinsstörung (GCS < 15) muss überwacht werden -> darf nicht auf
    # Normalstation belassen werden". Other decisions (e.g. Intensivstation, which Dr.
    # Adams left uncommented twice) are shown, not judged.
    "decision_check": {
        "correct": {"Auf Station belassen": {"min_final_gcs": 15}},
        "others_wrong": False,
    },
    # Dr. Adams, Hypoglykämie Test 1 log, 7:46: "G5 zu gering dosiert besser G10, G20
    # oder G40 (8-16g Glucose sollen initial gegeben werden bei hypoglykämie
    # eines erwachsenen)". Not encoded: an upper limit - he called 100 ml of G40
    # "viel" in Test 2 but "korrekt" in Test 1, and 500 ml of G20 "korrekt".
    "glucose_infusion_check": {"min_concentration_pct": 10},
    # R12. Oral glucose is wrong only while the patient is not fully awake: Dr. Adams,
    # Hypoglykämie Test 1, 11:02: "jetzt bei GCS 15 kann auch die orale Gabe verwendet
    # werden"; Amelie Becker, Hypoglykämie 2, 12:55: "Pat. mit quantitativer
    # Bewusstseinsstörung (-> mögliche Schluckstörung, Fehlen von Schutzreflexen) und
    # kritisch niedrigem Blutzucker -> in diesem Fall ist eher eine intravenöse
    # Glukose-Gabe indiziert". An infusion without glucose before any glucose is the
    # wrong solution (Becker, Hypoglykämie 1, 6:00 and 6:50).
    "low_bg_route_check": {
        "trigger_action": "blood_glucose_measurement",
        "trigger_below": 40,
        "action": "glucose_administration",
        "wrong_route_actions": ["dextrose_tablets", "juice"],
        "wrong_route_below_gcs": 15,
        "correct_route_actions": ["infusion"],
        "correct_route_requires_detail_keyword": "glukose",
        "note": "blood glucose was critically low; oral glucose is not sufficient - "
        "IV glucose/infusion is expected instead",
    },
}

# --------------------------------------------------------------------------
# 4.4 Healthy (Level 1)
# --------------------------------------------------------------------------
HEALTHY_L1 = {
    "scenario_id": "healthy_l1",
    "display_name": "Gesunder Patient (Stufe 1)",
    "severity_level": 1,
    "expected_first_actions": ["address_patient", "check_breathing"],
    "abcde_map": {
        "address_patient": "A",
        "check_breathing": "A",
        "neuro_exam": "D",
        "chest_palpation": "B",
        "abdomen_palpation": "C",
        "abdomen_auscultation": "C",
        "heart_auscultation": "C",
        "blood_glucose_measurement": "D",
        "call_staff": None,
        "equipment_fetch": None,
        "monitoring": None,
        # Closed via unmapped_actions gaps found against real logs:
        "undress_patient": None,
        "iv_placement": "C",
        "infusion": "C",  # was missing: as in every other scenario
        "norepinephrine": "C",
        "ecg_12lead": "C",
        "bp_cuff": "C",
        "pulse_ox": "B",
        "ecg_3lead": "C",
        "blood_draw_abg": "C",
        "bga_durchführen": None,
        "temperature_check": "E",
        "gcs_check": "D",
        "pulse_check": "C",
        "recap": "C",
        "long_bone_palpation": "C",
        "repositioning": None,
        # Same letters as in every other scenario (R15: the healthy scenario
        # uses the same rubric)
        "auscultation": "B",
        "oxygen": "B",
    },
    "vital_action_map": {
        "OXY": ["oxygen"],
        "SYS": ["infusion", "norepinephrine"],
        "MEAN": ["infusion", "norepinephrine"],
        "DIA": ["infusion", "norepinephrine"],
        "HR": ["infusion", "norepinephrine"],
        "RR": ["oxygen"],
        "GCS": ["infusion", "norepinephrine"],
    },
    "contraindicated_actions": {},
    "low_value_actions": {},
    "special_rules": [],
}

# --------------------------------------------------------------------------
# 4.5 Myocardial infarction (Level 2)
# --------------------------------------------------------------------------
MYOCARDIAL_INFARCTION_L2 = {
    "scenario_id": "myocardial_infarction_l2",
    "display_name": "Myokardinfarkt (Stufe 2)",
    "severity_level": 2,
    "expected_first_actions": ["address_patient", "check_breathing"],
    "abcde_map": {
        "address_patient": "A",
        "check_breathing": "A",
        "chest_palpation": "B",
        "auscultation": "B",
        "pulse_ox": "B",
        "oxygen": "B",
        "pulse_check": "C",
        "recap": "C",
        "bp_cuff": "C",
        "ecg_3lead": "C",
        "ecg_12lead": "C",
        "iv_placement": "C",
        "infusion": "C",
        "norepinephrine": "C",  # its findings belong to C, as in hemorrhage
        "abdomen_palpation": "C",
        "abdomen_auscultation": "C",
        "heart_auscultation": "C",
        "gcs_check": "D",
        "neuro_exam": "D",
        "temperature_check": "E",
        "call_staff": None,
        "undress_patient": None,
        "equipment_fetch": None,
        "monitoring": None,
        "repositioning": None,
        "ultrasound": None,
        "defibrillator": None,
        "blood_draw_abg": None,
        "bga_durchführen": None,
        "troponin_test": None,
        "aspirin": None,
    },
    # An empty list = "checked on purpose, no response defined yet". Only blood
    # pressure has an uncontroversial response; the other vitals are near-normal
    # (HR ~100, RR 19, GCS 14-15) or borderline (SpO2 92-94 %) and need a
    # clinical decision before a response is expected.
    "vital_action_map": {
        "OXY": [],
        "SYS": ["infusion", "norepinephrine"],
        "MEAN": ["infusion", "norepinephrine"],
        "DIA": ["infusion", "norepinephrine"],
        "HR": [],
        "RR": [],
        "GCS": [],
    },
    "contraindicated_actions": {},
    "low_value_actions": {},
    "special_rules": [
        # Dr. Adams, Myokardinfarkt log, 3:13: "sollte aber erst erfolgen nach der
        # Basismonitoring (EKG, RR, Spo2)"
        {
            "type": "must_follow_any",
            "action": "ecg_12lead",
            "after": ["monitoring", "ecg_3lead", "bp_cuff", "pulse_ox"],
            "msg": "ecg12_after_basic_monitoring",
        },
        # Dr. Adams, Myokardinfarkt log, 9:36: "sollte aber vor der Gabe von blutverdünnenden
        # Medikamenten wie ASS" (the neurological exam)
        {
            "type": "must_follow_any",
            "action": "aspirin",
            "after": ["neuro_exam"],
            "msg": "neuro_exam_before_anticoagulant",
        },
    ],
    # Dr. Adams, Myokardinfarkt log, 5:41: "Falsch, Sauerstoffgabe bei SpO2 über 90% sollte
    # beim Akuten Coronarsyndrom nicht erfolgen"
    "oxygen_not_indicated_above_spo2": 90,
    # Dr. Adams, Myokardinfarkt log, 8:39: "Korrekt, Dosierung falsch, ASS 250mg als
    # Kautablette oder intravenös" (500 mg had been given)
    "max_dose_mg": {"aspirin": 250},
}

# --------------------------------------------------------------------------
# 4.6 Stroke / "Mediainfarkt rechts" (Level 2)
# --------------------------------------------------------------------------
STROKE_L2 = {
    "scenario_id": "stroke_l2",
    "display_name": "Mediainfarkt (Stufe 2)",
    "severity_level": 2,
    "expected_first_actions": ["address_patient", "check_breathing"],
    "abcde_map": {
        "address_patient": "A",
        "check_breathing": "A",
        "chest_palpation": "B",
        "auscultation": "B",
        "pulse_ox": "B",
        "oxygen": "B",
        "pulse_check": "C",
        "recap": "C",
        "bp_cuff": "C",
        "ecg_3lead": "C",
        "iv_placement": "C",
        "infusion": "C",
        "abdomen_palpation": "C",
        "abdomen_auscultation": "C",
        "heart_auscultation": "C",
        "gcs_check": "D",
        "neuro_exam": "D",
        "blood_glucose_measurement": "D",
        "temperature_check": "E",
        "ecg_12lead": "C",  # same letter as in every other scenario
        "call_staff": None,
        "undress_patient": None,
        "equipment_fetch": None,
        "monitoring": None,
        "ultrasound": None,
        "blood_draw_abg": None,
    },
    # The abnormal signs are HIGH blood pressure and a LOW respiratory rate; the
    # generic thresholds only cover low blood pressure, and no response is
    # defined for them yet, so every vital is declared with an empty list.
    "vital_action_map": {
        "OXY": [], "SYS": [], "MEAN": [], "DIA": [], "HR": [], "RR": [], "GCS": [],
    },
    "contraindicated_actions": {},
    "low_value_actions": {},
    "special_rules": [],
}


SCENARIOS = {
    cfg["scenario_id"]: cfg
    for cfg in [
        HEMORRHAGE_L3,
        PE_L2,
        HYPOGLYCEMIA_L1,
        HEALTHY_L1,
        MYOCARDIAL_INFARCTION_L2,
        STROKE_L2,
    ]
}


def get_scenario(scenario_id: str) -> dict:
    if scenario_id not in SCENARIOS:
        raise KeyError(f"Unknown scenario_id '{scenario_id}'. Available: {sorted(SCENARIOS)}")
    return SCENARIOS[scenario_id]
