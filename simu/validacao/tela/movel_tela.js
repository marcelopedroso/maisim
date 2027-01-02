// o MaiSim no celular (/movel.html), na instância de teste 7200, num celular de toque (412 × 915): o Início com os circuitos do
// servidor; abrir um exemplo mostra o próprio editor em tela cheia (?movel=1, sem cabeçalho nem painéis); tocar numa peça sobe o
// painel dela de baixo SEM dar foco a campo nenhum (o teclado não pode subir sozinho); dois dedos dão zoom; o ▶ roda com o
// andamento em cima e leva ao scope (o próprio scope, ?movel=1); Controle e IA são o mesmo editor noutra vista; a ⚙ abre sem foco
const { chromium } = require("playwright");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  let b;
  try {
    b = await chromium.launch();
    const ctx = await b.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true, locale: "pt-BR" });
    await ctx.addInitScript(() => { try { localStorage.setItem("maisim-lingua", "pt"); } catch (e) { /* ok */ } });
    const pg = await ctx.newPage(), erros = [];
    pg.on("pageerror", (e) => erros.push(e.message));
    // depois de um toque que abre um circuito (ou o + Novo), o editor pode perguntar se descarta o que estava sem salvar, e o
    // + Novo pede o nome: os diálogos vêm quando o computador deixa. Antes, um tempo fixo e um count(), que não espera: num
    // computador lento o diálogo vinha depois, o teste seguia sem ele (Windows, 24/12: o + Novo ficou sem nome, e o título
    // continuou "exemplo_cascata_hb"). Os tempos fixos ficam como mínimo; isto espera o que vier primeiro (até 20 s)
    const tem = (loc) => () => loc.count().then((n) => n > 0);
    const primeiro = async (casos, ms = 20000) => {
      const fim = Date.now() + ms;
      for (;;) {
        for (const [nome, cond] of casos) if (await cond().catch(() => false)) return nome;
        if (Date.now() > fim) return "";
        await pg.waitForTimeout(200);
      }
    };
    const botaoDescartar = () => pg.frameLocator("#f-simu").locator(".modal button", { hasText: "Descartar" });
    const abriu = async () => !/abrindo/.test(await pg.locator("#sub").textContent());   // o editor disse que abriu (o subtítulo da casca)
    const descartaSePerguntar = async () => {              // ao abrir outro circuito: o Descartar, se vier antes de o editor abrir
      if (await primeiro([["descartar", tem(botaoDescartar())], ["abriu", abriu]]) !== "descartar") return false;
      await botaoDescartar().first().tap(); return true;
    };
    // o simulador ainda ligando quando a página abre (no Android, na primeira abertura): a lista diz que ele está ligando, tenta de
    // novo sozinha, e os exemplos e a versão aparecem sem tocar em nada (antes, a lista ficava vazia)
    const cedo = await ctx.newPage(); let ligado = false, cedoN = 0;
    cedo.on("pageerror", (e) => erros.push(e.message));
    await cedo.route("**/maisim/simu/**", (r) => { cedoN++; return ligado ? r.continue() : r.fulfill({ status: 502, contentType: "text/plain", body: "desligado" }); });
    await cedo.goto(PAGINA_URL + "/movel.html", { waitUntil: "load" }); await cedo.waitForTimeout(2500);
    ok(/Ligando o simulador/.test(await cedo.locator("#l-exemplos").textContent()) && cedoN >= 3, `o simulador ainda desligado: "${await cedo.locator("#l-exemplos").textContent()}" (${cedoN} pedidos)`);
    ligado = true;
    await cedo.locator("#l-exemplos .linha").nth(4).waitFor({ timeout: 8000 }).catch(() => {});
    ok(await cedo.locator("#l-exemplos .linha").count() >= 5, `ele ligou: ${await cedo.locator("#l-exemplos .linha").count()} exemplos, sem tocar em nada`);
    await cedo.waitForFunction(() => /MaiSim \d/.test(document.getElementById("atu-v").textContent), null, { timeout: 8000 }).catch(() => {});
    ok(/MaiSim \d/.test(await cedo.locator("#atu-v").textContent()), `e a versão: "${await cedo.locator("#atu-v").textContent()}"`);
    await cedo.close();
    await pg.goto(PAGINA_URL + "/movel.html", { waitUntil: "load" }); await pg.waitForTimeout(1500);
    const exemplos = await pg.locator("#l-exemplos .linha").count();
    ok(exemplos >= 5, `Início: ${exemplos} exemplos do servidor na lista`);
    ok(await pg.locator('.aba[data-tab="circuito"]').isDisabled(), "sem circuito aberto, a aba Circuito fica apagada");
    // a versão e o Atualizar no Início (o mesmo do trilho do PC); no Android, a pasta do ARM, com o botão Atualizar
    await pg.waitForFunction(() => /MaiSim \d/.test(document.getElementById("atu-v").textContent), null, { timeout: 8000 }).catch(() => {});
    ok(/MaiSim \d/.test(await pg.locator("#atu-v").textContent()) && await pg.locator("#atu-bt").isVisible(), `Início: a versão (${await pg.locator("#atu-v").textContent()} · ${await pg.locator("#atu-s").textContent()}) e o botão`);
    // logo depois de abrir, antes da primeira conferência: "conferindo…", não "é a mais nova" (afirmava sem ter conferido); quando
    // ela termina, a linha muda sozinha, sem tocar em nada
    let conferiu = false;
    await pg.route("**/maisim/simu/atualizacao", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ versao: "0.3.8-rc4", tipo: "pasta", canal: "teste",
      verificado: conferiu ? 1 : null, sem_rede: false, nova: conferiu ? { versao: "0.3.8-rc5", notas: "", pagina: "", pre: true } : null, aplicando: null, git: false }) }));
    await pg.locator('.aba[data-tab="scope"]').tap(); await pg.waitForTimeout(300); await pg.locator('.aba[data-tab="inicio"]').tap(); await pg.waitForTimeout(800);
    const antes = await pg.locator("#atu-s").textContent();
    ok(/conferindo/.test(antes) && !/mais nova/.test(antes) && await pg.locator("#atu-bt").textContent() === "Verificar", `antes da primeira conferência: "${antes}" (não "é a mais nova")`);
    conferiu = true;
    const mudou = await pg.waitForFunction(() => /0\.3\.8-rc5/.test(document.getElementById("atu-s").textContent), null, { timeout: 6000 }).then(() => true).catch(() => false);
    ok(mudou && await pg.locator("#atu-bt").textContent() === "Atualizar", `quando a conferência termina, a linha muda sozinha: "${await pg.locator("#atu-s").textContent()}"`);
    await pg.unroute("**/maisim/simu/atualizacao");
    await pg.route("**/maisim/simu/atualizacao", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ versao: "0.3.8-rc4", tipo: "pasta", canal: "teste", verificado: 1, sem_rede: false, nova: { versao: "0.3.8-rc5", notas: "", pagina: "", pre: true }, aplicando: null, git: false }) }));
    await pg.locator('.aba[data-tab="scope"]').tap(); await pg.waitForTimeout(300); await pg.locator('.aba[data-tab="inicio"]').tap(); await pg.waitForTimeout(800);
    ok(/Android/.test(await pg.locator("#atu-s").textContent()) && /0\.3\.8-rc5/.test(await pg.locator("#atu-s").textContent()) && await pg.locator("#atu-bt").textContent() === "Atualizar",
      `no Android, com versão nova: "${await pg.locator("#atu-s").textContent()}" e o botão "${await pg.locator("#atu-bt").textContent()}"`);
    // o canal no celular (a janela do PC, onde ele mudava, não existe no app): a chave "Versões de teste" (no Android, com
    // o canal teste do mock: ligada) pede o estável ao servidor e mostra o que ele responde
    const ch = pg.locator("#atu-canal-bt"), pedidos = [];
    await pg.route("**/maisim/simu/atualizacao/canal", (r) => { pedidos.push(JSON.parse(r.request().postData() || "{}").canal);
      r.fulfill({ contentType: "application/json", body: JSON.stringify({ versao: "0.3.8-rc4", tipo: "pasta", canal: "estavel", verificado: 1, sem_rede: false, nova: null, aplicando: null, git: false }) }); });
    const vis = await ch.isVisible(), liga0 = await ch.getAttribute("aria-checked");
    await ch.tap(); await pg.waitForTimeout(800);
    ok(vis && liga0 === "true" && pedidos.join() === "estavel" && await ch.getAttribute("aria-checked") === "false" && /é a mais nova/.test(await pg.locator("#atu-s").textContent()),
      `Início no Android: a chave "Versões de teste" (ligada no canal teste) pede o estável e mostra a resposta (${pedidos.join()}; "${await pg.locator("#atu-s").textContent()}")`);
    await pg.unroute("**/maisim/simu/atualizacao/canal");
    // a procura sozinha: a chave (ligada no padrão) pede o desligar ao servidor; desligada, a linha diz e o botão é o Verificar
    const so = pg.locator("#atu-sozinho-bt"), pedSo = [];
    await pg.route("**/maisim/simu/atualizacao/sozinho", (r) => { pedSo.push(JSON.parse(r.request().postData() || "{}").sozinho);
      r.fulfill({ contentType: "application/json", body: JSON.stringify({ versao: "0.3.8-rc4", tipo: "pasta", canal: "estavel", sozinho: false, verificado: null, sem_rede: false, nova: null, aplicando: null, git: false }) }); });
    const soVis = await so.isVisible(), so0 = await so.getAttribute("aria-checked");
    await so.tap(); await pg.waitForTimeout(800);
    ok(soVis && so0 === "true" && pedSo.join() === "false" && await so.getAttribute("aria-checked") === "false" && /procura sozinha desligada/.test(await pg.locator("#atu-s").textContent())
      && await pg.locator("#atu-bt").textContent() === "Verificar",
      `Início no Android: a chave "Procurar versões novas sozinho" (ligada) pede o desligar (${pedSo.join()}; "${await pg.locator("#atu-s").textContent()}")`);
    await pg.unroute("**/maisim/simu/atualizacao/sozinho");
    await pg.unroute("**/maisim/simu/atualizacao");
    // sem a "Versão de computador" no Início: abria a tela do PC dentro do app, sem caminho de volta para o celular
    ok(await pg.locator('#t-inicio a[href="/"]').count() === 0, "o Início não tem o link para a tela do PC (dentro do app não havia volta)");
    // o manifesto do app do celular (instalável: abre direto no /movel.html)
    const cdp = await ctx.newCDPSession(pg), man = await cdp.send("Page.getAppManifest"), m = man.data ? JSON.parse(man.data) : {};
    ok(m.start_url && /\/movel\.html$/.test(m.start_url) && m.display === "standalone", `manifesto do celular: start_url ${m.start_url}, ${m.display}`);

    // abrir o exemplo_buck: o editor do simu no iframe, em tela cheia
    await pg.locator("#l-exemplos .linha", { hasText: "exemplo_buck" }).first().tap();
    let simu = null;
    for (let k = 0; k < 60 && !simu; k++) { await pg.waitForTimeout(500); simu = pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())); }
    const descarta = pg.frameLocator("#f-simu").locator(".modal button", { hasText: "Descartar" });
    await pg.waitForTimeout(2500); if (await descartaSePerguntar()) await pg.waitForTimeout(3000);
    for (let k = 0; k < 40; k++) { if (/elementos/.test(await pg.locator("#sub").textContent())) break; await pg.waitForTimeout(500); }
    ok(/editando · \d+ elementos/.test(await pg.locator("#sub").textContent()), `aberto: "${await pg.locator("#sub").textContent()}"`);
    const vista = await simu.evaluate(() => ({ cls: document.body.className, cab: getComputedStyle(document.querySelector("header")).display,
      paleta: getComputedStyle(document.getElementById("paleta")).display, els: document.querySelectorAll("#svg g.el").length, h: document.getElementById("svg").getBoundingClientRect().height }));
    ok(/\bmovel\b/.test(vista.cls) && /vm-circuito/.test(vista.cls) && vista.cab === "none" && vista.paleta === "none" && vista.els > 5 && vista.h > 500,
      `o editor em tela cheia: ${vista.els} peças, sem cabeçalho (${vista.cab}) nem paleta (${vista.paleta}), desenho com ${Math.round(vista.h)} px`);

    // tocar numa peça: o painel sobe de baixo e nenhum campo ganha foco
    await pg.frameLocator("#f-simu").locator('#svg g.el[data-i="0"]').tap({ force: true }); await pg.waitForTimeout(1200);
    const painel = await simu.evaluate(() => { const p = document.getElementById("props"), r = p.getBoundingClientRect(), a = document.activeElement;
      return { cls: document.body.className, vis: getComputedStyle(p).display, base: Math.round(innerHeight - r.bottom), alto: Math.round(r.height), foco: a ? a.tagName + (a.type ? ":" + a.type : "") : "", campos: p.querySelectorAll("input").length }; });
    ok(/mv-props/.test(painel.cls) && painel.vis === "block" && painel.base <= 1 && painel.alto > 150 && painel.campos > 1, `o painel da peça sobe de baixo, colado no pé (${painel.alto} px, ${painel.campos} campos)`);
    ok(!/^(INPUT|TEXTAREA|SELECT)/.test(painel.foco), `tocar na peça não dá foco a campo (o teclado não sobe): foco em ${painel.foco || "nada"}`);
    ok(await pg.locator("#paleta").isHidden(), "com o painel aberto, o + sai da frente");
    await pg.frameLocator("#f-simu").locator("#props .mv-alca button").tap(); await pg.waitForTimeout(600);
    ok(!/mv-props/.test(await simu.evaluate(() => document.body.className)), "o × fecha o painel");

    // dois dedos: zoom (a viewBox do desenho encolhe)
    const vb0 = await simu.evaluate(() => +document.getElementById("svg").getAttribute("viewBox").split(" ")[2]);
    await simu.evaluate(async () => {
      const el = document.getElementById("svg"), r = el.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      const ev = (t, id, x) => el.dispatchEvent(new PointerEvent(t, { pointerId: id, clientX: x, clientY: cy, bubbles: true, pointerType: "touch", isPrimary: id === 1 }));
      ev("pointerdown", 1, cx - 40); ev("pointerdown", 2, cx + 40);
      for (let k = 1; k <= 10; k++) { ev("pointermove", 1, cx - 40 - 8 * k); ev("pointermove", 2, cx + 40 + 8 * k); await new Promise((ok) => setTimeout(ok, 16)); }
      ev("pointerup", 1, cx - 120); ev("pointerup", 2, cx + 120);
    });
    const vb1 = await simu.evaluate(() => +document.getElementById("svg").getAttribute("viewBox").split(" ")[2]);
    ok(vb1 < vb0 * 0.6, `dois dedos dão zoom: a largura vista foi de ${Math.round(vb0)} para ${Math.round(vb1)}`);

    // o Mover: toca na peça, no Mover do painel, e o próximo toque na folha é onde ela fica (o Desfazer volta); arrastar o
    // dedo a partir de uma peça move a folha, não a peça
    const pos = () => simu.evaluate(() => { const e = dados.folhas[folhaAtual].elementos.find((x) => x.nome === "R.1"); return e.x; });
    const centroR1 = () => simu.evaluate(() => { const i = dados.folhas[folhaAtual].elementos.findIndex((x) => x.nome === "R.1");
      const g = document.querySelector(`#svg g.el[data-i="${i}"] .corpo`) || document.querySelector(`#svg g.el[data-i="${i}"]`); const r = g.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
    await simu.evaluate(() => ajusta()); await pg.waitForTimeout(300);
    const x0 = await pos();
    let [cx, cy] = await centroR1();
    await simu.evaluate(async ([cx, cy]) => {                 // arrastar o dedo a partir da peça
      const el = document.elementFromPoint(cx, cy), ev = (t, x) => el.dispatchEvent(new PointerEvent(t, { pointerId: 9, clientX: x, clientY: cy, bubbles: true, pointerType: "touch", isPrimary: true }));
      ev("pointerdown", cx); for (let k = 1; k <= 10; k++) { ev("pointermove", cx + 9 * k); await new Promise((ok) => setTimeout(ok, 20)); } ev("pointerup", cx + 90);
    }, [cx, cy]); await pg.waitForTimeout(600);
    ok(await pos() === x0, "arrastar o dedo a partir de uma peça move a folha, não a peça");
    await simu.evaluate(() => ajusta()); await pg.waitForTimeout(300); [cx, cy] = await centroR1();
    const quadro = await pg.locator("#f-simu").boundingBox();
    await pg.touchscreen.tap(quadro.x + cx, quadro.y + cy); await pg.waitForTimeout(1200);
    const bt = pg.frameLocator("#f-simu").locator("#mv-mover");
    ok(await bt.count() === 1, "o painel da peça tem o Mover");
    await bt.tap(); await pg.waitForTimeout(500);
    const faixa = await simu.evaluate(() => { const f = document.getElementById("mv-faixa"); return !f.hidden && getComputedStyle(f).display !== "none" ? f.textContent : ""; });
    ok(/R\.1/.test(faixa) && !/mv-props/.test(await simu.evaluate(() => document.body.className)), `Mover fecha o painel e a faixa diz o que fazer: "${faixa}"`);
    await pg.touchscreen.tap(quadro.x + cx + 64, quadro.y + cy); await pg.waitForTimeout(1500);
    const x1 = await pos();
    ok(x1 > x0 && await simu.evaluate(() => document.getElementById("mv-faixa").hidden), `o toque seguinte é onde a peça fica: R.1 x ${x0} → ${x1}, a faixa some`);
    await pg.frameLocator("#f-simu").locator("#mv-zoom .mv-desfaz").tap(); await pg.waitForTimeout(1500);   // o ↶ em cima do zoom
    ok(await pos() === x0, `o ↶ (Desfazer, em cima do zoom) volta a peça (x ${await pos()})`);
    // o Mover começado e outra aba (ou outra folha) no meio: cancela (o toque seguinte não move nada)
    await simu.evaluate(() => ajusta()); await pg.waitForTimeout(300); [cx, cy] = await centroR1();
    await pg.touchscreen.tap(quadro.x + cx, quadro.y + cy); await pg.waitForTimeout(1200);
    await pg.frameLocator("#f-simu").locator("#mv-mover").tap(); await pg.waitForTimeout(400);
    await pg.locator('.aba[data-tab="controle"]').tap(); await pg.waitForTimeout(800); await pg.locator('.aba[data-tab="circuito"]').tap(); await pg.waitForTimeout(1200);
    const faixa2 = await simu.evaluate(() => document.getElementById("mv-faixa").hidden);
    await simu.evaluate(() => ajusta()); await pg.waitForTimeout(300); [cx, cy] = await centroR1();
    await pg.touchscreen.tap(quadro.x + cx + 64, quadro.y + cy + 40); await pg.waitForTimeout(1200);
    ok(faixa2 && await pos() === x0, `trocar de aba no meio do Mover o cancela: a faixa some e a peça fica (x ${await pos()})`);
    await simu.evaluate(() => seleciona(null)); await pg.waitForTimeout(300);

    // o Run (sem fim), ao lado do ▶: um toque liga (com o aviso), o ▶ anda sem fim, com o botão travado, e para no ⏹; outro desliga
    const run = () => pg.evaluate(() => { const b = document.getElementById("run"); return { vis: !!b.offsetParent, on: b.getAttribute("aria-pressed") === "true", trava: b.disabled, aviso: document.querySelector("#aviso span").textContent,
      sub: document.getElementById("sub").textContent, cabe: document.getElementById("rodar").getBoundingClientRect().right <= innerWidth }; });
    let rn = await run(); ok(rn.vis && !rn.on && !rn.trava && rn.cabe, `o Run ao lado do ▶, desligado: ${JSON.stringify(rn)}`);
    await pg.locator("#run").tap(); await pg.waitForTimeout(500); rn = await run();
    ok(rn.on && /Run ligado/.test(rn.aviso), `um toque liga: "${rn.aviso}"`);
    await pg.locator("#rodar").tap(); await pg.waitForFunction(() => /^Run · .*sem fim/.test(document.getElementById("sub").textContent), null, { timeout: 60000 });
    rn = await run(); ok(rn.on && rn.trava, `o ▶ anda sem fim, com o Run travado: "${rn.sub}"`);
    await pg.locator("#rodar").tap(); await pg.waitForFunction(() => !document.getElementById("run").disabled, null, { timeout: 60000 });
    await pg.locator('.aba[data-tab="circuito"]').tap(); await pg.locator("#run").tap(); await pg.waitForTimeout(500); rn = await run();
    ok(!rn.on && /Run desligado/.test(rn.aviso), `parado, outro toque desliga: "${rn.aviso}"`);

    // ▶: o andamento em cima, o aviso de pronta e o scope (o próprio, ?movel=1)
    await pg.locator("#rodar").tap();
    let sub = ""; for (let k = 0; k < 240; k++) { await pg.waitForTimeout(500); sub = await pg.locator("#sub").textContent(); if (/pronta/.test(sub)) break; }
    ok(/rodada pronta · \d+ amostras/.test(sub), `▶ rodou: "${sub}"`);
    ok(await pg.locator("#aviso.on").count() === 1 && /Ver scope/.test(await pg.locator("#aviso-bt").textContent()), "o aviso de rodada pronta com o atalho para o scope");
    await pg.locator("#aviso-bt").tap(); await pg.waitForTimeout(4000);
    const sc = pg.frames().find((f) => /\/maisim\/scope\/.*movel=1/.test(f.url()));
    const grafs = sc ? await sc.evaluate(() => ({ cls: document.body.className, u: document.querySelectorAll(".u-over").length })) : null;
    ok(grafs && /movel/.test(grafs.cls) && grafs.u > 0, `a aba Scope mostra a rodada: ${grafs ? grafs.u : 0} gráfico(s), modo celular`);
    // o Comparar A/B a um toque: no cabeçalho recolhido, o botão abre a escolha das rodadas e entra no Comparar
    const SC = pg.frameLocator("#f-scope");
    if (!(await sc.evaluate(() => document.querySelector("header").classList.contains("recolhido")))) { await SC.locator("#bt-cab").tap(); await pg.waitForTimeout(400); }
    const ab0 = await SC.locator("#bt-ab").isVisible();
    if (ab0) { await SC.locator("#bt-ab").tap(); await pg.waitForTimeout(1200); }
    const ab = await sc.evaluate(() => ({ ativo: document.getElementById("bt-comparar").classList.contains("ativo"), b: !!document.getElementById("sel-b").offsetParent,
      opcoes: document.getElementById("sel-b").options.length, aberto: !document.querySelector("header").classList.contains("recolhido") }));
    ok(ab0 && ab.ativo && ab.b && ab.aberto && ab.opcoes > 1, `Comparar A/B a um toque no cabeçalho recolhido: Comparar ativo, a escolha de B à vista (${ab.opcoes} opções)`);
    ok(!(await SC.locator("#bt-indice").isVisible()), "o ☰ Índice não aparece no scope do celular (o índice não aparece ali: o botão não fazia nada)");

    // Controle e IA: o mesmo editor, noutra vista (sem foco automático)
    await pg.locator('.aba[data-tab="controle"]').tap(); await pg.waitForTimeout(1500);
    const ctl = await simu.evaluate(() => ({ cls: document.body.className, vis: getComputedStyle(document.getElementById("painel-controle")).display, tela: getComputedStyle(document.getElementById("tela")).display }));
    ok(/vm-controle/.test(ctl.cls) && ctl.vis !== "none" && ctl.tela === "none", "Controle: o painel do controle em tela cheia");
    await pg.frameLocator("#f-simu").locator("#ctl-editor .view-lines, #ctl-editor textarea").first().tap({ position: { x: 120, y: 40 } }); await pg.waitForTimeout(600);
    const focoCod = await simu.evaluate(() => document.activeElement && document.activeElement.tagName);
    ok(focoCod === "TEXTAREA", `tocar no código deixa digitar (o foco que a pessoa pediu passa): foco em ${focoCod}`);
    await simu.evaluate(() => document.activeElement && document.activeElement.blur());
    await pg.locator('.aba[data-tab="ia"]').tap(); await pg.waitForTimeout(1500);
    const ia = await simu.evaluate(() => { const a = document.activeElement; return { cls: document.body.className, vis: getComputedStyle(document.getElementById("ctl-claude")).display, foco: a ? a.tagName : "" }; });
    ok(/vm-ia/.test(ia.cls) && ia.vis !== "none", "IA: a conversa em tela cheia");
    ok(ia.foco !== "TEXTAREA" && ia.foco !== "INPUT", `abrir a IA não dá foco à caixa de texto: foco em ${ia.foco}`);

    // o arquivo muda no editor (Salvar como…): a casca acompanha (o título e o Exportar .msd usam o de agora)
    await simu.evaluate(() => { const s = document.getElementById("sel-modelo"), o = new Option("copia_movel.ipes", "circuitos/copia_movel.ipes"); s.add(o); s.value = o.value; });
    await pg.locator('.aba[data-tab="circuito"]').tap(); await pg.waitForTimeout(1500);
    ok(/copia_movel/.test(await pg.locator("#titulo").textContent()), `depois de Salvar como…, a casca usa o arquivo novo: "${await pg.locator("#titulo").textContent()}"`);
    // o ⋯: a ⚙ (os parâmetros da simulação) abre no editor, sem foco (e o + sai da frente dela; abrir outro circuito com
    // ela aberta: o editor novo começa sem janela, e o + volta)
    await pg.locator('.aba[data-tab="circuito"]').tap(); await pg.waitForTimeout(800);
    await pg.locator("#mais").tap(); await pg.waitForTimeout(500);
    await pg.locator("#g-corpo .menu-lista button").first().tap(); await pg.waitForTimeout(1200);
    const ps = await simu.evaluate(() => { const a = document.activeElement; return { modal: !!document.querySelector(".modal"), foco: a ? a.tagName : "" }; });
    ok(ps.modal && ps.foco !== "INPUT", `⋯ → Simulação abre a ⚙ do editor, sem foco (foco em ${ps.foco})`);
    ok(await pg.locator("#paleta").isHidden(), "com uma janela do editor aberta, o + sai da frente");
    await pg.locator('.aba[data-tab="inicio"]').tap(); await pg.waitForTimeout(500);
    await pg.locator("#l-exemplos .linha", { hasText: "exemplo_boost" }).first().tap(); await pg.waitForTimeout(4000);
    if (await descartaSePerguntar()) await pg.waitForTimeout(3000);
    ok(await pg.locator("#paleta").isVisible(), "abrir outro circuito com uma janela aberta: o + volta (o editor novo começa sem janela)");
    // a aba Scope do outro circuito: a rodada DELE, ou (sem nenhuma) só o aviso, sem scope carregado — não a do exemplo_buck que
    // rodou antes, nem o scope sem rodada (que se liga à rodada ao vivo do servidor, de qualquer circuito; Codex, #205)
    await pg.locator('.aba[data-tab="scope"]').tap(); await pg.waitForTimeout(3000);
    const src = await pg.locator("#f-scope").getAttribute("src"), a = new URLSearchParams((src || "").split("?")[1] || "").get("a");
    const aviso = await pg.locator("#scope-vazio").isVisible(), comScope = await pg.locator("#f-scope").isVisible();
    const dele = a ? (await pg.evaluate(async (a) => ((await (await fetch("/maisim/scope/rodadas")).json()).find((x) => x.arq === a) || {}).modelo || "", a)).includes("exemplo_boost")
      : aviso && !comScope && src === "about:blank";
    ok(dele, `abrir outro circuito: a aba Scope mostra a rodada dele ou só o aviso (${a ? a.split("/").slice(-2).join("/") : `aviso ${aviso}, scope ${src}`}), não a do exemplo_buck`);
    // os botões da IA no Controle levam à aba IA (a conversa não aparece na vista do Controle)
    await pg.locator('.aba[data-tab="controle"]').tap(); await pg.waitForTimeout(1200);
    await pg.frameLocator("#f-simu").locator("#ctl-claude-bt").tap(); await pg.waitForTimeout(1200);
    ok(await pg.locator('.aba[data-tab="ia"]').getAttribute("aria-selected") === "true", "Controle → o botão IA leva à aba IA (a conversa fica lá)");
    // os erros do editor (o cabeçalho dele, onde eles apareciam, não aparece no celular) vão para o aviso da casca, em vermelho
    await pg.locator('.aba[data-tab="circuito"]').tap(); await pg.waitForTimeout(800);
    await pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())).evaluate(() => msg("erro de teste do celular", "erro")); await pg.waitForTimeout(500);
    ok(await pg.locator("#aviso.on.erro").count() === 1 && /erro de teste do celular/.test(await pg.locator("#aviso-tx").textContent()), "um erro do editor aparece no aviso da casca, em vermelho");
    // subcircuito: o painel dele tem o Abrir (no PC é o duplo clique, que no celular não chega)
    await pg.locator('.aba[data-tab="inicio"]').tap(); await pg.waitForTimeout(600);
    await pg.locator(".linha", { hasText: "exemplo_cascata_hb" }).first().tap(); await pg.waitForTimeout(4000);
    if (await descartaSePerguntar()) await pg.waitForTimeout(3000);
    const sm = () => pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url()));
    const iSub = await sm().evaluate(() => dados.folhas[folhaAtual].elementos.findIndex((x) => x.tipo === "SUBCIRCUIT" && dados.folhas[x.uid]));
    const folhaSub = { antes: "", depois: "" };
    if (iSub >= 0) { folhaSub.antes = await sm().evaluate(() => folhaAtual);
      await pg.frameLocator("#f-simu").locator(`#svg g.el[data-i="${iSub}"]`).tap({ force: true }); await pg.waitForTimeout(1200);
      await pg.frameLocator("#f-simu").locator("#mv-abre-sub").tap(); await pg.waitForTimeout(1500); folhaSub.depois = await sm().evaluate(() => folhaAtual); }
    ok(iSub >= 0 && folhaSub.depois && folhaSub.depois !== folhaSub.antes && await pg.frameLocator("#f-simu").locator("#mv-volta").isVisible(), `o Abrir do painel entra no subcircuito (folha ${folhaSub.antes} → ${folhaSub.depois}, com o ‹ de volta)`);
    // + Novo circuito no Início: o editor pede o nome e o título da casca passa a ser ele (quando o servidor responde: espera o
    // nome aparecer, e não um tempo fixo, que numa máquina lenta acabava antes; se não vier, a conferência falha com o que ficou)
    const esperaTitulo = (nome) => pg.waitForFunction((n) => document.getElementById("titulo").textContent.includes(n), nome, { timeout: 15000 }).catch(() => {});
    await pg.locator('.aba[data-tab="inicio"]').tap(); await pg.waitForTimeout(600);
    await pg.locator("#novo-bt").tap();                   // (o nome é dado assim que o campo aparece: antes da 1ª conferência da ponte, o título ficava no circuito de antes)
    const campoNome = pg.frameLocator("#f-simu").locator(".modal input").first();
    if (await primeiro([["descartar", tem(botaoDescartar())], ["nome", tem(campoNome)]]) === "descartar") {
      await botaoDescartar().first().tap(); await pg.waitForTimeout(2500); await primeiro([["nome", tem(campoNome)]]);
    }
    if (await campoNome.count()) { await campoNome.fill("movel_novo_teste"); await pg.frameLocator("#f-simu").locator(".modal button.primario, .modal .m-ok").first().tap(); await esperaTitulo("movel_novo_teste"); await pg.waitForTimeout(500); }
    ok(/movel_novo_teste/.test(await pg.locator("#titulo").textContent()) && !(await pg.locator('.aba[data-tab="circuito"]').isDisabled()), `+ Novo circuito: o nome pedido vira o título ("${await pg.locator("#titulo").textContent()}")`);
    await pg.locator("#mais").tap(); await pg.waitForTimeout(500); const titMenu = await pg.locator("#g-tit").textContent(); await pg.locator("#g-fechar").tap(); await pg.waitForTimeout(300);
    ok(titMenu === "movel_novo_teste", `o ⋯ de um circuito novo tem o nome dele, não o interno ("${titMenu}")`);
    const subNovo = await pg.locator("#sub").textContent();
    ok(/folha em branco/.test(subNovo), `o circuito novo, sem peças, diz "${subNovo}" (antes ficava em "abrindo…" para sempre)`);
    // o novo, ainda sem arquivo, com uma peça: o app reaberto mostra "Aberto agora" (o servidor diz arquivo: null) e tocar abre o
    // mesmo rascunho, com a peça, sem perguntar (Codex, #207)
    await pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())).evaluate(() => pede("CREATE", ["R.1", 10, 10, "R"], "teste")); await pg.waitForTimeout(1600);
    const subUma = await pg.locator("#sub").textContent();
    ok(/· 1 elemento$/.test(subUma), `pôr uma peça atualiza o "editando · N elementos" ("${subUma}")`);
    await pg.reload(); await pg.waitForTimeout(2500);
    const cardR = await pg.locator("#g-aberto").isVisible() ? await pg.locator("#g-aberto").innerText() : "";
    await pg.locator("#aberto-bt").tap().catch(() => {}); await pg.waitForTimeout(4500);
    const rasc = await pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())).evaluate(() => dados ? dados.folhas[folhaAtual].elementos.map((e) => e.nome) : []).catch(() => []);
    ok(/sem nome/.test(cardR) && /sem salvar/.test(cardR) && rasc.includes("R.1") && await pg.frameLocator("#f-simu").locator(".modal").count() === 0,
      `o circuito novo sem arquivo, com uma peça: "Aberto agora" ("${cardR.replace(/\n/g, " · ")}") abre o rascunho como está (${rasc.join(",")})`);
    // + Novo com o rascunho sem salvar no servidor: a casca pergunta antes (abrir para salvar, ou descartar); descartando, o editor
    // só pede o nome, a folha vem em branco e o título é o nome dado (antes: o rascunho aparecia atrás da pergunta, e o título
    // ficava "circuito_sem_nome")
    await pg.locator('.aba[data-tab="inicio"]').tap(); await pg.waitForTimeout(500);
    await pg.locator("#novo-bt").tap(); await pg.waitForTimeout(1200);
    const nomeL = pg.frameLocator("#f-simu").locator(".modal input").first();
    const pergunta = await primeiro([["casca", tem(pg.locator("#gaveta.on"))], ["nome", tem(nomeL)]]) === "casca" ? await pg.locator("#g-corpo").innerText() : "";
    if (pergunta) { await pg.locator("#g-corpo .menu-lista button").nth(1).tap(); await pg.waitForTimeout(4500); await primeiro([["nome", tem(nomeL)]]); }
    if (await nomeL.count()) { await nomeL.fill("movel_limpo"); await pg.frameLocator("#f-simu").locator(".modal .m-ok").first().tap(); await esperaTitulo("movel_limpo"); await pg.waitForTimeout(500); }
    const limpo = await pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())).evaluate(() => dados.folhas[folhaAtual].elementos.length).catch(() => -1);
    ok(/Descartar/.test(pergunta) && limpo === 0 && /movel_limpo/.test(await pg.locator("#titulo").textContent()) && await pg.frameLocator("#f-simu").locator(".modal").count() === 0,
      `+ Novo com um rascunho sem salvar: pergunta antes, e o novo vem em branco (${limpo} peças) com o nome dado ("${await pg.locator("#titulo").textContent()}")`);
    await pg.locator('.aba[data-tab="inicio"]').tap(); await pg.waitForTimeout(500);   // de volta ao exemplo_boost (o rascunho descartado)
    await pg.locator("#l-exemplos .linha", { hasText: "exemplo_boost" }).first().tap(); await pg.waitForTimeout(4000);
    if (await descartaSePerguntar()) await pg.waitForTimeout(3000);
    // o circuito aberto no servidor, com uma mudança sem salvar: o app reaberto mostra "Aberto agora" no Início, e tocar abre
    // o mesmo circuito com a mudança (sem perguntar se descarta); sem isto o celular não achava o que o Atualizar pedia para salvar
    const simu2 = () => pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url()));
    const alvo = await simu2().evaluate(async () => { const e = dados.folhas[folhaAtual].elementos.find((x) => x.tipo === "R"); await pede("SETP", [qualificado(e), "R", "77"], "teste"); return e.nome; });
    await pg.waitForTimeout(1200); await pg.reload(); await pg.waitForTimeout(2500);
    const card = await pg.locator("#g-aberto").isVisible() ? await pg.locator("#g-aberto").innerText() : "";
    ok(/exemplo_boost/.test(card) && /sem salvar/.test(card), `o app reaberto mostra o circuito aberto no servidor, sem salvar: "${card.replace(/\n/g, " · ")}"`);
    await pg.locator("#aberto-bt").tap(); await pg.waitForTimeout(4000);
    const r77 = simu2() ? await simu2().evaluate((n) => (dados.folhas[folhaAtual].elementos.find((x) => x.nome === n) || {}).par, alvo) : null;
    ok(r77 && Object.values(r77).includes(77) && await pg.frameLocator("#f-simu").locator(".modal").count() === 0 && /exemplo_boost/.test(await pg.locator("#titulo").textContent()),
      `tocar em "Aberto agora" abre o mesmo circuito com a mudança (${alvo} ${JSON.stringify(r77)}), sem perguntar`);
    // ⋯ → Fechar o circuito, com uma mudança sem salvar: a pergunta do editor (descartar), e a casca volta ao Início com as abas
    // do circuito apagadas; o servidor fica sem circuito aberto (sem o ⋯, o celular não tinha como fechar um circuito)
    await pg.locator("#mais").tap(); await pg.waitForTimeout(500);
    await pg.locator("#g-corpo .menu-lista button").last().tap(); await pg.waitForTimeout(2000);
    const dF = pg.frameLocator("#f-simu").locator(".modal button", { hasText: "Descartar" }); const perguntou = await primeiro([["descartar", tem(dF)]]) === "descartar";
    if (perguntou) { await dF.first().tap(); await pg.waitForTimeout(2500); }
    const fechado = await pg.evaluate(async () => (await (await fetch("/maisim/simu/editor/aberto", { cache: "no-store" })).json()).fechado);
    ok(perguntou && fechado && await pg.locator('.aba[data-tab="circuito"]').isDisabled() && await pg.locator("#t-inicio").isVisible(),
      `⋯ → Fechar o circuito: pergunta o que fazer com a mudança, fecha no servidor (fechado ${fechado}) e volta ao Início`);
    // e reabrir: uma peça posta logo depois de abrir (antes da 1ª conferida, a cada 700 ms) também muda a contagem (Codex, #217)
    await pg.locator("#l-exemplos .linha", { hasText: "exemplo_boost" }).first().tap();
    // (o "editando · N elementos" só vem com o circuito aberto no editor do servidor: no Windows o abrir demora, e a peça posta
    // antes ia para o circuito de antes, fechado — "13 → editando · 1 elemento")
    for (const t0 = Date.now(); Date.now() - t0 < 60000 && !/editando · \d+ elementos/.test(await pg.locator("#sub").textContent());) await pg.waitForTimeout(100);
    const n0 = +((await pg.locator("#sub").textContent()).match(/(\d+) elementos/) || [0, -1])[1];
    const fr = () => pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url()));
    const antesR = await fr().evaluate(() => ({ arq: dados && dados.arq, editor: !!(dados && dados.editor), ligado: ed.ligado, n: dados && dados.folhas[folhaAtual].elementos.length }));
    await fr().evaluate(() => pede("CREATE", ["R.99", 60, 40, "R"], "teste"));
    for (const t0 = Date.now(); Date.now() - t0 < 10000 && !(await pg.locator("#sub").textContent()).includes(`${n0 + 1} elementos`);) await pg.waitForTimeout(100);
    const subLogo = await pg.locator("#sub").textContent();
    const ok99 = n0 > 0 && subLogo.includes(`${n0 + 1} elementos`);
    const visto = ok99 ? "" : ` · a página antes da peça: ${JSON.stringify(antesR)}; o servidor: ${JSON.stringify(await pg.evaluate(async () => (await (await fetch("/maisim/simu/editor/aberto", { cache: "no-store" })).json())).catch((e) => e.message))}`;
    ok(ok99, `uma peça posta logo depois de abrir muda a contagem (${n0} → "${subLogo}")${visto}`);
    await pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())).evaluate(() => desfazer()); await pg.waitForTimeout(1200);   // (o próximo teste começa com o circuito como estava)
    {
    // salvar o que a página monta na hora, no app do Android (MaiSimApp.salva): inteiro, em pedaços, com o nome; fora dele, nada muda
    const app = await ctx.newPage(); app.on("pageerror", (e) => erros.push(e.message));
    await app.addInitScript(() => { window.partes = {}; window.MaiSimApp = { salva: (id, nome, parte, fim) => { const x = window.partes[nome] = window.partes[nome] || { n: 0, tudo: "" }; x.n++; x.tudo += atob(parte); x.fim = fim; return true; } }; });
    await app.goto(PAGINA_URL + "/movel.html", { waitUntil: "load" });
    const sv = await app.evaluate(async () => {
      const dados = new Uint8Array(2000001).map((_, i) => (i * 7) % 251), a = document.createElement("a"), c = document.createElement("canvas"); c.width = c.height = 20;
      a.href = URL.createObjectURL(new Blob([dados])); a.download = "figura.pdf"; a.click(); URL.revokeObjectURL(a.href);
      const i = document.createElement("a"); i.href = c.toDataURL("image/png"); i.download = "painel.png"; i.click();
      for (let k = 0; k < 50 && !(window.partes["figura.pdf"] && window.partes["figura.pdf"].fim && window.partes["painel.png"]); k++) await new Promise((r) => setTimeout(r, 100));
      const f = window.partes["figura.pdf"], p = window.partes["painel.png"];
      return { n: f.n, igual: f.fim && f.tudo.length === dados.length && dados.every((x, j) => f.tudo.charCodeAt(j) === x), png: p.fim && p.tudo.slice(1, 4) };
    });
    ok(sv.n === 3 && sv.igual && sv.png === "PNG", `no app do Android, a figura e a imagem vão inteiras para os Downloads (${sv.n} pedaços, ${sv.png})`);
    await app.close();
    // o Voltar do celular (o app do Android chama maisimVoltar): o painel da peça, o diálogo, as abas até o Início; lá, false
    await pg.locator('.aba[data-tab="inicio"]').tap();
    await pg.locator("#l-exemplos .linha", { has: pg.getByText("exemplo_buck", { exact: true }) }).tap(); await pg.waitForTimeout(1500); await descartaSePerguntar();
    await primeiro([["abriu", abriu]]); const qS = pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())), volta = () => pg.evaluate(() => maisimVoltar());
    const onde = () => pg.evaluate(() => document.querySelector('.aba[aria-selected="true"]').dataset.tab);
    await qS.locator("#svg g.el").first().waitFor(); await qS.locator('#svg g.el[data-i="0"]').click({ force: true });
    await qS.waitForFunction(() => document.body.classList.contains("mv-props"));
    const v1 = await volta(), painelV = await qS.evaluate(() => document.body.classList.contains("mv-props"));
    ok(v1 === true && !painelV && await onde() === "circuito", `Voltar com o painel da peça aberto: fecha o painel, no mesmo circuito (${v1}, ${await onde()})`);
    await pg.locator("#mais").tap(); const v2 = await volta();
    ok(v2 === true && !await pg.evaluate(() => document.getElementById("gaveta").classList.contains("on")), "Voltar com o ⋯ aberto: fecha o ⋯");
    await pg.locator("#mais").tap(); await pg.locator("#gaveta button", { hasText: "Salvar como" }).tap(); await qS.locator(".modal").waitFor();
    const v3 = await volta();
    ok(v3 === true && await qS.locator(".modal").count() === 0 && await onde() === "circuito", "Voltar com um diálogo aberto: cancela o diálogo");
    await pg.locator('.aba[data-tab="scope"]').tap(); await pg.waitForTimeout(800); const srcS = await pg.locator("#f-scope").getAttribute("src");
    const v4 = await volta(), o4 = await onde();
    await pg.locator('.aba[data-tab="controle"]').tap(); const v5 = await volta(), o5 = await onde();
    ok(v4 === true && o4 === "circuito" && v5 === true && o5 === "circuito" && await pg.locator("#f-scope").getAttribute("src") === srcS, `Voltar do Scope e do Controle: o Circuito (${o4}, ${o5})`);
    const v6 = await volta(), o6 = await onde(), v7 = await volta();
    ok(v6 === true && o6 === "inicio" && v7 === false, `Voltar do Circuito: o Início; no Início, o app vai para trás (${o6}, ${v7})`);
    }
    ok(!erros.length, `sem erros na casca${erros.length ? ": " + erros.join(" · ") : ""}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
