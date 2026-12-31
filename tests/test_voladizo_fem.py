import csv
import json
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree
from pathlib import Path

from lab_adrc.benchmark_voladizo import beta_fundamental, ensayo, residual_continuo


class Voladizo(unittest.TestCase):
    def test_referencia_y_convergencia(self):
        r = ensayo()
        filas = r["resultados"]
        self.assertEqual(len(filas), 12)
        for f in filas:
            self.assertLess(f["residuo_relativo"], 1e-7)
            self.assertAlmostEqual(f["flecha_estatica_mm"], r["referencia"]["flecha_estatica_mm"], places=7)
        sin = [f for f in filas if f["masa_punta_kg"] == 0]
        errores = [abs(f["error_analitico_sin_carga_pct"]) for f in sin]
        self.assertTrue(all(a > b for a, b in zip(errores, errores[1:])))
        self.assertLess(errores[-1], .001)
        for carga in (.04, .08):
            fs = [f for f in filas if f["masa_punta_kg"] == carga]
            self.assertLess(abs(fs[-2]["frecuencia_fem_hz"] - fs[-1]["frecuencia_fem_hz"]), .0001)
            self.assertIsNone(fs[-1]["error_analitico_sin_carga_pct"])
        fino = [f for f in filas if f["elementos"] == 16]
        self.assertGreater(fino[0]["frecuencia_fem_hz"], fino[1]["frecuencia_fem_hz"])
        self.assertGreater(fino[1]["frecuencia_fem_hz"], fino[2]["frecuencia_fem_hz"])
        for f in fino[1:]:
            self.assertGreater(f["error_un_modo_pct"], 0)
            self.assertLess(f["error_un_modo_pct"], 1.)

    def test_solucion_continua_cargada(self):
        r = ensayo()
        self.assertEqual(r["version_esquema"], 3)
        refs = r["referencia"]["continuo_por_carga"]
        self.assertEqual(len(refs), 3)
        # Valores de referencia del problema continuo (no del FEM).
        for ref, esperado in zip(refs, (6.854348043676, 4.480963436204, 3.567225610670)):
            self.assertAlmostEqual(ref["frecuencia_analitica_hz"], esperado, places=8)
            self.assertLess(abs(residual_continuo(ref["beta"], ref["razon_masa"])), 1e-12)
            fs = [f for f in r["resultados"] if f["masa_punta_kg"] == ref["masa_punta_kg"]]
            errores = [abs(f["error_fem_analitico_pct"]) for f in fs]
            self.assertTrue(all(a > b for a, b in zip(errores, errores[1:])))
            self.assertLess(errores[-1], .001)
            for f in fs:
                self.assertEqual(f["frecuencia_analitica_hz"], ref["frecuencia_analitica_hz"])
        for mu in (-.1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                beta_fundamental(mu)

    def test_dos_modos(self):
        r = ensayo()
        for f in r["resultados"]:
            # Rayleigh-Ritz: una base ampliada no aumenta el mínimo cociente.
            self.assertGreaterEqual(f["error_dos_modos_pct"], -1e-5)
            if f["masa_punta_kg"] == 0:
                self.assertAlmostEqual(f["frecuencia_dos_modos_hz"],
                                       f["frecuencia_fem_hz"], places=6)
            else:
                self.assertGreater(f["error_dos_modos_pct"], 0)
                self.assertLess(f["error_dos_modos_pct"], f["error_un_modo_pct"])
                self.assertLess(f["error_dos_modos_pct"], .13)
        fino = [f for f in r["resultados"] if f["elementos"] == 16]
        for f in fino[1:]:
            self.assertLess(f["error_dos_modos_pct"]/f["error_un_modo_pct"], .17)

    def test_exportacion_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            tabla, modos = Path(tmp)/"convergencia.csv", Path(tmp)/"modos.csv"
            svg = Path(tmp)/"voladizo.svg"
            proc = subprocess.run([sys.executable, "-m", "lab_adrc.benchmark_voladizo",
                                   "--csv", str(tabla), "--modos", str(modos), "--svg", str(svg)],
                                  check=True, capture_output=True, text=True, encoding="utf-8")
            r = json.loads(proc.stdout)
            raiz = ElementTree.parse(svg).getroot()
            self.assertEqual(len(raiz.findall(".//{http://www.w3.org/2000/svg}polyline")), 3)
            with tabla.open(encoding="utf-8", newline="") as f:
                filas = list(csv.DictReader(f))
            with modos.open(encoding="utf-8", newline="") as f:
                formas = list(csv.DictReader(f))
            self.assertEqual(len(filas), 12)
            self.assertEqual(len(formas), 51)
            for f, j in zip(filas, r["resultados"]):
                self.assertEqual(float(f["frecuencia_fem_hz"]), j["frecuencia_fem_hz"])
                self.assertEqual(float(f["frecuencia_analitica_hz"]), j["frecuencia_analitica_hz"])
                self.assertEqual(float(f["error_fem_analitico_pct"]), j["error_fem_analitico_pct"])
                self.assertEqual(float(f["frecuencia_dos_modos_hz"]), j["frecuencia_dos_modos_hz"])
                self.assertEqual(float(f["error_dos_modos_pct"]), j["error_dos_modos_pct"])
            for carga in (0., .04, .08):
                nodos = [f for f in formas if float(f["masa_punta_kg"]) == carga]
                self.assertEqual(len(nodos), 17)
                self.assertEqual(float(nodos[0]["phi_desplazamiento"]), 0.)
                self.assertEqual(float(nodos[0]["phi_pendiente_por_m"]), 0.)
                self.assertAlmostEqual(float(nodos[-1]["phi_desplazamiento"]), 1.)
                self.assertAlmostEqual(float(nodos[-1]["x_m"]), .60)
