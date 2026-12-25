#!/usr/bin/env bash
# (re)sobe só o Gecko e o motor da instância de teste (perfil config/teste.env), com o modelo da partida ($T/modelo.ipes,
# uma cópia do exemplo congelado) — o simulador e a tela virtual ficam. Derruba pelos PIDs das portas do perfil (nunca as do
# MaiSim de uso). O sobe_teste.sh usa este script; o gecko_novo_api.py também (um Gecko novo com o servidor no ar).
AQUI="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$AQUI/../.." && pwd)"
# só o perfil de teste (config/teste.env), nada do ambiente: um MAISIM_* exportado no terminal não vaza para cá
unset $(compgen -v MAISIM_); eval "$(python3 "$R/config/ler_config.py" --shell teste)"; T=$MAISIM_DADOS; mkdir -p "$T/home"
for p in $MAISIM_PORTA_MOTOR $MAISIM_PORTA_GECKO; do
  pid=$(ss -ltnp | grep ":$p " | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -1); [ -n "$pid" ] && kill "$pid"
done
for p in $MAISIM_PORTA_MOTOR $MAISIM_PORTA_GECKO; do
  for _ in $(seq 1 30); do ss -ltn | grep -q ":$p " || break; sleep 0.3; done
  ss -ltn | grep -q ":$p " && { echo "porta $p ocupada"; exit 1; }
done
# o registro de antes deste reinício não some: vai para o fim de <nome>.antes.log (o CI guarda os *.log; uma falha no
# meio da bateria precisa do que o servidor e o Gecko disseram naquela hora)
for f in gecko.log motor.log; do [ -s "$T/$f" ] && { echo "=== $f até $(date '+%F %T') ==="; cat "$T/$f"; } >> "$T/${f%.log}.antes.log"; done
# e o arquivo fica vazio já aqui: quem o limpava era o programa novo, em segundo plano, e a espera abaixo às vezes via o
# "pronto" do de antes, saía na hora e dizia que o novo não subiu
: > "$T/gecko.log"; : > "$T/motor.log"
JAR=${MAISIM_GECKO_JAR:-$R/gecko/build/gecko-lote.jar}; [ -f "$JAR" ] || bash "$R/gecko/construir.sh"   # o Gecko: o original + o patch
cp "$R/exemplos/exemplo_controle_pwm.ipes" "$T/modelo.ipes"; mkdir -p "$MAISIM_CACHE/gecko"
# exec: o Gecko no lugar do subshell (um subshell esperando por ele segurava a saída de quem chamou, e o "| tail" não acabava);
# setsid: noutro grupo de processos (o timeout do ci.sh derruba o grupo do teste, e o Gecko junto)
# $MAISIM_JAVA_GECKO / $MAISIM_JAVA_MOTOR: as opções de memória (config/padrao.env), sem aspas de propósito (uma por palavra)
# shellcheck disable=SC2086
(cd "$T" && DISPLAY=$MAISIM_TELA_X exec setsid nohup java $MAISIM_JAVA_GECKO -Duser.home="$T/home" -Dpolyglot.js.nashorn-compat=true -Dmaisim.dialogos="$MAISIM_CACHE/gecko/dialogos.txt" -jar "$JAR" "$T/modelo.ipes" -p "$MAISIM_PORTA_GECKO" > "$T/gecko.log" 2>&1 < /dev/null) &
for _ in $(seq 1 60); do grep -q "GeckoCIRCUITS is ready" "$T/gecko.log" 2>/dev/null && break; sleep 1; done
grep -q "GeckoCIRCUITS is ready" "$T/gecko.log" || { echo "o Gecko de teste não ficou pronto (veja $T/gecko.log)"; exit 1; }
M="$R/simu/motor"                                  # o motor do editor: compila se o .java for mais novo
if [ ! -f "$M/bin/maisim/MaiSimMotor.class" ] || [ "$M/src/maisim/MaiSimMotor.java" -nt "$M/bin/maisim/MaiSimMotor.class" ]; then
  javac -nowarn -encoding UTF-8 -cp "$JAR" -d "$M/bin" "$M/src/maisim/MaiSimMotor.java"
fi
setsid nohup java $MAISIM_JAVA_MOTOR -cp "$JAR:$M/bin" maisim.MaiSimMotor --gecko-port "$MAISIM_PORTA_GECKO" --porta "$MAISIM_PORTA_MOTOR" > "$T/motor.log" 2>&1 < /dev/null &
for _ in $(seq 1 15); do grep -q "ouvindo" "$T/motor.log" 2>/dev/null && break; sleep 1; done
grep -q "ouvindo" "$T/motor.log" || { echo "o motor de teste não subiu (veja $T/motor.log)"; exit 1; }
