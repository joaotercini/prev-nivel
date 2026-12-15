"use strict";
const $ = (id) => document.getElementById(id);
let indice,
  lote,
  geometria,
  arquivo,
  versao = 0;
const emissao = $("emissao"),
  cenario = $("cenario"),
  comparar = $("comparar"),
  canvas = $("grafico");
const historico = location.pathname.endsWith("/historico.html");
$("escolher").hidden = $("avaliar").hidden = $("desempenho").hidden = !historico;
$("ultima").hidden = historico;
document.querySelectorAll("nav a")[historico ? 1 : 0].setAttribute("aria-current", "page");
if (historico) {
  document.title = "Histórico e avaliação · Rio Piracicaba";
  document.querySelector(".label").textContent = "Histórico e avaliação";
}
const atual = () => lote.cenarios[cenario.value];
const modelos = () => (comparar.checked ? Object.keys(lote.cenarios) : [cenario.value]);
const instante = (id) => id.replace(/^(....)(..)(..)(..)(..)(..)(.*)$/, "$1-$2-$3T$4:$5:$6Z");
const rotulo = (id) => data(instante(id)) + ":" + instante(id).slice(17, 19);
function aviso(msg) {
  $("estado").textContent = msg;
  $("estado").hidden = !msg;
}
function desenhar() {
  if (!lote || $("painel").hidden) return;
  const { width: w, height: h } = canvas.getBoundingClientRect(),
    d = window.devicePixelRatio || 1;
  canvas.width = w * d;
  canvas.height = h * d;
  const ctx = canvas.getContext("2d");
  ctx.scale(d, d);
  geometria = grafico(ctx, w, h, lote, cenario.value, comparar.checked, 1, historico);
}
new ResizeObserver(desenhar).observe(canvas);
canvas.onpointermove = canvas.onpointerdown = (ev) => {
  if (!geometria) return;
  const { l, dir, x } = geometria,
    c = atual();
  const i = Math.max(
    0,
    Math.min(24, Math.round(((ev.clientX - canvas.getBoundingClientRect().left - l) * 24) / (dir - l))),
  );
  const linhas = [data(Date.parse(c.ref) + (i - 12) * horaMs)];
  if (i <= 12) linhas.push(lote.obs[i] == null ? "Sem leitura" : "Observado  " + metro(lote.obs[i]));
  else {
    for (const s of modelos()) linhas.push(nomes[s] + "  " + metro(lote.cenarios[s].horas[i - 13][4]));
    const r = c.horas[i - 13];
    linhas.push("P05–P95  " + numero(r[1]) + " a " + metro(r[7]));
  }
  if (ev.clientY - canvas.getBoundingClientRect().top < geometria.top) {
    const bloco = Math.max(
      0,
      Math.min(7, Math.floor(((ev.clientX - canvas.getBoundingClientRect().left - l) * 8) / (dir - l))),
    );
    const inicio = Date.parse(c.ref) + (3 * bloco - 12) * horaMs;
    const v = lote.chuva.concat(c.chuva)[bloco];
    linhas.length = 0;
    linhas.push(
      hora(inicio) + " – " + hora(inicio + 3 * horaMs),
      bloco < 4 ? "Chuva observada" : "Chuva prevista",
      v == null ? "Sem dados" : numero(v) + " mm",
    );
  } else if (historico && i > 12 && lote.realizado[i - 13] != null) {
    linhas.push("Observado  " + metro(lote.realizado[i - 13]));
  }
  const dica = $("dica");
  dica.textContent = linhas.join("\n");
  dica.hidden = false;
  dica.style.left = Math.max(0, Math.min(x(i) + 10, canvas.clientWidth - dica.offsetWidth)) + "px";
};
canvas.onpointerleave = () => {
  $("dica").hidden = true;
};
function tabela(id, titulos, linhas) {
  $(id).innerHTML =
    "<thead><tr>" +
    titulos.map((t) => "<th scope='col'>" + t + "</th>").join("") +
    "</tr></thead><tbody>" +
    linhas.map((r) => "<tr>" + r.map((v) => "<td>" + v + "</td>").join("") + "</tr>").join("") +
    "</tbody>";
}
function verificarValidade() {
  if (historico || !indice) return;
  if (!indice.ultima && !lote) {
    $("validade").hidden = true;
    return;
  }
  const agora = Date.now();
  const fim = lote ? Date.parse(atual().ref) + 12 * horaMs : 0;
  const venceu = agora >= fim;
  // Uma hora completa sem a atualização prevista, tolerando a execução dentro da hora.
  const atraso = lote && agora >= Date.parse(atual().ref) + 2 * horaMs;
  const semEmissao = indice.ultima !== emissao.value;
  $("painel").hidden = venceu;
  $("validade").hidden = !venceu && !atraso && !semEmissao;
  if ($("validade").hidden) return;

  $("situacao").textContent = venceu
    ? "Sem previsão vigente"
    : "Atualização pendente · Previsão válida até " + data(fim) + " (Brasília)";
  const detalhes = [];
  if (indice.ultima)
    detalhes.push("Última execução registrada em " + data(instante(indice.ultima)) + ".");
  if (indice.falhas_ssd?.length && semEmissao) {
    const tipos = indice.falhas_ssd.map((f) => (f === "nivel" ? "nível" : "chuva"));
    detalhes.push("Falha na coleta de " + tipos.join(" e ") + " do SSD PCJ.");
  } else if (semEmissao && lote) detalhes.push("Essa execução não gerou nova previsão.");
  if (indice.leitura)
    detalhes.push(
      "Última leitura em Piracicaba: " +
        metro(indice.leitura[1]) +
        " em " +
        data(indice.leitura[0]) +
        ".",
    );
  if (venceu && lote) detalhes.push("A última previsão terminou em " + data(fim) + ".");
  $("detalhe").textContent = detalhes.join(" ") + " Horários de Brasília.";
  $("anterior").hidden = !venceu || !lote;
  if (venceu && lote) $("anterior").href = linkBoletim();
}
function render() {
  const nome = cenario.value,
    c = atual(),
    ref = Date.parse(c.ref),
    maior = pico(c);
  const url = new URL(location.href);
  url.hash = "";
  if (historico) url.searchParams.set("emissao", emissao.value);
  else url.searchParams.delete("emissao");
  url.searchParams.set("cenario", nome);
  if (comparar.checked) url.searchParams.set("comparar", "1");
  else url.searchParams.delete("comparar");
  history.replaceState(null, "", url.href + location.hash);
  const mensagens = [];
  if (historico) mensagens.push("Você está consultando uma emissão histórica.");
  if (Object.keys(lote.cenarios).length < 3)
    mensagens.push("Alguns cenários ficaram indisponíveis nesta emissão.");
  aviso(mensagens.join(" "));
  $("contingencia").hidden = !lote.contingencia;
  $("contingencia").textContent = lote.contingencia
    ? "Previsão em contingência. Dados incompletos nas últimas 72 h em " + lote.contingencia.join(", ") + "."
    : "";
  $("painel").hidden = false;
  verificarValidade();
  $("ultima").innerHTML = "Última emissão · Brasília<strong>" + data(c.emissao) + "</strong>";
  $("observada").textContent = "Observada · 12 h   " + total(lote.chuva);
  $("prevista").textContent = "Prevista · 12 h   " + total(c.chuva);
  $("cotas").innerHTML = limites
    .slice(0, 4)
    .reverse()
    .map(
      ([v, n, cor]) => "<span><i style='border-color:" + cor + "'></i>" + n + " " + metro(v) + "</span>",
    )
    .join("");
  $("grafico").setAttribute(
    "aria-label",
    "Acumulados em mm, de três em três horas. Observados: " +
      lote.chuva.map(mm).join("; ") +
      ". Previstos: " +
      c.chuva.map(mm).join("; ") +
      ". Níveis na tabela horária.",
  );
  $("dica").hidden = true;
  $("numeros").innerHTML = [
    ["Nível na referência", c.inicial, 0],
    ...(maior ? [["Pico previsto", maior[4], maior[0]]] : []),
    ["Fim da previsão", c.horas[11][4], 12],
  ]
    .map(
      ([titulo, v, i]) =>
        "<div><span>" +
        titulo +
        "</span><strong>" +
        numero(v) +
        " <small>m</small></strong><p>" +
        hora(ref + i * horaMs) +
        " · " +
        faixa(v) +
        "</p></div>",
    )
    .join("");
  $("legenda").innerHTML =
    "<span><i></i>Observado</span>" +
    modelos()
      .map(
        (s) =>
          "<span><i style='border-color:" +
          cores[s] +
          ";border-top-style:" +
          (s === nome ? "solid" : "dashed") +
          "'></i>" +
          nomes[s] +
          "</span>",
      )
      .join("") +
    "<span><i class='faixa' style='background:" +
    cores[nome] +
    "38'></i>90% (P05–P95) · " +
    nomes[nome] +
    "</span>";
  $("picoHistorico").hidden = !maior;
  $("picoHistorico").textContent = maior ? comparacaoPico(maior[4]) : "";
  $("referencia").textContent = "Referência " + data(ref) + " · Gerado às " + hora(c.emissao);
  desenhar();
  tabela(
    "probabilidades",
    ["Condição", "Nível (m)", ...marcos.map((h) => "+" + h + " h<br>" + horaCurta(ref + h * horaMs))],
    limites.map(([, n, cor, intervalo], j) => [
      "<i style='border-color:" + cor + "'></i>" + n + "<span class=intervalo>" + intervalo + " m</span>",
      intervalo,
      ...marcos.map((h) => numero(c.horas[h - 1][8 + j], 1) + "%"),
    ]),
  );
  if (historico) {
    tabela(
      "pareados",
      ["Hora", "Mediana", "Observado", "Erro"],
      c.horas.map((r, i) => {
        const obs = lote.realizado[i];
        return [
          hora(ref + r[0] * horaMs),
          metro(r[4]),
          obs == null ? "—" : metro(obs),
          obs == null ? "—" : numero(r[4] - obs, 3) + " m",
        ];
      }),
    );
  }
  tabela(
    "tabela",
    ["Hora", "Mediana", "P05 – P95", "Normal", "Atenção", "Alerta", "Emergência", "Extravasamento"],
    c.horas.map((r) => [
      hora(ref + r[0] * horaMs),
      "<b>" + metro(r[4]) + "</b>",
      numero(r[1]) + " – " + metro(r[7]),
      ...r
        .slice(8)
        .reverse()
        .map((v) => numero(v, 1) + "%"),
    ]),
  );
  if (historico) {
    const met = indice.metricas[nome];
    const tem = met.some((r) => r[0]);
    $("resumo").textContent =
      nomes[nome] +
      " · " +
      (tem
        ? "Todo o histórico disponível. O viés é a mediana prevista menos o nível observado. A cobertura mede a fração das observações dentro de P05–P95."
        : "Aguardando observações posteriores às previsões para calcular os erros.");
    $("metricas").hidden = !tem;
    if (tem)
      tabela(
        "metricas",
        ["Antecedência", "Pares", "Erro absoluto médio", "Viés médio", "Cobertura"],
        met.map(([n, a, b, k], i) => [
          "+" + (i + 1) + " h",
          n,
          n ? metro(a / n) : "—",
          n ? metro(b / n) : "—",
          n ? numero((100 * k) / n, 1) + "%" : "—",
        ]),
      );
  }
  arquivo = null;
  $("baixar").disabled = $("compartilhar").disabled = true;
  const ticket = ++versao;
  png(lote, nome, comparar.checked)
    .then((blob) => {
      if (ticket !== versao) return;
      arquivo = new File([blob], "piracicaba-" + emissao.value + "-" + nome + ".png", {
        type: "image/png",
      });
      $("baixar").disabled = $("compartilhar").disabled = false;
    })
    .catch(() => aviso("Não foi possível preparar a imagem. Recarregue a página."));
}
async function lerJson(path) {
  const resp = await fetch(path, { cache: "no-cache" });
  if (!resp.ok) throw Error("Arquivo indisponível");
  return resp.json();
}
async function abrir(id, escolha, comparacao) {
  const ticket = ++versao;
  emissao.value = id;
  $("baixar").disabled = $("compartilhar").disabled = cenario.disabled = comparar.disabled = true;
  try {
    const novo = await lerJson(id + ".json");
    if (ticket !== versao) return;
    lote = novo;
    const disponiveis = Object.keys(nomes).filter((s) => lote.cenarios[s]);
    cenario.replaceChildren(...disponiveis.map((s) => new Option(nomes[s], s)));
    cenario.value = disponiveis.includes(escolha) ? escolha : disponiveis[0];
    comparar.disabled = disponiveis.length < 2;
    comparar.checked = comparacao && !comparar.disabled;
    cenario.disabled = false;
    render();
    if (escolha && !disponiveis.includes(escolha))
      aviso("Cenário indisponível. Exibindo " + nomes[cenario.value] + ".");
  } catch {
    if (ticket === versao) {
      $("painel").hidden = true;
      aviso("Erro ao carregar a emissão. Recarregue a página.");
    }
  }
}
async function iniciar(novo) {
  indice = novo || (await lerJson("indice.json"));
  if (!indice.ids.length) {
    $("painel").hidden = true;
    emissao.replaceChildren();
    lote = null;
    verificarValidade();
    aviso(
      historico || !indice.ultima
        ? "Ainda não há previsões de nível publicadas. Aguardando a primeira emissão."
        : "",
    );
    return;
  }
  const params = new URLSearchParams(location.search),
    id = historico ? params.get("emissao") : null;
  emissao.replaceChildren(
    ...(historico ? indice.ids : indice.ids.slice(0, 1)).map((e) => new Option(rotulo(e), e)),
  );
  await abrir(
    indice.ids.includes(id) ? id : indice.ids[0],
    params.get("cenario"),
    params.get("comparar") === "1",
  );
  if (id && !indice.ids.includes(id)) aviso("Emissão solicitada indisponível. Exibindo a mais recente.");
}
emissao.onchange = () => abrir(emissao.value, cenario.value, comparar.checked);
cenario.onchange = comparar.onchange = render;
$("baixar").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(arquivo);
  a.download = arquivo.name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
};
$("compartilhar").onclick = () => {
  $("selecao").textContent = nomes[cenario.value] + " · " + data(atual().ref) + " · Brasília";
  $("endereco").hidden = true;
  $("retorno").textContent = "";
  $("enviar").hidden = !navigator.share;
  $("imagem").hidden = !(navigator.clipboard?.write && window.ClipboardItem);
  $("opcoes").showModal();
};
$("fechar").onclick = () => $("opcoes").close();
$("whatsapp").onclick = () => {
  window.open("https://wa.me/?text=" + encodeURIComponent(linkBoletim()), "_blank", "noopener,noreferrer");
};
$("enviar").onclick = async () => {
  try {
    if (navigator.canShare?.({ files: [arquivo] })) await navigator.share({ files: [arquivo] });
    else await navigator.share({ title: document.title, url: linkBoletim() });
    $("opcoes").close();
  } catch (e) {
    if (e.name !== "AbortError")
      $("retorno").textContent = "Use o link ou baixe o PNG para compartilhar.";
  }
};
$("link").onclick = async () => {
  try {
    await navigator.clipboard.writeText(linkBoletim());
    $("retorno").textContent = "Link copiado.";
  } catch {
    const input = $("endereco");
    input.value = linkBoletim();
    input.hidden = false;
    input.select();
    $("retorno").textContent = "Copie o endereço selecionado.";
  }
};
$("imagem").onclick = async () => {
  try {
    await navigator.clipboard.write([new ClipboardItem({ "image/png": arquivo })]);
    $("retorno").textContent = "Imagem copiada.";
  } catch {
    $("retorno").textContent = "Cópia bloqueada. Use Baixar PNG.";
  }
};
function linkBoletim() {
  const vigente = !historico && Date.now() < Date.parse(atual().ref) + 12 * horaMs;
  const caminho = vigente ? "boletins/" + emissao.value + "-" + cenario.value + ".html" : "historico.html";
  const url = new URL(caminho, location.href);
  if (!vigente) {
    url.searchParams.set("emissao", emissao.value);
    url.searchParams.set("cenario", cenario.value);
  }
  if (comparar.checked) url.searchParams.set("comparar", "1");
  return url.href;
}
async function atualizar() {
  if (historico || document.hidden) return;
  if (lote && !cenario.disabled) verificarValidade();
  if ($("opcoes").open) return;
  try {
    const novo = await lerJson("indice.json");
    if (
      !indice ||
      (novo.ids[0] || "") !== emissao.value ||
      novo.ultima !== indice.ultima ||
      (!lote && novo.ids.length)
    )
      await iniciar(novo);
  } catch {
    aviso("Não foi possível atualizar. Verifique a hora da emissão.");
  }
}
if (!historico) {
  setInterval(atualizar, 60000);
  document.addEventListener("visibilitychange", atualizar);
}
iniciar().catch(() => aviso("Não foi possível carregar o histórico. Tente novamente."));
