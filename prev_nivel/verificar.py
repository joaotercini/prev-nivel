"""Valida os vínculos e as contagens dos CSVs sem acessar as APIs."""

import sys
from datetime import datetime, timedelta
from pathlib import Path

from .comum import FORMATO, JANELA, numero
from .fontes.wrf_cptec import HORIZONTE
from .historico import anteriores, carregar, formatar, ler


def exigir(condicao, detalhe):
    if not condicao:
        raise ValueError(f"histórico inconsistente: {detalhe}")


def verificar(mes, pasta=Path("dados")):
    registros = {}
    print(f"Verificando {mes}")
    ciclos = {}
    for execucao, posto, inicio, fonte, status, n, erro, *extras in ler(pasta, "execucoes", mes):
        chave = (execucao, posto, fonte)
        exigir(not registros or execucao >= next(reversed(registros))[0], chave)
        exigir(inicio.startswith(mes) and chave not in registros, chave)
        exigir(datetime.fromisoformat(inicio).strftime("%Y%m%d%H%M%S%f") == execucao, chave)
        exigir(
            (status == "erro" and erro and n == "0")
            or (status == "ok" and not erro and int(n) > 0),
            chave,
        )
        registros[chave] = int(n)
        ciclos[chave] = extras[-1]
    exigir(registros, mes)
    estado, disponiveis = carregar(pasta, [anteriores(mes)])
    observados = {}
    for execucao, posto, hora, *valores in ler(pasta, "ssd_pcj", mes):
        chave = (execucao, posto, hora)
        exigir(chave not in observados and any(valores), chave)
        delta = datetime.strptime(execucao[:10], "%Y%m%d%H") - datetime.strptime(hora, FORMATO)
        exigir(timedelta(hours=1) <= delta <= timedelta(hours=3), chave)
        observados[chave] = valores
        for fonte, valor in zip(("nivel", "chuva"), valores, strict=True):
            if valor:
                exigir(valor == formatar(valor, 3 if fonte == "nivel" else 2), chave)
                exigir(registros.get((execucao, posto, fonte)) == 3, chave)
    mudancas = {}
    for fonte in ("open_meteo", "wrf_cptec"):
        for execucao, posto, fim, mm in ler(pasta, fonte, mes):
            chave = (execucao, posto, fonte)
            exigir(registros.get(chave) and numero(float(mm)) >= 0 and mm == formatar(mm), chave)
            lote = mudancas.setdefault(chave, {})
            exigir(fim not in lote, chave)
            lote[fim] = mm
    for chave, n in registros.items():
        execucao, posto, fonte = chave
        exigir(fonte in ("nivel", "chuva", "open_meteo", "wrf_cptec"), chave)
        if not n:
            continue
        inicio = datetime.strptime(execucao, "%Y%m%d%H%M%S%f")
        if fonte in ("nivel", "chuva"):
            exigir(n == 3, chave)
            i = 0 if fonte == "nivel" else 1
            for h in range(1, 4):
                hora = (inicio - timedelta(hours=h)).strftime("%Y-%m-%dT%H:00Z")
                valor = observados.get((execucao, posto, hora), ["", ""])[i]
                k = (posto, hora, i)
                if valor:
                    estado[k] = numero(float(valor))
                exigir(k in estado and (not i or estado[k] >= 0), chave)
        else:
            ciclo = ciclos[chave]
            base = inicio.replace(minute=0, second=0, microsecond=0)
            if fonte == "wrf_cptec":
                exigir(
                    n in (JANELA, HORIZONTE, 72) and datetime.strptime(ciclo, FORMATO) <= base,
                    chave,
                )
            else:
                exigir(fonte == "open_meteo" and not ciclo and n in (JANELA, 72), chave)
            # O histórico anterior do Open-Meteo começa à meia-noite UTC.
            primeiro = -base.hour if fonte == "open_meteo" and n == 72 else 1
            janela = {
                (base + timedelta(hours=h)).strftime(FORMATO) for h in range(primeiro, primeiro + n)
            }
            novos = mudancas.get(chave, {})
            exigir(novos.keys() <= janela, chave)
            for fim in janela:
                k = (fonte, posto, ciclo, fim)
                if fim in novos:
                    disponiveis[k] = novos[fim]
                exigir(k in disponiveis, (chave, fim))
    print(
        f"{len(registros)} consultas, {len(observados)} linhas observadas, "
        f"{sum(map(len, mudancas.values()))} linhas de chuva prevista"
    )


if __name__ == "__main__":
    if len(sys.argv) == 2:
        verificar(sys.argv[1])
    elif len(sys.argv) == 1:
        meses = sorted(p.stem for p in Path("dados/execucoes").glob("*.csv"))
        exigir(meses, "nenhum diário")
        for mes in meses:
            verificar(mes)
    else:
        sys.exit("Uso: python -m prev_nivel.verificar [AAAA-MM]")
