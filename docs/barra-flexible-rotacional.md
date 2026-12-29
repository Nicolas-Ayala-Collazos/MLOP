# Barra flexible rotacional: seguimiento de la punta

El actuador gira la base. La barra se flexiona con la aceleración y la punta no coincide necesariamente con la posición que indica el encoder de base. Este ensayo compara un PD que solo realimenta la base con un controlador que también realimenta la flexión y su velocidad (estados simulados).

## Ver el ensayo nominal sin instalar nada

![Curvas de ángulo de punta, flexión tangencial y par aplicado en un giro de 45° en 1,5 s; PD en naranja y control modal en azul.](assets/barra-flexible-45.svg)

En la primera curva, compara el ángulo de la punta con la referencia gris. En la segunda, mira qué pasa después de la línea vertical: la base terminó el giro a los 1,5 s, pero la punta todavía puede vibrar. La tercera curva muestra el par aplicado. El error RMS de la tabla mide distancia cartesiana de la punta durante el giro, no distancia vertical entre las curvas de ángulo.

## Reproducir

Desde la raíz, instala las dependencias de `requirements.txt` y ejecuta:

```sh
python -m lab_adrc.barra_rotacional --angulo 45 --tiempo-giro 1.5 --csv barra.csv --svg barra.svg
python -m unittest discover -s tests -p test_barra_rotacional.py
```

Abre `barra.svg` en el navegador para comparar consigna, ángulo de punta, flexión y par. El CSV incluye posición de la punta en X/Y. La consola entrega matrices, polos y métricas en JSON. Ensaya también con `--ei 0.3`, `--carga 0.08` o `--limite 0.05`. Por defecto, un cambio de planta resintoniza los controles. Para variar solo la masa de punta sin resintonizar, usa la prueba siguiente.

## Prueba con una carga que el controlador no conoce

`--carga` cambia la masa real de punta en el simulador. `--carga-nominal`
fija la masa que se usa para calcular las ganancias y la compensación
anticipada de ambos controles. Si se omite, ambos se resintonizan para la
masa real. No cambia el límite de par.

```sh
python -m lab_adrc.barra_rotacional --carga 0.04 > nominal.json
python -m lab_adrc.barra_rotacional --carga 0.08 --carga-nominal 0.04 --csv carga.csv --svg carga.svg > carga-fija.json
python -m lab_adrc.barra_rotacional --carga 0.08 > carga-resintonizada.json
```

Los tres ensayos usan 45°, 1,50 s y 0,75 N·m. El JSON registra
`masa_punta_kg` y `masa_nominal_control_kg`.

| Masa simulada / masa usada por el control | RMS de punta, PD | RMS de punta, modal |
| --- | ---: | ---: |
| 40 g / 40 g (nominal) | 16,23 mm | 9,40 mm |
| 80 g / 40 g (sin resintonizar) | 30,01 mm | 20,04 mm |
| 80 g / 80 g (resintonizado) | 26,06 mm | 10,43 mm |

No hubo saturación en las muestras reportadas. Con 80 g, **ambos controles**
en ambos escenarios cruzan el umbral didáctico de pequeña flexión de 30 mm
en algún punto del ensayo. Interpreta esos resultados como una prueba de
sensibilidad del modelo, no como una predicción física ni una garantía de
robustez. El control modal sigue recibiendo los estados simulados.

## Cambiar la duración del giro sin cambiar la sintonía

Para estudiar la carga desconocida sin resintonizar, genera un resumen CSV:

```sh
python -m lab_adrc.barrido_barra_rotacional --svg barrido.svg > barrido.csv
```

Abre la gráfica SVG junto con el CSV. Ambos salen de las mismas seis filas;
el panel A mide RMS de punta y el B mide el pico absoluto de flexión.

![RMS y pico de flexión frente a duración, PD naranja y realimentación modal azul, con aviso didáctico a 30 mm en el segundo panel.](assets/barrido-barra-rotacional.svg)

El único cambio entre filas de cada control es la duración del giro: 45°,
80 g reales / 40 g nominales, 0,75 N·m, paso de 2 ms y 2 s de reposo.
Puedes elegir otras duraciones con `--tiempos 1.5 2.0 2.5`. El RMS usa
las muestras desde t=0 hasta el fin del giro inclusive; el pico de flexión
es el máximo absoluto de todo el ensayo, incluyendo el reposo.

| Giro | RMS punta PD / modal | Pico flexión PD / modal | Umbral 30 mm superado (PD / modal) |
| --- | ---: | ---: | --- |
| 1,50 s | 30,01 / 20,04 mm | 35,54 / 31,04 mm | sí / sí |
| 1,75 s | 22,81 / 15,86 mm | 24,47 / 22,41 mm | no / no |
| 2,00 s | 17,70 / 12,82 mm | 18,35 / 16,83 mm | no / no |

No se observó saturación en las muestras de estos seis casos. Entre las tres
alternativas simuladas, una duración de 1,75 s evita el aviso didáctico del 5 %
de la longitud en ambos controles; no demuestra un tiempo mínimo ni un límite
físico seguro. Pasar de 1,50 a 2,00 s reduce el RMS modal de 20,04 a 12,82 mm,
a cambio de 0,50 s adicionales. El modelo reducido, sus ganancias fijas y su
realimentación de estados simulados siguen siendo los mismos.

La figura incluida se regenera con
`python -m lab_adrc.barrido_barra_rotacional --svg docs/assets/barrido-barra-rotacional.svg > barrido.csv`.
En GitHub Actions, el artefacto `barra-flexible-45` del job Ubuntu conserva
`barrido.csv` y `barrido.svg` junto al ensayo nominal por siete días.

## Verificación del paso de integración

Antes de interpretar una diferencia entre controles, verifica que no dependa
del paso numérico de RK4. Repite el caso de 45°, 1,50 s de giro, 2 s de reposo,
80 g reales / 40 g nominales y 0,75 N·m, variando únicamente el paso pedido:

```sh
python -m lab_adrc.barra_rotacional --carga 0.08 --carga-nominal 0.04 --paso-ms 4 --csv paso4.csv > paso4.json
python -m lab_adrc.barra_rotacional --carga 0.08 --carga-nominal 0.04 --paso-ms 2 --csv paso2.csv > paso2.json
python -m lab_adrc.barra_rotacional --carga 0.08 --carga-nominal 0.04 --paso-ms 1 --csv paso1.csv > paso1.json
python -m unittest discover -s tests -p test_barra_rotacional.py -k paso_rk4
```

El JSON registra el paso efectivo en `dt_s` (se ajusta para cubrir la duración
total); aquí coincide con el pedido. La prueba compara la distancia euclídea
de las posiciones X/Y de la punta y la diferencia absoluta de flexión a
los **mismos instantes** de cada malla temporal, tomando 1 ms como
referencia numérica, no como solución exacta.

| Paso vs 1 ms | Muestras por control | Máxima diferencia de punta PD / modal (mm) | Máxima diferencia de flexión PD / modal (mm) |
| --- | ---: | ---: | ---: |
| 4 ms | 876 | 2,53e-7 / 2,86e-7 | 1,28e-6 / 1,21e-6 |
| 2 ms | 1751 | 1,48e-8 / 1,67e-8 | 7,25e-8 / 7,03e-8 |

La prueba acepta 0,001 mm de diferencia en cada instante compartido, sin
saturación en este caso. No exige un orden de convergencia universal.
El paso de 2 ms reproduce la trayectoria de referencia dentro de esa
tolerancia numérica; esto no valida la exactitud física del modo reducido
ni la estabilidad del controlador con un periodo de muestreo real. El
mando se evalúa en cada subpaso RK4; no se simula retención digital. Al comparar
RMS o picos en ventanas, recuerda que la densidad de muestras y la exclusión
del instante final del giro en la ventana posterior pueden cambiar esas
métricas incluso si coinciden las trayectorias a tiempos comunes.

## Planta y lazo

Es una viga Euler–Bernoulli en voladizo de 0,60 m que gira en un plano horizontal. Se reutiliza la malla de [FEM del repositorio](plantas-fem.md) y se retiene su primer modo con desplazamiento unitario en la punta. La masa de carga se proyecta sobre esa forma modal, sin recalcularla; el [banco de convergencia del voladizo fijo](plantas-fem.md#banco-de-convergencia-voladizo-con-masa-en-punta) verifica esa aproximación en otra geometría sintética. Las coordenadas son `[θ, q]`, ángulo de base en radianes y flexión tangencial de punta en metros. El acoplamiento de inercia M₁₂ es la integral de la masa lineal por el radio y la forma modal, más la contribución puntual de la carga. De ahí que acelerar la base excite la flexión.

```text
M [θ̈, q̈]ᵀ + D [θ̇, q̇]ᵀ + K [θ, q]ᵀ = [τ, 0]ᵀ
punta_xy = Rot(θ) · [L, q]ᵀ
```

La consigna quíntica lleva la barra de 0° a 45° con arranque y frenado suaves. Ambos controladores reciben la misma referencia, compensación nominal de inercia y fricción de base, y límite de par. El controlador modal usa los cuatro estados y asigna dos polos de giro y un par para amortiguar la flexión. Es realimentación de estados, **no ADRC ni LESO**. Para probar un observador después, habría que especificar qué señales se medirán (por ejemplo, encoder y sensor de deformación) y comparar observabilidad, ruido y rendimiento.

| Control | Error RMS de punta durante el giro | Pico de flexión en el primer segundo tras el giro |
| --- | ---: | ---: |
| PD de base | 16,23 mm | 7,10 mm |
| Realimentación modal | 9,40 mm | 6,54 mm |

Estos valores son del ensayo nominal, sin saturación, y el error RMS se mide como distancia a la punta deseada, no como error del encoder. Modelo reducido para pequeñas deflexiones y giro moderado: no incluye rigidez centrífuga, modos superiores, holgura ni gravedad en el plano. El JSON advierte si la flexión supera el 5 % de la longitud, un umbral didáctico y no un límite de seguridad. No es una validación física, 3D ni ROS 2/DDS.

Lectura de referencia: [Control of a Flexible-Link Manipulator, Concordia University](https://spectrum.library.concordia.ca/id/eprint/2859/).
