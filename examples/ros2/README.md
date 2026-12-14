# Ejemplo ROS 2: robot de inspección de tramos

Imagina un robot terrestre en una pista de práctica. La cámara captura una **etiqueta ficticia** de un tramo, el validador revisa la captura y el supervisor deja el informe para una persona. Este ejemplo representa esos pasos con eventos sintéticos: no hay cámara real, Gazebo, control de motores ni conexión a una subestación.

| Rol del protocolo | En un proyecto ROS 2 | Grado que confirma |
| --- | --- | --- |
| Generador | Nodo de percepción: captura de la etiqueta | 0° |
| Validador | Nodo de revisión: captura válida | 90° |
| Priorizador | Nodo supervisor: informe listo para revisar | 180° |
| Registro local del simulador | Sin ruta para entregar el mensaje | 270° local; no es una recepción |

**Qué ejecuta este ejemplo:** un nodo ROS 2 publica la traza del simulador en `/mlop/inspeccion/eventos` (`std_msgs/msg/String` con JSON); otro nodo la observa. El grafo decide si el mensaje ficticio siguió la ruta directa o el relé. El estado **sin ruta** es generado en la aplicación; ROS 2 transporta esa observación, **no se corta DDS**. Recibir una observación de que el mensaje falló no equivale a recibir el mensaje original. El nodo monitor no comanda al robot.

## Pruébalo sin ROS 2

Tras instalar las dependencias de MLOP, desde la raíz:

```bash
python examples/ros2/inspeccion.py seco --escenario enlace_fuera --politica con_respaldo
python examples/ros2/inspeccion.py seco --escenario aislamiento
```

El primer caso conserva el 90° y muestra la ruta por el relé. El segundo imprime el 270° local y señala que el 180° no se intentó.

## Pruébalo con ROS 2 Jazzy

En Ubuntu 24.04 con [ROS 2 Jazzy instalado](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html), ejecuta desde la raíz del repositorio:

```bash
source /opt/ros/jazzy/setup.bash
python3 -m venv --system-site-packages .venv-ros
.venv-ros/bin/python -m pip install -r requirements.txt
.venv-ros/bin/python examples/ros2/inspeccion.py monitor
```

En otra terminal, desde la misma carpeta:

```bash
source /opt/ros/jazzy/setup.bash
.venv-ros/bin/python examples/ros2/inspeccion.py publicador --escenario enlace_fuera
```

También puedes observar el tópico con `ros2 topic echo /mlop/inspeccion/eventos --qos-durability transient_local`. Detén los dos nodos con Ctrl+C. El publicador permanece activo para que un monitor que se conecte después pueda leer la traza de la corrida.

El paso siguiente sería sustituir los eventos ficticios por percepciones de un mundo de simulación y medir latencia real de ROS 2 por separado. El dialecto y el grafo se prueban primero sin controlar movimiento.
