# Un mismo movimiento entre Python y Rust por ROS 2

En este ejemplo, **el agente A y el robot simulado usan Python/rclpy**. El **agente B corre en un proceso Rust nativo** con [ros2-client y RustDDS](https://github.com/Atostek/ros2-client). No hay un puente de stdin ni una traducción a otro protocolo. Ambos lenguajes usan `std_msgs/msg/String` en los mismos tópicos DDS: `/mlop_sim/m<ID>/estado` y `/mlop_sim/m<ID>/orden`.

| Dato | Qué conserva |
| --- | --- |
| Estado Python → Rust | Misión, revisión, posición, turno, grado y meta. |
| Orden Rust → Python | Arreglo compacto `[mision, revision, agente, waypoint]`. El tópico solo representa órdenes 90°. |
| Confirmación de relevo | B puede preparar el desvío al llegar al cruce, pero solo ordena si recibe turno B y fallo 270°. |

Comandos para Ubuntu 24.04 con ROS 2 Jazzy y Cargo:

```bash
# Terminal 1: Rust
export ROS_DOMAIN_ID=41
cargo run --manifest-path examples/ros2/rust_relevo/Cargo.toml -- abcd0123
```

```bash
# Terminal 2: ROS 2 Jazzy
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=41 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
python3 examples/ros2/relevo_nodos.py --escenario fallo --agente-b-externo --mision abcd0123 --timeout 35
```

Usa un ID nuevo si vuelves a lanzar la prueba en el mismo dominio. No corras ambos ejemplos con el mismo ID al mismo tiempo. El informe debe mostrar `inicio → cruce → desvio → meta` y `ordenes_b_aceptadas: 2`. Con `--escenario aislado`, el robot se detiene en el cruce y `ordenes_b_aceptadas: 0`. El orden de arranque no autoriza a B: el robot publica periódicamente y B solicita el siguiente paso solo con una revisión confirmada. Las órdenes antiguas o para otra misión se descartan. Esto es coordinación de movimiento simulado, no un protocolo para controlar hardware ni una autenticación de nodos.

Ejecuta `cargo test --manifest-path examples/ros2/rust_relevo/Cargo.toml` para probar la lógica de B sin un robot. La integración de GitHub Actions hace las dos corridas mixtas en Jazzy y comprueba las órdenes aceptadas, no solo que Rust pueda publicarlas.
