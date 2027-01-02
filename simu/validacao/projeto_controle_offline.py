"""O projeto de controle (simu/script_api/maisim_control.py), sem servidor: cada resultado conferido por um caminho que não usa
a mesma conta.
- a planta digitada: o texto do bloco TF, os polos, o ganho; os erros, com a chave;
- a planta amostrada, com qualquer atraso: contra a integração passo a passo do circuito, com o degrau de cada amostra;
- o compensador em z: o que o compensador.py da biblioteca devolve, amostra a amostra, com um seno na entrada;
- o projeto: o cruzamento e a margem pedidos são os da malha que roda, em plantas ao acaso, nos quatro tipos;
- a margem de ganho (Bode) contra o ganho que leva um polo à fronteira; e o degrau: assenta logo abaixo dele, cresce logo acima;
- o lugar das raízes: em k = 0 os polos abertos, em k = 1 os fechados, os ramos contínuos;
- a planta do circuito: buck, boost, buck-boost, SEPIC e buck síncrono com filtro de entrada, contra o mapa exato de um período
  chaveado (sem média); os diodos que conduzem achados sozinhos; a condução descontínua e a saída impossível recusadas;
- a cascata: a planta da externa contra Ti·Gv/Gi, com a interna fechada; o degrau, amostra a amostra, contra o sistema linear; os
  limites; a margem do Bode contra o ganho que leva um polo à fronteira; o que não é uma cascata, recusado;
- o PID ↔ zeros e polos; a sugestão cumpre o que promete; a figura é gravada; cada mensagem com os seus valores."""
import math
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "simu" / "script_api"), str(RAIZ / "simu" / "biblioteca_controle")]
import compensador  # noqa: E402
import maisim_control as mc  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c)


def erro(chave, fn):
    try:
        fn()
    except mc.ControlError as e:
        return e.key == chave and str(e).startswith("maisim_control: ")
    return False


sorte = np.random.default_rng(7)

# 1. a planta digitada
p = mc.tf("48", "1 + 1e-4 s + 1e-7 s^2")
s = 2j * np.pi * np.array([10.0, 500.0, 5e3])
ok(np.allclose(p([10.0, 500.0, 5e3]), 48 / (1 + 1e-4 * s + 1e-7 * s ** 2), rtol=1e-12) and abs(p.gain - 48) < 1e-9
   and np.allclose(sorted(p.poles, key=lambda x: x.imag), sorted(np.roots([1e-7, 1e-4, 1]), key=lambda x: x.imag)), "a planta digitada: a resposta, o ganho e os polos")
q = mc.tf("2 (1 + s/1000)", "s (1 + s/50)", delay=1e-4)
ok(np.allclose(q([30.0]), 2 * (1 + 60j * np.pi / 1000) / (60j * np.pi * (1 + 60j * np.pi / 50)) * np.exp(-60j * np.pi * 1e-4), rtol=1e-12) and q.gain == math.inf,
   "um integrador, um zero e um atraso puro")
pq = (p * 0.5) * mc.tf("1", "1 + s/2000")
ok(np.allclose(pq([700.0]), p([700.0]) * 0.5 / (1 + 1400j * np.pi / 2000), rtol=1e-12) and len(pq.poles) == 3, "em série com um ganho e com o filtro do sensor")
ok(all(erro(k, f) for k, f in (("tf", lambda: mc.tf([1], [1, 1])), ("tf", lambda: mc.tf("1", "1 + x")), ("tf", lambda: mc.tf("0", "s")),
                               ("improper", lambda: mc.tf("1 + s^2", "1 + s")), ("delay", lambda: mc.tf("1", "1 + s", delay=-1)))), "o que não é planta é recusado, com a chave do erro")

# 2. a planta amostrada, com atraso qualquer: contra o passo a passo do circuito (a entrada em degraus, atrasada)
pior = 0.0
for atraso in (0.0, 0.3, 1.0, 1.0 + 1 / 3, 2.5):
    Ts, sub = 1e-4, 3000
    a, b, c = p.a, p.b, p.c
    F, G, C = p.sampled(Ts, atraso * Ts)
    us = sorte.normal(size=25)
    x, z = np.zeros((len(F), 1)), np.zeros((2, 1))
    f1, g1 = mc._hold(a, b, Ts / sub)
    for k in range(25):
        pior = max(pior, abs(float((C @ x)[0, 0] - (c @ z)[0, 0])))
        x = F @ x + G * us[k]
        for j in range(sub):                                  # u(t − atraso), no meio de cada passinho
            i = math.floor(k + (j + 0.5) / sub - atraso)
            z = f1 @ z + g1 * (us[i] if i >= 0 else 0.0)
ok(pior < 1e-8 * 48, f"a planta amostrada, com 0, 0,3, 1, 1,33 e 2,5 períodos de atraso, igual ao passo a passo (diferença {pior:.1e})")

# 3. o compensador em z contra o código da biblioteca (um seno, depois do transitório)
Ts, pior = 1e-5, 0.0
for par in ((50.0, 250.0, 0.0, 0.0, 0.0), (50.0, 250.0, 0.0, 9e3, 0.0), (50.0, 250.0, 300.0, 9e3, 15e3), (50.0, 250.0, 300.0, 9e3, 0.0)):
    comp = mc.Compensator(*par)
    e = compensador.iniciar(*par, Ts, -1e9, 1e9)
    n, f = 4000, 2000.0                                       # 50 amostras por ciclo: 80 ciclos inteiros
    ang = 2 * np.pi * f * Ts * np.arange(n)
    u = np.array([compensador.passo(e, x) for x in np.sin(ang)])
    meio = slice(n // 2, n)
    u = u[meio] - np.mean(u[meio])                            # o integrador guarda um nível
    pior = max(pior, abs(2 * np.mean(u * np.exp(-1j * ang[meio])) * 1j / comp(f, Ts)[0] - 1))
ok(pior < 1e-6, f"o compensador em z é o compensador.py, amostra a amostra (diferença {pior:.1e})")
c3 = mc.Compensator(50.0, 250.0, 300.0, 9e3, 15e3)
ok(abs(c3(100.0, 1e-7)[0] / c3(100.0)[0] - 1) < 1e-6, "e com o Ts pequeno chega no C(s)")
ok(np.allclose(mc.Compensator(50.0, 250.0, integrator="backward")([1e3], Ts), 50 / (2 * np.pi * 250) + 50 * Ts * np.exp(0.02j * np.pi) / (np.exp(0.02j * np.pi) - 1), rtol=1e-9),
   "o PI do módulo pi (integral que soma ki·Ts·erro)")

# 4. o projeto, em plantas ao acaso: o cruzamento e a margem pedidos
feitos, pior_f, pior_m, pior_g, degraus = {k: 0 for k in mc.KINDS}, 0.0, 0.0, 0.0, 0
for caso in range(160):
    w0, zeta, k0 = 2 * np.pi * 10 ** sorte.uniform(2, 3), sorte.uniform(0.05, 1.5), 10 ** sorte.uniform(-1, 2.5)
    planta = mc.tf(k0, f"1 + {2 * zeta / w0!r} s + {1 / w0 ** 2!r} s^2") if caso % 2 else mc.tf(k0, f"1 + {1 / w0!r} s")
    Ts = None if caso % 5 == 0 else 10 ** sorte.uniform(-5.3, -4)
    tipo, fc, pm = list(mc.KINDS)[caso % 4], w0 / 2 / np.pi * sorte.uniform(0.5, 5), sorte.uniform(35, 75)
    try:
        comp = mc.design(planta, tipo, fc, pm, Ts)
    except mc.ControlError as e:
        if e.key not in ("phase", "phase_low", "fc_nyquist"):
            raise
        continue
    malha = mc.Loop(planta, comp, Ts)
    h = malha(fc)[0]
    pior_f, pior_m = max(pior_f, abs(abs(h) - 1)), max(pior_m, abs(math.degrees(np.angle(h)) % 360 - 180 - pm))
    feitos[tipo] += 1
    m = malha.margins()
    if not m["stable"]:
        continue
    kc = malha.critical_gain()
    if math.isfinite(m["gm"]) and m["gm"] < 1e3 and (Ts or not malha.delay):
        pior_g = max(pior_g, abs(kc / m["gm"] - 1))
    if Ts and math.isfinite(kc) and degraus < 12:             # logo abaixo do limite assenta, logo acima cresce
        fins = []
        for g in (0.9 * kc, 1.1 * kc):
            outro = mc.Compensator(comp.ki * g, comp.fz1, comp.fz2, comp.fp1, comp.fp2)
            t, y, _ = mc.Loop(planta, outro, Ts).step(1.0, time=600 * max(Ts, 0.1 / m["fg"]))
            fins.append(np.max(np.abs(y[-len(y) // 10:] - 1)) / max(np.max(np.abs(y[: len(y) // 4] - 1)), 1e-12))
        degraus += 1
        if not fins[0] < 1 < fins[1]:
            ok(False, f"degrau {degraus}: a 0,9 do ganho crítico ({kc:.2f} vezes) assenta, a 1,1 cresce ({fins[0]:.2g} e {fins[1]:.2g})")
ok(min(feitos.values()) >= 8 and pior_f < 1e-9 and pior_m < 1e-7,
   f"o projeto cruza onde foi pedido e com a margem pedida: {feitos} plantas ao acaso (erros {pior_f:.0e} no ganho e {pior_m:.0e} graus)")
baixo, alto = (mc.design(p, "type3", 2e3, 55, 1e-5, fp=x) for x in (None, 30e3))
ma = mc.Loop(p, alto, 1e-5).margins()
ok(alto.fp1 == alto.fp2 == 30e3 and abs(ma["fc"] - 2e3) < 1e-6 and abs(ma["pm"] - 55) < 1e-6 and alto.ki > 1.8 * baixo.ki and erro("fp", lambda: mc.design(p, "type3", 2e3, 55, 1e-5, fp=1e3)),
   f"com os polos fixados em 30 kHz, o mesmo cruzamento e a mesma margem, com o ki {alto.ki / baixo.ki:.1f} vezes maior")
buck = mc.tf(50, "1 + 5e-5 s + 1e-7 s^2")                     # o resto da conta em z = -1 (1e-20) não pode virar margem
gms = [mc.Loop(buck, mc.Compensator(c.ki * g, c.fz1, c.fz2, c.fp1, c.fp2), 1e-5).margins()["gm"] for c in [mc.design(buck, "type3", 2.5e3, 50, 1e-5)] for g in np.geomspace(1, 12, 40)]
ok(all(g < 100 or g == math.inf for g in gms) and gms[0] > 1 and math.inf in gms, f"acima do ganho crítico não sobra margem de ganho, nem um número gigante (de {gms[0]:.2f} vezes a {gms[-1]})")
ok(pior_g < 1e-6, f"a margem de ganho do Bode é o ganho que leva um polo à fronteira (diferença {pior_g:.0e})")
ok(degraus == 12, "o degrau, com o compensador.py: abaixo do ganho crítico assenta, acima cresce (12 malhas)")
ok(all(erro(k, f) for k, f in (
    ("phase", lambda: mc.design(p, "pi", 2e3, 55, 1e-5)), ("fc_nyquist", lambda: mc.design(p, "pi", 6e4, 55, 1e-5)), ("kind", lambda: mc.design(p, "tipo3", 2e3, 55)),
    ("pm", lambda: mc.design(p, "pi", 100, 200)), ("fc", lambda: mc.design(p, "pi", -1, 50)), ("phase_low", lambda: mc.design(mc.tf("5"), "pi", 100, 60, 1e-4)),
    ("poles_missing", lambda: mc.Compensator(1, 10, 20)), ("comp_number", lambda: mc.Compensator(1, -10)))), "o que não dá é recusado, dizendo por quê")

# 5. o lugar das raízes e o degrau linear
comp = mc.design(p, "type3", 2e3, 55, 1e-5)
malha = mc.Loop(p, comp, 1e-5)
k, r = malha.root_locus()
abertos = np.concatenate([np.linalg.eigvals(p.sampled(1e-5, 1e-5)[0]), np.linalg.eigvals(comp.states(1e-5)[0])])
perto = lambda a, b: max(min(abs(x - y) for y in b) for x in a)
ok(perto(r[0], abertos) < 1e-6 and perto(r[list(k).index(1.0)], malha.poles()) < 1e-9 and np.max(np.abs(np.diff(r, axis=0))) < 0.08,
   f"o lugar das raízes: dos polos abertos aos fechados, {r.shape[1]} ramos contínuos em {len(k)} ganhos")
t, y, u = malha.step(1.0, time=2e-3)
x, ref = np.zeros((len(malha.a), 1)), []
for _ in t:
    ref.append(float((malha.c @ x)[0, 0]))
    x = malha.a @ x + malha.b * (1 - ref[-1])
ok(np.max(np.abs(y - ref)) < 1e-9, "sem saturar, o degrau amostra a amostra é o da malha linear")
t, y, u = malha.step(20.0, limits=(0.0, 0.95), start=(0.0, 0.0))
ok(u.max() <= 0.95 and u.min() >= 0 and abs(y[-1] - 20) < 0.02, f"com o limite do duty, a atuação para em {u.max():.2f} e a saída chega em {y[-1]:.2f}")
an = mc.Loop(p, mc.design(p, "type3", 2e3, 55))
t, y, u = an.step(1.0)
n, d = np.polymul(an.comp.num, p.num), np.polymul(an.comp.den, p.den)
polos = np.roots(np.polyadd(d, n))
exato = 1 + sum(np.polyval(n, z) / (z * np.polyval(np.polyder(np.polyadd(d, n)), z)) * np.exp(z * t) for z in polos).real
ok(np.max(np.abs(y - exato)) < 1e-6, "a malha analógica: o degrau igual à soma das frações parciais")


# 6. a planta do circuito contra o mapa exato do período (pulso centrado, sem média)
def mapa(partes, ligadas1, ligadas2, D, T, saida):
    """A resposta exata da saída, amostrada no meio do intervalo aberto, a uma perturbação do duty que vale um período."""
    pecas = mc._check_parts(partes)
    q1, q2 = mc._position(pecas, set(ligadas1)), mc._position(pecas, set(ligadas2))
    u = np.array([x[4] for x in pecas if x[0] == "V"] + [x[5] for x in pecas if x[0] == "D"])
    n = len(q1["a"])

    def anda(q, x, tempo):
        m = np.zeros((n + 1, n + 1))
        m[:-1, :-1], m[:-1, -1] = q["a"] * tempo, q["b"] @ u * tempo
        return (mc._expm(m) @ np.append(x, 1))[:-1]
    f = lambda x, d: anda(q2, anda(q1, anda(q2, x, (1 - d) * T / 2), d * T), (1 - d) * T / 2)
    base = f(np.zeros(n), D)
    J = np.array([f(e, D) - base for e in np.eye(n)]).T       # afim em x: exato
    x = np.linalg.solve(np.eye(n) - J, base)
    g = (f(x, D + 1e-6) - f(x, D - 1e-6)) / 2e-6
    c = mc._output_row(q2, saida)
    vale = lambda w: c[:n] @ np.linalg.solve(np.exp(1j * w * T) * np.eye(n) - J, g)
    return vale, float(c @ np.concatenate([x, u]))


buck = [("V", "U1", "in", "0", 48), ("S", "S1", "in", "sw", 10e-3), ("D", "D1", "0", "sw", 10e-3, 0.6), ("L", "L1", "sw", "out", 1e-3), ("C", "C1", "out", "0", 100e-6), ("R", "R1", "out", "0", 10)]
boost = [("V", "U1", "in", 0, 24), ("L", "L1", "in", "sw", 1e-3), ("S", "S1", "sw", 0, 10e-3), ("D", "D1", "sw", "out", 10e-3, 0.6), ("C", "C1", "out", 0, 100e-6), ("R", "R1", "out", 0, 50)]
inverte = [("V", "U1", "in", 0, 24), ("S", "S1", "in", "sw", 10e-3), ("L", "L1", "sw", 0, 1e-3), ("D", "D1", "out", "sw", 10e-3, 0.6), ("C", "C1", "out", 0, 100e-6), ("R", "R1", "out", 0, 20)]
sepic = [("V", "U1", "in", 0, 24), ("L", "L1", "in", "a", 1e-3), ("S", "S1", "a", 0, 10e-3), ("C", "C1", "a", "b", 47e-6), ("L", "L2", "b", 0, 1e-3), ("D", "D1", "b", "out", 10e-3, 0.6),
         ("C", "C2", "out", 0, 220e-6), ("R", "R1", "out", 0, 20)]
sinc = [("V", "U1", "ve", 0, 48), ("R", "Re", "ve", "x", 0.05), ("L", "Le", "x", "in", 10e-6), ("C", "Ce", "in", 0, 100e-6), ("S", "S1", "in", "sw", 10e-3), ("S", "S2", "sw", 0, 10e-3), ("D", "DS2", 0, "sw", 10e-3, 0.8),
        ("L", "L1", "sw", "m", 100e-6), ("R", "RL", "m", "out", 0.02), ("C", "C1", "out", 0, 100e-6), ("R", "R1", "out", 0, 5)]
fs = 100e3
for nome, partes, um, dois, sinc_, D, saida, ideal in (
        ("buck", buck, ["S1"], ["D1"], (), 0.5, "out", 24.0), ("boost", boost, ["S1"], ["D1"], (), 0.5, "out", 48.0), ("buck-boost", inverte, ["S1"], ["D1"], (), 0.4, "out", -16.0),
        ("SEPIC", sepic, ["S1"], ["D1"], (), 0.5, "out", 24.0), ("buck síncrono com filtro de entrada", sinc, ["S1"], ["S2"], ("S2",), 0.5, "out", 24.0),
        ("corrente do boost", boost, ["S1"], ["D1"], (), 0.5, "i(L1)", 1.92)):
    pl = mc.circuit(partes, "S1", saida, duty=D, complementary=sinc_, fs=fs)
    vale, vo = mapa(partes, um, dois, D, 1 / fs, saida)
    f = np.array([50.0, 200.0, 1e3, 3e3])
    exata = np.array([vale(2 * np.pi * x) for x in f])
    # a planta média, com a mesma espera do mapa: o duty vale do começo do período, e a amostra é um período depois
    med = pl(f) * np.exp(-1j * np.pi * f / fs)
    e = np.abs(med / exata - 1)
    ok(np.max(e[:3]) < 0.012 and e[3] < 0.05 and abs(pl.point["output"] / vo - 1) < 0.004 and abs(pl.point["output"] / ideal - 1) < 0.06,
       f"{nome}: saída {pl.point['output']:.2f} (exata {vo:.2f}); até 1 kHz a planta média difere {100 * np.max(e[:3]):.2f} % do período chaveado, em 3 kHz {100 * e[3]:.1f} %")
ok(mc.circuit(buck, "S1", "out", duty=0.5).point["on"] == [[], ["D1"]] and mc.circuit(sinc, ["S1"], "out", duty=0.5, complementary=["S2"]).point["on"] == [[], []],
   "os diodos que conduzem, achados sozinhos (e nenhum no síncrono)")
pb = mc.circuit(boost, "S1", "out", target=48, fs=fs)
ok(abs(pb.point["output"] - 48) < 1e-6 and any(z.real > 0 for z in pb.zeros), f"o duty que dá 48 V no boost: {pb.point['duty']:.4f}, com o zero no semiplano direito em {max(z.real for z in pb.zeros) / 2 / np.pi / 1e3:.2f} kHz")
rl, d_ = 50.0, pb.point["duty"]
ok(abs(max(z.real for z in pb.zeros) / ((1 - d_) ** 2 * rl / 1e-3) - 1) < 0.03, "o zero do boost onde a teoria põe: (1 − D)²·R/L")
leve = [x if x[1] != "R1" else ("R", "R1", "out", "0", 2000) for x in buck]
par = buck + [("C", "C9", "out", "0", 100e-6)]
ok(abs(mc.circuit(par, "S1", "out", duty=0.5).point["output"] - pl.point["output"]) < 60 and np.allclose(mc.circuit(par, "S1", "out", duty=0.5)([300.0]),
   mc.circuit([x if x[1] != "C1" else ("C", "C1", "out", "0", 200e-6) for x in buck], "S1", "out", duty=0.5)([300.0]), rtol=1e-3), "dois capacitores em paralelo: como um só, com a soma")
ok(all(erro(k, f) for k, f in (
    ("discontinuous", lambda: mc.circuit(leve, "S1", "out", duty=0.5, fs=fs)), ("target", lambda: mc.circuit(buck, "S1", "out", target=60)), ("part", lambda: mc.circuit([("X", "a")], "S1", "out", duty=0.5)),
    ("part_name", lambda: mc.circuit(buck, "S9", "out", duty=0.5)), ("part_value", lambda: mc.circuit([("R", "R1", "a", 0, -1)], [], "a", duty=0.5)), ("output", lambda: mc.circuit(buck, "S1", "nada", duty=0.5)),
    ("part_name", lambda: mc.circuit(buck, "S1", "i(X)", duty=0.5)), ("duty", lambda: mc.circuit(buck, "S1", "out", duty=1.5)), ("duty_or_target", lambda: mc.circuit(buck, "S1", "out")))),
   "a condução descontínua, a saída impossível e os enganos na lista são recusados")
# uma carga em estrela sem neutro: não há solução, e a resposta é a mesma em qualquer processador (em alguns, o arredondamento da conta a
# deixava passar, e a tela dava outra mensagem). Aqui, a mesma conta com as equações em outra ordem faz as vezes do outro processador
conta, sorte, vistas = np.linalg.solve, np.random.default_rng(5), set()


def em_outra_ordem(a, b):
    i, j, v = sorte.permutation(len(a)), sorte.permutation(len(a)), np.empty_like(b)
    v[j] = conta(a[np.ix_(i, j)], b[i])
    return v


np.linalg.solve = em_outra_ordem
try:
    for carga in [3.3, 10, 47] * 40:
        estrela = [("V", "Vcc", "p", "0", 400)] + [x for f in "abc" for x in (("S", f"S{f}1", "p", f, 1e-2), ("S", f"S{f}2", f, "0", 1e-2), ("L", f"L{f}", f, f"m{f}", 5e-3), ("R", f"R{f}", f"m{f}", "n", carga))]
        try: mc.circuit(estrela, "Sa1", "i(La)", duty=0.5, complementary=("Sa2",)); vistas.add("passou")
        except mc.ControlError as e: vistas.add(e.key)
finally:
    np.linalg.solve = conta
ok(vistas == {"singular"}, f"uma carga em estrela sem neutro é sempre recusada pelo mesmo motivo, com qualquer arredondamento ({sorted(vistas)})")

# 7. o PID, a sugestão, a figura e as mensagens
pid = {"kp": 0.05, "ki": 20.0, "kd": 1e-5, "ff": 2e4}
c = mc.from_pid(**pid)
s = 2j * np.pi * 700
ok(abs(c(700.0)[0] / (pid["kp"] + pid["ki"] / s + pid["kd"] * s / (1 + s / (2 * np.pi * 2e4))) - 1) < 1e-12 and all(abs(c.pid()[k] / v - 1) < 1e-9 for k, v in pid.items()),
   "o PID com filtro ↔ ki, zeros e polo, ida e volta")
ok(erro("pid_complex", lambda: mc.from_pid(0.001, 20, 1e-5, 2e4)) and abs(mc.from_pid(0.1, 50).kp - 0.1) < 1e-15, "zeros complexos recusados; o PI")
planta = mc.circuit(buck, "S1", "out", target=24, fs=fs)
s_ = mc.suggest(planta, 1 / fs)
bons = [(m["stable"], m["pm"] > 59, m["gm"] >= 2, m["ms"] <= 2, m["fc"] <= 1.001e4) for _, _, m in s_]
ok(s_[0][0] == "type3" and s_[0][1].ki == max(c.ki for _, c, _ in s_) and all(all(x) for x in bons), f"a sugestão para o buck: {s_[0][0]}, {s_[0][2]['fc'] / 1e3:.1f} kHz com {s_[0][2]['pm']:.0f} graus e {s_[0][2]['gm']:.1f} vezes de ganho; as outras também cumprem")
k_, c_, m_ = mc.suggest(mc.tf("5"))[0]                     # só um ganho, sem amostragem: qualquer integrador dá 90 graus ou mais
ok(m_["stable"] and m_["pm"] > 90, f"planta com fase de sobra: a sugestão usa a margem que dá ({m_['pm']:.0f} graus), em vez de recusar")
try: mc.suggest(mc.tf("1", "s^2"), 1e-5, kinds=("pi",)); r_ = "aceitou"
except mc.ControlError as e: r_ = e.key
ok(r_ == "no_design", f"e a planta em que falta fase continua recusada, com o motivo certo ({r_})")
sb = mc.suggest(pb, 1 / fs)[0]
ok(sb[2]["fc"] <= max(z.real for z in pb.zeros) / 2 / np.pi / 3 * 1.001, f"no boost, o cruzamento sugerido ({sb[2]['fc']:.0f} Hz) fica abaixo de um terço do zero")
# uma fonte comandada (sem chave) e uma planta de ganho negativo (o buck-boost medido contra o terra)
rl_ = mc.circuit([("V", "V1", "a", "0", 3.0), ("R", "R1", "a", "b", 2.0), ("L", "L1", "b", "0", 1e-3)], ["V1"], "i(L1)")
ok(np.allclose(rl_([200.0]), 1 / (2 + 400j * np.pi * 1e-3), rtol=1e-12) and rl_.point["input"] == 3.0 and abs(rl_.point["output"] - 1.5) < 1e-12 and "duty" not in rl_.point,
   "uma fonte comandada: a planta é 1/(R + s·L), e o ponto é o dos valores do circuito")
bb = mc.circuit([("V", "V1", "in", "0", 24.0), ("S", "S1", "in", "x", 0.01), ("L", "L1", "x", "0", 200e-6), ("D", "D1", "out", "x", 0.01), ("C", "C1", "out", "0", 220e-6), ("R", "R1", "out", "0", 10.0)],
                "S1", "out", target=-24.0)
cn = mc.design(bb, "type3", 600.0, 55, 1e-5)
mn = mc.Loop(bb, cn, 1e-5).margins()
ok(bb.gain < 0 and cn.ki < 0 and mn["stable"] and abs(mn["fc"] - 600) < 1e-6 and abs(mn["pm"] - 55) < 1e-6 and mc.suggest(bb, 1e-5)[0][1].ki < 0,
   f"o buck-boost de saída negativa: ki = {cn.ki:.3g}, com o cruzamento e a margem pedidos")
ok(len(mn["crossovers"]) == 3 and abs(mn["pm"]) == min(abs(x[1]) for x in mn["crossovers"]), "com três cruzamentos (a ressonância abaixo do pedido), a margem é a do que passa mais perto de -180 graus")
_, yn, un = mc.Loop(bb, cn, 1e-5).step(-6.0, time=0.06, limits=(0.0, 0.6))
ok(un.max() == 0.6 and abs(yn[-1] + 30) < 0.02, f"saturado em 0,6, o integral dele também para, e a saída chega em {yn[-1]:.2f} V")
with tempfile.TemporaryDirectory() as d:
    try:
        import matplotlib  # noqa: F401
        tam = [Path(mc.plot(x, str(Path(d) / f"{i}.png"), 0.2)).stat().st_size for i, x in enumerate((mc.Loop(planta, s_[0][1], 1 / fs), an))]
        ok(min(tam) > 20_000, "a figura (Bode, lugar das raízes e degrau), da malha digital e da analógica")
    except ImportError:
        print("      (sem o matplotlib: a figura não foi conferida)")
# a fase de uma planta com muito atraso passa de uma volta: 340 graus atrás não é 20 graus à frente
def atras(planta, f, T_, espera):  # noqa: E302
    varre = np.geomspace(1e-1, f, 5000)
    return float(np.degrees(np.unwrap(np.angle(mc.Loop(planta, mc.Compensator(1.0), T_, espera).plant_response(varre))))[-1])
longe = []
for _ in range(150):
    pares = [2 * np.pi * 10 ** sorte.uniform(1, 4) for _ in range(2)]
    amort = sorte.uniform(0.03, 0.9)
    den_ = np.polymul([1 / pares[0] ** 2, 2 * amort / pares[0], 1], [1 / pares[1], 1])
    num_ = [sorte.choice([-1, 1]) / (2 * np.pi * 10 ** sorte.uniform(2, 4.5)), 1]
    p_ = mc.Plant(*mc._realize(np.array(num_), den_), 0.0, np.array(num_), den_)
    f_, T_, espera = 10 ** sorte.uniform(1.5, 4.6), sorte.choice([0, 1e-5]) or None, sorte.uniform(0, 2e-5)
    longe.append(abs(atras(p_, f_, T_, espera) - p_._lag(f_, T_, espera)))
ok(max(longe) < 40, f"a fase contada a partir da frequência zero, em 150 plantas ao acaso: na volta certa (até {max(longe):.0f} graus da exata)")
p_ = mc.tf("48", "1 + 1e-4 s + 1e-7 s^2")
ok(erro("phase", lambda: mc.design(p_, "type3", 30e3, 60, 1e-5)) and erro("phase", lambda: mc.design(p_, "type3", 45e3, 60, 1e-5)), "um cruzamento alto demais diz que falta fase (e não que sobra)")

# a cascata: corrente por dentro, tensão por fora
boost = [("V", "V1", "in", "0", 24.0), ("L", "L1", "in", "x", 220e-6), ("S", "S1", "x", "0", 0.01), ("D", "D1", "x", "o", 0.01, 0.6),
         ("R", "RE", "o", "c", 0.03), ("C", "C1", "c", "0", 220e-6), ("R", "R1", "o", "0", 20.0)]
buck_ = [("V", "V1", "in", "0", 48.0), ("S", "S1", "in", "x", 0.01), ("D", "D1", "0", "x", 0.01, 0.6), ("L", "L1", "x", "o", 1e-3), ("C", "C1", "o", "0", 100e-6), ("R", "R1", "o", "0", 10.0)]
pior, prontos, degraus, limites = 0.0, [], [], []
for partes, d_ in ((boost, 0.52), (buck_, 0.5)):
    for T_, espera in ((1e-5, 1e-5), (1e-5, 0.4e-5), (None, 2e-6)):
        gi, gv = (mc.circuit(partes, "S1", s, duty=d_, fs=1e5) for s in ("i(L1)", "o"))
        dentro = mc.Loop(gi, mc.design(gi, "pi", 5e3, 55, T_, espera), T_, espera)
        gc = mc.cascade(dentro, gv)
        f_ = np.geomspace(5, 4e4, 200)
        um = [mc.Loop(g, mc.Compensator(1.0), T_, espera).plant_response(f_) for g in (gi, gv)]
        fora = mc.Loop(gc, mc.design(gc, "pi", 400, 62))
        pior = max(pior, float(np.max(np.abs(fora.plant_response(f_) / (dentro(f_) / (1 + dentro(f_)) * um[1] / um[0]) - 1))))
        m_ = fora.margins()
        prontos.append(m_["stable"] and abs(m_["fc"] - 400) < 0.1 and abs(m_["pm"] - 62) < 0.05 and abs(m_["gm"] / fora.critical_gain() - 1) < 2e-3)
        if T_:                                                   # o degrau linear: o compensador de fora e a planta fechada num só sistema
            ac, bc, cc, dc = fora.comp.states(T_)
            A_, B_, C_ = gc.a, gc.b, gc.c
            M_ = np.block([[ac, -bc @ C_], [B_ @ cc, A_ - B_ @ (dc * C_)]])
            N_ = np.vstack([bc, B_ * dc])
            x_, y_ = np.zeros((len(M_), 1)), []
            for _ in range(500):
                y_.append(float((C_ @ x_[len(ac):])[0, 0]))
                x_ = M_ @ x_ + N_ * 0.1
            q_ = fora.step_inside(0.1, 500)
            degraus.append(float(np.max(np.abs(q_["y"] - q_["y"][0] - y_))) / 0.1)
            topo = q_["reference"][0] * 0 + gi.point["output"] + 0.05
            q_ = fora.step_inside(3.0, 3000, limits=(0.0, topo), inner_limits=(0.0, 0.6))
            limites.append(q_["reference"].max() <= topo and q_["u"].max() <= 0.6 and q_["inner"][-1] < topo + 1e-3 and q_["inner"][-1] > topo - 1e-3)
ok(pior < 1e-6, f"a cascata: a planta da malha externa é Ti·Gv/Gi com a interna como ela roda (diferença até {pior:.0e}), digital e analógica")
ok(all(prontos), "a externa cruza em 400 Hz com 62 graus, e a margem de ganho do Bode é o ganho que leva um polo à fronteira")
ok(max(degraus) < 1e-9, f"o degrau das duas malhas, amostra a amostra, é o do sistema linear (diferença até {max(degraus):.0e} do degrau)")
ok(all(limites), "com o limite da corrente logo acima do ponto, a referência para nele, e a corrente fica nela")
ok(erro("cascade", lambda: mc.cascade(dentro, mc.circuit(boost, "S1", "o", duty=0.3, fs=1e5))) and erro("cascade", lambda: gc * 2.0) and erro("cascade", lambda: mc.cascade(fora, gv)) and
   erro("cascade", lambda: dentro.step_inside(1.0)), "outro ponto de operação, uma terceira malha ou um ganho no meio: recusados")
s_ = mc.suggest(gc, kinds=("pi",))[0]
ok(s_[2]["fc"] <= dentro.margins()["fc"] / 4.9 and s_[2]["pm"] >= 59.9, f"a sugestão da externa fica um quinto abaixo da interna ({s_[2]['fc']:.0f} de {dentro.margins()['fc']:.0f} Hz)")

# a mesma cascata com plantas digitadas: a segunda sai da medida interna. O motor, com a f.c.e.m. e com ou sem atrito: a inércia é um
# zero da corrente e o polo da velocidade, e conta uma vez só
R_, L_, J_, K_ = 0.5, 5e-3, 5e-3, 1.0
pior, prontos, estados = 0.0, [], []
for B_ in (0.0, 2e-3):
    gi = mc.tf(f"{B_} + {J_} s", f"{K_ ** 2 + R_ * B_} + {L_ * B_ + R_ * J_} s + {L_ * J_} s^2")
    gw, gt = mc.tf(str(K_), f"{B_} + {J_} s"), mc.tf(str(K_), f"{K_ ** 2 + R_ * B_} + {L_ * B_ + R_ * J_} s + {L_ * J_} s^2")   # w/i e w/u
    for T_ in (5e-5, None):
        dentro = mc.Loop(gi, mc.design(gi, "pi", 500, 60, T_), T_)
        gc = mc.cascade(dentro, after=gw)
        fora = mc.Loop(gc, mc.design(gc, "pi", 32, 60))
        f_ = np.geomspace(1, 5e3, 200)
        um = [mc.Loop(g, mc.Compensator(1.0), T_).plant_response(f_) for g in (gi, gt)]   # w/u amostrada direto, sem passar pela corrente
        pior = max(pior, float(np.max(np.abs(fora.plant_response(f_) / (dentro(f_) / (1 + dentro(f_)) * um[1] / um[0]) - 1))))
        m_ = fora.margins()
        prontos.append(dentro.stable and m_["stable"] and abs(m_["fc"] - 32) < 0.1 and abs(m_["pm"] - 60) < 0.05)
        estados.append(len(gc.a))
ok(pior < 1e-6 and all(prontos) and estados == [4, 3, 4, 3], f"plantas digitadas, o motor: a externa é Ti·Gw/Gi (diferença até {pior:.0e}), estável com e sem atrito, e a inércia conta uma vez")
ok(erro("cascade", lambda: mc.cascade(dentro)) and erro("cascade", lambda: mc.cascade(dentro, gw, gw)) and erro("cascade", lambda: mc.cascade(fora, after=gw)) and
   erro("after_delay", lambda: mc.cascade(dentro, after=mc.tf("1", "1 + s", 1e-3))), "sem a segunda planta, com duas, uma terceira malha ou o atraso no lugar errado: recusados")

fonte = (RAIZ / "simu/script_api/maisim_control.py").read_text(encoding="utf-8")
usadas = set(re.findall(r'ControlError\("(\w+)"', fonte))
ok(usadas == set(mc.MESSAGES), f"cada erro com a sua mensagem, e nenhuma sobrando ({len(usadas)}) {usadas ^ set(mc.MESSAGES) or ''}")
p = mc.tf("48", "1 + 1e-4 s + 1e-7 s^2")
ok(erro("delay_long", lambda: mc.design(p, "type3", 2000, 55, 1e-9, 1e-3)) and mc.design(p, "pi", 300, 80, 1e-5, 1e-3 / 4).ki > 0, "um atraso de um milhão de amostras é recusado antes de pedir memória; o de 25 passa")
raise SystemExit(1 if falhas else 0)
