// "pedir ao Claude" na tela (direto no servidor de teste 7201: as rotas do Claude só aceitam a origem do MaiSim ou a dele; com o claude de mentira: o servidor de teste sobe com
// MAISIM_CLAUDE_BIN=…/validacao/claude_falso.py e MAISIM_CLAUDE_DIR numa pasta descartável): a conversa no painel do controle,
// o uso da conta, a proposta (diferença, aplicar, voltar), a trava da simulação, anexos (📎 e arrastar) e o ✦
const { chromium } = require("playwright");
const { entraNaEdicao } = require("./_edicao");
const fs = require("fs"), path = require("path"), { execSync } = require("child_process");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const ENV = require("./_servidor.js").ambiente();   // as pastas do simulador de teste (Linux: o /proc dele; Windows: o perfil)
const { SIMU_URL } = require("./_servidor.js");
if (!(ENV.MAISIM_CLAUDE_BIN || "").endsWith("claude_falso.py") || !/maisim_teste|\/tmp\//.test(ENV.MAISIM_CLAUDE_DIR || "")) { console.log("FALHA suba o servidor de teste com MAISIM_CLAUDE_BIN=…/claude_falso.py e MAISIM_CLAUDE_DIR descartável"); process.exit(1); }
const CONF = ENV.MAISIM_CLAUDE_DIR, logado = (on) => { const f = path.join(CONF, "falso_logado"); if (on) fs.writeFileSync(f, ""); else fs.rmSync(f, { force: true }); };
fs.mkdirSync(CONF, { recursive: true }); fs.writeFileSync(path.join(CONF, "falso_cenario"), "ganho"); logado(true);
const REPO = path.resolve(__dirname, "../dados");   // o exemplo original, congelado (o do repositório é do Marcelo e muda); vai para a pasta de teste
for (const f of ["exemplo_controle_pwm.ipes", "exemplo_controle_pwm.controle.json"]) fs.copyFileSync(path.join(REPO, f), path.join(ENV.MAISIM_SALVOS, f));
const limpa = () => { logado(false); fs.rmSync(path.join(CONF, "falso_cenario"), { force: true }); };
// o caminho com "/", como o servidor lista os circuitos: com o "\\" do Windows o ?modelo= não batia e a página abria o
// exemplo_controle_pwm do repositório (outro Kp) em vez da cópia congelada
const PWM = path.join(ENV.MAISIM_SALVOS, "exemplo_controle_pwm.ipes").split(path.sep).join("/");
const URL = SIMU_URL + "/maisim/simu/?modelo=" + encodeURIComponent(PWM);
const api = (pg, rota, corpo) => pg.evaluate(([r, c]) => fetch(r, c ? { method: "POST", headers: { "Content-Type": "application/json", "X-MaiSim": "1" }, body: JSON.stringify(c) } : {}).then((x) => x.json()), [rota, corpo]);
(async () => {
 let b;
 try {
  b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 950 }, colorScheme: "light" }); const pg = await ctx.newPage(); await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); } catch (e) { /* ok */ } }); /* começa travado (o padrão é editando; estes testes clicam no cadeado) */
  const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
  await pg.goto(URL);
  await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
  await api(pg, "editor/abrir", { arq: PWM, modo: "descartar" });
  await api(pg, "claude/nova", {});
  await pg.reload(); await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
  await entraNaEdicao(pg, { ok: ".modal .m-extra, .modal .m-ok" });   // espera a pergunta das mudanças não salvas, que no Windows vem depois
  await pg.click("#bt-ctl"); await pg.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 });
  const original = await pg.evaluate(() => codigoAtual());
  // abrir a conversa
  await pg.click("#bt-ia"); await pg.waitForTimeout(1500);
  const lay = await pg.evaluate(() => { const r = (id) => $(id).getBoundingClientRect(); return { chat: r("ctl-claude"), ed: r("ctl-editor"), aba: abaDoca,
    gaveta: !$("gaveta-ia").hidden, larg: innerWidth, flutua: $("bt-ia").classList.contains("ativo"), uso: $("cc-uso").textContent, vazio: !!document.querySelector(".cc-vazio li") }; });
  // a conversa fica à parte (Marcelo, 06/11), na coluna da direita (11/11: lado a lado); o Controle continua aberto ao lado
  ok(lay.gaveta && lay.aba === "controle" && Math.abs(lay.chat.right - lay.larg) < 2 && lay.chat.width >= 320 && lay.chat.height > 300 && lay.flutua && lay.ed.right <= lay.chat.left + 2,
    `a conversa na coluna da direita (${Math.round(lay.chat.width)}×${Math.round(lay.chat.height)}), o Controle ao lado (até ${Math.round(lay.ed.right)}), o botão IA aceso`);
  // fechar: a coluna some, o botão IA apaga e abre de novo; a doca não mudou
  await pg.click("#cc-fechar"); await pg.waitForTimeout(300);
  const fechada = await pg.evaluate(() => ({ g: $("gaveta-ia").hidden, b: $("bt-ia").classList.contains("ativo"), aberto: cc.aberto, aba: abaDoca, ed: $("ctl-editor").getBoundingClientRect().width }));
  ok(fechada.g && !fechada.b && !fechada.aberto && fechada.aba === "controle" && fechada.ed > 300, `× fecha a conversa (o botão IA apaga; o código com ${Math.round(fechada.ed)} px)`);
  await pg.click("#bt-ia"); await pg.waitForTimeout(500);
  ok(await pg.evaluate(() => cc.aberto && !$("gaveta-ia").hidden), "o botão flutuante abre a conversa");
  ok(await pg.evaluate(() => getComputedStyle($("ctl-claude-bt")).display === "none"), "no desktop, só o botão flutuante (o \"IA\" da barra do código some)");
  ok(/sessão 42%/.test(lay.uso) && /semana 81%/.test(lay.uso), `uso da conta no topo: "${lay.uso}"`);
  ok(lay.vazio, "conversa vazia mostra exemplos do que pedir");
  await pg.screenshot({ path: "claude_chat_vazio.png" });
  // pedir
  // o lembrete discreto embaixo da caixa (Marcelo, 23/10): a IA pode errar; nada muda sem aceitar
  const lembrete = await pg.evaluate(() => { const l = $("cc-lembrete"); return l && l.offsetParent !== null ? l.textContent : ""; });
  ok(/A IA pode errar/.test(lembrete) && /voltar ao de antes/.test(lembrete), `o lembrete na caixa da conversa: "${lembrete.slice(0, 40)}…"`);
  await pg.fill("#cc-texto", "dobre o Kp e crie um ganho K2"); await pg.press("#cc-texto", "Control+Enter");
  await pg.waitForSelector(".cc-prop", { timeout: 20000 }); await pg.waitForTimeout(500);
  const card = await pg.evaluate(() => ({ prop: document.querySelector(".cc-prop").innerText, ele: [...document.querySelectorAll(".cc-ele")].map((x) => x.innerText).join(" | "), eu: [...document.querySelectorAll(".cc-eu")].map((x) => x.innerText), texto: $("cc-texto").value }));
  ok(/controle\.py: \+1 −0 linhas/.test(card.prop) && /p\["Kp"\]: 1\.885 → 3\.77/.test(card.prop) && /novo p\["K2"\] = 7\.5 V\/A/.test(card.prop), `cartão da proposta: ${card.prop.split("\n").slice(1, 4).join(" · ")}`);
  ok(/ainda não rodou/.test(card.prop) && !!(await pg.$("#cc-testar")), "a proposta não roda sozinha: o cartão oferece ▷ testar");
  await pg.click("#cc-testar");
  const testou = await pg.waitForFunction(() => /teste \(iniciar e 3 passo, sem simular\): ok · devolve g = 0/.test(document.querySelector(".cc-prop").innerText), null, { timeout: 15000 }).then(() => true).catch(() => false);
  ok(testou, "▷ testar: ok, devolve g = 0");
  ok(/Dobrei o Kp/.test(card.ele) && /mil tokens/.test(card.ele) && card.eu[0] === "dobre o Kp e crie um ganho K2" && card.texto === "",
    "a resposta (markdown leve), o gasto, o pedido no balão e a caixa limpa");
  ok(await pg.evaluate(() => codigoAtual()) === original, "antes de aplicar, o código no editor não muda");
  const git = await pg.evaluate(() => ({ mais: [...document.querySelectorAll(".cc-prop .cc-diff .cc-dm")].map((x) => x.textContent), menos: document.querySelectorAll(".cc-prop .cc-diff .cc-dr").length,
    cab: [...document.querySelectorAll(".cc-prop .cc-diff .cc-dh")].map((x) => x.textContent), ctx: document.querySelectorAll(".cc-prop .cc-diff .cc-dc").length }));
  ok(git.mais.length === 1 && git.mais[0].includes('_k2 = p["K2"]') && git.menos === 0 && /^@@ linha \d+ @@$/.test(git.cab[0]) && git.ctx === 4,
    `no cartão, a diferença como no git: ${git.cab[0]}, +1 linha (${git.mais[0]}), 2 de contexto de cada lado`);
  await pg.screenshot({ path: "claude_chat_proposta.png" });
  // a trava da simulação
  await pg.evaluate(() => travaControle(true)); await pg.waitForTimeout(200);
  const travado = await pg.evaluate(() => $("cc-aplicar").disabled); await pg.evaluate(() => travaControle(false)); await pg.waitForTimeout(200);
  ok(travado && !(await pg.evaluate(() => $("cc-aplicar").disabled)), "com a simulação rodando, aplicar fica desligado; depois volta");
  // ver a diferença
  await pg.click("#cc-ver"); await pg.waitForSelector(".cc-dif .monaco-diff-editor", { timeout: 10000 }); await pg.waitForTimeout(800);
  const dif = await pg.evaluate(() => ({ par: document.querySelector(".cc-dif-par").innerText, ins: document.querySelectorAll(".cc-dif .line-insert, .cc-dif .char-insert").length }));
  ok(/K2/.test(dif.par) && dif.ins > 0, `diferença no Monaco (${dif.ins} marcas de inserção) e a lista dos parâmetros`);
  const modo = () => pg.evaluate(() => { const m = document.querySelector(".cc-dif .editor.modified"), c = document.querySelector(".cc-dif-ed");
    return { ativo: document.querySelector(".cc-dif-modo .ativo").dataset.modo, frac: m.getBoundingClientRect().width / c.getBoundingClientRect().width }; });
  const m1 = await modo();
  ok(m1.ativo === "uni" && m1.frac > 0.9, `abre unificado, como o git diff (o editor ocupa ${Math.round(m1.frac * 100)}% da largura)`);
  await pg.click('.cc-dif-modo button[data-modo="lado"]'); await pg.waitForTimeout(500);
  const m2 = await modo();
  ok(m2.ativo === "lado" && m2.frac < 0.6 && await pg.evaluate(() => localStorage.getItem("maisim-simu-dif-modo")) === "lado", `lado a lado (a proposta em ${Math.round(m2.frac * 100)}%), lembrado`);
  await pg.click('.cc-dif-modo button[data-modo="uni"]'); await pg.waitForTimeout(300);
  await pg.screenshot({ path: "claude_chat_diferenca.png" });
  await pg.keyboard.press("Escape"); await pg.waitForTimeout(300);
  ok(!(await pg.$(".cc-dif")), "Esc fecha a diferença");
  // aplicar
  await pg.click("#cc-aplicar"); await pg.waitForTimeout(1500);
  const ap = await pg.evaluate(() => ({ cod: codigoAtual(), pars: ctl.dados.controle.parametros.map((q) => `${q.nome}=${q.valor}`), card: document.querySelector(".cc-prop").innerText, voltar: !!$("cc-voltar") }));
  const guard = (await api(pg, "editor/controle")).controle;
  ok(ap.cod.includes('_k2 = p["K2"]') && ap.pars.includes("Kp=3.77") && ap.pars.includes("K2=7.5") && /aplicada/.test(ap.card) && ap.voltar, `aplicada: código e parâmetros no painel (${ap.pars.join(", ")})`);
  ok(guard.codigo.includes('_k2 = p["K2"]') && guard.parametros.some((q) => q.nome === "K2"), "e guardada no servidor");
  ok(await pg.evaluate(() => !document.querySelector("#ctl-estado.erro")) && !(await pg.evaluate(() => (ctl.dados.conferencia || []).length)), "sem avisos do validador depois de aplicar (K2 existe)");
  // o histórico guarda o que mudou ao aplicar: "ver a mudança" (pedido de Marcelo, 19/10: saber o que mudou depois de aprovar)
  await pg.waitForSelector(".cc-mud", { timeout: 10000 });
  const bm = await pg.evaluate(() => document.querySelector(".cc-mud").innerText);
  await pg.click(".cc-mud"); await pg.waitForSelector(".cc-dif"); await pg.waitForTimeout(800);
  const jm = await pg.evaluate(() => ({ tit: document.querySelector(".cc-dif h3").textContent, sub: (document.querySelector(".cc-dif-sub") || {}).textContent || "",
    aplicar: !!document.querySelector(".cc-dif .m-aplicar"), par: (document.querySelector(".cc-dif-par") || {}).textContent || "" }));
  ok(/ver a mudança \+\d+ −\d+/.test(bm) && /^Mudança aplicada em/.test(jm.tit) && /^pedido: /.test(jm.sub) && !jm.aplicar && /K2/.test(jm.par),
    `no histórico, "${bm.replace(/\s+/g, " ")}" abre a mudança aplicada ("${jm.tit}"), sem o aplicar, com os parâmetros (K2)`);
  await pg.keyboard.press("Escape"); await pg.waitForTimeout(300);
  // voltar ao de antes
  await pg.click("#cc-voltar"); await pg.waitForTimeout(1200);
  const vol = await pg.evaluate(() => ({ cod: codigoAtual(), pars: ctl.dados.controle.parametros.map((q) => `${q.nome}=${q.valor}`) }));
  const guard2 = (await api(pg, "editor/controle")).controle;
  ok(vol.cod === original && vol.pars.includes("Kp=1.885") && !vol.pars.some((x) => x.startsWith("K2")) && guard2.codigo === original, "↶ voltar ao de antes: código e parâmetros de antes, guardados");
  ok(/voltou ao de antes/.test(await pg.evaluate(() => document.querySelector(".cc-prop").innerText)), "o cartão diz que voltou");
  ok(/aplicada e desfeita/.test(await pg.evaluate(() => document.querySelector(".cc-meta:last-of-type") && [...document.querySelectorAll(".cc-meta")].pop().textContent)) && !!(await pg.$(".cc-mud")),
    "no histórico: \"aplicada e desfeita\", e a mudança continua para ver");
  // relatar uma resposta da IA (a Microsoft Store exige): o texto inteiro na tela, com a resposta, e o e-mail aberto com ele;
  // um relato longo não cabe num mailto: (o Windows o corta) e vai pela área de transferência
  await pg.evaluate(() => { window.__mailto = []; window.__copiado = []; copiaTexto = async (t) => { window.__copiado.push(t); return true; };
    HTMLAnchorElement.prototype.click = function () { if (this.href.startsWith("mailto:")) window.__mailto.push(this.href); }; });
  await pg.click(".cc-relata"); await pg.waitForSelector(".cc-relato textarea");
  const rel = await pg.evaluate(() => ({ txt: document.querySelector(".cc-relato textarea").value, dica: document.querySelector(".cc-relato .cc-dica-t").textContent, cursor: document.querySelector(".cc-relato textarea").selectionStart }));
  ok(/Dobrei o \*\*Kp\*\*/.test(rel.txt) && /IA: Claude/.test(rel.txt) && /MaiSim \d+\.\d+/.test(rel.txt) && rel.cursor === rel.txt.indexOf("\n") + 1 && /Nada é enviado sozinho/.test(rel.dica) && /suporte@maisim\.io/.test(rel.dica)
    && !(await pg.evaluate(() => window.__mailto.length + window.__copiado.length)), `Relatar resposta: a janela com a resposta, a IA e a versão; nada sai ao abrir ("${rel.txt.split("\n").slice(3, 5).join(" · ")}")`);
  await pg.fill(".cc-relato textarea", "Ofensiva: ação & reação\n2ª linha"); await pg.click(".cc-relato .m-email"); await pg.waitForTimeout(200);
  await pg.fill(".cc-relato textarea", "é".repeat(2000)); await pg.click(".cc-relato .m-email"); await pg.waitForTimeout(200);
  const env = await pg.evaluate(() => ({ m: window.__mailto, c: window.__copiado, msg: document.querySelector(".cc-relato-msg").textContent }));
  const corpo = (u) => new globalThis.URL(u).searchParams.get("body");
  ok(env.m.length === 2 && env.m[0].startsWith("mailto:suporte@maisim.io?subject=") && corpo(env.m[0]) === "Ofensiva: ação & reação\r\n2ª linha" && env.c[0] === "Ofensiva: ação & reação\n2ª linha",
    `Abrir o e-mail leva o texto da caixa (${corpo(env.m[0])})`);
  ok(env.m[1].length < 1900 && /Cole aqui/.test(corpo(env.m[1])) && env.c[1].length === 2000 && /já está copiado/.test(env.msg), `um relato longo: o e-mail pede para colar (${env.m[1].length} caracteres) e o texto inteiro fica copiado`);
  await pg.keyboard.press("Escape"); await pg.waitForTimeout(200);
  ok(!(await pg.$(".cc-relato")), "Esc fecha o relato");
  // a memória do MaiSim: o botão abre e guarda; uma proposta só de memória aparece no cartão e entra ao aplicar
  await api(pg, "claude/memoria", { texto: "" });
  await pg.click("#cc-memoria"); await pg.waitForSelector(".cc-mem textarea");
  await pg.fill(".cc-mem textarea", "- ganhos em V/A\n"); await pg.click(".cc-mem .m-guardar"); await pg.waitForTimeout(400);
  ok(!(await pg.$(".cc-mem")) && (await api(pg, "claude/memoria")).texto === "- ganhos em V/A\n", "memória: escrita pelo botão e guardada");
  fs.writeFileSync(path.join(CONF, "falso_cenario"), "memoria");
  await pg.fill("#cc-texto", "lembre que prefiro clamping"); await pg.press("#cc-texto", "Control+Enter");
  await pg.waitForFunction(() => /memória do MaiSim: \+1/.test((document.querySelector(".cc-prop") || {}).innerText || ""), null, { timeout: 20000 });
  const cm = await pg.evaluate(() => ({ txt: document.querySelector(".cc-prop").innerText, ver: !!$("cc-ver"), testar: !!$("cc-testar") }));
  ok(/clamping/.test(cm.txt) && !cm.ver && !cm.testar, "proposta só de memória: a linha nova no cartão, sem 'ver diferença' nem 'testar' (o código não muda)");
  await pg.click("#cc-aplicar"); await pg.waitForTimeout(800);
  ok((await api(pg, "claude/memoria")).texto === "- ganhos em V/A\n- prefiro anti-windup por clamping\n", "aplicar guarda a memória proposta");
  await pg.click("#cc-voltar"); await pg.waitForTimeout(800);
  ok((await api(pg, "claude/memoria")).texto === "- ganhos em V/A\n", "voltar ao de antes devolve a memória");
  await api(pg, "claude/memoria", { texto: "" }); fs.writeFileSync(path.join(CONF, "falso_cenario"), "ganho");
  // anexos: 📎 e arrastar
  const pdf = path.join(require("os").tmpdir(), "artigo_teste.pdf"); fs.writeFileSync(pdf, "%PDF-1.4\n% artigo\n");
  await pg.setInputFiles("#cc-arq", pdf); await pg.waitForSelector("#cc-anexos .cc-anexo", { timeout: 5000 });
  await pg.evaluate(() => { const dt = new DataTransfer(); dt.items.add(new File(["\x89PNG\r\n"], "diagrama.png", { type: "image/png" }));
    $("ctl-claude").dispatchEvent(new DragEvent("drop", { dataTransfer: dt, bubbles: true, cancelable: true })); });
  await pg.waitForTimeout(800);
  const anx = await pg.evaluate(() => [...document.querySelectorAll("#cc-anexos .cc-anexo span")].map((x) => x.textContent));
  ok(anx.join(",") === "artigo_teste.pdf,diagrama.png", `anexos pelo 📎 e arrastando: ${anx.join(", ")}`);
  await pg.click('#cc-anexos button[data-tira="diagrama.png"]'); await pg.waitForTimeout(500);
  ok(await pg.evaluate(() => document.querySelectorAll("#cc-anexos .cc-anexo").length) === 1, "tirar um anexo (×)");
  await pg.setInputFiles("#cc-arq", { name: "virus.exe", mimeType: "application/octet-stream", buffer: Buffer.from("MZ") }); await pg.waitForTimeout(600);
  ok(/virus\.exe: .*PDF, imagem/.test(await pg.evaluate(() => $("cc-aviso").textContent)), "tipo não aceito: aviso na conversa");
  // o ✦ com o uso e o "pedir ao Claude"
  await pg.click("#cc-fechar"); await pg.waitForTimeout(300);
  ok(await pg.evaluate(() => !cc.aberto && $("gaveta-ia").hidden), "× fecha a conversa");
  await pg.click("#bt-claude"); await pg.waitForSelector("[data-abre=claude]"); await pg.click("[data-abre=claude]");   // os detalhes e limites (o botão)
  await pg.waitForSelector(".cla-uso-l", { timeout: 10000 });
  const jan = await pg.evaluate(() => ({ l: [...document.querySelectorAll(".cla-uso-l")].map((x) => x.innerText.replace(/\s+/g, " ").trim()), pedir: !!$("cla-pedir") }));
  ok(jan.l.length === 3 && /sessão \(5 h\) 42% renova hoje às 13h50/.test(jan.l[0]) && jan.pedir, `✦: barras de uso (${jan.l[0]}) e o botão "pedir ao Claude"`);
  await pg.screenshot({ path: "claude_janela_uso.png", clip: { x: 400, y: 0, width: 900, height: 500 } });
  await pg.click("#cla-pedir"); await pg.waitForTimeout(800);
  ok(await pg.evaluate(() => !document.querySelector(".modal-fundo") && !$("gaveta-ia").hidden && cc.aberto && document.activeElement === $("cc-texto")), "pedir ao Claude: abre a conversa (a gaveta), com o cursor na caixa");
  // fechar a gaveta com a IA respondendo: o pedido segue acompanhado; no fim, o botão para de pulsar e mostra a proposta (Codex, #233)
  await pg.evaluate(() => ccAbre(true)); await pg.fill("#cc-texto", "suba o ganho"); await pg.click("#cc-enviar");
  await pg.waitForFunction(() => $("bt-ia").classList.contains("trabalhando"), null, { timeout: 10000 }).catch(() => {});
  await pg.click("#cc-fechar");
  const fim = await pg.waitForFunction(() => cc.estado && !cc.estado.andamento && !$("bt-ia").classList.contains("trabalhando"), null, { timeout: 30000 }).then(() => true).catch(() => false);
  ok(fim && await pg.evaluate(() => $("bt-ia").classList.contains("proposta") && $("gaveta-ia").hidden),
    `gaveta fechada no meio do pedido: ele termina, o botão para de pulsar e mostra a proposta (${await pg.evaluate(() => $("bt-ia").className)})`);
  await pg.click("#bt-ia"); await pg.waitForTimeout(500);
  await pg.evaluate(() => typeof ccDescarta === "function" && ccDescarta()); await pg.waitForTimeout(500);
  // com o Scope na doca: abrir e fechar a IA não mexe nele (a IA fica à parte)
  await pg.evaluate(() => { ccAbre(false); mostraDoca("scope"); }); await pg.click("#bt-ia"); await pg.waitForTimeout(300);
  await pg.click("#cc-fechar"); await pg.waitForTimeout(300);
  ok(await pg.evaluate(() => abaDoca === "scope" && !cc.aberto), "com o Scope na doca, abrir e fechar a IA deixa o Scope como estava");
  // o Código ⇄ automático que falha (a IA deu erro): o Controle diz, com a conversa fechada, e o botão a abre (Codex, #232)
  fs.writeFileSync(path.join(CONF, "falso_cenario"), "erro");
  await pg.evaluate(() => mostraDoca("controle")); await pg.waitForTimeout(400);
  await pg.evaluate(() => { ctl.sincPendente = true; converteIA(true, true); });
  const falhou = await pg.waitForFunction(() => /não converteu|did not convert/.test($("ctl-c-res").textContent), null, { timeout: 30000 }).then(() => true).catch(() => false);
  ok(falhou && await pg.evaluate(() => $("gaveta-ia").hidden && !!document.querySelector("#ctl-c-res [data-abre-ia]")),
    `o Código ⇄ que falhou: "${await pg.textContent("#ctl-c-res")}", com a conversa fechada`);
  await pg.click("#ctl-c-res [data-abre-ia]"); await pg.waitForTimeout(400);
  ok(await pg.evaluate(() => !$("gaveta-ia").hidden && cc.aberto), "o \"ver na IA\" abre a conversa (com o erro)");
  fs.writeFileSync(path.join(CONF, "falso_cenario"), "ganho");
  // escuro
  const tema = (t) => pg.evaluate((x) => { document.documentElement.dataset.tema = x; dispatchEvent(new CustomEvent("maisim-tema", { detail: { tema: x } })); }, t);   // sem o trilho (porta do servidor)
  await tema("escuro"); await pg.waitForTimeout(600);
  ok(await pg.evaluate(() => getComputedStyle($("ctl-claude")).backgroundColor) === "rgb(23, 26, 33)", "a conversa segue o tema escuro");
  await pg.screenshot({ path: "claude_chat_escuro.png" });
  await tema("claro");
  // sem login
  logado(false); await pg.reload(); await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
  await pg.click("#bt-ctl"); await pg.waitForFunction(() => ctl.carregado, null, { timeout: 30000 }); await pg.click("#bt-ia");
  const entrar = await pg.waitForSelector("#cc-entrar", { timeout: 20000 }).then(() => true).catch(() => false);   // o auth status de verdade leva uns segundos
  ok(entrar, "sem login: a conversa pede para entrar no Claude do MaiSim");
  const semIA = await pg.evaluate(() => ["cc-texto", "cc-enviar", "cc-modelo", "cc-ia"].map((id) => getComputedStyle($(id)).display === "none"));
  ok(semIA.every(Boolean), `nenhuma IA logada: sem a caixa de mensagem, o Enviar e os seletores — só o "Entrar" (escondidos: ${semIA})`);
  ok(!erros.length, `sem erros de JS nem diálogos ${erros.join(" ; ")}`);
  await api(pg, "claude/nova", {}); await api(pg, "editor/abrir", { arq: PWM, modo: "descartar" });
 } catch (e) { ok(false, `o teste caiu: ${e.message}`); }
 finally { limpa(); if (b) await b.close(); }
 process.exit(falhas ? 1 : 0);
})();
