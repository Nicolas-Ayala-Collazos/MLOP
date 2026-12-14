"""Contract checks for the public benchmark CLI."""
import json
import math
import subprocess
import sys
import unittest

from lab_adrc.modelo import simular


class BenchmarkTests(unittest.TestCase):
    def test_reproducible_comparison(self):
        comando = [sys.executable, "-m", "lab_adrc.benchmark"]
        salida = subprocess.check_output(comando)
        self.assertEqual(salida, subprocess.check_output(comando))
        informe = json.loads(salida)
        self.assertEqual(informe["version_esquema"], 1)
        self.assertEqual(informe["planta"], "brazo_rigido_si")
        nominal, limitado = informe["casos"]
        self.assertEqual((nominal["caso"], limitado["caso"]),
                         ("nominal", "torque_limitado"))
        self.assertEqual(nominal["dt_s"], 0.002)
        self.assertEqual({k for k in nominal["parametros"]
                          if nominal["parametros"][k] != limitado["parametros"][k]},
                         {"limite"})
        pd, adrc = (nominal["controles"][c] for c in ("PD", "ADRC"))
        self.assertIsNone(pd["recuperacion_s"])
        self.assertAlmostEqual(adrc["recuperacion_s"], 2.434, places=3)
        self.assertLess(adrc["pico_error_deg"], pd["pico_error_deg"])
        self.assertEqual(pd["saturacion_pct"], 0)
        self.assertEqual(adrc["saturacion_pct"], 0)
        p = limitado["parametros"]
        traza = simular(p)
        for c in ("PD", "ADRC"):
            self.assertIsNone(limitado["controles"][c]["recuperacion_s"])
            self.assertGreater(limitado["controles"][c]["saturacion_pct"], 95)
            for t, q, v, solicitado, aplicado, d in traza[c]["muestras"]:
                self.assertTrue(math.isfinite(q) and math.isfinite(v))
                self.assertLessEqual(abs(aplicado), p["limite"])
                if t < p["instante"]:
                    self.assertAlmostEqual(solicitado, aplicado)
