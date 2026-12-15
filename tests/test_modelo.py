import unittest
from pathlib import Path

import numpy as np

from prev_nivel.modelo import atributos, prever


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

    def test_lacunas_afetam_apenas_atributos_dependentes(self):
        with np.load(Path(__file__).parent / "dados/referencia.npz") as amostra:
            dados = dict(amostra)
        original = atributos(dados)
        dados["P25"][-4] = np.nan
        dados["H74"][-2] = np.nan
        obtido = atributos(dados)
        # H74 dif. 1 h e acumulados P25 em 6, 12, 24, 48 e 72 h.
        original[[19, 36, 40, 44, 48, 52]] = np.nan
        np.testing.assert_allclose(obtido, original, atol=1e-10, rtol=0)
        dados["P25"][-1] = np.inf
        with self.assertRaises(ValueError):
            atributos(dados)
