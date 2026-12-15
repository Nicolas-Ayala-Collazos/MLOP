import math
import unittest

from lab_adrc.banco import simular_banco
from lab_adrc.rotor import CAMPOS, Rotor


def rotor(**ajustes):
    return Rotor({**{nombre: campo[0] for nombre, campo in CAMPOS.items()}, **ajustes})


class RotorTests(unittest.TestCase):
    def test_equilibrio_vertical_y_caida_a_ambos_lados(self):
        cubo = rotor(angulo_inicial=0)
        self.assertEqual(cubo.derivada(cubo.inicial, 0, 0), [0, 0, 0, 0])
        self.assertIsNone(cubo.validez(cubo.inicial))
        for signo in (-1, 1):
            self.assertIsNone(cubo.validez([signo * math.radians(44.99), 0, 0, 0]))
            self.assertEqual(cubo.validez([signo * math.pi / 4, 0, 0, 0]), "perdio_equilibrio")
        self.assertEqual(cubo.validez([0, 0, float("inf"), 0]), "estado_no_finito")

    def test_solo_los_pares_externos_cambian_el_momento_total(self):
        cubo = rotor()
        theta, v, w = 0.10, -0.14, 17.0
        golpe = 0.025
        par_externo = cubo.g * math.sin(theta) - cubo.par_pivote(v) + golpe
        for motor in (-0.023, 0, 0.032):
            _, dv, dw, giro = cubo.derivada([theta, v, w, 0], motor, golpe)
            self.assertAlmostEqual((cubo.j + cubo.jr) * dv + cubo.jr * dw, par_externo)
            self.assertEqual(giro, w)

    def test_potencia_del_motor_y_disipacion_cierran_el_balance(self):
        cubo = rotor(friccion=0.003, viscosidad=0.002)
        for velocidad in (-0.4, 0, 0.4):
            x = [0.14, velocidad, 50, 0]
            motor, golpe = 0.03, 0.025
            flujo, disipada = cubo.potencias(x, motor, golpe)
            self.assertAlmostEqual(flujo, motor * x[2] + golpe * x[1])
            self.assertGreaterEqual(disipada, 0)
            dx = cubo.derivada(x, motor, golpe)
            h = 1e-6
            adelante = cubo.energia([v + h * dv for v, dv in zip(x, dx)])
            atras = cubo.energia([v - h * dv for v, dv in zip(x, dx)])
            self.assertAlmostEqual((adelante - atras) / (2 * h), flujo - disipada, places=8)

    def test_envolvente_reduce_el_par_acelerador_y_permite_frenar(self):
        cubo = rotor(limite=0.04, velocidad_max=100)
        for signo in (-1, 1):
            self.assertEqual(cubo.limitar([0, 0, 0, 0], signo), signo * 0.04)
            self.assertAlmostEqual(cubo.limitar([0, 0, signo * 75, 0], signo), signo * 0.01)
            self.assertEqual(cubo.limitar([0, 0, signo * 110, 0], signo), 0)
            self.assertEqual(cubo.limitar([0, 0, signo * 110, 0], -signo), -signo * 0.04)

    def test_gravedad_cero_y_compensacion_adrc(self):
        cubo = rotor(gravedad=0, angulo_inicial=0)
        wc, b0 = CAMPOS["wc"][0], cubo.b0
        x = [0, 0, 20, 0]
        self.assertEqual(cubo.derivada(x, 0, 0), [0, 0, 0, 20])
        self.assertEqual(cubo.control(x, [0, 0, 10], wc, b0, False), 0)
        self.assertAlmostEqual(cubo.control(x, [0, 0, 10], wc, b0, True), 10 * cubo.j)

    def test_ensayo_recupera_del_golpe_y_completa_con_b(self):
        resultado = simular_banco({"planta": "cubo", "escenario": "fallo"})
        for controlador in ("base", "ADRC"):
            with self.subTest(controlador=controlador):
                corrida = resultado[controlador]
                self.assertEqual(corrida["estado"], "completo")
                self.assertLess(corrida["metricas"]["max_residuo_J"], 1e-8)
                muestras = {fila[0]: dict(zip(corrida["columnas"], fila)) for fila in corrida["muestras"]}
                self.assertEqual(muestras[0.99]["externo_Nm"], 0)
                self.assertEqual(muestras[1.0]["externo_Nm"], 0.025)
                self.assertEqual(muestras[1.09]["externo_Nm"], 0.025)
                self.assertEqual(muestras[1.1]["externo_Nm"], 0)
                self.assertEqual(muestras[1.99]["agente"], "A")
                self.assertEqual(muestras[2.0]["agente"], "B")
                self.assertLess(abs(muestras[4.0]["error_deg"]), 0.01)
        self.assertLess(resultado["ADRC"]["metricas"]["rms"], resultado["base"]["metricas"]["rms"])

    def test_ensayo_se_detiene_al_caer_por_par_insuficiente(self):
        resultado = simular_banco({"planta": "cubo", "parametros": {"limite": 0.005, "angulo_inicial": 10}})
        for controlador in ("base", "ADRC"):
            with self.subTest(controlador=controlador):
                corrida = resultado[controlador]
                self.assertEqual(corrida["estado"], "perdio_equilibrio")
                self.assertIsNone(corrida["metricas"]["recuperacion_s"])
                ultima = dict(zip(corrida["columnas"], corrida["muestras"][-1]))
                self.assertGreaterEqual(abs(ultima["angulo_rad"]), math.pi / 4)
                self.assertLess(ultima["t_s"], 1.0)
