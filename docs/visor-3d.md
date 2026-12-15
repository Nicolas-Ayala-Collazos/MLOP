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
descarga la versión pública del laboratorio. No necesitas clonar el repositorio:

```sh
docker run --rm --pull always -p 127.0.0.1:8081:8081 ghcr.io/nicolas-ayala-collazos/mlop-lab:0.1.0
```

Abre http://localhost:8081/3d. El paquete inicial es para Linux amd64 y contiene
el laboratorio web con las cuatro plantas. No contiene la demo independiente
de ROS 2 ni instala hardware. GitHub Actions prueba la imagen y publica una
versión explícita; puedes seguir compilando desde el código con Compose.
