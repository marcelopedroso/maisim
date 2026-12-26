// o Medir do scope na janela que vai até o fim da rodada (página de teste 7200 → scope 7202, simu 7201): as rodadas até a
// 0.8.1 gravavam a última amostra duas vezes (o Gecko recusava o último passo), e o Medir com 60 Hz, 1 período e
// t₀ = 83,333 ms numa rodada de 100 ms a 1 µs dizia "janela incompleta: 16668 de 16667 amostras" e não media nada.
// Confere: (1) uma gravação como as antigas, com o último instante repetido: o Medir ignora a repetição e mede; (2) uma
// rodada de verdade (100 ms a 1 µs, um seno de 60 Hz) pela API: o Medir mede a janela do fim. Gravações feitas aqui
// (apagadas no fim). Sem fotos.
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs"), path = require("path");
const SM = path.resolve(__dirname, "../../.."), PASTA = path.join(__dirname, "..", "tmp_scope_ultima");
const { PAGINA_URL, PORTA_SIMU } = require("./_servidor.js");
const B = PAGINA_URL, SIMU = `http://127.0.0.1:${PORTA_SIMU}/maisim/simu/`;
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const api = async (rota, corpo) => (await fetch(SIMU + rota, corpo === undefined ? {} :
  { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) })).json();
const cmd = (op, ...args) => api("editor/cmd", { op, args });
(async () => {
  let b, rodada = null;
  try {
    fs.mkdirSync(PASTA, { recursive: true });
    // (1) como as gravações antigas: 0 … 99,999 ms a 1 µs e o último instante de novo, com o mesmo valor
    const velha = path.join(PASTA, "scope_ultima_velha.npz");
    execFileSync(process.env.MAISIM_PYTHON || "python3", ["-c", `import numpy as np, json
t = np.arange(100000) * 1e-6; t = np.append(t, t[-1]); v = 2 + 3 * np.cos(2 * np.pi * 60 * t + np.pi / 6)
meta = {"planta": "gecko-maisim", "rotulo": "ultima_velha", "dt": 1e-6, "Ts": 1e-6, "n_fino": 1, "dt_gecko": 1e-6, "tfim": 0.1, "sinais": [], "acionamentos": []}
np.savez(${JSON.stringify(velha)}, meta=np.array(json.dumps(meta)), t=t, v=v)`]);
    // (2) uma rodada de verdade: um seno de 60 Hz com amplitude 1 (gravado em t: o do passo anterior)
    await api("editor/novo", { modo: "descartar" });
    for (const a of [["U.1", 10, 10, "U"], ["R.1", 20, 10, "R"], ["SIGNAL.1", 10, 30, "SIGNAL"]]) await cmd("CREATE", ...a);
    await cmd("INNODE", "U.1", 0, "a"); await cmd("OUTNODE", "U.1", 0, "gnd"); await cmd("INNODE", "R.1", 0, "a"); await cmd("OUTNODE", "R.1", 0, "gnd");
    await cmd("SETP", "U.1", "uDC", 1.0); await cmd("SETP", "R.1", "R", 1.0);
    for (const [p, v] of [["type", 402], ["amplMAX", 1.0], ["offset", 0.0], ["f", 60.0], ["phase", 0.0]]) await cmd("SETP", "SIGNAL.1", p, v);
    await cmd("OUTNODE", "SIGNAL.1", 0, "v");
    await api("editor/controle", { controle: { ativo: false, Ts: 1e-4, atuacoes: [], parametros: [], acionamentos: [], controladores: [] } });
    let j = await api("editor/rodar", { dt: "1e-06", tfim: "0.1", nome: "scope_ultima_amostra", amostras: "100001" });
    while (["rodando", "pausada", "preparando"].includes(j.estado)) { await new Promise((r) => setTimeout(r, 300)); j = await api("editor/rodada"); }
    ok(j.estado === "fim", `a rodada de 100 ms a 1 µs até o fim (${j.estado} ${j.erro || ""})`);
    if (j.estado === "fim") rodada = path.isAbsolute(j.arquivo) ? j.arquivo : path.join(SM, j.arquivo);
    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1500, height: 900 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    const mede = async (arq) => {
      await pg.goto(`${B}/maisim/scope/?a=${encodeURIComponent(path.isAbsolute(arq) && arq.startsWith(SM) ? path.relative(SM, arq) : arq)}`);
      await pg.waitForFunction(() => typeof paineis === "function" && paineis().some((p) => p.u && p.sinais.includes("v")), null, { timeout: 60000 });
      // o Medir aberto com a janela dada, como o intervaloMed da página (um clique no botão alternaria: o layout salvo
      // pode já trazê-lo aberto). A página pode remontar o painel depois de abrir a gravação (o layout, a conexão com o
      // simu): enquanto a tabela não mostra o sinal, a janela é posta de novo
      const le = () => pg.evaluate(() => { const p = paineis().find((x) => x.u && x.sinais.includes("v"));
        const linhas = p ? [...p.el.querySelectorAll(".med-tab tbody tr")].map((tr) => [...tr.children].map((td) => td.textContent.trim())) : [];
        return { M: p && { f0: p.med.f0, n: p.med.n, t0: p.med.t0, aberto: p.med.aberto }, t: linhas }; });
      let r = { M: null, t: [] };
      for (let i = 0; i < 40; i++) {
        await pg.evaluate(() => { const p = paineis().find((x) => x.u && x.sinais.includes("v"));
          const M = p && p.med, pronta = p && [...p.el.querySelectorAll(".med-tab tbody tr")].some((tr) => tr.children[0] && tr.children[0].textContent.trim() === "v");
          if (!p || (pronta && M.aberto && M.fourier && M.f0 === 60 && M.n === 1 && M.t0 === 83.333)) return;
          p.sinais = ["v"]; criaGrafico(p);
          Object.assign(p.med, { aberto: true, fourier: true, f0: 60, n: 1, t0: 83.333, hs: "1" }); p.espFora.clear(); mudaMed(p); });
        await pg.waitForTimeout(500);
        r = await le();
        if (r.M && r.M.aberto && r.t.some((l) => l[0] === "v")) break;
      }
      await pg.waitForTimeout(1000);                      // e não muda depois
      return le();
    };
    const num = (s) => parseFloat(String(s).replace(",", ".").split("∠")[0]), ang = (s) => parseFloat(String(s).replace(",", ".").split("∠")[1]);
    let r = await mede(velha), t = r.t;
    let v = t.find((l) => l[0] === "v");
    const N = (l) => { const m = String(l[l.length - 1]).match(/\d+/); return m ? +m[0] : NaN; };   // a coluna N: "16667 · 1 µs" (com ≈ se não fecha)
    ok(r.M.f0 === 60 && r.M.n === 1 && r.M.t0 === 83.333, `a janela do Medir: f₀ = ${r.M.f0} Hz, ${r.M.n} período, t₀ = ${r.M.t0} ms`);
    ok(v && !/incompleta|incomplete/.test(v.join(" ")) && N(v) === 16667 && Math.abs(num(v[1]) - 2) < 1e-3 && Math.abs(num(v[2]) - 3) < 1e-3 && Math.abs(ang(v[2]) - 30) < 0.05,
       `gravação antiga (último instante repetido), 60 Hz, 1 período, t₀ = 83,333 ms: ${v && v.join(" | ")} (esperado média 2, h1 3 ∠ 30°, N 16667; antes "janela incompleta: 16668 de 16667")`);
    if (rodada) {
      r = await mede(rodada); t = r.t;
      v = t.find((l) => l[0] === "v");
      ok(v && !/incompleta|incomplete/.test(v.join(" ")) && N(v) === 16667 && Math.abs(num(v[1])) < 1e-3 && Math.abs(num(v[2]) - 1) < 1e-3,
         `rodada de 100 ms a 1 µs, a mesma janela do fim: ${v ? v.join(" | ") : JSON.stringify(t)} (esperado média 0, h1 1, N 16667)`);
    }
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally {
    if (b) await b.close();
    fs.rmSync(PASTA, { recursive: true, force: true });
    if (rodada) fs.rmSync(path.dirname(rodada), { recursive: true, force: true });
    try { await api("editor/novo", { modo: "descartar" }); } catch (e) { }
  }
  process.exit(falhas ? 1 : 0);
})();
