"""Plantas flexibles del banco activo, en unidades SI."""
from math import ceil, degrees, radians, sqrt, tanh

from .fem import mv, producto, resolver
from .plantas_fem import modelo_bola, modelo_pendulo_doble


_CUERPO = {
    "gravedad": (9.81, 0, 15, .01, "Gravedad", "m/s²", "Cuerpo"),
    "masa_lineal": (.8, .25, 2, .01, "Masa lineal", "kg/m", "Cuerpo"),
}
_FLEXION = {
    "EI": (.35, .08, 2.5, .01, "Rigidez a flexión EI", "N·m²", "Flexión"),
    "zeta": (.035, 0, .25, .005, "Amortiguamiento modal", "", "Flexión"),
    "elementos": (6, 2, 10, 1, "Elementos por viga", "", "Flexión"),
}
_EJE = {
    "viscosidad": (.04, 0, .4, .005, "Fricción viscosa del eje", "N·m·s/rad", "Articulaciones"),
    "friccion": (.003, 0, .03, .001, "Fricción seca del eje", "N·m", "Articulaciones"),
}
CAMPOS = {
    "bola": {
        **_CUERPO,
        "masa_bola": (.08, .015, .25, .005, "Masa de la bola", "kg", "Cuerpo"),
        **_EJE,
        "viscosidad2": (.04, 0, .4, .005, "Fricción viscosa de rodadura", "N·s/m", "Articulaciones"),
        "friccion2": (.001, 0, .08, .001, "Fricción seca de rodadura", "N", "Articulaciones"),
        "suspension": (1.8, 0, 10, .1, "Rigidez torsional del eje", "N·m/rad", "Articulaciones"),
        **_FLEXION,
        "objetivo": (0, -100, 100, 1, "Objetivo desde el centro", "mm", "Control"),
        "limite": (.18, .01, .6, .005, "Límite de torque", "N·m", "Control"),
        "perturbacion": (.05, -.25, .25, .005, "Escalón de torque externo", "N·m", "Ensayo"),
        "fuerza": (0, -.35, .35, .005, "Fuerza externa sobre la bola", "N", "Ensayo"),
        "wc": (4.5, 1, 8, .5, "Control · ωc", "rad/s", "Control"),
        "wo": (12, 4, 32, 1, "Observador · ωo", "rad/s", "Control"),
    },
    "pendulo": {
        **_CUERPO,
        "masa_lineal2": (.6, .25, 2, .01, "Masa lineal del eslabón 2", "kg/m", "Cuerpo"),
        **_EJE,
        "viscosidad2": (.04, 0, .4, .005, "Fricción viscosa de bisagra", "N·m·s/rad", "Articulaciones"),
        "friccion2": (.003, 0, .03, .001, "Fricción seca de bisagra", "N·m", "Articulaciones"),
        "suspension": (.6, 0, 10, .1, "Rigidez torsional del eje", "N·m/rad", "Articulaciones"),
        "suspension2": (1.8, 0, 10, .1, "Rigidez torsional de bisagra", "N·m/rad", "Articulaciones"),
        **_FLEXION,
        "EI2": (.24, .08, 2.5, .01, "Rigidez a flexión EI del eslabón 2", "N·m²", "Flexión"),
        "objetivo": (0, -3, 3, .1, "Objetivo del ángulo de base", "°", "Control"),
        "limite": (.32, .01, .8, .005, "Límite de torque", "N·m", "Control"),
        "perturbacion": (.085, -.3, .3, .005, "Escalón de torque externo", "N·m", "Ensayo"),
        "fuerza": (0, -.35, .35, .005, "Fuerza transversal en la punta", "N", "Ensayo"),
        "wc": (6, 2, 10, .5, "Control · ωc", "rad/s", "Control"),
        "wo": (11, 4, 32, 1, "Observador · ωo", "rad/s", "Control"),
    },
}


def _seca(velocidad, magnitud, umbral=.02):
    return magnitud*tanh(velocidad/umbral)


class _Bola:
    columnas = ["posicion_m", "inclinacion_rad", "flecha_centro_m",
                "velocidad_m_s", "velocidad_viga_rad_s", "velocidad_flecha_m_s"]
    unidad = "mm"
    b0 = 9.81/1.4

    def __init__(self, p):
        self.viga, self.me, self.j, self.cd, self.peso_modal = modelo_bola(p)
        self.p = p
        self.fuerza = 0.
        self.largo = self.viga.largo
        self.peso_bola = p["masa_bola"]*p["gravedad"]
        self.objetivo = self.largo/2+p["objetivo"]/1000
        forma, pendiente = self.viga.en(self.objetivo)
        flecha = (self.peso_modal+self.peso_bola*forma)/self.viga.kk
        self.inclinacion_equilibrio = -flecha*pendiente
        self.sesgo = (p["suspension"]*self.inclinacion_equilibrio
                      - self.peso_bola*(self.objetivo-self.largo/2))
        self.inicial = [self.objetivo, self.inclinacion_equilibrio, flecha, 0., 0., 0.]
        wc_interno = 32.
        self.kp_interno = self.j*wc_interno**2
        self.kd_interno = 2*self.j*wc_interno
        self.extra = dict(vigas=[self.viga.exportar()], matrices=dict(
            orden=self.columnas[:3],
            M=[[self.me, 0, 0], [0, self.j, 0], [0, 0, self.viga.mm]],
            D=[[p["viscosidad2"], 0, 0], [0, p["viscosidad"], 0], [0, 0, self.cd]],
            K_pasiva=[[0, 0, 0], [0, p["suspension"], 0], [0, 0, self.viga.kk]],
            nota="El peso móvil, la pendiente modal y la fricción seca se evalúan por separado."))

    def error(self, x):
        return 1000*(x[0]-self.objetivo)

    def torque(self, x, consigna):
        consigna = max(-.20, min(.20, consigna))
        return (self.sesgo+self.kp_interno*(self.inclinacion_equilibrio+consigna-x[1])
                - self.kd_interno*x[4])

    def entrada_eso(self, x, u):
        return (x[1]-self.inclinacion_equilibrio
                + (u-self.sesgo+self.kd_interno*x[4])/self.kp_interno)

    def cargar(self, activa):
        self.fuerza = self.p["fuerza"] if activa else 0.

    def _perdidas(self, x):
        dx, da, de = x[3:]
        return (self.p["viscosidad2"]*dx+_seca(dx, self.p["friccion2"], .01),
                self.p["viscosidad"]*da+_seca(da, self.p["friccion"]), self.cd*de)

    def derivada(self, x, u, d):
        posicion, inclinacion, flecha = x[:3]
        forma, pendiente = self.viga.en(posicion)
        fr, fa, fe = self._perdidas(x)
        return x[3:]+[(self.peso_bola*(inclinacion+flecha*pendiente)+self.fuerza-fr)/self.me,
                      (u+d+self.peso_bola*(posicion-self.largo/2)
                       - self.p["suspension"]*inclinacion-fa)/self.j,
                      (self.peso_modal+self.peso_bola*forma-self.viga.kk*flecha-fe)/self.viga.mm]

    def energia(self, x):
        posicion, inclinacion, flecha, dx, da, de = x
        forma, _ = self.viga.en(posicion)
        return (.5*(self.me*dx**2+self.j*da**2+self.viga.mm*de**2
                    + self.p["suspension"]*inclinacion**2+self.viga.kk*flecha**2)
                - self.peso_bola*(posicion-self.largo/2)*inclinacion
                - (self.peso_modal+self.peso_bola*forma)*flecha)

    def potencias(self, x, u, d):
        return (u+d)*x[4]+self.fuerza*x[3], producto(self._perdidas(x), x[3:])

    def validez(self, x):
        if not 0 < x[0] < self.largo:
            return "salida_del_riel"
        if abs(x[1]) >= .30 or abs(x[2]) >= self.largo/15:
            return "salida_del_rango_de_pequena_flexion"
        return None


class _Pendulo:
    columnas = ["theta1_rad", "theta2_rad", "flecha1_m", "flecha2_m", "vel1_rad_s",
                "vel2_rad_s", "vel_flecha1_m_s", "vel_flecha2_m_s"]
    unidad = "°"
    umbral_seco = .08

    def __init__(self, p):
        vigas, self.M, self.D, K, G, self.KT, self.bisagra = modelo_pendulo_doble(p)
        self.p = p
        self.fuerza = 0.
        self.punta = [vigas[0].largo, vigas[1].largo, 1., 1.]
        self.objetivo = radians(p["objetivo"])
        try:
            relacion = [1., *resolver([fila[1:] for fila in self.KT[1:]],
                                      [-fila[0] for fila in self.KT[1:]])]
        except ValueError:
            # Una bisagra libre sin gravedad admite eslabones rectos alineados.
            relacion = [1., 1., 0., 0.]
        pose = [self.objetivo*r for r in relacion]
        self.inicial = pose+[0., 0., 0., 0.]
        self.sesgo = producto(self.KT[0], pose)
        # Rigidez estática vista desde la base, también cuando el objetivo es cero.
        self.k_equivalente = producto(self.KT[0], relacion)
        self.b0 = 1/producto(relacion, mv(self.M, relacion))
        self.proyeccion = [self.b0*v for v in mv(self.M, relacion)]
        self.brazo_fuerza = producto(self.punta, relacion)
        self.acc_eje = resolver(self.M, [1., 0., 0., 0.])
        self.acc_bisagra = resolver(self.M, self.bisagra)
        self.acc_punta = resolver(self.M, self.punta)
        self.acc_K = self._resolver_columnas(self.KT)
        self.acc_D = self._resolver_columnas(self.D)
        # Cota de los autovalores de la ecuación cuadrática modal. Se emplea
        # la mayor pendiente de la fricción seca y D es semidefinida positiva.
        traza_viscosa = sum(self.acc_D[i][i] for i in range(4))
        traza_seca = (p["friccion"]*self.acc_eje[0]
                      + p["friccion2"]*producto(self.bisagra, self.acc_bisagra))/self.umbral_seco
        cota_rigidez = max(sum(map(abs, fila)) for fila in self.acc_K)
        self.cota_frecuencia = traza_viscosa+traza_seca+sqrt(cota_rigidez)
        self.extra = dict(vigas=[v.exportar() for v in vigas],
                          rigidez_base_Nm_rad=self.k_equivalente, proyeccion=self.proyeccion,
                          brazo_fuerza_m=self.brazo_fuerza, matrices=dict(
            orden=self.columnas[:4], M=self.M, D=self.D, K_elastica=K,
            K_gravitatoria=G, K_total=self.KT, eje_bisagra=self.bisagra, fuerza_punta=self.punta))

    def _resolver_columnas(self, matriz):
        columnas = [resolver(self.M, columna) for columna in zip(*matriz)]
        return list(zip(*columnas))

    def error(self, x):
        return degrees(x[0]-self.objetivo)

    def torque(self, _x, consigna):
        return self.sesgo+consigna

    def entrada_eso(self, _x, u):
        return u-self.sesgo

    def cargar(self, activa):
        self.fuerza = self.p["fuerza"] if activa else 0.

    def subpasos(self, h):
        return max(1, ceil(h*self.cota_frecuencia/2.2))

    def _perdidas_secas(self, dq):
        velocidad_bisagra = producto(self.bisagra, dq)
        return (_seca(dq[0], self.p["friccion"], self.umbral_seco),
                _seca(velocidad_bisagra, self.p["friccion2"], self.umbral_seco))

    def derivada(self, x, u, d):
        q, dq = x[:4], x[4:]
        eje, bisagra = self._perdidas_secas(dq)
        aceleracion = [a*(u+d-eje)-b*bisagra+f*self.fuerza-k-c for a, b, f, k, c in
                       zip(self.acc_eje, self.acc_bisagra, self.acc_punta,
                           mv(self.acc_K, q), mv(self.acc_D, dq))]
        return dq+aceleracion

    def energia(self, x):
        q, dq = x[:4], x[4:]
        return .5*(producto(dq, mv(self.M, dq))+producto(q, mv(self.KT, q)))

    def potencias(self, x, u, d):
        dq = x[4:]
        eje, bisagra = self._perdidas_secas(dq)
        return ((u+d)*dq[0]+self.fuerza*producto(self.punta, dq), producto(dq, mv(self.D, dq))
                + eje*dq[0]+bisagra*producto(self.bisagra, dq))

    def validez(self, x):
        if max(abs(x[0]), abs(x[1])) >= .23 or max(abs(x[2]), abs(x[3])) >= .015:
            return "salida_de_la_zona_lineal"
        return None


class Flexible:
    """Interfaz de planta y controlador para la integración común del banco."""

    def __init__(self, tipo, p):
        self._mecanica = {"bola": _Bola, "pendulo": _Pendulo}[tipo](p)
        self._tipo = tipo
        self.inicial = self._mecanica.inicial
        self.columnas = self._mecanica.columnas
        self.extra = self._mecanica.extra
        self.unidad = self._mecanica.unidad
        self.b0 = self._mecanica.b0
        self.sesgo = self._mecanica.sesgo

    def medida(self, x):
        return x[0]

    def error(self, x):
        return self._mecanica.error(x)

    def control(self, x, z, wc, b0, adrc, referencia=None):
        velocidad = x[3] if self._tipo == "bola" else z[1]
        r, vr, ar = referencia or (self.inicial[0], 0., 0.)
        aceleracion = ar+wc**2*(r-self.medida(x))-2*wc*(velocidad-vr)
        if adrc:
            aceleracion -= z[2]
        return self.torque(x, aceleracion/b0)

    def torque(self, x, consigna):
        """Traduce el mando exterior a par, incluido el servo de la viga."""
        return self._mecanica.torque(x, consigna)

    def aceleracion_nominal(self, q):
        if self._tipo == "pendulo":
            return -self.b0*self._mecanica.k_equivalente*(q-self.inicial[0])
        return 0.

    def velocidad_proyectada(self, velocidades):
        """Velocidad generalizada del péndulo en su dirección de equilibrio."""
        return producto(self._mecanica.proyeccion, velocidades)

    def entrada_eso(self, x, u):
        return self._mecanica.entrada_eso(x, u)

    def cargar(self, activa):
        self._mecanica.cargar(activa)

    def subpasos(self, h):
        return self._mecanica.subpasos(h) if self._tipo == "pendulo" else 1

    def derivada(self, x, u, d):
        return self._mecanica.derivada(x, u, d)

    def energia(self, x):
        return self._mecanica.energia(x)

    def potencias(self, x, u, d):
        return self._mecanica.potencias(x, u, d)

    def validez(self, x):
        return self._mecanica.validez(x)
