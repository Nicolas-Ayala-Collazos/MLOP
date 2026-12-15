import unittest
from math import degrees, radians, sqrt
from random import Random

from lab_adrc.banco import crear_planta, validar
from lab_adrc.control_banco import ControlBanco, Perfil
from lab_adrc.fem import mv
from lab_adrc.kalman_modal import KalmanModal
from lab_adrc.plantas_fem import rk4


def trayectoria_pendulo(**ajustes):
    """Registra la trayectoria actual del ADRC con el Kalman reducido al mando."""
    tipo, _, p = validar(dict(planta="pendulo", escenario="normal",
                             parametros={"ruido": .02, **ajustes}))
    planta = crear_planta(tipo, p)
    perfil = Perfil("ADRC", "Kalman")
    control = ControlBanco(perfil, tipo, planta, p)
    h = p["paso_ms"] / 1000
    subpasos = planta.subpasos(h)
    dt = h / subpasos
    x = planta.inicial[:]
    reducido = perfil.estimador(h, x[0], p, degrees(1.))
    rng = Random(p["semilla"])
    filas = []
    n, inicio = round(p["duracion"] / h), round(p["instante"] / h)
    for i in range(n + 1):
        medida = x[0] + rng.gauss(0, radians(p["ruido"]))
        z = reducido.corregir(medida, control.wo)
        activa = i >= inicio
        planta.cargar(activa)
        d = p["perturbacion"] if activa else 0.
        u = max(-p["limite"], min(p["limite"], control.pedir(x, medida, z)))
        filas.append((x, medida, u, d, z))
        if i == n:
            break
        reducido.predecir(control.b0 * planta.entrada_eso(x, u))
        for j in range(subpasos):
            x = rk4(lambda _, e: planta.derivada(e, u, d), i * h + j * dt, x, dt)
    return p, filas


class KalmanModalTests(unittest.TestCase):
    def _verificar_covarianza(self, p):
        self.assertEqual(p, [list(columna) for columna in zip(*p)])
        l = [[0.] * len(p) for _ in p]
        for i, fila in enumerate(l):
            for j in range(i + 1):
                resto = p[i][j] - sum(fila[k] * l[j][k] for k in range(j))
                if i == j:
                    self.assertGreater(resto, 0.)
                    fila[j] = sqrt(resto)
                else:
                    fila[j] = resto / l[j][j]

    def test_discretizacion_coincide_con_rk4_sin_friccion_seca(self):
        _, _, p = validar(dict(planta="pendulo", parametros={"friccion": 0., "friccion2": 0.}))
        planta = crear_planta("pendulo", p)
        h, q, r = .001, .001, radians(.02)**2
        modal = KalmanModal(h, planta, q, r)
        x = [.018, -.013, .001, -.002, .05, -.04, .005, -.002, .031]
        u = -.08
        esperado = x[:8]
        pasos = planta.subpasos(h)
        for i in range(pasos):
            esperado = rk4(lambda _, e: planta.derivada(e, u, x[8]), i * h / pasos, esperado, h / pasos)
        discreto = [v + b * u for v, b in zip(mv(modal.F, x), modal.B)]
        for real, estimado in zip([*esperado, x[8]], discreto):
            self.assertAlmostEqual(estimado, real, places=12)
        self.assertEqual(modal.H, [1.] + [0.] * 8)
        self.assertAlmostEqual(modal.Q[8][8], q * h)
        self.assertGreater(modal.Q[4][8], 0.)

    def test_causalidad_y_covarianza(self):
        _, _, p = validar(dict(planta="pendulo"))
        planta = crear_planta("pendulo", p)
        otra = crear_planta("pendulo", {**p, "perturbacion": -.3, "fuerza": .35, "objetivo": 3.})
        otra.cargar(True)
        r = radians(.02)**2
        a, b = (KalmanModal(.001, m, .001, r) for m in (planta, otra))
        a.predecir(-.12)
        b.predecir(-.12)
        prior = a.P
        predicha = a.estados[0]
        self.assertEqual(a.corregir(.001, 4.), b.corregir(.001, 32.))
        self.assertEqual(a.par_estimado, b.par_estimado)
        self.assertEqual(a.innovacion, .001 - predicha)
        self.assertEqual(a.var_innovacion, prior[0][0] + r)
        self.assertEqual(a.ganancia, [fila[0] / a.var_innovacion for fila in prior])
        for i, fila in enumerate(a.P):
            for j, valor in enumerate(fila):
                self.assertAlmostEqual(valor, prior[i][j] - a.ganancia[i] * prior[0][j], places=14)
        self.assertAlmostEqual(a.sigma**2, a.P[0][0], places=15)
        for i in range(900):
            a.predecir(.01 if i < 450 else -.01)
            a.corregir(.001, 11.)
        self._verificar_covarianza(a.P)
        self.assertEqual(a.S, [[a.var_innovacion]])
        self.assertIsNone(a.fuerza_estimada)

    def test_mejora_de_estimacion_en_trayectoria_reproducida(self):
        p, filas = trayectoria_pendulo(semilla=2025)
        planta = crear_planta("pendulo", p)
        h = p["paso_ms"] / 1000
        modal = KalmanModal(h, planta, .001, radians(p["sigma_kalman"])**2)
        inicio = round(p["instante"] / h)
        suma = [0.] * 6
        for i, (x, medida, u, d, reducido) in enumerate(filas):
            z = modal.corregir(medida, p["wo"])
            if i >= inicio:
                errores = (medida - x[0], z[0] - x[0], reducido[0] - x[0],
                           z[4] - x[4], reducido[1] - x[4], modal.par_estimado - d)
                suma = [total + error**2 for total, error in zip(suma, errores)]
            modal.predecir(u)
        sensor, posicion, base_posicion, velocidad, base_velocidad, par = (
            sqrt(s / (len(filas) - inicio)) for s in suma
        )
        self.assertLess(posicion, .75 * sensor)
        self.assertLess(posicion, .65 * base_posicion)
        self.assertLess(velocidad, base_velocidad)
        self.assertLess(par, .015)

    def test_discretizacion_dual_con_fuerza_y_ruidos_independientes(self):
        _, _, p = validar(dict(planta="pendulo", parametros={"friccion": 0., "friccion2": 0.}))
        planta = crear_planta("pendulo", {**p, "fuerza": .05})
        planta.cargar(True)
        h, q, q_fuerza, r = .001, .001, .003, radians(.02)**2
        modal = KalmanModal(h, planta, q, r, r2=r, q_fuerza=q_fuerza)
        x = [.018, -.013, .001, -.002, .05, -.04, .005, -.002, .031, .05]
        u = -.08
        pasos = planta.subpasos(h)
        esperado = x[:8]
        for i in range(pasos):
            esperado = rk4(lambda _, e: planta.derivada(e, u, x[8]), i * h / pasos, esperado, h / pasos)
        discreto = [v + b * u for v, b in zip(mv(modal.F, x), modal.B)]
        for real, estimado in zip([*esperado, *x[8:]], discreto):
            self.assertAlmostEqual(estimado, real, places=12)
        self.assertEqual(modal.H, [[1.] + [0.] * 9, [0., 1.] + [0.] * 8])
        self.assertEqual(len(modal.C), 10)
        self.assertAlmostEqual(modal.Q[8][8], q * h)
        self.assertAlmostEqual(modal.Q[9][9], q_fuerza * h)
        self.assertEqual(modal.Q[8][9], 0.)

    def test_correccion_dual_equivale_a_ganancia_y_joseph_conjuntos(self):
        _, _, p = validar(dict(planta="pendulo"))
        r, r2 = radians(.02)**2, radians(.03)**2
        limpia = crear_planta("pendulo", p)
        cargada = crear_planta("pendulo", {**p, "perturbacion": -.3, "fuerza": .35})
        cargada.cargar(True)
        a, b = (KalmanModal(.001, planta, .001, r, r2=r2) for planta in (limpia, cargada))
        for observador in (a, b):
            observador.predecir(-.12)
        x = [*a.estados, a.par_estimado, a.fuerza_estimada]
        prior = a.P
        s0, s1, s01 = prior[0][0] + r, prior[1][1] + r2, prior[0][1]
        det = s0 * s1 - s01**2
        innovaciones = [.001 - x[0], -.004 - x[1]]
        k = [[(s1 * fila[0] - s01 * fila[1]) / det,
              (s0 * fila[1] - s01 * fila[0]) / det] for fila in prior]
        identidad_menos_kh = [[float(i == j) - (k[i][j] if j < 2 else 0.) for j in range(10)]
                              for i in range(10)]
        x_c = a.corregir(.001, 4., -.004)
        self.assertEqual(x_c, b.corregir(.001, 32., -.004))
        self.assertEqual(a.fuerza_estimada, b.fuerza_estimada)
        self.assertEqual(a.S, [[s0, s01], [s01, s1]])
        self.assertEqual([a.innovacion, a.innovacion2], innovaciones)
        e0, e1 = innovaciones
        self.assertAlmostEqual(a.nis, (s1 * e0**2 + s0 * e1**2 - 2 * s01 * e0 * e1) / det)
        for i, estado in enumerate([*x_c, a.par_estimado, a.fuerza_estimada]):
            self.assertAlmostEqual(estado, x[i] + k[i][0] * e0 + k[i][1] * e1, places=13)
            for j in range(2):
                self.assertAlmostEqual(a.ganancia[i][j], k[i][j], places=13)
        posterior = a.P
        self.assertEqual(posterior, [list(columna) for columna in zip(*posterior)])
        for i, fila in enumerate(identidad_menos_kh):
            for j, otra in enumerate(identidad_menos_kh):
                joseph = sum(fila[l] * prior[l][m] * otra[m] for l in range(10) for m in range(10))
                joseph += r * k[i][0] * k[j][0] + r2 * k[i][1] * k[j][1]
                self.assertAlmostEqual(posterior[i][j], joseph, places=14)
        a.predecir(.2)
        a.corregir(.015, 4.)
        self.assertIsNone(a.innovacion2)
        self.assertTrue(all(fila[1] == 0 for fila in a.ganancia))
        self.assertAlmostEqual(a.nis, a.innovacion**2 / a.var_innovacion)

    def test_dos_angulos_separan_par_y_fuerza_en_trayectoria_reproducida(self):
        p, filas = trayectoria_pendulo(semilla=2025, fuerza=.05, perturbacion=.085, objetivo=1.)
        h = p["paso_ms"] / 1000
        planta = crear_planta("pendulo", p)
        pose = planta.inicial[:4]
        r = radians(p["sigma_kalman"])**2
        reducido = KalmanModal(h, planta, .001, r, pose=pose)
        dual = KalmanModal(h, planta, .001, r, pose=pose, r2=r)
        sensor2 = Random(p["semilla"] + 1)
        inicio = round(p["instante"] / h)
        suma = [0.] * 7
        nis = 0.
        for i, (x, medida, u, d, _) in enumerate(filas):
            medida2 = x[1] + sensor2.gauss(0, radians(p["ruido"]))
            z1 = reducido.corregir(medida, p["wo"])
            z2 = dual.corregir(medida, p["wo"], medida2)
            if i >= inicio:
                errores = (z1[0] - x[0], z2[0] - x[0], z1[1] - x[1], z2[1] - x[1],
                           reducido.par_estimado - d, dual.par_estimado - d, dual.fuerza_estimada - .05)
                suma = [total + error**2 for total, error in zip(suma, errores)]
                nis += dual.nis
            reducido.predecir(u)
            dual.predecir(u)
        n = len(filas) - inicio
        theta1_mono, theta1_dual, theta2_mono, theta2_dual, par_mono, par_dual, fuerza_dual = (
            sqrt(total / n) for total in suma
        )
        self.assertLess(theta1_dual, 1.05 * theta1_mono)
        self.assertLess(theta2_dual, .02 * theta2_mono)
        self.assertLess(par_dual, .2 * par_mono)
        self.assertLess(fuerza_dual, .01)
        self.assertLess(abs(nis / n - 2), .5)
        self._verificar_covarianza(dual.P)


if __name__ == "__main__":
    unittest.main()
