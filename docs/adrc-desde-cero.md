# ADRC desde cero: del diagrama al brazo de MLOP

Este primer ejemplo usa una articulación normalizada con inercia unitaria. Para estudiar el brazo con gravedad y fricción, la bola sobre viga, el péndulo doble y el cubo inercial, continúa con [lazo abierto y lazo cerrado por planta](lazos-control.md) y el [taller del ESO](implementacion-eso.md). Las constantes y el paso temporal pertenecen a cada experimento.

## 1. Qué es y qué controla

**ADRC** (*Active Disturbance Rejection Control*) es un control que estima y compensa perturbaciones mientras el sistema funciona. Imagina que el brazo sostiene una pieza a **60°**, y de repente la pieza ejerce un par extra. El ángulo empieza a cambiar. El observador usa el ángulo medido y el esfuerzo aplicado para estimar **cuánto se está desviando el movimiento del esperado**. El controlador corrige ese efecto sin tener una balanza que mida la carga.

En MLOP controla **el ángulo del hombro**, no la red, el destino o quién autoriza el siguiente punto. Lo que maneja es la **perturbación total estimada**: por ejemplo, carga externa y fricción que el modelo nominal del observador no incluye. No distingue automáticamente qué porcentaje se debe a cada causa. Tampoco puede compensar cualquier carga si el actuador ya llegó a su límite. [Introducción de Herbst al ADRC lineal](https://arxiv.org/abs/1908.04596).

## 2. Lazo abierto: medir sin corregir

```mermaid
flowchart LR
    U["Esfuerzo fijo u = 0"] --> S(("Σ de pares"))
    D["Perturbación externa d"] --> S
    S --> P["Planta G(s)"]
    P --> Y["Ángulo θ: se registra"]
```

El brazo simulado **arranca en 60°**, en reposo. En `t = 0,20 s` se aplica un par de `0,30` unidades normalizadas. Medimos el ángulo, pero **la medición no cambia u**. Se usa la misma planta en todos los casos:

```text
v = dθ/dt                      v̇ = u − 0,65 v + d
G(s) = Θ(s)/U(s) = 1/[s(s + 0,65)], si D(s)=0 y las condiciones iniciales son nulas.
```

El ensayo parte de 60°, no de un ángulo absoluto nulo: la función de transferencia se interpreta para **incrementos respecto a ese punto**. Con una carga constante y sin lazo de posición, la fricción limita la velocidad, no devuelve el ángulo al punto inicial. En 1 s bajo carga, la simulación abierta se desvía **+6,99°**, hasta aproximadamente 66,99°. La respuesta analítica desde el reposo, para un tiempo `τ` desde la carga, es `Δθ(τ) = (d/b)[τ − (1 − e^(−bτ))/b]`, con `b=0,65`. La prueba automatizada contrasta esa fórmula con la integración numérica.

## 3. Lazo cerrado: medir, estimar y corregir

```mermaid
flowchart LR
    R["Referencia autorizada r = 60°"] --> C["Ley PD menos perturbación estimada"]
    C --> L["Limita el esfuerzo u"]
    L --> S(("Σ de pares"))
    D["Perturbación desconocida d"] --> S
    S --> P["Planta"]
    P --> Y["Ángulo medido θ"]
    Y --> E["ESO: estima z₁, z₂, z₃"]
    L -->|esfuerzo aplicado u| E
    E -->|ángulo, velocidad y perturbación estimados| C
```

**ESO** es el observador de estado extendido. Estima `z₁` (ángulo), `z₂` (velocidad) y `z₃` (perturbación total). La medición del ángulo corrige sus estimaciones en cada paso. La ley de control combina el error de posición, la velocidad estimada y la compensación de `z₃`:

```text
u sin limitar = [25 (r − z₁) − 10 z₂ − z₃] / b₀
u aplicado    = limitar(u sin limitar, −4, +4)         b₀ = 1
```

El ESO usa **el esfuerzo ya limitado**, no el que habría pedido sin saturación. Para el PD de comparación se deja el mismo observador y las mismas ganancias; solo se quita la resta de `z₃`. El controlador no recibe el par externo `d` como dato.

| Misma planta, 60° iniciales y misma carga | Desvío máximo | Desvío al terminar (t = 1,20 s) |
| --- | ---: | ---: |
| Lazo abierto, esfuerzo fijo en cero | 6,990° | +6,990° |
| Lazo cerrado PD, sin compensar `z₃` | 0,667° | +0,667° |
| Lazo cerrado ADRC | **0,254°** | **+0,047°** |

![Comparación del desvío en lazo abierto, cerrado PD y cerrado ADRC frente a la misma carga](assets/adrc-lazos.svg)

Se compara un horizonte corto para no confundir una prueba ideal con los topes del mecanismo. El experimento de [la guía técnica anterior](aplicacion-adrc-agentes.md) usa **otra carga y otra ventana**: sus resultados de 2,75° y 1,02° no contradicen esta tabla. Ninguna de las dos pruebas representa una medición física.

## 4. Álgebra lineal: qué representan los vectores y los valores propios

El **vector de estado** es una foto del sistema: `x = [Δθ, v]ᵀ` guarda posición y velocidad. La matriz `A` transforma ese estado en su derivada cuando no actúan par ni carga. En un **vector propio** `w`, la derivada apunta en la misma dirección (o la opuesta): `Aw = λw`. El **valor propio** `λ` indica cómo cambia la amplitud de ese patrón con el tiempo: en el modelo lineal autónomo, lo hace como `e^(λt)`.

### Planta abierta: la velocidad puede desaparecer sin corregir el ángulo

```text
A = [ 0    1    ]       B = [0]       C = [1  0]
    [ 0   −0,65 ]           [1]
```

- **λ = 0, w = [1, 0]ᵀ**: hay desplazamiento de ángulo, pero no velocidad. `A[1,0]ᵀ = [0,0]ᵀ`. El error de posición queda ahí aunque no haya fuerza.
- **λ = −0,65, w = [1, −0,65]ᵀ**: toma el vector y multiplícalo: `A w = [−0,65, 0,4225]ᵀ = −0,65 w`. Ese patrón se extingue; su escala temporal es aproximadamente `1/0,65 = 1,54 s`. Esto describe la respuesta libre, no la carga que sigue entrando.

### Lazo cerrado nominal: elegir polos es elegir cómo desaparece el error

Con referencia fija, compensación ideal y sin saturación, el error `Δθ = θ − r` cumple `Δθ̈ + 10 Δθ̇ + 25 Δθ = 0`. Nuestro `25` es `ωc²` y `10` es `2ωc`, con `ωc = 5 rad/s`.

```text
A_c = [  0    1 ]      det(s I − A_c) = s² + 10s + 25 = (s + 5)²
      [ −25 −10 ]
```

El polo doble está en **−5** y un vector propio es **[1, −5]ᵀ**. En esta matriz no hay dos direcciones propias independientes: por eso la respuesta general es `(a + bt)e^(−5t)` y no dos exponenciales independientes. No significa que la planta disipada y el sistema real tengan exactamente esos polos.

### Observador ADRC: el tercer estado es la perturbación

Para el ESO extendemos el vector a `z = [z₁, z₂, z₃]ᵀ`. La salida directa mide solo el primero. En el modelo nominal del observador se aproxima `ḟ = 0` localmente; un escalón de carga rompe esa aproximación durante el transitorio. La innovación `θ − z₁` actualiza los tres estados:

```text
A_ext = [0 1 0]        B_ext = [0 ]       C_ext = [1 0 0]
        [0 0 1]                [b₀]
        [0 0 0]                [0 ]

L = [60, 1200, 8000]ᵀ  (ωₒ = 20 rad/s)
A_ext − L C_ext = [ −60    1  0 ]
                  [ −1200  0  1 ]
                  [ −8000  0  0 ]
det(s I − (A_ext − L C_ext)) = (s + 20)³
```

La fila `C_ext = [1,0,0]` dice «mido posición». Bajo este modelo, `C_ext A_ext = [0,1,0]` y `C_ext A_ext² = [0,0,1]`: juntas forman una matriz de observabilidad de rango 3. Por eso el historial del ángulo contiene, bajo los supuestos del modelo, información para estimar velocidad y perturbación. El observador **no** obtiene tres medidas independientes de un solo instante.

Un vector propio del error del observador es **[1, 40, 400]ᵀ** para **λ = −20**. El triple polo coloca al observador nominal más rápido que el lazo de posición; tampoco hay tres vectores propios independientes. Con Euler y paso de 0,002 s, el factor nominal por paso es `1 + Δtλ`: **0,99** para −5 y **0,96** para −20. Eso orienta el diseño, no garantiza estabilidad bajo saturación, atrasos, ruido o una planta distinta. Subir el ancho de banda sin medir ruido y esfuerzo puede empeorar el comportamiento. [Diseño por estados de Herbst y Madonski](https://link.springer.com/chapter/10.1007/978-3-031-72687-3_3).

## 5. Dónde entra en el programa

1. [`Articulacion.paso()`](../ros2_ws/src/mlop_brazo/mlop_brazo/articulacion.py) calcula el esfuerzo con el observador, lo limita, actualiza `z` con la medida y avanza la planta simulada.
2. [`MisionBrazo`](../ros2_ws/src/mlop_brazo/mlop_brazo/mision_brazo.py) revisa turno, ID de misión y siguiente punto. Solo una orden válida cambia `objetivo`. Confirma el punto tras **25 muestras seguidas** dentro de los umbrales de posición y velocidad.
3. [`nodo.py`](../ros2_ws/src/mlop_brazo/mlop_brazo/nodo.py) publica la articulación en ROS 2 y recibe las órdenes de B por DDS. [Rust](../examples/ros2/rust_relevo) toma el relevo de misión; **no calcula el esfuerzo del motor**.
4. [`adrc_lazos.py`](../examples/ros2/adrc_lazos.py) usa esa misma clase de articulación para comparar lazos sin ROS 2. El lazo abierto mantiene `u=0` y no actualiza un controlador.

## 6. Cómo ejecutarlo

Desde la raíz de MLOP con Python 3.12:

```bash
python examples/ros2/adrc_lazos.py
python examples/ros2/adrc_lazos.py --csv adrc-lazos.csv --svg adrc-lazos.svg
python -m unittest discover -s tests -p test_adrc_lazos.py -v
```

El primer comando imprime el desvío máximo y el desvío final. El segundo genera el CSV y la gráfica para comparar. Para ver la **misión completa** de Python y Rust, usa la [demo Docker](docker-brazo.md) y abre `http://localhost:8080`. La misión sigue su propia trayectoria y **no replica** el escalón de carga a 60° de esta lección.

## 7. Próximo paso: controlador físico y placa

| Placa | Cuándo escogerla |
| --- | --- |
| **ESP32-S3** | Mi primera opción para el banco de una articulación. Tiene [PCNT para encoder A/B](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/pcnt.html) y [MCPWM](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/mcpwm.html). Permite probar la lectura y el lazo local por USB; para un port a Rust hay que verificar el soporte de ambos periféricos en la [versión de esp-hal](https://docs.espressif.com/projects/rust/esp-hal/main/index.html) que fijemos. |
| **Arduino UNO R4 Minima** | Si ya lo tienes y quieres comprobar primero el encoder y el comportamiento del algoritmo en un entorno conocido. Usa RA4M1 a 48 MHz. [Ficha Arduino](https://docs.arduino.cc/hardware/uno-r4-minima). |
| **STM32 Nucleo-G431RB** | Mi opción si el objetivo crece a control de corriente o a un banco de motor más exigente. La familia G4 tiene ejemplos oficiales de temporizadores para encoder y un ecosistema orientado a control de motores. [Ficha ST](https://www.st.com/en/evaluation-tools/nucleo-g431rb.html) y [ejemplos STM32Cube G4](https://www.st.com/resource/en/application_note/dm00610467-stm32cube-firmware-examples-for-stm32g4-series-stmicroelectronics.pdf). |

**Propuesta de arquitectura:** PC con ROS 2 y agente Rust → referencia angular y telemetría por USB → microcontrolador con encoder, ADRC local y driver de motor independiente. El lazo rápido no pasa por Wi-Fi ni depende de que A o B respondan a tiempo. La placa **no alimenta directamente el motor**. Como primer hito, leer y registrar el encoder girándolo a mano, **sin potencia al motor**. Luego identificar sentido, escala y parámetros del actuador, y verificar límites, vigilancia de comunicación y corte físico independiente antes de accionar un brazo descargado y resguardado. No copies las ganancias de la simulación al hardware. La elección final del driver y de la alimentación depende del motor y del encoder reales.
