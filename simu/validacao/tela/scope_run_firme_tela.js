// o Scope de um Run, no uso de verdade (a revisão de 22/12), com um servidor do scope só deste teste e uma bancada publicada
// como o simu publica: v = 5 + 100·sen(2π·50·t) e i = 10·sen(2π·50·t − 30°), Δt = 10 µs, a janela de 4 000 amostras (40 ms),
// um quadro a cada 0,2 s, cada um 20 ms adiante, começando em 17 min 28 s. Confere:
// - o Pausar segura os dados da tela: segundos depois, o Medir ainda mede o trecho pausado, com outro n; desmarcado, o agora;
// - o Único capturado: o Medir continua a medir o disparo com a janela do Run já longe dele; e no Auto a tabela não pisca erro;
// - arrastar um cursor com o Run andando o deixa debaixo do mouse; Fixar eixos fixa a vertical, e o gráfico continua cheio;
// - um painel solto com uma escala continua no fim; o XY com a janela "o zoom dos painéis ligados" também;
// - as marcas do eixo em passos de 0,25; as da Rolagem de 10 em 10 s depois de 1 h; o instante do disparo e o PNG em min e s;
// - o seletor Escala: parado com o Pausar, e nunca menos de duas amostras; o recado da captura fica na linha de estado;
// - no fim do Run, o zoom volta a ser um trecho fixo; uma conexão recusada (CLOSED) volta sozinha; a rodada seguinte, com fim:
//   o t₀ e os cursores do Run voltam para dentro dela, o Pausar sai e o aviso da escala some;
// - o Único com o disparo entre dois quadros: armando, armado, capturado; o Medir nas amostras da captura; a janela grande avisa;
// - numa gravação, o gatilho ligado com o Pausar marcado desenha; no celular, dois dedos num gatilho dão zoom nele, não no tempo.
const { chromium } = require("playwright");
const { insiste } = require("./_conexao");
const { spawn, execFileSync } = require("child_process");
const fs = require("fs"), http = require("http"), net = require("net"), os = require("os"), path = require("path");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const RAIZ = path.resolve(__dirname, "../../..");
const livre = () => new Promise((feito) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => feito(p)); }); });
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
let PORTA, rodada = null, atentos = [], vigiando = [];
const pub = (obj) => insiste(() => new Promise((feito, erro) => {
  if (obj.tipo !== "inicio") obj = Object.assign({ rodada }, obj);
  const d = Buffer.from(JSON.stringify(obj));
  const r = http.request({ host: "127.0.0.1", port: PORTA, path: "/maisim/scope/publicar", method: "POST", headers: { "Content-Type": "application/json", "Content-Length": d.length } },
    (res) => { let b = ""; res.on("data", (x) => { b += x; }); res.on("end", () => { const j = JSON.parse(b || "{}"); if (obj.tipo === "inicio") rodada = j.rodada; atentos = j.atentos || []; feito(res.statusCode); }); });
  r.on("error", erro); r.end(d);
}));
const J = 4000, DT = 1e-5, T0 = 1048, META = { planta: "gecko-maisim", rotulo: "run_firme", dt: DT, bancada: { janela: J } };
let k = 0, publicando = false;
const amostras = (i0, n, t0 = T0) => { const t = [], v = [], c = []; for (let i = 0; i < n; i++) { const tt = t0 + (i0 + i) * DT, w = 2 * Math.PI * 50 * tt;
  t.push(+tt.toFixed(8)); v.push(+(5 + 100 * Math.sin(w)).toFixed(6)); c.push(+(10 * Math.sin(w - Math.PI / 6)).toFixed(6)); } return { t, v_a: v, i_a: c }; };
async function publica() { publicando = true; while (publicando) { await pub({ tipo: "quadro", lote: amostras(k * J / 2, J) }); k++; await pub({ tipo: "bancada", t: T0 + k * J / 2 * DT, atual: { v_a: 5 }, vigiando }); await espera(200); } }
// o painel "p": o que está desenhado, o Medir (o pico de v em 50 Hz ou o erro) e os cursores
const estado = (pg) => pg.evaluate(() => {
  const p = paineis().find((q) => q.titulo === "p"), u = p.u, x = u.data[0] || [], mn = u.scales.x.min, mx = u.scales.x.max, r = (p.medRes || [])[0], [ca, cb] = curDe(p);
  return { mn, mx, w: mx - mn, dentro: x.filter((t) => t >= mn && t <= mx).length, fim: x[x.length - 1], fimA: fimTela(A), ymin: u.scales.y.min, ymax: u.scales.y.max,
    h1: r && r.r.harm ? r.r.harm[0][0] : null, erro: r ? r.r.erro || null : "sem medição", ca, cb, t0: p.med.t0, xf: xFaixa ? xFaixa.slice() : null, xfim: !!(xFaixa && xFaixa.fim),
    td: disparoMed(p, A), gat: p.gatTexto || "", st: $("status").textContent, pausado: $("ck-pausar").checked, lb: !$("lb-escala").hidden, aviso: $("escala-aviso").textContent };
});
const poe = (pg, extra) => pg.evaluate((extra) => { const p = paineis().find((q) => q.titulo === "p"); p.gat = novoGat(extra || { on: false }); p.gatRes = null; p.gatCongelado = false; marcaGat(p); criaGrafico(p); }, extra);
const med = (pg, m) => pg.evaluate((m) => { const p = paineis().find((q) => q.titulo === "p"); Object.assign(p.med, m); p.med.pot.on = false; mudaMed(p, false); }, m);

(async () => {
  let b, scope; const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "maisim_run_firme_"));
  try {
    fs.mkdirSync(path.join(TMP, "rodadas", "g"), { recursive: true });
    execFileSync(process.env.MAISIM_PYTHON || "python3", ["-c", `import numpy as np, json, sys
t = np.arange(0, 10001) * 1e-5
meta = {"planta": "gecko-maisim", "rotulo": "grav", "modelo": "grav.ipes", "dt": 1e-5, "Ts": 1e-5, "n_fino": 1, "tfim": 0.1, "acionamentos": []}
np.savez(sys.argv[1], meta=np.array(json.dumps(meta)), t=t, v_a=5 + 100*np.sin(2*np.pi*50*t), i_a=10*np.sin(2*np.pi*50*t - np.pi/6))`, path.join(TMP, "rodadas", "g", "scope_g.npz")]);
    PORTA = await livre();
    scope = spawn(process.env.MAISIM_PYTHON || "python3", [path.join(RAIZ, "scope/servidor.py"), "--porta", String(PORTA)],
      { env: Object.assign({}, process.env, { MAISIM_ONLINE: "0", MAISIM_DADOS: TMP, MAISIM_RODADAS: path.join(TMP, "rodadas") }), stdio: "ignore" });
    for (let i = 0; i < 100; i++) { try { await pub({ tipo: "inicio", meta: META }); break; } catch (e) { await espera(200); } }
    ok(rodada, `o scope deste teste no ar (porta ${PORTA}), o Run publicado`);
    let pubs = publica();
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 1000 } }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    const URL0 = `http://localhost:${PORTA}/maisim/scope/`, comDados = () => A && A.dados.t && A.dados.t.length && [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u);
    await pg.goto(URL0); await pg.waitForFunction(comDados, null, { timeout: 30000 });
    await pg.evaluate(() => { const p = paineis().find((q) => q.u); p.titulo = "p"; p.sinais = ["v_a", "i_a"]; p.gat = novoGat({ on: false }); marcaGat(p); guardaLayout(); criaGrafico(p); });
    await med(pg, { aberto: true, fourier: true, f0: 50, n: 1, hs: "1" }); await espera(700);
    let e = await estado(pg), e0;

    // o Pausar segura os dados
    // (pausado quando já chegou uma tela mais nova que a desenhada: a que fica desenhada é a dos dados, e o Medir lê a mesma)
    const pausa = await pg.evaluate(() => new Promise((feito) => { const ini = performance.now(), p = paineis().find((q) => q.titulo === "p"), fimU = () => { const x = p.u.data[0]; return x[x.length - 1]; };
      const v = setInterval(() => { const atras = redesenhoPendente && fimTela(A) - fimU() > 1; if (!atras && performance.now() - ini < 8000) return;
        clearInterval(v); const antes = fimU(); $("ck-pausar").click(); setTimeout(() => feito({ atras, antes, desenhado: fimU(), dados: fimTela(A), fimMed: p.med.t0 + p.med.n * 1e3 / p.med.f0 }), 30); }, 3); }));
    ok(pausa.atras && Math.abs(pausa.desenhado - pausa.dados) < 1e-6 && Math.abs(pausa.fimMed - pausa.dados) < 0.02,
       `pausar com uma tela mais nova ainda por desenhar: ela aparece na hora, e o Medir é dela (desenhado até ${pausa.desenhado.toFixed(2)} ms, dados até ${pausa.dados.toFixed(2)}, Medir até ${pausa.fimMed.toFixed(2)}; antes ${pausa.antes.toFixed(2)})`);
    await espera(200); e0 = await estado(pg);
    await espera(1800);
    await med(pg, { n: 2, t0: e0.fim - 40 + 0.005 }); await espera(200); e = await estado(pg);
    ok(!e.erro && Math.abs(e.h1 - 100) < 0.01 && e.fimA === e0.fimA && e.mx === e0.mx, `pausado há 2 s, o Medir ainda mede o trecho da tela, agora com 2 períodos: h1 = ${e.h1} (${e.erro || "sem erro"}); os dados até ${e.fimA} ms (antes ${e0.fimA})`);
    const sel = await pg.evaluate(() => $("sel-escala").disabled);
    await pg.uncheck("#ck-pausar"); await espera(800); e = await estado(pg);
    ok(sel && e.fim > e0.fim + 100 && !e.erro && !(await pg.evaluate(() => $("sel-escala").disabled)), `o seletor Escala parado com o Pausar; desmarcado, tudo volta ao agora (${(e.fim - e0.fim).toFixed(0)} ms adiante)`);
    // pausado, abrir uma gravação (noutra aba): a Pausa sai (desmarcar depois punha as curvas do Run na gravação), e o Ao vivo volta
    const pg3 = await ctx.newPage(); pg3.on("pageerror", (er) => erros.push(er.message)); await pg3.goto(URL0); await pg3.waitForFunction(comDados, null, { timeout: 15000 });
    await pg3.check("#ck-pausar"); const troca = await pg3.evaluate(() => { const preso = !!guardado; entraComparar("carregar"); A = { meta: {}, dados: { t: [0, 1], x: [5, 5] } };
      const ck = $("ck-pausar"), marcado = ck.checked; ck.checked = false; ck.onchange({ target: ck }); return { preso, marcado, t: A.dados.t.length }; });
    ok(troca.preso && !troca.marcado && troca.t === 2, `pausado, abrir uma gravação solta a Pausa, e a gravação fica com os dados dela: ${JSON.stringify(troca)}`);
    await pg3.click("#bt-vivo"); await pg3.waitForFunction(comDados, null, { timeout: 15000 }); await pg3.check("#ck-pausar"); await pg3.click("#bt-vivo"); await espera(100);
    ok(!(await pg3.evaluate(() => $("ck-pausar").checked || !!guardado)), "e o Ao vivo também começa sem a Pausa"); await pg3.close();

    // arrastar um cursor com o Run andando
    await med(pg, { n: 1 });
    await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "p"); p.el.querySelector('.m-modo[data-k="ct"]').click(); }); await espera(300);
    const pos = () => pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "p"), r = p.u.over.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height, a: p.u.valToPos(curDe(p)[0], "x"), b: p.u.valToPos(curDe(p)[1], "x") }; });
    let q = await pos(); const b0 = q.b;
    await pg.mouse.move(q.x + q.a, q.y + q.h / 2); await pg.mouse.down();
    for (let i = 1; i <= 8; i++) { await pg.mouse.move(q.x + q.a - 10 * i, q.y + q.h / 2); await espera(150); }
    const c1 = await pos(); await pg.mouse.up(); await espera(700); const c2 = await pos();
    ok(Math.abs(c1.a - (q.a - 80)) < 2 && Math.abs(c2.a - (q.a - 80)) < 2 && Math.abs(c2.b - b0) < 2,
       `o cursor A arrastado 80 px com o Run andando fica debaixo do mouse, e o B onde estava: A ${q.a.toFixed(0)} → ${c1.a.toFixed(0)} → ${c2.a.toFixed(0)}, B ${b0.toFixed(0)} → ${c2.b.toFixed(0)} px`);
    // o PNG: os cursores em min e s
    const png = await pg.evaluate(() => { const p = paineis().find((x) => x.titulo === "p"), f = CanvasRenderingContext2D.prototype.fillText, txt = [];
      CanvasRenderingContext2D.prototype.fillText = function (s) { txt.push(String(s)); return f.apply(this, arguments); }; try { canvasPainel(p); } finally { CanvasRenderingContext2D.prototype.fillText = f; } return txt.find((s) => /^A .*Δt/.test(s)) || ""; });
    ok(/^A 17 min \d\d,\d+ s · B 17 min/.test(png), `no PNG, os cursores em min e s: ${png}`);

    // Fixar eixos: a vertical
    await pg.check("#ck-fixar"); await espera(200); e0 = await estado(pg); await espera(1300); e = await estado(pg);
    ok(e.fim > e0.fim + 60 && e.dentro > 3000 && e.ymin === e0.ymin && e.ymax === e0.ymax, `Fixar eixos num Run: o tempo segue (${e.dentro} amostras à vista) e a vertical fica`);
    await pg.uncheck("#ck-fixar");

    // um painel solto com a escala do Run; o XY com a janela do zoom
    await pg.evaluate(() => mudaX(paineis().find((x) => x.titulo === "p"), [0, 10]));
    await pg.evaluate(() => { paineis().find((x) => x.titulo === "p").el.querySelector(".b-solto").click(); adicionaPainel({ titulo: "xy", xy: { modo: "livre", x: "v_a", y: "i_a", jan: { tipo: "zoom", n: 1, f0: 50 } } }); });
    await espera(1200); e = await estado(pg);
    const nxy = await pg.evaluate(() => { const p = paineis().find((x) => x.xy), cv = (p.curvas || [])[0]; return cv ? cv.x.length : 0; });
    ok(Math.abs(e.w - 10) < 1e-6 && Math.abs(e.mx - e.fim) < 1e-6 && e.dentro > 900, `solto com a escala de 10 ms, o painel continua no fim: ${e.dentro} amostras à vista`);
    ok(nxy >= 999 && nxy <= 1002, `o XY com "o zoom dos painéis ligados": os 10 ms do fim (${nxy} pontos)`);
    await pg.evaluate(() => { const p = paineis().find((x) => x.xy); if (p.u) p.u.destroy(); p.u = null; p.el.remove(); itens = itens.filter((x) => x !== p); paineis().find((x) => x.titulo === "p").el.querySelector(".b-solto").click(); });

    // as marcas; o seletor com menos de duas amostras; o recado da captura
    const m = await pg.evaluate(() => { const p = paineis().find((x) => x.titulo === "p"), B0 = p.eixoT.base;
      const f = escalaRun(0.003); return { a: p.u.axes[0].values(p.u, [B0, B0 + 0.25, B0 + 0.5, B0 + 2.5]), r: typeof fmtMarca === "function" ? [3600, 3610, 3620].map((s) => fmtMarca(s, 10)) : [3600, 3610, 3620].map(fmtDur), w: f && +(f[1] - f[0]).toPrecision(6) }; });
    ok(m.a.join(" ") === "0 0,25 0,50 2,50", `marcas de 0,25 em 0,25: ${m.a.join(" ")}`);
    ok(new Set(m.r).size === 3, `a Rolagem depois de 1 h, de 10 em 10 s: ${m.r.join(" | ")}`);
    ok(m.w === 0.02, `a escala não desce de duas amostras (Δt = 10 µs): ${m.w} ms`);
    await pg.evaluate(async () => { const f = window.fetch; window.fetch = (u, o) => (String(u).endsWith("/editor/captura") ? Promise.resolve(new Response(JSON.stringify({ arq: "x.npz", captura: 3, t: 5 }))) : f(u, o)); try { await capturaTela(); } finally { window.fetch = f; } });
    await espera(1500); e = await estado(pg);
    ok(/captura 3 gravada/.test(e.st), `o recado da captura ainda na linha de estado 1,5 s depois: ${e.st.slice(0, 70)}`);

    // o gatilho e o Medir: Auto sem piscar; Único capturado
    const G = { on: true, fonte: "v_a", borda: "subida", nivel: 5, janela: 0.02, pre: 0.1, modo: "auto", n: 1 };
    await med(pg, { tg: 0, n: 1, cur: { on: false, a: null, b: null } }); await poe(pg, G);
    await pg.waitForFunction(() => { const p = paineis().find((x) => x.titulo === "p"), r = (p.medRes || [])[0]; return r && !r.r.erro; }, null, { timeout: 8000 }).catch(() => {});
    let ruins = 0, ult = ""; for (let i = 0; i < 40; i++) { e = await estado(pg); if (e.erro || Math.abs(e.h1 - 100) > 0.01) { ruins++; ult = e.erro || e.h1; } await espera(60); }
    ok(ruins === 0, `Auto com o Medir: 40 leituras em 2,4 s, ${ruins} sem o número (${ult})`);
    ok(/disparou em t = 17 min \d\d,\d+ s/.test(e.gat), `o instante do disparo em min e s: ${e.gat.slice(0, 90)}`);
    await pg.evaluate(() => paineis().find((x) => x.titulo === "p").el.querySelector('.g-modos button[data-m="unico"]').click());
    await pg.waitForFunction(() => paineis().find((x) => x.titulo === "p").gatCongelado, null, { timeout: 8000 }); await espera(2500);
    await med(pg, { tg: 1 }); await espera(300); e = await estado(pg);
    ok(!e.erro && Math.abs(e.h1 - 100) < 0.01 && e.td * 1e3 < e.fim + 1e9, `Único capturado há 2,5 s, com outro t₀: o Medir ainda mede o disparo: h1 = ${e.h1} (${e.erro || "sem erro"})`);
    await poe(pg, null); await espera(500);

    // a conexão recusada volta sozinha
    await pg.evaluate(() => { window._es = fonteEventos; fonteEventos.close(); fonteEventos.onerror(); }); await espera(2800);
    ok(await pg.evaluate(() => !!fonteEventos && fonteEventos !== window._es && fonteEventos.readyState === 1), "uma conexão que o navegador desistiu de refazer (CLOSED) volta sozinha");

    // o fim do Run: o zoom é um trecho
    await med(pg, { cur: { on: true, a: null, b: null } }); await pg.evaluate(() => { const p = paineis().find((x) => x.titulo === "p"); p.med.cur.on = false; p.el.querySelector('.m-modo[data-k="ct"]').click(); });
    await pg.selectOption("#sel-escala", "10"); await espera(600);
    publicando = false; await pubs; await pub({ tipo: "fim" }); await espera(900); e = await estado(pg);
    const alvo = [e.fim - 33.3, e.fim - 26.6]; await pg.evaluate((f) => mudaX(paineis().find((x) => x.titulo === "p"), f), alvo); await espera(300); const e2 = await estado(pg);
    ok(!e.xfim && Math.abs(e.w - 10) < 1e-6 && Math.abs(e.mx - e.fim) < 1e-6 && !e.erro && e2.mn === alvo[0] && e2.mx === alvo[1], `terminado, a escala de 10 ms fica no fim (${e.dentro} amostras) e o zoom é o trecho pedido, sem virar escala (${e2.w.toFixed(2)} ms; ${e.xfim}, ${e.erro || "sem erro"}, ${(e.mx - e.fim).toFixed(6)}, ${(e2.mn - alvo[0]).toExponential(1)}, ${(e2.mx - alvo[1]).toExponential(1)})`);
    await pg.evaluate(() => guardaLayout());

    // a rodada seguinte, com fim, com o Pausar marcado: o t₀ e os cursores de 17 min voltam para dentro
    await pg.check("#ck-pausar");
    await pub({ tipo: "inicio", meta: { planta: "gecko-maisim", rotulo: "com_fim", dt: DT } }); await pub({ tipo: "dados", lote: amostras(0, 4001, 0) }); await pub({ tipo: "fim" });
    await pg.waitForFunction(() => A && A.meta.rotulo === "com_fim" && paineis().some((p) => p.u), null, { timeout: 6000 }).catch(() => {});
    await espera(900); e = await pg.evaluate(() => { const p = paineis().find((x) => x.u && x.med && x.med.aberto) || paineis().find((x) => x.med); const r = (p.medRes || [])[0], C = p.med.cur;
      return { u: !!p.u, t0: p.med.t0, erro: r ? r.r.erro || null : "sem medição", h1: r && r.r.harm ? r.r.harm[0][0] : null, a: C.a, b: C.b, on: C.on, pausado: $("ck-pausar").checked, lb: !$("lb-escala").hidden, aviso: $("escala-aviso").textContent }; });
    ok(e.u && !e.pausado && !e.lb && !e.aviso, `a rodada seguinte aparece mesmo com o Pausar marcado na anterior (ele sai), sem o seletor e o aviso da escala`);
    ok(!e.erro && Math.abs(e.h1 - 100) < 0.05 && e.t0 >= 0 && e.t0 < 40 && e.on && e.a >= 0 && e.a <= 40 && e.b >= 0 && e.b <= 40, `o t₀ (${e.t0}) e os cursores (${e.a && e.a.toFixed(1)}, ${e.b && e.b.toFixed(1)}) do Run voltam para dentro da rodada: h1 = ${e.h1} (${e.erro || "sem erro"})`);

    // numa gravação, o gatilho com o Pausar marcado
    await pg.click("#bt-carregar"); await espera(500);
    await pg.evaluate(async () => { await listaRodadas(); const s = $("sel-a"); s.value = [...s.options].map((o) => o.value).find((v) => v.includes("scope_g")); await carregaEscolhidas(); });
    await espera(600); await pg.check("#ck-pausar");
    await pg.evaluate((G) => { const p = paineis().find((x) => x.u); p.sinais = ["v_a", "i_a"]; p.gat = novoGat(G); p.gatRes = null; marcaGat(p); criaGrafico(p); }, G);
    await pg.waitForFunction(() => paineis().some((x) => x.gat && x.gat.on && x.gatRes && x.gatTexto), null, { timeout: 6000 }).catch(() => {});
    const g = await pg.evaluate(() => { const p = paineis().find((x) => x.gat && x.gat.on); return { r: !!(p.gatRes && p.gatRes.A), t: p.gatTexto }; });
    ok(g.r && /disparo 1? ?\d* de \d+/.test(g.t), `numa gravação, o gatilho ligado com o Pausar marcado desenha: ${g.t}`);

    // o Único com o disparo entre dois quadros: a página espera a vigia do Run, mostra a captura e o Medir mede as amostras dela
    await pub({ tipo: "inicio", meta: Object.assign({}, META, { rotulo: "run_vigia" }) }); pubs = publica();
    const pv = await ctx.newPage(); pv.on("pageerror", (x) => erros.push(x.message));
    await pv.goto(URL0); await pv.waitForFunction(comDados, null, { timeout: 15000 });
    await pv.evaluate(() => { const p = paineis().find((x) => x.u); p.titulo = "p"; p.sinais = ["v_a", "i_a"]; p.med.aberto = false; });
    const V = { on: true, fonte: "v_a", borda: "subida", nivel: 500, hist: 1, janela: 0.05, pre: 0.2, modo: "auto" };
    await poe(pv, V); await espera(300); await pv.locator('.g-modos button[data-m="unico"]').first().click();
    const diz = (re) => pv.waitForFunction((re) => new RegExp(re).test(document.querySelector(".cartao .g-estado").textContent), re, { timeout: 6000 }).then(() => true, () => false);
    const d1 = await diz("armando"); let id;
    for (let i = 0; i < 25 && !id; i++) { await espera(100); id = (atentos.find((x) => x.nivel === 500) || {}).id; }   // vem na resposta de um envio do Run
    vigiando = [id]; const d2 = await diz("armado: esperando");
    const n = 6000, B64 = (v) => Buffer.from(Float64Array.from(v).buffer).toString("base64"), L = amostras(5e6, n), td = L.t[1500];   // 60 ms, o disparo a 15 ms
    L.v_a = L.v_a.map((x, i) => (i > 1500 ? x + 1000 : x));
    await pub({ tipo: "disparo", id, t: td, lote: { t: B64(L.t), v_a: B64(L.v_a), i_a: B64(L.i_a) } }); const d3 = await diz("capturado em");
    e = await estado(pv); ok(id && d1 && d2 && d3 && Math.abs(e.mn + 10) < 0.1 && Math.abs(e.mx - 40) < 0.1, `o Único espera a vigia do Run (armando → armado) e mostra o disparo que nunca passou na tela (${e.mn} a ${e.mx} ms) ${id} ${d1} ${d2} ${d3}`);
    await med(pv, { aberto: true, fourier: true, f0: 50, n: 1, hs: "1", tg: 5 });
    const m1 = await pv.waitForFunction(() => { const p = paineis().find((q) => q.titulo === "p"), r = (p.medRes || [])[0]; return r && r.r.harm && Math.abs(r.r.harm[0][0] - 100) < 0.05; }, null, { timeout: 6000 }).then(() => true, () => false);
    e = await estado(pv); ok(m1, `o Medir nas amostras da captura (o Run já está longe): h1 = ${e.h1} (${e.erro || "sem erro"})`);
    // outro sinal no painel congelado: a linha dele é medida; e, com o Pausar, o Medir fechado e aberto de novo também
    await pv.evaluate(() => { const p = paineis().find((q) => q.titulo === "p"); p.med.sinais = null; p.sinais = ["i_a"]; criaGrafico(p); }); await espera(900);
    let eSo = await estado(pv);
    await pv.evaluate(() => { const p = paineis().find((q) => q.titulo === "p"); p.sinais = ["v_a", "i_a"]; p.gatMed = null; criaGrafico(p); }); await med(pv, { aberto: false });
    await pv.check("#ck-pausar"); await espera(300); await med(pv, { aberto: true }); await espera(700); const ePausa = await estado(pv);
    ok(Math.abs(eSo.h1 - 10) < 0.05 && Math.abs(ePausa.h1 - 100) < 0.05, `a captura: outro sinal no painel é medido (h1 = ${eSo.h1}), e com o Pausar o Medir a lê (h1 = ${ePausa.h1} ${ePausa.erro || ""})`);
    await pv.uncheck("#ck-pausar");
    // armado e com o Pausar: a página renova o pedido, para o Run seguir vigiando
    await poe(pv, Object.assign({}, V, { nivel: 700 })); await espera(300); await pv.locator('.g-modos button[data-m="unico"]').first().click(); await espera(900);
    await pv.check("#ck-pausar"); await espera(500); let pedidos = 0; pv.on("request", (q) => { pedidos += /gatilho\?.*nivel=700/.test(q.url()); }); await espera(8500);
    ok(pedidos >= 1 && pedidos <= 4 && atentos.some((x) => x.nivel === 700), `armado com o Pausar marcado, o pedido é renovado (${pedidos} em 8,5 s)`);
    await pv.uncheck("#ck-pausar");
    await poe(pv, Object.assign({}, V, { janela: 3 })); await espera(300); await pv.locator('.g-modos button[data-m="unico"]').first().click();
    ok(await diz("grande demais"), "a janela que o Run não consegue vigiar avisa");
    await pv.close(); publicando = false; vigiando = []; await pubs;

    // no celular: dois dedos num painel com gatilho
    const pm = await ctx.newPage(); pm.on("pageerror", (x) => erros.push(x.message));
    await pub({ tipo: "inicio", meta: Object.assign({}, META, { rotulo: "run_celular" }) }); pubs = publica();
    await pm.goto(URL0 + "?movel=1"); await pm.waitForFunction(comDados, null, { timeout: 15000 });
    await pm.evaluate((G) => { const p = paineis().find((x) => x.u); p.titulo = "p"; p.sinais = ["v_a", "i_a"]; p.gat = novoGat(G); p.gatRes = null; marcaGat(p); criaGrafico(p); }, G);
    await espera(900);
    const z = await pm.evaluate(() => { const p = paineis().find((x) => x.titulo === "p"), o = p.u.over, r = o.getBoundingClientRect(), w = p.u.scales.x.max - p.u.scales.x.min;
      const ev = (t, id, x) => o.dispatchEvent(new PointerEvent(t, { pointerId: id, pointerType: "touch", clientX: r.left + x, clientY: r.top + 20, bubbles: true }));
      ev("pointerdown", 1, r.width * 0.4); ev("pointerdown", 2, r.width * 0.6); ev("pointermove", 1, r.width * 0.3); ev("pointermove", 2, r.width * 0.7); ev("pointerup", 1, r.width * 0.3); ev("pointerup", 2, r.width * 0.7);
      return { gz: p.gatZoom && p.gatZoom[1] - p.gatZoom[0], w, xf: xFaixa }; });
    ok(z.gz && Math.abs(z.gz - z.w / 2) < 0.05 * z.w && !z.xf, `no celular, dois dedos num gatilho dão zoom nele (${z.w} → ${z.gz} ms), não na escala do Run`);
    publicando = false; await pubs;

    ok(!erros.length, `sem erro na página ${erros.slice(0, 2).join(" | ")}`);
  } catch (e) { ok(false, "exceção: " + e.stack); }
  finally {
    publicando = false;
    if (b) await b.close();
    if (scope) scope.kill();
    fs.rmSync(TMP, { recursive: true, force: true });
    console.log(falhas ? `\n${falhas} FALHA(S)` : "\ntodos OK");
    process.exit(falhas ? 1 : 0);
  }
})();
