"""Run three local, deterministic workers and keep a JSONL message log."""

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

from dialecto_grados import VERSION, Mensaje, Sesion
from tensor_transiciones import PERFILES, construir_tensor, predecir

ROOT = Path(__file__).resolve().parents[1]
def capturar(estado):
    estado["captura"] = {
        "etiqueta": "SENAL_DEMO_001",
        "posicion": "cruce",
        "visible": not estado["captura_invalida"],
    }


def validar(estado):
    captura = estado["captura"]
    if not captura["visible"] or captura["posicion"] != "cruce":
        raise ValueError("La señal simulada no se pudo confirmar")
    estado["validada"] = True


def preparar_revision(estado):
    if not estado.get("validada"):
        raise ValueError("La captura aún no está validada")
    estado["informe"] = {"captura": estado["captura"], "estado": "pendiente_revision"}


STEPS = (
    ("generador", "validador", 0, capturar),
    ("validador", "priorizador", 90, validar),
    ("priorizador", "revisor", 180, preparar_revision),
)


def ejecutar(raiz=ROOT, perfil="estable", captura_invalida=False):
    estado = {"captura_invalida": captura_invalida}
    tensor = construir_tensor()
    anterior = None
    reportes = raiz / "reports"
    reportes.mkdir(parents=True, exist_ok=True)
    sesion = Sesion(uuid4().hex)
    with (
        (reportes / "mensajes_grados.jsonl").open("w", encoding="utf-8") as registro,
        (reportes / "predicciones_grados.jsonl").open("w", encoding="utf-8") as pronosticos,
    ):
        for indice, (emisor, receptor, grado, tarea) in enumerate(STEPS, 1):
            pronostico = {
                "corrida": sesion.corrida, "secuencia": indice,
                "perfil": perfil, "grado_previo": anterior,
                **predecir(tensor, perfil, anterior),
            }
            pronosticos.write(json.dumps(pronostico) + "\n")
            pronosticos.flush()
            try:
                tarea(estado)
            except ValueError:
                grado, receptor = 270, "revisor"
            mensaje = Mensaje(VERSION, sesion.corrida, indice, emisor, receptor, grado)
            texto = mensaje.a_json()
            sesion.aceptar(Mensaje.desde_json(texto))
            registro.write(texto + "\n")
            registro.flush()
            if grado == 180:
                print(json.dumps(estado["informe"], ensure_ascii=False), flush=True)
            print(f"{emisor} → {receptor}: {grado}°", flush=True)
            anterior = mensaje.grado
            if grado == 270:
                print("Corrida detenida. No se emitió el informe para revisión.", file=sys.stderr)
                return 1
    return 0


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--perfil", choices=PERFILES, default="estable")
    cli.add_argument("--captura-invalida", action="store_true")
    args = cli.parse_args()
    sys.exit(ejecutar(perfil=args.perfil, captura_invalida=args.captura_invalida))
