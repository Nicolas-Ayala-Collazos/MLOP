import importlib.util
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "examples" / "ros2" / "movimiento.py"
spec = importlib.util.spec_from_file_location("demo_movimiento", path)
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


class MovimientoTest(unittest.TestCase):
    def test_normal_preserves_the_original_mission(self):
        caso = demo.simular("normal")
        self.assertEqual(caso["estado"], "completado")
        self.assertEqual([e["pose_simulada"] for e in caso["eventos"] if e["accion"] == "paso_simulado"],
                         ["cruce", "directo", "meta"])

    def test_B_changes_the_robot_route_and_reaches_same_goal(self):
        caso = demo.simular("perdida_enlace")
        plan = next(e for e in caso["eventos"]
                    if e["accion"] == "ruta_propuesta" and e["emisor"] == "B")
        self.assertEqual(plan["ruta"], ["cruce", "desvio", "meta"])
        self.assertEqual(caso["pose_simulada_final"], caso["destino"])
        self.assertEqual(caso["eventos"][-1]["grado"], 180)

    def test_lost_ack_recovers_actual_pose_instead_of_replaying_the_step(self):
        caso = demo.simular("ack_perdido")
        eventos = caso["eventos"]
        sin_ack = next(e for e in eventos if e.get("confirmado") is False)
        self.assertEqual(sin_ack["ultima_confirmada"], "cruce")
        verificada = next(e for e in eventos if e["accion"] == "pose_reconciliada")
        self.assertEqual(verificada["pose"], "directo")
        plan = next(e for e in eventos if e["accion"] == "ruta_propuesta" and e["emisor"] == "B")
        self.assertEqual(plan["ruta"], ["directo", "desvio", "meta"])
        self.assertEqual(caso["estado"], "completado")

    def test_stops_if_pose_is_unknown_or_no_route_exists(self):
        for escenario in ("sin_pose", "sin_ruta"):
            with self.subTest(escenario=escenario):
                caso = demo.simular(escenario)
                self.assertEqual(caso["estado"], "detenido_" + escenario)
                self.assertEqual(caso["pose_simulada_final"], "cruce")
                self.assertFalse(any(e["grado"] == 180 for e in caso["eventos"]))
                self.assertFalse(any(e["accion"] == "ruta_propuesta" and e["emisor"] == "B"
                                     for e in caso["eventos"]))
