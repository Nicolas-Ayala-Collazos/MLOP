"""ROS 2 Jazzy node for the CAD arm. Outputs simulated joint states only."""
import json
import re
from pathlib import Path

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String

from .mision_brazo import MisionBrazo
from .relevo_core import A, GRAFO, Orden


class Brazo(Node):
    def __init__(self):
        super().__init__("mlop_brazo_simulado")
        self.declare_parameter("mision", "abcd1234")
        self.declare_parameter("escenario", "fallo")
        self.declare_parameter("resumen", "")
        mision = self.get_parameter("mision").value
        escenario = self.get_parameter("escenario").value
        if not re.fullmatch(r"[0-9a-f]{8}", mision) or escenario not in ("normal","fallo","aislado"):
            raise ValueError("Misión: ocho hexadecimales. Escenarios: normal, fallo, aislado.")
        self.sim = MisionBrazo(mision, escenario)
        prefijo = "/mlop_sim/m"+mision
        self.estado_pub = self.create_publisher(String, prefijo+"/estado", 10)
        self.create_subscription(String, prefijo+"/orden", self.recibir, 10)
        self.juntas = self.create_publisher(JointState, "joint_states", 10)
        self.create_timer(.02, self.periodico)
        self.ciclos = 0
        self.historial = []

    def recibir(self, mensaje):
        try:
            orden = Orden.leer(mensaje.data)
        except (ValueError, TypeError):
            return
        # A is generated locally; only B participates via the DDS simulation topic.
        if orden.agente != A:
            self.sim.aceptar(orden)

    def periodico(self):
        self.ciclos += 1
        self.sim.avanzar()
        e = self.sim.estado()
        if e["turno"] == A:
            destino = GRAFO[A].get(e["posicion"])
            if destino is not None:
                self.sim.aceptar(Orden(e["mision"], e["revision"], A, destino))
        if self.ciclos % 5 == 0:
            self.estado_pub.publish(String(data=json.dumps(self.sim.estado())))
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = ["hombro"]
        msg.position = [self.sim.junta.q]
        msg.velocity = [self.sim.junta.v]
        self.juntas.publish(msg)
        resumen = self.get_parameter("resumen").value
        if resumen and self.ciclos % 5 == 0:
            path = Path(resumen)
            tmp = path.with_suffix(path.suffix+".tmp")
            foto = self.sim.resumen()
            foto.update(turno=self.sim.estado()["turno"], tiempo_s=round(self.ciclos*.02, 2))
            # Preserve the first 15 s for a late visitor to replay the motion.
            if len(self.historial) < 150:
                self.historial.append(foto.copy())
            tmp.write_text(json.dumps({**foto, "historial": self.historial}), encoding="utf-8")
            tmp.replace(path)


def main():
    rclpy.init()
    node = None
    try:
        node = Brazo()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
