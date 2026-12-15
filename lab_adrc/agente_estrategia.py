"""Agente de estrategia. Aprende de ensayos simulados y decide entre misiones."""

from functools import lru_cache
import json
from math import dist
import os
from pathlib import Path

from .trayectorias import AMPLITUDES, escala

LEYES = ("ADRC", "GPI", "PID", "ESTADOS")
K = 5
MODELO = Path(__file__).with_name("experiencia.json")
# Las desviaciones normalizadas distinguen ensayos con la misma consigna y
# distinta dinámica. Los campos de otros mecanismos valen cero.
FISICA = ("masa", "longitud", "carga", "lado", "masa_lineal", "masa_lineal2", "masa_bola",
          "viscosidad", "friccion", "viscosidad2", "friccion2", "resorte", "suspension",
          "suspension2", "EI", "EI2", "zeta", "elementos", "fuerza", "fuerza_x", "fuerza_z",
          "inercia_rueda", "velocidad_max", "angulo_inicial", "objetivo", "paso_ms", "instante")
CAMBIO_B = ("wo_b", "escala_b0_b", "factor_gpi_b", "factor_i_b")
ATRIBUTOS = ("referencia_0", "referencia_25", "referencia_50", "referencia_75", "referencia_100",
             "velocidad", "par_externo", "ruido", "gravedad", "wc", "wo", "wc_b", "duracion",
             "gpi", "pid", "limite", "ganancia_entrada", "relevo", *FISICA, *CAMBIO_B)


def describir(tipo, p, plan, escenario="fallo"):
    """Características observables antes del ensayo. Sin error ni resultado futuro."""
    from .banco import campos

    rangos = campos(tipo)

    def desviacion(k, base=None):
        if k not in p:
            return 0.
        defecto, bajo, alto = rangos[k][:3]
        return (p[k] - (defecto if base is None else base)) / (alto-bajo)

    t = p["duracion"]
    relevo = escenario == "fallo"
    muestras = [plan.evaluar(t*i/32) for i in range(33)]
    factor = escala(tipo)/AMPLITUDES[tipo]
    centro = p.get("objetivo", 0.)/AMPLITUDES[tipo]
    return [*[.5*(r.posicion*factor-centro) for r in muestras[::8]],
            max(abs(r.velocidad) for r in muestras)*factor/4,
            3*p["perturbacion"]/p["limite"], p["ruido"]/(1. if tipo == "bola" else .2),
            p["gravedad"]/9.81, p["wc"]/6, p["wo"]/25, (p["wc_b"] if relevo else p["wc"])/6, t/4,
            p["factor_gpi"], p["factor_i"], p["limite"], p["escala_b0"],
            p["relevo"]/t if relevo else 1., *(desviacion(k) for k in FISICA),
            *(desviacion(k, p[k[:-2]]) if relevo else 0. for k in CAMBIO_B)]


def leer_modelo(ruta):
    """Verifica la memoria antes de emplearla en un ensayo o de ampliarla."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("No se pudo abrir la memoria del agente de estrategia") from exc
    if (not isinstance(datos, dict) or datos.get("atributos") != list(ATRIBUTOS)
            or datos.get("k") != K or datos.get("leyes") != list(LEYES)
            or datos.get("observador") != "ESO" or not isinstance(datos.get("ejemplos"), dict)
            or datos["ejemplos"].keys() != AMPLITUDES.keys()):
        raise ValueError("El modelo de estrategias requiere volver a entrenarse")
    for filas in datos["ejemplos"].values():
        if not isinstance(filas, list) or len(filas) < K:
            raise ValueError("Faltan ensayos de entrenamiento en la memoria")
        for par in filas:
            if (not isinstance(par, list) or len(par) != 2 or par[1] not in LEYES
                    or not isinstance(par[0], list) or len(par[0]) != len(ATRIBUTOS)
                    or any(type(v) not in (float, int) or not -1e9 <= v <= 1e9 for v in par[0])):
                raise ValueError("Hay un ejemplo de entrenamiento incompatible")
    return datos


@lru_cache(maxsize=1)
def _ejemplos(ruta):
    return leer_modelo(ruta)["ejemplos"]


def modelo():
    # El usuario del proceso decide la memoria. La API nunca acepta una ruta.
    return _ejemplos(os.getenv("MLOP_EXPERIENCIA") or MODELO)


def predecir(tipo, vector, muestras=None):
    """Votación por distancia entre vecinos de la misma planta, con desempate fijo."""
    ejemplos = (modelo() if muestras is None else muestras)[tipo]
    vecinos = sorted((dist(vector, x), i, ley) for i, (x, ley) in enumerate(ejemplos))[:K]
    if not vecinos:
        raise ValueError("No hay experiencias para esta planta")
    votos = dict.fromkeys(LEYES, 0.)
    for distancia, _, ley in vecinos:
        votos[ley] += 1/max(distancia, 1e-9)
    total = sum(votos.values())
    return dict(metodo="k-NN", k=len(vecinos), entrenamiento=len(ejemplos),
                personalizado=muestras is None and bool(os.getenv("MLOP_EXPERIENCIA")),
                prediccion=max(votos, key=votos.get), peso={k: v/total for k, v in votos.items()},
                distancia_min=vecinos[0][0], observador="ESO",
                vecinos=[dict(indice=i, distancia=d, ley=ley) for d, i, ley in vecinos])


def contrastar(tipo, escenario, p, plan, leyes=LEYES):
    """Cuatro copias virtuales sin DDS. El ganador debe terminar la misión."""
    from .banco import _ensayo, crear_planta
    from .control_banco import Perfil

    pruebas = []
    for ley in leyes:
        try:
            r = _ensayo(tipo, p, crear_planta(tipo, p), Perfil(ley, "ESO"), escenario, None, plan)
            m = r["seguimiento"]
            pruebas.append(dict(ley=ley, estado=r["estado"], rms=m["rms"],
                                par_rms_Nm=m["esfuerzo_rms_Nm"], saturacion_pct=m["saturacion_pct"]))
        except (ValueError, OverflowError) as error:
            pruebas.append(dict(ley=ley, estado="invalido", detalle=str(error),
                                rms=None, par_rms_Nm=None, saturacion_pct=None))
    aptas = [f for f in pruebas if f["estado"] == "completo" and f["rms"] is not None]
    elegida = min(aptas, key=lambda f: (f["rms"], f["par_rms_Nm"]))["ley"] if aptas else None
    return elegida, pruebas


def elegir(tipo, escenario, p, plan, modo, intercambio=None):
    vector = describir(tipo, p, plan, escenario)
    consulta = getattr(intercambio, "consultar_ia", None)
    resultado = consulta(tipo, vector) if consulta else predecir(tipo, vector)
    if resultado is None:
        raise ValueError("Sin respuesta del agente de estrategia por ROS 2")
    resultado.update(modo=modo, transporte="ROS 2" if consulta else "Local",
                     eleccion=resultado["prediccion"], atributos=dict(zip(ATRIBUTOS, vector)))
    if modo == "ia" and escenario != "aislado":
        valida, ensayos = contrastar(tipo, escenario, p, plan, (resultado["prediccion"],))
        resultado["comprobacion"] = ensayos[0]
        if not valida:
            resultado["respaldo"] = True
    if modo == "comparar" or resultado.get("respaldo"):
        ganadora, pruebas = contrastar(tipo, escenario, p, plan)
        if not ganadora:
            raise ValueError("Ninguna ley completó el recorrido. Revisa los límites o ensaya en modo manual.")
        resultado.update(eleccion=ganadora, pruebas=pruebas)
    return resultado
