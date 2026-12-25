// instância de teste (7201): abrir o exemplo pelo Abrir, painel com atraso e acionamentos, trava durante a rodada
const { chromium } = require("playwright");
const { entraNaEdicao } = require("./_edicao");
const { SIMU_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  const b = await chromium.launch();
  const pg = await (await b.newContext({ viewport: { width: 1600, height: 950 } })).newPage(); await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); } catch (e) { /* ok */ } }); /* começa travado (o padrão é editando; estes testes clicam no cadeado) */
  const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
  // começa do zero, como os outros testes: o teste de antes (biblioteca_tela) deixa um circuito novo com o controle sem salvar, e no
  // Windows a pergunta dessas mudanças ficava aberta até estourar o prazo da edição (os pacotes da 0.7.8-rc1)
  await fetch(SIMU_URL + "/maisim/simu/editor/abrir", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ arq: "exemplos/exemplo_buck.ipes", modo: "descartar" }) }).then((r) => r.text());
  await pg.goto(SIMU_URL + "/maisim/simu/");
  await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
  // abrir o exemplo pelo Abrir (com busca)
  await pg.click("#bt-modelo"); await pg.waitForSelector(".lista-abrir .op"); await pg.fill(".busca-abrir", "exemplo_controle_pi"); await pg.keyboard.press("Enter");
  await pg.waitForFunction(() => /exemplo_controle_pi/.test($("bt-modelo").textContent) && document.querySelectorAll("#svg .el").length >= 6, null, { timeout: 90000 });
  await entraNaEdicao(pg);   // o cadeado; a pergunta das mudanças não salvas (descartar) quando ela vier
  await pg.evaluate(() => { sim.par.dt = "1e-6"; sim.par.tfim = "0.04"; sim.par.nome = "exemplo_tela"; sim.par.amostras = "4000"; });
  await pg.click("#bt-ctl"); await pg.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 }); await pg.waitForTimeout(400);
  const p = await pg.evaluate(() => ({ ativo: $("ctl-roda").value !== "off", atraso: $("ctl-atraso").value, info: (($("ctl-atraso-i").getAttribute("title") || $("ctl-atraso-i").dataset.dica || "") + "\n" + $("ctl-atraso-info").innerText),
    acs: [...document.querySelectorAll("#ctl-ac .ctl-ac")].map((r) => `${r.querySelector('[data-k="t"]').value} ${r.querySelector('[data-k="alvo"]').value} ${r.querySelector('[data-k="valor"]').value}`),
    alvos: [...document.querySelectorAll('#ctl-ac .ctl-ac:first-child [data-k="alvo"] option')].map((o) => o.value), linha1: codigoAtual().split("\n")[0] }));
  ok(p.ativo && p.atraso === "amostra" && /100 × Δt/.test(p.info), `exemplo aberto com o controle: atraso "${p.atraso}" · ${p.info}`);
  ok(p.acs.join(" | ") === "0.012 p:i_ref 8 | 0.022 CONST:v_dist 20", `acionamentos: ${p.acs.join(" | ")} · alvos possíveis: ${p.alvos.join(", ")}`);
  ok(/Exemplo do MaiSim/.test(p.linha1), `código do exemplo no editor: ${p.linha1}`);
  // adicionar e tirar um acionamento; latência mostra o campo
  await pg.evaluate(() => mostraTabela("ac")); await pg.waitForTimeout(300);     // os acionamentos ficam numa tabela, numa aba (19/10)
  await pg.click("#ctl-ac-novo"); await pg.waitForTimeout(700);
  ok(await pg.$$eval("#ctl-ac .ctl-ac", (r) => r.length) === 3, "+ acionamento: 3 linhas");
  await pg.click("#ctl-ac .ctl-ac:last-child [data-rm-ac]"); await pg.waitForTimeout(900);
  const depois = await pg.evaluate(() => api("editor/controle"));
  ok(depois.controle.acionamentos.length === 2, `× tira e o servidor guarda: ${depois.controle.acionamentos.length} acionamentos`);
  await pg.selectOption("#ctl-atraso", "tempo"); await pg.fill("#ctl-atraso-t", "3e-5"); await pg.press("#ctl-atraso-t", "Tab"); await pg.waitForTimeout(900);
  const lat = await pg.evaluate(() => [$("ctl-atraso-tempo").style.display, (($("ctl-atraso-i").getAttribute("title") || $("ctl-atraso-i").dataset.dica || "") + "\n" + $("ctl-atraso-info").innerText)]);
  const srv = (await pg.evaluate(() => api("editor/controle"))).controle.atraso;
  ok(lat[0] === "" && /30 × Δt/.test(lat[1]) && srv.modo === "tempo" && Math.abs(srv.tempo - 3e-5) < 1e-12, `latência: ${lat[1]} · guardado ${JSON.stringify(srv)}`);
  await pg.selectOption("#ctl-atraso", "amostra"); await pg.waitForTimeout(900);
  // ▶: durante a rodada, o painel e o editor ficam travados; no fim, destravam
  await pg.click("#bt-play");
  await pg.waitForFunction(() => sim.estado === "rodando", null, { timeout: 20000 });
  const trava = await pg.evaluate(() => ({ corpo: document.body.classList.contains("sim-rodando"), aviso: $("ctl-trava").style.display !== "none",
    leitura: ctl.editor.getOption(monaco.editor.EditorOption.readOnly) }));
  ok(trava.corpo && trava.aviso && trava.leitura, `rodando: painel travado, aviso visível, editor só leitura (${JSON.stringify(trava)})`);
  await pg.screenshot({ path: "passo2_rodando.png" });
  await pg.waitForFunction(() => sim.estado === "fim" || sim.estado === "erro", null, { timeout: 120000 });
  const fim = await pg.evaluate(() => ({ estado: sim.estado, corpo: document.body.classList.contains("sim-rodando"), leitura: ctl.editor.getOption(monaco.editor.EditorOption.readOnly) }));
  ok(fim.estado === "fim" && !fim.corpo && !fim.leitura, `fim: destravado (${JSON.stringify(fim)})`);
  // "guardar esta rodada" (Marcelo, 22/10): no fim, o botão do cabeçalho (ao lado da barrinha); guarda a pasta e a ⚙ abre com o nome da próxima
  // (exemplo_tela → exemplo_tela_2), o aviso e a escolha "a rodada nova: substitui a anterior / cria outra"
  const temBt = await pg.evaluate(() => !$("bt-guardar").hidden), arqFim = await pg.evaluate(() => sim.ultimo);
  if (temBt) await pg.click("#bt-guardar");
  await pg.waitForSelector(".modal .m-guardada", { timeout: 10000 }).catch(() => {});
  const gd = await pg.evaluate(async (arq) => ({ nome: (document.querySelector('.modal input[name="nome"]') || {}).value, foco: document.activeElement && document.activeElement.name,
    aviso: (document.querySelector(".modal .m-guardada") || {}).textContent || "", sel: (document.querySelector(".modal .m-porcima") || {}).value,
    guardada: (await (await fetch("/maisim/scope/rodadas").catch(() => null) || { json: async () => [] }).json().catch(() => [])) }), arqFim);
  if (await pg.$(".modal .m-cancela")) await pg.click(".modal .m-cancela");
  const marcada = require("fs").existsSync(require("path").join(require("path").dirname(require("path").resolve(__dirname, "../../..", arqFim)), ".guardada"));
  ok(temBt && gd.nome === "exemplo_tela_2" && gd.foco === "nome" && /está guardada/.test(gd.aviso) && gd.sel === "1" && marcada,
    `guardar esta rodada: a pasta guardada, a ⚙ com o nome da próxima "${gd.nome}" (em foco), o aviso, e "a rodada nova: substitui" (${gd.sel})`);
  // ⏹ no meio também destrava — numa rodada longa (1 s), para o ⏹ chegar com ela rodando (a de 40 ms acabava antes do
  // clique numa máquina mais rápida, como a do GitHub Actions, e o estado ficava "fim", não "parada")
  await pg.evaluate(() => { sim.par.tfim = "1"; });
  await pg.click("#bt-play"); await pg.waitForFunction(() => sim.estado === "rodando", null, { timeout: 20000 }); await pg.waitForTimeout(300);
  // o diodo animado do MaiSim ao lado da barrinha enquanto simula (Marcelo, 22/10); pausada, ele para
  const anima = () => pg.evaluate(() => { const d = document.querySelector("#progresso.ativo .sim-diodo .diodo-ia .dia-fluxo"); return d ? getComputedStyle(d).animationPlayState.split(",")[0] : "sem diodo"; });
  const dRoda = await anima();
  await pg.click("#bt-pausa"); await pg.waitForFunction(() => sim.estado === "pausada", null, { timeout: 20000 }); await pg.waitForTimeout(300);
  const dPausa = await anima();
  // simulando (pausada também), a ⚙ abre só para ver (Marcelo, 22/10): os parâmetros e as variáveis travados, copiar o nome continua
  await pg.click("#bt-param"); await pg.waitForSelector(".modal .m-abas, .modal input[name='dt']");
  const travaP = await pg.evaluate(() => { const m = document.querySelector(".modal"), ins = [...m.querySelectorAll("input")];
    return { aviso: !!m.querySelector(".m-trava"), ins: ins.length, livres: ins.filter((x) => !x.disabled).map((x) => x.name || x.id || x.dataset.g),
      copia: [...m.querySelectorAll("[data-copia]")].every((b) => !b.disabled), outros: [...m.querySelectorAll(".gv button:not([data-copia]), #gv-cria")].every((b) => b.disabled),
      ok: m.querySelector(".m-ok").textContent, cancela: !!m.querySelector(".m-cancela") }; });
  await pg.click(".modal .m-ok"); await pg.waitForTimeout(200);
  ok(travaP.aviso && travaP.ins > 0 && !travaP.livres.length && travaP.copia && travaP.outros && travaP.ok === "Fechar" && !travaP.cancela,
    `simulando, a ⚙ só mostra: aviso, ${travaP.ins} campos travados${travaP.livres.length ? ` (livres: ${travaP.livres})` : ""}, criar/apagar travados, copiar o nome ativo, "fechar"`);
  // simulando, o circuito só para ver (Marcelo, 22/10): clicar seleciona e mostra os dados (travados, com o aviso); girar (R),
  // arrastar, salvar, abrir, fio e a paleta não mudam nada; o servidor recusa também a ponta, o "fora", a cor e apagar arquivo
  const pos = (n) => pg.evaluate((n) => { const e = dados.folhas[folhaAtual].elementos.find((x) => x.nome === n); return e && JSON.stringify([e.x, e.y, (e.terminais || []).map((t) => [t.x, t.y])]); }, n);
  // um ponto que acerta mesmo um componente (o meio da caixa do grupo pode cair num vazio entre o desenho e os rótulos: no Windows
  // caiu, e o clique não selecionava nada)
  const pt = await pg.evaluate(() => { for (const el of document.querySelectorAll("#svg .el")) for (const s of el.querySelectorAll("*")) {
    const r = s.getBoundingClientRect(); if (r.width < 3 || r.height < 3) continue;
    const x = r.x + r.width / 2, y = r.y + r.height / 2, h = document.elementFromPoint(x, y); if (h && el.contains(h)) return { x, y }; } return null; });
  const cx = pt ? pt.x : 0, cy = pt ? pt.y : 0;
  await pg.mouse.click(cx, cy); await pg.waitForTimeout(500);
  const circ = await pg.evaluate(async () => { const P = $("props"), r = (rota, corpo) => api(rota, corpo).then(() => "aceitou", (e) => e.message);
    const srv = [await r("editor/cor", { canal: "x", cor: "" }), await r("editor/fora", { uid: "x", fora: true }), await r("editor/ponta", { canal: "x", sinal: "+", componente: "" }), await r("editor/apagar_arquivo", { arq: "nada.ipes" })];
    escolhe({ nome: "teste" });
    return { sel: ed.sel, aviso: !!P.querySelector(".trava-circ"), campos: P.querySelectorAll("input, select, button").length, livres: [...P.querySelectorAll("input, select, button")].filter((x) => !x.disabled).length,
      barra: ["bt-modelo", "bt-novo", "bt-salvar", "bt-salvar-como", "bt-fio"].every((id) => $(id).disabled), colocando: !!ed.colocar, srv }; });
  const p0 = await pos(circ.sel);
  await pg.keyboard.press("r"); await pg.waitForTimeout(400); const msgR = await pg.evaluate(() => $("msg").textContent);
  await pg.mouse.move(cx, cy); await pg.mouse.down(); await pg.mouse.move(cx + 90, cy + 50, { steps: 6 }); await pg.mouse.up(); await pg.waitForTimeout(600);
  const p1 = await pos(circ.sel);
  ok(circ.sel && circ.aviso && circ.campos > 0 && !circ.livres && circ.barra && !circ.colocando && circ.srv.every((m) => /simulação está rodando/.test(m)) && /simulação rodando/.test(msgR) && p0 === p1,
    `simulando, o circuito só para ver: clicar seleciona ${circ.sel} (${circ.campos} campos travados, com o aviso); R avisa, arrastar não move, barra e paleta travadas; o servidor recusa ponta, fora, cor e apagar (${circ.srv.map((m) => m.slice(0, 28)).join(" | ")})`);
  await pg.click("#bt-play"); await pg.waitForFunction(() => sim.estado === "rodando", null, { timeout: 20000 }); await pg.waitForTimeout(300);
  const dVolta = await anima();
  ok(dRoda === "running" && dPausa === "paused" && dVolta === "running", `o diodo animado na barrinha: rodando ${dRoda}, pausada ${dPausa}, continuando ${dVolta}`);
  await pg.click("#bt-parar"); await pg.waitForFunction(() => sim.estado === "parada", null, { timeout: 60000 });
  ok(await pg.evaluate(() => !document.body.classList.contains("sim-rodando") && !ctl.editor.getOption(monaco.editor.EditorOption.readOnly)), "⏹ no meio: destravado");
  await pg.click("#bt-param"); await pg.waitForSelector(".modal input[name='dt']");
  const livre = await pg.evaluate(() => { const m = document.querySelector(".modal"); return { aviso: !!m.querySelector(".m-trava"), presos: [...m.querySelectorAll("input")].filter((x) => x.disabled).length, ok: m.querySelector(".m-ok").textContent }; });
  await pg.click(".modal .m-cancela"); await pg.waitForTimeout(200);
  ok(!livre.aviso && !livre.presos && livre.ok === "Guardar", `parada, a ⚙ volta a editar (sem aviso, nenhum campo travado, "${livre.ok}")`);
  await pg.evaluate(() => seleciona(dados.folhas[folhaAtual].elementos.find((x) => x.tipo !== "TERM"))); await pg.waitForTimeout(400);
  const solto = await pg.evaluate(() => ({ aviso: !!$("props").querySelector(".trava-circ"), livres: [...$("props").querySelectorAll("input")].filter((x) => !x.disabled).length,
    barra: ["bt-modelo", "bt-novo", "bt-salvar", "bt-salvar-como", "bt-fio"].every((id) => !$(id).disabled) }));
  ok(!solto.aviso && solto.livres > 0 && solto.barra, `parada, o circuito volta a editar (sem aviso, ${solto.livres} campos livres, a barra de volta)`);
  const c1 = await pg.evaluate(async () => [await api("editor/params?nome=CONST.1"), await api("editor/params?nome=CONST.2")].map((l) => l[0].valor));
  ok(c1.join() === "0,0", `depois de parar no meio, os CONST voltaram: ${c1}`);
  await pg.screenshot({ path: "passo2_painel.png" });
  ok(!erros.length, `sem erros de JS nem diálogos ${erros.join(" ; ")}`);
  await b.close(); process.exit(falhas ? 1 : 0);
})();
