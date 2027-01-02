import unittest

from scripts.verificar_paquete_lab import verificar, verificar_voladizo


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

class TestPaqueteVoladizo(unittest.TestCase):
    def setUp(self):
        # Synthetic checker fixture; no NumPy on the QA host.
        self.report = {"version_esquema": 3, "resultados": []}
        for n in (2, 4, 8, 16):
            for masa, hz in ((0., 6.85434804), (.04, 4.48096344), (.08, 3.56722561)):
                self.report["resultados"].append(dict(
                    elementos=n, masa_punta_kg=masa, frecuencia_analitica_hz=hz,
                    frecuencia_fem_hz=hz, frecuencia_un_modo_hz=hz*(1.004 if masa else 1),
                    frecuencia_dos_modos_hz=hz*(1.001 if masa else 1),
                    flecha_estatica_mm=1.82857143, residuo_relativo=1e-10))

    def test_nominal(self):
        self.assertEqual(set(verificar_voladizo(self.report)), {0., .04, .08})

    def test_duplicate_case_rejected(self):
        self.report["resultados"][-1] = self.report["resultados"][0].copy()
        with self.assertRaises(ValueError):
            verificar_voladizo(self.report)

    def test_bad_two_mode_rejected(self):
        self.report["resultados"][-1]["frecuencia_dos_modos_hz"] = 4.
        with self.assertRaises(ValueError):
            verificar_voladizo(self.report)

    def test_nonfinite_reference_rejected(self):
        self.report["resultados"][0]["frecuencia_analitica_hz"] = float("nan")
        with self.assertRaises(ValueError):
            verificar_voladizo(self.report)

    def test_wrong_schema_rejected(self):
        self.report["version_esquema"] = 2
        with self.assertRaises(ValueError):
            verificar_voladizo(self.report)
