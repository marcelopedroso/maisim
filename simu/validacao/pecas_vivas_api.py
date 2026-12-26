"""A chave, o botão de apertar e o LED do desenho (instância de teste): os CIs CHAVE e
BOTAO (um contato comandado pelo CONST CMD de dentro) e LED (um diodo com a corrente num integrador). Confere: o catálogo e os
nomes (SW1, BT1, LED1); a posição da chave e a cor do LED com a simulação parada, com o desfazer e os erros; na rodada, sem
nada configurado no painel Controle, a chave e o botão como controles ao vivo, a corrente média do LED (uma chave fechada, um
PWM de 25 %, um LED sem resistor), um clique inteiro dentro de um bloco que não se perde, dois cliques seguidos, vivos.jsonl, a
posição de antes de volta no fim, repetir com o mesmo .npz; com controle em Python; dentro de um subcircuito; no Run (sem fim),
o LED e a chave, e o Virar rodada levando a posição da chave para o circuito; o potenciômetro: a resistência que o circuito vê e a
troca entre 3 e 2 pinos ("Usar só 2 pinos")."""
import json, os, shutil, sys, time, urllib.request
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _servidor import SIMU_URL, ambiente  # noqa: E402
RAIZ = Path(__file__).resolve().parents[2]
B = SIMU_URL + "/maisim/simu/"


def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", "X-MaiSim": "1"})   # como a página (a IA só atende a ela)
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


def espera(j, seg=60):
    fim = time.time() + seg
    while j.get("estado") in ("rodando", "pausada", "preparando") and time.time() < fim:
        time.sleep(0.05)
        j = api("editor/rodada")
    return j


def ate(cond, seg=10):
    """Espera a rodada chegar num estado (o relógio da máquina não é confiável: nada de contar segundos)."""
    fim = time.time() + seg
    while time.time() < fim:
        j = api("editor/rodada")
        if cond(j):
            return j
        time.sleep(0.03)
    return j


def pasta_de(j):
    p = Path(j["arquivo"] if os.path.isabs(j["arquivo"]) else RAIZ / j["arquivo"])
    if p.parent not in pastas:
        pastas.append(p.parent)
    return p


def carrega(j):
    z = np.load(pasta_de(j))
    return {k: z[k] for k in z.files if k != "meta"}


def movimentos(j):
    return [json.loads(x) for x in (pasta_de(j).parent / "vivos.jsonl").read_text().splitlines()][1:]


def poe(ident, x, y, nos, folha="0"):
    r = api("editor/ci", {"acao": "inserir", "id": ident, "x": x, "y": y, "folha": folha})
    u = r.get("inserido")
    if not u:
        ok(False, f"pôr {ident}: {r}"); return None
    es = {e["nome"]: e for e in r["folhas"][folha]["elementos"]}
    for k, t in enumerate(es[u]["terminais"]):
        if nos.get(t["interno"]):                        # (um pino fora do nos fica solto)
            cmd("INNODE", u if folha == "0" else f"SM1#{u}", k, nos[t["interno"]])
    return u


def peca(nome, x, y, tipo, a, b, **par):
    cmd("CREATE", nome, x, y, tipo)
    for k, v in par.items():
        cmd("SETP", nome, k, v)
    cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)


def volt(nome, x, y, rot, a, b="gnd"):
    cmd("CREATE", nome, x, y, "VOLT"); cmd("OUTNODE", nome, 0, rot)
    api("editor/mede", {"nome": nome, "tipo": "V", "no1": a, "no2": b})


def peca_de(r, nome):
    """O que a página desenha da peça <nome>: {"ligada": …} ou {"cor": …}."""
    return next(e for e in r["folhas"]["0"]["elementos"] if e["nome"] == nome).get("peca")


def i_led(j, nome):
    return next((q["i"] for q in j.get("leds") or [] if q["elemento"] == nome), None)


pastas = []
BASE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": [],
        "atraso": {"modo": "logo", "tempo": 0}}
I1 = (5 - 1.8) / (330 + 10 + 0.01)                      # o LED vermelho com 330 Ω em 5 V, pela chave: 9,4 mA
try:
    api("editor/novo", {"modo": "descartar"}); api("editor/controle", {"controle": dict(BASE)})
    # 1. o catálogo e as peças paradas
    cat = {c["id"]: c for c in api("ci")}
    ok(all(not cat.get(c, {"erro": 1}).get("erro") for c in ("CHAVE", "BOTAO", "LED")) and sorted(cat["LED"]["terminais"]) == ["A", "K"]
       and sorted(cat["CHAVE"]["terminais"]) == ["1", "2"], "/ci: a chave, o botão (1 e 2) e o LED (A e K)")
    peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0)
    sw = poe("CHAVE", 10, 4, {"1": "vcc", "2": "x"}); bt = poe("BOTAO", 10, 12, {"1": "vcc", "2": "b"})
    l1 = poe("LED", 30, 4, {"A": "a", "K": "gnd"}); l2 = poe("LED", 30, 12, {"A": "p", "K": "gnd"}); l3 = poe("LED", 30, 20, {"A": "vcc", "K": "gnd"})
    ok((sw, bt, l1, l2, l3) == ("SW1", "BT1", "LED1", "LED2", "LED3"), f"os nomes na placa: {sw}, {bt}, {l1}, {l2}, {l3}")
    peca("R.1", 20, 30, "R", "x", "a", R=330.0); peca("R.2", 24, 30, "R", "b", "gnd", R=10e3); peca("R.3", 28, 30, "R", "pw", "p", R=330.0)
    cmd("CREATE", "SIG.1", 40, 40, "SIGNAL"); cmd("OUTNODE", "SIG.1", 0, "s_pw")   # 0 a 5 V, 1 kHz, 25 %
    for k, v in (("type", 404), ("amplMAX", 5.0), ("offset", 0.0), ("f", 1000.0), ("d", 0.25)):
        cmd("SETP", "SIG.1", k, v)
    cmd("CREATE", "U.2", 8, 30, "U"); cmd("INNODE", "U.2", 0, "pw"); cmd("OUTNODE", "U.2", 0, "gnd")
    api("editor/fonte_sinal", {"nome": "U.2", "sinal": "s_pw", "folhas": ["0"]})
    volt("VOLT.1", 4, 40, "v_x", "x"); volt("VOLT.2", 10, 40, "v_b", "b"); volt("VOLT.3", 16, 40, "v_pw", "pw")
    r = api("editor/peca", {"nome": sw, "folha": "0", "ligada": True})
    ok(peca_de(r, sw) == {"ligada": True}, f"parada, a chave fecha e fica no circuito: {peca_de(r, sw)}")
    r = api("editor/desfazer", {})
    ok(peca_de(r, sw) == {"ligada": False}, "e o desfazer a abre")
    r = api("editor/peca", {"nome": l2, "folha": "0", "cor": "azul"})
    ok(peca_de(r, l2) == {"cor": "azul"}, f"a cor do LED: {peca_de(r, l2)}")
    api("editor/peca", {"nome": l2, "folha": "0", "cor": "vermelho"})
    for corpo, porque in (({"nome": bt, "ligada": True}, "o botão não fica apertado"), ({"nome": l1, "cor": "rosa"}, "cor que não existe"),
                          ({"nome": sw, "ligada": "x"}, "posição que não é verdadeiro nem falso"), ({"nome": "R.1", "ligada": True}, "um resistor")):
        r = api("editor/peca", dict(corpo, folha="0"))
        ok(r.get("ERRO") == 409 and corpo["nome"] in r.get("erro", ""), f"recusado ({porque}): {r.get('erro')!r}")

    d_ = api("editor/controle")
    ok("atuadores" in d_ and not d_["atuadores"], f"o CMD de dentro das peças não vira atuador do controle: {d_.get('atuadores')}")

    # 2. na rodada, sem nada no painel Controle
    PAR = {"dt": "1e-05", "tfim": "2", "amostras": "20000", "velocidade": "0.5"}
    j = api("editor/rodar", dict(PAR, nome="pecas"))
    ok(sorted((v["alvo"], v["tipo"], v["valor"]) for v in j.get("vivos", [])) == [("BT1", "aperta", 0.0), ("SW1", "chave", 0.0)],
       f"a chave e o botão valem sozinhos: {[(v['alvo'], v['tipo'], v['valor']) for v in j.get('vivos', [])]} {j.get('erro', '')}")
    rid = j.get("inicio")
    ok(api("editor/peca", {"nome": sw, "folha": "0", "ligada": True}).get("ERRO") == 409, "andando, a posição de repouso fica travada")
    j = ate(lambda j: j.get("leds") and j["t"] > 0.2)
    ok(abs(i_led(j, "LED1") or 0) < 1e-6, f"chave aberta: LED1 apagado ({i_led(j, 'LED1')} A)")
    ip = 0.25 * (5 - 1.8) / 340                       # (a onda de 0 a 5 V: quando em 0, o LED não conduz)
    ok(abs(i_led(j, "LED2") - ip) < 0.02 * ip, f"PWM de 25 %: LED2 com a média, {1e3 * i_led(j, 'LED2'):.2f} mA (conta: {1e3 * ip:.2f})")
    ok(abs(i_led(j, "LED3") - 0.32) < 1e-3, f"sem resistor: LED3 com {1e3 * i_led(j, 'LED3'):.0f} mA (a página avisa)")
    api("editor/vivo", {"alvo": "SW1", "valor": True, "rodada": rid, "seq": 1})
    j = ate(lambda j: abs((i_led(j, "LED1") or 0) - I1) < 1e-6)
    ok(abs(i_led(j, "LED1") - I1) < 1e-6, f"a chave fecha: LED1 com {1e3 * i_led(j, 'LED1'):.3f} mA (conta: {1e3 * I1:.3f})")
    # um clique inteiro de uma vez (cabe num bloco só), dois cliques seguidos, e um que dura (as amostras o pegam sempre: um clique
    # de um passo só fica entre duas delas)
    for k, x in enumerate((True, False)):
        api("editor/vivo", {"alvo": "BT1", "valor": x, "rodada": rid, "seq": k + 1})
    t1 = ate(lambda j: j["t"] > 0.5)["t"]
    for k, x in enumerate((True, False, True, False)):
        api("editor/vivo", {"alvo": "BT1", "valor": x, "rodada": rid, "seq": k + 3})
    t1 = ate(lambda j: j["t"] > t1 + 0.1)["t"]
    api("editor/vivo", {"alvo": "BT1", "valor": True, "rodada": rid, "seq": 7}); ate(lambda j: j["t"] > t1 + 0.1)
    api("editor/vivo", {"alvo": "BT1", "valor": False, "rodada": rid, "seq": 8})
    api("editor/vivo", {"alvo": "SW1", "valor": False, "rodada": rid, "seq": 2})
    j = espera(api("editor/rodada"))
    ok(j.get("estado") == "fim", f"a rodada até o fim ({j.get('estado')} {j.get('erro', '')})")
    mv = movimentos(j); mb = [(m["passo"], m["valor"]) for m in mv if m["alvo"] == "BT1"]
    ok([v for _, v in mb] == [1.0, 0.0] * 4 and all(a[0] < b[0] for a, b in zip(mb, mb[1:])), f"quatro cliques, oito movimentos, cada um no seu passo: {mb}")
    d = carrega(j)
    alto = d["v_b"] > 2.5
    n = np.round(d["t"] / 1e-5).astype(int)            # um movimento no passo p vale do passo p + 1 em diante
    pega = np.any([(n > p) & (n <= q) for (p, _), (q, _) in zip(mb[::2], mb[1::2])], axis=0)
    ok(pega.any() and np.array_equal(alto, pega), f"e o v_b está em 5 V nas amostras de dentro de cada clique, e só nelas ({int(pega.sum())} amostras, {int(np.sum(alto != pega))} diferentes)")
    ok(alto.any() and float(np.abs(d["v_b"][alto] - 5.0).max()) < 1e-3, "o botão apertado leva os 5 V ao nó")
    r = api("editor/estado")
    ok(peca_de(r, sw) == {"ligada": False}, "no fim, a chave como antes")
    j2 = espera(api("editor/rodar", dict(PAR, nome="pecas_rep", velocidade="", vivos_de=j["arquivo"])))
    d2 = carrega(j2)
    dif = {k: np.flatnonzero(~((d[k] == d2[k]) | (np.isnan(d[k]) & np.isnan(d2[k])))) if d[k].shape == d2[k].shape else d2[k].shape for k in d}
    ruim = {k: (len(x), [int(y) for y in x[:3]], [float(d[k][y]) for y in x[:3]], [float(d2[k][y]) for y in x[:3]]) if isinstance(x, np.ndarray) else x for k, x in dif.items() if len(x)}
    ok(not ruim, f"repetir os movimentos dá o mesmo .npz, número por número {ruim or ''}")

    # 3. com controle em Python
    cmd("CREATE", "CONST.1", 10, 50, "CONST"); cmd("OUTNODE", "CONST.1", 0, "k_ref")
    COD = "def iniciar(p, e):\n    pass\n\n\ndef passo(t, m, p, e):\n    return {'k_ref': m['v_x']}\n"
    api("editor/controle", {"controle": dict(BASE, ativo=True, atuacoes=["k_ref"], codigo=COD)})
    j = api("editor/rodar", dict(PAR, nome="pecas_ctl", tfim="1"))
    api("editor/vivo", {"alvo": "SW1", "valor": True, "rodada": j.get("inicio"), "seq": 1})
    j = ate(lambda j: abs((i_led(j, "LED1") or 0) - I1) < 1e-6)
    ok(abs((i_led(j, "LED1") or 0) - I1) < 1e-6, f"com controle em Python, a chave e o LED iguais ({i_led(j, 'LED1')} A) {j.get('erro', '')}")
    api("editor/parar", {}); j = espera(j); d = carrega(j)
    ok(abs(float(d["k_ref"][-1]) - 5.0) < 1e-3, f"e o código lê o nó da chave: {float(d['k_ref'][-1]):.4f} V")
    api("editor/controle", {"controle": dict(BASE)})

    # 4. no Run (sem fim): a chave, o LED, e o Virar rodada
    j = api("editor/rodar", {"dt": "1e-05", "tfim": "0.02", "nome": "pecas_run", "amostras": "2000", "bancada": "1"})
    api("editor/vivo", {"alvo": "SW1", "valor": True, "rodada": j.get("inicio"), "seq": 1})
    j = ate(lambda j: abs((i_led(j, "LED1") or 0) - I1) < 1e-5)
    ok(abs((i_led(j, "LED1") or 0) - I1) < 1e-5 and j.get("bancada"), f"no Run, o LED acende com a chave ({i_led(j, 'LED1')} A, t = {j.get('t')} s)")
    j = ate(lambda j: j["t"] > 60, 60); a = i_led(j, "LED2")
    ok(j["t"] > 60 and abs(a - ip) < 0.02 * ip, f"e depois de {j['t']:.0f} s simulados a média do PWM continua certa ({1e3 * a:.2f} mA)")
    r = api("editor/virar_rodada", {}); espera(api("editor/rodada")); pasta_de(api("editor/rodada"))
    ok(peca_de(api("editor/estado"), sw) == {"ligada": True}, f"Virar rodada: a chave fica fechada no circuito {r.get('erro', '')}")

    # 5. copiar e colar, e dentro de um subcircuito
    api("editor/copiar", {"nomes": [l1, sw], "fios": [], "folha": "0"})
    r = api("editor/colar", {"x": 10, "y": 54, "folha": "0"})
    nomes = sorted(e["nome"] for e in r.get("folhas", {}).get("0", {}).get("elementos", []) if e.get("ci"))
    ok(nomes == ["BT1", "LED1", "LED2", "LED3", "LED4", "SW1", "SW2"], f"copiar e colar: {nomes} {r.get('erro', '')}")
    api("editor/novo", {"modo": "descartar"}); api("editor/controle", {"controle": dict(BASE)})
    cmd("CREATE", "SM1", 20, 10, "SUBCIRCUIT")
    fid = next(e for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "SM1")["uid"]
    peca("SM1#U.1", 4, 20, "U", "vcc", "gnd", type=401, uDC=5.0); peca("SM1#R.1", 20, 20, "R", "x", "a", R=330.0)
    poe("CHAVE", 6, 4, {"1": "vcc", "2": "x"}, fid); poe("LED", 20, 4, {"A": "a", "K": "gnd"}, fid)
    peca("U.9", 4, 30, "U", "z", "gnd", type=401, uDC=1.0); peca("R.9", 8, 30, "R", "z", "gnd", R=1e3); volt("VOLT.9", 4, 40, "v_z", "z")
    j = api("editor/rodar", dict(PAR, nome="pecas_sm"))
    ok([(v["alvo"], v["folha"], v["elemento"]) for v in j.get("vivos", [])] == [("SM1_SW1", fid, "SW1")], f"dentro de um subcircuito: {j.get('vivos')} {j.get('erro', '')}")
    api("editor/vivo", {"alvo": "SM1_SW1", "valor": True, "rodada": j.get("inicio"), "seq": 1})
    j = ate(lambda j: abs((i_led(j, "LED1") or 0) - I1) < 1e-6)
    ok(abs((i_led(j, "LED1") or 0) - I1) < 1e-6, f"e o LED de dentro acende ({i_led(j, 'LED1')} A)")
    api("editor/parar", {}); pasta_de(espera(j))

    # 5b. os subcircuitos iguais ("mudar os N juntos"): a mesma chave em cada folha, num passo só do desfazer
    api("editor/novo", {"modo": "descartar"})
    cmd("CREATE", "SM1", 20, 10, "SUBCIRCUIT")
    f1 = next(e["uid"] for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "SM1")
    api("editor/ci", {"acao": "inserir", "id": "CHAVE", "x": 6, "y": 4, "folha": f1})
    api("editor/ci", {"acao": "inserir", "id": "RVAR", "x": 6, "y": 12, "folha": f1})
    api("editor/copiar", {"nomes": ["SM1"], "fios": [], "folha": "0"}); api("editor/colar", {"x": 40, "y": 10, "folha": "0"})   # a cópia, com os mesmos nomes dentro
    fs = [e["uid"] for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["tipo"] == "SUBCIRCUIT"]
    ligadas = lambda e: [next(q["peca"]["ligada"] for q in e["folhas"][f]["elementos"] if q["nome"] == "SW1") for f in fs]
    r = api("editor/peca", {"nome": "SW1", "folha": fs[0], "folhas": fs, "ligada": True})
    d = api("editor/desfazer", {})
    ok(len(fs) == 2 and ligadas(r) == [True, True] and ligadas(api("editor/estado")) == [False, False], f"a chave dos subcircuitos iguais muda nos dois, e um desfazer volta os dois: {ligadas(r)} {r.get('erro', '')} {d.get('erro', '')}")
    r = api("editor/pot", {"nome": "RV1", "folha": fs[0], "folhas": fs, "pos": 20})
    ps = [api(f"editor/pot?nome=RV1&folha={f}").get("pos") for f in fs]
    ok(ps == [20.0, 20.0], f"e o resistor variável também: {ps} {r.get('erro', '')}")

    # 6. o potenciômetro também vale sozinho: de 0 a 100 %, sem nada no painel Controle, e volta no fim
    api("editor/novo", {"modo": "descartar"})
    peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=10.0); pt = poe("POT", 12, 6, {"A": "vcc", "W": "w", "B": "gnd"}); peca("R.1", 20, 30, "R", "w", "gnd", R=1e6)
    volt("VOLT.1", 4, 40, "v_w", "w"); antes = api(f"editor/pot?nome={pt}&folha=0")
    j = api("editor/rodar", {"dt": "1e-05", "tfim": "2", "nome": "pecas_pot", "velocidade": "1"})
    ok([(v["alvo"], v["tipo"], v["min"], v["max"], v["valor"]) for v in j.get("vivos", [])] == [(pt, "botao", 0.0, 100.0, 50.0)], f"o potenciômetro sozinho: {j.get('vivos')} {j.get('erro', '')}")
    ate(lambda j: j["t"] > 0.05); api("editor/vivo", {"alvo": pt, "valor": 20, "rodada": j.get("inicio"), "seq": 1})
    ate(lambda j: j.get("vivos_n") and j["t"] > 0.3); api("editor/parar", {}); d = carrega(espera(api("editor/rodada")))
    ok(abs(float(d["v_w"][-1]) - 8.0) < 0.05 and api(f"editor/pot?nome={pt}&folha=0") == antes, f"em 20 % o cursor dá {float(d['v_w'][-1]):.3f} V, e no fim volta")

    # 7. sem medidor nenhum: com um LED a rodada anda e grava a corrente dele; sem LED, o aviso de sempre
    api("editor/novo", {"modo": "descartar"})
    peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0); poe("CHAVE", 10, 4, {"1": "vcc", "2": "x"}); peca("R.1", 20, 30, "R", "x", "gnd", R=330.0)
    r = api("editor/rodar", {"dt": "1e-05", "tfim": "0.01", "nome": "pecas_sem"})
    ok("ERRO" in r and "medir" in r.get("erro", ""), f"sem medidor e sem LED: {r.get('erro')}")
    cmd("OUTNODE", "R.1", 0, "a"); poe("LED", 30, 4, {"A": "a", "K": "gnd"}); api("editor/peca", {"nome": "SW1", "folha": "0", "ligada": True})
    j = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.01", "nome": "pecas_sem"})); d = carrega(j) if j.get("arquivo") else {}
    ok(j.get("estado") == "fim" and j.get("sinais") == ["i_LED1"] and abs(float(d["i_LED1"][-1]) - I1) < 1e-6,
       f"só com um LED, a rodada anda e grava a corrente dele: {j.get('sinais')} {j.get('erro', '')}")

    # 8. as peças desativadas ficam fora da rodada (o Gecko não as monta, e a leitura delas daria o valor de outro bloco)
    cmd("INNODE", "SW1", 0, "vcc"); poe("CHAVE", 10, 14, {"1": "vcc", "2": "x2"}); poe("BOTAO", 10, 24, {"1": "vcc", "2": "x3"}); poe("LED", 30, 14, {"A": "a", "K": "gnd"})
    poe("POT", 40, 14, {"A": "x3", "W": "w", "B": "gnd"})
    for q in ("SW2", "BT1", "LED2", "POT1"):
        cmd("SETP", q, "enabled", 0)
    j = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "1", "nome": "pecas_desat", "velocidade": "1"})); carrega(j)   # (solta, acabaria antes da 1ª leitura do LED)
    ok(j.get("estado") == "fim" and [v["alvo"] for v in j["vivos"]] == ["SW1"] and [q["elemento"] for q in j.get("leds") or []] == ["LED1"] and j["sinais"] == ["i_LED1"],
       f"as desativadas ficam de fora: {[v['alvo'] for v in j.get('vivos', [])]} {j.get('leds')} {j.get('sinais')} {j.get('erro', '')}")

    # 9. o que a IA lê das peças (a IA de mentira guarda a pasta do pedido, com o CONTEXTO.md)
    env = ambiente(); conf = Path(env.get("MAISIM_CLAUDE_DIR", "")); reg = conf / "falso_chamadas.jsonl"
    if env.get("MAISIM_CLAUDE_BIN", "").endswith("claude_falso.py"):
        cmd("SETP", "BT1", "enabled", 1)
        conf.mkdir(parents=True, exist_ok=True); (conf / "falso_cenario").write_text("ganho"); (conf / "falso_logado").write_text("")
        n0 = len(reg.read_text().splitlines()) if reg.exists() else 0
        api("claude/pedir", {"texto": "o que é a SW1?", "dt": 1e-5, "tfim": 0.01})
        fim = time.time() + 40
        while api("claude/pedido").get("andamento") and time.time() < fim:
            time.sleep(0.2)
        pastas_ia = [Path(json.loads(x)["cwd"]) / "CONTEXTO.md" for x in (reg.read_text().splitlines()[n0:] if reg.exists() else [])]
        txt = next((f.read_text() for f in reversed(pastas_ia) if f.exists()), "")
        linhas = [x for x in txt.splitlines() if x.startswith(("- SW1 ", "- BT1 ", "- LED1 "))]
        ok(len(linhas) == 3 and "começa fechada" in linhas[0] + linhas[1] + linhas[2] and "1.8 V" in " ".join(linhas) and "CMD" not in txt, f"o CONTEXTO.md da IA explica as peças: {linhas}")
    # 10. o exemplo das peças, em tempo real: a chave E o botão acendem o LED verde; o potenciômetro muda o vermelho
    r = api("editor/abrir", {"arq": "exemplos/exemplo_chave_botao_led.ipes", "modo": "descartar"})
    ok("ERRO" not in r, f"o exemplo abre {r.get('erro', '')}")
    j = api("editor/rodar", {"dt": "0.0001", "tfim": "2", "nome": "pecas_ex", "amostras": "2000", "bancada": "1", "velocidade": "1"}); rid = j.get("inicio"); seq = 0
    ok(sorted(v["alvo"] for v in j.get("vivos", [])) == ["BT1", "SW1", "U1"], f"no exemplo, as três peças mexem: {[v['alvo'] for v in j.get('vivos', [])]} {j.get('erro', '')}")

    def poe_ai(alvo, valor):
        global seq
        seq += 1; api("editor/vivo", {"alvo": alvo, "valor": valor, "rodada": rid, "seq": seq})
        t0 = api("editor/rodada")["t"]; ate(lambda j: j["t"] > t0 + 0.45)      # o bloco da vez e mais uma média do LED inteira
        j = api("editor/rodada"); return [round(1e3 * (i_led(j, q) or 0), 2) for q in ("LED1", "LED2")]
    passos = [poe_ai("SW1", True), poe_ai("BT1", True), poe_ai("U1", 0), poe_ai("SW1", False)]   # pos 0 %: o cursor em A (5 V)
    j = api("editor/rodada")
    ok(passos[0][0] < 0.01 and passos[1][0] > 5 and passos[2][0] > 5 and passos[3][0] < 0.01, f"o LED1 só com a chave E o botão (mA): {[p[0] for p in passos]}")
    ok(1.0 < passos[1][1] < 1.4 and passos[2][1] > 8, f"e o potenciômetro muda o LED2 (mA): {[p[1] for p in passos]}")
    ok(j.get("ritmo", 0) > 0.8, f"em tempo real ({j.get('ritmo')} s por segundo)")
    api("editor/parar", {}); pasta_de(espera(j))

    # 11. o circuito que o Marcelo desenhou (22/12): fonte, chave, resistor variável (o potenciômetro de 2 pinos) e LED. O R muda com a rodada andando e
    # volta no fim; o LED mostra a corrente (o voltímetro no nó dele, que só toca pinos de CI: ci_api, 35)
    api("editor/novo", {"modo": "descartar"})
    peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0)
    poe("CHAVE", 10, 4, {"1": "vcc", "2": "x"}); rv = poe("RVAR", 20, 4, {"A": "x", "B": "a"}); poe("LED", 30, 4, {"A": "a", "K": "gnd"})
    ok(rv == "RV1", f"o potenciômetro de 2 pinos (o RVAR) entra pela API como RV1: {rv}")
    api("editor/peca", {"nome": "SW1", "folha": "0", "ligada": True})
    e = next(e for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "RV1")
    ok(e.get("peca") == {"R": 10e3, "pos": 50.0}, f"o desenho recebe o R total e a posição: {e.get('peca')}")
    j = api("editor/rodar", {"dt": "1e-05", "tfim": "0.02", "nome": "pecas_rv", "bancada": "1", "velocidade": "0.1"}); rid = j.get("inicio")
    v = next((v for v in j.get("vivos", []) if v["alvo"] == "RV1"), {})
    ok((v.get("elemento"), v.get("folha"), v.get("ci"), v.get("r"), v.get("valor")) == ("RV1", "0", "RVAR", 10e3, 50.0), f"o controle da peça na rodada: {v} {j.get('erro', '')}")
    i1 = ate(lambda j: abs((i_led(j, "LED1") or 0) - 3.2 / 5010) < 2e-6); api("editor/vivo", {"alvo": "RV1", "valor": 10, "rodada": rid, "seq": 1})
    i2 = ate(lambda j: abs((i_led(j, "LED1") or 0) - 3.2 / 1010) < 1e-5)
    ok(abs(i_led(i1, "LED1") - 3.2 / 5010) < 2e-6 and abs(i_led(i2, "LED1") - 3.2 / 1010) < 1e-5, f"5 kΩ e depois 1 kΩ: {1e3 * i_led(i1, 'LED1'):.4f} e {1e3 * i_led(i2, 'LED1'):.4f} mA (0,6387 e 3,1683)")
    api("editor/parar", {}); j = espera(api("editor/rodada")); d = carrega(j)
    ok(j.get("sinais") == ["i_LED1"] and abs(float(d["i_LED1"][-1]) - 3.2 / 1010) < 1e-6, f"a rodada guarda a corrente do LED com 1 kΩ: {1e3 * float(d['i_LED1'][-1]):.4f} mA")
    ok(api("editor/pot?nome=RV1&folha=0") == {"R": 10e3, "pos": 50.0}, "no fim, ele volta à posição de antes")
    # o potenciômetro com o cursor W solto: girar não muda nada, e a rodada avisa; com o W ligado, sem aviso
    poe("POT", 20, 14, {"A": "vcc", "B": "gnd"}); j = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.001", "nome": "pecas_w"})); carrega(j)
    com = [a for a in j.get("avisos", []) if "POT1" in a]
    cmd("INNODE", "POT1", 1, "a"); j = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.001", "nome": "pecas_w"})); carrega(j)
    ok(len(com) == 1 and "cursor W" in com[0] and not [a for a in j.get("avisos", []) if "POT1" in a], f"o cursor W solto avisa: {com}")

    # 12. a resistência que o desenho do potenciômetro diz (Marcelo, 23/12: "mostrar o valor da resistência aplicada") é a que o
    # circuito vê: 5 V – POT1 (10 kΩ em 25 %) – LED1. O W solto: 10 kΩ; no B: do A ao W, 2,5 kΩ; no A: do W ao B, 7,5 kΩ
    api("editor/novo", {"modo": "descartar"}); onde = lambda n="POT1": (api("editor/estado").get("cursores") or {}).get("0", {}).get(n)
    peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0); poe("POT", 20, 14, {}); livre = onde()
    cmd("INNODE", "POT1", 0, "vcc"); cmd("INNODE", "POT1", 2, "a"); poe("LED", 30, 14, {"A": "a", "K": "gnd"}); solto = onde()
    api("editor/fio", {"acao": "novo", "cantos": [[22, 13], [22, 10], [25, 10]], "dom": "LK", "rotulo": ""}); ponta = onde()   # um fio que não chega a nada
    cmd("CREATE", "OP.1", 34, 6, "OP-AMP"); cega = onde(); cmd("DELETE", "OP.1")   # o fio pode acabar num amp-op do Gecko, que o leitor não sabe onde tem os pinos
    w = next(t for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "POT1" for t in e["terminais"] if t["interno"] == "W")
    ok((livre, solto, ponta, cega, onde()) == ("livre", "solto", "solto", "", "solto") and (w["x"], w["y"]) == (22, 13), f"onde o W está: a peça nova, o W solto, com um fio sem fim e com um amp-op do Gecko na folha: {(livre, solto, ponta, cega)} {w}")
    api("editor/pot", {"nome": "POT1", "folha": "0", "pos": 25}); vistos = []
    for rede, diz, R in (("", "solto", 10e3), ("a", "B", 2.5e3), ("vcc", "A", 7.5e3)):
        if rede:
            cmd("INNODE", "POT1", 1, rede)
        d = carrega(espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.001", "nome": "pecas_w"}))); vistos.append((onde(), diz, float(d["i_LED1"][-1]), 3.2 / (R + 10)))
    ok(all(a == b and abs(i - c) < 1e-6 for a, b, i, c in vistos), f"o W solto, no B e no A: o circuito vê 10, 2,5 e 7,5 kΩ: {vistos}")
    poe("POT", 20, 24, {"A": "vcc", "W": "meio", "B": "gnd"}); ok((onde("POT1"), onde("POT2")) == ("A", ""), f"noutro nó, é um divisor: {(onde('POT1'), onde('POT2'))}")
    # o A solto, o W na fonte e o B no LED: o circuito também vê do W ao B; e o voltímetro no nó do fio do W é um divisor
    api("editor/novo", {"modo": "descartar"}); peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0)
    poe("POT", 20, 14, {"W": "vcc", "B": "a"}); poe("LED", 30, 14, {"A": "a", "K": "gnd"}); api("editor/pot", {"nome": "POT1", "folha": "0", "pos": 25})
    d = carrega(espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.001", "nome": "pecas_w"}))); i = float(d["i_LED1"][-1])
    ok(onde() == "A" and abs(i - 3.2 / 7510) < 1e-6, f"com o A solto, do W ao B (7,5 kΩ): {onde()!r} {1e3 * i:.4f} mA")
    poe("POT", 20, 24, {"A": "vcc", "B": "gnd"}); api("editor/fio", {"acao": "novo", "cantos": [[22, 23], [22, 20], [25, 20]], "dom": "LK", "rotulo": "vw"}); antes = onde("POT2")
    volt("VOLT.1", 36, 20, "m", "vw"); ok((antes, onde("POT2")) == ("solto", ""), f"o fio do W com um voltímetro no nó dele: {(antes, onde('POT2'))}")

    # 13. "Usar só 2 pinos" (Marcelo, 23/12: "ele ser só potenciômetro"): a mesma peça sem o W, ligado no B por dentro. Com o W ligado no B por
    # um fio, trocar não muda a corrente, e o fio que sobraria sai; o nome, o lugar, o tamanho, o R, a posição e os rótulos ficam
    def pot(n="POT1", folha="0", r=None):
        e = next(e for e in (r or api("editor/estado"))["folhas"][folha]["elementos"] if e["nome"] == n)
        return {**{k: e.get(k) for k in ("ci", "uid", "x", "y", "tamanho", "ativo", "peca")}, "pinos": [(t["interno"], t["x"], t["y"], t["rotulo"]) for t in e["terminais"]]}
    fios = lambda folha="0": sorted([tuple(map(tuple, (f["pts"][0], f["pts"][-1]))) for f in api("editor/estado")["folhas"][folha]["fios"]])
    fio = lambda *c, rotulo="", folha="0": api("editor/fio", {"acao": "novo", "cantos": [list(q) for q in c], "dom": "LK", "rotulo": rotulo, "folhas": [folha]})
    pinos = lambda n, nome="POT1", folha="0": api("editor/pot", {"nome": nome, "folha": folha, "pinos": n})
    def corrente():
        j = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.001", "nome": "pecas_2p"})); return float(carrega(j)["i_LED1"][-1]), [a for a in j.get("avisos", []) if "POT1" in a]
    api("editor/novo", {"modo": "descartar"}); peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0)
    poe("POT", 20, 14, {"A": "vcc"}); cmd("SETP", "POT1", "blockSizeX", 6); poe("LED", 34, 15, {"K": "gnd"}); api("editor/pot", {"nome": "POT1", "folha": "0", "R": 22e3, "pos": 25})
    p3 = pot(); (_, ax, ay, _), (_, wx, wy, _), (_, bx, by, _) = p3["pinos"]; led = pot("LED1")["pinos"][0]
    fio((bx, by), led[1:3]); fio((wx, wy), (wx, wy - 2), (bx + 3, wy - 2), (bx + 3, by)); com_w = fios(); i3, a3 = corrente()
    so_b = [f for f in com_w if (wx, wy) not in f]       # (o fio do B ficou em dois, no ponto em que o do W encosta nele)
    p2 = pot(r=pinos(2)); i2, a2 = corrente()
    ok(abs(i3 - 3.2 / 5510) < 1e-6 and abs(i2 - i3) < 1e-9 and not a3 + a2, f"com o W no B por fio e com 2 pinos, a mesma corrente (5,5 kΩ): {1e3 * i3:.5f} e {1e3 * i2:.5f} mA {a3 + a2}")
    ok({**p3, "ci": "RVAR", "pinos": [p3["pinos"][0], p3["pinos"][2]]} == p2 and p2["peca"] == {"R": 22e3, "pos": 25.0} and p2["tamanho"] == [6, 4], f"e a peça é a mesma, sem o W: {p2}")
    ok(len(com_w) == len(so_b) + 1 == 3 and fios() == so_b, f"o fio que ligava o W ao B sai, e só ele: {com_w} → {fios()}")
    rid = api("editor/rodar", {"dt": "1e-05", "tfim": "0.02", "nome": "pecas_2p", "bancada": "1", "velocidade": "0.1"}).get("inicio"); rec = pinos(3)
    api("editor/vivo", {"alvo": "POT1", "valor": 50, "rodada": rid, "seq": 1}); j = ate(lambda j: abs((i_led(j, "LED1") or 0) - 3.2 / 11010) < 1e-6)
    ok(rec.get("ERRO") == 409 and abs(i_led(j, "LED1") - 3.2 / 11010) < 1e-6, f"com a rodada andando, os pinos não mudam ({rec.get('erro')}) e a posição sim (11 kΩ): {1e3 * i_led(j, 'LED1'):.4f} mA")
    api("editor/parar", {}); carrega(espera(api("editor/rodada")))
    ok(pot(r=pinos(3)) == p3 and fios() == so_b and onde() == "solto", f"de volta aos 3 pinos, o W entra solto, no lugar de antes: {onde()}")
    api("editor/desfazer", {}); d2 = (pot()["ci"], fios()); api("editor/desfazer", {})
    ok(d2 == ("RVAR", so_b) and pot() == p3 and fios() == com_w, f"o desfazer volta um passo de cada vez, com o fio: {d2[0]} → {pot()['ci']}")
    cmd("SETP", "POT1", "enabled", 0); id3, _ = corrente(); d2 = pot(r=pinos(2)); id2, _ = corrente()
    ok(abs(id3) < 1e-6 and abs(id2) < 1e-6 and d2["ci"] == "RVAR" and d2["ativo"] is False, f"desativado, com 3 ou com 2 pinos, ele não conduz: {id3:.1e} e {id2:.1e} A")
    # os outros fios do W: o que passa por um ramal ou por um pino fica dali em diante; o que liga outra coisa (duas conexões que se
    # encontram no W, o nome de um nó, um divisor) fica inteiro. Em todos, a peça passa a 2 pinos e as outras seguem ligadas como estavam
    volta = ((22, 13), (22, 10), (28, 10), (28, 16)); do_w = lambda fs: [set(f) for f in fs if (22, 13) in f]
    nomes = lambda: sorted({f["rotulo"] for f in api("editor/estado")["folhas"]["0"]["fios"]} - {""})
    def caso(*cantos, primeiro=(), antes=(), a="vcc"):
        api("editor/novo", {"modo": "descartar"}); poe("POT", 20, 14, {"A": a} if a else {}); fio((24, 16), (34, 16))
        for f in primeiro:
            f()
        for c in cantos:
            fio(*c[0], **(c[1] if len(c) > 1 else {}))
        for f in antes:
            f()
        w, fs = onde(), fios(); p = pot(r=pinos(2)); return w, fs, fios(), p["ci"] == "RVAR" and [t[0] for t in p["pinos"]] == ["A", "B"]
    r = caso([volta], [((25, 10), (25, 6))]); ok(r[0] == "B" and r[3] and do_w(r[1]) == [{(22, 13), (25, 10)}] and not do_w(r[2]) and len(r[2]) == len(r[1]) - 1, f"com um ramal no caminho, sai só o trecho do W até ele: {r[2]}")
    r = caso([volta], antes=(lambda: peca("R.1", 25, 12, "R", "", "gnd", R=1e4),))      # (um pino no meio do fio não o divide em dois)
    ok(r[0] == "B" and r[3] and do_w(r[1]) == [{(22, 13), (28, 16)}] and not do_w(r[2]) and {(25, 10), (28, 16)} in [set(f) for f in r[2]] and len(r[1]) == len(r[2]), f"com um pino no caminho, o fio fica do pino em diante: {r[2]}")
    r = caso([volta], [((22, 13), (16, 13), (16, 8))]); ok(r[0] == "B" and r[3] and r[1] == r[2], f"duas conexões que se encontram no W ficam (uma liga à outra): {r[2]}")
    r = caso([volta, {"rotulo": "vm"}], antes=(lambda: volt("VOLT.1", 40, 24, "m", "vm"),)); ok(r[0] == "B" and r[3] and r[1] == r[2], f"a que dá o nome a um nó medido fica: {r[2]}")
    R1 = lambda: peca("R.1", 40, 12, "R", "saida", "gnd", R=1e4)
    r = caso([volta, {"rotulo": "saida"}], primeiro=(R1,)); ok(r[0] == "B" and r[3] and r[1] == r[2], f"a que liga outra peça pelo nome, que só ela tem, fica: {r[2]}")
    r = caso([volta, {"rotulo": "saida"}], antes=(R1,)); ok(r[0] == "B" and r[3] and do_w(r[1]) and not do_w(r[2]) and nomes() == ["saida"], f"com o nome também nas outras do nó (o Gecko o copia), ela sai: {r[2]} {nomes()}")
    r = caso([((22, 13), (22, 8), (36, 8))], antes=(lambda: peca("R.1", 36, 10, "R", "", "gnd", R=1e4),)); ok(r[0] == "" and r[3] and r[1] == r[2], f"num divisor, o fio fica: {r[2]}")
    # o nome dado ao pino W não se perde: com o W no B por um fio sem nome, o LED ligado só pelo nome do W continua ligado; num divisor,
    # o nome passa ao fio que fica
    n2 = None
    for troca in (False, True):                          # (sem rodar antes da troca: a rodada faz o Gecko copiar o nome para o resto do nó)
        api("editor/novo", {"modo": "descartar"}); peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0); poe("LED", 40, 15, {"A": "vout", "K": "gnd"}); poe("POT", 20, 14, {"A": "vcc"}); fio((22, 13), (22, 10), (28, 10), (28, 16), (24, 16))
        cmd("OUTNODE", "POT1#W", 0, "vout"); so_no_w = [t[3] for t in pot()["pinos"]] == ["vcc", "vout", ""] and not nomes()
        if troca:
            p = pot(r=pinos(2))
        n3, n2 = n2, corrente()[0]
    ok(so_no_w and abs(n3 - 3.2 / 5010) < 1e-6 and abs(n2 - n3) < 1e-9 and p["pinos"][1][3] == "vout", f"o nome que só o W tinha passa ao B, e o LED continua ligado: {1e3 * n3:.4f} e {1e3 * n2:.4f} mA {p['pinos']}")
    r = caso([((22, 13), (22, 8), (36, 8))], primeiro=(lambda: peca("R.1", 36, 10, "R", "", "gnd", R=1e4), lambda: poe("LED", 44, 20, {"A": "meio", "K": "gnd"}), lambda: cmd("INNODE", "POT1", 1, "meio"))); ok(r[3] and r[1] == r[2] and "meio" in nomes(), f"num divisor, o nome do W fica no fio: {nomes()}")
    # com o A por ligar, o W no B já é o resistor variável (o que o desenho diz); desativada, a peça e o fio são tratados igual
    r = caso([volta], antes=(lambda: peca("R.1", 34, 18, "R", "", "gnd", R=1e4),), a=""); ok(r[0] == "B" and r[3] and do_w(r[1]) and not do_w(r[2]), f"com o A por ligar, o W no B conta como B: {r[0]!r} {r[2]}")
    r = caso([volta], antes=(lambda: cmd("SETP", "POT1", "enabled", 0),)); ok(r[3] and do_w(r[1]) and not do_w(r[2]) and pot()["ativo"] is False, f"desativado, igual, e continua desativado: {pot()['ativo']} {r[2]}")
    # dentro de um subcircuito; o que não é potenciômetro; o resistor variável de um circuito de antes; colar dá o número seguinte
    api("editor/novo", {"modo": "descartar"}); cmd("CREATE", "SM1", 20, 10, "SUBCIRCUIT"); fid = next(e for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "SM1")["uid"]
    poe("POT", 10, 10, {"A": "p", "B": "q"}, fid); api("editor/pot", {"nome": "POT1", "folha": fid, "R": 470, "pos": 80}); s3 = pot(folha=fid); s2 = pot(folha=fid, r=pinos(2, folha=fid))
    ok({**s3, "ci": "RVAR", "pinos": [s3["pinos"][0], s3["pinos"][2]]} == s2 and s2["peca"] == {"R": 470.0, "pos": 80.0} and pot(folha=fid, r=pinos(3, folha=fid)) == s3, f"dentro de um subcircuito, igual: {s2}")
    # os subcircuitos iguais: a posição e os pinos em todos, num passo do desfazer; com um que não tem a peça, nada muda
    api("editor/copiar", {"nomes": ["SM1"], "fios": [], "folha": "0"}); api("editor/colar", {"x": 40, "y": 10, "folha": "0"}); es = api("editor/estado")["folhas"]; sms = [k for k in es if k != "0" and any(e["nome"] == "POT1" for e in es[k]["elementos"])]
    r = api("editor/pot", {"nome": "POT1", "folhas": sms, "pos": 35}); a = [pot(folha=k, r=r)["peca"] for k in sms]; r = api("editor/pot", {"nome": "POT1", "folhas": sms, "pinos": 2}); b = [(pot(folha=k, r=r)["ci"], pot(folha=k, r=r)["peca"]) for k in sms]; api("editor/desfazer", {}); c = [pot(folha=k)["ci"] for k in sms]
    ruim = api("editor/pot", {"nome": "POT1", "folhas": sms + ["0"], "pinos": 2}).get("erro"); d = [pot(folha=k)["ci"] for k in sms]; api("editor/desfazer", {}); e0 = [pot(folha=k)["peca"]["pos"] for k in sms]
    ok(len(sms) == 2 and a == [{"R": 470.0, "pos": 35.0}] * 2 and b == [("RVAR", a[0])] * 2 and c == ["POT"] * 2 == d and ruim and e0 == [80.0] * 2, f"em dois subcircuitos iguais: {a[1]} → {b[1]} → {c} · {ruim} · {e0}")
    poe("LED", 10, 40, {}); erros = [pinos(4, folha=fid).get("erro"), pinos("2", folha=fid).get("erro"), pinos(2, nome="LED1").get("erro")]
    ok(all(erros) and erros[0] == erros[1] != erros[2] and pot(folha=fid) == s3, f"um número errado de pinos e outra peça são recusados: {erros}")
    # o W que volta em cima de um fio que passa ali liga nele: a resposta avisa; no lugar livre, não
    api("editor/novo", {"modo": "descartar"}); poe("RVAR", 20, 14, {"A": "vcc", "B": "a"}); livre = pinos(3, nome="RV1").get("aviso"); pinos(2, nome="RV1"); fio((16, 13), (30, 13)); cima = pinos(3, nome="RV1").get("aviso")
    ok(livre is None and "W" in (cima or "") and onde("RV1") != "livre", f"o W em cima de um fio avisa: {cima}")
    # um circuito salvo com o resistor variável de antes (22/12: os pinos se chamavam 1 e 2) abre, roda e muda de pinos
    api("editor/novo", {"modo": "descartar"}); peca("U.1", 4, 30, "U", "vcc", "gnd", type=401, uDC=5.0); poe("RVAR", 20, 14, {"A": "vcc", "B": "a"}); poe("LED", 30, 14, {"A": "a", "K": "gnd"})
    cmd("RENAME", "RV1#A", "1"); cmd("RENAME", "RV1#B", "2"); velho = [t[0] for t in pot("RV1")["pinos"]]; api("editor/pot", {"nome": "RV1", "folha": "0", "pos": 20})
    j = espera(api("editor/rodar", {"dt": "1e-05", "tfim": "0.001", "nome": "pecas_2p"})); i = float(carrega(j)["i_LED1"][-1]); v3 = pot("RV1", r=pinos(3, nome="RV1")); v2 = pot("RV1", r=pinos(2, nome="RV1"))
    ok(velho == ["1", "2"] and abs(i - 3.2 / 2010) < 1e-6 and [(t[0], t[3]) for t in v3["pinos"]] == [("A", "vcc"), ("W", ""), ("B", "a")] and [(t[0], t[3]) for t in v2["pinos"]] == [("A", "vcc"), ("B", "a")] and v2["peca"] == {"R": 10e3, "pos": 20.0},
       f"o resistor variável de antes roda (2 kΩ: {1e3 * i:.4f} mA) e troca os pinos: {velho} → {[t[0] for t in v3['pinos']]} → {[t[0] for t in v2['pinos']]}")
    api("editor/novo", {"modo": "descartar"}); poe("POT", 10, 10, {}); poe("RVAR", 30, 10, {}); api("editor/copiar", {"nomes": ["POT1", "RV1"], "fios": [], "folha": "0"})
    ok(sorted(api("editor/colar", {"x": 10, "y": 30, "folha": "0"}).get("colado", [])) == ["POT2", "RV2"], "a cópia de um potenciômetro é o número seguinte (POT2)")
finally:
    if api("editor/rodada").get("estado") in ("rodando", "pausada"):
        api("editor/parar", {}); espera(api("editor/rodada"))
    api("editor/novo", {"modo": "descartar"}); api("editor/controle", {"controle": dict(BASE)})
    for p in pastas:
        shutil.rmtree(p, ignore_errors=True)
print("todos OK" if not falhas else f"{falhas} FALHA(S)", f"({total} checagens)")
raise SystemExit(1 if falhas else 0)
