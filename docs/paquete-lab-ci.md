# Paquete de prueba del laboratorio (Linux amd64)

Este archivo es una **imagen Docker de prueba**, no una nueva release ni una
etiqueta de GitHub Packages. El workflow "Laboratorio ADRC interactivo"
exporta la imagen que acaba de probar, la carga de nuevo y ejecuta la barra
rotacional y el voladizo fijo sin red ni montaje del repositorio; después comprueba el visor web.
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

## Repetir el banco FEM incluido (esquema 3)

Si el ZIP incluye `voladizo.json`, puedes repetir el resultado sin Python en
el host, sin descargar otra imagen y sin montar el repositorio:

```sh
docker run --rm --pull never --network none --read-only TAG python -B -m lab_adrc.benchmark_voladizo
```

El informe contiene 12 casos (mallas de 2/4/8/16 elementos y masas de
0/40/80 g). En la malla fina, espera aproximadamente 6,85435 / 4,48096 /
3,56723 Hz. La CI exige también que la reducción de dos modos mejore
la de uno en cada caso cargado. No se trata de la barra rotacional,
un controlador, una simulación ROS 2 ni evidencia física. Los ZIP
anteriores pueden no incluir este archivo ni su verificación.

## Preparar una nueva etiqueta de GHCR (solo mantenedores)

La publicación es manual desde `main`. Integrar este workflow no sube
ninguna imagen. Introduce una versión nueva numérica `MAJOR.MINOR.PATCH`;
`0.1.0` se conserva. Por defecto `publicar = false`: construye y comprueba
el visor, la revisión OCI y el ensayo de barra sin ejecutar `docker push`.
Requiere aprobación explícita antes de activar `publicar`.

El preflight de solo lectura comprueba que la imagen pública histórica
`0.1.0` sigue visible y que GHCR responde `MANIFEST_UNKNOWN` al consultar
la versión nueva. Si existe o no se puede determinar, se detiene. Repite
la comprobación inmediatamente antes de subir; autentica el push con
el token de Actions y compara el ID local con la imagen descargada.
La concurrencia evita dos publicaciones por este workflow a la vez,
pero GHCR permite tags mutables: esto no es un bloqueo atómico frente
a publicaciones realizadas por otras vías. No publiques por otras vías
durante la operación.

Para probar el preflight sin credenciales de publicación:

```sh
python -m unittest discover -s tests -p test_lab_publicacion.py -v
python scripts/verificar_tag_lab.py 0.1.1
```

La segunda orden consulta el estado actual, no reserva la etiqueta ni
publica nada. No confundas pruebas simuladas de respuestas del registro
con un push real. No se crea una release Git automáticamente.
