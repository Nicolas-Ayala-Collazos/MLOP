# Descargar y ver el brazo de MLOP

1. [Descarga el ZIP del repositorio](https://github.com/Nicolas-Ayala-Collazos/MLOP/archive/refs/heads/main.zip) y descomprímelo.
2. Con Docker y Compose activos, abre una terminal en la carpeta que contiene `compose.yaml`.
3. Ejecuta:

```bash
docker compose up --build
```

4. Abre [http://localhost:8080](http://localhost:8080). La primera compilación descarga imágenes, dependencias de ROS 2 y paquetes Rust. No necesitas instalar ROS 2, Rust, Gazebo ni RViz en el equipo anfitrión.

El visor 3D lee las mallas STL del paquete y el ángulo medido por el nodo ROS 2; no es el GIF de Blender. Si la misión ya terminó, el visor puede reconstruirla con **Repetir misión**. La vista es de solo lectura y el puerto publicado por defecto solo escucha en el equipo local.

## Cambiar de escenario

La primera corrida usa `fallo`: A entrega el turno y Rust completa dos pasos confirmados. Para ver que el robot no sigue cuando B no tiene autorización, detén la primera corrida y cambia a `aislado`:

**Windows PowerShell**
```powershell
$env:MLOP_ESCENARIO = "aislado"
docker compose up --force-recreate
```

**Linux/macOS**
```bash
MLOP_ESCENARIO=aislado docker compose up --force-recreate
```

También puedes usar `normal` para ver el recorrido de A sin relevo. En aislamiento, la trayectoria esperada es `inicio → cruce`; la vista debe mostrar cero órdenes Rust confirmadas. Para detener y retirar el contenedor: `docker compose down`.

Si 8080 está en uso, configura `MLOP_PUERTO=8081` en tu terminal y abre el puerto nuevo. Si el visor dice **Sin señal de ROS 2**, consulta `docker compose logs brazo`. La prueba automatizada usa Linux x86-64; no se afirma validación nativa en ARM.

[Manual: función de transferencia, ADRC y agentes](aplicacion-adrc-agentes.md) · [CAD y lanzamiento ROS 2 nativo](paquete-brazo.md)
