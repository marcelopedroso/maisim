// a escala de tempo do Run no Scope (scope.js: runVivo, escalaRun, noFim, o Medir dos últimos períodos, os cursores que andam,
// o Pausar), com um servidor do scope só deste teste (numa porta livre; a página servida por ele) e uma bancada publicada como
// o simu publica: v = 5 + 100·sen(2π·50·t) e i = 10·sen(2π·50·t − 30°), Δt = 10 µs, a janela de 2 000 amostras (20 ms), um
// quadro a cada 0,25 s, cada um 20 ms adiante (Marcelo, 21/12: o buck no Run, o zoom ficava vazio e o Medir "sem amostras na
// janela"; "no modo run não seria zoom, seria escala de tempo"). Confere: arrastar no gráfico vira a escala 1-2-5 mais perto,
// que termina sempre agora e continua com o gráfico cheio quadros depois; Ctrl + roda passa à escala vizinha; o seletor
// Escala do cabeçalho (só no Run) tem as que cabem na tela e muda os painéis; numa escala com poucas amostras, o aviso de
// diminuir a amostra; o Medir mede os últimos períodos (h1 = 100) mesmo com o t₀ antigo, e o t₀ fica travado; os cursores
// andam com o fim; o Pausar prende tudo onde está (o trecho fixo, o t₀ livre) e, desmarcado, volta a andar; com o Gatilho, a
// escala é a janela dele, e tirar o gatilho devolve a de antes (Marcelo, 22/12: "quando tiro o gatilho deve voltar pro tempo que
// tava"); fora do Run (uma rodada com fim), o zoom continua um trecho fixo e o seletor some; em inglês, o aviso.
// O Run começa em 17 min 28 s (Marcelo, 21/12: o eixo dizia "1.048.479,2" ms; "tem que mostrar 1 min, 1 hora"): as marcas
// contam do agora (… −1, 0) na unidade da largura, o título diz o agora em min e s, a leitura do instante, o Medir e os
// cursores também; pausado, do começo do trecho (0, 1 …); em inglês, com ponto.
const { chromium } = require("playwright");
const { insiste } = require("./_conexao");
const { spawn } = require("child_process");
const http = require("http"), net = require("net"), path = require("path");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const RAIZ = path.resolve(__dirname, "../../..");
const livre = () => new Promise((feito) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => feito(p)); }); });
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
let PORTA, rodada = null;
const pub = (obj) => insiste(() => new Promise((feito, erro) => {
  if (obj.tipo !== "inicio") obj = Object.assign({ rodada }, obj);
  const d = Buffer.from(JSON.stringify(obj));
  const r = http.request({ host: "127.0.0.1", port: PORTA, path: "/maisim/scope/publicar", method: "POST", headers: { "Content-Type": "application/json", "Content-Length": d.length } },
    (res) => { let b = ""; res.on("data", (x) => { b += x; }); res.on("end", () => { if (obj.tipo === "inicio") rodada = JSON.parse(b).rodada; feito(res.statusCode); }); });
  r.on("error", erro); r.end(d);
}));
const J = 2000, DT = 1e-5, T0 = 1048;                   // o Run já em 17 min 28 s
let k = 0, publicando = false;
let t0q = T0;
const quadro = () => { const t = [], v = [], c = []; for (let i = 0; i < J; i++) { const tt = t0q + (k * J + i) * DT; t.push(+tt.toFixed(8));
  v.push(+(5 + 100 * Math.sin(2 * Math.PI * 50 * tt)).toFixed(6)); c.push(+(10 * Math.sin(2 * Math.PI * 50 * tt - Math.PI / 6)).toFixed(6)); } k++;
  return { tipo: "quadro", lote: { t, v_a: v, i_a: c } }; };
async function publica() { publicando = true; while (publicando) { await pub(quadro()); await pub({ tipo: "bancada", t: t0q + k * J * DT, atual: { v_a: 5 } }); await espera(250); } }
const inicioRun = () => pub({ tipo: "inicio", meta: { planta: "bancada-teste", rotulo: "escala_run", dt: DT, bancada: { janela: J } } });
// o painel do teste: a faixa de tempo à vista, quantas amostras dentro dela, o fim da tela, o Medir e os cursores
const estado = (pg) => pg.evaluate(() => {
  const p = paineis().find((q) => q.titulo === "escala"), u = p.u, x = u.data[0] || [];
  const mn = u.scales.x.min, mx = u.scales.x.max, dentro = x.filter((t) => t >= mn && t <= mx).length;
  const r = (p.medRes || [])[0], t0el = p.el.querySelector(".m-t0"), [ca, cb] = curDe(p);
  // fim: o fim desenhado no painel (os dados chegam entre dois desenhos)
  return { mn, mx, w: mx - mn, dentro, fim: x[x.length - 1], fixo: !!(xFaixa && !xFaixa.fim), xf: xFaixa ? +(xFaixa[1] - xFaixa[0]).toPrecision(9) : null,
    sel: $("sel-escala").value, lbVisivel: !$("lb-escala").hidden, opcoes: [...$("sel-escala").options].map((o) => o.textContent),
    aviso: $("escala-aviso").textContent, h1: r && r.r.harm ? r.r.harm[0][0] : null, erro: r ? r.r.erro || null : "sem medição",
    jan: (p.el.querySelector(".med-jan") || {}).textContent || "", t0trava: !!(t0el && !t0el.offsetParent), t0: t0Med(p), fimA: fimTela(A), t0campo: t0el ? +t0el.value : null,
    ca, cb, curLeit: (p.el.querySelector(".med-cur") || {}).textContent || "", janelaGat: p.gat ? p.gat.janela : null,
    eixo: u.axes[0].label, marcas: (u.axes[0]._values || []).slice(), leg: [...p.el.querySelectorAll(".u-legend .u-series:first-child .u-label, .u-legend .u-series:first-child .u-value")].map((x) => x.textContent) };
});

(async () => {
  let b, scope;
  try {
    PORTA = await livre();
    scope = spawn(process.env.MAISIM_PYTHON || "python3", [path.join(RAIZ, "scope/servidor.py"), "--porta", String(PORTA)], { env: Object.assign({}, process.env, { MAISIM_ONLINE: "0" }), stdio: "ignore" });
    for (let i = 0; i < 100; i++) { try { await inicioRun(); break; } catch (e) { await espera(200); } }
    ok(rodada, `o scope deste teste no ar (porta ${PORTA}), o Run publicado`);
    const pubs = publica();
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 1000 } }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    await pg.goto(`http://localhost:${PORTA}/maisim/scope/`);
    await pg.waitForFunction(() => A && A.dados.t && A.dados.t.length && [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u), null, { timeout: 30000 });
    await pg.evaluate(() => { const p = paineis().find((q) => q.u); p.titulo = "escala"; p.sinais = ["v_a", "i_a"]; p.gat = novoGat({ on: false }); marcaGat(p); guardaLayout(); criaGrafico(p); });
    await espera(800);
    let e = await estado(pg);
    ok(e.lbVisivel && e.opcoes[0].startsWith("toda a tela (19.99 ms)") && e.opcoes.includes("20 µs") && e.opcoes.includes("10 ms") && !e.opcoes.includes("10 µs") && !e.opcoes.includes("20 ms"),
       `no Run, o seletor Escala: toda a tela e as escalas que cabem nela (de 2 amostras a menos que a tela): ${e.opcoes.slice(0, 3).join(" | ")} … ${e.opcoes.slice(-2).join(" | ")}`);

    // arrastar no gráfico: a escala 1-2-5 mais perto, terminando agora — e quadros depois o gráfico continua cheio
    const caixa = await pg.evaluate(() => { const r = paineis().find((q) => q.titulo === "escala").u.over.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; });
    await pg.mouse.move(caixa.x + caixa.w * 0.4, caixa.y + caixa.h / 2); await pg.mouse.down();
    await pg.mouse.move(caixa.x + caixa.w * 0.5, caixa.y + caixa.h / 2, { steps: 5 }); await pg.mouse.move(caixa.x + caixa.w * 0.61, caixa.y + caixa.h / 2, { steps: 5 }); await pg.mouse.up();
    await espera(300);
    e = await estado(pg);
    ok(e.xf === 5 && Math.abs(e.mx - e.fim) < 1e-6 && e.sel === "5", `arrastar ~4 ms vira a escala de 5 ms, terminando agora (${e.mn.toFixed(2)} … ${e.mx.toFixed(2)} ms; o fim ${e.fim.toFixed(2)})`);
    const fim0 = e.fim;
    await espera(2500);
    e = await estado(pg);
    ok(e.fim > fim0 + 100 && Math.abs(e.w - 5) < 1e-6 && Math.abs(e.mx - e.fim) < 1e-6 && e.dentro >= 450,
       `quadros depois, a mesma escala no fim novo (${(e.fim - fim0).toFixed(0)} ms adiante) e o gráfico cheio: ${e.dentro} amostras à vista`);

    // Ctrl + roda: a escala vizinha
    await pg.mouse.move(caixa.x + caixa.w / 2, caixa.y + caixa.h / 2); await pg.keyboard.down("Control"); await pg.mouse.wheel(0, -100); await pg.keyboard.up("Control");
    await espera(300); e = await estado(pg);
    ok(e.xf === 2 && Math.abs(e.mx - e.fim) < 1e-6, `Ctrl + roda para dentro: de 5 ms a 2 ms, terminando agora (${e.w.toFixed(3)} ms)`);
    await pg.keyboard.down("Control"); await pg.mouse.wheel(0, 100); await pg.mouse.wheel(0, 100); await pg.keyboard.up("Control");
    await espera(300); e = await estado(pg);
    ok(e.xf === 10, `e para fora: 2 → 5 → 10 ms (${e.xf})`);

    // o seletor; uma escala com poucas amostras: o aviso
    await pg.selectOption("#sel-escala", "1"); await espera(400); e = await estado(pg);
    ok(e.xf === 1 && Math.abs(e.mx - e.fim) < 1e-6 && !e.aviso, `o seletor: 1 ms (100 amostras, sem aviso; ${e.dentro} à vista)`);
    await pg.selectOption("#sel-escala", "0.2"); await espera(400); e = await estado(pg);
    ok(e.xf === 0.2 && e.aviso === "amostra de 10 µs: só 20 amostras nesta escala; para ver mais detalhe, diminua a \"Amostra do scope a cada\" nos parâmetros da simulação",
       `200 µs: o aviso da amostra (${e.aviso})`);
    ok(/^µs desde t = 17 min 28,\d{6} s$/.test(e.eixo) && e.marcas[0] === "0" && e.marcas[e.marcas.length - 1] === "200" && e.marcas.every((m) => /^\d+$/.test(m)),
       `200 µs: as marcas em µs, com o 0 à esquerda, e quando é o 0 em min e s: ${e.eixo} | ${e.marcas.join(" ")}`);
    await pg.selectOption("#sel-escala", "1"); await espera(400); e = await estado(pg);
    ok(/^ms desde/.test(e.eixo) && e.marcas[0] === "0" && /^1,0+$/.test(e.marcas[e.marcas.length - 1]) && !e.marcas.some((m) => m.includes(".")), `1 ms: já em ms, sem o ponto de milhar ("1.000" µs): ${e.eixo} | ${e.marcas.join(" ")}`);
    await pg.selectOption("#sel-escala", "2"); await espera(400); e = await estado(pg);
    ok(/^ms desde t = 17 min 2\d,\d+ s$/.test(e.eixo) && e.marcas[0] === "0" && e.marcas.includes("1,0") && e.marcas.includes("2,0"),
       `2 ms: em ms, de 0 a 2,0: ${e.eixo} | ${e.marcas.join(" ")}`);
    // entre 1 s e 10 s também: "5.990 … 6.010" ms se lia 5,99 ms (o ponto é de milhar)
    const cedo = await pg.evaluate(() => [eixoT(5990, 6010), eixoT(480, 500), fmtTL(5990, 1)].map((x) => (x && x.rot ? x.rot : x)));
    ok(/^ms desde t = 5,990+ s$/.test(cedo[0]) && cedo[1] === null && cedo[2] === "5,990 s", `no segundo 6, o 0 à esquerda e "desde"; antes de 1 s, os ms de sempre: ${JSON.stringify(cedo)}`);
    await pg.mouse.move(caixa.x + caixa.w / 2, caixa.y + caixa.h / 2); await espera(200); e = await estado(pg);
    ok(e.leg[0] === "t" && /^17 min 2\d,\d{6} s$/.test(e.leg[1] || ""), `a leitura do instante em min e s: ${e.leg.slice(0, 2).join(" = ")}`);
    await pg.selectOption("#sel-escala", ""); await espera(400); e = await estado(pg);
    ok(e.xf === null && e.w > 19 && !e.aviso, `toda a tela de novo (${e.w.toFixed(2)} ms; ${e.xf}; ${e.aviso})`);

    // o Medir: os últimos períodos, mesmo com o t₀ de antes (fora da tela); o t₀ travado
    await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "escala");
      Object.assign(p.med, { aberto: true, fourier: true, f0: 50, n: 1, hs: "1, 3", t0: 3408.239 }); p.med.pot.on = false; mudaMed(p, false); });
    await espera(1500); e = await estado(pg);
    ok(!e.erro && e.h1 != null && Math.abs(e.h1 - 100) < 0.01, `o Medir mede os últimos períodos, com o t₀ antigo (3408 ms) fora da tela: h1 = ${e.h1} (${e.erro || "sem erro"})`);
    ok(e.t0trava && /^= 17 min 2\d,\d+ s … 17 min 2\d,\d+ s \(os últimos períodos: acompanha o Run\)$/.test(e.jan) && Math.abs(e.t0 - (e.fimA - 20 + 0.005)) < 0.01, `sem o campo t₀, a janela de agora em min e s: ${e.jan}`);

    // os cursores t: andam com o fim
    await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "escala"); p.el.querySelector('.m-modo[data-k="ct"]').click(); });
    await espera(300); const c0 = await estado(pg);
    await espera(1500); e = await estado(pg);
    ok(c0.ca > c0.mn && c0.cb < c0.mx && Math.abs((e.ca - c0.ca) - (e.fim - c0.fim)) < 1e-6 && e.ca > e.mn && e.cb < e.mx && /A 17 min 2\d,\d+ s/.test(e.curLeit),
       `os cursores andam com o fim (${(e.ca - c0.ca).toFixed(0)} ms) e continuam na tela, com leitura`);

    // o Pausar: tudo fica onde está; desmarcado, volta a andar com a mesma largura
    await pg.selectOption("#sel-escala", "5"); await espera(300);
    await pg.check("#ck-pausar"); await espera(200);
    const p0 = await estado(pg);
    await espera(1500); e = await estado(pg);
    ok(/^ms desde t = 17 min 2\d,\d+ s$/.test(e.eixo) && e.marcas[0] === "0" && e.marcas.includes("5,0"), `pausado, as marcas desde o começo do trecho: ${e.eixo} | ${e.marcas.join(" ")}`);
    ok(Math.abs(e.t0campo - (e.t0 - e.mn)) < 0.0011 && Math.abs(e.t0 - (e.mx - 20 + 0.005)) < 0.01, `pausado, o Medir termina no fim desenhado e o campo t₀ conta do 0 do eixo, sem os ms corridos: ${e.t0campo} ms (t₀ = ${e.t0.toFixed(3)} ms)`);
    const tc = await pg.evaluate(() => { const p = paineis().find((q) => q.u && q.med && q.med.aberto), el = p.el.querySelector(".m-t0"), antes = p.med.t0;
      el.value = "1.5"; el.dispatchEvent(new Event("change")); const v = p.med.t0 - p.u.scales.x.min; p.med.t0 = antes; mudaMed(p, false); return v; });
    ok(Math.abs(tc - 1.5) < 0.0011, `e 1,5 escrito nele é a marca 1,5 do eixo (${tc.toFixed(4)} ms do começo)`);
    ok(e.fixo && e.mn === p0.mn && e.mx === p0.mx && !e.t0trava && e.ca === p0.ca, `com o Pausar, o trecho fica fixo (${e.mn.toFixed(2)} … ${e.mx.toFixed(2)} ms; antes ${p0.mn.toFixed(2)}), o t₀ livre (${!e.t0trava}) e os cursores parados (${e.ca === p0.ca})`);
    await pg.uncheck("#ck-pausar"); await espera(1200); e = await estado(pg);
    ok(!e.fixo && e.xf === 5 && Math.abs(e.mx - e.fim) < 1e-6 && e.fim > p0.fim && e.t0trava && Math.abs((e.mx - e.ca) - (p0.mx - p0.ca)) < 1e-6,
       `desmarcado, volta a andar: 5 ms terminando agora, o Medir sem o campo t₀ de novo e os cursores à mesma distância da borda direita (${(p0.mx - p0.ca).toFixed(2)} ms; ${e.fixo} ${e.xf} ${(e.mx - e.fim).toFixed(3)} ${e.t0trava} ${e.ca.toFixed(1)} em ${e.mn.toFixed(1)}…${e.mx.toFixed(1)})`);

    // com o Gatilho: a escala é a janela dele
    await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "escala"); p.med.aberto = false; mudaMed(p, false);
      p.gat = novoGat({ on: true, fonte: "v_a", borda: "subida", nivel: 5, janela: 0.01, pre: 0.1, modo: "auto", n: 1 }); p.gatRes = null; marcaGat(p); guardaLayout(); criaGrafico(p); });
    await espera(600);
    await pg.selectOption("#sel-escala", "2"); await espera(600); e = await estado(pg);
    ok(e.janelaGat === 0.002, `com o Gatilho, a escala de 2 ms vira a janela dele (${e.janelaGat} s)`);
    // tirar o gatilho, pelo menu: os painéis voltam à escala que havia quando ele entrou, e a janela dele, à que a pessoa pôs
    await pg.evaluate(() => { adicionaPainel({ titulo: "livre", sinais: ["v_a"] }); guardaLayout(); });
    let pgE = pg;                                         // a página das próximas checagens
    const largs = () => pgE.evaluate(() => { const f = (t) => { const p = paineis().find((q) => q.titulo === t), s = p && p.u && p.u.scales.x; return s ? +(s.max - s.min).toPrecision(4) : null; };
      const p = paineis().find((q) => q.titulo === "escala"); return { p: f("escala"), l: f("livre"), sel: $("sel-escala").value, jan: p.gat.janela, on: gatOn(p), pausa: pausado, fixo: !!(xFaixa && !xFaixa.fim), xf: xFaixa && xFaixa.slice() }; });
    const gat = async (v, t = "escala") => { await pgE.evaluate((q) => paineis().find((p) => p.titulo === q).el.querySelector(".b-gat").click(), t); await pgE.setChecked(".menu-gat .g-on", v); await pgE.click(".menu-gat .menu-fecha"); await espera(500); };
    const esc = async (v) => { await pgE.selectOption("#sel-escala", v); await espera(500); };
    const diz = (w) => `${w.p} e ${w.l} ms, a Escala em "${w.sel || "toda a tela"}", a janela ${w.jan * 1e3} ms`;
    let w0, w1, w2;
    await gat(false); w0 = await largs();
    ok(!w0.on && w0.p === 5 && w0.l === 5 && w0.sel === "5" && w0.jan === 0.01, `tirar o gatilho devolve a escala de 5 ms aos dois painéis, e a janela dele: ${diz(w0)}`);
    await esc(""); await gat(true); w0 = await largs(); await esc("1"); w1 = await largs(); await gat(false); w2 = await largs();
    ok(w0.p === 10 && w0.l > 19 && w1.p === 1 && w1.l === 1 && w2.p > 19 && w2.l > 19 && w2.sel === "" && w2.jan === 0.01, `de toda a tela: com o gatilho, 1 ms nos dois; sem ele, ${diz(w2)}`);
    await gat(true); await esc("1"); await esc(""); w1 = await largs(); await gat(false); w2 = await largs();
    ok(w1.p === 20 && w1.l > 19 && w2.p > 19 && w2.jan === 0.01, `com o gatilho, "toda a tela" também vale para a janela dele (${diz(w1)}); sem ele, a janela é a de antes (${w2.jan * 1e3} ms)`);
    await esc("5"); await gat(true); w1 = await largs(); await gat(false); w2 = await largs();
    ok(w1.p === 10 && w1.l === 5 && w2.p === 5 && w2.l === 5, `sem mexer na Escala, tirar o gatilho volta à dela: ${diz(w2)}`);
    // dois gatilhos: a escala volta quando o último sai; e a janela posta no menu é da pessoa, não muda
    await gat(true); await gat(true, "livre"); await esc("2"); await gat(false); w1 = await largs();
    await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "livre"); p.el.querySelector(".b-gat").click(); }); await pg.fill(".menu-gat .g-janela", "7"); await pg.press(".menu-gat .g-janela", "Tab"); await pg.click(".menu-gat .menu-fecha");
    await gat(false, "livre"); w2 = await largs(); const jl = await pg.evaluate(() => paineis().find((q) => q.titulo === "livre").gat.janela);
    ok(w1.p === 2 && w1.l === 2 && w2.p === 5 && w2.l === 5 && Math.abs(jl - 0.007) < 1e-9, `dois gatilhos: com um ainda ligado, fica em ${w1.p} ms; sem nenhum, ${diz(w2)}; a janela posta no menu fica (${jl * 1e3} ms)`);
    // com o Pausar: a tela parada volta a mostrar 5 ms, e o Run segue nela; um trecho escolhido à mão, não
    const pausa = async () => { await pg.evaluate(() => $("ck-pausar").click()); await espera(500); };
    await gat(true); await esc("1"); await pausa(); await gat(false); w1 = await largs(); await pausa(); w2 = await largs();
    ok(w1.pausa && w1.fixo && w1.p === 5 && w1.l === 5 && !w2.pausa && !w2.fixo && w2.p === 5 && w2.l === 5, `pausado, tirar o gatilho mostra ${w1.p} ms da tela parada; desmarcado, ${diz(w2)}`);
    await gat(true); await esc("1"); await pausa(); await pg.evaluate(() => { const l = paineis().find((q) => q.titulo === "livre"), f = l.u.scales.x.max; mudaX(l, [f - 0.6, f - 0.2]); }); await espera(300);
    w0 = await largs(); await gat(false); w1 = await largs(); await pausa(); await esc("5");
    ok(w1.l === 0.4 && w1.p === 0.4 && w1.xf[0] === w0.xf[0], `pausado num trecho escolhido à mão (${w0.l} ms), tirar o gatilho fica nele`);
    // o trecho escolhido na pausa vira a escala ao continuar, mas não é a de antes do gatilho
    const arrasta = () => pg.evaluate(() => { const l = paineis().find((q) => q.titulo === "livre"), f = l.u.scales.x.max; mudaX(l, [f - 0.5, f]); });
    await gat(true); await pausa(); await arrasta(); await pausa(); w0 = await largs(); await gat(false); w1 = await largs();
    await gat(true); await pausa(); await arrasta(); await pausa(); await esc("5"); await gat(false); w2 = await largs();
    ok(w0.l === 0.5 && w1.p === 5 && w1.l === 5 && w2.p === 5 && w2.l === 5, `um trecho de ${w0.l} ms escolhido na pausa: ao tirar o gatilho, a escala de antes dele (${w1.l} ms), também depois de escolher outra (${w2.l} ms)`);
    // pausado, com a tela toda pedida à mão (duplo clique): tirar o gatilho fica nela
    await gat(true); await esc("1"); await pausa(); await pg.evaluate(() => reseta(paineis().find((q) => q.titulo === "livre"))); await espera(300); w0 = await largs(); await gat(false); w1 = await largs(); await pausa(); await esc("5");
    ok(w0.l > 19 && w1.l > 19 && w1.p > 19, `pausado com a tela toda pedida à mão, tirar o gatilho fica nela (${w1.p} e ${w1.l} ms)`);
    // Fixar eixos com o Pausar: os dois painéis voltam juntos à tela toda
    const fixa = () => pg.evaluate(() => $("ck-fixar").click());
    await esc(""); await fixa(); await gat(true); await esc("1"); await pausa(); await gat(false); w1 = await largs(); await pausa(); await fixa(); await esc("5");
    ok(w1.p > 19 && w1.l > 19 && w1.sel === "", `com Fixar eixos e Pausar, tirar o gatilho devolve a tela toda aos dois (${w1.p} e ${w1.l} ms)`);
    // Fixar eixos com o Pausar, e o duplo clique num painel sem gatilho: a tela toda, e ela fica ao tirar o gatilho
    await esc(""); await fixa(); await gat(true); await esc("1"); await pausa(); await pg.evaluate(() => reseta(paineis().find((q) => q.titulo === "livre"))); await espera(300); w0 = await largs(); await gat(false); w1 = await largs(); await pausa(); await fixa(); await esc("5");
    ok(w0.l > 19 && w1.l > 19 && w1.p > 19, `com Fixar eixos e Pausar, o duplo clique mostra a tela toda (${w0.l} ms), e tirar o gatilho fica nela (${w1.p} e ${w1.l} ms)`);
    // a tela de 20 ms com 2 001 amostras: a conta dá 19,999… ou 20,000…1, e "20 ms" não entra e sai da lista
    const cabe = await pg.evaluate(() => [19.99999999999, 20, 20.00000000001].map((L) => [cabeEscala(20, L), cabeEscala(10, L)]));
    ok(cabe.every(([v, d]) => !v && d), `20 ms é a tela toda, com qualquer arredondamento (${JSON.stringify(cabe)})`);
    // solto (o seu próprio tempo) com o gatilho ligado: os outros voltam à escala de antes, e ele também, ao desligar
    const solta = async () => { await pg.evaluate(() => paineis().find((q) => q.titulo === "escala").el.querySelector(".b-solto").click()); await espera(500); };
    await gat(true); await esc("1"); await solta(); w1 = await largs(); await gat(false); w2 = await largs(); await solta();
    ok(w1.p === 1 && w1.l === 5 && w2.p === 5 && w2.l === 5, `soltar o painel com gatilho: o outro volta a ${w1.l} ms, e ele, ao desligar, a ${w2.p} ms`);
    // apagar o painel com gatilho, ou passá-lo para a Rolagem
    await gat(true, "livre"); await esc("1"); await pg.evaluate(() => { const l = paineis().find((q) => q.titulo === "livre"); l.sinais = []; l.el.querySelector(".b-rem").click(); }); await espera(500); w1 = await largs();
    await gat(true); await esc("2"); await pg.evaluate(() => paineis().find((q) => q.titulo === "escala").el.querySelector(".b-banc").click()); await pg.click('.menu-banc [data-b="rolagem"]'); await espera(300);
    await pg.evaluate(() => paineis().find((q) => q.titulo === "escala").el.querySelector(".b-banc").click()); await pg.click('.menu-banc [data-b="janela"]'); await espera(500); w2 = await largs();
    ok(w1.p === 5 && w1.sel === "5" && w2.p === 5 && w2.jan === 0.01 && !w2.on, `apagado o painel com gatilho, ou trocado o modo dele: de volta a ${w1.p} e a ${w2.p} ms`);

    // um painel escondido (a rodada não tem os sinais dele) com o gatilho ligado não segura a escala; e no Comparar, ainda sem gravação escolhida
    pgE = await (await b.newContext({ viewport: { width: 1400, height: 1000 } })).newPage(); pgE.on("pageerror", (x) => erros.push(x.message));
    await pgE.goto(`http://localhost:${PORTA}/maisim/scope/?so=rodada`); await pgE.waitForFunction(() => A && A.dados.t && A.dados.t.length && paineis().some((q) => q.u), null, { timeout: 15000 });
    await pgE.evaluate(() => { const p = paineis().find((q) => q.u); p.titulo = "escala"; p.sinais = ["v_a"]; p.gat = novoGat({ on: false, fonte: "v_a", nivel: 5, janela: 0.01 }); criaGrafico(p);
      adicionaPainel({ titulo: "livre", sinais: ["v_a"] }); adicionaPainel({ titulo: "antigo", sinais: ["v_que_saiu"], gat: { on: true, fonte: "v_que_saiu", janela: 0.02 } }); guardaLayout(); aplicaVisibilidade(); });
    await espera(400); await esc("5"); await gat(true); await esc("1"); await gat(false); w1 = await largs();
    const velho = await pgE.evaluate(() => { const p = paineis().find((q) => q.titulo === "antigo"); return { on: gatOn(p), visto: !!p.el.offsetParent, jan: p.gat.janela }; });
    // um gatilho ligado noutra seção, com uma seção por vez: também não segura, nem muda
    const w3 = await pgE.evaluate(async () => { const quadro_ = () => new Promise((r) => setTimeout(r, 400)), acha = (t) => paineis().find((q) => q.titulo === t), larg = (p) => +(p.u.scales.x.max - p.u.scales.x.min).toFixed(3);
      const era = localStorage.getItem(chaveLayout()), G = { on: false, fonte: "v_a", nivel: 5, janela: 0.01 };
      localStorage.setItem(chaveLayout(), JSON.stringify({ colunas: 2, indice: { aberto: true, unica: true, secao: 1 }, itens: [{ secao: "S1" }, { titulo: "outra", sinais: ["v_a"], gat: Object.assign({}, G, { on: true }) }, { secao: "S2" }, { titulo: "daqui", sinais: ["v_a"], gat: G }, { titulo: "livre", sinais: ["v_a"] }] })); montaTudo();
      indice.secao = grupos().find((g) => g.s && g.s.titulo === "S2").k; desenhaIndice(); aplicaVisibilidade(); await quadro_();
      const esc_ = (v) => { const e = $("sel-escala"); e.value = v; e.onchange({ target: e }); }, gat_ = (v) => { acha("daqui").el.querySelector(".b-gat").click(); const e = document.querySelector(".menu-gat .g-on"); e.checked = v; e.onchange({ target: e }); document.querySelector(".menu-gat .menu-fecha").click(); };
      esc_("5"); await quadro_(); gat_(true); await quadro_(); esc_("1"); await quadro_(); const com = larg(acha("livre")); gat_(false); await quadro_();
      const r = { com, sem: larg(acha("livre")), outra: acha("outra").gat.janela, oculta: acha("outra").el.classList.contains("oculto") }; localStorage.setItem(chaveLayout(), era); montaTudo(); await quadro_(); return r; });
    ok(w3.oculta && w3.com === 1 && w3.sem === 5 && w3.outra === 0.01, `um gatilho ligado noutra seção não segura a escala (${w3.com} → ${w3.sem} ms) nem muda (${w3.outra * 1e3} ms)`);
    await esc("5"); await gat(true); await esc("1"); await pgE.click("#bt-comparar"); await espera(500); await gat(false); w2 = await largs(); await pgE.context().close(); pgE = pg;
    ok(w1.p === 5 && w1.l === 5 && velho.on && !velho.visto && velho.jan === 0.02, `um painel escondido, com o gatilho ligado, não segura a escala (${w1.p} ms) nem muda (${velho.jan * 1e3} ms)`);
    ok(w2.p === 5 && w2.l === 5, `no Comparar, ainda sem gravação escolhida, também volta (${w2.p} e ${w2.l} ms)`);

    // em inglês, o aviso
    await pg.evaluate(() => maisimI18n.muda("en"));
    await pg.waitForFunction(() => A && A.dados.t && A.dados.t.length && paineis().some((q) => q.u), null, { timeout: 15000 });
    await pg.evaluate(() => { const p = paineis().find((q) => q.u); p.titulo = "escala"; p.sinais = ["v_a", "i_a"]; guardaLayout(); criaGrafico(p); });
    await espera(600);
    await pg.selectOption("#sel-escala", "0.2"); await espera(500); e = await estado(pg);
    ok(/^µs from t = 17 min \d\d\.\d{6} s$/.test(e.eixo), `em inglês, o eixo: ${e.eixo}`);
    ok(e.aviso === "10 µs sampling: only 20 samples at this scale; for more detail, lower \"Scope sample every\" in the simulation parameters" && e.opcoes[0].startsWith("the whole screen"),
       `em inglês: ${e.aviso}`);
    await pg.evaluate(() => maisimI18n.muda("pt"));
    publicando = false; await pubs;

    // fora do Run (uma rodada com fim): o zoom é um trecho fixo, e o seletor some
    await pub({ tipo: "fim" });
    await pub({ tipo: "inicio", meta: { planta: "rodada-teste", rotulo: "com_fim", dt: DT } });
    k = 0; const q = quadro(); await pub({ tipo: "dados", lote: q.lote }); await pub({ tipo: "fim" });
    await pg.waitForFunction(() => A && A.meta && A.meta.rotulo === "com_fim" && A.dados.t && A.dados.t.length && paineis().some((p) => p.u), null, { timeout: 15000 });
    await espera(600);
    await pg.evaluate(() => { const p = paineis().find((x) => x.u); mudaX(p, [4.3, 8.6]); });
    await espera(300);
    e = await pg.evaluate(() => ({ xf: xFaixa && xFaixa.slice(), fim: !!(xFaixa && xFaixa.fim), lb: !$("lb-escala").hidden }));
    ok(e.xf && e.xf[0] === 4.3 && e.xf[1] === 8.6 && !e.fim && !e.lb, `numa rodada com fim, o zoom é o trecho pedido (${e.xf}) e o seletor Escala some`);

    ok(!erros.length, `sem erro na página ${erros.slice(0, 2).join(" | ")}`);
  } catch (e) { ok(false, "exceção: " + e.stack); }
  finally {
    publicando = false;
    if (b) await b.close();
    if (scope) scope.kill();
    console.log(falhas ? `\n${falhas} FALHA(S)` : "\ntodos OK");
    process.exit(falhas ? 1 : 0);
  }
})();
