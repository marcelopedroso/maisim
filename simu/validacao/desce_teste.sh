#!/usr/bin/env bash
# derruba só a instância de teste (pelos PIDs das portas do perfil config/teste.env, com a instância isolada do
# sobe_fila.sh, e do Xvfb dela) e apaga a pasta dela
R="$(cd "$(dirname "$0")/../.." && pwd)"
# só o perfil de teste (config/teste.env), nada do ambiente: um MAISIM_* exportado no terminal não vaza para cá
unset $(compgen -v MAISIM_); eval "$(python3 "$R/config/ler_config.py" --shell teste)"
# a instância isolada (sobe_fila.sh), se ficou no ar: só o pagina.py ou o scope/servidor.py desta raiz, conferidos pela
# pasta de trabalho e pela linha de comando do processo que escuta na porta isolada do perfil; outro programa ali, nunca
RF="$(cd "$R" && pwd -P)"
for p in $MAISIM_PORTA_PAGINA_ISOLADA $MAISIM_PORTA_SCOPE_ISOLADO; do
  pid=$(ss -ltnp | grep ":$p " | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -1); [ -n "$pid" ] || continue
  dir=$(readlink "/proc/$pid/cwd"); cmd=$(tr '\0' ' ' 2>/dev/null < "/proc/$pid/cmdline")
  if [[ ( $dir == "$RF/app" && $cmd == *" pagina.py "* ) || ( $dir == "$RF" && $cmd == *" scope/servidor.py "* ) ]]; then
    kill "$pid"
  else echo "a porta $p não é da instância isolada desta raiz ($cmd em $dir): não derrubo"; fi
done
P="$MAISIM_PORTA_PAGINA $MAISIM_PORTA_SCOPE $MAISIM_PORTA_SIMU $MAISIM_PORTA_MOTOR $MAISIM_PORTA_GECKO"
for p in $P; do pid=$(ss -ltnp | grep ":$p " | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -1); [ -n "$pid" ] && kill $pid; done
sleep 2; pkill -f "^Xvfb $MAISIM_TELA_X " || true; sleep 0.5
for p in $P $MAISIM_PORTA_PAGINA_ISOLADA $MAISIM_PORTA_SCOPE_ISOLADO; do ss -ltn | grep -q ":$p " && echo "$p ainda no ar"; done
# a pasta do perfil em uso, com o bateria/ do ci.sh e a fila/ da instância isolada, só se for uma pasta de teste:
# ~/.cache/maisim_teste ou ~/.cache/maisim_teste_<letras e números> (o pasta_de_teste do _servidor.py); outra, nunca
python3 "$R/simu/validacao/_servidor.py" --apaga-pasta-de-teste "$MAISIM_DADOS"
echo "instância de teste derrubada"
