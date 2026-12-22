"""O gatilho no Run com a tela curta (scope/gatilho.py, Vigia; scope/publica.py; as rotas do scope), sem o MaiSim no ar. Entre um
quadro e outro a rodada anda sem trazer as amostras, e o aperto de um botão caía ali: o Único ficava armado para sempre
(22/12/2026: 0 de 8 apertos com a tela de 20 ms).
- a vigia, em sinais feitos aqui: os mesmos disparos da conta de uma vez só, em blocos de qualquer tamanho e amostras avulsas; a
  histerese lembrada de um bloco para o outro; a captura com todos os sinais em volta do disparo; o pré-disparo inteiro depois do
  clique; "qualquer"; o Normal que segue vigiando, com descanso, e larga uma fonte que dispara em todo quadro; a memória fixa;
- num scope de verdade (porta livre) com um publicador de verdade: o Único avisa que está armando, arma, e recebe um disparo que só
  passou no salto, por uma janela maior que a tela; as amostras dele para o Medir; o Normal idem, com a persistência; quem para de
  perguntar deixa de ser vigiado; a janela grande demais avisa; a rodada com fim não muda."""
import json, os, socket, struct, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "scope")]
import gatilho as g  # noqa: E402
import publica  # noqa: E402
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def ped(**k):
    return dict(dict(id="a", fonte="v", borda="subida", nivel=0.0, hist=0.1, antes=0.002, depois=0.008, espaco=0.0, modo="unico", desde=0.0), **k)


rng = np.random.default_rng(7)
dt = 1e-5
t = np.arange(60_000) * dt
v = np.sin(2 * np.pi * 7 * t) + 0.03 * np.sin(2 * np.pi * 9e3 * t)           # lento, com ondulação: a histerese importa
w = np.arange(t.size, dtype=float)


def da_vigia(vig, blocos):
    """Entrega t, v, w à vigia em pedaços (um tamanho 1..n; os de até 5 amostras, avulsas) e devolve o que ela pegou."""
    i, saiu = 0, []
    while i < t.size:
        n = int(blocos())
        s = slice(i, i + n)
        if n <= 5:
            for j in range(i, min(i + n, t.size)):
                vig.amostra({"t": float(t[j]), "v": float(v[j]), "w": float(w[j])})
        else:
            vig.bloco({"t": t[s], "v": v[s], "w": w[s]})
        i += n
        saiu += vig.prontas; vig.prontas = []
    vig.olha()
    return saiu + vig.prontas


# 1. a vigia dá os mesmos disparos da conta de uma vez só
for borda in g.BORDAS:
    certo = g.disparos(t, v, 0.2, borda, 0.1)
    certo = certo[(certo - 0.002 >= 0.15) & (certo + 0.008 <= t[-1])]
    difs = []
    for _ in range(12):
        vig = g.Vigia(0.02); vig.poe([ped(borda=borda, nivel=0.2, desde=0.15)])
        teto = int(rng.choice([3, 40, 700, 9000]))
        s = da_vigia(vig, lambda: rng.integers(1, teto + 1))
        difs.append(abs(s[0]["t"] - certo[0]) if len(s) == 1 else 9)
    ok(max(difs) < 1e-9 and not vig.ativa, f"{borda}: em 12 divisões em blocos, o 1º disparo depois do clique é o mesmo ({certo[0] * 1e3:.4f} ms), uma vez só")
L = s[0]["lote"]
ok(set(L) == {"t", "v", "w"} and L["t"][0] <= s[0]["t"] - 0.002 and L["t"][-1] >= s[0]["t"] + 0.008 and L["t"].size <= 1006
   and np.array_equal(L["w"], np.arange(L["w"][0], L["w"][0] + L["w"].size)) and np.allclose(L["v"], v[L["w"].astype(int)]),
   f"a captura tem todos os sinais, da janela inteira e sem buraco ({L['t'].size} amostras)")
# armada longe do nível, muito antes do disparo (o lado fica lembrado sem as amostras)
vig = g.Vigia(0.02); vig.poe([ped(nivel=1.0, hist=0.5)])
rampa = np.concatenate([np.zeros(10), np.full(30_000, 0.8), np.linspace(0.8, 2, 5000)]); tr = np.arange(rampa.size) * dt
for i in range(0, rampa.size, 500):
    vig.bloco({"t": tr[i:i + 500], "v": rampa[i:i + 500]})
ok(len(vig.prontas) == 1 and abs(vig.prontas[0]["t"] - g.disparos(tr, rampa, 1.0, "subida", 0.5)[0]) < 1e-9, "a histerese lembra o lado 300 ms depois, sem as amostras dele")
# a memória: 3 milhões de amostras sem disparo
vig = g.Vigia(0.02); vig.poe([ped(nivel=9.0)]); maior = 0
for i in range(300):
    vig.bloco({"t": (i * 10_000 + np.arange(10_000)) * dt, "v": np.zeros(10_000)}); maior = max(maior, sum(b["t"].size for b in vig.blocos))
ok(maior <= 30_000 and vig.ativa, f"armada por 3 milhões de amostras, guarda no máximo {maior}")
# o Normal: segue vigiando, com descanso; a fonte que dispara em todo quadro é largada
vig = g.Vigia(0.002); vig.poe([ped(modo="normal", nivel=0.2)])
pegos = []
for i in range(0, t.size, 5000):
    vig.bloco({"t": t[i:i + 5000], "v": v[i:i + 5000], "w": w[i:i + 5000]}); pegos += vig.prontas; vig.prontas = []; time.sleep(0.06)
ok(len(pegos) >= 2 and vig.ativa and not vig.densos and np.all(np.diff([p["t"] for p in pegos]) >= 0.008), f"Normal: {len(pegos)} capturas de uma fonte lenta, e segue vigiando")
vig = g.Vigia(0.06); vig.poe([ped(modo="normal", nivel=0.2)]); vig.bloco({"t": t, "v": np.sin(2 * np.pi * 50 * t), "w": w})
ok(len(vig.prontas) == 1 and vig.densos == ["a"] and not vig.ativa, "Normal: com 3 disparos por tela, larga o pedido (os quadros já os mostram)")
rep = np.zeros(t.size); rep[20_000:20_080] = 5; rep[20_120:20_200] = 5; rep[20_260:20_500] = 5      # o botão repica: três subidas em 3 ms
for borda in ("subida", "qualquer"):
    vig = g.Vigia(0.02); vig.poe([ped(modo="normal", nivel=2.5, borda=borda)])
    for i in range(0, t.size, 1000):
        vig.bloco({"t": t[i:i + 1000], "v": rep[i:i + 1000]})
    ok(len(vig.prontas) == 1 and vig.ativa and not vig.densos, f"Normal, {borda}: um botão que repica é um evento só, e o pedido segue de pé")
vig = g.Vigia(0.02); q_ = ped(nivel=2.5); vig.poe([q_]); vig.bloco({"t": t, "v": rep}); vig.poe([q_]); vig.bloco({"t": t + 1, "v": rep}); n1 = len(vig.prontas)
vig.poe([]); vig.poe([q_]); vig.bloco({"t": t + 2, "v": rep})
ok(n1 == 1 and len(vig.prontas) == 2, "o Único que já disparou não arma de novo enquanto o scope ainda o lista")
vig = g.Vigia(0.02); vig.poe([ped(modo="normal", nivel=0.2, antes=0.004, depois=0.036)]); vig.bloco({"t": t, "v": np.sin(2 * np.pi * 200 * t), "w": w})
ok(len(vig.prontas) == 1 and vig.ativa and not vig.densos, "Normal com a janela maior que a tela: nenhum quadro a tem inteira, e o pedido não é largado")
vig = g.Vigia(0.02); vig.poe([ped(nivel=0.2, desde=0.15)]); vig.poe([ped(nivel=0.2, desde=0.15, medir=0.03)]); s = da_vigia(vig, lambda: 700)
ok(len(s) == 1 and s[0]["lote"]["t"][-1] >= s[0]["t"] + 0.03, "com o Medir lendo além da janela, a captura vai até o fim dele (mudado com o pedido já armado)")
tams = {g.calcula(1000 + a + np.arange(2004) * dt, np.zeros(2004), {}, {"janela": 0.02, "pre": 0.1, "nivel": 0, "borda": "subida", "hist": 0, "holdoff": 0, "modo": "auto", "n": 1, "pontos": 1500})["x"].size
        for a in rng.uniform(0, 9, 60)}
ok(len(tams) == 1, f"o eixo da varredura tem sempre o mesmo tamanho, seja qual for o instante ({tams})")
ok(g.vigia_cabe(0.02, 1e-6, 16) and not g.vigia_cabe(1.0, 1e-6, 1) and not g.vigia_cabe(0.19, 1e-6, 60), "o que cabe numa captura: por sinal e no total")

# 2. num scope de verdade
s_ = socket.socket(); s_.bind(("127.0.0.1", 0)); PORTA = s_.getsockname()[1]; s_.close()
TMP = Path(tempfile.mkdtemp(prefix="maisim_vigia_"))
amb = dict(os.environ, MAISIM_PORTA_SCOPE=str(PORTA), MAISIM_RODADAS=str(TMP / "rodadas"), MAISIM_DADOS=str(TMP / "dados"), MAISIM_CACHE=str(TMP / "cache"), MAISIM_SCOPE_PASTAS=str(TMP))
srv = subprocess.Popen([sys.executable, str(R / "scope" / "servidor.py")], env=amb, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
BASE = f"http://127.0.0.1:{PORTA}/maisim/scope/"


def pede(rota, q=None):
    try:
        with urllib.request.urlopen(BASE + rota + ("?" + urllib.parse.urlencode(q) if q else ""), timeout=20) as r_:
            return r_.status, r_.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def le(b):
    n = struct.unpack("<I", b[4:8])[0]; cab = json.loads(b[8:8 + n]); d = np.frombuffer(b[(8 + n + 3) // 4 * 4:], "<f4")
    x = d[:cab["n_x"]]; k = len(cab["canais"])
    return cab, x, [[d[cab["n_x"] * (1 + i * k + j):cab["n_x"] * (2 + i * k + j)] for j in range(k)] for i in range(len(cab["t"]))]


def amostras(b):
    """A resposta do gatilho/amostras: (cabeçalho, {canal: vetor})."""
    n = struct.unpack("<I", b[4:8])[0]; cab = json.loads(b[8:8 + n]); d = np.frombuffer(b[8 + n:], "<f8").reshape(-1, cab["n"])
    return cab, dict(zip(cab["canais"], d))


class Run:
    """Um Run de tela curta (20 ms), como o laço do simu: um quadro por período e, no meio, o salto (em resolução cheia só com
    alguém atento). A fonte é 0, com um pulso de 5 ms (e v2 = 2 × ela) onde se pede."""
    def __init__(self):
        self.pub = publica.PublicadorScope(BASE.rstrip("/"), {"planta": "gecko-maisim", "rotulo": "run", "dt": dt, "bancada": {"janela": 2000}}, periodo=0.05, janela=2000)
        self.k, self.pulsos = 0, []

    def fonte(self, n):
        tt = (self.k + np.arange(n)) * dt; self.k += n
        y = np.zeros(n)
        for a in self.pulsos:
            y[(tt >= a) & (tt < a + 0.005)] = 5.0
        return {"t": tt, "v": y, "v2": 2 * y}

    def periodo(self, no_salto=(), no_quadro=()):
        self.pulsos += [self.k * dt + a for a in no_quadro]
        self.pub.quadro_novo(); q = self.fonte(2000)
        for i in range(2000):
            self.pub.amostra({c: float(x[i]) for c, x in q.items()})
        self.pulsos += [self.k * dt + a for a in no_salto]     # o que se pede cai no salto, longe do quadro
        for _ in range(4):
            c = self.fonte(5000)
            (self.pub.bloco_atento(c) if self.pub.atento() else self.pub.salto({k_: float(x[-1]) for k_, x in c.items()}))
            time.sleep(0.03)

    def ate(self, cond, q, n=20):
        for _ in range(n):
            self.periodo(); cab = le(pede("gatilho", q)[1])
            if cond(cab[0]):
                break
        return cab


try:
    for _ in range(100):
        try:
            if pede("rodadas")[0] == 200:
                break
        except OSError:
            time.sleep(0.1)
    run = Run(); rod = run.pub.rodada
    run.periodo(); run.periodo()
    q = {"rodada": rod, "fonte": "v", "canais": "v,v2,nada", "nivel": 2.5, "hist": 0.1, "janela": 0.03, "pre": 0.2, "modo": "unico", "desde": run.k * dt, "pontos": 300}
    c0 = le(pede("gatilho", q)[1])[0]
    ok(c0["estado"] == "armado" and c0["vigiando"] is False, f"Único: no 1º pedido, armando ({c0['estado']}, vigiando {c0['vigiando']})")
    c1 = run.ate(lambda c: c.get("vigiando"), q)[0]
    ok(c1["estado"] == "armado" and c1["vigiando"] is True, "e logo armado: o Run vigia")
    run.periodo(no_salto=[0.03]); ta = run.pulsos[-1]
    c2, x, vs = run.ate(lambda c: c["estado"] == "disparo", q)
    no = lambda i, tt: float(vs[0][i][np.argmin(np.abs(x - tt))])
    ok(c2["estado"] == "disparo" and c2["captura"] and abs(c2["t"][0] - ta) < 2 * dt and abs(x[0] + 0.006) < 1e-4 and abs(x[-1] - 0.024) < 1e-4
       and (no(0, -0.002), no(0, 0.002), no(1, 0.002), no(0, 0.01)) == (0, 5, 10, 0) and c2["faltam"] == ["nada"],
       f"o pulso que só passou no salto é capturado, numa janela de 30 ms (a tela tem 20): t = {c2['t'][0]:.5f} s, o pulso foi em {ta:.5f}")
    st, b = pede("gatilho/amostras", {"vigia": c2["vigia"], "canais": "v,nada"}); am, d = amostras(b)
    ok(st == 200 and am["disparo"] == c2["t"][0] and list(d) == ["t", "v"] and d["t"].size >= 3000 and d["v"].max() == 5, f"as amostras dela, para o Medir ({d['t'].size})")
    run.periodo()
    ok(not run.pub.atento(), "capturado, o Run volta a pular (ninguém mais espera)")
    ok(pede("gatilho/amostras", {"vigia": "nada"})[0] == 404, "uma captura que não existe: 404")
    # o Normal, com a persistência
    qn = dict(q, modo="normal", n=2, nivel=2.4); qn.pop("desde")
    c = run.ate(lambda c: c.get("vigiando"), qn)[0]
    ok(c["estado"] == "esperando" and c["vigiando"], "Normal sem disparo na tela: espera, vigiando")
    ts = []
    for _ in range(3):
        run.periodo(no_salto=[0.04]); ts.append(run.pulsos[-1])
        for _ in range(4):
            run.periodo()
    c, x, vs = le(pede("gatilho", qn)[1])
    ok(c["estado"] == "disparo" and np.allclose(c["t"], ts[-2:], atol=2 * dt) and len(vs) == 2, f"três pulsos no salto: as duas varreduras mais novas ({[round(x_, 4) for x_ in c['t']]})")
    qa, qb = dict(qn, n=8), dict(qn, n=1)      # dois painéis com o mesmo gatilho e persistências diferentes
    na, nb = [len(le(pede("gatilho", q_)[1])[0]["t"]) for q_ in (qa, qb)]; na2 = len(le(pede("gatilho", qa)[1])[0]["t"])
    ok((na, nb, na2) == (3, 1, 3), f"a persistência é de cada painel: {na}, {nb} e {na2} varreduras")
    # o disparo que já estava na tela quando a vigia começou
    for _ in range(2):
        run.periodo()
    q4 = dict(q, nivel=2.3, janela=0.01, desde=run.k * dt); pede("gatilho", q4); run.periodo(no_quadro=[0.006]); ta = run.pulsos[-1]
    c = le(pede("gatilho", q4)[1])[0]
    ok(c["estado"] == "disparo" and abs(c["t"][0] - ta) < 2 * dt and not c.get("captura"), f"o disparo que chegou à tela antes de a vigia começar também vale (Único: {c['estado']})")
    # a janela maior que a tela, com um disparo em todo quadro
    q5 = dict(qn, nivel=2.2, janela=0.04, pre=0.1, n=1)
    for _ in range(8):
        run.periodo(no_quadro=[0.004], no_salto=[0.02, 0.09, 0.16]); c = le(pede("gatilho", q5)[1])[0]
        if c["t"]:
            break
    ok(c["estado"] == "disparo" and c.get("captura"), f"Normal com a janela de 40 ms, a tela de 20 e disparos em todo quadro: {c['estado']}")
    # a janela grande demais
    c = le(pede("gatilho", dict(q, janela=3.0, desde=run.k * dt))[1])[0]
    ok(c["estado"] == "armado" and c.get("demais"), "a janela que não cabe numa captura avisa")
    # armar com o Run pausado: nenhuma amostra vai, e mesmo assim o pedido chega a ele
    q7 = dict(q, nivel=2.05, desde=run.k * dt); c = [le(pede("gatilho", q7)[1])[0].get("vigiando")]; time.sleep(1.6); c.append(le(pede("gatilho", q7)[1])[0].get("vigiando"))
    run.periodo(no_salto=[0.01]); ta = run.pulsos[-1]; c7 = run.ate(lambda c: c["estado"] == "disparo", q7, 3)[0]
    ok(c == [False, True] and c7["estado"] == "disparo" and abs(c7["t"][0] - ta) < 2 * dt, f"armado com o Run pausado, ele já volta vigiando ({c})")
    # pausar, armar, apertar e continuar: o disparo é o 1º passo da volta (o pré-disparo falta, a não ser que outro painel já vigiasse)
    run.periodo(); run.periodo(); q9 = dict(q, nivel=2.06, desde=run.k * dt); pede("gatilho", q9); time.sleep(1.8); pede("gatilho", q9)
    run.periodo(no_quadro=[0.0]); ta = run.pulsos[-1]; c9, x, vs = run.ate(lambda c: c["estado"] == "disparo", q9, 3)
    ok(c9["estado"] == "disparo" and abs(c9["t"][0] - ta) < 2 * dt and not vs[0][0][0] > 0 and np.nanmax(vs[0][0]) == 5, f"pausar, armar, apertar e continuar: pego no 1º passo ({c9['estado']})")
    # o Run pausado (nenhum envio) segue armado
    q6 = dict(q, nivel=2.1, vive=60, desde=run.k * dt); run.ate(lambda c: c.get("vigiando"), q6); publica.ATENTO_S = 0.3; time.sleep(0.8)
    a6 = run.pub.atento(); run.periodo(no_salto=[0.01]); ta = run.pulsos[-1]; c = run.ate(lambda c: c["estado"] == "disparo", q6, 3)[0]
    ok(a6 and c["estado"] == "disparo" and abs(c["t"][0] - ta) < 2 * dt, "pausado por mais que o prazo, o Run segue armado e pega o disparo da volta")
    # quem para de perguntar deixa de ser vigiado
    q3 = dict(q, desde=run.k * dt); run.ate(lambda c: c.get("vigiando"), q3); a1 = run.pub.atento()
    fim = time.monotonic() + 14
    while run.pub.atento() and time.monotonic() < fim:
        run.periodo()
    ok(a1 and not run.pub.atento(), "a página que fechou: em ~10 s o Run para de vigiar")
    # outra rodada no ao vivo: nada se acumula
    q8 = dict(qn, nivel=2.02); run.ate(lambda c: c.get("vigiando"), q8); a1 = run.pub.vigia.ativa
    run.pub.cedida, run.pub.prox_retoma = True, time.monotonic() + 60; run.periodo(no_salto=[0.01]); run.periodo(no_salto=[0.01])
    ok(a1 and not run.pub.vigia.ativa and not run.pub.disparos and not run.pub.vigia.prontas, "com outra rodada no ao vivo, o Run para de vigiar e não guarda capturas")
    run.pub.cedida = False
    run.pub.fecha()
    c = le(pede("gatilho", dict(q, desde=run.k * dt + 9))[1])[0]
    ok(c["estado"] == "armado" and "vigiando" not in c, "o Run que acabou não arma ninguém")
    p = publica.PublicadorScope(BASE.rstrip("/"), {"planta": "gecko-maisim", "rotulo": "com fim", "dt": dt}, periodo=0.05)
    for i in range(3000):
        p.amostra({"t": i * dt, "v": 5.0 * (i > 1500)})
    time.sleep(0.3); c = le(pede("gatilho", dict(q, rodada=p.rodada, desde=0.0, janela=0.01))[1])[0]; p.fecha()
    ok(c["estado"] == "disparo" and "vigia" not in c and not p.atento(), "a rodada com fim segue como antes: todas as amostras estão no scope")
finally:
    srv.terminate()
    try:
        srv.wait(timeout=10)
    except subprocess.TimeoutExpired:
        srv.kill()
    err = srv.stderr.read().decode(errors="replace")
    ok("Traceback" not in err, "o servidor sem erro" + (f": {err[-900:]}" if "Traceback" in err else ""))
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)
print("todos OK" if not falhas else f"{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
