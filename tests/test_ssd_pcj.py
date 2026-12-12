import unittest

from prev_nivel.fontes.ssd_pcj import consultas, horario
from tests.amostras import REGUA, T


class TestSsdPcj(unittest.TestCase):
    def test_fuso(self):
        self.assertIn("DateDataFinal=2026-11-30%2022%3A00", next(consultas(27, T))[2])

    def test_horas_fechadas(self):
        dados = horario(REGUA, T, True)
        self.assertEqual([r[2] for r in dados], [1, 0, 3])
        self.assertEqual(dados[-1][:2], ("2026-12-01T00:00:00+00:00", "2026-12-01T01:00:00+00:00"))
        for raw in (b"[]", REGUA.replace(b": 0", b": null"), REGUA.replace(b": 0", b": -1")):
            self.assertRaises(ValueError, horario, raw, T, True)

    def test_parametros_horarios(self):
        for posto, fonte, url, _ in consultas(27, T):
            self.assertIn(f"IdStation={posto}&", url)
            self.assertIn("Aggregation=Hourly", url)
            self.assertIn("Calculation=Avg" if fonte == "nivel" else "Calculation=Sum", url)
