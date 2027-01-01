// as malhas em cascata na tela de projeto do controle (static/projeto.js, projeto_controle.py), na instância de teste, no computador:
// 1. exemplo_buck_compensador: Cascata troca a malha única por duas (tensão por fora, corrente por dentro), já com uma sugestão; as abas
//    Externa e Interna mostram os campos e os gráficos de cada uma; mudar a interna refaz a externa; o limite da corrente
// 2. Criar escreve as duas malhas em Python e em C; Simular e comparar roda o circuito, e o degrau confere com o calculado; o C dá o
//    mesmo que o Python; com o limite baixo, a corrente pedida para nele, no calculado e no simulado
// 3. boost, buck e buck-boost (a saída negativa), com o PWM do circuito: as mesmas contas conferem
// 4. voltar para uma malha: os números de antes voltam, e o painel de cascata não serve para ela; sem uma segunda medida, o motivo
// 6. o diagrama das malhas: os nomes C1, G1 (externa) e C2, G2 (interna), as funções com os números da malha, a troca de malha e de tipo nos
//    próprios blocos, em seis larguras; e o PID e o tipo III, criados e simulados
// 5. as duas plantas digitadas (o motor CC): os ganhos do painel lidos e trocados, e tudo de volta depois de trocar a fonte ou recarregar
const { chromium } = require("playwright");
const { PAGINA_URL, SIMU_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  let b, pagina;
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 1000 }, locale: "pt-BR" }), pg = pagina = await ctx.newPage(); pg.setDefaultTimeout(12000);
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    const servidor = (rota, corpo) => fetch(SIMU_URL + "/maisim/simu/" + rota, corpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) } : {}).then((r) => r.json());
    const calma = () => pg.waitForFunction(() => projeto.estado.r && !projeto.estado.voando && !projeto.estado.dePe, null, { timeout: 30000 }).then(() => pg.waitForTimeout(250));
    const entra = async (arq) => {
      if (arq) { await pg.waitForTimeout(1000); await servidor("editor/abrir", { arq, modo: "descartar" }); await pg.evaluate((a) => { try { localStorage.setItem("maisim-simu-modelo", a); } catch { /* a primeira página */ } }, arq); }   // (a página reabre o último circuito dela)
      await pg.goto(PAGINA_URL + "/maisim/simu/");
      for (let k = 0; k < 60 && !(await pg.evaluate(() => typeof dados !== "undefined" && dados && dados.editor)); k++) { if (await pg.$(".modal-fundo")) await pg.click(".modal .m-ok"); await pg.waitForTimeout(400); }
      await pg.evaluate(() => mostraDoca("controle")); await pg.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 });
      if (await pg.evaluate(() => $("ctl-projeto").hidden)) await pg.click("#ctl-proj-bt"); await calma(); };
    const R = (f) => pg.evaluate(f), txt = (s) => pg.textContent(s);
    const simula = async () => {                         // Simular e comparar, com a janela do degrau, se aparecer
      await R(() => { projeto.estado.comp = null; projeto.estado.compMsg = ""; }); await pg.click("#pj-simula");
      await pg.waitForFunction(() => document.querySelector(".modal") || projeto.estado.simulando || projeto.estado.comp || projeto.estado.compMsg, null, { timeout: 30000 }); await pg.waitForTimeout(300);   // o que vier primeiro: a janela ou a rodada
      let janela = ""; if (await pg.$(".modal")) { janela = await txt(".modal p"); await pg.click(".modal .m-ok"); }
      await pg.waitForFunction(() => !projeto.estado.simulando && (projeto.estado.comp || projeto.estado.compMsg), null, { timeout: 90000 }); await pg.waitForTimeout(300);
      return { janela, ...(await R(() => ({ rel: projeto.estado.comp && projeto.estado.comp.rel, frase: $("pj-compara").textContent, curvas: document.querySelectorAll("#pj-degrau path.c2").length, n: projeto.estado.comp ? projeto.estado.comp.t.length : 0 }))) }; };
    const cria = async () => { await pg.click("#pj-cria"); await pg.waitForSelector(".modal"); const t = await txt(".modal p"); await pg.click(".modal .m-ok"); await pg.waitForFunction(() => ctl.dados.controle.ativo && ctl.dados.controle.parametros.some((x) => x.nome === "ki_v"), null, { timeout: 20000 }); await pg.waitForTimeout(1200); await calma(); return t; };
    const cascata = async (on = true) => { await pg.click(`#pj-cas [data-v="${on ? 2 : 1}"]`); await pg.waitForTimeout(200); await calma(); }, aba = async (m) => { await pg.click(`#pj-malha [data-v=${m}]`); await pg.waitForTimeout(150); await calma(); };
    const poe = async (id, v) => { await pg.fill(`#pj-${id}`, v); await pg.keyboard.press("Enter"); await pg.waitForTimeout(150); await calma(); };
    const cC = () => R(() => { const c = projeto.estado.r.cascata, m = (x) => x && { tipo: x.tipo, fc: x.margens.fc, pm: x.margens.pm, estavel: x.margens.estavel }; return { externa: m(c.externa), interna: m(c.interna), saida: c.saida, limites: c.limites, erro: projeto.estado.r.erro }; });
    const pars = async () => Object.fromEntries((await servidor("editor/controle")).controle.parametros.map((x) => [x.nome, x.valor]));
    const so = (process.env.SO || "").split(",").filter(Boolean), faz = (n) => !so.length || so.includes(n);

    // 1. duas malhas no lugar de uma
    if (faz("1")) {
      await entra("exemplos/exemplo_buck_compensador.ipes"); ok(await R(() => $("pj-duas").hidden), "sem cascata, uma malha só"); await cascata(); const dica = await txt("#pj-medidas"); ok(/medidores do circuito/.test(dica) && /chave: v_sw\./.test(dica), `a lista da interna diz de onde vem e o que ficou de fora: "${dica}"`); let c = await cC(), v = await R(() => ({ abas: $("pj-malha").textContent, tipos: [...document.querySelectorAll("#pj-tipo [data-v]")].filter((x) => x.offsetWidth).map((x) => x.dataset.v).join(), tex: $("pj-gs").textContent, nota: $("pj-gs-nota").hidden, resumo: $("pj-resumo").textContent, vaza: [...document.querySelectorAll("#ctl-projeto .pj-cartao")].filter((x) => x.scrollWidth > x.clientWidth + 1).length, conj: $("pj-conj-l").hidden, cria: $("pj-cria").hidden, usa: $("pj-usa").hidden }));
      ok(!c.erro && c.saida === "i_L" && c.externa.estavel && c.interna.estavel && Math.abs(c.externa.pm - 60) < 0.5 && Math.abs(c.interna.pm - 60) < 0.5 && c.interna.fc / c.externa.fc > 4.5, `a sugestão: v_o em ${Math.round(c.externa.fc)} Hz e i_L em ${Math.round(c.interna.fc)} Hz, as duas com 60 graus`);
      ok(/Externa v_o/.test(v.abas) && /Interna i_L/.test(v.abas) && v.tipos === "pi,type2,type3,pid" && /ref/.test(v.tex) && !v.nota && /v_o/.test(v.resumo) && /i_L/.test(v.resumo) && !v.vaza && v.conj && !v.cria && v.usa, `as duas abas, com os números: ${v.resumo.trim()}`);
      const antes = c.externa.fc; await aba("interna"); let i = await R(() => ({ fc: $("pj-fc").value, y: $("pj-degrau").textContent, bt: $("pj-ve").textContent, nota: $("pj-gs-nota").hidden }));
      ok(/3,8 kHz/.test(i.fc) && /i_L/.test(i.y) && /i_Ld$/.test(i.bt) && i.nota, `a aba Interna: cruzamento ${i.fc}, o degrau é o da corrente`);
      await poe("fc", "6k"); await poe("pm", "50"); c = await cC(); ok(Math.abs(c.interna.fc - 6000) < 5 && Math.abs(c.interna.pm - 50) < 0.5 && c.externa.fc > antes, `a interna em 6 kHz com 50 graus: a externa sugerida sobe de ${Math.round(antes)} para ${Math.round(c.externa.fc)} Hz`);
      await aba("externa"); await poe("fc", "500"); await poe("pm", "65"); c = await cC(); ok(Math.abs(c.externa.fc - 500) < 1 && Math.abs(c.externa.pm - 65) < 0.5 && Math.abs(c.interna.fc - 6000) < 5, `a externa em ${Math.round(c.externa.fc)} Hz com ${Math.round(c.externa.pm)} graus, sem mexer na interna`);
      const bola = await (await pg.$("#pj-ganho .puxa .bola")).boundingBox(); await pg.mouse.move(bola.x + 7, bola.y + 7); await pg.mouse.down(); for (let k = 1; k <= 6; k++) await pg.mouse.move(bola.x + 7 + 4 * k, bola.y + 7); await pg.mouse.up(); await pg.waitForTimeout(150); await calma(); c = await cC();
      ok(c.externa.fc > 520 && Math.abs(c.interna.fc - 6000) < 5, `arrastar o ponto do Bode muda a malha à vista: externa em ${Math.round(c.externa.fc)} Hz`);
      await poe("fc", "3k"); ok(/estão próximas/.test(await txt("#pj-texto")) || /não|Na malha/.test(await txt("#pj-erro")), "perto demais da interna, a tela avisa"); await poe("fc", "500");
      await aba("interna"); await poe("fc", "30k"); const ruim = await txt("#pj-erro"); await aba("externa"); const fora = await txt("#pj-erro"); ok(ruim.length > 20 && /Na malha interna \(i_L\)/.test(fora), `uma interna que não dá: "${fora.slice(0, 90)}…"`);
      await aba("interna"); await poe("fc", "6k"); await aba("externa"); await pg.click('#pj-ve [data-v="u"]'); await pg.waitForTimeout(200); i = await R(() => ({ leg: $("pj-deg-leg").textContent, c3: document.querySelectorAll("#pj-degrau path.c3").length })); ok(/i_refi_L/.test(i.leg) && i.c3 === 1, "a atuação da externa é a i_ref, com a i_L por cima"); await pg.click('#pj-ve [data-v="y"]');
      await cascata(false); let r = await R(() => ({ modo: projeto.estado.r.modo, fc: projeto.estado.r.margens.fc, duas: $("pj-duas").hidden, sinc: $("pj-sinc").className })); ok(r.duas && r.modo === "painel" && Math.abs(r.fc - 2500) < 3 && /\bok\b/.test(r.sinc), `de volta a uma malha: os ganhos do painel, ${Math.round(r.fc)} Hz`);
      await cascata(); c = await cC(); ok(Math.abs(c.interna.fc - 6000) < 5 && Math.abs(c.externa.fc - 500) < 1, "e a cascata volta com os números que tinha");
      await entra(); c = await cC(); ok(Math.abs(c.interna.fc - 6000) < 5 && Math.abs(c.externa.fc - 500) < 1, "as duas malhas ficam guardadas com o circuito, mesmo recarregando logo depois da última mudança");
      // a gravação já saiu, mas não chegou (a rede lenta): recarregar cancela o pedido, e a mudança vai de novo na saída da página
      await pg.route("**/editor/controle", async (q) => { if (q.request().method() !== "POST") return q.continue(); await new Promise((s) => setTimeout(s, 4000)); await q.continue().catch(() => {}); }, { times: 1 });
      const saindo = pg.waitForRequest((q) => q.method() === "POST" && /editor\/controle$/.test(q.url())); await pg.fill("#pj-fc", "450"); await pg.keyboard.press("Enter"); await saindo; await entra(); c = await cC();
      ok(Math.abs(c.externa.fc - 450) < 1 && Math.abs(c.interna.fc - 6000) < 5, `recarregar com a gravação a caminho também não perde a mudança: externa em ${Math.round(c.externa.fc)} Hz`);
      await poe("fc", "500"); await pg.waitForTimeout(1300);
    }
    // 2. o código das duas malhas, a simulação, o C contra o Python e o limite da corrente
    if (faz("2")) {
      await entra("exemplos/exemplo_buck_compensador.ipes"); await cascata(); const t = await cria(); let p = await pars(); const c0 = (await servidor("editor/controle")).controle;
      ok(/duas malhas/.test(t) && p.ki_v > 0 && p.ki_i > 0 && p.i_max > 0 && p.i0 > 2 && p.ki === undefined && p.fz1 === undefined && p.v_ref === 24 && c0.acionamentos.length === 1, `o painel fica com os ganhos das duas (${Object.keys(p).length} parâmetros), e os da malha antiga saem`);
      ok(/e\["externa"\]/.test(c0.codigo) && /e->interna/.test(c0.c.arquivos["controle.c"]) && !/[{}](saida|ref|l|se|si)[{}]/.test(c0.codigo + c0.c.arquivos["controle.c"]) && await R(() => !document.querySelector("#pj-sinc").textContent.includes("outros")), `o código em Python e em C; ${await txt("#pj-sinc")}`);
      let s = await simula(); ok(s.rel != null && s.rel < 0.05 && s.curvas === 1, `buck, PWM no código: ${s.frase}`); await pg.screenshot({ path: "projeto_cascata.png" });
      const roda = async (linguagem) => { let j = await servidor("editor/rodar", { ...(await R(() => sim.par)), velocidade: "", bancada: "", linguagem, nome: `cascata_${linguagem}` }); for (let k = 0; k < 200 && ["preparando", "rodando"].includes(j.estado); k++) { await pg.waitForTimeout(300); j = await servidor("editor/rodada"); } return j; };
      const jp = await roda("python"), jc = await roda("c"), cp = await servidor("editor/controle/compara", { a: jp.arquivo, b: jc.arquivo });
      ok(jp.estado === "fim" && jc.estado === "fim" && cp.iguais && cp.colunas.some((x) => x.nome === "i_ref"), `o controle.c dá o mesmo que o controle.py, em ${(cp.colunas || []).length} sinais, com a i_ref`);
      await aba("interna"); await pg.fill("#pj-fc", "5k"); await pg.keyboard.press("Enter"); await pg.waitForTimeout(150); await calma(); await aba("externa"); await poe("fc", "900"); await poe("imax", "2.5");
      const l = await R(() => ({ sat: projeto.estado.r.degrau.satura, max: Math.max(...projeto.estado.r.degrau.u), t: $("pj-texto").textContent, usa: $("pj-usa").disabled })); ok(l.sat && Math.abs(l.max - 2.5) < 1e-9 && /i_ref chega ao limite/.test(l.t) && !l.usa, "com o limite em 2,5 A, a i_ref calculada para nele, e a tela diz");
      s = await simula(); p = await pars(); ok(p.i_max === 2.5 && s.rel != null && s.rel < 0.08, `o limite foi para o painel, e o simulado também para nele: ${s.frase}`);
      await poe("imax", "1"); ok(/não deixa chegar/.test(await txt("#pj-avisos")), `um limite abaixo da corrente do ponto: "${(await txt("#pj-avisos")).slice(0, 90)}"`); await pg.fill("#pj-imax", ""); await pg.keyboard.press("Enter"); await pg.waitForTimeout(150); await calma();
      await poe("alvo", "12"); await pg.click("#pj-usa"); await pg.waitForSelector(".modal"); await pg.click(".modal .m-ok"); await pg.waitForTimeout(700); await calma(); p = await pars(); ok(p.v_ref === 12 && Math.abs(p.i0 - 1.2) < 0.01 && p.d0 < 0.28, `em 12 V: a v_ref, o d0 e o i0 (${p.i0} A) vão juntos`);
      await cascata(false); const u = await R(() => ({ usa: $("pj-usa").hidden, cria: $("pj-cria").hidden, modo: projeto.estado.r.modo })); ok(u.usa && !u.cria && u.modo === "projeto", "de volta a uma malha, a tela oferece criar o controle dela: o código de agora tem duas");
    }
    // 3. os outros conversores, com o PWM do circuito
    for (const [n, arq, lim] of [["3", "exemplo_boost", 0.05], ["4", "exemplo_buck", 0.05], ["5", "exemplo_buck_boost", 0.08]]) if (faz(n)) {
      await entra(`exemplos/${arq}.ipes`); await cascata(); const c = await cC(); await cria(); const s = await simula(), p = await pars();
      ok(!c.erro && s.rel != null && s.rel < lim && (arq !== "exemplo_buck_boost" || (p.ki_v < 0 && p.v_ref < 0 && p.ki_i > 0)), `${arq}: externa em ${Math.round(c.externa.fc)} Hz, interna em ${Math.round(c.interna.fc)} Hz. ${s.frase}`);
    }
    // 4. a malha de corrente que ganha uma de tensão por fora; sem uma segunda medida, o motivo; em inglês
    if (faz("6")) {
      await entra("exemplos/exemplo_ponte_h_cc.ipes"); await cascata(); const e = await txt("#pj-erro"); ok(/precisa de duas medidas/.test(e), `sem uma segunda medida que sirva: "${e.slice(0, 80)}…"`); await cascata(false); ok(await R(() => $("pj-erro").hidden), "e uma malha só continua dando");
      await entra("exemplos/exemplo_buck.ipes"); await R(() => maisimI18n.muda("en")); await pg.waitForTimeout(500); await calma(); await cascata();
      const en = await R(() => { const t = $("ctl-projeto").innerText + [...document.querySelectorAll("#ctl-projeto [title]")].map((x) => x.title).join(" "); return { t, pt: t.match(/\b(margem|malha|planta|ganho|cruzamento|saída|painel|interna|externa|cascata|corrente|limite)\b/gi) || [] }; });
      ok(/Outer v_o/.test(en.t) && /Inner i_L/.test(en.t) && !en.pt.length, `em inglês, sem português à vista ${en.pt.join(", ")}`); await R(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);
    }
    // 6. o diagrama das malhas
    if (faz("8")) {
      await entra("exemplos/exemplo_buck_compensador.ipes"); const nomes = () => R(() => [...document.querySelectorAll("#pj-ml .ml-n em")].map((x) => x.textContent).join()), tipos = () => R(() => [...document.querySelectorAll("#pj-ml .ml-tipo")].map((x) => x.value).join());
      ok(await nomes() === "C(s),G(s)" && await tipos() === "type3" && !(await R(() => document.querySelector(".ml-int"))), `uma malha: ${await nomes()}, com o tipo do painel`); await cascata();
      const fios = await R(() => [...document.querySelectorAll("#pj-ml .ml-l b")].map((x) => x.textContent).join(" ")), tex = await R(() => [...document.querySelectorAll("#pj-ml .ml-f")].map((x) => x.textContent)), c0 = await cC();
      ok(await nomes() === "C1(s),C2(s),G2(s),G1(s)" && fios === "vref iref d iL vo" && /4,855/.test(tex[2]) && tex[3].replace(/[^0-9,]/g, "").endsWith("10"), `as duas, na ordem do sinal: ${fios}; G2 e G1 com os números do circuito`);
      await pg.click('#pj-ml .ml-int .ml-t'); await calma(); const naI = await R(() => projeto.estado.r.cascata.malha); await pg.click('#pj-ml .ml-b[data-b="g1"]'); await calma(); ok(naI === "interna" && await R(() => projeto.estado.r.cascata.malha) === "externa", "clicar numa malha do desenho leva os campos e os gráficos para ela");
      await pg.selectOption(".ml-tipo[data-m=interna]", "type3"); await calma(); await pg.selectOption(".ml-tipo[data-m=externa]", "pid"); await calma(); const c1 = await cC(), p1 = await R(() => projeto.estado.r.painel.parametros.filter((x) => x.valor).map((x) => x.nome).join(" "));
      ok(c1.externa.tipo === "pid" && c1.interna.tipo === "type3" && Math.abs(c1.externa.fc - c0.externa.fc) < 2 && Math.abs(c1.externa.pm - c0.externa.pm) < 1 && c1.externa.estavel && c1.interna.estavel && /fz2_v fp1_v ki_i/.test(p1) && /fp2_i/.test(p1), `o tipo no próprio bloco: ${await tipos()}, com o mesmo cruzamento e a mesma margem`);
      for (const [w, h] of [[1920, 950], [1600, 1000], [1366, 768], [1240, 860], [860, 900], [390, 860]]) { await pg.setViewportSize({ width: w, height: h }); await pg.waitForTimeout(500);
        const m = await R(() => { const e = $("pj-ml"), o = e.getBoundingClientRect(), rs = [...e.querySelectorAll(".ml-b, .ml-s, .ml-l b, .ml-l small, .ml-t")].filter((x) => x.offsetParent).map((x) => [x.textContent.slice(0, 14), x.getBoundingClientRect()]), bate = [];
          rs.forEach(([n, a], i) => { if (a.right > o.right + 1 || a.left < o.left - 1) bate.push("fora: " + n); rs.slice(i + 1).forEach(([k, b2]) => { if (a.left < b2.right - 1 && b2.left < a.right - 1 && a.top < b2.bottom - 1 && b2.top < a.bottom - 1) bate.push(`${n} × ${k}`); }); });
          return { bate, cabe: e.scrollWidth <= e.clientWidth && document.querySelector("#pj-ml .ml-ext").getBoundingClientRect().right <= o.right + 0.3, pe: e.classList.contains("em-pe") }; });
        ok(!m.bate.length && m.cabe && m.pe === w < 1000, `${w} px: o desenho cabe, ${m.pe ? "em pé" : "deitado"}, sem nada por cima de nada ${m.bate.join("; ")}`); }
      await pg.setViewportSize({ width: 1600, height: 1000 }); await pg.waitForTimeout(500); await cria(); const p = await pars(), s = await simula(); ok(p.fz2_v > 0 && p.fp2_i > 0 && s.rel != null && s.rel < 0.08, `PID por fora e tipo III por dentro, criados e simulados: ${s.frase}`); await pg.screenshot({ path: "projeto_cascata_diagrama.png" });
    }
    // 5. as duas plantas digitadas: o motor CC, que não dá a planta pelo desenho
    if (faz("7")) {
      const digita = async (o) => { for (const [k, v] of Object.entries(o)) { await pg.fill(`#pj-${k}`, v); await pg.keyboard.press("Tab"); await pg.waitForTimeout(150); await calma(); } };
      const motor = { "nome-i": "i_a", inum: "1", iden: "0.5 + 5e-3 s", "nome-c": "w", cnum: "1", cden: "5e-3 s" };
      await entra("exemplos/exemplo_motor_cc.ipes"); await pg.click('#pj-fonte [data-v="digitada"]'); await calma(); await cascata(); const falta = await txt("#pj-erro"); await digita(motor); let c = await cC(); const p0 = await pars();
      ok(/Digite as duas plantas/.test(falta) && !c.erro && Math.abs(c.interna.fc - 502) < 2 && Math.abs(c.externa.fc - 32.8) < 0.3 && /ok/.test(await R(() => $("pj-sinc").className)), `o motor, digitado: os ganhos do painel dão ${Math.round(c.interna.fc)} Hz na corrente e ${c.externa.fc.toFixed(1)} Hz na velocidade`);
      const v = await R(() => ({ tit: $("pj-tit-c").textContent, lim: $("pj-imax").placeholder, sel: $("pj-l-interna").offsetHeight, uma: $("pj-dig1").offsetHeight, cria: $("pj-cria").offsetHeight, eixo: [...document.querySelectorAll("#pj-degrau text")].map((x) => x.textContent) }));
      ok(v.tit === "Externa: de i_a até w" && v.lim === "sem limite" && !v.sel && !v.uma && !v.cria && v.eixo.includes("w"), `os campos das duas, com os nomes ("${v.tit}")`); await pg.screenshot({ path: "projeto_cascata_digitada.png" });
      await pg.click("#pj-sugere"); await calma(); c = await cC(); ok(c.externa.pm > 59 && c.interna.pm > 59 && !(await R(() => $("pj-usa").disabled)), "Sugerir: 60 graus nas duas, e o painel ainda tem os ganhos de antes");
      await pg.click("#pj-usa"); await pg.waitForTimeout(900); await calma(); const p1 = await pars(); ok(p1.Kp_w > 1.5 * p0.Kp_w && p1.Kp_i > p0.Kp_i && p1.Vdc === p0.Vdc && !("i_max" in p1), `Usar estes ganhos: Kp_w de ${p0.Kp_w} para ${p1.Kp_w}, Kp_i de ${p0.Kp_i} para ${p1.Kp_i}, e o resto fica`);
      await aba("interna"); ok(await R(() => document.querySelector("#pj-ve [data-v=u]").textContent === "u" && projeto.estado.r.planta.entrada === "u"), "na interna, a entrada é a atuação u");
      await pg.click('#pj-fonte [data-v="circuito"]'); await calma(); const e = await txt("#pj-erro"); await pg.click('#pj-fonte [data-v="digitada"]'); await calma(); await cascata(false); await cascata(); const c2 = await cC(), nomes = await R(() => [$("pj-nome-i").value, $("pj-nome-c").value].join());
      ok(/digite a planta/.test(e) && !c2.erro && nomes === "i_a,w" && Math.abs(c2.interna.fc - c.interna.fc) < 1, "do circuito e de volta, uma malha e de volta: as plantas, os nomes e os números ficam");
      await entra(null); c = await cC(); ok(!c.erro && c.saida === "i_a" && Math.abs(c.interna.fc - c2.interna.fc) < 1, "e com a página recarregada também");
    }
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { if (pagina) await pagina.screenshot({ path: "projeto_cascata_caiu.png" }).catch(() => {}); ok(false, "o teste caiu: " + e.message.split("\n").slice(0, 3).join(" ")); } finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
