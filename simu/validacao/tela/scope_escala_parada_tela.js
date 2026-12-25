// a escala vertical de um sinal parado (página de teste 7200 → scope 7202), Marcelo em 24/12: a corrente de um LED (0,47 mA)
// aparecia como zero, num eixo de −1 a 1. Um valor que não muda à vista vai do zero até ele, numa escala de pelo menos 10 µA ou
// 1 mV; o resíduo de uma chave aberta (8 nA depois de 0,47 mA, 50 µV depois de 5 V) fica no zero, na escala do sinal; e o que
// varia continua com a faixa justa de antes.
// Gravação feita aqui (apagada no fim), 400 amostras de 0 a 40 ms. Sem fotos.
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs"), path = require("path");
const SM = path.resolve(__dirname, "../../.."), PASTA = path.join(__dirname, "..", "tmp_scope_escala_parada");
const { PAGINA_URL } = require("./_servidor.js");
const B = PAGINA_URL;
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const perto = (a, b, rel = 1e-6) => Math.abs(a - b) <= rel * Math.max(Math.abs(a), Math.abs(b), 1e-30);
(async () => {
  let b;
  try {
    fs.mkdirSync(PASTA, { recursive: true });
    const arq = path.join(PASTA, "scope_parada.npz");
    execFileSync(process.env.MAISIM_PYTHON || "python3", ["-c", `import numpy as np, json
t = np.arange(400) * 1e-4; u = np.ones(400); ab = t >= 0.02; r = np.where(np.arange(400) % 2, 1, -1)
meta = {"planta": "gecko-maisim", "rotulo": "parada", "dt": 1e-4, "Ts": 1e-4, "n_fino": 1, "dt_gecko": 1e-6, "tfim": 0.04, "sinais": [], "acionamentos": []}
np.savez(${JSON.stringify(arq)}, meta=np.array(json.dumps(meta)), t=t,
  i_led=0.5e-3*u, i_ruido=0.5e-3*u*(1 + 2e-13*r), i_neg=-0.5e-3*u, i_zero=0*u, i_fuga=8.3e-9*u, v_dc=400*u, v_led=3*u,
  i_ch=np.where(ab, 8.3e-9*(1 + 1e-5*r), 0.47e-3), i_chn=np.where(ab, -8.3e-9, -0.47e-3), i_cz=np.where(ab, 0, 0.47e-3),
  i_inr=np.where(t < 1e-3, 50, 5e-3), i_fr=-8.3e-9*(1 + 1e-5*r), i_ns=100e-9*np.sin(2*np.pi*50*t),
  i_nd=100e-9 + 1e-9*r, v_baixo=50e-6*u, v_bt=np.where(ab, 50e-6, 5), i_rele=np.where(ab, 2.4e-6, 24e-3), i_pico=np.where(t < 1e-3, 500, 0.47e-3),
  i_f1=4.5e-9*u, i_f2=5e-9*u, i_ca=np.where(ab, 0.3e-6, 1)*np.sin(2*np.pi*200*t), i_ac=np.where(t < 2e-3, 0.5e-3, 100e-9*np.sin(2*np.pi*200*t)),
  v_zero=0*u, i_3u=3e-6*u, i_50u=50e-6*u, v_lig=np.where(ab, 0.5e-6, 5), Sub_1_v_o=50e-6*u, i_fz=np.where(ab, 0, 8.3e-9), i_inf=np.where(ab, 0, np.where(t < 1e-3, np.inf, 0.0)), v_ond=400 + 1e-3*r, i_sen=0.4e-3*np.sin(2*np.pi*50*t))`]);
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1500, height: 900 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    await pg.goto(`${B}/maisim/scope/?a=${encodeURIComponent(path.relative(SM, arq))}`);
    await pg.waitForFunction(() => typeof paineis === "function" && A && A.dados && A.dados.i_led && paineis().some((p) => !p.xy), null, { timeout: 15000 });
    await pg.evaluate(() => { window.__p = paineis().find((p) => !p.xy); });
    // a escala do painel com estes sinais: a faixa do eixo, as marcas e onde caem a linha (o último valor) e o zero, de 0 (em baixo) a 1
    const mede = (sinais, op = {}) => pg.evaluate(async ([sinais, op]) => {
      const p = window.__p; p.sinais = sinais; p.ganhos = op.ganhos || {}; p.yZoom = null; mudaX(p, op.x || null); criaGrafico(p); atualiza(p);
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      const u = p.u, y = u.scales.y, d = u.data[1], h = (v) => (v - y.min) / (y.max - y.min);
      return { min: y.min, max: y.max, marcas: u.axes[1]._values.filter(Boolean), linha: h(d[d.length - 1]), zero: h(0) };
    }, [sinais, op]);
    const txt = (e) => `eixo de ${e.min.toPrecision(3)} a ${e.max.toPrecision(3)} (${e.marcas.join(" ")}), a linha a ${(e.linha * 100).toFixed(0)} % da altura, o zero a ${(e.zero * 100).toFixed(0)} %`;
    const doZeroA = (e, v) => perto(e.min, Math.min(0, v) - 0.05 * Math.abs(v)) && perto(e.max, Math.max(0, v) + 0.05 * Math.abs(v));

    let e = await mede(["i_led"]);
    ok(doZeroA(e, 0.5e-3) && e.linha > 0.9 && e.zero < 0.1 && e.marcas.some((m) => m === "500µ" || m === "400µ"), `0,5 mA parado aparece longe do zero: ${txt(e)}`);
    e = await mede(["i_ruido"]);
    ok(doZeroA(e, 0.5e-3 * (1 + 2e-13)) && e.linha > 0.9, `com o ruído numérico (2e-13 do valor), o mesmo: ${txt(e)}`);
    e = await mede(["i_neg"]);
    ok(doZeroA(e, -0.5e-3) && e.linha < 0.1 && e.zero > 0.9 && e.marcas.some((m) => /^-(500|400)µ$/.test(m)), `−0,5 mA parado: o zero em cima e a linha embaixo: ${txt(e)}`);
    e = await mede(["i_zero"]);
    ok(perto(e.min, -1.1) && perto(e.max, 1.1) && perto(e.linha, 0.5), `sempre zero: a linha no meio, de −1 a 1: ${txt(e)}`);
    e = await mede(["v_dc"]);
    ok(doZeroA(e, 400), `400 V parados: ${txt(e)}`);
    e = await mede(["i_led"], { ganhos: { i_led: 10 } });
    ok(doZeroA(e, 5e-3), `0,5 mA com ×10: ${txt(e)}`);

    // a chave aberta desde o começo: a menor escala é 10 µA (1 mV), e a fuga encosta no zero dela
    e = await mede(["i_fuga"]);
    ok(doZeroA(e, 1e-5) && e.linha - e.zero < 0.01 && e.linha > e.zero && e.marcas.some((m) => /µ$/.test(m)), `só 8,3 nA na gravação: no zero, numa escala de 10 µA: ${txt(e)}`);
    e = await mede(["i_fr"]);
    ok(doZeroA(e, -1e-5) && Math.abs(e.linha - e.zero) < 0.01, `−8,3 nA com o ruído de 1e-5: o mesmo, para baixo: ${txt(e)}`);
    e = await mede(["v_baixo"]);
    ok(doZeroA(e, 1e-3) && e.linha - e.zero < 0.06, `o nível baixo de um botão com 10 kΩ, 50 µV: perto do zero, numa escala de 1 mV: ${txt(e)}`);
    e = await mede(["i_f1", "i_f2"]);
    ok(doZeroA(e, 1e-5), `duas fugas, 4,5 e 5 nA, no mesmo painel: ${txt(e)}`);
    e = await mede(["Sub_1_v_o"]);
    ok(doZeroA(e, 1e-3) && e.linha - e.zero < 0.06, `e com o voltímetro dentro de um subcircuito: ${txt(e)}`);
    // uma tensão em zero no mesmo painel não esconde a corrente
    e = await mede(["i_led", "v_zero"]);
    ok(doZeroA(e, 0.5e-3) && e.linha > 0.9, `0,5 mA junto com uma tensão em zero: ${txt(e)}`);
    e = await mede(["i_3u", "v_zero"]);
    ok(doZeroA(e, 1e-5) && e.linha > 0.3, `3 µA junto com uma tensão em zero, na escala de 10 µA: ${txt(e)}`);
    // e depois da chave fechada: a escala continua a do sinal, com a fuga no zero
    const aberta = { x: [25, 39] };
    e = await mede(["i_ch"], aberta);
    ok(doZeroA(e, 0.47e-3) && Math.abs(e.linha - e.zero) < 0.001, `chave aberta, 8,3 nA depois de 0,47 mA: a escala do sinal e a linha no zero: ${txt(e)}`);
    e = await mede(["i_chn"], aberta);
    ok(doZeroA(e, -0.47e-3) && Math.abs(e.linha - e.zero) < 0.001, `o mesmo com a corrente negativa: ${txt(e)}`);
    e = await mede(["i_cz"], aberta);
    ok(doZeroA(e, 0.47e-3) && perto(e.linha, e.zero), `zero exato depois de 0,47 mA: ${txt(e)}`);
    e = await mede(["i_ch"], { x: aberta.x, ganhos: { i_ch: 1000 } });
    ok(doZeroA(e, 0.47) && Math.abs(e.linha - e.zero) < 0.001, `o resíduo com ×1000 continua resíduo (conta o valor real): ${txt(e)}`);
    e = await mede(["i_ch", "i_zero"], aberta);
    ok(doZeroA(e, 0.47e-3), `junto com um sinal sempre zero: ${txt(e)}`);
    e = await mede(["i_inr"], aberta);
    ok(doZeroA(e, 5e-3) && e.linha > 0.9, `5 mA depois de um pico de 50 A não são resíduo: ${txt(e)}`);
    e = await mede(["i_pico"], aberta);
    ok(doZeroA(e, 0.47e-3) && e.linha > 0.9, `nem 0,47 mA depois de um pico de 500 A (um capacitor carregando): ${txt(e)}`);
    e = await mede(["v_bt"], aberta);
    ok(doZeroA(e, 5) && e.linha - e.zero < 0.001, `botão solto, 50 µV depois de 5 V: o nível baixo no zero: ${txt(e)}`);
    e = await mede(["i_rele"], aberta);
    ok(doZeroA(e, 24e-3) && e.linha - e.zero < 0.001, `2,4 µA de uma chave de 10 MΩ depois de 24 mA: ${txt(e)}`);
    e = await mede(["i_rele"], { x: aberta.x, ganhos: { i_rele: 100 } });
    ok(doZeroA(e, 2.4) && e.linha - e.zero < 0.001, `e o mesmo com ×100: ${txt(e)}`);
    e = await mede(["i_inr"], { x: aberta.x, ganhos: { i_inr: 0.01 } });
    ok(doZeroA(e, 5e-5) && e.linha > 0.9, `5 mA depois de 50 A com ×0,01, como sem ganho: ${txt(e)}`);
    e = await mede(["i_50u", "v_lig"], aberta);
    ok(e.linha > 0.9 && e.max < 1e-4, `50 µA com o botão fechado (0,5 µV depois de 5 V): os volts não escondem a corrente: ${txt(e)}`);
    e = await mede(["i_ch", "i_f2"], aberta);
    ok(doZeroA(e, 0.47e-3), `junto com um ramo que nunca foi ligado (5 nA): ${txt(e)}`);
    e = await mede(["i_ca"], aberta);
    ok(e.max > 0.9 && e.min < -0.9, `a fuga em CA, 0,3 µA depois de 1 A: no zero, na escala do sinal: ${txt(e)}`);
    e = await mede(["i_fz"], aberta);
    ok(perto(e.min, -1.1) && perto(e.max, 1.1), `zero depois de 8,3 nA (o sinal só teve a fuga): de −1 a 1: ${txt(e)}`);
    e = await mede(["i_inf"], aberta);
    ok(perto(e.min, -1.1) && perto(e.max, 1.1), `zero numa gravação que tem um infinito: ${txt(e)}`);

    // o que varia, e dois valores parados diferentes: a faixa justa, com 5 % de folga, como antes
    const justa = (e, lo, hi) => perto(e.min, lo - 0.05 * (hi - lo), 1e-9) && perto(e.max, hi + 0.05 * (hi - lo), 1e-9);
    e = await mede(["v_ond"]);
    ok(justa(e, 399.999, 400.001), `1 mV de ondulação em 400 V continua com a faixa justa: ${e.min} a ${e.max}`);
    e = await mede(["i_sen"]);
    ok(perto(e.min, -0.44e-3) && perto(e.max, 0.44e-3), `uma senoide de 0,4 mA: ${txt(e)}`);
    e = await mede(["i_ns"]);
    ok(perto(e.min, -110e-9) && perto(e.max, 110e-9), `uma senoide de 100 nA: ${txt(e)}`);
    e = await mede(["i_ac"], aberta);
    ok(perto(e.max, 100e-9 * 1.1, 0.01) && perto(e.min, -100e-9 * 1.1, 0.01), `uma senoide de 100 nA depois de 0,5 mA na partida continua à vista: ${txt(e)}`);
    e = await mede(["i_nd"]);
    ok(justa(e, 99e-9, 101e-9), `1 nA de ondulação em 100 nA: ${txt(e)}`);
    e = await mede(["v_dc", "v_led"]);
    ok(justa(e, 3, 400), `400 V e 3 V no mesmo painel: ${txt(e)}`);
    e = await mede(["i_ch"]);
    ok(justa(e, 8.3e-9 * (1 - 1e-5), 0.47e-3), `a chave fechada e depois aberta, a gravação toda: ${txt(e)}`);

    // a potência de um par em CC (3 V · 0,5 mA = 1,5 mW): o eixo dela, à direita, pela mesma regra
    const w = await pg.evaluate(async () => { const p = window.__p; p.ganhos = {}; mudaX(p, null); p.sinais = ["v_led", "i_led"]; criaGrafico(p);
      if (!p.med.aberto) p.el.querySelector(".b-med").click(); if (!p.med.pot.on) p.el.querySelector('.m-modo[data-k="pot"]').click();
      await new Promise((r) => setTimeout(r, 500)); const s = p.u.scales.p, k = p.u.axes.findIndex((a) => a.scale === "p");
      return s && { min: s.min, max: s.max, marcas: p.u.axes[k]._values }; });
    ok(w && perto(w.min, -0.075e-3) && perto(w.max, 1.575e-3) && w.marcas.some((m) => /mW$/.test(m)), `p = 1,5 mW parada: ${JSON.stringify(w)}`);
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste parou: ${e.message}`); }
  finally { if (b) await b.close(); fs.rmSync(PASTA, { recursive: true, force: true }); }
  process.exit(falhas ? 1 : 0);
})();
