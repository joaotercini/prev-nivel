"""ECMWF IFS de 51 membros via Open-Meteo, conforme o SOS Piracicaba."""

import json

from ..comum import HORA, JANELA, numero
from ..postos import POSTOS

ORDEM = (74, 25, 26, 27)
MEMBROS = ["precipitation"] + [f"precipitation_member{i:02d}" for i in range(1, 51)]


def consultar(agora, obter):
    lat = ",".join(f"{float(POSTOS[i][1]):.4f}" for i in ORDEM)
    lon = ",".join(f"{float(POSTOS[i][2]):.4f}" for i in ORDEM)
    url = (
        f"https://ensemble-api.open-meteo.com/v1/ensemble?latitude={lat}&longitude={lon}"
        "&hourly=precipitation&models=ecmwf_ifs025&forecast_days=3"
    )
    dados = json.loads(obter(url))
    pontos = {}
    for posto, obj in zip(ORDEM, dados, strict=True):
        _, y, x = POSTOS[posto]
        lat, lon = numero(obj["latitude"]), numero(obj["longitude"])
        if obj["utc_offset_seconds"] != 0 or abs(lat - float(y)) > 0.2 or abs(lon - float(x)) > 0.2:
            raise ValueError(f"grade ou fuso ECMWF inesperado no posto {posto}")
        horas = obj["hourly"]
        tempos = horas["time"]
        if len(set(tempos)) != len(tempos):
            raise ValueError("horários ECMWF repetidos")
        indices = [
            tempos.index((agora + h * HORA).strftime("%Y-%m-%dT%H:00"))
            for h in range(1, JANELA + 1)
        ]
        linhas = []
        for membro, nome in enumerate(MEMBROS):
            if obj["hourly_units"][nome] != "mm":
                raise ValueError("unidade ECMWF inesperada")
            chuva = [numero(horas[nome][j]) for j in indices]
            if min(chuva) < -0.1:
                raise ValueError(f"chuva ECMWF inválida no membro {membro}")
            linhas.append((membro, lat, lon, [max(v, 0) for v in chuva]))
        pontos[posto] = linhas
    return pontos
