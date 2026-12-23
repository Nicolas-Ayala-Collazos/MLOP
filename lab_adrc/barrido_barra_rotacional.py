"""Compara tiempos de giro con carga desconocida en la barra flexible (simulación)."""
import argparse
import csv
import sys

from .barra_rotacional import Barra, ensayo


def barrido(tiempos=(1.5, 1.75, 2.0)):
    """Resumen por tiempo y control; siempre usa 80 g reales y 40 g nominales."""
    p = Barra(masa_punta_kg=.08, limite_nm=.75)
    filas = []
    for giro in tiempos:
        datos = ensayo(p, objetivo_deg=45., giro_s=giro, carga_nominal_kg=.04)
        umbral = 50*p.largo_m  # 5% de L, diagnóstico didáctico en mm
        for nombre, c in datos["controles"].items():
            muestras = c["muestras"]
            filas.append(dict(
                giro_s=giro, control=nombre, objetivo_deg=datos["objetivo_deg"],
                masa_real_kg=datos["masa_punta_kg"],
                masa_nominal_kg=datos["masa_nominal_control_kg"],
                limite_nm=p.limite_nm, dt_s=datos["dt_s"],
                reposo_s=datos["reposo_s"],
                muestras_en_giro=sum(f["t_s"] <= giro for f in muestras),
                rms_punta_en_giro_mm=c["rms_error_punta_en_giro_mm"],
                pico_flexion_total_mm=max(abs(f["flexion_mm"]) for f in muestras),
                umbral_flexion_mm=umbral,
                fuera_flexion_pequena=c["fuera_flexion_pequena"],
                saturacion_pct=c["saturacion_pct"],
            ))
    return filas


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tiempos", type=float, nargs="+", default=[1.5, 1.75, 2.0],
                     help="Duraciones en segundos (por defecto: 1.5 1.75 2.0)")
    args = cli.parse_args()
    try:
        filas = barrido(args.tiempos)
    except ValueError as e:
        cli.error(str(e))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(filas[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(filas)


if __name__ == "__main__":
    main()
