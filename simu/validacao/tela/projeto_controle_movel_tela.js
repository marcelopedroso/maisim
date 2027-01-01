// a tela de projeto do controle no celular (/movel.html, 412 × 915 e 360 × 640, de toque), na instância de teste: o botão Projetar na
// aba Controle; um gráfico por vez, preso no alto enquanto os campos rolam embaixo; nada passa da largura; todo alvo de toque tem 44 px;
// os campos com letra de 16 px (menor, o iPhone dá zoom); mexer na régua muda o projeto; Usar estes ganhos escreve no painel; a
// cascata, com as abas Externa e Interna, cabe nas duas larguras
const { chromium } = require("playwright");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  let b;
  try {
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true, locale: "pt-BR" })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    await pg.goto(PAGINA_URL + "/movel.html", { waitUntil: "load" }); await pg.waitForTimeout(1500);
    await pg.locator("#l-exemplos .linha", { hasText: "exemplo_buck_compensador" }).first().tap(); let simu = null;
    for (let k = 0; k < 60 && !simu; k++) { await pg.waitForTimeout(400); simu = pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url())); }
    // o Descartar (o rascunho de um teste anterior) vem quando o computador deixa: com um tempo fixo, num Windows lento ele veio depois e cobriu o
    // botão Projetar. Espera o que vier primeiro, o aviso ou o circuito aberto, como no movel_tela
    const F = pg.frameLocator("#f-simu"), de = F.locator(".modal button", { hasText: "Descartar" }); const abriu = async () => /elementos/.test(await pg.locator("#sub").textContent()); await pg.waitForTimeout(2500);
    for (let k = 0; k < 150 && !(await abriu()); k++) { if (await de.count().catch(() => 0)) await de.first().tap({ timeout: 5000 }).catch(() => {}); await pg.waitForTimeout(400); }
    ok(await abriu() && !(await F.locator(".modal").count()), `o circuito abriu, sem aviso por cima (${(await pg.locator("#sub").textContent()).trim()})`);
    const calma = () => simu.waitForFunction(() => projeto.estado.r && !projeto.estado.voando && !projeto.estado.dePe, null, { timeout: 30000 }).then(() => pg.waitForTimeout(250));
    await pg.locator('.aba[data-tab="controle"]').tap(); await simu.waitForFunction(() => ctl.carregado, null, { timeout: 30000 }); await pg.waitForTimeout(800);
    await F.locator("#ctl-proj-bt").tap(); await calma();
    const mede = () => simu.evaluate(() => { const c = $("ctl-projeto"), rolo = c.querySelector(".pj-rolo"), vis = (x) => x.offsetParent && x.getBoundingClientRect().height > 0; document.querySelector("#pj-mais").open = true; document.querySelectorAll(".pj-dobra.fechada .pj-dobra-bt").forEach((x) => x.click());
      const alvos = [...c.querySelectorAll("button, select, summary, input")].filter(vis), pequenos = alvos.filter((x) => x.getBoundingClientRect().height < 43.5).map((x) => x.id || x.textContent), letra = [...c.querySelectorAll(".pj-campo input, .pj-campo select")].filter(vis).filter((x) => parseFloat(getComputedStyle(x).fontSize) < 16).length;
      const larg = innerWidth, fora = [...c.querySelectorAll("*")].filter((x) => vis(x) && !x.closest("#pj-gs, svg") && x.getBoundingClientRect().right > larg + 0.5).map((x) => x.id || x.className).slice(0, 4);
      return { pequenos, letra, fora, lado: rolo.scrollWidth - rolo.clientWidth, larga: c.classList.contains("larga"), grafs: [...c.querySelectorAll(".pj-g")].filter(vis).length, n: alvos.length, alto: c.querySelector(".pj-graficos").offsetHeight, rolo: rolo.clientHeight, resumo: $("pj-resumo").textContent, painel: document.documentElement.scrollWidth <= innerWidth }; });
    let m = await mede();
    ok(!m.larga && m.grafs === 1 && !m.lado && !m.fora.length && m.painel, `412 px: um gráfico por vez, nada passa da largura ${m.fora.join(", ")}`);
    ok(!m.pequenos.length && !m.letra && m.n > 15, `${m.n} alvos de toque, todos com 44 px ou mais, e os campos com letra de 16 px ${m.pequenos.join(", ")}`);
    ok(/2,5 kHz/.test(m.resumo) && m.alto < 0.62 * m.rolo, `os três números no alto (${m.resumo.trim()}); o gráfico ocupa ${m.alto} de ${m.rolo} px, e os campos ficam à vista`);
    await pg.screenshot({ path: "projeto_controle_movel.png" });
    await simu.evaluate(() => { document.querySelector(".pj-rolo").scrollTop = 500; }); await pg.waitForTimeout(200);
    const p = await simu.evaluate(() => { const g = document.querySelector(".pj-graficos").getBoundingClientRect(), r = document.querySelector(".pj-rolo").getBoundingClientRect(); return Math.abs(g.top - r.top) < 2 && document.elementFromPoint(innerWidth / 2, g.top + 90).closest(".pj-graficos") != null; });
    ok(p, "rolando os campos, o gráfico fica preso no alto");
    for (const v of ["raizes", "degrau"]) { await F.locator(`#pj-vista [data-v="${v}"]`).tap(); await pg.waitForTimeout(250); const g = await simu.evaluate((v) => { const s = $(v === "raizes" ? "pj-raizes" : "pj-degrau"); return { w: s.getBoundingClientRect().width, n: s.querySelectorAll("path").length, t: [...s.querySelectorAll("text")].filter((x) => x.getBoundingClientRect().right > innerWidth).length }; }, v);
      ok(g.w > 300 && g.n >= 1 && !g.t, `${v === "raizes" ? "Raízes" : "Degrau"}: o gráfico inteiro na largura (${Math.round(g.w)} px)`); }
    const antes = await simu.evaluate(() => projeto.estado.r.margens.fc); await F.locator("#pj-fc-r").evaluate((x) => { x.value = 560; x.dispatchEvent(new Event("input", { bubbles: true })); }); await pg.waitForTimeout(150); await calma();
    const depois = await simu.evaluate(() => ({ fc: projeto.estado.r.margens.fc, modo: projeto.estado.r.modo })); ok(depois.modo === "projeto" && Math.abs(depois.fc / antes - 1) > 0.02, `a régua do cruzamento: de ${Math.round(antes)} para ${Math.round(depois.fc)} Hz`);
    await F.locator("#pj-usa").tap(); await pg.waitForTimeout(900); await calma(); ok(await simu.evaluate(() => /ok/.test($("pj-sinc").className) && projeto.estado.r.modo === "painel"), "Usar estes ganhos, com o dedo: sincronizado");
    await pg.setViewportSize({ width: 360, height: 640 }); await pg.waitForTimeout(700); m = await mede(); ok(!m.lado && !m.fora.length && !m.pequenos.length, `360 × 640: nada passa da largura ${m.fora.join(", ")} ${m.pequenos.join(", ")}`);
    // a cascata, nas duas larguras
    const mostra = () => simu.evaluate(() => { const r = document.querySelector(".pj-rolo"); r.scrollTop += $("pj-duas").getBoundingClientRect().top - document.querySelector(".pj-graficos").getBoundingClientRect().bottom - 8; });   // (rola só a tela do projeto: scrollIntoView rolaria também a página de fora)
    await F.locator('#pj-cas [data-v="2"]').tap(); await pg.waitForTimeout(200); await calma(); await F.locator("#pj-malha [data-v=interna]").tap(); await pg.waitForTimeout(200); await calma(); m = await mede(); const c = await simu.evaluate(() => ({ i: projeto.estado.r.cascata.interna.margens.fc, v: projeto.estado.r.margens.fc, alto: $("pj-resumo").parentElement.offsetHeight }));
    ok(Math.abs(c.i - c.v) < 1e-6 && !m.lado && !m.fora.length && !m.pequenos.length && !m.letra && /v_o/.test(m.resumo) && /i_L/.test(m.resumo) && c.alto < 60, `a cascata em 360 px: ${m.resumo.trim()}; nada passa da largura, alvos de 44 px ${m.fora.join(", ")} ${m.pequenos.join(", ")}`);
    await mostra(); await pg.waitForTimeout(250); await pg.screenshot({ path: "projeto_cascata_movel_360.png" });
    await pg.setViewportSize({ width: 412, height: 915 }); await pg.waitForTimeout(700); m = await mede(); await mostra(); await pg.waitForTimeout(250); await pg.screenshot({ path: "projeto_cascata_movel.png" }); ok(!m.lado && !m.fora.length && !m.pequenos.length, `e em 412 px ${m.fora.join(", ")} ${m.pequenos.join(", ")}`);
    await F.locator('#pj-fonte [data-v="digitada"]').tap(); await pg.waitForTimeout(200); await calma(); for (const [k, v] of [["inum", "1"], ["iden", "0.5 + 5e-3 s"], ["cnum", "1"], ["cden", "5e-3 s"]]) { await F.locator(`#pj-${k}`).fill(v); await F.locator(`#pj-${k}`).blur(); await pg.waitForTimeout(200); await calma(); }
    await pg.setViewportSize({ width: 360, height: 640 }); await pg.waitForTimeout(700); m = await mede(); const dg = await simu.evaluate(() => ({ erro: projeto.estado.r.erro, i: $("pj-nome-i").value, y: $("pj-nome-c").value, alt: $("pj-inum").offsetHeight, larg: $("pj-inum").offsetWidth })); ok(!dg.erro && dg.i === "i_L" && dg.y === "v_o" && dg.alt < 60 && dg.larg > 220 && !m.lado && !m.fora.length && !m.pequenos.length && !m.letra, `as duas plantas digitadas em 360 px, com os nomes das medidas do circuito (campos de ${dg.larg} × ${dg.alt} px) ${dg.erro || ""} ${m.fora.join(", ")} ${m.pequenos.join(", ")}`);
    await simu.evaluate(() => { const r = document.querySelector(".pj-rolo"); r.scrollTop += $("pj-dig2").getBoundingClientRect().top - document.querySelector(".pj-graficos").getBoundingClientRect().bottom - 8; }); await pg.waitForTimeout(250); await pg.screenshot({ path: "projeto_cascata_digitada_movel.png" });
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message.split("\n").slice(0, 12).join(" ").slice(0, 900)); }
  if (b) await b.close();
  process.exit(falhas ? 1 : 0);
})();
