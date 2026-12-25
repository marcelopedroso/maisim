// a borda Mudança do gatilho num Run de verdade (22/12/2026: "quando mexer na chave, um gráfico trava e o outro continua"), na
// instância de teste: um botão BT1 entre 5 V e 10 kΩ, com 1 kΩ + 1 µF na saída (carrega com τ = 1 ms e descarrega, pelos 11 kΩ, com 11 ms), e o Scope
// com dois painéis do mesmo sinal, só o de cima com gatilho. Confere:
// - ligar o gatilho com o botão solto: a Mudança já vem escolhida, no Único, armada, com o aviso; sem nível, Ajustar nem linha;
// - apertar: o de cima trava no instante do aperto, com o transitório inteiro, e o de baixo continua; soltar não mexe no travado;
// - Único de novo, com o botão apertado: soltar trava também, sem mudar a configuração;
// - o Normal: troca a varredura a cada mudança e arma sozinho; o Auto não aparece;
// - o Normal com o Run pausado por mais que o prazo da vigia (10 s): segue armado, e a chave mexida na pausa é pega ao continuar;
// - o clique e a mudança quase juntos: o Run aprende de novo onde a fonte está, em vez de ficar armado para sempre;
// - com o Pausar marcado, a mudança é capturada e aparece ao desmarcar; trocar a borda volta a mostrar o nível;
// - o layout do circuito guarda a Mudança;
// - desligar e ligar de novo, no Único e no Normal: arma na hora, sem mostrar a captura da vez passada, e pega a próxima; com os
//   painéis refeitos ou a página recarregada, segue como estava; com o Pausar, vale do clique em diante; o Parar não traz a de antes.
const { chromium } = require("playwright");
const http = require("http");
const path = require("path");
const { execFileSync } = require("child_process");
const { ambiente, PAGINA_URL, PORTA_SIMU } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const api = (rota, corpo) => new Promise((feito, erro) => {
  const d = corpo === undefined ? null : Buffer.from(JSON.stringify(corpo));
  const r = http.request({ host: "127.0.0.1", port: PORTA_SIMU, path: "/maisim/simu/" + rota, method: d ? "POST" : "GET", headers: Object.assign({ "X-MaiSim": "1" }, d ? { "Content-Type": "application/json", "Content-Length": d.length } : {}) },
    (res) => { let b = ""; res.on("data", (x) => { b += x; }); res.on("end", () => { let j; try { j = JSON.parse(b || "{}"); } catch (e) { return erro(new Error(rota + ": " + b.slice(0, 200))); } if (res.statusCode >= 400) erro(new Error(rota + ": " + b.slice(0, 300))); else feito(j); }); });
  r.on("error", erro); r.end(d || undefined);
});
const cmd = (op, ...args) => api("editor/cmd", { op, args });
// o simulador de teste não publica em Scope nenhum (config/teste.env): sobe de novo publicando no da instância, e volta no fim
const reinicia = (extra) => execFileSync(process.env.MAISIM_PYTHON || "python3", [path.resolve(__dirname, "../reinicia.py")], { stdio: "ignore", env: { ...process.env, MAISIM_TESTE_EXTRA: extra } });
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const SOLTO = 5 * Math.exp(-18 / 11);                    // v_c no fim da janela (18 ms depois de soltar)
const BASE = { ativo: false, Ts: 1e-4, atuacoes: [], parametros: [], acionamentos: [], controladores: [], atraso: { modo: "logo", tempo: 0 } };

(async () => {
  let b, volta = false;
  try {
    const amb = ambiente(); if (amb.MAISIM_PUBLICA_SCOPE === "nenhum") { volta = true; reinicia(`MAISIM_PUBLICA_SCOPE=http://127.0.0.1:${amb.MAISIM_PORTA_SCOPE}`); }
    await api("editor/novo", { modo: "descartar" });
    await api("editor/ci", { acao: "inserir", id: "BOTAO", x: 12, y: 8, folha: "0" });
    await cmd("INNODE", "BT1", 0, "vcc"); await cmd("INNODE", "BT1", 1, "n");
    await cmd("CREATE", "U.1", 4, 12, "U"); await cmd("SETP", "U.1", "type", 401); await cmd("SETP", "U.1", "uDC", 5.0); await cmd("INNODE", "U.1", 0, "vcc"); await cmd("OUTNODE", "U.1", 0, "g");
    await cmd("CREATE", "R.1", 24, 12, "R"); await cmd("SETP", "R.1", "R", 1e4); await cmd("INNODE", "R.1", 0, "n"); await cmd("OUTNODE", "R.1", 0, "g");
    await cmd("CREATE", "R.2", 30, 8, "R"); await cmd("SETP", "R.2", "R", 1e3); await cmd("INNODE", "R.2", 0, "n"); await cmd("OUTNODE", "R.2", 0, "c");
    await cmd("CREATE", "C.1", 36, 12, "C"); await cmd("SETP", "C.1", "C", 1e-6); await cmd("INNODE", "C.1", 0, "c"); await cmd("OUTNODE", "C.1", 0, "g");
    await cmd("CREATE", "VOLT.1", 40, 4, "VOLT"); await cmd("OUTNODE", "VOLT.1", 0, "v_c"); await api("editor/mede", { nome: "VOLT.1", tipo: "V", no1: "c", no2: "g" });
    await api("editor/controle", { controle: BASE });
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1400, height: 950 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    await pg.goto(PAGINA_URL + "/maisim/scope/"); await pg.waitForTimeout(500);
    const r0 = await api("editor/rodar", { dt: "1e-05", nome: "gat_mudanca", tfim: "0.02", amostras: "2000", bancada: "1", velocidade: "0.5" });
    let j = r0; for (let i = 0; i < 100 && !(j.t > 0); i++) { await espera(100); j = await api("editor/rodada"); }
    const alvo = (j.vivos.find((v) => /BT1/.test(JSON.stringify(v))) || j.vivos[0]).alvo;
    const botao = (valor) => api("editor/vivo", { alvo, valor, rodada: j.inicio });
    await pg.waitForFunction(() => typeof A !== "undefined" && A && ehBancada(A) && [...document.querySelectorAll(".cartao")].some((c) => c._painel && c._painel.u) && !padraoPendente, null, { timeout: 30000 });
    await pg.waitForTimeout(400);
    await pg.evaluate(() => { let c = paineis(); if (c.length < 2) { const bt = [...document.querySelectorAll("button")].find((x) => x.offsetParent && /^\+ Painel$/.test(x.textContent.trim())); if (bt) bt.click(); } });
    await pg.waitForFunction(() => paineis().length >= 2, null, { timeout: 5000 });
    await pg.evaluate(() => { const c = paineis(); c.slice(0, 2).forEach((p, i) => { p.sinais = ["v_c"]; p.titulo = i ? "livre" : "trava"; criaGrafico(p); }); guardaLayout(); });
    const vista = () => pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "trava"), l = paineis().find((q) => q.titulo === "livre"), c = p.div || [...document.querySelectorAll(".cartao")].find((x) => x._painel === p);
      const y = p.u ? [...p.u.data[1]].filter((v) => v != null && Number.isFinite(v)) : [], x = p.u ? [...p.u.data[0]] : [], lx = l.u ? l.u.data[0] : [], cab = p.gatRes && p.gatRes.A && p.gatRes.A.cab;
      const em = (t) => { let m = 0; x.forEach((v, i) => { if (Math.abs(v - t) < Math.abs(x[m] - t)) m = i; }); return p.u ? p.u.data[1][m] : null; };
      return { estado: c.querySelector(".g-estado").textContent, borda: p.gat.borda, modo: modoGat(p.gat), congelado: !!p.gatCongelado, linha: p.gatNivelPx, t: cab && cab.t && cab.t[0], ini: y[0], fim: y[y.length - 1], tau: em(1), livre: lx[lx.length - 1],
        auto: c.querySelector('.g-modos [data-m="auto"]').hidden, larg: document.documentElement.scrollWidth <= innerWidth + 1 }; });
    const est = (re, ms = 9000) => pg.waitForFunction((s) => { const p = paineis().find((q) => q.titulo === "trava"), c = [...document.querySelectorAll(".cartao")].find((x) => x._painel === p); return new RegExp(s).test(c.querySelector(".g-estado").textContent); }, re, { timeout: ms }).then(() => true, () => false);
    const noCartao = (sel) => pg.evaluate((s) => { const p = paineis().find((q) => q.titulo === "trava"); [...document.querySelectorAll(".cartao")].find((x) => x._painel === p).querySelector(s).click(); }, sel);
    const tsim = async () => (await api("editor/rodada")).t;

    // 1. ligar, com o botão solto
    await noCartao(".b-gat"); await pg.click(".menu-gat .g-on");
    const armou = await est("armado: esperando uma mudança"); let v = await vista();
    const mn = await pg.evaluate(() => { const m = document.querySelector(".menu-gat"), vis = (s) => { const e = m.querySelector(s); return !!(e && e.offsetParent); };
      return { aviso: (m.querySelector(".g-parado") || {}).textContent || "", nota: vis(".g-mud"), nivel: vis(".g-nivel"), ajusta: vis(".g-ajusta"), n: vis(".g-n"), fonte: vis(".g-fonte"), cabe: m.scrollWidth <= m.clientWidth + 1 }; });
    ok(armou && v.borda === "mudanca" && v.modo === "unico" && v.auto, `ligar com o botão solto: a Mudança, no Único, já armada ("${v.estado}"), e sem o Auto`);
    ok(/mudança/.test(mn.aviso) && mn.nota && mn.fonte && !mn.nivel && !mn.ajusta && mn.n && mn.cabe && v.linha == null, "o menu explica e não pede nível, histerese nem Ajustar; o gráfico não tem a linha do nível");
    await (await pg.$(".menu-gat")).screenshot({ path: "scope_gatilho_mudanca_menu.png" });
    await pg.click(".menu-gat .menu-fecha");
    // 2. apertar: o de cima trava, o de baixo continua
    let t0 = await tsim(); await botao(1); const pegou = await est("capturado em t = "); let t1 = await tsim(); v = await vista(); const l0 = v.livre, e0 = v.estado, tcap = v.t;
    ok(pegou && v.congelado && v.t > t0 - 0.05 && v.t < t1 + 0.05 && Math.abs(v.ini) < 0.02 && Math.abs(v.fim - 5) < 0.02 && v.tau > 2.5 && v.tau < 4,
       `apertar: o de cima trava no aperto ("${v.estado}"), com a subida inteira: ${v.ini.toFixed(2)} V antes, ${v.tau.toFixed(2)} V 1 ms depois, ${v.fim.toFixed(2)} V no fim`);
    await pg.screenshot({ path: "scope_gatilho_mudanca.png" });
    await pg.waitForTimeout(1200); await botao(0); await pg.waitForTimeout(1200); v = await vista();
    ok(v.congelado && v.t === tcap && v.livre > l0, `soltar não mexe no travado (t = ${v.t.toFixed(4)} s), e o de baixo continua (${l0.toFixed(1)} → ${v.livre.toFixed(1)})`);
    // 3. o Único de novo, com o botão apertado
    await botao(1); await pg.waitForTimeout(700); await noCartao('.g-modos [data-m="unico"]'); const armou2 = await est("armado: esperando uma mudança"); t0 = await tsim(); await botao(0); const pegou2 = await est("capturado em t = "); v = await vista();
    ok(armou2 && pegou2 && v.t > t0 - 0.05 && Math.abs(v.ini - 5) < 0.02 && Math.abs(v.fim - SOLTO) < 0.03, `armado com o botão apertado: soltar trava também, na mesma configuração (${v.ini.toFixed(2)} → ${v.fim.toFixed(2)} V, a descarga de 11 ms)`);
    // 4. o Normal
    await pg.waitForTimeout(500); await noCartao('.g-modos [data-m="normal"]'); const vistos = [];
    await est("armado: esperando uma mudança");
    for (const val of [1, 0, 1, 0]) { await botao(val); const ate = Date.now() + 8000, certo = val ? 5 : SOLTO; let w;
      do { await espera(150); w = await vista(); } while (!(w.t && !vistos.some((q) => q.t === w.t) && Math.abs(w.fim - certo) < 0.05) && Date.now() < ate);
      vistos.push({ t: w.t, fim: w.fim }); await espera(700); }   // (até o capacitor parar: a próxima vale de uma janela parada em diante)
    ok(vistos.every((q, i) => Math.abs(q.fim - (i % 2 ? SOLTO : 5)) < 0.05 && (!i || q.t > vistos[i - 1].t)), `Normal: a varredura troca a cada mudança e arma sozinho (${vistos.map((q) => q.t && q.t.toFixed(3)).join(", ")} s; "${(await vista()).estado}")`);
    // 4b. o Normal com o Run pausado por mais que o prazo da vigia: a chave mexida na pausa é a mudança do 1º passo
    await est("disparou em t = "); await api("editor/pausar", {}); await espera(12500); const tp = await tsim(); await botao(1); await espera(300); const naPausa = await vista(); await api("editor/continuar", {});
    let vp = null; for (let i = 0; i < 25; i++) { await espera(200); vp = await vista(); if (vp.t > tp - 0.01) break; }
    ok(vp.t > tp - 0.01 && vp.t < tp + 0.02 && Math.abs(vp.fim - 5) < 0.05, `o Normal, com o Run 12,5 s pausado em ${tp.toFixed(3)} s e a chave mexida na pausa: pega ao continuar (t = ${vp.t && vp.t.toFixed(3)} s; na pausa, "${naPausa.estado}")`);
    await espera(700);
    // 5. o clique e a mudança quase juntos: ou captura, ou aprende de novo onde a fonte está; nunca armado para sempre
    let presos = 0, pegos = 0; for (let i = 0; i < 6; i++) { const val = i % 2 ? 0 : 1; await noCartao('.g-modos [data-m="unico"]'); await espera(60 * i); await botao(val); await espera(1800);
      v = await vista(); if (v.congelado) { pegos++; continue; } await est("armado: esperando uma mudança"); await botao(1 - val); if (!(await est("capturado em t = ", 6000))) presos++; await botao(val); await espera(400); }
    ok(!presos, `clicar em Único e mexer no botão 0 a 300 ms depois: ${pegos} de 6 capturados, e nos outros o Run aprendeu de novo e pegou a mudança seguinte (${presos} presos)`);
    // 6. com o Pausar
    await botao(0); await espera(700); await noCartao('.g-modos [data-m="unico"]'); await est("armado: esperando uma mudança"); await pg.evaluate(() => { if (!$("ck-pausar").checked) $("ck-pausar").click(); }); await espera(300);
    await botao(1); await espera(1500); await pg.evaluate(() => $("ck-pausar").click()); const pegou3 = await est("capturado em t = "); v = await vista();
    ok(pegou3 && Math.abs(v.fim - 5) < 0.05, `com o Pausar marcado, a mudança foi capturada e aparece ao desmarcar ("${v.estado}")`);
    // 7. o layout e a volta à borda com nível
    const L = await pg.evaluate(() => JSON.stringify(typeof layoutAtual === "function" ? layoutAtual() : Object.fromEntries(Object.keys(localStorage).map((q) => [q, localStorage[q]]))));
    ok(/mudanca/.test(L), "a Mudança fica no layout guardado");
    await noCartao(".b-gat"); await pg.click('.menu-gat [data-borda="subida"]'); await pg.waitForTimeout(500);
    const comNivel = await pg.evaluate(() => { const m = document.querySelector(".menu-gat"); return !!m.querySelector(".g-nivel").offsetParent && !!m.querySelector(".g-ajusta").offsetParent && !m.querySelector(".g-mud"); });
    ok(comNivel && !(await vista()).auto, "de volta à subida: o nível, o Ajustar e o Auto aparecem");
    // 8. desligar e ligar de novo: a captura de antes, que o servidor ainda guarda, não volta
    await pg.click('.menu-gat [data-borda="mudanca"]'); await pg.click(".menu-gat .menu-fecha"); const liga = async (s) => { await noCartao(".b-gat"); await pg.setChecked(".menu-gat .g-on", s); await pg.click(".menu-gat .menu-fecha"); };
    for (const m of ["unico", "normal"]) {
      await botao(0); await espera(500); await noCartao(`.g-modos [data-m="${m}"]`); await liga(false); await liga(true); await est("armado: esperando uma mudança"); await botao(1); const p1 = await est(m === "unico" ? "capturado em t = " : "disparou em t = "); const a1 = (await vista()).t;
      await liga(false); await liga(true); await est("armado: esperando uma mudança", 4000); await espera(400); const a2 = await vista(); await botao(0); const p2 = await est(m === "unico" ? "capturado em t = " : "disparou em t = "); const a3 = (await vista()).t;
      ok(p1 && a2.t == null && /armado/.test(a2.estado) && p2 && a3 > a1, `${m === "unico" ? "Único" : "Normal"}: desligar e ligar de novo arma ("${a2.estado}"), sem a captura de t = ${a1 && a1.toFixed(3)} s; a próxima, em ${a3 && a3.toFixed(3)} s`);
    }
    // 8b. os painéis refeitos (outra aba mudou o layout) e a página recarregada: a captura desta vez fica, e quem espera segue esperando
    const refaz = () => pg.evaluate(() => montaTudo()), recarrega = async () => { await pg.reload(); await pg.waitForFunction(() => typeof A !== "undefined" && A && A.dados.t && paineis().some((q) => q.titulo === "trava" && q.u), null, { timeout: 15000 }); };
    for (const m of ["normal", "unico"]) {
      const txt = m === "unico" ? "capturado em t = " : "disparou em t = "; await botao(0); await espera(400); await noCartao(`.g-modos [data-m="${m}"]`); await est("armado: esperando uma mudança"); await espera(300); await botao(1); await est(txt); const a = (await vista()).t;
      await refaz(); const s1 = await est(txt, 4000), b1 = (await vista()).t; await recarrega(); const s2 = await est(txt, 4000), b2 = (await vista()).t;
      await liga(false); await liga(true); await est("armado: esperando uma mudança"); await refaz(); await espera(900); const v1 = await vista(); await recarrega(); await espera(900); const v2 = await vista();
      ok(s1 && b1 === a && s2 && b2 === a && v1.t == null && /armado/.test(v1.estado) && v2.t == null && /armado/.test(v2.estado), `${m === "unico" ? "Único" : "Normal"}: com os painéis refeitos e a página recarregada, a captura fica (t = ${[a, b1, b2].map((q) => q && q.toFixed(3)).join(", ")} s), e quem armou de novo segue armado ("${v1.estado}", "${v2.estado}")`);
    }
    // 8c. com o Pausar, a mudança de antes do clique não é desta vez
    for (const m of ["unico", "normal"]) {
      await botao(0); await espera(400); await noCartao(`.g-modos [data-m="${m}"]`); await est("armado: esperando uma mudança"); await pg.evaluate(() => $("ck-pausar").click()); await botao(1); await espera(1200); await liga(false); await liga(true); await espera(1000); await pg.evaluate(() => $("ck-pausar").click());
      await est("armado: esperando uma mudança"); await espera(500); const v3 = await vista(); ok(v3.t == null && /armado/.test(v3.estado), `${m === "unico" ? "Único" : "Normal"}, com o Pausar: ligar de novo vale do clique em diante, sem a mudança de antes dele ("${v3.estado}")`);
    }
    // 8d. o Parar
    await botao(0); await est("disparou em t = "); await liga(false); await liga(true); await est("armado: esperando uma mudança"); await api("editor/parar", {}); await espera(3000); v = await vista();
    ok(v.t == null && !/disparou/.test(v.estado), `o Parar não traz de volta a captura de antes ("${v.estado}")`);
    ok((await vista()).larg && !erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); await api("editor/parar", {}).catch(() => {}); await espera(800); await api("editor/novo", { modo: "descartar" }).catch(() => {}); }
  if (volta) try { reinicia(""); } catch (e) { ok(false, "o simulador de teste não voltou: " + e.message); }
  process.exit(falhas ? 1 : 0);
})();
