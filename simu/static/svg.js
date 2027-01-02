// Salvar o desenho do circuito em SVG (issue #145). O desenho já é um <svg> na página, mas com as cores e as letras no CSS
// dela e com o que só serve ao mouse (as áreas de clique, a grade, o realce): aqui sai uma cópia que abre fora do MaiSim, em
// programas que não têm esse CSS, com a folha que está à vista inteira, o que o olho mostra e as cores do tema.
"use strict";
(() => {
  const SO_AT = new Set(["x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "width", "height", "d", "points", "transform", "dx", "dy", "rotate", "viewBox",
    "preserveAspectRatio", "href", "textLength", "lengthAdjust", "pathLength"]);
  // [propriedade, o padrão do SVG, herdada do pai?, só nos textos?]
  const PROPS = [["fill", "#000000", 1], ["stroke", "none", 1], ["stroke-width", "1", 1], ["stroke-dasharray", "none", 1], ["stroke-dashoffset", "0", 1], ["stroke-linecap", "butt", 1],
    ["stroke-linejoin", "miter", 1], ["fill-opacity", "1", 1], ["stroke-opacity", "1", 1], ["fill-rule", "nonzero", 1], ["paint-order", "normal", 1], ["opacity", "1", 0],
    ["font-family", "", 1, 1], ["font-size", "", 1, 1], ["font-style", "normal", 1, 1], ["font-weight", "400", 1, 1], ["text-anchor", "start", 1, 1], ["dominant-baseline", "auto", 1, 1]];
  const FORMAS = new Set(["path", "line", "polyline", "polygon", "rect", "circle", "ellipse", "text", "tspan"]);
  const tinta = document.createElement("canvas").getContext("2d", { willReadFrequently: true }), cores = new Map();
  function cor(c) {                                       // qualquer cor do CSS (rgb, color-mix…) → [#rrggbb, opacidade]
    if (c === "none" || /^url\(/.test(c)) return [c, 1];
    if (!cores.has(c)) { tinta.canvas.width = 1; tinta.fillStyle = "#000"; tinta.fillStyle = c; tinta.fillRect(0, 0, 1, 1); const d = tinta.getImageData(0, 0, 1, 1).data;
      cores.set(c, d[3] ? ["#" + [d[0], d[1], d[2]].map((v) => v.toString(16).padStart(2, "0")).join(""), Math.round(d[3] / 255 * 100) / 100] : ["none", 1]); }
    return cores.get(c);
  }
  // a letra do sistema pelo nome: fora do navegador ninguém conhece "system-ui"
  const letra = (f) => f.replace(/"/g, "'").replace(/\bsystem-ui\b/, /Windows/.test(navigator.userAgent) ? "'Segoe UI', system-ui, Roboto, Arial" : "system-ui, 'Segoe UI', Roboto, Arial");
  // a linha de base: o circuito alinha os textos pelo meio da letra (dominant-baseline), que nem todo programa entende; aqui a
  // altura vai para o y (e para o dy de cada pedaço, que tem a sua letra), medida no próprio navegador
  const meio = new WeakMap(), medidas = new Map();
  function meiaLetra(v) {
    if (v["dominant-baseline"] !== "middle") return 0;
    const k = [v["font-style"], v["font-weight"], v["font-family"]].join("|");
    if (!medidas.has(k)) {
      const s = document.createElementNS(NS, "svg"); s.style.cssText = "position:absolute; left:-9999px; top:0; width:10px; height:10px; visibility:hidden"; document.body.appendChild(s);
      const y = ["middle", "auto"].map((b) => { const t = document.createElementNS(NS, "text"); t.textContent = "x"; t.style.cssText = `font-style:${v["font-style"]}; font-weight:${v["font-weight"]}; font-size:100px; font-family:${v["font-family"]}; dominant-baseline:${b}`;
        s.appendChild(t); return t.getBBox().y; });
      s.remove(); medidas.set(k, (y[0] - y[1]) / 100);
    }
    return medidas.get(k) * v["font-size"];
  }
  function linhaDeBase(n) {
    const c2 = (x) => String(Math.round(x * 100) / 100); let ant = null, leva = 0;
    for (const c of [...n.childNodes]) {
      const t = c.nodeType === 1, m = meio.get(t ? c : n) || 0, dy = (t && +c.getAttribute("dy")) || 0;
      if (!c.textContent.replace(/\u200b/g, "")) { leva += dy; c.remove(); continue; }                          // o pedaço vazio que só volta à linha de base
      const d = leva + dy + (ant === null ? 0 : m - ant); leva = 0; if (ant === null) n.setAttribute("y", c2((+n.getAttribute("y") || 0) + m)); ant = m;
      if (Math.abs(d) < 0.005) { if (t) c.removeAttribute("dy"); continue; }
      let q = c; if (!t) { q = document.createElementNS(NS, "tspan"); c.replaceWith(q); q.appendChild(c); } q.setAttribute("dy", c2(d));
    }
    n.removeAttribute("dominant-baseline"); for (const c of n.children) c.removeAttribute("dominant-baseline");
  }
  function copia(e, pai, her) {
    const t = e.localName; if (t === "title" || t === "defs" || e.getAttribute("fill") === "url(#grade)") return;
    const cs = getComputedStyle(e); if (cs.display === "none" || +cs.opacity === 0) return;
    const v = {}; for (const [p] of PROPS) v[p] = cs.getPropertyValue(p);
    for (const p of ["fill", "stroke"]) { const [c, o] = cor(v[p]); v[p] = c; if (o < 1) v[p + "-opacity"] = String(Math.round(o * v[p + "-opacity"] * 100) / 100); }
    for (const p of ["stroke-width", "stroke-dashoffset", "font-size"]) v[p] = String(parseFloat(v[p]) || 0);
    v["stroke-dasharray"] = v["stroke-dasharray"].replace(/px/g, "").replace(/,/g, " "); v["font-family"] = letra(v["font-family"]);
    const forma = FORMAS.has(t), some = forma && (cs.visibility !== "visible" || ((v.fill === "none" || +v["fill-opacity"] === 0) && (v.stroke === "none" || +v["stroke-opacity"] === 0 || +v["stroke-width"] === 0)));
    if (some) return;                                     // as áreas de clique: sem cor nenhuma
    const n = document.createElementNS(NS, t), h = Object.assign({}, her), ehTexto = t === "text" || t === "tspan";
    for (const a of e.attributes) if (SO_AT.has(a.localName)) n.setAttribute(a.localName, a.value);
    if (forma) for (const [p, pad, herda, soTexto] of PROPS) { if (soTexto && !ehTexto) continue; if (v[p] !== (herda && p in h ? h[p] : pad)) n.setAttribute(p, v[p]); if (herda) h[p] = v[p]; }
    else if (v.opacity !== "1") n.setAttribute("opacity", v.opacity);
    for (const f of e.childNodes) if (f.nodeType === 3) { if (ehTexto && f.data) n.appendChild(document.createTextNode(f.data)); } else if (f.nodeType === 1) copia(f, n, h);
    if (ehTexto) { meio.set(n, meiaLetra(v)); if (t === "text") linhaDeBase(n); }
    if (!forma && !n.childNodes.length && t === "g") return;
    pai.appendChild(n);
  }
  // o desenho da folha à vista, sozinho → { svg: o texto, largura, altura } (ou null, com a folha vazia)
  window.desenhoEmSVG = function () {
    const svg = $("svg"); if (!dados || dados.fechado || !dados.folhas[folhaAtual]) return null;
    const realces = [...svg.querySelectorAll(".sel, .realce")].map((e) => [e, e.getAttribute("class")]);   // o escolhido com o mouse não sai marcado
    const out = document.createElementNS(NS, "svg"), caixa = document.createElement("div"); caixa.style.cssText = "position:absolute; left:-99999px; top:0; width:10px; height:10px; overflow:hidden; visibility:hidden";
    try {
      realces.forEach(([e]) => e.classList.remove("sel", "realce"));
      for (const f of svg.children) copia(f, out, {});
      document.body.appendChild(caixa); caixa.appendChild(out); if (!out.childNodes.length) return null;
      const b = out.getBBox(), m = G, x = Math.floor(b.x - m), y = Math.floor(b.y - m), w = Math.ceil(b.width + 2 * m), h = Math.ceil(b.height + 2 * m); if (!(b.width > 0 || b.height > 0)) return null;
      const nome = nomeDoDesenho(), t = document.createElementNS(NS, "title"), r = document.createElementNS(NS, "rect"); t.textContent = nome;
      for (const [k, v] of Object.entries({ x, y, width: w, height: h, fill: cor(getComputedStyle(svg).backgroundColor)[0] })) r.setAttribute(k, v);
      out.prepend(t, r); out.setAttribute("xmlns", NS); out.setAttribute("viewBox", `${x} ${y} ${w} ${h}`); out.setAttribute("width", w); out.setAttribute("height", h);
      return { svg: `<?xml version="1.0" encoding="UTF-8"?>\n${new XMLSerializer().serializeToString(out)}\n`, largura: w, altura: h, nome };
    } finally { realces.forEach(([e, c]) => e.setAttribute("class", c)); caixa.remove(); }
  };
  function nomeDoDesenho() {
    const arq = String(ed.novo || $("sel-modelo").value || "circuito").split("/").pop().replace(/\.ipes$/, ""), f = dados.folhas[folhaAtual];
    return folhaAtual === "0" ? arq : `${arq}_${nomeSub(f.nome)}`;
  }
  $("bt-svg").onclick = () => {
    const d = desenhoEmSVG(); if (!d) return msg(tr("simu.svg_vazio"), "erro");
    const nome = `${d.nome.replace(/[^\p{L}\p{N}._-]+/gu, "_")}.svg`, a = document.createElement("a"), url = URL.createObjectURL(new Blob([d.svg], { type: "image/svg+xml" }));
    a.href = url; a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 2000); msg(tr("simu.svg_salvo", { arq: nome }), "ok");
  };
})();
