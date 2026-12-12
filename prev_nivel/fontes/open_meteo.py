"""Precipitação prevista por hora nas coordenadas do posto."""

import json

from ..comum import HORA, JANELA, numero
from ..postos import POSTOS


def consulta(posto):
    _, lat, lon = POSTOS[posto]
    return (
        posto,
        "open_meteo",
        (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            f"&hourly=precipitation&forecast_hours={JANELA + 1}&timezone=GMT"
        ),
        grade,
    )


def grade(raw, agora):
    obj = json.loads(raw)
    lat, lon = numero(obj["latitude"]), numero(obj["longitude"])
    if obj["utc_offset_seconds"] != 0 or obj["hourly_units"]["precipitation"] != "mm":
        raise ValueError("fuso ou unidade inesperada")
    horas = obj["hourly"]
    inicio = agora.replace(minute=0, second=0, microsecond=0)
    linhas = []
    for h, (t, mm) in enumerate(zip(horas["time"], horas["precipitation"], strict=True)):
        fim = inicio + h * HORA
        if t != fim.strftime("%Y-%m-%dT%H:%M"):
            raise ValueError("hora inválida")
        if h == 0:
            continue  # Intervalo já encerrado.
        if numero(mm) < 0:
            raise ValueError("precipitação negativa")
        linhas.append(("", fim.isoformat(), mm, lat, lon))
    if len(linhas) != JANELA:
        raise ValueError("série horária incompleta")
    return linhas
