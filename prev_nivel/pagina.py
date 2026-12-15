"""Prepara o site público sem publicar os arquivos internos do modelo."""

import argparse
import json
import shutil
from collections import defaultdict
from datetime import datetime
from itertools import groupby
from pathlib import Path
from statistics import fmean

from . import previas
from .comum import CENARIOS, FORMATO, HORA, JANELA
from .historico import ler
from .postos import POSTOS as CADASTRO


def escrever(arquivo, dados):
    arquivo.write_text(json.dumps(dados, separators=(",", ":"), allow_nan=False), encoding="utf-8")


POSTOS = ("74", "25", "26", "27")


def blocos(valores):
    """Soma três horas completas. Ausência de medição não representa chuva zero."""
    return [
        None if None in valores[i : i + 3] else round(sum(valores[i : i + 3]), 6)
        for i in range(0, JANELA, 3)
    ]


def media_observada(valores):
    disponiveis = [v for v in valores if v is not None]
    return fmean(disponiveis) if disponiveis else None


def media(valores):
    valores = list(valores)
    return None if None in valores else fmean(valores)


def chuvas_mes(dados, mes):
    alteracoes = defaultdict(dict)
    ciclos = {}
    for e, posto, _, fonte, status, *resto in ler(dados, "execucoes", mes):
        if fonte == "wrf_cptec" and status == "ok":
            ciclos[e, posto] = resto[-1]
    for e, posto, inicio, _, chuva in ler(dados, "ssd_pcj", mes):
        if chuva:
            fim = datetime.strptime(inicio, FORMATO) + HORA
            alteracoes[e]["ssd_pcj", posto, "", fim] = float(chuva)
    for fonte in ("open_meteo", "wrf_cptec"):
        for e, posto, fim, chuva in ler(dados, fonte, mes):
            ciclo = ciclos[e, posto] if fonte == "wrf_cptec" else ""
            alteracoes[e][fonte, posto, ciclo, datetime.strptime(fim, FORMATO)] = float(chuva)
    return alteracoes, ciclos


def ensemble_mes(dados, mes):
    """O CSV contém 51 linhas consecutivas por posto e emissão."""

    for e, grupo in groupby(ler(dados, "ecmwf_ifs025", mes), key=lambda r: r[0]):
        membros = {(p, int(m)): list(map(float, mm)) for _, p, m, *mm in grupo}
        if membros.keys() == {(p, m) for p in POSTOS for m in range(51)}:
            yield e, blocos([fmean(linha[i] for linha in membros.values()) for i in range(JANELA)])


def gerar(dados, destino):
    destino.mkdir(parents=True, exist_ok=True)
    for arquivo in (Path(__file__).resolve().parents[1] / "site").iterdir():
        if arquivo.suffix in {".html", ".js", ".css", ".webp"}:
            shutil.copyfile(arquivo, destino / arquivo.name)

    shutil.copyfile(destino / "index.html", destino / "historico.html")
    chuvas = {}
    niveis = {}
    indice = []
    ultima = None
    falhas_ssd = set()
    # A média SSD vem identificada pelo início. No gráfico, usamos o fim da hora.
    for arquivo in sorted((dados / "execucoes").glob("*.csv")):
        mes = arquivo.stem
        alteracoes, ciclos = chuvas_mes(dados, mes)
        ensembles = dict(ensemble_mes(dados, mes))
        observacoes = defaultdict(list)
        for e, posto, inicio, nivel, _ in ler(dados, "ssd_pcj", mes):
            if posto == "27" and nivel:
                fim = datetime.strptime(inicio, FORMATO) + HORA
                observacoes[e].append((fim, float(nivel)))
        lotes = defaultdict(dict)
        contingencias = {}
        for e, posto, _, fonte, status, _, detalhe, _, recebido, *_ in ler(dados, "execucoes", mes):
            if e != ultima:
                ultima = e
                falhas_ssd.clear()
            if fonte in ("nivel", "chuva") and status == "erro":
                falhas_ssd.add(fonte)
            if posto != "27":
                continue
            if fonte.startswith("modelo_") and status in ("ok", "contingencia"):
                if status == "contingencia":
                    series = detalhe.split()
                    contingencias[e] = [
                        CADASTRO[p][0] + " (" + " e ".join(
                            nome for tipo, nome in (("H", "nível"), ("P", "chuva")) if f"{tipo}{p}" in series
                        ) + ")"
                        for p in sorted({int(k[1:]) for k in series})
                    ]
                lotes[e][fonte.removeprefix("modelo_")] = {"emissao": recebido, "horas": []}
        for e, posto, fonte, ref, _, h, nivel, *valores in ler(dados, "previsoes_nivel", mes):
            if posto == "27":
                c = lotes[e][fonte]
                c["ref"] = ref
                c["inicial"] = float(nivel)
                c["horas"].append([int(h), *map(float, valores)])
        for e in sorted(observacoes.keys() | lotes.keys() | alteracoes.keys()):
            chuvas.update(alteracoes[e])
            niveis.update(observacoes[e])
            if e not in lotes:
                continue
            if len(e) != 20 or not e.isdecimal():
                raise ValueError("Identificador de execução inválido")
            c = next(iter(lotes[e].values()))
            for cenario in lotes[e].values():
                if (cenario["ref"], cenario["inicial"]) != (c["ref"], c["inicial"]):
                    raise ValueError(f"Referências divergentes: {e}")
                cenario["horas"].sort()
                if [r[0] for r in cenario["horas"]] != list(range(1, JANELA + 1)):
                    raise ValueError(f"Emissão incompleta: {e}")
            ref = datetime.strptime(c["ref"], FORMATO)
            serie = [niveis.get(ref - i * HORA) for i in range(12, 0, -1)] + [c["inicial"]]
            passadas = blocos(
                [
                    media_observada(
                        chuvas.get(("ssd_pcj", p, "", ref - i * HORA)) for p in POSTOS
                    )
                    for i in range(11, -1, -1)
                ]
            )
            for fonte, cenario in lotes[e].items():
                if fonte == "ecmwf_ifs025":
                    cenario["chuva"] = ensembles.get(e, [None] * 4)
                else:
                    cenario["chuva"] = blocos(
                        [
                            media(
                                chuvas.get(
                                    (
                                        fonte,
                                        p,
                                        ciclos.get((e, p), "") if fonte == "wrf_cptec" else "",
                                        ref + h * HORA,
                                    )
                                )
                                for p in POSTOS
                            )
                            for h in range(1, JANELA + 1)
                        ]
                    )
            lote = {"obs": serie, "chuva": passadas, "cenarios": lotes[e]}
            if e in contingencias:
                lote["contingencia"] = contingencias[e]
            escrever(destino / f"{e}.json", lote)
            indice.append(e)
        if lotes:
            chuvas = {k: v for k, v in chuvas.items() if k[-1] >= ref - JANELA * HORA}

    # Compara P50 à última revisão disponível do observado, por hora de validade.
    metricas = {c: [[0, 0, 0, 0] for _ in range(JANELA)] for c in CENARIOS}
    ponte = previas.preparar(destino)
    for e in indice:
        lote = json.loads((destino / f"{e}.json").read_text())
        ref = datetime.strptime(next(iter(lote["cenarios"].values()))["ref"], FORMATO)
        previas.publicar(destino, e, lote, ponte, e == indice[-1])
        lote["realizado"] = [niveis.get(ref + h * HORA) for h in range(1, JANELA + 1)]
        escrever(destino / f"{e}.json", lote)
        for nome, c in lote["cenarios"].items():
            ref = datetime.strptime(c["ref"], FORMATO)
            for h, p05, _, _, p50, _, _, p95, *_ in c["horas"]:
                obs = niveis.get(ref + h * HORA)
                if obs is not None:
                    linha = metricas[nome][h - 1]
                    linha[0] += 1
                    linha[1] += abs(p50 - obs)
                    linha[2] += p50 - obs
                    linha[3] += p05 <= obs <= p95
    fim = max(niveis, default=None)
    escrever(
        destino / "indice.json",
        {
            "ids": indice[::-1],
            "ultima": ultima,
            "falhas_ssd": sorted(falhas_ssd),
            "leitura": [fim.strftime(FORMATO), niveis[fim]] if fim else None,
            "metricas": metricas,
        },
    )
    publicadas = set(indice)
    for arquivo in destino.glob("*.json"):
        if len(arquivo.stem) == 20 and arquivo.stem.isdecimal() and arquivo.stem not in publicadas:
            arquivo.unlink()
    print(f"Emissões preparadas em {destino}: {len(indice)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dados", type=Path, default=Path("dados"))
    gerar(parser.parse_args().dados, Path("_site"))
