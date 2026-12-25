"""O gatilho no Run com a tela curta (scope/gatilho.py, Vigia; scope/publica.py; as rotas do scope), sem o MaiSim no ar. Entre um
quadro e outro a rodada anda sem trazer as amostras, e o aperto de um botão caía ali: o Único ficava armado para sempre
(22/12/2026: 0 de 8 apertos com a tela de 20 ms).
- a vigia, em sinais feitos aqui: os mesmos disparos da conta de uma vez só, em blocos de qualquer tamanho e amostras avulsas; a
  histerese lembrada de um bloco para o outro; a captura com todos os sinais em volta do disparo; o pré-disparo inteiro depois do
  clique; "qualquer"; o Normal que segue vigiando, com descanso, e larga uma fonte que dispara em todo quadro; a memória fixa;
- num scope de verdade (porta livre) com um publicador de verdade: o Único avisa que está armando, arma, e recebe um disparo que só
  passou no salto, por uma janela maior que a tela; as amostras dele para o Medir; o Normal idem, com a persistência; quem para de
  perguntar deixa de ser vigiado; a janela grande demais avisa; a rodada com fim não muda."""
import json, os, socket, struct, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
from collections import deque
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
for borda in ("subida", "descida", "qualquer"):
    certo = g.disparos(t, v, 0.2, borda, 0.1)
    certo = certo[(certo >= 0.15) & (certo + 0.008 <= t[-1])]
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
# o aperto logo depois de armar, antes de haver o pré-disparo inteiro (num Run lento são segundos com a tela dizendo "armado")
def dos_dois(sinal, desde=0.1, dados=None, janela=0.01, pre=0.2, nivel=2.5, parou=False, **k):
    """O instante que a vigia pega (em blocos sorteados) e o que a tela daria (calcula), com as amostras de "dados" em diante (o
    normal: desde o clique): (vigia, tela, a 1ª amostra da captura)."""
    c0 = int(round((desde if dados is None else dados) / dt)); tt = np.arange(sinal.size) * dt
    q = ped(nivel=nivel, desde=desde, antes=janela * pre, depois=janela - janela * pre, **k)
    vig = g.Vigia(0.02); vig.poe([q]); i_ = c0
    while i_ < sinal.size:
        n = int(rng.choice([1, 7, 90, 1500, 6000])); vig.bloco({"t": tt[i_:i_ + n], "v": sinal[i_:i_ + n]}); i_ += n
    r = g.calcula(tt[c0:], sinal[c0:], {"v": sinal[c0:]}, {"nivel": nivel, "borda": q["borda"], "hist": q["hist"], "janela": janela, "pre": pre, "holdoff": 0, "modo": "unico",
                                                          "n": 1, "pontos": 1001, "desde": desde, "parou": parou})
    v_ = vig.prontas[0] if vig.prontas else None
    return v_ and v_["t"], float(r["t"][0]) if len(r["t"]) else None, v_ and float(v_["lote"]["t"][0])


def pulsos(*pares, n=30_000):
    s_ = np.zeros(n)
    for a, b in pares:
        s_[a:b] = 5.0
    return s_


perto = lambda x_, y_, tol=2 * dt: x_ is not None and abs(x_ - y_) < tol
pv, pt, ini = dos_dois(pulsos((10_100, 12_000)))                                      # armado em 100 ms, o aperto em 101 (o pré-disparo: 2)
ok(perto(pv, 0.101) and perto(pt, pv, 1e-9), f"o aperto 1 ms depois de armar, com 2 ms de pré-disparo: pego ({pv}, na tela {pt})")
pv, pt, ini = dos_dois(pulsos((10_100, 10_500)), borda="qualquer")
ok(perto(pv, 0.101) and pt == pv, f"com as duas bordas, o aperto, e não a soltura 4 ms depois ({pv}, {pt})")
pv, pt, ini = dos_dois(pulsos((11_000, 12_000), (17_000, 18_000)), janela=0.1)
ok(perto(pv, 0.11) and pt == pv, f"apertar de novo antes de a captura aparecer não troca o 1º aperto pelo 2º ({pv}, {pt})")
pv, pt, ini = dos_dois(pulsos((11_000, 12_000), (17_000, 18_000), n=19_500), janela=0.1, parou=True)
ok(perto(pt, 0.11), f"com o Run pausado, a varredura inteira do 1º aperto aparece, sem esperar mais amostras ({pt})")
pv, pt, ini = dos_dois(pulsos(*[(k, k + 50) for k in range(50, 30_000, 100)]))          # 1 kHz
ok(perto(pv, 0.1025) and pt == pv and ini <= pv - 0.002, f"num sinal que se repete, o 1º com a janela cheia ({pv}, {pt})")
pior = {}
for f0, per, pre in ((60, 2, 0.5), (60, 2, 0.9), (50, 1, 0.5), (50, 2, 0.5), (60, 2, 0.1), (120, 4, 0.8)):
    janela, seno, falta = round(per / f0, 5 if f0 == 60 else 9), np.sin(2 * np.pi * f0 * np.arange(60_000) * dt), []
    for _ in range(25):
        de = float(rng.uniform(0.1, 0.13)); pv, pt, ini = dos_dois(seno, desde=de, janela=janela, pre=pre, nivel=0.0, hist=0.05)
        falta.append(9 if pv is None or pt is None or abs(pv - pt) > 1e-9 else max(0, ini - (pv - janela * pre)) / janela)
    pior[f"{f0} Hz, {per} períodos, {pre:.0%}"] = max(falta)
ok(max(pior.values()) < 1e-3, f"uma rede em regime, armada em qualquer instante: a janela sempre cheia ({'; '.join(f'{k}: falta {v:.1%}' for k, v in pior.items())})")
tq = np.concatenate([np.arange(a, a + 0.02, dt) for a in (0.0803, 0.3003, 0.5203)]); vq = (np.mod(tq, 1e-3) >= 5e-4) * 5.0     # quadros de 20 ms
r = g.calcula(tq, vq, {"v": vq}, {"nivel": 2.5, "borda": "subida", "hist": 0.1, "janela": 0.01, "pre": 0.2, "holdoff": 0, "modo": "unico", "n": 1, "pontos": 1001, "desde": 0.11})
ok(len(r["t"]) == 1 and r["t"][0] - 0.002 >= 0.3003 - dt and r["t"][0] < 0.31, f"entre dois quadros não há amostra: num sinal que se repete, a varredura inteira do quadro ({r['t']})")
vig = g.Vigia(0.02); vig.poe([ped(nivel=2.5, desde=0.1)], {"t": 0.1, "v": 0.0}); onda = pulsos(*[(k, k + 50) for k in range(50, 30_000, 100)])
vig.bloco({"t": np.arange(10_001, 14_000) * dt, "v": onda[10_001:14_000]})
ok(len(vig.prontas) == 1 and perto(vig.prontas[0]["t"], 0.1025), f"armado com o Run pausado, num sinal que se repete: também a janela cheia ({vig.prontas and vig.prontas[0]['t']})")
vig = g.Vigia(0.0); vig.poe([ped(modo="normal", nivel=2.5, antes=2.5e-3, depois=5e-3, desde=None)]); degraus = pulsos((99, 150), (199, 260), n=300)
for k in range(300):                                                                   # uma amostra por envio, a cada 1 ms
    vig.bloco({"t": np.array([k * 1e-3]), "v": degraus[k:k + 1]}); time.sleep(0.006)
ok(len(vig.prontas) == 2 and all(p["lote"]["t"][0] <= p["t"] - 2.5e-3 for p in vig.prontas), f"uma amostra por envio (o Run bem lento): os dois degraus, com o pré-disparo ({[p['t'] for p in vig.prontas]})")
iguais, n_pegos, antes_ = 0, 0, 0
for _ in range(400):
    c_ = np.cumsum(rng.integers(3, int(rng.choice([60, 700, 6000])), 40)); c_ = c_[c_ < 29_000]; de = float(rng.uniform(0, 0.2))
    pv, pt, ini = dos_dois(pulsos(*zip(c_[::2], c_[1::2])), borda=str(rng.choice(g.BORDAS[:3])), desde=de, dados=float(rng.uniform(0, de)) if rng.random() < 0.5 else None,
                           pre=float(rng.choice([0, 0.1, 0.5, 0.9, 1])))
    iguais += pv == pt or perto(pv, pt or 9, 1e-9); n_pegos += pv is not None; antes_ += pv is not None and pv < de - 1e-9
ok(iguais == 400 and n_pegos > 60 and not antes_, f"a vigia e a tela dão o mesmo disparo em {iguais} de 400 sinais sorteados ({n_pegos} com disparo, nenhum de antes de armar)")
vig = g.Vigia(0.02); vig.poe([ped(modo="normal", nivel=2.5, desde=None)]); vig.bloco({"t": np.arange(5000) * dt, "v": pulsos((100, 900), n=5000)})
ok(len(vig.prontas) == 1 and perto(vig.prontas[0]["t"], 0.001) and vig.ativa, "Normal: o 1º disparo também vale sem o pré-disparo inteiro, e segue vigiando")

# o botão que repica (três subidas em 0,8 ms) e o aperto seguinte não são um sinal que se repete; com blocos de qualquer tamanho
def decide(sinal, bloco, janela, pre, desde=0.1, borda="subida", modo="unico", **k):
    """Os disparos da vigia, com blocos deste tamanho, e quanto falta à esquerda do 1º (em janelas)."""
    c0, espera = int(round(desde / dt)), g.VIGIA_ESPERA
    vig = g.Vigia(0.0); vig.poe([ped(nivel=2.5, desde=desde, antes=janela * pre, depois=janela - janela * pre, borda=borda, modo=modo, **k)])
    g.VIGIA_ESPERA = 0.0
    for i_ in range(c0, sinal.size, bloco):
        vig.bloco({"t": np.arange(i_, min(i_ + bloco, sinal.size)) * dt, "v": sinal[i_:i_ + bloco]})
    g.VIGIA_ESPERA = espera
    q_ = vig.prontas[0] if vig.prontas else None
    return [round(v_["t"], 4) for v_ in vig.prontas], q_ and max(0.0, float(q_["lote"]["t"][0]) - q_["t"] + janela * pre) / janela


repica = lambda k: [(k, k + 20), (k + 40, k + 60), (k + 80, k + 1000)]
r = [decide(pulsos(*repica(10_100), *repica(16_000), n=45_000), b_, 0.1, 0.2)[0] for b_ in (100, 2500, 20_000)]
ok(all(len(x_) == 1 and perto(x_[0], 0.101) for x_ in r), f"o botão repica e é apertado de novo na mesma janela: o 1º aperto, com qualquer bloco ({r})")
r = [decide(pulsos(*repica(10_100), (30_000, 31_000), n=60_000), b_, 0.1, 0.2)[0] for b_ in (100, 2500, 40_000)]
ok(all(len(x_) == 1 and perto(x_[0], 0.101) for x_ in r), f"e com o outro aperto duas janelas depois, num Run rápido (tudo num bloco) ou lento ({r})")
fase, falta = np.mod(np.arange(60_000) * dt * 60, 1.0), {}
for nome, onda in (("dois pulsos por período, a 60°", (fase < 0.05) | ((fase > 1 / 6) & (fase < 1 / 6 + 0.05))), ("três", (fase < 0.05) | ((fase > 0.1) & (fase < 0.15)) | ((fase > 0.5) & (fase < 0.55)))):
    for per in (1.0, 1.5, 2.0) if nome != "três" else (2.0, 3.0):
        falta[f"{nome}, janela de {per:g}"] = max(decide(onda * 5.0, int(b_), per / 60, float(p_), desde=float(rng.uniform(0.1, 0.12)))[1] or 0 for b_ in (100, 5000) for p_ in (0.1, 0.5, 0.9) for _ in range(6))
ok(max(falta.values()) < 1e-3, f"os pulsos duplos de um tiristor: a janela sempre cheia ({'; '.join(f'{k_}: falta {v_:.0%}' for k_, v_ in falta.items())})")
wt_ = 2 * np.pi * 60 * np.arange(60_000) * dt
falta = {}
for mf in (18, 30, 60):                                                               # vab de três níveis: ~mf / 2 pulsos positivos e meio ciclo sem nenhum
    tri = np.abs(np.mod(np.arange(60_000) * dt * 60 * mf, 1.0) * 2 - 1); onda = ((0.8 * np.sin(wt_) > tri) * 1.0 - (-0.8 * np.sin(wt_) > tri)) * 5.0
    for per in (1.0, 2.0) if mf > 18 else (2.0,):
        falta[f"mf {mf}, janela de {per:g}"] = max(decide(onda, int(b_), per / 60, float(p_), desde=0.1 + f_ / 60 / 20)[1] or 0 for b_ in (100, 5000) for p_ in (0.5, 0.9) for f_ in range(20))
ok(max(falta.values()) < 1e-3, f"a tensão de um inversor SPWM de três níveis (muitos pulsos e uma pausa): a janela sempre cheia ({'; '.join(f'{k_}: falta {v_:.0%}' for k_, v_ in falta.items())})")
muito = lambda k: [(k + 40 * j, k + 40 * j + 20) for j in (0, 1, 3, 4, 7, 9)] + [(k + 440, k + 1500)]
r = [decide(pulsos(*muito(10_100), *muito(17_000), n=60_000), b_, 0.1, 0.2)[0] for b_ in (100, 5000, 40_000)]
ok(all(len(x_) == 1 and perto(x_[0], 0.101) for x_ in r), f"dois apertos que repicam muito (sete subidas cada): o 1º ({r})")
r = [decide(pulsos((c1, c1 + 300), (c2, c2 + 300), (c3, c3 + 300), n=60_000), 500, 0.1, 0.2)[0] for c1, c2, c3 in ((10_100, 14_000, 18_500), (10_100, 14_500, 18_300), (11_000, 13_000, 15_400))]
ok(all(perto(x_[0], c_) for x_, c_ in zip(r, (0.101, 0.101, 0.11))), f"três apertos quase no mesmo ritmo (10 a 20 % de diferença): o 1º ({r})")
r = [decide(pulsos((10_100, 10_200), (17_000, 17_100)), 500, 0.1, p_, modo="normal")[0] for p_ in (0.5, 1.0)]
ok(all(len(x_) == 2 and perto(x_[0], 0.101) and perto(x_[1], 0.17) for x_ in r), f"Normal: o disparo que vem enquanto o 1º é escolhido também vale, e nenhum aparece duas vezes ({r})")
dif = 0
for _ in range(150):
    c_ = np.cumsum(rng.choice([3, 40, 400, 3000], 60, p=rng.dirichlet(np.ones(4)))); c_ = c_[c_ < 39_000][:60]; c_ = c_[: c_.size // 2 * 2]
    if c_.size:
        k_ = dict(janela=float(rng.choice([0.01, 0.05])), pre=float(rng.choice([0.1, 0.5, 0.9])), desde=float(rng.uniform(0, 0.05)), borda=str(rng.choice(g.BORDAS[:3])))
        x_ = pulsos(*zip(c_[::2], c_[1::2]), n=60_000); dif += len({str(decide(x_, b_, **k_)[0]) for b_ in (130, 2000, 55_000)}) > 1
ok(dif == 0, f"o tamanho dos blocos (a velocidade do Run) não muda o disparo escolhido, em 150 sinais sorteados ({dif} mudaram)")
ok(g.vigia_cabe(0.02, 1e-6, 16) and not g.vigia_cabe(1.0, 1e-6, 1) and not g.vigia_cabe(0.19, 1e-6, 60), "o que cabe numa captura: por sinal e no total")

# a mudança: em blocos de qualquer tamanho, as mesmas da conta de uma vez só; a 1ª depois do clique vira a captura, mesmo sem o
# pré-disparo inteiro e com o que se repete depois; a tela do Run já diz onde a fonte está; e o buraco entre dois quadros
sinais = {"chave": np.where((t > 0.2) & (t < 0.4), 5, 1.8), "PWM que muda": ((t * 1e3) % 1 < 0.4) * np.where(t < 0.3, 5, 8.0), "RC": np.where(t < 0.2, 0.0, 5 * (1 - np.exp(-np.maximum(0, t - 0.2) / 0.01))),
          "liga oscilando": np.where(t > 0.25, 5 + 2 * np.sin(2 * np.pi * 400 * t), 1.8), "ruído": rng.normal(size=t.size) + 12 * (t > 0.3)}
difs = []
for nome, y in sinais.items():
    m = g.Mudanca(1000); m.dt = dt; todas = m.le(t, y)
    for teto in (3, 40, 700, 9000):
        # (de 1 a 3 amostras por vez, só o trecho em volta da 1ª mudança: aprender, armar e disparar)
        k0 = int(todas[0] / dt); ta, ya = (t[k0 - 6000:k0 + 1500], y[k0 - 6000:k0 + 1500]) if teto == 3 else (t, y)
        m = g.Mudanca(1000); m.dt = dt; certo = m.le(ta, ya)
        m = g.Mudanca(1000); m.dt = dt; T, i = [], 0
        while i < ta.size:
            n_ = int(rng.integers(1, teto + 1)); T += m.le(ta[i:i + n_], ya[i:i + n_]); i += n_
        if not certo or len(T) != len(certo) or not np.allclose(T, certo, atol=1e-12) or abs(certo[0] - todas[0]) > dt:
            difs.append((nome, teto, T, certo))
ok(not difs, f"a mudança em {len(sinais)} sinais, em blocos de 1 a 9000 amostras: igual à de uma vez só {difs or ''}")
for nome, y, certo in (("para cima", np.where(t > 0.2, 5, 1.8), 0.2), ("para baixo", np.where(t > 0.2, 0.3, 1.8), 0.2),
                       ("logo depois de armar, com uma oscilação que não para", np.where(t > 0.1503, 5 + 2 * np.sin(2 * np.pi * 400 * t), 1.8), 0.1503)):
    difs = []
    for _ in range(12):
        vig = g.Vigia(0.02, dt); saiu = []; i = 13_000
        vig.poe([ped(borda="mudanca", nivel=0, hist=4, desde=0.15)], None, {"t": deque(t[10_000:12_000]), "v": deque(y[10_000:12_000])}); pronta = not vig.medindo
        while i < t.size:
            m_ = int(rng.integers(1, 4000)); vig.bloco({"t": t[i:i + m_], "v": y[i:i + m_]}); i += m_; saiu += vig.prontas; vig.prontas = []
        difs.append(pronta and len(saiu) == 1 and abs(saiu[0]["t"] - certo) < 2 * dt and saiu[0]["lote"]["t"][-1] >= certo + 0.008)
    ok(all(difs), f"a mudança {nome}: já armada pela tela do Run; em 12 divisões em blocos, uma captura, no instante certo")
vig = g.Vigia(0.02, dt); vig.poe([ped(borda="mudanca", modo="normal", desde=None)], None, {"t": t[:2000], "v": np.full(2000, 1.8)})
vig.bloco({"t": t[5000:9000], "v": np.full(4000, 5.0)}); fora = (vig.medindo == [] and not vig.prontas); y = np.where(t > 0.1, 1.8, 5); vig.bloco({"t": t[9000:12_000], "v": y[9000:12_000]})
ok(fora and len(vig.prontas) == 1 and abs(vig.prontas[0]["t"] - 0.1) < 2 * dt, "mudou no buraco entre a tela e a vigia: não inventa o instante, aprende de novo e pega a seguinte")
vig = g.Vigia(0.02, dt); vig.poe([ped(borda="mudanca")], {"t": 0.02, "v": 1.8}, {"t": t[:2000], "v": np.full(2000, 1.8)}); vig.bloco({"t": t[2001:5000], "v": np.full(2999, 5.0)})
ok(len(vig.prontas) == 1 and abs(vig.prontas[0]["t"] - 0.02) < 2 * dt, "armada com o Run pausado e a chave mexida antes de continuar: pega no 1º passo")
# no Normal, cargas de 1,5 ms: todas as mudanças, qualquer que seja o tamanho do bloco (o ritmo do Run)
tn = np.arange(330_000) * 1e-6; certos = [0.02, 0.12, 0.1215, 0.22, 0.2215, 0.32, 0.3215]; yn = 1.0 * (np.searchsorted(certos, tn, side="right") % 2)
viu = {}
for m_ in (500, 2048, 20_000, 50_000, 330_000):
    vig = g.Vigia(0.02, 1e-6); vig.poe([ped(borda="mudanca", modo="normal", desde=None, antes=1e-4, depois=9e-4, medir=0)]); viu[m_] = []
    for i in range(0, tn.size, m_):
        vig.bloco({"t": tn[i:i + m_], "v": yn[i:i + m_]}); viu[m_] += [round(float(c["t"]), 5) for c in vig.prontas]; vig.prontas = []
ok(all(np.allclose(v_, certos, atol=3e-6) for v_ in viu.values() if len(v_) == len(certos)) and all(len(v_) == len(certos) for v_ in viu.values()), f"no Normal, 7 mudanças em pares de 1,5 ms, em blocos de 500 a 330 mil: todas ({ {k_: len(v_) for k_, v_ in viu.items()} })")
# pré-disparo de 100 % (nada depois): cada mudança uma vez só
vig = g.Vigia(0.02, dt); vig.poe([ped(borda="mudanca", modo="normal", desde=None, antes=0.01, depois=0.0, medir=0)]); vig.bloco({"t": t, "v": np.where((t > 0.1) & (t < 0.2), 5.0, 1.8)})
ok(len(vig.prontas) == 2, f"com o pré-disparo em 100 %, cada mudança uma vez só ({[round(float(c['t']), 4) for c in vig.prontas]})")
# um pedido que entra com outro já vigiado: as avulsas à espera da conta já estão na tela que ele leu, e o tempo não volta
errou_ = []
for J_ in (200, 500, 1000, 1500):
    for at_ in (100, 400, 900, 1500):
        ta_ = np.arange(40_000) * dt; tc_ = (18_000 + at_) * dt; ya_ = np.where(ta_ > tc_, 5.0, 1.8); vig = g.Vigia(5000 * dt, dt); outro = ped(id="z", fonte="w", modo="normal", nivel=9, desde=None); vig.poe([outro])
        vig.bloco({"t": ta_[:18_000], "v": ya_[:18_000], "w": 0 * ta_[:18_000]})
        for i in range(18_000, 20_000): vig.amostra({"t": float(ta_[i]), "v": float(ya_[i]), "w": 0.0})
        vig.poe([outro, ped(borda="mudanca", modo="normal", antes=0.1 * J_ * dt, depois=0.9 * J_ * dt, desde=None, medir=0)], None, {"t": ta_[15_000:20_000], "v": ya_[15_000:20_000]})
        for i in range(20_000, 40_000, 777): vig.bloco({"t": ta_[i:i + 777], "v": ya_[i:i + 777], "w": 0 * ta_[i:i + 777]})
        errou_ += [(J_, at_, round(float(c["t"]), 5)) for c in vig.prontas if abs(c["t"] - tc_) > 2 * dt]
ok(not errou_, f"armado com outro painel já vigiado: nenhuma captura onde nada mudou {errou_[:3] or ''}")
# e uma borda com nível, armada com outro painel já vigiado: as avulsas à espera da conta são dela também
vig = g.Vigia(0.02, dt); outro = ped(id="z", fonte="w", nivel=9, modo="normal", desde=None); vig.poe([outro])
for i in range(1500): vig.amostra({"t": i * dt, "v": 5.0 * (i >= 1030), "w": 0.0})
vig.poe([outro, ped(nivel=2.5, desde=0.01)]); vig.bloco({"t": np.arange(1500, 6000) * dt, "v": np.full(4500, 5.0), "w": np.zeros(4500)})
ok([(c["id"], round(float(c["t"]), 4)) for c in vig.prontas] == [("a", 0.0103)], f"a subida logo depois do clique, com outro painel já vigiado: pega ({[(c['id'], round(float(c['t']), 4)) for c in vig.prontas]})")
# a fila do envio: a rajada de um Normal não joga fora a captura do Único de outro painel, e a memória tem limite
fila_ = [{"id": "u", "t": 0.0, "lote": {"v": np.zeros(9)}}] + [{"id": "n", "t": float(i), "lote": {"v": np.zeros(9)}} for i in range(40)]; f_ = g.enxuga(fila_)
gr_ = g.enxuga([{"id": "u", "t": 0.0, "lote": {"v": np.zeros(g.VIGIA_VALORES)}}] + [{"id": "n", "t": float(i), "lote": {"v": np.zeros(g.VIGIA_VALORES // 2)}} for i in range(6)])
ok([d["id"] for d in f_] == ["u"] + ["n"] * g.N_MAX and f_[-1]["t"] == 39 and [d["t"] for d in gr_] == [0.0, 4.0, 5.0], f"a fila do envio guarda a do Único e as {g.N_MAX} últimas do Normal; com capturas enormes, {len(gr_)} de 7")
# quem publica lê os que ainda aprendem enquanto a simulação captura e larga pedidos (outra thread)
vig = g.Vigia(0.02, dt); vive = [True]; erros_ = []
def _le():
    while vive[0]:
        try:
            vig.medindo
        except RuntimeError as e_:
            erros_.append(str(e_))
ths = [threading.Thread(target=_le) for _ in range(2)]; ritmo_ = sys.getswitchinterval(); sys.setswitchinterval(1e-5)
for th_ in ths: th_.start()
for k_ in range(3000):
    vig.poe([ped(id=str(k_ + j_), borda="mudanca") for j_ in range(6)])
vive[0] = False
for th_ in ths: th_.join()
sys.setswitchinterval(ritmo_)
ok(not erros_, f"os pedidos mudando enquanto outra thread lê os que aprendem: sem erro ({len(erros_)})")
# pausado, com a tela cheia de ondulação: arma pela tela, e a chave mexida na pausa é pega no 1º passo
tp_ = np.arange(20_000) * 1e-6; yp_ = 5 + 0.2 * np.sin(2 * np.pi * 2e4 * tp_); vig = g.Vigia(0.02, 1e-6)
vig.poe([ped(borda="mudanca", antes=2e-4, depois=1.8e-3, desde=0.0)], {"t": tp_[-1], "v": yp_[-1]}, {"t": tp_, "v": yp_}); arm_ = vig.medindo == []
vig.bloco({"t": tp_[-1] + 1e-6 * np.arange(1, 5000), "v": np.full(4999, 8.0)})
ok(arm_ and len(vig.prontas) == 1 and abs(vig.prontas[0]["t"] - tp_[-1]) < 2e-6, "o Run pausado num sinal com ondulação: já armado pela tela, e pega a mudança do 1º passo")
vig = g.Vigia(0.02, dt); vig.poe([ped(borda="mudanca")]); vig.bloco({"t": t, "v": np.sin(2 * np.pi * 7 * t)})
ok(vig.medindo == ["a"] and not vig.prontas and not vig.feitos, "a onda bem mais lenta que a janela: não arma, e o Run diz isso")

# o clique e a mudança antes do envio seguinte: o pedido chega ao Run com ela já na tela
tm_ = np.arange(300_000) * dt; ym_ = np.where(tm_ >= 1.6, 5.0, 1.0); wm_ = np.arange(tm_.size, dtype=float); pega_t = lambda a_, b_: {"t": tm_[a_:b_], "v": ym_[a_:b_], "w": wm_[a_:b_]}
def ja_mudou(desde, tela=(75_000, 175_000), volta=175_000, outro=None, avulsas=0, **k):
    vig = g.Vigia(1.0, dt); z = ped(id="z", fonte="w", nivel=-9, modo="normal", desde=None)
    if outro:                                # outro painel já vigiava desde ali (as últimas ainda avulsas)
        vig.poe([z]); vig.bloco(pega_t(outro, tela[1] - avulsas))
        for i_ in range(tela[1] - avulsas, tela[1]): vig.amostra({c_: float(x_[i_]) for c_, x_ in (("t", tm_), ("v", ym_), ("w", wm_))})
    vig.poe(([z] if outro else []) + [ped(borda="mudanca", desde=desde, antes=0.004, depois=0.016, **k)], None, pega_t(*tela))
    for i_ in range(volta, volta + 60_000, 5000): vig.bloco(pega_t(i_, i_ + 5000))
    return [c_ for c_ in vig.prontas if c_["id"] == "a"]
for nome_, k_ in (("sozinho", {}), ("no Normal", dict(modo="normal")), ("com outro painel já vigiado", dict(outro=160_500)), ("e com ela nas avulsas", dict(outro=100_000, avulsas=1900, tela=(61_000, 161_000), volta=161_000))):
    c_ = ja_mudou(1.5, **k_); L = c_[0]["lote"] if c_ else {"t": np.zeros(1), "w": np.zeros(1)}
    ok(len(c_) == 1 and abs(c_[0]["t"] - 1.6) < 2 * dt and L["t"][0] <= 1.596 and L["t"][-1] >= 1.616 and np.all(np.diff(L["w"]) == 1), f"a mudança 0,1 s depois do clique, antes de o pedido chegar ao Run ({nome_}): pega, com a janela inteira")
ok(not ja_mudou(1.65) and not ja_mudou(None), "a que é de antes do clique, ou sem se saber quando foi: não")
c_ = ja_mudou(1.5, tela=(140_000, 160_500), volta=175_000); d_ = g.da_captura(c_[0] if c_ else {"t": 1.6, "lote": pega_t(159_000, 162_000)}, ["v"], {"fonte": "v", "borda": "mudanca", "nivel": 0, "hist": 0, "janela": 0.02, "pre": 0.2, "holdoff": 0, "pontos": 3000})
x_, y_ = d_["x"], d_["y"]["v"][0]
ok(len(c_) == 1 and np.all(y_[(x_ > 1e-4) & (x_ < 0.0048)] == 5) and np.all(y_[x_ < -1e-4] == 1) and np.all(np.isnan(y_[x_ > 0.0052])), "e num quadro que acaba 5 ms depois dela: o que o Run não leu fica vazio, sem uma reta ligando os dois lados")
c_ = ja_mudou(1.5, tela=(165_000, 175_000), outro=150_000)
ok(len(c_) == 1 and abs(c_[0]["t"] - 1.6) < 2 * dt, "a que só está no que a vigia guarda para outro painel, de antes do começo da tela: também")
# a tela é só do pedido que a trouxe: entre ela e o que a vigia viu falta um pedaço, e o disparo de outro painel não passa por cima dele
pw_ = 5.0 * ((tm_ * 500) % 1 < 0.3); so_ = {}
for com_ in (False, True):
    vig = g.Vigia(0.1, dt); vig.poe(([ped(borda="mudanca", desde=1.5)] if com_ else []) + [ped(id="p", fonte="w", nivel=2.5, antes=0.003, depois=0.001, desde=1.5)], None, dict(pega_t(155_000, 165_000), w=pw_[155_000:165_000]))
    for i_ in range(170_010, 180_000, 500): vig.bloco(dict(pega_t(i_, i_ + 500), w=pw_[i_:i_ + 500]))
    so_[com_] = [c_ for c_ in vig.prontas if c_["id"] == "p"]
L = so_[True][0]["lote"]
ok(so_[True][0]["t"] == so_[False][0]["t"] and L["t"][0] <= so_[True][0]["t"] - 0.003 and np.all(np.diff(L["t"]) < 1.5 * dt) and np.all(np.isfinite(L["w"])), f"o disparo de um PWM em outro painel é o mesmo, com o pré-disparo inteiro ({so_[False][0]['t']:.6f} e {so_[True][0]['t']:.6f} s)")
# e cada pedido com a sua: o 2º traz uma tela mais nova, e a mudança dele está nela, antes do que a vigia viu
w2_ = np.where(tm_ >= 1.707, 5.0, 1.0); t2_ = lambda a_, b_: dict(pega_t(a_, b_), w=w2_[a_:b_])
vig = g.Vigia(0.1, dt); a_ = ped(borda="mudanca", desde=1.5, medir=0.2); vig.poe([a_], None, t2_(155_000, 165_000)); vig.bloco(t2_(171_000, 172_000))
vig.poe([a_, ped(id="b", fonte="w", borda="mudanca", desde=1.65)], None, t2_(162_000, 172_000)); vig.bloco(t2_(172_000, 200_000)); r_ = {c_["id"]: c_ for c_ in vig.prontas}
ok(set(r_) == {"a", "b"} and np.all(np.diff(r_["b"]["lote"]["t"]) < 1.5 * dt) and np.all(np.isfinite(r_["b"]["lote"]["w"])) and np.isnan(r_["a"]["lote"]["v"]).sum() == 1, "dois pedidos com telas diferentes: cada captura sai com as amostras da sua")
# a 1ª amostra depois do pedaço que falta chega sozinha: ele continua vazio
vig = g.Vigia(0.1, dt); vig.poe([ped(borda="mudanca", desde=1.5)], None, pega_t(150_500, 160_200)); vig.bloco(pega_t(170_000, 170_001)); vig.bloco(pega_t(170_001, 171_000)); L = vig.prontas[0]["lote"]
ok(np.isnan(L["v"]).sum() == 1 and not np.any(np.diff(L["t"][np.isfinite(L["v"])])[:-1][:100] > 2 * dt), "a 1ª amostra depois do que o Run não leu chega sozinha: ali não aparece uma reta")
# pausado, com a mudança e a janela dela já na tela: a captura sai sem esperar a volta (o pedido chega com o Run já parado, ou logo antes)
for antes_ in (False, True):
    vig = g.Vigia(0.1, dt); q_ = [ped(borda="mudanca", desde=1.5)]; par_ = {k_: float(x_[-1]) for k_, x_ in pega_t(155_000, 165_000).items()}
    if antes_: vig.poe(q_, None, pega_t(155_000, 165_000))
    n0_ = len(vig.prontas); vig.poe(q_, par_, pega_t(155_000, 165_000)); vig.poe(q_, par_, pega_t(155_000, 165_000)); L = vig.prontas[0]["lote"] if vig.prontas else {"t": np.zeros(1)}
    ok(n0_ == 0 and len(vig.prontas) == 1 and abs(vig.prontas[0]["t"] - 1.6) < 2 * dt and L["t"][0] <= 1.598 and L["t"][-1] >= 1.608 and np.all(np.diff(L["t"]) < 1.5 * dt), f"o Run pausado com a mudança inteira na tela: capturada já{' (armado logo antes da pausa)' if antes_ else ''}")
# o scope demorou a responder com o Run andando: a "última amostra" é de antes de um pedaço que a vigia não viu, e ali não aparece uma reta
yb_ = 5.0 * (((np.arange(tm_.size) - 13_100) % 3000) < 900)
for modo_ in ("normal", "unico"):
    vig = g.Vigia(1e-9, dt); vig.poe([ped(nivel=2.5, antes=0.002, depois=0.002, modo=modo_, desde=0.09)], {"t": float(tm_[9999]), "v": float(yb_[9999])}, {"t": tm_[8000:10_000], "v": yb_[8000:10_000]})
    for i_ in range(13_000, 22_000, 1000): vig.bloco({"t": tm_[i_:i_ + 1000], "v": yb_[i_:i_ + 1000]})
    r_ = g.da_captura(vig.prontas[0], ["v"], dict(fonte="v", janela=0.004, pre=0.5, pontos=400, borda="subida", hist=0.1, nivel=2.5, desde=None, holdoff=0, medir=0)); x_, Y_ = vig.prontas[0]["t"] + np.asarray(r_["x"]), np.asarray(r_["y"]["v"][0])
    fora_ = (x_ > 0.1) & (x_ < 0.1299)
    ok(fora_.sum() > 50 and not np.isfinite(Y_[fora_]).any() and np.isfinite(Y_[x_ > 0.1301]).all(), f"o pedido que chega depois de um envio demorado, no {'Único' if modo_ == 'unico' else 'Normal'}: o que não foi visto fica vazio ({np.isfinite(Y_[fora_]).sum()} de {fora_.sum()} pontos desenhados ali)")
# pausado, a vigia que recomeça ainda respeita o holdoff
hh_ = np.where(tm_ >= 1.6501, 1.0, ym_)
for par_ in (None, {"t": float(tm_[164_999]), "v": 5.0}):
    vig = g.Vigia(0.1, dt); vig.poe([ped(borda="mudanca", modo="normal", desde=1.6 + 0.008 + 0.1, espaco=0.1)], par_, dict(pega_t(161_000, 165_000)))
    for i_ in range(165_000, 180_000, 500): vig.bloco({"t": tm_[i_:i_ + 500], "v": hh_[i_:i_ + 500]})
    ok(not vig.prontas, f"a mudança dentro do holdoff, com a vigia recomeçada{' e o Run pausado' if par_ else ''}: não captura ({[round(float(c_['t']), 4) for c_ in vig.prontas]})")
# da tela, só o que a captura usa
vig = g.Vigia(3.0, dt); vig.poe([ped(borda="mudanca", desde=1.5, modo="normal")], None, pega_t(0, 170_000)); n_ = sum(b_["t"].size for b_ in [*vig.blocos, *([vig.pedidos["a"]["tela"]] if vig.pedidos["a"].get("tela") else [])]); vig.bloco(pega_t(170_000, 175_000)); vig.bloco(pega_t(175_000, 180_000))
ok(n_ < 10_300 and not vig.pedidos["a"].get("tela") and len(vig.prontas) == 1, f"de uma tela de 170000 amostras, o pedido guarda {n_}, e as solta depois da captura")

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
        self.k, self.pulsos, self.degraus, self.onda = 0, [], [], None      # degraus: (instante, valor de v dali em diante)

    def fonte(self, n):
        tt = (self.k + np.arange(n)) * dt; self.k += n
        y = np.zeros(n)
        for a in self.pulsos:
            y[(tt >= a) & (tt < a + 0.005)] = 5.0
        for a, val in self.degraus:
            y[tt >= a] = val
        if self.onda:
            y += self.onda(tt)
        y2 = 2 * y
        for a, val in getattr(self, "v2", ()):
            y2[tt >= a] = val
        return {"t": tt, "v": y, "v2": y2}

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
    # desligado e ligado de novo (desde): outro pedido. As capturas de antes não voltam, e o pulso seguinte vale mesmo dentro do holdoff do último de antes
    qh = dict(qn, holdoff=1.0, desde=run.k * dt); run.ate(lambda c: c.get("vigiando"), qh); run.periodo(no_salto=[0.04]); run.periodo(); h1, p1 = le(pede("gatilho", qh)[1])[0], run.pulsos[-1]
    qh2 = dict(qh, desde=run.k * dt); c0 = le(pede("gatilho", qh2)[1])[0]; run.periodo(); run.periodo(no_salto=[0.04]); run.periodo(); h2, p2 = le(pede("gatilho", qh2)[1])[0], run.pulsos[-1]
    ok(len(h1["t"]) == len(h2["t"]) == 1 and abs(h1["t"][0] - p1) < 2 * dt and c0["estado"] == "esperando" and not c0["t"] and abs(h2["t"][0] - p2) < 2 * dt and p2 - p1 < 1,
       f"o Normal armado de novo: sem a captura de antes ({c0['estado']}), e pega o pulso {p2 - p1:.2f} s depois dela, dentro do holdoff de 1 s dela ({[round(x_, 4) for x_ in h2['t']]})")
    run.periodo(no_quadro=[0.006]); qt = dict(qn, nivel=2.2, janela=0.01, n=1); t1 = le(pede("gatilho", dict(qt, desde=run.k * dt))[1])[0]; pub_atento = t1.get("vigia"); t2 = le(pede("gatilho", dict(qt, nivel=2.1))[1])[0]
    ok(t2["estado"] == "disparo" and t1["estado"] == "esperando" and not t1["t"] and pub_atento, f"com um pulso de antes ainda na tela, o Normal armado depois dele espera, e o Run já vigia ({t1['estado']}; sem o desde, {t2['estado']})")
    # o disparo que já estava na tela quando a vigia começou
    for _ in range(2):
        run.periodo()
    q4 = dict(q, nivel=2.3, janela=0.01, desde=run.k * dt); pede("gatilho", q4); run.periodo(no_quadro=[0.006]); ta = run.pulsos[-1]
    c = le(pede("gatilho", q4)[1])[0]
    # (se um envio cai com o quadro pela metade, a vigia começa antes do pulso e o pega: vale também; o caso feito à mão está adiante)
    ok(c["estado"] == "disparo" and abs(c["t"][0] - ta) < 2 * dt, f"o disparo que chegou à tela antes de a vigia começar também vale (Único: {c['estado']})")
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
    # um PWM num Run lento (a tela anda aos poucos), no Normal: armado, a vigia acha os disparos juntos e descansa (DENSO_S); acabado o
    # descanso, com a tela já com varreduras inteiras, o "esperando" não volta
    rl = Run(); rl.onda = lambda tt: 5.0 * ((tt * 1000) % 1 < 0.4); est = []; rl.pub.quadro_novo()
    ql = dict(rodada=rl.pub.rodada, fonte="v", canais="v", nivel=2.5, hist=0.1, janela=0.005, pre=0.1, modo="normal", n=4, pontos=100)
    def anda(n):
        c = rl.fonte(n)
        for i in range(n):
            rl.pub.amostra({c_: float(x_[i]) for c_, x_ in c.items()})
    for _ in range(24): anda(100); time.sleep(0.02)
    ql["desde"] = rl.k * dt; t0_, td_ = time.monotonic(), None
    while (h_ := time.monotonic()) < (td_ or t0_ + 6) + (6 if td_ else 0):
        anda(100); time.sleep(0.05)
        if td_ and 4.5 < h_ - td_ < 5.15:             # (como a página, que pede a cada 0,4 s: o descanso acaba entre dois pedidos, e o Run volta a vigiar)
            continue
        c = le(pede("gatilho", ql)[1])[0]; est.append(c["estado"])
        td_ = td_ or (h_ if c["estado"] == "disparo" and not c.get("captura") else None)      # os disparos já vêm da tela: descansando
    i0 = est.index("disparo") if "disparo" in est else len(est); volta = est[i0:].count("esperando")
    ok(est[0] == "esperando" and i0 < 12 and td_ and not volta, f"um PWM num Run lento, no Normal: depois da 1ª varredura (no pedido {i0}), {volta} de {len(est) - i0} respostas em esperando")
    rl.pub.fecha()
    # num Run lento, o disparo já está inteiro na tela e o Medir lê além dela: a captura que a vigia ainda junta não se perde
    rl = Run(); rl.pub.quadro_novo(); ql = dict(ql, rodada=rl.pub.rodada, janela=0.01, pre=0.2, n=1, medir=0.05, quem="m.1")
    for _ in range(3): anda(1000); time.sleep(0.06)
    ql["desde"] = rl.k * dt
    for _ in range(12):
        anda(500); time.sleep(0.06)
        if le(pede("gatilho", ql)[1])[0].get("vigiando"):
            break
    ta = (rl.k + 100) * dt; rl.pulsos.append(ta); tela_ = 0
    for _ in range(16):
        anda(500); time.sleep(0.06); c = le(pede("gatilho", ql)[1])[0]; tela_ += c["estado"] == "disparo" and not c.get("captura")
    am, d = amostras(pede("gatilho/amostras", {"vigia": c.get("vigia"), "canais": "v"})[1]) if c.get("captura") else ({}, {"t": np.zeros(1)})
    ok(tela_ and c.get("captura") and abs(c["t"][0] - ta) < 2 * dt and d["t"][-1] >= ta + 0.05, f"um Run lento, com o Medir além da tela: o disparo aparece já ({tela_} respostas pela tela), e a captura vem depois, até onde o Medir lê ({d['t'][-1] - ta:.4f} s)")
    rl.pub.fecha()
    # o Único com o disparo no começo de um quadro: a tela chega ao scope antes do que a vigia pegou nela, e a pergunta que cai entre os
    # dois (25/12/2026: no Windows do CI) espera a captura, com o pré-disparo de antes do quadro. Os envios, à mão
    def no_meio(rl, tipo, qs, segura_s=0.3, vez=1):
        """Um envio com as perguntas das páginas (uma linha para cada) logo antes de sair a 1ª (ou a vez-ésima) mensagem desse tipo, segura por segura_s.
        As respostas, na ordem: [(o que o le() devolve, os segundos que levou)]."""
        manda, linhas, saiu, ja = rl.pub._post, [], [None] * len(qs), []
        def pergunta(i, q_, t_):
            r_ = le(pede("gatilho", q_)[1]); saiu[i] = (r_, time.monotonic() - t_)
        def segura(o):
            ja.append(o["tipo"])
            if o["tipo"] == tipo and ja.count(tipo) == vez:
                linhas.extend(threading.Thread(target=pergunta, args=(i, q_, time.monotonic())) for i, q_ in enumerate(qs))
                for h_ in linhas:
                    h_.start()
                time.sleep(segura_s)
            return manda(o)
        rl.pub._post = segura; rl.pub._envia(); rl.pub._post = manda
        for h_ in linhas:
            h_.join()
        return saiu

    def rola(rl, n):
        c_ = rl.fonte(n)
        for i in range(n):
            rl.pub.amostra({k_: float(x_[i]) for k_, x_ in c_.items()})

    def enche(rl, n=2000):
        rl.pub.quadro_novo(); rola(rl, n)

    def quadro_a_mao(medir, onde, *outros):
        """Um Run com a vigia já armada (no pedido e nos outros: o que muda neles), sem envios por conta própria, e um quadro com o
        pulso a `onde` do começo dele."""
        rl = Run(); q_ = dict(rodada=rl.pub.rodada, fonte="v", canais="v", nivel=2.5, hist=0.1, janela=0.01, pre=0.5, modo="unico", desde=0.0, pontos=300, medir=medir, quem="u.1")
        rl.periodo(); outros = [dict(q_, **o_) for o_ in outros]
        for x_ in (q_, *outros):
            rl.ate(lambda c: c.get("vigiando"), x_)
        rl.pub.vivo = False; rl.pub.th.join()
        rl.pub.bloco_atento(rl.fonte(5000)); rl.pub._envia(); rl.pulsos.append(rl.k * dt + onde); enche(rl)
        return (rl, q_, rl.pulsos[-1], *outros)
    inteiro_ = lambda r_: r_[0]["estado"] == "disparo" and r_[0].get("captura") and np.isfinite(r_[2][0][0]).all() and abs(r_[1][0] + 0.005) < 1e-4
    rl, q_, ta = quadro_a_mao(0, 0.001); (r_, seg_), = no_meio(rl, "disparo", [q_])
    ok(inteiro_(r_) and abs(r_[0]["t"][0] - ta) < 2 * dt and seg_ < 1.9, f"o Único perguntado entre a tela e a captura: espera por ela, com o pré-disparo de antes do quadro ({100 * np.isfinite(r_[2][0][0]).mean() if r_[2] else 0:.0f} % dos pontos, em {seg_:.2f} s)")
    rl.pub._post({"tipo": "fim"})
    # só o envio que está no meio: um disparo já na tela, com o Medir além dela, não espera o envio seguinte (nem com o Run pausado)
    rl, q_, ta = quadro_a_mao(0.03, 0.012); rl.pub._envia(); t_ = time.monotonic(); r_ = le(pede("gatilho", q_)[1]); seg_ = time.monotonic() - t_
    ok(r_[0]["estado"] == "disparo" and abs(r_[0]["t"][0] - ta) < 2 * dt and seg_ < 1.5, f"com o Medir além do quadro e nenhum envio no meio, a tela responde na hora ({seg_:.2f} s)")
    rl.pub._post({"tipo": "fim"})
    # o 1º disparo (aos 6 ms) veio antes de a vigia começar (aos 10), e ela pegou o 2º (aos 13): vale o 1º, que a tela ainda tem
    def parado():
        rl = Run(); rl.pub.vivo = False; rl.pub.th.join(); return rl, dict(q_, rodada=rl.pub.rodada, desde=0.0, medir=0.0, quem="p.1")
    rl, q1 = parado(); q1.update(janela=0.004); rl.pulsos = [0.006, 0.013]; rola(rl, 300); rl.pub._envia(); rola(rl, 700); pede("gatilho", q1); rl.pub._envia()
    rola(rl, 1000); (r_, seg_), = no_meio(rl, "disparo", [q1], 1.0)      # (a tela deste vai em "dados": também abre o envio)
    ok(r_[0]["estado"] == "disparo" and abs(r_[0]["t"][0] - 0.006) < 2 * dt and not r_[0].get("captura") and seg_ > 0.5, f"a vigia que só pegou o 2º disparo não troca o 1º, que está na tela ({r_[0]['t']}, em {seg_:.2f} s)")
    rl.pub._post({"tipo": "fim"})
    # armado entre a tela e o aviso de um envio: o Run já vigia, e o scope só saberá no aviso seguinte; o disparo no meio-tempo também espera
    rl, q1 = parado(); enche(rl); manda1 = rl.pub._post
    def arma(o):
        if o["tipo"] == "bancada":
            rl.pub._post = manda1; pede("gatilho", q1)
        return manda1(o)
    rl.pub._post = arma; rl.pub._envia(); a_ = list(rl.pub.vigia.pedidos)
    rl.pub.bloco_atento(rl.fonte(5000)); rl.pulsos.append(rl.k * dt + 0.001); enche(rl); (r_, seg_), = no_meio(rl, "disparo", [q1])
    ok(len(a_) == 1 and inteiro_(r_) and abs(r_[0]["t"][0] - rl.pulsos[-1]) < 2 * dt, f"armado entre a tela e o aviso, com o disparo logo no quadro seguinte: a captura inteira ({r_[0]['estado']}, em {seg_:.2f} s)")
    rl.pub._post({"tipo": "fim"})
    # o disparo que a vigia pega no meio de um envio, depois da tela dele: o aviso desse envio ainda conta com ele, e a captura vai no seguinte
    rl, q_, ta = quadro_a_mao(0, 0.021); manda_ = rl.pub._post
    def no_envio(o):
        r_ = manda_(o)
        if o["tipo"] == "quadro":
            rl.pub._post = manda_; enche(rl); rl.pub.bloco_atento(rl.fonte(100))
        return r_
    rl.pub._post = no_envio; rl.pub._envia(); pega_ = [d_["t"] for d_ in rl.pub.vigia.prontas]; c0 = le(pede("gatilho", q_)[1])[0]; (r_, seg_), = no_meio(rl, "disparo", [q_])
    ok(len(pega_) == 1 and c0["estado"] == "armado" and inteiro_(r_) and abs(r_[0]["t"][0] - ta) < 2 * dt, f"o disparo que veio no meio de um envio: até o seguinte, segue armado; e a captura vem inteira ({c0['estado']}; {r_[0]['estado']}, em {seg_:.2f} s)")
    rl.pub._post({"tipo": "fim"})
    # a vigia que começou pouco antes do disparo não tem o pré-disparo todo, e o quadro seguinte já tirou o começo da tela: fica a varredura
    # inteira, a da tela que a pergunta leu
    rl, q1 = parado(); enche(rl); rl.pub._envia(); enche(rl, 1000); q1["desde"] = rl.k * dt; pede("gatilho", q1); rl.pub._envia(); rl.pulsos.append(rl.k * dt + 0.002); rola(rl, 1000)
    rl.pub._post({"tipo": "quadro", "lote": {k_: list(v_) for k_, v_ in rl.pub.tudo.items()}}); rl.pub.pronto, saiu_ = False, []
    th_ = threading.Thread(target=lambda: saiu_.append(le(pede("gatilho", q1)[1]))); th_.start(); time.sleep(0.4); rl.pub.bloco_atento(rl.fonte(5000)); n_ = len(rl.pub.vigia.prontas); enche(rl); rl.pub._envia(); th_.join(); r_ = saiu_[0]
    ok(n_ == 1 and r_[0]["estado"] == "disparo" and abs(r_[0]["t"][0] - rl.pulsos[-1]) < 2 * dt and np.isfinite(r_[2][0][0]).all() and not {"vigia", "captura"} & set(r_[0]),
       f"a captura sem o começo do pré-disparo não toma o lugar da varredura inteira ({100 * np.isfinite(r_[2][0][0]).mean():.0f} % dos pontos)")
    rl.pub._post({"tipo": "fim"})
    # e não espera à toa: a vigia que não tem o disparo, e o Run que morreu no meio de um envio
    rl, q_, ta = quadro_a_mao(0, 0.001); rl.pub.vigia.olha(); rl.pub.vigia.prontas = []; (r_, seg_), = no_meio(rl, "bancada", [q_])
    ok(r_[0]["estado"] == "disparo" and not r_[0].get("captura") and "vigia" not in r_[0] and abs(r_[0]["t"][0] - ta) < 2 * dt and 0.2 < seg_ < 1.9, f"a vigia sem ele: no fim do envio vale a tela ({r_[0]['estado']}, em {seg_:.2f} s)")
    rl.pub._post({"tipo": "fim"})
    rl, q_, ta = quadro_a_mao(0, 0.001); rl.pub._post({"tipo": "quadro", "lote": {k_: list(v_) for k_, v_ in rl.pub.tudo.items()}}); t_ = time.monotonic(); r_ = le(pede("gatilho", q_)[1]); seg_ = time.monotonic() - t_
    ok(r_[0]["estado"] == "disparo" and not r_[0].get("captura") and 1.5 < seg_ < 4, f"o Run que morreu no meio de um envio: em {seg_:.1f} s vale a tela ({r_[0]['estado']})")
    rl.pub._post({"tipo": "fim"})
    # duas capturas no mesmo envio: a 1ª que chega não o encerra, e o painel da 2ª ainda espera pela dele
    rl, q_, ta, qb = quadro_a_mao(0, 0.001, dict(nivel=2.4, quem="d.1")); rs_ = no_meio(rl, "disparo", [q_, qb], vez=2)
    ok(all(inteiro_(r_) and abs(r_[0]["t"][0] - ta) < 2 * dt for r_, _ in rs_), f"perguntados entre as duas capturas de um envio, cada painel fica com a sua ({[bool(r_[0].get('captura')) for r_, _ in rs_]})")
    rl.pub._post({"tipo": "fim"})
    # dois painéis: um não atrasa o outro. Os dois com o disparo esperam cada um a sua captura, no mesmo envio; o que espera outra coisa
    # responde na hora; e com o envio parado por mais que o prazo, os dois esperam juntos (e não um depois do outro) e fica a tela
    for segura_ in (1.0, 4.0):
        rl, q_, ta, qb, qc = quadro_a_mao(0, 0.001, dict(nivel=2.4, quem="d.1"), dict(nivel=1e9, quem="t.1"))
        (ra, sa), (rb, sb), (rc, sc) = no_meio(rl, "disparo", [q_, qb, qc], segura_); a_ = segura_ < 2
        ok(rc[0]["estado"] == "armado" and rc[0].get("vigiando") and sc < min(0.8 * segura_, 1.5) and all(r_[0]["estado"] == "disparo" and abs(r_[0]["t"][0] - ta) < 2 * dt for r_ in (ra, rb))
           and all((inteiro_(r_) and s_ < 2) if a_ else (not r_[0].get("captura") and 1.5 < s_ < 3.8) for r_, s_ in ((ra, sa), (rb, sb))),
           f"o envio parado {segura_} s entre a tela e a captura: os dois painéis com o disparo ficam com a {'captura' if a_ else 'tela'} ({sa:.1f} e {sb:.1f} s), e o que espera outro responde em {sc:.2f} s")
        q2 = dict(q_, desde=rl.k * dt, quem="u.2"); pede("gatilho", q2); rl.pub.prox_pergunta = 0; rl.pub._envia(); rl.pub._envia(); v_ = le(pede("gatilho", q2)[1])[0].get("vigiando")
        rl.pulsos.append(rl.k * dt + 0.02); rl.pub.bloco_atento(rl.fonte(5000)); rl.pub._envia(); r_ = le(pede("gatilho", q2)[1])
        ok(v_ and inteiro_(r_) and abs(r_[0]["t"][0] - rl.pulsos[-1]) < 2 * dt, f"e, armado de novo, pega o seguinte ({r_[0]['estado']})")
        rl.pub._post({"tipo": "fim"})
    # a vigia que recomeçou (o scope ficou um tempo sem responder) não captura de novo a mudança que ainda está na tela
    # (com o pré-disparo de 100 %, a janela acaba no próprio disparo)
    for pre_ in (0.2, 1.0):
        rl = Run(); rl.pub.quadro_novo(); rl.degraus = [(0.0, 1.8)]; ql = dict(rodada=rl.pub.rodada, fonte="v", canais="v", borda="mudanca", janela=0.004, pre=pre_, modo="normal", n=8, pontos=100, quem="r.1")
        for _ in range(3): anda(1000); time.sleep(0.06)
        ql["desde"] = rl.k * dt
        for _ in range(12):
            anda(200); time.sleep(0.06); c = le(pede("gatilho", ql)[1])[0]
            if c.get("vigiando") and not c.get("medindo"):
                break
        ta = (rl.k + 100) * dt; rl.degraus.append((ta, 5.0))
        for _ in range(3): anda(300); time.sleep(0.06)
        c1 = le(pede("gatilho", ql)[1])[0]
        with rl.pub.trava:
            rl.pub.vigia.poe([])
        for _ in range(4): anda(100); time.sleep(0.06); c2 = le(pede("gatilho", ql)[1])[0]
        ts_ = (rl.k + 100) * dt; rl.degraus.append((ts_, 1.8))
        for _ in range(4): anda(300); time.sleep(0.06)
        c3 = le(pede("gatilho", ql)[1])[0]
        ok(len(c1["t"]) == len(c2["t"]) == 1 and c2["vigiando"] and np.allclose(c3["t"], [ta, ts_], atol=2 * dt), f"a vigia que recomeça não repete a mudança que ainda está na tela, e pega a seguinte (pré-disparo de {pre_ * 100:.0f} %: {[len(c_['t']) for c_ in (c1, c2, c3)]})")
        rl.pub.fecha()
    # a mudança num scope: o pedido, o que o Run aprende e as capturas
    run = Run(); rod = run.pub.rodada; run.degraus = [(0.0, 1.8)]
    for _ in range(3):
        run.periodo()
    pedm = lambda **k_: dict(dict(rodada=rod, fonte="v", canais="v", borda="mudanca", janela=0.03, pre=0.2, modo="unico", desde=run.k * dt, pontos=300), **k_)
    qm = pedm(); c0 = le(pede("gatilho", qm)[1])[0]; c = run.ate(lambda c: c.get("vigiando") and not c.get("medindo"), qm)[0]
    ok(c0["estado"] == "armado" and c0["vigiando"] is False and c["estado"] == "armado" and c["vigiando"] and not c["medindo"], "a mudança no Run: armando, e logo armada")
    for _ in range(3):                                   # (a página avança o "de" a cada resposta, e o pedido segue o mesmo)
        run.periodo(); c1 = le(pede("gatilho", qm)[1])[0]; ids = {c["vigia"], c1["vigia"]}; qm["de"] = c1["t_fim"] - 4 * 0.03
    ts_ = run.k * dt + 0.05; run.degraus.append((ts_, 5.0)); c2 = run.ate(lambda c: c["estado"] == "disparo", qm)[0]
    ok(c1["estado"] == "armado" and c1["vigiando"] and len(ids) == 1 and c2["estado"] == "disparo" and c2["captura"] and abs(c2["t"][0] - ts_) < 2 * dt, f"parada, segue armada; a chave que fecha no salto: capturada em {c2['t'][0]:.5f} s (fechou em {ts_:.5f})")
    qn = pedm(modo="normal", n=2); qn.pop("desde"); certos = []
    run.ate(lambda c: c.get("vigiando") and not c.get("medindo"), qn)
    for v_ in (1.8, 5.0, 1.8):
        ts_ = run.k * dt + 0.05; certos.append(ts_); run.degraus.append((ts_, v_)); run.periodo(); run.periodo(); run.periodo()
    c = run.ate(lambda c: len(c["t"]) == 2 and c["t"][-1] > certos[-1] - 0.01, qn)[0]
    ok(np.allclose(c["t"], certos[-2:], atol=2 * dt) and c["estado"] == "disparo", f"o Normal pega uma a uma, nos dois sentidos, sem clicar (as 2 últimas: {np.round(c['t'], 4).tolist()} s)")
    run.onda = lambda tt: 3 * np.sin(2 * np.pi * 9 * tt); run.periodo(); run.periodo(); run.periodo(); c1 = le(pede("gatilho", qn)[1])[0]; run.onda = lambda tt: 0 * tt
    ok(c["vigiando"] and not c["medindo"] and c1["estado"] == "disparo" and c1["medindo"], "com a última na tela, o Normal ainda diz se está armado ou esperando a fonte parar")
    run.onda = lambda tt: 0.4 * np.sin(2 * np.pi * 2e3 * tt); run.periodo(); run.periodo(); qm = pedm(); c = run.ate(lambda c: c.get("vigiando") and not c.get("medindo"), qm)[0]
    for _ in range(3):
        run.periodo()
    c1 = le(pede("gatilho", qm)[1])[0]; ts_ = run.k * dt + 0.05; run.degraus.append((ts_, 3.0)); c2 = run.ate(lambda c: c["estado"] == "disparo", qm)[0]
    ok(c["estado"] == c1["estado"] == "armado" and abs(c2["t"][0] - ts_) < 3e-4, f"com ondulação: armada, e só a mudança dispara ({c2['t'][0]:.5f} s, foi em {ts_:.5f})")
    run.onda = lambda tt: 3 * np.sin(2 * np.pi * 9 * tt); run.periodo(); run.periodo(); qm = pedm()
    for _ in range(4):
        run.periodo(); c = le(pede("gatilho", qm)[1])[0]
    ok(c["estado"] == "medindo" and c["vigiando"] and not c["t"], "uma onda mais lenta que a janela: diz que espera a fonte ficar estável")
    # dois painéis: o Único num sinal e o Normal noutro, que muda 12 vezes entre dois envios; e o Normal depois de Parar
    run.pub.fecha(); run = Run(); rod = run.pub.rodada; run.pub.periodo = 0.25; run.degraus = [(0.0, 1.8)]; run.v2 = [(0.0, 0.0)]
    for _ in range(3):
        run.periodo()
    qu, qv = pedm(fonte="v", janela=0.005, desde=run.k * dt), pedm(fonte="v2", canais="v2", janela=0.005, modo="normal", n=16); qv.pop("desde")
    pronto = lambda c: c.get("vigiando") and not c.get("medindo")
    for _ in range(20):
        run.periodo()
        if pronto(le(pede("gatilho", qu)[1])[0]) and pronto(le(pede("gatilho", qv)[1])[0]):
            break
    ts_ = run.k * dt + 0.01; run.degraus.append((ts_, 5.0)); run.v2 += [(ts_ + 0.02 * (i + 1), float((i + 1) % 2)) for i in range(12)]
    run.pub.bloco_atento(run.fonte(30_000)); time.sleep(0.6); cu, cv = (le(pede("gatilho", q_)[1])[0] for q_ in (qu, qv))
    ok(cu["estado"] == "disparo" and abs(cu["t"][0] - ts_) < 2 * dt and len(cv["t"]) == 12, f"a rajada de 12 mudanças no Normal de um painel não apaga a captura do Único do outro ({cu['estado']}; {len(cv['t'])} no Normal)")
    run.onda = lambda tt: 3 * np.sin(2 * np.pi * 9 * tt); run.periodo(); run.periodo(); run.pub.fecha(); time.sleep(0.2); c = le(pede("gatilho", qv)[1])[0]
    ok(c["estado"] == "disparo" and not c.get("medindo") and not c.get("vigiando"), "depois de Parar, o Normal não diz que ainda espera a fonte")
    c = le(pede("gatilho", dict(qv, desde=run.k * dt))[1])[0]
    ok(c["estado"] == "esperando" and not c["t"] and c.get("fora") is None, f"depois de Parar, o Normal armado depois da última mudança não a mostra ({c['estado']}, {c['t']}, {c.get('fora')})")
    # numa rodada com fim, ao vivo: todas as amostras estão no scope, e ele acha a mudança depois do clique
    p = publica.PublicadorScope(BASE.rstrip("/"), {"planta": "gecko-maisim", "rotulo": "fim", "dt": dt}, periodo=0.05)
    for i in range(30_000):
        p.amostra({"t": i * dt, "v": 1.8 if i * dt < 0.1 or i * dt > 0.2 else 5.0})
    time.sleep(0.4); qf = {"rodada": p.rodada, "fonte": "v", "canais": "v", "borda": "mudanca", "janela": 0.01, "pre": 0.2, "modo": "unico", "pontos": 200}
    f1, f2, f3 = (le(pede("gatilho", dict(qf, desde=a_, de=a_))[1])[0] for a_ in (0.0, 0.15, 0.25)); p.fecha()
    ok(abs(f1["t"][0] - 0.1) < 2 * dt and abs(f2["t"][0] - 0.2) < 2 * dt and f3["estado"] == "armado" and not f3["t"], f"numa rodada com fim, a 1ª mudança depois do clique ({f1['t'][0]:.4f} e {f2['t'][0]:.4f} s); depois da última, armado")
    # a mudança na 1ª janela só se confirma nove janelas depois: a página, que a cada resposta pede de mais adiante (de), não a perde
    p = publica.PublicadorScope(BASE.rstrip("/"), {"planta": "gecko-maisim", "rotulo": "fim", "dt": dt}, periodo=0.05); qf1 = dict(qf, rodada=p.rodada, janela=0.02, desde=0.0, de=0.0); viu_ = []
    for i in range(40_000):
        p.amostra({"t": i * dt, "v": 5.0 if i * dt >= 0.01 else 0.0})
        if i % 3000 == 2999:
            time.sleep(0.12); c = le(pede("gatilho", qf1)[1])[0]; viu_.append(c["estado"]); qf1["de"] = max(qf1["de"], c["t_fim"] - 4 * 0.02)
            if c["t"]:
                break
    p.fecha(); ok(viu_[-1] == "disparo" and len(viu_) > 3 and abs(c["t"][0] - 0.01) < 2 * dt, f"numa rodada com fim, o degrau aos 10 ms com a janela de 20: no pedido {len(viu_)}, {viu_[-1]} ({c['t']})")
    # Parar com pulsos que nunca mudaram, numa tela de janela e meia: o Único segue sem disparo (no pior instante: aquele em que a
    # conta com a janela encolhida, a de uma gravação curta, acharia um)
    jp_, tq_ = 0.02 / 1.5, 0.66 + np.arange(2000) * dt; pulsos_ = lambda f_: lambda tt: 5.0 * ((tt / (jp_ / 1.2) + f_) % 1 < 0.1)
    piores = [f_ for f_ in np.arange(60) / 60 if g.mudancas(tq_, pulsos_(f_)(tq_), jp_, 5.0, False, True)[0].size]
    run = Run(); run.onda = pulsos_(piores[len(piores) // 2]); qp = pedm(rodada=run.pub.rodada, janela=jp_, desde=0.0); e_ = []
    for _ in range(4):
        run.periodo(); time.sleep(0.05); c = le(pede("gatilho", qp)[1])[0]; e_.append((c["estado"], len(c["t"])))
    run.pub.fecha(); time.sleep(0.2); c = le(pede("gatilho", qp)[1])[0]
    ok(len(piores) > 5 and e_[-1] == ("armado", 0) and not any(n_ for _, n_ in e_) and c["estado"] == "armado" and not c["t"] and c.get("fora") is None, f"Parar um Run com pulsos que não mudaram: o Único não dispara sozinho ({e_[-1][0]}; depois, {c['estado']} {c['t']})")
    # a janela que a vigia não guarda (2,1 s) numa tela de 3,6 s: a tela ainda pega a mudança com o pré-disparo de 50 % (3,15 s); com o de 10 %, nunca
    p = publica.PublicadorScope(BASE.rstrip("/"), {"planta": "gecko-maisim", "rotulo": "run", "dt": dt, "bancada": {"janela": 360_000}}, periodo=0.05, janela=360_000)
    for i in range(2000):
        p.amostra({"t": i * dt, "v": 0.0})
    time.sleep(0.4)
    n1, n2 = (le(pede("gatilho", dict(qf, rodada=p.rodada, janela=2.1, pre=a_, desde=0))[1])[0] for a_ in (0.5, 0.1)); p.fecha()
    ok(n1.get("demais") and not n1.get("nunca") and n2.get("demais") and n2.get("nunca"), f"a janela que só a tela do Run pega não diz que é impossível ({n1.get('nunca')}); a que nem ela pega, diz ({n2.get('nunca')})")
    # muitos pedidos (o servidor guarda 16): quem espera e segue perguntando não sai por causa das capturas de antes dos outros
    p = publica.PublicadorScope(BASE.rstrip("/"), {"planta": "gecko-maisim", "rotulo": "run", "dt": dt, "bancada": {"janela": 2000}}, periodo=0.05, janela=2000)
    p.amostra({"t": 0.0, "v": 0.0}); time.sleep(0.3); k_, perdeu = 1, []
    qb = dict(qf, rodada=p.rodada, borda="subida", nivel=2.5, desde=0.0)
    def anda(v_, n_):
        global k_
        for _ in range(n_):
            p.amostra({"t": k_ * dt, "v": v_}); k_ += 1
    for j in range(24):                      # a: arma, captura e arma de novo; b (outra janela): espera sempre um nível a que o sinal não chega
        qa, qe = dict(qb, desde=k_ * dt), dict(qb, nivel=50.0, janela=0.02)
        for _ in range(12):
            ca, ce = le(pede("gatilho", qa)[1])[0], le(pede("gatilho", qe)[1])[0]; anda(0.0, 300); time.sleep(0.06)
            if ca.get("vigiando") and ce.get("vigiando"):
                break
        else:
            perdeu.append(j)
        anda(5.0, 1500); time.sleep(0.12); ca = le(pede("gatilho", qa)[1])[0]; anda(0.0, 1500); time.sleep(0.12)
        if not ca["t"]:
            perdeu.append((j, "sem disparo"))
        if len(perdeu) > 2:
            break
    ok(not perdeu, f"24 capturas de um painel, com outro à espera: os dois seguem armados {perdeu or ''}")
    # o painel tem um pedido só (quem e a vez): ao armar de novo, o de antes sai, menos a captura que ele ainda mostra e o que é também
    # de outro painel; um pedido atrasado não solta o que veio depois dele
    def pega_(q_):                           # arma, dispara e devolve o id da captura
        for _ in range(12):
            c_ = le(pede("gatilho", q_)[1])[0]; anda(0.0, 300); time.sleep(0.06)
            if c_.get("vigiando"):
                break
        anda(5.0, 1500); time.sleep(0.12); c_ = le(pede("gatilho", q_)[1])[0]; anda(0.0, 1500); time.sleep(0.12); return c_.get("vigia")
    am = lambda i_: pede("gatilho/amostras", {"vigia": i_, "canais": "v"})[0]
    q1 = dict(qb, desde=k_ * dt, quem="a.1"); i1 = pega_(q1); fica_ = am(i1)
    pede("gatilho", dict(q1, desde=k_ * dt, quem="a.5", tem=i1)); fica_ = (fica_, am(i1))               # ainda na tela
    pede("gatilho", dict(q1, desde=k_ * dt + 1e-6, quem="a.6")); saiu_ = am(i1)
    q2 = dict(qb, desde=k_ * dt, quem="a.7"); i2 = pega_(q2); pede("gatilho", dict(q2, quem="b.1")); pede("gatilho", dict(q2, desde=k_ * dt, quem="a.90")); dois_ = am(i2)
    pede("gatilho", dict(q2, desde=k_ * dt, quem="b.0")); atras_ = am(i2); pede("gatilho", dict(q2, desde=k_ * dt, quem="b.2")); fim_ = am(i2)
    ok(fica_ == (200, 200) and saiu_ == 404, f"armado de novo, sai a captura de antes, se não está mais na tela {fica_} {saiu_}")
    ok(dois_ == 200 and atras_ == 200 and fim_ == 404, f"a captura que é também de outro painel fica, e um pedido atrasado não a solta ({dois_}, {atras_}, {fim_})")
    # com o Pausar, a página só renova o pedido (so=1): o disparo que a tela já tem inteiro e a vigia ainda monta (o Medir vai mais longe)
    # não vale por visto, nem para ela nem porque outra aba, andando, já o achou; ao desmarcar, ele está lá
    r_ = []
    for modo_, outra in (("unico", False), ("normal", False), ("unico", True)):
        anda(0.0, 3000); time.sleep(0.12); q3 = dict(qb, modo=modo_, desde=k_ * dt, medir=0.02, so=1, quem="c.1")
        for v_ in range(12):
            c_ = le(pede("gatilho", dict(q3, quem=f"c.{v_ + 2}"))[1])[0]; anda(0.0, 300); time.sleep(0.06)
            if c_.get("vigiando"):
                break
        if outra:
            pede("gatilho", dict(q3, so=0, quem="d.1"))
        t3 = k_ * dt; anda(5.0, 1100); time.sleep(0.15); viu = le(pede("gatilho", dict(q3, quem="c.50"))[1])[0]
        if outra:
            viu = le(pede("gatilho", dict(q3, so=0, quem="d.2"))[1])[0]
        anda(5.0, 1200); anda(0.0, 5000); time.sleep(0.3); c_ = le(pede("gatilho", dict(q3, so=0, quem="c.51"))[1])[0]
        r_.append((bool(viu["t"]) or modo_ == "normal", bool(c_["t"]) and abs(c_["t"][0] - t3) < 2 * dt))
    ok(r_ == [(True, True)] * 3, f"o disparo visto só pelo pedido renovado do Pausar não se perde (Único, Normal, duas abas) {r_}"); p.fecha()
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
