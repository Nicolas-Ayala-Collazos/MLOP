"""Prueba optativa en un dominio ROS 2 local sin otros agentes de banco."""
import os
import subprocess
import sys
from time import monotonic
import unittest
from contextlib import ExitStack, contextmanager
from importlib.util import find_spec

from lab_adrc.banco import PLANTAS, simular_banco
from lab_adrc.ros_banco import IntercambioROS
from lab_adrc.trayectorias import crear_trayectoria, ejemplos
from lab_adrc.trayectorias_ros import (TOPICO_SALIDA, decodificar_plan, mensaje_plan)


@contextmanager
def agente(nombre):
    proceso = subprocess.Popen([sys.executable, "-B", "-m", "lab_adrc.ros_banco", "agente", nombre])
    try:
        yield proceso
    finally:
        proceso.terminate()
        proceso.wait(timeout=5)


@unittest.skipUnless(os.environ.get("MLOP_PROBAR_ROS2") == "1" and find_spec("rclpy"),
                     "requiere ROS 2 Jazzy y MLOP_PROBAR_ROS2=1")
class BancoDDSTest(unittest.TestCase):
    def test_plan_si_rechaza_otro_eje_otra_mision_o_punto_alterado(self):
        plan = crear_trayectoria("bola", {"duracion":4., "paso_ms":1.}, ejemplos("bola")["onda"])
        self.assertEqual(decodificar_plan(mensaje_plan("a", plan), "a", plan), plan)
        self.assertIsNone(decodificar_plan(mensaje_plan("a", plan), "b", plan))
        otro = mensaje_plan("a", plan)
        otro.joint_names = ["pendulo_base"]
        self.assertIsNone(decodificar_plan(otro, "a", plan))
        alterado = mensaje_plan("a", plan)
        alterado.points[4].velocities[0] += .001
        self.assertIsNone(decodificar_plan(alterado, "a", plan))
        incompleto = mensaje_plan("a", plan)
        incompleto.points[-1].positions = []
        self.assertIsNone(decodificar_plan(incompleto, "a", plan))

    def test_plantas_con_mando_dds_y_relevo_entre_procesos(self):
        from sensor_msgs.msg import JointState

        with agente("A"), agente("B"), IntercambioROS(timeout=5, agentes_locales=False) as bus:
            recibidas = []
            monitor = bus._crear_nodo("monitor_prueba")
            monitor.create_subscription(JointState, TOPICO_SALIDA, recibidas.append, 200)
            for planta, ley, obs in (("brazo", "ADRC", "ESO"), ("bola", "GPI", "Kalman"),
                                     ("pendulo", "PID", "Kalman FEM 2"), ("cubo", "ESTADOS", "Luenberger")):
                with self.subTest(planta=planta, controlador=ley):
                    plan = ejemplos(planta)["onda"]
                    plan["amplitud"] /= 100
                    d = dict(planta=planta, controlador=ley, observador=obs, trayectoria=plan,
                             parametros=dict(duracion=.8, instante=.5, relevo=.353, ruido=.01,
                                             perturbacion=0., paso_ms=.5 if planta=="brazo" else 1.))
                    local = simular_banco(d)
                    recibidas.clear()
                    remoto = simular_banco(d, bus)
                    # La última salida llega después del último par. El monitor
                    # tiene su propia cola, independiente de la confirmación.
                    cantidad = sum(remoto[clave]["dds"]["salidas_publicadas"] for clave in (ley, "base"))
                    limite = monotonic()+2.
                    while len(recibidas) < cantidad and monotonic() < limite:
                        bus._ejecutor.spin_once(timeout_sec=.02)
                    for clave in (ley, "base"):
                        serie = remoto[clave]
                        self.assertEqual(serie["estado"], "completo")
                        self.assertEqual(serie["muestras"], local[clave]["muestras"])
                        self.assertEqual(serie["seguimiento"], local[clave]["seguimiento"])
                        self.assertEqual(serie["plan"], local[clave]["plan"])
                        self.assertTrue(serie["dds"]["plan_recibido"])
                        self.assertEqual(serie["dds"]["mandos_aceptados"],
                                         serie["seguimiento"]["intervalos"]+1)
                        self.assertEqual(serie["dds"]["salidas_publicadas"], len(serie["muestras"]))
                        self.assertEqual(serie["muestras"][-1][-1], "B")
                        marco = "mlop_sim_" + serie["eventos"][0]["mision"]
                        estados = [e for e in recibidas if e.header.frame_id == marco]
                        self.assertEqual(len(estados), len(serie["muestras"]))
                        for mensaje, muestra in zip(estados, serie["muestras"]):
                            t = mensaje.header.stamp
                            self.assertEqual(t.sec*10**9 + t.nanosec, round(muestra[0]*1e9))
                            self.assertAlmostEqual(mensaje.position[0], muestra[1]-(.2 if planta=="bola" else 0.))
                        self.assertEqual(len(estados[0].effort), 0 if planta == "bola" else 1)
                        self.assertEqual(len(estados[0].position), 1)
                        self.assertEqual(len(estados[0].velocity), 1)

    def test_agente_ia_por_dds_y_contraste_antes_de_autorizar(self):
        d = dict(planta="brazo", estrategia="comparar", referencia=dict(controlador="ADRC"),
                 trayectoria=dict(tipo="rampa", puntos=[[0, 30], [.4, 32]]),
                 parametros=dict(duracion=.6, instante=.3, relevo=.433))
        local = simular_banco(d)
        with IntercambioROS() as bus:
            r = simular_banco(d, bus)
        ia = r["agente_ia"]
        self.assertEqual(ia["transporte"], "ROS 2")
        self.assertEqual(len(ia["consulta"]), 32)
        self.assertEqual(ia["vecinos"], local["agente_ia"]["vecinos"])
        self.assertEqual(ia["eleccion"], local["principal"])
        self.assertEqual(ia["pruebas"], local["agente_ia"]["pruebas"])
        self.assertEqual(r[r["principal"]]["muestras"], local[local["principal"]]["muestras"])

    def test_sin_plan_o_sin_mando_el_tiempo_se_detiene(self):
        d = dict(planta="brazo", trayectoria=ejemplos("brazo")["puntos"])
        for falta in ("sin_trayectoria", "sin_mando"):
            with self.subTest(falta=falta), IntercambioROS(timeout=1.) as bus:
                canal = bus.trayectorias
                # Interrumpir la entrega al nodo para simular una pérdida total.
                transferir = canal._transferir
                def corte(publicador, mensaje, listo):
                    if (falta=="sin_trayectoria" and publicador is canal._planes or
                            falta=="sin_mando" and publicador is canal._mediciones and
                            canal._recibidos==21):
                        return False
                    return transferir(publicador, mensaje, listo)
                canal._transferir = corte
                r = simular_banco(d, bus)["ADRC"]
                self.assertEqual(r["estado"], falta)
                self.assertFalse(r["seguimiento"]["completo"])
                self.assertEqual(r["muestras"][-1][0], 0. if falta=="sin_trayectoria" else .021)
                self.assertEqual(r["muestras"][-1][r["columnas"].index("aplicado_Nm")], 0.)
                self.assertEqual(r["eventos"][-1]["grado"], 270)

    def test_agentes_en_procesos_independientes(self):
        with ExitStack() as pila:
            procesos = [pila.enter_context(agente(k)) for k in ("A", "B")]
            bus = pila.enter_context(IntercambioROS(timeout=5, agentes_locales=False))
            for tipo in PLANTAS:
                for escenario in ("normal", "fallo", "aislado"):
                    with self.subTest(tipo=tipo, escenario=escenario):
                        r = simular_banco(dict(planta=tipo, escenario=escenario,
                                              parametros={"duracion": 2.5, "relevo": 1.753}), bus)
                        for k in ("base", "ADRC"):
                            ensayo = r[k]
                            ordenes = [e["agente"] for e in ensayo["eventos"] if e["grado"] == 90]
                            self.assertEqual(ordenes, ["A", "B"] if escenario == "fallo" else ["A"])
                            aislado = escenario == "aislado"
                            self.assertEqual(ensayo["estado"], "aislado" if aislado else "completo")
                            self.assertEqual(ensayo["muestras"][-1][0], 1.753 if aislado else 2.5)
                            self.assertTrue(all(p.poll() is None for p in procesos))

    def test_relevo_dds_conserva_las_trazas_del_control_local(self):
        """El transporte autoriza el cambio de agente sin propagar otro reloj."""
        with agente("A"), agente("B"), IntercambioROS(timeout=5, agentes_locales=False) as bus:
            for planta, ley, obs, ref, obs_ref in (
                ("brazo", "GPI", "Kalman", "PID", "Luenberger"),
                ("bola", "ESTADOS", "Luenberger", "ADRC", "Kalman"),
                ("pendulo", "PID", "Kalman FEM", "GPI", "ESO"),
                ("pendulo", "ADRC", "Kalman FEM 2", "GPI", "Kalman FEM"),
                ("cubo", "ADRC", "Kalman", "ESTADOS", "ESO"),
            ):
                with self.subTest(planta=planta):
                    entrada = dict(planta=planta, controlador=ley, observador=obs,
                                   referencia=dict(controlador=ref, observador=obs_ref),
                                   escenario="fallo", parametros=dict(duracion=2., relevo=1.753,
                                                                      ruido=.02, semilla=3))
                    local = simular_banco(entrada)
                    remoto = simular_banco(entrada, bus)
                    self.assertEqual(remoto["transporte"], "ROS 2")
                    for k in (ley, "base"):
                        traza = remoto[k]
                        self.assertEqual(traza["estado"], "completo")
                        self.assertEqual(traza["muestras"][-1][-1], "B")
                        self.assertEqual(traza["muestras"], local[k]["muestras"])
                        self.assertEqual(traza["estimacion"], local[k]["estimacion"])
                        self.assertEqual(traza["metricas"], local[k]["metricas"])

    def test_no_hay_orden_de_b(self):
        # El proceso de A inicia después del intérprete de pruebas. Dejar el
        # mismo margen de descubrimiento DDS que en las pruebas con dos agentes.
        with agente("A"), IntercambioROS(timeout=5, agentes_locales=False) as bus:
            r = simular_banco(dict(planta="brazo", escenario="fallo"), bus)
            for k in ("base", "ADRC"):
                self.assertEqual([e["agente"] for e in r[k]["eventos"] if e["grado"] == 90], ["A"])
                self.assertEqual(r[k]["estado"], "sin_confirmacion")
                self.assertEqual(r[k]["muestras"][-1][0], 2.)
                self.assertIsNone(r[k]["muestras"][-1][-1])
