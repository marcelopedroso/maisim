// a tela de projeto do controle (static/projeto.js, o botão Projetar do painel Controle), na instância de teste, no computador:
// 1. exemplo_buck_compensador: abre larga, com os ganhos do painel (2,5 kHz, 55 graus), e diz que está sincronizado; mudar o
//    cruzamento (campo, arrastar o ponto do Bode, teclado) refaz o projeto; Usar estes ganhos os escreve no painel; Simular e
//    comparar roda o circuito, e o degrau simulado fica perto do calculado; um valor mudado no painel muda as curvas
// 1c. os cartões recolhem no título, com o resumo à vista, e assim ficam; os gráficos enchem a tela; o código à mão, e o Exportar; um
//    inversor de seis chaves diz o que fazer
// 2. exemplo_buck (sem código): Criar o controle escreve o controle em Python e em C, com a razão cíclica no CONST do circuito; o
//    degrau que falta na referência é oferecido, e a rodada confere com o calculado
// 3. um pulso fixo (SIGNAL) no GATE: Criar o controle o troca por um CONST e põe o PWM no código
// 4. as escolhas ficam com o circuito (recarregar a página); a planta digitada; o erro escrito; em inglês, tudo em inglês
const { chromium } = require("playwright");
const { PAGINA_URL, SIMU_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  let b;
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 1000 }, locale: "pt-BR" }), pg = await ctx.newPage(); pg.setDefaultTimeout(12000);
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const servidor = (rota, corpo) => fetch(SIMU_URL + "/maisim/simu/" + rota, corpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) } : {}).then((r) => r.json());
    const calma = () => pg.waitForFunction(() => projeto.estado.r && !projeto.estado.voando && !projeto.estado.dePe, null, { timeout: 30000 }).then(() => pg.waitForTimeout(250));
    const entra = async (arq) => {
      if (arq) { await pg.waitForTimeout(1000); await servidor("editor/abrir", { arq, modo: "descartar" }); await pg.evaluate((a) => { try { localStorage.setItem("maisim-simu-modelo", a); } catch { /* a primeira página */ } }, arq); }   // (a página reabre o último circuito dela)
      await pg.goto(PAGINA_URL + "/maisim/simu/");
      for (let k = 0; k < 60 && !(await pg.evaluate(() => typeof dados !== "undefined" && dados && dados.editor)); k++) { if (await pg.$(".modal-fundo")) await pg.click(".modal .m-ok"); await pg.waitForTimeout(400); }
      await pg.evaluate(() => mostraDoca("controle")); await pg.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 });
      if (await pg.evaluate(() => $("ctl-projeto").hidden)) await pg.click("#ctl-proj-bt"); await calma(); };
    const R = (f, a) => pg.evaluate(f, a), txt = (s) => pg.textContent(s);
    const simula = async () => {                         // Simular e comparar, com a janela do degrau, se aparecer
      await R(() => { projeto.estado.comp = null; projeto.estado.compMsg = ""; }); await pg.click("#pj-simula");
      await pg.waitForFunction(() => document.querySelector(".modal") || projeto.estado.simulando || projeto.estado.comp || projeto.estado.compMsg, null, { timeout: 30000 }); await pg.waitForTimeout(300);   // o que vier primeiro: a janela ou a rodada
      let janela = ""; if (await pg.$(".modal")) { janela = await txt(".modal p"); await pg.click(".modal .m-ok"); }
      await pg.waitForFunction(() => !projeto.estado.simulando && (projeto.estado.comp || projeto.estado.compMsg), null, { timeout: 90000 }); await pg.waitForTimeout(300);
      return { janela, ...(await R(() => ({ rel: projeto.estado.comp && projeto.estado.comp.rel, frase: $("pj-compara").textContent, curvas: document.querySelectorAll("#pj-degrau path.c2").length, n: projeto.estado.comp ? projeto.estado.comp.t.length : 0 }))) }; };
    const cria = async () => { await pg.click("#pj-cria"); await pg.waitForSelector(".modal"); const t = await txt(".modal p"); await pg.click(".modal .m-ok"); await pg.waitForFunction(() => ctl.dados.controle.ativo && ctl.dados.controle.parametros.some((x) => x.nome === "ki"), null, { timeout: 20000 }); await pg.waitForTimeout(1200); await calma(); return t; };

    // 1. os ganhos que já estão no painel
    await entra("exemplos/exemplo_buck_compensador.ipes");
    const v = await R(() => { const c = $("ctl-projeto").getBoundingClientRect(), h = document.querySelector("header").getBoundingClientRect(); return { larga: $("ctl-projeto").classList.contains("larga"), w: c.width, cobre: Math.abs(c.top - h.bottom) < 2 && Math.abs(c.left - h.left) < 2 && Math.abs(c.right - innerWidth) < 2,
      resumo: $("pj-resumo").textContent, sinc: $("pj-sinc").className, cols: new Set([...document.querySelectorAll(".pj-form, .pj-explica, .pj-direita")].map((x) => Math.round(x.getBoundingClientRect().left))).size, vaza: [...document.querySelectorAll("#ctl-projeto .pj-cartao")].filter((x) => x.scrollWidth > x.clientWidth + 1).length, tex: !!document.querySelector("#pj-gs .katex") }; });
    ok(v.larga && v.cobre && v.cols === 3 && !v.vaza && v.tex, `aberta por cima do desenho, em três colunas, sem nada cortado (${Math.round(v.w)} px)`);
    ok(/2,5 kHz/.test(v.resumo) && /55°/.test(v.resumo) && /4,3×/.test(v.resumo) && /\bok\b/.test(v.sinc) && /código em C usam/.test(await txt("#pj-sinc")), `os ganhos do painel: ${v.resumo.trim()}; sincronizado`);
    // a barra de cima muda de altura sem a janela mudar: a tela do projeto acompanha; o editor de código com o processo auxiliar dele
    const enc = () => R(() => { const c = $("ctl-projeto").getBoundingClientRect(), h = document.querySelector("header").getBoundingClientRect(); return Math.round(Math.abs(c.top - h.bottom) * 10) / 10; }); await R(() => { document.querySelector("header").style.paddingBottom = "40px"; }); await pg.waitForTimeout(250);
    const e1 = await enc(); await R(() => { document.querySelector("header").style.paddingBottom = ""; }); await pg.waitForTimeout(250); const e2 = await enc(); ok(e1 < 2 && e2 < 2, `a barra de cima com mais uma linha não cobre a tela do projeto (${e1} e ${e2} px)`);
    ok(pg.workers().length > 0 && pg.workers().every((w) => /^blob:/.test(w.url())), `o editor de código usa o processo auxiliar, num endereço da própria página (${pg.workers().map((w) => w.url().slice(0, 30)).join(", ") || "nenhum"})`);
    // acima do ganho limite: diz instável, e não escreve margem de ganho no Bode
    const regua = async (v) => { await R((v) => { const x = $("pj-k-r"); x.value = v; x.dispatchEvent(new Event("input", { bubbles: true })); }, v); await pg.waitForTimeout(150); await calma(); return R(() => ({ k: $("pj-k").textContent, inst: !projeto.estado.r.margens.estavel, gm: projeto.estado.r.margens.gm, bode: [...document.querySelectorAll("#pj-ganho text.rot")].map((x) => x.textContent) })); };
    const acima = []; for (const v of [850, 880, 910, 940, 970, 1000]) { const x = await regua(v); if (x.inst) acima.push(x); } ok(acima.length > 2 && acima.every((x) => !x.bode.some((t) => /×/.test(t)) && !(x.gm > 1e6)), `acima do ganho limite (${acima.map((x) => x.k).join(", ")}): instável, sem margem de ganho escrita no Bode`);
    await pg.click("#pj-k1"); await pg.waitForTimeout(150); await calma();
    await pg.click("#pj-larga"); await pg.waitForTimeout(300); const e = await R(() => ({ larga: $("ctl-projeto").classList.contains("larga"), dentro: $("ctl-codigo").contains($("ctl-projeto")), vista: getComputedStyle($("pj-vista")).display, graf: [...document.querySelectorAll("#ctl-projeto .pj-g")].filter((x) => x.offsetHeight).length }));
    ok(!e.larga && e.dentro && e.vista === "flex" && e.graf === 1, "de volta ao painel estreito: um gráfico por vez, com Bode, Raízes e Degrau para escolher");
    await pg.click("#pj-larga"); await pg.waitForTimeout(300);
    await pg.fill("#pj-fc", "2k"); await pg.keyboard.press("Enter"); await pg.waitForTimeout(100); await calma();
    let r = await R(() => ({ modo: projeto.estado.r.modo, fc: projeto.estado.r.margens.fc, pm: projeto.estado.r.margens.pm, usa: $("pj-usa").disabled, muda: document.querySelectorAll("#pj-par tr.muda").length }));
    ok(r.modo === "projeto" && Math.abs(r.fc - 2000) < 1 && Math.abs(r.pm - 55) < 0.6 && !r.usa && r.muda >= 2, `2k no cruzamento: projeto novo em ${Math.round(r.fc)} Hz com ${r.pm.toFixed(0)} graus, diferente do painel`);
    const bola = await (await pg.$("#pj-fase .puxa .bola")).boundingBox(); await pg.mouse.move(bola.x + 7, bola.y + 7); await pg.mouse.down(); for (let k = 1; k <= 6; k++) await pg.mouse.move(bola.x + 7, bola.y + 7 + 1.5 * k); await pg.mouse.up(); await pg.waitForTimeout(100); await calma();
    r = await R(() => ({ pm: projeto.estado.r.margens.pm, campo: $("pj-pm").value })); ok(r.pm < 52 && r.pm > 30 && r.campo === `${Math.round(r.pm)}°`, `arrastar o ponto da fase para baixo: margem de ${r.campo}`);
    await pg.focus("#pj-ganho .puxa"); const antes = await R(() => projeto.estado.r.margens.fc); await pg.keyboard.press("ArrowRight"); await pg.waitForTimeout(150); await calma(); const depois = await R(() => projeto.estado.r.margens.fc);
    ok(Math.abs(depois / antes - 1.05) < 0.01, `a seta do teclado leva o cruzamento de ${Math.round(antes)} para ${Math.round(depois)} Hz`);
    await pg.fill("#pj-pm", "55"); await pg.keyboard.press("Enter"); await pg.fill("#pj-fc", "2000"); await pg.keyboard.press("Enter"); await pg.waitForTimeout(150); await calma();
    await pg.click("#pj-usa"); await pg.waitForTimeout(900); await calma();
    const painel = (await servidor("editor/controle")).controle, ki = painel.parametros.find((x) => x.nome === "ki").valor; r = await R(() => ({ modo: projeto.estado.r.modo, sinc: $("pj-sinc").className, fc: projeto.estado.r.margens.fc, ki: projeto.estado.r.compensador.ki }));
    ok(r.modo === "painel" && /ok/.test(r.sinc) && Math.abs(r.fc - 2000) < 2 && Math.abs(ki / r.ki - 1) < 1e-4 && ki !== 146.09, `Usar estes ganhos: o painel guardou ki = ${ki}, e a malha lida dele cruza em ${Math.round(r.fc)} Hz`);
    let s = await simula();
    ok(s.rel != null && s.rel < 0.15 && s.curvas === 1 && s.n > 50, `Simular e comparar: ${s.frase}`);
    const bx = await (await pg.$("#pj-degrau")).boundingBox(); await pg.mouse.move(bx.x + bx.width / 2, bx.y + 90); await pg.waitForTimeout(150); const bal = await R(() => ({ h: $("pj-balao").hidden, t: $("pj-balao").textContent, c: document.querySelectorAll("#pj-balao i.c2").length }));
    ok(!bal.h && bal.c === 1 && /V/.test(bal.t), `o balão no degrau mostra o calculado e o simulado: ${bal.t}`);
    await pg.screenshot({ path: "projeto_controle.png" });
    await R(async () => { ctl.dados.controle.parametros.find((x) => x.nome === "ki").valor = 300; desenhaLigacoes(); await guardaControle(); }); await pg.waitForTimeout(200); await calma();
    r = await R(() => ({ ki: projeto.estado.r.compensador.ki, sim: document.querySelectorAll("#pj-degrau path.c2").length })); ok(r.ki === 300 && !r.sim, "um ki mudado no painel muda as curvas, e a rodada de antes sai do gráfico");

    await pg.click('#pj-modo [data-v="projeto"]'); await pg.fill("#pj-fc", "4k"); await pg.keyboard.press("Enter"); await pg.waitForTimeout(150); await calma(); r = await R(() => ({ t: $("pj-texto").textContent, ki: $("pj-comp").textContent }));
    ok(/ainda está longe da referência/.test(r.t) && /Os zeros/.test(r.t) && /0,\d+ 1\/s/.test(r.ki), `um cruzamento alto demais: a tela explica por que a saída não chega (${(r.t.match(/Depois de[^:]*: [^.]*\./) || [""])[0]})`);

    // 1b. o Controle do trilho: a tela como uma página, com o nome do circuito e a troca dele; o Simu volta ao desenho
    const trilho = () => R(() => { const c = $("ctl-projeto"), n = (h) => document.querySelector(`#maisim-nav a.item[href="${h}"]`).classList.contains("ativo"), b = c.getBoundingClientRect(); return { vis: !c.hidden && b.width > 0, larga: c.classList.contains("larga"), painel: $("painel-controle").offsetWidth > 0, menu: n("/maisim/simu/?projeto=1"), simu: n("/maisim/simu/"), url: /[?&]projeto=1/.test(location.search), arq: $("pj-arq") && $("pj-arq").textContent }; });
    await R(() => { fechaTabela(); escondeDoca("controle"); }); await pg.waitForTimeout(300); await R(() => { window.semRecarregar = 1; });
    await pg.click('#maisim-nav a.item[href="/maisim/simu/?projeto=1"]'); await calma(); let n = await trilho();
    ok(n.vis && n.larga && n.menu && !n.simu && n.url && n.arq === "exemplo_buck_compensador" && await R(() => window.semRecarregar === 1), `o Controle do trilho abre a tela, sem recarregar, e diz o circuito: ${n.arq}`);
    await R(() => projeto.mudou(true)); await R(() => projeto.desenha()); await pg.waitForTimeout(100); await calma(); ok(await R(() => $("pj-gs").textContent.length > 5), "o mesmo circuito lido de novo: a G(s) continua escrita");
    ok(await R(() => { const s = $("pj-arq").firstElementChild; return s.scrollWidth <= s.clientWidth + 1; }), "o nome do circuito aparece inteiro");
    ok(await R(() => !$("pj-varios").hidden), "com mais de uma chave ou medida, a tela avisa para escolher");
    await pg.click('#maisim-nav a.item[href="/maisim/simu/"]'); await pg.waitForTimeout(400); n = await trilho();
    ok(!n.vis && !n.painel && !n.menu && n.simu && !n.url && await R(() => window.semRecarregar === 1), "o Simu do trilho volta ao desenho, com o painel Controle fechado, como estava");
    await pg.goto(PAGINA_URL + "/maisim/scope/"); await pg.click('#maisim-nav a.item[href="/maisim/simu/?projeto=1"]'); await pg.waitForFunction(() => typeof projeto !== "undefined" && projeto.noTrilho(), null, { timeout: 30000 }); await calma(); n = await trilho();
    ok(n.vis && n.larga && n.menu && n.url, "de outra página, o Controle do trilho abre o editor já na tela"); await pg.reload(); await pg.waitForFunction(() => typeof projeto !== "undefined" && projeto.noTrilho(), null, { timeout: 30000 }); await calma(); ok((await trilho()).vis, "recarregar a página volta à tela");
    await pg.click("#pj-arq"); await pg.fill(".busca-abrir", "exemplo_boost.ipes"); await pg.waitForTimeout(300); await pg.keyboard.press("Enter");
    // as mudanças não salvas: a pergunta vem quando o servidor responde (com um tempo fixo, num Windows ela veio depois e o teste ficou esperando o circuito)
    await pg.waitForFunction(() => document.querySelector(".modal .m-ok") || $("pj-arq").textContent === "exemplo_boost", null, { timeout: 30000 }); if (await pg.$(".modal .m-ok")) await pg.click(".modal .m-ok");
    await pg.waitForFunction(() => $("pj-arq").textContent === "exemplo_boost", null, { timeout: 30000 }); await calma(); n = await trilho();
    ok(n.vis && n.url && (await servidor("editor/aberto")).aberto === "exemplos/exemplo_boost.ipes", `trocar o circuito pela tela: agora a planta é a do ${n.arq}`);
    await pg.screenshot({ path: "projeto_trilho.png" }); await pg.click("#bt-scope"); await pg.waitForTimeout(500); n = await trilho();
    ok(!n.vis && await R(() => col.scope && $("col-scope").offsetWidth > 100), "o botão Scope do cabeçalho tira a tela e mostra o Scope"); await R(() => escondeDoca("scope"));

    // 1c. os cartões, a altura e o caminho do código
    await entra("exemplos/exemplo_buck_compensador.ipes"); if (!(await R(() => $("ctl-projeto").classList.contains("larga")))) await pg.click("#pj-larga"); await pg.waitForTimeout(400);
    const cart = (c) => pg.evaluate((c) => { const s = document.querySelector(`.pj-dobra[data-c="${c}"]`); return { alto: s.offsetHeight, campos: s.querySelector(".pj-corpo").offsetHeight > 0, mini: s.querySelector(".pj-mini").textContent, aria: s.querySelector(".pj-dobra-bt").getAttribute("aria-expanded") }; }, c);
    let k3 = await cart("amostragem"); ok(!k3.campos && k3.aria === "false" && /Ts 10/.test(k3.mini), `a amostragem começa recolhida, com o resumo: ${k3.mini}`);
    await pg.click('[data-dobra="amostragem"]'); k3 = await cart("amostragem"); await pg.focus('[data-dobra="planta"]'); await pg.keyboard.press("Enter"); let k1 = await cart("planta");
    ok(k3.campos && k3.aria === "true" && !k3.mini && !k1.campos && /v_o/.test(k1.mini), `abre com o clique, e recolhe com o teclado: ${k1.mini}`);
    await entra(null); ok((await cart("amostragem")).campos && !(await cart("planta")).campos, "recarregada, a página lembra quais estavam abertos");
    const enche = () => R(() => { const o = document.querySelector(".pj-rolo"), r = o.getBoundingClientRect(), b = (s) => Math.round(r.bottom - document.querySelector(s).getBoundingClientRect().bottom); return { cheia: $("ctl-projeto").classList.contains("pj-cheia"), sobra: [b(".pj-explica"), b('[data-g="degrau"]')], rola: o.scrollHeight - o.clientHeight, form: getComputedStyle(document.querySelector(".pj-form")).overflowY }; });
    let q1 = await enche(); await pg.setViewportSize({ width: 1920, height: 1200 }); await pg.waitForTimeout(500); let q2 = await enche();
    ok([q1, q2].every((x) => x.cheia && x.rola <= 0 && x.sobra.every((y) => y >= 0 && y <= 14)), `os gráficos vão até o fim da tela em 1600 × 1000 e em 1920 × 1200 (sobram ${q1.sobra} e ${q2.sobra} px)`);
    await pg.setViewportSize({ width: 1280, height: 620 }); await pg.waitForTimeout(500); q2 = await enche(); ok(!q2.cheia && q2.rola > 0, "numa janela baixa, a altura de sempre, e a tela rola"); await pg.setViewportSize({ width: 1600, height: 1000 }); await pg.waitForTimeout(400);
    await pg.click('[data-dobra="planta"]'); await pg.click('[data-dobra="amostragem"]');
    ok(/controle\.c/.test(await txt("#pj-ver")) && await R(() => $("pj-exporta").offsetWidth > 0), `com o controle em C, os botões do código: ${await txt("#pj-ver")}, ${await txt("#pj-exporta")}`);
    await pg.click("#pj-exporta"); await pg.waitForSelector(".modal"); const alvos = await R(() => document.querySelectorAll(".modal input[name=alvo]").length); await pg.keyboard.press("Escape"); await pg.waitForTimeout(200); ok(alvos >= 6 && !(await pg.$(".modal")), `Exportar o .c abre na própria tela, com ${alvos} destinos`);
    await pg.click("#pj-ver"); await pg.waitForTimeout(500); ok(await R(() => $("ctl-projeto").hidden && ctl.arq === "controle.c" && $("painel-controle").offsetWidth > 0 && /passo|step/.test(ctl.editor.getValue())), "Ver o controle.c mostra o código que roda, no painel");
    // a saída do projeto que não é a referência do painel: vai junto, com o degrau e o d0, ou ficam só os ganhos
    await entra("exemplos/exemplo_buck_compensador.ipes"); const poe12 = async () => { await pg.fill("#pj-alvo", "12"); await pg.keyboard.press("Enter"); await pg.waitForTimeout(150); await calma(); }; await poe12();
    ok(/v_ref dele está em 24 V/.test(await txt("#pj-sinc")) && !(await R(() => $("pj-usa").disabled)), `o projeto em 12 V e o painel em 24 V: ${await txt("#pj-sinc")}`);
    const lePainel = async () => { const c = (await servidor("editor/controle")).controle, v = Object.fromEntries(c.parametros.map((x) => [x.nome, x.valor])); return { v_ref: v.v_ref, d0: v.d0, ac: c.acionamentos.map((x) => x.valor).join() }; };
    await pg.click("#pj-usa"); await pg.waitForSelector(".modal"); const jan = await txt(".modal p"); await pg.click(".modal .m-extra"); await pg.waitForTimeout(700); await calma(); let l1 = await lePainel();
    ok(/12 V/.test(jan) && l1.v_ref === 24 && l1.ac === "24.2", `a janela pergunta (${jan.slice(0, 70)}…); Só os ganhos deixa a v_ref em ${l1.v_ref}`);
    await pg.click("#pj-usa"); await pg.waitForSelector(".modal"); await pg.click(".modal .m-ok"); await pg.waitForTimeout(700); await calma(); l1 = await lePainel();
    ok(l1.v_ref === 12 && l1.ac === "12.2" && l1.d0 > 0.25 && l1.d0 < 0.28 && /\bok\b/.test(await R(() => $("pj-sinc").className)), `Levar também: v_ref ${l1.v_ref}, o degrau ${l1.ac} e o d0 ${l1.d0}; sincronizado`);
    s = await simula(); ok(!s.janela && /ainda estava mudando/.test(s.frase), "o exemplo começa em 24 V, e o degrau em 2 ms entra com a saída ainda descendo: a tela avisa");
    await R(async () => { ctl.dados.controle.acionamentos[0].t = 0.0034; desenhaLigacoes(); await guardaControle(); }); await pg.waitForTimeout(200); await calma(); s = await simula(); const y0 = await R(() => projeto.estado.comp && projeto.estado.comp.ym[0]);
    ok(!s.janela && s.rel != null && s.rel < 0.2 && Math.abs(y0 - 12) < 0.01, `com o degrau em 3,4 ms, a simulação em 12 V confere: ${s.frase}`);
    await entra("exemplos/exemplo_inversor_trifasico.ipes"); const seis = await R(() => ({ e: $("pj-erro").textContent, n: document.querySelectorAll("#pj-outras select").length, c: [...document.querySelectorAll("#pj-outras select")].filter((x) => x.value === "complementar").length, g: !!projeto.estado.r.bode }));
    ok(seis.n === 5 && seis.c === 1 && /6 chaves/.test(seis.e) && !seis.g, `um inversor de seis chaves: a tela diz o que fazer: ${seis.e.slice(-60)}`);

    // 2. um circuito sem código: a razão cíclica no CONST que o circuito compara com a portadora
    await entra("exemplos/exemplo_buck.ipes");
    let t = await cria(), c = (await servidor("editor/controle")); const q = c.controle;
    ok(/\bd\b/.test(t) && q.ativo && q.c.usar && q.atuacoes.join() === "d" && Math.abs(q.Ts - 5e-5) < 1e-12 && q.atraso.modo === "amostra" && !c.erros.length && Object.keys(q.arquivos).join() === "compensador.py" && Object.keys(q.c.arquivos).sort().join() === "compensador.c,compensador.h,controle.c",
      `exemplo_buck, Criar o controle: ${Object.keys(q.c.arquivos).join(", ")} e o Python igual, Ts = ${q.Ts}, sem erros`);
    ok(/ok/.test(await R(() => $("pj-sinc").className)), "e já sincronizado com o projeto"); s = await simula();
    ok(/v_ref/.test(s.janela) && s.rel != null && s.rel < 0.06 && /100 ns/.test(s.frase), `sem degrau na referência, a tela oferece um; ${s.frase}`);

    // 3. o pulso fixo no GATE
    await entra("exemplos/exemplo_buck.ipes");
    await R(async () => { novoEstado(await api("editor/cmds", { cmds: [{ op: "DELETE", args: ["GE.1"] }, { op: "DELETE", args: ["CONST.1"] }, { op: "SETP", args: ["SIGNAL.1", "type", 404] }, { op: "OUTNODE", args: ["SIGNAL.1", 0, "g"] }], descr: "teste" })); }); await pg.waitForTimeout(900); await calma();
    t = await cria(); const g = await R(() => ({ sig: dados.folhas["0"].elementos.filter((x) => x.tipo === "SIGNAL").length, cte: dados.folhas["0"].elementos.filter((x) => x.tipo === "CONST").map((x) => `${x.nome} ${x.saidas[0]}`).join(), at: ctl.dados.controle.atuacoes.join(), destino: (ctl.dados.atuadores.find((x) => x.nome === "g") || { destinos: [] }).destinos.map((x) => x.nome).join(), erros: ctl.dados.erros.length, arqs: Object.keys(ctl.dados.controle.arquivos).sort().join() }));
    ok(/SIGNAL\.1/.test(t) && !g.sig && g.cte === "CONST.1 g" && g.at === "g" && g.destino === "S.1" && !g.erros && g.arqs === "compensador.py,pwm.py", `o SIGNAL.1 virou ${g.cte}, que aciona ${g.destino}, com o PWM no código (${g.arqs})`);
    const finos = await R(() => { const g = { ...sim.par }, p = (dt, tfim, tam) => { Object.assign(sim.par, { dt, tfim }); return projeto.passoFino(tam); }; const q = [p("1e-6", "0.02", 1e-4), p("1e-6", "0.005", 1e-4), p("1e-8", "0.02", 1e-4), p("1e-8", "0.001", 1e3)]; Object.assign(sim.par, g); return q; });
    ok(finos[0] === 2e-8 && finos[1] === 1e-8 && finos[2] === null && finos[3] === null, `o passo da comparação: o menor que cabe em 1 milhão de passos, mesmo quando nem ele chega à finura pedida (${finos.join(", ")})`);
    s = await simula(); ok(s.rel != null && s.rel < 0.06, `com o PWM no código: ${s.frase}`);

    // 4. guardado com o circuito, a planta digitada, o erro e o inglês
    await pg.click('#pj-fonte [data-v="digitada"]'); await pg.fill("#pj-num", "100"); await pg.keyboard.press("Tab"); await pg.fill("#pj-den", "1 + 0.02 s"); await pg.keyboard.press("Tab"); await pg.click('#pj-modo [data-v="projeto"]'); await pg.click('#pj-tipo [data-v="pi"]'); await pg.fill("#pj-pm", "60"); await pg.keyboard.press("Enter"); await pg.fill("#pj-fc", "200"); await pg.keyboard.press("Enter"); await pg.waitForTimeout(1500); await calma();
    await entra(null); r = await R(() => ({ f: projeto.estado.est.fonte, num: $("pj-num").value, fc: projeto.estado.r.margens && projeto.estado.r.margens.fc, tipo: projeto.estado.r.tipo, erro: projeto.estado.r.erro }));
    ok(r.f === "digitada" && r.num === "100" && r.tipo === "pi" && Math.abs(r.fc - 200) < 0.1, `recarregada, a tela volta com a planta digitada e o PI em ${Math.round(r.fc)} Hz ${r.erro || ""}`);
    const digita = async (n, d) => { await pg.fill("#pj-num", n); await pg.keyboard.press("Tab"); await pg.fill("#pj-den", d); await pg.keyboard.press("Tab"); await pg.waitForTimeout(400); await calma(); };
    await digita("5.842 - 3.86e-5 s + 1.16e-8 s^2 - 9.9e-14 s^3", "1 + 6.21e-4 s + 7.56e-9 s^2 + 1.2e-12 s^3"); const eq = await R(() => { const e = $("pj-gs"); return { cabe: e.scrollWidth <= e.clientWidth, px: parseFloat(getComputedStyle(e).fontSize) }; });
    await digita("100", "1 + 0.02 s"); const eq1 = await R(() => parseFloat(getComputedStyle($("pj-gs")).fontSize)); ok(eq.cabe && eq.px >= 8 && eq.px < eq1, `uma planta de 3ª ordem cabe na largura do cartão (letra de ${eq.px} px; a curta volta a ${eq1} px)`);
    await pg.fill("#pj-den", "1 + x"); await pg.keyboard.press("Tab"); await pg.waitForTimeout(200); await calma(); r = await R(() => ({ e: $("pj-erro").textContent, h: $("pj-erro").hidden })); ok(!r.h && r.e.length > 10 && !/maisim_control|Traceback/.test(r.e), `um denominador que não dá: "${r.e}"`);
    await pg.click('#pj-fonte [data-v="circuito"]'); await pg.waitForTimeout(200); await calma(); await R(() => maisimI18n.muda("en")); await pg.waitForTimeout(500); await calma();
    const en = await R(() => ({ t: $("ctl-projeto").innerText, pt: (($("ctl-projeto").innerText + [...document.querySelectorAll("#ctl-projeto [title]")].map((x) => x.title).join(" ")).match(/\b(margem|malha|planta|ganho|cruzamento|saída|painel|simular|degrau|razão)\b/gi) || []) }));
    ok(/Phase margin/.test(en.t) && /Root locus/.test(en.t) && !en.pt.length && await R(() => /[⤢⤡]/.test($("pj-larga").textContent)), `em inglês, sem português à vista ${en.pt.join(", ")}`);
    await R(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);
    await pg.click("#pj-fecha"); r = await R(() => ({ h: $("ctl-projeto").hidden, ed: $("ctl-editor").style.display })); ok(r.h && r.ed !== "none", "o ✕ volta ao código");
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message.split("\n").slice(0, 3).join(" ")); }
  if (b) await b.close();
  process.exit(falhas ? 1 : 0);
})();
