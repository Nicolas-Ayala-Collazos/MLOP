"""Convergencia FEM y reducción modal de un voladizo con masa puntual."""
import argparse
import csv
import json
from math import cos, cosh, isfinite, pi, sin, sinh, sqrt
from pathlib import Path

import numpy as np

from .fem import Viga


def residual_continuo(beta, mu):
    """Ecuación característica adimensional con masa puntual traslacional."""
    return (1 + cos(beta)*cosh(beta)
            + mu*beta*(cos(beta)*sinh(beta)-sin(beta)*cosh(beta)))


def beta_fundamental(mu):
    """Primera raíz por bisección, independiente de las matrices FEM.

    Para mu >= 0 ocurre entre 0 y 2 (antes de la primera raíz sin carga).
    Se emplea en el rango de masas del banco, no para cargas extremas.
    """
    if not isfinite(mu) or mu < 0:
        raise ValueError("La razón de masa debe ser finita y no negativa.")
    lo, hi = 0., 2.
    for _ in range(55):
        mid = (lo+hi)/2
        if residual_continuo(mid, mu) > 0:
            lo = mid
        else:
            hi = mid
    return (lo+hi)/2


def modos_generalizados(K, M):
    """K Phi = M Phi Lambda, con columnas ortonormales en M."""
    L = np.linalg.cholesky(M)
    T = np.linalg.solve(L, K)
    H = np.linalg.solve(L, T.T).T
    valores, vectores = np.linalg.eigh((H + H.T) / 2)
    return valores, np.linalg.solve(L.T, vectores)


def primer_modo(K, M, punta):
    """Primer modo por transformación simétrica de Cholesky."""
    valores, vectores = modos_generalizados(K, M)
    lam = float(valores[0])
    if lam <= 0:
        raise ValueError("El primer modo no tiene rigidez positiva.")
    phi = vectores[:, 0].copy()
    phi /= phi[punta]
    a, b = K @ phi, lam * M @ phi
    residuo = np.linalg.norm(a-b) / (np.linalg.norm(a)+np.linalg.norm(b))
    return sqrt(lam)/(2*pi), phi, float(residuo)


def frecuencia_dos_modos(K, M_cargada, base):
    """Rayleigh–Ritz: conserva dos modos sin carga y proyecta la masa cargada."""
    Kr = base.T @ K @ base
    Mr = base.T @ M_cargada @ base
    valores, _ = modos_generalizados(Kr, Mr)
    return sqrt(float(valores[0]))/(2*pi)


def ensayo():
    # Geometría y material ilustrativos; no identificados experimentalmente.
    largo, ancho, espesor, E, densidad, fuerza = .60, .025, .003, 70e9, 2700., .10
    area = ancho*espesor
    I = ancho*espesor**3/12
    EI, rho = E*I, densidad*area
    referencias = {}
    for carga in (0., .04, .08):
        mu = carga/(rho*largo)
        beta = beta_fundamental(mu)
        referencias[carga] = dict(masa_punta_kg=carga, razon_masa=mu, beta=beta,
            frecuencia_analitica_hz=beta**2/(2*pi*largo**2)*sqrt(EI/rho),
            residuo_caracteristico=abs(residual_continuo(beta, mu)))
    hz_analitica = referencias[0.]["frecuencia_analitica_hz"]
    flecha_analitica = fuerza*largo**3/(3*EI)
    filas, modos = [], []
    for n in (2, 4, 8, 16):
        v = Viga(largo, EI, rho, n, "empotrada")
        idx = v.libres
        K = np.array(v.K)[np.ix_(idx, idx)]
        M = np.array(v.M)[np.ix_(idx, idx)]
        _, base_sin_carga = modos_generalizados(K, M)
        dos_modos = base_sin_carga[:, :2]
        punta = idx.index(2*n)
        F = np.zeros(len(idx))
        F[punta] = fuerza
        flecha = float(np.linalg.solve(K, F)[punta])
        for carga in (0., .04, .08):
            Mc = M.copy()
            Mc[punta, punta] += carga  # masa traslacional puntual, sin inercia de giro
            hz, phi, residuo = primer_modo(K, Mc, punta)
            hz_reducida = sqrt(v.kk/(v.mm+carga))/(2*pi)
            hz_dos = frecuencia_dos_modos(K, Mc, dos_modos)
            filas.append(dict(elementos=n, masa_punta_kg=carga,
                frecuencia_fem_hz=hz, frecuencia_un_modo_hz=hz_reducida,
                error_un_modo_pct=100*(hz_reducida/hz-1),
                residuo_relativo=residuo, flecha_estatica_mm=1000*flecha,
                error_flecha_pct=100*(flecha/flecha_analitica-1),
                error_analitico_sin_carga_pct=100*(hz/hz_analitica-1) if carga == 0 else None,
                frecuencia_analitica_hz=referencias[carga]["frecuencia_analitica_hz"],
                error_fem_analitico_pct=100*(hz/referencias[carga]["frecuencia_analitica_hz"]-1),
                frecuencia_dos_modos_hz=hz_dos,
                error_dos_modos_pct=100*(hz_dos/hz-1)))
            # Los nodos de la malla fina conservan desplazamiento y pendiente.
            if n == 16:
                z = np.zeros(2*(n+1))
                z[idx] = phi
                for i in range(n+1):
                    modos.append(dict(masa_punta_kg=carga, x_m=largo*i/n,
                        phi_desplazamiento=float(z[2*i]), phi_pendiente_por_m=float(z[2*i+1])))
    return dict(version_esquema=3,
        geometria=dict(largo_m=largo, ancho_m=ancho, espesor_m=espesor),
        material=dict(E_Pa=E, densidad_kg_m3=densidad, EI_N_m2=EI, masa_lineal_kg_m=rho),
        referencia=dict(fuerza_N=fuerza, frecuencia_sin_carga_hz=hz_analitica,
                        flecha_estatica_mm=1000*flecha_analitica,
                        continuo_por_carga=list(referencias.values())),
        supuestos="Voladizo lineal Euler-Bernoulli, raíz fija, sin gravedad ni amortiguamiento; carga puntual sin inercia rotacional.",
        resultados=filas, modos=modos)


def escribir_csv(ruta, filas):
    with Path(ruta).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def grafica_svg(r):
    """Comparación de frecuencias y modos con malla fina (SVG autónomo)."""
    filas = [f for f in r["resultados"] if f["elementos"] == 16]
    colores = ("#0369a1", "#b45309", "#047857")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 610" width="800" height="610" role="img" aria-labelledby="titulo">',
           '<title id="titulo">Voladizo con masa en punta: frecuencia y modo</title>',
           '<rect width="800" height="610" fill="white"/>',
           '<g font-family="system-ui,sans-serif" fill="#172554">',
           '<text x="48" y="31" font-size="22">Voladizo sintético · malla de 16 elementos</text>',
           '<text x="48" y="61">Frecuencia fundamental (Hz)</text>',
           '<text x="395" y="61" fill="#0369a1">FEM</text>',
           '<text x="475" y="61" fill="#b45309">Un modo</text>',
           '<text x="590" y="61" fill="#047857">Dos modos</text>',
           '<rect x="85" y="95" width="660" height="190" fill="#f8fafc" stroke="#94a3b8"/>']
    for hz in (0, 2, 4, 6, 8):
        y = 285 - 190*hz/8
        svg.append(f'<text x="46" y="{y+4:.2f}" font-size="13">{hz}</text>')
        svg.append(f'<path d="M85,{y:.2f}h660" stroke="#cbd5e1"/>')
    for i, f in enumerate(filas):
        x = 170 + 215*i
        for campo, color, dx in (("frecuencia_fem_hz", colores[0], -66),
                                 ("frecuencia_un_modo_hz", colores[1], -21),
                                 ("frecuencia_dos_modos_hz", colores[2], 24)):
            hz = f[campo]
            alto = 190*hz/8
            svg.append(f'<rect x="{x+dx}" y="{285-alto:.2f}" width="42" height="{alto:.2f}" fill="{color}"/>')
            svg.append(f'<text x="{x+dx+21}" y="{280-alto:.2f}" font-size="12" text-anchor="middle">{hz:.3f}</text>')
        svg.append(f'<text x="{x}" y="309" text-anchor="middle">{1000*f["masa_punta_kg"]:.0f} g</text>')
    svg.extend(['<text x="48" y="362">Forma modal normalizada: φ(L) = 1</text>',
                '<rect x="85" y="397" width="660" height="155" fill="#f8fafc" stroke="#94a3b8"/>'])
    for y, label in ((397, "1"), (474.5, "0,5"), (552, "0")):
        svg.append(f'<text x="46" y="{y+4}" font-size="13">{label}</text>')
        svg.append(f'<path d="M85,{y}h660" stroke="#cbd5e1"/>')
    for i, f in enumerate(filas):
        carga = f["masa_punta_kg"]
        nodos = [n for n in r["modos"] if n["masa_punta_kg"] == carga]
        pts = " ".join(f'{85+660*n["x_m"]/.6:.2f},{552-155*n["phi_desplazamiento"]:.2f}' for n in nodos)
        trazo = ("", ' stroke-dasharray="8 4"', ' stroke-dasharray="2 4"')[i]
        svg.append(f'<polyline points="{pts}" fill="none" stroke="{colores[i]}" stroke-width="2.5"{trazo}/>')
        x = 405 + 105*i
        svg.append(f'<path d="M{x},358h25" stroke="{colores[i]}" stroke-width="2.5"{trazo}/>')
        svg.append(f'<text x="{x+30}" y="362" font-size="13">{1000*carga:.0f} g</text>')
    svg.extend(['<text x="85" y="574">0 m · raíz fija</text>',
                '<text x="745" y="574" text-anchor="end">0,60 m · punta</text>',
                '<text x="48" y="600" font-size="12" fill="#475569">Sin gravedad ni amortiguamiento; amplitud modal no es deformación real.</text>'])
    return "\n".join(svg + ["</g></svg>"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", help="Tabla de convergencia (12 combinaciones)")
    p.add_argument("--modos", help="Modos normalizados de la malla de 16 elementos")
    p.add_argument("--svg", help="Gráfica autónoma de la malla fina")
    args = p.parse_args()
    r = ensayo()
    if args.csv:
        escribir_csv(args.csv, r["resultados"])
    if args.modos:
        escribir_csv(args.modos, r["modos"])
    if args.svg:
        Path(args.svg).write_text(grafica_svg(r), encoding="utf-8")
    print(json.dumps(r, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
