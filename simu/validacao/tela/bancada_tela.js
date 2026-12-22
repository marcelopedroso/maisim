// instância de teste (7201): a bancada pela página (Marcelo, 19/12/2026: "deixar rodando… como um conversor ligado na
// bancada"). O botão Run, ao lado do ▶ (21/12/2026; antes, um campo no ⚙): desligado, o ▶ vai até o tempo final; ligado, roda até o
// ⏹, a barra não mostra % (o tempo que andou e a janela), o Parar grava a última janela e o Scope abre nela; andando, o botão
// trava e mostra o modo da rodada; o ⚙ chama o tempo final de janela; o "Comparar Python × C" com o Run ligado roda as duas com
// fim (sem isso, a 1ª nunca acabava); a escolha fica guardada; em inglês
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
    // 1. o botão Run, ao lado do ▶: desligado por padrão; um clique liga, fica guardado, e o ⚙ chama o tempo final de janela
    const run = () => pg.evaluate(() => { const b = $("bt-run"); return { txt: b.textContent.trim(), on: b.classList.contains("ativo"), aria: b.getAttribute("aria-pressed"), trava: b.disabled, title: b.title,
      par: sim.par.bancada, guardado: JSON.parse(localStorage.getItem("maisim-simu-sim") || "{}").bancada, depois: b.nextElementSibling.id, play: $("bt-play").title, msg: $("msg").textContent }; });
    const janela = async () => { const d = pg.evaluate(() => parametrosSim()); await pg.waitForSelector('.modal input[name="tfim"]');
      const x = await pg.evaluate(() => ({ rot: document.querySelector('.modal input[name="tfim"]').closest("label").querySelector("span").textContent, sel: !!document.querySelector(".modal .m-bancada") }));
      await pg.click(".modal .m-ok"); await d; return x; };
    await pg.evaluate(() => mostraRun());
    let b0 = await run(), jn = await janela();
    ok(b0.txt === "Run" && !b0.on && b0.aria === "false" && !b0.trava && b0.depois === "bt-play" && /desligado/.test(b0.title), `o Run ao lado do ▶, desligado: ${JSON.stringify(b0)}`);
    ok(jn.rot === "Tempo final (s)" && !jn.sel, `o ⚙ sem o "Fim da rodada", com "${jn.rot}"`);
    await pg.click("#bt-run"); b0 = await run(); jn = await janela();
    ok(b0.on && b0.aria === "true" && b0.par === "1" && b0.guardado === "1" && /sem fim/.test(b0.play) && /últimos 10(\.0)? ms/.test(b0.msg), `um clique liga e fica guardado: ${JSON.stringify(b0)}`);
    ok(jn.rot === "Janela do Scope (s)" && (await run()).par === "1", `ligado, o ⚙ diz "${jn.rot}", e guardar nele não desliga o Run`);
    const pg3 = await pg.context().newPage(); await pg3.goto("http://localhost:7201/maisim/simu/");
    await pg3.waitForFunction(() => typeof sim !== "undefined" && typeof mostraRun === "function" && $("bt-run").title, null, { timeout: 30000 });
    ok(await pg3.evaluate(() => $("bt-run").classList.contains("ativo") && sim.par.bancada === "1"), "abrir o simulador de novo: continua ligado"); await pg3.close();
    // 2. ▶: a bancada passa do tempo final (a janela) e a barra mostra o tempo que andou, sem %
    await pg.click("#bt-play");
    await pg.waitForFunction(() => sim.ultimaRodada && sim.ultimaRodada.bancada && sim.ultimaRodada.t > 0.05, null, { timeout: 30000 });
    await pg.waitForTimeout(600);
    const barra = await pg.evaluate(() => ({ txt: document.querySelector("#progresso .sim-t").textContent, larg: document.querySelector("#progresso i").style.width,
      ativo: $("progresso").classList.contains("ativo"), est: sim.estado }));
    ok(barra.ativo && barra.est === "rodando" && /▶ .*· Run \(janela de 10(\.0)? ms\)/.test(barra.txt) && barra.larg === "100%",
      `a barra da bancada: "${barra.txt}" (${barra.larg})`);
    b0 = await run(); ok(b0.on && b0.trava && /até você parar/.test(b0.title), `andando, o botão fica ligado e travado ("${b0.title}")`);
    // 3. ⏹: a rodada parada, a última janela gravada; o Scope abre nela
    await pg.click("#bt-parar");
    await pg.waitForFunction(() => sim.estado === "parada", null, { timeout: 30000 });
    const fim = await pg.evaluate(() => ({ msg: $("msg").textContent, arq: sim.ultimaRodada.arquivo, ultimo: sim.ultimo, b: sim.ultimaRodada.bancada }));
    ok(/rodada parada bancada_tela/.test(fim.msg) && fim.arq && fim.ultimo === fim.arq && fim.b === true,
      `o Parar: "${fim.msg.slice(0, 60)}…", o Scope abre na gravação (a última janela)`);
    // 3b. o "Comparar Python × C" com o Run ligado: as duas rodadas vão com fim (bancada ""), e a escolha fica. As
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
      `o Comparar Python × C com o Run ligado roda as duas com fim, e a escolha fica: ${JSON.stringify(cmp)}`);
    // 4. parada, o botão destrava; desligado, o ▶ vai até o tempo final e o botão mostra o modo da rodada; em inglês
    b0 = await run(); ok(b0.on && !b0.trava, "parada, o botão destrava e segue ligado");
    await pg.click("#bt-run"); b0 = await run(); ok(!b0.on && b0.par === "0" && b0.guardado === "0" && /desligado/.test(b0.msg), `outro clique desliga ("${b0.msg}")`);
    await pg.click("#bt-play"); await pg.waitForFunction(() => sim.ultimaRodada && !sim.ultimaRodada.bancada && sim.ultimaRodada.estado === "fim", null, { timeout: 30000 });
    ok(!(await run()).on, "desligado, a rodada termina sozinha no tempo final");
    await pg.evaluate(() => { sim.par.bancada = "1"; sim.estado = "rodando"; sim.ultimaRodada = { ...sim.ultimaRodada, bancada: false }; mostraRun(); });
    b0 = await run(); ok(!b0.on && b0.trava && /até o tempo final/.test(b0.title), `uma rodada com fim com o Run ligado (o Virar rodada): o botão mostra o modo dela ("${b0.title}")`);
    await pg.evaluate(() => { sim.par.bancada = "0"; sim.estado = "fim"; mostraRun(); }); await pg.mouse.move(5, 600); await pg.waitForTimeout(300);   // (a dica do MaiSim guarda o title de quem está sob o mouse)
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300);
    b0 = await run(); ok(b0.txt === "Continuous" && /^Continuous, off/.test(b0.title), `em inglês: "${b0.txt}" ("${b0.title.slice(0, 40)}…")`);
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
