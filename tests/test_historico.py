import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from prev_nivel.fontes.ssd_pcj import horario
from prev_nivel.historico import formatar, ler
from prev_nivel.verificar import verificar
from tests.amostras import REGUA, T


class TestHistorico(unittest.TestCase):
    def test_precisao(self):
        self.assertEqual(formatar(0.105), "0.11")
        self.assertEqual(formatar(0), "0.00")
        self.assertEqual(formatar(5.5265, 3), "5.527")

    def test_revisao_open_meteo_na_virada(self):
        from prev_nivel.historico import salvar

        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            for i in range(2):
                agora = T.replace(minute=0) - timedelta(hours=2 - i)
                linhas = [
                    (
                        "",
                        (agora + timedelta(hours=h)).isoformat(),
                        0.25 if i and h == 1 else 0,
                        -22,
                        -47,
                    )
                    for h in range(1, 13)
                ]
                salvar(pasta, agora, "teste", [(27, "open_meteo", agora.isoformat(), "", linhas)])
            novos = list(ler(pasta, "open_meteo", "2026-12"))
            self.assertEqual(
                [r[2:] for r in novos],
                [["2026-12-01T01:00Z", "0.25"], ["2026-12-01T12:00Z", "0.00"]],
            )
            verificar("2026-12", pasta)

    def test_rollback_em_falha_de_escrita(self):
        from unittest.mock import patch

        from prev_nivel.historico import anexar, salvar

        def gravar(pasta, fonte, mes, linhas):
            anexar(pasta, fonte, mes, linhas)
            if fonte == "execucoes":
                raise OSError("falha simulada")

        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            lote = [(27, "nivel", T.isoformat(), "", horario(REGUA, T, False))]
            salvar(pasta, T, "teste", lote)

            def snapshot():
                return {p: p.read_bytes() for p in pasta.rglob("*.csv")}

            original = snapshot()
            with patch("prev_nivel.historico.anexar", side_effect=gravar):
                with self.assertRaises(OSError):
                    salvar(
                        pasta,
                        T + timedelta(seconds=1),
                        "teste",
                        [(26, "nivel", T.isoformat(), "", lote[0][-1])],
                    )
            self.assertEqual(original, snapshot())
            with self.assertRaises(ValueError):
                salvar(pasta, T, "teste", lote)
