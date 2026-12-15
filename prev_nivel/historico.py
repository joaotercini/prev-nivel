"""Histórico por mês de coleta UTC. Apenas um escritor por vez."""

import csv
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from .comum import FORMATO, HISTORICO, HORA, JANELA, OPCIONAIS, POSTOS_MODELO

CAMPOS = {
    "ecmwf_ifs025": "membro," + ",".join(f"h{h:02d}_mm" for h in range(1, JANELA + 1)),
    "previsoes_nivel": (
        "cenario,referencia_utc,validade_utc,antecedencia_h,nivel_inicial_m,"
        "p05_m,p25_m,p37_5_m,p50_m,p62_5_m,p75_m,p95_m,"
        "extravasamento_pct,emergencia_pct,alerta_pct,atencao_pct,normal_pct"
    ),
    "ssd_pcj": "inicio_hora_utc,nivel_medio_m,chuva_acumulada_mm",
    "open_meteo": "data_hora_utc,chuva_mm",
    "wrf_cptec": "data_hora_utc,chuva_mm",
    "execucoes": (
        "inicio_utc,fonte,status,registros,erro,versao,recebido_utc,lat_grade,lon_grade,rodada_utc"
    ),
}


def formatar(valor, casas=2):
    decimal = Decimal(str(valor)).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)
    return str(decimal.copy_abs() if decimal.is_zero() else decimal)


def cabecalho(fonte):
    return ["id_execucao", "id_posto", *CAMPOS[fonte].split(",")]


def ler(pasta, fonte, mes):
    caminho = pasta / fonte / f"{mes}.csv"
    if caminho.exists():
        with caminho.open(encoding="utf-8", newline="") as arquivo:
            leitor = csv.reader(arquivo)
            campos = cabecalho(fonte)
            if next(leitor, None) != campos:
                raise ValueError(f"esquema incompatível em {caminho}")
            for linha in leitor:
                if len(linha) != len(campos):
                    raise ValueError(f"linha inválida em {caminho}")
                yield linha


def anexar(pasta, fonte, mes, linhas):
    caminho = pasta / fonte / f"{mes}.csv"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a+", encoding="utf-8", newline="") as arquivo:
        arquivo.seek(0)
        atual = next(csv.reader(arquivo), None)
        if atual is not None and atual != cabecalho(fonte):
            raise ValueError(f"esquema incompatível em {caminho}")
        escritor = csv.writer(arquivo, lineterminator="\n")
        if atual is None:
            escritor.writerow(cabecalho(fonte))
        escritor.writerows(linhas)


def anteriores(mes):
    primeiro = datetime.fromisoformat(mes + "-01")
    return (primeiro - timedelta(days=1)).strftime("%Y-%m")


def atualizar(estado, posto, hora, valores):
    # Campo vazio significa que a variável não mudou ou não foi recebida.
    mudancas = ["", ""]
    for i, valor in enumerate(valores):
        chave = (str(posto), hora, i)
        if valor != "" and estado.get(chave) != float(valor):
            estado[chave] = float(valor)
            mudancas[i] = valor
    return mudancas


def carregar(pasta, meses, desde="", identificador=None, ate=None):
    """Lê cada CSV uma vez e retém apenas horas que ainda podem ser consultadas."""
    observacoes = {}
    previsoes = {}
    for mes in meses:
        diario = {}
        for execucao, posto, _, fonte, status, _, _, _, _, lat, lon, ciclo in ler(
            pasta, "execucoes", mes
        ):
            if ate and execucao > ate:
                continue
            if identificador and execucao >= identificador:
                raise ValueError("execução repetida ou fora de ordem")
            if status == "ok" and fonte == "wrf_cptec":
                diario[execucao, posto] = (ciclo, lat, lon)
        for execucao, posto, hora, *valores in ler(pasta, "ssd_pcj", mes):
            if hora >= desde and (not ate or execucao <= ate):
                atualizar(observacoes, posto, hora, valores)
        for fonte in ("open_meteo", "wrf_cptec"):
            for execucao, posto, fim, mm in ler(pasta, fonte, mes):
                if fim < desde or (ate and execucao > ate):
                    continue
                ciclo, lat, lon = diario[execucao, posto] if fonte == "wrf_cptec" else ("", "", "")
                previsoes[fonte, posto, ciclo, fim] = (mm, lat, lon)
    return observacoes, previsoes


def series_observadas(obs, ref):
    """Reconstrói apenas o que estava disponível na emissão, sem imputação."""
    horas = [(ref - h * HORA).strftime(FORMATO) for h in range(HISTORICO, 0, -1)]
    dados = {}
    for p in POSTOS_MODELO:
        for i, tipo in enumerate("HP"):
            chave = f"{tipo}{p}"
            valores = [obs.get((str(p), t, i)) for t in horas]
            if p not in OPCIONAIS and None in valores:
                raise ValueError(f"Falta {chave} em {horas[valores.index(None)]}")
            dados[chave] = valores
    return dados


def carregar_recente(pasta, agora):
    mes = agora.strftime("%Y-%m")
    # Até 72 h nos arquivos migrados, incluindo previsões do mês anterior.
    meses = [anteriores(mes), mes] if agora.day <= 3 else [mes]
    return carregar(
        pasta, meses, (agora - HISTORICO * HORA).strftime(FORMATO), agora.strftime("%Y%m%d%H%M%S%f")
    )


def salvar(pasta, agora, versao, lotes, historico=None):
    mes = agora.strftime("%Y-%m")
    identificador = agora.strftime("%Y%m%d%H%M%S%f")
    estado, previsoes = historico or carregar_recente(pasta, agora)
    observados = {}
    saida = {fonte: [] for fonte in CAMPOS}
    for posto, fonte, recebido, erro, linhas in lotes:
        chave = (identificador, posto)
        lat = lon = ciclo = ""
        if fonte in ("nivel", "chuva"):
            for inicio, _, valor in linhas:
                hora = datetime.fromisoformat(inicio).strftime("%Y-%m-%dT%H:%MZ")
                par = observados.setdefault((posto, hora), ["", ""])
                par[0 if fonte == "nivel" else 1] = formatar(valor, 3 if fonte == "nivel" else 2)
        elif fonte == "ecmwf_ifs025":
            if linhas:
                _, lat, lon, _ = linhas[0]
            for membro, _, _, chuva in linhas:
                saida[fonte].append((*chave, membro, *(formatar(v) for v in chuva)))
        elif fonte in ("open_meteo", "wrf_cptec"):
            if linhas:
                ciclo, _, _, lat, lon = linhas[0]
            for referencia, fim, mm, y, x in linhas:
                if (referencia, y, x) != (ciclo, lat, lon):
                    raise ValueError(f"grade ou rodada inconsistente: {fonte}, posto {posto}")
                validade = datetime.fromisoformat(fim).strftime(FORMATO)
                valor = formatar(mm)
                anterior = previsoes.get((fonte, str(posto), ciclo, validade))
                if anterior is None or anterior[0] != valor:
                    saida[fonte].append((*chave, validade, valor))
        saida["execucoes"].append(
            (
                *chave,
                agora.isoformat(),
                fonte,
                "erro" if erro else "ok",
                len(linhas),
                erro,
                versao,
                recebido,
                lat,
                lon,
                ciclo,
            )
        )
    for (posto, hora), valores in observados.items():
        novos = atualizar(estado, posto, hora, valores)
        if novos != ["", ""]:
            saida["ssd_pcj"].append((identificador, posto, hora, *novos))
    gravar(pasta, mes, saida)


def gravar(pasta, mes, saida):
    # Escritor único. Desfaz anexos se uma gravação posterior falhar.
    tamanhos = {}
    try:
        for fonte, linhas in saida.items():
            if linhas:
                caminho = pasta / fonte / f"{mes}.csv"
                tamanhos[caminho] = caminho.stat().st_size if caminho.exists() else None
                anexar(pasta, fonte, mes, linhas)
    except Exception:
        for caminho, tamanho in tamanhos.items():
            if tamanho is None:
                caminho.unlink(missing_ok=True)
            elif caminho.stat().st_size > tamanho:
                with caminho.open("r+b") as arquivo:
                    arquivo.truncate(tamanho)
        raise
