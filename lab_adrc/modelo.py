"""Banco didáctico de una articulación rígida. Todo en SI, sin hardware ni ROS."""
import math
from dataclasses import dataclass, fields

DT = 0.002
G = 9.81
M_BRAZO, L = 0.30, 0.25  # kg, m; varilla uniforme, datos sintéticos


@dataclass(frozen=True)
class Parametros:
    carga: float = 0.12
    viscosidad: float = 0.04
    gravedad: float = G
    objetivo: float = 30
    perturbacion: float = -0.18
    instante: float = 2.0
    duracion: float = 6.0
    limite: float = 1.5
    wc: float = 5.0
    wo: float = 20.0
    escala_b0: float = 1.0

    @classmethod
    def validar(cls, datos):
        if not isinstance(datos, dict):
            raise ValueError("Se esperaba un objeto JSON")
        valores = {f.name: f.default for f in fields(cls)}
        if datos.keys() - valores.keys():
            raise ValueError("Hay parámetros desconocidos")
        for nombre, valor in datos.items():
            bajo, alto = RANGOS[nombre]
            if type(valor) not in (int, float) or not bajo <= valor <= alto:
                raise ValueError(f"{nombre}: se requiere un número entre {bajo} y {alto}")
            valores[nombre] = float(valor)
        p = cls(**valores)
        if p.instante >= p.duracion:
            raise ValueError("El escalón de carga debe ocurrir antes del final")
        return p


RANGOS = dict(carga=(0, .5), viscosidad=(0, .15), gravedad=(0, 15),
              objetivo=(-60, 60), perturbacion=(-1, 1), instante=(0, 9),
              duracion=(2, 10), limite=(.1, 3), wc=(1, 10), wo=(5, 50),
              escala_b0=(.5, 2))


def _coeficientes_mecanicos(p):
    return (M_BRAZO/3 + p.carga)*L**2, p.gravedad*L*(M_BRAZO/2+p.carga)


def _torque_neto(q, v, u, carga, viscosidad, k_gravedad):
    return u+carga-viscosidad*v-k_gravedad*math.cos(q)


def linealizar_lazo_abierto(p):
    """Planta sin controlador ni perturbación, cerca del equilibrio a par fijo."""
    j, k_gravedad = _coeficientes_mecanicos(p)
    r = math.radians(p.objetivo)
    sesgo = k_gravedad*math.cos(r)
    k = -k_gravedad*math.sin(r)
    return dict(
        angulo_equilibrio_rad=r,
        torque_equilibrio_Nm=sesgo,
        equilibrio_factible=abs(sesgo) <= p.limite,
        A=[[0., 1.], [-k/j, -p.viscosidad/j]],
        B=[[0.], [1./j]],
        C=[[1., 0.]],
        D=[[0.]],
        transferencia=dict(numerador=[1.], denominador=[j, p.viscosidad, k]),
    )


def _ensayo(p, adrc):
    j, k_gravedad = _coeficientes_mecanicos(p)
    b0 = p.escala_b0/j
    r = math.radians(p.objetivo)
    q, v, z1, z2, z3 = r, 0., r, 0., 0.
    # Iniciar ambas pruebas en equilibrio antes del escalón. El mismo sesgo
    # de torque de arranque es conocido por ambos controladores.
    sesgo = k_gravedad*math.cos(r)
    filas, errores, ultimo_fuera, saturadas = [], [], None, 0
    n, esc = round(p.duracion/DT), math.ceil(p.instante/DT - 1e-10)
    for i in range(n + 1):
        error = q-z1
        solicitado = sesgo + (p.wc**2*(r-z1)-2*p.wc*z2-(z3 if adrc else 0))/b0
        u = max(-p.limite, min(p.limite, solicitado))
        carga = p.perturbacion if i >= esc else 0.
        if i >= esc:
            errores.append(abs(q-r))
            saturadas += u != solicitado
            if abs(q-r) > math.radians(1) or abs(v) > .035:
                ultimo_fuera = i
        if i % 5 == 0 or i in (esc, n):
            filas.append([round(i*DT, 6), q, v, solicitado, u, carga])
        if i < n:
            z1, z2, z3 = (z1+DT*(z2+3*p.wo*error),
                          z2+DT*(z3+b0*(u-sesgo)+3*p.wo**2*error),
                          z3+DT*p.wo**3*error)
            neto = _torque_neto(q, v, u, carga, p.viscosidad, k_gravedad)
            q, v = q+DT*v, v+DT*neto/j
    comienzo = esc if ultimo_fuera is None else ultimo_fuera+1
    estable = (comienzo-esc)*DT if n-comienzo >= 25 else None
    return dict(muestras=filas, pico_deg=math.degrees(max(errores)),
                recuperacion_s=estable, saturacion_pct=100*saturadas/len(errores))


def simular(datos):
    p = Parametros.validar(datos)
    return dict(parametros=p.__dict__, dt=DT,
                columnas=["tiempo_s","angulo_rad","velocidad_rad_s",
                          "torque_solicitado_Nm","torque_aplicado_Nm","perturbacion_Nm"],
                PD=_ensayo(p, False), ADRC=_ensayo(p, True))
