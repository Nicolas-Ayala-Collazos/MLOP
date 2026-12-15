"""Seguimiento en ROS 2 Jazzy. Solo tópicos de la planta simulada.

El integrador, el observador y la memoria del control comparten proceso.
En cada paso se exige un viaje de ida y vuelta por DDS antes de integrar.
"""

import json
from math import isfinite

from .trayectorias import EJES, Referencia, Trayectoria

TOPICO_PLAN = "/mlop_sim/banco/trayectoria"
TOPICO_MEDICION = "/mlop_sim/banco/medicion"
TOPICO_MANDO = "/mlop_sim/banco/mando"
TOPICO_SALIDA = "/mlop_sim/banco/salida"
TOPICO_CONSULTA = "/mlop_sim/banco/consulta_ia"
TOPICO_PROPUESTA = "/mlop_sim/banco/propuesta_ia"


def _tiempo(campo, t):
    campo.sec, campo.nanosec = divmod(round(t*1_000_000_000), 1_000_000_000)


def mensaje_plan(mision, plan):
    from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

    mensaje = JointTrajectory()
    mensaje.header.frame_id = "mlop_sim_" + mision
    mensaje.joint_names = [plan.eje]
    for t, (q, v, a) in zip(plan.tiempos, plan.nodos):
        punto = JointTrajectoryPoint(positions=[q], velocities=[v], accelerations=[a])
        _tiempo(punto.time_from_start, t)
        mensaje.points.append(punto)
    return mensaje


def decodificar_plan(mensaje, mision, esperado):
    """Solo se acepta la secuencia exacta de esta misión, en SI y en su eje."""
    if (mensaje.header.frame_id != "mlop_sim_" + mision or mensaje.joint_names != [esperado.eje]
            or mensaje.header.stamp.sec or mensaje.header.stamp.nanosec
            or len(mensaje.points) != len(esperado.tiempos)):
        return None
    tiempos, nodos = [], []
    for punto in mensaje.points:
        if (len(punto.positions) != 1 or len(punto.velocities) != 1
                or len(punto.accelerations) != 1 or punto.effort):
            return None
        reloj = punto.time_from_start
        if reloj.sec < 0 or reloj.nanosec >= 1_000_000_000:
            return None
        tiempos.append((reloj.sec*1_000_000_000 + reloj.nanosec)/1_000_000_000)
        nodos.append(Referencia(punto.positions[0], punto.velocities[0], punto.accelerations[0]))
    recibido = Trayectoria(mensaje.joint_names[0], tuple(tiempos), tuple(nodos))
    return recibido if recibido == esperado else None


def _json(datos):
    return json.dumps(datos, allow_nan=False, separators=(",", ":"))


class CanalEstrategia:
    """Una sola inferencia por consulta. Se realiza antes de autorizar a A."""

    def __init__(self, banco, crear_nodo, string, transferir):
        self._string, self._transferir = string, transferir
        agente = crear_nodo("agente_estrategia")
        self._consultas = banco.create_publisher(string, TOPICO_CONSULTA, 2)
        self._propuestas = agente.create_publisher(string, TOPICO_PROPUESTA, 2)
        agente.create_subscription(string, TOPICO_CONSULTA, self._proponer, 2)
        banco.create_subscription(string, TOPICO_PROPUESTA, self._recibir, 2)
        self._consulta = self._propuesta = self._recibida = None

    def consultar(self, tipo, atributos):
        from uuid import uuid4
        self._consulta = _json(dict(id=uuid4().hex, planta=tipo, atributos=atributos))
        self._propuesta = self._recibida = None
        try:
            if self._transferir(self._consultas, self._string(data=self._consulta),
                                lambda: self._recibida is not None):
                return self._recibida
            return None
        finally:
            self._consulta = self._propuesta = None

    def _proponer(self, mensaje):
        from .agente_estrategia import predecir
        if self._consulta is None or mensaje.data != self._consulta:
            return
        if self._propuesta is None:
            d = json.loads(mensaje.data)
            respuesta = predecir(d["planta"], d["atributos"])
            self._propuesta = _json(dict(id=d["id"], planta=d["planta"], resultado=respuesta))
        self._propuestas.publish(self._string(data=self._propuesta))

    def _recibir(self, mensaje):
        if self._propuesta is not None and mensaje.data == self._propuesta:
            datos = json.loads(mensaje.data)
            self._recibida = dict(datos["resultado"], consulta=datos["id"],
                                  topicos=[TOPICO_CONSULTA, TOPICO_PROPUESTA])


class CanalTrayectorias:
    """Nodos locales separados por DDS. La espera nunca avanza el reloj simulado."""

    def __init__(self, banco, crear_nodo, string, transferir):
        from sensor_msgs.msg import JointState
        from trajectory_msgs.msg import JointTrajectory

        self._transferir = transferir
        self._string, self._salida = string, JointState
        planificador = crear_nodo("planificador_banco")
        controlador = crear_nodo("controlador_banco")
        self._planes = planificador.create_publisher(JointTrajectory, TOPICO_PLAN, 1)
        self._mediciones = banco.create_publisher(string, TOPICO_MEDICION, 10)
        self._mandos = controlador.create_publisher(string, TOPICO_MANDO, 10)
        self._salidas = banco.create_publisher(JointState, TOPICO_SALIDA, 10)
        controlador.create_subscription(JointTrajectory, TOPICO_PLAN, self._planificar, 1)
        controlador.create_subscription(string, TOPICO_MEDICION, self._controlar, 10)
        banco.create_subscription(string, TOPICO_MANDO, self._recibir, 10)
        self._esperado = self._peticion = self._respuesta = None

    def preparar(self, mision, plan, control):
        self._mision, self._control = mision, control
        self._plan = self._peticion = self._respuesta = None
        self._recibidos = self._publicadas = 0
        self._esperado = plan
        try:
            return self._transferir(self._planes, mensaje_plan(mision, plan),
                                    lambda: self._plan is not None)
        finally:
            self._esperado = None

    def _planificar(self, mensaje):
        if self._esperado is not None and self._plan is None:
            self._plan = decodificar_plan(mensaje, self._mision, self._esperado)

    def _controlar(self, mensaje):
        # Coincidencia completa con la muestra pendiente. Un reintento devuelve
        # el mismo mando y no actualiza dos veces la memoria del controlador.
        if self._peticion is None or mensaje.data != self._peticion:
            return
        if self._respuesta is None:
            datos = json.loads(mensaje.data)
            consigna = self._plan.evaluar(datos["t_s"])
            medida = datos["medida"]
            sensores = [medida, *datos["auxiliares"]]
            pedido = self._control.pedir(sensores, medida, datos["z"], consigna)
            if not isfinite(pedido):
                raise ValueError("El controlador generó un par no finito")
            self._respuesta = _json(dict(mision=self._mision, paso=datos["paso"],
                                         t_s=datos["t_s"], agente=datos["agente"],
                                         pedido_Nm=pedido))
        self._mandos.publish(self._string(data=self._respuesta))

    def _recibir(self, mensaje):
        if self._respuesta is not None and mensaje.data == self._respuesta:
            self._pedido = json.loads(mensaje.data)["pedido_Nm"]

    def pedir(self, i, t, agente, x, medida, z):
        if self._plan is None or i != self._recibidos or agente not in ("A", "B"):
            return None
        self._pedido = self._respuesta = None
        # La salida regulada viaja con el ruido del sensor. Los auxiliares
        # corresponden a los canales ya presentes en cada ley local.
        auxiliares = {"brazo": (1,), "bola": (1, 3, 4), "cubo": (1, 2), "pendulo": ()}
        usados = auxiliares[self._control.tipo]
        aux = [x[j] if j in usados else 0. for j in range(1, len(x))]
        self._peticion = _json(dict(mision=self._mision, paso=i, t_s=t, agente=agente,
                                    ley=self._control.perfil.controlador, medida=medida,
                                    auxiliares=aux, z=z))
        try:
            if not self._transferir(self._mediciones, self._string(data=self._peticion),
                                    lambda: self._pedido is not None):
                return None
            self._recibidos += 1
            return self._pedido
        finally:
            self._peticion = self._respuesta = None

    def publicar_salida(self, t, posicion, velocidad, par):
        estado = self._salida()
        _tiempo(estado.header.stamp, t)
        estado.header.frame_id = "mlop_sim_" + self._mision
        estado.name = [self._plan.eje]
        estado.position, estado.velocity = [posicion], [velocidad]
        # El par del servo de la viga no es una fuerza aplicada a la bola.
        if self._plan.eje != EJES["bola"]:
            estado.effort = [-par if self._plan.eje == EJES["cubo"] else par]
        self._salidas.publish(estado)
        self._publicadas += 1

    def resumen(self):
        return dict(plan_recibido=self._plan is not None,
                    puntos=len(self._plan.nodos) if self._plan else 0,
                    mandos_aceptados=self._recibidos, salidas_publicadas=self._publicadas,
                    topicos=[TOPICO_PLAN, TOPICO_MEDICION, TOPICO_MANDO, TOPICO_SALIDA])
