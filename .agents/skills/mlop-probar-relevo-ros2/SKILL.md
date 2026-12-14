---
name: mlop-probar-relevo-ros2
description: Reproduce MLOP's three-node ROS 2 Jazzy simulated move, validate A/B failover, and compare explicit JSON with compact degree orders.
---

# Probar el relevo ROS 2 de MLOP

Use [the three-node demo](../../../docs/relevo-ros2.md) for the setup and commands. Work on the simulated robot only; the demo must not send to a real robot or motor topic.

- Run the core tests first: `python -m unittest discover -s tests -p test_relevo_core.py -v`.
- In Jazzy, repeat `normal`, `fallo` and `aislado` with both wire formats. Compare the same scenario, confirm the route and terminal state each time, and retain the measured recovery time and bytes. Optional token counts apply only to the order payload with the documented tokenizer.
- In a failover, check that B prepared rather than issued the backup plan before `270°`, that the original goal stayed fixed, and that a stale or wrong-agent order cannot move the simulated base.
- For timing claims compare with and without `--sin-prevision` using the same format and report repeated runs and the environment; compare medians and show variation rather than assuming shorter packets make movement faster. No real-hardware or cross-host claims unless tested separately.
