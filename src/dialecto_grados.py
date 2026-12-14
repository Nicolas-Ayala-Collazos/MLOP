"""Public, versioned message contract for the synthetic MLOps demo."""

import json
import re
from dataclasses import asdict, dataclass

VERSION = "grados/1"
RUN_ID = re.compile(r"[0-9a-f]{32}")
ROUTES = {
    0: ("generador", "validador"),
    90: ("validador", "priorizador"),
    180: ("priorizador", "revisor"),
    270: (None, "revisor"),
}
STAGES = ("generador", "validador", "priorizador")


@dataclass(frozen=True)
class Mensaje:
    version: str
    corrida: str
    secuencia: int
    emisor: str
    receptor: str
    grado: int

    def __post_init__(self):
        if self.version != VERSION:
            raise ValueError("Versión no reconocida")
        if not isinstance(self.corrida, str) or not RUN_ID.fullmatch(self.corrida):
            raise ValueError("Identificador de corrida inválido")
        if type(self.secuencia) is not int or self.secuencia not in (1, 2, 3):
            raise ValueError("Secuencia inválida")
        if type(self.grado) is not int or self.grado not in ROUTES:
            raise ValueError("Grado no reconocido")
        emisor, receptor = ROUTES[self.grado]
        if self.receptor != receptor or self.emisor != (emisor or STAGES[self.secuencia - 1]):
            raise ValueError("Ruta no permitida")

    def a_json(self):
        return json.dumps(asdict(self), separators=(",", ":"), sort_keys=True)

    @classmethod
    def desde_json(cls, linea):
        def sin_duplicados(pares):
            campos = {}
            for clave, valor in pares:
                if clave in campos:
                    raise ValueError("Campo duplicado")
                campos[clave] = valor
            return campos

        try:
            return cls(**json.loads(linea, object_pairs_hook=sin_duplicados))
        except TypeError as exc:
            raise ValueError("Campos del mensaje incorrectos") from exc


class Sesion:
    def __init__(self, corrida):
        self.corrida = corrida
        self.siguiente = 1
        self.terminada = False

    def aceptar(self, mensaje):
        if self.terminada or mensaje.corrida != self.corrida:
            raise ValueError("Corrida incorrecta o terminada")
        if mensaje.secuencia != self.siguiente:
            raise ValueError("Mensaje duplicado o fuera de orden")
        if mensaje.grado not in ((self.siguiente - 1) * 90, 270):
            raise ValueError("Transición no permitida")
        self.terminada = mensaje.grado in (180, 270)
        self.siguiente += 1
