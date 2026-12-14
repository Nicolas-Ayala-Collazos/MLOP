import json
from math import isfinite, pi, sqrt
from http.client import HTTPConnection
from http.server import HTTPServer
from threading import Thread
import unittest

from lab_adrc.fem import Viga, mv, resolver
from lab_adrc.plantas_fem import simular_fem
from lab_adrc.servidor import Lab


class ElementosFinitos(unittest.TestCase):
    def test_flecha_analitica_en_voladizo(self):
        l, ei, P = .34, .35, .1
        v = Viga(l, ei, .8, 6, "empotrada")
        lim = v.libres
        k = [[v.K[i][j] for j in lim] for i in lim]
        f = [0.] * len(lim)
        f[-2] = P  # displacement DOF at free tip
        self.assertAlmostEqual(resolver(k,f)[-2],P*l**3/(3*ei),places=10)

    def test_primer_modo_analitico_y_convergencia(self):
        L, ei, rho = .4,.35,.8
        esperado=(pi/L)**2*sqrt(ei/rho)/(2*pi)
        v2=Viga(L,ei,rho,2,"articulada")
        v8=Viga(L,ei,rho,8,"articulada")
        self.assertLess(abs(v8.hz-esperado),abs(v2.hz-esperado))
        self.assertLess(abs(v8.hz-esperado)/esperado,1e-4)
        self.assertAlmostEqual(v8.en(L/2)[0],1.)
        for i in v8.libres:
            kp=mv(v8.K,v8.phi)[i]
            mp=(2*pi*v8.hz)**2*mv(v8.M,v8.phi)[i]
            self.assertAlmostEqual(kp,mp,places=6)

    def test_plantas_y_sensibilidad(self):
        b=simular_fem("bola_viga",{})
        p=simular_fem("pendulo_doble",{})
        for r in (b,p):
            self.assertTrue(all(isfinite(v) for m in r["muestras"] for v in m))
            self.assertEqual(len(r["columnas"]),len(r["muestras"][-1]))
        self.assertGreater(b["muestras"][0][3],0)
        self.assertEqual(simular_fem("bola_viga",{"gravedad":0,"carga":0})["muestras"][-1][1],.20)
        self.assertGreater(simular_fem("bola_viga",{"EI":1})["vigas"][0]["frecuencia_hz"],b["vigas"][0]["frecuencia_hz"])
        self.assertLess(p["matrices"]["K_gravitatoria"][0][0],0)
        self.assertEqual(simular_fem("pendulo_doble",{"gravedad":0})["matrices"]["K_gravitatoria"][0][0],0)
        self.assertEqual(simular_fem("pendulo_doble",{"suspension":0,"suspension2":0})["estado"],"salida_de_la_zona_lineal")

    def test_validacion_y_salida(self):
        for p in ({"EI":0},{"elementos":2.3},{"carga":float("nan")},{"el":22}):
            with self.assertRaises(ValueError):
                simular_fem("bola_viga",p)
        r=simular_fem("bola_viga",{"carga":.1})
        self.assertNotEqual(r["estado"],"completo")
        self.assertLess(r["muestras"][-1][0],3)

    def test_balance_energetico_y_convergencia_temporal(self):
        for tipo in ("bola_viga","pendulo_doble"):
            with self.subTest(tipo=tipo):
                grueso=simular_fem(tipo,{})
                fino=simular_fem(tipo,{"paso_ms":.5})
                self.assertLess(grueso["max_residuo_energia_J"],1e-7)
                self.assertLess(fino["max_residuo_energia_J"],grueso["max_residuo_energia_J"])
                sin_forzar=simular_fem(tipo,{"carga":0})
                e0=sin_forzar["muestras"][0][-4]
                self.assertTrue(all(f[-3]==0 and f[-2]>=0 and f[-4]<=e0+1e-8
                                    for f in sin_forzar["muestras"]))
        conservativo=simular_fem("pendulo_doble",{"carga":0,"zeta":0,"viscosidad":0,"viscosidad2":0})
        e0=conservativo["muestras"][0][-4]
        self.assertGreater(abs(conservativo["muestras"][-1][1]),.01)
        self.assertLess(max(abs(f[-4]-e0) for f in conservativo["muestras"]),1e-7)

    def test_pantalla_y_api(self):
        with HTTPServer(("127.0.0.1",0),Lab) as s:
            hilo=Thread(target=s.serve_forever,daemon=True)
            hilo.start()
            c=HTTPConnection("127.0.0.1",s.server_port,timeout=5)
            try:
                c.request("GET","/fem")
                r=c.getresponse()
                self.assertEqual(r.status,200)
                self.assertIn(b"elementos finitos",r.read())
                c.request("GET","/api/fem/config")
                r=c.getresponse()
                self.assertIn("bola_viga",json.loads(r.read())["campos"])
                h={"Content-Type":"application/json"}
                c.request("POST","/api/fem",'{"planta":"pendulo_doble","parametros":{}}',h)
                r=c.getresponse()
                self.assertEqual(r.status,200)
                self.assertEqual(len(json.loads(r.read())["vigas"]),2)
                c.request("GET","/3d?planta=pendulo")
                r=c.getresponse()
                self.assertEqual(r.status,200)
                self.assertIn(b"Isom",r.read())
                c.request("GET","/cubo")
                r=c.getresponse()
                self.assertEqual(r.status,200)
                r.read()
                c.request("POST","/api/cubo","{}",h)
                r=c.getresponse()
                self.assertEqual(r.status,200)
                self.assertEqual(json.loads(r.read())["estado"],"completo")
                c.request("POST","/api/fem",'{"planta":[],"parametros":{}}',h)
                r=c.getresponse()
                self.assertEqual(r.status,400)
                r.read()
            finally:
                c.close()
                s.shutdown()
                hilo.join(2)
