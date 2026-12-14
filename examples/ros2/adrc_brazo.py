"""Compare PD and linear ADRC on a synthetic joint; no hardware or ROS runtime."""

import argparse
import json
import math
from pathlib import Path

from movimiento import simular

DT = 0.002
T_FINAL = 8.0
T_RELEVO = 3.4       # Presentation timeline; event trace, not DDS latency.
T_PERTURBACION = 5.2
PERTURBACION = 1.2
B0 = 1.0
WC, WO = 5.0, 20.0
LIMITE = 4.0
PAUSA, META = 0.65, 1.05
ESCENARIOS = ("perdida_enlace", "sin_pose", "sin_ruta")


def permiso_relevo(eventos):
    """A B route is authorized only after an independent position confirmation."""
    confirmada = False
    for evento in eventos:
        accion = evento["accion"]
        if accion == "pose_reconciliada" and evento["emisor"] == "robot" and evento["receptor"] == "B":
            confirmada = evento.get("pose") == "cruce"
        elif accion == "ruta_propuesta" and evento["emisor"] == "B":
            ruta = evento.get("ruta", ())
            return confirmada and bool(ruta) and ruta[0] == "cruce" and ruta[-1] == "meta"
    return False


def interpolar(t, inicio, fin):
    s = min(1.0, max(0.0, (t-inicio)/(fin-inicio)))
    return s*s*(3-2*s)


def referencia(t, permiso):
    primera = PAUSA*interpolar(t, 0.25, 1.45)
    # The same local servo holds the authorized reference during the handoff.
    return primera + ((META-PAUSA)*interpolar(t, T_RELEVO, 4.35) if permiso else 0.0)


def experimento(compensar, permiso):
    q = v = z1 = z2 = z3 = 0.0
    mediciones = []
    for i in range(round(T_FINAL/DT)+1):
        t = i*DT
        objetivo = referencia(t, permiso)
        d = PERTURBACION if t >= T_PERTURBACION else 0.0
        # Both controllers share the same observer and PD gains. Only the
        # explicit compensation term differs. The simulated load is not observed.
        u = (WC**2*(objetivo-z1) - 2*WC*z2 - (z3 if compensar else 0.0))/B0
        u = max(-LIMITE, min(LIMITE, u))
        mediciones.append((t, objetivo, q, u, z3))
        e = q-z1
        z1, z2, z3 = (
            z1 + DT*(z2+3*WO*e),
            z2 + DT*(z3+B0*u+3*WO**2*e),
            z3 + DT*(WO**3*e),
        )
        q, v = q + DT*v, v + DT*(u-0.65*v+d)
    return mediciones


def resumen(serie):
    tras = [p for p in serie if p[0] >= T_PERTURBACION]
    errores = [abs(q-r) for _, r, q, _, _ in tras]
    return {
        "error_max_grados": math.degrees(max(errores)),
        "error_medio_grados": math.degrees(sum(errores)/len(errores)),
        "error_final_grados": math.degrees(errores[-1]),
        "perturbacion_total_estimada_final": serie[-1][-1],
    }


def svg(rutas, path):
    """Plot signed error near and after the simulated load step."""
    inicio, fin = 5.0, T_FINAL
    x0, y0, ancho, alto = 58, 66, 660, 230
    minimo, maximo = -1.25, 4.0

    def x(t):
        return x0 + (t-inicio)/(fin-inicio)*ancho

    def y(e):
        return y0 + (maximo-e)/(maximo-minimo)*alto

    lineas = ['<svg xmlns="http://www.w3.org/2000/svg" width="750" height="355" viewBox="0 0 750 355" role="img" aria-label="Error angular de PD y ADRC ante la misma perturbación simulada">',
              '<rect width="750" height="355" rx="16" fill="#101a2c"/>',
              '<g font-family="system-ui,sans-serif" fill="#f1f5ff">',
              '<text x="28" y="34" font-size="22" font-weight="bold">Cuánto se desvía el brazo tras aplicar una carga</text>',
              '<text x="34" y="55" font-size="13">Error angular (°)</text>']
    for e in (-1, 0, 1, 2, 3, 4):
        lineas.append(f'<path stroke="#344563" d="M{x0},{y(e):.1f} h{ancho}"/><text x="42" y="{y(e)+4:.1f}" text-anchor="end" font-size="12">{e}</text>')
    for t in (5, 6, 7, 8):
        lineas.append(f'<text x="{x(t):.1f}" y="{y0+alto+22}" text-anchor="middle" font-size="12">{t} s</text>')
    carga = x(T_PERTURBACION)
    lineas.append(f'<path stroke="#b7c3d6" stroke-dasharray="5 4" d="M{carga:.1f},{y0} v{alto}"/><text x="{carga+9:.1f}" y="{y0+15}" font-size="12">Carga aplicada</text>')
    for idx, ((nombre, puntos), color) in enumerate(zip(rutas.items(), ("#ffc07b", "#7bf1bc"))):
        pares = " ".join(f"{x(t):.1f},{y(math.degrees(q-r)):.1f}" for t,r,q,_,_ in puntos[::20] if t >= inicio)
        lineas.append(f'<polyline points="{pares}" fill="none" stroke="{color}" stroke-width="3"/><text x="{25+idx*210}" y="340" fill="{color}" font-size="14">{nombre}</text>')
    lineas.append('</g></svg>')
    path.write_text("\n".join(lineas)+"\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escenario", choices=ESCENARIOS, default="perdida_enlace")
    parser.add_argument("--svg", type=Path)
    args = parser.parse_args()
    mision = simular(args.escenario)
    autorizado = permiso_relevo(mision["eventos"])
    rutas = {"PD sin compensación": experimento(False, autorizado),
             "ADRC lineal": experimento(True, autorizado)}
    if args.svg:
        if not autorizado:
            parser.error("La gráfica documentada solo corresponde al escenario de relevo autorizado.")
        svg(rutas, args.svg)
    print(json.dumps({
        "escenario": args.escenario,
        "relevo_autorizado": autorizado,
        "referencia_final_rad": referencia(T_FINAL, autorizado),
        "metricas": {nombre: resumen(datos) for nombre, datos in rutas.items()},
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
