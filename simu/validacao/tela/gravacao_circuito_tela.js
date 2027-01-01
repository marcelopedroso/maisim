// "Abrir o circuito desta simulação" (instância de teste 7200), pedido de Marcelo em 26/12/2026: na lista de gravações da página
// inicial e no Scope com uma gravação aberta, em português e em inglês. O circuito exato da rodada abre como um circuito novo,
// com o controle dela, e o Play o roda com o Δt e o tempo final dela: as mesmas curvas. Com mudanças não salvas, a pergunta do
// Abrir (cancelar não muda nada); com uma simulação andando e sem o .ipes na pasta, uma janela com o motivo; Salvar pede um
// nome. No Scope aberto sozinho (outra aba), dentro do simu e no celular
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const { PAGINA_URL, SIMU_URL, SCOPE_URL, PASTA_SALVOS, PASTA_RODADAS } = require("./_servidor.js");
const { ate } = require("./_edicao.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const api = (rota, corpo) => fetch(SIMU_URL + "/maisim/simu/" + rota, corpo ? { method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify(corpo) } : {}).then(async (r) => ({ st: r.status, ...(await r.json()) }));
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const fim = async (j) => { while (["rodando", "pausada", "preparando"].includes(j.estado)) { await espera(200); j = await api("editor/rodada"); } return j; };
const curvas = (arq) => fetch(`${SCOPE_URL}/maisim/scope/rodada?arq=${encodeURIComponent(arq)}`).then((r) => r.json());
const T = { pt: "Abrir o circuito desta simulação", en: "Open this simulation's circuit" };   // no Scope
const L = { pt: ["Circuito de hoje", "Circuito desta simulação"], en: ["Today's circuit", "This simulation's circuit"] };   // na lista
const NOME = "grav_tela", LONGO = NOME + "_E05b_angulo_a_cada_1ms_em_C_v2" /* 40 letras, o máximo de uma rodada */, NOVO = /^grav_tela_\d{4}-\d\d-\d\d_\d{6}(_\d+)?$/;
const da = (d) => (fs.existsSync(d) ? fs.readdirSync(d) : []);   // (numa instância nova as pastas ainda não existem)
const limpa = () => {
  for (const f of da(PASTA_SALVOS)) if (f.startsWith(NOME)) fs.rmSync(path.join(PASTA_SALVOS, f), { force: true });
  for (const d of da(PASTA_RODADAS)) if (d.includes(NOME)) fs.rmSync(path.join(PASTA_RODADAS, d), { recursive: true, force: true });
};
(async () => {
  let b;
  try {
    limpa();
    // a rodada: o exemplo PI com um código e uma cor que só ela tem; depois o circuito muda no disco
    await api("editor/abrir", { arq: "exemplos/exemplo_controle_pi.ipes", modo: "descartar" });
    const c0 = (await api("editor/controle")).controle; c0.codigo += "\n# o da rodada\n";
    await api("editor/controle", { controle: c0 }); await api("editor/cor", { canal: "i_L", cor: "#123456" });
    const salvo = (await api("editor/salvar", { nome: NOME, pasta: "circuitos", sobrescrever: true })).salvo;
    const rec = await fim(await api("editor/rodar", { dt: "2e-6", tfim: "0.003", nome: LONGO, amostras: "150" }));
    await api("editor/controle", { controle: { ...c0, codigo: c0.codigo.replace("# o da rodada", "# o de depois") } });
    await api("editor/salvar", { nome: NOME, pasta: "circuitos", sobrescrever: true });
    const disco = () => fs.readFileSync(path.join(PASTA_SALVOS, NOME + ".controle.json"), "utf8") + fs.readFileSync(path.join(PASTA_SALVOS, NOME + ".ipes")).toString("latin1"), noDisco = disco();
    ok(rec.estado === "fim" && salvo && /# o de depois/.test(noDisco), `a rodada ${NOME} gravada, e o circuito mudado depois (${rec.estado})`);

    b = await chromium.launch();
    const ctx = await b.newContext({ viewport: { width: 1400, height: 900 } }), pg = await ctx.newPage(), erros = [];
    pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const est = (P = pg) => P.evaluate(async () => ({ arq: dados && dados.arq, novo: ed.novo, sujo: typeof ed.sujo === "undefined" ? null : ed.sujo, cor: (dados.cores || {}).i_L, par: { ...sim.par },
      cod: (await api("editor/controle")).controle.codigo, url: location.search, modal: (document.querySelector(".modal") || {}).innerText || "", msg: $("msg").textContent }));
    const abriuNovo = (P = pg) => P.waitForFunction(() => typeof ed !== "undefined" && /^grav_tela_\d/.test(ed.novo || "") && dados && dados.editor && !document.querySelector(".modal-fundo"), null, { timeout: 60000 });
    const janela = async (P = pg) => { await P.waitForSelector(".modal", { timeout: 60000 }); return P.evaluate(() => document.querySelector(".modal").innerText.replace(/\s+/g, " ")); };

    // 1. a lista de gravações, nos dois idiomas; a de um script não tem o botão
    const lista = async (P) => { await P.goto(PAGINA_URL + "/"); await P.waitForSelector("#recentes:not([hidden]) .rodada", { timeout: 30000 });
      await P.click("#bt-todas"); await P.fill("#filtro-todas", NOME); await P.waitForTimeout(300);
      return P.evaluate(() => { const r = document.querySelector("#lista-todas .rodada"), a = r.querySelector("a.da-gravacao"), h = r.querySelector("a[href*='modelo=']"), n = r.querySelector("b"), q = r.getBoundingClientRect(), dir = q.right - parseFloat(getComputedStyle(r).paddingRight);
        return { txt: a && a.textContent, title: a && a.title, href: a && a.getAttribute("href"), hoje: h && h.textContent, hojeT: h && h.title, rot: n.textContent,
          inteiro: n.scrollWidth <= n.clientWidth && n.scrollHeight <= n.clientHeight + 1, cabe: r.scrollWidth <= r.clientWidth + 1 && [...r.querySelectorAll(".info, .acoes, .acoes > *")].every((x) => x.getBoundingClientRect().right <= dir + 1),
          nome: Math.round(r.querySelector("b").getBoundingClientRect().width) }; }); };
    const l = await lista(pg);
    ok(l.txt === L.pt[1] && l.hoje === L.pt[0] && /como ele está hoje/.test(l.hojeT) && /circuito novo/.test(l.title) && l.href === "/maisim/simu/?novo=1&gravacao=" + encodeURIComponent(rec.arquivo) && l.cabe, `a lista de gravações: "${l.hoje}" e "${l.txt}", cada um com a sua explicação (cabe na linha: ${l.cabe}; o nome com ${l.nome} px)`);
    const foto = async (nome) => { await pg.evaluate(() => document.querySelector("#recentes").scrollIntoView()); await pg.screenshot({ path: nome }); };
    await foto("gravacao_lista.png");
    for (const [w, min] of [[1500, 425], [1100, 425], [760, 425], [600, 300], [400, 180], [360, 140]]) {   // (425 px: o que o nome tinha na v0.8.2)
      await pg.setViewportSize({ width: w, height: 900 }); const x = await lista(pg); await foto(`gravacao_lista_${w}.png`);
      ok(x.cabe && x.rot === LONGO && x.inteiro && x.nome >= min, `numa janela de ${w} px a linha cabe e o nome comprido aparece inteiro (${x.rot}, com ${x.nome} px)`); }
    await pg.setViewportSize({ width: 1400, height: 900 });
    const cen = await b.newContext({ viewport: { width: 1400, height: 900 }, locale: "en-US" }); await cen.addInitScript(() => localStorage.setItem("maisim-lingua", "en"));
    const pen = await cen.newPage(); pen.on("pageerror", (e) => erros.push("en: " + e.message));
    const le = await lista(pen); ok(le.txt === L.en[1] && le.hoje === L.en[0] && /as it is today/.test(le.hojeT) && /new circuit/.test(le.title) && le.cabe, `em inglês: "${le.hoje}" e "${le.txt}"`);
    await pg.route("**/maisim/scope/rodadas", async (r) => { const j = await (await r.fetch()).json(); await r.fulfill({ json: j.map((x) => x.arq === rec.arquivo ? { ...x, do_simu: false } : x) }); });
    const ls = await lista(pg); await pg.unroute("**/maisim/scope/rodadas");
    ok(ls.txt === null, "uma gravação que não é do simulador (um script): sem o botão");

    // 2. abrir pela lista: o circuito novo com o controle, a cor e os tempos da rodada; o Play dá as mesmas curvas; Salvar pede um nome
    await api("editor/abrir", { arq: salvo, modo: "descartar" });
    await lista(pg); await pg.click("#lista-todas .rodada a.da-gravacao"); await pg.waitForURL(/\/maisim\/simu\//); await abriuNovo();
    const e1 = await est();
    ok(NOVO.test(e1.arq) && !/gravacao=|novo=|modelo=/.test(e1.url) && /# o da rodada/.test(e1.cod) && e1.cor === "#123456" && +e1.par.dt === 2e-6 && +e1.par.tfim === 0.003 && +e1.par.amostras === 150,
      `pela lista: ${e1.arq}, com o controle e a cor da rodada, Δt ${e1.par.dt}, até ${e1.par.tfim}, ${e1.par.amostras} amostras ("${e1.msg}")`);
    await pg.evaluate(() => iniciaSim()); await pg.waitForFunction(() => sim.estado === "fim" || sim.estado === "erro", null, { timeout: 120000 });
    const dn = await api("editor/rodada"), [ca, cb] = [await curvas(rec.arquivo), await curvas(dn.arquivo)];
    const semMeta = (x) => JSON.stringify({ ...x, meta: null, arq: null, nome: null }), n = JSON.stringify(ca).length;
    ok(dn.estado === "fim" && dn.arquivo !== rec.arquivo && n > 5000 && semMeta(ca) === semMeta(cb), `o Play roda de novo e dá as mesmas curvas (${dn.estado}, ${n} caracteres comparados)`);
    await pg.keyboard.press("Control+s"); const js = await janela(); const campo = await pg.evaluate(() => (document.querySelector(".modal input") || {}).value);
    ok(!!campo && NOVO.test(campo), `Salvar pede um nome (sugere ${campo}: "${js.slice(0, 60)}")`);
    await pg.click(".modal .m-cancela"); await pg.waitForTimeout(300);

    // 3. pelo Scope, dentro do simu, com mudanças não salvas: a pergunta; cancelar não muda nada, descartar abre; o Scope fica com a gravação
    await pg.goto(PAGINA_URL + "/maisim/simu/?modelo=" + encodeURIComponent(salvo));
    await ate(pg, (s) => typeof dados !== "undefined" && dados && dados.editor && dados.arq === s, { arg: salvo, oque: "o circuito mudado" });
    await pg.evaluate(async () => novoEstado(await api("editor/cmd", { op: "CREATE", args: ["R.77", 60, 60, "R"] }))); await pg.waitForTimeout(400);
    if (!(await pg.evaluate(() => document.body.classList.contains("col-scope")))) await pg.click("#bt-scope");   // a coluna do Scope
    let sc = null; for (let k = 0; k < 100 && !sc; k++) { sc = pg.frames().find((f) => f.url().includes("/maisim/scope/")); if (!sc) await pg.waitForTimeout(200); }
    await sc.waitForFunction(() => typeof carregaEscolhidas === "function" && document.getElementById("sel-a"), null, { timeout: 30000 });
    const vis = (F) => F.evaluate(() => ({ v: !document.getElementById("bt-abrir-circuito").hidden, txt: document.getElementById("bt-abrir-circuito").textContent, title: document.getElementById("bt-abrir-circuito").title }));
    const carregaNo = async (F, a) => { await F.evaluate(async (q) => { entraComparar("carregar"); await listaRodadas(); $("sel-a").value = q; await carregaEscolhidas(); }, a); await F.waitForFunction((q) => A && A.arq === q, a, { timeout: 30000 }); };
    // (o Scope abre na última gravação deste circuito: só depois de ela chegar se passa ao vivo; lido antes, dependia da pressa da máquina)
    await sc.waitForFunction(() => modo !== "vivo" && A && A.arq && !document.getElementById("bt-abrir-circuito").hidden, null, { timeout: 30000 });
    await sc.evaluate(() => $("bt-vivo").click()); await sc.waitForFunction(() => modo === "vivo" && !A, null, { timeout: 30000 });
    const aoVivo = await vis(sc); await carregaNo(sc, rec.arquivo); const carregado = await vis(sc);
    await pg.screenshot({ path: "gravacao_scope_no_simu.png" });
    ok(!aoVivo.v && carregado.v && carregado.txt === T.pt && /circuito novo/.test(carregado.title), `no Scope: o botão só com uma gravação aberta (ao vivo: ${aoVivo.v}; carregada: "${carregado.txt}")`);
    const clica = () => sc.evaluate(() => document.getElementById("bt-abrir-circuito").click());   // (com o cabeçalho recolhido ele fica atrás do ▾)
    await clica(); const j1 = await janela(); await pg.click(".modal .m-cancela"); await pg.waitForTimeout(500); const e2 = await est();
    ok(/sem salvar|não salv/.test(j1) && e2.arq === salvo && /# o de depois/.test(e2.cod), `com mudanças não salvas, pergunta ("${j1.slice(0, 70)}…"); cancelar não muda nada (${e2.arq})`);
    await clica(); await janela(); await pg.click(".modal .m-ok"); await abriuNovo(); await pg.waitForTimeout(800); const e3 = await est();
    ok(NOVO.test(e3.arq) && /# o da rodada/.test(e3.cod) && await sc.evaluate((a) => A && A.arq === a, rec.arquivo), `descartar abre o da gravação (${e3.arq}), e o Scope continua com ela`);
    await pg.screenshot({ path: "gravacao_simu.png" });

    // 4. com uma simulação andando, e sem o .ipes na pasta: uma janela com o motivo, e o circuito fica
    await api("editor/rodar", { dt: "1e-6", tfim: "1", nome: NOME + "_anda", amostras: "100", velocidade: "0.01" });
    await clica(); const j4 = await janela(); await pg.click(".modal .m-ok"); const e4 = await est();
    await api("editor/parar", {}); await fim(await api("editor/rodada")); await pg.waitForTimeout(1500);
    ok(/Não abri o circuito/.test(j4) && /rodando/.test(j4) && e4.arq === e3.arq, `com uma simulação andando: "${j4.slice(0, 110)}"`);
    const pasta = path.dirname(path.isAbsolute(rec.arquivo) ? rec.arquivo : path.resolve(__dirname, "../../..", rec.arquivo));
    const copia = pasta + "_sem"; fs.cpSync(pasta, copia, { recursive: true }); for (const f of fs.readdirSync(copia)) if (f.endsWith(".ipes")) fs.rmSync(path.join(copia, f));
    await carregaNo(sc, rec.arquivo.replace(path.basename(pasta), path.basename(copia))); await clica(); const j5 = await janela();
    await pg.screenshot({ path: "gravacao_falta.png" }); await pg.click(".modal .m-ok"); const e5 = await est();
    ok(/Não abri o circuito/.test(j5) && /\.ipes/.test(j5) && e5.arq === e3.arq && /# o da rodada/.test(e5.cod), `sem o circuito na pasta: "${j5.slice(0, 150)}"`);

    // 5. o Scope sozinho, numa aba, nos dois idiomas: vai ao simu
    for (const [P, l_] of [[pg, "pt"], [pen, "en"]]) {
      await api("editor/abrir", { arq: salvo, modo: "descartar" });
      await P.goto(PAGINA_URL + "/maisim/scope/?a=" + encodeURIComponent(rec.arquivo)); await P.waitForFunction(() => typeof A !== "undefined" && A && A.meta, null, { timeout: 30000 });
      const v = await vis(P); await P.screenshot({ path: `gravacao_scope_${l_}.png` });
      const cabe = await P.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
      if (await P.isVisible("#bt-abrir-circuito")) await P.click("#bt-abrir-circuito"); else { await P.click("#bt-cab"); await P.click("#bt-abrir-circuito"); }
      await P.waitForURL(/\/maisim\/simu\//); await abriuNovo(P); const x = await est(P);
      ok(v.v && v.txt === T[l_] && cabe && NOVO.test(x.arq) && /# o da rodada/.test(x.cod), `o Scope sozinho (${l_}): "${v.txt}" abre ${x.arq} no simu ("${x.msg}")`);
    }

    // 6. no celular: o Scope da casca abre na aba do circuito
    await api("editor/abrir", { arq: salvo, modo: "descartar" });
    const cm = await b.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true }), pm = await cm.newPage(); pm.on("pageerror", (e) => erros.push("celular: " + e.message));
    await pm.goto(PAGINA_URL + "/movel.html", { waitUntil: "load" }); await pm.waitForTimeout(1000);
    await pm.evaluate((a) => { document.getElementById("f-scope").src = "/maisim/scope/?movel=1&a=" + encodeURIComponent(a); }, rec.arquivo);
    let fm = null; for (let k = 0; k < 60 && !fm; k++) { await pm.waitForTimeout(300); fm = pm.frames().find((f) => /\/maisim\/scope\/.*movel=1/.test(f.url())); }
    await fm.waitForFunction(() => typeof A !== "undefined" && A && A.meta, null, { timeout: 30000 });
    await fm.evaluate(() => document.getElementById("bt-abrir-circuito").click());
    let fs_ = null; for (let k = 0; k < 60 && !fs_; k++) { await pm.waitForTimeout(300); fs_ = pm.frames().find((f) => /\/maisim\/simu\/.*movel=1/.test(f.url())); }
    await abriuNovo(fs_); await pm.waitForTimeout(800);
    const m = { tit: await pm.locator("#titulo").textContent(), aba: await pm.evaluate(() => (document.querySelector(".aba.ativa, .aba[aria-selected=true], .aba.on") || { dataset: {} }).dataset.tab), cod: await fs_.evaluate(async () => (await api("editor/controle")).controle.codigo) };
    await pm.screenshot({ path: "gravacao_celular.png" });
    ok(/grav_tela_\d/.test(m.tit) && /# o da rodada/.test(m.cod), `no celular: a aba ${m.aba} com ${m.tit}`);

    // 7. ainda sem arquivo, a página aberta noutro navegador e recarregada (como o circuito novo, #518): o mesmo circuito, com o nome,
    //    o Δt, o tempo final e as amostras da gravação, e o Play dá as mesmas curvas; o que se mudou no ⚙ fica ao recarregar
    const co = await b.newContext({ viewport: { width: 1400, height: 900 } }), po = await co.newPage(); po.on("pageerror", (e) => erros.push("outro: " + e.message));
    await po.goto(PAGINA_URL + "/maisim/simu/"); await abriuNovo(po); const o1 = await est(po);
    ok(NOVO.test(o1.arq) && /# o da rodada/.test(o1.cod) && o1.cor === "#123456" && +o1.par.dt === 2e-6 && +o1.par.tfim === 0.003 && +o1.par.amostras === 150 && !o1.modal,
      `noutro navegador, o circuito da gravação ainda sem arquivo: ${o1.arq}, Δt ${o1.par.dt}, até ${o1.par.tfim}, ${o1.par.amostras} amostras`);
    await po.evaluate(() => iniciaSim()); await po.waitForFunction(() => sim.estado === "fim" || sim.estado === "erro", null, { timeout: 120000 });
    const od = await api("editor/rodada"), oc = await curvas(od.arquivo);
    ok(od.estado === "fim" && semMeta(oc) === semMeta(ca), `e o Play ali dá as mesmas curvas (${od.estado})`);
    await po.evaluate(() => { sim.par.tfim = "0.002"; localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); });
    await po.reload(); await abriuNovo(po); const o2 = await est(po);
    ok(o2.arq === o1.arq && +o2.par.tfim === 0.002 && +o2.par.dt === 2e-6 && !o2.modal, `recarregada: o mesmo (${o2.arq}), com o tempo final escolhido no ⚙ (${o2.par.tfim})`);
    await api("editor/rodar", { dt: "1e-6", tfim: "1", nome: NOME + "_anda", amostras: "100", velocidade: "0.01" });
    await po.reload(); await abriuNovo(po); const o3 = await est(po); await api("editor/parar", {}); await fim(await api("editor/rodada"));
    ok(o3.arq === o1.arq && /# o da rodada/.test(o3.cod) && !o3.modal, `recarregada no meio de uma simulação dele: o mesmo (${o3.arq})`);

    ok(disco() === noDisco, "o circuito de origem não mudou no disco");
    ok(!erros.length, `sem erro de página (${erros.slice(0, 3).join(" | ")})`);
  } catch (e) { ok(false, "o teste parou: " + (e.stack || e.message)); }
  finally {
    if (b) await b.close();
    await api("editor/parar", {}).catch(() => {}); await fim(await api("editor/rodada")).catch(() => {});
    await api("editor/novo", { modo: "descartar" }).catch(() => {}); limpa();
  }
  console.log("falhas:", falhas); process.exit(falhas ? 1 : 0);
})();
