"""Run three local, deterministic workers and keep a JSONL message log."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from dialecto_grados import VERSION, Mensaje, Sesion
from tensor_transiciones import PERFILES, construir_tensor, predecir

ROOT = Path(__file__).resolve().parents[1]
STEPS = (
    ("generador", "validador", 0, ("generar_datos",)),
    ("validador", "priorizador", 90, ("validar_datos",)),
    ("priorizador", "revisor", 180, ("entrenar", "predecir")),
)


def ejecutar(raiz=ROOT, perfil="estable"):
    tensor = construir_tensor()
    anterior = None
    reportes = raiz / "reports"
    reportes.mkdir(parents=True, exist_ok=True)
    sesion = Sesion(uuid4().hex)
    with (
        (reportes / "mensajes_grados.jsonl").open("w", encoding="utf-8") as registro,
        (reportes / "predicciones_grados.jsonl").open("w", encoding="utf-8") as pronosticos,
    ):
        for indice, (emisor, receptor, grado, scripts) in enumerate(STEPS, 1):
            pronostico = {
                "corrida": sesion.corrida, "secuencia": indice,
                "perfil": perfil, "grado_previo": anterior,
                **predecir(tensor, perfil, anterior),
            }
            pronosticos.write(json.dumps(pronostico) + "\n")
            pronosticos.flush()
            try:
                for script in scripts:
                    subprocess.run(
                        [sys.executable, str(raiz / "src" / f"{script}.py")],
                        cwd=raiz, check=True,
                    )
            except (subprocess.CalledProcessError, OSError):
                grado, receptor = 270, "revisor"
            mensaje = Mensaje(VERSION, sesion.corrida, indice, emisor, receptor, grado)
            texto = mensaje.a_json()
            sesion.aceptar(Mensaje.desde_json(texto))
            registro.write(texto + "\n")
            registro.flush()
            print(f"{emisor} → {receptor}: {grado}°", flush=True)
            anterior = mensaje.grado
            if grado == 270:
                print("Corrida detenida. No uses rankings de una corrida anterior.", file=sys.stderr)
                return 1
    return 0


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--perfil", choices=PERFILES, default="estable")
    sys.exit(ejecutar(perfil=cli.parse_args().perfil))
