"""Nível médio e chuva acumulada nas últimas horas encerradas."""

import json
from datetime import UTC, datetime
from functools import partial
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

from ..comum import HORA, numero

SP = ZoneInfo("America/Sao_Paulo")


def consultas(posto, agora, horas=3):
    fim = agora.astimezone(SP).replace(minute=0, second=0, microsecond=0)
    for fonte, param, calc in (("nivel", 2, "Avg"), ("chuva", 1, "Sum")):
        params = dict(
            IdStation=posto,
            IdParameter=param,
            DateDataInitial=(fim - horas * HORA).strftime("%Y-%m-%d %H:%M"),
            DateDataFinal=fim.strftime("%Y-%m-%d %H:%M"),
            Calculation=calc,
            Aggregation="Hourly",
        )
        url = "https://ssd.baciaspcj.org.br/api/data?" + urlencode(params, quote_via=quote)
        yield posto, fonte, url, partial(horario, chuva_mm=param == 1, horas=horas)


def horario(raw, agora, chuva_mm, horas=3):
    fim = agora.replace(minute=0, second=0, microsecond=0)
    linhas = {}
    for item in json.loads(raw):
        t = datetime.fromisoformat(item["dateData"])
        if t.tzinfo is None or t.minute or t.second or t.microsecond:
            raise ValueError("hora inválida")
        t = t.astimezone(UTC)
        if t == fim:  # A resposta inclui a hora ainda aberta.
            continue
        if t in linhas or not fim - horas * HORA <= t < fim:
            raise ValueError("hora repetida ou fora da janela")
        valor = numero(item["valueData"])
        if chuva_mm and valor < 0:
            raise ValueError("precipitação negativa")
        linhas[t] = (t.isoformat(), (t + HORA).isoformat(), valor)
    if len(linhas) != horas:
        raise ValueError("faltam agregados horários")
    return [linhas[t] for t in sorted(linhas)]
