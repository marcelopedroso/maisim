"""Os controles ao vivo (instância de teste 7201): o botão, a chave e o pulso que se mexem com a simulação rodando (pedido de
Marcelo em 19/12/2026, para o V11 do TCA785 vir de um potenciômetro). Um controle ao vivo é um bloco CONST que a página
escreve durante a rodada (POST /editor/vivo); o laço o aplica no começo do bloco seguinte (sem controle em Python) ou do Ts
seguinte (com ele), no passo k, e anota o movimento em vivos.jsonl. Repetir a rodada com vivos_de (a pasta ou o .npz dela)
escreve os mesmos valores nos mesmos passos: o resultado sai igual, número por número. O limite de velocidade (s simulados por
s de relógio) deixa uma rodada curta durar o bastante para mexer no botão. Confere: a validação dos controles no
controle.json; a velocidade fora da faixa; a rodada com limite dura o que deve; os movimentos chegam ao circuito (a chave liga e
desliga, o pulso tem a largura pedida); um pedido velho (seq menor), de outra rodada ou de um controle que não existe não vale;
a velocidade muda no meio; o .npz, o vivos.jsonl e o resumo contam os movimentos; depois da rodada o CONST volta ao valor de
antes e um pedido é recusado; repetir dá o mesmo .npz; repetir com outro Δt é recusado; com controle em Python também, e um
controle ao vivo no mesmo CONST de uma atuação fica de fora com aviso."""
import json, os, shutil, time, urllib.request
from pathlib import Path
import numpy as np
from _servidor import SIMU_URL
RAIZ_PROJ = str(Path(__file__).resolve().parents[2])
B = SIMU_URL + "/maisim/simu/"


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
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c); total += 1


def cmd(op, *a):
    r = api("editor/cmd", {"op": op, "args": list(a)})
    if r.get("erro") or "ERRO" in r:
        ok(False, f"{op} {a}: {r}")
    return r


def caminho(rel):
    return rel if os.path.isabs(rel) else os.path.join(RAIZ_PROJ, rel)


def espera(j):
    while j.get("estado") in ("rodando", "pausada", "preparando"):
        time.sleep(0.1)
        j = api("editor/rodada")
    return j


def carrega(j):
    z = np.load(caminho(j["arquivo"]))
    return {k: z[k] for k in z.files if k != "meta"}, json.loads(str(z["meta"]))


pastas = []
api("editor/novo", {"modo": "descartar"})
for a in (("CONST.1", 10, 10, "CONST"), ("INT.1", 20, 10, "INT"), ("CONST.2", 10, 20, "CONST"), ("INT.2", 20, 20, "INT"),
          ("CONST.3", 10, 30, "CONST")):
    cmd("CREATE", *a)
for op, a in (("OUTNODE", ("CONST.1", 0, "u")), ("INNODE", ("INT.1", 0, "u")), ("OUTNODE", ("INT.1", 0, "y")),
              ("OUTNODE", ("CONST.2", 0, "p")), ("INNODE", ("INT.2", 0, "p")), ("OUTNODE", ("INT.2", 0, "yp")),
              ("OUTNODE", ("CONST.3", 0, "w")),
              ("SETP", ("CONST.1", "const", 0.0)), ("SETP", ("CONST.2", "const", 0.0)), ("SETP", ("CONST.3", "const", 0.0)),
              ("SETP", ("INT.1", "a1", 1.0)), ("SETP", ("INT.2", "a1", 1.0))):
    cmd(op, *a)

BASE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": [],
        "atraso": {"modo": "logo", "tempo": 0}}
VIVOS = [{"alvo": "u", "tipo": "chave", "min": 0, "max": 1, "unidade": "V"},
         {"alvo": "p", "tipo": "pulso", "min": 0, "max": 1, "largura": 0.01}]

# 1. a validação no controle.json
for ruim, porque in (([{"alvo": "u", "tipo": "girar", "min": 0, "max": 1}], "tipo desconhecido"),
                     ([{"alvo": "1u", "tipo": "chave", "min": 0, "max": 1}], "nome que não é identificador"),
                     ([{"alvo": "u", "tipo": "botao", "min": 1, "max": 1}], "botão com mínimo = máximo"),
                     ([{"alvo": "u", "tipo": "botao", "min": 0, "max": 1, "passo": 2}], "passo maior que a faixa"),
                     ([{"alvo": "p", "tipo": "pulso", "min": 0, "max": 1, "largura": 0}], "pulso de largura 0"),
                     ([{"alvo": "u", "tipo": "chave", "min": 0, "max": "x"}], "máximo que não é número"),
                     (VIVOS + [{"alvo": "u", "tipo": "botao", "min": 0, "max": 5}], "dois controles no mesmo CONST"),
                     ({"alvo": "u"}, "não é uma lista")):
    r = api("editor/controle", {"controle": dict(BASE, vivos=ruim)})
    ok(r.get("ERRO") == 409 and r.get("erro"), f"controle ao vivo recusado ({porque}): {r.get('erro')!r}")
r = api("editor/controle", {"controle": dict(BASE, vivos=VIVOS + [{"alvo": "nada", "tipo": "chave", "min": 0, "max": 1}])})
ok("ERRO" not in r and [v["alvo"] for v in r["controle"]["vivos"]] == ["u", "p", "nada"]
   and any("nada" in a for a in r.get("avisos", [])),
   f"os controles ao vivo guardados; o de um CONST que não existe, com aviso no painel: {[a for a in r.get('avisos', []) if 'nada' in a]}")
r = api("editor/controle", {"controle": dict(BASE, vivos=VIVOS)})
ok("ERRO" not in r and r["controle"]["vivos"][0] == {"alvo": "u", "tipo": "chave", "min": 0.0, "max": 1.0, "unidade": "V"},
   f"a chave guardada como pedida: {r.get('controle', {}).get('vivos', [None])[0]}")

# 2. a velocidade fora da faixa
for v in ("abc", 5000, -1, True):
    r = api("editor/rodar", {"dt": "1e-05", "tfim": "0.4", "nome": "vivos_ruim", "amostras": "100", "velocidade": v})
    ok(r.get("ERRO") == 409 and r.get("erro"), f"velocidade {v!r} recusada: {r.get('erro')!r}")

# 3. a rodada com limite de velocidade e os movimentos no meio
j = api("editor/rodar", {"dt": "1e-05", "tfim": "0.4", "nome": "vivos_api", "amostras": "2000", "velocidade": "0.2"})
t0 = time.time()
ok(j.get("estado") == "rodando" and j.get("velocidade") == 0.2 and [v["alvo"] for v in j.get("vivos", [])] == ["u", "p"]
   and all(v["valor"] == 0.0 for v in j["vivos"]),
   f"a rodada começa com a velocidade e os controles (com o valor de agora): {j.get('velocidade')} {j.get('vivos')}")
rid = j.get("inicio")
respostas = {}


def pede(nome, corpo, depois):
    time.sleep(max(0.0, t0 + depois - time.time()))
    respostas[nome] = (api("editor/vivo", corpo), api("editor/rodada").get("t"))


pede("outra", {"alvo": "u", "valor": 1, "rodada": rid + 1}, 0.2)
pede("nada", {"alvo": "nada", "valor": 1, "rodada": rid}, 0.2)
pede("nan", {"alvo": "u", "valor": "x", "rodada": rid}, 0.2)
pede("liga", {"alvo": "u", "valor": True, "rodada": rid, "seq": 5}, 0.4)
pede("velho", {"alvo": "u", "valor": 0, "rodada": rid, "seq": 4}, 0.45)
pede("pulso", {"alvo": "p", "valor": 1, "rodada": rid}, 0.6)
rit = api("editor/ritmo", {"velocidade": 0.4})
pede("desliga", {"alvo": "u", "valor": 0.2, "rodada": rid, "seq": 6}, 0.9)
ok(respostas["outra"][0].get("ERRO") == 409, f"um valor de outra rodada não vale: {respostas['outra'][0].get('erro')!r}")
ok(respostas["nada"][0].get("ERRO") == 409, f"um controle que não é desta rodada não vale: {respostas['nada'][0].get('erro')!r}")
ok(respostas["nan"][0].get("ERRO") == 409, f"um valor que não é número não vale: {respostas['nan'][0].get('erro')!r}")
ok(respostas["liga"][0].get("valor") == 1.0, f"a chave liga (true → o máximo): {respostas['liga'][0]}")
ok(respostas["velho"][0].get("ignorado") is True, f"um pedido mais velho (seq 4 depois do 5) não volta a chave: {respostas['velho'][0]}")
ok(respostas["desliga"][0].get("valor") == 0.0, f"a chave vai ao valor mais perto (0,2 → 0): {respostas['desliga'][0]}")
ok(rit.get("velocidade") == 0.4, f"a velocidade muda no meio da rodada: {rit.get('velocidade')} {rit.get('erro', '')}")
j = espera(api("editor/rodada"))
dur = time.time() - t0
ok(j.get("estado") == "fim", f"a rodada até o fim ({j.get('estado')} {j.get('erro', '')})")
# 0,6 s simulados a 0,2 s/s (antes do ritmo, ~0,12 s simulados em 0,6 s) e o resto a 0,4: ~1,3 s; sem limite, bem menos
ok(dur > 1.0, f"o limite de velocidade segura a rodada: {dur:.2f} s de relógio para 0,4 s simulados")
r = api("editor/vivo", {"alvo": "u", "valor": 1, "rodada": rid})
ok(r.get("ERRO") == 409, f"depois da rodada, um valor é recusado: {r.get('erro')!r}")
d1, meta1 = carrega(j)
pasta1 = Path(caminho(j["arquivo"])).parent
pastas.append(pasta1)
linhas = [json.loads(x) for x in (pasta1 / "vivos.jsonl").read_text().splitlines()]
movs = linhas[1:]
ok(linhas[0].get("dt") == 1e-05 and [m["alvo"] for m in movs] == ["u", "p", "p", "u"]
   and [m["valor"] for m in movs] == [1.0, 1.0, 0.0, 0.0] and movs[2]["passo"] - movs[1]["passo"] == 1000,
   f"vivos.jsonl: o Δt e os movimentos na ordem (o pulso volta 1000 passos depois): {[(m['passo'], m['alvo'], m['valor']) for m in movs]}")
ok(j.get("vivos_n") == 4 and meta1.get("vivos", {}).get("n") == 4 and len(meta1["vivos"]["movimentos"]) == 4,
   f"a rodada e o meta do .npz contam 4 movimentos: {j.get('vivos_n')} {meta1.get('vivos', {}).get('n')}")
liga, desliga = movs[0]["passo"] * 1e-05, movs[3]["passo"] * 1e-05
t, u, y, p, yp = d1["t"], d1["u"], d1["y"], d1["p"], d1["yp"]
ok(u[0] == 0.0 and u[-1] == 0.0 and u.max() == 1.0 and np.all(u[(t > liga + 1e-4) & (t < desliga - 1e-4)] == 1.0),
   f"a chave chega ao circuito: u = 1 entre {liga:.4f} s e {desliga:.4f} s, 0 antes e depois")
ok(abs(y[-1] - (desliga - liga)) < 1e-4, f"o integrador da chave: y(fim) = {y[-1]:.6f} ≈ {desliga - liga:.6f} (o tempo ligada)")
ok(abs(yp[-1] - 0.01) < 1e-4 and p[-1] == 0.0, f"o pulso dura a largura pedida: ∫p = {yp[-1]:.6f} ≈ 0,01 s")
resumo = (pasta1 / "resumo.md").read_text() if (pasta1 / "resumo.md").exists() else ""
ok("vivos.jsonl" in resumo, f"o resumo da rodada conta os movimentos: {[x for x in resumo.splitlines() if 'vivos.jsonl' in x][:1]}")

# 4. repetir: os mesmos movimentos nos mesmos passos, sem limite de velocidade → o mesmo .npz
j2 = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.4", "nome": "vivos_api_rep", "amostras": "2000", "vivos_de": j["arquivo"]}))
ok(j2.get("estado") == "fim", f"a repetição até o fim ({j2.get('estado')} {j2.get('erro', '')})")
if j2.get("estado") == "fim":
    d2, meta2 = carrega(j2)
    pastas.append(Path(caminho(j2["arquivo"])).parent)
    iguais = [k for k in d1 if k in d2 and np.array_equal(d1[k], d2[k], equal_nan=True)]
    ok(sorted(iguais) == sorted(d1) and sorted(d1) == sorted(d2), f"a repetição sai igual, número por número: {sorted(iguais)} de {sorted(d1)}")
    movs2 = [json.loads(x) for x in (pastas[-1] / "vivos.jsonl").read_text().splitlines()][1:]
    ok([(m["passo"], m["alvo"], m["valor"]) for m in movs2] == [(m["passo"], m["alvo"], m["valor"]) for m in movs],
       "a repetição anota os mesmos movimentos (dá para repetir a repetição)")
r = api("editor/rodar", {"dt": "2e-05", "tfim": "0.4", "nome": "vivos_api_dt", "amostras": "2000", "vivos_de": j["arquivo"]})
ok(r.get("ERRO") == 409 and "Δt" in r.get("erro", ""), f"repetir com outro Δt é recusado: {r.get('erro')!r}")
r = api("editor/rodar", {"dt": "1e-05", "tfim": "0.4", "nome": "vivos_api_fora", "amostras": "100", "vivos_de": "../../etc"})
ok(r.get("ERRO") == 409, f"vivos_de fora das rodadas é recusado: {r.get('erro')!r}")

# 5. sem movimentos: o CONST voltou ao valor de antes (a 1ª rodada terminou com u = 0, mas o pulso e a chave passaram por 1)
cmd("SETP", "CONST.1", "const", 0.3)
j3 = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.05", "nome": "vivos_api_sem", "amostras": "100"}))
if j3.get("estado") == "fim":
    d3, _ = carrega(j3)
    pastas.append(Path(caminho(j3["arquivo"])).parent)
    ok(np.all(d3["u"] == 0.3) and not (pastas[-1] / "vivos.jsonl").exists() and j3.get("velocidade") is None,
       f"sem mexer: o valor do CONST de sempre ({d3['u'][0]}), sem vivos.jsonl e sem limite de velocidade")
else:
    ok(False, f"a rodada sem movimentos: {j3.get('estado')} {j3.get('erro', '')}")
cmd("SETP", "CONST.1", "const", 0.0)

# 6. com controle em Python (um Ts por chamada): o movimento entra no começo do Ts; o CONST da atuação fica de fora
COD = "def iniciar(p, e):\n    pass\n\n\ndef passo(t, m, p, e):\n    return {'w': 0.5}\n"
r = api("editor/controle", {"controle": dict(BASE, ativo=True, atuacoes=["w"], codigo=COD,
                                             vivos=VIVOS + [{"alvo": "w", "tipo": "chave", "min": 0, "max": 1}])})
ok("ERRO" not in r and any("w" in a and "atua" in a.lower() for a in r.get("avisos", [])),
   f"o painel avisa do controle ao vivo no CONST de uma atuação: {[a for a in r.get('avisos', []) if 'w' in a][:1]}")
j4 = api("editor/rodar", {"dt": "1e-05", "tfim": "0.2", "nome": "vivos_api_ctl", "amostras": "2000", "velocidade": 0.2})
t0 = time.time()
ok([v["alvo"] for v in j4.get("vivos", [])] == ["u", "p"] and any("w" in a for a in j4.get("avisos", [])),
   f"com controle: a atuação w fica de fora dos controles ao vivo, com aviso: {j4.get('vivos')} {j4.get('avisos')}")
time.sleep(0.3)
r = api("editor/vivo", {"alvo": "u", "valor": 1, "rodada": j4.get("inicio")})
j4 = espera(api("editor/rodada"))
ok(j4.get("estado") == "fim" and r.get("valor") == 1.0, f"com controle, a rodada até o fim ({j4.get('estado')} {j4.get('erro', '')}) e o movimento aceito")
if j4.get("estado") == "fim":
    d4, _ = carrega(j4)
    pastas.append(Path(caminho(j4["arquivo"])).parent)
    mv = [json.loads(x) for x in (pastas[-1] / "vivos.jsonl").read_text().splitlines()][1:]
    k = mv[0]["passo"] if mv else -1
    ok(len(mv) == 1 and k % 10 == 0 and d4["u"][-1] == 1.0 and np.all(d4["w"][1:] == 0.5),
       f"o movimento no começo de um Ts (passo {k}, múltiplo de Ts/Δt = 10); a atuação continua com o código (w = 0,5)")
    j5 = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.2", "nome": "vivos_api_ctl_rep", "amostras": "2000",
                                     "vivos_de": j4["arquivo"]}))
    if j5.get("estado") == "fim":
        d5, _ = carrega(j5)
        pastas.append(Path(caminho(j5["arquivo"])).parent)
        ok(all(np.array_equal(d4[x], d5[x], equal_nan=True) for x in d4) and sorted(d4) == sorted(d5),
           "com controle, a repetição também sai igual, número por número")
    else:
        ok(False, f"a repetição com controle: {j5.get('estado')} {j5.get('erro', '')}")

api("editor/controle", {"controle": dict(BASE)})
api("editor/novo", {"modo": "descartar"})
for p_ in pastas:
    shutil.rmtree(p_, ignore_errors=True)
print(f"\n{total - falhas}/{total}")
raise SystemExit(1 if falhas else 0)
