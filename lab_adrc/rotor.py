"""Cubo rígido sobre una arista con una rueda de reacción."""

import math


# Defecto, mínimo, máximo, incremento sugerido, etiqueta, unidad y grupo.
CAMPOS = {
    "masa": (0.36, 0.15, 0.8, 0.01, "Masa del cuerpo", "kg", "Cuerpo"),
    "lado": (0.10, 0.06, 0.18, 0.01, "Lado del cubo", "m", "Cuerpo"),
    "gravedad": (9.81, 0.0, 12.0, 0.01, "Gravedad", "m/s²", "Cuerpo"),
    "angulo_inicial": (2.0, -12.0, 12.0, 0.1, "Inclinación inicial", "°", "Cuerpo"),
    "inercia_rueda": (0.00008, 0.00003, 0.00025, 0.00001, "Inercia de la rueda", "kg·m²", "Articulaciones"),
    "velocidad_max": (260.0, 20.0, 500.0, 1.0, "Velocidad sin carga de la rueda", "rad/s", "Articulaciones"),
    "viscosidad": (0.001, 0.0, 0.008, 0.0001, "Viscosidad del pivote", "N·m·s/rad", "Articulaciones"),
    "friccion": (0.0002, 0.0, 0.01, 0.0001, "Fricción seca del pivote", "N·m", "Articulaciones"),
    "limite": (0.04, 0.005, 0.12, 0.001, "Par máximo del motor", "N·m", "Control"),
    "perturbacion": (0.025, -0.2, 0.2, 0.001, "Par del golpe", "N·m", "Ensayo"),
    "wc": (9.0, 2.0, 24.0, 0.5, "Control · ωc", "rad/s", "Control"),
    "wo": (140.0, 5.0, 200.0, 1.0, "Observador · ωo", "rad/s", "Control"),
}


class Rotor:
    columnas = ["angulo_rad", "vel_cubo_rad_s", "vel_rel_rueda_rad_s", "giro_rel_rueda_rad"]
    unidad = "°"
    sesgo = 0.0
    velocidad_suavizado = 0.05  # rad/s, transición continua de la fricción seca

    def __init__(self, p):
        self.p = p
        self.j = 2 * p["masa"] * p["lado"] ** 2 / 3
        self.jr = p["inercia_rueda"]
        self.g = p["masa"] * p["gravedad"] * p["lado"] / math.sqrt(2)
        self.b0 = -1 / self.j
        self.inicial = [math.radians(p["angulo_inicial"]), 0.0, 0.0, 0.0]
        self.extra = {
            "inercia_cuerpo_kgm2": self.j,
            "inercia_rueda_kgm2": self.jr,
            "brazo_gravitatorio_m": p["lado"] / math.sqrt(2),
            "velocidad_sin_carga_rad_s": p["velocidad_max"],
            "velocidad_suavizado_friccion_rad_s": self.velocidad_suavizado,
            "angulo_caida_deg": 45.0,
        }

    def medida(self, x):
        return x[0]

    def error(self, x):
        return math.degrees(self.medida(x))

    def ganancias(self, wc):
        # Sin rozamiento el diseño coloca dos polos en -wc y uno en -acople*wc.
        # Se descarga el momento inclinando el cubo para generar un par gravitatorio.
        # La realimentación de momento se desvanece cuando g tiende a cero.
        escala = self.j * wc ** 2 / 4
        cuadrado = self.g ** 2 + escala ** 2
        acople = self.g ** 2 / (2 * cuadrado)
        kh = wc ** 3 * self.g / (2 * cuadrado)
        kp = (1 + 2 * acople) * wc ** 2
        kd = (2 + acople) * wc
        return kp, kd, kh

    def control(self, x, z, wc, b0, adrc, referencia=None):
        theta, v, w, _ = x
        momento = (self.j + self.jr) * v + self.jr * w
        kp, kd, kh = self.ganancias(wc)
        if adrc:
            theta, v, perturbacion = z
        else:
            perturbacion = self.g * theta / self.j
            b0 = self.b0
        r, vr, ar = referencia or (0., 0., 0.)
        return (ar - kp * (theta-r) - kd * (v-vr) - kh * momento - perturbacion) / b0

    def limitar(self, x, pedido):
        w = x[2]
        maximo = self.p["limite"]
        if pedido * w > 0:
            maximo *= max(0.0, 1 - abs(w) / self.p["velocidad_max"])
        return max(-maximo, min(maximo, pedido))

    def par_pivote(self, v):
        return self.p["viscosidad"] * v + self.p["friccion"] * math.tanh(v / self.velocidad_suavizado)

    def derivada(self, x, u, d):
        theta, v, w, _ = x
        a = (self.g * math.sin(theta) - self.par_pivote(v) + d - u) / self.j
        return [v, a, u / self.jr - a, w]

    def energia(self, x):
        theta, v, w, _ = x
        return self.j * v ** 2 / 2 + self.jr * (v + w) ** 2 / 2 + self.g * math.cos(theta)

    def potencias(self, x, u, d):
        _, v, w, _ = x
        return d * v + u * w, self.par_pivote(v) * v

    def validez(self, x):
        if not all(math.isfinite(valor) for valor in x):
            return "estado_no_finito"
        if abs(x[0]) >= math.pi / 4:
            return "perdio_equilibrio"
        return None
