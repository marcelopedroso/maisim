// o painel Nuvem do MaiSim desktop, na janela da conta (instância de teste 7201). As respostas do servidor (conta/estado,
// conta/nuvem e as ações) são simuladas aqui: a lógica de cada estado é do nuvem_desktop_offline; este confere a tela — uma
// linha por circuito com o estado e os botões certos (igual sem botão; só aqui e mudou aqui: Enviar; novo e versão nova na
// nuvem: Baixar; os dois mudaram: Enviar a daqui / Baixar a da nuvem; está na nuvem e não neste PC: Baixar / Apagar da
// nuvem; na lixeira de lá: Restaurar e enviar), o aviso do circuito aberto, as confirmações (Apagar da nuvem; Baixar a da
// nuvem num conflito), o resumo do Sincronizar tudo, os erros e o inglês.
const { chromium } = require("playwright");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const C = (nome, estado, acoes, extra = {}) => ({ nome, estado, acoes, aberto: false, versao: 3, data: "2026-12-09T15:00:00Z", tamanho: 4200, erro: null, ...extra });
let sit = { usado: 143000, limite: 2 ** 30, ultima: null, circuitos: [
  C("buck", "igual", []), C("boost", "so_aqui", ["enviar"]), C("ponte_h", "mudou_aqui", ["enviar"]), C("retificador", "mudou_la", ["baixar"], { aberto: true }),
  C("novo_la", "so_la", ["baixar"]), C("inversor", "conflito", ["enviar", "baixar"]), C("antigo", "sumiu_aqui", ["baixar", "apagar"]),
  C("apagado_la", "na_lixeira_la", ["enviar"]) ] };
const pedidos = [];

(async () => {
  let b;
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 950 }, colorScheme: "light" }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const json = (r, d, st = 200) => r.fulfill({ status: st, contentType: "application/json", body: JSON.stringify(d) });
    let falha = null;
    await pg.route("**/conta/estado*", (r) => json(r, { disponivel: true, conectada: true, email: "ana@exemplo.com", plano: "free", usado: sit.usado, limite: sit.limite, aparelho: "lab-03 (Windows)", erro: "", endereco: "https://maisim.io" }));
    await pg.route("**/conta/nuvem", (r) => json(r, sit));
    await pg.route("**/conta/nuvem/*", (r) => {
      const acao = r.request().url().split("/").pop(), corpo = JSON.parse(r.request().postData() || "{}"); pedidos.push([acao, corpo.nome || ""]);
      if (falha) return json(r, { erro: falha }, 409);
      const res = { enviados: [], baixados: [], apagados: [], falhas: [], conflitos: [] };
      if (acao === "tudo") {
        res.enviados = ["boost", "ponte_h"]; res.baixados = ["novo_la"]; res.decidir = ["retificador", "inversor", "antigo", "apagado_la"];
        sit = { ...sit, circuitos: sit.circuitos.map((c) => (["boost", "ponte_h", "novo_la"].includes(c.nome) ? { ...c, estado: "igual", acoes: [] } : c)) };
      } else {
        res[{ enviar: "enviados", baixar: "baixados", apagar: "apagados" }[acao]] = [corpo.nome];
        sit = { ...sit, circuitos: acao === "apagar" ? sit.circuitos.filter((c) => c.nome !== corpo.nome) : sit.circuitos.map((c) => (c.nome === corpo.nome ? { ...c, estado: "igual", acoes: [] } : c)) };
      }
      return json(r, res);
    });
    await pg.goto("http://localhost:7201/maisim/simu/");
    await pg.waitForFunction(() => typeof conta !== "undefined" && conta.estado && conta.estado.conectada, null, { timeout: 30000 });
    await pg.click("#bt-conta"); await pg.waitForSelector(".nuvem-item", { timeout: 15000 });
    const linhas = () => pg.evaluate(() => Object.fromEntries([...document.querySelectorAll(".nuvem-item")].map((x) => [x.querySelector("b").textContent,
      { ic: x.querySelector(".nuvem-ic").textContent, det: x.querySelector("small").textContent, bts: [...x.querySelectorAll("button")].map((y) => y.textContent) }])));
    const pronto = (n) => pg.waitForFunction((k) => !conta.fazendo && !conta.nuvemLendo && conta.nuvem && conta.resumo, n);   // a ação terminou e a lista voltou
    const L = await linhas();
    ok(L.buck.ic === "✓" && /igual aqui e na nuvem/.test(L.buck.det) && !L.buck.bts.length, "igual: ✓, sem botão");
    ok(L.boost.bts.join() === "Enviar" && /só neste PC/.test(L.boost.det) && L.ponte_h.bts.join() === "Enviar" && /mudou aqui/.test(L.ponte_h.det), "só aqui e mudou aqui: Enviar");
    ok(L.novo_la.bts.join() === "Baixar" && /novo na nuvem/.test(L.novo_la.det) && L.retificador.bts.join() === "Baixar" && /versão nova na nuvem/.test(L.retificador.det),
      "novo e versão nova na nuvem: Baixar");
    ok(/aberto no editor: feche para baixar/.test(L.retificador.det), "o circuito aberto: o aviso para fechar antes de baixar");
    ok(L.inversor.bts.join() === "Enviar a daqui,Baixar a da nuvem" && /mudou aqui e na nuvem/.test(L.inversor.det), "os dois mudaram: Enviar a daqui / Baixar a da nuvem");
    ok(L.antigo.bts.join() === "Baixar,Apagar da nuvem" && /está na nuvem e não neste PC/.test(L.antigo.det), "sumiu daqui: Baixar / Apagar da nuvem");
    ok(L.apagado_la.bts.join() === "Restaurar e enviar" && /na lixeira da nuvem/.test(L.apagado_la.det), "na lixeira de lá: Restaurar e enviar");
    const cab = await pg.evaluate(() => document.querySelector(".nuvem-painel h4").textContent);
    ok(/7 para sincronizar/.test(cab) && /nada sobe nem desce sozinho/.test(await pg.evaluate(() => document.querySelector(".nuvem-painel").innerText)), `o título conta o que falta (${cab}) e explica que é manual`);
    await (await pg.$(".modal.conta")).screenshot({ path: "nuvem_painel.png" });

    // Enviar um
    await pg.click('[data-nuvem="enviar"][data-nome="boost"]'); await pronto(); await pg.waitForSelector("#nuvem-resumo");
    ok(pedidos.at(-1).join() === "enviar,boost" && /1 enviado/.test(await pg.textContent("#nuvem-resumo")) && (await linhas()).boost.ic === "✓", "Enviar: o pedido, o resumo e a linha fica ✓");
    // Apagar da nuvem pede confirmação (Cancelar não faz nada)
    const n0 = pedidos.length;
    await pg.click('[data-nuvem="apagar"][data-nome="antigo"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    const conf = await pg.evaluate(() => document.querySelector(".modal-fundo:last-child").innerText);
    ok(/Apagar antigo da nuvem\?/.test(conf) && /lixeira do maisim\.cloud por 30 dias/.test(conf), "Apagar da nuvem: a confirmação explica a lixeira de 30 dias");
    await pg.keyboard.press("Escape"); await pg.waitForTimeout(300);
    ok(pedidos.length === n0, "cancelar a confirmação: nada é pedido");
    await pg.click('[data-nuvem="apagar"][data-nome="antigo"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForFunction(() => !document.querySelector('[data-nome="antigo"]'));
    ok(pedidos.at(-1).join() === "apagar,antigo", "confirmado: apagado da nuvem e some da lista");
    // Baixar a da nuvem num conflito pede confirmação
    await pg.click('[data-nuvem="baixar"][data-nome="inversor"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    const conf2 = await pg.evaluate(() => document.querySelector(".modal-fundo:last-child").innerText);
    ok(/inversor mudou aqui e na nuvem/.test(conf2) && /lixeira do MaiSim/.test(conf2), "Baixar a da nuvem num conflito: a confirmação diz que a daqui vai para a lixeira do MaiSim");
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForFunction(() => !conta.fazendo && !conta.nuvemLendo); await pronto();
    ok(pedidos.at(-1).join() === "baixar,inversor", "confirmado: baixa a da nuvem");

    // Sincronizar tudo: o resumo
    await pg.click("#nuvem-tudo"); await pg.waitForFunction(() => /2 enviados/.test((document.querySelector("#nuvem-resumo") || {}).textContent || ""));
    const res = await pg.textContent("#nuvem-resumo");
    ok(pedidos.at(-1)[0] === "tudo" && /2 enviados/.test(res) && /1 baixado/.test(res) && /4 esperam a sua escolha/.test(res), `Sincronizar tudo: o resumo (${res})`);
    await (await pg.$(".modal.conta")).screenshot({ path: "nuvem_painel_depois.png" });

    // um erro (espaço cheio) aparece com o nome do circuito
    falha = "espaco_cheio";
    await pg.click('[data-nuvem="enviar"][data-nome="apagado_la"]'); await pg.waitForSelector("#nuvem-aviso");
    ok(/apagado_la: o espaço da nuvem está cheio/.test(await pg.textContent("#nuvem-aviso")), "um erro: o aviso com o nome do circuito");
    falha = null;

    // em inglês
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300);
    const en = await pg.evaluate(() => document.querySelector(".nuvem-painel").innerText);
    ok(/Your circuits in the cloud/.test(en) && /Sync all/.test(en) && /newer version in the cloud/.test(en) && /Restore and upload/.test(en), "em inglês: Sync all, newer version in the cloud, Restore and upload…");
    await pg.evaluate(() => maisimI18n.muda("pt"));
    ok(!erros.length, `sem erros de JS nem diálogos ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message.split("\n")[0]}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
