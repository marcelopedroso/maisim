// a peça em cima de um fio, como quem usa (instância de teste 7200 → 7201; Marcelo, 24/12: "não está medindo corrente"): o
// resistor da paleta solto num fio deitado e girado com o R corta o fio ali e a página diz; a que já estava em curto ganha o
// contorno e a etiqueta no desenho, o porquê no painel e o botão que corta; em inglês também
const { chromium } = require("playwright");
const { entraNaEdicao } = require("./_edicao");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const S = PAGINA_URL + "/maisim/simu/", NOME = "peca_no_fio_tela";
const pede = async (rota, corpo) => { const r = await fetch(S + rota, { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) }), j = await r.json();
  if (!r.ok) throw new Error(`${rota}: ${j.erro}`); return j; };
(async () => {
  let b, pg, arq = null;
  try {
    b = await chromium.launch(); pg = await (await b.newContext({ viewport: { width: 1500, height: 850 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    // o circuito montado antes de abrir a página (ao abrir, ela retoma o último, e podia ser no meio da montagem): 12 V e 10 Ω, o
    // fio de cima em y = 6; e o R.3 já em curto pelo nome (os dois terminais no nó "z")
    const cmd = (op, ...args) => pede("editor/cmd", { op, args }), fio = (...cantos) => pede("editor/fio", { acao: "novo", cantos, dom: "LK", folhas: ["0"] });
    await pede("editor/novo", { modo: "descartar" });
    await cmd("CREATE", "U.1", 4, 11, "U"); await cmd("CREATE", "R.1", 24, 11, "R"); await fio([4, 9], [4, 6], [24, 6], [24, 9]); await fio([4, 13], [4, 16], [24, 16], [24, 13]);
    await cmd("CREATE", "R.3", 34, 11, "R"); await cmd("INNODE", "R.3", 0, "z"); await cmd("OUTNODE", "R.3", 0, "z");
    arq = (await pede("editor/salvar", { nome: NOME, pasta: "circuitos", sobrescrever: true })).salvo;
    await pg.goto(S + "?modelo=" + encodeURIComponent(arq));
    await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].elementos.length === 3, null, { timeout: 60000 });
    await pg.evaluate(() => { if (maisimI18n.lingua() !== "pt") maisimI18n.muda("pt"); }); await entraNaEdicao(pg); await pg.click("#bt-ajustar"); await pg.waitForTimeout(400);
    const ponto = (x, y) => pg.evaluate(([x, y]) => { const s = $("svg"), p = s.createSVGPoint(); p.x = x * G; p.y = y * G; const r = p.matrixTransform(s.getScreenCTM()); return [r.x, r.y]; }, [x, y]);
    const clica = async (x, y) => { const p = await ponto(x, y); await pg.mouse.move(p[0], p[1]); await pg.mouse.click(p[0], p[1]); await pg.waitForTimeout(500); };
    const marcas = () => pg.evaluate(() => [...document.querySelectorAll("#svg g.em-curto")].map((g) => [g.dataset.nome, g.querySelector("text").textContent]));
    // 1. a que já estava em curto: a marca, o painel e o botão
    let m = await marcas(); ok(m.length === 1 && m[0][0] === "R.3" && m[0][1] === "em curto", `a peça em curto marcada no desenho: ${JSON.stringify(m)}`);
    const vista = () => pg.evaluate(() => { const g = document.querySelector("#svg g.em-curto"), t = g.querySelector("text").getBoundingClientRect(), r = g.querySelector("rect").getBoundingClientRect();
      const cobre = [...document.querySelectorAll("#svg text")].filter((x) => !g.contains(x)).map((x) => [x.textContent, x.getBoundingClientRect()]).filter(([, q]) => q.width && q.left < t.right && q.right > t.left && q.top < t.bottom && q.bottom > t.top).map(([n]) => n);
      return { naPeca: g.parentNode.classList.contains("el"), noClique: g.contains(document.elementFromPoint(t.x + t.width / 2, t.y + t.height / 2)) || g.contains(document.elementFromPoint(r.x + 1, r.y + r.height / 2)), cobre }; });
    const marca = await vista(); ok(marca.naPeca && !marca.noClique && !marca.cobre.length, `a marca anda com a peça, não pega o clique e a etiqueta não cobre outro texto: ${JSON.stringify(marca)}`);
    // e com um voltímetro nesse nó (a marca V+ fica em cima do mesmo terminal)
    await pg.evaluate(async () => { await api("editor/cmd", { op: "CREATE", args: ["VOLT.1", 44, 11, "VOLT"] }); novoEstado(await api("editor/mede", { nome: "VOLT.1", tipo: "V", no1: "z", no2: "0" })); }); await pg.waitForTimeout(300);
    const comVolt = await vista(); ok(await pg.evaluate(() => [...document.querySelectorAll("#svg text")].some((x) => x.textContent === "V+")) && !comVolt.cobre.length, `com um voltímetro no nó: também não (${JSON.stringify(comVolt)})`);
    for (let k = 0; k < 2; k++) await pede("editor/desfazer", {}); await pg.evaluate(async () => { novoEstado(await api("editor/estado")); }); await pg.waitForTimeout(300);
    await clica(34, 11); let painel = await pg.evaluate(() => { const d = document.querySelector("#props .em-curto"); return d && { t: d.textContent, b: (d.querySelector("#p-separa") || {}).textContent }; });
    ok(painel && /nó z/.test(painel.t) && painel.b === "Separar os terminais", `o painel diz por quê e oferece separar: ${JSON.stringify(painel)}`);
    await pg.click("#p-separa"); await pg.waitForFunction(() => !document.querySelector("#svg g.em-curto"), null, { timeout: 15000 }).catch(() => {}); await pg.waitForTimeout(300);
    ok(!(await marcas()).length && /R\.3: terminais separados/.test(await pg.evaluate(() => $("msg").textContent)), `separada: sem a marca, e a mensagem diz (${await pg.evaluate(() => $("msg").textContent)})`);
    // 2. o resistor da paleta em cima do fio, girado
    await pg.keyboard.press("Escape"); await pg.keyboard.press("r"); await pg.waitForFunction(() => ed.colocar && ed.colocar.id === "R", null, { timeout: 5000 }).catch(() => {});
    if (!(await pg.evaluate(() => ed.colocar && ed.colocar.id === "R"))) await pg.click("[data-id='R']");
    await clica(14, 6); await pg.waitForFunction(() => dados.folhas["0"].elementos.some((e) => e.nome === "R.2"), null, { timeout: 15000 });
    await pg.keyboard.press("Escape"); await clica(14, 6); await pg.keyboard.press("r");
    await pg.waitForFunction(() => { const e = dados.folhas["0"].elementos.find((q) => q.nome === "R.2"); return e.terminais[0].y === e.terminais[1].y; }, null, { timeout: 15000 }); await pg.waitForTimeout(400);
    const r = await pg.evaluate(() => ({ msg: $("msg").textContent, classe: $("msg").className, fios: dados.folhas["0"].fios.filter((w) => w.pts.some((p) => p[1] === 6)).map((w) => [w.pts[0], w.pts[w.pts.length - 1]].join(" ")).sort(), curtos: dados.folhas["0"].curtos || null }));
    ok(r.fios.join(" | ") === "16,6 24,9 | 4,9 12,6" && !r.curtos && !(await marcas()).length, `o resistor girado em cima do fio fica em série: ${JSON.stringify(r)}`);
    ok(r.classe === "ok" && /^fio cortado embaixo de R\.2/.test(r.msg), `e a página diz o que fez: ${r.msg}`);
    // girada de novo (de pé): o fio volta a ficar inteiro, e a página diz
    const inteiro = () => pg.waitForFunction(() => dados.folhas["0"].fios.filter((w) => w.pts.some((p) => p[1] === 6)).length === 1, null, { timeout: 15000 }).then(() => true).catch(() => false);
    await pg.keyboard.press("r"); let voltou = await inteiro(); await pg.waitForTimeout(300); let diz = await pg.evaluate(() => $("msg").textContent);
    ok(voltou && /^o fio onde R\.2 estava voltou a ficar inteiro/.test(diz), `girada de novo: o fio volta a ficar inteiro (${diz})`);
    await pg.keyboard.press("r"); await pg.waitForFunction(() => dados.folhas["0"].fios.filter((w) => w.pts.some((p) => p[1] === 6)).length === 2, null, { timeout: 15000 }).catch(() => {}); await pg.waitForTimeout(300);
    // um fio selecionado que é cortado: os dois pedaços ficam na seleção
    const sel = await pg.evaluate(async () => { const antes = dados.folhas["0"].fios.find((w) => w.pts[0][0] === 4 && w.pts[0][1] === 13); ed.multiFios.add(JSON.stringify(antes.pts));
      novoEstado(await api("editor/cmd", { op: "MOVE", args: ["R.2", 14, 16] })); const f = dados.folhas["0"].fios.map((w) => JSON.stringify(w.pts)), n = [...ed.multiFios]; ed.multiFios.clear(); desenha(); return { n: n.length, vivos: n.filter((x) => f.includes(x)).length }; });
    ok(sel.n === 2 && sel.vivos === 2, `um fio da seleção que é cortado: os dois pedaços ficam nela (${JSON.stringify(sel)})`);
    await pg.keyboard.press("Control+z"); await pg.waitForFunction(() => dados.folhas["0"].fios.filter((w) => w.pts.some((p) => p[1] === 6)).length === 2, null, { timeout: 15000 }).catch(() => {}); await pg.waitForTimeout(300);
    // duas peças que saem: a mensagem no plural, cada nome uma vez
    diz = await pg.evaluate(async () => { novoEstado({ ...dados, refeitos: ["R.2", "C.1"] }); await new Promise((r) => setTimeout(r, 50)); const m = $("msg").textContent; novoEstado(await api("editor/estado")); return m; });
    ok(diz === "os fios onde R.2, C.1 estavam voltaram a ficar inteiros", `duas de uma vez: ${diz}`);
    // 3. o desfazer volta os dois; em inglês
    await pg.keyboard.press("Control+z"); await pg.waitForFunction(() => dados.folhas["0"].fios.filter((w) => w.pts.some((p) => p[1] === 6)).length === 1, null, { timeout: 15000 }).catch(() => {});
    ok(await pg.evaluate(() => { const e = dados.folhas["0"].elementos.find((q) => q.nome === "R.2"); return e && e.terminais[0].x === e.terminais[1].x && dados.folhas["0"].fios.filter((w) => w.pts.some((p) => p[1] === 6)).length === 1; }), "um Ctrl+Z desfaz o giro e o corte");
    await pg.evaluate(async () => { maisimI18n.muda("en"); novoEstado(await api("editor/cmd", { op: "INNODE", args: ["R.3", 0, "z"] })); novoEstado(await api("editor/cmd", { op: "OUTNODE", args: ["R.3", 0, "z"] })); }); await pg.waitForTimeout(800);
    await clica(34, 11); m = await marcas(); painel = await pg.evaluate(() => (document.querySelector("#props .em-curto") || {}).textContent);
    ok(m.length === 1 && m[0][1] === "shorted" && /both terminals are on node z.*Separate the terminals/.test(painel || ""), `em inglês: ${JSON.stringify(m)} ${painel}`);
    await pg.evaluate(() => maisimI18n.muda("pt"));
    // 4. no celular: o "Mover" ao lado do Girar, e não dentro do aviso do curto
    const cel = await (await b.newContext({ viewport: { width: 412, height: 860 }, hasTouch: true, isMobile: true, locale: "pt-BR" })).newPage(); cel.on("pageerror", (e) => erros.push("celular: " + e.message));
    await cel.goto(S + "?movel=1&continua=1"); await cel.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].curtos && ed.ligado, null, { timeout: 60000 }); await cel.waitForTimeout(800);
    await cel.evaluate(() => { ajusta(); }); await cel.waitForTimeout(300);
    const no = await cel.evaluate(() => { const s = $("svg"), p = s.createSVGPoint(); p.x = 34 * G; p.y = 11 * G; const r = p.matrixTransform(s.getScreenCTM()); return [r.x, r.y]; }); await cel.touchscreen.tap(...no);
    await cel.waitForSelector("#mv-mover", { timeout: 10000 }).catch(() => {}); const mv = await cel.evaluate(() => { const x = $("mv-mover"); return x && { noAviso: !!x.closest(".em-curto"), comOGirar: !!x.parentNode.querySelector("#p-gira"), aviso: !!document.querySelector("#props .em-curto #p-separa") }; });
    ok(mv && mv.aviso && !mv.noAviso && mv.comOGirar, `no celular, o Mover fica ao lado do Girar (${JSON.stringify(mv)})`); await cel.close();
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message); }
  try { if (arq) { await pede("editor/fechar", { modo: "descartar" }); await pede("editor/apagar_arquivo", { arq, de_vez: true }); } } catch (e) { /* ok */ }
  if (b) await b.close();
  console.log(falhas ? `${falhas} falha(s)` : "OK: tudo certo");
  process.exit(falhas ? 1 : 0);
})();
