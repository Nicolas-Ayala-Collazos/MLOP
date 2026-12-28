# Visor 3D de plantas MLOP

El [banco de dinámica](banco-dinamica.md) reúne los ajustes, las curvas y el
relevo entre agentes en una escena 3D. Esta página describe el visor original.

```sh
docker compose --profile lab up --build lab-adrc
```

Abre **http://localhost:8081/3d**. Cada planta tiene una ruta individual:
`/3d?planta=brazo`, `/3d?planta=bola`, `/3d?planta=pendulo` y
`/3d?planta=cubo`. También puedes cambiar de modelo desde el visor.

- **Cámaras:** isométrica, frontal, trasera, lateral izquierda y derecha,
  superior e inferior, más órbita con arrastre y zoom. El indicador marca X,
  Y y Z; X es el eje del movimiento horizontal y Z apunta hacia arriba.
- **Simulación:** elige el ensayo base o alternativo y reproduce o mueve
  el cursor de tiempo. Puedes comparar los ensayos PD y ADRC del brazo. Desde
  las páginas de control puedes acceder a los parámetros completos y CSV.
- **Qué se ve:** sólidos paramétricos con ancho y espesor, reconstrucción
  del primer modo de flexión cuando existe, y rueda de reacción con marcas
  que giran según la velocidad registrada. El dibujo del cubo usa un marco
  abierto para que puedas ver la rueda desde varios ángulos.

Las cámaras cambian la **visualización**, no las ecuaciones. El simulador
sigue siendo planar con una reconstrucción geométrica 3D; no es un CAD
editable, no calcula contacto tridimensional y no reemplaza Gazebo,
Chrono ni un análisis FEM volumétrico. Las piezas estilizadas del visor no
son planos de fabricación. No se requiere GPU dedicada ni conexión con un
servidor remoto para usar el visor una vez construido el contenedor.

Validación: `node tests/test_escena3d.cjs` prueba las 28 combinaciones
de cámara y planta, las proyecciones superior/inferior y la escala uniforme
de la isométrica. La API y el arranque del contenedor se comprueban en CI.


## Imagen lista para ejecutar (GitHub Packages)

Con Docker Desktop en modo contenedores Linux o Docker Engine en Linux,
puedes descargar la versión pública inicial del laboratorio. No necesitas clonar el repositorio:

```sh
docker run --rm --pull always -p 127.0.0.1:8081:8081 ghcr.io/nicolas-ayala-collazos/mlop-lab:0.1.0
```

Abre http://localhost:8081/3d. El paquete inicial es para Linux amd64 y contiene
el laboratorio web con las cuatro plantas. Su etiqueta de imagen `0.1.0`
identifica el código del [commit 9c92601 del 14 de diciembre de 2026](https://github.com/Nicolas-Ayala-Collazos/MLOP/commit/9c926016732ccab92a42e16d0d584ee1c50ff0dd),
según el [manifiesto publicado](https://github.com/Nicolas-Ayala-Collazos/MLOP/pkgs/container/mlop-lab/1762631574?tag=0.1.0).
No incluye la barra flexible rotacional incorporada posteriormente ni la demo
independiente de ROS 2. La etiqueta de contenedor no es una etiqueta Git.

Para reproducir el contenido del código actual, construye desde la raíz con
`docker compose --profile lab up -d --build lab-adrc`. En esa imagen, el ensayo
nominal de la barra se puede ejecutar sin instalar Python en el host:

```sh
docker compose --profile lab exec -T lab-adrc python -B -m lab_adrc.barra_rotacional --angulo 45 --tiempo-giro 1.5 --carga 0.04 --limite 0.75
```

El JSON debe informar RMS de punta de aproximadamente 16,23 mm (PD) y 9,40 mm
(realimentación modal). Esta ejecución es CLI, no una quinta vista interactiva.
Puedes [ver las curvas del ensayo de referencia sin instalar nada](https://github.com/Nicolas-Ayala-Collazos/MLOP/blob/52dfea6d001c53cd87924ca6d1774326a3ee1b9b/docs/barra-flexible-rotacional.md).
El workflow del laboratorio comprueba el ensayo dentro de la imagen construida
en Linux. Esto no publica un nuevo tag ni demuestra el arranque en Docker Desktop
de Windows o la integración ROS 2/DDS de la barra.

### Descarga temporal de una versión en revisión

Si hay una ejecución exitosa reciente con el artefacto
`mlop-lab-linux-amd64-<commit>`, puedes cargar el archivo Docker probado sin
clonar ni compilar. Sigue [las instrucciones del paquete CI](paquete-lab-ci.md).
El artefacto dura tres días y no reemplaza la etiqueta pública 0.1.0.
