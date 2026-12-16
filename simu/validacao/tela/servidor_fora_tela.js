// O MaiSim deste computador desligado com a janela aberta (Marcelo, 14/12: o lançador desligou o MaiSim com a janela escondida;
// a página continuou na tela sem servidor, a lista da nuvem dava "Failed to fetch" e a janela da conta ainda dizia "Conectado
// como…"). Sem a instância de teste: um servidor de mentira aqui mesmo, numa porta livre, serve uma página com o trilho
// (app/public/maisim-nav.js) e responde o sinal de vida; o teste o derruba e o sobe de novo.
//   - o trilho: com o lançador vigiando (vigiada), o servidor fora → o aviso fixo no alto ("foi desligado"), com Tentar de novo;
//     de volta no ar → "no ar de novo", com Recarregar; sem lançador vigiando (a versão de programador, o online) → nada;
//   - a janela da conta (simu/static/conta.js, no node): um pedido sem resposta vira "sem_servidor", com o texto do MaiSim (não
//     o "Failed to fetch" do navegador), e a conta lida antes continua com o erro em cima dela, em vez de parecer conectada.
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path"), vm = require("vm");
const RAIZ = path.resolve(__dirname, "../../..");
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
const dorme = (ms) => new Promise((r) => setTimeout(r, ms));
const ate = async (cond, s) => { const fim = Date.now() + s * 1000; while (Date.now() < fim) { if (await cond()) return true; await dorme(200); } return false; };

// ---------------------------------------------------------------- o servidor de mentira (a página do MaiSim)
const NAV = fs.readFileSync(path.join(RAIZ, "app/public/maisim-nav.js"), "utf8");
const PAGINA = `<!doctype html><html><head><meta charset="utf-8"><title>MaiSim</title></head><body><p>página</p><script src="/maisim-nav.js"></script></body></html>`;
let vigiada = true, sinais = 0;
const conexoes = new Set();
const atende = (req, res) => {
  const u = req.url.split("?")[0];
  if (u === "/") { res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); return res.end(PAGINA); }
  if (u === "/maisim-nav.js") { res.writeHead(200, { "Content-Type": "text/javascript; charset=utf-8" }); return res.end(NAV); }
  if (u === "/maisim/vivo") { sinais++; res.writeHead(200, { "Content-Type": "application/json", Connection: "close" }); return res.end(JSON.stringify({ vigiada })); }
  res.writeHead(404, { "Content-Type": "application/json", Connection: "close" }); res.end("{}");
};
let srv = null;
const sobe = (porta) => new Promise((r) => { srv = http.createServer(atende); srv.on("connection", (c) => { conexoes.add(c); c.on("close", () => conexoes.delete(c)); });
  srv.listen(porta || 0, "127.0.0.1", () => r(srv.address().port)); });
const derruba = () => new Promise((r) => { for (const c of conexoes) c.destroy(); srv.close(() => r()); });

// ---------------------------------------------------------------- a janela da conta, no node
// uma definição do topo do arquivo: "function x(" / "async function x(" até a "}" na coluna 0
function pega(src, nome) {
  const L = src.split("\n");
  const i = L.findIndex((l) => l.startsWith(`function ${nome}(`) || l.startsWith(`async function ${nome}(`));
  if (i < 0) throw new Error(`não achei ${nome}`);
  let f = i; while (f < L.length && !/^}/.test(L[f])) f++;
  return L.slice(i, f + 1).join("\n");
}
async function contaNoNode() {
  const src = fs.readFileSync(path.join(RAIZ, "simu/static/conta.js"), "utf8");
  const temPede = /^async function pedeLocal\(/m.test(src);
  const nomes = [...(temPede ? ["pedeLocal"] : []), "apiConta", "apiNuvemComp", "contaErro", "nuvemErro", "desenhaJanelaConta"];
  const textos = {};                                     // as chaves que existem (maisimI18n.tem): as dos dicionários de verdade
  const dic = fs.readFileSync(path.join(RAIZ, "simu/static/textos_conta.js"), "utf8");
  for (const m of dic.matchAll(/^\s*"([\w.]+)":/gm)) textos[m[1]] = true;
  class El { constructor() { this.innerHTML = ""; this.classList = { toggle() {} }; this.style = {}; } querySelector(q) { return q === ".m-ok" ? new El() : null; } querySelectorAll() { return []; } }
  const modal = new El();
  const ctx = {
    conta: { estado: null, falha: "", janela: { querySelector: () => modal }, desenhado: "", nuvem: null, nuvemLendo: true, nuvemFalha: "", comp: null, compLendo: true,
      compFalha: "", nuvemAba: "seus", fazendo: null, aviso: "", resumo: null, pedindo: false, copiado: false },
    fetch: async () => { throw new TypeError("Failed to fetch"); },   // o servidor do MaiSim fora: o navegador recusa o pedido
    tr: (k, p) => k + (p ? " " + JSON.stringify(p) : ""), trHtml: (k) => k, escT: (x) => String(x),
    maisimI18n: { tem: (k) => !!textos[k] }, contaTamanho: (n) => `${n} B`, htmlPainelNuvem: () => "<painel>", nuvemOrdem: () => "recentes",
    filtraBuscaNuvem() {}, leNuvem() {}, leComp() {}, fechaJanelaConta() {}, document: { activeElement: null }, JSON, String, Math, Error, TypeError,
  };
  vm.createContext(ctx);
  vm.runInContext(nomes.map((n) => pega(src, n)).join("\n"), ctx);
  let erro = null;
  try { await vm.runInContext('apiConta("nuvem")', ctx); } catch (e) { erro = e.message; }
  ok(erro === "sem_servidor", `a lista da nuvem com o MaiSim fora: o erro é "sem_servidor", não o do navegador (${erro})`);
  ok(vm.runInContext('nuvemErro("sem_servidor")', ctx) === "nuvem.erro_sem_servidor", "e a lista mostra o texto do MaiSim (nuvem.erro_sem_servidor, pt e en)");
  erro = null;
  try { await vm.runInContext('apiNuvemComp("")', ctx); } catch (e) { erro = e.message; }
  ok(erro === "sem_servidor", `os Compartilhados comigo também (${erro})`);
  // e o texto dos Compartilhados (Codex, #417): na página, quem escreve o erro deles é o compErro do simu.js (simu.comp_erro_*), não o
  // nuvemErro; sem a chave dele, "sem_servidor" virava "erro da nuvem: sem_servidor"
  const simu = fs.readFileSync(path.join(RAIZ, "simu/static/simu.js"), "utf8"), linhaComp = (simu.match(/^const compErro = .*$/m) || [""])[0];
  const dicSimu = fs.readFileSync(path.join(RAIZ, "simu/static/textos_simu.js"), "utf8");
  for (const m of dicSimu.matchAll(/^\s*"([\w.]+)":/gm)) textos[m[1]] = true;
  vm.runInContext(linhaComp.replace(/^const /, "var "), ctx);
  const txtComp = linhaComp ? vm.runInContext('compErro("sem_servidor")', ctx) : "(sem o compErro no simu.js)";
  ok(txtComp === "simu.comp_erro_sem_servidor", `e os Compartilhados mostram o texto do MaiSim (simu.comp_erro_sem_servidor, pt e en): ${txtComp}`);
  // a conta lida antes (conectada) e a leitura de agora que falhou: o erro aparece em cima, e não só "Conectado como…"
  vm.runInContext('conta.estado = { disponivel: true, conectada: true, email: "ana@exemplo.com", plano_nuvem: "admin", usado: 1700000, aparelho: "PC (Linux)" }; conta.falha = "sem_servidor"; desenhaJanelaConta();', ctx);
  ok(/conta\.erro_sem_servidor/.test(modal.innerHTML) && /conta\.conectada/.test(modal.innerHTML),
    "a janela da conta, com a leitura falhando: o aviso de que o MaiSim não respondeu em cima da conta lida antes");
  vm.runInContext('conta.falha = ""; conta.desenhado = ""; desenhaJanelaConta();', ctx);
  ok(!/conta\.erro_sem_servidor|conta-falha/.test(modal.innerHTML), "sem falha: a janela da conta sem o aviso");
  vm.runInContext('conta.estado = null; conta.falha = "sem_servidor"; conta.desenhado = ""; desenhaJanelaConta();', ctx);
  ok(/conta\.erro_sem_servidor/.test(modal.innerHTML), "sem nada lido antes: o texto do MaiSim, não \"MaiSim did not answer: sem_servidor\"");
}

(async () => {
  let b;
  try {
    await contaNoNode();

    const porta = await sobe();
    b = await chromium.launch(); const pg = await (await b.newContext()).newPage();
    const aviso = () => pg.evaluate(() => { const a = document.getElementById("maisim-fora"); return a ? a.dataset.fase : null; });
    const sinal = () => pg.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));   // o trilho dá sinal na hora
    await pg.goto(`http://127.0.0.1:${porta}/`, { waitUntil: "load" });
    ok(await ate(() => sinais > 0, 10), "a página deu sinal de vida (vigiada: o lançador do app no ar)");
    ok(await aviso() === null, "no ar: sem aviso");

    await derruba();
    await sinal();
    await dorme(1000);
    ok(await aviso() === null, "uma falha só (a ponte Windows ↔ WSL às vezes derruba um pedido): ainda sem aviso");
    ok(await ate(async () => (await aviso()) === "fora", 10), "sem resposta de novo: o aviso fixo no alto");
    const txt = await pg.evaluate(() => document.getElementById("maisim-fora").textContent);
    ok(/desligado|shut down/.test(txt) && /Tentar de novo|Try again/.test(txt), `o aviso diz que o MaiSim foi desligado, com Tentar de novo ("${txt.slice(0, 60)}…")`);
    ok(await pg.evaluate(() => document.getElementById("maisim-fora").getAttribute("role")) === "alert", "o aviso é lido pelo leitor de tela (role=alert)");

    await sobe(porta);
    await pg.click("#maisim-fora button");
    ok(await ate(async () => (await aviso()) === "voltou", 10), "de volta no ar, Tentar de novo: o aviso pede para recarregar");
    ok(/Recarregar|Reload/.test(await pg.evaluate(() => document.getElementById("maisim-fora").textContent)), "com o botão Recarregar");
    await Promise.all([pg.waitForNavigation({ waitUntil: "load" }), pg.click("#maisim-fora button")]);
    ok(await aviso() === null, "Recarregar: a página volta, sem aviso");

    // o Atualizar começado em OUTRA janela (Codex, #417): a marca dela no localStorage; aqui o MaiSim cai e nada de aviso
    await pg.evaluate(() => localStorage.setItem("maisim-atualizando", String(Date.now())));
    await derruba();
    await sinal(); await dorme(4500); await sinal(); await dorme(1000);
    ok(await aviso() === null, "o Atualizar de outra janela (a marca maisim-atualizando recente): o MaiSim cai e nenhum aviso");
    await sobe(porta);
    // a marca velha (a janela que atualizava fechou no meio, há mais de 2 min): o aviso volta a valer
    await pg.evaluate(() => localStorage.setItem("maisim-atualizando", String(Date.now() - 180000)));
    await derruba();
    await sinal();
    ok(await ate(async () => (await aviso()) === "fora", 10), "a marca de mais de 2 min não vale: o aviso de desligado");
    await pg.evaluate(() => localStorage.removeItem("maisim-atualizando"));
    await sobe(porta);
    await Promise.all([pg.waitForNavigation({ waitUntil: "load" }), pg.reload()]);

    // sem lançador vigiando (a versão de programador, o MaiSim online): o servidor fora não vira o aviso
    vigiada = false;
    const antes = sinais;
    await pg.reload({ waitUntil: "load" });
    ok(await ate(() => sinais > antes, 10), "sem lançador vigiando: a página dá sinal");
    await derruba();
    await sinal(); await dorme(4500); await sinal(); await dorme(1000);
    ok(await aviso() === null, "sem lançador vigiando, o servidor fora: nenhum aviso");
  } catch (e) {
    ok(false, "erro: " + (e && e.stack || e));
  } finally {
    if (b) await b.close();
    if (srv && srv.listening) await derruba();
  }
  console.log("\n" + (falhas ? `${falhas} FALHA(S)` : "tudo OK"));
  process.exit(falhas ? 1 : 0);
})();
