# O Android emulado dos testes do app (prova.sh e sustos.sh: source daqui). Quem chama define R, API, PAC (o .tar.gz do MaiSim)
# e SAI (a pasta das fotos e dos registros). O servidor.py entrega o PAC pelo cabo (adb reverse), na porta 8899; o MaiSim do app
# aparece aqui na 7300. Precisa de um runner com KVM, do Android SDK (ANDROID_HOME) e do python3.
mkdir -p "$SAI"; SAI="$(cd "$SAI" && pwd)"
export PATH="$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH" ANDROID_SERIAL=emulator-5554
# (o avdmanager e o emulator não procuram o aparelho na mesma pasta quando há um XDG_CONFIG_HOME: os dois usam esta)
export ANDROID_AVD_HOME="$HOME/.android/avd"; mkdir -p "$ANDROID_AVD_HOME"
ADB="$(command -v adb)"; adb() { timeout -k 5 "${ADB_T:-180}" "$ADB" "$@"; }      # (sem o aparelho, o adb espera para sempre)
EMU=; SRV=; NAVEGADOR=0; trap 'kill $EMU $SRV 2> /dev/null' EXIT
# o próprio emulador às vezes cai ("Segmentation fault") ou trava: o Android inteiro deixa de responder, e não só o app. Enquanto
# ele cai, o processo ainda existe por alguns segundos: por isso a pergunta ao Android, e não só ao processo
emulador_vivo() {
  local n; [ -n "$EMU" ] || return 0
  for n in 1 2 3 4 5 6; do
    kill -0 "$EMU" 2> /dev/null || return 1
    [ "$(ADB_T=8 adb shell echo vivo 2> /dev/null | tr -d '\r')" = vivo ] && return 0; sleep 3
  done; return 1
}
falhou() {
  # sai com 75, e o pacotes.yml repete
  emulador_vivo || { echo "::warning::Android $API: o emulador caiu ou travou (o Android inteiro, e não o app), em: $*"; tail -5 "$SAI/emulador.txt"; kill -9 "$EMU" 2> /dev/null; exit 75; }
  echo "::error::Android $API: $*"; ADB_T=20; foto falhou
  adb logcat -d 2> /dev/null | tail -3000 > "$SAI/logcat.txt"; grep -E "app.maisim|AndroidRuntime|avc: |SIGSYS" "$SAI/logcat.txt" | tail -40
  registros; echo "--- o servidor"; cat "$SAI/servidor.txt"; exit 1
}
foto() { adb exec-out screencap -p > "$SAI/$1.png" 2> /dev/null; }
# um comando com o usuário do app (o APK de teste é de debug), sem aspas simples dentro: o adb junta tudo numa linha só
dentro() { adb exec-out "run-as app.maisim sh -c '$1'" < /dev/null; }
registros() {
  dentro 'cat files/logs/maisim.log' > "$SAI/maisim.log" 2> /dev/null; tail -25 "$SAI/maisim.log"
  dentro 'ls -l files files/logs; cat files/logs/maisim-antes.log' > "$SAI/maisim-antes.log" 2> /dev/null
  dentro 'tail -n 60 files/ubuntu/root/.cache/maisim/logs/*.log' > "$SAI/maisim-dentro.log" 2> /dev/null; tail -40 "$SAI/maisim-dentro.log"
}
espera() { local n=$((SECONDS + $1)); shift; while [ $SECONDS -lt $n ]; do "$@" && return 0; sleep 0.5; done; return 1; }
# (o motor do editor e o simulador, como o app espera: a página sozinha liga uns segundos antes)
no_ar() { curl -fs -m 3 http://127.0.0.1:7300/maisim/pronto | grep -q true && curl -fs -o /dev/null -m 8 http://127.0.0.1:7300/maisim/simu/modelos; }
ligou() { [ "$(adb shell getprop sys.boot_completed 2> /dev/null | tr -d '\r')" = 1 ]; }
ligou_ou_morreu() { ligou || ! kill -0 "$EMU" 2> /dev/null; }
abre_app() { adb shell am start -n app.maisim/.MainActivity > /dev/null; }
mata_app() { adb shell am force-stop app.maisim; sleep 2; }
tela_diz() { adb exec-out uiautomator dump /dev/tty 2> /dev/null | grep -qE "$1"; }        # o texto na tela do preparo
# toca no texto da tela (o botão do preparo ou de um aviso)
toca() { local p; p=$(adb exec-out uiautomator dump /dev/tty 2> /dev/null | tr '>' '\n' | grep -iE "$1" | sed -nE 's/.*bounds="\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\]".*/\1 \2 \3 \4/p' | head -1); [ -n "$p" ] && adb shell input tap $(echo "$p" | awk '{ print int(($1 + $3) / 2), int(($2 + $4) / 2) }'); }
# o navegador do Android emulado é o da imagem do Google (o do 10 é o 74) e não se atualiza: abaixo do 94 o app avisa a cada vez que
# abre, e a tela do MaiSim não dá para conferir
velho() { [ "$NAVEGADOR" -lt 94 ]; }
# o app fechou com erro alguma vez ("o MaiSim parou de funcionar")?
sem_queda() { local q; q=$(adb logcat -d -b crash 2> /dev/null | grep -A25 "FATAL EXCEPTION" | grep -A24 "Process: app.maisim"); [ -z "$q" ] || { echo "$q" | head -30; falhou "o app fechou com erro"; }; }
sem_aviso() { ! velho || espera 40 toca 'text="(Go on anyway|Continuar assim)"' || falhou "o navegador $NAVEGADOR é velho e o app não avisou"; }
servidor() { [ -n "$SRV" ] && kill "$SRV" 2> /dev/null; python3 "$R/pacote/android/emulador/servidor.py" 8899 "$PAC" "$SAI/servidor.txt" "$@" & SRV=$!; sleep 1; }

liga_android() {   # liga_android [tamanho da área de dados, em MB]
  local img="system-images;android-$API;google_apis;x86_64" c
  for _ in 1 2 3; do                                                     # (o servidor do Google às vezes falha)
    (yes 2> /dev/null || true) | sdkmanager --install "$img" emulator platform-tools > "$SAI/sdk.txt" 2>&1
    [ -d "$ANDROID_HOME/system-images/android-$API/google_apis/x86_64" ] && [ -x "$ANDROID_HOME/emulator/emulator" ] && break; sleep 20
  done
  echo no | avdmanager create avd -n prova -k "$img" -d pixel_6 --force > /dev/null || exit 1
  c="$ANDROID_AVD_HOME/prova.avd/config.ini"; [ -f "$c" ] || { echo "::error::o Android emulado não foi criado"; exit 1; }
  # o Android 13 faz as vezes de um celular simples: 2 GB de memória e uma tela pequena (360 × 640)
  local mem=4096; [ "$API" = 33 ] && mem=2048
  printf 'hw.ramSize=%s\nhw.cpu.ncore=4\ndisk.dataPartition.size=%sM\n' $mem "${1:-6144}" >> "$c"
  # (o desenho pelo swangle: com o swiftshader_indirect, o emulador 37 caía no Android 15 ao abrir uma segunda WebView, em 4 de 4
  # cópias; com o swangle, nenhuma em 4, com o Figuras aberto e fechado 12 vezes em cada)
  emulator -avd prova -no-window -no-audio -no-boot-anim -no-snapshot -gpu swangle_indirect -dns-server 8.8.8.8,1.1.1.1 > "$SAI/emulador.txt" 2>&1 &
  EMU=$!; espera 300 ligou_ou_morreu; ligou || { tail -20 "$SAI/emulador.txt"; falhou "o Android não ligou"; }
  [ -n "${COM_REDE:-}" ] || adb shell 'svc wifi disable; svc data disable'      # sem internet: só o servidor daqui, pelo cabo
  NAVEGADOR=$(adb shell dumpsys webviewupdate | sed -nE 's/.*Current WebView package.*, ([0-9]+)\..*/\1/p' | head -1); NAVEGADOR=${NAVEGADOR:-0}
  echo "Android $API: o navegador dele é o $NAVEGADOR"
  [ "$API" != 33 ] || adb shell 'wm size 720x1280; wm density 320'
  adb reverse tcp:8899 tcp:8899 > /dev/null; adb forward tcp:7300 tcp:7300 > /dev/null
}
