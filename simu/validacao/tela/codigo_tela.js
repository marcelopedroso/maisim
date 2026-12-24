// a janela do código e o cadeado (instância de teste 7200 → 7201), com o PI do exemplo (congelado em validacao/dados):
// o simu abre editando (cadeado aberto, o padrão); fechar o cadeado fica lembrado; a coluna do controle recolhe; o item
// "código" no trilho; a janela do código (?vista=codigo) mostra só o controle, ligado ao circuito aberto, sem o ▶; as duas
// janelas acompanham uma à outra (código guardado, circuito mudado, rodada) e a do circuito avisa que o código está fora.
const { chromium } = require("playwright");
const { PAGINA_URL, PASTA_SALVOS } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
// com "/" como o servidor lista (no Windows o os.homedir() vem com "\\": o ?modelo= não batia e a página abria outro circuito)
const PI = require("path").join(PASTA_SALVOS, "exemplo_controle_pi.ipes").split(require("path").sep).join("/");
const S = PAGINA_URL + "/maisim/simu/";
(async () => {
  let b;
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1500, height: 900 } });
    const erros = [];
    const pagina = async () => { const p = await ctx.newPage(); p.on("pageerror", (e) => erros.push(e.message)); p.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); }); return p; };
    // o exemplo como está no arquivo (pela API, antes de abrir: o que estiver em trabalho fica de fora)
    const A = await pagina();
    await A.goto(S + "?modelo=" + encodeURIComponent(PI));
    await A.evaluate(async (pi) => { await fetch("editor/abrir", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ arq: pi, modo: "descartar" }) }); }, PI);
    await A.reload();
    // 1. o cadeado: aberto por padrão (editando), sem nada guardado no navegador
    await A.waitForFunction(() => typeof dados !== "undefined" && dados && dados.editor, null, { timeout: 30000 });
    ok(await A.evaluate(() => ed.ligado && $("bt-editar").classList.contains("ativo") && /editando/.test($("bt-editar").title || $("bt-editar").dataset.dica || "")),
      "ao abrir, o simu já está editando (cadeado aberto)");
    await A.click("#bt-editar"); await A.waitForTimeout(1200);
    ok(await A.evaluate(() => !ed.ligado && localStorage.getItem("maisim-simu-travado") === "1"), "clicar fecha o cadeado (só ver) e fica lembrado");
    await A.reload(); await A.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 }); await A.waitForTimeout(1500);
    ok(await A.evaluate(() => !ed.ligado), "recarregado: continua travado");
    await A.click("#bt-editar"); await A.waitForFunction(() => dados && dados.editor, null, { timeout: 30000 });
    ok(await A.evaluate(() => ed.ligado && localStorage.getItem("maisim-simu-travado") === "0"), "clicar de novo abre (e fica lembrado)");
    await A.evaluate(() => { sim.par.dt = "1e-6"; sim.par.tfim = "0.005"; sim.par.nome = "codigo_tela"; sim.par.amostras = "1000"; localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); });
    // 2. a coluna do controle recolhe (o editor fica com a largura toda) e fica lembrada
    await A.click("#bt-ctl"); await A.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 });
    const larg = () => A.evaluate(() => Math.round($("ctl-editor").getBoundingClientRect().width));
    const w0 = await larg(); await A.click("#ctl-lado-bt"); await A.waitForTimeout(400); const w1 = await larg();
    ok(await A.evaluate(() => $("painel-controle").classList.contains("sem-lado") && getComputedStyle($("ctl-lado")).visibility === "hidden" && $("ctl-lado").getBoundingClientRect().width < 1) && w1 > w0 + 150,
      `recolher a coluna: o editor vai de ${w0} para ${w1} px`);
    await A.click("#ctl-lado-bt"); await A.waitForTimeout(300);
    ok(await A.evaluate(() => !$("painel-controle").classList.contains("sem-lado") && localStorage.getItem("maisim-simu-ctl-sem-lado") === "0"), "e volta (lembrado no navegador)");
    // 3. o trilho: o item "código"
    const it = await A.evaluate(() => { const a = document.querySelector('#maisim-nav a[data-janela="maisim-codigo"]'); return a && { href: a.getAttribute("href"), ativo: a.classList.contains("ativo"), simu: document.querySelector('#maisim-nav a[href="/maisim/simu/"]').classList.contains("ativo") }; });
    ok(it && it.href === "/maisim/simu/?vista=codigo" && !it.ativo && it.simu, `trilho: o item "código" (${it && it.href}), o simu marcado nesta janela`);
    // o scope do trilho abre numa janela à parte (a mesma em outro clique) e o simu fica onde está
    const [sj] = await Promise.all([ctx.waitForEvent("page"), A.click('#maisim-nav a[data-janela="maisim-scope"]')]);
    await sj.waitForLoadState(); await A.waitForTimeout(300);
    const outraVez = await Promise.race([ctx.waitForEvent("page", { timeout: 1500 }).then(() => "nova").catch(() => "mesma"), A.click('#maisim-nav a[data-janela="maisim-scope"]').then(() => new Promise((r) => setTimeout(() => r("?"), 2000)))]);
    await sj.waitForFunction(() => document.getElementById("maisim-nav"), null, { timeout: 15000 });
    const sv = await sj.evaluate(() => ({ trilho: getComputedStyle(document.getElementById("maisim-nav")).display, w: getComputedStyle(document.documentElement).getPropertyValue("--maisim-nav-w").trim() }));
    ok(/\/maisim\/scope\/\?janela=1$/.test(sj.url()) && /\/maisim\/simu\//.test(A.url()) && outraVez !== "nova" && sv.trilho === "none" && !sv.w,
      `scope pelo trilho: janela à parte e sem o trilho (${sj.url().replace(/^https?:\/\/[^/]+/, "")}), o simu fica; outro clique reaproveita a janela`);
    await sj.close();
    // 4. a janela do código
    const B = await pagina();
    await B.goto(S + "?vista=codigo&janela=1");                        // como o trilho abre (janela=1: sem o trilho)
    await B.waitForFunction(() => typeof ctl !== "undefined" && ctl.carregado && ctl.editor && dados && dados.editor, null, { timeout: 30000 }); await B.waitForTimeout(800);
    const vb = await B.evaluate(() => ({ corpo: document.body.classList.contains("vista-codigo"), tela: getComputedStyle($("tela")).display, play: getComputedStyle($("g-sim")).display,
      painel: !$("painel-controle").classList.contains("oculto") && getComputedStyle($("painel-scope")).display, titulo: $("titulo-pagina").textContent, arq: $("sel-modelo").value,
      larg: Math.round($("painel-scope").getBoundingClientRect().width), cab: getComputedStyle(document.querySelector("header")).display,
      trilho: getComputedStyle($("maisim-nav")).display, janela: document.title }));
    ok(vb.corpo && vb.tela === "none" && vb.play === "none" && vb.painel === "flex" && vb.cab === "none" && vb.trilho === "none" && vb.larg === 1500
      && vb.janela === "código · exemplo_controle_pi.ipes" && vb.arq.endsWith("exemplo_controle_pi.ipes"),
      `janela do código: só o código (${vb.larg} px: sem o trilho, sem o cabeçalho, sem o desenho e sem o ▶); título da janela "${vb.janela}"`);
    await B.evaluate(() => iniciaSim()); await B.waitForTimeout(300);
    ok(/o ▶ fica na janela do circuito/.test(await B.textContent("#ctl-estado")), "Ctrl+Enter na janela do código: a linha do editor diz que o ▶ fica na janela do circuito");
    await A.waitForTimeout(3500);
    ok(await A.evaluate(() => document.body.classList.contains("codigo-fora") && getComputedStyle($("ctl-fora")).display !== "none"), "na janela do circuito, o painel do controle avisa: o código está aberto na janela do código");
    // e a coluna do controle vira uma faixa estreita (Marcelo, 23/10): o circuito ganha a tela; a aba scope não muda; "editar
    // aqui também" devolve a coluna
    const largDoca = () => A.evaluate(() => ({ doca: Math.round($("painel-scope").getBoundingClientRect().width), tela: Math.round($("tela").getBoundingClientRect().width) }));
    await A.evaluate(() => mostraDoca("controle")); await A.waitForTimeout(400); const fx = await largDoca();
    await A.evaluate(() => mostraDoca("scope")); await A.waitForTimeout(400); const sc = await largDoca();
    await A.evaluate(() => mostraDoca("controle")); await A.evaluate(() => $("ctl-fora-bt").click()); await A.waitForTimeout(400); const aq = await largDoca();
    await A.evaluate(() => document.body.classList.remove("codigo-aqui")); await A.waitForTimeout(300);
    ok(fx.doca <= 210 && sc.doca > 300 && aq.doca > 300 && fx.tela > aq.tela + 100 && await A.evaluate(() => !!$("ctl-fora-ir")),
      `a coluna do controle vira faixa (${fx.doca} px; o desenho com ${fx.tela} px); a aba scope fica larga (${sc.doca} px); "editar aqui também" devolve a coluna (${aq.doca} px)`);
    // "ir para lá" com o código aberto em outra aba (não aberta daqui: o navegador não a acha pelo nome): não abre outra, diz
    const n0 = ctx.pages().length; await A.evaluate(() => $("ctl-fora-ir").click()); await A.waitForTimeout(1000);
    const aviso = await A.textContent("#msg");
    ok(ctx.pages().length === n0 && /outra aba/.test(aviso) && await B.evaluate(() => window.name) === "maisim-codigo", `"ir para lá": não abre uma segunda janela do código ("${aviso}")`);
    // 5. código guardado na janela do código → a do circuito acompanha
    await B.evaluate(() => ctl.modelos["controle.py"].setValue(ctl.modelos["controle.py"].getValue() + "\n# da janela do código\n")); await B.waitForTimeout(2000);
    ok(await A.evaluate(() => /# da janela do código/.test(codigoAtual())), "código mudado na janela do código: a janela do circuito mostra o mesmo");
    // 6. circuito mudado na janela do circuito → a do código acompanha (um CONST novo vira atuador possível)
    await A.evaluate(async () => { novoEstado(await api("editor/cmd", { op: "CREATE", args: ["CONST.9", 60, 30, "CONST"] })); }); await B.waitForTimeout(2000);
    ok(await B.evaluate(() => ctl.dados.atuadores.some((a) => a.bloco === "CONST.9") && dados.folhas["0"].elementos.some((e) => e.nome === "CONST.9")),
      "um CONST posto na janela do circuito aparece na janela do código (atuadores do controle)");
    await A.evaluate(async () => { novoEstado(await api("editor/cmd", { op: "DELETE", args: ["CONST.9"] })); }); await B.waitForTimeout(1500);
    // 7. a rodada (▶ na janela do circuito) trava a janela do código e destrava no fim. Uma rodada longa, pausada logo que roda e
    // depois parada: a de 5 ms acabava (no Windows, com as rodadas rápidas depois do #292) antes de a janela do código ver o
    // servidor rodando
    await B.evaluate(() => { window.__travou = false; new MutationObserver(() => { if (document.body.classList.contains("sim-rodando")) window.__travou = true; }).observe(document.body, { attributes: true }); });
    const par0 = await A.evaluate(() => ({ ...sim.par }));
    await A.evaluate(() => { sim.par.tfim = "2"; sim.par.amostras = "2000"; iniciaSim(); });
    await A.waitForFunction(() => sim.estado === "rodando", null, { timeout: 60000 });
    await A.click("#bt-pausa"); await A.waitForFunction(() => sim.estado === "pausada", null, { timeout: 30000 });
    const viu = await B.waitForFunction(() => document.body.classList.contains("sim-rodando"), null, { timeout: 30000 }).then(() => true, () => false);
    await A.click("#bt-parar");
    await A.waitForFunction(() => !document.body.classList.contains("sim-rodando") && !["preparando", "rodando", "pausada"].includes(sim.estado), null, { timeout: 120000 });
    await B.waitForFunction(() => !document.body.classList.contains("sim-rodando"), null, { timeout: 30000 }).catch(() => {});
    const rb = await B.evaluate(() => ({ travou: window.__travou, agora: document.body.classList.contains("sim-rodando"), estado: sim.estado }));
    await A.evaluate((p) => { Object.assign(sim.par, p); localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); }, par0);
    ok(viu && rb.travou && !rb.agora, `a rodada pelo ▶ do circuito travou a janela do código e destravou no fim (${rb.estado}; travou ${rb.travou}, agora ${rb.agora})`);
    // 8. fechar a janela do código: o aviso some
    await B.evaluate(() => ctl.modelos["controle.py"].setValue(ctl.modelos["controle.py"].getValue().replace("\n# da janela do código\n", ""))); await B.waitForTimeout(1500);
    await B.close(); await A.waitForTimeout(1500);
    ok(await A.evaluate(() => !document.body.classList.contains("codigo-fora")) && (await largDoca()).doca > 300, "fechada a janela do código, o painel do circuito volta a editar (e a coluna, ao tamanho dela)");
    ok(!erros.length, `sem erros de JS nem diálogos ${erros.join(" ; ")}`);
    await A.evaluate(() => { localStorage.removeItem("maisim-simu-travado"); localStorage.removeItem("maisim-simu-ctl-sem-lado"); });
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
