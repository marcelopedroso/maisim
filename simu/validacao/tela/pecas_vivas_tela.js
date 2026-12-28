// instância de teste: a chave, o botão de apertar e o LED no desenho. A aba "Interativos" da
// paleta com as quatro peças (o potenciômetro de 2 pinos vem das propriedades dele); os símbolos próprios (sem a caixa de CI nem número de pino); parada, um clique seleciona, dois
// cliques fecham a chave (com desfazer), as propriedades mudam a posição e a cor; com a rodada andando, um clique na chave e o
// botão segurado mudam o circuito e o LED acende, sem arrastar nem selecionar a peça; o brilho segue a corrente média; no fim,
// o LED apaga e a chave volta; o cartão "segure"; em inglês; o tema escuro; o toque
const { chromium } = require("playwright");
const { esperaNovo, ate } = require("./_edicao");
const { SIMU_URL } = require("./_servidor.js");
const B = SIMU_URL + "/maisim/simu/";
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

  // a posição de uma peça no servidor, com a rodada andando (perguntada daqui: o waitForFunction não espera a resposta de uma função async)
  const noSrv = async (p, nome, pos) => { for (let k = 0; k < 40; k++) { if (await p.evaluate(async ([m, x]) => (((await api("editor/rodada")).vivos || []).find((v) => v.alvo === m) || {}).valor === x, [nome, pos])) return true; await p.waitForTimeout(200); } return false; };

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
    ok(!!(await pg.$('#itens .item[data-id="CI:CHAVE"]')), "a busca acha a chave pelo nome");
    await pg.fill("#busca", "resistor variável"); await pg.waitForTimeout(100);
    ok(!!(await pg.$('#itens .item[data-id="CI:POT"]')) && !(await pg.$('#itens .item[data-id="CI:RVAR"]')), "quem busca \"resistor variável\" acha o Potenciômetro, e só ele"); await pg.fill("#busca", "");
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

    // o balão do ponteiro (O2, 28/12, gravando o vídeo do Run: dizia "CI fechado… folha de dados (clique para ver)" numa chave): o que a
    // mão faz em cada peça, sem repetir o nome dela; o CI de verdade continua com a folha de dados (ci_tela)
    const balao = async (nome) => { const [x, y] = await meio(nome); await pg.mouse.move(x + 3, y); await pg.mouse.move(x, y); await pg.waitForTimeout(80);
      return pg.evaluate(() => { const d = $("dica"); return d.style.display === "none" ? "" : d.innerText.replace(/\s+/g, " "); }); };
    const parados = [await balao("SW1"), await balao("BT1"), await balao("LED1")]; await pg.mouse.move(5, 5);
    ok(/dois cliques abrem ou fecham/.test(parados[0]) && /segure para fechar/.test(parados[1]) && /acende com a simulação/.test(parados[2]) && ["Chave", "Botão de apertar", "LED"].every((q, i) => parados[i].includes(`· ${q} `)) && parados.every((q) => !/folha de dados|CI fechado/.test(q) && !/(SW1|BT1|LED1):/.test(q)),
       `o balão diz o que a mão faz: ${JSON.stringify(parados)}`);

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
    const vivos = [await balao("SW1"), await balao("BT1"), await balao("LED1")];
    ok(/clique para abrir ou fechar/.test(vivos[0]) && !/dois cliques/.test(vivos[0]) && /segure para fechar/.test(vivos[1]) && /mA de média/.test(vivos[2]) && vivos.every((q) => !/folha de dados/.test(q)), `e com a simulação rodando: ${JSON.stringify(vivos)}`);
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

    // 4b. o potenciômetro (Marcelo, 23/12: "a seta em cima do resistor, arrastando no sentido do resistor, e ele ser só potenciômetro"):
    // a seta corre ao longo do corpo e anda junto com o mouse, com a rodada andando (a peça inteira serve) e parada (só a seta). O RV1
    // é o de 2 pinos, em série com o LED; o POT1, o de 3, um divisor
    await pg.evaluate(async () => { const c = (op, ...args) => api("editor/cmd", { op, args });
      await api("editor/novo", { modo: "descartar" }); await api("editor/ci", { acao: "inserir", id: "RVAR", x: 16, y: 8, folha: "0" });
      await api("editor/ci", { acao: "inserir", id: "LED", x: 28, y: 9, folha: "0" }); await api("editor/ci", { acao: "inserir", id: "POT", x: 16, y: 18, folha: "0" });
      for (const [n, k, r] of [["RV1", 0, "vcc"], ["RV1", 1, "a"], ["LED1", 0, "a"], ["LED1", 1, "gnd"], ["POT1", 0, "vcc"], ["POT1", 1, "w"], ["POT1", 2, "gnd"]]) await c("INNODE", n, k, r);
      await c("CREATE", "U.1", 6, 14, "U"); await c("SETP", "U.1", "type", 401); await c("SETP", "U.1", "uDC", 5); await c("INNODE", "U.1", 0, "vcc"); await c("OUTNODE", "U.1", 0, "gnd");
      novoEstado(await api("editor/estado")); ajusta(); Object.assign(sim.par, { nome: "pecas_rv", bancada: "1", tfim: "0.5", velocidade: "0.1" }); });
    const giro = (nome) => pg.evaluate((m) => { const g = document.querySelector(`.el.peca[data-peca="0|${m}"]`), l = $("vivos").querySelector(`.vv[data-alvo="${m}"]`), q = g.querySelector(".gira-seta").getBoundingClientRect(), e = dados.folhas["0"].elementos.find((x) => x.nome === m);
      return { pos: +g.dataset.pos, txt: g.querySelector(".gira-valor").textContent, gira: g.classList.contains("gira"), seta: [q.x + q.width / 2, q.y + q.height / 2], lugar: `${e.x},${e.y}`, n: dados.desfazer.n, ultimo: dados.desfazer.ultimo,
        cartao: l && l.querySelector("output").textContent, rg: l && +l.querySelector("input").value, ver: `${ver.x},${ver.w}`, dica: g.querySelector("title").textContent }; }, nome);
    let g0 = await giro("RV1"); const gp = await giro("POT1");
    ok(g0.pos === 50 && g0.txt === "5 kΩ [10 kΩ] · 50 %" && !g0.gira && gp.pos === 50 && gp.txt === "5 kΩ [10 kΩ] · 50 %" && gp.dica.endsWith("\nA–W: 5 kΩ · W–B: 5 kΩ"), `parado, o desenho diz a resistência: ${JSON.stringify([g0.txt, gp.txt, gp.dica])}`);
    const giros = [await balao("RV1"), await balao("POT1")];
    ok(giros.every((q) => /arraste a seta/.test(q) && !/folha de dados/.test(q)) && /A–W: 5 kΩ/.test(giros[1]), `o balão do potenciômetro: ${JSON.stringify(giros)}`);
    // a resistência que o circuito vê (Marcelo, 23/12: "se é de 10k e está no 50 %, mostrar 5k [10k] · 50 %"): com o W no B, do A ao W;
    // com o W no A, do W ao B; com o W solto, o R inteiro, e o desenho diz por quê (os valores contra a simulação: pecas_vivas_api, 12).
    // O trecho pintado do resistor é essa parte (de 0 a 1, ao longo do corpo)
    const wEm = (rede) => pg.evaluate(async (rede) => { await api("editor/pot", { nome: "POT1", folha: "0", pos: rede === "w" ? 50 : 15 }); await api("editor/cmd", { op: "INNODE", args: ["POT1", 1, rede] }); novoEstado(await api("editor/estado"));
      const g = document.querySelector('.el.peca[data-peca="0|POT1"]'), c = g.querySelector(".gira-corpo").getBBox(), t = g.querySelector(".gira-trecho").getBBox();
      return [dados.cursores["0"].POT1, g.querySelector(".gira-valor").textContent, +((t.x - c.x) / c.width).toFixed(2), +((t.x + t.width - c.x) / c.width).toFixed(2)]; }, rede);
    const wr = [await wEm("gnd"), await wEm("vcc"), await wEm("")]; await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300); wr.push((await giro("POT1")).txt); await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(200);
    ok(JSON.stringify(wr) === JSON.stringify([["B", "1.5 kΩ [10 kΩ] · 15 %", 0, 0.15], ["A", "8.5 kΩ [10 kΩ] · 15 %", 0.15, 1], ["solto", "10 kΩ · 15 % · W solto", 0, 1], "10 kΩ · 15 % · W open"]), `o valor e o trecho pintado seguem onde o W está ligado: ${JSON.stringify(wr)}`);
    // o desenho, em toda posição: o fio sai do pino W (ou, com 2 pinos, do lado do B), só na horizontal e na vertical, e acaba na base da
    // seta; a ponta da seta encosta no corpo e anda com a posição, da ponta do A à do B
    const cursor = (nome, pos) => pg.evaluate(([nome, pos]) => { const e = dados.folhas["0"].elementos.find((q) => q.nome === nome), g = document.querySelector(`.el.peca[data-peca="0|${nome}"]`), w = e.terminais.find((t) => t.interno === "W");
      if (pos !== null) cursorGira(g, pos, "B");
      const [a, b2] = ["e", "d"].map((l) => e.terminais.find((t) => t.lado === l)), P = [...g.querySelector(".gira-cursor").points].map((p) => [p.x / G, p.y / G]), S = [...g.querySelector(".gira-seta").points].map((p) => [p.x / G, p.y / G]);
      const q = g.querySelector(".gira-corpo").getBBox(), c = { x0: q.x / G, x1: (q.x + q.width) / G, y0: q.y / G }, [fx, fy] = P[P.length - 1], perto = (u, v, d = 0.01) => Math.abs(u - v) < d;
      const txt = g.querySelector(".gira-valor").getBBox(), caixa = g.querySelector(".caixa-peca").getBBox();
      return { x: +((S[2][0] - (a.x + b2.x) / 2) / ((c.x1 - c.x0) / 2)).toFixed(3), fio: perto(fx, S[2][0]) && perto(fy, S[0][1]) && P.every((u, i) => !i || perto(u[0], P[i - 1][0]) || perto(u[1], P[i - 1][1])),
        saida: w ? perto(P[0][0], w.x) && perto(P[0][1], w.y) : P[0][0] > c.x1 && P[0][0] < b2.x && perto(P[0][1], b2.y), corpo: c.x0 > a.x && c.x1 < b2.x && c.x1 - c.x0 >= b2.x - a.x - 1.01, naPonta: S[2][1] <= c.y0 + 0.001 && c.y0 - S[2][1] < 0.1 && S[2][0] >= c.x0 && S[2][0] <= c.x1,
        texto: g.querySelector(".gira-valor").getAttribute("y") / G < (caixa.y + caixa.height) / G - 0.2 && Math.max(a.x - txt.x / G, (txt.x + txt.width) / G - b2.x) < 0.3 }; }, [nome, pos === undefined ? null : pos]);
    const certo = (c) => c.fio && c.saida && c.corpo && c.naPonta, PS = [0, 10, 25, 50, 75, 90, 100], cs = []; for (const n2 of ["POT1", "RV1"]) for (const p of PS) cs.push([n2, p, await cursor(n2, p)]);
    ok(cs.every(([, p, c]) => certo(c) && c.texto && Math.abs(c.x - (p - 50) / 50 * 0.95) < 0.011), `a seta corre ao longo do resistor, de ponta a ponta, com 3 e com 2 pinos: ${JSON.stringify(cs.filter(([, p, c]) => !(certo(c) && c.texto && Math.abs(c.x - (p - 50) / 50 * 0.95) < 0.011)).slice(0, 4))}`);
    // o bloco com outro tamanho (largura × altura, nas propriedades): tudo continua no lugar
    const outros = []; for (const [lx, ly] of [[2, 4], [3, 4], [5, 4], [4, 3], [4, 2], [8, 6], [4, 4]]) {
      await pg.evaluate(async ([x, y]) => { for (const m of ["POT1", "RV1"]) { await api("editor/cmd", { op: "SETP", args: [m, "blockSizeX", x] }); await api("editor/cmd", { op: "SETP", args: [m, "blockSizeY", y] }); } novoEstado(await api("editor/estado")); }, [lx, ly]);
      for (const m of ["POT1", "RV1"]) for (const p of [0, 50, 100]) outros.push([`${m} ${lx}×${ly}`, p, await cursor(m, p)]); if (lx === 3) await pg.screenshot({ path: "pecas_pot_estreito.png" });
    }
    const maus = outros.filter(([, p, c]) => !certo(c) || (p === 50 ? Math.abs(c.x) > 0.01 : Math.sign(c.x) !== Math.sign(p - 50) || Math.abs(c.x) < 0.75)); await pg.evaluate(() => { pintaPecas(); ajusta(); });
    ok(outros.length === 42 && !maus.length, `noutro tamanho de bloco, a seta e o fio continuam certos: ${JSON.stringify(maus.slice(0, 4))}`);
    // parada: arrastar a seta muda a posição no circuito, com um passo do desfazer; a seta anda junto com o mouse
    const agarra = async (nome, dx, dy = 0, solta = true) => { const a = await giro(nome); await pg.mouse.move(a.seta[0], a.seta[1]); await pg.mouse.down(); await pg.mouse.move(a.seta[0] + dx, a.seta[1] + dy, { steps: 5 }); const d = await giro(nome); if (solta) await pg.mouse.up(); return { antes: a, durante: d, andou: d.seta[0] - a.seta[0] }; };
    let ar = await agarra("POT1", 24, 30); await ate(pg, () => /POT1/.test(dados.desfazer.ultimo) && /cursor/.test(dados.desfazer.ultimo), { oque: "a posição no servidor", prazo: 10000 }).catch(() => {});
    let g1 = await giro("POT1"); const srv = await pg.evaluate(() => api("editor/pot?nome=POT1&folha=0"));
    ok(Math.abs(ar.andou - 24) < 1.5 && g1.pos === ar.durante.pos && g1.pos > 55 && srv.pos === g1.pos && g1.lugar === ar.antes.lugar, `parada, a seta anda junto com o mouse (24 px → ${ar.andou.toFixed(1)}) e muda a posição no circuito: ${JSON.stringify([g1.pos, srv, g1.ultimo])}`);
    await pg.evaluate(() => desfazer()); await pg.waitForTimeout(500); ok((await giro("POT1")).pos === ar.antes.pos, `desfazer volta à posição de antes: ${(await giro("POT1")).pos} %`);
    ar = await agarra("POT1", 24, 0, false); await pg.keyboard.press("Escape"); await pg.mouse.up(); await pg.waitForTimeout(300); g1 = await giro("POT1");
    ok(ar.durante.pos > ar.antes.pos && g1.pos === ar.antes.pos && g1.ultimo === ar.antes.ultimo, `Esc no meio desiste: ${g1.pos} %`);
    // com um campo do painel em foco (o blur dele não é desistir), o mesmo; e o campo acompanha
    const campo = () => pg.evaluate(() => $("p-pot-pos").value), selPot = async () => { await pg.evaluate(() => { seleciona(null); seleciona(dados.folhas["0"].elementos.find((q) => q.nome === "POT1")); }); await ate(pg, () => $("p-pot-pos") && !$("p-pot-pos").disabled && $("p-pot-pos").value !== "", { oque: "o painel", prazo: 10000 }); };
    await selPot(); await pg.focus("#p-pot-pos"); ar = await agarra("POT1", 20); await pg.waitForTimeout(600); g1 = await giro("POT1");
    ok(ar.durante.pos > ar.antes.pos && g1.pos === ar.durante.pos && +(await campo()) === g1.pos && g1.ultimo !== ar.antes.ultimo, `com um campo em foco, a seta também anda: ${ar.antes.pos} → ${g1.pos} % (campo: ${await campo()})`);
    // num PC com tela de toque, com o painel recolhido: um toque na seta seleciona a peça e não abre o painel (um clique só, não dois)
    await pg.evaluate(() => { seleciona(null); paineis.props = true; aplicaPaineis(); }); await pg.waitForTimeout(200);
    await pg.evaluate(() => { const e = dados.folhas["0"].elementos.find((q) => q.nome === "POT1"), w = ver.w * 0.4, h = ver.h * 0.4; ver = { x: (e.x + 1.5) * G - w / 2, y: (e.y + 1.5) * G - h / 2, w, h }; aplicaVer(); }); await pg.waitForTimeout(150); g0 = await giro("POT1"); await pg.touchscreen.tap(...g0.seta); await pg.waitForTimeout(400);
    const tq = await pg.evaluate(() => [ed.sel, paineis.props]); await pg.evaluate(() => { mostraPainelProps(); ajusta(); }); await pg.waitForTimeout(200); g1 = await giro("POT1");
    ok(tq[0] === "POT1" && tq[1] === true && g1.pos === g0.pos, `um toque na seta seleciona, sem abrir o painel recolhido: ${JSON.stringify(tq)}`);
    // o servidor recusa: a seta e o campo voltam
    await selPot(); await pg.route(/editor\/pot$/, (r) => r.fulfill({ status: 409, contentType: "application/json", body: '{"erro":"recusado"}' })); g0 = await giro("POT1"); await agarra("POT1", -20); await pg.waitForTimeout(500); g1 = await giro("POT1");
    ok(g1.pos === g0.pos && +(await campo()) === g0.pos, `recusada, a seta e o campo voltam: ${g1.pos} % (campo: ${await campo()})`); await pg.unroute(/editor\/pot$/);
    // a resposta do primeiro arrasto chega no meio do segundo: a seta continua com o mouse
    await pg.route(/editor\/pot$/, async (r) => { await new Promise((q) => setTimeout(q, 700)); await r.continue(); }); await agarra("POT1", 15); ar = await agarra("POT1", -12, 0, false); await pg.waitForTimeout(1500); await pg.mouse.move(ar.antes.seta[0] - 24, ar.antes.seta[1], { steps: 3 }); g1 = await giro("POT1"); await pg.unroute(/editor\/pot$/); await pg.mouse.up();
    ok(Math.abs(g1.seta[0] - ar.antes.seta[0] + 24) < 1.5, `com a resposta do arrasto anterior no meio, a seta segue o mouse (-24 px → ${(g1.seta[0] - ar.antes.seta[0]).toFixed(1)})`); await pg.waitForTimeout(700);
    await pg.evaluate(async () => { novoEstado(await api("editor/pot", { nome: "POT1", folha: "0", pos: 50 })); });
    await pg.evaluate(() => seleciona(null)); g0 = await giro("RV1"); await pg.mouse.click(g0.seta[0], g0.seta[1]); await pg.waitForTimeout(200); g1 = await giro("RV1");
    ok(await pg.evaluate(() => ed.sel) === "RV1" && g1.pos === g0.pos && g1.ultimo === g0.ultimo, "um clique na seta, sem arrastar, seleciona a peça");
    const qd = await pg.evaluate(() => { const r = document.querySelector('.el.peca[data-peca="0|RV1"] .gira-corpo').getBoundingClientRect(); return [r.x + r.width * 0.85, r.y + r.height / 2, $("svg").getBoundingClientRect().width / ver.w * G]; });
    await pg.mouse.move(qd[0], qd[1]); await pg.mouse.down(); await pg.mouse.move(qd[0], qd[1] - 2 * qd[2], { steps: 4 }); await pg.mouse.up(); await pg.waitForTimeout(700); g1 = await giro("RV1");
    ok(g1.lugar === "16,6" && g1.pos === g0.pos, `pelo corpo, parada, a peça muda de lugar, como as outras: ${g1.lugar}`); await pg.evaluate(() => desfazer()); await pg.waitForTimeout(500);
    // só 2 pinos (as propriedades): a mesma peça, com o nome, o R e a posição; o desenho perde o W; desmarcar o traz de volta
    const pinos = () => pg.evaluate(() => { const e = dados.folhas["0"].elementos.find((q) => q.nome === "POT1"); return [e.ci, e.terminais.map((t) => t.interno + ":" + t.rotulo).join(" "), e.peca.R, e.peca.pos, $("p-pot-2p") && $("p-pot-2p").checked, !!$("p-pot-solto")].join(" | "); });
    const marca = async (quero) => { await ate(pg, () => $("p-pot-2p") && !$("p-pot-2p").disabled, { oque: "a opção", prazo: 10000 }); await pg.click("#p-pot-2p"); await ate(pg, (c) => dados.folhas["0"].elementos.find((q) => q.nome === "POT1").ci === c, { arg: quero, oque: quero, prazo: 10000 }).catch(() => {}); return pinos(); };
    await pg.evaluate(async () => { await api("editor/pot", { nome: "POT1", folha: "0", R: 4700, pos: 30 }); await api("editor/cmd", { op: "INNODE", args: ["POT1", 1, ""] }); novoEstado(await api("editor/estado")); seleciona(dados.folhas["0"].elementos.find((q) => q.nome === "POT1")); });
    const p3 = await pinos(), p2 = await marca("RVAR"), t2 = (await giro("POT1")).txt; await pg.screenshot({ path: "pecas_pot_2p.png" }); const p3b = await marca("POT");
    ok(p3 === "POT | A:vcc W: B:gnd | 4700 | 30 | false | true" && p2 === "RVAR | A:vcc B:gnd | 4700 | 30 | true | false" && t2 === "1.41 kΩ [4.7 kΩ] · 30 %" && p3b === p3, `"Usar só 2 pinos" troca a peça e a volta, com o aviso do W solto: ${JSON.stringify([p3, p2, t2, p3b])}`);
    // o circuito salvo com o resistor variável de antes (os pinos 1 e 2): o desenho e as propriedades dizem A e B
    const velho = await pg.evaluate(async () => { const c = (op, ...args) => api("editor/cmd", { op, args }), e = () => dados.folhas["0"].elementos.find((q) => q.nome === "RV1"); await c("RENAME", "RV1#A", "1"); await c("RENAME", "RV1#B", "2"); novoEstado(await api("editor/estado")); seleciona(e());
      const r = [e().terminais.map((t) => t.interno).join(), [...document.querySelectorAll('.el.peca[data-peca="0|RV1"] text')].map((t) => t.textContent).filter((t) => /^[AB12]$/.test(t)).join(), [...document.querySelectorAll("#props .p-borne > span")].map((t) => t.textContent).join()];
      await c("RENAME", "RV1#1", "A"); await c("RENAME", "RV1#2", "B"); novoEstado(await api("editor/estado")); return r; });
    ok(JSON.stringify(velho) === JSON.stringify(["1,2", "A,B", "A,B"]), `os pinos do resistor variável de antes aparecem como A e B: ${JSON.stringify(velho)}`);
    await pg.evaluate(async () => { await api("editor/pot", { nome: "POT1", folha: "0", R: 10000, pos: 50 }); await api("editor/cmd", { op: "INNODE", args: ["POT1", 1, "w"] }); seleciona(null); novoEstado(await api("editor/estado")); ajusta(); }); await pg.waitForTimeout(200);
    await pg.screenshot({ path: "pecas_rvar.png" });
    g0 = await giro("RV1"); m = await meio("RV1"); await pg.mouse.move(m[0], m[1]); await pg.mouse.wheel(0, -100); await pg.waitForTimeout(150); g1 = await giro("RV1");
    ok(g1.ver !== g0.ver && g1.pos === 50, "parada, a roda sobre a peça dá zoom, como no resto da folha"); await pg.evaluate(() => ajusta());
    // com a rodada andando: a roda, o arrasto em qualquer ponto da peça e o cartão
    await pg.click("#bt-play"); ok(await viva("RV1", "g.classList.contains('gira')", 20000), "com a rodada andando, a peça é da mão");
    await viva("LED1", "+g.dataset.brilho > 0.2");   // (o Scope já abriu ao lado: a folha não muda mais de largura)
    m = await meio("RV1"); await pg.mouse.move(m[0], m[1]); g0 = await giro("RV1");
    const b0 = (await peca("LED1")).brilho; for (let k = 0; k < 10; k++) { await pg.mouse.wheel(0, 100); await pg.waitForTimeout(40); }
    g1 = await giro("RV1");
    ok(g1.pos === 10 && g1.txt === "1 kΩ [10 kΩ] · 10 %" && g1.cartao === "1 kΩ · 10 %" && g1.rg === 10 && g1.ver === g0.ver && g1.seta[0] < g0.seta[0] - 10, `a roda move a seta, sem zoom, e o cartão acompanha: ${JSON.stringify(g1)}`);
    const chegou = await noSrv(pg, "RV1", 10);
    ok(b0 > 0.2 && await viva("LED1", `+g.dataset.brilho > ${b0 + 0.2}`) && chegou, `o LED fica mais forte (${b0} → ${(await peca("LED1")).brilho}) e o servidor recebe 10 %`);
    await pg.keyboard.down("Shift"); await pg.mouse.wheel(0, -100); await pg.waitForTimeout(100); await pg.keyboard.up("Shift"); g1 = await giro("RV1");
    ok(g1.pos === 10.5, `com Shift, um degrau de 0,5 %: ${g1.pos}`);
    for (let k = 0; k < 6; k++) await pg.mouse.wheel(0, 1000); await pg.waitForTimeout(150); g1 = await giro("RV1"); ok(g1.pos === 0, `a roda para no fim do curso: ${g1.pos} % (${g1.txt})`);
    // arrastar pelo corpo, longe da seta: ela anda o mesmo que o mouse; para cima ou para baixo, nada; passar do fim e voltar não a descola
    const corpo = await pg.evaluate(() => { const r = document.querySelector('.el.peca[data-peca="0|POT1"] .gira-corpo').getBoundingClientRect(); return { x: r.x + r.width * 0.15, y: r.y + r.height / 2, w: r.width }; });
    g0 = await giro("POT1"); await pg.mouse.move(corpo.x, corpo.y); await pg.mouse.down(); await pg.mouse.move(corpo.x, corpo.y - 25, { steps: 3 }); const gv = await giro("POT1");
    const passo = Math.round(corpo.w * 0.2); await pg.mouse.move(corpo.x + passo, corpo.y - 25, { steps: 4 }); g1 = await giro("POT1");
    ok(gv.pos === 50 && Math.abs(g1.seta[0] - g0.seta[0] - passo) < 1.5 && g1.lugar === g0.lugar && g1.ver === g0.ver && g1.cartao === `${+(g1.pos / 10).toFixed(2)} kΩ · ${g1.pos} %`, `arrastar pelo corpo: a seta anda o mesmo que o mouse (${passo} px → ${(g1.seta[0] - g0.seta[0]).toFixed(1)}), e a peça não sai do lugar: ${JSON.stringify([g1.pos, g1.txt, g1.cartao])}`);
    await pg.mouse.move(corpo.x + 3 * corpo.w, corpo.y, { steps: 4 }); const gf = await giro("POT1"); await pg.mouse.move(corpo.x + passo, corpo.y, { steps: 4 }); const gb = await giro("POT1"); await pg.mouse.up();
    ok(gf.pos === 100 && gb.pos === g1.pos, `passar do fim para em 100 % e, na volta, a seta reencontra o mouse: ${gf.pos} → ${gb.pos} %`);
    // o servidor recebeu a posição do arrasto, e a seta fica nela depois que o desenho deixa de segurar a da mão (1,5 s)
    const recebeu = await noSrv(pg, "POT1", gb.pos); await pg.waitForTimeout(1800); ok(recebeu && (await giro("POT1")).pos === gb.pos, `o servidor recebe a posição do arrasto, e a seta fica: ${(await giro("POT1")).pos} %`);
    // o último valor que a mão pôs numa rodada anterior não conta: o mesmo valor, nesta, vai para o servidor
    await pg.evaluate(() => { pecasMao.POT1 = { pos: 90, t: Date.now() - 60000 }; poeGiro(sim.ultimaRodada.vivos.find((x) => x.alvo === "POT1"), 90); }); ok(await noSrv(pg, "POT1", 90), "a posição da mão numa rodada anterior não segura a de agora");
    await pg.evaluate((x) => poeGiro(sim.ultimaRodada.vivos.find((v) => v.alvo === "POT1"), x), gb.pos); await noSrv(pg, "POT1", gb.pos);
    const cart = await pg.evaluate(() => { const v = sim.ultimaRodada.vivos.find((x) => x.alvo === "POT1"), l = $("vivos").querySelector('.vv[data-alvo="POT1"]'), c = dados.cursores["0"], antes = c.POT1; l.querySelector("input").value = 70;
      const r = ["A", "B", "solto", antes].map((q) => { c.POT1 = q; mostraVivo(l, v); return l.querySelector("output").textContent; }); return r; });
    ok(JSON.stringify(cart) === JSON.stringify(["3 kΩ · 70 %", "7 kΩ · 70 %", "10 kΩ · 70 %", "7 kΩ · 70 %"]), `o cartão também segue onde o W está: ${JSON.stringify(cart)}`);
    await pg.mouse.move(corpo.x + corpo.w, corpo.y); await pg.waitForTimeout(100); ok((await giro("POT1")).pos === gb.pos, "depois de soltar, o mouse não mexe mais na seta");
    await pg.screenshot({ path: "pecas_rvar_rodando.png" });
    await pg.evaluate(() => { const r = $("vivos").querySelector('.vv[data-alvo="RV1"] input'); r.value = "30"; r.dispatchEvent(new Event("input", { bubbles: true })); }); g1 = await giro("RV1");
    ok(g1.pos === 30 && g1.txt === "3 kΩ [10 kΩ] · 30 %", `pelo cartão, o desenho acompanha: ${g1.pos} % (${g1.txt})`);
    await pg.evaluate(() => api("editor/parar", {})).catch(() => {});
    await pg.waitForFunction(() => !["preparando", "rodando", "pausada"].includes(sim.estado), null, { timeout: 40000 }); await pg.waitForTimeout(300); g1 = await giro("RV1");
    ok(g1.pos === 50 && !g1.gira, `no fim, volta à posição de antes: ${g1.pos} %`);

    // 4c. dentro de um de dois subcircuitos iguais, com "mudar os 2 juntos": a seta e os 2 pinos valem para os dois, num passo do desfazer
    await pg.evaluate(async () => { const c = (op, ...args) => api("editor/cmd", { op, args }), subs = () => Object.keys(dados.folhas).filter((k) => k !== "0" && dados.folhas[k].elementos.some((e) => e.nome === "POT1"));
      await api("editor/novo", { modo: "descartar" }); await c("CREATE", "SM1", 20, 10, "SUBCIRCUIT"); novoEstado(await api("editor/estado")); const f = dados.folhas["0"].elementos.find((e) => e.nome === "SM1").uid;
      await api("editor/ci", { acao: "inserir", id: "POT", x: 12, y: 12, folha: f }); await api("editor/copiar", { nomes: ["SM1"], fios: [], folha: "0" }); novoEstado(await api("editor/colar", { x: 40, y: 10, folha: "0" })); ed.todos = true; abre(subs()[0]); ajusta(); });
    const dois = () => pg.evaluate(() => Object.values(dados.folhas).flatMap((f) => f.elementos.filter((e) => e.nome === "POT1").map((e) => `${e.ci} ${e.peca.pos}`)).join());
    const sm0 = await dois(), sq = await pg.evaluate(() => { const q = document.querySelector(".el.peca .gira-seta").getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]; }); await pg.mouse.move(...sq); await pg.mouse.down(); await pg.mouse.move(sq[0] + 30, sq[1], { steps: 4 }); await pg.mouse.up(); await pg.waitForTimeout(700);
    const sm1 = await dois(), dizer = await pg.evaluate(() => $("msg").textContent); await pg.evaluate(() => { seleciona(dados.folhas[folhaAtual].elementos.find((e) => e.nome === "POT1")); }); await ate(pg, () => $("p-pot-2p") && !$("p-pot-2p").disabled, { oque: "a opção", prazo: 10000 }); await pg.click("#p-pot-2p"); await pg.waitForTimeout(900);
    const sm2 = await dois(); await pg.evaluate(() => desfazer()); await pg.waitForTimeout(600); const sm3 = await dois(), [pa, pb] = sm1.split(",");
    ok(sm0 === "POT 50,POT 50" && pa === pb && pa !== "POT 50" && /2/.test(dizer) && sm2 === sm1.replace(/POT/g, "RVAR") && sm3 === sm1, `em dois subcircuitos iguais, a mudança vale para os dois: ${JSON.stringify([sm0, sm1, dizer, sm2, sm3])}`);
    await pg.evaluate(() => abre("0"));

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
    // o potenciômetro no dedo: arrastar move a seta junto, sem arrastar a folha, com a rodada parada (perto da seta) e andando (a peça toda)
    await pm.waitForFunction(() => !simulando(), null, { timeout: 40000 });
    await pm.evaluate(async () => { const c = (op, ...args) => api("editor/cmd", { op, args }); await api("editor/ci", { acao: "inserir", id: "POT", x: 12, y: 28, folha: "0" });
      await c("INNODE", "POT1", 0, "vcc"); await c("INNODE", "POT1", 1, "w"); await c("INNODE", "POT1", 2, "gnd"); novoEstado(await api("editor/estado")); ajusta(); });
    const toque = await cm.newCDPSession(pm), pt = (x, y) => [{ x, y }], pe = () => pm.evaluate(() => { const g = document.querySelector('.el.peca[data-peca="0|POT1"]'), q = g.querySelector(".gira-seta").getBoundingClientRect(), r = g.querySelector(".gira-corpo").getBoundingClientRect(); return { pos: +g.dataset.pos, x: q.x + q.width / 2, y: q.y + q.height / 2, cx: r.x + 0.2 * r.width, cy: r.y + r.height / 2, w: r.width, ver: `${ver.x},${ver.y},${ver.w}` }; });
    const dedo = async (x, y, dx) => { await toque.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: pt(x, y) }); for (let k = 1; k <= 5; k++) await toque.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: pt(x + dx * k / 5, y + 3 * k) }); await toque.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] }); await pm.waitForTimeout(900); return pe(); };
    const d0 = await pe(), ddx = Math.round(d0.w * 0.25), d1 = await dedo(d0.x, d0.y + 14, ddx), dsrv = await pm.evaluate(() => api("editor/pot?nome=POT1&folha=0"));
    ok(Math.abs(d1.x - d0.x - ddx) < 1.5 && d1.ver === d0.ver && dsrv.pos === d1.pos, `no celular, parada, o dedo perto da seta a move junto (${ddx} px → ${(d1.x - d0.x).toFixed(1)}), sem mover a folha: ${JSON.stringify([d1.pos, dsrv.pos])}`);
    // num desenho pequeno demais para acertar a seta, o dedo arrasta a folha, também em cima da peça
    const largo = await pm.evaluate(() => ver.w), zoom = async (f) => { await pm.evaluate((w) => { const c = { x: ver.x + ver.w / 2, y: ver.y + ver.h / 2 }, h = ver.h * w / ver.w; ver = { x: c.x - w / 2, y: c.y - h / 2, w, h }; aplicaVer(); }, largo * f); await pm.waitForTimeout(150); return pe(); };
    const y0 = await zoom(1.6), y1 = await dedo(y0.x, y0.y, 60); ok(y1.pos === y0.pos && y1.ver !== y0.ver, `num desenho pequeno, o dedo na peça arrasta a folha: ${y0.pos} → ${y1.pos} %`);
    await pm.evaluate(() => ajusta()); await pm.waitForTimeout(150);
    // o segundo dedo (o zoom) e o toque interrompido desistem: nada muda no circuito
    const manda = (type, touchPoints) => toque.send("Input.dispatchTouchEvent", { type, touchPoints }), passo2 = () => pm.evaluate(() => `${dados.desfazer.n} ${dados.desfazer.ultimo}`), u0 = await passo2(), desiste = [];
    for (const fim of [() => manda("touchStart", [...pt(d1.x + 9, d1.y + 14), { x: d1.x + 60, y: d1.y + 90 }]).then(() => manda("touchEnd", [])), () => manda("touchCancel", [])]) {
      await manda("touchStart", pt(d1.x, d1.y + 14)); for (const k of [3, 6, 9]) await manda("touchMove", pt(d1.x + k, d1.y + 14)); const no = (await pe()).pos; await fim(); await pm.waitForTimeout(700);
      desiste.push([no !== d1.pos, (await pe()).pos, (await pm.evaluate(() => api("editor/pot?nome=POT1&folha=0"))).pos, await passo2() === u0]);
    }
    const z0 = await pe(), [q1, q2] = [{ x: z0.x, y: z0.y }, { x: z0.x + 50, y: z0.y + 50 }]; await manda("touchStart", [q1]); await manda("touchStart", [q1, q2]);
    for (let k = 1; k <= 5; k++) await manda("touchMove", [{ x: q1.x - 8 * k, y: q1.y - 8 * k }, { x: q2.x + 8 * k, y: q2.y + 8 * k }]); await manda("touchEnd", []); await pm.waitForTimeout(500); const z1 = await pe();
    ok(+z1.ver.split(",")[2] < 0.6 * +z0.ver.split(",")[2] && z1.pos === z0.pos, `a pinça que começa na seta dá zoom: ${(+z0.ver.split(",")[2]).toFixed(0)} → ${(+z1.ver.split(",")[2]).toFixed(0)}, ${z1.pos} %`);
    ok(desiste.every((q) => q[0] && q[1] === d1.pos && q[2] === d1.pos && q[3]), `o segundo dedo e o toque interrompido desistem: ${JSON.stringify(desiste)} (${d1.pos} %)`);
    await pm.evaluate(() => ajusta()); await pm.evaluate(() => $("bt-play").click()); const viva2 = await vm("POT1", "g.classList.contains('gira')", 20000), d2 = await pe(), d3 = await dedo(d2.cx, d2.cy, -ddx);
    ok(viva2 && Math.abs(d3.x - d2.x + ddx) < 1.5 && d3.ver === d2.ver, `e, com a rodada andando, o dedo em qualquer ponto da peça (${-ddx} px → ${(d3.x - d2.x).toFixed(1)}): ${d2.pos} → ${d3.pos} %`);
    ok(await noSrv(pm, "POT1", d3.pos), `e o servidor recebe a posição do dedo: ${d3.pos} %`);
    await pm.screenshot({ path: "pecas_movel_pot.png" }); await pm.evaluate(() => api("editor/parar", {})).catch(() => {});
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); }
  await b.close();
  console.log(falhas ? `${falhas} falha(s) (${n})` : `tudo certo (${n})`);
  process.exit(falhas ? 1 : 0);
})();
