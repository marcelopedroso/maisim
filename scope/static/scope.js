// maisim-scope: painéis configuráveis (uPlot) em seções, cursor sincronizado no tempo, zoom X/Y/área e o enquadrar (ver tudo) em cada painel
// (o tempo é comum aos painéis ligados; um painel solto tem o seu), Ctrl + roda, pulsos de PWM e formas de onda medidas no
// Gecko com a resolução do passo fino no zoom, salvar PNG.
// Modos "Ao vivo" (SSE) e "Comparar" (A em cores; B na cor do mesmo sinal, mais clara e tracejada).
"use strict";
const BRACOS = ["au", "al", "bu", "bl", "cu", "cl"];
const NOME = (b) => tr(`scope.braco.${b}`);              // o nome do braço (sup a, inf a…), no idioma
const PALETA = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#7f7f7f"];
// cores escolhidas pelo usuário, por sinal (vale em todos os painéis; guardadas no navegador); as clássicas, para não
// virar salada, e qualquer #rrggbb. O nome é o da chave do dicionário (scope.cor.vermelho_escuro…), mostrado no idioma
const CLASSICAS = [["vermelho", "#e41a1c"], ["vermelho_escuro", "#8b0000"], ["laranja", "#ff7f0e"], ["marrom", "#8c564b"], ["ouro", "#b8860b"],
  ["verde", "#2ca02c"], ["verde_escuro", "#006400"], ["ciano", "#17becf"], ["azul", "#1f77b4"], ["azul_escuro", "#0b3d91"], ["roxo", "#9467bd"],
  ["magenta", "#d62ab0"], ["cinza", "#7f7f7f"], ["preto", "#111111"]];
let coresSinal = (() => { try { return JSON.parse(localStorage.getItem("maisim-scope-cores") || "{}") || {}; } catch (e) { return {}; } })();
const corValida = (c) => /^#[0-9a-fA-F]{6}$/.test(c) ? c.toLowerCase() : /^#[0-9a-fA-F]{3}$/.test(c) ? ("#" + c.slice(1).split("").map((x) => x + x).join("")).toLowerCase() : null;
function corDoSinal(canal, idx) { return corValida(coresSinal[canal] || "") || PALETA[idx % PALETA.length]; }
function poeCorSinal(canal, cor) {                       // cor null: volta ao padrão (a paleta pela ordem)
  if (cor) coresSinal[canal] = cor; else delete coresSinal[canal];
  try { localStorage.setItem("maisim-scope-cores", JSON.stringify(coresSinal)); } catch (e) { /* só nesta página */ }
  for (const p of paineis()) if (p.sinais.includes(canal)) criaGrafico(p);
}
// a espessura da linha, por sinal, como a cor (Marcelo, 22/10: "além da cor, a espessura dos sinais"); 1.3 é a de sempre
const ESPESSURAS = [0.8, 1.3, 2, 3];
let espessurasSinal = (() => { try { return JSON.parse(localStorage.getItem("maisim-scope-espessuras") || "{}") || {}; } catch (e) { return {}; } })();
const espessuraValida = (w) => ESPESSURAS.includes(+w) ? +w : null;
function espessuraDoSinal(canal) { return espessuraValida(espessurasSinal[canal]) || 1.3; }
function poeEspessuraSinal(canal, w) {
  if (espessuraValida(w) && +w !== 1.3) espessurasSinal[canal] = +w; else delete espessurasSinal[canal];
  try { localStorage.setItem("maisim-scope-espessuras", JSON.stringify(espessurasSinal)); } catch (e) { /* só nesta página */ }
  for (const p of paineis()) if (p.sinais.includes(canal)) criaGrafico(p);
}
// o traço da linha, por sinal, como a espessura (Marcelo, 23/10: "contínuo ou tracejado"): contínua (a de sempre), tracejada
// ou pontilhada; em todos os painéis, no PNG e nas visões exportadas
const TRACOS = { continua: null, tracejada: [8, 5], pontilhada: [2, 4] };
let tracosSinal = (() => { try { return JSON.parse(localStorage.getItem("maisim-scope-tracos") || "{}") || {}; } catch (e) { return {}; } })();
const tracoValido = (t) => (Object.prototype.hasOwnProperty.call(TRACOS, t) ? t : null);
const tracoDoSinal = (canal) => tracoValido(tracosSinal[canal]) || "continua";
function poeTracoSinal(canal, t) {
  if (tracoValido(t) && t !== "continua") tracosSinal[canal] = t; else delete tracosSinal[canal];
  try { localStorage.setItem("maisim-scope-tracos", JSON.stringify(tracosSinal)); } catch (e) { /* só nesta página */ }
  for (const p of paineis()) if (p.sinais.includes(canal)) criaGrafico(p);
}
// B (Comparar): a cor do mesmo sinal, misturada com o branco — dá para saber quem é quem com vários sinais
function corClara(cor, t = 0.5) {
  const n = parseInt(cor.slice(1), 16), mix = (v) => Math.round(v + (255 - v) * t);
  return "#" + [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => mix(v).toString(16).padStart(2, "0")).join("");
}
// o tema do MaiSim (<html data-tema>, posto pelo index.html antes de pintar): as cores do que é desenhado no canvas (eixos,
// grade, espectro, faixa de medição, acionamentos, PNG); as da página estão no CSS
const COR_TEMA = {
  claro: { eixo: "#3d4550", grade: "rgba(0,0,0,.07)", texto: "#5b6470", textoForte: "#3d4550", textoFraco: "#8a939d", gradeForte: "#dde2e8",
    gradeFraca: "#eef1f4", base: "#9aa3ad", faixa: "rgba(31, 78, 121, 0.09)", faixaBorda: "rgba(31, 78, 121, 0.75)",
    acA: "rgba(217,119,6,.85)", acAtxt: "#92400e", acB: "rgba(55,65,81,.7)", acBtxt: "#374151", fundo: "#fff", titulo: "#1b1f24", soma: "#111827", media: "#7c3aed",
    pot: ["#c2410c", "#0f766e", "#a21caf", "#4d7c0f", "#1d4ed8"] },
  escuro: { eixo: "#aab3bf", grade: "rgba(255,255,255,.08)", texto: "#9aa3ae", textoForte: "#cbd5e1", textoFraco: "#6b7480", gradeForte: "#2f3540",
    gradeFraca: "#232831", base: "#5b6470", faixa: "rgba(139, 92, 246, 0.14)", faixaBorda: "rgba(167, 139, 250, 0.85)",
    acA: "rgba(251,146,60,.9)", acAtxt: "#fdba74", acB: "rgba(203,213,225,.7)", acBtxt: "#cbd5e1", fundo: "#171a21", titulo: "#e6e8ec", soma: "#f3f4f6", media: "#c4b5fd",
    pot: ["#fb923c", "#2dd4bf", "#e879f9", "#a3e635", "#93c5fd"] } };
const temaAtual = () => (document.documentElement.dataset.tema === "escuro" ? "escuro" : "claro");
const cores = () => COR_TEMA[temaAtual()];
const LIMITE_FINO_MS = 40;
// o layout é por circuito (Marcelo, 23/10): cada circuito com os seus painéis e seções, editáveis como sempre e guardados
// no navegador com o nome dele; um circuito sem layout começa no automático (os sinais da rodada); sem rodada, nada. O de
// antes era um só para tudo (v3, com o MMC da tese como padrão): na 1ª rodada de um circuito, os painéis dele com sinais
// desta rodada viram o layout do circuito
// A chave é o caminho do circuito (v5; dois circuitos de mesmo nome — o exemplo e a cópia dele — não dividem o layout), ou,
// num circuito novo, o momento em que foi criado: a rodada traz no meta (chave_layout) a mesma que a página do simu usa.
// As de antes: v4 pelo nome do circuito (vira a v5 na 1ª vez) e v3, uma só para tudo
const CHAVE_LAYOUT_ANTIGA = "maisim-scope-layout-v3";
const circuitoDe = (F) => { const m = (F && F.meta) || {}, mod = String(m.modelo || "");
  return mod ? mod.split("/").pop().replace(/\.ipes$/, "") : String(m.planta || ""); };
// o nome do circuito para MOSTRAR: um circuito novo grava no meta a marca "novo (sem arquivo)" (o servidor e as chaves a comparam
// assim): na tela, no idioma de agora
const MARCA_NOVO = "novo (sem arquivo)";   // i18n-ok (marcador do meta)
const ehNovo = (F) => { const c = circuitoDe(F); return c === MARCA_NOVO || /^novo:/.test(c); };
const nomeCircuito = (F) => ehNovo(F) ? tr("scope.circuito_novo") : circuitoDe(F);
// a rodada de um script tem o layout dela (um script pode gravar várias rodadas, cada uma com os seus sinais e painéis)
const donoLayout = (F) => { const m = (F && F.meta) || {}, c = String(m.chave_layout || m.modelo || m.planta || "");
  return c && m.planta === "maisim-script" && m.rotulo ? `${c}#${m.rotulo}` : c; };
const chaveLayout = () => { const c = donoLayout(A); return c ? `maisim-scope-layout-v5:${c}` : ""; };
const chaveV4 = () => { const m = (A && A.meta) || {}, c = circuitoDe(A);   // um circuito novo (sem arquivo) não herda o de outro
  return c && m.planta !== "maisim-script" && !/^novo[: ]/.test(String(m.chave_layout || m.modelo || "")) ? `maisim-scope-layout-v4:${c}` : ""; };
// o layout deste circuito mudou noutra página (o simu, ao escolher a seção e o painel de um sinal; outra janela do scope): remonta
window.addEventListener("storage", (e) => { if (e.key && e.key === chaveLayout()) montaTudo(); });
// medidas no Gecko a cada passo fino. EA … ECA: tensão PWM do conversor calculada das tensões medidas nas pontas das
// cadeias de SMs, e_k = (v_kp + v_kn − V_dc)/2 e e_ab = e_a − e_b. VAB … VCA: tensão nos terminais (depois dos indutores
// de braço), das rodadas gravadas antes de 17/10 11:47
// Os nomes no dicionário (scope.cat.fino_EAB…); os E* já dizem "medida" no nome, os outros ganham o "medida" no rótulo
const MEDIDOS = ["EAB", "EBC", "ECA", "EA", "EB", "EC", "IA", "IB", "IC", "VDC", "VAB", "VBC", "VCA"];
const MEDIDOS_JA = new Set(["EAB", "EBC", "ECA", "EA", "EB", "EC"]);

let modo = "vivo", A = null, B = null;
let itens = [];                   // painéis e títulos de seção, na ordem
let fixar = false, pausado = false;
// o Pausar num Run: a tela fica com os dados dela (o zoom, o Medir e os cursores continuam a ter o que ler, por quanto tempo a
// pessoa olhar) e os que chegam esperam aqui, {dados, reduzida, bancada}, até ela desmarcar
let guardado = null;
let xFaixa = null;                // tempo [min, max] em ms dos painéis ligados; null = tudo
let larguraPadrao = 2;            // painéis por linha de um painel novo (e o "Por linha" de todos)
let indice = { aberto: false, unica: false, secao: -1 };   // índice ao lado; secao = ordem da seção mostrada (−1: antes da 1ª)
let sincronizando = false;
let seq = 0;
const $ = (id) => document.getElementById(id);
const paineis = () => itens.filter((x) => x.tipo === "painel");

// ---------------------------------------------------------------- dados
const meta = () => (A && A.meta) || {};
const nSM = () => meta().n_braco || 3;
const nFino = () => meta().n_fino || 20;
const dtFino = () => meta().dt || 1e-6;
const popc = (x) => { let c = 0; x = x | 0; while (x) { x &= x - 1; c++; } return c; };
function nJanelas() {
  let W = A && A.dados.t ? A.dados.t.length : 0;
  if (B && B.dados.t) W = Math.min(W, B.dados.t.length);
  return W;
}
function limpaCaches(F) { if (F) { F.cache = {}; F.cacheFino = {}; } }
// A e B com instantes diferentes (outro intervalo de amostragem — o tempo final ÷ as amostras guardadas — ou outro começo):
// cada uma é desenhada nos SEUS instantes, numa escala de tempo comum (a união dos instantes; spanGaps liga os pontos de
// cada uma), sem inventar valor entre amostras. Achado de Marcelo (19/10): o Comparar casava a amostra k da B com a k da A
// — uma rodada de 200 µs contra uma de 100 µs aparecia no dobro da velocidade, sem aviso
let uniao = null;
const intervalo = (F) => (F && F.meta && F.meta.Ts) || (F && F.dados.t && F.dados.t.length > 1 ? F.dados.t[1] - F.dados.t[0] : 0);
function preparaGrade() {
  uniao = null;
  if (!A || !B || !A.dados.t || !B.dados.t) return;
  const ta = A.dados.t, tb = B.dados.t, n = Math.min(ta.length, tb.length);
  let igual = true; for (let i = 0; i < n; i++) if (Math.abs(ta[i] - tb[i]) > 1e-12) { igual = false; break; }
  if (igual) return;                                   // os mesmos instantes: casar pela amostra está certo (o de sempre)
  const xs = [], iA = [], iB = []; let i = 0, j = 0;
  while (i < ta.length || j < tb.length) {
    const a = i < ta.length ? ta[i] : Infinity, b = j < tb.length ? tb[j] : Infinity;
    if (Math.abs(a - b) <= 1e-12) { xs.push(a); iA.push(i++); iB.push(j++); }
    else if (a < b) { xs.push(a); iA.push(i++); iB.push(-1); }
    else { xs.push(b); iA.push(-1); iB.push(j++); }
  }
  uniao = { x: Float64Array.from(xs, (t) => t * 1e3), iA: Int32Array.from(iA), iB: Int32Array.from(iB) };
}
const avisoGrade = () => (uniao ? " · " + tr("scope.aviso_grade", { a: fmtDt(intervalo(A)), b: fmtDt(intervalo(B)) }) : "") + avisoSolver();
// A e B com métodos de integração diferentes (o solverType do Gecko, no meta da rodada): a diferença entre as curvas pode
// ser do método (o trapézio oscila onde o Euler implícito amortece), não do circuito. Uma rodada do MaiSim de antes do campo
// não diz qual foi (rodou com o do arquivo, não necessariamente o Euler implícito): com a outra dizendo, o aviso diz "desconhecido"
const SOLVERS_SCOPE = ["backward-euler", "trapezoidal", "gear-shichman"];
const solverDe = (F) => (F && F.meta && SOLVERS_SCOPE.includes(F.meta.solver) ? F.meta.solver : null);
const doGecko = (F) => !!(F && F.meta && F.meta.planta === "gecko-maisim");
function avisoSolver() {
  const a = solverDe(A), b = solverDe(B);
  if (!a && !b) return "";
  if (!a || !b) return doGecko(A) && doGecko(B) ? " · " + tr("scope.aviso_solver_incerto", { a: a ? tr(`scope.solver.${a}`) : tr("scope.solver.desconhecido"),
                                                                                   b: b ? tr(`scope.solver.${b}`) : tr("scope.solver.desconhecido") }) : "";
  return a !== b ? " · " + tr("scope.aviso_solver", { a: tr(`scope.solver.${a}`), b: tr(`scope.solver.${b}`) }) : "";
}

// canal: "f" = tem resolução do passo fino (pulsos, tensões PWM reconstruídas, formas medidas no Gecko)
function tipo(canal) { return /^(s_|varm_|e_[abc]$|fino_)/.test(canal) ? "f" : "c"; }

// um sinal digital (só 0 e 1, com algum 1: o gate, a saída de um comparador ou de um bloco lógico) é desenhado em degrau, o
// valor mantido até a amostra seguinte — uma reta entre um 0 e um 1 inventaria uma rampa que o sinal não tem (Marcelo, 27/10)
function digital(F, canal) {
  const v = grossa(F, canal);
  if (!v) return false;
  let n = 0, um = false;
  for (let k = 0; k < v.length; k++) {
    const x = v[k];
    if (x !== x) continue;
    if (x !== 0 && x !== 1) return false;
    n++; if (x === 1) um = true;
  }
  return n >= 2 && um;
}
// um sinal digital que a amostragem não acompanha: muda de valor em mais de 40% das amostras (das últimas 4000), ou muda (3
// vezes ou mais) com a amostra mais longa que meio período da fonte de sinal mais rápida do circuito (meta.f_sinais, a
// portadora de um PWM): o gate de um PWM de 20 kHz amostrado a cada 100 µs (2 períodos) parece um sinal lento, com uma ou
// outra troca — pelas amostras não dá para ver o chaveamento perdido; pela portadora, sim
function chaveiaDemais(F, canal) {
  if (!digital(F, canal)) return false;
  const v = grossa(F, canal);
  let n = 0, trocas = 0, ant = null;
  for (let k = Math.max(0, v.length - 4000); k < v.length; k++) {
    const x = v[k];
    if (x !== x) continue;
    if (ant !== null) { n++; if (x !== ant) trocas++; }
    ant = x;
  }
  const f = F.meta && F.meta.f_sinais;
  return (n >= 20 && trocas > 0.4 * n) || (!!f && trocas >= 3 && intervalo(F) * f > 0.5);
}
// o aviso discreto, embaixo do gráfico, quando algum sinal do painel chaveia mais rápido que a amostragem
function avisaAmostragem(p) {
  if (!p.el) return;
  let el = p.el.querySelector(".aviso-amostra");
  // cada rodada à vista (a A e, comparando, a B) com o próprio intervalo: a B mal amostrada também avisa (Codex, #162)
  const linhas = (p.xy ? [] : [["A", A], ["B", B]]).filter(([, F]) => F).map(([nome, F]) => {
    const lista = p.sinais.filter((c) => chaveiaDemais(F, c));
    return lista.length ? (B ? `${nome}: ` : "") + tr("scope.p.aviso_chaveia", { dt: fmtDt(intervalo(F)), sinais: lista.map(rotulo).join(", ") }) : "";
  }).filter(Boolean);
  if (!linhas.length) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement("div"); el.className = "aviso-amostra"; p.area.after(el); }
  el.textContent = linhas.join(" · ");
}

// valor por janela de controle (média na janela para os canais finos)
function grossa(F, canal) {
  if (!F) return null;
  F.cache = F.cache || {};
  if (canal in F.cache) return F.cache[canal];
  const d = F.dados; const nf = nFino();
  let r = null;
  if (d[canal] && !canal.startsWith("fino_")) r = d[canal];
  else if (canal.startsWith("fino_")) {
    const v = d[canal];
    if (v) { const W = Math.floor(v.length / nf); r = new Float64Array(W);
      for (let w = 0; w < W; w++) { let s = 0, c = 0; for (let i = 0; i < nf; i++) { const x = v[w * nf + i]; if (x != null && x === x) { s += x; c++; } } r[w] = c ? s / c : NaN; } }
  } else if (/^(s_|sig_)/.test(canal)) {
    const [, b, j] = canal.split("_");
    const p = d[`pwm_${b}_${j}`], n = d[`pwmn_${b}_${j}`];
    if (p) { r = new Float64Array(p.length); for (let w = 0; w < p.length; w++) r[w] = (popc(p[w]) - (n ? popc(n[w]) : 0)) / nf; }
  } else if (canal.startsWith("varm_")) {
    const b = canal.slice(5); const vc = [], sg = [];
    for (let j = 1; j <= nSM(); j++) { vc.push(d[`vc_${b}_${j}`]); sg.push(grossa(F, `sig_${b}_${j}`)); }
    if (sg.every(Boolean) && vc.every(Boolean)) {
      const W = sg[0].length; r = new Float64Array(W);
      for (let w = 0; w < W; w++) { let v = 0; for (let j = 0; j < sg.length; j++) v += sg[j][w] * vc[j][w]; r[w] = v; }
    }
  } else if (/^e_[abc]$/.test(canal)) {
    const k = canal[2]; const vu = grossa(F, `varm_${k}u`), vl = grossa(F, `varm_${k}l`);
    if (vu && vl) { r = new Float64Array(vu.length); for (let w = 0; w < vu.length; w++) r[w] = 0.5 * (vl[w] - vu[w]); }
  }
  F.cache[canal] = r;
  return r;
}

// série no passo fino para as janelas w0 … w1 (vetor de (w1 − w0 + 1)·nf amostras); laços só com números
function fina(F, canal, w0, w1, semCache) {
  F.cacheFino = F.cacheFino || {};
  const chave = `${canal}|${w0}|${w1}`;
  if (!semCache && F.cacheFino[chave]) return F.cacheFino[chave];
  const d = F.dados, nf = nFino(), len = (w1 - w0 + 1) * nf;
  const y = new Float64Array(len).fill(NaN);
  if (canal.startsWith("s_")) {
    const [, b, j] = canal.split("_");
    const p = d[`pwm_${b}_${j}`], n = d[`pwmn_${b}_${j}`];
    if (p) for (let w = w0, k = 0; w <= w1; w++) { const mp = p[w] | 0, mn = n ? n[w] | 0 : 0;
      for (let i = 0; i < nf; i++, k++) y[k] = ((mp >> i) & 1) - ((mn >> i) & 1); }
  } else if (canal.startsWith("varm_")) {
    const b = canal.slice(5); y.fill(0);
    for (let j = 1; j <= nSM(); j++) {
      const s = fina(F, `s_${b}_${j}`, w0, w1, semCache), vc = d[`vc_${b}_${j}`];
      if (!vc) continue;
      for (let w = w0, k = 0; w <= w1; w++) { const v = vc[w]; for (let i = 0; i < nf; i++, k++) y[k] += s[k] * v; }
    }
  } else if (/^e_[abc]$/.test(canal)) {
    const k0 = canal[2]; const vu = fina(F, `varm_${k0}u`, w0, w1, semCache), vl = fina(F, `varm_${k0}l`, w0, w1, semCache);
    for (let k = 0; k < len; k++) y[k] = 0.5 * (vl[k] - vu[k]);
  } else if (canal.startsWith("fino_")) {
    const v = d[canal];
    if (v) for (let k = 0, idx = w0 * nf; k < len; k++, idx++) { const x = v[idx]; y[k] = x == null ? NaN : x; }
  } else {
    const g = grossa(F, canal);
    if (g) for (let w = w0, k = 0; w <= w1; w++) { const v = w < g.length ? g[w] : NaN; for (let i = 0; i < nf; i++, k++) y[k] = v; }
  }
  if (!semCache) F.cacheFino[chave] = y;
  return y;
}

function catalogo() {
  const F = A; const lst = [];
  if (!F) return lst;
  // id: o grupo para o código (o nome do grupo é texto, muda com o idioma); braco: o nome do braço, para o rótulo
  const add = (grupo, canal, rotulo, id, braco) => { if (grossa(F, canal)) lst.push({ grupo, canal, rotulo, tipo: tipo(canal), id, braco }); };
  const gCC = tr("scope.cat.g_cc"), gPot = tr("scope.cat.g_potencia"), gRede = tr("scope.cat.g_rede");
  add(gCC, "vdc", "V_dc (V)"); add(gCC, "idc", tr("scope.cat.idc"));
  add(gPot, "P_ref", "P* (W)"); add(gPot, "Q_ref", "Q* (var)");
  for (const k of "abc") { add(gRede, `i${k}`, `i_${k} (A)`); add(gRede, `i${k}_ref`, tr("scope.cat.i_ref", { k })); add(gRede, `v${k}`, tr("scope.cat.v_rede", { k })); }
  for (const n of MEDIDOS) add(tr("scope.cat.g_medidas"), `fino_${n}`, tr(`scope.cat.fino_${n}`), "medidas");
  for (const k of "abc") add(tr("scope.cat.g_pwm"), `e_${k}`, tr("scope.cat.e_perna", { k }));
  for (const b of BRACOS) {
    const g = tr("scope.cat.g_braco", { nome: NOME(b) }), ab = (grupo, canal, rotulo) => add(grupo, canal, rotulo, "braco", NOME(b));
    ab(g, `iarm_${b}`, tr("scope.cat.iarm")); ab(g, `iarm_hat_${b}`, tr("scope.cat.iarm_hat"));
    ab(g, `iarm_ref_${b}`, tr("scope.cat.iarm_ref")); ab(g, `nhat_${b}`, "N̂");
    ab(g, `varm_${b}`, tr("scope.cat.varm"));
    for (let j = 1; j <= nSM(); j++) { ab(g, `vc_${b}_${j}`, `v_c SM${j} (V)`); ab(g, `s_${b}_${j}`, tr("scope.cat.pulso", { j })); ab(g, `sig_${b}_${j}`, tr("scope.cat.sig", { j })); }
  }
  // qualquer outro canal da rodada (ex.: rodadas do /maisim/simu, com os nomes dos rótulos dos medidores)
  const conhecidos = new Set(lst.map((c) => c.canal));
  for (const k of Object.keys(F.dados).sort()) {
    if (k === "t" || conhecidos.has(k) || /^(pwm_|pwmn_|fino_)/.test(k)) continue;
    add(tr("scope.cat.g_rodada"), k, k, "rodada");
  }
  return lst;
}
function rotulo(canal) {
  const c = catalogo().find((x) => x.canal === canal);
  if (!c) return canal;
  if (c.id === "braco") return `${c.braco}: ${c.rotulo}`;
  if (c.id === "medidas") return MEDIDOS_JA.has(c.canal.slice(5)) ? c.rotulo : tr("scope.cat.medida", { rot: c.rotulo });
  return c.rotulo;
}

// ---------------------------------------------------------------- notação matemática (Marcelo, 23/10: "fontes do LaTeX")
// v_o → v itálico com o "o" subscrito, i_L → i com "L", i_Lf_a → i com "Lf,a": na legenda, no título do painel e no PNG.
// A letra do símbolo (uma só) em itálico, como no LaTeX; o subscrito em pé. Sempre assim (Marcelo, 23/10: "sempre marcada,
// mais bonito, mais simples")
const RE_MAT = /(^|[^\p{L}\p{N}_])([A-Za-z]{1,4})_([A-Za-z0-9]+(?:_[A-Za-z0-9]+)*)(?![\p{L}\p{N}_])/gu;   // palavras inteiras (saída_x não)
function partesMat(texto) {                            // [{txt}] ou [{base, sub}] na ordem do texto
  const s = String(texto), out = []; let i = 0, m; RE_MAT.lastIndex = 0;
  while ((m = RE_MAT.exec(s))) {
    const ini = m.index + m[1].length;
    if (ini > i) out.push({ txt: s.slice(i, ini) });
    out.push({ base: m[2], sub: m[3].split("_").join(",") }); i = RE_MAT.lastIndex;
  }
  if (i < s.length) out.push({ txt: s.slice(i) });
  return out;
}
const htmlMat = (texto) => partesMat(texto).map((x) => x.txt != null ? escH(x.txt)
  : `<span class="mat"><span class="${x.base.length === 1 ? "mb" : "mr"}">${escH(x.base)}</span><sub>${escH(x.sub)}</sub></span>`).join("");
// no canvas (o PNG): o mesmo, com a fonte do LaTeX (KaTeX) nos nomes com subscrito
function larguraMat(g, texto, px) {                      // a largura do que o textoMat escreve
  const m = { font: "", fillText() {}, measureText: (t) => { g.font = m.font; return g.measureText(t); } }; return textoMat(m, texto, 0, 0, px);
}
function textoMat(g, texto, x, y, px, peso = "") {      // devolve onde o texto acaba (x)
  const fam = "system-ui, sans-serif", mat = "KaTeX_Main, 'Latin Modern Roman', 'Times New Roman', serif";
  for (const q of partesMat(texto)) {
    if (q.txt != null) { g.font = `${peso} ${px}px ${fam}`; g.fillText(q.txt, x, y); x += g.measureText(q.txt).width; continue; }
    g.font = q.base.length === 1 ? `italic ${px * 1.15}px KaTeX_Math, ${mat}` : `${px * 1.1}px ${mat}`; g.fillText(q.base, x, y); x += g.measureText(q.base).width + px * 0.05;
    g.font = `${px * 0.8}px ${mat}`; g.fillText(q.sub, x, y + px * 0.3); x += g.measureText(q.sub).width;
  }
  return x;
}
// as perdas que a rodada grava pela média do intervalo entre amostras (meta.media_intervalo, do /maisim/simu): a nota na legenda
const emMedia = (se) => !se.soma && !se.pot && !!(se.F && se.F.meta && (se.F.meta.media_intervalo || []).includes(se.canal));
function legendaMat(p) {                               // os nomes da legenda do uPlot (a 1ª série é o tempo)
  if (!p.u) return;
  p.u.root.querySelectorAll(".u-legend .u-series").forEach((lin, k) => { const l = lin.querySelector(".u-label"), se = p.series[k - 1];
    if (!l || !se) return;
    const med = emMedia(se);
    l.innerHTML = htmlMat(se.rot) + (med ? ` <span class="nota-media">${escH(tr("scope.media_intervalo"))}</span>` : "");
    if (med) l.title = tr("scope.t_media_intervalo"); else l.removeAttribute("title"); });
}
function tituloMat(p) { const t = p.el && p.el.querySelector(".titulo-mat"); if (t) t.innerHTML = htmlMat(p.titulo); }

// ---------------------------------------------------------------- potência (Marcelo, 24/10: "medição de potência no Medir")
// os pares tensão/corrente do painel pelos nomes: v_X (ou V_X, u_X, vX) com i_X (ou I_X, iX) de mesmo sufixo (v_R1 ↔ i_R1,
// v_o ↔ i_o, Va ↔ ia); nenhum casado, mas há tensão e corrente: a 1ª de cada. Os escolhidos à mão ficam no med do layout
// (pot.pares; null = os automáticos)
const RE_V = /^[vVu]_?([A-Za-z0-9].*)$/, RE_I = /^[iI]_?([A-Za-z0-9].*)$/;
const sufixo = (c, re) => { const m = String(c).replace(/^fino_/, "").match(re); return m ? m[1] : null; };   // fino_VDC: V, "DC"
const normSuf = (s) => String(s).toLowerCase().replace(/_/g, "");
function paresAuto(sinais) {
  const vs = sinais.filter((c) => sufixo(c, RE_V) != null), is = sinais.filter((c) => sufixo(c, RE_I) != null), usados = new Set(), out = [];
  for (const v of vs) {
    const i = is.find((c) => !usados.has(c) && normSuf(sufixo(c, RE_I)) === normSuf(sufixo(v, RE_V)));
    if (i) { usados.add(i); out.push({ v, i }); }
  }
  if (!out.length && vs.length && is.length) out.push({ v: vs[0], i: is[0] });
  return out;
}
const sinaisPot = (p) => (p.sinais || []).filter((c) => grossa(A, c) || (B && grossa(B, c)));   // os que alguma rodada tem
// os escolhidos à mão que o painel ainda tem; nenhum deles (os sinais do painel mudaram): os automáticos de novo
function paresDe(p) {
  const ss = sinaisPot(p), pr = p.med && p.med.pot && p.med.pot.pares;
  const ok = Array.isArray(pr) ? pr.filter((x) => ss.includes(x.v) && ss.includes(x.i)) : [];
  return Array.isArray(pr) && (ok.length || !pr.length) ? ok : paresAuto(ss);
}
// o nome da curva: p com o sufixo do par (p_a; v_o com i_L: p_o_L, na notação p com "o,L"); repetido ou sem sufixo, o número
function nomesPot(pares) {
  const limpa = (s) => String(s || "").replace(/[^A-Za-z0-9_]+/g, "").replace(/_+/g, "_").replace(/^_|_$/g, "");
  const usados = new Set();
  return pares.map((par, k) => {
    const sv = limpa(sufixo(par.v, RE_V)), si = limpa(sufixo(par.i, RE_I));
    let n = `p_${(sv && si && normSuf(sv) !== normSuf(si) ? `${sv}_${si}` : sv || si) || k + 1}`;
    if (usados.has(n)) n = `${n}_${k + 1}`;
    usados.add(n); return n;
  });
}
const corPot = (k) => { const l = cores().pot; return l[k % l.length]; };
// p = v·i por janela de controle (o desenho sem o zoom fino, o Comparar com instantes diferentes): com um canal do passo
// fino, a média na janela do PRODUTO no passo fino, como o grossa() faz com cada canal — não o produto das médias, que
// perde a ondulação de chaveamento correlacionada de v e i (o Codex, no #68: a curva discordava do P da tabela e mudava
// com o zoom). Por blocos de 1024 janelas, sem guardar o passo fino da gravação inteira
function grossaPot(F, cv, ci) {
  const gv = grossa(F, cv), gi = grossa(F, ci); if (!gv || !gi) return null;
  const ch = `pot|${cv}|${ci}`; if (ch in F.cache) return F.cache[ch];
  const W = Math.min(gv.length, gi.length), r = new Float64Array(W);
  if (tipo(cv) !== "f" && tipo(ci) !== "f") for (let w = 0; w < W; w++) { const a = gv[w], b = gi[w]; r[w] = a == null || b == null ? NaN : a * b; }
  else {
    const nf = nFino();
    for (let w0 = 0; w0 < W; w0 += 1024) {
      const w1 = Math.min(W, w0 + 1024) - 1, fv = fina(F, cv, w0, w1, true), fi = fina(F, ci, w0, w1, true);
      for (let w = w0, k = 0; w <= w1; w++) { let sm = 0, c = 0;
        for (let j = 0; j < nf; j++, k++) { const x = fv[k] * fi[k]; if (x === x) { sm += x; c++; } }
        r[w] = c ? sm / c : NaN; }
    }
  }
  F.cache[ch] = r;
  return r;
}

// ---------------------------------------------------------------- dados de um painel
function seriesDe(p) {
  const out = []; let kp = 0;
  p.sinais.forEach((canal, idx) => {
    const desloc = canal.startsWith("s_") ? 1.3 * kp++ : 0;     // pulsos empilhados, como num analisador lógico
    const ganho = (p.ganhos && p.ganhos[canal]) || 1;            // só no desenho; o cursor mostra o valor real
    const rot = rotulo(canal) + (ganho !== 1 ? ` ×${ganho}` : "") + (desloc ? ` (+${desloc.toFixed(1)})` : "");
    const cor = corDoSinal(canal, idx), w = espessuraDoSinal(canal);
    const traco = TRACOS[tracoDoSinal(canal)];             // B (Comparar) tracejada; só com a A tracejada, B pontilhada
    if (grossa(A, canal)) out.push({ F: A, canal, rot: B ? `${rot} · A` : rot, cor, largura: w, dash: traco || undefined, desloc, ganho, degrau: tipo(canal) === "f" || digital(A, canal) });
    if (B && grossa(B, canal)) out.push({ F: B, canal, rot: `${rot} · B`, cor: corClara(cor), dash: tracoDoSinal(canal) === "tracejada" ? TRACOS.pontilhada : [6, 4], largura: w * 0.92, desloc, ganho, degrau: tipo(canal) === "f" || digital(B, canal) });
  });
  // com o Medir aberto, a curva Σ(t): a soma ponto a ponto dos sinais que estão no Σ da tabela (os mesmos: um clique no
  // nome tira/põe), com os valores reais; o valor no cursor vai para a legenda (Marcelo, 20/10: "a soma tem que ser dos
  // pontos no gráfico também: va(t) + vb(t) + vc(t) = 0"); clicar no Σ da legenda esconde a curva (e a escala volta)
  if (p.med && p.med.aberto) for (const F of B ? [A, B] : [A]) {
    const partes = out.filter((se) => se.F === F && !p.espFora.has(`${se.canal}|${F === A ? "A" : "B"}`)).map((se) => se.canal);
    if (partes.length < 2) continue;
    const suf = B ? (F === A ? " · A" : " · B") : "", comb = p.med.comb || "nenhum";
    for (const [k, rot, div] of [["soma", "Σ", 1], ["media", "x̄", partes.length]])
      if (comb === k || comb === "ambos")
        out.push({ F, soma: partes, comb: k, div, canal: rot, rot: rot + suf, cor: cores()[k], dash: F === B ? [6, 4] : undefined, largura: 2.4,
                   desloc: 0, ganho: 1, degrau: partes.every((c) => tipo(c) === "f") });
  }
  // com a Potência ligada, p(t) = v(t)·i(t) de cada par, com os valores reais (sem o ×k), no eixo dela (à direita, em W); clicar
  // no nome na legenda esconde a curva (e a escala volta)
  if (p.med && p.med.aberto && p.med.pot.on) {
    const pares = paresDe(p), nomes = nomesPot(pares);
    pares.forEach((par, k) => { for (const F of B ? [A, B] : [A]) if (grossa(F, par.v) && grossa(F, par.i))
      out.push({ F, pot: [par.v, par.i], canal: nomes[k], rot: nomes[k] + (B ? (F === A ? " · A" : " · B") : ""), cor: corPot(k), dash: F === B ? [6, 4] : undefined,
                 largura: 2, desloc: 0, ganho: 1, degrau: tipo(par.v) === "f" && tipo(par.i) === "f" }); });
  }
  return out;
}
const chaveSe = (se) => `${se.canal}|${se.F === A ? "A" : "B"}`;      // o sinal na tabela, no espectro e no Σ
const seriesMed = (p) => (p.series || []).filter((se) => !se.soma && !se.pot);   // as da tabela da medição (sem as curvas Σ e p)
const assinaturaComb = (ss) => JSON.stringify((ss || []).filter((se) => se.soma || se.pot).map((se) => [se.comb || se.canal, se.F === A, se.soma || se.pot]));
const ocultaDe = (se) => (se.soma ? se.comb : `pot:${se.canal}`);      // a chave da curva Σ / x̄ / p escondida na legenda (med.oculta)
// a escala de uma série: as curvas p(t) no eixo da potência ("p", à direita, em W); o resto no da esquerda ("y")
const escalaDe = (se) => (se && se.pot ? "p" : "y");
const temPot = (p) => (p.series || []).some((se) => se.pot);
// x̄: a soma dividida pelo número de parcelas (e a escala do resíduo numérico também)
const divide = (se, y) => { if (!(se.div > 1)) return y; se.escala /= se.div; for (let k = 0; k < y.length; k++) if (y[k] != null) y[k] /= se.div; return y; };
// faixa de tempo de um painel: a comum (painel ligado) ou a própria (painel solto); null = tudo
const faixaX = (p) => { const f = (p.solto ? p.xZoom : xFaixa) || null; return f && f.fim ? noFim(f) : f; };   // f.fim: a escala do Run
function modoFino(p) { const f = faixaX(p); return !uniao && p.sinais.some((c) => tipo(c) === "f") && f && (f[1] - f[0]) <= LIMITE_FINO_MS; }

function dadosPainel(p, semFino) {                        // semFino: as amostras da rodada, sem abrir o passo fino
  if (uniao) {                                          // instantes diferentes: cada série nos seus (null nos da outra)
    const n = uniao.x.length;
    return [uniao.x].concat(p.series.map((se) => {
      const idx = se.F === B ? uniao.iB : uniao.iA, y = new Array(n).fill(null);
      if (se.soma) {                                    // Σ: só onde todas as parcelas têm valor
        const gs = se.soma.map((c) => grossa(se.F, c));
        se.escala = gs.reduce((a, g) => a + (g ? g.reduce((m, q) => (q == null || q !== q ? m : Math.max(m, Math.abs(q))), 0) : 0), 0);
        for (let k = 0; k < n; k++) { const w = idx[k]; if (w < 0) continue; let v = 0;
          for (const g of gs) { const q = g && w < g.length ? g[w] : null; if (q == null || q !== q) { v = null; break; } v += q; } y[k] = v; }
        return divide(se, y);
      }
      if (se.pot) {                                     // p = v·i (a média do produto na janela): só onde há valor
        const g = grossaPot(se.F, se.pot[0], se.pot[1]);
        if (g) for (let k = 0; k < n; k++) { const w = idx[k]; if (w >= 0 && w < g.length && g[w] === g[w]) y[k] = g[w]; }
        return y;
      }
      const g = grossa(se.F, se.canal);
      if (g) for (let k = 0; k < n; k++) { const w = idx[k]; if (w >= 0 && w < g.length && g[w] != null && g[w] === g[w]) y[k] = g[w] * se.ganho + se.desloc; }
      return y;
    }));
  }
  const W = nJanelas(); const t = A.dados.t;
  if (semFino || !modoFino(p)) {
    const x = new Float64Array(W);
    for (let w = 0; w < W; w++) x[w] = t[w] * 1e3;
    return [x].concat(p.series.map((se) => {
      if (se.soma) {
        const y = new Float64Array(W); se.escala = 0;
        for (const c of se.soma) { const g = grossa(se.F, c); let e = 0;
          for (let w = 0; w < W; w++) { const v = g && w < g.length ? g[w] : null; y[w] += v == null ? NaN : v; if (v != null && v === v) e = Math.max(e, Math.abs(v)); }
          se.escala += e; }
        return divide(se, y);
      }
      if (se.pot) {
        const g = grossaPot(se.F, se.pot[0], se.pot[1]), y = new Float64Array(W).fill(NaN);
        if (g) y.set(g.subarray(0, Math.min(W, g.length)));
        return y;
      }
      const g = grossa(se.F, se.canal); const y = new Float64Array(W).fill(NaN);
      if (g) for (let w = 0; w < Math.min(W, g.length); w++) { const v = g[w]; y[w] = v == null ? NaN : v * se.ganho + se.desloc; }
      return y;
    }));
  }
  const nf = nFino(), dt = dtFino(), Ts = meta().Ts || nf * dt, fx = faixaX(p);
  const w0 = Math.max(0, Math.floor(fx[0] / (Ts * 1e3)) - 1), w1 = Math.min(W - 1, Math.ceil(fx[1] / (Ts * 1e3)) + 1);
  if (w1 < w0) return [new Float64Array(0)].concat(p.series.map(() => new Float64Array(0)));
  const len = (w1 - w0 + 1) * nf;
  const x = new Float64Array(len);
  for (let w = w0, k = 0; w <= w1; w++) for (let i = 0; i < nf; i++, k++) x[k] = (t[w] + i * dt) * 1e3;
  return [x].concat(p.series.map((se) => {
    if (se.soma) { const y = new Float64Array(len); se.escala = 0;
      for (const c of se.soma) { const f = fina(se.F, c, w0, w1); let e = 0; for (let k = 0; k < len; k++) { y[k] += f[k]; if (f[k] === f[k]) e = Math.max(e, Math.abs(f[k])); } se.escala += e; }
      return divide(se, y); }
    if (se.pot) { const fv = fina(se.F, se.pot[0], w0, w1), fi = fina(se.F, se.pot[1], w0, w1), y = new Float64Array(len);
      for (let k = 0; k < len; k++) y[k] = fv[k] * fi[k];
      return y; }
    const f = fina(se.F, se.canal, w0, w1);
    if (!se.desloc && se.ganho === 1) return f;
    const y = new Float64Array(len); for (let k = 0; k < len; k++) y[k] = f[k] * se.ganho + se.desloc; return y;
  }));
}

// ---------------------------------------------------------------- escalas
// um trecho parado (o sinal não muda à vista): a faixa vai do zero ao valor. Era o valor ± 1, e 0,47 mA (a corrente de um LED,
// Marcelo, 24/12) caíam em cima do zero, num eixo de −1 a 1. Os limites são do valor real: o ganho do painel (×100) não muda de caso
const ehTensao = (se) => /^[uv]|^(?!i).*_v/i.test(String((se.soma || [se.canal])[0]));   // v_o, VDC, u_c, Sub_1_v_o, fino_VDC
const ganhoDe = (se) => Math.abs((se && se.ganho) || 1), maiorDe = (q) => Math.max(Math.abs(q.min), Math.abs(q.max));
// parado: até 1e-9 do valor, o ruído numérico da simulação (abaixo de 1 µ, até 1/1000: o ruído pesa mais)
const PARADO = 1e-9, parada = (q) => q.max - q.min <= maiorDe(q) * (maiorDe(q) < 1e-6 * ganhoDe(q.se) ? 1e-3 : PARADO);
// a menor escala de um valor parado: 1 mV, 1 mW ou 10 µ (a corrente e o resto). A chave aberta deixa passar um pouco (5 nA, ou os
// 50 µV do nível baixo de um botão): encosta no zero, e não no alto do gráfico, como se estivesse ligada
const pisoDe = (se) => (se && (se.pot || ehTensao(se)) ? 1e-3 : 1e-5) * ganhoDe(se);
// a faixa do sinal na gravação inteira, no desenho e com o zero dele, pelas médias das janelas; pico: o maior valor, em módulo
function faixaToda(se) {
  const cs = se.pot || se.soma || [se.canal], C = (se.F.cache = se.F.cache || {}), ch = `toda|${se.pot ? "p" : "s"}|${cs.join("|")}`;
  if (!C[ch]) { const gs = se.pot ? [grossaPot(se.F, ...se.pot)] : cs.map((c) => grossa(se.F, c)); let lo = 0, hi = 0;
    if (gs.every(Boolean)) for (let w = 0; w < gs[0].length; w++) { let v = 0; for (const g of gs) v += g[w]; if (!isFinite(v)) continue; if (v < lo) lo = v; if (v > hi) hi = v; }
    C[ch] = [lo, hi]; }
  let [lo, hi] = C[ch];
  // em Run, a sessão toda, pela tendência (o mín e o máx de cada coluna): a janela só tem os últimos instantes, e a escala
  // mudaria sozinha quando os mA saíssem dela. Numa soma ou em v·i, só as colunas em que muda no máximo uma das partes: com duas
  // mudando, o produto dos máximos (a tensão e a corrente de uma chave em PWM) é um valor que o sinal nunca teve
  const T = tendenciaDe(se.F);
  if (T) { let q = C["T" + ch]; if (!q || q.T !== T) { q = C["T" + ch] = { T, lo: 0, hi: 0 };
      const junta = (a) => a.reduce((x, y) => (se.pot ? x * y : x + y)), de = (l, c, k) => ((T[l] && T[l][c]) || [])[k] || 0;
      for (let k = 0; k < T.t0.length; k++) { const a = cs.map((c) => de("min", c, k)), b = cs.map((c) => de("max", c, k));
        if (a.filter((v, n) => b[n] - v > 1e-5 * Math.max(Math.abs(v), Math.abs(b[n]))).length > 1) continue;
        const x = junta(a), y = junta(b); q.lo = Math.min(q.lo, x, y); q.hi = Math.max(q.hi, x, y); } }
    lo = Math.min(lo, q.lo); hi = Math.max(hi, q.hi); }
  const k = se.ganho / (se.div || 1), a = lo * k, b = hi * k;
  return { pico: Math.max(Math.abs(a), Math.abs(b)), min: Math.min(a, b) + se.desloc, max: Math.max(a, b) + se.desloc };
}
// o resíduo: a chave abriu, e à vista só há nA (ou µV) depois dos mA (ou dos volts). A escala continua a do sinal, com ele no zero;
// o cursor mostra o valor. Só o que é pequeno (até 10 vezes o piso) e bem menor que o maior valor do eixo na gravação, volts com
// volts e ampères com ampères: 1/1000, parado (menos de um pixel); 1/50 000, variando. 5 mA depois de um pico de 50 A têm a sua
// escala. null: não é o caso
function faixaDoResiduo(vistos) {
  const r = (q) => Math.max(Math.abs(q.min - q.se.desloc), Math.abs(q.max - q.se.desloc)), g = (q) => (ehTensao(q.se) ? 1 : 0);
  if (!vistos.every((q) => q.se && r(q) < 10 * pisoDe(q.se))) return null;
  const Ts = vistos.map((q) => faixaToda(q.se)), pico = [0, 0];
  vistos.forEach((q, i) => { pico[g(q)] = Math.max(pico[g(q)], Ts[i].pico); });
  if (!vistos.some((q, i) => Ts[i].pico >= pisoDe(q.se)) || !vistos.every((q) => r(q) <= pico[g(q)] * (parada(q) ? 1e-3 : 2e-5))) return null;
  return { min: Math.min(...Ts.map((T) => T.min)), max: Math.max(...Ts.map((T) => T.max)) };
}
// a faixa automática do que está à vista, com 5 % de folga: vistos = [{ se, min, max }], uma por sinal (null: nada)
function faixaAuto(vistos) {
  let lo = Math.min(...vistos.map((q) => q.min)), hi = Math.max(...vistos.map((q) => q.max));
  if (!isFinite(lo)) return null;
  const res = faixaDoResiduo(vistos), v = Math.max(Math.abs(lo), Math.abs(hi));
  if (res) { lo = res.min; hi = res.max; }
  else if (v && vistos.every((q) => parada(q) && maiorDe(q) < pisoDe(q.se))) {   // o piso é o dos que não são zero
    const piso = Math.max(...vistos.filter(maiorDe).map((q) => pisoDe(q.se))); lo = lo < 0 ? -piso : 0; hi = hi > 0 ? piso : 0; }
  else if (hi - lo <= PARADO * v) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  if (lo === hi) { lo -= 1; hi += 1; }               // sempre zero
  const m = 0.05 * (hi - lo);
  return { min: lo - m, max: hi + m };
}
// quais(s): as séries que entram (a 1ª é o tempo); sem ele, todas. O eixo da esquerda (v, i, Σ…) e o da potência (à direita)
// têm cada um a sua faixa. series: as do painel, na ordem dos dados
function faixaY(dados, x0, x1, vis, quais, series) {
  const x = dados[0], vistos = [];
  let k0 = 0; while (k0 < x.length && x[k0] < x0) k0++;
  for (let s = 1; s < dados.length; s++) {
    if (vis && vis[s] === false) continue;           // escondida na legenda
    if (quais && !quais(s)) continue;
    const y = dados[s]; let min = Infinity, max = -Infinity;
    for (let k = k0; k < x.length && x[k] <= x1; k++) { const v = y[k]; if (v < min) min = v; if (v > max) max = v; }
    if (!(min > max)) vistos.push({ se: series && series[s - 1], min, max });   // (min > max: nada dela à vista)
  }
  return faixaAuto(vistos);
}
function atualiza(p) {
  if (p.xy) return atualizaXY(p);
  if (mostOn(p)) return atualizaMost(p);
  if (rolOn(p)) return atualizaRol(p);
  if (gatOn(p)) return atualizaGat(p);
  if (!p.u) return;
  const dados = dadosPainel(p);
  const x = dados[0]; if (!x.length) return;
  const f = faixaX(p), tudo = p.xTudo; p.xTudo = false;
  const fx = f ? { min: f[0], max: f[1] } : (fixar && !tudo && !runVivo() && p.u.scales.x.min != null ? { min: p.u.scales.x.min, max: p.u.scales.x.max } : { min: x[0], max: x[x.length - 1] });
  // (o Run anda: com os eixos fixos, o tempo parado deixava o gráfico vazio na tela seguinte; a vertical é que fica)
  // vertical: o zoom Y deste painel; senão a escala fixa (Y fixo); senão automática na faixa de tempo visível. As curvas p(t)
  // da Potência têm o seu eixo (à direita, em W; Marcelo, 24/10: com v ~ 100 V e p ~ 1 kW, uma das duas ficava espremida):
  // fora da faixa do eixo da esquerda, com o seu zoom, o seu Y fixo e a sua escala automática
  const vis = p.u.series.map((q) => q.show), eP = (s) => !!(p.series[s - 1] && p.series[s - 1].pot);
  const fy = p.yZoom ? { min: p.yZoom[0], max: p.yZoom[1] } : p.yFixo ? { min: p.yFixo[0], max: p.yFixo[1] }
    : (fixar && p.u.scales.y.min != null ? { min: p.u.scales.y.min, max: p.u.scales.y.max }
      : faixaY(dados, fx.min, fx.max, vis, (s) => !eP(s), p.series) || faixaY(dados, fx.min, fx.max, vis, eP, p.series));   // só p(t) à vista: a esquerda segue a p (zoom e cursores têm escala)
  const sp = temPot(p) && p.u.scales.p;
  const fp = !sp ? null : p.pZoom ? { min: p.pZoom[0], max: p.pZoom[1] } : p.pFixo ? { min: p.pFixo[0], max: p.pFixo[1] }
    : (fixar && sp.min != null ? { min: sp.min, max: sp.max } : faixaY(dados, fx.min, fx.max, vis, eP, p.series));
  sincronizando = true;
  poeEixoT(p, fx.min, fx.max);
  medNosDados(p, fx);
  p.u.setData(dados, false);
  p.u.setScale("x", fx);
  if (!(p.avisoT > performance.now() - 1000)) { p.avisoT = performance.now(); avisaAmostragem(p); }   // ao vivo: no máximo 1 vez/s
  if (fy) p.u.setScale("y", fy);
  if (fp) p.u.setScale("p", fp);
  sincronizando = false;
  if (p.med && p.med.aberto && p.med.fourier) mede(p);   // o Fourier desligado não calcula (ao vivo, seria a cada quadro)
  if (p.med && p.med.aberto && p.med.pot.on) medePot(p);
}
// o t₀ do Medir e os cursores ficam no layout, em ms da rodada: os de um Run de uma hora (t₀ = 3.600.000) não têm o que medir na
// rodada seguinte, nem os de uma gravação num trecho longe do zero. Na primeira tela de cada rodada, o que ficou de fora volta
// para dentro (numa rodada andando, só o que veio de um Run: um t₀ mais à frente ainda vai chegar)
function medNosDados(p, fx) {
  const M = p.med, t = A && A.dados.t; if (!M || p.medNaRodada === A || gatOn(p) || !t || !t.length) return;
  p.medNaRodada = A;
  const C = M.cur, run = runVivo(), a = t[0] * 1e3, b = t[t.length - 1] * 1e3, folga = (intervalo(A) || 0) * 1e3;
  const andando = modo === "vivo" && !A.terminou, fora = (v) => v == null || v < a - folga || v > b + folga;
  if (!run && fora(M.t0) && (!andando || M.doRun)) M.t0 = Math.round(a * 1e3) / 1e3;
  const doRun = M.doRun;
  if (!run && !(pausado && ehBancada(A))) M.doRun = false;
  if (!C.on || C.a == null || C.b == null) return;
  if (run ? C.fim == null : C.fim != null || doRun || !andando) {
    if (fora(C.a) && fora(C.b)) { C.a = fx.min + (fx.max - fx.min) / 3; C.b = fx.min + 2 * (fx.max - fx.min) / 3; }
    C.fim = run ? fx.max : null;
  }
}
let quadroPendente = false;
const pendentes = new Set();
function agenda(lista) {                       // redesenha no próximo quadro (junta vários pedidos)
  for (const p of lista) pendentes.add(p);
  if (quadroPendente) return;
  quadroPendente = true;
  requestAnimationFrame(() => { quadroPendente = false; const ps = [...pendentes]; pendentes.clear(); for (const p of ps) atualiza(p); });
}
// zoom no tempo pedido no painel p: num painel ligado vale para todos os ligados; num painel solto, só para ele
function mudaX(p, faixa) {
  if (faixa && runVivo()) faixa = escalaRun(faixa[1] - faixa[0]);     // o Run: só a largura, terminando agora
  if (!faixa) for (const q of p.solto ? [p] : paineis().filter((x) => !x.solto)) q.xTudo = true;   // (com Fixar eixos, a tela parada ficava no trecho desenhado)
  if (p.solto) { p.xZoom = faixa; agenda([p]); return; }
  if (runVivo()) { poeEscala(faixa); return; }
  if (runNoAr()) lembraEscala();                          // com o Pausar: desmarcado, a largura deste trecho vira a escala
  trechoMao = true; xFaixa = faixa; agenda(paineis().filter((q) => !q.solto));
}
// ---------------------------------------------------------------- a escala de tempo do Run (Marcelo, 21/12: "no modo run
// não seria zoom, seria escala de tempo… num osciloscópio eu consigo ver alta frequência em modo run"). O Run anda (a tela é
// uma janela que termina agora, ~1 s simulado por segundo): um zoom num trecho fixo saía da tela em menos de um quadro e o
// gráfico ficava vazio; o Medir, com o t₀ fixo, dizia "sem amostras na janela". No Run (o Ao vivo de uma bancada, com a
// página andando), o zoom no tempo guarda só a largura, nos passos 1-2-5 de um osciloscópio, e mostra sempre o fim; o Medir
// pega os últimos n períodos; os cursores andam com o fim; com o Gatilho, a escala é a janela dele. Com o Pausar (o STOP de
// um osciloscópio) ou numa gravação, tudo volta a ser um trecho fixo, para olhar com calma
const runNoAr = () => modo === "vivo" && ehBancada(A) && !A.parado;                  // também com o Pausar marcado
const runVivo = () => modo === "vivo" && ehBancada(A) && !pausado && !A.parado;     // A.parado: o Run terminou (fechaRun)
const ESCALAS = [];                                       // ms: 1 µs … 50 s
for (let e = -3; e <= 4; e++) for (const m of [1, 2, 5]) ESCALAS.push(Number((m * 10 ** e).toPrecision(2)));
const fimTela = (F) => { const t = F && F.dados && F.dados.t; return t && t.length ? t[t.length - 1] * 1e3 : null; };   // ms
const larguraTela = () => { const t = A && A.dados && A.dados.t; return t && t.length > 1 ? (t[t.length - 1] - t[0]) * 1e3 : 0; };
const cabeEscala = (e, L) => e < L * (1 - 1e-6);           // menor que a tela (que, com 2 001 amostras de 10 µs, dá 19,999… ou 20,000…1 ms)
const escalaPerto = (w) => ESCALAS.reduce((m, e) => (Math.abs(Math.log(e / w)) < Math.abs(Math.log(m / w)) ? e : m), ESCALAS[0]);
const telaRedonda = () => { const L = larguraTela(), e = escalaPerto(L || 1); return Math.abs(e - L) < 0.011 * L ? e : +L.toPrecision(6); };   // "toda a tela": 20 ms, com 2 000 ou 2 001 amostras de 10 µs
function escalaVizinha(w, dir) {                          // a próxima escala (dir +1, mais larga) ou a anterior (−1)
  const i = ESCALAS.indexOf(escalaPerto(w));
  return ESCALAS[Math.max(0, Math.min(ESCALAS.length - 1, i + dir))];
}
function escalaRun(w) {                                   // a largura w (ms) na escala 1-2-5 mais perto, terminando agora; a tela toda: null
  const L = larguraTela(), dt = (intervalo(A) || 0) * 1e3;
  let e = escalaPerto(Math.abs(w) || 1);
  if (dt && e < 2 * dt * (1 - 1e-6)) e = ESCALAS.find((x) => x >= 2 * dt * (1 - 1e-6)) || e;   // menos de duas amostras: nada a desenhar
  if (L && !cabeEscala(e, L)) return null;
  const fim = fimTela(A) || 0, f = [fim - e, fim];
  f.fim = true;
  return f;
}
function noFim(f) {                                       // a escala do Run: a mesma largura, terminando no fim da tela de agora
  const fim = fimTela(A); if (fim == null) return f;
  const g = [fim - (f[1] - f[0]), fim]; g.fim = true; return g;
}
const copiaFaixa = (f) => { if (!f) return null; const g = f.slice(); if (f.fim) g.fim = true; return g; };   // com a marca do Run
const fimPainel = (p) => { const x = p.u && p.u.data && p.u.data[0]; return x && x.length ? x[x.length - 1] : fimTela(A); };   // ms: o fim desenhado
const curDe = (p) => {                                    // os cursores t do painel: no Run, andam com o fim (o desenhado no painel)
  const C = p.med.cur; if (C.fim == null || !runVivo()) return [C.a, C.b];
  const d = (fimPainel(p) ?? C.fim) - C.fim; return [C.a + d, C.b + d];
};
function firmaCur(p) {                                    // antes de mexer nos cursores: os valores de agora, com o fim de agora
  const C = p.med.cur, [a, b] = curDe(p);
  C.a = a; C.b = b; C.fim = runVivo() ? fimPainel(p) : null;
}
// Pausar: o que andava com o fim fica onde está (o zoom, a janela do Medir e os cursores); de volta ao Run, a escala volta a
// terminar agora, com a mesma largura
function prendeEscala(parando, noAgora) {               // noAgora: até a última amostra (o gráfico acabou de ser pedido, e a escala dele ainda é a de antes)
  const visto = (p) => (p && p.u && p.u.scales.x.min != null ? [p.u.scales.x.min, p.u.scales.x.max] : null);   // o trecho desenhado
  const ligado = paineis().find((q) => !q.solto && q.u && !q.xy && !gatOn(q) && !bancDe(q));
  const prende = (f, p) => (!f ? f : parando ? (f.fim ? (!noAgora && visto(p)) || noFim(f).slice() : f) : escalaRun(f[1] - f[0]));
  trechoMao = false;
  // de volta ao Run, os cursores ficam à mesma distância da borda direita da tela pausada (que passa a ser o agora)
  const borda = (p) => { const f = gatOn(p) ? null : p.solto ? p.xZoom : xFaixa; return f ? f[1] : (visto(p) || [0, fimPainel(p)])[1]; };   // (com o gatilho, o eixo é o dele)
  const bordas = new Map(parando ? [] : paineis().filter((p) => p.med && p.u).map((p) => [p, borda(p)]));
  xFaixa = prende(xFaixa, ligado);
  for (const p of paineis()) {
    if (p.solto) p.xZoom = prende(p.xZoom, p);
    if (!p.med) continue;
    if (parando) { if (!gatOn(p)) p.med.t0 = Math.round((t0Run(p.med, A, fimPainel(p)) ?? p.med.t0) * 1e3) / 1e3;   // até o fim desenhado: já chegaram dados mais novos
      firmaCur(p); p.med.cur.fim = null; p.med.doRun = true; }
    else p.med.cur.fim = bordas.get(p) ?? fimPainel(p);
  }
}
// o Run terminou (o Parar, o tempo do plano): não há mais "agora" para o zoom, o Medir e os cursores seguirem; a tela para no
// último trecho desenhado, e daí é uma gravação como as outras
function fechaRun() {
  if (!A || A.parado || !ehBancada(A)) return;
  for (const p of paineis()) atualiza(p);
  prendeEscala(true, true);
  A.parado = true;
  for (const p of paineis()) if (p.med && p.med.aberto) mudaMed(p, false);
  marcaEscala();
}
// a escala escolhida no Run (o seletor, o arrasto e o Ctrl + roda num painel ligado): a dos painéis ligados, e a janela do
// Gatilho deles; f null: toda a tela
function poeEscala(f) {
  const era = xFaixa;
  lembraEscala(); xFaixa = f; agenda(paineis().filter((q) => !q.solto));
  if (f || era) gatNaEscala(f ? f[1] - f[0] : telaRedonda());   // (duplo clique já em toda a tela: nada muda)
  marcaEscala();
}
function gatNaEscala(w) {                                 // w: ms
  if (!(w > 0)) return;
  for (const p of paineis()) if (!p.solto && gatOn(p) && aVista(p) && Math.abs(p.gat.janela * 1e3 - w) > 1e-9) {
    if (p.gat.janela0 == null) p.gat.janela0 = p.gat.janela;
    p.gat.janela = w / 1e3; p.gatZoom = null; guardaLayout(); marcaGat(p); criaGrafico(p);
  }
}
// tirar o gatilho devolve o tempo de antes (Marcelo, 22/12: "quando tiro o gatilho deve voltar pro tempo que tava"): com ele, a
// Escala serve para olhar o disparo (1 ms em volta dele), e muda também os outros painéis ligados; sem gatilho em nenhum deles,
// vale de novo a escala que havia, e cada gatilho volta à janela que a pessoa tinha posto (janela0)
let escalaAntes;                                          // undefined: nada a devolver; null: toda a tela; senão a largura (ms)
let trechoMao = false;                                    // com a tela parada, a pessoa escolheu o trecho (ou a tela toda): tirar o gatilho não mexe nele
const aVista = (p) => mostravel(p) && !p.el.classList.contains("oculto");   // não conta o painel escondido: de sinais que a rodada não tem, de outra seção (uma por vez) ou de uma recolhida
const temGat = () => paineis().some((p) => !p.solto && gatOn(p) && aVista(p));
function lembraEscala() {                                 // (sem gatilho à vista, a escala escolhida é a que vale, e não há outra a devolver)
  if (!temGat()) escalaAntes = undefined; else if (escalaAntes === undefined) escalaAntes = xFaixa ? xFaixa[1] - xFaixa[0] : null;
}
function semEscala() { xFaixa = null; escalaAntes = undefined; trechoMao = false; }   // outra rodada
function faixaDe(w) {                                     // a escala de largura w (ms; null: toda a tela), terminando no fim do que se vê
  if (w == null) return null;
  if (runVivo()) return escalaRun(w);
  const fim = xFaixa && !xFaixa.fim ? xFaixa[1] : fimTela(A), ini = A && A.dados.t && A.dados.t.length ? A.dados.t[0] * 1e3 : 0;
  if (fim == null || !cabeEscala(w, larguraTela())) return null;
  const a = Math.max(ini, fim - w); return [a, a + w];
}
function devolveEscala() {                                // depois de um painel sair do gatilho (desligado, solto, apagado, outro modo)
  if (escalaAntes === undefined || temGat()) return;
  const w = escalaAntes; escalaAntes = undefined;
  if (!runVivo() && trechoMao) return;
  const ps = paineis().filter((q) => !q.solto);
  xFaixa = faixaDe(w); if (!xFaixa) for (const q of ps) q.xTudo = true;   // (a tela parada com Fixar eixos ficaria no trecho desenhado)
  agenda(ps); marcaEscala();
}
function janelaDeAntes(p) { const G = p.gat; if (G && G.janela0 != null) { G.janela = G.janela0; G.janela0 = null; } }
// o tempo legível num Run de minutos ou horas (Marcelo, 21/12: o eixo dizia "1.048.479,2" ms; "tem que mostrar 1 min, 1
// hora"): a partir de 1 s ("5.990" ms, com o ponto de milhar, se lia 5,99 ms), as marcas do eixo contam do começo do trecho
// na tela (0 à esquerda, para a frente; Marcelo não entendeu os negativos até o agora), na unidade que a largura pede (µs,
// ms, s), e o título diz quando é esse 0, em h, min e s; a leitura do instante e os cursores também
const T_GRANDE = 1e3;                                     // ms
const longaRun = () => ehBancada(A) || !!(A && A.meta && A.meta.origem === "trecho");   // o Run, uma captura dele ou um trecho ("Gravar daqui")
function fmtInstante(ms, res = 1) {                       // ms → "28,4806 s", "17 min 28,4806 s", "1 h 05 min 03,2 s" (as casas pela resolução res, em ms)
  if (ms == null || !isFinite(ms)) return "–";
  const d = Math.max(0, Math.min(6, Math.ceil(-Math.log10(Math.max(1e-9, res) / 1e3) - 1e-9))), q = 10 ** d;
  let n = Math.round(Math.abs(ms) / 1e3 * q);              // em 10^-d s, inteiro (a casa que sobe passa para o minuto)
  const h = Math.floor(n / (3600 * q)); n -= h * 3600 * q;
  const m = Math.floor(n / (60 * q)); n -= m * 60 * q;
  const ss = maisimI18n.num(n / q, { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: false });
  const dois = (x) => (h || m ? x.padStart(d ? d + 3 : 2, "0") : x);
  return (ms < 0 ? "−" : "") + (h ? `${h} h ${String(m).padStart(2, "0")} min ${dois(ss)} s` : m ? `${m} min ${dois(ss)} s` : `${ss} s`);
}
function eixoT(mn, mx) {                                  // a referência do eixo do tempo de um painel, ou null (o eixo de sempre)
  if (!longaRun() || !(mx >= T_GRANDE) || !(mx > mn)) return null;
  return refEixo(mn, mx - mn, mn);
}
function refEixo(base, w, t) {                            // o 0 do eixo em base, que é o instante t da rodada; w: a largura (tudo em ms)
  const [u, k] = w < 0.999 ? ["µs", 1e3] : w < 999 ? ["ms", 1] : ["s", 1e-3];
  return { base, u, k, rot: tr("scope.p.eixo_desde", { u, t: fmtInstante(t, w / 1000) }) };
}
function casasDe(passo) {                                  // as casas que escrevem o passo das marcas inteiro: 0,25 pede duas (com uma, saía "0,3")
  let d = 0; for (let q = passo; d < 6 && Math.abs(q - Math.round(q)) > 1e-4 * Math.max(1, q); q = passo * 10 ** ++d);
  return d;
}
function eixoTLegivel(p) {                                // depois de criar o gráfico do tempo: as marcas e os rótulos com a referência
  const ax = p.u.axes[0], splits0 = ax.splits, values0 = ax.values, ref = () => (gatOn(p) ? p.gatEixo : p.eixoT);
  ax.splits = (u, i, mn, mx, incr, ...r) => {
    const E = ref(); if (!E || !(incr > 0)) return splits0(u, i, mn, mx, incr, ...r);
    const out = [], n0 = Math.ceil((mn - E.base) / incr - 1e-6), n1 = Math.floor((mx - E.base) / incr + 1e-6);
    for (let n = n0; n <= n1 && out.length < 200; n++) out.push(E.base + n * incr);
    return out;
  };
  ax.values = (u, vals, ...r) => {
    const E = ref(); if (!E) return values0(u, vals, ...r);
    const d = casasDe(vals.length > 1 ? Math.abs(vals[1] - vals[0]) * E.k : 1);
    return vals.map((v) => (v == null ? "" : (Math.abs(v - E.base) * E.k < 1e-9 ? "0" : maisimI18n.num((v - E.base) * E.k, { minimumFractionDigits: d, maximumFractionDigits: d }))));
  };
}
function poeEixoT(p, mn, mx) {                            // a cada atualização: a referência, o título do eixo e o nome da leitura
  p.eixoT = eixoT(mn, mx);
  p.u.axes[0].label = p.eixoT ? p.eixoT.rot : "t (ms)";
  if (p.med && p.med.aberto) poeT0(p);
  const lb = p.u.root.querySelector(".u-legend .u-series:first-child .u-label");
  if (lb) lb.textContent = p.eixoT ? "t" : "t (ms)";
}
// um instante do painel (ms) para ler: em h/min/s com a referência; senão, em ms como antes
const fmtTP = (p, ms) => (p && p.eixoT ? fmtInstante(ms, p.u ? (p.u.scales.x.max - p.u.scales.x.min) / 1000 : 1) : fmtT(ms));
const fmtTL = (ms, res) => (longaRun() && Math.abs(ms) >= T_GRANDE ? fmtInstante(ms, res) : fmtT(ms));   // sem um painel do tempo (o XY)
let escalaChave = "";
function marcaEscala() {                                  // o seletor Escala do cabeçalho: só no Run; as escalas que cabem na tela
  const lb = $("lb-escala"); if (!lb) return;
  const run = modo === "vivo" && ehBancada(A) && !A.parado, av = $("escala-aviso");
  lb.hidden = !run; if (!run) { av.textContent = ""; return; }
  const L = larguraTela(), dt = (intervalo(A) || 0) * 1e3, sel = $("sel-escala");
  sel.disabled = pausado;                                 // com o Pausar, o tempo é um zoom (Ctrl + roda, arrasto), não a escala
  const lista = ESCALAS.filter((e) => cabeEscala(e, L) && (!dt || e >= 2 * dt * (1 - 1e-6)));
  const chave = JSON.stringify([lista, +L.toPrecision(3), tr("scope.h.escala_tudo", { t: fmtT(L) })]);
  if (chave !== escalaChave) {
    escalaChave = chave;
    sel.innerHTML = `<option value="">${escH(tr("scope.h.escala_tudo", { t: fmtT(L) }))}</option>` + lista.map((e) => `<option value="${e}">${escH(fmtT(e))}</option>`).join("");
  }
  const w = xFaixa ? xFaixa[1] - xFaixa[0] : null, v = w ? String(escalaPerto(w)) : "";
  const novo = [...sel.options].some((o) => o.value === v) ? v : "";
  if (sel.value !== novo) sel.value = novo;
  // a escala mais fina que a amostra: poucas amostras na tela (num osciloscópio, a taxa de amostragem é o limite)
  const n = w && dt ? Math.round(w / dt) : 0;
  av.textContent = n && n < 50 ? tr("scope.h.escala_poucas", { dt: fmtT(dt), n }) : "";
}
function reseta(p) { if (p.xy) { p.xyZoom = null; escalaXY(p); return; } if (rolOn(p)) { p.rolZoom = null; p.yZoom = null; atualizaRol(p); return; } if (gatOn(p)) { p.gatZoom = null; p.yZoom = null; p.pZoom = null; desenhaGat(p); return; } p.yZoom = null; p.pZoom = null; mudaX(p, null); }      // o enquadrar: vertical automática (ou o Y fixo) e o tempo todo

// ---------------------------------------------------------------- medição num intervalo
// Mesmo método de smauto.metrics (window, harmonic_phasors, thd), para os números baterem com os scripts e o artigo:
// janela de n períodos inteiros de f₀ a partir de t₀, com as amostras t₀ − 1 ns ≤ t < t₀ + n/f₀ − 1 ns; DFT de N pontos;
// harmônico h no bin k = h·n, pico = |X_k|·2/N e fase do cosseno = ângulo de X_k (t = 0 no início da janela);
// THD = √(Σ |X_hn|², h = 2 … 50, hn < N/2 + 1) / |X_n|, sobre x − média. Sempre o valor real (sem o ×k nem o
// empilhamento da tela); canais "passo fino" no passo fino (1 µs), os outros a cada janela de controle.
// comb: o que a medição mostra dos sinais juntos — "soma" (Σ), "media" (x̄ = Σ/n, a média instantânea dos n sinais; Marcelo,
// 20/10: "a média da soma no instante, 10 sinais: soma os 10 e divide por 10"), "ambos" ou "nenhum" (o padrão, 23/10); oculta: as
// curvas escondidas na legenda ({soma, media, "pot:p_a"…}), guardadas no layout. pot: a Potência (on) e os pares v/i escolhidos
// à mão ([{v, i}]; null = os automáticos, pelos nomes)
const MED_PADRAO = { aberto: false, t0: 0, tg: 0, n: 1, f0: 50, hs: "1, 2, 3", comb: "nenhum", oculta: {}, imp: { on: false, ate: 15 }, par: { on: false, ate: 10 },
                     esp: { aberto: false, hmax: 50, log: true, dec: 4 }, cur: { on: false, a: null, b: null, yon: false, ya: null, yb: null }, fourier: true,
                     pot: { on: false, pares: null } };
const novaMed = (cfg) => { const c = cfg || {}, m = Object.assign({}, MED_PADRAO, c); m.oculta = Object.assign({}, c.oculta || {});
  for (const k of ["imp", "par", "esp", "cur", "pot"]) m[k] = Object.assign({}, MED_PADRAO[k], c[k] || {});
  m.pot.on = !!m.pot.on;
  m.pot.pares = Array.isArray(m.pot.pares) ? m.pot.pares.filter((x) => x && x.v && x.i).map((x) => ({ v: String(x.v), i: String(x.i) })) : null;
  return m; };
// harmônicos da tabela: a lista por vírgulas, mais os ímpares e/ou os pares até o valor marcado (em ordem, sem repetir)
function hsDe(M) {
  const s = new Set(String(M.hs || "").trim() ? leHs(M.hs) || [] : []);
  if (M.imp.on) for (let h = 1; h <= M.imp.ate; h += 2) s.add(h);
  if (M.par.on) for (let h = 2; h <= M.par.ate; h += 2) s.add(h);
  const hs = [...s].sort((a, b) => a - b).slice(0, 100);
  return hs.length ? hs : [1];
}
function amostras(F, canal, t0, t1, fino) {         // t0, t1 em s; fino: no passo fino mesmo um canal por janela (o valor mantido)
  const t = F.dados.t; if (!t || !t.length) return null;
  const a = t0 - 1e-9, b = t1 - 1e-9, xs = []; let faltam = 0, dt;
  if (fino || tipo(canal) === "f") {
    const nf = nFino(); dt = dtFino();
    let w0 = 0; while (w0 < t.length && t[w0] + (nf - 1) * dt < a) w0++;
    if (w0 >= t.length) return { x: new Float64Array(0), dt, faltam };
    let w1 = w0; while (w1 + 1 < t.length && t[w1 + 1] < b) w1++;
    const y = fina(F, canal, w0, w1, true);
    for (let w = w0, k = 0; w <= w1; w++) {
      if (w && t[w] <= t[w - 1]) { k += nf; continue; }   // um instante repetido (ver abaixo)
      for (let i = 0; i < nf; i++, k++) {
        const tt = t[w] + i * dt; if (tt >= a && tt < b) { const v = y[k]; if (v !== v) faltam++; xs.push(v); }
      }
    }
  } else {
    const g = grossa(F, canal); if (!g) return null;
    dt = intervalo(F);                                  // o intervalo DESTA rodada (a B pode ter outro: antes usava o da A)
    // um instante repetido fica de fora: as rodadas do simu até a 0.8.1 gravavam a última amostra duas vezes (o Gecko recusava
    // o último passo e o instante anterior voltava, com o mesmo valor), e a janela que ia até o fim tinha uma amostra a mais
    // ("janela incompleta: 16668 de 16667 amostras" com 60 Hz, 1 período, t₀ = 83,333 ms numa rodada de 100 ms a 1 µs)
    for (let w = 0, W = Math.min(t.length, g.length); w < W; w++) {
      const tt = t[w]; if (w && tt <= t[w - 1]) continue;
      if (tt >= a && tt < b) { const v = g[w] == null ? NaN : +g[w]; if (v !== v) faltam++; xs.push(v); }
    }
  }
  return { x: Float64Array.from(xs), dt, faltam };
}
function binsDFT(x, ks) {                            // X_k = Σ x[m]·e^(−j2πkm/N); rotação com ressincronia a cada 1024
  const N = x.length;
  return ks.map((k) => {
    const w = -2 * Math.PI * k / N, cw = Math.cos(w), sw = Math.sin(w);
    let re = 0, im = 0, c = 1, s = 0;
    for (let m = 0; m < N; m++) {
      if ((m & 1023) === 0) { const ang = -2 * Math.PI * ((k * m) % N) / N; c = Math.cos(ang); s = Math.sin(ang); }
      re += x[m] * c; im += x[m] * s;
      const c2 = c * cw - s * sw; s = c * sw + s * cw; c = c2;
    }
    return [re, im];
  });
}
// X_{h·n} para cada h, de x com a média já tirada. Com N = n·P (P inteiro), somar os n períodos num só é exato para os
// bins múltiplos de n, e a DFT roda sobre P amostras; senão (f₀ que não divide o passo), DFT direta nos bins h·n.
function binsH(xc, n, hs) {
  const N = xc.length;
  if (N % n) return binsDFT(xc, hs.map((h) => h * n));
  const P = N / n, y = new Float64Array(P);
  for (let m = 0; m < N; m++) y[m % P] += xc[m];
  return binsDFT(y, hs);
}
function leHs(txt) {                                 // "1, 2, 3" ou "1-7" ou "1, 3, 5-9"
  const hs = [];
  for (const parte of String(txt).split(/[,; ]+/).filter(Boolean)) {
    const m = parte.match(/^(\d+)(?:-(\d+))?$/); if (!m) return null;
    const a = +m[1], b = m[2] ? +m[2] : a; if (a < 1 || b < a || b > 500) return null;
    for (let h = a; h <= b; h++) if (!hs.includes(h)) hs.push(h);
  }
  return hs.length && hs.length <= 60 ? hs : null;
}
// as amostras de um canal na janela de medição (t₀, n períodos de f₀), ou o erro (sem dados, janela incompleta, faltam amostras)
function janelaMed(F, canal, M, fino) {
  if (F.reduzida) return { erro: tr("scope.med.e_reduzida") };   // online, o Run andando: só o mín. e o máx. de cada coluna
  const T = M.n / M.f0, t0 = M.t0 / 1e3;
  const am = amostras(F, canal, t0, t0 + T, fino);
  if (!am) return { erro: tr("scope.med.e_sem_dados") };
  const N = am.x.length, Nexato = T / am.dt, Nesp = Math.round(Nexato);
  if (!N) return { erro: tr("scope.med.e_sem_amostras") };
  // o passo do scope nem sempre divide o período (ex.: 380 µs e 20 ms: 13 períodos = 684,2 amostras); até uma amostra de
  // diferença é a janela inteira (antes: "janela incompleta: 685 de 684 amostras" e nada medido)
  if (N !== Nesp && Math.abs(N - Nexato) >= 1) return { erro: tr("scope.med.e_incompleta", { N, Nesp }), N, dt: am.dt };
  if (am.faltam) return { erro: tr("scope.med.e_faltam", { k: am.faltam }), N, dt: am.dt };
  return { x: am.x, dt: am.dt, N, aprox: Math.abs(N * am.dt * M.f0 - M.n) >= 1e-6 * M.n };
}
function mede1(F, canal, M, hs) { const j = janelaMed(F, canal, M); return j.erro ? j : analisa(j.x, j.dt, M, hs); }
// mínimos quadrados de x[m] ≈ a₀ + Σ a_h cos(h ω m dt) + b_h sin(h ω m dt): [a₀, a_h1, b_h1, a_h2, …] (equações normais,
// eliminação de Gauss com pivô parcial; K ≤ 2·|hh| + 1)
function ajusteLS(x, dt, f0, hh) {
  const N = x.length, K = 2 * hh.length + 1, G = new Float64Array(K * K), y = new Float64Array(K), phi = new Float64Array(K);
  const w = hh.map((h) => 2 * Math.PI * h * f0 * dt);
  phi[0] = 1;
  for (let m = 0; m < N; m++) {
    for (let i = 0; i < hh.length; i++) { const a = w[i] * m; phi[1 + 2 * i] = Math.cos(a); phi[2 + 2 * i] = Math.sin(a); }
    const xm = x[m];
    for (let i = 0; i < K; i++) { const pi = phi[i]; y[i] += pi * xm; const o = i * K; for (let j = i; j < K; j++) G[o + j] += pi * phi[j]; }
  }
  for (let i = 0; i < K; i++) for (let j = 0; j < i; j++) G[i * K + j] = G[j * K + i];
  for (let col = 0; col < K; col++) {
    let piv = col; for (let r = col + 1; r < K; r++) if (Math.abs(G[r * K + col]) > Math.abs(G[piv * K + col])) piv = r;
    if (piv !== col) { for (let j = 0; j < K; j++) { const t = G[col * K + j]; G[col * K + j] = G[piv * K + j]; G[piv * K + j] = t; } const t = y[col]; y[col] = y[piv]; y[piv] = t; }
    const d = G[col * K + col]; if (!(Math.abs(d) > 0)) continue;
    for (let r = col + 1; r < K; r++) { const f = G[r * K + col] / d; if (!f) continue; for (let j = col; j < K; j++) G[r * K + j] -= f * G[col * K + j]; y[r] -= f * y[col]; }
  }
  const th = new Float64Array(K);
  for (let i = K - 1; i >= 0; i--) { let v = y[i]; for (let j = i + 1; j < K; j++) v -= G[i * K + j] * th[j]; const d = G[i * K + i]; th[i] = Math.abs(d) > 0 ? v / d : 0; }
  return th;
}
// A fundamental desprezível ao lado do sinal: a THD divide pela fundamental, e um sinal que não tem fundamental de verdade (a
// saída de um retificador, uma sequência zero) tem em f₀ só o resíduo dos chaveamentos que caem no passo (simulação ou scope)
// e não no instante exato: numa ponte de tiristores de 6 pulsos (100 V, 60 Hz, α = 45°, 1 µs), v_o com média 116,87 V e h1 de
// 6,4 mV dava THD 776 746 %, e P₁/Q₁ de µW na Potência (Marcelo, 23/12). Sem THD quando o valor eficaz da fundamental fica
// abaixo de 1 % do valor eficaz do sinal (com a média) E abaixo de 10 % do valor eficaz de x − média: medido numa ponte
// sintetizada, o resíduo é de 4·10⁻⁶ a 5·10⁻³ do sinal e de 1·10⁻⁴ a 3·10⁻² de x − média (passo de 1 a 50 µs, o scope a
// cada 1 a 100 µs). Um critério só não basta: contra x − média, o i_o de uma carga RL (ondulação filtrada, o resíduo não)
// chega a 3 % dela; contra o sinal, a saída de um sensor (2,5 V com 20 mV de fundamental: 0,6 %) perderia a THD. Uma
// fundamental de verdade, mesmo pequena, fica: 2 % de um sinal CA (THD 5000 %), 20 mV sobre 2,5 V, a ondulação de 0,1 V em
// 60 Hz sobre 400 V (com 0,05 V na 3ª: THD 50 %).
// Os textos t_thd_sem_fund e t_pot_sem_fund dizem esses números
const FUND_SINAL = 0.01, FUND_CA = 0.1;
// média, harmônicos (pico ∠ fase), THD e espectro de x (N amostras de passo dt, cobrindo n períodos de f₀)
function analisa(x, dt, M, hs, escalaRef = 0) {
  const N = x.length, n = M.n;
  const hE = M.esp && M.esp.aberto ? M.esp.hmax : 0;
  const todos = new Set([1]); for (let h = 2; h <= 50; h++) todos.add(h);
  hs.forEach((h) => todos.add(h)); for (let h = 1; h <= hE; h++) todos.add(h);
  const c = {};
  let media;
  // N·dt = n períodos (o de sempre): DFT nos bins h·n. Senão (o passo não divide o período, ex.: 380 µs), a janela tem
  // uma fração de amostra a mais ou a menos e a DFT vaza (h3 com 2 % de erro num teste): ajuste de mínimos quadrados da
  // média e dos harmônicos de f₀ até 80 % da metade da taxa, que não depende de períodos inteiros
  const inteiro = Math.abs(N * dt * M.f0 - n) < 1e-6 * n;
  if (inteiro) {
    let soma = 0; for (let m = 0; m < N; m++) soma += x[m];
    media = soma / N;
    const xc = new Float64Array(N); for (let m = 0; m < N; m++) xc[m] = x[m] - media;
    const lim = Math.floor(N / 2) + 1, cabe = (h) => h * n < lim;     // bins até a metade da taxa (como o rfft)
    const hh = [...todos].filter(cabe), X = binsH(xc, n, hh);
    hh.forEach((h, i) => { c[h] = X[i]; });
  } else {
    const hh = [...todos].filter((h) => h * M.f0 * dt < 0.4).sort((a, b) => a - b), th = ajusteLS(x, dt, M.f0, hh);
    media = th[0];
    hh.forEach((h, i) => { c[h] = [th[1 + 2 * i] * N / 2, -th[2 + 2 * i] * N / 2]; });   // x ≈ a cos + b sin → fasor a − jb
  }
  const pico = (h) => Math.hypot(c[h][0], c[h][1]) * 2 / N, fase = (h) => Math.atan2(c[h][1], c[h][0]) * 180 / Math.PI;
  const fund = c[1] ? Math.hypot(c[1][0], c[1][1]) : 0;
  let s2 = 0; for (let h = 2; h <= 50; h++) if (c[h]) s2 += c[h][0] ** 2 + c[h][1] ** 2;
  // zero numérico (ex.: a fundamental de va + vb + vc): sem fase e sem THD (antes, 4·10¹⁶ % e um ângulo de ruído)
  let escala = escalaRef, sx = 0, sca = 0;
  for (let m = 0; m < N; m++) { const v = x[m]; escala = Math.max(escala, Math.abs(v)); sx += v * v; sca += (v - media) ** 2; }
  if (Math.abs(media) <= 1e-9 * escala) media = 0;
  const zero = (h) => Math.hypot(c[h][0], c[h][1]) * 2 / N <= 1e-9 * escala;
  // sem fundamental (semFund): zero, ou desprezível ao lado do sinal (FUND_SINAL, FUND_CA): sem THD (e, na Potência, sem P₁/Q₁/φ₁)
  const f1 = c[1] ? pico(1) / Math.SQRT2 : 0;
  const semFund = !!c[1] && (zero(1) || (f1 <= FUND_SINAL * Math.sqrt(sx / N) && f1 <= FUND_CA * Math.sqrt(sca / N)));
  const thd = c[1] && !semFund ? 100 * Math.sqrt(s2) / fund : NaN;
  const harm = hs.map((h) => c[h] ? (zero(h) ? [0, NaN] : [pico(h), fase(h)]) : null);
  const espec = hE ? [[Math.abs(media), media < 0 ? 180 : 0]].concat(Array.from({ length: hE }, (_, i) => c[i + 1] ? [pico(i + 1), fase(i + 1)] : null)) : null;
  return { media, harm, thd, semFund, espec, N, dt, x, aprox: !inteiro };
}
// Σ: a soma, ponto a ponto, dos sinais de uma rodada que estão na tabela (sem os tirados com um clique no nome), com os
// valores reais (sem o ×k nem o empilhamento do desenho), medida como um sinal (Marcelo, 20/10: "podia ter um somatório";
// ex.: va + vb + vc → a sequência zero; os 3 SMs de um braço → a tensão do braço; as 18 v_c → a energia total)
function medeSoma(lista, M, hs) {
  const ok = lista.filter((x) => !x.r.erro);
  if (ok.length < 2) return { erro: lista.length < 2 ? "" : tr("scope.med.e_soma_min"), parte: ok };
  const dt = ok[0].r.dt, N = ok[0].r.N;
  const outro = ok.find((x) => Math.abs(x.r.dt - dt) > 1e-12 * dt || x.r.N !== N);
  if (outro) return { erro: tr("scope.med.e_soma_passos", { a: ok[0].nome, dta: fmtDt(dt), b: outro.nome, dtb: fmtDt(outro.r.dt) }), parte: ok };
  const soma = new Float64Array(N);
  for (const x of ok) for (let m = 0; m < N; m++) soma[m] += x.r.x[m];
  let escala = 0; for (const x of ok) { let e = 0; for (let m = 0; m < N; m++) e = Math.max(e, Math.abs(x.r.x[m])); escala += e; }
  return Object.assign(analisa(soma, dt, M, hs, escala), { parte: ok });   // zero numérico medido pela escala das parcelas
}
const fmtM = (v) => v == null || !isFinite(v) ? "–" : (Math.abs(v) >= 1000 ? v.toFixed(1) : +v.toPrecision(5));
function divideRes(r, k) {                            // a linha x̄ = a linha Σ ÷ k (média, picos; fases e THD iguais)
  return Object.assign({}, r, { media: r.media / k, harm: r.harm.map((c) => c ? [c[0] / k, c[1]] : c) });
}
function celulasMed(r, hs) {                         // as colunas de uma linha da tabela da medição
  const n = `<td${r.aprox ? ` title="${escH(tr("scope.med.t_aprox"))}"` : ""}>${r.aprox ? "≈ " : ""}${r.N || "–"}${r.dt ? ` <span>· ${fmtDt(r.dt)}</span>` : ""}</td></tr>`;
  if (r.erro) return `<td colspan="${hs.length + 2}" class="erro">${escH(r.erro)}</td>` + n;
  return `<td>${fmtM(r.media)}</td>` + r.harm.map((c) => c ? `<td>${fmtM(c[0])}${isFinite(c[1]) ? ` ∠ ${c[1].toFixed(1)}°` : ""}</td>` : `<td title="${escH(tr("scope.med.t_acima"))}">–</td>`).join("") +
         `<td${r.semFund ? ` title="${escH(tr("scope.med.t_thd_sem_fund"))}"` : ""}>${isFinite(r.thd) ? r.thd.toFixed(2) + " %" : "–"}</td>` + n;
}
const fmtDt = (dt) => dt >= 1e-3 ? `${+(dt * 1e3).toPrecision(4)} ms` : `${+(dt * 1e6).toPrecision(4)} µs`;
// a marca dos dados de uma rodada nas chaves das medições: o tamanho e o primeiro e o último tempo (na bancada a janela
// cheia não muda de tamanho: cada lote e cada quadro mudam os tempos, e a tabela recalcula)
const marcaDados = (F) => F && F.dados.t && F.dados.t.length ? [F.dados.t.length, F.dados.t[0], F.dados.t[F.dados.t.length - 1]] : 0;
// o Medir no painel com gatilho (o eixo é o tempo desde o disparo): a janela começa tg ms depois do disparo que está na tela
// (o da varredura mais nova; no Comparar, o de cada rodada), e mede as amostras da rodada em resolução cheia, não os pontos
// da varredura (que vêm reduzidos à largura do gráfico). Sem disparo na tela não há o que medir: o Auto sem disparo varre
// livre (o instante dele não é um disparo) e o Único armado ainda não capturou; o Normal esperando mostra o último disparo
function disparoMed(p, F) {
  const R = p.gatRes || {}, r = F === B ? R.B : R.A;
  return r && r.status === 200 && r.cab.t.length && (r.cab.estado === "disparo" || r.cab.estado === "esperando") ? r.cab.t[r.cab.t.length - 1] : null;
}
// ao vivo, as amostras são as da página com o disparo dentro: a varredura vem do servidor e a tela por outro caminho, e o Run anda.
// Um disparo só passa a valer quando a tela já tem a janela inteira do Medir (com o Medir fechado, a varredura), e fica com as
// amostras dele: no Único e no Normal, segundos depois, a janela já passou do disparo ("sem amostras"); num Run rápido, a tabela
// piscava entre os números e o erro. p.gatMed: {de, td, F}; p.gatEspera0: o disparo que ainda espera o resto da janela
function amostrasGat(p) {
  if (!gatOn(p) || !gatVivo() || !A || !p.med) return;
  const cab = p.gatRes && p.gatRes.A && p.gatRes.A.cab;
  if (cab && cab.captura) {                                // o disparo que a vigia do Run pegou: não está na tela (nem na pausada)
    if (p.med.aberto || modoGat(p.gat) === "unico") buscaCaptura(p, disparoMed(p, A), cab.vigia);
    return;
  }
  if (guardado) return;
  if (p.gatMed && p.gatMed.de !== A) p.gatMed = null;
  const td = disparoMed(p, A), t = A.dados.t;
  if (td == null) { p.gatMed = null; p.gatEspera0 = null; return; }
  if (!t || !t.length) return;
  const M = p.med, dt = intervalo(A), [antes, depois] = janelaGat(p.gat), T = M.n / M.f0;
  const ini = (d) => (M.aberto ? d + M.tg / 1e3 : d - antes), fim = (d) => (M.aberto ? d + M.tg / 1e3 + T : d + depois);
  const dentro = (d) => t[0] <= ini(d) + 1e-9 || t[0] <= 1.5 * dt, inteiro = (d) => dentro(d) && t[t.length - 1] >= fim(d) - 1.01 * dt;
  const poe = (d) => { p.gatMed = { de: A, td: d, F: { meta: A.meta, dados: A.dados, reduzida: A.reduzida, cache: {}, cacheFino: {} } }; };
  if (p.gatMed && p.gatMed.td === td) { if (dentro(td)) poe(td); p.gatEspera0 = null; return; }   // o mesmo: a tela mais nova que ainda o tem
  if (inteiro(td)) { poe(td); p.gatEspera0 = null; return; }
  const e = p.gatEspera0 != null && dentro(p.gatEspera0) ? p.gatEspera0 : td;       // o mais antigo ainda na tela: num Run lento, o mais novo nunca se completa
  if (e !== td && inteiro(e)) { poe(e); p.gatEspera0 = td; } else p.gatEspera0 = e;
}
// as amostras em volta do disparo, da captura guardada no servidor (scope/gatilho.py, Vigia): entre duas telas curtas do Run, elas
// nunca chegaram à página. Vão até o fim da janela do Medir de quando se armou (pedidoGat, medir)
function buscaCaptura(p, td, vigia) {
  const canais = canaisGat(p, A).join(","), chave = [vigia, td, canais].join("|"), de = A;
  if (p.gatPega === chave || (p.gatMed && p.gatMed.chave === chave)) return;
  p.gatPega = chave; const b0 = bytesGat;
  buscaGat("gatilho/amostras", new URLSearchParams({ vigia, canais })).then((r) => {
    if (p.gatPega !== chave) return;
    p.gatPega = null;
    if (de.kib_s) p.gatProx = performance.now() + 1000 * (bytesGat - b0) / (de.kib_s * 1024);   // online: no orçamento da página, como a varredura
    if (A !== de || !gatOn(p) || !r.dados || r.cab.disparo !== td) return;   // (já é outra captura: o pedido seguinte a traz)
    p.gatMed = { de, td, chave, F: { meta: A.meta, dados: r.dados, cache: {}, cacheFino: {} } }; desenhaGat(p);
  }).catch(() => { if (p.gatPega === chave) p.gatPega = null; });
}
const amostrasMed = (p, F) => (gatOn(p) && gatVivo() && F === A && p.gatMed && p.gatMed.de === A ? p.gatMed.F : F);
function medDe(p, F) {
  const M = p.med;
  if (!gatOn(p) && runVivo()) { const t0 = t0Run(M, F); return t0 == null ? M : Object.assign({}, M, { t0 }); }
  if (!gatOn(p)) return M;
  const td = amostrasMed(p, F) === F ? disparoMed(p, F) : p.gatMed.td; return td == null ? null : Object.assign({}, M, { t0: td * 1e3 + M.tg });
}
const t0Med = (p) => (gatOn(p) ? p.med.tg : runVivo() ? (t0Run(p.med, A) ?? p.med.t0) : p.med.t0);   // o t₀ da tela: desde o disparo (gatilho), os últimos períodos (o Run) ou o tempo da rodada
// o Run: a janela do Medir são os últimos n períodos, terminando na amostra mais nova (meia amostra antes da primeira: as n/f₀·amostras inteiras)
function t0Run(M, F, fim = fimTela(F)) { return fim == null ? null : fim - M.n * 1e3 / M.f0 + (intervalo(F) || 0) * 500; }
const chaveGatMed = (p) => (gatOn(p) ? [p.med.tg, disparoMed(p, A), disparoMed(p, B), p.gatMed ? [p.gatMed.td, marcaDados(p.gatMed.F), p.gatMed.chave] : 0] : 0);
function mede(p) {
  const M = p.med, box = p.el.querySelector(".medicao");
  if (!box || !M.aberto) return;
  amostrasGat(p);
  const hs = hsDe(M);
  const chave = JSON.stringify([M.t0, M.n, M.f0, hs, M.esp.aberto && M.esp.hmax, M.comb, seriesMed(p).map((se) => [se.canal, se.F === A ? "A" : "B"]),
                                marcaDados(A), marcaDados(B), A && A.meta.rotulo, B && B.meta.rotulo,
                                A && A.ger, A && A.reduzida, runVivo(), [...p.espFora].sort(), chaveGatMed(p)]);   // A.ger: a rodada voltou inteira numa reconexão; espFora: o Σ; o disparo
  const tab = box.querySelector(".med-tab");
  if (tab.dataset.chave === chave) return;
  tab.dataset.chave = chave;
  poeJanela(p);
  p.medRes = [];
  if (!seriesMed(p).length) { tab.innerHTML = `<i>${escH(tr("scope.med.sem_sinais"))}</i>`; desenhaEspectro(p); return; }
  let html = `<table><thead><tr><th>${escH(tr("scope.med.sinal"))}</th><th>${escH(tr("scope.med.media"))}</th>${hs.map((h) => `<th>h${h} · ${+(h * M.f0).toPrecision(5)} Hz<br><span>${escH(tr("scope.med.pico_fase"))}</span></th>`).join("")}<th>THD<br><span>h 2–50</span></th><th>N<br><span>${escH(tr("scope.med.passo"))}</span></th></tr></thead><tbody>`;
  for (const se of seriesMed(p)) {
    const Mf = medDe(p, se.F), r = Mf ? mede1(amostrasMed(p, se.F), se.canal, Mf, hs) : { erro: tr("scope.med.e_sem_disparo") };
    const nome = rotulo(se.canal) + (B ? (se.F === A ? " · A" : " · B") : ""), ch = `${se.canal}|${se.F === A ? "A" : "B"}`;
    p.medRes.push({ se, r, nome, chave: ch });
    html += `<tr data-chave="${escH(ch)}" class="${p.espFora.has(ch) ? "fora" : ""}"><td class="nome" title="${escH(tr("scope.med.t_nome"))}"><i style="background:${se.cor}"></i>${htmlMat(nome)}</td>`;   // o nome do sinal vem da rodada: escapado (o dataset devolve o nome como é)
    html += celulasMed(r, hs);
  }
  // Σ de cada rodada (A; e B, no Comparar), com os sinais que não foram tirados
  for (const F of B ? [A, B] : [A]) {
    const lista = p.medRes.filter((x) => x.se.F === F && !p.espFora.has(x.chave));
    if (p.medRes.filter((x) => x.se.F === F).length < 2) continue;
    const r = medeSoma(lista, M, hs), suf = B ? (F === A ? " · A" : " · B") : "", np = (r.parte || []).length;
    const quem = (r.parte || []).map((x) => x.nome).join(" + ") || tr("scope.med.nenhum"), comb = M.comb || "nenhum";   // comb: o valor guardado
    for (const [k, rot, dica] of [["soma", "Σ", tr("scope.med.t_soma", { quem })], ["media", "x̄", tr("scope.med.t_media", { np, quem })]]) {
      if (comb !== k && comb !== "ambos") continue;
      html += `<tr class="soma"><td class="nome-soma" title="${escH(dica)}">${rot}${suf} <span>(${tr("scope.n_sinais", { n: np })})</span></td>`;
      html += r.erro !== undefined ? `<td colspan="${hs.length + 3}" class="erro">${escH(r.erro || tr("scope.med.min2", { rot }))}</td></tr>`
                                   : celulasMed(k === "media" ? divideRes(r, np) : r, hs);
    }
  }
  tab.innerHTML = html + "</tbody></table>";
  tab.querySelectorAll("td.nome").forEach((td) => td.onclick = () => {
    const ch = td.parentElement.dataset.chave;
    if (p.espFora.has(ch)) p.espFora.delete(ch); else p.espFora.add(ch);
    td.parentElement.classList.toggle("fora", p.espFora.has(ch));
    if (p.u) criaGrafico(p); else mede(p);              // a curva dele some/volta e o Σ(t) muda junto (criaGrafico → atualiza → mede)
  });
  desenhaEspectro(p);
}

function poeJanela(p) {                               // o "= t₀ … t₁ ms" ao lado de t₀, n e f₀
  const M = p.med, t0 = t0Med(p), fim = t0 + M.n * 1e3 / M.f0, a = +t0.toFixed(3), b = +fim.toFixed(3);
  const run = !gatOn(p) && runVivo();
  const [ta, tb] = p.eixoT ? [fmtInstante(t0, (fim - t0) / 1000), fmtInstante(fim, (fim - t0) / 1000)] : [`${a}`, `${b} ms`];   // o Run longo: h/min/s
  p.el.querySelector(".medicao .med-jan").title = run ? tr("scope.med.t_t0_run") : "";
  p.el.querySelector(".medicao .med-jan").textContent = gatOn(p) ? tr("scope.med.jan_gat", { a, b }) : run ? tr("scope.med.jan_run", { a: ta, b: tb }) : `= ${ta} … ${tb}`;
  poeT0(p);
}
// o campo t₀: no Run andando some (são sempre os últimos períodos, e a janela ao lado diz quais); com o eixo contando do começo
// do trecho (um Run longo pausado, ou a gravação dele), conta do mesmo 0 do eixo, não em ms corridos ("62478,605")
const baseT0 = (p) => (p.eixoT && !gatOn(p) ? p.eixoT.base : 0);
function poeT0(p, ja) {                               // ja: mesmo com o cursor no campo (o t₀ mudou por um gesto)
  const el = p.el.querySelector(".medicao .m-t0"); if (!el) return;
  el.parentElement.style.display = !gatOn(p) && runVivo() ? "none" : "";
  el.title = baseT0(p) ? tr("scope.med.t_t0_trecho", { t: fmtInstante(baseT0(p), 0.001) }) : "";
  if (ja || document.activeElement !== el) el.value = +(t0Med(p) - baseT0(p)).toFixed(3);
}

// ---- potência de cada par v/i na janela da medição (a mesma do Fourier: t₀, n períodos de f₀), com os valores reais:
// P = média de p = v·i; V_rms, I_rms; S = V_rms·I_rms; λ = P/S; na fundamental (os fasores de pico do Fourier, φ₁ = ∠V₁ − ∠I₁):
// P₁ = (V₁·I₁/2)·cos φ₁, Q₁ = (V₁·I₁/2)·sin φ₁ (positiva com a corrente atrasada). Em CC, P = média de v·i e P₁ = Q₁ = 0
// com um canal do passo fino no par, os dois no passo fino (como o Fourier mede um canal fino; o outro, o valor mantido em
// cada janela, como no desenho): P, V_rms e I_rms com a ondulação de chaveamento
function medePot1(F, par, M) {
  const fino = tipo(par.v) === "f" || tipo(par.i) === "f";
  const jv = janelaMed(F, par.v, M, fino); if (jv.erro) return jv;
  const ji = janelaMed(F, par.i, M, fino); if (ji.erro) return ji;
  if (jv.N !== ji.N || Math.abs(jv.dt - ji.dt) > 1e-12 * jv.dt)
    return { erro: tr("scope.med.e_pot_passos", { dtv: fmtDt(jv.dt), dti: fmtDt(ji.dt) }), N: jv.N, dt: jv.dt };
  const v = jv.x, i = ji.x, N = jv.N;
  let sp = 0, sv = 0, si = 0;
  for (let m = 0; m < N; m++) { sp += v[m] * i[m]; sv += v[m] * v[m]; si += i[m] * i[m]; }
  const Vr = Math.sqrt(sv / N), Ir = Math.sqrt(si / N), S = Vr * Ir, M1 = Object.assign({}, M, { esp: { aberto: false } });
  const zero = (x) => (Math.abs(x) <= 1e-9 * S ? 0 : x);   // o resíduo numérico (ex.: v e i em quadratura) vira 0
  const P = zero(sp / N), av = analisa(v, jv.dt, M1, [1]), ai = analisa(i, ji.dt, M1, [1]), hv = av.harm[0], hi = ai.harm[0];
  let P1 = NaN, Q1 = NaN, fi = NaN, semFund = false;
  if (hv && hi) {
    if (!av.semFund && !ai.semFund && hv[0] > 0 && hi[0] > 0 && isFinite(hv[1]) && isFinite(hi[1])) {
      fi = hv[1] - hi[1]; fi -= 360 * Math.round(fi / 360);
      const a = hv[0] * hi[0] / 2, r = fi * Math.PI / 180;
      P1 = zero(a * Math.cos(r)); Q1 = zero(a * Math.sin(r));
    } else { P1 = 0; Q1 = 0; semFund = true; }          // sem fundamental (CC, ou só o resíduo do passo: |P₁|, |Q₁| < 1 % de S)
  }
  return { P, Vr, Ir, S, fp: S > 0 ? P / S : NaN, P1, Q1, fi, semFund, N, dt: jv.dt, aprox: jv.aprox };
}
// com os prefixos do SI: 433.0 W, 1.250 kVA, 12.00 mA (4 algarismos)
function fmtSI(v, un) {
  if (v == null || !isFinite(v)) return "–";
  if (v === 0) return `0 ${un}`;
  const PRE = [[1e9, "G"], [1e6, "M"], [1e3, "k"], [1, ""], [1e-3, "m"], [1e-6, "µ"], [1e-9, "n"]], a = Math.abs(v);
  const [f, s] = PRE.find(([f]) => a >= f * 0.99995) || PRE[PRE.length - 1];
  return `${(v / f).toPrecision(4)} ${s}${un}`;
}
// as marcas do eixo da potência: todas com o mesmo prefixo (o do maior valor à vista) e o W: 0 W, 500 W, 1 kW, 1.5 kW
// os números de um eixo (o Y e os dois do XY), com as casas que o passo das marcas pede. Eram sempre 3: a corrente de um LED
// (0,2 mA, 0,4 mA…) virava "0", "0", "0.001", e 1000, 1020, 1040 viravam três "1.0k". Abaixo de 1 mili, com prefixo (200µ)
function marcasNum(vals) {
  const n = vals.filter((v) => v != null), M = Math.max(0, ...n.map(Math.abs)), passo = n.length > 1 ? Math.abs(n[1] - n[0]) : 0;
  const casas = (q) => { let d = 0; for (let x = q; d < 12 && (Math.round(x) < 1 || Math.abs(x - Math.round(x)) > 1e-3); x = q * 10 ** ++d); return d; };
  const [f, s] = M > 0 && M < 1e-3 ? [[1e-6, "µ"], [1e-9, "n"], [1e-12, "p"]].find(([g]) => M >= g * 0.9995) || [1e-12, "p"] : [1, ""];
  const um = (v) => {
    const [g, k] = (f === 1 && [[1e9, "G"], [1e6, "M"], [1e3, "k"]].find(([q]) => Math.abs(v) >= q && (!passo || passo >= q / 100))) || [f, s];
    if (!v || Math.abs(v) < passo * 1e-6) return "0";
    const q = passo ? +(v / g).toFixed(casas(passo / g)) : +(v / g).toPrecision(10);   // uma marca só (painel baixo): ela inteira
    return (g > 1 ? (passo ? (v / g).toFixed(Math.max(1, casas(passo / g))) : Number.isInteger(q) ? q.toFixed(1) : q) : q) + k;
  };
  return vals.map((v) => (v == null ? "" : um(v)));
}
// a largura (em px) do número mais comprido do eixo i, com a fonte dele
function larguraMarcas(u, vals, i) {
  u.ctx.font = u.axes[i].font[0];
  return Math.max(0, ...(vals || []).map((v) => u.ctx.measureText(v).width)) / (uPlot.pxRatio || 1);
}
// o espaço do eixo vertical: 64 px, e mais quando o número não cabe (−12.00025: o canvas cortava o começo, e a marca dizia
// 12.00025). A partir da 2ª passada do uPlot, fica como está (o espaço muda o gráfico, que muda as marcas)
function espacoY(u, vals, i, passada) {
  const e = u.axes[i];
  return passada > 1 ? e._size : Math.max(64, Math.ceil(larguraMarcas(u, vals, i) + e.ticks.size + e.gap + 1));
}
// a distância entre as marcas do eixo horizontal do XY: 50 px (a do uPlot), e mais quando os números encostariam
function distanciaX(u, i, min, max, dim) {
  const pede = ((max - min) * 50) / dim, d = 10 ** Math.floor(Math.log10(pede)), passo = [1, 2, 2.5, 5, 10].map((m) => m * d).find((q) => q >= pede * (1 - 1e-9));
  if (!(passo > 0) || !isFinite(passo)) return 50;
  const marcas = []; for (let k = Math.ceil(min / passo); k * passo <= max && marcas.length < 200; k++) marcas.push(k * passo);
  return Math.max(50, Math.ceil(larguraMarcas(u, marcasNum(marcas), i)) + 8);
}
function valoresW(u, vals) {
  const a = Math.max(0, ...vals.filter((v) => v != null).map(Math.abs));
  const [f, s] = [[1e9, "G"], [1e6, "M"], [1e3, "k"], [1, ""], [1e-3, "m"], [1e-6, "µ"]].find(([f]) => a >= f) || [1, ""];
  return vals.map((v) => (v == null ? "" : `${+(v / f).toPrecision(4)} ${s}W`));
}
function medePot(p) {
  const M = p.med, box = p.el.querySelector(".medicao"), el = box && box.querySelector(".med-pot");
  if (!el || !M.aberto || !M.pot.on) return;
  amostrasGat(p);
  const pares = paresDe(p), nomes = nomesPot(pares), ss = sinaisPot(p), manual = Array.isArray(M.pot.pares);
  const chave = JSON.stringify([M.t0, M.n, M.f0, pares, manual, ss, marcaDados(A), marcaDados(B),
                                A && A.meta.rotulo, B && B.meta.rotulo, A && A.ger, A && A.reduzida, runVivo(), temaAtual(), chaveGatMed(p)]);
  if (el.dataset.chave === chave) return;
  el.dataset.chave = chave;
  poeJanela(p);
  // os pares: as duas listas (v e i) de cada um, tirar, mais um e voltar aos automáticos
  const opcoes = (atual) => ss.map((c) => `<option value="${escH(c)}"${c === atual ? " selected" : ""}>${escH(rotulo(c))}</option>`).join("");
  let html = `<div class="pot-pares"><b>${escH(tr("scope.med.pot_pares"))}</b>` + pares.map((par, k) =>
    `<span class="pot-par" data-k="${k}"><i style="background:${corPot(k)}"></i>${htmlMat(nomes[k])}: <i>v</i> <select class="pot-v" title="${escH(tr("scope.med.t_pot_v"))}">${opcoes(par.v)}</select>` +
    ` <i>i</i> <select class="pot-i" title="${escH(tr("scope.med.t_pot_i"))}">${opcoes(par.i)}</select><button class="pot-rem" title="${escH(tr("scope.med.t_pot_rem"))}">✕</button></span>`).join("") +
    (ss.length ? `<button class="pot-add" title="${escH(tr("scope.med.t_pot_add"))}">${escH(tr("scope.med.pot_add"))}</button>` : "") +
    (manual ? `<button class="pot-auto" title="${escH(tr("scope.med.t_pot_auto"))}">${escH(tr("scope.med.pot_auto"))}</button>` : "") + "</div>";
  if (!ss.length) html += `<i>${escH(tr("scope.med.sem_sinais"))}</i>`;
  else if (!pares.length) html += `<i>${escH(tr("scope.med.pot_nenhum"))}</i>`;
  else {
    const th = (txt, sub, dica) => `<th title="${escH(tr(dica))}">${txt}${sub ? `<br><span>${sub}</span>` : ""}</th>`;
    html += `<div class="pot-tab"><table><thead><tr><th>${escH(tr("scope.med.pot_par"))}</th>` +
      th("<i>P</i>", escH(tr("scope.med.pot_media_p")), "scope.med.t_pot_P") + th(htmlMat("V_rms"), "", "scope.med.t_pot_rms") + th(htmlMat("I_rms"), "", "scope.med.t_pot_rms") +
      th("<i>S</i>", htmlMat("V_rms") + "·" + htmlMat("I_rms"), "scope.med.t_pot_S") + th("<i>λ</i>", "<i>P</i>/<i>S</i>", "scope.med.t_pot_fp") +
      th(htmlMat("P_1"), escH(tr("scope.med.pot_h1")), "scope.med.t_pot_P1") + th(htmlMat("Q_1"), escH(tr("scope.med.pot_h1")), "scope.med.t_pot_Q1") +
      th("<i>φ</i><sub>1</sub>", "∠V₁ − ∠I₁", "scope.med.t_pot_fi") + `<th>N<br><span>${escH(tr("scope.med.passo"))}</span></th></tr></thead><tbody>`;
    p.potRes = [];
    pares.forEach((par, k) => { for (const F of B ? [A, B] : [A]) {
      if (!grossa(F, par.v) || !grossa(F, par.i)) continue;
      const Mf = medDe(p, F), r = Mf ? medePot1(amostrasMed(p, F), par, Mf) : { erro: tr("scope.med.e_sem_disparo") }, suf = B ? (F === A ? " · A" : " · B") : "";
      p.potRes.push({ nome: nomes[k] + suf, par, F, r });
      const n = `<td${r.aprox ? ` title="${escH(tr("scope.med.t_aprox"))}"` : ""}>${r.aprox ? "≈ " : ""}${r.N || "–"}${r.dt ? ` <span>· ${fmtDt(r.dt)}</span>` : ""}</td>`;
      html += `<tr data-par="${k}" data-f="${F === A ? "A" : "B"}"><td class="nome-pot" title="${escH(`${rotulo(par.v)} · ${rotulo(par.i)}`)}"><i style="background:${corPot(k)}"></i>${htmlMat(nomes[k] + suf)}</td>`;
      const d1 = r.semFund ? ` title="${escH(tr("scope.med.t_pot_sem_fund"))}"` : "";   // P₁ = Q₁ = 0 e φ₁ –: sem fundamental
      html += r.erro ? `<td colspan="8" class="erro">${escH(r.erro)}</td>${n}</tr>`
        : `<td>${fmtSI(r.P, "W")}</td><td>${fmtSI(r.Vr, "V")}</td><td>${fmtSI(r.Ir, "A")}</td><td>${fmtSI(r.S, "VA")}</td><td>${isFinite(r.fp) ? r.fp.toPrecision(4) : "–"}</td>` +
          `<td${d1}>${fmtSI(r.P1, "W")}</td><td${d1}>${fmtSI(r.Q1, "VAr")}</td><td${d1}>${isFinite(r.fi) ? r.fi.toFixed(1) + "°" : "–"}</td>${n}</tr>`;
    } });
    html += "</tbody></table></div>";
  }
  el.innerHTML = html;
  const muda = (f) => { const lst = paresDe(p).map((x) => ({ v: x.v, i: x.i })); f(lst); M.pot.pares = lst; mudaMed(p); };
  el.querySelectorAll(".pot-par").forEach((sp) => { const k = +sp.dataset.k;
    sp.querySelector(".pot-v").onchange = (e) => muda((l) => { l[k].v = e.target.value; });
    sp.querySelector(".pot-i").onchange = (e) => muda((l) => { l[k].i = e.target.value; });
    sp.querySelector(".pot-rem").onclick = () => muda((l) => { l.splice(k, 1); }); });
  const add = el.querySelector(".pot-add");
  if (add) add.onclick = () => muda((l) => {               // a tensão e a corrente que ainda não estão num par (senão, as primeiras)
    const livre = (re) => ss.find((c) => re.test(c) && !l.some((x) => x.v === c || x.i === c)) || ss.find((c) => re.test(c));
    l.push({ v: livre(RE_V) || ss[0], i: livre(RE_I) || ss[Math.min(1, ss.length - 1)] }); });
  const auto = el.querySelector(".pot-auto");
  if (auto) auto.onclick = () => { M.pot.pares = null; mudaMed(p); };
}

// ---- espectro: barras dos harmônicos (CC, h = 1 … h máx) de cada sinal da tabela, pico; passar o mouse mostra os valores
function desenhaEspectro(p) {
  const M = p.med, cx = p.el.querySelector(".esp");
  p.el.querySelector(".m-esp").classList.toggle("ativo", M.esp.aberto);
  cx.style.display = M.aberto && M.esp.aberto ? "" : "none";
  if (!M.aberto || !M.esp.aberto) return;
  cx.querySelector(".m-hmax").value = M.esp.hmax; cx.querySelector(".m-log").checked = M.esp.log;
  cx.querySelector(".m-dec").value = M.esp.dec; cx.querySelector(".m-dec").disabled = !M.esp.log;
  const cv = cx.querySelector("canvas"), r = devicePixelRatio || 1, W = Math.max(200, cx.clientWidth), H = 270;
  cv.width = Math.round(W * r); cv.height = Math.round(H * r); cv.style.width = `${W}px`; cv.style.height = `${H}px`;
  const g = cv.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, W, H);
  const C = cores();
  g.font = "11px system-ui, sans-serif"; g.fillStyle = C.texto;
  const L = 64, R = 10, T = 10, Bm = 34, pw = W - L - R, ph = H - T - Bm, hmax = M.esp.hmax;
  const ls = (p.medRes || []).filter((x) => x.r.espec && !p.espFora.has(x.chave));
  let ymax = 0; for (const x of ls) for (const v of x.r.espec) if (v && v[0] > ymax) ymax = v[0];
  p.espGeo = null;
  if (!ls.length || !(ymax > 0)) { g.fillText(tr(ls.length ? "scope.esp.sem_valores" : "scope.esp.sem_sinal"), L, T + 16, W - L - 4); return; }
  // log: M.esp.dec décadas abaixo do maior; marcas em 1, 2 e 5 de cada década (rótulo em 2 e 5 quando cabe), para que
  // um fator 2 (ex.: 10 A no braço × 20 A na fase) se leia no eixo e não só pela altura da barra
  const log = M.esp.log, lo = log ? Math.log10(ymax) - M.esp.dec : 0, hi = log ? Math.log10(ymax) + 0.12 : ymax * 1.06;
  const yPos = (v) => T + ph * (1 - ((log ? Math.log10(Math.max(v, 10 ** lo)) : v) - lo) / (hi - lo));
  g.lineWidth = 1; g.textAlign = "right"; g.textBaseline = "middle";
  const marcas = [];                                    // [valor, linha principal, rótulo]
  if (log) {
    const rot25 = 0.301 * ph / (hi - lo) >= 13;         // 2 e 5 com rótulo se ficam a 13 px ou mais do vizinho
    for (let k = Math.floor(lo); k <= Math.ceil(hi); k++) for (const m of [1, 2, 5]) {
      const lv = Math.log10(m * 10 ** k); if (lv >= lo - 1e-9 && lv <= hi + 1e-9) marcas.push([m * 10 ** k, m === 1, m === 1 || rot25]);
    }
  } else {
    const passo = (() => { const b = 10 ** Math.floor(Math.log10(hi / 4)); return [1, 2, 5, 10].map((m) => m * b).find((q) => hi / q <= 6); })();
    for (let k = 0; k * passo <= hi; k++) marcas.push([k * passo, true, true]);
  }
  for (const [v, forte, rot] of marcas) {
    const y = Math.round(yPos(v)) + 0.5;
    g.strokeStyle = forte ? C.gradeForte : C.gradeFraca; g.beginPath(); g.moveTo(L, y); g.lineTo(L + pw, y); g.stroke();
    if (rot) { g.fillStyle = forte ? C.textoForte : C.textoFraco; g.fillText(fmtM(+v.toPrecision(3)), L - 6, y); }
  }
  const slot = pw / (hmax + 1), bw = Math.max(1, slot * 0.8 / ls.length);
  ls.forEach((x, k) => {
    g.fillStyle = x.se.cor;
    for (let h = 0; h <= hmax; h++) { const v = x.r.espec[h]; if (!v || !(v[0] > 0)) continue;
      const y = yPos(v[0]), x0 = L + h * slot + slot * 0.1 + k * bw; if (y < T + ph) g.fillRect(x0, y, bw, T + ph - y); }
  });
  g.strokeStyle = C.base; g.beginPath(); g.moveTo(L, T + ph + 0.5); g.lineTo(L + pw, T + ph + 0.5); g.stroke();
  g.fillStyle = C.texto; g.textAlign = "center"; g.textBaseline = "top";
  const passoH = [1, 2, 5, 10, 20, 50, 100, 200, 500].find((s) => s * slot >= 26) || 1000;
  for (let h = 0; h <= hmax; h += passoH) g.fillText(h ? String(h) : tr("scope.esp.cc"), L + (h + 0.5) * slot, T + ph + 4);
  const nomeH = tr(log ? "scope.esp.eixo_log" : "scope.esp.eixo", { f0: +M.f0 }), meio = Math.min(W - 4, g.measureText(nomeH).width) / 2;   // no celular, mais
  g.fillText(nomeH, Math.max(2 + meio, Math.min(L + pw / 2, W - 2 - meio)), T + ph + 19, W - 4);   // para a esquerda e apertado, para não sair cortado
  p.espGeo = { L, slot, hmax, T, ph, marcas: marcas.filter((m) => m[2]).map((m) => +m[0].toPrecision(3)), yPos };
}
function dicaEspectro(p, e) {
  const dica = p.el.querySelector(".esp-dica"), G = p.espGeo;
  const h = G ? Math.floor((e.offsetX - G.L) / G.slot) : -1;
  if (!G || h < 0 || h > G.hmax || e.offsetY > G.T + G.ph) { dica.style.display = "none"; return; }
  const ls = p.medRes.filter((x) => x.r.espec && !p.espFora.has(x.chave));
  dica.innerHTML = `<b>${h ? `h${h} · ${+(h * p.med.f0).toPrecision(6)} Hz` : escH(tr("scope.esp.cc_media"))}</b>` + ls.map((x) => {
    const v = x.r.espec[h], f1 = x.r.espec[1];
    const val = !v ? escH(tr("scope.esp.acima")) : h ? `${fmtM(v[0])} ∠ ${v[1].toFixed(1)}°${f1 && f1[0] > 0 ? ` · ${escH(tr("scope.esp.pct_h1", { p: fmtM(100 * v[0] / f1[0]) }))}` : ""}` : fmtM(x.r.media);
    return `<div><i style="background:${x.se.cor}"></i>${escH(x.nome)}: ${val}</div>`; }).join("");
  dica.style.display = "block";
  const cw = p.el.querySelector(".esp").clientWidth, dw = dica.offsetWidth;
  dica.style.left = `${Math.min(e.offsetX + 14, cw - dw - 4)}px`; dica.style.top = `${Math.max(0, e.offsetY - 10)}px`;
}
// o Combinar (Σ e x̄ ponto a ponto entre os sinais do painel) só faz sentido com 2 ou mais sinais: com menos, desligado e a
// dica diz por quê (Marcelo, 24/10: "x̄ média" num painel só com o i_L não mostrava nada e parecia um defeito)
function marcaComb(p) {
  const sel = p.el && p.el.querySelector(".m-comb"); if (!sel) return;
  const na = (F) => (F ? (p.sinais || []).filter((c) => grossa(F, c)).length : 0);   // os que a rodada A (ou a B) tem de fato
  const poucos = Math.max(na(A), na(B)) < 2;
  sel.disabled = poucos; sel.title = poucos ? tr("scope.med.t_combinar_poucos") : "";
}
function mudaMed(p, guarda = true) {                   // depois de mudar t₀, n, f₀ ou harmônicos
  if (p.med.aberto) amostrasGat(p);                    // o disparo de uma captura do Run: as amostras vêm do servidor
  const box = p.el.querySelector(".medicao"), M = p.med;
  box.style.display = M.aberto ? "" : "none";
  p.el.querySelector(".b-med").classList.toggle("ativo", M.aberto);
  box.classList.toggle("sem-fourier", !M.fourier);
  box.classList.toggle("com-pot", M.pot.on);            // a Potência usa a janela do Fourier (t₀, n, f₀), mesmo com ele desligado
  box.querySelectorAll(".m-modo").forEach((bt) => bt.classList.toggle("ativo", { fourier: M.fourier, ct: M.cur.on, cy: M.cur.yon, pot: M.pot.on }[bt.dataset.k]));
  if (M.aberto) { leituraCur(p); box.querySelector(".m-comb").value = M.comb || "nenhum"; marcaComb(p); }
  if (M.aberto && (M.fourier || M.pot.on)) {
    poeT0(p, true); box.querySelector(".m-n").value = M.n;
    box.querySelector(".m-f0").value = M.f0; box.querySelector(".m-hs").value = M.hs;
    for (const k of ["imp", "par"]) { box.querySelector(`.m-${k}`).checked = M[k].on; box.querySelector(`.m-${k}-n`).value = M[k].ate; }
  }
  if (M.aberto && M.fourier) { box.querySelector(".med-tab").dataset.chave = ""; mede(p); }
  if (M.aberto && M.pot.on) { box.querySelector(".med-pot").dataset.chave = ""; medePot(p); }
  if (p.u && assinaturaComb(seriesDe(p)) !== assinaturaComb(p.series)) criaGrafico(p);   // as curvas Σ(t)/x̄(t) entram ou saem
  else if (p.u) p.u.redraw(false, false);
  if (guarda) guardaLayout();                          // não durante a montagem: gravaria o layout pela metade
}
function intervaloMed(p, a, b) {                       // a, b em ms: começa em a, períodos inteiros de f₀ (pelo menos 1)
  const M = p.med; M.aberto = true;
  if (!M.pot.on) M.fourier = true;                       // escolher o intervalo é do Fourier (ou da Potência): liga se estava desligado
  M.doRun = false;
  M[gatOn(p) ? "tg" : "t0"] = Math.round(Math.min(a, b) * 1e3) / 1e3;   // no gatilho, a e b já são o tempo desde o disparo
  M.n = Math.max(1, Math.floor(Math.abs(b - a) * M.f0 / 1e3 + 1e-9));
  mudaMed(p);
}
function visivel(p) {
  if (p.u && p.u.scales.x.min != null) return [p.u.scales.x.min, p.u.scales.x.max];
  const t = A && A.dados.t; return t && t.length ? [t[0] * 1e3, t[t.length - 1] * 1e3] : [0, 1];
}
function caixaMed(p) {
  const box = document.createElement("div"); box.className = "medicao"; box.style.display = "none";
  // os textos que não mudam depois de montados levam data-tr*: o aplica() do maisim-i18n troca na hora, ao mudar o idioma
  box.innerHTML = `<div class="med-topo"><b title="${escH(tr("scope.med.t_titulo"))}" data-tr-title="scope.med.t_titulo" data-tr="scope.med.titulo">${escH(tr("scope.med.titulo"))}</b>
    <span class="med-modos" title="${escH(tr("scope.med.t_modos"))}" data-tr-title="scope.med.t_modos">
      <button class="m-modo" data-k="fourier" title="${escH(tr("scope.med.t_fourier"))}" data-tr-title="scope.med.t_fourier">Fourier</button><button
        class="m-modo" data-k="ct" title="${escH(tr("scope.med.t_ct"))}" data-tr-title="scope.med.t_ct" data-tr="scope.med.cursores">${escH(tr("scope.med.cursores"))} <i>t</i></button><button
        class="m-modo" data-k="cy" title="${escH(tr("scope.med.t_cy"))}" data-tr-title="scope.med.t_cy" data-tr="scope.med.cursores">${escH(tr("scope.med.cursores"))} <i>y</i></button><button
        class="m-modo" data-k="pot" title="${escH(tr("scope.med.t_potencia"))}" data-tr-title="scope.med.t_potencia" data-tr="scope.med.potencia">${escH(tr("scope.med.potencia"))}</button></span>
    <label class="m-comb-l" title="${escH(tr("scope.med.t_combinar"))}" data-tr-title="scope.med.t_combinar" data-tr="scope.med.combinar">${escH(tr("scope.med.combinar"))} <select class="m-comb"><option value="nenhum" data-tr="scope.med.c_nenhum">${escH(tr("scope.med.c_nenhum"))}</option><option value="ambos" data-tr="scope.med.c_ambos">${escH(tr("scope.med.c_ambos"))}</option><option value="soma" data-tr="scope.med.c_soma">${escH(tr("scope.med.c_soma"))}</option><option value="media" data-tr="scope.med.c_media">${escH(tr("scope.med.c_media"))}</option></select></label>
    <span class="med-dica" data-tr="scope.med.dica">${escH(tr("scope.med.dica"))}</span><button class="m-fecha" title="${escH(tr("scope.med.t_fecha"))}" data-tr-title="scope.med.t_fecha">✕</button></div>
    <div class="med-cab">
    <label>t₀ <input type="number" step="any" class="m-t0"> ms</label>
    <label data-tr="scope.med.periodos"><input type="number" step="1" min="1" class="m-n"> ${escH(tr("scope.med.periodos"))}</label>
    <label>f₀ <input type="number" step="any" min="0" class="m-f0"> Hz</label> <span class="med-jan"></span>
    <label class="so-fourier" data-tr="scope.med.harmonicos">${escH(tr("scope.med.harmonicos"))} <input type="text" class="m-hs" title="${escH(tr("scope.med.t_hs"))}" data-tr-title="scope.med.t_hs"></label>
    <label class="so-fourier" title="${escH(tr("scope.med.t_imp"))}" data-tr-title="scope.med.t_imp" data-tr="scope.med.imp"><input type="checkbox" class="m-imp"> ${escH(tr("scope.med.imp"))} <input type="number" min="1" max="199" step="1" class="m-imp-n"></label>
    <label class="so-fourier" title="${escH(tr("scope.med.t_par"))}" data-tr-title="scope.med.t_par" data-tr="scope.med.par"><input type="checkbox" class="m-par"> ${escH(tr("scope.med.par"))} <input type="number" min="2" max="200" step="1" class="m-par-n"></label>
    <button class="m-vis" title="${escH(tr("scope.med.t_vis"))}" data-tr-title="scope.med.t_vis" data-tr="scope.med.vis">${escH(tr("scope.med.vis"))}</button>
    <button class="m-esp so-fourier" title="${escH(tr("scope.med.t_esp"))}" data-tr-title="scope.med.t_esp" data-tr="scope.med.esp">${escH(tr("scope.med.esp"))}</button>
    </div>
    <div class="med-tab"></div><div class="med-pot"></div><div class="med-cur"></div>
    <div class="esp" style="display:none"><div class="esp-cab"><label data-tr="scope.med.ate_h">${escH(tr("scope.med.ate_h"))} <input type="number" min="1" max="1000" step="1" class="m-hmax"></label>
      <label title="${escH(tr("scope.med.t_log"))}" data-tr-title="scope.med.t_log"><input type="checkbox" class="m-log"> log</label>
      <label title="${escH(tr("scope.med.t_decadas"))}" data-tr-title="scope.med.t_decadas" data-tr="scope.med.decadas">${escH(tr("scope.med.decadas"))} <input type="number" min="1" max="8" step="1" class="m-dec"></label></div>
      <canvas></canvas><div class="esp-dica"></div></div>`;
  const M = p.med;
  box.querySelector(".m-esp").onclick = () => { M.esp.aberto = !M.esp.aberto; mudaMed(p); };
  box.querySelector(".m-comb").onchange = (e) => { M.comb = e.target.value; mudaMed(p); };
  box.querySelector(".m-hmax").onchange = (e) => { const v = Math.round(+e.target.value); if (v >= 1 && v <= 1000) M.esp.hmax = v; mudaMed(p); };
  box.querySelector(".m-log").onchange = (e) => { M.esp.log = e.target.checked; guardaLayout(); desenhaEspectro(p); };
  box.querySelector(".m-dec").onchange = (e) => { const v = Math.round(+e.target.value); if (v >= 1 && v <= 8) M.esp.dec = v; guardaLayout(); desenhaEspectro(p); };
  const cv = box.querySelector(".esp canvas");
  cv.addEventListener("mousemove", (e) => dicaEspectro(p, e));
  cv.addEventListener("mouseleave", () => { box.querySelector(".esp-dica").style.display = "none"; });
  box.querySelector(".m-t0").onchange = (e) => { const v = parseFloat(e.target.value); if (isFinite(v)) { M.doRun = false; M[gatOn(p) ? "tg" : "t0"] = Math.round((v + baseT0(p)) * 1e3) / 1e3; } mudaMed(p); };
  box.querySelector(".m-n").onchange = (e) => { const v = Math.round(+e.target.value); if (v >= 1) M.n = v; mudaMed(p); };
  box.querySelector(".m-f0").onchange = (e) => { const v = parseFloat(e.target.value); if (v > 0) M.f0 = v; mudaMed(p); };
  box.querySelector(".m-hs").onchange = (e) => { const v = e.target.value.trim(); if (!v || leHs(v)) M.hs = v; mudaMed(p); };
  for (const k of ["imp", "par"]) {
    box.querySelector(`.m-${k}`).onchange = (e) => { M[k].on = e.target.checked; mudaMed(p); };
    box.querySelector(`.m-${k}-n`).onchange = (e) => { const v = Math.round(+e.target.value); if (v >= 1 && v <= 200) { M[k].ate = v; M[k].on = true; } mudaMed(p); };
  }
  box.querySelector(".m-vis").onclick = () => { const [a, b] = visivel(p); intervaloMed(p, a, b); };
  box.querySelector(".m-fecha").onclick = () => { M.aberto = false; mudaMed(p); };
  // os modos (Marcelo, 23/10: "ora os Δ, ora o Fourier, ora os dois"): cada botão liga e desliga a sua parte
  box.querySelectorAll(".m-modo").forEach((bt) => bt.onclick = () => {
    const k = bt.dataset.k, C = M.cur;
    if (k === "fourier") M.fourier = !M.fourier;
    if (k === "pot") M.pot.on = !M.pot.on;
    // ao ligar: se a posição guardada está vazia ou fora do que está à vista (outra rodada, outro zoom), volta ao terço e aos dois terços
    const fora = (v, a, b) => v == null || !isFinite(v) || v < Math.min(a, b) || v > Math.max(a, b);
    if (k === "ct") { C.on = !C.on; firmaCur(p); const [a, b] = visivel(p); if (C.on && (fora(C.a, a, b) || fora(C.b, a, b))) { C.a = a + (b - a) / 3; C.b = a + 2 * (b - a) / 3; } }
    if (k === "cy") { C.yon = !C.yon; const mn = p.u ? p.u.scales.y.min : null, mx = p.u ? p.u.scales.y.max : null;
      if (C.yon && mn != null && (fora(C.ya, mn, mx) || fora(C.yb, mn, mx))) { C.ya = mn + (mx - mn) / 3; C.yb = mn + 2 * (mx - mn) / 3; } }
    mudaMed(p); });
  return box;
}
function faixaMed(u, p) {                              // gancho draw: faixa sombreada da janela de medição
  const M = p.med; if (!M || !M.aberto || !(M.fourier || M.pot.on)) return;
  const t0 = t0Med(p), a = u.valToPos(t0, "x", true), b = u.valToPos(t0 + M.n * 1e3 / M.f0, "x", true);
  const { left, top, width, height } = u.bbox, x0 = Math.max(left, a), x1 = Math.min(left + width, b);
  if (!(x1 > x0)) return;
  const g = u.ctx, r = devicePixelRatio || 1;
  const C = cores();
  g.save(); g.fillStyle = C.faixa; g.fillRect(x0, top, x1 - x0, height);
  g.strokeStyle = C.faixaBorda; g.lineWidth = r; g.setLineDash([4 * r, 3 * r]);
  for (const x of [a, b]) if (x >= left && x <= left + width) { g.beginPath(); g.moveTo(x, top); g.lineTo(x, top + height); g.stroke(); }
  g.restore();
}

// ---------------------------------------------------------------- cursores A e B (Marcelo, 23/10: "mostrar Δt e Δy, arrastar
// as pontas e medir de um ponto ao outro: tempos, frequências, amplitudes"). Pelo tempo (seguem o zoom), no layout do painel.
// Os valores são os reais: o que está desenhado, sem o ×k e o deslocamento da tela, interpolado entre as amostras
const curLigados = (p) => !!(p.med && p.med.aberto && p.med.cur.on && p.u);
const curYLigados = (p) => !!(p.med && p.med.aberto && p.med.cur.yon && p.u);
function valorEm(p, k, t) {                             // a série k do painel (1…) no instante t (ms), o valor real
  const x = p.u.data[0], y = p.u.data[k], se = p.series[k - 1];
  if (!x || !y || !x.length || !se || t < x[0] || t > x[x.length - 1]) return null;
  let lo = 0, hi = x.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (x[m] <= t) lo = m; else hi = m; }
  // no Comparar com instantes diferentes, a série tem vazios nos instantes da outra: a amostra válida mais próxima de cada lado
  const ok = (i) => y[i] != null && isFinite(y[i]);
  while (lo > 0 && !ok(lo)) lo--;
  while (hi < x.length - 1 && !ok(hi)) hi++;
  const y0 = ok(lo) ? y[lo] : null, y1 = ok(hi) ? y[hi] : null;
  // só um lado com amostra (fora do trecho desta gravação no Comparar): nada, a não ser em cima da própria amostra
  const em = (i) => Math.abs(x[i] - t) <= 1e-9 * Math.max(1, Math.abs(t));
  let v = y0 == null ? (y1 != null && em(hi) ? y1 : null) : y1 == null ? (em(lo) ? y0 : null) : x[hi] === x[lo] ? y0
    : se.degrau ? (t >= x[hi] ? y1 : y0)                 // degrau: o valor mantido, como no desenho
    : y0 + (y1 - y0) * (t - x[lo]) / (x[hi] - x[lo]);
  if (v == null) return null;
  v = (v - (se.desloc || 0)) / (se.ganho || 1);
  return se.soma && Math.abs(v) <= 1e-9 * (se.escala || 0) ? 0 : v;   // Σ: o resíduo numérico vira 0 (como na legenda)
}
// a tendência da bancada chega por pedaços (as colunas novas; i0 = 0 é a inteira): a mesma emenda do servidor
// (junta_tendencia, scope/publica.py); um pedaço fora de passo não entra, e a próxima inteira acerta (no máximo ~30 s)
function juntaTendencia(velha, nova) {
  if (!nova) return velha || null;
  const i0 = nova.i0 || 0;
  if (!i0) return nova;
  if (!velha || velha.versao !== nova.versao || velha.t0.length < i0) return velha || null;
  const n = nova.t0.length, out = { versao: nova.versao, largura: nova.largura, i0: 0,
    t0: velha.t0.slice(0, i0).concat(nova.t0), t1: velha.t1.slice(0, i0).concat(nova.t1) };
  for (const lado of ["min", "max"]) {
    const a = velha[lado] || {}, b = nova[lado] || {};
    out[lado] = {};
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)]))
      out[lado][k] = (a[k] ? a[k].slice(0, i0) : Array(i0).fill(null)).concat(b[k] || Array(n).fill(null));
  }
  return out;
}
// a duração de uma bancada (horas de simulação): 12,3 s · 5 min 07 s · 2 h 05 min
const fmtDur = (s) => (!isFinite(s) ? "–" : s < 60 ? `${+s.toPrecision(4)} s` : s < 3600 ? `${Math.floor(s / 60)} min ${String(Math.floor(s % 60)).padStart(2, "0")} s`
  : `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, "0")} min`);
// as marcas do tempo da sessão (a Rolagem) com o passo delas: depois de 1 h, "1 h 05 min" se repetia em marcas de 10 em 10 s
const fmtMarca = (s, passo) => (passo >= 60 || (Math.abs(s) < 60 && passo >= 0.01) ? fmtDur(s) : fmtInstante(s * 1e3, passo * 1e3));
const fmtT = (ms) => (ms == null || !isFinite(ms) ? "–" : Math.abs(ms) < 1 ? `${+(ms * 1e3).toPrecision(4)} µs` : `${+ms.toPrecision(5)} ms`);
const fmtF = (hz) => (!isFinite(hz) ? "–" : Math.abs(hz) >= 1e3 ? `${+(hz / 1e3).toPrecision(4)} kHz` : `${+hz.toPrecision(4)} Hz`);
function cursoresMed(u, p) {                           // gancho draw: as linhas, as etiquetas e as bolinhas nas curvas
  // p.u !== u: o desenho atrasado de um gráfico já refeito (as séries do painel são as do novo)
  if (p.u !== u || (!curLigados(p) && !curYLigados(p))) return;
  const M = p.med.cur, { left, top, width, height } = u.bbox, g = u.ctx, r = devicePixelRatio || 1, C = cores();
  g.save();
  if (curYLigados(p)) for (const [k, v] of [["C", M.ya], ["D", M.yb]]) {      // as horizontais: o nível na escala do gráfico
    if (v == null || !isFinite(v)) continue;
    const y = u.valToPos(v, "y", true); if (!(y >= top && y <= top + height)) continue;
    g.strokeStyle = C.faixaBorda; g.lineWidth = 1.2 * r; g.setLineDash([5 * r, 3 * r]);
    g.beginPath(); g.moveTo(left, y); g.lineTo(left + width, y); g.stroke(); g.setLineDash([]);
    g.fillStyle = C.faixaBorda; g.fillRect(left, y - 7 * r, 16 * r, 14 * r);
    g.fillStyle = "#fff"; g.font = `600 ${10 * r}px system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(k, left + 8 * r, y);
  }
  if (curLigados(p)) for (const [k, t] of [["A", curDe(p)[0]], ["B", curDe(p)[1]]]) {
    if (t == null || !isFinite(t)) continue;
    const x = u.valToPos(t, "x", true); if (!(x >= left && x <= left + width)) continue;
    g.strokeStyle = C.faixaBorda; g.lineWidth = 1.2 * r; g.setLineDash([5 * r, 3 * r]);
    g.beginPath(); g.moveTo(x, top); g.lineTo(x, top + height); g.stroke(); g.setLineDash([]);
    g.fillStyle = C.faixaBorda; g.fillRect(x - 8 * r, top, 16 * r, 14 * r);
    g.fillStyle = "#fff"; g.font = `600 ${10 * r}px system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(k, x, top + 7 * r);
    p.series.forEach((se, i) => { if (!u.series[i + 1].show) return; const v = valorEm(p, i + 1, t); if (v == null) return;
      const y = u.valToPos(v * (se.ganho || 1) + (se.desloc || 0), escalaDe(se), true);
      g.fillStyle = se.cor; g.beginPath(); g.arc(x, y, 3.5 * r, 0, 2 * Math.PI); g.fill(); });
  }
  g.restore();
  leituraCur(p);
}
function leituraCur(p) {                               // embaixo da tabela: t_A, t_B, Δt, 1/Δt e, por sinal, y(A), y(B), Δy, Δy/Δt
  const el = p.el && p.el.querySelector(".med-cur"); if (!el) return;
  const M = p.med.cur;
  const yHtml = curYLigados(p) ? `<div class="cur-dt cur-y"><span><b>C</b> ${fmtM(M.ya)}</span><span><b>D</b> ${fmtM(M.yb)}</span>` +
    `<span>Δ<i>y</i> = <b>${fmtM(M.yb - M.ya)}</b> <span class="sutil">${escH(tr("scope.med.na_escala"))}</span></span></div>` : "";
  const poe = (h) => { if (el._h !== h) { el._h = h; el.innerHTML = h; } };   // só quando muda (ao vivo, dá para selecionar e copiar)
  if (!curLigados(p)) { poe(yHtml); return; }
  const [ca, cb] = curDe(p), dt = cb - ca, mat = (s) => htmlMat(s);
  const linhas = p.series.map((se, i) => { if (!p.u.series[i + 1].show) return "";
    const ya = valorEm(p, i + 1, ca), yb = valorEm(p, i + 1, cb), dy = ya != null && yb != null ? yb - ya : null;
    return `<tr><td class="nome"><i style="background:${se.cor}"></i>${mat(se.rot)}</td><td>${fmtM(ya)}</td><td>${fmtM(yb)}</td><td><b>${fmtM(dy)}</b></td>` +
      `<td>${dy != null && dt ? fmtM(dy / dt) + " /ms" : "–"}</td></tr>`; }).join("");
  poe(`<div class="cur-dt"><span><b>A</b> ${fmtTP(p, ca)}</span><span><b>B</b> ${fmtTP(p, cb)}</span>` +
    `<span>Δ<i>t</i> = <b>${fmtT(dt)}</b></span><span>1/Δ<i>t</i> = <b>${fmtF(dt ? 1e3 / Math.abs(dt) : NaN)}</b></span></div>` +
    `<table><thead><tr><th>${escH(tr("scope.med.sinal"))}</th><th>y(A)</th><th>y(B)</th><th>Δy</th><th>Δy/Δt</th></tr></thead><tbody>${linhas}</tbody></table>` + yHtml);
}

// ---------------------------------------------------------------- painéis e seções
const MODOS_ZOOM = { xy: true, x: true, y: true };   // os modos (guardados no layout), na ordem da barra (Área, X, Y); os rótulos: scope.zm.xy, .x, .y
// ícones de corrente (ligado) e corrente partida (solto), desenhados para não depender de fonte de emoji
const svg = (d) => `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-3px">${d}</svg>`;
const ICONE_LIGADO = svg(`<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>`);
const ICONE_SOLTO = svg(`<path d="M18.8 12.3l1.7-1.7a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M5.2 11.7l-1.7 1.7a5 5 0 0 0 7 7l1.7-1.7"/><path d="M8 2v3M2 8h3M16 19v3M19 16h3"/>`);
const ICONE_TUDO = svg(`<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>`);           // ver tudo (os quatro cantos: enquadrar)
const ICONE_SETA = svg(`<path d="M6 9l6 6 6-6"/>`);                                    // recolher (▾) / abrir (▸, girada)
const ICONE_EXPANDE = svg(`<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>`);
const ICONE_VOLTA = svg(`<path d="M4 14h6v6M20 10h-6V4M14 10l7-7M3 21l7-7"/>`);
const dragDe = (modo) => ({ x: modo !== "y", y: modo !== "x", setScale: false, dist: 3 });

// acionamentos de uma rodada do /maisim/simu (meta.acionamentos: t em s, alvo, valor): linha vertical tracejada e o rótulo
function marcaAcionamentos(u) {
  const C = cores(), conjuntos = [[A, C.acA, C.acAtxt, ""], [B, C.acB, C.acBtxt, " · B"]];   // A em laranja; B em cinza
  const g = u.ctx, r = devicePixelRatio || 1, topo = u.bbox.top, base = u.bbox.top + u.bbox.height;
  conjuntos.forEach(([R, cor, corTxt, suf], k) => {
    const lst = (R && R.meta && R.meta.acionamentos) || []; if (!lst.length) return;
    g.save(); g.strokeStyle = cor; g.fillStyle = corTxt; g.lineWidth = r; g.setLineDash(k ? [2 * r, 3 * r] : [5 * r, 4 * r]);
    g.font = `${11 * r}px system-ui, sans-serif`; g.textBaseline = "top"; g.textAlign = "left";
    for (const q of lst) {
      const x = u.valToPos(q.t * 1e3, "x", true);
      if (!(x >= u.bbox.left && x <= u.bbox.left + u.bbox.width)) continue;
      g.beginPath(); g.moveTo(x, topo); g.lineTo(x, base); g.stroke();
      const rot = `${q.alvo.replace(/^CONST:/, "").replace(/^p:(.*)$/, 'p["$1"]')} = ${+Number(q.valor).toPrecision(4)}${suf}`;
      g.save(); g.setLineDash([]); g.fillText(rot, x + 3 * r, topo + (2 + 13 * k) * r); g.restore();
    }
    g.restore();
  });
}
// refazer o gráfico (tema, idioma) sem perder o que está na tela: com "Fixar eixos" ou "Pausar", as escalas de agora e,
// pausado, também os dados de agora (senão o gráfico novo pegava a escala automática e os dados mais novos)
function refazGrafico(p) {
  const u = p.u, sc = (k) => (u.scales[k].min != null ? { min: u.scales[k].min, max: u.scales[k].max } : null);
  criaGrafico(p, u && (fixar || pausado) && sc("x") ? { x: sc("x"), y: sc("y"), p: u.scales.p ? sc("p") : null, dados: pausado ? u.data : null } : null);
}
const fmtLegenda = (v) => (v == null || isNaN(v)) ? "–" : (Math.abs(v) >= 1000 ? v.toFixed(1) : +v.toPrecision(5));
const mostraSe = (p, se) => (se.soma || se.pot ? !(p.med.oculta && p.med.oculta[ocultaDe(se)]) : !p.espFora.has(chaveSe(se)));
// os eixos de um painel do tempo (o do tempo, o da esquerda e, com p(t) à vista, o da potência); marca p.eixoP
function eixosTempo(p, rotX) {
  // as curvas p(t): o eixo da direita, em W, só com alguma delas à vista (escondidas todas, o gráfico volta a um eixo só);
  // na cor da curva quando é uma só (um par; no Comparar, A e B têm a mesma cor)
  const potVis = p.series.filter((se) => se.pot && mostraSe(p, se)), corP = new Set(potVis.map((se) => se.cor));
  p.eixoP = potVis.length > 0;
  const axes = [{ label: rotX, stroke: cores().eixo, grid: { stroke: cores().grade }, ticks: { stroke: cores().grade } },
    { size: espacoY, stroke: cores().eixo, grid: { stroke: cores().grade }, ticks: { stroke: cores().grade }, values: (u, vals) => marcasNum(vals) }];
  if (p.eixoP) axes.push({ scale: "p", side: 1, size: 70, label: tr("scope.med.eixo_pot"), labelSize: 20, stroke: corP.size === 1 ? [...corP][0] : cores().eixo,
    grid: { show: false }, ticks: { stroke: cores().grade }, values: valoresW });
  return axes;
}
function criaGrafico(p, manter) {
  // o Medir aberto e o painel trocando entre o tempo da rodada e o tempo desde o disparo: o t₀, a janela e a tabela mudam
  // de referência (cada um guarda o seu: t0 e tg)
  if (p.med && p.med.aberto && p.medGat !== undefined && p.medGat !== gatOn(p)) setTimeout(() => { if (p.u) mudaMed(p, false); }, 0);
  if (p.med) p.medGat = gatOn(p);
  if (p.xy) return criaGraficoXY(p);                    // o painel XY: o seu desenho (as trajetórias), mais abaixo
  if (mostOn(p)) return criaMostrador(p);               // a bancada: o mostrador (uma tabela) e a rolagem (a tendência)
  if (rolOn(p)) return criaGraficoRol(p);
  if (gatOn(p)) return criaGraficoGat(p);               // o gatilho: as varreduras em volta do disparo, mais abaixo
  if (p.u) { p.u.destroy(); p.u = null; }
  p.area.innerHTML = "";
  avisaAmostragem(p);                                   // o aviso de amostragem lenta para um sinal digital (embaixo do gráfico)
  marcaComb(p);                                         // os sinais do painel mudaram: o Combinar acompanha
  if (!A || !p.sinais.length) { p.area.innerHTML = `<div class="vazio">${escH(tr(A ? "scope.p.vazio_sinais" : "scope.p.aguardando"))}</div>`; return; }
  p.series = seriesDe(p);
  p.semDados = false;
  if (!p.series.length) {                    // com dados chegando, não adianta remontar: marca para o redesenho não insistir
    p.semDados = !!(A && A.dados && A.dados.t && A.dados.t.length);
    p.area.innerHTML = `<div class="vazio">${escH(tr("scope.p.nao_existem"))}</div>`; return;
  }
  const fmt = fmtLegenda, mostra = (se) => mostraSe(p, se);
  const axes = eixosTempo(p, "t (ms)");
  const opts = {
    width: Math.max(200, p.el.clientWidth - 14), height: alturaDe(p),
    scales: Object.assign({ x: { time: false } }, temPot(p) ? { p: { auto: true } } : {}),
    series: [{ label: "t (ms)", value: (u, v) => v == null ? "–" : p.eixoT ? fmtInstante(v, (u.scales.x.max - u.scales.x.min) / 2000) : v.toFixed(4) }].concat(p.series.map((se) => ({
      label: se.rot, stroke: se.cor, width: se.largura || 1.3, dash: se.dash, points: { show: false }, spanGaps: !!uniao, scale: escalaDe(se),
      // um sinal escondido (na legenda ou com um clique no nome na tabela) fica fora do Σ, da x̄, do espectro e da escala:
      // a soma é a do que está à vista (Marcelo, 20/10: escondidos na legenda, o Σ somava os 20 sinais, os 600 V do V_dc junto)
      show: mostra(se),
      paths: se.degrau ? uPlot.paths.stepped({ align: 1 }) : undefined,
      // Σ: o resíduo numérico (va + vb + vc ~ 1e-13) é 0, pela escala das parcelas, como na tabela; p(t) com o W
      value: (u, v) => { const r = fmt(v == null || isNaN(v) ? v : se.soma && Math.abs(v) <= 1e-9 * (se.escala || 0) ? 0 : (v - se.desloc) / se.ganho);
        return se.pot && r !== "–" ? `${r} W` : r; } }))),     // valor real (sem ×k nem empilhamento)
    axes,
    // a sincronização entre painéis leva só o cursor (sem arrasto nem duplo clique): o zoom de cada painel é decidido aqui,
    // e só o eixo do tempo casa entre painéis (sem o eixo vertical, o arrasto vertical num painel não muda os outros)
    cursor: { sync: { key: "mmc", setSeries: false, scales: ["x", null], filters: { pub: (ev) => ev === "mousemove" || ev === "mouseenter" || ev === "mouseleave" } },
              drag: dragDe(p.modo), bind: { dblclick: () => null } },
    legend: { live: true },
    hooks: {
      setSelect: [(u) => {                   // fim de um arrasto: o retângulo vira a faixa de tempo e/ou a vertical deste painel
        if (p.arrastoMed) {                  // Shift + arrastar: intervalo de medição, sem zoom
          p.arrastoMed = false; const s = u.select, largura = s.width;      // u.select é zerado pelo setSelect abaixo
          const a = u.posToVal(s.left, "x"), b = u.posToVal(s.left + s.width, "x");
          u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
          if (largura > 2) intervaloMed(p, a, b);
          return;
        }
        const s = u.select, fazX = u.cursor.drag.x && s.width > 2, fazY = u.cursor.drag.y && s.height > 2;
        if (!fazX && !fazY) return;
        const xr = fazX ? [u.posToVal(s.left, "x"), u.posToVal(s.left + s.width, "x")] : null;
        const yr = fazY ? [u.posToVal(s.top + s.height, "y"), u.posToVal(s.top, "y")] : null;
        const pr = fazY && u.scales.p && u.scales.p.min != null ? [u.posToVal(s.top + s.height, "p"), u.posToVal(s.top, "p")] : null;   // o eixo da potência: o mesmo retângulo
        u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
        if (yr) p.yZoom = yr;
        if (pr && p.eixoP) p.pZoom = pr;                      // com o eixo da potência à vista (escondido, o zoom dele não muda)
        if (xr) mudaX(p, xr); else agenda([p]);
      }],
      draw: [(u) => faixaMed(u, p), (u) => cursoresMed(u, p), marcaAcionamentos],
      setCursor: [cursorTempo],              // o instante sob o cursor: marcado nos painéis XY
      setSeries: [(u, i) => {                // clique na legenda: a escala vertical refaz sem a escondida
        const se = i != null && p.series[i - 1];
        if (se && (se.soma || se.pot)) { (p.med.oculta = p.med.oculta || {})[ocultaDe(se)] = !u.series[i].show; guardaLayout();
          // a última p(t) escondida (ou a 1ª de volta): o eixo da potência sai (ou volta)
          if (se.pot && p.eixoP !== p.series.some((q, j) => q.pot && u.series[j + 1].show)) { setTimeout(() => { if (p.u === u) refazGrafico(p); }, 0); return; } }   // refaz: pausado e Fixar eixos continuam valendo
        else if (se) {                       // um sinal: entra ou sai do Σ, da x̄, da tabela e do espectro
          const ch = chaveSe(se), fora = !u.series[i].show;
          if (fora !== p.espFora.has(ch)) {
            if (fora) p.espFora.add(ch); else p.espFora.delete(ch);
            if (p.med && p.med.aberto) { setTimeout(() => { if (p.u === u) criaGrafico(p); }, 0); return; }   // as curvas Σ/x̄ mudam
          }
        }
        if (!sincronizando) agenda([p]);
      }],   // faixa da medição; acionamentos da rodada (MaiSim / simu)
    },
  };
  const iguais = manter && manter.dados && manter.dados.length === p.series.length + 1;   // pausado: os mesmos sinais, os dados de antes
  p.u = new uPlot(opts, iguais ? manter.dados : dadosPainel(p), p.area);
  eixoTLegivel(p);
  legendaMat(p);
  p.u.over.addEventListener("wheel", (e) => {          // zoom só com Ctrl: a roda sozinha rola a página
    if (!e.ctrlKey) return;
    e.preventDefault();
    const f = e.deltaY < 0 ? 0.8 : 1.25;
    if (e.shiftKey) {
      const zoom = (k) => { const v = p.u.posToVal(e.offsetY, k), mn = p.u.scales[k].min, mx = p.u.scales[k].max; return [v - (v - mn) * f, v + (mx - v) * f]; };
      p.yZoom = zoom("y"); if (p.eixoP && p.u.scales.p && p.u.scales.p.min != null) p.pZoom = zoom("p");   // os dois eixos, em volta do mesmo ponto
      agenda([p]);
    } else {
      const xv = p.u.posToVal(e.offsetX, "x"), mn = p.u.scales.x.min, mx = p.u.scales.x.max;
      if (runVivo()) { const w = escalaVizinha(mx - mn, e.deltaY < 0 ? -1 : 1); mudaX(p, [0, w]); return; }   // o Run: a escala ao lado
      mudaX(p, [xv - (xv - mn) * f, xv + (mx - xv) * f]);
    }
  }, { passive: false });
  p.u.over.addEventListener("dblclick", (e) => { if (!perto(e)) reseta(p); });   // dois arrastos rápidos numa linha não resetam
  // os cursores: arrastar perto de uma linha (±6 px) a move (no lugar do zoom); perto, o ponteiro vira ↔
  const perto = (e) => { if (e.shiftKey) return null; const M = p.med.cur, ds = [];
    if (curLigados(p)) { const [ca, cb] = curDe(p); ds.push(["a", Math.abs(p.u.valToPos(ca, "x") - e.offsetX)], ["b", Math.abs(p.u.valToPos(cb, "x") - e.offsetX)]); }
    if (curYLigados(p)) ds.push(["ya", Math.abs(p.u.valToPos(M.ya, "y") - e.offsetY)], ["yb", Math.abs(p.u.valToPos(M.yb, "y") - e.offsetY)]);
    const m = ds.sort((x, y) => x[1] - y[1])[0]; return m && m[1] <= 6 ? m[0] : null; };
  p.u.over.addEventListener("mousemove", (e) => { if (p.arrastaCur) return; const k = perto(e); p.u.over.style.cursor = !k ? "" : k[0] === "y" ? "ns-resize" : "ew-resize"; });
  p.u.over.addEventListener("mousedown", (e) => {
    const k = e.button === 0 && perto(e); if (!k) return;
    e.preventDefault(); e.stopImmediatePropagation(); p.arrastaCur = k;
    if (k[0] !== "y") firmaCur(p);                     // o Run: os dois cursores com o fim de agora (o arrasto mexe num só)
    const caixa = p.u.over.getBoundingClientRect();
    const move = (ev) => { if (!p.u) return; if (k[0] !== "y") firmaCur(p);   // o Run andou no meio do arrasto: o fim de agora
      p.med.cur[k] = k[0] === "y" ? p.u.posToVal(Math.max(0, Math.min(caixa.height, ev.clientY - caixa.top)), "y")
      : p.u.posToVal(Math.max(0, Math.min(caixa.width, ev.clientX - caixa.left)), "x"); p.u.redraw(false, false); };
    const solta = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", solta); p.arrastaCur = null; guardaLayout(); };
    window.addEventListener("mousemove", move); window.addEventListener("mouseup", solta);
  }, true);
  p.u.over.addEventListener("mousedown", (e) => {     // Shift: o arrasto escolhe o intervalo de medição (só no tempo)
    if (!e.shiftKey || e.button !== 0) return;
    p.arrastoMed = true; p.u.cursor.drag.x = true; p.u.cursor.drag.y = false;
    window.addEventListener("mouseup", () => setTimeout(() => {
      p.arrastoMed = false; if (p.u) { p.u.cursor.drag.x = p.modo !== "y"; p.u.cursor.drag.y = p.modo !== "x"; }
    }, 0), { once: true });
  }, true);
  if (!manter) { atualiza(p); return; }
  sincronizando = true; poeEixoT(p, manter.x.min, manter.x.max); p.u.setScale("x", manter.x); if (manter.y) p.u.setScale("y", manter.y); if (manter.p && p.u.scales.p) p.u.setScale("p", manter.p); sincronizando = false;
  if (p.med && p.med.aberto && p.med.fourier) mede(p);
  if (p.med && p.med.aberto && p.med.pot.on) medePot(p);
}

function montaMenu(p) {
  const menu = document.createElement("div"); menu.className = "menu";
  // em cima: a busca (baixa) e o × que fecha
  const topo = document.createElement("div"); topo.className = "menu-topo";
  const busca = document.createElement("input"); busca.type = "search"; busca.className = "busca"; busca.placeholder = tr("scope.p.busca");
  const fecha = document.createElement("button"); fecha.className = "menu-fecha"; fecha.type = "button"; fecha.title = tr("scope.p.fechar_esc"); fecha.textContent = "×";
  fecha.onclick = () => menu.remove();
  busca.addEventListener("keydown", (e) => { if (e.key === "Escape") { if (busca.value) { busca.value = ""; desenha(); } else menu.remove(); } });
  topo.append(busca, fecha);
  const lista = document.createElement("div");
  menu.append(topo, lista);
  let aberta = null;                                     // o sinal com a paleta de cores aberta
  const paletaHTML = (canal, idx) => { const atual = corDoSinal(canal, idx);
    return `<div class="paleta" data-c="${escH(canal)}">${CLASSICAS.map(([n, c]) => `<button class="amostra${c === atual ? " atual" : ""}" data-cor="${c}" style="background:${c}" title="${escH(tr(`scope.cor.${n}`))} ${c}"></button>`).join("")}
      <span class="paleta-hex"><input class="hex" value="${atual}" maxlength="7" spellcheck="false" title="${escH(tr("scope.p.t_hex"))}"><input type="color" class="livre" value="${atual}" title="${escH(tr("scope.p.t_livre"))}">
      <button class="padrao" title="${escH(tr("scope.p.t_padrao"))}">${escH(tr("scope.p.padrao"))}</button></span>
      <span class="espessuras" title="${escH(tr("scope.p.t_espessura"))}">${escH(tr("scope.p.linha"))} ${ESPESSURAS.map((w) => `<button class="espessura${w === espessuraDoSinal(canal) ? " atual" : ""}" data-w="${w}" title="${escH(tr(w === 1.3 ? "scope.p.w_normal" : w < 1.3 ? "scope.p.w_fina" : w < 3 ? "scope.p.w_grossa" : "scope.p.w_mais"))} (${w} px)"><i style="height:${w}px;background:${atual}"></i></button>`).join("")}</span>
      <span class="tracos" title="${escH(tr("scope.p.t_traco"))}">${escH(tr("scope.p.traco"))} ${Object.entries(TRACOS).map(([t, d]) => `<button class="traco${t === tracoDoSinal(canal) ? " atual" : ""}" data-t="${t}" title="${escH(tr(`scope.traco.${t}`))}"><svg viewBox="0 0 24 6" width="24" height="6"><line x1="1" y1="3" x2="23" y2="3" stroke="${atual}" stroke-width="2"${d ? ` stroke-dasharray="${d.map((x) => x * 0.6).join(" ")}"` : ""}/></svg></button>`).join("")}</span></div>`; };
  const desenha = () => {
    const q = busca.value.toLowerCase(); let html = "", grupo = "";
    for (const c of catalogo()) {
      const alvo = `${c.grupo} ${c.rotulo} ${c.canal}`.toLowerCase();   // o nome cru: "v_o" acha; "vo" também (sem o _)
      if (q && !alvo.includes(q) && !alvo.replace(/_/g, "").includes(q.replace(/_/g, ""))) continue;
      if (c.grupo !== grupo) { grupo = c.grupo; html += `<h4>${escH(grupo)}</h4>`; }
      const marc = p.sinais.includes(c.canal);   // o nome do canal vem da rodada e o ganho, do layout (até de um .scope.json): escapados
      html += `<div class="item"><label><input type="checkbox" data-c="${escH(c.canal)}" ${marc ? "checked" : ""}> ${htmlMat(c.rotulo)}` +
              (c.tipo === "f" ? ` <span class="fino">${escH(tr("scope.p.fino"))}</span>` : "") + "</label>" +
              (marc ? `<button class="cor-sinal" data-c="${escH(c.canal)}" style="background:${corDoSinal(c.canal, p.sinais.indexOf(c.canal))}" title="${escH(tr("scope.p.t_cor"))}"></button>` +
                      `<button class="abre-paleta${aberta === c.canal ? " aberta" : ""}" data-c="${escH(c.canal)}" title="${escH(tr(aberta === c.canal ? "scope.p.recolher" : "scope.p.t_abre"))}">${ICONE_SETA}</button>` +
                      `<span class="x">×</span><input type="number" step="any" class="ganho" data-c="${escH(c.canal)}" value="${escH((p.ganhos || {})[c.canal] || 1)}"
                 title="${escH(tr("scope.p.t_ganho"))}">` : "") + "</div>" +
              (marc && aberta === c.canal ? paletaHTML(c.canal, p.sinais.indexOf(c.canal)) : "");
    }
    lista.innerHTML = html || `<i>${escH(tr("scope.p.nenhum_sinal"))}</i>`;
    lista.querySelectorAll("input[type=checkbox]").forEach((ck) => ck.onchange = () => {
      const c = ck.dataset.c;
      p.sinais = ck.checked ? p.sinais.concat(c) : p.sinais.filter((x) => x !== c);
      if (!ck.checked && p.ganhos) delete p.ganhos[c];
      guardaLayout(); criaGrafico(p); desenha();
    });
    // a bolinha da cor ou a setinha ao lado: abre e recolhe a paleta do sinal (cor, espessura, traço)
    lista.querySelectorAll("button.cor-sinal, button.abre-paleta").forEach((b) => b.onclick = (ev) => { ev.preventDefault(); aberta = aberta === b.dataset.c ? null : b.dataset.c; desenha(); });
    const escolhe = (canal, cor) => { poeCorSinal(canal, cor); desenha(); };
    lista.querySelectorAll(".paleta").forEach((pl) => {
      const canal = pl.dataset.c;
      pl.querySelectorAll("button.amostra").forEach((b) => b.onclick = () => escolhe(canal, b.dataset.cor));
      pl.querySelector("button.padrao").onclick = () => escolhe(canal, null);
      pl.querySelectorAll("button.espessura").forEach((b) => b.onclick = () => { poeEspessuraSinal(canal, +b.dataset.w); desenha(); });
      pl.querySelectorAll("button.traco").forEach((b) => b.onclick = () => { poeTracoSinal(canal, b.dataset.t); desenha(); });
      pl.querySelector("input.livre").onchange = (ev) => escolhe(canal, corValida(ev.target.value));
      const hx = pl.querySelector("input.hex");
      hx.onkeydown = (ev) => { if (ev.key !== "Enter") return; const c = corValida(hx.value.trim()); hx.classList.toggle("ruim", !c); if (c) escolhe(canal, c); };
    });
    lista.querySelectorAll("input.ganho").forEach((gi) => gi.onchange = () => {
      const k = parseFloat(gi.value); p.ganhos = p.ganhos || {};
      if (!isFinite(k) || k === 0 || k === 1) { delete p.ganhos[gi.dataset.c]; gi.value = 1; } else p.ganhos[gi.dataset.c] = k;
      guardaLayout(); criaGrafico(p);
    });
  };
  busca.oninput = desenha; desenha();
  return menu;
}

// ---- arrastar e soltar: a alça ⠿ de um painel leva-o para antes/depois de outro painel ou para o início de uma seção
let arrastando = null;
function reordenaDOM() { const c = $("paineis"); for (const x of itens) c.appendChild(x.el); marcaSecoesVazias(); setTimeout(redimensiona, 0); }
function move(p, alvo, depois) {
  if (p === alvo) return;
  itens = itens.filter((x) => x !== p);
  const k = itens.indexOf(alvo);
  itens.splice(k + (depois ? 1 : 0), 0, p);
  abreSecaoDe(p); reordenaDOM(); guardaLayout();
}
function limpaAlvos() { document.querySelectorAll(".alvo-antes, .alvo-depois, .alvo-fim").forEach((e) => e.classList.remove("alvo-antes", "alvo-depois", "alvo-fim")); }
// a seção pela alça ⠿ (pedido de Marcelo, 19/10): vai com os painéis dela para antes de outra seção, ou para o fim
let arrastandoSecao = null;
function blocoDe(s) { const k = itens.indexOf(s); let f = k + 1; while (f < itens.length && itens[f].tipo === "painel") f++; return itens.slice(k, f); }
function moveSecao(s, antes) {
  const bloco = blocoDe(s);
  if (antes && bloco.includes(antes)) return;
  itens = itens.filter((x) => !bloco.includes(x));
  itens.splice(antes ? itens.indexOf(antes) : itens.length, 0, ...bloco);
  reordenaDOM(); guardaLayout();
}
// onde a seção arrastada cai: antes da primeira seção (à vista) cujo meio está abaixo do mouse; nenhuma = no fim
function secaoAbaixo(y, els) {
  for (const [s, el] of els) { if (s === arrastandoSecao) continue; const r = el.getBoundingClientRect(); if (r.height && y < r.top + r.height / 2) return [s, el]; }
  return null;
}
(() => {
  const c = $("paineis");
  const alvo = (e) => secaoAbaixo(e.clientY, itens.filter((x) => x.tipo === "secao" && !x.el.classList.contains("oculto")).map((x) => [x, x.el]));
  c.addEventListener("dragover", (e) => {
    if (!arrastandoSecao) return; e.preventDefault();
    const a = alvo(e); limpaAlvos(); if (a) a[1].classList.add("alvo-antes"); else c.classList.add("alvo-fim");
  });
  c.addEventListener("dragleave", (e) => { if (arrastandoSecao && !c.contains(e.relatedTarget)) limpaAlvos(); });
  c.addEventListener("drop", (e) => {
    if (!arrastandoSecao) return; e.preventDefault();
    const s = arrastandoSecao, a = alvo(e); limpaAlvos(); moveSecao(s, a ? a[0] : null);
  });
})();
function abreSecaoDe(p) {                    // um painel que chega numa seção recolhida (arrastado, + Painel) a abre
  const g = grupos().find((x) => x.ps.includes(p));
  if (g && g.s && g.s.recolhida) { g.s.recolhida = false; marcaRecolhida(g.s); }
}
function marcaRecolhida(s) {
  s.el.classList.toggle("recolhida", !!s.recolhida);
  const b = s.el.querySelector(".b-rec"); b.title = tr(s.recolhida ? "scope.s.t_abrir" : "scope.s.t_recolher");
  b.setAttribute("aria-expanded", String(!s.recolhida));
}
function marcaRecolhido(p) {
  p.el.classList.toggle("recolhido", !!p.recolhido);
  const b = p.el.querySelector(".cab .b-rec"); b.title = tr(p.recolhido ? "scope.p.t_abrir" : "scope.p.t_recolher");
  b.setAttribute("aria-expanded", String(!p.recolhido));
}
// expandir: o painel ocupa a janela (no simu, a doca do scope); Esc, o botão ou um clique fora volta
let expandido = null;
function alturaDe(p) {
  if (!p.expandido) return p.altura || 220;
  const extra = p.u ? p.u.root.offsetHeight - p.u.height : 48;            // legenda do uPlot
  const med = p.el.querySelector(".medicao"), mh = med && med.offsetParent ? med.offsetHeight : 0;
  return Math.max(220, p.el.clientHeight - p.area.offsetTop - extra - mh - 16);
}
function marcaExpande(p) {
  const b = p.el.querySelector(".b-exp"); b.innerHTML = p.expandido ? ICONE_VOLTA : ICONE_EXPANDE;
  b.title = tr(p.expandido ? "scope.p.t_voltar" : "scope.p.t_expandir");
}
function expande(p, sim) {
  if (sim && expandido && expandido !== p) expande(expandido, false);
  if (!sim && !p.expandido) return;
  p.expandido = !!sim; expandido = sim ? p : null;
  const esq = parseFloat(getComputedStyle(document.body).paddingLeft) || 0;     // o trilho do MaiSim, se houver
  p.el.style.left = sim ? `${esq + 10}px` : "";
  p.el.classList.toggle("expandido", !!sim); document.body.classList.toggle("com-expandido", !!sim);
  $("fundo-exp").hidden = !sim; marcaExpande(p);
  document.querySelectorAll(".menu").forEach((m) => m.remove());
  const ajusta = () => { if (p.u) p.u.setSize({ width: Math.max(200, p.el.clientWidth - 14), height: alturaDe(p) }); if (p.med.aberto && p.med.esp.aberto) desenhaEspectro(p); };
  ajusta(); setTimeout(ajusta, 0);                       // a 2ª vez com a legenda já no tamanho novo
  if (!sim) setTimeout(() => p.el.scrollIntoView({ block: "nearest" }), 0);
}
function alvoDeSoltura(el, item) {
  el.addEventListener("dragover", (e) => {
    if (!arrastando || arrastando === item) return;
    e.preventDefault();
    const r = el.getBoundingClientRect();
    const depois = item.tipo === "secao" || ((item.largura || 1) > 1 ? e.clientX > r.left + r.width / 2 : e.clientY > r.top + r.height / 2);
    limpaAlvos(); el.classList.add(depois ? "alvo-depois" : "alvo-antes");
  });
  el.addEventListener("dragleave", () => el.classList.remove("alvo-antes", "alvo-depois"));
  el.addEventListener("drop", (e) => {
    if (!arrastando) return;
    e.preventDefault();
    const depois = el.classList.contains("alvo-depois");
    limpaAlvos(); move(arrastando, item, depois); arrastando = null;
  });
}
// seção: título editável; "+ Painel" põe um painel no fim dela; ✕ tira só o título (os painéis ficam na seção de cima)
function marcaSecoesVazias() {
  itens.forEach((x, k) => { if (x.tipo === "secao") x.el.classList.toggle("vazia", !(itens[k + 1] && itens[k + 1].tipo === "painel")); });
}
function adicionaSecao(titulo, posicao, recolhida) {
  const s = { tipo: "secao", titulo, recolhida: !!recolhida };
  const el = document.createElement("div"); el.className = "secao";
  el.innerHTML = `<span class="b-arrasta" draggable="true" title="${escH(tr("scope.s.t_arrasta"))}" data-tr-title="scope.s.t_arrasta">⠿</span><button class="b-rec">${ICONE_SETA}</button>
    <input class="titulo-secao" type="text" title="${escH(tr("scope.p.t_titulo"))}" data-tr-title="scope.p.t_titulo"><span class="n-rec"></span><button class="b-mais" title="${escH(tr("scope.s.t_mais"))}" data-tr-title="scope.s.t_mais" data-tr="scope.h.painel">${escH(tr("scope.h.painel"))}</button>
    <button class="b-rem" title="${escH(tr("scope.s.t_rem"))}" data-tr-title="scope.s.t_rem">✕</button><span class="dica" data-tr="scope.s.dica">${escH(tr("scope.s.dica"))}</span>`;
  s.el = el;
  const tit = el.querySelector(".titulo-secao"); tit.value = titulo;
  tit.onchange = () => { s.titulo = tit.value; s.autoTit = null; guardaLayout(); };
  el.querySelector(".b-mais").onclick = () => {
    let k = itens.indexOf(s) + 1; while (k < itens.length && itens[k].tipo === "painel") k++;
    abreSecaoDe(adicionaPainel({ titulo: tr("scope.novo_painel"), sinais: [] }, k)); guardaLayout();   // o título novo: no idioma de agora (vira do usuário)
  };
  // apagar pede confirmação (Marcelo, 23/10: "sempre bom pedir confirmação"), a não ser numa seção vazia
  el.querySelector(".b-rem").onclick = async () => {
    const k = itens.indexOf(s), dela = []; for (let i = k + 1; i < itens.length && itens[i].tipo !== "secao"; i++) dela.push(itens[i]);
    if (dela.length && !(await pergunta({ titulo: tr("scope.q.apaga_secao", { titulo: s.titulo }), ok: tr("scope.q.apaga_secao_ok"), perigo: true,
      texto: tr("scope.q.apaga_secao_texto", { n: dela.length }) }))) return;
    el.remove(); itens = itens.filter((x) => x !== s); marcaSecoesVazias(); guardaLayout(); };
  el.querySelector(".b-rec").onclick = () => { s.recolhida = !s.recolhida; marcaRecolhida(s); guardaLayout(); };
  const alca = el.querySelector(".b-arrasta");
  alca.addEventListener("dragstart", (e) => { arrastandoSecao = s; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", "secao");
    e.dataTransfer.setDragImage(el, 20, 12); blocoDe(s).forEach((x) => x.el.classList.add("arrastando")); });
  alca.addEventListener("dragend", () => { arrastandoSecao = null; document.querySelectorAll(".arrastando").forEach((x) => x.classList.remove("arrastando")); limpaAlvos(); });
  marcaRecolhida(s);
  alvoDeSoltura(el, s);
  if (posicao == null) { $("paineis").appendChild(el); itens.push(s); } else { itens.splice(posicao, 0, s); reordenaDOM(); }
  marcaSecoesVazias();
  return s;
}
function menuY(p) {
  const m = document.createElement("div"); m.className = "menu menu-y";
  const [a, b] = p.yFixo || (p.u && p.u.scales.y.min != null ? [p.u.scales.y.min, p.u.scales.y.max] : [0, 1]);
  // com as curvas p(t), o eixo da potência (à direita) também: em branco, automático
  const comP = temPot(p);
  m.innerHTML = `<b>${escH(tr("scope.p.y_titulo"))}</b><label>${escH(tr("scope.p.y_max"))} <input type="number" step="any" class="y-max"></label>
    <label>${escH(tr("scope.p.y_min"))} <input type="number" step="any" class="y-min"></label>` +
    (comP ? `<b class="y-pot" title="${escH(tr("scope.p.t_y_pot"))}">${escH(tr("scope.p.y_pot"))}</b><label>${escH(tr("scope.p.y_max"))} <input type="number" step="any" class="p-max" placeholder="${escH(tr("scope.p.y_auto_ph"))}"></label>
    <label>${escH(tr("scope.p.y_min"))} <input type="number" step="any" class="p-min" placeholder="${escH(tr("scope.p.y_auto_ph"))}"></label>` : "") +
    `<div><button class="y-ok">${escH(tr("scope.p.y_ok"))}</button> <button class="y-auto">${escH(tr("scope.p.y_auto"))}</button></div>`;
  m.querySelector(".y-max").value = +b.toPrecision(6); m.querySelector(".y-min").value = +a.toPrecision(6);
  if (comP && p.pFixo) { m.querySelector(".p-max").value = +p.pFixo[1].toPrecision(6); m.querySelector(".p-min").value = +p.pFixo[0].toPrecision(6); }
  m.querySelector(".y-ok").onclick = () => {
    const lo = parseFloat(m.querySelector(".y-min").value), hi = parseFloat(m.querySelector(".y-max").value);
    if (!(hi > lo)) { m.querySelector(".y-max").focus(); return; }
    let pf = null;
    if (comP) {                                          // os dois em branco: o eixo da potência fica automático
      const tx = (k) => m.querySelector(k).value.trim(), plo = parseFloat(tx(".p-min")), phi = parseFloat(tx(".p-max"));
      if (tx(".p-min") || tx(".p-max")) { if (!(phi > plo)) { m.querySelector(".p-max").focus(); return; } pf = [plo, phi]; }
    } else pf = p.pFixo || null;                         // sem a Potência agora: o que estava guardado fica
    p.yFixo = [lo, hi]; p.pFixo = pf; p.yZoom = null; p.pZoom = null; marcaY(p); guardaLayout(); atualiza(p); m.remove();
  };
  m.querySelector(".y-auto").onclick = () => { p.yFixo = null; p.pFixo = null; p.yZoom = null; p.pZoom = null; marcaY(p); guardaLayout(); atualiza(p); m.remove(); };
  m.addEventListener("keydown", (e) => { if (e.key === "Enter") m.querySelector(".y-ok").click(); });
  return m;
}
function marcaY(p) { const b = p.el.querySelector(".b-y"); b.classList.toggle("ativo", !!p.yFixo);
  b.title = (p.yFixo ? tr("scope.p.t_y_fixo", { min: p.yFixo[0], max: p.yFixo[1] }) : tr("scope.p.t_y")) + (p.pFixo ? " · " + tr("scope.p.t_y_fixo_pot", { min: p.pFixo[0], max: p.pFixo[1] }) : ""); }
function marcaZoom(p) {
  p.el.querySelectorAll(".b-zm").forEach((b) => b.classList.toggle("ativo", b.dataset.m === p.modo));
  const b = p.el.querySelector(".b-solto");
  b.classList.toggle("solto", !!p.solto);
  b.innerHTML = p.solto ? ICONE_SOLTO : ICONE_LIGADO;
  b.title = tr(p.solto ? "scope.p.t_solto" : "scope.p.t_ligado");
}
const ALTURAS = [[220, "baixa"], [340, "media"], [460, "alta"]];                // o rótulo: scope.p.h_<id>
const LARGURAS = [[1, null], [1.5, "2/3"], [2, "1/2"], [3, "1/3"]];             // null: "linha inteira" (scope.p.l_inteira)
const LARGURAS_OK = [1, 1.2, 1.5, 2, 3];                // 6/largura colunas da grade de 6: inteira, 5/6, 2/3, 1/2, 1/3
const alturaOk = (h) => Number.isFinite(+h) ? Math.round(Math.min(1000, Math.max(140, +h))) : 220;
// esticar o painel pelo canto (Marcelo, 22/10: em vez de só 1, 2 ou 3 por linha): a altura acompanha o mouse; a largura
// anda de coluna em coluna da grade de 6, para os painéis continuarem alinhados; o gráfico se refaz no tamanho ao soltar
function alcaEstica(p) {
  const h = p.el.querySelector(".b-alca");
  h.onpointerdown = (ev) => {
    if (p.expandido || ev.button !== 0) return;
    ev.preventDefault(); ev.stopPropagation(); h.setPointerCapture(ev.pointerId);
    const grade = $("paineis"), gap = parseFloat(getComputedStyle(grade).columnGap) || 10, col = (grade.clientWidth + gap) / 6;
    const x0 = ev.clientX, y0 = ev.clientY, w0 = p.el.offsetWidth, h0 = alturaDe(p);
    p.el.classList.add("esticando");
    const move = (e) => {
      const span = Math.min(6, Math.max(2, Math.round((w0 + e.clientX - x0 + gap) / col)));
      const larg = 6 / span; if (larg !== p.largura) { p.largura = larg; aplicaLargura(p); }
      p.altura = alturaOk(h0 + e.clientY - y0);
      if (p.u) p.u.setSize({ width: Math.max(200, p.el.clientWidth - 14), height: p.altura });
    };
    const fim = () => { h.onpointermove = h.onpointerup = h.onpointercancel = null; p.el.classList.remove("esticando"); guardaLayout(); setTimeout(redimensiona, 0); };
    h.onpointermove = move; h.onpointerup = fim; h.onpointercancel = fim;
  };
  h.ondblclick = (ev) => { ev.stopPropagation(); p.largura = larguraPadrao; p.altura = 220; aplicaLargura(p); guardaLayout(); criaGrafico(p); setTimeout(redimensiona, 0); };
}
function aplicaLargura(p) { p.el.style.setProperty("--span", String(6 / p.largura)); }
// "Abrir no Figuras" (o módulo das figuras para artigo): leva a gravação, os painéis à vista (este primeiro) e o zoom atual;
// pelo localStorage (a página nova é outra janela), lido uma vez e só nos 60 s seguintes
function abreNoFiguras(p, m) {
  if (!(A && A.arq)) return;
  const vis = paineis().filter((q) => !q.xy && q.el && q.el.offsetParent && q.sinais.length);
  const ordem = [p, ...vis.filter((q) => q !== p)].filter((q) => !q.xy && q.sinais.length);
  const f = (gatOn(p) && janelaAbsGat(p)) || faixaX(p), de = { quando: Date.now(), arq: A.arq, arqB: (B && B.arq) || "",
    paineis: ordem.map((q) => ({ sinais: q.sinais.filter((c) => A.dados && c in A.dados), ylabel: null, ymin: null, ymax: null })).filter((q) => q.sinais.length),
    t0: f ? f[0] / 1e3 : null, t1: f ? f[1] / 1e3 : null };
  try { localStorage.setItem("maisim-figuras-do-scope", JSON.stringify(de)); } catch (e) { /* sem armazenamento: abre só com a gravação */ }
  window.open(`/maisim/figuras/?a=${encodeURIComponent(A.arq)}${document.body.classList.contains("movel") ? "&movel=1" : ""}`, "maisim-figuras");
  if (m) m.remove();
}
function menuOpc(p) {
  const m = document.createElement("div"); m.className = "menu menu-opc";
  m.innerHTML = `<h4>${escH(tr("scope.p.l_titulo"))}</h4><div class="seg">${LARGURAS.map(([n, r]) => `<button data-l="${n}" class="${p.largura === n ? "ativo" : ""}">${r || escH(tr("scope.p.l_inteira"))}</button>`).join("")}</div>
    <h4>${escH(tr("scope.p.h_titulo"))}</h4><div class="seg">${ALTURAS.map(([h, r]) => `<button data-h="${h}" class="${p.altura === h ? "ativo" : ""}">${escH(tr(`scope.p.h_${r}`))}</button>`).join("")}</div>
    <h4>${escH(tr("scope.p.img"))}</h4><button class="o-png">${escH(tr("scope.p.png"))}</button>
    <button class="o-svg" title="${escH(tr("scope.p.t_svg"))}">${escH(tr("scope.p.svg"))}</button>
    <button class="o-svg-todos" title="${escH(tr("scope.p.t_svg"))}">${escH(tr("scope.p.svg_todos"))}</button>
    <button class="o-figuras" ${A && A.arq ? "" : "disabled"} title="${escH(tr(A && A.arq ? "scope.p.t_figuras" : "scope.p.t_figuras_vivo"))}">${escH(tr("scope.p.figuras"))}</button>`;
  m.querySelectorAll("[data-l]").forEach((b) => b.onclick = () => { p.largura = +b.dataset.l; aplicaLargura(p); guardaLayout(); m.remove(); setTimeout(redimensiona, 0); });
  m.querySelectorAll("[data-h]").forEach((b) => b.onclick = () => { p.altura = +b.dataset.h; guardaLayout(); criaGrafico(p); m.remove(); });
  m.querySelector(".o-png").onclick = () => { baixa(canvasPainel(p), `${nomeArq(p.titulo)}.png`); m.remove(); };
  m.querySelector(".o-svg").onclick = () => { baixaSVG(gravaSVG(() => { redesenhaJa(p); return canvasPainel(p); }, p.titulo), `${nomeArq(p.titulo)}.svg`); m.remove(); };
  m.querySelector(".o-svg-todos").onclick = () => { salvaTodosSVG(); m.remove(); };
  m.querySelector(".o-figuras").onclick = () => abreNoFiguras(p, m);
  return m;
}
function adicionaPainel(cfg, posicao) {
  const xy = cfg.xy ? novoXY(cfg.xy) : null;            // o painel XY (sinais: os que ele usa)
  const p = { tipo: "painel", id: ++seq, titulo: cfg.titulo || tr("scope.novo_painel"), sinais: xy ? sinaisXY(xy) : (cfg.sinais || []).slice(), altura: cfg.altura ? alturaOk(cfg.altura) : xy ? 340 : 220, xy, xyZoom: null,
              largura: LARGURAS_OK.includes(cfg.largura) ? cfg.largura : larguraPadrao,
              yFixo: cfg.yFixo || null, pFixo: Array.isArray(cfg.pFixo) && cfg.pFixo.length === 2 && cfg.pFixo[1] > cfg.pFixo[0] ? cfg.pFixo.slice() : null, ganhos: Object.assign({}, cfg.ganhos || {}),
              modo: MODOS_ZOOM[cfg.modo] ? cfg.modo : "x", solto: !!cfg.solto, xZoom: null, yZoom: null, pZoom: null,
              med: novaMed(cfg.med), espFora: new Set(), recolhido: !!cfg.recolhido, expandido: false, gat: cfg.gat && !xy ? novoGat(cfg.gat) : null,
              banc: !xy && (cfg.banc === "rolagem" || cfg.banc === "mostrador") ? cfg.banc : null, rolZoom: null };
  const el = document.createElement("div"); el.className = xy ? "cartao xy" : "cartao";
  // os textos fixos com data-tr* (o aplica() troca ao mudar o idioma); os títulos que mudam (b-rec, b-exp, b-solto, b-y): marca*()
  el.innerHTML = `<div class="cab"><span class="b-arrasta" draggable="true" title="${escH(tr("scope.p.t_arrasta"))}" data-tr-title="scope.p.t_arrasta">⠿</span><button class="b-rec">${ICONE_SETA}</button>
    <input class="titulo" type="text"><span class="titulo-mat" title="${escH(tr("scope.p.t_titulo"))}" data-tr-title="scope.p.t_titulo"></span><div class="ferr"><button class="b-xy" title="${escH(tr("scope.xy.t_config"))}" data-tr-title="scope.xy.t_config" data-tr="scope.xy.botao">${escH(tr("scope.xy.botao"))}</button><button class="b-xyi" title="${escH(tr("scope.xy.t_ajuda"))}" data-tr-title="scope.xy.t_ajuda">i</button><button class="b-sinais" data-tr="scope.p.sinais">${escH(tr("scope.p.sinais"))}</button><button class="b-gat" title="${escH(tr("scope.gat.t_botao"))}" data-tr-title="scope.gat.t_botao" data-tr="scope.gat.botao">${escH(tr("scope.gat.botao"))}</button><button class="b-banc" title="${escH(tr("scope.banc.t_botao"))}" data-tr-title="scope.banc.t_botao" data-tr="scope.banc.botao">${escH(tr("scope.banc.botao"))}</button><button class="b-y" data-tr="scope.p.y_fixo">${escH(tr("scope.p.y_fixo"))}</button>
    <span class="zoom" title="${escH(tr("scope.p.t_zoom"))}" data-tr-title="scope.p.t_zoom"><span class="rot">Zoom</span>${Object.keys(MODOS_ZOOM).map((m) =>
      `<button class="b-zm" data-m="${m}" title="${escH(tr(`scope.zm.t_${m}`))}" data-tr-title="scope.zm.t_${m}" data-tr="scope.zm.${m}">${escH(tr(`scope.zm.${m}`))}</button>`).join("")}</span>
    <button class="b-reset" title="${escH(tr("scope.p.t_reset"))}" data-tr-title="scope.p.t_reset">${ICONE_TUDO}</button><button class="b-solto"></button><button class="b-med" title="${escH(tr("scope.p.t_med"))}" data-tr-title="scope.p.t_med" data-tr="scope.p.medir">${escH(tr("scope.p.medir"))}</button>
    <button class="b-opc" title="${escH(tr("scope.p.t_opc"))}" data-tr-title="scope.p.t_opc">⋯</button></div><button class="b-exp"></button><button class="b-rem" title="${escH(tr("scope.p.t_rem"))}" data-tr-title="scope.p.t_rem">✕</button></div><div class="xy-ajuda" hidden></div><div class="area"></div>
    <span class="b-alca" title="${escH(tr("scope.p.t_alca"))}" data-tr-title="scope.p.t_alca"></span>`;
  p.el = el; p.area = el.querySelector(".area");
  aplicaLargura(p);
  alcaEstica(p);
  el.appendChild(caixaMed(p));
  const tit = el.querySelector("input.titulo"); tit.value = p.titulo; tit.title = p.titulo;
  tit.onchange = () => { p.titulo = tit.value; p.autoTit = null; tit.title = tit.value; tituloMat(p); guardaLayout(); };
  // o título aparece em notação matemática; o clique abre a caixa de texto para mudar
  el.querySelector(".titulo-mat").onclick = () => { el.querySelector(".cab").classList.add("editando"); tit.focus(); };
  tit.addEventListener("blur", () => el.querySelector(".cab").classList.remove("editando")); tituloMat(p);
  const abre = (botao, fazMenu) => (e) => {
    e.stopPropagation();
    const aberto = el.querySelector(".menu");
    const mesmo = aberto && aberto.dataset.de === botao;
    document.querySelectorAll(".menu").forEach((m) => m.remove());
    if (!mesmo) { const m = fazMenu(p); m.dataset.de = botao; const b = e.currentTarget; m.style.top = `${b.offsetTop + b.offsetHeight + 4}px`;
      el.appendChild(m);                                   // embaixo do botão que o abriu (não no canto, perto do ✕), dentro do cartão
      m.style.left = `${Math.max(6, Math.min(b.offsetLeft, el.clientWidth - m.offsetWidth - 6))}px`; m.style.right = "auto";
      const q = m.querySelector("input.busca"); if (q) q.focus(); }
  };
  el.querySelector(".b-sinais").onclick = abre("sinais", montaMenu);
  el.querySelector(".b-xy").onclick = abre("xy", menuXY);
  el.querySelector(".b-gat").onclick = abre("gat", menuGat);
  el.querySelector(".b-banc").onclick = abre("banc", menuBanc);
  el.querySelector(".b-xyi").onclick = () => { const b = el.querySelector(".xy-ajuda"); b.hidden = !b.hidden; el.querySelector(".b-xyi").classList.toggle("ativo", !b.hidden); poeAjudaXY(p); };
  el.querySelector(".b-y").onclick = abre("y", menuY);
  el.querySelectorAll(".b-zm").forEach((b) => b.onclick = () => {
    p.modo = b.dataset.m; marcaZoom(p); guardaLayout();
    if (p.u) { p.u.cursor.drag.x = p.modo !== "y"; p.u.cursor.drag.y = p.modo !== "x"; }
  });
  el.querySelector(".b-reset").onclick = () => reseta(p);
  el.querySelector(".b-med").onclick = () => {
    if (p.med.aberto) { p.med.aberto = false; mudaMed(p); return; }
    const [a, b] = visivel(p); intervaloMed(p, a, b);
  };
  el.querySelector(".b-solto").onclick = () => {            // soltar começa da faixa comum; ligar de novo volta a ela
    p.solto = !p.solto; p.xZoom = !p.solto ? null : gatOn(p) && escalaAntes !== undefined ? faixaDe(escalaAntes) : copiaFaixa(xFaixa);
    marcaZoom(p); guardaLayout(); devolveEscala(); criaGrafico(p);
  };
  el.querySelector(".b-opc").onclick = abre("opc", menuOpc);
  el.querySelector(".cab .b-rec").onclick = () => { p.recolhido = !p.recolhido; marcaRecolhido(p); guardaLayout(); if (!p.recolhido) setTimeout(redimensiona, 0); };
  el.querySelector(".b-exp").onclick = () => expande(p, !p.expandido);
  el.querySelector(".b-rem").onclick = async () => {        // com sinais, pergunta antes (o ✕ fica perto dos botões)
    if (p.sinais.length && !(await pergunta({ titulo: tr("scope.q.apaga_painel", { titulo: p.titulo }), ok: tr("scope.q.apaga_painel_ok"), perigo: true,
      texto: tr("scope.q.apaga_painel_texto", { n: p.sinais.length }) }))) return;
    if (p.expandido) expande(p, false); if (p.u) p.u.destroy(); p.u = null; obsLargura.unobserve(el); el.remove(); itens = itens.filter((x) => x !== p); marcaSecoesVazias(); guardaLayout(); devolveEscala(); };
  const alca = el.querySelector(".b-arrasta");
  alca.addEventListener("dragstart", (e) => { arrastando = p; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(p.id));
    e.dataTransfer.setDragImage(el, 20, 20); el.classList.add("arrastando"); });
  alca.addEventListener("dragend", () => { arrastando = null; el.classList.remove("arrastando"); limpaAlvos(); });
  alvoDeSoltura(el, p);
  if (posicao == null) { $("paineis").appendChild(el); itens.push(p); } else { itens.splice(posicao, 0, p); reordenaDOM(); }
  el._painel = p; obsLargura.observe(el);
  marcaY(p); marcaZoom(p); marcaRecolhido(p); marcaExpande(p); marcaGat(p); marcaBanc(p); marcaSecoesVazias();
  criaGrafico(p);
  if (p.med.aberto) mudaMed(p, false);
  return p;
}

const layoutAtual = () => ({ colunas: larguraPadrao, indice, itens: itens.map((x) => x.tipo === "secao" ? { secao: x.titulo, recolhida: x.recolhida || undefined } : { titulo: x.titulo, sinais: x.sinais, altura: x.altura, largura: x.largura, yFixo: x.yFixo, pFixo: x.pFixo || undefined, ganhos: x.ganhos, modo: x.modo, solto: x.solto, med: x.med, recolhido: x.recolhido || undefined, xy: x.xy || undefined, gat: x.gat || undefined, banc: bancDe(x) || undefined }) });
let padraoPendente = "";                                // a chave cujo padrão está vindo (consultaPadrao)
function guardaLayout() {
  const chave = chaveLayout();                          // sem rodada (sem circuito), nada a guardar
  // enquanto o padrão do circuito vem (a 1ª vez dele neste navegador), o que está na tela é o provisório: não grava (senão o
  // padrão, ao chegar, achava um layout guardado e não entrava — ao vivo, a rodada nova mexe na tela nesse meio-tempo)
  if (chave && chave !== padraoPendente) try { localStorage.setItem(chave, JSON.stringify(layoutAtual())); } catch (e) { /* sem armazenamento */ }
  desenhaIndice(); aplicaVisibilidade();
}
// o padrão do scope de cada circuito (Marcelo, 23/10): ao lado do .ipes (<nome>.scope.json), pelo simu; "Layout ▾" guarda e
// volta a ele; um circuito sem layout neste navegador começa por ele
const padraoVisto = new Set();
// a rodada de um script vai junto: um script que grava várias rodadas guarda os painéis de cada uma (maisim.scope)
const rodadaScript = () => (A && A.meta && A.meta.planta === "maisim-script" && A.meta.rotulo) || "";
const urlPadrao = () => `/maisim/simu/scope/padrao?modelo=${encodeURIComponent((A && A.meta && A.meta.modelo) || "")}${rodadaScript() ? `&rodada=${encodeURIComponent(rodadaScript())}` : ""}`;
async function lePadrao() {
  try { const r = await fetch(urlPadrao()); return r.ok ? ((await r.json()).layout || null) : null; } catch (e) { return null; }   // sem o simu: sem padrão
}
function consultaPadrao(chave) {
  padraoVisto.add(chave); padraoPendente = chave;
  lePadrao().then((L) => {
    if (padraoPendente === chave) padraoPendente = "";
    if (chave !== chaveLayout()) return;                // outra rodada no meio
    let novo = false;
    if (L) try { if (!localStorage.getItem(chave)) { localStorage.setItem(chave, JSON.stringify(L)); novo = true; } } catch (e) { /* ok */ }
    montaTudo();                                         // com o padrão; sem ele, o de antes ou o automático
    if (novo) st("scope.st.padrao_circuito", { c: nomeCircuito(A) });
  });
}
function leLayout() {
  const chave = chaveLayout(); if (!chave) return null;
  // guardado (até vazio: "Layout automático", ou tudo apagado) é o deste circuito: não volta ao padrão nem ao de antes
  try { const raw = localStorage.getItem(chave); if (raw !== null) { const j = JSON.parse(raw); if (j && Array.isArray(j.itens)) return j; } } catch (e) { /* idem */ }
  try { const v4 = chaveV4(), raw = v4 && localStorage.getItem(v4);    // o de antes, pelo nome do circuito: passa a ser deste
    if (raw) { const j = JSON.parse(raw); if (j && Array.isArray(j.itens) && j.itens.length) { localStorage.setItem(chave, raw); return j; } } } catch (e) { /* idem */ }
  // um circuito sem layout neste navegador: primeiro o padrão dele (ao lado do .ipes, pelo simu); só sem padrão, o de antes
  if (A && A.meta && A.meta.modelo && !padraoVisto.has(chave)) { consultaPadrao(chave); return null; }
  if (padraoPendente === chave) return null;            // o padrão ainda vem: o de antes (v3) não entra na frente dele
  // a 1ª vez deste circuito: do layout de antes (um só para tudo), os painéis com sinais desta rodada e as seções deles
  try {
    const v = JSON.parse(localStorage.getItem(CHAVE_LAYOUT_ANTIGA) || "null");
    if (v && Array.isArray(v.itens) && A && A.dados && Object.keys(A.dados).length > 1) {
      const out = []; let secao = null;
      for (const x of v.itens) {
        if (x.secao) { secao = x; continue; }
        if ((x.sinais || []).some((c) => temSinal(A, c))) { if (secao) { out.push(secao); secao = null; } out.push(x); }
      }
      if (out.some((x) => !x.secao)) { const j = Object.assign({}, v, { itens: out }); localStorage.setItem(chave, JSON.stringify(j)); return j; }
    }
  } catch (e) { /* sem o de antes */ }
  return null;
}
function montaTudo() {
  if (expandido) expande(expandido, false);
  armados = armadosDe();
  for (const p of paineis()) if (p.u) p.u.destroy();
  obsLargura.disconnect(); itens = []; $("paineis").innerHTML = "";
  const salvo = leLayout();
  larguraPadrao = [1, 2, 3].includes(salvo && salvo.colunas) ? salvo.colunas : 2;    // layouts antigos: as colunas viram a largura
  if (salvo && salvo.indice) indice = Object.assign({ aberto: false, unica: false, secao: -1 }, salvo.indice);
  poePorLinha();
  document.body.classList.toggle("com-indice", indice.aberto); $("ck-unica").checked = indice.unica;
  for (const cfg of (salvo ? salvo.itens : [])) { if (cfg.secao) adicionaSecao(cfg.secao, null, cfg.recolhida); else adicionaPainel(cfg); }
  garantePainelDaRodada();
  marcaBancadaAberta(); marcaCaptura(); marcaEscala(); marcaAbrirCircuito();
  desenhaIndice(); aplicaVisibilidade(); devolveEscala(); medeCab();
}

// ---------------------------------------------------------------- índice ao lado (ir direto a um gráfico; uma seção por vez = abas)
const escH = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function grupos() {                                    // seções na ordem, com os seus painéis; k = −1: painéis antes da 1ª seção
  const gs = [{ s: null, k: -1, ps: [] }]; let k = -1;
  for (const x of itens) { if (x.tipo === "secao") gs.push({ s: x, k: ++k, ps: [] }); else gs[gs.length - 1].ps.push(x); }
  return gs[0].ps.length ? gs : gs.slice(1);
}
// só a rodada: numa rodada do /maisim/simu (ou com ?so=rodada, como o simu abre o scope) os painéis sem nenhum sinal dela
// (os do MMC) somem, e as suas seções também, no índice inclusive; o layout guardado não muda
const SO_RODADA = new URLSearchParams(location.search).get("so") === "rodada";
// o scope numa janela à parte (pelo trilho, ou numa aba; não o que vai dentro do simu): avisa o simu a cada 3 s, e ao fechar,
// para a aba scope de lá virar uma faixa estreita (Marcelo, 23/10). Diz se está escondido (o navegador atrasa o aviso) e se
// está ao vivo (em Comparar, o ao vivo não aparece aqui: a aba de lá fica). O nome da janela: o "ir para lá" do simu acha esta
let avisaSimu = () => {};
// (a página de cima do MaiSim: dentro de outro site, como o MaiSim online, também é)
if ((function () { try { return window.parent === window || window.parent.location.origin !== location.origin; } catch (e) { return true; } })() && typeof BroadcastChannel === "function") {
  const canalSimu = new BroadcastChannel("maisim-simu"), eu = Math.random().toString(36).slice(2);
  let saiu = false;                                    // fechando, o "escondida" (que vem depois) não a traz de volta
  avisaSimu = () => { if (!saiu) try { canalSimu.postMessage({ tipo: "scope", de: eu, oculto: document.hidden, vivo: modo !== "comparar" }); } catch (e) { /* ok */ } };
  window.name = "maisim-scope"; addEventListener("pageshow", () => { window.name = "maisim-scope"; });
  avisaSimu(); setInterval(avisaSimu, 3000); document.addEventListener("visibilitychange", avisaSimu);
  addEventListener("pagehide", () => { saiu = true; try { canalSimu.postMessage({ tipo: "scope-fechado", de: eu }); } catch (e) { /* ok */ } });   // o nome fica: indo a outra página, o "ir para lá" a traz de volta
  addEventListener("pageshow", (e) => { if (e.persisted) { saiu = false; avisaSimu(); } });   // voltou do cache do navegador
}
const DO_SIMU = (m) => !!m && (m.planta === "gecko-maisim" || m.planta === "gecko-pew");   // rodadas do simulador (gecko-pew: as do tempo do PEW)
const soDaRodada = () => SO_RODADA || !!(A && DO_SIMU(A.meta));
// um painel some se nenhum dos sinais dele existe na rodada (pelos dados, não por já ter gráfico: marcar o 1º sinal de um
// painel novo guarda o layout antes de montar o gráfico, e o painel sumia até a próxima mudança — achado de Marcelo, 19/10)
const temSinal = (F, c) => !!(F && F.dados && grossa(F, c));
const mostravel = (p) => !(soDaRodada() && p.sinais.length && !p.u && !p.sinais.some((c) => temSinal(A, c) || temSinal(B, c)));
function gruposMostraveis() {
  return soDaRodada() ? grupos().filter((g) => !g.ps.length || g.ps.some(mostravel)) : grupos();
}
function desenhaIndice() {
  const lista = document.querySelector("#indice .lista"); if (!lista) return;
  lista.innerHTML = gruposMostraveis().map((g) => `<div class="s${indice.unica && g.k === indice.secao ? " atual" : ""}${g.s && g.s.recolhida ? " recolhida" : ""}" data-k="${g.k}"${g.k >= 0 ? ` draggable="true"` : ""}>${escH(g.s ? g.s.titulo : tr("scope.sem_secao"))}</div>` +
    g.ps.filter(mostravel).map((p) => `<div class="p" data-id="${p.id}" title="${escH(p.titulo)}">${escH(p.titulo)}</div>`).join("")).join("");
}
function aplicaVisibilidade() {
  const gs = gruposMostraveis(), ks = new Set(gs.map((g) => g.k)); let mudou = false;
  const unica = indice.unica && !document.body.classList.contains("movel");   // no celular, sem o índice para trocar de seção: todas
  if (unica && gs.length && !ks.has(indice.secao)) { indice.secao = gs[0].k; desenhaIndice(); }
  for (const g of grupos()) {
    const ver = ks.has(g.k) && (!unica || g.k === indice.secao);
    if (g.s) { const n = g.ps.filter(mostravel).length; g.s.el.querySelector(".n-rec").textContent = g.s.recolhida ? tr("scope.n_paineis", { n }) : ""; }
    for (const [x, v] of (g.s ? [[g.s, ver]] : []).concat(g.ps.map((p) => [p, ver && mostravel(p) && !(g.s && g.s.recolhida)])))
      if (x.el.classList.contains("oculto") === v) { x.el.classList.toggle("oculto", !v); mudou = true; }
  }
  $("so-vazio").hidden = !(soDaRodada() && !paineis().some(mostravel));
  if (mudou) setTimeout(redimensiona, 0);           // painel que estava escondido foi criado com largura errada
}
function vaiPara(el) {
  el.scrollIntoView({ block: "start", behavior: "smooth" });
  if (el.classList.contains("cartao")) { el.classList.add("realce"); setTimeout(() => el.classList.remove("realce"), 1200); }
}
function medeCab() { document.documentElement.style.setProperty("--cab-h", `${document.querySelector("header").offsetHeight}px`); }
// o cabeçalho recolhido (Marcelo, 28/10: depois de carregar a rodada, o cabeçalho inteiro toma espaço): numa linha, a rodada e
// os botões que mais se usam (☰ Índice, + Painel, + Painel XY, + Seção, Por linha); o ▾ mostra tudo de novo. Guardado neste navegador
const cabecalho = (() => {
  const cab = document.querySelector("header"), bt = document.getElementById("bt-cab");
  let recolhido = false;
  try { recolhido = localStorage.getItem("maisim-scope-cab") === "recolhido"; } catch (e) { /* sem armazenamento: aberto */ }
  const aplica = () => {
    cab.classList.toggle("recolhido", recolhido); bt.textContent = recolhido ? "▾" : "▴"; bt.setAttribute("aria-expanded", String(!recolhido));
    const k = recolhido ? "scope.h.t_cab_mostrar" : "scope.h.t_cab_recolher";
    bt.dataset.trTitle = k; bt.title = tr(k); bt.setAttribute("aria-label", tr(k)); medeCab();
  };
  bt.addEventListener("click", () => {
    recolhido = !recolhido;
    try { localStorage.setItem("maisim-scope-cab", recolhido ? "recolhido" : "aberto"); } catch (e) { /* só nesta página */ }
    aplica();
  });
  aplica();
  // no celular, o Comparar A/B do cabeçalho recolhido: abre o cabeçalho (a escolha de A e B) e entra no Comparar
  document.getElementById("bt-ab").addEventListener("click", () => { if (recolhido) bt.click(); document.getElementById("bt-comparar").click(); });   // (A e B: o Comparar)
  return { aplica };
})();
(() => {
  const lista = document.querySelector("#indice .lista");
  lista.addEventListener("click", (e) => {
    const s = e.target.closest(".s"), pe = e.target.closest(".p");
    if (s) {
      const g = grupos().find((x) => x.k === +s.dataset.k); if (!g) return;
      if (indice.unica) { indice.secao = g.k; guardaLayout(); window.scrollTo({ top: 0 }); }
      else vaiPara(g.s ? g.s.el : g.ps[0].el);
    } else if (pe) {
      const p = paineis().find((x) => x.id === +pe.dataset.id); if (!p) return;
      const g = grupos().find((x) => x.ps.includes(p));
      if (g && g.s && g.s.recolhida) { abreSecaoDe(p); guardaLayout(); }
      if (indice.unica && g && g.k !== indice.secao) { indice.secao = g.k; guardaLayout(); }
      setTimeout(() => vaiPara(p.el), 30);
    }
  });
  // arrastar uma seção pelo nome no índice: a mesma regra das seções na página (antes da seção abaixo do mouse; nenhuma = fim)
  const secoesIndice = () => [...lista.querySelectorAll(".s")].map((el) => [(grupos().find((g) => g.k === +el.dataset.k) || {}).s, el]).filter(([s]) => s);
  lista.addEventListener("dragstart", (e) => { const el = e.target.closest && e.target.closest(".s"); if (!el) return;
    const g = grupos().find((x) => x.k === +el.dataset.k); if (!g || !g.s) { e.preventDefault(); return; }
    arrastandoSecao = g.s; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", "secao"); el.classList.add("arrastando"); });
  lista.addEventListener("dragend", () => { arrastandoSecao = null; lista.querySelectorAll(".arrastando").forEach((x) => x.classList.remove("arrastando")); limpaAlvos(); });
  lista.addEventListener("dragover", (e) => { if (!arrastandoSecao) return; e.preventDefault();
    const a = secaoAbaixo(e.clientY, secoesIndice()); limpaAlvos(); if (a) a[1].classList.add("alvo-antes"); else lista.classList.add("alvo-fim"); });
  lista.addEventListener("drop", (e) => { if (!arrastandoSecao) return; e.preventDefault();
    const s = arrastandoSecao, a = secaoAbaixo(e.clientY, secoesIndice()); arrastandoSecao = null; limpaAlvos(); moveSecao(s, a ? a[0] : null); });
  // soltar um painel (alça ⠿) sobre uma seção do índice: vai para o início dela
  lista.addEventListener("dragover", (e) => { const s = e.target.closest(".s"); if (!arrastando || !s || +s.dataset.k < 0) return; e.preventDefault();
    lista.querySelectorAll(".alvo-depois").forEach((x) => x.classList.remove("alvo-depois")); s.classList.add("alvo-depois"); });
  lista.addEventListener("dragleave", (e) => { const s = e.target.closest(".s"); if (s) s.classList.remove("alvo-depois"); });
  lista.addEventListener("drop", (e) => {
    const s = e.target.closest(".s"); if (!arrastando || !s) return; e.preventDefault();
    const g = grupos().find((x) => x.k === +s.dataset.k); if (g && g.s) move(arrastando, g.s, true);
    arrastando = null;
  });
  $("ck-unica").onchange = (e) => { indice.unica = e.target.checked; guardaLayout(); };
  $("bt-indice").onclick = () => { indice.aberto = !indice.aberto; document.body.classList.toggle("com-indice", indice.aberto); guardaLayout(); setTimeout(redimensiona, 0); };
})();
// o layout automático: nenhum painel mostrando os sinais desta rodada (um circuito sem layout, ou um layout que não serve
// a ela) — uma seção com o nome do circuito e um painel com os sinais da rodada (os 8 primeiros); só grava no layout se você
// mexer em algo. A seção leva o nome do circuito, não o da rodada: rodadas com outros nomes não empilham seções
function garantePainelDaRodada() {
  if (!A || !A.dados) return;
  const todos = catalogo().map((c) => c.canal).filter((c) => temSinal(A, c));
  const gen = catalogo().filter((c) => c.id === "rodada").map((c) => c.canal).filter((c) => temSinal(A, c));
  const usar = gen.length ? gen : todos;
  if (!usar.length || paineis().some((p) => p.sinais.some((c) => temSinal(A, c)))) return;
  // os títulos do automático: no idioma de agora (ninguém compara com eles); autoTit: trocam com o idioma até o usuário mudar
  // o título (os que vêm de um layout guardado nunca têm a marca)
  const rotulo = A.meta.rotulo || "", s = adicionaSecao(nomeCircuito(A) || tr("scope.secao_rodada", { rotulo }).trim(), 0);
  if (!circuitoDe(A)) s.autoTit = { chave: "scope.secao_rodada", rotulo };
  else if (ehNovo(A)) s.autoTit = { chave: "scope.circuito_novo", rotulo: "" };   // o circuito novo: troca com o idioma também (Codex, #178)
  const p = adicionaPainel({ titulo: tr("scope.painel_rodada", { rotulo }).trim(), sinais: usar.slice(0, 8), largura: 1 }, 1);
  p.autoTit = { chave: "scope.painel_rodada", rotulo };
}
// o gráfico acompanha a largura do cartão (painel criado com o scope escondido, tela dividida no simu, índice aberto…)
const obsLargura = new ResizeObserver((ents) => {
  for (const e of ents) {
    const p = e.target._painel, w = p && p.el.clientWidth;
    if (!p || !p.u || !w || (Math.abs(p.u.width - Math.max(200, w - 14)) < 2 && Math.abs(p.u.height - alturaDe(p)) < 2)) continue;
    p.u.setSize({ width: Math.max(200, w - 14), height: alturaDe(p) });
    if (p.med.aberto && p.med.esp.aberto) desenhaEspectro(p);
  }
});
function redimensiona() {
  for (const p of paineis()) { if (p.u) p.u.setSize({ width: Math.max(200, p.el.clientWidth - 14), height: alturaDe(p) }); if (p.med.aberto && p.med.esp.aberto) desenhaEspectro(p);
    if (gatOn(p) && p.u && Math.abs(p.u.bbox.width - (p.gatLarg || 0)) > 40) pedeGat(p); }     // o gatilho: os pontos acompanham a largura
}

// ---------------------------------------------------------------- painel XY (Marcelo, 25/10: no lugar das janelas "Space Vector
// Diagram" e "U-Z*i Diagram" do Gecko, que o MaiSim nunca mostra). Um sinal contra outro, como trajetória, nos dados já
// gravados (nada muda na simulação; ao vivo, refaz a cada lote, como os painéis do tempo). Três modos:
//   livre — Y contra X, quaisquer dois sinais da rodada;
//   vetor — o vetor espacial de três fases a, b, c (Clarke invariante em amplitude, a do SpaceVectorDisplay do Gecko:
//           α = (2a − b − c)/3, β = (b − c)/√3), β contra α; com dq, Park pelo ângulo θ (um sinal, em rad, ou 2π·f·t + φ₀):
//           d = α cos θ + β sin θ, q = −α sin θ + β cos θ, q contra d (um conjunto equilibrado na frequência de θ: um ponto);
//   uzi   — o "U-Z*i Diagram" do Gecko (ReglerU_ZI + UZiDisplay): até dois pares (u, i) e a impedância Z de cada um; o ponto
//           (u, Z·i) — u na horizontal, Z·i na vertical, em volts, os dois na mesma escala — desenhado a cada passo. A reta
//           u = Z·i (45°) é a de uma carga resistiva Z; uma elipse, defasagem entre u e i.
// A média móvel (µs) é o "Average time [us]" das duas janelas do Gecko: a média dos pontos no intervalo que acaba no instante.
// Janela de tempo: tudo, os últimos N períodos de f (ao vivo, acompanha o fim), uma faixa t₀–t₁ ou o zoom do tempo dos painéis
// ligados. Escala igual nos eixos (um círculo sai círculo). Início ○ e fim ●; nos modos vetor e U–Z·i, a seta da origem ao fim
// (como no Gecko); o cursor de tempo de um painel do tempo marca o instante na trajetória
const XY_MODOS = ["livre", "vetor", "uzi"];
const XY_JANELAS = ["tudo", "ultimos", "faixa", "zoom"];
const XY_PADRAO = { modo: "livre", x: "", y: "", a: "", b: "", c: "", dq: false, th: { fonte: "wt", canal: "", f: 60, fase: 0 },
                    pares: [{ u: "", i: "", z: 1 }, { u: "", i: "", z: 1 }], media: 0, jan: { tipo: "tudo", n: 2, f0: 60, t0: 0, t1: 10 }, iguais: true };
const XY_MAX_PONTOS = 40000;                             // acima disso, um ponto a cada k (a trajetória continua a mesma à vista)
const numOk = (v, pad) => (Number.isFinite(+v) && v !== "" && v !== null ? +v : pad);
function novoXY(c) {                                     // o xy do layout guardado ou importado, conferido campo a campo
  const s = (v) => (typeof v === "string" ? v.slice(0, 200) : ""), o = c && typeof c === "object" ? c : {}, P = XY_PADRAO;
  const th = o.th && typeof o.th === "object" ? o.th : {}, jan = o.jan && typeof o.jan === "object" ? o.jan : {};
  const pares = (Array.isArray(o.pares) ? o.pares : []).slice(0, 2).map((x) => ({ u: s(x && x.u), i: s(x && x.i), z: numOk(x && x.z, 1) }));
  while (pares.length < 2) pares.push({ u: "", i: "", z: 1 });
  return { modo: XY_MODOS.includes(o.modo) ? o.modo : P.modo, x: s(o.x), y: s(o.y), a: s(o.a), b: s(o.b), c: s(o.c), dq: !!o.dq,
    th: { fonte: th.fonte === "sinal" ? "sinal" : "wt", canal: s(th.canal), f: numOk(th.f, 60), fase: numOk(th.fase, 0) }, pares,
    media: Math.max(0, numOk(o.media, 0)), iguais: o.iguais !== false,
    jan: { tipo: XY_JANELAS.includes(jan.tipo) ? jan.tipo : "tudo", n: Math.max(0.01, numOk(jan.n, 2)), f0: numOk(jan.f0, 60) > 0 ? +jan.f0 : 60,
           t0: numOk(jan.t0, 0), t1: numOk(jan.t1, 10) } };
}
function sinaisXY(xy) {                                  // os sinais que o painel usa (p.sinais: o índice, "só a rodada", as cores)
  const l = xy.modo === "vetor" ? [xy.a, xy.b, xy.c].concat(xy.dq && xy.th.fonte === "sinal" ? [xy.th.canal] : [])
    : xy.modo === "uzi" ? xy.pares.flatMap((q) => [q.u, q.i]) : [xy.x, xy.y];
  return [...new Set(l.filter(Boolean))];
}
// Clarke (invariante em amplitude) e Park; à parte, para o teste conferir os números
function clarke(a, b, c) { return [(2 * a - b - c) / 3, (b - c) / Math.sqrt(3)]; }
function park(al, be, th) { const co = Math.cos(th), si = Math.sin(th); return [al * co + be * si, -al * si + be * co]; }
// os nomes da rodada que parecem três fases: x_a, x_b, x_c (ou xa, xb, xc) de mesmo prefixo; as correntes primeiro
function triosDe(canais) {
  const por = {};
  for (const c of canais) { const m = String(c).match(/^(.*?)_?([abcABC])$/); if (m && m[1]) (por[m[1]] = por[m[1]] || {})[m[2].toLowerCase()] = c; }
  return Object.values(por).filter((g) => g.a && g.b && g.c).sort((x, y) => (/^[iI]/.test(y.a) ? 1 : 0) - (/^[iI]/.test(x.a) ? 1 : 0));
}
function xyAuto(modo) {                                  // um painel XY novo: os sinais que parecem servir
  const cs = catalogo().map((c) => c.canal).filter((c) => temSinal(A, c)), xy = novoXY({});
  const tri = triosDe(cs)[0], par = paresAuto(cs)[0];
  xy.modo = modo || (tri ? "vetor" : "livre");
  if (tri) Object.assign(xy, { a: tri.a, b: tri.b, c: tri.c });
  if (par) Object.assign(xy.pares[0], { u: par.v, i: par.i });
  xy.x = cs[0] || ""; xy.y = cs[1] || cs[0] || "";
  const f = (A && A.meta && +A.meta.f0) || 0; if (f > 0) { xy.th.f = f; xy.jan.f0 = f; }
  return xy;
}
// a janela de tempo [k0, k1] (amostras) da rodada F; o fim é o último instante com todos os sinais (ao vivo, cada um chega no seu lote)
function janelaXY(F, xy, n) {
  const t = F.dados.t, J = xy.jan; if (!t || !n) return null;
  let a = -Infinity, b = Infinity;                       // em ms
  if (J.tipo === "ultimos") { b = t[n - 1] * 1e3; a = b - J.n * 1e3 / J.f0; }
  else if (J.tipo === "faixa") { a = Math.min(J.t0, J.t1); b = Math.max(J.t0, J.t1); }
  else if (J.tipo === "zoom" && xFaixa) [a, b] = xFaixa.fim ? noFim(xFaixa) : xFaixa;   // o Run: a escala anda com o fim
  let k0 = 0; while (k0 < n && t[k0] * 1e3 < a - 1e-9) k0++;
  let k1 = n - 1; while (k1 >= k0 && t[k1] * 1e3 > b + 1e-9) k1--;
  return k1 >= k0 ? [k0, k1] : null;
}
// média móvel de x nas últimas m amostras (o "Average time" do Gecko), de k0 a k1, com a história antes de k0
function mediaMovel(x, k0, k1, m) {
  const out = new Float64Array(k1 - k0 + 1);
  if (m <= 1) { for (let k = k0; k <= k1; k++) out[k - k0] = x[k]; return out; }
  let s = 0, c = 0; const ini = Math.max(0, k0 - m + 1);
  for (let k = ini; k <= k1; k++) {
    const v = x[k]; if (v === v) { s += v; c++; }
    const sai = k - m; if (sai >= ini) { const w = x[sai]; if (w === w) { s -= w; c--; } }
    if (k >= k0) out[k - k0] = c ? s / c : NaN;
  }
  return out;
}
// as trajetórias do painel na rodada F: [{x, y, t (ms), rot, cor, dash}] (x, y e t do mesmo tamanho, já na janela)
function curvasXY(p, F, ehB) {
  if (F && F === A && A.reduzida) {                     // online, o Run andando: o mín. e o máx. de cada coluna não fazem par
    const v = p.xyVivo;                                  // entre dois sinais; as amostras de verdade do trecho (pedeXY)
    if (!v || !A.meta || v.rodada !== String(A.meta._rodada_vivo)) return [];
    F = v.F;
  }
  const xy = p.xy, t = F && F.dados.t; if (!t || !t.length) return [];
  const g = (c) => (c ? grossa(F, c) : null), out = [];
  const quer = (cs) => { const gs = cs.map(g); return gs.every(Boolean) ? gs : null; };
  const faz = (gs, calc, rot, cor) => {                   // gs: as séries de entrada; calc(vals, k) → [x, y]
    const n = Math.min(t.length, ...gs.map((s) => s.length)), jan = janelaXY(F, xy, n); if (!jan) return;
    const [k0, k1] = jan, N = k1 - k0 + 1, xs = new Float64Array(N), ys = new Float64Array(N), ts = new Float64Array(N);
    const v = new Array(gs.length);
    for (let k = k0; k <= k1; k++) { for (let j = 0; j < gs.length; j++) { const q = gs[j][k]; v[j] = q == null ? NaN : +q; }
      const r = calc(v, k); xs[k - k0] = r[0]; ys[k - k0] = r[1]; ts[k - k0] = t[k] * 1e3; }
    let X = xs, Y = ys;
    const m = Math.round(xy.media * 1e-6 / (intervalo(F) || 1));   // a média móvel: com a história antes da janela
    if (xy.media > 0 && m > 1) {
      const h = Math.max(0, k0 - m + 1), XH = new Float64Array(k1 - h + 1), YH = new Float64Array(k1 - h + 1);
      for (let k = h; k <= k1; k++) { for (let j = 0; j < gs.length; j++) { const q = gs[j][k]; v[j] = q == null ? NaN : +q; } const r = calc(v, k); XH[k - h] = r[0]; YH[k - h] = r[1]; }
      X = mediaMovel(XH, k0 - h, k1 - h, m); Y = mediaMovel(YH, k0 - h, k1 - h, m);
    }
    const passo = Math.max(1, Math.ceil(N / XY_MAX_PONTOS));
    const corta = (a) => (passo === 1 ? a : Float64Array.from({ length: Math.ceil(N / passo) }, (_, i) => a[Math.min(N - 1, i * passo)]));
    out.push({ x: corta(X), y: corta(Y), t: corta(ts), rot: rot + (B ? (ehB ? " · B" : " · A") : ""), cor: ehB ? corClara(cor) : cor, dash: ehB ? [6, 4] : null });
  };
  if (xy.modo === "livre") { const gs = quer([xy.x, xy.y]); if (gs) faz(gs, (v) => v, `${rotulo(xy.y)} × ${rotulo(xy.x)}`, corDoSinal(xy.y, 0)); }
  else if (xy.modo === "vetor") {
    const usaSinal = xy.dq && xy.th.fonte === "sinal", gs = quer([xy.a, xy.b, xy.c].concat(usaSinal ? [xy.th.canal] : []));
    const w = 2 * Math.PI * xy.th.f, f0 = xy.th.fase * Math.PI / 180;
    if (gs) faz(gs, (v, k) => { const ab = clarke(v[0], v[1], v[2]); return xy.dq ? park(ab[0], ab[1], usaSinal ? v[3] : w * t[k] + f0) : ab; },
      xy.dq ? "dq" : "αβ", PALETA[0]);
  } else xy.pares.forEach((q, j) => { const gs = q.u && q.i ? quer([q.u, q.i]) : null, z = q.z;
    if (gs) faz(gs, (v) => [v[0], z * v[1]], `${rotulo(q.u)} · ${+z.toPrecision(6)} Ω·${rotulo(q.i)}`, ["#d62728", "#1f77b4"][j]); });   // as cores do Gecko: o 1º par vermelho, o 2º azul
  return out;
}
const eixosXY = (xy) => xy.modo === "vetor" ? (xy.dq ? ["d", "q"] : ["α", "β"]) : xy.modo === "uzi" ? ["u (V)", "Z·i (V)"] : [rotulo(xy.x), rotulo(xy.y)];
// o raio e o centro da 1ª trajetória (o teste lê: um conjunto equilibrado dá círculo no αβ e um ponto no dq)
function estatXY(cv) {
  if (!cv) return null;
  let sx = 0, sy = 0, n = 0; for (let k = 0; k < cv.x.length; k++) if (cv.x[k] === cv.x[k] && cv.y[k] === cv.y[k]) { sx += cv.x[k]; sy += cv.y[k]; n++; }
  if (!n) return null;
  let sr = 0, sr2 = 0, rmin = Infinity, rmax = 0, dmax = 0; const cx = sx / n, cy = sy / n;
  for (let k = 0; k < cv.x.length; k++) { const x = cv.x[k], y = cv.y[k]; if (x !== x || y !== y) continue;
    const r = Math.hypot(x, y); sr += r; sr2 += r * r; rmin = Math.min(rmin, r); rmax = Math.max(rmax, r); dmax = Math.max(dmax, Math.hypot(x - cx, y - cy)); }
  const rm = sr / n;
  return { n, cx, cy, r: rm, rdp: Math.sqrt(Math.max(0, sr2 / n - rm * rm)), rmin, rmax, espalha: dmax };
}
// as escalas: os dados (com a origem, nos modos vetor e U–Z·i), ou o zoom do painel; com a escala igual, o eixo mais folgado
// cresce até os dois terem as mesmas unidades por pixel. segue: ninguém mudou o enquadramento (o gráfico mudou de largura, ou
// chegaram dados), e o eixo vertical não encolhe: com a escala igual, a largura dele muda a escala, que muda os números dele, e
// os dois ficavam se alternando sem fim, com o painel redesenhando
function escalaXY(p, segue) {
  const u = p.u; if (!u) return;
  if (!segue) p.xyEixo = 0;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  if (p.xyZoom) [x0, x1, y0, y1] = [...p.xyZoom.x, ...p.xyZoom.y];
  else {
    for (const cv of p.curvas || []) for (let k = 0; k < cv.x.length; k++) { const x = cv.x[k], y = cv.y[k];
      if (x === x && y === y) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } }
    if (!isFinite(x0)) { x0 = -1; x1 = 1; y0 = -1; y1 = 1; }
    if (p.xy.modo !== "livre") { x0 = Math.min(x0, 0); x1 = Math.max(x1, 0); y0 = Math.min(y0, 0); y1 = Math.max(y1, 0); }
    const mx = 0.06 * (x1 - x0 || Math.abs(x0) || 1), my = 0.06 * (y1 - y0 || Math.abs(y0) || 1);
    x0 -= mx; x1 += mx; y0 -= my; y1 += my;
  }
  const W = u.bbox.width || 1, H = u.bbox.height || 1;
  if (p.xy.iguais) {
    const s = Math.max((x1 - x0) / W, (y1 - y0) / H), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    x0 = cx - s * W / 2; x1 = cx + s * W / 2; y0 = cy - s * H / 2; y1 = cy + s * H / 2;
  }
  const E = u.scales, igual = E.x.min === x0 && E.x.max === x1 && E.y.min === y0 && E.y.max === y1;
  sincronizando = true;
  u.batch(() => { u.setScale("x", { min: x0, max: x1 }); u.setScale("y", { min: y0, max: y1 }); });
  if (igual && !segue) u.redraw(false, true);            // o mesmo enquadramento de novo (dois cliques): o uPlot não refaria o eixo,
  sincronizando = false;                                 // que ficava na largura dos números de antes
}
let tCursor = null, tCursorPendente = false;             // o instante sob o cursor de um painel do tempo (ms), marcado nas trajetórias
function cursorTempo(u) {
  const l = u.cursor.left, t = l != null && l >= 0 ? u.posToVal(l, "x") : null;
  if (t === tCursor || !paineis().some((p) => p.xy && p.u)) return;
  tCursor = t;
  if (tCursorPendente) return; tCursorPendente = true;
  requestAnimationFrame(() => { tCursorPendente = false; for (const p of paineis()) if (p.xy && p.u) p.u.redraw(false, false); });
}
function pertoT(ts, t) {                                 // o índice da amostra mais perto do instante t (busca binária)
  let lo = 0, hi = ts.length - 1; if (hi < 0 || t < ts[0] || t > ts[hi]) return -1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (ts[m] <= t) lo = m; else hi = m; }
  return t - ts[lo] <= ts[hi] - t ? lo : hi;
}
function desenhaXY(u, p) {                               // gancho draw: as trajetórias, a origem, o início e o fim, a seta, os marcadores
  if (p.u !== u) return;
  const g = u.ctx, r = devicePixelRatio || 1, C = cores(), { left, top, width, height } = u.bbox;
  const X = (v) => u.valToPos(v, "x", true), Y = (v) => u.valToPos(v, "y", true);
  g.save(); g.beginPath(); g.rect(left, top, width, height); g.clip();
  const ox = X(0), oy = Y(0);                            // os eixos pela origem
  g.strokeStyle = C.base; g.lineWidth = r; g.setLineDash([3 * r, 3 * r]); g.beginPath();
  if (ox >= left && ox <= left + width) { g.moveTo(ox, top); g.lineTo(ox, top + height); }
  if (oy >= top && oy <= top + height) { g.moveTo(left, oy); g.lineTo(left + width, oy); }
  g.stroke(); g.setLineDash([]);
  for (const cv of p.curvas || []) {
    g.strokeStyle = cv.cor; g.lineWidth = 1.5 * r; g.setLineDash((cv.dash || []).map((d) => d * r)); g.beginPath();
    let ini = -1, fim = -1, sobe = true;
    for (let k = 0; k < cv.x.length; k++) { const x = cv.x[k], y = cv.y[k];
      if (x !== x || y !== y) { sobe = true; continue; }
      if (ini < 0) ini = k; fim = k;
      if (sobe) { g.moveTo(X(x), Y(y)); sobe = false; } else g.lineTo(X(x), Y(y)); }
    g.stroke(); g.setLineDash([]);
    if (ini < 0) continue;
    const ex = X(cv.x[fim]), ey = Y(cv.y[fim]);
    if (p.xy.modo !== "livre") {                         // a seta da origem ao ponto de agora, como no Gecko
      const ang = Math.atan2(ey - oy, ex - ox), a = 8 * r;
      g.strokeStyle = cv.cor; g.fillStyle = cv.cor; g.lineWidth = 1.2 * r; g.globalAlpha = 0.75;
      g.beginPath(); g.moveTo(ox, oy); g.lineTo(ex, ey); g.stroke();
      g.beginPath(); g.moveTo(ex, ey); g.lineTo(ex - a * Math.cos(ang - 0.4), ey - a * Math.sin(ang - 0.4)); g.lineTo(ex - a * Math.cos(ang + 0.4), ey - a * Math.sin(ang + 0.4)); g.closePath(); g.fill();
      g.globalAlpha = 1;
    }
    g.lineWidth = 1.6 * r; g.strokeStyle = cv.cor; g.fillStyle = C.fundo;    // o início: ○; o fim: ●
    g.beginPath(); g.arc(X(cv.x[ini]), Y(cv.y[ini]), 4.5 * r, 0, 2 * Math.PI); g.fill(); g.stroke();
    g.fillStyle = cv.cor; g.beginPath(); g.arc(ex, ey, 4 * r, 0, 2 * Math.PI); g.fill();
    for (const [t, cor] of [[tCursor, C.faixaBorda], [p.xyHover && p.xyHover.cv === cv ? p.xyHover.t : null, C.titulo]]) {
      const k = t == null ? -1 : pertoT(cv.t, t); if (k < 0 || cv.x[k] !== cv.x[k]) continue;
      g.strokeStyle = cor; g.lineWidth = 2 * r; g.beginPath(); g.arc(X(cv.x[k]), Y(cv.y[k]), 6 * r, 0, 2 * Math.PI); g.stroke();
    }
  }
  g.restore();
}
function leituraXY(p) {                                  // embaixo do gráfico: as curvas, o início e o fim; com o mouse, o ponto mais perto
  const el = p.area.querySelector(".xy-leitura"); if (!el) return;
  const [nx, ny] = eixosXY(p.xy), h = p.xyHover, s = p.xyStat;
  const linhas = (p.curvas || []).map((cv) => {
    const ok = (k) => cv.x[k] === cv.x[k] && cv.y[k] === cv.y[k];
    let i0 = 0; while (i0 < cv.x.length && !ok(i0)) i0++; let i1 = cv.x.length - 1; while (i1 >= 0 && !ok(i1)) i1--;
    const res = i0 < i1 ? (cv.t[i1] - cv.t[i0]) / 1000 : 1;
    return `<span class="xy-c"><i style="background:${cv.cor}"></i>${htmlMat(cv.rot)}` + (i0 <= i1 ? ` <span class="sutil">○ ${fmtTL(cv.t[i0], res)} · ● ${fmtTL(cv.t[i1], res)}</span>` : "") + "</span>"; }).join("");
  const est = s && p.xy.modo === "vetor" ? `<span class="xy-est" title="${escH(tr("scope.xy.t_est"))}">${escH(tr("scope.xy.est", { r: fmtM(s.r), rdp: fmtM(s.rdp), cx: fmtM(s.cx), cy: fmtM(s.cy) }))}</span>` : "";
  const pt = h ? `<span class="xy-pt"><b>t</b> = ${fmtTL(h.t, 0.01)} · ${htmlMat(nx)} = ${fmtM(h.x)} · ${htmlMat(ny)} = ${fmtM(h.y)}</span>` : "";
  const v = p.xyVivo, passo = A && A.reduzida && v && v.passo > 1 && (p.curvas || []).length ? v.passo : 0;
  const red = passo ? `<span class="sutil">${escH(tr("scope.xy.passo", { n: passo }))}</span>` : "";   // online, o Run andando
  const html = linhas + est + red + pt;
  if (el._h !== html) { el._h = html; el.innerHTML = html; }
}
function atualizaXY(p) {
  if (!p.u) return;
  p.curvas = (B ? [A, B] : [A]).flatMap((F) => curvasXY(p, F, F === B));
  p.series = p.curvas.map((cv) => ({ rot: cv.rot, cor: cv.cor, largura: 1.5, dash: cv.dash || undefined }));   // a legenda do PNG
  p.xyStat = estatXY(p.curvas[0]);
  if (!fixar || p.u.scales.x.min == null) escalaXY(p, true);
  p.u.redraw(false, false); leituraXY(p);
}
// o painel XY com o Run online: a tela chega reduzida (o mín. e o máx. de cada coluna, de instantes diferentes em cada sinal:
// o x de um com o y de outro desenha cantos que o circuito nunca fez). Enquanto reduzida, o painel pede ao servidor as
// amostras de verdade do trecho que mostra (/xy: todos os sinais no mesmo instante, uma a cada passo; a última, a de agora),
// a cada tela nova, no ritmo do orçamento da página (A.kib_s), como o gatilho; parada, a tela inteira volta a valer
const xyVivoOn = (p) => !!(p.xy && modo === "vivo" && A && A.reduzida && A.meta && A.meta._rodada_vivo != null);
function pedeXY(p) {
  if (!xyVivoOn(p) || !p.area || !p.area.isConnected) return;
  if (p.xyPedindo) { p.xyDeNovo = true; return; }
  const espera = p.xyProx ? p.xyProx - performance.now() : 0;
  if (espera > 0) { if (!p.xyEspera) p.xyEspera = setTimeout(() => { p.xyEspera = null; pedeXY(p); }, espera); return; }
  const cs = sinaisXY(p.xy); if (!cs.length) return;
  const J = p.xy.jan, h = p.xy.media * 1e-6, kib = A.kib_s || 32, rod = String(A.meta._rodada_vivo), FA = A;   // h: a história da média móvel
  const q = new URLSearchParams({ rodada: rod, canais: cs.join(","),
    max: Math.max(200, Math.min(XY_MAX_PONTOS, Math.floor(kib * 1024 / (9 * cs.length + 14)))) });   // ~1 s do orçamento
  if (J.tipo === "ultimos") q.set("ultimos", J.n / J.f0 + h);
  else if (J.tipo === "faixa") { q.set("de", Math.min(J.t0, J.t1) / 1e3 - h); q.set("ate", Math.max(J.t0, J.t1) / 1e3); }
  else if (J.tipo === "zoom" && xFaixa) { const z = xFaixa.fim ? noFim(xFaixa) : xFaixa; q.set("de", z[0] / 1e3 - h); q.set("ate", z[1] / 1e3); }
  p.xyPedindo = true; p.xyDeNovo = false;
  fetch(`xy?${q}`).then(async (r) => {
    const txt = await r.text();
    p.xyProx = performance.now() + 1000 * txt.length / (kib * 1024);
    if (!r.ok || A !== FA || String(A.meta._rodada_vivo) !== rod) return;
    const j = JSON.parse(txt), t = j.lote.t || [];
    p.xyVivo = { rodada: rod, passo: j.passo, F: { meta: Object.assign({}, FA.meta, t.length > 1 ? { Ts: (t[t.length - 1] - t[0]) / (t.length - 1) } : {}), dados: j.lote } };
    if (p.u) atualizaXY(p); else criaGraficoXY(p);
  }).catch(() => {}).finally(() => { p.xyPedindo = false; if (p.xyDeNovo) pedeXY(p); });
}
function criaGraficoXY(p) {
  if (p.u) { p.u.destroy(); p.u = null; }
  p.area.innerHTML = ""; p.semDados = false;
  p.sinais = sinaisXY(p.xy);
  if (!A || !p.sinais.length) { p.area.innerHTML = `<div class="vazio">${escH(tr(A ? "scope.xy.vazio" : "scope.p.aguardando"))}</div>`; return; }
  p.curvas = (B ? [A, B] : [A]).flatMap((F) => curvasXY(p, F, F === B));
  // online, à espera da 1ª resposta (semDados: a resposta monta o painel, não o redesenho da página); a que já veio sem as
  // curvas não pede de novo daqui (era um pedido atrás do outro, e a página remontada a cada tela)
  if (!p.curvas.length && xyVivoOn(p) && !(p.xyVivo && p.xyVivo.rodada === String(A.meta._rodada_vivo))) {
    p.semDados = true; p.area.innerHTML = `<div class="vazio">${escH(tr("scope.p.aguardando"))}</div>`; pedeXY(p); return;
  }
  if (!p.curvas.length) {                                // os sinais não estão nesta rodada (ou ainda não chegaram)
    p.semDados = !!(A.dados && A.dados.t && A.dados.t.length);
    p.area.innerHTML = `<div class="vazio">${escH(tr("scope.p.nao_existem"))}</div>`; return;
  }
  const C = cores(), [nx, ny] = eixosXY(p.xy); p.xyEixo = 0;
  const vals = (u, vs) => marcasNum(vs);
  const eixo = { stroke: C.eixo, grid: { stroke: C.grade }, ticks: { stroke: C.grade }, values: vals };
  p.u = new uPlot({
    width: Math.max(200, p.el.clientWidth - 14), height: alturaDe(p),
    scales: { x: { time: false, auto: false }, y: { auto: false } },
    series: [{}, { stroke: "transparent", points: { show: false } }],   // uma série vazia: o uPlot desenha só os eixos e a grade
    axes: [Object.assign({ label: nx, space: distanciaX }, eixo), Object.assign({ label: ny, size: (u, vs, i, passada) => (p.xyEixo = Math.max(p.xyEixo || 0, espacoY(u, vs, i, passada))), labelSize: 20 }, eixo)],
    legend: { show: false },
    cursor: { drag: { x: true, y: true, setScale: false, dist: 3 }, bind: { dblclick: () => null }, points: { show: false } },
    hooks: {
      draw: [(u) => desenhaXY(u, p)],
      setSize: [() => setTimeout(() => { if (p.u) { if (!p.xyZoom || p.xy.iguais) escalaXY(p, true); } }, 0)],
      setSelect: [(u) => {                               // o retângulo arrastado vira o zoom (nos dois eixos)
        const s = u.select; if (s.width < 3 && s.height < 3) return;
        p.xyZoom = { x: [u.posToVal(s.left, "x"), u.posToVal(s.left + s.width, "x")], y: [u.posToVal(s.top + s.height, "y"), u.posToVal(s.top, "y")] };
        u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false); escalaXY(p); }],
    },
  }, [[0, 1], [null, null]], p.area);
  const lei = document.createElement("div"); lei.className = "xy-leitura"; p.area.appendChild(lei);
  p.u.over.addEventListener("dblclick", () => { p.xyZoom = null; escalaXY(p); });
  p.u.over.addEventListener("mousemove", (e) => {        // o ponto da trajetória mais perto do mouse (em pixels)
    let best = null, dmin = 12 * 12;
    for (const cv of p.curvas || []) for (let k = 0; k < cv.x.length; k++) {
      const dx = p.u.valToPos(cv.x[k], "x") - e.offsetX, dy = p.u.valToPos(cv.y[k], "y") - e.offsetY, d = dx * dx + dy * dy;
      if (d < dmin) { dmin = d; best = { cv, t: cv.t[k], x: cv.x[k], y: cv.y[k] }; } }
    if ((best && best.t) !== (p.xyHover && p.xyHover.t)) { p.xyHover = best; p.u.redraw(false, false); leituraXY(p); }
  });
  p.u.over.addEventListener("mouseleave", () => { if (p.xyHover) { p.xyHover = null; p.u.redraw(false, false); leituraXY(p); } });
  atualizaXY(p);
  pedeXY(p);                                             // online, o Run andando: a janela ou os sinais podem ter mudado
}
// a configuração (XY ▾): o modo, os sinais, θ, os pares e Z, a média, a janela de tempo e a escala igual
function menuXY(p) {
  const m = document.createElement("div"); m.className = "menu menu-xy";
  const desenha = () => {
    const xy = p.xy, cs = catalogo().filter((c) => temSinal(A, c.canal) || (B && temSinal(B, c.canal)));
    const sel = (cls, atual, vazio) => `<select class="${cls}">${vazio ? `<option value="">—</option>` : ""}${cs.map((c) =>
      `<option value="${escH(c.canal)}"${c.canal === atual ? " selected" : ""}>${escH(c.rotulo)}</option>`).join("")}${atual && !cs.some((c) => c.canal === atual) ? `<option value="${escH(atual)}" selected>${escH(atual)}</option>` : ""}</select>`;
    const num = (cls, v, extra = "") => `<input type="number" step="any" class="${cls}" value="${+(+v).toPrecision(8)}"${extra}>`;
    let h = `<div class="menu-topo"><b>${escH(tr("scope.xy.config"))}</b><button class="menu-fecha" type="button" title="${escH(tr("scope.p.fechar_esc"))}">×</button></div>
      <div class="seg">${XY_MODOS.map((k) => `<button data-modo="${k}" class="${xy.modo === k ? "ativo" : ""}" title="${escH(tr(`scope.xy.t_m_${k}`))}">${escH(tr(`scope.xy.m_${k}`))}</button>`).join("")}</div>`;
    if (xy.modo === "livre") h += `<label>X ${sel("xy-x", xy.x)}</label><label>Y ${sel("xy-y", xy.y)}</label>`;
    else if (xy.modo === "vetor") {
      h += `<label>a ${sel("xy-a", xy.a)}</label><label>b ${sel("xy-b", xy.b)}</label><label>c ${sel("xy-c", xy.c)}</label>
        <label title="${escH(tr("scope.xy.t_dq"))}"><input type="checkbox" class="xy-dq"${xy.dq ? " checked" : ""}> ${escH(tr("scope.xy.dq"))}</label>`;
      if (xy.dq) h += `<div class="xy-th"><label><input type="radio" name="xy-th-${p.id}" value="wt"${xy.th.fonte === "wt" ? " checked" : ""}> θ = 2π·f·t + φ₀</label>
        <label class="rec" title="${escH(tr("scope.xy.t_f"))}">f ${num("xy-f", xy.th.f)} Hz · φ₀ ${num("xy-fase", xy.th.fase)}°</label>
        <label><input type="radio" name="xy-th-${p.id}" value="sinal"${xy.th.fonte === "sinal" ? " checked" : ""}> ${escH(tr("scope.xy.th_sinal"))} ${sel("xy-th", xy.th.canal, true)}</label></div>`;
    } else xy.pares.forEach((q, j) => { h += `<div class="xy-par"><b>${escH(tr("scope.xy.par", { n: j + 1 }))}</b><label>u ${sel(`xy-u xy-${j}`, q.u, j > 0)}</label>
        <label>i ${sel(`xy-i xy-${j}`, q.i, j > 0)}</label><label title="${escH(tr("scope.xy.t_z"))}">Z ${num(`xy-z xy-${j}`, q.z)} Ω</label></div>`; });
    const J = xy.jan;
    h += `<label title="${escH(tr("scope.xy.t_media"))}">${escH(tr("scope.xy.media"))} ${num("xy-media", xy.media, ' min="0"')} µs</label>
      <label>${escH(tr("scope.xy.janela"))} <select class="xy-jan">${XY_JANELAS.map((k) => `<option value="${k}"${J.tipo === k ? " selected" : ""}>${escH(tr(`scope.xy.j_${k}`))}</option>`).join("")}</select></label>`;
    if (J.tipo === "ultimos") h += `<label class="rec">N ${num("xy-n", J.n, ' min="0"')} · f ${num("xy-f0", J.f0, ' min="0"')} Hz</label>`;
    if (J.tipo === "faixa") h += `<label class="rec">t₀ ${num("xy-t0", J.t0)} · t₁ ${num("xy-t1", J.t1)} ms</label>`;
    h += `<label title="${escH(tr("scope.xy.t_iguais"))}"><input type="checkbox" class="xy-iguais"${xy.iguais ? " checked" : ""}> ${escH(tr("scope.xy.iguais"))}</label>`;
    m.innerHTML = h;
    const muda = (f) => { f(p.xy); p.xyZoom = null; guardaLayout(); criaGrafico(p); poeAjudaXY(p); desenha(); };
    m.querySelector(".menu-fecha").onclick = () => m.remove();
    m.querySelectorAll("[data-modo]").forEach((b) => b.onclick = () => muda((x) => { x.modo = b.dataset.modo; }));
    const liga = (cls, f, ev = "onchange") => m.querySelectorAll(cls).forEach((e) => { e[ev] = () => muda((x) => f(x, e)); });
    liga(".xy-x", (x, e) => { x.x = e.value; }); liga(".xy-y", (x, e) => { x.y = e.value; });
    for (const k of "abc") liga(`.xy-${k}`, (x, e) => { x[k] = e.value; });
    liga(".xy-dq", (x, e) => { x.dq = e.checked; });
    liga(`input[name="xy-th-${p.id}"]`, (x, e) => { x.th.fonte = e.value; });
    liga(".xy-th", (x, e) => { x.th.canal = e.value; if (e.value) x.th.fonte = "sinal"; });
    liga(".xy-f", (x, e) => { if (e.value !== "" && isFinite(+e.value)) x.th.f = +e.value; });   // f < 0: a sequência negativa
    liga(".xy-fase", (x, e) => { if (e.value !== "" && isFinite(+e.value)) x.th.fase = +e.value; });
    for (const j of [0, 1]) {
      liga(`.xy-u.xy-${j}`, (x, e) => { x.pares[j].u = e.value; }); liga(`.xy-i.xy-${j}`, (x, e) => { x.pares[j].i = e.value; });
      liga(`.xy-z.xy-${j}`, (x, e) => { if (e.value !== "" && isFinite(+e.value)) x.pares[j].z = +e.value; });
    }
    liga(".xy-media", (x, e) => { if (+e.value >= 0) x.media = +e.value; });
    liga(".xy-jan", (x, e) => { x.jan.tipo = e.value; });
    liga(".xy-n", (x, e) => { if (+e.value > 0) x.jan.n = +e.value; }); liga(".xy-f0", (x, e) => { if (+e.value > 0) x.jan.f0 = +e.value; });
    liga(".xy-t0", (x, e) => { if (e.value !== "") x.jan.t0 = +e.value; }); liga(".xy-t1", (x, e) => { if (e.value !== "") x.jan.t1 = +e.value; });
    liga(".xy-iguais", (x, e) => { x.iguais = e.checked; });
  };
  desenha();
  return m;
}
function poeAjudaXY(p) {                                 // o (i) aberto: o que o modo de agora desenha (as fórmulas; o U–Z·i do Gecko)
  const box = p.el && p.el.querySelector(".xy-ajuda");
  if (box && !box.hidden && p.xy) box.innerHTML = `<b>${escH(tr(`scope.xy.m_${p.xy.modo}`))}</b>` + [`scope.xy.aj_${p.xy.modo}`, "scope.xy.aj_comum"].map((k) => `<p>${escH(tr(k))}</p>`).join("");
}

// ---------------------------------------------------------------- o gatilho (Marcelo, 19/12: "o scope precisa ganhar um modo
// Trigger igual osciloscópio de verdade"). Um modo de cada painel do tempo: no lugar da rodada inteira, as varreduras em
// volta de cada disparo, como num osciloscópio digital — a forma de onda parada, mesmo com a rodada andando. A conta fica no
// servidor do scope (scope/gatilho.py, GET gatilho): a página manda a fonte, a borda, o nível, a histerese, a janela, o
// pré-disparo, o holdoff, o modo e a persistência, e recebe as varreduras prontas, num número fixo de pontos (o da largura do
// gráfico). Ao vivo, pede a cada redesenho (um pedido por vez por painel); numa gravação, a cada mudança, e ◀ ▶ andam de um
// disparo ao outro. O nível se arrasta no gráfico (a linha tracejada com o T, quando a fonte é um sinal do painel); os
// cursores A e B medem o tempo desde o disparo (no TCA785, o ângulo de disparo: da passagem por zero ao pulso).
// Comparando, a B tem as suas varreduras (o mesmo gatilho, na mesma fonte e no mesmo índice de disparo), tracejadas como
// sempre. O Medir (Fourier, potência) mede a partir do disparo na tela; fora do gatilho fica o tempo comum entre painéis (o
// eixo aqui é o tempo desde o disparo)
const GAT_BORDAS = ["subida", "descida", "qualquer", "mudanca"], GAT_MODOS = ["auto", "normal", "unico"], GAT_PERSIST = [1, 2, 4, 8, 16];
const GAT_SIMBOLO = { subida: "↑", descida: "↓", qualquer: "↕", mudanca: "Δ" };
// a borda Mudança (22/12: "um gráfico travar quando mudou, e o outro continuar"): sem nível nem histerese. A fonte sai de onde
// estava estável; ao vivo, só o Único e o Normal
const mudGat = (G) => G.borda === "mudanca";
const modoGat = (G) => (mudGat(G) && G.modo === "auto" ? "unico" : G.modo);   // a Mudança não tem o Auto: vale o Único, e o Auto volta com a outra borda
const GAT_PADRAO = { on: false, fonte: "", borda: "subida", nivel: 0, hist: 0, janela: 0.02, pre: 0.1, holdoff: 0, modo: "auto", n: 1,
                     cur: { on: false, a: 0, b: 1 } };
function novoGat(c) {                                     // o gatilho do layout guardado ou importado, conferido campo a campo
  const o = Object.assign({}, GAT_PADRAO, c && typeof c === "object" ? c : {}), cur = Object.assign({}, GAT_PADRAO.cur, o.cur && typeof o.cur === "object" ? o.cur : {});
  const n = (v, pad, lo, hi) => (v !== "" && v !== null && v !== true && Number.isFinite(+v) && +v >= lo && +v <= hi ? +v : pad);
  return { on: !!o.on, fonte: typeof o.fonte === "string" ? o.fonte : "", borda: GAT_BORDAS.includes(o.borda) ? o.borda : "subida",
    nivel: n(o.nivel, 0, -Infinity, Infinity), hist: n(o.hist, 0, 0, Infinity), janela: n(o.janela, 0.02, 1e-12, 1e6), janela0: n(o.janela0, null, 1e-12, 1e6), pre: n(o.pre, 0.1, 0, 1),
    holdoff: n(o.holdoff, 0, 0, 1e6), modo: GAT_MODOS.includes(o.modo) ? o.modo : "auto", n: GAT_PERSIST.includes(+o.n) ? +o.n : 1,
    cur: { on: !!cur.on, a: n(cur.a, 0, -Infinity, Infinity), b: n(cur.b, 1, -Infinity, Infinity) } };
}
const gatOn = (p) => !!(p && p.gat && p.gat.on && !p.xy && !bancDe(p));
const gatVivo = () => modo === "vivo";                   // ao vivo: os modos Auto, Normal e Único; numa gravação, ◀ ▶
const runAcabou = () => gatVivo() && ehBancada(A) && !!(A.parado || A.terminou);   // nada mais dispara: vale a última vez que se armou, com as capturas dela
function armaGat(p) {                                     // armado agora (o Único; num Run, também o Normal)
  if (runAcabou()) { p.gatCongelado = false; return; }
  const D = (guardado || A || {}).dados, fim = D && D.t && D.t.length ? D.t[D.t.length - 1] : 0;   // com o Pausar, a rodada segue: o agora é o dela
  const t = A && A.terminou && !ehBancada(A) ? 0 : fim;  // a rodada com tempo final que já acabou não traz mais nada: vale o 1º disparo dela
  const ar = { rodada: (A && A.meta && A.meta._rodada_vivo) || "", t, de: t };
  p.gatCongelado = false; p.gatArmado = ar; setTimeout(() => registraGat(p, ar), 0);
  if (modoGat(p.gat) === "unico") p.gatRes = null;       // o painel volta ao vivo já no clique, sem a captura passada
  if (!p.gatRes) p.gatMed = p.gatPega = p.gatEspera0 = null;   // (nem no Medir)
  p.gatLogo = 0;
}
// o Run sabe na hora que se armou: com o Pausar o pedido só ia ao desmarcar, e online ele espera o orçamento dos bytes do
// anterior (segundos, com muitas varreduras); o disparo desse meio-tempo passava. (Depois do clique, com as escolhas dele prontas)
const soRenova = (q) => { q.set("n", 1); q.set("pontos", 100); q.set("so", 1); return q; };   // o pedido que não desenha: um disparo achado por ele não vale por visto
function registraGat(p, ar) {
  if (p.gatArmado !== ar || !gatOn(p) || !p.gat.fonte || !runNoAr() || modoGat(p.gat) === "auto") return;
  const q = soRenova(pedidoGat(p, A)); p.gatFoi = performance.now();
  fetch(`gatilho?${q}`).then((r) => r.arrayBuffer()).catch(() => {});
}
// quem refaz os painéis (outra aba que mudou o layout, as visões, recarregar a página) não desarma nem arma de novo: cada um
// segue com o instante em que foi armado, e com a captura desta vez
const chaveArmado = (p) => {                              // o título, a fonte e, entre painéis iguais nisso, a ordem
  const igual = (q) => q.titulo === p.titulo && q.gat && p.gat && q.gat.fonte === p.gat.fonte, ps = paineis(), i = ps.indexOf(p);
  return JSON.stringify([p.titulo, p.gat && p.gat.fonte, ps.slice(0, i < 0 ? ps.length : i).filter(igual).length]);
};
let armados = [];                                         // os dos painéis de antes, que os refeitos ainda não retomaram (sem dados, esperam)
const armadosDe = () => { const v = paineis().filter((p) => gatOn(p) && p.gatArmado).map((p) => ({ k: chaveArmado(p), rodada: p.gatArmado.rodada, t: p.gatArmado.t }));
  return v.concat(armados.filter((x) => x && !v.some((y) => y.k === x.k))).slice(0, 100); };
try { armados = JSON.parse(sessionStorage.getItem("maisim-scope-armados")) || []; if (!Array.isArray(armados)) armados = []; } catch (e) { /* sem o de antes */ }
window.addEventListener("pagehide", () => { try { sessionStorage.setItem("maisim-scope-armados", JSON.stringify(armadosDe())); } catch (e) { /* ok */ } });
function retomaArmado(p, rodada) {
  const i = p.gatArmado ? -1 : armados.findIndex((x) => x && x.k === chaveArmado(p) && x.rodada === rodada && Number.isFinite(x.t));
  if (i >= 0) { const [x] = armados.splice(i, 1); p.gatArmado = { rodada, t: x.t, de: x.t }; }
}
const janelaGat = (G) => [G.janela * G.pre, G.janela * (1 - G.pre)];   // s antes e depois do disparo
function marcaGat(p) {
  p.el.classList.toggle("gat", gatOn(p));
  const b = p.el.querySelector(".b-gat"); if (b) { b.classList.toggle("ativo", gatOn(p)); b.setAttribute("aria-pressed", String(gatOn(p))); }
}
// os canais crus que o servidor manda (os da série; Σ: as parcelas; p(t): v e i); os do passo fino, que a página
// reconstrói, o gatilho não tem
function canaisGat(p, F) {
  const s = new Set();
  for (const se of p.series || []) { if (se.F !== F) continue; for (const c of se.soma || se.pot || [se.canal]) if (tipo(c) !== "f") s.add(c); }
  return [...s].slice(0, 12);
}
const finosGat = (p) => [...new Set((p.series || []).flatMap((se) => se.soma || se.pot || [se.canal]).filter((c) => tipo(c) === "f"))];
function pedidoGat(p, F, base) {
  const G = p.gat, vivo = gatVivo(), q = new URLSearchParams({ fonte: G.fonte, borda: G.borda, nivel: G.nivel, hist: G.hist, janela: G.janela,
    pre: G.pre, holdoff: G.holdoff });
  if (F.arq) q.set("arq", F.arq); else q.set("rodada", (F.meta && F.meta._rodada_vivo) || "");
  if (base) return q;                                    // o ajuste: só a fonte e a rodada
  if (vivo && F === A) {                                 // quem pede, a vez, e a captura que está na tela: o servidor solta o que era só deste painel
    const c = p.gatRes && p.gatRes.A && p.gatRes.A.cab; p.gatQuem = p.gatQuem || Math.random().toString(36).slice(2, 12); p.gatVez = (p.gatVez || 0) + 1;
    q.set("quem", `${p.gatQuem}.${p.gatVez}`); if (c && c.captura && c.t.length) q.set("tem", c.vigia);
  }
  const rod = (F.meta && F.meta._rodada_vivo) || "";
  if (vivo) retomaArmado(p, rod);
  p.gatLarg = p.u ? p.u.bbox.width : 0;
  q.set("canais", canaisGat(p, F).join(",")); q.set("modo", vivo ? modoGat(G) : "auto"); q.set("n", p.gatN || 1);
  q.set("pontos", Math.round(Math.max(100, Math.min(4000, p.u ? p.u.bbox.width / (devicePixelRatio || 1) : 800))));
  if (runNoAr() && p.med) {                              // a captura do Run vai até o fim da janela do Medir (aberto, ou perto da do gatilho)
    const fim = p.med.tg / 1e3 + p.med.n / p.med.f0;
    if (fim > 0 && Number.isFinite(fim) && (p.med.aberto || fim <= 2 * G.janela)) q.set("medir", fim);
    if (document.hidden) q.set("vive", 75);              // aba escondida: o navegador só acorda a página uma vez por minuto
  }
  if (vivo && modoGat(G) === "unico") {
    // armado: no clique (Único), ou, numa rodada nova (ou num painel que já abriu no Único), no começo dela; "de": de onde
    // olhar, já que antes disso a resposta anterior não achou disparo (armado muito tempo, não relê a rodada inteira)
    if (!p.gatArmado || p.gatArmado.rodada !== rod) p.gatArmado = { rodada: rod, t: 0, de: 0 };
    q.set("desde", p.gatArmado.t); if (p.gatArmado.de > p.gatArmado.t && !A.terminou && !runAcabou()) q.set("de", p.gatArmado.de);
    // (acabou: com outro nível ou outra borda, o disparo pode estar em qualquer lugar dela)
  } else if (!vivo && p.gatEm != null) q.set("em", p.gatEm);
  else q.set("k", vivo || p.gatK == null ? -1 : p.gatK);
  // o Normal num Run (também depois do Parar): só os disparos de depois de ligar, ou do clique; os de antes são da vez passada
  if (vivo && ehBancada(F) && modoGat(G) === "normal" && p.gatArmado && p.gatArmado.rodada === rod) q.set("desde", p.gatArmado.t);
  return q;
}
async function buscaGat(rota, q) {                       // o binário MAIG (scope/servidor.py, corpo_gatilho) ou, no ajuste, o JSON
  const r = await fetch(`${rota}?${q}`);
  if (!r.ok) { const j = await r.json().catch(() => ({})); return { status: r.status, erro: j.erro || String(r.status) }; }
  if (rota === "gatilho/ajuste") return { status: 200, json: await r.json() };
  const buf = await r.arrayBuffer(), dv = new DataView(buf);
  bytesGat += buf.byteLength;
  if (rota === "gatilho/amostras") {                     // b"MAIA": o cabeçalho e os float64 do t e de cada canal
    if (buf.byteLength < 8 || dv.getUint32(0, false) !== 0x4D414941) return { status: 0, erro: "MAIA?" };
    const H = dv.getUint32(4, true), cab = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, H)));
    return { status: 200, cab, dados: Object.fromEntries(cab.canais.map((c, j) => [c, Array.from(new Float64Array(buf, 8 + H + j * cab.n * 8, cab.n), (x) => (Number.isFinite(x) ? x : null))])) };
  }
  if (buf.byteLength < 8 || dv.getUint32(0, false) !== 0x4D414947) return { status: 0, erro: "MAIG?" };   // "MAIG"
  const H = dv.getUint32(4, true), cab = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, H)));
  const base = Math.ceil((8 + H) / 4) * 4, n = cab.n_x, nc = cab.canais.length;
  const vet = (j) => new Float32Array(buf, base + j * n * 4, n);
  return { status: 200, cab, x: vet(0), varr: cab.t.map((_, i) => Object.fromEntries(cab.canais.map((c, j) => [c, vet(1 + i * nc + j)]))) };
}
// pede as varreduras: um pedido por vez por painel (o que chega no meio fica para depois da resposta); ao vivo, no Único
// já capturado, não pede mais (a tela congela, a rodada continua)
let bytesGat = 0;                                         // o que os pedidos do gatilho trouxeram (o ritmo online)
// o Único armado (e o Normal da Mudança, que só vê pela vigia) sem tela nova para desenhar (o Pausar, o Run pausado, a aba escondida): o Run só vigia enquanto alguém pede, e
// sem este pedido o disparo de depois de 10 s passava. Com o Pausar ou a aba escondida, a captura espera no servidor
function renovaVigia() {
  if (!A || !gatVivo() || !runNoAr()) return;
  for (const p of paineis()) {
    if (!gatOn(p) || !p.u || !p.gat.fonte || (p.gat.modo !== "unico" && !mudGat(p.gat) && !(pausado && p.gat.modo === "normal")) || p.gatCongelado) continue;
    const c = p.gatRes && p.gatRes.A && p.gatRes.A.cab, desenha = !pausado && !document.hidden;
    const logo = desenha || (!document.hidden && (p.gatLogo || 0) < 2);   // com o Pausar, só as duas primeiras depois de armar
    if (performance.now() - (p.gatFoi || 0) < (logo && c && (c.vigiando === false || c.medindo) ? 900 : 3500)) continue;
    if (desenha) { pedeGat(p); continue; }               // o Run pausado: "armando…" vira "armado" sem tela nova
    // com o Pausar, a curva fica; só a linha de estado acompanha ("armando…" vira "armado"), e o disparo espera desmarcar
    const FA = A, ar = p.gatArmado, q = soRenova(pedidoGat(p, A)); p.gatFoi = performance.now(); p.gatLogo = (p.gatLogo || 0) + 1;
    buscaGat("gatilho", q).then((r) => {
      if (A !== FA || p.gatArmado !== ar || !esperaGat(p) || r.status !== 200 || r.cab.t.length) return;
      anotaMede(p, r.cab); p.gatRes = { A: r, B: null }; barraGat(p);
    }).catch(() => {});
  }
}
setInterval(renovaVigia, 1000);
const anotaMede = (p, c) => { p.gatMede = c.estado === "medindo" || c.medindo ? p.gatMede || performance.now() : 0; };   // desde quando a Mudança espera
document.addEventListener("visibilitychange", () => { if (document.hidden) { for (const p of paineis()) p.gatFoi = 0; renovaVigia(); } });
function pedeGat(p) {
  if (!gatOn(p) || !A || !p.u || !p.gat.fonte || (pausado && gatVivo() && p.gatRes)) return;   // (numa gravação, o Pausar não vale)
  if (p.gatPedindo) { p.gatDeNovo = true; return; }
  // online, o Run (A.kib_s: o orçamento por página que o servidor manda com a tela): o próximo pedido espera o tempo que os
  // bytes do anterior levam nesse orçamento (16 varreduras × 4 sinais eram ~200 kB a cada 0,4 s)
  const espera = gatVivo() && A.kib_s && p.gatProx ? p.gatProx - performance.now() : 0;
  if (espera > 0) { if (!p.gatEspera) p.gatEspera = setTimeout(() => { p.gatEspera = null; pedeGat(p); }, espera); return; }
  if (gatVivo() && modoGat(p.gat) === "unico" && p.gatCongelado) return;
  p.gatPedindo = true; p.gatDeNovo = false; p.gatFoi = performance.now();
  const u = p.u, FA = A, FB = B;
  const b0 = bytesGat, qa = pedidoGat(p, FA), G0 = p.gat, ar0 = p.gatArmado, modo0 = G0.modo, borda0 = G0.borda;
  Promise.all([buscaGat("gatilho", qa), FB ? buscaGat("gatilho", pedidoGat(p, FB)) : null]).then(([ra, rb]) => {
    p.gatPedindo = false;
    if (FA.kib_s) p.gatProx = performance.now() + 1000 * (bytesGat - b0) / (FA.kib_s * 1024);
    if (p.u !== u || !gatOn(p) || A !== FA || B !== FB) { if (p.gatDeNovo) pedeGat(p); return; }   // o gráfico ou a rodada mudou no meio: o pedido do novo
    // o Único clicado (ou outro modo, outra borda) com este pedido no ar: a resposta é do de antes, e o disparo dele congelaria a tela
    if (gatVivo() && (p.gat !== G0 || p.gatArmado !== ar0 || G0.modo !== modo0 || G0.borda !== borda0)) { pedeGat(p); return; }
    if (ra.status === 409) { if (p.gatDeNovo) pedeGat(p); return; }            // a rodada ao vivo já é outra: a nova chega pelo "inicio"
    // Normal sem disparo novo: a última varredura fica na tela (como num osciloscópio), com o aviso de que espera
    const velho = p.gatRes && p.gatRes.A, fica = gatVivo() && p.gat.modo === "normal" && ra.status === 200 && (ra.cab.estado === "esperando" || ra.cab.estado === "medindo")
      && velho && velho.status === 200 && velho.cab.t.length && velho.cab.estado !== "auto" && velho.cab.rodada === ra.cab.rodada;   // (ela leva o próprio eixo: o painel pode ter mudado de largura)
    p.gatRes = fica ? { A: Object.assign({}, velho, { cab: Object.assign({}, velho.cab, { estado: "esperando", demais: ra.cab.demais, nunca: ra.cab.nunca, fora: ra.cab.fora, vigiando: ra.cab.vigiando, medindo: ra.cab.medindo || ra.cab.estado === "medindo" }) }), B: null }
      : { A: ra, B: rb && rb.status === 200 ? rb : null };
    if (ra.status === 200) {
      p.gatEm = null;
      if (!gatVivo() && ra.cab.k != null) p.gatK = ra.cab.k;
      if (gatVivo() && modoGat(p.gat) === "unico" && ra.cab.estado === "disparo") p.gatCongelado = true;
      // armado sem disparo até t_fim: o próximo só pode ter começado depois de t_fim − janela (senão já estaria inteiro);
      // mais uma janela de folga, para a histerese ver a fonte do outro lado do nível antes dele, e duas para o servidor saber se
      // o sinal se repete (scope/gatilho.py, repete)
      const ar = p.gatArmado;
      anotaMede(p, ra.cab);
      if (gatVivo() && ar && (ra.cab.estado === "armado" || ra.cab.estado === "medindo") && ra.cab.rodada === ar.rodada) ar.de = Math.max(ar.de, ra.cab.t_fim - 4 * p.gat.janela);
    }
    amostrasGat(p);
    if (p.gatEixo && esperaGat(p)) barraGat(p); else desenhaGat(p);   // (ainda à espera: a tela ao vivo já foi desenhada quando chegou)
    if (p.gatDeNovo) pedeGat(p);
  }).catch(() => { p.gatPedindo = false; if (p.gatDeNovo) pedeGat(p); });
}
function atualizaGat(p) {                                 // ao vivo, a cada lote; numa gravação, só redesenha o que já veio
  if (!p.u) return;
  if (esperaGat(p)) desenhaGat(p);
  if (gatVivo() || !p.gatRes) pedeGat(p); else desenhaGat(p);
}
// à espera do disparo (o Único armado, o Normal antes do 1º), o painel segue ao vivo, como os sem gatilho, e só trava quando
// dispara (Marcelo, 23/12: "não deveria mostrar o modo running e travar só quando o gatilho dispara?"; ficava vazio até lá).
// As amostras são as que a página já tem. O eixo do gráfico continua o do disparo por dentro, com o agora na borda direita: o
// nível e os cursores não mudam de lugar quando ele trava. p.gatEixo: o que se lê no eixo enquanto isso, o tempo desde a borda
// esquerda, como no Run (soma: do eixo de dentro para o tempo da rodada, ms)
const esperaGat = (p) => { const R = p.gatRes && p.gatRes.A;   // (A sem arquivo: a rodada ao vivo, também em Carregar antes de escolher a gravação)
  return gatOn(p) && !!A && !A.arq && !(R && R.status === 200 && R.cab.t.length); };
const telaParada = () => pausado || !gatVivo() || !!(A && (A.parado || A.terminou));
function telaGat(p, fx) {                                 // a tela ao vivo no eixo do disparo: { fx, dados, eixo }, ou null (nada a mostrar ainda)
  const t = A && A.dados && A.dados.t, Z = p.gatZoom; if (!t || !t.length) return null;
  let fim = t[t.length - 1] * 1e3; const ini = t[0] * 1e3;
  if (pausado && p.gatFim && p.gatFim.de === A) fim = Math.min(fim, p.gatFim.t);   // o Pausar numa rodada com tempo final: os dados seguem chegando
  // o eixo de dentro só anda com a tela: parada, o zoom não tira os cursores do ponto do sinal em que estão
  const soma = p.gatFim && p.gatFim.de === A && p.gatFim.t === fim && p.gatFim.soma != null ? p.gatFim.soma : fim - fx.max;
  p.gatFim = { de: A, t: fim, soma };
  if (!(fim > ini)) return null;
  let w = cabeEscala(fx.max - fx.min, fim - ini) ? fx.max - fx.min : fim - ini;   // uma janela maior do que a tela: a tela toda
  if (Z && Z.trecho) { const [a, b] = Z.trecho; if (telaParada() && a < fim && b > ini) { fim = b; w = b - a; } else delete Z.trecho; }
  const D = dadosPainel(p, true), x = D[0], acha = (v) => { let lo = 0, hi = x.length; while (lo < hi) { const m = (lo + hi) >> 1; if (x[m] < v) lo = m + 1; else hi = m; } return lo; };
  const j = Math.max(0, acha(fim - w) - 1), k1 = acha(fim) + 2, n = p.gatN || 1, X = x.slice(j, k1), vazia = new Float64Array(X.length).fill(NaN), max = fim - soma;
  for (let i = 0; i < X.length; i++) X[i] -= soma;
  return { fx: { min: max - w, max }, dados: [X].concat(p.gatSeries.map(({ se, k }) => (k === n - 1 ? D[p.series.indexOf(se) + 1].slice(j, k1) : vazia))),
    eixo: Object.assign(refEixo(max - w, w, fim - w), { soma }) };
}
// o zoom no tempo. À espera, com a tela andando, só a largura, em volta de onde o disparo vai aparecer (como a escala do Run); com
// ela parada (Pausar, o fim da rodada), o trecho escolhido, no tempo da rodada, e a largura fica para quando ela voltar a andar
function zoomGat(p, a, b, soma = p.gatEixo && p.gatEixo.soma) {
  if (!p.gatEixo) { p.gatZoom = [a, b]; return; }
  const G = p.gat, w = b - a, t = A.dados.t, z = cabeEscala(w, Math.min(G.janela * 1e3, larguraTela())) ? [-w * G.pre, w * (1 - G.pre)] : null;
  p.gatZoom = z; if (!telaParada()) return;
  const de = Math.max(a + soma, t[0] * 1e3), ate = Math.min(b + soma, p.gatFim.t); if (!(ate > de)) return;
  const [antes, depois] = janelaGat(G); p.gatZoom = z || [-antes * 1e3, depois * 1e3]; p.gatZoom.trecho = [de, ate];
}
function reamostra(xs, v, x) {                           // v nos instantes xs, lido nos instantes x (linear; fora: NaN)
  const y = new Float64Array(x.length).fill(NaN); let j = 0;
  for (let w = 0; w < x.length; w++) {
    while (j < xs.length - 2 && xs[j + 1] < x[w]) j++;
    if (x[w] < xs[0] || x[w] > xs[xs.length - 1]) continue;
    const a = xs[j], b = xs[j + 1], f = b > a ? (x[w] - a) / (b - a) : 0; y[w] = v[j] + f * (v[j + 1] - v[j]);
  }
  return y;
}
function dadosGat(p) {
  const R = p.gatRes || {}, n = p.gatN || 1, ra = R.A && R.A.status === 200 ? R.A : null, rb = R.B;
  const [antes, depois] = janelaGat(p.gat);
  const x = ra ? Float64Array.from(ra.x, (v) => v * 1e3) : Float64Array.of(-antes * 1e3, depois * 1e3);
  const W = x.length, vazio = () => new Float64Array(W).fill(NaN);
  // a B num eixo diferente (outra amostragem: a envoltória numa, a interpolação na outra): lida no eixo da A
  const xb = rb ? Float64Array.from(rb.x, (v) => v * 1e3) : null, mesmo = !!xb && xb.length === W && xb.every((v, i) => Math.abs(v - x[i]) < 1e-9);
  const pega = (se, k) => {
    const res = se.F === B ? rb : ra; if (!res) return vazio();
    const i = res.varr.length - (n - k); if (i < 0) return vazio();
    const V = res.varr[i], em = (c) => (!V[c] ? null : res === ra || mesmo ? V[c] : reamostra(xb, V[c], x));
    if (se.soma) {
      const y = new Float64Array(W); se.escala = 0;
      for (const c of se.soma) { const v = em(c); let e = 0; for (let w = 0; w < W; w++) { const q = v ? v[w] : NaN; y[w] += q; if (q === q) e = Math.max(e, Math.abs(q)); } se.escala += e; }
      return divide(se, y);
    }
    if (se.pot) { const v = em(se.pot[0]), c = em(se.pot[1]), y = vazio(); if (v && c) for (let w = 0; w < W; w++) y[w] = v[w] * c[w]; return y; }
    const v = em(se.canal), y = vazio(); if (v) for (let w = 0; w < W; w++) y[w] = v[w] * se.ganho + se.desloc;
    return y;
  };
  return [x].concat(p.gatSeries.map(({ se, k }) => pega(se, k)));
}
// a série do painel que é a fonte do gatilho (a A, sem Σ nem p(t)): a linha do nível fica na escala dela (a Mudança não tem nível)
const serieFonte = (p) => (mudGat(p.gat) ? [] : p.series || []).find((se) => se.F === A && !se.soma && !se.pot && se.canal === p.gat.fonte) || null;
function desenhaGat(p) {
  if (!p.u) return;
  if (!gatOn(p)) { barraGat(p); return; }                // o menu mexido antes de ligar: o gráfico é o comum
  const [antes, depois] = janelaGat(p.gat), eraVivo = !!p.gatEixo, espera = esperaGat(p);
  const preso = fixar && !eraVivo && !espera;             // Fixar eixos: a captura que chega é outra imagem, com os eixos dela
  let fx = p.gatZoom ? { min: p.gatZoom[0], max: p.gatZoom[1] } : (preso && p.u.scales.x.min != null ? { min: p.u.scales.x.min, max: p.u.scales.x.max }
    : { min: -antes * 1e3, max: depois * 1e3 });
  const tela = espera ? telaGat(p, fx) : null, dados = tela ? tela.dados : dadosGat(p);
  if (tela) fx = tela.fx; else if (p.gatZoom) delete p.gatZoom.trecho;
  p.gatEixo = tela && tela.eixo;
  p.u.axes[0].label = p.gatEixo ? p.gatEixo.rot : tr("scope.gat.eixo");
  const lb = p.u.root.querySelector(".u-legend .u-series:first-child .u-label"); if (lb) lb.textContent = p.gatEixo ? "t" : tr("scope.gat.eixo");
  const fixaY = fixar && eraVivo === espera, S = p.series.length, nov = S * ((p.gatN || 1) - 1);
  for (let i = 0; i < nov; i++) { const v = !tela && p.u.series[nov + (i % S) + 1].show;   // a persistência: à espera, só a tela ao vivo (16 vezes os pontos dela pesavam)
    if (p.u.series[i + 1].show !== v) p.u.setSeries(i + 1, { show: v }, false); }
  const vis = p.u.series.map((q) => q.show), eP = (s) => !!(p.gatSeries[s - 1] && p.gatSeries[s - 1].se.pot), ses = p.gatSeries.map((q) => q.se);
  let fy = p.yZoom ? { min: p.yZoom[0], max: p.yZoom[1] } : p.yFixo ? { min: p.yFixo[0], max: p.yFixo[1] }
    : (fixaY && p.u.scales.y.min != null ? { min: p.u.scales.y.min, max: p.u.scales.y.max }
      : faixaY(dados, fx.min, fx.max, vis, (s) => !eP(s), ses) || faixaY(dados, fx.min, fx.max, vis, eP, ses));
  const sf = serieFonte(p);                               // a escala automática inclui o nível (a linha não some para fora)
  if (fy && sf && !p.yZoom && !p.yFixo && !fixaY) { const yn = p.gat.nivel * sf.ganho + sf.desloc;
    if (Number.isFinite(yn)) { const m = 0.05 * (Math.max(fy.max, yn) - Math.min(fy.min, yn));   // 5 % do que se vai ver, com o nível: a
      fy = { min: Math.min(fy.min, yn - m), max: Math.max(fy.max, yn + m) }; } }   // fonte parada tem uma faixa mínima, e a linha ficava na borda
  const sp = temPot(p) && p.u.scales.p;
  const fp = !sp ? null : p.pZoom ? { min: p.pZoom[0], max: p.pZoom[1] } : p.pFixo ? { min: p.pFixo[0], max: p.pFixo[1] }
    : (fixaY && sp.min != null ? { min: sp.min, max: sp.max } : faixaY(dados, fx.min, fx.max, vis, eP, ses));
  p.u.setData(dados, false);
  p.u.setScale("x", fx);
  if (fy) p.u.setScale("y", fy);
  if (fp) p.u.setScale("p", fp);
  if (eraVivo !== !!p.gatEixo) p.u.redraw(false, true);   // as marcas do eixo: com as mesmas escalas, o uPlot deixaria as de antes
  const u = p.u, { left, top } = u.cursor;               // a leitura sob o ponteiro parado: sem sair e voltar, o uPlot não a refaz
  if (left >= 0) queueMicrotask(() => { if (p.u === u) { u.setCursor({ left: -10, top: -10 }, false); u.setCursor({ left, top }, false); } });
  barraGat(p);
  const M = p.med;                                        // o Medir: a tabela acompanha o disparo na tela (refaz só se ele mudou)
  if (M && M.aberto) { if (M.fourier) mede(p); if (M.pot.on) medePot(p); }
}
// o disparo (t = 0, vertical), o nível (horizontal, com o T, na escala da fonte quando ela está no painel) e os cursores A e B
function marcasGat(u, p) {
  const C = cores(), g = u.ctx, r = devicePixelRatio || 1, L = u.bbox.left, T = u.bbox.top, W = u.bbox.width, H = u.bbox.height, G = p.gat;
  g.save(); g.lineWidth = r; g.font = `${11 * r}px system-ui, sans-serif`; g.textBaseline = "top";
  const x0 = u.valToPos(0, "x", true);
  if (!p.gatEixo && x0 >= L && x0 <= L + W) { g.strokeStyle = C.faixaBorda; g.setLineDash([2 * r, 3 * r]);   // (à espera, ainda não há disparo)
    g.beginPath(); g.moveTo(x0, T); g.lineTo(x0, T + H); g.stroke();
    g.setLineDash([]); g.fillStyle = C.faixaBorda; g.beginPath(); g.moveTo(x0 - 5 * r, T); g.lineTo(x0 + 5 * r, T); g.lineTo(x0, T + 7 * r); g.fill(); }
  const sf = serieFonte(p); p.gatNivelPx = null;
  if (sf) {
    const yv = G.nivel * sf.ganho + sf.desloc, y = u.valToPos(yv, "y", true);
    if (y >= T && y <= T + H) {
      p.gatNivelPx = u.valToPos(yv, "y");
      g.strokeStyle = sf.cor; g.setLineDash([6 * r, 4 * r]); g.beginPath(); g.moveTo(L, y); g.lineTo(L + W, y); g.stroke(); g.setLineDash([]);
      g.fillStyle = sf.cor; g.beginPath(); g.moveTo(L + W, y); g.lineTo(L + W - 9 * r, y - 6 * r); g.lineTo(L + W - 9 * r, y + 6 * r); g.fill();
      g.textAlign = "right"; g.textBaseline = "bottom"; g.fillText(`T ${GAT_SIMBOLO[G.borda]} ${+(+G.nivel).toPrecision(4)}`, L + W - 12 * r, y - 3 * r);
    }
  }
  if (G.cur.on) for (const [k, v] of [["A", G.cur.a], ["B", G.cur.b]]) {
    const x = u.valToPos(v, "x", true); if (!(x >= L && x <= L + W)) continue;
    g.strokeStyle = C.eixo; g.setLineDash([]); g.beginPath(); g.moveTo(x, T); g.lineTo(x, T + H); g.stroke();
    g.fillStyle = C.eixo; g.textAlign = "left"; g.textBaseline = "top"; g.fillText(k, x + 3 * r, T + 2 * r);
  }
  g.restore();
}
const comAlfa = (cor, a) => { const m = /^#([0-9a-f]{6})$/i.exec(cor || ""); if (!m) return cor; const n = parseInt(m[1], 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`; };
function criaGraficoGat(p) {
  if (p.u) { p.u.destroy(); p.u = null; }
  p.gatEixo = null;
  p.area.innerHTML = ""; p.semDados = false;
  if (!A || !p.sinais.length) { p.area.innerHTML = `<div class="vazio">${escH(tr(A ? "scope.p.vazio_sinais" : "scope.p.aguardando"))}</div>`; return; }
  p.series = seriesDe(p);
  if (!p.series.length) {
    p.semDados = !!(A && A.dados && A.dados.t && A.dados.t.length);
    p.area.innerHTML = `<div class="vazio">${escH(tr("scope.p.nao_existem"))}</div>`; return;
  }
  const G = p.gat, n = p.gatN = gatVivo() && modoGat(G) === "unico" ? 1 : G.n;
  p.gatSeries = []; for (let k = 0; k < n; k++) for (const se of p.series) p.gatSeries.push({ se, k });
  // a persistência: a varredura mais nova na cor do sinal; as de antes cada vez mais apagadas
  const alfa = (k) => (k === n - 1 ? 1 : 0.12 + 0.5 * (k + 1) / n);
  let mudando = false;
  p.u = new uPlot({
    width: Math.max(200, p.el.clientWidth - 14), height: alturaDe(p),
    scales: Object.assign({ x: { time: false, auto: false } }, temPot(p) ? { p: { auto: true } } : {}),
    series: [{ label: tr("scope.gat.eixo"), value: (u, v) => v == null ? "–" : p.gatEixo ? fmtInstante(v + p.gatEixo.soma, (u.scales.x.max - u.scales.x.min) / 2000) : v.toFixed(4) }].concat(p.gatSeries.map(({ se, k }) => ({
      label: se.rot, stroke: k === n - 1 ? se.cor : comAlfa(se.cor, alfa(k)), width: (se.largura || 1.3) * (k === n - 1 ? 1 : 0.8), dash: se.dash,
      points: { show: false }, scale: escalaDe(se), show: mostraSe(p, se), paths: se.degrau ? uPlot.paths.stepped({ align: 1 }) : undefined,
      value: (u, v) => { const r = fmtLegenda(v == null || isNaN(v) ? v : se.soma && Math.abs(v) <= 1e-9 * (se.escala || 0) ? 0 : (v - se.desloc) / se.ganho);
        return se.pot && r !== "–" ? `${r} W` : r; } }))),
    axes: eixosTempo(p, tr("scope.gat.eixo")),
    cursor: { drag: dragDe(p.modo), bind: { dblclick: () => null } },
    legend: { live: true },
    hooks: {
      draw: [(u) => faixaMed(u, p), (u) => marcasGat(u, p)],
      setSelect: [(u) => {                                // o retângulo arrastado: o zoom deste painel (no tempo desde o disparo)
        if (p.arrastoMed) {                               // Shift: a janela do Medir, como fora do gatilho
          p.arrastoMed = false; const s = u.select, largura = s.width, a = u.posToVal(s.left, "x"), b = u.posToVal(s.left + s.width, "x");
          u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);   // (zera o u.select: a largura foi lida antes)
          if (largura > 2) intervaloMed(p, a, b);
          return;
        }
        const s = u.select, fazX = u.cursor.drag.x && s.width > 2, fazY = u.cursor.drag.y && s.height > 2;
        if (!fazX && !fazY) return;
        if (fazX) zoomGat(p, u.posToVal(s.left, "x"), u.posToVal(s.left + s.width, "x"));
        if (fazY) { p.yZoom = [u.posToVal(s.top + s.height, "y"), u.posToVal(s.top, "y")];
          if (p.eixoP && u.scales.p && u.scales.p.min != null) p.pZoom = [u.posToVal(s.top + s.height, "p"), u.posToVal(s.top, "p")]; }
        u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false); desenhaGat(p);
      }],
      setSeries: [(u, i) => {                             // um clique na legenda (a da varredura mais nova): as de antes vão junto
        if (mudando || i == null || !p.gatSeries[i - 1]) return;
        const se = p.gatSeries[i - 1].se, show = u.series[i].show; mudando = true;
        p.gatSeries.forEach((q, j) => { if (q.se === se && j + 1 !== i && u.series[j + 1].show !== show) u.setSeries(j + 1, { show }); });
        mudando = false;
        if (se.soma || se.pot) (p.med.oculta = p.med.oculta || {})[ocultaDe(se)] = !show;
        else if (show) p.espFora.delete(chaveSe(se)); else p.espFora.add(chaveSe(se));
        guardaLayout(); desenhaGat(p);
      }],
    },
  }, dadosGat(p), p.area);
  const linhas = p.u.root.querySelectorAll(".u-legend .u-series");          // na legenda, só a varredura mais nova
  p.gatSeries.forEach(({ k }, i) => { if (k < n - 1 && linhas[i + 1]) linhas[i + 1].style.display = "none"; });
  legendaMat(p); eixoTLegivel(p);
  const barra = document.createElement("div"); barra.className = "gat-barra";
  barra.innerHTML = `<span class="g-nav"><button class="g-ant" title="${escH(tr("scope.gat.t_ant"))}" data-tr-title="scope.gat.t_ant">◀</button><button class="g-prox" title="${escH(tr("scope.gat.t_prox"))}" data-tr-title="scope.gat.t_prox">▶</button><button class="g-ult" title="${escH(tr("scope.gat.t_ult"))}" data-tr-title="scope.gat.t_ult">▶|</button></span>
    <span class="g-modos">${GAT_MODOS.map((m) => `<button data-m="${m}" title="${escH(tr(`scope.gat.t_m_${m}`))}" data-tr-title="scope.gat.t_m_${m}" data-tr="scope.gat.m_${m}">${escH(tr(`scope.gat.m_${m}`))}</button>`).join("")}</span>
    <span class="g-estado" role="status"></span>
    <button class="g-cur" title="${escH(tr("scope.gat.t_cursores"))}" data-tr-title="scope.gat.t_cursores" data-tr="scope.gat.cursores">${escH(tr("scope.gat.cursores"))}</button><span class="g-leitura"></span>`;
  p.area.appendChild(barra);
  const vai = (k) => { p.gatK = k; p.gatEm = null; pedeGat(p); };
  barra.querySelector(".g-ant").onclick = () => vai(Math.max(0, (p.gatK == null ? 0 : p.gatK) - 1));
  barra.querySelector(".g-prox").onclick = () => vai(p.gatK == null ? -1 : p.gatK + 1);
  barra.querySelector(".g-ult").onclick = () => vai(-1);
  barra.querySelectorAll(".g-modos button").forEach((b) => b.onclick = () => {
    const arma = b.dataset.m === "unico", eraN = p.gatN;
    G.modo = b.dataset.m; p.gatCongelado = p.gatNovo = false;
    if (arma || (gatVivo() && ehBancada(A))) armaGat(p); else p.gatArmado = null;
    guardaLayout();
    if (esperaGat(p)) p.gatRes = null;                    // (uma resposta sem varredura não segura o pedido do outro modo, com o Pausar)
    if ((arma ? 1 : G.n) !== eraN) criaGrafico(p); else { desenhaGat(p); pedeGat(p); }
  });
  barra.querySelector(".g-cur").onclick = () => {
    G.cur.on = !G.cur.on;
    const [antes, depois] = janelaGat(G), X = p.u.scales.x, [a, b] = p.gatEixo ? [X.min, X.max] : [-antes * 1e3, depois * 1e3];   // fora da janela: a 1/4 e a 3/4 dela
    if (G.cur.on && !(G.cur.a >= a && G.cur.a <= b && G.cur.b >= a && G.cur.b <= b)) { G.cur.a = a + (b - a) / 4; G.cur.b = a + 3 * (b - a) / 4; }
    guardaLayout(); p.u.redraw(false, false); barraGat(p);
  };
  // arrastar a linha do nível (o gatilho pede de novo a cada resposta) ou os cursores; perto (±6 px), o ponteiro avisa
  const perto = (e) => { const ds = [];
    if (p.gatNivelPx != null) ds.push(["nivel", Math.abs(p.gatNivelPx - e.offsetY)]);
    if (G.cur.on) ds.push(["a", Math.abs(p.u.valToPos(G.cur.a, "x") - e.offsetX)], ["b", Math.abs(p.u.valToPos(G.cur.b, "x") - e.offsetX)]);
    const m = ds.sort((x, y) => x[1] - y[1])[0]; return m && m[1] <= 6 ? m[0] : null; };
  p.u.over.addEventListener("mousemove", (e) => { if (p.gatArrasta) return; const k = perto(e); p.u.over.style.cursor = !k ? "" : k === "nivel" ? "ns-resize" : "ew-resize"; });
  p.u.over.addEventListener("mousedown", (e) => {
    const k = e.button === 0 && perto(e); if (!k) return;
    e.preventDefault(); e.stopImmediatePropagation(); p.gatArrasta = k;
    const caixa = p.u.over.getBoundingClientRect(), u = p.u;
    const move = (ev) => {
      if (p.u !== u) return;
      if (k === "nivel") { const sf = serieFonte(p); if (!sf) return;
        G.nivel = +(((u.posToVal(Math.max(0, Math.min(caixa.height, ev.clientY - caixa.top)), "y") - sf.desloc) / sf.ganho).toPrecision(5));
        p.gatEm = gatVivo() ? null : (p.gatRes && p.gatRes.A && p.gatRes.A.cab && p.gatRes.A.cab.t.slice(-1)[0]);
        u.redraw(false, false); pedeGat(p);
      } else { G.cur[k] = u.posToVal(Math.max(0, Math.min(caixa.width, ev.clientX - caixa.left)), "x"); u.redraw(false, false); barraGat(p); }
    };
    const solta = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", solta); p.gatArrasta = null; guardaLayout(); };
    window.addEventListener("mousemove", move); window.addEventListener("mouseup", solta);
  }, true);
  p.u.over.addEventListener("mousedown", (e) => {     // Shift: o arrasto escolhe a janela do Medir (só no tempo)
    if (!e.shiftKey || e.button !== 0 || p.gatArrasta) return;
    p.arrastoMed = true; p.u.cursor.drag.x = true; p.u.cursor.drag.y = false;
    window.addEventListener("mouseup", () => setTimeout(() => {
      p.arrastoMed = false; if (p.u) { const d = dragDe(p.modo); p.u.cursor.drag.x = d.x; p.u.cursor.drag.y = d.y; }
    }, 0), { once: true });
  }, true);
  p.u.over.addEventListener("dblclick", (e) => { if (!perto(e)) reseta(p); });
  p.u.over.addEventListener("wheel", (e) => {           // Ctrl + roda: zoom no tempo desde o disparo; com Shift, na vertical
    if (!e.ctrlKey) return;
    e.preventDefault();
    const f = e.deltaY < 0 ? 0.8 : 1.25, k = e.shiftKey ? "y" : "x", off = e.shiftKey ? e.offsetY : e.offsetX;
    const v = p.u.posToVal(off, k), mn = p.u.scales[k].min, mx = p.u.scales[k].max, z = [v - (v - mn) * f, v + (mx - v) * f];
    if (k === "x") zoomGat(p, ...z); else p.yZoom = z;
    desenhaGat(p);
  }, { passive: false });
  desenhaGat(p);
  pedeGat(p);
}
// a linha embaixo do gráfico: onde está (o disparo, ou por que não há), os botões do modo (ao vivo) ou ◀ ▶ (gravação), os cursores
function barraGat(p) {
  const b = p.area && p.area.querySelector(".gat-barra"); if (!b) return;
  const G = p.gat, vivo = gatVivo(), R = p.gatRes && p.gatRes.A, c = R && R.cab;
  b.querySelector(".g-nav").hidden = vivo; b.querySelector(".g-modos").hidden = !vivo;
  const mud = mudGat(G); b.querySelector('.g-modos [data-m="auto"]').hidden = mud;   // sem mudança, o Auto seria o painel sem gatilho
  b.querySelectorAll(".g-modos button").forEach((x) => { const e = x.dataset.m === modoGat(G); x.classList.toggle("ativo", e); x.setAttribute("aria-pressed", String(e)); });
  b.querySelector(".g-cur").classList.toggle("ativo", G.cur.on);
  const res = p.gat.janela, ms = (t) => (longaRun() && t * 1e3 >= T_GRANDE ? fmtInstante(t * 1e3, res) : `${(t * 1e3).toFixed(3)} ms`), tUlt = c && c.t.length ? c.t[c.t.length - 1] : null;
  let txt, alerta = false;
  if (!G.fonte) { txt = tr("scope.gat.st_sem_fonte"); alerta = true; }
  else if (!R) txt = tr(vivo && modoGat(G) !== "auto" ? "scope.gat.st_armando" : "scope.gat.st_pedindo");
  else if (R.status !== 200) { txt = tr("scope.gat.st_erro", { erro: R.erro }); alerta = true; }
  else if (mud && c.fora != null && c.estado !== "disparo") { txt = tr(c.estado === "auto" ? "scope.gat.st_mud_fora" : "scope.gat.st_mud_fora_vivo", { t: ms(c.fora) }); alerta = true; }
  else if (mud && c.nunca && c.estado !== "disparo") { txt = tr("scope.gat.st_mud_demais"); alerta = true; }   // (nem a vigia nem a tela do Run têm lugar para ela)
  else if (c.estado === "medindo" || c.medindo) {          // a Mudança: a fonte ainda não parou; há mais de 4 s, a saída
    const dica = p.gatMede && performance.now() - p.gatMede > 4000;
    txt = tr("scope.gat.st_medindo"); if (c.estado === "disparo") txt = `${tr("scope.gat.st_vivo", { t: ms(tUlt) })} · ${txt}`;   // (o Normal, com a última na tela)
    if (dica) { txt += ` (${tr("scope.gat.st_medindo_dica")})`; alerta = true; }
  }
  else if (c.estado === "armado" || (mud && c.estado === "esperando")) txt = tr(c.vigiando === false ? "scope.gat.st_armando" : mud ? "scope.gat.st_armado_mud" : "scope.gat.st_armado");   // o Run ainda não vigia: ~0,3 s
  else if (c.estado === "esperando") { txt = tr("scope.gat.st_esperando"); alerta = true; }
  else if (c.estado === "auto" && mud) { txt = tr("scope.gat.st_mud_nenhuma"); alerta = true; }
  else if (c.estado === "auto") { txt = tr(c.disparos || vivo ? "scope.gat.st_auto" : "scope.gat.st_nenhum"); alerta = true; }
  else if (vivo && modoGat(G) === "unico") txt = tr("scope.gat.st_capturado", { t: ms(tUlt) });
  else if (vivo) txt = tr("scope.gat.st_vivo", { t: ms(tUlt) });
  else txt = tr("scope.gat.st_grav", { k: c.k + 1, n: c.disparos, t: ms(tUlt) });
  const extra = [];
  if (c && c.demais && !(mud && c.nunca) && (c.estado === "armado" || c.estado === "esperando" || c.estado === "medindo")) { extra.push(tr("scope.gat.demais")); alerta = true; }
  if (c && c.env && c.t.length) extra.push(tr("scope.gat.env"));
  if (c && c.t.length > 1) extra.push(tr("scope.gat.varreduras", { n: c.t.length }));
  const finos = finosGat(p); if (finos.length) extra.push(tr("scope.gat.sem_finos", { lista: finos.join(", ") }));
  const e = b.querySelector(".g-estado"); e.textContent = [`${GAT_SIMBOLO[G.borda]} ${G.fonte}`, txt, ...extra].join(" · "); e.classList.toggle("alerta", alerta);
  p.gatTexto = e.textContent;
  const de = p.gatEixo ? p.gatEixo.base : 0;              // à espera, os cursores se leem no eixo que está na tela
  b.querySelector(".g-leitura").textContent = G.cur.on ? `A ${fmtT(G.cur.a - de)} · B ${fmtT(G.cur.b - de)} · Δt = ${fmtT(G.cur.b - G.cur.a)} · 1/Δt = ${fmtF(G.cur.b !== G.cur.a ? 1e3 / Math.abs(G.cur.b - G.cur.a) : NaN)}` : "";
  const ant = b.querySelector(".g-ant"), prox = b.querySelector(".g-prox");
  ant.disabled = !(c && c.k > 0); prox.disabled = !(c && c.k != null && c.k < c.disparos - 1);
}
const textoGatPng = (p) => [tr("scope.gat.botao"), p.gatTexto || ""].concat(p.gat.cur.on ? [p.area.querySelector(".g-leitura").textContent] : []).join(": ");
function janelaAbsGat(p) {                               // a varredura mais nova, no tempo da rodada (ms): o "Abrir no Figuras"
  const c = p.gatRes && p.gatRes.A && p.gatRes.A.cab; if (!c || !c.t.length) return null;
  const [antes, depois] = janelaGat(p.gat), t = c.t[c.t.length - 1];
  return [(t - antes) * 1e3, (t + depois) * 1e3];
}
// a configuração (Gatilho ▾): ligar, a fonte, a borda, o nível e a histerese, a janela, o pré-disparo, o holdoff, a
// persistência, e o Ajustar (o nível no meio da fonte e a janela de dois períodos, pelo servidor)
// uma parte do "Como usar": o título e o texto; uma linha com "• " é um item, com "1. " um passo
function comoGat(k) {
  const lin = tr(`scope.gat.como_${k}`).split("\n"), sai = [`<h4>${escH(lin.shift())}</h4>`]; let lista = "";
  for (const l of [...lin, ""]) {
    const q = /^(•|\d+\.) (.*)$/.exec(l), tipoL = !q ? "" : q[1] === "•" ? "ul" : "ol";
    if (tipoL !== lista) { if (lista) sai.push(`</${lista}>`); if (tipoL) sai.push(`<${tipoL}>`); lista = tipoL; }
    if (q) { const [, nome, resto] = /^([^:]{1,28}: )?(.*)$/.exec(q[2]); sai.push(`<li>${tipoL === "ul" && nome ? `<b>${escH(nome)}</b>` : escH(nome || "")}${escH(resto)}</li>`); }
    else if (l) sai.push(`<p>${escH(l)}</p>`);
  }
  return sai.join("");
}
function menuGat(p) {
  const m = document.createElement("div"); m.className = "menu menu-gat";
  if (!p.gat) p.gat = novoGat(null);
  let parado = null, como = false;                       // o aviso do Ajustar; o "Como usar" aberto (o menu se redesenha a cada mudança)
  const ajusta = async (primeira) => {
    const G = p.gat; if (!G.fonte || !A) return;
    const r = await buscaGat("gatilho/ajuste", pedidoGat(p, A, true)).catch(() => null), aj = r && r.json && r.json.ajuste;
    if (!aj) return;
    // a fonte parada (um botão solto): o nível no valor dela nunca dispararia; fica o que a pessoa pôs, com o aviso
    parado = aj.parado != null ? { fonte: G.fonte, v: aj.parado } : null;
    // a 1ª vez, ao vivo e com o sinal parado, ou só andando bem devagar (o capacitor atrás da chave aberta: o nível no meio da tela
    // já ficou para trás): a Mudança, que não precisa de nível, já armada (é ligar e mexer na chave)
    if (primeira && gatVivo() && (parado || aj.devagar != null)) {
      parado = { fonte: G.fonte, v: parado ? aj.parado : aj.devagar, mud: parado ? "parado_mud" : "devagar_mud" }; G.borda = "mudanca"; armaGat(p); p.gatRes = null; guardaLayout(); criaGrafico(p);
    }
    if (parado) { desenha(); return; }
    G.nivel = +aj.nivel.toPrecision(5); G.hist = +aj.hist.toPrecision(3); G.pre = aj.pre; if (aj.janela) { G.janela = +aj.janela.toPrecision(5); G.janela0 = null; }
    p.gatEm = null; p.gatK = null; p.gatZoom = null; p.yZoom = null; guardaLayout(); criaGrafico(p); desenha();
  };
  const desenha = () => {
    const G = p.gat, cs = catalogo().filter((c) => tipo(c.canal) !== "f" && (temSinal(A, c.canal) || (B && temSinal(B, c.canal))));
    const num = (cls, v, extra = "") => `<input type="number" step="any" class="${cls}" value="${+(+v).toPrecision(8)}"${extra}>`;
    const rolado = m.scrollTop, semNivel = mudGat(G) ? " hidden" : "";
    m.innerHTML = `<div class="menu-topo"><b>${escH(tr("scope.gat.config"))}</b><button class="menu-fecha" type="button" title="${escH(tr("scope.p.fechar_esc"))}">×</button></div>
      <label title="${escH(tr("scope.gat.t_ligado"))}"><input type="checkbox" class="g-on"${G.on ? " checked" : ""}> ${escH(tr("scope.gat.ligado"))}</label>
      <label>${escH(tr("scope.gat.fonte"))} <select class="g-fonte">${G.fonte ? "" : `<option value="">—</option>`}${cs.map((c) =>
        `<option value="${escH(c.canal)}"${c.canal === G.fonte ? " selected" : ""}>${escH(c.rotulo)}</option>`).join("")}${G.fonte && !cs.some((c) => c.canal === G.fonte) ? `<option value="${escH(G.fonte)}" selected>${escH(G.fonte)}</option>` : ""}</select></label>
      <div class="seg">${GAT_BORDAS.map((k) => `<button data-borda="${k}" class="${G.borda === k ? "ativo" : ""}" title="${escH(tr(`scope.gat.t_b_${k}`))}">${GAT_SIMBOLO[k]} ${escH(tr(`scope.gat.b_${k}`))}</button>`).join("")}</div>
      ${mudGat(G) ? `<p class="g-mud">${escH(tr("scope.gat.mud_nota"))}</p>` : ""}
      <label${semNivel} title="${escH(tr("scope.gat.t_nivel"))}">${escH(tr("scope.gat.nivel"))} ${num("g-nivel", G.nivel)} · ${escH(tr("scope.gat.hist"))} ${num("g-hist", G.hist, ' min="0"')}</label>
      <label title="${escH(tr("scope.gat.t_janela"))}">${escH(tr("scope.gat.janela"))} ${num("g-janela", G.janela * 1e3, ' min="0"')} ms</label>
      <label title="${escH(tr("scope.gat.t_janela"))}">${escH(tr("scope.gat.pre"))} ${num("g-pre", G.pre * 100, ' min="0" max="100"')} %</label>
      <label title="${escH(tr("scope.gat.t_holdoff"))}">${escH(tr("scope.gat.holdoff"))} ${num("g-holdoff", G.holdoff * 1e3, ' min="0"')} ms</label>
      <label title="${escH(tr("scope.gat.t_persist"))}">${escH(tr("scope.gat.persist"))} <select class="g-n">${GAT_PERSIST.map((k) => `<option value="${k}"${G.n === k ? " selected" : ""}>${k}</option>`).join("")}</select></label>
      <button class="g-ajusta"${semNivel} title="${escH(tr("scope.gat.t_ajusta"))}">${escH(tr("scope.gat.ajusta"))}</button>
      ${parado ? `<p class="g-parado" role="status">${escH(tr(`scope.gat.${parado.mud || "parado"}`, { fonte: (cs.find((c) => c.canal === parado.fonte) || { rotulo: parado.fonte }).rotulo, v: maisimI18n.num(+parado.v.toPrecision(4), { maximumSignificantDigits: 4, useGrouping: false }) }))}</p>` : ""}
      <details class="g-como"${como ? " open" : ""}><summary>${escH(tr("scope.gat.como"))}</summary>${["ideia", "botao", "campos", "ajustar", "nada", "conta"].map((k) => comoGat(k)).join("")}</details>`;
    m.scrollTop = rolado;
    m.querySelector(".g-como").ontoggle = (e) => { como = e.target.open; };
    // uma mudança: numa gravação, fica no disparo mais perto do que está à vista; muda a persistência ou liga: refaz o gráfico
    const muda = (f, refaz) => { const G2 = p.gat, eraOn = G2.on, eraN = G2.n; f(G2); parado = null;
      p.gatEm = gatVivo() ? null : (p.gatRes && p.gatRes.A && p.gatRes.A.cab && p.gatRes.A.cab.t.length ? p.gatRes.A.cab.t.slice(-1)[0] : null);
      if (G2.on && p.banc) { p.banc = null; p.rolZoom = null; marcaBanc(p); }   // um modo por vez
      if (G2.on !== eraOn) { p.gatRes = null; p.gatK = null; p.gatEm = null; p.gatZoom = null; p.yZoom = null; p.pZoom = null; p.gatCongelado = false;
        // num Run, ligar arma agora: a captura de antes de desligar não volta. Depois do fim, volta (não vem outra), com a janela dela
        if (!runAcabou()) { p.gatArmado = null; janelaDeAntes(p); if (G2.on && runNoAr()) armaGat(p); } }
      guardaLayout(); marcaGat(p); devolveEscala();
      if (refaz || G2.on !== eraOn || G2.n !== eraN) criaGrafico(p); else { desenhaGat(p); pedeGat(p); }   // (com a tela parada, não vem outra que redesenhe)
      desenha(); };
    m.querySelector(".menu-fecha").onclick = () => m.remove();
    m.querySelector(".g-on").onchange = (e) => {
      const ligar = e.target.checked, G2 = p.gat;
      if (ligar && !G2.fonte) {                          // a 1ª vez: a fonte é o 1º sinal do painel, e o Ajustar acerta o resto
        const c = p.sinais.find((x) => tipo(x) !== "f" && temSinal(A, x)); if (c) G2.fonte = c;
        p.gatNovo = !mudGat(G2); muda((x) => { x.on = true; }); if (p.gatNovo) ajusta(true); return; }   // (gatNovo: a pessoa ainda não escolheu a borda, o modo nem o nível)
      muda((x) => { x.on = ligar; });
    };
    m.querySelector(".g-fonte").onchange = (e) => { if (!e.target.value) return; const mud = mudGat(p.gat);
      if (mud && gatVivo()) armaGat(p);                   // a faixa era a da outra fonte
      muda((x) => { x.fonte = e.target.value; }, mud); if (!mud) ajusta(p.gatNovo); };
    m.querySelectorAll("[data-borda]").forEach((b) => b.onclick = () => { const era = mudGat(p.gat), mud = b.dataset.borda === "mudanca"; p.gatNovo = false;
      if (era === mud) { if (!mud) muda((x) => { x.borda = b.dataset.borda; }); return; }
      if (gatVivo()) armaGat(p);                          // o que está na tela é da outra regra: arma de novo
      p.gatRes = null; muda((x) => { x.borda = b.dataset.borda; }, true); });
    const liga = (cls, f) => { const e = m.querySelector(cls); e.onchange = () => { const v = +e.value; if (e.value !== "" && Number.isFinite(v)) muda((x) => f(x, v)); }; };
    liga(".g-nivel", (x, v) => { x.nivel = v; p.gatNovo = false; });
    liga(".g-hist", (x, v) => { if (v >= 0) x.hist = v; });
    liga(".g-janela", (x, v) => { if (v > 0) { x.janela = v / 1e3; x.janela0 = null; } p.gatZoom = null; });
    liga(".g-pre", (x, v) => { if (v >= 0 && v <= 100) x.pre = v / 100; p.gatZoom = null; });
    liga(".g-holdoff", (x, v) => { if (v >= 0) x.holdoff = v / 1e3; });
    m.querySelector(".g-n").onchange = (e) => muda((x) => { x.n = +e.target.value; });
    m.querySelector(".g-ajusta").onclick = () => ajusta();
  };
  desenha();
  return m;
}

// ---------------------------------------------------------------- Bancada: os painéis Rolagem e Mostrador
// Na bancada (a rodada sem fim), um painel de tempo pode ser, além da janela (as formas de onda) e do Gatilho, a Rolagem — a
// tendência de toda a sessão, mín/máx por coluna (a ondulação aparece como envoltória), em memória fixa — ou o Mostrador — o
// valor atual de cada sinal, com a média e o eficaz da janela. Os dois vêm prontos do simu: ao vivo, na mensagem "bancada";
// numa gravação da bancada (o Parar, uma captura), na chave bancada do .npz. Só os sinais da A (no Comparar, a B não entra)
const BANC_MODOS = ["janela", "rolagem", "mostrador"];
const bancDe = (p) => (p && !p.xy && (p.banc === "rolagem" || p.banc === "mostrador") ? p.banc : null);
const rolOn = (p) => bancDe(p) === "rolagem", mostOn = (p) => bancDe(p) === "mostrador";
const ehBancada = (F) => !!(F && ((F.meta && F.meta.bancada) || F.bancada));
// o botão Bancada ▾ só aparece com uma bancada aberta (ao vivo ou gravada) ou num painel já num desses modos (para voltar)
const marcaBancadaAberta = () => document.body.classList.toggle("com-bancada", ehBancada(A));
function marcaBanc(p) {
  p.el.classList.toggle("banc", !!bancDe(p));
  const b = p.el.querySelector(".b-banc"); if (b) { b.classList.toggle("ativo", !!bancDe(p)); b.setAttribute("aria-pressed", String(!!bancDe(p))); }
}
function menuBanc(p) {
  const m = document.createElement("div"); m.className = "menu menu-banc";
  const atual = bancDe(p) || "janela";
  m.innerHTML = `<div class="menu-topo"><b>${escH(tr("scope.banc.titulo"))}</b><button class="menu-fecha" type="button" title="${escH(tr("scope.p.fechar_esc"))}">×</button></div>` +
    BANC_MODOS.map((k) => `<button data-b="${k}" class="b-modo${k === atual ? " ativo" : ""}" aria-pressed="${k === atual}"><b>${escH(tr(`scope.banc.m_${k}`))}</b><span class="sutil">${escH(tr(`scope.banc.t_${k}`))}</span></button>`).join("");
  m.querySelector(".menu-fecha").onclick = () => m.remove();
  m.querySelectorAll("[data-b]").forEach((b) => b.onclick = () => {
    p.banc = b.dataset.b === "janela" ? null : b.dataset.b;
    if (p.banc && p.gat && p.gat.on) { p.gat.on = false; p.gatRes = null; janelaDeAntes(p); marcaGat(p); devolveEscala(); }   // um modo por vez
    p.rolZoom = null; p.yZoom = null;
    marcaBanc(p); guardaLayout(); criaGrafico(p); m.remove();
  });
  return m;
}
const vazioBanc = (p, chave, params) => { if (p.u) { p.u.destroy(); p.u = null; } p.area.innerHTML = `<div class="vazio">${escH(tr(chave, params))}</div>`; };
// o que falta para um painel da bancada desenhar (a chave do aviso), ou null
function faltaBanc(p) {
  if (!A) return "scope.p.aguardando";
  if (!p.sinais.length) return "scope.p.vazio_sinais";
  if (!ehBancada(A)) return "scope.banc.so_bancada";
  if (!A.bancada) return modo === "vivo" ? "scope.banc.esperando" : "scope.banc.sem_dados";
  return null;
}
// ---- Rolagem: x = o meio de cada coluna (s simulados); duas séries por sinal (o máx e o mín, com a faixa entre elas)
const tendenciaDe = (F) => (F && F.bancada && F.bancada.tendencia && F.bancada.tendencia.t0 && F.bancada.tendencia.t0.length ? F.bancada.tendencia : null);
function dadosRol(p) {
  // cada coluna no seu meio; e a primeira e a última repetidas nas bordas de fora (o começo da primeira e o fim da última):
  // depois das fusões a primeira coluna cobre segundos, e a faixa começaria no meio dela, não no começo da sessão
  const T = tendenciaDe(A), n = T ? T.t0.length : 0, x = T ? T.t0.map((a, i) => (a + T.t1[i]) / 2) : [];
  const antes = n && T.t0[0] < x[0], depois = n && T.t1[n - 1] > x[n - 1];
  const borda = (a) => (n ? [...(antes ? [a[0]] : []), ...a, ...(depois ? [a[n - 1]] : [])] : a);
  const d = [n ? [...(antes ? [T.t0[0]] : []), ...x, ...(depois ? [T.t1[n - 1]] : [])] : x];
  for (const se of p.rolSeries) {
    const f = (v) => (v == null ? null : v * se.ganho + se.desloc), mx = T && T.max && T.max[se.canal], mn = T && T.min && T.min[se.canal];
    d.push(mx ? borda(mx.map(f)) : d[0].map(() => null), mn ? borda(mn.map(f)) : d[0].map(() => null));
  }
  return d;
}
// a escala vertical automática da rolagem: só os valores (um sinal que começou depois tem null no começo: não conta como 0)
function faixaYRol(d, x0, x1, vis, series) {
  const x = d[0], vistos = [];
  for (let s = 1; s < d.length; s += 2) {            // cada sinal, com a linha do máx e a do mín: as duas de uma senoide são paradas
    if (vis && vis[s] === false) continue;           // (a legenda esconde as duas juntas)
    let min = Infinity, max = -Infinity;
    for (const y of [d[s], d[s + 1]]) for (let k = 0; k < x.length; k++) { if (x[k] < x0 || x[k] > x1) continue; const v = y[k]; if (v == null || !isFinite(v)) continue; if (v < min) min = v; if (v > max) max = v; }
    if (min <= max) vistos.push({ se: series[(s - 1) >> 1], min, max });
  }
  return faixaAuto(vistos);
}
const realDe = (se, v) => (v == null ? null : (v - se.desloc) / se.ganho);
function criaGraficoRol(p) {
  if (p.u) { p.u.destroy(); p.u = null; }
  p.area.innerHTML = ""; p.semDados = false;
  p.series = seriesDe(p).filter((se) => se.F === A && !se.soma && !se.pot && tipo(se.canal) !== "f");
  p.rolSeries = p.series;
  const falta = faltaBanc(p) || (!p.rolSeries.length ? "scope.p.nao_existem" : !tendenciaDe(A) ? (modo === "vivo" ? "scope.banc.esperando" : "scope.banc.sem_tendencia") : null);
  if (falta) return vazioBanc(p, falta);
  const series = [{ label: tr("scope.banc.eixo_rol"), value: (u, v) => (v == null ? "–" : fmtMarca(v, (u.scales.x.max - u.scales.x.min) / 500)) }], bands = [];
  p.rolSeries.forEach((se) => {
    const i = series.length;
    // a legenda (na linha do máx): o mín e o máx da coluna sob o cursor, os valores reais (sem o ×k)
    series.push({ label: se.rot, stroke: se.cor, width: 1, points: { show: false },
      value: (u, v, si, idx) => { if (idx == null) return "–"; const a = realDe(se, u.data[si + 1][idx]), b = realDe(se, u.data[si][idx]);
        if (a == null && b == null) return "–"; return `${fmtLegenda(Math.min(a ?? b, b ?? a))} … ${fmtLegenda(Math.max(a ?? b, b ?? a))}`; } });
    series.push({ label: tr("scope.banc.serie_min", { s: se.rot }), stroke: se.cor, width: 1, points: { show: false } });   // (a linha dela na legenda some)
    bands.push({ series: [i, i + 1], fill: comAlfa(se.cor, 0.28) });
  });
  const axes = eixosTempo(p, tr("scope.banc.eixo_rol"));
  axes[0].values = (u, vals) => { const passo = vals.length > 1 ? Math.abs(vals[1] - vals[0]) : 1; return vals.map((v) => (v == null ? "" : fmtMarca(v, passo))); };
  let mudando = false;
  p.u = new uPlot({
    width: Math.max(200, p.el.clientWidth - 14), height: alturaDe(p),
    scales: { x: { time: false, auto: false } }, series, bands, axes,
    cursor: { drag: { x: true, y: false, setScale: false, dist: 3 }, bind: { dblclick: () => null } },
    legend: { live: true },
    hooks: {
      setSelect: [(u) => {                                 // o arrasto: o zoom no tempo deste painel (a tendência continua chegando)
        const s = u.select; if (s.width <= 2) return;
        p.rolZoom = [u.posToVal(s.left, "x"), u.posToVal(s.left + s.width, "x")];
        u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false); atualizaRol(p);
      }],
      setSeries: [(u, i) => {                              // um clique na legenda (a linha do máx): o mín vai junto
        if (mudando || i == null || i % 2 === 0) return;
        mudando = true; u.setSeries(i + 1, { show: u.series[i].show }); mudando = false; atualizaRol(p);
      }],
    },
  }, dadosRol(p), p.area);
  // a legenda: só a linha do máx de cada sinal (a do mín some), com o nome como nos outros painéis (i_L com o L embaixo)
  p.u.root.querySelectorAll(".u-legend .u-series").forEach((l, i) => {
    if (i > 0 && i % 2 === 0) { l.style.display = "none"; return; }
    const se = i > 0 ? p.rolSeries[(i - 1) / 2] : null, rot = l.querySelector(".u-label");
    if (se && rot) rot.innerHTML = htmlMat(se.rot);
  });
  p.u.over.addEventListener("dblclick", () => reseta(p));
  const nota = document.createElement("div"); nota.className = "banc-nota sutil"; p.area.appendChild(nota);
  atualizaRol(p);
}
function atualizaRol(p) {
  if (!p.u) { if (!faltaBanc(p) && tendenciaDe(A)) criaGraficoRol(p); return; }
  const d = dadosRol(p), x = d[0]; if (!x.length) return;
  const fx = p.rolZoom ? { min: p.rolZoom[0], max: p.rolZoom[1] } : { min: x[0], max: x[x.length - 1] > x[0] ? x[x.length - 1] : x[0] + 1e-9 };
  const vis = p.u.series.map((q) => q.show);
  const fy = p.yZoom ? { min: p.yZoom[0], max: p.yZoom[1] } : p.yFixo ? { min: p.yFixo[0], max: p.yFixo[1] }
    : (fixar && p.u.scales.y.min != null ? { min: p.u.scales.y.min, max: p.u.scales.y.max } : faixaYRol(d, fx.min, fx.max, vis, p.rolSeries));
  p.u.setData(d, false); p.u.setScale("x", fx); if (fy) p.u.setScale("y", fy);
  const T = tendenciaDe(A), nota = p.area.querySelector(".banc-nota");
  // cada coluna: a duração ÷ as colunas (a largura nominal da tendência é um mínimo: nos quadros, as amostras do salto são
  // esparsas e uma coluna cobre o trecho entre elas)
  const dur = T ? T.t1[T.t1.length - 1] - T.t0[0] : 0;
  if (nota && T) nota.textContent = tr("scope.banc.nota_rol", { n: T.t0.length, col: fmtDur(dur / T.t0.length), dur: fmtDur(dur) });
}
// ---- Mostrador: uma tabela, atualizada no lugar (ao vivo, ~4 vezes por segundo)
function criaMostrador(p) {
  if (p.u) { p.u.destroy(); p.u = null; }
  p.area.innerHTML = ""; p.semDados = false;
  p.series = seriesDe(p).filter((se) => se.F === A && !se.soma && !se.pot && tipo(se.canal) !== "f");
  const falta = faltaBanc(p) === "scope.banc.esperando" ? null : faltaBanc(p) || (!p.series.length ? "scope.p.nao_existem" : null);
  if (falta) return vazioBanc(p, falta);
  p.area.innerHTML = `<div class="most-rola"><table class="most"><thead><tr><th>${escH(tr("scope.banc.most_sinal"))}</th><th title="${escH(tr("scope.banc.t_most_atual"))}">${escH(tr("scope.banc.most_atual"))}</th>
    <th title="${escH(tr("scope.banc.t_most_janela"))}">${escH(tr("scope.banc.most_media"))}</th><th title="${escH(tr("scope.banc.t_most_janela"))}">${escH(tr("scope.banc.most_eficaz"))}</th></tr></thead><tbody>${
    p.series.map((se) => `<tr data-c="${escH(se.canal)}"><td><i class="cor" style="background:${se.cor}"></i>${htmlMat(rotulo(se.canal))}</td><td class="v-atual">–</td><td class="v-media">–</td><td class="v-eficaz">–</td></tr>`).join("")
  }</tbody></table><div class="banc-nota sutil"></div></div>`;
  atualizaMost(p);
}
function atualizaMost(p) {
  const tb = p.area.querySelector("table.most"); if (!tb) { if (!faltaBanc(p) || faltaBanc(p) === "scope.banc.esperando") criaMostrador(p); return; }
  const b = A && A.bancada, de = (o, c) => (b && b[o] ? b[o][c] : null);
  for (const linha of tb.querySelectorAll("tr[data-c]")) {
    const c = linha.dataset.c;
    linha.querySelector(".v-atual").textContent = fmtM(de("atual", c));
    linha.querySelector(".v-media").textContent = fmtM(de("media", c));
    linha.querySelector(".v-eficaz").textContent = fmtM(de("eficaz", c));
  }
  const nota = p.area.querySelector(".banc-nota");
  const tj = A && A.dados && A.dados.t, n = tj ? tj.length : 0;      // a janela: os dados da tela (ao vivo e na gravação)
  if (nota) nota.textContent = b ? tr("scope.banc.nota_most", { t: fmtDur(b.t), jan: n ? fmtDur(tj[n - 1] - tj[0]) : "–", t0: n ? fmtDur(tj[0]) : "–" }) : tr("scope.banc.esperando");
  // num painel estreito, um número comprido (-3.7049e-13) não cabe: a letra diminui, e volta com outra largura (e não a cada valor)
  const rola = tb.parentElement, w = rola.clientWidth;
  if (w !== p.mostLarg) { p.mostLarg = w; rola.classList.remove("aperta"); }
  if (rola.scrollWidth > w) rola.classList.add("aperta");
}
// ---- Capturar a tela (a bancada ao vivo): o simu grava a janela, o mostrador e a tendência de agora na pasta da bancada
let capturaFeita = null;                               // a última captura desta página: {arq} (o botão "Abrir")
const bancadaAndando = () => modo === "vivo" && !!(A && A.meta && A.meta.bancada && DO_SIMU(A.meta)) && !A.terminou;
function marcaCaptura() {
  $("bt-captura").hidden = !bancadaAndando();
  $("bt-captura-abrir").hidden = !capturaFeita;
}
// "Abrir o circuito desta simulação": numa gravação do simulador (a A). Dentro do simu, é a página de fora que abre (e o
// Scope fica com a gravação à vista, para comparar); no celular, a casca, na aba do circuito; numa janela ou aba, vai ao simu
const marcaAbrirCircuito = () => { $("bt-abrir-circuito").hidden = !(modo !== "vivo" && A && A.arq && DO_SIMU(A.meta)); };
function abreCircuito() {
  if (!A || !A.arq) return;
  let fora = null; try { fora = window.parent !== window && window.parent.location.origin === location.origin ? window.parent : null; } catch (e) { /* dentro de outro site */ }
  if (fora && typeof fora.abreGravacao === "function") { fora.abreGravacao(A.arq); return; }
  if (fora && document.body.classList.contains("movel")) { fora.postMessage({ maisim: "scope", tipo: "abrir_gravacao", arq: A.arq }, location.origin); return; }
  location.href = `/maisim/simu/?novo=1&gravacao=${encodeURIComponent(A.arq)}`;
}
async function capturaTela() {
  const bt = $("bt-captura"); bt.disabled = true;
  try {
    const r = await fetch("/maisim/simu/editor/captura", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok || !j.arq) { st("scope.banc.captura_falhou", { erro: j.erro || r.status }); statusAte = performance.now() + 6000; return; }
    capturaFeita = { arq: j.arq };
    st("scope.banc.captura_ok", { n: j.captura, t: fmtDur(j.t) }); statusAte = performance.now() + 6000;
    listaRodadas().catch(() => {});
  } catch (e) { st("scope.banc.captura_falhou", { erro: String(e) }); statusAte = performance.now() + 6000; }
  finally { bt.disabled = false; marcaCaptura(); }
}
async function abreCaptura() {                         // no Carregar (a bancada continua; o Ao vivo volta a ela)
  if (!capturaFeita) return;
  await listaRodadas();
  $("sel-a").value = capturaFeita.arq;
  if ($("sel-a").value !== capturaFeita.arq) return;
  entraComparar("carregar"); carregaEscolhidas(); marcaCaptura();
}

// ---------------------------------------------------------------- PNG
function nomeArq(s) { return (s || "scope").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^\w.-]+/g, "_").replace(/_+/g, "_").slice(0, 80); }
function canvasMostrador(p) {                          // o Mostrador no PNG: o título, a tabela e a nota, como na tela
  const r = devicePixelRatio || 1, C = cores(), tb = p.area.querySelector("table.most");
  const linhas = tb ? [...tb.querySelectorAll("tr[data-c]")] : [], larg = Math.max(200, p.el.clientWidth - 14) * r;
  const nota = (p.area.querySelector(".banc-nota") || {}).textContent || "";
  const c = document.createElement("canvas"), g = c.getContext("2d"), notaL = [""], LETRA_N = `${11 * r}px system-ui, sans-serif`; c.width = larg; g.font = LETRA_N;
  for (const q of nota.split(" ")) { const n = notaL.length - 1, com = notaL[n] ? `${notaL[n]} ${q}` : q; if (notaL[n] && g.measureText(com).width > larg - 16 * r) notaL.push(q); else notaL[n] = com; }   // num painel estreito, a nota em linhas
  c.height = Math.round((30 + 24 + linhas.length * 30 + 26 + 15 * (notaL.length - 1)) * r); g.fillStyle = C.fundo; g.fillRect(0, 0, c.width, c.height);
  g.textBaseline = "middle"; g.fillStyle = C.titulo; textoMat(g, p.titulo, 8 * r, 15 * r, 14 * r, "600");
  const cols = [8 * r, larg * 0.45, larg * 0.68, larg - 8 * r];        // o nome à esquerda; os números alinhados à direita
  const cab = ["scope.banc.most_sinal", "scope.banc.most_atual", "scope.banc.most_media", "scope.banc.most_eficaz"].map((k) => tr(k));
  const serie = (l) => (p.series || []).find((s) => s.canal === l.dataset.c), nomeDe = (l) => { const se = serie(l); return se ? se.rot : l.dataset.c; };
  const NUM = ["v-atual", "v-media", "v-eficaz"], letra = (k, px) => `${k ? "" : "600 "}${px * r}px system-ui, sans-serif`, vao = 8 * r;
  const larguras = (px) => NUM.map((cl, k) => { g.font = `600 ${12 * r}px system-ui, sans-serif`; const c0 = g.measureText(cab[k + 1]).width; g.font = letra(k, px);
    return Math.max(c0, ...linhas.map((l) => g.measureText(l.querySelector("." + cl).textContent).width)); });
  // num painel estreito, com números compridos: a letra diminui até caber, e as colunas se encostam em vez de ficar uma em cima da outra
  const nomes = (pn) => cols[0] + 16 * r + Math.max(0, ...linhas.map((l) => larguraMat(g, nomeDe(l), pn * r)));
  let px = 18, pn = 13, w = larguras(px), nome = nomes(pn);
  while (px > 9 && nome + w[0] + w[1] + w[2] + 3 * vao > cols[3]) if (px > 12 || pn <= 9) w = larguras(--px); else nome = nomes(--pn);
  cols[1] = Math.max(cols[1], nome + vao + w[0]); cols[2] = Math.max(cols[2], cols[1] + vao + w[1]);
  cols[2] = Math.min(cols[2], cols[3] - w[2] - vao); cols[1] = Math.min(cols[1], cols[2] - w[1] - vao);
  g.fillStyle = C.titulo; g.font = `600 ${12 * r}px system-ui, sans-serif`;
  cab.forEach((t, k) => { g.textAlign = k ? "right" : "left"; g.fillText(t, cols[k], 42 * r); });
  linhas.forEach((l, i) => {
    const y = (54 + 15 + i * 30) * r, se = serie(l);
    g.textAlign = "left"; if (se) { g.fillStyle = se.cor; g.fillRect(cols[0], y - 5 * r, 10 * r, 10 * r); }
    g.save(); g.beginPath(); g.rect(0, y - 15 * r, cols[1] - w[0] - vao / 2, 30 * r); g.clip();   // (um nome comprido para antes dos números)
    g.fillStyle = C.titulo; textoMat(g, nomeDe(l), cols[0] + 16 * r, y, pn * r); g.restore();
    g.fillStyle = C.titulo; NUM.forEach((cl, k) => { g.textAlign = "right"; g.font = letra(k, px);
      g.fillText(l.querySelector("." + cl).textContent, cols[k + 1], y); });
  });
  g.textAlign = "left"; g.font = LETRA_N; notaL.forEach((q, k) => g.fillText(q, 8 * r, c.height - (13 + 15 * (notaL.length - 1 - k)) * r));
  return c;
}
function canvasPainel(p) {
  if (mostOn(p)) return canvasMostrador(p);
  const u = p.u;
  if (!u) { const c = document.createElement("canvas"); c.width = 10; c.height = 10; return c; }
  const src = u.ctx.canvas, r = src.width / u.width;
  const larg = src.width, porLinha = Math.max(1, Math.floor(larg / (240 * r)));
  const linhas = Math.ceil(p.series.length / porLinha);
  const c = document.createElement("canvas");
  const comCur = !gatOn(p) && !bancDe(p) && curLigados(p);         // os cursores: uma linha só deles, embaixo (ao lado do título não cabe sempre)
  const txtGat = gatOn(p) ? textoGatPng(p) : "";       // o gatilho: a fonte, a borda, o nível e o instante do disparo
  c.width = larg; c.height = Math.round(30 * r + src.height + (linhas + (comCur || txtGat ? 1 : 0)) * 18 * r + 8 * r);
  const g = c.getContext("2d");
  const C = cores();                                  // o PNG sai como está na tela (tema claro: fundo branco)
  g.fillStyle = C.fundo; g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = C.titulo; g.textBaseline = "middle";
  textoMat(g, p.titulo, 8 * r, 15 * r, 14 * r, "600");
  g.drawImage(src, 0, 30 * r);
  p.series.forEach((se, k) => {
    const x = 8 * r + (k % porLinha) * (larg / porLinha), y = 30 * r + src.height + (Math.floor(k / porLinha) + 0.6) * 18 * r;
    g.strokeStyle = se.cor; g.lineWidth = Math.max(2, 1.5 * (se.largura || 1.3)) * r; g.setLineDash((se.dash || []).map((d) => d * r));
    g.beginPath(); g.moveTo(x, y); g.lineTo(x + 18 * r, y); g.stroke(); g.setLineDash([]);
    g.fillStyle = C.titulo; textoMat(g, se.rot, x + 24 * r, y, 12 * r);
  });
  if (comCur) { const [ca, cb] = curDe(p), dt = cb - ca; g.fillStyle = C.titulo; g.font = `${12 * r}px system-ui, sans-serif`;
    g.fillText(`A ${fmtTP(p, ca)} · B ${fmtTP(p, cb)} · Δt = ${fmtT(dt)} · 1/Δt = ${fmtF(dt ? 1e3 / Math.abs(dt) : NaN)}`, 8 * r, 30 * r + src.height + (linhas + 0.6) * 18 * r); }
  if (txtGat) { g.fillStyle = C.titulo; g.font = `${12 * r}px system-ui, sans-serif`; g.fillText(txtGat, 8 * r, 30 * r + src.height + (linhas + 0.6) * 18 * r); }
  return c;
}
const paineisDaFigura = () => paineis().filter((p) => (p.u || (mostOn(p) && p.area.querySelector("table.most"))) && !p.el.classList.contains("oculto"));   // os que estão à vista, nas linhas da tela (o Mostrador: a tabela)
// na hora (o redraw sozinho espera a vez), para o gravador do SVG: os traços são refeitos, e a escala fica como está na tela
// (o redraw(true) refaz a faixa do y)
const redesenhaJa = (p) => { if (p.u) p.u.batch(() => { p.u.series.forEach((q) => { q._paths = null; }); p.u.redraw(false); }); };
function canvasTodos(ps) {
  const linhas = []; let topo = null;
  for (const p of ps) { const t = p.el.offsetTop; if (topo === null || Math.abs(t - topo) > 5) { linhas.push([]); topo = t; } linhas[linhas.length - 1].push(canvasPainel(p)); }
  const gap = Math.round(10 * (devicePixelRatio || 1));
  const largL = linhas.map((l) => l.reduce((a, c) => a + c.width, 0) + (l.length - 1) * gap), altL = linhas.map((l) => Math.max(...l.map((c) => c.height)));
  const out = document.createElement("canvas");
  out.width = Math.max(...largL); out.height = altL.reduce((a, b) => a + b, 0) + (linhas.length - 1) * gap;
  const g = out.getContext("2d"); g.fillStyle = cores().fundo; g.fillRect(0, 0, out.width, out.height);
  let y = 0;
  linhas.forEach((l, i) => { let x = 0; for (const c of l) { g.drawImage(c, x, y); x += c.width + gap; } y += altL[i] + gap; });
  return out;
}
const nomeDaFigura = () => `maisim-scope_${nomeArq((A && A.meta && A.meta.planta) || "")}_${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}`;
function salvaTodos() { const ps = paineisDaFigura(); if (ps.length) baixa(canvasTodos(ps), `${nomeDaFigura()}.png`); }
function salvaTodosSVG() { const ps = paineisDaFigura(); if (ps.length) baixaSVG(gravaSVG(() => { ps.forEach(redesenhaJa); return canvasTodos(ps); }, nomeDaFigura()), `${nomeDaFigura()}.svg`); }
function baixa(canvas, nome) { const a = document.createElement("a"); a.href = canvas.toDataURL("image/png"); a.download = nome; a.click(); }
function baixaSVG(svg, nome) {                          // (issue #145)
  if (!svg) return;
  const a = document.createElement("a"), url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" })); a.href = url; a.download = nome; a.click(); setTimeout(() => URL.revokeObjectURL(url), 2000);
}

// ---------------------------------------------------------------- Ao vivo (SSE)
let fonteEventos = null, redesenhoPendente = false, repeticao = false, timerEscondida = null;
let esperaEscondida = 30000;                 // aba escondida por mais que isto (ms): fecha a conexão ao vivo (ver abaixo)
// a linha de estado: um texto, ou uma função que o faz (st: uma chave do dicionário) — essa é refeita ao mudar o idioma
let ultimoStatus = "", statusAte = 0;                    // statusAte: até quando um recado fica, com os dados chegando
function status(txt) { ultimoStatus = txt; $("status").textContent = typeof txt === "function" ? txt() : txt; }
const st = (chave, p) => status(() => tr(chave, p));
const nomePlanta = (m) => DO_SIMU(m) ? `MaiSim / simu · ${m.rotulo || ""}` : (m.planta || "");
function redesenha() {
  if (redesenhoPendente || pausado) return;
  redesenhoPendente = true;
  setTimeout(() => {
    redesenhoPendente = false;
    marcaEscala();
    if (!paineis().length || paineis().some((p) => !p.u && !bancDe(p) && p.sinais.length && !p.semDados)) { montaTudo(); return; }
    for (const p of paineis()) atualiza(p);
  }, 400);
}
function conectaVivo() {
  if (fonteEventos) fonteEventos.close();
  // aberto sozinho (pelo trilho: sem ?so=rodada nem ?a=), só a rodada em andamento; sem nenhuma, vazio (Marcelo, 22/10: "se
  // não tiver nada, vir vazio"); no simu (?so=rodada), também a última que terminou
  const q = new URLSearchParams(location.search);
  // (a aba que volta com a rodada na tela manda qual é: se ela terminou enquanto estava escondida, vem assim mesmo, com o fim)
  const tinha = A && A.meta && A.meta._rodada_vivo ? `&rodada=${encodeURIComponent(A.meta._rodada_vivo)}` : "";
  fonteEventos = new EventSource(q.get("so") || q.get("a") ? "eventos" : `eventos?ativa=1${tinha}`);
  // ao conectar, o servidor repete a rodada em curso ("inicio" e tudo o que já veio): só esse 1º "inicio", com a meta
  // igual (o servidor numera cada rodada), é a mesma rodada; qualquer outro "inicio" é rodada nova
  fonteEventos.onopen = () => { repeticao = true; setTimeout(() => { repeticao = false; }, 3000);
    setTimeout(() => { if (modo === "vivo" && !A) st("scope.st.sem_rodada"); }, 1200); };
  fonteEventos.addEventListener("inicio", (ev) => {
    if (modo !== "vivo") return;
    const meta = JSON.parse(ev.data), rep = repeticao; repeticao = false;
    if (rep && A && JSON.stringify(A.meta) === JSON.stringify(meta)) {   // reconexão na mesma rodada: os dados vêm todos de novo;
      if (guardado) { guardado.dados = {}; return; }                     // pausado: a tela continua com os dela
      A.dados = {}; A.ger = (A.ger || 0) + 1; limpaCaches(A); return;    // painéis e zoom ficam, a medição recalcula (A.ger)
    }
    A = { meta, dados: {} }; semEscala(); guardado = null;
    if (pausado) { pausado = false; $("ck-pausar").checked = false; }   // outra rodada: parada na anterior, a tela ficava vazia
    montaTudo();                             // rodada nova: os painéis deixam de apontar para a anterior
    for (const p of paineis()) { p.xZoom = null; p.yZoom = null; p.pZoom = null; }
    st("scope.st.vivo_aguardando", { nome: nomePlanta(A.meta) });
  });
  // as amostras novas (dados: emendadas no fim) ou, na bancada em quadros (a janela curta), a tela inteira (quadro: substitui)
  const recebe = (lote, quadro, reduzida) => {
    // a bancada (a rodada sem fim): só a última janela fica na página, como no servidor (a memória não cresce com as horas)
    const janela = A.meta.bancada && A.meta.bancada.janela, D = guardado || A;
    if (janela > 0) {                                    // vetores novos, não os de antes mexidos: quem guardou a tela (o Pausar, o
      const novo = quadro ? Object.assign({}, lote) : Object.assign({}, D.dados);         // Medir no gatilho) fica com ela inteira
      if (!quadro) for (const k in lote) novo[k] = (novo[k] || []).concat(lote[k]);
      for (const k in novo) if (novo[k].length > janela) novo[k] = novo[k].slice(novo[k].length - janela);
      D.dados = novo;
    } else if (quadro) A.dados = Object.assign({}, lote);
    else for (const k in lote) { const dst = (A.dados[k] = A.dados[k] || []); for (const v of lote[k]) dst.push(v); }
    D.reduzida = !!reduzida;
    const t = D.dados.t || [];
    if (performance.now() < statusAte) { /* o recado da captura fica uns segundos na linha de estado */ }
    else if (t.length && janela > 0) st(D.reduzida ? "scope.st.bancada_t_reduzida" : "scope.st.bancada_t", { nome: nomePlanta(A.meta), t: fmtDur(t[t.length - 1]), n: t.length });
    else if (t.length) st("scope.st.vivo_t", { nome: nomePlanta(A.meta), t: (t[t.length - 1] * 1e3).toFixed(2), n: t.length });
    if (guardado) return;
    limpaCaches(A);
    for (const p of paineis()) amostrasGat(p);
    redesenha();
  };
  fonteEventos.addEventListener("dados", (ev) => { if (modo === "vivo" && A) recebe(JSON.parse(ev.data), false); });
  fonteEventos.addEventListener("quadro", (ev) => { if (modo === "vivo" && A) recebe(JSON.parse(ev.data), true); });
  // online, o Run: a tela no ritmo do orçamento (reduzida: o mín. e o máx. de cada coluna; parada, a inteira)
  fonteEventos.addEventListener("tela", (ev) => {
    if (modo !== "vivo" || !A) return;
    const m = JSON.parse(ev.data);
    A.kib_s = m.kib_s;
    recebe(m.lote, true, m.reduzida);
    if (!pausado) for (const p of paineis()) if (p.xy) pedeXY(p);      // o XY: as amostras de verdade do trecho dele
  });
  // a bancada: o mostrador (o valor atual, a média e o eficaz da janela) e a tendência de toda a sessão, guardados para os
  // painéis da bancada
  fonteEventos.addEventListener("bancada", (ev) => {
    if (modo !== "vivo" || !A) return;
    const b = JSON.parse(ev.data);
    const D = guardado || A;                             // (Pausar: o Mostrador e a Rolagem também ficam com os valores da tela)
    D.bancada = { ...b, tendencia: juntaTendencia(D.bancada && D.bancada.tendencia, b.tendencia) };
    if (!document.body.classList.contains("com-bancada")) marcaBancadaAberta();
    if (pausado) return;
    for (const p of paineis()) { if (mostOn(p)) atualizaMost(p); else if (rolOn(p) && b.tendencia) atualizaRol(p); }
  });
  fonteEventos.addEventListener("fim", () => {
    if (modo !== "vivo" || !A) return;
    A.terminou = true; marcaCaptura(); st("scope.st.terminou", { nome: nomePlanta(A.meta), n: ((guardado || A).dados.t || []).length });
    if (!guardado) fechaRun();                           // (pausado: ao desmarcar)
  });
  // caiu (a rede, o proxy, o scope que reiniciou): o EventSource reconectaria sozinho no MESMO endereço, sem a rodada que a
  // página tem agora (se ela terminou nesse meio tempo, não viria). Fecha e reconecta daqui, com o endereço refeito
  const esta = fonteEventos;
  fonteEventos.onerror = () => {
    st("scope.st.sem_conexao");
    // (CLOSED também: com uma resposta de erro, um 502 do proxy, o EventSource desiste, e a página ficava parada para sempre)
    if (esta.readyState === EventSource.OPEN || fonteEventos !== esta) return;
    esta.close(); fonteEventos = null;           // (escondida, reconecta quando aparecer: visibilitychange)
    setTimeout(() => { if (!fonteEventos && modo === "vivo" && !document.hidden) conectaVivo(); }, 2000);
  };
}
// a conexão ao vivo só com a aba à vista: o navegador abre no máximo 6 conexões por endereço (somando as abas, HTTP/1.1)
// e cada EventSource aberto segura uma; com 6 abas do scope (ou do simu com o scope embutido) em segundo plano, a próxima
// página do MaiSim ficava na fila, sem o trilho. Escondida por mais de 30 s, a aba fecha a sua; ao voltar, reconecta e o
// servidor manda a rodada desde o começo (trocar de aba rápido não fecha nada nem reenvia a rodada)
document.addEventListener("visibilitychange", () => {
  clearTimeout(timerEscondida); timerEscondida = null;
  if (modo !== "vivo") return;
  if (document.hidden) timerEscondida = setTimeout(() => {
    timerEscondida = null;
    if (document.hidden && fonteEventos) { fonteEventos.close(); fonteEventos = null; }
  }, esperaEscondida);
  else if (!fonteEventos) conectaVivo();
});

// ---------------------------------------------------------------- Comparar
async function listaRodadas() {
  const r = await fetch("rodadas"); const lst = await r.json();
  for (const sel of [$("sel-a"), $("sel-b")]) {
    const atual = sel.value;
    sel.innerHTML = `<option value="">${escH(tr(sel.id === "sel-b" ? "scope.nenhuma" : "scope.escolha"))}</option>` +
      lst.map((x) => `<option value="${escH(x.arq)}" title="${escH(x.arq)}">${escH(x.rotulo || x.arq)}${x.guardada ? " · " + escH(tr("scope.guardada")) : ""}</option>`).join("");   // guardada: "por cima" não a substitui
    sel.value = atual;
  }
}
// gravação: binário (rodada.bin, valores exatos do .npz, sem interpretar texto) e, se o servidor for antigo, o JSON
const TIPOS_BIN = { f8: Float64Array, f4: Float32Array, i4: Int32Array, u4: Uint32Array, i2: Int16Array, u2: Uint16Array, i1: Int8Array, u1: Uint8Array };
async function carrega(arq) {
  if (!arq) return null;
  try {
    const r = await fetch("rodada.bin?arq=" + encodeURIComponent(arq));
    if (r.ok) {
      const buf = await r.arrayBuffer(), dv = new DataView(buf);
      if (buf.byteLength >= 8 && dv.getUint32(0, false) === 0x4D414953) {          // "MAIS"
        const H = dv.getUint32(4, true), cab = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, H)));
        const base = Math.ceil((8 + H) / 8) * 8, dados = {};
        for (const k of cab.canais) dados[k.nome] = new TIPOS_BIN[k.tipo](buf, base + k.desloc, k.n);
        // (o arq: o "Abrir no Figuras" leva a gravação; bancada: o mostrador e a tendência, no formato do ao vivo — a
        // gravação os guarda separados, {mostrador: {t, atual, media, eficaz}, tendencia}; o ao vivo manda um só objeto)
        const bc = cab.bancada, banc = bc ? { ...(bc.mostrador || {}), tendencia: bc.tendencia || null } : null;
        return { meta: cab.meta, dados, arq, bancada: banc };
      }
    }
  } catch (e) { /* servidor antigo ou resposta estranha: cai no JSON */ }
  const r = await fetch("rodada?arq=" + encodeURIComponent(arq));
  const j = await r.json().catch(() => null);
  if (!r.ok || !j || !j.dados) {                    // gravação que não existe mais (apagada) ou ilegível: avisa, sem quebrar a página
    const nome = arq.split("/").pop(), erro = j && j.erro;
    status(() => tr("scope.st.nao_abriu", { arq: nome, erro: erro || tr("scope.st.nao_existe") })); return null;
  }
  return { ...j, arq };
}
// os modos: "vivo" (a simulação rodando) e "comparar" (gravações), que aparece como Carregar (só A) ou Comparar (A e B)
let comB = false;
function marcaModo(qual) {                              // qual: "vivo" | "carregar" | "comparar"
  for (const [id, m] of [["bt-vivo", "vivo"], ["bt-carregar", "carregar"], ["bt-comparar", "comparar"]]) {
    $(id).classList.toggle("ativo", m === qual); $(id).setAttribute("aria-pressed", String(m === qual));
  }
  comB = qual === "comparar"; $("lb-b").hidden = !comB;
}
// ao trocar de modo, a Pausa acaba: a tela presa era do Run, e desmarcar depois punha as curvas dele na gravação aberta
function soltaPausa() { guardado = null; pausado = false; $("ck-pausar").checked = false; }
function entraComparar(qual = comB ? "comparar" : "carregar") {
  if (modo === "vivo") soltaPausa();
  modo = "comparar"; marcaModo(qual); avisaSimu();
  if (fonteEventos) fonteEventos.close();
}
// carrega o que está escolhido (A e, no Comparar, B): escolher na lista já carrega (antes, só pelo botão Carregar)
async function carregaEscolhidas() {
  if (!$("sel-a").value) { st(comB ? "scope.st.escolha_ab" : "scope.st.escolha_a"); return; }
  st("scope.st.carregando");
  A = await carrega($("sel-a").value); B = comB ? await carrega($("sel-b").value) : null; semEscala(); preparaGrade();
  statusAB(); montaTudo();
}
// "A: … | B: …": as escolhidas agora, pelo nome que a lista mostra (refeito no idioma, como o aviso dos intervalos)
function statusAB() {
  const val = (sel) => (sel.selectedIndex < 0 ? null : sel.value), va = val($("sel-a")), vb = val($("sel-b")), comB = !!B;
  const nome = (sel, v) => { const o = v == null ? null : [...sel.options].find((x) => x.value === v); return o ? o.textContent : "—"; };
  status(() => `A: ${nome($("sel-a"), va)}${comB ? " | B: " + nome($("sel-b"), vb) : ""}${A ? avisoGrade() : ""}`);
}
function poePorLinha() { $("bt-porlinha").textContent = tr("scope.por_linha", { n: larguraPadrao }); }
poePorLinha();                                         // já na abertura: sem nenhuma rodada o layout não monta, e o botão ficava com o texto do HTML (em português)

// ---------------------------------------------------------------- barra de ferramentas
$("ck-fixar").onchange = (e) => { fixar = e.target.checked; };
$("ck-pausar").onchange = (e) => {
  const run = modo === "vivo" && ehBancada(A) && !A.parado;
  // já chegou uma tela mais nova que a desenhada (o redesenho é a cada 0,4 s): desenha agora, senão o Medir e os cursores presos ao
  // que se via liam outra, e num Run rápido, que pula entre duas telas, "sem amostras na janela"
  const atras = run && e.target.checked && redesenhoPendente;
  if (atras) for (const p of paineis()) if (p.u) atualiza(p);
  if (run && e.target.checked) prendeEscala(true, atras);  // (antes de pausar: com o fim de agora)
  pausado = e.target.checked;
  const t = A && A.dados && A.dados.t;                    // a tela dos painéis à espera do disparo fica a de agora (telaGat)
  if (pausado && t && t.length) for (const p of paineis()) if (!gatOn(p) || !p.gatEixo) p.gatFim = { de: A, t: t[t.length - 1] * 1e3 };
  if (run && pausado) guardado = { dados: A.dados, reduzida: A.reduzida, bancada: A.bancada };
  if (guardado && !pausado) { Object.assign(A, guardado); guardado = null; limpaCaches(A); }
  if (run && !pausado) prendeEscala(false);
  if (run && !pausado && A.terminou) fechaRun();
  marcaEscala();
  if (run) for (const p of paineis()) if (p.med && p.med.aberto) mudaMed(p, false);   // o t₀ some ou volta, a janela do Medir diz de quando
  if (!pausado) redesenha();
};
$("sel-escala").onchange = (e) => {                        // a escala do Run (os painéis ligados; o Gatilho deles, a janela)
  const w = +e.target.value, f = w > 0 && runVivo() ? escalaRun(w) : null;
  if (runVivo()) poeEscala(f);
};
$("bt-painel").onclick = () => {                       // só a rodada: no fim da seção dela (o fim do layout é uma seção do MMC, escondida)
  const alvo = soDaRodada() ? grupos().reverse().find((g) => g.ps.some((p) => p.u)) : null;
  if (alvo) { abreSecaoDe(adicionaPainel({ titulo: tr("scope.novo_painel"), sinais: [] }, itens.indexOf(alvo.ps[alvo.ps.length - 1]) + 1)); indice.secao = alvo.k; }
  else { abreSecaoDe(adicionaPainel({ titulo: tr("scope.novo_painel"), sinais: [] })); const gs = grupos(); indice.secao = gs[gs.length - 1].k; }
  guardaLayout();
};
$("bt-painel-xy").onclick = () => {                    // o painel XY (vetor espacial, U–Z·i, livre): no fim, como o + Painel
  const alvo = soDaRodada() ? grupos().reverse().find((g) => g.ps.some((p) => p.u)) : null;
  const p = adicionaPainel({ titulo: tr("scope.xy.novo"), xy: xyAuto() }, alvo ? itens.indexOf(alvo.ps[alvo.ps.length - 1]) + 1 : null);
  abreSecaoDe(p); const gs = grupos(); indice.secao = (alvo || gs[gs.length - 1]).k; guardaLayout();
};
$("bt-secao").onclick = () => { adicionaSecao(tr("scope.nova_secao")); const gs = grupos(); indice.secao = gs[gs.length - 1].k; guardaLayout(); };
$("bt-porlinha").onclick = () => {
  larguraPadrao = larguraPadrao % 3 + 1; poePorLinha();
  for (const p of paineis()) { p.largura = larguraPadrao; aplicaLargura(p); }
  guardaLayout(); setTimeout(redimensiona, 0);
};
$("bt-layout").onclick = (ev) => {
  ev.stopPropagation(); const m = $("menu-layout"); m.hidden = !m.hidden; m.style.left = "0"; if (m.hidden) return;
  const r = m.getBoundingClientRect(), sobra = document.documentElement.clientWidth - 8 - r.right;   // com o botão à direita (o celular), o menu
  if (sobra < 0) m.style.left = `${Math.max(sobra, 8 - r.left)}px`;                                   // anda para a esquerda, até caber
};
document.addEventListener("click", (ev) => { if (!ev.target.closest("#menu-layout, #bt-layout")) $("menu-layout").hidden = true; });
$("ml-guardar").onclick = async () => {
  $("menu-layout").hidden = true;
  if (!A || !A.meta || !A.meta.modelo) { st("scope.st.guardar_sem_rodada"); return; }
  try {
    const r = await fetch("/maisim/simu/scope/padrao", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ modelo: A.meta.modelo, layout: layoutAtual(), rodada: rodadaScript() }) });
    const j = await r.json().catch(() => ({}));
    const c = nomeCircuito(A);
    if (r.ok) status(() => tr("scope.st.guardou", { c, arq: j.arquivo || tr("scope.st.ao_lado") })); else st("scope.st.guardar_erro", { erro: j.erro || r.statusText });
  } catch (e) { st("scope.st.guardar_sem_simu", { msg: e.message }); }
};
$("ml-padrao").onclick = async () => {
  $("menu-layout").hidden = true;
  const L = A && A.meta && A.meta.modelo ? await lePadrao() : null;
  if (!L) { st("scope.st.sem_padrao", { c: nomeCircuito(A) || "" }); return; }
  try { localStorage.setItem(chaveLayout(), JSON.stringify(L)); } catch (e) { /* ok */ }
  montaTudo(); st("scope.st.de_volta", { c: nomeCircuito(A) });
};
$("bt-padrao").onclick = () => {
  $("menu-layout").hidden = true; const k = chaveLayout();   // vazio (não apagado): nem o padrão nem o de antes voltam por cima do automático
  if (k) try { localStorage.setItem(k, JSON.stringify({ itens: [] })); } catch (e) { /* ok */ } indice = { aberto: indice.aberto, unica: false, secao: -1 }; montaTudo(); guardaLayout(); };
$("bt-salvar").onclick = salvaTodos;
$("bt-captura").onclick = capturaTela;
$("bt-abrir-circuito").onclick = abreCircuito;
$("bt-captura-abrir").onclick = abreCaptura;
// ---- as visões (os painéis, as seções e as cores dos sinais) num arquivo: levar para outro MaiSim, mandar a um colega,
// ou trazer as do PEW (o mesmo formato "scope-visoes")
$("bt-exportar").onclick = () => {
  guardaLayout();
  let layout = null; try { layout = JSON.parse(localStorage.getItem(chaveLayout()) || "null"); } catch (e) { /* sem layout guardado */ }
  const v = { formato: "scope-visoes", versao: 1, de: "MaiSim", circuito: circuitoDe(A), exportado: new Date().toISOString(), layout, cores: coresSinal, espessuras: espessurasSinal, tracos: tracosSinal };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(v, null, 1)], { type: "application/json" }));
  a.download = `visoes_scope_${(circuitoDe(A) || "scope").replace(/[^\w.-]+/g, "_")}_${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  st("scope.st.exportadas", { n: ((layout && layout.itens) || []).length, cores: Object.keys(coresSinal).length });
};
$("bt-importar").onclick = () => $("arq-visoes").click();
$("arq-visoes").onchange = async (e) => {
  const f = e.target.files[0]; e.target.value = ""; if (!f) return;
  let v; try { v = JSON.parse(await f.text()); } catch (er) { st("scope.st.imp_nao_json", { arq: f.name }); return; }
  const itensV = v && v.formato === "scope-visoes" && v.layout && Array.isArray(v.layout.itens) ? v.layout.itens : null;
  if (!itensV || !itensV.length || itensV.length > 500 || !itensV.every((x) => x && typeof x === "object" && (typeof x.secao === "string" || Array.isArray(x.sinais)))) {
    st("scope.st.imp_nao_visoes", { arq: f.name }); return; }
  if (!chaveLayout()) { st("scope.st.imp_sem_rodada"); return; }
  if (!(await pergunta({ titulo: tr("scope.q.importa"), ok: tr("scope.q.importa_ok"),
    texto: tr(v.de ? "scope.q.importa_texto_de" : "scope.q.importa_texto", { c: nomeCircuito(A), arq: f.name, de: v.de, n: itensV.length }) }))) return;
  const cores = {};
  for (const [k, c] of Object.entries(v.cores && typeof v.cores === "object" ? v.cores : {})) { const cv = corValida(String(c)); if (cv && /^[\w.$+\-]{1,120}$/.test(k)) cores[k] = cv; }
  const esp = {};
  for (const [k, w] of Object.entries(v.espessuras && typeof v.espessuras === "object" ? v.espessuras : {})) if (espessuraValida(w) && /^[\w.$+\-]{1,120}$/.test(k)) esp[k] = +w;
  const tra = {};
  for (const [k, t] of Object.entries(v.tracos && typeof v.tracos === "object" ? v.tracos : {})) if (tracoValido(t) && t !== "continua" && /^[\w.$+\-]{1,120}$/.test(k)) tra[k] = t;
  try { localStorage.setItem(chaveLayout(), JSON.stringify(v.layout)); localStorage.setItem("maisim-scope-cores", JSON.stringify(cores)); localStorage.setItem("maisim-scope-espessuras", JSON.stringify(esp)); localStorage.setItem("maisim-scope-tracos", JSON.stringify(tra)); }
  catch (er) { st("scope.st.imp_nao_guardou"); return; }
  coresSinal = cores; espessurasSinal = esp; tracosSinal = tra; montaTudo();
  st("scope.st.importadas", { arq: f.name, n: itensV.length, cores: Object.keys(cores).length });
};
// ---- apagar gravações: de uma rodada do simu, a pasta inteira (os dados e a cópia do circuito daquela rodada — nunca o
// circuito em "meus circuitos"); de outras pastas, só o scope_*.npz. Filtro e "marcar todas (as filtradas)" (Marcelo, 22/10);
// as guardadas com selo e confirmação a mais; as pastas de rodada sem gravação, à parte
const mb = (b) => (b / 1e6).toFixed(b >= 1e7 ? 0 : 1) + " MB";
// as perguntas no padrão do MaiSim, não o confirm() do navegador (Marcelo, 22/10): Esc ou fora cancela; Enter confirma;
// perigo: o botão em vermelho e o foco no Cancelar
function pergunta({ titulo, texto, ok = "OK", perigo = false }) {
  return new Promise((res) => {
    const f = document.createElement("div"); f.className = "sc-modal-fundo";
    f.innerHTML = `<div class="sc-modal" role="dialog" aria-modal="true"><h3>${escH(titulo)}</h3><p>${escH(texto)}</p>` +
      `<div class="sc-bts"><button class="sc-cancela">${escH(tr("scope.cancelar"))}</button><button class="sc-ok${perigo ? " perigo" : ""}">${escH(ok)}</button></div></div>`;
    document.body.appendChild(f);
    const fecha = (v) => { removeEventListener("keydown", tecla, true); f.remove(); res(v); };
    const tecla = (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); fecha(false); }
      else if (e.key === "Enter" && !(document.activeElement && document.activeElement.classList.contains("sc-cancela"))) { e.preventDefault(); e.stopPropagation(); fecha(true); } };
    addEventListener("keydown", tecla, true);
    f.querySelector(".sc-cancela").onclick = () => fecha(false); f.querySelector(".sc-ok").onclick = () => fecha(true);
    f.addEventListener("mousedown", (e) => { if (e.target === f) fecha(false); });
    setTimeout(() => f.querySelector(perigo ? ".sc-cancela" : ".sc-ok").focus(), 0);
  });
}
const visiveisAp = () => [...$("ap-lista").querySelectorAll("label:not([hidden]) input")];
function marcaAp() {                                    // o rodapé e o "marcar todas": só o que está à vista
  const vis = visiveisAp(), ck = vis.filter((c) => c.checked), orf = $("ap-orfas").checked ? +$("ap-orfas").dataset.tam : 0;
  const tam = ck.reduce((a, c) => a + +c.dataset.tam, 0) + orf;
  $("ap-marcadas").textContent = ck.length || orf ? tr(orf ? "scope.ap.marcadas_orf" : "scope.ap.marcadas", { n: ck.length, tam: mb(tam) }) : tr("scope.ap.nenhuma_marcada");
  $("ap-ok").disabled = !ck.length && !orf;
  $("ap-ok").textContent = ck.length ? tr("scope.ap.ok_n", { n: ck.length, tam: mb(tam) }) : orf ? tr("scope.ap.ok_orf", { tam: mb(tam) }) : tr("scope.ap.ok");
  const t = $("ap-todas"); t.checked = vis.length > 0 && ck.length === vis.length; t.indeterminate = ck.length > 0 && ck.length < vis.length;
  $("ap-vis").textContent = $("ap-filtro").value.trim() ? tr("scope.ap.vis", { n: vis.length }) : "";
}
function filtraAp() {
  const q = $("ap-filtro").value.trim().toLowerCase();
  $("ap-lista").querySelectorAll("label").forEach((l) => { l.hidden = !!q && !l.dataset.q.includes(q); });
  marcaAp();
}
const LIXO = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6"/></svg>';
async function abreApagar(refaz) {                       // refaz: a janela já aberta, refeita no idioma novo (o "e as pastas" marcado fica)
  const marcadas = new Set([...$("ap-lista").querySelectorAll("input:checked")].map((c) => c.dataset.arq));   // refeita depois de apagar: as marcas ficam
  const orfMarcada = refaz && $("ap-orfas").checked;
  const [lst, orf] = await Promise.all([fetch("rodadas").then((r) => r.json()), fetch("orfas").then((r) => r.json()).catch(() => ({ n: 0, tamanho: 0 }))]);
  if (refaz && (apagando || !$("janela-apagar").classList.contains("aberta"))) return;   // fechada (ou apagando) enquanto a lista vinha
  const total = lst.reduce((a, x) => a + (x.pasta_tam || x.tamanho || 0), 0) + (orf.tamanho || 0);
  $("ap-total").textContent = tr("scope.ap.total", { n: lst.length, tam: mb(total) });
  $("ap-lista").innerHTML = lst.map((x) => {
    const q = [x.rotulo, x.arq, x.nome, x.modelo, x.guardada ? tr("scope.guardada") : ""].join(" ").toLowerCase();
    return `<label data-q="${escH(q)}"><input type="checkbox" data-arq="${escH(x.arq)}" data-tam="${x.pasta_tam || x.tamanho || 0}" data-guardada="${x.guardada ? 1 : ""}"${marcadas.has(x.arq) ? " checked" : ""}>` +
      `<span data-nome="${escH(x.rotulo || x.arq)}">${escH(x.rotulo || x.arq)}${x.guardada ? `<span class="selo" title="${escH(tr("scope.ap.t_selo"))}">${escH(tr("scope.guardada"))}</span>` : ""}</span>` +
      `<span class="tam" title="${escH(tr(x.pasta ? "scope.ap.t_pasta" : "scope.ap.t_npz"))}">${mb(x.pasta_tam || x.tamanho || 0)}</span>` +
      `<button class="lixo" type="button" title="${escH(tr("scope.ap.t_lixo"))}" aria-label="${escH(tr("scope.ap.t_lixo"))}">${LIXO}</button><span class="cam">${escH(x.arq)}</span></label>`; }).join("") ||
    `<i>${escH(tr("scope.ap.nenhuma"))}</i>`;
  $("ap-orfas-l").hidden = !orf.n; $("ap-orfas").checked = !!(orfMarcada && orf.n); $("ap-orfas").dataset.tam = orf.tamanho || 0;
  $("ap-orfas-t").textContent = tr("scope.ap.orfas", { n: orf.n, tam: mb(orf.tamanho || 0) });
  $("ap-lista").querySelectorAll("input").forEach((c) => c.onchange = marcaAp);
  $("ap-lista").querySelectorAll("button.lixo").forEach((b) => b.onclick = (ev) => {    // a lixeira da linha: só esta (Marcelo, 22/10)
    ev.preventDefault(); ev.stopPropagation(); apagaAp([b.closest("label").querySelector("input")], false); });
  filtraAp();                                           // o filtro de antes continua (depois de apagar, a lista é refeita)
  $("janela-apagar").classList.add("aberta");
}
$("bt-apagar").onclick = () => abreApagar();      // sem o evento (o 1º parâmetro é o "refaz")
$("ap-fechar").onclick = () => $("janela-apagar").classList.remove("aberta");
$("ap-filtro").oninput = filtraAp;
$("ap-orfas").onchange = marcaAp;
$("ap-todas").onchange = () => { const on = $("ap-todas").checked; visiveisAp().forEach((c) => { c.checked = on; }); marcaAp(); };
$("ap-ok").onclick = () => apagaAp(visiveisAp().filter((c) => c.checked), $("ap-orfas").checked);
let apagando = false;                                   // um apagar por vez: o 2º clique durante o 1º não faz nada
// o resumo de um apagar, curto (Marcelo, 22/10: a lista inteira das recusadas, com os caminhos, enchia a tela): as recusadas
// contadas por motivo; o que já tinha saído (outra aba, outro pedido) à parte
function resumoApagar(r) {
  const liberou = r.apagados.reduce((a, x) => a + x.tamanho, 0) + (r.orfas || []).reduce((a, x) => a + x.tamanho, 0);
  const motivos = {}; for (const x of r.recusados || []) motivos[x.por] = (motivos[x.por] || 0) + 1;
  const n = r.apagados.length, no = (r.orfas || []).length, nj = (r.ja || []).length;
  // os motivos das recusadas (x.por) vêm do servidor, já como texto
  return [n || no ? tr(no ? "scope.ap.r_apagadas_orf" : "scope.ap.r_apagadas", { n, no, tam: mb(liberou) }) : tr("scope.ap.r_nada"),
    nj ? tr("scope.ap.r_ja", { n: nj }) : "",
    (r.recusados || []).length ? tr("scope.ap.r_ficaram", { n: r.recusados.length, motivos: Object.entries(motivos).map(([m, k]) => `${k} ${m}`).join(", ") }) : ""].filter(Boolean).join("; ");
}
async function apagaAp(ck, orfas) {
  if (apagando || (!ck.length && !orfas)) return;
  const tam = ck.reduce((a, c) => a + +c.dataset.tam, 0) + (orfas ? +$("ap-orfas").dataset.tam : 0), guard = ck.filter((c) => c.dataset.guardada).length;
  const uma = ck.length === 1 && !orfas ? ck[0].closest("label").querySelector("span").dataset.nome : "";   // o nome, sem o selo
  if (!(await pergunta({ titulo: tr("scope.q.apagar"), ok: tr("scope.q.apagar_ok"), perigo: true,
    texto: tr("scope.q.apagar_texto", { quem: uma || tr(orfas ? "scope.q.n_gravacoes_orf" : "scope.q.n_gravacoes", { n: ck.length }), tam: mb(tam) }) }))) return;
  if (guard && !(await pergunta({ titulo: tr("scope.q.guardadas"), ok: tr("scope.q.guardadas_ok"), perigo: true,
    texto: uma ? tr("scope.q.guardada_uma") : tr("scope.q.guardadas_n", { n: guard }) }))) return;
  apagando = true; $("ap-ok").disabled = true; $("ap-ok").textContent = tr("scope.ap.apagando"); $("janela-apagar").classList.add("apagando");
  st("scope.st.apagando", { n: ck.length, tam: mb(tam) });
  try {
    const r = await (await fetch("apagar", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" },
      body: JSON.stringify({ arqs: ck.map((c) => c.dataset.arq), guardadas: guard > 0, orfas }) })).json();
    status(() => resumoApagar(r));
  } catch (e) { st("scope.st.apagar_sem_servidor", { msg: e.message }); }
  finally { apagando = false; $("janela-apagar").classList.remove("apagando"); }
  await listaRodadas(); await abreApagar();
};
$("bt-vivo").onclick = () => {
  modo = "vivo"; marcaModo("vivo"); avisaSimu(); soltaPausa();
  A = null; B = null; uniao = null; semEscala(); montaTudo(); st("scope.st.sem_rodada"); conectaVivo();
};
$("bt-carregar").onclick = async () => { entraComparar("carregar"); await listaRodadas(); await carregaEscolhidas(); };
$("bt-comparar").onclick = async () => { entraComparar("comparar"); await listaRodadas(); if ($("sel-b").value) await carregaEscolhidas(); else st("scope.st.escolha_ab"); };
$("sel-a").addEventListener("change", () => { if (modo === "vivo") entraComparar("carregar"); carregaEscolhidas(); });   // escolher já carrega
$("sel-b").addEventListener("change", () => carregaEscolhidas());
// clique fora de um menu fecha os menus. O caminho do clique (composedPath) é o da hora do clique: um botão do menu que o
// próprio clique redesenhou (a paleta de cores, por exemplo) já saiu da página, mas o clique foi dentro do menu
document.addEventListener("click", (e) => {
  const dentro = e.composedPath().some((x) => x instanceof Element && x.matches(".menu, .b-sinais, .b-y, .b-opc, .b-xy"));
  if (!dentro) document.querySelectorAll(".menu").forEach((m) => m.remove());
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const m = document.querySelectorAll(".menu"); if (m.length) { m.forEach((x) => x.remove()); return; }
  if (expandido) expande(expandido, false);
});
$("fundo-exp").onclick = () => { if (expandido) expande(expandido, false); };
let tRes = null;
// o tema mudou (o trilho grava "maisim-tema" — o evento storage chega a esta página também dentro do simu; "sistema" segue o
// sistema; o maisim-nav.js, quando está nesta página, avisa com "maisim-tema"): as cores novas e os gráficos redesenhados
function acompanhaTema() {
  let t = "sistema";
  try { t = localStorage.getItem("maisim-tema") || "sistema"; } catch (e) { /* ok */ }
  const novo = t === "escuro" || (t === "sistema" && matchMedia("(prefers-color-scheme: dark)").matches) ? "escuro" : "claro";
  if (novo !== document.documentElement.dataset.tema) document.documentElement.dataset.tema = novo;
  if (novo === temaDesenhado) return;
  temaDesenhado = novo;
  for (const p of paineis()) {
    if (p.u) refazGrafico(p);
    if (p.med && p.med.aberto && p.med.esp.aberto) desenhaEspectro(p);
  }
}
let temaDesenhado = temaAtual();
window.addEventListener("storage", (e) => { if (e.key === "maisim-tema") acompanhaTema(); });
// a cor de um sinal mudou noutra janela (o simu grava a cor escolhida no circuito aqui também): redesenha, sem perder o zoom
window.addEventListener("storage", (e) => { if (e.key !== "maisim-scope-cores") return;
  try { coresSinal = JSON.parse(e.newValue || "{}") || {}; } catch (er) { coresSinal = {}; }
  for (const p of paineis()) if (p.u) refazGrafico(p); });
window.addEventListener("maisim-tema", acompanhaTema);
try { matchMedia("(prefers-color-scheme: dark)").addEventListener("change", acompanhaTema); } catch (e) { /* ok */ }
// o idioma mudou (o trilho, nesta janela ou noutra; dentro do simu também): o aplica() do maisim-i18n já trocou o HTML fixo e
// os data-tr* dos painéis, das seções e da medição; aqui, o que o scope.js escreve, sem remontar o layout (o zoom, os cursores,
// os sinais escolhidos e o painel expandido ficam): os gráficos refeitos (legendas, tabela da medição, espectro), os títulos
// que mudam, o índice, a linha de estado, as listas de rodadas e a janela de apagar, se aberta. Um menu aberto fecha
maisimI18n.aoMudar(() => {
  document.querySelectorAll(".menu").forEach((m) => m.remove());
  cabecalho.aplica();                                  // a dica do ▴/▾ no idioma
  poePorLinha();
  for (const x of itens) if (x.tipo === "secao") marcaRecolhida(x);
  for (const p of paineis()) {
    marcaY(p); marcaZoom(p); marcaRecolhido(p); marcaExpande(p); poeAjudaXY(p);
    p.el.querySelectorAll(".med-tab, .med-pot").forEach((tab) => { tab.dataset.chave = ""; });   // as tabelas da medição são refeitas (mede, medePot)
    refazGrafico(p);                                   // com Fixar eixos / Pausar, o que está na tela fica
  }
  // os títulos do automático (só esses; os guardados ficam como estão): no idioma novo, sem gravar o layout
  for (const x of itens) if (x.autoTit) {
    x.titulo = tr(x.autoTit.chave, { rotulo: x.autoTit.rotulo }).trim();
    if (x.tipo === "secao") x.el.querySelector(".titulo-secao").value = x.titulo;
    else { const t = x.el.querySelector("input.titulo"); t.value = t.title = x.titulo; tituloMat(x); }
  }
  if (expandido) expande(expandido, true);
  desenhaIndice(); aplicaVisibilidade();
  if (typeof ultimoStatus === "function") status(ultimoStatus);
  listaRodadas().then(() => { if (typeof ultimoStatus === "function") status(ultimoStatus); })   // o "A: …" com os nomes da lista nova
    .catch(() => { /* sem o servidor: as listas ficam */ });
  if ($("janela-apagar").classList.contains("aberta") && !apagando) abreApagar(true).catch(() => { /* idem */ });
});
window.addEventListener("resize", () => { clearTimeout(tRes); tRes = setTimeout(() => { medeCab(); redimensiona(); if (expandido) expande(expandido, true); }, 150); });

// endereço: /maisim/scope/?a=<arquivo>&b=<arquivo>&x=<min>,<max> (ms) abre direto no modo Comparar, com zoom;
// os pedidos ao servidor usam caminhos relativos (eventos, rodadas…), para funcionar também atrás do maisim-app
(async () => {
  const q = new URLSearchParams(location.search);
  st("scope.st.aguardando");                 // o "aguardando…" do HTML, no idioma
  await listaRodadas();
  if (q.get("a")) {
    entraComparar(q.get("b") ? "comparar" : "carregar");
    $("sel-a").value = q.get("a"); $("sel-b").value = q.get("b") || "";
    A = await carrega(q.get("a")); B = await carrega(q.get("b")); preparaGrade();
    if (q.get("x")) { const [a, b] = q.get("x").split(",").map(Number); xFaixa = [a, b]; }
    if (A) statusAB();
    montaTudo();
  } else {
    montaTudo();
    if (!document.hidden) conectaVivo();       // aberta em segundo plano: conecta quando aparecer (visibilitychange)
  }
})();

// ---------------------------------------------------------------- o celular (/movel.html, ?movel=1)
// O scope numa aba da casca do celular: dois dedos dão zoom no tempo (o mesmo mudaX dos painéis: os ligados andam juntos) e um
// dedo arrastando leva o cursor (a legenda mostra os valores). As medições, os painéis e as seções são os de sempre.
if (new URLSearchParams(location.search).get("movel") === "1") (() => {
  document.body.classList.add("movel");
  // o cabeçalho começa recolhido (uma linha que rola de lado; o ▾ mostra tudo), a não ser que a pessoa já tenha escolhido
  try { if (!localStorage.getItem("maisim-scope-cab")) document.getElementById("bt-cab").click(); } catch (e) { /* ok */ }
  const criaOriginal = criaGrafico;
  criaGrafico = function (p) { const r = criaOriginal.apply(this, arguments); if (p.u && !p.u.over.dataset.toque) toque(p); return r; };
  // cada painel com o seu zoom: o Gatilho (o tempo desde o disparo), a Rolagem (o tempo da sessão) e o XY (os dois eixos) não são o
  // tempo da rodada, e o dos ligados não vale para eles
  function zoomDedos(p, a, b, ini, f) {
    if (p.xy) { const m = (ini.y.min + ini.y.max) / 2, h = (ini.y.max - ini.y.min) / 2 * f; p.xyZoom = { x: [a, b], y: [m - h, m + h] }; escalaXY(p); return; }
    if (rolOn(p)) { p.rolZoom = [a, b]; atualizaRol(p); return; }
    if (gatOn(p)) { zoomGat(p, a, b, ini.soma); desenhaGat(p); return; }
    mudaX(p, [a, b]);
  }
  function toque(p) {
    const o = p.u.over, dedos = new Map(); let ini = null; o.dataset.toque = "1";
    const cursor = (ev) => { const r = o.getBoundingClientRect(); p.u.setCursor({ left: ev.clientX - r.left, top: ev.clientY - r.top }); };
    o.addEventListener("pointerdown", (ev) => { if (ev.pointerType !== "touch") return; dedos.set(ev.pointerId, ev.clientX);
      if (dedos.size === 2) { const [a, b] = [...dedos.values()], r = o.getBoundingClientRect();
        ini = { soma: p.gatEixo && p.gatEixo.soma, d: Math.abs(a - b), c: p.u.posToVal((a + b) / 2 - r.left, "x"), min: p.u.scales.x.min, max: p.u.scales.x.max, y: { min: p.u.scales.y.min, max: p.u.scales.y.max } }; } else cursor(ev); });
    o.addEventListener("pointermove", (ev) => { if (!dedos.has(ev.pointerId)) return; dedos.set(ev.pointerId, ev.clientX);
      if (dedos.size === 2 && ini) { const [a, b] = [...dedos.values()], f = ini.d / Math.max(20, Math.abs(a - b));
        zoomDedos(p, ini.c - (ini.c - ini.min) * f, ini.c + (ini.max - ini.c) * f, ini, f); } else if (dedos.size === 1) cursor(ev); });
    ["pointerup", "pointercancel"].forEach((t) => o.addEventListener(t, (ev) => { dedos.delete(ev.pointerId); if (dedos.size < 2) ini = null; }));
  }
})();
