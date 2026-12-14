# MLOP Brazo: una articulación de banco

El CAD define dos piezas editables, ROS 2 publica y visualiza el ángulo, ADRC controla la articulación simulada y Rust toma el relevo como agente B mediante DDS. El nodo solo publica estados simulados; no abre puertos de hardware ni manda potencia a motores.

| Parte | Dónde está |
| --- | --- |
| CAD paramétrico | [OpenSCAD](../ros2_ws/src/mlop_brazo/cad/brazo.scad) |
| Mallas listas para abrir | [Base STL](../ros2_ws/src/mlop_brazo/meshes/base.stl), [brazo STL](../ros2_ws/src/mlop_brazo/meshes/brazo.stl) |
| Modelo de ROS 2 | [URDF](../ros2_ws/src/mlop_brazo/urdf/brazo.urdf) y [paquete](../ros2_ws/src/mlop_brazo) |
| Control local | [Comparación PD/ADRC](adrc-brazo.md) |
| Agente B | [Rust](../examples/ros2/rust_relevo) |

La base mide **80 × 70 mm**. El eje de giro queda a **48 mm** del plano de montaje y el brazo tiene **100 mm** entre centros. El CAD usa milímetros y el URDF escala las mallas a metros. Son piezas de encaje, no un diseño validado para carga. Si editas la altura del eje o el ancho de la base, actualiza el URDF y vuelve a exportar las mallas.

## Verlo en el navegador con Docker

Si solo quieres descargar y ver el robot, usa el [arranque Docker](docker-brazo.md). Para editar el controlador o reproducir su derivación, consulta el [manual de aplicación](aplicacion-adrc-agentes.md).

## Ejecutar en Ubuntu 24.04 con ROS 2 Jazzy

Instala [ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html), `python3-colcon-common-extensions`, `ros-jazzy-robot-state-publisher` y Rust estable compatible con edición 2024. Desde la raíz:

```bash
source /opt/ros/jazzy/setup.bash
cd ros2_ws
colcon build --packages-select mlop_brazo
source install/setup.bash
cd ..
cargo build --manifest-path examples/ros2/rust_relevo/Cargo.toml
```

En la primera terminal, arranca el agente B. En la segunda, carga Jazzy y `ros2_ws/install/setup.bash` desde la raíz y levanta el brazo:

```bash
# Terminal 1
export ROS_DOMAIN_ID=41
./examples/ros2/rust_relevo/target/debug/mlop-ros2-relevo abcd1234
# Terminal 2
export ROS_DOMAIN_ID=41
ros2 launch mlop_brazo brazo.launch.py escenario:=fallo mision:=abcd1234 resumen:=/tmp/mlop-brazo.json
```

En RViz, usa `base_link` como marco fijo y agrega **RobotModel** leyendo `/robot_description`. También puedes observar `/joint_states`, `/tf` y el resumen JSON.

- **Normal:** A lleva la articulación por los puntos directos.
- **Fallo:** B retoma desde el punto confirmado. El simulador solo cuenta una orden como completada cuando el ángulo llega al objetivo.
- **Aislado:** no se autoriza a B y no se avanza del cruce. Si el escenario permite a B pero el proceso Rust no aparece, el simulador detiene la misión tras 4 s simulados sin una orden válida.

## Exportar y preparar la maqueta física

```bash
cd ros2_ws/src/mlop_brazo
openscad --export-format binstl -D 'pieza="base"' -o meshes/base.stl cad/brazo.scad
openscad --export-format binstl -D 'pieza="brazo"' -o meshes/brazo.stl cad/brazo.scad
```

1. **Primero, encaje manual sin motor.** Revisa holguras del eje y recorrido con el brazo descargado. La base aún no incluye fijación para un motor concreto.
2. **Luego, sensor y banco protegido.** Selecciona un actuador según la carga, con encoder, límites físicos, corte de alimentación independiente y prueba a baja energía. Los límites en URDF no protegen el equipo.
3. **Finalmente, adaptador de hardware.** Sustituye la planta simulada por el encoder y su driver supervisado sin mover el lazo de posición a través de la red. El agente Rust sigue emitiendo objetivos discretos. El protocolo de simulación no autentica emisores y no debe conectarse directamente a un motor. Los esfuerzos y ganancias de esta demo son normalizados.

No hay todavía un driver físico. Para diseñar el montaje específico se necesitan el modelo del motor y encoder, el tipo de eje y la carga prevista.
