"""Banco reproducible de una barra flexible que gira en un plano horizontal."""
import argparse
import csv
import json
from dataclasses import dataclass, replace
from math import atan2, cos, degrees, hypot, isfinite, radians, sin, sqrt
from pathlib import Path

import numpy as np

from .fem import Viga


@dataclass(frozen=True)
class Barra:
    largo_m: float = 0.60
    ei_nm2: float = 0.42
    densidad_lineal_kg_m: float = 0.28
    masa_punta_kg: float = 0.04
    inercia_base_kg_m2: float = 0.012
    amortiguamiento_base: float = 0.025
    razon_amortiguamiento: float = 0.025
    limite_nm: float = 0.75
    elementos: int = 8

    def __post_init__(self):
        for v in (self.largo_m, self.ei_nm2, self.densidad_lineal_kg_m,
                  self.inercia_base_kg_m2, self.limite_nm):
            if not isfinite(v) or v <= 0:
                raise ValueError("Longitud, EI, densidad, inercia y límite deben ser positivos.")
        for v in (self.masa_punta_kg, self.amortiguamiento_base, self.razon_amortiguamiento):
            if not isfinite(v) or v < 0:
                raise ValueError("Masa de punta y amortiguamientos deben ser no negativos.")
        if not isinstance(self.elementos, int) or not 2 <= self.elementos <= 32:
            raise ValueError("Usa entre 2 y 32 elementos.")


def planta(p):
    viga = Viga(p.largo_m, p.ei_nm2, p.densidad_lineal_kg_m, p.elementos, "voladizo")
    l, carga = p.largo_m, p.masa_punta_kg
    j = p.inercia_base_kg_m2 + p.densidad_lineal_kg_m*l**3/3 + carga*l*l
    acoplamiento = (p.densidad_lineal_kg_m
                    * sum(w*x*viga.en(x)[0] for x, w in viga.cuadratura()) + carga*l)
    m = viga.mm + carga
    k = viga.kk
    d = 2*p.razon_amortiguamiento*sqrt(m*k)
    M = np.array([[j, acoplamiento], [acoplamiento, m]])
    D = np.diag([p.amortiguamiento_base, d])
    K = np.diag([0., k])
    A = np.block([[np.zeros((2, 2)), np.eye(2)],
                  [-np.linalg.solve(M, K), -np.linalg.solve(M, D)]])
    B = np.r_[0., 0., np.linalg.solve(M, [1., 0.])]
    return M, D, K, A, B


def realimentacion(A, B, polos):
    """Asignación de polos por Ackermann; estado [ángulo, flexión, velocidades]."""
    n = len(B)
    co = np.column_stack([np.linalg.matrix_power(A, i) @ B for i in range(n)])
    if np.linalg.matrix_rank(co) < n:
        raise ValueError("El modo no es controlable desde el par de la base.")
    pol = sum(c*np.linalg.matrix_power(A, n-i) for i, c in enumerate(np.poly(polos)))
    return np.linalg.solve(co.T, np.eye(n)[-1]) @ pol


def referencia(t, objetivo, duracion):
    # Quíntica: velocidad y aceleración cero en los extremos del giro.
    s = min(1., max(0., t/duracion))
    return (objetivo*s**3*(10.-15.*s+6.*s*s),
            objetivo*30.*s*s*(1.-s)**2/duracion,
            objetivo*60.*s*(1.-s)*(1.-2.*s)/duracion**2)


def ensayo(p=Barra(), objetivo_deg=45., giro_s=1.5, reposo_s=2., paso_s=.002,
           *, carga_nominal_kg=None):
    valores = (objetivo_deg, giro_s, reposo_s, paso_s)
    if (not all(map(isfinite, valores)) or not 0 < abs(objetivo_deg) <= 90
            or min(giro_s, reposo_s, paso_s) <= 0
            or paso_s >= min(giro_s, reposo_s)/4 or (giro_s+reposo_s)/paso_s > 20000):
        raise ValueError("Usa un giro entre ±90°, tiempos positivos y un paso apropiado.")
    M, D, K, A, B = planta(p)
    j, k = M[0, 0], K[1, 1]
    wn = sqrt(k/(M[1, 1]-M[0, 1]**2/j))
    if paso_s*max(wn, 4.) > .15:
        raise ValueError("Reduce el paso para resolver el modo flexible.")
    # Regla de sintonía de la demo: dos polos de giro y un par flexible amortiguado.
    nominal = p if carga_nominal_kg is None else replace(p, masa_punta_kg=carga_nominal_kg)
    Mn, Dn, Kn, An, Bn = (M, D, K, A, B) if nominal == p else planta(nominal)
    jn = Mn[0, 0]
    wn_nominal = sqrt(Kn[1, 1]/(Mn[1, 1]-Mn[0, 1]**2/jn))
    ganancia = realimentacion(An, Bn, [-4., -5., wn_nominal*(-.30+.80j), wn_nominal*(-.30-.80j)])
    configuraciones = {"PD_base": np.array([jn*20., 0., jn*9., 0.]),
                       "realimentacion_modal": ganancia}
    objetivo = radians(objetivo_deg)
    n = round((giro_s+reposo_s)/paso_s)
    dt = (giro_s+reposo_s)/n
    salida = {}
    for nombre, g in configuraciones.items():
        x = np.zeros(4)
        filas = []
        saturadas = 0

        def mando(t, estado):
            ang, vel, acel = referencia(t, objetivo, giro_s)
            pedido = jn*acel + Dn[0, 0]*vel - g @ (estado-np.array([ang, 0., vel, 0.]))
            return float(np.clip(pedido, -p.limite_nm, p.limite_nm)), float(pedido)

        def dyn(t, estado):
            return A @ estado + B*mando(t, estado)[0]

        for i in range(n+1):
            t = i*dt
            r, _, _ = referencia(t, objetivo, giro_s)
            par, pedido = mando(t, x)
            saturadas += int(i < n and abs(pedido) > p.limite_nm)
            if not np.isfinite(x).all():
                raise ValueError("El ensayo salió del rango numérico del modelo.")
            theta, q, _, _ = x
            # Flexión tangencial girada con la base; ángulo polar de la punta.
            px = p.largo_m*cos(theta)-q*sin(theta)
            py = p.largo_m*sin(theta)+q*cos(theta)
            filas.append(dict(t_s=t, referencia_deg=degrees(r), base_deg=degrees(theta),
                              punta_deg=degrees(atan2(py, px)), flexion_mm=1000*q,
                              punta_x_m=px, punta_y_m=py,
                              error_punta_mm=1000*hypot(px-p.largo_m*cos(r), py-p.largo_m*sin(r)),
                              torque_nm=par))
            if i < n:
                a = dyn(t, x)
                b = dyn(t+dt/2, x+dt*a/2)
                c = dyn(t+dt/2, x+dt*b/2)
                d = dyn(t+dt, x+dt*c)
                x += dt*(a+2*b+2*c+d)/6
        en_giro = [f for f in filas if f["t_s"] <= giro_s]
        en_reposo = [f for f in filas if giro_s < f["t_s"] <= giro_s+min(1., reposo_s)]
        salida[nombre] = dict(
            rms_error_punta_en_giro_mm=sqrt(sum(f["error_punta_mm"]**2 for f in en_giro)/len(en_giro)),
            fuera_flexion_pequena=any(abs(f["flexion_mm"]) > 50*p.largo_m for f in filas),
            pico_flexion_despues_mm=max(abs(f["flexion_mm"]) for f in en_reposo),
            pico_torque_nm=max(abs(f["torque_nm"]) for f in filas),
            saturacion_pct=100*saturadas/n,
            polos=[[float(v.real), float(v.imag)] for v in np.linalg.eigvals(A-np.outer(B, g))],
            ganancias=g.tolist(), muestras=filas)
    return dict(version_esquema=1, planta="barra_flexible_rotacional_horizontal",
                dt_s=dt, objetivo_deg=objetivo_deg, giro_s=giro_s, reposo_s=reposo_s,
                masa_punta_kg=p.masa_punta_kg, masa_nominal_control_kg=nominal.masa_punta_kg,
                frecuencia_flexible_libre_hz=wn/(2*np.pi),
                M=M.tolist(), D=D.tolist(), K=K.tolist(), controles=salida)


def grafica_svg(datos):
    """Curvas exportables en un SVG autónomo, sin servidor ni dependencias extra."""
    series = datos["controles"]
    fin = datos["giro_s"] + datos["reposo_s"]
    colores = {"PD_base": "#9a3412", "realimentacion_modal": "#075985"}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="595" '
           'viewBox="0 0 800 595" role="img" aria-labelledby="titulo">',
           '<title id="titulo">Seguimiento de una barra flexible rotacional</title>',
           '<rect width="800" height="595" fill="white"/>',
           '<g font-family="system-ui,sans-serif" fill="#172554">',
           '<text x="45" y="32" font-size="22">Barra flexible rotacional · simulación</text>',
           '<text x="45" y="60" fill="#9a3412">PD de base</text>',
           '<text x="165" y="60" fill="#075985">Realimentación modal</text>',
           '<text x="380" y="60" fill="#475569">Referencia en gris · fin del giro en vertical</text>']
    for i, (campo, titulo) in enumerate((
            ("punta_deg", "Ángulo polar de la punta (°)"),
            ("flexion_mm", "Flexión tangencial de la punta (mm)"),
            ("torque_nm", "Par aplicado (N·m)"))):
        y0, h = 108+160*i, 105
        curvas = [(colores[n], [(f["t_s"], f[campo]) for f in c["muestras"]])
                  for n, c in series.items()]
        if i == 0:
            curvas.insert(0, ("#64748b", [(f["t_s"], f["referencia_deg"])
                                            for f in next(iter(series.values()))["muestras"]]))
        vs = [v for _, pares in curvas for _, v in pares]
        lo, hi = min(min(vs), 0.), max(max(vs), 0.)
        def xy(t, v):
            return 65+690*t/fin, y0+h-h*(v-lo)/max(hi-lo, 1e-12)
        x_corte, _ = xy(datos["giro_s"], 0)
        svg.extend([f'<text x="65" y="{y0-12}">{titulo}</text>',
                    f'<rect x="65" y="{y0}" width="690" height="{h}" fill="#f8fafc" stroke="#94a3b8"/>',
                    f'<path d="M{x_corte:.2f},{y0}v{h}" stroke="#64748b" stroke-dasharray="4 4"/>',
                    f'<text x="8" y="{y0+6}" font-size="12">{hi:.3g}</text>',
                    f'<text x="8" y="{y0+h}" font-size="12">{lo:.3g}</text>'])
        for color, pares in curvas:
            paso = max(1, len(pares)//800)
            pts = " ".join(f"{x:.2f},{y:.2f}" for x,y in map(lambda p: xy(*p), pares[::paso]+pares[-1:]))
            svg.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>')
        svg.append(f'<text x="65" y="{y0+h+18}" font-size="12">0 s</text>')
        svg.append(f'<text x="714" y="{y0+h+18}" font-size="12">{fin:g} s</text>')
    return "\n".join(svg+["</g></svg>"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--angulo", type=float, default=45., help="Giro en grados")
    cli.add_argument("--tiempo-giro", type=float, default=1.5, help="Tiempo del giro en segundos")
    cli.add_argument("--ei", type=float, default=.42, help="Rigidez a flexión EI en N·m²")
    cli.add_argument("--carga", type=float, default=.04, help="Masa en la punta, kg")
    cli.add_argument("--carga-nominal", type=float,
                     help="Masa de punta fija para sintonía y compensación, kg (por defecto: --carga)")
    cli.add_argument("--limite", type=float, default=.75, help="Límite de par, N·m")
    cli.add_argument("--paso-ms", type=float, default=2.,
                     help="Paso solicitado del integrador RK4 en milisegundos (por defecto: 2)")
    cli.add_argument("--csv", type=Path, help="Ruta de salida de la telemetría")
    cli.add_argument("--svg", type=Path, help="Ruta de salida de la gráfica")
    a = cli.parse_args()
    try:
        datos = ensayo(Barra(ei_nm2=a.ei, masa_punta_kg=a.carga, limite_nm=a.limite),
                       objetivo_deg=a.angulo, giro_s=a.tiempo_giro, paso_s=a.paso_ms/1000.,
                       carga_nominal_kg=a.carga_nominal)
    except ValueError as e:
        cli.error(str(e))
    if a.svg:
        a.svg.write_text(grafica_svg(datos), encoding="utf-8")
    filas = [(nombre, control.pop("muestras")) for nombre, control in datos["controles"].items()]
    if a.csv:
        with a.csv.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, ["control", *filas[0][1][0]])
            w.writeheader()
            for nombre, muestras in filas:
                w.writerows(dict(control=nombre, **m) for m in muestras)
    print(json.dumps(datos, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
