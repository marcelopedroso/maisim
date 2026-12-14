// MaiSim / simu — a conta MaiSim no desktop: o botão da nuvem no cabeçalho e a janela dela (simu/conta.py no servidor).
// Entrar é pelo código do aparelho, como numa TV: o servidor pede o código ao maisim.io, a janela mostra o código e o link
// de maisim.io/dispositivo, a pessoa aprova no navegador (com o Google, lá) e o servidor recebe a chave do aparelho. A chave
// fica só no servidor deste computador; a página nunca a recebe. No MaiSim online o botão não aparece (a conta já é a do
// maisim.io).
const conta = { estado: null, falha: "", janela: null, desenhado: "", timer: null, pedindo: false, copiado: false,
  nuvem: null, nuvemLendo: false, nuvemFalha: "", fazendo: null, aviso: "", resumo: null,   // o painel Nuvem (desktop, manual)
  nuvemAba: "seus", comp: null, compLendo: false, compFalha: "",                           // e a aba Compartilhados comigo
  quem: null };                                          // a conta das listas acima ("" sem conta): trocou, elas são lidas de novo

// saiu, ou entrou com outra conta (com a janela aberta, nela ou em outra aba): as listas eram da conta de antes, e um
// Sincronizar tudo em andamento para (o servidor também recusa o pedido feito com a lista de outra conta: conta_mudou)
function contaTrocou() {
  const e = conta.estado, quem = e && e.conectada ? String(e.email || "") : "";
  if (quem === conta.quem) return;
  conta.quem = quem;
  conta.nuvem = null; conta.nuvemFalha = ""; conta.comp = null; conta.compFalha = ""; conta.resumo = null; conta.aviso = "";
  if (conta.fazendo) conta.parar = true;
}
const mesmaConta = (a, b) => String(a || "").trim().toLowerCase() === String(b || "").trim().toLowerCase();

// o pedido ao servidor do MaiSim deste computador: sem resposta nenhuma (ele foi desligado; o navegador diz "Failed to
// fetch"), o erro é "sem_servidor", com o seu texto, e não o do navegador (Marcelo, 14/12: a lista da nuvem dava "Failed to
// fetch" e a janela ainda dizia "Conectado como…")
async function pedeLocal(url, op) {
  try { return await fetch(url, op); } catch (err) { throw new Error("sem_servidor"); }
}
async function apiConta(rota, corpo) {                  // o cabeçalho X-MaiSim: só a página do MaiSim pode pedir (ver pedido_local)
  const r = await pedeLocal(`conta/${rota}`, corpo ? { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) } : {});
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
  try { conta.estado = await apiConta(atualiza ? "estado?atualiza=1" : "estado"); conta.falha = ""; contaTrocou(); }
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
  const pend = e && e.conectada ? Number(e.pendentes) || 0 : 0;   // circuitos daqui com o que enviar (o servidor conta, sem rede)
  const k = e ? `${!!e.conectada}:${e.email || ""}:${pend}` : null;   // entrou, saiu ou mudou o que enviar: o trilho (aqui e nas outras abas) na hora
  if (k !== null && contaAntes !== null && k !== contaAntes) {
    try { localStorage.setItem("maisim-conta", `${k}:${Date.now()}`); } catch (err) { /* ok */ }
    if (window.maisimNav && window.maisimNav.situacaoConta) window.maisimNav.situacaoConta();
  }
  if (k !== null) contaAntes = k;
  b.hidden = !e || !e.disponivel;                        // o MaiSim online: a conta é a do maisim.io
  b.classList.toggle("logado", !!(e && e.conectada)); b.classList.toggle("andamento", contaAndando()); b.classList.toggle("pendente", pend > 0);
  b.title = e && e.conectada ? tr(pend ? "conta.bt_pendente" : "conta.bt_conectada", { email: e.email || "?", n: pend })
    : contaAndando() ? tr("conta.bt_andamento") : tr("conta.bt");
}

function desenhaJanelaConta() {
  const m = conta.janela && conta.janela.querySelector(".modal"); if (!m) return;
  const e = conta.estado, a = (e && e.andamento) || null;
  const modo = !e ? "falha" : e.conectada ? "conectada" : a ? "andamento" : "deslogada";
  const chave = JSON.stringify([modo, e, conta.falha, conta.pedindo, conta.copiado, conta.nuvem, conta.nuvemLendo, conta.nuvemFalha, conta.fazendo, conta.aviso, conta.resumo, conta.nuvemFiltro, nuvemOrdem(),
    conta.nuvemAba, conta.comp, conta.compLendo, conta.compFalha]);
  if (chave === conta.desenhado) return;
  conta.desenhado = chave;
  const rolagem = (m.querySelector(".nuvem-lista") || {}).scrollTop || 0;   // o redesenho não volta a lista para o topo
  const naBusca = !!document.activeElement && document.activeElement.id === "nuvem-busca";   // nem tira o cursor da busca
  const site = (e && e.endereco) || "https://maisim.io", nuvemUrl = site.replace("://maisim.io", "://maisim.cloud");
  const erro = e && e.erro ? `<p class="cla-erro" id="conta-erro">${escT(contaErro(e.erro))}</p>` : "";
  let corpo = "", botoes = "";
  if (modo === "falha") {
    corpo = `<p class="cla-erro">${escT(conta.falha === "sem_servidor" ? tr("conta.erro_sem_servidor") : tr("conta.sem_servidor", { erro: conta.falha || "?" }))}</p>`;
  } else if (modo === "deslogada") {
    corpo = `<p>${escT(tr("conta.intro"))}</p><p class="cla-alt">${escT(tr("conta.como"))}</p>${erro}${conta.aviso ? `<p class="cla-erro" id="nuvem-aviso">${escT(conta.aviso)}</p>` : ""}`;   // (a conta saiu no meio de um envio)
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
    // o plano da nuvem (o maisim.io diz no /eu): grátis com "N de 10 circuitos", Cloud ou administrador; um maisim.io de antes
    // não manda, e fica o nome do plano como antes
    const pn = e.plano_nuvem, max = e.limite_circuitos, n = e.circuitos || 0, cheio = pn === "free" && max > 0 && n >= max;
    const usado = contaTamanho(e.usado), plano = pn === "free" && max > 0 ? tr("conta.plano_gratis", { n, max }) : pn === "cloud" ? tr("conta.plano_cloud")
      : pn === "admin" ? tr("conta.plano_admin") : e.plano ? tr("conta.plano", { plano: e.plano.charAt(0).toUpperCase() + e.plano.slice(1) }) : "";
    const esp = e.limite ? tr("conta.espaco", { usado, limite: contaTamanho(e.limite) }) : tr("conta.espaco_sem_limite", { usado });
    const pct = e.limite ? Math.max(0, Math.min(100, (100 * (e.usado || 0)) / e.limite)) : 0;
    corpo = `<p class="cla-ok" id="conta-quem">${escT(tr("conta.conectada", { email: e.email || "?" }))}</p>
      <p class="cla-alt">${escT([plano, esp].filter(Boolean).join(" · "))}</p>
      ${e.limite ? `<div class="cla-uso"><div class="cla-uso-l"><span class="barra"><i class="${pct >= 90 ? "alto" : pct >= 70 ? "medio" : ""}" style="width:${pct}%"></i></span></div></div>` : ""}
      ${e.so_leitura ? `<p class="cla-erro">${escT(tr("conta.so_leitura"))}</p>` : ""}
      ${cheio ? `<p class="cla-alt cla-limite" id="conta-limite">${escT(tr("conta.limite_cheio", { max }))}</p>` : ""}
      <p class="cla-espera">${escT(tr("conta.aparelho", { nome: e.aparelho || "?" }))}</p>`;
    botoes = `${pn === "free" ? `<a class="botao-link assinar" id="conta-assinar" target="_blank" rel="noopener noreferrer">${escT(tr("conta.assinar"))} ↗</a>` : ""}
      <a class="botao-link" id="conta-nuvem" target="_blank" rel="noopener noreferrer">${escT(tr("conta.abrir_nuvem"))} ↗</a>
      <a class="botao-link" id="conta-minha" target="_blank" rel="noopener noreferrer">${escT(tr("conta.minha_conta"))} ↗</a>
      <button id="conta-sair" class="perigo"${conta.fazendo ? " disabled" : ""}>${escT(tr("conta.sair"))}</button>`;   // (não no meio de um envio)
  }
  // a última leitura (ou ação) falhou e a janela mostra a conta lida antes: o erro em cima, para não parecer que está tudo certo
  const falhou = modo !== "falha" && conta.falha ? `<p class="cla-erro" id="conta-falha" role="alert">${escT(contaErro(conta.falha))}</p>` : "";
  m.classList.toggle("largo", modo === "conectada");
  m.innerHTML = `<h3>${escT(tr("conta.titulo"))}</h3><section class="cla-ia">${falhou}${corpo}${botoes ? `<div class="cla-bts">${botoes}</div>` : ""}</section>
    ${modo === "conectada" ? htmlPainelNuvem() : ""}
    <div class="modal-botoes"><button class="m-ok">${escT(tr("conta.fechar"))}</button></div>`;
  // os links: pela propriedade href (nada de HTML), e só o endereço do próprio maisim.io (ou o maisim.cloud dele)
  const liga = (id, u) => { const x = m.querySelector(`#${id}`); if (x && /^https?:\/\/[^\s"<>]+$/.test(u || "")) x.href = u; else if (x) x.removeAttribute("href"); };
  if (a) liga("conta-link", String(a.url || "").startsWith(site + "/") ? a.url : `${site}/dispositivo`);
  liga("conta-nuvem", nuvemUrl); liga("conta-minha", `${site}/conta`);
  liga("conta-assinar", String(e && e.assinar || "").startsWith(site + "/") ? e.assinar : `${site}/planos#cloud`);
  const on = (id, f) => { const x = m.querySelector(`#${id}`); if (x) x.onclick = f; };
  m.querySelector(".m-ok").onclick = fechaJanelaConta;
  on("conta-entrar", async () => {
    conta.pedindo = true; desenhaJanelaConta();
    try { conta.estado = await apiConta("entrar", {}); conta.falha = ""; contaTrocou(); } catch (err) { conta.falha = err.message; }
    conta.pedindo = false; botaoConta(); desenhaJanelaConta(); acompanhaConta();
  });
  on("conta-cancelar", async () => { try { conta.estado = await apiConta("cancelar", {}); contaTrocou(); } catch (err) { conta.falha = err.message; } botaoConta(); desenhaJanelaConta(); acompanhaConta(); });
  on("conta-copiar", async () => {
    try { await navigator.clipboard.writeText(a.codigo); conta.copiado = true; desenhaJanelaConta(); setTimeout(() => { conta.copiado = false; desenhaJanelaConta(); }, 1500); } catch (err) { /* sem área de transferência: o código está na tela */ }
  });
  m.querySelectorAll("[data-nuvem]").forEach((x) => { x.onclick = () => acaoNuvem(x.dataset.nuvem, x.dataset.nome); });
  m.querySelectorAll("[data-aba-nuvem]").forEach((x) => { x.onclick = () => { conta.nuvemAba = x.dataset.abaNuvem; conta.aviso = ""; desenhaJanelaConta();
    if (conta.nuvemAba === "comp" && !conta.comp && !conta.compLendo) leComp(); }; });
  m.querySelectorAll("[data-comp]").forEach((x) => { x.onclick = () => acaoComp(x.dataset.comp, x.dataset.id); });
  on("comp-ler", () => leComp());
  on("nuvem-tudo", () => acaoNuvem("tudo"));
  on("nuvem-ler", () => leNuvem());
  on("nuvem-parar", () => { conta.parar = true; const b = m.querySelector("#nuvem-parar"); if (b) { b.disabled = true; b.textContent = tr("nuvem.parando"); } });
  m.querySelectorAll("[data-filtro]").forEach((x) => { x.onclick = () => { conta.nuvemFiltro = x.dataset.filtro; desenhaJanelaConta(); }; });
  const ordem = m.querySelector("#nuvem-ordem");
  if (ordem) ordem.onchange = () => { try { localStorage.setItem("maisim-nuvem-ordem", ordem.value); } catch (e) { /* sem localStorage: vale só agora */ } desenhaJanelaConta(); };
  const busca = m.querySelector("#nuvem-busca");
  if (busca) {
    busca.oninput = () => { conta.nuvemBusca = busca.value; filtraBuscaNuvem(m); };
    if (naBusca) { busca.focus(); busca.setSelectionRange(busca.value.length, busca.value.length); }
  }
  filtraBuscaNuvem(m);
  const lst = m.querySelector(".nuvem-lista");
  if (lst) { lst.scrollTop = rolagem; const v = lst.querySelector(".nuvem-item.vez"); if (v) v.scrollIntoView({ block: "nearest" }); }
  if (modo === "conectada" && !conta.nuvem && !conta.nuvemLendo && !conta.nuvemFalha) leNuvem();
  if (modo === "conectada" && !conta.comp && !conta.compLendo && !conta.compFalha) leComp();   // (o número na aba)
  on("conta-sair", async () => {
    if (!(await confirma(escT(tr("conta.sair_titulo")), escT(tr("conta.sair_texto")), escT(tr("conta.sair")), true))) return;
    try { conta.estado = await apiConta("sair", {}); contaTrocou(); } catch (err) { conta.falha = err.message; }
    botaoConta(); desenhaJanelaConta();
  });
}

// ------------------------------------------------------------ o painel Nuvem (manual: nada sobe nem desce sem um clique)
const NUVEM_ICONE = { igual: "✓", so_aqui: "↑", mudou_aqui: "↑", mudou_la: "↓", so_la: "↓", conflito: "⇅", sumiu_aqui: "?", na_lixeira_la: "🗑" };
async function leNuvem() {
  conta.nuvemLendo = true; desenhaJanelaConta();
  const quem = conta.quem;                               // a resposta de uma conta que já saiu não vale
  let outra = false;                                     // nem a de outra conta, que entrou em outra aba (o servidor diz de quem é a lista)
  try {
    const r = await apiConta("nuvem");
    outra = !!r.conta && !mesmaConta(r.conta, quem);
    if (conta.quem === quem && !outra) { conta.nuvem = r; conta.nuvemFalha = ""; conta.conferiu = false; }
  } catch (err) { if (conta.quem === quem) conta.nuvemFalha = err.message; }
  conta.nuvemLendo = false;
  if (outra) {                                           // a conta é lida de novo, e a lista com ela (uma vez só: não fica perguntando)
    if (!conta.conferiu) { conta.conferiu = true; return atualizaConta(true); }
    conta.nuvemFalha = "conta_mudou";
  }
  if (conta.nuvemFalha === "chave_invalida" || conta.nuvemFalha === "sem_conta") return atualizaConta();   // desconectado em Minha conta
  desenhaJanelaConta();
}
function nuvemErro(c) {
  const k = `nuvem.erro_${c}`;
  return maisimI18n.tem(k) ? tr(k) : tr("nuvem.erro_geral", { erro: c });
}
// os filtros do painel (Marcelo, 10/12): todos; o que falta sincronizar; os conflitos; o que está só na nuvem
const NUVEM_FILTRO = { todos: () => true, pend: (c) => c.estado !== "igual", conflito: (c) => c.estado === "conflito", la: (c) => c.estado === "so_la" || c.estado === "sumiu_aqui" };
function nuvemOrdem() { try { return localStorage.getItem("maisim-nuvem-ordem") === "nome" ? "nome" : "recentes"; } catch (e) { return "recentes"; } }
// quando o circuito mudou por último: o mais novo entre a versão da nuvem e o arquivo deste aparelho (ms; 0 sem data)
const quandoNuvem = (c) => Math.max(Date.parse(c.data || "") || 0, Date.parse(c.data_local || "") || 0);
function dataNuvem(ms) {                                 // "hoje 08:01", "ontem 20:33", "05/12 14:10"
  const d = new Date(ms), h = maisimI18n.data(ms, { hour: "2-digit", minute: "2-digit" }), dia = (x) => new Date(x).toDateString();
  if (dia(ms) === dia(Date.now())) return tr("nuvem.hoje", { h });
  if (dia(ms) === dia(Date.now() - 864e5)) return tr("nuvem.ontem", { h });
  return maisimI18n.data(ms, { day: "2-digit", month: "2-digit", ...(d.getFullYear() !== new Date().getFullYear() ? { year: "numeric" } : {}) }) + " " + h;
}
function ultimaNuvem(t) {                                // a última sincronização deste aparelho (segundos, do servidor)
  if (!t) return "";
  const ms = t * 1000, h = maisimI18n.data(ms, { hour: "2-digit", minute: "2-digit" });
  return new Date(ms).toDateString() === new Date().toDateString() ? tr("nuvem.ultima", { h }) : tr("nuvem.ultima_dia", { d: maisimI18n.data(ms, { day: "2-digit", month: "2-digit" }) + " " + h });
}
function filtraBuscaNuvem(m) {                           // a busca esconde as linhas na hora (sem redesenhar: o cursor fica no campo)
  const q = (conta.nuvemBusca || "").trim().toLowerCase(), lst = m.querySelector(".nuvem-lista");
  if (!lst) return;
  let algum = false, grupo = null, noGrupo = false;
  const fecha = () => { if (grupo) grupo.hidden = !noGrupo; };
  for (const x of lst.children) {
    if (x.classList.contains("nuvem-grupo")) { fecha(); grupo = x; noGrupo = false; continue; }
    if (!x.classList.contains("nuvem-item")) continue;
    x.hidden = !!q && !x.dataset.busca.includes(q);
    if (!x.hidden) { algum = true; noGrupo = true; }
  }
  fecha();
  const nada = lst.querySelector(".nuvem-nenhum"); if (nada) nada.hidden = algum;
}
// as abas do painel: Seus circuitos · Compartilhados comigo (o número, quando já leu)
function htmlAbasNuvem() {
  const n = conta.comp && conta.comp.circuitos ? conta.comp.circuitos.length : 0;
  const aba = (k, t) => `<button type="button" role="tab" class="nuvem-aba${conta.nuvemAba === k ? " on" : ""}" data-aba-nuvem="${k}" aria-selected="${conta.nuvemAba === k}">${escT(t)}</button>`;
  return `<div class="nuvem-abas" role="tablist">${aba("seus", tr("nuvem.aba_seus"))}${aba("comp", n ? tr("nuvem.aba_comp_n", { n }) : tr("nuvem.aba_comp"))}</div>`;
}
function htmlPainelNuvem() {
  if (conta.nuvemAba === "comp") return `<section class="cla-ia nuvem-painel">${htmlAbasNuvem()}${htmlComp()}</section>`;
  const n = conta.nuvem, ocupado = !!conta.fazendo || conta.nuvemLendo;
  let corpo;
  if (!n) corpo = conta.nuvemFalha ? `<p class="cla-erro">${escT(nuvemErro(conta.nuvemFalha))}</p><div class="cla-bts"><button id="nuvem-ler">${escT(tr("nuvem.tentar"))}</button></div>`
    : `<p class="cla-espera">${escT(tr("nuvem.lendo"))}</p>`;
  else if (!n.circuitos.length) corpo = `<p class="cla-alt">${escT(tr("nuvem.vazio"))}</p>`;
  else {
    const rotulo = (a, st) => tr(st === "conflito" ? `nuvem.${a}_conflito` : st === "na_lixeira_la" && a === "enviar" ? "nuvem.enviar_lixeira" : `nuvem.${a}`);
    const linha = (c) => {
      const fazendo = conta.fazendo && conta.fazendo.nome === c.nome, sub = fazendo && (conta.fazendo.sub || conta.fazendo.acao);   // sub: no Sincronizar tudo
      const bts = c.acoes.map((a) => `<button class="cla-mini${a === "apagar" ? " perigo" : ""}" data-nuvem="${a}" data-nome="${escT(c.nome)}"${ocupado ? " disabled" : ""}>${escT(rotulo(a, c.estado))}</button>`).join("");
      const q = quandoNuvem(c);
      const det = [tr(`nuvem.st_${c.estado}`), q ? tr("nuvem.mudou", { quando: dataNuvem(q) }) : "", c.erro === "espaco" ? tr("nuvem.nao_coube") : c.erro === "limite" ? tr("nuvem.limite") : "", c.aberto && c.acoes.includes("baixar") ? tr("nuvem.aberto_nota") : ""].filter(Boolean).join(" · ");
      const ic = fazendo ? (sub === "baixar" ? "↓" : sub === "enviar" ? "↑" : "…") : NUVEM_ICONE[c.estado] || "";
      const txt = fazendo ? tr(sub === "baixar" ? "nuvem.baixando" : sub === "enviar" ? "nuvem.enviando" : sub === "apagar" ? "nuvem.apagando" : "nuvem.fazendo") : det;
      return `<div class="nuvem-item st-${escT(c.estado)}${fazendo ? " vez" : ""}" role="listitem" data-busca="${escT(c.nome.toLowerCase())}"><span class="nuvem-ic" aria-hidden="true">${ic}</span>
        <span class="nuvem-nome"><b>${escT(c.nome)}</b><small>${escT(txt)}</small></span><span class="nuvem-bts">${bts}</span></div>`; };
    // os filtros (só os que têm algum circuito), a ordem e os dois grupos: o que falta sincronizar sempre em cima
    const conta_ = (f) => n.circuitos.filter(NUVEM_FILTRO[f]).length;
    const filtro = NUVEM_FILTRO[conta.nuvemFiltro] && conta_(conta.nuvemFiltro) ? conta.nuvemFiltro : "todos";
    const chips = ["todos", "pend", "conflito", "la"].filter((f) => f === "todos" || conta_(f)).map((f) =>
      `<button class="nuvem-chip${f === filtro ? " on" : ""}" data-filtro="${f}" aria-pressed="${f === filtro}">${escT(f === "todos" ? tr("nuvem.f_todos") : tr(`nuvem.f_${f}`, { n: conta_(f) }))}</button>`).join("");
    const ordem = nuvemOrdem(), vis = n.circuitos.filter(NUVEM_FILTRO[filtro]);
    const ord = (l) => l.slice().sort(ordem === "nome" ? (x, y) => x.nome.localeCompare(y.nome, undefined, { sensitivity: "base" })
      : (x, y) => quandoNuvem(y) - quandoNuvem(x) || x.nome.localeCompare(y.nome, undefined, { sensitivity: "base" }));
    const pendL = ord(vis.filter((c) => c.estado !== "igual")), okL = ord(vis.filter((c) => c.estado === "igual"));
    const grupo = (k, l) => l.length ? `<div class="nuvem-grupo" role="presentation">${escT(tr(k, { n: l.length }))}</div>${l.map(linha).join("")}` : "";
    corpo = `<div class="nuvem-filtros"><input type="search" id="nuvem-busca" placeholder="${escT(tr("nuvem.busca"))}" aria-label="${escT(tr("nuvem.busca"))}" value="${escT(conta.nuvemBusca || "")}" autocomplete="off">
      <span class="nuvem-chips" role="group">${chips}</span><select id="nuvem-ordem" aria-label="${escT(tr("nuvem.ordem"))}"><option value="recentes"${ordem === "recentes" ? " selected" : ""}>${escT(tr("nuvem.o_recentes"))}</option><option value="nome"${ordem === "nome" ? " selected" : ""}>${escT(tr("nuvem.o_nome"))}</option></select></div>
      <div class="nuvem-lista" role="list">${grupo("nuvem.g_pend", pendL)}${grupo("nuvem.g_ok", okL)}<p class="cla-alt nuvem-nenhum" hidden>${escT(tr("nuvem.nenhum"))}</p></div>`;
  }
  const pend = n ? n.circuitos.filter((c) => c.estado !== "igual").length : 0;
  const f = conta.fazendo, emLote = f && f.acao === "tudo" && f.n;
  // no Sincronizar tudo: "Enviando 3 de 24 · nome" e o que já foi; depois, o resumo
  const progresso = emLote ? `<p class="cla-alt" id="nuvem-progresso" aria-live="polite">${escT(tr(f.sub === "baixar" ? "nuvem.p_baixando" : "nuvem.p_enviando", { i: f.i, n: f.n, nome: f.nome }))}${f.parcial && resumoNuvem(f.parcial, true) ? ` · ${escT(resumoNuvem(f.parcial, true))}` : ""}</p>` : "";
  const resumo = conta.resumo ? `<p class="cla-alt" id="nuvem-resumo">${escT(resumoNuvem(conta.resumo))}</p>` : progresso;
  return `<section class="cla-ia nuvem-painel">${htmlAbasNuvem()}<h4>${escT(tr("nuvem.titulo"))} <small>${escT(n ? [pend ? tr("nuvem.pendentes", { n: pend }) : tr("nuvem.em_dia"), ultimaNuvem(n.ultima)].filter(Boolean).join(" · ") : "")}</small></h4>
    <p class="cla-espera">${escT(tr("nuvem.manual"))}</p>${corpo}${n && Array.isArray(n.fora) && n.fora.length ? `<p class="cla-alt" id="nuvem-fora">${escT(tr("nuvem.nomes_fora", { n: n.fora.length, nomes: n.fora.join(", ") }))}</p>` : ""}${resumo}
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
async function sincronizaTudo(quem) {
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
      await apiConta(`nuvem/${a}`, { nome: c.nome, conta: quem });
      (a === "enviar" ? r.enviados : r.baixados).push(c.nome);
      c.estado = "igual"; c.acoes = []; c.erro = null;   // a linha vira ✓ já (a lista inteira é lida de novo no fim)
    } catch (err) {
      const x = err.message;
      if (x === "conta_mudou" || x === "sem_conta") { err.parcial = r; throw err; }   // outra conta entrou (ou saiu) no meio: para aqui, com o que já foi
      if (x === "chave_invalida" || x === "rede" || x === "muitos_pedidos") { conta.aviso = tr("nuvem.falhou_em", { nome: c.nome, erro: nuvemErro(x) }); break; }
      if (x === "conflito" || x === "aberto") r.decidir.push(c.nome); else r.falhas.push({ nome: c.nome, erro: x });
    }
  }
  if (conta.quem !== quem) throw Object.assign(new Error("conta_mudou"), { parcial: r });
  return r;
}
async function acaoNuvem(acao, nome) {
  // cada pedido diz para qual conta esta lista foi lida (a da linha clicada, antes das perguntas): as ações valem pelo nome
  // do circuito, e outra conta (que entrou em outra aba, ou no meio) pode ter um com o mesmo nome. O servidor recusa
  // (conta_mudou) e a janela lê tudo de novo; trocou enquanto uma pergunta estava aberta: nada é pedido
  const quem = conta.quem, trocou = () => conta.quem !== quem;
  const avisaTroca = () => { conta.aviso = tr(conta.quem ? "nuvem.conta_mudou" : "nuvem.conta_saiu");   // (saiu: nenhuma conta agora)
  conta.desenhado = ""; desenhaJanelaConta(); };
  const c = conta.nuvem && conta.nuvem.circuitos.find((x) => x.nome === nome);
  if (acao === "apagar" && !(await confirma(escT(tr("nuvem.apagar_titulo", { nome })), escT(tr("nuvem.apagar_texto")), escT(tr("nuvem.apagar")), true))) return;
  if (acao === "baixar" && c && c.estado === "conflito"
      && !(await confirma(escT(tr("nuvem.baixar_conflito_titulo", { nome })), escT(tr("nuvem.baixar_conflito_texto", { nome })), escT(tr("nuvem.baixar_conflito"))))) return;   // não é apagar: a daqui vai para a lixeira do MaiSim (o vermelho é só para apagar e sair)
  // aberto no editor (Marcelo, 10/12: mudou no celular e o PC recusava, "feche e baixe de novo"): com o sim, fecha o circuito
  // pelo fechar do editor (que pergunta pelas mudanças não salvas, como ao abrir outro), baixa e abre de novo por cima, no
  // mesmo modo (editando ou não). Cancelado no meio: nada é baixado e o circuito fica como estava
  let reabre = null;
  // sobre outra página (sem o editor aqui): o editor abre com esta janela, e o Baixar é feito de lá
  if (acao === "baixar" && c && c.aberto && typeof VISTA_JANELA !== "undefined" && VISTA_JANELA) { vaiAoEditor(`/maisim/simu/?conta=1&no_editor=${encodeURIComponent(nome)}`); return; }
  if (acao === "baixar" && c && c.aberto && typeof fechaCircuito === "function") {
    if (!(await confirma(escT(tr("nuvem.aberto_titulo", { nome })), escT(tr("nuvem.aberto_texto")), escT(tr("nuvem.aberto_bt"))))) return;
    if (trocou()) return avisaTroca();
    reabre = { arq: $("sel-modelo").value, ligado: !!ed.ligado };
    await fechaCircuito();
    if (ed.abertoSel) { conta.aviso = tr("nuvem.aberto_cancelado", { nome }); conta.desenhado = ""; desenhaJanelaConta(); return; }
  }
  if (trocou()) { if (reabre && reabre.arq) await reabreNoEditor(reabre); return avisaTroca(); }
  let mudou = "", parcial = null;
  conta.fazendo = { acao, nome }; conta.aviso = ""; conta.resumo = null; desenhaJanelaConta();
  try { conta.resumo = acao === "tudo" ? await sincronizaTudo(quem) : await apiConta(`nuvem/${acao}`, { ...(nome ? { nome, conflito: acao === "baixar" && !!c && c.estado === "conflito" } : {}), conta: quem }); }
  catch (err) {
    mudou = ["conta_mudou", "sem_conta"].includes(err.message) ? err.message : ""; parcial = err.parcial || null;
    conta.aviso = mudou ? "" : nome ? tr("nuvem.falhou_em", { nome, erro: nuvemErro(err.message) }) : nuvemErro(err.message);
  }
  conta.fazendo = null; conta.parar = false;
  if (reabre && reabre.arq) await reabreNoEditor(reabre);   // (também se o Baixar falhou: o circuito volta a ficar aberto)
  if (mudou) {                                            // outra conta entrou (ou a conta saiu): o aviso diz o que já tinha ido
    conta.nuvem = null; conta.resumo = null;
    await atualizaConta(true);                            // (a conta de agora; a lista dela vem com o redesenho)
    const feito = parcial ? resumoNuvem(parcial, true) : "", k = conta.quem ? "nuvem.conta_mudou" : "nuvem.conta_saiu";   // (pela conta de agora: a saída em outra aba chega como conta_mudou)
    conta.aviso = feito && (parcial.enviados.length || parcial.baixados.length) ? tr(`${k}_parcial`, { feito, conta: quem }) : tr(k);
    conta.desenhado = ""; desenhaJanelaConta();
    return;
  }
  if (conta.aviso === nuvemErro("chave_invalida")) { conta.nuvem = null; return atualizaConta(); }
  await leNuvem();
  atualizaConta(true);                                    // o espaço usado mudou
}

// abre de novo no editor o circuito que o Baixar fechou: a versão que está agora no disco (a nova, se baixou)
async function reabreNoEditor({ arq, ligado }) {
  try {
    await recarregaModelos(arq); $("sel-modelo").value = arq; mostraModelo();
    if (ligado) await liga(true); else await carrega(arq);
  } catch (err) { msg(err.message, "erro"); }
}

// ------------------------------------------------------------ Compartilhados comigo (simu/nuvem_compartilhados.py)
// cada circuito na sua pasta (pelo id), fora dos seus: Abrir desce a versão nova e abre no editor. Pode editar: Enviar para
// o dono (no PC é manual, como os seus) e, num conflito, as três escolhas. Tirado o acesso: a cópia daqui fica
async function apiNuvemComp(acao, corpo) {
  const r = await pedeLocal(`nuvem/compartilhados${acao ? "/" + acao : ""}`, corpo ? { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(corpo) } : {});
  const j = await r.json().catch(() => null);
  if (!r.ok || !j) throw new Error((j && j.erro) || r.statusText);
  return j;
}
async function leComp() {
  conta.compLendo = true; desenhaJanelaConta();
  const quem = conta.quem;
  let outra = false;                                     // a lista de outra conta, que entrou em outra aba: não vale (como em leNuvem)
  try {
    const r = await apiNuvemComp("");
    outra = !!r.conta && !mesmaConta(r.conta, quem);
    if (conta.quem === quem && !outra) { conta.comp = r; conta.compFalha = ""; conta.conferiuComp = false; }
  } catch (err) { if (conta.quem === quem) conta.compFalha = err.message; }
  conta.compLendo = false;
  if (outra) {
    if (!conta.conferiuComp) { conta.conferiuComp = true; return atualizaConta(true); }
    conta.compFalha = "conta_mudou";
  }
  desenhaJanelaConta();
}
const COMP_ICONE = { igual: "✓", so_la: "↓", mudou_la: "↓", mudou_aqui: "↑", conflito: "⇅", so_aqui: "!", fora: "·" };
function htmlComp() {
  const n = conta.comp, ocupado = !!conta.fazendo || conta.compLendo;
  let corpo;
  if (!n) corpo = conta.compFalha ? `<p class="cla-erro">${escT(typeof compErro === "function" ? compErro(conta.compFalha) : nuvemErro(conta.compFalha))}</p><div class="cla-bts"><button id="comp-ler">${escT(tr("nuvem.tentar"))}</button></div>`
    : `<p class="cla-espera">${escT(tr("nuvem.comp_lendo"))}</p>`;
  else if (!n.circuitos.length) corpo = `<p class="cla-alt">${escT(tr("nuvem.comp_vazio"))}</p>`;
  else {
    const linha = (c) => {
      const bt = (a, t, cls = "") => `<button class="cla-mini${cls}" data-comp="${a}" data-id="${escT(c.id)}"${ocupado ? " disabled" : ""}>${escT(t)}</button>`;
      const bts = [c.estado === "mudou_aqui" && c.papel === "editar" ? bt("enviar", tr("nuvem.comp_enviar"), " primario") : "",
        c.estado === "conflito" ? bt("resolver", tr("nuvem.comp_resolver"), " primario") : "",
        bt("abrir", tr("nuvem.comp_abrir")), c.estado === "so_aqui" ? bt("remover", tr("nuvem.comp_remover"), " perigo") : ""].join("");
      const fazendo = conta.fazendo && conta.fazendo.id === c.id;
      const det = fazendo ? tr("nuvem.fazendo") : [tr("nuvem.comp_de", { dono: c.dono || "?" }), tr(c.papel === "editar" ? "nuvem.comp_pode_editar" : "nuvem.comp_pode_ver"), tr(`nuvem.comp_st_${c.estado}`),
        c.aberto ? tr("nuvem.comp_aberto") : ""].filter(Boolean).join(" · ");
      return `<div class="nuvem-item st-${escT(c.estado)}${fazendo ? " vez" : ""}" role="listitem" data-busca="${escT(c.nome.toLowerCase())}"><span class="nuvem-ic" aria-hidden="true">${COMP_ICONE[c.estado] || ""}</span>
        <span class="nuvem-nome"><b>${escT(c.nome)}</b><small>${escT(det)}</small></span><span class="nuvem-bts">${bts}</span></div>`; };
    const l = n.circuitos.slice().sort((a, b) => a.nome.localeCompare(b.nome, undefined, { sensitivity: "base" }));
    corpo = `<div class="nuvem-lista" role="list">${l.map(linha).join("")}</div>`;
  }
  return `<p class="cla-espera">${escT(tr(n && n.fora ? "nuvem.comp_fora" : "nuvem.comp_manual"))}</p>${corpo}
    ${conta.aviso ? `<p class="cla-erro" id="nuvem-aviso">${escT(conta.aviso)}</p>` : ""}
    ${n ? `<div class="cla-bts"><button id="comp-ler"${ocupado ? " disabled" : ""}>${escT(tr("nuvem.atualizar"))}</button></div>` : ""}`;
}
async function acaoComp(acao, id) {
  const c = conta.comp && conta.comp.circuitos.find((x) => x.id === id); if (!c) return;
  if (acao === "remover" && !(await confirma(escT(tr("nuvem.comp_remover_titulo", { nome: c.nome })), escT(tr("nuvem.comp_remover_texto")), escT(tr("nuvem.comp_remover")), true))) return;
  if (acao === "abrir" && typeof VISTA_JANELA !== "undefined" && VISTA_JANELA) {   // sobre outra página: desce aqui e a página vai ao editor
    conta.fazendo = { acao, id }; conta.aviso = ""; desenhaJanelaConta();
    // (a versão nova esperando o editor fechar este circuito: o editor diz, como no Abrir de lá)
    try { const r = await apiNuvemComp("abrir", { id }); vaiAoEditor(`/maisim/simu/?modelo=${encodeURIComponent(r.arq)}${r.espera ? "&espera=1" : ""}`); }
    catch (err) { conta.fazendo = null; conta.aviso = tr("nuvem.falhou_em", { nome: c.nome, erro: typeof compErro === "function" ? compErro(err.message) : nuvemErro(err.message) }); desenhaJanelaConta(); }
    return;
  }
  if (acao === "abrir") {                                // a versão nova desce (se aqui nada mudou) e o editor abre
    fechaJanelaConta();
    if (typeof abreCompartilhado === "function") await abreCompartilhado(id);
    return;
  }
  if (acao === "resolver") {                             // o conflito: as três escolhas (as que trocam o aberto, pelo editor)
    const r = await modal({ titulo: escT(tr("simu.comp_conflito_titulo")), texto: escT(tr("simu.comp_conflito_texto", { dono: c.dono })), largo: true,
      ok: escT(tr("simu.comp_minha")), cancelar: escT(tr("simu.comp_depois")),
      extra: [{ rotulo: escT(tr("simu.comp_duas")), valor: "duas" }, { rotulo: escT(tr("simu.comp_nuvem")), valor: "nuvem" }] });
    if (!r) return;
    const escolha = r._botao || "minha";
    if (c.aberto && escolha !== "minha" && typeof VISTA_JANELA !== "undefined" && VISTA_JANELA) { vaiAoEditor(`/maisim/simu/?conta=1&no_editor=${encodeURIComponent(c.nome)}`); return; }   // aberto no editor: lá
    if (c.aberto && escolha !== "minha" && typeof resolveCompartilhado === "function") { fechaJanelaConta(); await resolveCompartilhado(id, escolha, c.dono); return; }
    acao = "resolver"; c.escolha = escolha;
  }
  conta.fazendo = { acao, id }; conta.aviso = ""; desenhaJanelaConta();
  let codigo = "";
  try {
    const j = await apiNuvemComp(acao, acao === "resolver" ? { id, escolha: c.escolha } : { id });
    if (acao === "resolver" && j.copia && typeof msg === "function") msg(tr("simu.comp_resolvido_duas", { copia: j.copia.split(/[\\/]/).pop().replace(/\.ipes$/, "") }), "ok");
  } catch (err) {
    codigo = err.message;
    const erro = typeof compErro === "function" ? compErro(codigo) : nuvemErro(codigo);   // (o simu.js: os erros dos compartilhados)
    conta.aviso = codigo === "conflito" ? tr("nuvem.comp_conflito_agora", { nome: c.nome }) : tr("nuvem.falhou_em", { nome: c.nome, erro });
  }
  conta.fazendo = null;
  if (codigo === "chave_invalida") { conta.comp = null; return atualizaConta(); }   // desconectado: a janela volta ao login
  await leComp();
}

function fechaJanelaConta() {
  const estava = !!conta.janela;
  if (conta.janela) { conta.janela.remove(); conta.janela = null; }
  conta.desenhado = ""; conta.nuvem = null; conta.nuvemFalha = ""; conta.aviso = ""; conta.resumo = null;
  conta.comp = null; conta.compFalha = "";
  removeEventListener("keydown", teclaJanelaConta, true);
  if (estava && typeof janelaFechou === "function") janelaFechou("conta");   // sobre outra página: o quadro sai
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
  // a conta trocou em outra aba (o maisim-conta que botaoConta grava lá): o botão e a janela passam para a de agora (com
  // esta aba escondida, quando ela voltar)
  let mudouFora = false;
  addEventListener("storage", (ev) => { if (ev.key === "maisim-conta") { if (document.hidden) mudouFora = true; else atualizaConta(); } });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && mudouFora) { mudouFora = false; atualizaConta(); } });
  maisimI18n.aoMudar(() => { botaoConta(); conta.desenhado = ""; desenhaJanelaConta(); });
})();
