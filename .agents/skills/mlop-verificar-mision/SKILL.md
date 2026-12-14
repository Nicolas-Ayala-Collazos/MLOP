---
name: mlop-verificar-mision
description: Reproduce MLOP robot mission scenarios and verify route recovery, packet loss, stop conditions, and graph/tensor token comparisons.
---

# Verificar una misión MLOP

Use this when changing the movement simulator, communication codec, or their diagrams and measured results. Run from the MLOP repository root after installing `requirements.txt` on Python 3.12. On Windows enable `PYTHONUTF8=1` for captured output.

1. Read [the mission flow](../../../docs/flujo-mision.md) to distinguish robot pose, confirmed pose, and codec state.
2. Reproduce the healthy and degraded cases before changing their claims:
   - `python examples/ros2/movimiento.py --escenario ack_perdido`: B must confirm the new pose before selecting the alternate route and reaching the same goal.
   - `python examples/ros2/lenguaje_grafo.py --integrado --perder-paquete 10`: the missing movement order is retransmitted and the simulated robot reaches the goal.
   - Repeat with `--sin-reintento`: the robot stays at the crossing and does not confirm arrival.
3. Run `python -m unittest discover -s tests -v` after changes. If a change moves event order, choose the dropped packet by finding the relevant action and caller, not by copying an obsolete sequence number.
4. For compression changes, run `python examples/ros2/lenguaje_grafo.py`. Compare verbose JSON, compact explicit codes, and compact predictive codes for the same trace. Report bytes and tokens separately, identify the tokenizer if counted, and do not silently include retransmissions in only one baseline.
5. Record the tested commit, scenario, exact command, observed decision and what was not tested. Never turn optional ROS 2 visualization into a claim of verified ROS runtime or hardware control.
