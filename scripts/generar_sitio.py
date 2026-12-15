"""Genera una edición estática del banco con el motor Python en el navegador.

Desde la raíz del repositorio: python -m scripts.generar_sitio DESTINO
"""

import argparse
import base64
import hashlib
import json
import re
import shutil
import tarfile
import urllib.request
import zipfile
from pathlib import Path

from lab_adrc.api import LECTURAS, calcular, consultar
from lab_adrc.banco import PLANTAS

RAIZ = Path(__file__).resolve().parents[1]
WEB = RAIZ / "lab_adrc" / "web"
PAGES = Path(__file__).with_name("pages")
GITHUB = "https://github.com/Nicolas-Ayala-Collazos/MLOP"
VERSION = "314.0.8"
ARCHIVO = f"pyodide-{VERSION}.tgz"
INTEGRIDAD = "74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ=="
LICENCIAS = {
    "pyodide": (f"pyodide/pyodide/{VERSION}/LICENSE",
                "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"),
    "python": ("python/cpython/v3.14.2/LICENSE",
               "b0e25a78cffb43f4d92de8b61ccfa1f1f98ecbc22330b54b5251e7b6ba010231"),
    "emscripten": ("emscripten-core/emscripten/5.0.3/LICENSE",
                   "620a78084fc7ca97c0b5dea9abf891f3ffcadfdbf305276f099c9c4e12fc1d86"),
}
# Lista explícita. No se publica el directorio de trabajo, el servidor ni el módulo ROS.
MODULOS = ("__init__", "api", "banco", "brazo", "control_banco", "cubo", "fem",
           "flexibles", "kalman_modal", "modelo", "observadores", "plantas_fem",
           "relevo_banco", "rotor", "seguimiento", "trayectorias", "agente_estrategia")
PAGINAS = {"banco.html": "index.html", "index.html": "adrc.html", "lazos.html": "lazos.html",
           "cubo.html": "cubo.html", "fem.html": "fem.html", "visor3d.html": "visor3d.html"}
RUTAS = {"/": "adrc.html", "/banco": "./", "/lazos": "lazos.html",
         "/fem": "fem.html", "/cubo": "cubo.html", "/3d": "visor3d.html"}
RECURSOS = ("app.js", "banco.css", "banco.js", "cubo.js", "escena3d.js", "estilo.css",
            "fem.js", "lazos.css", "lazos.js", "mecanismos.js", "visor3d.js",
            "trayectorias.js", "trayectorias.css")


def recurso(ruta, url, huella):
    if ruta.exists():
        datos = ruta.read_bytes()
    else:
        print("Descargando", ruta.name)
        with urllib.request.urlopen(url, timeout=90) as respuesta:
            datos = respuesta.read()
    if huella != hashlib.new("sha512" if len(huella) == 64 else "sha256", datos).digest():
        raise ValueError(f"Huella incorrecta para {ruta.name}")
    if not ruta.exists():
        ruta.write_bytes(datos)


def preparar_motor(destino, cache):
    cache.mkdir(parents=True, exist_ok=True)
    paquete = cache / ARCHIVO
    recurso(paquete, "https://registry.npmjs.org/pyodide/-/" + ARCHIVO,
            base64.b64decode(INTEGRIDAD))
    motor = destino / "pyodide"
    motor.mkdir()
    with tarfile.open(paquete, "r:gz") as npm:
        for nombre in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm",
                       "pyodide-lock.json", "python_stdlib.zip"):
            (motor / nombre).write_bytes(npm.extractfile("package/" + nombre).read())
    avisos = ["MLOP · Código fuente y licencias", GITHUB, "LICENSE.txt", ""]
    for nombre, (fuente, sha) in LICENCIAS.items():
        ruta = cache / f"{nombre}-LICENSE.txt"
        recurso(ruta, "https://raw.githubusercontent.com/" + fuente, bytes.fromhex(sha))
        shutil.copyfile(ruta, motor / ruta.name)
        repo, referencia = fuente.rsplit("/", 1)[0].rsplit("/", 1)
        avisos.extend([nombre + " " + referencia, "https://github.com/" + repo + "/tree/" + referencia,
                       "pyodide/" + ruta.name, ""])
    (destino / "creditos.txt").write_text("\n".join(avisos), encoding="utf-8")
    shutil.copyfile(RAIZ / "LICENSE", destino / "LICENSE.txt")
    with zipfile.ZipFile(destino / "modelo.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for nombre in MODULOS:
            ruta = f"lab_adrc/{nombre}.py"
            z.write(RAIZ / ruta, ruta)
        z.write(RAIZ / "lab_adrc/experiencia.json", "lab_adrc/experiencia.json")


def conectar(texto, banco, materiales):
    def adaptar(coincidencia):
        metodo, ruta = coincidencia.groups()
        if ruta not in RUTAS and ruta[1:] not in RECURSOS:
            raise ValueError("Ruta web desconocida: " + ruta)
        return metodo + '="' + RUTAS.get(ruta, ruta[1:])

    texto = re.sub(r'(href|src)="(/[^"?#]*)', adaptar, texto)
    # El adaptador conoce el subdirectorio del proyecto y precede a los demás scripts.
    texto = texto.replace("<title>", """<link rel="icon" href="icono.svg" type="image/svg+xml">
<link rel="stylesheet" href="publico.css">
<meta name="referrer" content="no-referrer">
<script src="publico.js" defer></script>
<title>""", 1)
    texto = texto.replace("<body>", """<body>
<noscript>Activa JavaScript para simular o descarga el proyecto desde GitHub.</noscript>
<div id="motor-web" role="status" aria-live="polite" hidden></div>""", 1)
    if not banco:
        return texto
    manual = "manual.html" if materiales else GITHUB + "/blob/main/docs/lazos-control.md"
    enlaces = f"""<a href="{manual}" target="_blank" rel="noopener">Manual</a>
<a href="{GITHUB}" target="_blank" rel="noopener">GitHub</a>"""
    if materiales:
        enlaces += '<a href="ensayos.html" target="_blank" rel="noopener">224 ensayos</a>'
    texto = texto.replace('<span id="transporte"', enlaces.replace('<a ', '<a class="recurso" ')
                          + '<span id="transporte"', 1)
    texto = texto.replace('<h2>Cómo ensayar una planta</h2>', f"""<h2>Cómo ensayar una planta</h2>
  <p class="recursos">{enlaces}
  <a href="creditos.txt" target="_blank" rel="noopener">Créditos</a></p>
  <p class="nota-web">Con los ajustes de fábrica se muestra primero un ejemplo calculado.
  Al pulsar <strong>Simular ensayo</strong>, Python se carga en tu navegador y ejecuta el modelo
  en este dispositivo. Para compartir un ensayo copia la dirección después de calcularlo.
  El relevo A → B se simula aquí. Para usar DDS sigue la
  <a href="{GITHUB}/blob/main/docs/banco-ros2.md" target="_blank" rel="noopener">guía de ROS 2</a>.</p>""")
    return texto


def copiar_guias(destino, materiales):
    """Solo archivos de entrega revisados. Los enlaces apuntan al banco y al código públicos."""
    for fuente, salida in [("Manual-control-MLOP.html", "manual.html"),
                           ("comparacion-control.html", "ensayos.html")]:
        texto = (materiales / fuente).read_text(encoding="utf-8")
        texto = texto.replace('href="../graphify-out/graph.html">Mapa', 'href="./">Banco')
        texto = texto.replace('href="../', 'href="' + GITHUB + "/blob/main/")
        texto = texto.replace('href="http://127.0.0.1:8082/banco"', 'href="' + GITHUB + '/blob/main/docs/banco-ros2.md"')
        texto = texto.replace('href="http://127.0.0.1:8081/lazos', 'href="lazos.html')
        texto = texto.replace('"http://127.0.0.1:8081/banco', '"./')
        texto = texto.replace('href="lazos-control.html"', 'href="lazos.html"')
        texto = texto.replace('href="output/pdf/Manual-control-MLOP.pdf"', 'href="manual.pdf"')
        texto = texto.replace('href="comparacion-control.html"', 'href="ensayos.html"')
        texto = re.sub(r'<p>Este informe funciona sin conexión\..*?</p>',
                       '<p>Usa <b>Simular</b> para reproducir el ensayo en otra pestaña. '
                       'El motor se ejecuta en tu navegador.</p>', texto)
        texto = texto.replace(" en el banco local", " en el banco web")
        texto = re.sub(r'<p class="foot">.*?</p>',
                       '<p class="foot">MLOP · Ejemplos en simulación. El banco web calcula '
                       'en este dispositivo. Para usar ROS 2 sigue las instrucciones de instalación local.</p>', texto)
        (destino / salida).write_text(texto, encoding="utf-8")
    shutil.copyfile(materiales / "output/pdf/Manual-control-MLOP.pdf", destino / "manual.pdf")
    shutil.copyfile(materiales / "comparacion-control.csv", destino / "comparacion-control.csv")


def preparar_vistas(destino, materiales=None):
    (destino / ".nojekyll").touch()
    for archivo in RECURSOS:
        shutil.copyfile(WEB / archivo, destino / archivo)
    for archivo in ("motor.mjs", "publico.js", "publico.css"):
        shutil.copyfile(PAGES / archivo, destino / archivo)
    for pagina, salida in PAGINAS.items():
        vista = (WEB / pagina).read_text(encoding="utf-8")
        if pagina == "banco.html":
            icono = re.search(r'<svg .*?</svg>', vista)[0].replace(
                "<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
            (destino / "icono.svg").write_text(icono, encoding="utf-8")
        html = conectar(vista, pagina == "banco.html", materiales is not None)
        (destino / salida).write_text(html, encoding="utf-8")
    if materiales is not None:
        copiar_guias(destino, materiales)


def preparar_datos(destino):
    def guardar(nombre, datos):
        (destino / (nombre + ".json")).write_text(
            json.dumps(datos, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
            encoding="utf-8")

    for ruta in LECTURAS:
        guardar(ruta.split("/")[2], consultar(ruta))
    for planta in PLANTAS:
        guardar("ejemplo-" + planta, calcular("/api/banco", {"planta": planta}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path, help="Carpeta nueva para el sitio estático")
    parser.add_argument("--cache", type=Path, default=RAIZ / "reports/pages-runtime")
    parser.add_argument("--materiales", type=Path, help="Carpeta de guías de distribución opcionales")
    args = parser.parse_args()
    args.destino.mkdir(parents=True, exist_ok=False)
    preparar_motor(args.destino, args.cache)
    preparar_vistas(args.destino, args.materiales)
    preparar_datos(args.destino)
    print("Sitio generado en", args.destino)


if __name__ == "__main__":
    main()
