import json
import unittest
from datetime import timedelta

from prev_nivel.fontes.open_meteo import consulta, grade
from tests.amostras import T


class TestOpenMeteo(unittest.TestCase):
    def test_chuva(self):
        horas = [
            (T.replace(minute=0) + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(13)
        ]
        obj = dict(
            latitude=-22,
            longitude=-47,
            utc_offset_seconds=0,
            hourly_units=dict(precipitation="mm"),
            hourly=dict(time=horas, precipitation=[0] * 13),
        )
        self.assertEqual(len(grade(json.dumps(obj), T)), 12)
        horas.pop()
        self.assertRaises(ValueError, grade, json.dumps(obj), T)

    def test_localizacao_e_janela(self):
        _, _, url, _ = consulta(27)
        self.assertIn("latitude=-22.724445&longitude=-47.658298", url)
        self.assertIn("forecast_hours=13", url)
