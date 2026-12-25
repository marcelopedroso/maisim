// um circuito que veio de outra pessoa (instância de teste 7201): o .ipes, o .controle.json e o .scope.json dele com aspas
// e marcação HTML nos textos (o nome e o rótulo de um componente, o rótulo de uma conexão, o nó que um medidor mede, a unidade
// e os números dos parâmetros e dos acionamentos, os títulos do layout do scope). A marcação não roda nada: é um elemento
// com o atributo data-marca. Em cada tela — a dica ao passar o mouse, as propriedades do componente e da conexão, o painel
// do controle com as tabelas (também com textos postos direto nos dados da página), a seção e os painéis do scope, o Abrir —
// confere: nenhum elemento com data-marca nasceu e o texto aparece como está (escapado).
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path"), zlib = require("zlib");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const ENV = require("./_servidor.js").ambiente();   // as pastas do simulador de teste (Linux: o /proc dele; Windows: o perfil)
const { SIMU_URL } = require("./_servidor.js");
const DADOS = ENV.MAISIM_DADOS, SALVOS = ENV.MAISIM_SALVOS || (DADOS && path.join(DADOS, "circuitos"));
if (!SALVOS || !(ENV.MAISIM_PERFIL === "teste" || /maisim_teste/.test(SALVOS))) { console.log("FALHA suba o servidor de teste (reinicia_servidor_teste.sh)"); process.exit(1); }
const NOME = "conteudo_de_fora", ARQ = path.join(SALVOS, NOME + ".ipes"), ARQ_WEB = ARQ.split(path.sep).join("/");
// texto com aspas e marcação HTML, que deve aparecer como texto (sem "/": os rótulos do .ipes se separam por "/")
const MARCA = '"><i data-marca>';
const CURTA = '"><b data-marca>';                       // a unidade de um parâmetro guarda até 20 caracteres
const S = SIMU_URL + "/maisim/simu/";
const post = (rota, corpo) => fetch(S + rota, { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) })
  .then((r) => r.text());                               // lida até o fim (no Windows, o fetch do Node caía sem isso)

// o circuito: o exemplo do buck com os textos trocados (a troca que não acha o que procura para o teste aqui)
const troca = (t, a, b) => { const n = t.split(a).length - 1; if (n !== 1) throw new Error(`a troca no .ipes achou ${n} vez(es): ${JSON.stringify(a)}`); return t.replace(a, () => b); };
const trocaTodas = (t, a, b) => { if (!t.includes(a)) throw new Error(`a troca no .ipes não achou: ${JSON.stringify(a)}`); return t.split(a).join(b); };
const montaCircuito = () => {
  let t = zlib.gunzipSync(fs.readFileSync(path.resolve(__dirname, "../../../exemplos/exemplo_buck.ipes"))).toString("utf8");
  const nl = t.includes("\r\n") ? "\r\n" : "\n";
  t = troca(t, `idStringDialog R.1${nl}`, `idStringDialog ${MARCA}${nl}`);                                        // o nome do resistor
  // o nó "o" (a saída: o do resistor, os fios dela e o que o VOLT.1 mede) renomeado em todo o circuito, pelo nome — não
  // pela posição no arquivo, que muda quando o exemplo é redesenhado (#437)
  t = trocaTodas(t, `labelAnfangsKnoten[] /o${nl}`, `labelAnfangsKnoten[] /${MARCA}${nl}`);
  t = trocaTodas(t, `labelEndKnoten[] /o${nl}`, `labelEndKnoten[] /${MARCA}${nl}`);
  t = trocaTodas(t, `${nl}label o${nl}`, `${nl}label ${MARCA}${nl}`);                                              // o rótulo das conexões
  t = troca(t, "parameterString[] /o/gnd/NIX_NIX_NIX", `parameterString[] /${MARCA}/gnd/NIX_NIX_NIX`);           // o nó que o VOLT.1 mede
  fs.writeFileSync(ARQ, zlib.gzipSync(Buffer.from(t, "utf8")));
  fs.writeFileSync(path.join(SALVOS, NOME + ".controle.json"), JSON.stringify({ ativo: false, Ts: 1e-4, codigo: "def passo(t, m, p, e):\n    return {}\n",
    parametros: [{ nome: "k1", valor: 1.5, unidade: CURTA }, { nome: "k2", valor: MARCA, unidade: "" }],
    acionamentos: [{ t: MARCA, alvo: "p:k1", valor: 1 }, { t: 0.001, alvo: "p:k1", valor: MARCA }, { t: 0.002, alvo: "p:k1", valor: 2 }],
    atraso: { modo: "logo", tempo: 0 }, atuacoes: [], arquivos: {}, controladores: [], rede: { latencia: 0 } }));
  fs.writeFileSync(path.join(SALVOS, NOME + ".scope.json"), JSON.stringify({ colunas: 1, itens: [{ secao: MARCA }, { titulo: MARCA, sinais: ["v_o", "i_L"], largura: 1 }] }));
};
const apaga = () => { for (const f of fs.readdirSync(SALVOS)) if (f.startsWith(NOME + ".")) fs.rmSync(path.join(SALVOS, f), { force: true }); };

(async () => {
  let b;
  try {
    apaga(); montaCircuito();
    await post("editor/abrir", { arq: ARQ_WEB, modo: "descartar" });   // o editor com este circuito (nada a perguntar ao abrir na página)
    b = await chromium.launch();
    const ctx = await b.newContext({ viewport: { width: 1600, height: 950 } }); const pg = await ctx.newPage();
    await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "0"); } catch (e) { /* ok */ } });   // editando: o painel de propriedades
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    // depois de cada passo: nenhum elemento vindo da marcação
    const limpo = async (onde) => { const n = await pg.evaluate(() => document.querySelectorAll("[data-marca]").length);
      ok(n === 0, `${onde}: a marcação ficou texto (${n} elemento(s) com data-marca)`); };
    await pg.goto(S + "?modelo=" + encodeURIComponent(ARQ_WEB));
    await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && ed.ligado, null, { timeout: 30000 });
    await pg.waitForTimeout(1500);
    await limpo("o circuito aberto e desenhado");
    const el = await pg.evaluate((m) => { const f = dados.folhas[folhaAtual];
      const r = f.elementos.findIndex((x) => x.nome === m), v = f.elementos.findIndex((x) => x.tipo === "VOLT" && x.mede[0] === m), w = f.fios.findIndex((x) => x.rotulo === m);
      return { folha: folhaAtual, r, v, w, rIn: r >= 0 ? f.elementos[r].entradas : null }; }, MARCA);
    ok(el.r >= 0 && el.v >= 0 && el.w >= 0, `os textos do arquivo chegaram à página como estão (resistor ${el.r}, medidor ${el.v}, conexão ${el.w})`);

    // ---- a dica ao passar o mouse (o nome, os nós, o que o medidor mede)
    const dica = async (i) => {
      try { await pg.hover(`#svg g.el[data-i="${i}"]`, { timeout: 3000 }); await pg.waitForTimeout(300); } catch (e) { /* fora da vista: abaixo */ }
      if (!(await pg.evaluate(() => $("dica").style.display === "block")))   // sem o mouse em cima: a mesma função, chamada direto
        await pg.evaluate((k) => dica({ clientX: 200, clientY: 200 }, dados.folhas[folhaAtual].elementos[k]), i);
      return pg.evaluate(() => ({ b: $("dica").querySelector("b").textContent, txt: $("dica").textContent }));
    };
    if (el.r >= 0) {
      const d = await dica(el.r);
      ok(d.b === MARCA && d.txt.split(MARCA).length >= 2, `a dica do resistor: o nome (e o nó) como texto (${JSON.stringify(d.b)})`);
      await limpo("a dica do resistor");
    }
    if (el.v >= 0) {
      const d = await dica(el.v);
      ok(d.txt.includes(`${MARCA} − gnd`), "a dica do medidor: o nó medido como texto");
      await limpo("a dica do medidor");
    }
    await pg.mouse.move(5, 5);

    // ---- as propriedades: o componente, o medidor (com a seção e os painéis do scope) e a conexão
    if (el.r >= 0) {
      await pg.evaluate((k) => seleciona(dados.folhas[folhaAtual].elementos[k]), el.r);
      await pg.waitForFunction((m) => $("props").querySelector("h3") && $("props").querySelector("h3").textContent === m, MARCA, { timeout: 10000 }).catch(() => {});
      await pg.waitForFunction(() => !/^(lendo|reading)/i.test(($("p-params") || {}).textContent || ""), null, { timeout: 15000 }).catch(() => {});
      const p = await pg.evaluate(() => ({ h3: $("props").querySelector("h3").textContent, nome: $("p-nome").value,
        no: ($("props").querySelector('input[data-in="0"]') || {}).value }));
      ok(p.h3 === MARCA && p.nome === MARCA, "propriedades do resistor: o título e o campo do nome com o texto como está");
      ok(el.rIn && el.rIn[0] === MARCA ? p.no === MARCA : p.no === (el.rIn || [""])[0], `propriedades do resistor: o nó do 1º terminal como texto (${JSON.stringify(p.no)})`);
      await limpo("as propriedades do resistor");
    }
    if (el.v >= 0) {
      await pg.evaluate((k) => seleciona(dados.folhas[folhaAtual].elementos[k]), el.v);
      await pg.waitForSelector("#m-n1", { timeout: 10000 });
      // a seção e os painéis esperam o padrão do circuito (o .scope.json, pedido ao mostrar o medidor)
      await pg.waitForFunction(() => padraoLayout.chave === circuitoDoLayout() && document.querySelector("#p-paineis span[title]")
        && !document.querySelector("#p-paineis input[disabled]"), null, { timeout: 15000 }).catch(() => {});
      const p = await pg.evaluate(() => ({ n1: $("m-n1").value, secoes: [...document.querySelectorAll("#p-secao option[data-secao]")].map((o) => o.dataset.secao),
        paineis: [...document.querySelectorAll("#p-paineis span[title]")].map((s) => s.getAttribute("title")) }));
      ok(p.n1 === MARCA, "propriedades do medidor: o nó medido no campo, como texto");
      ok(p.secoes.includes(MARCA) && p.paineis.includes(MARCA), `o layout do scope (.scope.json): a seção e o título do painel como texto (${p.secoes.length} seção(ões), ${p.paineis.length} painel(is))`);
      await limpo("as propriedades do medidor e o layout do scope");
    }
    if (el.w >= 0) {
      await pg.evaluate((k) => selecionaFio(dados.folhas[folhaAtual].fios[k]), el.w);
      await pg.waitForSelector("#f-rot", { timeout: 10000 });
      ok(await pg.evaluate(() => $("f-rot").value) === MARCA, "propriedades da conexão: o rótulo no campo, como texto");
      await limpo("as propriedades da conexão");
    }
    await pg.evaluate(() => seleciona(null));

    // ---- o painel do controle: os parâmetros e os acionamentos (o servidor tira o que não é número; o resto é texto)
    if (!(await pg.evaluate(() => typeof ctl !== "undefined" && ctl.carregado))) await pg.click("#bt-ctl");
    await pg.waitForFunction(() => typeof ctl !== "undefined" && ctl.carregado, null, { timeout: 30000 });
    await pg.evaluate(() => mostraTabela("par")); await pg.waitForSelector("#ctl-par .ctl-par", { timeout: 15000 });
    const par = await pg.$$eval("#ctl-par .ctl-par", (rs) => rs.map((r) => ({ nome: r.querySelector('[data-k="nome"]').value, valor: r.querySelector('[data-k="valor"]').value,
      un: r.querySelector('[data-k="unidade"]').value })));
    ok(par.length === 1 && par[0].nome === "k1" && Number(par[0].valor) === 1.5 && par[0].un === CURTA,
      `parâmetros: só o de valor numérico, o número no campo e a unidade como texto (${JSON.stringify(par)})`);
    await limpo("a tabela de parâmetros");
    await pg.evaluate(() => mostraTabela("ac")); await pg.waitForSelector("#ctl-ac .ctl-ac", { timeout: 15000 });
    const ac = await pg.$$eval("#ctl-ac .ctl-ac", (rs) => rs.map((r) => [r.querySelector('[data-k="t"]').value, r.querySelector('[data-k="valor"]').value]));
    ok(ac.length === 1 && Number(ac[0][0]) === 0.002 && Number(ac[0][1]) === 2, `acionamentos: só o de números válidos, os números nos campos (${JSON.stringify(ac)})`);
    await limpo("a tabela de acionamentos");
    // os textos postos direto nos dados da página (o servidor já os tira do arquivo; aqui, a página escapa sozinha): o valor
    // de um parâmetro, o instante e o valor de um acionamento e um alvo que não existe
    const direto = await pg.evaluate((m) => { const c = ctl.dados.controle, antes = JSON.stringify({ p: c.parametros, a: c.acionamentos });
      c.parametros = [{ nome: "k1", valor: m, unidade: m }]; c.acionamentos = [{ t: m, alvo: "p:k1", valor: m }, { t: 0.1, alvo: m, valor: 1 }];
      desenhaLigacoes();
      const r = { par: [...document.querySelectorAll('#ctl-par .ctl-par input[data-k="valor"], #ctl-par .ctl-par input[data-k="unidade"]')].map((x) => x.value),
        ac: [...document.querySelectorAll('#ctl-ac .ctl-ac input[data-k="t"], #ctl-ac .ctl-ac input[data-k="valor"]')].map((x) => x.value),
        alvo: [...document.querySelectorAll('#ctl-ac select[data-k="alvo"] option')].map((o) => o.value),
        el: document.querySelectorAll("[data-marca]").length };
      const v = JSON.parse(antes); c.parametros = v.p; c.acionamentos = v.a; desenhaLigacoes();
      return r; }, MARCA);
    ok(direto.el === 0 && direto.par.length === 2 && direto.par.every((v) => v === MARCA) && direto.ac.length === 4 && direto.ac.filter((v) => v === MARCA).length === 2
       && direto.alvo.includes(MARCA), `as tabelas do controle com textos postos direto: tudo como texto (${JSON.stringify(direto)})`);
    await limpo("as tabelas do controle com textos postos direto");
    await pg.evaluate(() => fechaTabela());

    // ---- o Abrir do editor
    await pg.click("#bt-modelo"); await pg.waitForSelector(".lista-abrir .op", { timeout: 10000 });
    await pg.fill(".busca-abrir", NOME); await pg.waitForTimeout(400);
    ok((await pg.$$eval(".lista-abrir .op", (xs) => xs.map((x) => x.textContent))).some((t) => t.includes(NOME)), "o Abrir lista o circuito");
    await limpo("o Abrir");
    await pg.keyboard.press("Escape");
    ok(!erros.length, `sem erro na página do editor (${erros.join(" | ")})`);
  } catch (e) { ok(false, "o teste caiu: " + (e.stack || e.message)); }
  finally {
    if (b) await b.close();
    // o editor de volta ao exemplo (sem o circuito deste teste aberto) e nada dele no disco nem nos Recentes
    try { await post("editor/abrir", { arq: "exemplos/exemplo_buck.ipes", modo: "descartar" }); } catch (e) { /* o servidor caiu: nada a desfazer nele */ }
    try { apaga(); } catch (e) { /* ok */ }
    try { const f = path.join(DADOS, "recentes.json"), rec = JSON.parse(fs.readFileSync(f, "utf8"));
      for (const k of Object.keys(rec)) if (k.replace(/\\/g, "/") === ARQ_WEB) delete rec[k];
      fs.writeFileSync(f, JSON.stringify(rec)); } catch (e) { /* sem recentes */ }
    console.log(falhas ? `${falhas} falha(s)` : "tudo certo"); process.exit(falhas ? 1 : 0);
  }
})();
