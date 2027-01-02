// Menu lateral do MaiSim: trilho fixo à esquerda com Início, Simu, Código e Scope.
// Servido pelo maisim-app em /maisim-nav.js e carregado pelas páginas dos módulos (/maisim/scope, /maisim/gecko, …). Aberta fora do
// MaiSim (direto na porta do módulo), a página não acha o arquivo e segue sem o menu. Páginas do React chamam
// window.maisimNav.montar() / desmontar() (só a página inicial usa; os seminários ficam sem o menu).
(() => {
  // as dicas do MaiSim no lugar da caixinha do navegador (maisim-dica.js), nas páginas que ainda não as trouxeram (a inicial, a do Gecko)
  try {
    if (!window.maisimDica && !document.querySelector('script[src$="maisim-dica.js"]')) {
      const d = document.createElement("script"); d.src = "/maisim-dica.js"; d.onerror = () => d.remove(); (document.head || document.documentElement).appendChild(d);
    }
  } catch (e) { /* sem o documento de verdade (a leitura dos dicionários no node): sem as dicas */ }
  // embutido no próprio MaiSim (a tela dividida: o quadro de fora é desta origem): sem menu. Dentro de OUTRO site (o MaiSim
  // online: a plataforma mostra o MaiSim num quadro), o MaiSim é a página de cima e tem o menu. Os textos (abaixo) valem sempre:
  // a página inicial escreve o rodapé com eles (nav.tipo_*) mesmo sem o trilho
  const dentroDoMaiSim = !(function () { try { return window.parent === window || window.parent.location.origin !== location.origin; } catch (e) { return true; } })();
  const noCelular = /[?&]movel=1(&|$)/.test(typeof location === "undefined" ? "" : location.search);   // o Figuras aberto pelo MaiSim do celular: sem o trilho do PC
  const L = 56;
  // os textos do trilho, em português e inglês (o idioma: o botão PT/EN aqui no pé, ao lado do tema; maisim-i18n.js)
  // (o motor lido na hora: a reserva da página pode passar o lugar ao de verdade depois; sem nenhum — a página do Gecko —,
  // o português daqui mesmo)
  const I = () => window.maisimI18n;
  const TXT = {
    "nav.inicio": { pt: "Início", en: "Home" },
    "nav.simu": { pt: "Simu · monte e simule", en: "Simu · build and simulate" },
    "nav.controle": { pt: "Controle · Bode, lugar das raízes e sintonia", en: "Control · Bode, root locus and tuning" },
    "nav.script": { pt: "Script · rode um .py e veja no Scope", en: "Script · run a .py and see it in the Scope" },
    "nav.codigo": { pt: "Código · o controle em outra janela", en: "Code · the control in its own window" },
    "nav.scope": { pt: "Scope · rodadas e medição", en: "Scope · runs and measurement" },
    "nav.figuras": { pt: "Figuras · figuras para artigo", en: "Figures · paper figures" },
    "nav.ia": { pt: "IA do MaiSim: as contas", en: "MaiSim AI: the accounts" },
    "nav.ia_conectadas": { pt: { one: "IA: {nomes} conectado (clique: as contas)", other: "IAs conectadas: {nomes} (clique: as contas)" },
      en: { one: "AI: {nomes} connected (click: the accounts)", other: "AIs connected: {nomes} (click: the accounts)" } },
    "nav.ia_nenhuma": { pt: "IA: nenhuma conectada (clique: conectar)", en: "AI: none connected (click: connect)" },
    "nav.conta": { pt: "Conta MaiSim e nuvem (clique: entrar)", en: "MaiSim account and cloud (click: sign in)" },
    "nav.conta_conectada": { pt: "Conta MaiSim: {email} (clique: a nuvem)", en: "MaiSim account: {email} (click: the cloud)" },
    "nav.conta_pendente": { pt: { one: "Conta MaiSim: {email} · {n} circuito para enviar (clique: a nuvem)", other: "Conta MaiSim: {email} · {n} circuitos para enviar (clique: a nuvem)" },
      en: { one: "MaiSim account: {email} · {n} circuit to upload (click: the cloud)", other: "MaiSim account: {email} · {n} circuits to upload (click: the cloud)" } },
    "nav.tema_sistema": { pt: "Tema: como o sistema (clique: claro)", en: "Theme: like the system (click: light)" },
    "nav.tema_claro": { pt: "Tema: claro (clique: escuro)", en: "Theme: light (click: dark)" },
    "nav.tema_escuro": { pt: "Tema: escuro (clique: como o sistema)", en: "Theme: dark (click: like the system)" },
    "nav.maior": { pt: "MaiSim maior", en: "MaiSim larger" },
    "nav.menor": { pt: "MaiSim menor", en: "MaiSim smaller" },
    "nav.tamanho_maior": { pt: "Tamanho do MaiSim: {pct}% (clique: maior)", en: "MaiSim size: {pct}% (click: larger)" },
    "nav.tamanho_menor": { pt: "Tamanho do MaiSim: {pct}% (clique: menor)", en: "MaiSim size: {pct}% (click: smaller)" },
    "nav.lingua": { pt: "Idioma: português (clique: English)", en: "Language: English (click: português)" },
    // a janela dos atalhos (Marcelo, 04/11: "no trilho, Atalhos com tudo isso")
    "nav.atalhos": { pt: "Atalhos do mouse e do teclado", en: "Mouse and keyboard shortcuts" },
    "atl.titulo": { pt: "Atalhos", en: "Shortcuts" }, "atl.fechar": { pt: "Fechar", en: "Close" },
    "atl.s_editor": { pt: "Editor do circuito", en: "Circuit editor" }, "atl.s_fio": { pt: "Fios e conectores", en: "Wires and connectors" },
    "atl.s_sim": { pt: "Simulação e arquivo", en: "Simulation and file" }, "atl.s_scope": { pt: "Scope", en: "Scope" },
    "atl.roda": { pt: "Roda do mouse", en: "Mouse wheel" }, "atl.d_roda": { pt: "zoom (em volta do mouse)", en: "zoom (around the mouse)" },
    "atl.roda_clic": { pt: "Roda clicada + arrastar", en: "Wheel pressed + drag" }, "atl.d_roda_clic": { pt: "move a tela (em qualquer modo)", en: "moves the view (in any mode)" },
    "atl.arrasta_vazio": { pt: "Arrastar no vazio", en: "Drag on empty space" }, "atl.d_arrasta_vazio": { pt: "move a tela", en: "moves the view" },
    "atl.arrasta_peca": { pt: "Arrastar uma peça", en: "Drag a part" }, "atl.d_arrasta_peca": { pt: "move a peça (na grade)", en: "moves the part (on the grid)" },
    "atl.seg_espaco": { pt: "Segurar a peça + Espaço", en: "Hold the part + Space" }, "atl.d_seg_espaco": { pt: "gira 90°", en: "rotates 90°" },
    "atl.seg_x": { pt: "Segurar a peça + X", en: "Hold the part + X" }, "atl.d_seg_x": { pt: "põe na horizontal; já na horizontal, espelha (180°)", en: "sets it horizontal; already horizontal, mirrors it (180°)" },
    "atl.seg_y": { pt: "Segurar a peça + Y", en: "Hold the part + Y" }, "atl.d_seg_y": { pt: "põe na vertical; já na vertical, espelha (180°)", en: "sets it vertical; already vertical, mirrors it (180°)" },
    "atl.r": { pt: "R", en: "R" }, "atl.d_r": { pt: "gira a peça selecionada", en: "rotates the selected part" },
    "atl.del": { pt: "Delete ou Backspace", en: "Delete or Backspace" }, "atl.d_del": { pt: "apaga a peça, a conexão ou a seleção", en: "deletes the part, the wire or the selection" },
    "atl.copia": { pt: "Ctrl+C · Ctrl+X · Ctrl+V", en: "Ctrl+C · Ctrl+X · Ctrl+V" }, "atl.d_copia": { pt: "copia · recorta · cola onde está o mouse", en: "copy · cut · paste where the mouse is" },
    "atl.shift": { pt: "Shift + clique · Shift + arrastar", en: "Shift + click · Shift + drag" }, "atl.d_shift": { pt: "seleciona vários (arrastar: um retângulo)", en: "selects several (drag: a rectangle)" },
    "atl.zero": { pt: "0", en: "0" }, "atl.d_zero": { pt: "ver o circuito inteiro", en: "show the whole circuit" },
    "atl.duplo_sub": { pt: "Duplo clique no subcircuito", en: "Double click on a subcircuit" }, "atl.d_duplo_sub": { pt: "abre a folha de dentro (Esc volta)", en: "opens the sheet inside (Esc goes back)" },
    "atl.esc": { pt: "Esc", en: "Esc" }, "atl.d_esc": { pt: "cancela (o fio, pôr a peça, a seleção)", en: "cancels (the wire, placing a part, the selection)" },
    "atl.w": { pt: "W", en: "W" }, "atl.d_w": { pt: "modo fio (clique em cada canto)", en: "wire mode (click each corner)" },
    "atl.fio_enter": { pt: "Enter · Backspace", en: "Enter · Backspace" }, "atl.d_fio_enter": { pt: "termina o fio · tira o último canto", en: "finishes the wire · removes the last corner" },
    "atl.c": { pt: "C", en: "C" }, "atl.d_c": { pt: "conector (rótulo: mesmo nome, mesmo nó)", en: "connector (label: same name, same node)" },
    "atl.ctrl_enter": { pt: "Ctrl+Enter", en: "Ctrl+Enter" }, "atl.d_ctrl_enter": { pt: "simula", en: "simulates" },
    "atl.espaco_sim": { pt: "Espaço (simulando)", en: "Space (while simulating)" }, "atl.d_espaco_sim": { pt: "pausa e continua", en: "pauses and continues" },
    "atl.ctrl_s": { pt: "Ctrl+S", en: "Ctrl+S" }, "atl.d_ctrl_s": { pt: "salva", en: "saves" },
    "atl.ctrl_z": { pt: "Ctrl+Z", en: "Ctrl+Z" }, "atl.d_ctrl_z": { pt: "desfaz", en: "undoes" },
    "atl.sc_arrasta": { pt: "Arrastar no gráfico", en: "Drag on a plot" }, "atl.d_sc_arrasta": { pt: "zoom (X, Y ou área, como escolhido no painel)", en: "zoom (X, Y or area, as chosen in the panel)" },
    "atl.sc_duplo": { pt: "Duplo clique no gráfico", en: "Double click on a plot" }, "atl.d_sc_duplo": { pt: "volta a ver tudo", en: "shows everything again" },
    "atl.sc_shift": { pt: "Shift + arrastar no gráfico", en: "Shift + drag on a plot" }, "atl.d_sc_shift": { pt: "escolhe o intervalo do Medir", en: "picks the Measure interval" },
    "atl.sc_esc": { pt: "Esc", en: "Esc" }, "atl.d_sc_esc": { pt: "fecha o painel expandido", en: "closes the expanded panel" },
    "atl.sc_canto": { pt: "Duplo clique no canto do painel", en: "Double click on a panel's corner" }, "atl.d_sc_canto": { pt: "volta ao tamanho padrão", en: "goes back to the default size" },
    "atl.clica_de_novo": { pt: "Clicar de novo na peça selecionada", en: "Click the selected part again" }, "atl.d_clica_de_novo": { pt: "abre o painel dela", en: "opens its panel" },
    "atl.fio_duplo": { pt: "Duplo clique", en: "Double click" }, "atl.d_fio_duplo": { pt: "termina o fio fora de um ponto de ligação", en: "finishes the wire away from a connection point" },
    "atl.s_codigo": { pt: "Código (Controle)", en: "Code (Control)" }, "atl.s_ia": { pt: "IA", en: "AI" }, "atl.s_janelas": { pt: "Listas e janelas", en: "Lists and dialogs" },
    "atl.cod_s": { pt: "Ctrl+S", en: "Ctrl+S" }, "atl.d_cod_s": { pt: "salva o código e o circuito", en: "saves the code and the circuit" },
    "atl.cod_enter": { pt: "Ctrl+Enter", en: "Ctrl+Enter" }, "atl.d_cod_enter": { pt: "simula com o código de agora", en: "simulates with the current code" },
    "atl.cod_altz": { pt: "Alt+Z", en: "Alt+Z" }, "atl.d_cod_altz": { pt: "quebra as linhas longas (liga e desliga)", en: "wraps long lines (on and off)" },
    "atl.cod_tab": { pt: "Tab", en: "Tab" }, "atl.d_cod_tab": { pt: "põe 4 espaços", en: "inserts 4 spaces" },
    "atl.cod_aba": { pt: "Duplo clique na aba de um arquivo", en: "Double click on a file tab" }, "atl.d_cod_aba": { pt: "renomeia o arquivo", en: "renames the file" },
    "atl.ia_enter": { pt: "Ctrl+Enter", en: "Ctrl+Enter" }, "atl.d_ia_enter": { pt: "envia a pergunta", en: "sends the question" },
    "atl.lista": { pt: "↑ ↓ · Enter", en: "↑ ↓ · Enter" }, "atl.d_lista": { pt: "escolhem nas sugestões (busca de componente, sinais, variáveis $)", en: "pick from the suggestions (component search, signals, $ variables)" },
    "atl.janela": { pt: "Enter · Esc", en: "Enter · Esc" }, "atl.d_janela": { pt: "confirma · fecha a janela", en: "confirms · closes the dialog" },
    // a versão sob a marca e a atualização automática (simu/atualizacao.py)
    "nav.versao_curta": { pt: "v{versao}", en: "v{versao}" },
    "nav.versao_pre": { pt: "{pre}", en: "{pre}" },                  // o "rc1" de uma versão de teste, embaixo
    "nav.versao_dica": { pt: "MaiSim {versao} · {tipo}", en: "MaiSim {versao} · {tipo}" },
    "nav.versao_nova": { pt: "MaiSim {versao} · {tipo}\nHá a {nova} (clique)", en: "MaiSim {versao} · {tipo}\n{nova} is available (click)" },
    "nav.tipo_windows": { pt: "Windows (instalado)", en: "Windows (installed)" },
    "nav.tipo_loja": { pt: "Windows (Microsoft Store)", en: "Windows (Microsoft Store)" },
    "nav.tipo_appimage": { pt: "Linux (AppImage)", en: "Linux (AppImage)" },
    "nav.tipo_fonte": { pt: "código-fonte", en: "source code" },
    "nav.tipo_pasta": { pt: "Linux ARM (pasta)", en: "Linux ARM (folder)" },
    "nav.tipo_online": { pt: "MaiSim online", en: "MaiSim online" },
    "atu.online": { pt: "No MaiSim online, a versão é a da plataforma: todo mundo usa a mesma, e ela é trocada lá.",
      en: "On MaiSim online, the version is the platform's: everyone uses the same one, and it is changed there." },
    "atu.loja": { pt: "Este MaiSim veio da Microsoft Store: é ela que baixa e instala as versões novas.",
      en: "This MaiSim came from the Microsoft Store: the Store downloads and installs new versions." },
    // a versão de programador (pelo git): "0.3.5 +2" = dois commits depois da v0.3.5 (o número só muda na release)
    "nav.versao_depois": { pt: "+{n}", en: "+{n}" },
    "nav.versao_commit": { pt: "{versao} ({commit})", en: "{versao} ({commit})" },
    "nav.versao_nova_git": { pt: { one: "MaiSim {versao} · {tipo}\n1 novidade no GitHub (clique)", other: "MaiSim {versao} · {tipo}\n{n} novidades no GitHub (clique)" },
      en: { one: "MaiSim {versao} · {tipo}\n1 new commit on GitHub (click)", other: "MaiSim {versao} · {tipo}\n{n} new commits on GitHub (click)" } },
    "atu.titulo": { pt: "MaiSim {versao} disponível", en: "MaiSim {versao} available" },
    "atu.titulo_em_dia": { pt: "Atualizações do MaiSim", en: "MaiSim updates" },
    "atu.de": { pt: "Você está na {versao} ({tipo}).", en: "You have {versao} ({tipo})." },
    "atu.em_dia": { pt: "O MaiSim {versao} é a versão mais recente neste canal.", en: "MaiSim {versao} is the latest version on this channel." },
    "atu.sem_rede": { pt: "Sem conexão com o GitHub: não deu para procurar atualizações agora.", en: "No connection to GitHub: could not look for updates now." },
    "atu.nunca": { pt: "Procurando atualizações…", en: "Looking for updates…" },
    "atu.atualizar": { pt: "Atualizar", en: "Update" },
    "atu.depois": { pt: "Depois", en: "Later" },
    "atu.fechar": { pt: "Fechar", en: "Close" },
    "atu.procurar": { pt: "Procurar agora", en: "Check now" },
    // a procura sozinha (o padrão: ligada); desligada, só o "Procurar agora" pergunta ao GitHub (a caixa do instalador do Windows é a mesma)
    "atu.sozinho": { pt: "Procurar versões novas sozinho", en: "Check for new versions automatically" },
    "atu.sozinho_d": { pt: "na partida e a cada 6 horas, o MaiSim consulta a lista de versões no GitHub, sem nenhum dado seu",
      en: "at start and every 6 hours, MaiSim reads the list of versions on GitHub, with no data about you" },
    "atu.desligada": { pt: "A procura sozinha está desligada: use Procurar agora.", en: "Automatic checking is off: use Check now." },
    "atu.canal": { pt: "Canal:", en: "Channel:" },
    "atu.canal_estavel": { pt: "estável", en: "stable" },
    "atu.canal_teste": { pt: "teste (com as versões -rc)", en: "testing (with the -rc versions)" },
    "atu.fonte": { pt: "Na versão de programador, atualize pelo git:", en: "In the developer version, update with git:" },
    "atu.aviso": { pt: "O MaiSim fecha para atualizar e abre de novo sozinho (salve antes). O arquivo é conferido pelo SHA-256.",
      en: "MaiSim closes to update and opens again by itself (save first). The file is checked against its SHA-256." },
    "atu.baixando": { pt: "Baixando a {versao}… {pct}", en: "Downloading {versao}… {pct}" },
    "atu.instalando": { pt: "Instalando a {versao}: o MaiSim fecha e abre de novo sozinho.", en: "Installing {versao}: MaiSim closes and opens again by itself." },
    "atu.reiniciando": { pt: "A {versao} está no lugar: o MaiSim fecha e abre de novo sozinho.", en: "{versao} is in place: MaiSim closes and opens again by itself." },
    "atu.erro": { pt: "Não deu para atualizar: {erro}", en: "Could not update: {erro}" },
    "atu.github": { pt: "ver no GitHub", en: "see on GitHub" },
    "atu.titulo_git": { pt: { one: "1 novidade no GitHub ({versao})", other: "{n} novidades no GitHub ({versao})" },
      en: { one: "1 new commit on GitHub ({versao})", other: "{n} new commits on GitHub ({versao})" } },
    "atu.aviso_git": { pt: "O MaiSim fecha, vai para o commit novo (git) e abre de novo sozinho (salve antes). Se os patches do Gecko mudaram, ele é montado de novo (alguns minutos).",
      en: "MaiSim closes, moves to the new commit (git) and opens again by itself (save first). If the Gecko patches changed, it is rebuilt (a few minutes)." },
    "atu.canal_teste_git": { pt: "teste (o main: tudo o que já entrou)", en: "testing (main: everything merged so far)" },
    "atu.atualizando": { pt: "Indo para a {versao} (git)…", en: "Moving to {versao} (git)…" },
    "atu.construindo": { pt: "Montando o Gecko da {versao} (os patches mudaram; alguns minutos)…", en: "Building the Gecko of {versao} (the patches changed; a few minutes)…" },
    // o MaiSim deste computador desligado com a janela aberta (o aviso fixo no alto da página)
    "fora.texto": { pt: "O MaiSim deste computador foi desligado: esta janela não salva, não simula e não fala com a nuvem. Feche esta janela e abra o MaiSim de novo pelo ícone.",
      en: "MaiSim on this computer was shut down: this window cannot save, simulate or reach the cloud. Close this window and open MaiSim again from its icon." },
    "fora.tentar": { pt: "Tentar de novo", en: "Try again" },
    "fora.voltou": { pt: "O MaiSim está no ar de novo. Recarregue esta janela para continuar.", en: "MaiSim is running again. Reload this window to continue." },
    "fora.recarregar": { pt: "Recarregar", en: "Reload" },
  };
  if (I()) I().add(TXT);
  if (window.maisimNav || dentroDoMaiSim || noCelular) return;
  const tr = (k, p) => { if (I()) return I().tr(k, p);
    let v = TXT[k] ? TXT[k].pt : k; if (typeof v === "object") v = p && p.n === 1 ? v.one : v.other;
    return p ? v.replace(/\{(\w+)\}/g, (m, x) => (x in p ? String(p[x]) : m)) : v; };
  const trocaLingua = () => { const i = I(); return !!(i && i.muda && !i.reserva); };   // o botão só com o motor de verdade
  const svg = (d) => `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
  const ITENS = [
    { href: "/", chave: "nav.inicio", ativo: (p) => p === "/",
      icone: svg('<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>') },
    // a janela do Gecko (/maisim/gecko/, a tela remota dele) saiu do trilho (18/10, Marcelo: "nem precisa mais"): o simu faz tudo
    // pelo Gecko escondido; a página continua no endereço e no cartão da página inicial, para conferir
    { href: "/maisim/simu/", chave: "nav.simu", ativo: (p, q) => (p.startsWith("/maisim/simu") && !p.startsWith("/maisim/simu/script") && !/[?&](vista=codigo|projeto=1)/.test(q)) || p.startsWith("/maisim/control"),
      icone: svg('<path d="M2.5 8h4.3l1.6-3.6 3 7.2 3-7.2 1.6 3.6h5.5v12.6H2.5z"/><path d="M9.6 13.3l6.2 3.6-6.2 3.6z" fill="currentColor" stroke="none"/>') },   // um circuito (resistor na malha) e o "simular"
    // a tela de projeto do controle (simu/static/projeto.js), larga, com o circuito aberto; no editor, abre sem recarregar a página
    { href: "/maisim/simu/?projeto=1", chave: "nav.controle", ativo: (p, q) => p.startsWith("/maisim/simu") && /[?&]projeto=1/.test(q),
      icone: svg('<path d="M4 3.5v16.5h16.5"/><path d="M7 8h3.2c4.2 0 3.6 8.5 9.8 8.5"/><circle cx="13" cy="12" r="1.7" fill="currentColor" stroke="none"/>') },   // o Bode, com o ponto do cruzamento
    // o modo script (#258): um .py que roda do começo ao fim e manda os resultados para o Scope, sem circuito
    { href: "/maisim/simu/script", chave: "nav.script", ativo: (p) => p.startsWith("/maisim/simu/script"),
      icone: svg('<path d="M6 2.8h8.6L19 7.2V21.2H6z"/><path d="M14.6 2.8v4.4H19"/><path d="M10 11.5l-2.2 2.5 2.2 2.5M13.2 11.5l2.2 2.5-2.2 2.5"/>') },   // uma folha com código
    // o código do controle numa janela só dele (para outro monitor): ligado ao circuito aberto no simu; o ▶ fica no simu
    { href: "/maisim/simu/?vista=codigo", chave: "nav.codigo", janela: "maisim-codigo", ativo: (p, q) => p.startsWith("/maisim/simu") && /[?&]vista=codigo/.test(q),
      icone: svg('<path d="M8.5 7 3.5 12l5 5M15.5 7l5 5-5 5M13.6 4.5 10.4 19.5"/>') },
    // o scope também numa janela só dele (para outro monitor, ao vivo enquanto o circuito roda)
    { href: "/maisim/scope/", chave: "nav.scope", janela: "maisim-scope", ativo: (p) => p.startsWith("/maisim/scope"),
      icone: svg('<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M5 14c2-6 3-6 4 0s2 6 4 0 3-6 4 0 2 4 2 4"/>') },
    // as figuras para artigo (Marcelo, 29/10): um módulo à parte do scope, a partir das rodadas gravadas
    { href: "/maisim/figuras/", chave: "nav.figuras", ativo: (p) => p.startsWith("/maisim/figuras"),
      icone: svg('<path d="M6 2.8h8.6L19 7.2V21.2H6z"/><path d="M14.6 2.8v4.4H19"/><path d="M8.6 17.2l2.7-3.6 2.3 2.2 3-4.6"/>') },   // uma folha com um gráfico
  ];
  // a marca do MaiSim: o diodo com o brilho de IA (public/marca/)
  const MARCA = '<path d="M1 14H4.2M18.6 14H23" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M4.2 7L17.2 14L4.2 21Z" fill="#2b2440" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M18.6 7V21" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/><path d="M10.6 0.6C11 3.3 11.7 4 14.4 4.4 11.7 4.8 11 5.5 10.6 8.2 10.2 5.5 9.5 4.8 6.8 4.4 9.5 4 10.2 3.3 10.6 0.6Z" fill="currentColor"/><path d="M15.6 1C15.75 2 16 2.25 17 2.4 16 2.55 15.75 2.8 15.6 3.8 15.45 2.8 15.2 2.55 14.2 2.4 15.2 2.25 15.45 2 15.6 1Z" fill="currentColor"/>';
  // no tema claro (#maisim-nav.claro, Marcelo 24/10): o trilho na cor do cabeçalho, com uma linha fina separando, e o diodo
  // da marca vazado como no ícone; o Gecko fica escuro. As duas @media: numa janela baixa, todos os itens cabem
  const css = `
  #maisim-nav { position:fixed; left:0; top:0; bottom:0; width:${L}px; z-index:2147483000; background:#15181d;
             border-right:1px solid #2a2f37; display:flex; flex-direction:column; align-items:center; gap:6px; padding:10px 0;
             font-family:system-ui,-apple-system,"Segoe UI",sans-serif; box-sizing:border-box; }
  #maisim-nav .marca { color:#c4b5fd; font-weight:800; font-size:9.5px; letter-spacing:.1em; margin:2px 0 8px; text-decoration:none;
             display:flex; flex-direction:column; align-items:center; gap:2px; }
  #maisim-nav .marca svg { display:block; }
  #maisim-nav .versao { position:relative; margin:-8px 0 6px; padding:1px 4px; border:0; border-radius:5px; background:transparent; color:#8a94a0;
             font:500 9.5px/1.3 system-ui, sans-serif; font-variant-numeric:tabular-nums; cursor:pointer; }
  #maisim-nav .versao .pre { display:block; font-size:8.5px; line-height:1.1; opacity:.85; }
  #maisim-nav .versao:hover { color:#fff; background:#232831; } #maisim-nav .versao[hidden] { display:none; }
  #maisim-nav .versao .ponto { position:absolute; right:-3px; top:-1px; width:6px; height:6px; border-radius:50%; background:#f59e0b; display:none; }
  #maisim-nav .versao.novidade .ponto { display:block; } #maisim-nav .versao.novidade { color:#fbbf24; }
  #maisim-nav.claro .versao { color:#5b6470; } #maisim-nav.claro .versao:hover { color:#1b1f24; background:#eef0f3; } #maisim-nav.claro .versao.novidade { color:#b45309; }
  #maisim-fora { position:fixed; top:10px; left:50%; transform:translateX(-50%); z-index:2147483200; width:min(640px, calc(100vw - 24px));
             display:flex; align-items:center; gap:12px; padding:10px 14px; box-sizing:border-box; border-radius:10px; border:1px solid #d9b45a;
             background:#fff7e0; color:#3d2c00; box-shadow:0 10px 30px rgba(0,0,0,.25); font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif; }
  html[data-tema="escuro"] #maisim-fora { background:#33290f; color:#f5e6b8; border-color:#7a6224; }
  #maisim-fora p { margin:0; flex:1; }
  #maisim-fora button { font:inherit; font-size:13px; padding:6px 14px; border-radius:8px; border:1px solid #7c3aed; background:#7c3aed; color:#fff; cursor:pointer; white-space:nowrap; }
  #maisim-atu { position:fixed; inset:0; z-index:2147483100; background:rgba(15,23,42,.45); display:flex; align-items:center; justify-content:center;
             font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif; }
  #maisim-atu .caixa { width:min(560px, calc(100vw - 32px)); max-height:min(640px, calc(100vh - 32px)); display:flex; flex-direction:column; gap:10px;
             background:#fff; color:#1b1f24; border:1px solid #d9dde3; border-radius:12px; padding:18px 20px; box-shadow:0 18px 50px rgba(0,0,0,.3); box-sizing:border-box; }
  html[data-tema="escuro"] #maisim-atu .caixa { background:#1b1f26; color:#e6e9ee; border-color:#2a2f37; }
  #maisim-atu h2 { margin:0; font-size:17px; } #maisim-atu .sub { margin:0; color:#5b6470; font-size:13px; }
  html[data-tema="escuro"] #maisim-atu .sub { color:#9aa3ae; }
  #maisim-atu .notas { overflow:auto; min-height:0; flex:1 1 auto; border-top:1px solid rgba(127,127,127,.25); border-bottom:1px solid rgba(127,127,127,.25); padding:4px 2px; font-size:13px; }
  #maisim-atu .notas:empty { display:none; } #maisim-atu .notas h1, #maisim-atu .notas h2, #maisim-atu .notas h3 { font-size:14px; margin:10px 0 4px; }
  #maisim-atu .notas ul { padding-left:20px; margin:4px 0; } #maisim-atu .notas code, #maisim-atu code { font:12px ui-monospace,monospace; background:rgba(127,127,127,.15); padding:1px 4px; border-radius:4px; }
  #maisim-atu a { color:#7c3aed; } #maisim-atu .msg { margin:0; font-size:13px; } #maisim-atu .msg.falha { color:#dc2626; } #maisim-atu .msg:empty { display:none; }
  #maisim-atu .pe { display:flex; align-items:center; gap:8px; flex-wrap:wrap; } #maisim-atu .pe .procurar { margin-left:auto; }
  #maisim-atalhos { position:fixed; inset:0; z-index:2147483100; background:rgba(15,23,42,.45); display:flex; align-items:center; justify-content:center;
             font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif; }
  #maisim-atalhos .caixa { width:min(620px, calc(100vw - 32px)); max-height:min(760px, calc(100vh - 32px)); display:flex; flex-direction:column; gap:10px;
             background:#fff; color:#1b1f24; border:1px solid #d9dde3; border-radius:12px; padding:18px 20px; box-shadow:0 18px 50px rgba(0,0,0,.3); box-sizing:border-box; }
  html[data-tema="escuro"] #maisim-atalhos .caixa { background:#1b1f26; color:#e6e9ee; border-color:#2a2f37; }
  #maisim-atalhos h2 { margin:0; font-size:17px; } #maisim-atalhos .lista { overflow:auto; min-height:0; flex:1 1 auto; }
  #maisim-atalhos h3 { grid-column:1 / -1; margin:12px 0 2px; font-size:12px; letter-spacing:.06em; text-transform:uppercase; color:#7c3aed; }
  #maisim-atalhos dl { display:grid; grid-template-columns:max-content minmax(0, 1fr); gap:5px 14px; margin:0; font-size:13px; }
  #maisim-atalhos dt { margin:0; } #maisim-atalhos dd { margin:0; align-self:center; }
  #maisim-atalhos kbd { font:12px ui-monospace,monospace; background:rgba(127,127,127,.15); border:1px solid rgba(127,127,127,.3); border-radius:5px; padding:1px 6px; white-space:nowrap; }
  #maisim-atalhos .pe { display:flex; justify-content:flex-end; }
  #maisim-atalhos button { font:inherit; font-size:13px; padding:6px 14px; border-radius:8px; border:1px solid #7c3aed; background:#7c3aed; color:#fff; cursor:pointer; }
  #maisim-atu .pe label { font-size:13px; display:flex; align-items:center; gap:6px; }
  #maisim-atu .sozinho { display:flex; align-items:flex-start; gap:8px; font-size:13px; cursor:pointer; } #maisim-atu .sozinho[hidden] { display:none; }
  #maisim-atu .sozinho input { margin:2px 0 0; accent-color:#7c3aed; } #maisim-atu .sozinho small { display:block; color:#5b6470; font-size:12px; }
  html[data-tema="escuro"] #maisim-atu .sozinho small { color:#9aa3ae; }
  #maisim-atu select { width:auto !important; min-width:0; flex:0 1 auto; font:inherit; font-size:13px; padding:3px 6px; border:1px solid rgba(127,127,127,.4); border-radius:7px; background:transparent; color:inherit; }
  #maisim-atu button { font:inherit; font-size:13px; padding:6px 14px; border-radius:8px; border:1px solid rgba(127,127,127,.4); background:transparent; color:inherit; cursor:pointer; }
  #maisim-atu button.prim { background:#7c3aed; border-color:#7c3aed; color:#fff; } #maisim-atu button:disabled { opacity:.5; cursor:default; }
  #maisim-nav .item { position:relative; width:42px; height:42px; display:flex; align-items:center; justify-content:center;
             color:#aab2bd; border-radius:10px; text-decoration:none; }
  #maisim-nav .item:hover { background:#232831; color:#fff; }
  #maisim-nav .item.ativo { background:#2b2440; color:#fff; }
  #maisim-nav .item.ativo::before { content:""; position:absolute; left:-7px; top:9px; bottom:9px; width:3px; border-radius:2px; background:#8b5cf6; }
  #maisim-nav .item.fora { opacity:.35; cursor:default; }
  #maisim-nav .item::after { content:attr(data-rotulo); position:absolute; left:50px; top:50%; transform:translateY(-50%);
             white-space:nowrap; background:#15181d; color:#fff; font-size:12px; padding:4px 9px; border-radius:6px;
             border:1px solid #2a2f37; opacity:0; pointer-events:none; transition:opacity .12s; }
  #maisim-nav .item:hover::after { opacity:1; }
  @media (max-height:740px) { #maisim-nav { gap:2px; padding:6px 0; } #maisim-nav .item { height:36px; } #maisim-nav .marca { margin:0 0 7px; } }
  @media (max-height:610px) { #maisim-nav { gap:0; padding:3px 0; } #maisim-nav .item { height:31px; } #maisim-nav .item svg { width:19px; } #maisim-nav .escala .item { height:20px; } }
  body.com-maisim-nav { padding-left:${L}px !important; box-sizing:border-box; }
  #maisim-nav .item.ia { margin-top:auto; }
  #maisim-nav .item.conta[hidden] { display:none; } #maisim-nav .item.conta svg { width:24px; }
  #maisim-nav .item.conta .ponto { position:absolute; right:5px; top:6px; width:8px; height:8px; border-radius:50%; background:#22c55e;
             box-shadow:0 0 0 2px #15181d; display:none; } #maisim-nav .item.conta.conectada .ponto { display:block; }
  #maisim-nav .item.conta.conectada.pendente .ponto { right:2px; top:3px; width:13px; height:13px; }
  #maisim-nav .item.conta.conectada.pendente .ponto::after { content:"↑"; display:block; color:#fff; font:700 10px/13px system-ui, sans-serif; text-align:center; }
  #maisim-nav .item.ia .ponto { position:absolute; right:6px; top:6px; width:8px; height:8px; border-radius:50%; background:#22c55e;
             box-shadow:0 0 0 2px #15181d; display:none; } #maisim-nav .item.ia.conectada .ponto { display:block; }
  #maisim-nav .escala { display:flex; flex-direction:column; align-items:center; gap:1px; }
  #maisim-nav .escala .item { height:26px; border:0; background:transparent; cursor:pointer; font:600 17px/1 system-ui, sans-serif; }
  #maisim-nav .escala .item:disabled { opacity:.3; cursor:default; } #maisim-nav .escala .item:disabled:hover { background:transparent; color:#aab2bd; }
  #maisim-nav .escala .pct { color:#8a94a0; font-size:10px; font-variant-numeric:tabular-nums; }
  #maisim-nav .tema, #maisim-nav .atalhos { border:0; background:transparent; cursor:pointer; font:inherit; }
  #maisim-nav .lingua[hidden] { display:none; }
  #maisim-nav .lingua { border:0; background:transparent; cursor:pointer; font:600 12px/1 system-ui, sans-serif; letter-spacing:.04em; }
  #maisim-nav.claro { background:#ffffff; border-right-color:#d9dde3; }
  #maisim-nav.claro .marca { color:#6d28d9; }
  #maisim-nav.claro .marca svg path:nth-of-type(2) { fill:none; }
  #maisim-nav.claro .item { color:#5b6470; }
  #maisim-nav.claro .item:hover { background:#eef0f3; color:#1b1f24; }
  #maisim-nav.claro .item.ativo { background:#ede9fe; color:#6d28d9; }
  #maisim-nav.claro .item.ia .ponto, #maisim-nav.claro .item.conta .ponto { box-shadow:0 0 0 2px #ffffff; }
  #maisim-nav.claro .escala .item:disabled:hover { color:#5b6470; }
  #maisim-nav.claro .escala .pct { color:#5b6470; }`;
  // tema do MaiSim inteiro: sistema (segue o Windows), claro ou escuro. Guardado no navegador (localStorage "maisim-tema", o mesmo
  // para todas as páginas do MaiSim na porta dele); aplicado em <html data-tema="claro|escuro">; as páginas ouvem "maisim-tema"
  const TEMAS = ["sistema", "claro", "escuro"];
  const ICONE_TEMA = {
    sistema: svg('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>'),
    claro: svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
    escuro: svg('<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>') };
  const escolhaTema = () => { try { const t = localStorage.getItem("maisim-tema"); return TEMAS.includes(t) ? t : "sistema"; } catch (e) { return "sistema"; } };
  const midiaEscura = window.matchMedia ? matchMedia("(prefers-color-scheme: dark)") : null;
  function aplicaTema() {
    const t = escolhaTema(), escuro = t === "escuro" || (t === "sistema" && !!(midiaEscura && midiaEscura.matches));
    const antes = document.documentElement.dataset.tema;
    document.documentElement.dataset.tema = escuro ? "escuro" : "claro";
    const cor = document.querySelector('meta[name="theme-color"]');   // a barra da janela do app acompanha (cada página diz as
    if (cor && cor.dataset.claro) cor.setAttribute("content", escuro ? cor.dataset.escuro : cor.dataset.claro);   // suas duas cores)
    const nav = document.getElementById("maisim-nav");   // o trilho claro no tema claro (fora a página do Gecko, sempre escura)
    if (nav) nav.classList.toggle("claro", !escuro && comEscala());
    const b = document.querySelector("#maisim-nav .tema");
    if (b) { b.innerHTML = ICONE_TEMA[t]; b.dataset.rotulo = tr(`nav.tema_${t}`); b.setAttribute("aria-label", tr(`nav.tema_${t}`)); }
    if (antes !== document.documentElement.dataset.tema) window.dispatchEvent(new CustomEvent("maisim-tema", { detail: { tema: document.documentElement.dataset.tema, escolha: t } }));
  }
  // tamanho do MaiSim (o nosso "zoom", independente do do navegador): + e − no pé do trilho, de 80 % a 140 %, guardado no
  // navegador (localStorage "maisim-escala") como o tema; zoom do CSS na página inteira (o desenho e o editor acertam o
  // clique: conferido). Fora: /maisim/gecko (a tela remota do Gecko ficaria borrada) e as páginas sem o trilho (seminários,
  // que têm o A−/A+ deles)
  const ESCALAS = [0.8, 0.9, 1, 1.1, 1.25, 1.4];
  const escolhaEscala = () => { try { const v = parseFloat(localStorage.getItem("maisim-escala")); return ESCALAS.includes(v) ? v : 1; } catch (e) { return 1; } };
  const comEscala = () => !location.pathname.startsWith("/maisim/gecko");
  function aplicaEscala() {
    const v = document.getElementById("maisim-nav") && comEscala() ? escolhaEscala() : 1, raiz = document.documentElement;
    const antes = parseFloat(raiz.style.zoom) || 1;
    if (v === 1) raiz.style.removeProperty("zoom"); else raiz.style.zoom = String(v);
    const n = document.querySelector("#maisim-nav .escala");
    if (n) {
      n.querySelector(".pct").textContent = `${Math.round(v * 100)}%`;
      const k = ESCALAS.indexOf(v);
      n.querySelector(".mais").disabled = k === ESCALAS.length - 1; n.querySelector(".menos").disabled = k <= 0;
      n.querySelector(".mais").dataset.rotulo = tr("nav.tamanho_maior", { pct: Math.round(v * 100) });
      n.querySelector(".menos").dataset.rotulo = tr("nav.tamanho_menor", { pct: Math.round(v * 100) });
    }
    if (antes !== v) { window.dispatchEvent(new CustomEvent("maisim-escala", { detail: { escala: v } })); window.dispatchEvent(new Event("resize")); }
  }
  function mudaEscala(passo) {
    const k = Math.max(0, Math.min(ESCALAS.length - 1, ESCALAS.indexOf(escolhaEscala()) + passo));
    try { localStorage.setItem("maisim-escala", String(ESCALAS[k])); } catch (e) { /* só nesta página */ }
    aplicaEscala();
  }
  window.addEventListener("storage", (e) => { if (e.key === "maisim-escala") aplicaEscala(); });   // outra aba do MaiSim mudou o tamanho
  // a IA no pé do trilho (Marcelo, 23/10): a bolinha verde quando alguma IA está conectada; o clique abre a janela das contas
  // (no simu, na hora; nas outras páginas, a mesma janela por cima delas: janelaAqui). A situação vem do simu (o Claude leva ~0,5 s:
  // chama o claude) — ao abrir, ao voltar à aba e a cada 2 min, em segundo plano; na hora, quando um login entra ou sai (o
  // simu avisa: maisim-ia-logados). A janela à parte (janela=1) não mostra o trilho: não pergunta
  const ICONE_ATALHOS = svg('<rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7.5 14h9"/>');
  // as linhas da janela dos atalhos: [seção, [[teclas, o que fazem], …]] (as chaves dos textos acima)
  const ATALHOS = [["atl.s_editor", ["roda", "roda_clic", "arrasta_vazio", "arrasta_peca", "seg_espaco", "seg_x", "seg_y", "r", "del", "copia", "shift", "zero", "clica_de_novo", "duplo_sub", "esc"]],
    ["atl.s_fio", ["w", "fio_enter", "fio_duplo", "c"]], ["atl.s_sim", ["ctrl_enter", "espaco_sim", "ctrl_s", "ctrl_z"]],
    ["atl.s_codigo", ["cod_s", "cod_enter", "cod_altz", "cod_tab", "cod_aba"]], ["atl.s_ia", ["ia_enter"]],
    ["atl.s_scope", ["sc_arrasta", "sc_duplo", "sc_shift", "sc_canto", "sc_esc"]], ["atl.s_janelas", ["lista", "janela"]]];
  const ICONE_IA = svg('<path d="M4.5 4.5h15a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-8.5l-4.5 3.6v-3.6h-2a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2z"/><path d="M6.5 11h2.2M15.6 11h1.9M8.7 8.2l5.6 2.8-5.6 2.8z"/><path d="M15.6 8.2v5.6"/>');
  let ultimaIA = 0, ultimasIAs = null;
  const rotuloIA = (nomes) => (nomes.length ? tr("nav.ia_conectadas", { n: nomes.length, nomes: nomes.join(", ") }) : tr("nav.ia_nenhuma"));   // "IAs conectadas: Claude, DeepSeek"
  const soJanela = () => new URLSearchParams(location.search).get("janela") === "1";
  async function situacaoIA(agora) {
    const a = document.querySelector("#maisim-nav .item.ia");
    if (!a || soJanela() || document.hidden || (!agora && Date.now() - ultimaIA < 20000)) return;
    ultimaIA = Date.now();
    try {
      const [e, ias] = await Promise.all([fetch("/maisim/simu/claude/estado").then((r) => r.json()), fetch("/maisim/simu/claude/ias").then((r) => r.json())]);
      const nomes = [e && e.logado ? "Claude" : null, ...(ias || []).filter((x) => x.estado && x.estado.logado).map((x) => x.nome)].filter(Boolean);
      ultimasIAs = nomes;
      const rot = rotuloIA(nomes);
      a.classList.toggle("conectada", nomes.length > 0); a.dataset.rotulo = rot; a.setAttribute("aria-label", rot);
    } catch (err) { /* sem o simu no ar: fica como estava */ }
  }
  setInterval(situacaoIA, 120000);
  // a conta MaiSim (desktop) logo abaixo da IA: a nuvem, com a bolinha verde quando conectada; o clique abre a janela da conta
  // (no simu, na hora; nas outras páginas, a mesma janela por cima delas: janelaAqui). No MaiSim online ela não aparece (a conta já é
  // a do maisim.io). O simu avisa quando entra ou sai (maisim-conta), aqui e nas outras abas
  const ICONE_CONTA = `<svg viewBox="0 0 32 24" width="24" height="18" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">
    <path d="M8.5 21.5H24a5.5 5.5 0 0 0 .6-10.97A8 8 0 0 0 9.3 8.6 6.5 6.5 0 0 0 8.5 21.5Z" stroke-width="1.9"/><path d="M7.5 15.5H11M20.6 15.5H24.5" stroke-width="1.7"/>
    <path d="M11 11.3L19 15.5L11 19.7Z" fill="currentColor" fill-opacity=".18" stroke-width="1.7"/><path d="M20.6 11.3V19.7" stroke-width="2"/></svg>`;
  let ultimaConta = null;
  // conectada e com circuitos daqui para enviar (o simu conta, sem rede): a bolinha verde leva a seta ↑ e o rótulo diz quantos
  const pendentesConta = (e) => (e && e.conectada ? Number(e.pendentes) || 0 : 0);
  const rotuloConta = (e) => (e && e.conectada ? tr(pendentesConta(e) ? "nav.conta_pendente" : "nav.conta_conectada", { email: e.email || "?", n: pendentesConta(e) }) : tr("nav.conta"));
  async function situacaoConta() {
    const a = document.querySelector("#maisim-nav .item.conta");
    if (!a || soJanela() || document.hidden) return;
    try {
      const e = await fetch("/maisim/simu/conta/estado").then((r) => r.json());
      ultimaConta = e;
      a.hidden = !e || !e.disponivel;
      a.classList.toggle("conectada", !!(e && e.conectada)); a.classList.toggle("pendente", pendentesConta(e) > 0);
      const r = rotuloConta(e);
      a.dataset.rotulo = r; a.setAttribute("aria-label", r);
    } catch (err) { /* sem o simu no ar: fica como estava */ }
  }
  // entrou ou saiu noutra aba: com esta escondida, a consulta fica para quando ela voltar (e a cada 2 min, como a IA)
  let contaMudou = false;
  window.addEventListener("storage", (e) => { if (e.key === "maisim-conta") { if (document.hidden) contaMudou = true; else situacaoConta(); } });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && contaMudou) { contaMudou = false; situacaoConta(); } });
  setInterval(situacaoConta, 120000);
  // um login que mudou com esta aba escondida: a consulta fica para quando ela voltar (sem esperar os 20 s entre consultas)
  let loginMudou = false;
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { situacaoIA(loginMudou); loginMudou = false; } });
  window.addEventListener("storage", (e) => { if (e.key === "maisim-ia-logados") { if (document.hidden) loginMudou = true; else situacaoIA(true); } });   // login noutra aba
  if (midiaEscura) midiaEscura.addEventListener("change", aplicaTema);
  window.addEventListener("storage", (e) => { if (e.key === "maisim-tema") aplicaTema(); });   // outra aba do MaiSim trocou o tema
  // a janela da conta (vista=conta) ou das contas da IA (vista=contas) por cima da página de agora (Marcelo, 13/12: o clique
  // na nuvem da página inicial ia ao editor, que abria o último circuito atrás da janela). O simu, num quadro transparente
  // sobre a página toda, mostra só a janela, sem abrir circuito; ele avisa (postMessage) quando ela está pronta, quando fecha
  // e quando algo nela precisa do editor (abrir um compartilhado, pedir à IA): aí esta página vai ao editor. Sem resposta em
  // 20 s (o simu fora do ar), o de antes: o editor com a janela aberta
  function janelaAqui(vista, origem) {
    if (document.getElementById("maisim-janela")) return;
    const f = document.createElement("iframe"); f.id = "maisim-janela";
    f.title = tr(vista === "conta" ? "nav.conta" : "nav.ia");
    f.style.cssText = "position:fixed;inset:0;width:100%;height:100%;border:0;margin:0;padding:0;z-index:2147483000;background:transparent;opacity:0";
    // o esquema de cores do quadro igual ao da página de dentro (o simu: color-scheme do tema): diferentes, o Chrome pinta o
    // quadro opaco e, no tema escuro, a página de agora sumia atrás de um fundo escuro inteiro
    const esquema = () => { f.style.colorScheme = document.documentElement.dataset.tema === "escuro" ? "dark" : "light"; };
    esquema();
    f.dataset.vista = vista;
    let pronta = false;
    const antes = `/maisim/simu/?${vista}=1`;
    // a página de agora fica inerte enquanto a janela está aberta: o Tab não sai do quadro para ela (escondida atrás) nem
    // chega aos links dela; o que já era inerte continua
    const inertes = [...document.body.children].filter((x) => !x.inert);
    const fecha = (focar) => {
      clearTimeout(prazo); window.removeEventListener("message", ouve); document.removeEventListener("keydown", tecla, true);
      window.removeEventListener("maisim-tema", esquema);
      for (const x of inertes) x.inert = false;
      f.remove(); situacaoConta(); situacaoIA(true);
      if (focar && origem && origem.isConnected) origem.focus();
    };
    const ouve = (ev) => {
      if (ev.origin !== location.origin || ev.source !== f.contentWindow) return;
      const m = ev.data || {}; if (m.maisim !== "janela") return;
      if (m.tipo === "pronta") { pronta = true; f.style.opacity = "1"; try { f.contentWindow.focus(); } catch (er) { /* ok */ } }
      else if (m.tipo === "fechada") fecha(true);
      else if (m.tipo === "ir" && typeof m.url === "string" && m.url.startsWith("/maisim/simu/")) { fecha(false); window.maisimNavegando = Date.now(); location.href = m.url; }
    };
    // o Esc com o foco aqui fora (ainda abrindo, ou o foco saiu do quadro) fecha; com o foco no quadro, a janela de lá cuida
    const tecla = (ev) => { if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); fecha(true); } };
    const prazo = setTimeout(() => { if (!pronta) { fecha(false); window.maisimNavegando = Date.now(); location.href = antes; } }, 20000);
    window.addEventListener("message", ouve); document.addEventListener("keydown", tecla, true); window.addEventListener("maisim-tema", esquema);
    f.src = `/maisim/simu/?vista=${vista}&janela=1`;
    for (const x of inertes) x.inert = true;
    document.body.appendChild(f);
  }
  function montar() {
    if (document.getElementById("maisim-nav")) return;
    if (!document.getElementById("maisim-nav-css")) { const s = document.createElement("style"); s.id = "maisim-nav-css"; s.textContent = css; document.head.appendChild(s); }
    const p = location.pathname, nav = document.createElement("nav");
    nav.id = "maisim-nav";
    nav.innerHTML = `<a class="marca" href="/" title="MaiSim: MaiSim"><svg viewBox="0 0 24 22" width="30" height="27.5" fill="none" aria-hidden="true">${MARCA}</svg>MaiSim</a><button class="versao" type="button" hidden><span class="txt"></span><span class="ponto"></span></button>` + ITENS.map((it) =>
      `<a class="item${it.ativo(p, location.search) ? " ativo" : ""}${it.pronto === false ? " fora" : ""}" href="${it.pronto === false ? "#" : it.href}" data-rotulo="${tr(it.chave)}"
          aria-label="${tr(it.chave)}"${it.janela ? ` data-janela="${it.janela}"` : ""}>${it.icone}</a>`).join("");
    nav.querySelectorAll("a.fora").forEach((a) => a.addEventListener("click", (e) => e.preventDefault()));
    // o código e o scope abrem numa janela à parte (a mesma, se já estiver aberta), para ir ao outro monitor; já nela, o clique fica nela
    nav.querySelectorAll("a[data-janela]").forEach((a) => a.addEventListener("click", (e) => {
      if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || a.classList.contains("ativo")) return;
      // no modo script, o Scope abre aqui mesmo, com o trilho: o Script do trilho volta ao código (Marcelo, 17/11)
      if (location.pathname.startsWith("/maisim/simu/script")) return;
      e.preventDefault(); const url = a.href + (a.href.includes("?") ? "&" : "?") + "janela=1";   // janela=1: a janela vem sem o trilho
      const w = window.open(url, a.dataset.janela, "popup,width=1200,height=900"); if (w) w.focus(); else location.href = url; }));
    // no editor, o Controle abre a tela de projeto por cima do desenho, e o Simu volta ao desenho, sem recarregar
    const aqui = (href, nome) => nav.querySelector(`a.item[href="${href}"]`).addEventListener("click", (e) => {
      if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
      if (typeof window[nome] === "function" && window[nome]()) e.preventDefault(); });
    aqui("/maisim/simu/?projeto=1", "abreProjeto"); aqui("/maisim/simu/", "fechaProjeto");
    nav.insertAdjacentHTML("beforeend", `<a class="item ia" href="/maisim/simu/?contas=1" data-rotulo="${tr("nav.ia")}" aria-label="${tr("nav.ia")}">${ICONE_IA}<span class="ponto"></span></a>`
      + `<a class="item conta" href="/maisim/simu/?conta=1" hidden data-rotulo="${tr("nav.conta")}" aria-label="${tr("nav.conta")}">${ICONE_CONTA}<span class="ponto"></span></a>`
      + (comEscala() ? `<div class="escala"><button class="item mais" type="button" aria-label="${tr("nav.maior")}">+</button>
      <span class="pct"></span><button class="item menos" type="button" aria-label="${tr("nav.menor")}">−</button></div>` : "")
      + `<button class="item lingua" type="button" hidden></button><button class="item tema" type="button"></button>`
      + `<button class="item atalhos" type="button" data-rotulo="${tr("nav.atalhos")}" aria-label="${tr("nav.atalhos")}">${ICONE_ATALHOS}</button>`);   // no pé, embaixo do tema (Marcelo, 04/11)
    const bl = nav.querySelector(".lingua");             // PT/EN: mostra o idioma de agora; o clique troca pelo outro, em todas as janelas
    bl.addEventListener("click", () => { if (trocaLingua()) I().muda(I().lingua() === "pt" ? "en" : "pt"); });
    if (comEscala()) { nav.querySelector(".mais").addEventListener("click", () => mudaEscala(1)); nav.querySelector(".menos").addEventListener("click", () => mudaEscala(-1)); }
    // a IA e a conta: no simu, a janela na hora; nas outras páginas, a mesma janela por cima desta (janelaAqui), sem ir ao editor
    nav.querySelector(".item.ia").addEventListener("click", (e) => {
      if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); if (typeof window.abreJanelaClaude === "function") window.abreJanelaClaude(); else janelaAqui("contas", e.currentTarget); });
    nav.querySelector(".item.conta").addEventListener("click", (e) => {
      if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); if (typeof window.abreJanelaConta === "function") window.abreJanelaConta(); else janelaAqui("conta", e.currentTarget); });
    nav.querySelector(".versao").addEventListener("click", abreAtualizacao);
    nav.querySelector(".atalhos").addEventListener("click", abreAtalhos);
    nav.querySelector(".tema").addEventListener("click", () => {
      const prox = TEMAS[(TEMAS.indexOf(escolhaTema()) + 1) % TEMAS.length];
      try { localStorage.setItem("maisim-tema", prox); } catch (e) { /* ok */ }
      aplicaTema();
    });
    document.body.prepend(nav);
    rotulaLingua();
    // a janela à parte (scope, código), aberta pelo trilho: sem o trilho à vista (ele continua montado: o tema e o tamanho
    // do MaiSim valem nela também, e mudam junto com as outras janelas)
    if (soJanela()) nav.style.display = "none";
    aplicaTema(); aplicaEscala();
    if (soJanela()) return;
    situacaoIA(); situacaoVersao(); situacaoConta();
    document.body.classList.add("com-maisim-nav");
    document.documentElement.style.setProperty("--maisim-nav-w", `${L}px`);
    window.dispatchEvent(new Event("resize"));            // páginas com gráficos se reajustam à largura nova
  }
  function desmontar() {
    const n = document.getElementById("maisim-nav"); if (n) n.remove();
    aplicaEscala();                                       // sem o trilho (seminário), sem o nosso zoom
    document.body.classList.remove("com-maisim-nav");
    document.documentElement.style.removeProperty("--maisim-nav-w");
    window.dispatchEvent(new Event("resize"));
  }
  // o idioma: o botão (o idioma de agora; Marcelo, 24/10: "mostrar a que está e, quando clica, mudar") e os rótulos do trilho, de novo quando muda (aqui ou noutra janela)
  function rotulaLingua() {
    const nav = document.getElementById("maisim-nav"); if (!nav) return;
    const b = nav.querySelector(".lingua");
    if (b) { b.hidden = !trocaLingua(); if (!b.hidden) { b.textContent = I().lingua() === "pt" ? "PT" : "EN"; b.dataset.rotulo = tr("nav.lingua"); b.setAttribute("aria-label", tr("nav.lingua")); } }
    nav.querySelectorAll("a.item[href]").forEach((a) => { const it = ITENS.find((x) => x.href === a.getAttribute("href"));
      if (it) { a.dataset.rotulo = tr(it.chave); a.setAttribute("aria-label", tr(it.chave)); } });
    const ia = nav.querySelector(".item.ia");
    if (ia) { const r = ultimasIAs ? rotuloIA(ultimasIAs) : tr("nav.ia"); ia.dataset.rotulo = r; ia.setAttribute("aria-label", r); }
    const ct = nav.querySelector(".item.conta");
    if (ct) { const r = rotuloConta(ultimaConta); ct.dataset.rotulo = r; ct.setAttribute("aria-label", r); }
    rotulaVersao();
    const at = nav.querySelector(".item.atalhos"); if (at) { at.dataset.rotulo = tr("nav.atalhos"); at.setAttribute("aria-label", tr("nav.atalhos")); }
    const m = nav.querySelector(".mais"), n = nav.querySelector(".menos");
    if (m) m.setAttribute("aria-label", tr("nav.maior"));
    if (n) n.setAttribute("aria-label", tr("nav.menor"));
    aplicaTema(); aplicaEscala();
  }
  // a versão sob a marca (o VERSION, pelo simu: /atualizacao) e, com uma release nova no canal escolhido, o ponto nela; o
  // clique abre a janela da atualização (as notas da release, Atualizar / Depois, o canal). A situação: ao montar e a cada
  // 10 min (o simu procura no GitHub na partida e a cada 6 h; aqui só pergunta a ele)
  let ATU = null;
  const esc = (x) => String(x).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const postAtu = (rota, corpo) => fetch(`/maisim/simu/atualizacao/${rota}`, { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" },
    body: JSON.stringify(corpo || {}) }).then((r) => r.json());
  const tipoAtu = (e) => tr(`nav.tipo_${e && ["windows", "loja", "appimage", "pasta", "fonte", "online"].includes(e.tipo) ? e.tipo : "fonte"}`);
  // a versão por extenso: na de programador, os commits depois da tag e o commit ("0.3.5 +2 (a7dffe1)")
  const versaoAtu = (e) => { const v = e.depois ? `${e.versao} ${tr("nav.versao_depois", { n: e.depois })}` : e.versao;
    return e.commit ? tr("nav.versao_commit", { versao: v, commit: e.commit }) : v; };
  const marcaAtu = (e) => (e ? `${e.versao}|${e.commit || ""}` : "");
  function rotulaVersao() {
    const b = document.querySelector("#maisim-nav .versao"); if (!b || !ATU) return;
    // uma versão de teste (0.3.2-rc1) não cabe numa linha do trilho (52 px): "v0.3.2" e, embaixo, "rc1" menor
    const [base, pre] = String(ATU.versao).split(/-(.+)/), t = b.querySelector(".txt");
    b.hidden = false; t.textContent = tr("nav.versao_curta", { versao: base });
    const embaixo = [pre ? tr("nav.versao_pre", { pre }) : "", ATU.depois ? tr("nav.versao_depois", { n: ATU.depois }) : ""].filter(Boolean).join(" ");
    if (embaixo) { const s = document.createElement("small"); s.className = "pre"; s.textContent = embaixo; t.append(s); }
    b.classList.toggle("novidade", !!ATU.nova);
    const v = versaoAtu(ATU), r = !ATU.nova ? tr("nav.versao_dica", { versao: v, tipo: tipoAtu(ATU) })
      : ATU.git ? tr("nav.versao_nova_git", { versao: v, tipo: tipoAtu(ATU), n: ATU.nova.commits || 1 })
      : tr("nav.versao_nova", { versao: v, tipo: tipoAtu(ATU), nova: ATU.nova.versao });
    b.title = r; b.setAttribute("aria-label", r);
    if (document.getElementById("maisim-atu")) pintaAtualizacao();
  }
  async function situacaoVersao() {
    try { ATU = await fetch("/maisim/simu/atualizacao", { cache: "no-store" }).then((r) => r.json()); rotulaVersao(); } catch (e) { /* sem o simu: sem a versão */ }
  }
  setInterval(() => { if (!document.hidden && !soJanela()) situacaoVersao(); }, 600000);
  // as notas da release (markdown) pelo marked do simu; o HTML de dentro vai escapado e só ficam os links http(s), numa aba nova
  let marked = null;
  const carregaMarked = () => marked || (marked = new Promise((ok) => { if (window.marked) return ok(window.marked);
    const s = document.createElement("script"); s.src = "/maisim/simu/static/marked.min.js"; s.onload = () => ok(window.marked); s.onerror = () => ok(null); document.head.appendChild(s); }));
  async function notasHTML(md, alvo) {
    const m = await carregaMarked(), seguro = String(md || "").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    alvo.innerHTML = m ? m.parse(seguro) : `<pre>${esc(md || "")}</pre>`;
    alvo.querySelectorAll("a").forEach((a) => { if (!/^https?:\/\//i.test(a.getAttribute("href") || "")) a.removeAttribute("href"); else { a.target = "_blank"; a.rel = "noopener"; } });
    alvo.querySelectorAll("img,iframe,script,style,object,embed").forEach((x) => x.remove());
  }
  let notasDe = null, acompanha = null;
  function pintaAtualizacao() {
    const j = document.getElementById("maisim-atu"); if (!j || !ATU) return;
    const n = ATU.nova, ap = ATU.aplicando, fonte = ATU.tipo === "fonte", git = fonte && ATU.git;   // git: o Atualizar da versão de programador
    const deFora = ["online", "loja"].includes(ATU.tipo);   // quem troca a versão é a plataforma ou a Microsoft Store (nem procurar, nem canal)
    j.querySelector("h2").textContent = !n ? tr("atu.titulo_em_dia") : git ? tr("atu.titulo_git", { n: n.commits || 1, versao: n.versao }) : tr("atu.titulo", { versao: n.versao });
    j.querySelector(".sub").textContent = tr("atu.de", { versao: versaoAtu(ATU), tipo: tipoAtu(ATU) });
    const notas = j.querySelector(".notas");
    if (!n) { notas.innerHTML = ""; notasDe = null; } else if (notasDe !== n.versao) { notasDe = n.versao; notasHTML(n.notas, notas); }
    let msg = "", erro = false;
    if (ap && ap.fase === "erro") { msg = tr("atu.erro", { erro: ap.erro || "" }); erro = true; }
    else if (ap && ap.fase === "baixando") msg = tr("atu.baixando", { versao: ap.versao, pct: ap.total ? `${Math.min(100, Math.round(100 * ap.feito / ap.total))}%` : "" });
    else if (ap) msg = tr({ instalando: "atu.instalando", atualizando: "atu.atualizando", construindo: "atu.construindo" }[ap.fase] || "atu.reiniciando", { versao: ap.versao });
    else if (deFora) msg = tr(ATU.tipo === "loja" ? "atu.loja" : "atu.online");
    else if (!n) msg = ATU.sem_rede ? tr("atu.sem_rede") : ATU.verificado ? tr("atu.em_dia", { versao: ATU.versao })
      : ATU.sozinho === false ? tr("atu.desligada") : tr("atu.nunca");
    const m = j.querySelector(".situacao"); m.textContent = msg; m.classList.toggle("falha", erro);   // (não o 1º .msg: o do git pull, escondido)
    const f = j.querySelector(".fonte");
    f.hidden = !(n && fonte && !git); f.innerHTML = n && fonte && !git ? `${esc(tr("atu.fonte"))} <code>git pull</code> (${esc(n.versao)})` : "";
    const av = j.querySelector(".aviso"); av.hidden = !(n && (!fonte || git) && !ap); av.textContent = tr(git ? "atu.aviso_git" : "atu.aviso");
    const g = j.querySelector(".github"); g.hidden = !(n && n.pagina && /^https?:\/\//.test(n.pagina)); if (!g.hidden) g.href = n.pagina;
    const em = ap && ap.fase !== "erro";
    j.querySelector(".atualizar").hidden = !n || (fonte && !git); j.querySelector(".atualizar").disabled = !!em;
    j.querySelector("option[value=teste]").textContent = tr(git ? "atu.canal_teste_git" : "atu.canal_teste");
    j.querySelector(".depois").textContent = tr(n ? "atu.depois" : "atu.fechar");
    j.querySelector(".procurar").hidden = !!n || deFora; j.querySelector(".pe label").style.display = deFora ? "none" : "";
    j.querySelector(".depois").style.marginLeft = n ? "auto" : ""; j.querySelector("select").value = ATU.canal; j.querySelector("select").disabled = !!em;
    const so = j.querySelector(".sozinho"); so.hidden = deFora; so.querySelector("input").checked = ATU.sozinho !== false; so.querySelector("input").disabled = !!em;
  }
  // o Atualizar visto pelas outras janelas do MaiSim (Codex, #417): a janela que acompanha a atualização marca no
  // localStorage (a mesma origem) a hora do último passo; as outras, vendo a marca recente, sabem que o MaiSim cai e volta de
  // propósito e não mostram o aviso de desligado. A marca vence sozinha em 2 min (a janela que acompanhava fechou no meio)
  const ATU_MARCA = "maisim-atualizando";
  const marcaAtualizando = (sim) => { try { if (sim) localStorage.setItem(ATU_MARCA, String(Date.now())); else localStorage.removeItem(ATU_MARCA); } catch (e) { /* sem localStorage */ } };
  const outraAtualizando = () => { try { return Date.now() - Number(localStorage.getItem(ATU_MARCA) || 0) < 120000; } catch (e) { return false; } };
  function fechaAtualizacao() { const j = document.getElementById("maisim-atu"); if (j) j.remove(); if (acompanha) marcaAtualizando(false); clearInterval(acompanha); acompanha = null; notasDe = null; }
  // durante o atualizar: a situação a cada segundo; o MaiSim cai e volta (outro processo, a versão nova): a página recarrega
  function acompanhaAtualizacao() {
    if (acompanha) return; const de = marcaAtu(ATU); marcaAtualizando(true);
    acompanha = setInterval(async () => {
      try { const e = await fetch("/maisim/simu/atualizacao", { cache: "no-store" }).then((r) => r.json());
        if (marcaAtu(e) !== de) { marcaAtualizando(false); location.reload(); return; }   // a versão nova (ou, pelo git, o commit novo) no ar
        ATU = e; rotulaVersao(); if (!e.aplicando || e.aplicando.fase === "erro") { clearInterval(acompanha); acompanha = null; marcaAtualizando(false); }
        else marcaAtualizando(true);
      } catch (err) { marcaAtualizando(true); /* desligado para atualizar: espera voltar */ }
    }, 1000);
  }
  function abreAtalhos() {
    if (document.getElementById("maisim-atalhos")) return;
    const j = document.createElement("div"); j.id = "maisim-atalhos";
    j.innerHTML = `<div class="caixa" role="dialog" aria-modal="true" aria-labelledby="maisim-atalhos-t"><h2 id="maisim-atalhos-t">${esc(tr("atl.titulo"))}</h2>
      <div class="lista"><dl>${ATALHOS.map(([s, ks]) => `<h3>${esc(tr(s))}</h3>${ks.map((k) => `<dt><kbd>${esc(tr("atl." + k))}</kbd></dt><dd>${esc(tr("atl.d_" + k))}</dd>`).join("")}`).join("")}</dl></div>
      <div class="pe"><button type="button" class="fechar prim">${esc(tr("atl.fechar"))}</button></div></div>`;
    document.body.appendChild(j);
    const fecha = () => j.remove();
    j.addEventListener("click", (e) => { if (e.target === j) fecha(); });
    j.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); fecha(); } });
    j.querySelector(".fechar").addEventListener("click", fecha); j.querySelector(".fechar").focus();
  }
  async function abreAtualizacao() {
    if (document.getElementById("maisim-atu")) return;
    const j = document.createElement("div"); j.id = "maisim-atu";
    j.innerHTML = `<div class="caixa" role="dialog" aria-modal="true" aria-labelledby="maisim-atu-t"><h2 id="maisim-atu-t"></h2><p class="sub"></p>
      <div class="notas"></div><p class="fonte msg" hidden></p><p class="aviso msg" hidden>${esc(tr("atu.aviso"))}</p><p class="msg situacao"></p>
      <label class="sozinho"><input type="checkbox"><span>${esc(tr("atu.sozinho"))}<small>${esc(tr("atu.sozinho_d"))}</small></span></label>
      <div class="pe"><label>${esc(tr("atu.canal"))} <select><option value="estavel">${esc(tr("atu.canal_estavel"))}</option><option value="teste">${esc(tr("atu.canal_teste"))}</option></select></label>
      <a class="github" target="_blank" rel="noopener" hidden>${esc(tr("atu.github"))}</a>
      <button type="button" class="procurar">${esc(tr("atu.procurar"))}</button><button type="button" class="depois"></button><button type="button" class="atualizar prim">${esc(tr("atu.atualizar"))}</button></div></div>`;
    document.body.appendChild(j);
    j.addEventListener("click", (e) => { if (e.target === j) fechaAtualizacao(); });
    j.addEventListener("keydown", (e) => { if (e.key === "Escape") fechaAtualizacao(); });
    j.querySelector(".depois").addEventListener("click", fechaAtualizacao);
    const com = async (p) => { try { const r = await p; if (r && r.versao) ATU = r; if (r && r.erro) { ATU = { ...ATU, aplicando: { fase: "erro", erro: r.erro } }; } } catch (e) { /* fica */ } rotulaVersao(); };
    j.querySelector("select").addEventListener("change", (e) => com(postAtu("canal", { canal: e.target.value })));
    j.querySelector(".sozinho input").addEventListener("change", (e) => com(postAtu("sozinho", { sozinho: e.target.checked })));
    j.querySelector(".procurar").addEventListener("click", async (e) => { e.target.disabled = true; await com(postAtu("verificar")); e.target.disabled = false; });
    j.querySelector(".atualizar").addEventListener("click", async () => { await com(postAtu("aplicar")); if (ATU.aplicando && ATU.aplicando.fase !== "erro") acompanhaAtualizacao(); });
    pintaAtualizacao(); j.querySelector(".depois").focus();
    await situacaoVersao();
    if (ATU && ATU.aplicando && ATU.aplicando.fase !== "erro") acompanhaAtualizacao();
  }
  // (pelos eventos da janela, não pelo aoMudar: valem também quando o motor de verdade chega depois da reserva)
  window.addEventListener("maisim-lingua", rotulaLingua);
  window.addEventListener("maisim-i18n-pronto", rotulaLingua);
  // o sinal de vida (app/pagina.py, /maisim/vivo): a cada 15 s, com a situação da página (à vista, escondida, congelada); ao
  // fechar (ou trocar de página), o aviso pelo sendBeacon. O lançador do "só usar" (--abrir) desliga o MaiSim quando não
  // sobra nenhuma página aberta (Marcelo, 24/10: fechou a janela, fechou o MaiSim; o ícone abre de novo)
  const novaVida = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
  let VIVA = novaVida();   // (a página que avisou que fechou não volta com o mesmo id: app/pagina.py ignora um sinal atrasado dela)
  // (a resposta: "vigiada", se há um lançador que desliga o MaiSim quando ela fechar — o aviso de "sem salvar" do simu só então)
  // o MaiSim deste computador desligado com esta janela aberta (o lançador do app achou que ela fechou, o "Desligar o MaiSim",
  // uma queda): sem servidor, nada mais funciona aqui, e a página não dizia (Marcelo, 14/12: a nuvem dava "Failed to fetch" e a
  // conta ainda aparecia conectada). O sinal de vida sem resposta nenhuma (o fetch recusado, não um erro HTTP) duas vezes
  // seguidas (a ponte Windows ↔ WSL às vezes derruba um pedido): o aviso fixo no alto. Só no MaiSim com o lançador vigiando (o
  // app instalado: alguma resposta disse "vigiada"), e nunca durante o Atualizar (ele desliga e sobe de novo de propósito, e a
  // página recarrega sozinha). Voltou (o ícone abriu o MaiSim de novo na mesma porta): o aviso pede para recarregar.
  let foiVigiada = false, semResposta = 0;
  const atualizando = () => !!(acompanha || (ATU && ATU.aplicando && ATU.aplicando.fase !== "erro") || outraAtualizando());
  const avisoFora = (fase) => {
    let a = document.getElementById("maisim-fora");
    if (a && a.dataset.fase === fase) return;
    if (!document.getElementById("maisim-nav-css")) { const st = document.createElement("style"); st.id = "maisim-nav-css"; st.textContent = css; document.head.appendChild(st); }
    if (!a) { a = document.createElement("div"); a.id = "maisim-fora"; a.setAttribute("role", "alert"); document.body.appendChild(a); }
    a.dataset.fase = fase;
    a.innerHTML = fase === "fora" ? `<p>${esc(tr("fora.texto"))}</p><button type="button">${esc(tr("fora.tentar"))}</button>`
      : `<p>${esc(tr("fora.voltou"))}</p><button type="button">${esc(tr("fora.recarregar"))}</button>`;
    a.querySelector("button").addEventListener("click", () => (fase === "fora" ? vivo() : location.reload()));
  };
  const respondeu = (j) => {
    window.maisimVigiada = !!j.vigiada; if (j.vigiada) foiVigiada = true;
    semResposta = 0;
    const a = document.getElementById("maisim-fora"); if (a && a.dataset.fase === "fora") avisoFora("voltou");
  };
  const semServidor = (err) => {
    if (!(err instanceof TypeError) || !foiVigiada || atualizando()) return;   // (um erro HTTP, a página sem o MaiSim: nada)
    semResposta++;
    if (semResposta === 1) { setTimeout(() => vivo(), 3000); return; }       // confere de novo antes de avisar
    avisoFora("fora");
  };
  const vivo = (s) => fetch(`/maisim/vivo?id=${VIVA}&s=${s || (document.hidden ? "oculta" : "visivel")}`, { cache: "no-store", keepalive: true })
    .then((r) => r.json().catch(() => null), (err) => { semServidor(err); return null; })
    .then((j) => { if (j) respondeu(j); }).catch(() => { /* sem a página do MaiSim (a porta do módulo direto): nada */ });
  const fechou = () => { try { navigator.sendBeacon(`/maisim/vivo?id=${VIVA}&fechou=1`); } catch (e) { vivo(); } };
  vivo(); setInterval(vivo, 15000);
  document.addEventListener("visibilitychange", () => vivo());
  document.addEventListener("freeze", () => vivo("congelada"));
  document.addEventListener("resume", () => vivo());
  window.addEventListener("pagehide", fechou);
  window.addEventListener("pageshow", (e) => { if (e.persisted) { VIVA = novaVida(); vivo(); } });   // de volta do cache do navegador (o "voltar")
  // as trocas de página dentro do MaiSim (um link do trilho, da página inicial): não é fechar — o aviso de "sem salvar" do
  // simu (beforeunload) fica só para fechar a janela (o circuito sem salvar está no Gecko: a página seguinte o retoma)
  // (na volta do clique, não na ida: um link que o MaiSim intercepta e abre noutra janela — o Código, o Scope — já chega
  // aqui com o preventDefault e não conta; nem o Ctrl/Shift+clique, que abre outra aba)
  document.addEventListener("click", (e) => { const a = e.target.closest && e.target.closest("a[href]");
    if (a && !e.defaultPrevented && e.button === 0 && !(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey)
        && a.origin === location.origin && (!a.target || a.target === "_self")) window.maisimNavegando = Date.now(); });
  window.maisimNav = { montar, desmontar, aplicaTema, aplicaEscala, situacaoIA, situacaoVersao, situacaoConta, abreAtualizacao };
  const eu = document.currentScript;
  if (!(eu && eu.dataset.manual)) { if (document.body) montar(); else document.addEventListener("DOMContentLoaded", montar); }
})();
