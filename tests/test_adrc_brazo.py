import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples" / "ros2"))
import adrc_brazo as demo


class AdrcTest(unittest.TestCase):
    def test_only_confirmed_handoff_changes_reference(self):
        for scenario in demo.ESCENARIOS:
            with self.subTest(scenario=scenario):
                events = demo.simular(scenario)["eventos"]
                permitted = demo.permiso_relevo(events)
                self.assertEqual(permitted, scenario == "perdida_enlace")
                self.assertAlmostEqual(demo.referencia(3.0, permitted), demo.PAUSA)
                self.assertAlmostEqual(demo.referencia(8, permitted), demo.META if permitted else demo.PAUSA)
        events = demo.simular("perdida_enlace")["eventos"]
        self.assertFalse(demo.permiso_relevo([e for e in events if e["accion"] != "pose_reconciliada"]))
        self.assertFalse(demo.permiso_relevo(list(reversed(events))))

    def test_adrc_reduces_error_under_same_load_and_limits(self):
        pd, adrc = (demo.experimento(compensar, True) for compensar in (False, True))
        self.assertEqual([(t, r) for t,r,*_ in pd], [(t, r) for t,r,*_ in adrc])
        self.assertTrue(all(math.isfinite(q) and abs(u) <= demo.LIMITE for serie in (pd,adrc) for _,_,q,u,_ in serie))
        baseline, result = demo.resumen(pd), demo.resumen(adrc)
        self.assertLess(result["error_max_grados"], baseline["error_max_grados"])
        self.assertLess(result["error_medio_grados"], baseline["error_medio_grados"])
        self.assertAlmostEqual(result["perturbacion_total_estimada_final"], demo.PERTURBACION, delta=.05)
