# Del ángulo medido al relevo: planta, ADRC y agentes

La función de esta página corresponde al hombro normalizado de la misión ROS. El [banco de cuatro plantas](banco-dinamica.md) tiene sus propias [funciones abiertas y cerradas](lazos-control.md), [leyes de control](control-observadores.md) y [comprobaciones del ESO](implementacion-eso.md).

Este documento describe **la planta sintética que ya ejecuta el paquete**. No es un modelo identificado del CAD ni de un motor físico. La visualización utiliza las piezas STL, pero la simulación es de una sola articulación, sin gravedad, elasticidad, holgura ni ruido. Usa par e inercia normalizados.

Si es tu primer encuentro con el tema, sigue [ADRC desde cero](adrc-desde-cero.md): diagramas, comparación de lazos, álgebra lineal y elección del microcontrolador.

## 1. Función de transferencia de la planta

Definimos `θ` como ángulo del hombro, `u` como esfuerzo de control y `d` como par externo aplicado. El modelo representa inercia `J` y amortiguamiento viscoso `b`:

```text
J · θ̈ + b · θ̇ = u + d

En el código: J = 1, b = 0,65
θ̇ = v
v̇ = u − 0,65 · v + d
```

Con condiciones iniciales nulas, la transformada de Laplace da:

```text
(J s² + b s) Θ(s) = U(s) + D(s)

Planta nominal (D = 0): G(s) = Θ(s)/U(s)
        1                      1
G(s) = —————————— = —————————————————
       J s² + b s        s(s + 0,65)

Polos: s = 0 y s = −0,65.
```

El integrador indica que la posición acumula velocidad. Sin control de posición, un par constante termina produciendo movimiento sostenido; la fricción desacelera, pero no devuelve el brazo a un ángulo objetivo. En esta planta el par externo entra por el mismo canal dinámico que `u`. La fórmula **no** incluye el controlador, los retardos de DDS ni la trayectoria.

Para un brazo real, alrededor de un punto de trabajo podría estimarse `J`, `b` y una rigidez efectiva `k`, incluyendo la gravedad linealizada cuando corresponda. Eso daría `1/(J s² + b s + k)` del par al ángulo. El modelo desde corriente o PWM sería distinto: requiere conocer o identificar la dinámica del actuador. No es correcto obtener esas constantes solo de los STL.

## 2. Qué estima ADRC y cómo corrige

Se reescribe el modelo como `θ̈ = b₀ u + f`. En este ejemplo `b₀=1` y `f = −0,65 θ̇ + d`. La simulación conoce `d` para aplicar la prueba, **pero el observador recibe el ángulo medido y el esfuerzo que realmente se aplicó**, no la carga.

| Estado estimado | Qué representa |
| --- | --- |
| `z₁` | Ángulo |
| `z₂` | Velocidad angular |
| `z₃` | Perturbación total estimada, incluida la fricción no modelada por el observador |

Para `e = θ − z₁`, el observador y la acción de control son:

```text
ż₁ = z₂ + 3ωₒ e
ż₂ = z₃ + b₀u + 3ωₒ² e
ż₃ = ωₒ³ e

u_sin_saturar = [ωc²(r − z₁) − 2ωc z₂ − z₃] / b₀
u = limitar(u_sin_saturar, −4, +4)
```

`r` es el ángulo objetivo ya autorizado. En la demo `ωc=5 rad/s`, `ωₒ=20 rad/s` y se integra por Euler cada `0,002 s` simulados. El nodo avanza diez pasos y publica `/joint_states` cada 20 ms nominales. Estos valores no representan un lazo de tiempo real ni ganancias seguras para un motor.

## 3. La aplicación en pasos, de A a B

1. El agente A propone el próximo punto (por ejemplo, **cruce**). La orden se valida por misión, revisión, turno y transición permitida. Cada punto se traduce en un objetivo angular; el cruce corresponde a **0,45 rad** y la meta a **1,05 rad**.
2. ADRC mueve la planta hacia el objetivo. El simulador **no** confirma que llegó por recibir la orden: exige error angular de hasta **0,015 rad** y velocidad de hasta **0,035 rad/s**, durante **25 muestras** consecutivas (50 ms de integración).
3. En el escenario `fallo`, se rechaza el siguiente movimiento directo de A antes de ejecutarlo. B recibe por DDS el estado del último punto confirmado y el turno. Su mensaje compacto lleva misión, revisión, agente y próximo punto; el ángulo no lo inventa el agente.
4. El mismo lazo ADRC, con el mismo estado interno, lleva la articulación a **desvío** y luego a **meta**. Rust recibe la llegada solo cuando el nodo confirma la posición de destino. En `aislado`, B no obtiene autorización y la referencia no avanza.
5. El visor lee la telemetría simulada y dibuja la rotación del STL de `brazo_link`; no forma parte del lazo de control. El observador de ADRC no autoriza órdenes y Rust no manda PWM.

## 4. Reproducir e interpretar la comparación

Desde la raíz del repositorio:

```bash
python examples/ros2/adrc_brazo.py --svg docs/assets/adrc-brazo.svg
python examples/ros2/adrc_brazo.py --escenario sin_pose
```

Es un ensayo diferente del pulso breve del visor: aplica un escalón de par de **1,2 unidades normalizadas** a los **5,2 s** y compara durante 2,8 s las mismas referencias y el mismo límite de esfuerzo. El PD de referencia usa las mismas ganancias y el mismo observador pero no resta `z₃`.

| Error angular tras el escalón | PD sin compensación | ADRC |
| --- | ---: | ---: |
| Máximo | 2,75° | 1,02° |
| Medio | 2,38° | 0,23° |

![Desviación angular tras el escalón de carga](assets/adrc-brazo.svg)

**Interpretación:** en esta corrida, compensar la perturbación redujo la desviación. Eso no demuestra que ADRC sea siempre mejor, ni valida la mecánica o el control físico. Para el siguiente nivel, mantén separado el relevo, añade gravedad, masa e inercia en Gazebo y valida con distintas cargas; antes de conectar un actuador hacen falta protección y mediciones de banco.

Fuentes: [Herbst, introducción práctica a ADRC](https://arxiv.org/abs/1908.04596) y [análisis mediante funciones de transferencia](https://arxiv.org/abs/2011.01044). Planta implementada en [articulacion.py](../ros2_ws/src/mlop_brazo/mlop_brazo/articulacion.py); autorización y confirmación en [mision_brazo.py](../ros2_ws/src/mlop_brazo/mlop_brazo/mision_brazo.py).
