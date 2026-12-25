// As páginas de verdade numa bancada de horas (instância de teste, com o simulador publicando no scope dela;
// manual, fora da bateria do ci.sh: leva o tempo que se pedir). A bancada é começada por fora (bancada_longa.py --horas);
// aqui, num Chromium, a página do simulador (com o Scope embutido) e a do Scope ficam abertas o tempo todo, e a cada minuto,
// depois de uma coleta de lixo, anota a memória de cada uma (o heap do JavaScript, os nós do DOM, os ouvintes) e se elas
// continuam ao vivo (o tempo da bancada andando no Scope e no andamento do simulador). Confere no fim: a memória fica parada
// (o que sobra depois da coleta, contra o dos 5 min), as duas continuam ao vivo, e nenhum erro de JavaScript.
//   node bancada_paginas_longa.js [minutos=120] [arquivo.csv]
const { chromium } = require("playwright");
const fs = require("fs");
const { PAGINA_URL, SIMU_URL } = require("./_servidor.js");
const minutos = Number(process.argv[2] || 120), csv = process.argv[3];
const PAG = PAGINA_URL, SIMU = SIMU_URL + "/maisim/simu/";
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const rodada = () => fetch(SIMU + "editor/rodada").then((r) => r.json());
(async () => {
  const b = await chromium.launch();
  try {
    for (let i = 0; i < 120; i++) { const j = await rodada(); if (j.estado === "rodando" && j.bancada) break; await espera(1000); }
    const j0 = await rodada();
    ok(j0.estado === "rodando" && j0.bancada, `a bancada está rodando (${j0.nome}, janela de ${j0.tfim} s)`);
    const ctx = await b.newContext({ viewport: { width: 1500, height: 900 } });
    const erros = []; ctx.on("page", (p) => p.on("pageerror", (e) => erros.push(`${p.url()}: ${e.message}`)));
    const simu = await ctx.newPage(); await simu.goto(PAG + "/maisim/simu/");
    const scope = await ctx.newPage(); await scope.goto(PAG + "/maisim/scope/");
    await espera(5000);
    const paginas = { simu, scope };
    const cdp = {};
    for (const [nome, p] of Object.entries(paginas)) { cdp[nome] = await ctx.newCDPSession(p); await cdp[nome].send("Performance.enable"); await cdp[nome].send("HeapProfiler.enable"); }
    const mede = async (nome) => {
      await cdp[nome].send("HeapProfiler.collectGarbage");
      const m = Object.fromEntries((await cdp[nome].send("Performance.getMetrics")).metrics.map((x) => [x.name, x.value]));
      return { heap: m.JSHeapUsedSize / 1048576, nos: m.Nodes, ouvintes: m.JSEventListeners, docs: m.Documents };
    };
    const vivo = async () => ({
      scope_t: await scope.evaluate(() => (A && A.dados.t && A.dados.t.length ? A.dados.t[A.dados.t.length - 1] : null)),
      scope_n: await scope.evaluate(() => (A && A.dados.t ? A.dados.t.length : 0)),
      simu_txt: await simu.evaluate(() => { const e = document.querySelector("#progresso .sim-t"); return e ? e.textContent : ""; }) });
    const linhas = ["minuto,simu_heap_mb,simu_nos,simu_ouvintes,scope_heap_mb,scope_nos,scope_ouvintes,scope_t,scope_n,simu_andamento"];
    let base = null, ult = null, antes = null;
    const ini = Date.now();
    while ((Date.now() - ini) / 60000 < minutos) {
      await espera(60000);
      const j = await rodada();
      if (j.estado !== "rodando" && j.estado !== "pausada") { console.log(`a bancada acabou antes (${j.estado})`); break; }
      const s = await mede("simu"), c = await mede("scope"), v = await vivo();
      const min = (Date.now() - ini) / 60000;
      if (!base && min >= 5) base = { s, c };
      antes = ult; ult = { s, c, v, min };
      const linha = [min.toFixed(1), s.heap.toFixed(1), s.nos, s.ouvintes, c.heap.toFixed(1), c.nos, c.ouvintes, v.scope_t, v.scope_n, JSON.stringify(v.simu_txt)].join(",");
      linhas.push(linha); console.log(linha);
      if (csv) fs.writeFileSync(csv, linhas.join("\n") + "\n");
    }
    if (base && ult) {
      for (const [nome, k] of [["simulador (com o Scope embutido)", "s"], ["Scope", "c"]]) {
        const a = base[k], z = ult[k];
        ok(z.heap < a.heap * 1.3 + 5, `a memória da página do ${nome} fica parada: ${a.heap.toFixed(1)} MB aos 5 min, ${z.heap.toFixed(1)} MB no fim (depois da coleta)`);
        ok(z.nos < a.nos + 500 && z.ouvintes < a.ouvintes + 200, `os nós do DOM e os ouvintes do ${nome} não crescem: ${a.nos} → ${z.nos} nós, ${a.ouvintes} → ${z.ouvintes} ouvintes`);
      }
    }
    ok(ult && antes && ult.v.scope_t > antes.v.scope_t, `o Scope continua ao vivo no fim: t ${antes && antes.v.scope_t} → ${ult && ult.v.scope_t} s`);
    ok(ult && antes && ult.v.simu_txt && ult.v.simu_txt !== antes.v.simu_txt && /· Run \(|· Continuous \(/.test(ult.v.simu_txt),
       `o andamento do simulador continua: "${antes && antes.v.simu_txt}" → "${ult && ult.v.simu_txt}"`);
    ok(erros.length === 0, `sem erro de JavaScript${erros.length ? ": " + erros.slice(0, 5).join(" | ") : ""}`);
  } catch (e) { ok(false, "exceção: " + e.message); } finally { await b.close(); }
  console.log(falhas ? `\n${falhas} FALHA(S)` : "\nTUDO OK");
  process.exit(falhas ? 1 : 0);
})();
