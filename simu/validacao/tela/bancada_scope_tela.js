// a bancada no scope ao vivo (instância isolada; subir com validacao/sobe_fila.sh), na página de
// verdade, com a bancada publicada direto no scope (como o simulador publica): a janela rola e a página guarda só ela; na
// janela curta, o quadro substitui a tela inteira de uma vez (nunca dois pedaços de tempo emendados); a tendência chega por
// pedaços e a página os emenda (a mesma tendência que a inteira); quem abre o scope no meio recebe a foto: a última tela, o
// mostrador e a tendência inteira; quem fica para trás, pelo proxy da página, recebe a tela atual no lugar do atraso e volta
// em dia sem cair, enquanto a página que lê segue recebendo; uma página de verdade que fica para trás (uma rede que trava)
// volta com a tela e a tendência certas, emenda os pedaços seguintes e recebe o fim que chegou com ela para trás; a aba que
// volta depois do fim fica sabendo dele, e a conexão que cai sozinha também; o fim sem o número da rodada não termina a
// bancada; a medição recalcula a cada quadro; e sem erro na página
const { chromium } = require("playwright");
const net = require("net");
const { PORTA_PAGINA_ISOLADA, PORTA_SCOPE_ISOLADO } = require("./_servidor.js");
const B = "http://localhost:" + PORTA_PAGINA_ISOLADA, SCOPE = "http://localhost:" + PORTA_SCOPE_ISOLADO;
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const busca = (url, op) => fetch(url, op).then(async (r) => { await r.arrayBuffer(); return r; });
// publica como o publicador do simulador: o início dá o número da rodada, que vai em cada mensagem seguinte
let numero = null;
const publica = async (obj) => {
  const corpo = obj.tipo === "inicio" ? obj : { ...obj, rodada: numero };
  const r = await fetch(SCOPE + "/maisim/scope/publicar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) });
  const j = await r.json().catch(() => ({}));
  if (obj.tipo === "inicio" && r.status === 200) numero = j.rodada;
  return r.status;
};
const faixa = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
const amostras = (i0, i1) => ({ t: faixa(i0, i1).map((i) => +(i * 1e-4).toFixed(6)), y: faixa(i0, i1).map((i) => i) });
(async () => {
  for (const u of [B + "/", SCOPE + "/maisim/scope/"]) { try { await busca(u); } catch (e) { console.log(`FALHA fora do ar: ${u} (validacao/sobe_fila.sh)`); process.exit(1); } }
  const b = await chromium.launch();
  try {
    const ctx = await b.newContext({ viewport: { width: 1300, height: 800 } });
    const erros = []; ctx.on("page", (p) => p.on("pageerror", (e) => erros.push(`${p.url()}: ${e.message}`)));
    const sc = await ctx.newPage(); await sc.goto(B + "/maisim/scope/"); await sc.waitForTimeout(1500);
    const META = { planta: "gecko-maisim", rotulo: "bancada_scope", dt: 1e-4, Ts: 1e-4, n_fino: 1, dt_gecko: 1e-6, tfim: 0.0049,
                   sinais: [{ canal: "y", elemento: "INT.1" }], acionamentos: [], bancada: { janela: 50 } };
    ok(await publica({ tipo: "inicio", meta: META }) === 200, "a bancada publicada no scope isolado (janela de 50 amostras)");
    const tela = () => sc.evaluate(() => A && A.dados.y ? { n: A.dados.y.length, y0: A.dados.y[0], y1: A.dados.y[A.dados.y.length - 1],
      st: document.getElementById("status").textContent, tend: A.bancada && A.bancada.tendencia } : null);
    // 1. a janela rola: 30 + 40 amostras, a página fica com as últimas 50
    await publica({ tipo: "dados", lote: amostras(0, 30) }); await publica({ tipo: "dados", lote: amostras(30, 70) });
    await sc.waitForTimeout(800);
    let v = await tela();
    ok(v && v.n === 50 && v.y0 === 20 && v.y1 === 69, `a janela rola: a página guarda as últimas 50 amostras (${v && v.n}, de ${v && v.y0} a ${v && v.y1})`);
    ok(v && /^Run|^Continuous/.test(v.st), `o status diz que é a bancada: ${v && v.st}`);
    // 2. a janela curta em quadros: depois de um salto, a tela inteira de uma vez
    await publica({ tipo: "quadro", lote: amostras(5000, 5050) }); await sc.waitForTimeout(800);
    v = await tela();
    ok(v && v.n === 50 && v.y0 === 5000 && v.y1 === 5049, `o quadro substitui a tela inteira, sem o pedaço de antes do salto (${v && v.y0}–${v && v.y1})`);
    await publica({ tipo: "dados", lote: amostras(5050, 5060) }); await sc.waitForTimeout(600);
    v = await tela();
    ok(v && v.n === 50 && v.y0 === 5010 && v.y1 === 5059, `depois do quadro, as amostras seguintes rolam (${v && v.y0}–${v && v.y1})`);
    // 3. a tendência por pedaços: a inteira, depois só as colunas novas (a em andamento vem de novo, fechada)
    const cols = (i0, i1, larg) => ({ t0: faixa(i0, i1).map((i) => i * larg), t1: faixa(i0, i1).map((i) => (i + 1) * larg - 1e-4),
      min: { y: faixa(i0, i1).map((i) => i) }, max: { y: faixa(i0, i1).map((i) => i + 0.5) } });
    const bancada = (tend) => publica({ tipo: "bancada", t: 0.5, atual: { y: 5059 }, media: { y: 5034.5 }, eficaz: { y: 5034.6 }, tendencia: tend });
    await bancada({ versao: 2, largura: 0.01, i0: 0, ...cols(0, 40, 0.01) });
    await bancada({ versao: 2, largura: 0.01, i0: 39, ...cols(39, 45, 0.01) });
    await bancada({ versao: 2, largura: 0.01, i0: 44, ...cols(44, 47, 0.01) });
    await bancada({ versao: 1, largura: 0.005, i0: 30, ...cols(30, 31, 0.005) });   // fora de passo (outra versão): não entra
    await sc.waitForTimeout(800);
    v = await tela();
    const certa = cols(0, 47, 0.01);
    ok(v && v.tend && v.tend.t0.length === 47 && JSON.stringify(v.tend.min.y) === JSON.stringify(certa.min.y)
       && JSON.stringify(v.tend.t1) === JSON.stringify(certa.t1) && v.tend.versao === 2,
       `os pedaços da tendência emendados na página: ${v && v.tend && v.tend.t0.length} colunas, iguais à inteira (o fora de passo ficou fora)`);
    // 4. quem abre o scope no meio da bancada: a foto (a última tela, o mostrador, a tendência inteira emendada no servidor)
    const p2 = await ctx.newPage(); await p2.goto(B + "/maisim/scope/"); await p2.waitForTimeout(2000);
    const v2 = await p2.evaluate(() => A && A.dados.y ? { n: A.dados.y.length, y0: A.dados.y[0], y1: A.dados.y[A.dados.y.length - 1],
      atual: A.bancada && A.bancada.atual, tend: A.bancada && A.bancada.tendencia && A.bancada.tendencia.t0.length } : null);
    ok(v2 && v2.n === 50 && v2.y0 === 5010 && v2.y1 === 5059 && v2.atual && v2.atual.y === 5059 && v2.tend === 47,
       `quem abre no meio recebe a foto: a tela (${v2 && v2.y0}–${v2 && v2.y1}), o mostrador e a tendência inteira (${v2 && v2.tend} colunas)`);
    // 5. um leitor que fica para trás (um celular nos dados móveis, uma aba travada), pelo proxy da página: o atraso dele vira
    // a tela atual (sem cair: antes, ele era desligado, reconectava e caía de novo); quando volta a ler, recebe o quadro mais
    // novo e o mostrador de agora, sem os ~40 MB que ficaram para trás; e a página que lê segue recebendo
    const atras = { bufs: [], tam: 0, lidos: 0, fim: false };
    const so = net.connect(PORTA_PAGINA_ISOLADA, "127.0.0.1", () => so.write("GET /maisim/scope/eventos HTTP/1.1\r\nHost: localhost:" + PORTA_PAGINA_ISOLADA + "\r\n\r\n"));
    so.on("data", (d) => { atras.bufs.push(d); atras.tam += d.length; atras.lidos += d.length;
      if (atras.tam > (2 << 20)) { const r = Buffer.concat(atras.bufs).subarray(-(1 << 20)); atras.bufs = [r]; atras.tam = r.length; } });   // só o fim
    for (const ev of ["end", "close", "error"]) so.on(ev, () => { atras.fim = true; });
    await sc.waitForTimeout(800); so.pause();
    const PAD = "x".repeat(100000); let enviados = 0;
    for (let i = 0; i < 400; i++) { await publica({ tipo: "bancada", t: 0.5 + i, atual: { y: 5059 }, pad: PAD }); enviados += 100000; }
    await publica({ tipo: "quadro", lote: amostras(9000, 9050) });
    await publica({ tipo: "bancada", t: 401, atual: { y: 9049 } });
    so.resume();
    const ultimo = (ev) => { const txt = Buffer.concat(atras.bufs).toString(), i = txt.lastIndexOf(`event: ${ev}\ndata: `);
      const j = i < 0 ? -1 : txt.indexOf("\n\n", i); try { return j < 0 ? null : JSON.parse(txt.slice(i + ev.length + 14, j)); } catch (e) { return null; } };
    let q5 = null, b5 = null;
    for (let i = 0; i < 100; i++) {
      await sc.waitForTimeout(150); q5 = ultimo("quadro"); b5 = ultimo("bancada");
      if (q5 && q5.y && q5.y[0] === 9000 && b5 && b5.atual && b5.atual.y === 9049) break;
    }
    ok(q5 && q5.y && q5.y[0] === 9000 && q5.y[49] === 9049 && b5 && b5.atual && b5.atual.y === 9049 && !atras.fim && atras.lidos < 0.75 * enviados,
      `quem ficou para trás, pelo proxy, volta em dia sem cair: o quadro mais novo (${q5 && q5.y && q5.y[0]}–${q5 && q5.y && q5.y[49]}) e o mostrador `
      + `de agora (${b5 && b5.atual && b5.atual.y}), ${(atras.lidos / 1e6).toFixed(1)} de ${(enviados / 1e6).toFixed(0)} MB lidos, conexão aberta: ${!atras.fim}`);
    so.destroy();
    v = await tela();
    ok(v && v.y0 === 9000 && v.y1 === 9049, `a página que lê segue recebendo (${v && v.y0}–${v && v.y1})`);
    // 6. uma página de verdade que fica para trás: por um proxy que para de repassar (uma rede que trava; o resto do caminho
    // segue igual: o proxy da página e o scope). Quando volta: a tela atual num quadro e o mostrador com a tendência inteira;
    // os pedaços seguintes da tendência e as amostras emendam nela; e o fim da bancada que chegou com ela para trás chega
    const ups = [];
    const prox = net.createServer((c) => {
      const up = net.connect(PORTA_PAGINA_ISOLADA, "127.0.0.1"); ups.push(up);
      // o Host do pedido vira o da página (ela só aceita o dela: a defesa contra o DNS rebinding)
      c.on("data", (d) => up.write(Buffer.from(d.toString("latin1").replace(/\r\nHost: [^\r\n]*/gi, "\r\nHost: localhost:" + PORTA_PAGINA_ISOLADA), "latin1")));
      up.on("data", (d) => c.write(d));
      for (const [x, y] of [[c, up], [up, c]]) { x.on("error", () => y.destroy()); x.on("close", () => y.destroy()); }
    });
    await new Promise((r) => prox.listen(0, "127.0.0.1", r));
    const trava = (sim) => ups.forEach((u) => (sim ? u.pause() : u.resume()));   // sem pipe: parado fica parado
    const p3 = await ctx.newPage(); await p3.goto(`http://127.0.0.1:${prox.address().port}/maisim/scope/`); await p3.waitForTimeout(2000);
    const tela3 = () => p3.evaluate(() => A && A.dados.y ? { n: A.dados.y.length, y0: A.dados.y[0], y1: A.dados.y[A.dados.y.length - 1],
      t1: A.dados.t[A.dados.t.length - 1], st: document.getElementById("status").textContent, atual: A.bancada && A.bancada.atual,
      tend: A.bancada && A.bancada.tendencia } : null);
    const espera = async (f, cond) => { let x = null; for (let i = 0; i < 120; i++) { x = await f(); if (cond(x)) break; await p3.waitForTimeout(150); } return x; };
    let v3 = await tela3();
    ok(v3 && v3.y0 === 9000 && v3.y1 === 9049, `a página atrás do proxy que trava abre com a foto (${v3 && v3.y0}–${v3 && v3.y1})`);
    const encher = async () => { for (let i = 0; i < 600; i++) await publica({ tipo: "bancada", t: 500 + i, atual: { y: 9049 }, pad: PAD }); };
    trava(true); await encher();                     // ~60 MB que ela não lê: os buffers e a fila do scope enchem
    await publica({ tipo: "quadro", lote: amostras(12000, 12050) });
    await publica({ tipo: "bancada", t: 1.2, atual: { y: 12049 }, media: { y: 12024.5 }, eficaz: { y: 12024.6 },
                    tendencia: { versao: 2, largura: 0.01, i0: 47, ...cols(47, 50, 0.01) } });
    trava(false);
    v3 = await espera(tela3, (x) => x && x.y0 === 12000 && x.atual && x.atual.y === 12049);
    const certa50 = cols(0, 50, 0.01);
    ok(v3 && v3.n === 50 && v3.y0 === 12000 && v3.y1 === 12049 && v3.atual && v3.atual.y === 12049 && v3.tend && v3.tend.t0.length === 50
       && JSON.stringify(v3.tend.min.y) === JSON.stringify(certa50.min.y) && /^Run|^Continuous/.test(v3.st),
       `quando a rede volta: a tela atual (${v3 && v3.y0}–${v3 && v3.y1}), o mostrador de agora (${v3 && v3.atual && v3.atual.y}) e a `
       + `tendência inteira (${v3 && v3.tend && v3.tend.t0.length} colunas, as 3 novas emendadas no scope)`);
    await publica({ tipo: "bancada", t: 1.3, atual: { y: 12059 }, tendencia: { versao: 2, largura: 0.01, i0: 49, ...cols(49, 52, 0.01) } });
    await publica({ tipo: "dados", lote: amostras(12050, 12060) });
    v3 = await espera(tela3, (x) => x && x.y1 === 12059 && x.tend && x.tend.t0.length === 52);
    const certa52 = cols(0, 52, 0.01);
    ok(v3 && v3.n === 50 && v3.y0 === 12010 && v3.y1 === 12059 && v3.tend && JSON.stringify(v3.tend.max.y) === JSON.stringify(certa52.max.y)
       && JSON.stringify(v3.tend.t0) === JSON.stringify(certa52.t0),
       `e depois emenda o que vem: as amostras rolam (${v3 && v3.y0}–${v3 && v3.y1}) e a tendência cresce pelos pedaços `
       + `(${v3 && v3.tend && v3.tend.t0.length} colunas, iguais à inteira)`);
    // a aba escondida fecha a conexão (passados 30 s); a bancada termina enquanto isso; a outra página, travada, fica para
    // trás com o fim esperando
    await sc.evaluate(() => { fonteEventos.close(); fonteEventos = null; });
    trava(true); await encher();
    await publica({ tipo: "fim" });
    trava(false);
    v3 = await espera(tela3, (x) => x && /terminou|finished/.test(x.st));
    ok(v3 && /terminou|finished/.test(v3.st) && v3.y0 === 12010, `o fim que chegou com ela para trás chega: "${v3 && v3.st}"`);
    await sc.evaluate(() => conectaVivo());          // a aba volta a aparecer: reconecta (?ativa=1, a já terminada não viria)
    let vs = null;
    for (let i = 0; i < 60; i++) { vs = await tela(); if (vs && /terminou|finished/.test(vs.st)) break; await sc.waitForTimeout(150); }
    ok(vs && /terminou|finished/.test(vs.st) && vs.y0 === 12010 && vs.y1 === 12059,
       `a aba que volta depois do fim fica sabendo dele, com a última tela (${vs && vs.y0}–${vs && vs.y1}): "${vs && vs.st}"`);
    // 7. a conexão que cai sozinha (a rede, o proxy): o navegador reconectaria no mesmo endereço de quando a página abriu
    // (sem a rodada: ela abriu antes); se a bancada termina nesse meio tempo, a página refaz o endereço e fica sabendo
    ok(await publica({ tipo: "inicio", meta: { ...META, rotulo: "bancada_queda" } }) === 200, "uma bancada nova, para a queda");
    await publica({ tipo: "dados", lote: amostras(20000, 20050) });
    v3 = await espera(tela3, (x) => x && x.y0 === 20000);
    const urlAntes = await p3.evaluate(() => fonteEventos && fonteEventos.url);
    let recusa = true;                               // o proxy recusa conexões novas: a página fica sem conexão um tempo
    prox.removeAllListeners("connection");
    prox.on("connection", (c) => { if (recusa) return c.destroy(); const up = net.connect(PORTA_PAGINA_ISOLADA, "127.0.0.1"); ups.push(up);
      c.on("data", (d) => up.write(Buffer.from(d.toString("latin1").replace(/\r\nHost: [^\r\n]*/gi, "\r\nHost: localhost:" + PORTA_PAGINA_ISOLADA), "latin1")));
      up.on("data", (d) => c.write(d)); for (const [x, y] of [[c, up], [up, c]]) { x.on("error", () => y.destroy()); x.on("close", () => y.destroy()); } });
    for (const u of ups) u.destroy();
    await p3.waitForTimeout(1500);
    await publica({ tipo: "fim" });
    recusa = false;
    v3 = await espera(tela3, (x) => x && /terminou|finished/.test(x.st));
    const urlDepois = await p3.evaluate(() => fonteEventos && fonteEventos.url);
    ok(v3 && /terminou|finished/.test(v3.st) && v3.y0 === 20000 && !/rodada=/.test(urlAntes || "") && /rodada=/.test(urlDepois || ""),
       `a conexão que caiu volta com o endereço refeito (${(urlAntes || "").split("?")[1]} → ${(urlDepois || "").split("?")[1]}) e a página `
       + `fica sabendo do fim: "${v3 && v3.st}"`);
    // 8. com uma bancada no ao vivo, quem publica sem o número da rodada não entra (um publicador de antes, ou um daqui cujo
    // início não chegou): misturado, entraria na janela dela, e o fim dele terminaria a bancada
    ok(await publica({ tipo: "inicio", meta: { ...META, rotulo: "bancada_dona" } }) === 200, "uma bancada nova, dona do ao vivo");
    await publica({ tipo: "dados", lote: amostras(30000, 30050) });
    const semNumero = await fetch(SCOPE + "/maisim/scope/publicar", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tipo: "fim" }) }).then((r) => r.status);
    await p3.waitForTimeout(800);
    v3 = await tela3();
    ok(semNumero === 409 && v3 && !/terminou|finished/.test(v3.st) && v3.y0 === 30000, `o fim sem número não termina a bancada (${semNumero}; "${v3 && v3.st}")`);
    prox.close(); for (const u of ups) u.destroy();
    // 9. a medição (o Fourier) na bancada: com a janela cheia, o número de amostras não muda mais; um quadro novo (outros
    // instantes) recalcula a tabela (antes ela ficava com os números do quadro de quando abriu)
    ok(await publica({ tipo: "inicio", meta: { ...META, rotulo: "bancada_med" } }) === 200, "uma bancada nova, para a medição");
    const seno = (i0, i1, amp) => ({ t: faixa(i0, i1).map((i) => +(i * 1e-4).toFixed(6)), y: faixa(i0, i1).map((i) => amp * Math.sin(2 * Math.PI * 1000 * i * 1e-4)) });
    await publica({ tipo: "quadro", lote: seno(0, 50, 1) });
    await sc.waitForFunction(() => A && A.meta.rotulo === "bancada_med" && A.dados.y && A.dados.y.length === 50 && paineis().some((p) => p.u), null, { timeout: 10000 });
    await sc.evaluate(() => { const p = paineis().find((x) => x.u); p.med.f0 = 1000; intervaloMed(p, 0, 5); });   // 5 períodos de 1 kHz
    const tabela = () => sc.evaluate(() => { const p = paineis().find((x) => x.u), el = p.el.querySelector(".med-tab tbody"); return el ? el.textContent : ""; });   // as linhas
    await sc.waitForTimeout(600);
    const tab1 = await tabela();
    await publica({ tipo: "quadro", lote: seno(50, 100, 2) });   // o quadro seguinte: 5 a 10 ms, fora do intervalo medido
    let tab2 = "";
    for (let i = 0; i < 30; i++) { await sc.waitForTimeout(150); tab2 = await tabela(); if (tab2 !== tab1) break; }
    const semAm = await sc.evaluate(() => tr("scope.med.e_sem_amostras"));
    ok(/^y\S*1 ∠ -90/.test(tab1) && tab2.includes(semAm),
       `a tabela recalcula a cada quadro: com o 1º, o pico 1 ("${tab1.slice(0, 60)}…"); com o seguinte, fora do intervalo: "${tab2.slice(0, 60)}…"`);
    await sc.evaluate(() => { const p = paineis().find((x) => x.u); intervaloMed(p, 5, 10); });
    await sc.waitForTimeout(400);
    const tab3 = await tabela();
    await publica({ tipo: "dados", lote: seno(100, 110, 3) });   // a janela rola 1 ms: o intervalo de 5 a 10 ms perde o 1º ms
    let tab4 = "";
    for (let i = 0; i < 30; i++) { await sc.waitForTimeout(150); tab4 = await tabela(); if (tab4 !== tab3) break; }
    const incompleta = await sc.evaluate(() => tr("scope.med.e_incompleta", { N: 40, Nesp: 50 }));
    ok(/^y\S*2 ∠ -90/.test(tab3) && tab4.includes(incompleta),
       `e com as amostras que rolam: o pico 2 no intervalo de 5 a 10 ms ("${tab3.slice(0, 50)}…"); rolado 1 ms, "${tab4.slice(0, 60)}…"`);
    ok(erros.length === 0, `sem erro na página${erros.length ? ": " + erros.join(" | ") : ""}`);
  } catch (e) { ok(false, "exceção: " + e.message); } finally { await b.close(); }
  console.log(falhas ? `\n${falhas} FALHA(S)` : "\nTUDO OK");
  process.exit(falhas ? 1 : 0);
})();
