// instância de teste (MAISIM_TESTE_SIMU troca a porta 7201): a chave, o botão de apertar e o LED no desenho. A aba "Interativos" da
// paleta com as cinco peças; os símbolos próprios (sem a caixa de CI nem número de pino); parada, um clique seleciona, dois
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
    ok(pal.aba === "Interativos" && pal.nomes.sort().join() === "Botão de apertar,Chave,LED,Potenciômetro,Resistor variável" && pal.icones === 5, `a aba e as peças: ${JSON.stringify(pal)}`);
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

    // 4b. o resistor variável (Marcelo, 22/12): o símbolo de resistor com o botão; parada, a roda dá zoom, como em toda a folha; com a
    // rodada andando, a roda sobre a peça gira o botão (sem zoom), com Shift no degrau fino, e arrastar também; o LED e o cartão acompanham
    await pg.evaluate(async () => { const c = (op, ...args) => api("editor/cmd", { op, args });
      await api("editor/novo", { modo: "descartar" }); await api("editor/ci", { acao: "inserir", id: "RVAR", x: 16, y: 8, folha: "0" });
      await api("editor/ci", { acao: "inserir", id: "LED", x: 28, y: 9, folha: "0" }); await api("editor/ci", { acao: "inserir", id: "POT", x: 16, y: 18, folha: "0" });
      for (const [n, k, r] of [["RV1", 0, "vcc"], ["RV1", 1, "a"], ["LED1", 0, "a"], ["LED1", 1, "gnd"], ["POT1", 0, "vcc"], ["POT1", 1, "w"], ["POT1", 2, "gnd"]]) await c("INNODE", n, k, r);
      await c("CREATE", "U.1", 6, 14, "U"); await c("SETP", "U.1", "type", 401); await c("SETP", "U.1", "uDC", 5); await c("INNODE", "U.1", 0, "vcc"); await c("OUTNODE", "U.1", 0, "gnd");
      novoEstado(await api("editor/estado")); ajusta(); Object.assign(sim.par, { nome: "pecas_rv", bancada: "1", tfim: "0.5", velocidade: "0.1" }); });
    const giro = (nome) => pg.evaluate((m) => { const g = document.querySelector(`.el.peca[data-peca="0|${m}"]`), l = $("vivos").querySelector(`.vv[data-alvo="${m}"]`);
      return { pos: +g.dataset.pos, txt: g.querySelector(".gira-valor").textContent, gira: g.classList.contains("gira"), ang: g.querySelector(".gira-ponteiro").getAttribute("transform"),
        cartao: l && l.querySelector("output").textContent, rg: l && +l.querySelector("input").value, ver: `${ver.x},${ver.w}`, dica: g.querySelector("title").textContent }; }, nome);
    let g0 = await giro("RV1"); const gp = await giro("POT1");
    ok(g0.pos === 50 && /^5(,0+)? kΩ$/.test(g0.txt) && !g0.gira && gp.pos === 50 && gp.txt === "5 kΩ [10 kΩ] · 50 %" && gp.dica.endsWith("\nA–W: 5 kΩ · W–B: 5 kΩ"), `parado, o desenho diz a resistência: ${JSON.stringify([g0.txt, gp.txt, gp.dica])}`);
    // a resistência que o circuito vê (Marcelo, 23/12: "se é de 10k e está no 50 %, mostrar 5k [10k] · 50 %"): com o W no B, do A ao W;
    // com o W no A, do W ao B; com o W solto, o R inteiro, e o desenho diz por quê (os valores contra a simulação: pecas_vivas_api, 12)
    const wEm = (rede) => pg.evaluate(async (rede) => { await api("editor/pot", { nome: "POT1", folha: "0", pos: rede === "w" ? 50 : 15 }); await api("editor/cmd", { op: "INNODE", args: ["POT1", 1, rede] }); novoEstado(await api("editor/estado"));
      return [dados.cursores["0"].POT1, document.querySelector('.el.peca[data-peca="0|POT1"] .gira-valor').textContent]; }, rede);
    const wr = [await wEm("gnd"), await wEm("vcc"), await wEm("")]; await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300); wr.push(["", (await giro("POT1")).txt]); await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(200);
    ok(JSON.stringify(wr) === JSON.stringify([["B", "1.5 kΩ [10 kΩ] · 15 %"], ["A", "8.5 kΩ [10 kΩ] · 15 %"], ["solto", "10 kΩ · 15 % · W solto"], ["", "10 kΩ · 15 % · W open"]]), `o valor segue onde o W está ligado: ${JSON.stringify(wr)}`);
    ok((await wEm("w"))[1] === "5 kΩ [10 kΩ] · 50 %", "e volta com o W noutro nó");
    const lg = await pg.evaluate(() => { const g = document.querySelector('.el.peca[data-peca="0|POT1"]'), t = g.querySelector(".gira-valor"), q = t.getBBox(), e = dados.folhas["0"].elementos.find((x) => x.nome === "POT1"), x = (l) => e.terminais.find((z) => z.lado === l).x * G; return [(q.x - x("e")) / G, (x("d") - q.x - q.width) / G].map((v) => +v.toFixed(2)); });
    ok(lg.every((v) => v > 0), `o valor cabe entre os dois pinos (folga de cada lado, em quadrados): ${lg}`);
    // o cursor do potenciômetro (Marcelo, 23/12: "tá estranho aquele ponto W"): o fio sai do pino W, vai até o corpo e não passa pelo
    // botão, em posição nenhuma; a seta fica em cima do corpo e anda com a posição (0 %: perto do A)
    const cursor = (pos) => pg.evaluate((pos) => { const e = dados.folhas["0"].elementos.find((q) => q.nome === "POT1"), g = document.querySelector('.el.peca[data-peca="0|POT1"]'), f = g.querySelector(".gira-cursor"), w = e.terminais.find((t) => t.interno === "W");
      if (!f) return null; if (pos !== undefined) cursorGira(g, pos);
      const P = [...f.points].map((p) => [p.x / G, p.y / G]), S = [...g.querySelector(".gira-seta").points].map((p) => [p.x / G, p.y / G]), c = g.querySelector(".gira-botao"), k = [+c.getAttribute("cx") / G, +c.getAttribute("cy") / G, +c.getAttribute("r") / G];
      const corpo = [...g.querySelectorAll("rect")].find((r) => !r.classList.contains("caixa-peca")).getBBox(), dist = ([ax, ay], [bx, by]) => { const l = (bx - ax) ** 2 + (by - ay) ** 2, u = l ? Math.min(1, Math.max(0, ((k[0] - ax) * (bx - ax) + (k[1] - ay) * (by - ay)) / l)) : 0; return Math.hypot(ax + u * (bx - ax) - k[0], ay + u * (by - ay) - k[1]); };
      const folga = Math.min(...[P, [...S, S[0]]].flatMap((L) => L.slice(1).map((q, i) => dist(L[i], q)))) - k[2], x = S[2][0];
      // o fio termina na seta (na base dela, em cima do corpo) e o botão fica dentro do bloco
      const [fx, fy] = P[P.length - 1], naSeta = Math.abs(fx - x) < 0.01 && fy >= S[0][1] - 0.01 && fy <= S[2][1] && P.every((q, i) => !i || q[0] === P[i - 1][0] || q[1] === P[i - 1][1]);
      const dentro = k[0] - k[2] >= e.x - 0.5 && k[0] + k[2] <= e.x - 0.5 + e.tamanho[0], [a, b2] = ["e", "d"].map((l) => e.terminais.find((t) => t.lado === l).x);
      return { x: +(x - w.x).toFixed(3), naSeta, dentro: dentro && corpo.x / G > a && (corpo.x + corpo.width) / G < b2, noW: P[0][0] === w.x && P[0][1] === w.y, folga: +folga.toFixed(2), noCorpo: Math.min(...S.map((q) => q[0])) >= corpo.x / G && Math.max(...S.map((q) => q[0])) <= (corpo.x + corpo.width) / G && Math.abs(S[2][1] - corpo.y / G) < 0.1 }; }, pos);
    const certo = (c) => !!c && c.noW && c.naSeta && c.noCorpo && c.dentro && c.folga > 0.1, c50 = await cursor(), cs = []; for (const p of [0, 10, 25, 75, 90, 100, 50]) cs.push(await cursor(p));
    ok(c50 && c50.x === 0 && cs.every(certo) && cs[0].x < cs[1].x && cs[1].x < cs[2].x && cs[2].x < 0 && cs[3].x > 0 && cs[5].x > cs[4].x, `o fio do W vai direto ao corpo, fora do botão, e a seta anda com a posição: ${JSON.stringify(cs)}`);
    // o bloco com outro tamanho (largura × altura, nas propriedades): tudo continua dentro dele
    const outros = []; for (const [lx, ly] of [[2, 4], [3, 4], [5, 4], [4, 3], [8, 6], [4, 4]]) {
      await pg.evaluate(async ([x, y]) => { await api("editor/cmd", { op: "SETP", args: ["POT1", "blockSizeX", x] }); await api("editor/cmd", { op: "SETP", args: ["POT1", "blockSizeY", y] }); novoEstado(await api("editor/estado")); }, [lx, ly]);
      for (const p of [0, 50, 100]) outros.push([`${lx}×${ly} ${p} %`, await cursor(p)]); if (lx === 3) await pg.screenshot({ path: "pecas_pot_estreito.png" });
    }
    await pg.evaluate(() => { pintaPecas(); ajusta(); });
    ok(outros.length === 18 && outros.every(([q, c]) => certo(c) && Math.sign(c.x) === Math.sign(parseInt(q.split(" ")[1], 10) - 50)), `noutro tamanho de bloco, o desenho cabe nele: ${JSON.stringify(outros.filter(([, c]) => !certo(c)).slice(0, 4))}`);
    await pg.screenshot({ path: "pecas_rvar.png" });
    m = await meio("RV1"); await pg.mouse.move(m[0], m[1]); await pg.mouse.wheel(0, -100); await pg.waitForTimeout(150); let g1 = await giro("RV1");
    ok(g1.ver !== g0.ver && g1.pos === 50, "parada, a roda sobre a peça dá zoom, como no resto da folha"); await pg.evaluate(() => ajusta());
    await pg.click("#bt-play"); ok(await viva("RV1", "g.classList.contains('gira')", 20000), "com a rodada andando, o botão é da mão");
    await viva("LED1", "+g.dataset.brilho > 0.2");   // (o Scope já abriu ao lado: a folha não muda mais de largura)
    m = await meio("RV1"); await pg.mouse.move(m[0], m[1]); g0 = await giro("RV1");
    const b0 = (await peca("LED1")).brilho; for (let k = 0; k < 10; k++) { await pg.mouse.wheel(0, 100); await pg.waitForTimeout(40); }
    g1 = await giro("RV1");
    ok(g1.pos === 10 && g1.txt === "1 kΩ" && g1.cartao === "1 kΩ" && g1.rg === 10 && g1.ver === g0.ver && g1.ang !== g0.ang, `a roda gira o botão, sem zoom, e o cartão acompanha: ${JSON.stringify(g1)}`);
    const chegou = await pg.waitForFunction(async () => ((await api("editor/rodada")).vivos || []).find((v) => v.alvo === "RV1").valor === 10, null, { timeout: 8000, polling: 200 }).then(() => true, () => false);
    ok(b0 > 0.2 && await viva("LED1", `+g.dataset.brilho > ${b0 + 0.2}`) && chegou, `o LED fica mais forte (${b0} → ${(await peca("LED1")).brilho}) e o servidor recebe 10 %`);
    await pg.keyboard.down("Shift"); await pg.mouse.wheel(0, -100); await pg.waitForTimeout(100); await pg.keyboard.up("Shift"); g1 = await giro("RV1");
    ok(g1.pos === 10.5, `com Shift, um degrau de 0,5 %: ${g1.pos}`);
    for (let k = 0; k < 6; k++) await pg.mouse.wheel(0, 1000); await pg.waitForTimeout(150); g1 = await giro("RV1"); ok(g1.pos === 0, `a roda para no fim do curso: ${g1.pos} % (${g1.txt})`);
    m = await meio("POT1"); const e0 = await elem("POT1"); await pg.mouse.move(m[0], m[1]); await pg.mouse.down(); await pg.mouse.move(m[0] + 40, m[1], { steps: 4 }); await pg.mouse.up(); g1 = await giro("POT1"); const e1 = await elem("POT1");
    ok(g1.pos === 70 && e1.x === e0.x && g1.txt === "7 kΩ [10 kΩ] · 70 %" && g1.cartao === "7 kΩ · 70 %", `arrastar gira o potenciômetro, sem mover a peça: ${JSON.stringify([g1.pos, g1.txt, g1.cartao])}`);
    const cart = await pg.evaluate(() => { const v = sim.ultimaRodada.vivos.find((x) => x.alvo === "POT1"), l = $("vivos").querySelector('.vv[data-alvo="POT1"]'), c = dados.cursores["0"], antes = c.POT1;
      const r = ["A", "B", "solto", antes].map((q) => { c.POT1 = q; mostraVivo(l, v); return l.querySelector("output").textContent; }); return r; });
    ok(JSON.stringify(cart) === JSON.stringify(["3 kΩ · 70 %", "7 kΩ · 70 %", "10 kΩ · 70 %", "7 kΩ · 70 %"]), `o cartão também segue onde o W está: ${JSON.stringify(cart)}`);
    const c70 = await cursor(); ok(certo(c70) && Math.abs(c70.x - 0.36) < 0.01, `e a seta do W acompanha: ${JSON.stringify(c70)}`);
    await pg.mouse.move(m[0] + 90, m[1] - 30); await pg.waitForTimeout(100); ok((await giro("POT1")).pos === 70, "depois de soltar, o mouse não gira mais");
    await pg.screenshot({ path: "pecas_rvar_rodando.png" });
    await pg.evaluate(() => { const r = $("vivos").querySelector('.vv[data-alvo="RV1"] input'); r.value = "30"; r.dispatchEvent(new Event("input", { bubbles: true })); }); g1 = await giro("RV1");
    ok(g1.pos === 30 && g1.txt === "3 kΩ", `pelo cartão, o desenho acompanha: ${g1.pos} % (${g1.txt})`);
    await pg.evaluate(() => api("editor/parar", {})).catch(() => {});
    await pg.waitForFunction(() => !["preparando", "rodando", "pausada"].includes(sim.estado), null, { timeout: 40000 }); await pg.waitForTimeout(300); g1 = await giro("RV1");
    ok(g1.pos === 50 && !g1.gira, `no fim, volta à posição de antes: ${g1.pos} %`);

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
