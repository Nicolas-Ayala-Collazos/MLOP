# Brazo robótico

La animación ilustra la misma idea que el [relevo en ROS 2](relevo-ros2-rust.md) con otra tarea: mover una pieza desde la estación azul hasta la verde.

1. **A** recoge la pieza y la levanta.
2. Al perderse el enlace, el brazo mantiene la posición.
3. **B** confirma la posición antes de retomar. La estación de destino no cambia.
4. El brazo deposita la pieza en la estación verde.

Es una escena 3D con posiciones animadas, no una prueba física ni una integración de Blender con ROS 2. Para comprobar el intercambio de mensajes Python ↔ Rust, usa la [demo de ROS 2 Jazzy](relevo-ros2-rust.md).

Para ver cómo se mantendría la posición ante una carga, corre el [experimento de ADRC sobre una articulación simulada](adrc-brazo.md). El GIF no muestra resultados del controlador.

## Reproducir el GIF

Desde la raíz, con Blender (probado en 4.3.2), Python con Pillow y la fuente DejaVu Sans:

```bash
blender -b -t 5 --python scripts/render_brazo_blender.py -- /tmp/mlop-arm
python scripts/empaquetar_brazo_gif.py /tmp/mlop-arm docs/assets/relevo-brazo-blender.gif
```

Blender guarda en la carpeta de salida la escena editable `brazo-mlop.blend` y los fotogramas PNG. El segundo comando agrega los rótulos y arma el GIF.
