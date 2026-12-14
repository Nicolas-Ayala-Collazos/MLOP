# Relevo de movimiento con tres nodos ROS 2

Un **robot simulado** recorre puntos de control; dos nodos de planificación se publican y se escuchan por temas ROS 2. No se publica en `/cmd_vel` ni se conecta un robot real.

| Nodo | Publicación o acción |
| --- | --- |
| Agente A | Emite órdenes con la revisión de posición confirmada: Inicio → Cruce → Directo → Meta. |
| Robot simulado | Acepta únicamente al agente con el turno y el siguiente punto legal. Publica pose y estado bajo `/mlop_sim`. |
| Agente B | Si el perfil indica mayor riesgo, prepara Cruce → Desvío → Meta. Solo ordena el desvío cuando el robot confirma el fallo y le da el turno. |

**Grados de comunicación:** `0°` confirma pose, `90°` propone un paso, `270°` señala que el canal primario falló y `180°` confirma llegada. La orden compacta omite la palabra y el número `90` porque el tópico solo acepta ese tipo de mensaje; jamás omite la revisión, el agente o el punto de destino. El tensor **perfil × etapa × resultado** se alimenta de conteos inventados: anticipa si vale la pena preparar el desvío, no confirma que el fallo haya ocurrido.

## Correr la prueba

Con ROS 2 Jazzy y `geometry_msgs` en Ubuntu 24.04:

```bash
source /opt/ros/jazzy/setup.bash
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
python3 examples/ros2/relevo_nodos.py --escenario normal --formato grados
python3 examples/ros2/relevo_nodos.py --escenario fallo --formato json
python3 examples/ros2/relevo_nodos.py --escenario fallo --formato grados
python3 examples/ros2/relevo_nodos.py --escenario aislado --formato grados
```

Cada ejecución crea nodos y tópicos con un espacio de nombres distinto. Es una prueba de integración con DDS local y una base de movimiento discreta, no Nav2, Gazebo ni una red ROS distribuida entre computadores.

### Qué observar

- **Normal:** `inicio → cruce → directo → meta`.
- **Fallo:** el paso directo no se ejecuta; B retoma en `cruce → desvío → meta`.
- **Aislado:** no se autoriza a B y el robot queda en el cruce.
- **Tiempo:** `recuperacion_ms` mide desde que el robot confirma el fallo hasta que acepta el primer paso de B, con reloj monotónico. Usa `--sin-prevision` manteniendo el mismo formato para aislar la preparación anticipada. El resultado incluye los retardos del ejecutor, por lo que una corrida no demuestra una mejora de latencia.
- **Tamaño:** compara `bytes_utf8_ordenes` a igualdad de trayectorias. Si ya tienes `tiktoken` con `o200k_base`, también aparecen tokens de las órdenes, no de todo el tráfico DDS ni de una llamada a un LLM.

Usa la [skill de prueba repetible](../.agents/skills/mlop-probar-relevo-ros2/SKILL.md) para ejecutar los escenarios y documentar resultados.
