"""Prévias Open Graph para links compartilhados no GitHub Pages."""

from datetime import datetime, timezone
from functools import lru_cache
from html import escape
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

from .comum import FORMATO, HORA

BASE = "https://joaotercini.github.io/prev-nivel/"
BRASILIA = ZoneInfo("America/Sao_Paulo")
NOMES = {"ecmwf_ifs025": "ECMWF IFS", "open_meteo": "Open-Meteo", "wrf_cptec": "WRF-CPTEC"}


@lru_cache
def fonte(tamanho):
    for arquivo in ("DejaVuSans.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(arquivo, tamanho)
        except OSError:
            continue
    raise OSError("Instale DejaVu Sans ou Arial para gerar as prévias.")


def nivel(valor):
    return f"{valor:.2f} m".replace(".", ",")


def chuva(blocos):
    if len(blocos) != 4 or None in blocos:
        return "Sem dados"
    return f"{sum(blocos):.1f} mm".replace(".", ",")


def faixa(valor):
    for limite, nome, cor in (
        (4.7, "Extravasamento", "#d73646"),
        (4.2, "Emergência", "#8542b0"),
        (3.7, "Alerta", "#e57621"),
        (3.2, "Atenção", "#e2ad15"),
    ):
        if valor >= limite:
            return nome, cor
    return "Normal", "#158551"


def seta(d, x, y, anterior, atual):
    # Comparar na precisão exibida para evitar setas entre valores iguais.
    antes, depois = round(anterior, 2), round(atual, 2)
    sentido = (depois > antes) - (depois < antes)
    ponta = y - 9 * sentido
    cor = "#123c3c"
    d.line((x, y + 9 * sentido, x + 18, ponta), cor, 4)
    if sentido:
        d.line([(x + 4, ponta), (x + 18, ponta), (x + 18, y + 5 * sentido)], cor, 4)
    else:
        d.line([(x + 10, y - 8), (x + 18, y), (x + 10, y + 8)], cor, 4)


def cartao(c, lote, nome, ref, ponte, caminho):
    imagem = Image.new("RGB", (800, 420), "white")
    imagem.paste(ponte, (450, -17))
    d = ImageDraw.Draw(imagem)

    def texto(x, y, valor, tamanho, cor="#123c3c"):
        d.text((x, y), valor, fill=cor, font=fonte(tamanho), anchor="lm")

    texto(32, 35, "Rio Piracicaba", 36)
    texto(32, 76, f"Previsão experimental   /   {nome}", 20, "#08786d")
    if lote.get("contingencia"):
        texto(32, 103, "Em contingência", 18, "#975600")
    d.rounded_rectangle((24, 120, 776, 365), 18, fill="#f4f6f1")
    anterior = c["inicial"]
    condicao, cor = faixa(anterior)
    texto(45, 146, f"Nível às {ref:%Hh}", 20)
    texto(45, 183, nivel(anterior), 33)
    d.ellipse((46, 207, 59, 220), fill=cor)
    texto(68, 213, condicao, 17)
    for x, titulo, periodo, blocos in (
        (290, "Chuva medida", "Últimas 12 h", lote["chuva"]),
        (535, "Chuva prevista", "Próximas 12 h", c["chuva"]),
    ):
        texto(x, 146, titulo, 20)
        texto(x, 183, chuva(blocos), 30, "#286c99")
        texto(x, 213, periodo, 17, "#516e6d")
    for i, linha in enumerate(c["horas"][2::3]):
        x = 45 + i * 183
        hora = ref + linha[0] * HORA
        valor = linha[4]
        condicao, cor = faixa(valor)
        d.rounded_rectangle((x, 238, x + 157, 244), 3, fill=cor)
        texto(x, 266, f"{hora:%d/%m · %Hh}", 19, "#516e6d")
        texto(x, 302, nivel(valor), 30)
        seta(d, x + 133, 302, anterior, valor)
        texto(x, 337, condicao, 17)
        anterior = valor
    texto(32, 392, f"Medianas a cada 3 h   ·   Referência: {ref:%d/%m/%Y às %Hh} de Brasília", 19)
    imagem.save(caminho, quality=86)


def metadados(titulo, descricao, pagina, imagem):
    campos = {
        "type": "website", "url": BASE + pagina, "title": titulo, "description": descricao,
        "image": BASE + imagem, "image:type": "image/jpeg", "image:width": "800",
        "image:height": "420", "image:alt": titulo, "locale": "pt_BR",
    }
    return "\n".join(f'<meta property="og:{k}" content="{escape(v)}">' for k, v in campos.items())


def preparar(destino):
    pasta = destino / "boletins"
    pasta.mkdir(exist_ok=True)
    (pasta / "rio.jpg").unlink(missing_ok=True)
    for padrao in ("[0-9]" * 20 + "-*.html", "[0-9]" * 20 + "-*.jpg"):
        for antigo in pasta.glob(padrao):
            antigo.unlink()
    with Image.open(destino / "piracicaba.webp") as imagem:
        return imagem.convert("RGB").resize((350, 150), Image.Resampling.LANCZOS)


def publicar(destino, e, lote, ponte, ultima):
    primeira = True
    for chave, nome in NOMES.items():
        if chave not in lote["cenarios"]:
            continue
        c = lote["cenarios"][chave]
        ref = datetime.strptime(c["ref"], FORMATO).replace(tzinfo=timezone.utc).astimezone(BRASILIA)
        fim = ref + 12 * HORA
        titulo = f'Rio Piracicaba · {nivel(c["horas"][-1][4])} para {fim:%d/%m às %Hh}'
        descricao = (
            f'{nome} · Observado em {ref:%d/%m às %Hh}: {nivel(c["inicial"])}. '
            "Previsão experimental da mediana em 12 h. Horários de Brasília."
        )
        if lote.get("contingencia"):
            descricao = "Contingência: " + ", ".join(lote["contingencia"]) + ". " + descricao
        raiz = f"boletins/{e}-{chave}"
        pagina = raiz + ".html"
        # Links enviados enquanto esta emissão era atual continuam abrindo o histórico.
        tags = ""
        if ultima:
            foto = raiz + ".jpg"
            cartao(c, lote, nome, ref, ponte, destino / foto)
            tags = metadados(titulo, descricao, pagina, foto)
            if primeira:
                inicio = destino / "index.html"
                meta = metadados(titulo, descricao, "", foto)
                inicio.write_text(inicio.read_text().replace("</head>", meta + "\n</head>"))
                primeira = False
        alvo = f"../historico.html?emissao={e}&cenario={chave}"
        (destino / pagina).write_text(f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
{tags}
<title>{titulo}</title></head><body>
<a href="{escape(alvo)}">{titulo}</a>
<script>
const destino = new URL(document.querySelector("a").href);
if (new URLSearchParams(location.search).get("comparar") === "1") destino.searchParams.set("comparar","1");
location.replace(destino.href);
</script></body></html>""", encoding="utf-8")
