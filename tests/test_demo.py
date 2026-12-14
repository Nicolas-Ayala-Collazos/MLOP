import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(Path(__file__).resolve().parents[1] / "src", self.root / "src")

    def run_step(self, name, check=True):
        return subprocess.run(
            [sys.executable, str(self.root / "src" / f"{name}.py")],
            cwd=self.root, capture_output=True, text=True, check=check,
        )

    def test_reproducible_demo(self):
        for step in ("generar_datos", "validar_datos", "entrenar", "predecir"):
            self.run_step(step)
        metrics = json.loads((self.root / "reports" / "metricas.json").read_text())
        self.assertEqual(metrics["tramos_entrenamiento"], 160)
        self.assertEqual(metrics["tramos_prueba"], 40)
        self.assertEqual(metrics["precision_at_10"], 0.5)
        self.assertEqual(metrics["referencia_azar"], 0.3)
        rank = pd.read_csv(self.root / "reports" / "ranking_prueba.csv")
        self.assertEqual(len(rank), 40)
        self.assertTrue(rank.tramo_id.is_unique)
        self.assertTrue(rank.riesgo_estimado.is_monotonic_decreasing)
        preds = pd.read_csv(self.root / "reports" / "predicciones_nuevas.csv")
        self.assertEqual(list(preds.tramo_id), ["NUEVO_003", "NUEVO_001", "NUEVO_002"])
        self.assertTrue(preds.riesgo_estimado.between(0, 1).all())

    def test_rejects_duplicate_ids(self):
        self.run_step("generar_datos")
        path = self.root / "data" / "tramos_sinteticos.csv"
        data = pd.read_csv(path)
        data.loc[1, "tramo_id"] = data.loc[0, "tramo_id"]
        data.to_csv(path, index=False)
        result = self.run_step("validar_datos", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("identificadores duplicados", result.stderr)


if __name__ == "__main__":
    unittest.main()
