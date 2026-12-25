# MLOP | Mensajería Ligera y Orquestación Predictiva

[Read in English](README.md)

Prueba la [barra flexible rotacional](docs/barra-flexible-rotacional.md) para comparar el PD de base con la realimentación modal y exportar las curvas de posición, flexión y par.

**[Abrir el simulador 3D sin instalar nada](https://nicolas-ayala-collazos.github.io/MLOP/)** · [Lazos de control](https://nicolas-ayala-collazos.github.io/MLOP/lazos.html) · [Manual](https://nicolas-ayala-collazos.github.io/MLOP/manual.html) · [224 ensayos](https://nicolas-ayala-collazos.github.io/MLOP/ensayos.html)

Elige el brazo, la bola sobre viga, el péndulo doble o el cubo inercial. Ajusta una carga o una ganancia y pulsa **Simular ensayo**. Se abre un ejemplo inicial y los nuevos cálculos se ejecutan en tu navegador. Puedes compartir la dirección del ensayo o exportar sus datos. La web simula el relevo entre agentes. Para intercambiar mensajes por DDS sigue la [guía de ROS 2](docs/banco-ros2.md).

**[Prueba el relevo del brazo a los 2 s](https://nicolas-ayala-collazos.github.io/MLOP/?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO)** y compara ADRC, GPI, PID y realimentación de estados. En **ROS 2 y agentes** puedes ver la consigna, el par aplicado y la posición medida en cada tramo. Para probarlo con DDS, ejecuta `docker compose --profile ros2 up -d banco-ros2` y abre [el mismo recorrido local](http://127.0.0.1:8082/banco?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO). La [guía de trayectorias y agentes de IA](docs/trayectorias-ros2.md) explica cómo importar puntos y entrenar la estrategia con tus ensayos.

> **Empieza aquí:** [Ver el brazo con Docker](docs/docker-brazo.md) · [Demo ROS 2 Jazzy: Python ↔ Rust](docs/relevo-ros2-rust.md) · [Diagrama del relevo A → B](docs/flujo-mision.md) · [Cómo usar las skills](#skills-de-codex) · [Cómo contribuir](CONTRIBUTING.md)

¿Cómo sabes si dos agentes se coordinan bien cuando falla un canal? MLOP es un laboratorio reproducible para probar **qué mensajes se confirman, qué pasos deben detenerse y qué puede anticiparse sin inventar una confirmación**.

## El relevo en 10 segundos

![Robot simulado: A pierde el enlace en el cruce. Si B confirma la posición, toma el desvío hasta la misma meta. Si no la confirma, el robot se queda quieto.](docs/assets/relevo-robot-ros2.gif)

Animación didáctica generada a partir de dos corridas de la simulación Python; no es una grabación de hardware ni una prueba de DDS. Para repetir el intercambio real de mensajes, sigue la [demo Python ↔ Rust en ROS 2 Jazzy](docs/relevo-ros2-rust.md).

## Pruébalo en un comando

Con Docker y Compose activos, desde la raíz del repositorio:

```bash
docker compose up --build
```

Abre http://localhost:8080 para ver el brazo en 3D con el relevo entre Python y Rust. No necesitas instalar ROS 2, Rust ni hardware. Detalles y escenarios: [ver el brazo con Docker](docs/docker-brazo.md).

![Visor Docker: Python (azul) mueve el brazo, luego Rust (verde) toma el relevo por DDS y confirma dos pasos hasta que el brazo llega a 60°.](docs/assets/visor-brazo-ros2.gif)

Lo que ves en http://localhost:8080 en la corrida por defecto `fallo`. Los cuadros salen del propio código de dibujo del visor con la telemetría de una corrida real del contenedor (nodo ROS 2 Jazzy y agente Rust por DDS). Es solo simulación; no hay motores conectados.

## Qué incluye

- **Dialecto de grados:** los agentes se pasan el turno con mensajes compactos, como `90°` para «captura validada».
- **Pronóstico auditable:** un tensor anticipa el próximo grado y registra la predicción por separado de la confirmación real.
- **Prueba de rutas:** el [laboratorio de enlaces](docs/red-comunicacion.md) compara enlace directo, respaldo y aislamiento.
- **Interoperabilidad:** A y el robot simulado ejecutan Python; B ejecuta Rust nativo y usa los mismos tópicos de ROS 2 Jazzy.
- **Revisión:** un mensaje no puede cambiar la meta ni contradecir la ruta autorizada. Se pide un reenvío explícito; si el desvío persiste, la simulación se detiene.
- **Relevo de misión:** en la [demo del robot](examples/ros2/README.md), el agente B recupera la posición y completa el desvío sin actuar sobre predicciones no confirmadas.

## El mismo relevo con un brazo robótico

![Brazo 3D: A recoge una pieza, el brazo hace una pausa cuando se pierde el enlace, y B confirma la posición antes de dejar la pieza en la estación verde.](docs/assets/relevo-brazo-blender.gif)

[Escena renderizada en Blender y pasos para regenerar el GIF](docs/brazo-blender.md). Es una animación del concepto; no controla un brazo real ni ejecuta ROS 2.

[ADRC en una articulación simulada](docs/adrc-brazo.md): compara cuánto se desvía ante una carga y por qué el controlador local no decide el relevo.

## Paquete del brazo: CAD, ROS 2, ADRC y Rust

[mlop_brazo](docs/paquete-brazo.md) reúne el diseño paramétrico en OpenSCAD, el modelo URDF y un nodo ROS 2 Jazzy que publica la posición de una articulación simulada. El agente en Rust usa DDS para tomar el relevo; el controlador ADRC local confirma el movimiento antes de avanzar al siguiente punto.

El visor Docker muestra en 3D las mallas del paquete con el ángulo medido en la simulación. Consulta el [manual de planta, ADRC y agentes](docs/aplicacion-adrc-agentes.md) y la [skill para reproducir la demo](.agents/skills/mlop-reproducir-brazo-docker/SKILL.md).

Para estudiar el controlador paso a paso: [ADRC desde cero, lazos y valores propios](docs/adrc-desde-cero.md).

## ¿Por qué MLOP?

**Mensajería Ligera** porque intercambiamos códigos cortos sin perder la información necesaria. **Orquestación Predictiva** porque un grafo limita las transiciones válidas y un tensor anticipa la próxima acción, sin sustituir la confirmación del receptor. Si se interrumpe el canal, el agente de respaldo verifica el estado antes de reanudar o detener la misión.

**MLOP no es una abreviación de MLOps** (*Machine Learning Operations*). MLOps es la disciplina de operar modelos de aprendizaje automático. MLOP se centra en la comunicación entre agentes, no en operar modelos de aprendizaje automático.

## Reproduce la demo

Python 3.12. Desde la raíz del repositorio (en Windows, usa `$env:PYTHONUTF8 = "1"` antes de ejecutar las pruebas):

```bash
python -m venv .venv
# Activa el entorno: Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

La simulación Python funciona sin instalar ROS 2. Para probar el intercambio real de mensajes entre procesos Python y Rust, sigue la [guía de ROS 2 Jazzy](docs/relevo-ros2-rust.md).

## Comunicación entre agentes: dialecto de grados

Ejecuta `python src/demo_agentes.py` para seguir una captura ficticia con tres roles locales: generador, validador y priorizador. Se pasan el turno mediante **0° → 90° → 180°**; **270°** detiene la corrida cuando falla una etapa. El resultado queda en `reports/mensajes_grados.jsonl` para revisión. Un tensor pequeño estima el siguiente grado antes de cada etapa; el pronóstico queda en `reports/predicciones_grados.jsonl` y no reemplaza el mensaje confirmado. Son roles deterministas, no agentes LLM.

Consulta el [diccionario y formato de mensajes](docs/dialecto-grados.md) para que otra implementación pueda hablar el mismo dialecto.

## Prueba de comunicación con una red de comunicación ficticia

`python src/simular_red.py` simula el camino de los mensajes entre agentes, retira enlaces lógicos y prueba el respaldo. Un tensor registra entregas, pérdidas de ruta y pasos no intentados; sus conteos permiten elegir una política para la siguiente corrida. Consulta [escenarios, diagrama y resultados](docs/red-comunicacion.md). Los tiempos y fallos son simulados.

## Ejemplo de robótica con ROS 2

Un robot de inspección ficticio ilustra cómo publicar los eventos de la red de comunicación en un tópico de ROS 2 y observar el uso del respaldo o la parada lógica. Sigue el [ejemplo de inspección](examples/ros2/README.md); incluye un modo seco sin ROS 2.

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

## Ayuda a probar MLOP

> [!TIP]
> **Buscamos testers.** Ejecuta la demo en tu equipo y [comparte el resultado](docs/reproduccion-externa.md), aunque todo funcione. Los reportes desde Windows, macOS, placas ARM y otras instalaciones de ROS 2 son los más útiles ahora.

## Contribuciones

Revisa [CONTRIBUTING.md](CONTRIBUTING.md) para reproducir un problema o proponer una mejora usando únicamente ejemplos sintéticos. Los issues con la etiqueta [good first issue](https://github.com/Nicolas-Ayala-Collazos/MLOP/labels/good%20first%20issue) son un buen punto de partida. Sigue el [código de conducta](CODE_OF_CONDUCT.md).

## Cita MLOP

Si MLOP te sirve en un curso o una investigación, usa el botón **Cite this repository** de GitHub o el archivo [CITATION.cff](CITATION.cff). Las notas de cada versión están en el [registro de cambios](CHANGELOG.md).

## Laboratorio ADRC interactivo

En el [banco de dinámica 3D](docs/banco-dinamica.md) puedes ensayar el brazo,
la bola sobre viga, el péndulo doble y el cubo inercial. Compara ADRC, GPI, PID
y realimentación de estados y reproduce el relevo entre agentes. Ejecuta
`python -m lab_adrc.servidor` y abre [el banco local](http://127.0.0.1:8081/banco).
Para usar DDS, ejecuta `docker compose --profile ros2 up banco-ros2` y abre
[el banco con ROS 2 Jazzy](http://127.0.0.1:8082/banco).

### Del modelo al control

1. Estudia [la planta abierta y el lazo cerrado de cada mecanismo](docs/lazos-control.md). En la [guía interactiva](http://127.0.0.1:8081/lazos) compara las curvas, lee las funciones de transferencia y consulta sus coeficientes.
2. Sigue el [taller del ESO](docs/implementacion-eso.md) para calcular una actualización a mano y verificar el par aplicado durante el relevo.
3. Contrasta [ADRC, GPI, PID y estados](docs/control-observadores.md#funciones-nominales-de-control) y repite los [cuatro ejemplos con observadores](docs/control-observadores.md#cuatro-ensayos-con-observadores-distintos).

Para guardar las curvas sin conexión, ejecuta `python -m lab_adrc.lazos --html reports/lazos-control.html` y abre el archivo generado.

La [guía de controladores y observadores](docs/control-observadores.md) incluye
ejemplos con ruido, ESO, Luenberger y Kalman. Para ver qué cambia al añadir un
segundo sensor, abre [el péndulo con GPI y Kalman FEM](http://127.0.0.1:8081/banco?planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=GPI/Kalman%20FEM&ruido=0.02&fuerza=0.02&senal=flexion1).

### Ensayo original de una articulación

Compara PD y ADRC en un brazo rígido simulado. Ajusta carga, gravedad, viscosidad,
perturbación y parámetros de control; revisa las curvas y descarga el CSV.
Desde la raíz: `docker compose --profile lab up --build lab-adrc` y abre
`http://localhost:8081`. [Guía y experimentos](docs/lab-adrc.md).

## Mantenimiento y asistencia de IA

Nicolás Ayala Collazos mantiene MLOP y define su dirección técnica. Herramientas de IA, entre ellas OpenAI Codex, apoyan el diseño, la documentación y los ejemplos. El proyecto usa simulaciones reproducibles y pruebas automatizadas para comprobar los cambios.
