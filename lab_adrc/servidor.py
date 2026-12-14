"""Servidor local sin dependencias ni acceso a actuadores."""
import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from .modelo import simular
from .cubo import CUBO_AJUSTES, simular_cubo
from .plantas_fem import AJUSTES, CAMPOS, simular_fem

WEB = Path(__file__).with_name("web")
RUTAS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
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

    def do_GET(self):
        ruta = urlsplit(self.path).path
        if ruta == "/api/cubo/config":
            return self.json(200, CUBO_AJUSTES)
        if ruta == "/api/fem/config":
            return self.json(200, {"rangos": AJUSTES, "campos": CAMPOS})
        if ruta not in RUTAS:
            return self.json(404, {"error": "Ruta no disponible"})
        nombre, tipo = RUTAS[ruta]
        self.responder(200, (WEB/nombre).read_bytes(), tipo)

    def do_POST(self):
        if self.path not in {"/api/simular", "/api/fem", "/api/cubo"}:
            return self.json(404, {"error": "Ruta no disponible"})
        host = self.headers.get("Host", "")
        origen = self.headers.get("Origin")
        if not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?", host) or (
                origen and origen != "http://"+host):
            return self.json(403, {"error": "Solo acceso local"})
        if self.headers.get_content_type() != "application/json":
            return self.json(415, {"error": "Se requiere application/json"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 1 <= n <= 4096:
                return self.json(413, {"error": "Tamaño de configuración inválido"})
            datos = json.loads(self.rfile.read(n))
            if self.path == "/api/fem":
                if not isinstance(datos, dict) or set(datos) != {"planta","parametros"} or not isinstance(datos["planta"],str):
                    raise ValueError("Especifica planta y parametros")
                resultado = simular_fem(datos["planta"],datos["parametros"])
            elif self.path == "/api/cubo":
                resultado = simular_cubo(datos)
            else:
                resultado = simular(datos)
        except (ValueError, OverflowError, TimeoutError) as e:
            return self.json(400, {"error": str(e)})
        self.json(200, resultado)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bind", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8081)
    a = p.parse_args()
    with HTTPServer((a.bind, a.port), Lab) as servidor:
        servidor.serve_forever()


if __name__ == "__main__":
    main()
