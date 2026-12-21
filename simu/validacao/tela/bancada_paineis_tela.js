// instância de teste (7200 → 7201, 7202), à mão (fora da bateria): o Scope de bancada de ponta a ponta, com o simulador de
// teste publicando no scope dela (MAISIM_PUBLICA_SCOPE=http://127.0.0.1:7202; o perfil de teste não publica: o scope da
// instância é compartilhado). Na bateria, a página fica no bancada_scope_paineis_tela (instância isolada, mensagens da
// bancada de mentira) e a captura no bancada_api. Marcelo, 19/12/2026: "o scope mostra o presente, como um osciloscópio de
// bancada". Com uma bancada rodando, o painel ganha Bancada ▾: Janela, Rolagem (a tendência de toda a sessão, mín/máx por
// coluna) e Mostrador (o valor atual, a média e o eficaz da janela); o modo fica no layout; o Gatilho funciona na bancada;
// "Capturar a tela" grava a janela, o mostrador e a tendência numa gravação que a lista diz de onde veio e que abre com a
// Rolagem e o Mostrador; o Parar grava o mesmo; numa rodada com fim o botão some e o painel avisa; em inglês
const { chromium } = require("playwright");
const { entraNaEdicao, caminho } = require("./_edicao");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const SCOPE = "http://localhost:7200/maisim/scope/";
(async () => {
  const b = await chromium.launch();
  try {
    const ctx = await b.newContext({ viewport: { width: 1600, height: 1000 } });
    await ctx.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); localStorage.setItem("maisim-simu-salvar-antes", "0"); } catch (e) { /* ok */ } });
    const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push("simu: " + e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await pg.goto("http://localhost:7201/maisim/simu/?modelo=" + encodeURIComponent(caminho(require("os").homedir() + "/.cache/maisim_teste/circuitos/exemplo_cascata_hb.ipes")));
    await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
    await entraNaEdicao(pg, { ok: ".modal .m-ok" });
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);
    // o circuito: CONST.1 (u = 1) → INT.1 (y, uma rampa) e SIGNAL.1 (s, seno de 50 Hz), sem controle em Python
    await pg.evaluate(async () => {
      await api("editor/novo", { descartar: true }); const c = (op, args) => api("editor/cmd", { op, args });
      for (const a of [["CONST.1", 10, 10, "CONST"], ["INT.1", 20, 10, "INT"], ["SIGNAL.1", 10, 20, "SIGNAL"]]) await c("CREATE", a);
      await c("OUTNODE", ["CONST.1", 0, "u"]); await c("INNODE", ["INT.1", 0, "u"]); await c("OUTNODE", ["INT.1", 0, "y"]); await c("OUTNODE", ["SIGNAL.1", 0, "s"]);
      await c("SETP", ["CONST.1", "const", 1]); await c("SETP", ["INT.1", "a1", 1]);
      for (const [k, v] of [["type", 402], ["amplMAX", 1], ["f", 50]]) await c("SETP", ["SIGNAL.1", k, v]);
      const cfg = (await api("editor/controle")).controle;
      await api("editor/controle", { controle: { ...cfg, ativo: false, atuacoes: [], acionamentos: [], vivos: [] } });
      novoEstado(await api("editor/estado")); ajusta();
      Object.assign(sim.par, { dt: "1e-05", tfim: "0.04", nome: "bancada_paineis", amostras: "400", amostra: "0.0001", velocidade: "", bancada: "1" });
    });
    await pg.click("#bt-play");
    await pg.waitForFunction(() => sim.ultimaRodada && sim.ultimaRodada.bancada && sim.ultimaRodada.t > 0.2, null, { timeout: 30000 });

    // 1. o Scope ao vivo na bancada: o botão Bancada ▾ aparece; Rolagem e Mostrador pelo menu do painel
    const sc = await ctx.newPage();
    sc.on("pageerror", (e) => erros.push("scope: " + e.message)); sc.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await sc.goto(SCOPE);                                // o layout do zero (só desta vez: o recarregar do item 4 o quer guardado)
    await sc.evaluate(() => { for (const k of Object.keys(localStorage)) if (k.startsWith("maisim-scope-layout")) localStorage.removeItem(k); });
    await sc.reload(); await sc.evaluate(() => maisimI18n.muda("pt"));
    await sc.waitForFunction(() => A && A.meta && A.meta.bancada && A.bancada && A.bancada.tendencia && paineis().some((p) => p.u), null, { timeout: 30000 });
    const vis = await sc.evaluate(() => { const p = paineis()[0], bt = p.el.querySelector(".b-banc");
      return { corpo: document.body.classList.contains("com-bancada"), botao: getComputedStyle(bt).display !== "none" && bt.offsetWidth > 0, txt: bt.textContent,
        captura: !$("bt-captura").hidden, abrir: !$("bt-captura-abrir").hidden }; });
    ok(vis.corpo && vis.botao && vis.txt === "Run ▾" && vis.captura && !vis.abrir, `com a bancada ao vivo: Bancada ▾ no painel e "Capturar a tela" em cima ${JSON.stringify(vis)}`);
    // o painel: y e s; pelo menu, Rolagem
    await sc.evaluate(() => { const p = paineis()[0]; p.sinais = ["y", "s"]; guardaLayout(); criaGrafico(p); });
    await sc.click(".cartao .b-banc");
    const menu = await sc.evaluate(() => [...document.querySelectorAll(".menu-banc .b-modo b")].map((x) => x.textContent));
    ok(menu.join("|") === "Janela|Rolagem|Mostrador", `o menu Bancada ▾: ${JSON.stringify(menu)}`);
    await sc.click(".menu-banc [data-b=rolagem]");
    await sc.waitForFunction(() => { const p = paineis()[0]; return p.banc === "rolagem" && p.u && p.u.data[0].length > 3; }, null, { timeout: 15000 });
    const r1 = await sc.evaluate(() => { const p = paineis()[0], d = p.u.data, n = d[0].length, ultimo = (a) => { for (let k = a.length - 1; k >= 0; k--) if (a[k] != null) return a[k]; return null; };
      return { n, series: p.u.series.length, bandas: (p.u.bands || []).length, x0: d[0][0], x1: d[0][n - 1], yMax: ultimo(d[1]), yMin: ultimo(d[2]), sMax: Math.max(...d[3].filter((v) => v != null)), sMin: Math.min(...d[4].filter((v) => v != null)),
        nota: p.area.querySelector(".banc-nota").textContent, gat: p.el.querySelector(".b-gat").offsetWidth, med: p.el.querySelector(".b-med").offsetWidth,
        legenda: [...p.u.root.querySelectorAll(".u-legend .u-series")].filter((l) => l.style.display !== "none").length }; });
    ok(r1.series === 5 && r1.bandas === 2 && r1.legenda === 3 && r1.x0 === 0 && r1.x1 > 0.15,
       `a Rolagem: o máx e o mín de cada sinal com a faixa entre eles, desde o começo da sessão (${r1.n} colunas, de ${r1.x0.toFixed(3)} a ${r1.x1.toFixed(3)} s)`);
    ok(Math.abs(r1.yMax - r1.x1) < 0.05 * Math.max(1, r1.x1) && r1.yMin <= r1.yMax && r1.sMax > 0.95 && r1.sMin < -0.95,
       `a Rolagem mostra o que a bancada fez: a rampa y ≈ t (${r1.yMax.toFixed(3)} em ${r1.x1.toFixed(3)} s) e o seno entre −1 e 1 (${r1.sMin.toFixed(2)} … ${r1.sMax.toFixed(2)})`);
    ok(/colunas de .* · arraste para ampliar/.test(r1.nota) && r1.gat === 0 && r1.med === 0, `a nota da Rolagem ("${r1.nota}"), sem Gatilho e Medir no modo`);
    // a rolagem anda sozinha (a tendência chega ~1 vez/s)
    await sc.waitForFunction((x) => { const d = paineis()[0].u.data[0]; return d[d.length - 1] > x + 0.05; }, r1.x1, { timeout: 20000 });
    ok(true, "a Rolagem anda sozinha com a bancada");
    // a legenda: o mín e o máx da coluna sob o cursor (os valores reais)
    const leg = await sc.evaluate(() => { const p = paineis()[0]; p.u.setCursor({ left: p.u.bbox.width / (devicePixelRatio || 1) * 0.6, top: 20 });
      return [...p.u.root.querySelectorAll(".u-legend .u-series")].filter((l) => l.style.display !== "none").map((l) => l.textContent); });
    ok(leg.length === 3 && / … /.test(leg[1]) && / … /.test(leg[2]), `a legenda mostra o mín … máx da coluna: ${JSON.stringify(leg)}`);
    // zoom no tempo e duplo clique volta (o uPlot aplica a escala no microtask seguinte: lida depois de uma volta)
    const escala = () => sc.evaluate(() => new Promise((r) => setTimeout(() => { const p = paineis()[0], d = p.u.data[0]; r({ x: [p.u.scales.x.min, p.u.scales.x.max], fim: d[d.length - 1] }); }, 50)));
    await sc.evaluate(() => { const p = paineis()[0], d = p.u.data[0]; p.rolZoom = [d[0], (d[0] + d[d.length - 1]) / 2]; atualizaRol(p); });   // o meio do tempo (as colunas não são iguais: a bancada muda de ritmo)
    const zc = await escala();
    await sc.evaluate(() => reseta(paineis()[0]));
    const zs = await escala();
    ok(zc.x[1] < zc.x[0] + (zc.fim - zc.x[0]) * 0.6 && Math.abs(zs.x[1] - zs.fim) < 1e-9, `o zoom no tempo da Rolagem e o voltar a ver tudo (${zc.x.map((v) => v.toFixed(3))} → ${zs.x.map((v) => v.toFixed(3))})`);

    // 2. o Mostrador num painel novo: u, y e s; os números andam
    await sc.evaluate(() => { const p = adicionaPainel({ titulo: "Números", sinais: ["u", "y", "s"] }); p.el.dataset.teste = "most"; guardaLayout(); });
    await sc.click("[data-teste=most] .b-banc"); await sc.click("[data-teste=most] .menu-banc [data-b=mostrador]");
    await sc.waitForFunction(() => { const t = document.querySelector("[data-teste=most] table.most"); return t && t.querySelector("tr[data-c=u] .v-atual").textContent !== "–"; }, null, { timeout: 15000 });
    const m1 = await sc.evaluate(() => ({ cab: [...document.querySelectorAll("[data-teste=most] th")].map((x) => x.textContent),
      l: Object.fromEntries([...document.querySelectorAll("[data-teste=most] tr[data-c]")].map((l) => [l.dataset.c, ["v-atual", "v-media", "v-eficaz"].map((c) => +l.querySelector("." + c).textContent)])),
      nota: document.querySelector("[data-teste=most] .banc-nota").textContent }));
    ok(m1.cab.join("|") === "Sinal|Agora|Média|Eficaz" && m1.l.u[0] === 1 && m1.l.u[1] === 1 && m1.l.u[2] === 1 && Math.abs(m1.l.s[2] - Math.SQRT1_2) < 0.02 && Math.abs(m1.l.s[1]) < 0.05 && /^agora: t = .+ · média e eficaz: a janela de .+ em .+/.test(m1.nota),
       `o Mostrador: u = 1 (agora, média e eficaz), o seno com média ≈ 0 e eficaz ≈ 1/√2 (${m1.l.s}), "${m1.nota}"`);
    await sc.waitForFunction((y) => +document.querySelector("[data-teste=most] tr[data-c=y] .v-atual").textContent > y + 0.02, m1.l.y[0], { timeout: 15000 });
    ok(true, "o Mostrador anda com a bancada (a rampa y sobe)");

    // 3. o Gatilho na bancada: no seno, a varredura cruza o nível no disparo (a varredura de 10 ms numa tela de 40 ms: o
    // disparo cabe em 30 ms, mais que um período de 20 ms — sempre há uma subida pelo zero)
    await sc.evaluate(() => { const p = adicionaPainel({ titulo: "Gatilho", sinais: ["s"], gat: { on: true, fonte: "s", borda: "subida", nivel: 0, hist: 0.05, janela: 0.01, pre: 0.1, modo: "auto", n: 1 } }); p.el.dataset.teste = "gat"; guardaLayout(); });
    await sc.waitForFunction(() => { const p = paineis().find((q) => q.el.dataset.teste === "gat"); return p && p.gatRes && p.gatRes.A && p.gatRes.A.status === 200 && p.gatRes.A.cab.estado === "disparo"; }, null, { timeout: 20000 });
    const g = await sc.evaluate(() => { const p = paineis().find((q) => q.el.dataset.teste === "gat"), r = p.gatRes.A, v = r.varr[r.varr.length - 1].s, x = r.x;
      let k = 0; while (k < x.length - 1 && x[k] < 0) k++; return { y0: v[k], estado: r.cab.estado }; });
    ok(Math.abs(g.y0) < 0.1 && g.estado === "disparo", `o Gatilho na bancada: a varredura cruza o nível no disparo (s(0) = ${g.y0.toFixed(3)}, ${g.estado})`);

    // 4. o layout guarda os modos: recarregada, a página volta com a Rolagem e o Mostrador
    await sc.reload(); await sc.evaluate(() => maisimI18n.muda("pt"));
    await sc.waitForFunction(() => A && A.bancada && paineis().length >= 3, null, { timeout: 30000 });
    const modos = await sc.evaluate(() => paineis().map((p) => p.banc || (gatOn(p) ? "gat" : "janela")));
    ok(modos.slice(0, 3).join(",") === "rolagem,mostrador,gat", `o layout guarda os modos dos painéis: ${modos}`);

    // 5. Capturar a tela: a captura na pasta da bancada; a lista diz o que é; abre com a Rolagem e o Mostrador
    await sc.waitForFunction(() => !$("bt-captura").hidden, null, { timeout: 10000 });
    await sc.click("#bt-captura");
    await sc.waitForFunction(() => /captura \d+ gravada/.test($("status").textContent), null, { timeout: 15000 });
    const cap = await sc.evaluate(() => ({ st: $("status").textContent, arq: capturaFeita && capturaFeita.arq, abrir: !$("bt-captura-abrir").hidden }));
    ok(/^captura 1 gravada \(t = .+\)/.test(cap.st) && /bancada_paineis\/scope_bancada_paineis_captura1\.npz$/.test(cap.arq) && cap.abrir,
       `"Capturar a tela": "${cap.st}" (${cap.arq})`);
    await sc.click("#bt-captura-abrir");
    await sc.waitForFunction(() => modo === "comparar" && A && A.arq && /captura1/.test(A.arq) && A.bancada, null, { timeout: 20000 });
    await sc.waitForFunction(() => paineis()[0].u && document.querySelector("table.most tr[data-c=u] .v-atual"), null, { timeout: 15000 });
    const ab = await sc.evaluate(() => ({ rot: $("sel-a").selectedOptions[0].textContent, origem: A.meta.origem, n: A.dados.t.length, rol: paineis()[0].u.data[0].length,
      u: document.querySelector("table.most tr[data-c=u] .v-atual").textContent, botao: !$("bt-captura").hidden }));
    ok(/captura 1 do Run em .+ \(janela de 0\.04 s em .+\)/.test(ab.rot) && ab.origem === "captura" && ab.n === 401 && ab.rol > 3 && ab.u === "1" && !ab.botao,
       `a captura aberta no Carregar: "${ab.rot}", a janela (${ab.n} amostras), a Rolagem (${ab.rol} colunas) e o Mostrador (u = ${ab.u}); sem o botão de capturar`);

    // 6. de volta ao ao vivo; o Parar: o botão some, e a gravação do Parar abre com a Rolagem e diz o que é
    await sc.click("#bt-vivo");
    await sc.waitForFunction(() => A && A.bancada && !$("bt-captura").hidden, null, { timeout: 20000 });
    await pg.click("#bt-parar");
    await pg.waitForFunction(() => sim.estado === "parada", null, { timeout: 30000 });
    await sc.waitForFunction(() => $("bt-captura").hidden && A && A.terminou, null, { timeout: 15000 });
    const arqFim = await pg.evaluate(() => sim.ultimaRodada.arquivo);
    await sc.evaluate(async (arq) => { entraComparar("carregar"); await listaRodadas(); $("sel-a").value = arq; await carregaEscolhidas(); }, arqFim);
    await sc.waitForFunction(() => A && A.arq && A.bancada && paineis()[0].u, null, { timeout: 20000 });
    const pf = await sc.evaluate(() => ({ rot: $("sel-a").selectedOptions[0].textContent, origem: A.meta.origem, rol: paineis()[0].u.data[0].length, x1: paineis()[0].u.data[0].slice(-1)[0], t1: A.meta.bancada.t1 }));
    ok(/Run: a última janela \(0\.04 s em .+\)/.test(pf.rot) && pf.origem === "bancada" && pf.rol > 3 && Math.abs(pf.x1 - pf.t1) < 0.05 * Math.max(1, pf.t1),
       `a gravação do Parar: "${pf.rot}", com a Rolagem até o fim (${pf.x1.toFixed(3)} s; a janela termina em ${pf.t1.toFixed(3)} s)`);

    // 7. uma rodada com fim: sem Bancada ▾ (a não ser no painel já num modo dela, que avisa)
    await pg.evaluate(() => { Object.assign(sim.par, { bancada: "0", tfim: "0.02", nome: "com_fim_paineis" }); });
    await pg.click("#bt-play");
    await pg.waitForFunction(() => sim.estado === "fim", null, { timeout: 30000 });
    const arqCom = await pg.evaluate(() => sim.ultimaRodada.arquivo);
    await sc.evaluate(async (arq) => { await listaRodadas(); $("sel-a").value = arq; await carregaEscolhidas(); }, arqCom);
    await sc.waitForFunction((arq) => A && A.arq === arq, arqCom, { timeout: 20000 });
    await sc.waitForTimeout(500);
    const cf = await sc.evaluate(() => ({ corpo: document.body.classList.contains("com-bancada"),
      bt: paineis().map((p) => getComputedStyle(p.el.querySelector(".b-banc")).display), aviso: (paineis()[0].area.querySelector(".vazio") || {}).textContent || "" }));
    ok(!cf.corpo && cf.bt[0] !== "none" && cf.bt[2] === "none" && /a rolagem e o mostrador são do Run/.test(cf.aviso),
       `numa rodada com fim: Bancada ▾ só no painel já num modo dela, que avisa ("${cf.aviso.slice(0, 50)}…"; ${cf.bt})`);
    await sc.click(".cartao .b-banc"); await sc.click(".menu-banc [data-b=janela]");
    await sc.waitForFunction(() => !paineis()[0].banc && paineis()[0].u && getComputedStyle(paineis()[0].el.querySelector(".b-banc")).display === "none", null, { timeout: 10000 });
    ok(true, "de volta a Janela, o painel desenha a rodada e o botão some");

    // 8. em inglês (a gravação do Parar: o Mostrador no 2º painel, a lista e o eixo da Rolagem)
    await sc.evaluate(async (arq) => { maisimI18n.muda("en"); await listaRodadas(); $("sel-a").value = arq; await carregaEscolhidas(); }, arqFim);
    await sc.waitForFunction(() => A && A.bancada && paineis()[1].el.querySelector("th"), null, { timeout: 20000 });
    await sc.evaluate(() => { const p = paineis()[0]; p.banc = "rolagem"; marcaBanc(p); criaGrafico(p); });
    const en = await sc.evaluate(() => { const p = paineis()[1]; return { bt: p.el.querySelector(".b-banc").textContent, cab: [...p.el.querySelectorAll("th")].map((x) => x.textContent),
      rot: $("sel-a").selectedOptions[0].textContent, eixo: (paineis()[0].u && paineis()[0].u.series[0].label) || "" }; });
    ok(en.bt === "Continuous ▾" && en.cab.join("|") === "Signal|Now|Mean|RMS" && /Continuous: the last window/.test(en.rot) && en.eixo === "continuous-run time",
       `em inglês: ${JSON.stringify(en)}`);

    ok(!erros.length, `sem erro de JavaScript nem diálogo do navegador${erros.length ? ": " + erros.join(" | ") : ""}`);
  } catch (e) {
    ok(false, "o teste caiu: " + e.message);
  } finally {
    await b.close();
  }
  console.log(falhas ? `\n${falhas} FALHA(S)` : "\nTUDO OK");
  process.exit(falhas ? 1 : 0);
})();
