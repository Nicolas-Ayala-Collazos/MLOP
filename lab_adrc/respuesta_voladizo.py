"""Receptancia de punta del voladizo fijo: FEM frente a bases reducidas."""
import argparse
import json
from math import pi
from pathlib import Path

import numpy as np

from .benchmark_voladizo import modos_generalizados, escribir_csv
from .fem import Viga


def ensayo():
    # Misma geometría sintética que el banco de convergencia.
    v = Viga(.60, 3.9375, .2025, 16, "empotrada")
    idx = v.libres
    K = np.array(v.K)[np.ix_(idx, idx)]
    M = np.array(v.M)[np.ix_(idx, idx)]
    punta = idx.index(32)
    e = np.eye(len(idx))[:, punta]
    _, base = modos_generalizados(K, M)
    hz = np.linspace(0., 10., 401)
    w = 2*pi*hz
    resultados, resumen = [], []
    for carga in (0., .04, .08):
        Mc = M + carga*np.outer(e, e)
        lam, phi = modos_generalizados(K, Mc)
        # Rayleigh: 2 % de amortiguamiento en los dos primeros modos cargados.
        w1, w2 = np.sqrt(lam[:2])
        zeta = .02
        alpha = 2*zeta*w1*w2/(w1+w2)
        beta = 2*zeta/(w1+w2)
        C = alpha*Mc + beta*K
        def receptancia(B):
            Kr, Mr, Cr = (B.T @ a @ B for a in (K, Mc, C))
            er = B.T @ e
            return np.array([er @ np.linalg.solve(Kr-s*s*Mr+1j*s*Cr, er) for s in w])
        H = receptancia(np.eye(len(idx)))
        H1, H2 = (receptancia(base[:, :n]) for n in (1, 2))
        # Comprobación independiente mediante superposición de todos los modos FEM.
        Hmodal = ((e @ phi)**2 / (lam[None, :] - w[:, None]**2
                   + 1j*w[:, None]*(alpha+beta*lam[None, :]))).sum(axis=1)
        def error(a):
            return float(100*np.linalg.norm(a-H)/np.linalg.norm(H))
        resumen.append(dict(masa_punta_kg=carga, alpha_por_s=float(alpha), beta_s=float(beta),
            modos_cargados_hz=[float(w1/(2*pi)), float(w2/(2*pi))],
            error_complejo_un_modo_pct=error(H1), error_complejo_dos_modos_pct=error(H2),
            error_superposicion_pct=error(Hmodal), receptancia_estatica_mm_N=float(1000*H[0].real)))
        for f, a, b, c in zip(hz, H, H1, H2):
            fila = dict(masa_punta_kg=carga, frecuencia_hz=float(f))
            for nombre, h in (("fem", a), ("un_modo", b), ("dos_modos", c)):
                fila[f"{nombre}_real_mm_N"] = float(1000*h.real)
                fila[f"{nombre}_imag_mm_N"] = float(1000*h.imag)
                fila[f"{nombre}_magnitud_mm_N"] = float(1000*abs(h))
            resultados.append(fila)
    return dict(version_esquema=1, supuestos="Voladizo fijo, lineal, 16 elementos; fuerza transversal de punta; Rayleigh sintético, 2 % en los dos primeros modos cargados; sin gravedad.",
                resumen=resumen, resultados=resultados)


def grafica_svg(r):
    """Magnitud de la receptancia para 80 g, sin exageración geométrica."""
    filas = [f for f in r["resultados"] if f["masa_punta_kg"] == .08]
    campos = ("fem", "un_modo", "dos_modos")
    ymax = max(f[c+"_magnitud_mm_N"] for f in filas for c in campos)
    paso = 100
    limite = paso * int(np.ceil(ymax/paso))
    x0, y0, ancho, alto = 78, 370, 680, 268
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 650" width="800" height="650" role="img" aria-labelledby="titulo">',
         '<title id="titulo">Receptancia del voladizo fijo con 80 g en punta</title>',
         '<rect width="800" height="445" fill="white"/>',
         '<g font-family="system-ui,sans-serif" fill="#172554">',
         '<text x="35" y="32" font-size="21">Respuesta a fuerza armónica · 80 g en punta</text>',
         '<text x="35" y="59" font-size="14">Magnitud |desplazamiento / fuerza| (mm/N) · ζ = 2 % sintético</text>',
         f'<rect x="{x0}" y="{y0-alto}" width="{ancho}" height="{alto}" fill="#f8fafc" stroke="#94a3b8"/>']
    for val in range(0, limite+1, paso):
        y = y0-alto*val/limite
        s.extend([f'<path d="M{x0},{y:.2f}h{ancho}" stroke="#dbe3eb"/>',
                  f'<text x="{x0-8}" y="{y+4:.2f}" font-size="12" text-anchor="end">{val}</text>'])
    for f in range(0, 11, 2):
        x = x0+ancho*f/10
        s.append(f'<text x="{x}" y="390" text-anchor="middle" font-size="12">{f}</text>')
    for i, (campo, color, etiqueta, trazo) in enumerate(zip(campos, ("#0369a1", "#b45309", "#047857"), ("FEM", "1 modo", "2 modos"), ("", "8 4", "2 4"))):
        pts = " ".join(f'{x0+ancho*f["frecuencia_hz"]/10:.2f},{y0-alto*f[campo+"_magnitud_mm_N"]/limite:.2f}' for f in filas)
        s.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{trazo or "none"}"/>')
        x = 365+125*i
        s.extend([f'<path d="M{x},81h26" stroke="{color}" stroke-width="2" stroke-dasharray="{trazo or "none"}"/>',
                  f'<text x="{x+32}" y="85" font-size="13">{etiqueta}</text>'])
    # El error complejo distingue las curvas incluso cuando sus magnitudes se solapan.
    def error_complejo(f, campo):
        return abs(complex(f[campo+"_real_mm_N"]-f["fem_real_mm_N"],
                           f[campo+"_imag_mm_N"]-f["fem_imag_mm_N"]))
    ymax_error = max(error_complejo(f, c) for f in filas for c in campos[1:])
    paso_error = 50
    lim_error = paso_error * int(np.ceil(ymax_error/paso_error))
    y0, alto = 582, 148
    s.extend(['<text x="35" y="419" font-size="14">Error complejo |Hr − H| (mm/N)</text>',
              f'<rect x="{x0}" y="{y0-alto}" width="{ancho}" height="{alto}" fill="#f8fafc" stroke="#94a3b8"/>'])
    for val in range(0, lim_error+1, paso_error):
        y = y0-alto*val/lim_error
        s.extend([f'<path d="M{x0},{y:.2f}h{ancho}" stroke="#dbe3eb"/>',
                  f'<text x="{x0-8}" y="{y+4:.2f}" font-size="12" text-anchor="end">{val}</text>'])
    for i, campo in enumerate(campos[1:]):
        pts = " ".join(f'{x0+ancho*f["frecuencia_hz"]/10:.2f},{y0-alto*error_complejo(f,campo)/lim_error:.2f}' for f in filas)
        color, trazo = (("#b45309", "8 4"), ("#047857", "2 4"))[i]
        s.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{trazo}"/>')
    for f in range(0, 11, 2):
        x = x0+ancho*f/10
        s.append(f'<text x="{x}" y="602" text-anchor="middle" font-size="12">{f}</text>')
    s.extend(['<text x="418" y="624" text-anchor="middle" font-size="13">Frecuencia (Hz)</text>',
              '<text x="35" y="644" font-size="12" fill="#475569">Simulación lineal de la planta fija; sin controlador ni hardware.</text>', '</g></svg>'])
    return "\n".join(s)+"\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", help="Receptancia compleja y magnitud en mm/N")
    p.add_argument("--svg", help="Magnitud para 80 g")
    a = p.parse_args()
    r = ensayo()
    if a.csv:
        escribir_csv(a.csv, r["resultados"])
    if a.svg:
        Path(a.svg).write_text(grafica_svg(r), encoding="utf-8")
    print(json.dumps(r, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
