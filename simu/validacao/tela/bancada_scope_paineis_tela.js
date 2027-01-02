// os painéis da bancada no Scope (F5; instância isolada; subir com validacao/sobe_fila.sh), na
// página de verdade, com a bancada publicada direto no scope (como o simulador publica) e uma captura gravada pelo publicador
// de verdade na pasta das rodadas de teste. Com a bancada ao vivo o painel ganha Bancada ▾ (Janela, Rolagem, Mostrador) e a
// barra ganha "Capturar a tela"; a Rolagem desenha o mín/máx de cada coluna, do começo da primeira coluna ao fim da última
// (com o ganho do sinal; a legenda, os valores de verdade); o Mostrador mostra o que a bancada mandou; escolher um modo da
// bancada desliga o Gatilho do painel; o layout guarda os modos; capturar sem a bancada no simulador avisa o erro; o fim
// esconde o botão e os números ficam; a captura gravada abre no Carregar com a Rolagem e o Mostrador do arquivo e diz de onde
// veio; numa rodada sem a bancada, o painel num modo dela avisa; em inglês; sem erro na página. (De ponta a ponta, com o
// simulador publicando, no bancada_paineis_tela, à mão.)
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs"), path = require("path");
const { PORTA_PAGINA_ISOLADA, PORTA_SCOPE_ISOLADO } = require("./_servidor.js");
const B = "http://localhost:" + PORTA_PAGINA_ISOLADA, SCOPE = "http://localhost:" + PORTA_SCOPE_ISOLADO;
const RAIZ = path.resolve(__dirname, "../../..");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const busca = (url, op) => fetch(url, op).then(async (r) => { await r.arrayBuffer(); return r; });
let numero = null;
const publica = async (obj) => {
  const corpo = obj.tipo === "inicio" ? obj : { ...obj, rodada: numero };
  const r = await fetch(SCOPE + "/maisim/scope/publicar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
  const j = await r.json().catch(() => ({}));
  if (obj.tipo === "inicio" && r.status === 200) numero = j.rodada;
  return r.status;
};
const faixa = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
// a janela: 200 amostras de 10 a 10,0199 s; y = 2 + i/1000 e s = seno de 50 Hz
const janela = () => ({ t: faixa(0, 200).map((i) => +(10 + i * 1e-4).toFixed(6)), y: faixa(0, 200).map((i) => 2 + i / 1000), s: faixa(0, 200).map((i) => Math.sin(2 * Math.PI * 50 * i * 1e-4)), v_o: faixa(0, 200).map(() => 12) });
// a tendência: 40 colunas de 0,25 s (de 0 a 10 s); y entre i e i + 0,5; s entre −1 e 1
const TEND = { versao: 1, largura: 0.25, i0: 0, t0: faixa(0, 40).map((i) => i * 0.25), t1: faixa(0, 40).map((i) => (i + 1) * 0.25),
  min: { y: faixa(0, 40).map((i) => i), s: faixa(0, 40).map(() => -1), v_o: faixa(0, 40).map(() => 11.5) },
  max: { y: faixa(0, 40).map((i) => i + 0.5), s: faixa(0, 40).map(() => 1), v_o: faixa(0, 40).map(() => 12.5) } };
const MOSTRA = { t: 10.0199, atual: { y: 2.199, s: -0.0314 }, media: { y: 2.0995, s: 0.0012 }, eficaz: { y: 2.1006, s: 0.7071 } };
// uma captura de verdade (o publicador do simulador), na pasta das rodadas de teste: o que o "Abrir a captura" abre. O meta
// é o da bancada (o layout é por circuito: chave_layout, a mesma da bancada publicada; a captura abre com os painéis dela)
const GERA = `
import math, os, sys
sys.path[:0] = [os.path.join(sys.argv[1], "scope"), os.path.join(sys.argv[1], "config")]
import ler_config
from publica import PublicadorScope
pasta = os.path.join(os.path.expanduser(ler_config.carrega("teste")["MAISIM_RODADAS"]), "2026-12-20_120000_bancada_iso")
os.makedirs(pasta, exist_ok=True)
p = PublicadorScope("nenhum", {"planta": "gecko-maisim", "rotulo": "bancada_iso", "chave_layout": "teste-bancada-paineis", "dt": 1e-4}, janela=200)
for i in range(30000):
    t = i * 1e-4
    p.amostra({"t": t, "y": 1.5, "s": math.sin(2 * math.pi * 50 * t)})
p.captura(os.path.join(pasta, "scope_bancada_iso_captura1.npz"), {"captura": 1})
print(pasta)
`;
(async () => {
  for (const u of [B + "/", SCOPE + "/maisim/scope/"]) { try { await busca(u); } catch (e) { console.log(`FALHA fora do ar: ${u} (validacao/sobe_fila.sh)`); process.exit(1); } }
  let pastaCap = null;
  const b = await chromium.launch();
  try {
    pastaCap = execFileSync("python3", ["-c", GERA, RAIZ], { encoding: "utf8" }).trim().split("\n").pop();
    const ctx = await b.newContext({ viewport: { width: 1400, height: 900 } });
    const erros = []; ctx.on("page", (p) => p.on("pageerror", (e) => erros.push(`${p.url()}: ${e.message}`)));
    const sc = await ctx.newPage(); await sc.goto(B + "/maisim/scope/");
    await sc.evaluate(() => { for (const k of Object.keys(localStorage)) if (k.startsWith("maisim-scope-layout")) localStorage.removeItem(k); });
    await sc.reload(); await sc.evaluate(() => maisimI18n.muda("pt")); await sc.waitForTimeout(800);
    const META = { planta: "gecko-maisim", rotulo: "bancada_paineis", chave_layout: "teste-bancada-paineis", dt: 1e-4, Ts: 1e-4, n_fino: 1, dt_gecko: 1e-6, tfim: 0.0199,
                   sinais: [{ canal: "y", elemento: "INT.1" }, { canal: "s", elemento: "SIGNAL.1" }, { canal: "v_o", elemento: "CONST.1" }], acionamentos: [], bancada: { janela: 200 } };
    ok(await publica({ tipo: "inicio", meta: META }) === 200, "a bancada publicada no scope isolado (janela de 200 amostras)");
    await publica({ tipo: "quadro", lote: janela() });
    await publica({ tipo: "bancada", ...MOSTRA, tendencia: TEND });
    await sc.waitForFunction(() => A && A.bancada && A.bancada.tendencia && A.dados && A.dados.t && A.dados.t.length === 200 && paineis().some((p) => p.u), null, { timeout: 15000 });

    // 1. o botão Bancada ▾ e o "Capturar a tela", só com a bancada ao vivo
    const vis = await sc.evaluate(() => { const bt = paineis()[0].el.querySelector(".b-banc");
      return { corpo: document.body.classList.contains("com-bancada"), botao: getComputedStyle(bt).display !== "none", cap: !$("bt-captura").hidden, abrir: !$("bt-captura-abrir").hidden }; });
    ok(vis.corpo && vis.botao && vis.cap && !vis.abrir, `com a bancada ao vivo: Bancada ▾ no painel e "Capturar a tela" na barra ${JSON.stringify(vis)}`);

    // 2. a Rolagem: y com ganho 2, s e v_o; do começo da 1ª coluna ao fim da última
    await sc.evaluate(() => { const p = paineis()[0]; p.sinais = ["y", "s", "v_o"]; p.ganhos = { ...(p.ganhos || {}), y: 2 }; guardaLayout(); criaGrafico(p); });
    await sc.click(".cartao .b-banc"); await sc.click(".menu-banc [data-b=rolagem]");
    await sc.waitForFunction(() => paineis()[0].banc === "rolagem" && paineis()[0].u && paineis()[0].u.data[0].length > 3, null, { timeout: 10000 });
    const r = await sc.evaluate(() => { const p = paineis()[0], d = p.u.data, se = p.rolSeries;
      return { x0: d[0][0], x1: d[0][d[0].length - 1], n: d[0].length, mx: d[1].slice(0, 3), mn: d[2].slice(0, 3), smx: d[3][5], smn: d[4][5],
        ganho: se.map((s) => s.ganho), bandas: (p.u.bands || []).length, xmin: p.u.scales.x.min, xmax: p.u.scales.x.max }; });
    ok(r.x0 === 0 && r.x1 === 10 && r.n === 42 && r.bandas === 3,
       `a Rolagem: as 40 colunas nos meios, e a faixa do começo da primeira (0) ao fim da última (10 s) — ${r.n} pontos, ${r.bandas} faixas`);
    const ganhoY = r.ganho[0];
    ok(r.mx[0] === 0.5 * ganhoY && r.mx[1] === 0.5 * ganhoY && r.mx[2] === 1.5 * ganhoY && r.mn[1] === 0 && r.smx === 1 && r.smn === -1,
       `a Rolagem: o máx e o mín de cada coluna, com o ganho do painel (y × ${ganhoY}: ${r.mx} / ${r.mn}; s: ${r.smn} … ${r.smx})`);
    const leg = await sc.evaluate(() => { const p = paineis()[0]; p.u.setCursor({ left: p.u.valToPos(1.375, "x"), top: 10 });
      return [...p.u.root.querySelectorAll(".u-legend .u-series")].filter((l) => l.style.display !== "none").map((l) => (l.querySelector(".u-value") || {}).textContent); });
    ok(leg.length === 4 && leg[1] === "5 … 5.5" && leg[2] === "-1 … 1" && leg[3] === "11.5 … 12.5", `a legenda: o mín … máx de verdade da coluna sob o cursor, sem o ganho (${JSON.stringify(leg)})`);

    const nomes = await sc.evaluate(() => [...paineis()[0].u.root.querySelectorAll(".u-legend .u-series")].filter((l) => l.style.display !== "none").slice(1).map((l) => l.querySelector(".u-label").innerHTML));
    ok(nomes.length === 3 && /^y\b/.test(nomes[0]) && nomes[1] === "s" && /<sub>o<\/sub>/.test(nomes[2]) && !nomes.some((n) => /mín|min\)/.test(n)),
       `a legenda da Rolagem: um nome por sinal, como nos outros painéis (v_o com o "o" embaixo): ${JSON.stringify(nomes)}`);

    // 3. o Mostrador: o que a bancada mandou; e a nota separa o agora da janela
    await sc.evaluate(() => { const p = adicionaPainel({ titulo: "Números", sinais: ["y", "s"] }); p.el.dataset.teste = "most"; guardaLayout(); });
    await sc.click("[data-teste=most] .b-banc"); await sc.click("[data-teste=most] .menu-banc [data-b=mostrador]");
    await sc.waitForSelector("[data-teste=most] table.most tr[data-c=y]", { timeout: 10000 });
    const m = await sc.evaluate(() => ({ l: Object.fromEntries([...document.querySelectorAll("[data-teste=most] tr[data-c]")].map((l) => [l.dataset.c, ["v-atual", "v-media", "v-eficaz"].map((c) => +l.querySelector("." + c).textContent)])),
      nota: document.querySelector("[data-teste=most] .banc-nota").textContent }));
    ok(m.l.y.join() === "2.199,2.0995,2.1006" && m.l.s.join() === "-0.0314,0.0012,0.7071",
       `o Mostrador: o valor de agora, a média e o eficaz que a bancada mandou (${JSON.stringify(m.l)})`);
    ok(m.nota === "agora: t = 10.02 s · média e eficaz: a janela de 0.0199 s em 10 s", `a nota do Mostrador separa o agora da janela: "${m.nota}"`);
    await publica({ tipo: "bancada", ...MOSTRA, t: 11, atual: { y: 3.25, s: 0.5 } });
    await sc.waitForFunction(() => document.querySelector("[data-teste=most] tr[data-c=y] .v-atual").textContent === "3.25", null, { timeout: 10000 });
    ok(true, "o Mostrador anda a cada mensagem da bancada");
    // num celular de 360 px, com os números mais compridos: a tabela cabe no painel e não alarga a página (mais os 56 px da barra do
    // MaiSim, que a casca do celular não tem; com ela, a tabela rola dentro do painel)
    const longo = { y: -3.7049e-13, s: -1.7053e-15 }; await sc.setViewportSize({ width: 416, height: 780 });
    await publica({ tipo: "bancada", ...MOSTRA, t: 11, atual: longo, media: longo, eficaz: longo });
    await sc.waitForFunction(() => /e-13/.test(document.querySelector("[data-teste=most] tr[data-c=y] .v-atual").textContent), null, { timeout: 10000 }); await sc.waitForTimeout(300);
    const mede = () => sc.evaluate(() => { const c = document.querySelector("[data-teste=most]"), r = (e) => Math.round(e.getBoundingClientRect().right), a = c.querySelector(".v-atual");
      return { pagina: document.documentElement.scrollWidth, livre: innerWidth - parseFloat(getComputedStyle(document.body).paddingLeft), rola: r(c.querySelector(".most-rola")), tabela: r(c.querySelector("table.most")), painel: r(c), linhas: Math.round(a.clientHeight / parseFloat(getComputedStyle(a).fontSize)), letra: getComputedStyle(a).fontSize }; }), cel = await mede();
    ok(cel.livre === 360 && cel.pagina <= 416 && cel.tabela <= cel.painel && cel.linhas < 3, `num celular de 360 px, o Mostrador cabe no painel, com cada número numa linha ${JSON.stringify(cel)}`);
    // e na figura: nenhum número em cima do outro, nem do nome
    const escrito = await sc.evaluate(() => { const p = document.querySelector("[data-teste=most]")._painel, P = CanvasRenderingContext2D.prototype, era = P.fillText, sai = [];
      P.fillText = function (t, x, y) { const w = this.measureText(t).width; if (String(t).trim()) sai.push({ t, y: Math.round(y), a: this.textAlign === "right" ? x - w : x, b: this.textAlign === "right" ? x : x + w }); return era.apply(this, arguments); };
      try { const c = canvasMostrador(p); return { larg: c.width, textos: sai }; } finally { P.fillText = era; } });
    const ns = escrito.textos.filter((q) => /e-1[35]/.test(q.t)), cobre = ns.flatMap((q) => escrito.textos.filter((o) => o !== q && Math.abs(o.y - q.y) < 8 && o.a < q.b - 0.5 && o.b > q.a + 0.5).map((o) => `${o.t} × ${q.t}`));
    const fora = escrito.textos.filter((q) => q.a < 0 || q.b > escrito.larg).map((q) => q.t);
    ok(ns.length === 6 && !cobre.length && !fora.length, `na figura dele, com ${escrito.larg} px, os ${ns.length} números não se cobrem, e nada é cortado na borda ${cobre.concat(fora).slice(0, 2).join("; ")}`);
    await sc.setViewportSize({ width: 360, height: 780 }); await sc.waitForTimeout(300); await publica({ tipo: "bancada", ...MOSTRA, t: 11.5, atual: longo, media: longo, eficaz: longo }); await sc.waitForTimeout(500); const barra = await mede();
    ok(barra.pagina <= 360 && barra.rola <= barra.painel && barra.linhas < 3, `e com a barra do MaiSim, a tabela rola dentro do painel, sem alargar a página ${JSON.stringify(barra)}`);
    await sc.setViewportSize({ width: 1400, height: 900 }); await publica({ tipo: "bancada", ...MOSTRA, t: 11, atual: { y: 3.25, s: 0.5 } });
    await sc.waitForFunction(() => document.querySelector("[data-teste=most] tr[data-c=y] .v-atual").textContent === "3.25", null, { timeout: 10000 });
    const largo = await mede(); ok(largo.letra === "22px", `de volta à tela larga, a letra de sempre (${cel.letra} → ${largo.letra})`);

    // 4. um modo da bancada desliga o Gatilho do painel
    await sc.evaluate(() => { const p = adicionaPainel({ titulo: "Gat", sinais: ["s"], gat: { on: true, fonte: "s", borda: "subida", nivel: 0, hist: 0.05, janela: 0.005, pre: 0.1, modo: "auto", n: 1 } }); p.el.dataset.teste = "gat"; guardaLayout(); });
    await sc.waitForTimeout(300);
    const antes = await sc.evaluate(() => gatOn(paineis().find((q) => q.el.dataset.teste === "gat")));
    await sc.click("[data-teste=gat] .b-banc"); await sc.click("[data-teste=gat] .menu-banc [data-b=mostrador]");
    const depois = await sc.evaluate(() => { const p = paineis().find((q) => q.el.dataset.teste === "gat"); return { on: gatOn(p), gat: !!(p.gat && p.gat.on), banc: p.banc }; });
    ok(antes && !depois.on && !depois.gat && depois.banc === "mostrador", `escolher o Mostrador desliga o Gatilho do painel (antes ${antes}; depois ${JSON.stringify(depois)})`);
    await sc.click("[data-teste=gat] .b-banc"); await sc.click("[data-teste=gat] .menu-banc [data-b=janela]");
    ok(await sc.evaluate(() => !paineis().find((q) => q.el.dataset.teste === "gat").banc), "e Janela volta o painel ao normal");

    // 4b. o PNG: "Salvar figura" leva o Mostrador (uma tabela desenhada), não só os gráficos
    const png = await sc.evaluate(() => { const feitos = []; const orig = window.canvasPainel;
      window.canvasPainel = (p) => { const c = orig(p); feitos.push({ banc: p.banc || "janela", w: c.width, h: c.height, c }); return c; };
      const baixaOrig = window.baixa; let saida = null; window.baixa = (c) => { saida = { w: c.width, h: c.height }; };
      try { salvaTodos(); } finally { window.canvasPainel = orig; window.baixa = baixaOrig; }
      const m = feitos.find((f) => f.banc === "mostrador");
      let tinta = 0;                                       // a tinta na coluna dos números (não só o fundo)
      if (m) { const g = m.c.getContext("2d"), d = g.getImageData(Math.round(m.w * 0.3), 50, Math.round(m.w * 0.65), 60).data, f = d.slice(0, 3).join();
        for (let k = 0; k < d.length; k += 4) if ([d[k], d[k + 1], d[k + 2]].join() !== f) tinta++; }
      return { feitos: feitos.map((f) => f.banc), saida, m: m && { w: m.w, h: m.h }, tinta }; });
    ok(png.feitos.includes("mostrador") && png.feitos.includes("rolagem") && png.saida && png.m && png.m.h > 100 && png.tinta > 200,
       `"Salvar figura": o Mostrador entra no PNG, com os números desenhados (${JSON.stringify({ ...png, tinta: png.tinta })})`);
    // 4c. o SVG (issue #145): a tabela do Mostrador e as curvas da rolagem viram textos e traços, com o Run andando
    const svg = await sc.evaluate(() => { const r = {}, baixaOrig = window.baixaSVG; window.baixaSVG = (s) => { r.todos = s; }; try { salvaTodosSVG(); } finally { window.baixaSVG = baixaOrig; }
      const p = paineis().find((q) => bancDe(q) === "mostrador"), d = new DOMParser().parseFromString(gravaSVG(() => canvasPainel(p)), "image/svg+xml"), t = new DOMParser().parseFromString(r.todos, "image/svg+xml");
      const tela = [...p.area.querySelectorAll("table.most tr[data-c] td")].map((x) => x.textContent.trim()).filter(Boolean), arq = [...d.querySelectorAll("text")].map((x) => x.textContent.trim());
      return { erro: !!(d.querySelector("parsererror") || t.querySelector("parsererror")), tela: tela.length, numeros: arq.filter((x) => /\d/.test(x)).length, tracos: t.querySelectorAll("path").length, arq: arq.slice(0, 12) }; });
    ok(!svg.erro && svg.tela > 3 && svg.numeros >= 3 && svg.tracos > 5, `em SVG: o Mostrador com os números e a rolagem com as curvas (${JSON.stringify(svg)})`);

    // 5. o layout guarda os modos
    await sc.reload(); await sc.evaluate(() => maisimI18n.muda("pt"));
    await sc.waitForFunction(() => A && A.bancada && paineis().length >= 3, null, { timeout: 15000 });
    const modos = await sc.evaluate(() => paineis().map((p) => p.banc || "janela").join(","));
    ok(modos === "rolagem,mostrador,janela", `recarregada, a página volta com os modos de cada painel: ${modos}`);

    // 6. capturar sem a bancada no simulador (a desta página é publicada direto no scope): o erro aparece, nada quebra
    await sc.click("#bt-captura");
    await sc.waitForFunction(() => /^não consegui capturar a tela: /.test($("status").textContent), null, { timeout: 10000 });
    ok(await sc.evaluate(() => $("bt-captura-abrir").hidden && !$("bt-captura").disabled), `capturar sem a bancada no simulador: "${await sc.evaluate(() => $("status").textContent)}"`);

    // 7. o fim: o botão some, os números ficam
    await publica({ tipo: "fim" });
    await sc.waitForFunction(() => $("bt-captura").hidden, null, { timeout: 10000 });
    await sc.waitForTimeout(500);
    const fimM = await sc.evaluate(() => { const c = document.querySelector("table.most tr[data-c=y] .v-atual");
      return c ? c.textContent : "sem tabela: " + paineis().map((p) => p.banc + "=" + (p.area ? p.area.textContent.slice(0, 80) : "sem área") + "/" + p.el.textContent.slice(0, 80)).join(" | ") + " · " + ($("status") || {}).textContent + " · modo " + modo + " · " + (A && A.arq); });
    ok(fimM === "3.25", `depois do fim, o "Capturar a tela" some e o Mostrador fica com o último valor (${fimM})`);

    // 8. a captura gravada, no Carregar: diz de onde veio; a Rolagem e o Mostrador vêm do arquivo
    const arq = await sc.evaluate(async () => { entraComparar("carregar"); await listaRodadas();
      const o = [...$("sel-a").options].find((x) => /bancada_iso_captura1/.test(x.value)); if (!o) return null; $("sel-a").value = o.value; await carregaEscolhidas(); return o.value; });
    await sc.waitForFunction(() => A && A.arq && /captura1/.test(A.arq) && A.bancada && paineis()[0].u, null, { timeout: 15000 });
    await sc.waitForTimeout(300);
    const cap = await sc.evaluate(() => ({ rot: $("sel-a").selectedOptions[0].textContent, x0: paineis()[0].u.data[0][0], n: A.dados.t.length,
      y: document.querySelector("table.most tr[data-c=y] .v-atual").textContent, ye: document.querySelector("table.most tr[data-c=y] .v-eficaz").textContent,
      nota: document.querySelector("table.most").parentElement.querySelector(".banc-nota").textContent, cap: $("bt-captura").hidden }));
    ok(arq && /captura 1 do Run em 3 s \(janela de 0\.0199 s em 2\.98 s\)/.test(cap.rot), `a captura na lista diz de onde veio: "${cap.rot}"`);
    ok(cap.x0 === 0 && cap.n === 200 && cap.y === "1.5" && cap.ye === "1.5" && /^agora: t = 3 s · média e eficaz: a janela de 0\.0199 s em 2\.98 s$/.test(cap.nota) && cap.cap,
       `aberta, a Rolagem (desde 0) e o Mostrador vêm do arquivo (y = ${cap.y}, eficaz ${cap.ye}; "${cap.nota}"); sem "Capturar a tela"`);

    // 9. em inglês
    await sc.evaluate(async () => { maisimI18n.muda("en"); await listaRodadas(); });
    await sc.waitForTimeout(400);
    const en = await sc.evaluate(() => ({ bt: paineis()[0].el.querySelector(".b-banc").textContent, cab: [...document.querySelectorAll("table.most th")].map((x) => x.textContent),
      rot: $("sel-a").selectedOptions[0] ? $("sel-a").selectedOptions[0].textContent : "", nota: document.querySelector("table.most").parentElement.querySelector(".banc-nota").textContent }));
    ok(en.bt === "Continuous ▾" && en.cab.join("|") === "Signal|Now|Mean|RMS" && /continuous-run capture 1 at 3 s \(0\.0199 s window at 2\.98 s\)/.test(en.rot) && /^now: t = 3 s · mean and RMS: the 0\.0199 s window at 2\.98 s$/.test(en.nota),
       `em inglês: ${JSON.stringify(en)}`);

    // 10. uma rodada sem a bancada: o painel num modo dela avisa; os outros ficam sem o botão
    await sc.evaluate(() => maisimI18n.muda("pt"));
    await publica({ tipo: "inicio", meta: { ...META, bancada: undefined, rotulo: "sem_bancada" } });
    await publica({ tipo: "dados", lote: janela() });
    await sc.evaluate(() => $("bt-vivo").click());
    await sc.waitForFunction(() => modo === "vivo" && A && A.meta && A.meta.rotulo === "sem_bancada" && A.dados.t && A.dados.t.length === 200, null, { timeout: 15000 });
    await sc.waitForTimeout(400);
    const sem = await sc.evaluate(() => ({ corpo: document.body.classList.contains("com-bancada"), bt: paineis().map((p) => getComputedStyle(p.el.querySelector(".b-banc")).display),
      aviso: (paineis()[0].area.querySelector(".vazio") || {}).textContent || "", cap: $("bt-captura").hidden }));
    ok(!sem.corpo && sem.bt[0] !== "none" && sem.bt[2] === "none" && /a rolagem e o mostrador são do Run/.test(sem.aviso) && sem.cap,
       `numa rodada sem a bancada: o painel num modo dela avisa ("${sem.aviso.slice(0, 45)}…"); o botão só nele (${sem.bt})`);
    await publica({ tipo: "fim" });

    await sc.evaluate(() => localStorage.removeItem("maisim-scope-layout-v5:teste-bancada-paineis"));
    ok(!erros.length, `sem erro de JavaScript na página${erros.length ? ": " + erros.join(" | ") : ""}`);
  } catch (e) {
    ok(false, "o teste caiu: " + e.message);
  } finally {
    await b.close();
    if (pastaCap && /bancada_iso$/.test(pastaCap)) fs.rmSync(pastaCap, { recursive: true, force: true });   // a captura deste teste
  }
  console.log(falhas ? `\n${falhas} FALHA(S)` : "\nTUDO OK");
  process.exit(falhas ? 1 : 0);
})();
