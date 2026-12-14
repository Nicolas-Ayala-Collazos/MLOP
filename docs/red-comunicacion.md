# Laboratorio: comunicación como red eléctrica radial

Cada agente es un **nodo** y cada canal lógico es un **tramo**. El relé de respaldo es un repetidor de mensajes. Los retardos se inventaron para comparar rutas: no modelan corriente, admitancias, protecciones ni dispositivos reales.

```mermaid
flowchart LR
  G[Generador] -->|0°| V[Validador]
  V -->|90° · 2 ms| P[Priorizador]
  V -. respaldo · 3 ms .-> B[Relé]
  B -. respaldo · 3 ms .-> P
  P -->|180°| R[Revisor]
```

| Prueba | Mensaje de 90° | Qué hace el flujo |
| --- | --- | --- |
| Normal | Entregado por el enlace directo en 2 ms simulados | Continúa a 180°. |
| Enlace directo fuera, sin respaldo | Sin ruta | Registra 270° localmente y no emite 180°. |
| Enlace directo fuera, con respaldo | Validador → relé → priorizador, 6 ms simulados | Continúa a 180°. |
| Priorizador aislado de la etapa anterior | Sin ruta aun con respaldo | Registra 270° localmente y no emite 180°. |

El respaldo transporta el mismo mensaje de 90°: no lo reemplaza, inventa ni lo cuenta dos veces. Si no existe ruta, **270° queda en el registro local**, no se reporta como entregado al revisor. Ninguna de estas pruebas actúa sobre una red real.

## Grafo, tensor y realimentación

- El **grafo** decide si hay camino y calcula el retardo de la ruta.
- El **tensor de resultados**, de forma **3 × 2 × 3 × 3**, guarda conteos por **escenario × política de enrutamiento × grado × resultado**.
- De esas observaciones se obtiene una tasa de entrega por grado. Si la etapa no se intentó, queda `null`: no equivale a una falla de entrega. A partir de los conteos de entrega de **90°**, la realimentación estima qué política tiene más probabilidad de entregarlo en la siguiente ronda del **mismo escenario**. Usa (entregas + 1) / (intentos + 2), y si empatan prefiere la ruta directa. Luego ejecuta esa ronda y registra el resultado por separado. Esto elige respaldo tras perder el enlace directo, pero no inventa una entrega cuando ambas rutas están cortadas. No altera los mensajes confirmados ni reentrena en línea el tensor de pronóstico de Grados v1.

Ejecuta `python src/simular_red.py` desde la raíz, después de instalar las dependencias. El informe queda en `reports/grafo_comunicacion.json`. Los escenarios y retardos son deterministas: repetirlos no crea evidencia independiente ni mide confiabilidad real.
