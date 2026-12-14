import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples" / "ros2"))
from adrc_lazos import DURACION, INICIO_CARGA, CARGA, ejecutar, metricas


class LazosTest(unittest.TestCase):
    def test_abierto_coincide_con_respuesta_analitica(self):
        delta=DURACION-INICIO_CARGA
        b=.65
        esperado=math.degrees(CARGA/b*(delta+(math.exp(-b*delta)-1)/b))
        self.assertAlmostEqual(metricas(ejecutar("Abierto"))["error_final_grados"],esperado,delta=.03)

    def test_realimentacion_reduce_desvio(self):
        abierto,pd,adrc=(metricas(ejecutar(m)) for m in ("Abierto","PD","ADRC"))
        self.assertGreater(abierto["pico_grados"],pd["pico_grados"])
        self.assertGreater(pd["pico_grados"],adrc["pico_grados"])
        self.assertLess(abs(adrc["error_final_grados"]),.06)

    def test_vectores_propios_del_modelo_nominal(self):
        ejemplos=[
            (((0,1),(0,-.65)),(1,0),0),
            (((0,1),(0,-.65)),(1,-.65),-.65),
            (((0,1),(-25,-10)),(1,-5),-5),
            (((-60,1,0),(-1200,0,1),(-8000,0,0)),(1,40,400),-20),
        ]
        for a,v,valor in ejemplos:
            av=[sum(x*y for x,y in zip(fila,v)) for fila in a]
            for real,esperado in zip(av,v):
                self.assertAlmostEqual(real,valor*esperado)
