# MLOP: Lightweight Messaging and Predictive Orchestration

[![Python tests](https://github.com/Nicolas-Ayala-Collazos/MLOP/actions/workflows/tests.yml/badge.svg)](https://github.com/Nicolas-Ayala-Collazos/MLOP/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![ROS 2 Jazzy](https://img.shields.io/badge/ROS%202-Jazzy-22314E)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![Rust](https://img.shields.io/badge/rust-2024-B7410E)

Try the [rotating flexible bar](docs/barra-flexible-rotacional.md) to compare base PD with modal feedback and export tip-position, flex and torque plots.

[Leer en español](README.es.md)

> **Start here:** [Watch the arm with Docker](docs/en/docker-arm.md) · [ROS 2 Jazzy demo: Python ↔ Rust](docs/en/ros2-rust-handover.md) · [Handover diagram](docs/flujo-mision.md) · [Help test it](#help-test-mlop) · [Cite](#cite-mlop)

**[Open the 3D simulator in your browser](https://nicolas-ayala-collazos.github.io/MLOP/)** · [Feedback curves](https://nicolas-ayala-collazos.github.io/MLOP/lazos.html) · [Spanish manual](https://nicolas-ayala-collazos.github.io/MLOP/manual.html) · [224 trials](https://nicolas-ayala-collazos.github.io/MLOP/ensayos.html)

Pick the arm, ball on beam, double pendulum or reaction-wheel cube. Change a load or gain and press **Simular ensayo**. The default example opens immediately. New trials run on your device using Python in WebAssembly. Share the resulting URL or export the data. The browser simulates agent handover. Use the [local ROS 2 setup](docs/banco-ros2.md) for real DDS messages.

**[Try the arm handover at 2 s](https://nicolas-ayala-collazos.github.io/MLOP/?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO)** and compare ADRC, GPI, PID and state feedback. To run the same trajectory over DDS, run `docker compose --profile ros2 up -d banco-ros2` and open [the local trial](http://127.0.0.1:8082/banco?planta=brazo&trayectoria=puntos&estrategia=comparar&referencia=ADRC%2FESO). The [trajectory and strategy guide](docs/trayectorias-ros2.md) covers waypoint imports, ROS 2 messages and training the k-NN agent on your own trials.

**What should a robot do when the agent driving it loses its link mid-mission?** MLOP is a reproducible ROS 2 Jazzy lab where a Python agent and a native Rust agent hand over a simulated robot mission. The backup agent confirms the robot's position before taking a detour, and stops the robot if it can't. No hardware, GPU or API key needed.

![Simulated robot: A loses the link at the junction. If B confirms the position, it takes the detour to the same goal. If it can't confirm it, the robot stays put.](docs/assets/relevo-robot-ros2.gif)

Teaching animation generated from two runs of the Python simulation; it is not a hardware recording or a DDS test. To repeat the real message exchange, follow the [Python ↔ Rust demo on ROS 2 Jazzy](docs/en/ros2-rust-handover.md).

## Who is it for

- **Students and teachers of ROS 2 and control:** a no-install browser lab with ADRC, PID, observers and four plants, plus a manual in Spanish.
- **Rust in robotics:** a small, tested example of a native Rust node (`ros2-client`) taking over from a Python node on ROS 2 Jazzy, checked in CI.
- **Multi-agent and fault-tolerance research:** a reproducible way to test what a backup agent may do when the link drops, and when it must stop.

## Try it in one command

With Docker and Compose running, from the repository root:

```bash
docker compose up --build
```

Open http://localhost:8080 to watch the 3D arm and the Python to Rust handover. You don't need ROS 2, Rust or any hardware installed. Details and scenarios: [run the arm with Docker](docs/en/docker-arm.md).

![Docker viewer: Python (blue) moves the arm, then Rust (green) takes over through DDS and confirms two steps until the arm reaches 60°.](docs/assets/visor-brazo-ros2.gif)

What you see at http://localhost:8080 during the default `fallo` run. The frames come from the viewer's own drawing code fed with the telemetry of a real container run (ROS 2 Jazzy node plus the Rust agent over DDS). Simulation only; no motors are connected.

## What's inside

- **Degree dialect:** agents pass the turn with compact messages, such as `90°` for "capture validated".
- **Auditable forecast:** a small tensor predicts the next degree and logs the prediction apart from the real confirmation.
- **Route testing:** the [link lab](docs/red-comunicacion.md) compares direct link, backup and isolation.
- **Interoperability:** agent A and the simulated robot run in Python; agent B runs native Rust (the `ros2-client` crate over DDS) on the same ROS 2 Jazzy topics.
- **Review:** a message can't change the goal or contradict the authorized route. An explicit resend is requested; if the deviation persists, the simulation stops.
- **Mission handover:** in the [robot demo](examples/ros2/README.md), agent B recovers the position and completes the detour without acting on unconfirmed predictions.

## The same handover with a robotic arm

![3D arm: A picks up a part, the arm pauses when the link is lost, and B confirms the position before dropping the part at the green station.](docs/assets/relevo-brazo-blender.gif)

[Scene rendered in Blender and steps to regenerate the GIF](docs/brazo-blender.md). It is an animation of the concept; it does not drive a real arm or run ROS 2.

[ADRC on a simulated joint](docs/adrc-brazo.md): compares how far the joint drifts under load and why the local controller doesn't decide the handover.

## Arm package: CAD, ROS 2, ADRC and Rust

[mlop_brazo](docs/paquete-brazo.md) bundles a parametric OpenSCAD design, the URDF model and a ROS 2 Jazzy node that publishes the position of a simulated joint. The Rust agent uses DDS to take over; the local ADRC controller confirms each move before advancing to the next point.

The Docker viewer shows the package meshes in 3D with the angle measured in the simulation. See the [plant, ADRC and agents manual](docs/aplicacion-adrc-agentes.md) and the [skill to reproduce the demo](.agents/skills/mlop-reproducir-brazo-docker/SKILL.md).

To study the controller step by step: [ADRC from scratch, loops and eigenvalues](docs/adrc-desde-cero.md).

## Interactive ADRC lab

The [3D dynamics workbench](docs/banco-dinamica.md) simulates the arm, ball on a
flexible beam, double pendulum and reaction-wheel cube. Compare controllers under
the same loads, tune both agents and inspect the handover trace. Run
`python -m lab_adrc.servidor` and open [the workbench](http://127.0.0.1:8081/banco).
For actual ROS 2 messages, run `docker compose --profile ros2 up banco-ros2` and
open [the Jazzy version](http://127.0.0.1:8082/banco).

### From plant dynamics to feedback

Explore [open and closed loops for each plant](docs/lazos-control.md) in Spanish.
The [interactive guide](http://127.0.0.1:8081/lazos) shows step responses,
transfer functions and their coefficients. Follow the [ESO walkthrough](docs/implementacion-eso.md)
to check one observer update by hand and see how saturation affects the handover.
For an offline copy, run `python -m lab_adrc.lazos --html reports/lazos-control.html`.

Compare ADRC, GPI, PID and state feedback with ESO, Luenberger and Kalman
observers. The [controller and observer guide](docs/control-observadores.md)
includes reproducible tests and a [one vs. two sensor pendulum experiment](http://127.0.0.1:8081/banco?planta=pendulo&controlador=GPI&observador=Kalman%20FEM%202&referencia=GPI/Kalman%20FEM&ruido=0.02&fuerza=0.02&senal=flexion1).

### Original single-joint experiment

Compare PD and ADRC on a simulated rigid arm. Tune load, gravity, viscosity, disturbance and control parameters; review the curves and download the CSV. From the root: `docker compose --profile lab up --build lab-adrc` and open `http://localhost:8081`. [Guide and experiments](docs/lab-adrc.md).

## Why MLOP?

**Lightweight Messaging** because agents exchange short codes without losing the information they need. **Predictive Orchestration** because a graph limits the valid transitions and a tensor anticipates the next action, without replacing the receiver's confirmation. If the channel drops, the backup agent verifies the state before resuming or stopping the mission.

**MLOP is not an abbreviation of MLOps** (*Machine Learning Operations*). It focuses on communication between agents, not on operating machine learning models.

## Run the tests

Python 3.12. From the repository root (on Windows, set `$env:PYTHONUTF8 = "1"` before running the tests):

```bash
python -m venv .venv
# Activate it: Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The Python simulation works without installing ROS 2. To test the real message exchange between Python and Rust processes, follow the [ROS 2 Jazzy guide](docs/en/ros2-rust-handover.md).

## Quick demo: recover an order or stop

```bash
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10
python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10 --sin-reintento
```

In the first case the order is retransmitted and agent B takes the simulated robot to the goal. In the second the lost order is not executed and the robot stays at the junction. **The mission runs as a Python simulation**; the optional ROS 2 adapter lets you observe it, it does not control a real robot.

On a synthetic 14-message trace, measured with `o200k_base`, the size went from **689 tokens** (original JSON) to **322** (compact codes) and **296** (predictive compression), not counting retransmissions. To repeat the count, optionally install `tiktoken` and run `python examples/ros2/lenguaje_grafo.py`. It is not an estimate of savings for other models or missions.

## Agent communication: degree dialect

Run `python src/demo_agentes.py` to follow a fictional capture with three local roles: generator, validator and prioritizer. They pass the turn with **0° → 90° → 180°**; **270°** stops the run when a stage fails. The result is written to `reports/mensajes_grados.jsonl` for review. A small tensor estimates the next degree before each stage; the forecast goes to `reports/predicciones_grados.jsonl` and does not replace the confirmed message. These are deterministic roles, not LLM agents.

See the [dictionary and message format](docs/dialecto-grados.md) so another implementation can speak the same dialect.

## Communication test on a fictional network

`python src/simular_red.py` simulates the path of messages between agents, removes logical links and tests the backup. A tensor records deliveries, route losses and steps not attempted; its counts help choose a policy for the next run. See [scenarios, diagram and results](docs/red-comunicacion.md). Times and failures are simulated.

## Robotics example with ROS 2

A fictional inspection robot shows how to publish communication network events on a ROS 2 topic and watch the backup or the logical stop. Follow the [inspection example](examples/ros2/README.md); it includes a dry mode without ROS 2.

## Codex skills

A **skill** is a guide Codex can reuse when working in this repository. It is not a ROS 2 node and doesn't run by itself. The guides live in `.agents/skills/` and can be reviewed like any other code file.

| Skill | When to use it |
| --- | --- |
| [`mlop-verificar-mision`](.agents/skills/mlop-verificar-mision/SKILL.md) | When you change the motion, the message contract or the codec. Repeats losses, retries and stops, and separates predictions from confirmed facts. |
| [`mlop-probar-relevo-ros2`](.agents/skills/mlop-probar-relevo-ros2/SKILL.md) | When you change the handover between Python and Rust. Explains how to run both processes with Jazzy and check the orders the simulated robot accepts. |

From the repo root, in Codex CLI you can invoke one by name, for example: `$mlop-probar-relevo-ros2 Check the handover and the stop on isolation.` Follow the [example steps](docs/en/ros2-rust-handover.md) if you prefer to run the test by hand.

## Help test MLOP

> [!TIP]
> **Call for testers.** Run the demo on your own machine and [share the result](docs/en/reproduce.md), even if everything works. Reports from Windows, macOS, ARM boards and other ROS 2 setups are the most useful right now.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) to reproduce a problem or propose an improvement using only synthetic examples. Issues labeled [good first issue](https://github.com/Nicolas-Ayala-Collazos/MLOP/labels/good%20first%20issue) are a good place to start. Please follow the [code of conduct](CODE_OF_CONDUCT.md).

Most of the detailed docs are in Spanish; issues and pull requests in English or Spanish are welcome.

## Maintainer and AI assistance

Nicolás Ayala Collazos maintains MLOP and sets its technical direction. AI tools, including OpenAI Codex, assist with design, documentation, and examples. The project uses reproducible simulations and automated tests to check changes.

## Cite MLOP

If MLOP helps your course or research, use the **Cite this repository** button on GitHub or the [CITATION.cff](CITATION.cff) file. Release notes are in the [changelog](CHANGELOG.md).

## License

[MIT](LICENSE)
