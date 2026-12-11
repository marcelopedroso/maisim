// Compartilhados comigo nas telas (instância de teste 7200/7201): o painel Nuvem do PC (a aba, as linhas, Enviar, Tirar
// daqui, Resolver com as três escolhas), o Abrir do editor (o grupo, os que ainda estão só na nuvem), a janela "Salvar uma
// cópia" (Pode ver) e a do conflito (Pode editar), a aba do Início e o grupo do celular. As respostas do servidor
// (nuvem/compartilhados e as ações) são simuladas aqui: a lógica de cada estado é do nuvem_compartilhados_offline.
const { chromium } = require("playwright");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const C = (id, nome, papel, estado, extra = {}) => ({ id, nome, dono: "ana@exemplo.com", papel, estado, versao: 4, data: "2026-12-10T15:00:00Z",
  tamanho: 4200, arq: estado === "so_la" ? null : `/dados/compartilhados/${id}/${nome}.ipes`, data_local: null, aberto: false, marca: null, ...extra });
let comp = [C("a1a1a1a1a1", "buck", "ver", "so_la"), C("b2b2b2b2b2", "ponte_h", "editar", "mudou_aqui"), C("c3c3c3c3c3", "inversor", "editar", "conflito"),
  C("d4d4d4d4d4", "antigo", "ver", "so_aqui")];
const pedidos = [];
let respAbrir = null;                                    // o que o "abrir" devolve (o arquivo que o editor abre)

async function simula(pg) {
  const json = (r, d, st = 200) => r.fulfill({ status: st, contentType: "application/json", body: JSON.stringify(d) });
  await pg.route("**/conta/estado*", (r) => json(r, { disponivel: true, conectada: true, email: "bia@exemplo.com", plano: "free", usado: 1000, limite: 2 ** 30,
    aparelho: "PC da Bia", erro: "", endereco: "https://maisim.io", pendentes: 0 }));
  await pg.route("**/conta/nuvem", (r) => json(r, { usado: 1000, limite: 2 ** 30, ultima: null, circuitos: [] }));
  await pg.route("**/nuvem/compartilhados", (r) => json(r, { disponivel: true, fora: null, circuitos: comp }));
  await pg.route("**/nuvem/compartilhados/*", (r) => {
    const acao = r.request().url().split("/").pop(), corpo = JSON.parse(r.request().postData() || "{}");
    pedidos.push([acao, corpo.id, corpo.escolha || "", r.request().headers()["x-maisim"] || ""]);
    if (acao === "abrir") return json(r, respAbrir);
    if (acao === "remover") comp = comp.filter((c) => c.id !== corpo.id);
    else comp = comp.map((c) => (c.id === corpo.id ? { ...c, estado: "igual" } : c));
    return json(r, acao === "resolver" ? { arq: "x", copia: corpo.escolha === "duas" ? "/dados/circuitos/inversor_copia.ipes" : null } : { enviado: true, versao: 5 });
  });
}

(async () => {
  let b;
  try {
    b = await chromium.launch();
    const ctx = await b.newContext({ viewport: { width: 1400, height: 950 }, colorScheme: "light" }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await simula(pg);
    await fetch("http://localhost:7201/maisim/simu/editor/abrir", { method: "POST", headers: { "Content-Type": "application/json" },   // um circuito salvo aberto
      body: JSON.stringify({ arq: "exemplos/exemplo_buck.ipes", modo: "descartar" }) }).then((r) => r.text());   // lida até o fim (como nos outros testes): sem
    // isso, no Windows, o fetch do Node derrubava o teste no primeiro segundo (assert(!this.paused) no undici, os pacotes da 0.7.8-rc1)
    await pg.goto("http://localhost:7201/maisim/simu/");
    await pg.waitForFunction(() => typeof conta !== "undefined" && conta.estado && conta.estado.conectada, null, { timeout: 30000 });

    // ---- o painel Nuvem: as abas
    await pg.click("#bt-conta"); await pg.waitForSelector(".nuvem-aba", { timeout: 15000 });
    await pg.waitForFunction(() => conta.comp && !conta.compLendo);
    const abas = await pg.evaluate(() => [...document.querySelectorAll(".nuvem-aba")].map((x) => `${x.textContent}:${x.getAttribute("aria-selected")}`));
    ok(abas.join("|") === "Seus circuitos:true|Compartilhados comigo (4):false", `as abas: Seus circuitos (escolhida) e Compartilhados comigo, com quantos (${abas.join(" | ")})`);
    await pg.click('[data-aba-nuvem="comp"]'); await pg.waitForSelector(".nuvem-item");
    const linhas = () => pg.evaluate(() => Object.fromEntries([...document.querySelectorAll(".nuvem-item")].map((x) => [x.querySelector("b").textContent,
      { ic: x.querySelector(".nuvem-ic").textContent, det: x.querySelector("small").textContent, bts: [...x.querySelectorAll("button")].map((y) => y.textContent),
        perigo: [...x.querySelectorAll("button.perigo")].map((y) => y.textContent) }])));
    let L = await linhas();
    ok(L.buck.det === "de ana@exemplo.com · Pode ver · na nuvem · desce ao abrir" && L.buck.bts.join() === "Abrir" && L.buck.ic === "↓",
      `só na nuvem: de quem é, Pode ver, e Abrir (${L.buck.det})`);
    ok(L.ponte_h.bts.join() === "Enviar,Abrir" && /Pode editar · mudou aqui · para enviar/.test(L.ponte_h.det), "Pode editar, mudou aqui: Enviar e Abrir");
    ok(L.inversor.bts.join() === "Resolver…,Abrir" && /conflito · mudou aqui e na nuvem/.test(L.inversor.det), "conflito: Resolver… e Abrir");
    ok(L.antigo.bts.join() === "Abrir,Tirar daqui" && L.antigo.perigo.join() === "Tirar daqui" && /o acesso foi tirado · só neste aparelho/.test(L.antigo.det),
      "tirado o acesso: Abrir e Tirar daqui (vermelho)");
    ok(/Com Pode ver, salvar vira uma cópia nos seus circuitos/.test(await pg.evaluate(() => document.querySelector(".nuvem-painel").innerText)), "o painel explica Pode ver e Pode editar");
    await (await pg.$(".modal.conta")).screenshot({ path: "compartilhados_painel.png" });

    await pg.click('[data-comp="enviar"][data-id="b2b2b2b2b2"]'); await pg.waitForFunction(() => !conta.fazendo && !conta.compLendo);
    ok(pedidos.at(-1).join() === "enviar,b2b2b2b2b2,,1", "Enviar: o pedido vai com o id (e o X-MaiSim)");
    L = await linhas(); ok(L.ponte_h.bts.join() === "Abrir", "enviado: a linha fica em dia");
    const n0 = pedidos.length;
    await pg.click('[data-comp="remover"][data-id="d4d4d4d4d4"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    const conf = await pg.evaluate(() => document.querySelector(".modal-fundo:last-child").innerText);
    ok(/Tirar antigo deste aparelho\?/.test(conf) && /salve uma cópia nos seus circuitos antes/.test(conf) && !!(await pg.$(".modal-fundo:last-child .m-ok.perigo")),
      "Tirar daqui pede confirmação (vermelha) e lembra de salvar uma cópia antes");
    await pg.click(".modal-fundo:last-child .m-cancela"); ok(pedidos.length === n0, "cancelado: nada é pedido");
    await pg.click('[data-comp="remover"][data-id="d4d4d4d4d4"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForFunction(() => !document.querySelector('[data-id="d4d4d4d4d4"]'));
    ok(pedidos.at(-1).join() === "remover,d4d4d4d4d4,,1", "confirmado: tirado daqui e some da lista");
    await pg.click('[data-comp="resolver"][data-id="c3c3c3c3c3"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    const bts = await pg.evaluate(() => [...document.querySelectorAll(".modal-fundo:last-child button")].map((x) => x.textContent));
    const txt = await pg.evaluate(() => document.querySelector(".modal-fundo:last-child").innerText);
    ok(bts.join("|") === "Decidir depois|Ficar com as duas|Ficar com a da nuvem|Ficar com a minha" && /Nada foi sobrescrito/.test(txt) && /ana@exemplo\.com/.test(txt),
      `Resolver: as três escolhas e Decidir depois (${bts.join(" | ")})`);
    await pg.waitForTimeout(400); await (await pg.$(".modal-fundo:last-child .modal")).screenshot({ path: "compartilhados_conflito.png" });
    await pg.click('.modal-fundo:last-child .m-extra[data-i="0"]'); await pg.waitForFunction(() => !conta.fazendo && !conta.compLendo && document.querySelectorAll(".modal-fundo").length === 1);
    ok(pedidos.at(-1).join() === "resolver,c3c3c3c3c3,duas,1", "Ficar com as duas: o pedido com a escolha");
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForFunction(() => document.querySelector(".nuvem-aba") && /Shared with me/.test(document.querySelector(".nuvem-painel").innerText));
    L = await linhas();
    ok(/^from ana@exemplo\.com · Can view/.test(L.buck.det) && L.buck.bts.join() === "Open", `em inglês (${L.buck.det})`);
    await pg.evaluate(() => maisimI18n.muda("pt"));
    await pg.keyboard.press("Escape");

    // ---- o Abrir do editor: o grupo, e o que ainda está só na nuvem
    respAbrir = { arq: await pg.evaluate(() => $("sel-modelo").value), baixou: false };
    await pg.click("#bt-modelo"); await pg.waitForFunction(() => [...document.querySelectorAll(".lista-abrir .grupo")].some((x) => x.textContent === "compartilhados comigo"), null, { timeout: 10000 });
    const op = await pg.evaluate(() => [...document.querySelectorAll(".lista-abrir .op")].map((x) => x.textContent).find((t) => /^buck\.ipes · de ana@exemplo\.com/.test(t)));
    ok(op === "buck.ipes · de ana@exemplo.com na nuvem", `o Abrir: o grupo Compartilhados comigo, com o que ainda está na nuvem (${op})`);
    await pg.fill(".busca-abrir", "buck"); await pg.waitForTimeout(400);
    const achou = await pg.evaluate(() => [...document.querySelectorAll(".lista-abrir .op")].map((x) => x.textContent));
    ok(achou.some((t) => /^buck\.ipes · de ana@exemplo\.com/.test(t)) && achou.some((t) => /^exemplo_buck\.ipes/.test(t)), `a busca acha os compartilhados junto com os outros (${achou.join(" | ")})`);
    await (await pg.$(".modal.abrir")).screenshot({ path: "compartilhados_abrir.png" });
    await pg.evaluate(() => [...document.querySelectorAll(".lista-abrir .op")].find((x) => /^buck\.ipes · de/.test(x.textContent)).click());
    await pg.waitForFunction(() => /já está aberto|abrindo/.test(document.body.innerText), null, { timeout: 10000 });
    ok(pedidos.at(-1).join() === "abrir,a1a1a1a1a1,,1", "escolher no Abrir pede o abrir (a versão nova desce antes)");

    // ---- salvar: Pode ver vira uma cópia; Pode editar, o conflito
    await pg.evaluate(() => { dados.compartilhado = { id: "a1a1a1a1a1", papel: "ver", dono: "ana@exemplo.com" }; });
    await pg.click("#bt-salvar"); await pg.waitForSelector(".modal-fundo .modal h3");
    const s = await pg.evaluate(() => ({ h: document.querySelector(".modal-fundo:last-child h3").textContent, p: document.querySelector(".modal-fundo:last-child p").textContent,
      nome: document.querySelector(".modal-fundo:last-child input[name=nome]").value }));
    ok(s.h === "Salvar uma cópia nos seus circuitos" && /é de ana@exemplo\.com, e você pode só ver: o original não muda/.test(s.p) && /_copia$/.test(s.nome),
      `Pode ver: Salvar abre "Salvar uma cópia nos seus circuitos", com o nome _copia (${s.nome})`);
    await pg.waitForTimeout(400); await (await pg.$(".modal-fundo:last-child .modal")).screenshot({ path: "compartilhados_copia.png" });
    await pg.click(".modal-fundo:last-child .m-cancela");
    await pg.evaluate(() => { dados.compartilhado = null; depoisDeSalvarCompartilhado({ envio: { erro: "conflito", atual: 7 }, compartilhado: { id: "c3c3c3c3c3", dono: "ana@exemplo.com", papel: "editar" } }); });
    await pg.waitForFunction(() => /O circuito mudou na nuvem/.test((document.querySelector(".modal-fundo:last-child h3") || {}).textContent || ""));
    await pg.click(".modal-fundo:last-child .m-cancela");
    await pg.waitForFunction(() => /salve de novo para escolher/.test(document.body.innerText));
    ok(true, "Pode editar, conflito ao salvar: a janela das escolhas; Decidir depois avisa que não foi enviado");
    await pg.evaluate(() => depoisDeSalvarCompartilhado({ envio: { enviado: true, versao: 8 }, compartilhado: { id: "c3c3c3c3c3", dono: "ana@exemplo.com", papel: "editar" } }));
    ok(/salvo e enviado a ana@exemplo\.com \(versão 8\)/.test(await pg.evaluate(() => document.body.innerText)), "enviado: a mensagem diz a quem e a versão");
    ok(!erros.length, `sem erro na página (${erros.join(" | ")})`);

    // ---- o Início: a aba Compartilhados comigo (só aparece se houver)
    comp = [C("a1a1a1a1a1", "buck", "ver", "so_la"), C("b2b2b2b2b2", "ponte_h", "editar", "igual")];
    const pi = await ctx.newPage(); pi.on("pageerror", (e) => erros.push("início: " + e.message)); await simula(pi);
    await pi.goto("http://localhost:7200/"); await pi.waitForSelector('.abas-circ [data-aba="comp"]', { timeout: 20000 });
    ok(await pi.evaluate(() => document.querySelector('.abas-circ [data-aba="comp"]').textContent) === "Compartilhados comigo (2)", "o Início ganha a aba Compartilhados comigo (2)");
    await pi.click('.abas-circ [data-aba="comp"]');
    const li = await pi.evaluate(() => [...document.querySelectorAll("#lista-circ .rodada")].map((x) => x.innerText.replace(/\s+/g, " ").trim()));
    ok(li.length === 2 && /buck de ana@exemplo\.com · Pode ver · na nuvem Abrir/.test(li[0]) && /Pode editar · em dia/.test(li[1]), `as linhas: de quem é, o papel, o estado (${li.join(" | ")})`);
    await (await pi.$("#circuitos")).screenshot({ path: "compartilhados_inicio.png" });
    respAbrir = { arq: "exemplos/exemplo_buck.ipes", baixou: true };
    await pi.click("#lista-circ .abrir-comp"); await pi.waitForURL(/\/maisim\/simu\/\?modelo=exemplos%2Fexemplo_buck\.ipes/, { timeout: 15000 });
    ok(pedidos.some((p) => p.join() === "abrir,a1a1a1a1a1,,1"), "Abrir no Início: desce e vai para o editor com o arquivo");
    await pi.close();

    // ---- o celular: o grupo Compartilhados comigo
    const pm = await ctx.newPage(); await pm.setViewportSize({ width: 390, height: 844 }); await simula(pm);
    await pm.goto("http://localhost:7200/movel.html"); await pm.waitForSelector("#g-comp:not([hidden]) #l-comp .linha", { timeout: 20000 });
    const lm = await pm.evaluate(() => [...document.querySelectorAll("#l-comp .linha")].map((x) => x.innerText.replace(/\s+/g, " ").trim()));
    ok(lm.length === 2 && lm[0] === "buck de ana@exemplo.com · Pode ver", `o celular: o grupo Compartilhados comigo (${lm.join(" | ")})`);
    await pm.screenshot({ path: "compartilhados_celular.png" });
    await pm.close();
    comp = [];
    const pv = await ctx.newPage(); await simula(pv); await pv.goto("http://localhost:7200/"); await pv.waitForSelector("#circuitos:not([hidden])", { timeout: 20000 }); await pv.waitForTimeout(800);
    ok(!(await pv.$('.abas-circ [data-aba="comp"]')), "sem nada compartilhado: o Início não mostra a aba");
    await pv.close();
    ok(!erros.length, `sem erro nas páginas (${erros.join(" | ")})`);
  } catch (e) { ok(false, "erro: " + (e.stack || e.message)); }
  finally { if (b) await b.close(); console.log(falhas ? `${falhas} falha(s)` : "tudo certo"); process.exit(falhas ? 1 : 0); }
})();
