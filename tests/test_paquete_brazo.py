from collections import Counter
from pathlib import Path
import struct
import sys
import unittest
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[1]
PAQUETE = REPO / "ros2_ws/src/mlop_brazo"
sys.path.insert(0, str(PAQUETE))

from mlop_brazo.articulacion import ANGULOS
from mlop_brazo.mision_brazo import MisionBrazo
from mlop_brazo.relevo_core import A, B, GRAFO, Orden


def orden(sim):
    e = sim.estado()
    turno = e["turno"]
    destino = GRAFO.get(turno, {}).get(e["posicion"])
    return None if destino is None else Orden(e["mision"], e["revision"], turno, destino)


class PaqueteBrazoTest(unittest.TestCase):
    def test_order_does_not_count_before_angle_is_confirmed(self):
        sim = MisionBrazo("abcd1234", "fallo")
        inicial = orden(sim)
        self.assertTrue(sim.aceptar(inicial))
        self.assertFalse(sim.aceptar(inicial))
        self.assertEqual(sim.estado()["posicion"], 0)
        for _ in range(150):
            sim.avanzar()
            if sim.estado()["posicion"] == 1:
                break
        self.assertEqual(sim.estado()["posicion"], 1)
        self.assertFalse(sim.aceptar(inicial))

    def test_normal_relay_and_isolation(self):
        for escenario, traza, total in (
            ("normal", ["inicio","cruce","directo","meta"], 0),
            ("fallo", ["inicio","cruce","desvio","meta"], 2),
            ("aislado", ["inicio","cruce"], 0),
        ):
            with self.subTest(escenario=escenario):
                sim = MisionBrazo("abcd1234", escenario)
                for _ in range(650):
                    comando = orden(sim)
                    if comando is not None:
                        sim.aceptar(comando)
                    sim.avanzar()
                a = sim.resumen()
                self.assertEqual(a["traza"], traza)
                self.assertEqual(a["ordenes_b_confirmadas"], total)
                self.assertEqual(a["detenido"], escenario=="aislado")
                self.assertAlmostEqual(a["posicion_rad"], a["objetivo_rad"], delta=.03)

    def test_does_not_accept_backup_without_turn(self):
        sim = MisionBrazo("abcd1234", "fallo")
        self.assertFalse(sim.aceptar(Orden("abcd1234",0,B,3)))
        self.assertFalse(sim.aceptar(Orden("1234abcd",0,A,1)))

    def test_backup_timeout_holds_last_confirmed_waypoint(self):
        sim = MisionBrazo("abcd1234", "fallo")
        for _ in range(400):
            comando = orden(sim)
            if comando is not None and comando.agente == A:
                sim.aceptar(comando)
            sim.avanzar()
        d = sim.resumen()
        self.assertTrue(d["detenido"])
        self.assertEqual(d["traza"], ["inicio", "cruce"])
        self.assertEqual(d["ordenes_b_confirmadas"], 0)

    def test_urdf_limits_and_watertight_stls(self):
        modelo = ET.parse(PAQUETE/"urdf/brazo.urdf")
        limite = modelo.find(".//joint/limit")
        self.assertGreater(min(ANGULOS), float(limite.get("lower")))
        self.assertLess(max(ANGULOS), float(limite.get("upper")))
        for malla in modelo.findall(".//mesh"):
            path = PAQUETE / malla.get("filename").removeprefix("package://mlop_brazo/")
            datos = path.read_bytes()
            caras, = struct.unpack_from("<I", datos, 80)
            self.assertGreater(caras, 100)
            self.assertEqual(len(datos), 84+50*caras)
            bordes = Counter()
            for i in range(caras):
                puntos = tuple(struct.unpack_from("<fff", datos, 84+50*i+12+12*k) for k in range(3))
                for a,b in zip(puntos, puntos[1:]+puntos[:1]):
                    bordes[tuple(sorted((a,b)))] += 1
            self.assertEqual(set(bordes.values()), {2})
