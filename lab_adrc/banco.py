"""Banco de dinámica en SI. Dos ensayos independientes con la misma configuración."""
from math import degrees, isfinite, sqrt
from random import Random

from . import brazo, flexibles, rotor
from .control_banco import FILTROS_FEM, TAU_PROYECCION_S, ControlBanco, Perfil, metodos
from .plantas_fem import rk4
from .relevo_banco import ESCENARIOS, Relevo
from .seguimiento import Seguimiento
from .trayectorias import LIMITES, MAX_PUNTOS, crear_trayectoria, ejemplos

PLANTAS = {
    "brazo": ("Brazo rígido", "PD", brazo.CAMPOS),
    "bola": ("Bola sobre viga", "Cascada PD", flexibles.CAMPOS["bola"]),
    "pendulo": ("Péndulo doble", "PD", flexibles.CAMPOS["pendulo"]),
    "cubo": ("Cubo inercial", "Estados", rotor.CAMPOS),
}
GANANCIAS = ("wc", "wo", "escala_b0", "factor_i", "factor_gpi")
GANANCIAS_B = {k+"_b": k for k in GANANCIAS}
VELOCIDAD = {"brazo": 1, "cubo": 1, "bola": 3, "pendulo": 4}
# Valores de partida para el modelo reducido, en rad²/s⁵ o m²/s⁵.
RUIDO_PROCESO = {"brazo": 16., "bola": .0005, "pendulo": .0004, "cubo": 400.}
MODALES = ("z_theta2_rad", "z_flecha1_m", "z_flecha2_m", "z_vel2_rad_s",
           "z_vel_flecha1_m_s", "z_vel_flecha2_m_s", "z_par_Nm", "vel_proyectada_rad_s",
           "medida2_rad", "innovacion2_rad", "z_fuerza_N", "fuerza_punta_N")
COMUNES = {
    "escala_b0": (1., .5, 2., .05, "Factor de b₀", "×", "Control"),
    "factor_i": (.5, .02, 2., .05, "PID · ωi / ωc", "×", "Control"),
    "factor_gpi": (2.5, .25, 4., .05, "GPI · segundo par de polos", "× ωc", "Control"),
    "semilla": (42, 0, 2147483647, 1, "Semilla del ruido", "", "Sensor"),
    "instante": (1., 0., 7.99, .05, "Aplicar carga en", "s", "Ensayo"),
    "duracion": (4., .2, 8., .1, "Duración", "s", "Ensayo"),
    "paso_ms": (1., .5, 1., .5, "Paso de cálculo", "ms", "Ensayo"),
    "relevo": (2., .01, 7.99, .05, "Fallo de A en", "s", "Relevo"),
}


def campos(tipo):
    c = {**PLANTAS[tipo][2], **COMUNES}
    unidad = "mm" if tipo == "bola" else "°"
    sigma = .05 if tipo == "bola" else .02
    q = RUIDO_PROCESO[tipo]
    c["ruido"] = (0., 0., 5., .01, "Ruido real · σ", unidad, "Sensor")
    c["sigma_kalman"] = (sigma, .0001, 5., .005, "Kalman · σ asumida", unidad, "Sensor")
    c["q_kalman"] = (q, 1e-10, 1e7, q/10, "Kalman · densidad q",
                     "m²/s⁵" if tipo == "bola" else "rad²/s⁵", "Sensor")
    if tipo == "pendulo":
        c["q_modal"] = (.001, 1e-10, 1., .0001, "Kalman FEM · densidad de par", "(N·m)²/s", "Sensor")
        c["q_fuerza"] = (.001, 1e-10, 1., .0001, "Kalman FEM 2 · densidad de fuerza", "N²/s", "Sensor")
    for clave in GANANCIAS:
        c[clave+"_b"] = (*c[clave][:-1], "Relevo")
    return c


def configuracion():
    return {tipo: dict(nombre=nombre, comparador=base, campos=campos(tipo), metodos=metodos(tipo),
                       trayectorias=ejemplos(tipo), limites=LIMITES[tipo], max_puntos=MAX_PUNTOS)
            for tipo, (nombre, base, _) in PLANTAS.items()}


def _perfiles(datos):
    principal = Perfil.leer(datos, datos["planta"])
    referencia = datos.get("referencia")
    if referencia is None:
        return principal, Perfil("CLASICO", "ESO")
    if (not isinstance(referencia, dict) or "controlador" not in referencia or
            referencia.keys()-{"controlador", "observador"}):
        raise ValueError("Referencia de control inválida")
    return principal, Perfil.leer(referencia, datos["planta"])


def _validar(datos):
    permitidos = {"planta", "escenario", "parametros", "controlador", "observador", "referencia",
                  "trayectoria", "estrategia"}
    if not isinstance(datos, dict) or datos.keys()-permitidos:
        raise ValueError("Especifica planta, escenario y parámetros del ensayo")
    tipo = datos.get("planta")
    escenario = datos.get("escenario", "fallo")
    if (not isinstance(tipo, str) or tipo not in PLANTAS or
            not isinstance(escenario, str) or escenario not in ESCENARIOS):
        raise ValueError("Planta o escenario desconocido")
    principal, referencia = _perfiles(datos)
    ajustes = datos.get("parametros", {})
    rangos = campos(tipo)
    if not isinstance(ajustes, dict) or ajustes.keys()-rangos.keys():
        raise ValueError("Parámetros desconocidos para esta planta")
    p = {}
    for k, (defecto, bajo, alto, _, etiqueta, *resto) in rangos.items():
        # B hereda los valores efectivamente elegidos por A si no se especifica otro perfil.
        v = ajustes.get(k, p[GANANCIAS_B[k]] if k in GANANCIAS_B else defecto)
        if type(v) not in (float, int) or not bajo <= v <= alto:
            raise ValueError(f"{etiqueta} debe estar entre {bajo} y {alto}")
        entero = k in ("elementos", "semilla")
        if entero and int(v) != v:
            raise ValueError(f"{etiqueta} requiere un entero")
        p[k] = int(v) if entero else float(v)
    if p["paso_ms"] not in (.5, 1.):
        raise ValueError("Usa un paso de 0,5 o 1 ms")
    dt = p["paso_ms"]/1000
    for k in ("instante", "duracion", "relevo"):
        if abs(p[k]/dt - round(p[k]/dt)) > 1e-7:
            raise ValueError(f"{k} debe coincidir con un paso de cálculo")
    if p["instante"] >= p["duracion"]:
        raise ValueError("Aplica la carga antes del final del ensayo")
    if escenario != "normal" and p["relevo"] >= p["duracion"]:
        raise ValueError("El fallo de A debe ocurrir antes del final del ensayo")
    plan = crear_trayectoria(tipo, p, datos.get("trayectoria"))
    if "estrategia" in datos:
        if datos["estrategia"] not in ("ia", "comparar") or plan is None:
            raise ValueError("Para la estrategia ia o comparar elige una trayectoria")
        if "controlador" in datos or "observador" in datos:
            raise ValueError("El agente elige la ley con ESO. Omite controlador y observador.")
        if escenario == "aislado" and datos["estrategia"] == "comparar":
            raise ValueError("Comparar exige completar el recorrido. Escoge A o el relevo a B.")
    return tipo, escenario, p, principal, referencia, plan


def validar(datos):
    """Contrato de configuración del banco, incluido el uso desde la CLI."""
    return _validar(datos)[:3]


def crear_planta(tipo, p):
    if tipo == "brazo":
        return brazo.Brazo(p)
    if tipo == "cubo":
        return rotor.Rotor(p)
    return flexibles.Flexible(tipo, p)


def observar(z, medida, entrada, b0, wo, h):
    """LESO de segundo orden continuo, discretizado con Euler y mando realizable."""
    e = medida-z[0]
    return [z[0] + h*(z[1] + 3*wo*e),
            z[1] + h*(z[2] + b0*entrada + 3*wo**2*e),
            z[2] + h*wo**3*e]


def _metricas(errores, saturados, h, tolerancia, estado, residuo):
    n = len(errores)
    ultimo = next((i for i in reversed(range(n)) if errores[i] > tolerancia), -1)
    # Exigir al menos 100 ms continuos hasta el final y una traza completa.
    recupera = estado == "completo" and (n-ultimo-2)*h >= .1
    return dict(pico=max(errores, default=None),
                rms=sqrt(sum(e*e for e in errores)/n) if n else None,
                saturacion_pct=100*saturados/n if n else None,
                recuperacion_s=(ultimo+1)*h if recupera else None,
                max_residuo_J=residuo, tolerancia=tolerancia)


def _datos_estimador(perfil, estimador, control, h, p, escala):
    """Modelo discreto y ganancias al final de la trayectoria, en unidades SI."""
    orden = 2 if perfil.observador == "Luenberger" else 3
    info = dict(orden=orden, H=[1]+[0]*(orden-1),
                uso="diagnóstico" if perfil.controlador == "GPI" else "realimentación")
    if perfil.controlador == "CLASICO" and control.tipo != "pendulo":
        info["uso"] = "diagnóstico"
    if perfil.observador in FILTROS_FEM:
        dual = perfil.observador == "Kalman FEM 2"
        r = (p["sigma_kalman"]/escala)**2
        estados = [*control.planta.columnas, "par_efectivo_Nm"]
        if dual:
            estados.append("fuerza_punta_N")
        info.update(orden=len(estados), estados=estados,
                    H=estimador.H, F=estimador.F, B=estimador.B, C=estimador.C,
                    K=estimador.ganancia, P=estimador.P, Q=estimador.Q,
                    R=[[r, 0.], [0., r]] if dual else r,
                    S=estimador.S if dual else estimador.var_innovacion,
                    instante="posterior", tau_proyeccion_s=TAU_PROYECCION_S)
    elif estimador is None:
        wo = control.wo
        info.update(F=[[1, h, 0], [0, 1, h], [0, 0, 1]], B=[0, h, 0],
                    L=[3*wo, 3*wo**2, wo**3], instante="previo")
    else:
        info.update(K=estimador.ganancia, instante="posterior")
        if orden == 2:
            info.update(F=[[1, h], [0, 1]], B=[h*h/2, h])
        else:
            info.update(F=[[1, h, h*h/2], [0, 1, h], [0, 0, 1]], B=[h*h/2, h, 0],
                        P=estimador.P, Q=estimador.Q, R=(p["sigma_kalman"]/escala)**2,
                        S=estimador.var_innovacion)
    return info


class _Precision:
    """Contrasta el observador con la verdad simulada, fuera de la realimentación."""

    def __init__(self, perfil, escala):
        self.escala = escala
        self.modal = perfil.observador in FILTROS_FEM
        self.dual = perfil.observador == "Kalman FEM 2"
        self.kalman = self.modal or perfil.observador == "Kalman"
        self.n = self.cubiertos = 0
        self.suma_nis = 0.
        self.sumas = dict(rms_sensor=0., rmse_posicion=0., rmse_velocidad=0., esfuerzo_rms_Nm=0.)
        if self.modal:
            self.sumas.update(rmse_theta2_deg=0., rmse_flecha1_mm=0., rmse_flecha2_mm=0., rmse_par_Nm=0.)
        if self.dual:
            self.sumas.update(rmse_fuerza_N=0., rms_sensor2_deg=0.)

    def acumular(self, error_sensor, error_q, error_v, u, estimador, nis, x, d, fuerza, medida2):
        self.n += 1
        s = self.sumas
        s["rms_sensor"] += (error_sensor*self.escala)**2
        s["rmse_posicion"] += (error_q*self.escala)**2
        s["rmse_velocidad"] += (error_v*self.escala)**2
        s["esfuerzo_rms_Nm"] += u*u
        if self.kalman:
            self.cubiertos += abs(error_q) <= 2*estimador.sigma
            self.suma_nis += nis
        if self.modal:
            z = estimador.estados
            s["rmse_theta2_deg"] += degrees(z[1]-x[1])**2
            s["rmse_flecha1_mm"] += (1000*(z[2]-x[2]))**2
            s["rmse_flecha2_mm"] += (1000*(z[3]-x[3]))**2
            s["rmse_par_Nm"] += (estimador.par_estimado-d)**2
        if self.dual:
            s["rmse_fuerza_N"] += (estimador.fuerza_estimada-fuerza)**2
            s["rms_sensor2_deg"] += degrees(medida2-x[1])**2

    def resumen(self):
        resultado = {k: sqrt(s/self.n) if self.n else None for k, s in self.sumas.items()}
        hay_kalman = self.kalman and self.n
        resultado.update(cobertura_2sigma_pct=100*self.cubiertos/self.n if hay_kalman else None,
                         nis_medio=self.suma_nis/self.n if hay_kalman else None)
        return resultado


def _ensayo(tipo, p, planta, perfil, escenario, intercambio, plan=None):
    h = p["paso_ms"]/1000
    pasos = planta.subpasos(h) if hasattr(planta, "subpasos") else 1
    if not 1 <= pasos <= 8:
        raise ValueError("Dinámica demasiado rígida. Prueba 0,5 ms o reduce la fricción.")
    dt = h/pasos
    n, inicio, cambio = (round(p[k]/h) for k in ("duracion", "instante", "relevo"))
    fin = inicio+round(.1/h) if tipo == "cubo" else n+1
    cada = round(.01/h)
    x = list(planta.inicial)
    z = [planta.medida(x), 0., 0.]
    escala = 1000. if tipo == "bola" else degrees(1.)
    meta = plan.nodos[-1].posicion*escala if plan else p.get("objetivo", 0.)
    protocolo = Relevo(tipo, escenario, meta, intercambio, plan.huella() if plan else None)
    seguimiento = Seguimiento(h) if plan else None
    nudos = {round(t/h) for t in plan.tiempos} if plan else set()
    sensor = Random(p["semilla"])
    ruido = p["ruido"]/escala
    control = ControlBanco(perfil, tipo, planta, p)
    estimador = perfil.estimador(h, z[0], p, escala, planta)
    precision = _Precision(perfil, escala)
    sensor2 = Random(p["semilla"] + 2**31) if precision.dual else None
    y = x+[0., 0.]  # trabajo y disipación acumulados con las mismas etapas RK4
    e0 = planta.energia(x)
    estado, agente = "completo", None
    filas, errores = [], []
    saturados, max_residuo = 0, 0.
    aplicar = getattr(planta, "cargar", None)
    limitar = getattr(planta, "limitar", None)
    entrada_eso = getattr(planta, "entrada_eso", None)
    limite = p["limite"]
    # Con ROS 2 el nodo de control recibe el plan y responde a las mediciones.
    canal = getattr(intercambio, "trayectorias", None) if plan else None
    if canal is not None and not canal.preparar(protocolo.mision, plan, control):
        estado = "sin_trayectoria"

    def derivada(_, s):
        q = s[:-2]
        return planta.derivada(q, u, d) + list(planta.potencias(q, u, d))

    for i in range(n+1):
        t = round(i*h, 7)
        consigna = plan.evaluar(t) if plan else None
        if not all(isfinite(v) for v in (*y, *z)):
            raise ValueError("Integración no finita. Reduce el paso o revisa las ganancias.")
        x = y[:-2]
        # Misma secuencia de ruido en ambos ensayos. Nunca se inyecta en la dinámica.
        real = planta.medida(x)
        medida = real + sensor.gauss(0., ruido) if ruido else real
        medida2 = x[1] + sensor2.gauss(0., ruido) if sensor2 else None
        nis = None
        if precision.modal:
            estados = estimador.corregir(medida, control.wo, medida2)
            z = control.canal_modal(estimador, h)
            nis = estimador.nis
        elif estimador is not None:
            z = estimador.corregir(medida, control.wo)
            if precision.kalman:
                nis = estimador.innovacion**2 / estimador.var_innovacion
        innovacion = estimador.innovacion if estimador is not None else medida-z[0]
        error_q = z[0]-real
        error_v = z[1]-x[VELOCIDAD[tipo]]
        invalido = planta.validez(x)
        if invalido:
            estado = invalido
        elif estado == "completo" and (i == 0 or (i == cambio and escenario != "normal")):
            agente = protocolo.autorizar(t, x, fallo=i != 0)
            if not agente:
                estado = protocolo.motivo or "sin_autorizacion"
            elif agente == "B":
                control.ajustar(p, "_b")
        activa = inicio <= i < fin
        if aplicar and i in (0, inicio, fin):
            aplicar(activa)
        d = p["perturbacion"] if activa else 0.
        fuerza_punta = p.get("fuerza", 0.) if activa else 0.
        pedido = u = 0.
        if estado == "completo":
            if canal is None:
                pedido = control.pedir(x, medida, z, consigna)
            else:
                pedido = canal.pedir(i, t, agente, x, medida, z)
                if pedido is None:
                    estado, pedido = "sin_mando", 0.
            if not isfinite(pedido):
                raise ValueError("El mando no es finito. Reduce las ganancias o el paso.")
            u = limitar(x, pedido) if limitar else max(-limite, min(limite, pedido))
        salida = (real-control.origen)*escala
        error = salida-consigna.posicion*escala if plan else planta.error(x)
        if plan and estado == "completo" and i < n:
            seguimiento.registrar(agente, t, error, pedido, u)
        energia = planta.energia(x)
        residuo = energia-e0-y[-2]+y[-1]
        max_residuo = max(max_residuo, abs(residuo))
        if i >= inicio and estado == "completo":
            errores.append(abs(error))
            saturados += abs(pedido-u) > 1e-9
            precision.acumular(medida-real, error_q, error_v, u, estimador, nis, x, d, fuerza_punta, medida2)
        if i % cada == 0 or i in (inicio, fin, cambio, n) or i in nudos or estado != "completo":
            sigma = estimador.sigma if estimador is not None else None
            z3 = None if perfil.observador == "Luenberger" else z[2]
            internos = []
            if tipo == "pendulo":
                internos = ([*estados[1:4], *estados[5:], estimador.par_estimado, control.v_modal,
                             medida2, estimador.innovacion2, estimador.fuerza_estimada] if precision.modal
                            else [None]*(len(MODALES)-1))
                internos.append(fuerza_punta)
            if plan:
                internos.extend([salida, *(valor*escala for valor in consigna)])
                if canal is not None and estado == "completo":
                    canal.publicar_salida(t, real-control.origen, x[VELOCIDAD[tipo]], u)
            filas.append([t, *x, error, pedido, u, d, z[0], z[1], z3, energia, *y[-2:], residuo,
                          medida, innovacion, sigma, error_q, error_v, control.integral,
                          control.memoria, nis, *internos, agente if estado == "completo" else None])
        if estado != "completo" or i == n:
            break
        entrada = entrada_eso(x, u) if entrada_eso else u-planta.sesgo
        control.avanzar(entrada, h)
        if estimador is None:
            z = observar(z, medida, entrada, control.b0, control.wo, h)
        elif precision.modal:
            estimador.predecir(u)
        else:
            aceleracion = control.b0*entrada
            if perfil.observador == "Luenberger":
                aceleracion += control.aceleracion_nominal(z[0])
            estimador.predecir(aceleracion)
            z = estimador.z
        for j in range(pasos):
            y = rk4(derivada, t+j*dt, y, dt)

    protocolo.finalizar(t, x, estado)
    medida = "m" if tipo == "bola" else "rad"
    columnas = ["t_s", *planta.columnas, "error_mm" if planta.unidad == "mm" else "error_deg",
                "pedido_Nm", "aplicado_Nm", "externo_Nm",
                f"z1_{medida}", f"z2_{medida}_s", f"z3_{medida}_s2",
                "energia_J", "trabajo_J", "disipacion_J", "residuo_J",
                f"medida_{medida}", f"innovacion_{medida}", f"sigma_{medida}",
                f"error_estimacion_{medida}", f"error_velocidad_{medida}_s",
                f"integral_{medida}_s", f"memoria_gpi_{medida}_s2", "nis"]
    if tipo == "pendulo":
        columnas.extend(MODALES)
    extra = {}
    if plan:
        sufijo = "mm" if tipo == "bola" else "deg"
        columnas.extend([f"salida_{sufijo}", f"consigna_{sufijo}",
                         f"vel_consigna_{sufijo}_s", f"acel_consigna_{sufijo}_s2"])
        extra.update(plan=protocolo.plan, seguimiento=seguimiento.resumen(error, estado == "completo"))
        for evento in protocolo.eventos:
            evento["consigna"] = plan.evaluar(evento["t_s"]).posicion*escala
        if canal is not None:
            extra["dds"] = canal.resumen()
    columnas.append("agente")
    metricas = _metricas(errores, saturados, h, 1., estado, max_residuo)
    metricas.update(precision.resumen())
    return dict(nombre=perfil.nombre(PLANTAS[tipo][1]), controlador=perfil.controlador,
                observador=perfil.observador,
                estimacion=_datos_estimador(perfil, estimador, control, h, p, escala),
                estado=estado, columnas=columnas, muestras=filas, eventos=protocolo.eventos,
                subpasos=pasos, paso_integracion_s=dt, b0_nominal=planta.b0,
                metricas=metricas, **extra)


def simular_banco(datos, intercambio=None):
    tipo, escenario, p, principal, referencia, plan = _validar(datos)
    planta = crear_planta(tipo, p)
    extra = {}
    if plan:
        extra["trayectoria"] = datos["trayectoria"]
    if "estrategia" in datos:
        from .agente_estrategia import elegir
        ia = elegir(tipo, escenario, p, plan, datos["estrategia"], intercambio)
        principal = Perfil(ia["eleccion"], ia["observador"])
        extra.update(estrategia=datos["estrategia"], agente_ia=ia)
    # Cada ensayo reinicializa dinámica, observador y misión.
    base = _ensayo(tipo, p, planta, referencia, escenario, intercambio, plan)
    activo = _ensayo(tipo, p, crear_planta(tipo, p), principal, escenario, intercambio, plan)
    ref = None if referencia.controlador == "CLASICO" else dict(
        controlador=referencia.controlador, observador=referencia.observador)
    return dict(planta=tipo, escenario=escenario, parametros=p, unidad=planta.unidad,
                transporte="ROS 2" if intercambio is not None else "Local",
                controlador=principal.controlador, observador=principal.observador,
                principal=principal.controlador, referencia=ref, comparador=base["nombre"],
                modelo=planta.extra, base=base, **{principal.controlador: activo}, **extra)
