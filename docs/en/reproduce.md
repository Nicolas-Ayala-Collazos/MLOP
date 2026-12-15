# Reproduce MLOP and share what you saw

[Leer en español](../reproduccion-externa.md)

MLOP tests how agents coordinate during a simulated robot mission. The degree dialect keeps each agent's forecast apart from what it actually confirmed. A report from a clean machine is the most useful first contribution, even when everything works.

## Test session

1. Clone this repository and note the commit with `git rev-parse --short HEAD`.
2. Follow the [quick start](../../README.md#run-the-tests) with Python 3.12.
3. Run `python src/demo_agentes.py`. The normal demo should confirm `0°, 90°, 180°`, in that order.
4. Run `python src/demo_agentes.py --perfil estres` and compare `reports/predicciones_grados.jsonl` with `reports/mensajes_grados.jsonl`. Copy what you want to keep first: both files are overwritten on each run.
5. If you have ROS 2 Jazzy and Rust, run the [cross-process handover](ros2-rust-handover.md) and note the route and the accepted orders.
6. Run `python -m unittest discover -s tests -v`.
7. Open a [reproduction report](https://github.com/Nicolas-Ayala-Collazos/MLOP/issues/new?template=reproduccion.yml) with your OS, Python version, commit, commands, result and one concrete difficulty or improvement. If you could not finish, say which step failed first.

Don't include work files, credentials, personal paths or data from real installations. A volunteer report is evidence of one run, not proof of wide adoption.

## What this demo does not prove

It does not drive physical equipment and it is not an integration with LLM agents. The prediction percentages come from a toy history. To compare changes, keep the same scenario and say what you modified.
