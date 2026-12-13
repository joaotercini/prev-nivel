import unittest
from pathlib import Path

import numpy as np

from prev_nivel.modelo import prever


class TestModelo(unittest.TestCase):
    def test_referencia_sos_piracicaba(self):
        # Caso original de 10/12/2026 às 15 h de São Paulo, sem arredondar entradas.
        with np.load(Path(__file__).parent / "dados/referencia.npz") as dados:
            quantis, probabilidades = prever(dados, dados["chuva"])
            np.testing.assert_allclose(quantis, dados["quantis"][1:], atol=1e-10, rtol=0)
            np.testing.assert_allclose(probabilidades, dados["probabilidades"], atol=1e-10, rtol=0)

    def test_carioba_invalida(self):
        with np.load(Path(__file__).parent / "dados/referencia.npz") as amostra:
            dados = dict(amostra)
        dados["H74"][0] = 3
        with self.assertRaisesRegex(ValueError, "H74"):
            prever(dados, dados["chuva"])
