// a página do Scope com o Run no MaiSim online (scope.js: o evento "tela", A.reduzida, o Medir e o ritmo do gatilho), com um
// servidor do scope só deste teste (MAISIM_ONLINE=1, numa porta livre; a página servida por ele) e uma bancada publicada
// como o simu publica: v = 5 + 100·sen(2π·50·t) e i = 10·sen(2π·50·t − 30°), Δt = 10 µs, a janela de 20 000 amostras (0,2 s), um quadro a cada 0,25 s.
// Confere: andando, a tela chega reduzida (o mín. e o máx. de cada coluna) e a linha de estado diz isso; o Medir diz para
// pausar (não mede a envoltória como se fossem amostras); parada, a tela inteira chega, o estado volta ao de sempre e o Medir
// mede (h1 = 100); andando de novo, reduzida de novo; o gatilho com 16 varreduras (10 disparos na janela, 2 sinais: ~100 kB por pedido) fica no orçamento da
// página (~32 KiB/s), e ainda atualiza; em inglês, o aviso do Medir.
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
    await pg.goto(`http://localhost:${PORTA}/maisim/scope/`);
    await pg.waitForFunction(() => A && A.reduzida && [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u), null, { timeout: 30000 });
    await montaMed(pg);
    await espera(1500);
    let e = await estado(pg);
    ok(e.red && e.n > 0 && e.n < J && e.kib === 32, `andando, a tela chega reduzida: ${e.n} pontos (de ${J} amostras), orçamento ${e.kib} KiB/s`);
    ok(e.st.includes("a tela chega reduzida enquanto roda"), `a linha de estado diz que está reduzida: ${e.st.slice(0, 140)}`);
    ok(e.erro === "online, o Run rodando chega reduzido (mín. e máx. por coluna): pause para medir; na pausa a tela inteira chega", `o Medir diz para pausar: ${e.erro}`);

    // parada: a tela inteira chega; o Medir mede
    publicando = false; await pubs;
    await pg.waitForFunction(() => A && !A.reduzida, null, { timeout: 5000 }).catch(() => {});
    await pg.evaluate(() => { const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q && q.titulo === "envio"); p.med.t0 = A.dados.t[0] * 1e3; mudaMed(p, false); });
    await espera(600);
    e = await estado(pg);
    ok(!e.red && e.n === J, `parada, a tela inteira chega: ${e.n} amostras`);
    ok(!e.st.includes("reduzida") && e.st.includes("a tela guarda as últimas 20000 amostras"), `e a linha de estado volta à de sempre: ${e.st.slice(0, 140)}`);
    ok(!e.erro && e.h1 != null && Math.abs(e.h1 - 100) < 0.01, `o Medir mede a tela inteira: h1 = ${e.h1} (${e.erro || "sem erro"})`);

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
