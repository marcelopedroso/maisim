#!/usr/bin/env bash
# (re)sobe só o simulador da instância de teste (perfil config/teste.env) — o Gecko e o motor ficam. As IAs da instância
# de teste NUNCA usam os logins de verdade: pastas descartáveis dentro da pasta de teste (desce_teste.sh apaga) e as IAs
# de mentira (claude_falso.py, cursor_falso.py; login e logout do Claude vão para o CLI de verdade, nessa
# pasta). A página de teste (MAISIM_PORTA_PAGINA do perfil) é a origem aceita nos POST, além da porta do próprio servidor.
AQUI="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$AQUI/../.." && pwd)"
# só o perfil de teste (config/teste.env), nada do ambiente: um MAISIM_* exportado no terminal não vaza para cá
EXTRA="${MAISIM_TESTE_EXTRA:-}"                # só um teste põe (ex.: publicar no Scope, o scope_recarregar_tela; o MaiSim online, o run_online_api): VAR=valor separados por espaço
unset $(compgen -v MAISIM_); eval "$(python3 "$R/config/ler_config.py" --shell teste)"; T=$MAISIM_DADOS
pid=$(ss -ltnp | grep ":$MAISIM_PORTA_SIMU " | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -1); [ -n "$pid" ] && kill "$pid"
for _ in $(seq 1 20); do ss -ltn | grep -q ":$MAISIM_PORTA_SIMU " || break; sleep 0.3; done
rm -f "$T/lingua.txt"                         # a última língua vista: os testes começam do zero (português)
mkdir -p "$MAISIM_CLAUDE_DIR" "$T/circuitos"
cp "$AQUI"/dados/exemplo_controle_*.* "$AQUI"/dados/exemplo_cascata_hb.ipes "$T/circuitos/"   # os exemplos como eram quando os testes foram escritos (congelados; o de células em cascata saiu de exemplos/ em 22/10: usa o SM-HB do MMC)
# o registro de antes deste reinício não some: vai para o fim de <nome>.antes.log (o CI guarda os *.log; uma falha no
# meio da bateria precisa do que o servidor e o Gecko disseram naquela hora)
for f in simu.log; do [ -s "$T/$f" ] && { echo "=== $f até $(date '+%F %T') ==="; cat "$T/$f"; } >> "$T/${f%.log}.antes.log"; done
cd "$R" && (setsid nohup env $EXTRA python3 simu/servidor.py > "$T/simu.log" 2>&1 < /dev/null &)
for _ in $(seq 1 30); do ss -ltn | grep -q ":$MAISIM_PORTA_SIMU " && break; sleep 0.5; done
