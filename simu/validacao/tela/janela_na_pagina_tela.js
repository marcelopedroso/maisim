// a conta MaiSim e as contas da IA abertas pelo trilho FORA do editor (instância de teste 7200; Marcelo, 13/12: na página
// inicial, o clique na nuvem ia ao editor, que abria o último circuito atrás da janela — "por que abriu este circuito?"): a
// janela aparece por cima da própria página (o endereço continua "/"), sem abrir circuito nenhum (nenhum editor/abrir, nenhum
// circuito lido); o Esc, o Fechar e o clique fora fecham e o foco volta ao ícone; o endereço não muda (o F5 continua na
// página inicial). A página de fora fica inerte (o Tab não sai do quadro; o Esc com o foco fora também fecha); o que a janela
// põe no body (as mensagens, a faixa sem conexão, as dicas, a lista dos campos de escolha) aparece; no tema escuro, a página
// de agora continua à vista, escurecida, atrás da janela (não um fundo escuro inteiro). O que a janela manda ao editor
// (?conta=1&no_editor=, ?modelo=&espera=1, ?ia=1) chega lá com o aviso. E o "+ Novo circuito" (o cartão da página inicial e
// o botão do editor): atrás da janela do nome, a folha em branco (sem o Controle e o Scope do de antes); cancelando, volta.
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
    // o que a janela põe no body aparece (as mensagens embaixo, por cima do fundo; a faixa sem conexão; a dica; a lista)
    const noBody = fr ? await fr.evaluate(() => {
      const vis = (x) => !!x && getComputedStyle(x).visibility === "visible";
      msg("mensagem de teste", "ok"); const m = document.getElementById("msg"), r = m.getBoundingClientRect();
      const vm = vis(m) && r.width > 0 && document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === m;   // por cima do fundo
      avisoRede(true); const rede = vis(document.getElementById("rede-aviso")); avisoRede(false); msg("");
      // num quadro de janela próprio (a janela da conta se redesenha quando a consulta à conta termina, e levaria junto o
      // que se pusesse nela: no Windows a consulta demora e o teste perdia os dois)
      document.body.insertAdjacentHTML("beforeend", '<div class="modal-fundo" id="teste-quadro" style="background:none;pointer-events:none"><div class="modal" style="pointer-events:auto">'
        + '<button id="teste-dica" title="dica de teste">?</button><select id="teste-lista"><option>um</option><option>dois</option></select></div></div>');
      return { msg: vm, rede };
    }).catch((e) => ({ erro: e.message })) : null;
    // os eventos vão direto aos elementos: o mouse do Playwright erra o alvo dentro do quadro quando a página de fora tem
    // escala (o zoom de um teste anterior fica nos dados do Windows); o que se confere aqui é que o que vai ao body aparece
    if (fr) { await fr.evaluate(() => document.getElementById("teste-dica").dispatchEvent(new PointerEvent("pointerover", { bubbles: true, pointerType: "mouse" }))).catch(() => {});
      await fr.waitForSelector("#dica-ui.vis", { timeout: 8000 }).catch(() => {}); }
    const dica = fr ? await fr.evaluate(() => { const d = document.getElementById("dica-ui"); return !!d && d.classList.contains("vis") && getComputedStyle(d).visibility === "visible"; }).catch(() => false) : false;
    if (fr) { await fr.evaluate(() => document.getElementById("teste-lista").dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }))).catch(() => {});
      await fr.waitForSelector("#maisim-lista", { timeout: 8000 }).catch(() => {}); }
    const lista = fr ? await fr.evaluate(() => { const l = document.getElementById("maisim-lista"); return !!l && getComputedStyle(l).visibility === "visible" && l.getBoundingClientRect().height > 0; }).catch(() => false) : false;
    if (fr) await fr.evaluate(() => { const l = document.getElementById("maisim-lista"); if (l) l.remove(); for (const id of ["teste-quadro"]) { const x = document.getElementById(id); if (x) x.remove(); } }).catch(() => {});
    ok(noBody && noBody.msg && noBody.rede && dica && lista, `no quadro, o que vai ao body aparece: ${JSON.stringify(noBody)}, dica ${dica}, lista ${lista}`);

    // o teclado: a página de fora inerte (o Tab não sai do quadro para ela); o Esc com o foco fora do quadro também fecha
    if (fr) await fr.evaluate(() => { const m = document.querySelector(".modal.conta"); if (m) m.focus(); }).catch(() => {});
    for (let i = 0; i < 4; i++) await pg.keyboard.press("Tab");
    const inerte = await pg.evaluate(() => [...document.body.children].filter((x) => x.id !== "maisim-janela").every((x) => x.inert));
    const fora = await pg.evaluate(() => { const a = document.activeElement; return a && a.id !== "maisim-janela" && a !== document.body ? (a.className || a.tagName) : ""; });
    await pg.evaluate(() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); });   // o foco aqui fora (como ao clicar na barra da janela)
    await pg.keyboard.press("Escape");
    const fechou = await naoHa();
    const foco = await pg.evaluate(() => document.activeElement && document.activeElement.classList.contains("conta"));
    const solta = await pg.evaluate(() => ![...document.body.children].some((x) => x.inert));
    ok(inerte && !fora && fechou && foco && solta && pg.url() === "http://localhost:7200/",
      `a página de fora inerte (${inerte}; o Tab não chega nela: "${fora}"); o Esc com o foco fora fecha (${fechou}), o foco volta à nuvem (${foco}) e nada fica inerte (${solta})`);

    // a IA (as contas da IA): a mesma coisa, fechada pelo Fechar da janela
    await pg.click("#maisim-nav .item.ia");
    const viuIA = await pg.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).then(() => true, () => false);
    const fi = quadro();
    const tIA = fi ? await fi.waitForSelector(".modal.cla h3", { timeout: 15000 }).then((h) => h.textContent(), () => "") : "";
    ok(viuIA && /contas/.test(tIA) && pg.url() === "http://localhost:7200/" && !circuito.length, `a IA na página inicial: "${tIA}" por cima dela, sem abrir circuito (${circuito.join(", ") || "nenhum"})`);
    // o Fechar pelo seletor, achado na hora do clique: a janela se redesenha quando chega o estado das IAs (~0,1 s depois de
    // aparecer), e um botão guardado antes disso já saiu da página (o clique nele não fecha nada; no Windows, sempre)
    if (fi) await fi.locator(".modal.cla .m-ok").click({ timeout: 15000 }).catch(() => {});
    ok(await naoHa() && pg.url() === "http://localhost:7200/", "o Fechar da janela das contas tira o quadro, e a página inicial fica");

    // o clique fora da janela (no fundo escurecido) também fecha
    await pg.click("#maisim-nav .item.conta");
    await pg.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).catch(() => {});
    await pg.mouse.click(1250, 820);
    ok(await naoHa(), "o clique fora da janela fecha o quadro");

    // o F5 na página inicial continua nela
    await pg.reload(); await pg.waitForSelector("#cartao-novo", { timeout: 5000 }).catch(() => {});
    ok(pg.url() === "http://localhost:7200/" && !circuito.length && !!(await pg.$("#cartao-novo")), `F5 na página inicial: continua em ${pg.url()}`);

    // o tema escuro: o quadro com o mesmo esquema de cores da página de dentro, e a página inicial à vista atrás (escurecida):
    // com esquemas diferentes, o Chrome pinta o quadro opaco (o trilho e a página somem atrás de um fundo escuro inteiro)
    await pg.evaluate(() => localStorage.setItem("maisim-tema", "escuro"));
    await pg.goto("http://localhost:7200/"); await pg.waitForSelector("#maisim-nav .item.conta:not([hidden])", { timeout: 20000 });
    await pg.click("#maisim-nav .item.conta");
    await pg.waitForFunction(() => { const f = document.getElementById("maisim-janela"); return f && f.style.opacity === "1"; }, null, { timeout: 30000 }).catch(() => {});
    const fe = quadro();
    const esquemas = fe ? { fora: await pg.evaluate(() => getComputedStyle(document.getElementById("maisim-janela")).colorScheme),
      dentro: await fe.evaluate(() => getComputedStyle(document.documentElement).colorScheme).catch(() => "?") } : null;
    const nb = await pg.evaluate(() => { const r = document.getElementById("maisim-nav").getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width }; });
    const trilho = await pg.screenshot({ clip: { x: nb.x, y: nb.y + 8, width: nb.w, height: 240 } });
    const ao_lado = await pg.screenshot({ clip: { x: nb.x + nb.w + 4, y: nb.y + 8, width: nb.w, height: 240 } });
    await pg.screenshot({ path: "janela_conta_escuro.png" });
    ok(esquemas && esquemas.fora === esquemas.dentro && esquemas.dentro === "dark" && !trilho.equals(ao_lado),
      `tema escuro: o quadro e a página de dentro com o mesmo esquema (${JSON.stringify(esquemas)}); o trilho e a página à vista atrás (${!trilho.equals(ao_lado)})`);
    await pg.keyboard.press("Escape"); await naoHa();
    await pg.evaluate(() => localStorage.removeItem("maisim-tema"));

    // o que a janela sobre outra página manda ao editor chega lá com o aviso (e o parâmetro sai do endereço)
    await pg.goto("http://localhost:7200/maisim/simu/?conta=1&no_editor=circuito_teste");
    const noEd = await pg.waitForSelector(".modal.conta #nuvem-aviso", { timeout: 30000 }).then((x) => x.textContent(), () => "");
    ok(/circuito_teste/.test(noEd) && /Baixar/.test(noEd) && !/no_editor/.test(pg.url()), `Baixar (ou Resolver) de um circuito aberto no editor: "${noEd}" (${pg.url()})`);
    await pg.keyboard.press("Escape");
    await pg.goto(`http://localhost:7200/maisim/simu/?modelo=${encodeURIComponent(PI)}&espera=1`);
    const espera = await pg.waitForFunction(() => /versão nova/.test(document.getElementById("msg").textContent) && document.getElementById("msg").textContent, null, { timeout: 30000 }).then((h) => h.jsonValue(), () => "");
    ok(!!espera && !/espera/.test(pg.url()), `um compartilhado aberto com a versão nova esperando: "${espera}" (${pg.url()})`);
    await pg.goto(`http://localhost:7200/maisim/simu/?modelo=${encodeURIComponent(PI)}&ia=1`);
    const ia = await pg.waitForFunction(() => document.body.classList.contains("com-ia"), null, { timeout: 30000 }).then(() => true, () => false);
    ok(ia && !/[?&]ia=/.test(pg.url()), `o "Pedir à IA": o editor com a conversa aberta (${ia}; ${pg.url()})`);
    await pg.goto("http://localhost:7200/"); await pg.waitForSelector("#cartao-novo");

    // "+ Novo circuito" do cartão: atrás da janela do nome, a folha em branco; cancelando, o circuito de antes volta
    const visiveis = () => pg.evaluate(() => [...document.querySelectorAll("#svg g.el")].filter((e) => getComputedStyle(e).visibility !== "hidden").length);
    await pg.click("#cartao-novo"); await pg.waitForURL(/\/maisim\/simu\//);
    const tNovo = await pg.waitForSelector(".modal h3", { timeout: 30000 }).then((h) => h.textContent()).catch(() => "");
    // (o circuito de antes carregado por baixo: espera ele estar lá, ainda com a folha em branco)
    await pg.waitForFunction(() => document.body.classList.contains("pedindo-novo") && typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 }).catch(() => {});
    const atras = await visiveis(), carregadas = await pg.evaluate(() => (dados && dados.folhas ? dados.folhas["0"].elementos.length : 0));
    await pg.screenshot({ path: "janela_novo_inicio.png" });
    ok(tNovo === "Novo circuito" && atras === 0 && carregadas > 0, `+ Novo circuito: atrás de "${tNovo}", ${atras} peças à vista (o de antes, com ${carregadas}, escondido)`);
    await pg.click(".modal .m-cancela");
    await pg.waitForFunction(() => !document.body.classList.contains("pedindo-novo"), null, { timeout: 15000 }).catch(() => {});
    const volta = await visiveis();
    ok(volta > 0, `cancelado, o circuito de antes volta (${volta} peças à vista)`);

    // o botão Novo do editor: o mesmo (e o Controle e o Scope do de antes também saem de vista)
    await pg.click("#bt-novo");
    const tNovo2 = await pg.waitForSelector(".modal h3", { timeout: 15000 }).then((h) => h.textContent()).catch(() => "");
    await pg.waitForFunction(() => document.body.classList.contains("pedindo-novo"), null, { timeout: 5000 }).catch(() => {});
    const atras2 = await visiveis();
    const doca = await pg.evaluate(() => [...document.querySelectorAll("#painel-scope .col-corpo")].every((x) => getComputedStyle(x).visibility === "hidden"));
    await pg.click(".modal .m-cancela");
    await pg.waitForFunction(() => !document.body.classList.contains("pedindo-novo"), null, { timeout: 15000 }).catch(() => {});
    const volta2 = await visiveis();
    ok(tNovo2 === "Novo circuito" && atras2 === 0 && doca && volta2 > 0, `o Novo do editor: ${atras2} peças atrás de "${tNovo2}" (o Controle e o Scope escondidos: ${doca}); cancelado, ${volta2} de volta`);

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
