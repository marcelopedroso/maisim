// à espera do disparo, o painel com gatilho segue ao vivo e só trava quando dispara (scope.js: esperaGat, telaGat, zoomGat), com
// um Run de mentira (_run_de_teste.py e .js, em portas livres). Marcelo, 23/12: "não deveria mostrar o modo running e travar só
// quando o gatilho dispara?" (o gráfico ficava vazio até lá).
// Confere: no Único e no Normal, na Mudança e na subida, armado, o gráfico tem os sinais e anda junto com o painel sem gatilho,
// na mesma largura e com o mesmo eixo; em nenhum instante fica vazio, nem na passagem para a captura; no disparo, trava com o
// instante dele no zero, e o outro painel continua; o clique em Único volta ao vivo na hora; o zoom à espera muda só a largura, e o
// disparo aparece dentro dela; com Fixar eixos, a captura cabe na escala; Pausar segura; o Parar sem disparo não apaga; e também
// numa rodada com tempo final e online. E o que a revisão achou: as marcas do eixo trocam com ele, mesmo com a escala Y igual; com a
// tela parada (Pausar, Parar), o zoom abre o trecho escolhido e a janela mudada vale na hora; Pausar com Auto e com Único; afastar o
// zoom com a janela maior do que a tela não corta a captura; a leitura sob o ponteiro parado; a persistência; Carregar sem escolher;
// e muitos Únicos em dois painéis, sem um deles perder o disparo. E da revisão de 25/12: a linha do nível longe da borda com a fonte
// parada num resto de tensão; os cursores do Medir com a escala do Run, o gatilho e o Pausar; e, na rodada com tempo final que já
// acabou, o clique em Único ou na Mudança mostra o que há nela, em vez de armar para sempre.
const { chromium } = require("playwright");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
let b;
const run = require("./_run_de_teste.js")(() => b, ok);
const perto = (v, t) => v.t != null && v.t > t - 0.01 && v.t < t + 0.4;
const UNICO = '.g-modos [data-m="unico"]', NORMAL = '.g-modos [data-m="normal"]';
const DESDE = /^(µs|ms|s) desde t = /, DISPARO = /^t − t_disparo/;
// o que o gráfico do painel mostra: a largura, o título do eixo, os pontos à vista de v e w, o último valor de w e o instante dele
const telas = (s, is) => s.pg.evaluate((is_) => is_.map((i_) => { const p = paineis()[i_], u = p.u, X = u.scales.x, Y = u.scales.y, [x, v, w] = u.data, n = (y) => { let k = 0; for (let j = 0; j < x.length; j++) if (Number.isFinite(y[j]) && y[j] !== null && x[j] >= X.min - 1e-6 && x[j] <= X.max + 1e-6) k++; return k; };
  const m = [...u.root.querySelectorAll(".u-legend .u-label")][0], leg = u.root.querySelector(".u-legend .u-series:first-child .u-value");
  return { larg: X.max - X.min, min: X.min, max: X.max, ymin: Y.min, ymax: Y.max, eixo: u.axes[0].label, leg: m.textContent, nv: n(v), nw: n(w), xs: [x[0], x[x.length - 1]], ultV: v[v.length - 1], ultW: w[w.length - 1], nivelPx: p.gatNivelPx, marcas: u.axes[0]._values ? u.axes[0]._values.filter((q) => q != null) : [], leitura: (p.area.querySelector(".g-leitura") || {}).textContent,
    agora: x[x.length - 1] + (p.gatEixo ? p.gatEixo.soma : 0), de: X.min + (p.gatEixo ? p.gatEixo.soma : 0), ate: X.max + (p.gatEixo ? p.gatEixo.soma : 0), sob: leg && leg.textContent, amostra: u.root.querySelectorAll(".u-legend .u-series:not(.u-off)").length - 1 }; }), is);
const tela = async (s, i) => (await telas(s, [i]))[0];
// a cada quadro da página: quantas vezes o gráfico do painel ficou sem nenhum ponto de v
const vigia = (s, is) => s.pg.evaluate((is_) => { window.vazios = Object.fromEntries(is_.map((i) => [i, 0])); window.quadros = 0; const f = () => { window.quadros++; for (const i of is_) { const p = paineis()[i], y = p && p.u && p.u.data[1]; if (!y || !Array.prototype.some.call(y, (q) => q != null && Number.isFinite(q))) window.vazios[i]++; } window.vigiaId = requestAnimationFrame(f); }; f(); }, is);
const soma = (s) => s.pg.evaluate(() => { cancelAnimationFrame(window.vigiaId); return { vazios: window.vazios, quadros: window.quadros }; });
const f3 = (x) => (x == null ? "nada" : (+x).toFixed(3));

async function noRun() {
  // 0: Mudança, Único, 10 ms; 1: Mudança, Normal, com a janela (40 ms) maior do que a tela (20 ms); 2: subida, Único; 3: sem gatilho
  const s = await run([{ modo: "unico" }, { janela: 0.04 }, { borda: "subida", modo: "unico" }, { on: false }]);
  await s.ate(0, (v) => /armado/.test(v.estado)); await s.ate(1, (v) => /armado/.test(v.estado)); await espera(500); await vigia(s, [0, 1, 2]);
  const a = await telas(s, [0, 1, 2, 3]); await espera(1000); const c = await telas(s, [0, 1, 2, 3]);
  const larg = [10, 20, 10];
  ok([0, 1, 2].every((i) => c[i].nv > 900 && c[i].nw > 900 && Math.abs(c[i].larg - larg[i]) < 0.1 && DESDE.test(c[i].eixo) && c[i].leg === "t"),
    `armado, o gráfico tem os sinais (${c.slice(0, 3).map((x) => x.nv).join(", ")} pontos) na largura ${c.slice(0, 3).map((x) => x.larg.toFixed(1)).join(", ")} ms, com o eixo do Run ("${c[0].eixo}")`);
  ok([0, 1, 2].every((i) => a[i].eixo !== c[i].eixo && Math.abs(c[i].agora - c[3].agora) < 1e-6 && Math.abs(c[i].xs[1] - c[i].max) < 1e-6) && c[1].eixo === c[3].eixo,
    `e anda junto com o painel sem gatilho ("${a[1].eixo}" → "${c[1].eixo}"; o outro, "${c[3].eixo}")`);
  ok([0, 1, 2].every((i) => +c[i].marcas[0] === 0), `as marcas do eixo começam no 0 (${c[0].marcas.join(" ")})`);
  ok(c[2].nivelPx != null && c[2].ymax > 2.5 && c[2].ymin < 0 && c[0].nivelPx == null, `na subida, a linha do nível aparece sobre o sinal ao vivo (de ${f3(c[2].ymin)} a ${f3(c[2].ymax)})`);
  const m1 = await s.manda({ v: 5 }), q = []; for (const i of [0, 1, 2]) q.push(await s.ate(i, (v) => perto(v, m1.t))); await espera(400);
  const d = [], e = []; for (const i of [0, 1, 2, 3]) d.push(await tela(s, i)); await espera(900); const t2 = []; for (const i of [0, 1, 2, 3]) { e.push(await tela(s, i)); t2.push((await s.vista(i)).t); } const z = await soma(s);
  ok([0, 1, 2].every((i) => perto(q[i], m1.t) && DISPARO.test(e[i].eixo) && DISPARO.test(e[i].leg) && Math.abs(e[i].min + [1, 4, 1][i]) < 0.01 && Math.abs(e[i].max - [9, 36, 9][i]) < 0.01), `no disparo, os três travam com ele no zero (${q.map((v) => f3(v.t)).join(", ")} s; "${e[0].eixo}", de ${e[1].min} a ${e[1].max} ms)`);
  ok([0, 1, 2].every((i) => t2[i] === q[i].t && Math.abs(d[i].ultW - e[i].ultW) < 1e-3 && Math.abs(d[i].xs[1] - e[i].xs[1]) < 0.02 && e[i].nv > 200) && d[3].eixo !== e[3].eixo, `e ficam parados, com o painel sem gatilho andando ("${d[3].eixo}" → "${e[3].eixo}")`);
  ok(z.quadros > 20 && [0, 1, 2].every((i) => z.vazios[i] === 0), `de armado a travado, em nenhum quadro o gráfico ficou vazio (${JSON.stringify(z.vazios)} em ${z.quadros} quadros)`);
  // o Único de novo: ao vivo já no clique; o Normal fica com a última
  await vigia(s, [0]); await s.clica(0, UNICO); const g = await tela(s, 0), gv = await s.vista(0); await s.ate(0, (v) => /armado/.test(v.estado)); await espera(500); const h = await tela(s, 0), n = await tela(s, 1), z2 = await soma(s);
  ok(DESDE.test(g.eixo) && /armando|armado/.test(gv.estado) && gv.t == null && DESDE.test(h.eixo) && h.eixo !== g.eixo && h.ultV === 5 && z2.vazios[0] === 0 && DISPARO.test(n.eixo), `o clique em Único volta ao vivo na hora ("${g.eixo}", ${gv.estado}); o Normal fica com a última ("${n.eixo}")`);
  // os cursores à espera, lidos no eixo da tela
  await s.clica(0, ".g-cur"); const k = (await tela(s, 0)).leitura; await s.clica(0, ".g-cur");
  ok(/^A 1 ms · B 2 ms · Δt = 1 ms/.test(k), `os cursores à espera, no tempo que o eixo mostra ("${k}")`);
  // o zoom à espera: um arrasto de 30 % da largura, longe de onde o disparo aparece
  await s.pg.evaluate(() => { const p = paineis()[0]; p.modo = "x"; p.u.cursor.drag.x = true; p.u.cursor.drag.y = false; p.el.scrollIntoView({ block: "center" }); }); await espera(200);
  const r = await s.pg.evaluate(() => { const q = paineis()[0].u.over.getBoundingClientRect(); return [q.x, q.y, q.width, q.height]; });
  await s.pg.mouse.move(r[0] + r[2] * 0.6, r[1] + r[3] / 2); await s.pg.mouse.down(); await s.pg.mouse.move(r[0] + r[2] * 0.75, r[1] + r[3] / 2); await s.pg.mouse.move(r[0] + r[2] * 0.9, r[1] + r[3] / 2); await s.pg.mouse.up(); await espera(700);
  const l1 = await tela(s, 0), m2 = await s.manda({ v: 0 }); await s.ate(0, (v) => perto(v, m2.t)); await espera(300); const l2 = await tela(s, 0);
  ok(Math.abs(l1.larg - 3) < 0.1 && DESDE.test(l1.eixo) && l1.nv > 250 && Math.abs(l2.larg - 3) < 0.1 && l2.min < 0 && l2.max > 0 && DISPARO.test(l2.eixo), `o zoom à espera (${l1.larg.toFixed(2)} ms, ao vivo) vale na captura, com o disparo dentro (de ${f3(l2.min)} a ${f3(l2.max)} ms)`);
  // Fixar eixos: a escala do sinal parado não corta a captura
  await s.pg.evaluate(() => $("ck-fixar").click()); await s.clica(2, UNICO); await s.ate(2, (v) => /armado/.test(v.estado)); await espera(900); const x1 = await tela(s, 2), m3 = await s.manda({ v: 9 }); await s.ate(2, (v) => perto(v, m3.t)); await espera(500); const x2 = await tela(s, 2); await s.pg.evaluate(() => $("ck-fixar").click());
  ok(DESDE.test(x1.eixo) && x1.nv > 900 && x2.ymax > 9 && Math.abs(x2.min + 1) < 0.01 && Math.abs(x2.max - 9) < 0.01, `com Fixar eixos, segue ao vivo e a captura cabe (até ${f3(x2.ymax)} V, de ${x2.min} a ${x2.max} ms)`);
  // Pausar segura a tela à espera; desmarcado, volta a andar
  await s.clica(2, UNICO); await s.ate(2, (v) => /armado/.test(v.estado)); await espera(500); await s.pausa(); await espera(500); const p1 = await tela(s, 2); await espera(900); const p2 = await tela(s, 2); await s.pausa(); await espera(900); const p3 = await tela(s, 2);
  ok(p1.nv > 900 && p1.eixo === p2.eixo && p1.ultW === p2.ultW && p3.eixo !== p2.eixo && DESDE.test(p3.eixo), `Pausar segura a tela à espera ("${p1.eixo}") e desmarcado ela anda ("${p3.eixo}")`);
  // a página recarregada à espera
  await s.recarrega(); await s.ate(2, (v) => /armado/.test(v.estado)); await espera(500); const y = await tela(s, 2); ok(DESDE.test(y.eixo) && y.nv > 900, `a página recarregada segue ao vivo, armada ("${y.eixo}")`);
  // o Parar sem disparo: a última tela fica
  await s.manda({ fim: 1 }); await s.pg.waitForFunction(() => A.parado, null, { timeout: 8000 }); await espera(900); const w = await tela(s, 2); ok(w.nv > 900 && w.nw > 900, `o Parar sem disparo: a última tela fica (${w.nv} pontos, "${w.eixo}")`);
  await s.fecha();
}
// arrasta no gráfico do painel, da fração a à fração z da largura
async function arrasta(s, i, a, z) {
  const r = await s.pg.evaluate((i_) => { const p = paineis()[i_]; p.modo = "x"; p.u.cursor.drag.x = true; p.u.cursor.drag.y = false; p.el.scrollIntoView({ block: "center" }); const q = p.u.over.getBoundingClientRect(); return [q.x, q.y, q.width, q.height]; }, i);
  const M = s.pg.mouse, y = r[1] + r[3] / 2; await M.move(r[0] + r[2] * a, y); await M.down(); await M.move(r[0] + r[2] * (a + z) / 2, y); await M.move(r[0] + r[2] * z, y); await M.up(); await espera(250);
}
const janela = async (s, i, ms) => { await s.clica(i, ".b-gat"); await s.pg.fill(".menu-gat .g-janela", String(ms)); await s.pg.dispatchEvent(".menu-gat .g-janela", "change"); await s.pg.click(".menu-gat .menu-fecha"); };
const roda = (s, i, dy) => s.pg.evaluate(([i_, d]) => { const o = paineis()[i_].u.over; o.dispatchEvent(new WheelEvent("wheel", { deltaY: d, ctrlKey: true, bubbles: true, cancelable: true })); }, [i, dy]);
async function parada() {
  // 0: subida, Único, com o Medir; 1: janela de 40 ms, maior do que a tela; 2: Normal com 8 varreduras; 3: sem gatilho
  const s = await run([{ borda: "subida", modo: "unico" }, { borda: "subida", janela: 0.04 }, { borda: "subida", n: 8 }, { on: false }]);
  await s.pg.evaluate(() => { for (const i of [0, 2]) paineis()[i].yFixo = [-2, 10]; }); await s.ate(0, (v) => /armado/.test(v.estado)); await espera(600);
  // o menu mexido com o gatilho desligado (a fonte, a borda, a janela antes de ligar): o gráfico é o comum
  await s.pg.evaluate(() => { const p = paineis()[3]; p.gat = null; p.gatSeries = undefined; criaGrafico(p); }); await espera(500); await s.clica(3, ".b-gat");
  await s.pg.selectOption(".menu-gat .g-fonte", "v"); await espera(300); await s.pg.click('.menu-gat [data-borda="descida"]'); await espera(300); const m0 = await s.pg.evaluate(() => { const b = document.querySelector('.menu-gat [data-borda="descida"]'), p = paineis()[3]; return [b.className, b.getAttribute("aria-pressed"), p.gat && p.gat.borda, p.gat && p.gat.on]; }); await s.pg.click(".menu-gat .menu-fecha"); const m1 = await tela(s, 3);
  ok(m0[2] === "descida" && !m0[3] && (/ativo/.test(m0[0]) || m0[1] === "true") && m1.nv > 1500 && DESDE.test(m1.eixo), `o menu mexido antes de ligar: a borda marcada (${m0.join(", ")}) e o gráfico comum (${m1.nv} pontos, "${m1.eixo}")`);
  // a fonte parada num resto de 50 µV: a linha do nível (2,5 V) fica dentro do gráfico, e dá para subi-la com o ponteiro
  await s.manda({ v: 5e-5 }); await espera(900); const nv0 = await s.pg.evaluate(() => { const p = paineis()[1]; p.el.scrollIntoView({ block: "center" }); const q = p.u.over.getBoundingClientRect(); return { px: p.gatNivelPx, nivel: p.gat.nivel, x: q.x + q.width / 2, y: q.y }; });
  await s.pg.mouse.move(nv0.x, nv0.y + nv0.px); await s.pg.mouse.down(); await s.pg.mouse.move(nv0.x, nv0.y + nv0.px / 2); await s.pg.mouse.move(nv0.x, nv0.y + 1); await s.pg.mouse.up(); await espera(300); const nv1 = await s.pg.evaluate(() => paineis()[1].gat.nivel);
  ok(nv0.nivel === 2.5 && nv0.px > 4 && nv1 > 2.55 && nv1 < 2.8, `com a fonte parada em 50 µV, a linha do nível fica a ${nv0.px.toFixed(1)} px da borda, e o arrasto sobe o nível (${nv0.nivel} → ${nv1} V)`);
  // a persistência, à espera: só a tela ao vivo
  const n0 = (await tela(s, 2)).amostra;
  // o zoom para fora, com a tela toda já à vista
  await roda(s, 1, 100); await espera(200); await roda(s, 1, 100); await espera(200);
  // o ponteiro parado sobre o gráfico: a leitura anda com ele
  const u0 = await s.pg.evaluate(() => { const p = paineis()[0]; p.el.scrollIntoView({ block: "center" }); const q = p.u.over.getBoundingClientRect(); return [q.x + q.width * 0.4, q.y + q.height / 2]; }); await s.pg.mouse.move(...u0); await espera(700); const l1 = await tela(s, 0); await espera(900); const l2 = await tela(s, 0); await s.pg.mouse.move(2, 2);
  const seg = (x) => +String(x.sob).replace(",", ".").replace(" s", "") * 1e3;
  ok(l1.sob !== l2.sob && [l1, l2].every((x) => Math.abs(seg(x) - (x.de + 0.4 * x.larg)) < 0.1), `a leitura sob o ponteiro parado acompanha a tela (${l1.sob} → ${l2.sob})`);
  const m = await s.manda({ v: 5 }), t = []; for (const i of [0, 1, 2]) t.push(await s.ate(i, (v) => perto(v, m.t))); await espera(600); const d = await telas(s, [0, 1, 2]);
  ok(DISPARO.test(d[0].eixo) && d[0].marcas.join() === "-1,0,1,2,3,4,5,6,7,8,9", `com a escala Y fixa, as marcas do eixo na captura são as dela (${d[0].marcas.join(" ")})`);
  ok(Math.abs(d[1].min + 4) < 0.01 && Math.abs(d[1].max - 36) < 0.01, `afastar o zoom à espera não corta a captura (de ${d[1].min} a ${d[1].max} ms)`);
  ok(n0 === 2 && d[2].amostra === 16 && DISPARO.test(d[2].eixo), `persistência de 8: à espera, ${n0} curvas; com o disparo, ${d[2].amostra}`);
  // o Medir com o Pausar: a tabela não fica com a captura que saiu da tela
  await s.pg.evaluate(() => { const p = paineis()[0]; p.med.aberto = p.med.fourier = true; mudaMed(p, true); }); await espera(900); const med = () => s.pg.evaluate(() => paineis()[0].el.querySelector(".med-tab").textContent.replace(/\s+/g, " ")), a1 = await med();
  await s.pausa(); await s.clica(0, UNICO); await espera(400); const a2 = await med(); await s.pg.evaluate(() => { const p = paineis()[0]; p.med.aberto = false; mudaMed(p, true); });
  ok(/\d/.test(a1) && !/sem disparo/.test(a1) && /sem disparo na tela/.test(a2), `Único com o Pausar e o Medir aberto: a tabela diz que não há disparo ("${a1.slice(-50)}" → "${a2.slice(-50)}")`);
  // armado durante o Pausar: a linha de estado acompanha; o gráfico fica parado
  const e = await s.ate(0, (v) => /armado/.test(v.estado), 5000), e1 = await tela(s, 0); await espera(600); const e2 = await tela(s, 0);
  ok(/armado: esperando/.test(e.estado) && e1.eixo === e2.eixo && DESDE.test(e1.eixo) && e1.marcas[0] === "0", `armado durante o Pausar: "${e.estado}", com a tela parada ("${e1.eixo}")`);
  // o zoom com a tela parada: o trecho escolhido
  const cur = () => s.pg.evaluate(() => { const p = paineis()[0]; return [p.gat.cur.a + p.gatEixo.soma, p.gat.cur.b + p.gatEixo.soma]; }); await s.pg.evaluate(() => { const p = paineis()[0]; Object.assign(p.gat.cur, { on: true, a: 0.5, b: 1.5 }); desenhaGat(p); });
  const z0 = await tela(s, 0), k0 = await cur(); await arrasta(s, 0, 0.1, 0.3); const z1 = await tela(s, 0), k1 = await cur(); await s.pg.evaluate(() => { const p = paineis()[0]; p.gat.cur.on = false; desenhaGat(p); });
  ok(k0.every((v, i) => Math.abs(v - k1[i]) < 1e-6), `com a tela parada, o zoom não tira os cursores do lugar no sinal (${k0.map((v) => v.toFixed(3)).join(" e ")} ms)`);
  ok(Math.abs(z1.de - (z0.de + 1)) < 0.1 && Math.abs(z1.ate - (z0.de + 3)) < 0.1 && z1.nv > 150, `com o Pausar, o zoom abre o trecho escolhido (de ${z0.de.toFixed(1)} a ${z0.ate.toFixed(1)}: ${z1.de.toFixed(2)} a ${z1.ate.toFixed(2)} ms)`);
  await s.clica(0, NORMAL); await espera(200); await s.clica(0, '.g-modos [data-m="auto"]'); await espera(700); const x = await tela(s, 0); ok(x.nv > 100, `com o Pausar, Normal e depois Auto: o gráfico não esvazia (${x.nv} pontos, "${x.eixo}")`);
  await s.clica(0, UNICO); await s.pausa(); await espera(1200); const z2 = await tela(s, 0), z3 = await tela(s, 3); ok(Math.abs(z2.agora - z3.agora) < 1e-6 && DESDE.test(z2.eixo), `desmarcado, volta ao agora, na largura escolhida (${z2.larg.toFixed(2)} ms, "${z2.eixo}")`);
  // desligado à espera e religado com o Pausar: a tela de agora, e não a de quando foi desligado
  await s.liga(0, false); await espera(1200); await s.pausa(); await espera(200); await janela(s, 0, 9); await espera(300); const y0 = await tela(s, 0); await s.liga(0, true); await espera(300); const w0 = await tela(s, 0), w3 = await tela(s, 3); await s.pausa(); await espera(500); await s.clica(0, UNICO);
  ok(y0.nv > 1500 && DESDE.test(y0.eixo), `desligado e com o Pausar, a janela mudada no menu não mexe no gráfico comum (${y0.nv} pontos, "${y0.eixo}")`);
  ok(w0.nv > 100 && DESDE.test(w0.eixo) && Math.abs(w0.agora - w3.agora) < 1e-6, `desligado à espera e religado com o Pausar: a tela de agora (${w0.nv} pontos, "${w0.eixo}")`);
  // depois do Parar: a janela e o nível mudados no menu valem na hora, e o zoom abre o trecho
  await s.ate(0, (v) => /armado/.test(v.estado)); await s.manda({ fim: 1 }); await s.pg.waitForFunction(() => A.parado, null, { timeout: 8000 }); await espera(700); await janela(s, 0, 4); await espera(700); const j1 = await tela(s, 0);
  ok(Math.abs(j1.larg - 4) < 0.05 && DESDE.test(j1.eixo) && j1.nv > 350, `depois do Parar, a janela de 4 ms vale na hora (${j1.larg.toFixed(2)} ms, ${j1.nv} pontos)`);
  await arrasta(s, 0, 0.25, 0.5); const j2 = await tela(s, 0); ok(Math.abs(j2.de - (j1.de + 1)) < 0.05 && Math.abs(j2.ate - (j1.de + 2)) < 0.05, `e o zoom abre o trecho escolhido (${j2.de.toFixed(2)} a ${j2.ate.toFixed(2)} ms)`);
  // Carregar sem escolher a gravação: a tela continua a da rodada, também ao enquadrar
  await s.pg.evaluate(() => $("bt-carregar").click()); await espera(900); await s.pg.evaluate(() => reseta(paineis()[0])); await espera(500); const g = await tela(s, 0); ok(g.nv > 350, `em Carregar, sem gravação escolhida, enquadrar não esvazia (${g.nv} pontos)`);
  await s.fecha();
}
async function muitosUnicos() {
  // dois painéis armados de novo a cada mudança, 20 vezes: os dois pegam todas (o servidor guarda 16 pedidos)
  const s = await run([{ modo: "unico" }, { borda: "qualquer", modo: "unico" }]), perdeu = []; let v = 0;
  for (let j = 0; j < 20; j++) {
    await s.ate(0, (q) => /armado/.test(q.estado), 4000); await s.ate(1, (q) => /armado/.test(q.estado), 4000); await espera(60); v = 5 - v; const m = await s.manda({ v });
    for (const i of [0, 1]) if (!perto(await s.ate(i, (q) => perto(q, m.t), 3500), m.t)) perdeu.push(`${j + 1}ª no ${i + 1}º`);
    if (perdeu.length > 2) break; for (const i of [0, 1]) await s.clica(i, UNICO);
  }
  ok(!perdeu.length, `20 vezes o Único em dois painéis: nenhum disparo perdido ${perdeu.join(", ")}`);
  await s.fecha();
}
async function comFim() {
  // uma rodada com tempo final, ao vivo: a página tem a rodada inteira, e o painel mostra a última janela
  const s = await run([{ modo: "unico" }, { borda: "subida" }, { on: false }], "comfim");
  await s.ate(0, (v) => /armado/.test(v.estado)); await s.ate(1, (v) => /esperando/.test(v.estado)); await espera(300); const a = [await tela(s, 0), await tela(s, 1)]; await espera(1000); const c = [await tela(s, 0), await tela(s, 1)];
  ok([0, 1].every((i) => c[i].nv > 900 && c[i].nv < 1100 && c[i].nw > 900 && Math.abs(c[i].larg - 10) < 0.1 && DESDE.test(c[i].eixo) && a[i].eixo !== c[i].eixo), `numa rodada com tempo final, à espera: os últimos 10 ms, andando ("${a[0].eixo}" → "${c[0].eixo}")`);
  // o Pausar, com os dados chegando: o zoom é no trecho que estava na tela
  await s.pausa(); await espera(500); const p0 = await tela(s, 1); await espera(900); await arrasta(s, 1, 0.2, 0.4); const p1 = await tela(s, 1); await s.pg.evaluate(() => reseta(paineis()[1])); await espera(200); const p2 = await tela(s, 1); await s.pausa(); await espera(700);
  ok(Math.abs(p1.de - (p0.de + 2)) < 0.1 && Math.abs(p1.ate - (p0.de + 4)) < 0.1 && Math.abs(p2.de - p0.de) < 0.1, `com o Pausar, o zoom abre o trecho escolhido da tela parada (de ${p0.de.toFixed(1)}: ${p1.de.toFixed(2)} a ${p1.ate.toFixed(2)} ms) e enquadrar volta a ela (de ${p2.de.toFixed(1)})`);
  // o trecho é daquele Pausar: com uma varredura no meio (o Auto), não volta no seguinte
  await s.pausa(); await espera(300); await arrasta(s, 1, 0.2, 0.4); await s.clica(1, '.g-modos [data-m="auto"]'); await espera(700); await s.pausa(); await espera(1500); await s.pausa(); const f0 = await s.pg.evaluate(() => A.dados.t[A.dados.t.length - 1] * 1e3); await s.clica(1, NORMAL); await s.clica(1, UNICO); await espera(300); const p3 = await tela(s, 1); await s.pausa(); await espera(400); await s.clica(1, NORMAL);
  ok(p3.nv > 100 && f0 - p3.ate < 90, `noutro Pausar, a tela é a de agora (até ${p3.ate.toFixed(1)} ms, com os dados em ${f0.toFixed(1)})`); await s.pg.evaluate(() => reseta(paineis()[1])); await s.ate(0, (v) => /armado/.test(v.estado)); await espera(900);
  const m = await s.manda({ v: 5 }), q = [await s.ate(0, (v) => perto(v, m.t)), await s.ate(1, (v) => perto(v, m.t))]; await espera(500); const d = [await tela(s, 0), await tela(s, 1)];
  ok([0, 1].every((i) => perto(q[i], m.t) && DISPARO.test(d[i].eixo) && d[i].nv > 200), `e trava no disparo (${q.map((v) => f3(v.t)).join(" e ")} s)`);
  // a rodada acaba: nada mais chega, e o que se arma depois disso vale para ela inteira
  await s.pg.waitForFunction((t) => A.dados.t[A.dados.t.length - 1] > t, m.t + 0.08, { timeout: 10000 }); await s.manda({ fim: 1 }); await s.pg.waitForFunction(() => A.terminou, null, { timeout: 8000 }); await espera(700); await s.clica(1, UNICO); const u1 = await s.ate(1, (v) => v.t != null, 3000), u2 = (await s.clica(0, UNICO), await s.ate(0, (v) => v.t != null, 3000));
  await s.clica(1, ".b-gat"); await s.pg.click('.menu-gat [data-borda="descida"]'); await s.ate(1, (v) => v.t == null, 3000); await s.pg.click('.menu-gat [data-borda="mudanca"]'); const u3 = await s.ate(1, (v) => v.t != null, 3000); await s.pg.click(".menu-gat .menu-fecha"); const g = await tela(s, 1);
  ok([u1, u2, u3].every((v) => perto(v, m.t)) && DISPARO.test(g.eixo) && g.nv > 200, `com a rodada acabada, o Único e a Mudança escolhidos depois mostram o disparo que há nela (${[u1, u2, u3].map((v) => f3(v.t)).join(", ")} s)`);
  // armado nela com um nível que o sinal nunca cruza, e o nível trocado depois, sem clicar de novo: o disparo está no começo, e não nas últimas janelas
  const nivel = async (v) => { await s.clica(1, ".b-gat"); await s.pg.click('.menu-gat [data-borda="subida"]'); await s.pg.fill(".menu-gat .g-nivel", String(v)); await s.pg.press(".menu-gat .g-nivel", "Tab"); await s.pg.click(".menu-gat .menu-fecha"); };
  await nivel(50); await s.clica(1, UNICO); await s.ate(1, (v) => /armado/.test(v.estado) && v.t == null, 3000); await espera(500); const n0 = await s.pg.evaluate(() => [paineis()[1].gatArmado.de, paineis()[1].gat.nivel]);
  await nivel(2.5); const u4 = await s.ate(1, (v) => v.t != null, 3000);
  ok(n0[1] === 50 && n0[0] > m.t + 0.01 && perto(u4, m.t), `e trocar o nível de um Único já armado nela também acha o disparo (${f3(u4.t)} s; a última resposta tinha ido até ${f3(n0[0])} s)`);
  await s.fecha();
}
async function cursores() {
  // a escala do Run em 5 ms e os cursores do Medir a 3 e 1 ms do fim; o gatilho ligado, o Pausar ida e volta, o gatilho desligado
  const s = await run([{ on: false, borda: "subida" }, { on: false }]); await s.pg.evaluate(() => { poeEscala(escalaRun(5)); const p = paineis()[0]; p.med.aberto = true; mudaMed(p); }); await espera(600);
  const deles = () => s.pg.evaluate(() => { const p = paineis()[0], X = p.u.scales.x, f = fimPainel(p), c = curDe(p); return { d: c.map((v) => f - v), dentro: c.every((v) => v >= X.min && v <= X.max), eixo: p.u.axes[0].label }; });
  await s.pg.evaluate(() => { const p = paineis()[0], f = fimPainel(p); Object.assign(p.med.cur, { on: true, a: f - 3, b: f - 1, fim: f }); mudaMed(p); }); await espera(500); const a = await deles();
  await s.liga(0, true); await s.ate(0, (v) => /esperando/.test(v.estado)); await espera(500); await s.pausa(); await espera(400); await s.pausa(); await espera(600); const c = await deles(); await s.liga(0, false); await espera(700); const d = await deles();
  ok([a, c, d].every((q) => q.dentro && Math.abs(q.d[0] - 3) < 0.05 && Math.abs(q.d[1] - 1) < 0.05), `os cursores do Medir ficam à mesma distância do fim com o gatilho, depois do Pausar e sem ele (${[a, c, d].map((q) => q.d.map((v) => v.toFixed(2)).join(" e ")).join("; ")} ms)`);
  await s.fecha();
}
async function online() {
  const s = await run([{ modo: "unico" }, { on: false }], "online"); await s.ate(0, (v) => /armado/.test(v.estado)); await espera(500); const a = await tela(s, 0); await espera(1600); const c = await tela(s, 0);
  ok(c.nv > 100 && c.nw > 100 && DESDE.test(c.eixo) && a.eixo !== c.eixo && Math.abs(c.larg - 10) < 0.1, `online, com a tela reduzida: ao vivo à espera (${c.nv} pontos, "${a.eixo}" → "${c.eixo}")`);
  const m = await s.manda({ v: 5 }), q = await s.ate(0, (v) => perto(v, m.t)); await espera(300); const d = await tela(s, 0); ok(perto(q, m.t) && DISPARO.test(d.eixo), `e trava no disparo (${f3(q.t)} s)`);
  await s.fecha();
}
(async () => {
  try {
    b = await chromium.launch();
    for (const r of await Promise.allSettled([noRun(), parada(), muitosUnicos(), comFim(), online(), cursores()])) if (r.status === "rejected") ok(false, `o teste caiu: ${r.reason && r.reason.message}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
