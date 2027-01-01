// instância de teste (7200 → 7201): um arquivo do editor de código que não vem na primeira vez (a conexão caiu por um instante). A página tenta
// de novo e abre o editor; se não vier mesmo, fica a caixa de texto simples, com o código e o aviso. No painel Controle e na página Script
const { chromium } = require("playwright");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const CASOS = [["o arquivo principal cai uma vez", /vs\/editor\/editor\.main\.js/, 1, true], ["o carregador cai uma vez", /vs\/loader\.js/, 1, true], ["o arquivo principal não vem nunca", /vs\/editor\/editor\.main\.js/, 99, false]];
(async () => {
  let b;
  try {
    b = await chromium.launch();
    const abre = async (arq, vezes, url, pronto) => {
      const c = await b.newContext({ viewport: { width: 1600, height: 950 } }), pg = await c.newPage(), erros = []; let n = 0; pg.on("pageerror", (e) => erros.push(e.message));
      await c.route(arq, (q) => (n++ < vezes ? q.abort("connectionrefused") : q.continue()));
      await pg.goto(PAGINA_URL + url); const r = await pronto(pg); const caiu = Math.min(n, vezes); await c.close(); return { ...r, caiu, erros: erros.length };
    };
    const painel = async (pg) => {
      for (let k = 0; k < 75 && !(await pg.evaluate(() => typeof dados !== "undefined" && dados && dados.editor)); k++) { if (await pg.$(".modal-fundo .m-ok")) await pg.click(".modal .m-ok"); await pg.waitForTimeout(400); }
      await pg.evaluate(() => mostraDoca("controle")); await pg.waitForFunction(() => ctl.carregado && (ctl.editor || ctl.texto), null, { timeout: 40000 });
      return pg.evaluate(() => ({ editor: !!ctl.editor, codigo: /def passo/.test(codigoAtual()), aviso: $("ctl-saida").textContent }));
    };
    const script = async (pg) => { await pg.waitForSelector("#editor .monaco-editor, #editor textarea", { timeout: 40000 }); return { editor: await pg.locator("#editor .monaco-editor").count() > 0, codigo: true, aviso: "caixa de texto" }; };
    for (const [nome, arq, vezes, quer] of CASOS) {
      for (const [onde, url, pronto] of [["painel Controle", "/maisim/simu/", painel], ["página Script", "/maisim/simu/script", script]]) {
        const r = await abre(arq, vezes, url, pronto);
        ok(r.caiu >= 1 && r.editor === quer && r.codigo && !r.erros && (quer || /caixa de texto/.test(r.aviso)), `${onde}, ${nome}: ${r.editor ? "o editor abre" : "a caixa de texto, com o código"}`);
      }
    }
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
