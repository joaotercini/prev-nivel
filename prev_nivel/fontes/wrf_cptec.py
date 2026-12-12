"""Precipitação total WRF-CPTEC AMS 07 km em GRIB2."""

import re
from datetime import datetime
from urllib.error import HTTPError
from urllib.request import Request

from ..comum import FORMATO, HORA, JANELA, numero
from ..postos import POSTOS

RAIZ = "https://dataserver.cptec.inpe.br/dataserver_modelos/wrf/ams_07km/brutos/"
HORIZONTE = 48


def rodada_disponivel(agora, obter, cache):
    inicio = agora.replace(minute=0, second=0, microsecond=0)
    for dia in (agora, agora - 24 * HORA):
        url = RAIZ + dia.strftime("%Y/%m/%d/")
        try:
            horas = re.findall(rb'href="([0-9]{2})/"', obter(url))
        except HTTPError as exc:
            if exc.code == 404:
                continue
            raise
        for hh in sorted(horas, reverse=True):
            rodada = dia.replace(hour=int(hh), minute=0, second=0, microsecond=0)
            if rodada > agora:
                continue
            ciclo = rodada.strftime(FORMATO)
            if all(
                cache.get((ciclo, inicio + h * HORA), {}).keys() == POSTOS.keys()
                for h in range(1, JANELA + 1)
            ):
                return rodada, None
            pasta = url + hh.decode() + "/"
            arquivos = set(
                re.findall(rb'href="(WRF_cpt_07KM_\d{10}_\d{10}\.(?:inv|grib2))"', obter(pasta))
            )
            nomes = [
                f"WRF_cpt_07KM_{rodada:%Y%m%d%H}_{inicio + h * HORA:%Y%m%d%H}"
                for h in range(HORIZONTE + 1)
            ]
            if all(
                (nome + ext).encode() in arquivos for nome in nomes for ext in (".inv", ".grib2")
            ):
                return rodada, [pasta + nome for nome in nomes]
    raise ValueError("WRF sem rodada completa hoje ou ontem em UTC")


def intervalo(inventario, rodada):
    linhas = inventario.decode().splitlines()
    marcador = f":d={rodada:%Y%m%d%H}:APCP:surface:"
    indices = [i for i, linha in enumerate(linhas) if marcador in linha]
    if len(indices) != 1 or indices[0] + 1 >= len(linhas):
        raise ValueError("inventário WRF sem intervalo APCP único")
    i = indices[0]
    inicio, fim = (int(linha.split(":")[1]) for linha in linhas[i : i + 2])
    if not 0 <= inicio < fim:
        raise ValueError("offsets GRIB inválidos")
    return inicio, fim - 1


def pontos(raw, rodada, validade):
    import eccodes as ec

    if raw[:4] != b"GRIB" or raw[-4:] != b"7777" or int.from_bytes(raw[8:16]) != len(raw):
        raise ValueError("mensagem GRIB2 incompleta")
    g = ec.codes_new_from_message(raw)
    try:
        esperado = dict(
            shortName="tp",
            typeOfLevel="surface",
            units="kg m**-2",
            stepType="accum",
            startStep=0,
            dataDate=int(rodada.strftime("%Y%m%d")),
            dataTime=rodada.hour * 100,
            validityDate=int(validade.strftime("%Y%m%d")),
            validityTime=validade.hour * 100,
        )
        for campo, valor in esperado.items():
            if ec.codes_get(g, campo) != valor:
                raise ValueError(f"WRF {campo} incompatível em {validade}")
        resolucao = 2.0 ** ec.codes_get(g, "binaryScaleFactor") * 10.0 ** (
            -ec.codes_get(g, "decimalScaleFactor")
        )
        saida = {}
        for posto, (_, lat, lon) in POSTOS.items():
            (p,) = ec.codes_grib_find_nearest(g, float(lat), float(lon))
            mm = numero(p["value"])
            if mm < 0 or mm == ec.codes_get(g, "missingValue"):
                raise ValueError(f"WRF inválido no posto {posto}")
            saida[posto] = (
                round(p["lat"], 6),
                round((p["lon"] + 180) % 360 - 180, 6),
                mm,
                resolucao,
            )
        return saida
    finally:
        ec.codes_release(g)


def previsao(previsoes, agora, obter):
    cache = {}
    for (fonte, posto, ciclo, fim), (mm, lat, lon) in previsoes.items():
        if fonte == "wrf_cptec" and int(posto) in POSTOS:
            chave = (ciclo, datetime.fromisoformat(fim))
            cache.setdefault(chave, {})[int(posto)] = (float(lat), float(lon), float(mm))
    rodada, urls = rodada_disponivel(agora, obter, cache)
    base = agora.replace(minute=0, second=0, microsecond=0)
    resultado = {i: [] for i in POSTOS}
    ciclo = rodada.strftime(FORMATO)

    def ler_campo(h):
        url = urls[h]
        a, b = intervalo(obter(url + ".inv"), rodada)
        req = Request(url + ".grib2", headers={"Range": f"bytes={a}-{b}"})
        return pontos(obter(req), rodada, base + h * HORA)

    anterior = None
    limite = HORIZONTE if urls else JANELA
    for h in range(1, limite + 1):
        passo = (base - rodada) // HORA + h
        fim = base + h * HORA
        salvo = cache.get((ciclo, fim), {})
        if salvo.keys() == POSTOS.keys():
            for posto, (lat, lon, mm) in salvo.items():
                resultado[posto].append((ciclo, fim.isoformat(), mm, lat, lon))
            anterior = None
            continue
        # Nunca reconstruir o acumulado pela soma das chuvas arredondadas.
        if anterior is None and passo > 1:
            anterior = ler_campo(h - 1)
        atual = ler_campo(h)
        for posto, (lat, lon, total, resolucao) in atual.items():
            if anterior and anterior[posto][:2] != (lat, lon):
                raise ValueError("mudança de grade na rodada WRF")
            previo, anterior_res = anterior[posto][2:] if anterior else (0, 0)
            mm = diferenca(total, previo, resolucao, anterior_res)
            resultado[posto].append((ciclo, fim.isoformat(), mm, lat, lon))
        anterior = atual
    return resultado


def diferenca(total, previo, resolucao, anterior_res):
    # Cada acumulado foi arredondado na própria escala de empacotamento.
    delta = round(total - previo, 10)
    if delta < -round((resolucao + anterior_res) / 2, 10):
        raise ValueError(f"queda de acumulado WRF acima da precisão GRIB: {delta} mm")
    return max(0.0, delta)
