from pathlib import Path

import joblib
import pandas as pd

raiz = Path(__file__).resolve().parent.parent
# Load only the local artifact produced by src/entrenar.py.
modelo = joblib.load(raiz / "models" / "modelo.joblib")

# Crear tres tramos de ejemplo.
tramos = pd.DataFrame([
    {
        "tramo_id": "NUEVO_001",
        "lluvia_7dias_mm": 100.0,
        "vegetacion_alta": 1,
        "fallas_12meses": 2,
        "dias_desde_mantenimiento": 500,
    },
    {
        "tramo_id": "NUEVO_002",
        "lluvia_7dias_mm": 10.0,
        "vegetacion_alta": 0,
        "fallas_12meses": 0,
        "dias_desde_mantenimiento": 30,
    },
    {
        "tramo_id": "NUEVO_003",
        "lluvia_7dias_mm": 140.0,
        "vegetacion_alta": 1,
        "fallas_12meses": 4,
        "dias_desde_mantenimiento": 700,
    },
])

# Seleccionar únicamente las variables que espera el modelo.
variables = [
    "lluvia_7dias_mm",
    "vegetacion_alta",
    "fallas_12meses",
    "dias_desde_mantenimiento",
]

# Calcular el riesgo de cada tramo.
tramos["riesgo_estimado"] = modelo.predict_proba(
    tramos[variables]
)[:, 1]

# Ordenar del mayor al menor riesgo.
ranking = tramos.sort_values(
    "riesgo_estimado",
    ascending=False,
)

print(ranking[["tramo_id", "riesgo_estimado"]].to_string(index=False))

# Guardar el ranking de los nuevos tramos.
destino = raiz / "reports" / "predicciones_nuevas.csv"
destino.parent.mkdir(parents=True, exist_ok=True)
ranking.to_csv(destino, index=False)

print(f"\nPredicciones guardadas en: {destino}")
