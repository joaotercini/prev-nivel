"""Entrada da execução horária do prev_nivel."""

from datetime import UTC, datetime
from pathlib import Path

from .coleta import coletar
from .previsao import emitir


def executar(pasta):
    agora = datetime.now(UTC)
    coleta = coletar(pasta, agora=agora)
    previsao = emitir(pasta, agora)
    return coleta or previsao


if __name__ == "__main__":
    raise SystemExit(executar(Path("dados")))
