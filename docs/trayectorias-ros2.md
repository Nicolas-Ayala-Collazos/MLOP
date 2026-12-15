# Trayectorias, ROS 2 y agentes de control

[Probar el brazo en el navegador](https://nicolas-ayala-collazos.github.io/MLOP/?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO) · [Abrir el mismo ensayo con ROS 2 local](http://127.0.0.1:8082/banco?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO) · [Descargar los cuatro puntos](../examples/ros2/trayectoria_brazo.csv)

## ¿Para qué sirve ROS 2 en este brazo?

El brazo debe pasar por 30°, 42°, 18° y 30° en cuatro segundos. En el segundo 1 aparece una carga. En el segundo 2, mientras baja, el agente A pierde su turno. **El reto es que B continúe desde la posición y el instante que alcanzó A.** Si volviera al inicio del plan, la consigna subiría de nuevo a 42° en plena bajada.

ROS 2 comunica a los participantes. El planificador publica la trayectoria, el controlador recibe lo que mide la planta y responde con un par. El banco aplica sus límites, integra la mecánica y devuelve la nueva medición. Los agentes A y B confirman quién tiene permiso para continuar. Otro agente usa ensayos anteriores para recomendar una ley antes del arranque. El par de cada paso lo calcula el controlador seleccionado.

![Banco 3D del brazo en el instante en que B recibe el turno, con la referencia y la respuesta de dos controladores](assets/trayectoria-ros2.png)

1. Abre el ejemplo y espera a que termine el cálculo. La línea verde es la **consigna**, la curva del ensayo principal muestra la **posición real** y la discontinua sirve de comparación.
2. Pulsa **ROS 2 y agentes** y luego **Ir al relevo**. En `2 s` la consigna vuelve a pasar por 30° con velocidad negativa. Recorre las muestras a ambos lados del cambio. La autorización pasa de A a B y la curva continúa hacia 18°.
3. Compara el par solicitado con el aplicado. Baja el límite de par del motor y vuelve a simular. Cuando se separan, el actuador está limitado. Observa si suben la saturación y el error de seguimiento.
4. Selecciona **Elegir manualmente**, **ADRC** y **ESO**. Añade ruido, simula y fija el ensayo. Cambia a **Kalman** y vuelve a simular con el mismo ruido y semilla para aislar el efecto del observador. La comparación fijada se libera al cambiar la planta, el recorrido o la física.

La web de GitHub ejecuta Python en el navegador y **simula** el relevo. La primera trayectoria puede tardar en cargar el motor. Para observar mensajes DDS reales, utiliza la versión local de ROS 2. Ambas usan el mismo modelo matemático.

## Preparar una trayectoria

Cada ejemplo controla **un eje** de la planta. Los tiempos de las secuencias de fábrica son 0, 1,2, 2,8 y 4 segundos. Abre la planta para comparar las cuatro leyes en esa misma secuencia.

| Planta y ejemplo público | Salida que debe seguir la referencia | Posiciones | Intervalo del editor |
| --- | --- | --- | --- |
| [Brazo](https://nicolas-ayala-collazos.github.io/MLOP/?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO) | Ángulo de la articulación | 30 → 42 → 18 → 30° | ±60° |
| [Bola sobre viga](https://nicolas-ayala-collazos.github.io/MLOP/?planta=bola&trayectoria=puntos&estrategia=comparar&referencia=GPI%2FESO) | Desplazamiento de la bola desde el centro | 0 → 24 → −24 → 0 mm | ±100 mm |
| [Péndulo doble](https://nicolas-ayala-collazos.github.io/MLOP/?planta=pendulo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO) | Ángulo de la base del primer eslabón | 0 → 1 → −1 → 0° | ±3° |
| [Cubo inercial](https://nicolas-ayala-collazos.github.io/MLOP/?planta=cubo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO) | Inclinación del cuerpo sobre su arista | 0 → 0,5 → −0,5 → 0° | ±3° |

El editor limita las consignas. La factibilidad depende del esfuerzo disponible, las condiciones iniciales y la dinámica. El modelo flexible comprueba su zona de validez. La rueda del cubo tiene una velocidad máxima y pierde margen al sostener una inclinación. El cubo arranca inclinado 2° de fábrica aunque su primer objetivo sea 0°. La serie de puntos mueve la referencia y conserva la pose inicial de la planta.

En **Trayectoria** elige uno de los tres perfiles. Pulsa **Editar** y después **Simular ensayo**.

- **Secuencia de puntos** admite entre 2 y 40 parejas. El tiempo inicial es 0. Los siguientes tiempos deben crecer, coincidir con el paso de 0,5 o 1 ms y quedar dentro del ensayo. Si el último punto llega antes del fin, se mantiene esa posición.
- **Rampa suave** une el valor inicial y el destino en el tiempo indicado. [Probar una rampa de la bola](https://nicolas-ayala-collazos.github.io/MLOP/?planta=bola&trayectoria=rampa&estrategia=ia).
- **Onda suave** usa centro, amplitud positiva y de 1 a 4 ciclos enteros. La amplitud define la envolvente. [Probar dos ciclos en el péndulo con PID y Kalman FEM 2](https://nicolas-ayala-collazos.github.io/MLOP/?planta=pendulo&trayectoria=onda&ciclos=2&controlador=PID&observador=Kalman+FEM+2).

El archivo de puntos contiene dos columnas. Usa `t_s,consigna_deg` para ángulos o `t_s,consigna_mm` para la bola. El editor permite pegar texto e importar un CSV de hasta 16 KiB. Para decimales con coma, separa las columnas con punto y coma.

```csv
t_s,consigna_deg
0,30
1.2,42
2.8,18
4,30
```

La exportación de **puntos** permite volver a cargar el recorrido. El CSV de **muestras** contiene las respuestas de la planta. El **JSON** conserva los parámetros, las dos series, la decisión, los eventos y las métricas. La dirección de la página representa el último cálculo y omite una curva anterior fijada manualmente.

## Ejecutar el mismo ensayo con ROS 2 Jazzy

Desde la raíz del repositorio con Docker Compose, inicia el banco.

```sh
docker compose --profile ros2 up -d banco-ros2
```

Abre [el banco con DDS](http://127.0.0.1:8082/banco?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO). En **ROS 2 y agentes → Mensajes y ejecución local → Copiar comando** puedes llevar a Docker un ensayo hecho en la web. Este ejemplo funciona en PowerShell y Bash.

```sh
docker compose --profile ros2 run --rm banco-ros2 python3 -B -m lab_adrc.ros_banco ensayo --enlace '?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO' --resumen
```

`--enlace` lee los parámetros de la dirección sin visitar la página. Admite también la URL completa entre comillas simples. Una URL de la web usa `fallo` por defecto. En la terminal, si introduces las opciones una a una, el escenario por defecto es `normal`. Quita `--resumen` para obtener todas las muestras.

En Ubuntu con ROS 2 Jazzy, `rclpy`, `std_msgs`, `sensor_msgs` y `trajectory_msgs` puedes ejecutar estos ejemplos desde el repositorio. El CSV está en el repositorio local. El servicio de Compose monta solo `lab_adrc` en modo de lectura.

```bash
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=41 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
python3 -m lab_adrc.ros_banco ensayo --planta brazo --csv examples/ros2/trayectoria_brazo.csv --escenario fallo --controlador ADRC --resumen
python3 -m lab_adrc.ros_banco ensayo --planta bola --trayectoria rampa --estrategia ia --resumen
python3 -m lab_adrc.ros_banco ensayo --planta pendulo --trayectoria onda --controlador PID --observador 'Kalman FEM 2' --resumen
python3 -m lab_adrc.ros_banco ensayo --planta cubo --trayectoria puntos --controlador ESTADOS --observador Luenberger --resumen
```

Para ver el tráfico, ejecuta `ros2 topic echo /mlop_sim/banco/salida sensor_msgs/msg/JointState --once` **antes** de iniciar un recorrido en otra terminal del mismo entorno. Con Docker abre una terminal con `docker compose --profile ros2 exec banco-ros2 bash`, carga `source /opt/ros/jazzy/setup.bash` y lanza el observador allí mientras usas el banco web de ese contenedor.

## Mensajes de ROS 2

El prefijo es `/mlop_sim/banco/`. Los canales de tipo `String` contienen JSON de MLOP. Consulta los [tópicos de ROS 2 Jazzy](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Basic/About-Topics.rst) y el [código de los nodos](../lab_adrc/trayectorias_ros.py).

| Canal | Tipo | Qué lleva y cuándo |
| --- | --- | --- |
| `consulta_ia` → `propuesta_ia` | `std_msgs/msg/String` | Identificador de consulta, planta y atributos. La respuesta contiene la predicción y los pesos de los vecinos. Solo se usa en modo asistido. |
| `trayectoria` | `trajectory_msgs/msg/JointTrajectory` | Un eje con [posición, velocidad, aceleración y tiempo desde el inicio](https://github.com/ros2/common_interfaces/blob/jazzy/trajectory_msgs/msg/JointTrajectoryPoint.msg) por nodo del recorrido. |
| `estado` → `orden` | `std_msgs/msg/String` | Oferta y solicitud de turno de A o B, con misión, revisión, meta y huella del plan. |
| `medicion` → `mando` | `std_msgs/msg/String` | En cada paso viajan misión, paso, tiempo simulado, agente, ley, medida, auxiliares y estimación `z`. El control devuelve `pedido_Nm` asociado a la misma muestra. |
| `salida` | `sensor_msgs/msg/JointState` | [Posición y velocidad reales de la simulación](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/JointState.msg) en el reloj simulado. Incluye esfuerzo cuando corresponde al eje publicado. |

Los ejes son `brazo_eje`, `bola_desde_centro`, `pendulo_base` y `cubo_arista`. Los ángulos viajan en radianes y las distancias en metros. La medición interna de la bola parte del extremo de la viga. La consigna y `salida` parten del centro. El esfuerzo de la bola se omite porque el par del servo actúa sobre la viga. Para el cubo se informa el par de reacción sobre el cuerpo.

Los nodos del banco, el planificador, el control y la estrategia comparten proceso y se comunican por DDS. El integrador conserva el estado del observador y del controlador. A y B también se pueden [ejecutar en procesos separados](banco-ros2.md#intercambio-con-ros-2-jazzy) añadiendo `--agentes-externos` al comando del ensayo. Se trata de una simulación con reloj propio, sin conexión a actuadores físicos ni garantía de tiempo real.

**Qué comprobar durante el relevo.** El banco publica el estado (0), valida la solicitud (90) y confirma el turno (0). Al perder A su autoridad (270), B debe confirmar el mismo plan. La huella SHA-256 de eje, tiempos y nodos permite detectar cambios de ruta aunque coincidan las metas. Se preservan la trayectoria, las integrales, la memoria GPI, la estimación, la covarianza y la secuencia de ruido. B puede aplicar otras ganancias. El fin del horizonte se confirma con 180.

Si falta una confirmación, el reloj de integración espera. Al vencer el plazo, `sin_trayectoria`, `sin_mando` o `sin_confirmacion` identifican la etapa que falló. El ensayo se interrumpe con mando cero. Una petición repetida de la misma muestra reutiliza la respuesta. La opción `aislado` detiene intencionadamente el ensayo en el instante del fallo. En consigna fija, la comunicación DDS se limita a la autorización del turno.

## De la trayectoria al par del motor

Para unir dos puntos con reposo en ambos extremos, [el planificador](../lab_adrc/trayectorias.py) usa el tiempo local normalizado $s=(t-t_i)/(t_{i+1}-t_i)$ y una curva quíntica.

$$
r(t)=r_i+(r_{i+1}-r_i)(10s^3-15s^4+6s^5).
$$

La posición, la velocidad y la aceleración son continuas. La onda parte de $c+A\sin(2\pi n t/T)\sin^2(\pi t/T)$ y se interpola en 16 tramos por ciclo con derivadas analíticas en los nodos. El mismo interpolador de Hermite reconstruye el plan recibido por DDS. Véase la [interpolación de trayectorias de ROS 2 Control](https://control.ros.org/jazzy/doc/ros2_controllers/joint_trajectory_controller/doc/trajectory.html). MLOP implementa su propio lazo en Python.

En el brazo con ADRC y ESO, $z_1$ estima la posición, $z_2$ la velocidad y $z_3$ la perturbación total en unidades de aceleración. Para un paso de la trayectoria se pide el siguiente par, antes de limitarlo.

$$
u_{\mathrm{pedido}}=u_{\mathrm{sesgo}}+
\frac{\ddot r+\omega_c^2(r-z_1)+2\omega_c(\dot r-z_2)-z_3}{b_0}.
$$

Aunque el error de posición sea cero, la referencia puede seguir moviéndose. En el segundo 2 del ejemplo, $\dot r=-28{,}125$ °/s. Un controlador que solo reciba la posición perdería esa información. La predicción del observador incorpora la entrada que efectivamente alcanzó la planta. [Ejemplo numérico del ESO](implementacion-eso.md).

| Ley | Cómo usa el recorrido | Qué conviene observar |
| --- | --- | --- |
| ADRC | Corrige el error de posición y velocidad, anticipa la aceleración y compensa la perturbación estimada. | Cómo cambian la respuesta y el ruido al ajustar `wc` y `wo`. |
| GPI | Reconstruye la velocidad por integración. A la ley de consigna fija suma $\ddot r+k_3\dot r$ y acumula el error respecto a la posición actual de referencia. | La memoria integral, el par limitado y el cambio de turno. El observador seleccionado sirve de diagnóstico. |
| PID | Usa el error de posición, la diferencia de velocidades, la integral del error y la aceleración de referencia. Inhibe la integración cuando agravaría la saturación. | El error residual y la recuperación después de una limitación. |
| Estados | Realimenta el estado respecto a la posición y la velocidad deseadas e incluye la aceleración de referencia y el modelo nominal. | La influencia de la estimación de velocidad y de los errores del modelo. |

La bola usa una cascada que traduce la aceleración deseada en actuación sobre la viga. El péndulo regula la base y conserva la dinámica del segundo eslabón. El cubo considera el momento de la rueda. Las ecuaciones del brazo sirven para entender el recorrido de las señales. Cada mecanismo tiene su propia conversión a par. Consulta [el código de control](../lab_adrc/control_banco.py), [los modelos en lazo abierto y cerrado](lazos-control.md) y [las variantes de Luenberger, ESO, Kalman y Kalman FEM](control-observadores.md).

## Qué aprende el agente de estrategia

![En el relevo del brazo la estrategia elige GPI. La consigna es 30°, la posición real es 29,97° y el par aplicado es 0,7195 N·m](assets/decision-agente-ros2.png)

- **Elegir manualmente** ejecuta el par de controlador y observador que selecciones.
- **IA · predecir con k-NN** consulta los cinco ensayos más cercanos de esa planta, ponderados por distancia inversa. Una simulación previa comprueba que la propuesta pueda terminar. Si falla, se prueban las cuatro leyes. En aislamiento la parada es deliberada y se omite la comprobación de recorrido completo.
- **IA · verificar las 4 leyes** muestra primero la predicción y después simula ADRC, GPI, PID y Estados con ESO. Usa la misma ruta, física, ruido, semilla y relevo. Elige el menor error RMS entre las que terminan. En caso de empate prefiere el menor par RMS. Si ninguna termina se informa el problema. Este modo requiere un ensayo sin aislamiento.

La clasificación usa la forma de la referencia, velocidad, gravedad, cargas, mecánica, ganancias, ruido configurado y relevo. Los pesos expresan el voto de los vecinos. No son probabilidades de éxito. El agente decide **antes** del ensayo. Las cuatro pruebas preliminares se ejecutan en copias locales de la planta. Con ROS 2, la consulta al agente, la comparación de referencia y la ejecución final sí pasan por DDS. La tabla muestra también esfuerzo y saturación para que puedas preferir otra ley si tu criterio es distinto.

### Comparación reproducible

El error es salida real menos consigna. Para los $N$ intervalos del ensayo con paso $h$, el banco calcula $\mathrm{RMS}=\sqrt{\sum e_i^2/N}$ e $\mathrm{IAE}=h\sum|e_i|$. También registra el pico, el error final, el par RMS aplicado, la fracción de intervalos limitados y el RMS por agente. El error final solo está disponible si se completó el recorrido. Las [métricas de seguimiento](../lab_adrc/seguimiento.py) usan cada intervalo del recorrido completo, incluso antes de la carga. El resumen de regulación desde la perturbación cubre otra ventana.

Valores de los cuatro enlaces de la tabla inicial con ajustes de fábrica, ESO, carga en 1 s, relevo en 2 s, duración de 4 s y paso de 1 ms. Cada fila se compara en las unidades de su planta.

| Error RMS de seguimiento | ADRC | GPI | PID | Estados |
| --- | ---: | ---: | ---: | ---: |
| Brazo (°) | 2,4133 | **1,8440** | 2,9611 | 16,1297 |
| Bola (mm) | **1,2277** | 1,2516 | 2,1702 | 4,4281 |
| Péndulo (°) | 0,4880 | **0,1025** | 0,2718 | 0,7255 |
| Cubo (°) | 0,6943 | **0,4246** | 0,5027 | 0,7613 |

En el brazo, GPI tuvo un error RMS un 23,6 % menor que ADRC en este recorrido. Los pares RMS respectivos fueron 0,7176 y 0,7184 N·m. Ambas leyes terminaron sin saturación. En la bola, ADRC obtuvo el menor error. Una sintonía, restricción o trayectoria diferente puede cambiar el orden.

Cada serie del ejemplo del brazo incluye **4.001 mandos aceptados** entre 0 y 4 s, **4.000 intervalos integrados** y **401 publicaciones de salida**. La última muestra describe el extremo del ensayo y no añade otro intervalo. La salida se publica cada 10 ms y también en los eventos y nodos cercanos a la rejilla. Comprueba `plan`, `dds`, `turnos` y `seguimiento.agentes` en el resumen. La planificación del movimiento y las métricas se pueden reproducir sin ROS con este ejemplo desde la raíz del proyecto.

```python
from lab_adrc.banco import PLANTAS, simular_banco
from lab_adrc.trayectorias import ejemplos

for planta in PLANTAS:
    r = simular_banco({
        "planta": planta,
        "trayectoria": ejemplos(planta)["puntos"],
        "escenario": "fallo",
        "estrategia": "comparar",
    })
    print(planta, "predicción", r["agente_ia"]["prediccion"], "elección", r["principal"])
    for prueba in r["agente_ia"]["pruebas"]:
        print(prueba["ley"], prueba["estado"], prueba["rms"], r["unidad"])
```

### Entrenar con tus ensayos

La [memoria incluida](../lab_adrc/experiencia.json) se entrena fuera del lazo con [k vecinos más próximos](https://scikit-learn.org/stable/modules/neighbors.html). La implementación usa la biblioteca estándar de Python. El navegador no envía los ensayos a ningún servicio de entrenamiento.

1. Exporta **JSON · parámetros, señales y eventos** del banco y guarda el archivo como `brazo.json`.
2. En la raíz del repositorio ejecuta el comando siguiente. También puedes pasar varios JSON separados por espacios después de `--ensayo`.

```sh
python -m scripts.entrenar_agente --ensayo brazo.json --salida reports/mi-modelo.json
```

El programa [repite la comparación](../scripts/entrenar_agente.py) a partir de los parámetros del archivo. Calcula de nuevo la etiqueta de menor error, omite vectores de atributos repetidos y rechaza recorridos en aislamiento o sin candidatos completos. Guarda una memoria nueva. Para ampliarla de nuevo indica `--base reports/mi-modelo.json` y otro nombre de salida. La métrica `validacion_inicial` corresponde exclusivamente al modelo de serie.

3. Para usar la memoria personalizada en una ejecución con ROS 2, monta el archivo en modo de lectura.

```sh
docker compose --profile ros2 run --rm -v ./reports/mi-modelo.json:/app/mi-modelo.json:ro -e MLOP_EXPERIENCIA=/app/mi-modelo.json banco-ros2 python3 -B -m lab_adrc.ros_banco ensayo --planta brazo --escenario fallo --trayectoria puntos --estrategia ia --resumen
```

El campo `agente_ia.personalizado` confirma la selección. Para el servidor Python local establece `MLOP_EXPERIENCIA` con la ruta del modelo antes de iniciarlo. Reinicia el proceso cuando cambies el archivo. Una URL transmite la configuración del ensayo. Para repetir la predicción en otra máquina hay que proporcionar también la misma memoria. GitHub Pages siempre utiliza la versión incluida en la distribución.

### Límites de la validación

Para regenerar la memoria incluida, usa `python -m scripts.entrenar_agente --procesos 4 --salida reports/entrenamiento.json` con una ruta nueva. Con `--procesos 1` se puede entrenar sin subprocesos. La semilla base es `20261215`.

El entrenamiento y la evaluación abarcaron **480 escenarios sintéticos y 1.920 ejecuciones de control**. Se reservaron los índices 96 a 119 de cada planta para evaluación. Se alternaron puntos, rampas y ondas, con variaciones de ganancias, ruido, gravedad y perturbaciones. En la mitad de los casos cambiaron también parámetros mecánicos y del relevo. En diez casos de entrenamiento y uno de evaluación del péndulo, ninguna ley completó el recorrido. Se excluyeron de las etiquetas y la puntuación.

| Planta | Ejemplos aprendidos | Casos evaluables | Aciertos k-NN | Aciertos al elegir siempre la ley más frecuente de esa planta |
| --- | ---: | ---: | ---: | ---: |
| Brazo | 96 | 24 | 12 | 13 |
| Bola | 96 | 24 | 22 | 20 |
| Péndulo | 86 | 23 | 14 | 10 |
| Cubo | 96 | 24 | 16 | 16 |
| **Total** | **374** | **95** | **64** | **59** |

Un acierto significa predecir la ley que obtuvo el menor RMS de seguimiento entre las pruebas completas. Elegir siempre ADRC habría dado 31 aciertos. La clasificación quedó por debajo de la regla de frecuencia en el brazo y empató en el cubo. Los resultados describen estas simulaciones. Para fundamentar una elección en otro régimen, verifica las cuatro leyes y contrasta sus esfuerzos y saturaciones.

## Código y pruebas

- [Generador de consignas](../lab_adrc/trayectorias.py) y [banco de física](../lab_adrc/banco.py).
- [Agente de estrategia](../lab_adrc/agente_estrategia.py), [protocolo de relevo](../lab_adrc/relevo_banco.py) y [ejecución con ROS 2](../lab_adrc/ros_banco.py).
- [Pruebas de seguimiento y aprendizaje](../tests/test_banco_trayectorias.py), [ensayos con DDS](../tests/test_banco_dds.py) y [recorrido de la interfaz](../tests/trayectorias_playwright.js).
