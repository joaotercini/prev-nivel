import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from prev_nivel.comum import HORA
from prev_nivel.historico import ler, salvar
from prev_nivel.pagina import gerar
from prev_nivel.previsao import emitir, entradas, reproduzir
from prev_nivel.verificar import verificar
from tests.amostras import T


def lotes(falha=False):
    ref = T.replace(minute=0)
    for p in (27, 26, 25, 74):
        for fonte, valor in (("nivel", 10 if p == 74 else 3), ("chuva", 0)):
            linhas = [((ref - h * HORA).isoformat(), "", valor) for h in range(72, 0, -1)]
            yield p, fonte, T.isoformat(), "", linhas
        for fonte, ciclo, n in (("wrf_cptec", "2026-12-01T00:00Z", 12), ("open_meteo", "", 12)):
            if falha and p == 26 and fonte == "wrf_cptec":
                yield p, fonte, T.isoformat(), "timeout", []
            else:
                yield (
                    p,
                    fonte,
                    T.isoformat(),
                    "",
                    [(ciclo, (ref + h * HORA).isoformat(), 1, -22, -47) for h in range(1, n + 1)],
                )
        yield p, "ecmwf_ifs025", T.isoformat(), "", [(i, -22, -47, [i] * 12) for i in range(51)]


class TestPrevisao(unittest.TestCase):
    def test_cenarios_e_revisao_posterior(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            salvar(pasta, T, "teste", list(lotes()))
            self.assertEqual(emitir(pasta, T), 0)
            registros = list(ler(pasta, "previsoes_nivel", "2026-12"))
            self.assertEqual(len(registros), 36)
            self.assertEqual(registros[0][4], "2026-12-01T02:00Z")
            self.assertEqual(registros[-1][4], "2026-12-01T13:00Z")
            with self.assertRaises(ValueError):
                emitir(pasta, T)
            novos = [((T.replace(minute=0) - h * HORA).isoformat(), "", 5) for h in (3, 2, 1)]
            salvar(pasta, T + HORA / 60, "teste", [(27, "nivel", T.isoformat(), "", novos)])
            self.assertEqual(reproduzir(pasta, registros[0][0]), 36)
            d, media = entradas(pasta, T)
            self.assertEqual(d["H27"][-1], 3)
            self.assertEqual(media("ecmwf_ifs025")[50, 0], 50)
            verificar("2026-12", pasta)

    def test_falha_isolada(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            salvar(pasta, T, "teste", list(lotes(True)))
            self.assertEqual(emitir(pasta, T), 1)
            resultados = list(ler(pasta, "previsoes_nivel", "2026-12"))
            self.assertEqual(len(resultados), 24)
            self.assertNotIn("wrf_cptec", {r[2] for r in resultados})
            verificar("2026-12", pasta)

    def test_historico_curto(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            dados = list(lotes())
            p, f, t, erro, linhas = dados[0]
            dados[0] = p, f, t, erro, linhas[-3:]
            salvar(pasta, T, "teste", dados)
            self.assertEqual(emitir(pasta, T), 1)
            self.assertEqual(list(ler(pasta, "previsoes_nivel", "2026-12")), [])
            verificar("2026-12", pasta)

    def test_contingencia_recuperacao_e_reproducao(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            dados = [
                (p, f, t, "sem dados", []) if p in (25, 74) and f in ("nivel", "chuva")
                else (p, f, t, erro, linhas)
                for p, f, t, erro, linhas in lotes()
            ]
            salvar(pasta, T, "teste", dados)
            self.assertEqual(emitir(pasta, T), 0)
            diario = list(ler(pasta, "execucoes", "2026-12"))
            for linha in diario[-3:]:
                self.assertEqual(linha[4:7], ["contingencia", "12", "H74 P74 H25 P25"])
            chave = diario[-1][0]
            novo = T + HORA / 60
            salvar(pasta, novo, "teste", list(lotes()))
            self.assertEqual(emitir(pasta, novo), 0)
            self.assertEqual(list(ler(pasta, "execucoes", "2026-12"))[-1][4], "ok")
            self.assertEqual(reproduzir(pasta, chave), 36)
            verificar("2026-12", pasta)
            gerar(pasta, pasta / "site")
            site = pasta / "site"
            antigo = json.loads((site / f"{chave}.json").read_text())
            self.assertEqual(antigo["contingencia"], ["Aimaratá (nível e chuva)", "Carioba (nível e chuva)"])
            self.assertEqual(antigo["chuva"], [0] * 4)
            atual = json.loads((site / "indice.json").read_text())["ids"][0]
            self.assertNotIn("contingencia", json.loads((site / f"{atual}.json").read_text()))
            arquivo = pasta / "execucoes/2026-12.csv"
            arquivo.write_text(arquivo.read_text().replace("H74 P74 H25 P25", "H25"))
            with self.assertRaises(ValueError):
                verificar("2026-12", pasta)

    def test_falha_posto_obrigatorio(self):
        for posto in (26, 27):
            for fonte in ("nivel", "chuva"):
                with self.subTest(posto=posto, fonte=fonte), TemporaryDirectory() as tmp:
                    pasta = Path(tmp)
                    dados = [
                        (p, f, t, "timeout", []) if (p, f) == (posto, fonte) else (p, f, t, erro, linhas)
                        for p, f, t, erro, linhas in lotes()
                    ]
                    salvar(pasta, T, "teste", dados)
                    self.assertEqual(emitir(pasta, T), 1)
                    self.assertFalse(list(ler(pasta, "previsoes_nivel", "2026-12")))
                    verificar("2026-12", pasta)
