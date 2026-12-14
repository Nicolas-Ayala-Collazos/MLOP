# MLOP | Mensajería Ligera y Orquestación Predictiva

> **Empieza aquí:** [Demo Python ↔ Rust](docs/relevo-ros2-rust.md) · [Diagrama del relevo A → B](docs/flujo-mision.md) · [Cómo usar las skills](#skills-de-codex) · [Cómo contribuir](CONTRIBUTING.md)

¿Cómo sabes si dos agentes se coordinan bien cuando falla un canal? MLOP es un laboratorio reproducible para probar **qué mensajes se confirman, qué pasos deben detenerse y qué puede anticiparse sin inventar una confirmación**.

- **Dialecto de grados:** los agentes se pasan el turno con mensajes compactos, como `90°` para «datos validados».
- **Pronóstico auditable:** un tensor anticipa el próximo grado y registra la predicción por separado de la confirmación real.
- **Prueba de rutas:** el [laboratorio de red radial](docs/red-comunicacion.md) compara enlace directo, respaldo y aislamiento.
- **Interoperabilidad:** A y el robot simulado ejecutan Python; B ejecuta Rust nativo y usa los mismos tópicos de ROS 2 Jazzy.
- **Revisión:** un mensaje no puede cambiar la meta ni contradecir la ruta autorizada. Se pide un reenvío explícito; si el desvío persiste, la simulación se detiene.
- **Relevo de misión:** en la [demo del robot](examples/ros2/README.md), el agente B recupera la posición y completa el desvío sin actuar sobre predicciones no confirmadas.

El caso de ejemplo es un flujo MLOps para priorizar inspecciones de **200 tramos ficticios** con una regresión logística. No se conecta a sistemas eléctricos, no utiliza datos reales y no requiere GPU ni claves de API.

**English summary:** MLOP is a Spanish acronym for *Lightweight Messaging and Predictive Orchestration*. It is a reproducible agent-communication testbed. A compact protocol separates predicted next messages from confirmed handoffs, using a synthetic grid-inspection workflow as the example. It is not a production grid tool.

## ¿Por qué MLOP?

**Mensajería Ligera** porque intercambiamos códigos cortos sin perder la información necesaria. **Orquestación Predictiva** porque un grafo limita las transiciones válidas y un tensor anticipa la próxima acción, sin sustituir la confirmación del receptor. Si se interrumpe el canal, el agente de respaldo verifica el estado antes de reanudar o detener la misión.

**MLOP no es una abreviación de MLOps** (*Machine Learning Operations*). MLOps es la disciplina de operar modelos de aprendizaje automático; aquí es uno de los casos de ejemplo. El foco de MLOP es cómo se comunican y coordinan los agentes.

## Reproduce la demo

Python 3.12. Desde la raíz del repositorio (en Windows, usa `$env:PYTHONUTF8 = "1"` antes de ejecutar las pruebas):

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

## Demostración rápida: recuperar una orden o detenerse

```bash
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10 --sin-reintento
```

En el primer caso se retransmite la orden y el agente B lleva al robot simulado a la meta. En el segundo no se ejecuta la orden perdida y el robot se queda en el cruce. **La misión corre como una simulación Python**; el adaptador opcional para ROS 2 permite observarla, no controla un robot real.

En una traza sintética de 14 mensajes, la medición con `o200k_base` pasó de **689 tokens** (JSON original) a **322** (códigos compactos) y **296** (compresión predictiva), sin incluir retransmisiones. Para repetir el conteo, instala opcionalmente `tiktoken` y ejecuta `python examples/ros2/lenguaje_grafo.py`. No es una estimación de ahorro para otros modelos o misiones.

## Skills de Codex

Una **skill** es una guía que Codex puede reutilizar al trabajar en este repositorio. No es un nodo ROS 2 ni se ejecuta sola. Las guías viven en `.agents/skills/` y se pueden revisar como cualquier otro archivo de código.

| Skill | Cuándo usarla |
| --- | --- |
| [`mlop-verificar-mision`](.agents/skills/mlop-verificar-mision/SKILL.md) | Cuando cambias el movimiento, el contrato de mensajes o el códec. Repite pérdidas, reintentos y paradas, y separa predicciones de hechos confirmados. |
| [`mlop-probar-relevo-ros2`](.agents/skills/mlop-probar-relevo-ros2/SKILL.md) | Cuando cambias el relevo entre Python y Rust. Explica cómo ejecutar ambos procesos con Jazzy y comprobar las órdenes aceptadas por el robot simulado. |

Desde la raíz del repo, en Codex CLI puedes invocar una por nombre. Por ejemplo: `$mlop-probar-relevo-ros2 Comprueba el relevo y la parada por aislamiento.` Sigue los [pasos del ejemplo](docs/relevo-ros2-rust.md) si prefieres ejecutar la prueba manualmente.

## Contribuciones

Revisa [CONTRIBUTING.md](CONTRIBUTING.md) para reproducir un problema o proponer una mejora usando únicamente ejemplos sintéticos.
