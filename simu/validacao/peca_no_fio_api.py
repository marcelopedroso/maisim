"""A peça posta em cima de um fio (instância de teste 7201), achado de Marcelo em 24/12: um resistor de 1 kΩ em série media
corrente zero, porque o fio continuava inteiro por baixo dele e ligava um terminal ao outro. Confere, com 12 V e 10 Ω: a peça
girada em cima do fio, a movida para cima dele e o fio passado por cima da peça ficam em série (0,6 A nas duas), com um passo
só do desfazer; o nome do nó fica de um lado só; a que já estava em curto num arquivo é marcada, com a causa, e o
/editor/separar a tira de lá (também depois de uma rodada, que escreve o nome em todos os bornes, e depois de salvar e abrir de
novo); e o que não é "o fio debaixo dela" não é cortado: a volta por fora, outra ligação no meio, a peça desativada, o cruzamento."""
import gzip, json, time, urllib.request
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
def certo(r, o=""):
    assert "ERRO" not in r, (o, r); return r
def cmd(op, *a): return certo(api("editor/cmd", {"op": op, "args": list(a)}), (op, a))
def fio(*pts, rot="", folha="0"): return certo(api("editor/fio", {"acao": "novo", "cantos": [list(p) for p in pts], "dom": "LK", "rotulo": rot, "folhas": [folha]}), pts)
def folha(f="0"): return api("editor/estado")["folhas"][f]
def el(nome, f="0"): return next(e for e in folha(f)["elementos"] if e["nome"] == nome)
def deitada(nome):
    e = el(nome); return e["terminais"][0]["y"] == e["terminais"][1]["y"]
def deita(nome):
    r = {}
    while not deitada(nome): r = cmd("ROTATE", nome)
    return r
def curtos(f="0"): return folha(f).get("curtos") or {}
def fios(): return sorted((tuple(w["pts"][0]), tuple(w["pts"][-1]), w["rotulo"]) for w in folha()["fios"])
def amp(nome, de, y):
    cmd("CREATE", nome, 34, y, "AMP"); cmd("OUTNODE", nome, 0, "i_" + de.replace(".", "")); certo(api("editor/mede", {"nome": nome, "tipo": "I", "componente": de}))
def roda(casas=3):
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "1e-3", "nome": "peca_no_fio", "amostras": "100"})
    while j.get("estado") in ("preparando", "rodando", "pausada"): time.sleep(0.2); j = api("editor/rodada")
    if j.get("estado") != "fim": return {"erro": j.get("erro") or j.get("estado")}
    z = np.load(j["arquivo"]); return {k: abs(round(float(z[k][-1]), casas)) for k in z.files if k.startswith("i_")}   # (o sinal é o do lado para onde a peça foi girada)
def malha(rot="", fecha=True):
    """U.1 (12 V) à esquerda e R.1 (10 Ω) à direita; o fio de cima em y = 6, de x = 4 a x = 24, e o de baixo em y = 16."""
    certo(api("editor/novo", {"modo": "descartar"}))
    cmd("CREATE", "U.1", 4, 11, "U"); cmd("SETP", "U.1", "type", 401); cmd("SETP", "U.1", "uDC", 12); cmd("CREATE", "R.1", 24, 11, "R"); cmd("SETP", "R.1", "R", 10)
    if fecha: fio((4, 9), (4, 6), (24, 6), (24, 9), rot=rot)
    fio((4, 13), (4, 16), (24, 16), (24, 13)); amp("AMP.1", "R.1", 6)
def segunda(x=14, y=6, nome="R.2"): r = cmd("CREATE", nome, x, y, "R"); cmd("SETP", nome, "R", 10); return r
SERIE = {"i_R1": 0.6, "i_R2": 0.6}

# 1. a peça girada em cima do fio
malha(); segunda(); amp("AMP.2", "R.2", 10); antes = fios(); r = deita("R.2")
ok([c["nome"] for c in r.get("cortados") or []] == ["R.2"] and not curtos() and ((4, 9), (12, 6), "") in fios() and ((16, 6), (24, 9), "") in fios(), f"girada em cima do fio: ele é cortado ali ({fios()})")
v = roda(); ok(v == SERIE, f"e as duas ficam em série: {v}")
certo(api("editor/desfazer", {})); ok(fios() == antes and not deitada("R.2"), "um Ctrl+Z desfaz o giro e o corte")
deita("R.2"); r = cmd("ROTATE", "R.2"); v = roda(); ok(fios() == antes and r.get("refeitos") == ["R.2"] and v["i_R1"] == 1.2, f"girada duas vezes (de pé de novo): o fio volta a ficar inteiro ({v})")
antes = fios(); deita("R.2"); r = cmd("MOVE", "R.2", 18, 6); ok(((4, 9), (16, 6), "") in fios() and len(fios()) == len(antes) + 1 and not curtos(), f"arrastada ao longo do fio: um corte só, no lugar novo ({fios()})")

# 2. a movida, e o fio passado por cima dela
malha(); segunda(14, 26); amp("AMP.2", "R.2", 10); deita("R.2"); ok(not curtos(), "longe do fio: nada")
r = cmd("MOVE", "R.2", 14, 6); v = roda(); ok(r.get("cortados") and v == SERIE, f"movida para cima do fio: em série ({v})")
malha(); segunda(14, 26); amp("AMP.2", "R.2", 10); deita("R.2"); r = certo(api("editor/grupo", {"acao": "mover", "nomes": ["R.2"], "fios": [], "dx": 0, "dy": -20, "folha": "0"})); v = roda()
ok(r.get("cortados") and v == SERIE, f"arrastada com a seleção: em série ({v})")
malha(fecha=False); segunda(); amp("AMP.2", "R.2", 10); deita("R.2"); r = fio((4, 9), (4, 6), (24, 6), (24, 9)); v = roda()
ok(r.get("cortados") and v == SERIE, f"o fio passado por cima da peça: em série ({v})")

# 3. o nome do nó: nomes iguais ligam, então ele fica de um lado só, o do começo do fio (onde o desenho o escreve)
malha(rot="vin"); segunda(); amp("AMP.2", "R.2", 10); r = deita("R.2"); v = roda()
ok(v == SERIE and [w[2] for w in fios() if w[0][1] < 16 and w[1][1] < 16] .count("vin") == 1 and ((4, 9), (12, 6), "vin") in fios() and r["cortados"][0]["no"] == "vin", f"o fio com nome: ele fica do lado do começo do fio ({v}; {fios()})")

# 4. o que já estava em curto num arquivo (feito antes deste conserto): marcado, com a causa; o separar resolve
def velho(rot):
    """O circuito em curto, como um arquivo de antes: a peça já deitada, e o fio inteiro devolvido por baixo no texto do arquivo."""
    import re
    malha(rot=rot); segunda(); amp("AMP.2", "R.2", 10); deita("R.2"); arq = Path(certo(api("editor/salvar", {"nome": "peca_no_fio", "pasta": "circuitos", "sobrescrever": True}))["salvo"])
    b = arq.read_bytes(); t = (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b).decode()
    achou = [m for m in re.finditer(r"\nverbindungLK\s+\(\d+\)\n<Verbindung>\n.*?<\\Verbindung>", t, re.S) if re.search(r"\nx\[\] 4 4 4 4 5 .*\ny\[\] 9 8 7 6 6 ", m.group(0))]
    assert len(achou) == 1, len(achou)
    m = achou[0]; xs = " ".join(map(str, [4] * 3 + list(range(4, 25)) + [24] * 3)); ys = " ".join(map(str, [9, 8, 7] + [6] * 21 + [7, 8, 9]))
    novo = re.sub(r"\ny\[\] [^\n]*", f"\ny[] {ys} ", re.sub(r"\nx\[\] [^\n]*", f"\nx[] {xs} ", m.group(0)))
    t = t[:m.start()] + novo + t[m.end():]; arq.write_bytes(gzip.compress(t.encode()) if b[:2] == b"\x1f\x8b" else t.encode())
    certo(api("editor/novo", {"modo": "descartar"})); return certo(api("editor/abrir", {"arq": str(arq), "modo": "descartar"})), arq
r, ARQ = velho("vin"); c = curtos().get("R.2") or {}
ok(set(curtos()) == {"R.2"} and c["causa"] == "fio" and c["corta"] and c["no"] == "vin", f"aberto de um arquivo: marcada, com a causa ({c})")
v = roda(); ok(v == {"i_R1": 1.2, "i_R2": 0.0}, f"em curto, ela mede zero ({v})")
r = certo(api("editor/separar", {"nome": "R.2"})); v = roda(); ok(not curtos() and v == SERIE, f"separada, também depois de uma rodada: {v}")
certo(api("editor/desfazer", {})); ok("R.2" in curtos(), "o desfazer volta ao curto")
r = cmd("SETP", "R.2", "R", 20); ok("R.2" in curtos() and not r.get("cortados"), "mudar um valor não corta o fio do que já estava em curto")

# 5. só o nome igual nos dois terminais
malha(fecha=False); segunda(); deita("R.2"); fio((4, 9), (4, 6), (12, 6), rot="a"); fio((16, 6), (24, 6), (24, 9), rot="a"); amp("AMP.2", "R.2", 10); c = curtos().get("R.2") or {}
ok(c.get("causa") == "nome" and c.get("no") == "a" and c.get("corta"), f"ligada só pelo nome: a causa é o nome ({c})")
certo(api("editor/separar", {"nome": "R.2"})); v = roda(); ok(not curtos() and v == SERIE, f"separada: {v}")

# 6. o que não é cortado
malha(); segunda(14, 26); deita("R.2"); r = fio((12, 26), (12, 30), (16, 30), (16, 26)); c = curtos().get("R.2") or {}
ok(not r.get("cortados") and c.get("causa") == "fio" and c.get("corta") is False, f"um fio que dá a volta por fora: marcada, sem corte ({c})")
r = api("editor/separar", {"nome": "R.2"}); ok(r.get("ERRO") == 409 and "R.2" in r.get("erro", "") and "R.2" in curtos(), f"e o separar recusa, sem mexer ({r.get('erro')})")
malha(); fio((14, 6), (14, 2)); segunda(); antes = fios(); r = deita("R.2")
ok(not r.get("cortados") and fios() == antes and (curtos().get("R.2") or {}).get("corta") is False, "outro fio chega no meio do trecho: não corta, só marca")
malha(fecha=False); segunda(); deita("R.2"); cmd("SETP", "R.2", "enabled", 0); r = fio((4, 9), (4, 6), (24, 6), (24, 9)); ok(not r.get("cortados") and not curtos(), "a peça desativada fica como está")
malha(); segunda(14, 26); deita("R.2"); fio((14, 24), (14, 28)); ok(not curtos() and ((14, 24), (14, 28), "") in fios(), "um fio que só cruza a peça: nada")

# 7. dentro de um subcircuito
malha(); cmd("CREATE", "SUBCIRCUIT.1", 40, 20, "SUBCIRCUIT"); uid = next(e["uid"] for e in folha()["elementos"] if e["nome"] == "SUBCIRCUIT.1")
cmd("CREATE", "SUBCIRCUIT.1#R.5", 20, 10, "R"); fio((10, 10), (30, 10), rot="x", folha=uid)
r = {}
for _ in range(4):
    e = el("R.5", uid)
    if e["terminais"][0]["y"] == e["terminais"][1]["y"]: break
    r = cmd("ROTATE", "SUBCIRCUIT.1#R.5")
fs = sorted((tuple(w["pts"][0]), tuple(w["pts"][-1]), w["rotulo"]) for w in folha(uid)["fios"])
ok(r.get("cortados") and not curtos(uid) and fs == [((10, 10), (18, 10), "x"), ((22, 10), (30, 10), "")], f"dentro de um subcircuito também ({fs})")

# 7b. um bloco de dois terminais (10 Ω por dentro) que já estava em curto, com o nome do nó nos dois lados: separado pelo botão e arrastado
# em seguida, segue em série; tirado dali, não volta a ficar em curto pelo nome (o Gecko refaz os bornes pelos terminais de dentro)
malha(rot="vin"); cmd("CREATE", "SUBCIRCUIT.1", 12, 30, "SUBCIRCUIT"); uid = el("SUBCIRCUIT.1")["uid"]
cmd("CREATE", "SUBCIRCUIT.1#CIRCUIT_TERMINAL.1", 1, 9, "CIRCUIT_TERMINAL"); cmd("CREATE", "SUBCIRCUIT.1#CIRCUIT_TERMINAL.2", 49, 9, "CIRCUIT_TERMINAL")
cmd("CREATE", "SUBCIRCUIT.1#R.5", 20, 20, "R"); cmd("SETP", "SUBCIRCUIT.1#R.5", "R", 10)
ti, tr_ = ((el(f"CIRCUIT_TERMINAL.{k}", uid)["x"], el(f"CIRCUIT_TERMINAL.{k}", uid)["y"]) for k in (1, 2)); fio(ti, (20, ti[1]), (20, 18), folha=uid); fio((20, 22), (20, 30), (tr_[0], 30), tr_, folha=uid)
b2 = el("SUBCIRCUIT.1"); dy = 6 - b2["terminais"][0]["y"]; assert b2["terminais"][0]["y"] == b2["terminais"][1]["y"], b2["terminais"]
cmd("SETP", "SUBCIRCUIT.1", "enabled", 0); cmd("MOVE", "SUBCIRCUIT.1", b2["x"], b2["y"] + dy); cmd("SETP", "SUBCIRCUIT.1", "enabled", 1); [cmd("INNODE", "SUBCIRCUIT.1", k, "vin") for k in (0, 1)]
s2 = Path(certo(api("editor/salvar", {"nome": "peca_no_fio_bloco", "pasta": "circuitos", "sobrescrever": True}))["salvo"]); vs = []
for dx, y2 in ((3, b2["y"] + dy), (0, 40)):
    certo(api("editor/novo", {"modo": "descartar"})); certo(api("editor/abrir", {"arq": str(s2), "modo": "descartar"})); c0 = curtos()
    certo(api("editor/separar", {"nome": "SUBCIRCUIT.1"})); r = cmd("MOVE", "SUBCIRCUIT.1", b2["x"] + dx, y2); vs.append((set(c0), r.get("refeitos"), curtos(), roda()["i_R1"]))
ok(vs == [({"SUBCIRCUIT.1"}, ["SUBCIRCUIT.1"], {}, 0.6), ({"SUBCIRCUIT.1"}, ["SUBCIRCUIT.1"], {}, 1.2)], f"um bloco de dois terminais, separado e arrastado: em série; tirado dali: fora do curto ({vs})")

# 8. com a simulação andando, o separar recusa
r, ARQ = velho("vin"); certo(api("editor/rodar", {"dt": "1e-8", "tfim": "1", "nome": "peca_no_fio", "amostras": "100"})); r = api("editor/separar", {"nome": "R.2"}); certo(api("editor/parar", {}))
while api("editor/rodada").get("estado") in ("preparando", "rodando", "pausada"): time.sleep(0.2)
ok(r.get("ERRO") == 409 and "R.2" in curtos(), f"com a simulação andando: recusado ({r.get('erro')})")

# 9. o circuito do Marcelo, como estava salvo: 5 V, 4,25 kΩ, o LED (aqui 100 Ω) e o R.1 (1 kΩ) deitado no fio de volta, que passa por
# baixo dele e segue dos dois lados, com os nomes de uma rodada; o caminho é a marca e o botão, e depois salvar, abrir e rodar de novo
def deitado(nome, x, y, ohm): cmd("CREATE", nome, x, y, "R"); cmd("SETP", nome, "R", ohm); deita(nome)
certo(api("editor/novo", {"modo": "descartar"}))
cmd("CREATE", "U.1", 10, 19, "U"); cmd("SETP", "U.1", "type", 401); cmd("SETP", "U.1", "uDC", 5); deitado("R.2", 27, 15, 4250); deitado("R.3", 34, 15, 100); deitado("R.1", 60, 40, 1000)
fio((10, 17), (10, 15), (25, 15), rot="3"); fio((29, 15), (32, 15), rot="1"); fio((36, 15), (41, 15), (41, 21), (10, 21), rot="2"); amp("AMP.1", "R.1", 30); amp("AMP.2", "U.1", 34)
s1 = Path(certo(api("editor/salvar", {"nome": "peca_no_fio_serie", "pasta": "circuitos", "sobrescrever": True}))["salvo"]); b = s1.read_bytes(); t = (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b).decode()
i = t.index("\nidStringDialog R.1\n"); i, f = t.rindex("\n<ElementLK>", 0, i), t.index("\n<\\ElementLK>", i); el1 = t[i:f]; assert "\nx 60\n" in el1 and "\ny 40\n" in el1, el1[:400]
t = t[:i] + el1.replace("\nx 60\n", "\nx 36\n").replace("\ny 40\n", "\ny 21\n") + t[f:]; s1.write_bytes(gzip.compress(t.encode()) if b[:2] == b"\x1f\x8b" else t.encode())
abre1 = lambda: (certo(api("editor/novo", {"modo": "descartar"})), certo(api("editor/abrir", {"arq": str(s1), "modo": "descartar"})))
abre1(); c = curtos(); v = roda(7)
ok(set(c) == {"R.1"} and c["R.1"]["causa"] == "fio" and c["R.1"]["corta"] and v == {"i_R1": 0.0, "i_U1": round(5 / 4350, 7)}, f"em série no desenho e em curto no arquivo: só ela marcada, com a corrente em zero ({c}, {v})")
r = certo(api("editor/separar", {"nome": "R.1"})); v = roda(7); certo_ = {"i_R1": round(5 / 5350, 7), "i_U1": round(5 / 5350, 7)}
ok(r.get("cortados") and not curtos() and v == certo_, f"o botão: a corrente dela é a da fonte ({v})")
antes = fios(); certo(api("editor/salvar", {"nome": "peca_no_fio_serie", "pasta": "circuitos", "sobrescrever": True})); abre1(); c, v, v2 = curtos(), roda(7), roda(7)
ok(not c and [w[:2] for w in fios()] == [w[:2] for w in antes] and v == v2 == certo_ and not curtos(), f"salvo, aberto de novo e rodado duas vezes: segue em série ({v}, {v2})")

certo(api("editor/novo", {"modo": "descartar"}))
api("editor/apagar_arquivo", {"arq": str(s1), "de_vez": True})
api("editor/apagar_arquivo", {"arq": str(s2), "de_vez": True})
api("editor/apagar_arquivo", {"arq": str(ARQ), "de_vez": True})
print("todos OK" if not falhas else f"{falhas} falha(s)")
raise SystemExit(1 if falhas else 0)
