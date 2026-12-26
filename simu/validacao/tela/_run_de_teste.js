// a página do Scope com um Run de mentira (_run_de_teste.py: um servidor do scope só do teste, em portas livres), com os painéis
// pedidos. Uso: const run = require("./_run_de_teste.js")(() => navegador, ok); const s = await run([{…gatilho}], "online" | "comfim")
const { spawn } = require("child_process");
const readline = require("readline");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
module.exports = (nav, ok) => async function run(paineis_, ...args) {                   // um Run e a página dele, com estes painéis
  const py = spawn(process.env.MAISIM_PYTHON || "python3", [__dirname + "/_run_de_teste.py", ...args.map(String)], { stdio: ["pipe", "pipe", "inherit"] });
  const veio = [], quer = []; readline.createInterface({ input: py.stdout }).on("line", (l) => { const j = JSON.parse(l); if (quer.length) quer.shift()(j); else veio.push(j); });
  const le = () => (veio.length ? Promise.resolve(veio.shift()) : new Promise((r) => quer.push(r)));
  const { porta } = await le(), erros = [], pg = await (await nav().newContext({ viewport: { width: 1300, height: 900 } })).newPage(); pg.on("pageerror", (e) => erros.push(e.message));
  const pronta = () => pg.waitForFunction(() => typeof A !== "undefined" && A && A.dados.t && A.dados.t.length && !padraoPendente && paineis().some((p) => p.u), null, { timeout: 30000 });
  await pg.goto(`http://localhost:${porta}/maisim/scope/`); await pronta();
  await pg.evaluate((L) => { localStorage.setItem(chaveLayout(), JSON.stringify({ colunas: 2, itens: L.map((g) => ({ titulo: "Novo painel", sinais: ["v", "w"], gat: Object.assign({ on: true, fonte: "v", borda: "mudanca", janela: 0.01, pre: 0.1, nivel: 2.5, hist: 0.1, modo: "normal" }, g) })) })); montaTudo(); }, paineis_);
  await espera(1500);
  const s = {
    pg, erros, manda: (c) => { const r = le(); py.stdin.write(JSON.stringify(c) + "\n"); return r; },
    clica: (i, sel) => pg.evaluate(([i_, q]) => paineis()[i_].el.querySelector(q).click(), [i, sel]),
    liga: async (i, v) => { await s.clica(i, ".b-gat"); await pg.setChecked(".menu-gat .g-on", v); await pg.click(".menu-gat .menu-fecha"); },
    pausa: () => pg.evaluate(() => $("ck-pausar").click()),
    vista: (i) => pg.evaluate((i_) => { const p = paineis()[i_], c = p.gatRes && p.gatRes.A && p.gatRes.A.cab, e = p.el.querySelector(".g-estado"); return { t: c && c.t.length ? c.t[c.t.length - 1] : null, n: c ? c.t.length : 0, estado: e ? e.textContent.split(" · ")[1] : "", alerta: !!e && e.classList.contains("alerta") }; }, i),
    ate: async (i, f, ms = 6000) => { const t0 = Date.now(); let v; do { v = await s.vista(i); if (f(v)) return v; await espera(80); } while (Date.now() - t0 < ms); return v; },
    recarrega: async () => { await pg.reload(); await pronta(); },
    fecha: async () => { await pg.context().close(); const fim = new Promise((r) => py.on("exit", r)); py.stdin.write('{"sai":1}\n'); setTimeout(() => py.kill(), 9000).unref(); await fim; ok(!erros.length, `sem erros de JS ${args.join(" ")} ${erros.join(" ; ")}`); },
  };
  return s;
};
