"""Integración de los controladores y observadores del banco de dinámica."""

from http.client import HTTPConnection
from http.server import HTTPServer
import json
from math import degrees, sqrt
from threading import Thread
import unittest

from lab_adrc.banco import simular_banco
from lab_adrc.relevo_banco import intercambio_local
from lab_adrc.servidor import Lab


HORIZONTE = {"duracion": .2, "instante": .04, "relevo": .121}
METRICAS = ("rms_sensor", "rmse_posicion", "rmse_velocidad", "esfuerzo_rms_Nm")


def ensayo(planta="brazo", parametros=None, **metodos):
    return dict(planta=planta, parametros=HORIZONTE | (parametros or {}), **metodos)


def filas(trayectoria):
    return {muestra[0]: dict(zip(trayectoria["columnas"], muestra))
            for muestra in trayectoria["muestras"]}


def rms(valores):
    return sqrt(sum(valor ** 2 for valor in valores) / len(valores))


class BancoControlTest(unittest.TestCase):
    def test_referencia_clasica_implicita_o_nula(self):
        implicita = simular_banco(ensayo())
        explicita = simular_banco(ensayo(controlador="ADRC", observador="ESO", referencia=None))
        for resultado in (implicita, explicita):
            self.assertEqual(resultado["principal"], "ADRC")
            self.assertEqual(resultado["ADRC"]["controlador"], "ADRC")
            self.assertEqual(resultado["ADRC"]["observador"], "ESO")
            self.assertEqual(resultado["base"]["nombre"], resultado["comparador"])
        for clave in ("ADRC", "base"):
            self.assertEqual(implicita[clave]["muestras"], explicita[clave]["muestras"])

    def test_rechaza_metodos_y_parametros_invalidos(self):
        for seleccion in ({"controlador": "PD"}, {"controlador": []}, {"observador": "otro"},
                          {"observador": "Luenberger"}, {"referencia": "PID"},
                          {"referencia": {"controlador": "GPI", "observador": []}},
                          {"referencia": {"controlador": "ADRC", "observador": "Luenberger"}}):
            with self.subTest(seleccion=seleccion), self.assertRaises(ValueError):
                simular_banco(ensayo(**seleccion))
        for parametros in ({"ruido": -.01}, {"ruido": float("nan")}, {"semilla": True},
                           {"semilla": -1}, {"semilla": .5}, {"semilla": 2**31},
                           {"sigma_kalman": 0}, {"q_kalman": 0}, {"factor_i": -1},
                           {"factor_gpi": -1}, {"factor_i_b": -1}, {"factor_gpi_b": -1}):
            with self.subTest(parametros=parametros), self.assertRaises(ValueError):
                simular_banco(ensayo(parametros=parametros))

    def test_metodos_nominales_y_columnas_exportables_en_cada_planta(self):
        for planta, magnitud, principal, referencia in (
            ("brazo", "rad", ("ADRC", "Kalman"), ("PID", "Luenberger")),
            ("bola", "m", ("GPI", "ESO"), ("GPI", "Kalman")),
            ("pendulo", "rad", ("ESTADOS", "Luenberger"), ("ADRC", "ESO")),
            ("cubo", "rad", ("PID", "ESO"), ("ESTADOS", "Kalman")),
        ):
            with self.subTest(planta=planta):
                controlador, observador = principal
                resultado = simular_banco(ensayo(
                    planta, controlador=controlador, observador=observador,
                    referencia=dict(zip(("controlador", "observador"), referencia))))
                json.dumps(resultado, allow_nan=False)
                self.assertEqual(resultado["principal"], controlador)
                ensayos = resultado[controlador], resultado["base"]
                principal_id, referencia_id = (traza["eventos"][0]["mision"] for traza in ensayos)
                self.assertNotEqual(principal_id, referencia_id)
                for traza, (control, obs) in zip(ensayos, (principal, referencia)):
                    self.assertEqual((traza["controlador"], traza["observador"]), (control, obs))
                    self.assertTrue(traza["nombre"])
                    self.assertEqual(traza["estado"], "completo")
                    self.assertEqual(traza["columnas"][-1], "agente")
                    self.assertEqual(traza["muestras"][-1][0], HORIZONTE["duracion"])
                    aplican = {
                        f"medida_{magnitud}": True,
                        f"innovacion_{magnitud}": True,
                        f"error_estimacion_{magnitud}": True,
                        f"error_velocidad_{magnitud}_s": True,
                        f"sigma_{magnitud}": obs == "Kalman",
                        f"z3_{magnitud}_s2": obs != "Luenberger",
                        f"integral_{magnitud}_s": control in ("PID", "GPI"),
                        f"memoria_gpi_{magnitud}_s2": control == "GPI",
                    }
                    muestras = filas(traza)
                    for fila in muestras.values():
                        for columna, aplica in aplican.items():
                            if aplica:
                                self.assertIsInstance(fila[columna], (int, float), columna)
                            else:
                                self.assertIsNone(fila[columna], columna)
                    if obs == "Kalman":
                        self.assertTrue(all(fila[f"sigma_{magnitud}"] > 0
                                            for fila in muestras.values()))

    def test_ruido_repetible_y_compartido_entre_trayectorias(self):
        parametros = {"ruido": .4, "semilla": 2**31 - 1}
        seleccion = dict(controlador="PID", observador="Kalman",
                         referencia={"controlador": "ESTADOS", "observador": "Luenberger"})
        primero = simular_banco(ensayo(parametros=parametros, **seleccion))
        repetido = simular_banco(ensayo(parametros=parametros, **seleccion))
        otra_semilla = simular_banco(ensayo(parametros=parametros | {"semilla": 0}, **seleccion))
        for clave in ("PID", "base"):
            self.assertEqual(primero[clave]["muestras"], repetido[clave]["muestras"])
        pid, base = (filas(primero[clave]) for clave in ("PID", "base"))
        self.assertEqual(list(pid), list(base))
        self.assertTrue(any(pid[t]["angulo_rad"] != base[t]["angulo_rad"] for t in pid))
        ruido_pid = [fila["medida_rad"] - fila["angulo_rad"] for fila in pid.values()]
        ruido_base = [fila["medida_rad"] - fila["angulo_rad"] for fila in base.values()]
        for a, b in zip(ruido_pid, ruido_base):
            self.assertAlmostEqual(a, b, places=14)
        self.assertGreater(rms(ruido_pid), 0)
        self.assertNotEqual(primero["PID"]["muestras"], otra_semilla["PID"]["muestras"])

    def test_metricas_de_estimacion_y_esfuerzo_desde_la_carga(self):
        parametros = {"instante": .199, "ruido": .2, "semilla": 9}
        for planta, magnitud, posicion, velocidad, convertir in (
            ("brazo", "rad", "angulo_rad", "velocidad_rad_s", degrees),
            ("bola", "m", "posicion_m", "velocidad_m_s", lambda metros: 1000 * metros),
        ):
            with self.subTest(planta=planta):
                resultado = simular_banco(ensayo(planta, parametros, observador="Kalman"))
                traza = resultado["ADRC"]
                carga = [fila for t, fila in filas(traza).items() if t >= parametros["instante"]]
                self.assertEqual(len(carga), 2)
                esperadas = (
                    rms([convertir(fila[f"medida_{magnitud}"] - fila[posicion]) for fila in carga]),
                    rms([convertir(fila[f"z1_{magnitud}"] - fila[posicion]) for fila in carga]),
                    rms([convertir(fila[f"z2_{magnitud}_s"] - fila[velocidad]) for fila in carga]),
                    rms([fila["aplicado_Nm"] for fila in carga]),
                )
                for metrica, esperado in zip(METRICAS, esperadas):
                    self.assertAlmostEqual(traza["metricas"][metrica], esperado)

    def test_relevo_conserva_observador_y_memoria_de_control(self):
        seleccion = dict(controlador="GPI", observador="Luenberger",
                         referencia={"controlador": "PID", "observador": "Kalman"})
        parametros = {"factor_i": .5, "factor_i_b": 1.5, "factor_gpi": .5,
                      "factor_gpi_b": 2, "wo_b": 45, "ruido": .1, "semilla": 8}
        normal, fallo = (simular_banco(ensayo(parametros=parametros, escenario=escenario, **seleccion))
                         for escenario in ("normal", "fallo"))
        relevo = HORIZONTE["relevo"]
        for clave in ("GPI", "base"):
            with self.subTest(trayectoria=clave):
                continuo, transferido = (filas(resultado[clave]) for resultado in (normal, fallo))
                self.assertEqual({t: f for t, f in continuo.items() if t < relevo},
                                 {t: f for t, f in transferido.items() if t < relevo})
                self.assertEqual((continuo[relevo]["agente"], transferido[relevo]["agente"]), ("A", "B"))
                columnas = ["angulo_rad", "velocidad_rad_s", "medida_rad", "innovacion_rad",
                            "z1_rad", "z2_rad_s", "z3_rad_s2", "sigma_rad", "integral_rad_s",
                            "memoria_gpi_rad_s2"]
                for columna in columnas:
                    self.assertEqual(continuo[relevo][columna], transferido[relevo][columna], columna)
                self.assertNotEqual(transferido[relevo]["integral_rad_s"], 0)
                if clave == "GPI":
                    self.assertNotEqual(transferido[relevo]["memoria_gpi_rad_s2"], 0)
                self.assertNotEqual(continuo[relevo]["pedido_Nm"], transferido[relevo]["pedido_Nm"])

    def test_sin_confirmacion_no_genera_metricas_si_aun_no_hay_carga(self):
        def confirmar_a(estado):
            return intercambio_local(estado) if estado.turno == "A" else None

        resultado = simular_banco(ensayo(
            parametros={"instante": .15, "ruido": .1}, controlador="GPI", observador="Kalman",
            referencia={"controlador": "PID", "observador": "Luenberger"}), confirmar_a)
        for traza in (resultado["GPI"], resultado["base"]):
            self.assertEqual(traza["estado"], "sin_confirmacion")
            muestras = filas(traza)
            self.assertEqual(max(muestras), HORIZONTE["relevo"])
            self.assertIsNone(muestras[HORIZONTE["relevo"]]["agente"])
            for metrica in METRICAS:
                self.assertIsNone(traza["metricas"][metrica], metrica)
        json.dumps(resultado, allow_nan=False)

    def test_api_publica_metodos_y_valida_la_referencia(self):
        with HTTPServer(("127.0.0.1", 0), Lab) as servidor:
            hilo = Thread(target=servidor.serve_forever, daemon=True)
            hilo.start()
            cliente = HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
            try:
                cliente.request("GET", "/api/banco/config")
                respuesta = cliente.getresponse()
                self.assertEqual(respuesta.status, 200)
                configuracion = json.loads(respuesta.read())
                observadores = {"ESO", "Kalman", "Luenberger"}
                esperado = {"ADRC": {"ESO", "Kalman"}, "PID": observadores,
                            "GPI": observadores, "ESTADOS": observadores}
                for planta, datos in configuracion["plantas"].items():
                    with self.subTest(planta=planta):
                        adicionales = {"Kalman FEM", "Kalman FEM 2"} if planta == "pendulo" else set()
                        self.assertEqual({k: set(v) for k, v in datos["metodos"].items()},
                                         {k: v | adicionales for k, v in esperado.items()})
                        self.assertTrue(all(isinstance(v, list) for v in datos["metodos"].values()))

                for observador, codigo in (("Kalman", 200), ("Luenberger", 400)):
                    datos = ensayo(controlador="ESTADOS", observador="Luenberger",
                                   referencia={"controlador": "ADRC", "observador": observador})
                    cliente.request("POST", "/api/banco", json.dumps(datos),
                                    {"Content-Type": "application/json"})
                    respuesta = cliente.getresponse()
                    self.assertEqual(respuesta.status, codigo)
                    contenido = json.loads(respuesta.read())
                    if codigo == 200:
                        self.assertEqual(contenido["principal"], "ESTADOS")
                        self.assertEqual(contenido["base"]["observador"], "Kalman")
                    else:
                        self.assertTrue(contenido["error"])
            finally:
                cliente.close()
                servidor.shutdown()
                hilo.join(3)
