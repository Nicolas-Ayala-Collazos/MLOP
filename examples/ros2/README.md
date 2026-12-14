# Ejemplo ROS 2: recuperar el recorrido de un robot

Para ver cómo se reparten las decisiones entre los agentes, consulta el [diagrama del relevo y su guía de verificación](../../docs/flujo-mision.md).

## Demo principal: el agente B termina el movimiento

El **agente A** lleva el robot de `inicio` a `cruce`. La misión original era `inicio → cruce → directo → meta`. Si A pierde comunicación, **B pide la posición al robot por un canal alterno simulado**, vuelve a calcular una ruta que evite el tramo no disponible y conserva la misma meta: `cruce → desvío → meta`.

```mermaid
flowchart LR
  I[Inicio] --> C[Cruce]
  C --> D[Paso directo]
  D --> M[Meta]
  C -. alternativa .-> R[Desvío]
  D -. alternativa si ya cruzó .-> R
  R --> M
```

- **Enlace perdido:** B verifica que el robot quedó en el cruce y toma el desvío.
- **Confirmación perdida:** el robot sí llegó al paso directo, pero A no lo sabía. B verifica dónde está antes de replantear; no repite el paso.
- **Sin confirmación de posición o sin camino:** el robot simulado se detiene en el cruce; no se emite éxito.

La pérdida de comunicación y el bloqueo de una ruta son condiciones diferentes. Para probar un cambio de ruta la demo simula ambas; si solo se pierde el enlace, una ruta física podría seguir siendo viable. El protocolo `movimiento/1` registra `0°` (pose confirmada), `90°` (ruta propuesta), `180°` (llegada confirmada) y `270°` (incidencia o parada). No reutiliza a escondidas los significados del protocolo de datos.

```bash
python examples/ros2/movimiento.py --escenario perdida_enlace
python examples/ros2/movimiento.py --escenario ack_perdido
python examples/ros2/movimiento.py --escenario sin_pose
```

Con Jazzy activo y `geometry_msgs` instalado, añade `--ros` para publicar el recorrido simulado. En RViz puedes usar el marco fijo `map` y una visualización Pose enlazada a `/mlop/movimiento/demo_pose`. El tópico `/mlop/movimiento/eventos` muestra el intercambio entre los roles A y B. Es una reproducción por puntos en un nodo visualizador; no ejecuta dos planificadores ROS independientes, no usa Nav2 y no emite órdenes de motor.

## Lenguaje de grafo y compresión predictiva

El grafo indica las transiciones válidas, por ejemplo `orden_de_paso → paso_simulado`. Un tensor **fase (A/B) × acción anterior × próxima acción** aprende frecuencias de trazas ficticias y anticipa la acción siguiente. El emisor omite el nombre de la acción **solo si la acción que va a enviar coincide con la predicción compartida**. En otro caso envía su código explícito. Cada paquete conserva versión, secuencia y estado previo; se reconstruyen todos los campos de la traza.

```bash
python examples/ros2/lenguaje_grafo.py
python examples/ros2/lenguaje_grafo.py --escenario perdida_enlace --perder-paquete 4
```

La prueba descarta un paquete: el receptor **rechaza el siguiente** sin avanzar, recibe la retransmisión explícita del faltante y luego continúa. No convierte un pronóstico en una orden. El informe compara JSON original, compacto explícito y compacto predictivo por bytes UTF-8; también muestra tokens `o200k_base` si `tiktoken` y la codificación están disponibles localmente. La simulación es una prueba de ida y vuelta con las mismas familias de escenarios que alimentan el tensor, no una medición de generalización.

Además de comparar trazas, el modo integrado **usa el canal antes de cada paso de la misión simulada**. El robot solo cambia de punto después de recibir su orden. Si se pierde el paquete de cambio de tramo, puede retransmitirse una vez con código explícito; sin confirmación, la misión se detiene.

```bash
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10 --sin-reintento
```

La primera corrida recupera la orden del desvío y llega a la meta. Sin reintento, no confirma ni ejecuta ese paso. Si se pierde una confirmación *después* de un paso, el informe separa la posición real del simulador de la última posición confirmada por el canal.

Este códec opera sobre una **misión simulada**. La prueba usa un solo flujo ordenado con una versión de modelo compartida, no un protocolo de transporte desplegado ni protección frente a remitentes maliciosos. No está conectado a Nav2 ni autoriza movimiento físico.

## Revisión acotada de mensajes y objetivo

Antes de aceptar una orden, la guardia coteja **la meta original**, el siguiente paso de la ruta aceptada, el agente que tiene el turno y la última pose confirmada. Cambiar de ruta no cambia la meta. Si un mensaje contradice esos datos, no adelanta la secuencia: pide **un solo reenvío explícito**. Si el segundo mensaje sigue contradiciendo la misión, se detiene sin ejecutar la orden ni declarar llegada.

```bash
python examples/ros2/lenguaje_grafo.py --integrado --desviar meta
python examples/ros2/lenguaje_grafo.py --integrado --desviar orden --persistente
```

La primera prueba inyecta una ruta con otra meta, rechaza ese paquete y acepta la ruta original retransmitida. La segunda inyecta dos veces un paso distinto al plan: el robot se queda en el cruce. El resultado registra cada revisión en `revisiones`. Son reglas explícitas para mensajes estructurados simulados; no evalúan intención en lenguaje libre ni autentican a remitentes reales.

## Demo complementaria: observar los mensajes de inspección

Imagina un robot terrestre en una pista de práctica. La cámara captura una **etiqueta ficticia** de un tramo, el validador revisa la captura y el supervisor deja el informe para una persona. Este ejemplo representa esos pasos con eventos sintéticos: no hay cámara real, Gazebo, control de motores ni conexión a una subestación.

| Rol del protocolo | En un proyecto ROS 2 | Grado que confirma |
| --- | --- | --- |
| Generador | Nodo de percepción: captura de la etiqueta | 0° |
| Validador | Nodo de revisión: captura válida | 90° |
| Priorizador | Nodo supervisor: informe listo para revisar | 180° |
| Registro local del simulador | Sin ruta para entregar el mensaje | 270° local; no es una recepción |

**Qué ejecuta este ejemplo:** un nodo ROS 2 publica la traza del simulador en `/mlop/inspeccion/eventos` (`std_msgs/msg/String` con JSON); otro nodo la observa. El grafo decide si el mensaje ficticio siguió la ruta directa o el relé. El estado **sin ruta** es generado en la aplicación; ROS 2 transporta esa observación, **no se corta DDS**. Recibir una observación de que el mensaje falló no equivale a recibir el mensaje original. El nodo monitor no comanda al robot.

## Pruébalo sin ROS 2

Tras instalar las dependencias de MLOP, desde la raíz:

```bash
python examples/ros2/inspeccion.py seco --escenario enlace_fuera --politica con_respaldo
python examples/ros2/inspeccion.py seco --escenario aislamiento
```

El primer caso conserva el 90° y muestra la ruta por el relé. El segundo imprime el 270° local y señala que el 180° no se intentó.

## Pruébalo con ROS 2 Jazzy

En Ubuntu 24.04 con [ROS 2 Jazzy instalado](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html), ejecuta desde la raíz del repositorio:

```bash
source /opt/ros/jazzy/setup.bash
python3 -m venv --system-site-packages .venv-ros
.venv-ros/bin/python -m pip install -r requirements.txt
.venv-ros/bin/python examples/ros2/inspeccion.py monitor
```

En otra terminal, desde la misma carpeta:

```bash
source /opt/ros/jazzy/setup.bash
.venv-ros/bin/python examples/ros2/inspeccion.py publicador --escenario enlace_fuera
```

También puedes observar el tópico con `ros2 topic echo /mlop/inspeccion/eventos --qos-durability transient_local`. Detén los dos nodos con Ctrl+C. El publicador permanece activo para que un monitor que se conecte después pueda leer la traza de la corrida.

El paso siguiente sería sustituir los eventos ficticios por percepciones de un mundo de simulación y medir latencia real de ROS 2 por separado. El dialecto y el grafo se prueban primero sin controlar movimiento.
