// abrir um circuito que o servidor recusa (o controle passa dos limites: 55 arquivos em C), na instância de teste (7200 → 7201).
// Achado no teste com os circuitos da tese, em 26/12: o motivo saía cortado no alto e a página mostrava o nome do recusado, como se
// ele estivesse aberto. Confere: o motivo inteiro numa janela; com outro circuito no editor, a página volta a ele, com a mudança
// por salvar e a edição ligada; pelo endereço, sem outro nesta página, só mostra o desenho, com o cadeado fechado; nada muda no disco
const fs = require("fs"), path = require("path");
const { chromium } = require("playwright");
const { PAGINA_URL, SIMU_URL, PASTA_SALVOS } = require("./_servidor.js");
const { caminho } = require("./_edicao.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const B = PAGINA_URL + "/maisim/simu/";
const api = (rota, corpo) => fetch(SIMU_URL + "/maisim/simu/" + rota, corpo ? { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify(corpo) } : {}).then(async (r) => ({ st: r.status, ...(await r.json()) }));
const A = path.join(PASTA_SALVOS, "recusado_a.ipes"), R = path.join(PASTA_SALVOS, "recusado_muitos_c.ipes"), RC = R.replace(/\.ipes$/, ".controle.json");
(async () => {
  let b;
  try {
    await api("editor/novo", { modo: "descartar" });
    await api("editor/cmd", { op: "CREATE", args: ["R.1", 10, 10, "R"] });
    await api("editor/salvar", { nome: "recusado_a", pasta: "circuitos", sobrescrever: true });
    fs.copyFileSync(A, R);
    fs.writeFileSync(RC, JSON.stringify({ codigo: "x = 1\n", c: { usar: true, arquivos: Object.fromEntries([...Array(55).keys()].map((k) => [`sm${k}.c`, `int a${k};\n`])) } }));
    const disco = fs.readFileSync(RC, "utf8");
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1400, height: 850 }, locale: "pt-BR" })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    const est = () => pg.evaluate(() => ({ nome: document.querySelector("#bt-modelo span").textContent, sel: $("sel-modelo").value, arq: dados && dados.arq,
      ligado: ed.ligado, sujo: ed.sujo, msg: $("msg").textContent, janela: (document.querySelector(".modal") || {}).innerText || "" }));
    const janela = () => pg.waitForSelector(".modal .m-ok", { timeout: 30000 });
    await pg.goto(B + "?modelo=" + encodeURIComponent(caminho(A)));
    await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.editor && ed.ligado, null, { timeout: 30000 });
    await pg.evaluate(async () => novoEstado(await api("editor/cmd", { op: "MOVE", args: ["R.1", 14, 10] })));
    // 1. pela lista, com uma mudança por salvar
    await pg.evaluate((r) => { const s = $("sel-modelo"); s.value = r; mostraModelo(); s.dispatchEvent(new Event("change")); }, caminho(R));
    await janela(); const e1 = await est();
    ok(/55 arquivos/.test(e1.janela) && /máximo são 50/.test(e1.janela) && /recusado_muitos_c\.controle\.json/.test(e1.janela), `o motivo inteiro numa janela ("${e1.janela.replace(/\s+/g, " ").slice(0, 190)}")`);
    await pg.click(".modal .m-ok"); const e2 = await est();
    ok(/^recusado_a/.test(e2.nome) && e2.sel === caminho(A) && e2.arq === caminho(A) && e2.ligado && !e2.janela, `a página volta ao circuito aberto, com a edição ligada (${e2.nome}, "${e2.msg}")`);
    const pend = await api("editor/pendente"), ab = await api("editor/aberto");
    ok(pend.pendente === true && ab.aberto === caminho(A), `e a mudança por salvar continua nele (${pend.motivo})`);
    await pg.evaluate(async () => novoEstado(await api("editor/cmd", { op: "MOVE", args: ["R.1", 16, 10] })));
    ok((await pg.evaluate(() => dados.folhas["0"].elementos.find((x) => x.nome === "R.1").x)) === 16, "e ele segue editável");
    // 2. pelo endereço, numa página nova: não há outro nela para voltar
    await pg.goto(B + "?modelo=" + encodeURIComponent(caminho(R))); await janela(); const e3 = await est();
    ok(/55 arquivos/.test(e3.janela) && !e3.ligado, `pelo endereço: a janela com o motivo, e a edição desligada (${e3.nome})`);
    await pg.click(".modal .m-ok");
    ok((await api("editor/aberto")).aberto === caminho(A) && fs.readFileSync(RC, "utf8") === disco, "o editor segue com o de antes, e o arquivo recusado não mudou");
    ok(!erros.length, `sem erros de JS ${erros.join(" | ")}`);
  } catch (e) { ok(false, "exceção: " + e.message); }
  finally {
    if (b) await b.close();
    await api("editor/novo", { modo: "descartar" }).catch(() => {});
    for (const f of [A, R]) for (const s of [".ipes", ".controle.json", ".aparencia.json", ".scope.json"]) fs.rmSync(f.replace(/\.ipes$/, s), { force: true });
  }
  process.exit(falhas ? 1 : 0);
})();
