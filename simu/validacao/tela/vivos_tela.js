// instância de teste (7201): os controles ao vivo pela página (pedido de Marcelo em 19/12/2026, o V11 do TCA785 num
// potenciômetro). A tabela "Ao vivo" do painel Controle cria um controle num CONST e muda o tipo; o ⚙ guarda o limite de
// velocidade; com a rodada andando, o cartão embaixo do desenho mostra a chave e a velocidade; clicar liga e desliga o CONST
// (o servidor anota os dois movimentos); no fim, o cartão oferece "↻ repetir os movimentos", que roda de novo igual; em inglês
const { chromium } = require("playwright");
const { entraNaEdicao, caminho } = require("./_edicao");
const { PASTA_SALVOS, SIMU_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  const b = await chromium.launch();
  try {
    const pg = await (await b.newContext({ viewport: { width: 1600, height: 950 } })).newPage(); await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); localStorage.setItem("maisim-simu-salvar-antes", "0"); } catch (e) { /* ok */ } });
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await pg.goto(SIMU_URL + "/maisim/simu/?modelo=" + encodeURIComponent(caminho(PASTA_SALVOS + "/exemplo_cascata_hb.ipes")));
    await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
    await entraNaEdicao(pg, { ok: ".modal .m-ok" });
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);
    // o circuito: CONST.1 (u) → INT.1 (y), sem controle em Python
    await pg.evaluate(async () => {
      await api("editor/novo", { descartar: true }); const c = (op, args) => api("editor/cmd", { op, args });
      for (const a of [["CONST.1", 10, 10, "CONST"], ["INT.1", 20, 10, "INT"], ["CONST.2", 10, 20, "CONST"]]) await c("CREATE", a);
      await c("OUTNODE", ["CONST.2", 0, "k"]); await c("SETP", ["CONST.2", "const", 2]);
      await c("OUTNODE", ["CONST.1", 0, "u"]); await c("INNODE", ["INT.1", 0, "u"]); await c("OUTNODE", ["INT.1", 0, "y"]);
      await c("SETP", ["CONST.1", "const", 0]); await c("SETP", ["INT.1", "a1", 1]);
      const cfg = (await api("editor/controle")).controle;
      await api("editor/controle", { controle: { ...cfg, ativo: false, atuacoes: [], acionamentos: [], vivos: [] } });
      novoEstado(await api("editor/estado")); ajusta();
      Object.assign(sim.par, { dt: "1e-05", tfim: "0.3", nome: "vivos_tela", amostras: "1500", amostra: "0.0002", velocidade: "" });
      await recarregaControle(); mostraDoca("controle");
    });
    await pg.waitForFunction(() => ctl.carregado && ctl.dados, null, { timeout: 30000 });
    // 1. a tabela "Ao vivo": + controle ao vivo cria um botão no CONST; mudar o tipo para chave guarda no servidor
    await pg.evaluate(() => mostraTabela("vivo")); await pg.waitForTimeout(300);
    const vazia = await pg.evaluate(() => ({ vis: !$("ctl-tabela").hidden && !document.querySelector('#ctl-tabela table[data-t="vivo"]').hidden, bt: $("ctl-vivo-novo").style.display !== "none",
      indice: (document.querySelector('#ctl-var-lista [data-tabela="vivo"]') || {}).textContent || "" }));
    ok(vazia.vis && vazia.bt && /Ao vivo/.test(vazia.indice), `a tabela Ao vivo à vista, com o + e no índice: "${vazia.indice}"`);
    await pg.click("#ctl-vivo-novo"); await pg.waitForTimeout(1200);
    let srv = await pg.evaluate(async () => (await api("editor/controle")).controle.vivos);
    ok(srv.length === 1 && srv[0].alvo === "u" && srv[0].tipo === "botao" && srv[0].max === 1, `+ controle ao vivo: ${JSON.stringify(srv)}`);
    await pg.selectOption('#ctl-vivo .ctl-vivo [data-k="tipo"]', "chave"); await pg.waitForTimeout(1500);
    srv = await pg.evaluate(async () => (await api("editor/controle")).controle.vivos);
    const extra = await pg.evaluate(() => document.querySelector('#ctl-vivo .ctl-vivo [data-k="extra"]').disabled);
    ok(srv.length === 1 && srv[0].tipo === "chave" && !("passo" in srv[0]) && extra, `o tipo vira chave (o campo do passo desliga): ${JSON.stringify(srv)}`);
    await pg.evaluate(async () => { const cfg = (await api("editor/controle")).controle;   // e um botão (o deslizante) no k
      await api("editor/controle", { controle: { ...cfg, vivos: [...cfg.vivos, { alvo: "k", tipo: "botao", min: 0, max: 10, passo: 0.5, unidade: "V" }] } }); await recarregaControle(); });
    // 2. o ⚙: o limite de velocidade (10m = 10 ms por segundo; vazio, sem limite)
    const dlg = pg.evaluate(() => parametrosSim()); await pg.waitForSelector('.modal input[name="velocidade"]');
    const ph = await pg.getAttribute('.modal input[name="velocidade"]', "placeholder");
    await pg.fill('.modal input[name="velocidade"]', "0,1"); await pg.click(".modal .m-ok"); await dlg;
    const vel = await pg.evaluate(() => sim.par.velocidade);
    ok(ph === "sem limite" && Number(vel) === 0.1, `o ⚙ guarda o limite de velocidade: "${vel}" (o campo vazio diz "${ph}")`);
    // 3. ▶: o cartão com a chave e a velocidade; dois cliques (liga, desliga)
    await pg.click("#bt-play");
    await pg.waitForFunction(() => !$("vivos").hidden && document.querySelector("#vivos .vv-chave"), null, { timeout: 30000 });
    const cartao = await pg.evaluate(() => ({ titulo: $("vivos").querySelector(".vv-cab b").textContent, chave: $("vivos").querySelector(".vv-chave").textContent,
      vel: $("vivos").querySelector(".vv-vel").selectedOptions[0].textContent }));
    ok(cartao.titulo === "Controles ao vivo" && cartao.chave === "desligada" && /100 ms por segundo/.test(cartao.vel), `o cartão: ${JSON.stringify(cartao)}`);
    await pg.waitForTimeout(500); await pg.click("#vivos .vv-chave"); await pg.waitForTimeout(800);
    await pg.evaluate(() => { const r = $("vivos").querySelector('.vv[data-alvo="k"] input[type=range]');   // um arraste: vários valores seguidos
      for (const x of ["3", "5.5", "7.3"]) { r.value = x; r.dispatchEvent(new Event("input", { bubbles: true })); } });
    await pg.waitForTimeout(700);
    const bt = await pg.evaluate(() => ({ out: $("vivos").querySelector('.vv[data-alvo="k"] output').textContent, val: $("vivos").querySelector('.vv[data-alvo="k"] input').value }));
    const srvK = await pg.evaluate(async () => ((await api("editor/rodada")).vivos || []).find((v) => v.alvo === "k"));
    ok(bt.val === "7.5" && /7[.,]5 V/.test(bt.out) && srvK && srvK.valor === 7.5, `o botão de 0 a 10 V em passos de 0,5: 7,3 → ${bt.val} (${bt.out}); o servidor: ${srvK && srvK.valor}`);
    await pg.screenshot({ path: "vivos_cartao.png" }); await pg.click("#vivos .vv-chave");
    const depois = await pg.evaluate(() => $("vivos").querySelector(".vv-chave").textContent);
    await pg.waitForFunction(() => sim.estado === "fim" || sim.estado === "erro", null, { timeout: 60000 });
    let j = await pg.evaluate(() => api("editor/rodada"));
    ok(j.estado === "fim" && j.vivos_n === 4 && j.segundos > 2, `a rodada com limite (${j.segundos} s de relógio para 0,3 s) e os 4 movimentos (a chave duas vezes; o arraste do botão manda o 1º valor e o último, o 5,5 do meio fica junto): ${j.estado} ${j.erro || ""} · ${j.vivos_n}`);
    ok(depois === "desligada", `a chave volta a desligada no segundo clique: ${depois}`);
    // 4. no fim: o cartão oferece repetir; repetir roda de novo com os mesmos movimentos
    await pg.waitForFunction(() => document.querySelector("#vivos .vv-repetir"), null, { timeout: 10000 });
    const fim = await pg.evaluate(() => $("vivos").innerText.replace(/\s+/g, " "));
    ok(/4 movimentos nesta rodada/.test(fim) && /repetir os movimentos/.test(fim), `o cartão no fim: "${fim}"`);
    const arq1 = j.arquivo;
    await pg.evaluate(() => { sim.par.velocidade = ""; });   // a repetição sem limite (o mesmo resultado, mais depressa)
    await pg.click("#vivos .vv-repetir");
    await pg.waitForFunction((a) => sim.ultimaRodada && sim.ultimaRodada.arquivo !== a && (sim.estado === "fim" || sim.estado === "erro"), arq1, { timeout: 60000 });
    j = await pg.evaluate(() => api("editor/rodada"));
    ok(j.estado === "fim" && j.vivos_n === 4 && j.arquivo !== arq1, `↻ repetir: uma rodada nova com os mesmos 4 movimentos (${j.estado} ${j.erro || ""} · ${j.vivos_n})`);
    // 5. ✕ fecha o cartão do fim; em inglês, a tabela e o título
    await pg.click("#vivos .vv-fecha"); await pg.waitForTimeout(200);
    ok(await pg.evaluate(() => $("vivos").hidden), "✕ fecha o cartão do fim");
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(800);
    const en = await pg.evaluate(() => ({ indice: (document.querySelector('#ctl-var-lista [data-tabela="vivo"]') || {}).textContent || "",
      tipo: document.querySelector('#ctl-vivo .ctl-vivo [data-k="tipo"]').selectedOptions[0].textContent, bt: $("ctl-vivo-novo").textContent }));
    ok(/Live/.test(en.indice) && /switch/.test(en.tipo) && en.bt === "+ live control", `em inglês: ${JSON.stringify(en)}`);
    await pg.evaluate(() => maisimI18n.muda("pt"));
    await pg.evaluate(async () => { const cfg = (await api("editor/controle")).controle; await api("editor/controle", { controle: { ...cfg, vivos: [] } }); sim.par.velocidade = ""; });
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); }
  await b.close();
  console.log(falhas ? `${falhas} falha(s)` : "tudo certo");
  process.exit(falhas ? 1 : 0);
})();
