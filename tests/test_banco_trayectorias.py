"""Trayectorias, métricas y estrategias del banco simulado."""

from dataclasses import replace
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lab_adrc.agente_estrategia import ATRIBUTOS, LEYES, contrastar, leer_modelo, modelo, predecir
from lab_adrc.api import calcular_json
from lab_adrc.banco import PLANTAS, crear_planta, simular_banco, validar
from lab_adrc.control_banco import ControlBanco, Perfil
from lab_adrc.relevo_banco import Estado, Orden, intercambio_local
from lab_adrc.ros_banco import leer_csv, leer_enlace, resumen
from lab_adrc.seguimiento import Seguimiento
from lab_adrc.trayectorias import Referencia, crear_trayectoria, ejemplos
from scripts.entrenar_agente import ampliar, caso


def entrada(planta="brazo", **cambios):
    a = {"brazo": 30., "bola": 0., "pendulo": 0., "cubo": 0.}[planta]
    b = {"brazo": 32., "bola": 2., "pendulo": .15, "cubo": .1}[planta]
    return dict(planta=planta, parametros=dict(duracion=.6, instante=.3, relevo=.237,
                                              perturbacion=0., ruido=.01),
                trayectoria=dict(tipo="puntos", puntos=[[0, a], [.413, b], [.6, a]])) | cambios


class PerfilMovimientoTest(unittest.TestCase):
    def test_enlace_del_navegador_importa_sin_conexion_y_sin_cambiar_la_ley(self):
        d = leer_enlace("https://ejemplo.invalid/MLOP/?planta=brazo&trayectoria=puntos&"
                        "puntos=0%3A30%2C1.2%3A42%2C2.8%3A18%2C4%3A30&"
                        "estrategia=comparar&referencia=ADRC%2FESO&senal=salida_deg")
        self.assertEqual(d, dict(planta="brazo", escenario="fallo", trayectoria=ejemplos("brazo")["puntos"],
                                 referencia=dict(controlador="ADRC", observador="ESO"),
                                 estrategia="comparar", parametros={}))
        onda = leer_enlace("?planta=pendulo&trayectoria=onda&controlador=PID&observador=Kalman+FEM+2"
                           "&centro=0&amplitud=0.7&ciclos=2&semilla=22&escenario=normal")
        self.assertEqual(onda["observador"], "Kalman FEM 2")
        self.assertEqual(onda["parametros"]["semilla"], 22)
        self.assertEqual(onda["trayectoria"], dict(tipo="onda", centro=0., amplitud=.7, ciclos=2))
        self.assertEqual(leer_enlace("?planta=bola&trayectoria=rampa")["trayectoria"],
                         ejemplos("bola")["rampa"])
        for invalido in ("?planta=brazo&planta=cubo", "?planta=brazo&ajeno=3",
                         "?planta=cubo&puntos=0:1,1:2", "?planta=bola&wc=nan",
                         "?planta=brazo&trayectoria=onda&ciclos=1.2",
                         "?planta=bola&trayectoria=puntos&puntos=0:1,1:101"):
            with self.assertRaises(ValueError):
                leer_enlace(invalido)

    def test_csv_reutilizable_con_la_unidad_de_la_planta(self):
        ejemplo = Path(__file__).resolve().parents[1]/"examples/ros2/trayectoria_brazo.csv"
        self.assertEqual(leer_csv(ejemplo, "brazo"), ejemplos("brazo")["puntos"])
        with self.assertRaises(ValueError):
            leer_csv(ejemplo, "bola")
        with TemporaryDirectory() as temporal:
            ruta = Path(temporal)/"puntos.csv"
            ruta.write_text("t_s;consigna_mm\n0;0\n0,5;1,5\n", encoding="utf-8-sig")
            tr = leer_csv(ruta, "bola")
            self.assertEqual(tr["puntos"], [[0, 0], [.5, 1.5]])
            info = resumen(simular_banco(entrada("bola", trayectoria=tr)))
            self.assertEqual(info["ADRC"]["turnos"], ["A", "B"])
            self.assertNotIn("muestras", info["ADRC"])
            self.assertEqual(info["trayectoria"], tr)

    def test_quintica_analitica_reposo_y_espera(self):
        p = validar(dict(planta="brazo"))[2]
        tr = crear_trayectoria("brazo", p, {"tipo":"rampa", "puntos":[[0, 0], [2, 60]]})
        self.assertEqual(tr.tiempos, (0., 2., 4.))
        q, v, a = tr.evaluar(1.)
        self.assertAlmostEqual(q, math.pi/6)
        self.assertAlmostEqual(v, 1.875*math.pi/6)
        self.assertAlmostEqual(a, 0.)
        for t in (0., 2., 3., 4.):
            self.assertEqual(tr.evaluar(t)[1:], (0., 0.))
        self.assertAlmostEqual(tr.evaluar(4.).posicion, math.pi/3)
        self.assertLess(abs(tr.evaluar(2.-1e-7).aceleracion), 1e-6)

    def test_onda_con_derivadas_en_segundos(self):
        p = validar(dict(planta="bola"))[2]
        tr = crear_trayectoria("bola", p, ejemplos("bola")["onda"])
        self.assertEqual(tr.evaluar(0), Referencia(0., 0., 0.))
        self.assertEqual(tr.evaluar(4), tr.evaluar(0))
        self.assertAlmostEqual(tr.evaluar(1.).posicion, .012)
        eps = 1e-5
        for t in (.25, .35, .821, 1., 2., 3.95):
            antes, actual, despues = (tr.evaluar(k) for k in (t-eps, t, t+eps))
            self.assertAlmostEqual((despues[0]-antes[0])/(2*eps), actual.velocidad, places=8)
            self.assertAlmostEqual((despues[1]-antes[1])/(2*eps), actual.aceleracion, places=7)

    def test_rechaza_pares_fuera_de_rango_y_fuera_de_la_rejilla(self):
        for puntos in ([], [[0, 1]], [[.1, 0], [.2, 1]], [[0, 0], [0, 2]], [[0, 0], [5, 1]],
                       [[0, 1], [.1234, 0]], [[0, True], [1, 1]], [[0, 0], [1, 61]],
                       [[0, 0], [1, math.inf]], [[0, 0], [1, float("nan")]],
                       [[0, 0], [2, 1], [1, 0]], [[0, 0], "a"], [[i/100, 0] for i in range(41)]):
            with self.subTest(puntos=puntos), self.assertRaises(ValueError):
                validar(dict(planta="brazo", trayectoria=dict(tipo="puntos", puntos=puntos)))
        for trayectoria in ("recta", [], {"tipo": "x"}, {"tipo": "puntos", "u": 4},
                            dict(tipo="onda", amplitud=1, centro=60, ciclos=1),
                            dict(tipo="onda", amplitud=1, centro=0, ciclos=True),
                            dict(tipo="onda", amplitud=0, centro=30, ciclos=1),
                            dict(tipo="onda", amplitud=1, centro=30, ciclos=5)):
            with self.subTest(trayectoria=trayectoria), self.assertRaises(ValueError):
                validar(dict(planta="brazo", trayectoria=trayectoria))
        with self.assertRaises(ValueError):
            validar(entrada("bola", trayectoria=ejemplos("brazo")["onda"] | {"amplitud":200}))

    def test_aceleracion_y_velocidad_de_referencia_llegan_a_cada_ley(self):
        tipo, _, p = validar(dict(planta="brazo"))
        brazo = crear_planta(tipo, p)
        for nombre in LEYES:
            with self.subTest(ley=nombre):
                c = ControlBanco(Perfil(nombre,"ESO"), tipo, brazo, p)
                q = brazo.inicial[0]
                base = c.pedir([q, 0.], q, [q, 0., 0.])
                u = c.pedir([q, 0.], q, [q, 0., 0.], Referencia(q, .1, -.2))
                kd = c.k3 if nombre == "GPI" else c.kd
                self.assertAlmostEqual((u-base)*c.b0, .1*kd-.2)

    def test_bola_usa_distancia_desde_centro_y_sensor_desde_extremo(self):
        d = entrada("bola")
        d["parametros"].update(objetivo=10.)
        d["trayectoria"]["puntos"][0][1] = 10.
        r = simular_banco(d)["ADRC"]
        inicio = dict(zip(r["columnas"], r["muestras"][0]))
        self.assertAlmostEqual(inicio["posicion_m"], .21)
        self.assertAlmostEqual(inicio["salida_mm"], 10.)
        self.assertAlmostEqual(inicio["consigna_mm"], 10.)
        self.assertAlmostEqual(inicio["error_mm"], 0.)

    def test_recorrido_no_reinicia_al_cambiar_de_agente(self):
        for tipo, ley, obs in (("brazo","ADRC","ESO"), ("bola","GPI","Kalman"),
                               ("pendulo","PID","Kalman FEM 2"), ("cubo","ESTADOS","Luenberger")):
            with self.subTest(planta=tipo, metodo=ley):
                d = entrada(tipo, controlador=ley, observador=obs)
                r = simular_banco(d)
                a = r[ley]
                normal = simular_banco(d | {"escenario":"normal"})[ley]
                self.assertEqual(a["estado"], "completo")
                self.assertEqual(r["base"]["plan"], a["plan"])
                self.assertEqual([f[:-1] for f in a["muestras"]], [f[:-1] for f in normal["muestras"]])
                self.assertEqual(a["estimacion"], normal["estimacion"])
                self.assertEqual(len(a["columnas"]), len(a["muestras"][0]))
                g = a["seguimiento"]
                self.assertEqual((g["intervalos"], g["agentes"]["A"]["intervalos"],
                                  g["agentes"]["B"]["intervalos"]), (600,237,363))
                self.assertAlmostEqual(sum(m["rms"]**2*m["intervalos"] for m in g["agentes"].values()),
                                       g["rms"]**2*g["intervalos"])
                unidad = "mm" if tipo == "bola" else "deg"
                self.assertIn(.413, [f[0] for f in a["muestras"]])
                for fila in a["muestras"]:
                    f = dict(zip(a["columnas"], fila))
                    self.assertAlmostEqual(f["error_"+unidad], f["salida_"+unidad]-f["consigna_"+unidad])
                ordenes = [e for e in a["eventos"] if e["grado"] == 90]
                self.assertEqual([e["plan"] for e in ordenes], [a["plan"]]*2)
                self.assertNotEqual(ordenes[1]["consigna"], ordenes[0]["consigna"])
                self.assertEqual(ordenes[1]["meta"], ordenes[0]["meta"])

    def test_cambio_de_ruta_con_la_misma_meta_no_concede_turno(self):
        def intercambio(estado):
            recibido = Estado.leer(estado.codificar())
            o = intercambio_local(recibido)
            if o is None:
                return None
            o = Orden.leer(o.codificar())
            return replace(o, plan="0"*64) if o.agente == "B" else o
        r = simular_banco(entrada(), intercambio)["ADRC"]
        self.assertEqual(r["estado"], "sin_confirmacion")
        self.assertEqual(r["muestras"][-1][0], .237)
        self.assertIsNone(r["muestras"][-1][-1])
        self.assertFalse(r["seguimiento"]["completo"])
        self.assertIsNone(r["seguimiento"]["error_final"])
        self.assertEqual(r["seguimiento"]["intervalos"], 237)
        self.assertEqual(r["muestras"][-1][r["columnas"].index("aplicado_Nm")], 0.)

    def test_metricas_no_cuentan_dos_veces_el_instante_del_relevo(self):
        s = Seguimiento(.001)
        s.registrar("A",0.,-3.,2.,1.)
        s.registrar("B",.001,4.,-2.,-2.)
        m = s.resumen(-.1, True)
        self.assertEqual(m["rms"], math.sqrt(12.5))
        self.assertEqual(m["iae"], .007)
        self.assertEqual(m["saturacion_pct"], 50.)
        self.assertEqual(m["error_final"], -.1)
        self.assertAlmostEqual(m["esfuerzo_rms_Nm"], math.sqrt(2.5))


class AgenteEstrategiaTest(unittest.TestCase):
    def test_memoria_propia_recalcula_las_leyes_y_distingue_la_mecanica(self):
        datos = simular_banco(entrada(estrategia="comparar"))
        ley = datos["principal"]
        # Se ignoran la etiqueta y la tabla exportadas, incluso si alguien las editó.
        datos.update(principal="inventada", agente_ia={"eleccion":"otra"})
        with TemporaryDirectory() as d:
            archivo, memoria = Path(d)/"banco.json", Path(d)/"personal.json"
            archivo.write_text(json.dumps(datos), encoding="utf-8")
            inicial = len(modelo()["brazo"])
            nuevo = ampliar([archivo, archivo])
            self.assertEqual(len(nuevo["ejemplos"]["brazo"]), inicial+1)
            self.assertEqual(nuevo["ejemplos"]["brazo"][-1][1], ley)
            self.assertNotIn("validacion", nuevo)
            self.assertIn("validacion_inicial", nuevo)
            memoria.write_text(json.dumps(nuevo), encoding="utf-8")
            with patch.dict(os.environ, MLOP_EXPERIENCIA=str(memoria)):
                propuesta = simular_banco(entrada(estrategia="ia"))["agente_ia"]
                self.assertTrue(propuesta["personalizado"])
                self.assertEqual(propuesta["prediccion"], ley)
                self.assertLess(propuesta["distancia_min"], 1e-6)
            self.assertEqual(len(modelo()["brazo"]), inicial)
            datos["parametros"]["friccion"] *= 2
            archivo.write_text(json.dumps(datos), encoding="utf-8")
            segunda = ampliar([archivo], memoria)["ejemplos"]["brazo"]
            self.assertEqual(len(segunda), inicial+2)
            self.assertNotEqual(segunda[-1][0], segunda[-2][0])
            datos["escenario"] = "aislado"
            archivo.write_text(json.dumps(datos), encoding="utf-8")
            with self.assertRaises(ValueError):
                ampliar([archivo])
            nuevo["ejemplos"]["brazo"][0][1] = "desconocida"
            memoria.write_text(json.dumps(nuevo), encoding="utf-8")
            with self.assertRaises(ValueError):
                leer_modelo(memoria)

    def test_modelo_solo_usa_ejemplos_de_su_planta(self):
        for planta in PLANTAS:
            casos = modelo()[planta]
            self.assertGreaterEqual(len(casos), 5)
            for vector, ley in casos:
                self.assertEqual(len(vector), len(ATRIBUTOS))
                self.assertTrue(all(map(math.isfinite, vector)))
                self.assertIn(ley, LEYES)
            vector, ley = casos[0]
            ia = predecir(planta, vector)
            self.assertEqual(ia["prediccion"], ley)
            self.assertAlmostEqual(sum(ia["peso"].values()), 1.)
            self.assertEqual(ia["distancia_min"], 0.)

    def test_menor_rms_se_mide_con_el_mismo_plan_y_eso(self):
        d = entrada(estrategia="comparar")
        r = json.loads(calcular_json("/api/banco", json.dumps(d)))
        a = r["agente_ia"]
        self.assertEqual(len(a["pruebas"]), 4)
        mejor = min((f for f in a["pruebas"] if f["estado"]=="completo"), key=lambda f:f["rms"])
        self.assertEqual(r["principal"], mejor["ley"])
        self.assertEqual(r["observador"], "ESO")
        self.assertEqual(r[r["principal"]]["seguimiento"]["rms"], mejor["rms"])

    def test_rechaza_mezclar_la_eleccion_manual_con_ia(self):
        for d in (dict(planta="brazo", estrategia="ia"), entrada(estrategia="otra"),
                  entrada(estrategia="ia", observador="Kalman"),
                  entrada(estrategia="comparar", controlador="GPI"),
                  entrada(estrategia="comparar", escenario="aislado")):
            with self.assertRaises(ValueError):
                validar(d)

    def test_no_elige_recorridos_truncados_ni_fabrica_un_ganador(self):
        tipo, escenario, p = validar(entrada())
        plan = crear_trayectoria(tipo, p, entrada()["trayectoria"])
        elegido, ensayos = contrastar(tipo, "aislado", p, plan)
        self.assertIsNone(elegido)
        self.assertTrue(all(f["estado"] == "aislado" for f in ensayos))
        d = caso("pendulo", 74) | dict(estrategia="ia")
        # Forzar el fallo de predicción independientemente de la memoria entrenada.
        with patch("lab_adrc.agente_estrategia.predecir",
                   return_value={"prediccion":"PID", "observador":"ESO"}):
            r = simular_banco(d)
        ia = r["agente_ia"]
        self.assertTrue(ia["respaldo"])
        self.assertEqual(r["principal"], "ESTADOS")
        self.assertNotEqual(ia["comprobacion"]["estado"], "completo")
        self.assertEqual(r[r["principal"]]["estado"], "completo")
        with self.assertRaisesRegex(ValueError, "Ninguna ley"):
            simular_banco(caso("pendulo", 78) | dict(estrategia="comparar"))
