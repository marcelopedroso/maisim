"""Qual processo é o Gecko, num sistema sem o ss (simu/servidor.py, pid_do_gecko; 02/01/2027, no app do Android): sem saber, o
simulador não notava que o Gecko tinha caído e voltado, e a tela seguia com o circuito de antes sobre um Gecko com outro. Sem o
ss, vale o que o lançador subiu (lancador.json), só se ainda é ele. Confere: sem o ss e com o registro, acha o processo e a idade
dele; outro Gecko, outra identidade; o registro com o pid de outro programa, de outra porta, de quem já saiu, ou sem registro: não
sabe (None), como antes. Sem Gecko e sem servidor no ar."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":
    print("OK    (no Windows o pid vem do netstat: nada a conferir aqui)"); sys.exit(0)
P = Path(__file__).resolve().parent.parent               # simu/
T = Path(tempfile.mkdtemp(prefix="gecko_sem_ss_"))
falhas, abertos = 0, []


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def falso(*args):
    """Um processo com a linha de comando que se quer (o "java" aqui é o Python)."""
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", *args]); abertos.append(p)
    return p


def registra(pid):
    (T / "cache" / "lancador.json").write_text(json.dumps({"processos": {"gecko": pid}}))
    srv.gecko["sem_ss"] = False
    return srv.processo_gecko()


try:
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"))
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)
    (T / "cache").mkdir(parents=True, exist_ok=True); (T / "vazia").mkdir()
    os.environ["PATH"] = str(T / "vazia")                # sem o ss
    porta = os.environ["MAISIM_PORTA_GECKO"]
    a = falso("-jar", "gecko-lote.jar", "partida.ipes", "-p", porta); time.sleep(1.2)
    r = registra(a.pid)
    ok(r is not None and r[0].split()[1] == str(a.pid) and 1 <= r[1] < 30, f"sem o ss: o Gecko do lancador.json, com a idade dele ({r})")
    b = falso("-jar", "gecko-lote.jar", "partida.ipes", "-p", porta); time.sleep(0.2); rb = registra(b.pid)
    ok(rb is not None and rb[0] != r[0], "o Gecko religado pelo lançador: outra identidade")
    ok(registra(falso("-m", "outra", "coisa").pid) is None, "o pid do registro é de outro programa: não sabe")
    ok(registra(falso("-jar", "gecko-lote.jar", "partida.ipes", "-p", "1").pid) is None, "um Gecko de outra porta: não sabe")
    a.kill(); a.wait(); ok(registra(a.pid) is None, "o processo já saiu: não sabe")
    (T / "cache" / "lancador.json").unlink(); ok(srv.processo_gecko() is None, "sem o registro: não sabe, como antes")
finally:
    for p in abertos:
        p.kill()
    shutil.rmtree(T, ignore_errors=True)
print(f"\ngecko_sem_ss_offline: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
