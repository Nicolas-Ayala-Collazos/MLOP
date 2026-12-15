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
