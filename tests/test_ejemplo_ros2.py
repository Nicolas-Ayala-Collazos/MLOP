import importlib.util
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "examples" / "ros2" / "inspeccion.py"
spec = importlib.util.spec_from_file_location("ejemplo_inspeccion", path)
modulo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(modulo)


class RobotInspeccionTest(unittest.TestCase):
    def test_eventos_tienen_identidad_y_orden(self):
        eventos = list(modulo.eventos("normal", "con_respaldo", "corrida-prueba"))
        self.assertEqual([e["grado"] for e in eventos], [0, 90, 180])
        self.assertEqual([e["secuencia"] for e in eventos], [1, 2, 3])
        self.assertEqual({e["corrida"] for e in eventos}, {"corrida-prueba"})
        self.assertEqual({e["activo_ficticio"] for e in eventos}, {"TRAMO_DEMO_001"})

    def test_respaldo_y_parada_se_distinguen_de_una_recepcion(self):
        respaldo = list(modulo.eventos("enlace_fuera", "con_respaldo"))
        self.assertIn("rele", respaldo[1]["ruta"])
        isla = list(modulo.eventos("aislamiento", "con_respaldo"))
        self.assertIn("no se entregó", modulo.describir(isla[1]))
        self.assertEqual(isla[1]["evento_local"], 270)
        self.assertEqual(isla[2]["resultado"], "no_intentado")
