import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples" / "ros2"))
from lenguaje_grafo import Canal, CanalDesincronizado, entrenar_tensor, probar
from movimiento import ESCENARIOS, simular


class LenguajeGrafoTest(unittest.TestCase):
    def test_round_trip_all_scenarios_and_no_false_goal(self):
        for escenario in ESCENARIOS:
            with self.subTest(escenario=escenario):
                prueba = probar(escenario)
                self.assertEqual(prueba["destino_confirmado"],
                                 escenario not in ("sin_pose", "sin_ruta"))
                self.assertLess(prueba["bytes_utf8"]["compacto_predictivo"],
                                prueba["bytes_utf8"]["compacto_explicito"])

    def test_missing_packet_requires_retransmission(self):
        resultado = probar("perdida_enlace", perder=4)
        self.assertEqual(resultado["huecos_detectados"], 1)
        self.assertGreater(resultado["bytes_retransmitidos"], 0)
        self.assertTrue(resultado["destino_confirmado"])

    def test_rejected_frames_do_not_advance_the_receiver(self):
        t = entrenar_tensor()
        a, b = Canal(t), Canal(t)
        primero, segundo = [a.transmitir(e) for e in simular("normal")["eventos"][:2]]
        with self.assertRaises(CanalDesincronizado):
            b.recibir(segundo)
        equivocado = [99, *primero[1:]]
        with self.assertRaises(CanalDesincronizado):
            b.recibir(equivocado)
        grado_falso = [*primero[:-1], [180, *primero[-1][1:]]]
        with self.assertRaises(CanalDesincronizado):
            b.recibir(grado_falso)
        self.assertEqual(b.secuencia, 1)
        b.recibir(primero)
        with self.assertRaises(CanalDesincronizado):
            b.recibir(primero)
        b.recibir(segundo)
