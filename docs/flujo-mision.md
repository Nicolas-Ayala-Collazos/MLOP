# Flujo de decisión: relevo A → B

El flujo normal es `Inicio → Cruce → Directo → Meta`. El ejemplo ejecuta una misión **enteramente simulada**. El lenguaje permite confirmar órdenes y recuperarlas si se pierden; el grafo de movimiento elige por dónde pasa el robot. Son dos grafos distintos.

```mermaid
sequenceDiagram
    participant A as Agente A
    participant R as Robot simulado
    participant B as Agente B
    A->>R: Orden de llegar al cruce
    R-->>A: Posición confirmada en el cruce
    Note over A,B: Falla el canal primario y B recibe el turno
    B->>R: Consultar posición por el canal alterno
    alt Hay posición verificada
        R-->>B: Última posición observada
        B->>B: Calcular una ruta al mismo destino
        alt Hay ruta y se confirma la orden
            B->>R: Tomar el desvío
            R-->>B: Destino alcanzado
        else No hay ruta u orden confirmada
            Note over B,R: Detener sin declarar la misión completa
        end
    else No se puede verificar la posición
        Note over B,R: No adivinar la pose ni reanudar
    end
```

## Qué dato manda en cada decisión

| Pregunta | Evidencia que manda | Lo que no basta |
| --- | --- | --- |
| ¿Qué puedo decir después? | Una transición permitida por el grafo del lenguaje. | Un grado inventado solo porque parece probable. |
| ¿Puedo abreviar el mensaje? | La acción real coincide con la predicción compartida. | Suponer que el otro agente recibió el mensaje anterior. |
| ¿Puede moverse el robot? | La orden fue reconstruida y confirmada; el plan usa una posición verificada. | Una predicción o una confirmación vieja. |
| ¿Se completó la misión? | El robot simulado confirma llegada a la meta. | El agente propuso una ruta hacia la meta. |

## Reproduce el caso más importante

```bash
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10 --sin-reintento
```

La primera corrida recupera la orden y termina en `meta`. La segunda se queda en `cruce` sin confirmar llegada. Para una confirmación perdida después de un movimiento, usa `--perder-paquete 11 --sin-reintento` y compara `pose_simulada_final` con `ultima_confirmada`: son valores distintos, y eso es deliberado.

Para aportar a este flujo, usa la [skill de verificación](../.agents/skills/mlop-verificar-mision/SKILL.md). El [ejemplo de ROS 2](../examples/ros2/README.md) permite visualizar las poses; esta página no presume pruebas con hardware.
