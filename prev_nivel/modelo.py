"""Inferência dos 12 regressores do SOS Piracicaba, sem reajuste."""

import hashlib
import json
from functools import cache
from pathlib import Path

import joblib
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from threadpoolctl import threadpool_limits

from .comum import HISTORICO, JANELA, OPCIONAIS, POSTOS_MODELO

MODELOS = Path(__file__).resolve().parents[1] / "modelos"
COTAS = [3.2, 3.7, 4.2, 4.7]
QUANTIS = [5, 25, 37.5, 50, 62.5, 75, 95]


@cache
def carregar_modelos():
    hashes = json.loads((MODELOS / "sha256.json").read_text())
    arquivos = [MODELOS / f"m{h}.joblib" for h in range(1, JANELA + 1)]
    for arquivo in arquivos:
        if hashlib.sha256(arquivo.read_bytes()).hexdigest() != hashes[arquivo.name]:
            raise ValueError(f"Modelo alterado: {arquivo.name}")
    return [joblib.load(arquivo) for arquivo in arquivos]


def atributos(dados):
    """Última linha das 55 variáveis observadas, na ordem do treinamento."""
    for posto in POSTOS_MODELO:
        for tipo in "HP":
            chave = f"{tipo}{posto}"
            x = dados[chave]
            if x.shape != (HISTORICO,) or np.isinf(x).any() or (posto not in OPCIONAIS and np.isnan(x).any()):
                raise ValueError(f"Série incompleta: {chave}")
            if tipo == "P" and np.any(x < 0):
                raise ValueError(f"Chuva negativa: {chave}")
    if np.any((dados["H74"] < 4) | (dados["H74"] > 15)):
        raise ValueError("H74 fora da faixa usada pelo SOS Piracicaba")
    valores = []
    for posto in (27, 26, 25, 74):
        x = dados[f"H{posto}"]
        valores.append(x[-1])
        valores.extend(x[-1] - x[-1 - h] for h in (1, 3, 6, 12, 24))
    valores.extend(dados[f"H{p}"][-1] - valores[0] for p in (25, 26, 74))
    # Mesma ordem de soma e subtração do código de referência.
    chuvas = [dados[f"P{p}"] for p in POSTOS_MODELO]
    acumulados = [np.r_[0.0, np.nancumsum(x)] for x in chuvas]
    for janela in (1, 3, 6, 12, 24, 48, 72):
        # Como no treino, só os acumulados que atravessam a lacuna ficam ausentes.
        for x, a in zip(chuvas, acumulados, strict=True):
            valores.append(np.nan if np.isnan(x[-janela:]).any() else a[-1] - a[-1 - janela])
    return np.asarray(valores)


def prever(dados, chuva):
    """Chuva média dos quatro postos, matriz (membros, 12)."""
    if (
        chuva.shape not in ((1, JANELA), (51, JANELA))
        or not np.isfinite(chuva).all()
        or np.any(chuva < 0)
    ):
        raise ValueError("Chuva futura inválida")
    v = atributos(dados)
    base = np.tile(v, (len(chuva), 1))
    quantis, probabilidades = [], []
    modelos = carregar_modelos()
    with threadpool_limits(limits=1):
        for h, (modelo, baixos, altos) in enumerate(modelos, 1):
            a = chuva[:, :h]
            w = min(6, h)
            x = np.column_stack(
                [
                    base,
                    a.sum(1),
                    a[:, : max(1, h // 2)].sum(1),
                    a[:, -w:].sum(1),
                    sliding_window_view(a, w, axis=1).sum(2).max(1),
                ]
            )
            erros = altos if v[0] >= 3 else baixos
            sim = v[0] + modelo.predict(x)[:, None] + erros
            if not np.isfinite(sim).all():
                raise ValueError(f"Simulação inválida em +{h}h")
            quantis.append(np.percentile(sim, QUANTIS))
            contagens = np.histogram(sim, [-np.inf, *COTAS, np.inf])[0][::-1]
            probabilidades.append(contagens / sim.size * 100)
    return np.asarray(quantis), np.asarray(probabilidades)
