"""Contrato compartido de las cuatro plantas y de la API del banco."""
import json
from math import cos, pi, sin
import threading
from http.client import HTTPConnection
from http.server import HTTPServer
import unittest

from lab_adrc.banco import PLANTAS, configuracion, crear_planta, simular_banco, validar
from lab_adrc.relevo_banco import intercambio_local
from lab_adrc.servidor import Lab


def brazo(**parametros):
    return simular_banco(dict(planta="brazo", parametros=parametros))


class DinamicaBancoTest(unittest.TestCase):
    def test_brazo_ligero_con_friccion_alta(self):
        p = dict(masa=.1, longitud=.15, carga=0., friccion=.2, viscosidad=.3,
                 duracion=.4, instante=.1, relevo=.2)
        nominal = brazo(**p)["ADRC"]
        fino = brazo(**p, paso_ms=.5)["ADRC"]
        self.assertGreater(nominal["subpasos"], 1)
        self.assertLess(nominal["metricas"]["max_residuo_J"], 1e-6)
        self.assertAlmostEqual(nominal["metricas"]["pico"], fino["metricas"]["pico"], delta=.02)

    def test_parametros_comunes_y_limites(self):
        for tipo in PLANTAS:
            p = validar(dict(planta=tipo))[2]
            self.assertEqual(set(p), set(configuracion()[tipo]["campos"]))
            self.assertEqual(p["wc_b"], p["wc"])
            self.assertEqual(p["wo_b"], p["wo"])
            for invalido in ({"gravedad": True}, {"wc": -1}, {"wc_b": 0},
                             {"wo": float("nan")}, {"paso_ms": .75}, {"instante": 4.},
                             {"duracion": 1.}, {"relevo": 4.}, {"friccion": -1},
                             {"paso_ms": 1., "instante": .0005}, {"masa_total": 2}):
                with self.subTest(tipo=tipo, datos=invalido), self.assertRaises(ValueError):
                    validar(dict(planta=tipo, parametros=invalido))
        for datos in (None, {}, {"planta": []}, {"planta": "otra"}, {"planta": "brazo", "x": 2},
                      {"planta": "brazo", "escenario": "sin_control"},
                      {"planta": "pendulo", "parametros": {"elementos": 3.5}}):
            with self.assertRaises(ValueError):
                validar(datos)

    def test_par_de_fuerzas_y_disipacion_del_brazo(self):
        tipo, _, p = validar(dict(planta="brazo", parametros={
            "gravedad": 0, "longitud": .3, "fuerza_x": 1., "fuerza_z": -2.,
            "resorte": .1, "viscosidad": .07, "friccion": .025}))
        m = crear_planta(tipo, p)
        self.assertAlmostEqual(m.j, (.3/3+.12)*.3**2)
        self.assertEqual(m.par_punta(0), 0.)
        m.cargar(True)
        q = pi/6
        par = .3*(-2*cos(q)-sin(q))
        self.assertAlmostEqual(m.par_punta(q), par)
        for v in (-.2, 0., .2):
            f = m.derivada([q, v], .05, -.03)
            entrada, perdida = m.potencias([q, v], .05, -.03)
            self.assertAlmostEqual(entrada, (.02+par)*v)
            self.assertAlmostEqual(entrada-perdida, m.j*f[1]*v+.1*q*v)
            self.assertGreaterEqual(perdida, 0.)

    def test_relevo_conserva_estado_y_observador_hasta_aplicar_otro_perfil(self):
        config = {"wc": 7., "relevo": 1.753, "fuerza_z": -.25}
        continuo = simular_banco(dict(planta="brazo", escenario="normal", parametros=config))
        relevo = brazo(**config)
        distinto = brazo(**config, wc_b=10, wo_b=42, escala_b0_b=.95)
        for k in ("base", "ADRC"):
            esperado, mismo, otro = (r[k]["muestras"] for r in (continuo, relevo, distinto))
            self.assertEqual([x[:-1] for x in esperado], [x[:-1] for x in mismo])
            i = next(i for i, f in enumerate(mismo) if f[0] == 1.753)
            self.assertEqual(mismo[:i], otro[:i])
            self.assertEqual(otro[i][-1], "B")
            self.assertEqual(otro[i][:3], mismo[i][:3])
            self.assertNotEqual(otro[i+1][1], mismo[i+1][1])
            for nombre in ("z1_rad", "z2_rad_s", "z3_rad_s2"):
                j = relevo[k]["columnas"].index(nombre)
                self.assertEqual(otro[i][j], mismo[i][j])
            self.assertEqual([x["agente"] for x in distinto[k]["eventos"]
                              if x["grado"] == 90], ["A", "B"])

    def test_parada_no_simula_recuperacion_sin_datos(self):
        for escenario, bus, motivo in (("aislado", None, "aislado"),
                                       ("fallo", lambda e: intercambio_local(e) if e.turno == "A" else None,
                                        "sin_confirmacion")):
            r = simular_banco(dict(planta="brazo", escenario=escenario,
                                   parametros={"relevo": .1355, "paso_ms": .5}), bus)
            for tipo in ("base", "ADRC"):
                a = r[tipo]
                self.assertEqual(a["estado"], motivo)
                fila = dict(zip(a["columnas"], a["muestras"][-1]))
                self.assertEqual(fila["t_s"], .1355)
                self.assertEqual(fila["aplicado_Nm"], 0)
                self.assertIsNone(fila["agente"])
                for k in ("pico", "rms", "recuperacion_s", "saturacion_pct"):
                    self.assertIsNone(a["metricas"][k])

    def test_convergencia_rechazo_y_balance_del_brazo(self):
        r = brazo()
        fino = brazo(paso_ms=.5)
        self.assertEqual(r["ADRC"]["estado"], "completo")
        self.assertLess(r["ADRC"]["metricas"]["rms"], r["base"]["metricas"]["rms"]/2)
        self.assertIsNotNone(r["ADRC"]["metricas"]["recuperacion_s"])
        for k in ("base", "ADRC"):
            self.assertLess(r[k]["metricas"]["max_residuo_J"], 1e-8)
            self.assertAlmostEqual(r[k]["metricas"]["pico"], fino[k]["metricas"]["pico"], delta=.15)
            self.assertEqual(len(r[k]["columnas"]), len(r[k]["muestras"][0]))
        fuera = brazo(limite=.1, objetivo=0., carga=.35)
        self.assertEqual(fuera["ADRC"]["estado"], "limite_articular")
        self.assertIsNone(fuera["ADRC"]["metricas"]["recuperacion_s"])


class ApiBancoTest(unittest.TestCase):
    def test_banco_http(self):
        with HTTPServer(("127.0.0.1", 0), Lab) as servidor:
            hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
            hilo.start()
            c = HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
            try:
                for ruta in ("/banco?planta=bola", "/banco.js", "/mecanismos.js", "/banco.css"):
                    c.request("GET", ruta)
                    r = c.getresponse()
                    self.assertEqual(r.status, 200)
                    self.assertGreater(len(r.read()), 100)
                c.request("GET", "/api/banco/config")
                config = json.loads(c.getresponse().read())
                self.assertFalse(config["ros2"])
                self.assertEqual(set(config["plantas"]), set(PLANTAS))
                for codigo, datos, extras in (
                    (200, {"planta": "brazo", "escenario": "fallo"}, {}),
                    (400, {"planta": "bola", "parametros": {"wo": False}}, {}),
                    (403, {"planta": "cubo"}, {"Origin": "https://example.org"}),
                    (415, {"planta": "brazo"}, {"Content-Type": "text/plain"}),
                    (413, {"planta": "x"*4096}, {}),
                ):
                    c.request("POST", "/api/banco", json.dumps(datos),
                              {"Content-Type": "application/json"} | extras)
                    r = c.getresponse()
                    self.assertEqual(r.status, codigo)
                    contenido = json.loads(r.read())
                    if codigo == 200:
                        self.assertEqual(contenido["transporte"], "Local")
                        self.assertEqual(contenido["ADRC"]["muestras"][-1][-1], "B")
            finally:
                c.close()
                servidor.shutdown()
                hilo.join(3)
