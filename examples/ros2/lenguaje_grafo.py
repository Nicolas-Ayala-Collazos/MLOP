"""Graph-constrained predictive codec for the simulated movement event stream."""

import argparse
import json

import numpy as np
from movimiento import ESCENARIOS, META, simular

CODEC = 1  # Bump when the contract, action order, or predictive tensor changes.
ACCIONES = {
    "inicio": (),
    "pose_confirmada": ("pose",),
    "ruta_propuesta": ("ruta",),
    "orden_de_paso": ("desde", "hacia"),
    "paso_simulado": ("desde", "pose_simulada", "confirmado"),
    "enlace_primario_perdido": (),
    "turno_transferido": (),
    "solicitar_pose": (),
    "pose_reconciliada": ("pose",),
    "detenido_sin_pose": (),
    "detenido_sin_ruta": (),
    "destino_confirmado": ("pose",),
}
INDICE = {a: i for i, a in enumerate(ACCIONES)}
NOMBRES = tuple(ACCIONES)
ROLES = ("A", "B", "robot", "supervisor", "observador")
GRAFO = {
    "inicio": ("pose_confirmada",),
    "pose_confirmada": ("ruta_propuesta",),
    "ruta_propuesta": ("orden_de_paso",),
    "orden_de_paso": ("paso_simulado",),
    "paso_simulado": ("orden_de_paso", "enlace_primario_perdido", "destino_confirmado"),
    "enlace_primario_perdido": ("turno_transferido",),
    "turno_transferido": ("solicitar_pose",),
    "solicitar_pose": ("pose_reconciliada", "detenido_sin_pose"),
    "pose_reconciliada": ("ruta_propuesta", "detenido_sin_ruta"),
    "detenido_sin_pose": (),
    "detenido_sin_ruta": (),
    "destino_confirmado": (),
}


class CanalDesincronizado(ValueError):
    """A frame was not accepted; no receiver state has been advanced."""


def compacto(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def entrenar_tensor():
    # Toy traces only, not network or production telemetry. Add one to valid edges only.
    conteos = np.zeros((2, len(ACCIONES), len(ACCIONES)), dtype=np.int64)
    for anterior, permitidas in GRAFO.items():
        for accion in permitidas:
            conteos[:, INDICE[anterior], INDICE[accion]] = 1
    for escenario in ESCENARIOS:
        fase, anterior = 0, "inicio"
        for evento in simular(escenario)["eventos"]:
            accion = evento["accion"]
            if accion not in GRAFO[anterior]:
                raise ValueError("La traza no respeta el grafo")
            conteos[fase, INDICE[anterior], INDICE[accion]] += 1
            fase |= int(accion == "turno_transferido")
            anterior = accion
    totales = conteos.sum(axis=-1, keepdims=True)
    return np.divide(conteos, totales, out=np.zeros(conteos.shape), where=totales > 0)


class Canal:
    def __init__(self, tensor):
        self.tensor = tensor
        self.fase = 0
        self.anterior = "inicio"
        self.secuencia = 1

    def pronostico(self):
        fila = self.tensor[self.fase, INDICE[self.anterior]]
        return NOMBRES[int(fila.argmax())] if fila.any() else None

    def avanzar(self, accion):
        self.anterior = accion
        self.fase |= int(accion == "turno_transferido")
        self.secuencia += 1

    def transmitir(self, evento, predictivo=True):
        accion = evento["accion"]
        if (evento["version"] != "movimiento/1" or evento["secuencia"] != self.secuencia
                or accion not in GRAFO[self.anterior]):
            raise CanalDesincronizado("Evento fuera de secuencia o transición")
        cabecera = [CODEC, self.secuencia, INDICE[self.anterior]]
        datos = [evento["grado"], ROLES.index(evento["emisor"]), ROLES.index(evento["receptor"]),
                 evento["ultima_confirmada"], *(evento[k] for k in ACCIONES[accion])]
        paquete = cabecera + ([datos] if predictivo and accion == self.pronostico()
                               else [INDICE[accion], datos])
        self.avanzar(accion)
        return paquete

    def recibir(self, paquete):
        if (not isinstance(paquete, list) or len(paquete) not in (4, 5)
                or any(type(x) is not int for x in paquete[:3])
                or paquete[:3] != [CODEC, self.secuencia, INDICE[self.anterior]]):
            raise CanalDesincronizado("Versión, secuencia o estado previo incorrectos")
        if len(paquete) == 4:
            accion = self.pronostico()
        elif type(paquete[3]) is int and 0 <= paquete[3] < len(NOMBRES):
            accion = NOMBRES[paquete[3]]
        else:
            raise CanalDesincronizado("Código de acción desconocido")
        if accion not in GRAFO[self.anterior]:
            raise CanalDesincronizado("Transición no permitida")
        datos = paquete[-1]
        if (not isinstance(datos, list) or len(datos) != 4 + len(ACCIONES[accion])
                or any(type(i) is not int or not 0 <= i < len(ROLES) for i in datos[1:3])):
            raise CanalDesincronizado("Datos del mensaje incorrectos")
        evento = {"version": "movimiento/1", "secuencia": self.secuencia, "grado": datos[0],
                  "accion": accion, "emisor": ROLES[datos[1]], "receptor": ROLES[datos[2]],
                  "ultima_confirmada": datos[3], **dict(zip(ACCIONES[accion], datos[4:]))}
        esperado = {
            "pose_confirmada": 0, "pose_reconciliada": 0, "ruta_propuesta": 90,
            "enlace_primario_perdido": 270, "detenido_sin_pose": 270,
            "detenido_sin_ruta": 270, "destino_confirmado": 180,
        }.get(accion)
        if accion == "paso_simulado":
            if type(evento["confirmado"]) is not bool:
                raise CanalDesincronizado("Confirmación de paso inválida")
            esperado = 0 if evento["confirmado"] else None
        if (evento["grado"] != esperado or (esperado is not None and type(evento["grado"]) is not int)
                or (accion == "destino_confirmado" and
                    (evento["pose"] != META or evento["ultima_confirmada"] != META))):
            raise CanalDesincronizado("Grado o llegada incompatible con la acción")
        self.avanzar(accion)
        return evento


def probar(escenario, perder=None):
    originales = simular(escenario)["eventos"]
    if perder is not None and not 1 <= perder < len(originales):
        raise ValueError("El paquete perdido debe tener un paquete posterior para detectar el hueco")
    tensor = entrenar_tensor()
    explicito, predictivo, receptor = (Canal(tensor) for _ in range(3))
    cuadros_exp = [explicito.transmitir(e, False) for e in originales]
    cuadros_pred = [predictivo.transmitir(e) for e in originales]
    recibidos, retransmitidos = [], []
    for i, mensaje in enumerate(cuadros_pred, 1):
        if i == perder:
            continue
        if perder is not None and i == perder + 1:
            try:
                receptor.recibir(mensaje)
            except CanalDesincronizado:
                # Replay the original with its action explicit, not an inferred robot action.
                repuesto = cuadros_exp[perder - 1]
                recibidos.append(receptor.recibir(repuesto))
                retransmitidos.append(repuesto)
            else:
                raise AssertionError("El receptor avanzó pese al hueco en la secuencia")
        recibidos.append(receptor.recibir(mensaje))
    if recibidos != originales:
        raise AssertionError("El intercambio alteró la traza de movimiento")
    cuerpos = {
        "json_original": "\n".join(map(compacto, originales)),
        "compacto_explicito": "\n".join(map(compacto, cuadros_exp)),
        "compacto_predictivo": "\n".join(map(compacto, cuadros_pred)),
    }
    salida = {
        "escenario": escenario, "tensor_forma": list(tensor.shape),
        "mensajes": len(originales), "acciones_omitidas": sum(len(p) == 4 for p in cuadros_pred),
        "bytes_utf8": {k: len(v.encode()) for k, v in cuerpos.items()},
        "huecos_detectados": len(retransmitidos),
        "bytes_retransmitidos": sum(len(compacto(p).encode()) for p in retransmitidos),
        "destino_confirmado": recibidos[-1]["grado"] == 180,
    }
    try:
        import tiktoken
        enc = tiktoken.get_encoding("o200k_base")
        salida["tokens_o200k_base"] = {k: len(enc.encode(v)) for k, v in cuerpos.items()}
    except (ImportError, OSError, ValueError):
        pass
    return salida


def integrar_mision(escenario, perder=None, recuperar=True):
    """Exchange and confirm each simulated event before executing its next step."""
    if perder is not None and (type(perder) is not int or perder < 1):
        raise ValueError("Secuencia de pérdida no válida")
    tensor = entrenar_tensor()
    explicito, predictivo, receptor = (Canal(tensor) for _ in range(3))
    perdidos, retransmitidos = [], []

    def enviar(evento):
        compacto_pred = predictivo.transmitir(evento)
        compacto_exp = explicito.transmitir(evento, False)
        secuencia = evento["secuencia"]
        if secuencia == perder:
            perdidos.append(secuencia)
            if not recuperar:
                return None
            retransmitidos.append(secuencia)
            return receptor.recibir(compacto_exp)
        return receptor.recibir(compacto_pred)

    resultado = simular(escenario, transmitir=enviar)
    resultado.update(paquetes_perdidos=perdidos, paquetes_retransmitidos=retransmitidos)
    return resultado


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--escenario", choices=ESCENARIOS, default="perdida_enlace")
    cli.add_argument("--perder-paquete", type=int)
    cli.add_argument("--integrado", action="store_true", help="Ejecuta la misión usando el canal.")
    cli.add_argument("--sin-reintento", action="store_true")
    args = cli.parse_args()
    if args.sin_reintento and not args.integrado:
        cli.error("--sin-reintento requiere --integrado")
    salida = (integrar_mision(args.escenario, args.perder_paquete, not args.sin_reintento)
              if args.integrado else probar(args.escenario, args.perder_paquete))
    print(json.dumps(salida, indent=2, ensure_ascii=False))

