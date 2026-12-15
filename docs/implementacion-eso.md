# Implementar y comprobar el ESO del banco 3D

El observador de estado extendido (ESO) estima la posición, la velocidad y la aceleración que queda por explicar después de aplicar el modelo nominal del mando. El ADRC utiliza esa tercera componente para compensar la perturbación total. Esta guía desarrolla el paso que ejecuta `banco.observar`. [Código del banco](../lab_adrc/banco.py).

Las guías complementarias siguen el mando hasta el actuador, describen las cuatro plantas y comparan los estimadores disponibles. [Lazos de control](lazos-control.md), [Dinámica del banco](banco-dinamica.md) y [Controladores y observadores](control-observadores.md).

## Del sensor al estado extendido

Sea $q$ la posición física regulada, $v=\dot q$ su velocidad, $y$ la medición de $q$, $a$ la entrada efectiva que recibe el modelo del observador y $b_0$ su ganancia nominal con signo. Sea $f=\ddot q-b_0a$ la aceleración residual. En el modelo aumentado, la variación de $f$ se representa con una entrada desconocida $w=\dot f$. El modelo de predicción toma $\dot f=0$ y la innovación actualiza $z_3$.

$$
\dot q=v,\qquad \dot v=f+b_0a,\qquad \dot f=w
$$

| Estado estimado | Magnitud | Brazo, péndulo y cubo | Bola |
| --- | --- | --- | --- |
| $z_1$ | Posición $q$ | rad | m |
| $z_2$ | Velocidad $v$ | rad/s | m/s |
| $z_3$ | Aceleración residual $f$ | rad/s² | m/s² |

El banco inicia el ESO con $z=[q(0),0,0]^{\mathsf T}$ a partir de la posición inicial de la planta antes de añadir ruido. Una vez iniciado, $z_3$ recoge el efecto combinado de las cargas, la mecánica omitida y las discrepancias entre la ganancia real y $b_0$. En el cubo con $b_0=-1/J_b$ se cumple $f=[G\sin q-R(v)+d]/J_b$, donde $J_b$ es la inercia del cuerpo, $G\sin q$ es el par gravitatorio, $R(v)$ el de fricción y $d$ el externo. El par externo simulado se exporta como `externo_Nm`. En el péndulo, los estimadores modales guardan el par de carga estimado en `z_par_Nm`. [Dinámica del cubo](../lab_adrc/rotor.py) y [estados de carga del Kalman modal](../lab_adrc/kalman_modal.py).

La innovación es $\nu=y-z_1$. Si $\nu>0$ y $\omega_o>0$, cada término de corrección suma una cantidad positiva. El error de estimación exportado usa $z_1-q$. La ley ADRC resta $z_3$ de la aceleración solicitada antes de pasar por $1/b_0$. Así, una aceleración residual positiva pide un incremento compensatorio negativo de aceleración. En el cubo, ese incremento se obtiene con un par de motor positivo debido al signo de $b_0$. [Leyes del banco](../lab_adrc/control_banco.py) y [convenciones del rotor](../lab_adrc/rotor.py).

## Observabilidad y cálculo de la ganancia

1. Escribe el modelo del canal nominal con $w=0$ para calcular la ganancia. La variable $C$ selecciona la posición y $B$ multiplica la aceleración conocida $b_0a$.

   $$
   A=\begin{bmatrix}0&1&0\\0&0&1\\0&0&0\end{bmatrix},\qquad
   B=\begin{bmatrix}0\\1\\0\end{bmatrix},\qquad
   C=\begin{bmatrix}1&0&0\end{bmatrix}.
   $$

2. Apila $C$, $CA$ y $CA^2$. Las filas son $[1,0,0]$, $[0,1,0]$ y $[0,0,1]$, así que la matriz de observabilidad tiene rango tres. La velocidad y la aceleración residual dejan huella en la evolución de una sola posición cuando la entrada es conocida. El resultado corresponde al canal aumentado de tres estados. Los modos flexibles son coordenadas adicionales del modelo físico. [Observadores de estado, MIT](https://introcontrol.mit.edu/_static/fall25/lectures/CT_Observers.pdf#page=6).

3. Propaga $\dot z=Az+B b_0a+L\nu$ con $L=[\ell_1,\ell_2,\ell_3]^{\mathsf T}$. En el modelo nominal sin ruido, el error $z-[q,v,f]^{\mathsf T}$ evoluciona según $A-LC$. Al desarrollar su determinante característico se obtiene

   $$
   \det(sI-(A-LC))
   =\det\begin{bmatrix}
   s+\ell_1&-1&0\\
   \ell_2&s&-1\\
   \ell_3&0&s
   \end{bmatrix}
   =s^3+\ell_1s^2+\ell_2s+\ell_3.
   $$

4. Sitúa los tres polos en $-\omega_o$. Al igualar los coeficientes con los de $(s+\omega_o)^3=s^3+3\omega_os^2+3\omega_o^2s+\omega_o^3$ se obtiene

   $$
   L=\begin{bmatrix}3\omega_o\\3\omega_o^2\\\omega_o^3\end{bmatrix}.
   $$

   Con $\omega_o$ en rad/s y el radián como unidad angular adimensional, $\ell_1$, $\ell_2$ y $\ell_3$ tienen dimensiones s⁻¹, s⁻² y s⁻³. Al multiplicarlas por $\nu$ se obtienen las unidades de $\dot z_1$, $\dot z_2$ y $\dot z_3$. [Sintonía por ancho de banda de Herbst](https://arxiv.org/abs/2011.01044).

## Paso discreto y orden de la traza

El ESO usa Euler explícito. Cada derivada se evalúa con el mismo vector previo $z_k$ y el mismo mando efectivo $a_k$. Con un paso de control $h$ en segundos, el avance es

$$
z_{k+1}=z_k+h
\begin{bmatrix}
z_{2,k}+3\omega_o\nu_k\\
z_{3,k}+b_0a_k+3\omega_o^2\nu_k\\
\omega_o^3\nu_k
\end{bmatrix},
\qquad \nu_k=y_k-z_{1,k}.
$$

La matriz del error nominal es $I+h(A-LC)$. Cada polo continuo $\lambda=-\omega_o$ se transforma en $1+h\lambda=1-h\omega_o$. La condición de estabilidad asintótica del error nominal es $|1-h\omega_o|<1$, equivalente a $0<h\omega_o<2$. Con $h=0{,}001$ s y $\omega_o=20$ rad/s, los tres polos discretos quedan en $0{,}98$. La matriz de observabilidad de Euler también tiene rango tres para $h>0$. Sus filas son $[1,0,0]$, $[1,h,0]$ y $[1,2h,h^2]$, con determinante $h^3$. El margen obtenido describe el error del modelo nominal del observador. El ruido, la saturación y los modos físicos intervienen además en el lazo cerrado. [Derivación adicional del lazo nominal](adrc-desde-cero.md).

En cada instante $t_k$, el banco sigue este orden.

1. Lee la posición simulada y genera $y_k$, con ruido si se configuró. Calcula $\nu_k$ con el $z_k$ que dejó el intervalo anterior.
2. Resuelve el relevo si corresponde. Con autoridad confirmada, calcula `pedido_Nm` a partir del estado previo y los sensores que correspondan. El limitador produce `aplicado_Nm`.
3. Si toca guardar, registra $t_k$, la medición, la innovación, **$z_k$ previo**, el par pedido y el aplicado al comienzo del intervalo. Se guardan filas cada 10 ms y en los hitos, incluso cuando el paso de control es de 0,5 o 1 ms.
4. Si sigue el ensayo, calcula $a_k$ con el par aplicado y actualiza el ESO para obtener $z_{k+1}$. La planta avanza el mismo intervalo con RK4 y mantiene el par durante todo el paso, con subpasos físicos cuando se requieren. La fila terminal registra el estado disponible y termina el bucle antes de otro avance.

Para el ESO, `estimacion.instante` vale `previo`. Las matrices exportadas son $F=I+hA$, $B_d=hB$ y $H=C$. El producto que entra por $B_d$ es $b_0a_k$ y la corrección discreta es $hL\nu_k$. El JSON publica el $L$ continuo del perfil vigente al terminar. Luenberger y las variantes de Kalman corrigen con la medida actual antes de formar el mando y registran el estado posterior a esa corrección. [Bucle y metadatos del ensayo](../lab_adrc/banco.py), [Luenberger y Kalman reducido](../lab_adrc/observadores.py) y [Kalman modal](../lab_adrc/kalman_modal.py).

## Entrada efectiva y sensores por planta

Sea $u$ el par aplicado después de limitarlo, en N·m, y $u_{\rm eq}$ el sesgo de equilibrio. El banco multiplica la ganancia de la tabla por el factor `escala_b0` del perfil vigente. En los tres canales angulares, $b_0$ se expresa en (rad/s²)/(N·m).

| Planta | Medición $y$ del ESO | Entrada efectiva $a$ | Ganancia nominal de la planta | Qué usa el mando ADRC con ESO |
| --- | --- | --- | --- | --- |
| [Brazo](../lab_adrc/brazo.py) | Ángulo de la articulación | $u-u_{\rm eq}$ en N·m | $1/J$, con $J$ la inercia de la articulación | $z_1$, $z_2$ y $z_3$. La consigna de par suma el sesgo por gravedad y resorte en equilibrio. |
| [Bola](../lab_adrc/flexibles.py) | Posición longitudinal de la bola | Consigna virtual de inclinación en rad, reconstruida desde $u$ | $9{,}81/1{,}4$ en (m/s²)/rad | Posición y velocidad de la bola por el canal medido del simulador, y $z_3$. El servo interior usa la inclinación y velocidad de la viga. |
| [Péndulo](../lab_adrc/flexibles.py) | Ángulo absoluto de la base | $u-u_{\rm eq}$ en N·m | $1/(p^{\mathsf T} M p)$, con $p$ la dirección de equilibrio por unidad de ángulo de base y $M$ la matriz de masa | Ángulo de base medido, $z_2$ y $z_3$. |
| [Cubo](../lab_adrc/rotor.py) | Ángulo del cuerpo | $u$ en N·m, con límite que depende de la velocidad de rueda | $-1/J_b$, con $J_b$ la inercia del cuerpo | $z_1$, $z_2$ y $z_3$, más el momento auxiliar calculado con las velocidades del cuerpo y de la rueda en el simulador. |

En la bola, el lazo exterior pide una variación de inclinación respecto al equilibrio. El servo recorta esa consigna a ±0,20 rad antes de producir el par pedido. Si $\theta$ y $\dot\theta$ son la inclinación y su velocidad medidas, y $K_p$ y $K_d$ las ganancias del servo, al despejar su ley con el par aplicado se obtiene

$$
a=\theta-\theta_{\rm eq}
  +\frac{u-u_{\rm eq}+K_d\dot\theta}{K_p}.
$$

Este valor representa la consigna equivalente que el servo habría necesitado para producir el par realizable en ese instante. La inclinación física sigue su propia dinámica. El mismo $b_0a$ alimenta al Kalman reducido. Luenberger suma la aceleración nominal de la mecánica al predecir. Kalman FEM y Kalman FEM 2 reciben directamente $u$ en N·m, incluido el sesgo, y modelan la flexión de los eslabones. Con GPI, el observador solo se usa para diagnóstico. PID y Estados usan posición y velocidad, con ángulo de base medido en el péndulo. En ese caso, las variantes FEM aportan una velocidad proyectada y filtrada al lazo. [Cascada flexible](../lab_adrc/flexibles.py), [selección de señales por ley](../lab_adrc/control_banco.py) y [predicción modal](../lab_adrc/kalman_modal.py).

## Comprobación manual de un paso

Toma $h=0{,}001$ s, $\omega_o=20$ rad/s y un canal angular con $b_0=20$ (rad/s²)/(N·m). Parte de $z_k=(0{,}10,\,-0{,}20,\,-0{,}50)$ y aplica $a_k=0{,}03$ N·m con $y_k=0{,}102$ rad.

1. La innovación es $0{,}002$ rad y la aceleración nominal del mando es $20\cdot0{,}03=0{,}60$ rad/s².
2. Con $L=(60,1200,8000)^{\mathsf T}$, las tres correcciones son $0{,}12$ rad/s, $2{,}40$ rad/s² y $16$ rad/s³.
3. Las derivadas son $(-0{,}08,\,2{,}50,\,16)$ en rad/s, rad/s² y rad/s³. Después de un paso, $z_{k+1}=(0{,}09992,\,-0{,}19750,\,-0{,}48400)$.

Ejecuta este bloque como Python desde la raíz del repositorio.

```python
from math import isclose

from lab_adrc.banco import observar

z = observar([0.10, -0.20, -0.50], medida=0.102, entrada=0.03,
             b0=20, wo=20, h=0.001)
esperado = [0.09992, -0.19750, -0.48400]
assert all(isclose(a, b, rel_tol=0, abs_tol=1e-12) for a, b in zip(z, esperado))
```

## Comprobación del par aplicado y del relevo

El cubo arranca inclinado y limita el par de motor. Programa el relevo a los 11 ms y la carga a los 12 ms para guardar dos hitos consecutivos entre las filas periódicas de 10 y 20 ms. El bloque comprueba que la fila de B conserva la estimación calculada por A, y que el paso siguiente usa la nueva ganancia de B. También comprueba que sustituir el par aplicado por el pedido daría una velocidad estimada diferente.

```python
from math import isclose

from lab_adrc.banco import observar, simular_banco

resultado = simular_banco({
    "planta": "cubo",
    "escenario": "fallo",
    "parametros": {"duracion": 0.2, "paso_ms": 1, "instante": 0.012,
                   "relevo": 0.011, "limite": 0.005, "wo": 50, "wo_b": 80},
})
ensayo = resultado[resultado["principal"]]
assert ensayo["estado"] == "completo"
assert ensayo["estimacion"]["instante"] == "previo"
assert ensayo["estimacion"]["L"] == [240, 19200, 512000]
filas = {fila[0]: dict(zip(ensayo["columnas"], fila)) for fila in ensayo["muestras"]}
assert [filas[t]["agente"] for t in (0.010, 0.011, 0.012)] == ["A", "B", "B"]

for t, siguiente, wo in ((0.010, 0.011, 50), (0.011, 0.012, 80)):
    fila = filas[t]
    columnas_z = ("z1_rad", "z2_rad_s", "z3_rad_s2")
    z = [fila[c] for c in columnas_z]
    medida = fila["medida_rad"]
    b0 = ensayo["b0_nominal"]
    assert b0 < 0 and abs(fila["pedido_Nm"]) > abs(fila["aplicado_Nm"])
    assert isclose(fila["innovacion_rad"], medida - z[0], abs_tol=1e-12)
    esperado = observar(z, medida, fila["aplicado_Nm"], b0, wo, h=0.001)
    obtenido = [filas[siguiente][c] for c in columnas_z]
    assert all(isclose(a, b, rel_tol=0, abs_tol=1e-12)
               for a, b in zip(esperado, obtenido))
    con_pedido = observar(z, medida, fila["pedido_Nm"], b0, wo, h=0.001)
    assert abs(con_pedido[1] - obtenido[1]) > 1e-3
```

Con esta configuración, a los 11 ms se piden aproximadamente 0,01274147 N·m y se aplican 0,00498712 N·m. La fila del relevo registra $z_3\approx0{,}05854143$ rad/s² y la de los 12 ms registra $z_3\approx0{,}12469959$ rad/s². La carga comienza a los 12 ms y actúa en el intervalo que sigue a esa fila.

## Ajustar con ruido, límites y cambio de agente

- Fija la planta, $h$, la carga y la semilla. Con una referencia fijada en el visor, cambia solo $\omega_o$. Una frecuencia mayor acelera los polos nominales en el rango del banco y amplifica la corrección de ruido, especialmente la de $z_3$, proporcional a $\omega_o^3$. Compara el RMSE de posición y velocidad, el par RMS y la limitación, además del error de seguimiento.
- Si el mando fluctúa al subir el ruido, ensaya un $\omega_o$ menor. Si el actuador pasa mucho tiempo limitado, inspecciona el par pedido, el aplicado y la velocidad de rueda cuando corresponda. El ESO usa la entrada realizable para evitar atribuir al residual una aceleración que el actuador nunca aportó. Si el seguimiento exige más par del disponible, ensaya menor $\omega_c$ o una carga menor para distinguir el efecto del límite. [Tratamiento de la saturación en ADRC, Herbst](https://arxiv.org/abs/1908.04610).
- B hereda las ganancias efectivas de A salvo ajustes con sufijo `_b`, como `wo_b`, `wc_b` y `escala_b0_b`. Una vez autorizado, `ControlBanco.ajustar` cambia las ganancias del mismo controlador. El banco conserva $z_k$, el estado mecánico y el generador de ruido. Con el mismo perfil, el relevo mantiene la trayectoria. Si cambia $\omega_o$, el nuevo $L$ modifica el avance al instante siguiente. Si cambian $\omega_c$ o $b_0$, también pueden cambiar los pares pedidos en la propia fila del relevo. Si la autorización falla, el banco registra mando cero y termina el ensayo. [Ajuste de ganancias](../lab_adrc/control_banco.py), [bucle del banco](../lab_adrc/banco.py) y [protocolo de relevo](banco-ros2.md).
