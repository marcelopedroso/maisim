// os CIs do MaiSim na página (instância de teste 7200 → 7201): a aba "CI" da paleta com o 555 (o ícone de chip e o nome do
// que ele é); pôr o 555 pela paleta (clique no item, clique na folha) → U1 com o número da peça no bloco e os números dos 8
// pinos (1 a 8, como no chip) ao lado dos bornes; clicar no U1 → a gaveta com o tipo "CI 555", a folha de dados (o resumo,
// a tabela dos pinos, as seções) que abre e fica aberta, e o botão do exemplo, que abre o exemplo do astável. Os textos
// no idioma do teste (MAISIM_TESTE_LINGUA). Fotos: ci_folha.png (a folha com o U1 e a gaveta) e ci_exemplo.png.
const { chromium } = require("playwright");
const path = require("path");
const { entraNaEdicao, ate } = require("./_edicao");
const { PAGINA_URL, PASTA_DADOS } = require("./_servidor.js");
const B = PAGINA_URL + "/maisim/simu/";
const FOTOS = path.join(process.env.MAISIM_DADOS || PASTA_DADOS, "bateria");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const EN = process.env.MAISIM_TESTE_LINGUA === "en";
(async () => {
  let b;
  try {
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1500, height: 900 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const api = (rota, corpo) => pg.evaluate(([r, c]) => fetch(r, c ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(c) } : {}).then((x) => x.json()), [rota, corpo]);
    await pg.goto(B); await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
    await entraNaEdicao(pg, { ok: ".modal .m-extra, .modal .m-ok" });
    const nv = await api("editor/novo", { modo: "descartar" });
    await pg.evaluate((j) => { ed.novo = "ci_tela"; dados = Object.assign(j, { arq: "ci_tela" }); folhaAtual = "0"; seleciona(null); novoEstado(j); }, nv);
    const tela = (x, y) => pg.evaluate(([gx, gy]) => { const s = $("svg"), m = s.getScreenCTM(), pt = s.createSVGPoint();
      pt.x = gx * G; pt.y = gy * G; const q = pt.matrixTransform(m); return [q.x, q.y]; }, [x, y]);

    // 1. a aba CI: o 555 com o ícone de chip e o nome do que ele é
    await ate(pg, () => (ed.cis || []).length > 0, { oque: "os CIs" });
    const aba = await pg.$eval('#abas button[data-aba="CI"]', (x) => x.textContent).catch(() => "");
    await pg.click('#abas button[data-aba="CI"]'); await pg.waitForTimeout(150);
    const item = await pg.$eval('#itens .item[data-id="CI:555"]', (d) => ({ txt: d.textContent, svg: !!d.querySelector("svg"), lib: d.classList.contains("lib") })).catch(() => null);
    ok(aba === (EN ? "IC" : "CI") && item && item.svg && item.txt.includes("555") && item.txt.includes(EN ? "Timer" : "Temporizador"),
      `a aba "${aba}" com o 555 (ícone e "${item && item.txt.trim()}")`);

    // 2. pôr pela paleta: U1, com "555" no bloco e os números 1 a 8 junto dos pinos
    await pg.click('#itens .item[data-id="CI:555"]');
    const p = await tela(20, 10); await pg.mouse.click(p[0], p[1]);
    await ate(pg, () => dados.folhas["0"].elementos.some((e) => e.ci === "555"), { oque: "o 555 na folha" });
    await pg.waitForTimeout(500);
    const bloco = await pg.evaluate(() => {
      const e = dados.folhas["0"].elementos.find((x) => x.ci === "555");
      const nums = [...document.querySelectorAll("text.pino-ci")].map((t) => +t.textContent).sort((a, b) => a - b);
      const txts = [...document.querySelectorAll("svg text")].map((t) => t.textContent);
      return { nome: e.nome, nums, tem555: txts.includes("555"), temU1: txts.includes(e.nome) };
    });
    ok(bloco.nome === "U1" && bloco.tem555 && bloco.temU1 && JSON.stringify(bloco.nums) === "[1,2,3,4,5,6,7,8]",
      `posto pela paleta: ${bloco.nome}, "555" no bloco, o nome à vista e os pinos ${JSON.stringify(bloco.nums)}`);

    // 3. a gaveta: o tipo, a folha de dados (abre e fica aberta) e o exemplo
    const c = await tela(24, 12); await pg.mouse.click(c[0], c[1]); await pg.waitForTimeout(400);   // um clique no meio do bloco
    await pg.waitForSelector("#p-folha-ci", { timeout: 10000 });
    const g0 = await pg.evaluate(() => ({ txt: $("props").textContent, aberta: $("p-folha-ci").open }));
    await pg.click("#p-folha-ci summary"); await pg.waitForTimeout(300);
    const g1 = await pg.evaluate(() => {
      const d = $("p-folha-ci"), linhas = [...d.querySelectorAll("table.pinos-ci tbody tr")].map((tr) => tr.cells[0].textContent);
      return { aberta: d.open, linhas, h5: [...d.querySelectorAll("h5")].map((h) => h.textContent), exemplo: !!$("p-ci-exemplo") };
    });
    ok(g0.txt.includes(EN ? "555 IC" : "CI 555") && !g0.aberta && g1.aberta && JSON.stringify(g1.linhas) === '["1","2","3","4","5","6","7","8"]' && g1.h5.length >= 5 && g1.exemplo,
      `a gaveta: o tipo, a folha de dados fechada e depois aberta, os pinos ${JSON.stringify(g1.linhas)} na tabela, ${g1.h5.length} seções (${g1.h5.join(" | ")}) e o botão do exemplo`);
    await pg.screenshot({ path: path.join(FOTOS, "ci_folha.png") });
    // fica aberta: tirar a seleção e escolher de novo
    await pg.evaluate(() => { seleciona(null); seleciona(dados.folhas["0"].elementos.find((x) => x.ci === "555")); }); await pg.waitForTimeout(300);
    ok(await pg.evaluate(() => $("p-folha-ci") && $("p-folha-ci").open), "a folha de dados continua aberta ao escolher o CI de novo");

    // 3b. caixa-preta: o duplo clique no CI não abre a folha de dentro (nem pelo abre(), nem com botão "Abrir"), a gaveta não
    // oferece salvar na biblioteca e a dica diz que ele é fechado e onde está o que ele faz
    await pg.mouse.dblclick(c[0], c[1]); await pg.waitForTimeout(400);
    const cx = await pg.evaluate(() => { const e = dados.folhas["0"].elementos.find((x) => x.ci === "555"); abre(e.uid);
      return { folha: folhaAtual, lib: !!$("p-lib"), abreSub: !!$("mv-abre-sub"), dica: maisimI18n.tem("simu.dica_ci_fechado") }; });
    await pg.mouse.move(c[0], c[1]); await pg.waitForTimeout(400);
    const dica = await pg.evaluate(() => $("dica").style.display !== "none" ? $("dica").textContent : "");
    ok(cx.folha === "0" && !cx.lib && !cx.abreSub && dica.includes(EN ? "Closed IC" : "CI fechado"),
      `caixa-preta: depois do duplo clique e do abre() a folha continua a principal (${cx.folha}), sem "salvar na biblioteca" (${cx.lib}) nem "Abrir" (${cx.abreSub}); a dica: "${dica.slice(0, 120)}"`);

    // 4. o exemplo: abre o exemplo do astável (com o U1, um 555)
    await pg.click("#p-ci-exemplo");
    const m = await pg.$(".modal .m-extra, .modal .m-ok"); if (m) await m.click();       // as mudanças não salvas: descartar
    await ate(pg, () => /exemplo_555_astavel/.test((dados && dados.arq) || ""), { oque: "o exemplo do 555" });
    const ex = await pg.evaluate(() => dados.folhas["0"].elementos.filter((e) => e.ci).map((e) => `${e.nome}:${e.ci}`));
    ok(JSON.stringify(ex) === '["U1:555"]', `o botão abre o exemplo do astável: ${JSON.stringify(ex)}`);
    await pg.waitForTimeout(500); await pg.screenshot({ path: path.join(FOTOS, "ci_exemplo.png") });
    // 5. o mesmo exemplo numa página nova, só para ver (o cadeado fechado, sem entrar na edição; Codex, #415): os números dos
    // pinos também (o catálogo dos CIs é lido ao abrir a página, não só ao ligar a edição)
    // (um navegador novo com o cadeado fechado guardado, como quem travou a edição: maisim-simu-travado)
    const cv = await b.newContext({ viewport: { width: 1500, height: 900 } });
    await cv.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); } catch (e) { /* ok */ } });
    const pv = await cv.newPage(); pv.on("pageerror", (e) => erros.push("só ver: " + e.message));
    await pv.goto(B + "?modelo=" + encodeURIComponent("exemplos/exemplo_555_astavel.ipes"));
    await pv.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"] && dados.folhas["0"].elementos.length > 0, null, { timeout: 30000 });
    const ver = await pv.waitForFunction(() => document.querySelectorAll("text.pino-ci").length >= 8, null, { timeout: 15000 }).then(() => true, () => false);
    const sv = await pv.evaluate(() => ({ ligado: !!ed.ligado, nums: [...document.querySelectorAll("text.pino-ci")].map((t) => +t.textContent).sort((a, b) => a - b),
      ci: dados.folhas["0"].elementos.filter((e) => e.ci).map((e) => e.ci) }));
    ok(ver && !sv.ligado && JSON.stringify(sv.nums) === "[1,2,3,4,5,6,7,8]",
      `só para ver (editor travado: ${!sv.ligado}), o ${sv.ci.join(", ")} com os números dos pinos ${JSON.stringify(sv.nums)}`);
    await pv.close();
    ok(!erros.length, `sem erro na página: ${erros.join(" | ") || "nenhum"}`);
  } catch (e) { ok(false, "erro: " + e.message); }
  finally { if (b) await b.close(); console.log(falhas ? `\n${falhas} FALHA(S)` : "\nOK: tudo certo"); process.exit(falhas ? 1 : 0); }
})();
