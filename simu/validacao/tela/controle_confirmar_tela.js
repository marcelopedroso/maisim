// O código de controle de outra pessoa na tela (instância de teste 7200 → 7201): um circuito compartilhado (Compartilhados
// comigo) com o controle ligado. Simular (▶) mostra a janela "Código de controle de outra pessoa" (de quem é, o texto
// escapado, Cancelar | Rodar o código, este com a cor principal); Cancelar não roda nada e diz por quê; Rodar o código
// confirma e a simulação começa sozinha; a seguinte não pergunta; uma versão nova do código pergunta de novo no "testar" do
// painel do controle, e o teste roda depois de confirmar. O compartilhado é posto no disco como o abrir deixaria (como no
// compartilhados_api), com um dono que tem HTML no nome (a janela o mostra como texto).
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path"), os = require("os");
const { PAGINA_URL, SIMU_URL, PASTA_DADOS } = require("./_servidor.js");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const DADOS = PASTA_DADOS, CID = "teste_ctl_tela_0123456789";
const PASTA = path.join(DADOS, "compartilhados", CID), ESTADO = path.join(DADOS, ".nuvem", "compartilhados.json"), CONTA = path.join(DADOS, ".nuvem", "conta.json");
const EX = path.join(__dirname, "../../../exemplos/exemplo_controle_pi"), EMAIL = "bia@exemplo.com", DONO = "ana<b>x</b>@exemplo.com";
const B = SIMU_URL + "/maisim/simu/";
const le = (f) => { try { return fs.readFileSync(f); } catch (e) { return null; } };
const post = (rota, corpo) => fetch(B + rota, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) }).then((r) => r.json());
const DE_FORA = path.join(DADOS, ".nuvem", "controle_de_fora.json");
const antesEstado = le(ESTADO), antesConta = le(CONTA), antesDeFora = le(DE_FORA);

(async () => {
  let b;
  try {
    fs.mkdirSync(PASTA, { recursive: true });
    fs.copyFileSync(EX + ".ipes", path.join(PASTA, "pi.ipes"));
    fs.copyFileSync(EX + ".controle.json", path.join(PASTA, "pi.controle.json"));
    fs.writeFileSync(CONTA, JSON.stringify({ chave: "msk_conta_da_bia_0123456789abcdef", email: EMAIL, aparelho: "teste", plano: "free" }), { mode: 0o600 });
    fs.chmodSync(CONTA, 0o600);
    fs.writeFileSync(ESTADO, JSON.stringify({ [CID]: { nome: "pi", dono: DONO, papel: "ver", base: 3, sha: "x", conta: EMAIL } }));
    const r = await post("editor/abrir", { arq: path.join(PASTA, "pi.ipes"), modo: "descartar" });
    ok(!r.erro, `o compartilhado aberto no editor (${r.erro || "ok"})`);

    b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1600, height: 950 } })).newPage();
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    // o arq como a lista da página o escreve (no Windows não é o caminho do Node): o que o servidor diz que está aberto
    const arqAberto = (await fetch(B + "editor/estado").then((x) => x.json())).arq;
    await pg.goto(`${PAGINA_URL}/maisim/simu/?modelo=${encodeURIComponent(arqAberto)}`);   // (sem: o da 1ª vez)
    for (let k = 0; k < 60 && !(await pg.evaluate(() => typeof dados !== "undefined" && dados && dados.editor)); k++) {
      if (await pg.$(".modal-fundo")) await pg.click(".modal .m-ok"); await pg.waitForTimeout(500); }
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);
    ok(await pg.evaluate((a) => $("sel-modelo").value === a, arqAberto), `a página abriu o compartilhado (${arqAberto})`);
    const rodada = () => pg.evaluate(async () => (await fetch("editor/rodada").then((r) => r.json())));
    const ultima = (await rodada()).arquivo;
    const terminou = async (antes) => {                // outra rodada (não a de antes) chegou ao fim
      for (let k = 0; k < 240; k++) { const r = await rodada(); if (r.arquivo && r.arquivo !== antes && ["fim", "erro"].includes(r.estado)) return r; await pg.waitForTimeout(500); }
      return rodada(); };
    const janela = () => pg.evaluate(() => { const f = document.querySelector(".modal-fundo:last-child"); return f && { titulo: f.querySelector("h3").textContent,
      texto: f.querySelector("p").textContent, html: f.querySelector("p").innerHTML, b: !!f.querySelector("p b"),
      bts: [...f.querySelectorAll(".modal-botoes button")].map((x) => `${x.textContent}${x.classList.contains("primario") ? "*" : ""}${x.classList.contains("perigo") ? "!" : ""}`) }; });

    // ---- ▶: a pergunta; Cancelar não roda
    await pg.click("#bt-play");
    await pg.waitForSelector(".modal-fundo", { timeout: 60000 });
    let j = await janela();
    ok(j.titulo === "Código de controle de outra pessoa" && j.texto.includes(`Este circuito é de ${DONO}.`) && /com as suas permissões/.test(j.texto)
      && /só se você confia nessa pessoa/.test(j.texto) && !j.b, `a janela: de quem é (escapado, sem <b>), o que acontece e quando rodar ("${j.texto.slice(0, 90)}…")`);
    ok(j.bts.join("|") === "Cancelar|Rodar o código*", `os botões: Cancelar | Rodar o código (cor principal, não vermelho) (${j.bts.join(" | ")})`);
    await pg.screenshot({ path: "controle_confirmar.png" });
    await pg.click(".modal-fundo:last-child .m-cancela");
    await pg.waitForFunction(() => /Não rodou/.test(document.getElementById("msg").textContent), null, { timeout: 10000 });
    ok((await rodada()).arquivo === ultima && !fs.readFileSync(ESTADO, "utf8").includes("confiados"),
      `Cancelar: nada roda e nada é anotado ("${await pg.evaluate(() => document.getElementById("msg").textContent)}")`);

    // ---- ▶ de novo: Rodar o código confirma e a simulação começa sozinha
    await pg.waitForFunction(() => !$("bt-play").disabled);
    await pg.click("#bt-play");
    await pg.waitForSelector(".modal-fundo", { timeout: 60000 });
    await pg.click(".modal-fundo:last-child .m-ok");
    await terminou(ultima);
    let rd = await rodada();
    const reg = JSON.parse(fs.readFileSync(ESTADO, "utf8"))[CID] || {};
    ok(rd.estado === "fim" && rd.arquivo !== ultima && (reg.confiados || {})[EMAIL] && reg.confiados[EMAIL].length === 1,
      `Rodar o código: confirmado no registro e a simulação rodou sozinha (${rd.estado}${rd.erro ? ": " + rd.erro : ""})`);

    // ---- a seguinte não pergunta
    const ult2 = rd.arquivo;
    await pg.waitForFunction(() => !$("bt-play").disabled && !sim.iniciando);
    await pg.waitForTimeout(800);
    await pg.click("#bt-play");
    await terminou(ult2);
    ok(!(await pg.$(".modal-fundo")) && (await rodada()).estado === "fim", "a seguinte não pergunta (o mesmo código)");

    // ---- uma versão nova do código: o testar do painel pergunta de novo, e testa depois de confirmar
    const d = JSON.parse(fs.readFileSync(path.join(PASTA, "pi.controle.json"), "utf8"));
    d.codigo += "\n# versão 4\n";
    fs.writeFileSync(path.join(PASTA, "pi.controle.json"), JSON.stringify(d));
    await pg.evaluate(async () => { const j = await api("editor/abrir", { arq: $("sel-modelo").value || dados.editor.aberto, modo: "descartar" }); novoEstado(j);
      await recarregaControle(); mostraDoca("controle"); });
    await pg.waitForFunction(() => ctl.carregado && ctl.editor, null, { timeout: 30000 });
    await pg.waitForTimeout(800);
    await pg.click("#ctl-testar");
    await pg.waitForSelector(".modal-fundo", { timeout: 60000 });
    j = await janela();
    ok(j.titulo === "Código de controle de outra pessoa", "versão nova: o testar do painel pergunta de novo");
    await pg.click(".modal-fundo:last-child .m-ok");
    await pg.waitForFunction(() => !$("ctl-testar").disabled, null, { timeout: 60000 });
    await pg.waitForTimeout(500);
    const saida = await pg.evaluate(() => ($("ctl-saida") || {}).textContent || "");
    const reg2 = JSON.parse(fs.readFileSync(ESTADO, "utf8"))[CID] || {};
    ok(((reg2.confiados || {})[EMAIL] || []).length === 2 && /^teste ok/.test(saida), `confirmado: o teste rodou sozinho ("${saida.slice(0, 80)}")`);

    // ---- em inglês
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300);
    const en = await pg.evaluate(() => [tr("simu.ctl_fora_titulo"), tr("simu.ctl_fora_rodar")]);
    ok(en.join("|") === "Control code from someone else|Run the code", `inglês: ${en.join(" | ")}`);
    await pg.evaluate(() => maisimI18n.muda("pt"));
    ok(!erros.length, `sem erros de JS ${erros.join(" ; ")}`);
  } catch (e) { ok(false, "o teste caiu: " + e.message);
    try { console.log("(a mensagem da página: " + (await b.contexts()[0].pages()[0].evaluate(() => document.getElementById("msg").textContent)) + ")"); } catch (_) { /* sem a página */ } }
  finally {
    if (antesEstado === null) fs.rmSync(ESTADO, { force: true }); else fs.writeFileSync(ESTADO, antesEstado);
    if (antesConta === null) fs.rmSync(CONTA, { force: true }); else fs.writeFileSync(CONTA, antesConta);
    if (antesDeFora === null) fs.rmSync(DE_FORA, { force: true }); else fs.writeFileSync(DE_FORA, antesDeFora);   // o código de fora anotado aqui não fica
    fs.rmSync(PASTA, { recursive: true, force: true });
    try { await post("editor/abrir", { arq: "exemplos/exemplo_buck.ipes", modo: "descartar" }); } catch (e) { /* sem a instância */ }
  }
  if (b) await b.close();
  console.log(falhas ? `${falhas} falha(s)` : "tudo certo");
  process.exit(falhas ? 1 : 0);
})();
