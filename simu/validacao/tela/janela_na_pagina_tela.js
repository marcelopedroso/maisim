// a conta MaiSim e as contas da IA abertas pelo trilho FORA do editor (instância de teste 7200; Marcelo, 13/12: na página
// inicial, o clique na nuvem ia ao editor, que abria o último circuito atrás da janela — "por que abriu este circuito?"): a
// janela aparece por cima da própria página (o endereço continua "/"), sem abrir circuito nenhum (nenhum editor/abrir, nenhum
// circuito lido); o Esc, o Fechar e o clique fora fecham e o foco volta ao ícone; o F5 depois continua na página inicial.
// E o "+ Novo circuito" (o cartão da página inicial e o botão do editor): atrás da janela do nome, a folha em branco, não o
// circuito de antes; cancelando, ele volta.
const { chromium } = require("playwright");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const api = (rota, corpo) => fetch("http://localhost:7201/maisim/simu/" + rota, corpo ? { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify(corpo) } : {}).then((r) => r.json());
const PI = "exemplos/exemplo_controle_pi.ipes";

(async () => {
  let b;
  try {
    await api("editor/abrir", { arq: PI, modo: "descartar" });   // um circuito aberto no servidor (o que o editor abriria atrás)
    b = await chromium.launch();
    const pg = await (await b.newContext({ viewport: { width: 1300, height: 860 }, colorScheme: "light" })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const circuito = []; pg.on("request", (r) => { if (/\/maisim\/simu\/(editor\/abrir|circuito\?|editor\/novo)/.test(r.url())) circuito.push(r.url().replace(/^.*\/maisim\/simu\//, "")); });
    await pg.goto("http://localhost:7200/"); await pg.waitForSelector("#maisim-nav .item.conta:not([hidden])", { timeout: 20000 });
    const quadro = () => pg.frames().find((f) => /\/maisim\/simu\/\?vista=/.test(f.url()));
    const naoHa = () => pg.waitForFunction(() => !document.getElementById("maisim-janela"), null, { timeout: 5000 }).then(() => true, () => false);

    // a nuvem (a conta MaiSim): a janela por cima da página inicial
    await pg.click("#maisim-nav .item.conta");
    const viu = await pg.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).then(() => true, () => false);
    const fr = quadro();
    const janela = fr ? await fr.waitForSelector(".modal.conta", { timeout: 15000 }).then(() => true, () => false) : false;
    const titulo = fr ? await fr.evaluate(() => document.querySelector(".modal.conta h3").textContent).catch(() => "") : "";
    const editorAtras = fr ? await fr.evaluate(() => ({ dados: typeof dados !== "undefined" && !!dados, header: getComputedStyle(document.querySelector("header")).visibility,
      fundo: getComputedStyle(document.body).backgroundColor })).catch(() => null) : null;
    await pg.screenshot({ path: "janela_conta_inicio.png" });
    ok(viu && janela && /Conta MaiSim/.test(titulo) && pg.url() === "http://localhost:7200/" && !!(await pg.$("#cartao-novo")),
      `a nuvem na página inicial: a janela "${titulo}" por cima dela, e o endereço continua ${pg.url()}`);
    ok(editorAtras && !editorAtras.dados && editorAtras.header === "hidden" && editorAtras.fundo === "rgba(0, 0, 0, 0)" && !circuito.length,
      `nenhum circuito aberto nem lido para a janela (pedidos: ${circuito.join(", ") || "nenhum"}; o editor do quadro escondido e transparente: ${JSON.stringify(editorAtras)})`);
    await pg.keyboard.press("Escape");
    const fechou = await naoHa();
    const foco = await pg.evaluate(() => document.activeElement && document.activeElement.classList.contains("conta"));
    ok(fechou && foco && pg.url() === "http://localhost:7200/", `o Esc fecha a janela, o quadro sai e o foco volta à nuvem (${fechou}, ${foco})`);

    // a IA (as contas da IA): a mesma coisa, fechada pelo Fechar da janela
    await pg.click("#maisim-nav .item.ia");
    const viuIA = await pg.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).then(() => true, () => false);
    const fi = quadro();
    const tIA = fi ? await fi.waitForSelector(".modal.cla h3", { timeout: 15000 }).then((h) => h.textContent(), () => "") : "";
    ok(viuIA && /contas/.test(tIA) && pg.url() === "http://localhost:7200/" && !circuito.length, `a IA na página inicial: "${tIA}" por cima dela, sem abrir circuito (${circuito.join(", ") || "nenhum"})`);
    if (fi) await fi.waitForSelector(".modal.cla .m-ok", { timeout: 15000 }).then((x) => x.click()).catch(() => {});
    ok(await naoHa() && pg.url() === "http://localhost:7200/", "o Fechar da janela das contas tira o quadro, e a página inicial fica");

    // o clique fora da janela (no fundo escurecido) também fecha
    await pg.click("#maisim-nav .item.conta");
    await pg.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).catch(() => {});
    await pg.mouse.click(1250, 820);
    ok(await naoHa(), "o clique fora da janela fecha o quadro");

    // o F5 na página inicial continua nela
    await pg.reload(); await pg.waitForSelector("#cartao-novo", { timeout: 5000 }).catch(() => {});
    ok(pg.url() === "http://localhost:7200/" && !circuito.length && !!(await pg.$("#cartao-novo")), `F5 na página inicial: continua em ${pg.url()}`);
    await pg.goto("http://localhost:7200/"); await pg.waitForSelector("#cartao-novo");

    // "+ Novo circuito" do cartão: atrás da janela do nome, a folha em branco; cancelando, o circuito de antes volta
    const visiveis = () => pg.evaluate(() => [...document.querySelectorAll("#svg g.el")].filter((e) => getComputedStyle(e).visibility !== "hidden").length);
    await pg.click("#cartao-novo"); await pg.waitForURL(/\/maisim\/simu\//);
    const tNovo = await pg.waitForSelector(".modal h3", { timeout: 30000 }).then((h) => h.textContent()).catch(() => "");
    await pg.waitForTimeout(300);
    const atras = await visiveis(), carregadas = await pg.evaluate(() => (dados && dados.folhas ? dados.folhas["0"].elementos.length : 0));
    await pg.screenshot({ path: "janela_novo_inicio.png" });
    ok(tNovo === "Novo circuito" && atras === 0 && carregadas > 0, `+ Novo circuito: atrás de "${tNovo}", ${atras} peças à vista (o de antes, com ${carregadas}, escondido)`);
    await pg.click(".modal .m-cancela"); await pg.waitForTimeout(400);
    const volta = await visiveis();
    ok(volta > 0, `cancelado, o circuito de antes volta (${volta} peças à vista)`);

    // o botão Novo do editor: o mesmo
    await pg.click("#bt-novo");
    const tNovo2 = await pg.waitForSelector(".modal h3", { timeout: 15000 }).then((h) => h.textContent()).catch(() => "");
    await pg.waitForTimeout(200);
    const atras2 = await visiveis();
    await pg.click(".modal .m-cancela"); await pg.waitForTimeout(400);
    const volta2 = await visiveis();
    ok(tNovo2 === "Novo circuito" && atras2 === 0 && volta2 > 0, `o Novo do editor: ${atras2} peças atrás de "${tNovo2}"; cancelado, ${volta2} de volta`);

    // no editor, a nuvem do trilho continua abrindo a janela ali mesmo (sem quadro)
    await pg.click("#maisim-nav .item.conta").catch(() => {});
    const noEditor = await pg.waitForSelector(".modal.conta", { timeout: 15000 }).then(() => true, () => false);
    ok(noEditor && !(await pg.$("#maisim-janela")), "no editor, a nuvem abre a janela na própria página, como antes");
    await pg.keyboard.press("Escape");
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
