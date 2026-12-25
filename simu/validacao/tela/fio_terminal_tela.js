// puxar a conexão direto do terminal, sem o W (Marcelo, 13/12; instância de teste 7201): sem ferramenta, o mouse num borne
// acende o ponto e mostra a cruz (no corpo da peça, não); arrastar de um borne a outro liga os dois num gesto só (potência
// e controle, o domínio do borne); clicar no borne começa a conexão, os cantos e o fim são cliques (como no W); soltar no
// vazio vira canto e a conexão continua; Esc desiste e sai da ferramenta; arrastar o corpo ainda move a peça e clicar nele
// ainda seleciona; Alt + clique no borne põe um conector (C) ali; o cadeado fechado não puxa nada; o W continua igual
const { chromium } = require("playwright");
const { entraNaEdicao, caminho, campoDoNome } = require("./_edicao");
const { SIMU_URL, PASTA_SALVOS } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  const b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1500, height: 900 } })).newPage();
  const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
  const ARQ = caminho(PASTA_SALVOS + "/fio_terminal_teste.ipes");
  // R.1, R.2, R.3 e R.4 em pé (os bornes 2 quadrados acima e abaixo); CONST.1 → GAIN.1 e o GAIN.2 (controle), sem conexões
  const S = SIMU_URL + "/maisim/simu/", post = (r, c) => fetch(S + r, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(c) }).then((x) => x.json());
  await post("editor/novo", { modo: "descartar" });
  for (const a of [["R.1", 10, 10, "R"], ["R.2", 20, 10, "R"], ["R.3", 30, 10, "R"], ["R.4", 40, 10, "R"], ["CONST.1", 10, 22, "CONST"], ["GAIN.1", 30, 22, "GAIN"], ["GAIN.2", 30, 30, "GAIN"]])
    await post("editor/cmd", { op: "CREATE", args: a });
  const mont = await post("editor/salvar", { nome: "fio_terminal_teste", pasta: "circuitos", sobrescrever: true });
  if (!mont.salvo) { console.log("FALHA não deu para salvar o circuito do teste", JSON.stringify(mont).slice(0, 200)); process.exit(1); }
  await pg.goto(`${S}?modelo=${encodeURIComponent(ARQ)}`);
  await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].elementos.length === 7, null, { timeout: 30000 });
  await entraNaEdicao(pg);
  await pg.evaluate(() => { mostrar.controle = true; desenha(); ajusta(); }); await pg.waitForTimeout(300);

  const bornes = await pg.evaluate(() => Object.fromEntries(dados.folhas["0"].elementos.map((e) => [e.nome, (e.terminais || []).map((t) => [t.x, t.y])])));
  const tem = (n, x, y) => (bornes[n] || []).some((t) => t[0] === x && t[1] === y);
  ok(tem("R.1", 10, 8) && tem("R.1", 10, 12) && tem("R.2", 20, 8) && tem("R.3", 30, 12) && tem("CONST.1", 12, 22) && tem("GAIN.1", 28, 22) && tem("GAIN.2", 31, 30),
     `os bornes onde o teste espera: ${JSON.stringify(bornes)}`);
  const ponto = (x, y) => pg.evaluate(([x, y]) => { const s = $("svg"), p = s.createSVGPoint(); p.x = x * G; p.y = y * G; const r = p.matrixTransform(s.getScreenCTM()); return [r.x, r.y]; }, [x, y]);
  const nFios = () => pg.evaluate(() => dados.folhas["0"].fios.length);
  const estado = () => pg.evaluate(() => ({ modo: ed.fio.modo, cantos: ed.fio.cantos.length, dom: ed.fio.dom, bw: $("bt-fio").classList.contains("ativo"), c: ed.conector, sel: ed.sel, msg: $("msg").textContent }));
  const fioEntre = (a, z) => pg.evaluate(([a, z]) => { const w = dados.folhas["0"].fios.find((u) => { const p = u.pts.map((q) => q.join()); return p.includes(a.join()) && p.includes(z.join()); });
    return w ? { dom: w.dom, pts: w.pts, rotulo: w.rotulo || "" } : null; }, [a, z]);
  const espera = (n) => pg.waitForFunction((n) => dados.folhas["0"].fios.length === n, n, { timeout: 20000 }).then(() => pg.waitForTimeout(300)).catch(() => {});

  // o mouse sobre o borne de cima do R.1: o ponto acende e a cruz; um pouco fora do ponto (perto) ainda vale; no corpo, não
  let pt = await ponto(10, 8); await pg.mouse.move(pt[0] - 20, pt[1] - 40); await pg.mouse.move(pt[0], pt[1]); await pg.waitForTimeout(150);
  const sobre = (x, y) => pg.evaluate(([x, y]) => { const a = document.getElementById("alvo-terminal"), el = document.elementFromPoint(x, y);
    return { alvo: a ? a.dataset.p : "", classe: $("svg").classList.contains("sobre-terminal"), cursor: el ? getComputedStyle(el).cursor : "" }; }, [pt[0], pt[1]]);
  const h1 = await sobre();
  await pg.mouse.move(pt[0] + 4, pt[1] + 3); await pg.waitForTimeout(100);
  const h2 = await pg.evaluate(() => (document.getElementById("alvo-terminal") || {}).dataset);
  pt = await ponto(10, 10); await pg.mouse.move(pt[0], pt[1]); await pg.waitForTimeout(150);
  const h3 = await sobre();
  ok(h1.alvo === "10,8" && h1.classe && h1.cursor === "crosshair" && h2 && h2.p === "10,8" && !h3.alvo && !h3.classe && h3.cursor !== "crosshair",
     `o mouse no borne acende o ponto e mostra a cruz (${JSON.stringify(h1)}); perto do ponto também; no corpo, não (${JSON.stringify(h3)})`);
  await pg.screenshot({ path: "fio_terminal_realce.png" });

  // desistir (revisão, 13/12): Ctrl+Z num circuito recém-aberto (nada no histórico) desiste da conexão começada
  // (o circuito montado pela API já tem histórico: o teste zera a contagem na página, como num circuito novo, e a devolve depois)
  const hist = await pg.evaluate(() => { window.__hist = dados.desfazer; dados.desfazer = Object.assign({}, dados.desfazer, { n: 0 }); return dados.desfazer.n; });
  pt = await ponto(30, 8); await pg.mouse.click(pt[0], pt[1]); await pg.waitForTimeout(300);
  const z0 = await estado(); await pg.keyboard.press("Control+z"); await pg.waitForTimeout(300); const z1 = await estado();
  await pg.evaluate(() => { if (dados.desfazer && !dados.desfazer.n) dados.desfazer = window.__hist; });
  ok(!hist && z0.modo && z0.cantos === 1 && !z1.modo && z1.cantos === 0 && z1.msg === "conexão desfeita",
     `Ctrl+Z sem histórico (n=${hist}) desiste da conexão: ${JSON.stringify(z1)}`);
  // com o foco na busca da paleta, apertar no borne leva o foco ao desenho: Esc desiste e o texto da busca não muda
  await pg.waitForTimeout(600); await pg.fill("#busca", "zq");
  await pg.mouse.click(pt[0], pt[1]); await pg.waitForTimeout(300);
  const f0 = Object.assign(await estado(), { foco: await pg.evaluate(() => document.activeElement && document.activeElement.id) });
  await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);
  const f1 = Object.assign(await estado(), { busca: await pg.inputValue("#busca") });
  ok(f0.modo && f0.foco !== "busca" && !f1.modo && f1.cantos === 0 && f1.busca === "zq",
     `com o foco na busca, o borne leva o foco ao desenho (${f0.foco}) e Esc desiste (${JSON.stringify(f1)})`);
  await pg.fill("#busca", ""); await pg.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur());
  // soltar o arrasto fora do desenho (na paleta): desiste, sem canto escondido fora da tela
  await pg.waitForTimeout(600);
  const nPal = await nFios(), pal = await pg.evaluate(() => { const r = $("paleta").getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
  await pg.mouse.move(pt[0], pt[1]); await pg.mouse.down(); await pg.mouse.move(pal[0], pal[1], { steps: 10 }); await pg.mouse.up(); await pg.waitForTimeout(300);
  const fp = await estado();
  ok(!fp.modo && fp.cantos === 0 && fp.msg === "conexão desfeita" && await nFios() === nPal, `soltar na paleta desiste: ${JSON.stringify(fp)}`);
  // duplo clique no borne: começa e desiste, e a mensagem diz isso (não fica a da conexão saindo do terminal)
  await pg.waitForTimeout(600);
  await pg.mouse.dblclick(pt[0], pt[1]); await pg.waitForTimeout(300);
  const dc = await estado();
  ok(!dc.modo && dc.cantos === 0 && dc.msg === "conexão desfeita" && await nFios() === nPal, `duplo clique no borne: ${JSON.stringify(dc)}`);
  await pg.waitForTimeout(600);

  // arrastar do borne de cima do R.1 ao de cima do R.2: uma conexão de potência entre os dois, e nenhuma ferramenta depois
  const n0 = await nFios();
  pt = await ponto(10, 8); await pg.mouse.move(pt[0], pt[1]); await pg.mouse.down();
  const durante = await estado();
  let q = await ponto(20, 8); await pg.mouse.move(q[0], q[1], { steps: 10 });
  const previa = await pg.evaluate(() => !!document.querySelector("#previa-fio polyline"));
  await pg.mouse.up(); await espera(n0 + 1);
  let w = await fioEntre([10, 8], [20, 8]), e = await estado();
  ok(durante.modo && durante.dom === "LK" && previa && await nFios() === n0 + 1 && w && w.dom === "LK" && w.pts[0].join() === "10,8" && w.pts[w.pts.length - 1].join() === "20,8" && !e.modo && !e.bw,
     `arrastar de borne a borne liga os dois num gesto (prévia durante: ${previa}): ${JSON.stringify(w)}; depois, sem ferramenta ${JSON.stringify(e)}`);

  // controle: da saída do CONST.1 à entrada do GAIN.1, a conexão de controle
  const n1 = await nFios();
  pt = await ponto(12, 22); q = await ponto(28, 22);
  await pg.mouse.move(pt[0], pt[1]); await pg.mouse.down(); await pg.mouse.move(q[0], q[1], { steps: 10 }); await pg.mouse.up(); await espera(n1 + 1);
  w = await fioEntre([12, 22], [28, 22]);
  ok(w && w.dom === "CONTROL", `de controle: o domínio é o do borne: ${JSON.stringify(w)}`);

  // clicar no borne de baixo do R.1 começa; os cantos são cliques; o borne de baixo do R.3 termina
  const n2 = await nFios();
  pt = await ponto(10, 12); await pg.mouse.click(pt[0], pt[1]); await pg.waitForTimeout(600);
  const c1 = await estado();
  q = await ponto(10, 15); await pg.mouse.click(q[0], q[1]); await pg.waitForTimeout(600);
  q = await ponto(30, 15); await pg.mouse.click(q[0], q[1]); await pg.waitForTimeout(600);
  const c2 = await estado();
  q = await ponto(30, 12); await pg.mouse.click(q[0], q[1]); await espera(n2 + 1);
  w = await fioEntre([10, 12], [30, 12]); e = await estado();
  ok(c1.modo && c1.cantos === 1 && c1.dom === "LK" && /conexão saindo do terminal/.test(c1.msg) && c2.modo && c2.cantos >= 3 && await nFios() === n2 + 1
     && w && ["10,15", "30,15"].every((k) => w.pts.some((p) => p.join() === k)) && !e.modo,
     `clique no borne começa (${JSON.stringify(c1)}), cliques nos cantos (${c2.cantos} cantos), o borne termina: ${JSON.stringify(w && w.pts.length)} pontos; depois sem ferramenta`);

  // Esc desiste (sem conexão nova, sem ferramenta); soltar no vazio vira canto e a conexão continua; Backspace até o começo sai
  const n3 = await nFios();
  pt = await ponto(30, 8); await pg.mouse.click(pt[0], pt[1]); await pg.waitForTimeout(300);
  const esc0 = await estado(); await pg.keyboard.press("Escape"); await pg.waitForTimeout(200); const esc1 = await estado();
  ok(esc0.modo && !esc1.modo && !esc1.bw && esc1.cantos === 0 && esc1.msg === "conexão desfeita" && await nFios() === n3 && !(await pg.$("#previa-fio polyline")),
     `Esc desiste: sem conexão nova e sem ferramenta (${JSON.stringify(esc1)})`);
  await pg.waitForTimeout(600);
  q = await ponto(34, 6); await pg.mouse.move(pt[0], pt[1]); await pg.mouse.down(); await pg.mouse.move(q[0], q[1], { steps: 8 }); await pg.mouse.up(); await pg.waitForTimeout(300);
  const vazio = await estado();
  await pg.keyboard.press("Backspace"); await pg.waitForTimeout(100); await pg.keyboard.press("Backspace"); await pg.waitForTimeout(100);
  await pg.keyboard.press("Backspace"); await pg.waitForTimeout(200);
  const bs = await estado();
  ok(vazio.modo && vazio.cantos >= 2 && await nFios() === n3 && !bs.modo && !bs.bw && bs.msg === "conexão desfeita",
     `soltar no vazio: a conexão continua, com o canto (${JSON.stringify(vazio)}); Backspace até o começo sai da ferramenta (${JSON.stringify(bs)})`);

  // o corpo: arrastar move a peça (R.4: 40,10 → 40,16), clicar seleciona; nenhuma conexão começa
  const n4 = await nFios();
  pt = await ponto(40, 10); q = await ponto(40, 16);
  await pg.mouse.move(pt[0], pt[1]); await pg.mouse.down(); const corpo0 = await estado();
  await pg.mouse.move(q[0], q[1], { steps: 10 }); await pg.mouse.up();
  await pg.waitForFunction(() => dados.folhas["0"].elementos.find((x) => x.nome === "R.4").y === 16, null, { timeout: 20000 }).catch(() => {});
  const r4 = await pg.evaluate(() => { const x = dados.folhas["0"].elementos.find((u) => u.nome === "R.4"); return [x.x, x.y]; });
  await pg.waitForTimeout(600);
  q = await ponto(40, 16); await pg.mouse.click(q[0], q[1]); await pg.waitForTimeout(400);
  const selec = await estado(); if (selec.sel !== "R.4") console.log("depura", JSON.stringify(await pg.evaluate(([x, y]) => { const el = document.elementFromPoint(x, y); return [el && el.outerHTML.slice(0, 200), ed.sel, ed.multi.size, $("msg").textContent]; }, q)));
  ok(!corpo0.modo && r4.join() === "40,16" && selec.sel === "R.4" && !selec.modo && await nFios() === n4,
     `arrastar o corpo move a peça (${r4}); clicar nele seleciona (${selec.sel}); nenhuma conexão começa`);
  await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);

  // Alt + clique no borne (a saída do GAIN.2): o conector ali (o campo do nome); com o nome, a conexão curta com o rótulo, de controle
  const n5 = await nFios();
  pt = await ponto(31, 30); await pg.mouse.move(pt[0], pt[1]);
  await pg.keyboard.down("Alt"); await pg.mouse.down(); await pg.mouse.up(); await pg.keyboard.up("Alt");
  const campo = await campoDoNome(pg).then(() => true).catch(() => false);
  const al = await estado();
  if (campo) { await pg.keyboard.type("kk"); await pg.keyboard.press("Enter"); await espera(n5 + 1); }
  const wc = await pg.evaluate(() => { const w = dados.folhas["0"].fios.find((u) => u.rotulo === "kk"); return w && [w.dom, w.pts[0]]; });
  const al2 = await estado();
  ok(campo && al.c && !al.modo && wc && wc[0] === "CONTROL" && wc[1].join() === "31,30" && !al2.c && !al2.modo && !(await pg.$("#conector-nome")),
     `Alt + clique no borne: o conector ali (${JSON.stringify(wc)}); depois sem ferramenta (${JSON.stringify({ c: al2.c, w: al2.modo })})`);
  // Alt + clique e Esc no nome: nada muda, sem ferramenta
  const n6 = await nFios();
  pt = await ponto(31, 22); await pg.mouse.move(pt[0], pt[1]);
  await pg.keyboard.down("Alt"); await pg.mouse.down(); await pg.mouse.up(); await pg.keyboard.up("Alt");
  const campo2 = await campoDoNome(pg).then(() => true).catch(() => false);
  await pg.keyboard.press("Escape"); await pg.waitForTimeout(300);
  ok(campo2 && await nFios() === n6 && !(await estado()).c, "Alt + clique e Esc no nome: nada criado, sem ferramenta");

  // o W continua como antes: liga, clica no borne, clica no outro, termina e o W fica ligado
  const n7 = await nFios();
  await pg.keyboard.press("w"); pt = await ponto(20, 12); await pg.mouse.click(pt[0], pt[1]); await pg.waitForTimeout(600);
  q = await ponto(20, 15); await pg.mouse.click(q[0], q[1]); await pg.waitForFunction((n) => dados.folhas["0"].fios.length > n, n7, { timeout: 20000 }).catch(() => {}); await pg.waitForTimeout(300);
  const ww = await estado();
  ok(await nFios() > n7 && await fioEntre([20, 12], [20, 15]) && ww.modo && ww.bw, `o W continua: liga e fica ligado depois (${JSON.stringify(ww)})`);
  await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);

  // o cadeado fechado: o borne não acende nem puxa conexão
  await pg.click("#bt-editar"); await pg.waitForFunction(() => !ed.ligado && !document.querySelector(".modal"), null, { timeout: 10000 }).catch(() => {}); await pg.waitForTimeout(500);
  const n8 = await nFios();
  pt = await ponto(40, 14); await pg.mouse.move(pt[0] + 30, pt[1] + 30); await pg.mouse.move(pt[0], pt[1]); await pg.waitForTimeout(150);
  const trav = await pg.evaluate(() => ({ alvo: !!document.getElementById("alvo-terminal"), classe: $("svg").classList.contains("sobre-terminal") }));
  await pg.mouse.click(pt[0], pt[1]); await pg.waitForTimeout(300);
  const trav2 = Object.assign(await estado(), { ligado: await pg.evaluate(() => ed.ligado), n: await nFios(), n8, modal: await pg.evaluate(() => (document.querySelector(".modal") || {}).innerText || "") });
  ok(!trav.alvo && !trav.classe && !trav2.ligado && !trav2.modo && trav2.n === n8, `cadeado fechado: nada acende, nada começa (${JSON.stringify([trav, trav2])})`);

  // um circuito novo, pela página (Marcelo, 22/12: "não está aparecendo automático o fio aqui"): a folha vazia abria fora da proporção
  // da janela, o navegador a centralizava e a conta mouse → quadrado errava. A peça cai onde se clica e o borne dela acende
  const pn = await (await b.newContext({ viewport: { width: 1500, height: 900 }, locale: "pt-BR" })).newPage(); pn.on("pageerror", (e) => erros.push(e.message));
  // com a abertura do circuito de antes demorando (o Windows do CI): o Novo espera por ela, e a peça não vai parar no de antes
  await pn.route("**/editor/abrir", async (r) => { await new Promise((s) => setTimeout(s, 1500)); await r.continue(); }, { times: 1 });
  await post("editor/novo", { modo: "descartar" }); await pn.goto(S); await pn.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && ed.catalogo, null, { timeout: 30000 });
  const prop = () => pn.evaluate(() => { const r = $("svg").getBoundingClientRect(); return (ver.w / ver.h) / (r.width / r.height); });
  await pn.click("#bt-novo"); await pn.waitForSelector(".modal .m-ok"); await pn.waitForTimeout(200); await pn.click(".modal .m-ok");
  await pn.waitForFunction(() => !document.querySelector(".modal") && ed.ligado && dados.folhas["0"].elementos.length === 0, null, { timeout: 30000 }); await pn.waitForTimeout(500);
  const p1 = await prop();
  await pn.evaluate(() => escolhe(ed.catalogo.abas.flatMap((a) => a.itens).find((i) => i.id === "R")));
  const cen = await pn.evaluate(() => { const r = $("svg").getBoundingClientRect(); return [r.x + r.width * 0.6, r.y + r.height * 0.8]; });
  await pn.mouse.move(cen[0], cen[1]); await pn.mouse.click(cen[0], cen[1]);
  await pn.waitForFunction(() => dados.folhas["0"].elementos.length === 1, null, { timeout: 20000 }).catch(async () => { throw new Error("a peça não apareceu na folha nova: " + JSON.stringify(await pn.evaluate(() => ({ msg: $("msg").textContent, colocar: ed.colocar && ed.colocar.id, ligado: ed.ligado, n: dados.folhas["0"].elementos.length })))); }); await pn.waitForTimeout(300);
  const nv = await pn.evaluate(() => { const s = $("svg"), e = dados.folhas["0"].elementos[0], na = (x, y) => { const p = s.createSVGPoint(); p.x = x * G; p.y = y * G; const r = p.matrixTransform(s.getScreenCTM()); return [r.x, r.y]; };
    return { peca: na(e.x, e.y), borne: na(e.terminais[0].x, e.terminais[0].y), g: s.getScreenCTM().a * G }; });
  await pn.mouse.move(5, 500); await pn.mouse.move(nv.borne[0] - 20, nv.borne[1] - 25); await pn.mouse.move(nv.borne[0], nv.borne[1], { steps: 3 }); await pn.waitForTimeout(150);
  const ac = await pn.evaluate(() => $("svg").classList.contains("sobre-terminal")), longe = Math.hypot(nv.peca[0] - cen[0], nv.peca[1] - cen[1]) / nv.g;
  ok(Math.abs(p1 - 1) < 0.002 && longe < 0.8 && ac, `circuito novo: a folha na proporção da janela (${p1.toFixed(3)}), a peça a ${longe.toFixed(2)} quadrado do clique e o borne acende (${ac})`);
  // numa janela larga, com os painéis recolhidos (a área mais larga que 70 × 44): a borda esquerda da folha é o zero do Gecko,
  // que não põe peça antes dele; com a sobra dividida dos dois lados, a peça caía até 11 quadrados à direita do clique
  await pn.setViewportSize({ width: 1920, height: 900 }); await pn.evaluate(() => { paineis.paleta = paineis.props = true; aplicaPaineis(); }); await pn.waitForTimeout(300);
  await pn.evaluate(async () => { mostraFechado(await api("editor/novo", { modo: "descartar" })); }); await pn.waitForTimeout(300);
  const lg = await pn.evaluate(() => { const r = $("svg").getBoundingClientRect(); return { x: ver.x / G, w: ver.w / G, prop: r.width / r.height, ex: r.x + 3 * r.width * G / ver.w, ey: r.y + r.height / 2 }; });
  ok(lg.prop > 70 / 44 && Math.abs(lg.x) < 1e-9 && lg.w > 70, `janela larga: a folha começa no zero e a sobra fica à direita (x = ${lg.x.toFixed(2)}, ${lg.w.toFixed(1)} quadrados)`);
  // e continua assim quando a área muda antes da primeira peça: um painel aberto e fechado, a janela em outro tamanho, o ajustar
  const beira = [], anota = async (nome) => { await pn.waitForTimeout(250); beira.push(await pn.evaluate((nome) => { const r = $("svg").getBoundingClientRect(); return [nome, +(ver.x / G).toFixed(2), +(ver.y / G).toFixed(2), +((ver.w / ver.h) / (r.width / r.height)).toFixed(3)]; }, nome)); };
  await pn.evaluate(() => { paineis.props = false; aplicaPaineis(); }); await anota("painel aberto");
  await pn.evaluate(() => { paineis.props = true; aplicaPaineis(); }); await anota("fechado");
  await pn.setViewportSize({ width: 1300, height: 1000 }); await anota("janela alta"); await pn.setViewportSize({ width: 1900, height: 800 }); await anota("larga");
  await pn.evaluate(() => ajusta()); await anota("ajustar");
  ok(beira.every(([, x, y, p]) => x >= 0 && y >= 0 && Math.abs(p - 1) < 0.002), `folha vazia: nunca aparece o que fica antes do zero (${beira.map((v) => v.join(" ")).join("; ")})`);
  await pn.evaluate(() => escolhe(ed.catalogo.abas.flatMap((a) => a.itens).find((i) => i.id === "R")));
  const lado = await pn.evaluate(() => { const r = $("svg").getBoundingClientRect(), k = r.width / ver.w * G; return [r.x + 4 * k, r.y + 6 * k]; });
  await pn.mouse.move(lado[0], lado[1]); await pn.mouse.click(lado[0], lado[1]); await pn.waitForFunction(() => dados.folhas["0"].elementos.length === 1, null, { timeout: 20000 }).catch(() => {}); await pn.waitForTimeout(300);
  const ond = await pn.evaluate(() => { const e = dados.folhas["0"].elementos[0]; return e && [e.x - ver.x / G, e.y - ver.y / G]; });
  ok(ond && Math.abs(ond[0] - 4) < 0.8 && Math.abs(ond[1] - 6) < 0.8, `e a peça posta perto da borda esquerda cai onde se clica (${ond && ond.map((v) => v.toFixed(2))}, no quadrado 4, 6 da janela)`);
  // e de novo vazia (o desfazer, o apagar), com a vista de antes à esquerda do zero (com uma peça, a janela mudou e o desenho foi
  // centralizado): a próxima peça também cai onde se clica; e a roda do mouse, para longe, não passa do zero
  await pn.evaluate(() => ajusta()); const com1 = await pn.evaluate(() => ver.x / G);
  await pn.keyboard.press("Control+z"); await pn.waitForFunction(() => dados.folhas["0"].elementos.length === 0, null, { timeout: 20000 }).catch(() => {}); await pn.waitForTimeout(300);
  const vz = await pn.evaluate(() => [ver.x / G, ver.y / G]);
  await pn.evaluate(() => escolhe(ed.catalogo.abas.flatMap((a) => a.itens).find((i) => i.id === "R")));
  const l2 = await pn.evaluate(() => { const r = $("svg").getBoundingClientRect(), k = r.width / ver.w * G; return [r.x + 4 * k, r.y + 6 * k]; });
  await pn.mouse.move(l2[0], l2[1]); await pn.mouse.click(l2[0], l2[1]); await pn.waitForFunction(() => dados.folhas["0"].elementos.length === 1, null, { timeout: 20000 }).catch(() => {}); await pn.waitForTimeout(300);
  const o2 = await pn.evaluate(() => { const e = dados.folhas["0"].elementos[0]; return e && [e.x - ver.x / G, e.y - ver.y / G]; });
  await pn.keyboard.press("Control+z"); await pn.waitForFunction(() => dados.folhas["0"].elementos.length === 0, null, { timeout: 20000 }).catch(() => {});
  await pn.mouse.move(l2[0] + 200, l2[1] + 150); for (let k = 0; k < 4; k++) await pn.mouse.wheel(0, 240); await pn.waitForTimeout(200);
  const rd = await pn.evaluate(() => [ver.x / G, ver.y / G, ver.w / G]);
  ok(com1 < 0 && vz[0] >= 0 && vz[1] >= 0 && o2 && Math.abs(o2[0] - 4) < 0.8 && Math.abs(o2[1] - 6) < 0.8 && rd[0] >= 0 && rd[1] >= 0,
    `desfeita a única peça, a folha vazia volta a começar no zero (de ${com1.toFixed(1)} a ${vz.map((v) => v.toFixed(1))}), a peça cai no clique (${o2 && o2.map((v) => v.toFixed(2))}) e a roda não passa dele (${rd.map((v) => v.toFixed(1))})`);
  await pn.evaluate(() => { window.onbeforeunload = null; }); await pn.close({ runBeforeUnload: false });

  // a bandeirinha do nome de um borne sem conexão é desenhada ao lado dele: o clique do W em cima dela vale no borne, e não no
  // quadrado da grade embaixo do mouse (Marcelo, 24/12: o fio começou um quadrado ao lado do LED e não ligou em nada). No começo,
  // no fim, na prévia e soltando ali a conexão puxada de outro borne; um fio que passa por baixo da bandeirinha continua valendo
  await post("editor/novo", { modo: "descartar" });
  for (const a of [["R.1", 10, 10, "R"], ["R.2", 24, 16, "R"], ["R.3", 10, 24, "R"], ["R.4", 24, 30, "R"]]) { await post("editor/cmd", { op: "CREATE", args: a }); await post("editor/cmd", { op: "ROTATE", args: [a[0]] }); }
  for (const a of [["INNODE", "R.1", 0, "saida"], ["OUTNODE", "R.2", 0, "volta"], ["OUTNODE", "R.4", 0, "outro"]]) await post("editor/cmd", { op: a[0], args: a.slice(1) });
  const ondeNome = Object.fromEntries((await fetch(S + "editor/estado").then((x) => x.json())).folhas["0"].elementos.flatMap((e) => e.terminais.filter((q) => q.rotulo).map((q) => [q.rotulo, [q.x, q.y].join()])));
  const pe = await (await b.newContext({ viewport: { width: 1500, height: 900 }, locale: "pt-BR" })).newPage(); pe.on("pageerror", (e) => erros.push(e.message)); pe.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
  await pe.goto(`${S}?continua=1`); await pe.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].elementos.length === 4, null, { timeout: 30000 });
  await entraNaEdicao(pe); await pe.evaluate(() => ajusta()); await pe.waitForTimeout(300);
  const flag = (nome) => pe.evaluate((nome) => { const r = document.querySelector(`.conector-rot[data-rot="${nome}"] polygon`).getBoundingClientRect(), ev = { clientX: r.x + r.width / 2, clientY: r.y + r.height / 2 }; return { m: [ev.clientX, ev.clientY], grade: grade(ev).join() }; }, nome);
  const lista = () => pe.evaluate(() => dados.folhas["0"].fios.map((w) => [w.pts[0].join(), w.pts[w.pts.length - 1].join()].sort().join(" ")).sort());
  const mais = async (n) => { await pe.waitForFunction((n) => dados.folhas["0"].fios.length === n, n, { timeout: 15000 }).catch(() => {}); await pe.waitForTimeout(200); return lista(); };
  const f1_ = await flag("saida"), f2_ = await flag("volta"), f3_ = await flag("outro");
  await pe.keyboard.press("w"); await pe.mouse.move(f1_.m[0] - 60, f1_.m[1] - 30); await pe.mouse.move(f1_.m[0], f1_.m[1], { steps: 3 }); await pe.waitForTimeout(100);
  const pre = await pe.evaluate(() => { const c = [...document.querySelectorAll("#previa-fio circle")].pop(); return c && [c.getAttribute("cx") / G, c.getAttribute("cy") / G].join(); });
  await pe.mouse.click(...f1_.m); await pe.waitForTimeout(500); await pe.mouse.move(...f2_.m, { steps: 4 }); await pe.mouse.click(...f2_.m); const l1 = await mais(1); await pe.keyboard.press("Escape");
  ok(ondeNome.saida === "12,10" && ondeNome.volta === "22,16" && f1_.grade !== "12,10" && f2_.grade !== "22,16" && pre === "12,10" && l1.join() === "12,10 22,16", `o W na bandeirinha de um nome (no quadrado ${f1_.grade}) liga no borne dela: prévia em ${pre}, fio ${l1}`);
  const b3 = await pe.evaluate(() => { const s = $("svg"), p = s.createSVGPoint(); p.x = 12 * G; p.y = 24 * G; const r = p.matrixTransform(s.getScreenCTM()); return [r.x, r.y]; });
  await pe.mouse.move(b3[0] - 30, b3[1] + 40); await pe.mouse.move(...b3, { steps: 3 }); await pe.mouse.down(); await pe.mouse.move(...f3_.m, { steps: 8 }); await pe.mouse.up(); const l2_ = await mais(2);
  ok(ondeNome.outro === "22,30" && f3_.grade !== "22,30" && l2_.includes("12,24 22,30"), `a conexão puxada de um borne e solta na bandeirinha do outro também (${l2_})`);
  await post("editor/desfazer", {}); const [gx, gy] = f3_.grade.split(",").map(Number); await post("editor/fio", { acao: "novo", cantos: [[gx, gy - 3], [gx, gy + 3]], dom: "LK", rotulo: "", folhas: ["0"] });
  await pe.reload(); await pe.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].fios.length === 2, null, { timeout: 30000 }); await entraNaEdicao(pe);
  await pe.evaluate(() => ajusta()); await pe.waitForTimeout(300); const f4 = await flag("outro"); await pe.keyboard.press("w"); await pe.mouse.move(...f4.m, { steps: 3 }); await pe.mouse.click(...f4.m); await pe.waitForTimeout(200);
  const cp = await pe.evaluate(() => (ed.fio.cantos[0] || []).join()); await pe.keyboard.press("Escape"); ok(cp === f4.grade, `com um fio passando embaixo da bandeirinha, vale o ponto do fio (${cp})`);
  await pe.evaluate(() => { window.onbeforeunload = null; }); await pe.close({ runBeforeUnload: false });

  ok(!erros.length, `sem erros de JS nem diálogos ${erros.join(" ; ")}`);
  await b.close(); process.exit(falhas ? 1 : 0);
})();
