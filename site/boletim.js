"use strict";
const nomes = { ecmwf_ifs025: "ECMWF IFS", open_meteo: "Open-Meteo", wrf_cptec: "WRF-CPTEC" };
const cores = { ecmwf_ifs025: "#008775", open_meteo: "#5157bf", wrf_cptec: "#c15c21" };
const tinta = "#123c3c",
  cinza = "#516e6d",
  fundo = "#f4f6f1";
const numero = (x, n = 2) => x.toFixed(n).replace(".", ",");
const metro = (x) => numero(x) + " m";
const horaMs = 3600000;
const dataSP = new Intl.DateTimeFormat("pt-BR", {
  timeZone: "America/Sao_Paulo",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const data = (x) => dataSP.format(new Date(x)).replace(",", "");
const hora = (x) => data(x).slice(-5);
const faixa = (x) =>
  ["Normal", "Atenção", "Alerta", "Emergência", "Extravasamento"][
    [3.2, 3.7, 4.2, 4.7].filter((v) => x >= v).length
  ];
function pico(c) {
  let anterior = c.inicial;
  let maior = null;
  for (let i = 0; i < c.horas.length; i++) {
    const inicio = c.horas[i];
    const nivel = inicio[4];
    // Em um platô, marcar a primeira hora somente se houver queda depois.
    while (c.horas[i + 1]?.[4] === nivel) i++;
    if (nivel > anterior && nivel > c.horas[i + 1]?.[4] && (!maior || nivel > maior[4])) {
      maior = inicio;
    }
    anterior = nivel;
  }
  return maior;
}
function texto(ctx, s, x, y, tam, cor = tinta, peso = 500, alinhamento = "left") {
  ctx.fillStyle = cor;
  ctx.font = peso + " " + tam + "px Arial, sans-serif";
  ctx.textAlign = alinhamento;
  ctx.fillText(s, x, y);
}
function paisagem(ctx, x, y, w, h) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(w / 660, h / 190);
  function forma(d, cor) {
    ctx.fillStyle = cor;
    ctx.fill(new Path2D(d));
  }
  function linha(d, cor, l = 1) {
    ctx.strokeStyle = cor;
    ctx.lineWidth = l;
    ctx.stroke(new Path2D(d));
  }
  ctx.fillStyle = "#efb461";
  ctx.beginPath();
  ctx.arc(463, 79, 43, 0, 7);
  ctx.fill();
  forma("M0 114 Q120 101 189 75 T322 80 Q450 110 539 65 Q600 39 660 58V146H0Z", "#dbe7d7");
  forma("M0 108Q95 119 162 99T301 99Q394 65 475 99Q533 108 594 78L660 75V139H0Z", "#a3c9b6");
  forma("M0 131Q195 107 380 118T660 121V190H0Z", "#92cec3");
  forma("M0 138Q229 118 413 136Q553 143 497 157Q440 174 290 170L80 190H0Z", "#cbe7da");
  forma("M8 145Q141 128 265 140T260 165Q190 171 149 190H0Z", "#f4f6f1");
  for (let i = 0; i < 7; i++) {
    let a = 92 + 74 * i;
    forma("M" + a + " 133v-31h74v31h-7v-5c0-26-60-26-60 0v5Z", "#377f74");
    forma("M" + a + " 136h11l-5 14Z", "#6cb4a8");
  }
  linha("M78 101H620", "#19534d", 4);
  linha("M81 95H614", "#19534d", 1.6);
  for (let i = 82; i < 620; i += 10) linha("M" + i + " 95v6", "#19534d", 1.3);
  for (let i = 120; i < 600; i += 81) linha("M" + i + " 95v-12h6", "#19534d", 1.6);
  for (const [a, b, r] of [
    [620, 105, 46],
    [660, 80, 42],
    [579, 99, 23],
    [121, 113, 26],
    [64, 105, 44],
    [535, 112, 17],
  ]) {
    ctx.fillStyle = "#27685e";
    ctx.beginPath();
    ctx.arc(a, b, r, 0, 7);
    ctx.fill();
    linha("M" + a + " 132v-41m0 20l-10 -10", "#154740", 3);
  }
  forma("M660 104Q568 110 532 134Q626 140 538 158Q468 165 435 190H660Z", "#1b574e");
  forma("M0 96Q150 124 196 137L0 158Z", "#448e78");
  for (let i = 0; i < 48; i++) {
    const a = 185 + ((i * 97) % 342),
      b = 136 + ((i * 43) % 53);
    if (b < 164 || a < 430) linhaAgua(a, b, i);
  }
  function linhaAgua(a, b, i) {
    linha("M" + a + " " + b + "h" + (10 + (i % 5) * 7), i % 3 ? "#ffffff92" : "#459b9077", 1.6);
  }
  for (const [a, b] of [
    [324, 44],
    [352, 33],
    [359, 56],
  ])
    linha("M" + a + " " + b + "q6 -2 10 4q3 -6 10 -7", "#32726a", 1.8);
  ctx.restore();
}

const limites = [
  [4.7, "Extravasamento", "#d73646", "≥ 4,70"],
  [4.2, "Emergência", "#8542b0", "4,20 a < 4,70"],
  [3.7, "Alerta", "#e57621", "3,70 a < 4,20"],
  [3.2, "Atenção", "#e2ad15", "3,20 a < 3,70"],
  [null, "Normal", "#158551", "< 3,20"],
];
function comparacaoPico(v) {
  const cm = Math.round(v * 100) - 634;
  const diferenca =
    cm === 0 ? "igual ao" : metro(Math.abs(cm) / 100) + (cm > 0 ? " acima do" : " abaixo do");
  return "Pico previsto " + diferenca + " pico de 6,34 m de 07/12/2026";
}
const marcos = [3, 6, 9, 12];
const horaCurta = (t) => hora(t).slice(0, 2) + "h";
function mm(v) {
  return v == null ? "—" : v === 0 ? "0" : v < 0.05 ? "<0,1" : numero(v, 1);
}
function total(blocos) {
  return blocos.includes(null)
    ? "Sem dados"
    : numero(
        blocos.reduce((a, b) => a + b, 0),
        1,
      ) + " mm";
}
function grafico(ctx, w, h, lote, nome, comparar, escala = 1, avaliar = false) {
  const c = lote.cenarios[nome],
    ref = Date.parse(c.ref),
    cor = cores[nome];
  const series = comparar ? Object.keys(lote.cenarios) : [nome];
  const pequeno = w / escala < 500;
  const vals = lote.obs
    .concat(avaliar ? lote.realizado : [])
    .filter((v) => v != null)
    .concat(c.horas.flatMap((r) => [r[1], r[7]]));
  for (const s of series) vals.push(...lote.cenarios[s].horas.map((r) => r[4]));
  const baixo = Math.min(2.9, Math.min(...vals) - 0.35),
    alto = Math.max(5.15, Math.max(...vals) + 0.45);
  const l = (pequeno ? 34 : 46) * escala,
    dir = w - (pequeno ? 15 : 24) * escala;
  const chuvaY = 13 * escala,
    altura = h * 0.18,
    top = chuvaY + altura + 33 * escala,
    base = h - 29 * escala;
  const x = (i) => l + ((dir - l) * i) / 24,
    y = (v) => base - ((base - top) * (v - baixo)) / (alto - baixo);
  ctx.clearRect(0, 0, w, h);
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  function linha(pontos, cor, largura, tracejado = []) {
    ctx.beginPath();
    let novo = true;
    for (const [a, b] of pontos) {
      if (b == null) {
        novo = true;
        continue;
      }
      if (novo) ctx.moveTo(a, b);
      else ctx.lineTo(a, b);
      novo = false;
    }
    ctx.strokeStyle = cor;
    ctx.lineWidth = largura * escala;
    ctx.setLineDash(tracejado.map((d) => d * escala));
    ctx.stroke();
    ctx.setLineDash([]);
  }
  const chuva = lote.chuva.concat(c.chuva);
  const maxChuva = Math.max(1, Math.ceil(Math.max(...chuva)));
  const largura = ((dir - l) / 8) * 0.72;
  for (const valor of [0, maxChuva / 2, maxChuva]) {
    const b = chuvaY + (valor / maxChuva) * altura;
    linha(
      [
        [l, b],
        [dir, b],
      ],
      "#e2ebea",
      1,
    );
    texto(
      ctx,
      numero(valor, Number.isInteger(valor) ? 0 : 1),
      l - 8 * escala,
      b + 4 * escala,
      11 * escala,
      cinza,
      500,
      "right",
    );
  }
  chuva.forEach((v, i) => {
    const a = x(i * 3 + 1.5),
      b = (altura * v) / maxChuva;
    ctx.fillStyle = i < 4 ? "#286c99" : "#76c5d2";
    ctx.fillRect(a - largura / 2, chuvaY, largura, b);
    texto(ctx, mm(v), a, chuvaY + b + 15 * escala, (pequeno ? 10 : 12) * escala, tinta, 600, "center");
  });
  for (let i = 0; i <= 24; i += 3) {
    linha(
      [
        [x(i), i === 12 ? chuvaY : top],
        [x(i), base],
      ],
      i === 12 ? "#789896" : "#e1ebe8",
      1,
      i === 12 ? [3, 4] : [],
    );
    texto(
      ctx,
      horaCurta(ref + (i - 12) * horaMs),
      x(i),
      h - 7 * escala,
      (pequeno ? 10 : 12) * escala,
      i === 12 ? tinta : cinza,
      i === 12 ? 700 : 500,
      "center",
    );
  }
  for (const [v, , color] of limites) {
    if (v == null) continue;
    linha(
      [
        [l, y(v)],
        [dir, y(v)],
      ],
      color,
      1.35,
    );
    texto(ctx, numero(v, 1), l - 8 * escala, y(v) + 4 * escala, 12 * escala, tinta, 700, "right");
  }
  for (let v = 5.2; v < alto; v += 0.5) {
    texto(ctx, numero(v, 1), l - 8 * escala, y(v) + 4 * escala, 11 * escala, cinza, 500, "right");
  }
  for (let v = 2.7; v > baixo; v -= 0.5) {
    texto(ctx, numero(v, 1), l - 8 * escala, y(v) + 4 * escala, 11 * escala, cinza, 500, "right");
  }
  ctx.beginPath();
  ctx.moveTo(x(12), y(c.inicial));
  for (const r of c.horas) ctx.lineTo(x(12 + r[0]), y(r[1]));
  for (const r of [...c.horas].reverse()) ctx.lineTo(x(12 + r[0]), y(r[7]));
  ctx.fillStyle = cor + "38";
  ctx.fill();
  linha(
    lote.obs.map((v, i) => [x(i), v == null ? null : y(v)]),
    tinta,
    2.6,
  );
  for (const s of series) {
    const pontos = [
      [x(12), y(c.inicial)],
      ...lote.cenarios[s].horas.map((r) => [x(12 + r[0]), y(r[4])]),
    ];
    linha(pontos, cores[s], s === nome ? 2.6 : 1.8, s === nome ? [6, 4] : [2, 3]);
  }
  if (avaliar) {
    const medidos = [c.inicial, ...lote.realizado].map((v, i) => [x(12 + i), v == null ? null : y(v)]);
    linha(medidos, tinta, 2);
    for (const [a, b] of medidos)
      if (b != null) {
        ctx.fillStyle = tinta;
        ctx.beginPath();
        ctx.arc(a, b, 3 * escala, 0, 7);
        ctx.fill();
      }
  }
  const maior = pico(c);
  if (maior) {
    ctx.save();
    ctx.translate(x(12 + maior[0]), y(maior[4]));
    ctx.rotate(Math.PI / 4);
    ctx.fillStyle = cor;
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = escala;
    ctx.fillRect(-4 * escala, -4 * escala, 8 * escala, 8 * escala);
    ctx.strokeRect(-4 * escala, -4 * escala, 8 * escala, 8 * escala);
    ctx.restore();
  }
  for (const [i, v, color] of [
    [12, c.inicial, tinta],
    [24, c.horas[11][4], cor],
  ]) {
    const a = x(i),
      b = y(v);
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(a, b, 4 * escala, 0, 7);
    ctx.fill();
    const meio = a + (i === 24 ? -17 : -12) * escala;
    ctx.beginPath();
    ctx.roundRect(meio - 25 * escala, b - 32 * escala, 50 * escala, 20 * escala, 4 * escala);
    ctx.fill();
    texto(ctx, numero(v), meio, b - 18 * escala, 12 * escala, "white", 700, "center");
  }
  return { l, dir, x, top };
}
function png(lote, nome, comparar) {
  const c = lote.cenarios[nome],
    ref = Date.parse(c.ref),
    maior = pico(c);
  const el = document.createElement("canvas");
  el.width = 1080;
  el.height = 1350;
  const ctx = el.getContext("2d");
  ctx.fillStyle = fundo;
  ctx.fillRect(0, 0, 1080, 1350);
  paisagem(ctx, 466, 0, 614, 178);
  texto(ctx, "PREV NÍVEL    /    EXPERIMENTAL", 48, 48, 20, "#08786d", 700);
  ctx.fillStyle = tinta;
  ctx.font = "54px Georgia";
  ctx.fillText("Rio Piracicaba", 46, 107);
  texto(ctx, "Parque da Rua do Porto · 4D-015", 48, 150, 23);
  texto(
    ctx,
    nomes[nome] + "   ·   Referência " + data(ref) + "   ·   Brasília",
    48,
    220,
    27,
    tinta,
    700,
  );
  texto(ctx, "Emissão " + data(c.emissao) + "   ·   Até " + data(ref + 12 * horaMs), 48, 257, 22, cinza);
  ctx.fillStyle = "white";
  ctx.fillRect(32, 282, 1016, 595);
  texto(ctx, "Chuva em 3 h", 60, 326, 25, tinta, 700);
  texto(ctx, "Observada · 12 h   " + total(lote.chuva), 310, 326, 21, "#286c99", 700);
  texto(ctx, "Prevista · 12 h   " + total(c.chuva), 1010, 326, 21, "#096f86", 700, "right");
  const chart = document.createElement("canvas");
  chart.width = 975;
  chart.height = 430;
  grafico(chart.getContext("2d"), 975, 430, lote, nome, comparar, 1.65);
  ctx.drawImage(chart, 46, 342);
  texto(ctx, "● Observado", 64, 810, 20, tinta, 700);
  let offset = 235;
  for (const s of comparar ? Object.keys(lote.cenarios) : [nome]) {
    texto(ctx, "● " + nomes[s], offset, 810, 20, cores[s], 700);
    offset += 198;
  }
  if (maior) {
    texto(
      ctx,
      "◆ Pico previsto " + metro(maior[4]) + " às " + hora(ref + maior[0] * horaMs),
      64,
      850,
      22,
      tinta,
      700,
    );
  }
  texto(ctx, "Intervalo de 90% (P05–P95) · Nível em m", 1010, 850, 20, cinza, 500, "right");
  if (maior) texto(ctx, comparacaoPico(maior[4]), 52, 906, 20, cinza);
  texto(ctx, "Probabilidade por faixa de nível", 49, 946, 26, tinta, 700);
  texto(ctx, "Condição", 76, 977, 21, cinza, 600);
  texto(ctx, "Nível (m)", 315, 977, 21, cinza, 600);
  marcos.forEach((h, i) =>
    texto(
      ctx,
      "+" + h + " h · " + horaCurta(ref + h * horaMs),
      568 + i * 134,
      977,
      19,
      tinta,
      700,
      "center",
    ),
  );
  limites.forEach(([v, n, color, intervalo], j) => {
    const b = 1022 + j * 45;
    ctx.fillStyle = j % 2 ? "#ffffff" : "#e7efeb";
    ctx.fillRect(45, b - 30, 990, 42);
    ctx.fillStyle = color;
    ctx.fillRect(52, b - 24, 9, 30);
    texto(ctx, n, 76, b, 22, tinta, 650);
    texto(ctx, intervalo, 315, b, 21, cinza);
    marcos.forEach((h, i) =>
      texto(ctx, numero(c.horas[h - 1][8 + j], 1) + "%", 568 + i * 134, b, 22, tinta, 600, "center"),
    );
  });
  texto(
    ctx,
    "Previsão experimental. Consulte a Defesa Civil para alertas oficiais.",
    48,
    1270,
    24,
    tinta,
    600,
  );
  texto(ctx, "SSD PCJ   ·   Open-Meteo   ·   ECMWF   ·   CPTEC/INPE", 48, 1312, 21, cinza);
  return new Promise((resolve, reject) =>
    el.toBlob((b) => (b ? resolve(b) : reject(Error("Falha ao gerar PNG"))), "image/png"),
  );
}
