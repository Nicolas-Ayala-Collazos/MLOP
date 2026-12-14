# ADRC: mantener la posición de una articulación simulada

La misión decide **si B puede retomar**. El controlador local decide **cómo mantener el ángulo** ante una carga. El observador de ADRC no confirma la posición de misión, no cambia el destino ni autoriza una orden.

| Situación | Qué ocurre |
| --- | --- |
| A pierde el enlace | La referencia angular local se mantiene en 0,65 rad. |
| B tiene posición confirmada y una ruta válida hacia la misma meta | La referencia avanza a 1,05 rad; el estado del controlador local no se reinicia. |
| B no tiene posición confirmada o no hay ruta | Se mantiene la referencia de 0,65 rad; no se autoriza la continuación. |
| Aparece una carga externa mientras se mantiene una posición | ADRC estima el efecto de la carga y ajusta el esfuerzo de control. |

La autorización viene de los eventos de la [simulación de relevo](../examples/ros2/movimiento.py). La escala de tiempo de la articulación es didáctica y no mide latencia de ROS 2.

## Comparación reproducible

Desde la raíz del repo, sin instalar ROS 2 ni dependencias extra para este ejemplo:

```bash
python examples/ros2/adrc_brazo.py --svg docs/assets/adrc-brazo.svg
python examples/ros2/adrc_brazo.py --escenario sin_pose
python examples/ros2/adrc_brazo.py --escenario sin_ruta
```

![Error angular después de aplicar una carga: la curva del PD sin compensación converge a casi 2,75 grados y la del ADRC regresa a cero.](assets/adrc-brazo.svg)

| Error absoluto tras aplicar la carga | PD sin compensación | ADRC lineal |
| --- | ---: | ---: |
| Máximo | 2,75° | 1,02° |
| Medio durante la ventana de 5,2 a 8,0 s | 2,38° | 0,23° |

Misma articulación de inercia unitaria, referencia, observador, ganancias PD y límite de esfuerzo en ambas corridas. A los 5,2 s se aplica la misma carga constante de 1,2 unidades de par. El observador de estado extendido estima posición, velocidad y la perturbación total a partir de la posición medida y del esfuerzo aplicado. La única diferencia entre los controladores comparados es que el ADRC resta la perturbación total estimada de su acción de control.

Referencia: [Gernot Herbst, *A Simulative Study on Active Disturbance Rejection Control*](https://arxiv.org/abs/1908.04596).

**Alcance:** es una sola articulación ideal, sin ruido de sensor, hardware ni dinámica de otras articulaciones. No modifica la animación de Blender ni ejecuta el controlador en nodos ROS 2. Mantener una referencia en esta simulación no equivale a una parada de seguridad para un brazo físico.
