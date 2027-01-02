# Plantas flexibles: elementos finitos en el laboratorio MLOP

Los ensayos de esta página son pasivos. Para comparar el lazo cerrado PD y ADRC
en las mismas vigas, abre el [banco de dinámica](banco-dinamica.md) y consulta
[el modelo de las plantas con control](banco-flexibles.md).

En el [laboratorio interactivo](lab-adrc.md), abre **Plantas por elementos
finitos** en `http://localhost:8081/fem`. El paquete se arranca igual:
`docker compose --profile lab up --build lab-adrc`. No requiere instalar
un solver externo, ROS 2, ni conectar hardware.

## Dos ensayos que puedes modificar

- **Bola sobre viga flexible.** Una bola rueda sin deslizar sobre una viga con
  apoyos simples. La viga puede girar sobre un apoyo central idealizado con resorte
  y amortiguador. Observa posición, inclinación y flecha central; el peso de la
  bola entra como carga que se desplaza, y la pendiente elástica afecta el avance.
  No se modela tensión axial, rebote, separación ni la inercia normal de contacto.
  Una salida del riel o una deformación demasiado grande detiene el ensayo.
- **Péndulo doble invertido flexible.** Dos eslabones con flexión conectados por
  una bisagra en base fija (sin carro). Observa ambos ángulos, la flecha de cada
  eslabón y el desplazamiento de la punta. La gravedad reduce la rigidez alrededor
  de la vertical invertida. La suspensión se representa con rigidez torsional
  en la base y en la bisagra; el resorte relativo tiene en cuenta la pendiente
  elástica del primer eslabón en su punta. Una caída sale de la zona lineal y
  detiene la simulación: no es un ensayo de balance activo, contacto ni swing-up.

Cada pantalla exporta CSV y JSON. Cambia una propiedad a la vez para identificar
su efecto. Prueba a doblar EI, luego repetir con 2, 6 y 10 elementos conservando
material, apoyos, geometría y carga. Para una sección rectangular se puede
obtener EI de E·b·h³/12. La interfaz ajusta EI directamente; no importa geometría CAD.

## De dónde salen las matrices

La viga usa elementos de Euler–Bernoulli de dos nodos, con interpolación cúbica
de Hermite. Cada nodo tiene dos grados de libertad, desplazamiento transversal
(m) y giro (rad). Las matrices globales completas **M** y **K** se ensamblan sumando
la contribución de los elementos y se exportan antes de imponer los apoyos;
la lista **gdl_libres** indica qué filas y columnas usar. La masa consistente
emplea la masa lineal kg/m de la pieza.

La ecuación generalizada **K·φ = ω²·M·φ** da el modo de flexión y su frecuencia.
El laboratorio conserva un modo por pieza obtenido por iteración inversa;
se normaliza a desplazamiento unitario en el centro de la viga de la bola,
o en la punta de cada eslabón del péndulo. Estas frecuencias son las de las
piezas aisladas sin carga externa; **no** son frecuencias propias completas
del sistema acoplado. Con 6 elementos el primer modo de la viga de la bola es
6,494 Hz; los eslabones aislados del péndulo dan 3,202 y 4,855 Hz.

El péndulo integra **M·q″ + D·q′ + (Kₑ + K𝓰)·q = B·τ**, donde
`q = [θ₁, θ₂, η₁, η₂]`, con ángulos absolutos y desplazamientos elásticos.
**D** combina viscosidad de bisagras y amortiguamiento modal; **K𝓰** tiene signo
desestabilizador en la configuración invertida. En la bola se exportan **M**, **D**
y **K pasiva**: el jacobiano total depende de posición, pero se evalúa la carga móvil
y su acoplamiento con la pendiente durante la integración. La masa de giro y la
masa modal se aproximan como diagonales. Ambos casos usan RK4 de 1 ms y guardan
muestras cada 10 ms y al detenerse. El dibujo lateral es un esquema, no un
resultado de esfuerzos 3D ni un sustituto de Adams.

### Validación y ejecución sin interfaz

Las pruebas verifican la flecha estática de un voladizo frente a PL³/(3EI),
el primer modo de una viga biapoyada frente a la solución analítica, su convergencia
con refinamiento, las restricciones de validez y la API. El laboratorio ADRC
original sigue separado: **estos dos ejemplos son plantas para futuros
controladores, no comparaciones PD/ADRC ya ajustadas ni nodos Gazebo o ROS 2.**

```sh
python -m unittest discover -s tests -p 'test_lab_*.py'
python -m lab_adrc.plantas_fem bola_viga --salida viga
python -m lab_adrc.plantas_fem pendulo_doble --salida pendulo
```

La opción `--parametros` recibe un objeto JSON como `{"gravedad":0,"EI":0.6}`.
Cada ejecución crea un CSV de señales y un JSON con metadatos, modo y matrices.

Referencias: [elemento de viga, TU Delft](https://teachbooks.tudelft.nl/computational-modelling/structural_linear/euler_bernouilli.html)
y [rodadura en ball-and-beam, Universidad de Michigan](https://ctms.engin.umich.edu/CTMS/index.php?example=BallBeam&section=SystemModeling).

## Qué conserva la simulación

![Primer modo de cada viga y trazas de energía del péndulo](assets/fem-modos-energia.svg)

Regenera esta figura con `python -m lab_adrc.grafica_fem`.

El caso de la bola usa un acoplamiento de ángulo y pendiente a primer orden,
coherente entre la fuerza tangencial, el momento de la bola y la carga modal.
Si `x` es la posición de la bola, `α` el giro de la viga y `η` la flecha,
la contribución gravitatoria en la energía potencial de la bola es
`-m·g·[(x − L/2)·α + η·φ(x)]`. Las fuerzas de acoplamiento salen como el
gradiente negativo de ese mismo potencial; no se mezcla aquí un seno no lineal
con los otros términos linealizados. Se suma también el peso propio de la viga.

Las dos plantas calculan energía mecánica **E**, trabajo del torque externo
**W** y disipación viscosa **Q**. Una integración consistente satisface
**E(t) − E(0) = W(t) − Q(t)**, con un residuo numérico pequeño. El gráfico
muestra las tres curvas; la tabla de señales permite seleccionar el residuo.
En el caso conservativo el péndulo puede alejarse de su equilibrio invertido
sin violar la conservación de energía: equilibrio inestable no es lo mismo que
error de integración. La energía potencial tiene un origen arbitrario y puede
ser negativa.

El paso por defecto es 1 ms; repite con 0,5 ms para verificar sensibilidad
numérica sin cambiar la malla. En los ensayos base, el residuo máximo a 1 ms
fue aproximadamente 7,8×10⁻¹⁴ J en bola sobre viga y 3,0×10⁻⁹ J en el doble
péndulo; al reducir el paso, ambos bajaron. Son controles sobre nuestras
ecuaciones sintéticas, no una correlación contra hardware. La gráfica del
modo conserva las posiciones de los nodos y usa amplitud normalizada, no mm
de deformación real.

## Banco de convergencia: voladizo con masa en punta

Este ensayo separado verifica **la reducción a un solo modo** que se utiliza
en la barra rotacional y compara una alternativa de dos modos. No cambia su planta ni sus parámetros. Usa una tira
rectangular sintética de 0,60 m × 25 mm × 3 mm, E = 70 GPa, densidad = 2700
kg/m³, EI = 3,9375 N·m² y masa lineal = 0,2025 kg/m. La raíz permanece
empotrada, el movimiento es transversal lineal y no se incluyen gravedad,
amortiguamiento, contacto ni inercia rotacional de la carga. No son propiedades
identificadas en una barra real.

Con una fuerza transversal estática de 0,10 N en la punta se obtiene
PL³/(3EI) = **1,82857 mm**. Para el primer modo sin carga,
f₁ = β₁² √(EI/ρₗ)/(2π L²), con β₁ ≈ 1,875104 y ρₗ la masa lineal.
La referencia analítica es 6,85435 Hz. Para una masa puntual m, el
problema continuo tiene condiciones φ(0) = φ′(0) = 0, φ″(L) = 0 y
EI·φ‴(L) + m·ω²·φ(L) = 0. Al sustituir la solución de
EI·d⁴φ/dx⁴ = ρₗ·ω²·φ y eliminar las dos constantes restantes, resulta:

```text
μ = m/(ρₗ L), β⁴ = ρₗ ω² L⁴/EI
1 + cos β cosh β + μ β (cos β sinh β − sin β cosh β) = 0
f = β² sqrt(EI/ρₗ)/(2π L²)
```

El banco calcula la primera raíz por bisección en (0, 2) para cada
masa, sin usar las matrices de elementos finitos. Para μ = 0 se
recupera la ecuación clásica del voladizo. En el FEM se suma m
a la entrada de desplazamiento de punta de M. En las coordenadas libres,
se resuelve Kφ = ω²Mφ mediante una transformación simétrica de Cholesky,
sin invertir matrices explícitamente. Se normaliza φ(L) = 1.

La reducción mantiene la forma de la pieza **sin carga**, agrega m a
su masa modal y usa fᵣ = √(kₘ/(mₘ+m))/(2π). Es una aproximación, aun si la
malla converge: el modo cargado cambia de forma. Si se conservan los dos primeros autovectores sin carga como columnas de
Φ, se proyectan las matrices mediante Rayleigh–Ritz:

```text
Kr = Φᵀ K Φ
Mr = Φᵀ (M + m e_p e_pᵀ) Φ
Kr a = ω² Mr a
```

Aquí e_p selecciona el desplazamiento de punta. Aunque Φ es ortonormal
respecto a M, la masa puntual introduce términos cruzados en Mr; no deben
descartarse. La base de dos modos reduce 32 grados de libertad libres de la
malla fina a dos (solo para este problema modal), sin resolver el FEM
durante un futuro paso de integración. El cociente de Rayleigh mínimo en
una base ampliada no crece, y no es menor que el mínimo del espacio FEM
completo, salvo redondeo numérico. La malla de 16 elementos arroja:

| Masa en punta | FEM (Hz) | Un modo (Hz) | Error | Dos modos (Hz) | Error |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 g | 6,85435 | 6,85435 | ≈ 0 % | 6,85435 | ≈ 0 % |
| 40 g | 4,48096 | 4,50314 | +0,495 % | 4,48441 | +0,077 % |
| 80 g | 3,56723 | 3,59575 | +0,799 % | 3,57165 | +0,124 % |

Los errores se miden contra la frecuencia FEM de la misma malla.
Con 40 y 80 g, el segundo modo reduce ese error aproximadamente un 84 %.
No se altera el controlador de la barra rotacional: integrar dinámicamente
dos modos, con el correspondiente acoplamiento de inercia, fuerzas y
amortiguamiento, exigiría una validación separada.

![Frecuencia fundamental y primer modo con distintas cargas en punta](assets/voladizo-carga-modal.svg)

La referencia continua permite separar el error de discretización del
error por reducir el modelo a un solo modo. Los tres casos convergen:

| Masa en punta | Solución continua (Hz) | Error FEM con 2 elementos (%) | Error FEM con 16 elementos (%) |
| --- | ---: | ---: | ---: |
| 0 g | 6,85434804 | 0,048344 | 0,0000131 |
| 40 g | 4,48096344 | 0,008662 | 0,00000237 |
| 80 g | 3,56722561 | 0,003450 | 0,000000948 |

Los errores son relativos a la frecuencia del continuo, no a la
malla de 16 elementos. La solución continua comparte los supuestos
lineales y la masa puntual sin inercia de giro del FEM; es una
verificación matemática independiente del ensamblaje, no una
validación experimental. Estos números cuantifican **solo** la frecuencia
fundamental de este voladizo fijo; no implican precisión de posición, de
esfuerzo ni de un controlador de la barra giratoria acoplada.

Desde la raíz (requiere NumPy según requirements.txt):

```sh
python -m lab_adrc.benchmark_voladizo --csv convergencia.csv --modos modos.csv --svg docs/assets/voladizo-carga-modal.svg > voladizo.json
python -m unittest discover -s tests -p test_voladizo_fem.py -v
```

El JSON y el CSV de convergencia contienen 12 casos (2, 4, 8 y 16 elementos
por 0, 40 y 80 g), residuo relativo del problema propio y error estático.
Desde la versión de esquema 2, `frecuencia_analitica_hz` y
`error_fem_analitico_pct` acompañan los 12 casos. El campo anterior
`error_analitico_sin_carga_pct` se conserva por compatibilidad
(null en JSON, celda vacía en CSV con carga). El JSON incluye las tres
raíces, sus razones de masa y residuos característicos en
`referencia.continuo_por_carga`. La versión 3 añade
`frecuencia_dos_modos_hz` y `error_dos_modos_pct` a las 12 filas sin
eliminar los campos anteriores. El segundo CSV exporta
17 nodos por carga de la malla fina, con desplazamiento modal adimensional
y pendiente por metro; para una amplitud de punta q en metros,
el desplazamiento es q·φ(x), y el giro local es q·φ′(x).
Este ensayo es de Python/FEM reducido; no ejecuta ROS 2, Chrono ni hardware.

### Respuesta dinámica en frecuencia de la punta

La frecuencia natural no basta para elegir una reducción: cerca de la
resonancia, una desviación pequeña puede cambiar considerablemente la
amplitud y la fase. El banco complementario conserva el voladizo anterior
de 16 elementos y añade amortiguamiento proporcional de Rayleigh,
$C=\alpha M_c+\beta K$. En cada carga se fijan **2 % de amortiguamiento
modal sintético** en sus dos primeros modos cargados, con
$\alpha=2\zeta\omega_1\omega_2/(\omega_1+\omega_2)$ y
$\beta=2\zeta/(\omega_1+\omega_2)$. Esto no identifica la fricción real
ni supone que el amortiguamiento de todos los modos sea 2 %.

Con fuerza de punta armónica de amplitud unitaria para definir la
receptancia (no una orden de fuerza física), y convención exp(iωt):

```text
H(ω) = e_pᵀ [K − ω² Mc + iω C]⁻¹ e_p   [m/N]
Kr = Φᵀ K Φ, Mr = Φᵀ Mc Φ, Cr = Φᵀ C Φ, er = Φᵀ e_p
Hr(ω) = erᵀ [Kr − ω² Mr + iω Cr]⁻¹ er
```

Se resuelven sistemas lineales complejos, sin invertir matrices
explícitamente. Para las reducciones, Φ conserva uno o dos modos **sin
carga** (mismas bases del banco anterior); no se reajusta el amortiguamiento
en las matrices reducidas. Se comprueba H mediante una suma independiente
de todos los modos FEM cargados, y H(0) = L³/(3EI) = 18,285714 mm/N.

El error es 100·||Hr−H||₂/||H||₂ en las 401 muestras uniformes
de 0 a 10 Hz (paso 0,025 Hz), con valores **complejos**, no solo
magnitudes. Los valores incluyen el desfase y no son una cota fuera
de esta banda ni una métrica de seguimiento de un controlador.

| Carga | Error complejo, 1 modo | Error complejo, 2 modos |
| --- | ---: | ---: |
| 0 g | 0,593 % | 0,092 % |
| 40 g | 17,307 % | 2,735 % |
| 80 g | 27,502 % | 4,389 % |

![Receptancia simulada de la punta, carga de 80 g](assets/voladizo-respuesta.svg)

Ambas curvas reducidas comparten la misma malla, carga y amortiguamiento
que el FEM; el segundo modo reduce el error complejo aproximadamente
84 % para las dos cargas. El FEM directo y la superposición de sus 32
modos coinciden dentro de 0,0001 % de error relativo complejo. En el
caso de 80 g el pico cercano a 3,57 Hz explica por qué un pequeño error
en frecuencia natural puede ser crítico para modelar vibración.
Esta comparación no modifica la barra rotacional, no ejecuta ROS 2
y no valida un ADRC, un motor físico ni una identificación experimental.

```sh
python -m lab_adrc.respuesta_voladizo --csv respuesta.csv --svg docs/assets/voladizo-respuesta.svg > respuesta.json
python -m unittest discover -s tests -p test_respuesta_voladizo_fem.py -v
```

El JSON separado (esquema 1) y el CSV incluyen 1203 muestras; las partes
real e imaginaria y la magnitud están en mm/N. El JSON incluye los
coeficientes de Rayleigh, frecuencias de los dos primeros modos cargados,
los tres errores complejos y la receptancia estática por carga.
