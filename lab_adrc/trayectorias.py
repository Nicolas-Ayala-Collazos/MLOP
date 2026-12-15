"""Referencias de un eje en SI para el simulador y trajectory_msgs/JointTrajectory.

La interfaz usa grados o mm desde el centro de la viga. Los nodos de cada
tramo fijan posición, velocidad y aceleración en rad o m y segundos.
"""

from bisect import bisect_right
from dataclasses import dataclass
import hashlib
import json
from math import cos, degrees, isfinite, pi, sin
from typing import NamedTuple


EJES = {"brazo": "brazo_eje", "bola": "bola_desde_centro",
        "pendulo": "pendulo_base", "cubo": "cubo_arista"}
# La inclinación sostenida del cubo consume la reserva de momento de la rueda.
LIMITES = {"brazo": (-60., 60.), "bola": (-100., 100.),
           "pendulo": (-3., 3.), "cubo": (-3., 3.)}
AMPLITUDES = {"brazo": 12., "bola": 24., "pendulo": 1., "cubo": .5}
MAX_PUNTOS = 40


def escala(planta):
    return 1000. if planta == "bola" else degrees(1.)


class Referencia(NamedTuple):
    posicion: float
    velocidad: float
    aceleracion: float


@dataclass(frozen=True)
class Trayectoria:
    """Perfil completo, común a los dos agentes y a las dos leyes de control."""

    eje: str
    tiempos: tuple[float, ...]
    nodos: tuple[Referencia, ...]

    def huella(self):
        cuerpo = json.dumps([self.eje, self.tiempos, self.nodos],
                            separators=(",", ":"), allow_nan=False)
        return hashlib.sha256(cuerpo.encode()).hexdigest()

    def evaluar(self, t):
        """Interpolación quíntica de Hermite. El último punto se mantiene."""
        i = bisect_right(self.tiempos, t)-1
        if i < 0:
            return self.nodos[0]
        if i == len(self.nodos)-1 or t == self.tiempos[i]:
            return self.nodos[i]
        h = self.tiempos[i+1]-self.tiempos[i]
        u = (t-self.tiempos[i])/h
        p, v, a = self.nodos[i]
        q, w, b = self.nodos[i+1]
        c1, c2 = h*v, .5*h*h*a
        dp, dv, da = q-p-c1-c2, h*w-c1-2*c2, h*h*b-2*c2
        c3 = 10*dp-4*dv+.5*da
        c4 = -15*dp+7*dv-da
        c5 = 6*dp-3*dv+.5*da
        return Referencia(
            p+u*(c1+u*(c2+u*(c3+u*(c4+u*c5)))),
            (c1+u*(2*c2+u*(3*c3+u*(4*c4+u*5*c5))))/h,
            (2*c2+u*(6*c3+u*(12*c4+u*20*c5)))/(h*h))


def _numero(x, bajo, alto, nombre):
    if type(x) not in (float, int) or not bajo <= x <= alto or not isfinite(x):
        raise ValueError(f"{nombre} debe estar entre {bajo:g} y {alto:g}")
    return float(x)


def _onda(centro, amplitud, ciclos, duracion):
    # Ventana sen² para partir y terminar en reposo. Cada nodo lleva derivadas
    # analíticas. El mismo interpolador por tramos se usa en Python y por DDS.
    n = 16*ciclos
    k = 2*pi/duracion
    for i in range(n+1):
        t = round(duracion*i/n, 9)  # precisión del campo Duration de ROS 2
        if i in (0, n):
            yield t, Referencia(centro, 0., 0.)
            continue
        s = k*t
        f, g = sin(ciclos*s), cos(ciclos*s)
        ventana = .5*(1-cos(s))
        yield t, Referencia(
            centro+amplitud*ventana*f,
            amplitud*k*(.5*sin(s)*f+ventana*ciclos*g),
            amplitud*k*k*((.5*cos(s)-ventana*ciclos*ciclos)*f+sin(s)*ciclos*g))


def crear_trayectoria(planta, parametros, datos):
    """Convierte una petición validada en un perfil. Sin petición se regula a punto fijo."""
    if datos is None:
        return None
    if not isinstance(datos, dict):
        raise ValueError("La trayectoria debe ser un objeto")
    tipo = datos.get("tipo")
    limites = LIMITES[planta]
    factor = escala(planta)
    T = parametros["duracion"]
    h = parametros["paso_ms"]/1000
    if tipo == "onda" and set(datos) == {"tipo", "centro", "amplitud", "ciclos"}:
        c = _numero(datos["centro"], *limites, "Centro")
        a = _numero(datos["amplitud"], 0., min(c-limites[0], limites[1]-c), "Amplitud")
        ciclos = datos["ciclos"]
        if type(ciclos) is not int or not 1 <= ciclos <= 4 or a == 0:
            raise ValueError("La onda requiere amplitud positiva y de 1 a 4 ciclos enteros")
        pares = list(_onda(c/factor, a/factor, ciclos, T))
    elif tipo in ("rampa", "puntos") and set(datos) == {"tipo", "puntos"}:
        puntos = datos["puntos"]
        if not isinstance(puntos, list) or not 2 <= len(puntos) <= MAX_PUNTOS:
            raise ValueError(f"Usa de 2 a {MAX_PUNTOS} puntos [tiempo, posición]")
        if tipo == "rampa" and len(puntos) != 2:
            raise ValueError("La rampa requiere el inicio y el destino")
        pares = []
        for i, par in enumerate(puntos):
            if not isinstance(par, list) or len(par) != 2:
                raise ValueError("Cada punto requiere el tiempo y la posición")
            t = _numero(par[0], 0., T, f"Tiempo del punto {i+1} (s)")
            valor = _numero(par[1], *limites, f"Posición del punto {i+1}")
            if abs(t/h-round(t/h)) > 1e-7:
                raise ValueError("Los tiempos deben coincidir con el paso de control")
            t = round(t, 7)
            if (i == 0 and t != 0.) or (i and t <= pares[-1][0]):
                raise ValueError("Comienza en 0 s y usa tiempos estrictamente crecientes")
            pares.append((t, Referencia(valor/factor, 0., 0.)))
        if pares[-1][0] < T:
            pares.append((T, pares[-1][1]))
    else:
        raise ValueError("Usa una trayectoria de tipo puntos, rampa u onda con sus campos")
    return Trayectoria(EJES[planta], tuple(t for t, _ in pares), tuple(r for _, r in pares))


def ejemplos(planta):
    """Ejemplos a cuatro segundos, también disponibles en la interfaz."""
    base = 30. if planta == "brazo" else 0.
    a = AMPLITUDES[planta]
    return {
        "puntos": {"tipo": "puntos", "puntos": [[0., base], [1.2, base+a],
                                                [2.8, base-a], [4., base]]},
        "rampa": {"tipo": "rampa", "puntos": [[0., base], [2.5, base+a]]},
        "onda": {"tipo": "onda", "centro": base, "amplitud": a, "ciclos": 1},
    }
