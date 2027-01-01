// a tela de projeto do controle (static/projeto.js) ao sair da página, na instância de teste, no computador:
// 1. a escolha feita com a simulação para começar fica guardada quando ela acaba (com a rodada no ar, o servidor não aceita gravar)
// 2. a gravação a caminho quando a página sai vai de novo na saída, e a escolha não se perde
// 3. se outro circuito já foi aberto (outra janela, a IA), a escolha que ia na saída não cai no controle dele
const { chromium } = require("playwright");
const { PAGINA_URL, SIMU_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  let b;
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 1000 }, locale: "pt-BR" }), pg = await ctx.newPage(); pg.setDefaultTimeout(12000);
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    const A = "exemplos/exemplo_buck_compensador.ipes", B = "exemplos/exemplo_inversor_trifasico.ipes";
    const servidor = (rota, corpo) => fetch(SIMU_URL + "/maisim/simu/" + rota, corpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) } : {}).then((r) => r.json());
    const guardado = async () => (await servidor("editor/controle")).controle, abre = (arq) => servidor("editor/abrir", { arq, modo: "descartar" });
    const calma = () => pg.waitForFunction(() => projeto.estado.r && !projeto.estado.voando && !projeto.estado.dePe, null, { timeout: 30000 }).then(() => pg.waitForTimeout(250));
    const entra = async () => {
      await pg.goto(PAGINA_URL + "/maisim/simu/");
      await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.editor, null, { timeout: 30000 });
      await pg.evaluate(() => mostraDoca("controle")); await pg.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 });
      if (await pg.evaluate(() => $("ctl-projeto").hidden)) await pg.click("#ctl-proj-bt"); await calma(); };
    const fc = async (v) => { await pg.fill("#pj-fc", v); await pg.keyboard.press("Enter"); };
    const espera = async (f) => { for (let k = 0; k < 40; k++) { if (f(await guardado())) return true; await pg.waitForTimeout(250); } return false; };
    // a próxima gravação da página sai, mas só chega quatro segundos depois (a rede lenta): sair da página a cancela
    const lenta = () => pg.route("**/editor/controle", async (q) => { if (q.request().method() !== "POST") return q.continue(); await new Promise((s) => setTimeout(s, 4000)); await q.continue().catch(() => {}); }, { times: 1 });
    const gravando = () => pg.waitForRequest((q) => q.method() === "POST" && /editor\/controle$/.test(q.url()));

    await abre(A); await entra();
    // 1. (a classe que a rodada põe na página: com ela, a gravação espera)
    await fc("2100"); await pg.evaluate(() => document.body.classList.add("sim-rodando")); await pg.waitForTimeout(1500);
    const durante = (await guardado()).projeto; await pg.evaluate(() => document.body.classList.remove("sim-rodando"));
    ok(!(durante && durante.fc === 2100) && await espera((c) => c.projeto && c.projeto.fc === 2100), "a escolha feita logo antes de a simulação começar é gravada quando ela acaba");

    // 2.
    await lenta(); let saiu = gravando(); await fc("2200"); await saiu; await entra();
    ok((await guardado()).projeto.fc === 2200 && await pg.evaluate(() => projeto.estado.est.fc) === 2200, "recarregar com a gravação a caminho: a escolha continua lá");

    // 3.
    await lenta(); saiu = gravando(); await fc("2300"); await saiu; await abre(B); await pg.evaluate((x) => localStorage.setItem("maisim-simu-modelo", x), B); const antes = JSON.stringify(await guardado());
    await entra(); await pg.waitForTimeout(500); const depois = await guardado();
    ok(JSON.stringify(depois) === antes && !(depois.projeto && depois.projeto.fc), `com outro circuito aberto, o controle dele fica como estava (${JSON.stringify(depois.projeto || {})}, ${depois.parametros.length} parâmetros)`);
    ok(/6 chaves/.test(await pg.textContent("#pj-erro")), "e a tela mostra o dele");
    ok(!erros.length, "sem erros de JS " + erros.join(" ; "));
  } catch (e) { console.log("FALHA " + String(e.message || e).split("\n")[0]); falhas++; } finally { if (b) await b.close(); }
  console.log("falhas:", falhas); process.exit(falhas ? 1 : 0);
})();
