// a conta MaiSim no desktop (instância de teste 7201, com um maisim.io de mentira na 7207, o MAISIM_CONTA_URL do perfil de
// teste): o botão da nuvem no cabeçalho; a janela explica e tem "Entrar com a conta MaiSim"; Entrar mostra o código e o link
// de maisim.io/dispositivo (com Copiar); aprovado lá, a janela passa sozinha a "Conectado como …", com o plano e o espaço, e
// o botão ganha a bolinha verde; Sair (com a confirmação) desliga a chave no maisim.io; desconectado em Minha conta, a
// janela avisa. A chave do aparelho nunca chega à página. Em inglês também.
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const ENV = require("./_servidor.js").ambiente();
const { PAGINA_URL, SIMU_URL, PERFIL } = require("./_servidor.js");
const CONTA = PERFIL.MAISIM_CONTA_URL;   // o maisim.io de mentira (http://127.0.0.1:<porta>), que este teste sobe
if (ENV.MAISIM_CONTA_URL !== CONTA) { console.log(`FALHA suba o servidor de teste (o perfil de teste põe MAISIM_CONTA_URL em ${CONTA})`); process.exit(1); }
const ARQ = path.join(ENV.MAISIM_DADOS, ".nuvem", "conta.json");
const CHAVE = "msk_" + "chaveDeMentira0123456789abcdefXYZ";
fs.rmSync(ARQ, { force: true });

// o maisim.io de mentira: o código do aparelho, a chave, quem é, sair
const falso = { pedidos: {}, chaves: {}, n: 0 };
const srv = http.createServer((req, res) => {
  let b = ""; req.on("data", (c) => { b += c; }); req.on("end", () => {
    const corpo = b ? JSON.parse(b) : {}, chave = (req.headers.authorization || "").replace(/^Bearer /, "");
    const r = (st, d) => { res.writeHead(st, { "Content-Type": "application/json" }); res.end(JSON.stringify(d)); };
    if (req.url === "/api/v1/aparelho/codigo") {
      falso.n++; const seg = `msd_segredo${falso.n}`, cod = falso.n % 2 ? "BKJS-JVXF" : "LMNP-QRST";
      falso.pedidos[seg] = { cod, nome: corpo.nome, ok: false };
      return r(200, { codigo_aparelho: seg, codigo: cod, endereco: CONTA + "/dispositivo", endereco_completo: `${CONTA}/dispositivo?codigo=${cod}`, intervalo: 2, expira_em: 900 });
    }
    if (req.url === "/api/v1/aparelho/chave") {
      const p = falso.pedidos[corpo.codigo_aparelho]; if (!p) return r(400, { erro: "codigo_invalido" });
      if (!p.ok) return r(202, { estado: "aguardando" });
      if (p.saiu) return r(410, { erro: "expirado" });
      p.saiu = true; falso.chaves[CHAVE] = p.nome; return r(200, { estado: "pronto", chave: CHAVE, aparelho: p.nome });
    }
    if (!falso.chaves[chave]) return r(401, { erro: "chave_invalida" });
    if (req.url === "/api/v1/eu") return r(200, { email: "ana@exemplo.com", plano: "estudante", aparelho: falso.chaves[chave], usado: 2.4 * 2 ** 30, limite: 10 * 2 ** 30, so_leitura: false });
    if (req.url === "/api/v1/aparelho/sair") { delete falso.chaves[chave]; return r(200, { ok: true }); }
    return r(404, { erro: "nao_achado" });
  });
});
const aprova = () => { for (const p of Object.values(falso.pedidos)) p.ok = true; };

(async () => {
  let b;
  await new Promise((ok2) => srv.listen(Number(new URL(CONTA).port), "127.0.0.1", ok2));
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 900 }, colorScheme: "light" }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const respostas = []; pg.on("response", async (r) => { if (/\/conta\//.test(r.url())) { try { respostas.push(await r.text()); } catch (e) { /* ok */ } } });
    await pg.goto(SIMU_URL + "/maisim/simu/");
    await pg.waitForFunction(() => typeof conta !== "undefined" && conta.estado, null, { timeout: 30000 });
    const bt = () => pg.evaluate(() => { const x = $("bt-conta"); return { visivel: !x.hidden && getComputedStyle(x).display !== "none", logado: x.classList.contains("logado"), andamento: x.classList.contains("andamento"), titulo: x.title }; });
    const b0 = await bt();
    ok(b0.visivel && !b0.logado && /entrar para guardar/.test(b0.titulo), `o botão da nuvem no cabeçalho, sem conta ("${b0.titulo}")`);

    await pg.click("#bt-conta"); await pg.waitForSelector("#conta-entrar");
    const j0 = await pg.evaluate(() => conta.janela.innerText);
    ok(/Conta MaiSim/.test(j0) && /maisim\.cloud/.test(j0) && /nunca vê a sua senha/.test(j0), "a janela explica a conta e o login pelo navegador");
    await (await pg.$(".modal.conta")).screenshot({ path: "conta_entrar.png" });

    await pg.click("#conta-entrar"); await pg.waitForSelector("#conta-codigo");
    const j1 = await pg.evaluate(() => ({ cod: $("conta-codigo").textContent, href: $("conta-link").href, link: $("conta-link").textContent, alvo: $("conta-link").target, txt: conta.janela.innerText }));
    ok(j1.cod === "BKJS-JVXF" && j1.href === CONTA + "/dispositivo?codigo=BKJS-JVXF" && j1.alvo === "_blank" && j1.link === "Abrir a página para aprovar ↗" && (j1.txt || "").includes("Prefere aprovar pelo celular? Abra " + CONTA.replace(/^https?:\/\//, "") + "/dispositivo"),
      `Entrar: o código e o link da página de aprovar (${j1.cod}, ${j1.href})`);
    ok(/Esperando a aprovação/.test(j1.txt) && /aparece como/.test(j1.txt) && falso.pedidos.msd_segredo1.nome.length > 3, "esperando, com o nome deste computador (o mesmo que o maisim.io recebeu)");
    ok((await bt()).andamento, "o botão: a bolinha laranja enquanto espera");
    await (await pg.$(".modal.conta")).screenshot({ path: "conta_codigo.png" });

    aprova();
    await pg.waitForSelector("#conta-quem", { timeout: 15000 });
    const j2 = await pg.evaluate(() => ({ txt: conta.janela.innerText, nuvem: $("conta-nuvem").href, minha: $("conta-minha").href }));
    ok(/Conectado como ana@exemplo\.com/.test(j2.txt) && /Plano Estudante/.test(j2.txt) && /2,4 GB de 10 GB/.test(j2.txt),
      `aprovado: conectado sozinho, com o plano e o espaço (${j2.txt.split("\n").slice(1, 3).join(" | ")})`);
    ok(j2.minha === CONTA + "/conta", "Minha conta leva ao maisim.io");
    const b2 = await bt();
    ok(b2.logado && !b2.andamento && /ana@exemplo\.com/.test(b2.titulo), "o botão: a bolinha verde e o e-mail na dica");
    ok(fs.existsSync(ARQ) && JSON.parse(fs.readFileSync(ARQ, "utf8")).chave === CHAVE, "a chave fica no servidor deste computador (.nuvem/conta.json)");
    await (await pg.$(".modal.conta")).screenshot({ path: "conta_conectada.png" });

    // a nuvem no trilho (a página inicial, com o trilho): a bolinha verde e o e-mail; o clique abre a janela da conta ali mesmo
    const H = await ctx.newPage(); await H.goto(PAGINA_URL + "/");
    await H.waitForFunction(() => { const x = document.querySelector("#maisim-nav .item.conta"); return x && !x.hidden && x.classList.contains("conectada"); }, null, { timeout: 15000 }).catch(() => {});
    const tri = await H.evaluate(() => { const x = document.querySelector("#maisim-nav .item.conta"); return x && { vis: !x.hidden, ok: x.classList.contains("conectada"), rot: x.dataset.rotulo, href: x.getAttribute("href") }; });
    ok(tri && tri.vis && tri.ok && /Conta MaiSim: ana@exemplo\.com/.test(tri.rot) && tri.href === "/maisim/simu/?conta=1", `a nuvem no trilho: a bolinha verde e o e-mail (${tri && tri.rot})`);
    await H.click("#maisim-nav .item.conta");   // (13/12: por cima da página inicial, num quadro, sem ir ao editor)
    await H.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).catch(() => {});
    const HQ = H.frames().find((f) => /\/maisim\/simu\/\?vista=conta/.test(f.url()));
    const quem = HQ ? await HQ.waitForSelector(".modal.conta #conta-quem", { timeout: 30000 }).then(() => true, () => false) : false;
    ok(quem && H.url() === PAGINA_URL + "/", "o clique na nuvem do trilho abre a janela da conta por cima da página inicial");
    await H.screenshot({ path: "conta_trilho.png", clip: { x: 0, y: 0, width: 520, height: 950 } });
    await H.close();

    // em inglês
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300);
    const en = await pg.evaluate(() => conta.janela.innerText);
    ok(/Connected as ana@exemplo\.com/.test(en) && /Estudante plan/.test(en) && /2\.4 GB of 10 GB/.test(en) && /Sign out/.test(en), "em inglês: Connected as…, 2.4 GB (o ponto do inglês), Sign out");
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);

    // Sair, com a confirmação
    await pg.click("#conta-sair"); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForSelector("#conta-entrar", { timeout: 10000 });
    ok(!fs.existsSync(ARQ) && !Object.keys(falso.chaves).length && !(await bt()).logado, "Sair (com a confirmação): a chave desligada no maisim.io e apagada daqui");

    // desconectado em Minha conta: a janela avisa
    await pg.click("#conta-entrar"); await pg.waitForSelector("#conta-codigo"); aprova(); await pg.waitForSelector("#conta-quem", { timeout: 15000 });
    await pg.keyboard.press("Escape");
    for (const k of Object.keys(falso.chaves)) delete falso.chaves[k];
    await pg.waitForTimeout(3500);                                          // (ao abrir, a janela pergunta ao maisim.io; no máximo a cada 3 s)
    await pg.click("#bt-conta"); await pg.waitForSelector("#conta-entrar", { timeout: 15000 });
    const j3 = await pg.evaluate(() => conta.janela.innerText);
    ok(/desconectado da conta/.test(j3) && !fs.existsSync(ARQ), "desconectado em Minha conta: ao abrir, a janela avisa e pede para entrar de novo");
    await (await pg.$(".modal.conta")).screenshot({ path: "conta_desconectada.png" });

    ok(!respostas.some((t) => t.includes("msk_") || t.includes("msd_segredo")) && !(await pg.content()).includes(CHAVE), "a chave e o segredo do aparelho nunca chegam à página");
    ok(!erros.length, `sem erros de JS nem diálogos ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message.split("\n")[0]}`); }
  finally {
    fs.rmSync(ARQ, { force: true });
    if (b) await b.close();
    srv.close();
  }
  process.exit(falhas ? 1 : 0);
})();
