"""Articulación del banco. Los torques positivos elevan la punta en el plano XZ."""
from math import ceil, cos, degrees, radians, sin, tanh

from .modelo import G, L, M_BRAZO

# Defecto, mínimo, máximo, incremento sugerido, rótulo, unidad y grupo.
CAMPOS = {
    "gravedad": (G, 0, 15, .01, "Gravedad", "m/s²", "Cuerpo"),
    "masa": (M_BRAZO, .1, 1, .01, "Masa del brazo", "kg", "Cuerpo"),
    "longitud": (L, .15, .5, .01, "Longitud", "m", "Cuerpo"),
    "carga": (.12, 0, .5, .01, "Masa en punta", "kg", "Cuerpo"),
    "viscosidad": (.04, 0, .3, .005, "Viscosidad", "N·m·s/rad", "Articulaciones"),
    "friccion": (.012, 0, .2, .001, "Fricción seca", "N·m", "Articulaciones"),
    "resorte": (0, 0, 1, .01, "Rigidez torsional", "N·m/rad", "Articulaciones"),
    "limite": (1.5, .05, 6, .05, "Límite de par", "N·m", "Control"),
    "objetivo": (30, -60, 60, 1, "Consigna", "°", "Control"),
    "wc": (6, 1, 25, .5, "Control · ωc", "rad/s", "Control"),
    "wo": (24, 5, 100, 1, "Observador · ωo", "rad/s", "Control"),
    "perturbacion": (-.18, -1, 1, .01, "Par externo", "N·m", "Ensayo"),
    "fuerza_x": (0, -5, 5, .1, "Fuerza X en punta", "N", "Ensayo"),
    "fuerza_z": (0, -5, 5, .1, "Fuerza Z en punta", "N", "Ensayo"),
}


class Brazo:
    columnas = ["angulo_rad", "velocidad_rad_s"]
    unidad = "°"
    umbral_seco = .02

    def __init__(self, p):
        self.p = p
        self.l = p["longitud"]
        self.j = (p["masa"]/3 + p["carga"])*self.l**2
        self.g = p["gravedad"]*self.l*(p["masa"]/2 + p["carga"])
        self.r = radians(p["objetivo"])
        self.inicial = [self.r, 0.]
        self.b0 = 1/self.j
        self.sesgo = self.g*cos(self.r) + p["resorte"]*self.r
        self.extra = {"inercia_kgm2": self.j, "par_equilibrio_Nm": self.sesgo}
        self.cargar(False)

    def cargar(self, activa):
        self.fx = self.p["fuerza_x"] if activa else 0.
        self.fz = self.p["fuerza_z"] if activa else 0.

    def par_punta(self, q):
        return self.l*(self.fz*cos(q) - self.fx*sin(q))

    def rozamiento(self, v):
        return self.p["viscosidad"]*v + self.p["friccion"]*tanh(v/self.umbral_seco)

    def subpasos(self, h):
        # Cerca de cero, la fricción regularizada aporta la pendiente máxima.
        amortiguamiento = self.p["viscosidad"] + self.p["friccion"]/self.umbral_seco
        return max(1, ceil(h*amortiguamiento/(1.8*self.j)))

    def medida(self, x):
        return x[0]

    def error(self, x):
        return degrees(x[0]-self.r)

    def control(self, x, z, wc, b0, adrc, referencia=None):
        q, v, f = z if adrc else (*x, 0.)
        r, vr, ar = referencia or (self.r, 0., 0.)
        return self.sesgo + (ar + wc*wc*(r-q) - 2*wc*(v-vr) - f)/b0

    def derivada(self, x, u, d):
        q, v = x
        tau = u + d + self.par_punta(q) - self.g*cos(q) - self.p["resorte"]*q
        return [v, (tau - self.rozamiento(v))/self.j]

    def energia(self, x):
        q, v = x
        return .5*self.j*v*v + self.g*sin(q) + .5*self.p["resorte"]*q*q

    def potencias(self, x, u, d):
        q, v = x
        return (u+d+self.par_punta(q))*v, self.rozamiento(v)*v

    def validez(self, x):
        if abs(x[0]) >= radians(90):
            return "limite_articular"
        return None
