// maisim-i18n: o MaiSim em português e inglês (Marcelo, 24/10/2026: "publicar como open source… pt-br e inglês, e dali pra
// frente tudo ser assim"). Um arquivo só, carregado no <head> de todas as páginas (a página inicial pelo Vite; o simu e o
// scope em static/maisim-i18n.js, servido de app/public pelos servidores deles).
//
// Os textos ficam nos dicionários de cada página (textos_*.js), os dois idiomas lado a lado — difícil esquecer um:
//   maisimI18n.add({ "simu.salvo_em": { pt: "salvo em {arq}", en: "saved to {arq}" },
//                    "scope.n_rodadas": { pt: { one: "{n} rodada", other: "{n} rodadas" }, en: { one: "{n} run", other: "{n} runs" } } });
// tr("simu.salvo_em", { arq }) devolve o texto no idioma escolhido. Chaves que terminam em _html: os parâmetros são escapados
// (o texto é HTML). No HTML: data-tr (texto), data-tr-html (HTML), data-tr-title, data-tr-ph (placeholder), data-tr-aria,
// data-tr-msg (o data-msg dos textos de CSS ::after) — o português fica no próprio HTML, e aplica() troca pelo do dicionário.
//
// O idioma, nesta ordem: o cookie maisim-lingua, se foi escolhido (o mesmo em todas as portas do localhost); senão o
// localStorage maisim-lingua desta porta; senão o do navegador (português → pt, o resto → en). Vai sempre no cookie, para os
// servidores responderem no mesmo idioma (eles só leem o maisim-lingua), e no <html lang>; o que veio do navegador leva junto
// a marca maisim-lingua-auto=1 (não foi escolha: a escolha guardada de outra porta vale mais que ele). Trocar (o botão do
// trilho) vale na hora para todas as janelas do MaiSim desta porta (o evento storage, como o tema) e, nas outras portas, ao
// voltar à janela (o cookie).
(function () {
  "use strict";
  if (window.maisimI18n && !window.maisimI18n.reserva) return;
  const reserva = window.maisimI18n || null;      // a reserva da página (a 1ª carga falhou): o que ela já juntou passa para cá
  const antes = (reserva && reserva.dicionario && reserva.dicionario()) || {};
  const LINGUAS = ["pt", "en"];
  const LOCAL = { pt: "pt-BR", en: "en-US" };
  // a 1ª vez (nada escolhido ainda): o idioma do navegador — português (pt-BR, pt-PT…) → pt, qualquer outro → en
  const DETECTA_NAVEGADOR = true;
  const dic = Object.assign({}, antes);
  const ouvintes = (reserva && reserva.ouvintes && reserva.ouvintes().slice()) || [];
  const pseudo = /[?&]lingua=xx\b/.test(location.search);       // testes: todo texto traduzido aparece como ⟦…⟧
  const valida = (l) => (LINGUAS.includes(l) ? l : null);
  // o escolhido: o cookie primeiro (o mesmo em todas as portas do localhost, e muda() grava nele: é a escolha mais nova — uma
  // página aberta direto no simu ou no scope segue as outras janelas), a não ser que ele seja só a detecção do navegador
  // (a marca maisim-lingua-auto: a escolha guardada nesta porta vale mais); senão o localStorage desta porta
  const doCookie = () => { const m = /(?:^|;\s*)maisim-lingua=(pt|en)\b/.exec(document.cookie || ""); return m ? m[1] : null; };
  const cookieAuto = () => /(?:^|;\s*)maisim-lingua-auto=1\b/.test(document.cookie || "");
  const salva = () => { let l = null; try { l = valida(localStorage.getItem("maisim-lingua")); } catch (e) { /* ok */ }
    const c = doCookie(); return c && !cookieAuto() ? c : l; };   // o cookie com a marca é detecção: não conta como escolha
  const doNavegador = () => (DETECTA_NAVEGADOR ? (/^pt\b/i.test(navigator.language || "") ? "pt" : "en") : "pt");
  let atual = salva();
  let auto = !atual;                                   // veio do navegador (nada escolhido): o cookie leva a marca
  if (auto) atual = doNavegador();

  const escH = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  function tr(chave, p) {
    const e = dic[chave];
    let v = e ? (e[atual] != null ? e[atual] : e.pt) : null;
    if (v == null) return chave;
    if (typeof v === "object") v = (p && p.n === 1 ? v.one : v.other) || v.other || "";
    if (p) { const html = /_html$/.test(chave);
      v = v.replace(/\{(\w+)\}/g, (m, k) => (k in p ? (html ? escH(p[k]) : String(p[k])) : m)); }
    return pseudo ? `⟦${v}⟧` : v;
  }
  const tem = (chave) => chave in dic;

  // o HTML estático: o dicionário manda (nos dois sentidos: trocar de volta para o português também). Só o texto do elemento
  // muda: os filhos (o ícone de um botão) ficam — troca o 1º pedaço de texto que tem letras
  const ATRS = [["data-tr-title", "title"], ["data-tr-ph", "placeholder"], ["data-tr-aria", "aria-label"], ["data-tr-msg", "data-msg"]];
  function aplica(raiz) {
    const r = raiz || document;
    r.querySelectorAll("[data-tr]").forEach((el) => { const k = el.getAttribute("data-tr"); if (!tem(k)) return;
      if (!el.children.length) { el.textContent = tr(k); return; }
      const n = [...el.childNodes].find((x) => x.nodeType === 3 && /\S/.test(x.nodeValue));
      if (n) n.nodeValue = n.nodeValue.replace(/\S[\s\S]*\S|\S/, tr(k)); else el.appendChild(document.createTextNode(tr(k))); });
    r.querySelectorAll("[data-tr-html]").forEach((el) => { const k = el.getAttribute("data-tr-html"); if (tem(k)) el.innerHTML = tr(k); });
    for (const [a, alvo] of ATRS) r.querySelectorAll(`[${a}]`).forEach((el) => { const k = el.getAttribute(a); if (tem(k)) el.setAttribute(alvo, tr(k)); });
  }

  function poeMarcas() {
    document.documentElement.lang = LOCAL[atual];
    const fim = "; path=/; SameSite=Lax; max-age=";
    try { document.cookie = `maisim-lingua=${atual}${fim}31536000`;
      document.cookie = auto ? `maisim-lingua-auto=1${fim}31536000` : `maisim-lingua-auto=${fim}0`; } catch (e) { /* ok */ }
  }
  function avisa() {
    poeMarcas(); aplica();
    for (const f of ouvintes) try { f(atual); } catch (e) { console.error(e); }
    window.dispatchEvent(new CustomEvent("maisim-lingua", { detail: atual }));
  }
  function muda(l) {
    l = valida(l); if (!l) return;
    try { localStorage.setItem("maisim-lingua", l); } catch (e) { /* só nesta página */ }
    auto = false;                                      // agora é escolha: o cookie perde a marca
    if (l === atual) { poeMarcas(); return; }
    atual = l; avisa();
  }
  // outra janela do MaiSim trocou (o storage chega também ao scope dentro do simu); ao voltar à aba, o cookie é o desta
  window.addEventListener("storage", (e) => { if (e.key !== "maisim-lingua") return; const v = valida(e.newValue), l = v || doNavegador();
    auto = !v; if (l !== atual) { atual = l; avisa(); } else poeMarcas(); });
  // ao voltar à aba: se o idioma foi escolhido noutra porta (o cookie sem a marca), acompanha e guarda; a detecção de outra
  // porta só vale aqui se aqui também nada foi escolhido. Senão o cookie volta a ser o desta
  document.addEventListener("visibilitychange", () => { if (document.hidden) return; const c = doCookie(), ca = cookieAuto();
    if (c && (!ca || auto)) {
      auto = ca; if (!ca) try { localStorage.setItem("maisim-lingua", c); } catch (e) { /* ok */ }
      if (c !== atual) { atual = c; avisa(); return; }
    }
    poeMarcas(); });

  // datas e números no idioma (no lugar do "pt-BR" fixo)
  const data = (d, o) => new Date(d).toLocaleString(LOCAL[atual], o);
  const hora = (d, o) => new Date(d).toLocaleTimeString(LOCAL[atual], o || { hour: "2-digit", minute: "2-digit" });
  const num = (x, o) => Number(x).toLocaleString(LOCAL[atual], o);

  window.maisimI18n = { add: (d) => Object.assign(dic, d), tr, tem, lingua: () => atual, local: () => LOCAL[atual], LINGUAS,
    muda, aoMudar: (f) => ouvintes.push(f), aplica, data, hora, num, escH, dicionario: () => dic };
  window.tr = tr;
  poeMarcas();
  // em inglês, a página fica escondida até os textos trocarem (sem piscar o português do HTML); no máximo 1,5 s
  let espera = null;
  if (atual !== "pt" && document.readyState === "loading") {
    espera = document.createElement("style"); espera.textContent = "html{visibility:hidden}";
    (document.head || document.documentElement).appendChild(espera);
    setTimeout(() => { if (espera) { espera.remove(); espera = null; } }, 1500);
  }
  // chegando depois da reserva: o que a página montou em português passa ao idioma escolhido, e o trilho mostra o botão
  const pronto = () => { if (atual !== "pt") { if (reserva) avisa(); else aplica(); } if (espera) { espera.remove(); espera = null; }   // em português, o HTML já está
    if (reserva) window.dispatchEvent(new CustomEvent("maisim-i18n-pronto", { detail: atual })); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", pronto);
  else pronto();
})();

// No app do Android (este arquivo é o que todas as páginas do MaiSim carregam): o navegador de dentro dele não sabe salvar o que a
// página monta na hora (um <a download> para blob: ou data:), e as figuras, a imagem do Scope, as visões e o controle em C não
// saíam. O app oferece o MaiSimApp.salva (MainActivity.kt), que grava nos Downloads; aqui o conteúdo vai para ele, em pedaços
(() => {
  const app = window.MaiSimApp; if (!app || !app.salva) return;
  const PEDACO = 3 << 18, blobs = new Map(), cria = URL.createObjectURL, solta = URL.revokeObjectURL, clica = HTMLAnchorElement.prototype.click;   // (múltiplo de 3: o base64 de cada pedaço se fecha)
  URL.createObjectURL = (b) => { const u = cria.call(URL, b); blobs.set(u, b); return u; };
  URL.revokeObjectURL = (u) => { blobs.delete(u); solta.call(URL, u); };
  const base64 = (b) => new Promise((certo, erro) => { const l = new FileReader(); l.onerror = () => erro(l.error); l.onload = () => certo(l.result.slice(l.result.indexOf(",") + 1)); l.readAsDataURL(b); });
  async function salva(nome, b) {
    const id = `${Date.now()}-${Math.random()}`;
    try {
      let i = 0;
      do { const p = b.slice(i, i + PEDACO); i += PEDACO; if (!app.salva(id, nome, p.size ? await base64(p) : "", i >= b.size)) return; } while (i < b.size);
    } catch (e) { app.salva(id, nome, null, true); }
  }
  const deData = (u) => { const m = /^data:([^;,]*)[^,]*;base64,(.*)$/s.exec(u); return m && new Blob([Uint8Array.from(atob(m[2]), (c) => c.charCodeAt(0))], { type: m[1] }); };
  const pega = (a) => { const b = a.download && /^(blob|data):/.test(a.href) && (blobs.get(a.href) || deData(a.href)); if (b) salva(a.download, b); return !!b; };
  HTMLAnchorElement.prototype.click = function () { if (!pega(this)) clica.call(this); };
  document.addEventListener("click", (ev) => { const a = ev.target.closest && ev.target.closest("a[download]"); if (a && pega(a)) ev.preventDefault(); });
})();
