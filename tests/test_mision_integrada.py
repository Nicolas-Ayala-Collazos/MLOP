import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples" / "ros2"))
from lenguaje_grafo import integrar_mision


class MisionIntegradaTest(unittest.TestCase):
    def test_resend_allows_the_backup_agent_to_move(self):
        r = integrar_mision("perdida_enlace", perder=10)
        self.assertEqual(r["paquetes_retransmitidos"], [10])
        self.assertEqual(r["pose_simulada_final"], "meta")
        self.assertEqual(r["eventos"][-1]["grado"], 180)

    def test_a_lost_order_is_not_executed_without_retry(self):
        r = integrar_mision("perdida_enlace", perder=10, recuperar=False)
        self.assertEqual(r["estado"], "detenido_canal")
        self.assertEqual(r["pose_simulada_final"], "cruce")
        self.assertNotIn(180, [e["grado"] for e in r["eventos"]])

    def test_a_missing_confirmation_does_not_invent_a_known_position(self):
        r = integrar_mision("perdida_enlace", perder=11, recuperar=False)
        self.assertEqual(r["estado"], "detenido_canal")
        self.assertEqual(r["pose_simulada_final"], "desvio")
        self.assertEqual(r["ultima_confirmada"], "cruce")
