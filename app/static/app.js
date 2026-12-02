"use strict";
/* Adubo Ótimo: interface web (JavaScript puro, sem dependências externas). */

const $ = (sel, raiz = document) => raiz.querySelector(sel);
const nf = (n, d = 2) =>
  new Intl.NumberFormat("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }).format(n);
const brl = (n) => "R$ " + nf(n, 2);
const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const estado = { dados: [], ultimo: null };

/* ------------------------------------------------------------------ API */
async function api(caminho, opcoes = {}) {
  let resp;
  try {
    resp = await fetch(caminho, opcoes);
  } catch (e) {
    throw new Error("Não foi possível falar com o servidor. Ele está rodando?");
  }
  const tipo = resp.headers.get("content-type") || "";
  const corpo = tipo.includes("application/json") ? await resp.json() : null;
  if (!resp.ok) throw new Error(mensagemErro(corpo, resp.status));
  return corpo;
}
function mensagemErro(corpo, status) {
  if (!corpo) return `Erro ${status}.`;
  let msg = corpo.erro || `Erro ${status}.`;
  if (corpo.campos && corpo.campos.length) msg += " " + corpo.campos.map((c) => `${c.campo}: ${c.mensagem}`).join(" ");
  return msg;
}
const json = (corpo) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });

function mostrarErro(msg) {
  const el = $("#erro");
  el.textContent = msg || "";
  el.hidden = !msg;
}
function mostrarMsgDados(msg, ok = true) {
  const el = $("#msg-dados");
  el.textContent = msg || "";
  el.className = "alerta " + (ok ? "ok" : "erro");
  el.hidden = !msg;
}

/* -------------------------------------------------------------- Gráficos */
function passoBonito(bruto) {
  const p = Math.pow(10, Math.floor(Math.log10(bruto)));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * p >= bruto) return m * p;
  return 10 * p;
}
function ticks(min, max, n = 5) {
  const passo = passoBonito((max - min) / n || 1);
  const out = [];
  for (let v = Math.ceil(min / passo) * passo; v <= max + 1e-9; v += passo) out.push(Math.round(v * 1e6) / 1e6);
  return out;
}
function formatarTick(v) {
  return Math.abs(v) >= 100 ? nf(v, 0) : nf(v, Math.abs(v) < 10 ? 2 : 1);
}

/* cfg: {xs, ys, pontos:[{x,y,rotulo,cor,forma}], rotuloX, rotuloY} */
function grafico(el, cfg) {
  const W = 640, H = 300, m = { l: 62, r: 20, t: 18, b: 46 };
  const todosY = cfg.ys.concat(cfg.pontos.map((p) => p.y));
  const todosX = cfg.xs.concat(cfg.pontos.map((p) => p.x));
  let x0 = Math.min(...todosX), x1 = Math.max(...todosX);
  let y0 = Math.min(...todosY), y1 = Math.max(...todosY);
  const folga = (y1 - y0) * 0.1 || 1;
  y0 -= folga; y1 += folga;
  const sx = (v) => m.l + ((v - x0) / (x1 - x0)) * (W - m.l - m.r);
  const sy = (v) => H - m.b - ((v - y0) / (y1 - y0)) * (H - m.t - m.b);

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(cfg.rotuloY)} em função da dose">`;
  for (const t of ticks(y0, y1, 5)) {
    svg += `<line class="grade" x1="${m.l}" x2="${W - m.r}" y1="${sy(t)}" y2="${sy(t)}"/>`;
    svg += `<text x="${m.l - 6}" y="${sy(t) + 4}" text-anchor="end">${formatarTick(t)}</text>`;
  }
  for (const t of ticks(x0, x1, 5)) {
    svg += `<line class="grade" x1="${sx(t)}" x2="${sx(t)}" y1="${m.t}" y2="${H - m.b}"/>`;
    svg += `<text x="${sx(t)}" y="${H - m.b + 16}" text-anchor="middle">${formatarTick(t)}</text>`;
  }
  svg += `<line class="eixo" x1="${m.l}" x2="${W - m.r}" y1="${H - m.b}" y2="${H - m.b}"/>`;
  svg += `<line class="eixo" x1="${m.l}" x2="${m.l}" y1="${m.t}" y2="${H - m.b}"/>`;
  svg += `<text x="${(m.l + W - m.r) / 2}" y="${H - 8}" text-anchor="middle">${esc(cfg.rotuloX)}</text>`;
  svg += `<text transform="translate(14 ${(m.t + H - m.b) / 2}) rotate(-90)" text-anchor="middle">${esc(cfg.rotuloY)}</text>`;
  const d = cfg.xs.map((v, i) => `${i ? "L" : "M"}${sx(v).toFixed(1)} ${sy(cfg.ys[i]).toFixed(1)}`).join(" ");
  svg += `<path class="curva" d="${d}"/>`;
  cfg.pontos.forEach((p, i) => {
    const cx = sx(p.x), cy = sy(p.y);
    if (p.forma === "quadrado") svg += `<rect x="${cx - 5}" y="${cy - 5}" width="10" height="10" fill="${p.cor}" stroke="#fff" stroke-width="1.5"/>`;
    else svg += `<circle cx="${cx}" cy="${cy}" r="6" fill="${p.cor}" stroke="#fff" stroke-width="1.5"/>`;
    if (p.rotulo) {
      const direita = cx > W - 150;
      const acima = i % 2 === 0;
      svg += `<text class="rotulo" x="${direita ? cx - 9 : cx + 9}" y="${acima ? cy - 10 : cy + 18}" text-anchor="${direita ? "end" : "start"}">${esc(p.rotulo)}</text>`;
    }
  });
  svg += "</svg>";
  el.innerHTML = svg;
}

/* ------------------------------------------------------------ Resultado */
function lerForm() {
  const num = (sel) => parseFloat(String($(sel).value).replace(",", "."));
  const ch = num("#ch");
  return { preco_produto: num("#py"), preco_insumo: num("#px"), custo_colheita: Number.isNaN(ch) ? 0 : ch, modelo: $("#modelo").value };
}

async function calcular(salvar) {
  mostrarErro("");
  try {
    const res = await api("/api/otimizar", json({ ...lerForm(), salvar }));
    estado.ultimo = res;
    render(res);
    if (salvar) carregarHistorico();
  } catch (e) {
    mostrarErro(e.message);
  }
}

function render(res) {
  $("#resultado").hidden = false;
  const rec = $("#recomendacao");
  rec.textContent = res.recomendacao_texto;
  rec.className = "recomendacao " + res.recomendacao;
  $("#k-dose").textContent = nf(res.otimo.dose, 1);
  $("#k-prod").textContent = nf(res.otimo.produtividade, 0);
  $("#k-lucro").textContent = nf(res.otimo.lucro, 2);
  $("#k-tec").textContent = nf(res.tecnico.dose, 1);
  $("#k-ganho").textContent = nf(res.ganho_vs_tecnico, 2);

  const c = res.curva;
  const marcas = [
    { x: res.otimo.dose, cor: "#1f6f43", rotulo: `x* = ${nf(res.otimo.dose, 1)}` },
    { x: res.tecnico.dose, cor: "#b7791f", rotulo: `x técnica = ${nf(res.tecnico.dose, 1)}` },
  ];
  grafico($("#g-lucro"), {
    xs: c.dose, ys: c.lucro, rotuloX: "Dose de adubo (kg/ha)", rotuloY: "Lucro bruto (R$/ha)",
    pontos: [
      { x: res.otimo.dose, y: res.otimo.lucro, cor: marcas[0].cor, rotulo: marcas[0].rotulo },
      { x: res.tecnico.dose, y: res.tecnico.lucro, cor: marcas[1].cor, rotulo: marcas[1].rotulo },
    ],
  });
  const pontosEnsaio = estado.dados
    .filter((d) => d.dose >= res.dominio[0] - 1e-9 && d.dose <= res.dominio[1] + 1e-9)
    .map((d) => ({ x: d.dose, y: d.produtividade, cor: "#44554b", forma: "quadrado" }));
  grafico($("#g-prod"), {
    xs: c.dose, ys: c.produtividade, rotuloX: "Dose de adubo (kg/ha)", rotuloY: "Produtividade (kg/ha)",
    pontos: [
      ...pontosEnsaio,
      { x: res.otimo.dose, y: res.otimo.produtividade, cor: marcas[0].cor, rotulo: "ótimo econômico" },
      { x: res.tecnico.dose, y: res.tecnico.produtividade, cor: marcas[1].cor, rotulo: "máxima produção" },
    ],
  });

  // Como a solução foi escolhida
  $("#passos").innerHTML = res.passos
    .map((p) => `<li><strong>${esc(p.titulo)}</strong>${p.linhas.map((l) => `<div class="formula">${esc(l)}</div>`).join("")}</li>`)
    .join("");
  const tb = $("#t-fronteira tbody");
  tb.innerHTML = res.fronteira
    .map((f) => `<tr class="${Math.abs(f.x - res.otimo.dose) < 1e-9 ? "atual" : ""}"><td>${nf(f.x, 2)}</td><td>${nf(f.valor, 2)}</td><td class="texto">${esc(f.origem)}</td></tr>`)
    .join("");
  $("#t-fronteira").hidden = false;

  // Sensibilidade
  const s = res.sensibilidade;
  let txt = `Com adubo a ${brl(res.entrada.preco_insumo)}/kg e feijão a ${brl(res.entrada.preco_produto)}/kg, a razão de preços é Px/m = ${nf(res.entrada.razao_precos, 3)} e a dose ótima é ${nf(res.otimo.dose, 1)} kg/ha.`;
  if (s.valido && s.dx_dPx !== null) {
    txt += ` Derivada: dx*/dPx = ${nf(s.dx_dPx, 1)} kg/ha por R$/kg (cada R$ 0,10 a mais no adubo muda a dose ótima em ${nf(s.dx_dPx * 0.1, 1)} kg/ha).`;
  }
  if (res.entrada.razao_limite) txt += ` Só vale adubar enquanto Px/m < ${nf(res.entrada.razao_limite, 3)}.`;
  $("#sens-texto").textContent = txt;
  $("#t-cenarios tbody").innerHTML = res.cenarios
    .map((c2) => `<tr class="${Math.abs(c2.preco_insumo - res.entrada.preco_insumo) < 1e-4 ? "atual" : ""}"><td>${nf(c2.preco_insumo, 2)}</td><td>${nf(c2.razao_precos, 3)}</td><td>${nf(c2.dose_otima, 1)}</td><td>${nf(c2.lucro_otimo, 2)}</td></tr>`)
    .join("");
}

/* --------------------------------------------------------------- Dados */
async function carregarDados() {
  const r = await api("/api/dados");
  estado.dados = r.linhas;
  $("#t-dados tbody").innerHTML = r.linhas
    .map((l) => `<tr><td>${nf(l.dose, 2)}</td><td>${nf(l.produtividade, 2)}</td><td><button class="btn ghost mini" data-del="${l.id}" type="button">Remover</button></td></tr>`)
    .join("");
}

async function acaoDados(fn, msgOk) {
  mostrarMsgDados("");
  try {
    await fn();
    await carregarDados();
    carregarValidacao();
    if (estado.ultimo) calcular(false);  // atualiza a calculadora com os dados novos
    if (msgOk) mostrarMsgDados(msgOk, true);
  } catch (e) {
    mostrarMsgDados(e.message, false);
  }
}

/* ------------------------------------------------------------ Validação */
async function carregarValidacao() {
  const alvo = $("#valid-corpo");
  try {
    const v = await api("/api/validacao");
    let h = `<h3 class="sub">a) Reprodução dos resultados publicados no artigo ${v.reproducao_ok ? '<span class="ok">✔ conferem</span>' : '<span class="falha">✘ divergem</span>'}</h3>`;
    h += `<table class="tabela"><thead><tr><th>Grandeza</th><th>Publicado</th><th>Calculado (SymPy)</th><th>Diferença</th><th>Status</th></tr></thead><tbody>`;
    h += v.reproducao
      .map((i) => `<tr><td>${esc(i.nome)}</td><td>${nf(i.publicado, 2)} ${esc(i.unidade)}</td><td>${nf(i.calculado, 2)} ${esc(i.unidade)}</td><td>${nf(i.diferenca, 3)}</td><td class="${i.ok ? "ok" : "falha"}">${i.ok ? "✔" : "✘"}</td></tr>`)
      .join("");
    h += `</tbody></table>`;
    const inc = v.inconsistencia_artigo;
    h += `<h3 class="sub">b) Inconsistência encontrada no artigo</h3><p>${esc(inc.texto)} Lucro em 308,8 kg/ha: ${brl(inc.lucro_308_8)}; em 380,8 kg/ha: ${brl(inc.lucro_380_8)}.</p>`;
    h += `<h3 class="sub">c) Ajuste aos dados do ensaio</h3>`;
    if (v.ajuste) {
      const a = v.ajuste;
      h += `<p>Y(x) = ${nf(a.a, 2)} + ${nf(a.b, 4)}·x ${a.c < 0 ? "−" : "+"} ${nf(Math.abs(a.c), 6)}·x² &nbsp;·&nbsp; n = ${a.n_pontos} pontos, graus de liberdade = ${a.gl_residuais}, R² = ${nf(a.r2, 4)}, RMSE = ${nf(a.rmse, 2)} kg/ha.</p>`;
      if (a.aviso) h += `<div class="alerta erro">${esc(a.aviso)}</div>`;
    } else {
      h += `<p class="muted">${esc(v.erro_ajuste)}</p>`;
    }
    h += `<h3 class="sub">d) Robustez: parábola × modelo de Mitscherlich (mesmos dados)</h3>`;
    h += `<table class="tabela"><thead><tr><th>Cenário</th><th>Dose (parábola)</th><th>Dose (Mitscherlich)</th><th>Diferença</th></tr></thead><tbody>`;
    h += v.mitscherlich
      .map((m) => (m.aplicavel
        ? `<tr><td class="texto">${esc(m.rotulo)}</td><td>${nf(m.dose_quadratica, 1)} kg/ha</td><td>${nf(m.dose_mitscherlich, 1)} kg/ha</td><td>${nf(m.diferenca_pct, 1)}%</td></tr>`
        : `<tr><td class="texto">${esc(m.rotulo)}</td><td colspan="3" class="texto muted">Não aplicável: ${esc(m.motivo)}</td></tr>`))
      .join("");
    h += `</tbody></table>`;
    h += `<h3 class="sub">e) Limitações</h3><ul class="lista-limites">${v.limitacoes.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`;
    alvo.innerHTML = h;
  } catch (e) {
    alvo.innerHTML = `<div class="alerta erro">${esc(e.message)}</div>`;
  }
}

/* ------------------------------------------------------------ Histórico */
async function carregarHistorico() {
  try {
    const r = await api("/api/historico");
    $("#t-hist tbody").innerHTML = r.cenarios.length
      ? r.cenarios
          .map((c) => `<tr><td>${c.id}</td><td class="texto">${esc(c.criado_em.replace("T", " ").replace("+00:00", ""))}</td><td class="texto">${esc(c.modelo)}</td><td>${nf(c.preco_produto, 2)}</td><td>${nf(c.preco_insumo, 2)}</td><td>${nf(c.dose_otima, 1)} kg/ha</td><td>${brl(c.lucro_otimo)}</td><td class="texto">${esc(c.recomendacao.replace("_", " "))}</td></tr>`)
          .join("")
      : `<tr><td colspan="8" class="texto muted">Nenhum cenário salvo ainda. Use "Calcular e salvar".</td></tr>`;
  } catch (e) {
    $("#t-hist tbody").innerHTML = `<tr><td colspan="8" class="texto">${esc(e.message)}</td></tr>`;
  }
}

/* --------------------------------------------------------------- Eventos */
function iniciar() {
  $("#form").addEventListener("submit", (ev) => { ev.preventDefault(); calcular(true); });
  $("#modelo").addEventListener("change", () => calcular(false));

  let timer;
  $("#slider-px").addEventListener("input", (ev) => {
    const v = parseFloat(ev.target.value);
    $("#slider-valor").textContent = brl(v);
    $("#px").value = v.toFixed(2);
    clearTimeout(timer);
    timer = setTimeout(() => calcular(false), 120);
  });
  $("#px").addEventListener("input", (ev) => {
    const v = parseFloat(ev.target.value);
    if (!Number.isNaN(v)) {
      $("#slider-px").value = Math.min(4, Math.max(0.2, v));
      $("#slider-valor").textContent = brl(v);
    }
  });

  $("#form-dado").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const dose = parseFloat($("#d-dose").value), produtividade = parseFloat($("#d-prod").value);
    acaoDados(async () => {
      await api("/api/dados", json({ dose, produtividade }));
      $("#form-dado").reset();
    }, "Linha adicionada.");
  });
  $("#t-dados").addEventListener("click", (ev) => {
    const id = ev.target.dataset && ev.target.dataset.del;
    if (id) acaoDados(() => api(`/api/dados/${id}`, { method: "DELETE" }), "Linha removida.");
  });
  $("#btn-importar").addEventListener("click", () => {
    const arq = $("#arq").files[0];
    if (!arq) return mostrarMsgDados("Escolha um arquivo CSV primeiro.", false);
    const fd = new FormData();
    fd.append("arquivo", arq);
    fd.append("modo", $("#modo-imp").value);
    acaoDados(async () => {
      const r = await api("/api/dados/importar", { method: "POST", body: fd });
      $("#arq").value = "";
      mostrarMsgDados(`${r.importadas} linhas importadas (${r.modo}).`, true);
    });
  });
  $("#btn-restaurar").addEventListener("click", () =>
    acaoDados(() => api("/api/dados/restaurar", { method: "POST" }), "Dados do artigo restaurados."));
  $("#btn-limpar").addEventListener("click", async () => {
    if (!confirm("Apagar todo o histórico de cenários?")) return;
    await api("/api/historico", { method: "DELETE" });
    carregarHistorico();
  });
}

(async function main() {
  iniciar();
  try { await carregarDados(); } catch (e) { mostrarErro(e.message); }
  await calcular(false);
  carregarValidacao();
  carregarHistorico();
})();
