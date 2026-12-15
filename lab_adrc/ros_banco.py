"""Transporte opcional del banco simulado con ROS 2 Jazzy."""

import argparse
from contextlib import ExitStack, contextmanager
import json
from math import isfinite
from time import monotonic
from uuid import uuid4

from .relevo_banco import AGENTES, ESCENARIOS, PLANTAS, Estado, Orden, proponer


TOPICO_ESTADO = "/mlop_sim/banco/estado"
TOPICO_ORDEN = "/mlop_sim/banco/orden"
REPUBLICACION_S = 0.1
MENSAJE_INVALIDO = (TypeError, ValueError, OverflowError, RecursionError)


@contextmanager
def _sesion_ros():
    try:
        import rclpy
        from rclpy.context import Context
        from rclpy.executors import SingleThreadedExecutor
        from std_msgs.msg import String
    except ImportError as error:
        raise RuntimeError("Activa un entorno ROS 2 Jazzy con rclpy y std_msgs") from error

    with ExitStack() as recursos:
        contexto = Context()
        rclpy.init(args=[], context=contexto)
        recursos.callback(contexto.try_shutdown)
        ejecutor = SingleThreadedExecutor(context=contexto)

        def crear_nodo(nombre):
            nodo = rclpy.create_node(nombre + "_" + uuid4().hex[:8], context=contexto)
            recursos.callback(nodo.destroy_node)
            ejecutor.add_node(nodo)
            return nodo

        try:
            yield contexto, ejecutor, String, crear_nodo
        finally:
            ejecutor.shutdown()


def _conectar_agente(nodo, string, agente):
    publicador = nodo.create_publisher(string, TOPICO_ORDEN, 10)

    def observar(mensaje):
        try:
            estado = Estado.leer(mensaje.data)
        except MENSAJE_INVALIDO:
            return
        orden = proponer(estado, agente)
        if orden is not None:
            publicador.publish(string(data=orden.codificar()))

    nodo.create_subscription(string, TOPICO_ESTADO, observar, 10)


class IntercambioROS:
    """Callable para Relevo que espera una orden DDS para la oferta vigente."""

    def __init__(self, timeout=3.0, agentes_locales=True):
        if not isfinite(timeout) or timeout <= 0:
            raise ValueError("El tiempo de espera ROS debe ser positivo y finito")
        self._timeout = timeout
        self._agentes_locales = agentes_locales
        self._oferta = None
        self._orden = None

    def __enter__(self):
        with ExitStack() as recursos:
            sesion = recursos.enter_context(_sesion_ros())
            self._contexto, self._ejecutor, self._string, crear_nodo = sesion
            banco = crear_nodo("banco_simulado")
            self._publicador = banco.create_publisher(self._string, TOPICO_ESTADO, 10)
            banco.create_subscription(self._string, TOPICO_ORDEN, self._recibir, 10)
            if self._agentes_locales:
                for agente in AGENTES:
                    nodo = crear_nodo("agente_" + agente.lower())
                    _conectar_agente(nodo, self._string, agente)
            self._recursos = recursos.pop_all()
        return self

    def __exit__(self, tipo, valor, traza):
        return self._recursos.__exit__(tipo, valor, traza)

    def _recibir(self, mensaje):
        if self._oferta is None:
            return
        try:
            orden = Orden.leer(mensaje.data)
        except MENSAJE_INVALIDO:
            return
        if orden.coincide(self._oferta):
            self._orden = orden

    def __call__(self, estado):
        if not self._contexto.ok():
            return None
        mensaje = self._string(data=estado.codificar())
        if estado.fase != "oferta":
            self._publicador.publish(mensaje)
            return None

        self._oferta = estado
        self._orden = None
        limite = monotonic() + self._timeout
        proximo_envio = monotonic()
        try:
            while self._contexto.ok():
                ahora = monotonic()
                if ahora >= limite:
                    return None
                if ahora >= proximo_envio:
                    self._publicador.publish(mensaje)
                    proximo_envio = ahora + REPUBLICACION_S
                self._ejecutor.spin_once(timeout_sec=max(0, min(limite, proximo_envio) - monotonic()))
                if self._orden is not None and monotonic() <= limite:
                    return self._orden
            return None
        finally:
            self._oferta = None
            self._orden = None


def _agente_externo(agente):
    with _sesion_ros() as (contexto, ejecutor, string, crear_nodo):
        nodo = crear_nodo("agente_" + agente.lower())
        _conectar_agente(nodo, string, agente)
        while contexto.ok():
            ejecutor.spin_once(timeout_sec=0.1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    prueba = comandos.add_parser("ensayo", help="Ejecutar el banco con intercambio ROS 2")
    prueba.add_argument("--planta", choices=PLANTAS, default="brazo")
    prueba.add_argument("--escenario", choices=ESCENARIOS, default="normal")
    prueba.add_argument("--parametros", default="{}", help="Configuración de física en JSON")
    prueba.add_argument("--controlador", default="ADRC", help="ADRC, GPI, PID o ESTADOS")
    prueba.add_argument("--observador", help="ESO, Kalman, Luenberger, Kalman FEM o Kalman FEM 2")
    prueba.add_argument("--referencia", help="Perfil alternativo en JSON para la segunda trayectoria")
    prueba.add_argument("--timeout", type=float, default=3.0, help="Espera por oferta en segundos")
    prueba.add_argument("--agentes-externos", action="store_true")
    agente = comandos.add_parser("agente", help="Ejecutar un agente ROS 2 en otro proceso")
    agente.add_argument("agente", choices=AGENTES)
    args = parser.parse_args()

    try:
        if args.comando == "agente":
            _agente_externo(args.agente)
            return 0

        from .banco import simular_banco, validar

        datos = {"planta": args.planta, "escenario": args.escenario, "controlador": args.controlador,
                 "parametros": json.loads(args.parametros)}
        if args.observador is not None:
            datos["observador"] = args.observador
        if args.referencia is not None:
            datos["referencia"] = json.loads(args.referencia)
        validar(datos)
        with IntercambioROS(args.timeout, agentes_locales=not args.agentes_externos) as intercambio:
            resultado = simular_banco(datos, intercambio=intercambio)
        print(json.dumps(resultado, ensure_ascii=False, allow_nan=False))
        esperado = "aislado" if args.escenario == "aislado" else "completo"
        return 0 if all(resultado[modo]["estado"] == esperado
                        for modo in ("base", resultado["principal"])) else 1
    except (RuntimeError, ValueError) as error:
        parser.error(str(error))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
