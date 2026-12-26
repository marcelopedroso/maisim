// o Medir num painel com gatilho (scope.js: disparoMed / medDe), na instância isolada (
// ../sobe_fila.sh), com gravações feitas aqui e apagadas no fim: v = 5 + A·sen(2π·50·t) e i = 10·sen(2π·50·t − 30°), Δt = 10 µs
// (2000 amostras por período, exatas), o disparo na subida de v pelo nível 5 (em múltiplos de 20 ms). Confere:
// - o Medir aparece no gatilho (os cursores t/y dele não: o gatilho tem os seus) e mede desde o disparo na tela: com t₀ = 0,
//   o h1 de v é A ∠ −90°; com t₀ = 5 ms, A ∠ 0° (a janela segue o disparo, não o tempo da rodada); a janela diz "desde o
//   disparo"; ◀ muda o disparo e a tabela acompanha; Shift + arrastar no gráfico escolhe a janela; a Potência (P = 433 W);
// - sem disparo na tela (o nível fora do sinal): "sem disparo na tela"; desligar o gatilho volta ao t₀ do tempo da rodada,
//   e religar, ao desde o disparo; o layout guardado volta com o t₀ desde o disparo; em inglês;
// - comparando: a B (A = 50, 5 ms depois) mede desde o disparo dela;
// - ao vivo: a tabela acompanha o disparo mais novo a cada lote.
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const http = require("http");
const fs = require("fs"), path = require("path");
const { PORTA_PAGINA_ISOLADA, PORTA_SCOPE_ISOLADO } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const SM = path.resolve(__dirname, "../../.."), PASTA = path.join(__dirname, "..", "tmp_scope_medir");
const ARQ_A = path.join(PASTA, "scope_medir_a.npz"), ARQ_B = path.join(PASTA, "scope_medir_b.npz");
const PAG = `http://localhost:${PORTA_PAGINA_ISOLADA}/maisim/scope/`;
const grava = (arq, amp, atraso = 0) => execFileSync(process.env.MAISIM_PYTHON || "python3", ["-c", `import numpy as np, json
t = np.arange(0, 10001) * 1e-5
meta = {"planta": "gecko-maisim", "rotulo": "medir_teste", "modelo": "medir_teste.ipes", "dt": 1e-5, "Ts": 1e-5, "n_fino": 1, "tfim": 0.1, "acionamentos": []}
np.savez(${JSON.stringify(arq)}, meta=np.array(json.dumps(meta)), t=t, v_a=5 + ${amp}*np.sin(2*np.pi*50*(t - ${atraso})), i_a=10*np.sin(2*np.pi*50*(t - ${atraso}) - np.pi/6))`]);
const pub = (obj) => new Promise((feito, erro) => { const d = Buffer.from(JSON.stringify(obj));
  const r = http.request({ host: "127.0.0.1", port: PORTA_SCOPE_ISOLADO, path: "/maisim/scope/publicar", method: "POST", headers: { "Content-Type": "application/json", "Content-Length": d.length } },
    (res) => { res.resume(); res.on("end", feito); }); r.on("error", erro); r.end(d); });
let tk = 0;
const lote = (n) => { const t = [], v = [], i = []; for (let k = 0; k < n; k++, tk++) { const tt = tk * 1e-5;
  t.push(+tt.toFixed(8)); v.push(5 + 100 * Math.sin(2 * Math.PI * 50 * tt)); i.push(10 * Math.sin(2 * Math.PI * 50 * tt - Math.PI / 6)); }
  return { tipo: "dados", lote: { t, v_a: v, i_a: i } }; };
// o painel "medir": v e i, o gatilho em v (subida, nível 5, janela de 40 ms, 10 % antes) e o Medir aberto (50 Hz, 1 período)
const monta = (pg, tg) => pg.evaluate((tg) => {
  const p = [...document.querySelectorAll(".cartao")].map((c) => c._painel).find((q) => q.u);
  p.sinais = ["v_a", "i_a"]; p.titulo = "medir";
  p.gat = novoGat({ on: true, fonte: "v_a", borda: "subida", nivel: 5, janela: 0.04, pre: 0.1, modo: "auto" }); p.gatK = null; p.gatEm = null; p.gatRes = null;
  Object.assign(p.med, { aberto: true, fourier: true, f0: 50, n: 1, hs: "1, 3", tg, t0: 0 }); p.med.pot.on = false;
  marcaGat(p); guardaLayout(); criaGrafico(p); mudaMed(p, false);
}, tg);
const P = "[...document.querySelectorAll('.cartao')].find((c) => c._painel && c._painel.titulo === 'medir')";
const tabela = (pg) => pg.evaluate(`(() => { const c = ${P}, p = c._painel, M = p.med;
  const lin = (p.medRes || []).map((x) => ({ nome: x.nome, erro: x.r.erro || null, media: x.r.media, h1: x.r.harm && x.r.harm[0], N: x.r.N }));
  return { lin, jan: c.querySelector(".med-jan").textContent, t0: c.querySelector(".m-t0").value, tg: M.tg, n: M.n, td: disparoMed(p, A), tdB: disparoMed(p, B),
    est: p.gatRes && p.gatRes.A && p.gatRes.A.cab && p.gatRes.A.cab.estado, k: p.gatK, chave: c.querySelector(".med-tab").dataset.chave,
    vis: { med: getComputedStyle(c.querySelector(".b-med")).display, caixa: getComputedStyle(c.querySelector(".medicao")).display,
      ct: getComputedStyle(c.querySelector('.m-modo[data-k="ct"]')).display, fourier: getComputedStyle(c.querySelector('.m-modo[data-k="fourier"]')).display },
    ganchos: p.u ? p.u.hooks.draw.length : 0 }; })()`);
const perto = (a, b, tol) => a != null && Math.abs(a - b) <= tol;
const fase = (h1, alvo) => h1 && perto(((h1[1] - alvo + 540) % 360) - 180, 0, 0.5);

(async () => {
  let b;
  try {
    fs.mkdirSync(PASTA, { recursive: true });
    grava(ARQ_A, 100); grava(ARQ_B, 50, 0.005);         // a B 5 ms depois: os disparos dela em 5, 25, 45 … ms
    const relA = path.relative(SM, ARQ_A), relB = path.relative(SM, ARQ_B);
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 1000 } }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    await pg.goto(PAG + "?so=rodada&a=" + encodeURIComponent(relA));
    await pg.waitForFunction(() => [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u) && !padraoPendente, null, { timeout: 30000 });
    await pg.waitForTimeout(300);
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(200);
    const espera = (f, ms = 10000) => pg.waitForFunction(`(() => { const c = ${P}; const p = c && c._painel; return !!(p && (${f})); })()`, null, { timeout: ms });
    const vaiMedir = "p.medRes && p.medRes.length && p.medRes[0].r && p.medRes[0].r.harm";

    // 1. o Medir no gatilho, t₀ = 0 desde o disparo
    await monta(pg, 0);
    await espera(`disparoMed(p, A) != null && ${vaiMedir}`);
    let t = await tabela(pg);
    const v = t.lin.find((x) => /v_a|v/.test(x.nome));
    ok(t.vis.med !== "none" && t.vis.caixa !== "none" && t.vis.ct === "none" && t.vis.fourier !== "none" && t.ganchos === 2,
       `o Medir aparece no gatilho; os cursores t/y dele não (o gatilho tem os seus); a faixa da janela no gráfico (${JSON.stringify(t.vis)})`);
    ok(perto(t.td / 0.02, Math.round(t.td / 0.02), 1e-6) && t.est === "disparo", `o disparo na tela: t = ${t.td} s (um múltiplo de 20 ms)`);
    ok(v && !v.erro && perto(v.media, 5, 1e-6) && perto(v.h1[0], 100, 1e-6) && fase(v.h1, -90) && v.N === 2000,
       `t₀ = 0 desde o disparo: v com média 5 e h1 = 100 ∠ −90° em 2000 amostras (${v && [v.media, v.h1, v.N, v.erro]})`);
    ok(t.jan === "= 0 … 20 ms desde o disparo" && t.t0 === "0", `a janela: "${t.jan}" (t₀ ${t.t0})`);

    // 2. t₀ = 5 ms pelo campo: a janela anda um quarto de período depois do disparo → h1 ∠ 0°
    await pg.evaluate(`(() => { const c = ${P}, i = c.querySelector(".m-t0"); i.value = "5"; i.dispatchEvent(new Event("change")); })()`);
    await espera(`p.med.tg === 5 && ${vaiMedir} && Math.abs(p.medRes[0].r.harm[0][1]) < 1`);
    t = await tabela(pg);
    const v5 = t.lin[0];
    ok(perto(v5.h1[0], 100, 1e-6) && fase(v5.h1, 0) && t.jan === "= 5 … 25 ms desde o disparo" && t.tg === 5,
       `t₀ = 5 ms desde o disparo: h1 = 100 ∠ 0° ("${t.jan}"; ${v5.h1})`);

    // 3. ◀: o disparo anterior; a tabela é refeita para ele (a chave leva o instante do disparo)
    const td0 = t.td, chave0 = t.chave;
    await pg.evaluate(`${P}.querySelector(".g-ant").click()`);
    await espera(`disparoMed(p, A) != null && Math.abs(disparoMed(p, A) - ${td0}) > 1e-6 && ${vaiMedir}`);
    t = await tabela(pg);
    ok(t.td < td0 - 1e-9 && perto(t.td / 0.02, Math.round(t.td / 0.02), 1e-6) && t.chave !== chave0 && JSON.parse(t.chave).slice(-1)[0][1] === t.td && fase(t.lin[0].h1, 0),
       `◀: o disparo de antes (${td0} → ${t.td} s), a tabela refeita para ele, o mesmo h1 ∠ 0°`);

    // 4. Shift + arrastar no gráfico: a janela de 0 a 20 ms desde o disparo
    const caixa = await pg.evaluate(`(() => { const p = ${P}._painel, r = p.u.over.getBoundingClientRect();
      return { x0: r.left + p.u.valToPos(0, "x"), x1: r.left + p.u.valToPos(20.5, "x"), y: r.top + r.height / 4 }; })()`);   // (no meio está a linha do nível: arrastaria o nível)
    await pg.keyboard.down("Shift");
    await pg.mouse.move(caixa.x0, caixa.y); await pg.mouse.down(); await pg.mouse.move((caixa.x0 + caixa.x1) / 2, caixa.y, { steps: 4 });
    await pg.mouse.move(caixa.x1, caixa.y, { steps: 4 }); await pg.mouse.up();
    await pg.keyboard.up("Shift");
    await espera(`Math.abs(p.med.tg) < 0.1 && p.med.n === 1 && ${vaiMedir} && Math.abs(p.medRes[0].r.harm[0][1] + 90) < 3`);
    t = await tabela(pg);
    ok(perto(t.tg, 0, 0.1) && t.n === 1 && !t.lin[0].erro, `Shift + arrastar de 0 a ~20 ms: t₀ = ${t.tg} ms, ${t.n} período ("${t.jan}")`);
    ok(await pg.evaluate(`(() => { const p = ${P}._painel; return !p.gatZoom; })()`), "o arrasto com Shift não virou zoom");

    // 5. a Potência na mesma janela: P = 100·10/2·cos 30° = 433,0 W (o CC de v não soma: i tem média zero)
    await pg.evaluate(`(() => { const p = ${P}._painel; p.med.tg = 0; p.med.pot.on = true; mudaMed(p); })()`);
    await espera("p.potRes && p.potRes.length && p.potRes[0].r && p.potRes[0].r.P != null");
    const pot = await pg.evaluate(`(() => { const r = ${P}._painel.potRes[0].r; return { P: r.P, Q1: r.Q1, erro: r.erro }; })()`);
    ok(!pot.erro && perto(pot.P, 433.0127, 0.01) && perto(pot.Q1, 250, 0.01), `a Potência desde o disparo: P = ${pot.P && pot.P.toFixed(4)} W, Q₁ = ${pot.Q1 && pot.Q1.toFixed(4)} var`);
    await pg.evaluate(`(() => { const p = ${P}._painel; p.med.pot.on = false; mudaMed(p); })()`);

    // 6. sem disparo na tela (o nível acima do sinal): a tabela diz, não mede um instante qualquer
    await pg.evaluate(`(() => { const p = ${P}._painel; p.gat.nivel = 1000; p.gatK = null; pedeGat(p); })()`);
    await espera("p.gatRes && p.gatRes.A && p.gatRes.A.cab && p.gatRes.A.cab.disparos === 0 && p.medRes && p.medRes[0] && p.medRes[0].r.erro");
    t = await tabela(pg);
    ok(t.td == null && t.lin.every((x) => x.erro === "sem disparo na tela: nada a medir"), `sem disparo (estado ${t.est}): "${t.lin[0].erro}"`);
    await pg.evaluate(`(() => { const p = ${P}._painel; p.gat.nivel = 5; p.gatK = null; guardaLayout(); pedeGat(p); })()`);
    await espera(`disparoMed(p, A) != null && ${vaiMedir} && !p.medRes[0].r.erro`);

    // 7. desligar o gatilho: o t₀ do tempo da rodada (o de antes, 0); religar: o desde o disparo (5)
    await pg.evaluate(`(() => { const p = ${P}._painel; p.med.tg = 5; p.med.t0 = 40; p.gat.on = false; marcaGat(p); criaGrafico(p); })()`);
    await espera("!gatOn(p) && p.medRes && p.medRes[0] && p.medRes[0].r.harm");
    await pg.waitForTimeout(300);
    t = await tabela(pg);
    ok(t.jan === "= 40 … 60 ms" && t.t0 === "40" && fase(t.lin[0].h1, -90), `sem o gatilho: o t₀ do tempo da rodada ("${t.jan}", h1 ∠ ${t.lin[0].h1 && t.lin[0].h1[1].toFixed(2)}°)`);
    await pg.evaluate(`(() => { const p = ${P}._painel; p.gat.on = true; marcaGat(p); guardaLayout(); criaGrafico(p); })()`);
    await espera(`gatOn(p) && disparoMed(p, A) != null && ${vaiMedir}`);
    await pg.waitForTimeout(300);
    t = await tabela(pg);
    ok(t.jan === "= 5 … 25 ms desde o disparo" && t.t0 === "5" && fase(t.lin[0].h1, 0), `religado: de novo desde o disparo ("${t.jan}")`);

    // 8. o layout guardado: recarregar volta no gatilho, com o Medir aberto e o t₀ desde o disparo
    await pg.reload();
    await pg.waitForFunction(`(() => { const c = ${P}; return !!(c && c._painel.u && gatOn(c._painel)); })()`, null, { timeout: 30000 });
    await espera(`disparoMed(p, A) != null && ${vaiMedir}`);
    t = await tabela(pg);
    ok(t.tg === 5 && t.jan === "= 5 … 25 ms desde o disparo" && fase(t.lin[0].h1, 0), `recarregado: o Medir no gatilho volta com t₀ = ${t.tg} ms desde o disparo`);

    // 9. em inglês
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300);
    await pg.evaluate(`(() => { const p = ${P}._painel; mudaMed(p, false); })()`);
    t = await tabela(pg);
    ok(t.jan === "= 5 … 25 ms from the trigger", `em inglês: "${t.jan}"`);
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(200);

    // 10. comparando: a B (A = 50) mede desde o disparo dela
    await pg.goto(PAG + "?so=rodada&a=" + encodeURIComponent(relA) + "&b=" + encodeURIComponent(relB));
    await pg.waitForFunction(`(() => { const c = ${P}; return !!(c && c._painel.u && B); })()`, null, { timeout: 30000 });
    await pg.evaluate(`(() => { const p = ${P}._painel; p.med.tg = 0; mudaMed(p, false); pedeGat(p); })()`);
    await espera(`disparoMed(p, A) != null && disparoMed(p, B) != null && p.medRes && p.medRes.length >= 4 && p.medRes.every((x) => x.r.harm || x.r.erro)`);
    t = await tabela(pg);
    const vA = t.lin.find((x) => /· A/.test(x.nome) && /v/.test(x.nome)), vB = t.lin.find((x) => /· B/.test(x.nome) && /v/.test(x.nome));
    ok(vA && vB && perto(vA.h1[0], 100, 1e-6) && perto(vB.h1[0], 50, 1e-6) && fase(vA.h1, -90) && fase(vB.h1, -90) && Math.abs(t.tdB - t.td) > 1e-3 && perto((t.tdB - 0.005) / 0.02, Math.round((t.tdB - 0.005) / 0.02), 1e-6),
       `comparando: v · A = ${vA && vA.h1[0]}, v · B = ${vB && vB.h1[0]} ∠ ${vB && vB.h1[1].toFixed(2)}° (cada uma desde o seu disparo: ${t.td} / ${t.tdB} s)`);

    // 11. ao vivo: a tabela acompanha o disparo mais novo
    const pv = await ctx.newPage(); pv.on("pageerror", (e) => erros.push(e.message));
    await pv.goto(PAG); await pv.waitForTimeout(800);
    tk = 0; await pub({ tipo: "inicio", meta: { planta: "gecko-maisim", rotulo: "medir_vivo", modelo: "medir_teste.ipes", dt: 1e-5, Ts: 1e-5 } });
    for (let k = 0; k < 4; k++) await pub(lote(2500));
    await pv.waitForFunction(() => [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u) && A && A.dados.t && A.dados.t.length >= 10000, null, { timeout: 30000 });
    await monta(pv, 0);
    const esperaV = (f, ms = 15000) => pv.waitForFunction(`(() => { const c = ${P}; const p = c && c._painel; return !!(p && (${f})); })()`, null, { timeout: ms });
    await esperaV(`disparoMed(p, A) != null && ${vaiMedir}`);
    const tv1 = await tabela(pv);
    for (let k = 0; k < 4; k++) { await pub(lote(2500)); await pv.waitForTimeout(150); }
    await esperaV(`disparoMed(p, A) > ${tv1.td} + 0.03 && ${vaiMedir}`);
    const tv2 = await tabela(pv);
    ok(fase(tv1.lin[0].h1, -90) && fase(tv2.lin[0].h1, -90) && perto(tv2.lin[0].h1[0], 100, 1e-6) && tv2.td > tv1.td + 0.03 && JSON.parse(tv2.chave).slice(-1)[0][1] === tv2.td,
       `ao vivo: a tabela acompanha o disparo mais novo (${tv1.td} → ${tv2.td} s), h1 = 100 ∠ −90° nos dois`);
    await pub({ tipo: "fim" });
    ok(erros.length === 0, `sem erro na página: ${JSON.stringify(erros)}`);
  } catch (e) { ok(false, "erro: " + e.message); }
  finally { if (b) await b.close(); fs.rmSync(PASTA, { recursive: true, force: true }); }
  process.exit(falhas ? 1 : 0);
})();
