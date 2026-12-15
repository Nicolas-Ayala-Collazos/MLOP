# Cubo inercial en el banco ADRC

La [derivación del lazo del cubo](lazos-control.md#cubo-inercial) muestra el signo de la reacción y la influencia de la rueda sobre el rechazo de carga. El [taller del ESO](implementacion-eso.md) reproduce una saturación durante el relevo con los datos de la traza.

El visor 3D muestra un cubo apoyado sobre una arista y una rueda de reacción
alineada con ella. El cubo se controla sobre ese único eje con consigna de 0°.
En el ensayo nominal parte a 2° y recibe un golpe de 0,025 N·m entre 1,00 s
y 1,10 s. El escenario de fallo transfiere el mando de A a B en 2,00 s.

## Dinámica y energía

El modelo rígido del cubo usa el lado $a$, la masa efectiva $m$ y la inercia
axial de la rueda $J_r$. La coordenada $\theta$ mide la inclinación respecto
de la vertical, $v$ es su velocidad angular, $w$ es la velocidad de la rueda
respecto del cuerpo y $\phi$ es su giro relativo. La rueda gira a $v+w$ en
el marco fijo. El cuerpo tiene inercia $J_b=2ma^2/3$ alrededor de la arista y
el coeficiente gravitatorio es $G=mga/\sqrt{2}$. El modelo proviene del
[cubo inercial del laboratorio](cubo-inercial.md).

```text
θ̇ = v                 φ̇ = w
J_b v̇ = G sin(θ) − R(v) + d − u
J_r (v̇ + ẇ) = u
R(v) = viscosidad · v + friccion · tanh(v / 0,05 rad/s)
```

El par del motor $u$ acelera la rueda y actúa con signo opuesto sobre el
cubo. El par del golpe $d$ actúa sobre el cuerpo. La regularización de la
fricción seca representa una transición suave de signo alrededor de cero.
El momento total alrededor de la arista es $H=(J_b+J_r)v+J_rw$. Como el
motor ejerce un par interno, $\dot H=G\sin\theta-R(v)+d$.

El motor entrega como máximo `limite` a rueda detenida. Si el par acelera
el giro relativo, su magnitud máxima disminuye linealmente hasta cero en
`velocidad_max`, la velocidad sin carga. El par de frenado sigue disponible
hasta `limite`. La velocidad de la rueda evoluciona con su ecuación de
movimiento incluso si el cubo arrastra la rueda más allá de esa referencia.
Al alcanzar 45° de inclinación en cualquier sentido, el ensayo termina con
`perdio_equilibrio`, en el límite donde puede tocar el suelo otra cara.

La energía combina la cinética del cuerpo y la rueda con el potencial
gravitatorio. El banco integra el trabajo y la disipación con las mismas
etapas RK4 que el estado, normalmente a 1 ms. El residuo comprueba que la
variación de energía coincida con el trabajo neto menos lo disipado.

```text
E = J_b v²/2 + J_r (v + w)²/2 + G cos(θ)
Ė = d v + u w − R(v) v
```

## Referencia por estados y ADRC

La referencia usa el ángulo, la velocidad y el momento total, y compensa
la gravedad linealizada. El ADRC usa el mismo diseño de realimentación con
ángulo y velocidad estimados. Su observador lineal de estado extendido
recibe el ángulo y el **par aplicado** después de la saturación. El tercer
estado del observador estima la aceleración debida a gravedad, rozamiento,
golpe y diferencias entre la ganancia nominal y la real. El ADRC resta esa
estimación de la aceleración de mando antes de dividir por $b_0=-1/J_b$.
`wc` ajusta las dos leyes, `wo` ajusta el observador y `escala_b0` modifica
la ganancia nominal empleada por ADRC. En el escenario de fallo, B puede
aplicar su propio ajuste de estos controles.

Ambas leyes pueden inclinar temporalmente el cubo para que la gravedad
descargue el momento acumulado. La realimentación de momento se desvanece
al reducir $g$ hasta cero. A gravedad cero puede recuperarse la orientación
y quedar giro residual en la rueda, según el impulso externo y la
disipación del pivote.

## Resultado con los valores nominales

Con gravedad de 9,81 m/s², una rueda de 0,00008 kg·m², motor de 0,040 N·m
y velocidad sin carga de 260 rad/s, ambos ensayos terminan a 4 s con un
error de inclinación inferior a 0,001°. Las métricas se cuentan a partir
del inicio del golpe. La recuperación mide el tiempo hasta quedar dentro de
la banda de ±1° durante el resto del ensayo.

| Control | Pico | RMS | Recuperación |
| --- | ---: | ---: | ---: |
| Referencia por estados | 1,397° | 0,547° | 0,684 s |
| ADRC | 1,386° | 0,432° | 0,453 s |

Con `limite` de 0,005 N·m y `angulo_inicial` de 10°, ambos alcanzan el
límite de caída a 0,229 s. A gravedad cero con los demás valores nominales,
ambos recuperan el equilibrio angular y la rueda conserva un giro relativo
de unos 33 rad/s al terminar.
