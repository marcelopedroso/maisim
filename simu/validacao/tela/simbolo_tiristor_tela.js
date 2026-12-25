// o símbolo do tiristor no desenho (Marcelo, 17/12: "esse ali tá tipo IGBT"; instância de teste 7201): o THYR é o diodo
// (o triângulo e a barra, do mesmo jeito que o D) com a porta saindo do catodo, e não o desenho do IGBT; em pé e girado
const { chromium } = require("playwright");
const { SIMU_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  const S = SIMU_URL + "/maisim/simu/", post = (r, c) => fetch(S + r, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(c) }).then((x) => x.json());
  await post("editor/novo", { modo: "descartar" });
  for (const a of [["THYR.1", 10, 10, "THYR"], ["D.1", 16, 10, "D"], ["IGBT.1", 22, 10, "IGBT"], ["THYR.2", 30, 10, "THYR"]]) await post("editor/cmd", { op: "CREATE", args: a });
  await post("editor/cmd", { op: "ROTATE", args: ["THYR.2"] });
  const r = await post("editor/salvar", { nome: "simbolo_tiristor_tela", pasta: "circuitos", sobrescrever: true });
  if (!r.salvo) { console.log("FALHA não deu para salvar o circuito do teste", JSON.stringify(r).slice(0, 200)); process.exit(1); }
  const b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1300, height: 800 } })).newPage();
  const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
  await pg.goto(`${S}?modelo=${encodeURIComponent(r.arq)}`);
  await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && dados.folhas["0"].elementos.length === 4, null, { timeout: 30000 });
  await pg.waitForTimeout(500);
  // o desenho de cada peça: as linhas e os polígonos do corpo (o grupo .el dela)
  const forma = (nome) => pg.evaluate((nome) => {
    const i = dados.folhas["0"].elementos.findIndex((e) => e.nome === nome), g = document.querySelector(`#svg .el[data-i="${i}"]`);
    if (!g) return null;
    const pol = [...g.querySelectorAll("polygon")].map((p) => p.getAttribute("points").trim().split(/\s+/).length);
    return { linhas: g.querySelectorAll("line").length, poligonos: pol, grossa: [...g.querySelectorAll("line")].filter((l) => l.getAttribute("stroke-width") === "2.2").length };
  }, nome);
  const [t1, d1, ig, t2] = [await forma("THYR.1"), await forma("D.1"), await forma("IGBT.1"), await forma("THYR.2")];
  const diodo = (f) => f && f.poligonos.length >= 1 && f.poligonos[0] === 3 && f.grossa === 1;
  ok(diodo(d1) && diodo(t1) && t1.linhas === d1.linhas + 1,
     `o tiristor é o diodo (triângulo e barra) com uma linha a mais, a porta: THYR ${JSON.stringify(t1)}, D ${JSON.stringify(d1)}`);
  ok(ig && JSON.stringify(t1) !== JSON.stringify(ig), `e não o desenho do IGBT: THYR ${JSON.stringify(t1)}, IGBT ${JSON.stringify(ig)}`);
  ok(diodo(t2) && t2.linhas === t1.linhas, `girado, o mesmo símbolo: ${JSON.stringify(t2)}`);
  ok(!erros.length, `sem erros de JS ${erros.join(" | ")}`);
  await pg.screenshot({ path: "simbolo_tiristor.png" });
  await b.close();
  await post("editor/fechar", { modo: "descartar" }).catch(() => {});
  await post("editor/apagar_arquivo", { arq: r.arq, de_vez: true }).catch(() => {});
  console.log(falhas ? `FALHA: ${falhas} falha(s)` : "OK: 0 falha(s)");
  process.exit(falhas ? 1 : 0);
})().catch((e) => { console.log("FALHA", e.message); process.exit(1); });
