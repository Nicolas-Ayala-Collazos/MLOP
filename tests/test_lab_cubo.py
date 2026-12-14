import math
import unittest

from lab_adrc.cubo import simular_cubo


class CuboReaccionTests(unittest.TestCase):
    def test_equilibrio_sin_perturbacion(self):
        r=simular_cubo({"angulo_inicial":0,"golpe":0})
        self.assertEqual(r["estado"],"completo")
        self.assertEqual(r["max_residuo_J"],0)
        self.assertTrue(all(not any(fila[1:]) for fila in r["muestras"]))

    def test_recupera_el_impulso(self):
        r=simular_cubo({})
        self.assertEqual(r["estado"],"completo")
        self.assertGreater(max(abs(f[3]) for f in r["muestras"]),1)
        self.assertAlmostEqual(r["muestras"][-1][1],0,places=4)
        self.assertLess(r["max_residuo_J"],1e-8)
        self.assertTrue(all(math.isfinite(x) for fila in r["muestras"] for x in fila))

    def test_torque_limitado_y_caida(self):
        r=simular_cubo({"torque_max":.005,"angulo_inicial":10})
        self.assertTrue(r["limitado"])
        self.assertTrue(all(abs(f[5])<=.005 for f in r["muestras"]))
        self.assertEqual(r["estado"],"perdio_equilibrio")
        self.assertGreaterEqual(abs(r["muestras"][-1][1]),45)

    def test_rango(self):
        for p in ([],{"gravedad":0},{"masa":True},{"lado":float("nan")}):
            with self.assertRaises(ValueError):
                simular_cubo(p)
