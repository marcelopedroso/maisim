// recarregar a página com uma simulação andando (instância de teste 7200 → simu 7201, scope 7202; Marcelo, 24/12: "quando eu
// atualizo a página rodando ele não volta o osciloscópio, tenho que pausar e recomeçar"): o servidor já diz o arquivo da rodada
// quando ela começa, mas ele só é gravado no fim; a página abria o Scope nele e ficava em "arquivo inválido". Confere o Scope
// ao recarregar com a rodada andando, pausada, ainda no preparo (também a que é recusada) e logo depois do fim; o celular aberto
// no meio da rodada, o circuito reaberto e outro circuito; e outra janela, com o Scope numa gravação, quando uma rodada começa.
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const { execFileSync } = require("child_process");
const { caminho } = require("./_edicao");
const { ambiente, PAGINA_URL } = require("./_servidor");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const B = PAGINA_URL, S = B + "/maisim/simu/", NOME = "scope_recarregar_tela", SM = path.resolve(__dirname, "../../..");
const pede = async (rota, corpo) => { const r = await fetch(S + rota, corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) }), j = await r.json();
  if (!r.ok) throw new Error(`${rota}: ${j.erro}`); return j; };
// o simulador de teste não publica as rodadas em Scope nenhum (config/teste.env), e aqui é o Scope ao vivo que se confere: ele
// sobe de novo publicando no da instância, e volta ao de sempre no fim. Numa instância que já publica, fica como está
const reinicia = (extra) => execFileSync(process.env.MAISIM_PYTHON || "python3", [path.resolve(__dirname, "../reinicia.py")], { stdio: "ignore", env: { ...process.env, MAISIM_TESTE_EXTRA: extra } });
const RODADA = /\/editor\/rodada(\?|$)/;                // a pergunta da página, com ou sem ?vista=
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const ate = async (estados, ms = 60000) => { const fim = Date.now() + ms; let j; do { j = await pede("editor/rodada"); if (estados.includes(j.estado)) return j; await espera(100); } while (Date.now() < fim); throw new Error(`a rodada ficou em ${j.estado} ${j.erro || ""}`); };
(async () => {
  let b, arq = null, volta = false; const pastas = new Set();
  const roda = async (dt, tfim, amostras) => { const j = await pede("editor/rodar", { dt, tfim, nome: NOME, amostras }); pastas.add(path.dirname(path.resolve(SM, j.arquivo))); return j; };
  try {
    const amb = ambiente(); if (amb.MAISIM_PUBLICA_SCOPE === "nenhum") { volta = true; reinicia(`MAISIM_PUBLICA_SCOPE=http://127.0.0.1:${amb.MAISIM_PORTA_SCOPE}`); }
    await pede("editor/novo", { modo: "descartar" });
    const cmd = (op, ...args) => pede("editor/cmd", { op, args }), fio = (...cantos) => pede("editor/fio", { acao: "novo", cantos, dom: "LK", folhas: ["0"] });
    await cmd("CREATE", "U.1", 4, 11, "U"); await cmd("CREATE", "R.1", 24, 11, "R"); await fio([4, 9], [4, 6], [24, 6], [24, 9]); await fio([4, 13], [4, 16], [24, 16], [24, 13]);
    await cmd("CREATE", "SIGNAL.1", 10, 30, "SIGNAL"); await cmd("OUTNODE", "SIGNAL.1", 0, "v");
    for (const [p, v] of [["type", 402], ["amplMAX", 1], ["offset", 0], ["f", 60], ["phase", 0]]) await cmd("SETP", "SIGNAL.1", p, v);
    await pede("editor/controle", { controle: { ativo: false, Ts: 1e-4, atuacoes: [], parametros: [], acionamentos: [], controladores: [] } });
    arq = (await pede("editor/salvar", { nome: NOME, pasta: "circuitos", sobrescrever: true })).salvo;
    await roda("1e-6", "0.02", "2000"); const velha = await ate(["fim"]);             // a de antes: a que o Scope não pode mostrar no lugar da que anda
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1500, height: 850 }, locale: "pt-BR" })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    // a página aberta (ou recarregada) e o Scope pedido no botão dele, como quem usa; e o que ele mostra
    const abre = async (nova) => {
      if (nova) await pg.goto(S + "?modelo=" + encodeURIComponent(caminho(arq))); else await pg.reload();
      await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].elementos.length === 3, null, { timeout: 60000 }); await pg.waitForTimeout(500);
      if (!(await pg.evaluate(() => col.scope))) await pg.click("#bt-scope");
    };
    const noScope = async (quadro, seletor) => { const h = await quadro.waitForSelector(seletor, { state: "attached" }), f = await h.contentFrame(); await f.waitForLoadState("load").catch(() => {}); return f; };
    const le = (f) => f.evaluate(() => { const t = typeof A !== "undefined" && A && A.dados && A.dados.t || []; return { modo: typeof modo !== "undefined" ? modo : "", n: t.length, t: t.length ? t[t.length - 1] : 0, v: (typeof A !== "undefined" && A && A.dados && A.dados.v || []).length,
      desenhado: typeof paineis === "function" && paineis().some((p) => p.u && p.sinais.includes("v")), diz: document.getElementById("status").textContent, a: new URLSearchParams(location.search).get("a") }; }).catch((e) => ({ erro: e.message }));
    const comSinais = async (f, ms = 15000) => { const fim = Date.now() + ms; let q; do { q = await le(f); if (q.n && q.v && q.desenhado) break; await espera(200); } while (Date.now() < fim); return q; };
    // 1. andando (10 s a 10 ns: dura bem mais que o teste, que a para no fim)
    const longa = await roda("1e-8", "10", "20000"); await ate(["rodando"]); await abre(true);
    let f = await noScope(pg, "#if-scope"), q = await comSinais(f); await espera(1200); let q2 = await le(f);
    ok(q.modo === "vivo" && q.v && q.desenhado && !q.a, `aberta com a rodada andando: o Scope ao vivo, com os sinais (${JSON.stringify(q)})`);
    ok(q2.t > q.t, `e eles seguem chegando (${q.t} → ${q2.t} s)`);
    await abre(false); f = await noScope(pg, "#if-scope"); q = await comSinais(f); await espera(1200); q2 = await le(f);
    ok(q.modo === "vivo" && q.desenhado && q2.t > q.t, `recarregada: também (${JSON.stringify(q)} → ${q2.t} s)`);
    // 2. pausada
    await pede("editor/pausar", {}); const p = await ate(["pausada"]); await abre(false); f = await noScope(pg, "#if-scope"); q = await comSinais(f);
    ok(q.modo === "vivo" && q.desenhado && q.t > 0 && q.t <= p.t + 0.02, `recarregada com ela pausada: os sinais até a pausa (${JSON.stringify(q)}, parada em ${p.t} s)`);
    // 3. no preparo (dura um instante: a primeira resposta é feita aqui, com o arquivo da rodada de antes, como o servidor diz)
    let vez = 0; await pg.route(RODADA, (r) => vez++ ? r.continue() : r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...velha, estado: "preparando" }) }));
    await pede("editor/continuar", {}); await abre(false); f = await noScope(pg, "#if-scope"); q = await comSinais(f); await pg.waitForFunction(() => sim.estado === "rodando", null, { timeout: 10000 }).catch(() => {});
    const st = await pg.evaluate(() => sim.estado); ok(vez > 1 && st === "rodando" && q.modo === "vivo" && q.desenhado, `recarregada no preparo: a página acompanha a rodada e o Scope vem ao vivo (${st}, ${JSON.stringify(q)})`);
    await pg.unroute(RODADA);
    // 4. o celular aberto no meio da rodada: a aba Scope mostra a que anda, não a última gravada
    const cel = await (await b.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true, locale: "pt-BR" })).newPage(); cel.on("pageerror", (e) => erros.push("celular: " + e.message));
    await cel.goto(B + "/movel.html", { waitUntil: "load" }); await cel.waitForSelector("#aberto-bt", { state: "visible", timeout: 20000 }); await cel.tap("#aberto-bt");
    await cel.waitForFunction(() => !document.getElementById("prog").hidden, null, { timeout: 60000 }).catch(() => {}); await cel.waitForTimeout(1500); await cel.tap('.aba[data-tab="scope"]');
    f = await noScope(cel, "#f-scope"); q = await comSinais(f); await espera(1200); q2 = await le(f);
    ok(q.modo === "vivo" && !q.a && q2.t > q.t, `no celular, aberto no meio da rodada: a aba Scope ao vivo (${JSON.stringify(q)} → ${q2.t} s)`);
    // aberto outra vez pelo Início, com ela ainda andando: a aba Scope volta ao vivo
    await cel.tap('.aba[data-tab="inicio"]'); await cel.evaluate(() => { document.getElementById("prog").hidden = true; document.getElementById("aberto-bt").onclick(); });
    await cel.waitForFunction(() => !document.getElementById("prog").hidden, null, { timeout: 60000 }).catch(() => {}); await cel.waitForTimeout(1500); await cel.tap('.aba[data-tab="scope"]');
    f = await noScope(cel, "#f-scope"); q = await comSinais(f); await espera(1200); q2 = await le(f);
    ok(q.modo === "vivo" && !q.a && q2.t > q.t, `no celular, o circuito aberto de novo: também (${JSON.stringify(q)} → ${q2.t} s)`);
    // com outro circuito aberto, a rodada que anda não é dele: a aba Scope não a mostra (a resposta do servidor, com outro nome)
    // (a página ainda aberta já tem de estar recebendo o outro nome: uma resposta pedida antes, com o nome deste, chegava depois do toque e deixava a aba ao vivo)
    let comOutro = 0; await cel.route(RODADA, async (r) => { const x = await r.fetch(); await r.fulfill({ response: x, body: JSON.stringify({ ...(await x.json()), circuito: "/outro/lugar/outro.ipes" }) }); comOutro++; });
    for (const fim = Date.now() + 15000; comOutro < 2 && Date.now() < fim;) await espera(50);
    await cel.tap('.aba[data-tab="inicio"]'); await cel.evaluate(() => { document.getElementById("prog").hidden = true; document.getElementById("aberto-bt").onclick(); });
    await cel.waitForFunction(() => !document.getElementById("prog").hidden, null, { timeout: 60000 }).catch(() => {}); await cel.tap('.aba[data-tab="scope"]');
    const t0 = Date.now(); await cel.waitForFunction(() => /[?&]a=/.test(document.getElementById("f-scope").getAttribute("src") || ""), null, { timeout: 20000 }).catch(() => {}); await cel.waitForTimeout(1500);   // (e segue nela: as respostas seguintes não a trocam)
    const deOutro = await cel.evaluate(() => ({ src: document.getElementById("f-scope").getAttribute("src"), prog: !document.getElementById("prog").hidden }));
    ok(deOutro.prog && /[?&]a=/.test(deOutro.src || ""), `no celular, com a rodada de outro circuito: a última gravada deste, e não a dela (${JSON.stringify(deOutro)}, em ${Date.now() - t0} ms)`);
    await cel.unrouteAll({ behavior: "ignoreErrors" }); await cel.close();   // (uma resposta ainda no meio, com a página fechada, derrubava o teste no fim)
    // 5. logo depois do fim: o arquivo dela
    await pede("editor/parar", {}); await ate(["parada", "fim"]); await abre(false); f = await noScope(pg, "#if-scope"); q = await comSinais(f);
    ok(q.a && path.basename(path.dirname(q.a)) === path.basename(path.dirname(longa.arquivo)) && q.desenhado, `recarregada depois do fim: a gravação dela (${JSON.stringify(q)})`);
    // 6. aberta no preparo de uma rodada que é recusada (volta a de antes): nada de "undefined" nem de fim de rodada na mensagem
    const fim = await pede("editor/rodada"); vez = 0;
    await pg.route(RODADA, (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify(vez++ < 3 ? { estado: "preparando" } : fim) }));
    await pg.addInitScript(() => { window.disse = []; const olha = () => { const m = document.getElementById("msg"); if (!m) return setTimeout(olha, 5); new MutationObserver(() => window.disse.push(m.textContent)).observe(m, { childList: true, characterData: true, subtree: true }); }; olha();
      window.oRun = []; setInterval(() => { try { window.oRun.push([sim.estado, document.getElementById("bt-run").disabled]); } catch (e) { /* a página ainda abre */ } }, 40); });
    await abre(false); await pg.waitForFunction((e) => sim.estado === e, fim.estado, { timeout: 10000 }).catch(() => {}); await pg.waitForTimeout(600);
    const calada = await pg.evaluate(() => ({ estado: sim.estado, ultimo: sim.ultimo, disse: window.disse, play: !$("bt-play").disabled, runPreso: window.oRun.some(([e, d]) => e === "preparando" && d), runLivre: !$("bt-run").disabled }));
    ok(vez > 3 && calada.estado === fim.estado && calada.ultimo === fim.arquivo && calada.play && !calada.disse.some((m) => /undefined|simulando|amostras|parada/i.test(m)), `aberta no preparo de uma rodada recusada: espera calada (${JSON.stringify(calada)})`);
    ok(calada.runPreso && calada.runLivre, `e o botão Run fica travado no preparo e livre depois (${calada.runPreso}, ${calada.runLivre})`);
    await pg.unroute(RODADA);
    // 7. outra janela começa uma rodada: o Scope desta, parado na gravação, passa para ela
    await abre(false); f = await noScope(pg, "#if-scope"); q = await comSinais(f);
    const outra = await pg.context().newPage(); outra.on("pageerror", (e) => erros.push("outra janela: " + e.message)); await outra.goto(S + "?modelo=" + encodeURIComponent(caminho(arq)));
    await outra.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].elementos.length === 3, null, { timeout: 60000 }); await outra.waitForTimeout(500);
    const dela = await outra.evaluate(async (nome) => { const j = await api("editor/rodar", { dt: "1e-8", tfim: "10", nome, amostras: "20000" }); acompanha(j); return j.arquivo; }, NOME); pastas.add(path.dirname(path.resolve(SM, dela)));
    // (o src muda antes da página do Scope: lida logo, ela ainda era a da gravação)
    await pg.waitForFunction(() => { const s = document.getElementById("if-scope"), w = s.contentWindow; return sim.estado === "rodando" && !/[?&]a=/.test(s.src) && !/[?&]a=/.test(w.location.search) && w.document.readyState === "complete"; }, null, { timeout: 15000 }).catch(() => {}); f = await noScope(pg, "#if-scope"); q2 = await comSinais(f);
    ok(q.a && q2.modo === "vivo" && !q2.a && q2.desenhado, `outra janela começou uma rodada: o Scope desta passa para ela (${JSON.stringify(q2)})`);
    await outra.close();
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); }
  try { if (["rodando", "pausada"].includes((await pede("editor/rodada")).estado)) { await pede("editor/parar", {}); await ate(["parada", "fim", "erro"]); } } catch (e) { /* ok */ }
  try { if (arq) { await pede("editor/fechar", { modo: "descartar" }); await pede("editor/apagar_arquivo", { arq, de_vez: true }); } } catch (e) { /* ok */ }
  for (const d of pastas) if (path.basename(d).endsWith("_" + NOME)) fs.rmSync(d, { recursive: true, force: true });   // as rodadas feitas aqui
  if (b) await b.close();
  if (volta) try { reinicia(""); } catch (e) { ok(false, "o simulador de teste não voltou: " + e.message); }
  console.log(falhas ? `${falhas} falha(s)` : "OK: tudo certo");
  process.exit(falhas ? 1 : 0);
})();
