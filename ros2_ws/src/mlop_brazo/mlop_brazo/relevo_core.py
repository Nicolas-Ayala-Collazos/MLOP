"""Core of a synthetic waypoint robot. No hardware commands or external I/O."""
from dataclasses import dataclass
import json
import re

INICIO, CRUCE, DIRECTO, DESVIO, META = range(5)
A, B = 0, 1
AVANZAR = 90
WAYPOINTS = ("inicio", "cruce", "directo", "desvio", "meta")
COORDS = ((0.,0.), (1.,0.), (2.,0.), (2.,1.), (3.,0.))
GRAFO = {A: {INICIO: CRUCE, CRUCE: DIRECTO, DIRECTO: META},
         B: {CRUCE: DESVIO, DESVIO: META}}
PERFILES = {"estable": 0, "estres": 1}
# perfil × etapa (antes/durante el cruce) × resultado (normal/fallo).
# Counts are illustrative and are not trained on trial outcomes or real telemetry.
TENSOR = (((18, 2), (17, 3)), ((15, 5), (6, 14)))


def riesgo_fallo(perfil, posicion):
    normal, fallo = TENSOR[PERFILES[perfil]][int(posicion == CRUCE)]
    return (fallo + 1) / (normal + fallo + 2)


def compacto(obj):
    return json.dumps(obj, separators=(",", ":"))


@dataclass(frozen=True)
class Orden:
    mision: str
    revision: int
    agente: int
    waypoint: int

    def dialecto(self):
        # Exactly one action is allowed on this topic. This frame abbreviates 90°,
        # never the waypoint, previous revision, or owner.
        return compacto([self.mision, self.revision, self.agente, self.waypoint])

    def explicito(self):
        return compacto({"mision": self.mision, "revision": self.revision,
                         "agente": self.agente, "grado": AVANZAR, "waypoint": self.waypoint})

    @classmethod
    def leer(cls, texto):
        obj = json.loads(texto)
        if isinstance(obj, list) and len(obj) == 4:
            orden = cls(*obj)
        elif (isinstance(obj, dict) and set(obj) == {"mision", "revision", "agente", "grado", "waypoint"}
              and type(obj.get("grado")) is int and obj["grado"] == AVANZAR):
            orden = cls(obj["mision"], obj["revision"], obj["agente"], obj["waypoint"])
        else:
            raise ValueError("Formato de orden incorrecto")
        if (not isinstance(orden.mision, str) or not re.fullmatch(r"[0-9a-f]{8}", orden.mision)
                or any(type(v) is not int for v in (orden.revision, orden.agente, orden.waypoint))
                or orden.revision < 0 or orden.agente not in GRAFO
                or not 0 <= orden.waypoint < len(WAYPOINTS)):
            raise ValueError("Orden inválida")
        return orden


class RobotSimulado:
    def __init__(self, mision, escenario):
        self.mision, self.escenario = mision, escenario
        self.posicion, self.revision, self.agente = INICIO, 0, A
        self.grado = 0
        self.traza = [WAYPOINTS[INICIO]]

    def estado(self):
        return dict(mision=self.mision, revision=self.revision, posicion=self.posicion,
                    turno=self.agente, grado=self.grado, meta=META,
                    perfil="estable" if self.escenario == "normal" else "estres")

    def recibir(self, orden):
        if (
            (orden.mision, orden.revision, orden.agente) != (self.mision, self.revision, self.agente)
            or orden.waypoint != GRAFO[self.agente].get(self.posicion)
        ):
            return False
        self.revision += 1
        if self.escenario != "normal" and self.posicion == CRUCE and self.agente == A:
            # Test fixture: the primary channel fails before this command is executed.
            self.agente = B if self.escenario == "fallo" else None
            self.grado = 270
            return True
        self.posicion = orden.waypoint
        self.traza.append(WAYPOINTS[self.posicion])
        self.grado = 180 if self.posicion == META else 0
        return True


def calcular_ruta(agente, posicion):
    plan = [posicion]
    while plan[-1] != META:
        punto = GRAFO[agente].get(plan[-1])
        if punto is None or punto in plan:
            return None
        plan.append(punto)
    return tuple(plan)


class Planificador:
    def __init__(self, agente, prevision=True):
        self.agente = agente
        self.prevision = prevision
        self.propuesta = None
        self.usos_de_prevision = 0
        self.ultima_orden = None

    def observar(self, estado):
        posicion = estado["posicion"]
        if (self.prevision and self.agente == B and estado["turno"] == A and posicion in GRAFO[B]
                and riesgo_fallo(estado["perfil"], posicion) >= 0.6):
            self.propuesta = (estado["mision"], posicion, calcular_ruta(B, posicion))
        if estado["turno"] != self.agente or estado["meta"] != META:
            return None
        preparado = (self.propuesta is not None and estado["grado"] == 270
                      and self.propuesta[:2] == (estado["mision"], posicion))
        plan = self.propuesta[2] if preparado else calcular_ruta(self.agente, posicion)
        if not plan or len(plan) < 2:
            return None
        orden = Orden(estado["mision"], estado["revision"], self.agente, plan[1])
        if self.ultima_orden == orden:
            return None
        if preparado:
            self.usos_de_prevision += 1
        self.ultima_orden = orden
        return orden
