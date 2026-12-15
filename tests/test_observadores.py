import math
import random
import unittest

from lab_adrc.observadores import Kalman, Luenberger


class ObservadoresTests(unittest.TestCase):
    def test_prediccion_exacta_con_aceleracion_conocida(self):
        h, inicial, aceleracion = 0.001, 0.3, -0.4
        for observador in (Luenberger(h, inicial), Kalman(h, inicial, 1.0, 1e-6)):
            with self.subTest(observador=type(observador).__name__):
                for _ in range(750):
                    observador.predecir(aceleracion)
                t = 750 * h
                self.assertAlmostEqual(observador.z[0], inicial + aceleracion * t**2 / 2)
                self.assertAlmostEqual(observador.z[1], aceleracion * t)
                self.assertEqual(observador.z[2], 0)

    def test_polos_discretos_y_cambio_de_wo(self):
        h = 0.001
        observador = Luenberger(h, 0.3)
        for wo in (8.0, 45.0, 400_000.0, 1e-9):
            posterior = observador.corregir(observador.z[0] + 0.2, wo)
            k1, k2 = observador.ganancia
            p = math.exp(-wo * h)
            self.assertAlmostEqual(2 - k1 - h * k2, 2 * p)
            self.assertAlmostEqual(1 - k1, p**2)
            self.assertEqual(posterior[2], 0.0)
            self.assertIsNone(observador.sigma)
            observador.predecir(-0.6)
            self.assertAlmostEqual(observador.z[0], posterior[0] + h * posterior[1] - 0.3 * h**2)
            estado = observador.z
            self.assertEqual(observador.corregir(estado[0], wo * 2), estado)
            self.assertEqual(observador.innovacion, 0.0)

    def test_covarianza_kalman_y_ganancia_causal(self):
        h, q, r = 0.075, 0.4, 0.02
        observador = Kalman(h, 0.0, q, r)
        inicial = observador.P
        observador.predecir(0.25)
        f = [[1, h, h**2 / 2], [0, 1, h], [0, 0, 1]]
        ruido = [[h**5 / 20, h**4 / 8, h**3 / 6],
                 [h**4 / 8, h**3 / 3, h**2 / 2],
                 [h**3 / 6, h**2 / 2, h]]
        prior = observador.P
        for i in range(3):
            for j in range(3):
                esperado = sum(f[i][k] * inicial[k][k] * f[j][k] for k in range(3)) + q * ruido[i][j]
                self.assertAlmostEqual(prior[i][j], esperado)

        prediccion = observador.z
        self.assertEqual(observador.ganancia, [0.0] * 3)
        s = prior[0][0] + r
        ganancia = [fila[0] / s for fila in prior]
        posterior = observador.corregir(1.0, 10.0)
        self.assertAlmostEqual(observador.innovacion, 1.0 - prediccion[0])
        self.assertEqual(observador.ganancia, ganancia)
        for i in range(3):
            self.assertAlmostEqual(posterior[i], prediccion[i] + ganancia[i] * observador.innovacion)
            for j in range(3):
                self.assertAlmostEqual(observador.P[i][j], prior[i][j] - ganancia[i] * prior[0][j])
        sigma_posterior = math.sqrt(observador.P[0][0])
        self.assertEqual(observador.sigma, sigma_posterior)
        observador.predecir(-99.0)
        self.assertEqual(observador.sigma, sigma_posterior)
        observador.corregir(-999.0, 999.0)
        otro = Kalman(h, 0.0, q, r)
        otro.predecir(-0.25)
        otro.corregir(-1.0, 999.0)
        otro.predecir(0.0)
        otro.corregir(0.0, 10.0)
        self.assertEqual(observador.ganancia, otro.ganancia)
        self.assertEqual(observador.P, otro.P)

    def test_ruido_de_medida_reproducible_y_estimacion_del_residual(self):
        h, aceleracion, residual = 0.001, 0.4, -1.3
        muestras = 3000
        verdad = [0.2 + (aceleracion + residual) * (i * h)**2 / 2 for i in range(muestras)]
        rng = random.Random(1759)
        medidas = [posicion + rng.gauss(0, 0.002) for posicion in verdad]
        kalman = Kalman(h, verdad[0], 0.03, 0.002**2)
        luenberger = Luenberger(h, verdad[0])
        errores = []
        estimaciones = []
        for posicion, medida in zip(verdad, medidas):
            z = kalman.corregir(medida, 25.0)
            z_luenberger = luenberger.corregir(medida, 25.0)
            errores.append(((medida - posicion)**2, (z[0] - posicion)**2,
                            (z_luenberger[0] - posicion)**2))
            estimaciones.append(z[2])
            kalman.predecir(aceleracion)
            luenberger.predecir(aceleracion)

        rms_medida, rms_kalman, rms_luenberger = (
            math.sqrt(sum(errores_i) / 2000) for errores_i in zip(*errores[1000:])
        )
        self.assertLess(rms_kalman, 0.5 * rms_medida)
        self.assertLess(rms_kalman, rms_luenberger)
        self.assertAlmostEqual(sum(estimaciones[1000:]) / 2000, residual, delta=0.04)
        self.assertEqual(luenberger.z[2], 0.0)

    def test_covarianza_simetrica_y_definida_positiva_en_16000_pasos(self):
        h = 0.0005
        for q, r in ((1e-8, 1.0), (1e5, 1e-12)):
            with self.subTest(q=q, r=r):
                observador = Kalman(h, 0.0, q, r)
                for i in range(16000):
                    observador.corregir(math.sin(i * h), 30.0)
                    revisar = i % 100 == 0 or i == 15999
                    posterior = observador.P if revisar else None
                    observador.predecir(-math.sin(i * h))
                    if revisar:
                        for p in (posterior, observador.P):
                            self.assertEqual(p, [list(columna) for columna in zip(*p)])
                            # Los pivotes de Cholesky deben ser estrictamente positivos.
                            l00 = math.sqrt(p[0][0])
                            l10, l20 = p[1][0] / l00, p[2][0] / l00
                            l11 = math.sqrt(p[1][1] - l10**2)
                            l21 = (p[2][1] - l10 * l20) / l11
                            self.assertGreater(p[2][2] - l20**2 - l21**2, 0.0)
                self.assertTrue(all(math.isfinite(v) for v in observador.z))

    def test_parametros_positivos_y_finitos(self):
        for invalido in (0.0, -1.0, math.inf, math.nan):
            for constructor, args in ((Luenberger, (invalido, 0.0)),
                                      (Kalman, (0.001, 0.0, invalido, 1.0)),
                                      (Kalman, (0.001, 0.0, 1.0, invalido))):
                with self.subTest(constructor=constructor, args=args), self.assertRaises(ValueError):
                    constructor(*args)
            with self.assertRaises(ValueError):
                Luenberger(0.001, 0.0).corregir(0.0, invalido)


if __name__ == "__main__":
    unittest.main()
