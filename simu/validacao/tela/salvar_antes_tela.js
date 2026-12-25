// o ▶ com mudanças não salvas pergunta se quer salvar antes (Marcelo, 16/12; instância de teste 7200 → 7201): Salvar e
// rodar, Rodar sem salvar ou Cancelar; "Não perguntar de novo" fica no navegador e volta no ⚙. Sem mudanças, nada pergunta
const { chromium } = require("playwright");
const { ate } = require("./_edicao");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const S = PAGINA_URL + "/maisim/simu/", EX = "exemplos/exemplo_555_astavel.ipes", NOME = "salvar_antes_tela";
(async () => {
  let b, pg, arq = null, diag = async () => {};   // diag: o estado da página quando um passo falha (abaixo)
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 950 } });
    // a pergunta ligada (o _lingua.js a desliga nos outros testes); só na 1ª carga, para a escolha feita aqui valer depois
    await ctx.addInitScript(() => { try { if (!sessionStorage.getItem("t-sa")) { localStorage.setItem("maisim-simu-salvar-antes", "1"); localStorage.setItem("maisim-simu-travado", "0"); sessionStorage.setItem("t-sa", "1"); } } catch (e) { /* ok */ } });
    pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    // a página termina de abrir o circuito dela antes de o teste abrir o seu: num navegador limpo ela abre sozinha o
    // exemplo_controle_pwm, e isso podia cair entre o abrir e o salvar daqui (o arquivo ficava com outro circuito, sem o 555)
    await pg.goto(S);
    await ate(pg, () => typeof ed !== "undefined" && ed.ligado && dados && dados.editor, { oque: "a edição" });
    // uma cópia do exemplo nos circuitos (o Salvar grava no lugar, sem pedir nome), aberta na edição
    arq = await pg.evaluate(async ([ex, nome]) => { maisimI18n.lingua() !== "pt" && maisimI18n.muda("pt");
      await api("editor/abrir", { arq: ex, modo: "descartar" }); return (await api("editor/salvar", { nome, sobrescrever: true })).salvo; }, [EX, NOME]);
    await pg.goto(S + "?modelo=" + encodeURIComponent(arq));
    await pg.waitForFunction(() => typeof ed !== "undefined" && ed.ligado && dados && dados.editor, null, { timeout: 60000 });
    await pg.evaluate((n) => { Object.assign(sim.par, { dt: "1e-6", tfim: "2e-4", nome: n, amostras: "200", amostra: "1e-6" }); }, NOME);
    const rodada = () => pg.evaluate(() => api("editor/rodada"));
    const terminou = async (antes) => { for (let i = 0; i < 120; i++) { const r = await rodada();
      if (r.arquivo && r.arquivo !== antes && !["preparando", "rodando", "pausada"].includes(r.estado)) {
        // e a página também viu o fim (ela acompanha a rodada a cada pouco: antes disso, o ⚙ abre só para ver e o ▶ fica travado)
        await pg.waitForFunction(() => !simulando() && !sim.iniciando, null, { timeout: 30000 }).catch(() => {}); return r; }
      await pg.waitForTimeout(500); } return null; };
    const temModal = async () => { await pg.waitForTimeout(800); return pg.evaluate(() => { const m = document.querySelector(".modal"); return m && {
      titulo: m.querySelector("h3").textContent, ok: m.querySelector(".m-ok").textContent, extra: [...m.querySelectorAll(".m-extra")].map((x) => x.textContent),
      cancela: (m.querySelector(".m-cancela") || {}).textContent, chk: (m.querySelector(".m-sa-nao") || {}).textContent }; }); };
    const suja = () => pg.evaluate(async () => { novoEstado(await api("editor/ci", { acao: "inserir", id: "555", x: 70 + Math.floor(Math.random() * 20), y: 70, folha: "0", descr: "teste" })); return ed.sujo; });
    // quando um passo falha: o que a página e o servidor tinham (no CI, uma vez, o ▶ ficou travado depois do "Rodar sem salvar")
    diag = async (passo) => { try { console.log("DIAG", passo, JSON.stringify(await pg.evaluate(async () => {
      const m = document.querySelector(".modal"), r = await api("editor/rodada").catch((e) => ({ erro: e.message }));
      return { sujo: ed.sujo, novo: !!ed.novo, ligado: ed.ligado, sim: sim.estado, iniciando: !!sim.iniciando, play: $("bt-play").disabled,
        msg: $("msg").textContent, modal: m && m.textContent.slice(0, 200), rodada: { estado: r.estado, nome: r.nome, erro: r.erro, arquivo: r.arquivo },
        elementos: dados && dados.folhas && dados.folhas["0"].elementos.filter((e) => e.ci === "555").length };
    }))); } catch (e) { console.log("DIAG", passo, "sem a página:", e.message); } };
    const okD = async (c, txt, passo) => { ok(c, txt); if (!c) await diag(passo); };
    const nCis = () => pg.evaluate(async (a) => (await api("circuito?arq=" + encodeURIComponent(a))).folhas["0"].elementos.filter((e) => e.ci === "555").length, arq);

    // 1. sem mudanças: o ▶ roda sem perguntar
    let antes = (await rodada()).arquivo;
    await pg.click("#bt-play"); let m = await temModal();
    ok(!m && await terminou(antes), "sem mudanças: o ▶ roda sem perguntar");
    // 2. com mudanças: a pergunta, com os três botões e o "não perguntar de novo"; Cancelar não roda
    ok(await suja(), "um 555 posto: o circuito fica com mudanças não salvas");
    antes = (await rodada()).arquivo;
    await pg.click("#bt-play"); m = await temModal();
    ok(m && m.titulo === "Salvar antes de rodar?" && m.ok === "Salvar e rodar" && m.extra.join() === "Rodar sem salvar" && m.cancela === "Cancelar" && /Não perguntar de novo/.test(m.chk || ""),
      `com mudanças, o ▶ pergunta: ${JSON.stringify(m)}`);
    await pg.click(".modal .m-cancela"); await pg.waitForTimeout(1500);
    ok((await rodada()).arquivo === antes && await pg.evaluate(() => ed.sujo), "Cancelar: a rodada não começa e as mudanças continuam");
    // 3. Rodar sem salvar: roda o circuito do editor, o arquivo fica como estava
    await pg.click("#bt-play"); await temModal(); await pg.click(".modal .m-extra");
    let r = await terminou(antes);
    await okD(r && r.estado === "fim" && await pg.evaluate(() => ed.sujo) && await nCis() === 1, `Rodar sem salvar: rodou (${r && r.estado}), ainda com mudanças, o arquivo com 1 555 (${await nCis()})`, "3");
    // 4. Salvar e rodar: grava (2 555 no arquivo) e roda
    antes = r && r.arquivo;
    await pg.click("#bt-play"); await temModal(); await pg.click(".modal .m-ok");
    r = await terminou(antes);
    await okD(r && r.estado === "fim" && !(await pg.evaluate(() => ed.sujo)) && await nCis() === 2, `Salvar e rodar: salvou (o arquivo com 2 555: ${await nCis()}) e rodou (${r && r.estado})`, "4");
    // 5. Não perguntar de novo + Rodar sem salvar: fica guardado; o próximo ▶ com mudanças roda direto
    await suja(); antes = r && r.arquivo;
    await pg.click("#bt-play"); await temModal(); await pg.check(".modal .m-sa-chk"); await pg.click(".modal .m-extra");
    r = await terminou(antes);
    ok(r && await pg.evaluate(() => localStorage.getItem("maisim-simu-salvar-antes")) === "0", "Não perguntar de novo: guardado neste navegador");
    antes = r && r.arquivo;
    await pg.click("#bt-play"); m = await temModal();
    ok(!m && await terminou(antes) && await pg.evaluate(() => ed.sujo), "depois disso, com mudanças, o ▶ roda sem perguntar");
    // 6. o ⚙ mostra a escolha e a volta para "Pergunta se quer salvar"
    await pg.click("#bt-param"); await pg.waitForSelector(".modal select.m-salvar-antes");
    const sel = await pg.evaluate(() => { const s = document.querySelector(".modal select.m-salvar-antes"); return { v: s.value, opcoes: [...s.options].map((o) => o.textContent) }; });
    ok(sel.v === "0" && sel.opcoes.join("|") === "Pergunta se quer salvar|Roda sem perguntar", `o ⚙: ${JSON.stringify(sel)}`);
    await pg.selectOption(".modal select.m-salvar-antes", "1"); await pg.click(".modal .m-ok"); await pg.waitForTimeout(500);
    ok(await pg.evaluate(() => localStorage.getItem("maisim-simu-salvar-antes")) === "1", "o ⚙ volta a perguntar");
    // 7. em inglês
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(800);
    antes = (await rodada()).arquivo;
    await pg.click("#bt-play"); m = await temModal();
    ok(m && m.titulo === "Save before running?" && m.ok === "Save and run" && m.extra.join() === "Run without saving" && /Don't ask again/.test(m.chk || ""), `inglês: ${JSON.stringify(m)}`);
    await pg.click(".modal .m-cancela"); await pg.waitForTimeout(800);
    await pg.click("#bt-param"); await pg.waitForSelector(".modal select.m-salvar-antes");
    const selEn = await pg.evaluate(() => [...document.querySelector(".modal select.m-salvar-antes").options].map((o) => o.textContent).join("|"));
    ok(selEn === "Asks whether to save|Runs without asking", `inglês, o ⚙: ${selEn}`);
    await pg.click(".modal .m-cancela");
    await pg.evaluate(() => maisimI18n.muda("pt"));
    // 8. o Gecko não reabriu o circuito no fim da rodada (nao_reabriu, do servidor): em vermelho no topo, no lugar do "terminou", e
    // uma vez só no histórico
    const aviso = "TESTE: a cópia inteira está em /tmp/x.ipes", linha = await pg.evaluate(async (t) => { const r = await api("editor/rodada");
      acompanha({ ...r, inicio: "teste", avisos: [t], nao_reabriu: t }); return { t: $("msg").textContent, c: $("msg").className, n: historico.filter((h) => h.t === t).length, fim: r.estado }; }, aviso);
    ok(linha.fim === "fim" && linha.t === aviso && linha.c === "erro" && linha.n === 1, `o circuito que não reabriu: ${JSON.stringify(linha)}`);
    ok(!erros.length, `sem erros de JS nem diálogos ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); if (pg) try { await diag("caiu"); } catch (e2) { /* ok */ } }
  try { if (pg && arq) await pg.evaluate(async (a) => { await api("editor/fechar", { modo: "descartar" }); await api("editor/apagar_arquivo", { arq: a, de_vez: true }); }, arq); } catch (e) { /* ok */ }
  if (b) await b.close();
  console.log(falhas ? `${falhas} falha(s)` : "OK: tudo certo");
  process.exit(falhas ? 1 : 0);
})();
