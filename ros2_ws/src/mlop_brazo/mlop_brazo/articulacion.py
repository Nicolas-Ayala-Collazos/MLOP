"""Plant and linear ADRC for a normalized simulated joint. No hardware I/O."""
from dataclasses import dataclass

DT = .002
B0 = 1.0
WC, WO = 5.0, 20.0
LIMITE = 4.0


@dataclass
class Articulacion:
    q: float = 0.0
    v: float = 0.0
    z1: float = 0.0
    z2: float = 0.0
    z3: float = 0.0

    def paso(self, objetivo, perturbacion=0.0, compensar=True):
        u = (WC**2*(objetivo-self.z1) - 2*WC*self.z2 - (self.z3 if compensar else 0.0))/B0
        u = max(-LIMITE, min(LIMITE, u))
        e = self.q-self.z1
        self.z1, self.z2, self.z3 = (
            self.z1 + DT*(self.z2+3*WO*e),
            self.z2 + DT*(self.z3+B0*u+3*WO**2*e),
            self.z3 + DT*(WO**3*e),
        )
        self.paso_planta(u, perturbacion)
        return u

    def paso_planta(self, u, perturbacion):
        self.q, self.v = self.q + DT*self.v, self.v + DT*(u-.65*self.v+perturbacion)


# Positive angles raise the link in the packaged URDF.
ANGULOS = (0., .45, .72, .88, 1.05)


def estabilizada(q, v, objetivo):
    return abs(q-objetivo) <= .015 and abs(v) <= .035
