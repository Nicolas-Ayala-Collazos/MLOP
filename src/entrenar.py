import json
import joblib

from pathlib import Path

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# 1. Leer los datos.
raiz = Path(__file__).resolve().parent.parent
datos = pd.read_csv(raiz / "data" / "tramos_sinteticos.csv")

# 2. Separar las variables de entrada y el resultado a predecir.
variables = [
    "lluvia_7dias_mm",
    "vegetacion_alta",
    "fallas_12meses",
    "dias_desde_mantenimiento",
]

X = datos[variables]
y = datos["falla_proximos_7dias"]

# 3. Reservar el 20 % de los tramos para evaluar.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

# 4. Crear y entrenar el modelo.
modelo = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=1000),
)

modelo.fit(X_train, y_train)

# 5. Estimar la probabilidad de falla en los tramos de prueba.
probabilidades = modelo.predict_proba(X_test)[:, 1]

resultados = datos.loc[
    X_test.index,
    ["tramo_id", "falla_proximos_7dias"],
].copy()

resultados["riesgo_estimado"] = probabilidades
resultados = resultados.sort_values(
    "riesgo_estimado", ascending=False
)

# 6. Evaluar los 10 tramos con mayor riesgo.
seleccionados = resultados.head(10)

precision_10 = seleccionados["falla_proximos_7dias"].mean()
referencia_azar = y_test.mean()
fallas_detectadas = seleccionados["falla_proximos_7dias"].sum()
fallas_totales = y_test.sum()

print(f"Tramos de entrenamiento: {len(X_train)}")
print(f"Tramos de prueba: {len(X_test)}")
print("\nLos 10 tramos priorizados:")
print(seleccionados.to_string(index=False))

print(f"\nPrecision@10: {precision_10:.1%}")
print(f"Precisión esperada al azar: {referencia_azar:.1%}")
print(f"Fallas incluidas en la selección: {fallas_detectadas}")
print(f"Fallas fuera de la selección: {fallas_totales - fallas_detectadas}")

# 7. Crear las carpetas de salida.
carpeta_modelos = raiz / "models"
carpeta_reportes = raiz / "reports"

carpeta_modelos.mkdir(parents=True, exist_ok=True)
carpeta_reportes.mkdir(parents=True, exist_ok=True)

# 8. Guardar la pipeline entrenada.
ruta_modelo = carpeta_modelos / "modelo.joblib"
joblib.dump(modelo, ruta_modelo)

# 9. Guardar las métricas con tipos compatibles con JSON.
metricas = {
    "tramos_entrenamiento": int(len(X_train)),
    "tramos_prueba": int(len(X_test)),
    "precision_at_10": float(precision_10),
    "referencia_azar": float(referencia_azar),
    "fallas_detectadas": int(fallas_detectadas),
    "fallas_no_seleccionadas": int(fallas_totales - fallas_detectadas),
}

ruta_metricas = carpeta_reportes / "metricas.json"

with ruta_metricas.open("w", encoding="utf-8") as archivo:
    json.dump(metricas, archivo, indent=4)

# 10. Guardar el ranking completo de los tramos de prueba.
resultados.to_csv(
    carpeta_reportes / "ranking_prueba.csv",
    index=False,
)

print(f"\nModelo guardado en: {ruta_modelo}")
print(f"Métricas guardadas en: {ruta_metricas}")
