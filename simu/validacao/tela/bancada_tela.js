// instância de teste (7201): a bancada pela página (Marcelo, 19/12/2026: "deixar rodando… como um conversor ligado na
// bancada"). O ⚙ ganha "Fim da rodada": "No tempo final" (a de sempre) ou "Sem fim (bancada)"; com a bancada, ▶ roda até o
// ⏹, a barra não mostra % (o tempo que andou e a janela), o Parar grava a última janela e o Scope abre nela; o "Comparar
// Python × C" com a bancada escolhida roda as duas com fim (sem isso, a 1ª nunca acabava); a escolha fica guardada e volta ao
// "No tempo final"; em inglês
const { chromium } = require("playwright");
const { entraNaEdicao, caminho } = require("./_edicao");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  const b = await chromium.launch();
  try {
    const pg = await (await b.newContext({ viewport: { width: 1600, height: 950 } })).newPage(); await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); localStorage.setItem("maisim-simu-salvar-antes", "0"); } catch (e) { /* ok */ } });
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await pg.goto("http://localhost:7201/maisim/simu/?modelo=" + encodeURIComponent(caminho(require("os").homedir() + "/.cache/maisim_teste/circuitos/exemplo_cascata_hb.ipes")));
    await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
    await entraNaEdicao(pg, { ok: ".modal .m-ok" });
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);
    // o circuito: CONST.1 (u = 1) → INT.1 (y), sem controle em Python
    await pg.evaluate(async () => {
      await api("editor/novo", { descartar: true }); const c = (op, args) => api("editor/cmd", { op, args });
      for (const a of [["CONST.1", 10, 10, "CONST"], ["INT.1", 20, 10, "INT"]]) await c("CREATE", a);
      await c("OUTNODE", ["CONST.1", 0, "u"]); await c("INNODE", ["INT.1", 0, "u"]); await c("OUTNODE", ["INT.1", 0, "y"]);
      await c("SETP", ["CONST.1", "const", 1]); await c("SETP", ["INT.1", "a1", 1]);
      const cfg = (await api("editor/controle")).controle;
      await api("editor/controle", { controle: { ...cfg, ativo: false, atuacoes: [], acionamentos: [], vivos: [] } });
      novoEstado(await api("editor/estado")); ajusta();
      Object.assign(sim.par, { dt: "1e-05", tfim: "0.01", nome: "bancada_tela", amostras: "100", amostra: "0.0001", velocidade: "", bancada: "0" });
    });
    // 1. o ⚙: "Fim da rodada" → "Sem fim (bancada)", com a explicação no i
    let dlg = pg.evaluate(() => parametrosSim()); await pg.waitForSelector(".modal .m-bancada");
    const campo = await pg.evaluate(() => { const s = document.querySelector(".modal .m-bancada"), l = s.closest("label");
      return { rotulo: l.querySelector("span").firstChild.textContent, opcoes: [...s.options].map((o) => o.textContent), valor: s.value, dica: l.querySelector(".ctl-i").title }; });
    ok(campo.rotulo === "Fim da rodada" && campo.opcoes.join("|") === "No tempo final|Sem fim (bancada)" && campo.valor === "0" && /janela do Scope/.test(campo.dica),
      `o ⚙ tem "Fim da rodada", no tempo final por padrão: ${JSON.stringify(campo.opcoes)} (${campo.valor})`);
    await pg.selectOption(".modal .m-bancada", "1"); await pg.click(".modal .m-ok"); await dlg;
    ok(await pg.evaluate(() => sim.par.bancada === "1" && JSON.parse(localStorage.getItem("maisim-simu-sim")).bancada === "1"), "a escolha fica guardada (sim.par e o navegador)");
    // 2. ▶: a bancada passa do tempo final (a janela) e a barra mostra o tempo que andou, sem %
    await pg.click("#bt-play");
    await pg.waitForFunction(() => sim.ultimaRodada && sim.ultimaRodada.bancada && sim.ultimaRodada.t > 0.05, null, { timeout: 30000 });
    await pg.waitForTimeout(600);
    const barra = await pg.evaluate(() => ({ txt: document.querySelector("#progresso .sim-t").textContent, larg: document.querySelector("#progresso i").style.width,
      ativo: $("progresso").classList.contains("ativo"), est: sim.estado }));
    ok(barra.ativo && barra.est === "rodando" && /▶ .*· bancada \(janela de 10(\.0)? ms\)/.test(barra.txt) && barra.larg === "100%",
      `a barra da bancada: "${barra.txt}" (${barra.larg})`);
    // 3. ⏹: a rodada parada, a última janela gravada; o Scope abre nela
    await pg.click("#bt-parar");
    await pg.waitForFunction(() => sim.estado === "parada", null, { timeout: 30000 });
    const fim = await pg.evaluate(() => ({ msg: $("msg").textContent, arq: sim.ultimaRodada.arquivo, ultimo: sim.ultimo, b: sim.ultimaRodada.bancada }));
    ok(/rodada parada bancada_tela/.test(fim.msg) && fim.arq && fim.ultimo === fim.arq && fim.b === true,
      `o Parar: "${fim.msg.slice(0, 60)}…", o Scope abre na gravação (a última janela)`);
    // 3b. o "Comparar Python × C" com o ⚙ na bancada: as duas rodadas vão com fim (bancada ""), e a escolha do ⚙ fica. As
    // rodadas são de mentira (o pedido é o que importa): o api da página responde o rodar e a comparação; o resto é o de verdade
    const cmp = await pg.evaluate(async () => {
      const pedidos = [], apiReal = window.api, guarda = { guardaControle: window.guardaControle, acompanha: window.acompanha,
        mostraComparacao: window.mostraComparacao, abreC: window.abreC }, antes = { lista: ctl.lista, texto: ctl.texto };
      window.api = async (rota, corpo, ...r) => {
        if (rota === "editor/rodar") { pedidos.push(corpo); return { estado: "fim", arquivo: `x_${pedidos.length}.npz`, nome: corpo.nome }; }
        if (rota === "editor/controle/compara") return { iguais: true };
        return apiReal(rota, corpo, ...r);
      };
      Object.assign(window, { guardaControle: async () => true, acompanha: () => {}, mostraComparacao: () => {}, abreC: () => {} });
      ctl.lista = [...(ctl.lista || []), "controle.c"]; ctl.texto = ctl.texto || document.createElement("textarea");
      ctl.textos["controle.c"] = "/* um controle.c que não é o modelo */";
      $("ctl-c-comparar").disabled = false;
      try { await comparaPyC(); } finally {
        window.api = apiReal; Object.assign(window, guarda); ctl.lista = antes.lista; ctl.texto = antes.texto; delete ctl.textos["controle.c"]; }
      return { pedidos: pedidos.map((x) => ({ bancada: x.bancada, linguagem: x.linguagem })), par: sim.par.bancada };
    });
    ok(cmp.pedidos.length === 2 && cmp.pedidos.every((x) => x.bancada === "") && cmp.pedidos.map((x) => x.linguagem).join() === "python,c" && cmp.par === "1",
      `o Comparar Python × C com a bancada no ⚙ roda as duas com fim, e a escolha fica: ${JSON.stringify(cmp)}`);
    // 4. de volta ao tempo final; e em inglês
    dlg = pg.evaluate(() => parametrosSim()); await pg.waitForSelector(".modal .m-bancada");
    await pg.selectOption(".modal .m-bancada", "0"); await pg.click(".modal .m-ok"); await dlg;
    ok(await pg.evaluate(() => sim.par.bancada === "0"), "de volta a \"No tempo final\"");
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300);
    dlg = pg.evaluate(() => parametrosSim()); await pg.waitForSelector(".modal .m-bancada");
    const en = await pg.evaluate(() => { const s = document.querySelector(".modal .m-bancada"); return { r: s.closest("label").querySelector("span").firstChild.textContent, o: [...s.options].map((o) => o.textContent) }; });
    await pg.click(".modal .m-cancelar").catch(() => pg.keyboard.press("Escape")); await dlg.catch(() => null);
    ok(en.r === "End of the run" && en.o.join("|") === "At the end time|Without an end (bench)", `em inglês: ${JSON.stringify(en)}`);
    await pg.evaluate(() => maisimI18n.muda("pt"));
    ok(!erros.length, `sem erro na página: ${erros.join(" | ")}`);
  } catch (e) { console.log("FALHA " + (e.stack || e)); falhas++; }
  finally {
    try {
      const pg2 = await (await b.newContext()).newPage();
      await pg2.goto("http://localhost:7201/maisim/simu/");
      await pg2.evaluate(async () => { const r = await api("editor/rodada"); if (r.estado === "rodando" || r.estado === "pausada") await api("editor/parar", {}); });
    } catch (e) { /* ok */ }
    await b.close();
  }
  console.log(falhas ? `${falhas} FALHA(S)` : "TUDO OK"); process.exit(falhas ? 1 : 0);
})();
