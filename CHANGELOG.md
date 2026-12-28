# Changelog

All notable changes to MLOP are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Code of conduct, English/Spanish issue and pull request templates, and `CITATION.cff` so GitHub shows "Cite this repository".
- English versions of the reproduction guide, the Python ↔ Rust handover guide and the Docker arm guide in `docs/en/`.
- Rotating flexible-bar simulation: nominal comparison, unknown-payload duration sweep, CSV/JSON/SVG evidence, and RK4 time-step consistency (#20). [Reference results](https://github.com/Nicolas-Ayala-Collazos/MLOP/blob/52dfea6d001c53cd87924ca6d1774326a3ee1b9b/docs/barra-flexible-rotacional.md) and [CI on the integrated source](https://github.com/Nicolas-Ayala-Collazos/MLOP/actions/runs/51823317123).

- Temporary runnable Linux amd64 Docker archive, verified by save/load and the nominal bar CLI; no registry publication.

### Fixed
- Preserve LF checkout for shell scripts and Dockerfiles on Windows (#23).
- Run relay CI when the shared Python ↔ Rust core changes (#21).
- Include pinned NumPy in the lab image and check nominal flexible-bar metrics in the rebuilt container; clarify source versus image version.

### Changed
- Clarified project maintenance and AI assistance in both READMEs (#24).

## Initial project milestones and container 0.1.0

The published Linux amd64 container `mlop-lab:0.1.0` dates to December 14, 2026.
Its [manifest](https://github.com/Nicolas-Ayala-Collazos/MLOP/pkgs/container/mlop-lab/1762631574?tag=0.1.0)
identifies source commit [9c92601](https://github.com/Nicolas-Ayala-Collazos/MLOP/commit/9c926016732ccab92a42e16d0d584ee1c50ff0dd).
No Git source tag or GitHub release named `v0.1.0` is established.
The milestones below describe early project history, not the exact contents of
that container.

### Added
- Browser 3D dynamics workbench on GitHub Pages: arm, ball on flexible beam, double pendulum and reaction-wheel cube, running Python in WebAssembly (#15, #12, #11).
- ADRC, GPI, PID and state feedback with ESO, Luenberger and Kalman observers, plus open/closed-loop and eigenvalue guides (#10, #11).
- `mlop_brazo` package: parametric OpenSCAD arm, URDF, ROS 2 Jazzy node, ADRC joint and Rust takeover (#8).
- One-command Docker demo with a read-only 3D viewer of the Python → Rust handover (#9).
- Python agent and native Rust agent (`ros2-client` over DDS) coordinating the same ROS 2 topics, with CI that checks accepted orders (#7).
- Bounded review that stops the mission when a message contradicts the goal or the authorized route (#6).
- Simulated inspection robot with loss-tolerant predictive messages (#4), degree dialect lab on a synthetic radial network (#1).
- Linux and Windows CI (#3), external reproduction guide and issue template (#2), Codex skills for mission and handover checks (#5).
- English-first README with demo GIF and one-command start (#13).

[Unreleased]: https://github.com/Nicolas-Ayala-Collazos/MLOP/compare/9c926016732ccab92a42e16d0d584ee1c50ff0dd...main
