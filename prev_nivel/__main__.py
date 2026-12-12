"""Entrada da execução horária do prev_nivel."""

from pathlib import Path

from .coleta import coletar

if __name__ == "__main__":
    raise SystemExit(coletar(Path("dados")))
