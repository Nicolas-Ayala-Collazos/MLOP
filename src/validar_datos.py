from pathlib import Path

import pandas as pd

raiz = Path(__file__).resolve().parent.parent
archivo = raiz / "data" / "tramos_sinteticos.csv"

datos = pd.read_csv(archivo)

# Detenemos el programa si los datos incumplen estas condiciones.
if not (len(datos) > 0):
    raise ValueError("El archivo no contiene filas")
if not (not datos.isna().any().any()):
    raise ValueError("Hay valores vacíos")
if not (datos["tramo_id"].is_unique):
    raise ValueError("Hay identificadores duplicados")

if not (datos["lluvia_7dias_mm"].between(0, 150).all()):
    raise ValueError("Hay valores de lluvia fuera del rango esperado")

if not (datos["vegetacion_alta"].isin([0, 1]).all()):
    raise ValueError("Vegetación debe ser 0 o 1")

if not ((datos["fallas_12meses"] >= 0).all()):
    raise ValueError("Hay conteos negativos de fallas")

if not (datos["dias_desde_mantenimiento"].between(0, 730).all()):
    raise ValueError("Hay días de mantenimiento fuera del rango esperado")

if not (datos["falla_proximos_7dias"].isin([0, 1]).all()):
    raise ValueError("La variable objetivo debe ser 0 o 1")

if not (datos["falla_proximos_7dias"].nunique() == 2):
    raise ValueError("Necesitamos ejemplos con falla y sin falla")

print("Validación superada")
print(f"Filas: {len(datos)}")
print(f"Porcentaje con falla: {datos['falla_proximos_7dias'].mean():.1%}")
