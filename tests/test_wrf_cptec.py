import unittest
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from prev_nivel.fontes.wrf_cptec import HORA, diferenca, intervalo, previsao
from prev_nivel.historico import carregar_recente, ler, salvar
from prev_nivel.postos import POSTOS
from prev_nivel.verificar import verificar

T = datetime(2026, 12, 12, tzinfo=UTC)
INV = b"258:100:d=2026121200:APCP:surface:0-1 day acc fcst:\n259:250:d=2026121200:ACPCP:"


class TestWrfCptec(unittest.TestCase):
    def test_inventario(self):
        self.assertEqual(intervalo(INV, T), (100, 249))
        self.assertRaises(ValueError, intervalo, INV, T + HORA)

    def test_arredondamento(self):
        self.assertEqual(diferenca(19.384, 19.388, 0.008, 0.004), 0)
        self.assertRaises(ValueError, diferenca, 18, 19, 0.008, 0.004)

    def test_grade_compartilhada_e_cache(self):
        def baixar(url):
            if not isinstance(url, str):
                self.assertEqual(url.get_header("Range"), "bytes=100-249")
                return b"grib"
            if url.endswith(".inv"):
                return INV
            if url.endswith("/00/"):
                return "".join(
                    f'href="WRF_cpt_07KM_2026121200_{T + h * HORA:%Y%m%d%H}.{ext}"'
                    for h in range(74)
                    for ext in ("grib2", "inv")
                ).encode()
            return b'href="00/"'

        def extrair(raw, rodada, validade):
            return {i: (-22, -47, (validade - rodada) // HORA, 0.004) for i in POSTOS}

        with (
            TemporaryDirectory() as tmp,
            patch("prev_nivel.fontes.wrf_cptec.pontos", side_effect=extrair) as mock,
        ):
            pasta = Path(tmp)
            for hora in (T, T + HORA):
                dados = previsao(carregar_recente(pasta, hora)[1], hora, baixar)
                self.assertEqual([v[2] for v in dados[27]], [1] * (48 if hora == T else 12))
                salvar(
                    pasta,
                    hora,
                    "teste",
                    [(i, "wrf_cptec", hora.isoformat(), "", v) for i, v in dados.items()],
                )
            self.assertEqual(mock.call_count, 48)
            self.assertEqual(len(list(ler(pasta, "wrf_cptec", "2026-12"))), 192)
            verificar("2026-12", pasta)

    def test_complemento(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)

            def acumulado(raw, rodada, validade):
                return {i: (-22, -47, (validade - rodada) // HORA, 0.004) for i in POSTOS}

            with (
                patch(
                    "prev_nivel.fontes.wrf_cptec.rodada_disponivel",
                    return_value=(T, ["https://example.invalid/campo"] * 49),
                ),
                patch("prev_nivel.fontes.wrf_cptec.pontos", side_effect=acumulado) as mock,
            ):
                for hora in (T, T + 37 * HORA):
                    dados = previsao(carregar_recente(pasta, hora)[1], hora, lambda _: INV)
                    salvar(
                        pasta,
                        hora,
                        "teste",
                        [(i, "wrf_cptec", hora.isoformat(), "", v) for i, v in dados.items()],
                    )
                # 48 campos iniciais, 1 de referência e 37 adicionais.
                self.assertEqual(mock.call_count, 86)
                self.assertEqual(len(list(ler(pasta, "wrf_cptec", "2026-12"))), 85 * 4)
                verificar("2026-12", pasta)
