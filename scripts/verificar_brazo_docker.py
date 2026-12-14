"""Validates the local Docker viewer, CAD assets and observed ROS mission."""
import argparse
import json
import struct
import time
from urllib.error import URLError
from urllib.request import urlopen


def leer(base, ruta):
    with urlopen(base.rstrip("/")+ruta,timeout=2) as res:
        return res.read()


def validar(estado, escenario):
    traza = {"normal": ["inicio","cruce","directo","meta"],
             "fallo": ["inicio","cruce","desvio","meta"],
             "aislado": ["inicio","cruce"]}[escenario]
    if estado["traza"] != traza:
        raise ValueError(f"Ruta esperada: {traza}; observada: {estado['traza']}")
    esperado = 2 if escenario == "fallo" else 0
    if estado["ordenes_b_confirmadas"] != esperado:
        raise ValueError(f"Esperaba {esperado} órdenes de Rust confirmadas")
    meta = .45 if escenario == "aislado" else 1.05
    if abs(estado["posicion_rad"] - meta) >= .06 or abs(estado["objetivo_rad"] - meta) >= .001:
        raise ValueError("El ángulo observado o el objetivo no coinciden")
    if estado["llego"] != (escenario != "aislado") or estado["detenido"] != (escenario == "aislado"):
        raise ValueError("Estado terminal incorrecto")
    if len(estado["historial"]) < 3:
        raise ValueError("No hay historial suficiente para reproducir")
    if not any(abs(m["posicion_rad"]) < .15 for m in estado["historial"]):
        raise ValueError("Falta la posición inicial en el historial")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("escenario", choices=("normal","fallo","aislado"))
    p.add_argument("--timeout", type=float, default=55)
    a = p.parse_args()
    deadline = time.monotonic()+a.timeout
    estado = {}
    while time.monotonic() < deadline:
        try:
            estado = json.loads(leer(a.url,"/api/estado"))
        except (URLError,OSError,ValueError):
            time.sleep(.25)
            continue
        if estado.get("llego") or estado.get("detenido"):
            validar(estado,a.escenario)
            if b"Repetir misi" not in leer(a.url,"/"):
                raise ValueError("No se sirvió el visor")
            for path in ("/base.stl","/brazo.stl"):
                data = leer(a.url,path)
                if len(data)<84 or len(data) != 84+50*struct.unpack_from("<I",data,80)[0]:
                    raise ValueError(f"Malla binaria inválida: {path}")
            print(json.dumps({k:v for k,v in estado.items() if k!="historial"},ensure_ascii=False))
            return
        time.sleep(.25)
    raise SystemExit(f"No llegó un resultado terminal: {estado.get('traza',[])}")


if __name__ == "__main__":
    main()
