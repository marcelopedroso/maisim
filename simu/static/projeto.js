// MaiSim / simu — a tela de projeto do controle (o botão "Projetar" da barra do código): a planta sai do circuito aberto ou é
// digitada; o compensador sai do cruzamento e da margem de fase, ou são os ganhos que já estão no painel; e o Bode, o lugar das
// raízes e o degrau são os da malha que roda, com a amostragem e o atraso. As contas são do servidor (simu/projeto_controle.py);
// aqui ficam os campos e o desenho.
// Os ganhos têm um dono só: os parâmetros do painel. A tela os lê de lá, refaz as curvas quando eles mudam (no painel, no código
// ou pela IA) e só os escreve no "Usar estes ganhos". As escolhas daqui (cruzamento, margem, planta digitada) ficam guardadas com
// o circuito, na chave "projeto" do controle.
const projeto = (() => {
  const st = { est: {}, r: null, k: 1, voando: false, dePe: null, plano: "s", vista: "bode", ve: "y", comp: null, compMsg: "", tentou: false, simulando: false, cursor: null, arrasta: null };
  const caixa = () => $("ctl-projeto"), q = (s) => caixa().querySelector(s), qq = (s) => [...caixa().querySelectorAll(s)];
  const dec = (v, n = 1) => (v == null || !isFinite(v) ? "–" : v.toLocaleString(maisimI18n.local(), { maximumFractionDigits: n, useGrouping: false }));
  const virgula = (s) => (dec(0.5) === "0,5" ? s.replace(".", ",") : s), un = (v, u, n = 4) => (u === "1/s" ? `${dec(+(+v).toPrecision(n), 6)} 1/s` : virgula(si(v, u, n)));   // (sem "m1/s": o ki não leva prefixo)
  const hz = (v) => un(v, "Hz", 3), seg = (v) => un(v, "s", 3);
  const TIPOS = ["pi", "type2", "type3", "pid"];
  // em cascata, os campos e os gráficos são os da malha à vista (est.malha); a interna guarda os números dela em est.interna
  const cas = () => st.est.cascata === true, digit = () => st.est.fonte === "digitada", naInt = () => cas() && st.est.malha === "interna", spec = () => (naInt() ? st.est.interna || {} : st.est);
  const unidS = () => ((st.r && st.r.planta && st.r.planta.unidade) || ""), vista = () => { const p = (st.r && st.r.planta) || {}; return p.vista || { saida: p.saida, unidade: p.unidade }; }, unid = () => vista().unidade || "";   // unidS: a da saída do circuito
  const nomesDig = () => [(st.est.interna || {}).saida || "i", st.est.saida || "y"];   // o que a pessoa chamou de medida interna e de saída, nas plantas digitadas
  const eixo = (nome, u) => (u ? tr("proj.eixo_y", { nome, u }) : nome);
  const refInt = (C) => `${C.letra}_ref`;                // o nome da referência da interna, no código e na tela

  // ---- os pedidos: um por vez, e o último que ficou esperando
  function pede(extra = {}) {
    const corpo = { ...st.est, k: st.k, ...extra };
    if (st.voando) { st.dePe = corpo; return; }
    st.voando = true; caixa().classList.add("pj-calculando");
    api("editor/controle/projeto", corpo).then((r) => {
      st.r = r;
      if (extra.sugerir && !r.erro) {
        const de = (x) => limpo({ tipo: x.tipo, fc: x.fc, pm: x.pm, fp: x.fp || null }), C = r.cascata; for (const k of DA_MALHA) delete st.est[k];
        Object.assign(st.est, { modo: "projeto" }, de(C ? C.externa : r)); if (C) st.est.interna = { ...soMedida(), ...de(C.interna) }; guarda();
      }
      desenha();
      if (!st.tentou && !r.erro) { st.tentou = true; compara(true); }
    }, (e) => { st.r = { ...(st.r || {}), erro: e.message }; desenha(); }).finally(() => {
      st.voando = false; caixa().classList.remove("pj-calculando");
      if (st.dePe) { const c = st.dePe; st.dePe = null; pede(c.sugerir ? { sugerir: true } : {}); }
    });
  }
  let tGuarda = null, falta = false;                     // falta: há uma mudança que o servidor ainda não confirmou
  function guarda() {                                    // as escolhas vão com o circuito (só quando a pessoa muda algo)
    if (!ctl.dados) return;
    ctl.dados.controle.projeto = { ...st.est };
    falta = true; clearTimeout(tGuarda); tGuarda = setTimeout(() => { tGuarda = null; if (!ctl.carregado || !ctl.dados) return;
      if (travado()) { guarda(); return; }               // com a simulação no ar o servidor não grava: espera ela acabar
      ctl.dados.controle.projeto = { ...st.est }; guardaControle().then((foi) => { if (foi && !tGuarda) falta = false; }); }, 900);
  }
  // saiu da página antes de gravar, ou com a gravação a caminho (sair cancela o pedido): vai já (o keepalive termina o pedido sem a página).
  // Com o controle_id: se outro circuito já foi aberto, o servidor recusa, e o controle dele fica como está
  addEventListener("pagehide", () => {
    if (!falta) return; falta = false; clearTimeout(tGuarda); tGuarda = null;
    if (!ctl.carregado || travado() || !ctl.dados) return;
    ctl.dados.controle.projeto = { ...st.est }; const pedido = coleta(); if (pedido.invalido) return;
    fetch("editor/controle", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ controle: pedido, controle_id: ctl.dados.controle_id }) }).catch(() => {});
  });
  function muda(o, calcula = true) {
    for (const [k, v] of Object.entries(o)) if (v === undefined || v === null || v === "") delete st.est[k]; else st.est[k] = v;
    guarda(); if (calcula) pede(); else desenha();
  }
  const DA_MALHA = ["tipo", "fc", "pm", "fp"], limpo = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== ""));
  const soMedida = () => { const i = st.est.interna || {}; return i.saida ? { saida: i.saida } : {}; };
  const tipoDe = (c) => (c.fz2 && c.fp2 ? "type3" : c.fz2 ? "pid" : c.fp1 ? "type2" : "pi");
  // mexeu no cruzamento, na margem ou no tipo com os ganhos do painel à vista: o projeto parte deles (em cascata, nas duas malhas)
  function parte(e, c, m) {
    e = { ...e }; if (!e.tipo) e.tipo = tipoDe(c);
    if (m.fc && !e.fc) e.fc = +m.fc.toPrecision(3);
    if (m.pm && !e.pm) e.pm = Math.min(85, Math.max(5, Math.round(m.pm)));   // parte da margem de agora, se um compensador chega a ela
    if (c.fp1 && !("fp" in e) && e.tipo !== "pid" && e.tipo !== "pi") e.fp = c.fp1;
    return e;
  }
  function vaiProjetar(o) {
    const r = st.r, C = cas() && r && r.cascata; let fora = Object.fromEntries(DA_MALHA.filter((k) => k in st.est).map((k) => [k, st.est[k]])), dentro = { ...(st.est.interna || {}) };
    if (r && r.modo === "painel") {
      if (C) { if (C.externa) fora = parte(fora, C.externa.compensador, C.externa.margens); if (C.interna) dentro = parte(dentro, C.interna.compensador, C.interna.margens); }
      else if (r.compensador) fora = parte(fora, r.compensador, r.margens);
    }
    if (naInt()) Object.assign(dentro, o); else Object.assign(fora, o);
    st.k = 1; muda({ modo: "projeto", ...Object.fromEntries(DA_MALHA.map((k) => [k, fora[k]])), ...(cas() ? { interna: limpo(dentro) } : {}) });
  }
  // uma malha ou duas: cada forma começa pela sugestão (ou pelos ganhos do painel, se o código dele é dessa forma), e a de antes volta
  // com os números que tinha
  function poeCascata(on) {
    if (on === cas()) return;
    const dela = [...DA_MALHA, "interna", "conjunto", "imax", ...(!digit() && (vista().unidade === "A" || st.outra) ? ["saida", "alvo", "d"] : [])], volta = st.outra || {}, agora = Object.fromEntries(dela.map((k) => [k, st.est[k]]));   // (de uma malha de corrente, a cascata sobe para a tensão)
    st.outra = agora; st.k = 1; muda({ ...Object.fromEntries(dela.map((k) => [k, volta[k]])), modo: null, cascata: on || null, malha: on ? "externa" : null });
  }

  // do circuito ou digitada: cada uma com os seus números, que voltam; a cascata digitada começa com os nomes das medidas do circuito
  function poeFonte(v) {
    if (v === (digit() ? "digitada" : "circuito")) return;
    const dela = [...DA_MALHA, "modo", "interna", "saida", "alvo", "d", "conjunto", "imax"], r = st.r, C = cas() && r && r.cascata;
    const volta = st.daOutra || (v === "digitada" && C ? { saida: r.planta.saida, interna: { saida: C.saida } } : {});
    st.daOutra = Object.fromEntries(dela.map((k) => [k, st.est[k]])); st.outra = null; st.k = 1; muda({ ...Object.fromEntries(dela.map((k) => [k, volta[k]])), fonte: v });
  }

  // ---- a página
  const segm = (id, itens, atual) => `<div class="pj-seg" id="${id}" role="radiogroup">${itens.map(([v, rot, dica]) =>
    `<button type="button" role="radio" data-v="${v}" aria-checked="${v === atual}"${dica ? ` title="${escT(dica)}"` : ""}>${escT(rot)}</button>`).join("")}</div>`;
  const campo = (id, chave, extra = "") => `<label class="pj-campo" id="pj-l-${id}"><span>${escT(tr(`proj.${chave}`))}</span><input id="pj-${id}" type="text" inputmode="decimal" autocomplete="off" spellcheck="false" title="${escT(tr(`proj.t_${chave}`))}">${extra}</label>`;
  const fracao = (k, n, d) => [["num", n], ["den", d]].map(([q1, ex]) => `<label class="pj-campo largo"><span>${escT(tr(`proj.${q1}`))}</span><input id="pj-${k}${q1}" type="text" autocomplete="off" spellcheck="false" placeholder="${ex}" title="${escT(tr(`proj.t_${q1}`))}"></label>`).join("");
  const DIGITADAS = ["num", "den", "inum", "iden", "cnum", "cden"];   // a planta de uma malha, e as duas da cascata: a interna e a externa
  const regua = (id, chave) => `<input type="range" class="pj-regua" id="pj-${id}-r" min="0" max="1000" step="1" aria-label="${escT(tr(`proj.${chave}`))}">`;
  // os cartões do formulário recolhem no título, e o resumo fica à vista. A amostragem, que quase sempre é a do painel, começa recolhida
  const FECHADAS = MOVEL ? ["amostragem", "malhas"] : ["amostragem"], DOBRAS = "maisim-simu-projeto-dobras", dobradas = (() => { try { return new Set(JSON.parse(localStorage.getItem(DOBRAS)) || FECHADAS); } catch (e) { return new Set(FECHADAS); } })();
  const dobra = (n, c) => `<button type="button" class="pj-dobra-bt" data-dobra="${c}" title="${escT(tr("proj.t_dobra"))}"><b class="pj-n">${n}</b><span>${escT(tr(`proj.${c}`))}</span></button><span class="pj-mini"></span>`;
  function poeDobras(minis) {
    qq(".pj-dobra").forEach((s) => { const on = !dobradas.has(s.dataset.c); s.classList.toggle("fechada", !on); s.querySelector(".pj-dobra-bt").setAttribute("aria-expanded", String(on)); s.querySelector(".pj-corpo").hidden = !on; s.querySelector(".pj-mini").textContent = on ? "" : minis[s.dataset.c] || ""; });
  }
  function monta() {
    caixa().dataset.lingua = maisimI18n.lingua();
    caixa().innerHTML = `
    <div class="ct-topo"><b>${escT(tr("proj.titulo"))}</b><span class="ctl-i" tabindex="0" title="${escT(tr("proj.t_titulo"))}">i</span><span id="pj-resumo" aria-live="polite"></span>
      <span class="ct-esp"></span><button id="pj-larga" aria-pressed="false"></button><button id="pj-fecha" title="${escT(tr("proj.t_fecha"))}" aria-label="${escT(tr("proj.t_fecha"))}">✕</button></div>
    <div class="pj-rolo"><div class="pj-grade">
      <div class="pj-graficos">
        ${segm("pj-vista", [["bode", tr("proj.v_bode")], ["raizes", tr("proj.v_raizes")], ["degrau", tr("proj.v_degrau")]], st.vista)}
        <section class="pj-cartao pj-g" data-g="bode">
          <h4>${escT(tr("proj.bode"))}<span class="pj-leg"><i class="c1"></i>${escT(tr("proj.leg_malha"))}<i class="c3"></i>${escT(tr("proj.leg_planta"))}<i class="c4"></i>${escT(tr("proj.leg_comp"))}</span></h4>
          <svg id="pj-ganho" height="0" role="img" aria-label="${escT(tr("proj.a_ganho"))}"></svg><svg id="pj-fase" height="0" role="img" aria-label="${escT(tr("proj.a_fase"))}"></svg>
          <p class="pj-dica">${escT(tr("proj.dica_arrasta"))}</p></section>
        <div class="pj-direita"><section class="pj-cartao pj-g" data-g="raizes">
          <h4>${escT(tr("proj.raizes"))}<span class="ctl-i" tabindex="0" title="${escT(tr("proj.t_raizes"))}">i</span><span class="ct-esp"></span>${segm("pj-plano", [["s", tr("proj.plano_s"), tr("proj.t_plano_s")], ["z", tr("proj.plano_z"), tr("proj.t_plano_z")]], st.plano)}</h4>
          <svg id="pj-raizes" height="0" role="img" aria-label="${escT(tr("proj.a_raizes"))}"></svg>
          <div class="pj-ganho-k"><label for="pj-k-r">${escT(tr("proj.ganho_k"))}</label>${regua("k", "ganho_k")}<output id="pj-k"></output><button type="button" id="pj-k1" title="${escT(tr("proj.t_k1"))}">1×</button></div></section>
        <section class="pj-cartao pj-g" data-g="degrau">
          <h4><span id="pj-deg-tit"></span><span class="ct-esp"></span>${segm("pj-ve", [["y", tr("proj.ve_y")], ["u", tr("proj.ve_u")]], st.ve)}</h4>
          <span class="pj-leg" id="pj-deg-leg"></span>
          <svg id="pj-degrau" height="0" role="img" aria-label="${escT(tr("proj.a_degrau"))}"></svg></section></div>
      </div>
      <section class="pj-cartao pj-dobra" id="pj-malhas" data-c="malhas" hidden><h4><button type="button" class="pj-dobra-bt" data-dobra="malhas" title="${escT(tr("proj.t_dobra"))}"><span id="pj-ml-tit"></span></button><span class="pj-mini"></span></h4>
        <div class="pj-corpo"><div id="pj-ml"></div><div id="pj-ml-eq"></div><p class="pj-dica" id="pj-ml-nota"></p></div></section>
      <div class="pj-form">
        <p id="pj-erro" role="alert" hidden></p>
        <section class="pj-cartao pj-dobra" data-c="planta"><h4>${dobra(1, "planta")}</h4><div class="pj-corpo">
          ${segm("pj-fonte", [["circuito", tr("proj.f_circuito"), tr("proj.t_f_circuito")], ["digitada", tr("proj.f_digitada"), tr("proj.t_f_digitada")]], "circuito")}
          <div class="pj-campo pj-arq"><span>${escT(tr("proj.circuito"))}</span>${MOVEL ? '<b id="pj-arq"><span></span></b>' : `<button type="button" id="pj-arq" title="${escT(tr("proj.t_circuito"))}"><span></span></button>`}</div>
          <div id="pj-gs"></div><p class="pj-dica" id="pj-gs-nota" hidden></p>
          <div id="pj-circ">
            <p class="pj-dica" id="pj-varios" hidden>${escT(tr("proj.varios"))}</p>
            <label class="pj-campo"><span>${escT(tr("proj.comando"))}</span><select id="pj-comando" title="${escT(tr("proj.t_comando"))}"></select></label>
            <label class="pj-campo"><span>${escT(tr("proj.saida"))}</span><select id="pj-saida" title="${escT(tr("proj.t_saida"))}"></select></label>
            ${campo("alvo", "alvo")}
            <div id="pj-ponto" class="pj-info"></div>
            <details id="pj-mais"><summary>${escT(tr("proj.mais"))}</summary>
              ${campo("fpwm", "fpwm")}
              <label class="pj-campo"><span>${escT(tr("proj.entrega"))}</span><select id="pj-entrega" title="${escT(tr("proj.t_entrega"))}"><option value="d">${escT(tr("proj.entrega_d"))}</option><option value="v">${escT(tr("proj.entrega_v"))}</option></select></label>
              ${campo("vbase", "vbase")}
              <div id="pj-outras"></div></details>
          </div>
          <div id="pj-dig" hidden>
            <div id="pj-dig1">${fracao("", "48", "1 + 1e-4 s + 1e-7 s^2")}</div>
            <div id="pj-dig2" hidden>${[["i", "interna", "1", "0.5 + 5e-3 s"], ["c", "externa", "1", "5e-3 s"]].map(([k, qual, n, d]) => `<div class="pj-dig-par"><div class="pj-dig-tit" id="pj-tit-${k}"></div>
              <label class="pj-campo"><span>${escT(tr(`proj.nome_${qual}`))}</span><input id="pj-nome-${k}" type="text" autocomplete="off" spellcheck="false" maxlength="40" title="${escT(tr("proj.t_nome"))}"></label>${fracao(k, n, d)}</div>`).join("")}</div>
            ${campo("atraso_planta", "atraso_planta")}
          </div>
          <div id="pj-avisos"></div></div></section>
        <section class="pj-cartao pj-dobra" data-c="sintonia"><h4>${dobra(2, "sintonia")}<span class="ct-esp"></span><button type="button" id="pj-sugere" title="${escT(tr("proj.t_sugere"))}">${escT(tr("proj.sugere"))}</button></h4><div class="pj-corpo">
          ${segm("pj-cas", [["1", tr("proj.uma"), tr("proj.t_uma")], ["2", tr("proj.cascata"), tr("proj.t_cascata")]], "1")}
          <div id="pj-duas" hidden><label class="pj-campo" id="pj-l-interna"><span>${escT(tr("proj.mede_interna"))}</span><select id="pj-interna" title="${escT(tr("proj.t_mede_interna"))}"></select></label><p class="pj-dica" id="pj-medidas"></p>
            ${campo("imax", "imax")}
            ${segm("pj-malha", [["externa", tr("proj.externa"), tr("proj.t_malha")], ["interna", tr("proj.interna"), tr("proj.t_malha")]], "externa")}</div>
          ${segm("pj-modo", [["painel", tr("proj.m_painel"), tr("proj.t_m_painel")], ["projeto", tr("proj.m_projeto"), tr("proj.t_m_projeto")]], "projeto")}
          <label class="pj-campo" id="pj-conj-l"><span>${escT(tr("proj.conjunto"))}</span><select id="pj-conjunto" title="${escT(tr("proj.t_conjunto"))}"></select></label>
          ${segm("pj-tipo", TIPOS.map((t) => [t, tr(`proj.${t}`), tr(`proj.t_${t}`)]), "type3")}
          ${campo("fc", "fc")}${regua("fc", "fc")}
          ${campo("pm", "pm")}${regua("pm", "pm")}<p class="pj-dica" id="pj-k-nota"></p>
          ${campo("fp", "fp")}
          <table class="pj-tab" id="pj-comp"></table></div></section>
        <section class="pj-cartao pj-dobra" data-c="amostragem"><h4>${dobra(3, "amostragem")}</h4><div class="pj-corpo">
          ${segm("pj-digital", [["1", tr("proj.digital"), tr("proj.t_digital")], ["0", tr("proj.analogico"), tr("proj.t_analogico")]], "1")}
          ${campo("Ts", "Ts")}${campo("atraso", "atraso")}<p class="pj-dica" id="pj-ts-dica"></p></div></section>
        <section class="pj-cartao pj-dobra" data-c="no_circuito"><h4>${dobra(4, "no_circuito")}</h4><div class="pj-corpo">
          <table class="pj-tab" id="pj-par"></table><p id="pj-sinc" class="pj-sinc"></p>
          <div class="pj-botoes"><button type="button" id="pj-usa" class="pj-prim">${escT(tr("proj.usa"))}</button><button type="button" id="pj-cria" class="pj-prim">${escT(tr("proj.cria"))}</button>
            <button type="button" id="pj-simula">${escT(tr("proj.simula"))}</button></div>
          <div class="pj-botoes" id="pj-codigo"><button type="button" id="pj-ver" title="${escT(tr("proj.t_ver"))}">${escT(tr("proj.ver"))}</button><button type="button" id="pj-exporta" title="${escT(tr("proj.t_exporta"))}">${escT(tr("proj.exporta"))}</button></div>
          <p id="pj-compara" class="pj-info" aria-live="polite"></p></div></section>
      </div>
      <section class="pj-cartao pj-explica"><h4>${escT(tr("proj.explica"))}</h4><div id="pj-texto" class="pj-texto"></div></section>
    </div></div><div id="pj-balao" hidden></div>`;
    liga();
  }

  function liga() {
    const num = (id, chave, passa = muda) => { const el = q(`#pj-${id}`); el.addEventListener("change", () => { const txt = el.value.trim(); if (txt === "" || txt === tr("proj.auto")) { passa({ [chave]: null }); return; }
      const v = lerNumero(txt.replace(/°$/, "")); el.classList.toggle("invalido", !Number.isFinite(v)); if (Number.isFinite(v)) passa({ [chave]: v }); });
      el.addEventListener("focus", () => el.select()); el.addEventListener("keydown", (e) => { if (e.key === "Enter") el.blur(); }); };
    const clica = (id, f) => q(`#${id}`).addEventListener("click", (e) => { const b = e.target.closest("[data-v]"); if (b) f(b.dataset.v); });
    q("#pj-fecha").onclick = () => fechaTela(); if (!MOVEL) q("#pj-arq").onclick = () => abrirModelo();   // (no celular, o circuito se escolhe no Início)
    q("#pj-larga").onclick = () => { try { localStorage.setItem(LARGA, larga() ? "0" : "1"); } catch (e) { /* vale até recarregar */ } if (larga()) saiu(); alarga(!larga()); };
    clica("pj-vista", (v) => { st.vista = v; desenha(); });
    clica("pj-plano", (v) => { st.plano = v; desenha(); });
    clica("pj-ve", (v) => { st.ve = v; desenha(); });
    clica("pj-fonte", poeFonte);
    clica("pj-modo", (v) => { st.k = 1; if (v === "projeto") vaiProjetar({}); else muda({ modo: "painel" }); });
    clica("pj-tipo", (v) => vaiProjetar({ tipo: v, fp: v === "pi" || v === "pid" ? null : spec().fp }));
    clica("pj-cas", (v) => poeCascata(v === "2")); clica("pj-malha", (v) => { st.k = 1; muda({ malha: v }); });
    q("#pj-interna").onchange = (e) => { st.k = 1; muda({ interna: { saida: e.target.value }, tipo: null, fc: null, fp: null, imax: null }); };
    clica("pj-digital", (v) => muda({ digital: v === "1", Ts: null, atraso: null }));
    q("#pj-comando").onchange = (e) => muda({ comando: e.target.value, estados: null, alvo: null, d: null, saida: null });
    q("#pj-saida").onchange = (e) => muda({ saida: e.target.value, alvo: null, d: null });
    q("#pj-conjunto").onchange = (e) => muda({ conjunto: e.target.value });
    q("#pj-entrega").onchange = (e) => { const v = st.r && st.r.opcoes && st.r.opcoes.vdc; muda({ vbase: e.target.value === "d" ? 0 : v || 1 }); };
    num("alvo", "alvo", (o) => muda({ ...o, ...(cas() && st.r && st.r.cascata ? { saida: st.r.planta.saida, interna: { ...(st.est.interna || {}), saida: st.r.cascata.saida } } : {}) })); num("imax", "imax"); num("fpwm", "fpwm"); num("vbase", "vbase"); num("atraso_planta", "atraso_planta"); num("Ts", "Ts"); num("atraso", "atraso");
    num("fc", "fc", vaiProjetar); num("pm", "pm", vaiProjetar); num("fp", "fp", vaiProjetar);
    for (const k of DIGITADAS) q(`#pj-${k}`).addEventListener("change", (e) => muda({ [k]: e.target.value.trim() }));
    q("#pj-nome-c").addEventListener("change", (e) => muda({ saida: e.target.value.trim() })); q("#pj-nome-i").addEventListener("change", (e) => muda({ interna: limpo({ ...(st.est.interna || {}), saida: e.target.value.trim() }) }));
    q("#pj-outras").addEventListener("change", (e) => { const s = e.target.closest("[data-chave]"); if (s) muda({ estados: { ...(st.est.estados || {}), [s.dataset.chave]: s.value } }); });
    q("#pj-fc-r").addEventListener("input", (e) => { const [a, b] = faixaFc(); vaiProjetar({ fc: +(a * (b / a) ** (e.target.value / 1000)).toPrecision(3) }); });
    q("#pj-pm-r").addEventListener("input", (e) => vaiProjetar({ pm: Math.round(10 + 75 * e.target.value / 1000) }));
    q("#pj-k-r").addEventListener("input", (e) => { const [a, b] = faixaK(); const k = a * (b / a) ** (e.target.value / 1000); st.k = Math.abs(Math.log(k)) < 0.03 ? 1 : +k.toPrecision(3); pede(); });
    q("#pj-k1").onclick = () => { st.k = 1; pede(); };
    q("#pj-sugere").onclick = () => { st.k = 1; pede({ sugerir: true, pm: st.est.pm || 60 }); };
    q("#pj-usa").onclick = usa; q("#pj-cria").onclick = cria; q("#pj-simula").onclick = simulaECompara; q("#pj-ver").onclick = verCodigo; q("#pj-exporta").onclick = () => exportaC();
    qq("[data-dobra]").forEach((b) => { b.onclick = () => { const c = b.dataset.dobra; if (!dobradas.delete(c)) dobradas.add(c); try { localStorage.setItem(DOBRAS, JSON.stringify([...dobradas])); } catch (e) { /* vale até recarregar */ } desenha(); }; });
    for (const id of ["pj-ganho", "pj-fase"]) ligaBode(q(`#${id}`), id === "pj-fase");
    q("#pj-ml").addEventListener("click", (e) => { const m = !e.target.closest("select") && e.target.closest("[data-malha]"); if (m && cas() && (m.dataset.malha === "interna") !== naInt()) q(`#pj-malha [data-v=${m.dataset.malha}]`).click(); });
    q("#pj-ml").addEventListener("change", (e) => { const s = e.target.closest(".ml-tipo"); if (!s) return; if (cas()) st.est.malha = s.dataset.m; vaiProjetar({ tipo: s.value, fp: null }); });   // o tipo, no próprio bloco: a tela vai para a malha dele
    ligaBalao(q("#pj-degrau")); ligaBalao(q("#pj-raizes"));
  }
  const faixaFc = () => { const r = st.r || {}, f = (r.bode && r.bode.f) || [10, 1e4], topo = r.Ts ? 0.45 / r.Ts : f[f.length - 1]; return [topo / 1000, topo]; };
  const faixaK = () => { const l = st.r && st.r.raizes && st.r.raizes.limite; return [0.1, Math.max(10, l ? 2.5 * l : 30)]; };

  // ---- o preenchimento
  const poe = (id, v) => { const el = q(`#pj-${id}`); if (document.activeElement !== el) { el.value = v; el.classList.remove("invalido"); } };
  const marca = (id, v) => qq(`#${id} [data-v]`).forEach((b) => { const on = b.dataset.v === String(v); b.setAttribute("aria-checked", String(on)); b.classList.toggle("ativo", on); });
  const lista = (id, itens, v) => { const el = q(`#${id}`), h = itens.map(([a, b]) => `<option value="${escT(a)}">${escT(b)}</option>`).join(""); if (el.dataset.h !== h) { el.innerHTML = h; el.dataset.h = h; } if (v != null) el.value = v; };
  function polinomio(c) {                                // os coeficientes (do maior para o menor) em LaTeX, em potências crescentes
    const n = c.length - 1, partes = [];
    c.slice().reverse().forEach((v, i) => { if (!v || i > n) return; const e = Math.floor(Math.log10(Math.abs(v))), curto = e >= -2 && e < 4;
      let t = curto ? dec(Math.abs(v), Math.max(0, 3 - Math.max(e, 0))) : `${dec(Math.abs(v) / 10 ** e, 2)}\\cdot 10^{${e}}`;
      t = t.replace(",", "{,}"); if (i && t === "1") t = "";
      partes.push([v < 0 ? "-" : "+", t + (i ? `\\,s${i > 1 ? `^{${i}}` : ""}` : "")]); });
    return partes.map(([s, t], i) => (i || s === "-" ? ` ${s} ` : "") + t).join("") || "0";
  }
  const noTex = (n) => (/^[A-Za-z]$/.test(n) ? n : /^[A-Za-z]_[A-Za-z0-9]+$/.test(n) ? `${n[0]}_{\\mathrm{${n.slice(2)}}}` : `\\mathrm{${String(n).replace(/[^A-Za-z0-9.]/g, "\\_")}}`);   // i_L, v_ref
  const emTex = (tex) => { try { return window.katex.renderToString(tex, { throwOnError: false, output: "html" }); } catch (e) { return escT(tex); } };
  function fracTex(p) {                                  // {num, den, atraso} em LaTeX, com o termo constante do denominador em 1
    const base = p.den[p.den.length - 1] || p.den.find((x) => x) || 1, n = p.num.map((x) => x / base), d = p.den.map((x) => x / base);
    const atr = p.atraso ? `\\,e^{-${dec(p.atraso * 1e6, 2).replace(",", "{,}")}\\cdot 10^{-6}s}` : "";
    return d.length === 1 ? `${polinomio(n)}${atr}` : `\\dfrac{${polinomio(n)}}{${polinomio(d)}}${atr}`;
  }
  function compTex(c, kp) {                              // o compensador: Kp + Ki/s, ou ki vezes os zeros sobre s vezes os polos
    const vezes = (fs, k) => fs.filter(Boolean).reduce((a, f) => { const w = 1 / (2 * Math.PI * f), b = [...a.map((x) => x * w), 0]; a.forEach((x, i) => { b[i + 1] += x; }); return b; }, [k]);   // do maior expoente para o menor
    if (!c.fz2 && !c.fp1 && !c.fp2) return c.fz1 ? `${polinomio([kp])} ${c.ki < 0 ? "-" : "+"} \\dfrac{${polinomio([Math.abs(c.ki)])}}{s}` : `\\dfrac{${polinomio([c.ki])}}{s}`;
    const den = vezes([c.fp1, c.fp2], 1); return `\\dfrac{${polinomio(vezes([c.fz1, c.fz2], c.ki))}}{${den.length > 1 ? `s\\,(${polinomio(den)})` : "s"}}`;
  }
  const encolhe = (el) => {                               // a equação de um circuito maior cabe na largura do cartão (até 8 px; depois, rola)
    el.style.fontSize = ""; if (el.clientWidth && el.scrollWidth > el.clientWidth) el.style.fontSize = `${Math.max(8, 0.98 * parseFloat(getComputedStyle(el).fontSize) * el.clientWidth / el.scrollWidth).toFixed(2)}px`; };
  function desenhaPlanta(r) {
    const p = r.planta, el = q("#pj-gs");
    if (!p) { el.innerHTML = ""; delete el.dataset.tex; return; }   // (a mesma planta de volta é escrita de novo)
    const G = p.vista ? `\\dfrac{${noTex(p.vista.saida)}}{${noTex(p.entrada)}}` : "G(s)", tex = `${G} = ${fracTex(p)}`;
    if (el.dataset.tex === tex) { encolhe(el); return; } el.dataset.tex = tex;
    el.innerHTML = emTex(tex); encolhe(el);
  }
  // o diagrama de blocos: cada malha compara o pedido com a medida, e a externa entrega à interna o pedido dela. Os blocos levam a função
  // de transferência com os números deste circuito; os fios são traçados depois, sobre onde os blocos ficaram (deitado, ou em pé no estreito)
  const nomeH = (n) => { const m = /^([A-Za-z])_([A-Za-z0-9]+)$/.exec(n); return m ? `<i>${m[1]}</i><sub>${m[2]}</sub>` : /^[A-Za-z]$/.test(n) ? `<i>${n}</i>` : escT(n); };
  function desenhaMalhas(r) {
    const C = cas() ? r.cascata : null, p = r.planta, dig = digit(), da = !!(p && r.compensador && r.margens && !r.erro && (!C || (C.plantas && C.externa && C.interna)));
    q("#pj-malhas").hidden = !da; caixa().classList.toggle("pj-cm", da); if (!da) return "";
    const y = p.saida || "y", ref = r.referencia || `${(y.match(/[A-Za-z]/) || ["y"])[0].toLowerCase()}_ref`, u = dig || p.tipo_comando === "fonte" ? "u" : p.vbase ? "v" : "d", i = C && C.saida, eInt = naInt(), un1 = C && C.limites;
    q("#pj-ml-tit").textContent = tr(C ? "proj.ml_titulo" : "proj.ml_titulo_1");
    const bloco = (id, tit, tex, mais = "") => `<div class="ml-b" data-b="${id}"><span class="ml-x">${tit}</span><span class="ml-n"><em>${nomeH(C ? `${id[0].toUpperCase()}_${id[1]}` : id[0].toUpperCase())}(<i>s</i>)</em>${mais}</span><div class="ml-f">${emTex(tex)}</div></div>`, soma = (id) => `<div class="ml-s" data-b="${id}"><i>+</i><i>−</i></div>`;
    const fio = (id, nome, sub) => `<div class="ml-l" data-b="${id}"><b>${nomeH(nome)}</b><small>${escT(sub)}</small></div>`;
    const controle = (k, nome, c) => bloco(`c${k}`, escT(tr("proj.ml_controle")).replace("{x}", nomeH(nome)), compTex(c.compensador, c.kp), `<select class="ml-tipo" data-m="${k === 2 ? "interna" : "externa"}" title="${escT(tr("proj.t_ml_tipo"))}" aria-label="${escT(tr("proj.t_ml_tipo"))}">${TIPOS.map((t) => `<option value="${t}"${t === tipoDe(c.compensador) ? " selected" : ""}>${escT(tr(`proj.${t}`))}</option>`).join("")}</select>`), planta = (k, de, ate, g) => bloco(`g${k}`, escT(tr(dig ? "proj.ml_planta" : "proj.ml_circuito")).replace("{de}", nomeH(de)).replace("{ate}", nomeH(ate)), fracTex(g));
    const tit = (k, nome, m) => `<button type="button" class="ml-t" data-malha="${k}" aria-pressed="${(k === "interna") === eInt}" title="${escT(tr("proj.t_ml_malha"))}"><b>${escT(tr(`proj.ml_${k}`))}:</b> ${nomeH(nome)} · ${m.estavel ? `${hz(m.fc)} · ${dec(m.pm, 0)}°` : escT(tr("proj.instavel"))}</button>`;
    const uS = tr(u === "u" ? "proj.ml_u" : u === "v" ? "proj.ml_v" : "proj.ml_d"), entra = fio("ref", ref, tr("proj.ml_ref")), sai = fio("y", y, tr("proj.ml_y")), el = q("#pj-ml");
    el.className = C ? `duas ${eInt ? "na-interna" : "na-externa"}` : "uma";
    const html = `<svg width="0" height="0" aria-hidden="true"></svg>` + (C ? `<div class="ml-ext" data-malha="externa">${tit("externa", y, C.externa.margens)}${entra}${soma("s1")}${controle(1, y, C.externa)}${fio("iref", refInt(C), un1 ? tr("proj.ml_iref_lim", { de: dec(un1[0], 2), ate: un(un1[1], C.unidade, 3) }) : tr("proj.ml_iref"))}
      <div class="ml-int" data-malha="interna">${tit("interna", i, C.interna.margens)}${soma("s2")}${controle(2, i, C.interna)}${fio("u", u, uS)}${planta(2, u, i, C.plantas.interna)}<span class="ml-p" data-b="p2"></span></div>
      ${fio("i", i, tr("proj.ml_i"))}${planta(1, i, y, C.plantas.externa)}<span class="ml-p" data-b="p1"></span>${sai}</div>`
      : `<div class="ml-ext">${entra}${soma("s1")}${controle(1, y, r)}${fio("u", u, uS)}${planta(1, u, y, p)}<span class="ml-p" data-b="p1"></span>${sai}</div>`);
    if (el._html !== html) {                             // (o mesmo desenho fica: um menu de tipo aberto não se fecha)
      const foco = el.contains(document.activeElement) && document.activeElement.dataset.m; el._html = html; el.innerHTML = html;
      if (foco) { const s = el.querySelector(`.ml-tipo[data-m=${foco}]`); if (s) s.focus(); }
    }
    // cabe na largura: letra um pouco menor; depois só os nomes curtos dos blocos (C, G); depois sem as legendas dos fios; no estreito, em pé
    const s0 = el.querySelector("svg"); s0.setAttribute("width", 0); s0.setAttribute("height", 0);
    const cabe = () => el.scrollWidth <= el.clientWidth && el.firstElementChild.nextElementSibling.getBoundingClientRect().right <= el.getBoundingClientRect().right + 0.3;   // (menos de 1 px a mais já come a borda do quadro)
    const letra = (de, ate) => { for (let px = de; px >= ate; px--) { el.querySelectorAll(".ml-f").forEach((f) => { f.style.fontSize = `${px}px`; }); if (cabe()) return true; } return false; };
    if (el.clientWidth < (C ? 640 : 430) || !(letra(13, 10) || (el.classList.add("aperta"), letra(13, 11)) || (el.classList.add("curta"), letra(13, 9)))) { el.classList.remove("aperta", "curta"); el.classList.add("em-pe"); letra(13, 9); }
    const eq = C ? [["interna", `T_2 = \\dfrac{${noTex(i)}}{${noTex(refInt(C))}} = \\dfrac{C_2\\,G_2}{1 + C_2\\,G_2}`, tr("proj.ml_eq_i")], ["externa", `L_1 = C_1 \\cdot T_2 \\cdot G_1`, tr("proj.ml_eq_v")]] : [];
    q("#pj-ml-eq").innerHTML = eq.map(([k, t, s]) => `<span class="${(k === "interna") === eInt ? "ativa" : ""}"><small>${escT(s)}</small>${emTex(t)}</span>`).join("");
    let nota = tr("proj.ml_nota_1", { y, ref, u });
    if (C) { const a = C.interna.margens, b = C.externa.margens, n = a.fc && b.fc ? a.fc / b.fc : 0, N = dec(n, n < 10 ? 1 : 0); nota = !a.estavel || !b.estavel ? tr("proj.ml_nota_inst") : tr(n < 4 ? "proj.ml_nota_perto" : "proj.ml_nota", { n: N, ref: refInt(C), i, y }); }
    q("#pj-ml-nota").textContent = nota;
    fiosMalhas();
    return C ? `${ref} → ${refInt(C)} → ${u} → ${i} → ${y}` : `${ref} → ${u} → ${y}`;
  }
  // o tamanho do MaiSim (o + e o − do trilho: zoom do CSS no <html>, maisim-nav.js): o mouse e getBoundingClientRect vêm em px da tela;
  // o desenho, o left e o top, sem o zoom. Toda medida da tela que volta para o desenho passa por aqui
  const tamanho = () => parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
  const noDesenho = (e, O) => { const b = e.getBoundingClientRect(), z = tamanho(); return { left: (b.left - O.left) / z, right: (b.right - O.left) / z, top: (b.top - O.top) / z, bottom: (b.bottom - O.top) / z }; };
  function fiosMalhas() {
    const el = q("#pj-ml"), svg = el.querySelector("svg"); if (!svg || !el.offsetWidth) return;
    const pe = el.classList.contains("em-pe"), O = el.getBoundingClientRect(), W = el.scrollWidth, H = el.offsetHeight; svg.setAttribute("width", W); svg.setAttribute("height", H); svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    // a: o começo e o fim de cada peça no sentido do sinal; m: o eixo do fio, o mesmo para todas
    const cx = (n) => { const e = el.querySelector(`[data-b="${n}"]`); if (!e) return null; const b = noDesenho(e, O); return pe ? { a: b.top, z: b.bottom, m: (b.left + b.right) / 2, l: b.left } : { a: b.left, z: b.right, m: (b.top + b.bottom) / 2, l: b.bottom }; };
    const xy = (s, t) => (pe ? `${t.toFixed(1)} ${s.toFixed(1)}` : `${s.toFixed(1)} ${t.toFixed(1)}`), eixo = cx("s1").m; let d = "", pontas = "", nos = "";
    const seta = (s, t, dir) => { pontas += dir === "volta" ? (pe ? `M${t - 8} ${s - 4}L${t} ${s}L${t - 8} ${s + 4}Z` : `M${s - 4} ${t + 8}L${s} ${t}L${s + 4} ${t + 8}Z`) : (pe ? `M${t - 4} ${s - 8}L${t} ${s}L${t + 4} ${s - 8}Z` : `M${s - 8} ${t - 4}L${s} ${t}L${s - 8} ${t + 4}Z`); };
    const seguida = [...el.querySelectorAll(".ml-b, .ml-s")].map((e) => cx(e.dataset.b)), ini = cx("ref"), fim = cx("y");
    let antes = ini.a; for (const c of seguida) { d += `M${xy(antes, eixo)}L${xy(c.a, eixo)}`; seta(c.a, eixo); antes = c.z; }
    d += `M${xy(antes, eixo)}L${xy(fim.z, eixo)}`; seta(fim.z, eixo);
    const volta = (no, soma, caixaEl) => { const n = cx(no), s = cx(soma), b = noDesenho(caixaEl, O), fora = pe ? b.left + (no === "p2" ? 13 : 12) : b.bottom - (no === "p2" ? 12 : 11), sn = (n.a + n.z) / 2, ss = (s.a + s.z) / 2, borda = s.l;
      d += `M${xy(sn, eixo)}L${xy(sn, fora)}L${xy(ss, fora)}L${xy(ss, borda)}`; seta(ss, borda, "volta"); const [nx, ny] = pe ? [eixo, sn] : [sn, eixo]; nos += `<circle cx="${nx.toFixed(1)}" cy="${ny.toFixed(1)}" r="3"/>`; };
    volta("p1", "s1", el.querySelector(".ml-ext")); if (el.querySelector(".ml-int")) volta("p2", "s2", el.querySelector(".ml-int"));
    svg.innerHTML = `<path class="fio" d="${d}"/><path class="ponta" d="${pontas}"/>${nos}`;
  }
  function desenha() {
    if (caixa().hidden) return;
    const r = st.r || {}, op = r.opcoes || { comandos: [], medidas: [], conjuntos: [], referencias: [] }, p = r.planta || {}, dig = st.est.fonte === "digitada", m = r.margens, C = cas() ? r.cascata : null, eInt = naInt();
    caixa().classList.toggle("pj-sem", !r.bode || !!r.erro); caixa().dataset.vista = st.vista;
    q("#pj-erro").hidden = !r.erro; if (r.erro && q("#pj-erro").textContent !== r.erro && r.ver_outras) q("#pj-mais").open = true; q("#pj-erro").textContent = r.erro || "";
    marca("pj-vista", st.vista); marca("pj-plano", r.Ts ? st.plano : "s"); marca("pj-ve", st.ve); q("#pj-plano").hidden = !r.Ts;
    q("#pj-arq span").textContent = $("bt-modelo").querySelector("span").textContent.trim().replace(/\.ipes$/, ""); q(".pj-arq").hidden = dig; if (!MOVEL) q("#pj-arq").title = `${q("#pj-arq span").textContent}: ${tr("proj.t_circuito")}`; q("#pj-varios").hidden = op.comandos.length < 2 && op.medidas.length < 2;
    marca("pj-fonte", dig ? "digitada" : "circuito"); q("#pj-circ").hidden = dig; q("#pj-dig").hidden = !dig;
    desenhaPlanta(r); const miniMalhas = desenhaMalhas(r);
    lista("pj-comando", op.comandos.map((c) => [c.id, c.rotulo]), p.comando || st.est.comando);
    lista("pj-saida", op.medidas.map((x) => [x.nome, `${x.nome} (${x.tipo})`]), p.saida || st.est.saida);
    q("#pj-circ").classList.toggle("vazio", !op.comandos.length);
    const chave = p.tipo_comando !== "fonte", pt = p.ponto;
    q("#pj-l-alvo").hidden = !chave; if (pt) poe("alvo", un(pt.saida, unidS(), 4)); q("#pj-gs-nota").hidden = !C || eInt || !p.vista; if (C && p.vista) q("#pj-gs-nota").textContent = tr("proj.g_ideal", { ref: refInt(C), y: p.vista.saida, i: C.saida });
    q("#pj-ponto").innerHTML = pt ? [pt.d != null ? `<span>d = <b>${dec(pt.d, 3)}</b></span>` : "", ...Object.entries(pt.estados).map(([k, v]) =>
      `<span>${escT(k)}: <b>${un(v, k.startsWith("L") ? "A" : "V", 3)}</b>${k.startsWith("L") && pt.ondulacao[k] ? ` <small>Δ ${un(pt.ondulacao[k], "A", 2)}</small>` : ""}</span>`)].join("") : "";   // i18n-ok (símbolos)
    q("#pj-mais").hidden = !chave; poe("fpwm", st.est.fpwm || op.fpwm ? un(st.est.fpwm || op.fpwm, "Hz") : "");
    const vb = p.vbase || 0; if (document.activeElement !== q("#pj-entrega")) q("#pj-entrega").value = vb ? "v" : "d"; q("#pj-l-vbase").hidden = !vb; if (vb) poe("vbase", un(vb, "V"));
    q("#pj-outras").innerHTML = (p.outras || op.outras || []).map((c) => `<label class="pj-campo"><span>${escT(tr("proj.chave_x", { nome: c.nome }))}</span><select data-chave="${escT(c.nome)}">${["aberta", "fechada", "complementar"].map((e) =>
      `<option value="${e}"${e === c.estado ? " selected" : ""}>${escT(tr(`proj.est_${e}`))}</option>`).join("")}</select></label>`).join("");
    q("#pj-avisos").innerHTML = [...(p.avisos || []), ...(C && C.erro_externa ? [tr("proj.falta_externa", { motivo: C.erro_externa })] : []), ...(C && C.fora ? [tr("proj.x_fora", { nome: C.saida, i0: un(C.ponto, C.unidade, 3), ref: refInt(C) })] : [])].map((a) => `<p class="pj-aviso">⚠ ${escT(a)}</p>`).join("");
    q("#pj-dig1").hidden = cas(); q("#pj-dig2").hidden = !cas();
    if (dig) { for (const k of DIGITADAS) poe(k, st.est[k] || ""); const [a1, b1] = nomesDig(); poe("nome-i", a1); poe("nome-c", b1); q("#pj-tit-i").textContent = tr("proj.tit_interna", { i: a1 }); q("#pj-tit-c").textContent = tr("proj.tit_externa", { i: a1, y: b1 }); poe("atraso_planta", st.est.atraso_planta ? seg(st.est.atraso_planta) : "0"); }
    // a sintonia
    const painel = r.modo === "painel";
    marca("pj-modo", r.modo || "projeto"); q("#pj-modo").hidden = !op.conjuntos.length;
    marca("pj-cas", cas() ? "2" : "1"); q("#pj-duas").hidden = !cas() || (dig && !C); q("#pj-l-interna").hidden = q("#pj-medidas").hidden = dig; q("#pj-ve [data-v=y]").textContent = C ? vista().saida : tr("proj.ve_y"); q("#pj-ve [data-v=u]").textContent = !C ? tr("proj.ve_u") : eInt ? (dig ? "u" : "d") : refInt(C);
    if (C) {
      lista("pj-interna", op.medidas.filter((x) => C.medidas.includes(x.nome)).map((x) => [x.nome, `${x.nome} (${x.tipo})`]), C.saida); marca("pj-malha", eInt ? "interna" : "externa");
      const pulam = op.medidas.filter((x) => x.nome !== p.saida && !C.medidas.includes(x.nome)).map((x) => x.nome);   // as que ficaram de fora
      q("#pj-medidas").textContent = [tr("proj.medidores"), pulam.length ? tr("proj.pulam", { nomes: pulam.join(", ") }) : ""].join(" ").trim();
      q("#pj-l-imax span").textContent = tr("proj.imax_de", { ref: refInt(C) }); poe("imax", C.limites ? un(Math.max(...C.limites.map(Math.abs)), C.unidade, 4) : ""); q("#pj-imax").placeholder = tr("proj.sem_limite");
      for (const [k, nome] of [["externa", p.saida], ["interna", C.saida]]) { const x = C[k], mk = x && x.margens; q(`#pj-malha [data-v=${k}]`).innerHTML = `${escT(tr(`proj.${k}`))} <em>${escT(nome)}</em><small>${!mk ? "–" : mk.estavel ? `${hz(mk.fc)} · ${dec(mk.pm, 0)}°` : escT(tr("proj.instavel"))}</small>`; }
    }
    q("#pj-conj-l").hidden = cas() || op.conjuntos.length < 2; lista("pj-conjunto", op.conjuntos.map((c) => [c.id, Object.values(c.nomes).join(", ")]), r.conjunto);
    marca("pj-tipo", painel ? "" : r.tipo || spec().tipo); q("#pj-tipo").hidden = painel;
    poe("fc", hz(painel ? m && m.fc : spec().fc || r.fc)); poe("pm", `${dec(painel ? m && m.pm : spec().pm || r.pm, painel ? 1 : 0)}°`);
    const temPolo = !painel && (r.tipo === "type2" || r.tipo === "type3"); q("#pj-l-fp").hidden = !temPolo; if (temPolo) poe("fp", spec().fp ? hz(spec().fp) : tr("proj.auto"));
    const [a, b] = faixaFc(), fc = (painel ? m && m.fc : spec().fc || r.fc) || a, pm = (painel ? m && m.pm : spec().pm || r.pm) || 60;
    if (document.activeElement !== q("#pj-fc-r")) q("#pj-fc-r").value = 1000 * Math.log(Math.min(Math.max(fc, a), b) / a) / Math.log(b / a);
    if (document.activeElement !== q("#pj-pm-r")) q("#pj-pm-r").value = 1000 * (Math.min(Math.max(pm, 10), 85) - 10) / 75;
    const c = r.compensador;
    q("#pj-comp").innerHTML = c ? (c.fz2 || c.fp1 ? [["ki", un(c.ki, "1/s")], [tr("proj.zeros"), [c.fz1, c.fz2].filter(Boolean).map(hz)], [tr("proj.polos"), [c.fp1, c.fp2].filter(Boolean).map(hz)]] :
      [["Kp", un(r.kp, "")], ["Ki", un(c.ki, "1/s")]]).map(([n, v]) => `<tr><th>${n}</th><td>${Array.isArray(v) ? (v.length === 2 && v[0] === v[1] ? `${v[0]} (${escT(tr("proj.dois"))})` : v.join(" · ") || "–") : v}</td></tr>`).join("") : "";
    // a amostragem
    marca("pj-digital", st.est.digital === false ? "0" : "1"); q("#pj-l-Ts").hidden = q("#pj-ts-dica").hidden = st.est.digital === false;
    if (r.Ts) poe("Ts", seg(r.Ts)); if (r.atraso != null) poe("atraso", seg(r.atraso));
    q("#pj-ts-dica").textContent = st.est.Ts || st.est.atraso != null ? tr("proj.ts_mudado", { ts: seg(r.Ts_painel) }) : tr("proj.ts_painel");
    // no circuito
    const pn = r.painel, temGanhos = op.conjuntos.length > 0, atuais = Object.fromEntries(((ctl.dados && ctl.dados.controle.parametros) || []).map((x) => [x.nome, x.valor]));
    const mostra = pn && pn.parametros.filter((x) => x.valor || atuais[x.nome] !== 0);   // (um zero ou polo que não existe, e já está em 0 no painel, só encheria a tabela)
    q("#pj-par").innerHTML = pn ? `<tr><th></th><th>${escT(tr("proj.col_painel"))}</th><th>${escT(tr("proj.col_projeto"))}</th></tr>` + mostra.map((x) =>
      `<tr${x.nome in atuais && Math.abs(atuais[x.nome] - x.valor) <= 1e-4 * Math.abs(x.valor) ? "" : ' class="muda"'}><th><code>${escT(x.nome)}</code></th><td>${x.nome in atuais ? un(atuais[x.nome], x.unidade || "") : "–"}</td><td>${un(x.valor, x.unidade)}</td></tr>`).join("") : "";
    const semAtu = !dig && chave && !p.aciona, longe = pn && refLonge();
    q("#pj-sinc").className = `pj-sinc ${pn && pn.igual && temGanhos && !longe ? "ok" : ""}`;
    const cc = (ctl.dados && ctl.dados.controle) || {};
    q("#pj-sinc").textContent = !pn ? "" : dig && !temGanhos ? tr("proj.s_digitada") : pn.troca_forma ? tr("proj.s_troca") : temGanhos && pn.igual && longe ? tr("proj.s_ref", { ref: longe.nome, de: un(longe.de, unidS(), 4), para: un(longe.para, unidS(), 4) }) : temGanhos ? tr(!pn.igual ? "proj.s_difere" : cc.ativo ? "proj.s_igual" : "proj.s_igual_desl", { ling: cc.c && cc.c.usar ? "C" : "Python" }) : semAtu ? tr("proj.s_sem_atu") : tr("proj.s_sem");
    const preso = travado() || st.simulando;
    q("#pj-usa").hidden = !temGanhos || !!(pn && pn.troca_forma); q("#pj-usa").disabled = !pn || (pn.igual && !longe) || preso;
    q("#pj-cria").hidden = dig || semAtu || !chave || (temGanhos && !(pn && pn.troca_forma)); q("#pj-cria").disabled = !pn || preso;
    q("#pj-simula").hidden = dig || !temGanhos || !!(pn && pn.troca_forma); q("#pj-simula").disabled = !pn || preso; q("#pj-simula").textContent = tr(pn && (!pn.igual || longe) ? "proj.simula_com" : "proj.simula");
    q("#pj-codigo").hidden = dig || !temGanhos || !cc.ativo; q("#pj-ver").textContent = tr("proj.ver", { arq: cc.c && cc.c.usar ? "controle.c" : "controle.py" }); q("#pj-exporta").hidden = !(cc.c && cc.c.usar); q("#pj-exporta").disabled = preso;
    const cv = compVale();
    q("#pj-compara").textContent = st.simulando ? tr("proj.simulando") : cv ? tr("proj.compara_ok", { dif: un(cv.diferenca, unidS(), 2), pct: dec(100 * cv.rel, 1), deg: un(Math.abs(cv.tamanho), unidS(), 3) }) + (cv.dt && cv.dt < 0.99 * lerNumero(sim.par.dt) ? ` ${tr("proj.compara_passo", { dt: seg(cv.dt) })}` : "") + (cv.avisos || []).map((x) => ` ${x}`).join("") : st.compMsg;
    q("#pj-compara").classList.toggle("aviso", !!(cv && (cv.avisos || []).length));
    resumo(r, m); explica(r, m, p);
    poeDobras({ malhas: miniMalhas, planta: dig ? tr("proj.f_digitada") : p.saida ? `${(op.comandos.find((c) => c.id === p.comando) || {}).rotulo || ""} → ${p.saida}` : "", sintonia: C && C.externa && C.interna ? ["externa", "interna"].map((k) => `${tr(`proj.${k}`)} ${C[k].margens.estavel ? hz(C[k].margens.fc) : tr("proj.instavel")}`).join(" · ") : m && m.estavel ? `${painel ? "" : tr(`proj.${r.tipo}`) + " · "}${hz(m.fc)} · ${dec(m.pm, 0)}°` : m ? tr("proj.instavel") : "",
      amostragem: st.est.digital === false ? tr("proj.analogico") : r.Ts ? `Ts ${seg(r.Ts)} · ${tr("proj.atraso").toLowerCase()} ${seg(r.atraso)}` : "", no_circuito: !pn ? "" : tr(pn.igual && temGanhos ? "proj.mini_igual" : "proj.mini_difere") });   // i18n-ok (símbolos)
    const graficos = () => { grafBode(r); grafRaizes(r); grafDegrau(r, cv); };
    mede(); graficos(); if (mede()) graficos();
    const [ka, kb] = faixaK(); if (document.activeElement !== q("#pj-k-r")) q("#pj-k-r").value = 1000 * Math.log(st.k / ka) / Math.log(kb / ka);
    q("#pj-k-nota").textContent = st.k !== 1 && m && m.fc ? tr("proj.k_nota", { k: dec(st.k, 2), fc: hz(m.fc) }) : "";
    q("#pj-k").textContent = `${dec(st.k, 2)}×`; q("#pj-k1").style.visibility = st.k === 1 ? "hidden" : "";
  }
  function resumo(r, m) {
    if (cas() && r.cascata && !r.erro) {
      const C = r.cascata; q("#pj-resumo").innerHTML = [["externa", r.planta.saida], ["interna", C.saida]].map(([k, nome]) => { const x = C[k] && C[k].margens; return !x ? "" : `<span title="${escT(tr("proj.t_tres"))}" class="pj-r2 ${!x.estavel || x.pm < 30 ? "ruim" : x.pm < 45 ? "medio" : "bom"}"><em>${escT(nome)}</em> <b>${x.estavel ? `${hz(x.fc)} · ${dec(x.pm, 0)}° · ${x.gm ? `${dec(x.gm)}×` : "∞"}` : escT(tr("proj.instavel"))}</b></span>`; }).join("");   // i18n-ok (símbolos)
      return;
    }
    q("#pj-resumo").innerHTML = !m || r.erro ? "" : m.estavel ? `<span>${escT(tr("proj.fc"))} <b>${hz(m.fc)}</b></span><span class="${m.pm < 30 ? "ruim" : m.pm < 45 ? "medio" : "bom"}">${escT(tr("proj.pm"))} <b>${dec(m.pm)}°</b></span><span class="${m.gm && m.gm < 2 ? "medio" : "bom"}">${escT(tr("proj.gm"))} <b>${m.gm ? `${dec(m.gm)}×` : "∞"}</b></span>`
      : `<span class="ruim"><b>${escT(tr("proj.instavel"))}</b></span>`;
  }
  function explica(r, m, p) {                            // o que esta malha faz, em frases
    const f = [], C = cas() ? r.cascata : null;
    if (m && !r.erro) {
      if (!m.estavel) f.push(tr("proj.x_instavel"));
      else {
        f.push(tr("proj.x_cruza", { fc: hz(m.fc), pm: dec(m.pm, 0) }) + " " + tr(m.pm < 30 ? "proj.x_pm_baixa" : m.pm < 45 ? "proj.x_pm_media" : m.pm <= 72 ? "proj.x_pm_boa" : "proj.x_pm_alta"));
        if ((m.cruzamentos || []).length > 1) f.push(tr("proj.x_varias", { quantos: m.cruzamentos.length }));
        const o = C && (naInt() ? C.externa : C.interna), mo = o && o.margens;
        if (mo && mo.estavel && mo.fc && m.fc) {
          const n = naInt() ? m.fc / mo.fc : mo.fc / m.fc; f.push(tr(naInt() ? "proj.x_externa" : "proj.x_interna", { nome: naInt() ? p.saida : C.saida, fc: hz(mo.fc), pm: dec(mo.pm, 0), n: dec(n, n < 10 ? 1 : 0) }) + (n < 4 ? " " + tr("proj.x_perto") : ""));
        }
        f.push(m.gm ? tr("proj.x_gm", { gm: dec(m.gm), fg: hz(m.fg) }) : tr("proj.x_gm_inf"));
        const d = r.degrau; if (d && d.pico != null) f.push((d.pico > 1.005 ? tr("proj.x_pico", { pct: dec(100 * (d.pico - 1), 0) }) : tr("proj.x_sem_pico")) + (d.assenta != null ? " " + tr("proj.x_assenta", { t: seg(d.assenta) }) : ""));
        const longe = d && d.assenta == null && d.y.length ? Math.abs(1 - (d.y[d.y.length - 1] - d.y0) / d.tamanho) : 0, c = r.compensador || {};
        if (longe > 0.02) f.push(tr("proj.x_lento", { t: seg(d.tempo), pct: dec(100 * longe, 0) }) + (c.fz2 && c.fz2 < m.fc / 30 ? " " + tr("proj.x_lento_zeros", { fz: hz(Math.min(c.fz1, c.fz2)) }) : ""));
        if (d && d.satura) f.push(C && !naInt() ? tr("proj.x_satura_ref", { ref: refInt(C) }) : tr("proj.x_satura")); if (d && d.satura_d) f.push(tr("proj.x_satura"));
      }
      const fs = (r.opcoes && (st.est.fpwm || r.opcoes.fpwm)) || 0;
      if (m.fc && fs && p.tipo_comando === "chave" && m.fc > fs / 10) f.push(tr("proj.x_fc_alta", { f: hz(fs / 10) }));
      if ((p.zeros || []).some((z) => z[0] > 0)) { const w = Math.min(...p.zeros.filter((z) => z[0] > 0).map((z) => Math.hypot(...z))) / (2 * Math.PI); f.push(tr("proj.x_zero", { f: hz(w) })); }
    }
    q("#pj-texto").innerHTML = f.map((x) => `<p>${escT(x)}</p>`).join("");
  }

  // ---- os gráficos (SVG no tamanho da tela: o texto não encolhe com o desenho)
  const SVGNS = "http://www.w3.org/2000/svg";
  const no_ = (tag, at, pai, txt) => { const e = document.createElementNS(SVGNS, tag); for (const [k, v] of Object.entries(at)) e.setAttribute(k, v); if (txt != null) e.textContent = txt; if (pai) pai.appendChild(e); return e; };
  const estreito = () => caixa().clientWidth < 700;
  // em três colunas e com altura de sobra (pj-cheia), os gráficos ocupam a tela e ficam parados, e só o formulário rola; senão, a
  // altura de sempre. Num arraste a altura não muda, e a do texto é a maior já vista (uma frase a mais não mexe nos gráficos)
  const ALTURAS = { ganho: 246, fase: 206, raizes: 330, degrau: 260 };
  let altura = ALTURAS, texto = { w: 0, h: 0 };
  function mede() {                                      // true: a altura mudou
    const rolo = q(".pj-rolo"), ml = q("#pj-malhas"), livre = rolo.clientHeight - 20 - (ml.hidden ? 0 : ml.offsetHeight + 10), antes = JSON.stringify(altura), w = caixa().clientWidth; let cheia = w >= 1120 && livre >= 500 && !!(st.r && st.r.bode);
    if (st.arrasta) return false;
    if (cheia) {
      const h = (id) => +q(`#${id}`).getAttribute("height") || 0, cart = (g) => q(`.pj-g[data-g="${g}"]`).offsetHeight;
      const t = q("#pj-texto").offsetHeight + q(".pj-explica h4").offsetHeight + 32; texto = { w, h: w === texto.w ? Math.max(texto.h, t) : t };
      const bode = livre - 10 - texto.h - (cart("bode") - h("pj-ganho") - h("pj-fase")), dir = livre - 10 - (cart("raizes") - h("pj-raizes")) - (cart("degrau") - h("pj-degrau"));
      if (bode < 330 || dir < 380) cheia = false;
      else { const ganho = Math.round(0.545 * bode), raizes = Math.round(0.56 * dir); altura = { ganho, fase: bode - ganho, raizes, degrau: dir - raizes }; }
    }
    caixa().classList.toggle("pj-cheia", cheia); if (!cheia) altura = ALTURAS;
    return JSON.stringify(altura) !== antes;
  }
  function folha(id, h, x, y, { titulo, me = 52, md = 14, mt = 24, mb = 26 }) {   // x, y: {de, ate, log, marcas: [[v, texto]], finas}
    const svg = q(`#${id}`), w = Math.max(240, svg.parentElement.clientWidth - 24);
    svg.innerHTML = ""; svg.setAttribute("width", w); svg.setAttribute("height", h); svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    const L = me, R = w - md, T = mt, B = h - mb, esc = (e, a, b) => { const f = e.log ? Math.log : (v) => v, p = f(e.de), k = (b - a) / (f(e.ate) - p); return { vai: (v) => a + (f(v) - p) * k, volta: (px) => { const v = p + (px - a) / k; return e.log ? Math.exp(v) : v; } }; };
    const X = esc(x, L, R), Y = esc(y, B, T), clip = `pj-clip-${id}`;
    no_("rect", { x: L, y: T, width: R - L, height: B - T }, no_("clipPath", { id: clip }, no_("defs", {}, svg)));
    for (const v of x.finas || []) no_("line", { x1: X.vai(v), x2: X.vai(v), y1: T, y2: B, class: "fina" }, svg);
    let ult = -1e9; for (const [v, t] of x.marcas) { const px = X.vai(v); no_("line", { x1: px, x2: px, y1: T, y2: B, class: "grade" }, svg);
      if (px - ult > 8 + t.length * 5.6) { const e = no_("text", { x: Math.min(px, R - t.length * 2.6), y: B + 16, "text-anchor": "middle" }, svg, t); ult = px; e.setAttribute("class", "marca"); } }
    for (const [v, t] of y.marcas) { const py = Y.vai(v); no_("line", { x1: L, x2: R, y1: py, y2: py, class: "grade" }, svg); no_("text", { x: L - 7, y: py + 4, "text-anchor": "end", class: "marca" }, svg, t); }
    if (titulo) no_("text", { x: L, y: 14, class: "tit" }, svg, titulo);
    const g = no_("g", { "clip-path": `url(#${clip})` }, svg);
    svg._folha = { X, Y, L, R, T, B, g, svg, w, h };
    return svg._folha;
  }
  const curva = (F, xs, ys, cls, quebra = null) => { let d = "", nova = true, ax = null, ay = null;
    for (let i = 0; i < xs.length; i++) { const x = xs[i], y = ys[i]; if (x == null || y == null || !isFinite(x) || !isFinite(y)) { nova = true; continue; }
      if (!nova && quebra && quebra(ax, ay, x, y)) nova = true;
      d += `${nova ? "M" : "L"}${F.X.vai(x).toFixed(1)} ${Math.max(-9e3, Math.min(9e3, F.Y.vai(y))).toFixed(1)}`; nova = false; ax = x; ay = y; }
    return no_("path", { d, class: cls }, F.g); };
  const rotulo = (F, x, y, t, ancora = "start") => { const larg = t.length * 6.3 + 8, X = ancora === "end" ? x - larg + 4 : ancora === "middle" ? x - larg / 2 : x - 4, px = Math.max(F.L + 1, Math.min(X, F.R - larg - 1)), py = Math.max(F.T + 13, Math.min(y, F.B - 5));
    no_("rect", { x: px, y: py - 12, width: larg, height: 16, rx: 3, class: "fundo" }, F.svg); no_("text", { x: px + 4, y: py, class: "rot" }, F.svg, t); };
  const redondos = (a, b, n = 5) => { const bruto = (b - a) / n, p = 10 ** Math.floor(Math.log10(bruto)), passo = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= bruto), out = []; for (let v = Math.ceil(a / passo - 1e-9) * passo; v <= b + passo * 1e-6; v += passo) out.push(Math.abs(v) < passo * 1e-6 ? 0 : v); return out; };
  function eixoF(de, ate) { const marcas = [], finas = []; for (let e = Math.floor(Math.log10(de)); e <= Math.log10(ate); e++) for (let k = 1; k < 10; k++) { const v = k * 10 ** e; if (v < de * 0.999 || v > ate * 1.001) continue; if (k === 1) marcas.push([v, hz(v)]); else finas.push(v); }
    if (marcas.length < 2) for (const v of finas.filter((x) => /^[25]/.test(x.toExponential()))) marcas.push([v, hz(v)]); marcas.sort((a, b) => a[0] - b[0]); return { de, ate, log: true, marcas, finas }; }
  function grafBode(r) {
    const b = r.bode, m = r.margens; if (!b) { q("#pj-ganho").innerHTML = q("#pj-fase").innerHTML = ""; return; }
    const f = b.f, ate = f[f.length - 1], de = st.arrasta ? st.arrasta.de : Math.max(f[0], Math.min(m.fc ? m.fc / 200 : f[0], ate / 1000)), vis = (a) => a.filter((v, i) => v != null && f[i] >= de);
    const ex = eixoF(de, ate), alto = Math.min(100, Math.max(20, 20 * Math.ceil(Math.max(...vis(b.L), ...vis(b.G)) / 20))), baixo = Math.max(-60, Math.min(-20, 20 * Math.floor(Math.min(...vis(b.L)) / 20)));
    const H = estreito() ? [146, 122] : [altura.ganho, altura.fase], db = alto - baixo > (estreito() ? 60 : 120) ? 40 : 20, yg = { de: baixo, ate: alto, marcas: Array.from({ length: Math.floor(alto / db) - Math.ceil(baixo / db) + 1 }, (_, i) => db * (Math.ceil(baixo / db) + i)).map((v) => [v, dec(v, 0).replace("-", "−")]) };
    const F = folha("pj-ganho", H[0], ex, yg, { titulo: tr("proj.ganho_db"), mb: 8 });
    // o eixo da frequência fica embaixo da fase (as duas têm a mesma largura)
    F.svg.querySelectorAll(".marca").forEach((t) => { if (+t.getAttribute("y") > F.B) t.remove(); });
    no_("line", { x1: F.L, x2: F.R, y1: F.Y.vai(0), y2: F.Y.vai(0), class: "ref" }, F.svg);
    curva(F, f, b.G, "c3"); curva(F, f, b.C, "c4"); curva(F, f, b.L, "c1");
    const fv = vis(b.fase), pa = Math.min(90, Math.max(-90, 90 * Math.ceil(Math.max(...fv) / 90))), pb = Math.max(pa - 360, Math.min(-270, 90 * Math.floor(Math.min(...fv) / 90))), pp = estreito() && pa - pb > 270 ? 180 : 90;
    const P = folha("pj-fase", H[1], ex, { de: pb, ate: pa, marcas: Array.from({ length: Math.floor(pa / pp) - Math.ceil(pb / pp) + 1 }, (_, i) => pp * (Math.ceil(pb / pp) + i)).map((v) => [v, `${dec(v, 0).replace("-", "−")}°`]) }, { titulo: tr("proj.fase_graus") });
    no_("line", { x1: P.L, x2: P.R, y1: P.Y.vai(-180), y2: P.Y.vai(-180), class: "ref" }, P.svg);
    curva(P, f, b.fase, "c1");
    if (m.fc) { const x = F.X.vai(m.fc), fase = m.pm - 180;
      if (m.estavel && m.gm && m.fg) { const xg = F.X.vai(m.fg), y = -20 * Math.log10(m.gm); no_("line", { x1: xg, x2: xg, y1: F.Y.vai(0), y2: F.Y.vai(y), class: "margem" }, F.g); rotulo(F, xg + 8, F.Y.vai(y / 2) + 4, `${dec(m.gm)}×`); }
      no_("line", { x1: x, x2: x, y1: F.Y.vai(0), y2: F.B, class: "guia" }, F.svg); no_("line", { x1: x, x2: x, y1: P.T, y2: P.Y.vai(Math.max(fase, -180)), class: "guia" }, P.svg);
      no_("line", { x1: x, x2: x, y1: P.Y.vai(-180), y2: P.Y.vai(fase), class: "margem" }, P.g);
      rotulo(F, x + 11, F.Y.vai(0) - 9, hz(m.fc)); rotulo(P, x - 10, P.Y.vai(fase / 2 - 90) + 4, `${dec(m.pm, 0)}°`, "end");
      for (const [G, y, eixo, chave] of [[F, 0, "x", "proj.a_puxa_fc"], [P, fase, "y", "proj.a_puxa_pm"]]) { const g = no_("g", { class: `puxa ${eixo}`, "data-eixo": eixo, tabindex: 0, role: "slider", "aria-label": tr(chave), "aria-valuenow": eixo === "x" ? Math.round(m.fc) : Math.round(m.pm) }, G.svg);
        no_("circle", { cx: x, cy: G.Y.vai(y), r: 22, class: "alvo" }, g); no_("circle", { cx: x, cy: G.Y.vai(y), r: 7, class: "bola" }, g); } }
    if (st.cursor) cursorBode(st.cursor);
  }
  function cursorBode(fx) {                              // a linha do cursor nos dois, e os valores no balão
    st.cursor = fx; const r = st.r, b = r && r.bode; if (!b) return null;
    let i = b.f.findIndex((v) => v >= fx); if (i < 0) i = b.f.length - 1;
    for (const id of ["pj-ganho", "pj-fase"]) { const F = q(`#${id}`)._folha; if (!F) continue; F.svg.querySelectorAll(".cursor").forEach((e) => e.remove()); const x = F.X.vai(b.f[i]);
      no_("line", { x1: x, x2: x, y1: F.T, y2: F.B, class: "cursor" }, F.svg); }
    return `<b>${hz(b.f[i])}</b><span><i class="c1"></i>${dec(b.L[i])} dB · ${dec(b.fase[i], 0)}°</span><span><i class="c3"></i>${dec(b.G[i])} dB · ${dec(b.faseG[i], 0)}°</span><span><i class="c4"></i>${dec(b.C[i])} dB · ${dec(b.faseC[i], 0)}°</span>`;   // i18n-ok (unidades)
  }
  function balao(html, ev) { const b = q("#pj-balao"); if (!html) { b.hidden = true; return; } b.innerHTML = html; b.hidden = false; const c = caixa().getBoundingClientRect(), z = tamanho(), L = c.width / z, A = c.height / z, w = b.offsetWidth, x = (ev.clientX - c.left) / z, y = (ev.clientY - c.top) / z;
    b.style.left = `${x + 16 + w > L ? Math.max(4, x - w - 14) : x + 16}px`; b.style.top = `${Math.max(4, Math.min(y - 20, A - b.offsetHeight - 4))}px`; }
  const posX = (svg, ev) => (ev.clientX - svg.getBoundingClientRect().left) / tamanho(), posY = (svg, ev) => (ev.clientY - svg.getBoundingClientRect().top) / tamanho();
  function ligaBode(svg) {
    svg.addEventListener("pointerdown", (ev) => { const g = ev.target.closest(".puxa"); if (!g || !svg._folha) return; ev.preventDefault(); balao(null);
      const F = svg._folha; st.arrasta = { eixo: g.dataset.eixo, F, de: F.X.volta(F.L) }; svg.setPointerCapture(ev.pointerId); caixa().classList.add("pj-arrastando"); });
    svg.addEventListener("pointermove", (ev) => { const A = st.arrasta, F = svg._folha; if (!F) return;
      if (A) { if (A.eixo === "x") { const [a, b] = faixaFc(), v = +Math.min(b, Math.max(a, A.F.X.volta(posX(svg, ev)))).toPrecision(3); if (v !== spec().fc) vaiProjetar({ fc: v }); }
        else { const v = Math.round(Math.min(85, Math.max(10, A.F.Y.volta(posY(svg, ev)) + 180))); if (v !== spec().pm) vaiProjetar({ pm: v }); } return; }
      const x = posX(svg, ev); if (x < F.L || x > F.R) { some(); return; } balao(cursorBode(F.X.volta(x)), ev); });
    const some = () => { st.cursor = null; balao(null); qq(".cursor").forEach((e) => e.remove()); };
    const solta = () => { if (st.arrasta) { st.arrasta = null; caixa().classList.remove("pj-arrastando"); desenha(); } };
    svg.addEventListener("pointerup", solta); svg.addEventListener("pointercancel", solta); svg.addEventListener("pointerleave", () => { if (!st.arrasta) some(); });
    svg.addEventListener("keydown", (ev) => { const g = ev.target.closest(".puxa"), s = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[ev.key], m = st.r && st.r.margens; if (!g || !s || !m) return; ev.preventDefault(); const eixo = g.dataset.eixo;
      vaiProjetar(eixo === "x" ? { fc: +((spec().fc || m.fc) * (s > 0 ? 1.05 : 1 / 1.05)).toPrecision(3) } : { pm: Math.max(10, Math.min(85, Math.round((spec().pm || m.pm) + s))) });
      setTimeout(() => { const n = q(`.puxa[data-eixo="${eixo}"]`); if (n) n.focus(); }, 250); });
  }
  // o lugar das raízes: na malha digital, o plano z ou o s equivalente (s = ln z / Ts), em Hz
  const paraS = (re, im, Ts) => { if (!Ts) return [re / (2 * Math.PI), im / (2 * Math.PI)]; const m = Math.hypot(re, im); return m < 1e-7 ? [null, null] : [Math.log(m) / Ts / (2 * Math.PI), Math.atan2(im, re) / Ts / (2 * Math.PI)]; };
  function grafRaizes(r) {
    const z = r.raizes, m = r.margens; if (!z) { q("#pj-raizes").innerHTML = ""; return; }
    const pz = st.plano === "z" && r.Ts, mapa = pz ? (a, b) => [a, b] : (a, b) => paraS(a, b, r.Ts), h = estreito() ? 232 : altura.raizes, larg = Math.max(240, q("#pj-raizes").parentElement.clientWidth - 24) - 66, alt = h - 50;
    let ex, ey;
    if (pz) { const s = 1.18, k = larg / alt; ex = { de: -s * k, ate: s * k }; ey = { de: -s, ate: s }; if (k > 1.6) { ex = { de: -s * k + 0.0, ate: s * k }; } }
    else { const lim = z.no_limite.map(([a, b]) => mapa(a, b)).filter(([a]) => a != null && a > -1e-3 * (r.Ts ? 1 / r.Ts : 1)), pol = z.polos.map(([a, b]) => mapa(a, b)).filter(([a]) => a != null);
      const perto = pol.map(([a, b]) => Math.hypot(a, b)).sort((a, b) => a - b), ref = Math.max(...lim.map(([, b]) => Math.abs(b)), 1.6 * (m.fc || 0), perto[Math.min(perto.length - 1, 2)] || 0, 1e-9), R = 1.25 * Math.min(ref, r.Ts ? 0.5 / r.Ts : Infinity);
      ex = { de: -1.55 * R, ate: 0.55 * R }; ey = { de: -R, ate: R }; }
    const fm = (v) => (pz ? dec(v, 1).replace("-", "−") : v === 0 ? "0" : un(v, "Hz", 2).replace("-", "−"));
    ex.marcas = redondos(ex.de, ex.ate, larg < 420 ? 4 : 6).map((v) => [v, fm(v)]); ey.marcas = redondos(ey.de, ey.ate, 5).map((v) => [v, fm(v)]);
    const F = folha("pj-raizes", h, ex, ey, { titulo: tr(pz ? "proj.eixo_z" : "proj.eixo_s"), me: 58, md: 8 }), g = F.g;
    if (pz) { const c = Array.from({ length: 121 }, (_, i) => [Math.cos(i * Math.PI / 60), Math.sin(i * Math.PI / 60)]), d = c.map(([a, b], i) => `${i ? "L" : "M"}${F.X.vai(a).toFixed(1)} ${F.Y.vai(b).toFixed(1)}`).join("") + "Z";
      no_("path", { d: `M${F.L} ${F.T}H${F.R}V${F.B}H${F.L}Z${d}`, class: "instavel", "fill-rule": "evenodd" }, g); no_("path", { d, class: "ref" }, g); }
    else { no_("rect", { x: F.X.vai(0), y: F.T, width: Math.max(0, F.R - F.X.vai(0)), height: F.B - F.T, class: "instavel" }, g); no_("line", { x1: F.X.vai(0), x2: F.X.vai(0), y1: F.T, y2: F.B, class: "ref" }, g); }
    no_("text", { x: F.R - 6, y: F.B - 7, "text-anchor": "end", class: "zona" }, F.svg, tr("proj.instavel"));
    const pulo = pz ? null : (ax, ay, x, y) => Math.abs(y - ay) > (r.Ts ? 0.25 / r.Ts : Infinity);
    for (const [re, im] of z.ramos) { const p = re.map((a, i) => mapa(a, im[i])); curva(F, p.map((x) => x[0]), p.map((x) => x[1]), "c1", pulo); }
    const pontos = []; const marcaP = ([a, b], fn, tipo) => { const [x, y] = mapa(a, b); if (x == null) return; fn(F.X.vai(x), F.Y.vai(y)); pontos.push([F.X.vai(x), F.Y.vai(y), tipo, a, b]); };
    for (const p of z.abertos) marcaP(p, (x, y) => no_("path", { d: `M${x - 5} ${y - 5}l10 10M${x + 5} ${y - 5}l-10 10`, class: "aberto" }, g), "proj.p_aberto");
    for (const p of z.zeros) marcaP(p, (x, y) => no_("circle", { cx: x, cy: y, r: 5, class: "zero" }, g), "proj.p_zero");
    for (const p of z.no_limite) { const [x] = mapa(...p); if (x != null && (pz ? Math.hypot(...p) > 0.9999 : x > -1e-3 * (r.Ts ? 1 / r.Ts : m.fc || 1))) marcaP(p, (a, b) => no_("circle", { cx: a, cy: b, r: 5, class: "limite" }, g), "proj.p_limite"); }
    for (const p of z.polos) marcaP(p, (x, y) => no_("circle", { cx: x, cy: y, r: 6.5, class: "fechado" }, g), "proj.p_fechado");
    const lm = pontos.filter((p) => p[2] === "proj.p_limite").sort((a, b) => a[1] - b[1])[0]; if (lm && z.limite) rotulo(F, lm[0] - 10, lm[1] - 8, tr("proj.limite_x", { k: dec(z.limite) }), "end");
    F.svg._pontos = pontos;
  }
  function grafDegrau(r, cv) {
    const d = r.degrau; q("#pj-deg-tit").textContent = d ? tr("proj.degrau_de", { v: un(d.tamanho, unid(), 3) }) : tr("proj.v_degrau"); const leg = q("#pj-deg-leg");
    if (!d) { q("#pj-degrau").innerHTML = ""; leg.innerHTML = ""; return; }
    const C = cas() ? r.cascata : null, ext = C && !naInt(), seg2 = ext && st.ve === "u" && d.i ? d.i : [];   // na externa, a atuação é a referência da interna: a medida dela vai junto
    const y = st.ve === "u" ? d.u : d.y, extra = cv && st.ve === "y" && !naInt() ? cv.y : [], fim = d.tempo, alvo = d.y0 + d.tamanho;
    const vs = [...y, ...seg2, ...extra.filter((_, i) => cv.t[i] <= fim), ...(st.ve === "y" ? [d.y0, r.margens.estavel ? alvo : d.y0] : [])].filter((v) => v != null && isFinite(v)); let a = Math.min(...vs), b = Math.max(...vs); const folga = (b - a || Math.abs(b) * 0.1 || 1) * 0.08; a -= folga; b += folga;
    const ts = redondos(0, fim, estreito() ? 3 : 5).map((v) => [v, v ? seg(v) : "0"]), ys = redondos(a, b, 5), passo = ys.length > 1 ? ys[1] - ys[0] : 1, casas = Math.max(0, Math.min(6, Math.ceil(-Math.log10(passo) + 0.3)));
    const F = folha("pj-degrau", estreito() ? 236 : altura.degrau, { de: 0, ate: fim, marcas: ts }, { de: a, ate: b, marcas: ys.map((v) => [v, dec(v, casas).replace("-", "−")]) }, { titulo: st.ve === "u" ? ext ? eixo(refInt(C), C.unidade) : tr(unid() && r.planta.tipo_comando === "fonte" ? "proj.eixo_u_v" : "proj.eixo_u") : eixo(vista().saida || "y", unid()), me: 58 });
    if (st.ve === "y") no_("line", { x1: F.L, x2: F.R, y1: F.Y.vai(alvo), y2: F.Y.vai(alvo), class: "ref" }, F.g);
    else if (d.limites) for (const v of d.limites) no_("line", { x1: F.L, x2: F.R, y1: F.Y.vai(v), y2: F.Y.vai(v), class: "ref" }, F.g);
    if (extra.length) curva(F, cv.t, cv.y, "c2"); if (seg2.length) curva(F, d.t, d.i, "c3");
    if (st.ve === "u" && r.Ts) { const xs = [], us = []; d.t.forEach((t, i) => { xs.push(t, d.t[i + 1] ?? fim); us.push(d.u[i], d.u[i]); }); curva(F, xs, us, "c1"); } else curva(F, d.t, y, "c1");
    leg.innerHTML = seg2.length ? `<i class="c1"></i>${escT(refInt(C))}<i class="c3"></i>${escT(C.saida)}` : `<i class="c1"></i>${escT(tr("proj.leg_calc"))}${extra.length ? `<i class="c2"></i>${escT(tr("proj.leg_sim"))}` : ""}`;
    F.svg._degrau = { d, cv: extra.length ? cv : null, seg2: seg2.length ? [refInt(C), C.saida, C.unidade] : null };
  }
  function ligaBalao(svg) {
    svg.addEventListener("pointermove", (ev) => { const F = svg._folha; if (!F) return; const x = posX(svg, ev), y = posY(svg, ev);
      if (svg._degrau) { if (x < F.L || x > F.R) { balao(null); return; } const { d, cv, seg2 } = svg._degrau, t = F.X.volta(x), em = (ts, vs) => { let i = ts.findIndex((v) => v >= t); if (i < 0) i = ts.length - 1; return vs[i]; };
        const u = st.ve === "u" ? "" : unid();
        balao(`<b>${seg(t)}</b><span><i class="c1"></i>${st.ve === "u" ? `${dec(em(d.t, d.u), 4)}${seg2 ? ` ${seg2[2]}</span><span><i class="c3"></i>${dec(em(d.t, d.i), 4)} ${seg2[2]}` : ""}` : `${dec(em(d.t, d.y), 4)} ${u}`}</span>${cv ? `<span><i class="c2"></i>${dec(em(cv.t, cv.y), 4)} ${u}</span>` : ""}`, ev); return; }
      const p = (svg._pontos || []).map((k) => [Math.hypot(k[0] - x, k[1] - y), k]).sort((a, b) => a[0] - b[0])[0], Ts = st.r && st.r.Ts;
      if (!p || p[0] > 18) { balao(null); return; }
      const [, , tipo, re, im] = p[1], [sr, si_] = paraS(re, im, Ts), w = Math.hypot(sr || 0, si_ || 0);
      balao(`<b>${escT(tr(tipo))}</b>${Ts ? `<span>z = ${dec(re, 3)}${im ? ` ${im < 0 ? "−" : "+"} j${dec(Math.abs(im), 3)}` : ""}</span>` : ""}${sr != null ? `<span>${hz(w)}${tipo === "proj.p_zero" ? "" : ` · ζ = ${dec(-sr / (w || 1), 2)}`}</span>` : ""}`, ev); });
    svg.addEventListener("pointerleave", () => balao(null));
  }

  // ---- o painel e a simulação
  const compVale = () => { const c = st.comp, r = st.r; if (!c || !r || !r.painel) return null; return r.painel.parametros.every((x) => x.nome in c.parametros && Math.abs(c.parametros[x.nome] - x.valor) <= 1e-3 * Math.abs(x.valor)) ? c : null; };
  // a saída deste projeto e a referência do painel, quando não são a mesma: o projeto é para 12 V, e a simulação iria para 24 V
  function refLonge() {
    const r = st.r, pt = r && r.planta && r.planta.ponto, x = r && r.opcoes && r.opcoes.referencias.find((q1) => q1.nome === r.referencia);
    return st.est.fonte !== "digitada" && st.est.alvo != null && x && pt && pt.saida != null && Math.abs(x.valor - pt.saida) > 1e-3 * Math.max(Math.abs(pt.saida), Math.abs(x.valor)) ? { nome: x.nome, de: x.valor, para: +pt.saida.toPrecision(5), d: pt.d, i0: cas() && r.cascata ? { nome: `${r.cascata.letra}0`, valor: +r.cascata.ponto.toPrecision(4) } : null } : null;
  }
  async function gravaParametros(novos, leva = null) {   // os valores no painel: o que existe muda, o que falta entra no fim
    const c = coleta(); if (c.invalido) return false;
    if (leva) {                                          // a referência nova: o degrau dela, que é um valor absoluto, e o d0 vão junto
      novos = [...novos, { nome: leva.nome, valor: leva.para }, ...(leva.d != null && c.parametros.some((x) => x.nome === "d0") ? [{ nome: "d0", valor: +leva.d.toPrecision(4) }] : []), ...(leva.i0 ? [leva.i0] : [])];
      c.acionamentos = c.acionamentos.map((x) => (x.alvo === `p:${leva.nome}` ? { ...x, valor: +(x.valor + leva.para - leva.de).toPrecision(8) } : x));
    }
    for (const x of novos) { const i = c.parametros.findIndex((y) => y.nome === x.nome); if (i >= 0) c.parametros[i] = { ...c.parametros[i], valor: x.valor }; else c.parametros.push({ ...x }); }
    Object.assign(ctl.dados.controle, c, { projeto: { ...st.est } }); desenhaLigacoes(); return guardaControle();
  }
  async function usa() {
    const pn = st.r && st.r.painel; if (!pn || travado()) return false;
    let leva = refLonge();
    if (leva) {
      const v = { ref: leva.nome, de: un(leva.de, unidS(), 4), para: un(leva.para, unidS(), 4) };
      const s = await modal({ titulo: escT(tr("proj.usa")), texto: escT(tr("proj.usa_ref", v)), ok: escT(tr("proj.usa_ref_sim", v)), extra: [{ rotulo: escT(tr("proj.usa_ref_nao")), valor: "so" }] });
      if (!s) return false; if (s._botao) leva = null;
    }
    if (!(await gravaParametros(pn.parametros, leva))) { msg(tr("proj.nao_gravou"), "erro"); return false; }
    st.k = 1; st.est.modo = "painel"; delete st.est.imax; guarda(); msg(tr("proj.usados", { lista: listaE([...pn.parametros.map((x) => x.nome), ...(leva ? [leva.nome] : [])]) }), "ok"); pede(); return true;
  }
  // o degrau que serve para comparar: depois de a partida do circuito assentar (de zero até o valor leva umas duas vezes o tempo do degrau
  // pequeno), e grande perto do que um passo da simulação muda na largura do PWM; a simulação dura até ele acabar
  function ensaio(valor) {
    const r = st.r, d = r.degrau, n = r.planta.num, q = r.planta.den, f = st.est.fpwm || r.opcoes.fpwm || 0, arr = (x, sobe) => { const p = 10 ** (Math.floor(Math.log10(x)) - 1); return +((sobe ? Math.ceil(x / p - 1e-9) : Math.round(x / p)) * p).toPrecision(3); };
    const ganho = r.ganho_d != null ? Math.abs(r.ganho_d) : q[q.length - 1] ? Math.abs(n[n.length - 1] / q[q.length - 1]) : 0, nivel = ganho * f * (lerNumero(sim.par.dt) || 0), tf = lerNumero(sim.par.tfim) || 0.01;
    const tam = arr(Math.max(Math.abs(d.tamanho), Math.min(5 * nivel, 0.1 * Math.abs(valor)))), t = arr(Math.max(tf / 3, 2.2 * (d.assenta || d.tempo)), true), fim = t + (d.assenta ? 1.5 * d.assenta : d.tempo);
    return { tam, t, tfim: fim > tf ? arr(fim, true) : tf, muda: fim > tf };
  }
  // o passo desta rodada: se o do painel dá ao PWM larguras grossas demais para o degrau, um divisor dele, até 1 milhão de passos (se
  // nem o menor que cabe chega lá, ele mesmo: é melhor do que o do painel, e a comparação avisa)
  function passoFino(tam) {
    const r = st.r, n = r.planta.num, q = r.planta.den, f = st.est.fpwm || r.opcoes.fpwm || 0, dt = lerNumero(sim.par.dt), passos = lerNumero(sim.par.tfim) / dt;
    const nivel = (r.ganho_d != null ? Math.abs(r.ganho_d) : q[q.length - 1] ? Math.abs(n[n.length - 1] / q[q.length - 1]) : 0) * f * dt, cabem = [1, 2, 5, 10, 20, 25, 40, 50, 100].filter((x) => passos * x <= 1e6), k = cabem.find((x) => nivel / x <= Math.abs(tam) / 20) || cabem[cabem.length - 1];
    return k > 1 ? +(dt / k).toPrecision(12) : null;
  }
  function verCodigo() {                                 // o código que roda, no painel, com o circuito ao lado; o Controle do trilho volta à tela
    const c = (ctl.dados && ctl.dados.controle) || {}, arq = c.c && c.c.usar ? "controle.c" : "controle.py";
    if (larga() && !doTrilho) alarga(false); fechaTela(true); mostraArquivo(arq);
  }
  async function simulaECompara() {
    if (st.simulando || travado()) return;
    if (naInt()) { muda({ malha: "externa" }); while (st.voando || st.dePe) await new Promise((ok) => setTimeout(ok, 60)); }   // o degrau da simulação é o da referência de fora
    const r = st.r, op = r.opcoes, ref = r.referencia; if (r.erro || !r.painel) return;
    if ((!r.painel.igual || refLonge()) && !(await usa())) return;       // o botão já diz: usar os ganhos e simular
    if (!ref) { st.compMsg = tr("proj.sem_ref"); desenha(); return; }
    const valor = (op.referencias.find((x) => x.nome === ref) || {}).valor, acs = ctl.dados.controle.acionamentos || [];
    if (!acs.some((x) => x.alvo === `p:${ref}` && x.valor !== valor)) {   // sem degrau na referência, não há o que comparar: oferece um
      const e = ensaio(valor), t = e.t, novo = +(valor + e.tam).toPrecision(8);
      const s = await modal({ titulo: escT(tr("proj.simula")), texto: escT(tr("proj.simula_degrau", { ref, de: dec(valor, 4), para: dec(novo, 4), t: seg(t) }) + (e.muda ? ` ${tr("proj.simula_dura", { tfim: seg(e.tfim) })}` : "")), ok: escT(tr("proj.criar_degrau")) }); if (!s) return;
      const c = coleta(); if (c.invalido) return; c.acionamentos.push({ t, alvo: `p:${ref}`, valor: novo }); Object.assign(ctl.dados.controle, c); desenhaLigacoes(); if (!(await guardaControle())) return;
      if (e.muda) { Object.assign(sim.par, { tfim: String(e.tfim), amostras: String(amostrasDe(e.tfim, lerNumero(sim.par.amostra))) }); try { localStorage.setItem("maisim-simu-sim", JSON.stringify(sim.par)); } catch { /* vale até recarregar */ } tituloPlay(); }
    }
    st.simulando = true; st.comp = null; desenha();
    try {
      const antes = sim.ultimaRodada && sim.ultimaRodada.inicio; const ac = ctl.dados.controle.acionamentos.find((x) => x.alvo === `p:${ref}` && x.valor !== valor), fino = ac && passoFino(ac.valor - valor);
      await iniciaSim({ bancada: "0", ...(fino ? { dt: String(fino) } : {}) });   // com fim, mesmo com o Run ligado
      for (let k = 0; k < 40 && !(sim.ultimaRodada && sim.ultimaRodada.inicio !== antes); k++) await new Promise((ok) => setTimeout(ok, 150));
      if (!(sim.ultimaRodada && sim.ultimaRodada.inicio !== antes)) return;           // não começou: o motivo está na barra
      while (["preparando", "rodando", "pausada"].includes(sim.estado)) await new Promise((ok) => setTimeout(ok, 250));
    } finally { st.simulando = false; desenha(); }
    if (sim.estado === "fim") { await compara(false); q("#pj-compara").scrollIntoView({ block: "nearest" }); }
  }
  async function compara(calado) {                       // a última rodada deste circuito, se ela mudou a referência
    try { st.comp = await api("editor/controle/projeto/compara", { ...st.est }); st.compMsg = ""; } catch (e) { st.comp = null; st.compMsg = calado ? "" : e.message; }
    desenha();
  }
  // o controle inteiro, em Python e em C: o compensador da biblioteca e o laço. O PWM é o do código (um CONST no GATE; um SIGNAL de
  // pulso vira esse CONST) ou o do circuito (o código escreve a razão cíclica que ele compara com a portadora)
  async function cria() {
    const r = st.r, p = r.planta, ac = p && p.aciona; if (!ac || travado()) return;
    const conf = ctl.dados.controle, vazio = !conf.ativo && !conf.parametros.length, noCodigo = ac.modo !== "d", C = cas() ? r.cascata : null; if (!r.painel) return;
    const q0 = { atu: ac.nome, saida: p.saida, gerador: ac.gerador, ...(C ? { interna: C.saida, l: C.letra } : {}) }, texto = [tr(`proj.${vazio ? "cria_texto" : "cria_troca"}${C ? "_2" : ""}`, q0), tr(noCodigo ? "proj.cria_pwm" : "proj.cria_d", q0), ac.gerador ? tr("proj.cria_gerador", q0) : ""].join(" ");
    const s = await modal({ titulo: escT(tr("proj.cria")), texto: escT(texto), ok: escT(tr("proj.cria")), perigo: !vazio }); if (!s) return;
    let bib; try { bib = await bibliotecaControle(); } catch (e) { msg(e.message, "erro"); return; }
    clearTimeout(tGuarda); tGuarda = null;               // as escolhas vão junto, logo abaixo: guardadas depois, trariam de volta o controle de antes
    if (ac.gerador) try { await trocaGerador(ac); } catch (e) { msg(e.message, "erro"); return; }
    const c = coleta(); if (c.invalido) return;
    const tem = new Set(c.parametros.map((x) => x.nome)), letra = (p.saida.match(/[A-Za-z]/) || ["v"])[0].toLowerCase(), ref = r.referencia || `${letra}_ref`, fs = st.est.fpwm || r.opcoes.fpwm || 1 / r.Ts;
    let clk = 1e8, prd = Math.round(clk / (2 * fs)); while (prd > 60000) { clk /= 10; prd = Math.round(clk / (2 * fs)); }
    const [lo, hi] = ac.faixa || [0, 1], conta = lo === 0 && hi === 1 ? "d" : `${lo} + ${+(hi - lo).toPrecision(12)} * d`;
    const q1 = { ...q0, ref, saida_c: idC(p.saida), atu_c: idC(ac.nome), conta, fc: hz(r.margens.fc), pm: dec(r.margens.pm, 0),
      ...(C ? { interna_c: idC(C.saida), se: C.sufixos[0], si: C.sufixos[1], fcv: hz(C.externa.margens.fc), pmv: dec(C.externa.margens.pm, 0), fci: hz(C.interna.margens.fc), pmi: dec(C.interna.margens.pm, 0) } : {}) };
    const ganhos = C ? r.painel.parametros : Object.entries(r.compensador).map(([nome, v]) => ({ nome, valor: +v.toPrecision(5), unidade: nome === "ki" ? "1/s" : "Hz" }));
    const novos = [...(noCodigo ? [["f_clk", clk, "Hz"], ["TBPRD", prd, ""], ["CTRMODE", 2, ""], ["SHDWAMODE", 0, ""], ["INTSEL", 1, ""], ["DB", 0, ""]] : []), [ref, +p.ponto.saida.toPrecision(5), p.unidade], ["dmax", 0.95, ""], ["d0", +p.ponto.d.toPrecision(4), ""], ...(C ? [[`${C.letra}0`, +C.ponto.toPrecision(4), C.unidade]] : [])]
      .filter(([n]) => !tem.has(n) || n === "d0" || (C && n === `${C.letra}0`)).map(([nome, valor, unidade]) => ({ nome, valor, unidade }));
    // os ganhos do código que sai do circuito não ficam no painel: seriam de uma malha que não existe mais
    const usados = new Set([...novos, ...ganhos].map((x) => x.nome)), velhos = c.parametros.map((x) => /^ki(_\w+)$/.exec(x.nome)).filter(Boolean).flatMap(([, s]) => [`${s.slice(1)}_min`, `${s.slice(1)}_max`, `${s.slice(1)}0`]);
    c.parametros = c.parametros.filter((x) => usados.has(x.nome) || !(/^(ki|fz1|fz2|fp1|fp2)(_\w+)?$/.test(x.nome) || velhos.includes(x.nome)));
    c.acionamentos = c.acionamentos.filter((x) => !x.alvo.startsWith("p:") || x.alvo === `p:${ref}` || c.parametros.some((y) => `p:${y.nome}` === x.alvo));
    for (const x of [...novos, ...ganhos]) { const i = c.parametros.findIndex((y) => y.nome === x.nome); if (i >= 0) c.parametros[i] = { ...c.parametros[i], valor: x.valor }; else c.parametros.push(x); }
    const py = Object.assign({}, noCodigo ? bib.pwm.py : {}, bib.compensador.py), emC = Object.assign({}, noCodigo ? bib.pwm.c : {}, bib.compensador.c, { "controle.c": tr(`proj.${noCodigo ? (C ? "cod_c_2" : "cod_c") : C ? "cod_c_2d" : "cod_c_d"}`, q1) });
    const est = { ...st.est, modo: "painel", vbase: 0, comando: p.comando, saida: p.saida, ...(C ? { interna: { ...st.est.interna, saida: C.saida } } : {}) }; for (const k of ["Ts", "atraso", "conjunto", "imax"]) delete est[k];
    Object.assign(c, { ativo: true, codigo: tr(`proj.${noCodigo ? (C ? "cod_py_2" : "cod_py") : C ? "cod_py_2d" : "cod_py_d"}`, q1), arquivos: py, controladores: [], atuacoes: [ac.nome], c: { ...c.c, usar: true, arquivos: emC }, atraso: { modo: noCodigo ? "logo" : "amostra", tempo: 0 }, projeto: est }, noCodigo ? {} : { Ts: +(1 / fs).toPrecision(6) });
    try { ctl.dados = await api("editor/controle", { controle: c }); } catch (e) { msg(e.message, "erro"); return; }
    ctl.lista = ["controle.py", ...Object.keys(ctl.dados.controle.arquivos || {}).sort()]; st.k = 1; await recarregaControle(); msg(tr("proj.criado"), "ok"); avisa("controle");
  }
  async function trocaGerador(ac) {                      // o SIGNAL de pulso vira um CONST no mesmo lugar, com o mesmo nome na ligação
    const usados = new Set(Object.values(dados.folhas).flatMap((f) => f.elementos.map((e) => e.nome))); let k = 1; while (usados.has(`CONST.${k}`)) k++;
    const nome = `CONST.${k}`, descr = tr("proj.d_gerador", { gerador: ac.gerador, nome });
    novoEstado(await api("editor/cmds", { cmds: [{ op: "DELETE", args: [ac.gerador] }, { op: "CREATE", args: [nome, ac.x, ac.y, "CONST"] }, { op: "OUTNODE", args: [nome, 0, ac.rotulo] }], descr }));
    const ponta = () => { const e = dados.folhas["0"].elementos.find((x) => x.nome === nome), q = e && e.terminais[0]; return q && q.x === ac.ponta[0] && q.y === ac.ponta[1]; };
    for (let i = 0; i < 3 && !ponta(); i++) novoEstado(await api("editor/cmd", { op: "ROTATE", args: [nome], descr }));   // o SIGNAL estava girado
    ctl.dados = await api("editor/controle");
  }
  const idC = (n) => String(n).replace(/[^A-Za-z0-9_]/g, "_");   // o nome no maisim_sinais.h (sinais_c.ident)

  // ---- a vida da tela
  let tam = null;
  // larga: por cima do desenho, da barra de cima para baixo (a caixa muda de lugar na página; o painel Controle continua aberto
  // atrás, e fechá-lo a fecha). A escolha fica no navegador; sem escolha, ela abre larga quando o painel é estreito
  const LARGA = "maisim-simu-projeto-larga", larga = () => caixa().parentElement === document.body;
  function encosta() { const h = document.querySelector("header").getBoundingClientRect(), z = tamanho(); Object.assign(caixa().style, { left: `${h.width ? h.left / z : 0}px`, top: `${h.bottom / z}px` }); }
  function alarga(on) {
    const el = caixa(); on = on && !MOVEL;
    if (on !== larga()) { if (on) document.body.appendChild(el); else $("ctl-tabela").before(el); }
    if (on) encosta(); else el.style.left = el.style.top = "";
    el.classList.toggle("larga", on); const b = q("#pj-larga"); b.hidden = MOVEL; b.textContent = on ? "⤡" : "⤢"; b.title = tr(on ? "proj.t_estreita" : "proj.t_larga"); b.setAttribute("aria-label", b.title); b.setAttribute("aria-pressed", String(on));
    desenha();
  }
  function largaDeInicio() { let g = null; try { g = localStorage.getItem(LARGA); } catch (e) { /* sem a escolha */ } return g != null ? g === "1" : $("ctl-codigo").clientWidth < 700 && innerWidth >= 1000; }
  addEventListener("resize", () => { if (larga() && !caixa().hidden) alarga(true); });
  function abre() {
    const nova = caixa().dataset.lingua !== maisimI18n.lingua(); if (nova) monta();
    if (nova || !larga()) alarga(!!doTrilho || largaDeInicio()); poeFecha();
    if (!st.r) st.est = { ...((ctl.dados && ctl.dados.controle.projeto) || {}) };
    if (!tam && typeof ResizeObserver === "function") { let w = 0, a = 0; tam = new ResizeObserver(() => { const n = caixa().clientWidth, h = caixa().clientHeight; if (n && (Math.abs(n - w) > 3 || Math.abs(h - a) > 3)) { w = n; a = h; desenha(); } }); tam.observe(caixa()); }
    if (!abre.vigia && typeof ResizeObserver === "function") { abre.vigia = new ResizeObserver(() => { caixa().classList.toggle("sem-painel", larga() && !doTrilho && !$("painel-controle").offsetWidth); if (larga()) encosta(); }); abre.vigia.observe($("painel-controle")); abre.vigia.observe(document.querySelector("header")); }   // a barra de cima ganha e perde linhas (o aviso de uma rodada)
    desenha(); pede();
  }
  // pelo trilho (o item Controle): a tela larga, como uma página do MaiSim. O painel Controle, se estava fechado, abre atrás e fecha
  // com ela. O endereço leva projeto=1, e a página recarregada volta à tela
  let doTrilho = null;                                   // o que estava à vista antes: { painel, tabela }
  function marcaTrilho() {
    const on = !!doTrilho, q1 = new URLSearchParams(location.search); if (on) q1.set("projeto", "1"); else q1.delete("projeto");
    history.replaceState(null, "", q1.toString() ? "?" + q1 : location.pathname);
    for (const [href, v] of [["/maisim/simu/?projeto=1", on], ["/maisim/simu/", !on]]) { const a = document.querySelector(`#maisim-nav a.item[href="${href}"]`); if (a) a.classList.toggle("ativo", v); }
  }
  function poeFecha() { const b = q("#pj-fecha"); b.title = tr(doTrilho ? "proj.t_fecha_trilho" : "proj.t_fecha"); b.setAttribute("aria-label", b.title); }
  function abreTela() {
    if (doTrilho) return true;
    doTrilho = { painel: col.controle, tabela: ctl.tabela === "proj" ? null : ctl.tabela }; ctl.tabela = "proj"; guardaTabelas(); marcaTrilho();
    if (!col.controle) mostraDoca("controle");           // (na primeira vez ele lê o controle do circuito e, pronto, mostra a tela)
    if (ctl.carregado) { aplicaTabela(); desenhaAbas(); }
    return true;
  }
  function fechaTela(fica = false) {                     // fica: o painel Controle continua aberto. false: a tela não estava aberta
    if (caixa().hidden && !doTrilho) return false;
    const a = doTrilho || { painel: true, tabela: null }; saiu(); ctl.tabela = a.tabela; guardaTabelas(); aplicaTabela(); desenhaAbas();
    if (!a.painel && !fica) escondeDoca("controle");
    return true;
  }
  function saiu() { if (!doTrilho) return; doTrilho = null; marcaTrilho(); if (caixa().dataset.lingua) poeFecha(); }   // outra tabela, um arquivo ou o painel tomou o lugar da tela
  if (!VISTA_CODIGO && !VISTA_JANELA && !MOVEL) { window.abreProjeto = abreTela; window.fechaProjeto = () => (doTrilho || larga()) && fechaTela(); }   // os cliques do trilho
  // o painel mudou (um valor, o código, a IA, outro circuito): as curvas são as do que está valendo
  let sinal = "";
  function mudou(outro = false, circuito = false) {
    const c = (ctl.dados && ctl.dados.controle) || {}, novo = JSON.stringify([c.ativo, c.Ts, c.parametros, c.atuacoes, c.atraso, c.acionamentos]);
    if (!outro && !circuito && novo === sinal) return;
    sinal = novo; if (circuito) st.comp = null;            // o circuito mudou: a rodada é de antes
    if (outro) { falta = false; clearTimeout(tGuarda); tGuarda = null; st.r = null; st.k = 1; st.comp = null; st.compMsg = ""; st.tentou = false; st.outra = st.daOutra = null; st.est = { ...((ctl.dados && ctl.dados.controle.projeto) || {}) }; }
    if (ctl.tabela === "proj" && !caixa().hidden && caixa().dataset.lingua) pede();
  }
  maisimI18n.aoMudar(() => { if (caixa().dataset.lingua && ctl.tabela === "proj") { monta(); alarga(larga()); poeFecha(); pede(); } });
  return { abre, mudou, desenha, abreTela, fechaTela, saiu, noTrilho: () => !!doTrilho, passoFino, estado: st };
})();
