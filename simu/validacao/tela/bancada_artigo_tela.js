// instância de teste (7201): da bancada para o artigo pela página (F5b; Marcelo, 19/12/2026: "o scope já salva prints… para
// um resultado de artigo"). Com a bancada rodando, o cartão "Ao vivo" ganha "Gravar daqui…" e "Virar rodada…". Gravar daqui:
// o diálogo pede os segundos simulados (com as amostras que dá), o cartão mostra o andamento e o botão espera o trecho
// acabar; o trecho pronto vai para o histórico e a mensagem traz o link dele no Scope. Virar rodada: o diálogo mostra as
// posições de agora e o fim da rodada; a bancada para, o circuito fica com os valores (o histórico diz) e roda uma rodada
// com fim, de t = 0; o ⚙ continua na bancada (o próximo ▶ é bancada de novo). Em inglês
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path"), os = require("os");
const { entraNaEdicao, caminho } = require("./_edicao");
const RODADAS = path.join(os.homedir(), ".cache/maisim_teste/rodadas"), NOME = "bancada_artigo_tela";
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const minhas = () => (fs.existsSync(RODADAS) ? fs.readdirSync(RODADAS).filter((d) => d.includes(`_${NOME}`)) : []);
(async () => {
  const antes = new Set(minhas());
  const b = await chromium.launch();
  let pg;
  try {
    pg = await (await b.newContext({ viewport: { width: 1600, height: 950 } })).newPage(); await pg.addInitScript(() => { try { localStorage.setItem("maisim-simu-travado", "1"); localStorage.setItem("maisim-simu-salvar-antes", "0"); } catch (e) { /* ok */ } });
    const erros = []; pg.on("pageerror", (e) => erros.push(e.message)); pg.on("dialog", (d) => { erros.push("diálogo: " + d.message()); d.dismiss(); });
    await pg.goto("http://localhost:7201/maisim/simu/?modelo=" + encodeURIComponent(caminho(os.homedir() + "/.cache/maisim_teste/circuitos/exemplo_cascata_hb.ipes")));
    await pg.waitForFunction(() => typeof dados !== "undefined" && dados && dados.folhas, null, { timeout: 30000 });
    await entraNaEdicao(pg, { ok: ".modal .m-ok" });
    await pg.evaluate(() => maisimI18n.muda("pt")); await pg.waitForTimeout(300);
    // o circuito: CONST.1 (u = 0, com o controle ao vivo de 0 a 2) → INT.1 (y)
    await pg.evaluate(async (nome) => {
      await api("editor/novo", { descartar: true }); const c = (op, args) => api("editor/cmd", { op, args });
      for (const a of [["CONST.1", 10, 10, "CONST"], ["INT.1", 20, 10, "INT"]]) await c("CREATE", a);
      await c("OUTNODE", ["CONST.1", 0, "u"]); await c("INNODE", ["INT.1", 0, "u"]); await c("OUTNODE", ["INT.1", 0, "y"]);
      await c("SETP", ["CONST.1", "const", 0]); await c("SETP", ["INT.1", "a1", 1]);
      const cfg = (await api("editor/controle")).controle;
      await api("editor/controle", { controle: { ...cfg, ativo: false, atuacoes: [], acionamentos: [], vivos: [{ alvo: "u", tipo: "botao", min: 0, max: 2, passo: 0.5 }] } });
      novoEstado(await api("editor/estado")); ajusta();
      Object.assign(sim.par, { dt: "1e-05", tfim: "0.01", nome, amostras: "100", amostra: "0.0001", velocidade: "", bancada: "1" });
    }, NOME);
    // 1. a bancada: o cartão tem os dois botões
    await pg.click("#bt-play");
    await pg.waitForFunction(() => sim.ultimaRodada && sim.ultimaRodada.bancada && sim.ultimaRodada.t > 0.02 && document.querySelector("#vivos .vv-gravar"), null, { timeout: 30000 });
    const bts = await pg.evaluate(() => ({ g: $("vivos").querySelector(".vv-gravar").textContent, v: $("vivos").querySelector(".vv-virar").textContent,
      tg: $("vivos").querySelector(".vv-gravar").title, vis: !$("vivos").hidden }));
    ok(bts.vis && bts.g === "● Gravar daqui…" && bts.v === "↳ Virar rodada…" && /resolução cheia/.test(bts.tg), `o cartão da bancada: "${bts.g}" e "${bts.v}"`);
    await pg.evaluate(() => mandaVivo("u", 1)); await pg.waitForTimeout(700);
    // 2. Gravar daqui: o diálogo (10 × a janela, com as amostras que dá), 0,05 s → o trecho 1, no histórico e com o link
    await pg.click("#vivos .vv-gravar"); await pg.waitForSelector('.modal input[name="segundos"]');
    const dlg = await pg.evaluate(() => ({ h: document.querySelector(".modal h3").textContent, v: document.querySelector('.modal input[name="segundos"]').value,
      nota: document.querySelector(".modal .num-lido") && document.querySelector(".modal .num-lido").textContent }));
    ok(dlg.h === "Gravar daqui" && dlg.v === "100m" && /1\u202f001 amostras/.test(dlg.nota || ""), `o diálogo: ${JSON.stringify(dlg)}`);
    await pg.fill('.modal input[name="segundos"]', "-1");
    await pg.click(".modal .m-ok");
    ok(await pg.evaluate(() => !!document.querySelector(".modal") && document.querySelector('.modal input[name="segundos"]').classList.contains("invalido")),
      "um número negativo: o diálogo fica aberto, com o erro no campo");
    await pg.fill('.modal input[name="segundos"]', "0.05"); await pg.click(".modal .m-ok");
    await pg.waitForFunction(() => (sim.ultimaRodada.trechos || []).length === 1 && /trecho 1 da bancada gravado/.test($("msg").textContent), null, { timeout: 30000 });
    const t1 = await pg.evaluate(() => ({ msg: $("msg").textContent, href: ($("msg").querySelector("a") || {}).href || "", hist: historico.slice(0, 3).map((x) => x.t) }));
    ok(/trecho 1 da bancada gravado: 50(\.0)? ms a partir de/.test(t1.msg) && /\/maisim\/scope\/\?a=.*_trecho1/.test(decodeURIComponent(t1.href)) && t1.hist.some((x) => /trecho 1 da bancada gravado/.test(x)),
      `o trecho 1 pronto: "${t1.msg}" (link ${decodeURIComponent(t1.href).slice(-60)})`);
    // 3. um trecho longo: o andamento no cartão e o botão esperando; depois, pronto
    await pg.click("#vivos .vv-gravar"); await pg.waitForSelector('.modal input[name="segundos"]');
    await pg.fill('.modal input[name="segundos"]', "20"); await pg.click(".modal .m-ok");
    await pg.waitForFunction(() => /gravando o trecho 2: .+ de 20(\.0)? s/.test(($("vivos").querySelector(".vv-trecho") || {}).textContent || ""), null, { timeout: 20000 });
    const and = await pg.evaluate(() => ({ t: $("vivos").querySelector(".vv-trecho").textContent, dis: $("vivos").querySelector(".vv-gravar").disabled }));
    ok(and.dis, `gravando: "${and.t}", o botão espera o trecho acabar`);
    await pg.waitForFunction(() => (sim.ultimaRodada.trechos || []).length === 2, null, { timeout: 120000 });
    await pg.waitForTimeout(500);
    ok(await pg.evaluate(() => !$("vivos").querySelector(".vv-gravar").disabled && $("vivos").querySelector(".vv-trecho").textContent === ""),
      "o trecho 2 pronto: o andamento some e o botão volta");
    // 4. Virar rodada: o diálogo (a posição de agora, o fim); a bancada para, o circuito muda (o histórico diz), a rodada
    // com fim roda de t = 0; o ⚙ segue na bancada
    await pg.evaluate(() => mandaVivo("u", 1.5)); await pg.waitForTimeout(700);
    await pg.click("#vivos .vv-virar"); await pg.waitForSelector('.modal input[name="tfim"]');
    const vd = await pg.evaluate(() => ({ h: document.querySelector(".modal h3").textContent, li: [...document.querySelectorAll(".modal .m-virar li")].map((x) => x.textContent),
      tfim: document.querySelector('.modal input[name="tfim"]').value, ok: document.querySelector(".modal .m-ok").textContent }));
    ok(vd.h === "Virar rodada" && vd.li.join() === "u = 1.5" && vd.tfim !== "" && vd.ok === "Parar e rodar", `o diálogo: ${JSON.stringify(vd)}`);
    await pg.fill('.modal input[name="tfim"]', "0.01"); await pg.click(".modal .m-ok");
    await pg.waitForFunction(() => sim.ultimaRodada && !sim.ultimaRodada.bancada && sim.ultimaRodada.estado === "fim", null, { timeout: 60000 });
    const vr = await pg.evaluate(() => ({ tfim: sim.ultimaRodada.tfim, t: sim.ultimaRodada.t, nome: sim.ultimaRodada.nome,
      hist: historico.slice(0, 6).map((x) => x.t), par: sim.par.bancada }));
    ok(vr.tfim === 0.01 && Math.abs(vr.t - 0.01) < 1e-6 && vr.nome === NOME && vr.par === "1",
      `a rodada com fim, de t = 0 até 0,01 s; o ⚙ segue na bancada (${JSON.stringify({ tfim: vr.tfim, t: vr.t, par: vr.par })})`);
    ok(vr.hist.some((x) => x === "virar rodada: u = 1.5 no circuito") && vr.hist.filter((x) => /^rodada parada/.test(x)).length === 1,
      `o histórico diz o que mudou no circuito, e o fim da bancada uma vez só: ${JSON.stringify(vr.hist)}`);
    // 5. em inglês: os botões da bancada e o diálogo
    await pg.evaluate(() => maisimI18n.muda("en")); await pg.waitForTimeout(300);
    await pg.click("#bt-play");
    await pg.waitForFunction(() => sim.ultimaRodada && sim.ultimaRodada.bancada && sim.estado === "rodando" && document.querySelector("#vivos .vv-gravar"), null, { timeout: 30000 });
    const en = await pg.evaluate(() => ({ g: $("vivos").querySelector(".vv-gravar").textContent, v: $("vivos").querySelector(".vv-virar").textContent }));
    await pg.click("#vivos .vv-virar"); await pg.waitForSelector('.modal input[name="tfim"]');
    const enD = await pg.evaluate(() => ({ h: document.querySelector(".modal h3").textContent, ok: document.querySelector(".modal .m-ok").textContent }));
    await pg.keyboard.press("Escape");
    ok(en.g === "● Record from here…" && en.v === "↳ Turn into a run…" && enD.h === "Turn into a run" && enD.ok === "Stop and run",
      `em inglês: ${JSON.stringify({ ...en, ...enD })}`);
    ok(await pg.evaluate(() => sim.estado === "rodando"), "cancelar o Virar rodada: a bancada segue");
    await pg.click("#bt-parar");
    await pg.waitForFunction(() => sim.estado === "parada", null, { timeout: 30000 });
    ok(erros.length === 0, `sem erro na página: ${JSON.stringify(erros)}`);
  } catch (e) { ok(false, "erro: " + e.message); }
  finally {
    if (pg) await pg.evaluate(async () => { try { if (["rodando", "pausada"].includes((await api("editor/rodada")).estado)) await api("editor/parar", {}); } catch (e) { /* ok */ } }).catch(() => null);
    await new Promise((r) => setTimeout(r, 1500));
    if (pg) await pg.evaluate(async () => { try { await api("editor/novo", { descartar: true }); } catch (e) { /* ok */ } }).catch(() => null);
    await b.close();
    for (const d of minhas()) if (!antes.has(d)) fs.rmSync(path.join(RODADAS, d), { recursive: true, force: true });
  }
  process.exit(falhas ? 1 : 0);
})();
