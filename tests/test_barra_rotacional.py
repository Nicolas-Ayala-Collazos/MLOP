import csv
import math
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np

from pathlib import Path

from lab_adrc.barra_rotacional import Barra, ensayo, planta, referencia


class BarraRotacionalTest(unittest.TestCase):
    def test_matrices_pasivas_y_acoplamiento(self):
        M, D, K, A, B = planta(Barra())
        np.testing.assert_allclose(M, M.T)
        assert min(np.linalg.eigvalsh(M)) > 0
        assert M[0, 1] > 0 and B[3] < 0  # al acelerar la base la punta queda atrás
        assert K[1, 1] > 0 and K[0, 0] == 0
        assert np.linalg.eigvalsh(D).min() >= 0
        x = np.array([.1, .006, .2, -.01])
        u = .1
        dx = A @ x + B*u
        potencia = x[2:] @ M @ dx[2:] + x[:2] @ K @ dx[:2]
        self.assertAlmostEqual(potencia, u*x[2] - x[2:] @ D @ x[2:])


    def test_referencia_continua_y_ensayo_nominal(self):
        assert referencia(0, .4, 1.5) == (0., 0., 0.)
        assert referencia(1.5, .4, 1.5) == (.4, 0., 0.)
        datos = ensayo()
        pd, modal = (datos["controles"][n] for n in ("PD_base", "realimentacion_modal"))
        assert modal["rms_error_punta_en_giro_mm"] < .8*pd["rms_error_punta_en_giro_mm"]
        assert modal["pico_flexion_despues_mm"] < pd["pico_flexion_despues_mm"]
        assert all(x[0] < 0 for x in modal["polos"])
        self.assertAlmostEqual(modal["muestras"][-1]["punta_deg"], 45., delta=.15)
        assert pd["saturacion_pct"] == modal["saturacion_pct"] == 0


    def test_limite_y_simetria_del_modelo_horizontal(self):
        p = Barra(limite_nm=.05)
        a, b = (ensayo(p, objetivo_deg=s*45.)["controles"]["realimentacion_modal"] for s in (1, -1))
        assert a["saturacion_pct"] > 0
        assert a["pico_torque_nm"] <= p.limite_nm
        self.assertAlmostEqual(a["rms_error_punta_en_giro_mm"], b["rms_error_punta_en_giro_mm"])
        self.assertAlmostEqual(a["muestras"][100]["punta_y_m"], -b["muestras"][100]["punta_y_m"])
        with self.assertRaises(ValueError):
            ensayo(p, paso_s=.02)


    def test_cli_exporta_grafica_y_telemetria(self):
        directorio = tempfile.TemporaryDirectory()
        self.addCleanup(directorio.cleanup)
        tmp_path = Path(directorio.name)
        csv_path, svg_path = tmp_path/"muestras.csv", tmp_path/"giro.svg"
        r = subprocess.run([sys.executable, "-m", "lab_adrc.barra_rotacional",
                            "--csv", str(csv_path), "--svg", str(svg_path)],
                           capture_output=True, text=True, check=True)
        informe = json.loads(r.stdout)
        self.assertEqual(informe["planta"], "barra_flexible_rotacional_horizontal")
        assert ET.parse(svg_path).getroot().tag.endswith("}svg")
        with csv_path.open(encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
        assert {x["control"] for x in filas} == {"PD_base", "realimentacion_modal"}
        assert filas[0]["punta_x_m"] == "0.6"

        # Audit the public export independently of ensayo() and error_punta_mm.
        self.assertEqual(set(informe["controles"]), {f["control"] for f in filas})
        for nombre, metricas in informe["controles"].items():
            with self.subTest(control=nombre):
                muestras = [f for f in filas if f["control"] == nombre]
                durante = [f for f in muestras if 0.0 <= float(f["t_s"]) <= 1.5]
                despues = [f for f in muestras if 1.5 < float(f["t_s"]) <= 2.5]
                self.assertEqual(len(durante), 751)
                self.assertEqual(len(despues), 500)
                self.assertEqual(float(durante[-1]["t_s"]), 1.5)
                errores_mm = []
                for f in durante:
                    referencia_rad = math.radians(float(f["referencia_deg"]))
                    dx = float(f["punta_x_m"]) - 0.60 * math.cos(referencia_rad)
                    dy = float(f["punta_y_m"]) - 0.60 * math.sin(referencia_rad)
                    error = 1000 * math.hypot(dx, dy)
                    self.assertAlmostEqual(error, float(f["error_punta_mm"]), delta=1e-8)
                    errores_mm.append(error)
                rms = math.sqrt(math.fsum(e**2 for e in errores_mm) / len(errores_mm))
                pico = max(abs(float(f["flexion_mm"])) for f in despues)
                self.assertAlmostEqual(rms, metricas["rms_error_punta_en_giro_mm"], delta=1e-8)
                self.assertAlmostEqual(pico, metricas["pico_flexion_despues_mm"], delta=1e-8)

    def test_cli_carga_desconocida_conserva_sintonia_nominal(self):
        def ejecutar(*args):
            r = subprocess.run([sys.executable, "-m", "lab_adrc.barra_rotacional", *args],
                               capture_output=True, text=True, check=True)
            return json.loads(r.stdout)

        nominal = ejecutar("--carga", "0.04")
        fija = ejecutar("--carga", "0.08", "--carga-nominal", "0.04")
        adaptada = ejecutar("--carga", "0.08")
        self.assertEqual((fija["masa_punta_kg"], fija["masa_nominal_control_kg"]), (0.08, 0.04))
        self.assertEqual(adaptada["masa_nominal_control_kg"], 0.08)
        np.testing.assert_allclose(fija["M"], adaptada["M"])
        self.assertGreater(fija["M"][0][0], nominal["M"][0][0])
        for nombre, control in fija["controles"].items():
            with self.subTest(control=nombre):
                np.testing.assert_allclose(control["ganancias"], nominal["controles"][nombre]["ganancias"])
                self.assertFalse(np.allclose(control["ganancias"], adaptada["controles"][nombre]["ganancias"]))
                self.assertLessEqual(control["pico_torque_nm"], 0.75)

    def test_cli_barrido_tiempos_con_carga_desconocida(self):
        r = subprocess.run([sys.executable, "-m", "lab_adrc.barrido_barra_rotacional"],
                           capture_output=True, text=True, check=True)
        filas = list(csv.DictReader(r.stdout.splitlines()))
        controles = ("PD_base", "realimentacion_modal")
        self.assertEqual([(float(f["giro_s"]), f["control"]) for f in filas],
                         [(t, c) for t in (1.5, 1.75, 2.0) for c in controles])
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp)/"traza.csv"
            for tiempo, n in ((1.5, 751), (1.75, 876), (2.0, 1001)):
                subprocess.run([sys.executable, "-m", "lab_adrc.barra_rotacional",
                                "--carga", "0.08", "--carga-nominal", "0.04",
                                "--tiempo-giro", str(tiempo), "--csv", str(csv_path)],
                               capture_output=True, text=True, check=True)
                with csv_path.open(encoding="utf-8", newline="") as f:
                    traza = list(csv.DictReader(f))
                for fila in (f for f in filas if float(f["giro_s"]) == tiempo):
                    with self.subTest(tiempo=tiempo, control=fila["control"]):
                        self.assertEqual(float(fila["masa_real_kg"]), .08)
                        self.assertEqual(float(fila["masa_nominal_kg"]), .04)
                        self.assertEqual(float(fila["limite_nm"]), .75)
                        muestras = [m for m in traza if m["control"] == fila["control"]]
                        durante = [m for m in muestras if float(m["t_s"]) <= tiempo]
                        self.assertEqual(len(durante), n)
                        self.assertEqual(int(fila["muestras_en_giro"]), n)
                        rms = math.sqrt(math.fsum(float(m["error_punta_mm"])**2
                                                  for m in durante)/n)
                        pico = max(abs(float(m["flexion_mm"])) for m in muestras)
                        self.assertAlmostEqual(float(fila["rms_punta_en_giro_mm"]), rms)
                        self.assertAlmostEqual(float(fila["pico_flexion_total_mm"]), pico)
                        self.assertEqual(fila["fuera_flexion_pequena"], str(pico > 30.0))
                        self.assertEqual(fila["fuera_flexion_pequena"], str(tiempo == 1.5))
                        self.assertEqual(float(fila["saturacion_pct"]), 0.)


    def test_svg_barrido_coincide_con_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp)/"barrido.svg"
            r = subprocess.run([sys.executable, "-m", "lab_adrc.barrido_barra_rotacional",
                                "--svg", str(svg_path), "--tiempos", "2", "1.5", "1.75"],
                               capture_output=True, text=True, check=True)
            filas = list(csv.DictReader(r.stdout.splitlines()))
            root = ET.parse(svg_path).getroot()
            puntos = [p for p in root.iter() if p.get("data-metrica")]
            self.assertEqual(len(puntos), 2*len(filas))
            esperados = {(f["control"], float(f["giro_s"]), campo): float(f[campo])
                         for f in filas for campo in ("rms_punta_en_giro_mm", "pico_flexion_total_mm")}
            observados = {}
            for punto in puntos:
                clave = (punto.get("data-control"), float(punto.get("data-giro-s")),
                         punto.get("data-metrica"))
                observados[clave] = float(punto.get("data-valor-mm"))
            self.assertEqual(observados, esperados)
            # The numerical x axis must remain ordered even when arguments don't.
            for campo in ("rms_punta_en_giro_mm", "pico_flexion_total_mm"):
                serie = [p for p in puntos if p.get("data-control") == "PD_base"
                         and p.get("data-metrica") == campo]
                self.assertEqual([float(p.get("data-giro-s")) for p in serie], [1.5, 1.75, 2.])
                self.assertEqual([float(p.get("cx")) for p in serie],
                                 sorted(float(p.get("cx")) for p in serie))
                self.assertGreater(float(serie[-1].get("cy")), float(serie[0].get("cy")))
            textos = " ".join(root.itertext())
            self.assertIn("Aviso didáctico: 30 mm", textos)
            self.assertIn("no es un límite de seguridad", textos)


    def test_cli_paso_rk4_convergencia_en_instantes_comunes(self):
        """Vary only the numerical step; compare trajectories at shared times."""
        with tempfile.TemporaryDirectory() as tmp:
            resultados = {}
            for paso_ms in (4, 2, 1):
                ruta = Path(tmp)/f"paso-{paso_ms}.csv"
                r = subprocess.run([sys.executable, "-m", "lab_adrc.barra_rotacional",
                                    "--paso-ms", str(paso_ms), "--carga", "0.08",
                                    "--carga-nominal", "0.04", "--csv", str(ruta)],
                                   capture_output=True, text=True, check=True)
                informe = json.loads(r.stdout)
                self.assertAlmostEqual(informe["dt_s"], paso_ms/1000)
                self.assertEqual((informe["masa_punta_kg"], informe["masa_nominal_control_kg"]),
                                 (.08, .04))
                with ruta.open(encoding="utf-8", newline="") as f:
                    filas = list(csv.DictReader(f))
                resultados[paso_ms] = (informe, filas)
            fino, trazafina = resultados[1]
            for paso_ms in (4, 2):
                grueso, traza = resultados[paso_ms]
                np.testing.assert_allclose(grueso["M"], fino["M"])
                for nombre, datos in grueso["controles"].items():
                    with self.subTest(paso_ms=paso_ms, control=nombre):
                        self.assertEqual(datos["saturacion_pct"], 0.)
                        np.testing.assert_allclose(datos["ganancias"], fino["controles"][nombre]["ganancias"])
                        a = [f for f in traza if f["control"] == nombre]
                        b = [f for f in trazafina if f["control"] == nombre][::paso_ms]
                        self.assertEqual(len(a), 3500//paso_ms+1)
                        self.assertEqual(len(a), len(b))
                        for f, g in zip(a, b):
                            self.assertAlmostEqual(float(f["t_s"]), float(g["t_s"]), delta=1e-12)
                            diferencia_mm = 1000*math.hypot(
                                float(f["punta_x_m"])-float(g["punta_x_m"]),
                                float(f["punta_y_m"])-float(g["punta_y_m"]))
                            self.assertLess(diferencia_mm, .001)
                            self.assertAlmostEqual(float(f["flexion_mm"]), float(g["flexion_mm"]),
                                                   delta=.001)
            invalido = subprocess.run([sys.executable, "-m", "lab_adrc.barra_rotacional",
                                       "--paso-ms", "0"], capture_output=True, text=True)
            self.assertNotEqual(invalido.returncode, 0)
