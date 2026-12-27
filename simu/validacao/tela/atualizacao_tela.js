// a versão no trilho e a janela da atualização (instância de teste 7200 → 7201; as releases de mentira do config/teste.env):
// "v0.3.0" sob a marca, com o ponto da release nova; a dica "MaiSim 0.3.0 · código-fonte"; o clique abre a janela com a
// 9.9.0, as notas em markdown (sem o link javascript: e sem a imagem), o "git pull" (a versão de programador não baixa), o
// canal teste (a 9.9.1-rc1) e de volta; Depois fecha; em inglês; e a versão no "Sobre e créditos" da página inicial.
// Na versão de programador, com os commits depois da tag e o commit ("0.3.5 +2 (a7dffe1)"; o "+2" também sob a marca)
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const V = fs.readFileSync(path.join(__dirname, "../../../VERSION"), "utf8").trim();
const post = (pg, rota, corpo) => pg.evaluate(([r, c]) => fetch(`/maisim/simu/atualizacao/${r}`, { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(c) }).then((x) => x.json()), [rota, corpo]);
(async () => {
  let b, pg;
  try {
    b = await chromium.launch(); pg = await (await b.newContext({ viewport: { width: 1300, height: 800 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    await pg.goto(PAGINA_URL + "/"); await pg.waitForSelector("#maisim-nav");
    const E = await post(pg, "verificar", {}).then(() => post(pg, "canal", { canal: "estavel" }));
    const VX = `${V}${E.depois ? ` +${E.depois}` : ""}${E.commit ? ` (${E.commit})` : ""}`;   // a versão por extenso
    // o commit só existe rodando de um clone do git (no Windows a suíte roda no MaiSim instalado pelo .exe: sem o .git, sem commit)
    const CLONE = fs.existsSync(path.join(__dirname, "../../../.git"));
    ok(E.tipo === "fonte" && !E.git && (CLONE ? /^[0-9a-f]{7,}$/.test(E.commit || "") : !E.commit && E.depois == null),
       `a versão de programador, sem o Atualizar pelo git no perfil de teste: ${CLONE ? "clone" : "sem o .git"}, commit ${E.commit}, ${E.depois} depois da v${V}`);
    await pg.evaluate(() => window.maisimNav.situacaoVersao());
    await pg.waitForSelector("#maisim-nav .versao:not([hidden])", { timeout: 10000 });
    const r = await pg.evaluate(() => { const v = document.querySelector("#maisim-nav .versao"), m = document.querySelector("#maisim-nav .marca").getBoundingClientRect(), c = v.getBoundingClientRect();
      return { txt: v.textContent, nova: v.classList.contains("novidade"), ponto: getComputedStyle(v.querySelector(".ponto")).display, abaixo: c.top >= m.bottom - 9 && c.bottom < m.bottom + 30, larg: c.width }; });
    ok(r.txt === `v${V.replace("-", "")}${E.depois ? `${V.includes("-") ? " " : ""}+${E.depois}` : ""}` && r.nova && r.ponto === "block" && r.abaixo && r.larg <= 52, `sob a marca: "${r.txt}", com o ponto (${r.ponto}), ${Math.round(r.larg)} px`);
    await pg.hover("#maisim-nav .versao"); await pg.waitForTimeout(700);
    const dica = await pg.evaluate(() => document.getElementById("dica-ui") && document.getElementById("dica-ui").textContent);
    ok(dica && dica.includes(`MaiSim ${VX} · código-fonte`) && dica.includes("9.9.0"), `a dica do MaiSim: "${(dica || "").replace(/\n/g, " / ")}"`);
    await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu .notas strong", { timeout: 10000 });
    const j = await pg.evaluate(() => { const q = (s) => document.querySelector(`#maisim-atu ${s}`);
      const links = [...document.querySelectorAll("#maisim-atu .notas a")].map((a) => [a.textContent, a.getAttribute("href"), a.target]);
      return { h2: q("h2").textContent, sub: q(".sub").textContent, forte: q(".notas strong").textContent, links, img: !!q(".notas img"), fonte: q(".fonte").hidden ? "" : q(".fonte").textContent,
        atualizar: q(".atualizar").hidden, canal: q("select").value, github: q(".github").href }; });
    ok(j.h2 === "MaiSim 9.9.0 disponível" && j.sub.includes(V) && j.forte === "nova", `a janela: "${j.h2}" · "${j.sub}" · as notas em markdown`);
    ok(j.links.some((l) => l[0] === "as notas" && /^https:/.test(l[1]) && l[2] === "_blank") && j.links.some((l) => l[0] === "link ruim" && l[1] === null) && !j.img,
       `as notas seguras: o link https numa aba nova, o javascript: sem href, sem a imagem (${JSON.stringify(j.links)})`);
    ok(/git pull/.test(j.fonte) && j.atualizar && j.canal === "estavel" && /releases\/tag\/v9\.9\.0$/.test(j.github), `a versão de programador: "${j.fonte}" (sem o Atualizar); canal ${j.canal}`);
    await pg.selectOption("#maisim-atu select", "teste");
    await pg.waitForFunction(() => /9\.9\.1-rc1/.test(document.querySelector("#maisim-atu h2").textContent), null, { timeout: 8000 }).catch(() => {});
    const h2t = await pg.textContent("#maisim-atu h2");
    await pg.selectOption("#maisim-atu select", "estavel");
    await pg.waitForFunction(() => /9\.9\.0/.test(document.querySelector("#maisim-atu h2").textContent), null, { timeout: 8000 }).catch(() => {});
    ok(/9\.9\.1-rc1/.test(h2t) && /9\.9\.0/.test(await pg.textContent("#maisim-atu h2")), `o canal teste: "${h2t}"; de volta ao estável`);
    await pg.click("#maisim-atu .depois");
    ok(!(await pg.$("#maisim-atu")), "Depois fecha a janela");
    // a linha da situação (em dia; a atualização em andamento): à vista, não no parágrafo escondido do "git pull"
    await pg.route("**/maisim/simu/atualizacao", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...E, nova: null, verificado: 1, sem_rede: false }) }));
    await pg.evaluate(() => window.maisimNav.situacaoVersao()); await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu"); await pg.waitForTimeout(400);
    const sit = await pg.evaluate(() => { const m = document.querySelector("#maisim-atu .situacao"); return m && m.offsetParent ? m.textContent : null; });
    ok(sit === `O MaiSim ${V} é a versão mais recente neste canal.`, `a situação à vista: "${sit}"`);
    await pg.keyboard.press("Escape"); await pg.unroute("**/maisim/simu/atualizacao"); await pg.evaluate(() => window.maisimNav.situacaoVersao());
    // a procura sozinha: a caixa (marcada no padrão) grava no servidor; desligada e ainda sem procurar, a situação manda usar o
    // Procurar agora; no online, sem a caixa (a versão é a da plataforma)
    await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu .sozinho input");
    const cx = await pg.evaluate(() => { const l = document.querySelector("#maisim-atu .sozinho"); return { vis: !!l.offsetParent, marcada: l.querySelector("input").checked, txt: l.textContent }; });
    ok(cx.vis && cx.marcada && /Procurar versões novas sozinho/.test(cx.txt) && /a cada 6 horas/.test(cx.txt), `a caixa da procura sozinha: marcada, "${cx.txt}"`);
    const servidor = () => pg.evaluate(() => fetch("/maisim/simu/atualizacao", { cache: "no-store" }).then((r) => r.json()).then((e) => e.sozinho));
    // cada clique espera a resposta do próprio pedido: o servidor grava antes de responder, e uma resposta atrasada (a
    // máquina ocupada) chegava depois da situação de mentira logo abaixo e pintava a de verdade por cima dela
    const clicaCaixa = async () => {
      const resposta = pg.waitForResponse((r) => r.url().endsWith("/maisim/simu/atualizacao/sozinho"), { timeout: 15000 });
      await pg.click("#maisim-atu .sozinho input"); await (await resposta).finished(); await pg.waitForTimeout(50);   // (e a página a pinta)
    };
    await clicaCaixa();
    const desligou = await servidor();
    await clicaCaixa();
    ok(desligou === false && await servidor() === true, `desmarcar desliga no servidor (${desligou}); marcar religa`);
    await pg.keyboard.press("Escape");
    await pg.route("**/maisim/simu/atualizacao", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...E, nova: null, verificado: null, sem_rede: false, sozinho: false }) }));
    await pg.evaluate(() => window.maisimNav.situacaoVersao()); await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu"); await pg.waitForTimeout(400);
    const sd = await pg.evaluate(() => ({ sit: document.querySelector("#maisim-atu .situacao").textContent, marcada: document.querySelector("#maisim-atu .sozinho input").checked,
      procurar: !document.querySelector("#maisim-atu .procurar").hidden }));
    ok(sd.sit === "A procura sozinha está desligada: use Procurar agora." && !sd.marcada && sd.procurar, `desligada, antes de procurar: "${sd.sit}", a caixa desmarcada, com o Procurar agora`);
    await pg.keyboard.press("Escape"); await pg.unroute("**/maisim/simu/atualizacao");
    await pg.route("**/maisim/simu/atualizacao", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...E, tipo: "online", git: false, nova: null, verificado: 1, sem_rede: false }) }));
    await pg.evaluate(() => window.maisimNav.situacaoVersao()); await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu"); await pg.waitForTimeout(400);
    ok(await pg.evaluate(() => document.querySelector("#maisim-atu .sozinho").hidden), "no MaiSim online: sem a caixa da procura sozinha");
    await pg.keyboard.press("Escape"); await pg.unroute("**/maisim/simu/atualizacao"); await pg.evaluate(() => window.maisimNav.situacaoVersao());
    // o pacote da Microsoft Store: ela atualiza; sem o Procurar, o canal, a caixa e o Atualizar
    await pg.route("**/maisim/simu/atualizacao", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...E, tipo: "loja", git: false, nova: null, verificado: 1, sem_rede: false }) }));
    await pg.evaluate(() => window.maisimNav.situacaoVersao()); await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu"); await pg.waitForTimeout(400);
    const lj = await pg.evaluate(() => ({ txt: document.querySelector("#maisim-atu").innerText.replace(/\s+/g, " "), sit: document.querySelector("#maisim-atu .situacao").textContent,
      botoes: [...document.querySelectorAll("#maisim-atu button, #maisim-atu select, #maisim-atu input")].filter((x) => x.offsetParent).map((x) => x.className || x.tagName) }));
    ok(/Microsoft Store/.test(lj.sit) && /Windows \(Microsoft Store\)/.test(lj.txt) && lj.botoes.join() === "depois", `o da Microsoft Store: "${lj.txt}", só com o Fechar (${lj.botoes.join()})`);
    await pg.keyboard.press("Escape"); await pg.unroute("**/maisim/simu/atualizacao"); await pg.evaluate(() => window.maisimNav.situacaoVersao());
    // a pasta do ARM (o .tar.gz: o Android, no APK e no Termux) com o nome dela, não "código-fonte"
    await pg.route("**/maisim/simu/atualizacao", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...E, tipo: "pasta", git: false, nova: null, verificado: 1, sem_rede: false }) }));
    await pg.evaluate(() => window.maisimNav.situacaoVersao()); await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu"); await pg.waitForTimeout(400);
    const tp = await pg.textContent("#maisim-atu");
    ok(/Linux ARM \(pasta\)/.test(tp) && !/código-fonte/.test(tp), `a versão pasta do ARM com o nome dela: "${tp.replace(/\s+/g, " ").slice(0, 90)}"`);
    await pg.keyboard.press("Escape"); await pg.unroute("**/maisim/simu/atualizacao"); await pg.evaluate(() => window.maisimNav.situacaoVersao());
    // no "Sobre e créditos" da página inicial
    await pg.click("#bt-creditos"); await pg.waitForFunction(() => /MaiSim/.test(document.getElementById("sobre-versao").textContent), null, { timeout: 8000 }).catch(() => {});
    const sobre = await pg.textContent("#sobre-versao");
    ok(sobre.includes(`MaiSim ${VX} · código-fonte`) && sobre.includes("9.9.0"), `no Sobre e créditos: "${sobre}"`);
    await pg.click("#sobre-versao a"); ok(!!(await pg.waitForSelector("#maisim-atu", { timeout: 5000 }).catch(() => null)), "o link de lá abre a janela da atualização");
    await pg.keyboard.press("Escape");
    // em inglês (o trilho numa página do simu)
    await pg.goto(PAGINA_URL + "/maisim/scope/"); await pg.waitForSelector("#maisim-nav .versao:not([hidden])", { timeout: 15000 });
    await pg.evaluate(() => window.maisimI18n.muda("en")); await pg.waitForTimeout(500);
    const tEn = await pg.getAttribute("#maisim-nav .versao", "aria-label");
    await pg.click("#maisim-nav .versao"); await pg.waitForSelector("#maisim-atu h2");
    await pg.waitForFunction(() => /available/.test(document.querySelector("#maisim-atu h2").textContent), null, { timeout: 8000 }).catch(() => {});
    const en = await pg.evaluate(() => ({ h2: document.querySelector("#maisim-atu h2").textContent, dep: document.querySelector("#maisim-atu .depois").textContent, f: document.querySelector("#maisim-atu .fonte").textContent }));
    ok(/source code/.test(tEn) && en.h2 === "MaiSim 9.9.0 available" && en.dep === "Later" && /developer version/.test(en.f), `em inglês: "${tEn.replace(/\n/g, " / ")}" · "${en.h2}" · ${en.dep}`);
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message.split("\n")[0]}`); }
  finally { if (pg) { await post(pg, "canal", { canal: "estavel" }).catch(() => {}); await post(pg, "sozinho", { sozinho: true }).catch(() => {}); await pg.evaluate(() => window.maisimI18n.muda("pt")).catch(() => {}); } if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
