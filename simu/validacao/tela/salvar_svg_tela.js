// salvar em SVG (issue #145): o botão do editor baixa o desenho da folha à vista, e o scope baixa um painel ou
// todos (no menu ⋯ de um painel). O arquivo tem de valer sozinho (XML certo, sem CSS, sem nada de fora) e ser o mesmo
// desenho da tela: aqui ele é posto na página, no lugar do original, e as duas fotos são comparadas ponto a ponto.
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const { PAGINA_URL } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const PASTA = path.join(__dirname, "..", "tmp_salvar_svg"), RAIZ = path.resolve(__dirname, "../../.."), FOTOS = process.env.FOTOS_SVG || "";
fs.mkdirSync(PASTA, { recursive: true });
const NPZ = path.join(PASTA, "scope_svg.npz");
require("child_process").execFileSync(process.env.MAISIM_PYTHON || "python3", ["-c", `import numpy as np, json
t = np.arange(0, 0.01, 1e-6)
meta = {"planta": "gecko-maisim", "rotulo": "svg", "modelo": "x/circuito_svg.ipes", "dt": 1e-6, "Ts": 1e-6, "tfim": 0.01, "sinais": [], "acionamentos": []}
s = np.sin(2 * np.pi * 1000 * t); c = np.cos(2 * np.pi * 1000 * t)
np.savez(${JSON.stringify(NPZ)}, meta=np.array(json.dumps(meta)), t=t, v_o=2 * s, i_L=3 * c, g=(s > 0) * 1.0)`]);
const SCOPE = PAGINA_URL + "/maisim/scope/?a=" + encodeURIComponent(path.relative(RAIZ, NPZ));
// o arquivo sozinho: XML sem erro, sem CSS nem script, sem apontar para fora nem para um id que não está nele
const vale = (pg, svg) => pg.evaluate((s) => { const d = new DOMParser().parseFromString(s, "image/svg+xml"), e = d.documentElement, ids = new Set([...d.querySelectorAll("[id]")].map((x) => x.id)), ruins = [];
  if (d.querySelector("parsererror")) return ["XML com erro: " + d.querySelector("parsererror").textContent.slice(0, 120)];
  for (const x of d.querySelectorAll("*")) { if (["style", "script", "foreignObject", "use"].includes(x.localName)) ruins.push("<" + x.localName + ">");
    for (const a of x.attributes) { if (["class", "style", "id", "dominant-baseline"].includes(a.name) && !(a.name === "id" && x.localName === "clipPath")) ruins.push(a.name); if (/^on/.test(a.name)) ruins.push(a.name);
      if (/var\(|NaN|undefined|Infinity/.test(a.value)) ruins.push(`${a.name}=${a.value.slice(0, 30)}`); const u = /url\(#([^)]+)\)/.exec(a.value); if (u && !ids.has(u[1])) ruins.push("falta #" + u[1]);
      if (a.name === "href" && !/^data:image\/png/.test(a.value)) ruins.push("href"); } }
  if (!e.getAttribute("viewBox") || !(+e.getAttribute("width") > 0)) ruins.push("sem tamanho");
  return [...new Set(ruins)]; }, svg);
// quantos pontos mudam entre duas fotos (em %), com folga para a suavização das bordas; folga: aceita o ponto 1 px acima ou abaixo
// (os textos do circuito: o navegador arredonda a altura da letra em cada tamanho, e o arquivo guarda a linha de base exata)
const difere = (pg, a, b, folga = 0) => pg.evaluate(async ([p, q, fo]) => { const le = async (x) => { const i = new Image(); i.src = "data:image/png;base64," + x; await i.decode(); const c = document.createElement("canvas"); c.width = i.width; c.height = i.height; const g = c.getContext("2d"); g.drawImage(i, 0, 0); return g.getImageData(0, 0, c.width, c.height); };
  const A1 = await le(p), B1 = await le(q); if (A1.width !== B1.width || A1.height !== B1.height) return { tam: `${A1.width}×${A1.height} e ${B1.width}×${B1.height}`, pct: 100 };
  let n = 0, tinta = 0; const f = A1.data; for (let i = 0; i < f.length; i += 4) { if (Math.abs(f[i] - f[0]) + Math.abs(f[i + 1] - f[1]) + Math.abs(f[i + 2] - f[2]) > 60) tinta++; let m = 1e9; for (let v = -fo; v <= fo; v++) { const k = i + v * A1.width * 4; if (k >= 0 && k < f.length) m = Math.min(m, Math.abs(f[i] - B1.data[k]) + Math.abs(f[i + 1] - B1.data[k + 1]) + Math.abs(f[i + 2] - B1.data[k + 2])); } if (m > 150) n++; }
  return { pct: Math.round(1e4 * n / Math.max(1, tinta)) / 100, tinta }; }, [a.toString("base64"), b.toString("base64"), folga]);
const baixado = async (pg, faz) => { const [d] = await Promise.all([pg.waitForEvent("download", { timeout: 15000 }), faz()]); const p = path.join(PASTA, "d_" + process.pid + "_" + Date.now() + ".svg"); await d.saveAs(p); return { nome: d.suggestedFilename(), svg: fs.readFileSync(p, "utf8") }; };
// o SVG posto na página, sozinho, e a foto dele; e a imagem original, no mesmo lugar
const foto = async (pg, html, w, h) => { await pg.evaluate(([x, l, a]) => { const d = document.createElement("div"); d.id = "prova-svg"; d.style.cssText = `position:fixed; left:0; top:0; width:${l}px; height:${a}px; z-index:2147483647; background:#fff; line-height:0`; d.innerHTML = x; document.body.appendChild(d); }, [html, w, h]);
  await pg.mouse.move(w + 40, h + 40);                    // fora da foto: o mouse em cima de uma peça engrossa o traço dela
  await pg.evaluate(() => Promise.all([...document.querySelectorAll("#prova-svg img")].map((i) => i.decode()))); await pg.waitForTimeout(150); const f = await pg.screenshot({ clip: { x: 0, y: 0, width: w, height: h } }); await pg.evaluate(() => document.getElementById("prova-svg").remove()); return f; };
// uma parte só: node salvar_svg_tela.js circuito (ou scope)
const PARTE = process.argv[2] || "";
const semCab = (s) => s.replace(/^<\?xml[^>]*>\s*/, "");
(async () => {
  let b;
  try {
    b = await chromium.launch();
    const ctx = await b.newContext({ viewport: { width: 1500, height: 1000 }, locale: "pt-BR", acceptDownloads: true }), erros = [];
    // ---- o circuito
    if (PARTE !== "scope") {
    const pg = await ctx.newPage(); pg.on("pageerror", (e) => erros.push("simu: " + e.message));
    const api = (rota, corpo) => pg.evaluate(async ([r, c]) => (await fetch("/maisim/simu/" + r, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(c) })).json(), [rota, corpo]);
    await pg.goto(PAGINA_URL + "/maisim/simu/"); await pg.waitForFunction(() => typeof dados !== "undefined" && !!dados, null, { timeout: 30000 });
    for (const [arq, tema] of [["exemplo_buck", "claro"], ["exemplo_555_astavel", "claro"], ["exemplo_inversor_trifasico", "escuro"], ["exemplo_uc3843_boost", "escuro"]]) {
      await api("editor/abrir", { arq: `exemplos/${arq}.ipes`, modo: "descartar" }); await pg.evaluate(([a, t]) => { localStorage.setItem("maisim-simu-modelo", a); localStorage.setItem("maisim-tema", t); }, [`exemplos/${arq}.ipes`, tema]);
      await pg.goto(PAGINA_URL + "/maisim/simu/"); await pg.waitForFunction((a) => typeof dados !== "undefined" && dados && dados.folhas && $("sel-modelo").value.includes(a) && document.querySelectorAll("#svg g.el").length > 3, arq, { timeout: 30000 }); await pg.waitForTimeout(500);
      const d = await baixado(pg, () => pg.click("#bt-svg")), ruins = await vale(pg, d.svg), nE = await pg.evaluate(() => dados.folhas[folhaAtual].elementos.length);
      const t = await pg.evaluate((s) => { const e = new DOMParser().parseFromString(s, "image/svg+xml").documentElement, v = e.getAttribute("viewBox").split(" ").map(Number); return { v, fundo: e.querySelector("rect").getAttribute("fill"), tela: getComputedStyle($("svg")).backgroundColor, textos: [...e.querySelectorAll("text")].map((x) => x.textContent.replace(/\u200b/g, "")) }; }, d.svg);
      ok(d.nome === `${arq}.svg` && !ruins.length, `${arq} (${tema}): baixa ${d.nome} (${Math.round(d.svg.length / 1024)} KB), e o arquivo vale sozinho ${ruins.slice(0, 5).join(", ")}`);
      const nomes = await pg.evaluate(() => [...$("svg").querySelectorAll("text")].filter((x) => x.getBoundingClientRect().width > 0.5 && getComputedStyle(x).display !== "none").map((x) => x.textContent.replace(/\u200b/g, "")).filter((x) => x.trim()));
      const faltam = nomes.filter((x) => !t.textos.includes(x)); ok(nomes.length > 5 && !faltam.length, `${arq}: os ${nomes.length} textos da tela estão no arquivo (${nE} componentes) ${faltam.slice(0, 4).join(" | ")}`);
      // a mesma vista na tela (a grade e as marcas do mouse escondidas) e o arquivo no lugar dela
      const [x, y, w, h] = t.v, k = Math.min(1400 / w, 900 / h, 2), L = Math.floor(w * k), H = Math.floor(h * k);
      const tela = await pg.evaluate(([X, Y, W, Hh]) => { const c = $("svg").cloneNode(true); c.querySelectorAll('[fill="url(#grade)"]').forEach((q) => q.remove()); c.setAttribute("viewBox", `${X} ${Y} ${W} ${Hh}`); return c.outerHTML; }, [x, y, w, h]);
      const arqv = semCab(d.svg).replace(/<svg ([^>]*?)width="[\d.]+" height="[\d.]+"/, `<svg $1width="${L}" height="${H}"`), semTexto = (x) => x.replace(/<text[\s>][\s\S]*?<\/text>/g, "");
      const f1 = await foto(pg, tela, L, H), f2 = await foto(pg, arqv, L, H), r = await difere(pg, f1, f2, 1), r0 = await difere(pg, await foto(pg, semTexto(tela), L, H), await foto(pg, semTexto(arqv), L, H));
      if (FOTOS) { fs.writeFileSync(path.join(FOTOS, arq + "_tela.png"), f1); fs.writeFileSync(path.join(FOTOS, arq + "_svg.png"), f2); fs.writeFileSync(path.join(FOTOS, arq + ".svg"), d.svg); }
      ok(r0.pct < 0.5 && r.pct < 1, `${arq}: o desenho do arquivo é o da tela (sem os textos, ${r0.pct} % dos pontos mudam; com eles, ${r.pct} %${r.tam ? ", tamanhos " + r.tam : ""})`);
    }
    // a folha vazia: o botão diz que não há desenho, e não baixa nada
    await pg.click("#bt-novo"); await pg.click(".modal .m-ok"); await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas && !dados.folhas["0"].elementos.length, null, { timeout: 15000 }); await pg.waitForTimeout(300);
    let baixou = 0; pg.on("download", () => baixou++); await pg.click("#bt-svg"); await pg.waitForTimeout(400);
    ok(!baixou && /vazia/.test(await pg.textContent("#msg")), `folha vazia: nada é baixado, "${await pg.textContent("#msg")}"`);
    await pg.close(); }
    // ---- o scope: curvas com cursores, pulsos, XY, gatilho e Mostrador, no claro e no escuro, em tela comum e densa
    if (PARTE !== "circuito") {
    const CUR = { aberto: true, fourier: true, cur: { on: true, a: 2.25, b: 3.25, yon: true, ya: -1, yb: 1.5 } };
    const ITENS = [{ titulo: "v_o e i_L", sinais: ["v_o", "i_L"], med: CUR }, { titulo: "Pulsos & <g>", sinais: ["g", "v_o"] }, { titulo: "Órbita", sinais: ["v_o", "i_L"], xy: { modo: "livre", x: "v_o", y: "i_L" } },
      { titulo: "Gatilho", sinais: ["v_o", "g"], gat: { on: true, fonte: "v_o", nivel: 0.5, janela: 0.004 } }, { titulo: "Números", sinais: ["v_o", "i_L"], banc: "mostrador" }];
    for (const [tema, dpr] of [["claro", 1], ["escuro", 2]]) {
      const c2 = await b.newContext({ viewport: { width: 1300, height: 1000 }, deviceScaleFactor: dpr, locale: "pt-BR", acceptDownloads: true });
      await c2.addInitScript(([t, L]) => { localStorage.setItem("maisim-tema", t); if (!sessionStorage.getItem("ja")) { sessionStorage.setItem("ja", "1"); localStorage.setItem("maisim-scope-layout-v5:x/circuito_svg.ipes", JSON.stringify({ itens: L })); } }, [tema, ITENS]);
      const sc = await c2.newPage(); sc.on("pageerror", (e) => erros.push("scope: " + e.message));
      await sc.goto(SCOPE); await sc.waitForFunction((n) => typeof A !== "undefined" && A && A.dados && paineis().length === n && paineis().filter((p) => p.u).length >= n - 1, ITENS.length, { timeout: 30000 }); await sc.waitForTimeout(1200);
      const caso = async (rot, png, svg, nome) => { const ruins = await vale(sc, svg), e = await sc.evaluate((s) => { const d = new DOMParser().parseFromString(s, "image/svg+xml").documentElement; return { w: +d.getAttribute("width"), h: +d.getAttribute("height"), n: d.querySelectorAll("path").length, t: d.querySelectorAll("text").length, im: d.querySelectorAll("image").length, titulo: (d.querySelector("title") || {}).textContent }; }, svg);
        ok(!ruins.length && e.t > 2 && !e.im, `${rot}: ${Math.round(svg.length / 1024)} KB, ${e.n} traços e ${e.t} textos, sem imagem dentro ${ruins.slice(0, 4).join(", ")}`);
        const W = Math.floor(e.w), Hh = Math.min(Math.floor(e.h), 980), f1 = await foto(sc, `<img src="${png}" style="width:${e.w}px; height:${e.h}px">`, W, Hh), f2 = await foto(sc, semCab(svg), W, Hh), r = await difere(sc, f1, f2);
        if (FOTOS) { const q = `scope_${nome}_${tema}`; fs.writeFileSync(path.join(FOTOS, q + "_png.png"), f1); fs.writeFileSync(path.join(FOTOS, q + "_svg.png"), f2); fs.writeFileSync(path.join(FOTOS, q + ".svg"), svg); }
        ok(r.pct < 4, `${rot}: o mesmo desenho do PNG (${r.pct} % dos pontos mudam${r.tam ? ", tamanhos " + r.tam : ""})`); return e; };
      for (let k = 0; k < ITENS.length; k++) {
        const png = await sc.evaluate((i) => canvasPainel(paineis()[i]).toDataURL("image/png"), k);
        await sc.evaluate((i) => paineis()[i].el.scrollIntoView({ block: "center" }), k);
        const d = await baixado(sc, async () => { await sc.locator(".cartao").nth(k).locator(".b-opc").click(); await sc.click(".o-svg"); });
        const e = await caso(`${ITENS[k].titulo} (${tema}, ${dpr}x)`, png, d.svg, "p" + k);
        ok(/\.svg$/.test(d.nome) && e.titulo === ITENS[k].titulo, `o arquivo é ${d.nome}, com o título "${e.titulo}"`);
        if (k === 3) ok(await sc.evaluate(() => { const p = paineis()[3]; return !!(p.gatRes && p.gatRes.A && p.gatRes.A.cab); }), "o painel do gatilho tem uma captura desenhada");
      }
      const png = await sc.evaluate(() => canvasTodos(paineisDaFigura()).toDataURL("image/png")), d = await baixado(sc, async () => { await sc.locator(".cartao .b-opc").first().click(); await sc.click(".o-svg-todos"); });
      await caso(`todos os painéis (${tema})`, png, d.svg, "todos"); ok(/^maisim-scope_.*\.svg$/.test(d.nome), `todos: ${d.nome}`);
      // depois de salvar, o canvas e o Path2D do navegador estão como antes, e o PNG continua o mesmo
      const dep = await sc.evaluate(() => ({ nat: /native code/.test(CanvasRenderingContext2D.prototype.stroke.toString()) && /native code/.test(window.Path2D.toString()), png: canvasTodos(paineisDaFigura()).toDataURL("image/png") }));
      ok(dep.nat && dep.png === png, "depois de salvar: o canvas do navegador como antes, e o PNG igual"); await c2.close();
    } }
    ok(!erros.length, `sem erros de JS ${erros.slice(0, 3).join(" ; ")}`);
  } catch (e) { ok(false, "parou: " + e.message.slice(0, 400)); } finally { if (b) await b.close(); }
  console.log(falhas ? `${falhas} falha(s)` : "tudo certo"); process.exit(falhas ? 1 : 0);
})();
