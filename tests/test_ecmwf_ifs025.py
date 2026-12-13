import json
import unittest

from prev_nivel.comum import HORA
from prev_nivel.fontes.ecmwf_ifs025 import MEMBROS, ORDEM, consultar
from prev_nivel.postos import POSTOS
from tests.amostras import T


class TestEcmwf(unittest.TestCase):
    def test_horas_e_membros(self):
        dados = []
        for p in ORDEM:
            _, lat, lon = POSTOS[p]
            horas = {k: list(range(13)) for k in MEMBROS}
            horas["time"] = [(T + h * HORA).strftime("%Y-%m-%dT%H:00") for h in range(13)]
            dados.append(
                dict(
                    latitude=float(lat),
                    longitude=float(lon),
                    utc_offset_seconds=0,
                    hourly=horas,
                    hourly_units={k: "mm" for k in MEMBROS},
                )
            )

        def obter(url):
            self.assertIn("models=ecmwf_ifs025", url)
            return json.dumps(dados)

        resposta = consultar(T, obter)
        self.assertEqual(resposta[27][50][-1], list(range(1, 13)))
        dados[0]["hourly"][MEMBROS[-1]][1] = None
        with self.assertRaises(ValueError):
            consultar(T, obter)
