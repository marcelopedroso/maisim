#!/usr/bin/env bash
# Abre o app do MaiSim num Android de verdade (o emulador do Google, num runner com KVM), como quem acabou de instalar: o APK
# de teste monta a base que traz dentro, baixa o MaiSim de um servidor daqui que cai duas vezes no meio (servidor.py), instala,
# liga e mostra a tela do celular. O Android fica sem internet: o app não pode precisar de mais nada. Depois: a tela usada com
# o dedo (tela.js), o mesmo teste de fumaça dos outros pacotes contra o MaiSim do app, e a segunda abertura, sem servidor nenhum.
# Precisa do node com o playwright (NODE_PATH), para a tela do app (tela.js).
# uso: pacote/android/emulador/prova.sh <versão da API: 29, 35…> <app-debug.apk, x86_64> <MaiSim-….tar.gz, x86_64> <pasta das fotos e dos registros>
set -uo pipefail
R="$(cd "$(dirname "$0")/../../.." && pwd)"; API=$1; APK=$2; PAC=$3; SAI=$4
. "$R/pacote/android/emulador/_android.sh"
liga_android; servidor
adb install -r -g "$APK" > /dev/null || falhou "o APK não instalou"
t0=$SECONDS; abre_app
if velho; then espera 40 tela_diz 'Android System WebView' || falhou "o navegador $NAVEGADOR é velho e o app não avisou"; foto 0-navegador; sem_aviso; fi
sleep 1; foto 1-montando
espera 300 grep -q caiu "$SAI/servidor.txt" || falhou "o download não começou"
sleep 6; foto 2-sem-internet
espera 120 grep -q inteiro "$SAI/servidor.txt" || falhou "o download não terminou"
echo "Android $API: baixou tudo em $((SECONDS - t0)) s"
espera 600 no_ar || falhou "o MaiSim não ligou"
echo "Android $API: a primeira abertura levou $((SECONDS - t0)) s"
# cada pedaço começou onde o de antes parou (o app pode não ter lido os últimos blocos que o servidor mandou): nada do zero
awk -v t="$(stat -c %s "$PAC")" '$2 == "caiu" || $2 == "inteiro" { if (n && ($3 < 0.2 * t || $3 > fim)) ruim = 1; if (n == 2 && $3 < 0.6 * t) ruim = 1; n++; fim = $4 } END { exit ruim || n != 3 }' "$SAI/servidor.txt" \
  || falhou "o download não continuou de onde parou"
sleep 8; foto 3-pronto
if velho; then echo "Android $API: navegador $NAVEGADOR, a tela não foi conferida"; else node "$R/pacote/android/emulador/tela.js" "$SAI" || falhou "a tela do app"; fi
MAISIM_FUMACA_S=6 python3 "$R/pacote/fumaca_api.py" 7300 "$R" > "$SAI/fumaca.txt" 2>&1 || { tail -5 "$SAI/fumaca.txt"; falhou "o teste de fumaça"; }
grep -vE "exemplo_" "$SAI/fumaca.txt"
# a segunda abertura: sem servidor, sem baixar nada
kill $SRV; mata_app; no_ar && falhou "o MaiSim ficou no ar depois de o Android parar o app"
t0=$SECONDS; abre_app
espera 180 no_ar || falhou "a segunda abertura"
echo "Android $API: a segunda abertura levou $((SECONDS - t0)) s"; sleep 6; foto 4-segunda
echo "Android $API: o app ocupa $(dentro 'du -sm files 2> /dev/null' | tail -1 | cut -f1) MB"
sem_queda; registros > /dev/null; echo "Android $API: ok"
