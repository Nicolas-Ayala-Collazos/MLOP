"""Transporte opcional del banco simulado con ROS 2 Jazzy."""

import argparse
from contextlib import ExitStack, contextmanager
import csv
import json
from math import isfinite
from pathlib import Path
from time import monotonic
from urllib.parse import parse_qsl, urlsplit
from uuid import uuid4

from .relevo_banco import AGENTES, ESCENARIOS, PLANTAS, Estado, Orden, proponer
from .trayectorias import MAX_PUNTOS, ejemplos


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
            self._banco, self._crear_nodo = banco, crear_nodo
            self._trayectorias = None
            self._ia = None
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

    def consultar_ia(self, tipo, vector):
        if self._ia is None:
            from .trayectorias_ros import CanalEstrategia
            self._ia = CanalEstrategia(self._banco, self._crear_nodo, self._string, self._transferir)
        return self._ia.consultar(tipo, vector)

    @property
    def trayectorias(self):
        if self._trayectorias is None:
            from .trayectorias_ros import CanalTrayectorias
            try:
                self._trayectorias = CanalTrayectorias(
                    self._banco, self._crear_nodo, self._string, self._transferir)
            except ImportError as error:
                raise RuntimeError("El seguimiento ROS 2 requiere trajectory_msgs y sensor_msgs") from error
        return self._trayectorias

    def _transferir(self, publicador, mensaje, completado):
        limite = monotonic() + self._timeout
        proximo_envio = 0.
        while self._contexto.ok():
            ahora = monotonic()
            if ahora >= limite:
                break
            if ahora >= proximo_envio:
                publicador.publish(mensaje)
                proximo_envio = ahora + REPUBLICACION_S
            # Un tiempo de espera estable permite a rclpy agotar los callbacks
            # listos, incluidos los de telemetría, entre dos pares medida/mando.
            restante = max(0., min(limite, proximo_envio)-monotonic())
            self._ejecutor.spin_once(timeout_sec=min(.02, restante))
            if completado():
                return monotonic() <= limite
        return False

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
        try:
            if self._transferir(self._publicador, mensaje, lambda: self._orden is not None):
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


def leer_csv(ruta, planta):
    """Pares tiempo/posición en segundos y grados o mm. Admite CSV con punto y coma."""
    with Path(ruta).open(encoding="utf-8-sig", newline="") as entrada:
        texto = entrada.read(16385)
    if len(texto.encode("utf-8")) > 16384:
        raise ValueError("El archivo de trayectoria debe ocupar hasta 16 KiB")
    lineas = [linea.strip() for linea in texto.splitlines() if linea.strip()]
    separador = next((s for s in (";", "\t") if lineas and s in lineas[0]), ",")
    puntos = []
    for i, fila in enumerate(csv.reader(lineas, delimiter=separador)):
        if not i and fila[0].strip().lower() in ("t_s", "tiempo", "time"):
            incompatible = "consigna_deg" if planta == "bola" else "consigna_mm"
            if len(fila) != 2 or fila[1].strip().lower() == incompatible:
                raise ValueError("La cabecera del CSV no coincide con el eje de la planta")
            continue
        if len(fila) != 2 or len(puntos) >= MAX_PUNTOS:
            raise ValueError(f"Usa dos columnas y hasta {MAX_PUNTOS} puntos en el CSV")
        puntos.append([float(valor.replace(",", ".")) for valor in fila])
    return dict(tipo="puntos", puntos=puntos)


def leer_enlace(enlace):
    """Importa solo parámetros de una URL de ensayo. Nunca abre la dirección."""
    from .banco import campos, validar

    if len(enlace) > 8192:
        raise ValueError("Enlace demasiado largo")
    pares = parse_qsl(urlsplit(enlace).query, keep_blank_values=True,
                      strict_parsing=True, max_num_fields=80)
    q = dict(pares)
    if len(q) != len(pares) or q.get("planta") not in PLANTAS or "" in q.values():
        raise ValueError("Enlace sin planta válida o con parámetros vacíos o repetidos")
    planta = q.pop("planta")
    q.pop("senal", None)  # Solo cambia la gráfica en el navegador.
    p = {k: float(q.pop(k)) for k in campos(planta) if k in q}
    datos = dict(planta=planta, escenario=q.pop("escenario", "fallo"), parametros=p)
    for k in ("controlador", "observador", "estrategia"):
        if k in q:
            datos[k] = q.pop(k)
    if "referencia" in q:
        ley, obs = q.pop("referencia").split("/")
        datos["referencia"] = dict(controlador=ley, observador=obs)
    modo = q.pop("trayectoria", "fija")
    if modo in ("puntos", "rampa"):
        tr = ejemplos(planta)[modo]
        if "puntos" in q:
            tr["puntos"] = [[float(x) for x in par.split(":")] for par in q.pop("puntos").split(",")]
        else:
            h = p.get("paso_ms", 1.)/1000
            if h not in (.0005, .001):
                raise ValueError("Paso de cálculo no válido")
            for par in tr["puntos"]:
                par[0] = round(round(par[0]*p.get("duracion", 4.)/(4*h))*h, 7)
        datos["trayectoria"] = tr
    elif modo == "onda":
        tr = ejemplos(planta)[modo]
        for k in ("centro", "amplitud", "ciclos"):
            if k in q:
                tr[k] = int(q.pop(k)) if k == "ciclos" else float(q.pop(k))
        datos["trayectoria"] = tr
    elif modo != "fija":
        raise ValueError("Trayectoria desconocida en el enlace")
    if q:
        raise ValueError("Parámetro desconocido o incompatible en el enlace")
    validar(datos)
    return datos


def resumen(resultado):
    """Muestra los resultados del intercambio sin volcar todas las series temporales."""
    activo = resultado["principal"]
    datos = {k:resultado[k] for k in ("planta", "escenario", "transporte", "principal", "observador",
                                      "unidad", "trayectoria", "agente_ia") if k in resultado}
    for nombre in ("base", activo):
        serie = resultado[nombre]
        datos[nombre] = {k:serie[k] for k in ("nombre", "estado", "seguimiento", "plan", "dds")
                         if k in serie}
        if "seguimiento" not in serie:
            datos[nombre]["metricas"] = serie["metricas"]
        datos[nombre]["turnos"] = [e["agente"] for e in serie["eventos"] if e["fase"]=="confirmado"]
    return datos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    prueba = comandos.add_parser("ensayo", help="Ejecutar el banco con intercambio ROS 2")
    prueba.add_argument("--planta", choices=PLANTAS, help="Planta simulada (por defecto brazo)")
    prueba.add_argument("--escenario", choices=ESCENARIOS, help="Por defecto normal en el modo manual")
    prueba.add_argument("--parametros", help="Configuración de física en JSON")
    estrategia = prueba.add_mutually_exclusive_group()
    estrategia.add_argument("--controlador", help="ADRC (predeterminado), GPI, PID o ESTADOS")
    estrategia.add_argument("--estrategia", choices=["ia", "comparar"],
                            help="Predecir con k-NN o contrastar las cuatro leyes antes de ejecutar")
    prueba.add_argument("--observador", help="ESO, Kalman, Luenberger, Kalman FEM o Kalman FEM 2")
    prueba.add_argument("--referencia", help="Perfil alternativo en JSON para la segunda trayectoria")
    plan = prueba.add_mutually_exclusive_group()
    plan.add_argument("--trayectoria", help="Ejemplo puntos, rampa u onda, o una trayectoria JSON")
    plan.add_argument("--csv", type=Path, help="Archivo local de tiempos y posiciones (s y ° o mm)")
    plan.add_argument("--enlace", help="Dirección del banco después de simular o su parte desde ?planta=")
    prueba.add_argument("--resumen", action="store_true", help="Omitir las series de muestras en el JSON")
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

        if args.enlace is not None:
            if any(v is not None for v in (args.planta, args.escenario, args.parametros,
                                           args.controlador, args.observador, args.estrategia, args.referencia)):
                raise ValueError("El enlace ya define la configuración del ensayo")
            datos = leer_enlace(args.enlace)
        else:
            datos = {"planta": args.planta or "brazo", "escenario": args.escenario or "normal",
                     "parametros": json.loads(args.parametros if args.parametros is not None else "{}")}
        if args.estrategia:
            datos["estrategia"] = args.estrategia
        if args.controlador:
            datos["controlador"] = args.controlador
        if args.observador is not None:
            datos["observador"] = args.observador
        if args.referencia is not None:
            datos["referencia"] = json.loads(args.referencia)
        if args.trayectoria is not None:
            opciones = ejemplos(datos["planta"])
            datos["trayectoria"] = (opciones[args.trayectoria] if args.trayectoria in opciones
                                    else json.loads(args.trayectoria))
        if args.csv is not None:
            datos["trayectoria"] = leer_csv(args.csv, datos["planta"])
        validar(datos)
        with IntercambioROS(args.timeout, agentes_locales=not args.agentes_externos) as intercambio:
            resultado = simular_banco(datos, intercambio=intercambio)
        print(json.dumps(resumen(resultado) if args.resumen else resultado, ensure_ascii=False,
                         allow_nan=False, indent=2 if args.resumen else None))
        esperado = "aislado" if datos["escenario"] == "aislado" else "completo"
        return 0 if all(resultado[modo]["estado"] == esperado
                        for modo in ("base", resultado["principal"])) else 1
    except (OSError, csv.Error, RuntimeError, ValueError, OverflowError) as error:
        parser.error(str(error))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
