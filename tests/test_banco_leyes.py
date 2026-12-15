"""Identidades de diseño y trazabilidad de los lazos de control del banco."""
import math
import unittest

from lab_adrc.banco import crear_planta, simular_banco, validar
from lab_adrc.control_banco import ControlBanco, Perfil
from lab_adrc.comparar_banco import barrido


def control_brazo(ley):
    tipo, _, p = validar(dict(planta="brazo", parametros=dict(
        gravedad=0., objetivo=0., wc=5., factor_gpi=2., factor_i=.4)))
    planta = crear_planta(tipo, p)
    return ControlBanco(Perfil(ley, "Kalman"), tipo, planta, p)


class LeyesTest(unittest.TestCase):
    def test_polinomios_nominales_de_pid_y_gpi(self):
        pid = control_brazo("PID")
        gpi = control_brazo("GPI")
        for s in (-10., -5., -2., -.5, 0., 1., 7.):
            self.assertAlmostEqual(s**3+pid.kd*s**2+pid.kp*s+pid.ki, (s+5)**2*(s+2))
            polinomio = s**4+gpi.k3*s**3+gpi.k2*s**2+gpi.k1*s+gpi.k0
            self.assertAlmostEqual(polinomio, (s+5)**2*(s+10)**2)

    def test_reconstruccion_gpi_sin_saturacion_ni_derivadas_medidas(self):
        c = control_brazo("GPI")
        h = .001
        i1 = i2 = velocidad = 0.
        for error in [.05, .045, .03, .005, -.01, .03]:
            # Las posiciones de x y z son deliberadamente ajenas al error medido.
            u = c.pedir([7., 8.], error, [22., 30., 40.])
            esperado = -c.k2*error - c.k1*i1 - c.k0*i2 - c.k3*velocidad
            self.assertAlmostEqual(c.b0*u, esperado)
            c.avanzar(u, h)
            i2 += h*(i1+.5*h*error)
            i1 += h*error
            velocidad += h*esperado
            self.assertAlmostEqual(c.integral, i1)
            self.assertAlmostEqual(c.memoria, c.k3*velocidad + c.k0*i2)

    def test_inhibicion_de_integral_ante_recorte_y_recuperacion(self):
        for ley in ("GPI", "PID"):
            with self.subTest(ley=ley):
                c = control_brazo(ley)
                for _ in range(20):
                    solicitado = c.pedir([.1, 0.], .1, [.1, 0., 0.])
                    self.assertLess(solicitado, 0.)
                    c.avanzar(0., .001)
                    self.assertEqual(c.integral, 0.)
                realizable = c.pedir([-.1, 0.], -.1, [-.1, 0., 0.])
                c.avanzar(realizable, .001)
                self.assertAlmostEqual(c.integral, -.0001)

    def test_gpi_permite_aislar_el_efecto_del_filtro(self):
        for tipo in ("brazo", "bola", "pendulo", "cubo"):
            with self.subTest(planta=tipo):
                r = simular_banco(dict(planta=tipo, controlador="GPI", observador="Kalman",
                                       referencia=dict(controlador="GPI", observador="Luenberger"),
                                       parametros=dict(instante=.04, relevo=.19, duracion=.4, ruido=.02)))
                a, b = r["GPI"], r["base"]
                j = a["columnas"].index("z1_m" if tipo=="bola" else "z1_rad")
                self.assertEqual(a["estimacion"]["uso"], "diagnóstico")
                self.assertEqual([f[:j] for f in a["muestras"]], [f[:j] for f in b["muestras"]])
                self.assertNotEqual([f[j] for f in a["muestras"]], [f[j] for f in b["muestras"]])
                self.assertEqual(a["metricas"]["rms"], b["metricas"]["rms"])

    def test_covarianza_e_innovacion_no_se_reinician_al_cambiar_de_agente(self):
        datos = dict(planta="brazo", controlador="ADRC", observador="Kalman",
                     parametros=dict(ruido=.02, semilla=21, duracion=.7, instante=.3, relevo=.415))
        normal, relevo = [simular_banco(dict(datos, escenario=k))["ADRC"] for k in ("normal", "fallo")]
        self.assertEqual(normal["estimacion"], relevo["estimacion"])
        self.assertEqual([m[:-1] for m in normal["muestras"]], [m[:-1] for m in relevo["muestras"]])
        self.assertEqual(relevo["muestras"][-1][-1], "B")
        info = relevo["estimacion"]
        self.assertAlmostEqual(info["R"], math.radians(.02)**2, places=17)
        f = dict(zip(relevo["columnas"], relevo["muestras"][-1]))
        self.assertAlmostEqual(f["sigma_rad"]**2, info["P"][0][0], places=18)
        self.assertAlmostEqual(f["nis"], f["innovacion_rad"]**2/info["S"])
        self.assertAlmostEqual(info["K"][0], 1-info["R"]/info["S"])

    def test_cobertura_y_nis_usan_solo_los_pasos_validos(self):
        r = simular_banco(dict(planta="bola", controlador="GPI", observador="Kalman",
                               parametros=dict(ruido=.05, semilla=37, duracion=.2, instante=.199,
                                               relevo=.08)))
        t = r["GPI"]
        datos = [dict(zip(t["columnas"], m)) for m in t["muestras"] if m[0] >= .199]
        self.assertEqual(len(datos), 2)
        cobertura = sum(abs(f["error_estimacion_m"]) <= 2*f["sigma_m"] for f in datos)
        self.assertEqual(t["metricas"]["cobertura_2sigma_pct"], 50*cobertura)
        self.assertAlmostEqual(t["metricas"]["nis_medio"], sum(f["nis"] for f in datos)/2)
        self.assertAlmostEqual(t["estimacion"]["R"], (.05/1000)**2, places=20)
        for k in ("nis_medio", "cobertura_2sigma_pct"):
            self.assertIsNone(r["base"]["metricas"][k])

    def test_barrido_incluye_ruido_y_todos_los_perfiles(self):
        filas = list(barrido(["brazo"], [1.]))
        self.assertEqual(len(filas), 24)
        self.assertEqual({f["ruido"] for f in filas}, {0., .02})
        self.assertEqual(len({(f["controlador"], f["observador"]) for f in filas}), 12)
        self.assertTrue(all(f["estado"] == "completo" and f["agente_final"] == "B" for f in filas))
        observado = next(f for f in filas if f["controlador"] == "ADRC"
                         and f["observador"] == "Kalman" and f["ruido"])
        self.assertLess(observado["rmse_posicion"], observado["rms_sensor"])

    def test_kalman_fem_solo_disponible_para_el_pendulo(self):
        for tipo in ("brazo", "cubo", "bola"):
            with self.subTest(planta=tipo), self.assertRaises(ValueError):
                validar(dict(planta=tipo, observador="Kalman FEM"))
            with self.assertRaises(ValueError):
                validar(dict(planta=tipo, referencia=dict(controlador="GPI", observador="Kalman FEM")))
        with self.assertRaises(ValueError):
            validar(dict(planta="pendulo", parametros=dict(q_modal=0.)))

    def test_kalman_fem_comparte_orden_de_columnas_y_relevo(self):
        entrada = dict(planta="pendulo", observador="Kalman FEM",
                       referencia=dict(controlador="ADRC", observador="Kalman"),
                       parametros=dict(semilla=27, ruido=.02, relevo=.707, instante=.3, duracion=1.4))
        r = simular_banco(entrada)
        traza, base = r["ADRC"], r["base"]
        self.assertEqual(traza["estado"], "completo")
        self.assertEqual(traza["columnas"], base["columnas"])
        self.assertEqual(traza["estimacion"]["orden"], 9)
        for clave in ("F", "P", "Q"):
            self.assertEqual([len(fila) for fila in traza["estimacion"][clave]], [9] * 9)
        for t, estimada in zip(traza["muestras"], base["muestras"]):
            self.assertEqual(len(t), len(traza["columnas"]))
            for col in ("z_theta2_rad", "z_flecha1_m", "z_flecha2_m", "z_par_Nm", "vel_proyectada_rad_s"):
                j = traza["columnas"].index(col)
                self.assertTrue(math.isfinite(t[j]))
                self.assertIsNone(estimada[j])
        sin_fallo = simular_banco(dict(entrada, escenario="normal"))["ADRC"]
        self.assertEqual([f[:-1] for f in traza["muestras"]], [f[:-1] for f in sin_fallo["muestras"]])
        self.assertEqual(traza["estimacion"], sin_fallo["estimacion"])
        self.assertEqual(traza["muestras"][-1][-1], "B")
        self.assertLess(traza["metricas"]["rmse_posicion"], traza["metricas"]["rms_sensor"])
        self.assertLess(traza["metricas"]["rmse_par_Nm"], .03)

    def test_kalman_fem_inicia_en_el_equilibrio_nominal_de_la_consigna(self):
        datos = dict(planta="pendulo", observador="Kalman FEM",
                     parametros=dict(objetivo=2., perturbacion=0., duracion=.25, instante=.04, relevo=.12))
        r = simular_banco(datos)["ADRC"]
        self.assertEqual(r["estado"], "completo")
        self.assertLess(r["metricas"]["rms"], 1e-8)
        self.assertLess(r["metricas"]["rmse_par_Nm"], 1e-8)

    def test_segundo_sensor_separa_cargas_sin_alterar_la_trayectoria_gpi(self):
        datos = dict(planta="pendulo", controlador="GPI", observador="Kalman FEM 2",
                     referencia=dict(controlador="GPI", observador="Kalman FEM"),
                     parametros=dict(ruido=.02, fuerza=.02, semilla=42))
        r = simular_banco(datos)
        dual, mono = r["GPI"], r["base"]
        self.assertEqual(dual["estado"], "completo")
        self.assertEqual(dual["columnas"], mono["columnas"])
        self.assertEqual(dual["estimacion"]["orden"], 10)
        self.assertEqual(dual["metricas"]["rms"], mono["metricas"]["rms"])
        j = dual["columnas"].index("z1_rad")
        for a, b in zip(dual["muestras"], mono["muestras"]):
            self.assertEqual(a[:j], b[:j])
            for col in ("medida_rad", "integral_rad_s", "memoria_gpi_rad_s2", "agente"):
                i = dual["columnas"].index(col)
                self.assertEqual(a[i], b[i])
            for col in ("medida2_rad", "innovacion2_rad", "z_fuerza_N"):
                i = dual["columnas"].index(col)
                self.assertTrue(math.isfinite(a[i]))
                self.assertIsNone(b[i])
        self.assertLess(dual["metricas"]["rmse_par_Nm"], mono["metricas"]["rmse_par_Nm"]/2)
        self.assertLess(dual["metricas"]["rmse_flecha1_mm"], mono["metricas"]["rmse_flecha1_mm"]/2)
        self.assertLess(dual["metricas"]["rmse_fuerza_N"], .01)
        self.assertAlmostEqual(dual["metricas"]["nis_medio"], 2., delta=.5)
        with self.assertRaises(ValueError):
            validar(dict(planta="pendulo", parametros=dict(q_fuerza=0.)))
