"""A bancada por horas (instância de teste 7201; manual, fora da bateria do ci.sh: leva o tempo que se pedir).

  python3 bancada_longa.py --medir               a velocidade da bancada (s simulados por s de relógio): sem controle, com o
                                                 controle em Python (Ts de 50 µs e de 1 ms) e com o PWM no código em Python e
                                                 em C (Ts de 100 µs), ~15 s de relógio cada, e a da rodada com fim igual
  python3 bancada_longa.py --horas 2 [--dt 1e-6] [--csv arq.csv] [--exemplo pi|pwm] [--linguagem python|c] [--janela 1]
                                                 uma bancada de N horas: passa da parede de 2³¹ passos que o Gecko tinha sem o
                                                 patch 0016 (com Δt = 1 µs, em 2147 s simulados: ~20 min de relógio aqui) e a
                                                 memória fica parada (o Gecko, o motor, o simulador, o scope de teste e o
                                                 processo do controle), anotada a cada 30 s

O circuito da bancada longa é o exemplo do PI (exemplos/exemplo_controle_pi.ipes), com o controle em Python a cada 1 ms
e a janela de 1 s (1000 amostras); --exemplo pwm: o do PWM no código (exemplos/exemplo_controle_pwm.ipes, o conversor
ligado na bancada), em Python ou em C (--linguagem), lento demais para chegar à parede em poucas horas (ela só é conferida
no do PI). --janela: a janela da tela em s (a curta vai em quadros). No fim, Parar: a gravação é a última janela inteira,
sem emenda, e a pasta fica pequena.

A memória do scope só diz algo com o simulador publicando nele: o perfil de teste não publica (MAISIM_PUBLICA_SCOPE=nenhum
no config/teste.env); suba o simulador de teste com MAISIM_PUBLICA_SCOPE=http://127.0.0.1:7202 (o script confere que o
scope recebe a bancada, e falha se não)."""
import json, re, subprocess, sys, time, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def config(chave, padrao):                               # do perfil de teste (config/teste.env)
    m = re.search(rf"^{chave}=(\S+)", (RAIZ / "config/teste.env").read_text(), re.M)
    return m.group(1) if m else padrao


PORTAS = {k: int(config(k, d)) for k, d in (("MAISIM_PORTA_SIMU", 7201), ("MAISIM_PORTA_SCOPE", 7202),
                                            ("MAISIM_PORTA_GECKO", 7203), ("MAISIM_PORTA_MOTOR", 7204))}
B = f"http://127.0.0.1:{PORTAS['MAISIM_PORTA_SIMU']}/maisim/simu/"
EX_PI, EX_PWM = str(RAIZ / "exemplos/exemplo_controle_pi.ipes"), str(RAIZ / "exemplos/exemplo_controle_pwm.ipes")


def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(q, timeout=300).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


falhas, total = 0, 0


def ok(c, t):
    global falhas, total
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c); total += 1


def argumento(nome, padrao=None):
    return sys.argv[sys.argv.index(nome) + 1] if nome in sys.argv else padrao


def pid_da_porta(p):
    s = subprocess.run(["ss", "-ltnp"], capture_output=True, text=True).stdout
    m = re.search(rf":{p} .*?pid=(\d+)", s)
    return int(m.group(1)) if m else None


def rss_mb(pid):
    try:
        return int(re.search(r"VmRSS:\s+(\d+)", Path(f"/proc/{pid}/status").read_text()).group(1)) / 1024
    except (OSError, AttributeError, TypeError):
        return float("nan")


def scope_ao_vivo(prazo=10):
    """O meta da rodada ao vivo no scope de teste (a foto do /eventos), ou None."""
    q = urllib.request.Request(f"http://127.0.0.1:{PORTAS['MAISIM_PORTA_SCOPE']}/maisim/scope/eventos",
                               headers={"Host": f"127.0.0.1:{PORTAS['MAISIM_PORTA_SCOPE']}"})
    try:
        with urllib.request.urlopen(q, timeout=prazo) as f:
            fim, ev = time.time() + prazo, None
            while time.time() < fim:
                linha = f.readline().decode()
                if linha.startswith("event: "):
                    ev = linha[7:].strip()
                elif linha.startswith("data: ") and ev == "inicio":
                    return json.loads(linha[6:])
    except (OSError, ValueError):
        return None
    return None


def para():
    if api("editor/rodada").get("estado") in ("rodando", "pausada"):
        api("editor/parar", {})
    for _ in range(600):
        j = api("editor/rodada")
        if j.get("estado") not in ("rodando", "pausada", "preparando"):
            return j
        time.sleep(0.1)
    return j


def bancada(arq, segundos, dt="1e-06", janela="1", amostras="1000", controle=None, linguagem=None, sem_fim=True):
    """Abre o circuito, roda a bancada (a janela, com as amostras) por `segundos` de relógio e para: (s simulados por s
    de relógio, a rodada no fim). sem_fim=False: a rodada com fim, com tfim = a janela, parada no mesmo ponto."""
    j = api("editor/abrir", {"arq": arq, "modo": "descartar"})
    assert "ERRO" not in j, j
    if controle is not None:
        atual = api("editor/controle").get("controle") or {}
        j = api("editor/controle", {"controle": {**atual, **controle}})
        assert "ERRO" not in j, j
    ped = {"dt": dt, "tfim": janela, "nome": "bancada_longa", "amostras": amostras, "bancada": "1" if sem_fim else "0"}
    if linguagem:
        ped["linguagem"] = linguagem
    j = api("editor/rodar", ped)
    assert j.get("estado") == "rodando", j
    # leituras seguidas, só com a rodada andando (a com fim pode acabar antes): o começo (o processo do controle, a 1ª
    # compilação) fica de fora; a conta vai da 1ª leitura depois de 1 s à última antes do fim
    lidas, r_ini = [], time.time()
    while time.time() - r_ini < segundos + 1:
        r = api("editor/rodada")
        if r.get("estado") != "rodando":
            break
        if time.time() - r_ini >= 1:
            lidas.append((r["t"], time.time()))
        time.sleep(0.2)
    (t0, r0), (t1, r1) = (lidas[0], lidas[-1]) if len(lidas) > 1 else ((0, 0), (0, 1))
    return (t1 - t0) / (r1 - r0), para()


if "--medir" in sys.argv:
    s = float(argumento("--segundos", 15))
    # a mesma densidade de amostras (um passo a cada 1000 de Δt): a bancada de janela 1 s e a rodada com fim de 10 s, com
    # 1000 e 10 000 amostras; e a bancada de janela curta (10 ms, 1000 amostras: uma amostra a cada 10 passos)
    print("| rodada | Ts | bancada, janela 1 s | com fim, 10 s | bancada, janela 10 ms |\n|---|---|---|---|---|")
    for rot, arq, ctl, ling, ts in (("sem controle (exemplo do PI)", EX_PI, {"ativo": False}, None, "—"),
                                    ("controle em Python (PI)", EX_PI, {"ativo": True, "Ts": 5e-5}, None, "50 µs"),
                                    ("controle em Python (PI)", EX_PI, {"ativo": True, "Ts": 1e-3}, None, "1 ms"),
                                    ("PWM no código, Python", EX_PWM, None, "python", "100 µs"),
                                    ("PWM no código, C", EX_PWM, None, "c", "100 µs")):
        v, j = bancada(arq, s, controle=ctl, linguagem=ling)
        vf, jf = bancada(arq, s, janela="10", amostras="10000", controle=ctl, linguagem=ling, sem_fim=False)
        vc, jc = bancada(arq, s, janela="0.01", controle=ctl, linguagem=ling)
        nota = "".join(f" ({x.get('estado')} {x['erro']})" for x in (j, jf, jc) if x.get("erro"))
        print(f"| {rot} | {ts} | {v:.3g}× | {vf:.3g}× | {vc:.3g}×{nota} |", flush=True)
    raise SystemExit(0)

horas = float(argumento("--horas", 2))
dt = float(argumento("--dt", 1e-6))
csv = argumento("--csv")
exemplo, linguagem, janela = argumento("--exemplo", "pi"), argumento("--linguagem"), argumento("--janela", "1")
pids = {k: pid_da_porta(p) for k, p in PORTAS.items()}
j = api("editor/abrir", {"arq": EX_PWM if exemplo == "pwm" else EX_PI, "modo": "descartar"})
assert "ERRO" not in j, j
if exemplo != "pwm":
    atual = api("editor/controle").get("controle") or {}
    j = api("editor/controle", {"controle": {**atual, "ativo": True, "Ts": 1e-3}})
    assert "ERRO" not in j, j
ped = {"dt": repr(dt), "tfim": janela, "nome": "bancada_longa", "amostras": "1000", "bancada": "1"}
if linguagem:
    ped["linguagem"] = linguagem
antes_scope = (scope_ao_vivo(prazo=3) or {}).get("_rodada_vivo")   # a rodada que o scope já tinha (uma antiga fica nele)
j = api("editor/rodar", ped)
ok(j.get("estado") == "rodando" and j.get("bancada"), f"a bancada longa começa: {j.get('estado')} {j.get('erro', '')}")
inicio = time.time()
time.sleep(3)
pids["controle"] = next((int(x) for x in subprocess.run(["pgrep", "-P", str(pids["MAISIM_PORTA_SIMU"]), "-f", "controle_worker"],
                                                         capture_output=True, text=True).stdout.split()), None)   # o deste simulador
ok(pids["controle"] is not None,                         # os dois exemplos rodam com o controle
   f"o processo do controle desta bancada (filho do simulador {pids['MAISIM_PORTA_SIMU']}): {pids['controle']}")
meta_scope = scope_ao_vivo()
no_scope = ((meta_scope or {}).get("rotulo") == "bancada_longa" and (meta_scope.get("bancada") or {}).get("janela")
            and meta_scope.get("_rodada_vivo") not in (None, antes_scope))   # esta rodada, não uma de antes
ok(no_scope, "o scope de teste recebe a bancada ao vivo (a memória dele só diz algo assim): "
             + ("sim" if no_scope else f"não ({meta_scope and meta_scope.get('rotulo')}): suba o simulador com MAISIM_PUBLICA_SCOPE"))
NOMES = ("MAISIM_PORTA_GECKO", "MAISIM_PORTA_MOTOR", "MAISIM_PORTA_SIMU", "MAISIM_PORTA_SCOPE", "controle")
linhas = ["relogio_s,t_sim_s,passos,gecko_mb,motor_mb,simu_mb,scope_mb,controle_mb"]
base, parede = None, 2 ** 31 * dt
print(f"a parede antiga: 2³¹ passos × {dt:g} s = {parede:.1f} s simulados; pids {pids}", flush=True)
while time.time() - inicio < horas * 3600:
    time.sleep(30)
    r = api("editor/rodada")
    if r.get("estado") not in ("rodando", "pausada"):
        break
    mem = [rss_mb(pids[k]) for k in NOMES]
    if base is None and time.time() - inicio > 300:      # a memória depois dos 5 min do começo (o JIT, os caches)
        base = mem
    linha = f"{time.time() - inicio:.0f},{r['t']:.6f},{r['t'] / dt:.0f}," + ",".join(f"{x:.1f}" for x in mem)
    linhas.append(linha)
    print(linha, flush=True)
    if csv:
        Path(csv).write_text("\n".join(linhas) + "\n")
fim_r = api("editor/rodada")
ok(fim_r.get("estado") in ("rodando", "pausada"), f"a bancada ainda roda depois de {horas:g} h: {fim_r.get('estado')} {fim_r.get('erro', '')}")
if exemplo != "pwm":
    ok(fim_r.get("t", 0) > parede, f"passou da parede antiga (2³¹ passos, {parede:.1f} s): t = {fim_r.get('t', 0):.1f} s, "
                                   f"{fim_r.get('t', 0) / dt:.3g} passos")
else:
    print(f"--    t = {fim_r.get('t', 0):.1f} s simulados, {fim_r.get('t', 0) / dt:.3g} passos (o PWM no código não chega à parede)")
if base:
    mem = [rss_mb(pids[k]) for k in NOMES]
    for nome, a, b in zip(("Gecko", "motor", "simulador", "scope", "processo do controle"), base, mem):
        ok(b < a * 1.25 + 30, f"a memória do {nome} fica parada: {a:.0f} MB aos 5 min, {b:.0f} MB no fim")
j = para()
ok(j.get("estado") == "parada", f"o Parar encerra: {j.get('estado')} {j.get('erro', '')}")
if j.get("arquivo"):
    import numpy as np
    z = np.load(j["arquivo"])
    meta, t = json.loads(str(z["meta"])), z["t"]
    d = np.diff(t)
    ok(len(t) == meta["bancada"]["janela"] and np.allclose(d, d[0], rtol=1e-6),
       f"a gravação é a última janela inteira, sem emenda: {len(t)} de {meta['bancada']['janela']} amostras, a cada {d[0]:.3g} s")
pasta = Path(j["arquivo"]).parent if j.get("arquivo") else None
if pasta and pasta.is_dir():
    tam = sum(f.stat().st_size for f in pasta.iterdir() if f.is_file())
    ok(tam < 50e6, f"a pasta da bancada fica pequena: {tam / 1e6:.1f} MB ({', '.join(sorted(f.name for f in pasta.iterdir()))})")
print(f"\n{total - falhas}/{total} OK")
raise SystemExit(1 if falhas else 0)
