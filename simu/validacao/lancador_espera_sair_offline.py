"""O lançador espera o que derrubou sair de fato (Marcelo, 10/12: o Atualizar da 0.7.7-rc4 parou o MaiSim e subiu de novo
logo em seguida; o simu velho ainda estava na porta e foi adotado, a página nova deu "Address already in use" e o Xvfb novo
"Server is already active" — a janela abriu com erro e o Gecko não subiu). app/lancador.py espera_sair e para():
- um processo que demora ~2 s para sair depois do SIGTERM: espera_sair só volta depois que ele saiu;
- um que ignora o SIGTERM: depois do prazo, SIGKILL, e ele sai;
- para() (o --parar do Atualizar) só volta com o simu derrubado fora do ar (sem a espera, voltava com ele vivo);
- nada para esperar: volta na hora;
- --parar --forcar com o lançador no ar (22/12): ele sai antes dos filhos; vivo, a vigia dele via o Gecko derrubado como caído
  e subia outro, que ficava solto, com a versão antiga, e o MaiSim seguinte o adotava."""
import json, os, signal, socket, subprocess, sys, tempfile, time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "app"))
import lancador  # noqa: E402

falhas = 0
def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def filho(ao_terminar):
    """Um processo numa sessão própria (como o lançador sobe os dele) que, no SIGTERM, faz `ao_terminar`."""
    cod = ("import signal, sys, time\n"
           f"signal.signal(signal.SIGTERM, {ao_terminar})\n"
           "print('pronto', flush=True)\n"
           "time.sleep(120)\n")
    p = subprocess.Popen([sys.executable, "-c", cod], stdout=subprocess.PIPE, text=True, start_new_session=True)
    p.stdout.readline()                                  # o tratador do SIGTERM já está no lugar
    return p


DEMORA = "lambda *a: (time.sleep(2), sys.exit(0))"     # sai, mas 2 s depois do SIGTERM (o simu fechando as conexões)
IGNORA = "signal.SIG_IGN"                              # não sai com SIGTERM

t0 = time.monotonic()
ok(lancador.espera_sair([]) and time.monotonic() - t0 < 0.5, "nada para esperar: volta na hora")

p = filho(DEMORA)
lancador.termina(p.pid)
t0 = time.monotonic()
saiu = lancador.espera_sair([p])
ok(saiu and p.poll() is not None and time.monotonic() - t0 >= 1.5,
   f"demora 2 s para sair: espera_sair volta só depois ({time.monotonic() - t0:.1f} s)")

p = filho(IGNORA)
lancador.termina(p.pid)
t0 = time.monotonic()
saiu = lancador.espera_sair([p], segundos=1)
ok(saiu and p.poll() == -signal.SIGKILL, f"ignora o SIGTERM: depois do prazo, SIGKILL (saída {p.poll()})")
if p.poll() is None:
    os.killpg(p.pid, signal.SIGKILL); p.wait()

# para(): o mesmo caminho do --parar do Atualizar, com o simu numa porta onde ninguém atende (pendente desconhecido)
s = socket.socket(); s.bind(("127.0.0.1", 0)); livre = s.getsockname()[1]; s.close()
with tempfile.TemporaryDirectory() as base:
    lc = lancador.Lancador.__new__(lancador.Lancador)
    lc.cfg = {"MAISIM_PORTA_SIMU": str(livre)}
    lc.estado = Path(base) / "lancador.json"
    lc.abrir, lc.sem_gecko, lc.parando, lc.pronto = True, False, False, True
    simu = filho(DEMORA)
    lc.subiu = {"simu": simu}
    lc.para()
    vivo_depois = simu.poll() is None
    ok(not vivo_depois, "para() só volta com o simu fora do ar (o lançador novo não o adota)")
    if vivo_depois:
        os.killpg(simu.pid, signal.SIGKILL); simu.wait()
    ok(lc.subiu == {} and lc.parando, "para(): nada fica na lista do lançador")

# --parar --forcar, de verdade, com um lançador de mentira que religa o "gecko" assim que ele deixa de responder
GECKO = """
import signal, sys, time
signal.signal(signal.SIGTERM, lambda *a: (time.sleep(2), sys.exit(0)))
print("pronto", flush=True)
time.sleep(60)
"""
VIGIA = """
import json, os, subprocess, sys, time
est, gecko = sys.argv[1:]
def sobe():
    p = subprocess.Popen([sys.executable, "-c", gecko], stdout=subprocess.PIPE, start_new_session=True)
    p.stdout.readline()
    with open(est + ".pids", "a") as f:
        print(p.pid, file=f)
    with open(est, "w") as f:
        json.dump({"lancador": os.getpid(), "processos": {"gecko": p.pid}}, f)
    return p
p = sobe()
print("pronto", flush=True)
while True:
    time.sleep(0.1)
    if p.poll() is not None:
        p = sobe()
"""
def anda(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False
with tempfile.TemporaryDirectory() as base:
    est = Path(base) / "lancador.json"
    v = subprocess.Popen([sys.executable, "-c", VIGIA, str(est), GECKO], stdout=subprocess.PIPE, text=True, start_new_session=True); v.stdout.readline()
    r = subprocess.run([sys.executable, str(R / "app" / "lancador.py"), "--parar", "--forcar"], env={**os.environ, "MAISIM_CACHE": base}, capture_output=True, text=True, timeout=60)
    time.sleep(0.5); pids = [int(x) for x in Path(f"{est}.pids").read_text().split()]; soltos = [x for x in pids if anda(x)]
    ok(r.returncode == 0 and v.poll() == -signal.SIGKILL and not soltos and len(pids) == 1, f"--parar --forcar: o lançador sai primeiro e nada é religado (subiu {len(pids)} vez(es), soltos: {len(soltos)})")
    for x in soltos:
        os.killpg(x, signal.SIGKILL)
    if v.poll() is None:
        v.kill()
    v.wait()

# o mesmo com outro lançador esperando este sair (o ícone clicado de novo com o MaiSim travado): assim que ele sai, o outro
# escreve no lancador.json a lista dele, só com o que adotou; o que era do primeiro não pode ficar solto
OUTRO = """
import json, os, sys, time
est, pid = sys.argv[1], int(sys.argv[2])
print("pronto", flush=True)
while True:
    try:
        if open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] == "Z":
            break
    except OSError:
        break
    time.sleep(0.02)
with open(est, "w") as f:
    json.dump({"lancador": os.getpid(), "processos": {}}, f)
time.sleep(60)
"""
with tempfile.TemporaryDirectory() as base:
    est = Path(base) / "lancador.json"; filhos = {n: filho(DEMORA) for n in ("pagina", "scope", "simu")}
    v = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
    est.write_text(json.dumps({"lancador": v.pid, "parando": True, "processos": {n: p.pid for n, p in filhos.items()}}))
    o = subprocess.Popen([sys.executable, "-c", OUTRO, str(est), str(v.pid)], stdout=subprocess.PIPE, text=True, start_new_session=True); o.stdout.readline()
    r = subprocess.run([sys.executable, str(R / "app" / "lancador.py"), "--parar", "--forcar"], env={**os.environ, "MAISIM_CACHE": base}, capture_output=True, text=True, timeout=60)
    soltos = [n for n, p in filhos.items() if anda(p.pid)]
    ok(r.returncode == 0 and not anda(v.pid) and not soltos, f"--parar --forcar com outro lançador esperando a vez: nada do primeiro fica no ar (soltos: {soltos or 'nenhum'})")
    for p in (v, o, *filhos.values()):
        if p.poll() is None:
            p.kill()
        p.wait()

print(f"\nlancador_espera_sair_offline: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
