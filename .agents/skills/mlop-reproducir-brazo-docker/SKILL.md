---
name: mlop-reproducir-brazo-docker
description: Reproduce y verifica el brazo simulado MLOP con Docker, ROS 2 Jazzy, Rust por DDS y ADRC. Úsala al revisar el visor STL, el arranque de la descarga, la función de transferencia o el resultado de relevo y aislamiento; no configura hardware.
---

# Reproducir y verificar el brazo MLOP

- Lee [arranque Docker](../../../docs/docker-brazo.md) para la experiencia de descarga y [manual técnico](../../../docs/aplicacion-adrc-agentes.md) para el modelo y las señales.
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
