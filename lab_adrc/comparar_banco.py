"""Barrido reproducible de los perfiles de control del banco de dinámica."""
import argparse
import csv
import sys

from .banco import PLANTAS, _ensayo, crear_planta, validar
from .control_banco import Perfil, metodos


def barrido(plantas=PLANTAS, pasos=(1., .5), semilla=42):
    """Una fila por ensayo con parámetros nominales y relevo a los dos segundos."""
    for tipo in plantas:
        perfiles = [Perfil("CLASICO", "ESO")]
        perfiles.extend(Perfil(ley, obs) for ley, opciones in metodos(tipo).items() for obs in opciones)
        for paso in pasos:
            _, _, nominal = validar(dict(planta=tipo, parametros=dict(paso_ms=paso, semilla=semilla)))
            for ruido in (0., nominal["sigma_kalman"]):
                p = dict(nominal, ruido=ruido)
                for perfil in perfiles:
                    planta = crear_planta(tipo, p)
                    r = _ensayo(tipo, p, planta, perfil, "fallo", None)
                    indicadores = dict(rmse_theta2_deg=None, rmse_flecha1_mm=None,
                                       rmse_flecha2_mm=None, rmse_par_Nm=None,
                                       rmse_fuerza_N=None, rms_sensor2_deg=None)
                    indicadores.update(r["metricas"])
                    yield dict(planta=tipo, controlador=r["controlador"], observador=r["observador"],
                               paso_ms=paso, unidad="mm" if tipo == "bola" else "deg",
                               ruido=ruido, semilla=semilla, sigma_kalman=p["sigma_kalman"],
                               q_kalman=p["q_kalman"], q_modal=p.get("q_modal"),
                               q_fuerza=p.get("q_fuerza"), estado=r["estado"],
                               fin_s=r["muestras"][-1][0], agente_final=r["muestras"][-1][-1],
                               **indicadores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planta", choices=PLANTAS, help="Por defecto se ensayan las cuatro.")
    parser.add_argument("--paso-ms", type=float, choices=(.5, 1.), help="Por defecto se ensayan ambos.")
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--csv", help="Archivo de salida UTF-8. Si se omite se escribe en consola.")
    args = parser.parse_args()
    if not 0 <= args.semilla < 2**31:
        parser.error("La semilla debe ser un entero entre 0 y 2147483647")
    plantas = (args.planta,) if args.planta else PLANTAS
    pasos = (args.paso_ms,) if args.paso_ms else (1., .5)
    archivo = open(args.csv, "w", encoding="utf-8", newline="") if args.csv else sys.stdout
    total = parciales = 0
    try:
        for fila in barrido(plantas, pasos, args.semilla):
            if not total:
                writer = csv.DictWriter(archivo, fieldnames=list(fila), lineterminator="\n")
                writer.writeheader()
            writer.writerow(fila)
            total += 1
            if fila["estado"] != "completo" or fila["agente_final"] != "B":
                parciales += 1
    finally:
        if args.csv:
            archivo.close()
    print(f"{total-parciales} de {total} ensayos completos con relevo a B.", file=sys.stderr)
    return int(parciales > 0)


if __name__ == "__main__":
    raise SystemExit(main())
