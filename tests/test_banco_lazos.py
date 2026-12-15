"""Contraste de las funciones didácticas con la mecánica y la API del banco."""
import json
import math
import threading
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer

from lab_adrc.banco import PLANTAS, simular_banco
from lab_adrc.lazos import (_portatil, ejemplos, evaluar, funciones, matrices_paso,
                           respuesta_discreta)
from lab_adrc.servidor import Lab


# Valores independientes obtenidos resolviendo los sistemas mecánicos y de
# observación en frecuencia, en el orden P, L clásico, L ADRC, Td discreto ADRC.
REFERENCIA = {
    "brazo": (-.053544620-.248897776j, .219904211-.176213573j,
              .051769648-.350989509j, .024470482-.228464273j),
    "bola": (-.186999754+.018787444j, -.842708682-4.829852026j,
             -4.505568243-2.946273046j, .028701821-.029495533j),
    "pendulo": (.073509359-.022042571j, .624101483+.250049708j,
                .709822645+.163879032j, .041351549-.016976629j),
    "cubo": (2.228753011+.225825164j, -1.281882072-1.005320302j,
             -4.632794530+.710772333j, 1.518768137+.597454912j),
}


class LazosTest(unittest.TestCase):
    def test_frecuencia_nominal(self):
        for tipo, valores in REFERENCIA.items():
            with self.subTest(planta=tipo):
                f = funciones(tipo)
                w = ejemplos()[tipo]["wc"]
                calculados = [evaluar(f["P"], 1j*w), evaluar(f["clasico"]["L"], 1j*w),
                              evaluar(f["adrc"]["L"], 1j*w), respuesta_discreta(tipo, "adrc", w)]
                for valor, esperado in zip(calculados, valores):
                    self.assertLess(abs(valor-esperado), 2e-7)

    def test_cierre_segun_el_punto_de_entrada(self):
        for tipo in PLANTAS:
            f = funciones(tipo)
            for w in (.4, 6., 17., 41.):
                s = 1j*w
                p = evaluar(f["P"], s)
                for modo in ("clasico", "adrc"):
                    with self.subTest(planta=tipo, modo=modo, w=w):
                        t = evaluar(f[modo]["Td"], s)
                        l = evaluar(f[modo]["L"], s)
                        if tipo != "cubo":
                            self.assertAlmostEqual(abs(t*(1+l)-p), 0., places=10)
                        else:
                            self.assertGreater(abs(t*(1+l)-p), 1e-5)
                if tipo == "brazo":
                    self.assertAlmostEqual(evaluar(f["clasico"]["Tr"], s),
                                           .495/(.01375*s*s+.805*s+.1639125))
                if tipo == "cubo":
                    den = s**3+24.4191130754*s**2+152.0122480705*s+351.1981591112
                    self.assertAlmostEqual(evaluar(f["clasico"]["Td"], s),
                                           (s/.0024-1406.3574575136)/den)
                    self.assertAlmostEqual(evaluar(f["clasico"]["Tr"], s), 159.044035358*s/den)

    def test_frecuencia_muestreada_y_continua_son_distintas(self):
        for tipo in PLANTAS:
            f = funciones(tipo)
            w = ejemplos()[tipo]["wc"]
            for modo in ("libre", "clasico", "adrc"):
                with self.subTest(planta=tipo, modo=modo):
                    if modo == "libre":
                        continuo = evaluar(f["P"], 1j*w)*(-1 if tipo == "cubo" else 1)
                    else:
                        continuo = evaluar(f[modo]["Td"], 1j*w)
                    discreto = respuesta_discreta(tipo, modo, w)
                    error = abs(discreto/continuo-1)
                    self.assertGreater(error, .0001)
                    self.assertLess(error, .015)
        with self.assertRaises(ValueError):
            matrices_paso("brazo", "desconocido")

    def test_escalon_pequeno_contra_motor_no_lineal(self):
        for tipo, guia in ejemplos().items():
            p = dict(instante=0, duracion=guia["tiempo"][-1][0], perturbacion=guia["amplitud"]/100)
            if tipo == "cubo":
                p["angulo_inicial"] = 0.
            real = simular_banco(dict(planta=tipo, escenario="normal", parametros=p))
            tiempos = {fila[0]: fila for fila in guia["tiempo"]}
            for indice, clave in ((2, "base"), (3, "ADRC")):
                with self.subTest(planta=tipo, serie=clave):
                    resultado = real[clave]
                    self.assertEqual(resultado["estado"], "completo")
                    k = resultado["columnas"].index("error_mm" if tipo == "bola" else "error_deg")
                    # En el cubo el golpe real termina a 100 ms. En la guía se mantiene.
                    pares = [(tiempos[r[0]][indice], r[k]*100) for r in resultado["muestras"]
                             if r[0] in tiempos and (tipo != "cubo" or r[0] <= .1)]
                    self.assertGreater(len(pares), 10)
                    pico = max(abs(y) for y, _ in pares)
                    self.assertLess(max(abs(y-yr) for y, yr in pares), 1e-5*pico)

    def test_coeficientes_del_visor(self):
        for tipo, guia in ejemplos().items():
            self.assertEqual(guia["tiempo"][0], [0.]*6)
            self.assertEqual(guia["frecuencia"][guia["indice_wc"]]["omega"], guia["wc"])
            for punto in guia["frecuencia"][::15]:
                s = 1j*punto["omega"]

                def valor(coef):
                    return sum(a*s**i for i, a in enumerate(reversed(coef)))

                for modo in ("clasico", "adrc"):
                    for llave in ("P", "L", "Tr", "Td"):
                        if llave == "P":
                            modelo, par = guia["planta"], punto[llave]
                        else:
                            modelo, par = guia["lazos"][modo][llave], punto[modo][llave]
                        z = valor(modelo["num"])/valor(modelo["den"])
                        self.assertTrue(math.isfinite(abs(z)))
                        self.assertLess(abs(z-complex(*par)), 1e-9*(1+abs(z)), (tipo, llave))

    def test_portatil_sin_archivos_auxiliares(self):
        html = _portatil()
        self.assertIn("window.MLOP_LAZOS=", html)
        self.assertIn('id="curva-tiempo"', html)
        self.assertNotIn('<script src=', html)
        self.assertNotIn('rel="stylesheet"', html)

    def test_servicio(self):
        with HTTPServer(("127.0.0.1", 0), Lab) as servidor:
            hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
            hilo.start()
            c = HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
            try:
                for ruta in ("/lazos?planta=cubo", "/lazos.js", "/lazos.css", "/api/lazos"):
                    c.request("GET", ruta)
                    r = c.getresponse()
                    self.assertEqual(r.status, 200)
                    contenido = r.read()
                    self.assertGreater(len(contenido), 400)
                    if ruta == "/api/lazos":
                        self.assertEqual(json.loads(contenido), ejemplos())
            finally:
                c.close()
                servidor.shutdown()
                hilo.join(3)
