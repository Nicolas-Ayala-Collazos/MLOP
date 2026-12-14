import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from dialecto_grados import VERSION, Mensaje, Sesion
from demo_agentes import ejecutar
from tensor_transiciones import construir_tensor, predecir

RUN = "a" * 32


class DialectoTest(unittest.TestCase):
    def test_tensor_conditions_on_profile_and_masks_impossible_degrees(self):
        tensor = construir_tensor()
        self.assertEqual(tensor.shape, (2, 3, 4))
        self.assertTrue((abs(tensor.sum(axis=2) - 1) < 1e-12).all())
        esperado = predecir(tensor, "estable", 0)
        estres = predecir(tensor, "estres", 0)
        self.assertEqual(esperado["grado_mas_probable"], 90)
        self.assertEqual(estres["grado_mas_probable"], 270)
        self.assertEqual(set(esperado["probabilidades"]), {"90", "270"})
        with self.assertRaises(ValueError):
            predecir(tensor, "estable", 270)

    def test_round_trip(self):
        msg = Mensaje(VERSION, RUN, 1, "generador", "validador", 0)
        self.assertEqual(Mensaje.desde_json(msg.a_json()), msg)

    def test_rejects_unknown_degrees_and_routes(self):
        for grado in (45, 360, True):
            with self.subTest(grado=grado), self.assertRaises(ValueError):
                Mensaje(VERSION, RUN, 1, "generador", "validador", grado)
        with self.assertRaises(ValueError):
            Mensaje(VERSION, RUN, 1, "generador", "priorizador", 0)
        with self.assertRaises(ValueError):
            Mensaje.desde_json('{"grado":0,"grado":90}')

    def test_rejects_wrong_order_and_replay(self):
        inicio = Mensaje(VERSION, RUN, 1, "generador", "validador", 0)
        validado = Mensaje(VERSION, RUN, 2, "validador", "priorizador", 90)
        sesion = Sesion(RUN)
        with self.assertRaises(ValueError):
            sesion.aceptar(validado)
        with self.assertRaises(ValueError):
            sesion.aceptar(Mensaje(VERSION, "b" * 32, 1, "generador", "validador", 0))
        sesion.aceptar(inicio)
        with self.assertRaises(ValueError):
            sesion.aceptar(inicio)
        sesion.aceptar(validado)

    def test_failure_stops_before_prioritization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Simulate valid generation followed by failed validation.
            with patch("demo_agentes.subprocess.run",
                       side_effect=[None, subprocess.CalledProcessError(1, "validar")]) as run:
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(ejecutar(root), 1)
                self.assertEqual(run.call_count, 2)
            self.assertEqual(self.degrees(root), [0, 270])
            log = (root / "reports" / "predicciones_grados.jsonl").read_text(encoding="utf-8")
            filas = [json.loads(line) for line in log.splitlines()]
            self.assertEqual(len(filas), 2)
            # Predicted 90, but only the confirmed result 270 governs.
            self.assertEqual(filas[1]["grado_mas_probable"], 90)

    def test_demo_generates_real_audit_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "src", root / "src")
            subprocess.run([sys.executable, str(root / "src" / "demo_agentes.py")],
                           cwd=root, capture_output=True, text=True, check=True)
            self.assertEqual(self.degrees(root), [0, 90, 180])
            self.assertTrue((root / "reports" / "ranking_prueba.csv").is_file())

    @staticmethod
    def degrees(root):
        log = (root / "reports" / "mensajes_grados.jsonl").read_text(encoding="utf-8")
        return [json.loads(line)["grado"] for line in log.splitlines()]
