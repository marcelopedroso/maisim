// Salvar em SVG o que o scope desenha (issue #145): em vez de um segundo desenho, que ficaria diferente da tela, o
// gravaSVG liga um gravador nos desenhos do canvas enquanto os painéis se desenham de novo, e cada traço, texto e recorte
// vira o elemento de SVG igual. Serve para o uPlot, os cursores, o gatilho, o painel XY e o Mostrador, porque todos desenham no canvas.
//   gravaSVG(() => { redesenha; return canvas; }) → o texto do SVG desse canvas (o que foi desenhado nele, e os canvas postos nele)
// Tudo acontece numa chamada só, sem esperar nada: ao voltar, o canvas do navegador está como antes.
"use strict";
const gravaSVG = (() => {
  const P = CanvasRenderingContext2D.prototype, NativoPath = window.Path2D;
  const CAMINHO = ["moveTo", "lineTo", "closePath", "bezierCurveTo", "quadraticCurveTo", "arc", "arcTo", "ellipse", "rect", "roundRect"];
  const num = (v) => String(Math.round(v * 100) / 100), esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]))
    .replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "");       // os de controle não podem num XML
  let fichas = null, nClip = 0;                          // por canvas, o que já foi desenhado; os recortes numerados

  // um caminho: a lista de comandos, com os pontos já na posição do canvas (m: a transformação de quando o ponto entrou)
  const IGUAL = { a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 };
  const pt = (m, x, y) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f], escala = (m) => Math.sqrt(Math.abs(m.a * m.d - m.b * m.c));
  function arco(d, m, cx, cy, rx, ry, rot, a0, a1, anti) {
    const V = 2 * Math.PI; let da = a1 - a0;
    if (!anti) da = da >= V ? V : ((da % V) + V) % V; else da = -da >= V ? -V : -(((-da % V) + V) % V);
    const em = (a) => pt(m, cx + rx * Math.cos(a) * Math.cos(rot) - ry * Math.sin(a) * Math.sin(rot), cy + rx * Math.cos(a) * Math.sin(rot) + ry * Math.sin(a) * Math.cos(rot));
    d.push([d.length && d[d.length - 1][0] !== "Z" ? "L" : "M", em(a0)]);
    const n = Math.max(1, Math.ceil(Math.abs(da) / (V / 4) - 1e-9)), p = da / n, k = 4 / 3 * Math.tan(p / 4);   // quartos de volta em curvas de Bézier
    for (let i = 0, a = a0; da && i < n; i++, a += p) { const b = a + p, q = (t, s) => { const x = Math.cos(t) - s * Math.sin(t), y = Math.sin(t) + s * Math.cos(t);
      return pt(m, cx + rx * x * Math.cos(rot) - ry * y * Math.sin(rot), cy + rx * x * Math.sin(rot) + ry * y * Math.cos(rot)); };
      d.push(["C", q(a, k), q(b, -k), em(b)]); }
  }
  const volta = (m, [x, y]) => { const D = m.a * m.d - m.b * m.c; x -= m.e; y -= m.f; return [(m.d * x - m.c * y) / D, (m.a * y - m.b * x) / D]; };
  function poe(d, met, a, m) {
    const ult = () => { for (let i = d.length - 1; i >= 0; i--) if (d[i].length > 1) return d[i][d[i].length - 1]; return null; };
    if (a.some((v) => typeof v === "number" && !isFinite(v))) return;                                            // o canvas também ignora
    if (met === "moveTo") d.push(["M", pt(m, a[0], a[1])]);
    else if (met === "lineTo") d.push([d.length ? "L" : "M", pt(m, a[0], a[1])]);
    else if (met === "closePath") { if (d.length) d.push(["Z"]); }
    else if (met === "bezierCurveTo") d.push(["C", pt(m, a[0], a[1]), pt(m, a[2], a[3]), pt(m, a[4], a[5])]);
    else if (met === "quadraticCurveTo") d.push(["Q", pt(m, a[0], a[1]), pt(m, a[2], a[3])]);
    else if (met === "rect") { const [x, y, w, h] = a; d.push(["M", pt(m, x, y)], ["L", pt(m, x + w, y)], ["L", pt(m, x + w, y + h)], ["L", pt(m, x, y + h)], ["Z"]); }
    else if (met === "roundRect") { const [x, y, w, h] = a, r = Math.min(+(Array.isArray(a[4]) ? a[4][0] : a[4]) || 0, w / 2, h / 2), Q = Math.PI / 2;
      const n = []; arco(n, m, x + w - r, y + r, r, r, 0, -Q, 0); arco(n, m, x + w - r, y + h - r, r, r, 0, 0, Q); arco(n, m, x + r, y + h - r, r, r, 0, Q, 2 * Q); arco(n, m, x + r, y + r, r, r, 0, 2 * Q, 3 * Q); d.push(...n, ["Z"]); }
    else if (met === "arc") arco(d, m, a[0], a[1], a[2], a[2], 0, a[3], a[4], a[5]);
    else if (met === "ellipse") arco(d, m, a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
    else if (met === "arcTo") { const u = ult(); if (!u) return void d.push(["M", pt(m, a[0], a[1])]);
      const [x0, y0] = volta(m, u), [x1, y1, x2, y2, r] = a, v = [x0 - x1, y0 - y1], w = [x2 - x1, y2 - y1], lv = Math.hypot(...v), lw = Math.hypot(...w);
      const cos = (v[0] * w[0] + v[1] * w[1]) / (lv * lw); if (!r || !lv || !lw || Math.abs(Math.abs(cos) - 1) < 1e-9) return void d.push(["L", pt(m, x1, y1)]);
      const ang = Math.acos(cos), t = r / Math.tan(ang / 2), k = 4 / 3 * Math.tan((Math.PI - ang) / 4) * r, e = (q, l, s) => [x1 + q[0] / l * s, y1 + q[1] / l * s];
      d.push(["L", pt(m, ...e(v, lv, t))], ["C", pt(m, ...e(v, lv, t - k)), pt(m, ...e(w, lw, t - k)), pt(m, ...e(w, lw, t))]); }
  }
  const texto = (d) => d.map(([c, ...ps]) => c + ps.map((p) => `${num(p[0])} ${num(p[1])}`).join(" ")).join("");
  class Path2DGravado extends NativoPath {                // o uPlot guarda cada curva num Path2D: este lembra os comandos
    constructor(o) { super(o); this.cmds = o instanceof Path2DGravado ? o.cmds.slice() : []; }
    addPath(p, m) { super.addPath(p, m); for (const [c, ...ps] of p.cmds || []) this.cmds.push([c, ...ps.map((q) => (m ? pt(m, ...q) : q))]); }
  }
  for (const met of CAMINHO) if (NativoPath.prototype[met]) Path2DGravado.prototype[met] = function (...a) { poe(this.cmds, met, a, IGUAL); return NativoPath.prototype[met].apply(this, a); };

  const ficha = (ctx) => { let f = fichas.get(ctx.canvas); if (!f) fichas.set(ctx.canvas, f = { itens: [], defs: [], d: [], clip: "", pilha: [] }); return f; };
  const mat = (m) => (m.a === 1 && m.d === 1 && !m.b && !m.c && !m.e && !m.f ? "" : ` transform="matrix(${[m.a, m.b, m.c, m.d].map((v) => +v.toFixed(5)).join(" ")} ${num(m.e)} ${num(m.f)})"`);
  function cor(c, at) {                                   // o canvas devolve #rrggbb ou rgba(r, g, b, a)
    const q = /^rgba\((\d+), (\d+), (\d+), ([\d.]+)\)$/.exec(c); if (typeof c !== "string") return ` ${at}="#888888"`;
    return q ? ` ${at}="#${[1, 2, 3].map((i) => (+q[i]).toString(16).padStart(2, "0")).join("")}"${+q[4] < 1 ? ` ${at}-opacity="${q[4]}"` : ""}` : ` ${at}="${esc(c)}"`;
  }
  const comum = (ctx, f) => (ctx.globalAlpha < 1 ? ` opacity="${+ctx.globalAlpha.toFixed(3)}"` : "") + (f.clip ? ` clip-path="url(#${f.clip})"` : "");
  function grava(ctx, met, a) {
    const f = ficha(ctx), m = ctx.getTransform(), dado = a[0] instanceof NativoPath ? a[0] : null;
    if (CAMINHO.includes(met)) return poe(f.d, met, a, m);
    if (met === "beginPath") { f.d = []; return; }
    if (met === "save") { f.pilha.push(f.clip); return; }
    if (met === "restore") { if (f.pilha.length) f.clip = f.pilha.pop(); return; }
    if (met === "clearRect") { const [x, y] = pt(m, a[0], a[1]), [x1, y1] = pt(m, a[0] + a[2], a[1] + a[3]); if (x <= 0 && y <= 0 && x1 >= ctx.canvas.width && y1 >= ctx.canvas.height) { f.itens = []; f.defs = []; } return; }
    const d = dado ? texto(dado.cmds || []) : texto(f.d), tr = dado ? mat(m) : "";
    if (met === "clip") { const id = `c${++nClip}`, r = (dado ? a[1] : a[0]) === "evenodd" ? ' clip-rule="evenodd"' : "";
      f.defs.push(`<clipPath id="${id}"${f.clip ? ` clip-path="url(#${f.clip})"` : ""}><path d="${d}"${tr}${r}/></clipPath>`); f.clip = id; return; }
    if (met === "stroke" || met === "fill") { if (!d) return;
      if (met === "fill") { f.itens.push(`<path d="${d}"${tr}${cor(ctx.fillStyle, "fill")}${(dado ? a[1] : a[0]) === "evenodd" ? ' fill-rule="evenodd"' : ""}${comum(ctx, f)}/>`); return; }
      const e = dado ? 1 : escala(m), tra = ctx.getLineDash();
      f.itens.push(`<path d="${d}"${tr} fill="none"${cor(ctx.strokeStyle, "stroke")} stroke-width="${num(ctx.lineWidth * e)}"${tra.length ? ` stroke-dasharray="${tra.map((v) => num(v * e)).join(" ")}"${ctx.lineDashOffset ? ` stroke-dashoffset="${num(ctx.lineDashOffset * e)}"` : ""}` : ""}`
        + `${ctx.lineCap !== "butt" ? ` stroke-linecap="${ctx.lineCap}"` : ""}${ctx.lineJoin !== "miter" ? ` stroke-linejoin="${ctx.lineJoin}"` : ""}${comum(ctx, f)}/>`); return; }
    if (met === "fillRect" || met === "strokeRect") { const [x, y, w, h] = a;
      f.itens.push(`<rect x="${num(Math.min(x, x + w))}" y="${num(Math.min(y, y + h))}" width="${num(Math.abs(w))}" height="${num(Math.abs(h))}"${mat(m)}${met === "fillRect" ? cor(ctx.fillStyle, "fill") : ` fill="none"${cor(ctx.strokeStyle, "stroke")} stroke-width="${num(ctx.lineWidth)}"`}${comum(ctx, f)}/>`); return; }
    if (met === "fillText" || met === "strokeText") { const s = String(a[0]); if (!s.trim()) return;
      // a linha de base: a do SVG é a do pé da letra; a do canvas (meio, topo…) entra na conta, porque nem todo programa entende o dominant-baseline
      const b0 = ctx.textBaseline, h = ctx.measureText(s).fontBoundingBoxAscent; ctx.textBaseline = "alphabetic"; const dy = ctx.measureText(s).fontBoundingBoxAscent - h; ctx.textBaseline = b0;
      const q = /^(italic |oblique )?(?:small-caps )?(?:(bold|\d{3}) )?([\d.]+)px (.+)$/.exec(ctx.font) || [], anc = { center: "middle", right: "end", end: "end" }[ctx.textAlign];
      const fam = (q[4] || "sans-serif").replace(/\bsystem-ui\b/, /Windows/.test(navigator.userAgent) ? "'Segoe UI', system-ui, Roboto, Arial" : "system-ui, 'Segoe UI', Roboto, Arial");   // fora do navegador ninguém conhece "system-ui"
      f.itens.push(`<text x="${num(a[1])}" y="${num(a[2] + (dy || 0))}"${mat(m)} font-family="${esc(fam.replace(/"/g, "'"))}" font-size="${num(+q[3] || 10)}"${q[1] ? ` font-style="${q[1].trim()}"` : ""}${q[2] && q[2] !== "400" ? ` font-weight="${q[2]}"` : ""}`
        + `${anc ? ` text-anchor="${anc}"` : ""}${met === "fillText" ? cor(ctx.fillStyle, "fill") : ` fill="none"${cor(ctx.strokeStyle, "stroke")}`}${comum(ctx, f)} xml:space="preserve">${esc(s)}</text>`); return; }
    if (met === "drawImage") { const [img, ...r] = a, c = fichas.get(img), w = img.width, h = img.height; let [x, y, lw, lh] = r.length >= 8 ? r.slice(4) : r; lw = lw ?? w; lh = lh ?? h;
      if (c && r.length < 8) { f.defs.push(...c.defs); f.itens.push(`<g${mat(m)}${comum(ctx, f)}><g transform="translate(${num(x)} ${num(y)})${lw !== w || lh !== h ? ` scale(${+(lw / w).toFixed(5)} ${+(lh / h).toFixed(5)})` : ""}">${c.itens.join("")}</g></g>`); return; }
      const t = document.createElement("canvas"); t.width = Math.max(1, Math.round(lw)); t.height = Math.max(1, Math.round(lh)); NATIVO.drawImage.call(t.getContext("2d"), img, ...(r.length >= 8 ? r.slice(0, 4) : [0, 0, w, h]), 0, 0, t.width, t.height);
      f.itens.push(`<image x="${num(x)}" y="${num(y)}" width="${num(lw)}" height="${num(lh)}"${mat(m)}${comum(ctx, f)} href="${t.toDataURL("image/png")}"/>`); }
  }
  const METODOS = [...CAMINHO, "beginPath", "save", "restore", "clearRect", "clip", "stroke", "fill", "fillRect", "strokeRect", "fillText", "strokeText", "drawImage"].filter((k) => P[k]), NATIVO = {};
  return (desenha, titulo = "") => {
    fichas = new Map(); nClip = 0; let c, f;
    for (const k of METODOS) { const n = NATIVO[k] = P[k]; P[k] = function (...a) { grava(this, k, a); return n.apply(this, a); }; }
    window.Path2D = Path2DGravado;
    try { c = desenha(); f = c && fichas.get(c); } finally { for (const k of METODOS) P[k] = NATIVO[k]; window.Path2D = NativoPath; fichas = null; }
    if (!f) return "";
    const r = devicePixelRatio || 1;
    return `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="${num(c.width / r)}" height="${num(c.height / r)}" viewBox="0 0 ${c.width} ${c.height}">\n${titulo ? `<title>${esc(titulo)}</title>\n` : ""}`
      + `${f.defs.length ? `<defs>${f.defs.join("")}</defs>\n` : ""}${f.itens.join("\n")}\n</svg>\n`;
  };
})();
