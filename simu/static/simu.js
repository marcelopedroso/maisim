// MaiSim / simu: desenho e edição do circuito; o GeckoCIRCUITS (backend) aplica, simula e grava o .ipes (ipes.py lê).
// SVG na grade do Gecko (G px por unidade), arrastar move, roda dá zoom no ponto do mouse; SM (subcircuito): clique abre
// a folha de dentro. Os scopes do Gecko ficam de fora (o /maisim/scope faz esse papel).
"use strict";
const G = 16, NS = "http://www.w3.org/2000/svg";
// cores do desenho por tema (as da interface estão no CSS); o trilho do MaiSim troca o tema (<html data-tema>) e avisa com "maisim-tema"
const TEMA_COR = {
  claro: { lk: "#2233aa", fioLK: "#2b4be0", ct: "#2e8b3d", fioCT: "#2e8b3d", rot: "#1b7f2a", par: "#b0249a", nome: "#1b1f24", sub: "#5b3fd1",
    cartao: "#fff", corpo: "#eef1ff", ctFundo: "#e4f5df", subFundo: "#f6f3ff", bordaSM: "#b9a8f0", grade: "#d5d9e0", seta: "#c2410c",
    texto: "#1f2937", texto2: "#334155", ampFundo: "#e0f2fe", ampTexto: "#0369a1", erro: "#b42318", fraco: "#8a939d", liga: "#1b7f2a",
    atuFundo: "#fff7e6", atuBorda: "#d97706", atuIcone: "#b45309", atuTexto: "#92400e", th: "#c2410c", fioTH: "#ea580c", thFundo: "#fff1e6" },
  escuro: { lk: "#8fa2ff", fioLK: "#6d86ff", ct: "#4fc56c", fioCT: "#4fc56c", rot: "#6ee7a0", par: "#f08ae0", nome: "#e6e8ec", sub: "#b39dff",
    cartao: "#171a21", corpo: "#1c2240", ctFundo: "#13261a", subFundo: "#221d38", bordaSM: "#5b4a9c", grade: "#2a303a", seta: "#fb923c",
    texto: "#e6e8ec", texto2: "#cbd5e1", ampFundo: "#0c2a3a", ampTexto: "#7dd3fc", erro: "#f87171", fraco: "#6b7480", liga: "#4ade80",
    atuFundo: "#33280f", atuBorda: "#d97706", atuIcone: "#fbbf24", atuTexto: "#fcd34d", th: "#fb923c", fioTH: "#f97316", thFundo: "#2e1a0c" } };
const temaAtual = () => (document.documentElement.dataset.tema === "escuro" ? "escuro" : "claro");
const COR = Object.assign({}, TEMA_COR[temaAtual()]);
addEventListener("maisim-tema", () => {                    // o tema mudou: o desenho e a paleta com as cores novas
  Object.assign(COR, TEMA_COR[temaAtual()]);
  if (typeof dados !== "undefined" && dados) desenha();
  if (typeof ed !== "undefined" && ed.catalogo) desenhaPaleta();
});
// o nome de um subcircuito (subcircuito é qualquer coisa, não só um submódulo): o que o usuário deu ao bloco; o padrão do
// Gecko, SUBCIRCUIT.k, fica curto, Sub.k. O prefixo dos nomes de dentro (canais do scope, atuações) é o mesmo, com _
// a janela do código (/maisim/simu/?vista=codigo, pelo trilho): só o painel do controle, em tela cheia, ligado ao circuito
// aberto no simu (o mesmo servidor). O ▶ fica na janela do circuito; aqui, a rodada trava a edição e mostra o andamento.
// As janelas conversam pelo BroadcastChannel: controle guardado, circuito mudou, rodada começou, a janela do código aberta
const VISTA_CODIGO = new URLSearchParams(location.search).get("vista") === "codigo";
if (VISTA_CODIGO) document.body.classList.add("vista-codigo");
// o celular (/movel.html): esta página dentro da casca de abas, ?movel=1 (o bloco no fim do arquivo)
const MOVEL = new URLSearchParams(location.search).get("movel") === "1";
if (MOVEL) document.body.classList.add("movel", "vm-circuito");
// a janela da conta (vista=conta) ou das contas da IA (vista=contas) sobre outra página (o trilho, fora do editor; Marcelo,
// 13/12: "por que abriu este circuito?"): o maisim-nav.js põe esta página num quadro transparente por cima da página de
// agora, e aqui só a janela aparece — nenhum circuito é aberto. Fechada a janela, o quadro sai (postMessage ao de fora);
// o que precisa do editor (abrir um compartilhado, pedir à IA) leva a página de fora ao editor
const VISTA_JANELA = (() => { const v = new URLSearchParams(location.search).get("vista"); return v === "conta" || v === "contas" ? v : ""; })();
if (VISTA_JANELA) { document.documentElement.classList.add("vista-janela"); document.body.classList.add("vista-janela"); }
function avisaFora(m) { if (VISTA_JANELA) try { parent.postMessage(Object.assign({ maisim: "janela" }, m), location.origin); } catch (e) { /* sem a página de fora */ } }
function janelaFechou(qual) { if (VISTA_JANELA === qual) avisaFora({ tipo: "fechada" }); }
const vaiAoEditor = (url) => avisaFora({ tipo: "ir", url });   // a página de fora vai ao editor (o quadro sai junto)
const canal = typeof BroadcastChannel === "function" ? new BroadcastChannel("maisim-simu") : null;
const EU = Math.random().toString(36).slice(2);
function avisa(tipo, extra = {}) { if (canal) try { canal.postMessage(Object.assign({ tipo, de: EU, codigo: VISTA_CODIGO }, extra)); } catch (e) { /* ok */ } }
const nomeSub = (nome) => String(nome).replace(/^SUBCIRCUIT\.(\d+)$/, "Sub.$1");
const prefixoSub = (nome) => nomeSub(nome).replace(/[^A-Za-z0-9_]/g, "_");
// o nome de cada tipo, no idioma da página (simu.descr.<tipo> no dicionário, lido na hora de mostrar); tipo sem nome: "". Nos
// blocos de controle, simu.descr.<tipo> é a explicação (a conta, as entradas e as saídas: ajudaTipo) e o nome vem do
// simu.cmp_<nome curto> (o mesmo da paleta, catalogo_gecko.py, ROTULOS): nomeTipo, para todos
const descrTipo = (t) => { const k = "simu.descr." + t; return maisimI18n.tem(k) ? tr(k) : ""; };
const nomeTipo = (e) => { const k = "simu.cmp_" + String(e.id_gecko || e.tipo).toLowerCase();
  return maisimI18n.tem(k) ? tr(k) : e.dom === "CONTROL" ? e.nome_tipo || e.tipo : e.nome_tipo || descrTipo(e.tipo) || e.tipo; };
const ajudaTipo = (t) => (["VOLT", "AMP", "TERM"].includes(t) ? "" : descrTipo(t));
// os blocos com useExternal (Marcelo, 24/10): com a caixinha marcada, o Gecko tira estes parâmetros das entradas, a partir da
// entrada de índice `de`, nesta ordem, e ignora o que está no painel. cx: o nome da caixinha no Gecko (no HYS, "external");
// par: o nome curto do parâmetro; simb: o nome junto do borne (não se traduz; o LIMIT e o HYS como o Gecko os escreve)
// SIGNAL (SignalCalculatorExternalWrapper: AMPLITUDE_INDEX 0 … DUTY_INDEX 4): as 5 entradas, amplitude, f, offset, fase e d;
// LIMIT (LimitCalculatorExternal): a entrada 1 é o sinal, a 2 o mínimo e a 3 o máximo; HYS (HysteresisCalculatorExternal):
// a 1 é o sinal e a 2 o h
const EXTERNA = {
  SIGNAL: { cx: "useExternal", de: 0, pars: [{ par: "amplMAX", simb: "Â", k: "simu.ext_amplitude" }, { par: "f", simb: "f", k: "simu.ext_freq" },   // i18n-ok (símbolo)
    { par: "offset", simb: "off", k: "simu.ext_offset" }, { par: "phase", simb: "φ", k: "simu.ext_fase" }, { par: "d", simb: "d", k: "simu.ext_duty" }] },
  LIMIT: { cx: "useExternal", de: 1, pars: [{ par: "min", simb: "min", k: "simu.ext_min" }, { par: "max", simb: "max", k: "simu.ext_max" }] },
  HYS: { cx: "external", de: 1, pars: [{ par: "h", simb: "h", k: "simu.ext_h" }] },
};
// o bloco com as entradas externas (tem todas as entradas: o Gecko já o expandiu): a linha da tabela; senão null
const externaDe = (e) => { const x = EXTERNA[e.tipo]; return x && e.entradas.length === x.de + x.pars.length ? x : null; };
// os bornes das entradas externas, na ordem de pars (os de antes, como o sinal do LIMIT, ficam de fora); sem elas, null
const bornesExternos = (e) => { const x = EXTERNA[e.tipo], t = x && e.terminais.filter((u) => u.lado === "e");
  return t && t.length === x.de + x.pars.length ? t.slice(x.de) : null; };
// o símbolo de cada bloco de controle, o mesmo na folha e na paleta (pelo nome curto do Gecko: SHLD, SGN, GATE…); sem símbolo,
// o nome curto. Na folha, a fonte diminui até caber na caixa (ajustaSimbolo)
const SIMBOLO = { VIEWMOT: "M", LIMIT: "LIM", CONST: "C", SIGNAL: "∿", GATE: "G", GAIN: "K", ADD: "+", SUB: "−", NOT: "¬", AND: "&",   // i18n-ok (símbolos)
  DELAY: "Δt", GE: "≥", VOLT: "V", AMP: "A", PT1: "PT1", PT2: "PT2", INT: "∫", PI: "PI", PD: "d/dt", HYS: "HYS", MUL: "×", DIV: "÷",
  MIN: "min", MAX: "max", SGN: "sgn", TF: "H(s)", OR: "≥1", XOR: "=1", SHLD: "S-H", COUNTER: "CNT", GT: ">", EQ: "=", NE: "≠",
  ABS: "|x|", ROUND: "rnd", SQR: "x²", SQRT: "√x", POW: "xʸ", EXP: "eˣ", LN: "ln", SIN: "sin", COS: "cos", TAN: "tan",
  ASIN: "sin⁻¹", ACOS: "cos⁻¹", ATAN: "tan⁻¹", SDFT: "DFT", ABCDQ: "abc→dq", DQABC: "dq→abc", TIME: "t", THYRISTOR_CONTROL: "THY",
  TEXT: "T" };
// os nomes das entradas (e) e das saídas (s) junto do borne, por dentro da caixa (símbolos: não se traduzem); no painel, o
// nome longo (simu.pino.<tipo>.e<k>, senão este). LIMIT, HYS e SIGNAL com as entradas externas: EXTERNA, acima
const PINOS = { INT: { e: ["x", "R"] }, SHLD: { e: ["x", "z"] }, COUNTER: { e: ["↑", "R"] }, DIV: { e: ["a", "b"] }, POW: { e: ["x", "y"] },
  GE: { e: ["a", "b"] }, GT: { e: ["a", "b"] }, EQ: { e: ["a", "b"] }, NE: { e: ["a", "b"] },
  ABCDQ: { e: ["a", "b", "c", "θ"], s: ["d", "q"] }, DQABC: { e: ["d", "q", "θ"], s: ["a", "b", "c"] },
  THYRISTOR_CONTROL: { e: ["α", "sync"], s: ["1", "2", "3", "4", "5", "6"] } };
// os parâmetros dos blocos de controle: o nome no .ipes (o par do ipes.py, NOMES_CONTROLE) → [o nome curto do Gecko, o do
// painel e da chave simu.par.<tipo>.<curto>; a unidade]. O resto do painel vem do Gecko (editor/params)
const PAR_CTL = { GAIN: { k: ["r0"] }, PT1: { T: ["T", "s"], a1: ["a1"] }, PT2: { T: ["T", "s"], a1: ["a1"] },
  INT: { a1: ["a1", "1/s"], y0: ["y0"], min: ["min"], max: ["max"] }, PI: { r0: ["r0"], a1: ["a1", "1/s"], T_Value: ["T", "s"] },
  PD: { a1: ["a1", "s"] }, HYS: { h: ["h"] }, LIMIT: { minLimit: ["min"], maxLimit: ["max"] }, DELAY: { tDelay: ["T", "s"] },
  SDFT: { windowSpan: ["T", "s"], freq_1: ["F1", "Hz"] }, CONST: { constantValue: ["const"] }, TF: { constant: ["gain"] },
  SIGNAL: { amplitudeAC: ["amplMAX"], frequenz: ["f", "Hz"], anteilDC: ["offset"], phase: ["phase", "°"], tastverhaeltnis: ["d"] },
  THYRISTOR_CONTROL: { onTime: ["ontime", "s"], initFreq: ["initf", "Hz"], phaseShift: ["phase", "°"] } };
const unidCtl = (tipo, curto) => { const x = Object.values(PAR_CTL[tipo] || {}).find(([c]) => c === curto); return x ? x[1] || "" : null; };
// o rótulo e a ajuda de um parâmetro no idioma da página (simu.par.<tipo>.<curto>; o número de entradas é o mesmo em todos);
// sem tradução, o nome do Gecko
const rotuloPar = (tipo, curto) => { const k = `simu.par.${tipo}.${curto}`;
  return maisimI18n.tem(k) ? tr(k) : curto === "numberInputTerminals" ? tr("simu.par.n_entradas") : curto; };
const ajudaPar = (tipo, curto) => { const k = `simu.par.${tipo}.${curto}.d`;
  return maisimI18n.tem(k) ? tr(k) : curto === "numberInputTerminals" ? tr("simu.par.n_entradas.d") : ""; };
const UNID = { resistance: "Ω", inductance: "H", capacitance: "F", amplitude: "V", dcValue: "V", frequency: "Hz", onResistance: "Ω",
  offResistance: "Ω", frequenz: "Hz", phaseDegrees: "°", phase: "°", initialCurrent: "A" };
// a rede térmica (aba Térmica): Rth, Cth, DT e HEAT-SOURCE com dois terminais, desenhados como R, C, fonte de tensão e de
// corrente (o Gecko os modela assim: temperatura ~ tensão, calor ~ corrente); o Pv (a perda de um componente vira calor no
// nó da saída dele) e o TREF (a referência: o zero térmico) com um só (ipes.py, TERMICOS)
const FORMA_TERMICA = { Rth: "R", Cth: "C", DT: "U", "HEAT-SOURCE": "I" };
const UNID_TERMICA = { Rth: ["resistance", "K/W"], Cth: ["capacitance", "J/K"], DT: ["dcValue", "°C"], "HEAT-SOURCE": ["dcValue", "W"] };
const COM_PERDA = ["S", "IGBT", "MOSFET", "THYR", "D"];      // os semicondutores do Gecko (a seção "Perdas" do painel)
const AQUECIVEL = COM_PERDA.concat(["R"]);                     // o que um Pv pode aquecer (o resistor do circuito também: i²R)
const COM_FLUXO = ["Pv", "Rth", "Cth", "HEAT-SOURCE", "DT"];   // onde um FLOW mede (no Pv a perda; nos outros o fluxo de calor)
const CAMPOS_PERDA = ["uF", "rON", "k_on", "k_off", "uK"];  // o modo simples de perdas do Gecko (LossCalculationSimple)
const PERDAS_FLOW = ["total", "conduction", "switching"];  // o que o FLOW lê do Pv (losscomp no .ipes)
// a TF (H(s) = num/den, coeficientes crescentes: e.tf do ipes.py): o texto do polinômio que o campo aceita de volta (tf.py) e,
// curto, o rótulo embaixo do bloco; o "gain" e o "usePolynoms" do Gecko são só do diálogo dele (o MaiSim grava os polinômios)
const TF_SO_GECKO = ["constant", "polynomMode"];
function textoPoli(p, curto) {
  const num = (c) => { const m = Math.abs(c);
    return m && (m < 1e-3 || m >= 1e4) ? m.toExponential(curto ? 2 : 11).replace(/\.?0+e/, "e").replace("e+", "e") : String(+m.toPrecision(curto ? 3 : 12)); };
  const sup = (i) => curto ? String(i).replace(/./g, (d) => "⁰¹²³⁴⁵⁶⁷⁸⁹"[d]) : "^" + i;
  const t = p.map((c, i) => [c, i]).filter(([c]) => c !== 0 || p.length === 1).map(([c, i]) => {
    const m = Math.abs(c), k = i === 0 || m !== 1 ? num(c) : "";
    return [c < 0 ? "-" : "+", k + (i === 0 ? "" : (k && !curto ? " s" : "s") + (i > 1 ? sup(i) : ""))]; });
  const j = curto ? "" : " ";
  return t.map(([sn, x], k) => k === 0 ? (sn === "-" ? "-" : "") + x : `${j}${sn}${j}${x}`).join("") || "0";
}
function rotuloTF(e) {
  const pa = (p) => { const x = textoPoli(p, true); return p.filter((c) => c !== 0).length > 1 ? `(${x})` : x; };
  return e.tf.den.length === 1 && e.tf.den[0] === 1 ? textoPoli(e.tf.num, true) : `${pa(e.tf.num)}/${pa(e.tf.den)}`;
}
const PREFIXO_FLOW = { total: "Pv", conduction: "Pcond", switching: "Psw" };
const pvsDe = (f, nome) => f.elementos.filter((x) => x.tipo === "Pv" && x.mede[0] === nome);   // os Pv que aquecem o componente
const semPonto = (n) => String(n || "").replace(/\./g, "").replace(/[^A-Za-z0-9_]/g, "_");     // IGBT.1 → IGBT1 (nomes de sinal)
const $ = (id) => document.getElementById(id);
let dados = null, folhaAtual = "0", ver = { x: 0, y: 0, w: 100, h: 60 }, mostrar = { controle: true, rotulos: true, corrente: true, medicoes: true };

const PREFIXOS_SI = [[1e9, "G"], [1e6, "M"], [1e3, "k"], [1, ""], [1e-3, "m"], [1e-6, "µ"], [1e-9, "n"], [1e-12, "p"]];
function siPartes(v, dig = 4) {                       // [número, prefixo]: 0.00005 → ["50", "µ"]
  const a = Math.abs(v); if (a === 0) return ["0", ""];
  const [f, p] = PREFIXOS_SI.find(([f]) => a >= f * 0.9999) || PREFIXOS_SI[PREFIXOS_SI.length - 1];
  return [String(+(v / f).toPrecision(dig)), p];
}
function si(v, u, dig = 4) {
  if (v == null || !isFinite(v)) return "–";
  if (u === "%") return `${+v.toPrecision(dig)} %`;       // 0,5 %, não "500 m%"
  const [x, p] = siPartes(v, dig);
  return `${x} ${p}${u || ""}`.trim();
}
// os números digitados (Marcelo, 27/10): em todo campo de número, os prefixos de engenharia — p n u/µ/μ m k M G (maiúscula
// e minúscula contam: m é mili, M é mega) — com a unidade depois do prefixo ignorada (50us, 20kHz, 1mF, 10Ω, 2 µs), a
// vírgula ou o ponto decimal (0,5u) e as formas de sempre (5e-7, 0.00005). A unidade sozinha não é prefixo (1s, 5V, 2F);
// o "m" sozinho é mili (não metro); o K maiúsculo (quilo ou kelvin?) não vale. NaN: não é número (o campo mostra o erro)
const PREFIXO_EXP = { p: -12, n: -9, u: -6, "µ": -6, "μ": -6, m: -3, k: 3, M: 6, G: 9 };
const UNIDADES_SI = new Set(["s", "Hz", "V", "A", "W", "\u03A9", "\u2126", "ohm", "Ohm", "F", "H", "S", "J", "N", "Nm", "T", "Wb", "rad", "rpm", "VA", "var", "VAr", "Wh", "C", "°C"]);
function lerNumero(txt) {
  let s = String(txt == null ? "" : txt).trim();
  if (s.includes(",")) { if (s.includes(".") || s.indexOf(",") !== s.lastIndexOf(",")) return NaN; s = s.replace(",", "."); }
  const m = s.match(/^([+-]?(?:\d+(?:\.\d*)?|\.\d+))(?:[eE]([+-]?\d+))?\s*(.*)$/);
  if (!m) return NaN;
  const [, base, e1, resto] = m;
  let ex;
  if (!resto || UNIDADES_SI.has(resto)) ex = 0;              // sem prefixo (a unidade sozinha)
  else if (resto[0] in PREFIXO_EXP && (resto.length === 1 || UNIDADES_SI.has(resto.slice(1)))) ex = PREFIXO_EXP[resto[0]];
  else return NaN;
  const v = Number(`${base}e${(+e1 || 0) + ex}`);            // pelo texto: 50u dá 5e-5 exato (50 × 1e-6 daria 4.9999…e-5)
  return Number.isFinite(v) ? v : NaN;
}
// o número de volta no campo, curto e com o prefixo (sem a unidade, que está no rótulo): 5e-7 → "500n", 0.04 → "40m"
const numCampo = (v) => { const [x, p] = siPartes(Number(v), 6); return Number.isFinite(Number(v)) ? x + p : String(v ?? ""); };
const unidadeVista = (u) => (/^ohms?$/i.test(u || "") ? "Ω" : u || "");   // o "ohm" dos parâmetros do Gecko
// o que foi entendido, para a nota ao lado do campo: com a unidade, o prefixo (1 kΩ, 50 µs); sem unidade, o número como se
// lê (0.5, 1000) e o prefixo só nos muito grandes ou pequenos
function textoLido(v, u = "") {
  u = unidadeVista(u);
  if (!u && (v === 0 || (Math.abs(v) >= 1e-3 && Math.abs(v) < 1e6))) return [String(+v.toPrecision(6)), ""];
  const [x, p] = siPartes(v, 6); return [`${x} ${p}${u}`.trim(), p];
}
// a nota do campo de número: "= 50 µs" (o que foi entendido) ou o erro, embaixo dele (aria-describedby; aria-live). Escondida
// quando não acrescenta nada (um número simples, sem prefixo na leitura). op.un: a unidade (texto ou função: a da linha);
// op.comVar: aceita $nome (fica como está: quem envia trata); op.positivo; op.extra(v): o que vem depois ("→ 10 000 amostras");
// op.apos: o elemento depois do qual vai a nota. Devolve a função que confere (true: número válido, ou $nome); vazio, a nota
// só aparece na hora de enviar (confere(true)): o campo vazio não começa com erro
let notasNum = 0;
function campoNumero(inp, op = {}) {
  if (!inp) return () => true;
  let n = inp._nota;
  if (!n) {
    n = document.createElement("small"); n.className = "num-lido"; n.id = `num-lido-${++notasNum}`; n.setAttribute("aria-live", "polite");
    (op.apos || inp).insertAdjacentElement("afterend", n); inp._nota = n; n._campo = inp;
    inp.setAttribute("aria-describedby", [inp.getAttribute("aria-describedby"), n.id].filter(Boolean).join(" "));
    inp.addEventListener("input", () => inp._confere());
  }
  inp._confere = (envio = false) => {
    const txt = inp.value.trim(), un = (typeof op.un === "function" ? op.un() : op.un) || "";
    const poe = (t, erro) => { n.textContent = t; n.hidden = !t; n.classList.toggle("erro", erro); inp.classList.toggle("invalido", erro);
      if (erro) inp.setAttribute("aria-invalid", "true"); else inp.removeAttribute("aria-invalid"); };
    if (op.comVar && txt.startsWith("$")) { poe("", false); return true; }
    if (!txt && !envio) { poe("", false); return false; }
    const v = lerNumero(txt);
    if (!Number.isFinite(v)) { poe(tr(op.comVar ? "simu.num_invalido_var" : "simu.num_invalido"), true); return false; }
    if (op.positivo && !(v > 0)) { poe(tr("simu.num_positivo"), true); return false; }
    const [lido, p] = textoLido(v, un), extra = op.extra ? op.extra(v) : "";
    poe(/^[+-]?(\d+[.,]?\d*|[.,]\d+)$/.test(txt) && !p && !extra ? "" : extra ? tr("simu.num_lido_mais", { v: lido, extra }) : tr("simu.num_lido", { v: lido }), false); return true;
  };
  inp._confere(); return inp._confere;
}
function no(tag, at, pai) { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (pai) pai.appendChild(e); return e; }
let rotulosFeitos = new Set();                              // o mesmo rótulo no mesmo lugar só uma vez (fio e terminal)
function rotulo(pai, x, y, s, at) {
  const k = `${s}@${Math.round(x)},${Math.round(y)}`;
  if (rotulosFeitos.has(k)) return null;
  rotulosFeitos.add(k); return texto(pai, x, y, s, at);
}
// corta um texto já desenhado (com …) até caber em larg quadrados da grade, pela largura medida; curto demais, sai
function cortaAte(t, larg) {
  const cheio = t.textContent; let n = cheio.length;
  while (n > 2 && t.getComputedTextLength() > larg * G) { n--; t.textContent = cheio.slice(0, n - 1) + "…"; }
  if (t.getComputedTextLength() > larg * G) t.remove();
}
// os nomes dos sinais em notação matemática, como no scope (Marcelo, 24/10: "mostrar no circuito as notações, o v_o"):
// v_o → v itálico com o "o" subscrito, i_Lf_a → i com "Lf,a"; a letra (uma só) em itálico, na fonte do LaTeX, o subscrito em pé
const RE_MAT = /(^|[^\p{L}\p{N}_])([A-Za-z]{1,4})_([A-Za-z0-9]+(?:_[A-Za-z0-9]+)*)(?![\p{L}\p{N}_])/gu;   // a mesma regra do scope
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
const MAT = "KaTeX_Main, 'Latin Modern Roman', 'Times New Roman', serif";
function textoMat(pai, x, y, s, at = {}) {             // como texto(), com o nome em notação (o original no data-txt)
  const t = texto(pai, x, y, "", at); poeMat(t, s, parseFloat(at["font-size"]) || 0.62 * G); return t;
}
function poeMat(t, s, fs) {                            // enche um <text> já feito com o nome em notação (tamanho fs, px); o original no data-txt
  t.textContent = ""; t.setAttribute("data-txt", s);
  for (const q of partesMat(s)) {
    if (q.txt != null) { no("tspan", {}, t).textContent = q.txt; continue; }
    no("tspan", q.base.length === 1 ? { "font-family": `KaTeX_Math, ${MAT}`, "font-style": "italic", "font-size": fs * 1.18, "font-weight": 400 }
      : { "font-family": MAT, "font-size": fs * 1.1, "font-weight": 400 }, t).textContent = q.base;
    no("tspan", { "font-family": MAT, "font-size": fs * 0.82, "font-weight": 400, dy: fs * 0.3 }, t).textContent = q.sub;
    no("tspan", { "font-size": fs * 0.01, dy: -fs * 0.3 }, t).textContent = "\u200b";   // volta à linha de base
  }
  return t;
}
// o mesmo nome em HTML (a lista de painéis do sinal; Marcelo, 24/10: "no seletor de painel trazer a notação também"): a
// letra em itálico na fonte do LaTeX, o subscrito em pé; o resto do texto escapado
function htmlMat(s) {
  return partesMat(s).map((q) => q.txt != null ? escT(q.txt)
    : `<span class="mat"><span class="${q.base.length === 1 ? "mat-l" : "mat-b"}">${escT(q.base)}</span><sub>${escT(q.sub)}</sub></span>`).join("");
}
const largMat = (s) => partesMat(s).reduce((n, q) => n + (q.txt != null ? q.txt.length : q.base.length * 1.1 + q.sub.length * 0.8), 0);   // em caracteres
function texto(pai, x, y, s, at = {}) { const t = no("text", Object.assign({ x: x * G, y: y * G, "font-size": 0.62 * G, "dominant-baseline": "middle" }, at), pai); t.textContent = s; return t; }
const P = (p) => `${p[0] * G},${p[1] * G}`;
const ICONE_TOPO = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"><path d="M8 1.8 14 5 8 8.2 2 5z" fill="currentColor" fill-opacity=".85"/><path d="M2 8l6 3.2L14 8" opacity=".6"/><path d="M2 11l6 3.2 6-3.2" opacity=".35"/></svg>`;
const soma = (a, b, k = 1) => [a[0] + k * b[0], a[1] + k * b[1]];

// ---------------------------------------------------------------- símbolos dos elementos de dois pinos
// bolinhas de junção. Regra do Gecko (PotentialArea.geometricOnSamePotential): há ligação onde uma PONTA (de conexão ou
// terminal de componente) cai em qualquer ponto de outra conexão; cruzamento sem ponta não liga. Bolinha onde três ou mais
// ramos se encontram e há uma ponta: conexão que passa pelo ponto conta 2 ramos; ponta ou terminal, 1. Potência e controle à parte.
const domTerm = (e, t) => t.dom || (e.dom === "CONTROL" || e.dom === "THERM" ? e.dom : "LK");
const corFio = (d) => d === "CONTROL" ? COR.fioCT : d === "THERM" ? COR.fioTH : COR.fioLK;   // a conexão térmica em laranja
const corDom = (d) => d === "LK" ? COR.lk : d === "THERM" ? COR.th : COR.ct;                // e os terminais
function juncoes(f) {
  const ramos = new Map(), ponta = new Set();
  const soma = (d, x, y, n, eh) => { const k = `${d}|${x},${y}`; ramos.set(k, (ramos.get(k) || 0) + n); if (eh) ponta.add(k); };
  for (const w of f.fios) {
    const visto = new Set();
    w.pts.forEach((p, i) => { const fim = i === 0 || i === w.pts.length - 1, k = p.join(",");
      if (visto.has(k) && !fim) return; visto.add(k); soma(w.dom, p[0], p[1], fim ? 1 : 2, fim); });
  }
  for (const e of f.elementos) { if (e.tipo === "SCOPE") continue; for (const t of e.terminais || []) soma(domTerm(e, t), t.x, t.y, 1, true); }
  return [...ramos].filter(([k, n]) => n >= 3 && ponta.has(k)).map(([k]) => { const [d, xy] = k.split("|"); return [d, ...xy.split(",").map(Number)]; });
}
function desenhaJuncoes(g, f) {
  for (const [d, x, y] of juncoes(f)) {
    if (d === "CONTROL" && !mostrar.controle) continue;
    no("circle", { class: "juncao", cx: x * G, cy: y * G, r: 0.24 * G, fill: corFio(d) }, g);
  }
}
// medidores: o nome com que o sinal vai para o /maisim/scope (o rótulo da saída, ou o nome do bloco, como em rodar() no servidor)
// dentro de um subcircuito, o nome leva o SM na frente (SM_1_vCSm), como em rodar() no servidor
// o nome que o servidor dá (dados.canais: com o desempate de dois rótulos que viram o mesmo nome, v-o e v+o → v_o e v_o_);
// sem ele (um componente fora dos dois destinos), o nome montado aqui, como antes
// um bloco com várias saídas (abc>>dq, DEMUX, Java…) dá um canal por saída (dados.canais_saidas); o canal dele é o da 1ª
const canaisDe = (e, fid = folhaAtual) => (fid === "0" && dados && dados.canais_saidas && dados.canais_saidas[e.nome]) || [canalScope(e, fid)];
const canalScope = (e, fid = folhaAtual) => {
  const el = fid === "0" ? e.nome : `${dados.folhas[fid].nome}#${e.nome}`;
  if (fid === "0" && dados && dados.canais_saidas && dados.canais_saidas[el]) return dados.canais_saidas[el][0];
  if (dados && dados.canais && dados.canais[el]) return dados.canais[el];
  const c = (e.saidas[0] || e.nome).replace(/[^A-Za-z0-9_]/g, "_");
  return fid === "0" ? c : `${prefixoSub(dados.folhas[fid].nome)}_${c}`; };
const MEDIDOR = new Set(["VOLT", "AMP", "TEMP", "FLOW"]);     // TEMP e FLOW: a temperatura e a perda (aba Measure, térmicos)
// a seção e o painel do scope de um sinal (Marcelo, 23/10): o layout do scope é por circuito, guardado no navegador (o mesmo
// endereço do simu: as duas páginas veem o mesmo); escolher aqui muda o layout, e o scope (aqui dentro ou na
// janela dele) se remonta. Um circuito ainda no automático: o automático vira o layout dele antes (os outros sinais não somem)
// A chave é a mesma do scope (o servidor diz qual: o caminho do circuito; um novo, o momento em que foi criado)
function circuitoDoLayout() {
  if (!dados || dados.fechado) return "";
  return String(dados.chave_layout || (/^\(/.test(dados.arq || "") ? "" : dados.arq || ""));
}
const nomeDoLayout = () => (ed.novo || String((dados && dados.arq) || "").split("/").pop().replace(/\.ipes$/, ""));
// o padrão do circuito (o .scope.json ao lado dele): um circuito ainda sem layout neste navegador parte dele, como no scope
let padraoLayout = { chave: null, L: null };
async function lePadraoLayout() {
  const c = circuitoDoLayout(); if (!c || padraoLayout.chave === c) return;
  let L = null;
  if (!/^novo[: ]/.test(c)) try { const r = await fetch(`/maisim/simu/scope/padrao?modelo=${encodeURIComponent(c)}`); if (r.ok) L = (await r.json()).layout || null; } catch (e) { /* sem padrão */ }
  padraoLayout = { chave: c, L };
}
function canaisDoCircuito() {                            // os sinais que vão para o scope (medidores, tags, saídas de blocos), na ordem do scope
  const out = [];
  for (const [fid, f] of Object.entries((dados && dados.folhas) || {}))
    for (const e of f.elementos) if ((MEDIDOR.has(e.tipo) || ehTag(e) || ehSinal(e, fid)) && noScope(e)) out.push(...canaisDe(e, fid));   // só os gravados (→ Scope)
  return [...new Set(out)].sort();
}
function leLayoutCircuito() {                          // o guardado (v5; o de antes, v4, pelo nome), o padrão ou o automático
  const c = circuitoDoLayout(); if (!c) return null;
  // o título fica em português: vai guardado no layout (o mesmo que o scope.js monta e compara); o scope mostra no idioma
  const auto = () => ({ colunas: 2, itens: [{ secao: nomeDoLayout() }, { titulo: "Sinais da rodada", sinais: canaisDoCircuito().slice(0, 8), largura: 1 }] });   // o automático do scope · i18n-ok: protocolo
  let j = null; try { j = JSON.parse(localStorage.getItem(`maisim-scope-layout-v5:${c}`) || "null"); } catch (e) { /* o próximo */ }
  if (j && Array.isArray(j.itens)) return j.itens.length ? j : auto();   // guardado vazio: o automático (como no scope)
  if (!/^novo[: ]/.test(c)) try { j = JSON.parse(localStorage.getItem(`maisim-scope-layout-v4:${nomeDoLayout()}`) || "null");
    if (j && Array.isArray(j.itens) && j.itens.length) return j; } catch (e) { /* o próximo */ }
  if (padraoLayout.chave === c && padraoLayout.L) return JSON.parse(JSON.stringify(padraoLayout.L));
  return auto();
}
function gravaLayoutCircuito(L) {
  try { localStorage.setItem(`maisim-scope-layout-v5:${circuitoDoLayout()}`, JSON.stringify(L)); return true; } catch (e) { msg(tr("simu.layout_nao_guardou"), "erro"); return false; }
}
// salvar como: o layout do scope vai junto para o arquivo novo (como o .scope.json no servidor); sem layout, o que estava
// guardado para aquele caminho (de outro circuito, que estava lá antes) sai
function levaLayout(de, para) {
  if (!de || !para || de === para) return;
  try { const v = localStorage.getItem(`maisim-scope-layout-v5:${de}`);
    if (v !== null) localStorage.setItem(`maisim-scope-layout-v5:${para}`, v); else localStorage.removeItem(`maisim-scope-layout-v5:${para}`); } catch (e) { /* ok */ }
}
// o layout mudou no scope (outra janela) com as escolhas abertas aqui: refaz as listas (os números delas são posições)
let redesenhaNoPainel = null;
addEventListener("storage", (e) => { if (redesenhaNoPainel && e.key === `maisim-scope-layout-v5:${circuitoDoLayout()}`) redesenhaNoPainel(); });
function gruposDoLayout(L) {                             // [{secao, paineis: [item]}]; os painéis antes da 1ª seção ficam em "(sem seção)"; os XY (os sinais vêm do modo deles) não
  const gs = []; let g = null;                            // (secao "": o nome mostrado é o do idioma, nomeSecao)
  for (const x of L.itens) { if (x.secao) { g = { secao: x.secao, item: x, paineis: [] }; gs.push(g); } else if (!x.xy) { if (!g) { g = { secao: "", item: null, paineis: [] }; gs.push(g); } g.paineis.push(x); } }
  return gs;
}
const nomeSecao = (g) => g.secao || tr("simu.sem_secao");
// a cor escolhida aqui vale também no scope (Marcelo, 24/10: "a cor quando seleciona pelo circuito tb ir pra lá"): a cor do
// sinal no scope fica no navegador (maisim-scope-cores, a mesma de "cor, espessura e traço" lá); "Padrão" tira a de lá também.
// O scope aberto (noutra janela ou aqui dentro) ouve o storage e redesenha
// ao abrir um circuito (ou quando as cores dele mudam por outro caminho), as cores escolhidas nele vão para o scope também;
// só quando mudam (o desenho se refaz muito) e sem apagar as do scope que este circuito não escolheu
let coresSincronizadas = null;
function sincronizaCores() {
  const c = (dados && dados.cores_escolhidas) || {}, k = JSON.stringify(c);
  if (k === coresSincronizadas) return; coresSincronizadas = k;
  try { const s = JSON.parse(localStorage.getItem("maisim-scope-cores") || "{}") || {}; let mudou = false;
    for (const [canal, cor] of Object.entries(c)) if (cor && s[canal] !== cor) { s[canal] = cor; mudou = true; }
    if (mudou) localStorage.setItem("maisim-scope-cores", JSON.stringify(s)); } catch (e) { /* sem o navegador guardar: só no circuito */ }
}
function corNoScope(canal, cor) {
  try { const c = JSON.parse(localStorage.getItem("maisim-scope-cores") || "{}") || {};
    if (cor) c[canal] = cor; else delete c[canal];
    localStorage.setItem("maisim-scope-cores", JSON.stringify(c)); } catch (e) { /* sem o navegador guardar: só no circuito */ }
}
// os painéis do scope de um sinal (Marcelo, 24/10: um sinal em vários painéis): a seção numa lista; os painéis dela, um
// quadradinho cada (marcar põe o sinal naquele painel, desmarcar tira só dele; nos de outras seções ele fica, e a linha
// "também em" diz onde); "+ novo painel…" cria um painel na seção já com o sinal, e o ✕ apaga painéis da seção
function ligaNoPainel(np) {
  const canal = np.dataset.canal, selS = np.querySelector("#p-secao"), lista = np.querySelector("#p-paineis");
  const btNovo = np.querySelector("#p-painel-novo"), btApaga = np.querySelector("#p-painel-apaga"), tambem = np.querySelector("#p-tambem");
  const tituloDe = (p) => p.titulo || tr("simu.sem_titulo"), tem = (p) => Array.isArray(p.sinais) && p.sinais.includes(canal);
  // a impressão de um painel: dois sem título (ou de mesmo título) na mesma posição não passam um pelo outro se algo mudou
  const impressao = (p) => JSON.stringify({ titulo: p.titulo, sinais: p.sinais, largura: p.largura });
  const kDaSecao = (nome) => gruposDoLayout(leLayoutCircuito()).findIndex((g) => g.secao === nome);
  // enquanto o padrão do circuito vem, tudo espera (marcar agora gravaria o automático, e o padrão não entraria mais)
  let esperando = true;
  // a seção mostrada: a escolhida (a posição dela na lista; -1: nenhuma), ou a 1ª em que o sinal está
  const desenhaOps = (secaoEscolhida) => {
    if (!np.isConnected) { if (redesenhaNoPainel === redesenha) redesenhaNoPainel = null; return; }   // o painel de propriedades já é outro
    const gs = gruposDoLayout(leLayoutCircuito());
    const sAtual = secaoEscolhida === -1 ? -1 : gs[secaoEscolhida] ? secaoEscolhida : gs.findIndex((g) => g.paineis.some(tem));
    // data-secao, data-titulo: o nome de verdade (a conferência abaixo não depende do texto mostrado, que muda com o idioma)
    selS.innerHTML = `<option value="">—</option>` + gs.map((g, k) => `<option value="${k}" data-secao="${escT(g.secao)}"${k === sAtual ? " selected" : ""}>${escT(nomeSecao(g))}</option>`).join("") + `<option value="+">${escT(tr("simu.op_nova_secao"))}</option>`;
    const g = gs[sAtual], trava = esperando ? " disabled" : "";
    lista.innerHTML = !g ? `<i>${escT(tr(gs.some((x) => x.paineis.some(tem)) ? "simu.escolha_secao" : "simu.op_fora_painel"))}</i>`
      : !g.paineis.length ? `<i>${escT(tr("simu.sem_paineis"))}</i>`
      : g.paineis.map((p, k) => `<label><input type="checkbox" data-k="${k}" data-titulo="${escT(p.titulo || "")}" data-impressao="${escT(impressao(p))}"${tem(p) ? " checked" : ""}${trava}><span title="${escT(tituloDe(p))}">${htmlMat(tituloDe(p))}</span></label>`).join("");
    const fora = gs.flatMap((x, k) => (k === sAtual ? [] : x.paineis.filter(tem).map((p) => `${nomeSecao(x)} › ${tituloDe(p)}`)));
    tambem.textContent = fora.length ? tr("simu.tambem_em", { onde: fora.join(" · ") }) : ""; tambem.hidden = !fora.length;
    selS.disabled = esperando; btNovo.disabled = !g || esperando; btApaga.disabled = !g || !g.paineis.length || esperando;
  };
  const mudou = () => { msg(tr("simu.layout_mudou"), "erro"); desenhaOps(); };
  // a seção da lista no layout L, conferida pelo nome: outra janela pode ter mexido no layout (as posições seriam outras)
  const secaoDaLista = (L) => { const o = selS.selectedOptions[0];
    const g = o && o.dataset.secao != null ? gruposDoLayout(L)[+selS.value] : null; return g && g.secao === o.dataset.secao ? g : null; };
  selS.onchange = async () => {
    if (selS.value === "+") {
      const r = await modal({ titulo: escT(tr("simu.m_nova_secao")), campos: [{ nome: "secao", rotulo: escT(tr("simu.m_nome_secao")), valor: "" }, { nome: "painel", rotulo: escT(tr("simu.m_painel")), valor: escT(canal) }], ok: escT(tr("simu.criar")) });
      const s = r && r.secao.trim(), t = (r && r.painel.trim()) || canal;
      if (!s) { desenhaOps(); return; }
      const L = leLayoutCircuito();
      L.itens.push({ secao: s }, { titulo: t, sinais: [canal], largura: 1 });
      if (gravaLayoutCircuito(L)) msg(tr("simu.entra_no_painel", { canal, titulo: t, secao: s }), "ok");
      desenhaOps(gruposDoLayout(L).length - 1); return;   // a seção nova é a última
    }
    desenhaOps(selS.value === "" ? -1 : +selS.value);
  };
  lista.onchange = (ev) => {                             // um quadradinho: o sinal entra ou sai SÓ deste painel
    const cx = ev.target; if (!cx.matches("input[data-k]")) return;
    const L = leLayoutCircuito(), g = secaoDaLista(L), painel = g && g.paineis[+cx.dataset.k];
    if (!painel || impressao(painel) !== cx.dataset.impressao) return mudou();
    const sinais = Array.isArray(painel.sinais) ? painel.sinais.filter((c) => c !== canal) : [];
    painel.sinais = cx.checked ? [...sinais, canal] : sinais;
    if (gravaLayoutCircuito(L)) msg(tr(cx.checked ? "simu.entra_no_painel" : "simu.sai_do_painel", { canal, titulo: tituloDe(painel), secao: nomeSecao(g) }), "ok");
    desenhaOps(+selS.value);
  };
  btNovo.onclick = async () => {                         // um painel novo no fim da seção, já com o sinal
    const g = secaoDaLista(leLayoutCircuito()); if (!g) return mudou();
    const r = await modal({ titulo: escT(tr("simu.m_novo_painel", { secao: nomeSecao(g) })), campos: [{ nome: "painel", rotulo: escT(tr("simu.m_titulo_painel")), valor: escT(canal) }], ok: escT(tr("simu.criar")) });
    const t = r && r.painel.trim(); if (!t) return;
    const L = leLayoutCircuito(), g2 = secaoDaLista(L); if (!g2 || g2.secao !== g.secao) return mudou();
    const ultimo = g2.paineis.length ? g2.paineis[g2.paineis.length - 1] : g2.item;
    L.itens.splice(ultimo ? L.itens.indexOf(ultimo) + 1 : L.itens.length, 0, { titulo: t, sinais: [canal], largura: 1 });
    if (gravaLayoutCircuito(L)) msg(tr("simu.entra_no_painel", { canal, titulo: t, secao: nomeSecao(g2) }), "ok");
    desenhaOps(+selS.value);
  };
  // ✕: apagar painéis da seção (um criado por engano polui a lista; Marcelo, 24/10) — escolhe numa janela, com quantos sinais
  // cada um tem; os sinais só saem do layout do scope (a gravação não muda), e o scope aberto acompanha
  btApaga.onclick = async () => {
    const g = secaoDaLista(leLayoutCircuito());
    if (!g || !g.paineis.length) return mudou();
    let caixa = null; const marcas = g.paineis.map(impressao);   // como estavam ao abrir a janela
    const html = `<div class="apaga-paineis">${g.paineis.map((p, k) => `<label><input type="checkbox" data-k="${k}"> ${escT(tituloDe(p))}
      <small>${escT(tr("simu.n_sinais_painel", { n: (p.sinais || []).length }))}</small></label>`).join("")}</div>`;
    const r = await modal({ titulo: escT(tr("simu.m_apagar_paineis", { secao: nomeSecao(g) })), texto: escT(tr("simu.m_apagar_paineis_txt")), html,
      ok: escT(tr("simu.apagar")), perigo: true, monta: (f) => { caixa = f; } });
    if (!r || !caixa) return;
    const ks = [...caixa.querySelectorAll("input[data-k]:checked")].map((i) => +i.dataset.k);
    if (!ks.length) return;
    const L = leLayoutCircuito(), g2 = secaoDaLista(L);
    if (!g2 || g2.secao !== g.secao || ks.some((k) => !g2.paineis[k] || impressao(g2.paineis[k]) !== marcas[k])) return mudou();
    const tira = new Set(ks.map((k) => g2.paineis[k])), resto = L.itens.filter((x) => !tira.has(x));
    if (!resto.some((x) => !x.secao)) { msg(tr("simu.nao_apaga_tudo"), "erro"); return; }   // sem nenhum painel (só seções), o scope voltaria ao automático
    L.itens = resto;
    if (gravaLayoutCircuito(L)) msg(tr("simu.paineis_apagados", { n: tira.size, secao: nomeSecao(g2) }), "ok");
    const k = kDaSecao(g2.secao); desenhaOps(k >= 0 ? k : undefined);   // pela seção (o nome; as posições mudaram)
  };
  // o layout mudou noutra janela (o scope): refaz, na mesma seção se ela ainda existe (pelo nome); com "—", fica em "—"
  const redesenha = () => { const o = selS.selectedOptions[0], nome = o && o.dataset.secao;
    if (nome == null) return desenhaOps(o && o.value === "" ? -1 : undefined);
    const k = kDaSecao(nome); desenhaOps(k >= 0 ? k : undefined); };
  redesenhaNoPainel = redesenha;
  desenhaOps();
  lePadraoLayout().then(() => { esperando = false; desenhaOps(); });
}
// a tag (scope e controle): um ganho 1 do Gecko (r0 = 1) chamado TAG.k — repassa o sinal ligado na entrada, e o nome da saída é o
// nome do sinal no /maisim/scope e no m[...] do controle (como um medidor). Para levar um sinal para fora de um subcircuito
// (por um Control Terminal) e dar a ele o nome que quiser, ou marcar qualquer ponto de controle
// para onde vai o sinal deste componente (Marcelo, 24/10: as duas caixinhas do painel, "→ Scope" e "→ Controle"; vai junto
// com a aparência do circuito): no scope, vira coluna gravada na rodada; no controle, fica no m[...]. O servidor diz quem está
// fora de cada um (fora_scope, fora_controle; um servidor de antes, só "fora": fora dos dois)
const foraDe = (e, k) => !!(dados && e.uid && (dados[`fora_${k}`] || dados.fora || []).includes(e.uid));
const noScope = (e) => !foraDe(e, "scope"), noControle = (e) => !foraDe(e, "controle");
const destinoDe = (e) => noScope(e) ? (noControle(e) ? "ambos" : "scope") : noControle(e) ? "controle" : "fora";
// componentes cujo sinal vai para o scope e o controle: na folha principal, os blocos de controle com saída; nos SMs, os
// medidores e as tags (sinais_da_rodada, no servidor)
const ehSinal = (e, fid) => fid === "0" ? e.dom === "CONTROL" && !["TERM", "GATE", "SCOPE"].includes(e.tipo) && e.saidas.length > 0
  : MEDIDOR.has(e.tipo) || ehTag(e);
const ehTag = (e) => e.tipo === "GAIN" && /^TAG\.\d+$/.test(e.nome);
const TAG_ITEM = { enum: "MAISIM_TAG", dom: "CONTROL", typ: 7, classe: "ReglerGain", id: "TAG", get nome() { return tr("simu.tag_item"); }, criar: "GAIN" };
function medicoes(f) {                                 // o que está sendo medido nesta folha: corrente de quem, tensão de que nós
  const I = new Map(), V = new Map();
  for (const e of f.elementos) {
    if (e.tipo === "AMP" && e.mede[0]) I.set(e.mede[0], [canalScope(e), e.nome]);       // [canal, o medidor]
    if (e.tipo === "VOLT") e.mede.forEach((n, k) => n && !V.has(n) && V.set(n, [canalScope(e), k ? "−" : "+", e.nome]));
  }
  return { I, V };
}
// cores das medições (pedido de Marcelo): como no osciloscópio — ponta de prova vermelha (V+) e garra preta (V−), a corrente
// num azul de sensor Hall; a BORDA é a cor do canal (a escolhida, ou o padrão que o servidor dá: amarelo, ciano, magenta,
// verde; corrente azul Hall), a mesma que a rodada leva no meta para o scope
// o seletor de onde fica a ponta (+) ou a garra (−) do voltímetro: os componentes ligados ao nó (o servidor diz quais)
function seletorPonta(e, k) {
  const no_ = e.mede[k]; if (!no_) return "";
  const comps = ((dados.nos_medidos && dados.nos_medidos[folhaAtual]) || {})[no_] || [];
  const atual = ((dados.pontas || {})[canalScope(e)] || {})[k ? "-" : "+"] || "";
  if (!comps.length && !atual) return "";
  const saiu = atual && !comps.some((c) => c.nome === atual);   // a escolhida não está mais no nó
  const tit = tr(`simu.t_onde_${k ? "garra" : "ponta"}${saiu ? "_saiu" : ""}`, { no: no_ });
  return `<label class="ponta-no"><span>${escT(tr(k ? "simu.garra_no" : "simu.ponta_no"))}</span><input data-ponta="${k ? "-" : "+"}" value="${escT(atual || tr("simu.automatico"))}"
    placeholder="${escT(tr("simu.ph_busca"))}" autocomplete="off" title="${escT(tit)}"></label>`;
}
const corCanal = (canal, tipo = "VOLT") => (dados && dados.cores && dados.cores[canal]) || (tipo === "AMP" ? "#0ea5e9" : tipo === "TEMP" || tipo === "FLOW" ? "#f97316" : "#eab308");
// as marcas levam o nome do medidor (data-medidor): clicar nelas abre o medidor (Marcelo, 22/10: "clicar na bolinha do sensor
// e ele abrir os dados")
const marcaDe = (g, medidor, x, y) => no("g", Object.assign({ class: "medido", transform: `translate(${x * G},${y * G})` },
  medidor ? { "data-medidor": medidor, title: tr("simu.t_marca", { medidor }) } : {}), g);
function marcaMedida(g, e, canal, medidor) {           // no componente medido: um "A" (azul Hall) e o nome do sinal no scope
  const [t1, t2] = e.terminais, c = [(t1.x + t2.x) / 2, (t1.y + t2.y) / 2];
  const emCima = txtDe(e).ancora === "middle";                       // deitado com o nome em cima: a marca vai mais à esquerda
  const p = emCima ? [c[0] - 1.9, c[1] - 1.15] : [c[0] - 1.1, c[1] - 1.1], cor = corCanal(canal, "AMP");
  const gg = marcaDe(g, medidor, p[0], p[1]);
  no("circle", { cx: 0, cy: 0, r: 0.42 * G, fill: COR.ampFundo, stroke: cor, "stroke-width": 2 }, gg);
  texto(gg, 0, 0.02, "A", { "text-anchor": "middle", fill: COR.ampTexto, "font-size": 0.5 * G, "font-weight": 700, "dominant-baseline": "middle" });
  textoMat(gg, -0.6, 0.02, canal, { "text-anchor": "end", fill: COR.texto2, "font-size": 0.48 * G, "dominant-baseline": "middle" });
}
function marcaNo(g, x, y, [canal, sinal, medidor]) {   // num nó medido pelo voltímetro: "V+" (vermelho) / "V−" (preto) e o nome do sinal
  const gg = marcaDe(g, medidor, x, y), cor = corCanal(canal, "VOLT");
  no("rect", { x: -0.15 * G, y: -1.05 * G, width: 1.05 * G, height: 0.62 * G, rx: 0.2 * G, fill: sinal === "+" ? "#dc2626" : "#111827", stroke: cor, "stroke-width": 2 }, gg);
  texto(gg, 0.37, -0.72, "V" + sinal, { "text-anchor": "middle", fill: "#fff", "font-size": 0.42 * G, "font-weight": 700, "dominant-baseline": "middle" });
  textoMat(gg, 1.05, -0.72, canal, { fill: COR.texto2, "font-size": 0.45 * G, "dominant-baseline": "middle" });
}
// a cor da etiqueta de um sinal: a do canal (a escolhida, ou a padrão dos medidores); um bloco ou uma tag sem cor escolhida
// fica com a cor do controle (o scope dá a da paleta dele)
const corSinal = (canal, e) => MEDIDOR.has(e.tipo) ? corCanal(canal, e.tipo) : (dados && dados.cores && dados.cores[canal]) || COR.ct;
// no painel: a cor do canal e a seção e o painel do scope de um sinal que vai para o scope (medidor, tag ou saída de bloco).
// Um bloco com várias saídas (abc>>dq, DEMUX, PMSM…) tem um canal por saída: em cima, uma escolha de qual (pelo nome do
// canal, em notação), e a cor, a seção e os painéis valem para a escolhida — que fica ao refazer o painel (saidaNoPainel)
let saidaNoPainel = { nome: null, k: 0 };
const saidaEscolhida = (e, cs) => (saidaNoPainel.nome === e.nome && saidaNoPainel.k < cs.length ? saidaNoPainel.k : 0);
function caixaScope(e) {
  const cs = canaisDe(e), k = saidaEscolhida(e, cs);
  const canal = cs[k], cor = corSinal(canal, e), escolhida = !!(dados.cores_escolhidas && dados.cores_escolhidas[canal]);
  const amostras = e.tipo === "AMP" ? ["#0ea5e9", "#eab308", "#06b6d4", "#d946ef", "#22c55e", "#f97316"] : ["#eab308", "#06b6d4", "#d946ef", "#22c55e", "#0ea5e9", "#f97316"];
  const ativa = (c) => cor === c && (MEDIDOR.has(e.tipo) || escolhida);   // um bloco sem cor escolhida: nenhuma (a do scope)
  const saidas = cs.length > 1 ? `<div class="saida-canal" role="group" aria-label="${escT(tr("simu.saida_canal"))}"><span>${escT(tr("simu.saida_canal"))}</span>${cs.map((c, i) =>
    `<button type="button" data-k="${i}" data-canal="${escT(c)}" class="${i === k ? "ativo" : ""}" aria-pressed="${i === k}" title="${escT(tr("simu.t_saida_canal", { canal: c, n: i + 1 }))}"><i style="--c:${escT(corSinal(c, e))}"></i>${htmlMat(c)}</button>`).join("")}</div>` : "";
  return `<div class="caixa-scope">${saidas}<div class="cor-canal" data-canal="${escT(canal)}"><span>${escT(tr("simu.cor_canal"))}</span>${amostras.map((c) => `<button class="amostra${ativa(c) ? " ativo" : ""}" data-cor="${c}" style="--c:${c}" title="${c}"></button>`).join("")}
      <input type="color" value="${/^#[0-9a-f]{6}$/i.test(cor) ? cor : "#888888"}" title="${escT(tr("simu.t_outra_cor"))}"><button class="padrao" title="${escT(tr("simu.t_cor_padrao"))}">${escT(tr("simu.cor_padrao"))}</button></div>
    ${circuitoDoLayout() ? `<div class="no-painel" data-canal="${escT(canal)}"><label><span>${escT(tr("simu.secao_scope"))}</span><select id="p-secao"></select></label>
      <div class="np-linha"><span>${escT(tr("simu.paineis_sinal"))}</span><div><div id="p-paineis" title="${escT(tr("simu.t_paineis"))}"></div>
        <div class="np-acoes"><button type="button" id="p-painel-novo">${escT(tr("simu.op_novo_painel"))}</button><button type="button" id="p-painel-apaga" class="p-painel-apaga" title="${escT(tr("simu.t_apagar_paineis"))}" aria-label="${escT(tr("simu.t_apagar_paineis"))}">✕</button></div>
        <div id="p-tambem" class="np-tambem" hidden></div></div></div></div>` : ""}</div>`;
}
// liga a caixa do scope no painel (a cor do canal, a seção e os painéis; num bloco de várias saídas, a escolha da saída)
function ligaCaixaScope(P, e) {
  const caixa = P.querySelector(".caixa-scope"); if (!caixa) return;
  caixa.querySelectorAll(".saida-canal [data-k]").forEach((b) => { b.onclick = () => {   // outra saída: a caixa se refaz para ela
    saidaNoPainel = { nome: e.nome, k: +b.dataset.k };                     // (simulando, o painel inteiro fica travado: nem chega aqui)
    caixa.outerHTML = caixaScope(e); ligaCaixaScope(P, e);
  }; });
  const cc = caixa.querySelector(".cor-canal");
  if (cc) {                                              // a cor do canal: guardada ao lado do circuito (<nome>.cores.json) e no meta da rodada
    const muda = async (cor) => { try { const j = await api("editor/cor", { canal: cc.dataset.canal, cor }); novoEstado(j); corNoScope(cc.dataset.canal, cor);
      msg(tr(cor ? "simu.d_cor" : "simu.d_cor_padrao", { canal: cc.dataset.canal, cor }), "ok"); } catch (er) { msg(er.message, "erro"); } };
    cc.querySelectorAll("[data-cor]").forEach((b) => { b.onclick = () => muda(b.dataset.cor); });
    cc.querySelector("input[type=color]").onchange = (ev) => muda(ev.target.value);
    cc.querySelector(".padrao").onclick = () => muda("");
  }
  const np = caixa.querySelector(".no-painel");
  if (np) ligaNoPainel(np);
}
// a etiqueta do scope (ao lado do medidor, ou na saída de um bloco): o nome do sinal no /maisim/scope, com a borda na cor do
// canal. destino: "ambos" e "scope" — cheia (gravada na rodada); "controle" — tracejada, com "m" no lugar da onda (só no
// m[...] do controle, não gravada); "fora" — apagada e tracejada (o sinal existe no circuito, mas não vira coluna nem m[...]).
// larg: a largura máxima (o nome longo é cortado com "…", como os outros rótulos; a dica tem o nome inteiro); fim: x é a
// ponta direita da etiqueta (a saída de um bloco espelhado, à esquerda dele)
function tagScope(g, x, y, canal, cor, destino = "ambos", { larg = Infinity, fim = false } = {}) {
  const fora = destino === "fora", soCtl = destino === "controle";
  const gg = no("g", Object.assign({ class: "tag-scope" + (fora ? " fora" : soCtl ? " so-controle" : destino === "scope" ? " so-scope" : ""),
    transform: `translate(${x * G},${y * G})` }, fora ? { opacity: 0.4 } : soCtl ? { opacity: 0.8 } : {}), g);
  no("title", {}, gg).textContent = tr(`simu.t_tag_${destino}`, { canal });
  const r = no("rect", Object.assign({ x: 0, y: -0.36 * G, width: 0, height: 0.72 * G, rx: 0.36 * G, fill: COR.cartao, stroke: cor, "stroke-width": 1.8 }, fora || soCtl ? { "stroke-dasharray": "3 2" } : {}), gg);
  if (soCtl) texto(gg, 0.47, 0.02, "m", { "text-anchor": "middle", fill: cor, "font-size": 0.46 * G, "font-weight": 700, "dominant-baseline": "middle" });
  else no("path", { d: `M${0.2 * G} ${0.05 * G}l${0.12 * G} ${-0.2 * G}l${0.14 * G} ${0.3 * G}l${0.14 * G} ${-0.24 * G}`, stroke: cor, "stroke-width": 1.4, fill: "none" }, gg);
  const t = textoMat(gg, 0.78, 0.02, canal, { fill: COR.texto, "font-size": 0.46 * G, "font-weight": 600, "dominant-baseline": "middle" });
  let w = 0.95 + 0.33 * largMat(canal);
  if (w > larg) { cortaAte(t, larg - 0.95); w = t.isConnected ? Math.min(w, 0.98 + t.getComputedTextLength() / G) : 0.78; }
  r.setAttribute("width", w * G);
  if (fim) gg.setAttribute("transform", `translate(${(x - w) * G},${y * G})`);
}
// o conector de rótulo, como o "label" do PSIM (Marcelo, 26/10): numa ponta solta com nome (a de uma conexão, ou um borne
// sem conexão), uma bandeirinha com o nome dentro, a base encostada na ponta e a seta para fora. lado: para onde ela aponta
// (d, e, c, b: direita, esquerda, cima, baixo). Em pé (c, b), o nome continua deitado, para ler sem virar a cabeça, e a
// bandeirinha vira uma casinha com a ponta para cima ou para baixo. A borda na cor do domínio (a da conexão), o fundo do
// cartão; a cor também em "color", para o brilho do realce. at: o que identifica a ponta (data-k: a conexão; data-i: o
// componente). Devolve a caixa ocupada [x0, x1, y0, y1], em quadrados da grade
function conector(g, x, y, nome, lado, dom, dica, at = {}) {
  const cor = corFio(dom), H = 0.3, A = 0.28, PAD = 0.2;   // 0,6 de altura: abaixo da etiqueta do scope de uma saída (y − 0,62)
  const gg = no("g", Object.assign({ class: "conector-rot", "data-rot": nome, "data-dom": dom, "data-p": `${x},${y}`, tabindex: 0, "aria-label": dica,
    style: `color:${cor}`, transform: `translate(${x * G},${y * G})` }, at), g);
  // a dica no atributo title: a caixinha do MaiSim (maisim-dica.js) a mostra; um <title> dentro do SVG daria a do navegador
  gg.setAttribute("title", dica);
  const pol = no("polygon", { fill: COR.cartao, stroke: cor, "stroke-width": 1.6, "stroke-linejoin": "round" }, gg);
  const t = textoMat(gg, 0, 0, nome, { fill: COR.texto, "font-size": 0.46 * G, "font-weight": 600, "text-anchor": "middle", "dominant-baseline": "middle" });
  const w = (t.getComputedTextLength() / G || 0.33 * largMat(nome)) + 2 * PAD;   // medido (fora da tela, 0: a conta do tagScope)
  const s = lado === "e" || lado === "c" ? -1 : 1;
  const pts = lado === "d" || lado === "e" ? [[0, -H], [s * w, -H], [s * (w + A), 0], [s * w, H], [0, H]]
    : [[-w / 2, 0], [w / 2, 0], [w / 2, s * 2 * H], [0, s * (2 * H + A)], [-w / 2, s * 2 * H]];
  pol.setAttribute("points", pts.map(([a, b]) => `${a * G},${b * G}`).join(" "));
  const [cx, cy] = lado === "d" || lado === "e" ? [s * w / 2, 0] : [0, s * H];
  t.setAttribute("x", cx * G); t.setAttribute("y", (cy + 0.02) * G);
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return [x + Math.min(...xs), x + Math.max(...xs), y + Math.min(...ys), y + Math.max(...ys)];
}
// para onde segue a ponta de uma conexão (fim: a última; senão, a primeira): o lado do passo que chega nela
function ladoPonta(pts, fim) {
  const lst = fim ? pts.slice().reverse() : pts, p = lst[0], q = lst.find((r) => r[0] !== p[0] || r[1] !== p[1]);
  if (!q) return "d";
  const dx = p[0] - q[0], dy = p[1] - q[1];
  return Math.abs(dx) >= Math.abs(dy) ? (dx < 0 ? "e" : "d") : (dy < 0 ? "c" : "b");
}
// de que lado de um componente fica o borne: o do eixo mais longe do centro (o de dois pinos, pelo outro borne)
function ladoBorne(e, t) {
  const o = e.terminais.length === 2 ? e.terminais.find((u) => u !== t) : e, dx = t.x - o.x, dy = t.y - o.y;
  return Math.abs(dx) >= Math.abs(dy) ? (dx < 0 ? "e" : "d") : (dy < 0 ? "c" : "b");
}
// a dica de um conector: o que mais tem este nome na folha (os componentes com um borne nele, pelo rótulo do borne ou por
// uma conexão com o nome, e quantos outros conectores)
function dicaConector(f, nome, dom, nConectores) {
  const pts = new Set(f.fios.filter((w) => w.rotulo === nome && w.dom === dom).flatMap((w) => w.pts.map((p) => p.join(","))));
  const comps = [...new Set(f.elementos.filter((e) => e.tipo !== "SCOPE" && (e.terminais || []).some((t) => domTerm(e, t) === dom
    && (t.rotulo === nome || pts.has(`${t.x},${t.y}`)))).map((e) => e.nome))];
  const lista = comps.slice(0, 6).join(", ") + (comps.length > 6 ? " " + tr("simu.ren_mais", { n: comps.length - 6 }) : "");
  return [comps.length ? tr("simu.t_conector", { nome, lista }) : tr("simu.t_conector_so", { nome }),
    nConectores > 1 ? tr("simu.t_conector_outros", { n: nConectores - 1 }) : "",
    ed.ligado ? tr("simu.t_conector_clique") : ""].filter(Boolean).join("\n");
}
// onde vai o nome (e o valor) de um componente de dois pinos: o deslocamento que o Gecko guarda (dxTxt, dyTxt). O padrão
// dele, (2, 2), dado a todo componente criado, joga o texto para baixo e à direita — num componente deitado cai junto do
// vizinho (o L.1 parecia do R.1). Com o padrão, o MaiSim põe o texto colado no corpo: deitado, em cima e centrado; em pé, à
// direita. Um texto posicionado à mão no Gecko fica onde está.
function txtDe(e) {
  const [dx, dy] = e.txt || [0, 0];
  if (!(dx === 2 && dy === 2)) return { dx, dy, ancora: "start" };
  return e.dir === 502 || e.dir === 504 ? { dx: 0, dy: -1.75, ancora: "middle" } : { dx: 1.1, dy: -0.25, ancora: "start" };
}
// sentido positivo da corrente (convenção do Gecko: do terminal 1, o início/+, para o 2, dentro do componente): a seta fica
// ao lado do corpo, do lado oposto ao nome; é o sinal que o amperímetro mede. A fonte de tensão é gerador: a seta sai pelo +
// (do 2 para o 1), e a rodada troca o sinal da corrente dela (sentido_gerador, no servidor)
function setaCorrente(g, e) {
  const [t1, t2] = e.terminais.map((t) => [t.x, t.y])[e.tipo === "U" ? "reverse" : "slice"](), L = Math.hypot(t2[0] - t1[0], t2[1] - t1[1]) || 1;
  const u = [(t2[0] - t1[0]) / L, (t2[1] - t1[1]) / L], tx = txtDe(e);
  let n = [-u[1], u[0]];
  if (n[0] * (tx.dx || 0) + n[1] * (tx.dy || 0) > 0 || (!tx.dx && !tx.dy && n[0] + n[1] > 0)) n = [-n[0], -n[1]];
  const c = [(t1[0] + t2[0]) / 2 + n[0] * 0.95, (t1[1] + t2[1]) / 2 + n[1] * 0.95];
  const a = [c[0] - u[0] * 0.7, c[1] - u[1] * 0.7], b = [c[0] + u[0] * 0.7, c[1] + u[1] * 0.7];
  const s = 0.28, p1 = [b[0] - u[0] * s + n[0] * s * 0.6, b[1] - u[1] * s + n[1] * s * 0.6], p2 = [b[0] - u[0] * s - n[0] * s * 0.6, b[1] - u[1] * s - n[1] * s * 0.6];
  const at = { class: "seta-i", stroke: COR.seta, "stroke-width": 1.2, fill: "none" };
  no("line", Object.assign({ x1: a[0] * G, y1: a[1] * G, x2: b[0] * G, y2: b[1] * G }, at), g);
  no("polygon", { class: "seta-i", points: [b, p1, p2].map(P).join(" "), fill: COR.seta }, g);
}
// uma peça em curto (os dois terminais no mesmo nó: folhas[f].curtos, do servidor): um contorno tracejado em volta dela, no grupo
// da peça, para andar com ela no arrasto, e sem receber o clique, que é do fio ou da peça debaixo. Devolve onde vai a etiqueta
// "em curto" (escreveCurto): embaixo (deitada, máquina ou bloco) ou em cima (de pé: ao lado ficam o nome, o valor e a corrente)
function marcaCurto(g, e, c) {
  const [a, b] = c.bornes, pe = a[0] === b[0] && !e.tamanho, meia = e.grandezas ? 1.25 : 0.75, gg = no("g", { class: "em-curto", "data-nome": e.nome, "pointer-events": "none" }, g);
  let x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
  if (e.tamanho) { x0 = Math.min(x0, e.x - 0.5); x1 = Math.max(x1, e.x + e.tamanho[0] - 0.5); y0 = Math.min(y0, e.y - 0.5); y1 = Math.max(y1, e.y + e.tamanho[1] - 0.5); }
  const dx = pe ? meia : 0.25, dy = pe || e.tamanho ? 0.25 : meia;
  no("rect", { x: (x0 - dx) * G, y: (y0 - dy) * G, width: (x1 - x0 + 2 * dx) * G, height: (y1 - y0 + 2 * dy) * G, rx: 0.3 * G, fill: "none", stroke: COR.erro, "stroke-width": 1.8, "stroke-dasharray": "5 3" }, gg);
  return { gg, x: (x0 + x1) / 2, y: pe ? y0 - 0.65 : (e.grandezas ? Math.max(y1 + dy, e.y + 2.5) : y1 + dy) + 0.7, sobe: pe };
}
// a etiqueta, depois das bandeirinhas e das marcas dos voltímetros (caixas: [x0, x1, y0, y1] de cada uma): afasta-se até ficar livre
function escreveCurto({ gg, x, y, sobe }, caixas) {
  const txt = tr("simu.em_curto"), m = txt.length * 0.18;
  for (let n = 0; n < 20; n++) {
    const bate = caixas.find(([a0, a1, b0, b1]) => x - m < a1 && a0 < x + m && y - 0.3 < b1 && b0 < y + 0.3);
    if (!bate) break;
    y = sobe ? bate[2] - 0.35 : bate[3] + 0.35;
  }
  texto(gg, x, y, txt, { fill: COR.erro, "font-size": 0.55 * G, "font-weight": 700, "text-anchor": "middle", stroke: "var(--cartao)", "stroke-width": 3, "paint-order": "stroke" });
}
const curtoDe = (e) => (dados.folhas[folhaAtual].curtos || {})[e.nome];
const textoCurto = (c) => tr(c.causa === "nome" ? "simu.curto_nome" : c.corta ? "simu.curto_fio" : "simu.curto_volta", { no: c.no });
function doisPinos(g, e) {
  const [t1, t2] = e.terminais.map((t) => [t.x, t.y]);
  const u = [(t2[0] - t1[0]) / 4, (t2[1] - t1[1]) / 4], n = [-u[1], u[0]], c = [(t1[0] + t2[0]) / 2, (t1[1] + t2[1]) / 2];
  const a = soma(c, u, -1), b = soma(c, u, 1), linha = (p, q, at = {}) => no("line", Object.assign({ x1: p[0] * G, y1: p[1] * G, x2: q[0] * G, y2: q[1] * G }, at), g);
  const th = e.dom === "THERM", cl = th ? COR.th : COR.lk;            // a rede térmica: o símbolo elétrico equivalente, em laranja
  const corpo = { class: "corpo", stroke: cl, "stroke-width": 1.6, fill: "none" };
  const poli = (pts, at = {}) => no("polygon", Object.assign({ points: pts.map(P).join(" ") }, corpo, at), g);
  const forma = th ? FORMA_TERMICA[e.tipo] || e.tipo : e.tipo;
  switch (forma) {
    case "R":
      linha(t1, a, corpo); linha(b, t2, corpo);
      poli([soma(a, n, 0.35), soma(b, n, 0.35), soma(b, n, -0.35), soma(a, n, -0.35)], { fill: th ? COR.thFundo : COR.corpo }); break;
    case "L": {
      linha(t1, a, corpo); linha(b, t2, corpo);
      let d = `M ${P(a)}`; for (let k = 1; k <= 4; k++) d += ` A ${0.25 * G} ${0.25 * G} 0 0 1 ${P(soma(a, u, 0.5 * k))}`;
      no("path", Object.assign({ d }, corpo), g); break;
    }
    case "C": {
      const p1 = soma(c, u, -0.2), p2 = soma(c, u, 0.2);
      linha(t1, p1, corpo); linha(p2, t2, corpo);
      linha(soma(p1, n, 0.6), soma(p1, n, -0.6), Object.assign({}, corpo, { "stroke-width": 2.4 }));
      linha(soma(p2, n, 0.6), soma(p2, n, -0.6), Object.assign({}, corpo, { "stroke-width": 2.4 })); break;
    }
    case "U": case "I": {
      const r = 0.85; linha(t1, soma(c, u, -r), corpo); linha(soma(c, u, r), t2, corpo);
      no("circle", Object.assign({ cx: c[0] * G, cy: c[1] * G, r: r * G }, corpo, { fill: COR.cartao }), g);
      if (forma === "U" && e.par.sourceType === 402) {
        let d = `M ${P(soma(c, n, -0.5))}`; for (let k = 1; k <= 20; k++) { const s = -0.5 + k / 20; d += ` L ${P(soma(soma(c, n, s), u, 0.32 * Math.sin(2 * Math.PI * (s + 0.5))))}`; }
        no("path", Object.assign({ d }, corpo, { "stroke-width": 1.2 }), g);
      } else if (forma === "U") texto(g, c[0], c[1], th ? "T" : "=", { "text-anchor": "middle", fill: cl });   // DT: a temperatura definida
      else {                                     // fonte de corrente: a seta do Gecko, do terminal 1 para o 2 (ela empurra a corrente para fora pelo 2)
        linha(soma(c, u, -0.5), soma(c, u, 0.3), corpo);
        poli([soma(c, u, 0.55), soma(soma(c, u, 0.2), n, 0.24), soma(soma(c, u, 0.2), n, -0.24)], { fill: cl, "stroke-width": 0.8 });
      }
      if (forma === "U") { const mais = soma(soma(c, u, -1.25), n, 0.55); texto(g, mais[0], mais[1], "+", { "text-anchor": "middle", fill: cl, "font-size": 0.8 * G }); }
      break;
    }
    case "D": {
      const p1 = soma(c, u, -0.6), p2 = soma(c, u, 0.6);
      linha(t1, p1, corpo); linha(p2, t2, corpo);
      poli([soma(p1, n, 0.6), soma(p1, n, -0.6), p2], { fill: COR.corpo });
      linha(soma(p2, n, 0.6), soma(p2, n, -0.6), Object.assign({}, corpo, { "stroke-width": 2.2 })); break;
    }
    case "THYR": {                               // o diodo (anodo no 1º terminal, catodo no 2º) com a porta saindo do catodo, do lado n
      const p1 = soma(c, u, -0.6), p2 = soma(c, u, 0.6);
      linha(t1, p1, corpo); linha(p2, t2, corpo);
      poli([soma(p1, n, 0.6), soma(p1, n, -0.6), p2], { fill: COR.corpo });
      linha(soma(p2, n, 0.6), soma(p2, n, -0.6), Object.assign({}, corpo, { "stroke-width": 2.2 }));
      linha(soma(p2, n, 0.25), soma(soma(p2, u, 0.75), n, 0.75), corpo); break;
    }
    case "IGBT": case "MOSFET": {
      // coletor no 1º terminal, emissor no 2º; canal paralelo ao eixo, porta do lado n
      const k1 = soma(soma(c, u, -0.45), n, 0.35), k2 = soma(soma(c, u, 0.45), n, 0.35);
      linha(t1, a, corpo); linha(b, t2, corpo); linha(a, k1, corpo); linha(b, k2, corpo);
      linha(soma(soma(c, u, -0.65), n, 0.35), soma(soma(c, u, 0.65), n, 0.35), Object.assign({}, corpo, { "stroke-width": 2.4 }));
      linha(soma(soma(c, u, -0.5), n, 0.62), soma(soma(c, u, 0.5), n, 0.62), corpo);
      linha(soma(c, n, 0.62), soma(c, n, 1.2), corpo);
      const pe = soma(b, soma(k2, b, -1), 0.35);         // seta no emissor
      poli([b, soma(pe, n, 0.18), soma(pe, n, -0.18)], { fill: COR.lk }); break;
    }
    case "S": {
      linha(t1, a, corpo); linha(b, t2, corpo);
      linha(a, soma(soma(c, u, 0.85), n, 0.75), Object.assign({}, corpo, { "stroke-width": 2 }));
      for (const p of [a, b]) no("circle", { cx: p[0] * G, cy: p[1] * G, r: 0.14 * G, fill: COR.cartao, stroke: COR.lk }, g); break;
    }
    default:
      linha(t1, a, corpo); linha(b, t2, corpo);
      poli([soma(a, n, 0.5), soma(b, n, 0.5), soma(b, n, -0.5), soma(a, n, -0.5)], { fill: COR.cartao });
      texto(g, c[0], c[1], e.tipo, { "text-anchor": "middle", fill: COR.lk, "font-size": 0.5 * G });
  }
}
// as máquinas (aba Motor & EMI; os bornes onde o Gecko os põe, ipes.py MOTORES): o círculo com M e "=" (CC) ou "~" (CA),
// as ligações num quadro local girado com a orientação (a do Gecko é sempre uma rotação: 503 0°, 504 90°, 501 180°, 502
// 270°); no M-DC o campo é a bobina entre os dois bornes de cima. Embaixo, o tipo e o torque de carga (o sinal de controle
// que o dá, como o "Tm >>" do Gecko; sem sinal, em vermelho: a máquina gira em vazio)
// bloco de controle girado (o Gecko do MaiSim gira: patch 0012): o desenho de sempre (deitado, 503) num referencial do bloco,
// girado em volta de (x, y) — 504 a 90°, 501 a 180°, 502 a 270°, como o ponto_gecko do ipes.py —, com os textos em pé
const GIRO_CT = { 504: 90, 501: 180, 502: 270 };
function giraPonto(e, x, y, ang) {
  const dx = x - e.x, dy = y - e.y, [rx, ry] = ang === 90 ? [-dy, dx] : ang === 180 ? [-dx, -dy] : ang === 270 ? [dy, -dx] : [dx, dy];
  return [e.x + rx, e.y + ry];
}
function desenhaBlocoGirado(e, g, giro) {
  const loc = e.terminais.map((t) => { const [x, y] = giraPonto(e, t.x, t.y, 360 - giro); return { x, y, lado: t.lado }; });   // como se deitado
  const ys = [e.y, ...loc.map((t) => t.y)], topo = Math.min(...ys) - 0.5, h = Math.max(...ys) - Math.min(...ys) + 1;
  const cantos = [[e.x - 1, topo], [e.x + 1, topo + h]].map(([x, y]) => giraPonto(e, x, y, giro));
  const x0 = Math.min(cantos[0][0], cantos[1][0]), x1 = Math.max(cantos[0][0], cantos[1][0]), y0 = Math.min(cantos[0][1], cantos[1][1]), y1 = Math.max(cantos[0][1], cantos[1][1]);
  no("rect", { class: "corpo", x: x0 * G, y: y0 * G, width: (x1 - x0) * G, height: (y1 - y0) * G, fill: COR.ctFundo, stroke: COR.ct, "stroke-width": 1.4, rx: 2 }, g);
  const [sx, sy] = giraPonto(e, e.x, topo + h / 2, giro);
  texto(g, sx, sy, ehTag(e) ? "tag" : SIMBOLO[e.tipo] || e.tipo, { class: "simbolo", "text-anchor": "middle", fill: COR.ct, "font-size": (ehTag(e) ? 0.55 : 0.6) * G, "font-weight": 700 });
  for (const t of loc) {                                            // as pernas, do borne até a borda da caixa
    const borda = t.lado === "e" ? e.x - 1 : e.x + 1; if (t.x === borda) continue;
    const [ax, ay] = giraPonto(e, t.x, t.y, giro), [bx, by] = giraPonto(e, borda, t.y, giro);
    no("line", { x1: ax * G, y1: ay * G, x2: bx * G, y2: by * G, stroke: COR.ct, "stroke-width": 1.4 }, g);
  }
  // com as entradas externas (SIGNAL, LIMIT, HYS): o que cada uma dá, por dentro, junto do borne (Codex, #215: sem isso,
  // girado, dava para ligar a amplitude no borne da frequência)
  const ext = bornesExternos(e), pars = ext && EXTERNA[e.tipo].pars;
  if (ext) ext.forEach((t, k) => { const [lx, ly] = giraPonto(e, t.x, t.y, 360 - giro), esq = lx < e.x;
    const [px, py] = giraPonto(e, lx + (esq ? 0.42 : -0.42), ly, giro);
    texto(g, px, py, pars[k].simb, { class: "pino-ext", "text-anchor": "middle", fill: COR.ct, "font-size": 0.38 * G, "font-family": MAT,
      "font-style": pars[k].simb.length === 1 ? "italic" : "normal" }); });
  const pn = !ext && PINOS[e.tipo];                                 // os nomes das entradas e saídas, por dentro, junto do borne
  if (pn) for (const lado of ["e", "s"]) { const ts = loc.filter((t) => t.lado === lado);
    (pn[lado] || []).forEach((nm, k) => { const t = ts[k]; if (!t) return; const borda = lado === "e" ? e.x - 1 : e.x + 1;
      const [px, py] = giraPonto(e, borda + (lado === "e" ? 0.35 : -0.35), t.y, giro);
      texto(g, px, py, nm, { class: "pino", "text-anchor": "middle", fill: COR.ct, "font-size": 0.38 * G, "font-family": MAT }); }); }
  return { cima: y0, baixo: y1, direita: x1, meio: (y0 + y1) / 2, emPe: giro === 90 || giro === 270 };
}
const ANG_DIR = { 503: 0, 504: 90, 501: 180, 502: 270 };
// os rótulos de sinal de controle de uma folha: as saídas dos blocos de controle e os fios de controle com rótulo
const rotulosCtl = (fl) => [...new Set(fl.elementos.filter((x) => x.dom === "CONTROL").flatMap((x) => x.saidas || []).concat(
  fl.fios.filter((w) => w.dom === "CONTROL").map((w) => w.rotulo)).filter(Boolean))].sort();
function desenhaMaquina(g, e) {
  const a = ANG_DIR[e.dir] || 0, cl = COR.lk, at = { class: "corpo", stroke: cl, "stroke-width": 1.4, fill: "none" };
  no("rect", { x: (e.x - 2.2) * G, y: (e.y - 2.4) * G, width: 4.4 * G, height: 4.8 * G, fill: "transparent" }, g);   // a área de clique
  const r = no("g", { transform: `rotate(${a} ${e.x * G} ${e.y * G})` }, g);
  const L = (pts, o = {}) => no("polyline", Object.assign({ points: pts.map(([x, y]) => `${(e.x + x) * G},${(e.y + y) * G}`).join(" ") }, at, o), r);
  const local = (t) => { const dx = t.x - e.x, dy = t.y - e.y;           // a rotação de volta: o borne no quadro de 503
    return a === 90 ? [dy, -dx] : a === 180 ? [-dx, -dy] : a === 270 ? [-dy, dx] : [dx, dy]; };
  const campo = e.id_gecko === "M-DC" ? [e.terminais[1], e.terminais[3]].filter(Boolean) : [];
  for (const t of e.terminais) {
    const [lx, ly] = local(t), sx = Math.sign(lx) || -1;
    if (campo.includes(t)) L([[lx, ly], [-1.45, ly]]);                  // o campo: até a bobina
    else if (ly === 0) L([[lx, 0], [sx, 0]]);
    else L([[lx, ly], [sx, ly], [0, 0]]);                               // as fases de fora do eixo: para o centro (o círculo cobre)
  }
  if (campo.length) no("rect", { class: "corpo", x: (e.x - 1.45) * G, y: (e.y - 2.15) * G, width: 0.5 * G, height: 1.3 * G, fill: cl, stroke: cl, "stroke-width": 1 }, r);
  no("circle", { class: "corpo", cx: e.x * G, cy: e.y * G, r: G, fill: COR.cartao, stroke: cl, "stroke-width": 1.6 }, g);
  texto(g, e.x, e.y - 0.15, "M", { class: "simbolo", "text-anchor": "middle", fill: cl, "font-size": 0.75 * G, "font-weight": 700 });
  texto(g, e.x, e.y + 0.5, /DC$/.test(e.id_gecko || "") ? "=" : "~", { "text-anchor": "middle", fill: cl, "font-size": 0.55 * G, "font-weight": 700 });
  texto(g, e.x + 1.15, e.y - 1.3, e.nome, { fill: COR.nome, "font-size": 0.6 * G });
  texto(g, e.x, e.y + 1.75, e.id_gecko || e.tipo, { "text-anchor": "middle", fill: COR.par, "font-size": 0.5 * G });
  // o sinal da carga sumiu da folha (o rótulo trocado ou apagado): a máquina giraria sem carga, então avisa em vermelho
  const falta = e.mede[0] && !rotulosCtl(dados.folhas[folhaAtual]).includes(e.mede[0]);
  texto(g, e.x, e.y + 2.4, e.mede[0] ? `${tr("simu.carga_curta")} ← ${e.mede[0]}${falta ? " " + tr("simu.carga_falta") : ""}` : tr("simu.sem_carga"),
    { class: "maq-carga", "text-anchor": "middle", fill: e.mede[0] && !falta ? COR.ct : COR.erro, "font-size": 0.45 * G });
}
// o transformador ideal (LK_TRANS; os 4 bornes da geometria do Gecko, ipes.py TRAFOS): o primário à esquerda e o secundário à
// direita, duas bobinas e o núcleo entre elas, os pontos da polaridade (no Gecko, "reversed" = 1 inverte o secundário) e a
// relação de espiras n1:n2 embaixo. Desenhado no quadro de 503 e girado com a orientação, como as máquinas
const ehTrafo = (e) => e.dom === "LK" && e.id_gecko === "Trans" && (e.terminais || []).length === 4;
function desenhaTrafo(g, e) {
  const a = ANG_DIR[e.dir] || 0, cl = COR.lk, at = { class: "corpo", stroke: cl, "stroke-width": 1.4, fill: "none" };
  no("rect", { x: (e.x - 1.4) * G, y: (e.y - 2.4) * G, width: 2.8 * G, height: 4.8 * G, fill: "transparent" }, g);   // a área de clique
  const r = no("g", { transform: `rotate(${a} ${e.x * G} ${e.y * G})` }, g);
  const P = ([x, y]) => `${(e.x + x) * G},${(e.y + y) * G}`;
  const L = (pts, o = {}) => no("polyline", Object.assign({ points: pts.map(P).join(" ") }, at, o), r);
  const bobina = (x, lado) => {                          // 4 voltas de -1,2 a 1,2, abertas para o núcleo (lado: +1 para a direita)
    let d = `M ${P([x, -1.2])}`; for (let k = 1; k <= 4; k++) d += ` A ${0.3 * G} ${0.3 * G} 0 0 ${lado > 0 ? 1 : 0} ${P([x, -1.2 + 0.6 * k])}`;
    no("path", Object.assign({ d }, at), r);
  };
  for (const s of [-1, 1]) {                            // os fios dos bornes até as bobinas (primário em -1, secundário em +1)
    L([[s, -2], [s * 0.62, -2], [s * 0.62, -1.2]]); L([[s, 2], [s * 0.62, 2], [s * 0.62, 1.2]]);
    bobina(s * 0.62, -s);
    L([[s * 0.13, -1.35], [s * 0.13, 1.35]], { "stroke-width": 1.2 });   // o núcleo
  }
  const inv = Number(e.par.reversed) === 1;              // a polaridade: o ponto do secundário embaixo quando invertido
  for (const [x, y] of [[-1.0, -1.25], [1.0, inv ? 1.25 : -1.25]]) no("circle", { cx: (e.x + x) * G, cy: (e.y + y) * G, r: 0.12 * G, fill: cl }, r);
  texto(g, e.x, e.y - 2.6, e.nome, { "text-anchor": "middle", fill: COR.nome, "font-size": 0.6 * G });   // acima, longe dos fios dos bornes
  const n1 = e.par.windings1, n2 = e.par.windings2;
  if (n1 != null && n2 != null) texto(g, e.x, e.y + 3.0, `${numCurto(n1)}:${numCurto(n2)}`, { "text-anchor": "middle", fill: COR.par, "font-size": 0.55 * G });
}
function valorPrincipal(e) {
  const p = e.par, v = (k) => (p[k + "_var"] ? `${p[k + "_var"]}= ` : "") + si(p[k], UNID[k]);
  if (e.dom === "THERM") {                             // K/W, J/K, °C e W sem prefixo (0,5 K/W, não 500 mK/W)
    const [k, u] = UNID_TERMICA[e.tipo] || []; if (!k || p[k] == null) return "";
    return (p[k + "_var"] ? `${p[k + "_var"]}= ` : "") + `${+Number(p[k]).toPrecision(3)} ${u}`;
  }
  if (e.tipo === "R") return v("resistance");
  if (e.tipo === "L") return v("inductance");
  if (e.tipo === "C") return v("capacitance");
  if ((e.tipo === "U" || e.tipo === "I") && p.sourceType === 400) return `← ${e.mede[0] || tr("simu.sem_sinal")}`;
  if (e.tipo === "U") return p.sourceType === 402 ? `${v("amplitude")} · ${si(p.frequency, "Hz")}` : si(p.dcValue, "V");
  if (e.dom === "CONTROL") return valorControle(e);
  return "";
}
// um número curto, sem unidade (o ganho, os limites): 4 algarismos; muito grande ou muito pequeno, em notação científica
const numCurto = (v) => { if (v == null || !isFinite(v)) return "–"; const a = Math.abs(v);
  return a && (a >= 1e5 || a < 1e-3) ? v.toExponential(2).replace(/\.?0+e/, "e").replace("e+", "e") : String(+v.toPrecision(4)); };
// o valor principal de um bloco de controle, embaixo dele (Marcelo, 25/10: "usual, sem Python"; como o R, o L e o C): com uma
// variável global, o nome dela ($Kp); com as entradas externas, nada (o valor vem de fora). A TF fica com a frente dela
function valorControle(e) {
  if (ehTag(e) || MEDIDOR.has(e.tipo)) return "";
  const p = e.par, tem = (...ks) => ks.every((k) => p[k] != null), n = (k) => p[k + "_var"] || numCurto(p[k]), u = (k, un) => p[k + "_var"] || si(p[k], un);
  const ext = !!bornesExternos(e);
  switch (e.tipo) {
    case "GAIN": return tem("k") ? `k=${n("k")}` : "";
    case "PI": return tem("r0", "a1") ? `Kp=${n("r0")} · Ki=${n("a1")}` : "";
    case "PT1": case "PT2": return tem("T") ? `T=${u("T", "s")}` + (tem("a1") && (p.a1 !== 1 || p.a1_var) ? ` · K=${n("a1")}` : "") : "";
    case "INT": return tem("a1") ? `k=${n("a1")}` + (tem("min", "max") && Math.max(Math.abs(p.min), Math.abs(p.max)) < 1e6 ? ` · ${n("min")}…${n("max")}` : "") : "";
    case "PD": return tem("a1") ? `k=${n("a1")}` : "";
    case "HYS": return tem("h") && !ext ? `h=${n("h")}` : "";
    case "LIMIT": return tem("minLimit", "maxLimit") && !ext ? `${n("minLimit")}…${n("maxLimit")}` : "";
    case "DELAY": return tem("tDelay") ? `Δt=${u("tDelay", "s")}` : "";
    case "SDFT": return tem("freq_1", "windowSpan") ? `${u("freq_1", "Hz")} · T=${u("windowSpan", "s")}` : "";
    case "CONST": return tem("constantValue") ? n("constantValue") : "";
    case "SIGNAL": return tem("amplitudeAC", "frequenz") && !ext && p.typQuelle !== 405 ? `Â=${n("amplitudeAC")} · ${u("frequenz", "Hz")}` : "";   // i18n-ok (símbolo)
    case "THYRISTOR_CONTROL": return tem("phaseShift") ? `α=${n("phaseShift")}°` : "";
    default: return "";
  }
}
// o símbolo cabe na caixa (Marcelo, 25/10: o COUNTER e o THYRISTOR_CONTROL vazavam): sem encostar nos nomes dos bornes da mesma
// faixa, centrado no espaço livre entre eles, com a fonte diminuindo até caber. Se não cabe inteiro no meio, tenta entre duas
// linhas de bornes (o dq→abc, com nomes dos dois lados) e fica onde a fonte sai maior (no mínimo 0,28 do quadrado; ainda
// grande, cortado com …). A faixa do símbolo é 70 % da altura da caixa do texto (a tinta; cheia: a caixa inteira, como nas
// entradas externas do LIMIT, HYS e SIGNAL). Medidas do desenho (getBBox): só com a folha na página
function ajustaSimbolo(t, e, topo, h, pinos, cheia) {
  if (!t.isConnected) return;
  // a largura pela caixa do texto (o ⁻¹ passa do avanço medido), com 5 % de folga (a fonte não encolhe em proporção exata)
  const b0 = t.getBBox(), fs0 = +t.getAttribute("font-size"), w0 = (b0.width || 1) / 0.95, a0 = b0.height || fs0, rs = pinos.map((q) => q.getBBox())
    .concat(e.terminais.map((u) => ({ x: (u.x - 0.22) * G, y: (u.y - 0.22) * G, width: 0.44 * G, height: 0.44 * G })));   // e os bornes na borda (a saída em x + 1)
  const cima = (topo + 0.06) * G, baixo = (topo + h - 0.06) * G, dy = b0.y + b0.height / 2 - +t.getAttribute("y");   // o meio da tinta fica um pouco acima do y
  const livre = (yc, fs) => {                          // o espaço livre (x0, x1) na faixa do símbolo em yc com a fonte fs
    const meia = a0 * (cheia ? 0.5 : 0.35) * fs / fs0, ym = yc + dy * fs / fs0; let x0 = (e.x - 1 + 0.12) * G, x1 = (e.x + 1 - 0.12) * G;
    for (const r of rs) if (r.y < ym + meia && r.y + r.height > ym - meia) {
      if (r.x + r.width / 2 < e.x * G) x0 = Math.max(x0, r.x + r.width + 0.08 * G); else x1 = Math.min(x1, r.x - 0.08 * G); }
    return [x0, x1, meia, ym];
  };
  const cabe = (yc, fs) => { const [x0, x1, meia, ym] = livre(yc, fs); return w0 * fs / fs0 <= x1 - x0 && ym - meia >= cima && ym + meia <= baixo; };
  const tenta = (yc) => {                               // a maior fonte que cabe em yc (quanto menor a fonte, menor a faixa: busca binária)
    let a = 0, b = fs0;
    if (cabe(yc, fs0)) a = fs0; else for (let k = 0; k < 14; k++) { const c = (a + b) / 2; if (cabe(yc, c)) a = c; else b = c; }
    const [x0, x1] = livre(yc, a || 0.28 * G); return { yc, fs: a, x0, x1 };
  };
  let m = tenta(+t.getAttribute("y"));
  if (m.fs < fs0 * 0.99) for (let y = topo + 1; y < topo + h - 0.5; y += 1) { const c = tenta(y * G); if (c.fs > m.fs + 0.02 * G) m = c; }
  t.setAttribute("font-size", Math.max(0.28 * G, m.fs)); t.setAttribute("x", (m.x0 + m.x1) / 2); t.setAttribute("y", m.yc);
  if (t.getBBox().width > m.x1 - m.x0 + 0.02 * G) cortaAte(t, (m.x1 - m.x0) / G);
}
// as fontes da página chegam depois do 1º desenho (a do LaTeX, nos nomes dos bornes): as medidas do ajustaSimbolo mudam, então
// redesenha quando elas terminam de carregar
if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener("loadingdone", () => { if (dados && !VISTA_CODIGO) desenha(); });

// ---------------------------------------------------------------- folha
function desenha() {
  sincronizaCores();                                   // as cores escolhidas deste circuito também no scope (ao abrir)
  document.body.classList.toggle("sem-circuito", !!(dados && dados.fechado));
  const svg = $("svg"); svg.innerHTML = ""; rotulosFeitos = new Set();
  const f = dados.folhas[folhaAtual];
  no("defs", {}, svg).innerHTML = `<pattern id="grade" width="${G}" height="${G}" patternUnits="userSpaceOnUse"><circle cx="0" cy="0" r="0.9" fill="${COR.grade}"/></pattern>`;
  const [x0, y0, x1, y1] = f.limites;
  no("rect", { x: (x0 - 40) * G, y: (y0 - 40) * G, width: (x1 - x0 + 80) * G, height: (y1 - y0 + 80) * G, fill: "url(#grade)" }, svg);
  if (f.tamanho) no("rect", { class: "borda-sm", x: 0, y: 0, width: (f.tamanho[0] - 1) * G, height: (f.tamanho[1] - 1) * G, fill: "none", stroke: COR.bordaSM, "stroke-width": 1.2, "stroke-dasharray": "8 5", rx: 4 }, svg);
  const camFios = no("g", {}, svg), camEl = no("g", {}, svg), camRot = no("g", {}, svg);
  const clicaveis = ed.ligado;
  const medidos = medicoes(f), nosMarcados = new Set();
  // pontas escolhidas (pedido de Marcelo): a marca do voltímetro vai no terminal do componente escolhido, como a ponteira de
  // verdade; sem escolha, no primeiro ponto do nó (abaixo)
  const marcas = [];                                   // [x, y, [canal, sinal, medidor]]: desenhadas no fim, sem uma cobrir a outra
  if (mostrar.medicoes) for (const e of f.elementos) if (e.tipo === "VOLT") {
    const canal = canalScope(e), pp = (dados.pontas && dados.pontas[canal]) || {}, comps = (dados.nos_medidos && dados.nos_medidos[folhaAtual]) || {};
    e.mede.slice(0, 2).forEach((no_, k) => {
      const t = no_ && pp[k ? "-" : "+"] && (comps[no_] || []).find((c) => c.nome === pp[k ? "-" : "+"]); if (!t) return;
      // a marca fica do lado de fora do componente: acima do terminal de cima, abaixo do de baixo, ao lado se ele está deitado
      const dx = t.x - (t.cx ?? t.x), dy = t.y - (t.cy ?? t.y - 1);
      const [mx, my] = Math.abs(dy) >= Math.abs(dx) ? [t.x, dy > 0 ? t.y + 1.2 : t.y - 0.5] : [dx > 0 ? t.x + 0.45 : t.x - 1.45, t.y + 0.35];
      marcas.push([mx, my, [canal, k ? "−" : "+", e.nome]]);
      const pv = medidos.V.get(no_); if (pv && pv[0] === canal) nosMarcados.add(no_);   // o automático deste nó era este medidor
    });
  }
  const ptsFio = new Set(f.fios.flatMap((w) => w.pts.map((p) => p.join(","))));   // borne ligado: conexão, rótulo ou outro terminal no mesmo ponto
  const ptsTerm = new Map(); for (const e of f.elementos) for (const t of e.terminais || []) { const k = `${t.x},${t.y}`; ptsTerm.set(k, (ptsTerm.get(k) || 0) + 1); }
  // os conectores de rótulo (ver conector()): uma ponta de conexão é solta quando não cai num borne e nenhuma outra conexão
  // passa por ela (como o pts_fio do ipes.py: cada conexão conta uma vez em cada ponto seu); com nome, ganha a bandeirinha.
  // Um borne com nome e sem conexão nem outro borne no ponto também. Desenhados depois dos componentes, com as marcas dos
  // voltímetros, que descem para não cobrir uma bandeirinha. comBandeira: as redes de conexões (ligadas ponta a ponta) que
  // têm uma bandeirinha, com o nome: nelas o nome não se repete em texto — nem nas outras conexões, nem nos bornes (Marcelo,
  // 28/10: o nó do meio da perna com a bandeirinha ao lado, sem o "a" em cada pedaço de fio)
  const nFios = new Map(); for (const w of f.fios) for (const q of new Set(w.pts.map((p) => p.join(",")))) nFios.set(q, (nFios.get(q) || 0) + 1);
  const solta = (p) => { const q = p.join(","); return !ptsTerm.has(q) && nFios.get(q) === 1; };
  const pai = new Map(), raiz = (q) => { let r = q; while (pai.has(r) && pai.get(r) !== r) r = pai.get(r); return r; };   // a rede de cada ponto
  // (por domínio, como o juncoes(): uma conexão de controle no mesmo ponto de uma do circuito é outra rede)
  for (const w of f.fios) { const qs = w.pts.map((p) => `${w.dom}@${p.join(",")}`); qs.forEach((q) => { if (!pai.has(q)) pai.set(q, q); }); qs.forEach((q) => pai.set(raiz(q), raiz(qs[0]))); }
  const comBandeira = new Set(f.fios.filter((w) => mostrar.rotulos && w.rotulo && (w.dom !== "CONTROL" || mostrar.controle)
    && [w.pts[0], w.pts[w.pts.length - 1]].some(solta)).map((w) => `${raiz(`${w.dom}@${w.pts[0].join(",")}`)}|${w.rotulo}`));
  const naBandeira = (dom, q, nome) => comBandeira.has(`${raiz(`${dom}@${q}`)}|${nome}`);
  const bandeiras = [];
  const rotBorne = (e, i, t, nome, x, y, at, lado) => {   // o nome de um borne: bandeirinha (solto), nada (já na bandeirinha) ou texto
    const q = `${t.x},${t.y}`;
    if (!ptsFio.has(q) && ptsTerm.get(q) < 2) bandeiras.push({ x: t.x, y: t.y, nome, lado, dom: domTerm(e, t), at: { "data-i": i } });
    else if (!naBandeira(domTerm(e, t), q, nome)) rotulo(camRot, x, y, nome, at);
  };
  // os pinos dos CIs do MaiSim: o rótulo de um fio vai para a outra ponta (junto do pino fica o número dele)
  const pinoCI = new Set(f.elementos.filter((x) => x.ci).flatMap((x) => (x.terminais || []).map((t) => `${t.x},${t.y}`)));
  // o texto de uma conexão começa na 1ª ponta dela; se ali é a saída de um bloco com a etiqueta do scope, a etiqueta já diz o
  // nome (é o mesmo): o texto ficaria em cima dela, repetido (Marcelo, 18/12, no exemplo do TCA785). Só no mesmo domínio: a
  // etiqueta é a do sinal de controle, não a de uma conexão do circuito com o mesmo nome ali (Codex, #440). Os textos esperam os blocos
  const textosFio = [], saidaComTag = new Set(), comTag = (t, dom) => saidaComTag.add(`${t.x},${t.y}|${dom}|${t.rotulo || ""}`);
  f.fios.forEach((w, k) => {
    if (w.dom === "CONTROL" && !mostrar.controle) return;
    const pts = w.pts.map(P).join(" "), sel = ed.fioSel === chaveFio(w) || ed.multiFios.has(chaveFio(w));
    no("polyline", Object.assign({ "data-fio": k, points: pts, fill: "none", stroke: sel ? "#e8a33d" : corFio(w.dom), "stroke-width": sel ? 3 : 1.4, "stroke-linejoin": "round" },
      w.rotulo ? { "data-rot": w.rotulo, "data-dom": w.dom, style: `color:${corFio(w.dom)}` } : {}), camFios);
    if (clicaveis) no("polyline", { class: "fio", "data-k": k, points: pts, fill: "none", stroke: "transparent", "stroke-width": 0.6 * G }, camFios);
    if (mostrar.rotulos && w.rotulo) {
      const pontas = w.pts.length > 1 ? [false, true] : [false], soltas = pontas.filter((fim) => solta(fim ? w.pts[w.pts.length - 1] : w.pts[0]));
      soltas.forEach((fim) => { const p = fim ? w.pts[w.pts.length - 1] : w.pts[0];
        bandeiras.push({ x: p[0], y: p[1], nome: w.rotulo, lado: ladoPonta(w.pts, fim), dom: w.dom, at: { "data-k": k } }); });
      const p0 = pinoCI.has(w.pts[0].join(",")) && w.pts.length > 1 ? w.pts[w.pts.length - 1] : w.pts[0];
      if (!soltas.length && !naBandeira(w.dom, p0.join(","), w.rotulo))                 // ligada dos dois lados (e sem bandeirinha na rede): o texto
        textosFio.push([p0, w.rotulo, w.dom]);                                                 // (depois dos blocos: veja saidaComTag)
    }
    if (mostrar.medicoes && w.rotulo && medidos.V.has(w.rotulo) && !nosMarcados.has(w.rotulo)) { nosMarcados.add(w.rotulo); marcas.push([w.pts[0][0], w.pts[0][1] - 0.5, medidos.V.get(w.rotulo)]); }
  });
  desenhaJuncoes(camFios, f);
  for (const e of f.elementos) for (const t of e.terminais || [])           // nó medido só por rótulo de terminal (sem conexão com o rótulo)
    if (mostrar.medicoes && t.rotulo && (t.dom || e.dom) === "LK" && medidos.V.has(t.rotulo) && !nosMarcados.has(t.rotulo)) { nosMarcados.add(t.rotulo); marcas.push([t.x, t.y - 0.5, medidos.V.get(t.rotulo)]); }
  let n = 0;
  const curtos = f.curtos || {}, etiquetas = [];
  f.elementos.forEach((e, i) => {
    if (e.tipo === "SCOPE") return;                                    // o /maisim/scope faz esse papel
    if (e.dom === "CONTROL" && e.tipo !== "TERM" && !mostrar.controle) return;
    n++;
    const g = no("g", { class: (e.tipo === "SUBCIRCUIT" ? "el sub" : "el") + (ed.sel === e.nome || ed.multi.has(e.nome) ? " sel" : "") + (e.ativo === false ? " desativado" : ""), "data-i": i }, camEl);
    if (e.ativo === false) no("title", {}, g).textContent = tr(e.curto ? "simu.el_curto" : "simu.el_desativado", { nome: e.nome });
    if (curtos[e.nome]) etiquetas.push(marcaCurto(g, e, curtos[e.nome]));
    if (e.dom === "LK" && (e.grandezas || ehTrafo(e))) {
      if (e.grandezas) desenhaMaquina(g, e); else desenhaTrafo(g, e);
      // o rótulo do borne só quando nenhuma conexão chega nele (a da conexão já o mostra; ligado só pelo nome, como no Gecko)
      if (mostrar.rotulos) e.terminais.forEach((t) => { if (!t.rotulo || ptsFio.has(`${t.x},${t.y}`)) return; const esq = t.x < e.x;
        rotBorne(e, i, t, t.rotulo, t.x + (esq ? -0.25 : 0.25), t.y - 0.42, { "text-anchor": esq ? "end" : "start", fill: COR.rot, "font-size": 0.5 * G }, esq ? "e" : "d"); });
    } else if ((e.dom === "LK" || e.dom === "THERM") && e.tipo !== "TERM" && e.terminais.length === 2) {
      const [a, b] = e.terminais;                                       // área de clique ao longo do elemento
      no("rect", { x: (Math.min(a.x, b.x) - 0.7) * G, y: (Math.min(a.y, b.y) - 0.7) * G, width: (Math.abs(a.x - b.x) + 1.4) * G,
        height: (Math.abs(a.y - b.y) + 1.4) * G, fill: "transparent" }, g);
      doisPinos(g, e);
      if (mostrar.corrente && e.dom === "LK" && e.tipo !== "VOLT") setaCorrente(g, e);
      if (mostrar.medicoes && medidos.I.has(e.nome)) marcaMedida(camRot, e, ...medidos.I.get(e.nome));
      const tx = txtDe(e);                                               // o nome junto do corpo (ver txtDe)
      texto(g, e.x + tx.dx, e.y + tx.dy, e.nome, { fill: COR.nome, "font-size": 0.6 * G, "text-anchor": tx.ancora });
      const val = valorPrincipal(e); if (val) texto(g, e.x + tx.dx, e.y + tx.dy + 0.7, val, { fill: COR.par, "font-size": 0.55 * G, "text-anchor": tx.ancora });
      if (mostrar.rotulos) e.terminais.forEach((t, k) => { const r = (k ? e.saidas : e.entradas)[0];
        if (r) rotBorne(e, i, t, r, t.x + 0.25, t.y - 0.45, { fill: COR.rot, "font-size": 0.55 * G }, ladoBorne(e, t)); });
    } else if (e.dom === "THERM" && (e.tipo === "Pv" || e.tipo === "TREF") && e.terminais.length === 1) {
      // um terminal só (o outro lado é o zero térmico, invisível): o Pv, uma fonte de calor com a seta para a saída (à
      // direita), e embaixo a peça que ele aquece ("♨ IGBT.1"; sem ela, em vermelho: a perda não é calculada); o TREF, o
      // terra térmico, abaixo do terminal
      const t = e.terminais[0], cl = COR.th, at = { class: "corpo", stroke: cl, "stroke-width": 1.6, fill: "none" };
      const linha = (x1, y1, x2, y2, o = {}) => no("line", Object.assign({ x1: x1 * G, y1: y1 * G, x2: x2 * G, y2: y2 * G }, at, o), g);
      no("rect", { x: (Math.min(e.x, t.x) - 1) * G, y: (Math.min(e.y, t.y) - 1) * G, width: (Math.abs(e.x - t.x) + 2) * G, height: (Math.abs(e.y - t.y) + 2) * G, fill: "transparent" }, g);
      if (e.tipo === "Pv") {
        no("circle", Object.assign({ cx: e.x * G, cy: e.y * G, r: 0.85 * G }, at, { fill: COR.thFundo }), g);
        linha(e.x - 0.45, e.y, e.x + 0.3, e.y);
        no("polygon", { class: "corpo", points: [[e.x + 0.6, e.y], [e.x + 0.25, e.y - 0.25], [e.x + 0.25, e.y + 0.25]].map(P).join(" "), fill: cl }, g);
        linha(e.x + 0.85, e.y, t.x, t.y);
        texto(g, e.x - 1, e.y - 1.5, e.nome, { fill: COR.nome, "font-size": 0.55 * G });
        texto(g, e.x, e.y + 1.5, e.mede[0] ? `♨ ${e.mede[0]}` : tr("simu.sem_peca"), { class: "pv-alvo", "text-anchor": "middle", fill: e.mede[0] ? cl : COR.erro, "font-size": 0.45 * G });
      } else {
        linha(t.x, t.y, e.x, e.y);
        [[0.7, 0], [0.45, 0.25], [0.2, 0.5]].forEach(([w, dy]) => linha(e.x - w, e.y + dy, e.x + w, e.y + dy, { "stroke-width": 1.8 }));
        texto(g, e.x + 1, e.y + 0.2, e.nome, { fill: COR.nome, "font-size": 0.55 * G });
      }
      if (mostrar.rotulos && t.rotulo) rotBorne(e, i, t, t.rotulo, t.x + 0.25, t.y - 0.45, { fill: COR.rot, "font-size": 0.55 * G }, ladoBorne(e, t));
    } else if (e.tipo === "TERM") {
      const cor = e.dom === "LK" ? COR.lk : COR.ct;
      no("rect", { class: "corpo", x: (e.x - 0.4) * G, y: (e.y - 0.4) * G, width: 0.8 * G, height: 0.8 * G, rx: 3, fill: COR.cartao, stroke: cor, "stroke-width": 1.6 }, g);
      texto(g, e.x + 0.7, e.y, e.nome, { fill: cor, "font-size": 0.6 * G, "font-weight": 600 });
      const bl = folhaAtual !== "0" && blocoDaFolha(folhaAtual), pt = bl && bl.terminais.find((u) => u.interno === e.nome);
      if (pt && pt.junto) no("circle", { class: "junto", cx: e.x * G, cy: e.y * G, r: 0.75 * G, fill: "none", stroke: COR.erro, "stroke-width": 1.6, "stroke-dasharray": "3 2" }, g);
    } else if (e.tipo === "SUBCIRCUIT") {
      const [bx, by] = e.tamanho;
      if (PECAS[e.ci]) { desenhaPeca(e, g, { rotulo: (t, x, y, at, lado) => { if (mostrar.rotulos && t.rotulo) rotBorne(e, i, t, t.rotulo, x, y, at, lado); } }); }
      else {
      no("rect", { class: "caixa corpo", x: (e.x - 0.5) * G, y: (e.y - 0.5) * G, width: bx * G, height: by * G, fill: COR.subFundo, stroke: COR.sub, "stroke-width": 1.6, rx: 3 }, g);
      // o nome do bloco: no meio, ou na linha livre de nomes de borne mais perto do meio (linha k: y = e.y + k)
      const linhaDe = (t) => t.lado === "e" || t.lado === "d" ? t.y - e.y : t.lado === "c" ? 0 : by - 1;
      const livre = (k) => !e.terminais.some((t) => Math.abs(linhaDe(t) - k) < 0.6), meio = (by - 1) / 2;
      const kTit = livre(meio) ? meio : [...Array(by).keys()].sort((a, c) => Math.abs(a - meio) - Math.abs(c - meio)).find(livre) ?? meio;
      // um CI do MaiSim: no meio o número da peça (555), e o nome (U1) fora, em cima à direita, como num esquema de placa
      const pinosCI = e.ci && ed.ciInfo && ed.ciInfo[e.ci] ? ed.ciInfo[e.ci].pinos : null;
      const tTit = texto(g, e.x - 0.5 + bx / 2, e.y + kTit, e.ci || nomeSub(e.nome), { "text-anchor": "middle", fill: COR.sub, "font-size": 0.7 * G, "font-weight": 700 });
      if (e.ci) texto(g, e.x - 0.5 + bx + 0.2, e.y - 0.8, e.nome, { fill: COR.nome, "font-size": 0.55 * G, "font-weight": 600 });
      cortaAte(tTit, bx - 0.4);
      const wTit = tTit.isConnected ? tTit.getComputedTextLength() / G : 0;
      const rotVisto = new Set();                         // num CI, o rótulo da rede uma vez só (THR e TRIG juntos no astável)
      for (const t of e.terminais) {
        const dentro = t.lado === "e" ? [t.x + 0.5, t.y] : t.lado === "d" ? [t.x - 0.5, t.y] : t.lado === "c" ? [t.x, t.y + 0.5] : [t.x, t.y - 0.5];
        no("line", { x1: t.x * G, y1: t.y * G, x2: dentro[0] * G, y2: dentro[1] * G, stroke: t.dom === "LK" ? COR.lk : COR.ct, "stroke-width": 1.6 }, g);
        if (pinosCI && pinosCI[t.interno]) {          // o número do pino do chip, junto da perninha
          const pn = t.lado === "e" || t.lado === "d" ? [(t.x + dentro[0]) / 2, t.y - 0.3, "middle"] : [t.x + 0.3, (t.y + dentro[1]) / 2 + 0.18, "start"];
          texto(g, pn[0], pn[1], String(pinosCI[t.interno]), { "text-anchor": pn[2], fill: COR.nome, "font-size": 0.44 * G, class: "pino-ci" });
        }
        const ancora = t.lado === "e" ? "start" : t.lado === "d" ? "end" : "middle";
        const pi = t.lado === "e" ? [t.x + 0.7, t.y] : t.lado === "d" ? [t.x - 0.7, t.y] : [t.x, t.y + (t.lado === "c" ? 1 : -1)];
        // o nome de dentro, curto e cortado para caber (medido): dos lados, até o meio se o outro lado tem nome na mesma
        // linha, e sem cobrir o nome do bloco; em cima e embaixo, até o borne vizinho do mesmo lado
        let larg;
        if (t.lado === "e" || t.lado === "d") {
          const oposto = e.terminais.some((u) => u.lado === (t.lado === "e" ? "d" : "e") && u.y === t.y);
          larg = oposto ? bx / 2 - 0.35 : bx - 0.4;
          if (Math.abs(linhaDe(t) - kTit) < 0.6 && wTit) larg = Math.min(larg, bx / 2 - 0.4 - wTit / 2);
        } else larg = Math.min(4, bx, ...e.terminais.filter((u) => u !== t && u.lado === t.lado).map((u) => Math.abs(u.x - t.x))) - 0.2;
        cortaAte(texto(g, pi[0], pi[1], nomeTerm(t.interno), { "text-anchor": ancora, fill: t.dom === "LK" ? COR.lk : COR.ct, "font-size": 0.5 * G }), larg);
        if (t.junto) no("circle", { class: "junto", cx: t.x * G, cy: t.y * G, r: 0.45 * G, fill: "none", stroke: COR.erro, "stroke-width": 1.6, "stroke-dasharray": "3 2" }, g);
        if (mostrar.rotulos && t.rotulo && !(e.ci && rotVisto.has(t.rotulo))) {
          rotVisto.add(t.rotulo);
          const po = t.lado === "e" ? [t.x - 0.3, t.y - 0.45] : t.lado === "b" ? [t.x + 0.3, t.y + 0.9] : [t.x + 0.3, t.y - 0.45];   // embaixo: abaixo do borne, fora do bloco
          rotBorne(e, i, t, t.rotulo, po[0], po[1], { "text-anchor": t.lado === "e" ? "end" : "start", fill: COR.rot, "font-size": 0.55 * G }, ["e", "d", "c"].includes(t.lado) ? t.lado : "b");
        }
      }
      }
    } else if (e.dom !== "CONTROL") {                                   // tipo sem símbolo próprio: caixa com o nome curto
      no("rect", { class: "corpo", x: (e.x - 1) * G, y: (e.y - 1) * G, width: 2 * G, height: 2 * G, fill: COR.cartao, stroke: COR.lk, "stroke-width": 1.4, rx: 3 }, g);
      texto(g, e.x, e.y, e.id_gecko || e.tipo, { "text-anchor": "middle", fill: COR.lk, "font-size": 0.45 * G });
      texto(g, e.x - 1, e.y - 1.5, e.nome, { fill: COR.nome, "font-size": 0.55 * G });
    } else {                                                            // bloco de controle
      // a caixa cobre as linhas dos bornes, onde o Gecko os põe (Marcelo, 24/10: com useExternal, o SIGNAL ganha 5 entradas em
      // y + 2 … y + 6, abaixo da saída, o LIMIT 2 em y + 2, y + 3 e o HYS 1 em y + 2 — ver EXTERNAS no ipes.py); sem bornes, uma linha
      const giro = GIRO_CT[e.dir] || 0;
      let cima, baixo, cx = null;                       // a caixa, na folha (para o que vai em cima e embaixo dela)
      if (giro) { const c = desenhaBlocoGirado(e, g, giro); cima = c.cima; baixo = c.baixo; if (c.emPe) cx = c; }   // em pé: o valor vai à direita (embaixo há uma perna)
      else {
      const ys = [e.y, ...e.terminais.map((t) => t.y)], topo = Math.min(...ys) - 0.5, h = Math.max(...ys) - Math.min(...ys) + 1;
      cima = topo; baixo = topo + h;
      const ext = bornesExternos(e), pars = ext && EXTERNA[e.tipo].pars;
      const caixa = no("rect", { class: "corpo", x: (e.x - 1) * G, y: topo * G, width: 2 * G, height: h * G, fill: COR.ctFundo, stroke: COR.ct, "stroke-width": 1.4, rx: 2 }, g);
      // o símbolo no meio; com as entradas externas, no meio da faixa de cima (a da saída, livre dos nomes das entradas)
      const ySimb = ext ? (topo + Math.min(...ext.map((t) => t.y)) - 0.5) / 2 : topo + h / 2;
      const simb = texto(g, e.x, ySimb, ehTag(e) ? "tag" : e.tipo === "TEXT" ? e.titulo || SIMBOLO.TEXT : SIMBOLO[e.tipo] || e.tipo,
        { class: "simbolo", "text-anchor": "middle", fill: COR.ct, "font-size": (ehTag(e) ? 0.55 : 0.7) * G, "font-weight": 700 });
      // e o que cada entrada externa dá, junto do borne, por dentro (símbolos: não se traduzem)
      if (ext) ext.forEach((t, k) => { const esq = t.x < e.x;
        texto(g, t.x + (esq ? 0.32 : -0.32), t.y, pars[k].simb, { class: "pino-ext", "text-anchor": esq ? "start" : "end", fill: COR.ct,
          "font-size": 0.42 * G, "font-family": MAT, "font-style": pars[k].simb.length === 1 ? "italic" : "normal" }); });
      // os nomes das entradas e saídas dos blocos de várias (PINOS: x e R do integrador, a e b do comparador, θ do abc→dq…),
      // junto da borda da caixa, por dentro
      const pn = !ext && PINOS[e.tipo];
      if (pn) for (const lado of ["e", "s"]) { const ts = e.terminais.filter((t) => t.lado === lado);
        (pn[lado] || []).forEach((nm, k) => { const t = ts[k]; if (!t) return; const esq = t.x < e.x;
          texto(g, esq ? Math.max(t.x, e.x - 1) + 0.22 : Math.min(t.x, e.x + 1) - 0.34, t.y, nm, { class: "pino", "text-anchor": esq ? "start" : "end", fill: COR.ct,
            "font-size": 0.42 * G, "font-family": MAT, "font-style": nm.length === 1 && /\p{L}/u.test(nm) ? "italic" : "normal" }); }); }
      if (e.tipo === "TEXT") {                          // a caixa de texto (sem bornes): alarga até o título caber (até 12 quadrados)
        const w = Math.min(12, Math.max(2, simb.isConnected ? simb.getComputedTextLength() / G + 0.6 : 2));
        caixa.setAttribute("width", w * G); simb.setAttribute("x", (e.x - 1 + w / 2) * G); if (w === 12) cortaAte(simb, 11.4);
      } else ajustaSimbolo(simb, e, topo, h, [...g.querySelectorAll(".pino-ext, .pino")], !!ext);
      }
      const valCtl = valorPrincipal(e);
      if (valCtl) texto(g, cx ? cx.direita + 0.3 : e.x, cx ? cx.meio : baixo + 0.5, valCtl, { class: "valor-bloco", "text-anchor": cx ? "start" : "middle", fill: COR.par, "font-size": 0.45 * G });
      // a linha de baixo (a máquina do VIEWMOT, a TF, a chave do GATE): em pé, ao lado da caixa, abaixo do valor
      const lx = cx ? cx.direita + 0.3 : e.x, ly = cx ? cx.meio + (valCtl ? 0.6 : 0) : baixo + 0.55, la = cx ? "start" : "middle";
      if (e.tipo === "VIEWMOT") texto(g, lx, ly, e.mede[1] && e.grandeza ? `${e.mede[1]} · ${e.grandeza}` : tr("simu.sem_maquina"),
        { class: "vm-alvo", "text-anchor": la, fill: e.mede[1] ? COR.ct : COR.erro, "font-size": 0.45 * G });
      if (e.tipo === "TF" && e.tf) cortaAte(texto(g, lx, ly, rotuloTF(e), { class: "tf-h", "text-anchor": la, fill: COR.ct, "font-size": 0.45 * G }), 9);
      if (e.tipo === "GATE") texto(g, lx, ly, e.mede[0] ? `→ ${e.mede[0]}` : tr("simu.sem_chave"), { "text-anchor": la, fill: e.mede[0] ? COR.ct : COR.erro, "font-size": 0.45 * G });
      // escrito pelo controle: a etiqueta vai em cima do bloco, como o nome de um componente (Marcelo, 19/10: na saída ela
      // cobria o que se liga ali, como o borne S do SM encostado no CONST)
      const atuador = typeof atuadorDe === "function" ? atuadorDe(e) : null;
      if (atuador) tagAtuador(camRot, e.x, giro ? cima - 0.5 : e.y - 1.0, atuador, true);
      // a saída de um bloco da folha principal que vai para o scope ou para o controle (Marcelo, 24/10: "o desenho mostra tudo
      // o que vai para o scope"): a etiqueta no borne da 1ª saída, em cima da conexão (embaixo, se o bloco é um atuador: a
      // etiqueta dele já está em cima), no lugar do rótulo (é o mesmo nome); com várias saídas, uma em cada borne
      const dest = folhaAtual === "0" && !MEDIDOR.has(e.tipo) && !ehTag(e) && ehSinal(e, "0") ? destinoDe(e) : "fora";
      // (espelhado, a saída fica à esquerda: a etiqueta vai para a esquerda dela, sem cobrir o bloco; até 4,5 quadrados)
      const cs = dest !== "fora" ? canaisDe(e, "0") : [];
      const saiScope = mostrar.medicoes ? e.terminais.filter((t) => t.lado === "s").slice(0, cs.length) : [];
      saiScope.forEach((t, i) => { const esq = t.x < e.x; comTag(t, t.dom || e.dom);
        if (cx) { tagScope(camRot, t.x + 0.35, t.y, cs[i], corSinal(cs[i], e), dest, { larg: 4.5 }); return; }   // em pé: ao lado do borne
        tagScope(camRot, t.x + (esq ? -0.25 : 0.25), t.y + (atuador ? 0.62 : -0.62), cs[i], corSinal(cs[i], e), dest, { larg: 4.5, fim: esq }); });
      for (const t of e.terminais) {
        const borda = t.lado === "e" ? e.x - 1 : e.x + 1;   // (girado, as pernas já estão no desenho dele)
        if (!giro && t.x !== borda) no("line", { x1: t.x * G, y1: t.y * G, x2: borda * G, y2: t.y * G, stroke: COR.ct, "stroke-width": 1.4 }, g);
        if (atuador && t.lado === "s") continue;                                                              // a etiqueta já diz o nome
        if ((MEDIDOR.has(e.tipo) || ehTag(e)) && t.lado === "s") { if (mostrar.medicoes) comTag(t, t.dom || e.dom), tagScope(camRot, t.x + 0.35, t.y, canalScope(e), corSinal(canalScope(e), e), destinoDe(e)); }   // regra: medidor (e tag) vai para o /maisim/scope
        else if (mostrar.rotulos && t.rotulo && !saiScope.includes(t)) rotBorne(e, i, t, t.rotulo, t.lado === "e" ? t.x - 0.2 : t.x + 0.2, t.y - 0.42,
          { "text-anchor": t.lado === "e" ? "end" : "start", fill: COR.rot, "font-size": 0.5 * G }, t.x < e.x ? "e" : "d");
      }
    }
    for (const t of e.terminais) {                                      // bornes: cheio se ligado (conexão ou rótulo), vazado se livre
      const cor = corDom(t.dom || e.dom), k = `${t.x},${t.y}`, livre = !t.rotulo && !ptsFio.has(k) && ptsTerm.get(k) < 2;
      no("circle", { class: "borne", cx: t.x * G, cy: t.y * G, r: (livre ? 0.2 : 0.13) * G, fill: livre ? COR.cartao : cor, stroke: cor, "stroke-width": livre ? 1.4 : 0 }, g);
    }
  });
  for (const [p0, nome, dom] of textosFio)
    if (!saidaComTag.has(`${p0[0]},${p0[1]}|${dom}|${nome}`)) rotulo(camRot, p0[0] + 0.2, p0[1] - 0.45, nome, { fill: COR.rot, "font-size": 0.55 * G });
  // as marcas dos voltímetros, as das pontas escolhidas e as automáticas dos nós, desenhadas juntas no fim (Marcelo, 24/10:
  // "uma ponteira de sinal ficou por baixo da outra" — o − embaixo de um resistor e o + em cima do seguinte, no mesmo nó): de
  // cima para baixo, uma que cairia sobre outra já posta (a caixa V± e o nome do sinal) desce até ficar livre
  // a caixa de uma marca: o V± (0,62 de altura) e o nome do sinal ao lado, mais alto com o subscrito (0,81)
  // (as bandeirinhas dos conectores, já postas, também: a marca que fica acima da ponta da bandeirinha sobe até passar
  // dela — no borne de cima de um componente em pé, descer a poria sobre o corpo —, e a que fica abaixo desce)
  const ALT_MARCA = 0.86, caixa = (q) => q.cx || [q[0] - 0.15, q[0] + 1.05 + largMat(q[2][0]) * 0.27, q[1] - 1.13, q[1] - 0.32];
  const nMesmo = new Map(); for (const c of bandeiras) { const q = `${c.dom}|${c.nome}`; nMesmo.set(q, (nMesmo.get(q) || 0) + 1); }
  const postas = bandeiras.map((c) => ({ py: c.y, cx: conector(camRot, c.x, c.y, c.nome, c.lado, c.dom, dicaConector(f, c.nome, c.dom, nMesmo.get(`${c.dom}|${c.nome}`)), c.at) }));
  for (const mk of marcas.sort((a, b) => a[1] - b[1] || a[0] - b[0])) {
    // cada passo sai de cima de uma já posta; subir pode voltar a bater (entre duas bandeirinhas frente a frente): depois
    // de 12 passos, de volta à altura de antes, à direita das bandeirinhas dessa altura, e daí só descendo (termina: são finitas)
    const y0 = mk[1];
    for (let n = 0; ; n++) {
      const [a0, a1, b0, b1] = caixa(mk);
      const bate = postas.find((q) => { const [c0, c1, d0, d1] = caixa(q); return a0 < c1 && c0 < a1 && b0 < d1 + 0.05 && d0 < b1 + 0.05; });
      if (!bate) break;
      if (n === 12) { mk[1] = y0; const [, , e0, e1] = caixa(mk);
        mk[0] = Math.max(mk[0], ...postas.filter((q) => q.cx && q.cx[2] < e1 + 0.05 && e0 < q.cx[3] + 0.05 && q.cx[1] > mk[0] - 0.15).map((q) => q.cx[1] + 0.3)); continue; }
      mk[1] = !bate.cx ? bate[1] + ALT_MARCA : n < 12 && (b0 + b1) / 2 < bate.py ? bate.cx[2] + 0.32 - 0.06 : bate.cx[3] + 1.13 + 0.06;
    }
    postas.push(mk); marcaNo(camRot, mk[0], mk[1], mk[2]);
  }
  for (const q of etiquetas) escreveCurto(q, postas.map(caixa));
  $("info").textContent = [ed.ligado && tr("simu.info_editando"), tr("simu.info_elementos", { n }), tr("simu.info_conexoes", { n: f.fios.length }),
    folhaAtual === "0" && tr("simu.info_encaixe", { a: dados.encaixe.pontas - dados.encaixe.soltas.length, b: dados.encaixe.pontas })].filter(Boolean).join(" · ");
  ed.fantasma = no("g", { "pointer-events": "none", style: "display:none" }, svg);
  no("rect", { x: -1 * G, y: -1 * G, width: 2 * G, height: 2 * G, fill: "rgba(232,163,61,.15)", stroke: "#e8a33d", "stroke-dasharray": "4 3", rx: 3 }, ed.fantasma);
  no("circle", { cx: 0, cy: 0, r: 0.18 * G, fill: "#e8a33d" }, ed.fantasma);
  $("trilha").innerHTML = folhaAtual === "0" ? `<span class="topo" title="${escT(tr("simu.t_topo"))}">${ICONE_TOPO}</span>`
    : `<a id="volta" title="${escT(tr("simu.t_volta"))}">${ICONE_TOPO}</a> › ${escT(nomeSub(f.nome))}${nomeSub(f.nome) !== f.nome ? ` (${escT(f.nome)})` : ""}`;
  if ($("volta")) $("volta").onclick = () => abre("0");
  previaFio(); faixaSM(); pintaPecas();
  aplicaVer();
}
function ajusta() {
  if (VISTA_CODIGO) return;                              // a janela do código não mostra o desenho
  if (semNada()) return folhaVazia();                    // a janela mudou de tamanho antes da primeira peça
  const f = dados.folhas[folhaAtual], m = 3, r = $("svg").getBoundingClientRect();
  let [x0, y0, x1, y1] = f.limites;
  if (f.tamanho) { x0 = Math.min(x0, 0); y0 = Math.min(y0, 0); x1 = Math.max(x1, f.tamanho[0]); y1 = Math.max(y1, f.tamanho[1]); }   // SM: a folha inteira (tamanho fixo)
  x1 += f.elementos.some((e) => MEDIDOR.has(e.tipo)) ? 5 : 0;   // o nome no scope, à direita dos medidores
  // a caixa de texto alarga para a direita até o título caber (até 12 quadrados a partir de x − 1): o ajuste conta a caixa
  // inteira, pela largura desenhada (ou, antes do desenho, pelo máximo)
  f.elementos.forEach((e, i) => { if (e.tipo !== "TEXT") return; const c = $("svg").querySelector(`g.el[data-i="${i}"] rect.corpo`);
    x1 = Math.max(x1, e.x - 1 + (c ? +c.getAttribute("width") / G : 12) - m + 0.5); });
  // nunca menor que 30 × 20 quadrados: uma folha vazia ou de uma peça só não vira um zoom absurdo
  if (x1 - x0 < 30) { const c = (x0 + x1) / 2; x0 = c - 15; x1 = c + 15; }
  if (y1 - y0 < 20) { const c = (y0 + y1) / 2; y0 = c - 10; y1 = c + 10; }
  let w = (x1 - x0 + 2 * m) * G, h = (y1 - y0 + 2 * m) * G;
  if (w / h < r.width / r.height) w = h * r.width / r.height; else h = w * r.height / r.width;
  ver = { x: ((x0 + x1) / 2) * G - w / 2, y: ((y0 + y1) / 2) * G - h / 2, w, h };
  aplicaVer();
}
function aplicaVer() {
  if (semNada()) { ver.x = Math.max(ver.x, 0); ver.y = Math.max(ver.y, 0); }   // o Gecko não põe peça antes do zero (ver folhaVazia)
  $("svg").setAttribute("viewBox", `${ver.x} ${ver.y} ${ver.w} ${ver.h}`);
}
// a área do desenho mudou de largura (painel recolhido ou expandido): mesma escala e mesmo centro, proporção da área nova
function reajustaAspecto() {
  const r = $("svg").getBoundingClientRect(); if (!r.width || !r.height) return;
  const nw = ver.h * r.width / r.height; ver.x += (ver.w - nw) / 2; ver.w = nw; aplicaVer();
}
// a folha principal sem nenhuma peça nem conexão
function semNada() { const f = folhaAtual === "0" && dados && dados.folhas && dados.folhas["0"]; return !!f && !f.elementos.length && !(f.fios || []).length; }
// a folha sem nada (circuito novo ou fechado): 70 × 44 quadrados, já na proporção da janela. Sem isso o navegador centraliza o
// desenho e a conta mouse → quadrado erra: a peça caía longe do mouse e o terminal não puxava a conexão, até o primeiro ajustar
// (numa área mais larga que isso, a sobra fica à direita: à esquerda do zero o Gecko não põe peça, e ela caía longe do clique)
function folhaVazia() { ver = { x: 0, y: 0, w: 70 * G, h: 44 * G }; aplicaVer(); reajustaAspecto(); if (ver.x < 0) { ver.x = 0; aplicaVer(); } }
// recolher e expandir a paleta e o painel da direita (abinhas nas bordas); lembrado no navegador
const paineis = { paleta: false, props: false };
try { Object.assign(paineis, JSON.parse(localStorage.getItem("maisim-simu-paineis") || "{}")); } catch (e) { /* ok */ }
function aplicaPaineis() {
  document.body.classList.toggle("paleta-fechada", paineis.paleta); document.body.classList.toggle("props-fechado", paineis.props);
  $("aba-paleta").textContent = paineis.paleta ? "›" : "‹"; $("aba-props").textContent = paineis.props ? "‹" : "›";
  titulosPaineis();
  try { localStorage.setItem("maisim-simu-paineis", JSON.stringify(paineis)); } catch (e) { /* ok */ }
  requestAnimationFrame(reajustaAspecto);
}
function titulosPaineis() {
  $("aba-paleta").title = tr(paineis.paleta ? "simu.t_paleta_mostra" : "simu.t_paleta_recolhe");
  $("aba-props").title = tr(paineis.props ? "simu.t_props_mostra" : "simu.t_props_recolhe");
}
$("aba-paleta").onclick = () => { paineis.paleta = !paineis.paleta; aplicaPaineis(); };
$("aba-props").onclick = () => { paineis.props = !paineis.props; aplicaPaineis(); };
function mostraPainelProps() { if (paineis.props) { paineis.props = false; aplicaPaineis(); } }   // o painel recolhido volta
aplicaPaineis();
function abre(fid) {                                 // entrar ou sair de uma folha: a seleção (e o painel dela) fica para trás
  if (dados && dados.folhas[fid] && dados.folhas[fid].ci) return;   // um CI do MaiSim é caixa-preta: a folha de dados conta o que ele faz
  folhaAtual = fid; ed.sel = null; ed.fioSel = null; ed.multi.clear(); ed.multiFios.clear(); esconde(); desenha(); ajusta(); if (ed.ligado) mostraProps(); }

// ---------------------------------------------------------------- dica ao passar o mouse
function esconde() { $("dica").style.display = "none"; }
const dizPeca = (g, e) => ((g && g.querySelector("title")) || { textContent: "" }).textContent.split("\n").map((l) => (l.startsWith(`${e.nome}: `) ? l.slice(e.nome.length + 2) : l)).filter((l) => l && l !== e.nome);
function dica(ev, e) {
  const linhas = [];                                     // [nome, valor] já em HTML: o que vem do circuito (nomes, rótulos, variáveis) passa pelo escT
  const txt = (a, b) => [escT(a), escT(b)];              // (o arquivo pode ter vindo de fora: um .msd, um circuito compartilhado)
  const p = e.par;
  for (const k in p) {
    if (k.endsWith("_var") || k.endsWith("_guardado") || ["terminalLocation", "worksheetSizeX", "worksheetSizeY", "blockSizeX", "blockSizeY", "sourceType", "typQuelle"].includes(k)) continue;
    const pc = e.dom === "CONTROL" && (PAR_CTL[e.tipo] || {})[k];   // bloco de controle: o nome do painel e a unidade dele
    if (e.dom === "CONTROL" && k === "T_Value") continue;            // o T do PI: só exibição no Gecko (o painel mostra Kp/Ki)
    linhas.push([(pc ? escT(rotuloPar(e.tipo, pc[0])) : escT(k)) + (p[k + "_var"] ? ` (${escT(p[k + "_var"])})` : ""), escT(si(p[k], pc ? pc[1] : UNID[k])) +
      (p[k + "_guardado"] != null ? " " + tr("simu.dica_guardado_html", { v: si(p[k + "_guardado"], UNID[k]) }) : "")]);
  }
  if (e.tipo === "AMP" && e.mede[0]) {
    const alvo = dados.folhas[folhaAtual].elementos.find((x) => x.nome === e.mede[0] && x.dom === "LK");
    if (alvo && alvo.tipo === "U") linhas.unshift(txt("", tr("simu.dica_gerador")));
    linhas.unshift(txt(tr("simu.dica_mede_i"), e.mede[0]));
  }
  if (e.tipo === "VOLT" && e.mede[0]) linhas.unshift(txt(tr("simu.dica_mede_v"), `${e.mede[0]} − ${e.mede[1] || "0"}`));
  if (e.tipo === "GATE" && e.mede[0]) linhas.unshift(txt(tr("simu.dica_comanda"), e.mede[0]));
  if (e.tipo === "Pv" && e.dom === "THERM") linhas.unshift(txt(tr("simu.h_aquece"), e.mede[0] || tr("simu.sem_peca")));
  if (e.tipo === "TEMP" && e.mede[0]) linhas.unshift(txt(tr("simu.h_mede"), `${e.mede[0]} − ${e.mede[1] || "0"}`));
  if (e.tipo === "FLOW" && e.mede[0]) linhas.unshift(txt(tr("simu.h_mede"), `${e.mede[0]} · ${tr("simu.perda_" + (PERDAS_FLOW.includes(e.losscomp) ? e.losscomp : "total"))}`));
  if (e.entradas.filter(Boolean).length) linhas.push(txt(tr(e.dom === "LK" ? "simu.dica_no1" : "simu.dica_entradas"), e.entradas.map((s) => s || "·").join(", ")));
  if (e.saidas.filter(Boolean).length) linhas.push(txt(tr(e.dom === "LK" ? "simu.dica_no2" : "simu.dica_saidas"), e.saidas.map((s) => s || "·").join(", ")));
  if (e.tipo === "SUBCIRCUIT") {
    linhas.push(txt(tr("simu.dica_terminais"), e.terminais.map((t) => pinoDito(e, t) + (t.rotulo ? ` → ${t.rotulo}` : "")).join(", ")));
    // a chave, o botão, o LED e o potenciômetro: o que a mão faz ali agora (o texto da própria peça, sem o nome), e não a folha de dados
    if (PECAS[e.ci]) linhas.push(...dizPeca(ev.target.closest(".el"), e).map((l) => txt("", l)));
    else linhas.push(txt("", tr(e.ci ? "simu.dica_ci_fechado" : "simu.dica_abre_sm")));
  }
  const d = $("dica");
  d.innerHTML = `<b>${escT(e.nome)}</b> <span class="t">· ${escT(PECAS[e.ci] ? tr(`simu.ci.${e.ci}.nome`) : nomeTipo(e))}</span><table>${linhas.map(([a, b]) => `<tr><td>${a}</td><td>${b}</td></tr>`).join("")}</table>`;
  d.style.display = "block";
  const x = Math.min(ev.clientX + 14, innerWidth - d.offsetWidth - 8), y = Math.min(ev.clientY + 14, innerHeight - d.offsetHeight - 8);
  d.style.left = `${x}px`; d.style.top = `${y}px`;
}

// ---------------------------------------------------------------- mover e zoom
(() => {
  const svg = $("svg"); let arrasto = null;
  svg.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    const r = svg.getBoundingClientRect(), f = ev.deltaY < 0 ? 0.85 : 1 / 0.85;
    const px = ver.x + (ev.clientX - r.left) / r.width * ver.w, py = ver.y + (ev.clientY - r.top) / r.height * ver.h;
    ver = { x: px - (px - ver.x) * f, y: py - (py - ver.y) * f, w: ver.w * f, h: ver.h * f }; aplicaVer();
  }, { passive: false });
  svg.addEventListener("mousedown", (ev) => {
    if (ev.button === 1) {                                              // a roda clicada: arrastar move a tela, em qualquer modo
      ev.preventDefault(); arrasto = { x: ev.clientX, y: ev.clientY, v: Object.assign({}, ver), moveu: false, el: null, meio: true };
      svg.classList.add("arrastando"); return; }
    if (ev.button !== 0) return;
    const g = ev.target.closest && ev.target.closest(".el");
    const e = g && dados ? dados.folhas[folhaAtual].elementos[+g.dataset.i] : null;
    const livre = ed.ligado && !ed.colocar && !ed.fio.modo && !ed.conector && !simulando();
    const t = livre && !ev.shiftKey && !ev.ctrlKey && !ev.metaKey && !(ev.target.closest && ev.target.closest(".conector-rot, .medido")) ? terminalSob(ev) : null;
    if (t) {                                                            // num terminal: puxa a conexão dali (Alt: um conector)
      realcaTerminal(null);
      if (ev.altKey) { ev.preventDefault(); conectorDoTerminal(ev); return; }   // (o campo do nome fica com o foco)
      // (sem preventDefault: o foco sai do campo de texto para o desenho, e Esc e Backspace vêm para a conexão)
      fioDoTerminal(t); arrasto = { x: ev.clientX, y: ev.clientY, v: Object.assign({}, ver), moveu: false, el: null, fioTerm: true }; return;
    }
    arrasto = { x: ev.clientX, y: ev.clientY, v: Object.assign({}, ver), moveu: false,
                el: livre && e && !ev.shiftKey ? { e, g } : null, shift: livre && ev.shiftKey,
                ret: livre && ev.shiftKey && !e && !(ev.target.closest && ev.target.closest(".fio, .conector-rot[data-k]")) ? grade(ev) : null,
                grupo: livre && e && !ev.shiftKey && ed.multi.has(e.nome) && tamanhoSel() > 1 };
    if (!arrasto.el && !arrasto.shift) svg.classList.add("arrastando");
  });
  addEventListener("mousemove", (ev) => {
    if (ed.fio.modo && !(arrasto && arrasto.moveu) && ev.target.closest && ev.target.closest("#svg")) { ed.fio.mouse = pontoFio(ev); previaFio(); }
    if (ed.colocar && ed.fantasma) {                                     // fantasma do componente a pôr, na grade
      const [gx, gy] = grade(ev); ed.fantasma.style.display = ""; ed.fantasma.setAttribute("transform", `translate(${gx * G},${gy * G})`);
    }
    if (arrasto && arrasto.fioTerm) {                                    // puxando a conexão de um terminal: a prévia segue o mouse
      if (Math.abs(ev.clientX - arrasto.x) + Math.abs(ev.clientY - arrasto.y) > 3) arrasto.moveu = true;
      if (ed.fio.modo) { ed.fio.mouse = pontoFio(ev); previaFio(); } esconde(); return;
    }
    if (arrasto) {
      const r = svg.getBoundingClientRect(), dx = (ev.clientX - arrasto.x) / r.width * ver.w, dy = (ev.clientY - arrasto.y) / r.height * ver.h;
      if (Math.abs(ev.clientX - arrasto.x) + Math.abs(ev.clientY - arrasto.y) > 3) arrasto.moveu = true;
      if (arrasto.ret) {                                                  // Shift + arrastar no vazio: o retângulo da seleção
        retanguloSel(arrasto.ret, grade(ev)); esconde(); return;
      }
      if (arrasto.shift) return;
      if (arrasto.grupo) {                                                // arrastar um dos selecionados: o grupo inteiro anda na grade
        arrasto.dg = [Math.round(dx / G), Math.round(dy / G)];
        const f = dados.folhas[folhaAtual], trans = `translate(${arrasto.dg[0] * G},${arrasto.dg[1] * G})`;
        f.elementos.forEach((x, i) => { if (ed.multi.has(x.nome) && x.tipo !== "TERM") { const gg = svg.querySelector(`.el[data-i="${i}"]`); if (gg) gg.setAttribute("transform", trans); } });
        f.fios.forEach((w, k) => { if (ed.multiFios.has(chaveFio(w))) svg.querySelectorAll(`[data-fio="${k}"]`).forEach((x) => x.setAttribute("transform", trans)); });
        esconde(); return;
      }
      if (arrasto.el) {                                                   // arrastar um elemento: anda na grade
        arrasto.dg = [Math.round(dx / G), Math.round(dy / G)];
        const e = arrasto.el.e, t = dados.folhas[folhaAtual].tamanho;
        if (e.tipo === "TERM" && t) {                                    // o terminal do SM anda encostado na borda (onde vai ficar)
          const x = Math.max(0, Math.min(e.x + arrasto.dg[0], t[0] - 1)), y = Math.max(0, Math.min(e.y + arrasto.dg[1], t[1] - 1));
          const [bx, by] = bordaGecko(x, y, t[0], t[1]); arrasto.dg = [bx - e.x, by - e.y]; arrasto.bruto = [x, y];   // bruto: onde o mouse está
        }
        arrasto.el.g.setAttribute("transform", `translate(${arrasto.dg[0] * G},${arrasto.dg[1] * G})`); esconde(); return;
      }
      ver.x = arrasto.v.x - dx; ver.y = arrasto.v.y - dy; aplicaVer(); esconde(); return;
    }
    realcaTerminal(ev.target.closest && ev.target.closest("#svg") && !ev.target.closest(".conector-rot, .medido") ? terminalSob(ev) : null);
    const g = ev.target.closest && ev.target.closest(".el");
    if (g && dados) dica(ev, dados.folhas[folhaAtual].elementos[+g.dataset.i]); else esconde();
  });
  addEventListener("mouseup", (ev) => {
    if (!arrasto) return;
    const a = arrasto; arrasto = null; svg.classList.remove("arrastando");
    if (a.meio) return;                                                // a roda clicada só move a tela: nada de clique
    // a conexão puxada de um terminal: soltar depois de arrastar é o clique do W ali (num ponto de ligação termina; no vazio,
    // vira um canto e a conexão continua); sem arrastar, ela fica começada (os cantos e o fim são cliques, como no W).
    // Soltar fora do desenho (na paleta, no painel): desiste, sem canto escondido fora da tela
    if (a.fioTerm) {
      if (!a.moveu || !ed.fio.modo || !ed.fio.cantos.length) return;
      if (!(ev.target.closest && ev.target.closest("#svg"))) { const solto = ed.fio.solto; largaFio(); if (solto) msg(tr("simu.fio_solto_desfeito")); return; }
      cliqueFio(ev); return;
    }
    if (a.ret) { const r = $("ret-sel"); if (r) r.remove(); if (a.moveu) selecionaRetangulo(a.ret, grade(ev)); return; }
    if (a.shift) {                                                       // Shift + clique: põe ou tira da seleção
      const fw = ev.target.closest && ev.target.closest(".fio, .conector-rot[data-k]"), g = ev.target.closest && ev.target.closest(".el, .conector-rot[data-i]");
      if (fw) alternaSel(null, dados.folhas[folhaAtual].fios[+fw.dataset.k]);
      else if (g) alternaSel(dados.folhas[folhaAtual].elementos[+g.dataset.i], null);
      return;
    }
    if (a.grupo) { if (a.moveu && a.dg && (a.dg[0] || a.dg[1])) moveGrupo(a.dg); else if (!a.moveu) { const g = ev.target.closest && ev.target.closest(".el");
      seleciona(g ? dados.folhas[folhaAtual].elementos[+g.dataset.i] : null); } else desenha(); return; }
    if (a.el && a.moveu && a.el.e.tipo === "TERM" && a.bruto) {        // terminal do SM solto num nó, numa conexão ou num terminal: liga
      const dom = pontosDeLigacao().get(a.bruto.join(","));
      if (dom && (a.bruto[0] !== a.el.e.x || a.bruto[1] !== a.el.e.y)) { ligaTerminal(a.el.e, a.bruto, dom); return; }
    }
    if (a.el && a.moveu && a.dg && (a.dg[0] || a.dg[1]) && foraDaFolha([a.el.e.x + a.dg[0], a.el.e.y + a.dg[1]])) { desenha(); return; }
    if (a.el && a.moveu && a.dg && (a.dg[0] || a.dg[1])) { pede("MOVE", [qualificado(a.el.e), a.el.e.x + a.dg[0], a.el.e.y + a.dg[1]], tr("simu.d_movido", { nome: a.el.e.nome })); return; }
    if (a.el && a.moveu) { desenha(); return; }
    if (a.moveu) return;
    if (ed.ligado && ed.fio.modo) { cliqueFio(ev); return; }
    if (ed.ligado && ed.conector) { poeConector(ev); return; }
    if (ed.ligado && ed.colocar) { coloca(ev); return; }
    const md = ed.ligado && ev.target.closest && ev.target.closest(".medido[data-medidor]");   // a marca de um medidor: abre o medidor
    if (md) { const m = dados.folhas[folhaAtual].elementos.find((x) => x.nome === md.dataset.medidor); if (m) { seleciona(m); return; } }
    const fw = ed.ligado && ev.target.closest && ev.target.closest(".fio, .conector-rot[data-k]");   // a bandeirinha: como a conexão
    if (fw) { const w = dados.folhas[folhaAtual].fios[+fw.dataset.k]; const ja = ed.fioSel === chaveFio(w) && !ed.multiFios.size;
      selecionaFio(w); if (ja) mostraPainelProps(); return; }
    const cb = ed.ligado && ev.target.closest && ev.target.closest(".conector-rot[data-i]");   // a de um borne solto: o componente
    if (cb) { seleciona(dados.folhas[folhaAtual].elementos[+cb.dataset.i]); return; }
    const g = ev.target.closest && ev.target.closest(".el");
    const e = g ? dados.folhas[folhaAtual].elementos[+g.dataset.i] : null;
    const ja = e && ed.sel === e.nome && !ed.multi.size;              // clicar de novo no selecionado: abre o painel da direita
    // parada, dois cliques na chave a abrem ou fecham (pelo detail: o 1º clique refaz o desenho, e um dblclick cairia fora da peça)
    if (ed.ligado && e && e.ci === "CHAVE" && ev.detail === 2 && !simulando()) { mudaPeca(e, { ligada: !ligadaParada(e) }); return; }
    if (ed.ligado) { seleciona(e); if (ja && !(e.tipo === "SUBCIRCUIT" && !e.ci && ev.detail >= 2)) mostraPainelProps();
      if (!e || e.tipo !== "SUBCIRCUIT" || e.ci) return; if (!ev.detail || ev.detail < 2) return; }   // editando: duplo clique abre o SM (o CI não abre)
    if (e && e.tipo === "SUBCIRCUIT" && !e.ci && dados.folhas[e.uid]) abre(e.uid);
  });
  svg.addEventListener("mouseleave", () => { esconde(); realcaTerminal(null); });
  svg.addEventListener("auxclick", (ev) => { if (ev.button === 1) ev.preventDefault(); });   // (no Linux, o clique do meio cola a seleção)
  // o realce dos conectores: o mouse (ou o foco do teclado) numa bandeirinha acende todas as do mesmo nome e as conexões com
  // ele (no mesmo domínio); sair apaga. Enter ou espaço numa bandeirinha com foco: o mesmo que clicar nela
  const realca = (c) => { svg.querySelectorAll(".realce").forEach((x) => x.classList.remove("realce"));
    if (c) svg.querySelectorAll(`[data-rot="${CSS.escape(c.dataset.rot)}"][data-dom="${CSS.escape(c.dataset.dom)}"]`).forEach((x) => x.classList.add("realce")); };
  const conectorDe = (x) => x && x.closest && x.closest(".conector-rot");
  svg.addEventListener("mouseover", (ev) => { const c = conectorDe(ev.target); if (c && !c.contains(ev.relatedTarget)) realca(c); });
  svg.addEventListener("mouseout", (ev) => { const c = conectorDe(ev.target); if (c && !c.contains(ev.relatedTarget)) realca(conectorDe(document.activeElement)); });
  svg.addEventListener("focusin", (ev) => realca(conectorDe(ev.target)));
  svg.addEventListener("focusout", () => realca(null));
  svg.addEventListener("keydown", (ev) => {
    const c = conectorDe(ev.target); if (!c || !ed.ligado || (ev.key !== "Enter" && ev.key !== " ")) return;
    ev.preventDefault(); const f = dados.folhas[folhaAtual];
    if (c.dataset.k != null) selecionaFio(f.fios[+c.dataset.k]); else if (c.dataset.i != null) seleciona(f.elementos[+c.dataset.i]);
  });
  addEventListener("mousemove", (ev) => {               // onde o Ctrl+V cola: pela posição na área do desenho (a dica, a faixa do
    const r = svg.getBoundingClientRect();              // SM ou outro quadro por cima não tiram o mouse do desenho)
    ed.mouse = r.width && ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom ? grade(ev) : null;
  });
  // a peça segura (o botão apertado nela, arrastando ou não): depois de girar ela é desenhada de novo; o arrasto passa para a
  // nova, com o deslocamento de agora, e soltar a põe onde o mouse estiver
  const continuaArrasto = (nome) => {
    if (!arrasto || !arrasto.el || arrasto.el.e.nome !== nome) return;
    const f = dados.folhas[folhaAtual], i = f.elementos.findIndex((x) => x.nome === nome), g = svg.querySelector(`.el[data-i="${i}"]`);
    if (i < 0 || !g) { arrasto = null; return; }
    arrasto.el = { e: f.elementos[i], g }; if (arrasto.dg) g.setAttribute("transform", `translate(${arrasto.dg[0] * G},${arrasto.dg[1] * G})`);
  };
  addEventListener("keydown", async (ev) => {
    if (!arrasto || !arrasto.el || !ed.ligado || simulando() || ev.ctrlKey || ev.metaKey || ev.altKey || ev.repeat) return;
    const k = (ev.key || "").toLowerCase(); if (![" ", "x", "y"].includes(k)) return;
    if (ev.target.closest && ev.target.closest("input, select, textarea, [contenteditable], #ctl-editor")) return;
    ev.preventDefault(); ev.stopImmediatePropagation();               // (o Espaço não rola a página nem chega à pausa)
    const e = arrasto.el.e;
    if (k === " ") { if (podeGirar(e)) { await pede("ROTATE", [qualificado(e)], tr("simu.d_girado", { nome: e.nome })); continuaArrasto(e.nome); }
      else if (naoGira(e)) msg(tr(motivoNaoGira(e))); return; }
    // X e Y (Marcelo, 04/11: "junta tudo"): X deita a peça em pé e, já deitada, a vira da esquerda para a direita; Y a põe em pé
    // e, já em pé, a vira de cima para baixo. O Gecko não espelha (só 4 rotações): virar é girar 180° (os bornes trocam de lado,
    // o diodo inverte), o que só dá nas peças com os bornes numa linha que passa pelo centro (R, L, C, D, chave, GAIN, CONST, GATE…)
    const ts = e.terminais || [], nos = (e.entradas || []).length + (e.saidas || []).length;   // (o transformador: 4 nós, sem os bornes no desenho)
    const deitado = ts.length && ts.every((t) => t.y === e.y), emPe = ts.length && ts.every((t) => t.x === e.x);   // (pelos bornes: no controle o 503 é deitado)
    if (naoGira(e) || e.tipo === "TERM" || !ts.length || nos !== ts.length || !(deitado || emPe)) { msg(tr("simu.nao_espelha", { nome: e.nome })); return; }
    if ((k === "x" && deitado) || (k === "y" && emPe)) await gira180(e, tr("simu.d_virado", { nome: e.nome, eixo: k.toUpperCase() }));
    else await pede("ROTATE", [qualificado(e)], tr(k === "x" ? "simu.d_deitado" : "simu.d_empe", { nome: e.nome }));
    continuaArrasto(e.nome);
  });
  addEventListener("keydown", (ev) => {
    if (ev.target.closest && ev.target.closest("input, select, textarea, [contenteditable], #ctl-editor")) return;   // digitando (o controle.py também)
    if (document.querySelector(".modal-fundo")) return;
    if (ed.ligado && simulando() && (["w", "W", "c", "C", "r", "R", "Delete", "Backspace"].includes(ev.key) && !ev.ctrlKey && !ev.metaKey
        || (ev.ctrlKey || ev.metaKey) && ["x", "X", "v", "V"].includes(ev.key))) { ev.preventDefault(); avisaTrava(); return; }
    if (ed.ligado && !ev.ctrlKey && !ev.metaKey && !ev.altKey && (ev.key === "w" || ev.key === "W")) { ev.preventDefault(); modoFio(!ed.fio.modo); return; }
    if (ed.ligado && !ev.ctrlKey && !ev.metaKey && !ev.altKey && (ev.key === "c" || ev.key === "C")) { ev.preventDefault(); modoConector(!ed.conector); return; }
    if (ed.conector && ev.key === "Escape") { modoConector(false); return; }
    if (ed.fio.modo && ed.fio.cantos.length) {
      if (ev.key === "Escape") { const solto = ed.fio.solto; largaFio(); msg(tr(solto ? "simu.fio_solto_desfeito" : "simu.fio_desfeito")); return; }
      if (ev.key === "Enter" && !ev.ctrlKey && !ev.metaKey) { ev.preventDefault(); terminaFio(); return; }
      if (ev.key === "Backspace") { ev.preventDefault(); ed.fio.cantos.pop(); if (ed.fio.cantos.length) { previaFio(); return; }
        const solto = ed.fio.solto; largaFio(); if (solto) msg(tr("simu.fio_solto_desfeito")); return; }
    }
    if (ed.fio.modo && ev.key === "Escape") { modoFio(false); return; }
    const w = fioSelecionado();
    if (w && (ev.key === "Delete" || ev.key === "Backspace")) { ev.preventDefault(); apagaFio(w); return; }
    if (w && ev.key === "Escape") { selecionaFio(null); return; }
    if (tamanhoSel() && ev.key === "Escape") { seleciona(null); return; }        // tira a seleção de vários (não sai do SM)
    if (ev.key === "Escape") { if (ed.colocar) { escolhe(null); return; } if (ed.sel) { seleciona(null); return; } if (folhaAtual !== "0") abre("0"); }
    // copiar, recortar e colar: Ctrl+C e Ctrl+X no componente selecionado (sem componente, o navegador copia o texto marcado);
    // Ctrl+V cola onde está o mouse
    const tecla = (ev.key || "").toLowerCase();
    if (ed.ligado && !VISTA_CODIGO && (ev.ctrlKey || ev.metaKey) && !ev.shiftKey && !ev.altKey && ["c", "x", "v"].includes(tecla)) {
      if (tecla === "v") { ev.preventDefault(); cola(); return; }
      if (tamanhoSel()) { ev.preventDefault(); copiaGrupo(tecla === "x"); return; }
      const sel = selecionado(); if (sel) { ev.preventDefault(); copia(sel, tecla === "x"); return; }
    }
    if (ed.ligado && tamanhoSel() && (ev.key === "Delete" || ev.key === "Backspace")) { ev.preventDefault(); apagaGrupo(); return; }

    if (ev.key === "0") ajusta();
    const e = selecionado();
    if (ed.ligado && e && (ev.key === "r" || ev.key === "R") && !ev.ctrlKey && !ev.metaKey) {
      if (podeGirar(e)) pede("ROTATE", [qualificado(e)], tr("simu.d_girado", { nome: e.nome })); else if (naoGira(e)) msg(tr(motivoNaoGira(e)));
    }
    if (ed.ligado && e && (ev.key === "Delete" || ev.key === "Backspace")) apaga(e);
  });
  addEventListener("resize", () => dados && ajusta());
})();

// ---------------------------------------------------------------- editor: o Gecko do MaiSim aplica cada mudança e o desenho vem do estado dele
const ed = { ligado: false, sel: null, colocar: null, catalogo: null, aba: 0, fantasma: null, fioSel: null, todos: true, lib: [], sujo: false,
  multi: new Set(), multiFios: new Set(),        // a seleção de vários (Shift): nomes dos componentes e chaves das conexões
             fio: { modo: false, cantos: [], dom: null, mouse: null, solto: false }, conector: false, conectorSolto: false };
function msg(t, tipo = "") { $("msg").textContent = t; $("msg").className = tipo; if (tipo) anota(t, tipo);
  if (VISTA_CODIGO && tipo === "erro" && typeof poeEstado === "function") poeEstado(t, "erro"); }   // sem o cabeçalho: o erro vai para a linha do editor
// histórico: as últimas 20 mudanças e avisos (o que passa em verde ou vermelho no topo), embaixo do painel da direita
const HIST_N = 20;
let historico = [];
try { historico = JSON.parse(sessionStorage.getItem("maisim-simu-hist") || "[]"); } catch (e) { /* ok */ }
function anota(t, tipo) {
  historico.unshift({ t, tipo, h: new Date().toLocaleTimeString(maisimI18n.local()) }); historico = historico.slice(0, HIST_N);
  try { sessionStorage.setItem("maisim-simu-hist", JSON.stringify(historico)); } catch (e) { /* ok */ }
  const h = document.getElementById("hist"); if (h) h.outerHTML = caixaHist();
}
const escT = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// (o que já foi anotado fica no idioma em que aconteceu: o histórico guarda o texto)
const caixaHist = () => `<div id="hist"><h4>${tr("simu.hist_h_html", { n: HIST_N })}${botaoDesfazer()}</h4>${historico.length
  ? `<ol>${historico.map((x) => `<li class="${x.tipo}"><time>${x.h}</time>${escT(x.t)}</li>`).join("")}</ol>` : `<div class="t">${escT(tr("simu.hist_vazio"))}</div>`}</div>`;
const grade = (ev) => { const r = $("svg").getBoundingClientRect();
  return [Math.round((ver.x + (ev.clientX - r.left) / r.width * ver.w) / G), Math.round((ver.y + (ev.clientY - r.top) / r.height * ver.h) / G)]; };
const naFolhaPrincipal = () => folhaAtual === "0";
const podeGirar = (e) => e.tipo !== "TERM" && !naoGira(e);   // o terminal do SM não gira: a borda da folha diz o lado do borne
// o Gecko não gira bloco de controle nem subcircuito: RegelBlock.rotiereSymbol() é vazio ("control components cannot be
// rotated at the moment!") e os dois forçam a orientação para baixo em setComponentDirection (conferido em 19/10)
const naoGira = (e) => e.tipo === "SUBCIRCUIT" || termicoFixo(e) || e.dom === "CONTROL" && (e.geometria !== "gecko" || e.tipo === "TEXT");
// a referência térmica e a fonte de perdas (um terminal só): o Gecko também força a orientação (ThermAmbient, ThermPvChip)
const termicoFixo = (e) => e.dom === "THERM" && (e.tipo === "TREF" || e.tipo === "Pv");
const motivoNaoGira = (e) => termicoFixo(e) ? "simu.nao_gira_termico" : e.dom === "CONTROL" ? "simu.nao_gira_bloco" : "simu.nao_gira";
// girar 180° (dois ROTATE numa mudança só: um Desfazer volta), em todos os subcircuitos iguais como o pede()
async function gira180(e, ok) {
  const fs = alvos(); ok += nosSMs(fs);
  const pre = dados.folhas[folhaAtual].nome + "#", nome = qualificado(e);
  const q = (k) => fs.length > 1 && String(nome).startsWith(pre) ? dados.folhas[k].nome + "#" + String(nome).slice(pre.length) : nome;
  msg(tr("simu.aplicando"));
  try { novoEstado(await api("editor/cmds", { cmds: fs.flatMap((k) => [{ op: "ROTATE", args: [q(k)] }, { op: "ROTATE", args: [q(k)] }]), descr: ok })); msg(ok, "ok"); }
  catch (err) { msg(err.message, "erro"); try { novoEstado(await api("editor/estado")); } catch (_) { desenha(); } }
}
// terminal de subcircuito (regra do Gecko, TerminalToWrap): levado a (x, y), encosta na borda mais próxima da folha (as
// diagonais dividem os lados), e essa borda é o lado do borne no bloco. O servidor confere e escolhe um borne livre.
function bordaGecko(x, y, sx, sy) {
  x = Math.min(x, sx - 1); y = Math.min(y, sy - 1);
  if (y > x * sy / sx) return y < sy - x * sy / sx ? [1, y] : [x, sy - 1];
  return y < sy - x * sy / sx ? [x, 2] : [sx - 1, y];
}
const blocoDaFolha = (fid) => Object.values(dados.folhas).flatMap((f) => f.elementos).find((x) => x.tipo === "SUBCIRCUIT" && x.uid === fid);
// nome curto no bloco: o padrão do Gecko CIRCUIT_TERMINAL.k / CONTROL_TERMINAL.k vira Circuit.k / Control.k (como na paleta)
const nomeTerm = (n) => String(n).replace(/^([A-Z]+)_TERMINAL\.(\d+)$/, (_, a, k) => a[0] + a.slice(1).toLowerCase() + "." + k);
const ladoTxt = (l) => { const k = "simu.lado_" + l; return maisimI18n.tem(k) ? tr(k) : String(l); };   // e, d, c, b
function resumoBornes(b) {                              // quantos bornes em cada lado (cabe um por quadrado) e os que caíram juntos
  const [bx, by] = b.tamanho, n = (l) => b.terminais.filter((t) => t.lado === l).length;
  const juntos = [...new Set(b.terminais.filter((t) => t.junto).map((t) => [t.interno, ...t.junto].sort().join(" e ")))];
  return tr("simu.bornes_resumo", { e: n("e"), d: n("d"), c: n("c"), b: n("b"), bx, by })
    + (juntos.length ? " " + tr("simu.bornes_juntos_html", { cor: COR.erro, lista: juntos.join("; ") }) : "");
}
function infoTerminal(e) {                              // o borne deste terminal no bloco
  const b = blocoDaFolha(folhaAtual), t = b && b.terminais.find((x) => x.interno === e.nome);
  if (!t) return escT(descrTipo("TERM"));
  return tr(t.rotulo ? "simu.term_info_rot_html" : "simu.term_info_html", { lado: ladoTxt(t.lado), bloco: nomeSub(b.nome), rot: t.rotulo || "" })
    + (t.junto ? " " + tr("simu.term_junto_html", { cor: COR.erro, lista: t.junto.join(", ") }) : "");
}
// depois de pôr ou mover um terminal de SM: onde o borne ficou (o servidor diz)
const textoTerminal = (t) => " → " + tr(t.deslizou ? "simu.term_onde_deslizou"
  : t.pedido[0] !== t.ponto[0] || t.pedido[1] !== t.ponto[1] ? "simu.term_onde_encostou" : "simu.term_onde", { lado: t.lado, ponto: t.ponto });
// o nome para o Gecko: dentro de um SM, SUBCIRCUIT.k#nome — pela folha onde o componente ESTÁ (não pela aberta: um painel
// que ficou de outra folha mandaria SUBCIRCUIT.1#SUBCIRCUIT.1); procura pelo identificador, que sobrevive a um estado novo
function folhaDe(e) {
  for (const [k, f] of Object.entries(dados.folhas)) if (f.elementos.some((x) => x === e || (e.uid && x.uid === e.uid))) return k;
  return folhaAtual;
}
const qualificado = (e) => { const f = folhaDe(e); return f === "0" ? e.nome : `${dados.folhas[f].nome}#${e.nome}`; };
const selecionado = () => dados && ed.sel ? dados.folhas[folhaAtual].elementos.find((e) => e.nome === ed.sel) : null;
// a conexão com o servidor pode cair no caminho (a ponte Windows ↔ WSL deixa uma conexão morta, sem rastro): o pedido é
// repetido uma vez. A mudança (POST) vai com uma etiqueta única (X-MaiSim-Pedido): se o primeiro chegou e só a resposta se
// perdeu, o servidor devolve a mesma resposta sem fazer a mudança de novo. Sem conexão, a faixa "sem conexão" aparece
const etiqueta = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 12));
// o servidor pede confirmação (sobrescrever): pelo código, não pelo texto (o texto muda com o idioma)
// (um servidor de antes, ainda não reiniciado, manda só o texto: aceita também, até ele reiniciar)
const pedeConfirmar = (e) => !!(e && e.dados && (e.dados.codigo === "confirmar" || /; confirme para sobrescrever/.test(e.message)));   // i18n-ok
const perguntaDe = (e) => (e.dados && e.dados.pergunta) || e.message.replace(/; confirme.*$/, ".");   // i18n-ok: o servidor de antes
async function api(rota, corpo, perguntou = false) {
  const id = corpo ? etiqueta() : null;
  let r;
  for (let tentativa = 0; ; tentativa++) {
    try { r = await fetch(rota, corpo ? { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim-Pedido": id }, body: JSON.stringify(corpo) } : {}); break; }
    catch (e) {
      if (tentativa === 0) { await new Promise((ok) => setTimeout(ok, corpo ? 600 : 400)); continue; }
      avisoRede(true);
      throw new Error(tr(corpo ? "simu.rede_caiu_post" : "simu.rede_caiu_get"));
    }
  }
  avisoRede(false);
  let j; try { j = await r.json(); } catch (e) { throw new Error(tr("simu.resposta_invalida", { status: r.status })); }
  // o Gecko foi reiniciado e o servidor o refez (reabriu o arquivo ou limpou a folha): o pedido não foi feito, e o desenho relê
  // o estado (quem pediu mostra a mensagem do erro, como sempre)
  if (!r.ok && j && j.codigo === "gecko_novo") setTimeout(() => circuitoMudou({ sujo: false }), 0);
  // o código de controle de outra pessoa (um compartilhado) ainda não confirmado nesta versão: pergunta e, confirmado, repete
  // o pedido (com outra etiqueta: a resposta guardada desta é a recusa). Uma vez só: se recusar de novo, vai o erro
  if (!r.ok && j && j.codigo === "confirmar_controle" && corpo && !perguntou) { await confirmaControleDeFora(j); return api(rota, corpo, true); }
  if (!r.ok) { const er = new Error(j.erro || r.statusText); er.dados = j; throw er; }   // dados: o resto da resposta (ex.: conflito)
  if (j && j.aviso_gecko) setTimeout(() => msg(j.aviso_gecko, "erro"), 80);   // a vigia fechou uma janela de erro do Gecko: depois do "ok"
  return j;
}
// "Rodar o código" de outra pessoa: a pergunta (uma por vez: dois pedidos juntos esperam a mesma) e a confirmação ao
// servidor (com o X-MaiSim). Cancelar: o erro "não rodou" para quem pediu
let ctlForaPergunta = null;
async function confirmaControleDeFora(j) {
  const dono = j.dono || "?";
  if (!ctlForaPergunta || ctlForaPergunta.digital !== j.digital) {
    const p = (async () => {
      if (!(await confirma(escT(tr("simu.ctl_fora_titulo")), escT(tr("simu.ctl_fora_texto", { dono })), escT(tr("simu.ctl_fora_rodar"))))) return false;
      const r = await fetch("editor/controle/confiar", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" },
        body: JSON.stringify({ digital: j.digital }) });
      const k = await r.json().catch(() => null);
      if (!r.ok) throw new Error((k && k.erro) || r.statusText);
      return true;
    })();
    ctlForaPergunta = { digital: j.digital, p };
    p.catch(() => {}).finally(() => { if (ctlForaPergunta && ctlForaPergunta.p === p) ctlForaPergunta = null; });
  }
  if (!(await ctlForaPergunta.p)) throw new Error(tr("simu.ctl_fora_cancelado", { dono }));
}
// a faixa "sem conexão com o MaiSim": aparece quando um pedido não passa nem repetido; "testar de novo" (e a cada 5 s, sozinha)
// pergunta ao servidor; com resposta, some
let redeTimer = 0;
function avisoRede(fora) {
  let f = document.getElementById("rede-aviso");
  if (!fora) { if (f && f.style.display !== "none") { f.style.display = "none"; clearInterval(redeTimer); redeTimer = 0; msg(tr("simu.rede_voltou"), "ok"); } return; }
  if (!f) {
    f = document.createElement("div"); f.id = "rede-aviso"; f.setAttribute("role", "alert");
    f.innerHTML = `<b>${escT(tr("simu.rede_sem"))}</b> <span>${escT(tr("simu.rede_ponte"))}</span>
      <button type="button">${escT(tr("simu.rede_testar"))}</button><small></small>`;
    document.body.appendChild(f);
    f.querySelector("button").onclick = () => testaRede(true);
  }
  f.style.display = ""; f.querySelector("small").textContent = "";
  if (!redeTimer) redeTimer = setInterval(() => testaRede(false), 5000);
}
async function testaRede(clicou) {
  const f = document.getElementById("rede-aviso"); if (!f) return;
  try { const r = await fetch("editor/rodada", { cache: "no-store" }); if (!r.ok) throw new Error(r.status); avisoRede(false); }
  catch (e) { if (clicou) f.querySelector("small").innerHTML = tr("simu.rede_ainda_html"); }
}
function textosRede() {                                // o idioma mudou com a faixa aberta (o "ainda sem resposta" sai: vem no próximo clique)
  const f = document.getElementById("rede-aviso"); if (!f) return;
  f.querySelector("b").textContent = tr("simu.rede_sem"); f.querySelector("span").textContent = tr("simu.rede_ponte");
  f.querySelector("button").textContent = tr("simu.rede_testar"); f.querySelector("small").textContent = "";
}
// desfazer (Ctrl+Z): o servidor guarda o estado de antes de cada mudança (até 20) e o Gecko reabre o último
function botaoDesfazer() {
  const d = dados && dados.desfazer, n = d ? d.n : 0;
  return `<button id="bt-desfazer" ${n ? "" : "disabled"} title="${escT(n ? tr("simu.t_desfaz", { ultimo: d.ultimo, n }) : tr("simu.nada_desfazer"))}">${escT(tr("simu.bt_desfazer"))}</button>`;
}
async function desfazer() {
  // a conexão começada sai antes do histórico: num circuito sem nada para desfazer, Ctrl+Z também desiste dela
  if (ed.ligado && ed.fio.modo && ed.fio.cantos.length) { const solto = ed.fio.solto; largaFio(); if (solto) msg(tr("simu.fio_solto_desfeito")); return; }
  if (!ed.ligado || !(dados && dados.desfazer && dados.desfazer.n)) { if (ed.ligado) msg(tr("simu.nada_desfazer")); return; }
  msg(tr("simu.desfazendo"));
  try { const j = await api("editor/desfazer", {}); ed.sel = null; ed.fioSel = null; novoEstado(j); msg(tr("simu.desfeito", { o: j.desfeito }), "ok"); }
  catch (e) { msg(e.message, "erro"); }
}
document.addEventListener("click", (ev) => { if (ev.target.closest && ev.target.closest("#bt-desfazer")) desfazer(); });
function novoEstado(j) { const fol = folhaAtual; dados = j; if (!dados.folhas[fol]) folhaAtual = "0"; marcaSujo(true);
  // um fio da seleção que foi cortado: os pedaços continuam nela (o próximo arrasto do grupo leva todos)
  for (const [antes, fica] of (j.fios_trocados || {})[folhaAtual] || []) if (ed.multiFios.delete(JSON.stringify(antes))) fica.forEach((p) => ed.multiFios.add(JSON.stringify(p)));
  desenha(); if (semNada()) aplicaVer(); mostraProps(); avisa("circuito", { arq: ed.abertoSel, sujo: true });
  if (typeof ligacoesMudaram === "function") ligacoesMudaram();
  // a peça que acabou de cortar um fio e saiu dali: ele voltou a ficar inteiro
  if (j.refeitos && j.refeitos.length) setTimeout(() => msg(tr("simu.refez", { n: j.refeitos.length, lista: j.refeitos.join(", ") }), "ok"), 0);
  // o servidor cortou o fio debaixo de uma peça posta em cima dele (ou de um fio passado por cima dela): diz qual, depois do "ok"
  if (j.cortados && j.cortados.length) setTimeout(() => msg(tr(!j.cortados.some((c) => c.fio) ? "simu.separou" : j.cortados.some((c) => c.no) ? "simu.cortou_no" : "simu.cortou",
    { n: j.cortados.length, lista: [...new Set(j.cortados.map((c) => c.nome))].join(", "), no: [...new Set(j.cortados.map((c) => c.no).filter(Boolean))].join(", ") }), "ok"), 0);
  if (j.renomeados && j.renomeados.length) setTimeout(() => perguntaRenomes(j.renomeados), 120); }   // depois do "ok" de quem pediu
// um sinal que o controle usa mudou de nome (Marcelo, 19/10: "quando a gente muda uma variável de nome e ela está sendo usada
// em algum código, tem como mudar todos os lugares? ou pelo menos alertar num modal e confirmar"): o servidor diz quais e
// onde; renomear no controle também (o nome entre aspas no código, os cartões, as atuações, os acionamentos), deixar como
// está, ou desfazer a mudança do circuito
let perguntandoRenomes = false;
async function perguntaRenomes(ren) {
  if (perguntandoRenomes) return;
  perguntandoRenomes = true;
  try {
    const MAX = 8, onde = (u) => [...new Set(u.map((x) => x.onde))], n = ren.length, nUsos = ren.reduce((s_, r_) => s_ + r_.usos.length, 0);
    const lista = ren.slice(0, MAX).map((r_) => `<li><code>${escT(r_.de)}</code> → <code>${escT(r_.para)}</code> <small>${onde(r_.usos).map(escT).join(", ")}</small></li>`).join("")
      + (n > MAX ? `<li>${escT(tr("simu.ren_mais", { n: n - MAX }))}</li>` : "");
    const r = await modal({ titulo: escT(tr("simu.ren_titulo", { n })),
      texto: escT(tr("simu.ren_texto", { n, lugares: tr("simu.ren_lugares", { n: nUsos }) })),
      html: `<ul class="m-renomes">${lista}</ul><p class="m-dica">${tr("simu.ren_dica_html")}</p>`,
      ok: escT(tr("simu.ren_ok")), cancelar: escT(tr("simu.ren_deixar")), extra: [{ rotulo: escT(tr("simu.ren_desfazer")), valor: "desfazer" }], largo: true });
    if (r && r._botao === "desfazer") { await desfazer(); return; }
    if (!r) { msg(tr("simu.ren_ficou", { n, lista: ren.map((x) => x.de).slice(0, 3).join(", ") + (n > 3 ? "…" : "") }), "erro"); return; }
    if (typeof guardaControle === "function" && ctl.carregado) await guardaControle();   // o que está no editor de código vai antes
    const j = await api("editor/controle/renomeia", { pares: ren.map((x) => [x.de, x.para]) });
    if (typeof recarregaControle === "function") await recarregaControle();
    msg(tr(n > 3 ? "simu.ren_feito_mais" : "simu.ren_feito", { pares: ren.slice(0, 3).map((x) => `${x.de} → ${x.para}`).join(", "), mais: n - 3,
      trocas: tr("simu.n_trocas", { n: j.trocas }) }), "ok");
  } catch (e) { msg(e.message, "erro"); }
  finally { perguntandoRenomes = false; }
}
async function pede(op, args, ok) {
  msg(tr("simu.aplicando"));
  const fs = op === "SETG" ? [folhaAtual] : alvos();            // dentro de um subcircuito: ele só, ou todos os iguais
  ok += nosSMs(fs);
  try {
    let j;
    if (fs.length > 1) {
      const pre = dados.folhas[folhaAtual].nome + "#", troca = (k, a, i) => i === 0 && String(a).startsWith(pre) ? dados.folhas[k].nome + "#" + String(a).slice(pre.length) : a;
      j = await api("editor/cmds", { cmds: fs.map((k) => ({ op, args: args.map((a, i) => troca(k, a, i)) })), descr: ok });
    } else j = await api("editor/cmd", { op, args, descr: ok });
    novoEstado(j); ok += abriuEspaco(j);
    if (j.terminal) ok += textoTerminal(j.terminal);
    if (j.terminal && !j.terminal.ok) msg(`${ok} — ${j.terminal.aviso}`, "erro"); else msg(ok, "ok");
    if (op === "DELETE") seleciona(null); if (op === "RENAME") { ed.sel = args[1]; desenha(); mostraProps(); }
  } catch (e) {
    msg(e.message, "erro");
    if (fs.length > 1) try { novoEstado(await api("editor/estado")); } catch (_) { /* fica o desenho de antes */ }
    desenha();
  }
}
// ---------------------------------------------------------------- SMs iguais: no Gecko cada SM é uma cópia independente; dentro de
// um SM, o editor aplica a mesma mudança em todos os SMs com a mesma estrutura (elementos: nome, tipo, posição, orientação;
// conexões), ou só neste, se você desmarcar. As variáveis $ valem para todos os componentes que as usam, em qualquer caso.
function foraDaFolha(p) {                            // a folha de um SM tem tamanho fixo: fora dela, o Gecko encostaria na borda
  const t = dados.folhas[folhaAtual].tamanho;
  if (!t || (p[0] >= 1 && p[1] >= 1 && p[0] <= t[0] - 1 && p[1] <= t[1] - 1)) return false;   // o Gecko põe em 1 o que vier menor
  msg(tr("simu.fora_folha", { p, sm: nomeSM(folhaAtual), x: t[0] - 1, y: t[1] - 1 }), "erro"); return true;
}
function assinaturaFolha(f) {
  return JSON.stringify([f.elementos.map((e) => JSON.stringify([e.nome, e.tipo, e.x, e.y, e.dir, e.ci || ""])).sort(), f.fios.map((w) => JSON.stringify([w.dom, w.pts])).sort()]);
}
function iguaisA(f) {                                  // a folha f primeiro, depois as iguais a ela (em ordem de número)
  const a = assinaturaFolha(dados.folhas[f]), num = (k) => +(dados.folhas[k].nome.match(/\d+$/) || [0])[0];
  return [f].concat(Object.keys(dados.folhas).filter((k) => k !== "0" && k !== f && assinaturaFolha(dados.folhas[k]) === a).sort((x, y) => num(x) - num(y)));
}
const smsIguais = () => naFolhaPrincipal() ? ["0"] : iguaisA(folhaAtual);
const alvos = () => naFolhaPrincipal() || !ed.todos ? [folhaAtual] : smsIguais();
// o tamanho do bloco e da folha (Marcelo, 19/10: "se eles são iguais, tem que respeitar o tamanho quando muda"): fica na folha de
// cima, no bloco; com "mudar os N juntos", vale para todos os iguais, num passo do desfazer. "Igualar a este" acerta os que
// ficaram diferentes antes disso
const TAMANHO = { BlockSizeX: (b) => b.tamanho[0], BlockSizeY: (b) => b.tamanho[1],
  SheetSizeX: (b) => dados.folhas[b.uid].tamanho[0], SheetSizeY: (b) => dados.folhas[b.uid].tamanho[1] };
const iguaisDoBloco = (e) => e.tipo === "SUBCIRCUIT" && dados.folhas[e.uid] ? iguaisA(e.uid).map(blocoDaFolha).filter(Boolean) : [e];
const txtTamanho = (b) => tr("simu.txt_tamanho", { bx: b.tamanho[0], by: b.tamanho[1], f: dados.folhas[b.uid].tamanho.join(" × ") });
async function mudaTamanho(e, mudas, descr, todos = ed.todos) {       // mudas: [[parâmetro, valor], …]
  const bs = todos ? iguaisDoBloco(e) : [e];
  const setp = (p) => p.replace(/^Block/, "block");       // blockSizeX: o nome que o servidor confere (bornes) e reabre
  const cmds = bs.flatMap((b) => mudas.filter(([p, v]) => TAMANHO[p](b) !== v).map(([p, v]) => ({ op: "SETP", args: [qualificado(b), setp(p), v] })));
  if (!cmds.length) { msg(tr("simu.ja_esta", { descr }), "ok"); mostraProps(); return; }
  if (bs.length > 1) descr += " " + tr("simu.nos_iguais", { n: bs.length });
  msg(tr("simu.aplicando"));
  try { novoEstado(await api(cmds.length > 1 ? "editor/cmds" : "editor/cmd", cmds.length > 1 ? { cmds, descr } : Object.assign({ descr }, cmds[0]))); msg(descr, "ok"); }
  catch (err) { msg(err.message, "erro"); try { novoEstado(await api("editor/estado")); } catch (_) { mostraProps(); } }
}
function caixaIguais(e) {                              // no painel do bloco, na folha de cima
  const bs = iguaisDoBloco(e);
  if (bs.length < 2) return "";
  const dif = bs.slice(1).filter((b) => txtTamanho(b) !== txtTamanho(e));
  return `<label class="p-juntos" title="${escT(tr("simu.t_juntos_bloco"))}"><input type="checkbox" id="p-juntos" ${ed.todos ? "checked" : ""}> ${escT(tr("simu.mudar_iguais", { n: bs.length }))}</label>
    <div class="aviso">${escT(ed.todos ? tr("simu.tam_vale", { n: bs.length, lista: bs.map((b) => nomeSub(b.nome)).join(", ") }) : tr("simu.tam_so", { nome: nomeSub(e.nome) }))}${dif.length
      ? `<div class="p-dif">${dif.map((b) => escT(tr("simu.esta_com", { nome: nomeSub(b.nome), tam: txtTamanho(b) }))).join("; ")} <button id="p-iguala" title="${escT(tr("simu.t_iguala", { tam: txtTamanho(e), n: bs.length }))}">${escT(tr("simu.iguala"))}</button></div>` : ""}</div>`;
}
const nomeSM = (k) => nomeSub(dados.folhas[k].nome);
const nosSMs = (fs) => fs.length > 1 ? " " + tr("simu.nos_iguais", { n: fs.length }) : (naFolhaPrincipal() ? "" : " " + tr("simu.so_no", { sm: nomeSM(folhaAtual) }));
function textoAlvos() {
  const n = smsIguais().length, sm = nomeSM(folhaAtual);
  if (n === 1) return tr("simu.alvo_unico_html", { sm });
  return tr(ed.todos ? "simu.alvo_todos_html" : "simu.alvo_so_html", { n, sm, m: n - 1 });
}
function faixaSM() {                                   // a faixa no alto da folha de um SM, em edição
  const fx = $("faixa-sm");
  if (!ed.ligado || naFolhaPrincipal() || !dados) { fx.style.display = "none"; return; }
  const n = smsIguais().length, sm = nomeSM(folhaAtual);
  fx.style.display = "block";
  fx.innerHTML = n > 1
    ? `${tr("simu.faixa_igual_html", { sm, m: n - 1 })} <label><input type="checkbox" id="ck-todos" ${ed.todos ? "checked" : ""}> ${escT(tr("simu.mudar_n_juntos", { n }))}</label>
       <span class="sub-faixa">${escT(ed.todos ? tr("simu.faixa_copia") : tr("simu.faixa_so", { sm }))} · ${escT(tr("simu.faixa_vars"))}</span>`
    : `${tr("simu.faixa_unico_html", { sm })} <span class="sub-faixa">${escT(tr("simu.faixa_vars"))}</span>`;
  const b = blocoDaFolha(folhaAtual), juntos = b ? [...new Set(b.terminais.filter((t) => t.junto).map((t) => [t.interno, ...t.junto].sort().join(" e ")))] : [];
  if (juntos.length) fx.innerHTML += `<span class="sub-faixa" style="color:${COR.erro}">${escT(tr("simu.faixa_juntos", { lista: juntos.join("; ") }))}</span>`;
  const ck = $("ck-todos"); if (ck) ck.onchange = () => { ed.todos = ck.checked; faixaSM(); mostraProps(); };
}
// mudanças não salvas (o servidor diz o quê: circuito, controle, cores): pergunta o que fazer. Devolve o modo para repetir o
// pedido ("manter", "salvar", "descartar"), "salvou" (salvar como… já gravou: repetir sem modo) ou null (cancelado).
// O foco começa na opção que guarda (nunca em descartar): Enter não joga trabalho fora.
async function perguntaNaoSalvo(e, acao) {
  const c = e.dados && e.dados.conflito ? e.dados : null; if (!c) throw e;
  // acao: "abrir", "criar" ou "fechar" (um texto inteiro por ação: simu.ns_*_abrir…)
  const nome = (c.aberto || "").split("/").pop() || tr("simu.o_circuito_novo");
  const extra = c.mesmo ? [{ rotulo: escT(tr("simu.ns_manter")), valor: "manter", classe: "primario" }]
    : c.salvavel ? [{ rotulo: tr("simu.ns_salvar_" + acao + "_html", { nome }), valor: "salvar", classe: "primario" }]
    : [{ rotulo: escT(tr("simu.ns_salvar_como_" + acao)), valor: "salvar_como", classe: "primario" }];
  const r = await modal({ titulo: escT(tr(c.mesmo ? "simu.ns_titulo_mesmo" : "simu.ns_titulo")),
    texto: `${escT(e.message)}.${c.mesmo ? tr("simu.ns_mesmo_html") : ""}`,
    ok: escT(tr(c.mesmo ? "simu.descartar" : "simu.ns_descartar_" + acao)), perigo: true, extra, largo: true, foco: ".m-extra" });
  if (!r) return null;
  if (r._botao === "salvar_como") return (await salvarComo()) ? "salvou" : null;
  return r._botao || "descartar";
}
// o cadeado (aberto: editando, o padrão; fechado: só ver) — a escolha fica no navegador
function poeCadeado(on) { $("bt-editar").classList.toggle("ativo", on); $("bt-editar").title = tr(on ? "simu.t_cadeado_aberto" : "simu.t_cadeado_fechado"); }
// a edição sendo ligada ou desligada (o abrir no servidor ainda indo): quem só pode seguir com o circuito aberto de verdade no
// editor do servidor espera por ela (o celular conta o circuito como aberto; uma peça posta antes ia para o circuito de antes)
// a página recarregada no meio da simulação deste circuito: abrir seria recusado (a rodada anda), e o editor já está com ele
async function jaRodando(alvo) {
  try {
    if (!["preparando", "rodando", "pausada"].includes((await api("editor/rodada")).estado) || (await api("editor/aberto")).aberto !== alvo) return null;
    const j = await api("editor/estado"); return j && j.editor && j.arq === alvo ? Object.assign(j, { mantido: (await api("editor/pendente")).pendente }) : null;
  } catch (e) { return null; }                           // o abrir diz o que houve
}
function liga(on) { const p = ligaJa(on); ed.ligando = p; return p; }
async function ligaJa(on) {
  ed.ligado = on; document.body.classList.toggle("editando", on); poeCadeado(on);
  if (on) document.body.classList.remove("ctl-de-outro");   // (ao fechar, o carrega() confere; se o abrir falhar, o catch)
  if (ed.fio.modo) modoFio(false);
  if (ed.conector) modoConector(false);
  seleciona(null); escolhe(null);
  if (!on) {
    if (ed.novo && !(await confirma(escT(tr("simu.novo_nao_salvo")), tr("simu.sair_descarta_html", { nome: ed.novo }), escT(tr("simu.sair_sem_salvar")), true))) {
      ed.ligado = true; document.body.classList.add("editando"); poeCadeado(true); return; }
    if (ed.novo) { ed.novo = null; await recarregaModelos(); }
    msg(""); if (!$("sel-modelo").value) { desenha(); return; }   // fechado: nada a ler
    return carrega($("sel-modelo").value);
  }
  if (!ed.catalogo) { ed.catalogo = await (await fetch("static/catalogo.json")).json();
    const med = ed.catalogo.abas.find((a) => a.aba === "Measure"); if (med) med.itens.unshift(TAG_ITEM);   // a tag do MaiSim, junto dos medidores
    // "rotulo" (catalogo_gecko.py, ROTULOS): o nome do MaiSim nos dois idiomas no lugar do do Gecko, como o da tag
    ed.catalogo.abas.forEach((a) => a.itens.forEach((i) => { if (i.rotulo) { i.gecko = i.nome; Object.defineProperty(i, "nome", { get: () => tr(i.rotulo) }); } }));   // gecko: na busca e na dica
    desenhaPaleta(); carregaBiblioteca(); carregaCIs(); }
  if ($("sel-modelo").value === NOVO || !$("sel-modelo").value) return;   // novo, ou fechado: nada a abrir
  msg(tr("simu.abrindo"));
  try {
    let j; const alvo = $("sel-modelo").value;
    try { j = await jaRodando(alvo) || await api("editor/abrir", { arq: alvo }); }
    catch (e) {
      const modo = await perguntaNaoSalvo(e, "abrir");
      if (!modo) {                                       // cancelou: tudo fica como estava (o Gecko e a lista no modelo aberto)
        if (ed.abertoSel && ed.abertoSel !== alvo) { $("sel-modelo").value = ed.abertoSel; mostraModelo(); }
        if (ed.abertoSel && dados && dados.editor) { msg(tr("simu.abrir_cancelado_fica"), ""); return; }
        throw new Error(tr("simu.abrir_cancelado"));
      }
      if (modo === "salvou") { $("sel-modelo").value = alvo; mostraModelo(); }
      j = await api("editor/abrir", modo === "salvou" ? { arq: alvo } : { arq: alvo, modo });
    }
    if (ed.abertoSel !== alvo) esqueceVivos();
    ed.abertoSel = alvo; lembraModelo(alvo);
    folhaAtual = "0"; dados = j; marcaSujo(!!j.mantido); desenha(); ajusta();
    const sm = usaSimulacaoDoArquivo(j);
    msg(tr("simu.aberto", { arq: j.arq }) + (sm ? ` · ${sm}` : ""), "ok");
    if (typeof recarregaControle === "function") recarregaControle();
    avisa("circuito", { arq: alvo, outro: true, sujo: ed.sujo });
  }
  catch (e) {
    // recusado antes de mexer em qualquer coisa (o controle passa dos limites): o motivo inteiro numa janela (no alto ele saía
    // cortado) e, com outro circuito aberto no editor, a página volta a ele, em vez de mostrar o nome do que não abriu
    const recusado = e.dados && e.dados.codigo === "controle_limite", era = ed.abertoSel;
    if (recusado) modal({ titulo: escT(tr("simu.abrir_recusado")), texto: escT(e.message), cancelar: "" });
    if (recusado && era && era !== NOVO && era !== $("sel-modelo").value && dados && dados.editor) {
      $("sel-modelo").value = era; mostraModelo(); msg(tr("simu.abrir_recusado_fica"), ""); }
    else { msg(e.message, "erro"); ed.ligado = false; document.body.classList.remove("editando"); poeCadeado(false); confereControleDoCircuito(); }
  }
  setTimeout(() => dados && ajusta(), 50);
}
// a integração no Gecko (o solverType do .ipes): 0 Euler implícito, 1 trapézio, 2 Gear (BDF2). É do circuito, como uma
// variável global: trocar no ⚙ vale na hora (o servidor reescreve a linha e o Gecko reabre; Ctrl+Z desfaz, Salvar grava)
const SOLVERS = ["0", "1", "2"];
// o Δt e o tempo final do arquivo aberto (o Gecko guarda os da última rodada) passam a ser os da simulação quando o modelo
// muda: um modelo feito para Δt = 1 µs não roda com o Δt que sobrou de outro. Reabrir o mesmo modelo (entrar na edição de
// novo) não mexe no que o usuário escolheu em Parâmetros da simulação. A integração do arquivo vem junto (a mensagem só a
// diz quando não é o Euler implícito, o padrão do Gecko)
function usaSimulacaoDoArquivo(j) {
  const s = j && j.simulacao, comDt = !!s && s.dt > 0 && s.tfim > 0, comSolver = !!s && SOLVERS.includes(String(s.solver));
  if (!s || (!comDt && !comSolver) || sim.par.modelo === j.arq) return "";
  if (comDt) { const I = intervaloAmostra();             // a amostra do scope fica a cada o mesmo tempo (o número acompanha o tfim)
    sim.par.dt = String(s.dt); sim.par.tfim = String(s.tfim); sim.par.amostra = String(I); sim.par.amostras = String(amostrasDe(s.tfim, I)); }
  sim.par.modelo = j.arq;
  try { localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); } catch (e) { /* ok */ }
  return [comDt ? tr("simu.sim_do_arquivo", { dt: si(s.dt, "s"), tfim: si(s.tfim, "s") }) : "",
          comSolver && String(s.solver) !== "0" ? tr("simu.solver_do_arquivo", { nome: tr(`simu.solver_${s.solver}`) }) : ""].filter(Boolean).join(" · ");
}
// o nome da aba da paleta no idioma da página (o do catálogo do Gecko, sem tradução: como vem)
const nomeAba = (a) => { const k = "simu.aba." + a; return maisimI18n.tem(k) ? tr(k) : a; };
// a dica de um item: o nome (com o do Gecko entre parênteses, quando é outro), o tipo e, nos blocos de controle, o que ele faz
const tituloItem = (i) => tr("simu.t_item", { nome: i.gecko && i.gecko !== i.nome ? `${i.nome} (${i.gecko})` : i.nome, typ: i.typ, dom: i.dom })
  + (i.dom === "CONTROL" && ajudaTipo(i.id) ? "\n" + ajudaTipo(i.id) : "");
// a aba dos medidores vira o botão "Medição", fixo na linha toda embaixo do Conector (Marcelo 14/12): fora da fileira das abas
const ABA_MEDICAO = "Measure";
// o que se mexe (ou acende) com a simulação rodando, numa aba só: a chave, o botão, o LED e o potenciômetro (Marcelo, 21/12: "vc
// não criou o potenciômetro e as chaves?" — o potenciômetro estava no meio dos chips, na aba CI)
const ABA_AO_VIVO = "ao_vivo", AO_VIVO = ["CHAVE", "BOTAO", "LED", "RVAR", "POT"];
// a mesma peça com 2 pinos: não entra na lista (Marcelo, 23/12: "ele ser só potenciômetro"); vem das propriedades do Potenciômetro
const SO_PELAS_PROPS = ["RVAR"];
// o nome de uma peça para mostrar: o dos chips é o número deles; o da chave, do botão, do LED e do potenciômetro, no idioma
const nomeCI = (id) => (maisimI18n.tem(`simu.ci.${id}.nome`) ? tr(`simu.ci.${id}.nome`) : id);
function desenhaPaleta() {
  const c = { abas: ed.catalogo.abas.concat([{ aba: ABA_AO_VIVO, itens: (ed.cis || []).filter((i) => AO_VIVO.includes(i.ci)) },
    { aba: "CI", itens: (ed.cis || []).filter((i) => !AO_VIVO.includes(i.ci)) }, { aba: tr("simu.aba_biblioteca"), itens: ed.lib }]) }, q = $("busca").value.trim().toLowerCase();
  // a aba com tudo "oculto" (a Reluctance) não aparece; o índice das outras fica o mesmo (ed.aba)
  const vazia = (a) => a.itens.length && a.itens.every((i) => i.oculto);
  if (vazia(c.abas[ed.aba] || { itens: [] })) ed.aba = 0;
  const kMed = c.abas.findIndex((a) => a.aba === ABA_MEDICAO);
  $("bt-medicao").style.display = kMed < 0 ? "none" : "";
  $("bt-medicao").classList.toggle("ativo", kMed >= 0 && ed.aba === kMed && !q);
  $("bt-medicao").onclick = () => { ed.aba = kMed; $("busca").value = ""; desenhaPaleta(); };
  $("abas").innerHTML = c.abas.map((a, k) => vazia(a) || k === kMed ? "" : `<button data-k="${k}" data-aba="${escT(a.aba)}" class="${k === ed.aba && !q ? "ativo" : ""}">${escT(nomeAba(a.aba))}</button>`).join("");
  $("abas").querySelectorAll("button").forEach((b) => b.onclick = () => { ed.aba = +b.dataset.k; $("busca").value = ""; desenhaPaleta(); });
  const itens = (q ? c.abas.flatMap((a) => a.itens.map((i) => Object.assign({ aba: a.aba }, i))).filter((i) => `${i.nome} ${i.gecko || ""} ${i.id} ${PECAS[i.ci] ? i.info : ""}`.toLowerCase().includes(q))
                    : c.abas[ed.aba].itens).filter((i) => i.id !== "SCOPE" && !i.oculto);   // regra do MaiSim: medidor vai para o
  // /maisim/scope; "oculto": o que o MaiSim não oferece (catalogo_gecko.py, ESCONDIDOS) — um circuito que já o tem abre e roda
  $("itens").innerHTML = itens.map((i) => `<div class="item${ed.colocar && ed.colocar.id === i.id ? " ativo" : ""}${i.lib || i.ci ? " lib" : ""}" data-id="${escT(i.id)}" draggable="true"
    title="${escT(i.lib ? tr("simu.t_item_lib", { nome: i.nome, info: i.info }) : i.ci ? tr("simu.t_item_ci", { nome: i.nome, info: i.info }) : tituloItem(i))}">
    ${icone(i)}<span>${escT(i.nome)}</span>${(i.lib || i.ci) && i.info !== i.nome ? `<small>${escT(i.info)}</small>` : ""}</div>`).join("") ||
    (ed.aba === c.abas.length - 1 && !q ? `<div class="dica-paleta">${escT(tr("simu.lib_vazia"))}</div>` : `<i>${escT(tr("simu.nada"))}</i>`);
  const acha = (id) => c.abas.flatMap((a) => a.itens).find((i) => i.id === id);
  $("itens").querySelectorAll(".item").forEach((d) => {
    d.onclick = () => { const it = acha(d.dataset.id); escolhe(ed.colocar && ed.colocar.id === it.id ? null : it); };
    // arrastar: só marca o item (redesenhar a paleta aqui tiraria da página o item que está sendo arrastado e cancelaria o gesto)
    d.addEventListener("dragstart", (ev) => { const it = acha(d.dataset.id); if (ed.fio.modo) modoFio(false); if (ed.conector) modoConector(false);
      ed.colocar = it; document.body.classList.add("colocando"); d.classList.add("ativo");
      ev.dataTransfer.setData("text/plain", it.id); ev.dataTransfer.effectAllowed = "copy"; });
    d.addEventListener("dragend", (ev) => { if (ev.dataTransfer.dropEffect === "none" && ed.colocar) escolhe(null); });
  });
}
// arrastar da paleta para a folha (o mesmo que clicar no item e depois na folha)
$("svg").addEventListener("dragover", (ev) => { if (!ed.ligado || !ed.colocar) return; ev.preventDefault(); ev.dataTransfer.dropEffect = "copy";
  if (ed.fantasma) { const [gx, gy] = grade(ev); ed.fantasma.style.display = ""; ed.fantasma.setAttribute("transform", `translate(${gx * G},${gy * G})`); } });
$("svg").addEventListener("drop", (ev) => { if (!ed.ligado || !ed.colocar) return; ev.preventDefault(); coloca(ev); });
// a biblioteca de subcircuitos (simu/gecko/subcircuitos/): itens da aba "Biblioteca"
async function carregaBiblioteca() {
  try {
    const lst = await (await fetch("biblioteca")).json();
    ed.lib = lst.filter((b) => !b.erro).map((b) => ({ id: "LIB:" + b.nome, nome: b.nome, lib: true, arq: b.arq, typ: "subcircuito", dom: "biblioteca",
      get info() { return tr("simu.lib_info", { e: b.elementos, t: b.terminais.length }); } }));
  } catch (e) { ed.lib = []; }
  if (ed.catalogo) desenhaPaleta();
}
// a folha de dados de um CI do MaiSim, na gaveta (fechada até a pessoa abrir): a pinagem (o número de ci/ci.json e a função
// de simu.ci.<id>.pino.<nome>), como funciona, as equações, as faixas, o que o modelo representa e o que não representa, o
// custo na simulação e o botão do circuito de exemplo. Texto nosso, escrito a partir do datasheet (nada copiado dele)
const SECOES_CI = ["funcionamento", "equacoes", "faixas", "modelo", "nao_modela", "custo"];
function folhaDeDados(id) {
  const info = (ed.ciInfo || {})[id] || { pinos: {} }, k = (s) => `simu.ci.${id}.${s}`, tem = (s) => maisimI18n.tem(k(s));
  const lista = (s) => `<ul>${tr(k(s)).split("\n").map((l) => `<li>${escT(l)}</li>`).join("")}</ul>`;
  const pinos = Object.entries(info.pinos || {}).sort((a, b) => a[1] - b[1]);
  return `${tem("resumo") ? `<div class="aviso descr-bloco">${escT(tr(k("resumo")))}</div>` : ""}
    <details class="folha-ci" id="p-folha-ci"${ed.folhaCiAberta ? " open" : ""}><summary>${escT(tr("simu.ci.folha", { id: nomeCI(id) }))}</summary>
    <h5>${escT(tr("simu.ci.h_pinos"))}</h5><table class="pinos-ci"><thead><tr><th>${escT(tr("simu.ci.col_pino"))}</th><th>${escT(tr("simu.ci.col_nome"))}</th><th>${escT(tr("simu.ci.col_funcao"))}</th></tr></thead>
    <tbody>${pinos.map(([n, num]) => `<tr><td>${num}</td><td>${escT(n)}</td><td>${tem("pino." + n) ? escT(tr(k("pino." + n))) : ""}</td></tr>`).join("")}</tbody></table>
    ${SECOES_CI.filter(tem).map((s) => `<h5>${escT(tr("simu.ci.h_" + s))}</h5>${lista(s)}`).join("")}</details>
    ${info.exemplo ? `<div class="botoes"><button id="p-ci-exemplo" data-exemplo="${escT(info.exemplo)}">${escT(tr("simu.ci.abre_exemplo"))}</button></div>` : ""}`;
}
// o potenciômetro (o CI POT): o R e a posição do cursor, lidos do servidor (o rON das duas chaves de dentro) e escritos por
// editor/pot (com desfazer). Com a rodada andando o servidor recusa: a posição muda pelo controle ao vivo do painel Controle
async function camposPot(e, iR, iP, vez) {
  const folha = folhaAtual, q = `nome=${encodeURIComponent(e.nome)}&folha=${encodeURIComponent(folha)}`;
  let j;
  try { j = await api(`editor/pot?${q}`); } catch (er) { msg(er.message, "erro"); return; }
  if (ed.sel !== e.nome || vez !== vezProps) return;
  iR.value = j.R; iP.value = j.pos; iR.disabled = iP.disabled = simulando();   // com a rodada andando, só o controle ao vivo
  campoNumero(iR, { un: "Ω" }); campoNumero(iP);
  const muda = async (campo, i) => {
    const x = lerNumero(i.value);
    if (!Number.isFinite(x)) { if (i._confere) i._confere(true); msg(tr("simu.par_numero", { p: tr(campo === "R" ? "simu.pot.r" : "simu.pot.pos") }), "erro"); return; }
    try { await mudaPot(e.nome, folha, { [campo]: x }, tr(campo === "R" ? "simu.pot.d_r" : "simu.pot.d_pos", { nome: e.nome, v: campo === "R" ? si(x, "Ω") : `${x} %` })); }
    catch (er) { msg(er.message, "erro"); i.value = j[campo]; if (i._confere) i._confere(); }
  };
  iR.onchange = () => muda("R", iR); iP.onchange = () => muda("pos", iP);
}
// a mudança num potenciômetro (R, pos ou pinos): dentro de um subcircuito, nele só ou em todos os iguais, como as outras
async function mudaPot(nome, folha, campos, descr) {
  const fs = folha === folhaAtual ? alvos() : [folha]; descr += nosSMs(fs);
  const r = await api("editor/pot", { nome, folhas: fs, ...campos, descr }); novoEstado(r);
  if (r.aviso) msg(`${descr} — ${r.aviso}`, "erro"); else msg(descr, "ok");
}
async function mudaPinos(e, caixa) {                     // 3 pinos ou só 2 (o W ligado no B por dentro): a mesma peça, com o nome, o R e a posição
  caixa.disabled = true;
  try { await mudaPot(e.nome, folhaAtual, { pinos: caixa.checked ? 2 : 3 }, tr(caixa.checked ? "simu.pot.d_2p" : "simu.pot.d_3p", { nome: e.nome })); }
  catch (er) { caixa.checked = !caixa.checked; caixa.disabled = false; msg(er.message, "erro"); }
}
// abrir o circuito de exemplo do CI pela lista de circuitos (o mesmo caminho da troca de circuito: pergunta antes de perder
// o que não foi salvo)
function abreExemploCI(arq) {
  const sel = $("sel-modelo");
  if (![...sel.options].some((o) => o.value === arq)) { msg(tr("simu.ci.sem_exemplo"), "erro"); return; }
  sel.value = arq; sel.dispatchEvent(new Event("change"));
}
// os CIs do MaiSim (ci/<id>.ipes, entregues com o MaiSim; ci/ci.json): itens da aba "CI", antes da Biblioteca. O nome do
// chip é o número da peça (genérico, sem fabricante); o que ele é e a folha de dados vêm dos dicionários (simu.ci.<id>.*)
// o catálogo dos CIs (a pinagem e o exemplo de cada um): lido uma vez, ao abrir a página, também com o editor travado (Codex,
// #415: só no ligar, um circuito aberto só para ver ficava sem os números dos pinos); chegando, redesenha o que está aberto
async function carregaCIs() {
  if (!ed.ciCarga) ed.ciCarga = (async () => {
    try {
      const lst = (await (await fetch("ci")).json()).filter((c) => !c.erro);
      ed.ciInfo = Object.fromEntries(lst.map((c) => [c.id, c]));
      ed.cis = lst.map((c) => ({ id: "CI:" + c.id, ci: c.id, oculto: SO_PELAS_PROPS.includes(c.id), get nome() { return nomeCI(c.id); }, typ: "CI", dom: "ci", get info() { return tr(`simu.ci.${c.id}.descr`); } }));
    } catch (e) { ed.cis = []; ed.ciInfo = {}; ed.ciCarga = null; }   // (sem resposta: tenta de novo no próximo pedido)
    if (dados && dados.folhas && dados.folhas[folhaAtual]) desenha();
  })();
  await ed.ciCarga;
  if (ed.catalogo) desenhaPaleta();
}
function escolhe(item) {
  if (item && simulando()) { avisaTrava(); return; }
  if (item && ed.fio.modo) modoFio(false);
  if (item && ed.conector) modoConector(false);
  ed.colocar = item; document.body.classList.toggle("colocando", !!item);
  if (ed.fantasma) ed.fantasma.style.display = "none";
  if (ed.catalogo) desenhaPaleta();
  if (item) msg(tr("simu.clique_por", { nome: item.nome })); 
}
async function coloca(ev) {
  const [x, y] = grade(ev), base = (ed.colocar.id || "X").replace(/[^A-Za-z0-9_]/g, "_");
  if (foraDaFolha([x, y])) return;
  if (ed.colocar.lib) {                                 // subcircuito da biblioteca: o servidor copia para o circuito aberto
    const it = ed.colocar; escolhe(null); msg(tr("simu.trazendo_lib", { nome: it.nome }));
    const descr = tr("simu.d_lib", { nome: it.nome, x, y }) + (naFolhaPrincipal() ? "" : " " + tr("simu.so_no", { sm: nomeSM(folhaAtual) }));
    try { const j = await api("editor/biblioteca", { acao: "inserir", nome_lib: it.nome, x, y, folha: folhaAtual, descr });
      ed.sel = j.inserido; novoEstado(j);
      msg(`${descr}: ${nomeSub(j.inserido)}` + (j.globais_novas.length ? " · " + tr("simu.vars_novas", { lista: j.globais_novas.join(" ") }) : ""), "ok"); }
    catch (e) { msg(e.message, "erro"); }
    return;
  }
  if (ed.colocar.ci) {                                  // um CI do MaiSim: o servidor copia o subcircuito dele (nome U1, U2…)
    const it = ed.colocar; escolhe(null);
    const descr = (AO_VIVO.includes(it.ci) ? tr("simu.d_peca", { nome: it.nome, x, y }) : tr("simu.d_ci", { id: it.ci, x, y })) + (naFolhaPrincipal() ? "" : " " + tr("simu.so_no", { sm: nomeSM(folhaAtual) }));
    try { const j = await api("editor/ci", { acao: "inserir", id: it.ci, x, y, folha: folhaAtual, descr });
      ed.sel = j.inserido; novoEstado(j); msg(AO_VIVO.includes(it.ci) ? `${j.inserido}: ${tr(`simu.ci.${it.ci}.descr`)}` : `${descr}: ${j.inserido} · ${tr("simu.ci_ligue")}`, "ok"); }
    catch (e) { msg(e.message, "erro"); }
    return;
  }
  const usados = new Set(Object.values(dados.folhas).flatMap((f) => f.elementos.map((e) => e.nome)));
  let k = 1; while (usados.has(`${base}.${k}`)) k++;
  const nome = `${base}.${k}`, item = ed.colocar;
  escolhe(null); ed.sel = nome;
  if (item.id === "TAG") {
    const q = naFolhaPrincipal() ? nome : `${dados.folhas[folhaAtual].nome}#${nome}`, descr = tr("simu.d_tag", { nome, x, y, tag: `tag_${k}` });
    try { novoEstado(await api("editor/cmds", { cmds: [{ op: "CREATE", args: [q, x, y, "GAIN"] }, { op: "SETP", args: [q, "r0", 1] }, { op: "OUTNODE", args: [q, 0, `tag_${k}`] }], descr }));
      msg(descr + " · " + tr("simu.tag_ligue"), "ok"); } catch (er) { msg(er.message, "erro"); }
    return;
  }
  await pede("CREATE", [naFolhaPrincipal() ? nome : `${dados.folhas[folhaAtual].nome}#${nome}`, x, y, item.id], tr("simu.d_criado", { item: item.nome, nome, x, y }));
}
// a ferramenta conector (o label do PSIM, Marcelo 26/10; o botão "Conector" abaixo do "Fio", tecla C): clicar num borne ou num ponto
// de conexão abre ali mesmo um campo para o nome; com ele, um pedaço curto de conexão (2 quadrados, ou 1 se só ele cabe) sai
// do ponto para o lado livre, já com o nome, no domínio do ponto (potência, controle ou térmico): a outra ponta fica solta e a
// bandeirinha aparece sozinha. Um passo só no desfazer (editor/fio, a conexão nova com o rótulo); o nome passa pela regra do
// rótulo (o servidor confere de novo); repetido é o que liga. Esc no campo desiste do nome; fora dele, sai da ferramenta.
// W e C se excluem (ligar um desliga o outro), como o W e o item da paleta
function modoConector(on, quieto = false) {
  if (on && simulando()) { avisaTrava(); return; }
  if (on) { if (ed.fio.modo) modoFio(false); escolhe(null); ed.sel = null; ed.fioSel = null; mostraProps(); }
  ed.conector = on; ed.conectorSolto = false; document.body.classList.toggle("modo-conector", on); $("bt-conector").classList.toggle("ativo", on);
  if (!on) { const c = $("conector-nome"); if (c) c.remove(); }
  if (!quieto) msg(on ? tr("simu.modo_conector") : "");
  desenha();
}
async function poeConector(ev) {
  const p = grade(ev), dom = pontosDeLigacao().get(p.join(","));
  if (foraDaFolha(p)) return;
  if (!dom) { msg(tr("simu.conector_onde"), "erro"); return; }
  const cantos = caminhoConector(p);
  if (!cantos) { msg(tr("simu.conector_sem_lado"), "erro"); return; }
  // o nome do ponto em cada folha que vai receber o conector: num subcircuito com "os iguais juntos", outra folha igual
  // pode ter outro nome ali, e o conector ligaria os dois nós dela sem aviso
  const fs = alvos(), atuais = nomesNasFolhas(p, dom, fs);
  const nome = await nomeNoLugar(ev.clientX, ev.clientY, dom, nomeDoPonto(p, dom) || atuais[0] || "", atuais);
  if (!nome || !ed.conector) return;
  const descr = tr("simu.d_conector", { nome, x: p[0], y: p[1] }) + nosSMs(fs);
  msg(tr("simu.ligando"));
  try { novoEstado(await api("editor/fio", { acao: "novo", cantos, dom, rotulo: nome, folhas: fs, descr })); msg(descr, "ok"); }
  catch (e) { msg(e.message, "erro"); }
}
// o nome que o ponto p já tem no domínio dom: o da conexão clicada, o de outra conexão do mesmo nó ou o rótulo de um borne
// nele ("" se nenhum). O nó pela regra do Gecko (a ponta de uma conexão em qualquer ponto de outra liga; cruzar sem ponta,
// não), a partir das conexões que passam por p; os bornes em qualquer ponto delas (ou em p)
// os nomes que o ponto p já tem nas folhas fs (sem repetir; as que não têm nome ali não contam)
const nomesNasFolhas = (p, dom, fs) => [...new Set(fs.map((f) => nomeDoPonto(p, dom, f)).filter(Boolean))];
function nomeDoPonto(p, dom, folha = folhaAtual) {
  const f = dados.folhas[folha] || { fios: [], elementos: [] }, q = p.join(","), fios = f.fios.filter((w) => w.dom === dom);
  const pts = fios.map((w) => new Set(w.pts.map((r) => r.join(",")))), pontas = fios.map((w) => [w.pts[0].join(","), w.pts[w.pts.length - 1].join(",")]);
  const no = fios.map((_, k) => k).filter((k) => pts[k].has(q)), fila = no.slice();
  while (fila.length) { const k = fila.shift();
    fios.forEach((_, u) => { if (!no.includes(u) && (pontas[u].some((x) => pts[k].has(x)) || pontas[k].some((x) => pts[u].has(x)))) { no.push(u); fila.push(u); } }); }
  const lugar = new Set([q, ...no.flatMap((k) => [...pts[k]])]);
  const borne = f.elementos.flatMap((e) => (e.terminais || []).filter((t) => t.rotulo && domTerm(e, t) === dom && lugar.has(`${t.x},${t.y}`)).map((t) => t.rotulo));
  return [...no.map((k) => fios[k].rotulo).filter(Boolean), ...borne][0] || "";
}
// para onde sai o pedaço do conector, a partir do ponto p: o primeiro lado em que os passos não caem em conexão, borne,
// corpo de componente (a caixa dele e dos bornes) nem fora da folha. Primeiro o lado de fora do que já está ali (o
// componente do borne, ou a conexão de que p é a ponta), depois direita, baixo, esquerda e cima. null: nenhum lado livre
function caminhoConector(p) {
  const f = dados.folhas[folhaAtual], lig = pontosDeLigacao(), q = p.join(","), tam = f.tamanho;
  const caixas = f.elementos.filter((e) => e.tipo !== "SCOPE").map((e) => {
    const xs = [e.x, ...(e.terminais || []).map((t) => t.x)], ys = [e.y, ...(e.terminais || []).map((t) => t.y)];
    if (e.tipo === "SUBCIRCUIT" && e.tamanho) { xs.push(e.x - 0.5 + e.tamanho[0]); ys.push(e.y - 0.5 + e.tamanho[1]); }
    return [Math.min(...xs) - 0.5, Math.max(...xs) + 0.5, Math.min(...ys) - 0.5, Math.max(...ys) + 0.5]; });
  const ocupado = ([x, y]) => lig.has(`${x},${y}`) || x < 1 || y < 1 || (tam && (x > tam[0] - 1 || y > tam[1] - 1))
    || caixas.some(([a, b, c, d]) => x > a && x < b && y > c && y < d);
  const el = f.elementos.find((e) => e.tipo !== "SCOPE" && (e.terminais || []).some((t) => `${t.x},${t.y}` === q));
  const w = !el && f.fios.find((u) => u.pts.length > 1 && (u.pts[0].join(",") === q || u.pts[u.pts.length - 1].join(",") === q));
  const pref = el ? ladoBorne(el, el.terminais.find((t) => `${t.x},${t.y}` === q)) : w ? ladoPonta(w.pts, w.pts[0].join(",") !== q) : null;
  const DIR = { d: [1, 0], b: [0, 1], e: [-1, 0], c: [0, -1] }, ordem = [...new Set([pref, "d", "b", "e", "c"].filter(Boolean))];
  for (const n of [2, 1]) for (const k of ordem) {
    const [dx, dy] = DIR[k], passos = Array.from({ length: n }, (_, s) => [p[0] + dx * (s + 1), p[1] + dy * (s + 1)]);
    if (!passos.some(ocupado)) return [p, passos[n - 1]];
  }
  return null;
}
// o campo do nome do conector, junto do ponto clicado (cx, cy: na tela), com os nomes que já existem no domínio para
// escolher; já preenchido com o nome que o ponto tem (atual). Enter devolve o nome (conferido como o do rótulo do nó); outro
// nome num ponto que já tem um junta os dois nós: o MaiSim pergunta antes (cancelar volta ao campo). Esc ou sair do campo
// desiste (a ferramenta continua)
function nomeNoLugar(cx, cy, dom, atual = "", atuais = atual ? [atual] : []) {
  return new Promise((ok) => {
    const f = dados.folhas[folhaAtual];
    const nomes = [...new Set([...f.fios.filter((w) => w.dom === dom && w.rotulo).map((w) => w.rotulo),
      ...f.elementos.flatMap((e) => (e.terminais || []).filter((t) => t.rotulo && domTerm(e, t) === dom).map((t) => t.rotulo))])].sort();
    const velho = $("conector-nome"); if (velho) velho.remove();
    const cx_ = Math.min(cx + 10, innerWidth - 170), cy_ = Math.max(4, Math.min(cy - 14, innerHeight - 40));
    const caixa = document.createElement("div"); caixa.id = "conector-nome"; caixa.style.left = cx_ + "px"; caixa.style.top = cy_ + "px";
    caixa.innerHTML = `<input type="text" list="conector-nomes" autocomplete="off" spellcheck="false" placeholder="${escT(tr("simu.ph_conector"))}"
      title="${escT(tr("simu.t_conector_nome"))}" aria-label="${escT(tr("simu.t_conector_nome"))}"><datalist id="conector-nomes">${nomes.map((x) => `<option value="${escT(x)}">`).join("")}</datalist>`;
    document.body.appendChild(caixa);
    const inp = caixa.querySelector("input"); let feito = false, perguntando = false;
    inp.value = atual;
    const fim = (v) => { if (feito) return; feito = true; caixa.remove(); ok(v); };
    inp.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); fim(null); return; }
      if (e.key !== "Enter") return;
      e.preventDefault(); const r = inp.value.trim(); if (!r) return;
      if (!/^[A-Za-z0-9_.+\-]+$/.test(r)) { msg(tr("simu.rotulo_invalido", { r }), "erro"); inp.select(); return; }
      const outros = atuais.filter((x) => x !== r);    // os nomes que o ponto já tem (aqui ou numa folha igual) e não são r
      if (!outros.length) { fim(r); return; }
      perguntando = true;                              // o aviso tira o foco do campo: não é desistir
      confirma(escT(tr("simu.m_conector_curto")), tr("simu.m_conector_curto_html", { a: outros.join(", "), b: r }), escT(tr("simu.criar"))).then((sim) => {   // um aviso, não um apagar (dá para desfazer)
        perguntando = false;
        if (sim) fim(r); else if (!feito) { inp.focus(); inp.select(); }
      });
    });
    inp.addEventListener("blur", () => { if (!perguntando) fim(null); });
    requestAnimationFrame(() => { inp.focus(); inp.select(); });
  });
}
function seleciona(e) { ed.sel = e ? e.nome : null; ed.fioSel = null; ed.multi.clear(); ed.multiFios.clear(); desenha(); mostraProps(); }
// simulando, o circuito fica só para ver (Marcelo, 22/10: "o bloqueio de edição quando tiver rodando"): o servidor já recusava
// as mudanças (ocupado()), mas a tela deixava mexer e só depois dava o erro. Agora: clicar seleciona e mostra os dados; arrastar,
// ligar fio, pôr componente, os atalhos que mudam e o painel do componente ficam travados, com o aviso; o ⚙ só mostra
const simulando = () => ["preparando", "rodando", "pausada"].includes(sim.estado);
function avisaTrava() {                                // fica 4 s (a barra de progresso não o cobre) e não se repete no histórico
  if (sim.avisoAte > Date.now()) return;
  sim.avisoAte = Date.now() + 4000; msg(tr("simu.aviso_trava"), "erro");
}
function travaCircuito(on) {
  const mudou = document.body.classList.contains("circ-travado") !== on;
  document.body.classList.toggle("circ-travado", on);
  for (const id of ["bt-modelo", "bt-novo", "bt-salvar", "bt-salvar-como", "bt-fio", "bt-conector"]) if ($(id)) $(id).disabled = on;
  if (on) { if (ed.fio.modo) modoFio(false); if (ed.conector) modoConector(false); if (ed.colocar) escolhe(null); }
  if (mudou && ed.ligado) mostraProps();
}
async function mostraProps() {
  await montaProps();
  const P = $("props"); if (!ed.ligado || !simulando() || !P.firstChild) return;
  P.querySelectorAll("input, select, textarea, button").forEach((x) => { x.disabled = true; });
  if (!P.querySelector(".trava-circ")) P.insertAdjacentHTML("afterbegin", `<div class="trava-circ">${escT(tr("simu.aviso_trava"))}</div>`);
}
// o nome da linha da entrada em "rótulos dos terminais": numa entrada externa, o que ela dá ("entrada 1 · amplitude",
// "entrada 2 · mínimo" no LIMIT)
// o Pv cuja saída está no nó térmico de rótulo r (pelo rótulo do terminal ou de uma conexão térmica que passa por ele)
function pvDoNo(f, r) {
  if (!r) return null;
  const naConexao = (t) => f.fios.some((w) => w.dom === "THERM" && w.rotulo === r && w.pts.some((p) => p[0] === t.x && p[1] === t.y));
  return f.elementos.find((x) => x.tipo === "Pv" && x.dom === "THERM" && x.terminais.some((t) => t.rotulo === r || naConexao(t))) || null;
}
// o rótulo r é o nó de um TREF (o zero térmico de referência)? Então o TEMP de um Pv contra ele é a Tj "pura"
function ehRefTermica(f, r) {
  if (!r) return true;
  const naConexao = (t) => f.fios.some((w) => w.dom === "THERM" && w.rotulo === r && w.pts.some((p) => p[0] === t.x && p[1] === t.y));
  return f.elementos.some((x) => x.tipo === "TREF" && x.dom === "THERM" && x.terminais.some((t) => t.rotulo === r || naConexao(t)));
}
// o nome automático no scope de um medidor, pelo que ele mede: i_R_1, v_a_gnd; a temperatura no nó de um Pv, Tj_<a peça>
// (Tj_IGBT1; contra outro nó que não o TREF, Tj_IGBT1_<ref>), noutro nó T_<rótulo>; a perda, Pv_ / Pcond_ / Psw_<a peça que o
// Pv aquece> (Pv_IGBT1); o fluxo de calor de um Rth, Cth, fonte ou DT, P_<ele> (P_Rth1)
function nomeAutoDe(tipo, m0, m1, lc) {
  const san = (x) => x.replace(/[^A-Za-z0-9_]/g, "_"), f = dados.folhas[folhaAtual];
  m0 = m0 || ""; m1 = m1 || "";
  if (tipo === "AMP") return san(`i_${m0}`);
  if (tipo === "VIEWMOT") return m0 && m1 ? nomeGrandeza(m0, m1) : "";
  if (tipo === "TEMP") { const pv = pvDoNo(f, m0);
    return pv && pv.mede[0] ? `Tj_${semPonto(pv.mede[0])}${ehRefTermica(f, m1) ? "" : "_" + semPonto(m1)}` : san(`T_${m0}${m1 ? "_" + m1 : ""}`); }
  if (tipo === "FLOW") { const alvo = f.elementos.find((x) => x.dom === "THERM" && x.nome === m0);
    if (alvo && alvo.tipo !== "Pv") return `P_${semPonto(m0)}`;
    return `${PREFIXO_FLOW[lc] || "Pv"}_${semPonto((alvo && alvo.mede[0]) || m0)}`; }
  return san(`v_${m0}${m1 ? "_" + m1 : ""}`);
}
// a grandeza da máquina no scope e no m[...]: a grandeza sem a unidade e a máquina sem ponto nem hífen (n_MDC1, isa_PMSM1)
const nomeGrandeza = (maq, q) => `${String(q).split(" ")[0]}_${String(maq).replace(/[.\-]/g, "")}`.replace(/[^A-Za-z0-9_]/g, "_");
// os bornes de uma máquina no painel (a ordem de e.terminais: as entradas e depois as saídas do Gecko)
function nomeBorneMaq(e, lado, k) {
  if (e.id_gecko === "M-DC" || e.id_gecko === "PM-DC") return tr(`simu.borne_${k ? "campo" : "armadura"}_${lado === "e" ? "mais" : "menos"}`);
  return lado === "e" ? tr("simu.borne_fase", { f: "abc"[k] || k + 1 }) : tr("simu.borne_n", { n: k + 1 });
}
// o nome de uma entrada ou saída no painel: o que ela dá (a entrada externa, ou PINOS com o nome longo simu.pino.<tipo>.e<k>)
const nomePino = (e, lado, i) => { const k = `simu.pino.${e.tipo}.${lado}${i}`, c = ((PINOS[e.tipo] || {})[lado] || [])[i];
  return maisimI18n.tem(k) ? tr(k) : e.tipo === "THYRISTOR_CONTROL" && lado === "s" ? tr("simu.pino.THYRISTOR_CONTROL.s", { n: i + 1 }) : c || ""; };
const nomeEntrada = (e, i) => { const x = externaDe(e), p = x && x.pars[i - x.de], o = p ? tr(p.k) : x ? "" : nomePino(e, "e", i);
  return o ? tr("simu.entrada_ext_n", { n: i + 1, o }) : tr("simu.entrada_n", { n: i + 1 }); };
const nomeSaida = (e, i) => { const o = nomePino(e, "s", i); return o ? tr("simu.saida_ext_n", { n: i + 1, o }) : tr("simu.saida_n", { n: i + 1 }); };
// cada montagem do painel tem a sua vez: só a mais nova preenche os parâmetros. Duas montagens juntas (um estado novo logo
// depois de outro, ou escolher o bloco) pedem os parâmetros ao mesmo tempo; a resposta que chegava por último refazia o
// painel mesmo sendo a mais velha: o campo em que se digitava sumia (o foco ia para o editor, e um Backspace apagava o bloco)
// e os valores podiam ser os de antes da mudança
let vezProps = 0;
async function montaProps() {
  const vez = ++vezProps;
  const P = $("props"); if (!ed.ligado) return;
  if (tamanhoSel()) {                                   // vários selecionados: o resumo e o que dá para fazer com eles
    const sel = selecaoGrupo();
    P.innerHTML = `<h3>${escT(tr("simu.sel_h"))}</h3><div class="t">${escT(nSel(sel.nomes.length, sel.fios.length))}</div>
      ${sel.nomes.length ? `<div class="t"><small>${sel.nomes.map(escT).join(", ")}</small></div>` : ""}
      <div class="botoes"><button id="p-sel-apaga" class="perigo">${escT(tr("simu.apagar"))}</button></div>
      <div class="aviso">${escT(tr("simu.sel_aviso"))}</div>${caixaHist()}`;
    P.querySelector("#p-sel-apaga").onclick = apagaGrupo; return;
  }
  const w = fioSelecionado();
  if (w) {
    const a = w.pts[0], b = w.pts[w.pts.length - 1];
    P.innerHTML = `<h3>${escT(tr("simu.fio"))}</h3><div class="t">${escT(tr("simu.fio_info", { dom: nomeDom(w.dom) || w.dom, n: w.pts.length, a, b }))}</div>
      <label><span>${escT(tr("simu.rotulo_no"))}</span><input id="f-rot" value="${escT(w.rotulo)}" placeholder="${escT(tr("simu.sem_rotulo_p"))}"></label>
      <div class="aviso">${escT(tr("simu.fio_aviso"))}</div>
      <div class="botoes"><button id="f-apaga" class="perigo">${escT(tr("simu.apagar_delete"))}</button></div>${caixaHist()}`;
    P.querySelector("#f-rot").onchange = (ev) => mudaFio(w, { acao: "rotulo", rotulo: ev.target.value.trim() }, tr("simu.d_fio_rot", { a, b, r: ev.target.value.trim() || tr("simu.nenhum") }));
    P.querySelector("#f-apaga").onclick = () => apagaFio(w);
    return;
  }
  const e = selecionado();
  if (!e) { P.innerHTML = `<div class="t">${tr("simu.props_vazio_html")}</div>${caixaHist()}`; return; }
  const vars = Object.keys(e.par).filter((k) => k.endsWith("_var")).map((k) => e.par[k]);
  P.innerHTML = `<h3>${escT(e.nome)}</h3><div class="t">${ehTag(e) ? escT(tr("simu.tag_descr")) : e.ci ? escT(PECAS[e.ci] ? tr(`simu.ci.${e.ci}.descr`) : tr("simu.ci_tipo", { id: e.ci, descr: tr(`simu.ci.${e.ci}.descr`) })) : escT(nomeTipo(e))} · (${e.x}, ${e.y})</div>
    ${curtoDe(e) ? `<div class="em-curto"><b>${escT(tr("simu.em_curto"))}</b>: ${escT(textoCurto(curtoDe(e)))}${curtoDe(e).corta ? `<div class="botoes"><button id="p-separa">${escT(tr(curtoDe(e).causa === "nome" ? "simu.bt_separa" : "simu.bt_corta"))}</button></div>` : ""}</div>` : ""}
    <label><span>${escT(tr("simu.p_nome"))}</span><input id="p-nome" value="${escT(e.nome)}"></label>
    <label><span>${escT(tr("simu.p_pos"))}</span><input id="p-pos" value="${e.x}, ${e.y}"></label>
    <div class="botoes">${podeGirar(e) ? `<button id="p-gira"${e.dom === "CONTROL" ? ` title="${escT(tr("simu.t_gira_bloco"))}"` : ""}>${escT(tr("simu.girar_r"))}</button>` : naoGira(e) ? `<button id="p-nao-gira" class="nao-gira" title="${escT(tr(motivoNaoGira(e)))}">${escT(tr("simu.girar"))}</button>` : ""}<button id="p-apaga" class="perigo">${escT(tr("simu.apagar"))}</button></div>
    ${e.tipo !== "TERM" ? `<label class="p-desat" title="${escT(tr(e.tipo === "SUBCIRCUIT" ? "simu.t_desat_sub" : "simu.t_desat"))}"><input type="checkbox" id="p-desat" ${e.ativo === false ? "checked" : ""}> ${escT(tr("simu.desativado"))}${e.curto ? ` <small>${escT(tr("simu.curto_gecko"))}</small>` : ""}</label>` : ""}
    ${e.ci ? folhaDeDados(e.ci) : ""}
    ${e.ci === "CHAVE" ? `<h4>${escT(tr("simu.peca.h_chave"))}</h4>
      <label title="${escT(tr("simu.peca.t_posicao"))}"><span>${escT(tr("simu.peca.posicao"))}</span><select id="p-peca-chave"${simulando() ? " disabled" : ""}>
        ${[false, true].map((x) => `<option value="${x ? 1 : 0}"${ligadaParada(e) === x ? " selected" : ""}>${escT(tr(x ? "simu.peca.fechada" : "simu.peca.aberta"))}</option>`).join("")}</select></label>
      <div class="aviso">${escT(tr("simu.peca.aviso_chave"))}</div>` : ""}
    ${e.ci === "BOTAO" ? `<div class="aviso">${escT(tr("simu.peca.aviso_botao"))}</div>` : ""}
    ${e.ci === "LED" ? `<h4>${escT(tr("simu.peca.h_led"))}</h4>
      <label title="${escT(tr("simu.peca.t_cor"))}"><span>${escT(tr("simu.peca.cor"))}</span><select id="p-peca-cor"${simulando() ? " disabled" : ""}>
        ${Object.keys(COR_LED).map((c) => `<option value="${c}"${corLed(e) === c ? " selected" : ""}>${escT(tr("simu.peca.cor_" + c))}</option>`).join("")}</select></label>
      <div class="aviso">${escT(tr("simu.peca.aviso_led"))}</div>` : ""}
    ${GIRA.includes(e.ci) ? `<h4>${escT(tr("simu.ci.POT.nome"))}</h4>
      <label title="${escT(tr("simu.pot.t_r"))}"><span>${escT(tr("simu.pot.r"))} [Ω]</span><input id="p-pot-r" autocomplete="off" disabled></label>
      <label title="${escT(tr(e.ci === "RVAR" ? "simu.pot.t_pos_2p" : "simu.pot.t_pos"))}"><span>${escT(tr("simu.pot.pos"))} [%]</span><input id="p-pot-pos" autocomplete="off" disabled></label>
      <label class="p-desat" title="${escT(tr("simu.pot.t_2p"))}"><input type="checkbox" id="p-pot-2p"${e.ci === "RVAR" ? " checked" : ""}${simulando() ? " disabled" : ""}> ${escT(tr("simu.pot.so_2p"))}</label>
      ${cursorDe(e, folhaAtual) === "solto" ? `<div class="aviso" id="p-pot-solto">${escT(tr("simu.pot.aviso_solto"))}</div>` : ""}
      <div class="aviso">${escT(tr("simu.pot.aviso"))}</div>` : ""}
    ${e.tipo === "SUBCIRCUIT" ? `${e.ci ? "" : `<div class="botoes"><button id="p-lib" title="${escT(tr("simu.t_p_lib"))}">${escT(tr("simu.p_lib"))}</button></div>`}
      <h4>${escT(tr("simu.h_bloco"))}</h4><label><span>${escT(tr("simu.p_larg_alt"))}</span><input id="p-bloco" value="${e.tamanho[0]} × ${e.tamanho[1]}" title="${escT(tr("simu.t_p_bloco"))}"></label>
      <div class="aviso">${resumoBornes(e)}</div>
      ${naFolhaPrincipal() ? caixaIguais(e) : ""}
      ${naFolhaPrincipal() && e.terminais.length ? `<h4>${tr("simu.h_rot_bornes_html")}</h4>
      ${e.terminais.map((t) => `<label class="p-borne"><span title="${escT(tr("simu.t_borne", { nome: pinoDito(e, t) }))}">${escT(nomeTerm(pinoDito(e, t)))}</span><input data-borne="${escT(t.interno || "")}" value="${escT(t.rotulo || "")}" placeholder="${escT(tr("simu.sem_rotulo"))}" spellcheck="false"></label>`).join("")}
      <div class="aviso">${escT(tr("simu.bornes_aviso", { nome: nomeSub(e.nome) }))}</div>` : ""}` : ""}
    ${e.tipo === "TERM" && !naFolhaPrincipal() ? `<div class="aviso">${infoTerminal(e)}</div>` : ""}
    ${naFolhaPrincipal() ? "" : `<div class="aviso">${textoAlvos()}</div>`}
    <h4>${escT(tr("simu.h_params"))}</h4><div id="p-params"><i>${escT(tr("simu.lendo"))}</i></div>
    ${vars.length ? `<h4>${escT(tr("simu.h_vars_usa"))}</h4>${vars.map((v) => `<label><span>${escT(v)}</span><input data-g="${escT(v)}" value="${escT(dados.globais[v])}"></label>`).join("")}
      <div class="aviso">${escT(tr("simu.vars_aviso"))}</div>` : ""}
    ${e.dom === "THERM" && e.terminais.length === 1 ? `<h4>${escT(tr("simu.h_ligacoes"))}</h4>
      <label><span>${escT(tr(e.tipo === "Pv" ? "simu.no_aquecido" : "simu.no_referencia"))}</span><input ${e.tipo === "Pv" ? 'data-out="0"' : 'data-in="0"'} value="${escT((e.tipo === "Pv" ? e.saidas : e.entradas)[0] || "")}"></label>
      <div class="aviso">${escT(tr("simu.termico_ligacoes_aviso"))}</div>` : ""}
    ${(e.dom === "LK" || e.dom === "THERM") && e.terminais.length === 2 && !e.grandezas ? `<h4>${escT(tr("simu.h_ligacoes"))}</h4>
      <label><span>${escT(tr(e.tipo === "U" ? "simu.term1_mais" : "simu.term1_inicio"))}</span><input data-in="0" value="${escT(e.entradas[0] || "")}"></label>
      <label><span>${escT(tr(e.tipo === "U" ? "simu.term2_menos" : "simu.term2_fim"))}</span><input data-out="0" value="${escT(e.saidas[0] || "")}"></label>
      <div class="aviso">${escT(tr("simu.ligacoes_aviso"))}</div>` : ""}
    ${(e.tipo === "U" || e.tipo === "I") && e.dom === "LK" && e.par.sourceType === 400 ? `<h4>${escT(tr("simu.h_sinal_ctl"))}</h4>
      <label><span>${escT(tr("simu.valor_vem_de"))}</span><input id="p-sinal" value="${escT(e.mede[0] || "")}" placeholder="${escT(tr("simu.ph_rotulo_sinal"))}" autocomplete="off"></label>
      <div class="aviso">${escT(tr("simu.fonte_aviso"))}</div>` : ""}
    ${e.dom === "LK" && e.grandezas ? `<h4>${escT(tr("simu.h_carga"))}</h4>
      <label><span>${escT(tr("simu.carga_sinal"))}</span><input id="p-carga" value="${escT(e.mede[0] || "")}" placeholder="${escT(tr("simu.ph_rotulo_sinal"))}" autocomplete="off"></label>
      <div class="aviso">${escT(tr("simu.carga_aviso"))}</div>
      <h4>${escT(tr("simu.h_ligacoes"))}</h4>
      ${e.terminais.map((t) => { const k = e.terminais.filter((u) => u.lado === t.lado).indexOf(t);
        return `<label><span>${escT(nomeBorneMaq(e, t.lado, k))}</span><input ${t.lado === "e" ? "data-in" : "data-out"}="${k}" value="${escT(t.rotulo || "")}" placeholder="${escT(tr("simu.ph_ou_conexao"))}"></label>`; }).join("")}
      <div class="aviso">${escT(tr("simu.maquina_aviso"))}</div>` : ""}
    ${e.tipo === "VIEWMOT" ? `<h4>${escT(tr("simu.h_grandeza"))}</h4>
      <label><span>${escT(tr("simu.maquina"))}</span><input id="m-maq" value="${escT(e.mede[1] || "")}" placeholder="${escT(tr("simu.ph_maquina"))}" autocomplete="off"></label>
      <label><span>${escT(tr("simu.grandeza"))}</span><select id="m-grandeza"></select></label>
      <div class="aviso">${escT(tr("simu.grandeza_aviso"))}</div>` : ""}
    ${e.tipo === "TF" && e.tf ? `<h4>${escT(tr("simu.h_tf"))}</h4>
      <label><span>${escT(tr("simu.tf_forma"))}</span><select id="tf-modo"><option value="pol">${escT(tr("simu.tf_forma_pol"))}</option><option value="pz">${escT(tr("simu.tf_forma_pz"))}</option></select></label>
      <div id="tf-pol"><label><span>${escT(tr("simu.tf_num"))}</span><input id="tf-num" value="${escT(textoPoli(e.tf.num))}" spellcheck="false" autocomplete="off"></label>
        <label><span>${escT(tr("simu.tf_den"))}</span><input id="tf-den" value="${escT(textoPoli(e.tf.den))}" spellcheck="false" autocomplete="off"></label>
        <div class="aviso">${escT(tr("simu.tf_aviso_pol"))}</div></div>
      <div id="tf-pz" hidden><label><span>${escT(tr("simu.tf_zeros"))}</span><input id="tf-zeros" placeholder="${escT(tr("simu.tf_sem_zeros"))}" spellcheck="false" autocomplete="off"></label>
        <label><span>${escT(tr("simu.tf_polos"))}</span><input id="tf-polos" placeholder="-1000, -50+300j" spellcheck="false" autocomplete="off"></label>
        <label><span>${escT(tr("simu.tf_ganho"))}</span><input id="tf-ganho" value="1" spellcheck="false" autocomplete="off"></label>
        <div class="aviso">${escT(tr("simu.tf_aviso_pz"))}</div></div>
      <div class="botoes"><button id="tf-aplica">${escT(tr("simu.tf_aplicar"))}</button></div>` : ""}
    ${e.tipo === "VOLT" ? `<h4>${escT(tr("simu.h_mede"))}</h4><label><span>${escT(tr("simu.tensao_no"))}</span><input id="m-n1" value="${escT(e.mede[0] || "")}"></label>
      ${seletorPonta(e, 0)}
      <label><span>${escT(tr("simu.menos_no"))}</span><input id="m-n2" value="${escT(e.mede[1] || "")}"></label>
      ${seletorPonta(e, 1)}` : ""}
    ${e.tipo === "GATE" ? `<h4>${escT(tr("simu.h_chave"))}</h4><label><span>${escT(tr("simu.chave"))}</span><input id="m-chave" value="${escT(e.mede[0] || "")}" placeholder="${escT(tr("simu.ph_chave"))}" autocomplete="off"></label>
      <div class="aviso">${tr("simu.gate_aviso_html")}</div>` : ""}
    ${e.tipo === "AMP" ? `<h4>${escT(tr("simu.h_mede"))}</h4><label><span>${escT(tr("simu.corrente_de"))}</span><input id="m-comp" value="${escT(e.mede[0] || "")}" placeholder="${escT(tr("simu.ph_busca"))}" autocomplete="off"></label>` : ""}
    ${e.tipo === "Pv" && e.dom === "THERM" ? `<h4>${escT(tr("simu.h_aquece"))}</h4><label><span>${escT(tr("simu.peca_aquece"))}</span><input id="m-pv" value="${escT(e.mede[0] || "")}" placeholder="${escT(tr("simu.ph_peca"))}" autocomplete="off"></label>
      <div class="aviso">${escT(tr("simu.pv_aviso"))}</div>` : ""}
    ${e.tipo === "TEMP" ? `<h4>${escT(tr("simu.h_mede"))}</h4><label><span>${escT(tr("simu.temp_no"))}</span><input id="m-t1" value="${escT(e.mede[0] || "")}" autocomplete="off"></label>
      <label><span>${escT(tr("simu.temp_ref"))}</span><input id="m-t2" value="${escT(e.mede[1] || "")}" autocomplete="off"></label>
      <div class="aviso">${escT(tr("simu.temp_aviso"))}</div>` : ""}
    ${e.tipo === "FLOW" ? `<h4>${escT(tr("simu.h_mede"))}</h4><label><span>${escT(tr("simu.perda_de"))}</span><input id="m-flow" value="${escT(e.mede[0] || "")}" placeholder="${escT(tr("simu.ph_pv"))}" autocomplete="off"></label>
      <label><span>${escT(tr("simu.perda_qual"))}</span><select id="m-losscomp">${PERDAS_FLOW.map((k) => `<option value="${k}" ${(e.losscomp || "total") === k ? "selected" : ""}>${escT(tr("simu.perda_" + k))}</option>`).join("")}</select></label>
      <div class="aviso">${escT(tr("simu.flow_aviso"))}</div>` : ""}
    ${ehTag(e) ? `<h4>${escT(tr("simu.h_marca"))}</h4><label><span>${escT(tr("simu.entrada_rotulo"))}</span><input data-in="0" value="${escT(e.entradas[0] || "")}" placeholder="${escT(tr("simu.ph_ou_conexao"))}"></label>
      <div class="aviso">${escT(tr("simu.tag_aviso"))}</div>` : ""}
    ${ehSinal(e, folhaDe(e)) ? `<div class="destino"><label class="no-scope" title="${escT(tr("simu.t_vai_scope"))}"><input type="checkbox" id="p-scope" ${noScope(e) ? "checked" : ""}> ${escT(tr("simu.vai_scope"))}</label>
      <label class="no-scope" title="${escT(tr("simu.t_vai_controle"))}"><input type="checkbox" id="p-controle" ${noControle(e) ? "checked" : ""}> ${escT(tr("simu.vai_controle"))}</label></div>` : ""}
    ${MEDIDOR.has(e.tipo) || ehTag(e) ? `<h4>${escT(tr("simu.h_nome_scope"))}</h4><label><span>${escT(tr("simu.sinal"))}</span><input data-out="0" value="${escT(e.saidas[0] || "")}" placeholder="${escT(canalScope(e))}"></label>
      ${noScope(e) || !ehSinal(e, folhaDe(e)) ? caixaScope(e) : ""}
      <div class="aviso">${tr("simu.nome_scope_aviso_html", { canal: canalScope(e) })}</div>`
      : ehSinal(e, folhaDe(e)) && noScope(e) ? `<h4>${escT(tr("simu.h_no_scope"))}</h4>${caixaScope(e)}` : ""}
    ${e.dom === "CONTROL" && e.tipo !== "TERM" && !MEDIDOR.has(e.tipo) && !ehTag(e) ? `<h4>${escT(tr("simu.h_rot_terminais"))}</h4>${e.entradas.map((r, i) => `<label><span>${escT(nomeEntrada(e, i))}</span><input data-in="${i}" value="${escT(r)}"></label>`).join("")}
      ${e.saidas.map((r, i) => `<label><span>${escT(nomeSaida(e, i))}</span><input data-out="${i}" value="${escT(r)}"></label>`).join("")}` : ""}
    ${caixaHist()}`;
  const v = (id) => P.querySelector(id);
  if (v("#p-nome")) v("#p-nome").onchange = (ev) => pede("RENAME", [qualificado(e), ev.target.value.trim()], tr("simu.d_renomeado", { nome: e.nome, novo: ev.target.value.trim() }));
  if (v("#p-pos")) v("#p-pos").onchange = (ev) => { const [x, y] = ev.target.value.split(/[ ,;]+/).map(Number); if (isFinite(x) && isFinite(y)) pede("MOVE", [qualificado(e), x, y], tr("simu.d_movido", { nome: e.nome })); };
  if (v("#p-separa")) v("#p-separa").onclick = async () => {              // corta o fio debaixo dela (e tira o nome repetido de um lado)
    msg(tr("simu.aplicando")); const fs = alvos().filter((f) => ((dados.folhas[f].curtos || {})[e.nome] || {}).corta), ok = tr("simu.d_separado", { nome: e.nome }) + nosSMs(fs);
    try { novoEstado(await api("editor/separar", { nome: e.nome, folhas: fs, descr: ok })); msg(ok, "ok"); } catch (er) { msg(er.message, "erro"); }
  };
  if (v("#p-gira")) v("#p-gira").onclick = () => pede("ROTATE", [qualificado(e)], tr("simu.d_girado", { nome: e.nome }));
  if (v("#p-nao-gira")) v("#p-nao-gira").onclick = () => msg(tr(motivoNaoGira(e)));
  // desativar (Marcelo, 19/10: "um check: preparado no circuito, mas desabilitado, na cor cinza"): o enabled do Gecko
  if (v("#p-desat")) v("#p-desat").onchange = (ev) => pede("SETP", [qualificado(e), "enabled", ev.target.checked ? 0 : 1], tr(ev.target.checked ? "simu.d_desativado" : "simu.d_ativado", { nome: e.nome }));
  if (v("#p-apaga")) v("#p-apaga").onclick = () => apaga(e);
  if (v("#p-lib")) v("#p-lib").onclick = () => salvaNaBiblioteca(e);
  if (v("#p-folha-ci")) v("#p-folha-ci").ontoggle = (ev) => { ed.folhaCiAberta = ev.target.open; };   // fica aberta de um CI para outro
  if (v("#p-ci-exemplo")) v("#p-ci-exemplo").onclick = (ev) => abreExemploCI(ev.currentTarget.dataset.exemplo);
  if (v("#p-peca-chave")) v("#p-peca-chave").onchange = (ev) => mudaPeca(e, { ligada: ev.target.value === "1" });
  if (v("#p-peca-cor")) v("#p-peca-cor").onchange = (ev) => mudaPeca(e, { cor: ev.target.value });
  if (v("#p-pot-r")) { camposPot(e, v("#p-pot-r"), v("#p-pot-pos"), vez); v("#p-pot-2p").onchange = (ev) => mudaPinos(e, ev.target); }
  // o rótulo de fora de cada borne do subcircuito (Marcelo, 19/10: um "+Vcc" ficou preso no borne depois de apagar o fio — era
  // a ligação por rótulo, que a tela não deixava tirar): o Gecko guarda no terminal de dentro (OUTNODE no SM#terminal)
  P.querySelectorAll("[data-borne]").forEach((inp) => inp.onchange = () => {
    const r = inp.value.trim();
    if (r && !/^[A-Za-z0-9_.+\-]+$/.test(r)) { msg(tr("simu.rotulo_invalido", { r }), "erro"); inp.value = ""; return; }
    pede("OUTNODE", [`${e.nome}#${inp.dataset.borne}`, 0, r], tr(r ? "simu.d_borne_ligado" : "simu.d_borne_solto", { nome: e.nome, borne: nomeTerm(inp.dataset.borne), r }));
  });
  // as duas caixinhas: para onde vai o sinal (o painel se refaz com o estado novo: a cor, a seção e o painel do scope
  // aparecem só com "→ Scope")
  if (v("#p-scope")) v("#p-scope").onchange = v("#p-controle").onchange = async (ev) => {
    const scope = v("#p-scope").checked, controle = v("#p-controle").checked;
    try { novoEstado(await api("editor/destino", { uid: e.uid, scope, controle }));
      msg(tr(`simu.d_destino_${scope ? (controle ? "ambos" : "scope") : controle ? "controle" : "fora"}`, { nome: e.nome }), "ok"); }
    catch (er) { msg(er.message, "erro"); ev.target.checked = !ev.target.checked; }
  };
  if (v("#p-bloco")) v("#p-bloco").onchange = async (ev) => {          // os bornes acompanham (posição proporcional ao tamanho)
    const m = ev.target.value.match(/^\s*(\d+)\s*(?:[x×*,;]|\s)\s*(\d+)\s*$/i);
    if (!m) { msg(tr("simu.tam_bloco_erro"), "erro"); return; }
    await mudaTamanho(e, [["BlockSizeX", +m[1]], ["BlockSizeY", +m[2]]], tr("simu.d_bloco", { nome: nomeSub(e.nome), x: +m[1], y: +m[2] }));
  };
  if (v("#p-juntos")) v("#p-juntos").onchange = (ev) => { ed.todos = ev.target.checked; mostraProps(); };
  if (v("#p-iguala")) v("#p-iguala").onclick = () => mudaTamanho(e, Object.keys(TAMANHO).map((p) => [p, TAMANHO[p](e)]), tr("simu.d_tamanho", { nome: nomeSub(e.nome), tam: txtTamanho(e) }), true);
  P.querySelectorAll("[data-g]").forEach((i) => { campoNumero(i);       // as variáveis que ele usa: o número (com prefixo) vai como número
    i.onchange = () => { const v = lerNumero(i.value); if (!i._confere(true)) { msg(tr("simu.valor_numero", { k: i.dataset.g }), "erro"); return; }
      pede("SETG", [i.dataset.g, v], `${i.dataset.g} = ${textoLido(v)[0]}`); }; });
  let ultimoMedido = null;
  const mede = async (corpo, ok, nomeAuto) => {
    msg(tr("simu.aplicando"));
    const fs = alvos(); ok += nosSMs(fs);                       // dentro de um subcircuito: ele só, ou todos os iguais
    try { novoEstado(await api("editor/mede", Object.assign({ nome: e.nome, descr: ok, folhas: fs }, corpo))); msg(ok, "ok"); }
    catch (err) { msg(err.message, "erro"); return false; }
    // nome no scope automático (i_R_1, v_a_gnd, Tj_IGBT1, Pv_IGBT1) enquanto o nome for vazio ou o automático de antes; um nome seu não muda
    const san = (x) => x.replace(/[^A-Za-z0-9_]/g, "_"),
      antes = e.tipo === "VIEWMOT" ? nomeAutoDe("VIEWMOT", e.mede[1], e.grandeza) : nomeAutoDe(e.tipo, e.mede[0], e.mede[1], e.losscomp);
    if (nomeAuto && (!e.saidas[0] || e.saidas[0] === antes) && e.saidas[0] !== san(nomeAuto))
      await pede("OUTNODE", [qualificado(e), 0, san(nomeAuto)], tr("simu.d_no_scope_como", { nome: e.nome, canal: san(nomeAuto) }));
    return true;
  };
  // o Pv aquece outra peça: o TEMP do nó dele e os FLOW dele com o nome automático de antes (Tj_IGBT1, Pv_IGBT1) passam ao
  // da peça nova (Tj_D1, Pv_D1); um nome seu não muda
  const dependentes = () => { const f = dados.folhas[folhaAtual];
    return f.elementos.filter((x) => (x.tipo === "FLOW" && x.mede[0] === e.nome) || (x.tipo === "TEMP" && (pvDoNo(f, x.mede[0]) || {}).nome === e.nome))
      .map((x) => ({ nome: x.nome, saida: x.saidas[0] || "", auto: nomeAutoDe(x.tipo, x.mede[0], x.mede[1], x.losscomp) })); };
  const renomeiaDependentes = async (antes) => { const f = dados.folhas[folhaAtual];
    for (const d of antes) {
      const x = f.elementos.find((y) => y.nome === d.nome); if (!x || (d.saida && d.saida !== d.auto)) continue;
      const novo = nomeAutoDe(x.tipo, x.mede[0], x.mede[1], x.losscomp);
      if (novo !== x.saidas[0]) await pede("OUTNODE", [qualificado(x), 0, novo], tr("simu.d_no_scope_como", { nome: x.nome, canal: novo }));
    } };
  if (v("#m-n1")) v("#m-n1").onchange = v("#m-n2").onchange = () => (`${v("#m-n1").value.trim()}|${v("#m-n2").value.trim()}` === ultimoMedido ||
    `${v("#m-n1").value.trim()}|${v("#m-n2").value.trim()}` === `${e.mede[0] || ""}|${e.mede[1] || ""}`) ? null : (ultimoMedido = `${v("#m-n1").value.trim()}|${v("#m-n2").value.trim()}`, mede({ tipo: "V", no1: v("#m-n1").value.trim(), no2: v("#m-n2").value.trim() }, tr("simu.d_mede_v", { nome: e.nome, a: v("#m-n1").value, b: v("#m-n2").value || "0" }), `v_${v("#m-n1").value.trim()}${v("#m-n2").value.trim() ? "_" + v("#m-n2").value.trim() : ""}`));
  const comps = dados.folhas[folhaAtual].elementos.filter((x) => x.dom === "LK" && x.terminais.length === 2 && x.tipo !== "VOLT" && x.tipo !== "AMP" && !x.grandezas);
  if (v("#m-comp")) {
    comBusca(v("#m-comp"), comps.map((x) => ({ v: x.nome, d: x.nome_tipo || descrTipo(x.tipo) || x.tipo })));
    v("#m-comp").onchange = () => { const c = v("#m-comp").value.trim();
      if (!c || c === (e.mede[0] || "") || c === ultimoMedido) return;   // a busca e o navegador disparam "change": uma vez só
      ultimoMedido = c;
      if (!comps.some((x) => x.nome === c)) { msg(tr("simu.sem_componente", { c }), "erro"); return; }
      mede({ tipo: "I", componente: c }, tr("simu.d_mede_i", { nome: e.nome, c }), `i_${c}`); };
  }
  if (v("#m-chave")) {                                   // GATE: a chave que ele comanda (desta folha)
    const chaves = dados.folhas[folhaAtual].elementos.filter((x) => ["S", "IGBT", "MOSFET", "THYR"].includes(x.tipo));
    comBusca(v("#m-chave"), chaves.map((x) => ({ v: x.nome, d: x.nome_tipo || descrTipo(x.tipo) || x.tipo })));
    v("#m-chave").onchange = () => { const c = v("#m-chave").value.trim();
      if (!c || c === (e.mede[0] || "") || c === ultimoMedido) return;
      ultimoMedido = c;
      if (!chaves.some((x) => x.nome === c)) { msg(tr("simu.sem_chave_folha", { c }), "erro"); return; }
      mede({ tipo: "G", componente: c }, tr("simu.d_comanda", { nome: e.nome, c })); };
  }
  if (v("#m-pv")) {                                      // Pv: a chave ou o diodo que ele aquece (desta folha; o mesmo acoplamento do GATE)
    const pecas = dados.folhas[folhaAtual].elementos.filter((x) => AQUECIVEL.includes(x.tipo) && x.dom === "LK");
    comBusca(v("#m-pv"), pecas.map((x) => ({ v: x.nome, d: x.nome_tipo || descrTipo(x.tipo) || x.tipo })));
    v("#m-pv").onchange = async () => { const c = v("#m-pv").value.trim();
      if (!c || c === (e.mede[0] || "") || c === ultimoMedido) return;
      ultimoMedido = c;
      if (!pecas.some((x) => x.nome === c)) { msg(tr("simu.sem_peca_folha", { c }), "erro"); return; }
      const antes = dependentes();
      if (await mede({ tipo: "P", componente: c }, tr("simu.d_aquece", { nome: e.nome, c }))) await renomeiaDependentes(antes); };
  }
  if (v("#m-t1")) {                                      // TEMP: dois rótulos térmicos (como o voltímetro)
    const nos = nosTermicos();
    for (const id of ["#m-t1", "#m-t2"]) comBusca(v(id), nos.map((r) => ({ v: r, d: tr("simu.no_termico") })));
    v("#m-t1").onchange = v("#m-t2").onchange = () => { const a = v("#m-t1").value.trim(), b = v("#m-t2").value.trim(), k = `${a}|${b}`;
      if (!a || k === ultimoMedido || k === `${e.mede[0] || ""}|${e.mede[1] || ""}`) return;
      ultimoMedido = k;
      mede({ tipo: "T", no1: a, no2: b }, tr("simu.d_mede_t", { nome: e.nome, a, b: b || "0" }), nomeAutoDe("TEMP", a, b)); };
  }
  if (v("#m-flow")) {                                    // FLOW: o Pv e que perda (total, condução, chaveamento; o losscomp no arquivo)
    const pvs = dados.folhas[folhaAtual].elementos.filter((x) => COM_FLUXO.includes(x.tipo) && x.dom === "THERM");
    comBusca(v("#m-flow"), pvs.map((x) => ({ v: x.nome, d: x.tipo !== "Pv" ? tr("simu.fluxo_de_calor") : x.mede[0] ? `♨ ${x.mede[0]}` : tr("simu.sem_peca") })));
    const ehPv = (c) => (pvs.find((x) => x.nome === c) || {}).tipo === "Pv";
    v("#m-losscomp").disabled = !!e.mede[0] && !ehPv(e.mede[0]);           // o losscomp só vale no Pv
    v("#m-flow").onchange = v("#m-losscomp").onchange = () => { const c = v("#m-flow").value.trim(), lc = ehPv(c) ? v("#m-losscomp").value : "total", k = `${c}|${lc}`;
      v("#m-losscomp").disabled = !!c && !ehPv(c);
      if (!c || k === ultimoMedido || k === `${e.mede[0] || ""}|${e.losscomp || "total"}`) return;
      ultimoMedido = k;
      if (!pvs.some((x) => x.nome === c)) { msg(tr("simu.sem_pv_folha", { c }), "erro"); return; }
      mede({ tipo: "F", componente: c, losscomp: lc }, ehPv(c) ? tr("simu.d_flow", { nome: e.nome, c, perda: tr("simu.perda_" + lc) }) : tr("simu.d_fluxo", { nome: e.nome, c }),
        nomeAutoDe("FLOW", c, "", lc)); };
  }
  const sinaisCtl = () => rotulosCtl(dados.folhas[folhaAtual]);        // os rótulos de sinal de controle desta folha
  if (v("#p-carga")) {                                   // a máquina: o torque de carga vem do sinal com este rótulo (vazio: sem carga)
    comBusca(v("#p-carga"), sinaisCtl().map((r) => ({ v: r, d: tr("simu.h_sinal_ctl") })));
    v("#p-carga").onchange = () => { const s = v("#p-carga").value.trim();
      if (s === (e.mede[0] || "") || s === ultimoMedido) return;
      ultimoMedido = s;
      mede({ tipo: "L", sinal: s }, tr(s ? "simu.d_carga" : "simu.d_sem_carga", { nome: e.nome, s })); };
  }
  if (v("#m-maq")) {                                     // VIEWMOT: a máquina (desta folha) e a grandeza (a lista do Gecko para ela)
    const maqs = dados.folhas[folhaAtual].elementos.filter((x) => x.dom === "LK" && x.grandezas);
    comBusca(v("#m-maq"), maqs.map((x) => ({ v: x.nome, d: x.nome_tipo || x.id_gecko || x.tipo })));
    const opcoes = (nome, q) => { const m = maqs.find((x) => x.nome === nome), gs = m ? m.grandezas : [];
      v("#m-grandeza").innerHTML = gs.map((g) => `<option value="${escT(g)}" ${g === q ? "selected" : ""}>${escT(g)} · ${escT(tr("simu.gm_" + g.split(" ")[0]))}</option>`).join("")
        || `<option value="">${escT(tr("simu.sem_maquina"))}</option>`;
      v("#m-grandeza").disabled = !gs.length;
      if (gs.length && !gs.includes(q)) v("#m-grandeza").value = gs.includes("n [rpm]") ? "n [rpm]" : gs[0]; };
    opcoes(e.mede[1] || "", e.grandeza || "");
    const aplica = () => { const c = v("#m-maq").value.trim(), q = v("#m-grandeza").value, k = `${c}|${q}`;
      if (!c || !q || k === ultimoMedido || k === `${e.mede[1] || ""}|${e.grandeza || ""}`) return;
      ultimoMedido = k;
      mede({ tipo: "M", componente: c, grandeza: q }, tr("simu.d_grandeza", { nome: e.nome, c, q }), nomeAutoDe("VIEWMOT", c, q)); };
    v("#m-maq").onchange = () => { const c = v("#m-maq").value.trim();
      if (c && !maqs.some((x) => x.nome === c)) { msg(tr("simu.sem_maquina_folha", { c }), "erro"); return; }
      opcoes(c, v("#m-grandeza").value); aplica(); };
    v("#m-grandeza").onchange = aplica;
  }
  if (v("#tf-aplica")) {                                 // TF: os dois polinômios (ou polos, zeros e k) de uma vez, pelo servidor (tf.py)
    const pz = () => v("#tf-modo").value === "pz";
    v("#tf-modo").onchange = () => { v("#tf-pol").hidden = pz(); v("#tf-pz").hidden = !pz(); };
    const aplica = async () => {
      const bt = v("#tf-aplica"); if (bt.disabled) return;
      const z = v("#tf-zeros").value.trim(), p = v("#tf-polos").value.trim(), n = v("#tf-num").value.trim(), d = v("#tf-den").value.trim();
      const kt = v("#tf-ganho").value.trim(), kn = lerNumero(kt), k = Number.isFinite(kn) ? String(kn) : kt;   // o ganho com prefixo (2k); os polinômios, polos e zeros: como o tf.py lê
      bt.disabled = true;
      try { await (pz() ? mede({ tipo: "H", zeros: z, polos: p, ganho: k }, tr("simu.d_tf_pz", { nome: e.nome, z, p, k }))
        : mede({ tipo: "H", num: n, den: d }, tr("simu.d_tf", { nome: e.nome, num: n, den: d }))); }
      finally { bt.disabled = false; }
    };
    v("#tf-aplica").onclick = aplica; campoNumero(v("#tf-ganho"));
    for (const id of ["#tf-num", "#tf-den", "#tf-zeros", "#tf-polos", "#tf-ganho"]) v(id).onkeydown = (ev) => { if (ev.key === "Enter") { ev.preventDefault(); aplica(); } };
  }
  if (v("#p-sinal")) {                                   // rótulos de saída dos blocos de controle desta folha
    const fl = dados.folhas[folhaAtual], sinais = [...new Set(fl.elementos.filter((x) => x.dom === "CONTROL").flatMap((x) => x.saidas).concat(
      fl.fios.filter((w) => w.dom === "CONTROL").map((w) => w.rotulo)).filter(Boolean))].sort();
    comBusca(v("#p-sinal"), sinais.map((r) => ({ v: r, d: tr("simu.h_sinal_ctl") })));
    let feito = e.mede[0] || "";
    v("#p-sinal").onchange = async () => { const s = v("#p-sinal").value.trim(); if (!s || s === feito) return; feito = s;
      const fs = alvos(), ok = tr("simu.d_controlada", { nome: e.nome, s }) + nosSMs(fs); msg(tr("simu.aplicando"));
      try { novoEstado(await api("editor/fonte_sinal", { nome: e.nome, sinal: s, folhas: fs, descr: ok })); msg(ok, "ok"); } catch (er) { msg(er.message, "erro"); } };
  }
  if (v("#m-n1")) { const nos = nosDaFolha(); for (const id of ["#m-n1", "#m-n2"]) comBusca(v(id), nos.map((r) => ({ v: r, d: tr("simu.no") }))); }
  // o histórico diz qual rótulo mudou (Marcelo, 22/10: só "rótulo mudado" não dizia de quem): o bloco, o campo e de quê para quê
  const rotMudou = (i, velho) => { const campo = ((i.closest("label") || {}).querySelector || (() => null)).call(i.closest("label"), "span"), novo = i.value.trim();
    return `${e.nome}: ${campo ? campo.textContent.trim() : tr("simu.rotulo")} ${velho ? `“${velho}”` : tr("simu.vazio_p")} → ${novo ? `“${novo}”` : tr("simu.vazio_p")}`; };
  P.querySelectorAll("[data-in]").forEach((i) => i.onchange = () => pede("INNODE", [qualificado(e), +i.dataset.in, i.value.trim()], rotMudou(i, e.entradas[+i.dataset.in] || "")));
  P.querySelectorAll("[data-out]").forEach((i) => i.onchange = () => pede("OUTNODE", [qualificado(e), +i.dataset.out, i.value.trim()], rotMudou(i, e.saidas[+i.dataset.out] || "")));
  P.querySelectorAll("[data-ponta]").forEach((inp) => {   // onde fica a ponta (+) ou a garra (−): o campo com busca (5 sugestões; digitar filtra)
    const k = inp.dataset.ponta === "-" ? 1 : 0, no_ = e.mede[k], fl = dados.folhas[folhaAtual];
    const comps = (((dados.nos_medidos || {})[folhaAtual] || {})[no_] || []).map((c) => {
      const el = fl.elementos.find((x) => x.nome === c.nome); return { v: c.nome, d: el ? (el.nome_tipo || descrTipo(el.tipo) || el.tipo) : "" }; });
    const AUTO = tr("simu.automatico");                   // o "automático" do campo (no idioma de quando o painel foi montado)
    comBusca(inp, [{ v: AUTO, d: tr("simu.auto_d") }, ...comps], { limite: 5, tudoAoFocar: true });
    const atual = ((dados.pontas || {})[canalScope(e)] || {})[inp.dataset.ponta] || "";
    inp.onchange = async () => {
      const v = inp.value.trim(), comp = v === AUTO || v === "" ? "" : v;
      if ((comp || "") === atual) return;
      if (comp && !comps.some((c) => c.v === comp)) { msg(tr("simu.nao_esta_no", { comp, no: no_ }), "erro"); inp.value = atual || AUTO; return; }
      try { const j = await api("editor/ponta", { canal: canalScope(e), sinal: inp.dataset.ponta, componente: comp }); novoEstado(j);
        msg(tr(comp ? (k ? "simu.d_garra_em" : "simu.d_ponta_em") : (k ? "simu.d_garra_auto" : "simu.d_ponta_auto"), { canal: canalScope(e), comp }), "ok"); }
      catch (er) { msg(er.message, "erro"); } };
  });
  ligaCaixaScope(P, e);
  if (ehTag(e)) { v("#p-params").innerHTML = `<i>${escT(tr("simu.tag_params"))}</i>`; return; }
  try {
    let lst = (await api(`editor/params?nome=${encodeURIComponent(qualificado(e))}&dom=${encodeURIComponent(e.dom)}&typ=${e.typ}`))   // dom/typ: o identificador no arquivo (para o $)
      .filter((q) => !(e.tipo === "TF" && TF_SO_GECKO.includes(q.id)));
    if (ed.sel !== e.nome || vez !== vezProps) return;   // outro bloco, ou uma montagem mais nova já pediu: esta resposta é velha
    // a caixa de texto: o título, o texto e as cores são texto no Gecko, e a interface remota só escreve números (ficam a altura e a largura)
    if (e.tipo === "TEXT") lst = lst.filter((q) => ["height", "width"].includes(q.nome));
    const ctl = e.dom === "CONTROL", ajuda = ctl ? ajudaTipo(e.tipo) : "";
    const ligada = (q) => (q.id && e.par[q.id + "_var"]) || "";          // a variável $ que dá o valor (como no Gecko)
    // enumerações e caixinhas (Marcelo, 24/10: a forma da portadora aparecia como 404): o tipo do parâmetro vem do Gecko
    // (parametros_gecko.json); nenhum desses aceita variável $ (pode_var só em Double e Integer)
    const enumDe = (q) => ENUM_GECKO[q.tipo] || (q.nome === "type" && (e.tipo === "U" || e.tipo === "I") ? ENUM_GECKO.CircuitSourceType : null);
    // o T do PI (Marcelo, 25/10): o Gecko só o mostra (escrever nele não muda nada) — aqui, T = Kp/Ki, calculado e só de leitura
    const kpki = e.tipo === "PI" && [lst.find((q) => q.nome === "r0"), lst.find((q) => q.nome === "a1")];
    const campo = (q) => {
      if (kpki && q.nome === "T") { const [kp, ki] = kpki, t = kp && ki && ki.valor ? kp.valor / ki.valor : NaN;
        return `<input data-derivado="T" value="${escT(isFinite(t) ? si(t, "s") : "–")}" disabled title="${escT(ajudaPar("PI", "T"))}">`; }
      const ops = enumDe(q);
      if (ops) { const atual = ops.find(([c, n]) => c === q.valor || n === q.valor);     // o GETP dá o código antigo (404); o 0–4 também vale
        // a forma "Importada (arquivo)" do SIGNAL só aparece se o bloco já está nela: o FILE (os dados de um arquivo) está fora da paleta
        const vis = ops.filter(([c, , , oculta]) => !oculta || (atual && atual[0] === c));
        return `<select data-p="${q.nome}">${vis.map(([c, , k]) => `<option value="${c}" ${atual && atual[0] === c ? "selected" : ""}>${escT(tr(k))}</option>`).join("")}${atual ? "" : `<option value="${q.valor}" selected>${q.valor}</option>`}</select>`; }
      if (q.tipo === "Boolean") return `<input type="checkbox" class="p-bool" data-p="${q.nome}" ${q.valor > 0.5 ? "checked" : ""}>`;
      return ligada(q) ? `<span class="com-var"><input data-p="${q.nome}" value="${escT(ligada(q))}" class="var" autocomplete="off"><small title="${escT(tr("simu.t_valor_var", { v: ligada(q) }))}">= ${si(q.valor, unidadeVista(q.unidade))}</small></span>`
        : `<input data-p="${q.nome}" value="${q.valor}"${q.pode_var ? ' autocomplete="off"' : ""}>`;
    };
    // nos blocos de controle, o nome legível e a unidade (simu.par.<tipo>.<nome>, PAR_CTL); o do Gecko fica na dica, entre parênteses
    const unPar = (q) => { const uc = ctl ? unidCtl(e.tipo, q.nome) : null; return uc != null ? uc : q.unidade; };
    // e nos do circuito que têm o nome no dicionário (o transformador ideal: n1, n2, a relação e a polaridade)
    const legivel = (q) => ctl || maisimI18n.tem(`simu.par.${e.tipo}.${q.nome}`);
    const linhaPar = (q) => { const aj = legivel(q) ? ajudaPar(e.tipo, q.nome) : "", un = unPar(q);
      const dica = aj ? `${aj} (${q.nome}${q.descricao && q.descricao !== q.nome ? ": " + q.descricao : ""})` : q.descricao;
      return `<label title="${escT(dica)}${q.pode_var && !(kpki && q.nome === "T") ? " · " + escT(tr("simu.t_pode_var")) : ""}"><span>${escT(legivel(q) ? rotuloPar(e.tipo, q.nome) : q.nome)}${un ? ` [${escT(un)}]` : ""}</span>
      ${q.erro ? `<i>${escT(q.erro)}</i>` : campo(q)}</label>`; };
    // num semicondutor, a seção "Perdas": os campos do modo simples do Gecko juntos (uF e rON também valem no circuito: são a
    // queda e a resistência em condução), a conta que ele faz e se há um Pv que use a perda (sem Pv, ela não é calculada)
    const semi = e.dom === "LK" && COM_PERDA.includes(e.tipo), perdas = semi ? lst.filter((q) => CAMPOS_PERDA.includes(q.nome)) : [];
    const pvs = semi ? pvsDe(dados.folhas[folhaAtual], e.nome) : [];
    // o que o bloco de controle faz (simu.descr.<tipo>: a conta, as entradas e as saídas) em cima dos campos; sem campo nenhum,
    // é ela que fica no lugar do "sem parâmetros"
    v("#p-params").innerHTML = (ajuda ? `<div class="aviso descr-bloco">${escT(ajuda)}</div>` : "") +
      (lst.filter((q) => !perdas.includes(q)).map(linhaPar).join("") || (perdas.length || ajuda ? "" : `<i>${escT(tr("simu.sem_params"))}</i>`)) +
      (perdas.length ? `<div class="sec-perdas"><h4>${escT(tr("simu.h_perdas"))}</h4><div class="aviso">${escT(tr("simu.perdas_modelo"))}</div>
        ${e.perda_modo === 2 ? `<div class="aviso perda-detalhada" style="color:${COR.erro}">${escT(tr("simu.perda_detalhada"))}</div>` : ""}${perdas.map(linhaPar).join("")}
        <div class="aviso ${pvs.length ? "com-pv" : "sem-pv"}"${pvs.length ? "" : ` style="color:${COR.erro}"`}>${escT(pvs.length ? tr("simu.aquecido_por", { pv: pvs.map((x) => x.nome).join(", ") }) : tr("simu.sem_pv"))}</div></div>` : "");
    P.querySelectorAll("#p-params input[data-p]").forEach((i) => { const q = lst.find((x) => x.nome === i.dataset.p); if (q && q.pode_var) comVariaveis(i);
      // o número com prefixo (1k, 100µ, 20kHz): embaixo, o que foi entendido na unidade do parâmetro ("= 1 kΩ"); o $nome fica como está
      if (q && i.type !== "checkbox") campoNumero(i, { un: unPar(q), comVar: !!q.pode_var, apos: i.closest(".com-var") || i }); });
    // useExternal (SIGNAL, LIMIT, HYS): os parâmetros que vêm das entradas, que o Gecko ignora aqui, ficam cinza, com a entrada
    // que dá cada um, o número dela no bloco (Marcelo, 24/10: pareciam editáveis); a caixinha muda na hora, antes do Gecko
    const tabExt = EXTERNA[e.tipo];
    const marcaExterna = (sim) => {
      tabExt.pars.forEach(({ par }, k) => {
        const i = P.querySelector(`#p-params [data-p="${par}"]`), l = i && i.closest("label"); if (!l) return;
        if (sim) { i.disabled = true; i.dataset.externo = "1"; } else if (i.dataset.externo) { i.disabled = false; delete i.dataset.externo; }
        l.classList.toggle("p-externo", sim);
        const n = l.querySelector(".nota-ext");
        if (sim && !n) l.insertAdjacentHTML("beforeend", `<small class="nota-ext">${escT(tr("simu.vem_entrada_ext", { k: tabExt.de + k + 1 }))}</small>`);
        if (!sim && n) n.remove();
      });
    };
    const cxExt = tabExt && P.querySelector(`#p-params input[data-p="${tabExt.cx}"]`);
    if (cxExt) { marcaExterna(cxExt.checked); cxExt.addEventListener("change", () => marcaExterna(cxExt.checked)); }
    const mudaParam = async (q, i, txt, fs, onde) => {
      if (txt.startsWith("$") && q && q.pode_var) {                    // $nome: liga à variável (a que não existe é criada com o valor de agora)
        if (!NOME_VAR.test(txt)) { msg(tr("simu.nome_var_erro"), "erro"); i.value = ligada(q) || q.valor; return; }
        const nova = !(txt in (dados.globais || {}));
        await mudaGlobal({ acao: "liga", componente: e.nome, parametro: q.nome, nome: txt, valor: q.valor, folhas: fs },
          (nova ? tr("simu.d_liga_nova", { nome: e.nome, par: q.nome, v: txt, val: si(q.valor, unidadeVista(q.unidade)) }) : `${e.nome}: ${q.nome} ← ${txt} = ${si(dados.globais[txt], unidadeVista(q.unidade))}`) + onde);
        mostraProps(); return;
      }
      if (txt.startsWith("$")) { msg(tr("simu.par_sem_var", { p: q ? q.nome : i.dataset.p }), "erro"); i.value = q ? q.valor : ""; if (i._confere) i._confere(); return; }
      // um número (com prefixo: 1k, 100µ) vai como número; o que não é número fica no campo, com o erro embaixo, e nada vai
      const num = i.tagName === "INPUT" && i.type !== "checkbox" ? lerNumero(txt) : null;
      if (num !== null && !Number.isFinite(num)) {
        if (i._confere) i._confere(true);
        msg(tr(q && q.pode_var ? "simu.par_numero_ou_var" : "simu.par_numero", { p: q ? q.nome : i.dataset.p }), "erro"); return;
      }
      if (q && ligada(q)) {                                              // número no lugar da variável: desliga e fica com o número
        await mudaGlobal({ acao: "desliga", componente: e.nome, parametro: q.nome, valor: num, folhas: fs }, tr("simu.d_desliga_var", { nome: e.nome, par: q.nome, v: textoLido(num, unPar(q))[0], var: ligada(q) }) + onde);
        mostraProps(); return;
      }
      if (e.tipo === "SUBCIRCUIT" && TAMANHO[i.dataset.p]) {            // o tamanho: nos iguais também, com "mudar os N juntos"
        if (!/^\d+$/.test(txt)) { msg(tr("simu.par_inteiro", { p: i.dataset.p }), "erro"); i.value = q ? q.valor : ""; return; }
        await mudaTamanho(e, [[i.dataset.p, +txt]], `${e.nome}: ${i.dataset.p} = ${+txt}`); return;
      }
      const rotulo = i.tagName === "SELECT" && i.selectedOptions[0] ? i.selectedOptions[0].textContent : num !== null ? textoLido(num, q ? unPar(q) : "")[0] : txt;   // a forma pelo nome, no histórico
      await pede("SETP", [qualificado(e), i.dataset.p, num !== null ? num : txt], `${e.nome}: ${i.dataset.p} = ${rotulo}`);
    };
    P.querySelectorAll("[data-p]").forEach((i) => i.onchange = async () => {
      const q = lst.find((x) => x.nome === i.dataset.p), txt = i.type === "checkbox" ? (i.checked ? "1" : "0") : i.value.trim(), fs = alvos(), onde = nosSMs(fs);
      if (i._enviando === txt) return;                                   // o mesmo valor ainda indo (escolher na lista do $ e sair do campo)
      i._enviando = txt;
      try { await mudaParam(q, i, txt, fs, onde); } finally { i._enviando = null; }
    });
  } catch (err) { if (ed.sel === e.nome && vez === vezProps) v("#p-params").innerHTML = `<i>${escT(err.message)}</i>`; }   // o erro de uma resposta velha também não
}
$("bt-editar").onclick = async () => {
  await liga(!ed.ligado);
  try { localStorage.setItem("maisim-simu-travado", ed.ligado ? "0" : "1"); } catch (e) { /* vale até recarregar */ }
};
// a página aberta (ou recarregada) no meio de uma rodada a acompanha; o arquivo dela, que o servidor já diz, só é gravado no fim.
// No preparo a resposta ainda não tem o nome dela, e se ela for recusada volta a de antes: espera calada até ela começar
if (!VISTA_JANELA) (async () => { try {
  let j = await api("editor/rodada");
  while (j.estado === "preparando") { sim.ultimo = null; sim.estado = j.estado; estadoBotoesSim(); mostraRun(); await new Promise((r) => setTimeout(r, 300));
    if (sim.estado !== "preparando") return;               // outra janela avisou da rodada, e esta já a acompanha
    j = await api("editor/rodada"); }
  const viva = j.estado === "rodando" || j.estado === "pausada", esperou = sim.estado === "preparando";
  sim.ultimo = viva ? null : j.arquivo || j.ultimo || null;
  if (viva) acompanha(j); else if (esperou) { sim.estado = j.estado; estadoBotoesSim(); mostraRun(); }
} catch (e) { /* sem rodada */ } })();
// enquanto o nome é pedido (e a pergunta das mudanças não salvas do de antes), a folha em branco atrás, não o circuito de
// antes (Marcelo, 13/12); cancelado, ele volta como estava
// (quem pede a folha em branco conta: o ?novo=1 do começo e cada Novo aberto; ela volta quando o último termina)
let pedindoNovo = 0, novoDaUrl = false;
function folhaEmBranco(mais) { pedindoNovo = Math.max(0, pedindoNovo + mais); document.body.classList.toggle("pedindo-novo", pedindoNovo > 0); }
async function novoCircuito() {
  folhaEmBranco(1);
  try { return await novoCircuitoJa(); } finally { folhaEmBranco(-1); }
}
async function novoCircuitoJa() {
  const usados = new Set([...document.querySelectorAll("#sel-modelo option")].map((o) => o.textContent.replace(/\.ipes$/, "").split("/").pop()));
  let k = 1; while (usados.has(`circuito_${k}`)) k++;
  const r = await modal({ titulo: escT(tr("simu.m_novo_circuito")), texto: escT(tr("simu.m_novo_circuito_t")), ok: escT(tr("simu.criar")),
    campos: [{ nome: "nome", rotulo: escT(tr("simu.m_nome_circuito")), valor: `circuito_${k}`, dica: escT(tr("simu.dica_nome")) }] });   // circuito_k: o nome do arquivo
  const nome = r && r.nome.trim(); if (!nome) return;
  if (!/^[A-Za-z0-9_\-]{1,60}$/.test(nome)) { msg(tr("simu.nome_circuito_erro"), "erro"); return; }
  try { let j;
    if (ed.ligando) await ed.ligando.catch(() => {});    // a página ainda abria o circuito de antes: sem esperar, ele chegava depois e tomava o lugar do novo
    try { j = await api("editor/novo", {}); }
    catch (e) {                                          // mudanças não salvas: salvar e criar, salvar como… e criar, ou descartar e criar
      const modo = await perguntaNaoSalvo(e, "criar"); if (!modo) { msg(tr("simu.novo_cancelado"), ""); return; }
      j = await api("editor/novo", modo === "salvou" ? {} : { modo }); }
    esqueceVivos(); ed.novo = nome; ed.abertoSel = NOVO; dados = Object.assign(j, { arq: nome });
    folhaAtual = "0"; seleciona(null); novoEstado(j); folhaVazia();
    if (typeof recarregaControle === "function") recarregaControle();
    preencheModelos(null, NOVO);
    const q = new URLSearchParams(location.search); q.delete("modelo"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
    msg(tr("simu.novo_feito", { nome }), "ok");
  } catch (e) { msg(e.message, "erro"); }
};
// o nome do circuito aberto de uma gravação (o de origem e a data dela) até ele ser salvo, sem repetir o de um que já existe
function nomeDaGravacao(g) {
  const usados = new Set(listaModelos.map((o) => o.nome.replace(/\.ipes$/, "").split("/").pop()));
  let nome = g.nome; for (let k = 2; usados.has(nome); k++) nome = `${g.nome}_${k}`;
  return nome;
}
// os parâmetros da simulação passam a ser os da gravação: o Δt e o tempo final (no circuito), a amostra e o modo. Se este
// navegador já está com os deste circuito (a página recarregada), fica o que se escolheu nele
function usaSimulacaoDaGravacao(j, g) {
  if (sim.par.modelo === j.arq) return "";
  const sm = usaSimulacaoDoArquivo(j);
  if (g.amostra) Object.assign(sim.par, { amostra: String(g.amostra), amostras: String(g.amostras) });
  sim.par.bancada = g.origem ? "1" : "0";                // (uma origem só as do Run têm: a última janela, a captura, o trecho)
  try { localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); } catch (e) { /* vale até recarregar */ }
  mostraRun(); tituloPlay();
  return sm;
}
// "Abrir o circuito desta simulação" (a lista de gravações, pelo ?novo=1&gravacao=, e o Scope, que chama daqui): o circuito e
// o controle exatos que geraram a gravação, como um circuito novo, sem arquivo — o de origem fica como está, e Salvar pede um
// nome. O Δt, o tempo final, a amostra e o modo (com fim ou Run) passam a ser os da gravação: rodar de novo dá as mesmas curvas
async function abreGravacao(arq) {
  try { let j;
    if (ed.ligando) await ed.ligando.catch(() => {});
    if (!(await garanteEdicao())) return false;
    // o que foi digitado no controle há menos de um segundo ainda não foi ao servidor: vai agora, e conta na pergunta (depois,
    // iria para o circuito da gravação)
    if (typeof ctl !== "undefined" && ctl.timer && !(await guardaControle())) throw new Error(tr("simu.grav_controle"));
    msg(tr("simu.abrindo"));
    try { j = await api("editor/abrir_gravacao", { arq }); }
    catch (e) {                                          // mudanças não salvas: a mesma pergunta do Abrir
      const modo = await perguntaNaoSalvo(e, "abrir"); if (!modo) { msg(tr("simu.abrir_cancelado_fica"), ""); return false; }
      j = await api("editor/abrir_gravacao", modo === "salvou" ? { arq } : { arq, modo }); }
    const g = j.gravacao, nome = nomeDaGravacao(g);
    esqueceVivos(); ed.novo = nome; ed.abertoSel = NOVO; dados = Object.assign(j, { arq: nome });
    folhaAtual = "0"; seleciona(null); novoEstado(j); ajusta();
    if (typeof recarregaControle === "function") recarregaControle();
    preencheModelos(null, NOVO);
    avisa("circuito", { arq: NOVO, outro: true, sujo: true }); avisa("controle");   // a janela do código: o controle da gravação
    const q = new URLSearchParams(location.search); q.delete("modelo"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
    sim.par.modelo = null; const sm = usaSimulacaoDaGravacao(j, g);
    if (g.vivos_n) {                                     // houve movimentos ao vivo: o cartão com o "repetir", como no fim da rodada
      vivosUi.fechado = null; delete $("vivos").dataset.chave;
      desenhaVivos({ estado: "fim", inicio: `gravacao:${g.arq}`, vivos_n: g.vivos_n, arquivo: g.arq }); }
    if (g.origem) anota(tr("simu.grav_run"), "ok");
    if (!g.controle) anota(tr("simu.grav_sem_controle"), "ok");
    msg(tr("simu.grav_aberta", { nome }) + (sm ? ` · ${sm}` : ""), "ok");
    return true;
  } catch (e) {                                          // numa janela: quem pediu estava na lista ou no Scope, e não na linha do cabeçalho
    msg(e.message, "erro");
    await modal({ titulo: escT(tr("simu.grav_nao_abriu")), texto: escT(e.message), cancelar: "" });
    return false;
  }
}
// as colunas da tela (Marcelo, 11/11: "circuito, scope, controle, IA… quatro botões; quando selecionar aparece na tela"):
// cada botão do cabeçalho liga e desliga a sua coluna, e as ligadas dividem a tela lado a lado, sem nada por cima — o
// circuito à esquerda, depois o Scope, o Controle e a IA. Qualquer combinação, sempre com uma ligada. O /maisim/scope abre
// na última rodada (ao vivo enquanto simula), com ?so=rodada: só a seção e os sinais da rodada
const tela = { ws: null, wc: null, wi: null };          // as larguras arrastadas (px): Scope, Controle e IA
try { Object.assign(tela, JSON.parse(localStorage.getItem("maisim-simu-tela") || "{}")); } catch (e) { /* ok */ }
try { const w = parseFloat(localStorage.getItem("maisim-simu-ia-w")); if (w > 0 && !tela.wi) tela.wi = w; } catch (e) { /* a de antes */ }
const urlScope = (arq, so = true) => `/maisim/scope/?${so ? "so=rodada" : ""}${arq ? `${so ? "&" : ""}a=${encodeURIComponent(arq)}` : ""}`.replace(/\?$/, "");
const scopeDeAgora = () => urlScope(simulando() ? null : sim.ultimo);   // com uma rodada andando, ela ao vivo; senão, a última gravada
function guardaTela() { try { localStorage.setItem("maisim-simu-tela", JSON.stringify(tela)); } catch (e) { /* ok */ } }
const col = { circuito: true, scope: false, controle: false };   // a IA: body.com-ia (ccAbre, claude_chat.js)
const IA_ESTREITA = 440;                                 // a IA estreita; a larga é metade da janela (o ⇔)
const MIN_COL = { scope: 360, controle: 560, ia: 360 };   // menos que isso, a coluna não serve (o Controle: 240 da coluna + o código)
// reparte o espaço entre as colunas na proporção do que cada uma pede, sem nenhuma abaixo do mínimo (nem acima do pedido)
function reparte(w, ks, espaco) {
  const min = ks.reduce((a, k) => a + MIN_COL[k], 0);
  if (espaco <= min) { for (const k of ks) w[k] = (MIN_COL[k] * espaco) / (min || 1); return; }
  let livres = [...ks], resto = espaco;
  for (let i = 0; i < ks.length; i++) {                  // quem cairia abaixo do mínimo fica no mínimo; as outras repartem o resto
    const pedido = livres.reduce((a, k) => a + w[k], 0), f = resto / (pedido || 1);
    const presas = livres.filter((k) => w[k] * f < MIN_COL[k]);
    if (!presas.length) { for (const k of livres) w[k] = Math.min(w[k], w[k] * f); return; }
    for (const k of presas) { w[k] = MIN_COL[k]; resto -= MIN_COL[k]; }
    livres = livres.filter((k) => !presas.includes(k));
  }
}
let abaDoca = "scope";                                   // a última coluna da doca ligada (o que já usava a "aba")
let ultimaCol = null;                                    // a última aberta ou arrastada: sem espaço, ela fica com a largura pedida
function posicionaScope() { /* o Scope embaixo saiu (11/11: só colunas); fica para quem ainda chama */ }
const pxVar = (nome) => parseFloat(getComputedStyle(document.body).getPropertyValue(nome)) || 0;
const iaAberta = () => document.body.classList.contains("com-ia");
const doCodigoFora = (k) => (k === "scope" ? document.body.classList.contains("scope-fora") && !document.body.classList.contains("scope-aqui")
  : document.body.classList.contains("codigo-fora") && !document.body.classList.contains("codigo-aqui"));   // a faixa de 200 px (a outra janela)
function marcaColunas() {
  $("bt-circ").classList.toggle("ativo", col.circuito); $("bt-scope").classList.toggle("ativo", col.scope);
  $("bt-ctl").classList.toggle("ativo", col.controle); $("bt-ia").classList.toggle("ativo", iaAberta());
  const bl = $("cc-largura");
  if (bl) { const larga = iaAberta() && iaExpandida(); bl.title = tr(larga ? "cc.t_recolher" : "cc.t_expandir");
    bl.setAttribute("aria-label", tr(larga ? "cc.a_recolher" : "cc.a_expandir")); bl.classList.toggle("ativo", larga); }
}
// as larguras em px. Cada coluna tem um mínimo que ainda serve (MIN_COL: o Controle com a coluna dele e o código). O circuito
// fica com o resto (360 px; editando, 320 + a paleta + o painel da direita) e é o primeiro a ceder, até 240 px. Sem espaço,
// a última coluna aberta ou arrastada fica com a largura pedida até onde as outras ainda cabem no mínimo delas, e as outras
// encolhem na proporção. Sem o circuito, a primeira coluna ligada fica com o resto
function distribui() {
  const b = document.body.classList, st = document.body.style;
  if (VISTA_CODIGO) { col.circuito = false; col.scope = false; col.controle = true; }   // a janela do código: só o Controle (e a IA)
  if (!col.circuito && !col.scope && !col.controle && !iaAberta()) col.circuito = true;   // nenhuma: o circuito volta
  const sc = col.scope, ct = col.controle, ia = iaAberta();
  b.toggle("com-scope", sc || ct); b.toggle("col-scope", sc); b.toggle("col-ctl", ct); b.toggle("circ-oculto", !col.circuito);   // (o sem-circuito é outro: nenhum circuito aberto)
  $("col-scope").classList.toggle("primeira", !col.circuito && sc);
  $("col-ctl").classList.toggle("primeira", !col.circuito && !sc && ct);
  $("gaveta-ia").classList.toggle("primeira", !col.circuito && !sc && !ct);
  marcaColunas();
  if (b.contains("movel")) { for (const v of ["--w-sc", "--w-ct", "--w-ia", "--w-scope"]) st.removeProperty(v); return; }   // uma vista de cada vez
  const total = innerWidth - pxVar("--maisim-nav-w"), uma = (sc ? 1 : 0) + (ct ? 1 : 0) === 1;
  const w = { scope: sc ? (doCodigoFora("scope") ? 200 : tela.ws || total * (uma ? 0.46 : 0.36)) : 0,
              controle: ct ? (doCodigoFora("controle") ? 200 : tela.wc || total * (uma ? 0.46 : 0.36)) : 0,
              ia: ia ? tela.wi || IA_ESTREITA : 0 };
  const vis = ["scope", "controle", "ia"].filter((k) => w[k] > 0), soma = (ks) => ks.reduce((a, k) => a + w[k], 0);
  const minDe = (ks) => ks.reduce((a, k) => a + MIN_COL[k], 0);
  const cabe = (ks, espaco) => {                         // a prioridade primeiro, até onde as outras ainda cabem no mínimo
    if (soma(ks) <= espaco) return;
    const p = ks.includes(ultimaCol) ? ultimaCol : null, outras = ks.filter((k) => k !== p);
    if (p) w[p] = Math.max(MIN_COL[p], Math.min(w[p], espaco - minDe(outras)));
    reparte(w, outras, espaco - (p ? w[p] : 0));
    if (p && espaco < minDe(ks)) reparte(w, ks, espaco);  // nem os mínimos cabem: todas na proporção dos mínimos
  };
  if (col.circuito) {
    const circ = b.contains("editando") ? 320 + pxVar("--w-paleta") + pxVar("--w-props") : 360;
    cabe(vis, Math.max(total - circ, Math.min(minDe(vis), total - 240)));   // o circuito cede primeiro, até 240 px
  } else if (vis.length) {
    const resto = vis.slice(1);
    for (const k of resto) w[k] = Math.max(w[k], MIN_COL[k]);
    cabe(resto, total - MIN_COL[vis[0]]);
    w[vis[0]] = total - soma(resto);
  }
  for (const k of vis) w[k] = Math.floor(w[k]);
  st.setProperty("--w-sc", `${w.scope}px`); st.setProperty("--w-ct", `${w.controle}px`); st.setProperty("--w-ia", `${w.ia}px`);
  st.setProperty("--w-scope", `${w.scope + w.controle}px`);
}
const reajusta = () => setTimeout(() => dados && ajusta(), 60);   // o desenho no espaço que sobrou
function mostraDoca(aba) {                               // liga a coluna (não desliga a outra)
  if (VISTA_CODIGO) aba = "controle";
  if (!col[aba]) ultimaCol = aba;
  abaDoca = aba; col[aba] = true;
  if (aba === "scope" && !$("if-scope").getAttribute("src")) $("if-scope").src = scopeDeAgora();
  if (aba === "controle" && typeof abreControle === "function") abreControle();
  distribui(); reajusta();
}
function escondeDoca(aba) { col[aba] = false; if (abaDoca === aba) abaDoca = col.scope ? "scope" : "controle"; distribui(); reajusta(); }
function mostraScope(on, url) {                          // liga ou desliga só o Scope (o fim da rodada o abre ao lado do Controle)
  if (VISTA_CODIGO) { mostraDoca("controle"); return; }
  const f = $("if-scope");
  if (on) { abaDoca = "scope"; col.scope = true; if (url) f.src = url; else if (!f.getAttribute("src")) f.src = scopeDeAgora(); }
  else { col.scope = false; if (abaDoca === "scope") abaDoca = "controle"; }
  distribui(); reajusta();
}
function alternaColuna(nome) {
  if (nome === "ia") { if (typeof ccAbre === "function") ccAbre(); return; }
  if (typeof projeto !== "undefined" && projeto.noTrilho()) {   // da tela Controle do trilho para uma coluna: a tela sai e a coluna fica à vista
    projeto.fechaTela(nome === "controle"); if (col[nome]) return; }
  const ligadas = ["circuito", "scope", "controle"].filter((k) => col[k]).length + (iaAberta() ? 1 : 0);
  if (col[nome] && ligadas <= 1) return;                 // a última fica
  if (nome === "circuito") { col.circuito = !col.circuito; distribui(); reajusta(); return; }
  if (col[nome]) escondeDoca(nome); else mostraDoca(nome);
}
const iaLarga = () => Math.round((innerWidth - pxVar("--maisim-nav-w")) / 2);
function iaExpandida() { return (tela.wi || IA_ESTREITA) > (IA_ESTREITA + iaLarga()) / 2; }   // a pedida (sem espaço, ela pode estar menor)
function alternaLarguraIA() { tela.wi = iaExpandida() ? IA_ESTREITA : iaLarga(); ultimaCol = "ia"; guardaTela(); distribui(); reajusta(); }
// arrastar a divisória de uma coluna (e a borda da IA) muda a largura dela. body.redimensionando tira o mouse dos iframes (o
// Scope) e a captura do ponteiro segura o arraste: antes, passar por cima do Scope perdia o arraste da IA
function arrastaColuna(alca, nome) {
  alca.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return; ev.preventDefault();
    const el = nome === "ia" ? $("gaveta-ia") : $(nome === "scope" ? "col-scope" : "col-ctl"), chave = { scope: "ws", controle: "wc", ia: "wi" }[nome];
    const k = el.offsetWidth / (el.getBoundingClientRect().width || 1), x0 = ev.clientX, w0 = el.offsetWidth;   // o zoom do MaiSim
    ultimaCol = nome; alca.classList.add("arrastando"); document.body.classList.add("redimensionando"); document.body.style.cursor = "col-resize";
    try { alca.setPointerCapture(ev.pointerId); } catch (e) { /* sem captura: os eventos da janela bastam */ }
    const mexe = (e) => { tela[chave] = Math.round(Math.max(200, w0 + (x0 - e.clientX) * k)); distribui(); };
    const solta = () => {
      removeEventListener("pointermove", mexe); removeEventListener("pointerup", solta); removeEventListener("pointercancel", solta);
      alca.classList.remove("arrastando"); document.body.classList.remove("redimensionando"); document.body.style.cursor = "";
      if (el.offsetWidth) tela[chave] = el.offsetWidth;   // a que coube
      guardaTela(); distribui(); dados && ajusta();
    };
    addEventListener("pointermove", mexe); addEventListener("pointerup", solta); addEventListener("pointercancel", solta);
  });
}
$("bt-circ").onclick = () => alternaColuna("circuito");
$("bt-scope").onclick = () => alternaColuna("scope");
$("bt-ctl").onclick = () => alternaColuna("controle");
$("bt-ia").onclick = () => alternaColuna("ia");
arrastaColuna($("div-scope"), "scope"); arrastaColuna($("div-ctl"), "controle"); arrastaColuna($("ia-borda"), "ia");
$("ia-borda").addEventListener("dblclick", alternaLarguraIA);
$("cc-largura").onclick = alternaLarguraIA;
addEventListener("resize", distribui);
new MutationObserver(distribui).observe(document.body, { attributes: true, attributeFilter: ["class"] });   // a paleta, o painel, a outra janela…
distribui();

$("busca").oninput = () => ed.catalogo && desenhaPaleta();
async function salvaNaBiblioteca(e) {
  const r = await modal({ titulo: escT(tr("simu.m_salvar_lib")), texto: tr("simu.m_salvar_lib_t_html", { nome: nomeSub(e.nome) }),
    campos: [{ nome: "nome", rotulo: escT(tr("simu.m_nome_lib")), valor: "", dica: escT(tr("simu.dica_nome")) }], ok: escT(tr("simu.salvar")) });
  const nome = r && r.nome.trim(); if (!nome) return;
  const corpo = { acao: "salvar", nome: e.nome, folha: folhaAtual, nome_lib: nome };
  msg(tr("simu.salvando_lib"));
  try { let j;
    try { j = await api("editor/biblioteca", corpo); }
    catch (er) { if (!pedeConfirmar(er) || !(await confirma(escT(tr("simu.sobrescrever_t")), escT(perguntaDe(er)), escT(tr("simu.sobrescrever")), true))) throw er;
      j = await api("editor/biblioteca", Object.assign(corpo, { sobrescrever: true })); }
    const s = ed.sujo; novoEstado(j); marcaSujo(s); msg(tr("simu.salvo_lib", { nome: nomeSub(e.nome), arq: j.salvo }), "ok");
    await carregaBiblioteca(); recarregaModelos($("sel-modelo").value);
  } catch (er) { msg(er.message, "erro"); }
}
// Salvar (Ctrl+S, disquete): por cima do arquivo aberto, se ele é seu (os seus circuitos ou a biblioteca); senão, Salvar como
// fechar a janela do MaiSim com mudanças não salvas, quando fechar desliga o MaiSim (o lançador do "só usar" vigia: o
// maisim-nav.js marca maisimVigiada): o aviso do navegador ("Sair do site?"; o texto é dele, no idioma dele). O circuito não
// se perde (o Gecko fica no ar com ele), mas a pessoa fica sabendo. Não nas trocas de página dentro do MaiSim (o maisim-nav.js marca o clique: o circuito fica no Gecko e a página seguinte o
// retoma) nem na janela à parte do código (a principal continua com o circuito)
addEventListener("beforeunload", (ev) => {
  if (!window.maisimVigiada || !(ed.sujo || ed.novo) || Date.now() - (window.maisimNavegando || 0) < 5000 || new URLSearchParams(location.search).get("janela") === "1") return;
  ev.preventDefault(); ev.returnValue = "";
});
function marcaSujo(s) { ed.sujo = !!s; $("bt-salvar").classList.toggle("sujo", ed.sujo); $("bt-salvar").title = tr(ed.sujo ? "simu.t_salvar_sujo" : "simu.t_salvar"); }
async function salvar() {
  if (dados && dados.fechado) { msg(tr("simu.nada_salvar"), "erro"); return; }
  if (!(await garanteEdicao())) return;
  // o servidor diz se o arquivo aberto é seu; se ele não souber (reiniciado), vale o da lista que a página mostra
  const it = listaModelos.find((o) => o.arq === $("sel-modelo").value && o.pasta);
  const d = (dados && dados.dono) || (it && { pasta: it.pasta, nome: it.nome.replace(/\.ipes$/, "") }), m = d && [null, d.pasta, d.nome];
  const comp = !ed.novo && dados && dados.compartilhado;   // compartilhado com você: Pode ver salva uma cópia nos seus
  if (comp && comp.papel !== "editar") return salvarComo({ titulo: escT(tr("simu.comp_copia_titulo")), texto: escT(tr("simu.comp_copia_texto", { dono: comp.dono })) });
  if (ed.novo || !m) return salvarComo();
  msg(tr("simu.salvando"));
  try { const j = await api("editor/salvar", { nome: m[2], pasta: m[1], sobrescrever: true }); novoEstado(j); marcaSujo(false); msg(tr("simu.salvo", { arq: j.salvo }), "ok");
    if (m[1] === "subcircuitos") carregaBiblioteca();
    if (m[1] === "compartilhado") await depoisDeSalvarCompartilhado(j, comp);
    contaSalvou(); }
  catch (e) { msg(e.message, "erro"); }
}
// ---------------------------------------------------------------- Compartilhados comigo (o servidor: nuvem_compartilhados.py)
// os pedidos que gravam no disco e falam com a nuvem levam o X-MaiSim (só a página do MaiSim)
async function apiComp(acao, corpo) {
  const r = await fetch(`nuvem/compartilhados${acao ? "/" + acao : ""}`, corpo ? { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) } : {});
  const j = await r.json().catch(() => null);
  if (!r.ok || !j) throw new Error((j && j.erro) || r.statusText);
  return j;
}
const compErro = (c) => maisimI18n.tem(`simu.comp_erro_${c}`) ? tr(`simu.comp_erro_${c}`) : tr("simu.comp_erro", { erro: c });
// Pode editar, salvo no lugar: no online, o servidor já mandou ao dono (j.envio); no PC, vai pelo painel Nuvem (manual,
// como os seus). Um conflito (o dono, ou outra pessoa, mudou depois): nada se sobrescreve, a pessoa escolhe
async function depoisDeSalvarCompartilhado(j, comp) {
  const c = j.compartilhado || comp || {}, e = j.envio, dono = c.dono || "?";
  if (!e) { msg(tr("simu.comp_salvo_aqui", { dono }), "ok"); return; }
  if (!e.erro) { msg(tr(e.enviado ? "simu.comp_enviado" : "simu.salvo", { dono, v: e.versao, arq: j.salvo }), "ok"); return; }
  if (e.erro === "so_ver") { msg(tr("simu.comp_virou_ver", { dono }), "erro"); return; }
  if (e.erro !== "conflito") { msg(tr("simu.comp_nao_enviou", { erro: compErro(e.erro) }), "erro"); return; }
  const r = await modal({ titulo: escT(tr("simu.comp_conflito_titulo")), texto: escT(tr("simu.comp_conflito_texto", { dono })), largo: true,
    ok: escT(tr("simu.comp_minha")), cancelar: escT(tr("simu.comp_depois")),
    extra: [{ rotulo: escT(tr("simu.comp_duas")), valor: "duas" }, { rotulo: escT(tr("simu.comp_nuvem")), valor: "nuvem" }] });
  if (!r) { msg(tr("simu.comp_conflito_depois", { dono }), "erro"); return; }
  await resolveCompartilhado(c.id, r._botao || "minha", dono);
}
// as três escolhas do conflito. "nuvem" e "duas" trocam o arquivo aberto: fecha o circuito antes (o servidor nunca troca
// o aberto) e abre depois o que ficou (a cópia sua, em "duas"; a versão de lá, em "nuvem")
async function resolveCompartilhado(id, escolha, dono) {
  const arq = $("sel-modelo").value, ligado = !!ed.ligado;
  if (escolha !== "minha") {
    await fechaCircuito();
    if (ed.abertoSel) { msg(tr("simu.comp_conflito_depois", { dono }), "erro"); return; }
  }
  let abrir = escolha === "minha" ? null : arq;
  try {
    const r = await apiComp("resolver", { id, escolha });
    if (escolha === "duas" && r.copia) abrir = r.copia;
    msg(tr(`simu.comp_resolvido_${escolha}`, { dono, v: r.versao, copia: (r.copia || "").split(/[\\/]/).pop().replace(/\.ipes$/, "") }), "ok");
  } catch (e) { msg(tr("simu.comp_nao_resolveu", { erro: compErro(e.message) }), "erro"); }
  if (abrir) await abreArquivo(abrir, ligado);
}
async function abreArquivo(arq, ligado) {             // abre no editor um arquivo da lista (no mesmo modo: editando ou não)
  try { await recarregaModelos(arq); $("sel-modelo").value = arq; mostraModelo(); if (ligado) await liga(true); else await carrega(arq); }
  catch (e) { msg(e.message, "erro"); }
}
// abrir um compartilhado: a versão nova desce (se aqui nada mudou e ele não está aberto) e o editor o abre
async function abreCompartilhado(id) {
  msg(tr("simu.comp_abrindo"));
  try {
    const r = await apiComp("abrir", { id });
    await recarregaModelos($("sel-modelo").value);
    if (r.arq === $("sel-modelo").value && !r.baixou) { msg(tr(r.espera ? "simu.comp_nova_espera" : "simu.comp_ja_aberto"), r.espera ? "" : "ok"); return; }
    $("sel-modelo").value = r.arq; mostraModelo(); $("sel-modelo").dispatchEvent(new Event("change"));
  } catch (e) { msg(tr("simu.comp_nao_abriu", { erro: compErro(e.message) }), "erro"); }
}
// salvou: o aviso de "circuitos para enviar" no ícone da nuvem (o botão do topo e o trilho) na hora, sem esperar os 2 min
function contaSalvou() { if (typeof atualizaConta === "function") atualizaConta(); }
async function salvarComo({ titulo = escT(tr("simu.m_salvar_como")), texto = escT(tr("simu.m_salvar_como_t")) } = {}) {
  if (dados && dados.fechado) { msg(tr("simu.nada_salvar"), "erro"); return false; }
  // o nome sugerido (circuito, _copia) é nome de arquivo: fica como está (escapado para o value: o de uma pasta extra pode ter qualquer caractere)
  const r = await modal({ titulo, texto,
    campos: [{ nome: "nome", rotulo: escT(tr("simu.m_nome_arquivo")), valor: escT(ed.novo || ((dados.arq || "circuito").split("/").pop().replace(/\.ipes$/, "").replace(/^\(.*\)$/, "circuito") + "_copia")) }], ok: escT(tr("simu.salvar")) });
  const nome = r && r.nome.trim(); if (!nome) return false;
  const layoutAntes = circuitoDoLayout();
  try { let j;
    try { j = await api("editor/salvar", { nome }); }
    catch (e) { if (!pedeConfirmar(e) || !(await confirma(escT(tr("simu.sobrescrever_t")), escT(perguntaDe(e)), escT(tr("simu.sobrescrever")), true))) throw e;
      j = await api("editor/salvar", { nome, sobrescrever: true }); }
    novoEstado(j); marcaSujo(false); msg(tr("simu.salvo_em", { arq: j.salvo }), "ok"); levaLayout(layoutAntes, circuitoDoLayout()); contaSalvou();
    const lst = await api("modelos");                   // leitura: repete uma vez se a conexão cair
    ed.novo = null; ed.abertoSel = j.salvo; preencheModelos(lst, j.salvo);
    const q = new URLSearchParams(location.search); q.set("modelo", j.salvo); history.replaceState(null, "", "?" + q.toString());
    if (typeof cc !== "undefined" && cc.aberto) atualizaChat();   // a conversa com o Claude segue o circuito (nome novo)
    return true;
  } catch (e) { msg(e.message, "erro"); return false; }
};

// ---------------------------------------------------------------- campo com busca: até 10 sugestões, filtradas enquanto digita
// (nome igual > começa com > contém > as letras na ordem); setas e Enter escolhem, Esc fecha; escolher dispara "change"
function pontua(q, s) {
  const a = s.toLowerCase(); q = q.toLowerCase();
  if (!q) return 1;
  if (a === q) return 1000;
  if (a.startsWith(q)) return 500 - a.length;
  const i = a.indexOf(q); if (i >= 0) return 300 - i - a.length / 100;
  let k = 0; for (const ch of a) if (ch === q[k]) k++;
  return k === q.length ? 100 - a.length : -1;
}
// limite: quantas sugestões mostrar; tudoAoFocar: ao entrar no campo mostra todas (as primeiras), e digitar filtra
function comBusca(inp, opcoes, { limite = 10, tudoAoFocar = false } = {}) {
  const caixa = document.createElement("div"); caixa.className = "sugestoes"; inp.parentElement.style.position = "relative"; inp.after(caixa);
  let lista = [], i = -1, recemFocado = false;
  const fecha = () => { caixa.style.display = "none"; i = -1; };
  const mostra = () => {
    const q = tudoAoFocar && recemFocado ? "" : inp.value.trim();
    lista = opcoes.map((o) => [pontua(q, o.v), o]).filter(([p]) => p >= 0).sort((a, b) => b[0] - a[0]).slice(0, limite).map(([, o]) => o);
    const total = opcoes.filter((o) => pontua(q, o.v) >= 0).length;
    caixa.innerHTML = lista.map((o, k) => `<div class="sug${k === i ? " atual" : ""}" data-k="${k}"><b>${escT(o.v)}</b><small>${escT(o.d || "")}</small></div>`).join("") +
      (total > lista.length ? `<div class="mais">${escT(tr("simu.digite_mais", { n: total - lista.length }))}</div>` : "") + (lista.length ? "" : `<div class="mais">${escT(tr("simu.nada_com", { q }))}</div>`);
    caixa.style.display = "";
  };
  const escolhe = (o) => { inp.value = o.v; fecha(); inp.dispatchEvent(new Event("change")); };
  inp.addEventListener("focus", () => { inp.select(); recemFocado = true; mostra(); });
  inp.addEventListener("input", () => { i = -1; recemFocado = false; mostra(); });
  inp.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown" || ev.key === "ArrowUp") { ev.preventDefault(); if (caixa.style.display === "none") mostra();
      i = Math.max(0, Math.min(lista.length - 1, i + (ev.key === "ArrowDown" ? 1 : -1))); mostra(); }
    else if (ev.key === "Enter" && i >= 0 && lista[i]) { ev.preventDefault(); escolhe(lista[i]); }
    else if (ev.key === "Escape") { ev.stopPropagation(); fecha(); }
  });
  caixa.addEventListener("mousedown", (ev) => { const d = ev.target.closest(".sug"); if (d) { ev.preventDefault(); escolhe(lista[+d.dataset.k]); } });
  inp.addEventListener("blur", () => setTimeout(fecha, 120));
  fecha();
}
// os parâmetros que são uma enumeração no Gecko: [o código que ele grava e o GETP devolve, o código novo que o SETP também
// aceita, a chave do texto]. ControlSourceType (a forma do SIGNAL, do FILE e do RANDOM): 402–406 (o 0–4 da dica do Gecko
// é o código novo); CircuitSourceType (o tipo das fontes U, I, MMF, HEAT-SOURCE, DT): as três abas do diálogo do Gecko
const ENUM_GECKO = {
  ControlSourceType: [[402, 0, "simu.forma_seno"], [403, 1, "simu.forma_tri"], [404, 2, "simu.forma_ret"], [405, 3, "simu.forma_aleat"], [406, 4, "simu.forma_arq", true]],   // true: fora da lista (o FILE está oculto)
  CircuitSourceType: [[401, 0, "simu.fonte_cc"], [402, 1, "simu.fonte_seno"], [400, 2, "simu.fonte_sinal"]],
};
// o $ num parâmetro que aceita variável (Marcelo, 24/10): a lista das variáveis globais do circuito ("$Vin = 10") embaixo do
// campo, filtrada pelo que vem depois do $; ↑/↓ marcam, Enter ou Tab escolhem a marcada, Esc fecha, o clique escolhe;
// escolher é como digitar o nome (o "change" do campo liga o parâmetro à variável). Sem nenhuma marcada, Enter e Tab valem o
// que foi digitado (um $nome novo cria a variável, como antes, mesmo com outra parecida na lista)
function comVariaveis(inp) {
  const lbl = inp.closest("label") || inp.parentElement;
  const caixa = document.createElement("div"); caixa.className = "sugestoes sug-vars"; caixa.title = "";   // title vazio: sem a dica do Gecko (a do label) por cima da lista
  lbl.style.position = "relative"; lbl.appendChild(caixa);
  let lista = [], i = -1;
  const aberta = () => caixa.style.display !== "none";
  const fecha = () => { caixa.style.display = "none"; i = -1; };
  const mostra = () => {
    const txt = inp.value.trim();
    if (!txt.startsWith("$")) { fecha(); return; }
    const g = Object.entries((dados && dados.globais) || {});
    lista = g.map(([k, x]) => [pontua(txt.slice(1), k.slice(1)), k, x]).filter(([p]) => p >= 0)
      .sort((a, b) => b[0] - a[0] || a[1].localeCompare(b[1], undefined, { sensitivity: "base" })).slice(0, 10);
    caixa.innerHTML = lista.map(([, k, x], n) => `<div class="sug${n === i ? " atual" : ""}" data-k="${n}"><b>${escT(k)}</b><small>= ${escT(x)}</small></div>`).join("")
      || `<div class="mais">${escT(g.length ? tr("simu.nada_com", { q: txt }) : tr("simu.vars_sug_vazio"))}</div>`;
    caixa.style.display = "";
  };
  const escolhe = (n) => { inp.value = lista[n][1]; fecha(); inp.dispatchEvent(new Event("change")); };
  inp.addEventListener("input", () => { i = -1; mostra(); });
  inp.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      if (!inp.value.trim().startsWith("$")) return;
      ev.preventDefault(); if (!aberta()) mostra(); if (!lista.length) return;
      i = i < 0 ? (ev.key === "ArrowDown" ? 0 : lista.length - 1) : Math.max(0, Math.min(lista.length - 1, i + (ev.key === "ArrowDown" ? 1 : -1))); mostra();
    } else if ((ev.key === "Enter" || ev.key === "Tab" && !ev.shiftKey) && aberta() && lista[i]) { ev.preventDefault(); escolhe(i); }
    else if (ev.key === "Escape" && aberta()) { ev.preventDefault(); ev.stopPropagation(); fecha(); }
  });
  caixa.addEventListener("mousedown", (ev) => { ev.preventDefault(); const d = ev.target.closest(".sug"); if (d) escolhe(+d.dataset.k); });   // sem tirar o foco do campo
  inp.addEventListener("blur", () => setTimeout(fecha, 120));
  fecha();
}
function nosDaFolha() {                              // rótulos de nó da folha aberta (conexões e terminais), para o voltímetro
  const f = dados.folhas[folhaAtual], s = new Set(f.fios.map((w) => w.rotulo).filter(Boolean));
  for (const e of f.elementos) if (e.dom === "LK") for (const r of [...e.entradas, ...e.saidas]) if (r) s.add(r);
  return [...s].sort((a, b) => a.localeCompare(b, "pt", { numeric: true }));
}
function nosTermicos() {                             // rótulos térmicos da folha aberta (conexões e terminais da rede térmica), para o TEMP
  const f = dados.folhas[folhaAtual], s = new Set(f.fios.filter((w) => w.dom === "THERM").map((w) => w.rotulo).filter(Boolean));
  for (const e of f.elementos) if (e.dom === "THERM") for (const t of e.terminais) if (t.rotulo) s.add(t.rotulo);
  return [...s].sort((a, b) => a.localeCompare(b, "pt", { numeric: true }));
}

// ---------------------------------------------------------------- fios: W liga e desliga o modo fio (como no Gecko)
// Clique num terminal (ou num ponto da grade) começa; cada clique põe um canto, e o trecho até o mouse vai em L; clicar
// num terminal ou noutro fio termina (duplo clique e Enter também); Backspace tira o último canto; Esc desfaz o fio.
// Quem liga é o Gecko: o servidor escreve o fio no arquivo e ele reabre (ver servidor.py, fio_novo).
// LK = Leistungskreis (o circuito de potência, no Gecko)
// o domínio no texto (no idioma da página): nomeDom "de potência" (conexão de potência), ladoDom "no lado de potência"; outro: ""
const nomeDom = (d) => { const k = "simu.dom_" + d; return maisimI18n.tem(k) ? tr(k) : ""; };
const ladoDom = (d) => { const k = "simu.lado_dom_" + d; return maisimI18n.tem(k) ? tr(k) : ""; };
const nSel = (n, m) => tr("simu.sel_resumo", { comps: tr("simu.n_comps", { n }), fios: tr("simu.n_fios", { n: m }) });   // "2 componente(s) e 1 conexão(ões)"
const chaveFio = (w) => JSON.stringify(w.pts);
const fioSelecionado = () => (dados && ed.fioSel && dados.folhas[folhaAtual].fios.find((w) => chaveFio(w) === ed.fioSel)) || null;
function selecionaFio(w) { ed.sel = null; ed.fioSel = w ? chaveFio(w) : null; ed.multi.clear(); ed.multiFios.clear(); desenha(); mostraProps(); }
let cacheLig = { f: null, m: null };
function pontosDeLigacao() {                       // "x,y" → domínio: terminais e pontos de fio da folha
  const f = dados.folhas[folhaAtual];
  if (cacheLig.f === f) return cacheLig.m;
  const m = new Map();
  for (const w of f.fios) for (const p of w.pts) m.set(p.join(","), w.dom);
  for (const e of f.elementos) for (const t of e.terminais || []) m.set(`${t.x},${t.y}`, t.dom || (e.dom === "CONTROL" || e.dom === "THERM" ? e.dom : "LK"));
  cacheLig = { f, m }; return m;
}
// os pontos de uma conexão, um por passo da grade (como o servidor grava: expande)
function expandeCantos(c) {
  const pts = [c[0]];
  for (let i = 1; i < c.length; i++) { const [x0, y0] = c[i - 1], [x1, y1] = c[i], sx = Math.sign(x1 - x0), sy = Math.sign(y1 - y0);
    for (let k = 1; k <= Math.abs(x1 - x0) + Math.abs(y1 - y0); k++) pts.push([x0 + sx * k, y0 + sy * k]); }
  return pts;
}
// terminal do SM solto num ponto de ligação (o gesto natural de "ligar ao nó"): o terminal fica onde está (na borda: o
// lado do borne no bloco não muda) e o MaiSim desenha a conexão dele até o ponto, em L — horizontal primeiro ou vertical
// primeiro, o que não passar por um terminal ou ponta de conexão (no Gecko, ponta em cima de conexão liga: seria uma
// ligação que ninguém pediu). Os dois passam: não liga e diz onde
async function ligaTerminal(e, alvo, domAlvo) {
  const domT = e.dom === "CONTROL" || e.dom === "THERM" ? e.dom : "LK";   // o terminal térmico liga na rede térmica (o fio THERM)
  desenha();                                             // o terminal volta ao lugar dele (a prévia do arrasto sai)
  if (domAlvo !== domT) { msg(tr("simu.dom_nao_liga", { nome: e.nome, d1: nomeDom(domT), p: alvo, d2: nomeDom(domAlvo) }), "erro"); return; }
  const P = [e.x, e.y], f = dados.folhas[folhaAtual];
  const pontas = new Set(f.fios.flatMap((w) => [w.pts[0], w.pts[w.pts.length - 1]].map((q) => q.join(","))));
  for (const x of f.elementos) for (const q of x.terminais || []) pontas.add(`${q.x},${q.y}`);
  const reto = P[0] === alvo[0] || P[1] === alvo[1];
  const caminhos = reto ? [[P, alvo]] : [[P, [alvo[0], P[1]], alvo], [P, [P[0], alvo[1]], alvo]];
  const bloqueio = (c) => expandeCantos(c).slice(1, -1).find((q) => pontas.has(q.join(",")));
  const cantos = caminhos.find((c) => !bloqueio(c));
  if (!cantos) { msg(tr("simu.nao_liguei", { nome: e.nome, alvo, pontos: caminhos.map(bloqueio).join(tr("simu.sep_e")) }), "erro"); return; }
  const fs = alvos(), descr = tr("simu.d_ligado_a", { nome: e.nome, alvo }) + nosSMs(fs);
  msg(tr("simu.ligando"));
  try { novoEstado(await api("editor/fio", { cantos, dom: domT, folhas: fs, descr })); msg(tr("simu.d_ligado_por_fio", { descr }), "ok"); }
  catch (er) { msg(er.message, "erro"); }
}
function modoFio(on, quieto = false) {
  if (on && simulando()) { avisaTrava(); return; }
  if (on) { if (ed.conector) modoConector(false); escolhe(null); ed.sel = null; ed.fioSel = null; mostraProps(); }
  Object.assign(ed.fio, { modo: on, cantos: [], dom: null, solto: false });
  document.body.classList.toggle("modo-fio", on); $("bt-fio").classList.toggle("ativo", on);
  if (!quieto) msg(on ? tr("simu.modo_fio") : "");
  desenha();
}
// a conexão desfeita (Esc, Backspace até o começo, Ctrl+Z, terminada): no W a ferramenta continua; a puxada de um terminal
// (sem o W) sai dela, sem mexer na mensagem
function largaFio() { const F = ed.fio; F.cantos = []; F.dom = null; if (F.solto) modoFio(false, true); else previaFio(); }
// puxar a conexão direto de um terminal (Marcelo, 13/12: "com o mouse sobre um terminal já dá para começar a conexão, sem
// apertar W"): sem ferramenta nenhuma, o mouse num borne de componente acende o ponto e a cruz; apertar ali é o 1º clique
// do W naquele ponto (o domínio é o do borne: potência, controle ou térmico; a mesma prévia em L). Arrastar e soltar noutro
// ponto de ligação termina num gesto só; soltar no vazio põe um canto ali e a conexão continua (nada se perde; Esc
// desiste); clicar sem arrastar deixa a conexão começada, e os cantos e o fim são cliques, como no W. Terminada ou
// desfeita, volta a não ter ferramenta. Alt + apertar no borne: o conector (C) naquele ponto, o campo do nome ali mesmo.
// Só editando (o cadeado aberto), sem rodada, no PC (no celular o toque no borne continua selecionando a peça). O terminal
// de um subcircuito (o TERM, por dentro) não conta: arrastá-lo é mudá-lo de lugar
function terminalSob(ev) {
  if (MOVEL || !dados || !ed.ligado || ed.colocar || ed.fio.modo || ed.conector || simulando() || (dados && dados.fechado)) return null;
  const r = $("svg").getBoundingClientRect(); if (!r.width || !ver.w) return null;
  const x = (ver.x + (ev.clientX - r.left) / r.width * ver.w) / G, y = (ver.y + (ev.clientY - r.top) / r.height * ver.h) / G;
  const p = [Math.round(x), Math.round(y)], pxG = r.width / ver.w * G;           // pixels por passo da grade (o zoom)
  if (Math.hypot(x - p[0], y - p[1]) > Math.min(0.45, Math.max(0.3, 8 / pxG))) return null;   // ~8 px em volta do ponto
  if (!pontosDeLigacao().has(p.join(","))) return null;                          // (o mapa guardado: o mouse anda sem varrer a folha)
  const f = dados.folhas[folhaAtual]; let dom = null;
  for (const e of f.elementos) {
    if (e.tipo === "TERM" && e.x === p[0] && e.y === p[1]) return null;
    if (e.tipo === "TERM") continue;
    for (const t of e.terminais || []) if (t.x === p[0] && t.y === p[1]) dom = dom || domTerm(e, t);
  }
  return dom ? { p, dom } : null;                     // (fora da folha de um SM: o terminaFio avisa, como no W)
}
function realcaTerminal(t) {
  const svg = $("svg"), velho = document.getElementById("alvo-terminal"), k = t ? t.p.join(",") : "";
  if (velho && velho.dataset.p === k && velho.isConnected) return;
  if (velho) velho.remove();
  svg.classList.toggle("sobre-terminal", !!t);
  if (t) no("circle", { id: "alvo-terminal", "data-p": k, cx: t.p[0] * G, cy: t.p[1] * G, r: 0.4 * G, fill: "rgba(27,127,42,.22)", stroke: COR.liga, "stroke-width": 1.4, "pointer-events": "none" }, svg);
}
function fioDoTerminal(t) {
  modoFio(true, true);
  Object.assign(ed.fio, { solto: true, cantos: [t.p], dom: t.dom, mouse: t.p }); previaFio();
  msg(tr("simu.fio_do_terminal"));
}
async function conectorDoTerminal(ev) {
  modoConector(true, true); ed.conectorSolto = true;
  await poeConector(ev);
  if (ed.conector && ed.conectorSolto) modoConector(false, true);   // (a mensagem do conector posto, ou do erro, fica)
}
function emL(a, b, ant) {                          // a → b: o canto do L (horizontal primeiro, ou vertical se o trecho anterior era horizontal)
  if (a[0] === b[0] || a[1] === b[1]) return [b];
  return [ant && ant[1] === a[1] && ant[0] !== a[0] ? [a[0], b[1]] : [b[0], a[1]], b];
}
// o ponto da grade de um clique do fio. Em cima da bandeirinha de um nome vale a ponta dela: ela é desenhada ao lado do terminal, e
// o fio começado ali ficava um quadrado fora dele, sem ligar em nada (Marcelo, 24/12). Um ponto de ligação embaixo do mouse vale antes
function pontoFio(ev) {
  const p = grade(ev), b = ev.target.closest && ev.target.closest(".conector-rot");
  return b && !pontosDeLigacao().has(p.join(",")) ? b.dataset.p.split(",").map(Number) : p;
}
async function cliqueFio(ev) {
  const F = ed.fio, p = pontoFio(ev), d = pontosDeLigacao().get(p.join(","));
  if (!F.cantos.length) {
    F.cantos = [p]; F.dom = d || null; previaFio();
    msg(tr("simu.fio_comeca")); return;
  }
  const a = F.cantos[F.cantos.length - 1];
  if (a[0] !== p[0] || a[1] !== p[1]) F.cantos.push(...emL(a, p, F.cantos[F.cantos.length - 2]));
  const inicio = F.cantos[0];
  if ((d && (p[0] !== inicio[0] || p[1] !== inicio[1])) || ev.detail >= 2) await terminaFio(); else previaFio();
}
async function terminaFio() {
  const F = ed.fio, c = F.cantos;
  if (c.length < 2) { const solto = F.solto; largaFio(); if (solto) msg(tr("simu.fio_solto_desfeito")); return; }   // (o duplo clique no borne)
  const fim = pontosDeLigacao().get(c[c.length - 1].join(","));
  if (F.dom && fim && F.dom !== fim) { msg(tr("simu.fio_nao_termina", { dom: nomeDom(F.dom), lado: ladoDom(fim) }), "erro"); return; }
  const dom = F.dom || fim || "LK";
  largaFio();
  msg(tr("simu.ligando"));
  if (c.some(foraDaFolha)) return;
  const fs = alvos(), descr = tr("simu.d_fio", { dom: nomeDom(dom), a: c[0], b: c[c.length - 1] }) + nosSMs(fs);
  try { novoEstado(await api("editor/fio", { cantos: c, dom, folhas: fs, descr })); msg(descr, "ok"); }
  catch (e) { msg(e.message, "erro"); }
}
async function mudaFio(w, corpo, ok) {
  msg(tr("simu.aplicando")); const fs = alvos(); ok += nosSMs(fs);
  try { novoEstado(await api("editor/fio", Object.assign({ cantos: w.pts, folhas: fs, descr: ok }, corpo))); msg(ok, "ok"); }
  catch (e) { msg(e.message, "erro"); }
}
async function apagaFio(w) {
  const a = w.pts[0], b = w.pts[w.pts.length - 1];
  if (await confirma(escT(tr("simu.m_apagar_fio")), tr(w.rotulo ? "simu.m_apagar_fio_rot_html" : "simu.m_apagar_fio_html", { a, b, rot: w.rotulo || "" }), escT(tr("simu.apagar")), true)) {
    ed.fioSel = null; await mudaFio(w, { acao: "apagar" }, tr("simu.d_fio_apagado", { a, b })); }
}
function previaFio() {                             // o fio sendo desenhado e o ponto da grade sob o mouse (verde onde liga)
  const velho = document.getElementById("previa-fio"); if (velho) velho.remove();
  if (!ed.fio.modo || !dados) return;
  const F = ed.fio, m = F.mouse, g = no("g", { id: "previa-fio", "pointer-events": "none" }, $("svg"));
  const cor = corFio(F.dom);
  if (F.cantos.length) {
    const pts = F.cantos.slice(), a = pts[pts.length - 1];
    if (m && (a[0] !== m[0] || a[1] !== m[1])) pts.push(...emL(a, m, pts[pts.length - 2]));
    no("polyline", { points: pts.map(P).join(" "), fill: "none", stroke: cor, "stroke-width": 2.2, "stroke-dasharray": "6 4", "stroke-linejoin": "round" }, g);
    no("circle", { cx: F.cantos[0][0] * G, cy: F.cantos[0][1] * G, r: 0.22 * G, fill: cor }, g);
  }
  if (m) {
    const liga = pontosDeLigacao().has(m.join(","));
    no("circle", { cx: m[0] * G, cy: m[1] * G, r: (liga ? 0.4 : 0.2) * G, fill: liga ? "rgba(27,127,42,.22)" : "none", stroke: liga ? COR.liga : COR.fraco, "stroke-width": 1.2 }, g);
  }
}
$("bt-fio").onclick = () => ed.ligado && modoFio(!ed.fio.modo);
$("bt-conector").onclick = () => ed.ligado && modoConector(!ed.conector);

// ---------------------------------------------------------------- modal (no lugar dos avisos do navegador)
// (os textos chegam prontos, em HTML; os botões padrão no idioma de agora: o padrão do parâmetro vale a cada chamada)
function modal({ titulo, texto = "", campos = [], html = "", ok = escT(tr("simu.ok")), cancelar = escT(tr("simu.cancelar")), perigo = false, largo = false, extra = [], foco = null, monta = null, valida = null }) {
  return new Promise((res) => {
    const fundo = document.createElement("div"); fundo.className = "modal-fundo";
    fundo.innerHTML = `<div class="modal${largo ? " largo" : ""}" role="dialog" aria-modal="true"><h3>${titulo}</h3>${texto ? `<p>${texto}</p>` : ""}${html}
      ${campos.map((c) => `<label><span>${c.rotulo}</span><input name="${c.nome}" value="${c.valor ?? ""}" ${c.dica ? `title="${c.dica}"` : ""}></label>`).join("")}
      <div class="modal-botoes">${cancelar ? `<button class="m-cancela">${cancelar}</button>` : ""}${extra.map((b, i) => `<button class="m-extra ${b.classe || ""}" data-i="${i}">${b.rotulo}</button>`).join("")}<button class="m-ok ${perigo ? "perigo" : "primario"}">${ok}</button></div></div>`;
    document.body.appendChild(fundo);
    const valores = () => Object.fromEntries([...fundo.querySelectorAll("input[name]")].map((i) => [i.name, i.value]));
    const fecha = (v) => { fundo.remove(); removeEventListener("keydown", tecla, true); res(v); };
    const confirma = () => { const v = valores(); if (!valida || valida(v, fundo)) fecha(v); };   // valida: false fica aberto (o erro no campo)
    // Enter: num botão, aciona ESSE botão (num modal de conflito, Enter em "manter" não pode descartar); num campo, confirma
    const tecla = (e) => { const ca = document.activeElement;
      if (e.key === "Enter" && ca && ca.dataset && ca.dataset.enter === "proprio" && fundo.contains(ca)) return;   // o campo trata o Enter
      if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); fecha(null); }
      else if (e.key === "Enter") { e.stopPropagation(); e.preventDefault(); const a = document.activeElement;
        if (a && a.tagName === "BUTTON" && fundo.contains(a)) a.click(); else confirma(); } else e.stopPropagation(); };
    addEventListener("keydown", tecla, true);
    fundo.querySelector(".m-ok").onclick = confirma;
    fundo.querySelectorAll(".m-extra").forEach((b) => { b.onclick = () => fecha({ _botao: extra[+b.dataset.i].valor }); });   // botões a mais: {_botao: valor}
    const c = fundo.querySelector(".m-cancela"); if (c) c.onclick = () => fecha(null);
    fundo.addEventListener("mousedown", (e) => { if (e.target === fundo) fecha(null); });
    if (monta) monta(fundo, fecha);                    // quem chamou liga o que for dele (abas, botões que não fecham)
    setTimeout(() => ((foco && fundo.querySelector(foco)) || fundo.querySelector("input") || fundo.querySelector(".m-ok")).focus(), 0);
  });
}
const confirma = async (titulo, texto, ok = escT(tr("simu.ok")), perigo = false) => !!(await modal({ titulo, texto, ok, perigo }));
// ---------------------------------------------------------------- seleção de vários (Shift): retângulo, clique, mover, apagar,
// copiar. As operações vão ao servidor de uma vez (um passo só no desfazer); as conexões de dentro do grupo andam junto
const tamanhoSel = () => ed.multi.size + ed.multiFios.size;
function selecaoGrupo() {
  const f = dados.folhas[folhaAtual];
  return { nomes: f.elementos.filter((e) => ed.multi.has(e.nome)).map((e) => e.nome), fios: f.fios.filter((w) => ed.multiFios.has(chaveFio(w))).map((w) => w.pts) };
}
function retanguloSel(a, b) {                          // o retângulo enquanto se arrasta (na grade)
  let r = $("ret-sel"); if (!r) r = no("rect", { id: "ret-sel", fill: "rgba(232,163,61,.08)", stroke: "#e8a33d", "stroke-dasharray": "5 3", "stroke-width": 1.2, "pointer-events": "none" }, $("svg"));
  const x0 = Math.min(a[0], b[0]), y0 = Math.min(a[1], b[1]);
  r.setAttribute("x", (x0 - 0.5) * G); r.setAttribute("y", (y0 - 0.5) * G);
  r.setAttribute("width", (Math.abs(b[0] - a[0]) + 1) * G); r.setAttribute("height", (Math.abs(b[1] - a[1]) + 1) * G);
}
function selecionaRetangulo(a, b) {                    // dentro: o componente pela posição dele; a conexão com todos os pontos dentro
  const x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]), f = dados.folhas[folhaAtual];
  const dentro = (x, y) => x >= x0 && x <= x1 && y >= y0 && y <= y1;
  if (ed.sel) { ed.multi.add(ed.sel); ed.sel = null; } if (ed.fioSel) { ed.multiFios.add(ed.fioSel); ed.fioSel = null; }
  for (const e of f.elementos) if (e.tipo !== "SCOPE" && dentro(e.x, e.y)) ed.multi.add(e.nome);
  for (const w of f.fios) if (w.pts.every(([x, y]) => dentro(x, y))) ed.multiFios.add(chaveFio(w));
  desenha(); mostraProps();
}
function alternaSel(e, w) {                            // Shift + clique: põe ou tira (o selecionado sozinho entra na seleção)
  if (ed.sel) { ed.multi.add(ed.sel); ed.sel = null; } if (ed.fioSel) { ed.multiFios.add(ed.fioSel); ed.fioSel = null; }
  if (e) { if (ed.multi.has(e.nome)) ed.multi.delete(e.nome); else ed.multi.add(e.nome); }
  if (w) { const k = chaveFio(w); if (ed.multiFios.has(k)) ed.multiFios.delete(k); else ed.multiFios.add(k); }
  desenha(); mostraProps();
}
// o Gecko não aceita x nem y menor que 1 (põe em 1, sem avisar); na folha principal, soltar além da beira de cima ou da
// esquerda faz o servidor andar o circuito todo o que faltar (j.deslocado): a vista anda junto e nada pula na tela
function abriuEspaco(j) {
  if (!j || !j.deslocado) return "";
  const [sx, sy] = j.deslocado; ver.x += sx * G; ver.y += sy * G; aplicaVer();
  return " · " + tr(sx && sy ? "simu.andou_db" : sx ? "simu.andou_d" : "simu.andou_b", { x: sx, y: sy });
}
async function moveGrupo(dg) {
  const sel = selecaoGrupo(), f = dados.folhas[folhaAtual];
  const terms = sel.nomes.filter((n) => (f.elementos.find((e) => e.nome === n) || {}).tipo === "TERM");   // terminal do SM: fica na borda
  sel.nomes = sel.nomes.filter((n) => !terms.includes(n));
  const pos = f.elementos.filter((e) => sel.nomes.includes(e.nome)).map((e) => [e.x + dg[0], e.y + dg[1]]).concat(sel.fios.flat().map(([x, y]) => [x + dg[0], y + dg[1]]));
  if (pos.some(foraDaFolha)) { desenha(); return; }
  const descr = tr("simu.d_grupo_movido", { comps: tr("simu.n_comps", { n: sel.nomes.length }), fios: tr("simu.n_fios", { n: sel.fios.length }), dg }) + nosSMs([folhaAtual]);
  msg(tr("simu.movendo"));
  try {
    const j = await api("editor/grupo", { acao: "mover", nomes: sel.nomes, fios: sel.fios, dx: dg[0], dy: dg[1], folha: folhaAtual, descr });
    const [sx, sy] = j.deslocado || [0, 0];
    ed.multiFios = new Set(sel.fios.map((pts) => JSON.stringify(pts.map(([x, y]) => [x + dg[0] + sx, y + dg[1] + sy]))));   // as conexões andaram
    novoEstado(j); msg(descr + abriuEspaco(j) + (terms.length ? " · " + tr("simu.terms_borda", { lista: terms.join(", ") }) : ""), "ok");
  } catch (er) { msg(er.message, "erro"); desenha(); }
}
async function apagaGrupo() {
  const sel = selecaoGrupo();
  if (!(await confirma(escT(tr("simu.m_apagar_sel")), tr("simu.m_apagar_sel_html", { n: sel.nomes.length, m: sel.fios.length }) +
    (sel.nomes.length ? `<br><small>${sel.nomes.map(escT).join(", ")}</small>` : ""), escT(tr("simu.apagar")), true))) return;
  msg(tr("simu.apagando"));
  const descr = tr("simu.d_apagados", { sel: nSel(sel.nomes.length, sel.fios.length) });
  try { const j = await api("editor/grupo", { acao: "apagar", nomes: sel.nomes, fios: sel.fios, folha: folhaAtual, descr });
    ed.multi.clear(); ed.multiFios.clear(); novoEstado(j); msg(descr, "ok"); }
  catch (er) { msg(er.message, "erro"); }
}
async function copiaGrupo(recortar) {
  const sel = selecaoGrupo();
  try {
    const j = await api("editor/grupo", { acao: "copiar", nomes: sel.nomes, fios: sel.fios, folha: folhaAtual });
    const f = dados.folhas[folhaAtual], xs = f.elementos.filter((e) => sel.nomes.includes(e.nome)).map((e) => [e.x, e.y]).concat(sel.fios.flat());
    ed.copia = { nome: tr("simu.n_comps", { n: sel.nomes.length }), x: Math.min(...xs.map((p) => p[0])), y: Math.min(...xs.map((p) => p[1])), vezes: 0 };
    const txt = nSel(sel.nomes.length, sel.fios.length) + (j.dentro ? " " + tr("simu.com_dentro_grupo", { n: j.dentro }) : "");
    if (recortar) { await api("editor/grupo", { acao: "apagar", nomes: sel.nomes, fios: sel.fios, folha: folhaAtual, descr: tr("simu.d_recortados", { txt }) }).then((r) => { ed.multi.clear(); ed.multiFios.clear(); novoEstado(r); });
      msg(tr("simu.d_recortados", { txt }) + " · " + tr("simu.ctrlv_cola"), "ok"); }
    else msg(tr("simu.d_copiados", { txt }) + " · " + tr("simu.ctrlv_cola_canto"), "ok");
  } catch (er) { msg(er.message, "erro"); }
}
// copiar e recortar: o servidor guarda o bloco (de um subcircuito, com o que tem dentro); recortar apaga em seguida (Ctrl+Z
// volta). Colar: onde está o mouse, ou ao lado do original (3 quadrados a cada Ctrl+V) com o mouse fora do desenho
async function copia(e, recortar) {
  try {
    const j = await api("editor/copiar", { nome: e.nome, folha: folhaAtual });
    ed.copia = { nome: e.nome, tipo: e.tipo, x: e.x, y: e.y, vezes: 0 };
    const dentro = j.dentro ? " " + tr("simu.com_dentro", { n: j.dentro }) : "";
    if (recortar) await pede("DELETE", [qualificado(e)], tr("simu.d_recortado", { nome: e.nome }) + dentro + " · " + tr("simu.ctrlv_cola"));
    else msg(tr("simu.d_copiado", { nome: e.nome }) + dentro + " · " + tr("simu.ctrlv_cola"), "ok");
  } catch (er) { msg(er.message, "erro"); }
}
async function cola() {
  const c = ed.copia;
  let p = ed.mouse;
  if (!p) { const k = c ? ++c.vezes : 0; p = c ? [c.x + 3 * k, c.y + 3 * k] : [Math.round((ver.x + ver.w / 2) / G), Math.round((ver.y + ver.h / 2) / G)]; }
  if (foraDaFolha(p)) return;
  msg(tr("simu.colando"));
  try {
    const fs = alvos();                                   // dentro de um SM com iguais ("mudar os N juntos"): cola em todos
    const j = await api("editor/colar", { x: p[0], y: p[1], folha: folhaAtual, ...(fs.length > 1 ? { folhas: fs } : {}), descr: tr("simu.d_colado_em", { p }) + nosSMs(fs) });
    const colados = [].concat(j.colado), fios = j.fios_colados || [];
    if (colados.length + fios.length > 1) { ed.sel = null; ed.multi = new Set(colados); ed.multiFios = new Set(fios.map((pts) => JSON.stringify(pts))); }
    else { ed.sel = colados[0]; ed.multi.clear(); ed.multiFios.clear(); }
    novoEstado(j);
    msg(tr(fios.length ? "simu.d_colado_fios" : "simu.d_colado", { lista: colados.join(", "), fios: tr("simu.n_fios", { n: fios.length }), p }) + nosSMs(fs)
      + (j.globais_novas && j.globais_novas.length ? " · " + tr("simu.vars_novas", { lista: j.globais_novas.join(" ") }) : ""), "ok");
    const novo = colados.length === 1 && !fios.length && dados.folhas[folhaAtual].elementos.find((x) => x.nome === colados[0]);
    if (novo && novo.tipo === "TERM" && !naFolhaPrincipal()) await pede("MOVE", [qualificado(novo), p[0], p[1]], tr("simu.d_colado1", { nome: colados[0] }));   // terminal: na borda, num borne livre
  } catch (er) { msg(er.message, "erro"); }
}
async function apaga(e) {
  const txt = tr(e.tipo === "TERM" ? "simu.m_apagar_term_html" : "simu.m_apagar_comp_html", { nome: e.nome });
  if (await confirma(escT(tr("simu.m_apagar_comp")), txt, escT(tr("simu.apagar")), true)) pede("DELETE", [qualificado(e)], tr("simu.d_apagado", { nome: e.nome }));
}

// ---------------------------------------------------------------- menus Arquivo e Simulação
document.querySelectorAll(".menu-sup > button").forEach((b) => b.onclick = (ev) => {
  ev.stopPropagation(); const m = b.parentElement, aberto = m.classList.contains("aberto");
  document.querySelectorAll(".menu-sup").forEach((x) => x.classList.remove("aberto"));
  if (!aberto) { m.classList.add("aberto"); estadoMenus(); }
});
addEventListener("mousedown", (ev) => { if (!ev.target.closest(".menu-sup")) document.querySelectorAll(".menu-sup").forEach((x) => x.classList.remove("aberto")); });
// fechar o circuito (Marcelo, 22/10: "para não ficar sempre um aberto"): o Gecko vazio, nada selecionado na lista; o
// arquivo fica como foi salvo (com mudanças não salvas, pergunta como ao abrir outro)
async function fechaCircuito() {
  if (simulando()) { msg(tr("simu.fechar_simulando"), "erro"); return; }
  try { let j;
    try { j = await api("editor/fechar", {}); }
    catch (e) { const modo = await perguntaNaoSalvo(e, "fechar"); if (!modo) { msg(tr("simu.fechar_cancelado"), ""); return; }
      j = await api("editor/fechar", modo === "salvou" ? {} : { modo }); }
    mostraFechado(j); msg(tr("simu.fechado"), "ok");
    avisa("circuito", { arq: null, outro: true, sujo: false });
  } catch (e) { msg(e.message, "erro"); }
}
function mostraFechado(j) {
  esqueceVivos(); ed.novo = null; ed.abertoSel = null; $("sel-modelo").value = ""; mostraModelo();
  dados = j; folhaAtual = "0"; seleciona(null); marcaSujo(false); desenha(); folhaVazia();
  try { localStorage.removeItem("maisim-simu-modelo"); } catch (e) { /* ok */ }
  const q = new URLSearchParams(location.search); q.delete("modelo"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
  if (typeof recarregaControle === "function") recarregaControle();
  tituloCodigo();
}
$("vz-novo").onclick = () => ACOES.novo();
$("vz-abrir").onclick = () => ACOES.abrir();
const ACOES = { abrir: () => abrirModelo(), fechar: fechaCircuito, salvar1: () => salvar(), novo: () => garanteEdicao().then((ok) => ok && novoCircuito()), salvar: () => garanteEdicao().then((ok) => ok && salvarComo()),
  editar: () => liga(!ed.ligado), parametros: parametrosSim, globais: variaveisGlobais, iniciar: iniciaSim,
  pausar: () => controlaSim("pausar"), continuar: () => controlaSim("continuar"), parar: () => controlaSim("parar") };
document.querySelectorAll(".suspenso button[data-acao]").forEach((b) => b.onclick = () => {
  document.querySelectorAll(".menu-sup").forEach((x) => x.classList.remove("aberto")); ACOES[b.dataset.acao](); });
function estadoMenus() { }                             // (os menus Arquivo e Simulação saíram: tudo virou botão no cabeçalho)
$("bt-param").onclick = () => parametrosSim();
$("bt-novo").onclick = ACOES.novo;
$("bt-fechar").onclick = ACOES.fechar;
$("bt-salvar-como").onclick = ACOES.salvar;
$("bt-globais").onclick = () => variaveisGlobais();
async function garanteEdicao() { if (!ed.ligado) await liga(true); return ed.ligado; }

// ---------------------------------------------------------------- simulação: parâmetros, iniciar, pausar, continuar, parar, progresso
const solverAtual = () => (dados && dados.simulacao && SOLVERS.includes(String(dados.simulacao.solver)) ? String(dados.simulacao.solver) : "0");   // o que o Gecko tem
const sim = { estado: "parada", timer: null, par: { dt: "1e-6", tfim: "0.04", nome: tr("simu.nome_rodada_padrao"), amostras: "4000", amostra: "1e-5", por_cima: "1" } };   // por_cima: a nova substitui a anterior de mesmo nome
try { Object.assign(sim.par, JSON.parse(localStorage.getItem("maisim-simu-sim") || "{}")); } catch (e) { /* ok */ }
delete sim.par.solver;                                 // a escolha guardada no navegador (antes de ser do circuito) não vale mais
// ▶ com mudanças não salvas: pergunta se quer salvar antes (Marcelo, 16/12), ou roda sem perguntar ("0", escolhido na
// pergunta ou no ⚙). Fica neste navegador, fora do sim.par (que vai ao servidor a cada rodada)
const perguntaSalvar = () => { try { return localStorage.getItem("maisim-simu-salvar-antes") !== "0"; } catch (e) { return true; } };
const guardaPerguntaSalvar = (sim_) => { try { localStorage.setItem("maisim-simu-salvar-antes", sim_ ? "1" : "0"); } catch (e) { /* vale até recarregar */ } };
// o Run (a rodada sem fim; o nome técnico é bancada) é um botão ao lado do ▶ (Marcelo, 21/12/2026: ficava no meio do ⚙, e quem não
// sabia dele não o achava): ligado, o ▶ anda até o Parar, e o tempo final é a janela do Scope. Andando, ele trava e mostra o modo
// DESTA rodada (a do Virar rodada tem fim, mesmo com o botão ligado)
const modoRun = () => sim.par.bancada === "1";
function mostraRun() {
  const viva = simulando(), on = viva && sim.ultimaRodada ? !!sim.ultimaRodada.bancada : modoRun(), b = $("bt-run");
  b.classList.toggle("ativo", on); b.setAttribute("aria-pressed", String(on)); b.disabled = viva;
  b.title = tr(viva ? (on ? "simu.t_run_andando" : "simu.t_run_andando_fim") : on ? "simu.t_run_ligado" : "simu.t_run_desligado");
}
function poeRun(on) {
  if (simulando()) return;
  sim.par.bancada = on ? "1" : "0"; try { localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); } catch (e) { /* vale até recarregar */ }
  mostraRun(); tituloPlay(); msg(tr(on ? "simu.run_ligou" : "simu.run_desligou", { tfim: si(lerNumero(sim.par.tfim), "s") }), "ok");
}
$("bt-run").onclick = () => poeRun(!modoRun());
mostraRun(); tituloPlay();
// ⚙ Parâmetros da simulação, em duas abas: "simulação" (Δt, tempo final… — valem ao iniciar) e "variáveis globais ($)", como
// o Tools > Parameters do Gecko: criar, mudar, apagar (cada mudança vale na hora; Ctrl+Z desfaz). O $x abre na segunda aba
// o nome da próxima depois de guardar uma rodada: rodada_teste → rodada_teste_2 → rodada_teste_3
const proximoNome = (n) => (/_(\d+)$/.test(n) ? n.replace(/_(\d+)$/, (_, k) => `_${+k + 1}`) : `${n}_2`).slice(0, 40);
// a amostra do scope (Marcelo, 27/10: "amostras guardadas (até)" confundia): no ⚙ vai o INTERVALO (sim.par.amostra, em s) e o
// servidor continua recebendo o número (sim.par.amostras = ⌈tfim/intervalo⌉, que ele limita a [10, passos]: o intervalo nunca
// fica menor que o Δt). Guardado de antes só com o número (ou o número mudado direto): o intervalo é tfim/amostras
const amostrasDe = (tfim, intervalo) => Math.ceil(tfim / intervalo - 1e-6);
function intervaloAmostra() {
  const tfim = lerNumero(sim.par.tfim), I = lerNumero(sim.par.amostra), n = parseInt(sim.par.amostras, 10);
  if (I > 0 && tfim > 0 && (!(n > 0) || amostrasDe(tfim, I) === n)) return I;
  return tfim > 0 && n > 0 ? tfim / n : 1e-5;
}
// a frequência da fonte de sinal mais rápida (a portadora do PWM): a mesma conta do f_sinais do servidor (o aviso do scope)
const fPortadora = () => Math.max(0, ...Object.values((dados && dados.folhas) || {}).flatMap((f) => f.elementos
  .filter((e) => e.tipo === "SIGNAL" && e.ativo !== false).map((e) => Number(e.par && e.par.frequenz) || 0)));
// o tempo de uma bancada (horas de simulação): 12,3 s · 5 min 07 s · 2 h 05 min
const duracao = (x) => (x < 60 ? si(x, "s") : x < 3600 ? `${Math.floor(x / 60)} min ${String(Math.floor(x % 60)).padStart(2, "0")} s`
  : `${Math.floor(x / 3600)} h ${String(Math.floor((x % 3600) / 60)).padStart(2, "0")} min`);
const milhar = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");   // 10 000 (o espaço fino: nem ponto nem vírgula)
async function parametrosSim(aba = "sim", op = {}) {
  const intervalo = intervaloAmostra();
  const SIM = [{ nome: "dt", rotulo: escT(tr("simu.m_dt")), valor: numCampo(sim.par.dt) }, { nome: "tfim", rotulo: escT(tr(modoRun() ? "simu.m_janela" : "simu.m_tfim")), valor: numCampo(sim.par.tfim), dica: modoRun() ? escT(tr("simu.dica_janela")) : "" },
               { nome: "nome", rotulo: escT(tr("simu.m_nome_rodada")), valor: sim.par.nome, dica: escT(tr("simu.dica_nome")) },
               { nome: "amostra", rotulo: escT(tr("simu.m_amostra")), valor: numCampo(intervalo), dica: escT(tr("simu.dica_amostra")) },
               { nome: "velocidade", rotulo: escT(tr("simu.m_velocidade")), valor: sim.par.velocidade ? numCampo(sim.par.velocidade) : "", dica: escT(tr("simu.dica_velocidade")) }];
  const inicial = Object.fromEntries(SIM.map((c) => [c.nome, c.valor])), conf = {};
  const comVars = !!(dados && dados.editor);
  // simulando: só para ver (Marcelo, 22/10) — as variáveis mexem no circuito na hora, e a rodada usa o do início; os
  // parâmetros da simulação travam junto (valeriam só para a próxima). Copiar o nome de uma variável continua
  const roda = sim.estado === "rodando" || sim.estado === "pausada";
  let porCima = sim.par.por_cima !== "0", solver = solverAtual(), salvarAntes = perguntaSalvar();
  if (op.nome) SIM.find((c) => c.nome === "nome").valor = op.nome;   // depois de guardar uma rodada: o nome da próxima
  const r = await modal({ titulo: escT(tr("simu.m_param")), foco: op.nome ? 'input[name="nome"]' : null, ok: escT(tr(roda ? "simu.fechar" : "simu.guardar")), cancelar: roda ? "" : escT(tr("simu.cancelar")), largo: comVars,
    html: `${roda ? `<p class="m-trava">${escT(tr("simu.m_trava"))}</p>` : ""}${comVars ? `<div class="m-abas" role="tablist"><button type="button" data-aba="sim">${escT(tr("simu.m_aba_sim"))}</button><button type="button" data-aba="vars">${escT(tr("simu.m_aba_vars"))}</button></div>` : ""}
      <div class="m-aba" data-aba="sim"><p>${escT(tr("simu.m_valem"))}</p>
        ${op.aviso ? `<p class="m-guardada">${escT(op.aviso)}</p>` : ""}
        ${SIM.map((c) => `<label><span>${c.rotulo}</span><input name="${c.nome}" value="${escT(c.valor ?? "")}" ${c.dica ? `title="${c.dica}"` : ""}${roda ? " disabled" : ""}></label>`).join("")}
        <p class="m-aviso-amostra" role="status" hidden></p>
        <label><span>${escT(tr("simu.m_solver"))}<span class="ctl-i" tabindex="0" title="${escT(tr("simu.t_solver"))}">i</span></span><select class="m-solver"${roda ? " disabled" : ""}>
          ${SOLVERS.map((k) => `<option value="${k}"${k === solver ? " selected" : ""}>${escT(tr(`simu.solver_${k}`))}</option>`).join("")}</select></label>
        <label><span>${escT(tr("simu.m_rodada_nova"))}<span class="ctl-i" tabindex="0" title="${escT(tr("simu.t_porcima"))}">i</span></span><select class="m-porcima"${roda ? " disabled" : ""}>
          <option value="1"${porCima ? " selected" : ""}>${escT(tr("simu.porcima_sim"))}</option><option value="0"${porCima ? "" : " selected"}>${escT(tr("simu.porcima_nao"))}</option></select></label>
        <label><span>${escT(tr("simu.m_antes_rodar"))}<span class="ctl-i" tabindex="0" title="${escT(tr("simu.t_antes_rodar"))}">i</span></span><select class="m-salvar-antes"${roda ? " disabled" : ""}>
          <option value="1"${salvarAntes ? " selected" : ""}>${escT(tr("simu.antes_perguntar"))}</option><option value="0"${salvarAntes ? "" : " selected"}>${escT(tr("simu.antes_rodar"))}</option></select></label></div>
      ${comVars ? `<div class="m-aba" data-aba="vars"><p>${tr("simu.m_vars_html")}</p><div id="gv"></div></div>` : ""}`,
    monta: (fundo) => {
      const mostra = (a) => { fundo.querySelectorAll(".m-abas button").forEach((b) => b.classList.toggle("ativo", b.dataset.aba === a));
        fundo.querySelectorAll(".m-aba").forEach((d) => d.style.display = d.dataset.aba === a ? "" : "none");
        fundo.querySelector(".m-ok").textContent = tr(a === "sim" && !roda ? "simu.guardar" : "simu.fechar");
        const f = fundo.querySelector(`.m-aba[data-aba="${a}"] input`); if (f) setTimeout(() => f.focus(), 0); };
      fundo.querySelectorAll(".m-abas button").forEach((b) => b.onclick = () => mostra(b.dataset.aba));
      fundo.querySelector(".m-porcima").onchange = (ev) => { porCima = ev.target.value === "1"; };
      fundo.querySelector(".m-salvar-antes").onchange = (ev) => { salvarAntes = ev.target.value === "1"; };
      // os números com prefixo (0,5u, 20m, 2µ): embaixo de cada um, o que foi entendido; o da amostra, quantas dá e o aviso da
      // portadora (a amostra mais longa que meio período dela: os pulsos somem entre uma amostra e outra)
      const campo = (k) => fundo.querySelector(`.m-aba[data-aba="sim"] input[name="${k}"]`), avAm = fundo.querySelector(".m-aviso-amostra"), fP = fPortadora();
      const extraAmostra = (I) => {
        const dt = lerNumero(campo("dt").value), tfim = lerNumero(campo("tfim").value), meio = fP > 0 ? 0.5 / fP : 0;
        const ef = Math.max(I, dt > 0 ? dt : 0);
        avAm.hidden = !(meio && ef > meio * (1 + 1e-9)); avAm.textContent = avAm.hidden ? "" : tr("simu.amostra_portadora", { T: si(1 / fP, "s"), f: si(fP, "Hz") });
        if (!(dt > 0 && tfim > dt)) return "";
        const N = Math.max(10, Math.min(Math.round(tfim / dt), amostrasDe(tfim, I)));
        return tr(I < dt * (1 - 1e-9) ? "simu.amostras_cada_passo" : "simu.amostras_n", { n: milhar(N) });
      };
      conf.dt = campoNumero(campo("dt"), { un: "s", positivo: true }); conf.tfim = campoNumero(campo("tfim"), { un: "s", positivo: true });
      conf.amostra = campoNumero(campo("amostra"), { un: "s", positivo: true, extra: extraAmostra });
      conf.velocidade = campoNumero(campo("velocidade"), { un: "s", positivo: true, extra: () => tr("simu.velocidade_lida") });
      campo("velocidade").placeholder = tr("simu.ph_sem_limite");
      const refaz = () => { if (!conf.amostra()) avAm.hidden = true; };
      ["dt", "tfim", "amostra"].forEach((k) => campo(k).addEventListener("input", refaz)); refaz();
      conf.aba = () => mostra("sim");
      fundo.querySelector(".m-solver").onchange = (ev) => { solver = ev.target.value; };
      if (comVars) listaGlobais(fundo.querySelector("#gv"), roda);
      mostra(comVars ? aba : "sim");
    },
    // um número que não deu para entender: o ⚙ fica aberto, no campo (com o erro embaixo), e nada é guardado
    valida: () => roda || ["dt", "tfim", "amostra", "velocidade"].every((k) => {   // a velocidade vazia: sem limite
      const i = document.querySelector(`.modal input[name="${k}"]`);
      if ((k === "velocidade" && i && !i.value.trim()) || conf[k](true)) return true;
      conf.aba(); if (i) setTimeout(() => i.focus(), 0); return false; }) });
  if (!r) return false;
  if (roda) return true;
  r.por_cima = porCima ? "1" : "0";
  if (salvarAntes !== perguntaSalvar()) guardaPerguntaSalvar(salvarAntes);   // é do navegador, não da rodada: vale já
  // o que vai ao servidor é o número (o texto que não mudou fica com o valor exato de antes: o campo o mostra arredondado)
  const valor = (k, antes) => (r[k] === inicial[k] ? antes : lerNumero(r[k]));
  const dtN = valor("dt", lerNumero(sim.par.dt)), tfimN = valor("tfim", lerNumero(sim.par.tfim)), I = valor("amostra", intervalo);
  Object.assign(r, { dt: String(dtN), tfim: String(tfimN), amostra: String(I), amostras: String(amostrasDe(tfimN, I)),
    velocidade: !String(r.velocidade || "").trim() ? "" : String(valor("velocidade", lerNumero(sim.par.velocidade))) });
  const mudouSolver = solver !== solverAtual();
  if (mudouSolver) {                                     // vai já para o circuito (como uma variável global): Salvar grava, Ctrl+Z desfaz
    if (!(await garanteEdicao())) return false;
    msg(tr("simu.aplicando"));
    try { novoEstado(await api("editor/solver", { solver: +solver, descr: tr("simu.solver_escolhido", { nome: tr(`simu.solver_${solver}`) }) })); }
    catch (e) { msg(e.message, "erro"); return false; }
  }
  const igual = (k) => r[k] === undefined || String(r[k]) === String(sim.par[k]) || (["dt", "tfim", "amostra"].includes(k) && lerNumero(r[k]) === lerNumero(sim.par[k]));
  if (["dt", "tfim", "nome", "amostras", "amostra", "por_cima"].every(igual) && String(r.velocidade) === String(sim.par.velocidade || "")) {   // nada mais mudou
    if (mudouSolver) msg(tr("simu.solver_escolhido", { nome: tr(`simu.solver_${solver}`) }), "ok");
    return true;
  }
  Object.assign(sim.par, r); try { localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); } catch (e) { /* ok */ }
  if (typeof infoTs === "function" && $("ctl-ts")) { infoTs(); infoAtraso(); }   // Ts = n × Δt no painel do controle
  msg(tr(modoRun() ? "simu.sim_par_run" : "simu.sim_par", { dt: si(dtN, "s"), tfim: si(tfimN, "s"), amostra: si(I, "s") }) + (mudouSolver ? ` · ${tr("simu.solver_escolhido", { nome: tr(`simu.solver_${solver}`) })}` : ""), "ok"); return true;
}
async function iniciaSim(extra = null) {                 // extra: o que vai junto só nesta rodada (vivos_de: repetir os movimentos)
  if (VISTA_CODIGO) { msg(tr("simu.play_no_circuito"), "erro"); return; }
  if (sim.iniciando || sim.estado === "rodando" || sim.estado === "pausada") return;    // um clique só
  sim.iniciando = true; $("bt-play").disabled = true;
  if (typeof projeto !== "undefined" && projeto.noTrilho() && !projeto.estado.simulando) projeto.fechaTela();   // o ▶ na tela Controle do trilho: à vista, o circuito e o Scope
  try {
    if (!(await garanteEdicao())) return;
    if (!(await salvaAntesDeRodar())) return;
    if (typeof guardaControle === "function" && !(await guardaControle())) {            // o que está no editor é o que roda
      msg(tr("simu.controle_nao_gravou"), "erro"); mostraDoca("controle"); return; }
    msg(tr("simu.iniciando"));
    if (!document.body.classList.contains("com-scope") || /[?&]a=/.test($("if-scope").src)) mostraScope(true, urlScope(null));   // ao vivo
    try { const j = await api("editor/rodar", extra ? { ...sim.par, ...extra } : sim.par); acompanha(j); }
    catch (e) { msg(e.message, "erro"); }
  } finally { sim.iniciando = false; estadoBotoesSim(); }
}
// mudanças não salvas: Salvar e rodar (o Salvar de sempre: um exemplo ou um circuito novo pede o nome), Rodar sem salvar
// ou Cancelar. "Não perguntar de novo" vale neste navegador (volta no ⚙). false: a rodada não começa
async function salvaAntesDeRodar() {
  if (!(ed.sujo || ed.novo) || !perguntaSalvar() || (dados && dados.fechado)) return true;
  let chk = null;
  const r = await modal({ titulo: escT(tr("simu.sa_titulo")), texto: escT(tr("simu.sa_texto")), ok: escT(tr("simu.sa_salvar")),
    extra: [{ rotulo: escT(tr("simu.sa_rodar")), valor: "rodar" }],
    html: `<label class="m-check m-sa-nao"><input type="checkbox" class="m-sa-chk"> ${escT(tr("simu.sa_nao_perguntar"))}</label>`,
    monta: (fundo) => { chk = fundo.querySelector(".m-sa-chk"); } });
  if (!r) { msg(tr("simu.sa_cancelado"), ""); return false; }
  if (chk && chk.checked) guardaPerguntaSalvar(false);
  if (r._botao === "rodar") return true;
  await salvar();
  if (ed.sujo || ed.novo) { msg(tr("simu.sa_nao_salvou"), "erro"); return false; }
  return true;
}
async function controlaSim(acao) { try { acompanha(await api(`editor/${acao}`, {})); } catch (e) { msg(e.message, "erro"); } }
// botões ▶ ⏸ ⏹ da barra: ▶ inicia (ou continua, se pausada); ⏸ pausa; ⏹ para
function estadoBotoesSim() {
  const st = sim.estado, roda = st === "rodando", pausa = st === "pausada";
  $("bt-play").disabled = roda; $("bt-pausa").disabled = !roda; $("bt-parar").disabled = !(roda || pausa);
  $("bt-globais").disabled = roda || pausa;            // as variáveis globais mexem no circuito: não no meio da rodada
  travaCircuito(simulando());
  $("bt-play").classList.toggle("ativo", roda);
  sim.botoes = true; tituloPlay();
}
function tituloPlay() {                                 // antes do primeiro estado, o título do HTML (que também fala do continuar)
  const st = sim.estado;
  $("bt-play").title = tr(st === "pausada" ? "simu.t_play_continuar" : st === "rodando" ? "simu.t_play_simulando" : modoRun() ? "simu.t_play_run" : sim.botoes ? "simu.t_play" : "simu.t_play_ini");
}
// "guardar esta rodada": o título diz se a desta rodada já foi guardada
function tituloGuardar() {
  const b = $("bt-guardar"), j = sim.guardarJ;
  b.title = b.classList.contains("ativo") && j ? tr("simu.t_guardada", { nome: j.nome }) : tr("simu.t_guardar");
}
$("bt-play").onclick = () => sim.estado === "pausada" ? controlaSim("continuar") : iniciaSim();
$("bt-pausa").onclick = () => controlaSim("pausar");
$("bt-guardar").onclick = () => guardaRodada(sim.guardarJ);
$("bt-parar").onclick = () => controlaSim("parar");
function acompanha(j) {
  sim.estado = j.estado; estadoBotoesSim(); const pg = $("progresso"), deAntes = sim.ultimaRodada;
  sim.ultimaRodada = j; mostraRun(); desenhaVivos(j); pintaPecas(); avisaTrechos(j);
  if (typeof travaControle === "function") travaControle(j.estado === "rodando" || j.estado === "pausada" || j.estado === "preparando");
  if (j.avisos && j.avisos.length) {
    let vistos = {}; try { vistos = JSON.parse(sessionStorage.getItem("maisim-simu-avisos") || "{}"); } catch (e) { /* ok */ }
    const chave = `${j.nome}|${j.inicio}`, ja = vistos[chave] || 0;
    for (const a of j.avisos.slice(ja)) if (a !== j.nao_reabriu) anota(a, "erro");
    if (j.avisos.length > ja) { vistos = { [chave]: j.avisos.length }; try { sessionStorage.setItem("maisim-simu-avisos", JSON.stringify(vistos)); } catch (e) { /* ok */ } }
  }
  const vivo = j.estado === "rodando" || j.estado === "pausada" || j.estado === "preparando", estavaViva = sim.vivoAntes; sim.vivoAntes = vivo;
  if (vivo && !estavaViva) { $("bt-guardar").hidden = true; $("bt-guardar").classList.remove("ativo"); sim.guardarDe = null; tituloGuardar(); }   // uma rodada nova: o "guardar" é da próxima (o título volta: não é mais a “x” guardada)
  // a rodada que outra janela começou: um Scope parado numa gravação passa para ela (como o ▶ desta faz)
  if (vivo && !estavaViva && !VISTA_JANELA && !MOVEL && document.body.classList.contains("com-scope") && /[?&]a=/.test($("if-scope").src)) mostraScope(true, urlScope(null));
  if (vivo && !sim.avisou) { sim.avisou = true; avisa("rodada"); } else if (!vivo) sim.avisou = false;   // a outra janela acompanha
  pg.classList.toggle("ativo", vivo); pg.classList.toggle("pausada", j.estado === "pausada");
  const dd = pg.querySelector(".sim-diodo");              // o diodo animado (claude.js), o "carregando" do MaiSim
  if (vivo && !dd.firstChild && typeof diodoIA === "function") dd.innerHTML = diodoIA(18);
  if (j.bancada) {                                       // a bancada não tem fim: o tempo que já andou, sem a barra de %
    pg.querySelector("i").style.width = "100%"; pg.classList.add("bancada");
    pg.querySelector(".sim-t").textContent = tr("simu.bancada_t", { icone: j.estado === "pausada" ? "⏸" : "▶", t: duracao(j.t || 0), janela: si(j.tfim, "s") });
  } else if (j.tfim) { pg.classList.remove("bancada"); pg.querySelector("i").style.width = `${Math.min(100, 100 * (j.t || 0) / j.tfim)}%`;
    pg.querySelector(".sim-t").textContent = `${j.estado === "pausada" ? "⏸" : "▶"} ${si(j.t || 0, "s")} / ${si(j.tfim, "s")}`; }
  // o Run online pausou sozinho (o teto do plano, ninguém olhando): o porquê na linha de baixo e, uma vez, no histórico
  const motivo = j.estado === "pausada" && j.pausa_motivo ? `${j.inicio}:${j.pausa_motivo}` : "";
  const txtMotivo = motivo ? (j.pausa_motivo === "teto" ? tr("simu.run_pausa_teto", { min: Math.round(j.pausa_teto_min || 0) }) : tr("simu.run_pausa_sem_ninguem")) : "";
  if (motivo && sim.pausaMotivo !== motivo) { sim.pausaMotivo = motivo; anota(txtMotivo, "erro"); }
  else if (!motivo) sim.pausaMotivo = "";
  if (j.erro_pausa && sim.erroPausa !== j.inicio) {        // a bancada pausou num erro do código: a linha, uma vez
    sim.erroPausa = j.inicio; anota(tr("simu.bancada_erro", { erro: j.erro_pausa.erro }), "erro");
    if (typeof mostraErroControle === "function") mostraErroControle({ ...j.erro_pausa, saida_controle: "" });
  }
  if (vivo) { if (!(sim.avisoAte > Date.now())) { if (j.erro_pausa || txtMotivo) { $("msg").textContent = j.erro_pausa ? tr("simu.bancada_erro", { erro: j.erro_pausa.erro }) : txtMotivo; $("msg").className = "erro"; } else if (j.nome) msg(j.estado === "pausada" ? tr("simu.sim_pausada") : tr("simu.simulando", { nome: j.nome })); } clearTimeout(sim.timer);
    const pergunta = async () => {
      try { const r = await api("editor/rodada?vista=1"); sim.falhas = 0; acompanha(r); }   // vista: esta página está olhando (o Run online pausa sem ninguém)
      catch (e) {
        sim.falhas = (sim.falhas || 0) + 1;
        if (sim.falhas <= 10) { msg(tr("simu.sim_sem_resposta", { erro: e.message }), "erro"); sim.timer = setTimeout(() => acompanha(j), 500 * sim.falhas); }
        else {                                           // 35 s sem resposta: diz, e continua perguntando de 5 em 5 s (o Run pode estar andando lá)
          if (sim.falhas === 11) msg(tr("simu.sim_perdi"), "erro");
          sim.estado = "desconhecido"; estadoBotoesSim(); mostraRun(); pintaPecas(); $("vivos").hidden = true; sim.timer = setTimeout(pergunta, 5000);
          $("progresso").classList.remove("ativo"); if (typeof travaControle === "function") travaControle(false); }
      }
    };
    sim.timer = setTimeout(pergunta, 400); return; }
  // o servidor reiniciou no meio: ele responde só "parada", sem a rodada (dizia "rodada undefined: undefined amostras")
  // (sem o "inicio" de antes também: uma rodada recusada ainda no preparo, vista de outra página; nada a dizer)
  if (estavaViva && !j.inicio) { if (deAntes && deAntes.inicio) msg(tr("simu.sim_reiniciou"), "erro"); return; }
  if ((j.estado === "fim" || j.estado === "parada") && estavaViva && typeof atualizaVistas === "function") atualizaVistas();   // o que foi nas mensagens
  if (j.estado === "fim" || j.estado === "parada") {
    const subst = (j.substituidas || []).reduce((a, x) => a + x.tamanho, 0);
    // curta: com dezenas de sinais (o MMC), a lista empurrava "abrir em nova aba" e "guardar" para depois do corte (…)
    const sn = j.sinais || [];
    const p = { nome: j.nome, n: j.amostras, sinais: sn.length > 3 ? tr("simu.n_sinais", { n: sn.length }) : sn.join(", "), s: j.segundos };
    $("msg").innerHTML = `<span title="${escT(sn.join(", "))}">${escT(tr(j.estado === "fim" ? "simu.fim_rodada" : "simu.fim_parada", p))}</span>` +
      ` · <a href="${urlScope(j.arquivo, false)}" target="_blank">${escT(tr("simu.nova_aba"))}</a>${(j.substituidas || []).length ? " · " + escT(tr("simu.substituiu", { mb: (subst / 1e6).toFixed(1) })) : ""}`;
    // "guardar esta rodada": um botão do cabeçalho (na mensagem, ele ficava depois do corte "…" quando a linha é curta)
    if (j.arquivo && sim.guardarDe !== j.arquivo) { sim.guardarDe = j.arquivo; sim.guardarJ = j; $("bt-guardar").hidden = false; $("bt-guardar").classList.remove("ativo"); tituloGuardar(); }
    $("msg").className = "ok";
    const fimDe = `${j.inicio}|${j.estado}`;             // uma linha por rodada (o Virar rodada e a consulta da página podem
    if (sim.fimAnotado !== fimDe) { sim.fimAnotado = fimDe; anota(tr(j.estado === "fim" ? "simu.anota_fim" : "simu.anota_parada", p), "ok"); }   // ver o mesmo fim)
    if (j.arquivo) { sim.ultimo = j.arquivo; mostraScope(true, urlScope(j.arquivo)); }
  } else if (j.estado === "erro") { msg(tr("simu.sim_nao_rodou", { erro: j.erro }), "erro"); if (j.erro_controle && typeof mostraErroControle === "function") mostraErroControle(j); }
  if (j.nao_reabriu) msg(j.nao_reabriu, "erro");          // a folha do Gecko ficou vazia: em vermelho no topo, no lugar do "terminou"
  if ((j.estado === "fim" || j.estado === "parada") && j.saida_controle !== undefined && typeof saidaControle === "function") saidaControle(j.saida_controle || "");
}
// ---------------------------------------------------------------- os controles ao vivo (Marcelo, 19/12/2026: o V11 do TCA785 num
// potenciômetro). Com a rodada andando, um cartão embaixo do desenho com o botão, a chave e o pulso de cada controle ao vivo (a
// tabela "Ao vivo" do painel Controle) e o limite de velocidade. Cada mexida vai ao servidor (editor/vivo), que a escreve no
// CONST no começo do bloco seguinte e a anota (vivos.jsonl, na pasta da rodada); no fim, "↻ repetir os movimentos" roda de novo
// com os mesmos valores nos mesmos passos (o resultado sai igual). Arrastar manda no máximo ~12 valores por segundo (o último
// sempre vai); o seq põe em ordem um pedido que a rede atrasou. O valor que o servidor devolve não passa por cima do que a
// mão está mexendo (1,5 s depois da última mexida)
const vivosUi = { rodada: null, quem: Math.random().toString(36).slice(2, 12), seq: 0, mexeu: {}, fila: {}, indo: {}, fechado: null, ultimo: null };
const RITMOS = [1, 0.1, 0.01, 1e-3, 1e-4, 1e-5];
const textoRitmo = (v) => (v === 1 ? tr("simu.vv_tempo_real") : tr("simu.vv_vel_op", { t: si(v, "s") }));
function desenhaVivos(j) {
  const box = $("vivos"), viva = j.estado === "rodando" || j.estado === "pausada", lista = (viva && j.vivos) || [];
  const repetir = !viva && (j.estado === "fim" || j.estado === "parada") && j.vivos_n > 0 && !!j.arquivo && vivosUi.fechado !== j.inicio
    && (j.circuito === undefined || !dados || !dados.chave_layout || j.circuito === dados.chave_layout);   // o "repetir" de outro circuito rodaria neste os movimentos dele
  if (!(viva && (lista.length || j.velocidade || j.bancada)) && !repetir) { box.hidden = true; if (!viva) vivosUi.rodada = null; return; }
  const chave = `${j.inicio}|${viva ? "rodando" : "fim"}|${tr("simu.vv_titulo")}`;   // monta uma vez por rodada (e no fim; e no idioma novo)
  if (box.dataset.chave !== chave) {
    box.dataset.chave = chave; vivosUi.rodada = viva ? j.inicio : null; vivosUi.mexeu = {}; vivosUi.fila = {};
    if (!viva) {
      vivosUi.ultimo = j;
      box.innerHTML = `<div class="vv-cab"><b>${escT(tr("simu.vv_titulo"))}</b><span>${escT(tr("simu.vv_movimentos", { n: j.vivos_n }))}</span>
        <button type="button" class="vv-repetir" title="${escT(tr("simu.t_vv_repetir"))}">${escT(tr("simu.vv_repetir"))}</button>
        <button type="button" class="vv-fecha" title="${escT(tr("simu.t_vv_fecha"))}" aria-label="${escT(tr("simu.t_vv_fecha"))}">✕</button></div>`;
    } else {
      const vel = j.velocidade || null, opts = !vel || RITMOS.includes(vel) ? RITMOS : [...RITMOS, vel].sort((a, b) => b - a);
      const linha = (v) => { const nome = `<span class="vv-nome" title="${escT(v.alvo)}">${htmlMat(v.alvo)}</span>`, un = v.unidade || "";
        const fx = { min: si(v.min, un), max: si(v.max, un) };
        if (v.tipo === "botao") return `<div class="vv" data-alvo="${escT(v.alvo)}">${nome}<input type="range" min="${v.min}" max="${v.max}" step="${v.passo > 0 ? v.passo : (v.max - v.min) / 1000}"
          value="${v.valor}" title="${escT(tr("simu.t_vv_botao", fx))}" aria-label="${escT(v.alvo)}"><output${GIRA.includes(v.ci) ? ' class="vv-pot"' : ""}></output></div>`;
        if (v.tipo === "chave") return `<div class="vv" data-alvo="${escT(v.alvo)}">${nome}<button type="button" class="vv-chave" aria-pressed="false" title="${escT(tr("simu.t_vv_chave", fx))}"></button><output></output></div>`;
        if (v.tipo === "aperta") return `<div class="vv" data-alvo="${escT(v.alvo)}">${nome}<button type="button" class="vv-aperta" title="${escT(tr("simu.t_vv_aperta"))}">${escT(tr("simu.vv_aperta"))}</button></div>`;
        return `<div class="vv" data-alvo="${escT(v.alvo)}">${nome}<button type="button" class="vv-pulso" title="${escT(tr("simu.t_vv_pulso", { ...fx, largura: si(v.largura, "s") }))}">⏵ ${escT(tr("simu.vv_pulso"))}</button></div>`; };
      box.innerHTML = `<div class="vv-cab"><b>${escT(tr("simu.vv_titulo"))}</b>
        <label title="${escT(tr("simu.t_vv_velocidade"))}">${escT(tr("simu.vv_velocidade"))} <select class="vv-vel"><option value="">${escT(tr("simu.vv_sem_limite"))}</option>${opts.map((v) =>
          `<option value="${v}"${v === vel ? " selected" : ""}>${escT(textoRitmo(v))}</option>`).join("")}</select></label><span class="vv-medido"></span></div>
        ${lista.length ? `<div class="vv-lista">${lista.map(linha).join("")}</div>` : ""}
        ${j.bancada ? `<div class="vv-banc"><button type="button" class="vv-gravar" title="${escT(tr("simu.t_vv_gravar"))}">${escT(tr("simu.vv_gravar"))}</button>
          <button type="button" class="vv-virar" title="${escT(tr("simu.t_vv_virar"))}">${escT(tr("simu.vv_virar"))}</button><button type="button" class="vv-continuar" hidden title="${escT(tr("simu.t_vv_continuar"))}">▶ ${escT(tr("simu.vv_continuar"))}</button><span class="vv-trecho" role="status"></span></div>` : ""}`;
    }
  }
  box.hidden = false;
  if (!viva) return;
  const agora = Date.now(), med = box.querySelector(".vv-medido"), gt = box.querySelector(".vv-trecho"), g = j.gravando;
  if (gt) {                                              // o "Gravar daqui" em andamento: quanto já foi (o botão espera ele acabar)
    gt.textContent = g ? tr("simu.vv_gravando", { n: g.n, feito: duracao(Math.max(0, Math.min(g.segundos, g.feito || 0))), total: duracao(g.segundos) }) : "";
    box.querySelector(".vv-gravar").disabled = !!g;
  }
  const bc = box.querySelector(".vv-continuar"); if (bc) bc.hidden = !(j.estado === "pausada" && !j.erro_pausa);   // o Run online que pausou sozinho, no celular (sem o ▶ do cabeçalho)
  if (med) { const lento = j.velocidade && j.ritmo && j.ritmo < 0.7 * j.velocidade;
    med.innerHTML = j.estado === "rodando" && j.ritmo ? `${escT(tr("simu.vv_medido", { t: si(j.ritmo, "s") }))}${lento ? ` · <span class="vv-lento">${escT(tr("simu.vv_lento"))}</span>` : ""}` : ""; }
  for (const v of lista) {
    const lin = box.querySelector(`.vv[data-alvo="${CSS.escape(v.alvo)}"]`); if (!lin) continue;
    const mexendo = agora - (vivosUi.mexeu[v.alvo] || 0) < 1500, rg = lin.querySelector("input[type=range]"), ch = lin.querySelector(".vv-chave");
    if (rg && !mexendo) rg.value = v.valor;                // (com o foco também: girado no desenho ou noutra página, o cartão acompanha)
    if (ch && !mexendo) ch.setAttribute("aria-pressed", String(v.valor === v.max));
    mostraVivo(lin, v, mexendo ? undefined : v.valor);
  }
}
// outro circuito na página (aberto, novo, fechado): o "repetir os movimentos" era do anterior
function esqueceVivos() { if (simulando()) return; vivosUi.fechado = (vivosUi.ultimo || {}).inicio ?? vivosUi.fechado; vivosUi.ultimo = null; $("vivos").hidden = true; }
function mostraVivo(lin, v, real) {                      // o valor ao lado do controle: o real (do servidor: o do circuito pode estar fora da faixa do botão) ou o do campo, que a mão pôs
  const out = lin.querySelector("output"), rg = lin.querySelector("input[type=range]"), ch = lin.querySelector(".vv-chave"), contato = v.elemento && !v.pot;
  if (ch) ch.textContent = tr(ch.getAttribute("aria-pressed") === "true" ? (contato ? "simu.peca.fechada" : "simu.vv_ligado") : contato ? "simu.peca.aberta" : "simu.vv_desligado");
  if (!out || contato) return;
  const x = real !== undefined ? Number(real) : rg ? Number(rg.value) : ch && ch.getAttribute("aria-pressed") === "true" ? v.max : v.min;
  out.textContent = GIRA.includes(v.ci) && v.r ? `${si(potAgora(v.r, x, cursorDe(v, v.folha)), "Ω")} · ${si(x, "%")}` : si(x, v.unidade || "");
}
// um movimento ao servidor. A rede que falha (sem resposta, ou a de erro de um proxy) repete o mesmo pedido enquanto for a mesma
// rodada: a soltura de um botão perdida deixava o contato fechado no circuito. A recusa do servidor vai para quem chamou.
// desiste(): já há um valor mais novo do mesmo controle
async function enviaVivo(corpo, desiste) {
  for (let k = 0; ; k++) {
    try { return await api("editor/vivo", { ...corpo, quem: vivosUi.quem }); }
    catch (e) {
      if (e.dados || k >= 20 || vivosUi.rodada !== corpo.rodada) throw e;
      if (desiste && desiste()) return null;
      vivosUi.mexeu[corpo.alvo] = Date.now(); if (pecasMao[corpo.alvo]) pecasMao[corpo.alvo].t = Date.now();   // o desenho espera com o valor da mão
      await new Promise((ok) => setTimeout(ok, Math.min(3000, 300 * (k + 1))));
    }
  }
}
function mandaVivo(alvo, valor) {                       // o último valor de cada controle; um pedido por vez, com ~80 ms entre eles
  vivosUi.mexeu[alvo] = Date.now(); vivosUi.fila[alvo] = valor;
  if (vivosUi.indo[alvo]) return;
  vivosUi.indo[alvo] = true;
  (async () => {
    try {
      while (alvo in vivosUi.fila && vivosUi.rodada != null) {
        const x = vivosUi.fila[alvo], rodada = vivosUi.rodada; delete vivosUi.fila[alvo];
        const seq = vivosUi.seq = Math.max(vivosUi.seq + 1, Date.now());   // a ordem entre os pedidos desta página (quem)
        try { await enviaVivo({ alvo, valor: x, rodada, seq }, () => alvo in vivosUi.fila); }
        catch (e) {
          if (vivosUi.rodada !== rodada) continue;       // o pedido era da rodada que acabou: o que a mão mexeu nesta ainda vai
          msg(e.message, "erro"); break;
        }
        await new Promise((ok) => setTimeout(ok, 80));
      }
    } finally { vivosUi.indo[alvo] = false; }
  })();
}
// ---------------------------------------------------------------- a chave, o botão de apertar e o LED no desenho (Marcelo, 21/12:
// "leds também, para eletrônica digital, muito útil ele acender e apagar"). São CIs de dois pinos (ci/CHAVE, BOTAO e LED) com
// símbolo próprio. Com a rodada andando, um clique na chave a abre ou fecha e o botão fica fechado enquanto a mão segura (pelo
// caminho dos controles ao vivo, sem nada no painel Controle); o LED mostra a corrente média que o servidor mede entre duas
// consultas. Parada, a chave muda com dois cliques ou nas propriedades (um clique só a seleciona, como as outras peças)
const PECAS = { CHAVE: "chave", BOTAO: "aperta", LED: "led", RVAR: "gira", POT: "gira" };
// o potenciômetro (Marcelo, 23/12: "a bolinha é ruim de mexer com o mouse e no celular vai ser pior; se for a seta em cima do
// resistor, arrastando no sentido do resistor, e ele ser só potenciômetro, faz mais sentido"): a seta do cursor corre ao longo do
// corpo (0 %: no A; 100 %: no B) e acompanha o mouse ou o dedo. Com a rodada andando, a peça inteira serve para arrastar (e a roda do
// mouse, para o ajuste fino), pelo caminho dos controles ao vivo; parada, a seta muda a posição no circuito. Com 3 pinos (o CI POT),
// o fio do W desce até a seta; com 2 (o CI RVAR, a mesma peça com o W ligado no B por dentro), o fio da seta volta para o B
const GIRA = ["RVAR", "POT"];
const cursorDe = (e, folha) => (e.ci === "RVAR" ? "B" : (((dados || {}).cursores || {})[folha] || {})[e.elemento || e.nome] || "");
// a resistência que o circuito vê no potenciômetro (Marcelo, 23/12: "se é de 10k e está no 50 %, mostrar 5k [10k] · 50 %"): do A
// ao W; com o W ligado no A (reostato) ou o A solto, do W ao B; com o W solto, a seta não muda nada: o R inteiro, e o desenho diz por quê
const potAgora = (R, pos, cursor) => cursor === "solto" ? R : R * (cursor === "A" ? 100 - pos : pos) / 100;
const giroTexto = (R, pos, cursor) => cursor === "solto" ? `${si(R, "Ω")} · ${si(pos, "%")} · ${tr("simu.pot.w_solto")}`
  : `${si(potAgora(R, pos, cursor), "Ω")} [${si(R, "Ω")}] · ${si(pos, "%")}`;
// o nome de um pino para mostrar: um circuito salvo com o resistor variável de antes (22/12) tem os dois com os nomes 1 e 2
const pinoDito = (e, t) => (e.ci === "RVAR" && { 1: "A", 2: "B" }[t.interno]) || t.interno || "";
const CORPO_POT = 0.4;                                   // meia altura do corpo, em quadrados
function cursorGira(g, pos, cursor) {                    // a seta na posição (%), o fio dela e o trecho do resistor que o circuito vê
  const f = g.querySelector(".gira-cursor"); if (!f) return;
  const [cx, cy, meio, curso, wx, wy, bx] = ["cx", "cy", "meio", "curso", "wx", "wy", "bx"].map((k) => +g.dataset[k]), p = Math.min(100, Math.max(0, pos)), x = cx + (p - 50) / 50 * curso, base = cy - 1.2;
  const yv = g.dataset.wy ? Math.max(wy, cy - 1.55) : cy - 1.55, pts = g.dataset.wy ? [[wx, wy], [wx, yv], [x, yv], [x, base]] : [[bx - 0.25, cy], [bx - 0.25, yv], [x, yv], [x, base]];
  f.setAttribute("points", pts.map(([a, b]) => `${a * G},${b * G}`).join(" "));
  g.querySelector(".gira-seta").setAttribute("points", `${(x - 0.42) * G},${base * G} ${(x + 0.42) * G},${base * G} ${x * G},${(cy - CORPO_POT - 0.02) * G}`);
  const xk = cx - meio + 2 * meio * p / 100, [x0, x1] = cursor === "solto" ? [cx - meio, cx + meio] : cursor === "A" ? [xk, cx + meio] : [cx - meio, xk], t = g.querySelector(".gira-trecho");
  t.setAttribute("x", x0 * G); t.setAttribute("width", Math.max(0, x1 - x0) * G);
}
function desenhaGira(e, g, op) {
  const [bx, by] = e.tamanho, dt = (l) => e.terminais.find((t) => t.lado === l), a = dt("e"), b = dt("d"), w = dt("c"); if (!a || !b) return;
  // o corpo ocupa quase tudo entre o A e o B: quanto mais comprido, mais curso para a mão
  const cx = (a.x + b.x) / 2, cy = a.y, meio = Math.max(0.5, (b.x - a.x) / 2 - 0.5), L = { stroke: COR.lk, "stroke-width": 1.6, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" };
  const linha = (x1, y1, x2, y2) => no("line", { x1: x1 * G, y1: y1 * G, x2: x2 * G, y2: y2 * G, ...L }, g), corpo = { y: (cy - CORPO_POT) * G, height: 2 * CORPO_POT * G };
  no("rect", { class: "caixa corpo caixa-peca", x: (e.x - 0.5) * G, y: (e.y - 0.5) * G, width: bx * G, height: by * G, fill: "transparent", stroke: "transparent", "stroke-width": 1.6, rx: 4 }, g);
  g.classList.add("peca", `peca-${e.ci}`); Object.assign(g.dataset, { peca: `${folhaAtual}|${e.nome}`, cx, cy, meio, curso: meio - 0.1, wx: w ? w.x : "", wy: w ? w.y : "", bx: b.x });
  linha(a.x, cy, cx - meio, cy); linha(cx + meio, cy, b.x, cy);
  no("rect", { ...corpo, x: (cx - meio) * G, width: 2 * meio * G, fill: COR.corpo, stroke: "none" }, g);
  no("rect", { class: "gira-trecho", ...corpo, x: (cx - meio) * G, width: 0, fill: COR.lk, "fill-opacity": 0.25, stroke: "none" }, g);
  no("rect", { class: "gira-corpo", ...L, ...corpo, x: (cx - meio) * G, width: 2 * meio * G }, g);
  no("polyline", { class: "gira-cursor", ...L }, g);     // o fio da seta (os pontos: cursorGira)
  no("polygon", { class: "gira-seta", fill: "#d64545", stroke: "#d64545", "stroke-width": 1, "stroke-linejoin": "round" }, g);
  for (const t of e.terminais) {
    const s = t.lado === "d" ? 1 : -1;
    texto(g, t.lado === "c" ? t.x + 0.45 : t.x - 0.4 * s, t.lado === "c" ? t.y + 0.45 : t.y + 0.78, pinoDito(e, t), { "text-anchor": "middle", fill: COR.rot, "font-size": 0.5 * G });
    op.rotulo(t, t.x + 0.3 * s, t.y - 0.45, { "text-anchor": s < 0 ? "end" : "start", fill: COR.rot, "font-size": 0.55 * G }, s < 0 ? "e" : "d");
    if (t.junto) no("circle", { class: "junto", cx: t.x * G, cy: t.y * G, r: 0.45 * G, fill: "none", stroke: COR.erro, "stroke-width": 1.6, "stroke-dasharray": "3 2" }, g);
  }
  no("title", {}, g);
  texto(g, cx, cy + 0.84, e.nome, { "text-anchor": "middle", fill: COR.nome, "font-size": 0.55 * G, "font-weight": 600 });   // os textos no meio dos
  texto(g, cx, cy + 1.27, "", { class: "gira-valor", "text-anchor": "middle", fill: COR.nome, "font-size": 0.45 * G, stroke: COR.cartao, "stroke-width": 0.16 * G, "paint-order": "stroke" });    // dois pinos (um valor comprido passa por cima do fio que desce de um deles)
}
function pintaGira(e, g) {
  const v = vivoDaPeca(g.dataset.peca), mao = v && pecasMao[v.alvo], p = e.peca || {}, cursor = cursorDe(e, folhaAtual);
  const pos = v ? (mao && mao.pos !== undefined && Date.now() - mao.t < 1500 ? mao.pos : v.valor) : p.pos === undefined ? 50 : p.pos, R = v && v.r ? v.r : p.R || 0;
  if (!g.querySelector(".gira-seta")) return;
  g.dataset.pos = pos; cursorGira(g, pos, cursor);
  g.querySelector(".gira-valor").textContent = R ? giroTexto(R, pos, cursor) : "";
  const viva = !!v && v.tipo === "botao", parada = !viva && ed.ligado && !simulando(); g.classList.toggle("mao", viva); g.classList.toggle("gira", viva); g.classList.toggle("giravel", parada);
  g.querySelector("title").textContent = (viva || parada ? tr(viva ? "simu.peca.dica_gira_viva" : "simu.peca.dica_gira", { nome: e.nome }) : e.nome) + (R && e.ci === "POT" ? `\nA–W: ${si(R * pos / 100, "Ω")} · W–B: ${si(R * (100 - pos) / 100, "Ω")}` : "");
}
// mexer pela mão no desenho, com a rodada andando: a posição nova (no degrau do controle), o cartão junto e o servidor pelo mandaVivo
const giroBruto = {};                                    // a posição sem o degrau: vários passos pequenos da roda somam
function poeGiro(v, pedida) {
  const m = pecasMao[v.alvo], passo = v.passo > 0 ? v.passo : 0.5, noCurso = (x) => Math.min(v.max, Math.max(v.min, x)), x = noCurso(pedida), pos = noCurso(Math.round(x / passo) * passo);
  const mudou = pos !== (m && m.pos !== undefined && Date.now() - m.t < 1500 ? m.pos : v.valor);   // (a posição da mão numa rodada anterior não conta)
  giroBruto[v.alvo] = x; pecasMao[v.alvo] = { pos, t: Date.now() }; if (!mudou) return;
  const lin = $("vivos").querySelector(`.vv[data-alvo="${CSS.escape(v.alvo)}"]`), rg = lin && lin.querySelector("input[type=range]");
  if (rg) { rg.value = pos; mostraVivo(lin, v); }
  pintaPecas(); mandaVivo(v.alvo, pos);
}
function gira(v, delta) {
  const m = pecasMao[v.alvo]; poeGiro(v, (giroBruto[v.alvo] !== undefined && m && Date.now() - m.t < 1500 ? giroBruto[v.alvo] : v.valor) + delta);
}
// quantos pixels da tela a seta anda de 0 a 100 % (com o zoom de agora): a mão e a seta andam juntas
const cursoPx = (g) => Math.max(1, 2 * +g.dataset.curso * G * $("svg").getBoundingClientRect().width / ver.w);
const COR_LED = { vermelho: "#ff3b30", amarelo: "#ffc400", verde: "#22d65b", azul: "#2f8bff", branco: "#f4f7ff" };
const LED_CHEIO = 0.01, LED_DEMAIS = 0.05;               // A: brilho cheio e corrente que queimaria um LED comum
const pecasMao = {};                                     // o que a mão pôs há pouco (até o servidor responder igual)
const ligadaParada = (e) => !!(e.peca && e.peca.ligada), corLed = (e) => (e.peca && COR_LED[e.peca.cor] ? e.peca.cor : "vermelho");
function desenhaPeca(e, g, op) {
  if (GIRA.includes(e.ci)) { desenhaGira(e, g, op); return; }
  const [bx, by] = e.tamanho, cx = e.x - 0.5 + bx / 2, cy = (e.terminais[0] || { y: e.y + 1 }).y, L = { stroke: COR.lk, "stroke-width": 1.8, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" };
  const q = (x, y) => `${(cx + x) * G},${(cy + y) * G}`, titulo = (txt) => { const t = no("title", {}, g); t.textContent = txt; };
  no("rect", { class: "caixa corpo caixa-peca", x: (e.x - 0.5) * G, y: (e.y - 0.5) * G, width: bx * G, height: by * G, fill: "transparent", stroke: "transparent", "stroke-width": 1.6, rx: 4 }, g);
  g.classList.add("peca", `peca-${e.ci}`); g.dataset.peca = `${folhaAtual}|${e.nome}`;
  const ab = e.ci === "LED" ? 0.62 : 0.85;               // meia abertura do símbolo
  for (const t of e.terminais) {
    const s = t.lado === "d" ? 1 : -1;
    no("line", { x1: t.x * G, y1: t.y * G, x2: (cx + s * ab) * G, y2: cy * G, ...L }, g);
    op.rotulo(t, t.x + 0.3 * s, t.y - 0.45, { "text-anchor": s < 0 ? "end" : "start", fill: COR.rot, "font-size": 0.55 * G }, s < 0 ? "e" : "d");
    if (t.junto) no("circle", { class: "junto", cx: t.x * G, cy: t.y * G, r: 0.45 * G, fill: "none", stroke: COR.erro, "stroke-width": 1.6, "stroke-dasharray": "3 2" }, g);
  }
  if (e.ci === "LED") {
    no("circle", { class: "led-halo", cx: cx * G, cy: cy * G, r: 1.45 * G, fill: COR_LED[corLed(e)], opacity: 0 }, g);
    no("circle", { class: "led-lente", cx: cx * G, cy: cy * G, r: 0.92 * G, fill: COR.cartao, stroke: COR.lk, "stroke-width": 1.4 }, g);
    no("circle", { class: "led-luz", cx: cx * G, cy: cy * G, r: 0.86 * G, fill: COR_LED[corLed(e)], opacity: 0.16 }, g);
    no("polygon", { points: `${q(-0.42, -0.46)} ${q(-0.42, 0.46)} ${q(0.4, 0)}`, ...L, fill: COR.lk }, g);
    no("polyline", { points: `${q(0.4, -0.48)} ${q(0.4, 0.48)}`, ...L }, g);
    no("polyline", { points: `${q(-0.62, 0)} ${q(-0.42, 0)}`, ...L }, g); no("polyline", { points: `${q(0.4, 0)} ${q(0.62, 0)}`, ...L }, g);
    for (const dx of [0.75, 1.15]) no("polyline", { points: `${q(dx, -0.8 + (dx - 0.75) * 0.9)} ${q(dx + 0.42, -1.22 + (dx - 0.75) * 0.9)} ${q(dx + 0.16, -1.2 + (dx - 0.75) * 0.9)} ${q(dx + 0.42, -1.22 + (dx - 0.75) * 0.9)} ${q(dx + 0.4, -0.96 + (dx - 0.75) * 0.9)}`, ...L, "stroke-width": 1.2 }, g);
    titulo("");
  } else {
    if (e.ci === "CHAVE") no("line", { class: "peca-braco", x1: (cx - ab) * G, y1: cy * G, x2: (cx + ab) * G, y2: cy * G, ...L, "stroke-width": 3 }, g);
    else {
      const gb = no("g", { class: "peca-embolo" }, g);
      no("line", { x1: (cx - ab - 0.2) * G, y1: cy * G, x2: (cx + ab + 0.2) * G, y2: cy * G, ...L, "stroke-width": 3 }, gb);
      no("line", { x1: cx * G, y1: cy * G, x2: cx * G, y2: (cy - 0.55) * G, ...L, "stroke-width": 3 }, gb);
      no("rect", { class: "peca-tampa", x: (cx - 0.55) * G, y: (cy - 0.85) * G, width: 1.1 * G, height: 0.4 * G, rx: 3, fill: "#d64545", stroke: COR.lk, "stroke-width": 1 }, gb);
    }
    for (const s of [-1, 1]) no("circle", { cx: (cx + s * ab) * G, cy: cy * G, r: 0.17 * G, fill: COR.cartao, stroke: COR.lk, "stroke-width": 1.8 }, g);
    titulo("");
  }
  texto(g, cx, e.y + by - 0.5 + 0.1, e.nome, { "text-anchor": "middle", fill: COR.nome, "font-size": 0.55 * G, "font-weight": 600 });
}
// o controle ao vivo de uma peça na rodada em andamento (null: nenhuma rodada, ou a peça não é dela)
// (com o cadeado fechado também: recarregar a página no meio do Run, a segunda página e o celular mostram o mesmo circuito, e as
// peças dele continuam vivas; a rodada diz de qual circuito é)
const daRodada = () => !!dados && ["rodando", "pausada"].includes(sim.estado) && (!!dados.editor || (!!dados.do_editor && (sim.ultimaRodada || {}).circuito === dados.chave_layout));
const vivoDaPeca = (chave) => (daRodada() && ((sim.ultimaRodada || {}).vivos || []).find((v) => v.elemento && `${v.folha}|${v.elemento}` === chave)) || null;
function pintaPecas() {                                  // a posição das chaves e o brilho dos LEDs, sem refazer o desenho
  const gs = $("svg").querySelectorAll(".el.peca"); if (!gs.length || !dados || !dados.folhas[folhaAtual]) return;
  const leds = new Map(((daRodada() && (sim.ultimaRodada || {}).leds) || []).map((l) => [`${l.folha}|${l.elemento}`, l.i]));
  for (const g of gs) {
    const e = dados.folhas[folhaAtual].elementos[+g.dataset.i]; if (!e) continue;
    if (GIRA.includes(e.ci)) { pintaGira(e, g); continue; }
    const dica = g.querySelector("title");
    if (e.ci === "LED") {
      const i = leds.get(g.dataset.peca), b = i > 2e-5 ? Math.min(1, i / LED_CHEIO) ** 0.45 : 0, demais = i > LED_DEMAIS;   // o olho: a raiz, e não a corrente
      g.dataset.brilho = b.toFixed(3); g.classList.toggle("led-demais", demais);
      g.querySelector(".led-luz").setAttribute("opacity", (0.16 + 0.84 * b).toFixed(3)); g.querySelector(".led-halo").setAttribute("opacity", (0.38 * b).toFixed(3));
      dica.textContent = i === undefined ? tr("simu.peca.dica_led", { nome: e.nome }) : tr(demais ? "simu.peca.dica_led_demais" : "simu.peca.dica_led_i", { nome: e.nome, i: si(Math.abs(i) < 1e-6 ? 0 : i, "A") });
      continue;
    }
    const v = vivoDaPeca(g.dataset.peca), mao = v && pecasMao[v.alvo], ligada = v ? (mao && Date.now() - mao.t < 1500 ? mao.ligada : v.valor === v.max) : ligadaParada(e);
    g.classList.toggle("ligada", ligada); g.classList.toggle("mao", !!v);
    const cx = e.x - 0.5 + e.tamanho[0] / 2, cy = (e.terminais[0] || { y: e.y + 1 }).y;
    if (e.ci === "CHAVE") { const br = g.querySelector(".peca-braco"); br.setAttribute("x2", (cx + (ligada ? 0.85 : 0.6)) * G); br.setAttribute("y2", (cy - (ligada ? 0 : 0.85)) * G); }
    else g.querySelector(".peca-embolo").setAttribute("transform", `translate(0,${(ligada ? 0 : -0.45) * G})`);
    dica.textContent = tr(e.ci === "BOTAO" ? (v ? "simu.peca.dica_botao_viva" : "simu.peca.dica_botao") : v ? "simu.peca.dica_chave_viva" : "simu.peca.dica_chave", { nome: e.nome });
  }
}
async function mudaPeca(e, muda) {                        // parada: a posição da chave ou a cor do LED (com desfazer)
  const fs = alvos(), descr = ("cor" in muda ? tr("simu.peca.d_cor", { nome: e.nome, cor: tr("simu.peca.cor_" + muda.cor) }) : tr(muda.ligada ? "simu.peca.d_fechada" : "simu.peca.d_aberta", { nome: e.nome })) + nosSMs(fs);
  try { const r = await api("editor/peca", { nome: e.nome, folha: folhaAtual, folhas: fs, ...muda, descr }); novoEstado(r); msg(descr, "ok"); }
  catch (er) { msg(er.message, "erro"); }
}
// o botão de apertar: cada aperto e cada soltura vão ao servidor, na ordem (o último valor sozinho perderia um clique rápido)
let filaAperta = Promise.resolve();
function mandaAperta(alvo, ligada) {
  const rodada = vivosUi.rodada; if (rodada == null) return;
  const seq = vivosUi.seq = Math.max(vivosUi.seq + 1, Date.now());
  pecasMao[alvo] = { ligada, t: Date.now() }; pintaPecas();
  filaAperta = filaAperta.then(() => enviaVivo({ alvo, valor: ligada, rodada, seq })).catch((e) => { if (vivosUi.rodada === rodada) msg(e.message, "erro"); });
}
// quem segura cada botão agora: o ponteiro (cada dedo tem o seu número) ou "tecla". O dedo que solta é o que apertou: outro dedo
// na tela não abre o contato
const apertados = new Map();
const aperta = (alvo, quem) => { solta(quem); const ja = [...apertados.values()].includes(alvo); apertados.set(quem, alvo); if (!ja) mandaAperta(alvo, true); };
const solta = (quem) => { if (!apertados.has(quem)) return; const a = apertados.get(quem); apertados.delete(quem); if (![...apertados.values()].includes(a)) mandaAperta(a, false); };
const soltaTudo = () => { for (const q of [...apertados.keys()]) solta(q); girando.clear(); };
const girando = new Map();                               // a seta de um potenciômetro na mão, com a rodada andando: anda junto com o ponteiro (cada dedo com a sua)
for (const t of ["pointerup", "pointercancel"]) addEventListener(t, (ev) => { solta(ev.pointerId); girando.delete(ev.pointerId); }, true);
addEventListener("blur", soltaTudo);
document.addEventListener("visibilitychange", () => { if (document.hidden) soltaTudo(); });
addEventListener("keyup", (ev) => { if (ev.key === " " || ev.key === "Enter") solta("tecla"); }, true);   // onde quer que o foco esteja
addEventListener("pointermove", (ev) => {
  // solto fora do alcance da página (sobre o Scope, que é outra página, ou outra janela): o movimento seguinte já vem sem o botão
  if (!(ev.buttons & 1) && (apertados.has(ev.pointerId) || girando.has(ev.pointerId))) { solta(ev.pointerId); girando.delete(ev.pointerId); return; }
  const g = girando.get(ev.pointerId); if (!g) return;
  const v = ((sim.ultimaRodada || {}).vivos || []).find((q) => q.alvo === g.alvo); if (!v || !["rodando", "pausada"].includes(sim.estado)) { girando.delete(ev.pointerId); return; }
  if (ev.clientX !== g.x || g.moveu) { g.moveu = true; poeGiro(v, g.pos + (ev.clientX - g.x) / g.px * 100); }
}, true);
// a roda do mouse sobre a peça move a seta dela, em vez de dar zoom (Shift: de 0,5 em 0,5 %; o navegador manda o Shift no deltaX)
addEventListener("wheel", (ev) => {
  const g = ev.target.closest && ev.target.closest("#svg .el.peca.gira"), v = g && !ev.ctrlKey && !ev.metaKey && vivoDaPeca(g.dataset.peca); if (!v) return;
  ev.preventDefault(); ev.stopPropagation(); esconde();
  const d = -(ev.deltaY || ev.deltaX) * (ev.deltaMode === 1 ? 33 : ev.deltaMode === 2 ? 400 : 1); if (!d) return;
  gira(v, ev.shiftKey ? Math.sign(d) * (v.passo || 0.5) : Math.max(-10, Math.min(10, d * 0.04)));
}, { capture: true, passive: false });
{ // a mão numa peça do desenho, com a rodada andando: antes do resto (não arrasta a folha, não seleciona, nem o toque do celular)
  const daMao = (ev) => { const g = ev.target.closest && ev.target.closest("#svg .el.peca.mao"); return g && ev.button !== 1 && ev.button !== 2 && !ev.shiftKey ? g : null; };
  // enquanto a mão segura, os eventos do ponteiro vêm para o desenho (o Scope ao lado é outra página: solto em cima dele, o botão
  // ficava apertado); o clique do fim vem então do próprio desenho, e não é um clique na folha
  let cliqueNosso = false;
  const segura = (ev) => { cliqueNosso = true; try { $("svg").setPointerCapture(ev.pointerId); } catch (e) { /* o ponteiro já se foi */ } };
  addEventListener("pointerdown", (ev) => {
    cliqueNosso = false;
    const g = daMao(ev), v = g && vivoDaPeca(g.dataset.peca); if (!v) return;
    ev.stopPropagation(); esconde();
    if (v.tipo === "aperta") { segura(ev); aperta(v.alvo, ev.pointerId); return; }
    if (v.pot) { segura(ev); girando.set(ev.pointerId, { alvo: v.alvo, x: ev.clientX, pos: +g.dataset.pos, px: cursoPx(g) }); if (ev.cancelable) ev.preventDefault(); return; }
    const liga = !g.classList.contains("ligada"), ch = $("vivos").querySelector(`.vv[data-alvo="${CSS.escape(v.alvo)}"] .vv-chave`);
    pecasMao[v.alvo] = { ligada: liga, t: Date.now() }; pintaPecas(); mandaVivo(v.alvo, liga);
    if (ch) { ch.setAttribute("aria-pressed", String(liga)); mostraVivo(ch.closest(".vv"), v); }   // o cartão acompanha na hora
  }, true);
  for (const t of ["mousedown", "click", "dblclick", "touchstart", "contextmenu"]) addEventListener(t, (ev) => { if (daMao(ev) || (cliqueNosso && ev.target === $("svg"))) { ev.stopPropagation(); if (ev.cancelable && t !== "touchstart") ev.preventDefault(); } }, { capture: true, passive: t === "touchstart" });
}
let setaMao = null;                                       // a seta de um potenciômetro na mão, com a simulação parada
{ // arrastá-la muda a posição no circuito (ao soltar, um passo do desfazer); o resto da peça continua a selecionar e a mudar de lugar.
  // No dedo, a seta vale com folga em volta; num desenho pequeno demais para acertar, o dedo arrasta a folha, como em tudo o mais
  const livre = (ev) => ed.ligado && !simulando() && !ed.colocar && !ed.fio.modo && !ed.conector && !ev.button && !ev.shiftKey && !ev.ctrlKey && !ev.metaKey && !($("mv-faixa") && !$("mv-faixa").hidden);
  const naSeta = (ev) => {
    const g = ev.target.closest && ev.target.closest("#svg .el.peca.giravel"), q = g && g.querySelector(".gira-seta").getBoundingClientRect(); if (!q || !livre(ev)) return null;
    const dedo = ev.pointerType === "touch", raio = Math.max(0.75 * q.width, dedo ? Math.min(24, 1.7 * q.width) : 0);   // (a seta tem 0,84 quadrado)
    return Math.hypot(ev.clientX - q.x - q.width / 2, ev.clientY - q.y - q.height / 2) <= raio && !(dedo && cursoPx(g) < 36) && !terminalSob(ev) ? g : null;
  };
  // (a peça é procurada a cada vez: a resposta de um pedido anterior pode trocar o estado no meio do arrasto)
  const pinta = (s, pos) => {
    const fl = dados.folhas[s.folha], e = fl && fl.elementos.find((q) => q.nome === s.nome); if (!e) return;
    e.peca = { ...e.peca, pos }; pintaPecas(); const i = ed.sel === s.nome && folhaAtual === s.folha && $("p-pot-pos"); if (i) i.value = pos;
  };
  const larga = () => { const s = setaMao; setaMao = null; if (s) pinta(s, s.pos); };   // desistir: a seta volta
  addEventListener("pointerdown", (ev) => {
    if (setaMao) { larga(); return; }                    // o segundo dedo: é o zoom, e não a seta
    const g = naSeta(ev); if (!g) return;
    esconde(); realcaTerminal(null);
    setaMao = { nome: g.dataset.peca.slice(g.dataset.peca.indexOf("|") + 1), folha: folhaAtual, x: ev.clientX, pos: +g.dataset.pos, px: cursoPx(g), id: ev.pointerId };
    if (ev.pointerType === "touch") return;              // (os gestos da folha também precisam do primeiro dedo)
    ev.stopPropagation(); try { $("svg").setPointerCapture(ev.pointerId); } catch (e) { /* o ponteiro já se foi */ }
  }, true);
  addEventListener("mousedown", (ev) => { if (setaMao) ev.stopPropagation(); }, true);
  addEventListener("pointermove", (ev) => {
    if (!setaMao || ev.pointerId !== setaMao.id) return;
    const s = setaMao; if (!s.moveu && Math.abs(ev.clientX - s.x) < 3) return;
    s.moveu = true; if (ev.pointerType !== "touch") ev.stopPropagation(); esconde(); s.nova = Math.round(Math.min(100, Math.max(0, s.pos + (ev.clientX - s.x) / s.px * 100)) * 2) / 2; pinta(s, s.nova);
  }, true);
  addEventListener("pointerup", async (ev) => {
    if (!setaMao || ev.pointerId !== setaMao.id) return;
    const s = setaMao; setaMao = null;
    if (!s.moveu) {                                      // um clique na peça (o do dedo, o navegador manda em seguida)
      const e = ev.pointerType !== "touch" && s.folha === folhaAtual && dados.folhas[s.folha].elementos.find((q) => q.nome === s.nome); if (!e) return;
      const ja = ed.sel === e.nome && !ed.multi.size; seleciona(e); if (ja) mostraPainelProps(); return;
    }
    if (s.nova === s.pos) return;
    try { await mudaPot(s.nome, s.folha, { pos: s.nova }, tr("simu.pot.d_pos", { nome: s.nome, v: `${s.nova} %` })); }
    catch (er) { pinta(s, s.pos); msg(er.message, "erro"); }
  }, true);
  for (const t of ["pointercancel", "blur"]) addEventListener(t, (ev) => { if (t !== "blur" || ev.target === window) larga(); }, true);   // (o blur de um campo também passa aqui)
  addEventListener("keydown", (ev) => { if (ev.key === "Escape" && setaMao) { ev.stopPropagation(); larga(); } }, true);
}
$("vivos").addEventListener("pointerdown", (ev) => { const b = ev.target.closest(".vv-aperta"); if (b && ev.button === 0) { try { b.setPointerCapture(ev.pointerId); } catch (e) { /* ok */ } aperta(b.closest(".vv").dataset.alvo, ev.pointerId); } });
$("vivos").addEventListener("keydown", (ev) => { const b = ev.target.closest(".vv-aperta"); if (!b || (ev.key !== " " && ev.key !== "Enter")) return;
  ev.preventDefault(); ev.stopPropagation(); if (!ev.repeat) aperta(b.closest(".vv").dataset.alvo, "tecla"); });
$("vivos").addEventListener("keyup", (ev) => { if (ev.target.closest(".vv-aperta") && (ev.key === " " || ev.key === "Enter")) ev.preventDefault(); });
const vivoDe = (lin) => ((sim.ultimaRodada && sim.ultimaRodada.vivos) || []).find((v) => v.alvo === lin.dataset.alvo);
$("vivos").addEventListener("input", (ev) => {
  const rg = ev.target.closest("input[type=range]"), lin = rg && rg.closest(".vv"); if (!lin) return;
  const v = vivoDe(lin); if (v) mostraVivo(lin, v);
  if (v && v.pot) { pecasMao[v.alvo] = { pos: Number(rg.value), t: Date.now() }; giroBruto[v.alvo] = Number(rg.value); pintaPecas(); }   // o desenho acompanha
  mandaVivo(lin.dataset.alvo, Number(rg.value));
});
$("vivos").addEventListener("click", (ev) => {
  const b = ev.target.closest("button"); if (!b) return;
  const lin = b.closest(".vv");
  if (b.classList.contains("vv-chave")) {
    const liga = b.getAttribute("aria-pressed") !== "true"; b.setAttribute("aria-pressed", String(liga));
    const v = vivoDe(lin); if (v) mostraVivo(lin, v);
    pecasMao[lin.dataset.alvo] = { ligada: liga, t: Date.now() }; pintaPecas();
    mandaVivo(lin.dataset.alvo, liga);
  } else if (b.classList.contains("vv-pulso")) {
    b.classList.add("vv-aceso"); setTimeout(() => b.classList.remove("vv-aceso"), 300);
    mandaVivo(lin.dataset.alvo, true);
  } else if (b.classList.contains("vv-gravar")) {
    gravaDaqui();
  } else if (b.classList.contains("vv-continuar")) {
    controlaSim("continuar");
  } else if (b.classList.contains("vv-virar")) {
    viraRodada();
  } else if (b.classList.contains("vv-repetir")) {
    const j = vivosUi.ultimo; if (j && j.arquivo) iniciaSim({ vivos_de: j.arquivo });
  } else if (b.classList.contains("vv-fecha")) {
    vivosUi.fechado = vivosUi.ultimo && vivosUi.ultimo.inicio; $("vivos").hidden = true;
  }
});
$("vivos").addEventListener("change", async (ev) => {     // a velocidade no meio da rodada: vale já, e para as próximas (o ⚙)
  const s = ev.target.closest(".vv-vel"); if (!s) return;
  sim.par.velocidade = s.value; try { localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); } catch (e) { /* ok */ }
  try { await api("editor/ritmo", { velocidade: s.value || null }); } catch (e) { msg(e.message, "erro"); }
});
// ---------------------------------------------------------------- da bancada para o artigo (F5b; Marcelo, 19/12/2026: "o scope já
// salva prints… para um resultado de artigo"). A bancada é para explorar; a figura sai de algo gravado e reproduzível:
// "Gravar daqui" grava os próximos N s simulados em resolução cheia numa pasta de rodada à parte (o Comparar, o Figuras e o
// resumo a leem como uma rodada); "Virar rodada" põe as posições de agora dos controles no circuito (Ctrl+Z desfaz), para a
// bancada e roda de t = 0 até o fim pedido: o resultado se refaz só com o .ipes
async function gravaDaqui() {
  const j = sim.ultimaRodada; if (!j || !j.bancada || j.gravando) return;
  const I = intervaloAmostra(); let conf = null;
  const r = await modal({ titulo: escT(tr("simu.trecho_titulo")), texto: escT(tr("simu.trecho_texto")), ok: escT(tr("simu.trecho_ok")),
    campos: [{ nome: "segundos", rotulo: escT(tr("simu.trecho_segundos")), valor: escT(numCampo(10 * (j.tfim || I * 100))) }],
    monta: (fundo) => { conf = campoNumero(fundo.querySelector('input[name="segundos"]'), { un: "s", positivo: true,
      extra: (s) => tr("simu.trecho_amostras", { n: milhar(Math.floor(s / I + 1e-9) + 1) }) }); conf(); },
    valida: () => !conf || conf(true) });
  if (!r) return;
  try {
    const g = await api("editor/gravar_daqui", { segundos: lerNumero(r.segundos) });
    sim.avisoAte = Date.now() + 4000; msg(tr("simu.trecho_comecou", { n: g.trecho, s: duracao(g.segundos) }));
  } catch (e) { sim.avisoAte = Date.now() + 8000; msg(e.message, "erro"); }
}
// cada trecho gravado: uma linha no histórico e, na mensagem, o link para abrir no Scope (uma vez por trecho)
function avisaTrechos(j) {
  const ts = j.trechos || []; if (!ts.length) return;
  const vistos = sim.trechosVistos && sim.trechosVistos.inicio === j.inicio ? sim.trechosVistos : (sim.trechosVistos = { inicio: j.inicio, n: 0 });
  for (const t of ts.slice(vistos.n)) {
    const p = { n: t.n, dur: duracao(t.t1 - t.t0), t0: duracao(t.t0) }, chave = t.completo ? "simu.trecho_gravado" : "simu.trecho_parado";
    anota(tr(chave, p), "ok"); sim.avisoAte = Date.now() + 8000;
    $("msg").innerHTML = `${escT(tr(chave, p))} · <a href="${urlScope(t.arq, false)}" target="_blank">${escT(tr("simu.nova_aba"))}</a>`; $("msg").className = "ok";
  }
  vistos.n = ts.length;
}
async function viraRodada() {
  const j = sim.ultimaRodada; if (!j || !j.bancada) return;
  const pos = (j.vivos || []).filter((v) => v.tipo !== "pulso" && v.tipo !== "aperta"), I = intervaloAmostra(); let conf = null;
  const tfim0 = Number(dados && dados.simulacao && dados.simulacao.tfim) > 0 ? Number(dados.simulacao.tfim) : 10 * (j.tfim || I * 100);
  const lista = pos.length ? `<ul class="m-virar">${pos.map((v) => `<li>${htmlMat(v.alvo)} = ${escT(si(v.valor, v.unidade || ""))}</li>`).join("")}</ul>`
    : `<p class="sutil">${escT(tr("simu.virar_sem_controles"))}</p>`;
  const r = await modal({ titulo: escT(tr("simu.virar_titulo")), ok: escT(tr("simu.virar_ok")),
    html: `<p>${escT(tr(pos.length ? "simu.virar_texto" : "simu.virar_texto_sem"))}</p>${lista}`,
    campos: [{ nome: "tfim", rotulo: escT(tr("simu.virar_tfim")), valor: escT(numCampo(tfim0)) }],
    monta: (fundo) => { conf = campoNumero(fundo.querySelector('input[name="tfim"]'), { un: "s", positivo: true,
      extra: (s) => tr("simu.amostras_n", { n: milhar(amostrasDe(s, I)) }) }); conf(); },
    valida: () => !conf || conf(true) });
  if (!r) return;
  const tfim = lerNumero(r.tfim);
  msg(tr("simu.virar_parando"));
  let v;
  try { v = await api("editor/virar_rodada", {}); }
  catch (e) { msg(e.message, "erro"); return; }
  if (v.rodada) acompanha(v.rodada);                     // a bancada parada (antes da linha do que mudou, como aconteceu)
  if (v.posicoes && v.posicoes.length) { novoEstado(v); anota(tr("simu.virar_feito", { lista: v.posicoes.map((q) => `${q.alvo} = ${si(q.valor, "")}`).join(", ") }), "ok"); }
  await iniciaSim({ bancada: "0", tfim: String(tfim), amostras: String(amostrasDe(tfim, I)) });
}
// guardar a rodada (Marcelo, 22/10: "caso queira comparar ou salvar um resultado"): a pasta dela ganha .guardada e a ⚙ abre
// com o nome da próxima (rodada_teste → rodada_teste_2), para a próxima não cair por cima desta
async function guardaRodada(j) {
  if (!j) return;
  try { await api("editor/rodada/guardar", { arq: j.arquivo }); } catch (e) { msg(tr("simu.nao_guardou", { erro: e.message }), "erro"); return; }
  $("bt-guardar").classList.add("ativo"); $("bt-guardar").title = tr("simu.t_guardada", { nome: j.nome });
  msg(tr("simu.guardada", { nome: j.nome }), "ok");
  await parametrosSim("sim", { nome: proximoNome(j.nome), aviso: tr("simu.guardada_aviso", { nome: j.nome }) });
}
async function variaveisGlobais() { if (await garanteEdicao()) return parametrosSim("vars"); }
const NOME_VAR = /^\$[A-Za-z_][A-Za-z0-9_]{0,39}$/;
function usosGlobal(v) {                               // "U.1.uMAX" de cada parâmetro ligado à variável, em todas as folhas
  const u = [];
  for (const [fid, f] of Object.entries(dados.folhas)) for (const e of f.elementos) for (const [k, x] of Object.entries(e.par))
    if (k.endsWith("_var") && x === v) u.push(`${fid === "0" ? "" : (f.nome || "SM") + " › "}${e.nome}.${k.slice(0, -4)}`);
  return u;
}
async function mudaGlobal(corpo, ok) {                 // nova / apaga / liga / desliga (o servidor escreve no arquivo e o Gecko reabre)
  msg(tr("simu.aplicando"));
  try { const j = await api("editor/variavel", Object.assign({ descr: ok }, corpo)); novoEstado(j); msg(ok, "ok"); return true; }
  catch (e) { msg(e.message, "erro"); return false; }
}
function listaGlobais(caixa, travada = false) {       // a aba "variáveis globais ($)": a lista, criar, apagar (travada: simulando, só ver e copiar)
  const g = Object.entries(dados.globais || {}).sort(([a], [b]) => a.localeCompare(b, undefined, { sensitivity: "base" }));
  const sem = g.filter(([k]) => !usosGlobal(k).length).map(([k]) => k);
  caixa.innerHTML = `<div class="gv-lista">${g.map(([k, v]) => { const u = usosGlobal(k);
      return `<div class="gv"><span class="gv-nome"><code>${escT(k)}</code><button type="button" class="gv-copia" data-copia="${escT(k)}" title="${escT(tr("simu.t_copiar_var", { k }))}" aria-label="${escT(tr("simu.a_copiar_var", { k }))}"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"><rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M3.5 10.5h-1v-8h8v1"/></svg></button></span><input data-g="${escT(k)}" value="${v}" data-enter="proprio" aria-label="${escT(tr("simu.a_valor_var", { k }))}">
        <small title="${escT(u.join("\n") || tr("simu.nenhum_usa"))}">${escT(u.length ? tr("simu.n_usos", { n: u.length }) : tr("simu.sem_uso"))}</small>
        <button type="button" class="gv-apaga" data-apaga="${escT(k)}" data-usos="${u.length}" title="${escT(u.length ? tr("simu.t_apagar_var_usos", { k, n: u.length }) : tr("simu.t_apagar_var", { k }))}">×</button></div>`; }).join("")
      || `<div class="t">${escT(tr("simu.sem_vars"))}</div>`}</div>
    <div class="gv nova"><input id="gv-nome" placeholder="${escT(tr("simu.ph_var_nome"))}" data-enter="proprio" autocomplete="off" aria-label="${escT(tr("simu.a_var_nome"))}">
      <input id="gv-valor" placeholder="${escT(tr("simu.ph_var_valor"))}" data-enter="proprio" aria-label="${escT(tr("simu.a_var_valor"))}"><button type="button" id="gv-cria">${escT(tr("simu.criar"))}</button></div>
    ${sem.length ? `<button type="button" id="gv-limpa" class="gv-limpa" title="${escT(sem.join(", "))}">${escT(tr("simu.limpa_vars", { n: sem.length }))}</button>` : ""}`;
  const relista = () => listaGlobais(caixa, travada);
  if (travada) caixa.querySelectorAll("input, button:not([data-copia])").forEach((x) => { x.disabled = true; });
  caixa.querySelectorAll("input[data-g]").forEach((i) => {
    campoNumero(i, { apos: i.parentElement.lastElementChild });   // o valor com prefixo (50m, 20k): o que foi entendido embaixo (no fim da linha: o "N usos" continua o 1º small)
    const vale = async () => { const k = i.dataset.g, txt = i.value.trim(), v = lerNumero(txt); if (txt === "" || v === dados.globais[k]) return;
      if (!i._confere(true)) { msg(tr("simu.valor_numero", { k }), "erro"); return; }
      await pede("SETG", [k, v], `${k} = ${textoLido(v)[0]}`); };
    i.onchange = vale; i.onkeydown = (ev) => { if (ev.key === "Enter") { ev.preventDefault(); i.blur(); } };
  });
  // copiar o nome (Marcelo, 19/10): um clique e é só colar no parâmetro do componente; sem a área de transferência do
  // navegador (fora de localhost/https), o jeito antigo (selecionar e copiar)
  caixa.querySelectorAll("[data-copia]").forEach((b) => b.onclick = async () => {
    const k = b.dataset.copia; let ok = false;
    try { await navigator.clipboard.writeText(k); ok = true; }
    catch (e) { const ta = document.createElement("textarea"); ta.value = k; document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand("copy"); } catch (e2) { ok = false; } ta.remove(); }
    b.classList.toggle("copiado", ok); setTimeout(() => b.classList.remove("copiado"), 1200);
    msg(tr(ok ? "simu.var_copiada" : "simu.var_nao_copiou", { k }), ok ? "ok" : "erro");
  });
  caixa.querySelectorAll("[data-apaga]").forEach((b) => b.onclick = async () => {
    const k = b.dataset.apaga, n = +b.dataset.usos;
    if (n && !b.classList.contains("confirma")) { b.classList.add("confirma"); b.textContent = tr("simu.apagar_q"); b.title = tr("simu.t_apagar_var_conf", { n, k, v: dados.globais[k] }); return; }
    if (await mudaGlobal({ acao: "apaga", nome: k }, n ? tr("simu.d_var_apagada_usos", { k, n, v: dados.globais[k] }) : tr("simu.d_var_apagada", { k }))) relista();
  });
  const cria = async () => {
    let k = caixa.querySelector("#gv-nome").value.trim(); const v = lerNumero(caixa.querySelector("#gv-valor").value);
    if (k && !k.startsWith("$")) k = "$" + k;
    if (!NOME_VAR.test(k)) { msg(tr("simu.nome_var_erro"), "erro"); caixa.querySelector("#gv-nome").focus(); return; }
    if (!confValor(true)) { msg(tr("simu.valor_numero", { k }), "erro"); caixa.querySelector("#gv-valor").focus(); return; }
    if (await mudaGlobal({ acao: "nova", nome: k, valor: v }, tr("simu.d_var_criada", { k, v: textoLido(v)[0] }))) { relista(); caixa.querySelector("#gv-nome").focus(); }
  };
  const confValor = campoNumero(caixa.querySelector("#gv-valor"), { apos: caixa.querySelector("#gv-cria") });
  caixa.querySelector("#gv-cria").onclick = cria;
  caixa.querySelector("#gv-nome").onkeydown = (ev) => { if (ev.key === "Enter") { ev.preventDefault(); caixa.querySelector("#gv-valor").focus(); } };
  caixa.querySelector("#gv-valor").onkeydown = (ev) => { if (ev.key === "Enter") { ev.preventDefault(); cria(); } };
  const lp = caixa.querySelector("#gv-limpa");
  if (lp) lp.onclick = async () => { if (await mudaGlobal({ acao: "apaga", nomes: sem }, tr("simu.d_vars_limpas", { n: sem.length }))) relista(); };
}
addEventListener("keydown", (ev) => {      // atalhos que o navegador não usa: Ctrl+Enter inicia; Espaço pausa e continua
  if (document.querySelector(".modal-fundo") || (ev.target.closest && ev.target.closest("input, select, textarea, [contenteditable], #ctl-editor"))) return;
  if (ev.key === " " && ev.target.closest && ev.target.closest("#vivos button")) return;   // o espaço num botão do cartão é dele (não pausa)
  if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); iniciaSim(); }
  else if (((ev.key === "s" || ev.key === "S") || (ev.key === "z" || ev.key === "Z") && ed.ligado) && (ev.ctrlKey || ev.metaKey) && !ev.shiftKey && simulando()) { ev.preventDefault(); avisaTrava(); }
  else if ((ev.key === "s" || ev.key === "S") && (ev.ctrlKey || ev.metaKey) && !ev.shiftKey) { ev.preventDefault(); if (ed.ligado) salvar(); }
  else if ((ev.key === "z" || ev.key === "Z") && (ev.ctrlKey || ev.metaKey) && !ev.shiftKey && ed.ligado) { ev.preventDefault(); desfazer(); }
  else if (ev.key === " " && (sim.estado === "rodando" || sim.estado === "pausada")) {
    ev.preventDefault(); controlaSim(sim.estado === "rodando" ? "pausar" : "continuar"); }
});

// ---------------------------------------------------------------- símbolos da paleta (mini SVG; os outros, caixa com a sigla)
const IC = {
  R: '<path d="M1 9h7"/><rect x="8" y="5" width="14" height="8" rx="1"/><path d="M22 9h7"/>',
  L: '<path d="M1 9h5"/><path d="M6 9a3 3 0 0 1 6 0a3 3 0 0 1 6 0a3 3 0 0 1 6 0"/><path d="M24 9h5"/>',
  C: '<path d="M1 9h12M17 9h12M13 3v12M17 3v12"/>',
  U: '<path d="M1 9h8M21 9h8"/><circle cx="15" cy="9" r="6"/><path d="M11 9q2-4 4 0t4 0"/>',
  I: '<path d="M1 9h8M21 9h8"/><circle cx="15" cy="9" r="6"/><path d="M12 9h6M16 7l2 2-2 2"/>',
  S: '<path d="M1 12h8M21 12h8"/><circle cx="9" cy="12" r="1.3"/><circle cx="21" cy="12" r="1.3"/><path d="M9 12l11-7"/>',
  D: '<path d="M1 9h10M19 9h10"/><path d="M11 4v10l8-5z"/><path d="M19 4v10"/>',
  THYR: '<path d="M1 9h10M19 9h10"/><path d="M11 4v10l8-5z"/><path d="M19 4v10M19 12l4 5"/>',
  IGBT: '<path d="M1 9h8M9 4v10M12 3v12M12 6l6-4M12 12l6 4M18 16l-2 0M18 2v-1M18 16v1"/><path d="M15 15l3 1-1-3"/>',
  MOSFET: '<path d="M1 9h8M9 4v10M12 3v3M12 8v2M12 12v3M12 4h6M12 14h6M12 9h6M18 9v5"/>',
  BJT: '<path d="M1 9h8M9 3v12M9 7l8-5M9 11l8 5"/><path d="M14 13l3 3-4 0"/>',
  "OP-AMP": '<path d="M8 2v14l14-7z"/><path d="M2 6h6M2 12h6M22 9h6"/>',
  Trans: '<path d="M4 3a3 3 0 0 1 0 6a3 3 0 0 1 0 6M14 3v12M16 3v12M26 3a3 3 0 0 0 0 6a3 3 0 0 0 0 6"/>',
  Lc: '<path d="M1 9h5"/><path d="M6 9a3 3 0 0 1 6 0a3 3 0 0 1 6 0a3 3 0 0 1 6 0"/><path d="M24 9h5M8 14h14"/>',
  K: '<path d="M2 6a3 3 0 0 1 6 0a3 3 0 0 1 6 0M16 12a3 3 0 0 1 6 0a3 3 0 0 1 6 0M14 9h2"/>',
  VOLT: '<circle cx="15" cy="9" r="7"/><text x="15" y="12.5" text-anchor="middle" font-size="9" fill="currentColor" stroke="none" font-weight="700">V</text>',
  AMP: '<circle cx="15" cy="9" r="7"/><text x="15" y="12.5" text-anchor="middle" font-size="9" fill="currentColor" stroke="none" font-weight="700">A</text>',
  SCOPE: '<rect x="4" y="2" width="22" height="14" rx="2"/><path d="M6 11l4-5 4 7 4-6 4 4"/>',
  SUBCIRCUIT: '<rect x="6" y="3" width="18" height="12" rx="2"/><path d="M2 7h4M2 11h4M24 7h4M24 11h4"/>',
  SIGNAL: '<rect x="4" y="3" width="22" height="12" rx="2"/><path d="M7 9q2-5 4 0t4 0t4 0t4 0"/>',
};
const IC_PECA = {
  CHAVE: '<path d="M1 12h8M21 12h8"/><circle cx="9.5" cy="12" r="1.5"/><circle cx="20.5" cy="12" r="1.5"/><path d="M10.7 11.2l8.6-6"/>',
  BOTAO: '<path d="M1 12h8M21 12h8"/><circle cx="9.5" cy="12" r="1.5"/><circle cx="20.5" cy="12" r="1.5"/><path d="M8 7.5h14M15 7.5v-4M12 3h6"/>',
  POT: '<path d="M1 13h5M24 13h5M15 1v4"/><path d="M12 5h6l-3 4.4z" fill="currentColor"/><rect x="6" y="10.4" width="18" height="5.2" rx="1"/>',
  LED: '<path d="M1 10h9M18 10h11"/><path d="M10 5v10l8-5z" fill="currentColor"/><path d="M18 5v10M19.5 5l3-3M22.5 7l3-3"/>',
};
function icone(it) {
  // a cor própria (SM roxo, controle verde) vai em --ic e o desenho usa currentColor: segue o tema e fica branca no item selecionado
  if (it.lib) return `<svg viewBox="0 0 30 18" fill="none" stroke="currentColor" style="--ic:${COR.sub}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">${IC.SUBCIRCUIT}<circle cx="15" cy="9" r="1.6" fill="currentColor"/></svg>`;
  if (IC_PECA[it.ci]) return `<svg viewBox="0 0 30 18" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">${IC_PECA[it.ci]}</svg>`;
  if (it.ci) return `<svg viewBox="0 0 30 18" fill="none" stroke="currentColor" style="--ic:${COR.sub}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="2" width="12" height="14" rx="1.5"/><path d="M13.5 2a1.5 1.5 0 0 0 3 0M5 5h4M5 9h4M5 13h4M21 5h4M21 9h4M21 13h4"/></svg>`;
  if (it.id === "TAG") return `<svg viewBox="0 0 30 18" fill="none" stroke="currentColor" style="--ic:${COR.ct}" stroke-width="1.4" stroke-linejoin="round"><path d="M1 9h4"/><path d="M5 3.5h15.5L27 9l-6.5 5.5H5z"/><circle cx="20.5" cy="9" r="1.5" fill="currentColor"/></svg>`;
  if (IC[it.id]) return `<svg viewBox="0 0 30 18" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">${IC[it.id]}</svg>`;
  const s = SIMBOLO[it.id] || (it.id || "?").replace(/[^A-Za-z0-9]/g, "").slice(0, 4);   // o mesmo símbolo da folha
  const ic = it.dom === "CONTROL" ? ` style="--ic:${COR.ct}"` : "";
  return `<svg viewBox="0 0 30 18" fill="none" stroke="currentColor"${ic} stroke-width="1.3"><rect x="3" y="2" width="24" height="14" rx="3"/>` +
    `<text x="15" y="12.5" text-anchor="middle" font-size="${s.length > 5 ? 5.2 : s.length > 3 ? 6.5 : 8.5}" fill="currentColor" stroke="none" font-weight="700">${s}</text></svg>`;
}

// ---------------------------------------------------------------- carregar
// o cadeado fechado mostra o circuito sem abri-lo no editor (Marcelo, 21/11: o exemplo na tela e o painel do controle
// vazio, "nenhum circuito aberto"): se o editor tem outro circuito aberto, ou nenhum, o controle que o painel mostraria
// não é o do circuito à vista — o painel fica coberto, com o botão que abre a edição
async function confereControleDoCircuito() {
  const arq = $("sel-modelo").value; let e = null;
  if (!VISTA_CODIGO && !ed.ligado && arq && arq !== NOVO) {
    try { e = await api("editor/aberto"); } catch (er) { /* sem resposta: fica como estava */ return; }
  }
  // a resposta chega depois: se nesse meio a edição abriu (a carga da página abre o cadeado logo em seguida) ou o circuito
  // à vista mudou, ela não vale mais
  document.body.classList.toggle("ctl-de-outro", !!e && !ed.ligado && $("sel-modelo").value === arq && (!!e.fechado || e.aberto !== arq));
}
// o circuito à vista com o cadeado fechado: o do editor, quando ele tem este mesmo aberto (com o que ainda não foi salvo:
// Marcelo, 16/12, o 555 posto e não salvo sumia ao travar, porque a página lia o arquivo); senão, o arquivo
async function leCircuito(arq) {
  try { const e = await api("editor/aberto");
    if (e && !e.fechado && e.aberto === arq) { const j = await api("editor/estado");
      // (o mesmo circuito ainda: outra janela pode ter aberto outro entre as duas perguntas)
      if (j && j.editor && j.folhas && j.arq === arq) { delete j.editor; j.do_editor = true; return j; } }   // (dados.editor continua querendo dizer "editando"; do_editor: é o circuito do editor)
  } catch (er) { /* sem o editor: o arquivo */ }
  return api("circuito?arq=" + encodeURIComponent(arq));
}
// o circuito à vista, na URL e neste navegador: recarregar a página volta nele (abrir pela lista com o cadeado aberto não
// escrevia, e recarregar no meio da simulação mostrava o circuito de antes, com o cartão deste)
let exemploSozinho = null;                       // o exemplo que a página abriu por não haver outro: não foi escolha de ninguém, e não é lembrado
function lembraModelo(arq) {
  const q = new URLSearchParams(location.search), sozinho = arq === exemploSozinho;
  if (!sozinho) try { localStorage.setItem("maisim-simu-modelo", arq); } catch (e) { /* ok */ }
  if (sozinho) q.delete("modelo"); else q.set("modelo", arq);   // (o endereço de um arquivo que sumiu também não fica)
  history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
}
async function carrega(arq) {
  $("erro").textContent = ""; $("svg").innerHTML = ""; $("info").textContent = tr("simu.lendo_modelo");
  let j; try { j = await leCircuito(arq); }   // leitura: repete uma vez se a conexão cair
  catch (e) { $("erro").textContent = e.message || tr("simu.erro_ler_modelo"); $("info").textContent = ""; return; }
  if (dados && dados.arq !== arq) esqueceVivos();         // (o "repetir os movimentos" era do outro)
  dados = j; folhaAtual = "0"; desenha(); ajusta();
  lembraModelo(arq);
  confereControleDoCircuito();
}
$("bt-ajustar").onclick = ajusta;
// o que se vê: um botão por camada e o olho, que mostra tudo (se algo está escondido) ou esconde tudo
const CAMADAS = [["bt-controle", "controle"], ["bt-rotulos", "rotulos"], ["bt-corrente", "corrente"], ["bt-medicoes", "medicoes"]];
function estadoVer() {
  for (const [id, k] of CAMADAS) $(id).classList.toggle("ativo", mostrar[k]);
  const n = CAMADAS.filter(([, k]) => mostrar[k]).length, o = $("bt-tudo");
  o.classList.toggle("ativo", n === CAMADAS.length); o.classList.toggle("fechado", n === 0); o.classList.toggle("misto", n > 0 && n < CAMADAS.length);
  o.title = tr(n === CAMADAS.length ? "simu.t_esconder_tudo" : "simu.t_mostrar_tudo");
}
for (const [id, k] of CAMADAS) $(id).onclick = () => { mostrar[k] = !mostrar[k]; estadoVer(); desenha(); };
$("bt-tudo").onclick = () => { const todas = CAMADAS.every(([, k]) => mostrar[k]); for (const [, k] of CAMADAS) mostrar[k] = !todas; estadoVer(); desenha(); };
estadoVer();
// o cabeçalho quebra em linhas quando não cabe (os grupos inteiros): a tela embaixo acompanha a altura dele
let cabAtual = 0;
new ResizeObserver(() => { const h = document.querySelector("header").offsetHeight; if (h === cabAtual) return;
  cabAtual = h; document.documentElement.style.setProperty("--cab", `${h}px`);
  if (dados) requestAnimationFrame(reajustaAspecto);    // o desenho muda de altura: a proporção (e o clique → grade) acompanha
}).observe(document.querySelector("header"));
const NOVO = "__novo__";
let listaModelos = [];                           // a última lista do servidor: {arq, nome, grupo, apagavel, pasta}, já em grupos
let foraDaLista = null;                          // o circuito aberto no servidor que a lista não traz (numa subpasta, aberto pela API)
function preencheModelos(lst, valor) {          // grupos: o circuito novo (se houver) e os do servidor, na ordem dele
  if (lst) listaModelos = foraDaLista && !lst.some((o) => o.arq === foraDaLista.arq) ? [...lst, foraDaLista] : lst;
  const grupos = [...new Set(listaModelos.map((o) => o.grupo))];
  $("sel-modelo").innerHTML = (ed.novo ? `<optgroup label="${escT(tr("simu.grupo_novo"))}"><option value="${NOVO}">${tr("simu.op_novo", { nome: ed.novo })}</option></optgroup>` : "") +
    grupos.map((g) => `<optgroup label="${escT(g)}">${listaModelos.filter((o) => o.grupo === g).map((o) => `<option value="${escT(o.arq)}">${escT(o.nome)}</option>`).join("")}</optgroup>`).join("");
  if (valor) $("sel-modelo").value = valor;
  mostraModelo();
}
// o modelo aberto, num botão: clicar abre a lista com busca. O <select> escondido guarda a escolha.
function mostraModelo() {
  const o = $("sel-modelo").selectedOptions[0];
  $("bt-modelo").querySelector("span").textContent = o ? o.textContent : tr("simu.nenhum_aberto");
}
// a nuvem (online): a marca ao lado de cada circuito seu na lista do Abrir (o servidor manda "nuvem" só quando ela está ligada)
function marcaNuvem(m) {
  const x = { ok: ["✓", () => tr("simu.nuvem_ok")], enviando: ["↑", () => tr("simu.nuvem_enviando")],
              pendente: ["•", () => tr("simu.nuvem_pendente")], espaco: ["!", () => tr("simu.nuvem_espaco")], limite: ["!", () => tr("simu.nuvem_limite")],
              erro: ["!", () => tr("simu.nuvem_erro")], aberto: ["↓", () => tr("simu.nuvem_aberto")] }[m];
  if (!x) return "";
  const t = escT(x[1]());
  return ` <span class="nuvem nuvem-${escT(m)}" title="${t}" aria-label="${t}">${x[0]}</span>`;
}

async function abrirModelo() {
  let lst; try { lst = await api("modelos"); } catch (e) { msg(tr("simu.nao_listou", { erro: e.message }), "erro"); return; }
  const itens = (ed.novo ? [{ v: NOVO, t: tr("simu.op_novo", { nome: ed.novo }), g: tr("simu.grupo_novo") }] : []).concat(
    lst.map((o) => ({ v: o.arq, t: o.compartilhado ? tr("simu.comp_de", { nome: o.nome, dono: o.compartilhado.dono }) : o.nome, apagavel: o.apagavel, g: o.grupo,
      bib: o.pasta === "subcircuitos", nuvem: o.nuvem, comp: o.compartilhado })));
  const atual = $("sel-modelo").value;
  const fundo = document.createElement("div"); fundo.className = "modal-fundo";
  fundo.innerHTML = `<div class="modal largo abrir" role="dialog" aria-modal="true"><h3>${escT(tr("simu.m_abrir"))}</h3>
    <p>${tr("simu.m_abrir_t_html")}</p>
    <input class="busca-abrir" placeholder="${escT(tr("simu.ph_busca_circuito"))}" autocomplete="off"><div class="lista-abrir"></div>
    <div class="modal-botoes"><button class="m-cancela">${escT(tr("simu.cancelar"))}</button></div></div>`;
  document.body.appendChild(fundo);
  const inp = fundo.querySelector(".busca-abrir"), caixa = fundo.querySelector(".lista-abrir");
  let vis = [], i = 0;
  const desenhaLista = () => {
    const q = inp.value.trim();
    vis = q ? itens.map((o) => [Math.max(pontua(q, o.t), pontua(q, o.t.split("/").pop())), o]).filter(([p]) => p >= 0).sort((a, b) => b[0] - a[0]).map(([, o]) => o) : itens;
    i = Math.max(0, Math.min(i, vis.length - 1));
    let g = null;
    caixa.innerHTML = vis.map((o, k) => (!q && o.g !== g ? `<div class="grupo">${escT((g = o.g))}</div>` : "") +
      `<div class="op${k === i ? " atual" : ""}${o.v === atual ? " aberto" : ""}" data-k="${k}">${escT(o.t)}${marcaNuvem(o.nuvem)}${o.so_la ? ` <small>${escT(tr("simu.comp_so_la"))}</small>` : ""}${o.v === atual ? ` <small>${escT(tr("simu.aberto_marca"))}</small>` : ""}` +
      (o.apagavel ? `<button class="apaga-arq" data-k="${k}" title="${escT(tr("simu.t_apagar_arq"))}">🗑</button>` : "") + `</div>`).join("") ||
      `<div class="vazio">${escT(tr("simu.nada_com", { q }))}</div>`;
    const a = caixa.querySelector(".op.atual"); if (a) a.scrollIntoView({ block: "nearest" });
  };
  const fecha = (o) => {
    fundo.remove(); removeEventListener("keydown", tecla, true);
    if (o && o.comp) { abreCompartilhado(o.comp.id); return; }   // compartilhado: a versão nova desce antes de abrir
    if (o && o.v !== atual) { $("sel-modelo").value = o.v; mostraModelo(); $("sel-modelo").dispatchEvent(new Event("change")); }
  };
  const tecla = (e) => {
    if (e.key === "Escape") { e.preventDefault(); fecha(null); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); i += e.key === "ArrowDown" ? 1 : -1; desenhaLista(); }
    else if (e.key === "Enter") { e.preventDefault(); fecha(vis[i]); }
    e.stopPropagation();
  };
  addEventListener("keydown", tecla, true);
  inp.addEventListener("input", () => { i = 0; desenhaLista(); });
  caixa.addEventListener("click", async (e) => {
    const ap = e.target.closest(".apaga-arq");
    if (ap) {                                          // apagar: confirma num modal por cima e vai para a .lixeira
      e.stopPropagation(); const o = vis[+ap.dataset.k];
      removeEventListener("keydown", tecla, true);
      // na nuvem também? (desktop, a conta conectada e o circuito já sincronizado: a resposta vem sem rede)
      let naNuvem = null, daNuvem = false;                 // naNuvem: o id na nuvem (o pedido apaga por ele, não pelo nome)
      try { const t = await fetch(`conta/nuvem/tem?arq=${encodeURIComponent(o.v)}`).then((r) => r.json()); naNuvem = t.tem ? t.id : null; } catch (er) { /* sem a conta */ }
      const sim = await modal({ titulo: escT(tr("simu.m_apagar_arq")), texto: tr("simu.m_apagar_arq_html", { nome: o.t }), ok: escT(tr("simu.apagar")), perigo: true,
        html: naNuvem ? `<label class="m-check"><input type="checkbox" id="ap-nuvem"> ${escT(tr("simu.apagar_da_nuvem"))}</label>` : "",
        monta: (f) => { const c = f.querySelector("#ap-nuvem"); if (c) c.onchange = () => { daNuvem = c.checked; }; } });
      addEventListener("keydown", tecla, true);
      if (!sim) return;
      try { const j = await api("editor/apagar_arquivo", { arq: o.v, da_nuvem: daNuvem && naNuvem ? naNuvem : false }); itens.splice(itens.indexOf(o), 1); desenhaLista();
        msg(tr("simu.arq_apagado", { arq: j.apagado, lixeira: j.lixeira }) + (j.nuvem ? " · " + tr(j.nuvem === "apagado" ? "simu.nuvem_apagado" : "simu.nuvem_nao_apagou", { erro: j.nuvem }) : ""),
          j.nuvem && j.nuvem !== "apagado" ? "erro" : "ok"); if (o.bib) carregaBiblioteca(); recarregaModelos($("sel-modelo").value); }
      catch (er) { msg(er.message, "erro"); }
      return;
    }
    const d = e.target.closest(".op"); if (d) fecha(vis[+d.dataset.k]);
  });
  fundo.querySelector(".m-cancela").onclick = () => fecha(null);
  fundo.addEventListener("mousedown", (e) => { if (e.target === fundo) fecha(null); });
  i = Math.max(0, itens.findIndex((o) => o.v === atual)); desenhaLista(); setTimeout(() => inp.focus(), 0);
  // os compartilhados que ainda não desceram (da nuvem: chegam depois, sem atrasar a lista)
  apiComp("").then((j) => {
    if (!fundo.isConnected || !j.disponivel) return;
    const grupo = tr("simu.grupo_compartilhados"), tem = new Set(itens.filter((o) => o.comp).map((o) => o.comp.id));
    const novos = j.circuitos.filter((c) => !c.arq && !tem.has(c.id)).map((c) => ({ v: `comp:${c.id}`, t: tr("simu.comp_de", { nome: `${c.nome}.ipes`, dono: c.dono }), g: grupo, comp: { id: c.id }, so_la: true }));
    if (!novos.length) return;
    const k = itens.findIndex((o) => o.comp), pos = k < 0 ? itens.length : k;
    itens.splice(pos, 0, ...novos);
    if (!inp.value.trim() && pos <= i) i += novos.length;   // a linha marcada continua a mesma
    desenhaLista();
  }).catch(() => { /* sem a conta ou sem rede: só os que já estão aqui */ });
}
$("bt-modelo").onclick = abrirModelo;
$("bt-salvar").onclick = () => salvar();
async function recarregaModelos(valor) { preencheModelos(await api("modelos"), valor); }
$("sel-modelo").onchange = async (e) => {
  if (e.target.value === NOVO) return;
  if (ed.novo && !(await confirma(escT(tr("simu.novo_nao_salvo")), tr("simu.abrir_descarta_html", { nome: ed.novo }), escT(tr("simu.descartar")), true))) {
    e.target.value = NOVO; mostraModelo(); return; }
  ed.novo = null; exemploSozinho = null; await recarregaModelos(e.target.value);
  ed.ligado ? liga(true) : carrega(e.target.value);
};
(async () => {
  if (VISTA_JANELA) {                                    // só a janela (a conta ou as contas da IA), sem abrir circuito nenhum
    if (document.readyState === "loading") await new Promise((ok) => document.addEventListener("DOMContentLoaded", ok, { once: true }));   // o conta.js e o claude.js vêm depois deste
    if (VISTA_JANELA === "conta" && typeof abreJanelaConta === "function") abreJanelaConta();
    else if (VISTA_JANELA === "contas" && typeof abreJanelaClaude === "function") abreJanelaClaude();
    else { avisaFora({ tipo: "fechada" }); return; }
    const m = document.querySelector(".modal-fundo:last-of-type .modal");   // o foco na janela: o Esc e o Tab valem nela
    if (m) { m.tabIndex = -1; m.focus(); }
    avisaFora({ tipo: "pronta" });
    return;
  }
  carregaCIs();                                          // a pinagem dos CIs, com o editor travado ou não
  // "+ Novo circuito" (?novo=1): enquanto o nome é pedido, a folha em branco atrás (não o circuito de antes; cancelando, ele volta)
  if (!VISTA_CODIGO && new URLSearchParams(location.search).has("novo")) { novoDaUrl = true; folhaEmBranco(1); }
  const lst = await api("modelos");
  const sel = $("sel-modelo");
  let srv = {}; try { srv = await api("editor/aberto"); } catch (e) { /* sem saber: o de sempre */ }
  // aberto pela API numa subpasta, ele não vem na lista: entra nela, senão a página mostrava o exemplo no lugar dele
  if (srv.aberto && srv.existe) foraDaLista = { arq: srv.aberto, nome: srv.aberto.split("/").pop(), grupo: tr("simu.grupo_aberto") };
  preencheModelos(lst);
  let quer = new URLSearchParams(location.search).get("modelo");
  const arqs = listaModelos.map((o) => o.arq);
  // a janela do código e o "+ Novo circuito" (?novo=1) partem do que o servidor tem aberto: o novo pergunta uma vez só
  // pelas mudanças não salvas (abrir o último deste navegador, se for outro, perguntaria antes)
  // Um circuito novo sem nome aberto no servidor: o "+ Novo" não abre nada antes (abrir perguntaria): mostra aquele
  const pedeNovo = !VISTA_CODIGO && new URLSearchParams(location.search).has("novo");
  let continua = !VISTA_CODIGO && new URLSearchParams(location.search).has("continua");   // (o celular: o circuito novo sem nome do servidor, como está)
  // com uma simulação andando, a página recarregada (ou sem um arquivo que exista no endereço) mostra o circuito dela, e não o último
  // arquivo deste navegador: um circuito novo, ainda sem nome, sumia da tela no meio do Run. O ?modelo= de uma página recarregada
  // (ou do Voltar) foi quase sempre ela mesma que escreveu (lembraModelo): só o de um endereço aberto agora, um link, é um pedido e vale
  const pedido = arqs.includes(quer) && (performance.getEntriesByType("navigation")[0] || { type: "navigate" }).type === "navigate";
  if (!VISTA_CODIGO && !pedeNovo && !continua && !pedido) try { continua = ["preparando", "rodando", "pausada"].includes((await api("editor/rodada")).estado); } catch (e) { /* o de sempre */ }
  // o cadeado começa aberto (editando), a não ser que tenha sido fechado neste navegador: assim o servidor conhece o circuito
  // (as medidas e atuações do controle) sem precisar lembrar de abrir a edição
  let edita = true; try { edita = VISTA_CODIGO || localStorage.getItem("maisim-simu-travado") !== "1"; } catch (e) { /* ok */ }
  let semNome = null;
  if (VISTA_CODIGO || pedeNovo || continua) {
    try { const e = await api("editor/estado"); if (e && arqs.includes(e.arq)) quer = e.arq; else if ((pedeNovo || continua || srv.novo) && e && !e.fechado && /^\(/.test(e.arq || "")) semNome = e; }
    catch (e) { /* o último deste navegador */ } }
  try { quer = quer || localStorage.getItem("maisim-simu-modelo"); } catch (e) { /* ok */ }
  const fechado = !new URLSearchParams(location.search).get("modelo") && !!srv.fechado;   // fechado no editor e nada pedido no endereço: começa vazio
  // nada pedido nem lembrado que ainda exista (outro navegador, uma janela anônima): o que o servidor tem aberto, salvo ou ainda
  // sem nome. O exemplo, que a página abria aqui, tirava do editor o circuito que estava nele (ou perguntava se o descartava). Com o
  // cadeado fechado a página só mostra, e não tira nada do editor: o novo sem nome, que não é um arquivo, fica para quem edita
  if (!fechado && !semNome && !arqs.includes(quer)) {
    if (arqs.includes(srv.aberto)) quer = srv.aberto;
    else if (srv.novo && edita) try { const e = await api("editor/estado"); if (e && !e.fechado && /^\(/.test(e.arq || "")) semNome = e; } catch (e) { /* o de sempre */ }
  }
  const arq = fechado || semNome ? null : arqs.includes(quer) ? quer : (arqs.find((a) => a.endsWith("exemplo_controle_pwm.ipes")) || arqs[0]);   // a 1ª vez: o buck com PWM
  if (arq && arq !== quer) exemploSozinho = arq;
  if (arq) { sel.value = arq; mostraModelo(); await carrega(arq); }
  else if (fechado) { try { mostraFechado(await api("editor/estado")); } catch (e) { /* ok */ } }
  else if (semNome) {                                   // o que está no servidor, como um circuito novo (sem abrir nada: o novo pergunta)
    ed.novo = srv.gravacao ? nomeDaGravacao(srv.gravacao) : "circuito_sem_nome"; ed.abertoSel = NOVO; dados = Object.assign(semNome, { arq: ed.novo }); folhaAtual = "0";
    if (srv.gravacao && !VISTA_CODIGO) usaSimulacaoDaGravacao(dados, srv.gravacao);   // o de uma gravação, noutro navegador: com o Δt e o tempo final dela, e não os de costume
    preencheModelos(null, NOVO); desenha(); ajusta(); marcaSujo(true);
  }
  if ((arq || fechado || (semNome && !pedeNovo)) && edita && !ed.ligado) await liga(true);
  if (fechado || (semNome && !pedeNovo)) setTimeout(() => dados && ajusta(), 50);   // as colunas da edição abriram e nada foi aberto no editor (é onde a liga ajusta): sem isto, a peça caía fora de onde se clicou
  if (!VISTA_CODIGO && new URLSearchParams(location.search).has("contas")) {   // a IA do trilho, de outra página: as contas abertas
    const q = new URLSearchParams(location.search); q.delete("contas"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
    if (typeof abreJanelaClaude === "function") abreJanelaClaude();
  }
  if (!VISTA_CODIGO && new URLSearchParams(location.search).has("conta")) {    // a nuvem do trilho, de outra página: a conta aberta
    const q = new URLSearchParams(location.search); q.delete("conta"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
    // o Baixar ou o Resolver de um circuito aberto no editor, pedido na janela sobre outra página (?no_editor=nome): é
    // feito daqui (o editor fecha e abre o circuito); a janela diz para clicar de novo
    const noEditor = (new URLSearchParams(location.search).get("no_editor") || "").slice(0, 200);
    if (typeof abreJanelaConta === "function") abreJanelaConta().then(() => {   // (depois de ler a conta: a troca de conta limpa o aviso)
      if (noEditor && conta.janela) { conta.aviso = tr("nuvem.no_editor_de_novo", { nome: noEditor }); conta.desenhado = ""; desenhaJanelaConta(); } }, () => {});
  }
  if (new URLSearchParams(location.search).has("no_editor")) {
    const q = new URLSearchParams(location.search); q.delete("no_editor"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
  }
  if (new URLSearchParams(location.search).has("espera")) {   // o compartilhado aberto pela janela sobre outra página: a versão nova espera
    const q = new URLSearchParams(location.search); q.delete("espera"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
    msg(tr("simu.comp_nova_espera"));
  }
  if (pedeNovo) {                                       // "+ Novo circuito" na página inicial (Marcelo, 22/10)
    const q = new URLSearchParams(location.search), grav = q.get("gravacao"); q.delete("novo"); q.delete("gravacao");
    history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
    try { await (grav ? abreGravacao(grav) : ACOES.novo()); } finally { if (novoDaUrl) { novoDaUrl = false; folhaEmBranco(-1); } }
  }
  if (new URLSearchParams(location.search).has("ia")) {       // o "pedir à IA" da janela das contas aberta sobre outra página
    const q = new URLSearchParams(location.search); q.delete("ia"); history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
    if (typeof ccAbre === "function") { mostraDoca("controle"); ccAbre(true); }
  }
  if (!VISTA_CODIGO && !MOVEL && new URLSearchParams(location.search).has("projeto") && typeof projeto !== "undefined") projeto.abreTela();   // o Controle do trilho, de outra página
  if (VISTA_CODIGO) {                                    // a janela do código: o painel do controle e o aviso de que está aberta
    $("titulo-pagina").textContent = tr("simu.titulo_codigo"); tituloCodigo();
    mostraDoca("controle");
    // o nome da janela: o "ir para lá" do simu acha esta (aberta pelo trilho); se ela for a outra página, ele a traz de volta
    let saiu = false;                                    // fechando, o "escondida" (que vem depois) não a traz de volta
    const ola = () => { if (!saiu) avisa("codigo", { oculto: document.hidden }); };   // escondida, o navegador atrasa o aviso (até 1 por minuto)
    window.name = "maisim-codigo"; addEventListener("pageshow", (e) => { window.name = "maisim-codigo"; if (e.persisted) { saiu = false; ola(); } });
    ola(); setInterval(ola, 3000); document.addEventListener("visibilitychange", ola);
    addEventListener("pagehide", () => { saiu = true; avisa("codigo-fechado"); });   // o nome fica (o "ir para lá" a traz de volta)
  }
})().finally(() => { if (novoDaUrl) { novoDaUrl = false; folhaEmBranco(-1); } });   // (uma falha no caminho não deixa a folha escondida; um Novo aberto à mão no meio fica com a dele)
// o título da janela do código: o circuito a que ela está ligada (sem o cabeçalho, é onde aparece)
function tituloCodigo() { if (VISTA_CODIGO) document.title = tr("simu.titulo_codigo_de", { arq: (($("sel-modelo").value === NOVO ? ed.novo : $("sel-modelo").value) || "").split("/").pop() || tr("simu.sem_circuito") }); }
// o que vem da outra janela
// as janelas à parte (o código, o scope) avisam a cada 3 s e, ao fechar, dizem; cada uma conta por si (duas abertas, fechar
// uma não devolve a coluna). Sem notícia, a janela fechou: 8 s, ou 2,5 min se ela está escondida (o navegador atrasa os avisos
// de uma aba escondida, até 1 por minuto; senão a faixa ia e voltava)
const fora = { codigo: new Map(), scope: new Map() };
function marcaFora(tipo, de, on, oculto) {
  if (VISTA_CODIGO) return;
  const m = fora[tipo], cls = `${tipo}-fora`; clearTimeout(m.get(de));
  if (on) m.set(de, setTimeout(() => marcaFora(tipo, de, false), oculto ? 150000 : 8000)); else m.delete(de);
  const antes = document.body.classList.contains(cls); document.body.classList.toggle(cls, m.size > 0);
  if (antes !== m.size > 0) requestAnimationFrame(() => { if (dados) reajustaAspecto(); });   // a coluna virou faixa (ou voltou): o desenho acompanha
}
// "ir para lá": a janela com aquele nome para a frente (a mesma, sem recarregar); já em outra página, volta para lá. O navegador
// só acha pelo nome as janelas abertas daqui (pelo trilho): uma aberta à parte (outra aba) não; aí, em vez de abrir outra, diz
function irPara(tipo, nome, url, eLa) {
  const w = window.open("", nome); if (!w) return;
  let vazia = true, la = false; try { vazia = w.location.href === "about:blank"; la = !vazia && eLa(w.location); } catch (e) { vazia = false; }
  if (vazia && fora[tipo].size) { w.close(); msg(tr(tipo === "scope" ? "simu.scope_outra_aba" : "simu.codigo_outra_aba"), "ok"); return; }
  if (!la) w.location.href = url;
  w.focus();
}
$("scope-fora-bt").onclick = () => { document.body.classList.add("scope-aqui"); requestAnimationFrame(() => { if (dados) reajustaAspecto(); }); };
$("scope-fora-ir").onclick = () => irPara("scope", "maisim-scope", "/maisim/scope/?janela=1", (l) => l.pathname.startsWith("/maisim/scope"));
async function circuitoMudou(m) {                       // a outra janela mudou o circuito (ou abriu outro): o desenho e o controle acompanham
  try {
    const j = await api("editor/estado"), outro = !!(m.outro && m.arq && m.arq !== ed.abertoSel);   // a mesma janela reabrindo o mesmo: nada a refazer
    if (j.fechado) { mostraFechado(j); return; }                                        // a outra janela fechou o circuito
    if (outro && m.arq !== $("sel-modelo").value && [...$("sel-modelo").options].some((o) => o.value === m.arq)) { $("sel-modelo").value = m.arq; mostraModelo(); }
    if (outro) esqueceVivos();
    if (outro && $("sel-modelo").value === m.arq) lembraModelo(m.arq);
    if (m.arq) ed.abertoSel = m.arq;
    const fol = folhaAtual; dados = j; if (!dados.folhas[fol]) folhaAtual = "0";
    if (m.sujo !== undefined) marcaSujo(m.sujo);
    desenha(); mostraProps(); if (outro) ajusta();
    if (outro && typeof recarregaControle === "function") recarregaControle(); else if (typeof ligacoesMudaram === "function") ligacoesMudaram();
    if (outro) tituloCodigo();
  } catch (e) { /* fica o de antes */ }
}
if (canal) canal.onmessage = async (ev) => {
  const m = ev.data || {}; if (m.de === EU || VISTA_JANELA) return;   // (a janela da conta sobre outra página não tem circuito)
  if (m.tipo === "controle" && typeof sincronizaControle === "function") sincronizaControle();
  else if (m.tipo === "circuito") circuitoMudou(m);
  else if (m.tipo === "rodada") { if (sim.estado !== "rodando" && sim.estado !== "pausada") try { acompanha(await api("editor/rodada")); } catch (e) { /* ok */ } }
  else if (m.tipo === "codigo" || m.tipo === "codigo-fechado") marcaFora("codigo", m.de, m.tipo === "codigo", m.oculto);
  else if (m.tipo === "scope" || m.tipo === "scope-fechado") marcaFora("scope", m.de, m.tipo === "scope" && m.vivo !== false, m.oculto);   // em Comparar, ela não mostra o ao vivo
};
addEventListener("storage", (ev) => {                   // Δt e tempo final mudados na outra janela (o Ts do controle depende deles)
  if (ev.key !== "maisim-simu-sim") return;
  try { Object.assign(sim.par, JSON.parse(ev.newValue || "{}")); } catch (e) { /* ok */ }
  mostraRun(); tituloPlay();                             // o botão Run e o ▶ desta janela também
  if (typeof infoTs === "function" && $("ctl-ts")) { infoTs(); infoAtraso(); }
});
// o idioma mudou (o PT/EN do trilho, nesta janela ou noutra): o que este arquivo escreve na página volta no idioma novo (o HTML
// estático o aplica() já trocou). A linha de mensagens e o histórico ficam como foram escritos
maisimI18n.aoMudar(() => {
  titulosCabecalho(); titulosPaineis(); estadoVer(); textosRede(); mostraRun();
  if (sim.ultimaRodada && !$("vivos").hidden) desenhaVivos(sim.ultimaRodada);   // o cartão (com a rodada parada, ninguém mais o redesenha)
  document.querySelectorAll(".num-lido").forEach((n) => { if (n._campo && n._campo._confere) n._campo._confere(); });   // as notas dos números
  if (typeof marcaColunas === "function") marcaColunas();   // os títulos do ⇔ da IA
  const op = $("sel-modelo").querySelector(`option[value="${NOVO}"]`);   // o circuito novo, na lista escondida e no botão do modelo
  if (op && ed.novo) { op.textContent = tr("simu.op_novo", { nome: ed.novo }); if (op.parentElement) op.parentElement.label = tr("simu.grupo_novo"); }
  mostraModelo();
  if (dados) desenha();                                  // o desenho, a linha de informação, a trilha e a faixa do SM
  if (ed.catalogo) desenhaPaleta();
  refazProps();                                         // o painel da direita (e o histórico), sem atrapalhar quem digita
  if (VISTA_CODIGO) { $("titulo-pagina").textContent = tr("simu.titulo_codigo"); tituloCodigo(); }
});
// o painel da direita no idioma novo, mas sem tirar o que está sendo digitado nele (a troca pode vir de outra janela): com o
// foco num campo do painel (um valor pela metade, a lista de sugestões, a escolha de seção ou painel aberta), espera o foco
// sair dele; com um modal aberto (a seção ou o painel novos), espera o modal fechar
let propsEsperando = false;
function refazProps() {
  if (!ed.ligado || propsEsperando) return;
  const P = $("props"), a = document.activeElement;
  if (document.querySelector(".modal-fundo")) {
    propsEsperando = true; const t = setInterval(() => { if (document.querySelector(".modal-fundo")) return;
      clearInterval(t); propsEsperando = false; refazProps(); }, 400); return; }
  if (!(a && a !== document.body && P.contains(a))) { mostraProps(); return; }
  propsEsperando = true;
  const sai = (ev) => { if (ev.relatedTarget && P.contains(ev.relatedTarget)) return;   // de um campo do painel para outro: espera
    P.removeEventListener("focusout", sai); propsEsperando = false; setTimeout(refazProps, 0); };   // depois do "change" do campo
  P.addEventListener("focusout", sai);
}
// os títulos do cabeçalho que este arquivo escreve (o cadeado, o salvar, o ▶, o guardar): já na carga, no idioma da página
// (o HTML traz o português); depois, a cada troca de idioma
function titulosCabecalho() {
  $("bt-editar").title = tr($("bt-editar").classList.contains("ativo") ? "simu.t_cadeado_aberto" : "simu.t_cadeado_fechado");
  $("bt-salvar").title = tr(ed.sujo ? "simu.t_salvar_sujo" : "simu.t_salvar");
  tituloPlay(); tituloGuardar();
}
titulosCabecalho();

// ---------------------------------------------------------------- o celular (/movel.html)
// A casca do celular (app/public/movel.html) mostra esta página num iframe, ?movel=1: só o que a aba pede (o desenho, o controle
// ou a IA) em tela cheia, ao toque. O painel do componente e a paleta sobem de baixo, uma coisa por vez, e sobem junto com o
// teclado; dois dedos (ou um, arrastando) movem e dão zoom; nada dá foco sozinho: o teclado só sobe quando a pessoa toca num
// campo (Marcelo, 02/11: "lembrar disso sempre"). A casca e esta página conversam por postMessage (a mesma origem): de lá vêm
// os pedidos (rodar, a paleta, a ⚙, salvar…), daqui vão o circuito aberto e o andamento da rodada. É o mesmo editor do PC.
if (MOVEL) (() => {
  const casca = (m) => { try { parent.postMessage(Object.assign({ maisim: "simu" }, m), location.origin); } catch (e) { /* sem casca */ } };
  // o foco: só no campo que a pessoa tocou (o painel, as janelas e a IA chamam .focus() ao abrir; no celular isso sobe o teclado)
  let toqueEm = null, toqueT = 0;
  addEventListener("pointerdown", (ev) => { toqueEm = ev.target; toqueT = Date.now(); }, true);
  const focoOriginal = HTMLElement.prototype.focus;
  HTMLElement.prototype.focus = function (op) {
    const campo = this.matches("input:not([type=checkbox]):not([type=radio]):not([type=button]), textarea, select, [contenteditable=true]");
    const caixa = toqueEm && toqueEm.closest ? toqueEm.closest(".monaco-editor, #ctl-editor, label") : null;   // o editor de código foca a caixa dele
    const tocou = toqueEm && Date.now() - toqueT < 1000 && (this === toqueEm || this.contains(toqueEm) || (toqueEm.contains && toqueEm.contains(this)) || (caixa && caixa.contains(this)));
    if (campo && !tocou) return; return focoOriginal.call(this, op);
  };
  // o teclado: o painel sobe junto (a altura que ele tira da tela)
  if (window.visualViewport) { const vv = visualViewport;
    const ajustaTeclado = () => { const k = Math.max(0, innerHeight - vv.height - vv.offsetTop); document.body.style.setProperty("--teclado", (k > 80 ? k : 0) + "px"); };
    vv.addEventListener("resize", ajustaTeclado); vv.addEventListener("scroll", ajustaTeclado); }
  // o painel do componente: sobe quando há seleção, com a alça (puxar: tela cheia) e o ×; a peça fica à vista acima dele
  const alca = (alvo, fechar) => { if (alvo.querySelector(".mv-alca")) return; const d = document.createElement("div"); d.className = "mv-alca";
    d.innerHTML = '<i></i><button type="button" aria-label="×">×</button>'; d.querySelector("button").onclick = fechar;
    d.querySelector("i").onclick = () => document.body.classList.toggle("mv-cheia"); alvo.prepend(d); };
  const fechaProps = () => { document.body.classList.remove("mv-props", "mv-cheia"); if (ed.sel || ed.fioSel) seleciona(null); };
  const mostraPropsOriginal = mostraProps;
  mostraProps = async function () {
    await mostraPropsOriginal.apply(this, arguments);
    const ha = !!(ed.sel || ed.fioSel || ed.multi.size); document.body.classList.toggle("mv-props", ha);
    casca({ tipo: "painel", on: ha });
    if (!ha) { document.body.classList.remove("mv-cheia"); return; }
    document.body.classList.remove("mv-paleta"); alca($("props"), fechaProps); $("props").scrollTop = 0; mostraSelecionado();
    const e = selecionado && selecionado(), bts = [...$("props").querySelectorAll(".botoes")].find((q) => !q.closest(".em-curto"));   // o Mover, ao lado do Girar
    if (e && bts && !bts.querySelector("#mv-mover") && ed.ligado && !simulando()) {
      const b = document.createElement("button"); b.id = "mv-mover"; b.type = "button"; b.textContent = tr("simu.mv_mover");
      b.onclick = () => comecaAMover(e); bts.prepend(b); }
    if (e && e.tipo === "SUBCIRCUIT" && !e.ci && dados.folhas[e.uid] && bts && !bts.querySelector("#mv-abre-sub")) {   // entrar no subcircuito: no PC é o duplo clique,
      const b = document.createElement("button"); b.id = "mv-abre-sub"; b.type = "button"; b.textContent = tr("simu.mv_abre_sub");   // que no celular não chega (o 1º toque abre o painel)
      b.onclick = () => { fechaProps(); abre(e.uid); }; bts.prepend(b); }
  };
  function mostraSelecionado() {
    const e = selecionado && selecionado(); if (!e || !dados) return; const r = $("svg").getBoundingClientRect(), esc = ver.w / r.width;
    const livre = r.height - $("props").offsetHeight, alvoY = Math.max(40, livre / 2);
    ver = Object.assign({}, ver, { x: e.x * G - r.width / 2 * esc, y: e.y * G - alvoY * esc }); aplicaVer();
  }
  // a paleta: escolher um componente fecha a gaveta (o próximo toque na folha põe o componente)
  const escolheOriginal = escolhe;
  escolhe = function (item) { const r = escolheOriginal.apply(this, arguments); if (item) { document.body.classList.remove("mv-paleta"); casca({ tipo: "painel", on: false }); } return r; };
  // dois dedos: zoom e mover; um dedo arrastando: mover a folha (o toque simples continua sendo o clique: selecionar, pôr,
  // ligar). Mudar uma peça de lugar é pelo Mover do painel dela (abaixo): no celular, arrastar o dedo sobre o desenho moveria
  // peças sem querer, e o "toque longo" é do Android (ele cancela o gesto)
  const svg = $("svg"), toques = new Map(); let ini = null;
  svg.addEventListener("contextmenu", (ev) => ev.preventDefault());              // segurar não abre o menu do navegador
  // o Mover (Marcelo, 03/11): toca na peça, no Mover, e o próximo toque na folha é onde ela fica (o mesmo MOVE do campo
  // "posição" do painel: vai para o Desfazer). A faixa no topo diz o que fazer e tem o Cancelar
  let movendo = null;
  const faixa = document.createElement("div"); faixa.id = "mv-faixa"; faixa.hidden = true;
  faixa.innerHTML = '<span></span><button type="button"></button>'; document.body.append(faixa);
  const paraDeMover = () => { movendo = null; faixa.hidden = true; };
  faixa.querySelector("button").onclick = paraDeMover;
  function comecaAMover(e) {
    movendo = e; fechaProps();
    faixa.querySelector("span").textContent = tr("simu.mv_mover_aviso", { nome: e.nome });
    faixa.querySelector("button").textContent = tr("simu.mv_cancelar"); faixa.hidden = false;
  }
  ["mousedown", "click"].forEach((t) => svg.addEventListener(t, (ev) => { if (movendo) { ev.stopImmediatePropagation(); ev.preventDefault(); } }, true));
  svg.addEventListener("mouseup", (ev) => {
    if (!movendo) return; ev.stopImmediatePropagation(); ev.preventDefault();
    const e = movendo, [x, y] = grade(ev); paraDeMover();
    if (x !== e.x || y !== e.y) pede("MOVE", [qualificado(e), x, y], tr("simu.d_movido", { nome: e.nome }));
  }, true);
  const pontoSvg = (v, r, x, y) => ({ x: v.x + (x - r.left) / r.width * v.w, y: v.y + (y - r.top) / r.height * v.h });
  svg.addEventListener("pointerdown", (ev) => { if (ev.pointerType !== "touch") return; toques.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    const r = svg.getBoundingClientRect(), p = [...toques.values()], cx = p.reduce((a, q) => a + q.x, 0) / p.length, cy = p.reduce((a, q) => a + q.y, 0) / p.length;
    ini = { v: Object.assign({}, ver), r, cx, cy, d: p.length > 1 ? Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) : 0, n: p.length, moveu: false }; });
  svg.addEventListener("pointermove", (ev) => { if (!toques.has(ev.pointerId) || !ini) return; toques.set(ev.pointerId, { x: ev.clientX, y: ev.clientY }); if (setaMao) return;
    const p = [...toques.values()], cx = p.reduce((a, q) => a + q.x, 0) / p.length, cy = p.reduce((a, q) => a + q.y, 0) / p.length;
    if (p.length !== ini.n) return;
    if (!ini.moveu && Math.hypot(cx - ini.cx, cy - ini.cy) < 8 && p.length === 1) return; ini.moveu = true;
    const f = p.length > 1 && ini.d > 10 ? Math.min(6, Math.max(1 / 6, ini.d / Math.max(10, Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y)))) : 1;
    const a = pontoSvg(ini.v, ini.r, ini.cx, ini.cy), w = ini.v.w * f, h = ini.v.h * f;
    ver = { x: a.x - (cx - ini.r.left) / ini.r.width * w, y: a.y - (cy - ini.r.top) / ini.r.height * h, w, h }; aplicaVer(); });
  ["pointerup", "pointercancel"].forEach((t) => svg.addEventListener(t, (ev) => { toques.delete(ev.pointerId);
    if (toques.size) { const p = [...toques.values()][0]; ini = { v: Object.assign({}, ver), r: svg.getBoundingClientRect(), cx: p.x, cy: p.y, d: 0, n: 1, moveu: true }; } else ini = null; }));
  // o Desfazer (o mesmo do PC: Ctrl+Z, o histórico) em cima dos botões de zoom (o + − e ver tudo), embaixo à esquerda
  const z = document.createElement("div"); z.id = "mv-zoom";
  z.innerHTML = '<button type="button" data-z="u" class="mv-desfaz">↶</button><button type="button" data-z="1">+</button><button type="button" data-z="-1">−</button><button type="button" data-z="0">⤢</button>';
  const bDesfaz = z.querySelector(".mv-desfaz"); bDesfaz.setAttribute("aria-label", tr("simu.bt_desfazer")); bDesfaz.title = tr("simu.bt_desfazer");
  const marcaDesfaz = () => { bDesfaz.disabled = !(ed.ligado && dados && dados.desfazer && dados.desfazer.n); };
  setInterval(marcaDesfaz, 500);
  z.onclick = (ev) => { const b = ev.target.closest("button"); if (!b) return; if (b.dataset.z === "u") { desfazer().then(marcaDesfaz); return; }
    const k = +b.dataset.z; if (!k) { ajusta(); return; }
    const f = k > 0 ? 1 / 1.35 : 1.35, cx = ver.x + ver.w / 2, cy = ver.y + ver.h / 2; ver = { x: cx - ver.w * f / 2, y: cy - ver.h * f / 2, w: ver.w * f, h: ver.h * f }; aplicaVer(); };
  document.body.append(z);
  // o desenho escondido (no controle e na IA) não tem tamanho: enquadrar ali daria NaN; enquadra ao voltar para o circuito
  const ajustaOriginal = ajusta;
  ajusta = function () { if ($("svg").getBoundingClientRect().height < 20) return; return ajustaOriginal.apply(this, arguments); };
  // o scope é a aba Scope da casca (não o da doca daqui): a rodada ao vivo e a terminada vão para lá
  mostraScope = function (on, url) { if (on) casca({ tipo: "scope", url: url || scopeDeAgora() }); };
  // o andamento da rodada, para a barra de cima da casca
  const acompanhaOriginal = acompanha;
  acompanha = function (j) { const r = acompanhaOriginal.apply(this, arguments);
    casca({ tipo: "rodada", estado: j.estado, t: j.t || 0, tfim: j.tfim || 0, nome: j.nome || "", amostras: j.amostras || 0, bancada: !!j.bancada, circuito: j.circuito || "" }); return r; };
  // o Run: o botão ao lado do ▶ da casca acompanha o desta página
  const mostraRunOriginal = mostraRun;
  mostraRun = function () { mostraRunOriginal(); casca({ tipo: "run", on: $("bt-run").classList.contains("ativo"), trava: $("bt-run").disabled }); };
  // dentro de um subcircuito: o "‹ principal" (no PC, a trilha do cabeçalho, que aqui não aparece)
  const volta = document.createElement("button"); volta.id = "mv-volta"; volta.type = "button"; volta.hidden = true; volta.onclick = () => abre("0");
  document.body.append(volta);
  const abreOriginal = abre;
  abre = function (fid) { paraDeMover(); const r = abreOriginal.apply(this, arguments);   // (o Mover é de uma folha: outra folha o cancela)
    volta.hidden = folhaAtual === "0"; if (!volta.hidden) volta.textContent = "‹ " + nomeSub(dados.folhas[folhaAtual].nome); return r; };
  // as vistas e os pedidos da casca
  function vista(v) {
    ["circuito", "controle", "ia"].forEach((n) => document.body.classList.toggle("vm-" + n, n === v));
    paraDeMover();
    document.body.classList.remove("mv-paleta");
    if (v !== "circuito") { document.body.classList.remove("mv-props", "mv-cheia"); mostraDoca("controle"); }
    if (typeof ccAbre === "function") ccAbre(v === "ia");     // a vista IA: a gaveta da IA, em tela cheia
    if (v === "circuito" && dados) setTimeout(() => { if (!ed.sel) ajusta(); }, 60);
  }
  addEventListener("message", (ev) => {
    if (ev.origin !== location.origin || ev.source !== parent) return; const m = ev.data || {};
    const pedidos = { vista: () => vista(m.vista), run: () => $("bt-run").click(), rodar: () => $("bt-play").click(), pausar: () => $("bt-pausa").click(), parar: () => $("bt-parar").click(),
      paleta: () => { document.body.classList.remove("mv-props"); alca($("paleta"), () => { document.body.classList.remove("mv-paleta", "mv-cheia"); casca({ tipo: "painel", on: false }); });
        casca({ tipo: "painel", on: document.body.classList.toggle("mv-paleta") }); },
      // fechar: o mesmo do PC (com algo sem salvar, a pergunta: salvar, salvar como ou descartar); fechado, a casca volta ao Início
      fechar: async () => { await fechaCircuito(); if (!$("sel-modelo").value && dados && dados.fechado) casca({ tipo: "fechado" }); },
      parametros: () => parametrosSim(), globais: () => variaveisGlobais(), salvar: () => { esperaSalvo = Date.now(); $("bt-salvar").click(); }, salvar_como: () => { esperaSalvo = Date.now(); $("bt-salvar-como").click(); },
      desfazer: () => desfazer(), ajustar: () => ajusta(), camada: () => { const b = $(m.id); if (b) b.click(); }, contas: () => typeof abreJanelaClaude === "function" && abreJanelaClaude(),
      conta: () => typeof abreJanelaConta === "function" && abreJanelaConta() };   // a conta MaiSim e a nuvem (o painel Nuvem)
    if (pedidos[m.cmd]) pedidos[m.cmd]();
  });
  // aberto: liga a edição (no celular não há o cadeado no cabeçalho) e conta à casca o circuito
  let esperaSalvo = 0;                                       // um Salvar / Salvar como pedido pela casca: o "salvo em…" vai para ela também
  const msgOriginal = msg;
  msg = function (t, tipo) {
    msgOriginal.apply(this, arguments);
    if (tipo === "erro") casca({ tipo: "msg", texto: t, erro: true });
    else if (tipo === "ok" && esperaSalvo && Date.now() - esperaSalvo < 120000) { esperaSalvo = 0; casca({ tipo: "msg", texto: t }); }
  };
  (async function avisaAberto() {
    for (let k = 0; k < 200 && !dados; k++) await new Promise((ok) => setTimeout(ok, 100));
    if (!dados) return;
    // uma janela do editor aberta (a ⚙, as contas de IA, uma pergunta): o + da casca sai da frente (já
    // na abertura: a pergunta das mudanças não salvas vem enquanto a edição liga)
    let janela = false;
    new MutationObserver(() => { const j = !!document.querySelector(".modal"); if (j !== janela) { janela = j; casca({ tipo: "janela", on: j }); } })
      .observe(document.body, { childList: true, subtree: true });
    if (!ed.ligado) { try { await liga(true); } catch (e) { /* só ver */ } }
    else if (ed.ligando) { try { await ed.ligando; } catch (e) { /* só ver */ } }   // a página já está abrindo a edição: o "aberto" vai quando o servidor abriu
    if (typeof ccAbre === "function") { const ccAbreOriginal = ccAbre;   // (o claude_chat.js carrega depois deste arquivo: aqui ele já está)
      ccAbre = function (on) { const r = ccAbreOriginal.apply(this, arguments); if (typeof cc !== "undefined" && cc.aberto && document.body.classList.contains("vm-controle")) casca({ tipo: "aba", aba: "ia" }); return r; }; }
    mostraRun();                                            // a casca começa sem saber do Run
    casca({ tipo: "aberto", arq: $("sel-modelo").value || "", nome: $("sel-modelo").value === NOVO ? ed.novo : "", scope: scopeDeAgora(), elementos: dados.folhas[folhaAtual].elementos.length, camadas: ["bt-controle", "bt-rotulos", "bt-medicoes", "bt-corrente"].map((id) => ({ id, on: $(id).classList.contains("ativo") })) });
    setTimeout(ajusta, 80);
    // o arquivo do circuito muda sem a casca pedir (Salvar como…, Novo, abrir outro aqui dentro): ela fica sabendo (o título,
    // o Exportar .msd e o Início usam o arquivo de agora)
    // (o arquivo e, num circuito novo, o nome dele: de um novo para outro novo o arquivo não muda). Parte do que o "aberto" acabou
    // de contar: um nome dado antes da 1ª conferência também vai (o título ficava no circuito de antes)
    const deAgora = () => { const a = $("sel-modelo").value || ""; return a + "|" + (a === NOVO ? ed.novo || "" : ""); }; let arq = deAgora();
    let nEls = dados.folhas[folhaAtual].elementos.length;   // as peças que o "aberto" já contou: a 1ª diferença já vai (Codex, #217)
    setInterval(() => { const a = $("sel-modelo").value || "", k = deAgora();
      if (k !== arq) { arq = k; casca({ tipo: "arquivo", arq: a, nome: a === NOVO ? ed.novo : "" }); }
      const n = dados && dados.folhas[folhaAtual] ? dados.folhas[folhaAtual].elementos.length : -1;   // as peças da folha à vista
      if (n >= 0 && n !== nEls) { nEls = n; casca({ tipo: "elementos", n }); } }, 700);
  })();
})();
