"""Three real ROS 2 nodes coordinating only a synthetic waypoint robot."""
import argparse
import json
import time
from uuid import uuid4

from relevo_core import A, B, COORDS, META, Orden, Planificador, RobotSimulado, compacto


def ejecutar(escenario, formato, tiempo_max, prevision=True):
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from rclpy.executors import SingleThreadedExecutor
    from std_msgs.msg import String

    mision = uuid4().hex[:8]
    prefijo = "/mlop_sim/m" + mision
    rclpy.init()
    ejec = SingleThreadedExecutor()
    nodos = [rclpy.create_node(nombre + "_" + mision)
              for nombre in ("robot_simulado", "agente_a", "agente_b")]
    robot, n_a, n_b = nodos
    modelo = RobotSimulado(mision, escenario)
    agente_a, agente_b = Planificador(A), Planificador(B, prevision=prevision)
    estados = robot.create_publisher(String, prefijo + "/estado", 10)
    poses = robot.create_publisher(PoseStamped, prefijo + "/pose", 10)
    marca_inicio = marca_fallo = marca_relevo = None
    textos = []
    hechos = []

    def publicar():
        estado = modelo.estado()
        estados.publish(String(data=compacto(estado)))
        pose = PoseStamped()
        pose.header.stamp = robot.get_clock().now().to_msg()
        pose.header.frame_id = "map"
        pose.pose.position.x, pose.pose.position.y = COORDS[estado["posicion"]]
        pose.pose.orientation.w = 1.0
        poses.publish(pose)

    def recibir(mensaje):
        nonlocal marca_inicio, marca_fallo, marca_relevo
        try:
            orden = Orden.leer(mensaje.data)
        except (TypeError, ValueError):
            return
        antes = modelo.grado
        if not modelo.recibir(orden):
            return
        ahora = time.monotonic_ns()
        if marca_inicio is None:
            marca_inicio = ahora
        if modelo.grado == 270:
            marca_fallo = ahora
        if antes == 270 and modelo.agente == B and marca_relevo is None:
            marca_relevo = ahora
        hechos.append({"revision": modelo.revision, "grado": modelo.grado,
                       "agente": modelo.agente, "posicion": modelo.posicion})
        publicar()

    robot.create_subscription(String, prefijo + "/orden", recibir, 10)
    robot.create_timer(0.1, publicar)

    def configurar(nodo, agente):
        salida = nodo.create_publisher(String, prefijo + "/orden", 10)
        estado_actual = None

        def observar(mensaje):
            nonlocal estado_actual
            estado_actual = json.loads(mensaje.data)
            if agente.agente == B and estado_actual["turno"] == A:
                agente.observar(estado_actual)  # cache a contingency; do not command yet

        def decidir():
            if estado_actual is None:
                return
            orden = agente.observar(estado_actual)
            if orden:
                texto = orden.dialecto() if formato == "grados" else orden.explicito()
                textos.append(texto)
                salida.publish(String(data=texto))

        nodo.create_subscription(String, prefijo + "/estado", observar, 10)
        nodo.create_timer(0.05, decidir)

    configurar(n_a, agente_a)
    configurar(n_b, agente_b)
    for nodo in nodos:
        ejec.add_node(nodo)
    hasta = time.monotonic() + tiempo_max
    try:
        while rclpy.ok() and time.monotonic() < hasta:
            if modelo.posicion == META or modelo.agente is None:
                break
            ejec.spin_once(timeout_sec=0.1)
        ahora = time.monotonic_ns()
        resumen = {
            "escenario": escenario, "formato": formato, "prevision": prevision, "traza": modelo.traza,
            "llego": modelo.posicion == META, "detenido": modelo.agente is None,
            "previsiones_utilizadas": agente_b.usos_de_prevision, "eventos_confirmados": hechos,
            "ordenes_enviadas": len(textos),
            "bytes_utf8_ordenes": sum(len(t.encode()) for t in textos),
            "duracion_desde_primera_orden_ms": None if marca_inicio is None else (ahora-marca_inicio)/1e6,
            "recuperacion_ms": None if marca_relevo is None else (marca_relevo-marca_fallo)/1e6,
        }
        try:
            import tiktoken
            codificador = tiktoken.get_encoding("o200k_base")
            resumen["tokens_o200k_base_ordenes"] = sum(len(codificador.encode(t)) for t in textos)
        except (ImportError, OSError, ValueError):
            pass
        return resumen
    finally:
        ejec.shutdown()
        for nodo in nodos:
            nodo.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--escenario", choices=("normal", "fallo", "aislado"), default="fallo")
    p.add_argument("--formato", choices=("grados", "json"), default="grados")
    p.add_argument("--timeout", type=float, default=15)
    p.add_argument("--sin-prevision", action="store_true")
    args = p.parse_args()
    if not 0 < args.timeout <= 60:
        p.error("--timeout debe estar entre 0 y 60 s")
    r = ejecutar(args.escenario, args.formato, args.timeout, not args.sin_prevision)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if (r["detenido"] if args.escenario == "aislado" else r["llego"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
