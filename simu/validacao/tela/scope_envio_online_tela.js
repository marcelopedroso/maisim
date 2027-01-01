// a página do Scope com o Run no MaiSim online (scope.js: o evento "tela", A.reduzida, o Medir e o ritmo do gatilho), com um
// servidor do scope só deste teste (MAISIM_ONLINE=1, numa porta livre; a página servida por ele) e uma bancada publicada
// como o simu publica: v = 5 + 100·sen(2π·50·t) e i = 10·sen(2π·50·t − 30°), Δt = 10 µs, a janela de 20 000 amostras (0,2 s), um quadro a cada 0,25 s.
// Confere: andando, a tela chega reduzida (o mín. e o máx. de cada coluna) e a linha de estado diz isso; o Medir diz para
// pausar (não mede a envoltória como se fossem amostras); parada, a tela inteira chega, o estado volta ao de sempre e o Medir
// mede (h1 = 100); andando de novo, reduzida de novo; o gatilho com 16 varreduras (10 disparos na janela, 2 sinais: ~100 kB por pedido) fica no orçamento da
// página (~32 KiB/s), e ainda atualiza; em inglês, o aviso do Medir. O painel XY (i × v): andando, a tela reduzida não serve
// a ele (o mín. e o máx. de cada coluna vêm de instantes diferentes em cada sinal: a elipse virava um polígono de cantos, até
// ~5 % fora dela); ele pede as amostras de verdade do trecho dele (/xy), no orçamento da página, e diz o passo; os últimos 2
// períodos vêm densos; parada, a tela inteira volta a valer; em inglês, o aviso do passo.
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
const J = 20000;
let k = 0, publicando = false;
const quadro = () => { const t = [], v = [], c = []; for (let i = 0; i < J; i++) { const tt = (k * J + i) * 1e-5; t.push(+tt.toFixed(8));
  v.push(+(5 + 100 * Math.sin(2 * Math.PI * 50 * tt)).toFixed(6)); c.push(+(10 * Math.sin(2 * Math.PI * 50 * tt - Math.PI / 6)).toFixed(6)); } k++;
  return { tipo: "quadro", lote: { t, v_a: v, i_a: c } }; };
async function publica() { publicando = true; while (publicando) { await pub(quadro()); await pub({ tipo: "bancada", t: k * J * 1e-5, atual: { v_a: 5 } }); await espera(250); } }
// o painel "envio": v e o Medir aberto (50 Hz, 1 período)
const montaMed = (pg) => pg.evaluate(() => {
  const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q && q.u);
  p.sinais = ["v_a", "i_a"]; p.titulo = "envio"; p.gat = novoGat({ on: false });
  Object.assign(p.med, { aberto: true, fourier: true, f0: 50, n: 1, hs: "1, 3", t0: 0 }); p.med.pot.on = false;
  marcaGat(p); guardaLayout(); criaGrafico(p); mudaMed(p, false);
});
const estado = (pg) => pg.evaluate(() => {
  const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q && q.titulo === "envio");
  const r = p && (p.medRes || [])[0];
  return { red: !!(A && A.reduzida), n: A && A.dados.t ? A.dados.t.length : 0, kib: A && A.kib_s, st: $("status").textContent,
    erro: r ? r.r.erro || null : "sem medição", h1: r && r.r.harm ? r.r.harm[0][0] : null };
});
// o painel XY: os pontos, o pior desvio da elipse v = 5 + 100·sen, i = 10·sen(· − 30°) (normalizado pelas amplitudes), o passo, a leitura
const estadoXY = (pg) => pg.evaluate(() => {
  const p = paineis().find((q) => q.xy), cv = p && (p.curvas || [])[0];
  if (!cv) return { red: !!(A && A.reduzida), n: 0, desvio: Infinity, span: 0, passo: 0, leit: "", nRed: 0 };
  let pior = 0;
  for (let k = 0; k < cv.x.length; k++) {               // o ponto (v, i) na elipse: sen θ = (v − 5)/100; i = 10·sen(θ − 30°), θ nos dois ramos
    const s = Math.max(-1, Math.min(1, (cv.x[k] - 5) / 100)), th = Math.asin(s);
    const d = Math.min(...[th, Math.PI - th].map((a) => Math.abs(cv.y[k] - 10 * Math.sin(a - Math.PI / 6)) / 10));
    pior = Math.max(pior, d);
  }
  return { red: !!A.reduzida, n: cv.x.length, desvio: pior, span: cv.t[cv.t.length - 1] - cv.t[0], passo: p.xyVivo ? p.xyVivo.passo : 0,
           leit: (p.area.querySelector(".xy-leitura") || {}).textContent || "", nRed: A.dados.t.length };
});

(async () => {
  let b, scope;
  try {
    PORTA = await livre();
    scope = spawn(process.env.MAISIM_PYTHON || "python3", [path.join(RAIZ, "scope/servidor.py"), "--porta", String(PORTA)],
      { env: Object.assign({}, process.env, { MAISIM_ONLINE: "1", MAISIM_SCOPE_ENVIO_KIB_S: "32" }), stdio: "ignore" });
    for (let i = 0; i < 100; i++) { try { await pub({ tipo: "inicio", meta: { planta: "bancada-teste", rotulo: "envio_online", dt: 1e-5, bancada: { janela: J } } }); break; } catch (e) { await espera(200); } }
    ok(rodada, `o scope online deste teste no ar (porta ${PORTA}), a bancada publicada`);
    const pubs = publica();
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 1000 } }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    const gat = []; pg.on("response", async (r) => { if (r.url().includes("/gatilho?")) { try { gat.push([Date.now(), (await r.body()).length]); } catch (e) { /* a página fechou */ } } });
    const xyp = []; pg.on("response", async (r) => { if (r.url().includes("/xy?")) { try { xyp.push([Date.now(), (await r.body()).length]); } catch (e) { /* a página fechou */ } } });
    await pg.goto(`http://localhost:${PORTA}/maisim/scope/`);
    await pg.waitForFunction(() => A && A.reduzida && [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u), null, { timeout: 30000 });
    await montaMed(pg);
    await espera(1500);
    let e = await estado(pg);
    ok(e.red && e.n > 0 && e.n < J && e.kib === 32, `andando, a tela chega reduzida: ${e.n} pontos (de ${J} amostras), orçamento ${e.kib} KiB/s`);
    ok(e.st.includes("a tela chega reduzida enquanto roda"), `a linha de estado diz que está reduzida: ${e.st.slice(0, 140)}`);
    ok(e.erro === "online, o Run rodando chega reduzido (mín. e máx. por coluna): pause a simulação para medir; na pausa dela a tela inteira chega", `o Medir diz para pausar: ${e.erro}`);

    // o painel XY andando: as amostras de verdade do trecho (/xy), não o mín. e o máx. de colunas
    await pg.evaluate(() => { adicionaPainel({ titulo: "xy", xy: { modo: "livre", x: "v_a", y: "i_a", jan: { tipo: "tudo", n: 2, f0: 50 } } }); guardaLayout(); });
    await pg.waitForFunction(() => { const p = paineis().find((q) => q.xy); return p && p.xyVivo && (p.curvas || []).length; }, null, { timeout: 10000 }).catch(() => {});
    await espera(1500);
    const x0 = Date.now(), nx0 = xyp.length;
    await espera(6000);
    let x = await estadoXY(pg);
    const xb = xyp.slice(nx0), xbytes = xb.reduce((s, q) => s + q[1], 0), xseg = (Date.now() - x0) / 1000;
    ok(x.red && x.n >= 900 && x.desvio < 1e-3, `XY andando: ${x.n} pontos sobre a elipse do circuito (o pior a ${x.desvio.toExponential(1)} dela; com o mín. e o máx. de colunas, ~5 %)`);
    ok(x.passo === 20 && x.leit.includes("online, rodando: 1 amostra a cada 20 (na pausa, todas)"), `e diz o passo: ${x.leit.slice(-70)}`);
    ok(xb.length >= 3 && xbytes / xseg <= 1.35 * 32 * 1024, `XY no orçamento da página e ainda vivo: ${xb.length} pedidos em ${xseg.toFixed(1)} s, ${(xbytes / xseg / 1024).toFixed(1)} KiB/s`);
    await pg.evaluate(() => { const p = paineis().find((q) => q.xy); p.xy.jan = { tipo: "ultimos", n: 2, f0: 50, t0: 0, t1: 10 }; criaGrafico(p); });
    await espera(2500);
    x = await estadoXY(pg);
    ok(x.red && x.n >= 900 && x.desvio < 1e-3 && x.span > 39 && x.span < 41, `os últimos 2 períodos: ${x.n} pontos em ${x.span.toFixed(2)} ms (a tela reduzida tinha ~${Math.round(x.nRed * 40 / 200)})`);
    // um trecho sem dados: diz que não há o que desenhar, sem um pedido atrás do outro nem remontar a página a cada tela
    await pg.evaluate(() => { const p = paineis().find((q) => q.xy); p.xy.jan = { tipo: "faixa", n: 2, f0: 50, t0: 9e8, t1: 9e8 + 1 }; p.xyVivo = null; window._pxy = p; criaGrafico(p); });
    await espera(1200); const nv = xyp.length; await espera(3000);
    const vz = await pg.evaluate(() => ({ mesmo: paineis().find((q) => q.xy) === window._pxy, txt: window._pxy.area.textContent, t: tr("scope.p.nao_existem") }));
    ok(vz.mesmo && vz.txt === vz.t && xyp.length - nv <= 9, `o XY sem dados no trecho: "${vz.txt}", ${xyp.length - nv} pedidos em 3 s e a página no lugar (${vz.mesmo})`);
    await pg.evaluate(() => { const p = paineis().find((q) => q.xy); p.xy.jan = { tipo: "ultimos", n: 2, f0: 50, t0: 0, t1: 10 }; criaGrafico(p); });
    await pg.waitForFunction(() => (paineis().find((q) => q.xy).curvas || []).length, null, { timeout: 8000 }).catch(() => {});
    ok((await estadoXY(pg)).n >= 900, "e volta a desenhar quando o trecho tem dados");

    // parada: a tela inteira chega; o Medir mede
    publicando = false; await pubs;
    await pg.waitForFunction(() => A && !A.reduzida, null, { timeout: 5000 }).catch(() => {});
    await pg.evaluate(() => { const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q && q.titulo === "envio"); p.med.t0 = A.dados.t[0] * 1e3; mudaMed(p, false); });
    await espera(600);
    e = await estado(pg);
    ok(!e.red && e.n === J, `parada, a tela inteira chega: ${e.n} amostras`);
    ok(!e.st.includes("reduzida") && e.st.includes("a tela guarda as últimas 20000 amostras"), `e a linha de estado volta à de sempre: ${e.st.slice(0, 140)}`);
    ok(!e.erro && e.h1 != null && Math.abs(e.h1 - 100) < 0.01, `o Medir mede a tela inteira: h1 = ${e.h1} (${e.erro || "sem erro"})`);
    x = await estadoXY(pg);
    ok(!x.red && x.n >= 3999 && x.n <= 4002 && x.desvio < 1e-3 && !x.leit.includes("amostra a cada"), `parada, o XY usa a tela inteira: ${x.n} amostras nos 2 períodos, sem o aviso`);

    await pg.evaluate(() => { const p = paineis().find((q) => q.xy); if (p.u) p.u.destroy(); p.u = null; p.el.remove(); itens = itens.filter((q) => q !== p); guardaLayout(); });   // (o gatilho, sozinho)

    // andando de novo, com o gatilho de 16 varreduras: reduzida de novo, e o gatilho no orçamento
    const pubs2 = publica();
    await pg.evaluate(() => {
      const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q && q.titulo === "envio");
      p.med.aberto = false;
      p.gat = novoGat({ on: true, fonte: "v_a", borda: "subida", nivel: 5, janela: 0.01, pre: 0.1, modo: "auto", n: 16 }); p.gatRes = null;
      marcaGat(p); guardaLayout(); criaGrafico(p);
    });
    await pg.waitForFunction(() => A && A.reduzida, null, { timeout: 5000 }).catch(() => {});
    await espera(2000);
    const g0 = Date.now(), n0 = gat.length;
    await espera(8000);
    const g = gat.slice(n0), bytes = g.reduce((s, x) => s + x[1], 0), seg = (Date.now() - g0) / 1000;
    e = await estado(pg);
    ok(e.red, "andando de novo, a tela volta reduzida");
    ok(g.length >= 2 && g[0][1] > 40000, `o gatilho ainda atualiza: ${g.length} pedidos em ${seg.toFixed(1)} s, ${(g[0] ? g[0][1] / 1024 : 0).toFixed(0)} KiB cada`);
    ok(bytes / seg <= 1.35 * 32 * 1024, `e fica no orçamento da página: ${(bytes / seg / 1024).toFixed(1)} KiB/s`);

    // em inglês (andando: reduzida), o aviso do Medir
    await pg.evaluate(() => maisimI18n.muda("en"));
    await pg.waitForFunction(() => A && A.reduzida && [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u), null, { timeout: 15000 });
    await montaMed(pg); await espera(600);
    e = await estado(pg);
    ok((e.erro || "").startsWith("online, a running continuous run arrives reduced"), `em inglês, o aviso do Medir: ${e.erro}`);
    await pg.evaluate(() => { adicionaPainel({ titulo: "xy", xy: { modo: "livre", x: "v_a", y: "i_a", jan: { tipo: "tudo", n: 2, f0: 50 } } }); guardaLayout(); });
    await pg.waitForFunction(() => { const p = paineis().find((q) => q.xy); return p && p.xyVivo && (p.curvas || []).length; }, null, { timeout: 10000 }).catch(() => {});
    x = await estadoXY(pg);
    ok(x.leit.includes("online, while running: 1 sample in every 20 (all of them when paused)"), `em inglês, o aviso do passo do XY: ${x.leit.slice(-70)}`);
    publicando = false; await pubs2;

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
