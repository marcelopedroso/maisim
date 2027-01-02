"""O lançador espera o que derrubou sair de fato (Marcelo, 10/12: o Atualizar da 0.7.7-rc4 parou o MaiSim e subiu de novo
logo em seguida; o simu velho ainda estava na porta e foi adotado, a página nova deu "Address already in use" e o Xvfb novo
"Server is already active" — a janela abriu com erro e o Gecko não subiu). app/lancador.py espera_sair e para():
- um processo que demora ~2 s para sair depois do SIGTERM: espera_sair só volta depois que ele saiu;
- um que ignora o SIGTERM: depois do prazo, SIGKILL, e ele sai;
- para() (o --parar do Atualizar) só volta com o simu derrubado fora do ar (sem a espera, voltava com ele vivo);
- nada para esperar: volta na hora;
- outro lançador que sobe no meio de um --parar --forcar espera ele terminar, e o registro dele não é apagado;
- um lançador por vez: o ícone clicado duas vezes (sem nada no ar, ou no meio de um --parar, comum ou --forcar) sobe um só;
- --parar --forcar com o lançador no ar (22/12): ele sai antes dos filhos; vivo, a vigia dele via o Gecko derrubado como caído
  e subia outro, que ficava solto, com a versão antiga, e o MaiSim seguinte o adotava;
- o registro (lancador.json) gravado de uma vez (24/12): escrito no lugar, ficava vazio por um instante, e um --parar que o lesse
  ali dizia "nenhum lançador no ar" e não parava nada (e este teste, lendo-o enquanto o lançador subia, caía com JSONDecodeError);
- e se a troca não der nem com as novas tentativas (no Windows, o arquivo preso por mais de 2 s): gravado no lugar, com o conteúdo
  novo (antes, ficava o registro velho, ou nenhum se a troca o tinha apagado, até a próxima gravação), sem sobrar o .tmp."""
import json, os, shutil, signal, socket, subprocess, sys, tempfile, threading, time, types
from pathlib import Path

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "app"))
import lancador  # noqa: E402

falhas = 0
def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def filho(ao_terminar, marca=""):
    """Um processo numa sessão própria (como o lançador sobe os dele) que, no SIGTERM, faz `ao_terminar`."""
    cod = ("import signal, sys, time\n"
           f"signal.signal(signal.SIGTERM, {ao_terminar})\n"
           "print('pronto', flush=True)\n"
           "time.sleep(120)\n")
    p = subprocess.Popen([sys.executable, "-c", cod, marca], stdout=subprocess.PIPE, text=True, start_new_session=True)   # marca: o que diz que é do MaiSim
    p.stdout.readline()                                  # o tratador do SIGTERM já está no lugar
    return p


def recolhe(*ps):
    """Recolhe cada um assim que sair, como o sistema faz com os de um lançador que já saiu (um zumbi pareceria vivo)."""
    for p in ps:
        threading.Thread(target=p.wait, daemon=True).start()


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
est, gecko = sys.argv[1:3]
def sobe():
    p = subprocess.Popen([sys.executable, "-c", gecko, "-Dmaisim.dialogos=x"], stdout=subprocess.PIPE, start_new_session=True)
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
def recolhe(*ps):
    """Recolhe cada um assim que ele sai (como o init faz com os de um lançador morto): um zumbi pareceria vivo a quem espera."""
    for p in ps:
        threading.Thread(target=p.wait, daemon=True).start()
def anda(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False
with tempfile.TemporaryDirectory() as base:
    est = Path(base) / "lancador.json"
    v = subprocess.Popen([sys.executable, "-c", VIGIA, str(est), GECKO, "app/lancador.py"], stdout=subprocess.PIPE, text=True, start_new_session=True); v.stdout.readline()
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
    est = Path(base) / "lancador.json"; filhos = {n: filho(DEMORA, lancador.MARCAS[n]) for n in ("pagina", "scope", "simu")}
    v = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "app/lancador.py"], start_new_session=True)
    est.write_text(json.dumps({"lancador": v.pid, "parando": True, "processos": {n: p.pid for n, p in filhos.items()}})); recolhe(*filhos.values())
    o = subprocess.Popen([sys.executable, "-c", OUTRO, str(est), str(v.pid)], stdout=subprocess.PIPE, text=True, start_new_session=True); o.stdout.readline()
    recolhe(v, *filhos.values())
    r = subprocess.run([sys.executable, str(R / "app" / "lancador.py"), "--parar", "--forcar"], env={**os.environ, "MAISIM_CACHE": base}, capture_output=True, text=True, timeout=60)
    soltos = [n for n, p in filhos.items() if anda(p.pid)]
    ok(r.returncode == 0 and not anda(v.pid) and not soltos, f"--parar --forcar com outro lançador esperando a vez: nada do primeiro fica no ar (soltos: {soltos or 'nenhum'})")
    dono = json.loads(est.read_text())["lancador"]
    ok(dono == o.pid, f"e o registro do outro continua dele: o --parar seguinte o acha ({'dele' if dono == o.pid else dono})")
    for p in (v, o, *filhos.values()):
        if p.poll() is None:
            p.kill()
        p.wait()

# e com o lançador de verdade esperando: ele via as portas ainda ocupadas pelo que o --parar --forcar ia derrubar, dava a página,
# o scope e o simulador por prontos ("já estava no ar") e ficava sem os três. As três são de mentira (só atendem na porta)
ATENDE = """
import http.server, os, signal, sys, threading, time
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        b = b'{"ultimo": %d, "fechou": 0, "abas": 1}' % time.time(); s.send_response(200); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(s, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--porta") + 1])), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
signal.signal(signal.SIGTERM, lambda *a: (time.sleep(2 if "simu" in sys.argv[0] else 0), os._exit(0)))
print("pronto", flush=True)
while True:
    time.sleep(1)
"""
def porta_livre():
    """O começo de um intervalo de portas livres (o lançador soma até 9 à MAISIM_PORTA)."""
    for p in range(21300, 29000, 20):
        try:
            for k in range(10):
                with socket.socket() as s_:
                    s_.bind(("127.0.0.1", p + k))
            return p
        except OSError:
            continue
    raise SystemExit("sem portas livres")
with tempfile.TemporaryDirectory() as base:
    raiz, cache, P = Path(base) / "maisim", Path(base) / "cache", porta_livre(); est = cache / "lancador.json"
    cache.mkdir(); (raiz / "app").mkdir(parents=True); shutil.copy(R / "app" / "lancador.py", raiz / "app"); shutil.copytree(R / "config", raiz / "config")
    (raiz / "simu").mkdir(); shutil.copy(R / "simu" / "processos.py", raiz / "simu"); shutil.copy(R / "simu" / "arquivos.py", raiz / "simu")
    env = {k: x for k, x in os.environ.items() if not k.startswith("MAISIM_")}
    env.update(MAISIM_PORTA=str(P), MAISIM_CACHE=str(cache), MAISIM_DADOS=str(Path(base) / "dados"), MAISIM_NAVEGADOR="nenhum", PYTHONDONTWRITEBYTECODE="1")
    sys.path.insert(0, str(R / "config")); antes = dict(os.environ); os.environ.clear(); os.environ.update(env)
    import ler_config  # noqa: E402
    ler_config.aplica(); PORTAS = {n: int(os.environ[f"MAISIM_PORTA_{n.upper()}"]) for n in ("pagina", "scope", "simu")}
    os.environ.clear(); os.environ.update(antes)
    filhos = {}
    for n, arq in (("pagina", "app/pagina.py"), ("scope", "scope/servidor.py"), ("simu", "simu/servidor.py")):
        (raiz / arq).parent.mkdir(exist_ok=True); (raiz / arq).write_text(ATENDE)
        filhos[n] = subprocess.Popen([sys.executable, str(raiz / arq), "--porta", str(PORTAS[n])], stdout=subprocess.PIPE, text=True, start_new_session=True); filhos[n].stdout.readline()
    v = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "app/lancador.py"], start_new_session=True)   # o travado
    est.write_text(json.dumps({"lancador": v.pid, "parando": True, "processos": {n: p.pid for n, p in filhos.items()}}))
    L = [sys.executable, str(raiz / "app" / "lancador.py")]; saida = Path(base) / "b.txt"
    b = subprocess.Popen(L + ["--abrir", "--sem-gecko"], env=env, stdout=open(saida, "w"), stderr=subprocess.STDOUT, start_new_session=True)
    recolhe(v, b, *filhos.values())
    fim = time.monotonic() + 15
    while not saida.read_text().strip() and time.monotonic() < fim:              # "o MaiSim anterior está desligando; espero…"
        time.sleep(0.1)
    r = subprocess.run(L + ["--parar", "--forcar"], env=env, capture_output=True, text=True, timeout=60)
    fim = time.monotonic() + 25; linhas = lambda: saida.read_text().splitlines()
    while f":{P}/" not in saida.read_text() and b.poll() is None and time.monotonic() < fim:     # "no ar em http://localhost:…"
        time.sleep(0.2)
    time.sleep(0.5)
    def atende(p):
        try:
            socket.create_connection(("127.0.0.1", p), timeout=1).close(); return True
        except OSError:
            return False
    ar = {n: atende(p) for n, p in PORTAS.items()}; j = json.loads(est.read_text())
    ok(r.returncode == 0 and all(ar.values()) and b.poll() is None and not any(anda(p.pid) for p in filhos.values()),
       f"o lançador de verdade que esperava sobe a página, o scope e o simulador dele ({ar}; {len(linhas())} linhas)")
    velho = cache / "lancador.forcando"; velho.write_text(str(os.getpid())); agora_ = lancador.forcando(est); os.utime(velho, (time.time() - 300,) * 2)
    ok(agora_ and not lancador.forcando(est), "o aviso de um --parar --forcar vale enquanto ele roda, e não o de um que caiu no meio há tempo"); velho.unlink()
    ok(j["lancador"] == b.pid and sorted(j["processos"]) == ["pagina", "scope", "simu"] and not (cache / "lancador.forcando").exists(), f"o registro é o dele, com os três ({sorted(j['processos'])})")
    r = subprocess.run(L + ["--parar"], env=env, capture_output=True, text=True, timeout=90)
    ok(b.poll() is not None and not any(atende(p) for p in PORTAS.values()), "e o --parar comum o para")

    # um por vez: dois cliques no ícone subiam dois lançadores, e o --parar só achava um
    abertos = []
    def abre_mais():
        f_ = Path(base) / f"c{len(abertos)}.txt"; p_ = subprocess.Popen(L + ["--abrir", "--sem-gecko"], env=env, stdout=open(f_, "w"), stderr=subprocess.STDOUT, start_new_session=True)
        recolhe(p_); abertos.append(p_); p_.saida = f_; return p_
    def ate(cond, s_=30):
        fim_ = time.monotonic() + s_
        while not cond() and time.monotonic() < fim_:
            time.sleep(0.05)
        return cond()
    def um_so(dois, nome):
        """Dos dois cliques, um fica e o outro só abre a janela e sai; a página, o scope e o simulador são dele, e o --parar para tudo."""
        ate(lambda: sum(p_.poll() is None for p_ in dois) < 2 and all(atende(x) for x in PORTAS.values())); time.sleep(1.2)
        ficou = [p_ for p_ in dois if p_.poll() is None]; j_ = json.loads(est.read_text()); ar_ = all(atende(x) for x in PORTAS.values())
        r_ = subprocess.run(L + ["--parar"], env=env, capture_output=True, text=True, timeout=90); time.sleep(0.3)
        resto = [p_.pid for p_ in dois if p_.poll() is None] + [n_ for n_, x in PORTAS.items() if atende(x)]
        ok(len(ficou) == 1 and [p_.poll() for p_ in dois].count(0) == 2 and ar_ and j_["lancador"] == ficou[0].pid and sorted(j_["processos"]) == ["pagina", "scope", "simu"] and r_.returncode == 0 and not resto,
           f"{nome}: fica um lançador, com os três dele, e o --parar para tudo (ficaram {len(ficou)}, sobrou {resto or 'nada'})")
        return j_
    um_so([abre_mais(), abre_mais()], "dois cliques sem nada no ar")
    a_ = abre_mais(); ate(lambda: f":{P}/" in a_.saida.read_text() and "simu" in json.loads(est.read_text())["processos"]); time.sleep(1.2)
    p_ = subprocess.Popen(L + ["--parar"], env=env, stdout=subprocess.DEVNULL, start_new_session=True); recolhe(p_)
    ok(ate(lambda: not atende(PORTAS["pagina"])) and atende(PORTAS["simu"]), "(o MaiSim desligando: a página já saiu, e o simulador ainda não)")
    um_so([abre_mais(), abre_mais()], "dois cliques nesse momento")
    a_ = abre_mais(); ate(lambda: f":{P}/" in a_.saida.read_text() and "simu" in json.loads(est.read_text())["processos"]); time.sleep(0.5)
    p_ = subprocess.Popen(L + ["--parar", "--forcar"], env=env, stdout=subprocess.DEVNULL, start_new_session=True); recolhe(p_)
    ate((cache / "lancador.forcando").exists)
    um_so([abre_mais(), abre_mais()], "dois cliques durante um --parar --forcar")
    ok(p_.poll() == 0, "e o --parar --forcar terminou bem")

    # o registro de um que já desligou, com o número do processo hoje em outro programa: não espera por ele (eram até 90 s)
    alheio = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True); recolhe(alheio)
    est.write_text(json.dumps({"lancador": alheio.pid, "parando": True, "processos": {}})); t0 = time.monotonic(); a_ = abre_mais()
    subiu = ate(lambda: f":{P}/" in a_.saida.read_text(), 20); t1 = time.monotonic() - t0
    r = subprocess.run(L + ["--parar"], env=env, capture_output=True, text=True, timeout=90)
    ok(subiu and r.returncode == 0 and anda(alheio.pid), f"um pid que hoje é de outro programa não segura a partida ({t1:.1f} s), e ele continua no ar"); os.killpg(alheio.pid, signal.SIGKILL)

    # o lançador que sai sozinho no instante em que o --parar --forcar ia derrubá-lo: os filhos saem do mesmo jeito
    f_ = filho(DEMORA, "simu/servidor.py"); v2 = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "app/lancador.py"], start_new_session=True); recolhe(v2, f_)
    est.write_text(json.dumps({"lancador": v2.pid, "processos": {"simu": f_.pid}}))
    SAI = f"""
import os, sys, time
sys.path.insert(0, {str(raiz / 'app')!r}); import lancador
antes = lancador.vivo
def vivo(pid):
    r = antes(pid)
    while pid == {v2.pid} and os.path.exists({str(cache / 'lancador.forcando')!r}) and antes(pid):   # já com o aviso escrito
        os.kill(pid, 9); time.sleep(0.05)
    return r
lancador.vivo = vivo; sys.argv = ["lancador.py", "--parar", "--forcar"]; sys.exit(lancador.main())
"""
    r = subprocess.run([sys.executable, "-c", SAI], env=env, capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0 and not anda(f_.pid), f"o lançador que sai sozinho nesse instante não interrompe o --parar --forcar (saída {r.returncode} {r.stderr[-90:]})")
    for x in (*(p_.pid for p_ in abertos), f_.pid, v2.pid):
        if anda(x):
            os.killpg(x, signal.SIGKILL)
    for p in (v, b, *filhos.values(), *(type("P", (), {"pid": x}) for x in j["processos"].values())):
        if anda(p.pid):
            os.killpg(p.pid, signal.SIGKILL)

# um lancador.json de antes de o computador reiniciar: os números de processo dele hoje são de outros programas, que ficam. O que
# ainda é do MaiSim sai. Com e sem --forcar (sem, o lançador "vivo" que não era ele fazia esperar 60 s e desistir)
for args in (["--parar", "--forcar"], ["--parar"]):
    with tempfile.TemporaryDirectory() as base:
        est = Path(base) / "lancador.json"; alheios = {n: filho(DEMORA) for n in ("lancador", "pagina", "gecko", "motor")}; simu = filho(DEMORA, r"C:\MaiSim\maisim\simu\servidor.py")
        est.write_text(json.dumps({"lancador": alheios["lancador"].pid, "processos": {**{n: p.pid for n, p in alheios.items() if n != "lancador"}, "simu": simu.pid}})); recolhe(simu, *alheios.values())
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, str(R / "app" / "lancador.py"), *args], env={**os.environ, "MAISIM_CACHE": base, "MAISIM_PORTA_SIMU": str(livre)}, capture_output=True, text=True, timeout=90)
        t = time.monotonic() - t0; sumiram = [n for n, p in alheios.items() if not anda(p.pid)]
        ok(r.returncode == 0 and not sumiram and not anda(simu.pid) and t < 30, f"{' '.join(args)} com números de processo que hoje são de outros programas: eles ficam, e o simu, que ainda é do MaiSim, sai ({t:.1f} s; derrubados: {sumiram or 'nenhum'})")
        for p in (simu, *alheios.values()):
            if p.poll() is None:
                p.kill()
            p.wait()

# o registro gravado de uma vez: lido sem parar enquanto o lançador o regrava, nunca vem vazio nem pela metade
with tempfile.TemporaryDirectory() as base:
    est = Path(base) / "lancador.json"
    lc_ = types.SimpleNamespace(estado=est, abrir=True, sem_gecko=True, parando=False, pronto=False, subiu={"simu": types.SimpleNamespace(pid=os.getpid())})
    lancador.Lancador.grava(lc_)
    fim_, gravou, lidas, ruins = threading.Event(), [0], 0, []
    def regrava():
        while not fim_.is_set():
            lc_.pronto = not lc_.pronto; lancador.Lancador.grava(lc_); gravou[0] += 1
    th = threading.Thread(target=regrava, daemon=True); th.start()
    ate_ = time.monotonic() + 2
    while time.monotonic() < ate_:
        try:
            j_ = json.loads(est.read_text()); lidas += 1
            if j_.get("processos") != {"simu": os.getpid()}:
                ruins.append("sem os processos")
        except (OSError, ValueError) as e:
            ruins.append(type(e).__name__)
    fim_.set(); th.join(5)
    sobras = sorted(x.name for x in Path(base).iterdir() if x.name != "lancador.json")
    ok(gravou[0] > 20 and lidas > 100 and not ruins and not sobras,
       f"o registro gravado de uma vez: {gravou[0]} gravações, {lidas} leituras inteiras, {len(ruins)} vazias ou pela metade {sorted(set(ruins))[:3]}, sobras {sobras or 'nenhuma'}")

# a troca que não dá nem com as novas tentativas: o registro gravado no lugar, com o conteúdo novo, também se ela o tinha apagado
troca_ = lancador.arquivos.troca
def nunca(tmp, arq):
    raise PermissionError(13, "Access is denied")
with tempfile.TemporaryDirectory() as base:
    est = Path(base) / "lancador.json"
    lc_ = types.SimpleNamespace(estado=est, abrir=True, sem_gecko=True, parando=False, pronto=False, subiu={"simu": types.SimpleNamespace(pid=os.getpid())})
    lancador.Lancador.grava(lc_)                         # o de antes, trocado como sempre
    lancador.arquivos.troca = nunca
    try:
        lc_.pronto = True; lancador.Lancador.grava(lc_)
        j1 = json.loads(est.read_text())
        est.unlink(); lc_.parando = True; lancador.Lancador.grava(lc_)   # a troca falhada já o tinha apagado
        j2 = json.loads(est.read_text()) if est.exists() else None
    finally:
        lancador.arquivos.troca = troca_
    sobras = sorted(x.name for x in Path(base).iterdir() if x.name != "lancador.json")
    ok(j1.get("pronto") is True and j2 is not None and j2.get("parando") is True and not sobras,
       f"a troca sempre falhando: o registro gravado no lugar, com o conteúdo novo (pronto {j1.get('pronto')}; depois de sumir: "
       f"{'parando ' + str(j2.get('parando')) if j2 else 'não existe'}), sobras {sobras or 'nenhuma'}")

# o --parar que chega enquanto o lançador ainda sobe (02/01/2027, no Android): o pedido era apagado no fim da partida, e o MaiSim
# ficava no ar. O de antes da partida não vale; o do meio vale assim que ele estiver no ar
def no_meio(antes, durante):
    """main() com um Lancador de mentira; o pedido escrito antes da partida e/ou no meio dela. Devolve (o de antes ainda estava lá
    quando os servidores subiram, parou em até 3 s)."""
    with tempfile.TemporaryDirectory() as base:
        est, visto = Path(base) / "lancador.json", {"parou": False}
        pedido = est.with_name("lancador.parar")

        class Falso:
            estado, logs, subiu, vigiar, pronto = est, base, {}, False, False
            def __init__(self, *_): pass
            def servidores(self):
                visto["antes"] = pedido.exists()
                if durante:
                    pedido.write_text("parar")
                return True
            def gecko(self): return False
            def para(self, motivo=""): visto["parou"] = True
            def adota(self, _): pass
            def grava(self): pass
            def vigia(self): pass
            def porta(self, _): return 0
        orig = {n: getattr(lancador, n) for n in ("Lancador", "vez_de_subir", "espera_forcado", "do_registro")}
        sinais = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
        dorme, n = time.sleep, [0]
        def sono(s):                                     # sem o pedido, o laço não acaba: sai depois de 3 voltas
            n[0] += 1
            if n[0] > 3:
                raise SystemExit(9)
            dorme(0.01)
        lancador.Lancador, lancador.vez_de_subir, lancador.espera_forcado, lancador.do_registro = Falso, lambda *_: None, lambda *_: None, lambda *_: {}
        lancador.time.sleep = sono
        arg, amb = sys.argv, dict(os.environ)
        sys.argv = ["lancador.py", "--sem-gecko"]; os.environ["MAISIM_CACHE"] = base
        try:
            if antes:
                pedido.write_text("parar")
            lancador.main()
        except SystemExit:
            pass
        finally:
            sys.argv = arg; os.environ.clear(); os.environ.update(amb); lancador.time.sleep = dorme
            for k, v in orig.items():
                setattr(lancador, k, v)
            for s, v in sinais.items():
                signal.signal(s, v)
        return visto.get("antes"), visto["parou"]


velho, parou = no_meio(True, False)
ok(velho is False and not parou, f"um pedido de parar de antes da partida não vale (ainda lá: {velho}; parou: {parou})")
_, parou = no_meio(False, True)
ok(parou, "um pedido de parar no meio da partida vale assim que ele sobe (antes, se perdia)")

# a partida paciente (02/01/2027, num celular simples): o prazo × MAISIM_PACIENCIA, e sem esperar por um processo que já saiu
class Um:
    subiu = {}
    subindo = lancador.Lancador.subindo
os.environ["MAISIM_PACIENCIA"] = "4"
um = Um(); um.subiu = {"gecko": subprocess.Popen([sys.executable, "-c", "pass"])}; um.subiu["gecko"].wait()
t0 = time.monotonic(); r = um.subindo(lambda: False, ("gecko",), 5); d = time.monotonic() - t0
ok(r is False and d < 2, f"um processo que saiu ao subir: não espera o prazo inteiro ({d:.1f} s)")
um.subiu = {"gecko": subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])}
t0 = time.monotonic(); r = um.subindo(lambda: time.monotonic() - t0 > 2, ("gecko",), 1); d = time.monotonic() - t0
ok(r is True and 2 <= d < 4, f"com MAISIM_PACIENCIA=4, o que leva 2 s com o prazo de 1 s sobe ({d:.1f} s)")
os.environ.pop("MAISIM_PACIENCIA")
t0 = time.monotonic(); r = um.subindo(lambda: time.monotonic() - t0 > 3, ("gecko",), 1)
ok(r is False, "sem ela, o prazo é o de sempre")
um.subiu["gecko"].kill(); um.subiu["gecko"].wait()

# o simulador que caiu volta sozinho; com MAISIM_RELIGA_SERVIDORES=0 (os testes, que o derrubam de propósito), não
class Vigia:
    SERVIDORES, RELIGA_JANELA, RELIGA_MAX = lancador.Lancador.SERVIDORES, lancador.Lancador.RELIGA_JANELA, lancador.Lancador.RELIGA_MAX
    vigia_servidores, parando = lancador.Lancador.vigia_servidores, False
    def __init__(self):
        self.religadas_servidor, self.subidos = [], []
        morto = subprocess.Popen([sys.executable, "-c", "pass"]); morto.wait(); self.subiu = {"simu": morto}
    def porta(self, _): return 1                         # (ninguém escuta na porta 1)
    def sobe(self, nome, *_): self.subidos.append(nome)
v = Vigia(); v.vigia_servidores()
ok(v.subidos == ["simu"], f"o simulador caiu: o lançador o religa ({v.subidos})")
os.environ["MAISIM_RELIGA_SERVIDORES"] = "0"
v = Vigia(); v.vigia_servidores(); os.environ.pop("MAISIM_RELIGA_SERVIDORES")
ok(v.subidos == [], f"na instância dos testes, não ({v.subidos})")

print(f"\nlancador_espera_sair_offline: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
