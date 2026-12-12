"""Cadastro compartilhado pelos coletores."""

import csv
from pathlib import Path

CADASTRO = Path(__file__).resolve().parents[1] / "config/postos.csv"
with CADASTRO.open(encoding="utf-8", newline="") as arquivo:
    POSTOS = {}
    for linha in csv.DictReader(arquivo):
        codigo = int(linha["id_posto"])
        if codigo in POSTOS:
            raise ValueError(f"posto repetido: {codigo}")
        if not (-90 <= float(linha["latitude"]) <= 90 and -180 <= float(linha["longitude"]) <= 180):
            raise ValueError(f"coordenadas inválidas: {codigo}")
        POSTOS[codigo] = (linha["nome"], linha["latitude"], linha["longitude"])
if not POSTOS:
    raise ValueError("cadastro vazio")
