// o MaiSim dentro da moldura de outro site (a plataforma do MaiSim online: maisim.io com o MaiSim noutro endereço) e o tipo
// "online" (instância de teste 7200): numa moldura de outra origem o trilho aparece (é a página de cima do MaiSim), e o
// rodapé do início diz o jeito de instalação pelo nome, nunca a chave crua "nav.tipo_…"; numa moldura do próprio MaiSim (a
// tela dividida) o trilho continua escondido; com o tipo online, o rodapé diz "MaiSim online", sem o link "atualizações…",
// e a janela da versão explica que a versão é a da plataforma, sem canal, sem Procurar e sem Atualizar; no celular, o
// mesmo ("MaiSim · Online" no topo, sem o botão Atualizar e sem a chave do canal; "Contas de IA" sem o Cursor e com o ícone
// da IA do MaiSim); e em inglês.
const { chromium } = require("playwright");
const http = require("http");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const MAISIM = PAGINA_URL;
const moldura = (src) => `<!doctype html><meta charset="utf-8"><title>moldura</title><body style="margin:0">
  <iframe id="m" src="${src}" style="border:0;width:100vw;height:100vh"></iframe></body>`;
(async () => {
  let b, plat;
  try {
    b = await chromium.launch();
    const ctx = await b.newContext({ viewport: { width: 1300, height: 800 }, locale: "pt-BR" });   // (pt no começo; a troca para en fica)
    await ctx.addInitScript(() => { try { if (!localStorage.getItem("maisim-lingua")) localStorage.setItem("maisim-lingua", "pt"); } catch (e) { /* ok */ } });
    const pg = await ctx.newPage(), erros = [];
    pg.on("pageerror", (e) => erros.push(e.message));
    // um site de outra origem (um servidorzinho em 127.0.0.1, porta livre) com o MaiSim numa moldura, como a plataforma do
    // MaiSim online (uma página de mentira pelo route não serve: o Chrome a trata como pública e não deixa embutir o localhost)
    plat = http.createServer((q, x) => { x.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); x.end(moldura(`${MAISIM}/`)); });
    await new Promise((ok_) => plat.listen(0, "127.0.0.1", ok_));
    await pg.goto(`http://127.0.0.1:${plat.address().port}/`); const fr = () => pg.frame({ url: (u) => u.href.startsWith(MAISIM) });
    await pg.waitForFunction(() => document.getElementById("m").contentWindow && true); await pg.waitForTimeout(500);
    const f = fr(); await f.waitForSelector("#maisim-nav", { timeout: 15000 }).catch(() => {});
    ok(!!(await f.$("#maisim-nav")), "numa moldura de outro site: o trilho do MaiSim aparece");
    const rodape = async (fx) => {   // (o texto da abertura anterior fica: limpa antes, para não ler o velho)
      await fx.evaluate(() => { document.getElementById("sobre-versao").textContent = ""; }); await fx.click("#bt-creditos"); await fx.waitForFunction(() => /MaiSim/.test(document.getElementById("sobre-versao").textContent), null, { timeout: 8000 }).catch(() => {});
      const t = await fx.textContent("#sobre-versao"); const link = await fx.$("#sobre-versao a"); await fx.click("#bt-creditos"); return { t, link: !!link }; };
    let r = await rodape(f);
    ok(/MaiSim \d/.test(r.t) && !/nav\./.test(r.t) && r.link, `o rodapé com o jeito pelo nome (nada de nav.tipo_…): "${r.t}"`);
    // o tipo online: o rodapé, a janela da versão
    const E = await f.evaluate(() => fetch("/maisim/simu/atualizacao").then((x) => x.json()));
    await pg.route("**/maisim/simu/atualizacao", (x) => x.fulfill({ contentType: "application/json", body: JSON.stringify({ ...E, tipo: "online", git: false, nova: null, verificado: 1, sem_rede: false, aplicando: null }) }));
    r = await rodape(f);
    ok(r.t.includes("MaiSim online") && !r.link && !/nav\./.test(r.t), `online: o rodapé "${r.t}", sem o link de atualizações`);
    await f.evaluate(() => window.maisimNav.situacaoVersao()); await f.click("#maisim-nav .versao"); await f.waitForSelector("#maisim-atu"); await f.waitForTimeout(400);
    const j = await f.evaluate(() => { const q = (s) => document.querySelector(`#maisim-atu ${s}`), vis = (e) => !!(e && e.offsetParent);
      return { sit: q(".situacao").textContent, sub: q(".sub").textContent, canal: vis(q("select")), procurar: vis(q(".procurar")), atualizar: vis(q(".atualizar")) }; });
    ok(/versão é a da plataforma/.test(j.sit) && /MaiSim online/.test(j.sub) && !j.canal && !j.procurar && !j.atualizar,
       `online: a janela da versão "${j.sit}" · "${j.sub}" (canal ${j.canal}, Procurar ${j.procurar}, Atualizar ${j.atualizar})`);
    await f.evaluate(() => window.maisimI18n.muda("en")); await pg.waitForTimeout(2500);   // (o início recarrega no idioma novo)
    const fe = fr(); await fe.waitForFunction(() => document.documentElement.lang.startsWith("en") && window.maisimNav, null, { timeout: 15000 }).catch(() => {});
    await fe.evaluate(() => window.maisimNav.situacaoVersao()); await fe.click("#maisim-nav .versao"); await fe.waitForSelector("#maisim-atu"); await fe.waitForTimeout(400);
    const en = await fe.textContent("#maisim-atu .situacao");
    ok(/the platform's/.test(en), `online, em inglês: "${en}"`);
    await fe.evaluate(() => window.maisimI18n.muda("pt")); await pg.waitForTimeout(500);
    // uma moldura do próprio MaiSim (mesma origem, como a tela dividida): o trilho fica só na página de cima
    await pg.route(`${MAISIM}/moldura-teste.html`, (x) => x.fulfill({ contentType: "text/html", body: moldura(`${MAISIM}/maisim/scope/`) }));
    await pg.goto(`${MAISIM}/moldura-teste.html`); await pg.waitForTimeout(2500);
    const dentro = pg.frame({ url: (u) => u.pathname.startsWith("/maisim/scope") });
    ok(dentro && !(await dentro.$("#maisim-nav")), "numa moldura do próprio MaiSim (tela dividida): sem o trilho dentro");
    // no celular, o tipo online: a versão da plataforma, sem o Atualizar e sem a chave do canal
    const cel = await b.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true, locale: "pt-BR" });
    await cel.addInitScript(() => { try { localStorage.setItem("maisim-lingua", "pt"); } catch (e) { /* ok */ } });
    const pc = await cel.newPage(); pc.on("pageerror", (e) => erros.push(e.message));
    await pc.route("**/maisim/simu/atualizacao", (x) => x.fulfill({ contentType: "application/json", body: JSON.stringify({ ...E, tipo: "online", git: false, nova: null, verificado: 1, sem_rede: false, aplicando: null }) }));
    await pc.goto(`${MAISIM}/movel.html`, { waitUntil: "load" });
    await pc.waitForFunction(() => /MaiSim \d/.test(document.getElementById("atu-v").textContent), null, { timeout: 8000 }).catch(() => {});
    const s = await pc.locator("#atu-s").textContent();
    const tit = await pc.locator("#titulo").textContent();
    ok(/MaiSim online/.test(s) && /plataforma/.test(s) && !(await pc.locator("#atu-bt").isVisible()) && !(await pc.locator("#atu-canal").isVisible()) && tit === "MaiSim · Online",
       `no celular, online: "${tit}" · "${s}", sem o botão Atualizar e sem a chave do canal`);
    const contas = await pc.locator("#contas-d").textContent(), icone = await pc.locator("#contas .ic svg").innerHTML();
    ok(contas === "Claude · DeepSeek" && icone.includes("M13.6 8V14.4"), `no celular, online: "Contas de IA" sem o Cursor ("${contas}") e com o ícone da IA do MaiSim (o diodo no balão)`);
    await cel.close();
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message.split("\n")[0]}`); }
  finally { if (b) await b.close(); if (plat) plat.close(); }
  process.exit(falhas ? 1 : 0);
})();
