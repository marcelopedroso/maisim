"""O Run no MaiSim online (F6 do plano; instância de teste 7201): sobe o simu de teste com MAISIM_ONLINE=1 e o teto de
passos da máquina dividida, com os tempos encurtados (o teto do Run em 0,2 min, "ninguém olhando" em 4 s), confere e o
devolve como era. Confere: o Run começa online (antes era recusado); pausa sozinho no teto, com o motivo; parado no teto,
o tempo simulado não anda; Continuar dá outro teto inteiro; a página que acompanha (?vista=1) conta como alguém olhando, o
gateway (sem ?vista) não; sem ninguém, pausa com o motivo "sem_ninguem"; um Scope aberto (o /eventos) também conta como
alguém olhando; a pausa da pessoa não tem motivo; /online/limites (só o gateway) aceita de 1 a 1440 min e vale para a
pausa seguinte; e o Run usa no máximo ~metade de um núcleo (o simu e o motor somados). No desktop nada disso existe (os
outros testes da bancada rodam sem MAISIM_ONLINE)."""
import json, os, re, subprocess, threading, time, urllib.error, urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ_PROJ = AQUI.parents[1]
falhas = 0


def ok(c, t):
    global falhas
    print(("OK    " if c else "FALHA ") + t, flush=True)
    falhas += 0 if c else 1


def config(chave, padrao):                               # do perfil de teste (config/teste.env)
    try:
        m = re.search(rf"^{chave}=(\S+)", (RAIZ_PROJ / "config/teste.env").read_text(), re.M)
        return m.group(1) if m else padrao
    except OSError:
        return padrao


PS = config("MAISIM_PORTA_SIMU", "7201")
B = f"http://127.0.0.1:{PS}/maisim/simu/"
SC = f"http://127.0.0.1:{config('MAISIM_PORTA_SCOPE', '7202')}/maisim/scope/"
TETO_MIN, NINGUEM_S = 0.2, 4


def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(q, timeout=120).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


def cmd(op, *a):
    r = api("editor/cmd", {"op": op, "args": list(a)})
    if r.get("erro") or "ERRO" in r:
        ok(False, f"{op} {a}: {r}")


def reinicia(extra=""):
    env = dict(os.environ, MAISIM_TESTE_EXTRA=extra)
    subprocess.run(["bash", str(AQUI / "reinicia_servidor_teste.sh")], env=env, check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            urllib.request.urlopen(B + "editor/rodada", timeout=3).read()
            return
        except Exception:
            time.sleep(0.5)


def pid_na_porta(porta):
    out = subprocess.run(["ss", "-ltnp"], capture_output=True, text=True).stdout
    m = re.search(rf":{porta}\s.*?pid=(\d+)", out)
    return int(m.group(1)) if m else None


def cpu_s(pid):
    """Os segundos de CPU (usuário + sistema) do processo e das threads dele."""
    try:
        campos = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(campos[11]) + int(campos[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError, ValueError):
        return None


def espera(cond, s, vista=True):
    """Pergunta pela rodada a cada 0,5 s (como a página, com ?vista=1, ou como o gateway, sem) até cond(r) ou s segundos."""
    fim = time.time() + s
    r = {}
    while time.time() < fim:
        r = api("editor/rodada?vista=1" if vista else "editor/rodada")
        if cond(r):
            return r
        time.sleep(0.5)
    return r


reinicia(f"MAISIM_ONLINE=1 MAISIM_PASSOS_MAX=10000000 MAISIM_RUN_MAX_MIN={TETO_MIN} MAISIM_RUN_SEM_NINGUEM_S={NINGUEM_S} "
         f"MAISIM_PUBLICA_SCOPE={SC.rsplit('/maisim/', 1)[0]}")          # publicando no scope de teste (o item 7)
try:
    api("editor/novo", {"modo": "descartar"})
    for a in (("CONST.1", 10, 10, "CONST"), ("INT.1", 20, 10, "INT")):
        cmd("CREATE", *a)
    for op, a in (("OUTNODE", ("CONST.1", 0, "u")), ("INNODE", ("INT.1", 0, "u")), ("OUTNODE", ("INT.1", 0, "y")),
                  ("SETP", ("CONST.1", "const", 1.0)), ("SETP", ("INT.1", "a1", 1.0))):
        cmd(op, *a)
    PED = {"dt": "1e-05", "tfim": "0.01", "nome": "run_online", "amostras": "100", "bancada": "1"}

    # 1. o Run começa no MaiSim online (antes: "a bancada ainda não está no MaiSim online")
    t0 = time.time()
    j = api("editor/rodar", PED)
    ok(j.get("estado") == "rodando" and j.get("bancada") is True, f"o Run começa no MaiSim online: {j.get('estado')} {j.get('erro', '')}")

    # 2. o freio de CPU: o simu e o motor juntos usam no máximo ~metade de um núcleo
    pids = [pid_na_porta(p) for p in (PS, config("MAISIM_PORTA_GECKO", "7203"), config("MAISIM_PORTA_MOTOR", "7204"))]
    c0 = [cpu_s(p) for p in pids]
    w0 = time.time()
    espera(lambda r: False, 5)
    c1 = [cpu_s(p) for p in pids]
    uso = sum(b - a for a, b in zip(c0, c1) if a is not None and b is not None) / (time.time() - w0)
    ok(None not in c0 and 0.2 < uso < 0.65, f"o Run online usa ~metade de um núcleo, simu + Gecko + motor: {uso:.2f} ({pids})")

    # 3. o teto: com a página olhando, pausa sozinho em TETO_MIN (a pausa não conta)
    r = espera(lambda r: r.get("estado") == "pausada", TETO_MIN * 60 + 8)
    dur = time.time() - t0
    ok(r.get("estado") == "pausada" and r.get("pausa_motivo") == "teto" and abs(r.get("pausa_teto_min", 0) - TETO_MIN) < 1e-9
       and TETO_MIN * 60 - 1 <= dur <= TETO_MIN * 60 + 4,
       f"pausa sozinho no teto, com o motivo: {r.get('estado')} {r.get('pausa_motivo')} {r.get('pausa_teto_min')} em {dur:.1f} s")
    ta = api("editor/rodada?vista=1").get("t"); time.sleep(2); tb = api("editor/rodada?vista=1").get("t")
    ok(ta is not None and ta == tb, f"parado no teto, o tempo simulado não anda ({ta} → {tb})")

    # 4. Continuar: o motivo sai e vem outro teto inteiro (a página segue olhando: não pausa antes dele)
    j = api("editor/continuar", {})
    ok(j.get("estado") in ("rodando", "pausada") and "pausa_motivo" not in j, f"Continuar tira o motivo: {j.get('estado')} {j.get('pausa_motivo')}")
    espera(lambda r: r.get("estado") == "rodando", 5)
    tc = time.time()
    r = espera(lambda r: r.get("estado") == "pausada", TETO_MIN * 60 - 3)
    ok(r.get("estado") == "rodando" and r.get("t", 0) > tb, f"outro teto inteiro: ainda rodando {time.time() - tc:.1f} s depois (t = {r.get('t')})")
    r = espera(lambda r: r.get("estado") == "pausada", 8)
    ok(r.get("pausa_motivo") == "teto" and TETO_MIN * 60 - 1 <= time.time() - tc <= TETO_MIN * 60 + 4,
       f"e pausa no teto de novo: {r.get('pausa_motivo')} em {time.time() - tc:.1f} s")

    # 5. /online/limites (o gateway manda o do plano): de 1 a 1440 min
    ok(api("online/limites", {"run_max_min": 0.5}).get("ERRO") == 400 and api("online/limites", {"run_max_min": "x"}).get("ERRO") == 400
       and api("online/limites", {"run_max_min": 2000}).get("ERRO") == 400, "o teto fora de 1 a 1440 min: recusado (400)")
    ok(api("online/limites", {"run_max_min": 30}).get("run_max_min") == 30, "o teto do plano: 30 min")

    # 6. ninguém olhando: o gateway pergunta (sem ?vista) e não conta; pausa em NINGUEM_S, com o motivo e o teto novo
    api("editor/continuar", {})
    espera(lambda r: r.get("estado") == "rodando", 5)
    tn = time.time()
    r = espera(lambda r: r.get("estado") == "pausada", NINGUEM_S + 6, vista=False)
    ok(r.get("pausa_motivo") == "sem_ninguem" and r.get("pausa_teto_min") == 30 and NINGUEM_S - 1 <= time.time() - tn <= NINGUEM_S + 3,
       f"sem ninguém olhando (só o gateway perguntando): pausa em {time.time() - tn:.1f} s, motivo {r.get('pausa_motivo')}, teto {r.get('pausa_teto_min')}")

    # 7. um Scope aberto conta como alguém olhando (a resposta do /publicar diz quantas páginas estão no /eventos)
    pare = threading.Event()

    def scope_aberto():
        try:
            with urllib.request.urlopen(SC + "eventos", timeout=30) as resp:
                while not pare.is_set():
                    if not resp.readline():
                        break
        except Exception:
            pass
    th = threading.Thread(target=scope_aberto, daemon=True)
    th.start()
    time.sleep(1)
    api("editor/continuar", {})
    espera(lambda r: r.get("estado") == "rodando", 5, vista=False)
    tv = time.time()
    r = espera(lambda r: r.get("estado") == "pausada", NINGUEM_S + 6, vista=False)
    ok(r.get("estado") == "rodando", f"um Scope aberto (sem a página do simu): segue rodando {time.time() - tv:.1f} s ({r.get('estado')} {r.get('pausa_motivo')})")
    pare.set()

    # 8. a pausa da pessoa não tem motivo
    if r.get("estado") == "pausada":
        api("editor/continuar", {}); espera(lambda r: r.get("estado") == "rodando", 5)
    api("editor/pausar", {})
    r = espera(lambda r: r.get("estado") == "pausada", 5)
    ok(r.get("estado") == "pausada" and "pausa_motivo" not in r, f"a pausa da pessoa: sem motivo ({r.get('pausa_motivo')})")
    api("editor/parar", {})
    espera(lambda r: r.get("estado") not in ("rodando", "pausada"), 30)
finally:
    try:
        api("editor/parar", {})
        espera(lambda r: r.get("estado") not in ("rodando", "pausada"), 30)
    except Exception:
        pass
    reinicia()                                           # o simu de teste volta como era (sem o online)
    r = api("online/limites", {"run_max_min": 30})
    ok(r.get("ERRO") == 404, f"sem o MaiSim online, /online/limites não existe ({r.get('ERRO')})")

print(f"\n{'OK' if not falhas else str(falhas) + ' FALHA(S)'}")
raise SystemExit(1 if falhas else 0)
