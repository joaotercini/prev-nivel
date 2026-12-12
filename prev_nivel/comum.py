import math
from datetime import timedelta

HORA = timedelta(hours=1)
JANELA = 12
FORMATO = "%Y-%m-%dT%H:00Z"


def numero(valor):
    if type(valor) not in (int, float) or not math.isfinite(valor):
        raise ValueError("valor ausente ou inválido")
    return valor
