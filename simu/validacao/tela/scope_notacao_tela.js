// a notação matemática no scope (instância de teste 7200 → scope 7202), pedido de Marcelo em 23/10 ("fontes do LaTeX"):
// sempre (Marcelo, 23/10: "sempre marcada"): v_o → v itálico com o "o" subscrito na legenda, no título do painel
// (o clique no título abre a caixa de texto) e no PNG; "saida_x" e as palavras longas ficam como estão
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
// uma gravação própria (a pasta do teste está em MAISIM_SCOPE_PASTAS; apagada no fim)
const PASTA = path.join(__dirname, "..", "tmp_scope_notacao"), RAIZ = path.resolve(__dirname, "../../..");
fs.mkdirSync(PASTA, { recursive: true });
const NPZ = path.join(PASTA, "scope_notacao.npz");
require("child_process").execFileSync(process.env.MAISIM_PYTHON || "python3", ["-c", `import numpy as np, json
t = np.arange(0, 0.01, 1e-4)
meta = {"planta": "gecko-maisim", "rotulo": "notacao", "modelo": "x/circuito_notacao.ipes", "dt": 1e-4, "Ts": 1e-4, "tfim": 0.01, "sinais": [], "acionamentos": [], "media_intervalo": ["i_Lf_a"]}
np.savez(${JSON.stringify(NPZ)}, meta=np.array(json.dumps(meta)), t=t, v_o=np.sin(t), i_Lf_a=np.cos(t), portadora=t)`]);
const URL = PAGINA_URL + "/maisim/scope/?a=" + encodeURIComponent(path.relative(RAIZ, NPZ));
(async () => {
  let b;
  try {
    b = await chromium.launch();
    const ctx = await b.newContext({ viewport: { width: 1300, height: 850 } });
    await ctx.addInitScript(() => { if (!sessionStorage.getItem("ja")) { sessionStorage.setItem("ja", "1");
      localStorage.setItem("maisim-scope-layout-v5:x/circuito_notacao.ipes", JSON.stringify({ itens: [{ titulo: "v_o e i_Lf_a na saida_x", sinais: ["v_o", "i_Lf_a", "portadora"] }] })); } });
    const pg = await ctx.newPage(); const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    const abre = async () => { await pg.goto(URL); await pg.waitForFunction(() => typeof A !== "undefined" && A && A.dados && paineis().some((p) => p.u), null, { timeout: 20000 }); await pg.waitForTimeout(300); };
    const leg = () => pg.evaluate(() => [...paineis()[0].u.root.querySelectorAll(".u-legend .u-series .u-label")].slice(1).map((l) => l.innerHTML));
    const tit = () => pg.evaluate(() => { const c = paineis()[0].el.querySelector(".cab");
      return { input: getComputedStyle(c.querySelector("input.titulo")).display, mat: getComputedStyle(c.querySelector(".titulo-mat")).display, html: c.querySelector(".titulo-mat").innerHTML, txt: c.querySelector(".titulo-mat").textContent }; });
    await abre();
    const l1 = await leg(), t1 = await tit();
    const lt1 = await pg.evaluate(() => [...paineis()[0].u.root.querySelectorAll(".u-legend .u-series .u-label")].slice(1).map((l) => l.textContent));   // o texto, para as mensagens
    ok(/^<span class="mat"><span class="mb">v<\/span><sub>o<\/sub><\/span>$/.test(l1[0]) && /<span class="mb">i<\/span><sub>Lf,a<\/sub>/.test(l1[1]) && l1[2] === "portadora",
      `sempre em notação, a legenda: v_o → v com "o" subscrito, i_Lf_a → i com "Lf,a"; portadora fica (${l1.join(" | ")})`);
    // um sinal da meta.media_intervalo (as perdas do FLOW, do /maisim/simu): a nota na legenda, com a dica; os outros sem
    const dicas = await pg.evaluate(() => [...paineis()[0].u.root.querySelectorAll(".u-legend .u-series .u-label")].slice(1).map((l) => l.title || ""));
    const [nota, dica] = await pg.evaluate(() => [tr("scope.media_intervalo"), tr("scope.t_media_intervalo")]);   // no idioma da página
    ok(l1[1].endsWith(`<span class="nota-media">${nota}</span>`) && /^\(.+\)$/.test(nota) && !/nota-media/.test(l1[0] + l1[2]) && dicas[1] === dica && dica.length > 40 && !dicas[0],
      `o i_Lf_a da meta.media_intervalo: "(média do intervalo)" na legenda e a dica; v_o e portadora sem (${lt1[1]} · ${dicas[1].slice(0, 40)}…)`);
    ok(t1.input === "none" && t1.mat !== "none" && /<sub>o<\/sub>/.test(t1.html) && /<sub>Lf,a<\/sub>/.test(t1.html) && /saida_x/.test(t1.html) && !(await pg.$("#ck-mat")),
      `o título em notação ("saida_x", palavra longa, fica), sem caixa para desligar: ${t1.txt}`);
    await pg.click(".cartao .titulo-mat"); await pg.waitForTimeout(150);
    const ed = await pg.evaluate(() => document.activeElement && document.activeElement.matches("input.titulo"));
    await pg.fill(".cartao input.titulo", "só v_o"); await pg.press(".cartao input.titulo", "Enter"); await pg.click("#paineis", { position: { x: 5, y: 5 } }).catch(() => {}); await pg.waitForTimeout(200);
    const t2 = await tit();
    ok(ed && t2.mat !== "none" && /só <span class="mat">/.test(t2.html), `clicar no título abre a caixa de texto; o título novo volta em notação (${t2.txt})`);
    // a lista do menu Sinais em notação; a busca acha por "v_o" e por "vo"; a tabela da Medição também
    await pg.click(".cartao .b-sinais"); await pg.waitForSelector(".menu");
    const lista = await pg.$$eval(".menu .item label", (ls) => ls.map((l) => l.innerHTML));
    const acha = async (q) => { await pg.fill(".menu input[placeholder^=procurar]", q); await pg.waitForTimeout(100); return pg.$$eval(".menu .item input[type=checkbox]", (is) => is.map((i) => i.dataset.c).join(",")); };
    const a1 = await acha("v_o"), a2 = await acha("vo"); await pg.keyboard.press("Escape"); await pg.keyboard.press("Escape");
    await pg.click(".cartao .b-med"); await pg.waitForSelector(".medicao .med-tab td.nome");
    const tab = await pg.$$eval(".medicao .med-tab td.nome", (ts) => ts.map((t) => t.innerHTML).join(" | "));
    ok(lista.some((h) => /<span class="mb">v<\/span><sub>o<\/sub>/.test(h)) && a1 === "v_o" && a2 === "v_o" && /<sub>o<\/sub>/.test(tab),
      `menu Sinais e tabela da Medição em notação; a busca "v_o" e "vo" acha o v_o (${a1}; ${a2})`);
    const fig = await pg.evaluate(() => { const c = canvasPainel(paineis()[0]); return c.width > 100 && c.height > 100; });
    ok(fig, "o PNG (Salvar figura) sai");
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message.split("\n")[0]}`); }
  finally { if (b) await b.close(); fs.rmSync(PASTA, { recursive: true, force: true }); }
  process.exit(falhas ? 1 : 0);
})();
