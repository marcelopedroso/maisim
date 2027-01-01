// a tela de projeto do controle com o tamanho do MaiSim (o + e o − do trilho, zoom do CSS no <html>) em 80, 90, 100, 110, 125 e 140 %,
// na instância de teste: a tela encosta na barra de cima e no trilho; os fios do diagrama encostam nos blocos, com uma malha e com duas;
// o ponto do Bode segue o mouse no ganho e na fase; o balão fica ao lado do cursor. Antes, tudo isso só dava certo em 100 %
const { chromium } = require("playwright");
const { PAGINA_URL, SIMU_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  let b;
  try {
    b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 1000 }, locale: "pt-BR" }), pg = await ctx.newPage(); pg.setDefaultTimeout(12000);
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message));
    const calma = () => pg.waitForFunction(() => projeto.estado.r && !projeto.estado.voando && !projeto.estado.dePe, null, { timeout: 30000 }).then(() => pg.waitForTimeout(250));
    const R = (f, a) => pg.evaluate(f, a);
    const arq = "exemplos/exemplo_buck_compensador.ipes";
    const abre = () => fetch(SIMU_URL + "/maisim/simu/editor/abrir", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ arq, modo: "descartar" }) });
    await pg.goto(PAGINA_URL + "/maisim-nav.js"); await R((a) => { localStorage.setItem("maisim-simu-modelo", a); localStorage.setItem("maisim-simu-projeto-larga", "1"); }, arq);
    // a maior distância entre a ponta de um fio e a peça em que ele encosta, em px da tela: cada trecho reto do fio principal vai do fim de
    // uma peça ao começo da outra, e cada seta de volta termina embaixo do somador
    const fios = () => R(() => { const el = $("pj-ml"), svg = el.querySelector("svg"), M = svg.getScreenCTM(), P = (x, y) => { const p = new DOMPoint(x, y).matrixTransform(M); return [p.x, p.y]; };
      const ret = (n) => el.querySelector(`[data-b="${n}"]`).getBoundingClientRect(), pe = el.classList.contains("em-pe");
      const nomes = ["ref", ...[...el.querySelectorAll(".ml-b, .ml-s")].map((e) => e.dataset.b), "y"], tr_ = svg.querySelector(".fio").getAttribute("d").split("M").filter(Boolean).map((s) => s.split("L").map((p) => P(...p.trim().split(/\s+/).map(Number))));
      let pior = 0; const perto = (a, b) => { pior = Math.max(pior, Math.abs(a - b)); }, e = pe ? 1 : 0;
      for (let k = 1; k < nomes.length; k++) { const t = tr_[k - 1], a = ret(nomes[k - 1]), c = ret(nomes[k]), fim = nomes[k] === "y" ? (pe ? c.bottom : c.right) : (pe ? c.top : c.left), ini = nomes[k - 1] === "ref" ? (pe ? a.top : a.left) : (pe ? a.bottom : a.right); perto(t[0][e], ini); perto(t[1][e], fim); }
      const voltas = tr_.slice(nomes.length - 1); ["s1", "s2"].slice(0, voltas.length).forEach((s, k) => { const c = ret(s), f = voltas[k][voltas[k].length - 1]; perto(f[e], pe ? (c.top + c.bottom) / 2 : (c.left + c.right) / 2); perto(f[1 - e], pe ? c.left : c.bottom); });
      return { pior: +pior.toFixed(1), voltas: voltas.length }; });
    // arrasta a bola de um dos gráficos; o esperado é o valor embaixo do mouse na escala do começo do arraste, com a conta do próprio navegador
    // (getScreenCTM), que não passa pela da tela
    const puxa = async (id, dx, dy) => { const q = await (await pg.$(`#${id} .puxa .bola`)).boundingBox(), x = q.x + q.width / 2, y = q.y + q.height / 2;
      await pg.mouse.move(x, y); await pg.mouse.down(); for (let k = 1; k <= 3; k++) await pg.mouse.move(x + dx * k / 3, y + dy * k / 3); await pg.waitForTimeout(200); await calma();
      const quer = await R(([a, b, eixo]) => { const F = projeto.estado.arrasta.F, p = new DOMPoint(a, b).matrixTransform(F.svg.getScreenCTM().inverse()); return eixo ? F.X.volta(p.x) : F.Y.volta(p.y) + 180; }, [x + dx, y + dy, !!dx]);
      await pg.mouse.up(); await calma(); const m = await R(() => { const m = projeto.estado.r.margens; return m && { fc: m.fc, pm: m.pm }; }); return { quer, deu: m ? (dx ? m.fc : m.pm) : NaN }; };
    for (const z of [1, 0.8, 0.9, 1.1, 1.25, 1.4]) {
      await pg.goto(PAGINA_URL + "/maisim-nav.js"); await R((v) => { if (v === 1) localStorage.removeItem("maisim-escala"); else localStorage.setItem("maisim-escala", String(v)); }, z);
      await abre(); await pg.goto(PAGINA_URL + "/maisim/simu/");
      for (let k = 0; k < 60 && !(await R(() => typeof dados !== "undefined" && dados && dados.editor)); k++) { if (await pg.$(".modal-fundo")) await pg.click(".modal .m-ok"); await pg.waitForTimeout(400); }
      await R(() => mostraDoca("controle")); await pg.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 });
      if (await R(() => $("ctl-projeto").hidden)) await pg.click("#ctl-proj-bt"); await calma();
      const pct = `${Math.round(z * 100)} %`, zReal = await R(() => parseFloat(getComputedStyle(document.documentElement).zoom) || 1);
      const lado = await R(() => { const h = document.querySelector("header").getBoundingClientRect(), c = $("ctl-projeto").getBoundingClientRect(); return [c.left - h.left, c.top - h.bottom, innerHeight - c.bottom].map((v) => +v.toFixed(1)); });
      ok(zReal === z && lado.every((v) => Math.abs(v) <= 1.5), `${pct}: a tela encosta na barra de cima, no lado e embaixo (sobras ${lado.join(", ")} px)`);
      const f1 = await fios(); ok(f1.pior <= 1.5 && f1.voltas === 1, `${pct}, uma malha: os fios encostam nos blocos (o pior a ${f1.pior} px)`);
      const g = await puxa("pj-ganho", 3, 0); ok(g.deu > 2510 && Math.abs(g.deu / g.quer - 1) < 0.02, `${pct}: o ponto do ganho vai para onde o mouse está (${Math.round(g.deu)} Hz, esperado ${Math.round(g.quer)})`);
      const f = await puxa("pj-fase", 0, -3); ok(f.deu > 55.5 && Math.abs(f.deu - f.quer) <= 1, `${pct}: o da fase também (${f.deu.toFixed(1)}°, esperado ${f.quer.toFixed(1)}°)`);
      const q = await (await pg.$("#pj-ganho")).boundingBox(), mx = q.x + q.width * 0.4, my = q.y + q.height * 0.5; await pg.mouse.move(mx, my); await pg.waitForTimeout(150);
      const bal = await R(() => { const e = $("pj-balao"), r = e.getBoundingClientRect(), l = document.querySelector("#pj-ganho .cursor"), c = l && l.getBoundingClientRect(); return { escondido: e.hidden, x: r.left, y: r.top, linha: c ? c.left : NaN }; });
      ok(!bal.escondido && Math.abs(bal.x - mx - 16 * z) <= 3 && Math.abs(bal.y - my + 20 * z) <= 3 && Math.abs(bal.linha - mx) <= 4, `${pct}: o balão e a linha acompanham o cursor (a ${(bal.x - mx).toFixed(0)} e ${(bal.linha - mx).toFixed(1)} px)`);
      await pg.mouse.move(2, 2); await pg.click('#pj-cas [data-v="2"]'); await pg.waitForTimeout(200); await calma();
      const f2 = await fios(); ok(f2.pior <= 1.5 && f2.voltas === 2, `${pct}, duas malhas: os fios encostam nos blocos (o pior a ${f2.pior} px)`);
      await pg.click('#pj-cas [data-v="1"]'); await pg.waitForTimeout(200); await calma();
    }
    await pg.goto(PAGINA_URL + "/maisim-nav.js"); await R(() => localStorage.removeItem("maisim-escala"));
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
  finally { if (b) await b.close(); }
  process.exit(falhas ? 1 : 0);
})();
