"""O gatilho do Scope (scope/gatilho.py e as rotas gatilho e gatilho/ajuste do scope/servidor.py), sem o MaiSim no ar:
- a conta, em sinais feitos aqui: o instante do cruzamento interpolado (exato numa rampa), a histerese contra a ondulação,
  a borda de descida e "qualquer", a amostra NaN que não dispara, o rearme (fim da varredura + holdoff);
- a mudança: onde a fonte sai de onde estava estável, em sinais conhecidos (chave, botão que repica, RC, PWM, ruído) e sorteados,
  sem disparo à toa nem mudança perdida; e o layout do circuito (simu/servidor.py) aceita todas as bordas do gatilho;
- as varreduras: a persistência (as n mais novas), navegar pelo índice k, a varredura incompleta do fim fora, a envoltória
  que guarda o pico de um pulso de uma amostra, o sinal digital sem rampa, os modos Auto (sem disparo e com a fonte parada
  ao vivo), Normal (esperando) e Único (o 1º disparo com o pré-disparo inteiro depois do clique);
- o ajuste automático: num seno de 60 Hz, o nível no meio e a janela de dois períodos;
- as rotas, num scope de verdade subido aqui numa porta livre (pastas temporárias): uma gravação (o binário MAIG lido como a
  página lê), a rodada ao vivo publicada pelo /publicar (o trecho do fim; a rodada que já é outra → 409), os pedidos
  errados (400 com o campo, 404 sem a fonte) e o tempo de um pedido numa gravação de 2 milhões de amostras."""
import json, os, re, socket, struct, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "scope")]
import gatilho as g  # noqa: E402
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c)


CFG = dict(nivel=0.0, borda="subida", hist=0.05, janela=2 / 60, pre=0.1, holdoff=0.0, modo="auto", n=1, k=-1, pontos=500)

# 1. os disparos
t = np.arange(0, 0.1, 1e-5)
x = np.sin(2 * np.pi * 60 * t) + 0.02 * np.sin(2 * np.pi * 20e3 * t)          # 60 Hz com a ondulação de um PWM
T, T0 = g.disparos(t, x, 0.0, "subida", 0.05), g.disparos(t, x, 0.0, "subida", 0.0)
ok(T.size == 6 and np.all(np.abs(T - np.arange(1, 7) / 60) < 0.02 / (2 * np.pi * 60)),
   f"seno de 60 Hz com ondulação, histerese 0,05: 6 disparos, a 1/60 s um do outro (sem histerese: {T0.size})")
tr = np.arange(0, 0.05, 1e-4)
Tr = g.disparos(tr, 1000 * (tr - 0.01234), 0.0)
ok(Tr.size == 1 and abs(Tr[0] - 0.01234) < 1e-12, f"o instante interpolado entre as amostras: {Tr[0]!r} (a rampa cruza em 0,01234 s)")
Td, Tq = g.disparos(t, x, 0.0, "descida", 0.05), g.disparos(t, x, 0.0, "qualquer", 0.05)
ok(Td.size == 6 and np.all(np.abs(Td - (np.arange(6) + 0.5) / 60) < 1e-4) and Tq.size == 12 and np.all(np.diff(Tq) > 0),
   f"descida: 6, na meia volta; qualquer: as 12, em ordem")
xn = x.copy()
xn[1600:1700] = np.nan                                       # um buraco bem no 1º cruzamento (16,67 ms)
Tn = g.disparos(t, xn, 0.0, "subida", 0.05)
ok(Tn.size == 6 and abs(Tn[0] - 0.017) < 1e-9, f"amostras NaN: não disparam; o 1º disparo vai para a 1ª amostra depois do buraco ({Tn[0] * 1e3:.3f} ms)")
ok(g.rearma(T, 1.8 / 60).size == 3 and g.rearma(T, 0).size == 6, "o rearme: com 1,8 período, um disparo sim, outro não")

# 2. as varreduras
r = g.calcula(t, x, {"x": x}, CFG)
ok(r["estado"] == "disparo" and r["disparos"] == 2 and r["k"] == 1 and abs(r["t"][0] - 3 / 60) < 1e-4,
   f"Auto com disparo: 2 aceitos (a janela de 2 períodos rearma a cada 2; o de 83 ms não cabe inteiro até 100 ms), o mais novo em {r['t'][0] * 1e3:.2f} ms")
r = g.calcula(t, x, {"x": x}, dict(CFG, janela=0.5 / 60, n=3, pontos=900))   # 833 amostras: menos que os pontos
ok(r["disparos"] == 5 and len(r["t"]) == 3 and r["k"] == 4 and len(r["y"]["x"]) == 3 and np.allclose(np.diff(r["t"]), 1 / 60, atol=1e-4),
   f"persistência 3: as 3 mais novas, em ordem ({', '.join(f'{v * 1e3:.2f}' for v in r['t'])} ms; o de 99,96 ms não cabe inteiro)")
r2 = g.calcula(t, x, {"x": x}, dict(CFG, janela=0.5 / 60, n=2, k=1), T_aceitos=r["T_aceitos"])
ok(r2["k"] == 1 and len(r2["t"]) == 2 and abs(r2["t"][1] - 2 / 60) < 1e-4, "navegar: k = 1 (o 2º disparo) e o anterior; com os disparos do cache")
r3 = g.calcula(t, x, {"x": x}, dict(CFG, janela=0.5 / 60, em=0.051), T_aceitos=r["T_aceitos"])
ok(r3["k"] == 2 and abs(r3["t"][0] - 3 / 60) < 1e-4, "em = 51 ms (o nível mudou numa gravação): o disparo mais perto, o de 50 ms")
yv = r["y"]["x"][-1]
i0 = int(np.argmin(np.abs(r["x"])))
ok(not r["env"] and abs(yv[i0]) < 0.05 and r["x"][0] < 0 and abs(r["x"][0] + 0.1 * 0.5 / 60) < 1e-12,
   f"a varredura: interpolada ({len(r['x'])} pontos), ~0 no disparo ({yv[i0]:.3f}), 10 % antes")
tp = np.arange(0, 0.01, 1e-7)
xp = np.where(np.arange(tp.size) % 20000 == 12345, 5.0, 0.0)             # um pulso de 0,1 µs a cada 2 ms
rp = g.calcula(tp, np.sin(2 * np.pi * 500 * tp), {"p": xp}, dict(CFG, hist=0, janela=4e-3, pontos=200))
ok(rp["env"] and len(rp["x"]) == 400 and np.nanmax(rp["y"]["p"][-1]) == 5.0,
   f"envoltória (20 mil amostras em 200 pontos): o pulso de uma amostra continua lá (máx {np.nanmax(rp['y']['p'][-1])})")
d = (np.sin(2 * np.pi * 1e3 * t) > 0).astype(float)
rd = g.calcula(t, d, {"d": d}, dict(CFG, nivel=0.5, hist=0, janela=2e-3, pontos=400))
vd = rd["y"]["d"][-1]
ok(set(np.unique(vd[np.isfinite(vd)])) == {0.0, 1.0}, "sinal digital: só 0 e 1 na varredura (o valor mantido, sem rampa entre amostras)")
z = np.zeros_like(t)
ok(g.calcula(t, z, {"x": x}, dict(CFG, modo="normal"))["estado"] == "esperando", "Normal com a fonte parada: esperando, sem varredura")
ra = g.calcula(t, z, {"x": x}, CFG)
ok(ra["estado"] == "auto" and len(ra["t"]) == 1 and abs(ra["t"][0] - (t[-1] - 0.9 * 2 / 60)) < 1e-12, "Auto sem disparo: a janela do fim, sem disparo")
xs = np.where(t < 0.04, x, 0.0)
rs = g.calcula(t, xs, {"x": xs}, dict(CFG, janela=0.5 / 60), vivo=True)
rs2 = g.calcula(t, xs, {"x": xs}, dict(CFG, janela=0.5 / 60), vivo=False)
ok(rs["estado"] == "auto" and rs2["estado"] == "disparo",
   "a fonte parou em 40 ms: ao vivo, o Auto volta a desenhar sem disparo; numa gravação, fica no último disparo")
ru = g.calcula(t, x, {"x": x}, dict(CFG, modo="unico", desde=0.04, janela=0.5 / 60))
rv = g.calcula(t, x, {"x": x}, dict(CFG, modo="unico", desde=0.095, janela=0.5 / 60))
ok(ru["estado"] == "disparo" and abs(ru["t"][0] - 3 / 60) < 1e-4 and rv["estado"] == "armado" and not rv["t"],
   f"Único armado em 40 ms: o disparo de {ru['t'][0] * 1e3:.2f} ms; armado em 95 ms: esperando")

# de 1 a 2 amostras por ponto (a janela de 20 ms a 10 µs num painel de 1000 a 2000 px): interpolar pularia amostras, e um
# pulso de uma amostra sumiria (o do gate de um transistor); com a envoltória, ele aparece em toda posição
sumiu, pontos_ = 0, 800
for N in (1000, 1200, 1590):
    tp = np.arange(4 * N) * 1e-5
    for pos in range(N + 7, 2 * N, 37):
        fonte_, pulso = np.zeros(4 * N), np.zeros(4 * N)
        fonte_[N:] = 1.0                                       # o disparo, na amostra N
        pulso[pos] = 1.0
        rp = g.calcula(tp, fonte_, {"p": pulso}, dict(CFG, nivel=0.5, hist=0.0, janela=N * 1e-5, pre=0.0, pontos=pontos_, modo="normal", k=0))
        sumiu += not np.nanmax(rp["y"]["p"][0]) == 1.0
ok(sumiu == 0, f"entre 1 e 2 amostras por ponto, um pulso de uma amostra sempre aparece ({sumiu} sumiram)")

# 3. o ajuste automático
s = g.sugere(t, x)
ok(s and abs(s["nivel"]) < 0.02 and 0 < s["hist"] < 0.1 and abs(s["janela"] - 2 / 60) < 1e-3 and s["pre"] == 0.1,
   f"ajuste num seno de 60 Hz: nível {s['nivel']:.3f}, histerese {s['hist']:.3f}, janela {s['janela'] * 1e3:.2f} ms")
s0 = g.sugere(t, z)
ok(s0 and s0["janela"] is None and g.sugere(t, np.full_like(t, np.nan)) is None, "ajuste numa fonte parada: sem janela; sem valor: nada")
# o botão do "Como usar" (1,8 V solto, 5 V apertado): solto, o Ajustar diz que a fonte está parada; os números do exemplo disparam
solto = np.full(20_000, 1.8); resto = solto + 1e-9 * np.sin(np.arange(solto.size)); tb = np.arange(solto.size) * 1e-5
aperto = solto.copy(); aperto[12_000:12_100] = 5.0                                      # 1 ms em 200: menos de 1 % da tela
p1, p2, p3 = (g.sugere(tb, y_) for y_ in (solto, resto, aperto))
ok(p1.get("parado") == 1.8 and abs(p2.get("parado", 9) - 1.8) < 1e-6 and "parado" not in s, f"o botão solto, com ou sem o resto numérico do solver: parado em {p1.get('parado')} V; um seno, não")
ok("parado" not in p3 and abs(p3["nivel"] - 3.4) < 1e-9 and 0 < p3["hist"] < 0.2, f"um aperto mais estreito que 1 % da tela conta: o nível no meio ({p3['nivel']:g} V)")
# o capacitor atrás da chave aberta, que carrega pela fuga dela (10 V, 1 GΩ e 2,2 µF: 4,5 mV por segundo): na tela, só anda, bem devagar ("devagar", com o nível de
# antes). Subindo ou descendo, com o resto do solver; quem volta, quem dá um degrau e quem anda mais que 5 % do valor, não
fuga = lambda t0, dt=2.5e-6: 10 * (1 - np.exp(-(t0 + tb * dt / 1e-5) / 2200)); resto9 = 1e-9 * np.sin(np.arange(tb.size))
lentos = {"a 0,13 V": fuga(29.1), "a 0,29 V, com o resto": fuga(64) + resto9, "descendo": 5 - fuga(29.1), "negativo": -fuga(29.1), "poucas amostras": fuga(29.1)[::1000]}
outros = {"o começo da carga (dobra na tela)": fuga(0.1), "um degrau de 12 para 12,3 V": np.where(tb < 0.1, 12, 12.3), "uma carga de 1 ms": 12 + 0.3 * (1 - np.exp(-np.maximum(0, tb - 0.1) / 1e-3)),
          "uma saída com ondulação": 12 + 0.05 * np.sin(2 * np.pi * 2e4 * tb + 0.3), "a crista de uma onda lenta": np.sin(np.pi / 2 + 0.2 * (tb - 0.1) / 0.1), "um seno": x[:tb.size]}
dl, do = ({k: g.sugere(tb[:y_.size], y_) for k, y_ in c.items()} for c in (lentos, outros))
ok(all(q.get("devagar") == lentos[k][-1] and "parado" not in q and min(lentos[k]) < q["nivel"] < max(lentos[k]) for k, q in dl.items()), f"quem só anda, bem devagar: { {k: round(q.get('devagar', 0), 4) for k, q in dl.items()} }")
ok(not any("devagar" in q or "parado" in q for q in do.values()), f"e estes não: { {k: 'devagar' in q for k, q in do.items()} }")
um = lambda nivel, hist: g.calcula(tb, aperto, {"v": aperto}, {"nivel": nivel, "borda": "subida", "hist": hist, "janela": 0.02, "pre": 0.1, "holdoff": 0, "modo": "unico", "n": 1, "pontos": 200, "desde": 0.05})["t"]
r_ = {c: um(*c) for c in ((3.4, 0.0), (3.4, 0.3), (0.0, 4.0), (1.8, 0.0))}
ok(all(len(r_[c]) == 1 and abs(r_[c][0] - 0.12) < 2e-5 for c in ((3.4, 0.0), (3.4, 0.3))) and not len(r_[(0.0, 4.0)]) and not len(r_[(1.8, 0.0)]),
   f"o exemplo do Como usar: nível 3,4 com histerese 0 ou 0,3 pega o aperto; nível 0 com histerese 4, e o nível no valor de solto, nunca ({r_})")

# 3b. a mudança: a fonte sai de onde estava estável, sem nível nem histerese
tm = np.arange(100_000) * 1e-5; rng = np.random.default_rng(3)
rc = lambda t0, a_, b_, tau: np.where(tm < t0, a_, b_ + (a_ - b_) * np.exp(-np.maximum(0, tm - t0) / tau))
pwm = lambda f, d: ((tm * f) % 1 < d) * 5.0
casos = {
    "uma chave que fecha e abre (1,8 → 5 → 1,8 V)": (np.where((tm > 0.3) & (tm < 0.6), 5, 1.8), [0.3, 0.6]),
    "um aperto de 3 ms": (np.where((tm > 0.3) & (tm < 0.303), 5, 1.8), [0.3]),
    "um botão que repica": (np.where((tm > 0.3) & ((tm > 0.302) | ((tm * 3e3) % 1 < 0.5)), 5, 1.8), [0.3]),
    "a carga de um capacitor, de 1 ms": (rc(0.3, 1.8, 5, 1e-3), [0.3]), "e de 1 s": (rc(0.3, 1.8, 5, 1.0), [0.3]),
    "a carga que entra num conversor com ondulação": (12 + 0.05 * np.sin(2 * np.pi * 2e4 * tm) - (tm > 0.5) * 1.5 * np.exp(-np.maximum(0, tm - 0.5) / 2e-3), [0.5]),
    "um PWM que passa de 5 para 8 V": (pwm(1e3, 0.4) * np.where(tm < 0.5, 1, 1.6), [0.5]),
    "ruído com um degrau": (rng.normal(size=tm.size) + 12 * (tm > 0.5), [0.5]),
    "parado, com o resto do solver": (1.8 + 1e-9 * rng.normal(size=tm.size), []), "zero": (0 * tm, []), "ruído": (rng.normal(size=tm.size), []),
    "PWM de 1 kHz": (pwm(1e3, 0.4), []), "PWM de 200 Hz a 5 %": (pwm(200, 0.05), []), "a rede": (180 * np.sin(2 * np.pi * 60 * tm), []),
    "uma onda mais lenta que a janela": (np.sin(2 * np.pi * 7 * tm), []), "a partida de um LC": (12 * (1 - np.exp(-tm / 5e-3) * np.cos(2 * np.pi * 300 * tm)), []),
}
errado = {n_: m_ for n_, (y_, c_) in casos.items() for m_ in [g.mudancas(tm, y_, 0.02)[0].round(5).tolist()] if len(m_) != len(c_) or any(abs(a_ - b_) > 1e-3 for a_, b_ in zip(m_, c_))}
ok(not errado, f"a mudança em {len(casos)} sinais: uma vez onde há, nenhuma onde não há {errado or ''}")
falsos = perdidos = n_s = 0
for _ in range(400):
    tt_ = np.arange(60_000) * 1e-5; J_ = 10 ** rng.uniform(-2.7, -1.3); f_ = 10 ** rng.uniform(np.log10(1.05 / J_), 4.3); fase, du, tipo = rng.uniform(0, 1), rng.uniform(0.05, 0.95), rng.integers(4)
    b_ = [np.sin(2 * np.pi * (f_ * tt_ + fase)), ((tt_ * f_ + fase) % 1 < du) * 2.0 - 1, np.abs((tt_ * f_ + fase) % 1 - 0.5) * 4 - 1, 0 * tt_][tipo]
    rip, dc, td, tau = 10 ** rng.uniform(-3, 0), rng.uniform(-10, 10), rng.uniform(0.35, 0.5), 10 ** rng.uniform(-4, -2.3)
    y_ = dc + rip * b_; z_ = y_ + rng.choice([-1, 1]) * rng.uniform(1, 5) * (2 * rip + 0.01 * abs(dc) + 0.01) * (1 - np.exp(-np.maximum(0, tt_ - td) / tau))
    a_, m_ = g.mudancas(tt_, y_, J_)[0], g.mudancas(tt_, z_, J_)[0]
    falsos += bool(np.any(a_ > max(5 * J_, 0.3))); perdidos += not np.any((m_ > td - 1e-4) & (m_ < td + 4 * tau + 1 / f_ + 1e-3)); n_s += 1
ok(not falsos and perdidos <= 1, f"e em {n_s} sorteados (onda, pulso, triângulo ou parado, com ondulação): {falsos} à toa, {perdidos} perdidas (só passa a do tamanho da ondulação e mais lenta que a janela)")
# o que a tela diz quando não há varredura: a mudança sem a janela inteira depois dela, e (ao vivo) a fonte que ainda não parou
y_ = np.where(np.arange(2001) * 1e-5 >= 0.01, 5.0, 1.8); r_ = g.calcula(np.arange(2001) * 1e-5, y_, {"y": y_}, dict(CFG, borda="mudanca", janela=0.02))
ok(r_["estado"] == "auto" and not r_["disparos"] and abs(r_["fora"] - 0.01) < 2e-5, f"uma mudança cuja janela não cabe na gravação: o instante dela vai junto ({r_['fora']})")
t_ = np.arange(40_000) * 1e-5; y_ = np.sin(2 * np.pi * 7 * t_); vivo_ = dict(CFG, borda="mudanca", janela=0.02, modo="normal", acabou=False)
r_ = [g.calcula(t_, y_, {"y": y_}, dict(vivo_, **c_), vivo=True) for c_ in ({}, {"modo": "unico", "desde": 0.1}, {"acabou": True})] + [g.calcula(t_, 0 * y_ + 1.8, {"y": y_}, vivo_, vivo=True)]
ok([q_["estado"] for q_ in r_] == ["medindo", "medindo", "esperando", "esperando"], f"ao vivo, numa onda mais lenta que a janela, o Normal também diz que espera a fonte parar ({[q_['estado'] for q_ in r_]})")
# o que derrubou a 1ª versão da regra (a revisão de 22/12): cada linha é o sinal, a janela e as mudanças certas
tl = np.arange(200_000) * 1e-5; pl = lambda f, d, f0=0.0: ((tl * f + f0) % 1 < d) * 1.0
aperta = lambda *q: np.where(np.any([(tl >= a_) & (tl < a_ + 0.1) for a_ in q], axis=0), 5, 1.8)
solta = lambda tau, volta: np.where((tl >= 0.05) & (tl < 0.1) | (tl >= 0.1 + volta), 5.0, 5 * np.exp(-np.maximum(0, tl - 0.1) / tau) * (tl >= 0.1))
onda = 10 * np.sin(2 * np.pi * 60 * tl)
duros = [("PWM com a janela de dois períodos (a do Ajustar)", pl(1e3, 0.4), 2e-3, []), ("e o que passa de 5 para 8 V", pl(1e3, 0.4) * np.where(tl < 0.5, 5, 8), 2e-3, [0.5])]
duros += [(f"onda quadrada de 60 Hz, fase {f0:.1f}", pl(60, 0.5, f0), 0.02, []) for f0 in np.arange(0, 1, 0.2)] + [(f"meia onda, fase {f0:.1f}", np.maximum(0, np.sin(2 * np.pi * (60 * tl + f0))), 0.02, []) for f0 in np.arange(0, 1, 0.2)]
duros += [(f"o capacitor que descarrega em {tau} s e o botão de novo {v_} s depois", solta(tau, v_), 0.02, [0.05, 0.1, 0.1 + v_]) for tau, v_ in ((0.01, 0.2), (0.02, 0.3), (0.047, 0.8))]
duros += [(f"10 A que vão a zero em {tau:.3f} s", np.where(tl < 0.1, 10, 10 * np.exp(-np.maximum(0, tl - 0.1) / tau)), 0.02, [0.1]) for tau in rng.uniform(0.005, 0.05, 20)]
duros += [(f"{nome}, janela de {J_} s", y_, J_, []) for J_ in (1e-3, 4e-3) for nome, y_ in (("a partida lenta com ondulação", 12 * (1 - np.exp(-tl / 0.05)) + 0.025 * np.sin(2 * np.pi * 5e3 * tl)),
          ("a corrente de 60 Hz com ondulação", onda + 0.5 * np.sin(2 * np.pi * 5e3 * tl)), ("a onda de 2 Hz", np.sin(2 * np.pi * 2 * tl)), ("ruído", rng.normal(size=tl.size)))]
duros += [("PWM que liga, para e liga de novo", np.where((tl > 0.3) & (tl < 0.6) | (tl > 1.2), 5 * pl(1e3, 0.4), 0), 0.02, [0.3, 1.2]), ("três apertos em sete janelas", aperta(0.5, 0.9, 1.3), 0.2, [0.5, 0.9, 1.3]),
          ("rampa de 1 s, 50 ms parada e a carga", np.where(tl < 1, 100 * tl, np.where(tl < 1.05, 100, 90)), 0.02, [1.05]), ("0,2 nA → 0,9 nA", np.where(tl < 0.5, 2e-10, 9e-10), 0.02, [0.5]),
          ("com amostras sem valor", np.where(np.arange(tl.size) % 2, np.nan, np.where(tl < 0.5, 1.8, 5)), 0.02, [0.5]), ("uma gravação curta, com o degrau no começo", np.where(tl[:10_000] > 0.01, 5, 1.8), 0.02, [0.01])]
# os da 2ª revisão: o resto da acomodação, a ondulação pequena com o resto do LC, a crista com ondulação e a crista com ruído
duros += [(f"o capacitor que carrega por RC e a chave que o descarrega em {k_} constantes de tempo", np.where(tl < 0.05 * k_, 5 * (1 - np.exp(-tl / 0.05)), 0.0), 0.02, [0.05 * k_]) for k_ in (6, 7, 9)]
duros += [(f"o botão com RC de 47 ms, de novo {v_} s depois", np.where(tl < 0.2, 0, np.where(tl < 0.3, 5, np.where(tl < 0.3 + v_, 5 * np.exp(-np.maximum(0, tl - 0.3) / 0.047), 5))), 0.02, [0.2, 0.3, 0.3 + v_]) for v_ in (0.3, 0.45)]
tri_ = lambda f: 2 * np.abs(2 * ((tl * f) % 1) - 1) - 1
duros += [(f"o buck que ainda oscila {r_} V e o degrau de carga", 19.3 * (1 - np.exp(-tl / 0.0275) * np.cos(2 * np.pi * 70 * tl)) + r_ * tri_(2e3) - 5 * (tl >= 0.3), J_, [0.3]) for r_ in (0.03, 0.1) for J_ in (0.01, 0.02)]
duros += [(f"60 Hz com {r_:.0%} de ondulação, janela de {J_} s", onda + 5 * r_ * tri_(5e3), J_, []) for r_ in (0.1, 0.3, 0.5) for J_ in (0.002, 0.003, 0.005)]
duros += [(f"60 Hz com ruído, janela de {J_} s", onda + 0.1 * rng.normal(size=tl.size), J_, []) for J_ in (0.002, 0.005)]
duros += [("a carga que entra e sai 20 ms depois", 12 + 0.05 * tri_(5e3) - 1.5 * ((tl >= 0.1) & (tl < 0.12)), 0.002, [0.1, 0.12]), ("uma mudança de 1 % e lenta", 10 + 0.01 * tri_(5e3) + 0.11 * (1 - np.exp(-np.maximum(0, tl - 0.5) / 0.015)), 0.02, [0.5])]
errado = {n_: m_ for n_, y_, J_, c_ in duros for m_ in [g.mudancas(tl[:y_.size], y_, J_)[0].round(5).tolist()] if len(m_) != len(c_) or any(abs(a_ - b_) > 5e-3 for a_, b_ in zip(m_, c_))}
ok(not errado, f"{len(duros)} sinais difíceis (PWM na janela do Ajustar, caudas, partida lenta, crista de 60 Hz, ruído, nA, sem valor) {errado or ''}")
# o passo variável de um script (o intervalo longo não é um buraco), e a rodada ao vivo, que cresce: a mesma resposta da gravação
passos_ = np.where(rng.random(6000) < 0.3, rng.uniform(5e-5, 2e-4, 6000), rng.uniform(5e-6, 1e-5, 6000)); tv = np.cumsum(passos_); m_ = g.mudancas(tv, np.where(tv < tv[3500], 12.0, 11.2), 0.005)[0]
ok(len(m_) == 1 and abs(m_[0] - tv[3500]) < 3e-4, f"passo variável: a mudança em {tv[3500]:.5f} s, achada em {np.round(m_, 5).tolist()}")
# as duas da 3ª revisão: poucos intervalos longos, mas seguidos (o trecho parado), e o passo que engrossa no fim (a janela é em tempo)
tv = np.concatenate([np.arange(0, 0.5, 1e-3), 0.5 + np.arange(100_000) * 1e-6, 0.6 + np.arange(1e-3, 0.3, 1e-3)]); m_ = g.mudancas(tv, np.where(tv < 0.5, 12.0, 12 - 2 * (1 - np.exp(-np.maximum(0, tv - 0.5) / 2e-3))), 0.02)[0]
tg_ = np.concatenate([np.arange(100_000) * 1e-6, 0.1 + np.arange(6000) * 5e-5]); m2_ = g.mudancas(tg_, ((tg_ * 1e3) % 1 < 0.4) * 5.0, 0.02)[0]
ok(len(m_) == 1 and abs(m_[0] - 0.5) < 1e-3 and not len(m2_), f"o passo que afina na mudança: {np.round(m_, 5).tolist()}; um PWM em que ele engrossa no fim: {len(m2_)} mudanças")
# a crista achatada (a rede, a referência com 3ª harmônica), com a janela menor que o período, com e sem ondulação: nada muda
falsos_ = []; tc_ = np.arange(50_000) * 2e-5
for nome, a3, a5 in (("3ª de 1/6", 1 / 6, 0), ("3ª de 0,3", 0.3, 0), ("5ª de −5 %", 0, -0.05), ("a rede", 0.05, -0.02)):
    for J_ in (0.0015, 0.002, 0.003, 0.004, 0.006, 0.012):
        for r_ in (0, 0.01, 0.05):
            for f0 in rng.uniform(0, 1, 2):
                w_ = 2 * np.pi * (50 * tc_ + f0); y_ = 180 * (np.sin(w_) + a3 * np.sin(3 * w_) + a5 * np.sin(5 * w_) + r_ * (2 * np.abs(2 * ((tc_ * 5e3) % 1) - 1) - 1)); m_ = g.mudancas(tc_, y_, J_)[0]
                falsos_ += [(nome, J_, r_, len(m_))] if len(m_) else []
ok(not falsos_, f"144 ondas de crista achatada, com janelas de 1,5 a 12 ms: nenhuma mudança {falsos_[:4] or ''}")
# uma gravação de 3 a 6 períodos (a janela não cabe quatro vezes): os pulsos que se repetem não são mudanças; os apertos à mão, sim
pulsos_ = [(n_, d_, k_, f0) for n_ in (3, 3.5, 6) for d_ in (0.05, 0.1, 0.2, 0.5) for k_ in (1, 2) for f0 in (0, 0.25, 0.5, 0.75) for m_ in [g.mudancas(tl[:int(n_ / 60 * 1e5)], pl(60, d_, f0)[:int(n_ / 60 * 1e5)], k_ / 60)[0]] if len(m_)]
m_, m2_ = (g.mudancas(tl[:100_000], aperta_[:100_000], J_)[0].round(4).tolist() for aperta_, J_ in ((aperta(0.3, 0.6), 0.2), (np.where(tl > 0.3, 5, 1.8), 0.9)))
ok(not pulsos_ and m_ == [0.3, 0.6] and m2_ == [0.3], f"gravação curta: os pulsos de 60 Hz não disparam {pulsos_[:3] or ''}; dois apertos em 1 s: {m_}; um degrau com a janela de 0,9 s: {m2_}")
# e o degrau de carga numa saída com ondulação, na mesma gravação curta: a ondulação volta sempre à faixa, o degrau não
tq_ = tl[:10_000]; achou_ = sum(bool(len(m_) and abs(m_[0] - tc) < 3e-5) for tc in np.linspace(0.0505, 0.08, 40) for m_ in [g.mudancas(tq_, 12 + 0.05 * (2 * np.abs(np.sin(np.pi * 120 * tq_)) - 1) - 0.5 * (tq_ >= tc), 0.05)[0]])
ok(achou_ == 40, f"um degrau de 5 vezes a ondulação numa gravação de duas janelas, com metade dela para aprender: {achou_} de 40")
# o passo variável com um pulso mais curto que o passo dos trechos parados: a grade não o pula
pego_ = []
for L_ in (20e-6, 100e-6, 400e-6):
    for t1_ in rng.uniform(0.3, 0.9, 10):
        tp_, h_, ev_ = [0.0], 5e-4, [t1_, t1_ + L_]
        while tp_[-1] < 1:
            if ev_ and tp_[-1] + h_ >= ev_[0]:
                tp_ += [ev_[0] - 1e-9, ev_.pop(0)]; h_ = 1e-6
            else:
                tp_.append(tp_[-1] + h_); h_ = min(5e-4, 1.1 * h_)
        tp_ = np.array(tp_); m_ = g.mudancas(tp_, np.where((tp_ >= t1_) & (tp_ < t1_ + L_), 5.0, 0.0), 0.05)[0]; pego_.append(bool(len(m_)) and abs(m_[0] - t1_) < 1e-4)
ok(all(pego_), f"passo variável de até 0,5 ms: os pulsos de 20 a 400 µs aparecem ({sum(pego_)} de {len(pego_)})")
# o botão com RC solto no fim da carga: ela só subia, e descer é uma mudança
solta_ = {}
for tau_, J_, ap_ in ((0.01, 0.01, 0.04), (0.01, 0.01, 0.045), (0.01, 0.01, 0.06), (0.047, 0.05, 0.2)):
    for f0 in np.linspace(0, J_ / 8, 5, endpoint=False):
        t1_ = 5 * J_ + f0; t2_ = t1_ + ap_; m_ = g.mudancas(tl, np.where(tl < t2_, 5 * (1 - np.exp(-np.maximum(0, tl - t1_) / tau_)), 5 * (1 - np.exp(-ap_ / tau_)) * np.exp(-np.maximum(0, tl - t2_) / tau_)), J_)[0]
        solta_[tau_, ap_] = solta_.get((tau_, ap_), 0) + bool(np.any((m_ > t2_ - 2e-5) & (m_ < t2_ + J_)))
ok(set(solta_.values()) == {5}, f"o botão com RC, solto no fim da carga: {solta_} de 5 cada")
# mas o retificador de meia onda com capacitor desce sempre no mesmo passo: com a janela curta, a recarga de cada período não é uma mudança
vc_, sr_ = np.zeros(25_000), 17 * np.sin(2 * np.pi * 60 * tl[:25_000]); v_ = 17.0
for i in range(25_000):
    v_ += 1e-5 / 4700e-6 * (max(0.0, sr_[i] - v_) / 0.2 - v_ / 100); vc_[i] = v_
rec_ = {J_: int(np.count_nonzero(g.mudancas(tl[:25_000], vc_, J_)[0] > 0.1)) for J_ in (5e-4, 1e-3, 2e-3, 2.5e-3, 3e-3)}
ok(not any(rec_.values()), f"o retificador de meia onda com capacitor, sem nada mudar: {rec_} disparos")
# e os pulsos que decaem (a comutação num RC), em pouco mais de dois períodos gravados: o segundo sai igual ao primeiro
dec_ = [(Tg, tau_, f0) for Tg in (0.036, 0.041, 0.046) for tau_ in (0.6e-3, 1.2e-3, 2.5e-3) for f0 in np.arange(10) / 10 for tq_ in [tl[:round(Tg * 1e5)]] if len(g.mudancas(tq_, 5 * np.exp(-((tq_ * 60 + f0) % 1) / 60 / tau_), 0.02)[0])]
ok(not dec_, f"90 gravações curtas de pulsos que decaem: nenhuma mudança {dec_[:3] or ''}")
cedo = []
for nome, y_, J_ in (("meia onda de 50 Hz", np.maximum(0, -np.sin(2 * np.pi * 50 * tl)), 0.02), ("PWM de 100 Hz que começa desligado", ((tl * 100) % 1 >= 0.6) * 1.0, 0.01), ("degrau", np.where(tl > 0.05, 5, 1.8), 0.02)):
    for k_ in range(100, 12_000, 100):
        a_, est_ = g.mudancas(tl[:k_], y_[:k_], J_, acabou=False)
        if len(a_) and not (nome == "degrau" and abs(a_[0] - 0.05) < 2e-5):
            cedo.append((nome, k_, a_[:2])); break
    cedo += [(nome, "não achou")] if nome == "degrau" and not len(a_) else []
ok(not cedo, f"uma rodada com fim, olhada a cada 1 ms desde o começo: o 1º pulso de um sinal periódico não dispara, o degrau sim {cedo or ''}")
xm = np.where((tm > 0.3) & (tm < 0.6), 5, 1.8); cm = {"nivel": 0, "hist": 4, "borda": "mudanca", "janela": 0.02, "pre": 0.1, "holdoff": 0, "modo": "auto", "n": 1, "pontos": 200}
r_ = g.calcula(tm, xm, {"v": xm}, cm); u_ = g.calcula(tm, xm, {"v": xm}, dict(cm, modo="unico", desde=0.4), vivo=True)
ok(r_["disparos"] == 2 and r_["k"] == 1 and abs(r_["t"][0] - 0.6) < 2e-5 and abs(u_["t"][0] - 0.6) < 2e-5, f"nas varreduras: {r_['disparos']} mudanças na gravação (o nível e a histerese não contam); o Único armado em 0,4 s pega a de {u_['t'][0]:.4f} s")
m1, m2 = (g.calcula(tm[:n_], y_[:n_], {}, dict(cm, modo="unico", desde=0.0), vivo=True)["estado"] for n_, y_ in ((50_000, 1.8 + 0 * tm), (50_000, np.sin(2 * np.pi * 7 * tm))))
ok((m1, m2) == ("armado", "medindo"), f"o sinal parado: {m1}; o que não para: {m2} (ainda não há de onde mudar)")
u_ = g.calcula(tl[:6900], np.where(tl[:6900] < 0.05, 1.8, 5 - 3.2 * np.exp(-np.maximum(0, tl[:6900] - 0.05) / 0.05)), {}, dict(cm, modo="unico", desde=0.0, acabou=False), vivo=True)
ok(u_["estado"] == "disparo" and not u_["medindo"], f"o Único que já capturou não diz que ainda espera, com a fonte se acomodando depois ({u_['estado']}, medindo {u_['medindo']})")
# a rodada que acabou antes de a janela caber: conta só o que mudou depois do clique
fx_ = lambda sinal, fim, desde: (lambda q_: (q_["estado"], q_["fora"] and round(q_["fora"], 3)))(g.calcula(tl[:round(fim * 1e5)], sinal[:round(fim * 1e5)], {}, dict(cm, modo="unico", desde=desde, acabou=True), vivo=True))
f1_, f2_ = fx_(np.where((tl >= 0.2) & (tl < 0.3), 5, 1.8), 0.304, 0.25), fx_(np.where(tl < 0.3, 5, 1.8), 0.312, 0.302)
ok(f1_ == ("armado", 0.3) and f2_[1] is None, f"a mudança que não coube: a de depois do clique, mesmo com outra antes {f1_}; a de antes dele não conta {f2_}")
serv = (R / "simu" / "servidor.py").read_text(encoding="utf-8")
ok(tuple(re.findall(r'"(\w+)"', re.search(r'\("borda", \(([^)]*)\)', serv).group(1))) == g.BORDAS, "o layout do circuito guarda as mesmas bordas que o gatilho conhece")

# 4. as rotas, num scope subido aqui
TMP = Path(tempfile.mkdtemp(prefix="maisim-gatilho-"))
with socket.socket() as so:
    so.bind(("127.0.0.1", 0))
    PORTA = so.getsockname()[1]
env = json.loads(subprocess.check_output([sys.executable, str(R / "config" / "ler_config.py"), "teste", "--json"]))
env = {**{k: v for k, v in os.environ.items() if not k.startswith("MAISIM_")}, **env,
       "MAISIM_PORTA_SCOPE": str(PORTA), "MAISIM_DADOS": str(TMP), "MAISIM_RODADAS": str(TMP / "rodadas"), "MAISIM_SCOPE_PASTAS": ""}
(TMP / "rodadas" / "r1").mkdir(parents=True)
tg = np.arange(0, 2, 1e-6)
ARQ = TMP / "rodadas" / "r1" / "scope_gatilho.npz"
np.savez_compressed(ARQ, meta=np.array(json.dumps({"planta": "gecko-maisim", "rotulo": "gatilho"})), t=tg,
                    v=np.sin(2 * np.pi * 60 * tg), w=np.cos(2 * np.pi * 60 * tg))
srv = subprocess.Popen([sys.executable, str(R / "scope" / "servidor.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
BASE = f"http://127.0.0.1:{PORTA}/maisim/scope/"


def pede(rota, q=None, corpo=None):
    url = BASE + rota + ("?" + urllib.parse.urlencode(q) if q else "")
    req = urllib.request.Request(url, data=None if corpo is None else json.dumps(corpo).encode(),
                                 headers={"Content-Type": "application/json"} if corpo is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def le(b):                                       # o binário MAIG, como a página lê
    assert b[:4] == b"MAIG", b[:40]
    H = struct.unpack("<I", b[4:8])[0]
    cab = json.loads(b[8:8 + H])
    base = (8 + H + 3) // 4 * 4
    v = np.frombuffer(b[base:], dtype="<f4")
    n = cab["n_x"]
    return cab, v[:n], [[v[n * (1 + i * len(cab["canais"]) + j):n * (2 + i * len(cab["canais"]) + j)] for j in range(len(cab["canais"]))]
                        for i in range(len(cab["t"]))]


try:
    for _ in range(100):
        try:
            if pede("rodadas")[0] == 200:
                break
        except OSError:
            time.sleep(0.1)
    rel = str(ARQ)
    q = {"arq": rel, "fonte": "v", "canais": "v,w,nada", "nivel": 0, "hist": 0.01, "janela": 1 / 60, "pre": 0.25, "n": 2, "pontos": 300}
    a = time.time()
    st, b = pede("gatilho", q)
    dt1 = time.time() - a
    cab, xg, vs = le(b)
    ok(st == 200 and cab["estado"] == "disparo" and cab["canais"] == ["v", "w"] and cab["faltam"] == ["nada"] and len(vs) == 2 and cab["env"]
       and abs(xg[0] + 0.25 / 60) < 1 / 60 / 300 and abs(float(vs[-1][0][np.argmin(np.abs(xg))])) < 0.05 and abs(float(vs[-1][1][np.argmin(np.abs(xg))]) - 1) < 0.02,
       f"gravação de 2 milhões de amostras: 2 varreduras de v e w ({cab['disparos']} disparos), v ~ 0 e w ~ 1 no disparo (envoltória de 55 µs por ponto), 25 % antes; o que falta dito; {dt1:.2f} s")
    a = time.time()
    st, b = pede("gatilho", dict(q, k=10, n=1))
    dt2 = time.time() - a
    cab2, _, vs2 = le(b)
    ok(st == 200 and cab2["k"] == 10 and abs(cab2["t"][0] - 11 / 60) < 1e-5 and dt2 < max(0.5, dt1),
       f"navegar ao disparo k = 10 ({cab2['t'][0] * 1e3:.2f} ms): {dt2 * 1e3:.0f} ms (os disparos no cache)")
    st, b = pede("gatilho/ajuste", {"arq": rel, "fonte": "v"})
    aj = json.loads(b).get("ajuste") or {}
    ok(st == 200 and abs(aj.get("nivel", 9)) < 0.01 and abs(aj.get("janela", 0) - 2 / 60) < 1e-4, f"ajuste da gravação: {aj}")
    # a Mudança na gravação: o cache dos disparos distingue a borda e a janela
    qm = dict(q, borda="mudanca", n=1); a = time.time(); m_ = le(pede("gatilho", qm)[1])[0]; dtm = time.time() - a
    ok(m_["estado"] == "auto" and m_["disparos"] == 0 and le(pede("gatilho", q)[1])[0]["disparos"] == cab["disparos"], f"a Mudança num seno: nenhuma, em {dtm:.2f} s; a subida, os mesmos {cab['disparos']} disparos")
    # e o que foi pedido com outro instante de armar não corta a lista de quem pede depois
    qd = dict(q, janela=1 / 50, n=1); d1, d2 = (le(pede("gatilho", q_)[1])[0]["disparos"] for q_ in (dict(qd, modo="normal", desde=1.0), qd))
    ok(0 < d1 < 0.6 * d2 and d2 > 100, f"os disparos desde 1 s ({d1}) não ficam no lugar de todos ({d2})")
    e1 = pede("gatilho", dict(q, janela="-1"))
    e2 = pede("gatilho", dict(q, borda="lado"))
    e3 = pede("gatilho", dict(q, fonte="nada"))
    e4 = pede("gatilho", dict(q, arq="/etc/passwd"))
    ok(e1[0] == 400 and b"janela" in e1[1] and e2[0] == 400 and b"borda" in e2[1] and e3[0] == 404 and e4[0] == 400,
       f"pedidos errados: janela negativa e borda desconhecida 400 (o campo dito), fonte que não existe 404, arquivo fora das pastas 400")
    # ao vivo
    pede("publicar", corpo={"tipo": "inicio", "meta": {"planta": "gecko-maisim", "rotulo": "vivo"}})
    ev = urllib.request.urlopen(BASE + "eventos", timeout=10)
    rodada = None
    for _ in range(50):
        ln = ev.readline().decode()
        if ln.startswith("data:") and "_rodada_vivo" in ln:
            rodada = json.loads(ln[5:])["_rodada_vivo"]
            break
    ev.close()
    tv = np.arange(0, 0.2, 1e-5)
    pede("publicar", corpo={"tipo": "dados", "lote": {"t": tv.tolist(), "v": np.sin(2 * np.pi * 60 * tv).tolist(), "u": [None] * tv.size}})
    qv = {"rodada": rodada, "fonte": "v", "canais": "v,u", "nivel": 0, "hist": 0.01, "janela": 1 / 60, "pre": 0.1, "n": 3, "pontos": 200}
    st, b = pede("gatilho", qv)
    cab, xg, vs = le(b)
    ok(st == 200 and cab["vivo"] and cab["estado"] == "disparo" and len(cab["t"]) == 3 and abs(cab["t"][-1] - 11 / 60) < 1e-4
       and np.all(np.isnan(vs[-1][1])), f"ao vivo: as 3 mais novas, a última em {cab['t'][-1] * 1e3:.2f} ms (a rodada vai até 200 ms); o sinal sem valor, NaN")
    st, b = pede("gatilho", dict(qv, modo="unico", desde=0.1))
    cab = le(b)[0]
    ok(st == 200 and cab["estado"] == "disparo" and abs(cab["t"][0] - 7 / 60) < 1e-4, f"ao vivo, Único armado em 100 ms: {cab['t'][0] * 1e3:.2f} ms")
    c1 = le(pede("gatilho", dict(qv, modo="unico", desde=0.1, de=0.105))[1])[0]
    c2 = le(pede("gatilho", dict(qv, modo="unico", desde=0.1, de=0.15))[1])[0]
    ok(abs(c1["t"][0] - 7 / 60) < 1e-4 and abs(c2["t"][0] - 10 / 60) < 1e-4,
       f"Único com de (de onde a página ainda não olhou): o mesmo disparo de 105 ms; de 150 ms, só os de depois ({c2['t'][0] * 1e3:.2f} ms)")
    # a fonte parada por mais amostras do que o scope procura para trás: o Normal espera (a página guarda a última), sem reler tudo
    srv_procura = int(re.search(r"^VIVO_PROCURA_MAX = ([\d_]+)", (R / "scope" / "servidor.py").read_text(), re.M).group(1))
    tp = np.arange(tv.size, tv.size + srv_procura + 50_000) * 1e-5
    pede("publicar", corpo={"tipo": "dados", "lote": {"t": tp.tolist(), "v": np.zeros(tp.size).tolist(), "u": [None] * tp.size}})
    t0 = time.perf_counter(); st, b = pede("gatilho", dict(qv, modo="normal", n=1)); dtn = time.perf_counter() - t0
    cab = le(b)[0]
    ok(st == 200 and cab["estado"] == "esperando" and not cab["t"], f"ao vivo, Normal com a fonte parada há {tp.size} amostras: esperando ({dtn * 1e3:.0f} ms)")
    st, b = pede("gatilho", dict(qv, rodada="outra"))
    ok(st == 409, "a rodada que a página tem já não é a do scope: 409 (a página espera a dela)")
    st, b = pede("gatilho/ajuste", {"rodada": rodada, "fonte": "v"})
    ok(st == 200 and abs(json.loads(b)["ajuste"]["janela"] - 2 / 60) < 1e-3, "ajuste ao vivo")
finally:
    srv.terminate()
    try:
        srv.wait(timeout=10)
    except subprocess.TimeoutExpired:
        srv.kill()
    err = srv.stderr.read().decode(errors="replace")
    ok("Traceback" not in err, "o servidor sem erro" + (f": {err[-600:]}" if "Traceback" in err else ""))
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if falhas else 0)
