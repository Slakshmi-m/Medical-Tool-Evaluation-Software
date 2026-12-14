"""Tests for app.services.log_parser -- raw text -> structured events,
Vital Log / Patient Talk Log extraction, header parsing, scenario
auto-detection, and the action-normalization/disambiguation helpers."""

import unittest

from app.services.log_parser import (
    _disambiguate_generic_action,
    decision_event,
    detect_scenario_id,
    normalize_action,
    parse_action_log,
    parse_header,
    parse_patient_talk_log,
    parse_vital_log,
    reassemble_wrapped_lines,
)


class TestNormalizeAction(unittest.TestCase):
    def test_known_alias_maps_correctly(self):
        self.assertEqual(normalize_action("Blutdruckmanschette"), "bp_cuff")

    def test_case_insensitive(self):
        self.assertEqual(normalize_action("GCS"), "gcs_check")
        self.assertEqual(normalize_action("gcs"), "gcs_check")

    def test_strips_parenthetical_qualifier(self):
        self.assertEqual(normalize_action("NPC beauftragen (extra)"), "call_staff")

    def test_unknown_action_falls_back_to_slugified_form(self):
        self.assertEqual(normalize_action("Some New Thing"), "some_new_thing")

    def test_slash_in_unknown_action_replaced(self):
        self.assertEqual(normalize_action("Foo/Bar"), "foo_bar")

    def test_airway_management_alias(self):
        self.assertEqual(normalize_action("Atemwegssicherung"), "airway_management")

    def test_transfusion_alias(self):
        self.assertEqual(normalize_action("Transfusion einleiten"), "transfusion")

    def test_troponin_test_alias(self):
        self.assertEqual(normalize_action("Troponin T messen"), "troponin_test")


class TestDisambiguateGenericAction(unittest.TestCase):
    def test_palpation_thorax(self):
        result = _disambiguate_generic_action(
            "palpation_unspecified", "Palpation", "Thorax korrekt"
        )
        self.assertEqual(result, "chest_palpation")

    def test_palpation_picks_earliest_keyword_not_first_rule(self):
        """Regression test for the real bug: 'Abdomen ... Thorax' in one
        comment must resolve to abdomen (the actual site, mentioned
        first), not thorax (mentioned later as advice)."""
        detail = "Abdomen korrekt, besser vorher Untersuchung des Thorax"
        result = _disambiguate_generic_action("palpation_unspecified", "Palpation", detail)
        self.assertEqual(result, "abdomen_palpation")

    def test_medikament_ketamin(self):
        result = _disambiguate_generic_action(
            "medication_unspecified", "Medikament", "Ketamin-S 85mg"
        )
        self.assertEqual(result, "ketamine")

    def test_non_generic_action_passthrough(self):
        result = _disambiguate_generic_action("bp_cuff", "Blutdruckmanschette", "Anlage rechts")
        self.assertEqual(result, "bp_cuff")

    def test_palpation_long_bone(self):
        result = _disambiguate_generic_action(
            "palpation_unspecified", "Palpation", "Langer Röhrenknochen korrekt"
        )
        self.assertEqual(result, "long_bone_palpation")

    def test_palpation_pelvis(self):
        result = _disambiguate_generic_action(
            "palpation_unspecified", "Palpation", "Becken stabil"
        )
        self.assertEqual(result, "pelvis_palpation")

    def test_medikament_aspirin(self):
        result = _disambiguate_generic_action(
            "medication_unspecified", "Medikament", "Aspirin 500mg"
        )
        self.assertEqual(result, "aspirin")

    def test_medikament_ppsb(self):
        result = _disambiguate_generic_action(
            "medication_unspecified", "Medikament", "PPSB 1000 IE"
        )
        self.assertEqual(result, "ppsb")

    def test_no_keyword_match_falls_back_to_original_code(self):
        result = _disambiguate_generic_action("palpation_unspecified", "Palpation", "stabil")
        self.assertEqual(result, "palpation_unspecified")


class TestReassembleWrappedLines(unittest.TestCase):
    def test_single_line_entries_unchanged(self):
        text = (
            "11:05:54 | 0:02 | Diane | GCS | Start |\n11:05:58 | 0:06 | Diane | GCS | Stop | GCS 12"
        )
        entries = reassemble_wrapped_lines(text)
        self.assertEqual(len(entries), 2)

    def test_wrapped_continuation_joined_onto_previous_entry(self):
        text = "11:05:54 | 0:02 | Diane | NPC beauftragen | Start | NPC rufen: Pflege \n(Sascha)korrekt"
        entries = reassemble_wrapped_lines(text)
        self.assertEqual(len(entries), 1)
        self.assertIn("(Sascha)korrekt", entries[0])

    def test_stops_at_vital_log_section(self):
        text = (
            "11:05:54 | 0:02 | Diane | GCS | Start |\n"
            "Vital Log:\n"
            "Uhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA\n"
            "11:06:00 | 0:08 | 13 | 87 | 26 | 93 | 82 | 94 | 67"
        )
        entries = reassemble_wrapped_lines(text)
        self.assertEqual(len(entries), 1)

    def test_stops_at_voice_control_log_section(self):
        text = (
            "11:05:54 | 0:02 | Diane | GCS | Start |\n"
            "Voice Control Log:\n"
            "11:06:00 | 0:08 | some voice command"
        )
        entries = reassemble_wrapped_lines(text)
        self.assertEqual(len(entries), 1)


class TestParseActionLog(unittest.TestCase):
    def test_parses_basic_fields(self):
        text = "11:05:54 | 0:02 | Diane | Puls messen | Start | Radialis"
        events = parse_action_log(text)
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual(e["time_s"], 2)
        self.assertEqual(e["actor"], "Diane")
        self.assertEqual(e["action"], "pulse_check")
        self.assertEqual(e["action_raw"], "Puls messen")
        self.assertEqual(e["status"], "start")
        self.assertEqual(e["detail"], "Radialis")

    def test_recognizes_all_status_values(self):
        text = "\n".join(
            [
                "11:00:00 | 0:00 | Diane | X | Start |",
                "11:00:05 | 0:05 | Diane | X | Stop |",
                "11:00:10 | 0:10 | Diane | X | Cancel |",
                "11:00:15 | 0:15 | Diane | X | Abbrechen |",
                "11:00:20 | 0:20 | Diane | X | Warning |",
                "11:00:25 | 0:25 | Diane | X | Info |",
            ]
        )
        events = parse_action_log(text)
        self.assertEqual(len(events), 6)
        statuses = {e["status"] for e in events}
        self.assertEqual(statuses, {"start", "stop", "cancel", "abbrechen", "warning", "info"})

    def test_extracts_gcs_result(self):
        text = "11:05:54 | 0:02 | Diane | GCS | Stop | GCS 12"
        events = parse_action_log(text)
        self.assertEqual(events[0]["result_gcs"], 12)

    def test_extracts_blood_glucose_result(self):
        text = "11:05:54 | 0:02 | Diane | Blutzucker messen | Stop | 18 mg/dl"
        events = parse_action_log(text)
        self.assertEqual(events[0]["result_bz_mgdl"], 18.0)

    def test_blood_glucose_result_handles_comma_decimal(self):
        text = "11:05:54 | 0:02 | Diane | Blutzucker messen | Stop | 18,5 mg/dl"
        events = parse_action_log(text)
        self.assertEqual(events[0]["result_bz_mgdl"], 18.5)

    def test_events_sorted_by_time(self):
        text = (
            "11:05:10 | 0:10 | Diane | GCS | Start |\n"
            "11:05:02 | 0:02 | Diane | Puls messen | Start |"
        )
        events = parse_action_log(text)
        self.assertEqual([e["time_s"] for e in events], [2, 10])

    def test_unparseable_lines_skipped_not_raised(self):
        text = "this is not a log line\n11:05:54 | 0:02 | Diane | GCS | Start |"
        events = parse_action_log(text)
        self.assertEqual(len(events), 1)

    def test_carry_forward_disambiguation_from_start_to_stop(self):
        text = (
            "11:05:00 | 0:00 | Diane | Palpation | Start | Abdomen\n"
            "11:05:05 | 0:05 | Diane | Palpation | Stop | weich"
        )
        events = parse_action_log(text)
        self.assertEqual(events[0]["action"], "abdomen_palpation")
        self.assertEqual(events[1]["action"], "abdomen_palpation")
        self.assertTrue(events[1].get("disambiguated_from_prior_event"))


class TestParseHeader(unittest.TestCase):
    def test_extracts_known_fields(self):
        text = "Modul: Station\nPatient: Blutung (Stufe 3)\nDauer: 6:56\n\nAktion Log:\n11:05:54 | 0:02 | Diane | GCS | Start |"
        header = parse_header(text)
        self.assertEqual(header["Modul"], "Station")
        self.assertEqual(header["Patient"], "Blutung (Stufe 3)")
        self.assertEqual(header["Dauer"], "6:56")

    def test_stops_at_first_log_line(self):
        text = "Patient: Blutung (Stufe 3)\n11:05:54 | 0:02 | Diane | GCS | Start |\nDauer: 6:56"
        header = parse_header(text)
        self.assertNotIn("Dauer", header)


class TestDetectScenarioId(unittest.TestCase):
    def test_hemorrhage(self):
        text = "Patient: Blutung (Stufe 3)"
        self.assertEqual(detect_scenario_id(text), "hemorrhage_l3")

    def test_pulmonary_embolism(self):
        text = "Patient: Lungenarterienembolie (Stufe 2)"
        self.assertEqual(detect_scenario_id(text), "pe_l2")

    def test_hypoglycemia(self):
        text = "Patient: Hypoglykämie (Stufe 1)"
        self.assertEqual(detect_scenario_id(text), "hypoglycemia_l1")

    def test_healthy(self):
        text = "Patient: Gesund (Stufe 1)"
        self.assertEqual(detect_scenario_id(text), "healthy_l1")

    def test_myocardial_infarction_via_myokardinfarkt(self):
        text = "Patient: Myokardinfarkt (Stufe 2)"
        self.assertEqual(detect_scenario_id(text), "myocardial_infarction_l2")

    def test_myocardial_infarction_via_herzinfarkt(self):
        text = "Patient: Herzinfarkt (Stufe 2)"
        self.assertEqual(detect_scenario_id(text), "myocardial_infarction_l2")

    def test_stroke_via_mediainfarkt(self):
        text = "Patient: Mediainfarkt rechts (Stufe 2)"
        self.assertEqual(detect_scenario_id(text), "stroke_l2")

    def test_stroke_via_schlaganfall(self):
        text = "Patient: Schlaganfall (Stufe 2)"
        self.assertEqual(detect_scenario_id(text), "stroke_l2")

    def test_returns_none_when_no_match(self):
        text = "Patient: Something Unrecognized (Stufe 9)"
        self.assertIsNone(detect_scenario_id(text))


class TestParseVitalLog(unittest.TestCase):
    def test_parses_rows_correctly(self):
        text = (
            "Vital Log:\n"
            "Uhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA\n"
            "15:57:41 | 0:40 | 13 | 87 | 26 | 93 | 82 | 94 | 67"
        )
        readings = parse_vital_log(text)
        self.assertEqual(len(readings), 1)
        r = readings[0]
        self.assertEqual(r["time_s"], 40)
        self.assertEqual(r["GCS"], 13)
        self.assertEqual(r["HR"], 87)
        self.assertEqual(r["OXY"], 93)

    def test_returns_empty_list_when_no_section(self):
        text = "11:05:54 | 0:02 | Diane | GCS | Start |"
        self.assertEqual(parse_vital_log(text), [])

    def test_stops_at_patient_talk_log(self):
        text = (
            "Vital Log:\n"
            "Uhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA\n"
            "15:57:41 | 0:40 | 13 | 87 | 26 | 93 | 82 | 94 | 67\n"
            "Patient Talk Log:\n"
            "15:57:39 | 0:38 | Ich habe Schmerzen."
        )
        readings = parse_vital_log(text)
        self.assertEqual(len(readings), 1)

    def test_stops_at_voice_control_log(self):
        text = (
            "Vital Log:\n"
            "Uhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA\n"
            "15:57:41 | 0:40 | 13 | 87 | 26 | 93 | 82 | 94 | 67\n"
            "Voice Control Log:\n"
            "15:57:50 | 0:49 | some command"
        )
        readings = parse_vital_log(text)
        self.assertEqual(len(readings), 1)

    def test_trailing_free_text_line_skipped(self):
        text = (
            "Vital Log:\n"
            "Uhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA\n"
            "15:57:41 | 0:40 | 13 | 87 | 26 | 93 | 82 | 94 | 67\n"
            "Patient allzeit stabil"
        )
        readings = parse_vital_log(text)
        self.assertEqual(len(readings), 1)


class TestParsePatientTalkLog(unittest.TestCase):
    def test_parses_entries(self):
        text = "Patient Talk Log:\n15:57:39 | 0:38 | Ich habe gar keine Kraft mehr."
        entries = parse_patient_talk_log(text)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["time_s"], 38)
        self.assertEqual(entries[0]["text"], "Ich habe gar keine Kraft mehr.")

    def test_returns_empty_list_when_no_section(self):
        text = "11:05:54 | 0:02 | Diane | GCS | Start |"
        self.assertEqual(parse_patient_talk_log(text), [])

    def test_stops_at_vital_log(self):
        text = (
            "Patient Talk Log:\n"
            "15:57:39 | 0:38 | Ich habe Schmerzen.\n"
            "Vital Log:\n"
            "Uhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA"
        )
        entries = parse_patient_talk_log(text)
        self.assertEqual(len(entries), 1)

    def test_stops_at_voice_control_log(self):
        text = (
            "Patient Talk Log:\n"
            "15:57:39 | 0:38 | Ich habe Schmerzen.\n"
            "Voice Control Log:\n"
            "15:57:50 | 0:49 | some command"
        )
        entries = parse_patient_talk_log(text)
        self.assertEqual(len(entries), 1)


class TestCancelledActions(unittest.TestCase):
    """A Start the game stopped ("Abbrechen") did not happen (Becker)."""

    def test_start_followed_by_abbrechen_is_cancelled(self):
        text = "\n".join(
            [
                "11:00:00 | 0:10 | Diane | Sauerstoff geben | Start | 10 l/min",
                "11:00:02 | 0:12 | Diane | Sauerstoff geben | Abbrechen | Gegenstand nicht vorhanden",
                "11:00:30 | 0:40 | Diane | Sauerstoff geben | Start | 10 l/min",
            ]
        )
        events = parse_action_log(text)
        self.assertTrue(events[0]["cancelled"])
        self.assertEqual(events[0]["cancel_reason"], "Gegenstand nicht vorhanden")
        self.assertNotIn("cancelled", events[2])

    def test_start_followed_by_stop_is_not_cancelled(self):
        text = "\n".join(
            [
                "11:00:00 | 0:10 | Diane | Puls messen | Start |",
                "11:00:05 | 0:15 | Diane | Puls messen | Stop | 90",
            ]
        )
        self.assertNotIn("cancelled", parse_action_log(text)[0])

    def test_cancelled_npc_line_also_cancels_the_order(self):
        text = "\n".join(
            [
                "11:00:00 | 0:10 | Diane | NPC beauftragen | Start | Kim -> Gabe Traubenzucker/Saft |",
                "11:00:01 | 0:10 | Kim | Gabe Traubenzucker/Saft | Start |",
                "11:00:03 | 0:12 | Kim | Gabe Traubenzucker/Saft | Abbrechen | Kein Zucker gefunden",
            ]
        )
        order, npc, _ = parse_action_log(text)
        self.assertTrue(npc["cancelled"])
        self.assertTrue(order["cancelled"])
        self.assertEqual(order["cancel_reason"], "Kein Zucker gefunden")


class TestAuscultationSites(unittest.TestCase):
    def test_lung_heart_and_abdomen_are_told_apart(self):
        for detail, code in (
            ("Lunge beidseits belüftet", "auscultation"),
            ("Herz rhythmisch", "heart_auscultation"),
            ("Abdomen Darmgeräusche", "abdomen_auscultation"),
        ):
            with self.subTest(detail=detail):
                text = f"11:00:00 | 0:10 | Diane | Auskultation | Start | {detail}"
                self.assertEqual(parse_action_log(text)[0]["action"], code)


class TestDecisionEvent(unittest.TestCase):
    EVENTS = [{"time_s": 30, "actor": "Leonid"}, {"time_s": 400, "actor": "Kim"}]

    def test_decision_at_the_end_of_the_session(self):
        e = decision_event({"Entscheidung": "OP", "Dauer": "8:00"}, self.EVENTS)
        self.assertEqual(
            (e["time_s"], e["actor"], e["action"], e["status"], e["detail"]),
            (480, "Leonid", "decision", "start", "OP"),
        )

    def test_never_before_the_last_action(self):
        e = decision_event({"Entscheidung": "OP", "Dauer": "5:00"}, self.EVENTS)
        self.assertEqual(e["time_s"], 400)
        e = decision_event({"Entscheidung": "OP"}, self.EVENTS)
        self.assertEqual(e["time_s"], 400)

    def test_no_decision_no_line(self):
        self.assertIsNone(decision_event({}, self.EVENTS))
        self.assertIsNone(decision_event({"Entscheidung": "-"}, self.EVENTS))
        self.assertIsNone(decision_event({"Entscheidung": "OP"}, []))


if __name__ == "__main__":
    unittest.main()
