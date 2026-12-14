"""Read-only local visualizer for simulated ROS state and packaged CAD meshes."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent / "web"
MESH = Path(os.environ.get("MLOP_MESHES", "/ws/install/share/mlop_brazo/meshes"))
ESTADO = Path(os.environ.get("MLOP_ESTADO", "/run/mlop/estado.json"))
RUTAS = {
    "/": (ROOT/"index.html", "text/html; charset=utf-8"),
    "/visor.js": (ROOT/"visor.js", "text/javascript; charset=utf-8"),
    "/visor.css": (ROOT/"visor.css", "text/css; charset=utf-8"),
    "/base.stl": (MESH/"base.stl", "application/octet-stream"),
    "/brazo.stl": (MESH/"brazo.stl", "application/octet-stream"),
}


class Visor(BaseHTTPRequestHandler):
    def contestar(self, status, data, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        ruta = urlsplit(self.path).path
        if ruta == "/api/estado":
            try:
                datos = ESTADO.read_bytes()
                estado = json.loads(datos)
                if not isinstance(estado, dict) or "posicion_rad" not in estado:
                    raise ValueError("invalid telemetry")
            except (OSError, ValueError):
                self.contestar(503, b'{"estado":"esperando_ros"}', "application/json")
            else:
                self.contestar(200, datos, "application/json")
            return
        if ruta in RUTAS:
            archivo, mime = RUTAS[ruta]
            try:
                datos = archivo.read_bytes()
            except OSError:
                self.contestar(503, b"Archivo no disponible", "text/plain")
            else:
                self.contestar(200, datos, mime)
            return
        self.contestar(404, b"No encontrado", "text/plain")

    def log_message(self, *args):
        # Frequent polling is expected; ROS and Rust logs stay readable.
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("MLOP_WEB_PORT", "8080"))), Visor) as servidor:
        servidor.serve_forever()
