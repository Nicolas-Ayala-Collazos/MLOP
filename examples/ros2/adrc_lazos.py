"""Compare open loop, PD and ADRC under one identical simulated load."""
import argparse
import csv
import json
import math
from pathlib import Path

from adrc_brazo import Articulacion, DT

REFERENCIA = math.pi/3
CARGA = .30
INICIO_CARGA = .20
DURACION = 1.20
MODOS = ("Abierto", "PD", "ADRC")


def ejecutar(modo):
    if modo not in MODOS:
        raise ValueError(modo)
    junta = Articulacion(q=REFERENCIA, z1=REFERENCIA)
    datos = []
    for i in range(round(DURACION/DT)+1):
        t = i*DT
        d = CARGA if t >= INICIO_CARGA else 0.
        datos.append((t, math.degrees(junta.q-REFERENCIA)))
        if modo == "Abierto":
            # The same physical equation, without controller output or feedback.
            junta.paso_planta(0., d)
        else:
            junta.paso(REFERENCIA, d, compensar=modo == "ADRC")
    return datos


def metricas(datos):
    errores = [abs(error) for t, error in datos if t >= INICIO_CARGA]
    return dict(pico_grados=max(errores), error_final_grados=datos[-1][1])


def graficar(corridas, salida):
    maximo = math.ceil(max(v for puntos in corridas.values() for _,v in puntos))
    x0, y0, ancho, alto = 65, 66, 648, 225
    def x(t):
        return x0+t/DURACION*ancho
    def y(v):
        return y0+(maximo-v)/(maximo+.5)*alto
    lineas = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 750 355" width="750" height="355" role="img" aria-label="Desvío del mismo brazo a 60 grados en lazo abierto, PD y ADRC">',
        '<rect width="750" height="355" rx="16" fill="#101b2f"/>',
        '<g font-family="system-ui,sans-serif" fill="#f2f6ff">',
        '<text x="28" y="33" font-size="22" font-weight="bold">La misma carga, con y sin realimentación</text>',
        '<text x="31" y="56" font-size="13">Desvío respecto a 60°</text>']
    for v in range(0,maximo+1):
        lineas.append(f'<path stroke="#344765" d="M{x0},{y(v):.1f} h{ancho}"/><text x="51" y="{y(v)+4:.1f}" text-anchor="end" font-size="12">{v}°</text>')
    for i in range(7):
        t=i*.2
        lineas.append(f'<text x="{x(t):.1f}" y="316" text-anchor="middle" font-size="12">{t:.1f} s</text>')
    carga=x(INICIO_CARGA)
    lineas.append(f'<path stroke="#bacde1" stroke-dasharray="5 4" d="M{carga:.1f},{y0} v{alto}"/><text x="{carga+8:.1f}" y="83" font-size="12">Entra la carga</text>')
    for i,((nombre,datos),color) in enumerate(zip(corridas.items(),("#ffc678","#99caff","#6fe7b7"))):
        puntos=" ".join(f"{x(t):.1f},{y(v):.1f}" for t,v in datos[::4])
        lineas.append(f'<polyline points="{puntos}" fill="none" stroke="{color}" stroke-width="3"/><text x="{27+170*i}" y="340" fill="{color}" font-size="14">{nombre}</text>')
    lineas.append("</g></svg>")
    salida.write_text("\n".join(lineas)+"\n",encoding="utf-8")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",type=Path)
    p.add_argument("--svg",type=Path)
    a=p.parse_args()
    corridas={modo:ejecutar(modo) for modo in MODOS}
    if a.csv:
        with a.csv.open("w", encoding="utf-8", newline="") as f:
            w=csv.writer(f)
            w.writerow(("tiempo_s", "error_abierto_grados", "error_pd_grados", "error_adrc_grados"))
            for abierto,pd,adrc in zip(*corridas.values()):
                w.writerow((abierto[0],abierto[1],pd[1],adrc[1]))
    if a.svg:
        graficar(corridas,a.svg)
    print(json.dumps({modo:metricas(datos) for modo,datos in corridas.items()},indent=2))


if __name__ == "__main__":
    main()
