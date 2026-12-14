import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simular_red import corrida, informe, medir, tasa_observada


class GrafoTest(unittest.TestCase):
    def test_normal_prefers_direct_link(self):
        pasos = corrida("normal", "con_respaldo")
        self.assertEqual([x["resultado"] for x in pasos], ["entregado"] * 3)
        self.assertEqual(pasos[1]["ruta"], ["validador", "priorizador"])
        self.assertEqual(pasos[1]["ms"], 2)

    def test_one_outage_recovers_only_with_backup(self):
        directa = corrida("enlace_fuera", "solo_directa")
        respaldo = corrida("enlace_fuera", "con_respaldo")
        self.assertEqual(directa[1]["resultado"], "sin_ruta")
        self.assertEqual(respaldo[1]["ruta"], ["validador", "rele", "priorizador"])
        self.assertEqual(respaldo[1]["ms"], 6)
        self.assertEqual(respaldo[2]["resultado"], "entregado")

    def test_island_reports_locally_and_does_not_advance(self):
        pasos = corrida("aislamiento", "con_respaldo")
        self.assertEqual(pasos[1]["evento_local"], 270)
        self.assertEqual(pasos[1]["ruta"], [])
        self.assertEqual(pasos[2]["resultado"], "no_intentado")

    def test_feedback_tensor_does_not_count_skipped_messages_as_losses(self):
        t, _ = medir(3)
        self.assertEqual(t.shape, (3, 2, 3, 3))
        np.testing.assert_array_equal(t.sum(axis=-1), np.full((3, 2, 3), 3))
        tasas = tasa_observada(t)
        self.assertEqual(tasas[1, 0, 1], 0)
        self.assertEqual(tasas[1, 1, 1], 1)
        self.assertTrue(np.isnan(tasas[2, 1, 2]))
        self.assertIsNone(informe(1)["tasa_de_entrega_observada"][2][1][2])

    def test_feedback_selects_backup_without_inventing_delivery_in_island(self):
        normal, enlace, isla = informe(3)["realimentacion"]
        self.assertEqual(normal["politica_elegida"], "solo_directa")
        self.assertEqual(enlace["politica_elegida"], "con_respaldo")
        self.assertEqual(enlace["resultado_siguiente_corrida"], "entregado")
        self.assertEqual(isla["resultado_siguiente_corrida"], "sin_ruta")
