// instância de teste: o potenciômetro pela página (a F3 dos controles ao vivo). O CI POT nas propriedades: o R e a
// posição do cursor lidos do servidor e mudados pelos campos (com prefixo: 2k); na tabela "Ao vivo" do painel Controle, o
// + cria um botão no potenciômetro (0 a 100 %, de 0,5 em 0,5); com a rodada andando, o cartão gira o cursor (o servidor
// recebe a posição no degrau); no fim o cursor volta; em inglês, os campos das propriedades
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
    // o circuito: 10 V no A, o B no terra, um voltímetro e 1 MΩ no W; o potenciômetro POT1 selecionado
    await pg.evaluate(async () => {
      await api("editor/novo", { descartar: true }); const c = (op, args) => api("editor/cmd", { op, args });
      await api("editor/ci", { acao: "inserir", id: "POT", x: 20, y: 10, folha: "0" });
      for (const [k, r] of [[0, "a"], [1, "w"], [2, "gnd"]]) await c("INNODE", ["POT1", k, r]);
      await c("CREATE", ["U.1", 4, 30, "U"]); await c("SETP", ["U.1", "type", 401]); await c("SETP", ["U.1", "uDC", 10]);
      await c("INNODE", ["U.1", 0, "a"]); await c("OUTNODE", ["U.1", 0, "gnd"]);
      await c("CREATE", ["R.1", 12, 30, "R"]); await c("SETP", ["R.1", "R", 1e6]); await c("INNODE", ["R.1", 0, "w"]); await c("OUTNODE", ["R.1", 0, "gnd"]);   // a ponta de prova (o Gecko não mede um nó só de pinos de CI)
      await c("CREATE", ["VOLT.1", 30, 40, "VOLT"]); await c("OUTNODE", ["VOLT.1", 0, "v_w"]);
      await api("editor/mede", { nome: "VOLT.1", tipo: "V", no1: "w", no2: "gnd" });
      const cfg = (await api("editor/controle")).controle;
      await api("editor/controle", { controle: { ...cfg, ativo: false, atuacoes: [], acionamentos: [], vivos: [] } });
      novoEstado(await api("editor/estado")); ajusta();
      Object.assign(sim.par, { dt: "1e-05", tfim: "0.2", nome: "pot_tela", amostras: "1000", amostra: "0.0002", velocidade: "0.1" });
      seleciona(dados.folhas["0"].elementos.find((e) => e.nome === "POT1"));
    });
    // 1. as propriedades: o R e a posição de agora; mudar a posição e o R (com prefixo)
    await pg.waitForFunction(() => { const i = document.querySelector("#p-pot-r"); return i && !i.disabled; }, null, { timeout: 15000 });
    const props = await pg.evaluate(() => ({ r: $("p-pot-r").value, pos: $("p-pot-pos").value, h: [...$("props").querySelectorAll("h4")].map((h) => h.textContent) }));
    ok(props.r === "10000" && props.pos === "50" && props.h.includes("Potenciômetro"), `as propriedades do POT1: ${JSON.stringify(props)}`);
    await pg.fill("#p-pot-pos", "30"); await pg.press("#p-pot-pos", "Enter"); await pg.waitForTimeout(1200);
    await pg.waitForFunction(() => { const i = document.querySelector("#p-pot-r"); return i && !i.disabled; }, null, { timeout: 15000 });
    await pg.fill("#p-pot-r", "2k"); await pg.press("#p-pot-r", "Enter"); await pg.waitForTimeout(1200);
    let srv = await pg.evaluate(() => api("editor/pot?nome=POT1&folha=0"));
    ok(srv.R === 2000 && srv.pos === 30, `a posição (30) e o R (2k) chegam ao servidor: ${JSON.stringify(srv)}`);
    await pg.waitForFunction(() => { const i = document.querySelector("#p-pot-r"); return i && !i.disabled; }, null, { timeout: 15000 });
    await pg.fill("#p-pot-pos", "abc"); await pg.press("#p-pot-pos", "Enter"); await pg.waitForTimeout(600);
    srv = await pg.evaluate(() => api("editor/pot?nome=POT1&folha=0"));
    const nota = await pg.evaluate(() => { const i = $("p-pot-pos"); return i && i.classList.contains("invalido"); });
    ok(srv.pos === 30 && nota, `um texto que não é número não vai (o campo marca o erro): ${JSON.stringify(srv)}`);
    // 2. a tabela Ao vivo: sem CONST no circuito, o + cria o botão no potenciômetro
    await pg.evaluate(async () => { await recarregaControle(); mostraDoca("controle"); });
    await pg.waitForFunction(() => ctl.carregado && ctl.dados, null, { timeout: 30000 });
    await pg.evaluate(() => mostraTabela("vivo")); await pg.waitForTimeout(300);
    await pg.click("#ctl-vivo-novo"); await pg.waitForTimeout(1200);
    srv = await pg.evaluate(async () => (await api("editor/controle")).controle.vivos);
    const linha = await pg.evaluate(() => { const r = document.querySelector("#ctl-vivo .ctl-vivo"); return r && { alvo: r.querySelector('[data-k="alvo"]').selectedOptions[0].textContent, obs: r.querySelector(".dest").textContent }; });
    ok(srv.length === 1 && srv[0].alvo === "POT1" && srv[0].max === 100 && srv[0].passo === 0.5 && srv[0].unidade === "%" && linha && /potenciômetro/.test(linha.alvo) && /cursor/.test(linha.obs),
      `+ controle ao vivo no potenciômetro: ${JSON.stringify(srv)} ${JSON.stringify(linha)}`);
    // 3. ▶: o cartão gira o cursor; o servidor recebe a posição no degrau; no fim, o cursor volta aos 30 %
    await pg.click("#bt-play");
    await pg.waitForFunction(() => !$("vivos").hidden && document.querySelector('#vivos .vv[data-alvo="POT1"] input[type=range]'), null, { timeout: 30000 });
    const ini = await pg.evaluate(() => $("vivos").querySelector('.vv[data-alvo="POT1"] input').value);
    await pg.waitForTimeout(400);
    await pg.evaluate(() => { const r = $("vivos").querySelector('.vv[data-alvo="POT1"] input[type=range]'); r.value = "72.3"; r.dispatchEvent(new Event("input", { bubbles: true })); });
    await pg.waitForTimeout(700);
    const cartao = await pg.evaluate(() => ({ val: $("vivos").querySelector('.vv[data-alvo="POT1"] input').value, out: $("vivos").querySelector('.vv[data-alvo="POT1"] output').textContent }));
    const srvU = await pg.evaluate(async () => ((await api("editor/rodada")).vivos || []).find((v) => v.alvo === "POT1"));
    ok(ini === "30" && cartao.val === "72.5" && cartao.out === "1.45 kΩ · 72.5 %" && srvU && srvU.valor === 72.5,
      `o cartão começa em 30 % e gira o cursor (72,3 → ${cartao.val}, "${cartao.out}"); o servidor: ${srvU && srvU.valor}`);
    await pg.screenshot({ path: "potenciometro_cartao.png" });
    await pg.waitForFunction(() => sim.estado === "fim" || sim.estado === "erro", null, { timeout: 90000 });
    const j = await pg.evaluate(() => api("editor/rodada"));
    srv = await pg.evaluate(() => api("editor/pot?nome=POT1&folha=0"));
    ok(j.estado === "fim" && j.vivos_n === 1 && srv.pos === 30, `a rodada até o fim com 1 movimento, e o cursor de volta aos 30 %: ${j.estado} ${j.erro || ""} · ${j.vivos_n} · ${JSON.stringify(srv)}`);
    // 4. em inglês: os campos das propriedades
    await pg.evaluate(() => { $("vivos").hidden = true; maisimI18n.muda("en"); seleciona(dados.folhas["0"].elementos.find((e) => e.nome === "POT1")); });
    await pg.waitForFunction(() => { const i = document.querySelector("#p-pot-r"); return i && !i.disabled; }, null, { timeout: 15000 });
    const en = await pg.evaluate(() => [...$("props").querySelectorAll("label span")].map((s) => s.textContent).filter((t) => /R|Wiper/.test(t)));
    ok(en.includes("Total R [Ω]") && en.includes("Wiper position [%]"), `em inglês: ${JSON.stringify(en)}`);
    await pg.evaluate(() => maisimI18n.muda("pt"));
    await pg.evaluate(async () => { const cfg = (await api("editor/controle")).controle; await api("editor/controle", { controle: { ...cfg, vivos: [] } }); sim.par.velocidade = ""; });
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); }
  await b.close();
  console.log(falhas ? `${falhas} falha(s)` : "tudo certo");
  process.exit(falhas ? 1 : 0);
})();
