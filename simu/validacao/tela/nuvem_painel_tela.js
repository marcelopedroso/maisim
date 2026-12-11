// o painel Nuvem do MaiSim desktop, na janela da conta (instância de teste 7201). As respostas do servidor (conta/estado,
// conta/nuvem e as ações) são simuladas aqui: a lógica de cada estado é do nuvem_desktop_offline; este confere a tela — uma
// linha por circuito com o estado e os botões certos (igual sem botão; só aqui e mudou aqui: Enviar; novo e versão nova na
// nuvem: Baixar; os dois mudaram: Enviar a daqui / Baixar a da nuvem; está na nuvem e não neste PC: Baixar / Apagar da
// nuvem; na lixeira de lá: Restaurar e enviar), o aviso do circuito aberto, as confirmações (Apagar da nuvem; Baixar a da
// nuvem num conflito), o resumo do Sincronizar tudo, os erros e o inglês.
const { chromium } = require("playwright");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const C = (nome, estado, acoes, extra = {}) => ({ nome, estado, acoes, aberto: false, versao: 3, data: "2026-12-09T15:00:00Z", data_local: "2026-12-08T10:00:00Z", tamanho: 4200, erro: null, ...extra });
let sit = { usado: 143000, limite: 2 ** 30, ultima: null, circuitos: [
  C("buck", "igual", []), C("boost", "so_aqui", ["enviar"], { data: null }), C("ponte_h", "mudou_aqui", ["enviar"], { data_local: "2026-12-10T10:00:00Z" }), C("retificador", "mudou_la", ["baixar"], { aberto: true }),
  C("novo_la", "so_la", ["baixar"]), C("inversor", "conflito", ["enviar", "baixar"]), C("antigo", "sumiu_aqui", ["baixar", "apagar"]),
  C("apagado_la", "na_lixeira_la", ["enviar"]) ] };
const pedidos = [];
let pendEstado = 0, estadoPedidos = 0;                  // o conta/estado simulado: quantos circuitos daqui para enviar; quantas consultas

(async () => {
  let b;
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1400, height: 950 }, colorScheme: "light" }); const pg = await ctx.newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const json = (r, d, st = 200) => r.fulfill({ status: st, contentType: "application/json", body: JSON.stringify(d) });
    let falha = null;
    await pg.route("**/conta/estado*", (r) => { estadoPedidos++; return json(r, { disponivel: true, conectada: true, email: "ana@exemplo.com", plano: "free", usado: sit.usado, limite: sit.limite, aparelho: "lab-03 (Windows)", erro: "", endereco: "https://maisim.io", pendentes: pendEstado }); });
    await pg.route("**/conta/nuvem", (r) => json(r, sit));
    let atraso = 0;                                     // ms: um envio que demora, para ver o "Enviando 1 de 2" e o Parar
    await pg.route("**/conta/nuvem/*", async (r) => {
      const acao = r.request().url().split("/").pop(), corpo = JSON.parse(r.request().postData() || "{}"); pedidos.push([acao, corpo.nome || ""]);
      if (atraso) await new Promise((ok_) => setTimeout(ok_, atraso));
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
    ok(L.buck.ic === "✓" && /^sincronizado · mudou /.test(L.buck.det) && !L.buck.bts.length, `igual: ✓ sincronizado, a data, sem botão (${L.buck.det})`);
    ok(L.boost.bts.join() === "Enviar" && /para enviar · só neste aparelho/.test(L.boost.det) && L.ponte_h.bts.join() === "Enviar" && /para enviar · mudou neste aparelho/.test(L.ponte_h.det), "só aqui e mudou aqui: Enviar");
    ok(L.novo_la.bts.join() === "Baixar" && /para baixar · só na nuvem/.test(L.novo_la.det) && L.retificador.bts.join() === "Baixar" && /para baixar · versão nova na nuvem/.test(L.retificador.det),
      "novo e versão nova na nuvem: Baixar");
    ok(/aberto no editor: Baixar fecha, baixa e abre de novo/.test(L.retificador.det), "o circuito aberto: a linha diz que o Baixar fecha, baixa e abre de novo");
    ok(L.inversor.bts.join() === "Enviar a daqui,Baixar a da nuvem" && /conflito · mudou aqui e na nuvem/.test(L.inversor.det), "os dois mudaram: Enviar a daqui / Baixar a da nuvem");
    ok(L.antigo.bts.join() === "Baixar,Apagar da nuvem" && /na nuvem · não está mais neste aparelho/.test(L.antigo.det), "sumiu daqui: Baixar / Apagar da nuvem");
    ok(L.apagado_la.bts.join() === "Restaurar e enviar" && /na lixeira da nuvem/.test(L.apagado_la.det), "na lixeira de lá: Restaurar e enviar");
    const cab = await pg.evaluate(() => document.querySelector(".nuvem-painel h4").textContent);
    ok(/7 para sincronizar/.test(cab) && /nada sobe nem desce sozinho/.test(await pg.evaluate(() => document.querySelector(".nuvem-painel").innerText)), `o título conta o que falta (${cab}) e explica que é manual`);
    await (await pg.$(".modal.conta")).screenshot({ path: "nuvem_painel.png" });

    // os grupos (Marcelo, 10/12): o que falta sincronizar sempre em cima; dentro, os mais recentes primeiro (ponte_h mudou aqui
    // hoje); a ordem por nome; os filtros; a busca
    const ordemTela = () => pg.evaluate(() => [...document.querySelectorAll(".nuvem-lista > *")].filter((x) => !x.hidden && !x.classList.contains("nuvem-nenhum"))
      .map((x) => x.classList.contains("nuvem-grupo") ? "#" + x.textContent : x.querySelector("b").textContent));
    let o = await ordemTela();
    ok(o[0] === "#Para sincronizar · 7" && o[1] === "ponte_h" && o.indexOf("#Sincronizados · 1") === 8 && o[9] === "buck",
       `os pendentes em cima, o mais recente primeiro; depois os sincronizados (${o.join(" ")})`);
    await pg.selectOption("#nuvem-ordem", "nome"); o = await ordemTela();
    ok(o.slice(1, 8).join() === "antigo,apagado_la,boost,inversor,novo_la,ponte_h,retificador" && await pg.evaluate(() => localStorage.getItem("maisim-nuvem-ordem")) === "nome",
       "Nome: em ordem alfabética dentro de cada grupo, e a escolha fica guardada");
    await pg.selectOption("#nuvem-ordem", "recentes");
    const chips = await pg.evaluate(() => [...document.querySelectorAll(".nuvem-chip")].map((x) => x.textContent));
    ok(chips.join("|") === "Todos|Para sincronizar · 7|Conflitos · 1|Só na nuvem · 2", `os filtros, com quantos há (${chips.join(" | ")})`);
    await pg.click('[data-filtro="conflito"]'); o = await ordemTela();
    ok(o.join() === "#Para sincronizar · 1,inversor", `Conflitos: só o inversor (${o})`);
    await pg.click('[data-filtro="la"]'); o = await ordemTela();
    ok(o.slice(1).sort().join() === "antigo,novo_la", `Só na nuvem: o novo de lá e o que sumiu daqui (${o})`);
    await pg.click('[data-filtro="todos"]');
    await pg.fill("#nuvem-busca", "bo"); o = await ordemTela();
    ok(o.join() === "#Para sincronizar · 7,boost" && await pg.evaluate(() => document.activeElement.id) === "nuvem-busca", `a busca: só boost, o grupo vazio some e o cursor fica no campo (${o})`);
    await pg.fill("#nuvem-busca", "zzz");
    ok(await pg.isVisible(".nuvem-nenhum"), "nada com a busca: o aviso");
    await pg.fill("#nuvem-busca", "");
    ok((await ordemTela()).length === 10, "busca vazia: todos de volta");

    // Enviar um
    await pg.click('[data-nuvem="enviar"][data-nome="boost"]'); await pronto(); await pg.waitForSelector("#nuvem-resumo");
    ok(pedidos.at(-1).join() === "enviar,boost" && /1 enviado/.test(await pg.textContent("#nuvem-resumo")) && (await linhas()).boost.ic === "✓", "Enviar: o pedido, o resumo e a linha fica ✓");
    // Apagar da nuvem pede confirmação (Cancelar não faz nada)
    const n0 = pedidos.length;
    await pg.click('[data-nuvem="apagar"][data-nome="antigo"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    const conf = await pg.evaluate(() => document.querySelector(".modal-fundo:last-child").innerText);
    ok(/Apagar antigo da nuvem\?/.test(conf) && /lixeira do maisim\.cloud por 30 dias/.test(conf), "Apagar da nuvem: a confirmação explica a lixeira de 30 dias");
    ok(!!(await pg.waitForSelector(".modal-fundo:last-child .m-ok.perigo", { timeout: 3000 }).catch(() => null)), "e o botão Apagar da nuvem é vermelho");
    await pg.keyboard.press("Escape"); await pg.waitForTimeout(300);
    ok(pedidos.length === n0, "cancelar a confirmação: nada é pedido");
    await pg.click('[data-nuvem="apagar"][data-nome="antigo"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForFunction(() => !document.querySelector('[data-nome="antigo"]'));
    ok(pedidos.at(-1).join() === "apagar,antigo", "confirmado: apagado da nuvem e some da lista");
    // Baixar a da nuvem num conflito pede confirmação
    await pg.click('[data-nuvem="baixar"][data-nome="inversor"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    const conf2 = await pg.evaluate(() => document.querySelector(".modal-fundo:last-child").innerText);
    ok(/inversor mudou aqui e na nuvem/.test(conf2) && /lixeira do MaiSim/.test(conf2), "Baixar a da nuvem num conflito: a confirmação diz que a daqui vai para a lixeira do MaiSim");
    ok(!!(await pg.$(".modal-fundo:last-child .m-ok.primario")) && !(await pg.$(".modal-fundo:last-child .m-ok.perigo")),
       "e o botão Baixar a da nuvem não é vermelho (o vermelho é só para apagar e sair)");
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForFunction(() => !conta.fazendo && !conta.nuvemLendo); await pronto();
    ok(pedidos.at(-1).join() === "baixar,inversor", "confirmado: baixa a da nuvem");

    // Sincronizar tudo, um circuito por vez: "Enviando 1 de 2: ponte_h", a linha da vez marcada, Parar no lugar de Atualizar;
    // o aberto no editor e os que pedem decisão ficam; no fim, o resumo
    const n0t = pedidos.length; atraso = 700;
    await pg.click("#nuvem-tudo"); await pg.waitForSelector("#nuvem-progresso");
    const prog = await pg.evaluate(() => ({ p: document.querySelector("#nuvem-progresso").textContent, bt: document.querySelector("#nuvem-tudo").textContent,
      parar: !!document.querySelector("#nuvem-parar"), vez: [...document.querySelectorAll(".nuvem-item.vez b")].map((b) => b.textContent),
      det: (document.querySelector(".nuvem-item.vez small") || {}).textContent }));
    ok(/Enviando 1 de 2: ponte_h/.test(prog.p) && /Sincronizando 1 de 2/.test(prog.bt) && prog.parar && prog.vez.join() === "ponte_h" && /enviando/.test(prog.det),
       `o progresso: ${prog.p} · ${prog.bt} · a linha da vez (${prog.vez}: ${prog.det}) · Parar`);
    await pg.screenshot({ path: "nuvem_enviando.png", clip: await (await pg.$(".modal.conta")).boundingBox() });
    await pg.waitForFunction(() => /Baixando 2 de 2: novo_la/.test((document.querySelector("#nuvem-progresso") || {}).textContent || ""), null, { timeout: 5000 }).catch(() => {});
    ok(/Baixando 2 de 2: novo_la/.test(await pg.textContent("#nuvem-progresso").catch(() => "")) && (await linhas()).ponte_h.ic === "✓", "o segundo: Baixando 2 de 2, e ponte_h já com ✓");
    await pg.waitForSelector("#nuvem-resumo", { timeout: 10000 }); atraso = 0;
    const res = await pg.textContent("#nuvem-resumo");
    ok(pedidos.slice(n0t).map((x) => x.join()).join(";") === "enviar,ponte_h;baixar,novo_la" && /1 enviado/.test(res) && /1 baixado/.test(res) && /2 esperam a sua escolha/.test(res),
       `Sincronizar tudo: um pedido por circuito, nada do aberto (retificador) nem dos que pedem decisão; o resumo (${res})`);
    await (await pg.$(".modal.conta")).screenshot({ path: "nuvem_painel_depois.png" });

    // Parar: termina o da vez e não começa o próximo
    sit = { ...sit, circuitos: [...sit.circuitos, C("p1", "so_aqui", ["enviar"]), C("p2", "so_aqui", ["enviar"]), C("p3", "so_aqui", ["enviar"])] };
    await pg.click("#nuvem-ler"); await pg.waitForSelector('[data-nome="p3"]');
    const n0p = pedidos.length; atraso = 700;
    await pg.click("#nuvem-tudo"); await pg.waitForSelector("#nuvem-parar"); await pg.click("#nuvem-parar");
    await pg.waitForSelector("#nuvem-resumo", { timeout: 10000 }); atraso = 0;
    const rp = await pg.textContent("#nuvem-resumo");
    ok(pedidos.slice(n0p).map((x) => x.join()).join(";") === "enviar,p1" && /1 enviado/.test(rp), `Parar: só o da vez foi (${pedidos.slice(n0p).map((x) => x[1])}; ${rp})`);

    // um erro (espaço cheio) aparece com o nome do circuito
    falha = "espaco_cheio";
    await pg.click('[data-nuvem="enviar"][data-nome="apagado_la"]'); await pg.waitForSelector("#nuvem-aviso");
    ok(/apagado_la: o espaço da nuvem está cheio/.test(await pg.textContent("#nuvem-aviso")), "um erro: o aviso com o nome do circuito");
    falha = null;

    // Baixar o circuito aberto no editor (Marcelo, 10/12: mudou no celular e o PC recusava "feche e baixe de novo"): a
    // pergunta, e com o sim o fechar do editor, o pedido e o circuito aberto de novo, no mesmo modo; cancelado o fechar (as
    // mudanças não salvas), nada é baixado. O fechar, a lista e o abrir do editor são anotados aqui (o Gecko de teste tem outro)
    await pg.evaluate(() => { window._ed = []; ed.abertoSel = "circuitos/retificador.ipes"; ed.ligado = true;
      const o = document.createElement("option"); o.value = "circuitos/retificador.ipes"; o.textContent = "retificador"; $("sel-modelo").appendChild(o); $("sel-modelo").value = o.value;
      window.fechaCircuito = async () => { _ed.push("fechar"); if (!window._cancelaFechar) ed.abertoSel = null; };
      window.recarregaModelos = async (v) => { _ed.push("lista:" + v); };
      window.liga = async (on) => { _ed.push("liga:" + on + ":" + $("sel-modelo").value); };
      window.carrega = async (a) => { _ed.push("carrega:" + a); }; });
    const nb = pedidos.length;
    await pg.click('[data-nuvem="baixar"][data-nome="retificador"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    const conf3 = await pg.evaluate(() => document.querySelector(".modal-fundo:last-child").innerText);
    ok(/retificador está aberto no editor/.test(conf3) && /fecha o circuito, baixa e abre de novo/.test(conf3) && /Fechar, baixar e abrir/.test(conf3)
       && !(await pg.$(".modal-fundo:last-child .m-ok.perigo")), "Baixar o aberto: a pergunta (Fechar, baixar e abrir), sem vermelho");
    await pg.keyboard.press("Escape"); await pg.waitForTimeout(300);
    ok(pedidos.length === nb && !(await pg.evaluate(() => _ed.length)), "cancelar a pergunta: nada é fechado nem baixado");
    await pg.evaluate(() => { window._cancelaFechar = true; });
    await pg.click('[data-nuvem="baixar"][data-nome="retificador"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForSelector("#nuvem-aviso");
    ok(pedidos.length === nb && /retificador continua aberto no editor: nada foi baixado/.test(await pg.textContent("#nuvem-aviso")),
       "o fechar cancelado (mudanças não salvas): nada é baixado, e o aviso diz que continua aberto");
    await pg.evaluate(() => { window._cancelaFechar = false; window._ed = []; ed.abertoSel = "circuitos/retificador.ipes"; });
    await pg.click('[data-nuvem="baixar"][data-nome="retificador"]'); await pg.waitForFunction(() => document.querySelectorAll(".modal-fundo").length === 2);
    await pg.click(".modal-fundo:last-child .m-ok"); await pg.waitForFunction(() => !conta.fazendo && !conta.nuvemLendo); await pronto();
    await pg.waitForFunction(() => _ed.length >= 3, null, { timeout: 5000 }).catch(() => null);
    const passos = await pg.evaluate(() => _ed.join(" → "));
    ok(pedidos.at(-1).join() === "baixar,retificador" && passos === "fechar → lista:circuitos/retificador.ipes → liga:true:circuitos/retificador.ipes",
       `com o sim: fecha, baixa e abre de novo, editando como estava (${passos})`);
    sit = { ...sit, circuitos: sit.circuitos.map((c) => (c.nome === "retificador" ? { ...c, estado: "mudou_la", acoes: ["baixar"] } : c)) };   // (o inglês, no fim, procura a versão nova na nuvem)
    await pg.click("#nuvem-ler"); await pg.waitForFunction(() => !conta.nuvemLendo && conta.nuvem && conta.nuvem.circuitos.some((c) => c.nome === "retificador" && c.estado === "mudou_la"));

    // o Apagar da página inicial: "Apagar da nuvem também" só para um circuito já sincronizado; marcado, vai no pedido
    const H = await ctx.newPage(); const apagou = [];
    H.on("pageerror", (e) => erros.push(e.message)); H.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const M = (nome) => ({ nome: nome + ".ipes", arq: `circuitos/${nome}.ipes`, grupo: "Meus circuitos", id_grupo: "meus", apagavel: true, alterado: 1765300000 });
    await H.route("**/maisim/simu/modelos", (r) => json(r, [M("buck"), M("boost")]));
    await H.route("**/maisim/simu/editor/aberto", (r) => json(r, { aberto: null }));
    await H.route("**/conta/nuvem/tem*", (r) => json(r, /buck/.test(decodeURIComponent(r.request().url())) ? { tem: true, id: "c-buck" } : { tem: false, id: null }));
    await H.route("**/editor/apagar_arquivo", (r) => { const c = JSON.parse(r.request().postData()); apagou.push(c);
      json(r, { apagado: c.arq, lixeira: null, biblioteca: [], ...(c.da_nuvem ? { nuvem: "apagado" } : {}) }); });
    await H.goto("http://localhost:7200/"); await H.waitForSelector('#lista-circ button.apagar[data-arq="circuitos/boost.ipes"]', { timeout: 20000 });
    await H.click('#lista-circ button.apagar[data-arq="circuitos/boost.ipes"]'); await H.waitForSelector(".modal-fundo .m-ok");
    ok(!(await H.$(".modal-fundo #ap-nuvem")), "Apagar um circuito que nunca foi para a nuvem: sem a pergunta da nuvem");
    await H.click(".modal-fundo .m-ok"); await H.waitForTimeout(300);
    ok(apagou.at(-1) && apagou.at(-1).arq === "circuitos/boost.ipes" && apagou.at(-1).da_nuvem === false, "e o pedido vai sem da_nuvem");
    await H.click('#lista-circ button.apagar[data-arq="circuitos/buck.ipes"]'); await H.waitForSelector(".modal-fundo #ap-nuvem");
    const txt = await H.evaluate(() => document.querySelector(".modal-fundo .modal").innerText);
    ok(/Apagar da nuvem também/.test(txt) && /lixeira do maisim\.cloud, 30 dias/.test(txt) && !(await H.isChecked(".modal-fundo #ap-nuvem")),
       "já sincronizado: \"Apagar da nuvem também\" (lixeira de 30 dias), desmarcado");
    await H.check(".modal-fundo #ap-nuvem");
    await (await H.$(".modal-fundo .modal")).screenshot({ path: "nuvem_apagar_tambem.png" });
    await H.click(".modal-fundo .m-ok"); await H.waitForTimeout(300);
    ok(apagou.at(-1) && apagou.at(-1).arq === "circuitos/buck.ipes" && apagou.at(-1).da_nuvem === "c-buck", "marcado: o pedido vai com o id que a pergunta viu (não o nome)");
    await H.close();

    // o aviso no ícone da nuvem (Marcelo, 10/12): conectada e com circuitos daqui para enviar, a bolinha verde leva a seta ↑
    // (o botão do topo e o trilho) e o rótulo diz quantos; salvar consulta de novo na hora; sem nada para enviar, só a bolinha.
    // Pela página (7200): o trilho só existe nela
    const R = await ctx.newPage();
    R.on("pageerror", (e) => erros.push(e.message)); R.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await R.route("**/conta/estado*", (r) => { estadoPedidos++; return json(r, { disponivel: true, conectada: true, email: "ana@exemplo.com", plano: "free", usado: sit.usado, limite: sit.limite, aparelho: "lab-03 (Windows)", erro: "", endereco: "https://maisim.io", pendentes: pendEstado }); });
    await R.goto("http://localhost:7200/maisim/simu/");
    await R.waitForSelector("#maisim-nav .item.conta.conectada", { timeout: 30000 });
    await R.waitForFunction(() => typeof contaSalvou === "function" && typeof conta !== "undefined" && conta.estado, null, { timeout: 30000 });
    const aviso = () => R.evaluate(() => { const t = document.getElementById("bt-conta"), n = document.querySelector("#maisim-nav .item.conta");
      return { topo: t.classList.contains("pendente"), titulo: t.title, seta: getComputedStyle(t, "::after").content,
        trilho: !!(n && n.classList.contains("pendente")), rotulo: n ? n.getAttribute("aria-label") : "", setaTrilho: n ? getComputedStyle(n.querySelector(".ponto"), "::after").content : "" }; });
    let A = await aviso();
    ok(!A.topo && !A.trilho && !/para enviar/.test(A.titulo + A.rotulo), "nada para enviar: só a bolinha verde, sem seta");
    pendEstado = 2;
    const antesSalvar = estadoPedidos;
    await R.evaluate(() => contaSalvou());               // o que o salvar do editor chama depois de gravar
    await R.waitForFunction(() => document.querySelector("#maisim-nav .item.conta.pendente") && document.getElementById("bt-conta").classList.contains("pendente"), null, { timeout: 5000 }).catch(() => null);
    A = await aviso();
    ok(estadoPedidos > antesSalvar, "salvar consulta o estado da conta na hora (sem esperar os 2 min)");
    ok(A.topo && A.seta.includes("↑") && /2 circuitos para enviar/.test(A.titulo), `2 para enviar: o botão do topo com a seta (${A.titulo})`);
    ok(A.trilho && A.setaTrilho.includes("↑") && /2 circuitos para enviar/.test(A.rotulo), `e o trilho também, com a seta e o rótulo (${A.rotulo})`);
    await R.screenshot({ path: "nuvem_aviso_pendente.png" });
    pendEstado = 1; await R.evaluate(() => atualizaConta());
    await R.waitForFunction(() => /1 circuito para enviar/.test(document.getElementById("bt-conta").title), null, { timeout: 5000 }).catch(() => null);
    ok(/1 circuito para enviar/.test((await aviso()).titulo), "1 para enviar: o rótulo no singular");
    pendEstado = 0; await R.evaluate(() => atualizaConta());
    await R.waitForFunction(() => !document.querySelector("#maisim-nav .item.conta.pendente"), null, { timeout: 5000 }).catch(() => null);
    A = await aviso();
    ok(!A.topo && !A.trilho, "enviado tudo: a seta some, fica a bolinha verde");
    await R.close();

    // no celular: a casca pede a conta ao editor ({cmd: "conta"}) e abre a mesma janela, em tela cheia
    const P = await ctx.newPage(); await P.setViewportSize({ width: 390, height: 844 });
    P.on("pageerror", (e) => erros.push(e.message)); P.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await P.route("**/conta/estado*", (r) => json(r, { disponivel: true, conectada: true, email: "ana@exemplo.com", plano: "free", usado: sit.usado, limite: sit.limite, aparelho: "celular (Android)", erro: "", endereco: "https://maisim.io" }));
    await P.route("**/conta/nuvem", (r) => json(r, sit));
    await P.goto("http://localhost:7201/maisim/simu/?movel=1");
    await P.waitForFunction(() => typeof abreJanelaConta === "function" && typeof conta !== "undefined" && conta.estado, null, { timeout: 30000 });
    for (let i = 0; i < 30 && !(await P.$(".modal.conta .nuvem-item")); i++) {   // (o editor do celular liga o ouvido depois de abrir)
      await P.evaluate(() => postMessage({ cmd: "conta" }, location.origin)); await P.waitForTimeout(500); }
    ok(!!(await P.waitForSelector(".modal.conta .nuvem-item", { timeout: 5000 }).catch(() => null)), "celular: o pedido da casca abre a conta com o painel Nuvem");
    await P.screenshot({ path: "nuvem_painel_celular.png" });
    await P.close();

    // o plano da nuvem (o /eu do maisim.io): grátis com "N de 10 circuitos", o botão Assinar o Cloud (para o endereço do
    // próprio maisim.io) e, no limite, o aviso; a linha que não subiu pelo limite diz isso; com o Cloud, nada disso
    const G = await ctx.newPage(); G.on("pageerror", (e) => erros.push(e.message));
    let pn = { plano_nuvem: "free", circuitos: 10, limite_circuitos: 10, assinar: "https://maisim.io/planos#cloud" };
    await G.route("**/conta/estado*", (r) => json(r, { disponivel: true, conectada: true, email: "ana@exemplo.com", plano: "plus", usado: 1600000, limite: 2 ** 30,
      aparelho: "lab-03 (Windows)", erro: "", endereco: "https://maisim.io", pendentes: 1, ...pn }));
    await G.route("**/conta/nuvem", (r) => json(r, { usado: 1600000, limite: 2 ** 30, ultima: null, circuitos: [
      { nome: "decimo_primeiro", estado: "so_aqui", acoes: ["enviar"], aberto: false, versao: null, data: null, data_local: "2026-12-10T20:00:00Z", tamanho: 900, erro: "limite" }] }));
    await G.goto("http://localhost:7201/maisim/simu/");
    await G.waitForFunction(() => typeof conta !== "undefined" && conta.estado && conta.estado.conectada, null, { timeout: 30000 });
    await G.click("#bt-conta"); await G.waitForSelector(".nuvem-item", { timeout: 15000 });
    const alt = await G.locator(".modal.conta .cla-alt").first().textContent(), assinar = G.locator("#conta-assinar");
    ok(/^Plano grátis · 10 de 10 circuitos/.test(alt) && await assinar.textContent() === "Assinar o Cloud ↗" && await assinar.getAttribute("href") === "https://maisim.io/planos#cloud"
       && !(await assinar.evaluate((x) => x.classList.contains("perigo"))), `grátis: "${alt}", o botão Assinar o Cloud para o maisim.io`);
    ok(/Chegou aos 10 circuitos do plano grátis/.test(await G.locator("#conta-limite").textContent()), "no limite: o aviso de que os novos ficam só neste aparelho");
    ok(/passou do limite de circuitos do plano grátis/.test(await G.locator(".nuvem-item small").textContent()), "a linha que não subiu pelo limite diz isso");
    await (await G.$(".modal.conta")).screenshot({ path: "nuvem_painel_gratis.png" });
    pn = { plano_nuvem: "free", circuitos: 3, limite_circuitos: 10, assinar: "https://outro.exemplo/x" };
    await G.evaluate(() => atualizaConta(true)); await G.waitForFunction(() => conta.estado && conta.estado.circuitos === 3);
    await G.waitForFunction(() => /3 de 10/.test(document.querySelector(".modal.conta .cla-alt").textContent));
    ok(!(await G.$("#conta-limite")) && await G.locator("#conta-assinar").getAttribute("href") === "https://maisim.io/planos#cloud",
       "abaixo do limite: sem o aviso; um endereço de assinar de fora do maisim.io é trocado pelo do próprio maisim.io");
    pn = { plano_nuvem: "cloud", circuitos: 29, limite_circuitos: null, assinar: "https://maisim.io/planos#cloud" };
    await G.evaluate(() => atualizaConta(true)); await G.waitForFunction(() => conta.estado && conta.estado.plano_nuvem === "cloud");
    await G.waitForFunction(() => /^Plano Cloud/.test(document.querySelector(".modal.conta .cla-alt").textContent));
    ok(!(await G.$("#conta-assinar")) && !(await G.$("#conta-limite")), "com o Cloud: Plano Cloud, sem Assinar nem aviso");
    await G.close();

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
