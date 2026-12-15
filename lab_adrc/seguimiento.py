"""Medidas del seguimiento en la rejilla de control, antes de reducir para la vista."""

from math import sqrt


class Seguimiento:
    """Cada muestra contabiliza exactamente un intervalo [t, t+h)."""

    def __init__(self, h):
        self.h = h
        self.n = self.saturados = 0
        self.pico = self.error2 = self.absoluto = self.par2 = 0.
        self.agentes = {}

    def registrar(self, agente, t, error, pedido, aplicado):
        self.n += 1
        self.saturados += abs(pedido-aplicado) > 1e-9
        self.pico = max(self.pico, abs(error))
        self.error2 += error*error
        self.absoluto += abs(error)
        self.par2 += aplicado*aplicado
        tramo = self.agentes.setdefault(agente, dict(inicio_s=t, intervalos=0, error2=0.))
        tramo["intervalos"] += 1
        tramo["error2"] += error*error

    def resumen(self, error_final, completo):
        n = self.n
        tramos = {k: dict(inicio_s=a["inicio_s"], intervalos=a["intervalos"],
                          rms=sqrt(a["error2"]/a["intervalos"]))
                  for k, a in self.agentes.items()}
        return dict(intervalos=n, tiempo_s=round(n*self.h, 7), completo=completo,
                    rms=sqrt(self.error2/n) if n else None, pico=self.pico if n else None,
                    iae=self.h*self.absoluto if n else None,
                    saturacion_pct=100*self.saturados/n if n else None,
                    esfuerzo_rms_Nm=sqrt(self.par2/n) if n else None,
                    error_final=error_final if completo else None, agentes=tramos)
