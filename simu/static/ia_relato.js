// MaiSim — relatar uma resposta da IA (imprópria, ofensiva ou perigosa) a quem mantém o MaiSim, na conversa do simu e no modo
// script; a Microsoft Store exige este caminho (Store Policies, 11.16). Nada sai daqui: a pessoa vê o texto inteiro, muda o que
// quiser e o manda pelo e-mail dela. Usa tr() (textos_relato.js) e os estilos .modal, .cc-mem e .cc-relat* de cada página.
const RELATO_PARA = "suporte@maisim.io";
const RELATO_MAX = 1900;                                 // o Windows corta um mailto: de mais de uns 2 mil caracteres
async function copiaTexto(txt) {
  try { await navigator.clipboard.writeText(txt); return true; } catch (e) { /* sem a área de transferência: o jeito antigo */ }
  const t = document.createElement("textarea"); t.value = txt; t.style.cssText = "position:fixed;left:-9999px"; document.body.appendChild(t); t.select();
  let ok = false; try { ok = document.execCommand("copy"); } catch (e) { /* ok */ } t.remove(); return ok;
}
async function iaRelata({ ia, modelo, resposta }) {
  let versao = ""; try { versao = (await (await fetch("/maisim/simu/atualizacao", { cache: "no-store" })).json()).versao || ""; } catch (e) { /* sem a versão */ }
  // no app do Android (a WebView) um mailto: vira uma página de erro no lugar do MaiSim: lá, só o copiar
  const semEmail = /; wv\)/.test(navigator.userAgent), volta = document.activeElement;
  const fundo = document.createElement("div"); fundo.className = "modal-fundo";
  fundo.style.left = getComputedStyle(document.body).paddingLeft;   // ao lado do trilho do MaiSim: numa tela de celular, ele cobria a janela
  fundo.innerHTML = `<div class="modal cc-mem cc-relato" role="dialog" aria-modal="true"><h3></h3><p class="cc-dica-t"></p><textarea class="cc-mem-txt" spellcheck="false"></textarea>
    <p class="cc-dica-t cc-relato-msg" role="status"></p>
    <div class="modal-botoes"><button type="button" class="m-fechar"></button><button type="button" class="m-copiar${semEmail ? " primario" : ""}"></button>${semEmail ? "" : '<button type="button" class="m-email primario"></button>'}</div></div>`;
  const q = (s) => fundo.querySelector(s), ta = q("textarea"), msg = q(".cc-relato-msg");
  q("h3").textContent = tr("cc.relato_titulo"); q(".cc-relato").setAttribute("aria-label", tr("cc.relato_titulo"));
  q(".cc-dica-t").textContent = tr("cc.relato_dica", { email: RELATO_PARA }); ta.setAttribute("aria-label", tr("cc.relato_texto"));
  q(".m-fechar").textContent = tr("cc.relato_fechar"); q(".m-copiar").textContent = tr("cc.relato_copiar");
  if (!semEmail) q(".m-email").textContent = tr("cc.relato_email");
  document.body.appendChild(fundo);
  ta.value = tr("cc.relato_corpo", { ia: [ia, modelo].filter(Boolean).join(" · "), versao, resposta: resposta || "" });
  const ini = ta.value.indexOf("\n") + 1; ta.focus(); ta.setSelectionRange(ini, ini); ta.scrollTop = 0;   // o cursor em "o que há de errado"
  const fecha = () => { removeEventListener("keydown", tecla, true); fundo.remove(); if (volta && volta.isConnected) volta.focus(); };
  const tecla = (ev) => { if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); fecha(); } else ev.stopPropagation(); };
  addEventListener("keydown", tecla, true);
  q(".m-fechar").onclick = fecha;
  q(".m-copiar").onclick = async () => { msg.textContent = tr(await copiaTexto(ta.value) ? "cc.relato_copiado" : "cc.relato_manual", { email: RELATO_PARA }); };
  if (!semEmail) q(".m-email").onclick = async () => {
    const url = (corpo) => `mailto:${RELATO_PARA}?subject=${encodeURIComponent(tr("cc.relato_assunto"))}&body=${encodeURIComponent(corpo.replace(/\r?\n/g, "\r\n"))}`;
    const copiou = await copiaTexto(ta.value), inteiro = url(ta.value);   // copiado também: sem programa de e-mail, nada abre (e o navegador não avisa)
    const a = document.createElement("a"); a.href = inteiro.length <= RELATO_MAX ? inteiro : url(tr("cc.relato_cole")); a.click();
    msg.textContent = tr(copiou ? "cc.relato_aberto" : "cc.relato_manual", { email: RELATO_PARA });
  };
}
