# Banco de dinámica 3D y control

**[Abrir el simulador en GitHub Pages](https://nicolas-ayala-collazos.github.io/MLOP/)** · [Probar Kalman frente a ESO](https://nicolas-ayala-collazos.github.io/MLOP/?planta=brazo&observador=Kalman&referencia=ADRC/ESO&ruido=0.02&senal=residuos) · [Abrir el manual](https://nicolas-ayala-collazos.github.io/MLOP/manual.html)

La versión web carga un ejemplo inicial con los ajustes de fábrica. Al pulsar **Simular ensayo**, descarga el intérprete de Python si hace falta y calcula en el dispositivo. El primer cálculo puede tardar unos segundos. Comparte la dirección después de simular para reproducir los parámetros. Las referencias fijadas solo se conservan en el JSON exportado. Para generar una copia del sitio consulta [la guía de publicación](publicacion-simulador.md).

Elige una planta, aplica una carga y observa cómo se recupera cuando otro agente toma el turno. El banco calcula dos ensayos con la misma física. Puedes comparar el controlador clásico con ADRC, GPI, PID o realimentación de estados, y elegir el observador. La [guía de controladores y observadores](control-observadores.md) detalla las ecuaciones, los filtros de Kalman y los ejemplos con ruido.

![Banco con el brazo a los dos segundos, agente B activo, curvas de error y par aplicado](assets/banco-dinamica.png)

## Aprender con el banco

| Para estudiar | Dónde empezar |
| --- | --- |
| Cómo seguir una serie de objetivos, comparar estrategias y ver el relevo | [Trayectorias, agentes y ROS 2](trayectorias-ros2.md) y [CSV del brazo](../examples/ros2/trayectoria_brazo.csv) |
| Qué pasa al abrir el lazo y cuánto corrige el controlador | [Funciones de transferencia por planta](lazos-control.md) y [curvas interactivas](http://127.0.0.1:8081/lazos) |
| Cómo se calcula la perturbación y por qué importa el par limitado | [Taller del ESO](implementacion-eso.md) |
| Cómo obtener las ganancias y comparar PID, estados, GPI y ADRC | [Diseños nominales](control-observadores.md#funciones-nominales-de-control) |
| Qué estima cada sensor y cuándo ajustar el filtro | [Luenberger y Kalman](control-observadores.md#observadores-y-sensores) |
| Qué conserva B cuando toma el turno | [Relevo sin reinicio](control-observadores.md#relevo-sin-reinicio) y [protocolo DDS](banco-ros2.md) |

En **Guía** puedes abrir `/lazos` con la planta seleccionada. La guía usa una linealización fija de los parámetros nominales para comparar un movimiento libre y dos lazos cerrados. `/banco` permite editar el ensayo y compara dos lazos cerrados con la dinámica completa de simulación. El enlace conserva el nombre de la planta. Los parámetros editados permanecen en la pestaña del banco.

## Arranque

Desde la raíz del proyecto elige una de estas opciones. Los comandos de Docker usan la copia local del repositorio.

| Ejecución | Comando | Abrir |
| --- | --- | --- |
| Python 3.10 o posterior, biblioteca estándar | `python -m lab_adrc.servidor` | [Banco local](http://127.0.0.1:8081/banco) |
| Docker sin ROS | `docker compose --profile lab up -d --build lab-adrc` | [Banco local](http://127.0.0.1:8081/banco) |
| Docker con ROS 2 Jazzy y DDS | `docker compose --profile ros2 up -d banco-ros2` | [Banco ROS 2](http://127.0.0.1:8082/banco) |

Python y Docker sin ROS comparten el puerto 8081. El servicio ROS 2 usa el 8082 y puede funcionar en paralelo. Para detener ambos contenedores, ejecuta `docker compose --profile lab --profile ros2 stop lab-adrc banco-ros2`. El visor `/3d`, el ensayo de brazo `/`, los casos pasivos `/fem` y el cubo original `/cubo` siguen disponibles.

## Primer ensayo con el brazo

1. En **Brazo rígido**, pulsa **Restablecer** y reproduce el ensayo. El objetivo es 30°. En 1 s se aplica un par de −0,18 N·m. En 2 s A pierde el canal. Pulsa **Agente B** y abre **Ver registro** para comprobar el estado confirmado, la revisión y la orden aceptada.
2. Pulsa **Fijar ensayo**. En **Ganancias de control**, cambia ωc de 6 a 9 rad/s y ωo de 24 a 36 rad/s. Pulsa **Simular ensayo**. En este caso concreto, el RMS baja de 3,17° a 1,05° y la recuperación pasa de 1,856 a 0,551 s. Repite con otra carga y revisa si se limita el motor antes de elegir las ganancias.
3. Para que solo B cambie las ganancias, vuelve a los valores iniciales y abre **Relevo y perfil de B**. Marca **Ajustar B por separado**. Hasta el instante del fallo, A usa el perfil original. Al aceptar el turno se conservan el estado físico y el observador. Un cambio de ganancias puede provocar un salto de par.
4. Elige **Fallo sin respaldo** y simula. La última muestra marca una parada. No hay una continuación inventada ni un tiempo de recuperación para una trayectoria incompleta.
5. Selecciona una gráfica, pulsa sobre la curva o arrastra el reloj. Guarda las señales con **Exportar**. El CSV contiene ambas series. El JSON incluye parámetros, matrices cuando existen, trazas de autoridad y métricas. El PNG guarda la vista actual, con los aumentos visuales indicados.

**Fijar ensayo** conserva la referencia de cada planta en la pestaña mientras cambias el controlador, el observador, las ganancias o el ruido supuesto por el filtro. Cambiar la geometría, la carga, el límite del motor, el ruido real, la semilla, el escenario o los tiempos libera la referencia al simular. **Soltar referencia** recupera el comparador seleccionado. La última simulación válida sigue visible si una entrada se rechaza.

Para contrastar medición y estado estimado, abre el [ejemplo de ADRC con ruido](http://127.0.0.1:8081/banco?planta=brazo&observador=Kalman&referencia=ADRC/ESO&ruido=0.02&senal=residuos) y selecciona **Precisión del observador**. El gráfico superior muestra las señales del ensayo que elegiste sobre la escena. El inferior compara los pares de ambas trayectorias.

## Qué mide cada planta

Valores de referencia para 4 s de simulación, paso del control de 1 ms, carga en 1 s y relevo a los 2 s. B hereda los ajustes de A. Las cifras corresponden a modelos sintéticos con esas condiciones iniciales.

| Planta | Variable regulada | Control de referencia | RMS de referencia | RMS de ADRC |
| --- | --- | --- | ---: | ---: |
| Brazo | Ángulo respecto a la horizontal | PD | 25,99° | 3,17° |
| Bola sobre viga | Distancia respecto a la consigna en el riel | Cascada PD | 2,83 mm | 0,56 mm |
| Péndulo doble | Ángulo absoluto de la base | PD con velocidad estimada | 1,09° | 0,35° |
| Cubo inercial | Inclinación respecto a la vertical | Realimentación de estados | 0,55° | 0,43° |

El brazo, la bola y el péndulo parten del equilibrio de la consigna, con compensación estática común. El cubo empieza inclinado y recibe un golpe de 100 ms. Prueba a reducir el límite de par del péndulo a 0,13 N·m o el del cubo a 0,005 N·m con 10° iniciales. Si una serie termina antes que la otra, compara solamente el intervalo común. Los indicadores de cada serie usan su intervalo disponible.

Los puntos de la viga y el péndulo son nodos de la malla. **Flexión ×3** amplifica únicamente la deformación dibujada. Las flechas de gravedad, fuerzas y par externo indican dirección, con escala gráfica ilustrativa. J1 y J2 identifican los ejes y P la punta del brazo. El soporte se adapta al recorrido para encuadrar el brazo en la vista. La física es plana con visualización ortográfica 3D. Se excluyen impacto, contacto tridimensional, tensiones volumétricas y fabricación CAD. Los límites de validez detienen la integración.

## Física y control

Para el brazo, `m` representa una varilla uniforme de longitud `L` y `M` la carga puntual en la punta. El ángulo `q` es positivo al elevar el extremo. El motor aporta `u`, el par externo `d` y la fuerza de punta tiene componentes en los ejes fijos X y Z.

```text
J = (m/3 + M) L²
G = g L (m/2 + M)
τF = L (Fz cos q − Fx sin q)
J q″ = u + d + τF − G cos q − k q − b q′ − τc tanh(q′/0,02)
E = ½ J q′² + G sin q + ½ k q²
```

El resorte tiene referencia cero. La fricción de Coulomb se suaviza cerca de velocidad cero y disipa energía. No se calcula un umbral de adherencia estática. Las [dos plantas flexibles](banco-flexibles.md) reutilizan masa y rigidez de Euler–Bernoulli y un modo por viga. El [cubo sobre una arista](banco-rotor.md) incluye la velocidad relativa de la rueda, su inercia y el límite de par dependiente de velocidad.

El observador de estado extendido (ESO) recibe la salida medida `y` y la entrada realizable `a` de la planta. En el brazo y el péndulo `a` es el par limitado menos el sesgo de equilibrio. En la bola es una inclinación virtual reconstruida a partir del par aplicado. En el cubo es el par del rotor, con ganancia nominal negativa.

```text
e = y − z₁
z₁′ = z₂ + 3 ωo e
z₂′ = z₃ + b₀ a + 3 ωo² e
z₃′ = ωo³ e
```

El brazo usa `b₀ = escala_b0 / J`. El PD emplea posición y velocidad medidas. ADRC usa posición y velocidad estimadas y resta `z₃` de la aceleración solicitada antes de dividir por `b₀`. Para ambos, la parte proporcional usa `ωc²` y la derivativa `2 ωc`. En **Señal**, elige **Perturbación estimada** para inspeccionar la aceleración total estimada, en rad/s² o m/s². Incluye discrepancias del modelo y cargas. No equivale al par externo en N·m. Véanse la [parametrización por ancho de banda](https://arxiv.org/abs/2011.01044) y el [tratamiento de la saturación en ADRC](https://arxiv.org/abs/1908.04610) de Gernot Herbst.

El ESO se actualiza mediante Euler a 0,5 o 1 ms. La planta se integra con RK4 manteniendo el mando entre actualizaciones. El brazo y el péndulo pueden usar hasta ocho subpasos físicos por actualización por rigidez numérica. Las muestras se guardan cada 10 ms, en cambios de entrada, en el relevo y al terminar. Las métricas se calculan en el paso del controlador.

- **Pico y RMS** se calculan con el error de seguimiento desde la carga. El pico es el máximo absoluto. El RMS es la raíz del promedio del error al cuadrado.
- **Recuperación** mide desde la carga hasta el comienzo del último tramo en banda de ±1° o ±1 mm. Se exigen al menos 100 ms hasta el final. Cero indica que la salida permaneció en banda. Una raya indica que no hay un valor válido.
- **Limitación** es el porcentaje de muestras de control tras la carga con diferencia entre mando pedido y aplicado.
- **Residuo de energía** es el máximo absoluto de `E(t) − E(0) − W(t) + Q(t)`, con trabajo de las entradas `W` y disipación `Q` integrados en las mismas etapas RK4. Sirve para comprobar la integración de las ecuaciones. La validación contra equipos reales queda fuera del ensayo.

## Agentes y reproducibilidad

El controlador rápido y el observador permanecen en el banco. Los agentes autorizan tramos de simulación en los puntos de decisión. La espera del mensaje por DDS pausa el avance del reloj simulado. Reproducir la escena recorre el ensayo ya calculado. Los dos agentes del banco usan Python. El ejemplo de movimiento Python ↔ Rust conserva su propio contrato. Consulta [el protocolo, tópicos y agentes externos](banco-ros2.md).

`GET /api/lazos` devuelve los ejemplos lineales de las cuatro plantas. Por planta, `planta` y `lazos` contienen coeficientes en potencias descendentes. `frecuencia` expresa cada valor complejo como un par real e imaginario. Las filas de `tiempo` contienen segundos, tres incrementos de salida (libre, clásico y ADRC), la posición incremental estimada por el ESO en la misma unidad y la aceleración residual en SI. Son ejemplos precalculados sin autoridad de agentes ni transporte de mensajes.

`GET /api/banco/config` lista campos, rangos, métodos y ejemplos de trayectoria por planta. `POST /api/banco` acepta JSON local con `planta` y, de forma opcional, `escenario`, `parametros`, `controlador`, `observador`, `referencia` y `trayectoria`. El perfil alternativo va en `referencia` y las posiciones deseadas van en `trayectoria`. Para delegar la elección de la ley principal, sustituye `controlador` y `observador` por `estrategia` con valor `ia` o `comparar`. Cambiar el recorrido libera la serie fijada.

```python
from lab_adrc.banco import simular_banco

r = simular_banco({
    "planta": "brazo",
    "escenario": "fallo",
    "parametros": {"relevo": 1.753, "fuerza_z": -0.25, "wc_b": 9, "wo_b": 36},
})
print(r["ADRC"]["metricas"])
print([(e["t_s"], e["agente"]) for e in r["ADRC"]["eventos"] if e["grado"] == 90])
```

Para repetir el cálculo, copia la URL tras simular o usa el [ejemplo de reproducción del JSON](control-observadores.md#reproducir-una-exportación). Al fijar un ensayo anterior, `parametros_base` guarda los ajustes de esa segunda curva en el JSON. Cada ejecución asigna identificadores de misión nuevos.

```sh
python -m unittest discover -s tests -p 'test_banco*.py'
python -m unittest discover -s tests -p 'test_relevo_banco.py'
node tests/test_mecanismos.cjs
```
