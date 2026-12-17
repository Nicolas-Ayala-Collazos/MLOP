import csv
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
        assert json.loads(r.stdout)["planta"] == "barra_flexible_rotacional_horizontal"
        assert ET.parse(svg_path).getroot().tag.endswith("}svg")
        with csv_path.open(encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
        assert {x["control"] for x in filas} == {"PD_base", "realimentacion_modal"}
        assert filas[0]["punta_x_m"] == "0.6"
