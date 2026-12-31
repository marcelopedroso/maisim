"""Monta os modelos de exemplo do MaiSim (pedido de Marcelo, 22/10: "nós mesmos criamos uns modelos de exemplo, com scopes e
tags: retificador trifásico, buck, boost, buck-boost e um inversor full-bridge monofásico"), em malha aberta, com o PWM no
Gecko (portadora SIGNAL + comparador GE, a razão cíclica num CONST — sem código), os medidores nomeados para o scope.
Todos desenhados com fios, como numa placa (18/12): potência e controle ligados por fio (fio, fio_c, fio_t), cada nó com o
seu nome; rótulo sozinho só no terra, na alimentação e em nós que atravessam um CI de um lado ao outro. Os componentes vão
antes dos fios que chegam neles: o Gecko põe o rótulo de um fio que já estava lá nos dois bornes de quem cai em cima.

Na instância de teste (7201): monta cada um, roda uma vez (o .ipes guarda Δt e o tempo final) e salva em circuitos/; com
--exemplos, copia para exemplos/ do repositório. A conferência dos números fica em exemplos_api.py.
    python3 exemplos_monta.py [buck boost buck_boost retificador inversor] [--exemplos]"""
import json, math, re, shutil, sys, time, urllib.request
from pathlib import Path
from _servidor import PASTA_SALVOS, SIMU_URL  # noqa: E402

B = SIMU_URL + "/maisim/simu/"
CIRC = PASTA_SALVOS
EXEMPLOS = Path(__file__).resolve().parents[2] / "exemplos"


def api(rota, corpo=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None, headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": json.loads(e.read() or b"{}")}


def ok(r, o):
    if "ERRO" in r:
        sys.exit(f"ERRO {o}: {r['ERRO']}")
    return r


def cmd(op, *args):
    return ok(api("editor/cmd", {"op": op, "args": list(args)}), (op, args))


def els():
    return {e["nome"]: e for e in api("editor/estado")["folhas"]["0"]["elementos"]}


# orientação dos de dois terminais (o terminal 0 é o + da fonte, o anodo do diodo, o coletor da chave, o início do L):
# 503 = 0 em cima, 1 embaixo; 501 = 0 embaixo, 1 em cima; 502 = 0 à esquerda, 1 à direita; 504 = 0 à direita, 1 à esquerda
def poe(nome, x, y, tipo, d=None, **par):
    cmd("CREATE", nome, x, y, tipo)
    if d is not None:
        for _ in range(4):
            if els()[nome]["dir"] == d:
                break
            cmd("ROTATE", nome)
        assert els()[nome]["dir"] == d, (nome, els()[nome]["dir"])
    for k, v in par.items():
        cmd("SETP", nome, k, v)


def fio(rotulo, *pts):
    ok(api("editor/fio", {"acao": "novo", "cantos": [list(p) for p in pts], "dom": "LK", "rotulo": rotulo}), (rotulo, pts))


def trilho(rotulo, y, terminais):
    """Um barramento horizontal na altura y que passa por baixo (ou por cima) dos terminais [(x, y_terminal), ...]: um
    pedaço de fio entre cada dois vizinhos e uma descida a cada terminal, todos se encontrando nas pontas (um terminal no
    meio de um fio não se liga)."""
    xs = sorted({x for x, _ in terminais})
    for a, b in zip(xs, xs[1:]):
        fio(rotulo if a == xs[0] else "", (a, y), (b, y))
    for x, yt in terminais:
        if yt != y:
            fio("", (x, y), (x, yt))


def sinal(nome, x, y, tipo, saida=None, entradas=(), **par):
    """Um bloco de controle ligado por rótulos (a saída e as entradas)."""
    cmd("CREATE", nome, x, y, tipo)
    for k, v in par.items():
        cmd("SETP", nome, k, v)
    for i, r in enumerate(entradas):
        cmd("INNODE", nome, i, r)
    if saida:
        cmd("OUTNODE", nome, 0, saida)


def gate(nome, x, y, entrada, chave):
    sinal(nome, x, y, "GATE", entradas=(entrada,) if entrada else ())
    ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave}), (nome, chave))


def mede(nome, x, y, rotulo, **o):
    tipo = "VOLT" if "no1" in o else "AMP"
    sinal(nome, x, y, tipo, saida=rotulo)
    ok(api("editor/mede", dict(nome=nome, tipo="V" if tipo == "VOLT" else "I", **o)), nome)


def pwm(x, y, d, fsw, saida="g"):
    """PWM no Gecko: a razão cíclica d (CONST "d") contra a portadora triangular de 0 a 1 (SIGNAL "portadora"): g = d ≥ portadora."""
    sinal("CONST.1", x, y, "CONST", saida="d", const=d)
    # (a portadora uma linha abaixo da entrada b do GE: a etiqueta do scope da saída, em cima dela, não cobre o conector "portadora")
    sinal("SIGNAL.1", x, y + 5, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=fsw)
    sinal("GE.1", x + 8, y + 2, "GE", saida=saida)
    fio_c((x + 2, y), (x + 4, y), (x + 4, y + 2), (x + 6, y + 2)); fio_c((x + 2, y + 5), (x + 5, y + 5), (x + 5, y + 3), (x + 6, y + 3))


def tira_globais_sem_uso():
    """A folha nova do Gecko já vem com as variáveis $ do circuito de antes (as do MMC): fica só o que algum componente usa."""
    r = api("editor/estado")
    usadas = {v for f in r["folhas"].values() for e in f["elementos"] for k, v in e["par"].items() if k.endswith("_var") and v}
    sobra = sorted(set(r.get("globais", {})) - usadas)
    if sobra:
        ok(api("editor/variavel", {"acao": "apaga", "nomes": sobra}), ("apaga", sobra))


# ---------------------------------------------------------------- os circuitos
def buck_planta():
    """A potência do buck (o exemplo_buck e o buck com PI em blocos): 48 V, 20 kHz, L 1 mH, C 100 µF, R 10 Ω; a chave S.1."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0)
    poe("S.1", 8, 6, "S", 502); poe("D.1", 12, 10, "D", 501); poe("L.1", 16, 6, "L", 502, L=1e-3)
    poe("C.1", 20, 10, "C", 503, C=100e-6); poe("R.1", 24, 10, "R", 503, R=10.0)
    fio("vin", (4, 8), (4, 6), (6, 6)); fio("sw", (10, 6), (14, 6)); fio("", (12, 8), (12, 6))
    fio("o", (18, 6), (24, 6), (24, 8)); fio("", (20, 8), (20, 6))
    fio("gnd", (4, 12), (4, 14), (24, 14), (24, 12)); fio("", (12, 12), (12, 14)); fio("", (20, 12), (20, 14))


def buck():
    """Buck: 48 V, d = 0,5 (V_o ≈ 24 V), 20 kHz, L 1 mH, C 100 µF, R 10 Ω."""
    buck_planta()
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, None, "S.1"); fio_c((13, 22), (18, 22))
    mede("VOLT.1", 30, 6, "v_o", no1="o", no2="gnd"); mede("AMP.1", 30, 10, "i_L", componente="L.1"); mede("VOLT.2", 30, 14, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.5e-6, tfim=0.02, amostras=8000)


def buck_degrau():
    """O buck com um degrau de carga (o vídeo do site, Marcelo 23/10): aos 10 ms, uma 2ª carga de 10 Ω entra pela chave S.2
    (R de 10 para 5 Ω: i_L de 2,4 para 4,8 A; a v_o afunda, oscila e volta). O degrau é a onda quadrada do Gecko (404) de
    período longo (25 Hz), deslocada 90° para subir aos 10 ms."""
    buck()
    for m in ("VOLT.1", "AMP.1", "VOLT.2"):
        cmd("MOVE", m, 36, {"VOLT.1": 6, "AMP.1": 10, "VOLT.2": 14}[m])
    poe("S.2", 28, 8, "S", 503); poe("R.2", 28, 12, "R", 503, R=10.0)
    fio("o", (24, 6), (28, 6)); fio("gnd", (24, 14), (28, 14))
    sinal("SIGNAL.2", 4, 30, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=25.0, d=0.5, phase=90.0)
    gate("GATE.2", 20, 30, None, "S.2"); fio_c((6, 30), (18, 30))
    return dict(dt=0.5e-6, tfim=0.02, amostras=8000)


def buck_pi_blocos():
    """O buck com a malha de tensão toda em blocos (v0.3.1, Marcelo 25/10: "controlar tudo no circuito, sem Python"): a
    potência do exemplo_buck, a referência v_ref de 24 V que sobe para 30 V aos 20 ms (TIME ≥ 20 ms → GAIN 6 → ADD com o
    CONST de 24 V) e, aos 40 ms, a 2ª carga de 10 Ω pela chave S.2 (R de 10 para 5 Ω; TIME ≥ 40 ms → GATE.2).
    A malha: erro = v_ref − v_o (SUB) → PI (r0 = Kp, a1 = Ki: y = Kp·x + Ki·∫x) → LIMIT de 0 a 0,95 → a razão cíclica d
    contra a portadora triangular de 0 a 1 a 20 kHz (GE) → GATE.1 → S.1.
    O ajuste pela planta LC (d → v_o: Vin/(LC·s² + (L/R)·s + 1), ω0 = 1/√(LC) = 3162 rad/s, Q = R·√(C/L) = 3,2 a 10 Ω):
    um PI de integral dominante, o cruzamento ωc ≈ Ki·Vin = 480 rad/s abaixo de ω0/Q ≈ 1000 rad/s (o pico da ressonância
    fica abaixo de 0 dB) com Ki = 10 1/(V·s); Kp = 0,005 1/V (Kp·Vin·Q = 0,76 < 1) põe o zero do PI em Ki/Kp = 2000 rad/s,
    o que dá fase perto da ressonância: margem de fase ≈ 100°, de ganho ≈ 12 dB. O PI do Gecko não tem anti-windup, e
    aqui nem precisa: com esse ganho a d não chega ao limite (no máximo ≈ 0,7)."""
    buck_planta()
    poe("S.2", 28, 8, "S", 503); poe("R.2", 28, 12, "R", 503, R=10.0)
    fio("o", (24, 6), (28, 6)); fio("gnd", (24, 14), (28, 14))
    # a referência e o degrau de carga (o tempo da simulação contra os instantes), tudo por fio
    sinal("TIME.1", 4, 20, "TIME", saida="tempo")
    sinal("CONST.1", 4, 24, "CONST", saida="t_ref", const=0.02)
    sinal("GE.1", 12, 22, "GE", saida="degrau_ref")
    sinal("GAIN.1", 18, 22, "GAIN", saida="dv_ref", r0=6.0)
    sinal("CONST.2", 18, 18, "CONST", saida="v_ref0", const=24.0)
    sinal("ADD.1", 26, 22, "ADD", saida="v_ref")
    sinal("CONST.3", 4, 32, "CONST", saida="t_carga", const=0.04)
    sinal("GE.2", 12, 30, "GE", saida="carga")
    gate("GATE.2", 18, 30, None, "S.2")
    fio_c((6, 20), (8, 20), (8, 22), (10, 22)); fio_c((7, 20), (7, 30), (10, 30)); fio_c((6, 24), (9, 24), (9, 23), (10, 23))
    fio_c((6, 32), (9, 32), (9, 31), (10, 31)); fio_c((13, 30), (16, 30))
    fio_c((13, 22), (16, 22)); fio_c((19, 22), (22, 22), (22, 23), (24, 23)); fio_c((20, 18), (23, 18), (23, 22), (24, 22))
    # a malha de tensão e o PWM: erro = v_ref − v_o → PI → LIMIT → d contra a portadora → GATE.1
    mede("VOLT.1", 24, 27, "v_o", no1="o", no2="gnd")
    sinal("SUB.1", 32, 22, "SUB", saida="erro")
    sinal("PI.1", 38, 22, "PI", saida="u", r0=0.005, a1=10.0)
    sinal("LIMIT.1", 44, 22, "LIMIT", saida="d", min=0.0, max=0.95)
    sinal("SIGNAL.1", 44, 26, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=20e3)
    sinal("GE.3", 50, 22, "GE", saida="g")
    gate("GATE.1", 56, 22, None, "S.1")
    fio_c((27, 22), (30, 22)); fio_c((26, 27), (28, 27), (28, 23), (30, 23)); fio_c((33, 22), (36, 22)); fio_c((39, 22), (42, 22))
    fio_c((45, 22), (48, 22)); fio_c((46, 26), (47, 26), (47, 23), (48, 23)); fio_c((51, 22), (54, 22))
    mede("AMP.1", 34, 6, "i_L", componente="L.1"); mede("VOLT.2", 34, 10, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.5e-6, tfim=0.06, amostras=12000)


def buck_compensador():
    """O buck com um compensador tipo III no controle.c, a 100 kHz (o projeto: scripts_exemplo/control/buck_compensator_design.py).
    A potência é a do buck_planta, partindo do regime (24 V no capacitor e 2,4 A no indutor); em 2 ms a referência sobe 0,2 V
    (acionamento) e em 4 ms a carga dobra (o R.2 pela chave S.2: a onda quadrada de 62,5 Hz adiantada de 90°)."""
    buck_planta()
    cmd("SETP", "C.1", "uC(0)", 24.0); cmd("SETP", "L.1", "iL(0)", 2.4)
    poe("S.2", 28, 8, "S", 503); poe("R.2", 28, 12, "R", 503, R=10.0)
    fio("o", (24, 6), (28, 6)); fio("gnd", (24, 14), (28, 14))
    sinal("CONST.1", 8, 20, "CONST", saida="g", const=0.0); gate("GATE.1", 16, 20, None, "S.1"); fio_c((10, 20), (14, 20))
    sinal("SIGNAL.1", 8, 26, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=62.5, d=0.5, phase=90.0)
    gate("GATE.2", 16, 26, None, "S.2"); fio_c((10, 26), (14, 26))
    mede("VOLT.1", 34, 6, "v_o", no1="o", no2="gnd"); mede("AMP.1", 34, 10, "i_L", componente="L.1"); mede("VOLT.2", 34, 14, "v_sw", no1="sw", no2="gnd")
    return dict(dt=1e-8, tfim=0.007, amostras=14000)


def boost():
    """Boost: 24 V, d = 0,5 (V_o ≈ 48 V), 20 kHz, L 1 mH, C 47 µF, R 40 Ω."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=24.0)
    poe("L.1", 8, 6, "L", 502, L=1e-3); poe("S.1", 12, 10, "S", 503); poe("D.1", 16, 6, "D", 502)
    poe("C.1", 20, 10, "C", 503, C=47e-6); poe("R.1", 24, 10, "R", 503, R=40.0)
    fio("vin", (4, 8), (4, 6), (6, 6)); fio("sw", (10, 6), (14, 6)); fio("", (12, 8), (12, 6))
    fio("o", (18, 6), (24, 6), (24, 8)); fio("", (20, 8), (20, 6))
    fio("gnd", (4, 12), (4, 14), (24, 14), (24, 12)); fio("", (12, 12), (12, 14)); fio("", (20, 12), (20, 14))
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, None, "S.1"); fio_c((13, 22), (18, 22))
    mede("VOLT.1", 30, 6, "v_o", no1="o", no2="gnd"); mede("AMP.1", 30, 10, "i_L", componente="L.1"); mede("VOLT.2", 30, 14, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.5e-6, tfim=0.04, amostras=8000)


def buck_boost():
    """Buck-boost (inversor de polaridade): 24 V, d = 0,5 (V_o ≈ −24 V), 20 kHz, L 1 mH, C 47 µF, R 20 Ω."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=24.0)
    poe("S.1", 8, 6, "S", 502); poe("L.1", 12, 10, "L", 503, L=1e-3); poe("D.1", 16, 6, "D", 504)   # o anodo na saída (negativa)
    poe("C.1", 20, 10, "C", 503, C=47e-6); poe("R.1", 24, 10, "R", 503, R=20.0)
    fio("vin", (4, 8), (4, 6), (6, 6)); fio("sw", (10, 6), (14, 6)); fio("", (12, 8), (12, 6))
    fio("o", (18, 6), (24, 6), (24, 8)); fio("", (20, 8), (20, 6))
    fio("gnd", (4, 12), (4, 14), (24, 14), (24, 12)); fio("", (12, 12), (12, 14)); fio("", (20, 12), (20, 14))
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, None, "S.1"); fio_c((13, 22), (18, 22))
    mede("VOLT.1", 30, 6, "v_o", no1="o", no2="gnd"); mede("AMP.1", 30, 10, "i_L", componente="L.1"); mede("VOLT.2", 30, 14, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.5e-6, tfim=0.04, amostras=8000)


def retificador():
    """Retificador trifásico a diodos (ponte de 6 pulsos): 127/220 V, 60 Hz, carga RL (20 Ω, 50 mH): V_dc ≈ 1,35·220 ≈ 297 V."""
    # as fontes embaixo à esquerda (o + embaixo, cada fase numa linha), o neutro em cima; cada fase sai do meio da sua perna,
    # desce (cruzando o trilho neg) e volta pela sua linha até a fonte
    for k, (f, fase, x) in enumerate((("a", 0.0, 20), ("b", -120.0, 12), ("c", 120.0, 4))):
        poe(f"U.{k + 1}", x, 12, "U", 501, type=402, uMAX=179.6, f=60.0, phase=fase)
    fio("n", (4, 10), (4, 8), (20, 8), (20, 10)); fio("", (12, 8), (12, 10))
    for k in range(3):                                     # as pernas: diodo de cima (anodo na fase) e de baixo (catodo na fase)
        x = 28 + 6 * k
        poe(f"D.{k + 1}", x, 6, "D", 501); poe(f"D.{k + 4}", x, 12, "D", 501)
    for k, (f, x, yl) in enumerate((("a", 20, 18), ("b", 12, 20), ("c", 4, 22))):
        xp = 28 + 6 * k
        fio(f, (xp, 8), (xp, 9)); fio("", (xp, 9), (xp, 10)); fio("", (xp, 9), (xp + 2, 9), (xp + 2, yl), (x, yl), (x, 14))
    poe("R.1", 48, 6, "R", 503, R=20.0); poe("L.1", 48, 12, "L", 503, L=50e-3)
    fio("p", (28, 4), (48, 4)); fio("neg", (28, 14), (48, 14)); fio("", (48, 8), (48, 10))
    mede("VOLT.1", 54, 4, "v_dc", no1="p", no2="neg"); mede("AMP.1", 54, 8, "i_dc", componente="L.1")
    mede("AMP.2", 54, 12, "i_a", componente="U.1"); mede("VOLT.2", 54, 16, "v_an", no1="a", no2="n"); mede("VOLT.3", 54, 20, "v_ab", no1="a", no2="b")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def inversor():
    """Inversor monofásico em ponte completa, SPWM bipolar: 200 V, m = 0,8 (fundamental de v_ab ≈ 160 V de pico), 60 Hz,
    portadora de 5 kHz, carga RL (10 Ω, 10 mH). S1 e S4 juntas (g1 = ref ≥ portadora), S2 e S3 com o contrário (g2)."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=200.0)
    for nome, x, y in (("S.1", 12, 6), ("S.2", 12, 12), ("S.3", 20, 6), ("S.4", 20, 12)):
        poe(nome, x, y, "S", 503)
    fio("p", (4, 8), (4, 4), (20, 4)); fio("neg", (4, 12), (4, 14), (20, 14))
    # a carga embaixo da ponte: o a desce do meio da perna da esquerda, o b do meio da da direita
    poe("R.1", 16, 18, "R", 502, R=10.0); poe("L.1", 20, 18, "L", 502, L=10e-3)
    for x, f in ((12, "a"), (20, "b")):
        fio(f, (x, 8), (x, 9)); fio("", (x, 9), (x, 10))
    fio("", (12, 9), (14, 9), (14, 18)); fio("", (20, 9), (22, 9), (22, 18))
    # o PWM bipolar: g1 = ref ≥ portadora liga S.1 e S.4; o complementar g2, S.2 e S.3
    sinal("SIGNAL.1", 4, 24, "SIGNAL", saida="ref", type=402, amplMAX=0.8, offset=0.0, f=60.0)
    sinal("SIGNAL.2", 4, 29, "SIGNAL", saida="portadora", type=403, amplMAX=1.0, offset=0.0, f=5e3)
    sinal("GE.1", 12, 26, "GE", saida="g1"); sinal("NOT.1", 18, 30, "NOT", saida="g2")
    gate("GATE.1", 26, 24, None, "S.1"); gate("GATE.2", 26, 26, None, "S.4"); gate("GATE.3", 26, 28, None, "S.2"); gate("GATE.4", 26, 30, None, "S.3")
    fio_c((6, 24), (8, 24), (8, 26), (10, 26)); fio_c((6, 29), (9, 29), (9, 27), (10, 27))
    fio_c((13, 26), (24, 26)); fio_c((22, 26), (22, 24), (24, 24)); fio_c((15, 26), (15, 30), (16, 30))
    fio_c((19, 30), (24, 30)); fio_c((21, 30), (21, 28), (24, 28))
    mede("VOLT.1", 30, 6, "v_ab", no1="a", no2="b"); mede("AMP.1", 30, 10, "i_o", componente="L.1")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def liga_var(componente, parametro, nome, valor):
    """O parâmetro ligado a uma variável $ (criada com o valor, se ainda não existe): mudar a variável muda todos."""
    ok(api("editor/variavel", {"acao": "liga", "componente": componente, "parametro": parametro, "nome": nome, "valor": valor}), (componente, nome))


def pontes_spwm(fases, m, fsw, f=60.0, y=30):
    """SPWM: uma referência senoidal por fase (amplitude m) contra a portadora triangular de −1 a 1; g_k = ref_k ≥ portadora e
    o complementar n_k (NOT). Desenha os fios até o NOT; devolve {fase: yy}: o g sai de (15, yy) e o n de (19, yy + 2)."""
    sinal("SIGNAL.9", 4, y, "SIGNAL", saida="portadora", type=403, amplMAX=1.0, offset=0.0, f=fsw)
    out = {}
    yf = y + 5 + 4 * (len(fases) - 1)
    fio_c((6, y), (8, y), (8, yf))                         # a portadora desce por um barramento até a entrada b de cada comparador
    for k, (fase, ang) in enumerate(fases):
        yy = y + 4 + 4 * k
        sinal(f"SIGNAL.{k + 1}", 4, yy, "SIGNAL", saida=f"ref_{fase}", type=402, amplMAX=m, offset=0.0, f=f, phase=ang)
        sinal(f"GE.{k + 1}", 12, yy, "GE", saida=f"g_{fase}")
        sinal(f"NOT.{k + 1}", 18, yy + 2, "NOT", saida=f"n_{fase}")
        fio_c((6, yy), (10, yy)); fio_c((8, yy + 1), (10, yy + 1)); fio_c((13, yy), (15, yy)); fio_c((15, yy), (15, yy + 2), (16, yy + 2))
        out[fase] = yy                                     # quem chama liga o g de (15, yy) e o n de (19, yy + 2) aos GATEs
    return out


def no_meio(no, x, y0=8, y1=10, toco=1):
    """O nó do meio de uma perna (de y0 a y1, na coluna x), ligado a outro lugar pelo nome: o fio sem rótulo e um toco para
    o lado (toco: +1 direita, −1 esquerda) com o rótulo na ponta solta — a bandeirinha do conector, dos dois lados do nó
    (Marcelo, 28/10: "nível didático": a bandeirinha a da fonte e a bandeirinha a da ponte)."""
    m = (y0 + y1) // 2
    fio("", (x, y0), (x, m)); fio("", (x, m), (x, y1)); fio(no, (x, m), (x + toco, m))


def perna(x, no, sup, inf):
    """Uma perna: a chave de cima (de p ao nó) e a de baixo (do nó a neg), o nó com o rótulo (a bandeirinha)."""
    poe(sup, x, 6, "S", 503); poe(inf, x, 12, "S", 503)
    no_meio(no, x)


def inversor_trifasico():
    """Inversor trifásico de dois níveis, SPWM senoidal: 400 V, m = 0,8 (fundamental da tensão de linha ≈ 0,866·m·V_dc ≈ 277 V
    de pico), 60 Hz, portadora de 5 kHz, carga RL em estrela (10 Ω, 10 mH)."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=400.0)
    for k, f in enumerate("abc"):
        perna(12 + 8 * k, f, f"S.{k + 1}", f"S.{k + 4}")
    fio("p", (4, 8), (4, 4), (28, 4)); fio("neg", (4, 12), (4, 14), (28, 14))
    # a carga em estrela (o centro: n) embaixo à direita: cada fase desce do meio da sua perna e entra na sua linha (c em
    # cima, a embaixo: os fios não se cruzam)
    for k, f in enumerate("abc"):
        yy = 26 - 4 * k
        poe(f"R.{k + 1}", 36, yy, "R", 502, R=10.0); poe(f"L.{k + 1}", 42, yy, "L", 502, L=10e-3)
        x = 14 + 8 * k
        fio("", (x - 1, 9), (x, 9), (x, yy), (34, yy)); fio("", (38, yy), (40, yy))
    fio("n", (44, 18), (44, 26))
    yy = pontes_spwm((("a", 0.0), ("b", -120.0), ("c", 120.0)), 0.8, 5e3)
    for k, f in enumerate("abc"):
        gate(f"GATE.{k + 1}", 26, yy[f], None, f"S.{k + 1}"); gate(f"GATE.{k + 4}", 30, yy[f] + 2, None, f"S.{k + 4}")
        fio_c((15, yy[f]), (24, yy[f])); fio_c((19, yy[f] + 2), (28, yy[f] + 2))
    mede("VOLT.1", 50, 6, "v_ab", no1="a", no2="b"); mede("VOLT.2", 50, 10, "v_an", no1="a", no2="n")
    for k, f in enumerate("abc"):
        mede(f"AMP.{k + 1}", 50, 14 + 4 * k, f"i_{f}", componente=f"L.{k + 1}")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def inversor_meia_ponte():
    """Inversor monofásico em meia ponte, SPWM: 2 × 100 V (o ponto médio m), m = 0,8 (fundamental de v_am ≈ 80 V de pico),
    60 Hz, portadora de 5 kHz, carga RL (10 Ω, 10 mH) entre a perna e o ponto médio."""
    poe("U.1", 4, 6, "U", 503, type=401, uDC=100.0); poe("U.2", 4, 12, "U", 503, type=401, uDC=100.0)
    no_meio("m", 4)
    perna(12, "a", "S.1", "S.2")
    fio("p", (4, 4), (12, 4)); fio("neg", (4, 14), (12, 14))
    # a carga embaixo: o a desce do meio da perna; o m sai do ponto médio das fontes, pela esquerda e por baixo
    poe("R.1", 18, 18, "R", 502, R=10.0); poe("L.1", 22, 18, "L", 502, L=10e-3)
    fio("", (13, 9), (14, 9), (14, 18), (16, 18)); fio("", (4, 9), (2, 9), (2, 20), (24, 20), (24, 18))
    yy = pontes_spwm((("a", 0.0),), 0.8, 5e3)["a"]
    gate("GATE.1", 26, yy, None, "S.1"); gate("GATE.2", 26, yy + 4, None, "S.2")
    fio_c((15, yy), (24, yy)); fio_c((19, yy + 2), (22, yy + 2), (22, yy + 4), (24, yy + 4))
    mede("VOLT.1", 32, 6, "v_am", no1="a", no2="m"); mede("AMP.1", 32, 10, "i_o", componente="L.1")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def ponte_h_cc():
    """Ponte H CC (quatro quadrantes), PWM bipolar: 100 V, d = 0,75 (v_ab médio = (2d − 1)·V_dc = 50 V), 20 kHz, acionando
    um motor CC simples (R 1 Ω, L 10 mH e a f.c.e.m. E = 40 V): corrente média (50 − 40)/1 = 10 A."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=100.0)
    perna(12, "a", "S.1", "S.2"); perna(20, "b", "S.3", "S.4")
    fio("p", (4, 8), (4, 4), (20, 4)); fio("neg", (4, 12), (4, 14), (20, 14))
    # a carga embaixo (R, L e a f.c.e.m. de 40 V): o a desce do meio da perna da esquerda; o b sai da da direita
    poe("R.1", 16, 18, "R", 502, R=1.0); poe("L.1", 20, 18, "L", 502, L=10e-3); poe("U.2", 24, 18, "U", 502, type=401, uDC=40.0)
    fio("", (12, 9), (14, 9), (14, 18)); fio("", (20, 9), (26, 9), (26, 18))
    sinal("CONST.1", 4, 30, "CONST", saida="d", const=0.75)
    sinal("SIGNAL.1", 4, 35, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=20e3)
    sinal("GE.1", 12, 32, "GE", saida="g1"); sinal("NOT.1", 18, 34, "NOT", saida="g2")
    gate("GATE.1", 26, 30, None, "S.1"); gate("GATE.2", 26, 32, None, "S.4"); gate("GATE.3", 26, 34, None, "S.2"); gate("GATE.4", 26, 36, None, "S.3")
    fio_c((6, 30), (8, 30), (8, 32), (10, 32)); fio_c((6, 35), (9, 35), (9, 33), (10, 33))
    fio_c((13, 32), (24, 32)); fio_c((22, 32), (22, 30), (24, 30)); fio_c((15, 32), (15, 34), (16, 34))
    fio_c((19, 34), (24, 34)); fio_c((21, 34), (21, 36), (24, 36))
    mede("VOLT.1", 32, 6, "v_ab", no1="a", no2="b"); mede("AMP.1", 32, 10, "i_a", componente="L.1")
    return dict(dt=0.5e-6, tfim=0.05, amostras=10000)


def retificador_monofasico():
    """Retificador monofásico em ponte com filtro capacitivo: 127 V, 60 Hz, R da rede 1 Ω, C 1000 µF, carga 100 Ω: a tensão
    perto do pico (≈ 165 V) com a ondulação de 120 Hz e a corrente da rede em picos."""
    poe("U.1", 4, 10, "U", 503, type=402, uMAX=179.6, f=60.0, phase=0.0)
    poe("R.1", 8, 4, "R", 502, R=1.0)
    for k, (x, f) in enumerate(((16, "a"), (20, "b"))):
        poe(f"D.{k + 1}", x, 6, "D", 501); poe(f"D.{k + 3}", x, 12, "D", 501)
        fio(f, (x, 8), (x, 9)); fio("", (x, 9), (x, 10))
    # o a entra no meio da perna da esquerda pela esquerda; o b sai de baixo da fonte e sobe entre as pernas
    fio("s", (4, 8), (4, 4), (6, 4)); fio("", (10, 4), (12, 4), (12, 9), (16, 9))
    fio("", (4, 12), (4, 17), (18, 17), (18, 9), (20, 9))
    poe("C.1", 26, 6, "C", 503, C=1e-3); poe("R.2", 32, 6, "R", 503, R=100.0)
    fio("p", (16, 4), (32, 4)); fio("neg", (16, 14), (32, 14)); fio("", (26, 8), (26, 14)); fio("", (32, 8), (32, 14))
    mede("VOLT.1", 38, 4, "v_s", no1="s", no2="b"); mede("AMP.1", 38, 8, "i_s", componente="R.1")
    mede("VOLT.2", 38, 12, "v_dc", no1="p", no2="neg"); mede("AMP.2", 38, 16, "i_o", componente="R.2")
    return dict(dt=1e-6, tfim=0.1, amostras=10000)


def retificador_controlado():
    """Retificador trifásico controlado (ponte de 6 tiristores): 127/220 V, 60 Hz, carga RL (20 Ω, 50 mH), α = 30°:
    V_dc ≈ 1,35·220·cos α ≈ 257 V. Cada tiristor conduz numa janela de 120° (a referência senoidal dele ≥ 0,5) atrasada
    de α: o atraso é $t_alfa = α/(360·f) — mude-o para mudar α (30° a 60 Hz: 1,389 ms)."""
    # as fontes embaixo à esquerda (o + embaixo, cada fase numa linha), o neutro em cima; cada fase sai do meio da sua perna,
    # desce (cruzando o trilho neg) e volta pela sua linha até a fonte
    for k, (f, fase, x) in enumerate((("a", 0.0, 20), ("b", -120.0, 12), ("c", 120.0, 4))):
        poe(f"U.{k + 1}", x, 12, "U", 501, type=402, uMAX=179.6, f=60.0, phase=fase)
    fio("n", (4, 10), (4, 8), (20, 8), (20, 10)); fio("", (12, 8), (12, 10))
    for k in range(3):                                     # T1, T2, T3 em cima (a, b, c); T4, T5, T6 embaixo
        x = 28 + 6 * k
        poe(f"THYR.{k + 1}", x, 6, "THYR", 501); poe(f"THYR.{k + 4}", x, 12, "THYR", 501)
    for k, (f, x, yl) in enumerate((("a", 20, 18), ("b", 12, 20), ("c", 4, 22))):
        xp = 28 + 6 * k
        fio(f, (xp, 8), (xp, 9)); fio("", (xp, 9), (xp, 10)); fio("", (xp, 9), (xp + 2, 9), (xp + 2, yl), (x, yl), (x, 14))
    poe("R.1", 48, 6, "R", 503, R=20.0); poe("L.1", 48, 12, "L", 503, L=50e-3)
    fio("p", (28, 4), (48, 4)); fio("neg", (28, 14), (48, 14)); fio("", (48, 8), (48, 10))
    # o limiar de 0,5 desce por um barramento (x = 15) até a entrada b de cada comparador
    sinal("CONST.1", 4, 30, "CONST", saida="limiar", const=0.5)
    fio_c((6, 30), (15, 30), (15, 55))
    # a janela de cada um: a fase da referência (o de cima conduz no pico da fase; o de baixo, no vale)
    for k, (t, fase) in enumerate((("T1", 0.0), ("T2", -120.0), ("T3", 120.0), ("T4", 180.0), ("T5", 60.0), ("T6", -60.0))):
        yy = 34 + 4 * k
        sinal(f"SIGNAL.{k + 1}", 4, yy, "SIGNAL", saida=f"ref_{t}", type=402, amplMAX=1.0, offset=0.0, f=60.0, phase=fase)
        sinal(f"DELAY.{k + 1}", 12, yy, "DELAY", saida=f"atr_{t}")
        liga_var(f"DELAY.{k + 1}", "T", "$t_alfa", 30.0 / (360 * 60))
        sinal(f"GE.{k + 1}", 18, yy, "GE", saida=f"g_{t}")
        gate(f"GATE.{k + 1}", 26, yy, None, f"THYR.{k + 1}")
        fio_c((6, yy), (10, yy)); fio_c((13, yy), (16, yy)); fio_c((15, yy + 1), (16, yy + 1)); fio_c((19, yy), (24, yy))
    mede("VOLT.1", 54, 4, "v_dc", no1="p", no2="neg"); mede("AMP.1", 54, 8, "i_dc", componente="L.1")
    mede("VOLT.2", 54, 12, "v_an", no1="a", no2="n"); mede("AMP.2", 54, 16, "i_a", componente="U.1")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def fio_t(rotulo, *pts):
    """Uma conexão térmica (a rede de Rth, Cth, DT, TREF e a saída do Pv)."""
    ok(api("editor/fio", {"acao": "novo", "cantos": [list(p) for p in pts], "dom": "THERM", "rotulo": rotulo}), (rotulo, pts))


def acopla(nome, x, y, tipo, saida=None, **o):
    """Um medidor térmico (TEMP: dois rótulos térmicos; FLOW: um Pv e a perda) ou o Pv (a peça que ele aquece), pela rota
    da tela (editor/mede); a saída com o nome que a tela daria (Tj_IGBT1, Pv_IGBT1…)."""
    if tipo == "Pv":
        poe(nome, x, y, "Pv")
        ok(api("editor/mede", dict(nome=nome, tipo="P", **o)), nome)
        return
    sinal(nome, x, y, tipo, saida=saida)
    ok(api("editor/mede", dict(nome=nome, tipo="T" if tipo == "TEMP" else "F", **o)), nome)


def buck_termico():
    """Buck com perdas e térmica (C1, 25/10): 48 V → 24 V, 20 kHz, L 1 mH, C 100 µF, R 2 Ω (i_L ≈ 12 A), com um IGBT e um
    diodo no modo simples de perdas do Gecko (uF 0,6 V, rON 10 mΩ, k_on/k_off e uK 400 V, os de fábrica). Cada um tem um Pv
    (a perda vira calor no nó térmico dele); o IGBT: Rth_jc 2 K/W, Rth_ca 3 K/W até o ambiente (DT, 25 °C sobre o TREF) e
    Cth 2 mJ/K na junção: Tj em regime = 25 + P·5 K/W, constante de tempo 5 K/W · 2 mJ/K = 10 ms; o diodo: Rth 4 K/W e
    Cth 1 mJ/K na junção (τ = 4 ms; sem a Cth, a Tj do diodo seguia cada pulso de perda: picos de ~350 °C, Marcelo, 25/10).
    Os medidores: Tj_IGBT1 e Tj_D1 (TEMP), Pv_IGBT1, Pcond_IGBT1, Psw_IGBT1 e Pv_D1 (FLOW), e a corrente e a tensão de
    cada um (para a conta à mão de exemplos_api.py e termica_api.py)."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0)
    poe("IGBT.1", 8, 6, "IGBT", 502); poe("D.1", 12, 10, "D", 501); poe("L.1", 16, 6, "L", 502, L=1e-3)
    poe("C.1", 20, 10, "C", 503, C=100e-6); poe("R.1", 24, 10, "R", 503, R=2.0)
    fio("vin", (4, 8), (4, 6), (6, 6)); fio("sw", (10, 6), (14, 6)); fio("", (12, 8), (12, 6))
    fio("o", (18, 6), (24, 6), (24, 8)); fio("", (20, 8), (20, 6))
    fio("gnd", (4, 12), (4, 14), (24, 14), (24, 12)); fio("", (12, 12), (12, 14)); fio("", (20, 12), (20, 14))
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, None, "IGBT.1"); fio_c((13, 22), (18, 22))
    # a rede térmica (embaixo): Pv.1 → Tj → Rth.1 (jc) → Tc → Rth.2 (ca) → Tamb = DT.1 (25 °C) sobre a referência (TREF.1);
    # Cth.1 da junção à referência, começando no ambiente (Temp(0) = 25: sem isso a junção parte de 0 °C); Pv.2 → Tjd → Rth.3 → Tamb,
    # com a Cth.2 do Tjd à referência (o mesmo Temp(0))
    acopla("Pv.1", 4, 34, "Pv", componente="IGBT.1")
    poe("Rth.1", 10, 34, "Rth", 502, Rth=2.0); poe("Rth.2", 16, 34, "Rth", 502, Rth=3.0)
    poe("Cth.1", 8, 38, "Cth", 503, Cth=2e-3, **{"Temp(0)": 25.0}); poe("DT.1", 20, 38, "DT", 503, T_DC=25.0)
    poe("TREF.1", 14, 43, "TREF")
    fio_t("Tj", (6, 34), (8, 34)); fio_t("", (8, 34), (8, 36)); fio_t("Tc", (12, 34), (14, 34))
    fio_t("Tamb", (18, 34), (20, 34), (20, 36))
    fio_t("ref", (8, 40), (8, 42), (14, 42)); fio_t("", (14, 42), (20, 42), (20, 40))
    acopla("Pv.2", 4, 48, "Pv", componente="D.1")
    poe("Rth.3", 10, 48, "Rth", 502, Rth=4.0)
    poe("Cth.2", 8, 52, "Cth", 503, Cth=1e-3, **{"Temp(0)": 25.0})
    fio_t("Tjd", (6, 48), (8, 48)); fio_t("", (8, 48), (8, 50)); fio_t("Tamb", (12, 48), (14, 48)); fio_t("ref", (8, 54), (8, 56))
    acopla("TEMP.1", 30, 30, "TEMP", "Tj_IGBT1", no1="Tj", no2="ref")
    acopla("TEMP.2", 30, 32, "TEMP", "Tj_D1", no1="Tjd", no2="ref")
    acopla("FLOW.1", 30, 36, "FLOW", "Pv_IGBT1", componente="Pv.1", losscomp="total")
    acopla("FLOW.2", 30, 38, "FLOW", "Pcond_IGBT1", componente="Pv.1", losscomp="conduction")
    acopla("FLOW.3", 30, 40, "FLOW", "Psw_IGBT1", componente="Pv.1", losscomp="switching")
    acopla("FLOW.4", 30, 42, "FLOW", "Pv_D1", componente="Pv.2", losscomp="total")
    mede("VOLT.1", 30, 6, "v_o", no1="o", no2="gnd"); mede("AMP.1", 30, 10, "i_T", componente="IGBT.1")
    mede("VOLT.2", 30, 14, "v_T", no1="vin", no2="sw"); mede("AMP.2", 30, 18, "i_D", componente="D.1")
    mede("VOLT.3", 30, 22, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.5e-6, tfim=0.06, amostras=12000)


def maquina(nome, x, y, tipo, carga=None, d=None, **par):
    """Uma máquina (aba Motor & EMI) com os parâmetros e o torque de carga vindo do sinal de controle com o rótulo carga
    (editor/mede tipo L, como o painel do motor)."""
    poe(nome, x, y, tipo, d, **par)
    if carga:
        ok(api("editor/mede", {"nome": nome, "tipo": "L", "sinal": carga}), (nome, carga))


def grandeza(nome, x, y, maq, q, saida):
    """Um VIEWMOT ("Grandeza da máquina"): a grandeza interna q da máquina maq (a lista do Gecko: "n [rpm]", "ia [A]"…) na saída."""
    sinal(nome, x, y, "VIEWMOT", saida=saida)
    ok(api("editor/mede", {"nome": nome, "tipo": "M", "componente": maq, "grandeza": q}), (nome, maq, q))


def motor_cc():
    """Motor CC de excitação independente com controle de velocidade em Python (v0.3.1): meia ponte (S.1/S.2
    complementares; o PWM de 20 kHz está no código: o ePWM da biblioteca pwm escreve os CONST g e gn de cada chave) no
    barramento de 240 V, armadura Ra 0,5 Ω, La 5 mH; campo próprio de 100 V (Re 100 Ω, Le 0,5 H, Ne 100, I_Le(0) = 1 A:
    ie = 1 A e k = c·Le·ie/Ne = 1 V·s/rad com c = 200); J 0,005 kg·m², fr 0,001 N·m·s. O torque de carga é o sinal Tm
    (um CONST que o acionamento muda de 0 para 8 N·m em 0,15 s); as medidas, n_MDC1, ia_MDC1 e Tel_MDC1 (blocos
    "Grandeza da máquina")."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=240.0)
    perna(12, "a", "S.1", "S.2")
    fio("p", (4, 8), (4, 4), (12, 4)); fio("gnd", (4, 12), (4, 14), (30, 14))
    maquina("M-DC.1", 24, 10, "M-DC", carga="Tm", d=503, Ra=0.5, La=5e-3, Le=0.5, Re=100.0, Ne=100.0, I_Le=1.0, c=200.0,
            J=5e-3, fr=1e-3)
    fio("", (13, 9), (17, 9), (17, 10), (22, 10)); fio("", (26, 10), (30, 10), (30, 14))   # a armadura: + no nó a, − no gnd
    # o campo: a fonte própria (vf) ao lado da máquina, com o − no terra (o símbolo)
    poe("U.2", 19, 4, "U", 503, type=401, uDC=100.0)
    fio("vf", (19, 2), (21, 2), (21, 8), (22, 8)); fio("gnd", (19, 6), (20, 6), (20, 9), (22, 9))
    # o PWM está no código (a biblioteca pwm, o ePWM): ele escreve os CONST g e gn de cada chave
    sinal("CONST.1", 4, 30, "CONST", saida="g", const=0.0)
    gate("GATE.1", 26, 30, None, "S.1"); gate("GATE.2", 26, 34, None, "S.2")
    sinal("CONST.2", 34, 30, "CONST", saida="Tm", const=0.0)
    grandeza("VIEWMOT.1", 34, 34, "M-DC.1", "n [rpm]", "n_MDC1"); grandeza("VIEWMOT.2", 34, 36, "M-DC.1", "ia [A]", "ia_MDC1")
    grandeza("VIEWMOT.3", 34, 38, "M-DC.1", "Tel [Nm]", "Tel_MDC1")
    mede("VOLT.1", 40, 6, "v_a", no1="a", no2="gnd")
    sinal("CONST.3", 4, 34, "CONST", saida="gn", const=0.0)
    fio_c((6, 30), (24, 30)); fio_c((6, 34), (24, 34))
    return dict(dt=1e-6, tfim=0.45, amostras=9000)


def motor_cc_blocos():
    """O motor CC do exemplo_motor_cc (a mesma potência e a mesma máquina) com o controle em cascata todo em blocos, sem
    Python (v0.3.1). Os degraus, pelo tempo da simulação (TIME ≥ instante → GAIN): o torque de carga Tm de 0 para 8 N·m em
    0,15 s e a referência n_ref de 1000 para 1500 rpm em 0,3 s (o CONST de 1000 + GAIN 500).
    - velocidade (os ganhos do exemplo em Python: Kp_w = 1 A·s/rad, Ki_w = 50 A/rad, cruzamento em 200 rad/s): o erro
      n_ref − n_MDC1 (rpm) → GAIN π/30 (rad/s) → o P (GAIN Kp_w) + o I (INT de a1 = Ki_w) → LIMIT ±15 A = i_ref. O bloco PI
      do Gecko não tem anti-windup, e esta malha satura em cada degrau (só com ele, o modelo médio dá ≈ 560 rpm de
      sobressinal na partida): o INT só integra com |erro| < 10 rad/s (ABS, GT e MUL; longe da referência, só o P), como o
      "só integra sem saturar" do Python. Os 10 rad/s: Kp_w·10 = 10 A, acima dos 8,2 A da carga (o P sozinho põe o erro
      abaixo do limiar: o I nunca trava fora dele).
    - corrente (os ganhos do Python: cruzamento em 500 Hz, Kp_i = La·ωc = 15,708 V/A e Ki_i = Ra·ωc = 1570,8 V/(A·s)):
      i_ref − ia_MDC1 → PI (r0 = Kp_i, a1 = Ki_i) + a f.c.e.m. k·ω à frente (GAIN k·π/30 sobre o n) = a tensão de armadura
      → GAIN 1/Vdc → LIMIT de 0 a 0,98 = d → a portadora de 20 kHz (GE, NOT) → GATE.1/GATE.2 → S.1/S.2. Desenhado com fios: os degraus à esquerda, a malha de velocidade numa linha e a de corrente embaixo dela (o i_ref volta por baixo).
    As medidas: n_MDC1, ia_MDC1 e Tel_MDC1 (VIEWMOT). Em regime: Tel = Tm + fr·ω."""
    # a potência: o mesmo desenho do exemplo_motor_cc
    poe("U.1", 4, 10, "U", 503, type=401, uDC=240.0)
    perna(12, "a", "S.1", "S.2")
    fio("p", (4, 8), (4, 4), (12, 4)); fio("gnd", (4, 12), (4, 14), (30, 14))
    maquina("M-DC.1", 24, 10, "M-DC", carga="Tm", d=503, Ra=0.5, La=5e-3, Le=0.5, Re=100.0, Ne=100.0, I_Le=1.0, c=200.0,
            J=5e-3, fr=1e-3)
    fio("", (13, 9), (17, 9), (17, 10), (22, 10)); fio("", (26, 10), (30, 10), (30, 14))
    poe("U.2", 19, 4, "U", 503, type=401, uDC=100.0)
    fio("vf", (19, 2), (21, 2), (21, 8), (22, 8)); fio("gnd", (19, 6), (20, 6), (20, 9), (22, 9))
    mede("VOLT.1", 40, 6, "v_a", no1="a", no2="gnd")
    # as grandezas da máquina, à esquerda das malhas que as usam
    grandeza("VIEWMOT.1", 22, 46, "M-DC.1", "n [rpm]", "n_MDC1"); grandeza("VIEWMOT.2", 22, 55, "M-DC.1", "ia [A]", "ia_MDC1")
    grandeza("VIEWMOT.3", 22, 64, "M-DC.1", "Tel [Nm]", "Tel_MDC1")
    # os degraus de carga e de referência: o tempo desce por um barramento até os dois comparadores
    sinal("TIME.1", 4, 30, "TIME", saida="tempo")
    sinal("CONST.1", 4, 33, "CONST", saida="t_carga", const=0.15)
    sinal("GE.1", 12, 30, "GE", saida="degrau_carga")
    sinal("GAIN.1", 18, 30, "GAIN", saida="Tm", r0=8.0)
    sinal("CONST.2", 4, 41, "CONST", saida="t_ref", const=0.3)
    sinal("GE.2", 12, 38, "GE", saida="degrau_ref")
    sinal("GAIN.2", 18, 38, "GAIN", saida="dn_ref", r0=500.0)
    sinal("CONST.3", 20, 34, "CONST", saida="n_ref0", const=1000.0)
    sinal("ADD.1", 26, 40, "ADD", saida="n_ref")
    # a malha de velocidade: P + I com a integração só perto da referência → i_ref
    sinal("SUB.1", 32, 40, "SUB", saida="erro_n")
    sinal("GAIN.3", 38, 40, "GAIN", saida="erro_w", r0=math.pi / 30)
    sinal("GAIN.4", 46, 36, "GAIN", saida="P_w", r0=1.0)
    sinal("ABS.1", 46, 50, "ABS", saida="erro_abs")
    sinal("CONST.4", 46, 46, "CONST", saida="erro_max", const=10.0)
    sinal("GT.1", 52, 46, "GT", saida="integra")
    sinal("MUL.1", 58, 40, "MUL", saida="erro_int")
    sinal("INT.1", 64, 40, "INT", saida="I_w", a1=50.0, y0=0.0, min=-15.0, max=15.0)
    sinal("ADD.2", 72, 41, "ADD", saida="i_ref_u")
    sinal("LIMIT.1", 78, 41, "LIMIT", saida="i_ref", min=-15.0, max=15.0)
    # a malha de corrente: PI + a f.c.e.m. à frente → d
    sinal("SUB.2", 32, 54, "SUB", saida="erro_i")
    sinal("PI.1", 38, 54, "PI", saida="v_pi", r0=15.708, a1=1570.8)
    sinal("GAIN.5", 36, 60, "GAIN", saida="fcem", r0=1.0 * math.pi / 30)
    sinal("ADD.3", 46, 54, "ADD", saida="v_a_ref")
    sinal("GAIN.6", 52, 54, "GAIN", saida="d_u", r0=1 / 240.0)
    sinal("LIMIT.2", 58, 54, "LIMIT", saida="d", min=0.0, max=0.98)
    sinal("SIGNAL.1", 58, 58, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=20e3)
    sinal("GE.3", 66, 54, "GE", saida="g"); sinal("NOT.1", 72, 56, "NOT", saida="gn")
    gate("GATE.1", 78, 54, None, "S.1"); gate("GATE.2", 78, 58, None, "S.2")
    # os fios (depois dos blocos): degraus
    fio_c((6, 30), (10, 30)); fio_c((6, 33), (9, 33), (9, 31), (10, 31)); fio_c((13, 30), (16, 30))
    fio_c((8, 30), (8, 38), (10, 38)); fio_c((6, 41), (9, 41), (9, 39), (10, 39)); fio_c((13, 38), (16, 38))
    fio_c((22, 34), (23, 34), (23, 40), (24, 40)); fio_c((19, 38), (21, 38), (21, 41), (24, 41)); fio_c((27, 40), (30, 40))
    # velocidade: o n entra no SUB.1 e desce até o GAIN.5 (o único cruzamento: com o ia, sem ligação)
    fio_c((24, 46), (28, 46), (28, 41), (30, 41)); fio_c((26, 46), (26, 60), (34, 60))
    fio_c((33, 40), (36, 40)); fio_c((39, 40), (56, 40))
    fio_c((41, 40), (41, 36), (44, 36)); fio_c((41, 40), (41, 50), (44, 50))
    fio_c((48, 46), (50, 46)); fio_c((47, 50), (49, 50), (49, 47), (50, 47)); fio_c((53, 46), (54, 46), (54, 41), (56, 41))
    fio_c((59, 40), (62, 40)); fio_c((47, 36), (69, 36), (69, 41), (70, 41)); fio_c((65, 40), (67, 40), (67, 42), (70, 42))
    fio_c((73, 41), (76, 41))
    fio_c((79, 41), (81, 41), (81, 52), (29, 52), (29, 54), (30, 54))          # o i_ref volta por baixo até a malha de corrente
    # corrente
    fio_c((24, 55), (30, 55)); fio_c((33, 54), (36, 54)); fio_c((39, 54), (44, 54)); fio_c((37, 60), (42, 60), (42, 55), (44, 55))
    fio_c((47, 54), (50, 54)); fio_c((53, 54), (56, 54)); fio_c((59, 54), (64, 54)); fio_c((60, 58), (62, 58), (62, 55), (64, 55))
    fio_c((67, 54), (76, 54)); fio_c((69, 54), (69, 56), (70, 56)); fio_c((73, 56), (74, 56), (74, 58), (76, 58))
    return dict(dt=1e-6, tfim=0.45, amostras=9000)


def pmsm():
    """PMSM com controle dq em Python (v0.3.1), adaptado do dq_control_pmsm.ipes do Gecko (a máquina dele: Psi 0,191 Wb,
    3 pares de polos, Rs 1 Ω, Ld = Lq = 5 mH; aqui J 2e-3 kg·m², para a velocidade não andar aos saltos com a carga): o
    inversor trifásico de dois níveis (S.1 a S.6, as pernas a, b, c) no barramento de 400 V; o PWM de 10 kHz no código
    (três ePWM da biblioteca pwm escrevem os CONST g_k e n_k de cada chave); o torque de carga Tm (CONST: de 0 para 5
    N·m em 40 ms, pelo acionamento); as medidas da máquina: isa/isb/isc_PMSM1, theta_PMSM1, n_PMSM1 e Tel_PMSM1."""
    # desenhado com fios: a ponte trifásica um pouco abaixo; cada fase sobe do meio da sua perna (o a mais alto), passa por
    # cima e desce até a máquina, entrando em escada pela esquerda (a, b, c de cima para baixo: os fios não se cruzam)
    poe("U.1", 4, 14, "U", 503, type=401, uDC=400.0)
    for k, f in enumerate("abc"):
        x = 12 + 8 * k
        poe(f"S.{k + 1}", x, 10, "S", 503); poe(f"S.{k + 4}", x, 16, "S", 503)
        fio(f, (x, 12), (x, 13)); fio("", (x, 13), (x, 14))
    fio("p", (4, 12), (4, 8), (28, 8)); fio("neg", (4, 16), (4, 18), (28, 18))
    maquina("PMSM.1", 44, 13, "PMSM", carga="Tm", d=503, Psi=0.191, p=3.0, Rs=1.0, Ld=5e-3, Lq=5e-3, J=2e-3, fr=2.1e-4)
    for k, f in enumerate("abc"):
        x = 12 + 8 * k; ya = 2 + 2 * k; xd = 40 - 2 * k
        fio("", (x, 13), (x + 2, 13), (x + 2, ya), (xd, ya), (xd, 12 + k), (42, 12 + k))
    # o PWM está no código (a biblioteca pwm, três ePWM): ele escreve os CONST g_a…n_c de cada chave
    for k, f in enumerate("abc"):
        yy = 28 + 4 * k
        sinal(f"CONST.{k + 1}", 4, yy, "CONST", saida=f"g_{f}", const=0.0)
        gate(f"GATE.{k + 1}", 28, yy, None, f"S.{k + 1}"); gate(f"GATE.{k + 4}", 33, yy + 2, None, f"S.{k + 4}")
    sinal("CONST.4", 40, 26, "CONST", saida="Tm", const=0.0)
    for k, (q, s) in enumerate((("isa [A]", "isa"), ("isb [A]", "isb"), ("isc [A]", "isc"), ("theta [rad]", "theta"),
                                ("n [rpm]", "n"), ("Tel [Nm]", "Tel"))):
        grandeza(f"VIEWMOT.{k + 1}", 40, 30 + 2 * k, "PMSM.1", q, f"{s}_PMSM1")
    mede("VOLT.1", 52, 6, "v_ab", no1="a", no2="b")
    for k, f in enumerate("abc"):
        yy = 28 + 4 * k
        sinal(f"CONST.{k + 5}", 4, yy + 2, "CONST", saida=f"n_{f}", const=0.0)
        fio_c((6, yy), (26, yy)); fio_c((6, yy + 2), (31, yy + 2))
    return dict(dt=1e-6, tfim=0.12, amostras=12000)


def inversor_svm():
    """Inversor trifásico com modulação por vetores espaciais (SVM), em malha aberta (#287): o inversor de dois níveis (S.1 a
    S.6, as pernas a, b, c) no barramento de 400 V e a carga RL em estrela (10 Ω, 10 mH; o centro: n). O PWM está no
    código (o .controle.json: três ePWM da biblioteca pwm): ele escreve os CONST g_a…n_c de cada chave e o vetor da vez
    (CONST "vetor", só para o scope). Desenhado com fios, como o exemplo_inversor_trifasico: cada fase desce do meio da sua
    perna até a sua linha da carga; os CONST ligados por fio aos GATEs."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=400.0)
    for k, f in enumerate("abc"):
        perna(12 + 8 * k, f, f"S.{k + 1}", f"S.{k + 4}")
    fio("p", (4, 8), (4, 4), (28, 4)); fio("neg", (4, 12), (4, 14), (28, 14))
    for k, f in enumerate("abc"):                          # c em cima, a embaixo: os fios não se cruzam
        yy = 26 - 4 * k
        poe(f"R.{k + 1}", 36, yy, "R", 502, R=10.0); poe(f"L.{k + 1}", 42, yy, "L", 502, L=10e-3)
        x = 14 + 8 * k
        fio("", (x - 1, 9), (x, 9), (x, yy), (34, yy)); fio("", (38, yy), (40, yy))
    fio("n", (44, 18), (44, 26))
    sinal("CONST.7", 4, 30, "CONST", saida="vetor", const=0.0)
    for k, f in enumerate("abc"):
        yy = 34 + 4 * k
        sinal(f"CONST.{k + 1}", 4, yy, "CONST", saida=f"g_{f}", const=0.0)
        sinal(f"CONST.{k + 4}", 4, yy + 2, "CONST", saida=f"n_{f}", const=0.0)
        gate(f"GATE.{k + 1}", 26, yy, None, f"S.{k + 1}"); gate(f"GATE.{k + 4}", 30, yy + 2, None, f"S.{k + 4}")
        fio_c((6, yy), (24, yy)); fio_c((6, yy + 2), (28, yy + 2))
    mede("VOLT.1", 50, 6, "v_ab", no1="a", no2="b"); mede("VOLT.2", 50, 10, "v_an", no1="a", no2="n")
    for k, f in enumerate("abc"):
        mede(f"AMP.{k + 1}", 50, 14 + 4 * k, f"i_{f}", componente=f"L.{k + 1}")
    return dict(dt=1e-6, tfim=0.0667, amostras=10000)


def ci_555_astavel():
    """O 555 astável (a categoria CI da paleta, ci/555.ipes): VCC 9 V, R1 1 kΩ, R2 10 kΩ, C 100 nF, CTRL com 10 nF para o
    GND e 1 kΩ de carga na saída. f ≈ 1,44/((R1 + 2·R2)·C) ≈ 686 Hz, razão cíclica (R1 + R2)/(R1 + 2·R2) ≈ 52 %; o
    capacitor vai de 1/3 a 2/3 de VCC (3 a 6 V). Os pinos do bloco (8 × 5 em (20, 10)): RESET (22, 9) e VCC (26, 9) em
    cima, DIS (19, 11), THR (19, 12) e TRIG (19, 13) à esquerda, OUT (28, 12) à direita, GND (22, 15) e CTRL (26, 15)
    embaixo."""
    ok(api("editor/ci", {"acao": "inserir", "id": "555", "x": 20, "y": 10, "folha": "0"}), "555")
    pinos = {t["interno"]: (t["x"], t["y"]) for t in els()["U1"]["terminais"]}
    assert pinos == {"RESET": (22, 9), "VCC": (26, 9), "DIS": (19, 11), "THR": (19, 12), "TRIG": (19, 13), "OUT": (28, 12),
                     "GND": (22, 15), "CTRL": (26, 15)}, pinos
    poe("U.1", 4, 12, "U", 503, type=401, uDC=9.0)
    poe("R.1", 14, 8, "R", 503, R=1e3); poe("R.2", 14, 13, "R", 503, R=10e3)
    poe("C.1", 17, 17, "C", 503, C=100e-9); poe("C.2", 26, 18, "C", 503, C=10e-9); poe("R.3", 32, 16, "R", 503, R=1e3)
    # só os rótulos que os medidores usam (thr, out, gnd), como nos outros exemplos; o resto é fio
    fio("", (4, 10), (4, 6), (26, 6), (26, 9))
    fio("", (22, 6), (22, 9))
    fio("", (14, 10), (14, 11)); fio("", (14, 11), (19, 11))
    fio("", (19, 12), (17, 12), (17, 13)); fio("", (17, 13), (19, 13)); fio("thr", (17, 13), (17, 15)); fio("", (14, 15), (17, 15))
    fio("out", (28, 12), (32, 12), (32, 14))
    fio("", (26, 15), (26, 16))
    fio("gnd", (4, 14), (4, 21), (32, 21), (32, 18)); fio("", (17, 19), (17, 21)); fio("", (22, 15), (22, 21)); fio("", (26, 20), (26, 21))
    mede("VOLT.1", 38, 8, "v_C", no1="thr", no2="gnd"); mede("VOLT.2", 38, 12, "v_out", no1="out", no2="gnd")
    return dict(dt=1e-6, tfim=0.01, amostras=10000)


def ci_sg3525_buck():
    """O SG3525 (aba CI da paleta) num buck em malha fechada: 24 V → 12 V, 2 A. O oscilador: RT 27 kΩ, CT 1 nF, RD 470 Ω
    (f ≈ 1/(CT·(0,7·RT + 3·RD)) ≈ 49 kHz); as saídas A e B juntas (um OU no controle, como dois diodos num circuito de
    verdade) acionam a chave na frequência do oscilador. A referência: o VREF (5,1 V) dividido por 2 no NI, com 470 nF (a
    referência sobe devagar e o integrador não satura na partida); a realimentação: 37 kΩ / 10 kΩ no INV (V_o = 2,55·(1 +
    37/10) ≈ 12 V); a compensação tipo II entre COMP e INV (2,2 kΩ + 220 nF, com 1 nF em paralelo); partida suave com 47 nF;
    aos 20 ms a carga dobra (6 → 3 Ω)."""
    # desenhado com fios: o buck em cima; o SG3525 embaixo, com a compensação tipo II em dois ramos entre o COMP e o INV
    # (R.6 + C.4 em cima, C.3 embaixo) e o divisor do NI dentro desse laço; o divisor do V_o (R.4/R.5) à direita do INV;
    # o oscilador embaixo do CI e as cargas das saídas à direita. VREF, SD, SYNC e GND pelos rótulos (os símbolos)
    buck_planta()
    for nome, k, v in (("U.1", "uDC", 24.0), ("L.1", "L", 220e-6), ("R.1", "R", 6.0)):
        cmd("SETP", nome, k, v)
    p = ci("SG3525", 44, 36, {"VREF": "vref", "SD": "gnd", "SYNC": "gnd", "GND": "gnd"})
    assert (p["INV"], p["NI"], p["COMP"], p["SS"], p["OUTA"], p["OUTB"], p["VIN"], p["VC"], p["RT"], p["CT"], p["DIS"]) == (
        (43, 37), (43, 38), (43, 39), (43, 40), (54, 40), (54, 41), (46, 35), (51, 35), (45, 44), (47, 44), (49, 44)), p
    fio("vin", (46, 35), (46, 34), (51, 34), (51, 35))
    # o degrau de carga: aos 20 ms a S.2 põe mais 6 Ω na saída
    poe("S.2", 28, 8, "S", 503); poe("R.11", 28, 12, "R", 503, R=6.0)
    fio("o", (24, 6), (28, 6)); fio("gnd", (24, 14), (28, 14))
    # a realimentação: o divisor do V_o no INV e a compensação tipo II até o COMP
    poe("R.4", 48, 24, "R", 503, R=37e3); poe("R.5", 48, 29, "R", 503, R=10e3)
    fio("", (28, 6), (48, 6), (48, 22)); fio("", (48, 26), (48, 27)); fio("gnd", (48, 31), (48, 32))
    poe("R.6", 32, 20, "R", 502, R=2.2e3); poe("C.4", 38, 20, "C", 502, C=220e-9); poe("C.3", 35, 24, "C", 502, C=1e-9)
    fio("fb", (43, 37), (41, 37), (41, 26)); fio("", (41, 26), (41, 24)); fio("", (41, 24), (41, 20), (40, 20))
    fio("", (41, 26), (48, 26)); fio("", (37, 24), (41, 24)); fio("x_c", (34, 20), (36, 20))
    fio("comp", (43, 39), (29, 39), (29, 24)); fio("", (29, 24), (29, 20), (30, 20)); fio("", (29, 24), (33, 24))
    # a referência do NI: VREF / 2, com 470 nF (sobe devagar, τ ≈ 2,4 ms: sem sobressinal na partida)
    poe("R.7", 39, 29, "R", 503, R=10e3); poe("R.8", 35, 34, "R", 503, R=10e3); poe("C.6", 31, 34, "C", 503, C=470e-9)
    fio("ref", (43, 38), (39, 38), (39, 32)); fio("", (39, 32), (39, 31)); fio("", (39, 32), (35, 32)); fio("", (35, 32), (31, 32))
    fio("vref", (39, 27), (39, 26)); trilho("gnd", 37, [(31, 36), (35, 36)])
    # a partida suave e o oscilador: RT, CT e o RD do DIS ao CT
    poe("C.5", 38, 44, "C", 503, C=47e-9); fio("ss", (43, 40), (38, 40), (38, 42))
    poe("R.2", 42, 48, "R", 503, R=27e3); poe("R.3", 49, 48, "R", 503, R=470.0); poe("C.2", 47, 54, "C", 503, C=1e-9)
    fio("rt", (45, 44), (45, 45), (42, 45), (42, 46)); fio("", (49, 44), (49, 46))
    fio("ct", (47, 44), (47, 50)); fio("", (49, 50), (47, 50)); fio("", (47, 50), (47, 52))
    # as cargas das saídas A e B (as portas das chaves)
    poe("R.9", 60, 44, "R", 503, R=1e3); poe("R.10", 56, 44, "R", 503, R=1e3)
    fio("ga", (54, 40), (60, 40), (60, 42)); fio("gb", (54, 41), (56, 41), (56, 42))
    trilho("gnd", 58, [(38, 46), (42, 50), (47, 56), (56, 46), (60, 46)])
    # o acionamento: A ou B acima de 5 V liga a chave (o papel de dois diodos e de um driver)
    mede("VOLT.1", 2, 64, "v_ga", no1="ga", no2="gnd"); mede("VOLT.2", 2, 70, "v_gb", no1="gb", no2="gnd")
    sinal("SIGNAL.1", 2, 67, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 10, 64, "GT", saida="g_a"); sinal("GT.2", 10, 70, "GT", saida="g_b")
    sinal("OR.1", 16, 67, "OR", saida="g"); gate("GATE.1", 22, 67, None, "S.1")
    fio_c((4, 64), (8, 64)); fio_c((4, 70), (8, 70)); fio_c((4, 67), (6, 67)); fio_c((6, 67), (6, 65), (8, 65)); fio_c((6, 67), (6, 71), (8, 71))
    fio_c((11, 64), (12, 64), (12, 67), (14, 67)); fio_c((11, 70), (13, 70), (13, 68), (14, 68)); fio_c((17, 67), (20, 67))
    sinal("SIGNAL.2", 2, 76, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=25.0, d=0.5, phase=180.0)
    gate("GATE.2", 10, 76, None, "S.2"); fio_c((4, 76), (8, 76))
    mede("VOLT.3", 70, 4, "v_o", no1="o", no2="gnd"); mede("AMP.1", 70, 8, "i_L", componente="L.1")
    mede("VOLT.4", 70, 12, "v_comp", no1="comp", no2="gnd"); mede("VOLT.5", 70, 16, "v_ss", no1="ss", no2="gnd")
    mede("VOLT.6", 70, 20, "v_ct", no1="ct", no2="gnd")
    # as pontas de prova nos próprios componentes (senão a marca vai no 1º ponto do nó)
    for canal, sinal_, comp in (("v_ga", "+", "R.9"), ("v_ga", "-", "R.9"), ("v_gb", "+", "R.10"), ("v_gb", "-", "R.10"),
                                ("v_o", "+", "R.1"), ("v_o", "-", "R.1"), ("v_ct", "+", "R.3"), ("v_ct", "-", "C.2")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.1e-6, tfim=0.03, amostras=30000)


def ci_pc817_isolado():
    """O PC817 (aba CI da paleta) passando um sinal de 10 kHz entre dois lados isolados, cada um com o seu terra: 0/5 V com
    330 Ω no LED (IF ≈ 11,7 mA); do outro lado 5 V com 1 kΩ de pull-up no coletor (pede 4,8 mA, menos que CTR·IF: o
    transistor satura). A saída é o sinal invertido, de 0,2 a 5 V, alguns µs atrasada. O bloco 6 × 4 em (20, 10): A (19, 11)
    e K (19, 13) à esquerda, C (26, 11) e E (26, 13) à direita."""
    ok(api("editor/ci", {"acao": "inserir", "id": "PC817", "x": 20, "y": 10, "folha": "0"}), "PC817")
    pinos = {t["interno"]: (t["x"], t["y"]) for t in els()["U1"]["terminais"]}
    assert pinos == {"A": (19, 11), "K": (19, 13), "C": (26, 11), "E": (26, 13)}, pinos
    # o lado do LED: a fonte de sinal, 330 Ω e o terra "gnd"
    poe("U.1", 6, 13, "U", 503); poe("R.1", 12, 9, "R", 503, R=330.0)
    ok(api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_in"}), "U.1")
    fio("vin", (6, 11), (6, 7), (12, 7)); fio("", (12, 11), (19, 11))
    fio("", (19, 13), (16, 13), (16, 17)); fio("gnd", (6, 15), (6, 17), (16, 17))     # (os rótulos longe dos pinos do CI: lá ficam os números)
    # o lado do transistor: 5 V, 1 kΩ de pull-up e o terra "gnd2", sem ligação com o "gnd"
    poe("U.2", 40, 13, "U", 503, type=401, uDC=5.0); poe("R.2", 32, 9, "R", 503, R=1e3)
    fio("vcc", (32, 7), (40, 7), (40, 11)); fio("c", (32, 11), (26, 11))
    fio("gnd2", (40, 15), (40, 17), (29, 17), (29, 13), (26, 13))
    # a onda quadrada de 0/5 V, 10 kHz: 0,5 contra uma triangular de 0 a 1, vezes 5
    sinal("CONST.1", 4, 24, "CONST", saida="d", const=0.5)
    sinal("SIGNAL.1", 4, 29, "SIGNAL", saida="tri", type=403, amplMAX=0.5, offset=0.5, f=10e3)
    sinal("GE.1", 12, 26, "GE", saida="q"); sinal("GAIN.1", 18, 26, "GAIN", saida="u_in", r0=5.0)
    fio_c((6, 24), (8, 24), (8, 26), (10, 26)); fio_c((6, 29), (9, 29), (9, 27), (10, 27)); fio_c((13, 26), (16, 26))
    mede("VOLT.1", 48, 6, "v_in", no1="vin", no2="gnd"); mede("AMP.1", 48, 10, "i_F", componente="R.1")
    mede("VOLT.2", 48, 14, "v_out", no1="c", no2="gnd2"); mede("AMP.2", 48, 18, "i_C", componente="R.2")
    for canal, sinal_, comp in (("v_in", "+", "U.1"), ("v_in", "-", "U.1"), ("v_out", "+", "R.2"), ("v_out", "-", "U.2")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.1e-6, tfim=1e-3, amostras=10000)


def ci_tl431_shunt():
    """O TL431 (aba CI da paleta) como regulador de 5 V: a fonte sobe e desce de 8 a 16 V (triangular de 250 Hz), 470 Ω até
    o K, o divisor 10 kΩ / 10 kΩ do K para o REF (V = 2,495·(1 + 10/10) + 2 µA·10 kΩ ≈ 5,01 V) e 1 kΩ de carga. O TL431
    puxa o que sobra: de ~1 a ~18 mA. O bloco 4 × 4 em (24, 12): K (26, 11) em cima, REF (23, 14) à esquerda, A (26, 16)
    embaixo; o REF vai ao divisor pelo rótulo ref."""
    ok(api("editor/ci", {"acao": "inserir", "id": "TL431", "x": 24, "y": 12, "folha": "0"}), "TL431")
    pinos = {t["interno"]: (t["x"], t["y"]) for t in els()["U1"]["terminais"]}
    assert pinos == {"K": (26, 11), "REF": (23, 14), "A": (26, 16)}, pinos
    poe("U.1", 4, 15, "U", 503); poe("R.1", 14, 9, "R", 503, R=470.0)
    ok(api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_s"}), "U.1")
    poe("R.2", 32, 13, "R", 503, R=10e3); poe("R.3", 32, 19, "R", 503, R=10e3); poe("R.4", 38, 13, "R", 503, R=1e3)
    fio("vs", (4, 13), (4, 7), (14, 7))
    # o K sobe antes de seguir para o divisor e a carga (o nome U1 fica no canto de cima do bloco, longe do fio); o REF
    # sai por um toco com o rótulo na ponta, longe do número do pino
    fio("k", (14, 11), (26, 11)); fio("", (26, 11), (26, 9), (32, 9), (32, 11)); fio("", (32, 9), (38, 9), (38, 11))
    fio("ref", (32, 15), (32, 17)); fio("ref", (23, 14), (20, 14))
    fio("gnd", (4, 17), (4, 23), (26, 23)); fio("", (26, 23), (32, 23)); fio("", (32, 23), (38, 23))
    fio("", (26, 16), (26, 23)); fio("", (32, 21), (32, 23)); fio("", (38, 15), (38, 23))
    # a fonte: triangular de 8 a 16 V
    sinal("SIGNAL.1", 4, 28, "SIGNAL", saida="u_s", type=403, amplMAX=4.0, offset=12.0, f=250.0)
    mede("VOLT.1", 46, 6, "v_s", no1="vs", no2="gnd"); mede("VOLT.2", 46, 10, "v_k", no1="k", no2="gnd")
    mede("AMP.1", 46, 14, "i_R1", componente="R.1"); mede("AMP.2", 46, 18, "i_div", componente="R.2"); mede("AMP.3", 46, 22, "i_carga", componente="R.4")
    # a corrente do TL431: a que chega pelo R.1 menos a do divisor e a da carga
    # (por fios de controle, dos medidores aos subtratores)
    sinal("SUB.1", 54, 16, "SUB", saida="i_x"); sinal("SUB.2", 60, 18, "SUB", saida="i_K")
    fio_c((48, 14), (50, 14), (50, 16), (52, 16)); fio_c((48, 18), (51, 18), (51, 17), (52, 17))
    fio_c((55, 16), (56, 16), (56, 18), (58, 18)); fio_c((48, 22), (57, 22), (57, 19), (58, 19))
    for canal, sinal_, comp in (("v_s", "+", "U.1"), ("v_s", "-", "U.1"), ("v_k", "+", "R.4"), ("v_k", "-", "R.4")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=1e-6, tfim=4e-3, amostras=4000)


def ci_uc3843_boost():
    """O UC3843 (aba CI da paleta) num boost em modo corrente: 12 V → 20 V, 0,5 A, e aos 10 ms a carga dobra (40 → 20 Ω).
    O oscilador: RT 10 kΩ do VREF ao RTCT e CT 2,2 nF (f ≈ 1,72/(RT·CT) ≈ 78 kHz). A corrente da chave no shunt de 0,33 Ω
    (o limite de 1 V no ISENSE: ~3 A), com um filtro RC de 1 kΩ / 470 pF; a realimentação 39 kΩ / 5,6 kΩ no VFB (V_o =
    2,5·(1 + 39/5,6) ≈ 19,9 V) e a compensação tipo II entre COMP e VFB (62 kΩ + 10 nF, com 220 pF em paralelo). O VCC
    vem da própria entrada (acima dos 8,4 V do UVLO). O capacitor de saída parte de 12 V, a tensão que ele tem com a
    entrada ligada e a chave parada (sem o pico do LC da entrada, que não é do CI)."""
    # desenhado com fios: o boost em cima; o UC3843 embaixo, com a compensação em dois ramos entre o COMP e o VFB (R.6 + C.2
    # em cima, C.3 embaixo), o divisor do V_o à esquerda do VFB, o filtro do ISENSE (o fio do shunt vem pela esquerda) e o
    # RT/CT descendo; VREF, VCC e GND pelos rótulos (os símbolos)
    poe("U.1", 4, 10, "U", 503, type=401, uDC=12.0)
    poe("L.1", 8, 6, "L", 502, L=100e-6); poe("D.1", 16, 6, "D", 502)
    poe("S.1", 12, 10, "S", 503); poe("R.1", 12, 16, "R", 503, R=0.33)
    poe("C.1", 20, 10, "C", 503, C=100e-6); cmd("SETP", "C.1", "uC(0)", 12.0)
    poe("R.2", 24, 10, "R", 503, R=40.0)
    poe("S.2", 28, 8, "S", 503); poe("R.3", 28, 12, "R", 503, R=40.0)
    fio("vin", (4, 8), (4, 6), (6, 6)); fio("sw", (10, 6), (14, 6)); fio("", (12, 8), (12, 6))
    fio("cs", (12, 12), (12, 13)); fio("", (12, 13), (12, 14))
    fio("o", (18, 6), (28, 6)); fio("", (20, 8), (20, 6)); fio("", (24, 8), (24, 6))
    fio("gnd", (4, 12), (4, 20), (28, 20), (28, 14)); fio("", (12, 18), (12, 20)); fio("", (20, 12), (20, 20)); fio("", (24, 12), (24, 20))
    p = ci("UC3843", 50, 40, {"VREF": "vref", "VCC": "vin", "GND": "gnd"})
    assert p == {"COMP": (49, 41), "VFB": (49, 42), "ISENSE": (49, 43), "RTCT": (49, 44), "VREF": (58, 41), "VCC": (58, 42),
                 "OUTPUT": (58, 43), "GND": (58, 44)}, p
    # a compensação entre o COMP e o VFB
    poe("C.2", 39, 30, "C", 504, C=10e-9); poe("R.6", 44, 30, "R", 504, R=62e3); poe("C.3", 41, 34, "C", 504, C=220e-12)
    fio("comp", (49, 41), (46, 41), (46, 34)); fio("", (46, 34), (46, 30)); fio("", (43, 34), (46, 34))
    fio("fb", (49, 42), (36, 42), (36, 38)); fio("", (36, 38), (36, 34)); fio("", (36, 34), (36, 30), (37, 30)); fio("", (36, 34), (39, 34))
    fio("x_c", (41, 30), (42, 30))
    # o divisor do V_o (o fio do o desce pela direita da potência)
    poe("R.4", 32, 36, "R", 503, R=39e3); poe("R.5", 32, 40, "R", 503, R=5.6e3)
    fio("", (28, 6), (32, 6), (32, 34)); fio("", (32, 38), (36, 38)); fio("gnd", (32, 42), (32, 43))
    # o filtro do ISENSE (1 kΩ do shunt, 470 pF) e o oscilador (10 kΩ do VREF, 2,2 nF)
    poe("R.7", 38, 48, "R", 502, R=1e3); poe("C.4", 42, 50, "C", 503, C=470e-12)
    fio("is", (49, 43), (42, 43), (42, 48)); fio("", (40, 48), (42, 48)); fio("", (12, 13), (8, 13), (8, 48), (36, 48))
    poe("C.5", 46, 50, "C", 503, C=2.2e-9); poe("R.8", 50, 49, "R", 501, R=10e3)
    fio("ct", (49, 44), (46, 44), (46, 47)); fio("", (46, 47), (46, 48)); fio("", (46, 47), (50, 47)); fio("vref", (50, 51), (50, 52))
    # a carga da saída do CI (a porta da chave)
    poe("R.9", 62, 46, "R", 503, R=10e3); fio("g", (58, 43), (62, 43), (62, 44))
    trilho("gnd", 56, [(42, 52), (46, 52), (62, 48)])
    # o acionamento: o OUTPUT acima de 5 V liga a chave (o papel do driver e do MOSFET); o degrau de carga aos 10 ms
    mede("VOLT.1", 2, 62, "v_g", no1="g", no2="gnd")
    sinal("SIGNAL.1", 2, 66, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 10, 62, "GT", saida="g_s"); gate("GATE.1", 16, 62, None, "S.1")
    fio_c((4, 62), (8, 62)); fio_c((4, 66), (6, 66), (6, 63), (8, 63)); fio_c((11, 62), (14, 62))
    sinal("SIGNAL.2", 2, 72, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.5, phase=180.0)
    gate("GATE.2", 10, 72, None, "S.2"); fio_c((4, 72), (8, 72))
    mede("VOLT.2", 70, 4, "v_o", no1="o", no2="gnd"); mede("AMP.1", 70, 8, "i_L", componente="L.1")
    mede("VOLT.3", 70, 12, "v_comp", no1="comp", no2="gnd"); mede("VOLT.4", 70, 16, "v_cs", no1="cs", no2="gnd")
    mede("VOLT.5", 70, 20, "v_ct", no1="ct", no2="gnd")
    for canal, sinal_, comp in (("v_g", "+", "R.9"), ("v_g", "-", "R.9"), ("v_o", "+", "R.2"), ("v_o", "-", "R.2"),
                                ("v_cs", "+", "R.1"), ("v_cs", "-", "R.1"), ("v_ct", "+", "C.5"), ("v_ct", "-", "C.5"),
                                ("v_comp", "+", "C.3"), ("v_comp", "-", "R.5")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.1e-6, tfim=0.02, amostras=20000)


def ci_uc3844_flyback():
    """O UC3844 (aba CI da paleta) num flyback isolado de 48 V para 12 V, 1 A, com a realimentação de sempre: o TL431 no
    secundário e o PC817 trazendo o erro ao primário. O transformador: o ideal do Gecko (2 : 1) com 500 µH de indutância
    magnetizante em paralelo no primário (a energia que o flyback guarda); o secundário tem o seu terra, ligado ao do
    primário só por 10 MΩ (o isolamento). O oscilador: RT 10 kΩ e CT 2,2 nF (78 kHz), a saída em metade (39 kHz, até 50 %:
    o flip-flop do UC3844). A corrente da chave num shunt de 0,33 Ω (o limite de 1 V: 3 A), com 1 kΩ / 470 pF. O VFB no terra
    (o amplificador de erro em cima) e o fototransistor do PC817 puxando o COMP para baixo (com 1 nF do COMP ao terra). No secundário, o TL431 com o
    divisor 38,3 kΩ / 10 kΩ (V_o = 2,495·(1 + 38,3/10) ≈ 12,05 V) e a compensação 4,7 kΩ + 10 nF do K ao REF; o LED do PC817
    com 1 kΩ do V_o e 1 kΩ em paralelo (a corrente mínima do TL431). O VCC do chip: uma fonte de 18 V (o papel do
    enrolamento auxiliar). Aos 10 ms a carga dobra (12 → 6 Ω)."""
    # desenhado com fios: o primário em cima à esquerda (a chave e o shunt descendo do d), o secundário à direita com o
    # TL431 e o LED do PC817; o UC3844 embaixo, com o fototransistor puxando o COMP. VREF, VCC e VFB pelo rótulo (os
    # símbolos de alimentação e de terra do esquema)
    p3 = ci("TL431", 40, 14); p2 = ci("PC817", 52, 15); p1 = ci("UC3844", 24, 30, {"VREF": "vref", "VCC": "vcc", "VFB": "gnd"})
    assert p3 == {"K": (42, 13), "REF": (39, 16), "A": (42, 18)}, p3
    assert p2 == {"A": (51, 16), "K": (51, 18), "C": (58, 16), "E": (58, 18)}, p2
    assert p1 == {"COMP": (23, 31), "VFB": (23, 32), "ISENSE": (23, 33), "RTCT": (23, 34), "VREF": (32, 31), "VCC": (32, 32), "OUTPUT": (32, 33), "GND": (32, 34)}, p1
    # o primário: a magnetizante em paralelo com o enrolamento (o ponto do d em cima)
    poe("U.1", 10, 16, "U", 503, type=401, uDC=48.0); poe("L.1", 12, 10, "L", 501, L=500e-6)
    poe("TR.1", 16, 10, "Trans", 503, n1=2.0, n2=1.0)
    poe("S.1", 6, 10, "S", 503); poe("R.1", 6, 16, "R", 503, R=0.33)
    fio("d", (6, 8), (12, 8)); fio("", (12, 8), (15, 8)); fio("vin", (10, 14), (10, 12), (12, 12)); fio("", (12, 12), (15, 12))
    fio("cs", (6, 12), (6, 14)); fio("gnd", (6, 18), (6, 20), (10, 20), (10, 18))
    # o secundário: o diodo, a saída e o degrau de carga
    poe("D.1", 20, 8, "D", 502); poe("C.1", 24, 12, "C", 503, C=220e-6); poe("R.2", 27, 12, "R", 503, R=12.0)
    poe("S.2", 30, 12, "S", 503); poe("R.3", 30, 18, "R", 503, R=12.0)
    fio("sa", (17, 8), (18, 8)); fio("o", (22, 8), (48, 8))
    for x in (24, 27, 30, 36):
        fio("", (x, 8), (x, 10))
    fio("x", (30, 14), (30, 16))
    # o TL431 com o divisor e a compensação; o LED do PC817 (1 kΩ do V_o e 1 kΩ em paralelo)
    poe("R.5", 36, 12, "R", 503, R=38.3e3); poe("R.6", 36, 20, "R", 503, R=10e3)
    poe("R.7", 40, 11, "R", 502, R=4.7e3); poe("C.2", 38, 13, "C", 503, C=10e-9)
    fio("ref", (36, 14), (36, 18)); fio("", (36, 16), (39, 16))
    fio("", (38, 15), (38, 16)); fio("k", (42, 13), (42, 11)); fio("", (42, 11), (45, 11), (45, 22), (48, 22))
    poe("R.8", 48, 11, "R", 503, R=1e3); poe("R.9", 48, 19, "R", 503, R=1e3)
    fio("", (48, 8), (48, 9)); fio("la", (48, 13), (48, 17)); fio("", (48, 16), (51, 16))
    fio("", (48, 21), (48, 22), (50, 22), (50, 18), (51, 18))
    fio("gnd2", (17, 12), (17, 24), (42, 24), (42, 18)); fio("", (24, 14), (24, 24)); fio("", (27, 14), (27, 24))
    fio("", (30, 20), (30, 24)); fio("", (36, 22), (36, 24))
    poe("R.4", 14, 27, "R", 503, R=10e6); fio("", (17, 24), (14, 24), (14, 25))
    # o controlador: o fototransistor no COMP (com 1 nF), o RT/CT do VREF, o filtro do shunt no ISENSE
    fio("comp", (58, 16), (60, 16), (60, 27), (21, 27), (21, 31), (23, 31))
    poe("C.5", 40, 30, "C", 503, C=1e-9); fio("", (40, 27), (40, 28))
    fio("is", (23, 33), (21, 33), (21, 36)); poe("C.4", 21, 38, "C", 503, C=470e-12)
    poe("R.11", 18, 35, "R", 502, R=1e3); fio("", (20, 35), (21, 35)); fio("", (6, 13), (4, 13), (4, 35), (16, 35))
    fio("ct", (23, 34), (22, 34), (22, 37), (24, 37)); poe("R.10", 26, 37, "R", 502, R=10e3); fio("vref", (28, 37), (29, 37))
    poe("C.3", 24, 40, "C", 503, C=2.2e-9); fio("", (24, 37), (24, 38))
    fio("g", (32, 33), (35, 33)); poe("R.12", 35, 35, "R", 503, R=10e3)
    poe("U.2", 46, 34, "U", 503, type=401, uDC=18.0); cmd("INNODE", "U.2", 0, "vcc")
    fio("", (58, 18), (58, 44)); fio("gnd", (2, 44), (58, 44)); fio("", (8, 20), (8, 22), (2, 22), (2, 44))
    fio("", (14, 29), (14, 44)); fio("", (21, 40), (21, 44)); fio("", (24, 42), (24, 44)); fio("", (32, 34), (32, 44))
    fio("", (35, 37), (35, 44)); fio("", (40, 32), (40, 44)); fio("", (46, 36), (46, 44))
    # o acionamento: o OUTPUT acima de 5 V liga a chave (o papel do MOSFET); o degrau de carga aos 10 ms
    mede("VOLT.1", 2, 50, "v_g", no1="g", no2="gnd")
    sinal("SIGNAL.1", 2, 54, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 10, 50, "GT", saida="g_s"); gate("GATE.1", 16, 50, None, "S.1")
    fio_c((4, 50), (8, 50)); fio_c((4, 54), (6, 54), (6, 51), (8, 51)); fio_c((11, 50), (14, 50))
    sinal("SIGNAL.2", 2, 60, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.5, phase=180.0)
    gate("GATE.2", 10, 60, None, "S.2"); fio_c((4, 60), (8, 60))
    mede("VOLT.2", 66, 6, "v_o", no1="o", no2="gnd2"); mede("VOLT.3", 66, 10, "v_d", no1="d", no2="gnd")
    mede("VOLT.4", 66, 14, "v_comp", no1="comp", no2="gnd"); mede("AMP.1", 66, 18, "i_Lm", componente="L.1")
    return dict(dt=0.1e-6, tfim=0.02, amostras=20000)


def ci_6n137_hcpl3120_acionamento():
    """O 6N137 e o HCPL-3120 (aba CI da paleta) numa cadeia de acionamento isolado, como num inversor: um PWM de 0/3,3 V a
    50 kHz (ciclo 0,4) do controlador acende o LED do 6N137 por 220 Ω (~8,7 mA); do outro lado, com o seu terra, o 6N137
    (5 V) puxa para baixo o catodo do LED do HCPL-3120 (330 Ω do 5 V ao anodo, ~10 mA; 1 kΩ de pull-up no VO do 6N137).
    O HCPL-3120 (15 V) aciona a porta da chave por 10 Ω (4,7 nF, a capacitância de entrada de um MOSFET); a chave liga
    com a porta acima de 5 V e alimenta uma carga RL (10 Ω, 1 mH, com diodo de roda livre) de 48 V. Os dois terras só se
    ligam por 10 MΩ (o isolamento). Da borda do PWM à porta: ~50 ns do 6N137 e ~0,3 µs do HCPL-3120."""
    # desenhado com fios, da esquerda para a direita: o controlador (com o seu terra gnd1), o 6N137, o HCPL-3120, a porta e
    # a carga, tudo do lado isolado sobre o gnd2; a alimentação dos chips (5 V e 15 V) pelo rótulo, como o símbolo de VCC
    p1 = ci("6N137", 10, 8, {"VCC": "v5", "VE": "v5"}); p2 = ci("HCPL-3120", 30, 8, {"VCC": "v15"})
    assert p1 == {"A": (9, 9), "K": (9, 10), "VCC": (16, 9), "VE": (16, 10), "VO": (16, 11), "GND": (16, 12)}, p1
    assert p2 == {"A": (29, 9), "K": (29, 11), "VCC": (36, 9), "VO": (36, 10), "VEE": (36, 11)}, p2
    sinal("SIGNAL.1", 2, 28, "SIGNAL", saida="u_pwm", type=404, amplMAX=3.3, offset=0.0, f=50e3, d=0.4)
    poe("U.1", 2, 11, "U", 503); ok(api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_pwm"}), "U.1")
    poe("R.1", 6, 9, "R", 502, R=220.0); poe("R.2", 12, 22, "R", 502, R=10e6)
    fio("p", (2, 9), (4, 9)); fio("a1", (8, 9), (9, 9)); fio("gnd1", (2, 13), (2, 22), (10, 22)); fio("", (9, 10), (8, 10), (8, 22))
    # o LED do HCPL-3120 puxado pelo VO do 6N137; o pull-up de 1 kΩ e os 330 Ω do 5 V
    poe("R.4", 24, 7, "R", 503, R=1e3); poe("R.3", 27, 7, "R", 503, R=330.0)
    fio("v5", (24, 5), (27, 5)); fio("o6", (16, 11), (29, 11)); fio("", (24, 9), (24, 11)); fio("a2", (27, 9), (29, 9))
    poe("U.2", 21, 17, "U", 503, type=401, uDC=5.0); cmd("INNODE", "U.2", 0, "v5")
    poe("U.3", 40, 17, "U", 503, type=401, uDC=15.0); cmd("INNODE", "U.3", 0, "v15")
    # a porta e a carga
    poe("R.5", 40, 10, "R", 502, R=10.0); poe("C.1", 44, 13, "C", 503, C=4.7e-9)
    fio("vo", (36, 10), (38, 10)); fio("g", (42, 10), (44, 10), (44, 11))
    poe("U.4", 50, 12, "U", 503, type=401, uDC=48.0); poe("R.6", 56, 6, "R", 503, R=10.0); poe("L.1", 56, 12, "L", 503, L=1e-3)
    poe("D.1", 60, 9, "D", 501); poe("S.1", 56, 18, "S", 503)
    fio("vdc", (50, 10), (50, 4), (56, 4)); fio("", (56, 4), (60, 4), (60, 7))
    fio("x", (56, 8), (56, 10)); fio("d", (56, 14), (56, 16)); fio("", (60, 11), (60, 15), (56, 15))
    fio("gnd2", (14, 22), (56, 22), (56, 20)); fio("", (16, 12), (17, 12), (17, 22)); fio("", (21, 19), (21, 22))
    fio("", (36, 11), (37, 11), (37, 22)); fio("", (40, 19), (40, 22)); fio("", (44, 15), (44, 22)); fio("", (50, 14), (50, 22))
    # o MOSFET: a porta acima de 5 V liga a chave
    mede("VOLT.1", 2, 34, "v_g", no1="g", no2="gnd2")
    sinal("SIGNAL.2", 2, 38, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 10, 34, "GT", saida="g_s"); gate("GATE.1", 16, 34, None, "S.1")
    fio_c((4, 34), (8, 34)); fio_c((4, 38), (6, 38), (6, 35), (8, 35)); fio_c((11, 34), (14, 34))
    mede("VOLT.2", 66, 6, "v_pwm", no1="p", no2="gnd1"); mede("VOLT.3", 66, 10, "v_o6", no1="o6", no2="gnd2")
    mede("VOLT.4", 66, 14, "v_d", no1="d", no2="gnd2"); mede("AMP.1", 66, 18, "i_L", componente="L.1")
    return dict(dt=10e-9, tfim=1e-3, amostras=20000)


def ci_ina240_meia_ponte():
    """O INA240A2 (aba CI da paleta) lendo a corrente de uma meia ponte com SPWM (24 V, m = 0,8, 60 Hz, portadora de
    20 kHz) numa carga RL (4 Ω e 5 mH) que volta ao meio do barramento (12 V). O shunt de 10 mΩ fica no nó chaveado,
    entre a perna e a carga: as duas entradas sobem e descem 24 V a cada 50 µs, e a saída não vê isso. REF1 no 5 V e REF2
    no GND põem o zero em 2,5 V (a corrente nos dois sentidos); 50 · 10 mΩ = 0,5 V/A. O controle converte a saída de
    volta em ampères: (OUT − 2,5 V) / 0,5."""
    # desenhado com fios: a perna à esquerda, o shunt no nó chaveado e a carga indo ao meio do barramento (U.2); o INA240
    # embaixo, com as entradas nos dois lados do shunt e o 5 V à direita (o REF1 no 5 V pelo rótulo)
    p = ci("INA240A2", 14, 20, {"REF1": "v5"})
    assert p == {"IN+": (13, 21), "IN-": (13, 22), "REF1": (13, 23), "REF2": (13, 24), "VS": (20, 21), "OUT": (20, 22), "GND": (20, 24)}, p
    poe("U.1", 2, 12, "U", 503, type=401, uDC=24.0); poe("S.1", 8, 8, "S", 503); poe("S.2", 8, 16, "S", 503)
    poe("R.1", 14, 12, "R", 502, R=0.01); poe("L.1", 20, 12, "L", 502, L=5e-3); poe("R.2", 26, 12, "R", 502, R=4.0)
    poe("U.2", 32, 14, "U", 503, type=401, uDC=12.0)
    fio("vin", (2, 10), (2, 6), (8, 6)); fio("sw", (8, 10), (8, 14)); fio("", (8, 12), (12, 12))
    fio("c", (16, 12), (18, 12)); fio("y", (22, 12), (24, 12)); fio("m", (28, 12), (32, 12))
    fio("", (10, 12), (10, 21), (13, 21)); fio("", (17, 12), (17, 16), (11, 16), (11, 22), (13, 22))
    poe("R.3", 25, 25, "R", 503, R=10e3); poe("U.3", 30, 23, "U", 503, type=401, uDC=5.0)
    fio("v5", (20, 21), (30, 21)); fio("out", (20, 22), (25, 22), (25, 23))
    fio("gnd", (2, 14), (2, 28), (32, 28), (32, 16)); fio("", (8, 18), (8, 28)); fio("", (13, 24), (12, 24), (12, 28))
    fio("", (20, 24), (20, 28)); fio("", (25, 27), (25, 28)); fio("", (30, 25), (30, 28))
    # o SPWM: a referência contra a portadora; a chave de baixo com o complementar
    sinal("SIGNAL.1", 2, 34, "SIGNAL", saida="ref_a", type=402, amplMAX=0.8, offset=0.0, f=60.0, phase=0.0)
    sinal("SIGNAL.9", 2, 38, "SIGNAL", saida="portadora", type=403, amplMAX=1.0, offset=0.0, f=20e3)
    sinal("GE.1", 10, 34, "GE", saida="g_a"); sinal("NOT.1", 16, 38, "NOT", saida="n_a")
    gate("GATE.1", 22, 34, None, "S.1"); gate("GATE.2", 22, 38, None, "S.2")
    fio_c((4, 34), (8, 34)); fio_c((4, 38), (6, 38), (6, 35), (8, 35)); fio_c((11, 34), (20, 34)); fio_c((13, 34), (13, 38), (14, 38))
    fio_c((17, 38), (20, 38))
    # a leitura de volta em ampères
    mede("VOLT.1", 2, 44, "v_out", no1="out", no2="gnd")
    sinal("SIGNAL.2", 2, 48, "SIGNAL", saida="zero", type=402, amplMAX=0.0, offset=2.5, f=50.0)
    sinal("SUB.1", 10, 44, "SUB", saida="dv"); sinal("GAIN.1", 16, 44, "GAIN", saida="i_medida", r0=2.0)
    fio_c((4, 44), (8, 44)); fio_c((4, 48), (6, 48), (6, 45), (8, 45)); fio_c((11, 44), (14, 44))
    mede("AMP.1", 40, 6, "i_L", componente="L.1"); mede("VOLT.2", 40, 10, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.2e-6, tfim=0.04, amostras=20000)


def ci_mc34063_buck():
    """O MC34063 (aba CI da paleta) no abaixador da folha de dados: 25 V → 5 V com 500 mA (10 Ω). O par Darlington (DRC e
    SWC juntos) recebe a corrente pelo shunt de 0,33 Ω do VCC ao IPK (limite de ~0,9 A); o SWE vai ao indutor de 220 µH,
    com um diodo Schottky de roda livre e 470 µF na saída. O divisor de 3,8 kΩ e 1,2 kΩ leva a saída ao CII: 1,25 · (1 +
    3,8/1,2) ≈ 5,2 V. 470 pF no CT. O chip não tem amplificador de erro: liga a chave nos ciclos em que a saída está abaixo
    da referência, e a saída oscila em torno dela."""
    # desenhado com fios: a entrada à esquerda (o shunt de 0,33 Ω entre o VCC e o IPK), o CI no meio, o SWE para o indutor
    # e a saída à direita com o divisor; o IPK chega ao DRC e ao SWC pelo rótulo (o par Darlington do outro lado do chip)
    p = ci("MC34063", 14, 10, {"CII": "fb"})
    assert p == {"VCC": (13, 11), "IPK": (13, 12), "CII": (13, 13), "TC": (13, 14), "DRC": (20, 11), "SWC": (20, 12), "SWE": (20, 13), "GND": (20, 14)}, p
    poe("U.1", 2, 14, "U", 503, type=401, uDC=25.0)
    poe("R.1", 8, 10, "R", 503, R=0.33)
    fio("vin", (2, 12), (2, 6), (12, 6), (12, 11), (13, 11)); fio("", (8, 6), (8, 8)); fio("ipk", (8, 12), (13, 12))
    fio("ipk", (20, 11), (21, 11), (21, 12), (20, 12))
    poe("C.1", 12, 18, "C", 503, C=470e-12); fio("ct", (13, 14), (12, 14), (12, 16))
    poe("D.1", 24, 17, "D", 501, uF=0.3, rON=0.05); poe("L.1", 28, 13, "L", 502, L=220e-6)
    fio("sw", (20, 13), (26, 13)); fio("", (24, 13), (24, 15))
    poe("C.2", 34, 17, "C", 503, C=470e-6); poe("R.2", 38, 17, "R", 503, R=10.0)
    poe("R.3", 42, 15, "R", 503, R=3.8e3); poe("R.4", 42, 21, "R", 503, R=1.2e3)
    fio("out", (30, 13), (42, 13)); fio("", (34, 13), (34, 15)); fio("", (38, 13), (38, 15)); fio("fb", (42, 17), (42, 19))
    fio("gnd", (2, 16), (2, 25), (42, 25), (42, 23)); fio("", (20, 14), (22, 14), (22, 25)); fio("", (12, 20), (12, 25))
    fio("", (24, 19), (24, 25)); fio("", (34, 19), (34, 25)); fio("", (38, 19), (38, 25))
    mede("VOLT.1", 50, 6, "v_o", no1="out", no2="gnd"); mede("AMP.1", 50, 10, "i_L", componente="L.1")
    mede("VOLT.2", 50, 14, "v_sw", no1="sw", no2="gnd"); mede("VOLT.3", 50, 18, "v_ct", no1="ct", no2="gnd")
    return dict(dt=0.1e-6, tfim=10e-3, amostras=20000)


def ci_ir2110_meia_ponte():
    """O IR2110 (aba CI da paleta) acionando uma meia ponte: um buck síncrono de 48 V para ~24 V a 50 kHz, com bootstrap.
    A lógica (VDD 5 V): HIN e LIN de um PWM com d = 0,5 e ~0,5 µs de tempo morto em cada borda (a portadora triangular contra
    d ∓ 0,025). A saída alta flutua sobre o nó da chave: o capacitor de bootstrap (1 µF) carrega pelo diodo a partir do VCC
    (15 V) quando a chave de baixo conduz; até lá o VBS está abaixo do UVLO e o HO fica parado. As portas: 22 Ω e 6,8 nF
    (a carga de porta de um MOSFET grande, ~100 nC com 15 V; ele liga com a porta acima de 4 V); as chaves têm diodo em antiparalelo (o tempo morto passa por eles). A carga:
    220 µH, 47 µF e 4 Ω."""
    # desenhado com fios: a meia ponte em cima; o IR2110 embaixo, com as fontes da lógica descendo dos pinos da esquerda
    # (VDD, HIN, LIN); SD, VSS e COM pelo rótulo do terra
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0)
    poe("S.1", 12, 8, "S", 503); poe("D.1", 16, 8, "D", 501)
    poe("S.2", 12, 14, "S", 503); poe("D.2", 16, 14, "D", 501)
    poe("L.1", 22, 11, "L", 502, L=220e-6); poe("C.1", 26, 14, "C", 503, C=47e-6); poe("R.1", 30, 14, "R", 503, R=4.0)
    fio("vin", (4, 8), (4, 4), (16, 4), (16, 6)); fio("", (12, 6), (12, 4))
    fio("sw", (12, 10), (12, 11), (16, 11), (16, 10)); fio("", (12, 11), (12, 12)); fio("", (16, 11), (16, 12))
    fio("", (16, 11), (18, 11)); fio("", (18, 11), (20, 11))
    fio("o", (24, 11), (30, 11), (30, 12)); fio("", (26, 11), (26, 12))
    fio("gnd", (4, 12), (4, 18), (30, 18), (30, 16)); fio("", (12, 16), (12, 18)); fio("", (16, 16), (16, 18)); fio("", (26, 16), (26, 18))
    p = ci("IR2110", 44, 30, {"SD": "gnd", "VSS": "gnd", "COM": "gnd"})
    assert p == {"VDD": (43, 31), "HIN": (43, 32), "SD": (43, 33), "LIN": (43, 34), "VSS": (43, 35), "VB": (54, 31), "HO": (54, 32),
                 "VS": (54, 33), "VCC": (54, 34), "LO": (54, 35), "COM": (54, 36)}, p
    # à esquerda: as fontes da lógica (5 V e as entradas HIN e LIN)
    poe("U.3", 28, 40, "U", 503, type=401, uDC=5.0); poe("U.4", 34, 40, "U", 503); poe("U.5", 40, 40, "U", 503)
    ok(api("editor/fonte_sinal", {"nome": "U.4", "sinal": "u_hin"}), "U.4"); ok(api("editor/fonte_sinal", {"nome": "U.5", "sinal": "u_lin"}), "U.5")
    fio("vdd", (43, 31), (28, 31), (28, 38)); fio("hin", (43, 32), (34, 32), (34, 38)); fio("lin", (43, 34), (40, 34), (40, 38))
    # à direita: o VB, o HO e o VS sobem (o bootstrap D.3/C.2 e a porta de cima R.2/C.3; o VS volta por cima até o nó da
    # meia ponte); o LO desce (a porta de baixo R.3/C.4); o D.3 vem do VCC pelo rótulo vcc
    poe("D.3", 57, 15, "D", 503); poe("C.2", 61, 18, "C", 502, C=1e-6)
    poe("R.2", 61, 26, "R", 501, R=22.0); poe("C.3", 63, 22, "C", 502, C=6.8e-9)
    poe("R.3", 57, 40, "R", 503, R=22.0); poe("C.4", 57, 46, "C", 503, C=6.8e-9)
    fio("vb", (54, 31), (57, 31), (57, 18)); fio("", (57, 18), (57, 17)); fio("", (57, 18), (59, 18)); fio("vcc", (57, 13), (57, 12))
    fio("ho", (54, 32), (61, 32), (61, 28)); fio("gh", (61, 24), (61, 22))
    fio("sw", (54, 33), (65, 33), (65, 22)); fio("", (65, 22), (65, 18)); fio("", (63, 18), (65, 18))
    fio("", (65, 18), (65, 2), (18, 2), (18, 11))
    fio("lo", (54, 35), (57, 35), (57, 38)); fio("gl", (57, 42), (57, 44))
    # o VCC (15 V) desce do pino VCC
    poe("U.2", 61, 40, "U", 503, type=401, uDC=15.0); fio("vcc", (54, 34), (61, 34), (61, 38))
    trilho("gnd", 50, [(28, 42), (34, 42), (40, 42), (57, 48), (61, 42)])
    # o PWM com tempo morto: a portadora (0 a 1, 50 kHz) contra d − 0,025 (HIN) e d + 0,025 (LIN), em 0/5 V
    sinal("CONST.1", 2, 58, "CONST", saida="d", const=0.5)
    sinal("SIGNAL.2", 2, 64, "SIGNAL", saida="dt", type=402, amplMAX=0.0, offset=0.025, f=50.0)
    sinal("SIGNAL.1", 10, 59, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=50e3)
    sinal("SUB.1", 10, 56, "SUB", saida="d_h"); sinal("ADD.1", 10, 62, "ADD", saida="d_l")
    sinal("GT.1", 16, 56, "GT", saida="h"); sinal("GT.2", 16, 62, "GT", saida="l")
    sinal("GAIN.1", 22, 56, "GAIN", saida="u_hin", r0=5.0); sinal("GAIN.2", 22, 62, "GAIN", saida="u_lin", r0=5.0)
    fio_c((4, 58), (6, 58)); fio_c((6, 58), (6, 56), (8, 56)); fio_c((6, 58), (6, 62), (8, 62))
    fio_c((4, 64), (7, 64)); fio_c((7, 64), (7, 63)); fio_c((7, 63), (8, 63)); fio_c((7, 63), (7, 57), (8, 57))
    fio_c((11, 56), (14, 56)); fio_c((11, 62), (12, 62), (12, 63), (14, 63))
    fio_c((12, 59), (13, 59)); fio_c((13, 59), (13, 57), (14, 57)); fio_c((13, 59), (13, 62), (14, 62))
    fio_c((17, 56), (20, 56)); fio_c((17, 62), (20, 62))
    # as chaves ligam com a porta acima de 4 V (o papel do MOSFET)
    mede("VOLT.1", 30, 56, "v_gh", no1="gh", no2="sw"); mede("VOLT.2", 30, 62, "v_gl", no1="gl", no2="gnd")
    sinal("SIGNAL.3", 30, 59, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.3", 38, 56, "GT", saida="g_h"); sinal("GT.4", 38, 62, "GT", saida="g_l")
    gate("GATE.1", 44, 56, None, "S.1"); gate("GATE.2", 44, 62, None, "S.2")
    fio_c((32, 56), (36, 56)); fio_c((32, 62), (36, 62)); fio_c((32, 59), (34, 59)); fio_c((34, 59), (34, 57), (36, 57)); fio_c((34, 59), (34, 63), (36, 63))
    fio_c((39, 56), (42, 56)); fio_c((39, 62), (42, 62))
    mede("VOLT.3", 70, 4, "v_sw", no1="sw", no2="gnd"); mede("VOLT.4", 70, 8, "v_bs", no1="vb", no2="sw")
    mede("VOLT.5", 70, 12, "v_o", no1="o", no2="gnd"); mede("AMP.1", 70, 16, "i_L", componente="L.1")
    for canal, sinal_, comp in (("v_gh", "+", "C.3"), ("v_gh", "-", "C.3"), ("v_gl", "+", "C.4"), ("v_gl", "-", "C.4"), ("v_sw", "+", "D.2"),
                                ("v_sw", "-", "D.2"), ("v_bs", "+", "C.2"), ("v_bs", "-", "C.2"), ("v_o", "+", "R.1"), ("v_o", "-", "R.1")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.05e-6, tfim=4e-3, amostras=20000)


def ci_ir2104_meia_ponte():
    """O IR2104 (aba CI da paleta) acionando uma meia ponte com um PWM só: um buck síncrono de 48 V para ~24 V a 50 kHz,
    com bootstrap. O tempo morto vem de dentro do chip (~520 ns). O IN: a portadora (0 a 1) contra d = 0,5, em 0/5 V; o SD
    num 5 V (ativo em 0). O resto como o do IR2110: bootstrap de 1 µF pelo diodo a partir do VCC (15 V), portas de 22 Ω e
    6,8 nF (a chave liga com a porta acima de 4 V), chaves com diodo em antiparalelo; a carga: 220 µH, 47 µF e 4 Ω."""
    # desenhado com fios: a meia ponte em cima; o IR2104 embaixo, com as fontes descendo dos pinos da esquerda (VCC 15 V,
    # IN e o SD em 5 V); o COM pelo rótulo do terra
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0)
    poe("S.1", 12, 8, "S", 503); poe("D.1", 16, 8, "D", 501)
    poe("S.2", 12, 14, "S", 503); poe("D.2", 16, 14, "D", 501)
    poe("L.1", 22, 11, "L", 502, L=220e-6); poe("C.1", 26, 14, "C", 503, C=47e-6); poe("R.1", 30, 14, "R", 503, R=4.0)
    fio("vin", (4, 8), (4, 4), (16, 4), (16, 6)); fio("", (12, 6), (12, 4))
    fio("sw", (12, 10), (12, 11), (16, 11), (16, 10)); fio("", (12, 11), (12, 12)); fio("", (16, 11), (16, 12))
    fio("", (16, 11), (18, 11)); fio("", (18, 11), (20, 11))
    fio("o", (24, 11), (30, 11), (30, 12)); fio("", (26, 11), (26, 12))
    fio("gnd", (4, 12), (4, 18), (30, 18), (30, 16)); fio("", (12, 16), (12, 18)); fio("", (16, 16), (16, 18)); fio("", (26, 16), (26, 18))
    p = ci("IR2104", 44, 30, {"COM": "gnd"})
    assert p == {"VCC": (43, 31), "IN": (43, 32), "SD": (43, 33), "COM": (43, 34), "VB": (52, 31), "HO": (52, 32), "VS": (52, 33),
                 "LO": (52, 34)}, p
    poe("U.2", 28, 40, "U", 503, type=401, uDC=15.0); poe("U.4", 34, 40, "U", 503); poe("U.3", 40, 40, "U", 503, type=401, uDC=5.0)
    ok(api("editor/fonte_sinal", {"nome": "U.4", "sinal": "u_in"}), "U.4")
    fio("vcc", (43, 31), (28, 31), (28, 38)); fio("in", (43, 32), (34, 32), (34, 38)); fio("sd", (43, 33), (40, 33), (40, 38))
    # à direita: o VB, o HO e o VS sobem (o bootstrap D.3/C.2 e a porta de cima R.2/C.3; o VS volta por cima até o nó da
    # meia ponte); o LO desce (a porta de baixo R.3/C.4); o D.3 vem do VCC pelo rótulo vcc
    poe("D.3", 55, 15, "D", 503); poe("C.2", 59, 18, "C", 502, C=1e-6)
    poe("R.2", 59, 26, "R", 501, R=22.0); poe("C.3", 61, 22, "C", 502, C=6.8e-9)
    poe("R.3", 55, 40, "R", 503, R=22.0); poe("C.4", 55, 46, "C", 503, C=6.8e-9)
    fio("vb", (52, 31), (55, 31), (55, 18)); fio("", (55, 18), (55, 17)); fio("", (55, 18), (57, 18)); fio("vcc", (55, 13), (55, 12))
    fio("ho", (52, 32), (59, 32), (59, 28)); fio("gh", (59, 24), (59, 22))
    fio("sw", (52, 33), (63, 33), (63, 22)); fio("", (63, 22), (63, 18)); fio("", (61, 18), (63, 18))
    fio("", (63, 18), (63, 2), (18, 2), (18, 11))
    fio("lo", (52, 34), (55, 34), (55, 38)); fio("gl", (55, 42), (55, 44))
    trilho("gnd", 50, [(28, 42), (34, 42), (40, 42), (55, 48)])
    # o PWM: d contra a portadora (0 a 1, 50 kHz), em 0/5 V
    sinal("CONST.1", 2, 56, "CONST", saida="d", const=0.5)
    sinal("SIGNAL.1", 2, 60, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=50e3)
    sinal("GT.1", 10, 56, "GT", saida="pwm"); sinal("GAIN.1", 16, 56, "GAIN", saida="u_in", r0=5.0)
    fio_c((4, 56), (8, 56)); fio_c((4, 60), (6, 60), (6, 57), (8, 57)); fio_c((11, 56), (14, 56))
    # as chaves ligam com a porta acima de 4 V (o papel do MOSFET)
    mede("VOLT.1", 30, 56, "v_gh", no1="gh", no2="sw"); mede("VOLT.2", 30, 62, "v_gl", no1="gl", no2="gnd")
    sinal("SIGNAL.3", 30, 59, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.3", 38, 56, "GT", saida="g_h"); sinal("GT.4", 38, 62, "GT", saida="g_l")
    gate("GATE.1", 44, 56, None, "S.1"); gate("GATE.2", 44, 62, None, "S.2")
    fio_c((32, 56), (36, 56)); fio_c((32, 62), (36, 62)); fio_c((32, 59), (34, 59)); fio_c((34, 59), (34, 57), (36, 57)); fio_c((34, 59), (34, 63), (36, 63))
    fio_c((39, 56), (42, 56)); fio_c((39, 62), (42, 62))
    mede("VOLT.3", 70, 4, "v_sw", no1="sw", no2="gnd"); mede("VOLT.4", 70, 8, "v_bs", no1="vb", no2="sw")
    mede("VOLT.5", 70, 12, "v_o", no1="o", no2="gnd"); mede("AMP.1", 70, 16, "i_L", componente="L.1")
    mede("VOLT.6", 70, 20, "v_in", no1="in", no2="gnd")
    return dict(dt=0.05e-6, tfim=6e-3, amostras=20000)


def ci_irs2153_meia_ponte():
    """O IRS2153D (aba CI da paleta) numa meia ponte autoscilante ligada direto no barramento: 310 V (dois capacitores de
    100 µF, o ponto médio m), o VCC pelo RVCC de 56 kΩ (~1,7 W) com 0,47 µF; RT 13,7 kΩ e CT 1 nF (~50 kHz, 50%, 1,1 µs de
    tempo morto); bootstrap de 100 nF pelo FET de dentro. Portas de 10 Ω e 1 nF (a chave liga com a porta acima de 4 V),
    chaves com diodo em antiparalelo. A carga, do nó da chave ao ponto médio: 1 mH e 100 Ω (a corrente atrasada passa
    pelos diodos no tempo morto). Aos 2 ms um transistor puxa o CT para o terra por 0,5 ms: o chip para e volta sozinho."""
    # desenhado com fios: a perna (chaves e diodos) à esquerda, a carga indo do nó da chave ao ponto médio dos capacitores
    # à direita; o IRS2153D mais à direita, com o RVCC, o RT/CT e o transistor do desligamento à esquerda dele e o
    # bootstrap e as portas à direita (o VS no nó da chave pelo rótulo sw)
    p = ci("IRS2153D", 46, 10)
    assert p == {"VCC": (45, 11), "RT": (45, 12), "CT": (45, 13), "COM": (45, 14), "VB": (52, 11), "HO": (52, 12), "VS": (52, 13), "LO": (52, 14)}, p
    poe("U.1", 2, 12, "U", 503, type=401, uDC=310.0)
    poe("S.1", 8, 10, "S", 503); poe("S.2", 8, 16, "S", 503); poe("D.1", 12, 10, "D", 501); poe("D.2", 12, 16, "D", 501)
    fio("sw", (8, 12), (8, 14)); fio("", (12, 12), (12, 14)); fio("", (8, 13), (12, 13)); fio("", (12, 13), (16, 13))
    poe("L.1", 18, 13, "L", 502, L=1e-3); poe("R.1", 24, 13, "R", 502, R=100.0); fio("x", (20, 13), (22, 13))
    poe("C.1", 30, 10, "C", 503, C=100e-6); poe("C.2", 30, 16, "C", 503, C=100e-6)
    fio("m", (30, 12), (30, 14)); fio("", (26, 13), (30, 13))
    # o VCC pelo RVCC; o RT/CT e o transistor que puxa o CT
    poe("R.2", 34, 8, "R", 503, R=56e3); poe("C.3", 34, 18, "C", 503, C=0.47e-6)
    fio("vcc", (34, 10), (34, 16)); fio("", (34, 11), (45, 11))
    poe("R.3", 38, 15, "R", 503, R=13.7e3); poe("C.4", 41, 21, "C", 503, C=1e-9); poe("S.3", 38, 21, "S", 503, rON=10.0)
    fio("rt", (45, 12), (38, 12), (38, 13)); fio("ct", (45, 13), (41, 13), (41, 19)); fio("", (38, 17), (38, 19)); fio("", (38, 19), (41, 19))
    fio("", (44, 14), (45, 14))
    # o bootstrap e as portas (10 Ω e 1 nF)
    poe("R.4", 56, 10, "R", 503, R=10.0); poe("C.6", 60, 10, "C", 503, C=1e-9); poe("C.5", 66, 9, "C", 503, C=0.1e-6)
    fio("ho", (52, 12), (56, 12)); fio("gh", (56, 8), (60, 8)); fio("vb", (52, 11), (54, 11), (54, 5), (66, 5), (66, 7))
    fio("sw", (52, 13), (60, 13)); fio("", (60, 13), (66, 13)); fio("", (60, 12), (60, 13)); fio("", (66, 11), (66, 13))
    poe("R.5", 57, 14, "R", 502, R=10.0); poe("C.7", 62, 16, "C", 503, C=1e-9)
    fio("lo", (52, 14), (55, 14)); fio("gl", (59, 14), (62, 14))
    trilho("bus", 6, [(2, 10), (8, 8), (12, 8), (30, 8), (34, 6)])
    trilho("gnd", 25, [(2, 14), (8, 18), (12, 18), (30, 18), (34, 20), (38, 23), (41, 23), (44, 14), (62, 18)])
    # as chaves ligam com a porta acima de 4 V; o desligamento: um pulso de 0,5 ms aos 2 ms no transistor do CT
    mede("VOLT.1", 2, 32, "v_gh", no1="gh", no2="sw"); mede("VOLT.2", 2, 36, "v_gl", no1="gl", no2="gnd")
    sinal("SIGNAL.2", 2, 40, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.1", 12, 32, "GT", saida="g_h"); sinal("GT.2", 12, 36, "GT", saida="g_l")
    gate("GATE.1", 18, 32, None, "S.1"); gate("GATE.2", 18, 36, None, "S.2")
    fio_c((4, 32), (10, 32)); fio_c((4, 36), (10, 36)); fio_c((4, 40), (7, 40), (7, 37)); fio_c((7, 37), (10, 37))
    fio_c((7, 37), (7, 33), (10, 33)); fio_c((13, 32), (16, 32)); fio_c((13, 36), (16, 36))
    sinal("SIGNAL.1", 2, 44, "SIGNAL", saida="desliga", type=404, amplMAX=1.0, offset=0.0, f=100.0, d=0.05, phase=72.0)
    gate("GATE.3", 10, 44, None, "S.3"); fio_c((4, 44), (8, 44))
    mede("VOLT.3", 74, 6, "v_sw", no1="sw", no2="gnd"); mede("AMP.1", 74, 10, "i_L", componente="L.1")
    mede("VOLT.4", 74, 14, "v_cc", no1="vcc", no2="gnd"); mede("VOLT.5", 74, 18, "v_ct", no1="ct", no2="gnd")
    return dict(dt=0.05e-6, tfim=5e-3, amostras=20000)


def fio_c(*pts):
    """Um fio de controle (de um bloco de controle a outro), sem rótulo."""
    ok(api("editor/fio", {"acao": "novo", "cantos": [list(p) for p in pts], "dom": "CONTROL", "rotulo": ""}), pts)


def ci(ident, x, y, rotulos=None):
    """Põe um CI da aba CI e devolve os pinos {nome: (x, y)}; rotulos: os pinos ligados só por rótulo (a alimentação, como
    os símbolos de VCC e GND de um esquema), o resto vai por fio."""
    r = ok(api("editor/ci", {"acao": "inserir", "id": ident, "x": x, "y": y, "folha": "0"}), ident)
    u = r.get("inserido") or sorted((n for n, e in els().items() if e.get("ci") == ident), key=lambda n: int(n[1:]))[-1]
    ts = els()[u]["terminais"]
    for k, t in enumerate(ts):
        if t["interno"] in (rotulos or {}):
            cmd("INNODE", u, k, rotulos[t["interno"]])
    return {t["interno"]: (t["x"], t["y"]) for t in ts}


def ci_tc4420_boost():
    """O TC4420 (aba CI da paleta) acionando o MOSFET de um boost de 12 V para ~24 V a 100 kHz, a partir de um PWM de 3,3 V
    (d = 0,5). O VDD vem da própria entrada (12 V, o rótulo vin no pino); a porta: 2,2 Ω e 4,7 nF (a chave liga com a porta
    acima de 4 V). O boost: 100 µH, diodo, 22 µF e 24 Ω. Desenhado com fios, como numa placa: a potência em cima (vin, sw,
    o, gnd), o driver embaixo dela (in, out, g), o PWM e o comparador da porta por fios de controle (o v_g sai do medidor ao lado
    dele), os outros medidores à direita.
    Os pinos do TC4420 em (8, 20): IN (7, 21), GND (7, 23), VDD (14, 21), OUT (14, 22)."""
    # a potência
    poe("U.1", 4, 10, "U", 503, type=401, uDC=12.0)
    poe("L.1", 10, 6, "L", 502, L=100e-6); poe("S.1", 14, 10, "S", 503); poe("D.1", 18, 6, "D", 502)
    poe("C.1", 24, 10, "C", 503, C=22e-6); poe("R.1", 28, 10, "R", 503, R=24.0)
    fio("vin", (4, 8), (4, 6), (8, 6)); fio("sw", (12, 6), (16, 6)); fio("", (14, 6), (14, 8))
    fio("o", (20, 6), (28, 6), (28, 8)); fio("", (24, 6), (24, 8))
    fio("gnd", (4, 12), (4, 14), (28, 14), (28, 12)); fio("", (14, 12), (14, 14)); fio("", (24, 12), (24, 14))
    # o driver: o PWM de 3,3 V (U.2, a fonte que segue o u_in) no IN; OUT → 2,2 Ω → a porta (4,7 nF)
    ok(api("editor/ci", {"acao": "inserir", "id": "TC4420", "x": 8, "y": 20, "folha": "0"}), "TC4420")
    pinos = {t["interno"]: (t["x"], t["y"]) for t in els()["U1"]["terminais"]}
    assert pinos == {"IN": (7, 21), "GND": (7, 23), "VDD": (14, 21), "OUT": (14, 22)}, pinos
    cmd("INNODE", "U1", [t["interno"] for t in els()["U1"]["terminais"]].index("VDD"), "vin")
    poe("U.2", 2, 24, "U", 503)
    poe("R.2", 18, 22, "R", 502, R=2.2); poe("C.2", 24, 25, "C", 503, C=4.7e-9)
    fio("in", (2, 22), (2, 21), (7, 21)); fio("", (7, 23), (5, 23), (5, 27)); fio("gnd", (2, 26), (2, 27), (24, 27))
    fio("", (14, 22), (16, 22)); fio("g", (20, 22), (24, 22), (24, 23))
    # o PWM: d = 0,5 contra a portadora de 100 kHz, × 3,3 V → u_in (a fonte U.2)
    sinal("CONST.1", 2, 32, "CONST", saida="d", const=0.5)
    sinal("SIGNAL.1", 2, 38, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=100e3)
    sinal("GT.1", 12, 32, "GT", saida="pwm"); sinal("GAIN.1", 20, 32, "GAIN", saida="u_in", r0=3.3)
    fio_c((4, 32), (10, 32)); fio_c((4, 38), (7, 38), (7, 33), (10, 33)); fio_c((13, 32), (18, 32))
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_in"}), "U.2")
    # a chave liga com a porta acima de 4 V (v_g, do medidor, contra vth)
    sinal("SIGNAL.2", 24, 38, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.2", 34, 32, "GT", saida="g_s"); gate("GATE.1", 40, 32, None, "S.1")
    mede("VOLT.2", 26, 32, "v_g", no1="g", no2="gnd")
    fio_c((28, 32), (32, 32)); fio_c((26, 38), (29, 38), (29, 33), (32, 33)); fio_c((35, 32), (38, 32))
    # os medidores (os sinais do scope)
    mede("VOLT.1", 38, 6, "v_in", no1="in", no2="gnd")
    mede("VOLT.3", 38, 14, "v_sw", no1="sw", no2="gnd"); mede("VOLT.4", 38, 18, "v_o", no1="o", no2="gnd")
    mede("AMP.1", 38, 22, "i_L", componente="L.1")
    return dict(dt=0.02e-6, tfim=8e-3, amostras=20000)


def ci_lm358_lm393_corrente():
    """Condicionamento de sinal com dois CIs da paleta: a corrente de uma carga (uma triangular de 0 a 2 A, 200 Hz) passa
    por um shunt de 0,1 Ω; o LM358 amplifica a queda por 21 (não inversor, 10 kΩ e 200 kΩ: 2,1 V/A) e o LM393 compara com
    2,5 V (um divisor do 5 V): acima de ~1,19 A o alarme (coletor aberto com 10 kΩ ao 5 V) vai a 0. Os dois CIs com 12 V."""
    # desenhado com fios: o shunt à esquerda, o LM358 (não inversor, a realimentação por cima) e o LM393 com o divisor do
    # 2,5 V e os pull-ups; o 12 V dos chips e as entradas que sobram pelo rótulo
    p1 = ci("LM358", 14, 8, {"VCC": "vcc", "2IN+": "gnd", "2IN-": "x2"})
    p2 = ci("LM393", 36, 8, {"VCC": "vcc", "2IN+": "gnd", "2IN-": "v5"})
    assert p1 == {"1IN+": (13, 9), "1IN-": (13, 10), "2IN+": (13, 11), "2IN-": (13, 12), "VCC": (22, 9), "1OUT": (22, 10), "2OUT": (22, 11), "GND": (22, 12)}, p1
    assert p2 == {"1IN+": (35, 9), "1IN-": (35, 10), "2IN+": (35, 11), "2IN-": (35, 12), "VCC": (44, 9), "1OUT": (44, 10), "2OUT": (44, 11), "GND": (44, 12)}, p2
    poe("I.1", 1, 12, "I", 501); poe("R.1", 5, 12, "R", 503, R=0.1)
    sinal("SIGNAL.1", 2, 28, "SIGNAL", saida="i_ref", type=403, amplMAX=1.0, offset=1.0, f=200.0)
    ok(api("editor/fonte_sinal", {"nome": "I.1", "sinal": "i_ref"}), "I.1")
    fio("s", (1, 10), (1, 8), (5, 8)); fio("", (5, 8), (5, 10)); fio("", (5, 8), (10, 8), (10, 9), (13, 9))
    # o ganho de 21: 200 kΩ do 1OUT ao 1IN− e 10 kΩ ao terra
    poe("R.2", 9, 13, "R", 503, R=10e3); poe("R.3", 16, 5, "R", 502, R=200e3); poe("R.4", 25, 16, "R", 503, R=10e3)
    fio("fb", (13, 10), (11, 10)); fio("", (11, 10), (9, 10), (9, 11)); fio("", (11, 10), (11, 5), (14, 5))
    fio("amp", (22, 10), (24, 10)); fio("", (24, 10), (35, 10)); fio("", (18, 5), (24, 5), (24, 10))
    fio("x2", (22, 11), (25, 11), (25, 14)); fio("", (22, 12), (23, 12))
    # o comparador: 2,5 V do divisor no 1IN+, o alarme com 10 kΩ ao 5 V
    poe("R.5", 31, 5, "R", 503, R=10e3); poe("R.6", 31, 13, "R", 503, R=10e3)
    fio("ref", (31, 7), (31, 9)); fio("", (31, 9), (35, 9)); fio("", (31, 9), (31, 11))
    poe("R.7", 48, 8, "R", 503, R=10e3); poe("R.8", 51, 9, "R", 503, R=10e3)
    fio("alarme", (44, 10), (48, 10)); fio("x3", (44, 11), (51, 11)); fio("", (44, 12), (45, 12))
    poe("U.2", 56, 8, "U", 503, type=401, uDC=5.0); poe("U.1", 60, 14, "U", 503, type=401, uDC=12.0); cmd("INNODE", "U.1", 0, "vcc")
    trilho("v5", 3, [(31, 3), (48, 6), (51, 7), (56, 6)])
    trilho("gnd", 20, [(1, 14), (5, 14), (9, 15), (23, 12), (25, 18), (31, 15), (45, 12), (56, 10), (60, 16)])
    mede("AMP.1", 66, 4, "i_carga", componente="R.1"); mede("VOLT.1", 66, 8, "v_amp", no1="amp", no2="gnd")
    mede("VOLT.2", 66, 12, "v_ref", no1="ref", no2="gnd"); mede("VOLT.3", 66, 16, "v_alarme", no1="alarme", no2="gnd")
    return dict(dt=1e-6, tfim=20e-3, amostras=20000)


def ci_tl072_filtro():
    """O TL072 (aba CI da paleta) recuperando o seno de um PWM: um PWM bipolar de ±10 V a 10 kHz (o seno de 60 Hz com
    m = 0,8 contra uma triangular) passa por um filtro passa-baixas Butterworth de 4ª ordem de ~1 kHz, duas seções
    Sallen-Key de ganho 1 (uma em cada amp-op), com R = 10 kΩ e capacitores comerciais: 18 nF / 15 nF (Q ≈ 0,55) e
    39 nF / 6,8 nF (Q ≈ 1,2). A 60 Hz passa o seno de 8 V; a 10 kHz o filtro tira ~80 dB. O TL072 com ±15 V."""
    # desenhado com fios: a 1ª seção em cima e a 2ª embaixo, as duas entrando pela esquerda do TL072; a saída do amp-op 1
    # volta por cima (o capacitor da 1ª seção) e desce pela esquerda até a 2ª; os seguidores (IN− na saída) e o capacitor
    # da 2ª seção na saída o pelo rótulo; ±15 V pelo rótulo
    p = ci("TL072", 30, 14, {"VCC+": "vp", "VCC-": "vn", "1IN-": "f1", "2IN-": "o"})
    assert p == {"1IN+": (29, 15), "1IN-": (29, 16), "2IN+": (29, 17), "2IN-": (29, 18), "VCC+": (38, 15), "1OUT": (38, 16), "2OUT": (38, 17), "VCC-": (38, 18)}, p
    poe("U.3", 3, 12, "U", 503); poe("R.1", 8, 8, "R", 502, R=10e3); poe("R.2", 14, 8, "R", 502, R=10e3)
    poe("C.1", 11, 6, "C", 503, C=18e-9); poe("C.2", 18, 10, "C", 503, C=15e-9)
    fio("pwm", (3, 10), (3, 8), (6, 8)); fio("a1", (10, 8), (11, 8)); fio("", (11, 8), (12, 8))
    fio("b1", (16, 8), (18, 8)); fio("", (18, 8), (26, 8), (26, 15), (29, 15))
    fio("f1", (38, 16), (41, 16), (41, 4), (11, 4)); fio("", (11, 4), (1, 4), (1, 22), (6, 22))
    trilho("gnd", 14, [(3, 14), (18, 12)])
    poe("R.3", 8, 22, "R", 502, R=10e3); poe("R.4", 14, 22, "R", 502, R=10e3)
    poe("C.3", 11, 20, "C", 503, C=39e-9); poe("C.4", 18, 24, "C", 503, C=6.8e-9)
    fio("a2", (10, 22), (11, 22)); fio("", (11, 22), (12, 22)); fio("o", (11, 18), (11, 17))
    fio("b2", (16, 22), (18, 22)); fio("", (18, 22), (27, 22), (27, 17), (29, 17))
    poe("R.5", 44, 19, "R", 503, R=10e3); fio("o", (38, 17), (44, 17))
    poe("U.1", 48, 10, "U", 503, type=401, uDC=15.0); poe("U.2", 48, 16, "U", 503, type=401, uDC=15.0)
    cmd("INNODE", "U.1", 0, "vp"); cmd("OUTNODE", "U.2", 0, "vn"); fio("", (48, 12), (48, 14)); fio("", (48, 13), (50, 13))
    trilho("gnd", 28, [(18, 26), (44, 21), (50, 13)])
    # o PWM: o seno de 60 Hz (0,8) contra a triangular de 10 kHz (±1), em ±10 V
    sinal("SIGNAL.1", 2, 36, "SIGNAL", saida="ref", type=402, amplMAX=0.8, offset=0.0, f=60.0)
    sinal("SIGNAL.2", 2, 40, "SIGNAL", saida="portadora", type=403, amplMAX=1.0, offset=0.0, f=10e3)
    sinal("GT.1", 10, 36, "GT", saida="p"); sinal("GAIN.1", 16, 36, "GAIN", saida="p20", r0=20.0)
    sinal("CONST.1", 16, 40, "CONST", saida="dez", const=10.0); sinal("SUB.1", 24, 36, "SUB", saida="u_pwm")
    sinal("GAIN.2", 10, 32, "GAIN", saida="v_ref", r0=10.0)
    fio_c((4, 36), (6, 36)); fio_c((6, 36), (8, 36)); fio_c((6, 36), (6, 32), (8, 32)); fio_c((4, 40), (7, 40), (7, 37), (8, 37))
    fio_c((11, 36), (14, 36)); fio_c((17, 36), (22, 36)); fio_c((18, 40), (20, 40), (20, 37), (22, 37))
    ok(api("editor/fonte_sinal", {"nome": "U.3", "sinal": "u_pwm"}), "U.3")
    mede("VOLT.1", 56, 6, "v_pwm", no1="pwm", no2="gnd"); mede("VOLT.2", 56, 10, "v_f1", no1="f1", no2="gnd")
    mede("VOLT.3", 56, 14, "v_o", no1="o", no2="gnd")
    return dict(dt=0.5e-6, tfim=60e-3, amostras=20000)


def ci_lm324_lm339_pwm():
    """Um modulador PWM analógico com dois CIs da paleta, numa fonte só de 12 V: o LM339 (comparador 1, com histerese) e o
    LM324 (amp-op 1, integrador de 100 kΩ e 4,7 nF) formam um oscilador de onda triangular de 3 a 9 V e ~1 kHz; o comparador
    2 compara o triângulo com 7,2 V (um divisor) e dá um PWM de ~70 %; o amp-op 2 é um passa-baixas Sallen-Key de 2ª ordem
    de ~100 Hz (10 kΩ, 220 nF e 100 nF) que devolve a média do PWM. O amp-op 4 segura a meia fonte (6 V) do divisor; o
    amp-op 3 e os comparadores 3 e 4 sobram, com as entradas presas, como se faz no chip."""
    # desenhado com fios bloco a bloco: o integrador em cima do LM324, a histerese e o divisor de 7,2 V do lado do LM339,
    # o pull-up do PWM à direita e o filtro Sallen-Key embaixo à esquerda; a meia fonte vm, as entradas que sobram, o 12 V
    # e o terra pelo rótulo (como os símbolos de um esquema)
    p1 = ci("LM324", 20, 14, {"VCC": "vcc", "1IN+": "vm", "2IN-": "media", "3IN+": "vm", "3IN-": "x3", "3OUT": "x3",
                              "4IN+": "h", "4IN-": "vm", "4OUT": "vm"})
    p2 = ci("LM339", 46, 14, {"VCC": "vcc", "1IN-": "vm", "3IN+": "gnd", "3IN-": "vm", "3OUT": "gnd", "4IN+": "gnd",
                              "4IN-": "vm", "4OUT": "gnd"})
    assert (p1["1IN-"], p1["1OUT"], p1["2IN+"], p1["2OUT"], p1["GND"]) == ((19, 16), (28, 16), (19, 17), (28, 17), (28, 20)), p1
    assert (p2["1IN+"], p2["1OUT"], p2["2IN+"], p2["2IN-"], p2["2OUT"], p2["GND"]) == ((45, 15), (54, 16), (45, 17), (45, 18), (54, 17), (54, 20)), p2
    poe("U.1", 2, 8, "U", 503, type=401, uDC=12.0); fio("vcc", (2, 6), (2, 5)); fio("gnd", (2, 10), (2, 11))
    # o integrador: 100 kΩ do sq ao 1IN− e 4,7 nF do 1IN− ao 1OUT (o tri)
    poe("R.3", 14, 10, "R", 502, R=100e3); poe("C.1", 22, 8, "C", 502, C=4.7e-9)
    fio("n1", (19, 16), (17, 16), (17, 10)); fio("", (17, 10), (17, 8), (20, 8)); fio("", (16, 10), (17, 10)); fio("sq", (12, 10), (10, 10))
    fio("tri", (24, 8), (30, 8)); fio("", (30, 8), (30, 16), (28, 16)); fio("", (30, 8), (34, 8)); fio("", (34, 8), (38, 8))
    fio("", (34, 8), (34, 24), (42, 24), (42, 18), (45, 18))
    # a histerese: 10 kΩ do tri e 20 kΩ do sq no 1IN+; 1 kΩ de pull-up no sq
    poe("R.4", 40, 8, "R", 502, R=10e3); poe("R.5", 43, 5, "R", 503, R=20e3); poe("R.6", 60, 8, "R", 503, R=1e3)
    fio("sp", (42, 8), (43, 8)); fio("", (43, 7), (43, 8)); fio("", (43, 8), (43, 15), (45, 15))
    fio("sq", (54, 16), (57, 16), (57, 3), (43, 3)); fio("vcc", (60, 6), (60, 5)); fio("", (60, 10), (60, 11), (57, 11))
    # o 7,2 V do divisor no 2IN+ e o PWM com 1 kΩ de pull-up
    poe("R.7", 39, 13, "R", 503, R=10e3); poe("R.8", 37, 19, "R", 503, R=15e3)
    fio("vcc", (39, 11), (39, 10)); fio("r", (37, 17), (39, 17)); fio("", (39, 15), (39, 17)); fio("", (39, 17), (45, 17))
    fio("gnd", (37, 21), (37, 22))
    poe("R.9", 62, 15, "R", 503, R=1e3); fio("pwm", (54, 17), (62, 17)); fio("vcc", (62, 13), (62, 12))
    fio("gnd", (28, 20), (29, 20)); fio("gnd", (54, 20), (55, 20))
    # o filtro: 10 kΩ, 10 kΩ, 220 nF (à saída) e 100 nF (ao terra) no 2IN+; o 2OUT é a média
    poe("R.10", 7, 24, "R", 502, R=10e3); poe("R.11", 13, 24, "R", 502, R=10e3)
    poe("C.2", 10, 22, "C", 503, C=220e-9); poe("C.3", 15, 26, "C", 503, C=100e-9)
    fio("pwm", (5, 24), (3, 24)); fio("a", (9, 24), (10, 24)); fio("", (10, 24), (11, 24)); fio("media", (10, 20), (10, 19))
    fio("b", (19, 17), (15, 17), (15, 24)); fio("gnd", (15, 28), (15, 29)); fio("media", (28, 17), (31, 17))
    # a meia fonte (6 V) que o amp-op 4 segura
    poe("R.1", 32, 26, "R", 503, R=10e3); poe("R.2", 32, 32, "R", 503, R=10e3)
    fio("vcc", (32, 24), (32, 23)); fio("h", (32, 28), (32, 30)); fio("gnd", (32, 34), (32, 35))
    mede("VOLT.1", 68, 4, "v_tri", no1="tri", no2="gnd"); mede("VOLT.2", 68, 8, "v_ref", no1="r", no2="gnd")
    mede("VOLT.3", 68, 12, "v_pwm", no1="pwm", no2="gnd"); mede("VOLT.4", 68, 16, "v_media", no1="media", no2="gnd")
    return dict(dt=1e-6, tfim=30e-3, amostras=20000)


def ci_acs712_chopper():
    """O ACS712-20A (aba CI da paleta) medindo a corrente de um chopper de 24 V a 20 kHz numa carga RL (4 Ω e 1 mH, com diodo
    de roda livre). O caminho da corrente fica entre a fonte e a carga, isolado do lado do sensor (5 V). 10 nF no FILTER
    baixam a banda para ~8 kHz e tiram a ondulação do PWM; o controle converte a saída de volta em ampères:
    (VIOUT − 2,5 V) / 0,1 V/A."""
    # desenhado com fios: o chopper à esquerda, o caminho da corrente (IP+ → IP−) descendo para a carga, o lado do sensor
    # (5 V, o seu terra gnd5) à direita; os dois terras só se ligam pelo 1 MΩ, embaixo
    p = ci("ACS712-20A", 20, 8)
    assert p == {"IP+": (19, 9), "IP-": (19, 12), "VCC": (26, 9), "VIOUT": (26, 10), "FILTER": (26, 11), "GND": (26, 12)}, p
    poe("U.1", 2, 12, "U", 503, type=401, uDC=24.0); poe("S.1", 8, 6, "S", 502); poe("D.1", 13, 10, "D", 501)
    fio("vin", (2, 10), (2, 6), (6, 6)); fio("x", (10, 6), (16, 6), (16, 9), (19, 9)); fio("", (13, 6), (13, 8))
    poe("R.1", 17, 18, "R", 503, R=4.0); poe("L.1", 17, 24, "L", 503, L=1e-3)
    fio("c", (19, 12), (17, 12), (17, 16)); fio("y", (17, 20), (17, 22))
    poe("C.1", 30, 15, "C", 503, C=10e-9); poe("R.2", 36, 14, "R", 503, R=10e3); poe("U.2", 44, 14, "U", 503, type=401, uDC=5.0)
    fio("v5", (26, 9), (44, 9), (44, 12)); fio("out", (26, 10), (36, 10), (36, 12)); fio("filt", (26, 11), (30, 11), (30, 13))
    fio("gnd5", (26, 12), (28, 12), (28, 19), (44, 19), (44, 16)); fio("", (30, 17), (30, 19)); fio("", (36, 16), (36, 19))
    poe("R.3", 40, 23, "R", 503, R=1e6); fio("", (40, 19), (40, 21))
    fio("gnd", (2, 14), (2, 28), (40, 28), (40, 25)); fio("", (13, 12), (13, 28)); fio("", (17, 26), (17, 28))
    # o PWM da chave e a leitura de volta em ampères
    sinal("SIGNAL.1", 2, 34, "SIGNAL", saida="g_pwm", type=404, amplMAX=1.0, offset=0.0, f=20e3, d=0.5)
    gate("GATE.1", 10, 34, None, "S.1"); fio_c((4, 34), (8, 34))
    mede("VOLT.1", 2, 40, "v_out", no1="out", no2="gnd5")
    sinal("SIGNAL.2", 2, 44, "SIGNAL", saida="zero", type=402, amplMAX=0.0, offset=2.5, f=50.0)
    sinal("SUB.1", 10, 40, "SUB", saida="dv"); sinal("GAIN.1", 16, 40, "GAIN", saida="i_medida", r0=10.0)
    fio_c((4, 40), (8, 40)); fio_c((4, 44), (6, 44), (6, 41), (8, 41)); fio_c((11, 40), (14, 40))
    mede("AMP.1", 50, 6, "i_carga", componente="R.1")
    return dict(dt=0.1e-6, tfim=10e-3, amostras=20000)


def ci_amc1301_shunt():
    """O AMC1301 (aba CI da paleta) lendo um shunt de 10 mΩ em série com a carga de um chopper de 48 V a 20 kHz (4 Ω e
    1 mH, com diodo de roda livre). O shunt fica depois da chave: o lado de entrada do AMC1301 (GND1 no shunt, VDD1 de uma
    fonte isolada de 5 V) sobe e desce 48 V a cada ciclo, e a saída diferencial (8,2 · 10 mΩ = 82 mV/A) não vê isso. O
    controle converte a saída de volta em ampères: (OUTP − OUTN) / 0,082."""
    # desenhado com fios: o chopper à esquerda, o shunt descendo do nó da chave para a carga; o lado de entrada do chip
    # (INP no nó da chave, INN e GND1 no c, a fonte isolada U.2 entre o c e o VDD1, pelo rótulo vdd1) e a saída à direita
    p = ci("AMC1301", 24, 8, {"VDD1": "vdd1"})
    assert p == {"VDD1": (23, 9), "INP": (23, 10), "INN": (23, 11), "GND1": (23, 12), "VDD2": (32, 9), "OUTP": (32, 10), "OUTN": (32, 11), "GND2": (32, 12)}, p
    poe("U.1", 2, 12, "U", 503, type=401, uDC=48.0); poe("S.1", 8, 6, "S", 502); poe("D.1", 13, 10, "D", 501)
    poe("R.1", 16, 8, "R", 503, R=0.01); poe("R.2", 16, 14, "R", 503, R=4.0); poe("L.1", 16, 20, "L", 503, L=1e-3)
    fio("vin", (2, 10), (2, 6), (6, 6)); fio("sw", (10, 6), (20, 6), (20, 10), (23, 10)); fio("", (13, 6), (13, 8))
    fio("c", (16, 10), (16, 11), (23, 11)); fio("", (16, 11), (16, 12)); fio("", (23, 12), (21, 12), (21, 11)); fio("y", (16, 16), (16, 18))
    poe("U.2", 19, 16, "U", 503, type=401, uDC=5.0); cmd("INNODE", "U.2", 0, "vdd1"); fio("", (19, 18), (21, 18), (21, 12))
    poe("R.4", 38, 14, "R", 503, R=10e3); poe("R.3", 42, 14, "R", 503, R=10e3); poe("U.3", 48, 14, "U", 503, type=401, uDC=5.0)
    fio("v5", (32, 9), (48, 9), (48, 12)); fio("op", (32, 10), (42, 10), (42, 12)); fio("on", (32, 11), (38, 11), (38, 12))
    fio("gnd", (2, 14), (2, 24), (48, 24), (48, 16)); fio("", (13, 12), (13, 24)); fio("", (16, 22), (16, 24))
    fio("", (32, 12), (34, 12), (34, 24)); fio("", (38, 16), (38, 24)); fio("", (42, 16), (42, 24))
    # o PWM da chave e a leitura de volta em ampères
    sinal("SIGNAL.1", 2, 32, "SIGNAL", saida="g_pwm", type=404, amplMAX=1.0, offset=0.0, f=20e3, d=0.5)
    gate("GATE.1", 10, 32, None, "S.1"); fio_c((4, 32), (8, 32))
    mede("VOLT.2", 2, 38, "v_outp", no1="op", no2="gnd"); mede("VOLT.3", 2, 42, "v_outn", no1="on", no2="gnd")
    sinal("SUB.1", 10, 38, "SUB", saida="v_dif"); sinal("GAIN.1", 16, 38, "GAIN", saida="i_medida", r0=1 / 0.082)
    fio_c((4, 38), (8, 38)); fio_c((4, 42), (6, 42), (6, 39), (8, 39)); fio_c((11, 38), (14, 38))
    mede("AMP.1", 54, 6, "i_carga", componente="R.2"); mede("VOLT.1", 54, 10, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.1e-6, tfim=10e-3, amostras=20000)


def _ci_regulador(ident, x, y, rot):
    """Põe o regulador da aba CI e liga os pinos por rótulos."""
    ok(api("editor/ci", {"acao": "inserir", "id": ident, "x": x, "y": y, "folha": "0"}), ident)
    u = els()["U1"]
    assert sorted(t["interno"] for t in u["terminais"]) == sorted(rot), u["terminais"]
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U1", k, rot[t["interno"]])


def _liga(nome, a, b):
    cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)


def ci_7805_fonte():
    """O 7805 (aba CI da paleta) numa fonte linear completa: 12 V eficazes de 60 Hz (o secundário de um transformador, com
    0,5 Ω), uma ponte de diodos, 2200 µF, o 7805 com 0,33 µF na entrada e 0,1 µF na saída (os da folha de dados) e 10 Ω de
    carga (0,5 A); aos 50 ms entram mais 10 Ω (1 A). A ondulação de ~2 a ~4 V da entrada some na saída, que fica em 5 V."""
    # desenhado com fios: o secundário e a ponte à esquerda (o ac1 no meio da coluna da esquerda, o ac2 na da direita),
    # os capacitores no trilho p, o 7805 com o GND no trilho n e a saída com as duas cargas à direita
    p = ci("7805", 30, 6)
    assert p == {"IN": (29, 7), "OUT": (36, 7), "GND": (33, 10)}, p
    poe("U.1", 2, 12, "U", 503, type=402, uMAX=12 * 2 ** 0.5, f=60.0, phase=0.0); poe("R.1", 6, 22, "R", 502, R=0.5)
    poe("D.1", 12, 10, "D", 501); poe("D.3", 12, 16, "D", 501); poe("D.2", 16, 10, "D", 501); poe("D.4", 16, 16, "D", 501)
    fio("ac1", (12, 12), (12, 14)); fio("", (2, 10), (10, 10), (10, 13), (12, 13))
    fio("ac0", (2, 14), (2, 22), (4, 22)); fio("ac2", (16, 12), (16, 14)); fio("", (8, 22), (14, 22), (14, 13), (16, 13))
    poe("C.1", 22, 10, "C", 503, C=2200e-6); poe("C.2", 26, 10, "C", 503, C=0.33e-6)
    poe("C.3", 40, 10, "C", 503, C=0.1e-6); poe("R.2", 44, 10, "R", 503, R=10.0)
    poe("S.1", 48, 10, "S", 503); poe("R.3", 48, 16, "R", 503, R=10.0); fio("x", (48, 12), (48, 14))
    trilho("p", 6, [(12, 8), (16, 8), (22, 8), (26, 8), (29, 7)])
    trilho("o", 7, [(36, 7), (40, 8), (44, 8), (48, 8)])
    trilho("n", 20, [(12, 18), (16, 18), (22, 12), (26, 12), (33, 10), (40, 12), (44, 12), (48, 18)])
    # aos 50 ms entram mais 10 Ω; a potência no 7805: (v_in − v_o) · i_o (o consumo de ~4 mA fica de fora)
    sinal("SIGNAL.1", 2, 28, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=10.0, d=0.5, phase=180.0)
    gate("GATE.1", 10, 28, None, "S.1"); fio_c((4, 28), (8, 28))
    mede("VOLT.1", 2, 34, "v_in", no1="p", no2="n"); mede("VOLT.2", 2, 38, "v_o", no1="o", no2="n")
    mede("AMP.1", 2, 42, "i_1", componente="R.2"); mede("AMP.2", 2, 46, "i_2", componente="R.3")
    sinal("SUB.1", 10, 34, "SUB", saida="v_reg"); sinal("ADD.1", 10, 42, "ADD", saida="i_o"); sinal("MUL.1", 18, 38, "MUL", saida="p_reg")
    fio_c((4, 34), (8, 34)); fio_c((4, 38), (6, 38), (6, 35), (8, 35)); fio_c((4, 42), (8, 42)); fio_c((4, 46), (6, 46), (6, 43), (8, 43))
    fio_c((11, 34), (14, 34), (14, 38), (16, 38)); fio_c((11, 42), (15, 42), (15, 39), (16, 39))
    return dict(dt=1e-6, tfim=0.1, amostras=20000)


def ci_reguladores_simetrica():
    """Uma fonte simétrica com dois reguladores da aba CI: um transformador de 18 + 18 V eficazes com derivação central
    (duas fontes de 60 Hz em fase, com 0,5 Ω cada), uma ponte de diodos que dá os dois trilhos (+ e −, 2200 µF cada) e, em
    cada um, um regulador: o 7815 dá +15 V e o LM337 dá −1,25 V · (1 + 1,3 kΩ / 120 Ω) − 65 µA · 1,3 kΩ ≈ −14,9 V (com 1 µF na
    saída, o da folha). 30 Ω de carga em cada lado (0,5 A). A ondulação de ~2 V dos trilhos some nas duas saídas."""
    # desenhado com fios: três trilhos (p em cima, o terra no meio, n embaixo); a derivação central e a ponte à esquerda,
    # o 7815 entre o p e o terra, o LM337 entre o n e o terra com o divisor do ADJ embaixo
    p1 = ci("7815", 32, 3); p2 = ci("LM337", 32, 27)
    assert p1 == {"IN": (31, 4), "OUT": (38, 4), "GND": (35, 7)}, p1
    assert p2 == {"IN": (31, 28), "OUT": (38, 28), "ADJ": (35, 31)}, p2
    poe("U.1", 2, 10, "U", 503, type=402, uMAX=18 * 2 ** 0.5, f=60.0, phase=0.0)
    poe("U.2", 2, 20, "U", 503, type=402, uMAX=18 * 2 ** 0.5, f=60.0, phase=0.0)
    poe("R.1", 7, 8, "R", 502, R=0.5); poe("R.2", 8, 22, "R", 502, R=0.5)
    fio("a0", (2, 8), (5, 8)); fio("b0", (2, 22), (6, 22)); fio("", (2, 12), (2, 16)); fio("", (2, 16), (2, 18))
    poe("D.1", 12, 6, "D", 501); poe("D.3", 12, 12, "D", 501); poe("D.2", 16, 6, "D", 501); poe("D.4", 16, 26, "D", 501)
    fio("a", (9, 8), (12, 8)); fio("", (12, 8), (12, 10))
    fio("b", (10, 22), (16, 22)); fio("", (16, 8), (16, 22)); fio("", (16, 22), (16, 24))
    poe("C.1", 22, 10, "C", 503, C=2200e-6); poe("C.3", 26, 10, "C", 503, C=0.33e-6)
    poe("C.2", 22, 22, "C", 503, C=2200e-6); poe("C.4", 26, 22, "C", 503, C=1e-6)
    poe("C.5", 42, 10, "C", 503, C=0.1e-6); poe("R.3", 46, 10, "R", 503, R=30.0)
    poe("C.6", 46, 22, "C", 503, C=1e-6); poe("R.6", 50, 22, "R", 503, R=30.0)
    # o LM337: 120 Ω do OUT ao ADJ e 1,3 kΩ do ADJ ao terra
    poe("R.4", 40, 32, "R", 503, R=120.0); poe("R.5", 33, 36, "R", 503, R=1.3e3)
    fio("adj", (35, 31), (35, 34), (40, 34)); fio("", (35, 34), (33, 34)); fio("gnd", (33, 38), (33, 39))
    trilho("p", 4, [(12, 4), (16, 4), (22, 8), (26, 8), (31, 4)])
    trilho("op", 4, [(38, 4), (42, 8), (46, 8)])
    trilho("gnd", 16, [(2, 16), (22, 12), (26, 12), (22, 20), (26, 20), (35, 7), (42, 12), (46, 12), (46, 20), (50, 20)])
    trilho("n", 28, [(12, 14), (16, 28), (22, 24), (26, 24), (31, 28)])
    trilho("on", 28, [(38, 28), (40, 30), (46, 24), (50, 24)])
    mede("VOLT.1", 58, 4, "v_mais", no1="p", no2="gnd"); mede("VOLT.2", 58, 8, "v_menos", no1="n", no2="gnd")
    mede("VOLT.3", 58, 12, "v_o_mais", no1="op", no2="gnd"); mede("VOLT.4", 58, 16, "v_o_menos", no1="on", no2="gnd")
    return dict(dt=1e-6, tfim=0.1, amostras=20000)


def ci_lm317_ajustavel():
    """O LM317 (aba CI da paleta) numa fonte ajustável: 15 V na entrada, R1 = 240 Ω do OUT ao ADJ e R2 = 1,2 kΩ do ADJ ao
    terra: V_o = 1,25 V · (1 + R2/R1) + 50 µA · R2 ≈ 7,56 V. 1 µF na saída, 15 Ω de carga (0,5 A). Aos 10 ms
    entram 2 Ω em paralelo: a carga pede ~4 A e o limite de corrente (~2,3 A) segura a corrente; a tensão cai."""
    # desenhado com fios: a entrada à esquerda, o LM317 com o divisor R1/R2 no ADJ, a saída com a carga e o degrau à direita
    p = ci("LM317", 16, 5)
    assert p == {"IN": (15, 6), "OUT": (22, 6), "ADJ": (19, 9)}, p
    poe("U.1", 2, 10, "U", 503, type=401, uDC=15.0); poe("C.1", 8, 10, "C", 503, C=0.1e-6)
    poe("R.1", 26, 10, "R", 503, R=240.0); poe("R.2", 19, 16, "R", 503, R=1200.0)
    fio("adj", (19, 9), (19, 14)); fio("", (19, 14), (26, 14)); fio("", (26, 12), (26, 14))
    poe("C.3", 30, 10, "C", 503, C=1e-6); poe("R.3", 34, 10, "R", 503, R=15.0)
    poe("S.1", 38, 10, "S", 503); poe("R.4", 38, 16, "R", 503, R=2.0); fio("x", (38, 12), (38, 14))
    trilho("in", 6, [(2, 8), (8, 8), (15, 6)])
    trilho("o", 6, [(22, 6), (26, 8), (30, 8), (34, 8), (38, 8)])
    trilho("gnd", 22, [(2, 12), (8, 12), (19, 18), (30, 12), (34, 12), (38, 18)])
    # aos 10 ms entram 2 Ω em paralelo
    sinal("SIGNAL.1", 2, 28, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.5, phase=180.0)
    gate("GATE.1", 10, 28, None, "S.1"); fio_c((4, 28), (8, 28))
    mede("AMP.1", 2, 34, "i_1", componente="R.3"); mede("AMP.2", 2, 38, "i_2", componente="R.4")
    sinal("ADD.1", 10, 34, "ADD", saida="i_o"); fio_c((4, 34), (8, 34)); fio_c((4, 38), (6, 38), (6, 35), (8, 35))
    mede("VOLT.1", 46, 6, "v_o", no1="o", no2="gnd"); mede("VOLT.2", 46, 10, "v_adj", no1="adj", no2="gnd")
    return dict(dt=1e-6, tfim=0.02, amostras=20000)


def _ci_74(ident, x, y, rot, nome):
    """Põe um 74HC da aba CI e liga os pinos por rótulos (os que não estão em rot ficam sem ligação)."""
    r = ok(api("editor/ci", {"acao": "inserir", "id": ident, "x": x, "y": y, "folha": "0"}), ident)
    u = r["inserido"]
    if u != nome:
        cmd("RENAME", u, nome)
    for k, t in enumerate(els()[nome]["terminais"]):
        if t["interno"] in rot:
            cmd("INNODE", nome, k, rot[t["interno"]])


def ci_74hc_logica():
    """Três 74HC da aba CI juntos (5 V): o 74HC14 oscila (10 kΩ da saída à entrada e 10 nF da entrada ao GND; o
    capacitor vai e volta entre os limiares, ~11 kHz), o 74HC74 divide por 2 (o QN no D: o Q troca a cada subida) e dá
    duas fases opostas com 50 % cada, e o 74HC08 só as deixa passar com o ENABLE em 1 (a partir de 1 ms). As entradas que
    sobram vão ao GND (no CMOS nenhuma entrada fica solta); o PRE e o CLR, ao VCC."""
    # desenhado com fios: o oscilador em cima do 74HC14 (10 kΩ e 10 nF no 1A), o relógio descendo pela esquerda até o
    # 1CLK do 74HC74, o QN de volta no D, as duas fases até o 74HC08 e as cargas das saídas; o VCC, o GND e as entradas
    # presas pelo rótulo, como se desenha um esquema de lógica
    p1 = ci("74HC14", 8, 8, {"VCC": "vcc", "GND": "gnd", "2A": "gnd", "3A": "gnd", "4A": "gnd", "5A": "gnd", "6A": "gnd"})
    p2 = ci("74HC74", 26, 8, {"VCC": "vcc", "GND": "gnd", "1PRE": "vcc", "1CLR": "vcc", "2D": "gnd", "2CLK": "gnd", "2PRE": "vcc", "2CLR": "vcc"})
    p3 = ci("74HC08", 46, 8, {"VCC": "vcc", "GND": "gnd", "1B": "en", "2B": "en", "3A": "gnd", "3B": "gnd", "4A": "gnd", "4B": "gnd"})
    assert (p1["1A"], p1["1Y"]) == ((7, 9), (7, 10)), p1
    assert (p2["1D"], p2["1CLK"], p2["1Q"], p2["1QN"]) == ((25, 10), (25, 11), (25, 13), (25, 14)), p2
    assert (p3["1A"], p3["1Y"], p3["2A"], p3["2Y"]) == ((45, 9), (45, 11), (45, 12), (45, 14)), p3
    poe("R.1", 4, 4, "R", 502, R=10e3); poe("C.1", 8, 4, "C", 502, C=10e-9)
    fio("osc", (7, 9), (6, 9), (6, 4)); fio("gnd", (10, 4), (10, 3))
    fio("clk", (7, 10), (2, 10), (2, 4)); fio("", (2, 10), (2, 20), (22, 20), (22, 11), (25, 11))
    fio("fqn", (25, 14), (20, 14), (20, 10), (25, 10)); fio("", (20, 14), (20, 24), (41, 24), (41, 12), (45, 12))
    fio("fq", (25, 13), (24, 13), (24, 22), (34, 22)); fio("", (34, 22), (39, 22), (39, 9), (45, 9))
    poe("R.4", 34, 28, "R", 503, R=100e3); fio("", (34, 22), (34, 26)); fio("gnd", (34, 30), (34, 31))
    poe("R.2", 56, 22, "R", 503, R=1e3); poe("R.3", 60, 22, "R", 503, R=1e3)
    fio("fa", (45, 11), (43, 11), (43, 18), (56, 18), (56, 20)); fio("fb", (45, 14), (44, 14), (44, 16), (60, 16), (60, 20))
    fio("gnd", (56, 24), (56, 25)); fio("gnd", (60, 24), (60, 25))
    poe("U.1", 66, 10, "U", 503, type=401, uDC=5.0); fio("vcc", (66, 8), (66, 7)); fio("gnd", (66, 12), (66, 13))
    # o ENABLE: uma fonte de 0/5 V controlada, em 1 a partir de 1 ms
    poe("U.2", 66, 20, "U", 503); fio("en", (66, 18), (66, 17)); fio("gnd", (66, 22), (66, 23))
    sinal("SIGNAL.1", 2, 32, "SIGNAL", saida="u_en", type=404, amplMAX=5.0, offset=0.0, f=125.0, d=0.5, phase=45.0)
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_en"}), "U.2")
    mede("VOLT.1", 74, 4, "v_osc", no1="osc", no2="gnd"); mede("VOLT.2", 74, 8, "v_clk", no1="clk", no2="gnd")
    mede("VOLT.3", 74, 12, "v_q", no1="fq", no2="gnd"); mede("VOLT.4", 74, 16, "v_en", no1="en", no2="gnd")
    mede("VOLT.5", 74, 20, "v_fa", no1="fa", no2="gnd"); mede("VOLT.6", 74, 24, "v_fb", no1="fb", no2="gnd")
    return dict(dt=0.1e-6, tfim=4e-3, amostras=20000)


def ci_tlp250_igbt():
    """O TLP250 (aba CI da paleta) acionando um IGBT: um chopper de 100 V a 10 kHz numa carga RL (10 Ω e 1 mH, com diodo de
    roda livre). O lado do microcontrolador (um PWM de 0/5 V com d = 0,6 e 330 Ω no LED: ~10 mA) tem o terra próprio, só
    ligado ao da potência pelo isolamento do chip; a saída tem uma fonte isolada de 15 V sobre o emissor. A porta: 10 Ω e
    10 nF (o IGBT conduz com a porta acima de 7 V)."""
    # desenhado com fios: o lado do microcontrolador à esquerda (com o seu terra k), o TLP250 no meio, a porta e o chopper
    # à direita sobre o terra da potência; o 15 V isolado no VCC pelo rótulo
    p = ci("TLP250", 10, 9, {"VCC": "vcc"})
    assert p == {"A": (9, 10), "K": (9, 12), "VCC": (16, 10), "VO": (16, 11), "GND": (16, 12)}, p
    poe("U.2", 2, 12, "U", 503); poe("R.2", 6, 10, "R", 502, R=330.0)
    fio("p", (2, 10), (4, 10)); fio("a", (8, 10), (9, 10)); fio("k", (2, 14), (2, 16), (7, 16), (7, 12), (9, 12))
    poe("R.3", 20, 11, "R", 502, R=10.0); poe("C.1", 24, 13, "C", 503, C=10e-9)
    fio("vo", (16, 11), (18, 11)); fio("g", (22, 11), (24, 11)); fio("", (16, 12), (17, 12))
    poe("U.3", 28, 14, "U", 503, type=401, uDC=15.0); cmd("INNODE", "U.3", 0, "vcc")
    poe("U.1", 34, 12, "U", 503, type=401, uDC=100.0); poe("R.1", 40, 6, "R", 503, R=10.0); poe("L.1", 40, 11, "L", 503, L=1e-3)
    poe("D.1", 44, 8, "D", 501); poe("IGBT.1", 40, 16, "IGBT", 503)
    fio("x", (40, 8), (40, 9)); fio("c", (40, 13), (40, 14)); fio("", (44, 10), (44, 13), (40, 13))
    trilho("vdc", 4, [(34, 10), (40, 4), (44, 6)])
    trilho("gnd", 20, [(17, 12), (24, 15), (28, 16), (34, 14), (40, 18)])
    # o IGBT conduz com a porta acima de 7 V
    sinal("SIGNAL.1", 2, 34, "SIGNAL", saida="u_pwm", type=404, amplMAX=5.0, offset=0.0, f=10e3, d=0.6)
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_pwm"}), "U.2")
    mede("VOLT.2", 2, 26, "v_ge", no1="g", no2="gnd")
    sinal("SIGNAL.2", 2, 30, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=7.0, f=50.0)
    sinal("GT.1", 10, 26, "GT", saida="g_igbt"); gate("GATE.1", 16, 26, None, "IGBT.1")
    fio_c((4, 26), (8, 26)); fio_c((4, 30), (6, 30), (6, 27), (8, 27)); fio_c((11, 26), (14, 26))
    mede("VOLT.1", 52, 4, "v_pwm", no1="p", no2="k"); mede("VOLT.3", 52, 8, "v_ce", no1="c", no2="gnd")
    mede("AMP.1", 52, 12, "i_carga", componente="L.1")
    return dict(dt=0.05e-6, tfim=6e-3, amostras=20000)


def ci_tl494_buck():
    """O TL494 (aba CI da paleta) na fonte da folha de dados: um buck de 32 V para 5 V / 10 A em 20 kHz (L 150 µH; C
    220 µF com 0,074 Ω de ESR). As duas saídas em paralelo (OUTPUT CTRL no GND), em emissor comum, puxam a base do PNP da
    chave (270 Ω até os coletores, 100 Ω ao 32 V): a chave conduz com mais de 2 V entre o 32 V e a base (o papel do PNP e
    do NPN de potência). O oscilador: CT 1 nF e RT 62 kΩ (1,2/(RT·CT) ≈ 19 kHz). O amplificador 1 regula a tensão: 5,1 kΩ /
    5,1 kΩ da saída no 1IN+ e do REF (2,5 V) por 510 Ω no 1IN−, com 51 kΩ do FEEDBACK ao 1IN− (ganho de ~17). O
    amplificador 2 limita a corrente: 0,1 Ω em série com a carga no 2IN+ e 1 V no 2IN− (o REF por 4 kΩ / 1 kΩ): ~10 A. A
    partida suave no DTC: 2,2 µF e 10 kΩ do REF ao DTC, 1 kΩ ao GND (0,45 V no fim, ~81% de pulso no máximo). Aos 15 ms uma
    sobrecarga (mais 0,5 Ω em paralelo, que pediria 20 A) e o amplificador 2 assume: a corrente fica em ~10 A."""
    # desenhado com fios: a potência em cima (o trilho o no alto, o terra embaixo, o shunt R.4 no fim); o TL494 embaixo à
    # direita, com os pinos da esquerda saindo em escada (1IN+, 1IN−, FB e DTC sobem às suas redes; o 2IN+ recebe o fio do
    # shunt; o 2IN− desce); o REF, o VCC e os terras do controle pelos rótulos, como os símbolos do esquema
    p = ci("TL494", 60, 46, {"VCC": "vin", "REF": "ref", "OUTCTRL": "gnd", "E1": "gnd", "E2": "gnd", "GND": "gnd"})
    assert (p["1IN+"], p["2IN-"], p["C1"], p["C2"], p["CT"], p["RT"]) == ((59, 47), (59, 52), (70, 49), (70, 51), (62, 54), (65, 54)), p
    # a potência
    poe("U.1", 2, 10, "U", 503, type=401, uDC=32.0); poe("S.1", 6, 4, "S", 502); poe("D.1", 10, 10, "D", 501)
    poe("L.1", 14, 4, "L", 502, L=150e-6)
    fio("vin", (2, 8), (2, 4), (4, 4)); fio("sw", (8, 4), (10, 4)); fio("", (10, 4), (12, 4)); fio("", (10, 4), (10, 8))
    poe("C.1", 20, 8, "C", 503, C=220e-6); poe("R.1", 20, 14, "R", 503, R=0.074); fio("ce", (20, 10), (20, 12))
    poe("R.2", 26, 8, "R", 503, R=0.5); poe("S.2", 30, 8, "S", 503); poe("R.3", 30, 14, "R", 503, R=0.5); fio("x", (30, 10), (30, 12))
    poe("R.4", 34, 20, "R", 503, R=0.1)
    fio("s", (26, 10), (26, 18)); fio("", (26, 18), (30, 18)); fio("", (30, 16), (30, 18)); fio("", (30, 18), (34, 18))
    fio("", (26, 18), (26, 51), (59, 51))
    # 1IN+: o divisor do V_o (R.5 do trilho o, R.6 ao terra)
    poe("R.5", 56, 34, "R", 503, R=5.1e3); poe("R.6", 58, 42, "R", 503, R=5.1e3)
    fio("p1", (59, 47), (56, 47), (56, 40)); fio("", (56, 40), (56, 36)); fio("", (56, 40), (58, 40)); fio("gnd", (58, 44), (58, 45))
    # 1IN−: a referência de 2,5 V (R.7/R.8) pelo R.9, e o R.10 do FB
    poe("R.9", 50, 36, "R", 503, R=510.0); poe("R.8", 50, 30, "R", 501, R=5.1e3); poe("R.7", 53, 35, "R", 501, R=5.1e3)
    fio("m1", (59, 48), (50, 48), (50, 42)); fio("", (50, 42), (50, 38))
    fio("r25", (50, 34), (50, 33)); fio("", (50, 33), (50, 32)); fio("", (50, 33), (53, 33)); fio("ref", (53, 37), (53, 38))
    poe("R.10", 47, 42, "R", 502, R=51e3); fio("fb", (59, 49), (44, 49), (44, 42), (45, 42)); fio("", (49, 42), (50, 42))
    # DTC: a partida suave (C.3 e R.14 do REF, R.15 ao terra)
    poe("R.15", 38, 30, "R", 501, R=1e3); poe("C.3", 34, 40, "C", 501, C=2.2e-6); poe("R.14", 30, 40, "R", 501, R=10e3)
    fio("dtc", (59, 50), (38, 50), (38, 38)); fio("", (38, 38), (38, 32)); fio("", (38, 38), (34, 38)); fio("", (34, 38), (30, 38))
    trilho("ref", 44, [(30, 42), (34, 42)])
    # 2IN−: o limite de corrente (R.11 do REF, R.12 ao terra); o oscilador (CT e RT) embaixo do CI
    poe("R.12", 56, 58, "R", 503, R=1e3); poe("R.11", 52, 58, "R", 501, R=4e3)
    fio("il", (59, 52), (56, 52), (56, 56)); fio("", (56, 56), (52, 56)); fio("ref", (52, 60), (52, 61))
    poe("C.2", 62, 57, "C", 503, C=1e-9); poe("R.13", 66, 57, "R", 503, R=62e3)
    fio("ct", (62, 54), (62, 55)); fio("rt", (65, 54), (65, 55), (66, 55))
    # à direita: os coletores do CI na base do PNP (100 Ω ao 32 V, 270 Ω até os coletores)
    poe("R.16", 79, 44, "R", 503, R=100.0); poe("R.17", 79, 50, "R", 503, R=270.0)
    fio("vin", (79, 42), (79, 41)); fio("b", (79, 46), (79, 48))
    fio("cq", (70, 49), (75, 49), (75, 51)); fio("", (70, 51), (75, 51)); fio("", (75, 51), (75, 54), (79, 54), (79, 52))
    trilho("o", 2, [(16, 4), (20, 6), (26, 6), (30, 6), (56, 32)])
    trilho("gnd", 24, [(2, 12), (10, 12), (20, 16), (34, 22), (38, 28), (50, 28)])
    trilho("gnd", 62, [(56, 60), (62, 59), (66, 59)])
    # o acionamento: mais de 2 V entre o 32 V e a base liga a chave; a sobrecarga a partir dos 15 ms
    mede("VOLT.1", 2, 70, "v_b", no1="vin", no2="b")
    sinal("SIGNAL.1", 2, 74, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=2.0, f=50.0)
    sinal("GT.1", 10, 70, "GT", saida="g_s"); gate("GATE.1", 16, 70, None, "S.1")
    fio_c((4, 70), (8, 70)); fio_c((4, 74), (6, 74), (6, 71), (8, 71)); fio_c((11, 70), (14, 70))
    sinal("SIGNAL.2", 2, 80, "SIGNAL", saida="sobre", type=404, amplMAX=1.0, offset=0.0, f=20.0, d=0.5, phase=108.0)
    gate("GATE.2", 10, 80, None, "S.2"); fio_c((4, 80), (8, 80))
    mede("VOLT.2", 88, 4, "v_o", no1="o", no2="gnd"); mede("AMP.1", 88, 8, "i_L", componente="L.1")
    mede("AMP.2", 88, 12, "i_carga", componente="R.4")
    mede("VOLT.3", 88, 16, "v_fb", no1="fb", no2="gnd"); mede("VOLT.4", 88, 20, "v_dtc", no1="dtc", no2="gnd")
    mede("VOLT.5", 88, 24, "v_ct", no1="ct", no2="gnd")
    for canal, sinal_, comp in (("v_b", "+", "R.16"), ("v_b", "-", "R.16"), ("v_o", "+", "R.2"), ("v_o", "-", "R.6"),
                                ("v_fb", "+", "R.10"), ("v_fb", "-", "R.6"), ("v_dtc", "+", "R.15"), ("v_dtc", "-", "R.15"),
                                ("v_ct", "+", "C.2"), ("v_ct", "-", "C.2")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.2e-6, tfim=0.03, amostras=15000)


def ci_lm2596_buck():
    """O LM2596-ADJ (aba CI da paleta) nas condições da resposta a degrau de carga da folha de dados: 20 V para 5 V,
    L 33 µH, C 220 µF com 50 mΩ de ESR, diodo Schottky. A saída programada por R1 = 1 kΩ (FB ao GND) e R2 = 3,09 kΩ (da
    saída ao FB): V_o = 1,23·(1 + 3,09/1) ≈ 5,03 V. O ON/OFF vem de um sinal lógico de 5 V: desligado até 1 ms, depois
    em 0 V (ligado). A carga: 10 Ω (0,5 A) e, aos 6 ms, mais 3,33 Ω em paralelo (2 A)."""
    # desenhado com fios: a entrada e o ON/OFF à esquerda do LM2596, o diodo e o indutor no OUTPUT, o filtro e as cargas no
    # trilho o; o divisor do FB à direita, com o fio do FB passando por baixo
    p = ci("LM2596-ADJ", 10, 8)
    assert p == {"VIN": (9, 9), "ONOFF": (9, 10), "OUTPUT": (16, 9), "FB": (16, 10), "GND": (13, 12)}, p
    poe("U.1", 2, 12, "U", 503, type=401, uDC=20.0); poe("U.2", 6, 14, "U", 503)
    fio("vin", (2, 10), (2, 9), (9, 9)); fio("on", (9, 10), (6, 10), (6, 12))
    poe("D.1", 19, 13, "D", 501, uF=0.4, rON=0.03); poe("L.1", 23, 9, "L", 502, L=33e-6)
    fio("sw", (16, 9), (19, 9)); fio("", (19, 9), (21, 9)); fio("", (19, 9), (19, 11))
    poe("C.1", 28, 13, "C", 503, C=220e-6); poe("R.1", 28, 19, "R", 503, R=0.05); fio("ce", (28, 15), (28, 17))
    poe("R.2", 32, 13, "R", 503, R=10.0); poe("S.1", 36, 13, "S", 503); poe("R.3", 36, 19, "R", 503, R=10.0 / 3)
    fio("x", (36, 15), (36, 17))
    poe("R.4", 44, 13, "R", 503, R=3.09e3); poe("R.5", 44, 26, "R", 503, R=1e3)
    fio("fb", (16, 10), (17, 10), (17, 24), (44, 24)); fio("", (44, 15), (44, 24)); fio("gnd", (44, 28), (44, 29))
    trilho("o", 9, [(25, 9), (28, 11), (32, 11), (36, 11), (44, 11)])
    trilho("gnd", 22, [(2, 14), (6, 16), (13, 12), (19, 15), (28, 21), (32, 15), (36, 21)])
    # o ON/OFF: em 0 V (ligado) a partir de 1 ms; o degrau de carga aos 6 ms
    sinal("SIGNAL.1", 2, 32, "SIGNAL", saida="liga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.95, phase=18.0)
    sinal("NOT.1", 8, 32, "NOT", saida="desliga"); sinal("GAIN.1", 14, 32, "GAIN", saida="u_on", r0=5.0)
    fio_c((4, 32), (6, 32)); fio_c((9, 32), (12, 32))
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_on"}), "U.2")
    sinal("SIGNAL.2", 2, 36, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.2, phase=108.0)
    gate("GATE.1", 10, 36, None, "S.1"); fio_c((4, 36), (8, 36))
    mede("VOLT.1", 52, 4, "v_o", no1="o", no2="gnd"); mede("AMP.1", 52, 8, "i_L", componente="L.1")
    mede("VOLT.2", 52, 12, "v_sw", no1="sw", no2="gnd"); mede("VOLT.3", 52, 16, "v_on", no1="on", no2="gnd")
    for canal, sinal_, comp in (("v_o", "+", "R.2"), ("v_o", "-", "R.2"), ("v_sw", "+", "D.1"), ("v_sw", "-", "D.1"),
                                ("v_on", "+", "U.2"), ("v_on", "-", "U.2")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.05e-6, tfim=0.01, amostras=20000)


def ci_tca785_ponte():
    """O TCA785 (aba CI da paleta) disparando uma ponte monofásica de quatro tiristores: 127 V, 60 Hz, carga RL (10 Ω e
    100 mH). O chip se sincroniza com a rede por 1 MΩ no VSYNC; R9 = 60,4 kΩ e C10 = 47 nF dão uma rampa de ~1200 V/s (de
    0,2 a ~10 V em cada meia onda): V11 = 3,5 V dispara em ~2,8 ms, α ≈ 61°. Q2 dispara T1 e T2 (meia onda positiva), Q1
    dispara T3 e T4 (negativa); 150 pF no C12 dão pulsos de ~120 µs. Cada porta é um resistor de 200 Ω (a corrente de
    porta); o tiristor conduz com a tensão dele acima de 1 V. Com a corrente contínua na carga: V_dc = 0,9·127·cos α ≈ 56 V.
    O V11 vem do CONST v11_ref (uma fonte comandada por ele), que é um controle ao vivo (o .controle.json do exemplo, a tabela
    Ao vivo do painel Controle): com um limite de velocidade no ⚙, gire o botão de 0 a 10 V com a rodada andando e o
    disparo anda junto (o potenciômetro do V11 da bancada; pedido de Marcelo, 19/12/2026)."""
    # desenhado com fios: a rede e a ponte de tiristores à esquerda, a carga RL entre o p e o neg; o TCA785 à direita com
    # cada pino da esquerda descendo numa coluna (V11, I, C12), o R9 e o C10 embaixo e os disparos Q2 e Q1 à direita; o VS
    # pelo rótulo e os pinos sem uso com o rótulo deles
    p = ci("TCA785", 32, 10, {"VS": "vs", "L": "l", "Q1N": "q1n", "Q2N": "q2n", "QU": "qu", "QZ": "qz", "VREF": "vref"})
    assert (p["VSYNC"], p["V11"], p["I"], p["C12"], p["Q2"], p["Q1"], p["R9"], p["C10"], p["GND"]) == (
        (31, 11), (31, 12), (31, 13), (31, 15), (42, 11), (42, 12), (34, 18), (36, 18), (39, 18)), p
    poe("U.1", 2, 12, "U", 503, type=402, uMAX=179.6, f=60.0, phase=0.0)
    poe("THYR.1", 10, 8, "THYR", 501); poe("THYR.4", 10, 14, "THYR", 501); poe("THYR.3", 14, 8, "THYR", 501); poe("THYR.2", 14, 14, "THYR", 501)
    fio("a", (2, 10), (4, 10)); fio("", (4, 10), (4, 11), (10, 11)); fio("", (10, 10), (10, 12)); fio("n", (14, 10), (14, 12)); fio("", (12, 11), (14, 11))
    poe("R.1", 20, 8, "R", 503, R=10.0); poe("L.1", 20, 14, "L", 503, L=0.1); fio("y", (20, 10), (20, 12))
    trilho("p", 4, [(10, 6), (14, 6), (20, 6)])
    trilho("neg", 18, [(10, 16), (14, 16), (20, 16)])
    # a sincronia (1 MΩ da rede), o V11 de 3,5 V, o inibir com 10 kΩ do VS, os pulsos no C12 e a rampa no R9/C10
    poe("R.2", 27, 11, "R", 502, R=1e6); fio("", (4, 10), (4, 2), (23, 2), (23, 11), (25, 11)); fio("s", (29, 11), (31, 11))
    poe("U.3", 24, 28, "U", 503); fio("v11", (31, 12), (24, 12), (24, 26))
    sinal("CONST.2", 20, 28, "CONST", saida="v11_ref", const=3.5)          # o V11: o botão ao vivo (3,5 V para começar)
    ok(api("editor/fonte_sinal", {"nome": "U.3", "sinal": "v11_ref"}), "U.3")
    poe("R.4", 28, 17, "R", 503, R=10e3); poe("U.2", 28, 24, "U", 503, type=401, uDC=15.0)
    fio("inh", (31, 13), (28, 13), (28, 15)); fio("vs", (28, 19), (28, 22))
    poe("C.2", 31, 28, "C", 503, C=150e-12); fio("c12", (31, 15), (30, 15), (30, 24), (31, 24), (31, 26))
    poe("R.3", 34, 22, "R", 503, R=60.4e3); poe("C.1", 37, 22, "C", 503, C=47e-9)
    fio("r9", (34, 18), (34, 20)); fio("c10", (36, 18), (36, 19), (37, 19), (37, 20))
    poe("R.5", 48, 22, "R", 503, R=200.0); poe("R.6", 45, 22, "R", 503, R=200.0)
    fio("q2", (42, 11), (48, 11), (48, 20)); fio("q1", (42, 12), (45, 12), (45, 20))
    trilho("n", 32, [(2, 14), (12, 11), (24, 30), (28, 26), (31, 30), (34, 24), (37, 24), (39, 18), (45, 24), (48, 24)])
    # a porta do tiristor: na prática o pulso do Q2/Q1 vai direto à porta; no simulador a porta é um sinal de controle,
    # então o medidor, o comparador e o G fazem o papel dela: o tiristor dispara com a tensão do resistor de porta acima
    # de V_GT = 1 V (a constante "v_gt", a tensão de disparo da porta do datasheet). Q2 dispara T1 e T2, Q1 dispara T3 e T4
    mede("VOLT.4", 2, 40, "v_q2", no1="q2", no2="n")
    sinal("CONST.1", 2, 44, "CONST", saida="v_gt", const=1.0)
    mede("VOLT.5", 2, 48, "v_q1", no1="q1", no2="n")
    sinal("GT.1", 10, 40, "GT", saida="g_pos"); sinal("GT.2", 10, 48, "GT", saida="g_neg")
    fio_c((4, 40), (8, 40)); fio_c((4, 48), (8, 48)); fio_c((4, 44), (6, 44)); fio_c((6, 44), (6, 41), (8, 41)); fio_c((6, 44), (6, 49), (8, 49))
    # (a bifurcação longe da saída do comparador: o nome escrito nela não encosta na etiqueta do scope da saída)
    gate("GATE.1", 21, 40, None, "THYR.1"); gate("GATE.2", 21, 43, None, "THYR.2")
    gate("GATE.3", 21, 48, None, "THYR.3"); gate("GATE.4", 21, 51, None, "THYR.4")
    fio_c((11, 40), (19, 40)); fio_c((14, 40), (14, 43), (19, 43)); fio_c((11, 48), (19, 48)); fio_c((14, 48), (14, 51), (19, 51))
    mede("VOLT.1", 56, 4, "v_ac", no1="a", no2="n"); mede("VOLT.2", 56, 8, "v_dc", no1="p", no2="neg")
    mede("AMP.1", 56, 12, "i_dc", componente="L.1"); mede("VOLT.3", 56, 16, "v_rampa", no1="c10", no2="n")
    return dict(dt=1e-6, tfim=0.08, amostras=16000)


def ci_moc_triac():
    """O MOC3021 e o MOC3041 (aba CI da paleta) acionando dois TRIACs de potência na rede de 127 V, 60 Hz, cada um com uma
    carga de 50 Ω. O lado do microcontrolador (5 V por 220 Ω em cada LED: ~17 mA, acima dos 15 mA garantidos) tem o
    terra próprio; o sinal liga aos 4,2 ms, no pico da rede. O MOC3021 dispara na hora (a corrente da carga pula para
    ~3,6 A); o MOC3041 espera a próxima passagem por zero (8,3 ms) e liga sem degrau. Cada TRIAC de potência: dois
    tiristores em antiparalelo; 180 Ω entre o MT2 dele e o do MOC (a corrente de porta) e 47 Ω no lugar da porta: ele
    conduz com mais de 30 mA (1,4 V nos 47 Ω)."""
    # desenhado com fios: a rede em cima (ac) e embaixo (n), cada canal com a carga, o TRIAC (dois tiristores) e o MOC
    # embaixo dele, a porta (180 Ω e 47 Ω) à direita; o lado do microcontrolador nos trilhos p e k, mais abaixo
    poe("U.1", 2, 12, "U", 503, type=402, uMAX=179.6, f=60.0, phase=0.0)
    poe("U.2", 2, 36, "U", 503)
    sinal("SIGNAL.1", 2, 46, "SIGNAL", saida="sq", type=404, amplMAX=5.0, offset=0.0, f=1.0, d=0.5)
    sinal("DELAY.1", 10, 46, "DELAY", saida="u_led", T=4.2e-3); fio_c((4, 46), (8, 46))
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_led"}), "U.2")
    for j, (ident, X) in enumerate((("MOC3021", 8), ("MOC3041", 36)), start=1):
        p = ci(ident, X + 9, 23)
        assert p == {"A": (X + 8, 24), "K": (X + 8, 26), "MT2": (X + 15, 24), "MT1": (X + 15, 26)}, p
        poe(f"R.{j}", X, 8, "R", 503, R=50.0)
        poe(f"THYR.{2 * j - 1}", X, 16, "THYR", 503); poe(f"THYR.{2 * j}", X + 4, 16, "THYR", 501)
        fio(f"m{j}", (X, 10), (X, 12)); fio("", (X, 12), (X, 14)); fio("", (X, 12), (X + 4, 12)); fio("", (X + 4, 12), (X + 4, 14))
        fio("", (X + 4, 12), (X + 18, 12), (X + 18, 13))
        poe(f"R.{2 + j}", X + 18, 15, "R", 503, R=180.0); fio(f"o{j}", (X + 18, 17), (X + 18, 24), (X + 15, 24))
        poe(f"R.{4 + j}", X + 20, 23, "R", 503, R=47.0); fio(f"g{j}", (X + 15, 26), (X + 20, 26), (X + 20, 25))
        poe(f"R.{6 + j}", X + 6, 28, "R", 503, R=220.0); fio(f"a{j}", (X + 8, 24), (X + 6, 24), (X + 6, 26))
        # a porta do TRIAC (no simulador, um sinal de controle: o medidor, os comparadores e o G fazem o papel dela): ele
        # conduz com mais de 1,4 V nos 47 Ω, nos dois sentidos (as constantes "v_gt" e "mv_gt": +1,4 V e −1,4 V)
        num = ident[3:]
        Y = 52 + 14 * (j - 1)
        mede(f"VOLT.{j}", 2, Y, f"v_g{j}", no1=f"g{j}", no2="n")
        sinal(f"CONST.{2 * j - 1}", 2, Y + 2, "CONST", saida=f"v_gt{j}", const=1.4)
        sinal(f"CONST.{2 * j}", 2, Y + 5, "CONST", saida=f"mv_gt{j}", const=-1.4)
        # (espaçado: cada saída que vai para o scope tem a etiqueta dela logo à direita, e os nomes das bifurcações e das
        # entradas ficam fora dela)
        sinal(f"GT.{2 * j - 1}", 13, Y, "GT", saida=f"gp{j}"); sinal(f"GT.{2 * j}", 13, Y + 5, "GT", saida=f"gn{j}")
        sinal(f"OR.{j}", 21, Y + 2, "OR", saida=f"g_triac{j}")
        gate(f"GATE.{2 * j - 1}", 34, Y + 2, None, f"THYR.{2 * j - 1}"); gate(f"GATE.{2 * j}", 34, Y + 5, None, f"THYR.{2 * j}")
        fio_c((4, Y), (11, Y)); fio_c((7, Y), (7, Y + 6), (11, Y + 6))
        fio_c((4, Y + 2), (9, Y + 2), (9, Y + 1), (11, Y + 1)); fio_c((4, Y + 5), (11, Y + 5))
        fio_c((14, Y), (17, Y), (17, Y + 2), (19, Y + 2)); fio_c((14, Y + 5), (18, Y + 5), (18, Y + 3), (19, Y + 3))
        fio_c((22, Y + 2), (32, Y + 2)); fio_c((26, Y + 2), (26, Y + 5), (32, Y + 5))
        mede(f"AMP.{j}", 64, 4 + 4 * (j - 1), f"i_{num}", componente=f"R.{j}")
    trilho("ac", 4, [(2, 10), (8, 6), (36, 6)])
    trilho("n", 20, [(2, 14), (8, 18), (12, 18), (28, 21), (36, 18), (40, 18), (56, 21)])
    trilho("p", 32, [(2, 34), (14, 30), (42, 30)])
    trilho("k", 40, [(2, 38), (16, 26), (44, 26)])
    mede("VOLT.3", 64, 12, "v_ac", no1="ac", no2="n"); mede("VOLT.4", 64, 16, "v_led", no1="p", no2="k")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def chave_botao_led():
    """As peças que se mexem com a simulação andando (aba Interativos): a chave SW1 E o botão BT1 (um 74HC08) acendem o LED1, e o
    potenciômetro U1 muda o brilho do LED2. Para brincar no Run: a chave abre e fecha com um clique, o botão vale enquanto se
    segura. 10 kΩ de cada entrada ao GND (no CMOS nenhuma entrada fica solta); 330 Ω em série com cada LED."""
    # desenhado com fios: os 5 V numa coluna à esquerda, que alimenta a chave, o botão e o potenciômetro; a porta no meio e
    # os LEDs à direita; o VCC e o GND do CI e as entradas que sobram pelo rótulo, como se desenha um esquema de lógica
    sw = ci("CHAVE", 8, 4); bt = ci("BOTAO", 8, 12); pot = ci("POT", 8, 26)
    p = ci("74HC08", 28, 8, {"VCC": "vcc", "GND": "gnd", "2A": "gnd", "2B": "gnd", "3A": "gnd", "3B": "gnd", "4A": "gnd", "4B": "gnd"})
    l1 = ci("LED", 45, 17); l2 = ci("LED", 45, 23)
    assert (sw["1"], sw["2"], bt["1"], bt["2"]) == ((7, 5), (12, 5), (7, 13), (12, 13)), (sw, bt)
    assert (pot["A"], pot["W"], pot["B"]) == ((7, 28), (10, 25), (12, 28)), pot
    assert (p["1A"], p["1B"], p["1Y"]) == ((27, 9), (27, 10), (27, 11)), p
    assert (l1["A"], l1["K"], l2["A"], l2["K"]) == ((44, 18), (49, 18), (44, 24), (49, 24)), (l1, l2)
    ok(api("editor/pot", {"nome": "U1", "folha": "0", "R": 1e3, "pos": 50}), "U1")
    ok(api("editor/peca", {"nome": "LED1", "folha": "0", "cor": "verde"}), "LED1")
    poe("U.1", 3, 32, "U", 503, type=401, uDC=5.0)
    poe("R.1", 18, 7, "R", 503, R=10e3); poe("R.2", 18, 15, "R", 503, R=10e3)
    poe("R.3", 38, 18, "R", 502, R=330.0); poe("R.4", 38, 24, "R", 502, R=330.0)
    fio("vcc", (3, 5), (7, 5)); fio("", (3, 5), (3, 13)); fio("", (3, 13), (7, 13)); fio("", (3, 13), (3, 28))
    fio("", (3, 28), (7, 28)); fio("", (3, 28), (3, 30)); fio("gnd", (3, 34), (3, 35))
    fio("a", (12, 5), (18, 5)); fio("", (18, 5), (22, 5), (22, 9), (27, 9)); fio("gnd", (18, 9), (18, 10))
    fio("b", (12, 13), (18, 13)); fio("", (18, 13), (23, 13), (23, 10), (27, 10)); fio("gnd", (18, 17), (18, 18))
    # (o fio da saída começa embaixo: a etiqueta do medidor fica no canto dele, fora dos pinos do CI)
    fio("y", (25, 18), (36, 18)); fio("", (25, 18), (25, 11), (27, 11)); fio("k1", (40, 18), (44, 18)); fio("gnd", (49, 18), (51, 18), (51, 19))
    fio("w", (10, 25), (10, 24), (36, 24)); fio("k2", (40, 24), (44, 24)); fio("gnd", (49, 24), (51, 24), (51, 25))
    fio("gnd", (12, 28), (14, 28), (14, 29))
    mede("VOLT.1", 58, 4, "v_a", no1="a", no2="gnd"); mede("VOLT.2", 58, 8, "v_b", no1="b", no2="gnd")
    mede("VOLT.3", 58, 12, "v_y", no1="y", no2="gnd"); mede("VOLT.4", 58, 16, "v_w", no1="w", no2="gnd")
    mede("AMP.1", 58, 20, "i_led1", componente="R.3"); mede("AMP.2", 58, 24, "i_led2", componente="R.4")
    return dict(dt=1e-4, tfim=2.0, amostras=20000)       # nada rápido aqui: com 100 µs o Run anda em tempo real


MONTA = {"buck": buck, "buck_degrau": buck_degrau, "buck_pi_blocos": buck_pi_blocos, "buck_compensador": buck_compensador, "buck_termico": buck_termico, "boost": boost, "buck_boost": buck_boost, "retificador_trifasico": retificador, "inversor_ponte_completa": inversor,
         "inversor_trifasico": inversor_trifasico, "inversor_meia_ponte": inversor_meia_ponte, "ponte_h_cc": ponte_h_cc,
         "retificador_monofasico": retificador_monofasico, "retificador_trifasico_controlado": retificador_controlado,
         "motor_cc": motor_cc, "motor_cc_blocos": motor_cc_blocos, "pmsm": pmsm, "inversor_svm": inversor_svm, "555_astavel": ci_555_astavel, "sg3525_buck": ci_sg3525_buck, "pc817_isolado": ci_pc817_isolado, "tl431_shunt": ci_tl431_shunt, "uc3843_boost": ci_uc3843_boost, "ir2110_meia_ponte": ci_ir2110_meia_ponte, "7805_fonte": ci_7805_fonte, "lm317_ajustavel": ci_lm317_ajustavel, "74hc_logica": ci_74hc_logica, "chave_botao_led": chave_botao_led, "tlp250_igbt": ci_tlp250_igbt, "ir2104_meia_ponte": ci_ir2104_meia_ponte, "tc4420_boost": ci_tc4420_boost, "lm358_lm393_corrente": ci_lm358_lm393_corrente, "acs712_chopper": ci_acs712_chopper, "amc1301_shunt": ci_amc1301_shunt, "tca785_ponte": ci_tca785_ponte, "moc_triac": ci_moc_triac, "tl494_buck": ci_tl494_buck, "lm2596_buck": ci_lm2596_buck, "irs2153_meia_ponte": ci_irs2153_meia_ponte, "tl072_filtro": ci_tl072_filtro, "lm324_lm339_pwm": ci_lm324_lm339_pwm, "reguladores_simetrica": ci_reguladores_simetrica, "uc3844_flyback": ci_uc3844_flyback, "6n137_hcpl3120_acionamento": ci_6n137_hcpl3120_acionamento, "ina240_meia_ponte": ci_ina240_meia_ponte, "mc34063_buck": ci_mc34063_buck}


def monta(nome):
    api("editor/novo", {"descartar": True})
    par = MONTA[nome]()
    tira_globais_sem_uso()
    est = api("editor/estado")
    soltas = (est.get("encaixe") or {}).get("soltas")
    print(f"{nome}: {len(els())} elementos; pontas soltas: {soltas}")
    ctl = EXEMPLOS / f"exemplo_{nome}.controle.json"     # os de controle em Python: o controle do repositório (a fonte) roda junto
    if ctl.exists():
        ok(api("editor/controle", {"controle": json.loads(ctl.read_text())}), "controle")
    j = ok(api("editor/rodar", {"dt": str(par["dt"]), "tfim": str(par["tfim"]), "nome": f"monta_{nome}", "amostras": str(par["amostras"])}), "rodar")
    while j.get("estado") in ("preparando", "rodando", "pausada"):
        time.sleep(0.5); j = api("editor/rodada")
    print(f"  rodada: {j.get('estado')} {j.get('erro') or ''} — {j.get('arquivo')}")
    arq = f"exemplo_{nome}"
    s = ok(api("editor/salvar", {"nome": arq, "pasta": "circuitos", "sobrescrever": True}), "salvar")
    print("  salvo:", s.get("salvo"))
    return j


if __name__ == "__main__":
    nomes = [a for a in sys.argv[1:] if not a.startswith("--")] or list(MONTA)
    for n in nomes:
        monta(n)
        if "--exemplos" in sys.argv:
            for suf in (".ipes", ".aparencia.json"):           # o .controle.json (os de controle em Python) é a fonte: já está em exemplos/
                f = CIRC / f"exemplo_{n}{suf}"
                if f.exists() and suf == ".ipes":           # a linha path do Gecko só com o nome do arquivo (sem a pasta de quem montou)
                    import gzip
                    t = re.sub(r"(?m)^path [^\n]*[/\\]([^/\\\n]+)$", r"path \1", gzip.decompress(f.read_bytes()).decode("utf-8", "replace"))
                    (EXEMPLOS / f.name).write_bytes(gzip.compress(t.encode("utf-8")))
                    print("  →", EXEMPLOS / f.name)
                elif f.exists():
                    shutil.copyfile(f, EXEMPLOS / f.name)
                    print("  →", EXEMPLOS / f.name)
