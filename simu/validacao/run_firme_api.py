"""O Run não se perde (instância de teste): o que a revisão de 22/12/2026 achou, cada caso como a pessoa o faria. Os
movimentos repetidos num Run mexem as peças na tela, e o "Virar rodada" grava as posições repetidas; pausado, um movimento já
aparece no lugar novo; duas páginas com relógios diferentes mexem no mesmo controle; com o limite de velocidade, arrastar sem
parar não adianta a simulação nem a deixa parada depois; um bloco que dá erro no meio (a fonte com frequência negativa por um
controle ao vivo) para o Run com a mensagem, em vez de girar parado; um código de controle que imprime um byte qualquer não
impede o fim da rodada; um sinal chamado "bancada" ou "meta" é gravado; a peça com nome que começa por algarismo se repete; o
modo do painel (Rolagem, Mostrador) fica no layout guardado do circuito; a cópia de RV1 é RV2."""
import json, os, shutil, time, urllib.request
from pathlib import Path
import numpy as np
from _servidor import SIMU_URL
RAIZ = Path(__file__).resolve().parents[2]
B = SIMU_URL + "/maisim/simu/"
pastas = []


def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", "X-MaiSim": "1"})
    try:
        return json.loads(urllib.request.urlopen(q, timeout=300).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


falhas, total = 0, 0


def ok(c, t):
    global falhas, total
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c); total += 1


def cmd(op, *a):
    r = api("editor/cmd", {"op": op, "args": list(a)})
    if r.get("erro") or "ERRO" in r:
        ok(False, f"{op} {a}: {r}")
    return r


def ate(cond, seg=20):
    fim = time.time() + seg
    while True:
        j = api("editor/rodada")
        if cond(j) or time.time() > fim:
            return j
        time.sleep(0.03)


def anotada(j):
    p = Path(j["arquivo"]) if os.path.isabs(j.get("arquivo", "")) else RAIZ / j.get("arquivo", "")
    if j.get("arquivo") and p.parent not in pastas:
        pastas.append(p.parent)
    return p


def para():
    api("editor/parar", {})
    j = ate(lambda j: j.get("estado") not in ("rodando", "pausada", "preparando"), 30)
    anotada(j)
    return j


def corre(nome, **k):
    j = api("editor/rodar", dict({"dt": "1e-05", "tfim": "0.05", "nome": nome, "amostras": "1000", "bancada": "1"}, **k))
    if j.get("ERRO"):
        ok(False, f"{nome}: {j}")
    return ate(lambda j: j.get("estado") == "rodando" and (j.get("t") or 0) > 0 or j.get("estado") in ("erro", "fim", "parada"))


valor = lambda j, a: next((v["valor"] for v in j.get("vivos") or [] if v["alvo"] == a), None)
BASE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": [],
        "atraso": {"modo": "logo", "tempo": 0}}


def circuito():
    api("editor/novo", {"modo": "descartar"})
    cmd("CREATE", "CONST.1", 10, 10, "CONST"); cmd("OUTNODE", "CONST.1", 0, "u"); cmd("SETP", "CONST.1", "const", 0.0)
    cmd("CREATE", "INT.1", 20, 10, "INT"); cmd("INNODE", "INT.1", 0, "u"); cmd("OUTNODE", "INT.1", 0, "y"); cmd("SETP", "INT.1", "a1", 1.0)


U = {"alvo": "u", "tipo": "botao", "min": 0, "max": 10}

# 1. repetir num Run: as peças andam junto e o "Virar rodada" grava a posição repetida
circuito()
api("editor/controle", {"controle": dict(BASE, vivos=[U])})
j = corre("firme_rep")
api("editor/vivo", {"alvo": "u", "valor": 8, "rodada": j.get("inicio")})
ate(lambda j: j.get("vivos_n") == 1)
j1 = para()
ok(valor(j1, "u") is not None and j1.get("estado") == "parada", f"um Run com um movimento (u = 8): {j1.get('estado')} {j1.get('erro', '')}")
j = corre("firme_rep2", vivos_de=j1.get("arquivo"))
passo = json.loads((anotada(j1).parent / "vivos.jsonl").read_text().splitlines()[1])["passo"]
j = ate(lambda j: (j.get("t") or 0) > passo * 1e-5 + 0.02)
ok(valor(j, "u") == 8.0, f"repetido num Run, o controle mostra a posição repetida: {valor(j, 'u')} (t = {j.get('t')} s, o movimento em {passo * 1e-5:g} s)")
r = api("editor/virar_rodada", {})
anotada(r.get("rodada") or {})
ok(r.get("posicoes") == [{"alvo": "u", "valor": 8.0}], f"o Virar rodada leva a posição repetida ao circuito: {r.get('posicoes')} {r.get('erro', '')}")
cmd("SETP", "CONST.1", "const", 0.0)

# 2. pausado, o movimento já aparece (a página não volta a peça); 3. duas páginas com relógios diferentes
j = corre("firme_pausa")
rid = j.get("inicio")
api("editor/pausar", {})
ate(lambda j: j.get("estado") == "pausada")
r = api("editor/vivo", {"alvo": "u", "valor": 3, "rodada": rid, "seq": 1000, "quem": "celular"})
j = api("editor/rodada")
ok(j.get("estado") == "pausada" and valor(j, "u") == 3.0, f"pausado, o andamento já mostra o valor novo: {valor(j, 'u')} ({j.get('estado')})")
r = api("editor/vivo", {"alvo": "u", "valor": 5, "rodada": rid, "seq": 10, "quem": "pc"})
ok(r.get("valor") == 5.0 and not r.get("ignorado"), f"outra página, com o relógio atrasado, também mexe: {r}")
r = api("editor/vivo", {"alvo": "u", "valor": 1, "rodada": rid, "seq": 9, "quem": "pc"})
ok(r.get("ignorado") is True and valor(api("editor/rodada"), "u") == 5.0, f"um pedido velho da mesma página não vale: {r}")
api("editor/continuar", {})
j = ate(lambda j: j.get("vivos_n") == 1)
j = para()
mv = [json.loads(x) for x in (anotada(j).parent / "vivos.jsonl").read_text().splitlines()][1:]
ok([m["valor"] for m in mv] == [5.0], f"ao continuar, entra o último valor: {[m['valor'] for m in mv]}")

# 4. o limite de velocidade: uma amostra de 2,5 ms a 0,01 s/s (250 ms de relógio cada); arrastar 3 s não adianta nem trava
j = corre("firme_vel", tfim="1", amostras="400", velocidade="0.01")
rid = j.get("inicio")
time.sleep(1)
t0, r0 = api("editor/rodada")["t"], time.perf_counter()
k = 0
while time.perf_counter() - r0 < 3:
    k += 1
    api("editor/vivo", {"alvo": "u", "valor": k % 10, "rodada": rid, "seq": k})
    time.sleep(0.08)
j = api("editor/rodada")
d, g = j["t"] - t0, time.perf_counter() - r0
ok(0.4 * g * 0.01 <= d <= 1.6 * g * 0.01 + 0.0025, f"arrastando ({k} movimentos em {g:.1f} s), a simulação anda no ritmo pedido: {1e3 * d:.1f} ms (o pedido: {1e3 * g * 0.01:.1f} ms) {j.get('estado')} {j.get('erro') or j.get('erro_pausa') or ''}")
time.sleep(1)
j2 = api("editor/rodada")
ok(j2["t"] > j["t"], f"e segue andando logo depois: {1e3 * j['t']:.1f} → {1e3 * j2['t']:.1f} ms")
para()

# 4b. em câmera muito lenta (uma amostra a cada 2,5 s de relógio), o controle entra logo; e arrastar adianta uma amostra, não mais
j = corre("firme_lenta", tfim="1", amostras="400", velocidade="0.001")
rid, t0 = j.get("inicio"), j.get("t") or 0
j = ate(lambda j: (j.get("t") or 0) > t0)            # uma amostra acabou de sair: a seguinte, daqui a 2,5 s
r0 = time.perf_counter()
api("editor/vivo", {"alvo": "u", "valor": 8, "rodada": rid})
j = ate(lambda j: j.get("vivos_n") == 1)
demora = time.perf_counter() - r0
jl = para()                                            # (a gravação de um movimento só, para o caso de baixo)
j = corre("firme_arrasta", tfim="1", amostras="400", velocidade="0.001")
rid, t0, r0 = j.get("inicio"), j.get("t") or 0, time.perf_counter()
ok(demora < 1.2, f"a 0,001 s/s, o movimento entra em {demora:.2f} s (a amostra leva 2,5 s)")
while time.perf_counter() - r0 < 4:
    api("editor/vivo", {"alvo": "u", "valor": 8, "rodada": rid})
    time.sleep(0.1)
d = (api("editor/rodada").get("t") or 0) - t0
ok(d <= 3 * 0.0025 + 1e-9, f"e arrastar 4 s adianta no máximo uma amostra: {d / 0.0025:.0f} amostras")
para()
# a mão mexe no mesmo bloco de um movimento repetido: no circuito vale a mão (escrita depois), e na página também
p0 = json.loads((anotada(jl).parent / "vivos.jsonl").read_text().splitlines()[1])["passo"]
j = corre("firme_lenta2", tfim="1", amostras="400", velocidade="0.01", vivos_de=jl.get("arquivo"))
j = ate(lambda j: (j.get("t") or 0) >= p0 * 1e-5 - 1e-12)
api("editor/vivo", {"alvo": "u", "valor": 3, "rodada": j.get("inicio")})
j = ate(lambda j: j.get("vivos_n") and j.get("t", 0) > p0 * 1e-5 + 0.004)
ok(valor(j, "u") == 3.0, f"a mão no mesmo bloco de um movimento repetido (8): a página mostra o da mão: {valor(j, 'u')}")
para()

# 5. um bloco que dá erro no meio (a frequência negativa numa fonte de entrada externa): o Run para e diz
api("editor/novo", {"modo": "descartar"})
cmd("CREATE", "SIGNAL.1", 30, 10, "SIGNAL"); cmd("SETP", "SIGNAL.1", "type", 402); cmd("SETP", "SIGNAL.1", "useExternal", 1)
for i, (n, v) in enumerate((("amp", 1.0), ("fr", 50.0), ("dc", 0.0), ("fase", 0.0))):
    cmd("CREATE", f"CONST.{i + 1}", 10, 10 + 6 * i, "CONST"); cmd("OUTNODE", f"CONST.{i + 1}", 0, n); cmd("SETP", f"CONST.{i + 1}", "const", v)
    cmd("INNODE", "SIGNAL.1", i, n)
cmd("OUTNODE", "SIGNAL.1", 0, "s")
for rotulo, ctl in (("sem código", {}), ("com o código", {"ativo": True, "atuacoes": [], "codigo": "def passo(t, m, p, e):\n    return {}\n"})):
    api("editor/controle", {"controle": dict(BASE, vivos=[{"alvo": "fr", "tipo": "botao", "min": -100, "max": 100}], **ctl)})
    j = corre("firme_erro")
    ok(j.get("estado") == "rodando", f"a fonte de entrada externa roda ({rotulo}): {j.get('estado')} {j.get('erro', '')}")
    api("editor/vivo", {"alvo": "fr", "valor": -50, "rodada": j.get("inicio")})
    j = ate(lambda j: j.get("estado") not in ("rodando", "preparando"), 15)
    ok(j.get("estado") == "erro" and "Gecko" in (j.get("erro") or ""), f"a frequência negativa para o Run com a mensagem ({rotulo}): {j.get('estado')} {j.get('erro', '')[:110]}")
    j = para()
    ok(anotada(j).is_file(), f"e o que já andou fica gravado ({rotulo})")

# 6. o código que imprime um byte que não é texto; os sinais "bancada" e "meta"
circuito()
cmd("OUTNODE", "CONST.1", 0, "bancada"); cmd("INNODE", "INT.1", 0, "bancada"); cmd("OUTNODE", "INT.1", 0, "meta")
COD = "import os\n\n\ndef iniciar(p, e):\n    os.write(1, b'\\xff\\xfe byte\\n')\n\n\ndef passo(t, m, p, e):\n    scope('meta', t)\n    scope('file', 2 * t)\n    return {}\n"
api("editor/controle", {"controle": dict(BASE, ativo=True, codigo=COD)})
j = corre("firme_byte")
ok(j.get("estado") == "rodando", f"o Run com o código que imprime um byte qualquer: {j.get('estado')} {str(j.get('erro', ''))[:200]}")
time.sleep(0.5)
j = para()
arq = anotada(j)
z = np.load(arq) if arq.is_file() else None
ok(j.get("estado") == "parada" and z is not None, f"o Parar encerra e grava: {j.get('estado')} {str(j.get('erro', ''))[:200]}")
nomes = sorted(z.files) if z is not None else []
ok("bancada_" in nomes and "meta_" in nomes and any(n.startswith("ctrl_meta") or n.startswith("meta__") for n in nomes) and "t" in nomes,
   f"os sinais com o nome de uma chave da gravação ganham outro nome: {nomes}")

# 7. a peça cujo nome começa por algarismo se mexe e se repete; a cópia de RV1 é RV2
api("editor/novo", {"modo": "descartar"})
r = api("editor/ci", {"acao": "inserir", "id": "CHAVE", "x": 12, "y": 10, "folha": "0"})
nome = next(e["nome"] for e in r["folhas"]["0"]["elementos"] if e.get("ci") == "CHAVE")
cmd("CREATE", "U.1", 6, 16, "U"); cmd("SETP", "U.1", "type", 401); cmd("SETP", "U.1", "uDC", 5.0); cmd("INNODE", "U.1", 0, "v"); cmd("OUTNODE", "U.1", 0, "g")
cmd("CREATE", "R.1", 24, 16, "R"); cmd("SETP", "R.1", "R", 100.0); cmd("INNODE", "R.1", 0, "a"); cmd("OUTNODE", "R.1", 0, "g")
cmd("INNODE", nome, 0, "v"); cmd("INNODE", nome, 1, "a")
cmd("CREATE", "VOLT.1", 40, 10, "VOLT"); cmd("OUTNODE", "VOLT.1", 0, "vr"); api("editor/mede", {"nome": "VOLT.1", "tipo": "V", "no1": "a", "no2": "g"})
r = api("editor/cmd", {"op": "RENAME", "args": [nome, "24V"]})
ok("ERRO" not in r and any(e["nome"] == "24V" for e in r.get("folhas", {}).get("0", {}).get("elementos", [])), f"a chave se chama 24V: {r.get('erro', '')}")
j = corre("firme_24v")
alvo = next((v["alvo"] for v in j.get("vivos") or []), None)
api("editor/vivo", {"alvo": alvo, "valor": 1, "rodada": j.get("inicio")})
ate(lambda j: j.get("vivos_n") == 1)
j = para()
j2 = corre("firme_24v2", vivos_de=j.get("arquivo"))
ok(alvo == "_24V" and not j2.get("ERRO") and j2.get("estado") == "rodando", f"a peça 24V ({alvo}) repete os movimentos: {j2.get('estado')} {j2.get('erro', '')}")
para()
r = api("editor/ci", {"acao": "inserir", "id": "RVAR", "x": 12, "y": 30, "folha": "0"})
rv = next(e["nome"] for e in r["folhas"]["0"]["elementos"] if e.get("ci") == "RVAR")
api("editor/copiar", {"nomes": [rv], "fios": [], "folha": "0"})
r = api("editor/colar", {"x": 40, "y": 30, "folha": "0"})
rvs = sorted(e["nome"] for e in r.get("folhas", {}).get("0", {}).get("elementos", []) if e.get("ci") == "RVAR")
ok(rvs == ["RV1", "RV2"], f"a cópia de RV1 é RV2: {rvs} {r.get('erro', '')}")

# 8. o modo do painel no layout guardado do circuito
r = api("editor/salvar", {"nome": "firme_layout", "pasta": "circuitos", "sobrescrever": True})
modelo = r.get("aberto") or r.get("arquivo") or api("editor/aberto").get("aberto") or ""
lay = {"itens": [{"titulo": "a", "sinais": ["vr"], "banc": "rolagem", "med": {"aberto": True, "tg": 12.5}}, {"titulo": "b", "sinais": ["vr"], "banc": "mostrador"},
                 {"titulo": "c", "sinais": ["vr"], "banc": "outra"}]}
r1 = api("scope/padrao", {"modelo": modelo, "layout": lay})
r2 = api(f"scope/padrao?modelo={urllib.request.quote(modelo)}")
its = (r2.get("layout") or {}).get("itens", [])
ok([x.get("banc") for x in its] == ["rolagem", "mostrador", None] and its[0].get("med", {}).get("tg") == 12.5,
   f"o layout do circuito guarda Rolagem, Mostrador e o instante do Medir: {[x.get('banc') for x in its]} {r1.get('erro', '')} {modelo}")

api("editor/controle", {"controle": dict(BASE)})
api("editor/novo", {"modo": "descartar"})
if modelo:
    api("editor/apagar_arquivo", {"arq": modelo})
for p_ in pastas:
    shutil.rmtree(p_, ignore_errors=True)
print(f"\n{total - falhas}/{total}")
raise SystemExit(1 if falhas else 0)
