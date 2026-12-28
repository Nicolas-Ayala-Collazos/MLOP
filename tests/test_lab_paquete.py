import unittest

from scripts.verificar_paquete_lab import verificar


class TestPaqueteLab(unittest.TestCase):
    def setUp(self):
        self.report = {
            "controles": {
                "PD_base": {"rms_error_punta_en_giro_mm": 16.2254},
                "realimentacion_modal": {"rms_error_punta_en_giro_mm": 9.4008},
            }
        }

    def test_nominal(self):
        self.assertEqual(verificar(self.report)["PD_base"], 16.2254)

    def test_bad_metric_rejected(self):
        self.report["controles"]["realimentacion_modal"]["rms_error_punta_en_giro_mm"] = 9.43
        with self.assertRaises(ValueError):
            verificar(self.report)

    def test_nonfinite_rejected(self):
        self.report["controles"]["PD_base"]["rms_error_punta_en_giro_mm"] = float("nan")
        with self.assertRaises(ValueError):
            verificar(self.report)

    def test_missing_metric_rejected(self):
        del self.report["controles"]["PD_base"]
        with self.assertRaises(KeyError):
            verificar(self.report)
