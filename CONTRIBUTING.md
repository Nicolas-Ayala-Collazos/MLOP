# Contribuir / Contributing

Este repositorio es una demo educativa de priorización de tramos eléctricos. Las contribuciones más útiles son ejemplos reproducibles, mejoras a los chequeos de calidad y comparaciones con otros métodos de ranking.

1. Describe el problema, el comportamiento esperado y cómo reproducirlo.
2. Usa solo datos sintéticos. No incluyas coordenadas, activos, clientes, credenciales ni información operativa real.
3. Ejecuta `python -m unittest discover -s tests -v`. Añade una prueba si cambias el comportamiento.
4. Explica qué cambió, qué comprobaste y qué limitaciones quedan.

If reporting in English, include reproduction steps, expected output, and the Python version. Do not attach real utility data.

## Primera contribución / First contribution

[Reproduce la demo en un entorno limpio y comparte el resultado](docs/reproduccion-externa.md), incluso si todo funciona. Un reporte útil distingue el resultado observado de la expectativa.

## Integraciones con ROS 2, Python y Rust

Empieza por el [ejemplo Python ↔ Rust](docs/relevo-ros2-rust.md) y conserva su contrato: misma misión, revisión actual, turno y punto permitido. Distingue un cambio de ruta de un cambio de objetivo. Todo cambio de mensajes o relevo debe incluir un caso normal, un fallo primario y una parada sin relevo.

- Ejecuta la suite Python y las pruebas de Cargo. Para comprobar interoperabilidad, usa ROS 2 Jazzy y verifica que el robot simulado **acepte** órdenes de B en Rust; que el nodo publique no prueba recepción.
- Si cambias el formato, compara los mismos mensajes antes y después. Los bytes de órdenes aceptadas no son todo el tráfico DDS, y no demuestran una mejora en latencia.
- En el PR, indica la versión del commit, entorno, rutas observadas y qué no se probó. Usa solo simulación; no conectes actuadores ni publiques datos operativos.

## Skills reutilizables del repo

Usa [`mlop-verificar-mision`](.agents/skills/mlop-verificar-mision/SKILL.md) para protocolo, movimiento y documentación; usa [`mlop-probar-relevo-ros2`](.agents/skills/mlop-probar-relevo-ros2/SKILL.md) para el ensayo entre Python y Rust. Antes de crear otra skill, comprueba si una de estas puede incorporar el caso como un paso reproducible.
