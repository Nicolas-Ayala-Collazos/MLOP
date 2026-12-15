# One motion shared by Python and Rust over ROS 2

[Leer en español](../relevo-ros2-rust.md)

In this example, **agent A and the simulated robot use Python/rclpy**. **Agent B runs in a native Rust process** with [ros2-client and RustDDS](https://github.com/Atostek/ros2-client). There is no stdin bridge and no translation to another protocol. Both languages use `std_msgs/msg/String` on the same DDS topics: `/mlop_sim/m<ID>/estado` and `/mlop_sim/m<ID>/orden`.

| Data | What it carries |
| --- | --- |
| State Python → Rust | Mission, revision, position, turn, degree and goal. |
| Order Rust → Python | Compact array `[mission, revision, agent, waypoint]`. The topic only carries 90° orders. |
| Handover confirmation | B may prepare the detour when the robot reaches the junction, but only sends orders after it receives turn B and a 270° failure. |

Commands for Ubuntu 24.04 with ROS 2 Jazzy and Cargo:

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

Use a new ID if you run the test again on the same domain, and don't run both examples with the same ID at once. The report should show `inicio → cruce → desvio → meta` (start → junction → detour → goal) and `ordenes_b_aceptadas: 2`. With `--escenario aislado` (isolated), the robot stops at the junction and `ordenes_b_aceptadas: 0`.

Start order does not authorize B: the robot publishes periodically, and B only requests the next step with a confirmed revision. Stale orders, or orders for another mission, are discarded. This is coordination of simulated motion, not a protocol for controlling hardware or authenticating nodes.

Run `cargo test --manifest-path examples/ros2/rust_relevo/Cargo.toml` to test B's logic without a robot. The GitHub Actions integration runs both mixed scenarios on Jazzy and checks the accepted orders, not only that Rust can publish them.
