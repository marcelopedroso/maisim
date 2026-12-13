// Os textos de fora nas páginas, no node (sem navegador e sem servidor): roda pelo escapes_offline.py (node escapes_node.js
// <raiz>). Pega dos arquivos das páginas as funções que montam o HTML e as roda num DOM de mentira, com textos que têm aspas e
// marcação HTML; confere que a marcação não vira elemento e que o valor lido de volta é o texto como veio. Confere também que
// toda função de escapar escapa & < > " e ' e que as chamadas de modal()/confirma() passam textos já escapados.
"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm");
const RAIZ = process.argv[2] || path.resolve(__dirname, "../..");
const le = (rel) => fs.readFileSync(path.join(RAIZ, rel), "utf8");
let falhas = 0;
const ok = (c, t) => { console.log((c ? "OK   " : "FALHA") + " " + t); if (!c) falhas++; };

// o texto de teste: aspas dos dois tipos e um elemento que não roda nada; se virar elemento, aparece no HTML como "<b data-marca"
const MARCA = `'"><b data-marca>x</b>`;
const virouElemento = (html) => /<b data-marca/.test(html);
const desfaz = (s) => s.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
// o valor de um atributo (entre aspas duplas) depois de um trecho: como o navegador o leria
const atributo = (html, antes, nome) => { const i = html.indexOf(antes); if (i < 0) return null;
  const m = new RegExp(`\\b${nome}="([^"]*)"`).exec(html.slice(i)); return m ? desfaz(m[1]) : null; };

// uma definição do topo de um arquivo: "function x(" até a "}" na coluna 0; "const x =" até a linha antes da próxima que
// começa na coluna 0
function pega(src, nome) {
  const L = src.split("\n");
  const i = L.findIndex((l) => l.startsWith(`function ${nome}(`) || l.startsWith(`async function ${nome}(`) || l.startsWith(`const ${nome} =`));
  if (i < 0) throw new Error(`não achei ${nome}`);
  let f = i;
  if (/^(async )?function /.test(L[i])) { if (!/}\s*(\/\/.*)?$/.test(L[i]) || /\{\s*(\/\/.*)?$/.test(L[i])) while (f < L.length && !/^}/.test(L[f])) f++; }
  else while (f + 1 < L.length && /^\s/.test(L[f + 1]) && L[f + 1].trim()) f++;
  return L.slice(i, f + 1).join("\n");
}

// o DOM de mentira: o bastante para as funções montarem o HTML (o que vai no innerHTML fica guardado)
class El {
  constructor(tag) { this.tag = tag; this.filhos = []; this.style = {}; this.dataset = {}; this._html = ""; this.value = ""; this.checked = false;
    this.classList = { add() {}, remove() {}, toggle() {}, contains: () => false }; }
  set innerHTML(v) { this._html = String(v); }
  get innerHTML() { return this._html; }
  append(...c) { this.filhos.push(...c); }
  appendChild(c) { this.filhos.push(c); return c; }
  querySelector() { return new El("x"); }
  querySelectorAll() { return []; }
  addEventListener() {}
  removeEventListener() {}
  setAttribute() {}
  remove() {}
  focus() {}
}
const tr = (k, p) => k + (p ? " " + Object.values(p).join(" ") : "");   // como uma chave sem _html: o parâmetro entra como veio
const contexto = (extra) => { const els = {};
  const doc = { createElement: (t) => new El(t), getElementById: (id) => (els[id] = els[id] || new El(id)), body: new El("body"), activeElement: null };
  const sb = { document: doc, tr, console, setTimeout: () => 0, addEventListener() {}, removeEventListener() {}, els, ...extra };
  sb.$ = (id) => doc.getElementById(id);
  return vm.createContext(sb); };

// ---- 1. as funções de escapar: & < > " e ' (o ' para um atributo entre aspas simples nunca escapar)
const SIMU = le("simu/static/simu.js"), SCOPE = le("scope/static/scope.js"), FIG = le("scope/static/figuras/figuras.js");
const ESCAPAM = [["simu/static/simu.js", "escT"], ["scope/static/scope.js", "escH"], ["scope/static/figuras/figuras.js", "escH"],
  ["simu/static/md_leve.js", "escMd"], ["simu/static/script.js", "esc"], ["app/public/maisim-nav.js", "esc"], ["app/public/maisim-dica.js", "esc"],
  ["app/public/maisim-i18n.js", "escH"], ["app/index.html", "esc"]];
for (const [arq, nome] of ESCAPAM) {
  const defs = [...le(arq).matchAll(new RegExp(`const ${nome} = \\((\\w+)\\) => (String\\(\\1\\)\\.replace\\([^\\n]*?\\}\\[c\\]\\)\\))`, "g"))];
  const todas = defs.map((m) => vm.runInNewContext(`(${m[1]}) => ${m[2]}`));
  ok(todas.length > 0 && todas.every((f) => f(`&<>"'`) === "&amp;&lt;&gt;&quot;&#39;"),
     `${arq}: ${nome} escapa & < > " e ' (${todas.length} ${todas.length === 1 ? "definição" : "definições"})`);
}

// ---- 2. o painel Controle: as tabelas de parâmetros e acionamentos (desenhaLigacoes, controle.js)
{
  const CTL = le("simu/static/controle.js");
  const ctx = contexto({
    sim: { par: { dt: 1e-6 } }, marcaRoda() {}, marcaVisao() {}, atualizaTsPwm() {}, campoNumero() {}, infoTs() {}, infoAtraso() {},
    destinoTexto: () => "", usoAtu: () => [], usoPar: () => [], htmlOndeUsa: () => "", ordenaLinhas: (l) => l, desenhaEntradas() {},
    desenhaControladores() {}, notasDasTabelas() {}, avisosDoPainel: () => "", avisoSemEsquema: () => "", desenhaIndice() {}, filtraTabela() {},
  });
  vm.runInContext([pega(SIMU, "escT"), pega(SIMU, "RE_MAT"), pega(SIMU, "partesMat"), pega(SIMU, "htmlMat"), pega(CTL, "nomeMat"),
    pega(CTL, "desenhaLigacoes")].join("\n") + "\nthis.desenhaLigacoes = desenhaLigacoes;", ctx);
  ctx.ctl = { verC: false, dados: { atuadores: [], entradas: [], avisos: [], circuito: true, controle: {
    Ts: 1e-4, atuacoes: [], c: { usar: false }, atraso: { modo: "logo", tempo: 0 },
    parametros: [{ nome: "k1", valor: MARCA, unidade: MARCA }],
    acionamentos: [{ t: MARCA, alvo: "p:k1", valor: MARCA }, { t: 0.1, alvo: MARCA, valor: 1 }] } } };
  try {
    ctx.desenhaLigacoes();
    const par = ctx.els["ctl-par"].innerHTML, ac = ctx.els["ctl-ac"].innerHTML;
    ok(!virouElemento(par) && atributo(par, 'data-k="valor"', "value") === MARCA && atributo(par, 'data-k="unidade"', "value") === MARCA,
       "Controle, parâmetros: o valor e a unidade aparecem como texto (nada vira elemento)");
    ok(!virouElemento(ac) && atributo(ac, 'data-k="t"', "value") === MARCA && atributo(ac, 'data-k="valor"', "value") === MARCA,
       "Controle, acionamentos: o instante e o valor aparecem como texto (nada vira elemento)");
    ok(atributo(ac.slice(ac.indexOf('data-i="1"')), "<option", "value") === MARCA, "Controle, acionamentos: um alvo que não existe aparece como texto");
  } catch (e) { ok(false, `Controle: desenhaLigacoes levantou ${e.message}`); }
}

// ---- 3. o scope: o menu dos sinais (montaMenu, scope.js), com o nome do canal da rodada e o ganho do layout
{
  const ctx = contexto({ CLASSICAS: [["azul", "#0000ff"]], ESPESSURAS: [1.3], TRACOS: { cheio: null }, ICONE_SETA: "",
    corDoSinal: () => "#123456", espessuraDoSinal: () => 1.3, tracoDoSinal: () => "cheio", guardaLayout() {}, criaGrafico() {} });
  vm.runInContext([pega(SCOPE, "escH"), pega(SCOPE, "RE_MAT"), pega(SCOPE, "partesMat"), pega(SCOPE, "htmlMat"), pega(SCOPE, "montaMenu")].join("\n")
    + "\nthis.montaMenu = montaMenu;", ctx);
  ctx.catalogo = () => [{ grupo: MARCA, canal: MARCA, rotulo: MARCA, tipo: "g" }];
  try {
    const menu = ctx.montaMenu({ sinais: [MARCA], ganhos: { [MARCA]: MARCA } });
    const html = menu.filhos[1].innerHTML;
    ok(!virouElemento(html) && atributo(html, 'type="checkbox"', "data-c") === MARCA && atributo(html, 'class="ganho"', "data-c") === MARCA
       && atributo(html, 'class="ganho"', "value") === MARCA, "scope, menu dos sinais: o canal, o grupo e o ganho aparecem como texto");
  } catch (e) { ok(false, `scope: montaMenu levantou ${e.message}`); }
  // a tabela da medição (mede) usa o mesmo nome do canal na chave da linha: escapado
  ok(/data-chave="\$\{escH\(ch\)\}"/.test(SCOPE) && !/data-c(have)?="\$\{(?!escH\()/.test(SCOPE),
     "scope: todo data-c e data-chave montado com um nome passa pelo escH");
}

// ---- 4. o Figuras: os painéis (desenhaPaineis, figuras.js), com o eixo y e os sinais de um layout de fora
{
  const ctx = contexto({ estiloSinal: () => ({ cor: MARCA }), mudou() {}, abreLista() {}, abreEstilo() {} });
  vm.runInContext([pega(FIG, "escH"), pega(FIG, "RE_MAT"), pega(FIG, "htmlMat"), "let paineis = [];", pega(FIG, "desenhaPaineis")].join("\n")
    + "\nthis.desenhaPaineis = desenhaPaineis; this.poe = (p) => { paineis = p; };", ctx);
  try {
    ctx.poe([{ sinais: [MARCA], ylabel: MARCA, ymin: MARCA, ymax: MARCA }]);
    ctx.desenhaPaineis();
    const html = ctx.els.paineis.filhos[0].innerHTML;
    ok(!virouElemento(html) && atributo(html, 'class="curto ymin"', "value") === MARCA && atributo(html, 'class="curto ymax"', "value") === MARCA
       && atributo(html, 'class="ylabel"', "value") === MARCA && atributo(html, 'class="chip"', "data-c") === MARCA,
       "Figuras, painéis: o eixo y, o rótulo e o sinal aparecem como texto");
  } catch (e) { ok(false, `Figuras: desenhaPaineis levantou ${e.message}`); }
}

// ---- 5. modal() e confirma() põem tudo no HTML como veio: quem chama passa texto escapado (escT) ou uma chave _html
// (o tr() escapa os parâmetros dela). Cada chamada em controle.js, conta.js e claude*.js é conferida argumento por argumento
function argumentos(src, ini) {                         // os argumentos de uma chamada (ini: o índice do "(")
  const out = []; let prof = 0, i = ini, atual = "", q = null;
  for (; i < src.length; i++) {
    const ch = src[i];
    if (q) { atual += ch; if (ch === "\\") { atual += src[++i]; continue; } if (ch === q) q = null; continue; }
    if (ch === '"' || ch === "'" || ch === "`") { q = ch; atual += ch; continue; }
    if ("({[".includes(ch)) { if (prof++ === 0) continue; }
    else if (")}]".includes(ch)) { if (--prof === 0) { out.push(atual.trim()); break; } }
    else if (ch === "," && prof === 1) { out.push(atual.trim()); atual = ""; continue; }
    atual += ch;
  }
  return out;
}
const seguro = (a) => /^escT\(/.test(a) || /^tr\("[\w.]+_html"/.test(a) || /^tr\(\w+ \? "[\w.]+_html" : "[\w.]+_html"\)/.test(a)
  || /^(usam\.length \? tr\("[\w.]+_html".*: tr\("[\w.]+_html")/.test(a) || /^(true|false)$/.test(a) || /^"[\w ]*"$/.test(a);   // um texto fixo simples
const CAMPOS = ["titulo", "texto", "ok", "cancelar", "rotulo", "valor", "dica"];
for (const arq of ["simu/static/controle.js", "simu/static/conta.js", "simu/static/claude.js", "simu/static/claude_chat.js", "simu/static/claude_contextos.js"]) {
  const src = le(arq), ruins = [];
  let n = 0;
  for (const m of src.matchAll(/(?<![\w.])confirma\(/g)) {
    const args = argumentos(src, m.index + "confirma".length); n++;
    args.slice(0, 3).forEach((a, k) => { if (!seguro(a)) ruins.push(`confirma arg ${k + 1}: ${a.slice(0, 60)}`); });
  }
  for (const m of src.matchAll(/(?<![\w.])modal\(\{/g)) {
    const corpo = src.slice(m.index); n++;
    for (const c of CAMPOS)
      for (const mm of corpo.slice(0, corpo.indexOf("});") + 3).matchAll(new RegExp(`[{,]\\s*${c}: `, "g"))) {
        const v = argumentos("(" + corpo.slice(mm.index + mm[0].length) + ")", 0)[0];
        if (!seguro(v) && !/^`/.test(v)) ruins.push(`modal ${c}: ${v.slice(0, 60)}`);
      }
  }
  ok(n > 0 && !ruins.length, `${arq}: ${n} chamadas de modal()/confirma() passam texto escapado ${ruins.length ? JSON.stringify(ruins) : ""}`);
}

process.exit(falhas ? 1 : 0);
