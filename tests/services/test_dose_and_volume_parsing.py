import unittest

from app.services.log_parser import parse_action_log


class TestDoseAndVolumeParsing(unittest.TestCase):
    def one(self, detail):
        return parse_action_log(f"10:00:00 | 0:10 | Character | Medikament | Start | {detail}")[0]

    def test_dose_in_mg(self):
        self.assertEqual(self.one("Adrenalin 1,0 mg")["result_dose_mg"], 1.0)
        self.assertEqual(self.one("Adrenalin 1,0 mg")["action"], "epinephrine")

    def test_prepare_prefix_does_not_hide_the_dose(self):
        self.assertEqual(self.one("(Vorbereiten) Adrenalin 2,5 mg (Perfusor)")["result_dose_mg"], 2.5)

    def test_micrograms_are_not_read_as_mg(self):
        self.assertNotIn("result_dose_mg", self.one("Noradrenalin 20,0 µg"))

    def test_blood_glucose_is_not_a_dose(self):
        event = parse_action_log("10:00:00 | 0:10 | Character | Blutzucker messen | Start | 18 mg/dL")[0]
        self.assertNotIn("result_dose_mg", event)
        self.assertEqual(event["result_bz_mgdl"], 18.0)

    def test_infusion_volume_in_ml(self):
        event = parse_action_log(
            "10:00:00 | 0:10 | Character | Infusion | Start | (Gabe) Vollelektrolytlösung, 2000ml")[0]
        self.assertEqual(event["result_volume_ml"], 2000.0)

    def test_no_volume_when_absent(self):
        self.assertNotIn("result_volume_ml", self.one("Noradrenalin 20,0 µg"))


if __name__ == "__main__":
    unittest.main()
