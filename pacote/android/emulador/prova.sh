#!/usr/bin/env bash
# Abre o app do MaiSim num Android de verdade (o emulador do Google, num runner com KVM), como quem acabou de instalar: o APK
# de teste monta a base que traz dentro, baixa o MaiSim de um servidor daqui que cai duas vezes no meio (servidor.py), instala,
# liga e mostra a tela do celular. O Android fica sem internet: o app não pode precisar de mais nada. Depois: a tela usada com
# o dedo (tela.js), o mesmo teste de fumaça dos outros pacotes contra o MaiSim do app, e a segunda abertura, sem servidor nenhum.
# Precisa do node com o playwright (NODE_PATH), para a tela do app (tela.js).
# uso: pacote/android/emulador/prova.sh <versão da API: 29, 35…> <app-debug.apk, x86_64> <MaiSim-….tar.gz, x86_64> <pasta das fotos e dos registros>
set -uo pipefail
R="$(cd "$(dirname "$0")/../../.." && pwd)"
API=$1; APK=$2; PAC=$3; SAI=$4; mkdir -p "$SAI"; SAI="$(cd "$SAI" && pwd)"
BIN="$ANDROID_HOME/cmdline-tools/latest/bin"; export PATH="$BIN:$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
IMG="system-images;android-$API;google_apis;x86_64"; SERIE=emulator-5554; export ANDROID_SERIAL=$SERIE
falhou() {
  echo "::error::Android $API: $*"; foto falhou
  adb logcat -d 2> /dev/null | tail -3000 > "$SAI/logcat.txt"; grep -E "app.maisim|AndroidRuntime|avc: |SIGSYS" "$SAI/logcat.txt" | tail -40
  registros; cat "$SAI/servidor.txt"; exit 1
}
foto() { adb exec-out screencap -p > "$SAI/$1.png" 2> /dev/null; }
registros() {
  adb exec-out run-as app.maisim cat files/logs/maisim.log > "$SAI/maisim.log" 2> /dev/null; tail -25 "$SAI/maisim.log"
  adb exec-out run-as app.maisim sh -c 'tail -n 60 files/ubuntu/root/.cache/maisim/logs/*.log' > "$SAI/maisim-dentro.log" 2> /dev/null; tail -40 "$SAI/maisim-dentro.log"
}
espera() { local n=$1; shift; for _ in $(seq 1 "$n"); do "$@" && return 0; sleep 1; done; return 1; }
no_ar() { [ "$(curl -s -o /dev/null -m 3 -w '%{http_code}' http://127.0.0.1:7300/movel.html)" = 200 ]; }
ligou() { [ "$(adb shell getprop sys.boot_completed 2> /dev/null | tr -d '\r')" = 1 ]; }

for _ in 1 2 3; do                                                       # (o servidor do Google às vezes falha)
  (yes 2> /dev/null || true) | sdkmanager --install "$IMG" emulator platform-tools > "$SAI/sdk.txt" 2>&1
  [ -d "$ANDROID_HOME/system-images/android-$API/google_apis/x86_64" ] && [ -x "$ANDROID_HOME/emulator/emulator" ] && break; sleep 20
done
echo no | avdmanager create avd -n prova -k "$IMG" -d pixel_6 --force > /dev/null || exit 1
C=$(find "$HOME/.android" "$HOME/.config/.android" -path '*prova.avd/config.ini' 2> /dev/null | head -1)
printf 'hw.ramSize=4096\nhw.cpu.ncore=4\ndisk.dataPartition.size=6G\nvm.heapSize=512\n' >> "$C"
emulator -avd prova -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect > "$SAI/emulador.txt" 2>&1 &
E=$!; python3 "$R/pacote/android/emulador/servidor.py" 8899 "$PAC" "$SAI/servidor.txt" & S=$!
trap 'kill $E $S 2> /dev/null' EXIT
espera 300 ligou || { tail -20 "$SAI/emulador.txt"; falhou "o Android não ligou"; }
adb shell settings put global window_animation_scale 0
adb shell 'svc wifi disable; svc data disable'                          # sem internet: só o servidor daqui, pelo cabo
adb reverse tcp:8899 tcp:8899 > /dev/null; adb forward tcp:7300 tcp:7300 > /dev/null
adb install -r -g "$APK" > /dev/null || falhou "o APK não instalou"
t0=$SECONDS; adb shell am start -W -n app.maisim/.MainActivity > /dev/null
sleep 2; foto 1-montando
espera 300 grep -q caiu "$SAI/servidor.txt" || falhou "o download não começou"
sleep 6; foto 2-sem-internet
espera 120 grep -q inteiro "$SAI/servidor.txt" || falhou "o download não terminou"
echo "Android $API: baixou tudo em $((SECONDS - t0)) s"
espera 600 no_ar || falhou "o MaiSim não ligou"
echo "Android $API: a primeira abertura levou $((SECONDS - t0)) s"
# cada pedaço começou onde o de antes parou (o app pode não ter lido os últimos blocos que o servidor mandou): nada do zero
awk -v t="$(stat -c %s "$PAC")" '$2 == "caiu" || $2 == "inteiro" { if (n && ($3 < 0.25 * t || $3 > fim)) ruim = 1; if (n == 2 && $3 < 0.65 * t) ruim = 1; n++; fim = $4 } END { exit ruim || n != 3 }' "$SAI/servidor.txt" \
  || falhou "o download não continuou de onde parou"
sleep 8; foto 3-pronto
node "$R/pacote/android/emulador/tela.js" "$SAI" || falhou "a tela do app"
MAISIM_FUMACA_S=6 python3 "$R/pacote/fumaca_api.py" 7300 "$R" | tee "$SAI/fumaca.txt" | grep -vE "exemplo_" || true
grep -q "exemplos abriram e rodaram" "$SAI/fumaca.txt" || falhou "o teste de fumaça"
# a segunda abertura: sem servidor, sem baixar nada
kill $S; adb shell am force-stop app.maisim; sleep 3; no_ar && falhou "o MaiSim ficou no ar depois de o Android parar o app"
t0=$SECONDS; adb shell am start -n app.maisim/.MainActivity > /dev/null
espera 180 no_ar || falhou "a segunda abertura"
echo "Android $API: a segunda abertura levou $((SECONDS - t0)) s"; sleep 6; foto 4-segunda
adb exec-out run-as app.maisim sh -c 'du -sm files' | tee "$SAI/tamanho.txt"
registros > /dev/null; echo "Android $API: ok"
