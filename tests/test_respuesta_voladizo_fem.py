import csv
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from lab_adrc.respuesta_voladizo import ensayo


class RespuestaVoladizo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = ensayo()

    def test_referencia_estatica_y_modal(self):
        for s in self.r["resumen"]:
            self.assertAlmostEqual(s["receptancia_estatica_mm_N"], 1000*.6**3/(3*3.9375), places=6)
            self.assertLess(s["error_superposicion_pct"], 1e-4)
            for f in s["modos_cargados_hz"]:
                w = 2*math.pi*f
                self.assertAlmostEqual(s["alpha_por_s"]/(2*w)+s["beta_s"]*w/2, .02, places=10)

    def test_reduccion_y_receptancia_compleja(self):
        self.assertEqual(len(self.r["resultados"]), 1203)
        for s, masa in zip(self.r["resumen"], (0., .04, .08)):
            self.assertEqual(s["masa_punta_kg"], masa)
            self.assertLess(s["error_complejo_dos_modos_pct"], .18*s["error_complejo_un_modo_pct"])
            fs = [f for f in self.r["resultados"] if f["masa_punta_kg"] == masa]
            self.assertEqual([f["frecuencia_hz"] for f in fs], [i*.025 for i in range(401)])
            for f in fs:
                for nombre in ("fem", "un_modo", "dos_modos"):
                    a, b, h = (f[nombre+"_"+suf+"_mm_N"] for suf in ("real", "imag", "magnitud"))
                    self.assertAlmostEqual(h, math.hypot(a,b), places=8)
                    self.assertLessEqual(b, 1e-8)  # receptancia pasiva, convención exp(iωt)

    def test_cli_csv_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path, svg_path = Path(tmp)/"frf.csv", Path(tmp)/"frf.svg"
            p = subprocess.run([sys.executable, "-m", "lab_adrc.respuesta_voladizo",
                "--csv", str(csv_path), "--svg", str(svg_path)], check=True,
                capture_output=True, text=True, encoding="utf-8")
            r = json.loads(p.stdout)
            with csv_path.open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(r["version_esquema"], 1)
            self.assertEqual(len(rows), len(r["resultados"]))
            for row, expected in zip(rows, r["resultados"]):
                self.assertEqual({k: float(v) for k,v in row.items()}, expected)
            self.assertEqual(len(ElementTree.parse(svg_path).findall(".//{http://www.w3.org/2000/svg}polyline")), 5)
