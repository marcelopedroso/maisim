"""Os textos de fora nas páginas, sem navegador e sem servidor (grupo OFFLINE do ci.sh): roda o escapes_node.js no node. Ele
pega das páginas as funções que montam o HTML (as tabelas do painel Controle, o menu dos sinais do scope, os painéis do
Figuras) e as roda num DOM de mentira com textos que têm aspas e marcação HTML: nada vira elemento e o valor lido de volta é
o texto como veio. Confere também que toda função de escapar das páginas escapa & < > " e ', e que cada chamada de modal() e
confirma() em controle.js, conta.js e claude*.js passa texto escapado (ou uma chave _html, que escapa os parâmetros).

    python3 escapes_offline.py              confere (OK / FALHA por linha, como os outros testes)"""
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]

try:
    r = subprocess.run(["node", str(AQUI / "escapes_node.js"), str(RAIZ)], capture_output=True, text=True, timeout=120)
except (OSError, subprocess.TimeoutExpired) as e:
    print(f"FALHA o node não rodou ({e})")
    raise SystemExit(1)
print(r.stdout, end="")
if r.returncode != 0 or r.stderr.strip():
    print(f"FALHA o node saiu com {r.returncode}: {r.stderr.strip()[:400]}")
    raise SystemExit(1)
raise SystemExit(0)
