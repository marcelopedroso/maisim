# compensador — MaiSim library: PI, type II, type III and PID with a filter in one block, with saturation and anti-windup.
#   C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)),  w = 2π·f  (f = 0: without that zero or pole)
#   PI: fz1 · type II: fz1 and fp1 · type III: fz1, fz2, fp1 and fp2 · PID with a filter: fz1, fz2 and fp1
# The parameters are those of the design in s: ki and the frequencies of the zeros and poles, in Hz. The digital coefficients
# come from them and from Ts here (Tustin): changing Ts asks for no new sums. The output is ki/s plus a filter:
# only the integrator saturates.
# The same operations, in the same order, as compensador.c: Compare Python × C gives bit-identical results.
# Use, in controle.py:
#   import compensador
#   in iniciar: e["comp"] = compensador.iniciar(p["ki"], p["fz1"], p["fz2"], p["fp1"], p["fp2"], p["Ts"], 0.0, 0.95)
#   in passo:   d = compensador.passo(e["comp"], p["v_ref"] - m["v_o"])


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
    b0, b1, b2, a1, a2 = r0, 0.0, 0.0, 0.0, 0.0  # no poles: the PI (b0 is the proportional gain)
    if d2 > 0.0:  # two poles (type III)
        a0 = 1.0 + d1 * k + d2 * k * k
        b0 = (r0 + r1 * k) / a0
        b1 = 2.0 * r0 / a0
        b2 = (r0 - r1 * k) / a0
        a1 = (2.0 - 2.0 * d2 * k * k) / a0
        a2 = (1.0 - d1 * k + d2 * k * k) / a0
    elif d1 > 0.0:  # one pole (type II, PID with a filter)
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
            integral = estado["integral"]  # saturated high: the integral stops growing (anti-windup)
    elif u < estado["minimo"]:
        u = estado["minimo"]
        if estado["ki_t2"] * erro < 0.0:
            integral = estado["integral"]  # saturated low: the integral stops falling
    estado["integral"] = integral
    return u
