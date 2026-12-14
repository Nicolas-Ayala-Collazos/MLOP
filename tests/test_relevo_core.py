import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples" / "ros2"))
from relevo_core import A, B, CRUCE, DESVIO, DIRECTO, META, Orden, Planificador, RobotSimulado


class RelevoCoreTest(unittest.TestCase):
    def test_same_intent_with_smaller_wire_payload(self):
        o = Orden("abcd0123", 2, B, DESVIO)
        self.assertEqual(Orden.leer(o.dialecto()), Orden.leer(o.explicito()))
        self.assertLess(len(o.dialecto().encode()), len(o.explicito().encode()))
        with self.assertRaises(ValueError):
            Orden.leer('["abcd0123",2,false,3]')

    def test_prediction_does_not_authorize_motion_and_failover_uses_same_goal(self):
        robot = RobotSimulado("abcd0123", "fallo")
        a, b = Planificador(A), Planificador(B)
        robot.recibir(a.observar(robot.estado()))
        self.assertEqual(robot.posicion, CRUCE)
        self.assertIsNone(b.observar(robot.estado()))
        self.assertFalse(robot.recibir(Orden(robot.mision, robot.revision, B, DESVIO)))
        anterior = a.observar(robot.estado())
        self.assertTrue(robot.recibir(anterior))
        self.assertEqual((robot.posicion, robot.grado), (CRUCE, 270))
        self.assertFalse(robot.recibir(anterior))  # stale order cannot replay
        self.assertIsNone(a.observar(robot.estado()))
        robot.recibir(b.observar(robot.estado()))
        robot.recibir(b.observar(robot.estado()))
        self.assertEqual((robot.posicion, robot.grado), (META, 180))
        self.assertEqual(b.usos_de_prevision, 1)

    def test_normal_and_island(self):
        for escenario in ("normal", "aislado"):
            robot = RobotSimulado("abcd0123", escenario)
            a = Planificador(A)
            self.assertFalse(robot.recibir(Orden(robot.mision, 0, A, DIRECTO)))
            while robot.agente is not None and robot.posicion != META:
                self.assertTrue(robot.recibir(a.observar(robot.estado())))
            self.assertEqual(robot.posicion, META if escenario == "normal" else CRUCE)
            if escenario == "aislado":
                self.assertEqual(robot.grado, 270)
                self.assertFalse(robot.recibir(Orden(robot.mision, robot.revision, B, DESVIO)))
