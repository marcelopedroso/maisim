// Os números do eixo Y do Scope (marcasNum, scope.js): cada marca diz o seu valor, e duas marcas nunca dizem o mesmo.
//   node simu/validacao/tela/eixo_numeros_tela.js   (sem navegador: só a função)
const fs = require("fs"), path = require("path");
const t = fs.readFileSync(path.join(__dirname, "../../../scope/static/scope.js"), "utf8"), i = t.indexOf("function marcasNum(");
const marcasNum = i < 0 ? (vs) => vs.map((v) => (v == null ? "" : (Math.abs(v) >= 1000 ? (v / 1000).toFixed(1) + "k" : +v.toFixed(3))))   // o de antes
  : new Function(t.slice(i, t.indexOf("\n}\n", i) + 2) + "; return marcasNum;")();
let falhas = 0; const ok = (c, m) => { console.log((c ? "OK    " : "FALHA ") + m); if (!c) falhas++; };
const eixo = (ini, passo, n = 6) => Array.from({ length: n }, (_, k) => +((ini + k * passo).toPrecision(12)));
const igual = (vs, quer, m) => { const r = marcasNum(vs).map(String); ok(JSON.stringify(r) === JSON.stringify(quer), `${m}: ${r.join("  ")}${JSON.stringify(r) === JSON.stringify(quer) ? "" : "   (esperado: " + quer.join("  ") + ")"}`); };
igual([0, 0.0002, 0.0004, 0.0006], ["0", "200µ", "400µ", "600µ"], "a corrente de um LED, em A");
igual([0, 0.0005, 0.001, 0.0015], ["0", "0.0005", "0.001", "0.0015"], "meio mili");
igual([0, 5e-9, 1e-8], ["0", "5n", "10n"], "a fuga de uma chave aberta");
igual([0, 1, 2, 3], ["0", "1", "2", "3"], "volts, como antes");
igual([-0.5, -0.25, 0, 0.25], ["-0.5", "-0.25", "0", "0.25"], "quartos, como antes");
igual([0, 500, 1000, 1500], ["0", "500", "1.0k", "1.5k"], "milhares, como antes");
igual([1000, 1020, 1040], ["1.00k", "1.02k", "1.04k"], "três marcas perto de 1000");
igual([1000, 1000.5, 1001], ["1000", "1000.5", "1001"], "passo de meio perto de 1000");
igual([0, 5e5, 1e6, 1.5e6], ["0", "500.0k", "1.0M", "1.5M"], "milhões"); igual([-2000, -1000, 0], ["-2.0k", "-1.0k", "0"], "negativos");
igual([null, 311.2, null], ["", "311.2", ""], "uma marca só"); igual([196.55], ["196.55"], "uma marca só, inteira (dizia 196.6, fora do que o painel mostrava)"); igual([12345], ["12.345k"], "e com milhares"); igual([], [], "nenhuma"); igual([0], ["0"], "só o zero");
// qualquer escala: as marcas diferentes, e cada uma volta ao valor
const mult = { "": 1, G: 1e9, M: 1e6, k: 1e3, "µ": 1e-6, n: 1e-9, p: 1e-12 }, ruins = []; let n = 0;
for (let e = -11; e <= 6; e++) for (const m of [1, 2, 2.5, 5]) for (const ini of [0, -3, 1, 40, 997]) {
  const passo = m * 10 ** e, vs = eixo(ini * passo, passo), r = marcasNum(vs).map(String); n++;
  const volta = r.map((x) => { const q = /^(-?[\d.]+(?:e[+-]?\d+)?)([GMkµnp]?)$/.exec(x); return q ? +q[1] * mult[q[2]] : NaN; });
  if (new Set(r).size !== r.length || volta.some((x, k) => !(Math.abs(x - vs[k]) <= passo * 1e-3)) || r.some((x) => x.length > 9)) ruins.push(`${vs[0]} + ${passo}: ${r.join(" ")}`);
}
ok(!ruins.length, `${n} eixos, de 10 pico a 5 mega: marcas diferentes, certas e curtas${ruins.length ? " — ruins " + ruins.length + ": " + ruins.slice(0, 4).join(" | ") : ""}`);
// o espaço do eixo: o número comprido cabe (o canvas cortava o começo do −12.00025, e a marca dizia 12.00025), e o comum fica nos 64 px
const tira = (nome) => { const a = t.indexOf(`function ${nome}(`); return a < 0 ? "" : t.slice(a, t.indexOf("\n}\n", a) + 2); };
const espaco = tira("espacoY") && new Function("uPlot", ["marcasNum", "larguraMarcas", "espacoY", "distanciaX"].map(tira).join("\n") + "; return { espacoY, distanciaX };")({ pxRatio: 2 });
const u = { ctx: { measureText: (x) => ({ width: String(x).length * 7 * 2 }) }, axes: [{ font: ["24px x"], ticks: { size: 10 }, gap: 5 }] };   // 7 px por letra, numa tela de 2×
const larg = (vs) => (espaco ? espaco.espacoY(u, marcasNum(vs), 0, 1) : 64), cabe = (vs) => larg(vs) - 15 >= Math.max(...marcasNum(vs).map((x) => String(x).length)) * 7;
ok(cabe([-12.00025, -12, -11.99975]) && cabe([399.99975, 400, 400.00025]), `os números compridos cabem no eixo (${larg([-12.00025, -12, -11.99975])} px)`);
ok(larg([-10, 0, 10]) === 64 && larg([0, 0.0005, 0.001]) === 64, "e com os comuns ele continua com 64 px");
const dist = (a, b, dim) => (espaco ? espaco.distanciaX(u, 0, a, b, dim) : 50);
ok(dist(0, 100, 600) === 50 && dist(399.999, 400.001, 600) >= 9 * 7, `no XY, os números do eixo horizontal não encostam (${dist(0, 100, 600)} e ${dist(399.999, 400.001, 600)} px)`);
console.log(falhas ? `\n${falhas} FALHA(S)` : "\ntodos OK"); process.exit(falhas ? 1 : 0);
