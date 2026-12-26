// MaiSim / Figuras — figuras para artigo a partir das rodadas (Marcelo, 29/10: "o MATLAB tem umas figuras muito boas"; um
// módulo no trilho, separado do scope): escolher a rodada (e uma B para comparar), os painéis (os do scope desta rodada, um
// com tudo, ou à mão), a janela de tempo e o estilo; a prévia é o PNG do servidor (scope/figura.py, matplotlib) e os botões
// baixam PDF/SVG/EPS (vetoriais) ou PNG/TIFF a 600 dpi. Os ajustes ficam guardados neste navegador, por circuito.
"use strict";
const $ = (id) => document.getElementById(id);
const escH = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// as cores clássicas do scope (os nomes: scope.cor.*, do textos_scope.js) e as espessuras dele
const CLASSICAS = [["vermelho", "#e41a1c"], ["vermelho_escuro", "#8b0000"], ["laranja", "#ff7f0e"], ["marrom", "#8c564b"], ["ouro", "#b8860b"],
  ["verde", "#2ca02c"], ["verde_escuro", "#006400"], ["ciano", "#17becf"], ["azul", "#1f77b4"], ["azul_escuro", "#0b3d91"], ["roxo", "#9467bd"],
  ["magenta", "#d62ab0"], ["cinza", "#7f7f7f"], ["preto", "#111111"]];
const ESPESSURAS = [[0.8, "fina"], [1.3, "media"], [2, "grossa"], [3, "bem_grossa"]];
const TRACOS = ["continua", "tracejada", "pontilhada", "traco_ponto"];
const PALETA = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#7f7f7f"];   // a do scope
// a notação dos nomes (a regra do scope, partesMat: v_o → v com índice o)
const RE_MAT = /(^|[^\p{L}\p{N}_])([A-Za-z]{1,4})_([A-Za-z0-9]+(?:_[A-Za-z0-9]+)*)(?![\p{L}\p{N}_])/gu;
function htmlMat(texto) {
  const s = String(texto); let i = 0, m, out = ""; RE_MAT.lastIndex = 0;
  while ((m = RE_MAT.exec(s))) {
    const ini = m.index + m[1].length;
    out += escH(s.slice(i, ini)) + `<span class="mat"><span class="${m[2].length === 1 ? "mb" : "mr"}">${escH(m[2])}</span><sub>${escH(m[3].split("_").join(","))}</sub></span>`;
    i = RE_MAT.lastIndex;
  }
  return out + escH(s.slice(i));
}
const lerJSON = (k, padrao) => { try { const v = JSON.parse(localStorage.getItem(k) || "null"); return v == null ? padrao : v; } catch (e) { return padrao; } };
const guardaJSON = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* só nesta página */ } };
// o tempo com as unidades (10m, 10 ms, 500u, 500 µs, 0.01, 1e-2): em segundos; NaN se não entendeu
function lerTempo(txt) {
  const m = String(txt || "").trim().replace(",", ".").match(/^([-+]?\d*\.?\d+(?:e[-+]?\d+)?)\s*([pnuµμmk]?)\s*s?$/i);
  if (!m) return NaN;
  return parseFloat(m[1]) * ({ p: 1e-12, n: 1e-9, u: 1e-6, "µ": 1e-6, "μ": 1e-6, m: 1e-3, k: 1e3, "": 1 }[m[2]] ?? NaN);
}
function fmtTempo(s) {
  const a = Math.abs(s);
  const [f, u] = a === 0 ? [1, "s"] : a < 2e-3 ? [1e6, "µs"] : a < 2 ? [1e3, "ms"] : [1, "s"];
  return `${+(s * f).toPrecision(6)} ${u}`;
}

let ESTILOS = {}, FONTES = {}, RODADAS = [];
const R = { arq: "", meta: {}, canais: [], t0: 0, t1: 0 };   // a rodada A
let comparar = [], rotuloA = "", paineis = [], estilo = {}, janela = { t0: null, t1: null };   // comparar: [{arq, rotulo}]
const PADRAO_ESTILO = { preset: "ieee1", largura: null, altura: null, fonte: null, corpo: null, colunas: 1, legenda: "auto", lingua: "", grade: true, letras: false, pb: false };
const dono = (meta) => String((meta && (meta.chave_layout || meta.modelo || meta.planta)) || "");
const chave = () => (dono(R.meta) ? `maisim-figuras-v1:${dono(R.meta)}` : "");
const guarda = () => { if (chave()) guardaJSON(chave(), { paineis, estilo, janela }); };

// ---- os sinais e os painéis
// a cor, a espessura e o traço de um sinal: os do scope, com o que se escolheu para esta figura por cima (p.estilos, por painel)
function estiloSinal(canal, p) {
  const cores = lerJSON("maisim-scope-cores", {}), esp = lerJSON("maisim-scope-espessuras", {}), tr_ = lerJSON("maisim-scope-tracos", {});
  const idx = Math.max(0, R.canais.indexOf(canal));
  const base = { canal, cor: /^#[0-9a-f]{6}$/i.test(cores[canal] || "") ? cores[canal] : PALETA[idx % PALETA.length], esp: esp[canal] || 1.3, traco: tr_[canal] || "continua" };
  return { ...base, ...((p && p.estilos && p.estilos[canal]) || {}) };
}
function doScope() {                                    // os painéis desta rodada no scope (o layout guardado do circuito)
  const L = lerJSON(`maisim-scope-layout-v5:${dono(R.meta)}`, null);
  const ps = ((L && L.itens) || []).filter((x) => !x.secao && !x.xy && Array.isArray(x.sinais))
    .map((x) => ({ sinais: x.sinais.filter((c) => R.canais.includes(c)), ylabel: null, ymin: null, ymax: null })).filter((p) => p.sinais.length);
  return ps.length ? ps : null;
}
const tudo = () => [{ sinais: R.canais.slice(), ylabel: null, ymin: null, ymax: null }];
// a grandeza pelo nome (a mesma regra da unidade sugerida em scope/figura.py): v → V, i → A, P → W, T → °C…; "" sem unidade
function grandeza(c) {
  const b = String(c).split("_")[0];
  if (/^(theta|th|ang)$/i.test(b)) return "rad";
  if (/^(omega|w|wm|we)$/i.test(b)) return "rad/s";
  if (b === "n" || /^n[A-Z]/.test(b)) return "rpm";
  if (["Tel", "Te", "Tm", "Tl"].includes(b)) return "N·m";
  return { v: "V", u: "V", V: "V", U: "V", i: "A", I: "A", P: "W", T: "°C" }[b[0]] || "";
}
function porGrandeza() {                                // um painel por grandeza (as tensões juntas, as correntes juntas…); sem unidade, no fim
  const ordem = ["V", "A", "W", "°C", "rpm", "rad/s", "rad", "N·m", ""], g = new Map();
  for (const c of R.canais) { const u = grandeza(c); if (!g.has(u)) g.set(u, []); g.get(u).push(c); }
  return [...g.entries()].sort((a, b) => ordem.indexOf(a[0]) - ordem.indexOf(b[0])).map(([, sinais]) => ({ sinais, ylabel: null, ymin: null, ymax: null }));
}

function desenhaPaineis() {
  const box = $("paineis"); box.innerHTML = "";
  paineis.forEach((p, k) => {
    const d = document.createElement("div"); d.className = "painel";
    d.innerHTML = `<div class="topo"><b>${escH(tr("fig.painel.n", { n: k + 1 }))}</b>
      <button type="button" class="sobe" title="${escH(tr("fig.painel.sobe"))}" ${k ? "" : "disabled"}>↑</button>
      <button type="button" class="desce" title="${escH(tr("fig.painel.desce"))}" ${k < paineis.length - 1 ? "" : "disabled"}>↓</button>
      <button type="button" class="tira" title="${escH(tr("fig.painel.tira"))}">✕</button></div>
      <div class="sinais">${p.sinais.map((c) => `<span class="chip" data-c="${escH(c)}" style="--cor:${escH(estiloSinal(c, p).cor)}"><button type="button" class="nome-sinal" title="${escH(tr("fig.sinal.t_estilo"))}">${htmlMat(c)}</button><button type="button" class="tira-sinal" title="${escH(tr("fig.painel.tira_sinal"))}" aria-label="${escH(tr("fig.painel.tira_sinal"))}">✕</button></span>`).join("")}
        <button type="button" class="mais-sinais">${escH(tr("fig.painel.mais_sinais"))} ▾</button></div>
      <div class="campo"><label>${escH(tr("fig.painel.ylabel"))}</label><input type="text" class="ylabel" placeholder="${escH(tr("fig.painel.auto"))}" value="${escH(p.ylabel ?? "")}"></div>
      <div class="campo"><label>${escH(tr("fig.painel.y"))}</label><input type="text" class="curto ymin" placeholder="${escH(tr("fig.estilo.auto"))}" value="${escH(p.ymin ?? "")}">
        <span>${escH(tr("fig.janela.ate"))}</span><input type="text" class="curto ymax" placeholder="${escH(tr("fig.estilo.auto"))}" value="${escH(p.ymax ?? "")}"></div>
      ${p.sinais.length ? "" : `<div class="info">${escH(tr("fig.painel.vazio"))}</div>`}`;
    d.querySelectorAll(".tira-sinal").forEach((bt) => bt.addEventListener("click", () => {
      p.sinais = p.sinais.filter((c) => c !== bt.parentElement.dataset.c); mudou(true); }));
    d.querySelector(".mais-sinais").addEventListener("click", (e) => abreLista(e.currentTarget, p));
    d.querySelectorAll(".nome-sinal").forEach((bt) => bt.addEventListener("click", () => abreEstilo(bt, p, bt.parentElement.dataset.c)));
    d.querySelector(".ylabel").addEventListener("input", (e) => { p.ylabel = e.target.value === "" ? null : e.target.value; mudou(); });
    for (const k2 of ["ymin", "ymax"]) d.querySelector("." + k2).addEventListener("input", (e) => {
      const v = parseFloat(String(e.target.value).replace(",", ".")); p[k2] = Number.isFinite(v) ? v : null; mudou(); });
    d.querySelector(".sobe").onclick = () => { paineis.splice(k - 1, 0, paineis.splice(k, 1)[0]); mudou(true); };
    d.querySelector(".desce").onclick = () => { paineis.splice(k + 1, 0, paineis.splice(k, 1)[0]); mudou(true); };
    d.querySelector(".tira").onclick = () => { paineis.splice(k, 1); mudou(true); };
    box.appendChild(d);
  });
}

// a lista dos sinais de um painel (Marcelo, 30/10: "com muitos sinais, tem que ser dropdown, que só mostra os selecionados"):
// um filtro em cima e uma caixa por sinal; marcar e desmarcar muda o painel na hora; Esc, clicar fora ou o botão de novo fecha
function fechaLista() { let f = false; for (const id of ["lista-sinais", "estilo-sinal"]) { const m = document.getElementById(id); if (m) { m.remove(); f = true; } } return f; }
const poeAbaixo = (m, bt) => { const r = bt.getBoundingClientRect();
  m.style.left = `${Math.max(8, Math.min(r.left, innerWidth - m.offsetWidth - 8))}px`; m.style.top = `${r.bottom + 4 + scrollY}px`; };
// o estilo de um sinal nesta figura (clique no nome): a cor (as clássicas do scope ou uma qualquer), o traço e a espessura;
// "Como no scope" volta aos do scope. Só a figura muda (o scope continua com os dele)
function abreEstilo(bt, p, canal) {
  const aberta = document.getElementById("estilo-sinal"), mesma = aberta && aberta.dataset.de === `${paineis.indexOf(p)}|${canal}`;
  fechaLista(); if (mesma) return;
  const e = estiloSinal(canal, p), m = document.createElement("div");
  m.id = "estilo-sinal"; m.className = "lista-sinais estilo-sinal"; m.dataset.de = `${paineis.indexOf(p)}|${canal}`;
  m.innerHTML = `<div class="titulo">${htmlMat(canal)}</div>
    <div class="cores">${CLASSICAS.map(([n, c]) => `<button type="button" class="cor${c === e.cor ? " atual" : ""}" data-cor="${c}" style="background:${c}" title="${escH(tr(`scope.cor.${n}`))}" aria-label="${escH(tr(`scope.cor.${n}`))}"></button>`).join("")}
      <input type="color" class="cor-livre" value="${escH(e.cor)}" title="${escH(tr("fig.sinal.outra_cor"))}" aria-label="${escH(tr("fig.sinal.outra_cor"))}"></div>
    <div class="campo"><label>${escH(tr("fig.sinal.traco"))}</label><select class="traco">${TRACOS.map((t) => `<option value="${t}">${escH(tr(`fig.traco.${t}`))}</option>`).join("")}</select></div>
    <div class="campo"><label>${escH(tr("fig.sinal.espessura"))}</label><select class="esp">${ESPESSURAS.map(([v, n]) => `<option value="${v}">${escH(tr(`fig.esp.${n}`))}</option>`).join("")}</select></div>
    <div class="pe"><button type="button" class="volta">${escH(tr("fig.sinal.como_scope"))}</button></div>`;
  document.body.appendChild(m); poeAbaixo(m, bt);
  m.querySelector(".traco").value = TRACOS.includes(e.traco) ? e.traco : "continua";
  m.querySelector(".esp").value = String(ESPESSURAS.reduce((a, [v]) => (Math.abs(v - e.esp) < Math.abs(a - e.esp) ? v : a), 1.3));
  const muda = (x) => { p.estilos = { ...(p.estilos || {}), [canal]: { ...((p.estilos || {})[canal] || {}), ...x } }; mudou(true);
    const novo = [...document.querySelectorAll("#paineis .painel")][paineis.indexOf(p)];
    const b2 = novo && [...novo.querySelectorAll(".chip")].find((c) => c.dataset.c === canal); if (b2) poeAbaixo(m, b2);
    m.querySelectorAll(".cor").forEach((c) => c.classList.toggle("atual", c.dataset.cor === estiloSinal(canal, p).cor)); };
  m.querySelectorAll(".cor").forEach((c) => c.addEventListener("click", () => muda({ cor: c.dataset.cor })));
  m.querySelector(".cor-livre").addEventListener("input", (ev) => muda({ cor: ev.target.value }));
  m.querySelector(".traco").addEventListener("change", (ev) => muda({ traco: ev.target.value }));
  m.querySelector(".esp").addEventListener("change", (ev) => muda({ esp: parseFloat(ev.target.value) }));
  m.querySelector(".volta").onclick = () => { if (p.estilos) delete p.estilos[canal]; fechaLista(); mudou(true); };
}
function abreLista(bt, p) {
  const aberta = document.getElementById("lista-sinais"), mesma = aberta && aberta.dataset.de === String(paineis.indexOf(p));
  fechaLista(); if (mesma) return;
  const m = document.createElement("div"); m.id = "lista-sinais"; m.className = "lista-sinais"; m.dataset.de = String(paineis.indexOf(p));
  m.innerHTML = `<input type="search" class="filtro" placeholder="${escH(tr("fig.painel.filtro"))}" aria-label="${escH(tr("fig.painel.filtro"))}">
    <div class="itens">${R.canais.map((c) => `<label data-c="${escH(c)}"><input type="checkbox" value="${escH(c)}" ${p.sinais.includes(c) ? "checked" : ""}> ${htmlMat(c)}</label>`).join("")}</div>
    <div class="pe"><button type="button" class="todos">${escH(tr("fig.painel.todos"))}</button><button type="button" class="nenhum">${escH(tr("fig.painel.nenhum"))}</button></div>`;
  document.body.appendChild(m);
  const r = bt.getBoundingClientRect(); m.style.left = `${Math.max(8, Math.min(r.left, innerWidth - m.offsetWidth - 8))}px`;
  m.style.top = `${r.bottom + 4 + scrollY}px`;
  const aplica = () => { p.sinais = R.canais.filter((c) => m.querySelector(`input[value="${CSS.escape(c)}"]`).checked); mudou(true);
    const novo = document.querySelectorAll("#paineis .mais-sinais")[paineis.indexOf(p)];
    if (novo) { const rr = novo.getBoundingClientRect(); m.style.top = `${rr.bottom + 4 + scrollY}px`; } };
  m.querySelectorAll(".itens input").forEach((ck) => ck.addEventListener("change", aplica));
  m.querySelector(".filtro").addEventListener("input", (e) => { const f = e.target.value.trim().toLowerCase();
    m.querySelectorAll(".itens label").forEach((l) => { l.hidden = !!f && !l.dataset.c.toLowerCase().includes(f); }); });
  m.querySelector(".todos").onclick = () => { m.querySelectorAll(".itens label:not([hidden]) input").forEach((ck) => { ck.checked = true; }); aplica(); };
  m.querySelector(".nenhum").onclick = () => { m.querySelectorAll(".itens label:not([hidden]) input").forEach((ck) => { ck.checked = false; }); aplica(); };
  m.querySelector(".filtro").focus();
}
document.addEventListener("mousedown", (e) => { if (!e.target.closest("#lista-sinais, #estilo-sinal, .mais-sinais, .nome-sinal, #maisim-lista")) fechaLista(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") fechaLista(); });

// ---- o estilo
function opcoes(sel, lista, valor) {
  sel.innerHTML = lista.map(([v, rot]) => `<option value="${escH(v)}">${escH(rot)}</option>`).join(""); sel.value = valor;
}
function desenhaEstilo() {
  const e = ESTILOS[estilo.preset] || ESTILOS.ieee1 || {};
  opcoes($("sel-estilo"), Object.keys(ESTILOS).map((k) => [k, tr(`fig.est.${k}`)]), estilo.preset);
  // as fontes: a STIX é a padrão dos serifados (Marcelo, 30/10); a Times e a Arial se estão instaladas (senão, a parecida)
  const fid = { serif: "stix", sans: "arial" }[estilo.fonte || e.fonte] || estilo.fonte || "stix";
  opcoes($("sel-fonte"), ["stix", "times", "arial", "dejavu"].map((k) => [k, tr(`fig.fonte.${k}`) + (FONTES[k] === false ? ` (${tr("fig.fonte.nao_instalada")})` : "")]), fid);
  opcoes($("sel-colunas"), [["1", "1"], ["2", "2"], ["3", "3"]], String(estilo.colunas || 1));
  opcoes($("sel-legenda"), ["auto", "sd", "se", "id", "ie", "acima", "manual", "nenhuma"].map((k) => [k, tr(`fig.leg.${k}`)]), estilo.legenda === "melhor" ? "auto" : estilo.legenda);
  opcoes($("sel-lingua"), [["", tr("fig.ling.pagina")], ["pt", tr("fig.ling.pt")], ["en", tr("fig.ling.en")]], estilo.lingua || "");
  $("larg").value = String(estilo.largura ?? e.largura ?? "").replace(".", maisimI18n.lingua() === "en" ? "." : ",");
  $("alt").value = estilo.altura == null ? "" : String(estilo.altura);
  $("corpo").value = String(estilo.corpo ?? e.corpo ?? "");
  $("ck-grade").checked = estilo.grade !== false; $("ck-pb").checked = !!estilo.pb;
  opcoes($("sel-letras"), ["", "embaixo", "em_cima"].map((k) => [k, tr(`fig.letras.${k || "nao"}`)]), estilo.letras === true ? "embaixo" : estilo.letras || "");
}
const num = (v) => { const x = parseFloat(String(v).replace(",", ".")); return Number.isFinite(x) && x > 0 ? x : null; };
$("sel-estilo").addEventListener("change", (e) => { estilo = { ...estilo, preset: e.target.value, largura: null, altura: null, fonte: null, corpo: null }; desenhaEstilo(); mudou(); });
$("sel-fonte").addEventListener("change", (e) => { estilo.fonte = e.target.value; mudou(); });
$("sel-legenda").addEventListener("change", (e) => { estilo.legenda = e.target.value; paineis.forEach((p) => delete p.legenda_xy); mudou(); });
$("sel-colunas").addEventListener("change", (e) => { estilo.colunas = parseInt(e.target.value, 10) || 1; mudou(); });
$("sel-lingua").addEventListener("change", (e) => { estilo.lingua = e.target.value; mudou(); });
$("larg").addEventListener("input", (e) => { estilo.largura = num(e.target.value); mudou(); });
$("alt").addEventListener("input", (e) => { estilo.altura = num(e.target.value); mudou(); });
$("corpo").addEventListener("input", (e) => { estilo.corpo = num(e.target.value); mudou(); });
$("sel-letras").addEventListener("change", (e) => { estilo.letras = e.target.value; mudou(); });
for (const [id, k] of [["ck-grade", "grade"], ["ck-pb", "pb"]]) $(id).addEventListener("change", (e) => { estilo[k] = e.target.checked; mudou(); });

// ---- a janela de tempo
function desenhaJanela() {
  $("t0").value = fmtTempo(janela.t0 ?? R.t0); $("t1").value = fmtTempo(janela.t1 ?? R.t1);
  const a = janela.t0 ?? R.t0, b = janela.t1 ?? R.t1;
  $("info-janela").textContent = R.arq ? tr("fig.janela.info", { dur: fmtTempo(b - a), total: fmtTempo(R.t1 - R.t0) }) : "";
}
for (const id of ["t0", "t1"]) $(id).addEventListener("change", (e) => {
  const v = lerTempo(e.target.value);
  if (Number.isNaN(v)) { estado(tr("fig.janela.invalido", { txt: e.target.value }), true); return; }
  janela[id] = v; desenhaJanela(); mudou();
});
$("bt-inteira").onclick = () => { janela = { t0: null, t1: null }; desenhaJanela(); mudou(); };

// ---- a rodada
function desenhaRodadas() {
  const op = (r) => `<option value="${escH(r.arq)}">${escH(r.rotulo || r.arq)}</option>`;
  $("sel-a").innerHTML = (RODADAS.length ? "" : `<option value="">${escH(tr("fig.rodada.nenhuma_gravada"))}</option>`) + RODADAS.map(op).join("");
  $("sel-a").value = R.arq; $("rot-a").value = rotuloA;
  desenhaComparacoes();
}
// as rodadas comparadas (B, C, D…): cada uma com a lista, o rótulo da legenda e o ✕; o "+" põe mais uma
function desenhaComparacoes() {
  const box = $("comparacoes"); box.innerHTML = "";
  const op = (r) => `<option value="${escH(r.arq)}">${escH(r.rotulo || r.arq)}</option>`;
  comparar.forEach((c, i) => {
    const d = document.createElement("div"); d.className = "comparacao";
    d.innerHTML = `<span class="letra">${String.fromCharCode(66 + i)}</span><select aria-label="${escH(tr("fig.rodada.comparar"))}">${RODADAS.map(op).join("")}</select>
      <button type="button" title="${escH(tr("fig.rodada.tira_comp"))}" aria-label="${escH(tr("fig.rodada.tira_comp"))}">✕</button>
      <input type="text" placeholder="${escH(tr("fig.rodada.rot_comp", { letra: String.fromCharCode(66 + i) }))}" value="${escH(c.rotulo || "")}" aria-label="${escH(tr("fig.rodada.rotulo"))}">`;
    const sel = d.querySelector("select"); sel.value = c.arq;
    sel.addEventListener("change", () => { c.arq = sel.value; mudou(); });
    d.querySelector("input").addEventListener("input", (e) => { c.rotulo = e.target.value; mudou(); });
    d.querySelector("button").onclick = () => { comparar.splice(i, 1); desenhaComparacoes(); mudou(); };
    box.appendChild(d);
  });
  $("bt-comparar").disabled = comparar.length >= 8 || RODADAS.length < 2;
}
async function abreRodada(arq, de = null) {
  if (!arq) return;
  const r = await fetch(`canais?arq=${encodeURIComponent(arq)}`).then((x) => x.json()).catch(() => null);
  if (!r || r.erro) { estado((r && r.erro) || tr("fig.rodada.erro"), true); return; }
  Object.assign(R, { arq, meta: r.meta || {}, canais: r.canais || [], t0: r.t0, t1: r.t1 });
  const salvo = lerJSON(chave(), null);
  if (de) { paineis = (de.paineis || []).length ? de.paineis : (doScope() || porGrandeza()); janela = { t0: de.t0 ?? null, t1: de.t1 ?? null }; comparar = de.arqB ? [{ arq: de.arqB, rotulo: "" }] : []; }
  else if (salvo && Array.isArray(salvo.paineis)) {
    paineis = salvo.paineis.map((p) => ({ ...p, sinais: (p.sinais || []).filter((c) => R.canais.includes(c)) }));
    janela = salvo.janela || { t0: null, t1: null };
  } else { paineis = doScope() || porGrandeza(); janela = { t0: null, t1: null }; }
  if (janela.t0 != null && (janela.t0 < R.t0 || janela.t0 >= R.t1)) janela.t0 = null;
  if (janela.t1 != null && (janela.t1 > R.t1 || janela.t1 <= R.t0)) janela.t1 = null;
  estilo = { ...PADRAO_ESTILO, ...((salvo && salvo.estilo) || estilo) };
  const sel = RODADAS.find((x) => x.arq === arq);
  $("info-rodada").textContent = tr("fig.rodada.info", { n: R.canais.length, dur: fmtTempo(R.t1 - R.t0) }) + (sel && sel.rotulo ? ` · ${sel.rotulo}` : "");
  desenhaRodadas(); desenhaPaineis(); desenhaJanela(); desenhaEstilo(); mudou(false, true);
}
$("sel-a").addEventListener("change", (e) => abreRodada(e.target.value));
// ---- importar um .mat do MATLAB (Marcelo, 23/12: comparar o resultado de um coautor com as rodadas daqui): o servidor grava
// cada grupo de sinais do arquivo como uma rodada (scope/importa_mat.py); a primeira entra na figura (a A, ou mais uma para
// comparar). Sem um vetor de tempo com nome conhecido, o servidor devolve os candidatos e a pessoa escolhe
let matPendente = null;
function infoMat(txt, erro) { const e = $("info-mat"); e.textContent = txt || ""; e.className = erro ? "erro" : "info"; }
async function importaMat(arq, tempo) {
  infoMat(tr("fig.mat.lendo", { arq: arq.name })); $("bt-importar-mat").disabled = $("bt-tempo-mat").disabled = true;
  try {
    const r = await fetch(`importar_mat?nome=${encodeURIComponent(arq.name)}${tempo ? "&tempo=" + encodeURIComponent(tempo) : ""}`,
      { method: "POST", headers: { "Content-Type": "application/octet-stream", "X-MaiSim": "1" }, body: arq });
    const j = await r.json().catch(() => ({})), cand = j.candidatos || [];
    matPendente = !r.ok && cand.length ? arq : null; $("escolhe-tempo").hidden = !matPendente;
    if (matPendente) $("sel-tempo-mat").innerHTML = cand.map((c) => `<option>${escH(c)}</option>`).join("");
    if (!r.ok) throw new Error(j.erro || tr("fig.mat.erro"));
    const novas = j.rodadas || [];
    RODADAS = await fetch("rodadas").then((x) => x.json()).catch(() => RODADAS);
    if (!R.arq) await abreRodada(novas[0].arq);
    else { if (comparar.length < 8) comparar.push({ arq: novas[0].arq, rotulo: novas[0].rotulo || "" }); desenhaRodadas(); mudou(); }
    infoMat(tr("fig.mat.importado", { n: novas.length, arq: arq.name }));
  } catch (e) { infoMat(e.message, true); }
  $("bt-importar-mat").disabled = $("bt-tempo-mat").disabled = false;
}
$("bt-importar-mat").onclick = () => $("arq-mat").click();
$("arq-mat").addEventListener("change", (e) => { const a = e.target.files[0]; e.target.value = ""; if (a) importaMat(a); });
$("bt-tempo-mat").onclick = () => { if (matPendente) importaMat(matPendente, $("sel-tempo-mat").value); };
$("rot-a").addEventListener("input", (e) => { rotuloA = e.target.value; mudou(); });
$("bt-comparar").onclick = () => {                     // a próxima rodada da lista (a mais recente que ainda não está na figura)
  const usadas = new Set([R.arq, ...comparar.map((c) => c.arq)]), prox = RODADAS.find((r) => !usadas.has(r.arq)) || RODADAS[0];
  comparar.push({ arq: prox.arq, rotulo: "" }); desenhaComparacoes(); mudou();
};
$("bt-painel").onclick = () => { paineis.push({ sinais: [], ylabel: null, ymin: null, ymax: null }); mudou(true); };
$("bt-do-scope").onclick = () => { const p = doScope(); if (p) { paineis = p; mudou(true); } else estado(tr("fig.paineis.sem_scope"), true); };
$("bt-tudo").onclick = () => { paineis = tudo(); mudou(true); };
$("bt-grandeza").onclick = () => { paineis = porGrandeza(); mudou(true); };

// ---- a prévia e os arquivos
function pedido(formato, nome) {
  const ps = paineis.filter((p) => p.sinais.length).map((p) => ({ sinais: p.sinais.map((c) => estiloSinal(c, p)), ylabel: p.ylabel, ymin: p.ymin, ymax: p.ymax,
    legenda_xy: p.legenda_xy || null }));
  const lg = estilo.lingua || (maisimI18n.lingua() === "en" ? "en" : "pt");
  return { arq: R.arq, rotuloA, comparar: comparar.filter((c) => c.arq), t0: janela.t0, t1: janela.t1, paineis: ps,
    estilo: { ...estilo, lingua: lg, fonte: $("sel-fonte").value || estilo.fonte }, formato, ...(nome ? { nome } : {}) };   // a fonte que a lista mostra
}
async function gera(formato, nome) {                   // nome: o dos arquivos do pacote MATLAB (o .m chama o .mat por ele)
  const r = await fetch("figura", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(pedido(formato, nome)) });
  if (!r.ok) { let m = ""; try { m = (await r.json()).erro; } catch (e) { /* sem corpo */ } throw new Error(m || `HTTP ${r.status}`); }
  if (formato === "previa") {
    try { eixos = JSON.parse(r.headers.get("X-Eixos") || "[]"); legendas = JSON.parse(r.headers.get("X-Legendas") || "[]"); }
    catch (e) { eixos = []; legendas = []; }
  }
  return r.blob();
}
// a legenda onde a pessoa quiser (Marcelo, 17/11: "clicar nela e escolher onde ficar"; "não é tão preciso"): o servidor diz
// onde está cada gráfico e cada legenda na prévia (X-Eixos, X-Legendas: [x0, y0, largura, altura] em fração da figura, de baixo
// para cima). Arrastar a legenda a põe onde soltar; um clique num gráfico a centraliza no ponto. Vira legenda_xy do painel (o
// canto de cima à esquerda, em fração dos eixos) e a lista Legenda passa a "Manual"; escolher outra na lista tira as posições
let eixos = [], legendas = [];
const comSinais = () => paineis.filter((p) => p.sinais.length);
function dicaLegenda() {
  const pode = estilo.legenda !== "nenhuma" && comSinais().length > 0 && !$("previa").hidden;
  $("dica-legenda").hidden = !pode || !legendas.some(Boolean); $("previa").classList.toggle("clicavel", pode && legendas.some(Boolean));
  const L = $("legendas"); L.innerHTML = "";
  if (!pode) return;
  legendas.forEach((b, k) => {
    if (!b) return;
    const d = document.createElement("div"); d.className = "leg"; d.dataset.k = k; d.title = tr("fig.leg.arraste");
    d.tabIndex = 0; d.setAttribute("role", "button"); d.setAttribute("aria-label", tr("fig.leg.teclado", { n: k + 1 }));
    Object.assign(d.style, { left: `${b[0] * 100}%`, top: `${(1 - b[1] - b[3]) * 100}%`, width: `${b[2] * 100}%`, height: `${b[3] * 100}%` });
    L.appendChild(d);
    if (focoLegenda === k) { d.focus(); }
  });
  focoLegenda = null;
}
// põe a legenda do gráfico k com o canto de cima à esquerda em (fx, fy), fração da figura
function poeLegenda(k, fx, fy) {
  const p = comSinais()[k], ax = eixos[k]; if (!p || !ax) return;
  const r = (x) => Math.round(Math.min(1.5, Math.max(-0.5, x)) * 1000) / 1000;
  p.legenda_xy = [r((fx - ax[0]) / ax[2]), r((fy - ax[1]) / ax[3])];
  estilo.legenda = "manual"; $("sel-legenda").value = "manual";
  mudou(false, true);
}
$("legendas").addEventListener("pointerdown", (e) => {
  const d = e.target.closest(".leg"); if (!d) return;
  e.preventDefault(); d.setPointerCapture(e.pointerId); d.classList.add("arrastando");
  const caixa = $("previa").getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY, l0 = d.offsetLeft, t0 = d.offsetTop;
  const move = (ev) => { d.style.left = `${l0 + ev.clientX - x0}px`; d.style.top = `${t0 + ev.clientY - y0}px`; };
  const solta = (ev) => {
    d.removeEventListener("pointermove", move); d.removeEventListener("pointerup", solta); d.classList.remove("arrastando");
    if (Math.abs(ev.clientX - x0) + Math.abs(ev.clientY - y0) < 3) return;   // não arrastou: fica onde estava
    poeLegenda(+d.dataset.k, (l0 + ev.clientX - x0) / caixa.width, 1 - (t0 + ev.clientY - y0) / caixa.height);
  };
  d.addEventListener("pointermove", move); d.addEventListener("pointerup", solta);
});
// pelo teclado: Tab chega na legenda; as setas a movem 1 % da figura (Shift: 5 %); o foco volta nela depois do redesenho
let focoLegenda = null;
$("legendas").addEventListener("keydown", (e) => {
  const d = e.target.closest(".leg"), passo = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
  if (!d || !passo) return;
  e.preventDefault();
  const k = +d.dataset.k, b = legendas[k], m = e.shiftKey ? 0.05 : 0.01;
  focoLegenda = k; poeLegenda(k, b[0] + passo[0] * m, b[1] + b[3] + passo[1] * m);
});
$("previa").addEventListener("click", (e) => {
  if (estilo.legenda === "nenhuma") return;
  const r = e.currentTarget.getBoundingClientRect();
  const u = (e.clientX - r.left) / r.width, v = 1 - (e.clientY - r.top) / r.height;
  const k = eixos.findIndex(([x0, y0, w, h]) => u >= x0 && u <= x0 + w && v >= y0 && v <= y0 + h);
  const b = legendas[k]; if (k < 0 || !b) return;
  poeLegenda(k, u - b[2] / 2, v + b[3] / 2);      // o centro da legenda no ponto clicado
});
function estado(txt, erro) { const e = $("estado"); e.textContent = txt || ""; e.className = erro ? "erro" : ""; }
let tPrevia = null, nPrevia = 0, urlPrevia = null;
function mudou(redesenha, ja) {
  if (redesenha) desenhaPaineis();
  guarda();
  clearTimeout(tPrevia); tPrevia = setTimeout(previa, ja ? 0 : 400);
}
// a prévia ocupa a moldura toda (Marcelo, 17/11: "o preview poderia ser maior"): a largura dela, sem passar da altura da tela;
// é a mesma figura ampliada, o tamanho de verdade (em cm) fica escrito embaixo
function ajustaPrevia() {
  const img = $("previa"); if (img.hidden || !img.naturalWidth) return;
  const caixa = img.closest(".folha-moldura"), alto = window.innerHeight - 52 - 200;   // a coluna é sticky (top 52): o título, a moldura e os botões de baixo
  const larg = Math.min(caixa.clientWidth - 32, Math.max(240, alto) * img.naturalWidth / img.naturalHeight);
  img.style.width = `${Math.max(120, larg)}px`;
}
window.addEventListener("resize", () => { clearTimeout(ajustaPrevia.t); ajustaPrevia.t = setTimeout(ajustaPrevia, 100); });
async function previa() {
  if (!R.arq || !paineis.some((p) => p.sinais.length)) { $("previa").hidden = true; estado(tr("fig.previa.vazia")); return; }
  const n = ++nPrevia; estado(tr("fig.previa.gerando"));
  try {
    const b = await gera("previa"); if (n !== nPrevia) return;
    if (urlPrevia) URL.revokeObjectURL(urlPrevia);
    urlPrevia = URL.createObjectURL(b); const img = $("previa");
    img.onload = () => { const cm = (px) => (px / 300 * 2.54).toLocaleString(maisimI18n.lingua() === "en" ? "en" : "pt-BR", { maximumFractionDigits: 1 });
      ajustaPrevia(); dicaLegenda();
      estado(tr("fig.previa.tam", { l: cm(img.naturalWidth), a: cm(img.naturalHeight) })); };
    img.src = urlPrevia; img.hidden = false;
  } catch (e) { if (n === nPrevia) { estado(e.message, true); } }
}
const pad = (x) => String(x).padStart(2, "0");
document.querySelectorAll("#exportar button").forEach((bt) => bt.addEventListener("click", async () => {
  const f = bt.dataset.formato; if (!R.arq) return;
  bt.disabled = true; estado(tr("fig.exp.gerando", { formato: bt.textContent }));
  try {
    const d = new Date();
    // figura_maisim_<circuito>_<data> (o circuito pelo arquivo do modelo; a "planta" das rodadas do Gecko é "gecko": fora, Marcelo 30/10)
    const circ = String(R.meta.modelo || "").split(/[\\/]/).pop().replace(/\.ipes$/i, "").replace(/[^\w-]+/g, "_");
    const nome = `figura_maisim${circ ? "_" + circ : ""}_${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}`.replace(/-/g, f === "matlab" ? "_" : "-")
      + `.${{ tiff: "tif", matlab: "zip" }[f] || f}`;   // (o pacote MATLAB: um nome que o MATLAB aceita para o script, sem hífen)
    const b = await gera(f, f === "matlab" ? nome.replace(/\.zip$/, "") : "");
    const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = nome; document.body.appendChild(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    estado(tr("fig.exp.baixado", { arq: nome }));
  } catch (e) { estado(e.message, true); }
  bt.disabled = false;
}));

// ---- o tema (o trilho grava "maisim-tema"; "sistema" segue o sistema) e o idioma
function acompanhaTema() {
  let t = "sistema"; try { t = localStorage.getItem("maisim-tema") || "sistema"; } catch (e) { /* ok */ }
  document.documentElement.dataset.tema = t === "escuro" || (t === "sistema" && matchMedia("(prefers-color-scheme: dark)").matches) ? "escuro" : "claro";
}
window.addEventListener("storage", (e) => { if (e.key === "maisim-tema") acompanhaTema(); });
window.addEventListener("maisim-tema", acompanhaTema);
try { matchMedia("(prefers-color-scheme: dark)").addEventListener("change", acompanhaTema); } catch (e) { /* ok */ }
maisimI18n.aoMudar(() => { desenhaRodadas(); desenhaPaineis(); desenhaEstilo(); desenhaJanela();
  if (R.arq) $("info-rodada").textContent = tr("fig.rodada.info", { n: R.canais.length, dur: fmtTempo(R.t1 - R.t0) }); mudou(); });

// ---- os cartões que recolhem (Marcelo, 30/10): o título abre e fecha; guardado neste navegador
(() => {
  const fechados = new Set(lerJSON("maisim-figuras-recolhidos", []));
  document.querySelectorAll(".dobravel").forEach((c) => {
    const bt = c.querySelector(".dobra"), poe = (r) => { c.classList.toggle("recolhida", r); bt.setAttribute("aria-expanded", String(!r)); };
    poe(fechados.has(c.dataset.sec));
    bt.addEventListener("click", () => { const r = !c.classList.contains("recolhida"); poe(r);
      if (r) fechados.add(c.dataset.sec); else fechados.delete(c.dataset.sec); guardaJSON("maisim-figuras-recolhidos", [...fechados]); });
  });
})();

// ---- a partida: os estilos, as rodadas e a escolhida (?a=, ou a que veio do scope: "Abrir no Figuras")
(async () => {
  let est_;
  [est_, RODADAS] = await Promise.all([fetch("estilos").then((r) => r.json()).catch(() => ({})), fetch("rodadas").then((r) => r.json()).catch(() => [])]);
  ESTILOS = (est_ && est_.estilos) || {}; FONTES = (est_ && est_.fontes) || {};
  estilo = { ...PADRAO_ESTILO };
  let de = lerJSON("maisim-figuras-do-scope", null);
  try { localStorage.removeItem("maisim-figuras-do-scope"); } catch (e) { /* ok */ }
  if (de && !(Date.now() - (de.quando || 0) < 60000)) de = null;
  const q = new URLSearchParams(location.search).get("a");
  const arq = (de && de.arq) || q || (RODADAS[0] && RODADAS[0].arq) || "";
  desenhaRodadas(); desenhaEstilo();
  if (arq) await abreRodada(arq, de && de.arq === arq ? de : null); else estado(tr("fig.previa.vazia"));
})();
