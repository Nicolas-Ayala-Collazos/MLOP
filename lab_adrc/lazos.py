"""Funciones de transferencia e incrementos locales del banco (unidades SI).

Ejecutar desde la raíz con «python -m lab_adrc.lazos». Las fórmulas son
continuas. Las trazas usan la linealización del paso muestreado de /banco.
"""
import argparse
import cmath
import json
from functools import lru_cache
from math import degrees, sin
from pathlib import Path

from .banco import PLANTAS, crear_planta, observar, validar
from .fem import mv, resolver
from .plantas_fem import rk4


class _Pol(tuple):
    """Coeficientes en potencias crecientes para operar con matrices pequeñas."""

    def __new__(cls, *coef):
        return super().__new__(cls, coef)

    def __add__(self, other):
        if not isinstance(other, _Pol):
            other = _Pol(other)
        out = [0.] * max(len(self), len(other))
        for seq in (self, other):
            for i, a in enumerate(seq):
                out[i] += a
        return _Pol(*out)

    __radd__ = __add__

    def __mul__(self, other):
        if not isinstance(other, _Pol):
            return _Pol(*(a*other for a in self))
        out = [0.] * (len(self)+len(other)-1)
        for i, a in enumerate(self):
            for j, b in enumerate(other):
                out[i+j] += a*b
        return _Pol(*out)

    __rmul__ = __mul__

    def __sub__(self, other):
        return self + other*(-1)

    def __call__(self, s):
        valor = 0.
        for a in reversed(self):
            valor = valor*s + a
        return valor

    def descendente(self):
        fin = len(self)
        while fin > 1 and self[fin-1] == 0:
            fin -= 1
        return list(reversed(self[:fin]))


def _det(matriz):
    if len(matriz) == 1:
        return matriz[0][0]
    return sum((-1)**j * a * _det([fila[:j]+fila[j+1:] for fila in matriz[1:]])
               for j, a in enumerate(matriz[0]))


def _curvatura_central(viga):
    # La pendiente de cada elemento de Hermite es cuadrática. La combinación
    # simétrica obtiene el promedio de las dos curvaturas en el nodo central.
    x, h = viga.largo/2, viga.h

    def diferencia(distancia):
        return viga.en(x+distancia)[1] - viga.en(x-distancia)[1]

    return (4*diferencia(h/2)-diferencia(h))/(2*h)


def _mecanica(tipo, m, p):
    """N, D de Y/U. Para la bola devuelve además el numerador de Alpha/U."""
    if tipo == "brazo":
        b = p["viscosidad"] + p["friccion"]/m.umbral_seco
        return _Pol(1), _Pol(p["resorte"]-m.g*sin(m.r), b, m.j), None
    if tipo == "cubo":
        b = p["viscosidad"] + p["friccion"]/m.velocidad_suavizado
        return _Pol(-1), _Pol(-m.g, b, m.j), None
    f = m._mecanica
    if tipo == "bola":
        # En el centro la pendiente modal es cero por simetría. La flecha
        # estática permanece en la rigidez tangente longitudinal.
        w = f.peso_bola
        kx = -w*f.inicial[2]*_curvatura_central(f.viga)
        dx = _Pol(kx, p["viscosidad2"]+p["friccion2"]/.01, f.me)
        da = _Pol(p["suspension"], p["viscosidad"]+p["friccion"]/.02, f.j)
        return _Pol(w), dx*da-w*w, dx
    z = []
    for i, fila in enumerate(f.M):
        seca = [p["friccion"]*(i == j == 0) + p["friccion2"]*f.bisagra[i]*f.bisagra[j]
                for j in range(4)]
        z.append([_Pol(f.KT[i][j], f.D[i][j]+seca[j]/f.umbral_seco, mij)
                  for j, mij in enumerate(fila)])
    return _det([fila[1:] for fila in z[1:]]), _det(z), None


def _control(tipo, m, p, adrc):
    """Devuelve X, R, H, Q para la orden exterior a=(R r - X y - H momento)/Q."""
    w, o = p["wc"], p["wo"]
    kp, kd, kh = m.ganancias(w) if tipo == "cubo" else (w*w, 2*w, 0.)
    # Realimentación directa y coeficientes de z1, z2 y z3, como en
    # Brazo.control, Flexible.control y Rotor.control.
    if tipo == "pendulo":
        directa, kz = _Pol(kp), (0., kd, float(adrc))
    elif tipo == "bola" or not adrc:
        gravedad = m.g/m.j if tipo == "cubo" else 0.
        directa, kz = _Pol(kp+gravedad, kd), (0., 0., float(adrc))
    else:
        directa, kz = _Pol(0), (kp, kd, 1.)
    if not any(kz):
        return directa, _Pol(kp), _Pol(kh), _Pol(m.b0)
    # (s+o)^3 Z = A Y + b0 B a, ESO continuo.
    l1, l2, l3 = 3*o, 3*o**2, o**3
    e = _Pol(l3, l2, l1, 1.)
    a = (_Pol(l3, l2, l1), _Pol(0, l3, l2), _Pol(0, 0, l3))
    b = (_Pol(0, 1), _Pol(0, l1, 1), _Pol(-l3))
    x = directa*e + sum(k*v for k, v in zip(kz, a))
    q = m.b0*(e + sum(k*v for k, v in zip(kz, b)))
    return x, kp*e, kh*e, q


def _lazo(tipo, m, p, planta, adrc):
    """Retorno abierto en el motor y cierres de referencia y carga."""
    n, d, n_alpha = planta
    x, r, h, q = _control(tipo, m, p, adrc)
    if tipo == "cubo":
        # Momento H = J s Y + U/s. El par externo y el motor tienen
        # signos opuestos en el cuerpo y distintos efectos sobre H.
        s = _Pol(0., 1.)
        ln = n*x*s + h*_Pol(d[0], d[1])
        ld = d*q*s
        nr, nd = n*r*s, q*s+h
    elif tipo == "bola":
        servo = m._mecanica
        k = servo.kp_interno
        interior = _Pol(k, servo.kd_interno)
        ln = k*x*n + interior*n_alpha*q
        ld = d*q
        nr, nd = k*r*n, n*q
    else:
        ln, ld = n*x, d*q
        nr, nd = n*r, n*q
    return {"L": (ln, ld), "Tr": (nr, ld+ln), "Td": (nd, ld+ln)}


def _nominal(tipo):
    # El cubo se linealiza en la vertical. La demo comienza a 2 grados.
    parametros = {"angulo_inicial": 0.} if tipo == "cubo" else {}
    _, _, p = validar({"planta": tipo, "parametros": parametros})
    return crear_planta(tipo, p), p


def funciones(tipo):
    """P=Y/U y, para cada lazo, L, Tr=Y/R y Td=Y/D. Pares (num, den) evaluables."""
    m, p = _nominal(tipo)
    planta = _mecanica(tipo, m, p)
    return {"P": planta[:2], "clasico": _lazo(tipo, m, p, planta, False),
            "adrc": _lazo(tipo, m, p, planta, True)}


def evaluar(par, s):
    """Evalúa un cociente en un punto regular del plano complejo."""
    num, den = par
    return num(s)/den(s)


def _tangente(m, x0):
    """Jacobiano de la derivada en el equilibrio por diferencias centradas.

    Se diferencia el campo de aceleraciones, no las diminutas variaciones
    de posición de un paso del integrador. Usa SI y un paso fijo por eje.
    """
    n = len(x0)
    h = 1.e-7
    columnas = []
    for j in range(n+2):
        delta = [h*(i == j) for i in range(n+2)]
        f1 = m.derivada([a+b for a, b in zip(x0, delta)], m.sesgo+delta[n], delta[n+1])
        f2 = m.derivada([a-b for a, b in zip(x0, delta)], m.sesgo-delta[n], -delta[n+1])
        columnas.append([(a-b)/(2*h) for a, b in zip(f1, f2)])
    return list(zip(*columnas))


def matrices_paso(tipo, modo):
    """Matrices A, B de ξ[k+1]=A ξ[k]+B d[k] alrededor de la pose nominal.

    Orden de ξ: incrementos de planta en el orden del JSON, luego los tres
    del ESO. En modo libre solo se conserva la planta. d es par externo.
    """
    if modo not in ("libre", "clasico", "adrc"):
        raise ValueError("Elige libre, clasico o adrc")
    m, p = _nominal(tipo)
    h = p["paso_ms"]/1000
    pasos = m.subpasos(h) if hasattr(m, "subpasos") else 1
    n = len(m.inicial)
    orden = n if modo == "libre" else n+3
    campo = _tangente(m, m.inicial)

    def avanzar(xi, d):
        x, z = xi[:n], xi[n:]
        u = 0.
        if z:
            # Usar los mismos sensores que en el banco. Las dos leyes son
            # afines cerca del equilibrio con los límites inactivos.
            pose = [a+b for a, b in zip(m.inicial, x)]
            est = [m.inicial[0]+z[0], z[1], z[2]]
            total = m.control(pose, est, p["wc"], m.b0, modo == "adrc")
            u = total-m.sesgo
            a = m.entrada_eso(pose, total) if hasattr(m, "entrada_eso") else u
            z = observar(z, x[0], a, m.b0, p["wo"], h)
        for _ in range(pasos):
            x = rk4(lambda _, q: mv(campo, q+[u, d]), 0., x, h/pasos)
        return x+z

    # Propagar una base de amplitud pequeña mantiene el servo sin recorte.
    paso = 1.e-4
    columnas = []
    for j in range(orden):
        xi = [paso*(i == j) for i in range(orden)]
        columnas.append([v/paso for v in avanzar(xi, 0.)])
    return list(zip(*columnas)), avanzar([0.]*orden, 1.)


def respuesta_discreta(tipo, modo, omega):
    """Y/D en ζ=exp(jωh) para el paso de control nominal. Resultado en SI."""
    a, b = matrices_paso(tipo, modo)
    h = validar({"planta": tipo})[2]["paso_ms"]/1000
    zeta = cmath.exp(1j*omega*h)
    sistema = [[(zeta if i == j else 0)-v for j, v in enumerate(fila)]
               for i, fila in enumerate(a)]
    return resolver(sistema, b)[0]


# Par de prueba en N·m, número de pasos y salto entre filas de la vista.
# Intervalos breves para observar la salida libre de las plantas inestables.
ENSAYOS = {"brazo": (.001, 1200, 5), "bola": (.0002, 1600, 8),
           "pendulo": (.0001, 500, 2), "cubo": (.00001, 250, 1)}


def _escalon(tipo, amplitud, duracion, salto):
    sistemas = [matrices_paso(tipo, modo) for modo in ("libre", "clasico", "adrc")]
    estados = [[0.]*len(b) for _, b in sistemas]
    escala = 1000. if tipo == "bola" else degrees(1.)
    h = validar({"planta": tipo})[2]["paso_ms"]/1000
    for i in range(duracion+1):
        if i % salto == 0:
            yield [round(i*h, 7), *(x[0]*escala for x in estados),
                   estados[2][-3]*escala, estados[2][-1]]
        for j, (a, b) in enumerate(sistemas):
            estados[j] = [v+g*amplitud for v, g in zip(mv(a, estados[j]), b)]


def _par(valor):
    return [valor.real, valor.imag]


def _punto(cocientes, omega):
    s = 1j*omega
    fila = {"omega": omega, "P": _par(evaluar(cocientes["P"], s))}
    for nombre in ("clasico", "adrc"):
        fila[nombre] = {k: _par(evaluar(par, s)) for k, par in cocientes[nombre].items()}
    return fila


def _ejemplo(tipo):
    m, p = _nominal(tipo)
    cocientes = funciones(tipo)
    num, den = cocientes["P"]
    amp, pasos, salto = ENSAYOS[tipo]
    frecuencias = [_punto(cocientes, p["wc"]*10**(i/30)) for i in range(-60, 61)]
    lazos = {modo: {k: {"num": n.descendente(), "den": d.descendente()}
                    for k, (n, d) in cocientes[modo].items()} for modo in ("clasico", "adrc")}
    return dict(nombre=PLANTAS[tipo][0], unidad=m.unidad, unidad_si="m" if tipo == "bola" else "rad",
                wc=p["wc"], wo=p["wo"], b0=m.b0, paso=p["paso_ms"]/1000, amplitud=amp,
                indice_wc=60, frecuencia=frecuencias, tiempo=list(_escalon(tipo, amp, pasos, salto)),
                planta={"num": num.descendente(), "den": den.descendente()}, lazos=lazos)


@lru_cache(maxsize=1)
def ejemplos():
    """Ejemplos fijos para la guía interactiva. Se reutilizan entre lecturas."""
    return {tipo: _ejemplo(tipo) for tipo in PLANTAS}


def _portatil():
    web = Path(__file__).with_name("web")
    html = (web/"lazos.html").read_text(encoding="utf-8")
    css = (web/"lazos.css").read_text(encoding="utf-8")
    js = (web/"lazos.js").read_text(encoding="utf-8")
    datos = json.dumps(ejemplos(), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    html = html.replace('<link rel="stylesheet" href="/lazos.css">', f"<style>{css}</style>")
    return html.replace('<script src="/lazos.js" defer></script>',
                        f"<script>window.MLOP_LAZOS={datos};\n"
                        f"window.addEventListener('DOMContentLoaded',()=>{{\n{js}\n}});</script>")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planta", choices=PLANTAS)
    parser.add_argument("--omega", type=float, help="Evaluar en jω, en rad/s. Se usa ωc por defecto.")
    parser.add_argument("--html", type=Path, help="Guardar la guía interactiva completa para uso sin conexión.")
    args = parser.parse_args()
    if args.omega is not None and not 0 < args.omega < float("inf"):
        parser.error("ω debe ser positiva y finita")
    if args.html:
        args.html.parent.mkdir(exist_ok=True, parents=True)
        args.html.write_text(_portatil(), encoding="utf-8")
    for tipo in [args.planta] if args.planta else PLANTAS:
        m, p = _nominal(tipo)
        w = args.omega or p["wc"]
        c = funciones(tipo)
        print(f"\n{PLANTAS[tipo][0]} · b0={m.b0:.8g} · ω={w:.8g} rad/s · SI")
        print("P(s) en potencias descendentes", *(pol.descendente() for pol in c["P"]))
        print(f"P(jω) = {evaluar(c['P'], 1j*w):.8g}")
        for modo in ("clasico", "adrc"):
            medidas = "  ".join(f"{k}={evaluar(v, 1j*w):.8g}" for k, v in c[modo].items())
            print(f"{modo:8} {medidas}  Td(muestreado)={respuesta_discreta(tipo, modo, w):.8g}")


if __name__ == "__main__":
    main()
