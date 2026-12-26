"""O potenciômetro (instância de teste; a F3 dos controles ao vivo, ~/maisim-workspace/PLANO_CONTROLES_AO_VIVO.md):
o CI POT da paleta (1 A, 2 W, 3 B), duas chaves S sempre ligadas com rON = R·k e R·(1 − k). Confere: o catálogo; o R e a
posição pelas propriedades (POST /editor/pot), com os erros e o desfazer; o divisor de tensão no circuito; o controle ao vivo
que gira o cursor com a rodada andando (as duas metades no mesmo passo, a posição no degrau de 0,5 %), anotado em vivos.jsonl;
no fim a posição volta à de antes; repetir dá o mesmo .npz; com controle em Python (um Ts por chamada) o movimento entra no
começo do Ts e, repetindo os movimentos de uma rodada sem controle, no passo exato de antes (o Ts com o movimento no meio vai
pelo caminho de antes). E o que fica travado com a rodada andando (Marcelo, 20/12: "poucas coisas serão interativas"): as
propriedades do potenciômetro e mudar um C pelo editor; um movimento gravado num alvo que não é CONST nem potenciômetro é recusado."""
import json, os, shutil, time, urllib.request
from pathlib import Path
import numpy as np
from _servidor import SIMU_URL
RAIZ = Path(__file__).resolve().parents[2]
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


def espera(j):
    while j.get("estado") in ("rodando", "pausada", "preparando"):
        time.sleep(0.1)
        j = api("editor/rodada")
    return j


def carrega(j):
    arq = j["arquivo"]
    z = np.load(arq if os.path.isabs(arq) else RAIZ / arq)
    return {k: z[k] for k in z.files if k != "meta"}, json.loads(str(z["meta"]))


def pasta_de(j):
    arq = j["arquivo"]
    return Path(arq if os.path.isabs(arq) else RAIZ / arq).parent


def movimentos(pasta):
    return [json.loads(x) for x in (pasta / "vivos.jsonl").read_text().splitlines()][1:]


pastas = []
BASE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": [],
        "atraso": {"modo": "logo", "tempo": 0}}
VCC = 10.0
api("editor/novo", {"modo": "descartar"})
api("editor/controle", {"controle": dict(BASE)})
try:
    # 1. o catálogo e as propriedades
    c = {x["id"]: x for x in api("ci") if not x.get("erro")}.get("POT", {})
    ok(c.get("pinos") == {"A": 1, "W": 2, "B": 3} and sorted(c.get("terminais", [])) == ["A", "B", "W"],
       f"/ci: o POT com os pinos A 1, W 2, B 3 iguais aos terminais de dentro ({c.get('pinos')})")
    r = api("editor/ci", {"acao": "inserir", "id": "POT", "x": 20, "y": 10, "folha": "0"})
    u = r.get("inserido")
    ok(u == "POT1", f"o potenciômetro entra como POT1: {u} {r.get('erro', '')}")
    ok(api(f"editor/pot?nome={u}&folha=0") == {"R": 10e3, "pos": 50.0}, "montado com 10 kΩ e o cursor no meio")
    r = api("editor/pot", {"nome": u, "folha": "0", "R": 1e3, "pos": 25.3})
    ok(r.get("pot") == {"R": 1e3, "pos": 25.5}, f"R = 1 kΩ e a posição no degrau de 0,5 % (25,3 → 25,5): {r.get('pot')}")
    for corpo, porque in (({"pos": 101}, "posição acima de 100 %"), ({"pos": -1}, "posição negativa"), ({"R": 0}, "R = 0"),
                          ({"R": "x"}, "R que não é número"), ({"R": float("inf")}, "R infinito")):
        r = api("editor/pot", dict(corpo, nome=u, folha="0"))
        ok(r.get("ERRO") == 409 and r.get("erro"), f"recusado ({porque}): {r.get('erro')!r}")
    r = api("editor/pot", {"nome": "NADA", "folha": "0", "pos": 10})
    ok(r.get("ERRO") == 409 and "NADA" in r.get("erro", ""), f"um bloco que não é potenciômetro: {r.get('erro')!r}")
    api("editor/desfazer", {})
    ok(api(f"editor/pot?nome={u}&folha=0") == {"R": 10e3, "pos": 50.0}, "desfazer volta o R e a posição de antes")
    pontas = [api("editor/pot", {"nome": u, "folha": "0", "R": 1e3, "pos": x}).get("pot") for x in (100, 0)]
    ok(pontas == [{"R": 1e3, "pos": 100.0}, {"R": 1e3, "pos": 0.0}], f"nas pontas (a metade no mínimo de 1 mΩ não soma no R): {pontas}")
    r = api("editor/pot", {"nome": u, "folha": "0", "R": 0.5})
    ok(r.get("ERRO") == 409 and "1 a 1e+09" in r.get("erro", ""), f"R abaixo de 1 Ω recusado: {r.get('erro')!r}")
    api("editor/pot", {"nome": u, "folha": "0", "R": 1e3, "pos": 25})

    # 2. o divisor: 10 V no A, B no terra, voltímetro no W
    for k, t in enumerate({e["nome"]: e for e in api("editor/estado")["folhas"]["0"]["elementos"]}[u]["terminais"]):
        cmd("INNODE", u, k, {"A": "a", "W": "w", "B": "gnd"}[t["interno"]])
    cmd("CREATE", "U.1", 4, 30, "U")
    for k, v in (("type", 401), ("uDC", VCC)):
        cmd("SETP", "U.1", k, v)
    cmd("INNODE", "U.1", 0, "a"); cmd("OUTNODE", "U.1", 0, "gnd")
    cmd("CREATE", "C.1", 12, 30, "C"); cmd("SETP", "C.1", "C", 1e-9); cmd("INNODE", "C.1", 0, "w"); cmd("OUTNODE", "C.1", 0, "gnd")
    cmd("CREATE", "VOLT.1", 30, 40, "VOLT"); cmd("OUTNODE", "VOLT.1", 0, "v_w")
    api("editor/mede", {"nome": "VOLT.1", "tipo": "V", "no1": "w", "no2": "gnd"})
    cmd("CREATE", "CONST.1", 10, 50, "CONST"); cmd("OUTNODE", "CONST.1", 0, "k_ref"); cmd("SETP", "CONST.1", "const", 0.0)
    painel = api("editor/controle")
    ok(painel.get("pots") == ["POT1"] and [a["nome"] for a in painel.get("atuadores", [])] == ["k_ref"],
       f"o painel Controle: o potenciômetro como alvo ao vivo ({painel.get('pots')}); atuadores só k_ref ({[a['nome'] for a in painel.get('atuadores', [])]})")
    j = espera(api("editor/rodar", {"dt": "1e-06", "tfim": "2e-4", "nome": "pot_divisor", "amostras": "200"}))
    if j.get("estado") == "fim":
        d, _ = carrega(j); pastas.append(pasta_de(j))
        vw = float(d["v_w"][-1])
        ok(abs(vw - VCC * 0.75) < 1e-3, f"o divisor: com o cursor em 25 %, V_W = {vw:.5f} V (10 · 0,75 = 7,5)")
    else:
        ok(False, f"a rodada do divisor: {j.get('estado')} {j.get('erro', '')}")

    # 3. o controle ao vivo gira o cursor com a rodada andando
    VIVO = {"alvo": "POT1", "tipo": "botao", "min": 0, "max": 100, "passo": 0.5, "unidade": "%"}
    r = api("editor/controle", {"controle": dict(BASE, vivos=[VIVO])})
    ok("ERRO" not in r and r["controle"]["vivos"] == [dict(VIVO, min=0.0, max=100.0)] and not any("POT1" in a for a in r.get("avisos", [])),
       f"o controle ao vivo do potenciômetro guardado, sem aviso: {r.get('controle', {}).get('vivos')} {r.get('avisos')}")
    j = api("editor/rodar", {"dt": "1e-05", "tfim": "0.2", "nome": "pot_vivo", "amostras": "2000", "velocidade": "0.2"})
    t0 = time.time()
    ok(j.get("estado") == "rodando" and [(v["alvo"], v["valor"], v.get("unidade")) for v in j.get("vivos", [])] == [("POT1", 25.0, "%")],
       f"a rodada começa com o cursor onde estava (25 %): {j.get('vivos')}")
    rid = j.get("inicio")
    bloq = api("editor/pot", {"nome": u, "folha": "0", "pos": 90})
    ok(bloq.get("ERRO") == 409, f"com a rodada andando, as propriedades do potenciômetro ficam travadas: {bloq.get('erro')!r}")
    bloq = api("editor/cmd", {"op": "SETP", "args": ["C.1", "C", 1e-6]})
    ok(bloq.get("ERRO") == 409, f"e mudar um C pelo editor também: {bloq.get('erro')!r}")
    time.sleep(max(0.0, t0 + 0.3 - time.time()))
    r1 = api("editor/vivo", {"alvo": "POT1", "valor": 80, "rodada": rid, "seq": 1})
    time.sleep(max(0.0, t0 + 0.6 - time.time()))
    r2 = api("editor/vivo", {"alvo": "POT1", "valor": 33.3, "rodada": rid, "seq": 2})
    r3 = api("editor/vivo", {"alvo": "POT1", "valor": 150, "rodada": rid, "seq": 3})
    ok(r1.get("valor") == 80.0 and r2.get("valor") == 33.5 and r3.get("valor") == 100.0,
       f"os valores no degrau e na faixa (80; 33,3 → 33,5; 150 → 100): {r1.get('valor')} {r2.get('valor')} {r3.get('valor')}")
    time.sleep(max(0.0, t0 + 0.9 - time.time()))
    api("editor/vivo", {"alvo": "POT1", "valor": 60, "rodada": rid, "seq": 4})
    j = espera(api("editor/rodada"))
    ok(j.get("estado") == "fim", f"a rodada até o fim ({j.get('estado')} {j.get('erro', '')})")
    ok(api(f"editor/pot?nome={u}&folha=0") == {"R": 1e3, "pos": 25.0}, "depois da rodada, o cursor volta aos 25 % de antes")
    if j.get("estado") == "fim":
        d1, meta1 = carrega(j); p1 = pasta_de(j); pastas.append(p1)
        mv = movimentos(p1)
        ok([(m["alvo"], m["valor"]) for m in mv][-1] == ("POT1", 60.0) and all(m["alvo"] == "POT1" for m in mv) and len(mv) >= 2,
           f"vivos.jsonl: os movimentos do cursor ({[(m['passo'], m['valor']) for m in mv]})")
        t, vw = d1["t"], d1["v_w"]
        certo = True
        for a, b in zip(mv, mv[1:] + [None]):
            ta, tb = a["passo"] * 1e-5, (b["passo"] * 1e-5 if b else t[-1] + 1)
            m = (t > ta + 2e-4) & (t < tb - 1e-5)
            if m.any() and float(np.abs(vw[m] - VCC * (1 - a["valor"] / 100)).max()) > 1e-3:
                certo = False
        m0 = (t > 1e-5) & (t < mv[0]["passo"] * 1e-5 - 1e-5)     # (a amostra de t = 0 é antes do 1º passo)
        ok(certo and float(np.abs(vw[m0] - 7.5).max()) < 1e-3,
           f"o W segue o cursor: 7,5 V antes do 1º movimento e 10·(1 − k) depois de cada um (fim: {vw[-1]:.4f} V)")
        # 4. repetir: os mesmos movimentos nos mesmos passos → o mesmo .npz
        j2 = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.2", "nome": "pot_vivo_rep", "amostras": "2000", "vivos_de": j["arquivo"]}))
        if j2.get("estado") == "fim":
            d2, _ = carrega(j2); pastas.append(pasta_de(j2))
            ok(sorted(d1) == sorted(d2) and all(np.array_equal(d1[k], d2[k], equal_nan=True) for k in d1),
               "repetir os movimentos dá o mesmo .npz, número por número")
        else:
            ok(False, f"a repetição: {j2.get('estado')} {j2.get('erro', '')}")
        # 5. com controle em Python (um Ts de 10 passos por chamada), movimentos no meio de um Ts (os de cima, 3 passos depois:
        # um vivos.jsonl feito aqui) entram no passo exato (aquele Ts vai pelo caminho de antes): o W igual ao da rodada sem
        # controle com os mesmos movimentos
        desl = p1.parent / (p1.name + "_desl"); desl.mkdir(exist_ok=True); pastas.append(desl)
        linhas = (p1 / "vivos.jsonl").read_text().splitlines()
        (desl / "vivos.jsonl").write_text("\n".join([linhas[0]] + [json.dumps(dict(json.loads(x), passo=json.loads(x)["passo"] + 3)) for x in linhas[1:]]) + "\n")
        j5 = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.2", "nome": "pot_desl", "amostras": "2000", "vivos_de": str(desl)}))
        COD = "def iniciar(p, e):\n    pass\n\n\ndef passo(t, m, p, e):\n    return {'k_ref': 1.0}\n"
        api("editor/controle", {"controle": dict(BASE, ativo=True, atuacoes=["k_ref"], codigo=COD, vivos=[VIVO])})
        j3 = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.2", "nome": "pot_desl_ctl", "amostras": "2000", "vivos_de": str(desl)}))
        if j5.get("estado") == "fim" and j3.get("estado") == "fim":
            d5, _ = carrega(j5); pastas.append(pasta_de(j5))
            d3, _ = carrega(j3); pastas.append(pasta_de(j3))
            mv3 = movimentos(pastas[-1])
            ok(np.array_equal(d5["v_w"], d3["v_w"]) and np.all(d3["k_ref"][1:] == 1.0) and all(m["passo"] % 10 == 3 for m in mv3) and len(mv3) == len(mv),
               f"com controle em Python, movimentos no meio de um Ts (passos {[m['passo'] for m in mv3]}) no passo exato: o W igual ao da rodada sem controle; a atuação continua")
        else:
            ok(False, f"os movimentos no meio do Ts: {j5.get('estado')} {j5.get('erro', '')} / {j3.get('estado')} {j3.get('erro', '')}")
        api("editor/controle", {"controle": dict(BASE, vivos=[VIVO])})
        # 6. um movimento de um alvo que não é CONST nem potenciômetro (o sinal de dentro do CI) é recusado
        falsa = p1.parent / (p1.name + "_falsa"); falsa.mkdir(exist_ok=True); pastas.append(falsa)
        linhas = (p1 / "vivos.jsonl").read_text().splitlines()
        (falsa / "vivos.jsonl").write_text("\n".join([linhas[0], json.dumps(dict(json.loads(linhas[1]), alvo="POT1_on"))]) + "\n")
        r = api("editor/rodar", {"dt": "1e-05", "tfim": "0.01", "nome": "pot_falsa", "amostras": "100", "vivos_de": str(falsa)})
        ok(r.get("ERRO") == 409 and "POT1_on" in r.get("erro", ""), f"um movimento num alvo que não é CONST nem potenciômetro é recusado: {r.get('erro')!r}")
    # 7. com controle em Python e a página mexendo: o movimento entra no começo de um Ts
    api("editor/controle", {"controle": dict(BASE, ativo=True, atuacoes=["k_ref"], codigo="def iniciar(p, e):\n    pass\n\n\ndef passo(t, m, p, e):\n    return {'k_ref': 1.0}\n", vivos=[VIVO])})
    j4 = api("editor/rodar", {"dt": "1e-05", "tfim": "0.1", "nome": "pot_vivo_ctl2", "amostras": "1000", "velocidade": "0.2"})
    time.sleep(0.3)
    api("editor/vivo", {"alvo": "POT1", "valor": 0, "rodada": j4.get("inicio")})
    j4 = espera(api("editor/rodada"))
    if j4.get("estado") == "fim":
        d4, _ = carrega(j4); pastas.append(pasta_de(j4))
        mv4 = movimentos(pastas[-1])
        ok(len(mv4) == 1 and mv4[0]["passo"] % 10 == 0 and abs(float(d4["v_w"][-1]) - VCC) < 1e-3,
           f"com controle, o movimento no começo de um Ts (passo {mv4[0]['passo'] if mv4 else '?'}) e o cursor em 0 %: W = {float(d4['v_w'][-1]):.4f} V")
    else:
        ok(False, f"a rodada com controle: {j4.get('estado')} {j4.get('erro', '')}")
    # 8. dentro de um subcircuito: o Gecko chama as chaves pelo caminho (SM1#POT1#S_aw); o alvo ao vivo é SM1_POT1
    api("editor/novo", {"modo": "descartar"}); api("editor/controle", {"controle": dict(BASE)})
    cmd("CREATE", "SM1", 20, 10, "SUBCIRCUIT")
    fid = next(e for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "SM1")["uid"]
    r = api("editor/ci", {"acao": "inserir", "id": "POT", "x": 10, "y": 10, "folha": fid})
    lido, mudou = api(f"editor/pot?nome=POT1&folha={fid}"), api("editor/pot", {"nome": "POT1", "folha": fid, "pos": 20}).get("pot")
    ok(r.get("inserido") == "POT1" and lido == {"R": 10e3, "pos": 50.0} and mudou == {"R": 10e3, "pos": 20.0} and api("editor/controle").get("pots") == ["SM1_POT1"],
       f"dentro do subcircuito SM1: lido {lido}, mudado {mudou}, alvo ao vivo SM1_POT1")
finally:
    api("editor/controle", {"controle": dict(BASE)})
    api("editor/novo", {"modo": "descartar"})
    for p_ in pastas:
        shutil.rmtree(p_, ignore_errors=True)
print(f"\n{total - falhas}/{total}")
raise SystemExit(1 if falhas else 0)
