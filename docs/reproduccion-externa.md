# Reproduce MLOP y comparte lo que observaste

MLOP prueba cómo se coordinan agentes durante una misión de un robot simulado. El dialecto de grados separa el pronóstico de lo que cada agente confirmó.

## Sesión de prueba

1. Clona este repositorio y anota el commit con `git rev-parse --short HEAD`.
2. Sigue el [inicio rápido](../README.es.md#reproduce-la-demo) en Python 3.12.
3. Corre `python src/demo_agentes.py`. La demo normal debería confirmar `0°, 90°, 180°`, en ese orden.
4. Ejecuta `python src/demo_agentes.py --perfil estres` y compara `reports/predicciones_grados.jsonl` con `reports/mensajes_grados.jsonl`. Copia primero lo que quieras conservar de cada ejecución: ambos archivos se sobrescriben.
5. Si tienes ROS 2 Jazzy y Rust, ejecuta el [relevo entre procesos](relevo-ros2-rust.md) y anota la ruta y las órdenes aceptadas.
6. Corre `python -m unittest discover -s tests -v`.
7. Abre un [reporte de reproducción](https://github.com/Nicolas-Ayala-Collazos/MLOP/issues/new?template=reproduccion.yml) y comparte sistema operativo, Python, commit, comandos, resultado y una dificultad o mejora concreta. Si no pudiste terminar, indica el primer paso que falló.

No incluyas archivos de trabajo, credenciales, rutas personales ni datos de instalaciones reales. Un reporte voluntario de terceros es evidencia de una ejecución, no prueba que el proyecto esté ampliamente adoptado.

## Qué no prueba esta demo

No controla equipos físicos ni representa una integración con agentes LLM. Los porcentajes de predicción proceden de un historial de juguete. Para comparar cambios, conserva el mismo escenario y especifica qué modificaste.
