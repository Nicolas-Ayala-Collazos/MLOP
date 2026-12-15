"""Servidor local sin dependencias ni acceso a actuadores."""
import argparse
import json
import re
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from .api import ENSAYOS, LECTURAS, LIMITE_BYTES, calcular, consultar

WEB = Path(__file__).with_name("web")
RUTAS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/banco": ("banco.html", "text/html"), "/banco.js": ("banco.js", "text/javascript"),
         "/trayectorias.js": ("trayectorias.js", "text/javascript"),
         "/trayectorias.css": ("trayectorias.css", "text/css"),
         "/lazos": ("lazos.html", "text/html"), "/lazos.js": ("lazos.js", "text/javascript"),
         "/lazos.css": ("lazos.css", "text/css"),
         "/mecanismos.js": ("mecanismos.js", "text/javascript"), "/banco.css": ("banco.css", "text/css"),
         "/estilo.css": ("estilo.css", "text/css"),
         "/fem": ("fem.html", "text/html"), "/fem.js": ("fem.js", "text/javascript"),
         "/cubo": ("cubo.html", "text/html"), "/cubo.js": ("cubo.js", "text/javascript"),
         "/3d": ("visor3d.html", "text/html"), "/visor3d.js": ("visor3d.js", "text/javascript"),
         "/escena3d.js": ("escena3d.js", "text/javascript")}


class Lab(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def responder(self, code, data, tipo):
        self.send_response(code)
        self.send_header("Content-Type", tipo+"; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def json(self, code, datos):
        self.responder(code, json.dumps(datos, ensure_ascii=False, allow_nan=False).encode(), "application/json")

    def rechazar_post(self, codigo, motivo):
        self.json(codigo, {"error": motivo})
        # Con datos pendientes Windows puede reiniciar el socket antes de que
        # el cliente lea el rechazo. Descartar solo una cantidad acotada.
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 0:
                self.connection.settimeout(.1)
                self.rfile.read(min(n, 8192))
        except (ValueError, OSError):
            pass

    def do_GET(self):
        ruta = urlsplit(self.path).path
        if ruta == "/favicon.ico":
            return self.responder(204, b"", "image/x-icon")
        if ruta in LECTURAS:
            return self.json(200, consultar(ruta, getattr(self.server, "intercambio", None) is not None))
        if ruta not in RUTAS:
            return self.json(404, {"error": "Ruta no disponible"})
        nombre, tipo = RUTAS[ruta]
        self.responder(200, (WEB/nombre).read_bytes(), tipo)

    def do_POST(self):
        if self.path not in ENSAYOS:
            return self.json(404, {"error": "Ruta no disponible"})
        host = self.headers.get("Host", "")
        origen = self.headers.get("Origin")
        if not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?", host) or (
                origen and origen != "http://"+host):
            return self.rechazar_post(403, "Solo acceso local")
        if self.headers.get_content_type() != "application/json":
            return self.rechazar_post(415, "Se requiere application/json")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 1 <= n <= LIMITE_BYTES:
                return self.rechazar_post(413, "Tamaño de configuración inválido")
            datos = json.loads(self.rfile.read(n))
            resultado = calcular(self.path, datos, getattr(self.server, "intercambio", None))
        except (ValueError, OverflowError, TimeoutError, RecursionError) as e:
            return self.json(400, {"error": str(e)})
        except RuntimeError as e:
            return self.json(503, {"error": str(e)})
        self.json(200, resultado)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bind", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8081)
    p.add_argument("--ros2", action="store_true", help="Relevo del banco por ROS 2 Jazzy")
    p.add_argument("--agentes-externos", action="store_true", help="Esperar nodos A/B externos con --ros2")
    a = p.parse_args()
    if a.agentes_externos and not a.ros2:
        p.error("--agentes-externos requiere --ros2")
    transporte = nullcontext()
    if a.ros2:
        from .ros_banco import IntercambioROS
        transporte = IntercambioROS(agentes_locales=not a.agentes_externos)
    try:
        with HTTPServer((a.bind, a.port), Lab) as servidor, transporte as intercambio:
            servidor.intercambio = intercambio
            servidor.serve_forever()
    except RuntimeError as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
