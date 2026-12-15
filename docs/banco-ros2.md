# Relevo A → B en el banco de física

El [ejemplo de actualización del ESO](implementacion-eso.md) permite comprobar qué muestra recibe B y qué par se usó en la predicción. La [guía de funciones de transferencia](lazos-control.md) explica el control dentro de un tramo con ganancias fijas. Con consigna fija, DDS transporta la autorización entre agentes. Con una [trayectoria temporal](trayectorias-ros2.md), el planificador envía los puntos y la planta espera el mando del nodo de control en cada paso. Un agente opcional puede proponer la ley antes de empezar.

Los ensayos de `brazo`, `bola`, `pendulo` y `cubo` comprueban la autoridad al inicio y en el instante configurado del fallo. El comparador y el controlador principal ejecutan misiones distintas con la misma configuración de planta, objetivo, ruido y perturbación. Se puede ejecutar el banco con Python sin instalar ROS 2.

| Escenario | Comportamiento del banco |
| --- | --- |
| `normal` | A confirma su turno antes del primer paso y conserva la autoridad hasta el fin. |
| `fallo` | En el tiempo `relevo`, el banco revoca A, confirma el vector de estado de la planta y solicita una orden de B. Si la valida, el ensayo continúa desde ese vector hacia la meta original. |
| `aislado` | El banco se detiene en el tiempo `relevo` sin ofrecer la autoridad a B. |

El grado `0` publica el estado confirmado o confirma la autoridad concedida, `90` solicita autoridad para una revisión, `270` señala un fallo o una parada y `180` confirma el fin del horizonte. El resultado `completo` indica que la simulación llegó al tiempo configurado. La convergencia se evalúa por separado con las métricas del ensayo. El tiempo `t_s` de los eventos viene del integrador. Mientras espera una orden, el tiempo simulado permanece en la misma muestra.

## Intercambio con ROS 2 Jazzy

El integrador, el controlador y el observador pertenecen al banco. Cuando B confirma la oferta, el banco cambia las ganancias y conserva el estado mecánico, la estimación, la covarianza, las integrales, la memoria GPI y la secuencia de ruido. El par puede variar si se cambia la sintonía. Sin confirmación válida se interrumpe la integración y la última muestra tiene mando cero. El registro conserva los mensajes de la misión. [Detalle de la secuencia de control](control-observadores.md#relevo-sin-reinicio)

Con Docker, ejecuta `docker compose --profile ros2 up banco-ros2` y abre
[el banco 3D con DDS](http://127.0.0.1:8082/banco). El servicio monta el
directorio `lab_adrc` en modo de lectura. Los nodos corren en el contenedor.

Desde la raíz del repositorio en Ubuntu 24.04 con ROS 2 Jazzy, `rclpy` y `std_msgs` activos:

```bash
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=41 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
python3 -m lab_adrc.ros_banco ensayo --planta brazo --escenario normal
python3 -m lab_adrc.ros_banco ensayo --planta bola --escenario fallo --parametros '{"relevo":1.75}'
python3 -m lab_adrc.ros_banco ensayo --planta cubo --escenario aislado
python3 -m lab_adrc.ros_banco ensayo --planta brazo --escenario fallo \
  --controlador GPI --observador Kalman --parametros '{"ruido":0.02,"semilla":42}' \
  --referencia '{"controlador":"ADRC","observador":"ESO"}'
python3 -m lab_adrc.ros_banco ensayo --planta pendulo --escenario fallo \
  --controlador ADRC --observador 'Kalman FEM 2' --parametros '{"ruido":0.02}' \
  --referencia '{"controlador":"ADRC","observador":"Kalman FEM"}'
```

Cada comando anterior usa tres nodos `rclpy` dentro del mismo proceso. Para añadir el planificador, el controlador y el agente de estrategia, prueba `python3 -m lab_adrc.ros_banco ensayo --escenario fallo --trayectoria puntos --estrategia comparar --resumen`. El modo web se puede iniciar con `python3 -m lab_adrc.servidor --ros2`. `LOCALHOST` limita el descubrimiento DDS a la máquina local. [Descubrimiento en ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Tutorials/Advanced/Improved-Dynamic-Discovery.html)

Para lanzar los dos agentes en procesos separados, usa el mismo entorno ROS en tres terminales:

```bash
# Terminal 1
python3 -m lab_adrc.ros_banco agente A

# Terminal 2
python3 -m lab_adrc.ros_banco agente B

# Terminal 3
python3 -m lab_adrc.ros_banco ensayo --planta brazo --escenario fallo --agentes-externos
```

Los procesos de los agentes quedan a la escucha hasta que se cierran con `Ctrl+C`. Para conectarlos al modo web, en la tercera terminal usa `python3 -m lab_adrc.servidor --ros2 --agentes-externos`. Para comprobar la falta de relevo, ejecuta `fallo` con A disponible y B cerrado. Cada ensayo se detiene con `sin_confirmacion` al agotarse la espera de B. `--timeout` ajusta esa espera en segundos de reloj monotónico por oferta y su valor predeterminado es 3. En el JSON, consulta `base.eventos` y `ADRC.eventos` para verificar las órdenes de grado `90` aceptadas y el `0` de confirmación posterior. El comando devuelve `0` cuando ambos ensayos alcanzan el resultado esperado, `completo` o `aislado` según el escenario. Una parada inesperada se informa en el JSON y devuelve `1`.

## Mensajes y validación

| Tópico | Contenido JSON en `std_msgs/msg/String` |
| --- | --- |
| `/mlop_sim/banco/estado` | `mision`, `revision`, `planta`, `meta`, `t_s`, `estado`, `turno`, `grado`, `fase`, `detalle` |
| `/mlop_sim/banco/orden` | `mision`, `revision`, `planta`, `meta`, `agente`, `grado` |

Con una trayectoria ambos mensajes incluyen `plan`, la huella SHA-256 de los puntos en SI y del eje. El campo `meta` conserva el destino final en grados o mm. El registro del ensayo añade `consigna`, el valor deseado en el instante del evento. [Tópicos del lazo de seguimiento](trayectorias-ros2.md#mensajes-de-ros-2)

La `mision` es un ID hexadecimal de 32 caracteres. La revisión avanza con las publicaciones de estado. Durante el descubrimiento DDS se vuelve a publicar la misma oferta con la misma revisión. El agente responde a la fase `oferta` de grado `0` cuando coincide con su turno. El banco acepta una orden de grado `90` si coinciden la misión, la revisión, la planta, la meta y el agente. Una orden vieja, duplicada, para otra misión o emitida por el agente equivocado no concede autoridad. El banco publica la fase `confirmado` al aceptar la orden y solo entonces ejecuta el tramo autorizado. Si falta una respuesta válida, publica una parada `270` y conserva la última muestra observada.

El banco usa identificadores de agente declarados en los mensajes para coordinar la simulación. Usa un dominio ROS de pruebas para el ensayo. Todos sus tópicos se limitan a la simulación bajo `/mlop_sim/banco`. El protocolo de movimiento discreto y Rust tiene sus propios mensajes. [Relevo de movimiento entre Python y Rust](relevo-ros2-rust.md)

## Comprobación

```bash
python3 -m unittest discover -s tests -p test_relevo_banco.py -v
MLOP_PROBAR_ROS2=1 python3 -m unittest discover -s tests -p test_relevo_banco.py -v
MLOP_PROBAR_ROS2=1 python3 -m unittest discover -s tests -p test_banco_dds.py -v
```

La segunda corrida debe hacerse en un dominio de pruebas sin agentes externos. Activa las pruebas DDS de aceptación de A y B y de parada por falta de respuesta. La primera comprueba la lógica de decisión, la conservación de la meta, la parada y la serialización con Python.
