// instância de teste: a mão nas peças do Run não falha (a revisão de 22/12/2026). O botão
// solto em cima do Scope (que é outra página) abre o contato; dois dedos: soltar um não solta o do outro; a soltura que a rede
// engoliu chega depois; recarregar a página no meio do Run (com o cadeado fechado) e uma segunda página mexem nas peças, e só no
// circuito da rodada; o cartão: Continuar quando pausado, segue o desenho mesmo com o foco, o espaço num botão dele não pausa,
// some com outro circuito, na janela só do código e atrás dos painéis do celular; o Run pausado com um aviso não enche o
// histórico; a conexão que volta depois de a página desistir; o botão Run igual nas duas janelas; 0,5 % não vira "500 m%"
const { chromium } = require("playwright");
const { esperaNovo, ate } = require("./_edicao");
const { SIMU_URL } = require("./_servidor.js");
const B = SIMU_URL + "/maisim/simu/";
let falhas = 0, n = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); n++; if (!c) falhas++; };
(async () => {
  const b = await chromium.launch();
  try {
    const cx = await b.newContext({ viewport: { width: 1600, height: 950 }, hasTouch: true });
    const pg = await cx.newPage(), erros = [];
    pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => d.accept());
    await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); } catch (e) { /* sem armazenamento */ } });
    await pg.goto(B + "?novo=1"); await esperaNovo(pg);
    await pg.evaluate(() => maisimI18n.muda("pt")); await ate(pg, () => (ed.cis || []).length > 0, { oque: "os CIs" });
    ok((await pg.evaluate(() => [si(0.5, "%"), si(50, "%"), si(4700, "Ω")].join(" · "))) === "0.5 % · 50 % · 4.7 kΩ", `a porcentagem sem prefixo: ${await pg.evaluate(() => si(0.5, "%"))}`);
    // 5 V – SW1 – 330 Ω – LED1; 5 V – BT1 – 330 Ω – LED2; POT1 entre 5 V e gnd. Um Run a 0,05 s por segundo
    await pg.evaluate(async () => {
      const c = (op, ...args) => api("editor/cmd", { op, args });
      for (const [id, x, y] of [["CHAVE", 12, 8], ["BOTAO", 12, 18], ["LED", 30, 8], ["LED", 30, 18], ["POT", 12, 28]]) await api("editor/ci", { acao: "inserir", id, x, y, folha: "0" });
      for (const [nome, k, r] of [["SW1", 0, "vcc"], ["SW1", 1, "x"], ["BT1", 0, "vcc"], ["BT1", 1, "y"], ["LED1", 0, "a1"], ["LED1", 1, "gnd"], ["LED2", 0, "a2"], ["LED2", 1, "gnd"],
        ["POT1", 0, "vcc"], ["POT1", 1, "w"], ["POT1", 2, "gnd"]]) await c("INNODE", nome, k, r);
      await c("CREATE", "U.1", 4, 12, "U"); await c("SETP", "U.1", "type", 401); await c("SETP", "U.1", "uDC", 5); await c("INNODE", "U.1", 0, "vcc"); await c("OUTNODE", "U.1", 0, "gnd");
      for (const [r, y, a, z] of [["R.1", 10, "x", "a1"], ["R.2", 20, "y", "a2"]]) { await c("CREATE", r, 23, y, "R"); await c("SETP", r, "R", 330); await c("INNODE", r, 0, a); await c("OUTNODE", r, 0, z); }
      novoEstado(await api("editor/estado")); ajusta();
      Object.assign(sim.par, { dt: "1e-05", tfim: "0.05", nome: "pecas_firme", amostras: "1000", amostra: "", velocidade: "0.05", bancada: "1" }); localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par));
    });
    const viva = (p, nome, cond, seg = 8000) => p.waitForFunction(([q, c]) => { const g = document.querySelector(`.el.peca[data-peca="0|${q}"]`); return !!g && new Function("g", "return " + c)(g); }, [nome, cond], { timeout: seg }).then(() => true, () => false);
    const meio = (p, nome) => p.evaluate((m) => { const r = document.querySelector(`.el.peca[data-peca="0|${m}"] .caixa-peca`).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }, nome);
    const noServidor = (alvo) => pg.evaluate(async (a) => ((await api("editor/rodada")).vivos || []).find((v) => v.alvo === a).valor, alvo);
    const chega = async (alvo, valor, seg = 6000) => { const fim = Date.now() + seg; let v; while (Date.now() < fim) { v = await noServidor(alvo); if (Number(v) === Number(valor)) return true; await pg.waitForTimeout(100); } return false; };
    await pg.click("#bt-play");
    ok(await viva(pg, "SW1", "g.classList.contains('mao')", 25000), "o Run anda e as peças são da mão");
    await viva(pg, "LED1", "g.dataset.brilho !== undefined");
    await pg.waitForFunction(() => { const f = $("if-scope"); return f && f.getBoundingClientRect().width > 100; }, null, { timeout: 15000 }); await pg.waitForTimeout(800);

    // 1. o botão solto em cima do Scope
    let m = await meio(pg, "BT1"); const sc = await pg.evaluate(() => { const r = $("if-scope").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
    const pedido = pg.waitForRequest((r) => /editor\/vivo$/.test(r.url())); await pg.mouse.move(m[0], m[1]); await pg.mouse.down();
    const corpo = JSON.parse((await pedido).postData());
    ok(typeof corpo.quem === "string" && corpo.quem.length >= 6 && corpo.seq > 0, `o pedido diz de qual página é: ${JSON.stringify(corpo)}`);
    ok(await chega("BT1", true) && await viva(pg, "LED2", "+g.dataset.brilho > 0.5"), "segurado, o LED2 acende");
    await pg.mouse.move(sc[0], sc[1], { steps: 6 }); await pg.mouse.up();
    ok(await chega("BT1", false) && await viva(pg, "LED2", "+g.dataset.brilho === 0"), "solto em cima do Scope, o contato abre e o LED2 apaga");
    ok((await pg.evaluate(() => ed.sel)) !== "BT1", "sem selecionar nada");

    // 2. dois dedos: soltar o segundo não solta o botão que o primeiro segura
    // (os eventos de cada dedo, com o número dele, como o navegador os manda)
    const dedo = (tipo, id, nome) => pg.evaluate(([t, q, m2]) => { const g = document.querySelector(`.el.peca[data-peca="0|${m2}"]`), r = g.getBoundingClientRect();
      g.dispatchEvent(new PointerEvent(t, { pointerId: q, pointerType: "touch", isPrimary: q === 31, button: 0, buttons: t === "pointerdown" ? 1 : 0, bubbles: true, cancelable: true, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2 })); }, [tipo, id, nome]);
    await dedo("pointerdown", 31, "BT1"); const seg1 = await chega("BT1", true);
    await dedo("pointerdown", 32, "LED1"); await dedo("pointerup", 32, "LED1"); await pg.waitForTimeout(900);
    const seg2 = await noServidor("BT1"); await dedo("pointerup", 31, "BT1");
    ok(seg1 && Number(seg2) === 1 && await chega("BT1", false), `o outro dedo sai e o botão continua apertado (${seg2}); solto o primeiro, abre`);

    // 3. a rede engole a soltura: o mesmo pedido vai de novo
    m = await meio(pg, "BT1"); await pg.mouse.move(m[0], m[1]); await pg.mouse.down(); await chega("BT1", true);
    let cortar = true; await pg.route("**/editor/vivo", (r) => (cortar ? r.abort() : r.continue())); await pg.mouse.up(); await pg.waitForTimeout(1500);
    const preso = await noServidor("BT1"); cortar = false;
    ok(Number(preso) === 1 && await chega("BT1", false, 8000), "a soltura que a rede engoliu chega quando ela volta"); await pg.unroute("**/editor/vivo");

    // 4. o cartão: segue o desenho com o foco nele; o espaço num botão não pausa; pausado, o Continuar
    await pg.evaluate(() => $("vivos").querySelector('.vv[data-alvo="POT1"] input').focus());
    m = await meio(pg, "POT1"); await pg.mouse.move(m[0], m[1]); for (let k = 0; k < 4; k++) { await pg.mouse.wheel(0, -100); await pg.waitForTimeout(40); }
    await chega("POT1", 66); await pg.waitForTimeout(1800);
    ok((await pg.evaluate(() => +$("vivos").querySelector('.vv[data-alvo="POT1"] input').value)) === 66, `girado no desenho, o cartão com o foco acompanha: ${await pg.evaluate(() => $("vivos").querySelector('.vv[data-alvo="POT1"] input').value)}`);
    const sw0 = Number(await noServidor("SW1")); await pg.evaluate(() => $("vivos").querySelector('.vv[data-alvo="SW1"] button').focus()); await pg.keyboard.press("Space"); await pg.waitForTimeout(900);
    ok((await pg.evaluate(() => sim.estado)) === "rodando" && await chega("SW1", !sw0), `o espaço na chave do cartão a muda, sem pausar: ${await pg.evaluate(() => sim.estado)}`);
    const cont = () => pg.evaluate(() => { const q = $("vivos").querySelector(".vv-continuar"); return !!q && !q.hidden; });
    const c0 = await cont(); await pg.click("#bt-pausa"); await pg.waitForFunction(() => sim.estado === "pausada", null, { timeout: 8000 }); await pg.waitForTimeout(500); const c1 = await cont();
    if (c1) await pg.click("#vivos .vv-continuar"); const voltou = await pg.waitForFunction(() => sim.estado === "rodando", null, { timeout: 6000 }).then(() => true, () => false);
    ok(!c0 && c1 && voltou, `pausado, o cartão tem o Continuar, e ele continua (${c0} ${c1} ${voltou})`);

    // 5. pausado sozinho, com o aviso: o histórico ganha no máximo uma linha
    const hist = await pg.evaluate(async () => { clearTimeout(sim.timer); const j = { ...sim.ultimaRodada, estado: "pausada", erro_pausa: { erro: "deu erro" } }, a = historico.length;
      for (let k = 0; k < 6; k++) { acompanha({ ...j }); clearTimeout(sim.timer); } const r = { novas: historico.length - a, msg: $("msg").textContent }; acompanha(await api("editor/rodada")); return r; });
    ok(hist.novas <= 1 && /deu erro/.test(hist.msg), `o Run parado num erro não enche o histórico: ${JSON.stringify(hist)}`);

    // 6. a página desiste depois de 35 s sem resposta (aqui, à última tentativa) e se recupera quando a conexão volta
    let fora = true; await pg.route("**/editor/rodada**", (r) => (fora ? r.abort() : r.continue())); await pg.evaluate(() => { sim.falhas = 10; });
    const desistiu = await pg.waitForFunction(() => sim.estado === "desconhecido", null, { timeout: 15000 }).then(() => true, () => false); fora = false;
    ok(desistiu && await pg.waitForFunction(() => sim.estado === "rodando", null, { timeout: 12000 }).then(() => true, () => false) && await viva(pg, "SW1", "g.classList.contains('mao')"), "a conexão que volta: a página acha o Run de novo, com as peças vivas");
    await pg.unroute("**/editor/rodada**");

    // 7. recarregar no meio do Run de um circuito novo, ainda sem nome: é ele que aparece (não o último arquivo), com as peças da mão;
    // e uma segunda página
    let sw = Number(await noServidor("SW1"));
    await pg.goto(B); await pg.waitForFunction(() => dados && dados.folhas && sim.estado === "rodando", null, { timeout: 30000 });
    const mao = await viva(pg, "SW1", "g.classList.contains('mao')"); await pg.waitForTimeout(800);
    if (mao) { m = await meio(pg, "SW1"); await pg.mouse.click(m[0], m[1]); }
    ok(mao && await chega("SW1", !sw), "recarregada no meio do Run, a página mostra o circuito que roda e mexe na chave");
    // (com o cadeado aberto, a página volta editando: o circuito novo, e adiante o salvo, sem o "pare antes de mudar o circuito")
    const cx3 = await b.newContext({ viewport: { width: 1400, height: 850 } }), p3 = await cx3.newPage(); p3.on("pageerror", (e) => erros.push("3ª: " + e.message)); p3.on("dialog", (d) => d.accept());
    await p3.goto(B); const lig = () => p3.evaluate(() => ({ ligado: ed.ligado, erro: $("msg").className === "erro" ? $("msg").textContent : "" }));
    const vivo3 = await viva(p3, "SW1", "g.classList.contains('mao')", 20000); await p3.waitForTimeout(600); let e3 = await lig();
    ok(vivo3 && e3.ligado && !e3.erro, `com o cadeado aberto, volta editando o circuito novo: ${JSON.stringify(e3)}`);
    const p2 = await cx.newPage(); p2.on("pageerror", (e) => erros.push("2ª: " + e.message)); await p2.goto(B);
    ok(await viva(p2, "SW1", "g.classList.contains('mao')", 20000) && await p2.evaluate(() => $("bt-run").classList.contains("ativo")), "a segunda página também, com o Run aceso");

    // 8. o fim: o cartão do "repetir" some com outro circuito; o botão Run igual nas duas janelas
    await pg.evaluate(() => api("editor/parar", {})).catch(() => {});
    for (const p of [pg, p2]) await p.waitForFunction(() => sim.estado === "parada", null, { timeout: 40000 }); await pg.waitForTimeout(500);
    const antes = await pg.evaluate(() => [!!$("vivos").querySelector(".vv-repetir"), $("vivos").hidden]);
    await pg.click("#bt-run"); await p2.waitForTimeout(500);
    ok(!(await pg.evaluate(() => $("bt-run").classList.contains("ativo"))) && !(await p2.evaluate(() => $("bt-run").classList.contains("ativo"))), "o Run desligado numa janela apaga na outra");
    await p2.close();

    // 9. um circuito salvo, aberto com o cadeado fechado (só ver): as peças da rodada dele são da mão; as de outro, não
    const salvo = await pg.evaluate(async () => (await api("editor/salvar", { nome: "pecas_firme", pasta: "circuitos", sobrescrever: true })).salvo);
    await pg.evaluate(() => api("editor/rodar", { ...sim.par, bancada: "1" }));
    await pg.goto(B + "?modelo=" + encodeURIComponent(salvo)); await pg.waitForFunction(() => dados && dados.folhas && sim.estado === "rodando", null, { timeout: 30000 });
    const mao2 = await viva(pg, "SW1", "g.classList.contains('mao')"); await pg.waitForTimeout(800); sw = Number(await noServidor("SW1"));
    if (mao2) { m = await meio(pg, "SW1"); await pg.mouse.click(m[0], m[1]); }
    ok(!(await pg.evaluate(() => !!dados.editor)) && mao2 && await chega("SW1", !sw), "com o cadeado fechado, a página ainda mexe na chave da rodada");
    await p3.goto(B + "?modelo=" + encodeURIComponent(salvo)); await viva(p3, "SW1", "g.classList.contains('mao')", 20000);   // (a chave já é da mão antes de a edição abrir)
    await p3.waitForFunction(() => dados && dados.editor, null, { timeout: 20000 }).catch(() => {}); await p3.waitForTimeout(600); e3 = await lig();
    ok(e3.ligado && !e3.erro && await p3.evaluate(() => !!dados.editor), `e o salvo também: ${JSON.stringify(e3)}`); await cx3.close();
    ok(await pg.evaluate(() => { const c = sim.ultimaRodada.circuito, d = dados.chave_layout; dados.chave_layout = "outro.ipes"; const r = vivoDaPeca("0|SW1"); dados.chave_layout = d; return !r && !!vivoDaPeca("0|SW1") && c === d; }), "a peça de mesmo nome de outro circuito, não");
    await pg.evaluate(() => api("editor/parar", {})).catch(() => {}); await pg.waitForFunction(() => sim.estado === "parada", null, { timeout: 40000 }); await pg.waitForTimeout(500);
    await pg.evaluate(() => { document.body.classList.add("vista-codigo"); }); const noCodigo = await pg.evaluate(() => getComputedStyle($("vivos")).display); await pg.evaluate(() => document.body.classList.remove("vista-codigo"));
    await pg.evaluate(() => { document.body.classList.add("movel", "mv-props"); }); const noMovel = await pg.evaluate(() => getComputedStyle($("vivos")).display); await pg.evaluate(() => document.body.classList.remove("movel", "mv-props"));
    ok(antes[0] && !antes[1] && noCodigo === "none" && noMovel === "none", `o cartão fica fora da janela do código e de trás dos painéis do celular: ${noCodigo} ${noMovel} ${antes}`);
    await pg.goto(B + "?novo=1"); await esperaNovo(pg); await pg.waitForTimeout(1200);
    ok(await pg.evaluate(() => $("vivos").hidden), "noutro circuito, o repetir os movimentos do anterior não aparece");

    // 10. aberto pela lista com o cadeado aberto: recarregar no meio do Run volta nele (e não no que estava na URL)
    const cx4 = await b.newContext({ viewport: { width: 1400, height: 850 } }), p4 = await cx4.newPage(); p4.on("pageerror", (e) => erros.push("4ª: " + e.message)); p4.on("dialog", (d) => d.accept());
    const doRun = () => p4.evaluate(() => ({ arq: dados && dados.arq, ligado: ed.ligado, estado: sim.estado, erro: $("msg").className === "erro" ? $("msg").textContent : "" }));
    await p4.goto(B + "?modelo=" + encodeURIComponent("exemplos/exemplo_controle_pwm.ipes")); await p4.waitForFunction(() => ed.ligado && dados && dados.editor, null, { timeout: 30000 }); await p4.waitForTimeout(500);
    await p4.evaluate((arq) => { const s = $("sel-modelo"); s.value = arq; s.dispatchEvent(new Event("change")); }, salvo);
    await p4.waitForFunction((arq) => dados && dados.editor && dados.arq === arq, salvo, { timeout: 30000 });
    await p4.evaluate(() => { Object.assign(sim.par, { dt: "1e-05", tfim: "0.05", nome: "pecas_firme", velocidade: "0.05", bancada: "1" }); }); await p4.click("#bt-play");
    await viva(p4, "SW1", "g.classList.contains('mao')", 25000); await p4.reload(); const volta = await viva(p4, "SW1", "g.classList.contains('mao')", 20000); await p4.waitForTimeout(600); let e4 = await doRun();
    ok(volta && e4.arq === salvo && e4.ligado && !e4.erro, `aberto pela lista, recarregar no meio do Run volta nele: ${JSON.stringify(e4)}`);
    // 11. uma rodada nova começa enquanto um pedido da anterior ainda tenta: o que a mão mexeu na nova chega
    const chegou = await p4.evaluate(async () => { const deVerdade = api, r0 = vivosUi.rodada, idos = [];
      api = async (rota, c) => { if (rota !== "editor/vivo") return deVerdade(rota, c); if (c.rodada === "velha") throw new Error("sem rede"); idos.push([c.rodada, c.valor]); return {}; };
      vivosUi.rodada = "velha"; mandaVivo("T1", 1); await new Promise((f) => setTimeout(f, 100)); vivosUi.rodada = "nova"; mandaVivo("T1", 5); await new Promise((f) => setTimeout(f, 900));
      api = deVerdade; vivosUi.rodada = r0; delete vivosUi.mexeu.T1; return JSON.stringify(idos); });
    ok(chegou === '[["nova",5]]', `o valor mexido na rodada nova não se perde na fila da anterior: ${chegou}`);
    // 12. o servidor reiniciou no meio (responde "parada", sem a rodada); e uma rodada ainda no preparo
    await p4.route("**/editor/rodada**", (r) => r.fulfill({ contentType: "application/json", body: '{"estado":"parada","ultimo":null}' }));
    await p4.waitForFunction(() => sim.estado === "parada", null, { timeout: 8000 }); e4 = await doRun(); const hist4 = await p4.evaluate(() => historico.map((h) => JSON.stringify(h)).join(" "));
    ok(/reiniciou no meio/.test(e4.erro) && !/undefined/.test(e4.erro + hist4), `o simulador que reiniciou no meio: "${e4.erro}"`);
    const prep = await p4.evaluate(() => { acompanha({ estado: "preparando" }); clearTimeout(sim.timer); return $("msg").textContent + $("progresso").textContent; }); ok(!/undefined|NaN/.test(prep), `uma rodada no preparo: "${prep.trim()}"`);
    await p4.unroute("**/editor/rodada**"); await p4.evaluate(() => api("editor/parar", {})).catch(() => {});
    // 13. o "repetir os movimentos" some ao abrir outro circuito com o cadeado fechado
    await pg.goto(B + "?modelo=" + encodeURIComponent(salvo)); await pg.waitForFunction(() => dados && dados.folhas && !simulando(), null, { timeout: 30000 });
    const vis = await pg.evaluate(async () => { const j = Object.assign({}, await api("editor/rodada"), { vivos_n: 3, estado: "parada", circuito: undefined }); vivosUi.fechado = null; j.arquivo = j.arquivo || "x"; j.inicio = 1; desenhaVivos(j); const a = $("vivos").hidden;
      await carrega("exemplos/exemplo_controle_pwm.ipes"); return [a, $("vivos").hidden]; });
    ok(!vis[0] && vis[1], `o repetir os movimentos some ao abrir outro com o cadeado fechado: ${vis}`); await cx4.close();
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message.split("\n")[0]); }
  await b.close();
  console.log(falhas ? `${falhas} falha(s) (${n})` : `tudo certo (${n})`);
  process.exit(falhas ? 1 : 0);
})();
