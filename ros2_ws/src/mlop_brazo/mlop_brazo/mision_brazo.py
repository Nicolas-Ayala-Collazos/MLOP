"""Connect protocol confirmation to the measured angle of the simulated joint."""
import math
from .articulacion import ANGULOS, Articulacion, DT, estabilizada
from .relevo_core import A, B, CRUCE, GRAFO, META, Orden, RobotSimulado


class MisionBrazo:
    def __init__(self, mision, escenario):
        self.robot = RobotSimulado(mision, escenario)
        self.junta = Articulacion()
        self.objetivo = ANGULOS[0]
        self.pendiente = None
        self.estables = 0
        self.ticks = 0
        self.limite_paso = 0
        self.espera_respaldo = 0
        self.ordenes_b_confirmadas = 0
        self.motivo = ""

    def estado(self):
        return self.robot.estado()

    def aceptar(self, orden: Orden):
        e = self.estado()
        turno = e["turno"]
        if self.pendiente or turno is None or not estabilizada(self.junta.q, self.junta.v, self.objetivo):
            return False
        if ((orden.mision, orden.revision, orden.agente) != (e["mision"], e["revision"], turno)
                or orden.waypoint != GRAFO[turno].get(e["posicion"])):
            return False
        if self.robot.escenario != "normal" and e["posicion"] == CRUCE and turno == A:
            # Core publishes the latest confirmed point and transfers the turn.
            hecho = self.robot.recibir(orden)
            if hecho and self.robot.agente == B:
                self.espera_respaldo = self.ticks+round(4/DT)
            return hecho
        self.pendiente = orden
        self.objetivo = ANGULOS[orden.waypoint]
        self.estables = 0
        self.limite_paso = self.ticks+round(3/DT)
        return True

    def detener(self, motivo):
        self.pendiente = None
        self.objetivo = min(1.1, max(-.05, self.junta.q)) if math.isfinite(self.junta.q) else 0.
        self.robot.agente = None
        self.robot.grado = 270
        self.robot.revision += 1
        self.motivo = motivo

    def avanzar(self, pasos=10):
        for _ in range(pasos):
            self.ticks += 1
            # A reproducible pulse, applied after normal mission completion in the demo.
            t = self.ticks*DT
            self.junta.paso(self.objetivo, 1.2 if 7.5 <= t < 8.1 else 0.)
            if self.pendiente is None:
                if (self.robot.agente == B and self.robot.posicion != META
                        and self.ticks >= self.espera_respaldo):
                    self.detener("el agente B no confirmó una orden a tiempo")
                continue
            if self.ticks >= self.limite_paso:
                self.detener("la articulación no confirmó el paso")
                continue
            if not estabilizada(self.junta.q, self.junta.v, self.objetivo):
                self.estables = 0
                continue
            self.estables += 1
            if self.estables >= 25:
                orden, self.pendiente = self.pendiente, None
                if self.robot.recibir(orden):
                    self.ordenes_b_confirmadas += int(orden.agente == B)
                    if orden.agente == B:
                        self.espera_respaldo = self.ticks+round(4/DT)

    def resumen(self):
        e = self.estado()
        return dict(traza=self.robot.traza, llego=e["posicion"] == META and e["grado"] == 180,
                    detenido=e["turno"] is None, ordenes_b_confirmadas=self.ordenes_b_confirmadas,
                    posicion_rad=self.junta.q, objetivo_rad=self.objetivo, motivo=self.motivo)
