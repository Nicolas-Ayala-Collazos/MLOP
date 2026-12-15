# Plantas flexibles del banco dinámico

Para pasar de las ecuaciones mecánicas a las funciones de transferencia, consulta la [cascada de la bola](lazos-control.md#bola-sobre-viga) y el [modelo matricial del péndulo](lazos-control.md#péndulo-doble). El [taller del ESO](implementacion-eso.md#entrada-efectiva-y-sensores-por-planta) explica por qué la entrada del observador cambia de una planta a otra.

La bola sobre viga y el péndulo doble utilizan las vigas de Euler–Bernoulli de los [ensayos FEM](plantas-fem.md). El FEM ensambla masa y rigidez con elementos de Hermite de dos nodos y conserva el primer modo por pieza. El modo de la viga de la bola vale uno en el centro y el de cada eslabón del péndulo vale uno en su punta. La forma modal $\phi(s)$ y su pendiente $\phi'(s)$ se evalúan dentro del elemento que contiene $s$. Variar `EI`, `EI2`, las masas lineales o la malla vuelve a calcular el modo y sus matrices. Las frecuencias exportadas corresponden a cada pieza aislada.

El objetivo se introduce en milímetros respecto al centro de la viga o en grados respecto a la vertical invertida de la base. El estado se inicializa en la pose estática de ese objetivo, con velocidades cero. El torque estático de equilibrio $\tau_0$ se da a los dos controladores. En cada comparación se aplican el mismo escalón, el mismo límite de torque y la misma geometría. El ajuste `perturbacion` suma un torque externo $d$ al eje actuado y `fuerza` aplica una fuerza $F$ desde el mismo instante. Cada entrada conserva su unidad y su dirección.

## Bola sobre viga

La posición sobre el riel es $s\in(0,L)$ con $L=0{,}40$ m. La inclinación $\alpha$ tiene signo positivo cuando favorece el movimiento hacia $s=L$. La flecha central $\eta$ tiene signo positivo en el sentido del peso. La bola de masa $m_b$ rueda sin deslizar y su masa tangencial equivalente es $m_r=7m_b/5$. La inercia de giro aproximada de la viga es $J=\rho L^3/12$, con $\rho$ en kg/m. Para la viga, $m_\eta$, $k_\eta$ y $c_\eta=2\zeta\sqrt{m_\eta k_\eta}$ son la masa, rigidez y amortiguamiento modales. El peso propio proyectado es $W_\eta=\int_0^L g\rho\phi(s)\,ds$.

$$
\begin{aligned}
m_r\ddot s &= m_b g(\alpha+\eta\phi'(s)) + F - R_s(\dot s),\\
J\ddot\alpha &= u+d+m_b g(s-L/2)-k_\alpha\alpha-R_\alpha(\dot\alpha),\\
m_\eta\ddot\eta &= W_\eta + m_b g\phi(s)-k_\eta\eta-c_\eta\dot\eta.
\end{aligned}
$$

El torque $u$ actúa sobre $\alpha$ y la fuerza $F$ sobre la bola en la dirección positiva de $s$. El error de posición usa $s-r$ con $r=L/2+\text{objetivo}/1000$. El comparador es una cascada PD. El lazo exterior usa posición y velocidad para pedir una inclinación virtual relativa al equilibrio. El lazo interior usa inclinación y velocidad angular medidas, con ganancias $J\omega_i^2$ y $2J\omega_i$ y $\omega_i=32$ rad/s. La inclinación virtual relativa se acota a ±0,20 rad.

Para ADRC, la salida del observador es $s$ y la entrada que se le entrega es la inclinación virtual deducida del torque **aplicado**. Si $k_i,c_i$ son las ganancias del lazo interno, la entrada es $\alpha-\alpha_0+(u-\tau_0+c_i\dot\alpha)/k_i$. Así, la saturación de torque se refleja también en el observador. La aceleración nominal por unidad de inclinación es $b_0=9{,}81/(7/5)$. La gravedad de la planta se ajusta independientemente, incluso a cero. Con $g=0$ el torque de inclinación pierde autoridad sobre el desplazamiento de la bola.

El ensayo termina si la bola llega a un extremo, si $|\alpha|$ alcanza 0,30 rad o si $|\eta|$ alcanza $L/15$. Se aproxima el contacto con rodadura y pendientes pequeñas. El modelo termina al llegar al borde del riel y carece de una fase de impacto o rebote.

## Péndulo doble invertido

Los eslabones de 0,34 y 0,27 m están unidos por una bisagra pasiva. El vector $q=(\theta_1,\theta_2,\eta_1,\eta_2)^T$ contiene ángulos absolutos respecto a la vertical y flechas de punta. La masa $M$ incluye la traslación de la segunda viga que causa el movimiento de su unión con la primera. La rigidez $K_e$ suma flexión y resortes torsionales, $K_g$ representa la rigidez gravitatoria desestabilizadora y $D$ incluye viscosidad y amortiguamiento modal. El movimiento relativo de la bisagra se proyecta con $h=(-1,1,-\phi_1'(L_1),0)^T$, que incorpora la pendiente elástica del primer eslabón.

$$
M\ddot q+D\dot q+(K_e+K_g)q
=e_1\left[u+d-\tau_{c1}\tanh(\dot\theta_1/\epsilon)\right]
-h\,\tau_{c2}\tanh(h^T\dot q/\epsilon)+b_F F.
$$

Aquí $e_1=(1,0,0,0)^T$ y $b_F=(L_1,L_2,1,1)^T$. La fuerza transversal $F$ actúa en la punta libre, cuyo desplazamiento lateral linealizado es $b_F^T q$. El torque de control actúa en la base. La pose de equilibrio se calcula fijando $\theta_1=r$ e imponiendo equilibrio estático en las otras tres coordenadas. Al quedar libre la bisagra con gravedad nula se inicializa una pose recta. Para una pose estática por unidad de ángulo de base $a$, la ganancia nominal se aproxima como $b_0=1/(a^TMa)$. El observador mide $\theta_1$ y recibe $u-\tau_0$. El término derivativo de ambos controladores usa la velocidad de base estimada por el observador para limitar la acción rápida sobre los modos flexibles.

El ensayo se detiene si cualquier ángulo alcanza 0,23 rad o alguna flecha alcanza 0,015 m en magnitud. Es un modelo linealizado para estabilización alrededor de la vertical invertida. Su dominio físico cubre balance de ángulo pequeño y perturbaciones moderadas.

## Fricción, observación y balance de energía

La fricción viscosa es proporcional a la velocidad. La fricción seca se regulariza como $F_c\tanh(v/\epsilon)$ o $\tau_c\tanh(\dot\theta/\epsilon)$ y se opone al movimiento. Los umbrales son 0,01 m/s para la rodadura, 0,02 rad/s para el eje de la viga y 0,08 rad/s para el eje y la bisagra del péndulo. Esta aproximación suave describe disipación alrededor de velocidad cero y permite integrar el sistema mediante RK4. En la bola, $R_s$ y $R_\alpha$ suman los términos secos y viscosos. En el péndulo, la disipación de la bisagra depende de $h^T\dot q$.

El observador de estado extendido (ESO) estima posición o ángulo, velocidad y perturbación total. Con `escala_b0` se multiplica la ganancia nominal que usa el control. El lazo PD pide una aceleración $\omega_c^2(r-y)-2\omega_c v$ y ADRC resta la perturbación estimada $z_3$. En ambos se divide la aceleración pedida por la ganancia nominal ajustada. El ancho `wo` sitúa los tres polos continuos del ESO en $-\omega_o$. En la bola la división produce la inclinación virtual y en el péndulo produce el incremento de torque sobre el sesgo. Los términos $z_3$ reúnen los efectos de la carga, la dinámica interna y las diferencias del modelo nominal.

En ambos casos se exportan energía $E$, trabajo acumulado $W$ y energía disipada $Q$, con residuo $E-E(0)-W+Q$. Se incluye la potencia de cada entrada y la disipación por fricción seca, viscosa y modal. En el péndulo, fricción y flexión pueden exigir subpasos RK4 para integrar la dinámica con el mismo torque entre actualizaciones del control de 0,5 o 1 ms. El banco solicita ajustar el paso o la fricción cuando la cota numérica exige más de ocho subpasos.

## Ensayos reproducibles

Con los ajustes por defecto, el error RMS posterior al escalón es aproximadamente 2,83 mm con la cascada PD y 0,56 mm con ADRC en la bola. Para el péndulo es 1,09° con PD y 0,35° con ADRC. Para observar recuperación con saturación, usa `limite=0.055` y `wo=20` en la bola, o `limite=0.13` en el péndulo. Con estas configuraciones ADRC completa ambos ensayos. El caso de bola satura aproximadamente el 7,4 % del tramo posterior al escalón y vuelve a estar a menos de 1 mm del objetivo en 0,56 s. El caso de péndulo satura el 6,2 % y conserva el error de base por debajo de 1°.

```sh
python -m unittest discover -s tests -p 'test_banco_flexibles.py'
```
