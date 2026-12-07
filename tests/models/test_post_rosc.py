"""Tests for the return of spontaneous circulation (ROSC) in
app.models.resuscitation: recognising it, ending the arrest phase there, and the
ERC Guidelines 2025 immediate-treatment checks after it."""

import unittest

from app.models.resuscitation import (
    detect_arrest,
    evaluate_post_rosc,
    evaluate_resuscitation,
    phase_at,
)
from app.models.scenario_config import POST_ROSC_MIN_OBSERVATION_S
from tests.helpers import ev
from tests.models.test_resuscitation import reading

# Arrest at 60, circulation back from 120 on, log until 420 (5 min after the ROSC)
ARREST = [reading(0), reading(30), reading(60, RR=0, SYS=10), reading(90, RR=0, SYS=10)]


def after_rosc(**vitals):
    return [reading(t, **vitals) for t in range(120, 421, 30)]


def msgs(findings):
    return {f["msg"] for f in findings}


# Everything the ERC immediate treatment asks for, done after the ROSC at 120
GOOD = [
    ev(10, "iv_placement"),
    ev(65, "cpr"),
    ev(130, "ecg_12lead"),
    ev(140, "temperature_check", detail="36,8°C"),
]


class TestDetectRosc(unittest.TestCase):
    def test_circulation_back_until_the_end_is_a_rosc(self):
        arrest = detect_arrest([], ARREST + after_rosc())
        self.assertEqual(arrest["rosc"]["time_s"], 120)
        self.assertEqual(arrest["rosc"]["vitals"], {"HR": 80, "SYS": 120, "RR": 16})
        self.assertEqual(
            arrest["rosc"]["reason"], "HR 80, systolic 120, RR 16 (first reading 2:00)"
        )

    def test_no_rosc_while_the_patient_stays_in_arrest(self):
        self.assertIsNone(detect_arrest([], ARREST)["rosc"])

    def test_a_single_reading_with_circulation_is_not_enough(self):
        self.assertIsNone(detect_arrest([], ARREST + [reading(120)])["rosc"])

    def test_two_readings_are_enough(self):
        self.assertEqual(
            detect_arrest([], ARREST + [reading(120), reading(150)])["rosc"]["time_s"], 120
        )

    def test_circulation_lost_again_is_still_the_arrest(self):
        vitals = ARREST + [
            reading(120),
            reading(150),
            reading(180, RR=0),
            reading(210),
            reading(240),
        ]
        self.assertEqual(detect_arrest([], vitals)["rosc"]["time_s"], 210)

    def test_a_reading_without_heart_rate_or_pressure_is_no_circulation(self):
        vitals = ARREST + [reading(120, HR=None), reading(150, SYS=None)]
        self.assertIsNone(detect_arrest([], vitals)["rosc"])

    def test_without_a_vital_log_there_is_no_rosc(self):
        self.assertIsNone(detect_arrest([ev(10, "cpr")], None)["rosc"])

    def test_phases(self):
        arrest = detect_arrest([], ARREST + after_rosc())
        self.assertEqual(
            [phase_at(arrest, t) for t in (59, 60, 119, 120)],
            [None, "arrest", "arrest", "post_rosc"],
        )
        self.assertIsNone(phase_at(None, 500))


class TestArrestPhaseEndsAtRosc(unittest.TestCase):
    def setUp(self):
        self.vitals = ARREST + after_rosc()
        self.arrest = detect_arrest([], self.vitals)

    def test_adrenaline_after_the_rosc_is_wrong_again(self):
        events = GOOD + [
            ev(70, "epinephrine", result_dose_mg=1.0),
            ev(200, "epinephrine", result_dose_mg=1.0),
        ]
        findings = evaluate_resuscitation(events, self.vitals, self.arrest)
        self.assertIn(
            ("adrenaline_with_circulation", 200), {(f["msg"], f["time_s"]) for f in findings}
        )
        self.assertNotIn(
            ("adrenaline_with_circulation", 70), {(f["msg"], f["time_s"]) for f in findings}
        )

    def test_the_adrenaline_schedule_ends_at_the_rosc(self):
        events = GOOD + [ev(70, "epinephrine", result_dose_mg=1.0)]
        findings = evaluate_resuscitation(events, self.vitals, self.arrest)
        self.assertNotIn("adrenaline_overdue", msgs(findings))

    def test_noradrenaline_after_the_rosc_is_not_an_arrest_error(self):
        events = GOOD + [
            ev(
                100,
                "infusion",
                detail="(Gabe) Vollelektrolytlösung, 1000ml",
                result_volume_ml=1000.0,
            ),
            ev(200, "norepinephrine"),
        ]
        findings = evaluate_resuscitation(events, self.vitals, self.arrest)
        self.assertNotIn("norepinephrine_in_arrest", msgs(findings))
        self.assertNotIn("fluids_before_norepinephrine", msgs(findings))

    def test_noradrenaline_after_the_rosc_still_needs_fluids_first(self):
        findings = evaluate_resuscitation(
            GOOD + [ev(200, "norepinephrine")], self.vitals, self.arrest
        )
        self.assertIn("fluids_before_norepinephrine", msgs(findings))


class TestPostRoscChecks(unittest.TestCase):
    def check(self, events, **vitals):
        all_vitals = ARREST + after_rosc(**vitals)
        arrest = detect_arrest(events, all_vitals)
        return evaluate_post_rosc(events, all_vitals, arrest, 420)

    def test_everything_done_gives_no_finding(self):
        self.assertEqual(self.check(GOOD), [])

    def test_findings_sit_on_the_rosc_marker(self):
        finding = self.check([e for e in GOOD if e["action"] != "ecg_12lead"])[0]
        self.assertEqual(
            (finding["code"], finding["time_s"], finding["marker"]), ("OMISSION", 120, "rosc")
        )
        self.assertTrue(finding["on_marker"])

    def test_12_lead_ecg_must_come_after_the_rosc(self):
        events = [ev(30, "ecg_12lead") if e["action"] == "ecg_12lead" else e for e in GOOD]
        self.assertEqual(msgs(self.check(events)), {"rosc_ecg12_missing"})

    def test_iv_access_from_before_the_arrest_counts(self):
        self.assertNotIn("rosc_iv_missing", msgs(self.check(GOOD)))

    def test_no_iv_access_at_all(self):
        events = [e for e in GOOD if e["action"] != "iv_placement"]
        self.assertEqual(msgs(self.check(events)), {"rosc_iv_missing"})

    def test_an_infusion_shows_iv_access(self):
        events = [e for e in GOOD if e["action"] != "iv_placement"] + [
            ev(150, "infusion", detail="(Gabe) NaCl")
        ]
        self.assertEqual(self.check(events), [])

    def test_low_spo2_without_oxygen(self):
        finding = next(f for f in self.check(GOOD, OXY=90) if f["msg"] == "rosc_spo2_low")
        self.assertEqual(finding["params"], {"spo2": 90, "time_s": 120, "minimum": 94})

    def test_low_spo2_with_oxygen_still_on_from_before(self):
        events = GOOD + [ev(20, "oxygen", detail="Anlage Nasenbrille")]
        self.assertNotIn("rosc_spo2_low", msgs(self.check(events, OXY=90)))

    def test_low_spo2_with_oxygen_taken_off_before(self):
        events = GOOD + [
            ev(20, "oxygen", detail="Anlage Nasenbrille"),
            ev(50, "oxygen", detail="Entfernen Nasenbrille"),
        ]
        self.assertIn("rosc_spo2_low", msgs(self.check(events, OXY=90)))

    def test_low_spo2_with_oxygen_given_later(self):
        events = GOOD + [ev(300, "oxygen", detail="Anlage Sauerstoffmaske")]
        self.assertNotIn("rosc_spo2_low", msgs(self.check(events, OXY=90)))

    def test_94_percent_is_on_target(self):
        self.assertNotIn("rosc_spo2_low", msgs(self.check(GOOD, OXY=94)))

    def test_low_pressure_without_fluids_or_noradrenaline(self):
        finding = next(f for f in self.check(GOOD, SYS=95) if f["msg"] == "rosc_sys_low")
        self.assertEqual(finding["params"], {"sys": 95, "time_s": 120, "minimum": 100})

    def test_100_mmhg_is_not_above_the_target(self):
        self.assertIn("rosc_sys_low", msgs(self.check(GOOD, SYS=100)))

    def test_fluids_during_the_cpr_count(self):
        events = GOOD + [ev(80, "infusion", detail="(Gabe) Vollelektrolytlösung, 2000ml")]
        self.assertNotIn("rosc_sys_low", msgs(self.check(events, SYS=95)))

    def test_fluids_before_the_arrest_do_not_count(self):
        events = GOOD + [ev(20, "infusion", detail="(Gabe) Vollelektrolytlösung, 2000ml")]
        self.assertIn("rosc_sys_low", msgs(self.check(events, SYS=95)))

    def test_noradrenaline_counts_but_not_its_preparation(self):
        self.assertNotIn(
            "rosc_sys_low", msgs(self.check(GOOD + [ev(200, "norepinephrine")], SYS=95))
        )
        prepared = GOOD + [ev(200, "norepinephrine", detail="(Vorbereiten) Noradrenalin")]
        self.assertIn("rosc_sys_low", msgs(self.check(prepared, SYS=95)))

    def test_glucose_is_not_fluid_resuscitation(self):
        events = GOOD + [ev(200, "infusion", detail="(Gabe) Glukose 10%")]
        self.assertIn("rosc_sys_low", msgs(self.check(events, SYS=95)))

    def test_unconscious_without_advanced_airway(self):
        finding = next(f for f in self.check(GOOD, GCS=3) if f["msg"] == "rosc_airway_missing")
        self.assertEqual(finding["params"], {"gcs": 3, "maximum": 8})

    def test_tube_placed_during_the_cpr_counts(self):
        events = GOOD + [ev(80, "intubation", detail="Anlage")]
        self.assertNotIn("rosc_airway_missing", msgs(self.check(events, GCS=3)))

    def test_cancelled_intubation_does_not_count(self):
        events = GOOD + [
            ev(80, "intubation", detail="Anlage"),
            ev(80, "intubation", status="abbrechen", detail="Patient wird schon beatmet"),
        ]
        self.assertIn("rosc_airway_missing", msgs(self.check(events, GCS=3)))

    def test_tube_removed_and_not_replaced(self):
        events = GOOD + [
            ev(80, "intubation", detail="Anlage"),
            ev(100, "intubation", detail="Entfernen"),
        ]
        self.assertIn("rosc_airway_missing", msgs(self.check(events, GCS=3)))

    def test_conscious_patient_needs_no_tube(self):
        self.assertNotIn("rosc_airway_missing", msgs(self.check(GOOD, GCS=9)))

    def test_temperature_must_be_measured_after_the_rosc(self):
        events = [
            ev(30, "temperature_check") if e["action"] == "temperature_check" else e for e in GOOD
        ]
        self.assertEqual(msgs(self.check(events)), {"rosc_temperature_missing"})

    def test_nothing_judged_when_the_log_ends_soon_after_the_rosc(self):
        vitals = ARREST + [reading(120), reading(150)]
        arrest = detect_arrest([], vitals)
        end = 120 + POST_ROSC_MIN_OBSERVATION_S - 1
        self.assertEqual(evaluate_post_rosc([], vitals, arrest, end), [])
        self.assertTrue(evaluate_post_rosc([], vitals, arrest, end + 1))


if __name__ == "__main__":
    unittest.main()
