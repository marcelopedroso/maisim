# compensador — biblioteca do MaiSim: PI, tipo II, tipo III e PID com filtro num bloco só, com saturação e anti-windup.
#   C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)),  w = 2π·f  (f = 0: sem aquele zero ou polo)
#   PI: fz1 · tipo II: fz1 e fp1 · tipo III: fz1, fz2, fp1 e fp2 · PID com filtro: fz1, fz2 e fp1
# Os parâmetros são os do projeto em s: o ki e as frequências dos zeros e polos, em Hz. Os coeficientes digitais saem deles
# e do Ts aqui (Tustin): quem muda o Ts não refaz conta. A saída é ki/s mais um filtro: só o integrador satura.
# As mesmas contas, na mesma ordem, do compensador.c: o Comparar Python × C dá igual bit a bit.
# Uso, no controle.py:
#   import compensador
#   no iniciar: e["comp"] = compensador.iniciar(p["ki"], p["fz1"], p["fz2"], p["fp1"], p["fp2"], p["Ts"], 0.0, 0.95)
#   no passo:   d = compensador.passo(e["comp"], p["v_ref"] - m["v_o"])


def _tau(f):
    return 1.0 / (6.283185307179586 * f) if f > 0.0 else 0.0


def iniciar(ki, fz1, fz2, fp1, fp2, ts, minimo, maximo, inicial=0.0):
    n1 = _tau(fz1) + _tau(fz2)
    n2 = _tau(fz1) * _tau(fz2)
    d1 = _tau(fp1) + _tau(fp2)
    d2 = _tau(fp1) * _tau(fp2)
    r0 = ki * (n1 - d1)  # C(s) − ki/s = (r0 + r1·s)/(1 + d1·s + d2·s²)
    r1 = ki * (n2 - d2)
    k = 2.0 / ts  # Tustin: s → k·(z − 1)/(z + 1)
    b0, b1, b2, a1, a2 = r0, 0.0, 0.0, 0.0, 0.0  # sem polos: o PI (b0 é o ganho proporcional)
    if d2 > 0.0:  # dois polos (tipo III)
        a0 = 1.0 + d1 * k + d2 * k * k
        b0 = (r0 + r1 * k) / a0
        b1 = 2.0 * r0 / a0
        b2 = (r0 - r1 * k) / a0
        a1 = (2.0 - 2.0 * d2 * k * k) / a0
        a2 = (1.0 - d1 * k + d2 * k * k) / a0
    elif d1 > 0.0:  # um polo (tipo II, PID com filtro)
        a0 = 1.0 + d1 * k
        b0 = (r0 + r1 * k) / a0
        b1 = (r0 - r1 * k) / a0
        a1 = (1.0 - d1 * k) / a0
    return {"ki_t2": ki * ts / 2.0, "b0": b0, "b1": b1, "b2": b2, "a1": a1, "a2": a2, "s1": 0.0, "s2": 0.0,
            "integral": inicial, "erro_1": 0.0, "minimo": minimo, "maximo": maximo}


def passo(estado, erro):
    filtro = estado["b0"] * erro + estado["s1"]
    integral = estado["integral"] + estado["ki_t2"] * (erro + estado["erro_1"])
    estado["s1"] = estado["b1"] * erro - estado["a1"] * filtro + estado["s2"]
    estado["s2"] = estado["b2"] * erro - estado["a2"] * filtro
    estado["erro_1"] = erro
    u = filtro + integral
    if u > estado["maximo"]:
        u = estado["maximo"]
        if estado["ki_t2"] * erro > 0.0:
            integral = estado["integral"]  # saturado em cima: o integral não cresce mais (anti-windup)
    elif u < estado["minimo"]:
        u = estado["minimo"]
        if estado["ki_t2"] * erro < 0.0:
            integral = estado["integral"]  # saturado embaixo: o integral não desce mais
    estado["integral"] = integral
    return u
