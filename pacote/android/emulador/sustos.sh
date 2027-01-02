#!/usr/bin/env bash
# Os sustos do app do MaiSim num Android emulado (como o prova.sh): o Android mata o app no meio de montar a base, no meio do
# download e no meio de instalar; o pacote chega estragado; o celular não tem espaço. Em cada um, abrir de novo (ou tocar em
# Tentar de novo) resolve, sem baixar o que já veio; e os circuitos de quem usa ficam onde estavam.
# uso: pacote/android/emulador/sustos.sh <versão da API> <app-debug.apk, x86_64> <MaiSim-….tar.gz, x86_64> <pasta das fotos e dos registros>
set -uo pipefail
R="$(cd "$(dirname "$0")/../../.." && pwd)"; API=$1; APK=$2; PAC=$3; SAI=$4
. "$R/pacote/android/emulador/_android.sh"
TAM=$(stat -c %s "$PAC"); BASE=files/ubuntu; PEDACO="files/$(basename "$PAC").parte"
tem() { [ "$(dentro "[ -e $1 ] && echo sim")" = sim ]; }
tamanho() { dentro "stat -c %s $1 2> /dev/null" | tr -d '\r'; }
caiu() { ! no_ar; }
liga_android; servidor devagar
adb install -r -g "$APK" > /dev/null || falhou "o APK não instalou"

abre_app; espera 60 tem $BASE/usr/bin || falhou "a base não começou a ser montada"
mata_app; tem $BASE/.maisim-ok && echo "(a base já estava pronta quando o app morreu)"
abre_app; espera 120 tem $BASE/.maisim-ok || falhou "morto ao montar a base: não montou de novo"
echo "OK    morto no meio de montar a base: abrir de novo monta"

espera 120 tem "$PEDACO" || falhou "o download não começou"
mais_de() { [ "$(tamanho "$PEDACO" || echo 0)" -gt "$1" ] 2> /dev/null; }
espera 120 mais_de $((TAM / 4)) || falhou "o download não andou"
mata_app; veio=$(tamanho "$PEDACO"); abre_app
espera 60 grep -qE " (ini|caiu|desistiu|inteiro|parcial) $veio " "$SAI/servidor.txt" || falhou "morto no download em $veio: não continuou dali"
echo "OK    morto no meio do download: continuou do byte $veio de $TAM"

espera 300 tem $BASE/root/.maisim-app.novo || falhou "a instalação não começou"
inteiros=$(grep -c " inteiro " "$SAI/servidor.txt")
mata_app; tem $BASE/root/maisim-app/AppRun && echo "(já estava instalado quando o app morreu)"
abre_app; espera 600 no_ar || falhou "morto ao instalar: não ligou depois"
[ "$(grep -c " inteiro " "$SAI/servidor.txt")" = "$inteiros" ] || falhou "morto ao instalar: baixou tudo de novo"
dentro 'ls files' | grep -qE "tar.gz|[.]parte" && falhou "o arquivo baixado ficou ocupando espaço depois de instalado"
echo "OK    morto no meio de instalar: abrir de novo liga o MaiSim, sem baixar outra vez"

# o Android fecha o MaiSim com o app em segundo plano (memória, bateria): ele volta sozinho, sem ninguém tocar em nada
# (com o root do Android emulado: o run-as não pode mandar um SIGKILL. O [.] é para o pkill não achar a si mesmo)
sistema() { adb shell "su 0 sh -c '$1'" < /dev/null; }
funciona() { MAISIM_FUMACA_S=6 python3 "$R/pacote/fumaca_api.py" 7300 "$R" > "$SAI/fumaca.txt" 2>&1; }
adb shell input keyevent HOME; sistema 'pkill -9 -f libproot[.]so'
espera 30 caiu || falhou "matar o MaiSim não o tirou do ar"
# e de novo, antes de ele terminar de ligar (um celular com pouca memória)
sleep 5; no_ar && falhou "voltou antes do esperado: o segundo fechamento não testa nada"; sistema 'pkill -9 -f libproot[.]so'
espera 180 no_ar || falhou "fechado pelo Android: não voltou sozinho"
funciona || { tail -5 "$SAI/fumaca.txt"; falhou "fechado pelo Android: voltou, mas não roda"; }
echo "OK    fechado pelo Android em segundo plano, no ar e de novo enquanto ligava: voltou sozinho, e os exemplos rodam"
# só o motor fechado (o Java, o processo que mais ocupa memória): volta sozinho, com o circuito que estava aberto
pecas() { curl -s -m 90 http://127.0.0.1:7300/maisim/simu/editor/estado | python3 -c 'import json, sys
e = json.load(sys.stdin); print(e.get("aberto") or e.get("arquivo") or "", *sorted(x["nome"] for x in e["folhas"]["0"]["elementos"]))' 2> /dev/null; }
curl -s -m 90 -o /dev/null -H 'Content-Type: application/json' -H 'X-MaiSim: 1' -d '{"arq": "exemplos/exemplo_buck.ipes", "modo": "descartar"}' http://127.0.0.1:7300/maisim/simu/editor/abrir
antes=$(pecas); [ -n "$antes" ] || falhou "não leu o circuito aberto"
motor() { sistema 'pgrep -f Dmaisim[.]dialogos' | tr -d '\r' | sort | tail -1; }; velho_motor=$(motor)
sistema 'pkill -9 -f Dmaisim[.]dialogos'
outro_motor() { local m; m=$(motor); [ -n "$m" ] && [ "$m" != "$velho_motor" ] && [ "$(pecas)" = "$antes" ]; }
espera 180 outro_motor || falhou "só o motor fechado: antes [$antes], depois [$(pecas)]"
funciona || { tail -5 "$SAI/fumaca.txt"; falhou "só o motor fechado: voltou, mas não roda"; }
echo "OK    só o motor fechado: voltou com o mesmo circuito aberto, e os exemplos rodam"
# e só o simulador
sistema 'pkill -9 -f simu/servidor[.]py'; espera 20 caiu || falhou "matar o simulador não o tirou do ar"
espera 90 no_ar || falhou "só o simulador fechado: não voltou"
funciona || { tail -5 "$SAI/fumaca.txt"; falhou "só o simulador fechado: voltou, mas não roda"; }
echo "OK    só o simulador fechado: voltou, e os exemplos rodam"
# e só o processo do navegador de dentro do app (é dos primeiros que o Android fecha, sem memória): a tela se refaz sozinha
pid=$(sistema 'pidof app.maisim' | tr -d '\r'); sistema 'pkill -9 -f sandboxed[_]process'
adb forward tcp:9333 "localabstract:webview_devtools_remote_$pid" > /dev/null
tela_de_volta() { [ "$(curl -s -m 3 http://127.0.0.1:9333/json/list | grep -c '"url": *"http://127.0.0.1:7300/movel.html"')" = 1 ]; }
sleep 4; espera 60 tela_de_volta || falhou "só o navegador do app fechado: a tela não voltou"
[ "$(sistema 'pidof app.maisim' | tr -d '\r')" = "$pid" ] || falhou "só o navegador do app fechado: o app caiu junto"
echo "OK    só o navegador do app fechado: a tela voltou"
# o Parar da notificação não deixa nada para trás, nem quando vem no meio da partida; e o Religar liga de novo
pede() { sistema "am startservice -n app.maisim/.MaiSimService -a $1" > /dev/null; }
nada_no_ar() { [ -z "$(sistema 'pgrep -f "libproot[.]so|/root/maisim[-]app"')" ]; }
pede religar; espera 45 caiu || falhou "o Religar não desligou"; espera 180 no_ar || falhou "o Religar não ligou de novo"
pede parar; espera 60 nada_no_ar || falhou "o Parar deixou processos no ar: $(sistema 'pgrep -af "libproot[.]so|/root/maisim[-]app"' | cut -c1-200 | head -5)"
abre_app; sleep 4; pede parar; espera 60 nada_no_ar || falhou "o Parar no meio da partida deixou processos no ar"
abre_app; espera 180 no_ar || falhou "depois do Parar, não ligou"
pede parar; sleep 1; abre_app; espera 30 caiu; sleep 4; espera 180 no_ar || falhou "aberto de novo enquanto o Parar desligava: não ligou"
echo "OK    o Religar liga de novo, e o Parar não deixa nada no ar, nem no meio da partida"
# e o app inteiro morto em segundo plano: o Android pode religar o serviço; o app não pode cair ("parou de funcionar")
adb shell input keyevent HOME; sistema 'kill -9 $(pidof app.maisim)'; sleep 25
sem_queda
mata_app; abre_app; espera 180 no_ar || falhou "depois de morto em segundo plano, não ligou"
echo "OK    o app morto em segundo plano: abrir de novo liga"

# um circuito de quem usa, e uma base perdida (o pior caso): o circuito fica
dentro 'echo circuito > files/MaiSim/meu.ipes'; mata_app
dentro "rm -rf $BASE/.maisim-ok $BASE/root/maisim-app $BASE/root/.cache"
# sem espaço: enche o disco até sobrarem uns 400 MB; a tela diz, e com espaço de novo o Tentar de novo resolve
livre=$(adb shell df /data | awk 'END { print int($4 / 1024) }'); ADB_T=400 adb shell "dd if=/dev/zero of=/data/local/tmp/cheio bs=1048576 count=$((livre - 400))" > /dev/null 2>&1
abre_app; sem_aviso; espera 40 tela_diz 'GB (to set up|para montar)' || falhou "sem espaço: a tela não disse"
foto sustos-sem-espaco; adb shell rm /data/local/tmp/cheio
# e, com o espaço de volta, o pacote chega estragado uma vez: o app percebe pelo SHA-256 e avisa; de novo, vem certo
servidor estragado
toca 'text="(Try again|Tentar de novo)"' || falhou "sem o botão Tentar de novo"
espera 200 tela_diz 'arrived damaged|chegou estragado' || falhou "um pacote estragado passou"
foto sustos-estragado; servidor; toca 'text="(Try again|Tentar de novo)"' || falhou "sem o botão Tentar de novo"
espera 600 no_ar || falhou "depois do pacote estragado, não ligou"
[ "$(dentro 'cat files/MaiSim/meu.ipes' | tr -d '\r\n')" = circuito ] || falhou "o circuito de quem usa sumiu"
echo "OK    sem espaço e com o pacote estragado: a tela diz, o Tentar de novo resolve e o circuito continua lá"
sem_queda; echo "Android $API: os sustos ok"
