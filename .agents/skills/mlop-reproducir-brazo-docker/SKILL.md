---
name: mlop-reproducir-brazo-docker
description: Reproduce y verifica el brazo simulado MLOP con Docker, ROS 2 Jazzy, Rust por DDS y ADRC. Úsala al revisar el visor STL, el arranque de la descarga, la función de transferencia, el resultado de relevo y aislamiento, o la convergencia modal y receptancia FEM del voladizo; no configura hardware.
---

# Reproducir y verificar el brazo MLOP

- Lee [arranque Docker](../../../docs/docker-brazo.md) para la experiencia de descarga y [manual técnico](../../../docs/aplicacion-adrc-agentes.md) para el modelo y las señales.
- Si el arranque falla en Windows con `pipefail` o un error que termina en
  CRLF, ejecuta `git ls-files --eol docker/iniciar.sh` y
  `python -m unittest discover -s tests -p test_checkout_lf.py -v`.
  La prueba materializa los scripts y Dockerfiles con `core.autocrlf=true`
  y exige LF; en Linux verifica también la sintaxis Bash. Si el checkout
  previo conserva CRLF, prueba un clon nuevo sin sobrescribir cambios locales.
  Esta prueba no sustituye el arranque de Compose.
- Ejecuta `docker compose config` y `docker compose up -d --build` desde la raíz. Usa un proyecto Compose y un puerto de prueba propios si ya hay otra demo corriendo. Verifica `/`, ambas mallas y `/api/estado`.
- Con `fallo`, exige que el JSON confirme `inicio → cruce → desvio → meta`, dos órdenes de Rust y objetivo de 1,05 rad. Con `aislado`, exige `inicio → cruce`, sin llegada ni órdenes de Rust confirmadas. Usa `python scripts/verificar_brazo_docker.py URL escenario`. Un mensaje publicado por B no prueba que se ejecutó.
- Si cambias control o dinámica, vuelve a ejecutar el ensayo `python examples/ros2/adrc_brazo.py` y las pruebas Python. Compara la misma planta, ventana y perturbación; declara los cambios de parámetros. No confundas el escalón de la gráfica con el pulso del visor.
- Distingue qué se validó en Docker/ROS, qué se validó solo en Python y qué es visualización. No conectes actuadores. Al terminar, detén solo los contenedores que iniciaste.
- Para el banco paramétrico separado, lee [Laboratorio ADRC](../../../docs/lab-adrc.md).
  Prueba `python -m unittest discover -s tests -p test_lab_adrc.py`, luego
  `docker compose --profile lab up --build lab-adrc`. Comprueba la página en
  `http://localhost:8081`, el preset de saturación y el CSV. No atribuyas esta
  prueba sintética 2D a Gazebo, ROS 2, FEA ni a hardware.
- Para las plantas flexibles, lee [la guía FEM](../../../docs/plantas-fem.md).
  Ejecuta `python -m unittest discover -s tests -p 'test_lab_*.py'` y prueba
  `/fem` en el servicio del laboratorio. Valida flecha, frecuencia y convergencia
  antes de presentar gráficas, y separa los modos aislados de los del conjunto.
- En el [cubo](../../../docs/cubo-inercial.md), verifica base y torque insuficiente
  en `/cubo`; la rueda no debe recortar numéricamente su velocidad. La vista de
  una arista es un modelo rígido, no un ensayo de hardware ni de tres ejes.
- Para las vistas individuales, leer [visor 3D](../../../docs/visor-3d.md).
  Verificar `node tests/test_escena3d.cjs` y abrir `/3d`. Distinguir entre
  geometría visual tridimensional y dinámica planar integradas en este demo.

## Comparación repetible del brazo rígido SI

Desde la raíz, ejecuta `python -m lab_adrc.benchmark > benchmark.json` y
`python -m unittest discover -s tests -p test_lab_benchmark.py`.
El informe incluye versión de esquema, parámetros y paso de integración. Parte
apuntando a 30°, y aplica −0,18 N·m sostenidos desde 2 s hasta 6 s. Solo cambia
el límite de torque entre escenarios. `null` indica que no recuperó la banda
antes de finalizar; el porcentaje de saturación se mide desde el escalón.

| Límite | PD: pico / recuperación / saturación | ADRC: pico / recuperación / saturación |
| --- | --- | --- |
| 1,50 N·m | 42,27° / no / 0 % | 12,67° / 2,434 s / 0 % |
| 0,65 N·m | 93,77° / no / 97,65 % | 93,75° / no / 98,10 % |

El límite bajo sostiene el equilibrio inicial (~0,573 N·m), pero no permite
mantener 30° tras la carga (se necesitarían ~0,753 N·m). El pico grande es
una excursión idealizada sin topes, no una trayectoria realizable.
No compararlo como si fuera la misión normalizada ni una prueba ROS 2 o FEM.

### Leer los modos del mismo brazo

En `lazo_abierto_local`, fija el par al equilibrio anterior al escalón
(~0,573 N·m a 30°), usa el estado [Δángulo, Δvelocidad] y la entrada Δpar.
El ángulo es la salida. Parte de J·q″ = u − b·q′ − k_g·cos(q): localmente,
el denominador es J·s² + b·s − k_g·sin(q₀). En el JSON los coeficientes
van de mayor a menor potencia y los polos y componentes de los vectores
usan pares [real, imaginaria]. Los vectores se escalan a Δángulo = 1.
Comprueba A·v = λ·v y las derivadas por diferencias centrales con el test.
El polo positivo (~+3,66 s⁻¹) explica por qué un pequeño desplazamiento
crece aunque el par alcance para sostener el ángulo exacto. El negativo
(~−6,57 s⁻¹) describe el modo que decae. No son los polos con PD o ADRC,
ni una predicción del movimiento grande cuando satura. Si el par de equilibrio
excede el límite, la matriz corresponde a la planta ideal, no a un punto
que el actuador limitado pueda sostener.

## Verificar la barra flexible rotacional (solo Python)

Sigue la [guía de la barra](../../../docs/barra-flexible-rotacional.md). Ejecuta
`python -m lab_adrc.barra_rotacional --csv barra.csv --svg barra.svg` y
`python -m unittest discover -s tests -p test_barra_rotacional.py`. Compara
el error de punta durante el giro con el del encoder, la flexión después de
frenar y el par aplicado. Conserva la misma planta y consigna para ambos
controles. Repite con `--limite 0.05` para comprobar que el par no supera el
límite. No atribuyas la realimentación modal a un LESO, DDS o hardware.

Para regenerar la figura que aparece en la guía, ejecuta desde la raíz:

```sh
python -m lab_adrc.barra_rotacional --angulo 45 --tiempo-giro 1.5 --csv barra.csv --svg docs/assets/barra-flexible-45.svg > barra.json
```

Verifica que el RMS de cada control en el JSON coincida con el RMS de `error_punta_mm` del CSV para `t_s <= 1.5`. Si cambias la consigna, actualiza también el pie de figura y la ventana de comparación.

Para comparar tiempos con carga desconocida, ejecuta
`python -m lab_adrc.barrido_barra_rotacional --svg barrido.svg > barrido.csv`. Valida los seis
casos con `python -m unittest discover -s tests -p test_barra_rotacional.py`.
Mantén 80 g simulados y 40 g nominales, 45° y el límite de 0,75 N·m. El RMS
es durante el giro (751/876/1001 muestras para 1,50/1,75/2,00 s); el pico
absoluto incluye el reposo. La bandera de 30 mm es diagnóstica, no un criterio
de seguridad ni un tiempo mínimo demostrado.

Compara los puntos de ambos paneles SVG con los valores del CSV. El aviso de
30 mm solo se dibuja para el pico de flexión, no para el RMS. El artefacto
Ubuntu `barra-flexible-45` incluye ambos archivos además del ensayo nominal.

Antes de atribuir diferencias al control, repite el caso de carga desconocida
con `--paso-ms 4`, `--paso-ms 2` y `--paso-ms 1`. Ejecuta
`python -m unittest discover -s tests -p test_barra_rotacional.py -k paso_rk4`.
Comprueba `dt_s` efectivo, matrices y ganancias invariantes y compara X/Y y
flexión solo en instantes comunes, con 1 ms como referencia numérica.
La tolerancia de 0,001 mm corresponde a ese ensayo sin saturación; no es
exactitud experimental ni prueba de control digital a una frecuencia real.

## Distinguir la imagen publicada del código actual

Consulta [la guía del visor](../../../docs/visor-3d.md#imagen-lista-para-ejecutar-github-packages)
y el manifiesto OCI antes de atribuir resultados a una versión. Una etiqueta
de GHCR no implica etiqueta Git; contrasta `org.opencontainers.image.revision`
con el commit de las pruebas. No vuelvas a publicar una etiqueta existente para
hacer una prueba.

Para verificar la barra dentro del laboratorio, construye primero la imagen
local desde la raíz y ejecuta:

```sh
docker compose --profile lab up -d --build lab-adrc
docker compose --profile lab exec -T lab-adrc python -B -m lab_adrc.barra_rotacional --angulo 45 --tiempo-giro 1.5 --carga 0.04 --limite 0.75
```

Compara el RMS de punta del JSON con 16,23 mm y 9,40 mm respectivamente
(tolerancia absoluta 0,02 mm), y verifica que el laboratorio web siga arrancando.
El workflow `lab-adrc.yml` lo comprueba en Linux sin publicar la imagen;
separa este ensayo del test de Docker Desktop, ROS 2/DDS y hardware.

Para una descarga de prueba sin clonar, sigue [paquete CI](../../../docs/paquete-lab-ci.md).
Comprueba en una ejecución exitosa el archivo, SHA-256, VERSION.txt y barra.json.
La CI etiqueta temporalmente la imagen exacta de Compose, usa docker save/load,
compara su ID y vuelve a ejecutar el ensayo con --pull never --network none.
El artefacto caduca en tres días; no es una publicación en GHCR ni una release.
No anuncies que está disponible hasta comprobar el artefacto del commit exacto.

Para preparar una publicación futura, usa la sección GHCR de
[paquete CI](../../../docs/paquete-lab-ci.md). Ejecuta
`python -m unittest discover -s tests -p test_lab_publicacion.py -v`.
El preflight debe rechazar un tag existente y cualquier respuesta ambigua.
No dispares el publicador desde un borrador: solo `main`, `publicar=false`
por defecto. Nunca cambies ese valor ni publiques sin autorización explícita.
El doble preflight no garantiza inmutabilidad de GHCR frente a otros clientes.

## Verificar la aproximación de un modo con carga puntual

Ejecuta `python -m lab_adrc.benchmark_voladizo --csv convergencia.csv --modos modos.csv > voladizo.json`
y `python -m unittest discover -s tests -p test_voladizo_fem.py -v`.
Consulta [el banco de voladizo](../../../docs/plantas-fem.md#banco-de-convergencia-voladizo-con-masa-en-punta).
Conserva geometría, material y empotramiento; compara las cuatro mallas para
cada carga. Exige residuo relativo pequeño, flecha estática de 1,82857 mm
y convergencia de frecuencia sin carga a 6,85435 Hz. En malla de 16 elementos,
el error de frecuencia de la reducción de un modo es +0,495 % (40 g) y
+0,799 % (80 g). No confundirlo con error de malla ni con error de seguimiento
de la barra rotacional: el voladizo fijo es un caso sintético distinto.


Contrasta además `frecuencia_fem_hz` con `frecuencia_analitica_hz` en
las 12 filas (campos introducidos en esquema 2). La solución continua usa la ecuación de punta
con masa traslacional, sin matrices FEM: 6,85434804 / 4,48096344 /
3,56722561 Hz para 0/40/80 g. Exige que el error FEM absoluto decrezca
con la malla y que el de 16 elementos sea inferior al 0,001 % en los
tres casos; que el residuo característico sea menor que 1e-12. No
confundir este error con el de reducción a un modo, mucho mayor cuando
hay masa en punta; ninguno mide exactitud experimental.

Para comparar la base de dos modos (esquema 3), exige que las matrices
proyectadas conserven los términos cruzados de masa puntual. En los ocho
casos cargados, el error contra FEM debe ser positivo y menor que el de
un modo; en la malla fina, aproximadamente 0,077 % y 0,124 % para 40/80 g.
Sin carga, las frecuencias coinciden dentro del redondeo. Regenera
`docs/assets/voladizo-carga-modal.svg` con el comando de la guía FEM.
No atribuyas esta mejora de frecuencia a precisión de seguimiento ni a
un controlador o simulación dinámica de dos modos todavía no implementados.


En un ZIP CI que contenga `voladizo.json`, usa el `image_tag` exacto de
VERSION.txt y ejecuta `docker run --rm --pull never --network none --read-only TAG python -B -m lab_adrc.benchmark_voladizo`.
En la CI, `python scripts/verificar_paquete_lab.py --voladizo paquete-lab/voladizo.json`
verifica 12 combinaciones completas y frecuencias, residuo y mejora modal.
Ejecuta el mismo verificador sobre el JSON local antes de cambiar el workflow.
El verificador no requiere NumPy fuera de la imagen. No atribuyas la
verificación del paquete al Windows Docker Desktop ni al ZIP de una ejecución
anterior que solo verificó la barra rotacional.

## Comprobar la receptancia amortiguada del voladizo fijo

Ejecuta `python -m lab_adrc.respuesta_voladizo --csv respuesta.csv --svg docs/assets/voladizo-respuesta.svg > respuesta.json`
y `python -m unittest discover -s tests -p test_respuesta_voladizo_fem.py -v`.
Verifica las 1203 muestras complejas, H(0) = 18,285714 mm/N, coeficientes
positivos de Rayleigh (ζ = 0,02 en los dos primeros modos cargados)
y equivalencia FEM directo/superposición modal dentro de 0,0001 %.
En 80 g, espera error complejo de aproximadamente 27,50 % con un modo
y 4,39 % con dos; usa la misma banda 0–10 Hz y el mismo C proyectado.
No confundir receptancia fuerza-desplazamiento con movimiento de
la base ni considerar el amortiguamiento sintético como identificado.
Este ensayo separado no cambia el esquema 3 del banco de convergencia.
