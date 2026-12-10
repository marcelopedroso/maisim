// MaiSim / simu — a conta MaiSim no desktop: o botão da nuvem no cabeçalho e a janela dela (simu/conta.py no servidor).
// Entrar é pelo código do aparelho, como numa TV: o servidor pede o código ao maisim.io, a janela mostra o código e o link
// de maisim.io/dispositivo, a pessoa aprova no navegador (com o Google, lá) e o servidor recebe a chave do aparelho. A chave
// fica só no servidor deste computador; a página nunca a recebe. No MaiSim online o botão não aparece (a conta já é a do
// maisim.io).
const conta = { estado: null, falha: "", janela: null, desenhado: "", timer: null, pedindo: false, copiado: false,
  nuvem: null, nuvemLendo: false, nuvemFalha: "", fazendo: null, aviso: "", resumo: null };   // o painel Nuvem (desktop, manual)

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
let contaAntes = null;
function botaoConta() {
  const b = $("bt-conta"), e = conta.estado; if (!b) return;
  const k = e ? `${!!e.conectada}:${e.email || ""}` : null;   // entrou ou saiu: a nuvem do trilho (aqui e nas outras abas) na hora
  if (k !== null && contaAntes !== null && k !== contaAntes) {
    try { localStorage.setItem("maisim-conta", `${k}:${Date.now()}`); } catch (err) { /* ok */ }
    if (window.maisimNav && window.maisimNav.situacaoConta) window.maisimNav.situacaoConta();
  }
  if (k !== null) contaAntes = k;
  b.hidden = !e || !e.disponivel;                        // o MaiSim online: a conta é a do maisim.io
  b.classList.toggle("logado", !!(e && e.conectada)); b.classList.toggle("andamento", contaAndando());
  b.title = e && e.conectada ? tr("conta.bt_conectada", { email: e.email || "?" }) : contaAndando() ? tr("conta.bt_andamento") : tr("conta.bt");
}

function desenhaJanelaConta() {
  const m = conta.janela && conta.janela.querySelector(".modal"); if (!m) return;
  const e = conta.estado, a = (e && e.andamento) || null;
  const modo = !e ? "falha" : e.conectada ? "conectada" : a ? "andamento" : "deslogada";
  const chave = JSON.stringify([modo, e, conta.falha, conta.pedindo, conta.copiado, conta.nuvem, conta.nuvemLendo, conta.nuvemFalha, conta.fazendo, conta.aviso, conta.resumo]);
  if (chave === conta.desenhado) return;
  conta.desenhado = chave;
  const rolagem = (m.querySelector(".nuvem-lista") || {}).scrollTop || 0;   // o redesenho não volta a lista para o topo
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
      <p class="cla-espera">${escT(tr("conta.aparelho", { nome: e.aparelho || "?" }))}</p>`;
    botoes = `<a class="botao-link" id="conta-nuvem" target="_blank" rel="noopener noreferrer">${escT(tr("conta.abrir_nuvem"))} ↗</a>
      <a class="botao-link" id="conta-minha" target="_blank" rel="noopener noreferrer">${escT(tr("conta.minha_conta"))} ↗</a>
      <button id="conta-sair" class="perigo">${escT(tr("conta.sair"))}</button>`;
  }
  m.classList.toggle("largo", modo === "conectada");
  m.innerHTML = `<h3>${escT(tr("conta.titulo"))}</h3><section class="cla-ia">${corpo}${botoes ? `<div class="cla-bts">${botoes}</div>` : ""}</section>
    ${modo === "conectada" ? htmlPainelNuvem() : ""}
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
  m.querySelectorAll("[data-nuvem]").forEach((x) => { x.onclick = () => acaoNuvem(x.dataset.nuvem, x.dataset.nome); });
  on("nuvem-tudo", () => acaoNuvem("tudo"));
  on("nuvem-ler", () => leNuvem());
  on("nuvem-parar", () => { conta.parar = true; const b = m.querySelector("#nuvem-parar"); if (b) { b.disabled = true; b.textContent = tr("nuvem.parando"); } });
  const lst = m.querySelector(".nuvem-lista");
  if (lst) { lst.scrollTop = rolagem; const v = lst.querySelector(".nuvem-item.vez"); if (v) v.scrollIntoView({ block: "nearest" }); }
  if (modo === "conectada" && !conta.nuvem && !conta.nuvemLendo && !conta.nuvemFalha) leNuvem();
  on("conta-sair", async () => {
    if (!(await confirma(tr("conta.sair_titulo"), tr("conta.sair_texto"), tr("conta.sair"), true))) return;
    try { conta.estado = await apiConta("sair", {}); } catch (err) { conta.falha = err.message; }
    botaoConta(); desenhaJanelaConta();
  });
}

// ------------------------------------------------------------ o painel Nuvem (manual: nada sobe nem desce sem um clique)
const NUVEM_ICONE = { igual: "✓", so_aqui: "↑", mudou_aqui: "↑", mudou_la: "↓", so_la: "↓", conflito: "⇅", sumiu_aqui: "?", na_lixeira_la: "🗑" };
async function leNuvem() {
  conta.nuvemLendo = true; desenhaJanelaConta();
  try { conta.nuvem = await apiConta("nuvem"); conta.nuvemFalha = ""; }
  catch (err) { conta.nuvemFalha = err.message; }
  conta.nuvemLendo = false;
  if (conta.nuvemFalha === "chave_invalida" || conta.nuvemFalha === "sem_conta") return atualizaConta();   // desconectado em Minha conta
  desenhaJanelaConta();
}
function nuvemErro(c) {
  const k = `nuvem.erro_${c}`;
  return maisimI18n.tem(k) ? tr(k) : tr("nuvem.erro_geral", { erro: c });
}
function htmlPainelNuvem() {
  const n = conta.nuvem, ocupado = !!conta.fazendo || conta.nuvemLendo;
  let corpo;
  if (!n) corpo = conta.nuvemFalha ? `<p class="cla-erro">${escT(nuvemErro(conta.nuvemFalha))}</p><div class="cla-bts"><button id="nuvem-ler">${escT(tr("nuvem.tentar"))}</button></div>`
    : `<p class="cla-espera">${escT(tr("nuvem.lendo"))}</p>`;
  else if (!n.circuitos.length) corpo = `<p class="cla-alt">${escT(tr("nuvem.vazio"))}</p>`;
  else {
    const rotulo = (a, st) => tr(st === "conflito" ? `nuvem.${a}_conflito` : st === "na_lixeira_la" && a === "enviar" ? "nuvem.enviar_lixeira" : `nuvem.${a}`);
    corpo = `<div class="nuvem-lista" role="list">${n.circuitos.map((c) => {
      const fazendo = conta.fazendo && conta.fazendo.nome === c.nome, sub = fazendo && conta.fazendo.sub;   // sub: no Sincronizar tudo
      const bts = c.acoes.map((a) => `<button class="cla-mini${a === "apagar" ? " perigo" : ""}" data-nuvem="${a}" data-nome="${escT(c.nome)}"${ocupado ? " disabled" : ""}>${escT(rotulo(a, c.estado))}</button>`).join("");
      const det = [tr(`nuvem.st_${c.estado}`), c.erro === "espaco" ? tr("nuvem.nao_coube") : "", c.aberto && c.acoes.includes("baixar") ? tr("nuvem.aberto_nota") : ""].filter(Boolean).join(" · ");
      const ic = fazendo ? (sub === "baixar" ? "↓" : "↑") : NUVEM_ICONE[c.estado] || "";
      const txt = fazendo ? tr(sub === "baixar" ? "nuvem.baixando" : sub === "enviar" ? "nuvem.enviando" : "nuvem.fazendo") : det;
      return `<div class="nuvem-item st-${escT(c.estado)}${fazendo ? " vez" : ""}" role="listitem"><span class="nuvem-ic" aria-hidden="true">${ic}</span>
        <span class="nuvem-nome"><b>${escT(c.nome)}</b><small>${escT(txt)}</small></span><span class="nuvem-bts">${bts}</span></div>`; }).join("")}</div>`;
  }
  const pend = n ? n.circuitos.filter((c) => c.estado !== "igual").length : 0;
  const f = conta.fazendo, emLote = f && f.acao === "tudo" && f.n;
  // no Sincronizar tudo: "Enviando 3 de 24 · nome" e o que já foi; depois, o resumo
  const progresso = emLote ? `<p class="cla-alt" id="nuvem-progresso" aria-live="polite">${escT(tr(f.sub === "baixar" ? "nuvem.p_baixando" : "nuvem.p_enviando", { i: f.i, n: f.n, nome: f.nome }))}${f.parcial && resumoNuvem(f.parcial, true) ? ` · ${escT(resumoNuvem(f.parcial, true))}` : ""}</p>` : "";
  const resumo = conta.resumo ? `<p class="cla-alt" id="nuvem-resumo">${escT(resumoNuvem(conta.resumo))}</p>` : progresso;
  return `<section class="cla-ia nuvem-painel"><h4>${escT(tr("nuvem.titulo"))} <small>${escT(n ? (pend ? tr("nuvem.pendentes", { n: pend }) : tr("nuvem.em_dia")) : "")}</small></h4>
    <p class="cla-espera">${escT(tr("nuvem.manual"))}</p>${corpo}${resumo}
    ${conta.aviso ? `<p class="cla-erro" id="nuvem-aviso">${escT(conta.aviso)}</p>` : ""}
    ${n ? `<div class="cla-bts">${emLote ? `<button id="nuvem-parar"${conta.parar ? " disabled" : ""}>${escT(tr(conta.parar ? "nuvem.parando" : "nuvem.parar"))}</button>` : `<button id="nuvem-ler"${ocupado ? " disabled" : ""}>${escT(tr("nuvem.atualizar"))}</button>`}<button id="nuvem-tudo" class="primario"${ocupado || !pend ? " disabled" : ""}>${escT(emLote ? tr("nuvem.sincronizando_n", { i: f.i, n: f.n }) : f && f.acao === "tudo" ? tr("nuvem.sincronizando") : tr("nuvem.tudo"))}</button></div>` : ""}</section>`;
}
function resumoNuvem(r, parcial = false) {
  const p = [];
  if (r.enviados.length) p.push(tr("nuvem.r_enviados", { n: r.enviados.length }));
  if (r.baixados.length) p.push(tr("nuvem.r_baixados", { n: r.baixados.length }));
  if (r.apagados.length) p.push(tr("nuvem.r_apagados", { n: r.apagados.length }));
  if (r.decidir && r.decidir.length) p.push(tr("nuvem.r_decidir", { n: r.decidir.length }));
  if (r.falhas.length) p.push(tr("nuvem.r_falhas", { n: r.falhas.length }));
  return p.length ? p.join(" · ") : parcial ? "" : tr("nuvem.r_nada");
}
// Sincronizar tudo, um circuito por vez (para a tela mostrar "Enviando 3 de 24" e a linha virar ✓ na hora): envia o que só
// mudou aqui, baixa o que só mudou na nuvem (ou é novo lá). O que pede uma decisão (os dois mudaram, sumiu daqui, na lixeira
// de lá, o aberto no editor) fica para você. Cada pedido é o mesmo de um clique na linha: um Baixar que encontra mudanças
// daqui feitas depois da olhada é recusado (conflito) e fica para você. Parar termina o da vez e para
const NUVEM_AUTO = { so_aqui: "enviar", mudou_aqui: "enviar", mudou_la: "baixar", so_la: "baixar" };
async function sincronizaTudo() {
  const r = { enviados: [], baixados: [], apagados: [], falhas: [], conflitos: [], decidir: [] };
  const fila = [];
  for (const c of conta.nuvem.circuitos) {
    const a = NUVEM_AUTO[c.estado];
    if (a && !(a === "baixar" && c.aberto)) fila.push([a, c]); else if (c.estado !== "igual") r.decidir.push(c.nome);
  }
  conta.aviso = ""; conta.resumo = null; conta.parar = false;
  for (let i = 0; i < fila.length && !conta.parar; i++) {
    const [a, c] = fila[i];
    conta.fazendo = { acao: "tudo", nome: c.nome, sub: a, i: i + 1, n: fila.length, parcial: { ...r } }; desenhaJanelaConta();
    try {
      await apiConta(`nuvem/${a}`, { nome: c.nome });
      (a === "enviar" ? r.enviados : r.baixados).push(c.nome);
      c.estado = "igual"; c.acoes = []; c.erro = null;   // a linha vira ✓ já (a lista inteira é lida de novo no fim)
    } catch (err) {
      const x = err.message;
      if (x === "chave_invalida" || x === "rede" || x === "muitos_pedidos") { conta.aviso = tr("nuvem.falhou_em", { nome: c.nome, erro: nuvemErro(x) }); break; }
      if (x === "conflito" || x === "aberto") r.decidir.push(c.nome); else r.falhas.push({ nome: c.nome, erro: x });
    }
  }
  return r;
}
async function acaoNuvem(acao, nome) {
  const c = conta.nuvem && conta.nuvem.circuitos.find((x) => x.nome === nome);
  if (acao === "apagar" && !(await confirma(tr("nuvem.apagar_titulo", { nome }), tr("nuvem.apagar_texto"), tr("nuvem.apagar"), true))) return;
  if (acao === "baixar" && c && c.estado === "conflito"
      && !(await confirma(tr("nuvem.baixar_conflito_titulo", { nome }), tr("nuvem.baixar_conflito_texto", { nome }), tr("nuvem.baixar_conflito")))) return;   // não é apagar: a daqui vai para a lixeira do MaiSim (o vermelho é só para apagar e sair)
  conta.fazendo = { acao, nome }; conta.aviso = ""; conta.resumo = null; desenhaJanelaConta();
  try { conta.resumo = acao === "tudo" ? await sincronizaTudo() : await apiConta(`nuvem/${acao}`, nome ? { nome, conflito: acao === "baixar" && !!c && c.estado === "conflito" } : {}); }
  catch (err) { conta.aviso = nome ? tr("nuvem.falhou_em", { nome, erro: nuvemErro(err.message) }) : nuvemErro(err.message); }
  conta.fazendo = null; conta.parar = false;
  if (conta.aviso === nuvemErro("chave_invalida")) { conta.nuvem = null; return atualizaConta(); }
  await leNuvem();
  atualizaConta(true);                                    // o espaço usado mudou
}

function fechaJanelaConta() {
  if (conta.janela) { conta.janela.remove(); conta.janela = null; }
  conta.desenhado = ""; conta.nuvem = null; conta.nuvemFalha = ""; conta.aviso = ""; conta.resumo = null;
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
