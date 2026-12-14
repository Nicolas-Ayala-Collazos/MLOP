from pathlib import Path

import numpy as np
import pandas as pd

# Generador aleatorio reproducible.
rng = np.random.default_rng(seed=42)

cantidad = 200

# Variables disponibles al momento de evaluar cada tramo.
datos = pd.DataFrame({
    "tramo_id": [f"TRAMO_{i:03d}" for i in range(1, cantidad + 1)],
    "lluvia_7dias_mm": rng.uniform(0, 150, cantidad).round(1),
    "vegetacion_alta": rng.integers(0, 2, cantidad),
    "fallas_12meses": rng.poisson(1, cantidad),
    "dias_desde_mantenimiento": rng.integers(0, 731, cantidad),
})

# Regla inventada para simular el riesgo: no es un modelo real.
puntaje = (
    -3
    + 0.012 * datos["lluvia_7dias_mm"]
    + 0.9 * datos["vegetacion_alta"]
    + 0.4 * datos["fallas_12meses"]
    + 0.001 * datos["dias_desde_mantenimiento"]
)

probabilidad = 1 / (1 + np.exp(-puntaje))

# Simulamos si ocurre una falla durante los siguientes 7 días.
datos["falla_proximos_7dias"] = rng.binomial(1, probabilidad)

# Guardamos el CSV dentro de la carpeta data del proyecto.
raiz = Path(__file__).resolve().parent.parent
destino = raiz / "data" / "tramos_sinteticos.csv"
destino.parent.mkdir(parents=True, exist_ok=True)
datos.to_csv(destino, index=False)

print(datos.head())
print(f"\nTramos generados: {len(datos)}")
print(f"Tramos con falla simulada: {datos['falla_proximos_7dias'].sum()}")
print(f"Archivo guardado en: {destino}")
