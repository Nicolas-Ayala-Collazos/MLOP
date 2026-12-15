"""Operaciones del simulador compartidas por HTTP y el proceso web de Pyodide."""

import json

from .banco import configuracion, simular_banco
from .cubo import CUBO_AJUSTES, simular_cubo
from .modelo import simular
from .plantas_fem import AJUSTES, CAMPOS, simular_fem

LECTURAS = ("/api/lazos", "/api/banco/config", "/api/cubo/config", "/api/fem/config")
ENSAYOS = ("/api/simular", "/api/fem", "/api/cubo", "/api/banco")
LIMITE_BYTES = 4096


def consultar(ruta, ros2=False):
    if ruta == "/api/lazos":
        from .lazos import ejemplos
        return ejemplos()
    if ruta == "/api/banco/config":
        return {"plantas": configuracion(), "ros2": ros2}
    if ruta == "/api/cubo/config":
        return CUBO_AJUSTES
    if ruta == "/api/fem/config":
        return {"rangos": AJUSTES, "campos": CAMPOS}
    raise ValueError("Consulta desconocida")


def calcular(ruta, datos, intercambio=None):
    if ruta == "/api/banco":
        return simular_banco(datos, intercambio)
    if ruta == "/api/fem":
        if (not isinstance(datos, dict) or set(datos) != {"planta", "parametros"}
                or not isinstance(datos["planta"], str)):
            raise ValueError("Especifica planta y parametros")
        return simular_fem(datos["planta"], datos["parametros"])
    if ruta == "/api/cubo":
        return simular_cubo(datos)
    if ruta == "/api/simular":
        return simular(datos)
    raise ValueError("Ensayo desconocido")


def calcular_json(ruta, cuerpo):
    """Puente del navegador. Recibe datos JSON, nunca instrucciones de Python."""
    try:
        if not 0 < len(cuerpo.encode("utf-8")) <= LIMITE_BYTES:
            raise ValueError("Tamaño de configuración inválido")
        resultado = calcular(ruta, json.loads(cuerpo))
        return json.dumps(resultado, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (ValueError, OverflowError, TimeoutError, RecursionError) as error:
        return json.dumps({"error": str(error)}, ensure_ascii=False)
