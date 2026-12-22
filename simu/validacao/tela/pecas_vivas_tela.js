// instância de teste (MAISIM_TESTE_SIMU troca a porta 7201): a chave, o botão de apertar e o LED no desenho. A aba "Interativos" da
// paleta com as quatro peças; os símbolos próprios (sem a caixa de CI nem número de pino); parada, um clique seleciona, dois
// cliques fecham a chave (com desfazer), as propriedades mudam a posição e a cor; com a rodada andando, um clique na chave e o
// botão segurado mudam o circuito e o LED acende, sem arrastar nem selecionar a peça; o brilho segue a corrente média; no fim,
// o LED apaga e a chave volta; o cartão "segure"; em inglês; o tema escuro; o toque
const { chromium } = require("playwright");
const { esperaNovo, ate } = require("./_edicao");
const B = `http://localhost:${process.env.MAISIM_TESTE_SIMU || "7201"}/maisim/simu/`;
let falhas = 0, n = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); n++; if (!c) falhas++; };
(async () => {
  const b = await chromium.launch();
  // o circuito: tudo menos a SW1 (que o teste põe pela paleta; no celular, chave = true a põe também)
  const monta = (p, chave) => p.evaluate(async (chave) => {
    const c = (op, ...args) => api("editor/cmd", { op, args });
    if (chave) await api("editor/ci", { acao: "inserir", id: "CHAVE", x: 12, y: 8, folha: "0" });
    for (const [id, x, y] of [["BOTAO", 12, 18], ["LED", 30, 8], ["LED", 30, 18]]) await api("editor/ci", { acao: "inserir", id, x, y, folha: "0" });
    const no = async (nome, a, b2) => { await c("INNODE", nome, 0, a); await c("INNODE", nome, 1, b2); };
    await no("SW1", "vcc", "x"); await no("BT1", "vcc", "y"); await no("LED1", "a1", "gnd"); await no("LED2", "a2", "gnd");
    await c("CREATE", "U.1", 4, 12, "U"); await c("SETP", "U.1", "type", 401); await c("SETP", "U.1", "uDC", 5); await c("INNODE", "U.1", 0, "vcc"); await c("OUTNODE", "U.1", 0, "gnd");
    for (const [r, y, a, z] of [["R.1", 10, "x", "a1"], ["R.2", 20, "y", "a2"]]) { await c("CREATE", r, 23, y, "R"); await c("SETP", r, "R", 330); await c("INNODE", r, 0, a); await c("OUTNODE", r, 0, z); }
    novoEstado(await api("editor/estado")); ajusta();
    Object.assign(sim.par, { dt: "1e-05", tfim: "1.2", nome: "pecas_tela", amostras: "2000", amostra: "", velocidade: "0.1" });
  }, chave);

  try {
    const cx = await b.newContext({ viewport: { width: 1600, height: 950 }, hasTouch: true });
    const pg = await cx.newPage();
    await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); } catch (e) { /* sem armazenamento */ } });
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await pg.goto(B + "?novo=1"); await esperaNovo(pg);
    await pg.evaluate(() => maisimI18n.muda("pt")); await ate(pg, () => (ed.cis || []).length > 0, { oque: "os CIs" });

    // 1. a paleta
    await pg.click('#abas button[data-aba="ao_vivo"]'); await pg.waitForTimeout(150);
    const pal = await pg.evaluate(() => ({ aba: document.querySelector('#abas button[data-aba="ao_vivo"]').textContent,
      nomes: [...document.querySelectorAll("#itens .item > span")].map((x) => x.textContent), icones: document.querySelectorAll("#itens .item svg").length }));
    ok(pal.aba === "Interativos" && pal.nomes.sort().join() === "Botão de apertar,Chave,LED,Potenciômetro" && pal.icones === 4, `a aba e as peças: ${JSON.stringify(pal)}`);
    await pg.click('#abas button[data-aba="CI"]'); await pg.waitForTimeout(100);
    ok(!(await pg.$('#itens .item[data-id="CI:LED"]')) && !!(await pg.$('#itens .item[data-id="CI:555"]')), "a aba CI fica só com os chips");
    await pg.fill("#busca", "chave"); await pg.waitForTimeout(100);
    ok(!!(await pg.$('#itens .item[data-id="CI:CHAVE"]')), "a busca acha a chave pelo nome"); await pg.fill("#busca", "");
    await pg.click('#abas button[data-aba="ao_vivo"]'); await pg.waitForTimeout(100);

    // 2. a chave pela paleta; o resto pela API: 5 V – SW1 – 330 Ω – LED1; 5 V – BT1 – 330 Ω – LED2 (verde), sem medidor nenhum
    const tela = (x, y) => pg.evaluate(([gx, gy]) => { const s = $("svg"), m = s.getScreenCTM(), pt = s.createSVGPoint(); pt.x = gx * G; pt.y = gy * G; const q = pt.matrixTransform(m); return [q.x, q.y]; }, [x, y]);
    await pg.click('#itens .item[data-id="CI:CHAVE"]');
    const p0 = await tela(12, 8); await pg.mouse.click(p0[0], p0[1]);
    await ate(pg, () => dados.folhas["0"].elementos.some((e) => e.nome === "SW1"), { oque: "a SW1" });
    await pg.keyboard.press("Escape");
    await monta(pg);
    const meio = (nome) => pg.evaluate((m) => { const g = document.querySelector(`.el.peca[data-peca="0|${m}"] .caixa-peca`), r = g.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }, nome);
    const peca = (nome) => pg.evaluate((m) => { const g = document.querySelector(`.el.peca[data-peca="0|${m}"]`), luz = g.querySelector(".led-luz");
      return { ligada: g.classList.contains("ligada"), mao: g.classList.contains("mao"), brilho: +(g.dataset.brilho || 0), demais: g.classList.contains("led-demais"),
        cor: luz && luz.getAttribute("fill"), dica: g.querySelector("title").textContent, pinos: g.querySelectorAll(".pino-ci").length, txt: [...g.querySelectorAll("text")].map((t) => t.textContent) }; }, nome);
    const elem = (nome) => pg.evaluate((m) => { const e = dados.folhas["0"].elementos.find((q) => q.nome === m); return { x: e.x, y: e.y, peca: e.peca }; }, nome);
    let s = await peca("SW1"), l = await peca("LED1");
    ok(s.txt.includes("SW1") && !s.pinos && !s.txt.includes("CHAVE") && l.txt.includes("LED1") && l.brilho === 0 && !s.ligada && !s.mao, `os símbolos próprios, sem número de pino: ${JSON.stringify(s)}`);
    await pg.screenshot({ path: "pecas_parada.png" });

    // 3. parada: um clique seleciona, dois fecham (o desfazer reabre); as propriedades
    let m = await meio("SW1"); await pg.mouse.click(m[0], m[1]); await pg.waitForTimeout(500);
    ok((await pg.evaluate(() => ed.sel)) === "SW1" && !(await elem("SW1")).peca.ligada, "parada, um clique só seleciona a chave");
    await pg.mouse.dblclick(m[0], m[1]);
    await ate(pg, () => dados.folhas["0"].elementos.find((e) => e.nome === "SW1").peca.ligada, { oque: "a chave fechada", prazo: 8000 });
    ok((await peca("SW1")).ligada, "dois cliques fecham a chave no desenho");
    await pg.evaluate(() => desfazer()); await ate(pg, () => !dados.folhas["0"].elementos.find((e) => e.nome === "SW1").peca.ligada, { oque: "o desfazer", prazo: 8000 });
    ok(!(await peca("SW1")).ligada, "o desfazer a abre de novo");
    await pg.evaluate(() => { seleciona(dados.folhas["0"].elementos.find((e) => e.nome === "LED2")); mostraPainelProps(); });
    await pg.selectOption("#p-peca-cor", "verde"); await ate(pg, () => dados.folhas["0"].elementos.find((e) => e.nome === "LED2").peca.cor === "verde", { oque: "a cor", prazo: 8000 });
    l = await peca("LED2"); ok(l.cor === "#22d65b", `a cor pelas propriedades: ${l.cor}`);
    await pg.evaluate(() => seleciona(dados.folhas["0"].elementos.find((e) => e.nome === "SW1")));
    ok((await pg.$eval("#p-peca-chave", (x) => x.selectedOptions[0].textContent)) === "aberta", "a posição da chave nas propriedades");
    await pg.evaluate(() => seleciona(null));

    // 4. a rodada: a chave e o botão pela mão, o LED aceso
    const x0 = await elem("SW1"), viva = (nome, cond, seg = 8000) => pg.waitForFunction(([q, c]) => { const g = document.querySelector(`.el.peca[data-peca="0|${q}"]`); return g && new Function("g", "return " + c)(g); }, [nome, cond], { timeout: seg }).then(() => true, () => false);
    await pg.click("#bt-play");
    ok(await viva("SW1", "g.classList.contains('mao')", 20000), `${await pg.evaluate(() => sim.estado + " " + $("msg").textContent)} — com a rodada andando, a chave é da mão`);
    ok((await peca("LED1")).brilho === 0, "com a chave aberta, o LED apagado");
    m = await meio("SW1"); await pg.mouse.click(m[0], m[1]);
    ok((await peca("SW1")).ligada && /^fechada$/.test(await pg.$eval('#vivos .vv[data-alvo="SW1"] .vv-chave', (x) => x.textContent)), "um clique fecha a chave na hora, e o cartão diz fechada");
    ok(await viva("LED1", "+g.dataset.brilho > 0.9"), `e o LED1 acende: ${JSON.stringify(await peca("LED1"))}`);
    ok(/^LED1: 9[.,]\d+ mA de média/.test((await peca("LED1")).dica) && (await peca("LED2")).brilho === 0, `a dica diz a corrente (${(await peca("LED1")).dica}) e o LED2 fica apagado`);
    m = await meio("BT1"); await pg.mouse.move(m[0], m[1]); await pg.mouse.down();
    ok(await viva("LED2", "+g.dataset.brilho > 0.9") && (await peca("BT1")).ligada, "com o botão segurado, o LED2 acende");
    await pg.screenshot({ path: "pecas_rodando.png" });
    await pg.mouse.move(m[0] + 90, m[1] + 60); await pg.mouse.up();
    ok(await viva("LED2", "+g.dataset.brilho === 0") && !(await peca("BT1")).ligada, "soltar (mesmo fora dele) apaga o LED2");
    const x1 = await elem("SW1"), b1 = await elem("BT1");
    ok(x1.x === x0.x && x1.y === x0.y && b1.x === 12 && (await pg.evaluate(() => ed.sel)) !== "BT1", "a mão não arrastou nem selecionou nada");
    // o toque
    m = await meio("SW1"); await pg.touchscreen.tap(m[0], m[1]);
    ok(await viva("LED1", "+g.dataset.brilho === 0") && !(await peca("SW1")).ligada, "o toque abre a chave (uma vez só) e o LED1 apaga");
    m = await meio("SW1"); await pg.mouse.click(m[0], m[1]); await viva("LED1", "+g.dataset.brilho > 0.9");
    // o cartão
    const c = await pg.evaluate(() => [...document.querySelectorAll("#vivos .vv")].map((v) => `${v.dataset.alvo}:${v.querySelector("button").textContent}`));
    ok(c.length === 2 && c.some((x) => /BT1:segure/.test(x)), `o cartão: ${c.join(" · ")}`);
    const bt = await pg.$("#vivos .vv-aperta"); const bb = await bt.boundingBox(); await pg.mouse.move(bb.x + 5, bb.y + 5); await pg.mouse.down();
    const acendeu = await viva("LED2", "+g.dataset.brilho > 0.9"); await pg.mouse.up();
    ok(acendeu && await viva("LED2", "+g.dataset.brilho === 0"), "segurar pelo cartão faz o mesmo");
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(400);
    ok(/mean$/.test((await peca("LED1")).dica), `em inglês: ${(await peca("LED1")).dica}`); await pg.evaluate(() => maisimI18n.muda("pt"));
    await pg.evaluate(() => api("editor/parar", {})).catch(() => {});
    await pg.waitForFunction(() => !["preparando", "rodando", "pausada"].includes(sim.estado), null, { timeout: 40000 }); await pg.waitForTimeout(300);
    s = await peca("SW1"); l = await peca("LED1");
    ok(!s.ligada && !s.mao && l.brilho === 0, `no fim, a chave volta à posição de antes e o LED apaga: ${JSON.stringify({ s: s.ligada, l: l.brilho })}`);

    // 5. o tema escuro e o circuito guardado sem a mudança da mão
    await pg.evaluate(() => { document.documentElement.dataset.tema = "escuro"; dispatchEvent(new Event("maisim-tema")); }); await pg.waitForTimeout(200);
    await pg.screenshot({ path: "pecas_escuro.png" });

    // 6. no celular (?movel=1): o toque na chave a fecha, sem arrastar a folha, e o LED acende
    await pg.evaluate(() => { window.onbeforeunload = null; }); await pg.close({ runBeforeUnload: false });
    const cm = await b.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true, locale: "pt-BR" }), pm = await cm.newPage();
    pm.on("pageerror", (e) => erros.push("celular: " + e.message)); pm.on("dialog", (d) => d.dismiss());
    await pm.goto(B + "?movel=1"); await ate(pm, () => typeof dados !== "undefined" && dados && dados.editor && ed.ligado, { oque: "o editor no celular", prazo: 30000 });
    await pm.evaluate(() => api("editor/novo", { descartar: true })); await monta(pm, true);
    await pm.evaluate(() => { sim.par.nome = "pecas_movel"; $("bt-play").click(); });
    const vm = (nome, cond, seg = 8000) => pm.waitForFunction(([q, c2]) => { const g = document.querySelector(`.el.peca[data-peca="0|${q}"]`); return g && new Function("g", "return " + c2)(g); }, [nome, cond], { timeout: seg }).then(() => true, () => false);
    const pronta = await vm("SW1", "g.classList.contains('mao')", 20000), ver0 = await pm.evaluate(() => `${ver.x},${ver.y}`);
    const q = await pm.evaluate(() => { const r = document.querySelector('.el.peca[data-peca="0|SW1"] .caixa-peca').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2, r.width]; });
    await pm.touchscreen.tap(q[0], q[1]);
    ok(pronta && await vm("LED1", "+g.dataset.brilho > 0.9") && await vm("SW1", "g.classList.contains('ligada')") && ver0 === await pm.evaluate(() => `${ver.x},${ver.y}`), `no celular, o toque fecha a chave e o LED1 acende (a peça com ${q[2].toFixed(0)} px)`);
    await pm.screenshot({ path: "pecas_movel.png" }); await pm.evaluate(() => api("editor/parar", {})).catch(() => {});
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); }
  await b.close();
  console.log(falhas ? `${falhas} falha(s) (${n})` : `tudo certo (${n})`);
  process.exit(falhas ? 1 : 0);
})();
