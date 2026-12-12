import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from prev_nivel.fontes.ssd_pcj import horario
from prev_nivel.verificar import verificar
from tests.amostras import REGUA, T


class TestVerificar(unittest.TestCase):
    def test_hora_observada_fora_da_janela(self):
        from prev_nivel.historico import salvar

        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            linhas = horario(REGUA, T, False)
            salvar(pasta, T, "teste", [(27, "nivel", T.isoformat(), "", linhas)])
            arquivo = pasta / "ssd_pcj/2026-12.csv"
            txt = arquivo.read_text()
            arquivo.write_text(txt + txt.splitlines()[1].replace("22:00Z", "17:00Z") + "\n")
            with self.assertRaises(ValueError):
                verificar("2026-12", pasta)
