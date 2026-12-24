// a IA no pé do trilho (instância de teste 7200 → 7201), pedido de Marcelo em 23/10: o ícone com a situação (a bolinha verde
// e "IA: Claude conectado" quando alguma IA está conectada; "nenhuma conectada" sem); o clique, de outra página, abre a
// janela das contas por cima dela (sem ir ao editor); no simu, abre a janela na hora, sem trocar de página
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path"), { execSync } = require("child_process");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const ENV = require("./_servidor.js").ambiente();   // as pastas do simulador de teste (Linux: o /proc dele; Windows: o perfil)
const { PAGINA_URL } = require("./_servidor.js");
const CONF = ENV.MAISIM_CLAUDE_DIR, LOGADO = path.join(CONF, "falso_logado");
const situacao = (pg) => pg.evaluate(() => { const a = document.querySelector("#maisim-nav .item.ia"); return { rot: a.dataset.rotulo, verde: a.classList.contains("conectada") }; });
(async () => {
  let b;
  try {
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1300, height: 800 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    fs.rmSync(LOGADO, { force: true });
    await pg.goto(PAGINA_URL + "/"); await pg.waitForSelector("#maisim-nav .item.ia");
    await pg.waitForFunction(() => /IA: /.test(document.querySelector("#maisim-nav .item.ia").dataset.rotulo), null, { timeout: 15000 });
    const s0 = await situacao(pg);
    fs.mkdirSync(CONF, { recursive: true }); fs.writeFileSync(LOGADO, "");                     // o Claude de mentira conectado
    await pg.reload(); await pg.waitForFunction(() => document.querySelector("#maisim-nav .item.ia.conectada"), null, { timeout: 15000 }).catch(() => {});
    const s1 = await situacao(pg);
    ok(!s0.verde && /nenhuma conectada/.test(s0.rot) && s1.verde && /Claude conectado/.test(s1.rot), `a situação: "${s0.rot}" → "${s1.rot}" (com a bolinha verde)`);
    // (13/12: de outra página, a janela abre por cima dela, num quadro, sem ir ao editor: janela_na_pagina_tela)
    await pg.click("#maisim-nav .item.ia");
    const quadro = await pg.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).then(() => true, () => false);
    const fq = pg.frames().find((f) => /\/maisim\/simu\/\?vista=contas/.test(f.url()));
    const modal = fq ? await fq.waitForSelector(".modal.cla", { timeout: 15000 }).then(() => true, () => false) : false;
    ok(quadro && modal && pg.url() === PAGINA_URL + "/", `da página inicial: a janela das contas por cima dela, sem ir ao editor (${pg.url()})`);
    if (fq) await fq.click(".modal.cla .m-ok").catch(() => {});
    await pg.waitForFunction(() => !document.getElementById("maisim-janela"), null, { timeout: 5000 }).catch(() => {});
    await pg.goto(PAGINA_URL + "/maisim/simu/"); await pg.waitForFunction(() => typeof dados !== "undefined" && dados, null, { timeout: 30000 }).catch(() => {});
    await pg.waitForSelector("#maisim-nav .item.ia"); await pg.waitForTimeout(500);
    const antes = pg.url(); await pg.click("#maisim-nav .item.ia");
    const modal2 = await pg.waitForSelector(".modal.cla", { timeout: 10000 }).then(() => true).catch(() => false);
    ok(modal2 && pg.url() === antes, "no simu: a janela abre na hora, sem trocar de página");
    // um login que sai (ou entra) noutra aba: o simu avisa (maisim-ia-logados) e a bolinha das outras abas muda na hora
    const H = await pg.context().newPage(); await H.goto(PAGINA_URL + "/");
    await H.waitForFunction(() => document.querySelector("#maisim-nav .item.ia.conectada"), null, { timeout: 15000 }).catch(() => {});
    fs.rmSync(LOGADO, { force: true });
    await pg.evaluate(() => avisaTrilho([]));                                                     // o que o simu faz ao ver o login sair
    const saiu = await H.waitForFunction(() => !document.querySelector("#maisim-nav .item.ia.conectada"), null, { timeout: 8000 }).then(() => true).catch(() => false);
    ok(saiu && /nenhuma conectada/.test((await situacao(H)).rot), `login saiu: a outra aba muda na hora ("${(await situacao(H)).rot}")`);
    // a outra aba escondida quando o login muda: muda ao voltar a ela (sem esperar os 2 min)
    fs.writeFileSync(LOGADO, "");
    await H.evaluate(() => { Object.defineProperty(document, "hidden", { configurable: true, get: () => true }); });
    await pg.evaluate(() => avisaTrilho(["Claude"])); await H.waitForTimeout(1000);
    const escondida = (await situacao(H)).verde;
    await H.evaluate(() => { Object.defineProperty(document, "hidden", { configurable: true, get: () => false }); document.dispatchEvent(new Event("visibilitychange")); });
    const voltou = await H.waitForFunction(() => document.querySelector("#maisim-nav .item.ia.conectada"), null, { timeout: 8000 }).then(() => true).catch(() => false);
    ok(!escondida && voltou, `login entrou com a outra aba escondida: muda quando ela volta (escondida: ${escondida ? "verde" : "sem verde"}; voltou: ${voltou ? "verde" : "sem verde"})`);
    // a janela à parte (janela=1, sem o trilho à vista) não pergunta a situação da IA
    const J = await pg.context().newPage(); let pedidos = 0;
    J.on("request", (r) => { if (/\/claude\/(estado|ias)/.test(r.url())) pedidos++; });
    await J.goto(PAGINA_URL + "/maisim/scope/?janela=1"); await J.waitForTimeout(1500);
    await J.evaluate(() => { localStorage.setItem("maisim-ia-logados", "x" + Date.now()); window.maisimNav.situacaoIA(true); }); await J.waitForTimeout(1500);
    ok(pedidos === 0, `a janela à parte não pergunta a situação da IA (${pedidos} pedidos)`);
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message.split("\n")[0]}`); }
  finally { fs.rmSync(LOGADO, { force: true }); if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
