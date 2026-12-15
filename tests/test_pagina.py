import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from prev_nivel.historico import anexar
from prev_nivel.pagina import blocos, gerar, media_observada


class TestPagina(unittest.TestCase):
    def test_media_por_hora_com_postos_disponiveis(self):
        horas = [[0, None, 6, 3], [None, 4, 0, None], [1, None, None, None]]
        medias = [media_observada(hora) for hora in horas]
        self.assertEqual(medias, [3, 2, 1])
        self.assertEqual(blocos(medias * 4), [6] * 4)
        ausente = media_observada([None] * 4)
        self.assertIsNone(ausente)
        self.assertEqual(blocos([ausente, 1, 2] + medias * 3), [None, 6, 6, 6])

    def test_sem_emissoes(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            gerar(pasta / "dados", pasta / "site")
            indice = json.loads((pasta / "site/indice.json").read_text())
            self.assertEqual(indice["ids"], [])
            self.assertTrue((pasta / "site/index.html").exists())
            self.assertGreater((pasta / "site/piracicaba.webp").stat().st_size, 0)

    def test_falha_ssd_sem_nova_previsao(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            e = "20261213030700000000"
            inicio = "2026-12-13T03:07Z"
            anexar(
                pasta / "dados", "execucoes", "2026-12",
                [(e, 26, inicio, "chuva", "erro", 0, "timeout", "local", inicio, "", "", "")],
            )
            gerar(pasta / "dados", pasta / "site")
            indice = json.loads((pasta / "site/indice.json").read_text())
            self.assertEqual(indice["falhas_ssd"], ["chuva"])
            self.assertEqual(indice["ultima"], e)
            self.assertIsNone(indice["leitura"])

    def test_revisao_na_virada_do_mes(self):
        with TemporaryDirectory() as tmp:
            dados = Path(tmp) / "dados"
            site = Path(tmp) / "site"
            e = "20261231230700000000"
            proxima = "20270101010700000000"
            inicio = "2026-12-31T23:00Z"
            for mes, chave, fonte in [
                ("2026-12", e, "modelo_open_meteo"),
                ("2027-01", proxima, "nivel"),
            ]:
                anexar(
                    dados,
                    "execucoes",
                    mes,
                    [(chave, 27, inicio, fonte, "ok", 12, "", "local", inicio, "", "", "")],
                )
            anexar(dados, "ssd_pcj", "2026-12", [(e, 27, "2026-12-31T21:00Z", 3.2, "")])
            anexar(
                dados,
                "ssd_pcj",
                "2027-01",
                [
                    (proxima, 27, "2026-12-31T21:00Z", 4.0, ""),
                    (proxima, 27, "2026-12-31T23:00Z", 3.5, ""),
                ],
            )
            anexar(
                dados,
                "previsoes_nivel",
                "2026-12",
                [
                    (
                        e,
                        27,
                        "open_meteo",
                        inicio,
                        f"2027-01-01T{i:02d}:00Z",
                        i + 1,
                        3.1,
                        2,
                        2.5,
                        2.9,
                        3,
                        3.2,
                        3.4,
                        4,
                        0,
                        0,
                        0,
                        0,
                        100,
                    )
                    for i in range(12)
                ],
            )
            gerar(dados, site)
            indice = json.loads((site / "indice.json").read_text())
            self.assertEqual(indice["leitura"], ["2027-01-01T00:00Z", 3.5])
            self.assertEqual(indice["metricas"]["open_meteo"][0], [1, 0.5, -0.5, 1])
            self.assertEqual(indice["metricas"]["open_meteo"][1], [0, 0, 0, 0])
            previa = (site / "boletins" / f"{e}-open_meteo.html").read_text()
            self.assertIn('property="og:title"', previa)
            self.assertIn(f"{e}-open_meteo.jpg", previa)
            self.assertIn(f"emissao={e}&amp;cenario=open_meteo", previa)
            self.assertTrue((site / "boletins" / f"{e}-open_meteo.jpg").is_file())
            self.assertIn('property="og:image"', (site / "index.html").read_text())
            salvo = json.loads((site / f"{e}.json").read_text())
            self.assertEqual(salvo["obs"][-2:], [3.2, 3.1])
            self.assertIsNone(salvo["obs"][0])
            self.assertNotIn("local", str(salvo))

    def test_chuva_por_emissao(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            site = pasta / "site"
            mes = "2026-12"
            ref = "2026-12-12T00:00Z"
            ids = ["20261212000700000000", "20261212001700000000"]
            for i, e in enumerate(ids):
                anexar(
                    pasta,
                    "execucoes",
                    mes,
                    [(e, 27, ref, "modelo_open_meteo", "ok", 12, "", "local", ref, "", "", "")],
                )
                anexar(
                    pasta,
                    "previsoes_nivel",
                    mes,
                    [
                        (
                            e,
                            27,
                            "open_meteo",
                            ref,
                            f"2026-12-12T{h:02d}:00Z",
                            h,
                            3,
                            2,
                            2.5,
                            2.9,
                            3,
                            3.2,
                            3.4,
                            4,
                            0,
                            0,
                            0,
                            0,
                            100,
                        )
                        for h in range(1, 13)
                    ],
                )
                if not i:
                    anexar(
                        pasta,
                        "ssd_pcj",
                        mes,
                        [
                            (e, p, f"2026-12-11T{h:02d}:00Z", "", 1)
                            for p in (74, 25, 26, 27)
                            for h in range(12, 24)
                        ],
                    )
                    anexar(
                        pasta,
                        "open_meteo",
                        mes,
                        [
                            (e, p, f"2026-12-12T{h:02d}:00Z", 2)
                            for p in (74, 25, 26, 27)
                            for h in range(1, 13)
                        ],
                    )
                else:
                    anexar(pasta, "open_meteo", mes, [(e, 27, "2026-12-12T01:00Z", 6)])
            gerar(pasta, site)
            self.assertTrue((site / "historico.html").is_file())
            self.assertEqual(json.loads((site / "indice.json").read_text())["ids"], ids[::-1])
            boletins = site / "boletins"
            self.assertEqual(list(boletins.glob("*.jpg")), [boletins / f"{ids[-1]}-open_meteo.jpg"])
            antigo = (boletins / f"{ids[0]}-open_meteo.html").read_text()
            self.assertNotIn("og:", antigo)
            self.assertIn(f"emissao={ids[0]}", antigo)
            self.assertNotIn("og:", (site / "historico.html").read_text())
            for i, e in enumerate(ids):
                lote = json.loads((site / f"{e}.json").read_text())
                self.assertEqual(lote["chuva"], [3] * 4)
                self.assertEqual(lote["cenarios"]["open_meteo"]["chuva"], [6 + i, 6, 6, 6])
