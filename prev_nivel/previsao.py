"""Emissões de nível do posto 27 com entradas disponíveis na execução."""

import argparse
import os
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .comum import CENARIOS, FORMATO, HISTORICO, HORA, JANELA, OPCIONAIS
from .historico import anteriores, carregar, formatar, gravar, ler, series_observadas
from .modelo import POSTOS_MODELO, prever


def entradas(pasta, agora):
    mes = agora.strftime("%Y-%m")
    chave = agora.strftime("%Y%m%d%H%M%S%f")
    ref = agora.replace(minute=0, second=0, microsecond=0)
    obs, chuva = carregar(
        pasta, (anteriores(mes), mes), (ref - HISTORICO * HORA).strftime(FORMATO), ate=chave
    )
    diario = {(int(r[1]), r[3]): r for r in ler(pasta, "execucoes", mes) if r[0] == chave}
    for p in POSTOS_MODELO:
        for fonte in ("nivel", "chuva"):
            status = diario[p, fonte][4]
            if status != "ok" and not (p in OPCIONAIS and status == "erro"):
                raise ValueError(f"Consulta indisponível: {fonte} no posto {p}")
    dados = {k: np.asarray(v, dtype=float) for k, v in series_observadas(obs, ref).items()}
    membros = {}
    for e, p, m, *valores in ler(pasta, "ecmwf_ifs025", mes):
        if e == chave:
            membros[int(p), int(m)] = [float(v) for v in valores]

    def chuva_media(fonte):
        pontos = []
        for p in POSTOS_MODELO:
            registro = diario[p, fonte]
            if registro[4] != "ok":
                raise ValueError(f"Consulta indisponível: {fonte} no posto {p}")
            if fonte == "ecmwf_ifs025":
                pontos.append([membros[p, i] for i in range(51)])
            else:
                pontos.append(
                    [
                        [
                            float(
                                chuva[
                                    fonte, str(p), registro[-1], (ref + h * HORA).strftime(FORMATO)
                                ][0]
                            )
                            for h in range(1, JANELA + 1)
                        ]
                    ]
                )
        return np.mean(pontos, axis=0)

    return dados, chuva_media


def calcular(dados, chuva, fonte, agora):
    execucao = agora.strftime("%Y%m%d%H%M%S%f")
    ref = agora.replace(minute=0, second=0, microsecond=0)
    q, probs = prever(dados, chuva)
    return [
        (
            execucao,
            "27",
            fonte,
            ref.strftime(FORMATO),
            (ref + h * HORA).strftime(FORMATO),
            str(h),
            formatar(dados["H27"][-1], 3),
            *(formatar(v, 3) for v in niveis),
            *(formatar(v, 6) for v in percentuais),
        )
        for h, (niveis, percentuais) in enumerate(zip(q, probs, strict=True), 1)
    ]


def reproduzir(pasta, execucao):
    agora = datetime.strptime(execucao, "%Y%m%d%H%M%S%f").replace(tzinfo=UTC)
    dados, chuva_media = entradas(pasta, agora)
    salvas = [
        tuple(r) for r in ler(pasta, "previsoes_nivel", agora.strftime("%Y-%m")) if r[0] == execucao
    ]
    if not salvas:
        raise ValueError("Não há previsões arquivadas para essa execução")
    for fonte in {r[2] for r in salvas}:
        esperado = [r for r in salvas if r[2] == fonte]
        if calcular(dados, chuva_media(fonte), fonte, agora) != esperado:
            raise ValueError(f"Previsões divergentes em {fonte}")
    return len(salvas)


def emitir(pasta, agora):
    mes = agora.strftime("%Y-%m")
    execucao = agora.strftime("%Y%m%d%H%M%S%f")
    if any(r[0] == execucao and r[3].startswith("modelo_") for r in ler(pasta, "execucoes", mes)):
        raise ValueError("Emissão já registrada")
    lacunas = ""
    try:
        dados, chuva_media = entradas(pasta, agora)
        lacunas = " ".join(k for k, v in dados.items() if np.isnan(v).any())
        if lacunas:
            print(f"::warning::Previsão em contingência. Séries incompletas: {lacunas}")
        erro_comum = ""
    except Exception as exc:
        erro_comum = f"{type(exc).__name__}: {exc}"
    saida, diario = [], []
    falhou = False
    for fonte in CENARIOS:
        erro = erro_comum
        if not erro:
            try:
                saida.extend(calcular(dados, chuva_media(fonte), fonte, agora))
            except Exception as exc:
                erro = f"{type(exc).__name__}: {exc}"
        falhou |= bool(erro)
        print(f"modelo_{fonte} {erro or JANELA}")
        diario.append(
            (
                execucao,
                27,
                agora.isoformat(),
                f"modelo_{fonte}",
                "erro" if erro else ("contingencia" if lacunas else "ok"),
                0 if erro else JANELA,
                erro[:300] or lacunas,
                os.getenv("GITHUB_SHA", "local"),
                datetime.now(UTC).isoformat(),
                "",
                "",
                "",
            )
        )
    gravar(pasta, mes, {"previsoes_nivel": saida, "execucoes": diario})
    return int(falhou)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reproduzir uma execução sem gravar novos dados")
    parser.add_argument("id_execucao")
    args = parser.parse_args()
    print(reproduzir(Path("dados"), args.id_execucao), "previsões conferidas")
