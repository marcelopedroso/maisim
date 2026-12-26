"""A rodada devolve o circuito como estava (instância de teste), achado de Marcelo em 24/12: um resistor posto em série
media corrente zero. Ao simular, o Gecko escreve em cada borne e em cada fio o nome do nó, e nomes iguais ligam: apagado o fio
"a", a fonte e a carga continuavam as duas em "a", sem nada à vista, e o resistor posto no lugar do fio ficava em curto.
Confere, com 12 V e 10 Ω: nenhum nome novo depois da rodada (também na que troca o método de integração, na segunda seguida e
na sem fim, parada no ⏹),
o circuito salvo continua salvo e guarda o Δt e o tempo final da rodada, o resistor no lugar do fio conduz (0,6 A), o desfazer volta ao de antes, e o que alguém
digitou fica: peças ligadas só pelo nome continuam ligadas, e o nome dado a um borne continua nele."""
import json, time, urllib.request
from pathlib import Path
import numpy as np
from _servidor import SIMU_URL  # noqa: E402
B = SIMU_URL + "/maisim/simu/"
def api(rota, corpo=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None, headers={"Content-Type": "application/json"})
    try: return json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e: return {"ERRO": e.code, **json.loads(e.read())}
falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t, flush=True); falhas += (not c)
def cmd(op, *a):
    r = api("editor/cmd", {"op": op, "args": list(a)}); assert "ERRO" not in r, (op, a, r); return r
def fio(rot, *pts):
    r = api("editor/fio", {"acao": "novo", "cantos": [list(p) for p in pts], "dom": "LK", "rotulo": rot}); assert "ERRO" not in r, r
def apaga(pts):
    r = api("editor/fio", {"acao": "apagar", "cantos": [list(p) for p in pts], "folhas": ["0"]}); assert "ERRO" not in r, r
def peca(nome, tipo, x, y, dir_, **par):
    cmd("CREATE", nome, x, y, tipo)
    for _ in range(4):
        if next(e for e in folha()["elementos"] if e["nome"] == nome)["dir"] == dir_: break
        cmd("ROTATE", nome)
    for k, v in par.items(): cmd("SETP", nome, k, v)
def folha(): return api("editor/estado")["folhas"]["0"]
def nomes():
    """Os nomes dos bornes de cada peça e os dos fios, como estão no Gecko."""
    f = folha()
    return {e["nome"]: [t.get("rotulo") or "" for t in e["terminais"]] for e in f["elementos"] if e["tipo"] in ("U", "R")}, sorted(w["rotulo"] or "" for w in f["fios"])
def amp(nome, de, y):
    cmd("CREATE", nome, 24, y, "AMP"); cmd("OUTNODE", nome, 0, "i_" + de.replace(".", "")); r = api("editor/mede", {"nome": nome, "tipo": "I", "componente": de}); assert "ERRO" not in r, r
def roda(**mais):
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "1e-3", "nome": "nomes_apos", "amostras": "100", **mais})
    while j.get("estado") in ("preparando", "rodando", "pausada"): time.sleep(0.2); j = api("editor/rodada")
    if j.get("estado") != "fim": return {"erro": j.get("erro") or j.get("estado")}
    z = np.load(j["arquivo"]); return {k: round(float(z[k][-1]), 4) for k in z.files if k.startswith("i_")}

def roda_sem_fim():
    """A bancada: anda um pouco e para no ⏹. Volta o erro, se houve."""
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "1e-3", "nome": "nomes_apos", "amostras": "100", "bancada": "1"}); fim = time.time() + 60
    while j.get("estado") in ("preparando", "rodando") and not (j.get("t") or 0) > 0 and time.time() < fim: time.sleep(0.2); j = api("editor/rodada")
    andou = j.get("bancada") is True and (j.get("t") or 0) > 0; api("editor/parar", {})
    while j.get("estado") in ("preparando", "rodando", "pausada") and time.time() < fim: time.sleep(0.2); j = api("editor/rodada")
    return j.get("erro") or (None if andou and j.get("estado") not in ("preparando", "rodando", "pausada") else f"não andou ou não parou: {j.get('estado')}")

ALTO, BAIXO = ((4, 8), (4, 6), (12, 6), (12, 8)), ((4, 12), (4, 14), (12, 14), (12, 12))
def malha():
    """U.1 (12 V) e R.1 (10 Ω), ligados por dois fios com nome; os bornes, sem."""
    api("editor/novo", {"modo": "descartar"})
    peca("U.1", "U", 4, 10, 503, type=401, uDC=12.0); peca("R.1", "R", 12, 10, 503, R=10.0)
    fio("a", *ALTO); fio("gnd", *BAIXO); amp("AMP.1", "R.1", 10)

# 1. a rodada não deixa nome nenhum
malha(); SALVO = api("editor/salvar", {"nome": "nomes_apos_rodada", "pasta": "circuitos", "sobrescrever": True})["salvo"]
antes = nomes(); r = roda(); ok(r.get("i_R1") == 1.2 and nomes() == antes, f"depois de rodar, os nomes são os de antes: {antes} → {nomes()} ({r})")
r = roda(); ok(r.get("i_R1") == 1.2 and nomes() == antes, f"e depois da segunda também ({r})")
ok(api("editor/pendente").get("pendente") is False, "o circuito salvo continua salvo")
e = roda_sem_fim(); ok(e is None and nomes() == antes and api("editor/pendente").get("pendente") is False, f"a rodada sem fim, parada no ⏹, também não: os nomes são os de antes e o circuito continua salvo ({e or nomes()[0]})")
r = roda(solver=1); ok(r.get("i_R1") == 1.2 and nomes() == antes, f"a rodada com outro método de integração também não deixa nome ({r}; {nomes()[0]})")

malha(); e = roda_sem_fim(); apaga(ALTO); r = roda()
ok(e is None and "erro" not in r and abs(r["i_R1"]) < 1e-6, f"e, apagado o fio depois dela, a carga não conduz ({e or r})")

# o Δt e o tempo final da rodada continuam indo para o arquivo salvo (a página os usa ao abrir)
malha(); r = roda(dt="2e-6", tfim="3e-3"); SALVO = api("editor/salvar", {"nome": "nomes_apos_rodada", "pasta": "circuitos", "sobrescrever": True})["salvo"]
api("editor/novo", {"modo": "descartar"}); s = api("editor/abrir", {"arq": SALVO}).get("simulacao") or {}
ok(r.get("i_R1") == 1.2 and s.get("dt") == 2e-6 and s.get("tfim") == 3e-3 and not any(sum(nomes()[0].values(), [])), f"salvo depois de rodar: o Δt e o tempo final da rodada, e os bornes sem nome ({s})")

# 2. o resistor no lugar do fio apagado
malha(); roda(); apaga(ALTO); r = roda()
ok("erro" not in r and abs(r["i_R1"]) < 1e-6, f"sem o fio, a carga não conduz ({r})")
peca("R.2", "R", 8, 6, 502, R=10.0); fio("", (4, 8), (4, 6), (6, 6)); fio("", (10, 6), (12, 6), (12, 8)); amp("AMP.2", "R.2", 14); r = roda()
ok(r.get("i_R1") == 0.6 and abs(r.get("i_R2") or 0) == 0.6, f"o resistor posto no lugar do fio conduz: 0,6 A nos dois ({r})")

# 3. o desfazer: um passo por edição, e nenhum da rodada
malha(); antes = nomes(); n0 = api("editor/estado").get("desfazer"); roda(); n1 = api("editor/estado").get("desfazer")
cmd("SETP", "R.1", "R", 20.0); r20 = roda(); api("editor/desfazer", {}); r = roda()
ok(n0 == n1 and r20.get("i_R1") == 0.6 and r.get("i_R1") == 1.2 and nomes() == antes, f"desfazer depois de rodar volta ao circuito de antes ({n0} e {n1} passos; {r20} → {r}; {nomes()[0]})")

# 4. o que alguém digitou fica
api("editor/novo", {"modo": "descartar"}); peca("U.1", "U", 4, 10, 503, type=401, uDC=12.0); peca("R.1", "R", 12, 10, 503, R=10.0); amp("AMP.1", "R.1", 10)
for p in ("U.1", "R.1"): cmd("INNODE", p, 0, "a"); cmd("OUTNODE", p, 0, "gnd")
antes = nomes(); r = roda(); r2 = roda(); ok(r.get("i_R1") == r2.get("i_R1") == 1.2 and nomes() == antes, f"peças ligadas só pelo nome digitado continuam ligadas ({r}, {r2}; {nomes()[0]})")
malha(); cmd("INNODE", "R.1", 0, "carga"); antes = nomes(); r = roda()
ok(r.get("i_R1") == 1.2 and "carga" in antes[0]["R.1"] and nomes() == antes, f"o nome dado a um borne continua nele: {antes} → {nomes()} ({r})")
Path(SALVO).unlink(missing_ok=True)
api("editor/novo", {"modo": "descartar"})
print("falhas:", falhas)
raise SystemExit(1 if falhas else 0)
