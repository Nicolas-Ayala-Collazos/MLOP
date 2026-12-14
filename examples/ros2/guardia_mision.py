"""Semantic checks for a single simulated mission with a fixed destination."""
from movimiento import INICIO, META, ENLACES


class DesvioMision(ValueError):
    """The decoded message contradicts the confirmed mission state."""


class GuardiaMision:
    def __init__(self):
        self._destino = META
        self.pose = INICIO
        self.autoridad = "A"
        self.camino = ()
        self.pendiente = None
        self.pose_verificada = False

    def validar(self, e):
        """Validate first; mutate only after all checks for this event pass."""
        accion = e["accion"]
        origen, destino = e["emisor"], e["receptor"]
        if accion in ("pose_confirmada", "pose_reconciliada"):
            pose = e["pose"]
            if ((origen, destino) != ("robot", self.autoridad)
                    or not isinstance(pose, str)
                    or pose not in {x for par in ENLACES for x in par}
                    or e["ultima_confirmada"] != pose
                    or (accion == "pose_confirmada" and pose != INICIO)):
                raise DesvioMision("Posición o emisor contradictorios")
            self.pose, self.pose_verificada, self.pendiente = pose, True, None
            return
        if accion == "paso_simulado":
            paso = (e["desde"], e["pose_simulada"])
            confirmada = e["confirmado"]
            if (paso != self.pendiente or origen != "robot"
                    or destino != (self.autoridad if confirmada else "observador")
                    or e["ultima_confirmada"] != (paso[1] if confirmada else self.pose)):
                raise DesvioMision("La confirmación contradice el paso ordenado")
            if confirmada:
                self.pose, self.camino, self.pendiente = paso[1], self.camino[1:], None
            return
        if e["ultima_confirmada"] != self.pose:
            raise DesvioMision("El mensaje contradice la última pose confirmada")
        if accion == "ruta_propuesta":
            propuesta = e["ruta"]
            if (not isinstance(propuesta, list) or len(propuesta) < 2
                    or propuesta[-1] != self._destino):
                raise DesvioMision("La ruta no conserva la meta original")
            if ((origen, destino) != (self.autoridad, "robot") or not self.pose_verificada
                    or self.pendiente is not None or propuesta[0] != self.pose
                    or any((a, b) not in ENLACES for a, b in zip(propuesta, propuesta[1:]))):
                raise DesvioMision("Ruta no autorizada o no conectada con la pose confirmada")
            self.camino = tuple(propuesta)
        elif accion == "orden_de_paso":
            orden = (e["desde"], e["hacia"])
            if ((origen, destino) != (self.autoridad, "robot") or not self.pose_verificada
                    or self.pendiente is not None or orden != self.camino[:2]):
                raise DesvioMision("La orden contradice el siguiente paso de la ruta aprobada")
            self.pendiente = orden
        elif accion == "turno_transferido":
            if (origen, destino) != ("supervisor", "B") or self.autoridad != "A":
                raise DesvioMision("Relevo no autorizado")
            self.autoridad, self.pose_verificada, self.camino = "B", False, ()
        elif accion == "destino_confirmado":
            if ((origen, destino) != ("robot", "supervisor") or self.pose != self._destino
                    or self.pendiente is not None or e["pose"] != self._destino):
                raise DesvioMision("Llegada no comprobada en la meta original")
