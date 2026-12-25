// a escala de tempo do Run no Scope (scope.js: runVivo, escalaRun, noFim, o Medir dos últimos períodos, os cursores que andam,
// o Pausar), com um servidor do scope só deste teste (numa porta livre; a página servida por ele) e uma bancada publicada como
// o simu publica: v = 5 + 100·sen(2π·50·t) e i = 10·sen(2π·50·t − 30°), Δt = 10 µs, a janela de 2 000 amostras (20 ms), um
// quadro a cada 0,25 s, cada um 20 ms adiante (Marcelo, 21/12: o buck no Run, o zoom ficava vazio e o Medir "sem amostras na
// janela"; "no modo run não seria zoom, seria escala de tempo"). Confere: arrastar no gráfico vira a escala 1-2-5 mais perto,
// que termina sempre agora e continua com o gráfico cheio quadros depois; Ctrl + roda passa à escala vizinha; o seletor
// Escala do cabeçalho (só no Run) tem as que cabem na tela e muda os painéis; numa escala com poucas amostras, o aviso de
// diminuir a amostra; o Medir mede os últimos períodos (h1 = 100) mesmo com o t₀ antigo, e o t₀ fica travado; os cursores
// andam com o fim; o Pausar prende tudo onde está (o trecho fixo, o t₀ livre) e, desmarcado, volta a andar; com o Gatilho, a
// escala é a janela dele; fora do Run (uma rodada com fim), o zoom continua um trecho fixo e o seletor some; em inglês, o aviso.
// O Run começa em 17 min 28 s (Marcelo, 21/12: o eixo dizia "1.048.479,2" ms; "tem que mostrar 1 min, 1 hora"): as marcas
// contam do agora (… −1, 0) na unidade da largura, o título diz o agora em min e s, a leitura do instante, o Medir e os
// cursores também; pausado, do começo do trecho (0, 1 …); em inglês, com ponto.
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const http = require("http"), net = require("net"), path = require("path");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const RAIZ = path.resolve(__dirname, "../../..");
const livre = () => new Promise((feito) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => feito(p)); }); });
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
let PORTA, rodada = null;
const pub = (obj) => new Promise((feito, erro) => {
  if (obj.tipo !== "inicio") obj = Object.assign({ rodada }, obj);
  const d = Buffer.from(JSON.stringify(obj));
  const r = http.request({ host: "127.0.0.1", port: PORTA, path: "/maisim/scope/publicar", method: "POST", headers: { "Content-Type": "application/json", "Content-Length": d.length } },
    (res) => { let b = ""; res.on("data", (x) => { b += x; }); res.on("end", () => { if (obj.tipo === "inicio") rodada = JSON.parse(b).rodada; feito(res.statusCode); }); });
  r.on("error", erro); r.end(d);
});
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
    await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "escala"); p.gat = novoGat({ on: false }); marcaGat(p); guardaLayout(); criaGrafico(p); });

    // em inglês, o aviso
    await pg.evaluate(() => maisimI18n.muda("en"));
    await pg.waitForFunction(() => A && A.dados.t && A.dados.t.length && paineis().some((q) => q.u), null, { timeout: 15000 });
    await pg.evaluate(() => { const p = paineis().find((q) => q.u); p.titulo = "escala"; p.sinais = ["v_a", "i_a"]; guardaLayout(); criaGrafico(p); });
    await espera(600);
    await pg.selectOption("#sel-escala", "0.2"); await espera(500); e = await estado(pg);
    ok(/^µs from t = 17 min 2\d\.\d{6} s$/.test(e.eixo), `em inglês, o eixo: ${e.eixo}`);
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
