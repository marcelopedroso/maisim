// A tela do app do MaiSim num Android (o emulador do pacote/android/emulador/prova.sh), pela WebView do próprio app, como quem
// usa com o dedo: o Início com os exemplos, abrir o buck, tocar numa peça, escrever nela com o teclado do celular, rodar, ver o Scope,
// as abas Controle e IA, exportar para os Downloads, deitar o celular, e o Voltar do sistema em cada um. Uma foto do celular em cada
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
  const volta = async () => { await sh("input keyevent 4"); await pg.waitForTimeout(700); };   // o Voltar do sistema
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
    await volta(); await pg.waitForFunction((a) => innerHeight > a - 50, alto, { timeout: 15000 });
    await volta();
    ok(!await simu().evaluate(() => document.body.classList.contains("mv-props")) && await onde() === "circuito", "o Voltar fecha o teclado e, de novo, o painel da peça");
    const r0 = Date.now(); await pg.locator("#rodar").click();
    await pg.waitForFunction(() => /rodada pronta|run ready|ready/i.test(document.getElementById("sub").textContent), null, { timeout: 180000 });
    ok(true, `rodou em ${((Date.now() - r0) / 1000).toFixed(1)} s: "${await pg.locator("#sub").textContent()}"`);
    await pg.locator('.aba[data-tab="scope"]').click();
    await pg.frameLocator("#f-scope").locator(".u-over").first().waitFor({ state: "attached" });
    ok(true, `o Scope mostra ${await pg.frameLocator("#f-scope").locator(".u-over").count()} gráfico(s)`); await foto("4-scope");
    await volta(); ok(await onde() === "circuito", `o Voltar, no Scope, vai ao Circuito (${await onde()})`);
    await pg.locator('.aba[data-tab="controle"]').click(); await simu().waitForFunction(() => /vm-controle/.test(document.body.className)); await foto("5-controle");
    await pg.locator('.aba[data-tab="ia"]').click(); await simu().waitForFunction(() => /vm-ia/.test(document.body.className)); await foto("6-ia");
    await pg.locator('.aba[data-tab="inicio"]').click(); await pg.locator("#l-exemplos .linha").first().waitFor(); ok(true, "Controle, IA e de volta ao Início");
    // exportar o .msd: o app baixa e grava nos Downloads do celular
    await pg.locator('.aba[data-tab="circuito"]').click(); await pg.locator("#mais").click(); await pg.locator("#gaveta button", { hasText: /Export/ }).click();
    let msd = ""; for (let k = 0; k < 40 && !/\.msd/.test(msd); k++) { await pg.waitForTimeout(500); msd = await sh("ls -s /sdcard/Download/ | grep msd"); }
    ok(/[1-9]\d* .*exemplo_buck.*\.msd$/m.test(msd), `exportar: nos Downloads (${msd || "nada"})`);
    // deitado, e de pé de novo: o circuito e a barra de baixo na tela
    await sh("settings put system accelerometer_rotation 0; settings put system user_rotation 1"); await pg.waitForFunction(() => innerWidth > innerHeight, null, { timeout: 20000 });
    const barra = await pg.evaluate(() => { const r = document.querySelector(".aba").getBoundingClientRect(); return r.bottom <= innerHeight + 1 && r.height > 20; });
    ok(barra && await S.locator("#svg g.el").first().isVisible(), "deitado: o circuito e a barra de baixo cabem"); await foto("8-deitado");
    await sh("settings put system user_rotation 0"); await pg.waitForFunction(() => innerWidth < innerHeight, null, { timeout: 20000 });
    await volta(); ok(await onde() === "inicio", "o Voltar, no Circuito, vai ao Início");
    // todas as abas, duas voltas rápidas (quem toca depressa)
    for (let k = 0; k < 2; k++) for (const a of ["circuito", "scope", "controle", "ia", "inicio"]) { await pg.locator(`.aba[data-tab="${a}"]`).click(); await pg.waitForTimeout(250); }
    await foto("7-inicio");
  } catch (e) { ok(false, String(e.message || e).split("\n").slice(0, 6).join(" | ")); await foto("falhou").catch(() => {}); }
  ok(!erros.length, `nenhum erro de JavaScript${erros.length ? ": " + erros.slice(0, 5).join(" | ") : ""}`);
  await cel.close(); process.exit(falhas ? 1 : 0);
})();
