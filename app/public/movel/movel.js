// O MaiSim no celular (/movel.html): a casca de abas. O desenho, o controle e a IA são o próprio editor do simu num iframe
// (/maisim/simu/?movel=1, que mostra só o que a aba pede), e o scope é o próprio scope (/maisim/scope/?movel=1): as mesmas
// rotas, os mesmos circuitos e rodadas do PC (o que se salva aqui abre lá). A casca guarda só a aba e o circuito aberto; os
// arquivos ficam no servidor do MaiSim (um dia, talvez, na nuvem). Nada aqui dá foco sozinho: o teclado só sobe com um toque.
(() => {
  const $ = (id) => document.getElementById(id), tr = maisimI18n.tr, escH = maisimI18n.escH;
  const est = { tab: "inicio", arq: null, n: 0, vivo: false, camadas: [], modelos: [] };
  const fSimu = $("f-simu"), fScope = $("f-scope");
  const pedeSimu = (m) => { try { fSimu.contentWindow.postMessage(m, location.origin); } catch (e) { /* ainda abrindo */ } };
  const ler = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const grava = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* só nesta sessão */ } };

  // ── avisos e gavetas (uma de cada vez) ──
  let avisoT = 0;
  function aviso(txt, bt, acao, ms) {
    $("aviso-tx").textContent = txt; $("aviso-bt").textContent = bt || ""; $("aviso-bt").hidden = !bt; $("aviso").classList.remove("erro");
    $("aviso-bt").onclick = () => { $("aviso").classList.remove("on"); if (acao) acao(); };
    $("aviso").classList.add("on"); clearTimeout(avisoT); avisoT = setTimeout(() => $("aviso").classList.remove("on"), ms || 4000);
  }
  function gaveta(tit, sub, ...corpo) { $("g-tit").textContent = tit; $("g-sub").textContent = sub || ""; $("g-corpo").replaceChildren(...corpo); $("g-corpo").scrollTop = 0;
    $("gaveta").classList.add("on"); $("scrim").classList.add("on"); $("aviso").classList.remove("on"); }
  function fecha() { $("gaveta").classList.remove("on"); $("scrim").classList.remove("on"); }
  $("scrim").onclick = fecha; $("g-fechar").onclick = fecha;
  const el = (tag, attrs, ...filhos) => { const e = document.createElement(tag); for (const k in attrs || {}) { if (k === "onclick") e.onclick = attrs[k]; else if (k === "html") e.innerHTML = attrs[k]; else e.setAttribute(k, attrs[k]); }
    e.append(...filhos.filter((f) => f != null)); return e; };
  const IC = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">${d}</svg>`;
  const item = (icone, rot, acao) => { const b = el("button", { type: "button", html: IC(icone) }, rot); b.onclick = () => { fecha(); acao(); }; return b; };

  // ── tema (a mesma chave do desktop) e idioma (o maisim-i18n: os iframes acompanham pelo storage) ──
  function aplicaTema() {
    const t = ler("maisim-tema") || "sistema", escuro = t === "escuro" || (t === "sistema" && matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.tema = escuro ? "escuro" : "claro";
    const m = document.querySelector('meta[name="theme-color"]'); if (m) m.content = m.dataset[escuro ? "escuro" : "claro"];
    document.querySelectorAll("[data-tema]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tema === t)));
  }
  document.querySelectorAll("#seg-tema [data-tema]").forEach((b) => b.onclick = () => { grava("maisim-tema", b.dataset.tema); aplicaTema();
    for (const f of [fSimu, fScope]) if (f.getAttribute("src")) try { f.contentWindow.location.reload(); } catch (e) { /* ok */ } });   // os iframes leem o tema ao abrir
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", aplicaTema);
  const marcaLingua = () => document.querySelectorAll("[data-lingua]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lingua === maisimI18n.lingua())));
  document.querySelectorAll("[data-lingua]").forEach((b) => b.onclick = () => maisimI18n.muda(b.dataset.lingua));
  maisimI18n.aoMudar(() => { marcaLingua(); listaModelos(); if (est.comp) listaComp(); topo(); pintaVersao(); });

  // ── o Início: os circuitos do servidor (os seus e os exemplos), como na tela inicial do PC ──
  const nomeDe = (arq) => (arq || "").split("/").pop().replace(/\.ipes$/, "");
  const quando = (s) => { const d = Date.now() / 1000 - s; return d < 3600 ? maisimI18n.hora(s * 1000) : maisimI18n.data(s * 1000, { day: "2-digit", month: "2-digit" }); };
  // no celular, o simulador leva uns segundos a mais que a página para ligar: enquanto ele não responde, a lista diz isso e a
  // página tenta de novo (sem isto, na primeira abertura os exemplos ficavam vazios até alguém trocar de aba)
  let vezMod = 0;
  async function carregaModelos() {
    const minha = ++vezMod; let esperou = false;
    for (;;) {
      try { const r = await fetch("/maisim/simu/modelos"); if (!r.ok) throw new Error(r.status); const l = await r.json(); if (minha !== vezMod) return; est.modelos = l; break; }
      catch (e) { if (minha !== vezMod) return; esperou = est.ligando = true; listaModelos(); await new Promise((f) => setTimeout(f, 1000)); if (minha !== vezMod) return; }
    }
    est.ligando = false; listaModelos(); carregaComp();
    if (esperou) { carregaVersao(); carregaAberto(); }     // (também perguntaram cedo demais)
  }
  // Compartilhados comigo: os circuitos que outras pessoas compartilharam com a sua conta (o grupo só aparece se houver).
  // Abrir traz a versão mais nova para a pasta dele (fora dos seus) e abre no editor
  est.comp = [];
  let vezComp = 0;                                       // a resposta de uma leitura de antes (a conta de antes) chega depois: não vale
  async function carregaComp() {
    const minha = ++vezComp; let comp = [];
    try { const j = await (await fetch("/maisim/simu/nuvem/compartilhados")).json(); comp = j && j.disponivel && Array.isArray(j.circuitos) ? j.circuitos : []; }
    catch (e) { comp = []; }
    if (minha !== vezComp) return;
    est.comp = comp; listaComp();
  }
  // a conta MaiSim trocou em outra aba (o simu avisa: maisim-conta): os compartilhados são os da conta de agora
  window.addEventListener("storage", (e) => { if (e.key === "maisim-conta") carregaComp(); });
  function listaComp() {
    const q = $("busca").value.trim().toLowerCase(), l = est.comp.filter((c) => !q || c.nome.toLowerCase().includes(q));
    $("g-comp").hidden = !est.comp.length;
    $("l-comp").replaceChildren(...l.map((c) => { const b = el("button", { class: "linha", type: "button", html: `<span class="ic">${IC('<circle cx="9" cy="8" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M3 19c.6-3 3-5 6-5s5.4 2 6 5M15 14.5c2.5 0 4.6 1.6 5 4.5"/>')}</span>` },
      el("span", { class: "tx" }, el("b", null, c.nome), el("span", null, `${tr("mv.comp_de", { dono: c.dono || "?" })} · ${tr(c.papel === "editar" ? "mv.comp_editar" : "mv.comp_ver")}`)));
      b.onclick = () => abreComp(c, b); return b; }));
  }
  async function abreComp(c, b) {
    b.disabled = true;
    try { const r = await fetch("/maisim/simu/nuvem/compartilhados/abrir", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify({ id: c.id }) });
      const j = await r.json(); if (!r.ok || j.erro) throw new Error(j.erro || r.status);
      await carregaModelos(); abre(j.arq);
    } catch (e) { aviso(tr("mv.comp_erro", { erro: maisimI18n.tem(`mv.comp_erro_${e.message}`) ? tr(`mv.comp_erro_${e.message}`) : e.message }), null, null, 6000); }
    b.disabled = false;
  }
  function listaModelos() {
    const q = $("busca").value.trim().toLowerCase(), ok = (m) => !q || m.arq.toLowerCase().includes(q);
    const meus = est.modelos.filter((m) => m.id_grupo !== "exemplos" && m.id_grupo !== "compartilhados" && ok(m)).sort((a, b) => (b.aberto_em || b.alterado || 0) - (a.aberto_em || a.alterado || 0));
    const ex = est.modelos.filter((m) => m.id_grupo === "exemplos" && ok(m));
    const linha = (m, icone) => { const b = el("button", { class: "linha", type: "button", html: `<span class="ic">${IC(icone)}</span>` },
      el("span", { class: "tx" }, el("b", null, nomeDe(m.arq)), el("span", null, m.grupo && m.id_grupo !== "exemplos" ? `${m.grupo} · ${tr("mv.alterado", { quando: quando(m.alterado) })}` : tr("mv.alterado", { quando: quando(m.alterado) }))));
      b.onclick = () => abre(m.arq); return b; };
    $("l-meus").replaceChildren(...(meus.length ? meus.map((m) => linha(m, '<path d="M3 12h4l2-6 4 12 2-6h6"/>')) : [el("div", { class: "vazio-lista" }, tr(est.ligando ? "mv.ligando" : "mv.nenhum"))]));
    $("l-exemplos").replaceChildren(...(est.ligando && !ex.length ? [el("div", { class: "vazio-lista" }, tr("mv.ligando"))] : ex.map((m) => linha(m, '<path d="M4 6h6l3 4h7M4 18h16M13 10v8"/>'))));
  }
  $("busca").oninput = () => { listaModelos(); listaComp(); };
  // importar um .msd (o mesmo caminho da tela inicial do PC): a prévia, e grava tudo o que veio (com outro nome, se já existe)
  $("imp-msd").onclick = () => { $("arq-msd").value = ""; $("arq-msd").click(); };
  $("arq-msd").onchange = async () => {
    const arq = $("arq-msd").files && $("arq-msd").files[0]; if (!arq) return;
    aviso(tr("mv.msd_lendo"));
    try {
      let r = await fetch("/maisim/simu/msd/ver", { method: "POST", headers: { "Content-Type": "application/octet-stream", "X-MaiSim": "1" }, body: arq });
      const pv = await r.json(); if (!r.ok || pv.erro) throw new Error(pv.erro || r.status);
      r = await fetch("/maisim/simu/msd/importar", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" },
        body: JSON.stringify({ token: pv.token, nome: pv.conflito ? pv.sugerido : pv.circuito, rodadas: pv.rodadas.map((x) => x.pasta), substituir: false }) });
      const j = await r.json(); if (!r.ok || j.erro) throw new Error(j.erro || r.status);
      await carregaModelos(); aviso(tr("mv.msd_ok", { nome: j.nome }), tr("mv.abrir"), () => abre(j.arq), 6000);
    } catch (e) { aviso(tr("mv.msd_erro", { erro: e.message }), null, null, 6000); }
  };

  // ── a versão e o Atualizar (o mesmo do trilho do PC: /maisim/simu/atualizacao; no Android, a pasta do ARM): baixa, troca o
  //    programa e o MaiSim reinicia sozinho; quando a versão nova responde, a página recarrega ──
  let ATU = null, acomp = 0;
  const tipoNome = (t) => tr("mv.tipo_" + (["windows", "loja", "appimage", "pasta", "fonte", "online"].includes(t) ? t : "fonte"));
  async function carregaVersao() {
    try { ATU = await (await fetch("/maisim/simu/atualizacao", { cache: "no-store" })).json(); } catch (e) { return; }
    pintaVersao(); if (ATU.aplicando && ATU.aplicando.fase !== "erro") acompanhaAtu();
  }
  // antes da primeira conferência (uns 5 s depois de o MaiSim abrir, mais a resposta do GitHub): lê de novo a cada 2 s, por até
  // 1 min, para a linha mudar sozinha quando ela terminar (sem isso, ficava o "conferindo…" até a próxima volta ao Início)
  let releAtu = 0, releVezes = 0;
  function releDepois() {
    if (releAtu || ["online", "loja"].includes(ATU.tipo) || releVezes >= 30) return;
    releVezes++; releAtu = setTimeout(() => { releAtu = 0; carregaVersao(); }, 2000);
  }
  function pintaVersao() {
    if (!ATU) return; const n = ATU.nova, ap = ATU.aplicando, soGit = ATU.tipo === "fonte" && !ATU.git;
    let s, bt = null;
    if (ap && ap.fase === "erro") s = tr("mv.atu_erro", { erro: ap.erro || "" });
    else if (ap && ap.fase === "baixando") s = tr("mv.atu_baixando", { versao: ap.versao, pct: ap.total ? `${Math.min(100, Math.round(100 * ap.feito / ap.total))}%` : "" });
    else if (ap) s = tr("mv.atu_instalando", { versao: ap.versao });
    else if (n) { s = tr("mv.atu_nova", { versao: n.versao }) + (soGit ? " · git pull" : ""); if (!soGit) bt = tr("mv.atualizar"); }
    else if (!ATU.verificado && !ATU.sem_rede && ATU.sozinho === false) s = tr("mv.atu_desligada");   // só o Conferir pergunta ao GitHub
    else if (!ATU.verificado && !ATU.sem_rede) { s = tr("mv.atu_conferindo"); releDepois(); }   // o MaiSim acabou de abrir: ainda não conferiu
    else s = ATU.sem_rede ? tr("mv.atu_sem_rede") : tr("mv.atu_em_dia");
    const online = ATU.tipo === "online";              // o MaiSim online: a versão é a da plataforma (sem Atualizar nem canal)
    const deFora = online || ATU.tipo === "loja";      // (a da loja, a Microsoft Store atualiza)
    if (deFora) s = tr(online ? "mv.atu_online" : "mv.atu_loja");
    $("atu-v").textContent = `MaiSim ${ATU.versao}`; $("atu-s").textContent = `${tipoNome(ATU.tipo)} · ${s}`;
    const b = $("atu-bt"); b.hidden = false; b.disabled = !!(ap && ap.fase !== "erro");
    b.textContent = bt || tr("mv.verificar"); b.dataset.acao = bt ? "aplicar" : "verificar"; b.classList.toggle("pri", !!bt);
    if (deFora) b.hidden = true;
    if (online) { document.title = "MaiSim online"; topo(); }   // (o nome no topo: "MaiSim · Online")
    $("conta-bt").hidden = online;                      // no online a conta é a do maisim.io
    const cd = $("contas-d"); cd.dataset.tr = online ? "mv.d_contas_online" : "mv.d_contas"; cd.textContent = tr(cd.dataset.tr);   // (o Cursor não existe no online)
    $("atu-canal").hidden = soGit || deFora; $("atu-canal-bt").setAttribute("aria-checked", String(ATU.canal === "teste"));
    $("atu-sozinho").hidden = deFora; $("atu-sozinho-bt").setAttribute("aria-checked", String(ATU.sozinho !== false));
  }
  // a procura sozinha (a mesma caixa da janela do PC e do instalador): desligada, só o Conferir pergunta ao GitHub
  $("atu-sozinho-bt").onclick = async () => {
    const ch = $("atu-sozinho-bt"), sozinho = ch.getAttribute("aria-checked") !== "true"; ch.disabled = true;
    try { const j = await (await fetch("/maisim/simu/atualizacao/sozinho", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify({ sozinho }) })).json();
      if (j && j.versao) ATU = j; } catch (e) { /* fica */ }
    ch.disabled = false; pintaVersao();
  };
  // o canal (o mesmo da janela do PC): as versões de teste (-rc) ou só as estáveis; a escolha já refaz a "há a …"
  $("atu-canal-bt").onclick = async () => {
    const ch = $("atu-canal-bt"), canal = ch.getAttribute("aria-checked") === "true" ? "estavel" : "teste"; ch.disabled = true;
    try { const j = await (await fetch("/maisim/simu/atualizacao/canal", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify({ canal }) })).json();
      if (j && j.versao) ATU = j; } catch (e) { /* fica */ }
    ch.disabled = false; pintaVersao();
  };
  $("atu-bt").onclick = async () => {
    const b = $("atu-bt"); b.disabled = true;
    try { const j = await (await fetch(`/maisim/simu/atualizacao/${b.dataset.acao}`, { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: "{}" })).json();
      if (j && j.versao) ATU = j; if (j && j.erro) { ATU = { ...ATU, aplicando: { fase: "erro", erro: j.erro } }; carregaAberto(); } } catch (e) { /* fica */ }   // (recusou por algo sem salvar: o cartão do aberto)
    pintaVersao(); if (ATU && ATU.aplicando && ATU.aplicando.fase !== "erro") acompanhaAtu();
  };
  function acompanhaAtu() {
    if (acomp) return; const de = ATU.versao + (ATU.commit || "");
    acomp = setInterval(async () => {
      try { const e = await (await fetch("/maisim/simu/atualizacao", { cache: "no-store" })).json();
        if (e.versao + (e.commit || "") !== de) { location.reload(); return; }   // a versão nova no ar
        ATU = e; pintaVersao(); if (!e.aplicando || e.aplicando.fase === "erro") { clearInterval(acomp); acomp = 0; }
      } catch (err) { /* desligado para atualizar: espera voltar */ }
    }, 1000);
  }

  // ── o circuito aberto no servidor (o editor guarda um, às vezes sem salvar, mesmo com o app fechado): no topo do Início,
  //    para continuar nele (e salvar: o Atualizar recusa com algo sem salvar, e sem isto o celular não tinha como achá-lo) ──
  async function carregaAberto() {
    let p = null;
    try { p = await (await fetch("/maisim/simu/editor/pendente", { cache: "no-store" })).json();
      const a = await (await fetch("/maisim/simu/editor/aberto", { cache: "no-store" })).json(); if (a.fechado) p = null; } catch (e) { p = null; }
    const arq = p && p.arquivo, rascunho = !!p && !arq && !!p.pendente;   // um circuito novo, ainda sem arquivo, com mudanças (Codex, #207)
    $("g-aberto").hidden = rascunho ? false : !arq || (arq === est.arq && !p.pendente);
    if (!arq && !rascunho) return;
    $("aberto-n").textContent = rascunho ? tr("mv.novo_sem_nome") : nomeDe(arq);
    $("aberto-s").textContent = p.pendente ? tr("mv.aberto_sujo", { motivo: p.motivo || "" }) : tr("mv.aberto_ok");
    $("aberto-bt").onclick = () => abre(rascunho ? "" : arq);
  }
  // ── abrir um circuito: o editor (no iframe) abre e liga a edição; as abas do circuito acendem ──
  function abre(arq, gravacao) {                         // gravacao: o circuito dela, como um novo ("Abrir o circuito desta simulação", no Scope)
    est.arq = arq; est.nome = ""; est.n = null; est.painel = est.janela = false; $("titulo").textContent = nomeDe(arq);   // o editor novo começa sem painel nem janela $("sub").textContent = tr("mv.sub_abrindo");
    est.scope = null; est.aoVivo = false; fScope.src = "about:blank";   // o scope do circuito anterior não fica (a aba Scope acha a rodada deste)
    document.querySelectorAll('.aba[data-tab="circuito"], .aba[data-tab="controle"], .aba[data-tab="ia"]').forEach((b) => { b.disabled = false; });
    // (null: um circuito novo, que o editor pede o nome; "": o novo sem nome que o servidor já tem, como está)
    fSimu.src = arq ? `/maisim/simu/?movel=1&modelo=${encodeURIComponent(arq)}` : arq === "" ? "/maisim/simu/?movel=1&continua=1" : "/maisim/simu/?movel=1&novo=1" + (gravacao ? `&gravacao=${encodeURIComponent(gravacao)}` : ""); aba("circuito");
  }
  function topo() {
    const com = !!est.arq, t = est.tab;
    $("rodar").hidden = $("run").hidden = !com || t === "inicio"; $("mais").hidden = !com || !["circuito", "controle", "ia"].includes(t);
    const marca = ATU && ATU.tipo === "online" ? "MaiSim · Online" : "MaiSim · Android";   // (nomes, não se traduzem)
    $("titulo").textContent = t === "inicio" || !com ? marca : est.nome || nomeDe(est.arq);
    if (!est.vivo) $("sub").textContent = t === "inicio" || !com ? tr("mv.sub_inicio") : est.n == null ? tr("mv.sub_abrindo") : est.n === 1 ? tr("mv.sub_edit1") : est.n ? tr("mv.sub_edit", { n: est.n }) : tr("mv.sub_vazio");   // (null: abrindo; 0: a folha em branco de um novo)
  }
  function aba(t) {
    est.tab = t; fecha();
    document.querySelectorAll(".aba").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === t)));
    $("t-inicio").hidden = t !== "inicio"; $("t-simu").hidden = !["circuito", "controle", "ia"].includes(t); $("t-scope").hidden = t !== "scope";
    $("paleta").hidden = t !== "circuito" || est.painel || est.janela;
    if (["circuito", "controle", "ia"].includes(t)) pedeSimu({ cmd: "vista", vista: t });
    if (t === "scope") { $("aviso").classList.remove("on"); mostraScope(); }   // (o "Rodada pronta · Ver scope" cobria o próprio scope)
    if (t === "inicio") { carregaModelos(); carregaVersao(); carregaAberto(); }
    topo();
  }
  document.querySelectorAll(".aba").forEach((b) => b.onclick = () => aba(b.dataset.tab));
  $("nome").onclick = () => aba("inicio");
  $("paleta").onclick = () => pedeSimu({ cmd: "paleta" });
  // + Novo circuito: com algo sem salvar no servidor, pergunta aqui ANTES (abrir para salvar, ou descartar: como no PC, o que não
  // foi salvo se perde; o Desfazer só traz o desenho, não o controle nem as cores — Codex, #209); senão o editor mostrava o
  // circuito de antes atrás da pergunta do nome e, cancelando, ficava nele
  $("novo-bt").onclick = async () => {
    let p = null; try { p = await (await fetch("/maisim/simu/editor/pendente", { cache: "no-store" })).json(); } catch (e) { /* segue */ }
    if (!p || !p.pendente) { abre(null); return; }
    const nome = p.arquivo ? nomeDe(p.arquivo) : tr("mv.novo_sem_nome");
    gaveta(tr("mv.novo"), tr("mv.novo_pendente", { nome, motivo: p.motivo || "" }), el("div", { class: "menu-lista" },
      item('<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>', tr("mv.novo_abrir", { nome }), () => abre(p.arquivo || "")),
      item('<path d="M12 5v14M5 12h14"/>', tr("mv.novo_descartar"), async () => {
        try { const r = await fetch("/maisim/simu/editor/novo", { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify({ modo: "descartar" }) });
          if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erro || r.status); } catch (e) { aviso(String(e.message || e)); $("aviso").classList.add("erro"); return; }
        abre(null); })));
  };
  // a conta MaiSim e o painel Nuvem: a mesma janela do PC, aberta dentro do editor (no online a conta é a do maisim.io: sem o botão)
  $("conta-bt").onclick = () => { if (!fSimu.getAttribute("src")) fSimu.src = "/maisim/simu/?movel=1"; est.querConta = true; aba("circuito"); pedeSimu({ cmd: "conta" }); };
  $("contas").onclick = () => { if (!fSimu.getAttribute("src")) fSimu.src = "/maisim/simu/?movel=1"; est.querContas = true; aba("circuito"); pedeSimu({ cmd: "contas" }); };

  // a aba Scope: a rodada do circuito aberto; aberto e sem nenhuma, só o aviso (o scope sem rodada se liga à rodada ao vivo do
  // servidor, que pode ser de outro circuito); sem circuito aberto, o scope geral (a rodada ao vivo)
  function mostraScope() {
    const vazio = !!est.arq && !est.scope; $("scope-vazio").hidden = !vazio; fScope.hidden = vazio;
    const u = vazio ? "about:blank" : est.scope || "/maisim/scope/?movel=1";
    if (fScope.getAttribute("src") !== u) fScope.src = u;
  }
  // a última rodada gravada do circuito aberto (nenhuma: o aviso, até rodar)
  async function ultimaDoCircuito(arq) {
    let u = null;
    try { const r = await (await fetch("/maisim/scope/rodadas")).json();
      const x = r.filter((y) => y.modelo && (y.modelo === arq || y.modelo.endsWith("/" + arq))).sort((a, b) => b.mtime - a.mtime)[0]; if (x) u = `/maisim/scope/?so=rodada&a=${encodeURIComponent(x.arq)}&movel=1`; } catch (e) { /* sem a lista: vazio */ }
    if (arq !== est.arq || est.scope) return;                 // outro circuito aberto (ou uma rodada nova) no meio
    est.scope = u; if (est.tab === "scope") mostraScope();
  }
  // ── o ▶ e o andamento (o editor conta pelo postMessage) ──
  $("rodar").onclick = () => pedeSimu({ cmd: est.vivo ? "parar" : "rodar" });
  $("run").onclick = () => { est.querRun = true; pedeSimu({ cmd: "run" }); };   // o Run (sem fim), ao lado do ▶: quem guarda é o editor
  const si = (v) => v >= 1 ? `${+v.toPrecision(3)} s` : v >= 1e-3 ? `${+(v * 1e3).toPrecision(3)} ms` : `${+(v * 1e6).toPrecision(3)} µs`;
  addEventListener("message", (ev) => {
    if (ev.origin === location.origin && ev.source === fScope.contentWindow) {
      const q = ev.data || {}; if (q.maisim === "scope" && q.tipo === "abrir_gravacao" && q.arq) abre(null, String(q.arq)); return; }
    if (ev.origin !== location.origin || ev.source !== fSimu.contentWindow) return; const m = ev.data || {};
    if (m.maisim !== "simu") return;
    if (m.tipo === "arquivo" && m.arq) { est.arq = m.arq; est.nome = m.nome || ""; topo(); }
    if (m.tipo === "msg" && m.texto) { aviso(m.texto, null, null, m.erro ? 7000 : 3500); $("aviso").classList.toggle("erro", !!m.erro); }   // os erros e o "salvo" do editor (o cabeçalho dele não aparece)
    if (m.tipo === "aba" && m.aba) aba(m.aba);
    if (m.tipo === "elementos") { est.n = m.n; if (!est.vivo) topo(); }   // peças postas ou tiradas: o "editando · N elementos" acompanha
    if (m.tipo === "fechado") {                                 // o circuito fechado (pelo ⋯): as abas dele apagam e volta ao Início
      est.arq = null; est.nome = ""; est.n = null; est.scope = null; fScope.src = "about:blank"; fSimu.src = "about:blank";
      document.querySelectorAll('.aba[data-tab="circuito"], .aba[data-tab="controle"], .aba[data-tab="ia"]').forEach((b) => { b.disabled = true; });
      aba("inicio"); aviso(tr("mv.fechado")); }                 // o editor pede outra aba (a IA, pelos botões do Controle)   // Salvar como… (ou outro aberto no editor): o arquivo de agora
    if (m.tipo === "run") {                                     // o Run ligado ou não (e travado, com a simulação andando)
      $("run").setAttribute("aria-pressed", String(m.on)); $("run").disabled = m.trava;
      if (est.querRun) { est.querRun = false; aviso(tr(m.on ? "mv.run_ligou" : "mv.run_desligou")); } }
    if (m.tipo === "painel") est.painel = m.on;
    if (m.tipo === "janela") est.janela = m.on;
    if (m.tipo === "painel" || m.tipo === "janela") $("paleta").hidden = est.painel || est.janela || est.tab !== "circuito";   // o + não cobre o painel nem a janela   // o painel ou a paleta abertos: o + sai da frente
    if (m.tipo === "scope") {                                   // a rodada ao vivo ou a que terminou agora
      est.scope = m.url + (m.url.includes("?") ? "&" : "?") + "movel=1"; mostraScope(); }
    if (m.tipo === "aberto" && !est.scope) ultimaDoCircuito(m.arq || est.arq);   // aberto: a última rodada DESTE circuito (o editor conta a do servidor, de qualquer um)
    if (m.tipo === "aberto") { est.n = m.elementos; est.camadas = m.camadas || []; if (m.arq) est.arq = m.arq; est.nome = m.nome || ""; if (est.querContas) { est.querContas = false; pedeSimu({ cmd: "contas" }); } if (est.querConta) { est.querConta = false; pedeSimu({ cmd: "conta" }); } topo(); }
    if (m.tipo === "rodada") {
      const vivo = ["preparando", "rodando", "pausada"].includes(m.estado), era = est.vivo; est.vivo = vivo;
      // aberto no meio de uma rodada deste circuito: a aba Scope é a dela, não a da última gravada (a de outro circuito não entra)
      const dele = !!est.arq && !!m.circuito && (m.circuito === est.arq || m.circuito.endsWith("/" + est.arq) || est.arq.endsWith("/" + m.circuito));
      if (!vivo) est.aoVivo = false; else if (dele && !est.aoVivo) { est.aoVivo = true; est.scope = "/maisim/scope/?so=rodada&movel=1"; mostraScope(); }
      $("prog").hidden = !vivo; $("rodar").classList.toggle("ativo", vivo); $("rodar").setAttribute("aria-label", tr(vivo ? "mv.a_parar" : "mv.a_rodar"));
      $("rodar").innerHTML = vivo ? '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>' : '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>';
      if (vivo && m.bancada) { $("progi").style.width = "100%"; $("sub").textContent = tr(m.estado === "pausada" ? "mv.sub_pausada" : "mv.sub_bancada", { a: si(m.t) }); }   // a bancada: sem fim, sem %
      else if (vivo && m.tfim) { $("progi").style.width = `${Math.min(100, 100 * m.t / m.tfim)}%`; $("sub").textContent = tr("mv.sub_sim", { a: si(m.t), b: si(m.tfim) }); }
      if (!vivo && era) { if (m.estado === "fim") $("sub").textContent = tr("mv.sub_fim", { n: m.amostras }); else topo();
        if (m.estado === "fim") {
          aviso(tr("mv.pronta", { n: m.amostras }), tr("mv.ver_scope"), () => aba("scope"), 6000); } }
    }
  });

  // ── o ⋯ do circuito: a ⚙, as variáveis $, as camadas, salvar, desfazer, exportar o .msd ──
  $("mais").onclick = () => gaveta(est.nome || nomeDe(est.arq), "", el("div", { class: "menu-lista" },
    item('<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>', tr("mv.m_sim"), () => { aba("circuito"); pedeSimu({ cmd: "parametros" }); }),
    item('<path d="M7 5h10M7 19h10M12 5v14"/>', tr("mv.m_vars"), () => { aba("circuito"); pedeSimu({ cmd: "globais" }); }),
    item('<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>', tr("mv.m_camadas"), camadas),
    item('<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>', tr("mv.m_ajustar"), () => { aba("circuito"); pedeSimu({ cmd: "ajustar" }); }),
    item('<path d="M5 4h11l3 3v13H5z"/><path d="M8 4v5h7V4M8 20v-6h8v6"/>', tr("mv.m_salvar"), () => pedeSimu({ cmd: "salvar" })),
    item('<path d="M5 4h11l3 3v13H5z"/><path d="M12 11v6M9 14h6"/>', tr("mv.m_salvar_como"), () => { aba("circuito"); pedeSimu({ cmd: "salvar_como" }); }),
    item('<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>', tr("mv.m_desfazer"), () => pedeSimu({ cmd: "desfazer" })),
    item('<path d="M12 15V4M7 9l5-5 5 5M5 20h14"/>', tr("mv.m_exportar"), exporta),
    item('<path d="M6 6l12 12M18 6 6 18"/>', tr("mv.m_fechar"), () => { aba("circuito"); pedeSimu({ cmd: "fechar" }); })));
  function camadas() {
    const nomes = { "bt-controle": "mv.cam_controle", "bt-rotulos": "mv.cam_rotulos", "bt-medicoes": "mv.cam_medicoes", "bt-corrente": "mv.cam_corrente" };
    const lista = el("div", { class: "cartoes" }, ...est.camadas.map((c) => { const ch = el("button", { class: "chave", type: "button", role: "switch", "aria-checked": String(c.on), "aria-label": tr(nomes[c.id]) });
      ch.onclick = () => { c.on = !c.on; ch.setAttribute("aria-checked", String(c.on)); pedeSimu({ cmd: "camada", id: c.id }); };
      return el("div", { class: "ajuste" }, el("span", { class: "rot" }, tr(nomes[c.id])), ch); }));
    gaveta(tr("mv.m_camadas"), est.nome || nomeDe(est.arq), lista);
  }
  // exportar: o .msd do circuito com as últimas rodadas dele (o navegador baixa: no Android, vai para os Downloads)
  async function exporta() {
    let pastas = [];
    try { const r = await (await fetch("/maisim/scope/rodadas")).json();
      pastas = r.filter((x) => x.pasta && x.modelo && (x.modelo === est.arq || x.modelo.endsWith("/" + est.arq))).sort((a, b) => b.mtime - a.mtime).slice(0, 3).map((x) => x.arq.split("/").slice(-2, -1)[0]); } catch (e) { /* só o circuito */ }
    location.href = `/maisim/simu/msd/exportar?arq=${encodeURIComponent(est.arq)}&rodadas=${encodeURIComponent(pastas.join(","))}`;
  }

  // ── o Voltar do celular (o app do Android pergunta aqui): fecha o que está por cima; do Scope, do Controle e da IA, vai ao
  // Circuito; dele, ao Início. No Início devolve false, e o app vai para trás. Antes o app andava no histórico, que é o dos quadros
  // (o editor e o Scope): o Scope ficava em branco, ou o editor voltava ao circuito anterior com o nome deste ──
  function fechaNoEditor() {                             // um diálogo, um painel de baixo, o Mover ou um subcircuito aberto no editor?
    let d; try { d = fSimu.contentDocument; } catch (e) { return false; }
    if (!d || !d.body) return false;
    const tem = (id) => { const x = d.getElementById(id); return !!x && !x.hidden; }, c = d.body.classList;
    const dialogo = [...d.querySelectorAll(".modal")].pop();
    if (dialogo) {                                       // (o Escape, que todos entendem; o que não fechou, pelo botão dele)
      dialogo.dispatchEvent(new fSimu.contentWindow.KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
      if (dialogo.isConnected) { const b = dialogo.querySelector(".m-cancela, .m-fechar"); if (b) b.click(); }
      return !dialogo.isConnected;
    }
    const alvo = c.contains("mv-paleta") ? "#paleta .mv-alca button" : c.contains("mv-props") ? "#props .mv-alca button" : tem("mv-faixa") ? "#mv-faixa button" : tem("mv-volta") ? "#mv-volta" : "";
    const b = alvo && d.querySelector(alvo); if (b) b.click();
    return !!b;
  }
  window.maisimVoltar = () => {
    if ($("gaveta").classList.contains("on")) { fecha(); return true; }
    if (est.tab === "inicio") return false;
    if (est.tab !== "scope" && fechaNoEditor()) return true;
    aba(est.tab === "circuito" || !est.arq ? "inicio" : "circuito"); return true;
  };

  aplicaTema(); marcaLingua(); maisimI18n.aplica(); carregaModelos(); aba("inicio");
})();
