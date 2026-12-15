"""Leyes de control para el canal regulado del banco de dinámica, en SI."""
from dataclasses import dataclass
from math import cos, sin

from .kalman_modal import KalmanModal
from .observadores import Kalman, Luenberger

# El primer observador de cada lista es el utilizado si el usuario lo omite.
METODOS = {
    "ADRC": ("ESO", "Kalman"),
    "GPI": ("ESO", "Luenberger", "Kalman"),
    "PID": ("Luenberger", "Kalman", "ESO"),
    "ESTADOS": ("Luenberger", "Kalman", "ESO"),
}
FILTROS_FEM = ("Kalman FEM", "Kalman FEM 2")
TAU_PROYECCION_S = .03


def metodos(tipo):
    if tipo == "pendulo":
        return {k: (*opciones, *FILTROS_FEM) for k, opciones in METODOS.items()}
    return METODOS


@dataclass(frozen=True)
class Perfil:
    controlador: str
    observador: str

    @classmethod
    def leer(cls, datos, tipo=None):
        nombre = datos.get("controlador", "ADRC")
        if not isinstance(nombre, str) or nombre.upper() not in METODOS:
            raise ValueError("Controlador desconocido")
        control = nombre.upper()
        opciones = metodos(tipo)[control]
        obs = datos.get("observador", opciones[0])
        for valido in opciones:
            if isinstance(obs, str) and obs.casefold() == valido.casefold():
                return cls(control, valido)
        raise ValueError(f"{control} admite estos observadores — {', '.join(opciones)}")

    def nombre(self, clasico):
        if self.controlador == "CLASICO":
            return clasico
        if self.controlador == "ADRC" and self.observador == "ESO":
            return "ADRC"
        nombre = "Estados" if self.controlador == "ESTADOS" else self.controlador
        return f"{nombre} · {self.observador}"

    def estimador(self, h, inicial, p, escala, planta=None):
        if self.observador == "Luenberger":
            return Luenberger(h, inicial)
        if self.observador == "Kalman":
            return Kalman(h, inicial, p["q_kalman"], (p["sigma_kalman"]/escala)**2)
        if self.observador in FILTROS_FEM:
            r = (p["sigma_kalman"]/escala)**2
            extra = dict(r2=r, q_fuerza=p["q_fuerza"]) if self.observador=="Kalman FEM 2" else {}
            # El banco parte de la pose de equilibrio prescrita por la consigna.
            return KalmanModal(h, planta, p["q_modal"], r, pose=planta.inicial[:4], **extra)
        return None  # El ESO histórico se integra en el propio banco.


class ControlBanco:
    """Un único controlador por trayectoria. A y B comparten su memoria."""

    def __init__(self, perfil, tipo, planta, p):
        self.perfil = perfil
        self.tipo = tipo
        self.planta = planta
        self.objetivo = 0. if tipo == "cubo" else planta.inicial[0]
        # La bola se integra desde el extremo izquierdo y se guía desde el centro.
        self.origen = self.objetivo-p["objetivo"]/1000 if tipo == "bola" else 0.
        self.integral = 0. if perfil.controlador in ("GPI", "PID") else None
        self.memoria = 0. if perfil.controlador == "GPI" else None
        self.v_modal = 0.
        self.ajustar(p, "")

    def ajustar(self, p, sufijo):
        self.wc = w = p["wc"+sufijo]
        self.wo = p["wo"+sufijo]
        self.b0 = self.planta.b0*p["escala_b0"+sufijo]
        self.kp, self.kd, self.kh = (self.planta.ganancias(w) if self.tipo == "cubo"
                                     else (w*w, 2*w, 0.))
        self.ki = 0.
        if self.perfil.controlador == "PID":
            # Para el doble integrador, (s+w)² (s+wi).
            wi = w*p["factor_i"+sufijo]
            self.kp += 2*w*wi
            self.kd += wi
            self.ki = w*w*wi
        elif self.perfil.controlador == "GPI":
            # Polinomio nominal (s+w)² (s+b)². No se deriva la medida.
            b = w*p["factor_gpi"+sufijo]
            self.k3 = 2*(w+b)
            self.k2 = w*w+4*w*b+b*b
            self.k1 = 2*w*b*(w+b)
            self.k0 = (w*b)**2

    def aceleracion_nominal(self, q):
        """Término conocido de la mecánica sin par incremental ni perturbación."""
        m = self.planta
        if self.tipo == "brazo":
            return m.b0*(m.sesgo-m.g*cos(q)-m.p["resorte"]*q)
        if self.tipo == "cubo":
            return m.g*sin(q)/m.j
        return m.aceleracion_nominal(q)

    def canal_modal(self, estimador, h):
        """Proyecta la velocidad estimada sobre el movimiento lento de la base."""
        z = estimador.estados
        v = self.planta.velocidad_proyectada(z[4:])
        # Evitar que el término derivativo amplifique los modos de flexión.
        self.v_modal += h/(TAU_PROYECCION_S+h)*(v-self.v_modal)
        par = estimador.par_estimado
        if self.perfil.observador == "Kalman FEM 2":
            par += self.planta.extra["brazo_fuerza_m"]*estimador.fuerza_estimada
        f = self.aceleracion_nominal(z[0]) + self.planta.b0*par
        return [z[0], z[4], f]

    def pedir(self, x, medida, z, referencia=None):
        """x suministra solo los sensores auxiliares de cada mecanismo."""
        m, ley = self.planta, self.perfil.controlador
        r, vr, ar = (self.objetivo, 0., 0.) if referencia is None else referencia
        if referencia is not None:
            r += self.origen
        if ley == "CLASICO" or (ley == "ADRC" and self.perfil.observador == "ESO"):
            # Mantener los lazos y sensores originales para poder reproducir el banco.
            sensores = x if medida == x[0] else [medida, *x[1:]]
            return m.control(sensores, z, self.wc, self.b0, ley == "ADRC", (r, vr, ar))

        if ley == "GPI":
            # Reconstrucción integral de velocidad y dos integrales de e.
            # El estimador seleccionado solo monitoriza esta trayectoria.
            self.error = medida-r
            self.modelo = self.aceleracion_nominal(medida)
            # La memoria reconstruye velocidad absoluta, por eso se suma k3·r'.
            a = ar + self.k3*vr - self.k2*self.error - self.k1*self.integral - self.memoria - self.modelo
            if self.tipo == "cubo":
                a -= self.kh*m.jr*x[2]
        else:
            q, v, f = z
            if self.tipo == "pendulo":
                # Rigidez en el eje medido. Retrasar también esta señal con el
                # modelo reducido excita los modos de flexión no observados.
                q = medida
                if self.perfil.observador in FILTROS_FEM:
                    v = self.v_modal
            self.error = q-r
            # Kalman y el ESO usan el doble integrador con perturbación total.
            modelo = f if ley == "ADRC" else self.aceleracion_nominal(q)
            a = ar - self.kp*self.error - self.kd*(v-vr) - modelo
            if self.tipo == "cubo":
                a -= self.kh*((m.j+m.jr)*v + m.jr*x[2])
            if ley == "PID":
                a -= self.ki*self.integral
        self.pedida = a
        if self.tipo in ("bola", "pendulo"):
            return m.torque(x, a/self.b0)
        return m.sesgo + a/self.b0

    def avanzar(self, entrada, h):
        """Actualizar al final del intervalo usando la acción que se pudo aplicar."""
        if self.integral is None:
            return
        realizada = self.b0*entrada
        diferencia = self.pedida-realizada
        # Inhibir la integral si aumenta la limitación (también en la cascada).
        incremento = 0. if abs(diferencia) > 1e-9 and self.error*diferencia < 0 else self.error*h
        if self.memoria is not None:
            # Para ganancias constantes sin recorte, memoria = k3·v_rec + k0·∫∫e.
            # La realimentación del desajuste evita acumular un mando irrealizable.
            seguimiento = .5*self.k3*diferencia if abs(diferencia) > 1e-9 else 0.
            self.memoria += h*(self.k3*(realizada+self.modelo)
                               + self.k0*(self.integral+incremento/2) + seguimiento)
        self.integral += incremento
