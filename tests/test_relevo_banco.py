"""Pruebas del protocolo de autoridad del banco simulado."""

from dataclasses import replace
from importlib.util import find_spec
import json
import os
from time import monotonic
import unittest

from lab_adrc.relevo_banco import Estado, Orden, PLANTAS, Relevo, intercambio_local, proponer
from lab_adrc.ros_banco import IntercambioROS


class ProtocoloBancoTest(unittest.TestCase):
    def test_normal_confirma_a_y_fin_del_horizonte_en_todas_las_plantas(self):
        for planta in PLANTAS:
            with self.subTest(planta=planta):
                relevo = Relevo(planta, "normal", 0.25)
                self.assertEqual(relevo.autorizar(0, [0.25, 0]), "A")
                relevo.finalizar(6, [0.8, 0.5], "completo")
                self.assertEqual([e["grado"] for e in relevo.eventos], [0, 90, 0, 180])
                self.assertEqual([e["agente"] for e in relevo.eventos], ["banco", "A", "A", "A"])
                self.assertEqual(relevo.eventos[-1]["estado"], [0.8, 0.5])
                self.assertTrue(all(e["meta"] == 0.25 and e["planta"] == planta for e in relevo.eventos))
                self.assertIsNone(relevo.autorizar(7, [0.8, 0.5]))

    def test_fallo_revoca_a_y_b_responde_al_estado_actual(self):
        mensajes = []

        def intercambio(estado):
            mensajes.append(Estado.leer(estado.codificar()))
            orden = intercambio_local(estado)
            return Orden.leer(orden.codificar()) if orden else None

        relevo = Relevo("pendulo", "fallo", 0, intercambio)
        self.assertEqual(relevo.autorizar(0, [0, 0, 0, 0]), "A")
        self.assertEqual(relevo.autorizar(1.75, [0.4, -0.3, 0.1, 0.2], fallo=True), "B")
        relevo.finalizar(4, [0.1, 0, 0, 0], "completo")

        inicial, _, fallo, oferta, confirmacion, final = mensajes
        self.assertIsNone(proponer(inicial, "B"))
        self.assertEqual((fallo.grado, fallo.turno), (270, None))
        self.assertEqual((oferta.grado, oferta.turno, oferta.t_s), (0, "B", 1.75))
        self.assertEqual(oferta.estado, (0.4, -0.3, 0.1, 0.2))
        self.assertEqual((oferta.mision, oferta.planta, oferta.meta), (inicial.mision, "pendulo", 0))
        self.assertIsNone(proponer(oferta, "A"))
        self.assertEqual((confirmacion.fase, confirmacion.turno), ("confirmado", "B"))
        self.assertEqual((final.grado, final.turno), (180, None))
        self.assertEqual([m.revision for m in mensajes], list(range(len(mensajes))))
        self.assertEqual([e["agente"] for e in relevo.eventos if e["grado"] == 90], ["A", "B"])

    def test_aislado_publica_parada_y_no_ofrece_turno_a_b(self):
        mensajes = []

        def intercambio(estado):
            mensajes.append(estado)
            return intercambio_local(estado)

        relevo = Relevo("bola", "aislado", 0.1, intercambio)
        self.assertEqual(relevo.autorizar(0, [0.1]), "A")
        self.assertIsNone(relevo.autorizar(2, [0.3], fallo=True))
        relevo.finalizar(2, [0.3], "aislado")
        self.assertEqual(relevo.motivo, "aislado")
        self.assertEqual([(m.fase, m.grado, m.turno) for m in mensajes],
                         [("oferta", 0, "A"), ("confirmado", 0, "A"), ("final", 270, None)])

    def test_detiene_si_falta_orden_o_no_coincide_con_la_oferta(self):
        casos = (
            ("sin respuesta", lambda orden: None),
            ("obsoleta", lambda orden: replace(orden, revision=orden.revision - 1)),
            ("futura", lambda orden: replace(orden, revision=orden.revision + 1)),
            ("agente", lambda orden: replace(orden, agente="A")),
            ("misión", lambda orden: replace(orden, mision="f" * 32)),
            ("planta", lambda orden: replace(orden, planta="brazo")),
            ("meta", lambda orden: replace(orden, meta=0.5)),
        )
        for caso, cambiar in casos:
            with self.subTest(caso=caso):
                def intercambio(estado):
                    orden = intercambio_local(estado)
                    return cambiar(orden) if estado.turno == "B" and orden else orden

                relevo = Relevo("cubo", "fallo", 0, intercambio)
                self.assertEqual(relevo.autorizar(0, [0]), "A")
                self.assertIsNone(relevo.autorizar(2, [0.2], fallo=True))
                relevo.finalizar(2, [0.2], "completo")
                self.assertEqual(relevo.motivo, "sin_confirmacion")
                self.assertEqual([e["agente"] for e in relevo.eventos if e["grado"] == 90], ["A"])
                self.assertEqual(relevo.eventos[-1]["grado"], 270)
                self.assertIsNone(relevo.eventos[-1]["turno"])

    def test_sin_confirmacion_inicial_no_reclama_fin_del_ensayo(self):
        relevo = Relevo("brazo", "normal", 0, lambda estado: None)
        self.assertIsNone(relevo.autorizar(0, [0]))
        relevo.finalizar(0, [0], "completo")
        self.assertEqual([e["grado"] for e in relevo.eventos], [0, 270])

    def test_validacion_del_formato_ros(self):
        orden = Orden("a" * 32, 0, "brazo", 0, "A")
        datos = json.loads(orden.codificar())
        for cambio in ({"agente": 0}, {"revision": False}, {"grado": 0}, {"meta": float("nan")},
                       {"meta": 10**400}):
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                Orden.leer(json.dumps(datos | cambio))
        del datos["grado"]
        with self.assertRaises(ValueError):
            Orden.leer(json.dumps(datos))
        with self.assertRaises(ValueError):
            Orden.leer(orden.codificar().replace('"revision":0', '"revision":1,"revision":0'))


@unittest.skipUnless(os.environ.get("MLOP_PROBAR_ROS2") == "1" and find_spec("rclpy")
                     and find_spec("std_msgs"), "requiere ROS 2 Jazzy y MLOP_PROBAR_ROS2=1")
class TransporteROS2Test(unittest.TestCase):
    def test_ordena_a_y_b_por_dds(self):
        with IntercambioROS() as intercambio:
            relevo = Relevo("cubo", "fallo", 0, intercambio)
            self.assertEqual(relevo.autorizar(0, [0, 0, 0]), "A")
            self.assertEqual(relevo.autorizar(2, [0.2, 0.3, 0.4], fallo=True), "B")
            relevo.finalizar(4, [0.1, 0.1, 0.1], "completo")
        self.assertEqual([e["agente"] for e in relevo.eventos if e["grado"] == 90], ["A", "B"])
        self.assertEqual(relevo.eventos[-1]["grado"], 180)

    def test_sin_suscriptores_expira_y_detiene(self):
        with IntercambioROS(timeout=0.2, agentes_locales=False) as intercambio:
            relevo = Relevo("cubo", "normal", 0, intercambio)
            inicio = monotonic()
            self.assertIsNone(relevo.autorizar(0, [0, 0, 0]))
            self.assertGreaterEqual(monotonic() - inicio, 0.2)
        self.assertEqual(relevo.motivo, "sin_confirmacion")
