"""Coordena as consultas e persiste os resultados de uma execução."""

import os
import ssl
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import cache
from urllib.request import Request, urlopen

from .comum import FORMATO, HISTORICO, HORA, OPCIONAIS
from .fontes import ecmwf_ifs025, open_meteo, ssd_pcj, wrf_cptec
from .historico import carregar_recente, salvar
from .postos import POSTOS


@cache
def certificados():
    contexto = ssl.create_default_context()
    if sys.platform == "darwin" and not contexto.get_ca_certs() and not os.getenv("SSL_CERT_FILE"):
        contexto.load_verify_locations("/etc/ssl/cert.pem")
    return contexto


def baixar(url):
    with urlopen(url, timeout=30, context=certificados()) as resposta:
        if isinstance(url, Request):
            faixa = url.get_header("Range").split("=")[1]
            if resposta.status != 206 or not resposta.headers.get("Content-Range", "").startswith(
                f"bytes {faixa}/"
            ):
                raise ValueError("servidor não atendeu ao intervalo GRIB")
        return resposta.read()


def consultas(agora, horas=3):
    for posto in POSTOS:
        yield from ssd_pcj.consultas(posto, agora, horas)
        yield open_meteo.consulta(posto)


def consultar(consulta, obter, agora):
    posto, fonte, url, interpretar = consulta
    try:
        linhas = interpretar(obter(url), agora)
        erro = ""
    except Exception as exc:
        linhas = []
        erro = f"{type(exc).__name__}: {exc}"[:300]
    return posto, fonte, datetime.now(UTC).isoformat(), erro, linhas


def coletar(pasta, obter=baixar, agora=None):
    agora = agora or datetime.now(UTC)
    if agora.tzinfo is None:
        raise ValueError("informe o fuso da coleta")
    agora = agora.astimezone(UTC)
    if obter is baixar:
        certificados()
    historico = carregar_recente(pasta, agora)
    # Recompõe a janela após a partida ou interrupções, sem imputar dados.
    completo = all(
        (str(p), (agora - h * HORA).strftime(FORMATO), i) in historico[0]
        for p in POSTOS
        for i in (0, 1)
        for h in range(4, HISTORICO + 1)
    )
    horas = 3 if completo else HISTORICO
    with ThreadPoolExecutor(max_workers=3) as pool:
        lotes = list(pool.map(lambda c: consultar(c, obter, agora), consultas(agora, horas)))
        if not completo:
            # Se faltar uma hora antiga, preserve ao menos as observações recentes.
            curtas = {c[:2]: c for c in consultas(agora)}
            for j, (p, f, _, erro, _) in enumerate(lotes):
                if erro and f in ("nivel", "chuva"):
                    lotes[j] = consultar(curtas[p, f], obter, agora)
    for fonte, consultar_grade in (
        ("wrf_cptec", lambda: wrf_cptec.previsao(historico[1], agora, obter)),
        ("ecmwf_ifs025", lambda: ecmwf_ifs025.consultar(agora, obter)),
    ):
        erro = ""
        try:
            dados = consultar_grade()
        except Exception as exc:
            dados = {}
            erro = f"{type(exc).__name__}: {exc}"[:300]
        for posto in POSTOS:
            linhas = dados.get(posto, [])
            falha = erro or ("" if linhas else f"{fonte} sem previsão para o posto")
            lotes.append((posto, fonte, datetime.now(UTC).isoformat(), falha, linhas))
    for posto, fonte, _, erro, linhas in lotes:
        print(f"{posto} {fonte} {erro or len(linhas)}")
    salvar(pasta, agora, os.getenv("GITHUB_SHA", "local"), lotes, historico)
    # Falhas opcionais continuam no diário. A emissão decide se há dados suficientes.
    return int(any(
        erro and not (p in OPCIONAIS and f in ("nivel", "chuva"))
        for p, f, _, erro, _ in lotes
    ))
