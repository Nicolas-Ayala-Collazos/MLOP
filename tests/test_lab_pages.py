"""Contrato entre el servidor local, la distribución estática y su motor en Python."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from lab_adrc.api import calcular, calcular_json, consultar
from lab_adrc.banco import PLANTAS
from scripts import generar_sitio as sitio


class PublicacionTest(unittest.TestCase):
    def test_vistas_relativas_y_aisladas(self):
        with TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            sitio.preparar_vistas(destino)
            self.assertTrue((destino / ".nojekyll").exists())
            for pagina in sitio.PAGINAS.values():
                vista = (destino / pagina).read_text(encoding="utf-8")
                self.assertIn('src="publico.js"', vista)
                self.assertIn('id="motor-web"', vista)
                self.assertNotIn('href="/', vista)
                self.assertNotIn('src="/', vista)
                self.assertNotIn("127.0.0.1", vista)
            portada = (destino / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="plantas"', portada)
            self.assertIn('href="lazos.html"', portada)
            self.assertNotIn('href="manual.html"', portada)
            self.assertNotIn('href="ensayos.html"', portada)
            self.assertRaises(ValueError, sitio.conectar, 'href="/ruta-nueva"', False, False)

    def test_solo_publica_el_motor_y_las_licencias(self):
        with TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            cache = destino / "cache"
            cache.mkdir()
            for nombre in sitio.LICENCIAS:
                (cache / (nombre + "-LICENSE.txt")).write_text("Prueba", encoding="utf-8")
            with patch.object(sitio, "recurso"), patch.object(sitio.tarfile, "open") as npm:
                npm.return_value.__enter__.return_value.extractfile.return_value.read.return_value = b"test"
                sitio.preparar_motor(destino, cache)
            with zipfile.ZipFile(destino / "modelo.zip") as z:
                self.assertIn("lab_adrc/api.py", z.namelist())
                self.assertIn("lab_adrc/banco.py", z.namelist())
                self.assertNotIn("lab_adrc/ros_banco.py", z.namelist())
                self.assertNotIn("lab_adrc/servidor.py", z.namelist())
                for ruta in z.namelist():
                    self.assertTrue(ruta.startswith("lab_adrc/") and
                                    (ruta.endswith(".py") or ruta == "lab_adrc/experiencia.json"))
                    self.assertEqual(z.read(ruta), (sitio.RAIZ / ruta).read_bytes())
                self.assertIn("lab_adrc/experiencia.json", z.namelist())
                self.assertIn("lab_adrc/trayectorias.py", z.namelist())
                self.assertNotIn("lab_adrc/trayectorias_ros.py", z.namelist())

    def test_verifica_huella_antes_de_instalar(self):
        with TemporaryDirectory() as carpeta:
            archivo = Path(carpeta) / "motor"
            archivo.write_bytes(b"contenido")
            sitio.recurso(archivo, "", hashlib.sha256(b"contenido").digest())
            with self.assertRaisesRegex(ValueError, "Huella"):
                sitio.recurso(archivo, "", hashlib.sha512(b"otro contenido").digest())

    def test_configuracion_y_ejemplos_de_las_cuatro_plantas(self):
        with TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            sitio.preparar_datos(destino)
            config = json.loads((destino / "banco.json").read_text(encoding="utf-8"))
            self.assertFalse(config["ros2"])
            self.assertEqual(set(config["plantas"]), set(PLANTAS))
            self.assertEqual(set(json.loads((destino / "lazos.json").read_text(encoding="utf-8"))), set(PLANTAS))
            for planta in PLANTAS:
                datos = json.loads((destino / f"ejemplo-{planta}.json").read_text(encoding="utf-8"))
                self.assertEqual((datos["planta"], datos["controlador"], datos["observador"]),
                                 (planta, "ADRC", "ESO"))
                self.assertEqual(datos["ADRC"]["muestras"][-1][-1], "B")
                self.assertEqual(datos["escenario"], "fallo")

    def test_puente_json_con_datos_personalizados(self):
        solicitud = {"planta": "brazo", "parametros": {"gravedad": 6.2}}
        entrega = json.loads(calcular_json("/api/banco", json.dumps(solicitud)))
        directo = calcular("/api/banco", solicitud)
        self.assertEqual(entrega["ADRC"]["muestras"], directo["ADRC"]["muestras"])
        self.assertAlmostEqual(entrega["ADRC"]["metricas"]["rms"], 2.9519085464203543, places=8)
        self.assertFalse(consultar("/api/banco/config")["ros2"])
        self.assertTrue(consultar("/api/banco/config", True)["ros2"])

    def test_puente_rechaza_entradas_invalidas(self):
        for ruta, cuerpo in [("/api/banco", "{"), ("/api/banco", "{}"), ("/api/fem", "{}"),
                             ("/api/banco", " " * 4097), ("/otra", "{}")]:
            with self.subTest(ruta=ruta, n=len(cuerpo)):
                self.assertIn("error", json.loads(calcular_json(ruta, cuerpo)))
        self.assertRaises(ValueError, consultar, "/otra")
