"""Synthetic message-routing simulation for the Grados communication protocol."""
import argparse
import json
from heapq import heappop, heappush
from pathlib import Path
from uuid import uuid4

import numpy as np

from dialecto_grados import VERSION, Mensaje, Sesion

# Directed logical links; weights are fictional per-hop message delays.
DIRECTOS = {
    ("generador", "validador"): 2,
    ("validador", "priorizador"): 2,
    ("priorizador", "revisor"): 2,
}
RESPALDO = {("validador", "rele"): 3, ("rele", "priorizador"): 3}
ESCENARIOS = {
    "normal": frozenset(),
    "enlace_fuera": frozenset({("validador", "priorizador")}),
    "aislamiento": frozenset({("validador", "priorizador"), ("rele", "priorizador")}),
}
POLITICAS = ("solo_directa", "con_respaldo")
GRADOS = (0, 90, 180)
RESULTADOS = ("entregado", "sin_ruta", "no_intentado")


def ruta_minima(enlaces, origen, destino):
    cola = [(0, (origen,))]
    visitados = set()
    while cola:
        costo, ruta = heappop(cola)
        nodo = ruta[-1]
        if nodo == destino:
            return ruta, costo
        if nodo in visitados:
            continue
        visitados.add(nodo)
        for (a, b), ms in enlaces.items():
            if a == nodo and b not in visitados:
                heappush(cola, (costo + ms, ruta + (b,)))
    return (), None


def corrida(escenario, politica):
    if politica not in POLITICAS:
        raise ValueError("Política desconocida")
    enlaces = {**DIRECTOS, **(RESPALDO if politica == "con_respaldo" else {})}
    enlaces = {e: ms for e, ms in enlaces.items() if e not in ESCENARIOS[escenario]}
    sesion = Sesion(uuid4().hex)
    pasos = []
    for i, ((emisor, receptor), grado) in enumerate(zip(DIRECTOS, GRADOS), 1):
        if sesion.terminada:
            pasos.append({"grado": grado, "resultado": "no_intentado", "ruta": [], "ms": None})
            continue
        ruta, ms = ruta_minima(enlaces, emisor, receptor)
        if ruta:
            mensaje = Mensaje(VERSION, sesion.corrida, i, emisor, receptor, grado)
            sesion.aceptar(Mensaje.desde_json(mensaje.a_json()))
            pasos.append({"grado": grado, "resultado": "entregado", "ruta": list(ruta), "ms": ms})
        else:
            # This 270° is a local audit event, not a message delivered to the reviewer.
            pasos.append({"grado": grado, "resultado": "sin_ruta", "ruta": [], "ms": None,
                          "evento_local": 270})
            sesion.terminada = True
    return pasos


def medir(n=1):
    if type(n) is not int or n < 1:
        raise ValueError("Se requiere un número positivo de repeticiones")
    tensor = np.zeros((len(ESCENARIOS), len(POLITICAS), len(GRADOS), len(RESULTADOS)), dtype=int)
    detalle = []
    for e, escenario in enumerate(ESCENARIOS):
        for p, politica in enumerate(POLITICAS):
            for _ in range(n):
                pasos = corrida(escenario, politica)
                for i, paso in enumerate(pasos):
                    tensor[e, p, i, RESULTADOS.index(paso["resultado"])] += 1
            detalle.append({"escenario": escenario, "politica": politica, "pasos": pasos})
    return tensor, detalle


def tasa_observada(tensor):
    """Exclude steps that never ran; missing evidence is not a zero rate."""
    entregado, sin_ruta = tensor[..., 0], tensor[..., 1]
    total = entregado + sin_ruta
    return np.divide(entregado, total, out=np.full(total.shape, np.nan), where=total > 0)


def realimentar(tensor):
    """Choose a channel policy for the next replay of each known scenario."""
    opciones = []
    objetivo = GRADOS.index(90)
    for e, escenario in enumerate(ESCENARIOS):
        datos = tensor[e, :, objetivo, :]
        # Add-one smoothing after observations from prior replays only.
        estimadas = (datos[:, 0] + 1) / (datos[:, 0] + datos[:, 1] + 2)
        seleccion = int(np.argmax(estimadas))  # Prefer direct-only if tied.
        politica = POLITICAS[seleccion]
        opciones.append({
            "escenario": escenario, "politica_elegida": politica,
            "probabilidad_estimada_90": {
                p: float(valor) for p, valor in zip(POLITICAS, estimadas)
            },
            "resultado_siguiente_corrida": corrida(escenario, politica)[objetivo]["resultado"],
        })
    return opciones


def informe(n):
    tensor, detalle = medir(n)
    tasas = tasa_observada(tensor).astype(object)
    tasas[np.isnan(tasa_observada(tensor))] = None
    return {
        "ejes": {"escenario": list(ESCENARIOS), "politica": list(POLITICAS),
                 "grado": list(GRADOS), "resultado": list(RESULTADOS)},
        "repeticiones": n, "conteos": tensor.tolist(), "tasa_de_entrega_observada": tasas.tolist(),
        "una_corrida_por_caso": detalle, "realimentacion": realimentar(tensor),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repeticiones", default=1, type=int)
    args = cli.parse_args()
    if args.repeticiones < 1:
        cli.error("--repeticiones debe ser mayor que cero")
    resultado = informe(args.repeticiones)
    destino = Path(__file__).resolve().parents[1] / "reports" / "grafo_comunicacion.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for caso in resultado["una_corrida_por_caso"]:
        pasos = " → ".join(f'{paso["grado"]}°:{paso["resultado"]}' for paso in caso["pasos"])
        print(f'{caso["escenario"]:14} {caso["politica"]:13} {pasos}')
    print(f"Informe: {destino}")
