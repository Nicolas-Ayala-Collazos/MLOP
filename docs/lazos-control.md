# Lazo abierto y lazo cerrado en las cuatro plantas

**¿Qué le pasa al brazo si el motor sostiene el par de equilibrio y alguien empuja la punta?** Primero se puede medir cuánto cede el mecanismo. Después se puede repetir el empuje dejando que el controlador corrija el movimiento. La diferencia entre esas dos curvas es el punto de partida de esta guía.

[Probar las curvas](http://127.0.0.1:8081/lazos) · [Brazo](#brazo) · [Bola sobre viga](#bola-sobre-viga) · [Péndulo doble](#péndulo-doble) · [Cubo inercial](#cubo-inercial) · [Cierre con ESO](#cierre-con-eso) · [PID, GPI y estados](control-observadores.md#funciones-nominales-de-control)

Desde la raíz de MLOP, con Python 3.10 o posterior, puedes [abrir el banco](banco-dinamica.md#arranque) y entrar en **Guía → Explorar lazo abierto, lazo cerrado y ESO**. También puedes generar una guía interactiva sin servidor.

```sh
python -m lab_adrc.lazos --html reports/lazos-control.html
```

Abre `reports/lazos-control.html` en un navegador. Elige una planta, desplaza el cursor temporal y desactiva la respuesta libre para examinar las dos curvas cerradas. En la sección de frecuencia compara la magnitud y la fase a la misma frecuencia.

En **Funciones de transferencia** elige la planta libre, el retorno abierto, el seguimiento o la carga externa. El selector de ley permite alternar entre el clásico y ADRC con ESO. **Ver coeficientes** muestra las listas en potencias descendentes para reproducir el cociente con [`tf` en MATLAB](https://www.mathworks.com/help/control/ref/tf.html) o [`tf` en Octave](https://octave.sourceforge.io/control/function/tf.html). El ejemplo en Python de esta guía funciona con la biblioteca estándar.

## Qué se abre y qué se cierra

En **lazo abierto** el motor mantiene un par prefijado. La medición se registra y la perturbación puede apartar al mecanismo del equilibrio. En **lazo cerrado** el mando cambia con la posición y la velocidad medidas o estimadas. En ADRC también se compensa una aceleración residual estimada. La carga externa se aplica a la planta y el ESO trabaja con las señales disponibles.

```mermaid
flowchart LR
    Ref["Consigna"] --> Ctrl["Ley de control"]
    Ctrl --> Act["Servo y límite de par"]
    Act -->|Par aplicado| Mec["Mecánica"]
    Carga["Carga externa"] --> Mec
    Mec --> Med["Sensores"]
    Med -->|Posición| Obs["ESO"]
    Act -->|Entrada efectiva| Obs
    Obs -->|Estados estimados| Ctrl
    Med -->|Señales auxiliares| Ctrl
```

En la bola, la entrada efectiva se reconstruye con el par y las mediciones del servo. En el clásico del péndulo solo se toma la velocidad del ESO. En el [taller del observador](implementacion-eso.md) se detalla qué señal entra en cada ley y en qué instante.

| Pregunta | Función | Experimento |
| --- | --- | --- |
| ¿Qué hace la mecánica? | $P(s)=Y(s)/U(s)$ | Se aplica un incremento de par al motor con el control desconectado y sin carga externa. |
| ¿Qué vuelve al punto de corte? | $L(s)$ | Se abre el lazo en el motor. Se calcula el negativo de la orden que vuelve por unidad inyectada tras el corte, con la dinámica del controlador resuelta internamente. |
| ¿Cómo sigue una consigna? | $T_r(s)=Y(s)/R(s)$ | Se inyecta un pequeño cambio en el término proporcional con los sesgos fijos y sin carga. |
| ¿Cómo rechaza la carga? | $T_d(s)=Y(s)/D(s)$ | Se mantiene la consigna y se aplica un par externo a la mecánica. |

Las mayúsculas representan transformadas de Laplace de **incrementos** con condiciones iniciales incrementales nulas. $s$ es la variable compleja. $U$ es el par del motor respecto del sesgo, $D$ el par externo, $R$ la referencia incremental y $Y$ la salida física. Las unidades de $P$ y $T_d$ son rad/(N·m) o m/(N·m). $L$ y $T_r$ son adimensionales.

**Dos precauciones al comparar.** Las curvas de tiempo inyectan $D$ desde el instante cero y muestran $Y$. Con el motor abierto son $Y=P D$ en las tres primeras plantas y $Y=-P D$ en el cubo. El canal $R$ es una prueba matemática de referencia. Cambiar `objetivo` en el banco reconstruye la pose y el sesgo de equilibrio. El cubo siempre intenta volver a la vertical.

## Del diagrama a una función

Para una planta con el par proporcional a $C_rR-C_yY$ y carga que suma en el mismo eje se tiene

$$
Y=P(C_r R-C_y Y+D)
\quad\Longrightarrow\quad
L=P C_y,\qquad
T_r=\frac{P C_r}{1+L},\qquad
T_d=\frac{P}{1+L}.
$$

La conocida expresión $T_r=L/(1+L)$ exige $C_r=C_y$. Aquí la derivada se toma sobre la salida. Un cambio de consigna no se deriva. La bola añade la realimentación de su servo y el cubo mide también el momento angular. En sus apartados se cierran esos canales por separado. Véase el desarrollo de [sensibilidad y seguimiento de Åström y Murray, capítulo 12](https://www.cds.caltech.edu/~murray/books/AM08/pdf/fbs-loopsyn_17Aug2019.pdf#page=4).

### Punto de trabajo

Se usan los valores iniciales de [`banco.campos`](../lab_adrc/banco.py), gravedad de 9,81 m/s², factor de $b_0$ igual a uno, sin fuerzas adicionales, ruido, saturación ni cambios de perfil. Los ángulos se calculan en radianes y las distancias en metros. La pantalla convierte a grados y milímetros.

| Planta | Punto de trabajo | $b_0$ | $\omega_c$ | $\omega_o$ |
| --- | --- | ---: | ---: | ---: |
| Brazo | 30°, con carga de 0,12 kg | 72,7273 | 6 | 24 |
| Bola | Centro del riel, 0,20 m | 7,00714 | 4,5 | 12 |
| Péndulo | Dos eslabones verticales invertidos | 5,91245 | 6 | 11 |
| Cubo | Cuerpo vertical y rueda en reposo | −416,667 | 9 | 140 |

Los anchos de banda se expresan en rad/s. $b_0$ convierte el par incremental en aceleración angular, salvo en la bola, donde convierte inclinación virtual en aceleración longitudinal. La fricción regularizada $b v+f_c\tanh(v/\epsilon)$ tiene pendiente $b_* = b+f_c/\epsilon$ en reposo. Este término puede dominar el comportamiento para velocidades pequeñas. Con movimientos mayores se recupera la curva no lineal de [la simulación](banco-dinamica.md#física-y-control).

En las expresiones siguientes, $C_r,C_y,C_H$ producen la orden exterior $a=C_rR-C_yY-C_H H$, donde $H$ es el momento del cubo. Se dan los coeficientes de los comparadores clásicos. Para obtener las funciones de **ADRC con ESO** se sustituyen por los de la [sección de cierre](#cierre-con-eso). El [programa de cálculo](../lab_adrc/lazos.py) evalúa ambas variantes.

## Brazo

[Explorar el brazo](http://127.0.0.1:8081/lazos?planta=brazo) · [Mecánica y actuador](../lab_adrc/brazo.py)

El ángulo positivo eleva la punta. La gravedad se opone al motor con $G\cos q$. Con $q_*=30^\circ$, el motor sostiene $u_*=G\cos q_*+kq_*=0{,}573460$ N·m. Al escribir $q=q_*+y$ y conservar términos de primer orden, la gravedad aporta una rigidez **negativa** al lado izquierdo.

$$
\begin{aligned}
J&=(m/3+M)\ell^2=0.01375, & G&=g\ell(m/2+M)=0.662175,\\
J\ddot y+b_*\dot y+(k-G\sin q_*)y&=u+d, &
b_*&=0.04+0.012/0.02=0.64.
\end{aligned}
$$

La planta y el retorno del PD, con $k_p=6^2$, $k_d=12$ y $b_0=1/J$, son

$$
P=\frac{1}{0.01375s^2+0.64s-0.3310875},
\qquad
L=P\frac{k_p+k_ds}{b_0}
=\frac{0.165s+0.495}{0.01375s^2+0.64s-0.3310875}.
$$

La consigna entra por $C_r=k_p/b_0$ y el par externo se suma directamente. El resultado es

$$
T_r=\frac{0.495}{0.01375s^2+0.805s+0.1639125},
\qquad
T_d=\frac{1}{0.01375s^2+0.805s+0.1639125}.
$$

**Lectura del resultado.** La planta libre tiene un polo en $+0.51170$ s⁻¹. Un pequeño desvío puede crecer incluso con rozamiento. El PD vuelve positiva la rigidez total, pero conserva error bajo una carga constante. Para un escalón de 0,001 N·m, el valor final del modelo PD es $0.001/0.1639125=0.006101$ rad, aproximadamente 0,350°. La ventana de la guía termina a 1,2 s, antes de llegar a ese valor. A ese instante el PD lleva 0,0751° y ADRC con ESO lleva 0,0205°.

![Curvas del brazo ante un escalón de 0,001 N·m. La tabla compara fase y magnitud a 6 rad/s y la última fracción muestra el rechazo de carga del PD.](assets/lazos-brazo.png)

La fracción de la imagen tiene denominador mónico, con coeficiente uno en $s^2$. Para obtenerla divide el numerador y el denominador de $T_d$ por 0,01375. El resultado conserva la misma respuesta.

## Bola sobre viga

[Explorar la bola](http://127.0.0.1:8081/lazos?planta=bola) · [Modelo flexible](banco-flexibles.md#bola-sobre-viga) · [Servo y mediciones](../lab_adrc/flexibles.py)

La salida $y$ es el desplazamiento desde el centro. El motor inclina la viga un ángulo $\alpha$ y la gravedad hace rodar la bola. La masa efectiva de rodadura es $m_e=1.4m_b$ y el peso vale $W=m_b g=0.7848$ N. La pendiente del primer modo en el centro simétrico es cero. Allí la variación de flecha se desacopla a primer orden, pero la flecha estática $\eta_*=0.0104499$ m sigue aportando rigidez mediante la curvatura de la forma modal $\phi$.

$$
\begin{aligned}
D_x&=m_e s^2+b_{x*}s-W\eta_*\phi''(0.2)
    =0.112s^2+0.14s+0.517126,\\
D_\alpha&=J s^2+b_{\alpha*}s+k_\alpha
    =0.00426667s^2+0.19s+1.8,\\
D_x Y&=W A_\alpha,\qquad D_\alpha A_\alpha=U+D+WY.
\end{aligned}
$$

En estas ecuaciones $A_\alpha$ representa la transformada del ángulo incremental. Despeja primero la inclinación. Con $\Delta=D_xD_\alpha-W^2$ se obtiene

$$
P=\frac{W}{\Delta},\qquad
P_\alpha=\frac{A_\alpha}{U}=\frac{D_x}{\Delta}.
$$

El servo pide $U=K_i a-I(s)A_\alpha$ con $K_i=J\,32^2=4.369067$ e $I(s)=K_i+2J\,32s=4.369067+0.273067s$. El subíndice $i$ significa interior. El PD exterior pide una inclinación, con $C_r=20.25/b_0$ y $C_y=(20.25+9s)/b_0$. Se cierran ambos caminos en el motor.

$$
L=I P_\alpha+K_i C_y P,\qquad
T_r=\frac{K_i C_r P}{1+L},\qquad
T_d=\frac{P}{1+L}.
$$

**Ejemplo.** La cascada PD da $T_r=69.43408/D_c$ y $T_d=5.499206/D_c$, donde

$$
D_c=0.00334848s^4+0.36760032s^3+5.311213s^2+38.589403s+87.472384.
$$

Si se abre solo el lazo exterior, el servo sigue regulando la inclinación y la planta vista desde la consigna virtual es $K_i P/(1+I P_\alpha)$. El conocido modelo de bola con inclinación impuesta aproxima otro punto de entrada. Para objetivos fuera del centro hay que retener el acoplamiento con la flecha y volver a linealizar.

## Péndulo doble

[Explorar el péndulo](http://127.0.0.1:8081/lazos?planta=pendulo) · [Ecuaciones de los dos eslabones](banco-flexibles.md#péndulo-doble-invertido) · [Ensamblaje FEM](../lab_adrc/plantas_fem.py)

El par actúa en el primer eje y el segundo se mueve por acoplamiento. El vector $q=[\theta_1,\theta_2,\eta_1,\eta_2]^\mathsf{T}$ contiene los dos ángulos absolutos y las dos flexiones. Sea $e_1=[1,0,0,0]^\mathsf{T}$ y sea $h_b$ el vector de giro relativo de la bisagra. Las matrices `M`, `D`, `K_total` y `eje_bisagra` se encuentran en `modelo.matrices` del JSON del banco.

$$
\begin{aligned}
D_* &= D_{\mathrm{visc}}+
\frac{\tau_{c1}}{0.08}e_1e_1^\mathsf{T}
+\frac{\tau_{c2}}{0.08}h_b h_b^\mathsf{T},\\
Z(s)&=s^2M+sD_*+K_\mathrm{total},\qquad
Z(s)Q=e_1(U+D),\qquad Y=e_1^\mathsf{T}Q.
\end{aligned}
$$

La planta abierta es de orden ocho en este modelo de un modo por eslabón. La notación $Z_{2:4,2:4}$ indica que se eliminan la primera fila y la primera columna.

$$
P=e_1^\mathsf{T} Z^{-1}e_1
=\frac{\det Z_{2:4,2:4}}{\det Z}.
$$

El banco se apoya en la dirección estática de equilibrio $p$ para fijar $b_0=1/(p^\mathsf{T}Mp)=5.912446$. A frecuencias altas, $s^2P(s)$ tiende a $e_1^\mathsf{T}M^{-1}e_1=3016.773$. Esa diferencia muestra lo que se pierde al sustituir las cuatro coordenadas por una sola inercia.

**Cierre clásico.** El término proporcional usa el ángulo medido y el derivativo usa $z_2$ del ESO. Con $E=(s+11)^3$, el observador da $E Z_2=(363s^2+1331s)Y+b_0s(s+33)U$. Al sustituirlo en $b_0U=36(R-Y)-12Z_2$ resulta

$$
\begin{aligned}
Q_c&=b_0[E+12s(s+33)],\\
C_y&=\frac{36E+12(363s^2+1331s)}{Q_c},
& C_r&=\frac{36E}{Q_c},\\
L&=P C_y, & T_r&=\frac{P C_r}{1+L},\qquad T_d=\frac{P}{1+L}.
\end{aligned}
$$

**Ejemplo.** A 6 rad/s, $P(j6)=0.07351-0.02204j$ y $L(j6)=0.62410+0.25005j$. El módulo de $T_d$ es 0,04670 rad/(N·m) con el comparador y 0,04468 con ADRC y ESO. Sustituir $z_2$ por la derivada exacta del ángulo daría un retorno diferente. Con los modelos [Kalman FEM y FEM 2](control-observadores.md#kalman-fem-del-péndulo) cambian los estados, las mediciones y el tratamiento de la velocidad.

## Cubo inercial

[Explorar el cubo](http://127.0.0.1:8081/lazos?planta=cubo) · [Equilibrio sobre una arista](banco-rotor.md) · [Rueda y limitador](../lab_adrc/rotor.py)

El motor entrega par positivo a la rueda y el cuerpo recibe la reacción opuesta. Un golpe positivo actúa directamente sobre el cuerpo. El equilibrio local es la vertical con velocidad de rueda cero. En `/banco` el cubo arranca a 2° por defecto y el golpe termina al cabo de 100 ms. La guía empieza en 0° y mantiene la carga para aislar la respuesta al escalón.

Con $J=0.0024$, $G=0.24972183$ y $B=0.001+0.0002/0.05=0.005$, la dinámica linealizada da

$$
Z=Js^2+Bs-G,\qquad ZY=D-U,\qquad
P=-\frac{1}{Z}.
$$

En la planta libre $Y/D=+1/Z$. El momento $H=(J+J_r)\dot y+J_r w$, con $w$ la velocidad relativa de la rueda, cumple $H=JsY+U/s$ para incrementos iniciales nulos. Esta relación conserva el efecto del motor sobre la rueda. El ángulo acumulado de la rueda se usa en el visor y queda fuera del retorno.

**Cierre con momento.** El controlador pide $U=C_rR-C_yY-C_H H$. Para el clásico, $b_0=-1/J$ y [`Rotor.ganancias`](../lab_adrc/rotor.py) entrega $k_p=159.04404$, $k_d=22.33578$, $k_h=1406.35746$. La compensación de gravedad añade $G/J$ al término de posición.

$$
C_r=\frac{k_p}{b_0},\qquad C_y=\frac{k_p+k_ds+G/J}{b_0},
\qquad C_H=\frac{k_h}{b_0}.
$$

Al abrir en el par motor hay dos retornos. Al cerrar, la carga aparece en el numerador por su efecto sobre el momento.

$$
\begin{aligned}
L&=C_yP+C_H\left(JsP+\frac1s\right),\\
T_r&=\frac{P C_r}{1+L},
& T_d&=\frac{1+C_H/s}{Z(1+L)}.
\end{aligned}
$$

**Ejemplo.** Con el clásico, el cierre queda

$$
\begin{aligned}
D_c&=s^3+24.41911s^2+152.01225s+351.19816,\\
T_r&=\frac{159.04404s}{D_c},
& T_d&=\frac{416.66667s-1406.35746}{D_c}.
\end{aligned}
$$

El cero positivo de $T_d$ está en $s=Jk_h\approx3.37526$ s⁻¹. Al inicio el par positivo inclina el cuerpo hacia un lado. Para descargar el momento ante un par sostenido el cuerpo necesita inclinarse hacia el opuesto, donde la gravedad compensa la carga. En este mecanismo la fórmula simplificada $P/(1+L)$ omitiría tanto el signo del golpe como el camino del momento.

## Cierre con ESO

Esta sección permite obtener $L$, $T_r$ y $T_d$ con **ADRC y ESO** en cada apartado anterior. Para seguir primero los cálculos muestra a muestra, empieza por [implementar el ESO](implementacion-eso.md). Aquí se usa el equivalente continuo para separar medición, entrada al observador y control, como en el [análisis por funciones de transferencia de Herbst](https://arxiv.org/abs/2011.01044).

Sean $\ell_1=3\omega_o$, $\ell_2=3\omega_o^2$, $\ell_3=\omega_o^3$ y $E=(s+\omega_o)^3$. El observador recibe $Y$ y la entrada realizable $a$. Al transformar sus tres ecuaciones y eliminar la innovación queda

$$
\begin{aligned}
E\,\mathbf Z &= A_y Y + b_0 B_a a,\\
A_y&=\begin{bmatrix}
\ell_1s^2+\ell_2s+\ell_3\\
\ell_2s^2+\ell_3s\\
\ell_3s^2
\end{bmatrix},&
B_a&=\begin{bmatrix}s\\s(s+\ell_1)\\-\ell_3\end{bmatrix}.
\end{aligned}
$$

La tercera fila da $Z_3=\ell_3(s^2Y-b_0a)/E$. Es una estimación filtrada de la **aceleración residual**. Por ejemplo, en reposo tras una carga del brazo, la fricción puede contribuir durante el movimiento y $z_3$ puede seguir cambiando aunque el par externo permanezca fijo.

La ley general del banco en estas coordenadas es $b_0a=k_pR-D_yY-K_z\mathbf Z-k_h H$. Con $k_p=\omega_c^2$ y $k_d=2\omega_c$ salvo en el cubo, las señales que realimentan cada mecanismo son las siguientes.

| Planta | $D_y$ | $K_z$ aplicado a $[Z_1,Z_2,Z_3]^\mathsf{T}$ | Entrada $a$ al ESO |
| --- | --- | --- | --- |
| Brazo | $0$ | $[k_p,k_d,1]$ | Par respecto al equilibrio |
| Bola | $k_p+k_ds$ | $[0,0,1]$ | Inclinación relativa reconstruida del servo |
| Péndulo | $k_p$ | $[0,k_d,1]$ | Par respecto al equilibrio |
| Cubo | $0$ | $[k_p,k_d,1]$ | Par motor y $b_0$ negativo |

Para las primeras tres plantas $k_h=0$. En el cubo se conserva el momento medido con las velocidades auxiliares. Sin limitación, la orden exterior coincide con la entrada efectiva. Agrupa los términos que contienen $a$ y sustituye estas tres funciones en el cierre de la planta correspondiente.

$$
Q_o=b_0(E+K_z B_a),\qquad
C_y=\frac{D_yE+K_z A_y}{Q_o},\qquad
C_r=\frac{k_pE}{Q_o},\qquad
C_H=\frac{k_hE}{Q_o}.
$$

**Ejemplo desarrollado en el brazo.** Con $\omega_o=24$, $E=(s+24)^3$, $K_z=[36,12,1]$ y $Q_o=b_0s(s^2+84s+2628)$. Si $D_b=0.01375s^2+0.64s-0.3310875$ y $X=K_zA_y$, el cierre exacto del modelo lineal continuo es

$$
L=\frac{X}{D_b Q_o},\qquad
T_r=\frac{36 E}{D_b Q_o+X},\qquad
T_d=\frac{Q_o}{D_b Q_o+X}.
$$

El cero de $Q_o$ en el origen permite rechazar una carga constante en este modelo si el lazo es estable y existe margen de par. A una frecuencia concreta el módulo de $T_d$ puede ser mayor con ADRC. Conviene distinguir el rechazo de una carga mantenida de la respuesta a una excitación alterna.

## Cómo comprobar los resultados

### Funciones continuas y muestreadas

Ejecuta `python -m lab_adrc.lazos`. Para un mecanismo y una frecuencia concretos usa `python -m lab_adrc.lazos --planta pendulo --omega 6`. Se imprimen los coeficientes de $P$ en potencias descendentes y los valores complejos de las funciones. La tabla redondea sus módulos en las unidades SI de cada fila. Los valores corresponden a $\omega=\omega_c$ y son independientes de la amplitud elegida para el escalón de la gráfica.

| Planta | rad/s | Módulo de $P$ | $L$ clásico | $L$ ADRC | $T_r$ clásico | $T_r$ ADRC | $T_d$ clásico | $T_d$ ADRC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Brazo | 6 | 0,25459 | 0,28180 | 0,35479 | 0,10224 | 0,10861 | 0,20655 | 0,22961 |
| Bola | 4,5 | 0,18794 | 4,90282 | 5,38337 | 0,49106 | 0,54785 | 0,03889 | 0,04104 |
| Péndulo | 6 | 0,07674 | 0,67233 | 0,72849 | 0,12867 | 0,11557 | 0,04670 | 0,04468 |
| Cubo | 9 | 2,24016 | 1,62908 | 4,68700 | 0,81897 | 1,03643 | 2,29148 | 1,62005 |

Evaluar $P(j\omega)$ es una operación algebraica. El brazo, el péndulo y el cubo libres presentan un polo real positivo en aproximadamente 0,512, 3,319 y 9,212 s⁻¹, respectivamente. Una excitación sinusoidal en esas plantas abiertas puede acompañarse de movimiento creciente. El módulo por sí solo tampoco demuestra la estabilidad de un lazo cerrado.

```python
from lab_adrc.lazos import evaluar, funciones, respuesta_discreta

f = funciones("pendulo")
n, d = f["P"]
print(n.descendente(), d.descendente())
for modo in ("clasico", "adrc"):
    for nombre, fraccion in f[modo].items():
        print(modo, nombre, evaluar(fraccion, 6j))
continuo = evaluar(f["adrc"]["Td"], 6j)
muestreado = respuesta_discreta("pendulo", "adrc", 6)
assert abs(continuo - (0.04137667 - 0.01685750j)) < 1e-7
assert abs(muestreado - (0.04135155 - 0.01697663j)) < 1e-7
```

Para el cálculo muestreado, [`matrices_paso`](../lab_adrc/lazos.py) aproxima el jacobiano de la dinámica por diferencias centradas alrededor de la pose nominal. Propaga una base del estado linealizado con el mando constante durante cada milisegundo. Usa las leyes del banco, el ESO por Euler y la mecánica por RK4 con los subpasos que corresponden. Se obtiene el mapa

$$
\xi_{k+1}=A_h\xi_k+B_h d_k,\quad y_k=C\xi_k,\quad
T_{d,h}(\zeta)=C(\zeta I-A_h)^{-1}B_h,\quad
\zeta=\exp(j\omega h).
$$

El estado $\xi$ contiene los incrementos físicos seguidos de los tres del ESO en lazo cerrado. $C$ selecciona la primera posición. En `libre` se conserva solo la planta. El observador muestreado actualiza su estado para el intervalo siguiente. La gráfica temporal usa este mapa, mientras que la tabla interactiva de frecuencia evalúa los cocientes continuos.

### De vuelta al banco no lineal

El siguiente ejercicio aplica una perturbación pequeña al brazo y contrasta ambas trayectorias con los resultados de la simulación completa. El banco parte de 30° y el error registrado ya descuenta ese ángulo. La curva libre se genera en la guía. En `/banco` tanto la serie principal como su comparador tienen el lazo cerrado.

```python
from lab_adrc.banco import simular_banco
from lab_adrc.lazos import ejemplos

guia = ejemplos()["brazo"]
prueba = simular_banco({
    "planta": "brazo", "escenario": "normal",
    "parametros": {"instante": 0, "duracion": 1.2,
                   "perturbacion": guia["amplitud"] / 100},
})
for serie, columna in [("base", 2), ("ADRC", 3)]:
    datos = prueba[serie]
    i = datos["columnas"].index("error_deg")
    real = datos["muestras"][-1][i]
    lineal = guia["tiempo"][-1][columna] / 100
    print(serie, real, lineal)
    assert abs(real - lineal) < 2e-9
```

Repite la prueba aumentando el par en ambos cálculos y revisa cuándo se separan. Para escalar la curva lineal multiplica su salida por el mismo factor que la carga. En el ensayo completo la fricción cambia de pendiente y el actuador puede saturarse. Para estudiar un relevo con ganancias diferentes, analiza cada intervalo con su propio modelo y conserva el estado en la transición. Una sola función de transferencia invariante en el tiempo deja fuera ese cambio de perfil.

Las [pruebas numéricas](../tests/test_banco_lazos.py) contrastan los cuatro modelos con el motor del banco. Para continuar con ruido, ajuste de observadores y transporte de autoridad, consulta [control y estimación](control-observadores.md), [taller del ESO](implementacion-eso.md) y [relevo por ROS 2](banco-ros2.md).
