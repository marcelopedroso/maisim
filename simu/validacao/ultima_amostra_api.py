"""A última amostra da rodada (instância de teste 7201; outra com MAISIM_PORTA_SIMU). O Gecko soma o tempo passo a passo e
recusa o passo que passa do fim (t + Δt > tEND); a soma fica um pouco acima do valor exato (depois de 99 999 passos de 1 µs,
0,0999990000000793 e não 0,099999), e o INIT dava ao Gecko o tfim pedido: o último passo de uma rodada era recusado, e a
gravação repetia o instante anterior com o mesmo valor (112 de 140 rodadas da instância dos vídeos, v0.8.1). O Medir
recusava a janela que ia até o fim ("janela incompleta: 16668 de 16667 amostras"). Agora o motor do editor dá ao Gecko meio
passo a mais no fim e devolve ao modelo o tfim pedido. Confere, numa rodada de 100 ms com passo de 1 µs (um seno de 60 Hz):
- nos três caminhos da rodada (em blocos, STEPS; um passo de cada vez, o laço "antigo"; e com controle em Python, um Ts
  por chamada, STEPC), os instantes sempre crescentes, as amostras que a rodada pediu e a última em tfim;
- com uma amostra por passo, a última é o seno do passo anterior a tfim (o valor gravado em t é o do passo anterior);
- o tempo final que o modelo guarda continua o pedido (o .ipes salvo depois da rodada diz tDURATION 0.1).
Antes: a última amostra repetida nas duas primeiras (100001 amostras com t[-1] = t[-2] = 0,0999990000000793) e, com
controle, a última em 0,0999 s e não 0,1."""
import gzip, json, os, re, time, urllib.request
from pathlib import Path
import numpy as np
RAIZ_PROJ = str(Path(__file__).resolve().parents[2])   # a raiz do projeto (validacao → simu → raiz)
B = f"http://127.0.0.1:{os.environ.get('MAISIM_PORTA_SIMU', '7201')}/maisim/simu/"
# onde o editor salva (o ci.sh exporta o perfil de teste: MAISIM_SALVOS; sozinho, o padrão da instância de teste)
SALVOS = Path(os.path.expanduser(os.environ.get("MAISIM_SALVOS") or
                                 os.path.join(os.environ.get("MAISIM_DADOS") or "~/.cache/maisim_teste", "circuitos")))


def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", "X-MaiSim": "1"})
    try: return json.loads(urllib.request.urlopen(q, timeout=300).read())
    except urllib.error.HTTPError as e: return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


falhas = total = 0
def ok(c, t):
    global falhas, total; print(("OK   " if c else "FALHA"), t); falhas += (not c); total += 1
c = lambda op, *a: api("editor/cmd", {"op": op, "args": list(a)})
DT, TFIM, F = 1e-6, 0.1, 60.0
SEM_CONTROLE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": []}


def circuito():
    """Um circuito mínimo (a rodada precisa de um) e um seno de 60 Hz com amplitude 1 no scope."""
    api("editor/novo", {"modo": "descartar"})
    for a in (("U.1", 10, 10, "U"), ("R.1", 20, 10, "R"), ("SIGNAL.1", 10, 30, "SIGNAL")):
        r = c("CREATE", *a); ok(not r.get("erro"), f"CREATE {a[0]} {r.get('erro', '')}")
    c("INNODE", "U.1", 0, "a"); c("OUTNODE", "U.1", 0, "gnd"); c("INNODE", "R.1", 0, "a"); c("OUTNODE", "R.1", 0, "gnd")
    c("SETP", "U.1", "uDC", 1.0); c("SETP", "R.1", "R", 1.0)
    for p, v in (("type", 402), ("amplMAX", 1.0), ("offset", 0.0), ("f", F), ("phase", 0.0)):
        c("SETP", "SIGNAL.1", p, v)
    c("OUTNODE", "SIGNAL.1", 0, "seno")


feitas = []


def roda(nome, amostras, **extra):
    j = api("editor/rodar", {"dt": str(DT), "tfim": str(TFIM), "nome": nome, "amostras": str(amostras), **extra})
    while j.get("estado") in ("rodando", "pausada", "preparando"): time.sleep(0.3); j = api("editor/rodada")
    ok(j.get("estado") == "fim", f"{nome}: rodada até o fim ({j.get('estado')} {j.get('erro', '')})")
    if j.get("estado") != "fim":
        return None
    p = j["arquivo"] if os.path.isabs(j["arquivo"]) else os.path.join(RAIZ_PROJ, j["arquivo"])
    feitas.append(p)
    return np.load(p)


def confere(nome, z, n_esperado):
    if z is None:
        return
    t = z["t"]
    d = np.diff(t)
    ok(len(t) == n_esperado, f"{nome}: {len(t)} amostras ({n_esperado} pedidas)")
    ok(d.min() > 0, f"{nome}: os instantes sempre crescentes (o menor intervalo {d.min():.3e} s; "
                    f"{int((d <= 0).sum())} repetidos, o primeiro em {t[1:][d <= 0][0] if (d <= 0).any() else '-'})")
    ok(abs(t[-1] - TFIM) < 1e-9, f"{nome}: a última amostra em tfim = {TFIM:g} s ({t[-1]!r})")


try:
    circuito()
    api("editor/controle", {"controle": SEM_CONTROLE})
    n = int(round(TFIM / DT))
    z = roda("ultima_amostra_blocos", n + 1)
    confere("em blocos (STEPS), uma amostra por passo", z, n + 1)
    if z is not None and "seno" in z:
        e = abs(z["seno"][-1] - np.sin(2 * np.pi * F * (z["t"][-1] - DT)))
        ok(e < 1e-9 and z["seno"][-1] != z["seno"][-2],
           f"a última amostra é o seno do passo anterior a tfim, sin(2π·60·(tfim − Δt)) = {np.sin(2 * np.pi * F * (TFIM - DT)):.9f} "
           f"(gravado {z['seno'][-1]:.9f}; o anterior {z['seno'][-2]:.9f})")
    confere("em blocos (STEPS), a cada 25 passos", roda("ultima_amostra_4000", 4000), 4001)
    confere("um passo de cada vez (o laço antigo)", roda("ultima_amostra_antigo", 4000, laco="antigo"), 4001)
    # com controle em Python: um passo() que não muda nada, Ts = 100 µs, uma amostra por Ts
    r = c("CREATE", "CONST.1", 40, 30, "CONST"); ok(not r.get("erro"), f"CREATE CONST.1 {r.get('erro', '')}")
    c("OUTNODE", "CONST.1", 0, "k")
    cod = "def iniciar(p, e):\n    pass\n\n\ndef passo(t, m, p, e):\n    return {'k': 1.0}\n"
    r = api("editor/controle", {"controle": {"ativo": True, "Ts": 1e-4, "atuacoes": ["k"], "parametros": [], "codigo": cod,
                                             "atraso": {"modo": "logo", "tempo": 0}, "acionamentos": []}})
    ok("ERRO" not in r, f"o controle em Python ligado ({r.get('erro', '')})")
    confere("com controle em Python (STEPC), Ts = 100 µs", roda("ultima_amostra_controle", 1000), 1001)
    api("editor/controle", {"controle": SEM_CONTROLE})
    # o tempo final do modelo depois das rodadas: o pedido, não o do núcleo (meio passo a mais)
    arq = SALVOS / "ultima_amostra_modelo.ipes"
    arq.unlink(missing_ok=True)
    r = api("editor/salvar", {"nome": "ultima_amostra_modelo", "pasta": "circuitos"})
    txt = ""
    if arq.is_file():                                     # o .ipes é um gzip
        dado = arq.read_bytes()
        txt = (gzip.decompress(dado) if dado[:2] == b"\x1f\x8b" else dado).decode("latin-1")
    m = re.search(r"\ntDURATION ([^\n]+)", txt)
    ok(m is not None and float(m.group(1)) == TFIM,
       f"o modelo salvo depois das rodadas guarda tDURATION {m.group(1).strip() if m else '(sem)'} (o tfim pedido, {TFIM:g}) {r.get('erro', '')}")
    arq.unlink(missing_ok=True)
    for x in arq.parent.glob("ultima_amostra_modelo*"):
        x.unlink(missing_ok=True)
finally:
    api("editor/novo", {"modo": "descartar"})
    import shutil
    for p in feitas:
        shutil.rmtree(os.path.dirname(p), ignore_errors=True)
print(f"\n{total - falhas}/{total}")
raise SystemExit(1 if falhas else 0)
