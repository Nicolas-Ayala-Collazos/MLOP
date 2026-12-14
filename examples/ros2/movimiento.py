"""Toy waypoint robot: A hands the mission to B after losing contact.

No actuator output. Optional ROS 2 mode only visualizes poses on a demo topic.
"""

import argparse
from collections import deque
import json

INICIO, CRUCE, DIRECTO, DESVIO, META = "inicio", "cruce", "directo", "desvio", "meta"
COORDENADAS = {INICIO: (0., 0.), CRUCE: (1., 0.), DIRECTO: (2., 0.),
               DESVIO: (2., 1.), META: (3., 0.)}
ENLACES = ((INICIO, CRUCE), (CRUCE, DIRECTO), (DIRECTO, META),
          (CRUCE, DESVIO), (DIRECTO, DESVIO), (DESVIO, META))
ESCENARIOS = ("normal", "perdida_enlace", "ack_perdido", "sin_pose", "sin_ruta")
ESQUEMA = "movimiento/1"


def ruta(inicio, meta, bloqueados):
    cola = deque([(inicio,)])
    visitados = {inicio}
    while cola:
        camino = cola.popleft()
        if camino[-1] == meta:
            return camino
        vecinos = (b for a, b in ENLACES if a == camino[-1] and (a, b) not in bloqueados)
        for vecino in vecinos:
            if vecino not in visitados:
                cola.append(camino + (vecino,))
                visitados.add(vecino)
    return None


class CanalInterrumpido(RuntimeError):
    """Stop the simulated mission rather than advance on an unreceived message."""


def simular(escenario, transmitir=None):
    if escenario not in ESCENARIOS:
        raise ValueError("Escenario desconocido")
    actual = ultima = INICIO
    historial = []
    activa = "A"

    def emitir(grado, accion, emisor, receptor, **detalle):
        evento = {"version": ESQUEMA, "secuencia": len(historial) + 1, "grado": grado,
                  "accion": accion, "emisor": emisor, "receptor": receptor,
                  "ultima_confirmada": ultima, **detalle}
        if transmitir is not None and transmitir(evento) != evento:
            raise CanalInterrumpido("El receptor no confirmó el mensaje original")
        historial.append(evento)

    def mover(autor, destino, confirmado=True):
        nonlocal actual, ultima
        if autor != activa:
            raise ValueError("Orden de un agente que no tiene el turno")
        origen = actual
        if (origen, destino) not in ENLACES:
            raise ValueError("Paso fuera del grafo")
        emitir(None, "orden_de_paso", autor, "robot", desde=origen, hacia=destino)
        actual = destino  # simulator ground truth, not necessarily known by a planner
        emitir(0 if confirmado else None, "paso_simulado", "robot",
               activa if confirmado else "observador", desde=origen,
               pose_simulada=actual, confirmado=confirmado,
               ultima_confirmada=actual if confirmado else ultima)
        if confirmado:
            ultima = actual

    def resultado(estado):
        return {"escenario": escenario, "estado": estado, "destino": META,
                "pose_simulada_final": actual, "ultima_confirmada": ultima, "eventos": historial}

    def ejecutar():
        nonlocal ultima, activa
        emitir(0, "pose_confirmada", "robot", "A", pose=INICIO)
        emitir(90, "ruta_propuesta", "A", "robot", ruta=[INICIO, CRUCE, DIRECTO, META])
        mover("A", CRUCE)
        if escenario == "normal":
            mover("A", DIRECTO)
            mover("A", META)
        else:
            if escenario == "ack_perdido":
                # The robot made this step, but A did not receive confirmation.
                mover("A", DIRECTO, confirmado=False)
            emitir(270, "enlace_primario_perdido", "supervisor", "B")
            activa = "B"
            emitir(None, "turno_transferido", "supervisor", "B")
            emitir(None, "solicitar_pose", "B", "robot")
            if escenario == "sin_pose":
                emitir(270, "detenido_sin_pose", "B", "supervisor")
                return resultado("detenido_sin_pose")
            # Model an independent observation from the simulator, not a guessed pose.
            emitir(0, "pose_reconciliada", "robot", "B", pose=actual, ultima_confirmada=actual)
            ultima = actual
            # Fault model: a link failure and a route constraint can be distinct events.
            bloqueados = {(CRUCE, DIRECTO), (DIRECTO, META)}
            if escenario == "sin_ruta":
                bloqueados.add((CRUCE, DESVIO))
            alterna = ruta(ultima, META, bloqueados)
            if alterna is None:
                emitir(270, "detenido_sin_ruta", "B", "supervisor")
                return resultado("detenido_sin_ruta")
            emitir(90, "ruta_propuesta", "B", "robot", ruta=list(alterna))
            for destino in alterna[1:]:
                mover("B", destino)
        assert ultima == actual == META
        emitir(180, "destino_confirmado", "robot", "supervisor", pose=META)
        return resultado("completado")

    try:
        return ejecutar()
    except CanalInterrumpido:
        return resultado("detenido_canal")



def visualizar_ros(resultado):
    try:
        import rclpy
        from geometry_msgs.msg import PoseStamped
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from std_msgs.msg import String
    except ImportError:
        print("Carga ROS 2 Jazzy con geometry_msgs, o corre sin --ros.")
        return 2
    qos = QoSProfile(depth=32, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                     reliability=ReliabilityPolicy.RELIABLE)
    rclpy.init()
    nodo = rclpy.create_node("mlop_movimiento_simulado")
    poses = nodo.create_publisher(PoseStamped, "/mlop/movimiento/demo_pose", qos)
    bitacora = nodo.create_publisher(String, "/mlop/movimiento/eventos", qos)
    eventos = iter(resultado["eventos"])

    def publicar():
        dato = next(eventos, None)
        if dato is None:
            temporizador.cancel()
            return
        bitacora.publish(String(data=json.dumps(dato, ensure_ascii=False)))
        posicion = dato.get("pose_simulada") or dato.get("pose")
        if posicion is not None:
            pose = PoseStamped()
            pose.header.stamp = nodo.get_clock().now().to_msg()
            pose.header.frame_id = "map"
            pose.pose.position.x, pose.pose.position.y = COORDENADAS[posicion]
            pose.pose.orientation.w = 1.0
            poses.publish(pose)

    temporizador = nodo.create_timer(0.4, publicar)
    try:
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
    cli.add_argument("--escenario", choices=ESCENARIOS, default="perdida_enlace")
    cli.add_argument("--ros", action="store_true", help="Visualiza una traza ya simulada.")
    args = cli.parse_args()
    resultado = simular(args.escenario)
    if args.ros:
        return visualizar_ros(resultado)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
