import unittest

from lab_adrc.banco import simular_banco
from lab_adrc.fem import mv
from lab_adrc.flexibles import CAMPOS, Flexible


def planta(tipo, **ajustes):
    parametros = {nombre: campo[0] for nombre, campo in CAMPOS[tipo].items()}
    return Flexible(tipo, parametros | ajustes)


class BancoFlexibles(unittest.TestCase):
    def test_inicio_en_equilibrio_con_consigna_desplazada(self):
        for tipo, ajustes in (("bola", {"objetivo": 60}), ("pendulo", {"objetivo": 2}),
                              ("bola", {"gravedad": 0, "objetivo": 60}),
                              ("pendulo", {"gravedad": 0, "suspension2": 0, "objetivo": 2})):
            with self.subTest(tipo=tipo, ajustes=ajustes):
                modelo = planta(tipo, **ajustes)
                x = modelo.inicial
                self.assertIsNone(modelo.validez(x))
                self.assertEqual(modelo.error(x), 0.)
                self.assertGreater(modelo.b0, 0.)
                self.assertAlmostEqual(modelo.entrada_eso(x, modelo.sesgo), 0.)
                for componente in modelo.derivada(x, modelo.sesgo, 0.):
                    self.assertAlmostEqual(componente, 0.)

    def test_fuerza_externa_aporta_trabajo_y_friccion_disipa_energia(self):
        for tipo, carga_generalizada in (("bola", [1., 0., 0.]),
                                         ("pendulo", [.34, .27, 1., 1.])):
            with self.subTest(tipo=tipo):
                modelo = planta(tipo, fuerza=.05)
                x = modelo.inicial.copy()
                n = len(x)//2
                x[n:] = [.07*(-1)**i for i in range(n)]
                sin_fuerza = modelo.derivada(x, .01, -.02)[n:]
                potencia_inicial, perdida_inicial = modelo.potencias(x, .01, -.02)
                self.assertGreater(perdida_inicial, 0.)
                modelo.cargar(True)
                con_fuerza = modelo.derivada(x, .01, -.02)[n:]
                delta = [a-b for a, b in zip(con_fuerza, sin_fuerza)]
                for real, esperado in zip(mv(modelo.extra["matrices"]["M"], delta), carga_generalizada):
                    self.assertAlmostEqual(real, .05*esperado)
                potencia_final, perdida_final = modelo.potencias(x, .01, -.02)
                self.assertAlmostEqual(potencia_final-potencia_inicial,
                                       .05*sum(f*v for f, v in zip(carga_generalizada, x[n:])))
                self.assertEqual(perdida_final, perdida_inicial)
                modelo.cargar(False)
                self.assertEqual(modelo.derivada(x, .01, -.02)[n:], sin_fuerza)

    def test_adrc_rechaza_carga_en_configuraciones_por_defecto(self):
        for tipo, unidad in (("bola", "mm"), ("pendulo", "°")):
            with self.subTest(tipo=tipo):
                r = simular_banco({"planta": tipo})
                self.assertEqual(r["unidad"], unidad)
                for ensayo in (r["base"], r["ADRC"]):
                    self.assertEqual(ensayo["estado"], "completo")
                    self.assertLess(ensayo["metricas"]["max_residuo_J"], 1e-6)
                    self.assertEqual(ensayo["muestras"][-1][0], 4.)
                base, adrc = r["base"]["metricas"], r["ADRC"]["metricas"]
                self.assertLess(adrc["pico"], base["pico"])
                self.assertLess(adrc["rms"], .5*base["rms"])
                self.assertIsNotNone(adrc["recuperacion_s"])

    def test_control_adrc_se_recupera_con_el_torque_limitado(self):
        for tipo, ajustes in (("bola", {"limite": .055, "wo": 20}),
                              ("pendulo", {"limite": .13, "perturbacion": .085})):
            with self.subTest(tipo=tipo):
                r = simular_banco({"planta": tipo, "escenario": "normal", "parametros": ajustes})
                adrc = r["ADRC"]
                self.assertEqual(adrc["estado"], "completo")
                self.assertLess(adrc["metricas"]["rms"], r["base"]["metricas"]["rms"])
                self.assertGreater(adrc["metricas"]["saturacion_pct"], 0.)
                self.assertIsNotNone(adrc["metricas"]["recuperacion_s"])
                indice = adrc["columnas"].index("aplicado_Nm")
                self.assertTrue(all(abs(fila[indice]) <= ajustes["limite"] for fila in adrc["muestras"]))

    def test_subpasos_con_amortiguamiento_alto_y_limites_fisicos(self):
        ajustes = {"viscosidad": .10, "viscosidad2": .10, "masa_lineal": .45, "masa_lineal2": .45}
        pendulo = planta("pendulo", **ajustes)
        self.assertGreater(pendulo.subpasos(.001), pendulo.subpasos(.0005))
        r = simular_banco({"planta": "pendulo", "escenario": "normal", "parametros": ajustes})
        self.assertEqual(r["ADRC"]["subpasos"], pendulo.subpasos(.001))
        self.assertLess(r["ADRC"]["metricas"]["max_residuo_J"], 1e-6)
        self.assertEqual(r["ADRC"]["estado"], "completo")

        bola = planta("bola")
        self.assertEqual(bola.validez([0., *bola.inicial[1:]]), "salida_del_riel")
        x = bola.inicial.copy()
        x[2] = .03
        self.assertEqual(bola.validez(x), "salida_del_rango_de_pequena_flexion")
        x = pendulo.inicial.copy()
        x[1] = .23
        self.assertEqual(pendulo.validez(x), "salida_de_la_zona_lineal")


if __name__ == "__main__":
    unittest.main()
