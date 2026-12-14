import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples" / "ros2"))
from lenguaje_grafo import integrar_mision


class RevisionMisionTest(unittest.TestCase):
    def test_wrong_goal_can_be_corrected_but_goal_never_changes(self):
        caso = integrar_mision("perdida_enlace", desviar="meta")
        self.assertEqual(caso["estado"], "completado")
        self.assertEqual(caso["pose_simulada_final"], "meta")
        self.assertEqual(len(caso["revisiones"]), 2)
        self.assertEqual(caso["revisiones"][0]["resultado"], "rechazado")
        self.assertEqual(caso["revisiones"][1]["resultado"], "corregido")
        self.assertIn("meta original", caso["revisiones"][0]["motivo"])

    def test_wrong_waypoint_detected_after_replanning(self):
        caso = integrar_mision("perdida_enlace", desviar="orden")
        self.assertEqual(caso["estado"], "completado")
        self.assertIn("ruta aprobada", caso["revisiones"][0]["motivo"])
        movimientos_b = [e["pose_simulada"] for e in caso["eventos"]
                         if e["accion"] == "paso_simulado" and e["receptor"] == "B"]
        self.assertEqual(movimientos_b, ["desvio", "meta"])

    def test_persistent_mismatch_stops_after_one_explicit_retry(self):
        for tipo in ("meta", "orden"):
            with self.subTest(tipo=tipo):
                caso = integrar_mision("perdida_enlace", desviar=tipo, persistente=True)
                self.assertEqual(caso["estado"], "detenido_canal")
                self.assertEqual(caso["pose_simulada_final"], "cruce")
                self.assertEqual([r["intento"] for r in caso["revisiones"]], [1, 2])
                self.assertNotIn(180, [e["grado"] for e in caso["eventos"]])

    def test_consistent_replanning_is_not_flagged(self):
        for escenario in ("normal", "ack_perdido", "sin_pose", "sin_ruta"):
            with self.subTest(escenario=escenario):
                caso = integrar_mision(escenario)
                self.assertEqual(caso["revisiones"], [])
