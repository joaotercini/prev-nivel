import csv
import json
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from prev_nivel.coleta import coletar, consultas
from prev_nivel.historico import ler
from prev_nivel.verificar import verificar
from tests.amostras import REGUA, T


class TestColeta(unittest.TestCase):
    def test_postos(self):
        urls = list(consultas(T))
        self.assertEqual(len(set(u for _, _, u, _ in urls)), 12)
        for posto in {r[0] for r in urls}:
            self.assertEqual(
                {r[1] for r in urls if r[0] == posto}, {"nivel", "chuva", "open_meteo"}
            )

    def test_historico_e_falha_parcial(self):
        def obter(url):
            if "ssd." in url:
                return REGUA
            raise TimeoutError()

        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            for i in range(2):
                self.assertEqual(coletar(pasta, obter, T + timedelta(seconds=i)), 1)
            with (pasta / "execucoes/2026-12.csv").open() as f:
                log = list(csv.DictReader(f))
            self.assertEqual(
                [r["status"] for r in log], (["ok", "ok", "erro"] * 4 + ["erro"] * 4) * 2
            )
            self.assertNotEqual(log[0]["id_execucao"], log[16]["id_execucao"])
            self.assertNotIn("corpo_base64", log[0])
            self.assertEqual(len(list(ler(pasta, "ssd_pcj", "2026-12"))), 12)
            verificar("2026-12", pasta)

    def test_revisao_e_virada(self):
        def obter(url):
            if "IdParameter=2" in url:
                return regua
            raise TimeoutError()

        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            regua = REGUA
            coletar(pasta, obter, T)
            regua = REGUA.replace(b": 3", b": 4")
            coletar(pasta, obter, T + timedelta(seconds=1))
            linhas = list(ler(pasta, "ssd_pcj", "2026-12"))
            self.assertEqual(len(linhas), 16)
            self.assertEqual(linhas[2][-2:], ["3.000", ""])
            self.assertEqual(linhas[-1][-2:], ["4.000", ""])
            verificar("2026-12", pasta)

        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            regua = json.dumps(
                [dict(dateData=f"2026-11-30T{h}:00:00-03:00", valueData=h) for h in range(17, 21)]
            ).encode()
            coletar(pasta, obter, T - timedelta(hours=2))
            regua = regua.replace(b"T17:", b"T21:")
            coletar(pasta, obter, T - timedelta(hours=1))
            self.assertEqual(len(list(ler(pasta, "ssd_pcj", "2026-12"))), 4)
            verificar("2026-12", pasta)
