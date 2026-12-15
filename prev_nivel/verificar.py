"""Valida os vínculos e as contagens dos CSVs sem acessar as APIs."""

import sys
from datetime import datetime, timedelta
from pathlib import Path

from .comum import CENARIOS, FORMATO, HISTORICO, JANELA, OPCIONAIS, numero
from .fontes.wrf_cptec import HORIZONTE
from .historico import anteriores, carregar, formatar, ler, series_observadas


def exigir(condicao, detalhe):
    if not condicao:
        raise ValueError(f"histórico inconsistente: {detalhe}")


def verificar_modelo(pasta, mes, registros):
    membros = {}
    for e, p, m, *valores in ler(pasta, "ecmwf_ifs025", mes):
        chave = e, p, "ecmwf_ifs025"
        vistos = membros.setdefault(chave, set())
        exigir(registros.get(chave) == 51 and int(m) not in vistos and 0 <= int(m) < 51, chave)
        exigir(all(numero(float(v)) >= 0 and formatar(v) == v for v in valores), chave)
        vistos.add(int(m))
    horizontes = {}
    for e, p, fonte, ref, fim, h, nivel, *valores in ler(pasta, "previsoes_nivel", mes):
        chave = e, p, "modelo_" + fonte
        vistos = horizontes.setdefault(chave, set())
        inicio = datetime.strptime(e[:10], "%Y%m%d%H")
        exigir(p == "27" and fonte in CENARIOS and registros.get(chave) == JANELA, chave)
        exigir(1 <= int(h) <= JANELA and int(h) not in vistos, chave)
        exigir(
            ref == inicio.strftime(FORMATO)
            and fim == (inicio + timedelta(hours=int(h))).strftime(FORMATO),
            chave,
        )
        exigir(
            all(
                (e, posto, f) in registros
                and (registros[e, posto, f] or (int(posto) in OPCIONAIS and f in ("nivel", "chuva")))
                for posto in ("74", "25", "26", "27")
                for f in ("nivel", "chuva", fonte)
            ),
            chave,
        )
        exigir(formatar(numero(float(nivel)), 3) == nivel, chave)
        q = [numero(float(v)) for v in valores[:7]]
        prob = [numero(float(v)) for v in valores[7:]]
        exigir(q == sorted(q) and min(prob) >= 0 and abs(sum(prob) - 100) < 0.00001, chave)
        vistos.add(int(h))
    for e in {r[0] for r in registros if r[2].startswith("modelo_")}:
        exigir(all((e, "27", "modelo_" + f) in registros for f in CENARIOS), e)
    for chave, n in registros.items():
        if chave[2] == "ecmwf_ifs025":
            exigir(n in (0, 51) and len(membros.get(chave, ())) == n, chave)
        elif chave[2].startswith("modelo_"):
            exigir(n in (0, JANELA) and len(horizontes.get(chave, ())) == n, chave)
    return sum(map(len, horizontes.values()))


def verificar(mes, pasta=Path("dados")):
    registros = {}
    lacunas = {}
    print(f"Verificando {mes}")
    ciclos = {}
    for execucao, posto, inicio, fonte, status, n, erro, *extras in ler(pasta, "execucoes", mes):
        chave = (execucao, posto, fonte)
        exigir(not registros or execucao >= next(reversed(registros))[0], chave)
        exigir(inicio.startswith(mes) and chave not in registros, chave)
        exigir(datetime.fromisoformat(inicio).strftime("%Y%m%d%H%M%S%f") == execucao, chave)
        exigir(
            (status == "erro" and erro and n == "0")
            or (status == "ok" and not erro and int(n) > 0)
            or (status == "contingencia" and fonte.startswith("modelo_") and erro and int(n) == JANELA),
            chave,
        )
        if fonte.startswith("modelo_") and int(n):
            exigir(lacunas.setdefault(execucao, erro) == erro, chave)
        registros[chave] = int(n)
        ciclos[chave] = extras[-1]
    exigir(registros, mes)
    total = verificar_modelo(pasta, mes, registros)
    estado, disponiveis = carregar(pasta, [anteriores(mes)])
    observados = {}
    for execucao, posto, hora, *valores in ler(pasta, "ssd_pcj", mes):
        chave = (execucao, posto, hora)
        exigir(chave not in observados and any(valores), chave)
        delta = datetime.strptime(execucao[:10], "%Y%m%d%H") - datetime.strptime(hora, FORMATO)
        exigir(timedelta(hours=1) <= delta <= timedelta(hours=HISTORICO), chave)
        observados[chave] = valores
        for fonte, valor in zip(("nivel", "chuva"), valores, strict=True):
            if valor:
                exigir(valor == formatar(valor, 3 if fonte == "nivel" else 2), chave)
                exigir(delta <= timedelta(hours=registros.get((execucao, posto, fonte), 0)), chave)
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
        if fonte.startswith("modelo_") and execucao in lacunas:
            ref = datetime.strptime(execucao[:10], "%Y%m%d%H")
            series = series_observadas(estado, ref)
            exigir(lacunas.pop(execucao) == " ".join(k for k, v in series.items() if None in v), chave)
        if fonte in ("ecmwf_ifs025", *("modelo_" + f for f in CENARIOS)):
            continue
        exigir(fonte in ("nivel", "chuva", "open_meteo", "wrf_cptec"), chave)
        if not n:
            continue
        inicio = datetime.strptime(execucao, "%Y%m%d%H%M%S%f")
        if fonte in ("nivel", "chuva"):
            exigir(n in (3, HISTORICO), chave)
            i = 0 if fonte == "nivel" else 1
            for h in range(1, n + 1):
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
        f"{sum(map(len, mudancas.values()))} linhas de chuva prevista, {total} previsões de nível"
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
