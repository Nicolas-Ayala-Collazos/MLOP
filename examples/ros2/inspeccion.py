"""Publish a simulated robot-inspection trace over ROS 2 Jazzy."""

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from simular_red import ESCENARIOS, POLITICAS, corrida

TOPIC = "/mlop/inspeccion/eventos"
ESQUEMA = "mlop-inspeccion/1"


def eventos(escenario, politica, identificador=None):
    identificador = identificador or uuid4().hex
    for secuencia, paso in enumerate(corrida(escenario, politica), 1):
        yield {
            "esquema": ESQUEMA,
            "corrida": identificador,
            "escenario": escenario,
            "politica": politica,
            "activo_ficticio": "SENAL_DEMO_001",
            "secuencia": secuencia,
            **paso,
        }


def describir(evento):
    grado, resultado = evento["grado"], evento["resultado"]
    mensajes = {0: "Captura ficticia lista", 90: "Captura validada", 180: "Informe listo para revisión"}
    if resultado == "entregado":
        return f"{grado}° {mensajes[grado]} | {' → '.join(evento['ruta'])} | {evento['ms']} ms simulados"
    if resultado == "sin_ruta":
        return f"270° PARADA LÓGICA: {grado}° no se entregó (registro local del simulador)"
    return f"{grado}° No se intentó: no había confirmación para avanzar"


def ejecutar_ros(opciones):
    try:
        import rclpy
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from std_msgs.msg import String
    except ImportError:
        print("ROS 2 no está disponible. Carga Jazzy o usa el modo seco.", file=sys.stderr)
        return 2

    qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.TRANSIENT_LOCAL)
    rclpy.init()
    nodo = rclpy.create_node("mlop_inspeccion_" + opciones.rol)
    try:
        if opciones.rol == "publicador":
            publicador = nodo.create_publisher(String, TOPIC, qos)

            def publicar():
                temporizador.cancel()
                for evento in eventos(opciones.escenario, opciones.politica):
                    publicador.publish(String(data=json.dumps(evento, ensure_ascii=False)))
                    nodo.get_logger().info(describir(evento))

            temporizador = nodo.create_timer(1.0, publicar)
        else:
            def observar(mensaje):
                try:
                    evento = json.loads(mensaje.data)
                    if evento["esquema"] != ESQUEMA:
                        return
                    descripcion = describir(evento)
                except (ValueError, KeyError, TypeError):
                    nodo.get_logger().warning("Evento inválido; no se interpreta como confirmación.")
                    return
                nodo.get_logger().info(descripcion)

            suscriptor = nodo.create_subscription(String, TOPIC, observar, qos)
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("rol", choices=["seco", "publicador", "monitor"])
    cli.add_argument("--escenario", choices=tuple(ESCENARIOS), default="normal")
    cli.add_argument("--politica", choices=POLITICAS, default="con_respaldo")
    args = cli.parse_args()
    if args.rol == "seco":
        for evento in eventos(args.escenario, args.politica):
            print(describir(evento))
        return 0
    return ejecutar_ros(args)


if __name__ == "__main__":
    sys.exit(main())
