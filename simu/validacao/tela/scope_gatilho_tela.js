// o gatilho de osciloscópio num painel do scope (Gatilho ▾; scope/gatilho.py e o bloco do gatilho do scope.js), na instância
// isolada (../sobe_fila.sh), com gravações feitas aqui (um TCA785 de mentira: a rede de 60 Hz, a
// rampa que volta a zero a cada meio ciclo e o pulso no ângulo α), apagadas no fim, e uma rodada ao vivo publicada no scope:
// - numa gravação: ligar pelo menu (a fonte é o 1º sinal do painel e o Ajustar acerta o nível e a janela), o disparo em
//   t = 0 com a rampa no nível, ◀ ▶ e ▶| entre os disparos, o nível arrastado no gráfico (a varredura segue o nível novo, no
//   mesmo disparo), a persistência (as varreduras de antes fora da legenda), os cursores (o Δt até o pulso: o ângulo α), a
//   o Medir que fica (e a corrente do tempo comum fora), o PNG com a linha do gatilho, o layout guardado (recarregar volta no gatilho), desligar;
// - comparando com uma B de outro α: as varreduras da B, com o pulso no lugar dela;
// - ao vivo: Auto com disparo, Normal com a fonte parada (fica a última), Auto com a fonte parada (desenha o fim), Único
//   (armado, capturado, congelado com a rodada andando) e os pedidos ao gatilho contados (um por vez, não um por lote).
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const http = require("http");
const fs = require("fs"), path = require("path");
const { PORTA_PAGINA_ISOLADA, PORTA_SCOPE_ISOLADO } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const SM = path.resolve(__dirname, "../../.."), PASTA = path.join(__dirname, "..", "tmp_scope_gatilho");
const ARQ_A = path.join(PASTA, "scope_gatilho_a.npz"), ARQ_B = path.join(PASTA, "scope_gatilho_b.npz");
const PAG = `http://localhost:${PORTA_PAGINA_ISOLADA}/maisim/scope/`;
const grava = (arq, alfa) => execFileSync(process.env.MAISIM_PYTHON || "python3", ["-c", `import numpy as np, json
t = np.arange(0, 0.1, 1e-5); f = (2*np.pi*60*t) % (2*np.pi); h = f % np.pi
meta = {"planta": "gecko-maisim", "rotulo": "gatilho_teste", "modelo": "gatilho_teste.ipes", "dt": 1e-5, "Ts": 1e-5, "n_fino": 1, "tfim": 0.1, "acionamentos": []}
np.savez(${JSON.stringify(arq)}, meta=np.array(json.dumps(meta)), t=t, v_rede=180*np.sin(2*np.pi*60*t), v_rampa=10*h/np.pi,
         pulso=((h > ${alfa}*np.pi) & (h < ${alfa}*np.pi + 0.15)).astype(float), v_solto=np.full(t.size, 1.8), v_aperto=np.where((t > 0.05) & (t < 0.0505), 5.0, 1.8))`]);
const pub = (obj) => new Promise((feito, erro) => { const d = Buffer.from(JSON.stringify(obj));
  const r = http.request({ host: "127.0.0.1", port: PORTA_SCOPE_ISOLADO, path: "/maisim/scope/publicar", method: "POST", headers: { "Content-Type": "application/json", "Content-Length": d.length } },
    (res) => { res.resume(); res.on("end", feito); }); r.on("error", erro); r.end(d); });
let tk = 0;
const lote = (n, parado, solto = 1.8) => { const t = [], r = [], p = []; for (let i = 0; i < n; i++, tk++) { const tt = tk * 1e-5, h = ((2 * Math.PI * 60 * tt) % (2 * Math.PI)) % Math.PI;
  t.push(+tt.toFixed(8)); r.push(parado ? (parado === true ? 0 : parado) : 10 * h / Math.PI); p.push(!parado && h > 0.35 * Math.PI && h < 0.35 * Math.PI + 0.15 ? 1 : 0); }
  return { tipo: "dados", lote: { t, v_rampa: r, pulso: p, v_solto: t.map(() => solto) } }; };

(async () => {
  let b;
  try {
    fs.mkdirSync(PASTA, { recursive: true });
    grava(ARQ_A, 0.35); grava(ARQ_B, 0.6);
    const relA = path.relative(SM, ARQ_A), relB = path.relative(SM, ARQ_B);
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 950 } }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    let pedidos = 0; pg.on("request", (q) => { if (/\/gatilho\?/.test(q.url())) pedidos++; });
    await pg.goto(PAG + "?so=rodada&a=" + encodeURIComponent(relA));
    await pg.waitForFunction(() => [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u) && !padraoPendente, null, { timeout: 30000 });
    await pg.waitForTimeout(300);                       // o padrão do circuito já veio (senão, ao chegar, refaz os painéis)
    // o painel da rodada só com a rampa e o pulso (a rampa em 1º: a fonte padrão)
    await pg.evaluate(() => { const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q.u);
      p.sinais = ["v_rampa", "pulso"]; p.titulo = "gatilho"; guardaLayout(); criaGrafico(p); });
    const P = "[...document.querySelectorAll('.cartao')].find((c) => c._painel.titulo === 'gatilho')";
    const vista = () => pg.evaluate(`(() => { const c = ${P}, p = c._painel, u = p.u, d = u ? u.data : [[]];
      const perto = (k) => { let m = 0; for (let i = 1; i < d[0].length; i++) if (Math.abs(d[0][i]) < Math.abs(d[0][m])) m = i; return d[k] ? d[k][m] : null; };
      return { on: !!(p.gat && p.gat.on), gat: p.gat, estado: (c.querySelector(".g-estado") || {}).textContent || "", leitura: (c.querySelector(".g-leitura") || {}).textContent || "",
        x0: u && u.scales.x.min, x1: u && u.scales.x.max, series: u ? u.series.length : 0, rampa0: perto(1), k: p.gatK, cab: p.gatRes && p.gatRes.A && p.gatRes.A.cab,
        legenda: u ? [...u.root.querySelectorAll(".u-legend .u-series")].filter((e) => e.style.display !== "none").length : 0,
        med: getComputedStyle(c.querySelector(".b-med")).display, solto: getComputedStyle(c.querySelector(".b-solto")).display, rot: u && u.axes[0].label }; })()`);
    const espera = (f, ms = 8000) => pg.waitForFunction(`(() => { const c = ${P}; const p = c && c._painel; return !!(p && (${f})); })()`, null, { timeout: ms });
    // 1. ligar pelo menu
    await pg.evaluate(`${P}.querySelector(".b-gat").click()`);
    await pg.click(".menu-gat .g-on");
    // (a resposta já com o nível do Ajustar: a do pedido de antes dele, num computador carregado, ainda está na tela)
    await espera("p.gatRes && p.gatRes.A && p.gatRes.A.cab && p.gat.janela > 0.016 && p.gat.janela < 0.017 && !p.gatPedindo && p.gatRes.A.cab.t.length");
    let v = await vista();
    ok(v.on && v.gat.fonte === "v_rampa" && Math.abs(v.gat.nivel - 5) < 0.1 && Math.abs(v.gat.janela - 1 / 60) < 2e-4 && v.gat.pre === 0.1,
       `ligado pelo menu: a fonte é o 1º sinal (v_rampa), o Ajustar: nível ${v.gat.nivel}, janela ${(v.gat.janela * 1e3).toFixed(3)} ms (dois meios ciclos), 10 % antes`);
    ok(Math.abs(v.x0 + 1 / 60 * 0.1 * 1e3) < 0.01 && Math.abs(v.x1 - 1 / 60 * 0.9 * 1e3) < 0.01 && /t − t_disparo/.test(v.rot) && Math.abs(v.rampa0 - 5) < 0.2,
       `o eixo é o tempo desde o disparo (${v.x0.toFixed(3)} … ${v.x1.toFixed(3)} ms) e a rampa passa no nível em t = 0 (${v.rampa0.toFixed(3)})`);
    const n = v.cab.disparos;
    ok(n === 5 && v.k === 4 && /disparo 5 de 5/.test(v.estado), `numa gravação: o último disparo à vista ("${v.estado}")`);
    ok(v.med !== "none" && v.solto === "none", "no gatilho, o Medir fica (mede desde o disparo: scope_gatilho_medir_tela) e a corrente do tempo comum sai");
    await pg.keyboard.press("Escape"); await pg.mouse.click(5, 5);
    // 2. ◀ ▶ e ▶|
    const t5 = v.cab.t[0];
    await pg.evaluate(`${P}.querySelector(".g-ant").click()`); await espera("p.gatRes.A.cab.k === 3");
    v = await vista();
    ok(/disparo 4 de 5/.test(v.estado) && Math.abs(t5 - v.cab.t[0] - 2 / 120) < 1e-4, `◀: o disparo anterior, uma janela antes (${(v.cab.t[0] * 1e3).toFixed(3)} ms; o rearme pula um meio ciclo)`);
    await pg.evaluate(`${P}.querySelector(".g-ult").click()`); await espera("p.gatRes.A.cab.k === 4");
    ok(true, "▶|: de volta ao último");
    // 3. arrastar o nível no gráfico: a varredura segue o nível novo
    const ponto = await pg.evaluate(`(() => { const p = ${P}._painel, r = p.u.over.getBoundingClientRect(); return { x: r.left + r.width * 0.7, y: r.top + p.gatNivelPx, y2: r.top + p.u.valToPos(7, "y") }; })()`);
    await pg.mouse.move(ponto.x, ponto.y); await pg.mouse.down(); await pg.mouse.move(ponto.x, (ponto.y + ponto.y2) / 2, { steps: 3 }); await pg.mouse.move(ponto.x, ponto.y2, { steps: 3 }); await pg.mouse.up();
    await espera("Math.abs(p.gat.nivel - 7) < 0.3 && !p.gatPedindo && p.gatRes.A.cab && Math.abs(p.gatRes.A.cab.t[0] % (1 / 120) - 0.7 / 120) < 2e-4");
    v = await vista();
    ok(Math.abs(v.gat.nivel - 7) < 0.3 && Math.abs(v.rampa0 - v.gat.nivel) < 0.2 && /disparo 5 de 5/.test(v.estado),
       `o nível arrastado para ${v.gat.nivel}: a rampa passa nele em t = 0 (${v.rampa0.toFixed(3)}), no mesmo disparo`);
    // 4. a persistência
    await pg.evaluate(`${P}.querySelector(".b-gat").click()`);
    await pg.selectOption(".menu-gat .g-n", "4");
    await espera("p.gatN === 4 && p.gatRes && p.gatRes.A.cab && p.gatRes.A.cab.t.length === 4");
    v = await vista();
    ok(v.series === 1 + 4 * 2 && v.legenda === 1 + 2 && /4 varreduras/.test(v.estado), `persistência 4: ${v.series - 1} curvas, só as 2 mais novas na legenda, com o tempo ("${v.estado}")`);
    await pg.keyboard.press("Escape"); await pg.mouse.click(5, 5);
    // 5. os cursores: A no zero seguinte da rampa (o meio ciclo começa), B arrastado ao pulso (α = 0,35 meio ciclo depois)
    await pg.evaluate(`${P}.querySelector(".g-cur").click()`);
    const alvo = await pg.evaluate(`(() => { const p = ${P}._painel, a = (1 - p.gat.nivel / 10) / 120 * 1e3; p.gat.cur.a = a; p.u.redraw(false, false); barraGat(p);
      const r = p.u.over.getBoundingClientRect(); return { x: r.left + p.u.valToPos(p.gat.cur.b, "x"), y: r.top + r.height * 0.85, x2: r.left + p.u.valToPos(a + 0.35 / 120 * 1e3, "x") }; })()`);
    await pg.mouse.move(alvo.x, alvo.y); await pg.mouse.down(); await pg.mouse.move(alvo.x2, alvo.y, { steps: 4 }); await pg.mouse.up();
    v = await vista();
    const dt = v.gat.cur.b - v.gat.cur.a;
    ok(v.gat.cur.on && Math.abs(dt - 0.35 / 120 * 1e3) < 0.05 && /Δt = /.test(v.leitura), `cursores: A no zero da rampa, B arrastado ao pulso: Δt = ${dt.toFixed(3)} ms (α = 0,35·180° = 63°: 2,917 ms)`);
    // 6. o PNG do painel: a linha do gatilho embaixo
    const png = await pg.evaluate(`(() => { const p = ${P}._painel, c = canvasPainel(p); return { w: c.width, h: c.height, txt: textoGatPng(p) }; })()`);
    ok(png.w > 300 && /Gatilho/.test(png.txt) && /v_rampa/.test(png.txt) && /Δt/.test(png.txt), `PNG do painel: ${png.w}×${png.h}, com "${png.txt.slice(0, 90)}…"`);
    // 7. recarregar: o layout guardado volta no gatilho, com a mesma configuração
    await pg.reload();
    await pg.waitForFunction(`(() => { const c = ${P}; return !!(c && c._painel.u && c._painel.gatRes && c._painel.gatRes.A); })()`, null, { timeout: 30000 });
    v = await vista();
    ok(v.on && v.gat.n === 4 && Math.abs(v.gat.nivel - 7) < 0.3 && v.gat.cur.on, "recarregar: o painel volta no gatilho (nível, persistência e cursores guardados)");
    // 8. comparando com a B (α = 0,6): as varreduras da B, com o pulso dela
    await pg.goto(PAG + "?so=rodada&a=" + encodeURIComponent(relA) + "&b=" + encodeURIComponent(relB));
    await pg.waitForFunction(`(() => { const c = ${P}; return !!(c && c._painel.u && c._painel.gatRes && c._painel.gatRes.B); })()`, null, { timeout: 30000 });
    const cmp = await pg.evaluate(`(() => { const p = ${P}._painel, d = p.u.data, n = p.gatN, S = p.series.length;
      const sB = p.gatSeries.findIndex((q, i) => q.k === n - 1 && q.se.F === B && q.se.canal === "pulso") + 1, sA = p.gatSeries.findIndex((q) => q.k === n - 1 && q.se.F === A && q.se.canal === "pulso") + 1;
      const sobe = (y) => { for (let i = 1; i < y.length; i++) if (d[0][i] > 0 && y[i] > 0.5 && !(y[i - 1] > 0.5)) return d[0][i]; return null; };   // a 1ª borda depois do disparo
      return { S, a: sobe(d[sA]), b: sobe(d[sB]) }; })()`);
    ok(cmp.S === 4 && cmp.a != null && cmp.b != null && Math.abs(cmp.b - cmp.a - 0.25 / 120 * 1e3) < 0.05,
       `comparando: A e B no gatilho (${cmp.S} sinais); o pulso da B ${(cmp.b - cmp.a).toFixed(3)} ms depois do da A (α 0,6 contra 0,35: 2,083 ms)`);
    // 9. desligar: volta ao tempo da rodada
    await pg.evaluate(`${P}.querySelector(".b-gat").click()`); await pg.click(".menu-gat .g-on");
    await pg.waitForTimeout(500);
    v = await vista();
    ok(!v.on && v.rot === "t (ms)" && v.x1 > 90 && v.med !== "none", `desligado: o tempo da rodada de novo (até ${v.x1 && v.x1.toFixed(1)} ms), com a medição`);
    await pg.keyboard.press("Escape");
    // 9b. o Ajustar com a fonte parada (um botão solto) mantém o nível da pessoa e avisa; o "Como usar", com o passo a passo
    const menu = (pagina) => pagina.evaluate(`(() => { const m = document.querySelector(".menu-gat"), G = ${P}._painel.gat, c = m.querySelector(".g-como"), a = m.querySelector(".g-parado");
      return { nivel: G.nivel, hist: G.hist, janela: G.janela, on: G.on, aviso: a ? a.textContent : "", como: !!(c && c.open), h4: m.querySelectorAll(".g-como h4").length,
        passos: m.querySelectorAll(".g-como ol li").length, texto: c ? c.textContent : "", cabe: m.scrollWidth <= m.clientWidth + 1, rola: m.scrollTop }; })()`);
    const avisa = () => pg.waitForSelector(".menu-gat .g-parado", { timeout: 5000 }).catch(() => {});
    await pg.evaluate(`${P}.querySelector(".b-gat").click()`); await pg.click(".menu-gat .g-on");
    const antes9 = await menu(pg);
    await pg.selectOption(".menu-gat .g-fonte", "v_solto"); await avisa();
    let mn = await menu(pg);
    ok(/v_solto.*1,8/.test(mn.aviso) && mn.nivel === antes9.nivel && mn.hist === antes9.hist && mn.janela === antes9.janela, `a fonte parada: o Ajustar avisa ("${mn.aviso.slice(0, 60)}…") e o nível fica o de antes (${mn.nivel})`);
    await pg.fill(".menu-gat .g-nivel", "3.4"); await pg.press(".menu-gat .g-nivel", "Tab"); mn = await menu(pg);
    ok(mn.nivel === 3.4 && !mn.aviso, `digitar o nível (${mn.nivel}) tira o aviso`);
    await pg.click(".menu-gat .g-ajusta"); await avisa(); mn = await menu(pg);
    ok(mn.nivel === 3.4 && !!mn.aviso, `o botão Ajustar, com a fonte parada: o nível digitado fica (${mn.nivel})`);
    await pg.selectOption(".menu-gat .g-fonte", "v_aperto");
    await espera("Math.abs(p.gat.hist - 0.096) < 1e-6 && !p.gatPedindo && p.gatRes && p.gatRes.A && p.gatRes.A.cab && p.gatRes.A.cab.t.length === 1").catch(() => {});
    mn = await menu(pg); v = await vista();
    ok(!mn.aviso && Math.abs(mn.nivel - 3.4) < 1e-6 && v.cab && v.cab.t.length === 1 && Math.abs(v.cab.t[0] - 0.05) < 3e-5, `um aperto de 0,5 ms na gravação: o Ajustar acha o meio (${mn.nivel}) e dispara nele (${v.cab && v.cab.t[0]} s)`);
    await pg.evaluate(() => { const s = document.querySelector(".menu-gat .g-como summary"); if (s) s.click(); }); await pg.waitForTimeout(80);
    await pg.evaluate(() => { document.querySelector(".menu-gat").scrollTop = 200; document.querySelector('.menu-gat [data-borda="descida"]').click(); }); mn = await menu(pg);
    ok(mn.como && mn.h4 === 6 && mn.passos === 5 && mn.cabe && mn.rola === 200 && /3,4 V/.test(mn.texto), `Como usar: ${mn.h4} partes, ${mn.passos} passos para pegar o aperto; continua aberto, no mesmo ponto, depois de uma mudança`);
    await (await pg.$(".menu-gat")).screenshot({ path: "scope_gatilho_como.png" });
    await pg.evaluate(() => document.querySelector('.menu-gat [data-borda="subida"]').click()); await pg.keyboard.press("Escape"); await pg.mouse.click(5, 5);
    // 9c. a Mudança numa gravação: sem nível nem Ajustar, o disparo onde a fonte sai de 1,8 V; onde ela não muda, diz isso
    await pg.evaluate(`${P}.querySelector(".b-gat").click()`); await pg.click('.menu-gat [data-borda="mudanca"]');
    await espera("p.gat.borda === 'mudanca' && !p.gatPedindo && p.gatRes && p.gatRes.A && p.gatRes.A.cab && p.gatRes.A.cab.t.length === 1").catch(() => {}); v = await vista();
    const m9 = await pg.evaluate(() => { const m = document.querySelector(".menu-gat"), vis = (s) => { const q = m.querySelector(s); return !!(q && q.offsetParent); }; return [vis(".g-nivel"), vis(".g-ajusta"), vis(".g-mud")]; });
    ok(v.cab && Math.abs(v.cab.t[0] - 0.05) < 3e-5 && v.cab.disparos === 1 && /disparo 1 de 1/.test(v.estado) && !m9[0] && !m9[1] && m9[2] && await pg.evaluate(`${P}._painel.gatNivelPx == null`),
       `a Mudança numa gravação: o aperto em ${v.cab && (v.cab.t[0] * 1e3).toFixed(2)} ms ("${v.estado}"), sem nível no menu nem linha no gráfico`);
    await pg.selectOption(".menu-gat .g-fonte", "v_solto"); await pg.waitForTimeout(700); mn = await menu(pg); v = await vista();
    ok(/nenhuma mudança nesta gravação/.test(v.estado) && !mn.aviso, `na fonte parada: "${v.estado}"`);
    // a mudança existe e a janela não cabe depois dela: diz isso, e não que o sinal não muda; e a volta à subida não mexe no modo
    await pg.selectOption(".menu-gat .g-fonte", "v_aperto"); const j9 = (await menu(pg)).janela; await pg.fill(".menu-gat .g-janela", "5000"); await pg.press(".menu-gat .g-janela", "Tab"); await pg.waitForTimeout(700); v = await vista();
    ok(/há uma mudança em t = 50\.0\d* ms, mas a janela não cabe/.test(v.estado), `a mudança que há, com uma janela longa demais: "${v.estado}"`);
    await pg.fill(".menu-gat .g-janela", String(j9)); await pg.press(".menu-gat .g-janela", "Tab");
    await pg.evaluate(() => document.querySelector('.menu-gat [data-borda="subida"]').click()); await pg.waitForTimeout(500);
    ok(await pg.evaluate(`${P}._painel.gat.modo === "auto"`), "experimentar a Mudança numa gravação e voltar à subida: o modo guardado segue o Auto");
    await pg.keyboard.press("Escape"); await pg.mouse.click(5, 5);
    // 10. ao vivo
    const pv = await ctx.newPage(); pv.on("pageerror", (e) => erros.push(e.message));
    let pedVivo = 0; pv.on("request", (q) => { if (/\/gatilho\?/.test(q.url())) pedVivo++; });
    await pv.goto(PAG); await pv.waitForTimeout(800);
    await pub({ tipo: "inicio", meta: { planta: "gecko-maisim", rotulo: "gatilho_vivo", modelo: "gatilho_vivo.ipes", dt: 1e-5, Ts: 1e-5 } });
    await pub(lote(2000));
    await pv.waitForFunction(() => [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u) && !padraoPendente, null, { timeout: 20000 });
    await pv.waitForTimeout(300);
    await pv.evaluate(() => { const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q.u);
      p.sinais = ["v_rampa", "pulso"]; p.titulo = "gatilho"; p.gat = novoGat({ on: true, fonte: "v_rampa", nivel: 5, hist: 0.3, janela: 1 / 60, pre: 0.1 }); marcaGat(p); guardaLayout(); criaGrafico(p); });
    const est = () => pv.evaluate(`${P}.querySelector(".g-estado").textContent`);
    const modoV = (m) => pv.evaluate(`${P}.querySelector('.g-modos [data-m="${m}"]').click()`);
    const t0 = Date.now();
    for (let i = 0; i < 20; i++) { await pub(lote(1000)); await pv.waitForTimeout(100); }
    await pv.waitForTimeout(800);
    let e = await est(); const s1 = (Date.now() - t0) / 1000, p1 = pedVivo;
    ok(/disparou em t = /.test(e) && p1 <= s1 / 0.4 + 3, `ao vivo, Auto: "${e}"; ${p1} pedidos ao gatilho em ${s1.toFixed(1)} s, com 20 lotes (um por vez, no ritmo do redesenho)`);
    await modoV("normal");
    for (let i = 0; i < 8; i++) { await pub(lote(1000, true)); await pv.waitForTimeout(80); }
    await pv.waitForTimeout(800); e = await est();
    ok(/disparou em t = /.test(e), `Normal, com a fonte parada: fica a última varredura ("${e}")`);
    // parada por mais amostras do que o scope procura para trás (VIVO_PROCURA_MAX, 250 mil): a página guarda a última
    for (let i = 0; i < 26; i++) await pub(lote(10000, true));
    await pv.waitForTimeout(1200); e = await est();
    const curva = () => pv.evaluate(`(() => { const p = ${P}._painel, y = p.u.data[p.gatSeries.findIndex((q) => q.se.canal === "v_rampa" && q.k === (p.gatN || 1) - 1) + 1]; return y ? Array.prototype.filter.call(y, (v) => v > 1).length : -1; })()`);   // os pontos da varredura mais nova
    const tem = await curva() > 100;
    ok(/esperando o disparo/.test(e) && tem, `Normal, parada há mais que o scope procura: espera, com a última varredura na tela ("${e}")`);
    // o painel mudou de largura (a janela, ou o eixo Y com números mais longos): com mais amostras na janela que o dobro da largura
    // (aqui 6667), as respostas passam a ter outro número de pontos
    await pv.evaluate(`(() => { const p = ${P}._painel; p.gat.janela = 4 / 60; marcaGat(p); guardaLayout(); criaGrafico(p); })()`);
    for (let i = 0; i < 12; i++) { await pub(lote(1000)); await pv.waitForTimeout(40); }
    for (let i = 0; i < 26; i++) await pub(lote(10000, true));
    await pv.waitForTimeout(1200);
    const larg = () => pv.evaluate(`${P}._painel.u.bbox.width`), vp = pv.viewportSize(), l0 = await larg();
    await pv.setViewportSize({ width: vp.width - 180, height: vp.height }); await pv.waitForTimeout(500);
    for (let i = 0; i < 3; i++) { await pub(lote(300, true)); await pv.waitForTimeout(500); }
    const l1 = await larg(), tem2 = await curva(); e = await est();
    ok(l1 < l0 - 50 && tem2 > 100 && /esperando o disparo/.test(e), `e com o painel mais estreito (${l0} → ${l1} px), a última varredura continua na tela (${tem2} pontos; "${e}")`);
    await pv.setViewportSize(vp); await pv.evaluate(`(() => { const p = ${P}._painel; p.gat.janela = 1 / 60; marcaGat(p); guardaLayout(); criaGrafico(p); })()`); await pv.waitForTimeout(300);
    await modoV("auto"); await pub(lote(300, true)); await pv.waitForTimeout(900); e = await est();
    ok(/sem disparo/.test(e), `Auto, com a fonte parada: desenha o fim sem disparo ("${e}")`);
    await modoV("unico"); await pub(lote(300, true)); await pv.waitForTimeout(800); e = await est();
    ok(/armado/.test(e), `Único, com a fonte parada: armado ("${e}")`);
    for (let i = 0; i < 6; i++) { await pub(lote(1000)); await pv.waitForTimeout(100); }
    await pv.waitForTimeout(800); const e1 = await est();
    for (let i = 0; i < 6; i++) { await pub(lote(1000)); await pv.waitForTimeout(100); }
    await pv.waitForTimeout(800); const e2 = await est();
    ok(/capturado em t = /.test(e1) && e1 === e2, `Único: capturou o 1º disparo e congelou com a rodada andando ("${e1}")`);
    // armado de novo e uma rodada nova: arma no começo dela (não no instante da rodada de antes)
    await modoV("unico"); await pub({ tipo: "fim" });
    tk = 0; await pub({ tipo: "inicio", meta: { planta: "gecko-maisim", rotulo: "gatilho_vivo", modelo: "gatilho_vivo.ipes", dt: 1e-5, Ts: 1e-5 } });
    for (let i = 0; i < 5; i++) { await pub(lote(1000)); await pv.waitForTimeout(120); }
    await pv.waitForTimeout(900); const e3 = await est(), t3 = +((e3.match(/t = ([\d.]+) ms/) || [])[1]);
    ok(/capturado em t = /.test(e3) && t3 < 20, `Único armado e uma rodada nova: captura o 1º disparo dela ("${e3}")`);
    // a Mudança numa rodada com fim, ao vivo: a rampa que se repete, e a que para dentro da mesma faixa, não disparam; ir a 15, sim
    await pv.evaluate(`(() => { const p = ${P}._painel; p.gat.borda = "mudanca"; armaGat(p); p.gatRes = null; criaGrafico(p); })()`);
    for (let i = 0; i < 6; i++) { await pub(lote(1000)); await pv.waitForTimeout(60); }
    await pv.waitForTimeout(700); const e4 = await est(); const tp = tk * 1e-5 * 1e3;
    for (let i = 0; i < 8; i++) { await pub(lote(1000, true)); await pv.waitForTimeout(60); }
    await pv.waitForTimeout(700); const e5 = await est(), tq = tk * 1e-5 * 1e3;
    for (let i = 0; i < 4; i++) { await pub(lote(1000, 15)); await pv.waitForTimeout(60); }
    await pv.waitForTimeout(900); const e6 = await est(), t6 = +((e6.match(/t = ([\d.]+) ms/) || [])[1]);
    ok(/armado: esperando uma mudança/.test(e4) && /armado: esperando uma mudança/.test(e5) && /capturado em t = /.test(e6) && Math.abs(t6 - tq) < 0.05,
       `Mudança ao vivo, numa rodada com fim: com a rampa se repetindo (e parada na mesma faixa desde ${tp.toFixed(0)} ms), armado; ao sair da faixa, em ${tq.toFixed(0)} ms, "${e6}"`);
    // ao vivo: o Auto volta com a outra borda; a 1ª vez com o sinal variando e, depois, uma fonte parada; e a Mudança escolhida antes de ligar
    const mv = () => pv.evaluate(() => { const m = document.querySelector(".menu-gat"), q = m.querySelector(".g-parado"), p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((x) => x.u && x.gat);
      return { borda: p.gat.borda, modo: p.gat.modo, ativo: (p.area.querySelector(".g-modos .ativo") || { dataset: {} }).dataset.m, aviso: q ? q.textContent : "" }; });
    const anda = async (n = 3) => { for (let i = 0; i < n; i++) { await pub(lote(1000)); await pv.waitForTimeout(150); } await pv.waitForTimeout(500); };
    const abre = () => pv.evaluate(`(() => { if (!document.querySelector(".menu-gat")) ${P}.querySelector(".b-gat").click(); })()`);
    await abre(); await pv.click('.menu-gat [data-borda="subida"]'); await modoV("auto"); await abre(); await pv.click('.menu-gat [data-borda="mudanca"]'); await pv.waitForTimeout(300); const a1 = await mv();
    await pv.click('.menu-gat [data-borda="subida"]'); await pv.waitForTimeout(300); const a2 = await mv();
    ok(a1.ativo === "unico" && a2.ativo === "auto" && a2.modo === "auto", `ao vivo, no Auto: a Mudança usa o ${a1.ativo}, e voltar à subida volta ao ${a2.ativo}`);
    const zera = (b) => pv.evaluate(`(() => { const m = document.querySelector(".menu-gat"); if (m) m.remove(); const p = ${P}._painel; p.gat = novoGat(${b}); p.gatRes = null; p.gatNovo = false; marcaGat(p); criaGrafico(p); ${P}.querySelector(".b-gat").click(); })()`);
    await zera("null"); await pv.click(".menu-gat .g-on"); await anda(); const b1 = await mv(); await pv.selectOption(".menu-gat .g-fonte", "v_solto"); await anda(); const b2 = await mv(), e7 = await est();
    ok(b1.borda === "subida" && b1.modo === "auto" && b2.borda === "mudanca" && b2.ativo === "unico" && /escolhi a borda mudança/.test(b2.aviso) && /armado: esperando uma mudança/.test(e7), `a 1ª vez, com o sinal variando: ${b1.borda}; ao escolher uma fonte parada, a ${b2.borda}, já armada ("${e7}")`);
    await zera('{ borda: "mudanca" }'); await pv.evaluate(`${P}._painel.sinais = ["v_solto"]`); await pv.click(".menu-gat .g-on"); await anda(); const c1 = await mv(), e8 = await est();
    ok(c1.borda === "mudanca" && !c1.aviso && /armado: esperando uma mudança/.test(e8), `a Mudança escolhida antes de ligar: armada, sem o aviso do nível ("${e8}")`);
    // a rodada acaba 4 ms depois da mudança, com a janela de 20 ms: diz que ela não coube (e não "armado", numa rodada que já não manda nada)
    await zera('{ borda: "mudanca" }'); await pv.evaluate(`${P}._painel.sinais = ["v_solto"]`); await pv.click(".menu-gat .g-on"); await anda();
    await pub(lote(400, false, 5)); await pub({ tipo: "fim" }); await pv.waitForTimeout(300); await pv.evaluate(`pedeGat(${P}._painel)`); await pv.waitForTimeout(900); const e9 = await est();
    ok(/a rodada acabou com uma mudança em t = .*não cabe depois dela: diminua a janela(?! \(mostra)/.test(e9), `a rodada que acabou logo depois da mudança: "${e9}"`);
    // no Normal, com a varredura de antes ainda na tela (o Run já não a tem): o aviso é o mesmo
    await pv.evaluate(`(() => { const p = ${P}._painel, A = p.gatRes.A; p.gat.modo = "normal"; p.gatRes = { A: Object.assign({}, A, { cab: Object.assign({}, A.cab, { estado: "disparo", t: [0.1], disparos: 1, fora: undefined }) }) }; pedeGat(p); })()`); await pv.waitForTimeout(900);
    const e13 = await pv.evaluate(`(() => { const p = ${P}._painel; return [p.gatRes.A.cab.t.join(), p.gatRes.A.cab.estado, p.gatTexto]; })()`);
    ok(e13[0] === "0.1" && e13[1] === "esperando" && /a rodada acabou com uma mudança em t = 349[.,]990 ms/.test(e13[2]), `no Normal, com a última captura na tela (${e13[1]}): "${e13[2]}"`);
    const barra = (cab) => pv.evaluate((c) => { const p = [...document.querySelectorAll(".cartao")].find((q) => q._painel.titulo === "gatilho")._painel; p.gatMede = 1; p.gatRes = { A: { status: 200, cab: Object.assign({ t: [], disparos: 0, demais: true }, c) } }; barraGat(p); return p.gatTexto; }, cab);
    const e10 = await barra({ estado: "medindo", medindo: true, nunca: true }), e11 = await barra({ estado: "medindo", medindo: true }), e12 = await barra({ estado: "disparo", medindo: true, t: [0.3], disparos: 1 });
    ok(/a janela é grande demais para o Run esperar uma mudança: diminua/.test(e10) && !/estável/.test(e10), `a janela que o Run não consegue vigiar: "${e10}"`);
    ok(/ficar estável.*grande demais para o Run vigiar todas/.test(e11) && /300[.,]000 ms.*ficar estável/.test(e12), `e a que a tela dele ainda alcança: "${e11}"; com uma captura: "${e12}"`);
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); fs.rmSync(PASTA, { recursive: true, force: true }); }
  process.exit(falhas ? 1 : 0);
})();
