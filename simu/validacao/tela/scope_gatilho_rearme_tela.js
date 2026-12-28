// armar de novo o gatilho num Run (scope.js: armaGat, registraGat, retomaArmado; servidor.py: vigia_do), com um Run de mentira e
// um servidor do scope só deste teste (_run_de_teste.py e .js, em portas livres). Marcelo, 22/12: "parece que salvou o trigger passado".
// Confere: depois do Parar, clicar em Normal ou desligar e ligar mostra a captura desta vez, também quando houve outra antes de
// armar; com o Pausar marcado, o disparo de depois do clique em Normal não se perde (na Mudança e na subida); dois painéis de
// mesmo nome e fonte, com a página recarregada, não trocam de lugar; armar muitas vezes noutro painel não apaga a captura de um
// Único; e online, com muitas varreduras na tela, o disparo logo depois de armar é pego.
// E a 1ª vez que se liga o gatilho (O2, 28/12, gravando o vídeo do Run): com o sinal andando bem devagar (o capacitor atrás da chave
// aberta), a Mudança já vem escolhida, com o aviso, e a chave é pega; numa onda, a subida com o nível no meio, como antes.
const { chromium } = require("playwright");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
let b;
const run = require("./_run_de_teste.js")(() => b, ok);        // um Run e a página dele, com estes painéis
const perto = (v, t) => v.t != null && v.t > t - 0.01 && v.t < t + 0.4;                      // a mudança pedida em t cai no bloco seguinte
const f3 = (x) => (x == null ? "nada" : x.toFixed(3));

async function iguaisEParar() {
  // 1. dois painéis iguais; o 1º veio ligado e não foi armado nesta rodada, o 2º é armado de novo; a página recarregada
  const s = await run([{}, {}, { janela: 0.008, on: false }]);
  const m1 = await s.manda({ v: 5 }); await s.ate(0, (v) => perto(v, m1.t)); await s.ate(1, (v) => perto(v, m1.t)); await espera(400);
  await s.clica(1, '.g-modos [data-m="normal"]'); await espera(900); await s.recarrega(); const p1 = await s.ate(0, (v) => perto(v, m1.t), 5000); await espera(700); const p2 = await s.vista(1);
  ok(perto(p1, m1.t) && p2.t == null && /armado/.test(p2.estado), `dois painéis iguais, a página recarregada: o 1º com a sua captura (${f3(p1.t)} s), o 2º armado ("${p2.estado}", ${f3(p2.t)})`);
  // 2. o Parar: a captura desta vez continua ao clicar em Normal e ao desligar e ligar (e não a de antes de armar)
  await s.liga(2, true); await s.ate(2, (v) => /armado/.test(v.estado)); await espera(500);
  const m2 = await s.manda({ v: 0 }); await s.ate(2, (v) => perto(v, m2.t)); await espera(300); await s.manda({ fim: 1 }); await s.pg.waitForFunction(() => A.parado, null, { timeout: 8000 }); await espera(500);
  await s.clica(2, '.g-modos [data-m="normal"]'); await espera(700); const c1 = await s.vista(2); await s.liga(2, false); await espera(200); await s.liga(2, true); await espera(900); const c2 = await s.vista(2);
  ok(perto(c1, m2.t) && perto(c2, m2.t), `depois do Parar, o clique em Normal e desligar e ligar ficam na captura de t = ${f3(m2.t)} s (${f3(c1.t)} e ${f3(c2.t)})`);
  await s.fecha();
}
async function pausarEMuitas() {
  // 3. com o Pausar marcado, armar no Normal vale na hora: o disparo de depois do clique aparece ao desmarcar
  const s = await run([{}, { borda: "subida" }, { modo: "unico" }]), t = [];
  const m0 = await s.manda({ v: 5 }); await s.ate(2, (v) => perto(v, m0.t)); await s.manda({ v: 0 }); await espera(1200);
  await s.pausa(); for (const i of [0, 1]) await s.clica(i, '.g-modos [data-m="normal"]'); await espera(2500); const m = await s.manda({ v: 5 }); await espera(1500); await s.pausa();
  for (const i of [0, 1]) t.push(await s.ate(i, (v) => perto(v, m.t), 4000));
  ok(t.every((v) => perto(v, m.t)), `com o Pausar, armados no Normal: a mudança de t = ${f3(m.t)} s aparece ao desmarcar (Mudança ${f3(t[0].t)}, subida ${f3(t[1].t)})`);
  // 4. 17 vezes armado noutro painel: a captura do Único fica, com a página recarregada
  const u0 = await s.vista(2); for (let j = 0; j < 17; j++) { await s.clica(0, '.g-modos [data-m="normal"]'); await espera(350); }
  await espera(500); await s.recarrega(); const u = await s.ate(2, (v) => perto(v, m0.t), 5000);
  ok(perto(u0, m0.t) && perto(u, m0.t) && /capturado/.test(u.estado), `17 vezes armado noutro painel e a página recarregada: o Único segue com a sua captura (${f3(u.t)} s, "${u.estado}")`);
  await s.fecha();
}
async function online() {
  // 5. online, com 8 varreduras na tela, o próximo pedido espera o orçamento; o disparo logo depois de armar é pego assim mesmo
  const s = await run([{ n: 8 }], "online"); let v = 0;
  for (let j = 0; j < 9; j++) { v = 5 - v; await s.manda({ v }); await espera(700); }
  await s.ate(0, (q) => q.n === 8, 6000); await espera(300); const adia = await s.pg.evaluate(() => Math.round((paineis()[0].gatProx || 0) - performance.now()));
  await s.clica(0, '.g-modos [data-m="normal"]'); await espera(1200); const m = await s.manda({ v: 5 - v }), q = await s.ate(0, (x) => perto(x, m.t), 6000);
  ok(perto(q, m.t), `online: o disparo de 1,2 s depois de armar (com o próximo pedido adiado ${adia} ms) é pego (${f3(q.t)}; foi em ${f3(m.t)} s)`);
  await s.fecha();
}
async function primeiraVez() {
  // 6. o gatilho novo num sinal que só anda, bem devagar, e num seno
  const novo = { on: false, fonte: "", borda: "subida", modo: "auto", nivel: 0, hist: 0 }, s = await run([novo, novo]);
  await s.pg.evaluate(() => { const p = paineis()[1]; p.sinais = ["w"]; criaGrafico(p); }); await s.manda({ v: 0.13, anda: 0.0045 }); await espera(900);
  const liga = async (i) => { await s.clica(i, ".b-gat"); await s.pg.check(".menu-gat .g-on"); await espera(700);
    const r = await s.pg.evaluate((i_) => { const G = paineis()[i_].gat, a = document.querySelector(".menu-gat .g-parado"); return { fonte: G.fonte, borda: G.borda, modo: modoGat(G), nivel: G.nivel, aviso: a ? a.textContent : "" }; }, i);
    await s.pg.click(".menu-gat .menu-fecha"); return r; };
  const d = await liga(0), armou = await s.ate(0, (v) => /armado/.test(v.estado)), m = await s.manda({ v: 10, anda: 0 }), q = await s.ate(0, (v) => perto(v, m.t));
  ok(d.fonte === "v" && d.borda === "mudanca" && d.modo === "unico" && /anda bem devagar, agora em 0,1\d+: escolhi a borda mudança/.test(d.aviso) && /armado/.test(armou.estado) && perto(q, m.t),
     `a 1ª vez, com o sinal andando 4,5 mV por segundo: a Mudança, armada ("${d.aviso.slice(0, 60)}…"), e a chave é pega (${f3(q.t)}; foi em ${f3(m.t)} s)`);
  const w = await liga(1), x = await s.ate(1, (v) => v.t != null);
  ok(w.fonte === "w" && w.borda === "subida" && w.modo === "auto" && Math.abs(w.nivel) < 0.05 && !w.aviso && x.t != null, `num seno, a subida com o nível no meio, como antes (${JSON.stringify(w)})`);
  await s.fecha();
}
(async () => {
  try {
    b = await chromium.launch();
    for (const r of await Promise.allSettled([iguaisEParar(), pausarEMuitas(), online(), primeiraVez()])) if (r.status === "rejected") ok(false, `o teste caiu: ${r.reason && r.reason.message}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
