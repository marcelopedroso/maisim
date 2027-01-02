// A tela do app do MaiSim num Android (o emulador do pacote/android/emulador/prova.sh), pela WebView do próprio app, como quem
// usa com o dedo: o Início com os exemplos, abrir o buck, tocar numa peça, escrever nela com o teclado do celular, rodar, ver o Scope,
// as abas Controle e IA, exportar para os Downloads (o circuito, uma imagem, uma figura) e importar de lá, o que abre por cima e no
// navegador, deitar o celular, e o Voltar do sistema em cada um. Uma foto do celular em cada
// passo. Qualquer erro de JavaScript reprova.
// uso: node pacote/android/emulador/tela.js <pasta das fotos>   (precisa do pacote playwright e do adb; o APK de teste, de debug)
const { _android } = require("playwright");
const fs = require("fs"), path = require("path");
const SAI = process.argv[2];
let falhas = 0;
const ok = (c, txt) => { console.log((c ? "OK   " : "FALHA") + " " + txt); if (!c) falhas++; };
(async () => {
  const [cel] = await _android.devices();
  // (pelo nome do soquete: por "pkg", o Playwright confunde o app com os processos que ele abriu, o proot e o MaiSim)
  const pid = (await cel.shell("pidof app.maisim")).toString().trim().split(/\s+/)[0];
  const pg = await (await cel.webView({ socketName: `webview_devtools_remote_${pid}` }, { timeout: 60000 })).page(), erros = [];
  pg.setDefaultTimeout(60000);
  pg.on("pageerror", (e) => erros.push(e.message));
  const foto = async (n) => { await pg.waitForTimeout(1200); fs.writeFileSync(path.join(SAI, `tela-${n}.png`), await cel.screenshot()); };
  const sh = async (c) => (await cel.shell(c)).toString().trim(), onde = () => pg.evaluate(() => document.querySelector('.aba[aria-selected="true"]').dataset.tab);
  // o Voltar do sistema, e o que tem de acontecer depois dele (espera: num celular lento, leva um pouco)
  // (antes, a janela do app pronta: no meio da animação de girar a tela, o Android descarta o toque)
  const pronta = async () => /app\.maisim/.test(await sh("dumpsys window | grep mCurrentFocus"));
  const volta = async (cond) => { await pg.waitForTimeout(1000); for (let k = 0; k < 20 && !await pronta(); k++) await pg.waitForTimeout(300); await sh("input keyevent 4"); for (const fim = Date.now() + 15000; Date.now() < fim; await pg.waitForTimeout(200)) if (await cond()) return true; return false; };
  // um texto da tela do próprio Android (o seletor de arquivos), pelo uiautomator
  const acha = async (re) => { const x = (await sh("uiautomator dump /sdcard/u.xml > /dev/null; cat /sdcard/u.xml")).split("<node").find((no) => re.test(no)); return x && (x.match(/bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]/) || []).slice(1).map(Number); };
  const toca = async (re, s = 12) => { for (const fim = Date.now() + s * 1000; Date.now() < fim;) { const r = await acha(re); if (r && r.length) { await sh(`input tap ${(r[0] + r[2]) >> 1} ${(r[1] + r[3]) >> 1}`); return true; } } return false; };
  const baixado = async (re) => { let l = ""; for (let k = 0; k < 40; k++) { l = (await sh("su 0 ls -1s /data/media/0/Download/")).split("\n").find((x) => re.test(x) && !/^ *0 /.test(x)) || ""; if (l) return l.trim(); await pg.waitForTimeout(500); } return ""; };
  // a janela que o MaiSim abriu por cima (pelo endereço: o Android cria antes uma provisória, que some)
  const janela = async (re) => { for (const fim = Date.now() + 30000; Date.now() < fim; await pg.waitForTimeout(300)) { const j = pg.context().pages().find((x) => re.test(x.url()) && !x.isClosed()); if (j) return j; } throw new Error(`a janela ${re} não abriu: ${pg.context().pages().map((x) => x.url())}`); };
  const t0 = Date.now(), seg = () => ((Date.now() - t0) / 1000).toFixed(1) + " s";
  try {
    console.log("     " + await pg.evaluate(() => `${innerWidth} × ${innerHeight}, ${navigator.userAgent.match(/Chrome\/[\d.]+/)}`));
    await pg.locator("#l-exemplos .linha").first().waitFor();
    const n = await pg.locator("#l-exemplos .linha").count(); ok(n >= 40, `Início: ${n} exemplos (${seg()})`); await foto("1-inicio");
    await pg.locator("#l-exemplos .linha", { has: pg.getByText("exemplo_buck", { exact: true }) }).click();
    await pg.waitForFunction(() => /\d+ elementos|\d+ elements/.test(document.getElementById("sub").textContent));
    const S = pg.frameLocator("#f-simu"), simu = () => pg.frames().find((f) => /\/maisim\/simu\/\?movel=1/.test(f.url()));
    await S.locator("#svg g.el").first().waitFor();
    ok(true, `o buck abriu: "${await pg.locator("#sub").textContent()}" (${seg()})`); await foto("2-circuito");
    await S.locator('#svg g.el[data-i="0"]').click({ force: true });
    await simu().waitForFunction(() => /mv-props/.test(document.body.className)); ok(true, "tocar numa peça sobe o painel dela"); await foto("3-peca");
    // o teclado do celular: a tela encolhe e o campo tocado fica à vista; o Voltar fecha o teclado, depois o painel da peça
    await sh("settings put secure show_ime_with_hard_keyboard 1"); const alto = await pg.evaluate(() => innerHeight);
    const campo = S.locator("#props input[type=text], #props input:not([type])").last(), cx = await campo.boundingBox();
    await campo.scrollIntoViewIfNeeded(); const cx2 = (await campo.boundingBox()) || cx, dpr = await pg.evaluate(() => devicePixelRatio);
    const topoTela = Number(((await sh("uiautomator dump /sdcard/u.xml > /dev/null; cat /sdcard/u.xml")).match(/class="android\.webkit\.WebView"[^>]*bounds="\[\d+,(\d+)\]/) || [0, 0])[1]);   // onde a página começa na tela
    await sh(`input tap ${Math.round((cx2.x + cx2.width / 2) * dpr)} ${Math.round((cx2.y + cx2.height / 2) * dpr + topoTela)}`);
    const subiu = await pg.waitForFunction((a) => innerHeight < a - 100, alto, { timeout: 15000 }).then(() => true, () => false);
    await pg.waitForTimeout(800); const visto = await campo.boundingBox(), h1 = await pg.evaluate(() => innerHeight); await foto("3b-teclado");
    ok(subiu && visto && visto.y >= 0 && visto.y + visto.height <= h1, `o teclado sobe e o campo fica à vista (tela de ${alto} para ${h1}; campo em ${visto && Math.round(visto.y)})`);
    const fechou = await volta(() => pg.evaluate((a) => innerHeight > a - 50, alto)), ainda = await simu().evaluate(() => document.body.classList.contains("mv-props"));
    ok(fechou && ainda && await volta(() => simu().evaluate(() => !document.body.classList.contains("mv-props"))) && await onde() === "circuito", "o Voltar fecha o teclado e, de novo, o painel da peça");
    const r0 = Date.now(); await pg.locator("#rodar").click();
    await pg.waitForFunction(() => /rodada pronta|run ready|ready/i.test(document.getElementById("sub").textContent), null, { timeout: 180000 });
    ok(true, `rodou em ${((Date.now() - r0) / 1000).toFixed(1)} s: "${await pg.locator("#sub").textContent()}"`);
    await pg.locator('.aba[data-tab="scope"]').click();
    await pg.frameLocator("#f-scope").locator(".u-over").first().waitFor({ state: "attached" });
    ok(true, `o Scope mostra ${await pg.frameLocator("#f-scope").locator(".u-over").count()} gráfico(s)`); await foto("4-scope");
    ok(await volta(async () => await onde() === "circuito"), `o Voltar, no Scope, vai ao Circuito (${await onde()})`);
    await pg.locator('.aba[data-tab="controle"]').click(); await simu().waitForFunction(() => /vm-controle/.test(document.body.className)); await foto("5-controle");
    await pg.locator('.aba[data-tab="ia"]').click(); await simu().waitForFunction(() => /vm-ia/.test(document.body.className)); await foto("6-ia");
    await pg.locator('.aba[data-tab="inicio"]').click(); await pg.locator("#l-exemplos .linha").first().waitFor(); ok(true, "Controle, IA e de volta ao Início");
    // exportar o .msd: o app baixa e grava nos Downloads do celular
    await pg.locator('.aba[data-tab="circuito"]').click(); await pg.locator("#mais").click(); await pg.locator("#gaveta button", { hasText: /Export/ }).click();
    const msd = await baixado(/exemplo_buck\.msd$/); ok(msd, `exportar o circuito: nos Downloads (${msd || await sh("su 0 ls /data/media/0/Download/") || "nada"})`);
    // o que a página monta na hora: a imagem de um painel do Scope (data:) e uma figura (blob:), esta numa janela por cima
    await pg.locator('.aba[data-tab="scope"]').click(); const C = pg.frameLocator("#f-scope");
    await C.locator(".cartao .b-opc").first().click(); await C.locator(".menu-opc .o-png").click();
    const png = await baixado(/\.png$/); ok(png, `a imagem do Scope: nos Downloads (${png || "nada"})`);
    await pg.evaluate(() => { window.mesmaTela = 1; });
    await C.locator(".cartao .b-opc").first().click(); await C.locator(".menu-opc .o-figuras").click();
    const fig = await janela(/\/figuras\//); fig.on("pageerror", (e) => erros.push("figuras: " + e.message)); await fig.locator("#previa-caixa .folha:visible").waitFor();
    ok(await fig.evaluate(() => document.documentElement.scrollWidth <= innerWidth && !document.querySelector(".maisim-nav, #maisim-nav")), "o Figuras abre com a figura, na largura da tela"); await foto("9-figuras");
    await fig.locator('[data-formato="pdf"]').click(); const pdf = await baixado(/figura_maisim.*\.pdf$/); ok(pdf, `a figura em PDF: nos Downloads (${pdf || "nada"})`);
    ok(await volta(() => fig.isClosed()) && await onde() === "scope" && await pg.evaluate(() => window.mesmaTela) === 1, "o Voltar fecha o Figuras, e o Scope está como estava");
    // o guia do controle, por cima; e um endereço de fora, no navegador do celular
    await pg.locator('.aba[data-tab="controle"]').click(); await S.locator("#ctl-guia").click(); const guia = await janela(/guia\.html/); await pg.waitForTimeout(1500); await foto("10-guia");
    ok(await volta(() => guia.isClosed()) && await onde() === "controle" && await pg.evaluate(() => window.mesmaTela) === 1, "o guia do controle abre por cima, e o Voltar retorna ao Controle");
    await sh("logcat -c"); await pg.evaluate(() => { const a = document.createElement("a"); a.id = "de-fora"; a.href = "https://maisim.org/"; a.target = "_blank"; a.textContent = "x"; a.style.cssText = "position:fixed;left:0;top:0;width:90px;height:90px;z-index:999;background:#fff"; document.body.append(a); });
    await pg.locator("#de-fora").click(); await pg.waitForTimeout(3000);
    const fora = await sh("logcat -d -s ActivityTaskManager | grep -m1 'android.intent.action.VIEW.*maisim.org'"); await sh("am start -n app.maisim/.MainActivity"); await pg.waitForTimeout(2000);
    await pg.evaluate(() => document.getElementById("de-fora").remove());
    ok(fora && await onde() === "controle" && await pg.evaluate(() => window.mesmaTela) === 1, `um endereço de fora abre no navegador do celular, e o app fica como estava${fora ? "" : " (não abriu)"}`);
    // importar o .msd que saiu, pelo seletor de arquivos do Android
    await pg.locator('.aba[data-tab="inicio"]').click(); await pg.locator("#imp-msd").click();
    let achou = await toca(/text="exemplo_buck\.msd"/); if (!achou) { await foto("11-seletor"); await toca(/content-desc="(Show roots|Mostrar ra[^"]*)"/); await pg.waitForTimeout(1500); await toca(/text="Downloads?"/); achou = await toca(/text="exemplo_buck\.msd"/); }
    const veio = achou && await pg.waitForFunction(() => /exemplo_buck/.test(document.getElementById("aviso-tx").textContent), null, { timeout: 40000 }).then(() => true, () => false); await foto("12-importado");
    ok(veio, `importar o .msd: "${await pg.locator("#aviso-tx").textContent()}"`);
    await pg.locator('.aba[data-tab="circuito"]').click();
    // deitado, e de pé de novo: o circuito e a barra de baixo na tela
    await sh("settings put system accelerometer_rotation 0; settings put system user_rotation 1"); await pg.waitForFunction(() => innerWidth > innerHeight, null, { timeout: 20000 });
    const barra = await pg.evaluate(() => { const r = document.querySelector(".aba").getBoundingClientRect(); return r.bottom <= innerHeight + 1 && r.height > 20; });
    ok(barra && await S.locator("#svg g.el").first().isVisible(), "deitado: o circuito e a barra de baixo cabem"); await foto("8-deitado");
    await sh("settings put system user_rotation 0"); await pg.waitForFunction(() => innerWidth < innerHeight, null, { timeout: 20000 });
    ok(await volta(async () => await onde() === "inicio"), `o Voltar, no Circuito, vai ao Início (${await onde()})`);
    // todas as abas, duas voltas rápidas (quem toca depressa)
    for (let k = 0; k < 2; k++) for (const a of ["circuito", "scope", "controle", "ia", "inicio"]) { await pg.locator(`.aba[data-tab="${a}"]`).click(); await pg.waitForTimeout(250); }
    await foto("7-inicio");
  } catch (e) { ok(false, String(e.message || e).split("\n").slice(0, 6).join(" | ")); await foto("falhou").catch(() => {}); }
  ok(!erros.length, `nenhum erro de JavaScript${erros.length ? ": " + erros.slice(0, 5).join(" | ") : ""}`);
  await cel.close(); process.exit(falhas ? 1 : 0);
})();
