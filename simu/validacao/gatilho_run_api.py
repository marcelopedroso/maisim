"""O gatilho armado num Run de verdade (instância de teste), perguntando como a página pergunta (a cada 0,4 s).
Com a tela curta o Run anda em quadros, e o que acontecia entre dois deles não chegava ao gatilho (22/12/2026: com a tela de
20 ms, 0 de 8 apertos do botão capturados):
1. o botão BT1 apertado 4 vezes, com a tela de 20 ms e o Único armado antes de cada uma: as 4 capturas, no instante do aperto,
   sem e com um controle em Python (que lê uma a uma); e as amostras em volta, para o Medir;
2. as amostras de uma captura são as da simulação: as mesmas de uma rodada com fim do mesmo circuito, no mesmo instante, com as
   perdas (a média de cada amostra);
3. sem ninguém esperando, o Run volta à velocidade de antes.
O perfil de teste não publica em Scope nenhum: o simulador sobe de novo publicando no da instância, e volta no fim."""
import json, os, shutil, struct, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
from _servidor import SCOPE_URL, SIMU_URL, ambiente
RAIZ = Path(__file__).resolve().parents[2]
B, SC = SIMU_URL + "/maisim/simu/", SCOPE_URL + "/maisim/scope/"
pastas, falhas, total = [], 0, 0


def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", "X-MaiSim": "1"})
    try:
        return json.loads(urllib.request.urlopen(q, timeout=300).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


def ok(c, t):
    global falhas, total
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c); total += 1


def cmd(op, *a):
    r = api("editor/cmd", {"op": op, "args": list(a)})
    if r.get("erro") or "ERRO" in r:
        ok(False, f"{op} {a}: {r}")


def ate(cond, seg=20, le=lambda: api("editor/rodada"), passo=0.03):
    fim = time.time() + seg
    while True:
        j = le()
        if cond(j) or time.time() > fim:
            return j
        time.sleep(passo)


def roda(nome, **k):
    j = api("editor/rodar", dict({"dt": "1e-05", "nome": nome}, **k))
    if j.get("ERRO") or j.get("erro"):
        ok(False, f"{nome}: {j}")
    j = ate(lambda j: (j.get("t") or 0) > 0 or j.get("estado") in ("erro", "fim", "parada"))
    p = Path(j.get("arquivo") or "")
    if j.get("arquivo"):
        pastas.append((p if p.is_absolute() else RAIZ / p).parent)
    return j


def anda(t, seg=15):
    """Espera o tempo simulado chegar a t; devolve onde ele está."""
    return ate(lambda j: j["t"] >= t, seg)["t"]


def para():
    api("editor/parar", {})
    return ate(lambda j: j.get("estado") not in ("rodando", "pausada", "preparando"), 30)


def reinicia(extra=""):
    subprocess.run([sys.executable, str(Path(__file__).with_name("reinicia.py"))], env=dict(os.environ, MAISIM_TESTE_EXTRA=extra), check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def meta_do_scope():
    """O meta da rodada que está no Scope, já com amostras; em 20 s sem ele, um erro (o Scope manda sinais de vida: esperaria sem fim)."""
    time.sleep(0.8); fim = time.time() + 20
    ev = urllib.request.urlopen(SC + "eventos", timeout=20)
    try:
        for ln in ev:
            if ln.startswith(b"data:") and b"_rodada_vivo" in ln:
                meta = json.loads(ln[5:]); break
            if time.time() > fim:
                raise RuntimeError("a rodada não chegou ao Scope em 20 s")
    finally:
        ev.close()
    while not ajuste(meta["_rodada_vivo"], meta["sinais"][0]["canal"]):   # (o meta vai antes das amostras: num computador lento, bem antes)
        if time.time() > fim:
            raise RuntimeError("as amostras não chegaram ao Scope em 20 s")
        time.sleep(0.1)
    return meta


def ajuste(rodada, fonte):
    """O que o Ajustar sugere para a fonte; None: o Scope ainda não tem (ou tem poucas) amostras dela."""
    try:
        return json.loads(urllib.request.urlopen(SC + "gatilho/ajuste?" + urllib.parse.urlencode({"rodada": rodada, "fonte": fonte}), timeout=20).read())["ajuste"]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise


def gatilho(**q):
    b = urllib.request.urlopen(SC + "gatilho?" + urllib.parse.urlencode(q), timeout=20).read()
    n = struct.unpack("<I", b[4:8])[0]
    return json.loads(b[8:8 + n])


def amostras(vigia, canais):
    b = urllib.request.urlopen(SC + "gatilho/amostras?" + urllib.parse.urlencode({"vigia": vigia, "canais": ",".join(canais)}), timeout=20).read()
    n = struct.unpack("<I", b[4:8])[0]; cab = json.loads(b[8:8 + n])
    return dict(zip(cab["canais"], np.frombuffer(b[8 + n:], "<f8").reshape(-1, cab["n"])))


BASE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": [], "atraso": {"modo": "logo", "tempo": 0}}
volta = ambiente().get("MAISIM_PUBLICA_SCOPE") == "nenhum"
if volta:
    reinicia(f"MAISIM_PUBLICA_SCOPE={SCOPE_URL}")
try:
    # 1. o botão
    api("editor/novo", {"modo": "descartar"})
    api("editor/ci", {"acao": "inserir", "id": "BOTAO", "x": 12, "y": 8, "folha": "0"})
    cmd("INNODE", "BT1", 0, "vcc"); cmd("INNODE", "BT1", 1, "n")
    cmd("CREATE", "U.1", 4, 12, "U"); cmd("SETP", "U.1", "type", 401); cmd("SETP", "U.1", "uDC", 5.0); cmd("INNODE", "U.1", 0, "vcc"); cmd("OUTNODE", "U.1", 0, "g")
    cmd("CREATE", "R.1", 24, 12, "R"); cmd("SETP", "R.1", "R", 1e4); cmd("INNODE", "R.1", 0, "n"); cmd("OUTNODE", "R.1", 0, "g")
    cmd("CREATE", "VOLT.1", 40, 4, "VOLT"); cmd("OUTNODE", "VOLT.1", 0, "v_n"); api("editor/mede", {"nome": "VOLT.1", "tipo": "V", "no1": "n", "no2": "g"})
    for rot, ctl in (("sem controle", {}), ("com controle em Python", {"ativo": True, "codigo": "def passo(t, m, p, e):\n    return {}\n"})):
        api("editor/controle", {"controle": dict(BASE, **ctl)})
        j = roda("gat_botao", tfim="0.02", amostras="2000", bancada="1", velocidade="1")
        alvo = next((v["alvo"] for v in j.get("vivos") or []), None); rod = meta_do_scope()["_rodada_vivo"]; pegos, cab, erros = 0, {}, []
        aj = ajuste(rod, "v_n")
        ok(aj and abs(aj.get("parado", 9)) < 0.01, f"{rot}: o Ajustar com o botão solto diz que a fonte está parada ({aj})")
        for i in range(4):
            q = dict(rodada=rod, fonte="v_n", canais="v_n", nivel=3, hist=0.1, janela=0.03, pre=0.2, modo="unico", desde=api("editor/rodada")["t"], pontos=300)
            c = ate(lambda c: c.get("vigiando"), 6, lambda: gatilho(**q), 0.4)
            # o Run avisa que vigia ainda no meio de um trecho começado antes, sem ela (até ~50 ms); o aperto que entra já na 1ª amostra que
            # ela vê não tem subida, e não é visto. Dois trechos adiante, com o pré-disparo inteiro (as amostras do último são conferidas)
            anda(api("editor/rodada")["t"] + 0.11)
            t0 = api("editor/rodada")["t"]
            api("editor/vivo", {"alvo": alvo, "valor": 1, "rodada": j["inicio"]}); time.sleep(0.03 * i)
            t1 = anda(t0 + 0.04)                          # apertado por mais que a janela, em tempo simulado (com carga o Run anda menos)
            api("editor/vivo", {"alvo": alvo, "valor": 0, "rodada": j["inicio"]})
            cab = ate(lambda c: c["estado"] == "disparo", 5, lambda: gatilho(**q), 0.4)
            bom = c.get("vigiando") is True and cab["estado"] == "disparo" and t0 - 0.3 < cab["t"][0] < t1 + 0.3
            pegos += bom
            if not bom:
                erros.append([api("editor/rodada").get("estado"), api("editor/rodada").get("erro"), c.get("estado"), c.get("vigiando"), cab["estado"], cab.get("t"), t0, t1])
        ok(pegos == 4, f"{rot}: tela de 20 ms, {pegos} de 4 apertos capturados pelo Único {erros or ''}")
        if cab.get("captura"):
            a = amostras(cab["vigia"], ["v_n"]); t, v = a["t"] - cab["t"][0], a["v_n"]
            ok(np.all(v[t < -2e-5] < 0.1) and np.all(v[t > 2e-5] > 4.9) and t[0] <= -0.006 and t[-1] >= 0.0239 and abs(np.diff(t) - 1e-5).max() < 1e-9,
               f"{rot}: as {t.size} amostras em volta, sem buraco: 0 V antes e 5 V depois")
        else:
            ok(False, f"{rot}: a captura veio da vigia: {cab}")
        para()
    api("editor/controle", {"controle": dict(BASE)})
    # num Run lento, o aperto antes de haver o pré-disparo inteiro (aqui 9 ms = 1,8 s, com a tela já dizendo "armado")
    j = roda("gat_lento", tfim="0.02", amostras="2000", bancada="1", velocidade="0.005"); rod = meta_do_scope()["_rodada_vivo"]
    alvo = next((v["alvo"] for v in j.get("vivos") or []), None); de = api("editor/rodada")["t"]
    q = dict(rodada=rod, fonte="v_n", canais="v_n", nivel=3, hist=0.1, janela=0.018, pre=0.5, modo="unico", desde=de, pontos=300)
    c = ate(lambda c: c.get("vigiando"), 6, lambda: gatilho(**q), 0.2); anda(api("editor/rodada")["t"] + 0.00055)   # (dois trechos, como acima)
    api("editor/vivo", {"alvo": alvo, "valor": 1, "rodada": j["inicio"]})
    cab = ate(lambda c: c["estado"] == "disparo", 12, lambda: gatilho(**q), 0.4); td = (cab.get("t") or [0])[0] - de
    ok(c.get("vigiando") is True and cab["estado"] == "disparo" and 0 < td < 0.009, f"Run a 0.005 s/s: o aperto {td * 1e3:.1f} ms depois de armar, com 9 de pré-disparo, capturado ({cab['estado']})")
    para()

    # 2. as amostras são as da simulação, com as perdas
    api("editor/abrir", {"arq": "exemplos/exemplo_buck_termico.ipes", "modo": "descartar"}); api("editor/controle", {"controle": dict(BASE)})
    j = roda("gat_perdas", dt="1e-06", tfim="0.002", amostras="400", bancada="1", velocidade="0.05")
    meta = meta_do_scope(); rod = meta["_rodada_vivo"]
    sinais = [s["canal"] for s in meta["sinais"]]; perdas = list(meta.get("media_intervalo") or [])
    fonte = next(s for s in sinais if s.startswith("i"))
    aj = ajuste(rod, fonte)
    q = dict(rodada=rod, fonte=fonte, canais=fonte, nivel=aj["nivel"], hist=aj["hist"], janela=0.0011, pre=0.3, modo="normal", n=1, pontos=300)
    # armado para dali a 30 ms (0,6 s de relógio): a tela de agora ainda não tem o disparo, e a vigia o pega. Se o Run só começou a
    # vigiar depois desse instante (um computador carregado), o disparo é o da tela, e vale: arma de novo, mais adiante
    for folga in (0.03, 0.1, 0.3):
        q.update(modo="unico", desde=api("editor/rodada")["t"] + folga)
        c = ate(lambda c: c.get("vigiando") or c["t"], 6, lambda: gatilho(**q), 0.1); a_tempo = bool(c.get("captura")) or bool(c.get("vigiando")) and api("editor/rodada")["t"] < q["desde"]
        c = ate(lambda c: c["estado"] == "disparo", 30, lambda: gatilho(**q), 0.4)
        if a_tempo:
            break
    ok(a_tempo and c["estado"] == "disparo" and c.get("captura"), f"o buck térmico: o Único armado para {folga * 1e3:.0f} ms adiante, capturado pela vigia ({c['estado']}, a tempo: {a_tempo}, t = {c.get('t')})")
    a = amostras(c["vigia"], perdas + [s for s in sinais if s not in perdas]) if c.get("captura") else None   # (até 12 por pedido)
    para()
    if a:
        tf = round(float(a["t"][-1]) / 5e-6) * 5e-6 + 5e-5
        j = roda("gat_perdas_fim", dt="1e-06", tfim=f"{tf:.6f}", amostras=str(round(tf / 5e-6) + 1))
        j = ate(lambda j: j.get("estado") not in ("rodando", "preparando"), 60)
        p = Path(j["arquivo"]); z = np.load(p if p.is_absolute() else RAIZ / p, allow_pickle=True)
        i = np.searchsorted(z["t"], a["t"] - 1e-7); dif = {}
        for s in a:
            x, y = np.asarray(z[s], dtype=float)[i], a[s]
            dif[s] = float(np.nanmax(np.abs(x - y)) / max(1e-12, np.nanmax(np.abs(x))))
        ok(max(dif.values()) < 1e-6 and len(dif) > len(perdas) and perdas and set(perdas) <= set(dif),
           f"{a['t'].size} amostras de {len(dif) - 1} sinais ({len(perdas)} perdas) iguais às da rodada com fim: a maior diferença é {max(dif.values()):.1e} {'' if max(dif.values()) < 1e-6 else dif}")

    # 3. ninguém esperando: a velocidade volta
    api("editor/abrir", {"arq": "exemplos/exemplo_buck_pi_blocos.ipes", "modo": "descartar"})
    j = roda("gat_ritmo", dt="1e-06", tfim="0.002", amostras="2000", bancada="1"); meta = meta_do_scope(); rod, fonte = meta["_rodada_vivo"], meta["sinais"][0]["canal"]

    def ritmo(seg=1.5):
        a_, t_ = api("editor/rodada")["t"], time.monotonic(); time.sleep(seg); b_ = api("editor/rodada")["t"]
        return (b_ - a_) / (time.monotonic() - t_)
    solto = ritmo()
    q = dict(rodada=rod, fonte=fonte, canais=fonte, nivel=1e9, hist=0, janela=0.002, pre=0.1, modo="unico", desde=0, pontos=300)
    c = ate(lambda c: c.get("vigiando"), 6, lambda: gatilho(**q), 0.4); armado = ritmo()
    time.sleep(11); depois = ritmo()
    for _ in range(3):                                    # num computador carregado, o Run todo engasga por um segundo: vale o melhor de até 4 trechos
        depois = max(depois, ritmo()) if depois <= 0.4 * solto else depois
    ok(c.get("vigiando") and armado > 0.01 and depois > 0.4 * solto, f"o Run solto a {solto:.2f} s/s, armado a {armado:.2f}, e 11 s depois de ninguém esperar, {depois:.2f}")
    para()
finally:
    api("editor/parar", {}); api("editor/controle", {"controle": dict(BASE)}); api("editor/novo", {"modo": "descartar"})
    for p_ in set(pastas):
        shutil.rmtree(p_, ignore_errors=True)
    if volta:
        reinicia()
print(f"\n{total - falhas}/{total}")
sys.exit(1 if falhas else 0)
