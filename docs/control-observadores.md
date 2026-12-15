# Controladores y observadores del banco 3D

[Lazo abierto y lazo cerrado por planta](lazos-control.md) · [Implementación del ESO](implementacion-eso.md) · [Funciones nominales](#funciones-nominales-de-control) · [Ensayos por planta](#cuatro-ensayos-con-observadores-distintos)

El banco permite comparar **cómo responde una planta** y **con qué precisión se puede estimar su estado**. Son dos preguntas distintas. Un filtro puede reducir el ruido de posición y, al mismo tiempo, introducir retardo o elevar el esfuerzo del actuador. La referencia para calcular los errores es la trayectoria física simulada.

## Tres ensayos para empezar

Para cambiar la consigna durante el ensayo, consulta [seguimiento de trayectorias con ROS 2 y agentes](trayectorias-ros2.md). El banco usa la misma secuencia temporal en los dos controladores. La posición real, la señal del sensor y la consigna son tres series distintas.

Ejecuta `python -m lab_adrc.servidor` desde la raíz de MLOP o usa el [arranque con Docker](banco-dinamica.md#arranque). Los enlaces siguientes abren el servidor local en el puerto 8081. Para usar agentes ROS 2, cambia ese puerto por 8082 con el [servicio Jazzy](banco-ros2.md) activo.

1. [Brazo con ADRC y ruido de 0,02°](http://127.0.0.1:8081/banco?planta=brazo&observador=Kalman&referencia=ADRC/ESO&ruido=0.02&senal=residuos). Compara Kalman y ESO. Pulsa **Agente B** y alterna las series sobre la escena. La curva superior muestra el error del sensor y el de la estimación respecto al ángulo real. En **Precisión del observador** se calculan los errores desde la carga.
2. [Péndulo con GPI y uno o dos sensores](http://127.0.0.1:8081/banco?planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=GPI/Kalman%20FEM&ruido=0.02&fuerza=0.02&senal=flexion1). Compara **Kalman FEM 2** con **Kalman FEM**. El controlador GPI recibe la misma medición del ángulo de base y conserva el mismo movimiento. Cambia de serie para observar la diferencia en la primera flexión. Explora el segundo ángulo, el par de carga y la fuerza en punta.
3. [Cubo con PID frente a ADRC](http://127.0.0.1:8081/banco?planta=cubo&controlador=PID&observador=Kalman&referencia=ADRC/Kalman&ruido=0.02). Ambos usan Kalman. Consulta el par RMS, el porcentaje de limitación y la velocidad de la rueda. Pulsa **Fijar ensayo**, cambia el factor integral de PID y vuelve a simular.

![Péndulo con control GPI y estimación de la primera flexión a partir de dos ángulos en el relevo a B](assets/banco-observadores.png)

Con **Señal** se elige la magnitud del gráfico superior. Las opciones que superponen valores reales, medidos y estimados corresponden a la serie activa en la escena. Las señales individuales y el gráfico inferior comparan las dos trayectorias. **Ver modelo del observador** muestra los estados del instante seleccionado y las matrices del último paso calculado. El JSON conserva las cifras sin redondear. Un guion, una celda vacía en CSV o `null` en JSON indican que la señal o el indicador no están disponibles.

## Qué se compara

| Ley | Observadores compatibles en las cuatro plantas | Entrada del lazo exterior |
| --- | --- | --- |
| ADRC | ESO, Kalman | Realimentación y compensación de la perturbación total estimada. |
| GPI | ESO, Luenberger, Kalman | Error medido y reconstrucción integral. El observador evalúa la trayectoria en paralelo. |
| PID | Luenberger, Kalman, ESO | Posición, velocidad e integral con inhibición ante saturación. |
| Estados | Luenberger, Kalman, ESO | Posición y velocidad, con compensación nominal. En el cubo se añade la descarga de momento. |
| Clásico de la planta | ESO en paralelo o para estimar la velocidad del péndulo | PD, cascada PD o control de estados original. Solo está en **Comparar con**. |

El péndulo admite además **Kalman FEM** y **Kalman FEM 2** con las cuatro leyes. El primer observador de cada fila es el predeterminado de la API. Al cambiar la ley en la interfaz, se mantiene el observador elegido si sigue siendo compatible. El observador de Luenberger de dos estados carece del tercer estado que el ADRC de este banco necesita para compensar perturbaciones.

Los experimentos arrancan con igual configuración, reloj, carga y semilla, cada uno con su propia misión y su propia memoria. **Fijar ensayo** permite comparar dos sintonías diferentes. Cambiar la física, la semilla o el ruido del sensor invalida esa referencia al ejecutar de nuevo.

## Relevo sin reinicio

1. [`_ensayo`](../lab_adrc/banco.py) crea una instancia de planta, controlador, estimador, generador de ruido y protocolo por trayectoria. El reloj avanza con un paso fijo de 0,5 o 1 ms. La planta usa RK4 y, si la rigidez lo exige, subpasos físicos.
2. Al inicio A solicita autoridad. En el fallo [`Relevo.autorizar`](../lab_adrc/relevo_banco.py) revoca A con grado 270, ofrece el estado vigente a B con grado 0 y valida la orden de grado 90 para la misión, revisión, agente, planta y objetivo actuales. El banco confirma con grado 0. El [transporte DDS](../lab_adrc/ros_banco.py) mantiene detenido el reloj simulado mientras llega la respuesta.
3. Tras la confirmación, [`ControlBanco.ajustar`](../lab_adrc/control_banco.py) cambia las ganancias que corresponden a B. El estado mecánico, las estimaciones, la covarianza de Kalman, la integral, la memoria GPI, el filtro de velocidad y los generadores de ruido se conservan. El controlador permanece en el banco. El agente autoriza el tramo.
4. Con el mismo perfil, la trayectoria coincide muestra a muestra con la que mantendría A. Si B cambia ganancias, puede cambiar el par solicitado en el mismo instante del relevo. En aislamiento o sin orden válida se registra el motivo, el mando final queda en cero y se detiene la integración. La recuperación de una trayectoria interrumpida queda sin valor.

El [registro de la misión](banco-ros2.md#mensajes-y-validación) permite auditar cada decisión. El relevo cambia el perfil de ganancias de una ley. Para contrastar leyes diferentes se ejecutan dos trayectorias independientes.

## Leyes de control

Las variables internas están en SI. Para una consigna constante `r`, el error de diseño es `e = y − r`. El mando virtual de aceleración se transforma con la ganancia nominal `b₀` y el sesgo de equilibrio. El término `a₀` representa la mecánica conocida. El brazo compensa gravedad y resorte, la bola tiene un servomecanismo interior de inclinación, el péndulo usa la rigidez equivalente vista desde la base y el cubo añade realimentación del momento de la rueda. El [código de las leyes](../lab_adrc/control_banco.py) especifica los signos y límites de cada caso.

- **ADRC** resta la perturbación estimada al mando proporcional y derivativo. El ESO clásico conserva la discretización del [banco original](banco-dinamica.md#física-y-control). Con Kalman se usa la corrección del paso actual. En el brazo, el error de control se forma a partir de la posición estimada. El ADRC original de la bola conserva la velocidad auxiliar medida. El del cubo conserva el canal auxiliar de momento.
- **Estados** usa `a = −kp e − kd v − a₀`. En el modelo nominal de doble integrador, `kp = ωc²` y `kd = 2ωc`. La ley del cubo incluye una ganancia adicional dependiente de la gravedad para la rueda.
- **PID** agrega `−ki I`, con `I = ∫e dt`. Para el doble integrador, los coeficientes corresponden a `(s + ωc)²(s + ωi)`, con `ωi = factor_i · ωc`. Si el error haría crecer el recorte de mando, se congela la integral durante ese intervalo.
- **GPI** designa aquí el control proporcional integral generalizado por reconstrucción integral. Se usa una realización para una salida de segundo orden con referencia constante. El desarrollo teórico puede consultarse en [Barbabosa Mongiotti, sección 4.3](https://www.unpa.edu.mx/bibliotecas/images/Tesis/Tesis%20Loma/Mecatronica/X6-2021-01%20ERWIN%20DE%20JES%C3%9AS%20BARBABOSA%20MONGIOTTI.pdf#page=117) y [Fliess y Sira-Ramírez, sección 3.3.2](https://www.numdam.org/item/10.1051/cocv%3A2003008.pdf#page=13).

Para GPI, sean `w = ωc` y `b = factor_gpi · w`. El diseño nominal es

```text
(s+w)²(s+b)² = s⁴ + k₃ s³ + k₂ s² + k₁ s + k₀
a = −k₂ e − k₁ I − m − a₀
m = k₃ v_rec + k₀ ∫I dt
v_rec = ∫(b₀ u_efectiva + a₀) dt
```

La última identidad para la memoria corresponde a ganancias constantes y mando realizable. Se integra la entrada realmente aplicada. Con recorte se inhibe la acumulación desfavorable y se añade a la derivada de la memoria un término de seguimiento `0,5 k₃ (a_pedida − a_realizada)`. El cubo incorpora además el canal de rueda. Se evita diferenciar numéricamente la posición medida. Los polinomios describen el diseño nominal del canal, sin garantizar los mismos polos para la mecánica flexible, los retardos, la fricción ni la saturación.

## Funciones nominales de control

La [guía de lazos](lazos-control.md) conserva la mecánica de cada planta y cierra sus sensores reales de simulación. Aquí aislamos el **diseño nominal** para entender cómo elegir los coeficientes. Escribe $\ddot y=v+f$, con $v=b_0a+a_0$ la aceleración conocida tras compensar la mecánica nominal, $a$ la entrada efectiva y $f$ la aceleración que queda por explicar. La planta del diseño es $P_n=1/s^2$. Supón estado incremental inicial nulo, ganancias fijas, mando realizable y ausencia de rueda o servo adicional. El error usado por el código es $e=y-r$.

### Estados y PID

Con posición y velocidad exactas, la realimentación de estados pide $v=k_p(r-y)-k_d\dot y$. El PID añade $-k_i\int e\,dt$. Como la derivada se toma de la posición, la referencia y la salida siguen caminos distintos. Sean $L$ el retorno, $T_r=Y/R$ el seguimiento y $T_f=Y/F$ la respuesta a una aceleración residual. $T_f$ y el canal de par $T_d$ del banco tienen unidades distintas.

$$
\begin{aligned}
L_{\mathrm{est}} &= \frac{k_ds+k_p}{s^2}, &
T_{r,\mathrm{est}} &= \frac{k_p}{s^2+k_ds+k_p}, &
T_{f,\mathrm{est}} &= \frac{1}{s^2+k_ds+k_p},\\
L_{\mathrm{PID}} &= \frac{k_ds^2+k_ps+k_i}{s^3}, &
T_{r,\mathrm{PID}} &= \frac{k_ps+k_i}{D_i}, &
T_{f,\mathrm{PID}} &= \frac{s}{D_i},\\
D_i &= s^3+k_ds^2+k_ps+k_i.
\end{aligned}
$$

El banco usa $w=\omega_c$ y $\omega_i=w\,\text{factor\_i}$. Al expandir $(s+w)^2(s+\omega_i)$ se obtiene $k_p=w^2+2w\omega_i$, $k_d=2w+\omega_i$ y $k_i=w^2\omega_i$. En estados se toma $k_p=w^2$ y $k_d=2w$. En el cubo se parte de las [ganancias de la rueda](banco-rotor.md#referencia-por-estados-y-adrc) y el PID incrementa las componentes de posición y velocidad. Con observadores, las estimaciones y su retardo participan en el cierre.

### GPI por reconstrucción integral

En el modelo nominal sin recorte, la memoria cumple $\dot m=k_3v+k_0 I$ con $\dot I=e$. Al sustituir $v=-k_2e-k_1 I-m$ y eliminar $I$ y $m$, el controlador desde $R-Y$ hasta $V$ es $C_{\mathrm{GPI}}=(k_2s^2+k_1s+k_0)/(s^2+k_3s)$. Por tanto,

$$
\begin{aligned}
N_g &= k_2s^2+k_1s+k_0,\qquad
D_g=s^4+k_3s^3+N_g=(s+w)^2(s+b)^2,\\
L_{\mathrm{GPI}}&=\frac{N_g}{s^2(s^2+k_3s)},\qquad
T_{r,\mathrm{GPI}}=\frac{N_g}{D_g},\qquad
T_{f,\mathrm{GPI}}=\frac{s^2+k_3s}{D_g}.
\end{aligned}
$$

La implementación actualiza la memoria cada paso con el mando aplicado, el modelo nominal y la integral. Cuando una limitación impide realizar la petición, cambian las ecuaciones de esa actualización. El observador seleccionado trabaja en paralelo. Por eso, al comparar dos observadores con GPI se puede mantener el mismo movimiento y medir qué estimación es mejor.

### ADRC con ESO

Para el canal que realimenta $z_1,z_2,z_3$, la ley es $b_0a=k_p(r-z_1)-k_d z_2-z_3$. Aquí la aceleración residual que ve el ESO es $\ddot y-b_0a$, que incluye $a_0$. En el ejemplo ideal $a_0=0$ y con estimación exacta se obtiene

$$
\ddot y+2w\dot y+w^2y=w^2r,\qquad
T_{r,\mathrm{ideal}}=\frac{w^2}{(s+w)^2}.
$$

El ESO de ancho finito introduce su propia dinámica. Si $E=(s+\omega_o)^3$ y $F$ es la transformada de la aceleración residual, en el canal nominal se cumple $Z_3/F=\omega_o^3/E$. Una carga nueva tarda en aparecer en la estimación. La [derivación del cierre con ESO](lazos-control.md#cierre-con-eso) muestra cómo calcular el retorno y las funciones cerradas conservando los tres estados. El [taller paso a paso](implementacion-eso.md) explica la versión discreta que ejecuta el banco.

### Un ejemplo con las ganancias del brazo

Con $w=6$, `factor_i = 0.5` y `factor_gpi = 2.5`, se obtienen $\omega_i=3$ y $b=15$ rad/s. Estos son los resultados para la planta nominal de doble integrador.

| Ley | Coeficientes | Seguimiento nominal $T_r$ |
| --- | --- | --- |
| Estados o ADRC con compensación ideal | $k_p=36,\ k_d=12$ | $36/(s+6)^2$ |
| PID | $k_p=72,\ k_d=15,\ k_i=108$ | $(72s+108)/[(s+6)^2(s+3)]$ |
| GPI | $k_3=42,\ k_2=621,\ k_1=3780,\ k_0=8100$ | $(621s^2+3780s+8100)/[(s+6)^2(s+15)^2]$ |

Puedes contrastar el cálculo con las ganancias que se inicializan en [`ControlBanco.ajustar`](../lab_adrc/control_banco.py). Cambia `wc` y observa cómo crecen las potencias de $w$. Un ajuste más rápido puede aumentar el par y el tiempo en saturación.

```python
from lab_adrc.banco import crear_planta, validar
from lab_adrc.control_banco import ControlBanco, Perfil

tipo, _, p = validar({"planta": "brazo"})
planta = crear_planta(tipo, p)
pid = ControlBanco(Perfil("PID", "Kalman"), tipo, planta, p)
gpi = ControlBanco(Perfil("GPI", "ESO"), tipo, planta, p)
assert (pid.kp, pid.kd, pid.ki) == (72, 15, 108)
assert (gpi.k3, gpi.k2, gpi.k1, gpi.k0) == (42, 621, 3780, 8100)
```

## Observadores y sensores

El error de estimación usa el signo **estimado menos real**. La innovación es la medición menos la predicción previa a corregir. La aceleración `z3` incluye efectos de la mecánica y de la entrada nominal. Para ver el par externo en N·m usa los campos `externo_Nm` y `z_par_Nm`.

### ESO y Luenberger

El ESO lineal de tres estados avanza por Euler con el mando realizable del intervalo. La traza guarda su estimación previa a la actualización. El observador de Luenberger estima posición y velocidad con un modelo de aceleración conocida, corrige con la medida actual y después predice. Para `p = exp(−ωo h)` y un canal de doble integrador muestreado en `h`, la ganancia de corrección es `K = [1 − p², (1 − p)²/h]ᵀ`. El estimador de dos estados puede presentar sesgo ante una carga desconocida constante. Se deja vacía la columna de perturbación. [Implementación discreta](../lab_adrc/observadores.py) y [referencia sobre observadores de estado](https://introcontrol.mit.edu/_static/fall25/lectures/CT_Observers.pdf#page=6).

### Kalman de tres estados

El estado es `[posición, velocidad, aceleración residual]`. La entrada conocida es la aceleración nominal aportada por el mando efectivo. La corrección usa la covarianza de innovación `S` y la actualización de Joseph para la covarianza posterior `P`. Las ecuaciones de predicción y corrección se pueden contrastar con las [notas sobre Kalman discreto del IIT Kharagpur](https://facweb.iitkgp.ac.in/~ahota/prob/Kalman.pdf#page=1).

```text
F = [1  h  h²/2]      B = [h²/2]       H = [1 0 0]
    [0  1  h   ]          [h   ]
    [0  0  1   ]          [0   ]

Q = q [h⁵/20  h⁴/8  h³/6]
      [h⁴/8   h³/3  h²/2]
      [h³/6   h²/2  h   ]

ν = medida − H x⁻                     S = H P⁻ Hᵀ + R
K = P⁻ Hᵀ S⁻¹                         x⁺ = x⁻ + K ν
P⁺ = (I − KH) P⁻ (I − KH)ᵀ + K R Kᵀ
x⁻ siguiente = F x⁺ + B a            P⁻ siguiente = F P⁺ Fᵀ + Q
```

`q_kalman` es la densidad del ruido blanco que impulsa la derivada de la aceleración residual. `R` es el cuadrado de **σ asumida** tras convertirla a radianes o metros. `P₀ = diag(R, R/T², R/T⁴ + qT)` con `T = 0,1 s`. El banco inicializa la posición según la condición nominal y las otras dos componentes en cero.

| Planta | σ asumida | Densidad q inicial | Unidad de q |
| --- | ---: | ---: | --- |
| Brazo | 0,02° | 16 | rad²/s⁵ |
| Bola | 0,05 mm | 0,0005 | m²/s⁵ |
| Péndulo | 0,02° | 0,0004 | rad²/s⁵ |
| Cubo | 0,02° | 400 | rad²/s⁵ |

**Ruido real** modifica la medición y comienza en cero. **σ asumida** modifica la confianza del filtro en el sensor. Son ajustes independientes. La semilla inicial es 42. El generador del segundo sensor usa `semilla + 2³¹`, con el mismo nivel de ruido y una secuencia independiente. El simulador conserva las medidas auxiliares del servo de la viga y de la rueda. El ruido gaussiano de los sensores es distinto de las cargas mecánicas.

### Primer paso de Luenberger y Kalman

Parte de una posición estimada nula y mide 0,001 rad. Para $h=0{,}001$ s y $\omega_o=24$ rad/s la primera corrección de Luenberger usa $K=[0.0468662,\ 0.562368]^\mathsf{T}$. En el filtro de Kalman del brazo el primer estado tiene varianza inicial $R$ y las covarianzas cruzadas son cero. Por ello su primera ganancia vale $[0.5,\ 0,\ 0]^\mathsf{T}$. Después de la primera predicción las covarianzas cruzadas pueden cambiar esa ganancia.

```python
from math import isclose, radians
from lab_adrc.observadores import Kalman, Luenberger

luen = Luenberger(0.001, 0.0)
kal = Kalman(0.001, 0.0, 16, radians(0.02)**2)
for obs in (luen, kal):
    posterior = obs.corregir(0.001, 24)
    print(obs.ganancia, posterior)
    obs.predecir(1.0)  # Aceleración conocida en rad/s²
    print(obs.z)
assert isclose(luen.z[0], 0.00004792858, abs_tol=1e-10)
assert isclose(kal.z[0], 0.0005005, abs_tol=1e-12)
```

La interfaz común recibe `wo` como segundo argumento de `corregir`. Luenberger lo utiliza para colocar los polos. En Kalman la relación entre covarianzas fija la ganancia. El cero que devuelve Luenberger en la tercera posición adapta el formato interno a la llamada de control. En la traza, el canal de aceleración residual se marca como ausente.

### Kalman FEM del péndulo

El [observador modal](../lab_adrc/kalman_modal.py) parte de la pose de equilibrio nominal. Usa los bloques de masa, amortiguamiento y rigidez del [modelo flexible](banco-flexibles.md), con un modo por eslabón. Su entrada es el par realmente aplicado. Las perturbaciones configuradas solo entran en la planta y en el cálculo posterior de errores.

- **Kalman FEM** mide el ángulo absoluto de la base. Estima los dos ángulos, las dos flexiones, sus cuatro velocidades y un par efectivo. Si hay una fuerza en la punta, ese par puede absorber una parte de su efecto.
- **Kalman FEM 2** mide también el ángulo absoluto del segundo eslabón. Agrega la fuerza transversal como décimo estado. Corrige las dos mediciones de forma secuencial con ruidos independientes. La matriz de ganancia y el NIS exportados corresponden a la actualización conjunta.
- `q_modal` y `q_fuerza` tienen valores iniciales de 0,001 (N·m)²/s y 0,001 N²/s. Los estados de carga siguen caminatas aleatorias. La covarianza de proceso se integra por cuadratura de Gauss. La transición usa la discretización RK4 de la dinámica linealizada. La media incluye la corrección de fricción seca y la covarianza conserva la pendiente de fricción en reposo.

El péndulo mantiene la posición medida en el término proporcional para reducir el retardo de los modos flexibles. Cuando la ley usa la velocidad de Kalman FEM, proyecta las velocidades estimadas en la dirección de equilibrio `v = (aᵀ M dq)/(aᵀ M a)`, donde `a` es la variación de la pose por unidad de ángulo de base. Se aplica un filtro de primer orden con constante de 30 ms. El gráfico distingue la velocidad estimada de la articulación y la velocidad proyectada. En ADRC, el par y, en modo dual, la fuerza estimada se convierten en aceleración equivalente del canal. GPI conserva su propia reconstrucción integral.

### Cómo ajustar un filtro

1. Fija la planta, el paso, las cargas y la semilla. Introduce un ruido conocido y comienza con **σ asumida** del mismo valor. Usa GPI para mantener la trayectoria cuando solo interese comparar observadores.
2. Consulta el RMSE de posición y velocidad, el par RMS y la limitación. Aumentar `q` permite seguir cambios de carga más rápidos, pero también puede aumentar la fluctuación del mando. Para diferenciar dos sintonías, fija una, cambia una sola variable y repite.
3. Examina la **banda ±2σ** y su cobertura. La banda es la incertidumbre de posición que predice el filtro bajo su modelo. La cobertura es la fracción de instantes en que la posición real cae dentro de la banda. El gráfico de errores resta la posición real y conserva la amplitud de la banda.
4. El **NIS** es `νᵀ S⁻¹ ν`. Con hipótesis estadísticas adecuadas, su media esperada coincide con el número de canales observados. En este banco es 1 o 2. Un valor muy alto puede señalar una carga imprevista, ruido subestimado o dinámica ausente. Un valor cercano al esperado tampoco certifica la precisión de los estados ocultos. [Piché, pruebas de consistencia de filtros de Kalman](https://onlinelibrary.wiley.com/doi/full/10.1002/acs.2571).
5. Repite con otra semilla, un paso menor y una carga diferente. Si una trayectoria termina en un límite del modelo, revisa el registro y compara intervalos comunes. El banco calcula los indicadores con todos los pasos válidos desde la aplicación de carga. El CSV de señales guarda una muestra cada 10 ms y los hitos, por lo que calcular el RMS solo sobre el CSV puede dar otro valor.

## Comparación reproducible

El [barrido](../lab_adrc/comparar_banco.py) genera 224 filas con el comparador clásico y todos los pares válidos de controlador y observador. Prueba pasos de 1 y 0,5 ms, con medida ideal y con ruido igual a la σ asumida de cada planta. Usa los parámetros nominales de la versión instalada. El código de salida es distinto de cero si algún ensayo termina antes de que B complete el horizonte.

```sh
python -m lab_adrc.comparar_banco --csv comparacion-control.csv
python -m lab_adrc.comparar_banco --planta pendulo --paso-ms 1 --semilla 7 --csv pendulo-7.csv
```

En el barrido de referencia se completaron los 224 casos. La tabla resume **RMS de seguimiento** con semilla 42, ruido activo, paso de 1 ms, carga nominal en 1 s, relevo en 2 s y fin en 4 s. El cubo recibe un golpe de 100 ms. En las demás plantas se mantiene la carga. B hereda la sintonía de A.

| Planta | Clásico | ADRC + ESO | ADRC + Kalman | GPI | PID + Kalman | Estados + Kalman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Brazo (°) | 25,993 | 3,165 | 0,507 | 2,568 | 3,703 | 17,747 |
| Bola (mm) | 2,832 | 0,565 | 0,322 | 0,576 | 0,793 | 2,849 |
| Péndulo (°) | 1,089 | 0,349 | 0,209 | 0,100 | 0,183 | 0,783 |
| Cubo (°) | 0,547 | 0,430 | 0,417 | 0,395 | 0,370 | 0,556 |

La columna **Kalman** usa el modelo de tres estados. En el péndulo, ADRC con Kalman FEM obtuvo 0,065° y con Kalman FEM 2 obtuvo 0,030°. Estos resultados dependen de los sensores, las cargas y las ganancias. Por ejemplo, con una fuerza adicional de 0,05 N en punta, el error de seguimiento de ADRC cambió de 0,090° con un sensor a 0,203° con dos, aunque la estimación del par mejoró.

En el [ensayo de GPI con fuerza de 0,02 N](http://127.0.0.1:8081/banco?planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=GPI/Kalman%20FEM&ruido=0.02&fuerza=0.02&senal=flexion1) el movimiento coincide muestra a muestra. El RMS de seguimiento es 0,149° en ambos casos. La tabla presenta los **errores de estimación** medidos en esa trayectoria.

| Magnitud | Kalman FEM | Kalman FEM 2 |
| --- | ---: | ---: |
| Ángulo de base | 0,0113° | 0,0111° |
| Segundo ángulo | 1,0727° | 0,0064° |
| Primera flexión | 3,279 mm | 0,073 mm |
| Segunda flexión | 0,885 mm | 0,063 mm |
| Par de carga | 0,0266 N·m | 0,0049 N·m |
| Fuerza en punta | Sin estimación separada | 0,0036 N |

Son modelos sintéticos planos con visualización 3D. Las pruebas comprueban el comportamiento del software. La validez para una máquina física requiere identificación y validación experimental independientes.

### Cuatro ensayos con observadores distintos

Cada fila se compara con ADRC y ESO en la misma planta. Mantén las demás opciones iniciales, con semilla 42, paso de 1 ms y ruido del sensor igual a la desviación típica asumida. Se muestran el RMS del error de seguimiento, el RMSE de estimación de posición y el par RMS. Todos se calculan desde que empieza la carga.

| Planta y enlace al banco | Ley y observador | Seguimiento | Posición estimada | Par RMS |
| --- | --- | ---: | ---: | ---: |
| [Brazo](http://127.0.0.1:8081/banco?planta=brazo&observador=Kalman&referencia=ADRC/ESO&ruido=0.02) | ADRC con Kalman | 0,5069° | 0,00870° | 0,75681 N·m |
| [Bola](http://127.0.0.1:8081/banco?planta=bola&controlador=ESTADOS&observador=Luenberger&referencia=ADRC/ESO&ruido=0.05) | Estados con Luenberger | 5,5999 mm | 0,32579 mm | 0,04744 N·m |
| [Péndulo](http://127.0.0.1:8081/banco?planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=ADRC/ESO&ruido=0.02) | GPI con Kalman FEM 2 | 0,0998° | 0,01112° | 0,10185 N·m |
| [Cubo](http://127.0.0.1:8081/banco?planta=cubo&controlador=PID&observador=Kalman&referencia=ADRC/ESO&ruido=0.02) | PID con Kalman | 0,3704° | 0,00863° | 0,00620 N·m |

```python
from lab_adrc.banco import simular_banco

casos = [("brazo", "ADRC", "Kalman"), ("bola", "ESTADOS", "Luenberger"),
         ("pendulo", "GPI", "Kalman FEM 2"), ("cubo", "PID", "Kalman")]
for planta, ley, obs in casos:
    r = simular_banco({
        "planta": planta, "controlador": ley, "observador": obs,
        "referencia": {"controlador": "ADRC", "observador": "ESO"},
        "parametros": {"semilla": 42, "ruido": 0.05 if planta == "bola" else 0.02},
    })
    assert r[ley]["estado"] == r["base"]["estado"] == "completo"
    m = r[ley]["metricas"]
    print(planta, m["rms"], m["rmse_posicion"], m["esfuerzo_rms_Nm"])
```

En la bola, el error de seguimiento de Estados con Luenberger es 5,60 mm y el de ADRC con ESO es 0,565 mm. Allí cambiaron a la vez la ley y el estimador. Para aislar una causa, conserva primero la ley y cambia solo el observador. En el péndulo de esta tabla la fuerza adicional en punta vale cero. El ensayo con 0,02 N que se describe antes de esta tabla usa otra condición de carga.

## Reproducir una exportación

El siguiente bloque supone que guardaste el JSON como `ensayo.json`. Para una referencia fijada, se reproduce también el cálculo anterior con sus propias ganancias. Cada llamada asigna nuevas identidades de misión. Cuando se comparen sistemas operativos o versiones de Python diferentes, usa tolerancias numéricas para las cifras en coma flotante.

```python
import json
from pathlib import Path
from lab_adrc.banco import simular_banco

d = json.loads(Path("ensayo.json").read_text(encoding="utf-8"))
claves = ("planta", "escenario", "parametros", "trayectoria", "referencia")
claves += ("estrategia",) if "estrategia" in d else ("controlador", "observador")
r = simular_banco({k: d[k] for k in claves if k in d})
principal = r[r["principal"]]
base = r["base"]
if "parametros_base" in d:
    anterior = simular_banco(dict(planta=d["planta"], escenario=d["escenario"],
                                  parametros=d["parametros_base"], trayectoria=d.get("trayectoria"),
                                  **d["referencia"]))
    base = anterior[anterior["principal"]]
print(principal["nombre"], principal.get("seguimiento", principal["metricas"]))
print(base["nombre"], base.get("seguimiento", base["metricas"]))
```

`POST /api/banco` admite las mismas claves. La respuesta usa `r[r["principal"]]` y `r["base"]`. Omitir el perfil conserva el ensayo original `r["ADRC"]` con ESO frente al comparador clásico. `GET /api/banco/config` publica los métodos y límites de cada planta. Los identificadores de controlador son `ADRC`, `GPI`, `PID` y `ESTADOS`. Para el relevo, las claves de ajuste admiten sufijo `_b` en `wc`, `wo`, `escala_b0`, `factor_i` y `factor_gpi`.

Las pruebas de [leyes y relevo](../tests/test_banco_leyes.py), [estimadores reducidos](../tests/test_observadores.py), [Kalman modal](../tests/test_kalman_modal.py) y [agentes independientes](../tests/test_banco_dds.py) verifican la causalidad, las covarianzas, la continuidad de los estados y la equivalencia del transporte.

Con el servidor local activo y Playwright CLI disponible, la [prueba de navegador](../tests/banco_playwright.js) recorre las cuatro plantas y verifica las señales, el relevo, la referencia fijada y los anchos de pantalla.

```sh
playwright-cli open
playwright-cli run-code --filename=tests/banco_playwright.js
playwright-cli close
```
