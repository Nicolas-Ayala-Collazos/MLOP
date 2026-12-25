"""Compara tiempos de giro con carga desconocida en la barra flexible (simulación)."""
import argparse
import csv
import sys
from math import ceil
from pathlib import Path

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


def grafica_svg(filas):
    """Dibuja dos paneles con los mismos valores del resumen, sin dependencias gráficas."""
    tiempos = sorted({f["giro_s"] for f in filas})
    controles = (("PD_base", "#b45309", "PD de base"),
                 ("realimentacion_modal", "#0369a1", "Control modal"))
    rango = tiempos[-1] - tiempos[0]
    x_min = tiempos[0] - (rango * .08 if rango else .1)
    x_max = tiempos[-1] + (rango * .08 if rango else .1)
    izquierda, derecha, alto = 76, 724, 160

    def x(t):
        return izquierda + (derecha - izquierda)*(t - x_min)/(x_max - x_min)

    partes = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" '
              'viewBox="0 0 800 600" role="img" aria-labelledby="titulo descripcion">',
              '<title id="titulo">Carga desconocida: duración del giro</title>',
              '<desc id="descripcion">Error RMS de punta durante el giro y pico absoluto '
              'de flexión durante giro más reposo. Puntos de simulación, no límites físicos.</desc>',
              '<rect width="800" height="600" fill="#fff"/>',
              '<g font-family="sans-serif" fill="#172033">',
              '<text x="36" y="32" font-size="22" font-weight="bold">Carga desconocida · duración del giro</text>',
              '<text x="36" y="56" font-size="13">80 g simulados / 40 g nominales · 45° · límite 0,75 N·m</text>']
    for i, (_, color, etiqueta) in enumerate(controles):
        lx = 36 + 215*i
        partes.append(f'<line x1="{lx}" y1="79" x2="{lx+22}" y2="79" stroke="{color}" stroke-width="3"/>')
        partes.append(f'<circle cx="{lx+11}" cy="79" r="4" fill="{color}"/>')
        partes.append(f'<text x="{lx+29}" y="84" font-size="13">{etiqueta}</text>')

    paneles = (("rms_punta_en_giro_mm", "A · RMS de punta durante el giro [mm]", 125),
               ("pico_flexion_total_mm", "B · Pico de flexión (giro + reposo) [mm]", 365))
    for campo, titulo, top in paneles:
        umbral = filas[0]["umbral_flexion_mm"] if campo.startswith("pico_") else 0
        maximo = max(umbral, *(f[campo] for f in filas))
        techo = max(5., 5*ceil(maximo*1.12/5))

        def y(v):
            return top + alto*(1-v/techo)

        partes.append(f'<text x="36" y="{top-15}" font-size="15" font-weight="bold">{titulo}</text>')
        for j in range(5):
            valor = techo*j/4
            yy = y(valor)
            partes.append(f'<line x1="{izquierda}" x2="{derecha}" y1="{yy:.3f}" y2="{yy:.3f}" stroke="#dbe2ea"/>')
            partes.append(f'<text x="{izquierda-10}" y="{yy+4:.3f}" text-anchor="end" font-size="12">{valor:g}</text>')
        # Ticks uniformly positioned on a numerical x-axis, including for custom duration lists.
        marcas = tiempos if len(tiempos) <= 7 else [tiempos[0]+rango*i/4 for i in range(5)]
        for t in marcas:
            partes.append(f'<text x="{x(t):.3f}" y="{top+alto+19}" text-anchor="middle" font-size="12">{t:g}</text>')
        partes.append(f'<text x="400" y="{top+alto+39}" text-anchor="middle" font-size="12">Duración del giro [s]</text>')
        if umbral:
            yy = y(umbral)
            partes.append(f'<line x1="{izquierda}" x2="{derecha}" y1="{yy:.3f}" y2="{yy:.3f}" stroke="#64748b" stroke-dasharray="6 5"/>')
            partes.append(f'<text x="{derecha}" y="{yy-5:.3f}" text-anchor="end" font-size="11">Aviso didáctico: {umbral:g} mm</text>')
        for control, color, etiqueta in controles:
            serie = sorted((f for f in filas if f["control"] == control), key=lambda f: f["giro_s"])
            pts = " ".join(f'{x(f["giro_s"]):.3f},{y(f[campo]):.3f}' for f in serie)
            partes.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5"/>')
            for f in serie:
                t, v = f["giro_s"], f[campo]
                partes.append(f'<circle data-metrica="{campo}" data-control="{control}" data-giro-s="{t:g}" '
                              f'data-valor-mm="{v}" cx="{x(t):.3f}" cy="{y(v):.3f}" r="4.5" fill="{color}">'
                              f'<title>{etiqueta}, {t:g} s: {v:.2f} mm</title></circle>')
    partes.append('<text x="36" y="585" font-size="12">Simulación reducida; el aviso de 30 mm no es un límite de seguridad.</text>')
    return "\n".join(partes + ["</g></svg>"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tiempos", type=float, nargs="+", default=[1.5, 1.75, 2.0],
                     help="Duraciones en segundos (por defecto: 1.5 1.75 2.0)")
    cli.add_argument("--svg", type=Path, help="Ruta de salida de la gráfica")
    args = cli.parse_args()
    try:
        filas = barrido(args.tiempos)
    except ValueError as e:
        cli.error(str(e))
    if args.svg:
        args.svg.write_text(grafica_svg(filas), encoding="utf-8")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(filas[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(filas)


if __name__ == "__main__":
    main()
