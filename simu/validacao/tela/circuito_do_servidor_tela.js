// qual circuito a página abre sem ?modelo= no endereço (instância de teste: página → simu; Marcelo, 26/12: o Scope mostrava ao
// vivo a rodada pedida pela API, e o desenho era o do exemplo). Num navegador limpo: com uma rodada andando, o circuito dela,
// também fora da lista do Abrir (numa subpasta), e o último deste navegador não passa na frente; sem rodada, o que o editor tem
// aberto, salvo ou ainda sem nome, antes do exemplo; o exemplo só quando não há nada, e sem ficar gravado como o último. Um
// ?modelo= que existe continua valendo, mas a página recarregada (o ?modelo= dela foi ela mesma que escreveu) segue a rodada.
// Durante a rodada, a página não abre nem descarta nada no motor: confere os pedidos dela e o que o servidor tem
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const { caminho } = require("./_edicao");
const { PAGINA_URL, PASTA_SALVOS } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const S = PAGINA_URL + "/maisim/simu/", NOME = "circuito_do_servidor_tela", SUB = path.join(PASTA_SALVOS, NOME + "_sub");
const BUCK = "exemplos/exemplo_buck.ipes", PWM = "exemplos/exemplo_controle_pwm.ipes";
const pede = async (rota, corpo) => { const r = await fetch(S + rota, corpo === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) }), j = await r.json();
  if (!r.ok) throw new Error(`${rota}: ${j.erro}`); return j; };
const ANDANDO = ["preparando", "rodando", "pausada"], espera = (ms) => new Promise((r) => setTimeout(r, ms));
const roda = async () => { await pede("editor/rodar", { dt: "1e-8", tfim: "10", nome: NOME, amostras: "2000" });   // dura bem mais que o teste, que a para
  for (let k = 0; k < 300; k++) { const j = await pede("editor/rodada"); if (j.estado === "rodando") return j; if (!ANDANDO.includes(j.estado)) throw new Error(`a rodada: ${j.estado} ${j.erro || ""}`); await espera(100); } throw new Error("a rodada não começou"); };
const para = async () => { if (!ANDANDO.includes((await pede("editor/rodada")).estado)) return; await pede("editor/parar", {});
  for (let k = 0; k < 300 && ANDANDO.includes((await pede("editor/rodada")).estado); k++) await espera(100); };
const curto = (a) => (a || "nada").split("/").pop();
(async () => {
  let b;
  // a página num navegador limpo (ou com o último circuito dele): o que ela mostra depois de abrir, e os pedidos que fez ao editor
  const abre = async ({ url = "", ultimo = null, prepara = null, recarrega = null, travado = false } = {}) => {
    const ctx = await b.newContext({ viewport: { width: 1500, height: 900 }, locale: "pt-BR" }), pg = await ctx.newPage(), pedidos = [], erros = [];
    if (ultimo) await ctx.addInitScript((a) => { if (!sessionStorage.getItem("t-cds")) { sessionStorage.setItem("t-cds", "1"); localStorage.setItem("maisim-simu-modelo", a); } }, ultimo);
    if (travado) await ctx.addInitScript(() => localStorage.setItem("maisim-simu-travado", "1"));
    pg.on("pageerror", (e) => { if (e.message !== "Canceled") erros.push(e.message); });   // ("Canceled": o Monaco, ao trocar de arquivo)
    pg.on("response", (r) => { const m = /\/maisim\/simu\/(editor\/[a-z_/]+)/.exec(r.url()); if (m && r.request().method() === "POST") pedidos.push(`${m[1]} ${r.status()}`); });
    if (prepara) await prepara(pg);
    const olha = async () => {
      await pg.waitForFunction(() => typeof ed !== "undefined" && (ed.ligando || localStorage.getItem("maisim-simu-travado") === "1") && dados && dados.folhas, null, { timeout: 30000 });
      await pg.evaluate(() => Promise.race([ed.ligando, new Promise((r) => setTimeout(r, 6000))])); await pg.waitForTimeout(400);   // (uma pergunta aberta não termina)
      return pg.evaluate(() => ({ titulo: document.title, url: new URLSearchParams(location.search).get("modelo"), guardado: localStorage.getItem("maisim-simu-modelo"), arq: dados.arq, lista: $("sel-modelo").value, bt: document.querySelector("#bt-modelo span").textContent, nomes: dados.folhas["0"].elementos.map((e) => e.nome),
        proporcao: (() => { const r = $("svg").getBoundingClientRect(); return (ver.w / ver.h) / (r.width / r.height); })(), editando: ed.ligado, pergunta: (document.querySelector(".modal") || { textContent: "" }).textContent.trim().slice(0, 60) }));
    };
    await pg.goto(S + url); let v = await olha();
    if (recarrega) { const antes = v; await recarrega(pg); pedidos.length = 0; await pg.reload(); v = { ...await olha(), antes: { ...antes, erros: [] } }; }   // (o que muda entre uma e outra; os pedidos: só os da recarregada)
    await ctx.close(); return { ...v, pedidos: pedidos.splice(0), erros };
  };
  const diz = (v) => `${curto(v.arq)}${v.pergunta ? `, perguntando "${v.pergunta}"` : ""}; pedidos: ${v.pedidos.join(", ") || "nenhum"}${v.erros.length ? "; ERROS " + v.erros.join(" ; ") : ""}`;
  const mostra = (v, arq) => v.arq === arq && v.lista === arq && v.editando && !v.pergunta && !v.erros.length;
  try {
    b = await chromium.launch(); await para();
    // 1. sem rodada: o que o editor tem aberto, com o que falta salvar, e ele continua lá (a página abria o exemplo no lugar)
    await pede("editor/abrir", { arq: BUCK, modo: "descartar" }); await pede("editor/cmd", { op: "CREATE", args: ["R.77", 60, 60, "R"] });
    let v = await abre(), s = await pede("editor/aberto");
    ok(mostra(v, BUCK) && s.aberto === BUCK && v.nomes.includes("R.77"), `sem rodada, navegador limpo: o circuito aberto no editor, com a peça ainda não salva (${diz(v)}; no editor: ${curto(s.aberto)})`);
    // 2. o último deste navegador vale, quando ainda existe; se o arquivo sumiu, o do editor
    await pede("editor/abrir", { arq: BUCK, modo: "descartar" }); v = await abre({ ultimo: "exemplos/este_nao_existe.ipes" });
    ok(mostra(v, BUCK), `o último deste navegador não existe mais: o do editor (${diz(v)})`);
    v = await abre({ ultimo: PWM }); s = await pede("editor/aberto");
    ok(mostra(v, PWM) && s.aberto === PWM, `o último deste navegador existe, sem rodada: ele, como antes (${diz(v)})`);
    // 3. um circuito novo, ainda sem nome, com uma peça: ele, sem a pergunta de descartar
    await pede("editor/novo", { modo: "descartar" }); await pede("editor/cmd", { op: "CREATE", args: ["R.77", 10, 10, "R"] });
    v = await abre(); s = await pede("editor/estado");
    ok(v.nomes.join() === "R.77" && v.lista === "__novo__" && v.editando && !v.pergunta && !v.pedidos.length && !v.erros.length && s.folhas["0"].elementos.length === 1,
      `sem rodada, um circuito novo sem nome no editor: ele (${v.nomes.join()}; ${diz(v)})`);
    ok(Math.abs(v.proporcao - 1) < 0.03, `e o desenho na proporção da tela: o clique cai no lugar (${v.proporcao.toFixed(3)})`);
    v = await abre({ travado: true });
    ok(v.arq === PWM && !v.editando && !v.pergunta && !v.pedidos.length && !v.erros.length, `com o cadeado fechado, a página só mostra: o exemplo, sem mexer no editor (${diz(v)})`);
    v = await abre({ url: "?vista=codigo&janela=1", ultimo: BUCK });
    ok(v.nomes.join() === "R.77" && !v.pergunta && !v.pedidos.length && !v.erros.length && !/__/.test(v.titulo), `a janela do código com ele, e outro circuito lembrado: a dele ("${v.titulo}"; ${diz(v)})`);
    await pede("editor/fechar", { modo: "descartar" }); v = await abre();
    ok(!v.lista && !v.nomes.length && !v.pedidos.length && !v.erros.length && Math.abs(v.proporcao - 1) < 0.03, `com o circuito fechado no editor: a folha vazia, na proporção da tela (${v.proporcao.toFixed(3)}; ${diz(v)})`);
    // 4. nada no editor (a 1ª vez): o exemplo
    await pede("editor/abrir", { arq: BUCK, modo: "descartar" });
    const nada = (pg) => pg.route("**/maisim/simu/editor/aberto", (r) => r.fulfill({ contentType: "application/json", body: '{"aberto": null, "fechado": false, "existe": false, "novo": false}' }));
    v = await abre({ prepara: nada });
    ok(mostra(v, PWM) && !v.url && !v.guardado, `nada aberto no editor: o exemplo, como antes, sem ficar no endereço nem como o último (${v.url}, ${v.guardado}; ${diz(v)})`);
    v = await abre({ prepara: nada, recarrega: async (pg) => { await pg.unroute("**/maisim/simu/editor/aberto"); await pede("editor/abrir", { arq: BUCK, modo: "descartar" }); } });
    ok(v.antes.arq === PWM && mostra(v, BUCK), `do exemplo que ela escolheu sozinha, outro aberto no editor e a página recarregada: o do editor (${diz(v)})`);
    v = await abre({ url: "?modelo=" + encodeURIComponent(PWM), recarrega: () => pede("editor/abrir", { arq: BUCK, modo: "descartar" }) });
    ok(mostra(v, PWM) && v.url === PWM, `sem rodada, a página de um circuito recarregada: ele, como antes (${diz(v)})`);
    // 5. uma rodada andando: o circuito dela, com o navegador limpo ou com outro circuito lembrado; nada é aberto no motor
    await pede("editor/abrir", { arq: BUCK, modo: "descartar" });
    const meu = caminho((await pede("editor/salvar", { nome: NOME, pasta: "circuitos", sobrescrever: true })).salvo);
    let r0 = await roda();
    const igual = async (arq) => { const r = await pede("editor/rodada"), a = await pede("editor/aberto"); return r.estado === "rodando" && r.arquivo === r0.arquivo && a.aberto === arq; };
    v = await abre();
    ok(mostra(v, meu) && !v.pedidos.length && await igual(meu), `com a rodada andando, navegador limpo: o circuito dela, sem abrir nada (${diz(v)})`);
    v = await abre({ ultimo: PWM });
    ok(mostra(v, meu) && !v.pedidos.length && await igual(meu), `com a rodada andando e outro circuito lembrado: o da rodada, sem abrir nada (${diz(v)})`);
    v = await abre({ url: "?modelo=exemplos%2Feste_nao_existe.ipes" });
    ok(mostra(v, meu) && !v.pedidos.length && await igual(meu), `com a rodada andando e um ?modelo= que não existe: o da rodada (${diz(v)})`);
    // 6. o ?modelo= de outro circuito continua valendo: o desenho dele, travado; o abrir é recusado e a rodada segue
    v = await abre({ url: "?modelo=" + encodeURIComponent(PWM) });
    ok(v.arq === PWM && !v.editando && !v.pergunta && !v.erros.length && v.pedidos.join() === "editor/abrir 409" && await igual(meu), `com a rodada andando e o ?modelo= de outro: o pedido, sem edição, e a rodada como estava (${diz(v)})`);
    // 6b. a mesma página recarregada: o circuito da rodada (Marcelo, 26/12: o endereço que ela escreveu trazia sempre o exemplo)
    v = await abre({ url: "?modelo=" + encodeURIComponent(PWM), recarrega: () => {} });
    ok(v.antes.arq === PWM && mostra(v, meu) && v.url === meu && !v.pedidos.length && await igual(meu), `ela recarregada: o circuito da rodada, sem abrir nada (${diz(v)})`);
    await para();
    // 7. o circuito da rodada numa subpasta (aberto pela API: a lista do Abrir não o traz): ele, também ao recarregar e no código
    fs.mkdirSync(SUB, { recursive: true }); fs.copyFileSync(path.join(PASTA_SALVOS, NOME + ".ipes"), path.join(SUB, "na_subpasta.ipes"));
    await pede("editor/abrir", { arq: path.join(SUB, "na_subpasta.ipes"), modo: "descartar" }); const fora = (await pede("editor/aberto")).aberto;
    const naLista = (await pede("modelos")).some((m) => m.arq === fora);
    v = await abre();
    ok(!naLista && mostra(v, fora), `sem rodada, um circuito fora da lista aberto no editor: ele (${diz(v)})`);
    r0 = await roda(); v = await abre({ recarrega: () => {} });
    ok(mostra(v.antes, fora) && mostra(v, fora) && v.bt === "na_subpasta.ipes" && !v.pedidos.length && await igual(fora), `a rodada de um circuito fora da lista, aberta e recarregada: ele, sem abrir nada (${diz(v)})`);
    v = await abre({ url: "?vista=codigo&janela=1" });
    ok(v.arq === fora && !v.pedidos.length && !v.erros.length && await igual(fora), `a janela do código, com ela andando: a do circuito da rodada (${diz(v)})`);
    await para();
    // 8. o arquivo do que está aberto foi apagado do disco: não dá para abri-lo; o exemplo
    fs.rmSync(SUB, { recursive: true, force: true });
    v = await abre(); ok(v.arq === PWM && !v.erros.length, `o arquivo do circuito aberto sumiu do disco: o exemplo, como antes (${diz(v)})`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); }
  finally {
    if (b) await b.close();
    await para().catch(() => {}); await pede("editor/abrir", { arq: PWM, modo: "descartar" }).catch(() => {});
    fs.rmSync(SUB, { recursive: true, force: true });
    for (const f of fs.existsSync(PASTA_SALVOS) ? fs.readdirSync(PASTA_SALVOS) : []) if (f.startsWith(NOME + ".")) fs.rmSync(path.join(PASTA_SALVOS, f), { force: true });
  }
  console.log(falhas ? `${falhas} falha(s)` : "tudo certo");
  process.exit(falhas ? 1 : 0);
})();
