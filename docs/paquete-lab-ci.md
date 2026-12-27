# Paquete de prueba del laboratorio (Linux amd64)

Este archivo es una **imagen Docker de prueba**, no una nueva release ni una
etiqueta de GitHub Packages. El workflow "Laboratorio ADRC interactivo"
exporta la imagen que acaba de probar, la carga de nuevo y ejecuta la barra
rotacional sin red ni montaje del repositorio; después comprueba el visor web.
El ZIP de Actions caduca a los tres días; su descarga puede requerir iniciar sesión en GitHub.

## Abrir sin clonar ni compilar

Requiere Docker Desktop en modo contenedores Linux, o Docker Engine, en un
equipo compatible con Linux amd64. No incluye ROS 2 ni la demo DDS independiente.

1. Descarga el artefacto `mlop-lab-linux-amd64-<commit>` de una ejecución
   exitosa de Actions y descomprime el ZIP en una carpeta.
2. Abre allí una terminal y comprueba el SHA-256 de `mlop-lab.tar.gz`
   contra `SHA256SUMS`. Linux: `sha256sum -c SHA256SUMS`.
   Windows PowerShell: `Get-FileHash .\mlop-lab.tar.gz -Algorithm SHA256`.
   No continúes si no coincide.
3. Carga el archivo con `docker load -i mlop-lab.tar.gz`. Copia el valor
   de `image_tag` en `VERSION.txt` (incluye el SHA completo del commit).
   Sustituye TAG en los comandos siguientes por ese valor.

```sh
docker run --rm --pull never --read-only -p 127.0.0.1:8081:8081 TAG
```

Abre http://localhost:8081/3d. Para detener el laboratorio, pulsa Ctrl+C.
No requiere Python instalado en el host ni descargar otra imagen.

## Repetir el ensayo incluido

```sh
docker run --rm --pull never --network none --read-only TAG python -B -m lab_adrc.barra_rotacional --angulo 45 --tiempo-giro 1.5 --carga 0.04 --limite 0.75
```

Compara con `barra.json`: RMS de punta durante el giro, aproximadamente
16,23 mm (PD) y 9,40 mm (realimentación modal). El SHA en VERSION.txt corresponde al checkout probado por Actions (en un PR
puede ser el commit de integración provisional) y enlaza el resultado con el
código correspondiente; el checksum verifica integridad
del archivo, no firma criptográfica. El ensayo simulado no prueba hardware,
ROS 2/DDS ni Docker Desktop en Windows. La barra se ejecuta por CLI, no como
una quinta vista 3D.
