// A tela do app do MaiSim num Android (o emulador do pacote/android/emulador/prova.sh), pela WebView do próprio app, como quem
// usa com o dedo: o Início com os exemplos, abrir o buck, tocar numa peça, rodar, ver o Scope, as abas Controle e IA, e voltar. Uma
// foto do celular em cada passo. Qualquer erro de JavaScript reprova.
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
    await S.locator("#props .mv-alca button").click();
    const r0 = Date.now(); await pg.locator("#rodar").click();
    await pg.waitForFunction(() => /rodada pronta|run ready|ready/i.test(document.getElementById("sub").textContent), null, { timeout: 180000 });
    ok(true, `rodou em ${((Date.now() - r0) / 1000).toFixed(1)} s: "${await pg.locator("#sub").textContent()}"`);
    await pg.locator('.aba[data-tab="scope"]').click();
    await pg.frameLocator("#f-scope").locator(".u-over").first().waitFor({ state: "attached" });
    ok(true, `o Scope mostra ${await pg.frameLocator("#f-scope").locator(".u-over").count()} gráfico(s)`); await foto("4-scope");
    await pg.locator('.aba[data-tab="controle"]').click(); await simu().waitForFunction(() => /vm-controle/.test(document.body.className)); await foto("5-controle");
    await pg.locator('.aba[data-tab="ia"]').click(); await simu().waitForFunction(() => /vm-ia/.test(document.body.className)); await foto("6-ia");
    await pg.locator('.aba[data-tab="inicio"]').click(); await pg.locator("#l-exemplos .linha").first().waitFor(); ok(true, "Controle, IA e de volta ao Início");
    // todas as abas, duas voltas rápidas (quem toca depressa)
    for (let k = 0; k < 2; k++) for (const a of ["circuito", "scope", "controle", "ia", "inicio"]) { await pg.locator(`.aba[data-tab="${a}"]`).click(); await pg.waitForTimeout(250); }
    await foto("7-inicio");
  } catch (e) { ok(false, String(e.message || e).split("\n").slice(0, 6).join(" | ")); await foto("falhou").catch(() => {}); }
  ok(!erros.length, `nenhum erro de JavaScript${erros.length ? ": " + erros.slice(0, 5).join(" | ") : ""}`);
  await cel.close(); process.exit(falhas ? 1 : 0);
})();
