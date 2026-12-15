"""Autoridad del banco simulado, independiente de la integración física."""

from dataclasses import asdict, dataclass
import json
from math import isfinite
import re
from uuid import uuid4


PLANTAS = ("brazo", "bola", "pendulo", "cubo")
ESCENARIOS = ("normal", "fallo", "aislado")
AGENTES = ("A", "B")


def _numero(valor):
    try:
        return type(valor) in (int, float) and isfinite(valor)
    except OverflowError:
        return False


def _validar_identidad(mision, revision, planta, meta):
    if (not isinstance(mision, str) or not re.fullmatch(r"[0-9a-f]{32}", mision)
            or type(revision) is not int or revision < 0 or planta not in PLANTAS
            or not _numero(meta)):
        raise ValueError("Identidad de ensayo inválida")


def _validar_plan(plan):
    if plan is not None and (not isinstance(plan, str) or not re.fullmatch(r"[0-9a-f]{64}", plan)):
        raise ValueError("Huella de trayectoria inválida")


def _codificar(mensaje):
    datos = asdict(mensaje)
    if mensaje.plan is None:
        del datos["plan"]  # conservar el formato de misiones a punto fijo
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _leer(texto):
    def objeto(pares):
        campos = dict(pares)
        if len(campos) != len(pares):
            raise ValueError("El mensaje contiene campos repetidos")
        return campos

    datos = json.loads(texto, object_pairs_hook=objeto)
    if not isinstance(datos, dict):
        raise ValueError("Se requiere un objeto JSON")
    return datos


@dataclass(frozen=True)
class Estado:
    mision: str
    revision: int
    planta: str
    meta: float
    t_s: float
    estado: tuple[float, ...]
    turno: str | None
    grado: int
    fase: str
    detalle: str
    plan: str | None = None

    def __post_init__(self):
        _validar_identidad(self.mision, self.revision, self.planta, self.meta)
        _validar_plan(self.plan)
        grados = {"oferta": (0,), "confirmado": (0,), "fallo": (270,), "final": (180, 270)}
        if (not _numero(self.t_s) or self.t_s < 0 or not isinstance(self.estado, tuple)
                or not self.estado or not all(_numero(valor) for valor in self.estado)
                or not isinstance(self.fase, str) or type(self.grado) is not int
                or self.grado not in grados.get(self.fase, ()) or not isinstance(self.detalle, str)
                or (self.turno not in AGENTES if self.fase in ("oferta", "confirmado")
                    else self.turno is not None)):
            raise ValueError("Estado de ensayo inválido")

    def codificar(self):
        return _codificar(self)

    @classmethod
    def leer(cls, texto):
        datos = _leer(texto)
        if not isinstance(datos.get("estado"), list):
            raise ValueError("Se requiere un vector de estado")
        datos["estado"] = tuple(datos["estado"])
        return cls(**datos)


@dataclass(frozen=True)
class Orden:
    mision: str
    revision: int
    planta: str
    meta: float
    agente: str
    grado: int = 90
    plan: str | None = None

    def __post_init__(self):
        _validar_identidad(self.mision, self.revision, self.planta, self.meta)
        _validar_plan(self.plan)
        if self.agente not in AGENTES or type(self.grado) is not int or self.grado != 90:
            raise ValueError("Orden de autoridad inválida")

    def codificar(self):
        return _codificar(self)

    @classmethod
    def leer(cls, texto):
        datos = _leer(texto)
        if "grado" not in datos:
            raise ValueError("La orden requiere grado 90")
        return cls(**datos)

    def coincide(self, oferta):
        return self == proponer(oferta, self.agente)


def proponer(estado, agente):
    """El agente pide autoridad solo tras observar la oferta confirmada de su turno."""
    if estado.fase == "oferta" and estado.turno == agente:
        return Orden(estado.mision, estado.revision, estado.planta, estado.meta, agente, plan=estado.plan)
    return None


def intercambio_local(estado):
    return proponer(estado, estado.turno) if estado.turno in AGENTES else None


class Relevo:
    """La planta otorga autoridad después de validar una orden para el estado actual."""

    def __init__(self, planta, escenario, objetivo, intercambio=None, plan=None):
        if planta not in PLANTAS or escenario not in ESCENARIOS or not _numero(objetivo):
            raise ValueError("Planta, escenario u objetivo inválidos")
        self.mision = uuid4().hex
        self._planta = planta
        self._escenario = escenario
        self._meta = objetivo
        _validar_plan(plan)
        self.plan = plan
        self._intercambio = intercambio_local if intercambio is None else intercambio
        self._revision = 0
        self._turno = None
        self._iniciado = False
        self._cerrado = False
        self.motivo = None
        self.eventos = []

    def _publicar(self, t, estado, grado, fase, detalle, agente="banco", turno=None):
        mensaje = Estado(self.mision, self._revision, self._planta, self._meta,
                         t, tuple(estado), turno, grado, fase, detalle, self.plan)
        self._registrar(mensaje, agente, grado, detalle)
        self._revision += 1
        return mensaje, self._intercambio(mensaje)

    def _registrar(self, mensaje, agente, grado, detalle):
        self.eventos.append({"t_s": mensaje.t_s, "agente": agente, "grado": grado,
                             "detalle": detalle, "mision": mensaje.mision,
                             "revision": mensaje.revision, "planta": mensaje.planta,
                             "meta": mensaje.meta, "estado": list(mensaje.estado),
                             "fase": "orden" if grado == 90 else mensaje.fase,
                             "turno": mensaje.turno})
        if self.plan is not None:
            self.eventos[-1]["plan"] = self.plan

    def _detener(self, t, estado, motivo, detalle, agente="banco"):
        self._turno = None
        self._cerrado = True
        self.motivo = motivo
        self._publicar(t, estado, 270, "final", detalle, agente)

    def autorizar(self, t, estado, fallo=False):
        if self._cerrado:
            return None
        if fallo:
            if self._turno != "A" or self._escenario == "normal":
                raise ValueError("El fallo requiere un ensayo activo con turno A")
            self._turno = None
            if self._escenario == "aislado":
                self._detener(t, estado, "aislado", "Canal primario perdido y banco aislado", "A")
                return None
            self._publicar(t, estado, 270, "fallo", "Canal primario perdido", "A")
            candidato = "B"
        elif self._iniciado:
            return self._turno
        else:
            self._iniciado = True
            candidato = "A"

        oferta, orden = self._publicar(t, estado, 0, "oferta", "Estado observado y confirmado",
                                       turno=candidato)
        if not isinstance(orden, Orden) or not orden.coincide(oferta):
            self._detener(t, estado, "sin_confirmacion", "Sin orden válida para el estado actual", candidato)
            return None

        self._registrar(oferta, candidato, 90, "Orden de autoridad aceptada")
        self._publicar(t, estado, 0, "confirmado", "Autoridad confirmada", candidato, candidato)
        self._turno = candidato
        return candidato

    def finalizar(self, t, estado, resultado):
        if self._cerrado:
            return
        if resultado != "completo" or self._turno is None:
            motivo = resultado if resultado != "completo" else "sin_autoridad"
            self._detener(t, estado, motivo, f"Ensayo detenido ({motivo})")
            return
        agente = self._turno
        self._turno = None
        self._cerrado = True
        self._publicar(t, estado, 180, "final", "Fin del ensayo confirmado", agente)
