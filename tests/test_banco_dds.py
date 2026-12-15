"""Prueba optativa en un dominio ROS 2 local sin otros agentes de banco."""
import os
import subprocess
import sys
import unittest
from contextlib import ExitStack, contextmanager
from importlib.util import find_spec

from lab_adrc.banco import PLANTAS, simular_banco
from lab_adrc.ros_banco import IntercambioROS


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
