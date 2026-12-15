# Download and watch the MLOP arm

[Leer en español](../docker-brazo.md)

1. [Download the repository ZIP](https://github.com/Nicolas-Ayala-Collazos/MLOP/archive/refs/heads/main.zip) and unzip it.
2. With Docker and Compose running, open a terminal in the folder that contains `compose.yaml`.
3. Run:

```bash
docker compose up --build
```

4. Open [http://localhost:8080](http://localhost:8080). The first build downloads images, ROS 2 dependencies and Rust crates. You don't need ROS 2, Rust, Gazebo or RViz on the host.

The 3D viewer reads the package's STL meshes and the angle measured by the ROS 2 node; it is not the Blender GIF. If the mission already finished, press **Repetir misión** (replay mission). The view is read-only, and the published port only listens on your machine by default.

## Change the scenario

The first run uses `fallo` (failure): A hands over the turn and Rust completes two confirmed steps. To see that the robot does not move when B has no authorization, stop the first run and switch to `aislado` (isolated):

**Windows PowerShell**
```powershell
$env:MLOP_ESCENARIO = "aislado"
docker compose up --force-recreate
```

**Linux/macOS**
```bash
MLOP_ESCENARIO=aislado docker compose up --force-recreate
```

You can also use `normal` to watch A's route without a handover. In isolation the expected path is `inicio → cruce` (start → junction), and the viewer should show zero confirmed Rust orders. To stop and remove the container: `docker compose down`.

If port 8080 is taken, set `MLOP_PUERTO=8081` in your terminal and open the new port. If the viewer says **Sin señal de ROS 2** (no ROS 2 signal), check `docker compose logs brazo`. The automated test uses Linux x86-64; native ARM is not claimed.
