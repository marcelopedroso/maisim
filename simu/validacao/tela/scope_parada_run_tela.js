// a escala vertical de um sinal parado, num Run de verdade (24/12/2026: a corrente de um LED, em mA, aparecia como zero): 5 V, um
// botão e 10 kΩ, com a corrente do resistor em três painéis (a janela, a Rolagem e um com gatilho). Com o botão apertado, os
// 0,5 mA vão do zero ao valor; solto, os nA da chave aberta ficam no zero, na escala do sinal, também depois que os mA já saíram
// da janela (quem lembra é a tendência da sessão). O gatilho e a Rolagem seguem a mesma regra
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
    await cmd("CREATE", "AMP.1", 40, 4, "AMP"); await cmd("OUTNODE", "AMP.1", 0, "i_R"); await api("editor/mede", { nome: "AMP.1", tipo: "I", componente: "R.1" });
    await cmd("CREATE", "VOLT.1", 40, 8, "VOLT"); await cmd("OUTNODE", "VOLT.1", 0, "v_R"); await api("editor/mede", { nome: "VOLT.1", tipo: "V", no1: "n", no2: "g" });
    await api("editor/controle", { controle: BASE });
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1400, height: 1000 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    await pg.goto(PAGINA_URL + "/maisim/scope/"); await pg.waitForTimeout(500);
    let j = await api("editor/rodar", { dt: "1e-05", nome: "parada_run", tfim: "0.02", amostras: "2000", bancada: "1", velocidade: "0.5" });
    for (let i = 0; i < 100 && !(j.t > 0); i++) { await espera(100); j = await api("editor/rodada"); }
    const alvo = (j.vivos.find((v) => /BT1/.test(JSON.stringify(v))) || j.vivos[0]).alvo;
    const botao = (valor) => api("editor/vivo", { alvo, valor, rodada: j.inicio });
    await botao(0);
    await pg.waitForFunction(() => typeof A !== "undefined" && A && ehBancada(A) && A.bancada && paineis().some((p) => p.u) && !padraoPendente, null, { timeout: 30000 });
    for (let n = 1; n < 3; n++) { await pg.evaluate((n) => { if (paineis().length <= n) [...document.querySelectorAll("button")].find((x) => x.offsetParent && /^\+ Painel$/.test(x.textContent.trim())).click(); }, n); await pg.waitForFunction((n) => paineis().length > n, n, { timeout: 5000 }); }
    await pg.evaluate(() => { paineis().slice(0, 3).forEach((p, i) => { p.titulo = ["janela", "rolagem", "gatilho"][i]; p.sinais = ["i_R"]; p.banc = i === 1 ? "rolagem" : null; marcaBanc(p); criaGrafico(p); }); guardaLayout(); });
    const cartao = (t, sel) => pg.evaluate(([t, sel]) => { const p = paineis().find((q) => q.titulo === t); [...document.querySelectorAll(".cartao")].find((x) => x._painel === p).querySelector(sel).click(); }, [t, sel]);
    // a faixa do eixo e onde caem o último valor e o zero (0: embaixo; 1: em cima)
    const ve = (t) => pg.evaluate((t) => { const p = paineis().find((q) => q.titulo === t); if (!p.u) return null; const y = p.u.scales.y, d = [...p.u.data[1]].filter((v) => v != null && v === v), h = (v) => (v - y.min) / (y.max - y.min);
      return { min: y.min, max: y.max, v: d[d.length - 1], maior: Math.max(...d.map(Math.abs)), menor: Math.min(...d.map(Math.abs)), linha: h(d[d.length - 1]), zero: h(0) }; }, t);
    const quando = async (t, f, ms = 9000) => { let e = null; for (const fim = Date.now() + ms; Date.now() < fim; await espera(120)) { e = await ve(t); if (e && f(e)) return e; } return Object.assign({ fora: true }, e); };
    const txt = (e) => e.min == null ? "sem gráfico" : `valor ${e.v.toExponential(3)}, eixo de ${e.min.toExponential(2)} a ${e.max.toExponential(2)}, a linha a ${(e.linha * 100).toFixed(1)} % e o zero a ${(e.zero * 100).toFixed(1)} %`;
    const mA = (e) => Math.abs(e.v - 0.5e-3) < 2e-6, cheia = (e) => !e.fora && e.max > 0.5e-3 && e.max < 0.6e-3 && e.min <= 0 && e.min > -0.1e-3;

    // 1. só a chave aberta, desde o começo: os nA encostam no zero, numa escala de 10 µA
    let e = await quando("janela", (q) => q.maior < 1e-6);
    ok(!e.fora && e.v > 0 && e.max > 1e-5 && e.max < 1.1e-5 && e.linha - e.zero < 0.01, `botão solto desde o começo: ${txt(e)}`);
    // 2. o botão apertado: 0,5 mA, do zero ao valor, na janela e (só com ele à vista) na Rolagem
    await botao(1); await espera(300);
    e = await quando("janela", (q) => mA(q) && q.menor > 0.4e-3 && q.linha > 0.9);   // (uma janela só com os mA)
    ok(cheia(e) && mA(e) && e.linha > 0.9 && e.zero < 0.1, `botão apertado: a linha longe do zero: ${txt(e)}`);
    await espera(1500); await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "rolagem"), x = p.u.data[0]; p.rolZoom = [x[x.length - 1] - 0.05, x[x.length - 1] + 1]; atualizaRol(p); });
    e = await quando("rolagem", (q) => q.linha > 0.9);
    ok(cheia(e) && e.linha > 0.9 && e.zero < 0.1, `a Rolagem, num trecho só com os 0,5 mA: ${txt(e)}`);
    await pg.evaluate(() => { const p = paineis().find((q) => q.titulo === "rolagem"); p.rolZoom = null; atualizaRol(p); });
    // 3. o botão solto: os nA ficam no zero, na escala dos mA, mesmo depois que os mA já saíram da janela
    await botao(0);
    e = await quando("janela", (q) => q.maior < 1e-6); await espera(2500); e = await quando("janela", (q) => q.maior < 1e-6);
    ok(cheia(e) && e.v > 0 && e.v < 1e-6 && Math.abs(e.linha - e.zero) < 0.005, `botão solto, já sem os mA na janela: a escala fica e a linha no zero: ${txt(e)}`);
    // a potência (v·i) também lembra da sessão: 2,5 mW com o botão apertado, 25 pW solto
    const pw = await pg.evaluate(() => { const T = tendenciaDe(A), se = { F: A, pot: ["v_R", "i_R"], canal: "p_R", ganho: 1, desloc: 0 }; return { r: faixaAuto([{ se, min: 25e-14, max: 25e-14 }]), tem: !!(T && T.max.v_R && grossa(A, "v_R")) }; });
    ok(pw.tem && pw.r.max > 2.5e-3 && pw.r.max < 2.8e-3, `a potência com o botão solto, na escala do que ela já foi: ${JSON.stringify(pw)}`);
    // mas não com um valor que ela nunca teve: numa chave em PWM, cada coluna tem 400 V e 0,5 A, nunca juntos (seriam 200 W)
    const ch = await pg.evaluate(() => { const T = { t0: [0, 1], t1: [1, 2], min: { v_R: [0, 0], i_R: [0, 0] }, max: { v_R: [400, 400], i_R: [0.5, 0.5] } };
      return faixaAuto([{ se: { F: { ...A, cache: {}, cacheFino: {}, bancada: { tendencia: T } }, pot: ["v_R", "i_R"], canal: "p_R", ganho: 1, desloc: 0 }, min: 0, max: 2.5e-3 }]); });
    ok(ch.max > 2.5e-3 && ch.max < 2.7e-3, `a potência de uma chave em PWM, 2,5 mW variando, na faixa justa: ${JSON.stringify(ch)}`);
    // a tendência que chega depois conta logo: 1 mA e, na coluna seguinte, 3 mA
    const nova = await pg.evaluate(() => { const T = (m) => ({ t0: m.map((_, i) => i), t1: m.map((_, i) => i + 1), min: { i_R: m.map(() => 0) }, max: { i_R: m } }), F = { ...A, cache: {}, cacheFino: {}, bancada: { tendencia: T([1e-3]) } }, se = { F, canal: "i_R", ganho: 1, desloc: 0 };
      const antes = faixaToda(se).max; F.bancada.tendencia = T([1e-3, 3e-3]); return [antes, faixaToda(se).max]; });
    ok(nova[0] === 1e-3 && nova[1] === 3e-3, `a coluna nova da sessão entra na escala: ${JSON.stringify(nova)}`);
    // a Rolagem de uma senoide de 100 nA: a linha do máx e a do mín são paradas, mas o sinal varia
    const env = await pg.evaluate(() => { const u = Array(9).fill(1), se = { F: A, canal: "i_x", ganho: 1, desloc: 0 }; return faixaYRol([u.map((_, i) => i), u.map(() => 1e-7), u.map(() => -1e-7)], 0, 8, null, [se]); });
    ok(env.max > 1e-7 && env.max < 1.2e-7 && env.min < -1e-7 && env.min > -1.2e-7, `a Rolagem de uma senoide de 100 nA continua justa: ${JSON.stringify(env)}`);
    // 4. o painel com gatilho (à espera, ele mostra a tela ao vivo): o mesmo; e a captura da transição
    await cartao("gatilho", ".b-gat"); await pg.click(".menu-gat .g-on"); await pg.click(".menu-gat .menu-fecha"); await espera(1200);
    e = await quando("gatilho", (q) => q.maior < 1e-6);
    ok(cheia(e) && Math.abs(e.linha - e.zero) < 0.005, `o painel com gatilho, à espera, com o botão solto: ${txt(e)}`);
    await botao(1); e = await quando("gatilho", (q) => q.maior > 0.4e-3);
    ok(cheia(e), `e a captura do botão apertado, com a transição: ${txt(e)}`);
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); await api("editor/parar", {}).catch(() => {}); await espera(800); await api("editor/novo", { modo: "descartar" }).catch(() => {}); }
  if (volta) try { reinicia(""); } catch (e) { ok(false, "o simulador de teste não voltou: " + e.message); }
  process.exit(falhas ? 1 : 0);
})();
