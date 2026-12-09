// MaiSim / simu — a conta MaiSim no desktop: o botão da nuvem no cabeçalho e a janela dela (simu/conta.py no servidor).
// Entrar é pelo código do aparelho, como numa TV: o servidor pede o código ao maisim.io, a janela mostra o código e o link
// de maisim.io/dispositivo, a pessoa aprova no navegador (com o Google, lá) e o servidor recebe a chave do aparelho. A chave
// fica só no servidor deste computador; a página nunca a recebe. No MaiSim online o botão não aparece (a conta já é a do
// maisim.io).
const conta = { estado: null, falha: "", janela: null, desenhado: "", timer: null, pedindo: false, copiado: false };

async function apiConta(rota, corpo) {                  // o cabeçalho X-MaiSim: só a página do MaiSim pode pedir (ver pedido_local)
  const r = await fetch(`conta/${rota}`, corpo ? { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) } : {});
  const j = await r.json().catch(() => null);
  if (!r.ok || !j) throw new Error((j && j.erro) || r.statusText);
  return j;
}
const contaAndando = () => !!(conta.estado && conta.estado.andamento);

// o tamanho como o maisim.io mostra (KB, MB, GB; base 1024)
function contaTamanho(n) {
  n = Number(n) || 0; const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return `${(i && n < 10 ? Number(n.toFixed(1)) : Math.round(n)).toLocaleString(maisimI18n.local())} ${u[i]}`;   // pt "2,4 GB" · en "2.4 GB"
}
function contaErro(c) {
  if (!c) return "";
  const k = `conta.erro_${c}`;
  return maisimI18n.tem(k) ? tr(k) : tr("conta.erro_geral", { erro: c });
}

async function atualizaConta(atualiza = false) {
  try { conta.estado = await apiConta(atualiza ? "estado?atualiza=1" : "estado"); conta.falha = ""; }
  catch (err) { conta.falha = err.message; }
  botaoConta(); desenhaJanelaConta(); acompanhaConta();
}
// enquanto espera a aprovação (com a janela aberta ou não): a chave pode chegar a qualquer hora
function acompanhaConta() {
  if (contaAndando() && !conta.timer) conta.timer = setInterval(() => atualizaConta(), 2000);
  else if (!contaAndando() && conta.timer) { clearInterval(conta.timer); conta.timer = null; }
}
function botaoConta() {
  const b = $("bt-conta"), e = conta.estado; if (!b) return;
  b.hidden = !e || !e.disponivel;                        // o MaiSim online: a conta é a do maisim.io
  b.classList.toggle("logado", !!(e && e.conectada)); b.classList.toggle("andamento", contaAndando());
  b.title = e && e.conectada ? tr("conta.bt_conectada", { email: e.email || "?" }) : contaAndando() ? tr("conta.bt_andamento") : tr("conta.bt");
}

function desenhaJanelaConta() {
  const m = conta.janela && conta.janela.querySelector(".modal"); if (!m) return;
  const e = conta.estado, a = (e && e.andamento) || null;
  const modo = !e ? "falha" : e.conectada ? "conectada" : a ? "andamento" : "deslogada";
  const chave = JSON.stringify([modo, e, conta.falha, conta.pedindo, conta.copiado]);
  if (chave === conta.desenhado) return;
  conta.desenhado = chave;
  const site = (e && e.endereco) || "https://maisim.io", nuvemUrl = site.replace("://maisim.io", "://maisim.cloud");
  const erro = e && e.erro ? `<p class="cla-erro" id="conta-erro">${escT(contaErro(e.erro))}</p>` : "";
  let corpo = "", botoes = "";
  if (modo === "falha") {
    corpo = `<p class="cla-erro">${escT(tr("conta.sem_servidor", { erro: conta.falha || "?" }))}</p>`;
  } else if (modo === "deslogada") {
    corpo = `<p>${escT(tr("conta.intro"))}</p><p class="cla-alt">${escT(tr("conta.como"))}</p>${erro}`;
    botoes = `<button id="conta-entrar" class="primario"${conta.pedindo ? " disabled" : ""}>${escT(conta.pedindo ? tr("conta.pedindo") : e.erro === "expirado" ? tr("conta.de_novo") : tr("conta.entrar"))}</button>`;
  } else if (modo === "andamento") {
    const min = Math.max(1, Math.ceil((a.expira_em || 0) / 60)), end = String(a.endereco || "").replace(/^https?:\/\//, "");
    corpo = `<p>${escT(tr("conta.passo1"))}</p>
      <p><a class="cla-link conta-link" id="conta-link" target="_blank" rel="noopener noreferrer">${escT(tr("conta.abrir"))} ↗</a></p>
      <p class="cla-espera" id="conta-outro">${trHtml("conta.outro_aparelho_html", {}, { endereco: `<b>${escT(end)}</b>` })}</p>
      <p>${escT(tr("conta.passo2"))}</p>
      <p class="conta-codigo"><b id="conta-codigo">${escT(a.codigo)}</b><button id="conta-copiar" class="cla-mini">${escT(conta.copiado ? tr("conta.copiado") : tr("conta.copiar"))}</button></p>
      <p class="cla-espera">${escT(tr("conta.esperando", { min }))}</p>
      <p class="cla-espera">${escT(tr("conta.aparelho", { nome: e.aparelho || "?" }))}</p>`;
    botoes = `<button id="conta-cancelar">${escT(tr("conta.cancelar"))}</button>`;
  } else {
    const usado = contaTamanho(e.usado), plano = e.plano ? tr("conta.plano", { plano: e.plano.charAt(0).toUpperCase() + e.plano.slice(1) }) : "";
    const esp = e.limite ? tr("conta.espaco", { usado, limite: contaTamanho(e.limite) }) : tr("conta.espaco_sem_limite", { usado });
    const pct = e.limite ? Math.max(0, Math.min(100, (100 * (e.usado || 0)) / e.limite)) : 0;
    corpo = `<p class="cla-ok" id="conta-quem">${escT(tr("conta.conectada", { email: e.email || "?" }))}</p>
      <p class="cla-alt">${escT([plano, esp].filter(Boolean).join(" · "))}</p>
      ${e.limite ? `<div class="cla-uso"><div class="cla-uso-l"><span class="barra"><i class="${pct >= 90 ? "alto" : pct >= 70 ? "medio" : ""}" style="width:${pct}%"></i></span></div></div>` : ""}
      ${e.so_leitura ? `<p class="cla-erro">${escT(tr("conta.so_leitura"))}</p>` : ""}
      <p class="cla-espera">${escT(tr("conta.aparelho", { nome: e.aparelho || "?" }))}</p>
      <p class="cla-nota">${escT(tr("conta.sync_breve"))}</p>`;
    botoes = `<a class="botao-link" id="conta-nuvem" target="_blank" rel="noopener noreferrer">${escT(tr("conta.abrir_nuvem"))} ↗</a>
      <a class="botao-link" id="conta-minha" target="_blank" rel="noopener noreferrer">${escT(tr("conta.minha_conta"))} ↗</a>
      <button id="conta-sair" class="perigo">${escT(tr("conta.sair"))}</button>`;
  }
  m.innerHTML = `<h3>${escT(tr("conta.titulo"))}</h3><section class="cla-ia">${corpo}${botoes ? `<div class="cla-bts">${botoes}</div>` : ""}</section>
    <div class="modal-botoes"><button class="m-ok">${escT(tr("conta.fechar"))}</button></div>`;
  // os links: pela propriedade href (nada de HTML), e só o endereço do próprio maisim.io (ou o maisim.cloud dele)
  const liga = (id, u) => { const x = m.querySelector(`#${id}`); if (x && /^https?:\/\/[^\s"<>]+$/.test(u || "")) x.href = u; else if (x) x.removeAttribute("href"); };
  if (a) liga("conta-link", String(a.url || "").startsWith(site + "/") ? a.url : `${site}/dispositivo`);
  liga("conta-nuvem", nuvemUrl); liga("conta-minha", `${site}/conta`);
  const on = (id, f) => { const x = m.querySelector(`#${id}`); if (x) x.onclick = f; };
  m.querySelector(".m-ok").onclick = fechaJanelaConta;
  on("conta-entrar", async () => {
    conta.pedindo = true; desenhaJanelaConta();
    try { conta.estado = await apiConta("entrar", {}); conta.falha = ""; } catch (err) { conta.falha = err.message; }
    conta.pedindo = false; botaoConta(); desenhaJanelaConta(); acompanhaConta();
  });
  on("conta-cancelar", async () => { try { conta.estado = await apiConta("cancelar", {}); } catch (err) { conta.falha = err.message; } botaoConta(); desenhaJanelaConta(); acompanhaConta(); });
  on("conta-copiar", async () => {
    try { await navigator.clipboard.writeText(a.codigo); conta.copiado = true; desenhaJanelaConta(); setTimeout(() => { conta.copiado = false; desenhaJanelaConta(); }, 1500); } catch (err) { /* sem área de transferência: o código está na tela */ }
  });
  on("conta-sair", async () => {
    if (!(await confirma(tr("conta.sair_titulo"), tr("conta.sair_texto"), tr("conta.sair"), true))) return;
    try { conta.estado = await apiConta("sair", {}); } catch (err) { conta.falha = err.message; }
    botaoConta(); desenhaJanelaConta();
  });
}

function fechaJanelaConta() {
  if (conta.janela) { conta.janela.remove(); conta.janela = null; }
  conta.desenhado = "";
  removeEventListener("keydown", teclaJanelaConta, true);
}
function teclaJanelaConta(ev) {
  const fundos = document.querySelectorAll(".modal-fundo");
  if (fundos[fundos.length - 1] !== conta.janela) return;  // outra janela por cima (a confirmação de sair): é dela
  if (ev.key === "Escape") { ev.stopPropagation(); ev.preventDefault(); fechaJanelaConta(); return; }
  ev.stopPropagation();                                  // os atalhos do editor não valem com a janela aberta
}
async function abreJanelaConta() {
  fechaJanelaConta();
  const fundo = document.createElement("div"); fundo.className = "modal-fundo";
  fundo.innerHTML = `<div class="modal cla conta" role="dialog" aria-modal="true"><h3>${escT(tr("conta.titulo"))}</h3><p>${escT(tr("conta.consultando"))}</p></div>`;
  fundo.addEventListener("mousedown", (ev) => { if (ev.target === fundo) fechaJanelaConta(); });
  document.body.appendChild(fundo); conta.janela = fundo; addEventListener("keydown", teclaJanelaConta, true);
  await atualizaConta(true);                             // ao abrir: pergunta ao maisim.io o espaço e o plano de agora
}

(function iniciaConta() {
  const b = $("bt-conta"); if (!b) return;
  b.onclick = abreJanelaConta;
  atualizaConta();
  maisimI18n.aoMudar(() => { botaoConta(); conta.desenhado = ""; desenhaJanelaConta(); });
})();
