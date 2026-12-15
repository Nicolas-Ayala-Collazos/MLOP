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

    def test_linearizacion_contra_la_aceleracion_del_simulador(self):
        from lab_adrc.modelo import (Parametros, _coeficientes_mecanicos,
                                     _torque_neto, linealizar_lazo_abierto)
        for datos in ({}, {"objetivo": -30, "viscosidad": 0, "limite": .1}):
            with self.subTest(datos=datos):
                p = Parametros.validar(datos)
                lazo = linealizar_lazo_abierto(p)
                j, kg = _coeficientes_mecanicos(p)
                q, u = lazo["angulo_equilibrio_rad"], lazo["torque_equilibrio_Nm"]
                eps = 1e-6

                def f(angulo, velocidad, torque):
                    return _torque_neto(angulo, velocidad, torque, 0., p.viscosidad, kg) / j

                self.assertAlmostEqual(f(q, 0., u), 0.)
                self.assertEqual(lazo["equilibrio_factible"], not datos)
                for mas, menos, esperado in (
                    (f(q+eps, 0., u), f(q-eps, 0., u), lazo["A"][1][0]),
                    (f(q, eps, u), f(q, -eps, u), lazo["A"][1][1]),
                    (f(q, 0., u+eps), f(q, 0., u-eps), lazo["B"][1][0]),
                ):
                    self.assertAlmostEqual((mas-menos)/(2*eps), esperado, places=6)

    def test_polos_y_vectores_del_informe(self):
        from lab_adrc.benchmark import benchmark
        nominal, limitado = [c["lazo_abierto_local"] for c in benchmark()["casos"]]
        self.assertEqual(nominal, limitado)
        a, modos = nominal["A"], nominal["modos"]
        self.assertAlmostEqual(modos[0]["polo_s_inv"][0], 3.6635, places=4)
        self.assertAlmostEqual(modos[1]["polo_s_inv"][0], -6.5726, places=4)
        for modo in modos:
            polo = complex(*modo["polo_s_inv"])
            vector = [complex(*par) for par in modo["vector"]]
            for fila, v in zip(a, vector):
                self.assertAlmostEqual(abs(sum(x*y for x, y in zip(fila, vector))-polo*v),
                                       0., places=8)
