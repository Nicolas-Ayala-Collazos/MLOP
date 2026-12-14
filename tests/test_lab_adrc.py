import json
import math
import threading
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer

from lab_adrc.modelo import simular
from lab_adrc.servidor import Lab


class BancoTests(unittest.TestCase):
    def test_base_regresion(self):
        resultado = simular({})
        self.assertIsNone(resultado["PD"]["recuperacion_s"])
        self.assertAlmostEqual(resultado["ADRC"]["recuperacion_s"], 2.434, places=3)
        self.assertAlmostEqual(resultado["ADRC"]["pico_deg"], 12.673, places=2)
        self.assertLess(resultado["ADRC"]["pico_deg"], resultado["PD"]["pico_deg"])

    def test_equilibrio_sin_escalon(self):
        for control in ("PD", "ADRC"):
            self.assertEqual(simular({"perturbacion": 0})[control]["pico_deg"], 0)

    def test_saturacion_y_dinamica(self):
        limitado = simular({"limite": .25, "carga": .25, "perturbacion": -.35})
        for control in ("PD", "ADRC"):
            filas = limitado[control]["muestras"]
            self.assertGreater(limitado[control]["saturacion_pct"], 0)
            self.assertTrue(any(abs(row[3]) > abs(row[4]) for row in filas))
            self.assertTrue(all(abs(row[4]) <= .25 for row in filas))
            self.assertTrue(all(math.isfinite(v) for row in filas for v in row))
        self.assertNotEqual(simular({"gravedad": 0})["ADRC"]["pico_deg"],
                            simular({})["ADRC"]["pico_deg"])

    def test_validacion(self):
        for invalido in ([], {"otro": 1}, {"wc": True}, {"carga": float("nan")},
                         {"wo": 50.01}, {"instante": 4, "duracion": 4}):
            with self.subTest(invalido=invalido), self.assertRaises(ValueError):
                simular(invalido)


class HttpTests(unittest.TestCase):
    def test_endpoints(self):
        with HTTPServer(("127.0.0.1", 0), Lab) as servidor:
            hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
            hilo.start()
            c = HTTPConnection("127.0.0.1", servidor.server_port, timeout=3)
            try:
                c.request("GET", "/")
                r = c.getresponse()
                self.assertEqual(r.status, 200)
                self.assertIn(b"Laboratorio ADRC", r.read())
                h = {"Content-Type": "application/json"}
                c.request("POST", "/api/simular", json.dumps({"carga": .25}), h)
                r = c.getresponse()
                self.assertEqual(r.status, 200)
                self.assertEqual(json.loads(r.read())["parametros"]["carga"], .25)
                c.request("POST", "/api/simular", "{}", {**h, "Origin": "https://example.org"})
                r = c.getresponse()
                self.assertEqual(r.status, 403)
                r.read()
                c.request("POST", "/api/simular", '{"wc":false}', h)
                r = c.getresponse()
                self.assertEqual(r.status, 400)
                r.read()
            finally:
                c.close()
                servidor.shutdown()
                hilo.join(3)


if __name__ == "__main__":
    unittest.main()
