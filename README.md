# MLOP | Banco de pruebas para comunicación entre agentes

¿Cómo sabes si dos agentes se coordinan bien cuando falla un canal? MLOP es un laboratorio reproducible para probar **qué mensajes se confirman, qué pasos deben detenerse y qué puede anticiparse sin inventar una confirmación**.

- **Dialecto de grados:** los agentes se pasan el turno con mensajes compactos, como `90°` para «datos validados».
- **Pronóstico auditable:** un tensor anticipa el próximo grado y registra la predicción por separado de la confirmación real.
- **Prueba de rutas en revisión:** el [laboratorio de la red radial](https://github.com/Nicolas-Ayala-Collazos/MLOP/pull/1) compara enlace directo, respaldo y aislamiento.

El caso de ejemplo es un flujo MLOps para priorizar inspecciones de **200 tramos ficticios** con una regresión logística. No se conecta a sistemas eléctricos, no utiliza datos reales y no requiere GPU ni claves de API.

**English summary:** A reproducible agent-communication testbed. A compact protocol separates predicted next messages from confirmed handoffs, using a synthetic grid-inspection workflow as the example. It is not a production grid tool.

## Reproduce la demo

Python 3.12. Desde la raíz del repositorio:

```bash
python -m venv .venv
# Activa el entorno: Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python src/generar_datos.py
python src/validar_datos.py
python src/entrenar.py
python src/predecir.py
python -m unittest discover -s tests -v
```

`reports/metricas.json` contiene las métricas; `reports/ranking_prueba.csv` y `reports/predicciones_nuevas.csv` contienen el ranking de evaluación y los tres ejemplos de inferencia. `models/modelo.joblib` se genera localmente; carga únicamente artefactos de confianza.

## Qué se mide

| Resultado en una corrida sintética | Valor |
| --- | ---: |
| Tramos para entrenamiento / prueba | 160 / 40 |
| Fallas simuladas dentro del top 10 | 5 de 10 |
| Precision@10 | 50 % |
| Precision@10 esperada al seleccionar al azar | 30 % |

El modelo usa lluvia reciente, vegetación, conteo histórico de fallas y días desde mantenimiento. El escalado se ajusta solo con el conjunto de entrenamiento. El resultado corresponde a una semilla fija y un solo conjunto de prueba: **no mide el desempeño sobre una red real**. Antes de cualquier validación operativa harían falta datos autorizados, evaluación temporal y análisis de calibración.

## Comunicación entre agentes: dialecto de grados

Ejecuta `python src/demo_agentes.py` para correr la misma demo con tres agentes locales: generador, validador y priorizador. Se pasan el turno mediante **0° → 90° → 180°**; **270°** detiene la corrida cuando falla una etapa. El resultado queda en `reports/mensajes_grados.jsonl` para revisión. Un tensor pequeño estima el siguiente grado antes de cada etapa; el pronóstico queda en `reports/predicciones_grados.jsonl` y no reemplaza el mensaje confirmado. Son roles deterministas, no agentes LLM.

Consulta el [diccionario y formato de mensajes](docs/dialecto-grados.md) para que otra implementación pueda hablar el mismo dialecto.

## Prueba de comunicación con una red radial ficticia

`python src/simular_red.py` simula el camino de los mensajes entre agentes, retira enlaces lógicos y prueba el respaldo. Un tensor registra entregas, pérdidas de ruta y pasos no intentados; sus conteos permiten elegir una política para la siguiente corrida. Consulta [escenarios, diagrama y resultados](docs/red-comunicacion.md). No es un simulador eléctrico ni se conecta a infraestructura real.

## Ejemplo de robótica con ROS 2

Un robot de inspección ficticio ilustra cómo publicar los eventos de la red radial en un tópico de ROS 2 y observar el uso del respaldo o la parada lógica. Sigue el [ejemplo de inspección](examples/ros2/README.md); incluye un modo seco sin ROS 2.

## Contribuciones

Revisa [CONTRIBUTING.md](CONTRIBUTING.md) para reproducir un problema o proponer una mejora usando únicamente ejemplos sintéticos.
