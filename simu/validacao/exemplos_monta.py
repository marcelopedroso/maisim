"""Monta os modelos de exemplo do MaiSim (pedido de Marcelo, 22/10: "nós mesmos criamos uns modelos de exemplo, com scopes e
tags: retificador trifásico, buck, boost, buck-boost e um inversor full-bridge monofásico"), em malha aberta, com o PWM no
Gecko (portadora SIGNAL + comparador GE, a razão cíclica num CONST — sem código), os medidores nomeados para o scope.

Na instância de teste (7201): monta cada um, roda uma vez (o .ipes guarda Δt e o tempo final) e salva em circuitos/; com
--exemplos, copia para exemplos/ do repositório. A conferência dos números fica em exemplos_api.py.
    python3 exemplos_monta.py [buck boost buck_boost retificador inversor] [--exemplos]"""
import json, math, re, shutil, sys, time, urllib.request
from pathlib import Path

_CONF = Path(__file__).resolve().parents[2] / "config/teste.env"     # a porta do simulador de teste (o perfil config/teste.env)
_PORTA = re.search(r"(?m)^MAISIM_PORTA_SIMU=(\d+)", _CONF.read_text()) if _CONF.exists() else None
B = f"http://127.0.0.1:{_PORTA.group(1) if _PORTA else 7201}/maisim/simu/"
CIRC = Path.home() / ".cache/maisim_teste/circuitos"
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
    sinal(nome, x, y, "GATE", entradas=(entrada,))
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
    sinal("GE.1", x + 8, y + 2, "GE", saida=saida, entradas=("d", "portadora"))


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
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, "g", "S.1")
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
    gate("GATE.2", 20, 30, "carga", "S.2")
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
    # a referência e o degrau de carga (o tempo da simulação contra os instantes)
    sinal("TIME.1", 4, 20, "TIME", saida="tempo")
    sinal("CONST.1", 4, 24, "CONST", saida="t_ref", const=0.02)
    sinal("GE.1", 12, 22, "GE", saida="degrau_ref", entradas=("tempo", "t_ref"))
    sinal("GAIN.1", 20, 22, "GAIN", saida="dv_ref", entradas=("degrau_ref",), r0=6.0)
    sinal("CONST.2", 20, 27, "CONST", saida="v_ref0", const=24.0)         # (abaixo da entrada dv_ref do ADD, sem cobrir o conector dela)
    sinal("ADD.1", 28, 24, "ADD", saida="v_ref", entradas=("v_ref0", "dv_ref"))
    sinal("CONST.3", 4, 32, "CONST", saida="t_carga", const=0.04)
    sinal("GE.2", 12, 32, "GE", saida="carga", entradas=("tempo", "t_carga"))
    gate("GATE.2", 20, 32, "carga", "S.2")
    # a malha de tensão e o PWM
    sinal("SUB.1", 36, 24, "SUB", saida="erro", entradas=("v_ref", "v_o"))
    sinal("PI.1", 44, 24, "PI", saida="u", entradas=("erro",), r0=0.005, a1=10.0)
    sinal("LIMIT.1", 52, 24, "LIMIT", saida="d", entradas=("u",), min=0.0, max=0.95)
    sinal("SIGNAL.1", 52, 29, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=20e3)
    sinal("GE.3", 60, 26, "GE", saida="g", entradas=("d", "portadora"))
    gate("GATE.1", 68, 26, "g", "S.1")
    mede("VOLT.1", 34, 6, "v_o", no1="o", no2="gnd"); mede("AMP.1", 34, 10, "i_L", componente="L.1")
    mede("VOLT.2", 34, 14, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.5e-6, tfim=0.06, amostras=12000)


def boost():
    """Boost: 24 V, d = 0,5 (V_o ≈ 48 V), 20 kHz, L 1 mH, C 47 µF, R 40 Ω."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=24.0)
    poe("L.1", 8, 6, "L", 502, L=1e-3); poe("S.1", 12, 10, "S", 503); poe("D.1", 16, 6, "D", 502)
    poe("C.1", 20, 10, "C", 503, C=47e-6); poe("R.1", 24, 10, "R", 503, R=40.0)
    fio("vin", (4, 8), (4, 6), (6, 6)); fio("sw", (10, 6), (14, 6)); fio("", (12, 8), (12, 6))
    fio("o", (18, 6), (24, 6), (24, 8)); fio("", (20, 8), (20, 6))
    fio("gnd", (4, 12), (4, 14), (24, 14), (24, 12)); fio("", (12, 12), (12, 14)); fio("", (20, 12), (20, 14))
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, "g", "S.1")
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
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, "g", "S.1")
    mede("VOLT.1", 30, 6, "v_o", no1="o", no2="gnd"); mede("AMP.1", 30, 10, "i_L", componente="L.1"); mede("VOLT.2", 30, 14, "v_sw", no1="sw", no2="gnd")
    return dict(dt=0.5e-6, tfim=0.04, amostras=8000)


def retificador():
    """Retificador trifásico a diodos (ponte de 6 pulsos): 127/220 V, 60 Hz, carga RL (20 Ω, 50 mH): V_dc ≈ 1,35·220 ≈ 297 V."""
    for k, (f, fase) in enumerate((("a", 0.0), ("b", -120.0), ("c", 120.0))):
        x = 4 + 8 * k                                      # a cada 8: o valor de uma fonte não cobre a do lado
        poe(f"U.{k + 1}", x, 6, "U", 503, type=402, uMAX=179.6, f=60.0, phase=fase)
        fio(f, (x, 4), (x, 2))                             # o + de cada fase: o rótulo a, b, c (ligado à ponte pelo nome)
    fio("n", (4, 8), (4, 10), (20, 10), (20, 8)); fio("", (12, 8), (12, 10))     # o neutro
    for k, f in enumerate("abc"):                          # as pernas: diodo de cima (anodo na fase) e de baixo (catodo na fase)
        x = 28 + 6 * k                                     # a cada 6: a bandeirinha do nó cabe entre as pernas
        poe(f"D.{k + 1}", x, 6, "D", 501); poe(f"D.{k + 4}", x, 12, "D", 501)
        no_meio(f, x)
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
    no_meio("a", 12); no_meio("b", 20)
    poe("R.1", 14, 18, "R", 502, R=10.0); poe("L.1", 18, 18, "L", 502, L=10e-3)
    fio("a", (12, 18), (10, 18)); fio("b", (20, 18), (22, 18))   # a carga: ligada às pernas pelos rótulos a e b
    sinal("SIGNAL.1", 4, 24, "SIGNAL", saida="ref", type=402, amplMAX=0.8, offset=0.0, f=60.0)
    sinal("SIGNAL.2", 4, 29, "SIGNAL", saida="portadora", type=403, amplMAX=1.0, offset=0.0, f=5e3)
    sinal("GE.1", 12, 26, "GE", saida="g1", entradas=("ref", "portadora")); sinal("NOT.1", 18, 30, "NOT", saida="g2", entradas=("g1",))
    gate("GATE.1", 26, 24, "g1", "S.1"); gate("GATE.2", 26, 26, "g1", "S.4"); gate("GATE.3", 26, 28, "g2", "S.2"); gate("GATE.4", 26, 30, "g2", "S.3")
    mede("VOLT.1", 30, 6, "v_ab", no1="a", no2="b"); mede("AMP.1", 30, 10, "i_o", componente="L.1")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def liga_var(componente, parametro, nome, valor):
    """O parâmetro ligado a uma variável $ (criada com o valor, se ainda não existe): mudar a variável muda todos."""
    ok(api("editor/variavel", {"acao": "liga", "componente": componente, "parametro": parametro, "nome": nome, "valor": valor}), (componente, nome))


def pontes_spwm(fases, m, fsw, f=60.0, y=30):
    """SPWM: uma referência senoidal por fase (amplitude m) contra a portadora triangular de −1 a 1; g_k = ref_k ≥ portadora e
    o complementar n_k (NOT). Devolve {fase: (g, n)}."""
    sinal("SIGNAL.9", 4, y, "SIGNAL", saida="portadora", type=403, amplMAX=1.0, offset=0.0, f=fsw)
    out = {}
    for k, (fase, ang) in enumerate(fases):
        yy = y + 4 + 4 * k
        sinal(f"SIGNAL.{k + 1}", 4, yy, "SIGNAL", saida=f"ref_{fase}", type=402, amplMAX=m, offset=0.0, f=f, phase=ang)
        sinal(f"GE.{k + 1}", 12, yy, "GE", saida=f"g_{fase}", entradas=(f"ref_{fase}", "portadora"))
        sinal(f"NOT.{k + 1}", 18, yy + 2, "NOT", saida=f"n_{fase}", entradas=(f"g_{fase}",))
        out[fase] = (f"g_{fase}", f"n_{fase}")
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
    for k, f in enumerate("abc"):                          # a carga em estrela (o centro: n), ligada às pernas pelos rótulos
        yy = 18 + 4 * k
        poe(f"R.{k + 1}", 36, yy, "R", 502, R=10.0); poe(f"L.{k + 1}", 42, yy, "L", 502, L=10e-3)
        fio(f, (34, yy), (32, yy)); fio("", (38, yy), (40, yy))
    fio("n", (44, 18), (44, 26))
    g = pontes_spwm((("a", 0.0), ("b", -120.0), ("c", 120.0)), 0.8, 5e3)
    for k, f in enumerate("abc"):
        gate(f"GATE.{k + 1}", 26, 34 + 4 * k, g[f][0], f"S.{k + 1}"); gate(f"GATE.{k + 4}", 30, 36 + 4 * k, g[f][1], f"S.{k + 4}")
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
    poe("R.1", 18, 18, "R", 502, R=10.0); poe("L.1", 22, 18, "L", 502, L=10e-3)
    fio("a", (16, 18), (14, 18)); fio("m", (24, 18), (26, 18))
    g = pontes_spwm((("a", 0.0),), 0.8, 5e3)
    gate("GATE.1", 26, 34, g["a"][0], "S.1"); gate("GATE.2", 26, 38, g["a"][1], "S.2")
    mede("VOLT.1", 32, 6, "v_am", no1="a", no2="m"); mede("AMP.1", 32, 10, "i_o", componente="L.1")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


def ponte_h_cc():
    """Ponte H CC (quatro quadrantes), PWM bipolar: 100 V, d = 0,75 (v_ab médio = (2d − 1)·V_dc = 50 V), 20 kHz, acionando
    um motor CC simples (R 1 Ω, L 10 mH e a f.c.e.m. E = 40 V): corrente média (50 − 40)/1 = 10 A."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=100.0)
    perna(12, "a", "S.1", "S.2"); perna(20, "b", "S.3", "S.4")
    fio("p", (4, 8), (4, 4), (20, 4)); fio("neg", (4, 12), (4, 14), (20, 14))
    poe("R.1", 14, 18, "R", 502, R=1.0); poe("L.1", 18, 18, "L", 502, L=10e-3); poe("U.2", 22, 18, "U", 502, type=401, uDC=40.0)
    fio("a", (12, 18), (10, 18)); fio("b", (24, 18), (26, 18))
    sinal("CONST.1", 4, 30, "CONST", saida="d", const=0.75)
    sinal("SIGNAL.1", 4, 35, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=20e3)
    sinal("GE.1", 12, 32, "GE", saida="g1", entradas=("d", "portadora")); sinal("NOT.1", 18, 34, "NOT", saida="g2", entradas=("g1",))
    gate("GATE.1", 26, 30, "g1", "S.1"); gate("GATE.2", 26, 32, "g1", "S.4"); gate("GATE.3", 26, 34, "g2", "S.2"); gate("GATE.4", 26, 36, "g2", "S.3")
    mede("VOLT.1", 32, 6, "v_ab", no1="a", no2="b"); mede("AMP.1", 32, 10, "i_a", componente="L.1")
    return dict(dt=0.5e-6, tfim=0.05, amostras=10000)


def retificador_monofasico():
    """Retificador monofásico em ponte com filtro capacitivo: 127 V, 60 Hz, R da rede 1 Ω, C 1000 µF, carga 100 Ω: a tensão
    perto do pico (≈ 165 V) com a ondulação de 120 Hz e a corrente da rede em picos."""
    poe("U.1", 4, 10, "U", 503, type=402, uMAX=179.6, f=60.0, phase=0.0)
    poe("R.1", 8, 4, "R", 502, R=1.0)
    fio("s", (4, 8), (4, 4), (6, 4)); fio("a", (10, 4), (12, 4)); fio("b", (4, 12), (4, 14), (6, 14))
    for k, (x, f) in enumerate(((16, "a"), (20, "b"))):
        poe(f"D.{k + 1}", x, 6, "D", 501); poe(f"D.{k + 3}", x, 12, "D", 501)
        no_meio(f, x)
    poe("C.1", 26, 6, "C", 503, C=1e-3); poe("R.2", 32, 6, "R", 503, R=100.0)
    fio("p", (16, 4), (32, 4)); fio("neg", (16, 14), (32, 14)); fio("", (26, 8), (26, 14)); fio("", (32, 8), (32, 14))
    mede("VOLT.1", 38, 4, "v_s", no1="s", no2="b"); mede("AMP.1", 38, 8, "i_s", componente="R.1")
    mede("VOLT.2", 38, 12, "v_dc", no1="p", no2="neg"); mede("AMP.2", 38, 16, "i_o", componente="R.2")
    return dict(dt=1e-6, tfim=0.1, amostras=10000)


def retificador_controlado():
    """Retificador trifásico controlado (ponte de 6 tiristores): 127/220 V, 60 Hz, carga RL (20 Ω, 50 mH), α = 30°:
    V_dc ≈ 1,35·220·cos α ≈ 257 V. Cada tiristor conduz numa janela de 120° (a referência senoidal dele ≥ 0,5) atrasada
    de α: o atraso é $t_alfa = α/(360·f) — mude-o para mudar α (30° a 60 Hz: 1,389 ms)."""
    for k, (f, fase) in enumerate((("a", 0.0), ("b", -120.0), ("c", 120.0))):
        x = 4 + 8 * k                                      # a cada 8: o valor de uma fonte não cobre a do lado
        poe(f"U.{k + 1}", x, 6, "U", 503, type=402, uMAX=179.6, f=60.0, phase=fase)
        fio(f, (x, 4), (x, 2))
    fio("n", (4, 8), (4, 10), (20, 10), (20, 8)); fio("", (12, 8), (12, 10))
    for k, f in enumerate("abc"):                          # T1, T2, T3 em cima (a, b, c); T4, T5, T6 embaixo
        x = 28 + 6 * k
        poe(f"THYR.{k + 1}", x, 6, "THYR", 501); poe(f"THYR.{k + 4}", x, 12, "THYR", 501)
        no_meio(f, x)
    poe("R.1", 48, 6, "R", 503, R=20.0); poe("L.1", 48, 12, "L", 503, L=50e-3)
    fio("p", (28, 4), (48, 4)); fio("neg", (28, 14), (48, 14)); fio("", (48, 8), (48, 10))
    sinal("CONST.1", 4, 30, "CONST", saida="limiar", const=0.5)
    # a janela de cada um: a fase da referência (o de cima conduz no pico da fase; o de baixo, no vale)
    for k, (t, fase) in enumerate((("T1", 0.0), ("T2", -120.0), ("T3", 120.0), ("T4", 180.0), ("T5", 60.0), ("T6", -60.0))):
        yy = 34 + 4 * k
        sinal(f"SIGNAL.{k + 1}", 4, yy, "SIGNAL", saida=f"ref_{t}", type=402, amplMAX=1.0, offset=0.0, f=60.0, phase=fase)
        sinal(f"DELAY.{k + 1}", 12, yy, "DELAY", saida=f"atr_{t}", entradas=(f"ref_{t}",))
        liga_var(f"DELAY.{k + 1}", "T", "$t_alfa", 30.0 / (360 * 60))
        sinal(f"GE.{k + 1}", 18, yy, "GE", saida=f"g_{t}", entradas=(f"atr_{t}", "limiar"))
        gate(f"GATE.{k + 1}", 26, yy, f"g_{t}", f"THYR.{k + 1}")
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
    pwm(4, 20, 0.5, 20e3); gate("GATE.1", 20, 22, "g", "IGBT.1")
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
    complementares, PWM de 20 kHz pelo Gecko: o CONST "d" que o controle.py escreve contra a portadora) no barramento de
    240 V, armadura Ra 0,5 Ω, La 5 mH; campo próprio de 100 V (Re 100 Ω, Le 0,5 H, Ne 100, I_Le(0) = 1 A: ie = 1 A e
    k = c·Le·ie/Ne = 1 V·s/rad com c = 200); J 0,005 kg·m², fr 0,001 N·m·s. O torque de carga é o sinal Tm (um CONST que o
    acionamento muda de 0 para 8 N·m em 0,15 s); as medidas, n_MDC1, ia_MDC1 e Tel_MDC1 (blocos "Grandeza da máquina")."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=240.0)
    perna(12, "a", "S.1", "S.2")
    fio("p", (4, 8), (4, 4), (12, 4)); fio("gnd", (4, 12), (4, 14), (30, 14))
    maquina("M-DC.1", 24, 10, "M-DC", carga="Tm", d=503, Ra=0.5, La=5e-3, Le=0.5, Re=100.0, Ne=100.0, I_Le=1.0, c=200.0,
            J=5e-3, fr=1e-3)
    fio("a", (18, 10), (22, 10)); fio("", (26, 10), (30, 10), (30, 14))          # a armadura: + no nó a, − no gnd
    poe("U.2", 16, 22, "U", 503, type=401, uDC=100.0)                            # o campo: a fonte própria (vf), − no gnd
    fio("vf", (22, 6), (22, 8)); fio("gnd", (20, 9), (22, 9))
    fio("vf", (16, 20), (16, 18)); fio("gnd", (16, 24), (16, 26))
    sinal("CONST.1", 4, 30, "CONST", saida="d", const=0.0)
    sinal("SIGNAL.1", 4, 35, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=20e3)
    sinal("GE.1", 12, 32, "GE", saida="g", entradas=("d", "portadora")); sinal("NOT.1", 18, 34, "NOT", saida="gn", entradas=("g",))
    gate("GATE.1", 26, 30, "g", "S.1"); gate("GATE.2", 26, 34, "gn", "S.2")
    sinal("CONST.2", 34, 30, "CONST", saida="Tm", const=0.0)
    grandeza("VIEWMOT.1", 34, 34, "M-DC.1", "n [rpm]", "n_MDC1"); grandeza("VIEWMOT.2", 34, 36, "M-DC.1", "ia [A]", "ia_MDC1")
    grandeza("VIEWMOT.3", 34, 38, "M-DC.1", "Tel [Nm]", "Tel_MDC1")
    mede("VOLT.1", 40, 6, "v_a", no1="a", no2="gnd")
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
      → GAIN 1/Vdc → LIMIT de 0 a 0,98 = d → a portadora de 20 kHz (GE, NOT) → GATE.1/GATE.2 → S.1/S.2.
    As medidas: n_MDC1, ia_MDC1 e Tel_MDC1 (VIEWMOT). Em regime: Tel = Tm + fr·ω."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=240.0)
    perna(12, "a", "S.1", "S.2")
    fio("p", (4, 8), (4, 4), (12, 4)); fio("gnd", (4, 12), (4, 14), (30, 14))
    maquina("M-DC.1", 24, 10, "M-DC", carga="Tm", d=503, Ra=0.5, La=5e-3, Le=0.5, Re=100.0, Ne=100.0, I_Le=1.0, c=200.0,
            J=5e-3, fr=1e-3)
    fio("a", (18, 10), (22, 10)); fio("", (26, 10), (30, 10), (30, 14))
    poe("U.2", 16, 22, "U", 503, type=401, uDC=100.0)
    fio("vf", (22, 6), (22, 8)); fio("gnd", (20, 9), (22, 9))
    fio("vf", (16, 20), (16, 18)); fio("gnd", (16, 24), (16, 26))
    grandeza("VIEWMOT.1", 40, 10, "M-DC.1", "n [rpm]", "n_MDC1"); grandeza("VIEWMOT.2", 40, 12, "M-DC.1", "ia [A]", "ia_MDC1")
    grandeza("VIEWMOT.3", 40, 14, "M-DC.1", "Tel [Nm]", "Tel_MDC1")
    mede("VOLT.1", 40, 6, "v_a", no1="a", no2="gnd")
    # os degraus de carga e de referência (os CONST uma linha abaixo da entrada que os recebe: a etiqueta do scope da saída,
    # em cima dela, não cobre o conector da entrada)
    sinal("TIME.1", 4, 30, "TIME", saida="tempo")
    sinal("CONST.1", 4, 35, "CONST", saida="t_carga", const=0.15)
    sinal("GE.1", 12, 32, "GE", saida="degrau_carga", entradas=("tempo", "t_carga"))
    sinal("GAIN.1", 20, 32, "GAIN", saida="Tm", entradas=("degrau_carga",), r0=8.0)
    sinal("CONST.2", 4, 38, "CONST", saida="t_ref", const=0.3)
    sinal("GE.2", 12, 38, "GE", saida="degrau_ref", entradas=("tempo", "t_ref"))
    sinal("GAIN.2", 20, 38, "GAIN", saida="dn_ref", entradas=("degrau_ref",), r0=500.0)
    sinal("CONST.3", 20, 43, "CONST", saida="n_ref0", const=1000.0)
    sinal("ADD.1", 28, 40, "ADD", saida="n_ref", entradas=("n_ref0", "dn_ref"))
    # a malha de velocidade: P + I com a integração só perto da referência → i_ref
    sinal("SUB.1", 36, 40, "SUB", saida="erro_n", entradas=("n_ref", "n_MDC1"))
    sinal("GAIN.3", 44, 40, "GAIN", saida="erro_w", entradas=("erro_n",), r0=math.pi / 30)
    sinal("GAIN.4", 52, 38, "GAIN", saida="P_w", entradas=("erro_w",), r0=1.0)
    sinal("ABS.1", 52, 44, "ABS", saida="erro_abs", entradas=("erro_w",))
    sinal("CONST.4", 52, 49, "CONST", saida="erro_max", const=10.0)
    sinal("GT.1", 60, 46, "GT", saida="integra", entradas=("erro_max", "erro_abs"))
    sinal("MUL.1", 68, 42, "MUL", saida="erro_int", entradas=("erro_w", "integra"))
    sinal("INT.1", 76, 42, "INT", saida="I_w", entradas=("erro_int",), a1=50.0, y0=0.0, min=-15.0, max=15.0)
    sinal("ADD.2", 84, 40, "ADD", saida="i_ref_u", entradas=("P_w", "I_w"))
    sinal("LIMIT.1", 92, 40, "LIMIT", saida="i_ref", entradas=("i_ref_u",), min=-15.0, max=15.0)
    # a malha de corrente: PI + a f.c.e.m. à frente → d
    sinal("SUB.2", 36, 54, "SUB", saida="erro_i", entradas=("i_ref", "ia_MDC1"))
    sinal("PI.1", 44, 54, "PI", saida="v_pi", entradas=("erro_i",), r0=15.708, a1=1570.8)
    sinal("GAIN.5", 44, 58, "GAIN", saida="fcem", entradas=("n_MDC1",), r0=1.0 * math.pi / 30)
    sinal("ADD.3", 52, 56, "ADD", saida="v_a_ref", entradas=("v_pi", "fcem"))
    sinal("GAIN.6", 60, 56, "GAIN", saida="d_u", entradas=("v_a_ref",), r0=1 / 240.0)
    sinal("LIMIT.2", 68, 56, "LIMIT", saida="d", entradas=("d_u",), min=0.0, max=0.98)
    sinal("SIGNAL.1", 68, 61, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=20e3)
    sinal("GE.3", 76, 58, "GE", saida="g", entradas=("d", "portadora")); sinal("NOT.1", 84, 60, "NOT", saida="gn", entradas=("g",))
    gate("GATE.1", 92, 56, "g", "S.1"); gate("GATE.2", 92, 60, "gn", "S.2")
    return dict(dt=1e-6, tfim=0.45, amostras=9000)


def pmsm():
    """PMSM com controle dq em Python (v0.3.1), adaptado do dq_control_pmsm.ipes do Gecko (a máquina dele: Psi 0,191 Wb,
    3 pares de polos, Rs 1 Ω, Ld = Lq = 5 mH; aqui J 2e-3 kg·m², para a velocidade não andar aos saltos com a carga): o
    inversor trifásico de dois níveis (S.1 a S.6, as pernas a, b, c) no barramento de 400 V; o PWM pelo Gecko (os CONST
    da, db e dc que o controle.py escreve contra a portadora triangular de 10 kHz: g_k = d_k ≥ portadora, n_k o
    complementar); o torque de carga Tm (CONST: de 0 para 5 N·m em 40 ms, pelo acionamento); as medidas da máquina:
    isa/isb/isc_PMSM1, theta_PMSM1, n_PMSM1 e Tel_PMSM1."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=400.0)
    for k, f in enumerate("abc"):
        perna(12 + 8 * k, f, f"S.{k + 1}", f"S.{k + 4}")
    fio("p", (4, 8), (4, 4), (28, 4)); fio("neg", (4, 12), (4, 14), (28, 14))
    maquina("PMSM.1", 40, 10, "PMSM", carga="Tm", d=503, Psi=0.191, p=3.0, Rs=1.0, Ld=5e-3, Lq=5e-3, J=2e-3, fr=2.1e-4)
    for k, f in enumerate("abc"):                          # as fases da máquina (a, b, c de cima para baixo), pelos rótulos
        fio(f, (35, 9 + k), (38, 9 + k))
    sinal("SIGNAL.1", 4, 40, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=10e3)
    for k, f in enumerate("abc"):
        yy = 28 + 4 * k
        sinal(f"CONST.{k + 1}", 4, yy, "CONST", saida=f"d{f}", const=0.5)
        sinal(f"GE.{k + 1}", 15, yy, "GE", saida=f"g_{f}", entradas=(f"d{f}", "portadora"))
        sinal(f"NOT.{k + 1}", 21, yy + 2, "NOT", saida=f"n_{f}", entradas=(f"g_{f}",))
        gate(f"GATE.{k + 1}", 28, yy, f"g_{f}", f"S.{k + 1}"); gate(f"GATE.{k + 4}", 33, yy + 2, f"n_{f}", f"S.{k + 4}")
    sinal("CONST.4", 40, 26, "CONST", saida="Tm", const=0.0)
    for k, (q, s) in enumerate((("isa [A]", "isa"), ("isb [A]", "isb"), ("isc [A]", "isc"), ("theta [rad]", "theta"),
                                ("n [rpm]", "n"), ("Tel [Nm]", "Tel"))):
        grandeza(f"VIEWMOT.{k + 1}", 40, 30 + 2 * k, "PMSM.1", q, f"{s}_PMSM1")
    mede("VOLT.1", 48, 6, "v_ab", no1="a", no2="b")
    return dict(dt=1e-6, tfim=0.12, amostras=12000)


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
    buck_planta()
    for nome, k, v in (("U.1", "uDC", 24.0), ("L.1", "L", 220e-6), ("R.1", "R", 6.0)):
        cmd("SETP", nome, k, v)
    ok(api("editor/ci", {"acao": "inserir", "id": "SG3525", "x": 36, "y": 22, "folha": "0"}), "SG3525")
    u = els()["U1"]
    pinos = {t["interno"]: (t["x"], t["y"]) for t in u["terminais"]}
    assert pinos == {"INV": (35, 23), "NI": (35, 24), "COMP": (35, 25), "SS": (35, 26), "SD": (35, 27), "SYNC": (35, 28), "VREF": (46, 23),
                     "OSC": (46, 24), "OUTA": (46, 26), "OUTB": (46, 27), "VIN": (38, 21), "VC": (43, 21), "RT": (37, 30), "CT": (39, 30),
                     "DIS": (41, 30), "GND": (44, 30)}, pinos
    rot = {"INV": "fb", "NI": "ref", "COMP": "comp", "SS": "ss", "SD": "gnd", "SYNC": "gnd", "VREF": "vref", "OUTA": "ga", "OUTB": "gb", "CT": "ct"}
    for k, t in enumerate(u["terminais"]):
        if t["interno"] in rot:
            cmd("INNODE", "U1", k, rot[t["interno"]])

    def liga(nome, a, b):
        cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)
    # o oscilador, embaixo do CI (os pinos ficam a 2 casas: os componentes descem e se afastam): RT, CT e o RD do DIS ao CT
    poe("R.2", 34, 35, "R", 503, R=27e3); poe("C.2", 39, 35, "C", 503, C=1e-9); poe("R.3", 43, 35, "R", 503, R=470.0)
    fio("", (37, 30), (37, 31), (34, 31), (34, 33)); fio("", (39, 33), (39, 30)); fio("", (41, 30), (41, 31), (43, 31), (43, 33))
    cmd("OUTNODE", "R.3", 0, "ct")
    fio("gnd", (34, 37), (39, 37)); fio("gnd", (44, 30), (44, 32))
    fio("vin", (38, 21), (38, 19), (43, 19), (43, 21))
    # realimentação, compensação tipo II e partida suave, à esquerda
    poe("R.4", 13, 28, "R", 503, R=37e3); liga("R.4", "o", "fb")
    poe("R.5", 13, 36, "R", 503, R=10e3); liga("R.5", "fb", "gnd")
    poe("C.3", 18, 28, "C", 503, C=1e-9); liga("C.3", "comp", "fb")
    poe("R.6", 23, 28, "R", 503, R=2.2e3); liga("R.6", "comp", "x_c")
    poe("C.4", 23, 36, "C", 503, C=220e-9); liga("C.4", "x_c", "fb")
    poe("C.5", 28, 36, "C", 503, C=47e-9); liga("C.5", "ss", "gnd")
    # a referência (VREF / 2) e as cargas das saídas (as portas das chaves), à direita
    poe("R.7", 52, 28, "R", 503, R=10e3); liga("R.7", "vref", "ref")
    poe("R.8", 52, 36, "R", 503, R=10e3); liga("R.8", "ref", "gnd")
    poe("C.6", 47, 36, "C", 503, C=470e-9); liga("C.6", "ref", "gnd")     # a referência sobe devagar (τ ≈ 2,4 ms): sem sobressinal na partida
    poe("R.9", 57, 28, "R", 503, R=1e3); liga("R.9", "ga", "gnd")
    poe("R.10", 62, 28, "R", 503, R=1e3); liga("R.10", "gb", "gnd")
    # o degrau de carga: aos 20 ms a S.2 põe mais 6 Ω na saída
    poe("S.2", 28, 8, "S", 503); poe("R.11", 28, 12, "R", 503, R=6.0)
    fio("o", (24, 6), (28, 6)); fio("gnd", (24, 14), (28, 14))
    # o acionamento: A ou B acima de 5 V liga a chave (o papel de dois diodos e de um driver)
    mede("VOLT.1", 68, 6, "v_ga", no1="ga", no2="gnd"); mede("VOLT.2", 68, 10, "v_gb", no1="gb", no2="gnd")
    sinal("SIGNAL.1", 68, 14, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 78, 6, "GT", saida="g_a", entradas=("v_ga", "limiar")); sinal("GT.2", 78, 10, "GT", saida="g_b", entradas=("v_gb", "limiar"))
    sinal("OR.1", 84, 8, "OR", saida="g", entradas=("g_a", "g_b")); gate("GATE.1", 90, 8, "g", "S.1")
    sinal("SIGNAL.2", 68, 20, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=25.0, d=0.5, phase=180.0)
    gate("GATE.2", 78, 20, "carga", "S.2")
    mede("VOLT.3", 68, 26, "v_o", no1="o", no2="gnd"); mede("AMP.1", 68, 30, "i_L", componente="L.1")
    mede("VOLT.4", 68, 34, "v_comp", no1="comp", no2="gnd"); mede("VOLT.5", 68, 38, "v_ss", no1="ss", no2="gnd")
    mede("VOLT.6", 68, 42, "v_ct", no1="ct", no2="gnd")
    # as pontas de prova nos próprios componentes (senão a marca vai no 1º ponto do nó: o V− de v_ga cairia no terra do buck
    # e o V+ de v_ct dentro do CI)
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
    sinal("GE.1", 12, 26, "GE", saida="q", entradas=("d", "tri"))
    sinal("GAIN.1", 18, 26, "GAIN", saida="u_in", entradas=("q",), r0=5.0)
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
    sinal("SUB.1", 54, 16, "SUB", saida="i_x", entradas=("i_R1", "i_div"))
    sinal("SUB.2", 60, 18, "SUB", saida="i_K", entradas=("i_x", "i_carga"))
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
    poe("U.1", 4, 10, "U", 503, type=401, uDC=12.0)
    poe("L.1", 8, 6, "L", 502, L=100e-6); poe("D.1", 16, 6, "D", 502)
    poe("S.1", 12, 10, "S", 503); poe("R.1", 12, 16, "R", 503, R=0.33)
    poe("C.1", 20, 10, "C", 503, C=100e-6); cmd("SETP", "C.1", "uC(0)", 12.0)
    poe("R.2", 24, 10, "R", 503, R=40.0)
    poe("S.2", 28, 8, "S", 503); poe("R.3", 28, 12, "R", 503, R=40.0)
    fio("vin", (4, 8), (4, 6), (6, 6)); fio("sw", (10, 6), (14, 6)); fio("", (12, 8), (12, 6))
    fio("cs", (12, 12), (12, 14))
    fio("o", (18, 6), (28, 6)); fio("", (20, 8), (20, 6)); fio("", (24, 8), (24, 6))
    fio("gnd", (4, 12), (4, 20), (28, 20), (28, 14)); fio("", (12, 18), (12, 20)); fio("", (20, 12), (20, 20)); fio("", (24, 12), (24, 20))
    ok(api("editor/ci", {"acao": "inserir", "id": "UC3843", "x": 44, "y": 26, "folha": "0"}), "UC3843")
    u = els()["U1"]
    pinos = {t["interno"]: (t["x"], t["y"]) for t in u["terminais"]}
    assert pinos == {"COMP": (43, 27), "VFB": (43, 28), "ISENSE": (43, 29), "RTCT": (43, 30), "VREF": (52, 27), "VCC": (52, 28),
                     "OUTPUT": (52, 29), "GND": (52, 30)}, pinos
    rot = {"COMP": "comp", "VFB": "fb", "ISENSE": "is", "RTCT": "ct", "VREF": "vref", "VCC": "vin", "OUTPUT": "g", "GND": "gnd"}
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U1", k, rot[t["interno"]])

    def liga(nome, a, b):
        cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)
    # à esquerda do CI: a realimentação e a compensação (em cima), o filtro do ISENSE e o oscilador (embaixo)
    poe("R.4", 14, 30, "R", 503, R=39e3); liga("R.4", "o", "fb")
    poe("R.5", 19, 30, "R", 503, R=5.6e3); liga("R.5", "fb", "gnd")
    poe("R.6", 24, 30, "R", 503, R=62e3); liga("R.6", "comp", "x_c")
    poe("C.2", 29, 30, "C", 503, C=10e-9); liga("C.2", "x_c", "fb")
    poe("C.3", 34, 30, "C", 503, C=220e-12); liga("C.3", "comp", "fb")
    poe("R.7", 14, 38, "R", 503, R=1e3); liga("R.7", "cs", "is")
    poe("C.4", 19, 38, "C", 503, C=470e-12); liga("C.4", "is", "gnd")
    poe("R.8", 24, 38, "R", 503, R=10e3); liga("R.8", "vref", "ct")
    poe("C.5", 29, 38, "C", 503, C=2.2e-9); liga("C.5", "ct", "gnd")
    # à direita: a carga da saída do CI (a porta da chave)
    poe("R.9", 58, 30, "R", 503, R=10e3); liga("R.9", "g", "gnd")
    # o acionamento: o OUTPUT acima de 5 V liga a chave (o papel do driver e do MOSFET); o degrau de carga aos 10 ms
    mede("VOLT.1", 64, 6, "v_g", no1="g", no2="gnd")
    sinal("SIGNAL.1", 64, 10, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 74, 8, "GT", saida="g_s", entradas=("v_g", "limiar")); gate("GATE.1", 82, 8, "g_s", "S.1")
    sinal("SIGNAL.2", 64, 16, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.5, phase=180.0)
    gate("GATE.2", 74, 16, "carga", "S.2")
    mede("VOLT.2", 64, 22, "v_o", no1="o", no2="gnd"); mede("AMP.1", 64, 26, "i_L", componente="L.1")
    mede("VOLT.3", 64, 30, "v_comp", no1="comp", no2="gnd"); mede("VOLT.4", 64, 34, "v_cs", no1="cs", no2="gnd")
    mede("VOLT.5", 64, 38, "v_ct", no1="ct", no2="gnd")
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
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0); _liga("U.1", "vin", "gnd")
    poe("L.1", 10, 10, "L", 503, L=500e-6); _liga("L.1", "vin", "d")
    poe("TR.1", 16, 10, "Trans", 503, n1=2.0, n2=1.0)
    cmd("INNODE", "TR.1", 1, "vin"); cmd("INNODE", "TR.1", 0, "d"); cmd("OUTNODE", "TR.1", 1, "gnd2"); cmd("OUTNODE", "TR.1", 0, "sa")
    poe("S.1", 10, 18, "S", 503); _liga("S.1", "d", "cs"); poe("R.1", 10, 24, "R", 503, R=0.33); _liga("R.1", "cs", "gnd")
    poe("D.1", 22, 6, "D", 503); _liga("D.1", "sa", "o")
    poe("C.1", 26, 10, "C", 503, C=220e-6); _liga("C.1", "o", "gnd2")
    poe("R.2", 30, 10, "R", 503, R=12.0); _liga("R.2", "o", "gnd2")
    poe("S.2", 34, 8, "S", 503); _liga("S.2", "o", "x"); poe("R.3", 34, 14, "R", 503, R=12.0); _liga("R.3", "x", "gnd2")
    poe("R.4", 20, 20, "R", 503, R=10e6); _liga("R.4", "gnd2", "gnd")
    # o secundário: o TL431 e o LED do PC817
    poe("R.5", 40, 6, "R", 503, R=38.3e3); _liga("R.5", "o", "ref")
    poe("R.6", 40, 12, "R", 503, R=10e3); _liga("R.6", "ref", "gnd2")
    poe("R.7", 44, 6, "R", 503, R=4.7e3); _liga("R.7", "k", "kc"); poe("C.2", 44, 12, "C", 503, C=10e-9); _liga("C.2", "kc", "ref")
    poe("R.8", 48, 6, "R", 503, R=1e3); _liga("R.8", "o", "la"); poe("R.9", 48, 12, "R", 503, R=1e3); _liga("R.9", "la", "k")
    ok(api("editor/ci", {"acao": "inserir", "id": "TL431", "x": 54, "y": 8, "folha": "0"}), "TL431")
    ok(api("editor/ci", {"acao": "inserir", "id": "PC817", "x": 54, "y": 20, "folha": "0"}), "PC817")
    ok(api("editor/ci", {"acao": "inserir", "id": "UC3844", "x": 30, "y": 30, "folha": "0"}), "UC3844")
    for u, rot in (("U1", {"REF": "ref", "A": "gnd2", "K": "k"}), ("U2", {"A": "la", "K": "k", "C": "comp", "E": "gnd"}),
                   ("U3", {"COMP": "comp", "VFB": "gnd", "ISENSE": "is", "RTCT": "ct", "VREF": "vref", "VCC": "vcc", "OUTPUT": "g", "GND": "gnd"})):
        for k, t in enumerate(els()[u]["terminais"]):
            cmd("INNODE", u, k, rot[t["interno"]])
    poe("U.2", 4, 30, "U", 503, type=401, uDC=18.0); _liga("U.2", "vcc", "gnd")
    poe("R.10", 10, 34, "R", 503, R=10e3); _liga("R.10", "vref", "ct"); poe("C.3", 10, 40, "C", 503, C=2.2e-9); _liga("C.3", "ct", "gnd")
    poe("R.11", 16, 34, "R", 503, R=1e3); _liga("R.11", "cs", "is"); poe("C.4", 16, 40, "C", 503, C=470e-12); _liga("C.4", "is", "gnd")
    poe("R.12", 44, 34, "R", 503, R=10e3); _liga("R.12", "g", "gnd")
    poe("C.5", 22, 34, "C", 503, C=1e-9); _liga("C.5", "comp", "gnd")
    # o acionamento: o OUTPUT acima de 5 V liga a chave (o papel do MOSFET); o degrau de carga aos 10 ms
    mede("VOLT.1", 4, 48, "v_g", no1="g", no2="gnd")
    sinal("SIGNAL.1", 14, 48, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 24, 48, "GT", saida="g_s", entradas=("v_g", "limiar")); gate("GATE.1", 32, 48, "g_s", "S.1")
    sinal("SIGNAL.2", 14, 54, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.5, phase=180.0)
    gate("GATE.2", 24, 54, "carga", "S.2")
    mede("VOLT.2", 40, 48, "v_o", no1="o", no2="gnd2"); mede("VOLT.3", 50, 48, "v_d", no1="d", no2="gnd")
    mede("VOLT.4", 40, 54, "v_comp", no1="comp", no2="gnd"); mede("AMP.1", 50, 54, "i_Lm", componente="L.1")
    return dict(dt=0.1e-6, tfim=0.02, amostras=20000)


def ci_6n137_hcpl3120_acionamento():
    """O 6N137 e o HCPL-3120 (aba CI da paleta) numa cadeia de acionamento isolado, como num inversor: um PWM de 0/3,3 V a
    50 kHz (ciclo 0,4) do controlador acende o LED do 6N137 por 220 Ω (~8,7 mA); do outro lado, com o seu terra, o 6N137
    (5 V) puxa para baixo o catodo do LED do HCPL-3120 (330 Ω do 5 V ao anodo, ~10 mA; 1 kΩ de pull-up no VO do 6N137).
    O HCPL-3120 (15 V) aciona a porta da chave por 10 Ω (4,7 nF, a capacitância de entrada de um MOSFET); a chave liga
    com a porta acima de 5 V e alimenta uma carga RL (10 Ω, 1 mH, com diodo de roda livre) de 48 V. Os dois terras só se
    ligam por 10 MΩ (o isolamento). Da borda do PWM à porta: ~50 ns do 6N137 e ~0,3 µs do HCPL-3120."""
    # o controlador: o PWM no LED do 6N137
    poe("U.1", 4, 10, "U", 503); _liga("U.1", "p", "gnd1")
    ok(api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_pwm"}), "U.1")
    poe("R.1", 10, 10, "R", 503, R=220.0); _liga("R.1", "p", "a1")
    sinal("SIGNAL.1", 4, 40, "SIGNAL", saida="u_pwm", type=404, amplMAX=3.3, offset=0.0, f=50e3, d=0.4)
    poe("R.2", 10, 20, "R", 503, R=10e6); _liga("R.2", "gnd1", "gnd2")
    ok(api("editor/ci", {"acao": "inserir", "id": "6N137", "x": 22, "y": 8, "folha": "0"}), "6N137")
    ok(api("editor/ci", {"acao": "inserir", "id": "HCPL-3120", "x": 42, "y": 8, "folha": "0"}), "HCPL-3120")
    for u, rot in (("U1", {"A": "a1", "K": "gnd1", "VCC": "v5", "VE": "v5", "VO": "o6", "GND": "gnd2"}),
                   ("U2", {"A": "a2", "K": "o6", "VCC": "v15", "VO": "vo", "VEE": "gnd2"})):
        for k, t in enumerate(els()[u]["terminais"]):
            cmd("INNODE", u, k, rot[t["interno"]])
    # o lado isolado: 5 V e 15 V sobre o gnd2, o LED do HCPL-3120 e o pull-up do VO do 6N137
    poe("U.2", 32, 24, "U", 503, type=401, uDC=5.0); _liga("U.2", "v5", "gnd2")
    poe("R.3", 36, 24, "R", 503, R=330.0); _liga("R.3", "v5", "a2")
    poe("R.4", 40, 24, "R", 503, R=1e3); _liga("R.4", "v5", "o6")
    poe("U.3", 52, 24, "U", 503, type=401, uDC=15.0); _liga("U.3", "v15", "gnd2")
    # a porta e a carga
    poe("R.5", 56, 10, "R", 503, R=10.0); _liga("R.5", "vo", "g"); poe("C.1", 60, 10, "C", 503, C=4.7e-9); _liga("C.1", "g", "gnd2")
    poe("U.4", 66, 10, "U", 503, type=401, uDC=48.0); _liga("U.4", "vdc", "gnd2")
    poe("R.6", 70, 6, "R", 503, R=10.0); _liga("R.6", "vdc", "x"); poe("L.1", 70, 12, "L", 503, L=1e-3); _liga("L.1", "x", "d")
    poe("D.1", 74, 8, "D", 503); _liga("D.1", "d", "vdc")
    poe("S.1", 70, 18, "S", 503); _liga("S.1", "d", "gnd2")
    mede("VOLT.1", 4, 50, "v_g", no1="g", no2="gnd2")
    sinal("SIGNAL.2", 14, 50, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=5.0, f=50.0)
    sinal("GT.1", 24, 50, "GT", saida="g_s", entradas=("v_g", "limiar")); gate("GATE.1", 32, 50, "g_s", "S.1")
    mede("VOLT.2", 40, 44, "v_pwm", no1="p", no2="gnd1"); mede("VOLT.3", 50, 44, "v_o6", no1="o6", no2="gnd2")
    mede("VOLT.4", 40, 50, "v_d", no1="d", no2="gnd2"); mede("AMP.1", 50, 50, "i_L", componente="L.1")
    return dict(dt=10e-9, tfim=1e-3, amostras=20000)


def ci_ina240_meia_ponte():
    """O INA240A2 (aba CI da paleta) lendo a corrente de uma meia ponte com SPWM (24 V, m = 0,8, 60 Hz, portadora de
    20 kHz) numa carga RL (4 Ω e 5 mH) que volta ao meio do barramento (12 V). O shunt de 10 mΩ fica no nó chaveado,
    entre a perna e a carga: as duas entradas sobem e descem 24 V a cada 50 µs, e a saída não vê isso. REF1 no 5 V e REF2
    no GND põem o zero em 2,5 V (a corrente nos dois sentidos); 50 · 10 mΩ = 0,5 V/A. O controle converte a saída de
    volta em ampères: (OUT − 2,5 V) / 0,5."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=24.0); _liga("U.1", "vin", "gnd")
    poe("S.1", 10, 6, "S", 503); _liga("S.1", "vin", "sw")
    poe("S.2", 10, 14, "S", 503); _liga("S.2", "sw", "gnd")
    poe("R.1", 18, 12, "R", 503, R=0.01); _liga("R.1", "sw", "c")
    poe("L.1", 22, 12, "L", 503, L=5e-3); _liga("L.1", "c", "y")
    poe("R.2", 26, 12, "R", 503, R=4.0); _liga("R.2", "y", "m")
    poe("U.2", 30, 12, "U", 503, type=401, uDC=12.0); _liga("U.2", "m", "gnd")
    _ci_regulador("INA240A2", 44, 6, {"IN+": "sw", "IN-": "c", "REF1": "v5", "REF2": "gnd", "VS": "v5", "OUT": "out", "GND": "gnd"})
    poe("U.3", 58, 22, "U", 503, type=401, uDC=5.0); _liga("U.3", "v5", "gnd")
    poe("R.3", 62, 22, "R", 503, R=10e3); _liga("R.3", "out", "gnd")
    g = pontes_spwm((("a", 0.0),), 0.8, 20e3, f=60.0, y=34)
    gate("GATE.1", 26, 34, g["a"][0], "S.1"); gate("GATE.2", 26, 38, g["a"][1], "S.2")
    mede("AMP.1", 4, 50, "i_L", componente="L.1"); mede("VOLT.1", 14, 50, "v_out", no1="out", no2="gnd")
    mede("VOLT.2", 24, 50, "v_sw", no1="sw", no2="gnd")
    sinal("SIGNAL.2", 34, 50, "SIGNAL", saida="zero", type=402, amplMAX=0.0, offset=2.5, f=50.0)
    sinal("SUB.1", 44, 50, "SUB", saida="dv", entradas=("v_out", "zero"))
    sinal("GAIN.1", 54, 50, "GAIN", saida="i_medida", entradas=("dv",), r0=2.0)
    return dict(dt=0.2e-6, tfim=0.04, amostras=20000)


def ci_mc34063_buck():
    """O MC34063 (aba CI da paleta) no abaixador da folha de dados: 25 V → 5 V com 500 mA (10 Ω). O par Darlington (DRC e
    SWC juntos) recebe a corrente pelo shunt de 0,33 Ω do VCC ao IPK (limite de ~0,9 A); o SWE vai ao indutor de 220 µH,
    com um diodo Schottky de roda livre e 470 µF na saída. O divisor de 3,8 kΩ e 1,2 kΩ leva a saída ao CII: 1,25 · (1 +
    3,8/1,2) ≈ 5,2 V. 470 pF no CT. O chip não tem amplificador de erro: liga a chave nos ciclos em que a saída está abaixo
    da referência, e a saída oscila em torno dela."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=25.0); _liga("U.1", "vin", "gnd")
    poe("R.1", 10, 6, "R", 503, R=0.33); _liga("R.1", "vin", "ipk")
    _ci_regulador("MC34063", 22, 6, {"VCC": "vin", "IPK": "ipk", "CII": "fb", "TC": "ct", "DRC": "ipk", "SWC": "ipk", "SWE": "sw", "GND": "gnd"})
    poe("C.1", 16, 22, "C", 503, C=470e-12); _liga("C.1", "ct", "gnd")
    poe("D.1", 34, 22, "D", 503, uF=0.3, rON=0.05); _liga("D.1", "gnd", "sw")
    poe("L.1", 38, 12, "L", 503, L=220e-6); _liga("L.1", "sw", "out")
    poe("C.2", 44, 22, "C", 503, C=470e-6); _liga("C.2", "out", "gnd")
    poe("R.2", 48, 22, "R", 503, R=10.0); _liga("R.2", "out", "gnd")
    poe("R.3", 52, 22, "R", 503, R=3.8e3); _liga("R.3", "out", "fb")
    poe("R.4", 56, 22, "R", 503, R=1.2e3); _liga("R.4", "fb", "gnd")
    mede("VOLT.1", 4, 40, "v_o", no1="out", no2="gnd"); mede("AMP.1", 14, 40, "i_L", componente="L.1")
    mede("VOLT.2", 24, 40, "v_sw", no1="sw", no2="gnd"); mede("VOLT.3", 34, 40, "v_ct", no1="ct", no2="gnd")
    return dict(dt=0.1e-6, tfim=10e-3, amostras=20000)


def ci_ir2110_meia_ponte():
    """O IR2110 (aba CI da paleta) acionando uma meia ponte: um buck síncrono de 48 V para ~24 V a 50 kHz, com bootstrap.
    A lógica (VDD 5 V): HIN e LIN de um PWM com d = 0,5 e ~0,5 µs de tempo morto em cada borda (a portadora triangular contra
    d ∓ 0,025). A saída alta flutua sobre o nó da chave: o capacitor de bootstrap (1 µF) carrega pelo diodo a partir do VCC
    (15 V) quando a chave de baixo conduz; até lá o VBS está abaixo do UVLO e o HO fica parado. As portas: 22 Ω e 6,8 nF
    (a carga de porta de um MOSFET grande, ~100 nC com 15 V; ele liga com a porta acima de 4 V); as chaves têm diodo em antiparalelo (o tempo morto passa por eles). A carga:
    220 µH, 47 µF e 4 Ω."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0)
    poe("S.1", 12, 8, "S", 503); poe("D.1", 16, 8, "D", 501)
    poe("S.2", 12, 14, "S", 503); poe("D.2", 16, 14, "D", 501)
    poe("L.1", 22, 11, "L", 502, L=220e-6); poe("C.1", 26, 14, "C", 503, C=47e-6); poe("R.1", 30, 14, "R", 503, R=4.0)
    fio("vin", (4, 8), (4, 4), (16, 4), (16, 6)); fio("", (12, 6), (12, 4))
    fio("sw", (12, 10), (12, 11), (16, 11), (16, 10)); fio("", (12, 11), (12, 12)); fio("", (16, 11), (16, 12)); fio("", (16, 11), (20, 11))
    fio("o", (24, 11), (30, 11), (30, 12)); fio("", (26, 11), (26, 12))
    fio("gnd", (4, 12), (4, 18), (30, 18), (30, 16)); fio("", (12, 16), (12, 18)); fio("", (16, 16), (16, 18)); fio("", (26, 16), (26, 18))
    ok(api("editor/ci", {"acao": "inserir", "id": "IR2110", "x": 44, "y": 24, "folha": "0"}), "IR2110")
    u = els()["U1"]
    pinos = {t["interno"]: (t["x"], t["y"]) for t in u["terminais"]}
    assert pinos == {"VDD": (43, 25), "HIN": (43, 26), "SD": (43, 27), "LIN": (43, 28), "VSS": (43, 29), "VB": (54, 25), "HO": (54, 26),
                     "VS": (54, 27), "VCC": (54, 28), "LO": (54, 29), "COM": (54, 30)}, pinos
    rot = {"VDD": "vdd", "HIN": "hin", "SD": "gnd", "LIN": "lin", "VSS": "gnd", "VB": "vb", "HO": "ho", "VS": "sw", "VCC": "vcc", "LO": "lo", "COM": "gnd"}
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U1", k, rot[t["interno"]])

    def liga(nome, a, b):
        cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)
    # à esquerda do CI: as fontes da lógica (5 V e as entradas) e do VCC (15 V)
    poe("U.2", 20, 32, "U", 503, type=401, uDC=15.0); liga("U.2", "vcc", "gnd")
    poe("U.3", 25, 32, "U", 503, type=401, uDC=5.0); liga("U.3", "vdd", "gnd")
    poe("U.4", 30, 32, "U", 503); liga("U.4", "hin", "gnd"); ok(api("editor/fonte_sinal", {"nome": "U.4", "sinal": "u_hin"}), "U.4")
    poe("U.5", 35, 32, "U", 503); liga("U.5", "lin", "gnd"); ok(api("editor/fonte_sinal", {"nome": "U.5", "sinal": "u_lin"}), "U.5")
    # à direita: o bootstrap (diodo do VCC ao VB e 1 µF do VB ao nó da chave) e as portas (22 Ω + 6,8 nF)
    poe("D.3", 60, 32, "D", 503); liga("D.3", "vcc", "vb")
    poe("C.2", 65, 32, "C", 503, C=1e-6); liga("C.2", "vb", "sw")
    poe("R.2", 70, 28, "R", 503, R=22.0); liga("R.2", "ho", "gh"); poe("C.3", 70, 36, "C", 503, C=6.8e-9); liga("C.3", "gh", "sw")
    poe("R.3", 75, 28, "R", 503, R=22.0); liga("R.3", "lo", "gl"); poe("C.4", 75, 36, "C", 503, C=6.8e-9); liga("C.4", "gl", "gnd")
    # o PWM com tempo morto: a portadora (0 a 1, 50 kHz) contra d − 0,025 (HIN) e d + 0,025 (LIN), em 0/5 V
    sinal("CONST.1", 4, 44, "CONST", saida="d", const=0.5)
    sinal("SIGNAL.1", 4, 50, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=50e3)
    sinal("SIGNAL.2", 4, 56, "SIGNAL", saida="dt", type=402, amplMAX=0.0, offset=0.025, f=50.0)
    sinal("SUB.1", 14, 44, "SUB", saida="d_h", entradas=("d", "dt")); sinal("ADD.1", 14, 50, "ADD", saida="d_l", entradas=("d", "dt"))
    sinal("GT.1", 22, 44, "GT", saida="h", entradas=("d_h", "portadora")); sinal("GT.2", 22, 50, "GT", saida="l", entradas=("portadora", "d_l"))
    sinal("GAIN.1", 30, 44, "GAIN", saida="u_hin", entradas=("h",), r0=5.0); sinal("GAIN.2", 30, 50, "GAIN", saida="u_lin", entradas=("l",), r0=5.0)
    # as chaves ligam com a porta acima de 4 V (o papel do MOSFET)
    mede("VOLT.1", 84, 6, "v_gh", no1="gh", no2="sw"); mede("VOLT.2", 84, 10, "v_gl", no1="gl", no2="gnd")
    sinal("SIGNAL.3", 84, 14, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.3", 94, 6, "GT", saida="g_h", entradas=("v_gh", "vth")); sinal("GT.4", 94, 10, "GT", saida="g_l", entradas=("v_gl", "vth"))
    gate("GATE.1", 102, 6, "g_h", "S.1"); gate("GATE.2", 102, 10, "g_l", "S.2")
    mede("VOLT.3", 84, 20, "v_sw", no1="sw", no2="gnd"); mede("VOLT.4", 84, 24, "v_bs", no1="vb", no2="sw")
    mede("VOLT.5", 84, 28, "v_o", no1="o", no2="gnd"); mede("AMP.1", 84, 32, "i_L", componente="L.1")
    for canal, sinal_, comp in (("v_gh", "+", "C.3"), ("v_gh", "-", "C.3"), ("v_gl", "+", "C.4"), ("v_gl", "-", "C.4"), ("v_sw", "+", "D.2"),
                                ("v_sw", "-", "D.2"), ("v_bs", "+", "C.2"), ("v_bs", "-", "C.2"), ("v_o", "+", "R.1"), ("v_o", "-", "R.1")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.05e-6, tfim=4e-3, amostras=20000)


def ci_ir2104_meia_ponte():
    """O IR2104 (aba CI da paleta) acionando uma meia ponte com um PWM só: um buck síncrono de 48 V para ~24 V a 50 kHz,
    com bootstrap. O tempo morto vem de dentro do chip (~520 ns). O IN: a portadora (0 a 1) contra d = 0,5, em 0/5 V; o SD
    num 5 V (ativo em 0). O resto como o do IR2110: bootstrap de 1 µF pelo diodo a partir do VCC (15 V), portas de 22 Ω e
    6,8 nF (a chave liga com a porta acima de 4 V), chaves com diodo em antiparalelo; a carga: 220 µH, 47 µF e 4 Ω."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0)
    poe("S.1", 12, 8, "S", 503); poe("D.1", 16, 8, "D", 501)
    poe("S.2", 12, 14, "S", 503); poe("D.2", 16, 14, "D", 501)
    poe("L.1", 22, 11, "L", 502, L=220e-6); poe("C.1", 26, 14, "C", 503, C=47e-6); poe("R.1", 30, 14, "R", 503, R=4.0)
    fio("vin", (4, 8), (4, 4), (16, 4), (16, 6)); fio("", (12, 6), (12, 4))
    fio("sw", (12, 10), (12, 11), (16, 11), (16, 10)); fio("", (12, 11), (12, 12)); fio("", (16, 11), (16, 12)); fio("", (16, 11), (20, 11))
    fio("o", (24, 11), (30, 11), (30, 12)); fio("", (26, 11), (26, 12))
    fio("gnd", (4, 12), (4, 18), (30, 18), (30, 16)); fio("", (12, 16), (12, 18)); fio("", (16, 16), (16, 18)); fio("", (26, 16), (26, 18))
    _ci_regulador("IR2104", 44, 24, {"VCC": "vcc", "IN": "in", "SD": "sd", "COM": "gnd", "VB": "vb", "HO": "ho", "VS": "sw", "LO": "lo"})

    def liga(nome, a, b):
        cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)
    poe("U.2", 20, 32, "U", 503, type=401, uDC=15.0); liga("U.2", "vcc", "gnd")
    poe("U.3", 25, 32, "U", 503, type=401, uDC=5.0); liga("U.3", "sd", "gnd")
    poe("U.4", 30, 32, "U", 503); liga("U.4", "in", "gnd"); ok(api("editor/fonte_sinal", {"nome": "U.4", "sinal": "u_in"}), "U.4")
    poe("D.3", 60, 32, "D", 503); liga("D.3", "vcc", "vb")
    poe("C.2", 65, 32, "C", 503, C=1e-6); liga("C.2", "vb", "sw")
    poe("R.2", 70, 28, "R", 503, R=22.0); liga("R.2", "ho", "gh"); poe("C.3", 70, 36, "C", 503, C=6.8e-9); liga("C.3", "gh", "sw")
    poe("R.3", 75, 28, "R", 503, R=22.0); liga("R.3", "lo", "gl"); poe("C.4", 75, 36, "C", 503, C=6.8e-9); liga("C.4", "gl", "gnd")
    sinal("CONST.1", 4, 44, "CONST", saida="d", const=0.5)
    sinal("SIGNAL.1", 4, 50, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=50e3)
    sinal("GT.1", 14, 44, "GT", saida="pwm", entradas=("d", "portadora"))
    sinal("GAIN.1", 22, 44, "GAIN", saida="u_in", entradas=("pwm",), r0=5.0)
    mede("VOLT.1", 84, 6, "v_gh", no1="gh", no2="sw"); mede("VOLT.2", 84, 10, "v_gl", no1="gl", no2="gnd")
    sinal("SIGNAL.3", 84, 14, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.3", 94, 6, "GT", saida="g_h", entradas=("v_gh", "vth")); sinal("GT.4", 94, 10, "GT", saida="g_l", entradas=("v_gl", "vth"))
    gate("GATE.1", 102, 6, "g_h", "S.1"); gate("GATE.2", 102, 10, "g_l", "S.2")
    mede("VOLT.3", 84, 20, "v_sw", no1="sw", no2="gnd"); mede("VOLT.4", 84, 24, "v_bs", no1="vb", no2="sw")
    mede("VOLT.5", 84, 28, "v_o", no1="o", no2="gnd"); mede("AMP.1", 84, 32, "i_L", componente="L.1")
    mede("VOLT.6", 84, 36, "v_in", no1="in", no2="gnd")
    return dict(dt=0.05e-6, tfim=6e-3, amostras=20000)


def ci_irs2153_meia_ponte():
    """O IRS2153D (aba CI da paleta) numa meia ponte autoscilante ligada direto no barramento: 310 V (dois capacitores de
    100 µF, o ponto médio m), o VCC pelo RVCC de 56 kΩ (~1,7 W) com 0,47 µF; RT 13,7 kΩ e CT 1 nF (~50 kHz, 50%, 1,1 µs de
    tempo morto); bootstrap de 100 nF pelo FET de dentro. Portas de 10 Ω e 1 nF (a chave liga com a porta acima de 4 V),
    chaves com diodo em antiparalelo. A carga, do nó da chave ao ponto médio: 1 mH e 100 Ω (a corrente atrasada passa
    pelos diodos no tempo morto). Aos 2 ms um transistor puxa o CT para o terra por 0,5 ms: o chip para e volta sozinho."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=310.0); _liga("U.1", "bus", "gnd")
    poe("C.1", 8, 6, "C", 503, C=100e-6); _liga("C.1", "bus", "m"); poe("C.2", 8, 14, "C", 503, C=100e-6); _liga("C.2", "m", "gnd")
    poe("S.1", 16, 6, "S", 503); _liga("S.1", "bus", "sw"); poe("D.1", 20, 6, "D", 503); _liga("D.1", "sw", "bus")
    poe("S.2", 16, 14, "S", 503); _liga("S.2", "sw", "gnd"); poe("D.2", 20, 14, "D", 503); _liga("D.2", "gnd", "sw")
    poe("L.1", 26, 10, "L", 503, L=1e-3); _liga("L.1", "sw", "x"); poe("R.1", 30, 10, "R", 503, R=100.0); _liga("R.1", "x", "m")
    _ci_regulador("IRS2153D", 44, 24, {"VCC": "vcc", "RT": "rt", "CT": "ct", "COM": "gnd", "LO": "lo", "VS": "sw", "HO": "ho", "VB": "vb"})
    poe("R.2", 30, 26, "R", 503, R=56e3); _liga("R.2", "bus", "vcc"); poe("C.3", 34, 30, "C", 503, C=0.47e-6); _liga("C.3", "vcc", "gnd")
    poe("R.3", 30, 34, "R", 503, R=13.7e3); _liga("R.3", "rt", "ct"); poe("C.4", 34, 38, "C", 503, C=1e-9); _liga("C.4", "ct", "gnd")
    poe("S.3", 38, 38, "S", 503, rON=10.0); _liga("S.3", "ct", "gnd")
    poe("C.5", 60, 26, "C", 503, C=0.1e-6); _liga("C.5", "vb", "sw")
    poe("R.4", 64, 24, "R", 503, R=10.0); _liga("R.4", "ho", "gh"); poe("C.6", 64, 30, "C", 503, C=1e-9); _liga("C.6", "gh", "sw")
    poe("R.5", 68, 24, "R", 503, R=10.0); _liga("R.5", "lo", "gl"); poe("C.7", 68, 30, "C", 503, C=1e-9); _liga("C.7", "gl", "gnd")
    # o desligamento: um pulso de 0,5 ms aos 2 ms no transistor do CT (a fonte de 100 Hz, d = 0,05, fase de 2 ms)
    sinal("SIGNAL.1", 4, 44, "SIGNAL", saida="desliga", type=404, amplMAX=1.0, offset=0.0, f=100.0, d=0.05, phase=72.0)
    gate("GATE.3", 14, 44, "desliga", "S.3")
    mede("VOLT.1", 84, 6, "v_gh", no1="gh", no2="sw"); mede("VOLT.2", 84, 10, "v_gl", no1="gl", no2="gnd")
    sinal("SIGNAL.2", 84, 14, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.1", 94, 6, "GT", saida="g_h", entradas=("v_gh", "vth")); sinal("GT.2", 94, 10, "GT", saida="g_l", entradas=("v_gl", "vth"))
    gate("GATE.1", 102, 6, "g_h", "S.1"); gate("GATE.2", 102, 10, "g_l", "S.2")
    mede("VOLT.3", 84, 20, "v_sw", no1="sw", no2="gnd"); mede("AMP.1", 84, 24, "i_L", componente="L.1")
    mede("VOLT.4", 84, 28, "v_cc", no1="vcc", no2="gnd"); mede("VOLT.5", 84, 32, "v_ct", no1="ct", no2="gnd")
    return dict(dt=0.05e-6, tfim=5e-3, amostras=20000)


def ci_tc4420_boost():
    """O TC4420 (aba CI da paleta) acionando o MOSFET de um boost de 12 V para ~24 V a 100 kHz, a partir de um PWM de 3,3 V
    (d = 0,5). O VDD vem da própria entrada (12 V); a porta: 2,2 Ω e 4,7 nF (a chave liga com a porta acima de 4 V). O
    boost: 100 µH, diodo, 22 µF e 24 Ω."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=12.0); _liga("U.1", "vin", "gnd")
    poe("L.1", 10, 6, "L", 503, L=100e-6); _liga("L.1", "vin", "sw")
    poe("S.1", 16, 12, "S", 503); _liga("S.1", "sw", "gnd")
    poe("D.1", 22, 6, "D", 503); _liga("D.1", "sw", "o")
    poe("C.1", 28, 12, "C", 503, C=22e-6); _liga("C.1", "o", "gnd")
    poe("R.1", 32, 12, "R", 503, R=24.0); _liga("R.1", "o", "gnd")
    _ci_regulador("TC4420", 44, 24, {"IN": "in", "GND": "gnd", "VDD": "vin", "OUT": "out"})
    poe("U.2", 30, 26, "U", 503); _liga("U.2", "in", "gnd")
    sinal("CONST.1", 4, 36, "CONST", saida="d", const=0.5)
    sinal("SIGNAL.1", 4, 42, "SIGNAL", saida="portadora", type=403, amplMAX=0.5, offset=0.5, f=100e3)
    sinal("GT.1", 14, 36, "GT", saida="pwm", entradas=("d", "portadora"))
    sinal("GAIN.1", 22, 36, "GAIN", saida="u_in", entradas=("pwm",), r0=3.3)
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_in"}), "U.2")
    poe("R.2", 56, 26, "R", 503, R=2.2); _liga("R.2", "out", "g")
    poe("C.2", 60, 26, "C", 503, C=4.7e-9); _liga("C.2", "g", "gnd")
    mede("VOLT.1", 4, 50, "v_in", no1="in", no2="gnd"); mede("VOLT.2", 14, 50, "v_g", no1="g", no2="gnd")
    mede("VOLT.3", 24, 50, "v_sw", no1="sw", no2="gnd"); mede("VOLT.4", 34, 50, "v_o", no1="o", no2="gnd")
    mede("AMP.1", 44, 50, "i_L", componente="L.1")
    sinal("SIGNAL.2", 54, 50, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=4.0, f=50.0)
    sinal("GT.2", 64, 50, "GT", saida="g_s", entradas=("v_g", "vth")); gate("GATE.1", 74, 50, "g_s", "S.1")
    return dict(dt=0.02e-6, tfim=8e-3, amostras=20000)


def ci_lm358_lm393_corrente():
    """Condicionamento de sinal com dois CIs da paleta: a corrente de uma carga (uma triangular de 0 a 2 A, 200 Hz) passa
    por um shunt de 0,1 Ω; o LM358 amplifica a queda por 21 (não inversor, 10 kΩ e 200 kΩ: 2,1 V/A) e o LM393 compara com
    2,5 V (um divisor do 5 V): acima de ~1,19 A o alarme (coletor aberto com 10 kΩ ao 5 V) vai a 0. Os dois CIs com 12 V."""
    poe("I.1", 4, 10, "I", 503); _liga("I.1", "gnd", "s")
    sinal("SIGNAL.1", 4, 40, "SIGNAL", saida="i_ref", type=403, amplMAX=1.0, offset=1.0, f=200.0)
    ok(api("editor/fonte_sinal", {"nome": "I.1", "sinal": "i_ref"}), "I.1")
    poe("R.1", 10, 10, "R", 503, R=0.1); _liga("R.1", "s", "gnd")
    poe("U.1", 16, 10, "U", 503, type=401, uDC=12.0); _liga("U.1", "vcc", "gnd")
    poe("U.2", 22, 10, "U", 503, type=401, uDC=5.0); _liga("U.2", "v5", "gnd")
    _ci_regulador("LM358", 40, 6, {"1IN+": "s", "1IN-": "fb", "1OUT": "amp", "2IN+": "gnd", "2IN-": "x2", "2OUT": "x2", "VCC": "vcc", "GND": "gnd"})
    poe("R.2", 30, 22, "R", 503, R=10e3); _liga("R.2", "fb", "gnd")
    poe("R.3", 34, 22, "R", 503, R=200e3); _liga("R.3", "amp", "fb")
    poe("R.4", 38, 22, "R", 503, R=10e3); _liga("R.4", "x2", "gnd")
    ok(api("editor/ci", {"acao": "inserir", "id": "LM393", "x": 60, "y": 6, "folha": "0"}), "LM393")
    u = els()["U2"]
    rot = {"1IN+": "ref", "1IN-": "amp", "1OUT": "alarme", "2IN+": "gnd", "2IN-": "v5", "2OUT": "x3", "VCC": "vcc", "GND": "gnd"}
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U2", k, rot[t["interno"]])
    poe("R.5", 50, 22, "R", 503, R=10e3); _liga("R.5", "v5", "ref")
    poe("R.6", 54, 22, "R", 503, R=10e3); _liga("R.6", "ref", "gnd")
    poe("R.7", 58, 22, "R", 503, R=10e3); _liga("R.7", "v5", "alarme")
    poe("R.8", 62, 22, "R", 503, R=10e3); _liga("R.8", "v5", "x3")
    mede("AMP.1", 4, 46, "i_carga", componente="R.1"); mede("VOLT.1", 14, 46, "v_amp", no1="amp", no2="gnd")
    mede("VOLT.2", 24, 46, "v_ref", no1="ref", no2="gnd"); mede("VOLT.3", 34, 46, "v_alarme", no1="alarme", no2="gnd")
    return dict(dt=1e-6, tfim=20e-3, amostras=20000)


def ci_tl072_filtro():
    """O TL072 (aba CI da paleta) recuperando o seno de um PWM: um PWM bipolar de ±10 V a 10 kHz (o seno de 60 Hz com
    m = 0,8 contra uma triangular) passa por um filtro passa-baixas Butterworth de 4ª ordem de ~1 kHz, duas seções
    Sallen-Key de ganho 1 (uma em cada amp-op), com R = 10 kΩ e capacitores comerciais: 18 nF / 15 nF (Q ≈ 0,55) e
    39 nF / 6,8 nF (Q ≈ 1,2). A 60 Hz passa o seno de 8 V; a 10 kHz o filtro tira ~80 dB. O TL072 com ±15 V."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=15.0); _liga("U.1", "vp", "gnd")
    poe("U.2", 8, 10, "U", 503, type=401, uDC=15.0); _liga("U.2", "gnd", "vn")
    poe("U.3", 12, 10, "U", 503); _liga("U.3", "pwm", "gnd")
    poe("R.1", 18, 6, "R", 503, R=10e3); _liga("R.1", "pwm", "a1"); poe("R.2", 22, 6, "R", 503, R=10e3); _liga("R.2", "a1", "b1")
    poe("C.1", 18, 14, "C", 503, C=18e-9); _liga("C.1", "a1", "f1"); poe("C.2", 22, 14, "C", 503, C=15e-9); _liga("C.2", "b1", "gnd")
    poe("R.3", 28, 6, "R", 503, R=10e3); _liga("R.3", "f1", "a2"); poe("R.4", 32, 6, "R", 503, R=10e3); _liga("R.4", "a2", "b2")
    poe("C.3", 28, 14, "C", 503, C=39e-9); _liga("C.3", "a2", "o"); poe("C.4", 32, 14, "C", 503, C=6.8e-9); _liga("C.4", "b2", "gnd")
    poe("R.5", 36, 10, "R", 503, R=10e3); _liga("R.5", "o", "gnd")
    _ci_regulador("TL072", 44, 24, {"1IN+": "b1", "1IN-": "f1", "1OUT": "f1", "2IN+": "b2", "2IN-": "o", "2OUT": "o", "VCC+": "vp", "VCC-": "vn"})
    # o PWM: o seno de 60 Hz (0,8) contra a triangular de 10 kHz (±1), em ±10 V
    sinal("SIGNAL.1", 4, 36, "SIGNAL", saida="ref", type=402, amplMAX=0.8, offset=0.0, f=60.0)
    sinal("SIGNAL.2", 4, 42, "SIGNAL", saida="portadora", type=403, amplMAX=1.0, offset=0.0, f=10e3)
    sinal("GT.1", 14, 36, "GT", saida="p", entradas=("ref", "portadora"))
    sinal("GAIN.1", 22, 36, "GAIN", saida="p20", entradas=("p",), r0=20.0)
    sinal("CONST.1", 22, 42, "CONST", saida="dez", const=10.0)
    sinal("SUB.1", 30, 36, "SUB", saida="u_pwm", entradas=("p20", "dez"))
    ok(api("editor/fonte_sinal", {"nome": "U.3", "sinal": "u_pwm"}), "U.3")
    sinal("GAIN.2", 30, 42, "GAIN", saida="v_ref", entradas=("ref",), r0=10.0)
    mede("VOLT.1", 4, 50, "v_pwm", no1="pwm", no2="gnd"); mede("VOLT.2", 14, 50, "v_f1", no1="f1", no2="gnd")
    mede("VOLT.3", 24, 50, "v_o", no1="o", no2="gnd")
    return dict(dt=0.5e-6, tfim=60e-3, amostras=20000)


def ci_lm324_lm339_pwm():
    """Um modulador PWM analógico com dois CIs da paleta, numa fonte só de 12 V: o LM339 (comparador 1, com histerese) e o
    LM324 (amp-op 1, integrador de 100 kΩ e 4,7 nF) formam um oscilador de onda triangular de 3 a 9 V e ~1 kHz; o comparador
    2 compara o triângulo com 7,2 V (um divisor) e dá um PWM de ~70 %; o amp-op 2 é um passa-baixas Sallen-Key de 2ª ordem
    de ~100 Hz (10 kΩ, 220 nF e 100 nF) que devolve a média do PWM. O amp-op 4 segura a meia fonte (6 V) do divisor; o
    amp-op 3 e os comparadores 3 e 4 sobram, com as entradas presas, como se faz no chip."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=12.0); _liga("U.1", "vcc", "gnd")
    poe("R.1", 10, 6, "R", 503, R=10e3); _liga("R.1", "vcc", "h"); poe("R.2", 10, 14, "R", 503, R=10e3); _liga("R.2", "h", "gnd")
    poe("R.3", 16, 6, "R", 503, R=100e3); _liga("R.3", "sq", "n1"); poe("C.1", 16, 14, "C", 503, C=4.7e-9); _liga("C.1", "n1", "tri")
    poe("R.4", 22, 6, "R", 503, R=10e3); _liga("R.4", "tri", "sp"); poe("R.5", 22, 14, "R", 503, R=20e3); _liga("R.5", "sq", "sp")
    poe("R.6", 28, 6, "R", 503, R=1e3); _liga("R.6", "vcc", "sq")
    poe("R.7", 34, 6, "R", 503, R=10e3); _liga("R.7", "vcc", "r"); poe("R.8", 34, 14, "R", 503, R=15e3); _liga("R.8", "r", "gnd")
    poe("R.9", 40, 6, "R", 503, R=1e3); _liga("R.9", "vcc", "pwm")
    poe("R.10", 46, 6, "R", 503, R=10e3); _liga("R.10", "pwm", "a"); poe("R.11", 50, 6, "R", 503, R=10e3); _liga("R.11", "a", "b")
    poe("C.2", 46, 14, "C", 503, C=220e-9); _liga("C.2", "a", "media"); poe("C.3", 50, 14, "C", 503, C=100e-9); _liga("C.3", "b", "gnd")
    _ci_regulador("LM324", 30, 26, {"1IN+": "vm", "1IN-": "n1", "1OUT": "tri", "2IN+": "b", "2IN-": "media", "2OUT": "media",
                                    "3IN+": "vm", "3IN-": "x3", "3OUT": "x3", "4IN+": "h", "4IN-": "vm", "4OUT": "vm", "VCC": "vcc", "GND": "gnd"})
    ok(api("editor/ci", {"acao": "inserir", "id": "LM339", "x": 48, "y": 26, "folha": "0"}), "LM339")
    u = els()["U2"]
    rot = {"1IN+": "sp", "1IN-": "vm", "1OUT": "sq", "2IN+": "r", "2IN-": "tri", "2OUT": "pwm", "3IN+": "gnd", "3IN-": "vm",
           "3OUT": "gnd", "4IN+": "gnd", "4IN-": "vm", "4OUT": "gnd", "VCC": "vcc", "GND": "gnd"}
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U2", k, rot[t["interno"]])
    mede("VOLT.1", 4, 44, "v_tri", no1="tri", no2="gnd"); mede("VOLT.2", 14, 44, "v_ref", no1="r", no2="gnd")
    mede("VOLT.3", 24, 44, "v_pwm", no1="pwm", no2="gnd"); mede("VOLT.4", 34, 44, "v_media", no1="media", no2="gnd")
    return dict(dt=1e-6, tfim=30e-3, amostras=20000)


def ci_acs712_chopper():
    """O ACS712-20A (aba CI da paleta) medindo a corrente de um chopper de 24 V a 20 kHz numa carga RL (4 Ω e 1 mH, com diodo
    de roda livre). O caminho da corrente fica entre a fonte e a carga, isolado do lado do sensor (5 V). 10 nF no FILTER
    baixam a banda para ~8 kHz e tiram a ondulação do PWM; o controle converte a saída de volta em ampères:
    (VIOUT − 2,5 V) / 0,1 V/A."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=24.0); _liga("U.1", "vin", "gnd")
    poe("S.1", 10, 6, "S", 503); _liga("S.1", "vin", "x")
    poe("D.1", 16, 12, "D", 503); _liga("D.1", "gnd", "x")
    poe("R.1", 22, 12, "R", 503, R=4.0); _liga("R.1", "c", "y")
    poe("L.1", 26, 12, "L", 503, L=1e-3); _liga("L.1", "y", "gnd")
    _ci_regulador("ACS712-20A", 40, 6, {"IP+": "x", "IP-": "c", "VCC": "v5", "VIOUT": "out", "FILTER": "filt", "GND": "gnd5"})
    poe("U.2", 52, 22, "U", 503, type=401, uDC=5.0); _liga("U.2", "v5", "gnd5")
    poe("C.1", 56, 22, "C", 503, C=10e-9); _liga("C.1", "filt", "gnd5")
    poe("R.2", 60, 22, "R", 503, R=10e3); _liga("R.2", "out", "gnd5")
    poe("R.3", 64, 22, "R", 503, R=1e6); _liga("R.3", "gnd5", "gnd")
    sinal("SIGNAL.1", 4, 36, "SIGNAL", saida="g_pwm", type=404, amplMAX=1.0, offset=0.0, f=20e3, d=0.5)
    gate("GATE.1", 14, 36, "g_pwm", "S.1")
    mede("AMP.1", 4, 44, "i_carga", componente="R.1"); mede("VOLT.1", 14, 44, "v_out", no1="out", no2="gnd5")
    sinal("SIGNAL.2", 24, 44, "SIGNAL", saida="zero", type=402, amplMAX=0.0, offset=2.5, f=50.0)
    sinal("SUB.1", 34, 44, "SUB", saida="dv", entradas=("v_out", "zero"))
    sinal("GAIN.1", 44, 44, "GAIN", saida="i_medida", entradas=("dv",), r0=10.0)
    return dict(dt=0.1e-6, tfim=10e-3, amostras=20000)


def ci_amc1301_shunt():
    """O AMC1301 (aba CI da paleta) lendo um shunt de 10 mΩ em série com a carga de um chopper de 48 V a 20 kHz (4 Ω e
    1 mH, com diodo de roda livre). O shunt fica depois da chave: o lado de entrada do AMC1301 (GND1 no shunt, VDD1 de uma
    fonte isolada de 5 V) sobe e desce 48 V a cada ciclo, e a saída diferencial (8,2 · 10 mΩ = 82 mV/A) não vê isso. O
    controle converte a saída de volta em ampères: (OUTP − OUTN) / 0,082."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=48.0); _liga("U.1", "vin", "gnd")
    poe("S.1", 10, 6, "S", 503); _liga("S.1", "vin", "sw")
    poe("D.1", 16, 12, "D", 503); _liga("D.1", "gnd", "sw")
    poe("R.1", 22, 12, "R", 503, R=0.01); _liga("R.1", "sw", "c")
    poe("R.2", 26, 12, "R", 503, R=4.0); _liga("R.2", "c", "y")
    poe("L.1", 30, 12, "L", 503, L=1e-3); _liga("L.1", "y", "gnd")
    _ci_regulador("AMC1301", 44, 6, {"VDD1": "vdd1", "INP": "sw", "INN": "c", "GND1": "c", "VDD2": "v5", "OUTP": "op", "OUTN": "on", "GND2": "gnd"})
    poe("U.2", 40, 22, "U", 503, type=401, uDC=5.0); _liga("U.2", "vdd1", "c")
    poe("U.3", 58, 22, "U", 503, type=401, uDC=5.0); _liga("U.3", "v5", "gnd")
    # as entradas do ADC (10 kΩ em cada saída; sem uma peça no nó o Gecko também não mediria um rótulo que só toca o CI)
    poe("R.3", 62, 22, "R", 503, R=10e3); _liga("R.3", "op", "gnd")
    poe("R.4", 66, 22, "R", 503, R=10e3); _liga("R.4", "on", "gnd")
    sinal("SIGNAL.1", 4, 36, "SIGNAL", saida="g_pwm", type=404, amplMAX=1.0, offset=0.0, f=20e3, d=0.5)
    gate("GATE.1", 14, 36, "g_pwm", "S.1")
    mede("AMP.1", 4, 44, "i_carga", componente="R.2"); mede("VOLT.1", 14, 44, "v_sw", no1="sw", no2="gnd")
    mede("VOLT.2", 24, 44, "v_outp", no1="op", no2="gnd"); mede("VOLT.3", 34, 44, "v_outn", no1="on", no2="gnd")
    sinal("SUB.1", 44, 44, "SUB", saida="v_dif", entradas=("v_outp", "v_outn"))
    sinal("GAIN.1", 54, 44, "GAIN", saida="i_medida", entradas=("v_dif",), r0=1 / 0.082)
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
    poe("U.1", 4, 10, "U", 503, type=402, uMAX=12 * 2 ** 0.5, f=60.0, phase=0.0); _liga("U.1", "ac1", "ac0")
    poe("R.1", 8, 10, "R", 503, R=0.5); _liga("R.1", "ac0", "ac2")
    poe("D.1", 14, 6, "D", 503); _liga("D.1", "ac1", "p"); poe("D.2", 18, 6, "D", 503); _liga("D.2", "ac2", "p")
    poe("D.3", 14, 14, "D", 503); _liga("D.3", "n", "ac1"); poe("D.4", 18, 14, "D", 503); _liga("D.4", "n", "ac2")
    poe("C.1", 24, 10, "C", 503, C=2200e-6); _liga("C.1", "p", "n")
    poe("C.2", 28, 10, "C", 503, C=0.33e-6); _liga("C.2", "p", "n")
    _ci_regulador("7805", 34, 8, {"IN": "p", "GND": "n", "OUT": "o"})
    poe("C.3", 46, 10, "C", 503, C=0.1e-6); _liga("C.3", "o", "n")
    poe("R.2", 50, 10, "R", 503, R=10.0); _liga("R.2", "o", "n")
    poe("S.1", 54, 8, "S", 503); _liga("S.1", "o", "x"); poe("R.3", 54, 14, "R", 503, R=10.0); _liga("R.3", "x", "n")
    sinal("SIGNAL.1", 4, 24, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=10.0, d=0.5, phase=180.0)
    gate("GATE.1", 14, 24, "carga", "S.1")
    mede("VOLT.1", 24, 24, "v_in", no1="p", no2="n"); mede("VOLT.2", 24, 28, "v_o", no1="o", no2="n")
    mede("AMP.1", 34, 24, "i_1", componente="R.2"); mede("AMP.2", 34, 28, "i_2", componente="R.3")
    sinal("ADD.1", 44, 24, "ADD", saida="i_o", entradas=("i_1", "i_2"))
    # a potência no 7805: (v_in − v_o) · i_o (o consumo de ~4 mA fica de fora)
    sinal("SUB.1", 44, 30, "SUB", saida="v_reg", entradas=("v_in", "v_o")); sinal("MUL.1", 52, 30, "MUL", saida="p_reg", entradas=("v_reg", "i_o"))
    return dict(dt=1e-6, tfim=0.1, amostras=20000)


def ci_reguladores_simetrica():
    """Uma fonte simétrica com dois reguladores da aba CI: um transformador de 18 + 18 V eficazes com derivação central
    (duas fontes de 60 Hz em fase, com 0,5 Ω cada), uma ponte de diodos que dá os dois trilhos (+ e −, 2200 µF cada) e, em
    cada um, um regulador: o 7815 dá +15 V e o LM337 dá −1,25 V · (1 + 1,3 kΩ / 120 Ω) − 65 µA · 1,3 kΩ ≈ −14,9 V (com 1 µF na
    saída, o da folha). 30 Ω de carga em cada lado (0,5 A). A ondulação de ~2 V dos trilhos some nas duas saídas."""
    poe("U.1", 4, 6, "U", 503, type=402, uMAX=18 * 2 ** 0.5, f=60.0, phase=0.0); _liga("U.1", "a0", "gnd")
    poe("U.2", 4, 14, "U", 503, type=402, uMAX=18 * 2 ** 0.5, f=60.0, phase=0.0); _liga("U.2", "gnd", "b0")
    poe("R.1", 8, 6, "R", 503, R=0.5); _liga("R.1", "a0", "a"); poe("R.2", 8, 14, "R", 503, R=0.5); _liga("R.2", "b0", "b")
    poe("D.1", 14, 6, "D", 503); _liga("D.1", "a", "p"); poe("D.2", 18, 6, "D", 503); _liga("D.2", "b", "p")
    poe("D.3", 14, 14, "D", 503); _liga("D.3", "n", "a"); poe("D.4", 18, 14, "D", 503); _liga("D.4", "n", "b")
    poe("C.1", 24, 6, "C", 503, C=2200e-6); _liga("C.1", "p", "gnd"); poe("C.2", 24, 14, "C", 503, C=2200e-6); _liga("C.2", "gnd", "n")
    poe("C.3", 28, 6, "C", 503, C=0.33e-6); _liga("C.3", "p", "gnd"); poe("C.4", 28, 14, "C", 503, C=1e-6); _liga("C.4", "gnd", "n")
    _ci_regulador("7815", 34, 2, {"IN": "p", "GND": "gnd", "OUT": "op"})
    ok(api("editor/ci", {"acao": "inserir", "id": "LM337", "x": 34, "y": 16, "folha": "0"}), "LM337")
    u = els()["U2"]
    rot = {"IN": "n", "ADJ": "adj", "OUT": "on"}
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U2", k, rot[t["interno"]])
    poe("C.5", 46, 6, "C", 503, C=0.1e-6); _liga("C.5", "op", "gnd"); poe("R.3", 50, 6, "R", 503, R=30.0); _liga("R.3", "op", "gnd")
    poe("R.4", 46, 22, "R", 503, R=120.0); _liga("R.4", "on", "adj"); poe("R.5", 46, 28, "R", 503, R=1.3e3); _liga("R.5", "adj", "gnd")
    poe("C.6", 50, 22, "C", 503, C=1e-6); _liga("C.6", "gnd", "on"); poe("R.6", 54, 22, "R", 503, R=30.0); _liga("R.6", "on", "gnd")
    mede("VOLT.1", 4, 36, "v_mais", no1="p", no2="gnd"); mede("VOLT.2", 14, 36, "v_menos", no1="n", no2="gnd")
    mede("VOLT.3", 24, 36, "v_o_mais", no1="op", no2="gnd"); mede("VOLT.4", 34, 36, "v_o_menos", no1="on", no2="gnd")
    return dict(dt=1e-6, tfim=0.1, amostras=20000)


def ci_lm317_ajustavel():
    """O LM317 (aba CI da paleta) numa fonte ajustável: 15 V na entrada, R1 = 240 Ω do OUT ao ADJ e R2 = 1,2 kΩ do ADJ ao
    terra: V_o = 1,25 V · (1 + R2/R1) + 50 µA · R2 ≈ 7,56 V. 1 µF na saída, 15 Ω de carga (0,5 A). Aos 10 ms
    entram 2 Ω em paralelo: a carga pede ~4 A e o limite de corrente (~2,3 A) segura a corrente; a tensão cai."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=15.0); _liga("U.1", "in", "gnd")
    poe("C.1", 10, 10, "C", 503, C=0.1e-6); _liga("C.1", "in", "gnd")
    _ci_regulador("LM317", 16, 8, {"IN": "in", "ADJ": "adj", "OUT": "o"})
    poe("R.1", 28, 8, "R", 503, R=240.0); _liga("R.1", "o", "adj")
    poe("R.2", 28, 16, "R", 503, R=1200.0); _liga("R.2", "adj", "gnd")
    poe("C.3", 34, 10, "C", 503, C=1e-6); _liga("C.3", "o", "gnd")
    poe("R.3", 38, 10, "R", 503, R=15.0); _liga("R.3", "o", "gnd")
    poe("S.1", 42, 8, "S", 503); _liga("S.1", "o", "x"); poe("R.4", 42, 14, "R", 503, R=2.0); _liga("R.4", "x", "gnd")
    sinal("SIGNAL.1", 4, 24, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.5, phase=180.0)
    gate("GATE.1", 14, 24, "carga", "S.1")
    mede("VOLT.1", 24, 24, "v_o", no1="o", no2="gnd"); mede("VOLT.2", 24, 28, "v_adj", no1="adj", no2="gnd")
    mede("AMP.1", 34, 24, "i_1", componente="R.3"); mede("AMP.2", 34, 28, "i_2", componente="R.4")
    sinal("ADD.1", 44, 24, "ADD", saida="i_o", entradas=("i_1", "i_2"))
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
    poe("U.1", 4, 10, "U", 503, type=401, uDC=5.0); _liga("U.1", "vcc", "gnd")
    _ci_74("74HC14", 12, 6, {"VCC": "vcc", "GND": "gnd", "1A": "osc", "1Y": "clk", "2A": "gnd", "3A": "gnd", "4A": "gnd", "5A": "gnd", "6A": "gnd"}, "U1")
    poe("R.1", 22, 20, "R", 503, R=10e3); _liga("R.1", "clk", "osc")
    poe("C.1", 12, 20, "C", 503, C=10e-9); _liga("C.1", "osc", "gnd")
    _ci_74("74HC74", 30, 6, {"VCC": "vcc", "GND": "gnd", "1D": "fqn", "1CLK": "clk", "1PRE": "vcc", "1CLR": "vcc", "1Q": "fq", "1QN": "fqn",
                             "2D": "gnd", "2CLK": "gnd", "2PRE": "vcc", "2CLR": "vcc"}, "U2")
    _ci_74("74HC08", 48, 6, {"VCC": "vcc", "GND": "gnd", "1A": "fq", "1B": "en", "1Y": "fa", "2A": "fqn", "2B": "en", "2Y": "fb",
                             "3A": "gnd", "3B": "gnd", "4A": "gnd", "4B": "gnd"}, "U3")
    poe("U.2", 4, 20, "U", 503); _liga("U.2", "en", "gnd")
    sinal("SIGNAL.1", 4, 30, "SIGNAL", saida="u_en", type=404, amplMAX=5.0, offset=0.0, f=125.0, d=0.5, phase=45.0)
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_en"}), "U.2")
    poe("R.2", 60, 20, "R", 503, R=1e3); _liga("R.2", "fa", "gnd")
    poe("R.3", 64, 20, "R", 503, R=1e3); _liga("R.3", "fb", "gnd")
    # o Q vai de um CI ao outro e a nenhuma peça: o Gecko só mede um rótulo que toca uma peça (100 kΩ, como uma ponta de
    # osciloscópio)
    poe("R.4", 40, 20, "R", 503, R=100e3); _liga("R.4", "fq", "gnd")
    mede("VOLT.1", 4, 36, "v_osc", no1="osc", no2="gnd"); mede("VOLT.2", 14, 36, "v_clk", no1="clk", no2="gnd")
    mede("VOLT.3", 24, 36, "v_q", no1="fq", no2="gnd"); mede("VOLT.4", 34, 36, "v_en", no1="en", no2="gnd")
    mede("VOLT.5", 44, 36, "v_fa", no1="fa", no2="gnd"); mede("VOLT.6", 54, 36, "v_fb", no1="fb", no2="gnd")
    return dict(dt=0.1e-6, tfim=4e-3, amostras=20000)


def ci_tlp250_igbt():
    """O TLP250 (aba CI da paleta) acionando um IGBT: um chopper de 100 V a 10 kHz numa carga RL (10 Ω e 1 mH, com diodo de
    roda livre). O lado do microcontrolador (um PWM de 0/5 V com d = 0,6 e 330 Ω no LED: ~10 mA) tem o terra próprio, só
    ligado ao da potência pelo isolamento do chip; a saída tem uma fonte isolada de 15 V sobre o emissor. A porta: 10 Ω e
    10 nF (o IGBT conduz com a porta acima de 7 V)."""
    poe("U.1", 4, 10, "U", 503, type=401, uDC=100.0); _liga("U.1", "vdc", "gnd")
    poe("R.1", 12, 6, "R", 503, R=10.0); _liga("R.1", "vdc", "x")
    poe("L.1", 12, 12, "L", 503, L=1e-3); _liga("L.1", "x", "c")
    poe("D.1", 18, 9, "D", 503); _liga("D.1", "c", "vdc")
    poe("IGBT.1", 24, 14, "IGBT", 503); _liga("IGBT.1", "c", "gnd")
    _ci_regulador("TLP250", 40, 8, {"A": "a", "K": "k", "VCC": "vcc", "VO": "vo", "GND": "gnd"})
    poe("U.2", 30, 26, "U", 503); _liga("U.2", "p", "k")
    sinal("SIGNAL.1", 4, 30, "SIGNAL", saida="u_pwm", type=404, amplMAX=5.0, offset=0.0, f=10e3, d=0.6)
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_pwm"}), "U.2")
    poe("R.2", 34, 26, "R", 503, R=330.0); _liga("R.2", "p", "a")
    poe("U.3", 52, 26, "U", 503, type=401, uDC=15.0); _liga("U.3", "vcc", "gnd")
    poe("R.3", 56, 26, "R", 503, R=10.0); _liga("R.3", "vo", "g")
    poe("C.1", 60, 26, "C", 503, C=10e-9); _liga("C.1", "g", "gnd")
    mede("VOLT.1", 4, 36, "v_pwm", no1="p", no2="k"); mede("VOLT.2", 14, 36, "v_ge", no1="g", no2="gnd")
    mede("VOLT.3", 24, 36, "v_ce", no1="c", no2="gnd"); mede("AMP.1", 34, 36, "i_carga", componente="L.1")
    sinal("SIGNAL.2", 44, 36, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=7.0, f=50.0)
    sinal("GT.1", 54, 36, "GT", saida="g_igbt", entradas=("v_ge", "vth")); gate("GATE.1", 64, 36, "g_igbt", "IGBT.1")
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
    ok(api("editor/ci", {"acao": "inserir", "id": "TL494", "x": 44, "y": 26, "folha": "0"}), "TL494")
    u = els()["U1"]
    rot = {"1IN+": "p1", "1IN-": "m1", "FEEDBACK": "fb", "DTC": "dtc", "2IN+": "s", "2IN-": "il", "REF": "ref", "OUTCTRL": "gnd",
           "C1": "cq", "E1": "gnd", "C2": "cq", "E2": "gnd", "VCC": "vin", "CT": "ct", "RT": "rt", "GND": "gnd"}
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U1", k, rot[t["interno"]])

    def liga(nome, a, b):
        cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)
    # em cima, a potência: a entrada, a chave, o diodo, o filtro, a carga com o shunt e a sobrecarga
    poe("U.1", 4, 8, "U", 503, type=401, uDC=32.0); liga("U.1", "vin", "gnd")
    poe("S.1", 9, 8, "S", 503); liga("S.1", "vin", "sw")
    poe("D.1", 14, 8, "D", 503); liga("D.1", "gnd", "sw")
    poe("L.1", 19, 8, "L", 503, L=150e-6); liga("L.1", "sw", "o")
    poe("C.1", 24, 8, "C", 503, C=220e-6); liga("C.1", "o", "ce")
    poe("R.1", 29, 8, "R", 503, R=0.074); liga("R.1", "ce", "gnd")
    poe("R.2", 34, 8, "R", 503, R=0.5); liga("R.2", "o", "s")
    poe("S.2", 39, 8, "S", 503); liga("S.2", "o", "x")
    poe("R.3", 44, 8, "R", 503, R=0.5); liga("R.3", "x", "s")
    poe("R.4", 49, 8, "R", 503, R=0.1); liga("R.4", "s", "gnd")
    # à esquerda do CI: a realimentação de tensão (em cima), o limite de corrente e o oscilador (no meio), a partida suave (embaixo)
    poe("R.5", 14, 26, "R", 503, R=5.1e3); liga("R.5", "o", "p1")
    poe("R.6", 19, 26, "R", 503, R=5.1e3); liga("R.6", "p1", "gnd")
    poe("R.7", 24, 26, "R", 503, R=5.1e3); liga("R.7", "ref", "r25")
    poe("R.8", 29, 26, "R", 503, R=5.1e3); liga("R.8", "r25", "gnd")
    poe("R.9", 34, 26, "R", 503, R=510.0); liga("R.9", "r25", "m1")
    poe("R.10", 39, 26, "R", 503, R=51e3); liga("R.10", "fb", "m1")
    poe("R.11", 14, 33, "R", 503, R=4e3); liga("R.11", "ref", "il")
    poe("R.12", 19, 33, "R", 503, R=1e3); liga("R.12", "il", "gnd")
    poe("R.13", 24, 33, "R", 503, R=62e3); liga("R.13", "rt", "gnd")
    poe("C.2", 29, 33, "C", 503, C=1e-9); liga("C.2", "ct", "gnd")
    poe("C.3", 14, 40, "C", 503, C=2.2e-6); liga("C.3", "ref", "dtc")
    poe("R.14", 19, 40, "R", 503, R=10e3); liga("R.14", "ref", "dtc")
    poe("R.15", 24, 40, "R", 503, R=1e3); liga("R.15", "dtc", "gnd")
    # à direita: a base do PNP (100 Ω ao 32 V, 270 Ω até os coletores do CI)
    poe("R.16", 60, 26, "R", 503, R=100.0); liga("R.16", "vin", "b")
    poe("R.17", 65, 26, "R", 503, R=270.0); liga("R.17", "b", "cq")
    # o acionamento: mais de 2 V entre o 32 V e a base liga a chave; a sobrecarga a partir dos 15 ms
    mede("VOLT.1", 64, 40, "v_b", no1="vin", no2="b")
    sinal("SIGNAL.1", 64, 44, "SIGNAL", saida="limiar", type=402, amplMAX=0.0, offset=2.0, f=50.0)
    sinal("GT.1", 74, 42, "GT", saida="g_s", entradas=("v_b", "limiar")); gate("GATE.1", 82, 42, "g_s", "S.1")
    sinal("SIGNAL.2", 64, 50, "SIGNAL", saida="sobre", type=404, amplMAX=1.0, offset=0.0, f=20.0, d=0.5, phase=108.0)
    gate("GATE.2", 74, 50, "sobre", "S.2")
    mede("VOLT.2", 64, 56, "v_o", no1="o", no2="gnd"); mede("AMP.1", 64, 60, "i_L", componente="L.1")
    mede("AMP.2", 64, 64, "i_carga", componente="R.4")
    mede("VOLT.3", 74, 56, "v_fb", no1="fb", no2="gnd"); mede("VOLT.4", 74, 60, "v_dtc", no1="dtc", no2="gnd")
    mede("VOLT.5", 74, 64, "v_ct", no1="ct", no2="gnd")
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
    ok(api("editor/ci", {"acao": "inserir", "id": "LM2596-ADJ", "x": 40, "y": 24, "folha": "0"}), "LM2596-ADJ")
    u = els()["U1"]
    rot = {"VIN": "vin", "OUTPUT": "sw", "GND": "gnd", "FB": "fb", "ONOFF": "on"}
    for k, t in enumerate(u["terminais"]):
        cmd("INNODE", "U1", k, rot[t["interno"]])

    def liga(nome, a, b):
        cmd("INNODE", nome, 0, a); cmd("OUTNODE", nome, 0, b)
    # em cima, a potência: a entrada, o diodo, o filtro (com o ESR), a carga e o degrau
    poe("U.1", 4, 8, "U", 503, type=401, uDC=20.0); liga("U.1", "vin", "gnd")
    poe("D.1", 9, 8, "D", 503, uF=0.4, rON=0.03); liga("D.1", "gnd", "sw")
    poe("L.1", 14, 8, "L", 503, L=33e-6); liga("L.1", "sw", "o")
    poe("C.1", 19, 8, "C", 503, C=220e-6); liga("C.1", "o", "ce")
    poe("R.1", 24, 8, "R", 503, R=0.05); liga("R.1", "ce", "gnd")
    poe("R.2", 29, 8, "R", 503, R=10.0); liga("R.2", "o", "gnd")
    poe("S.1", 34, 8, "S", 503); liga("S.1", "o", "x")
    poe("R.3", 39, 8, "R", 503, R=10.0 / 3); liga("R.3", "x", "gnd")
    # o divisor do FB e o ON/OFF (uma fonte controlada pelo sinal lógico)
    poe("R.4", 54, 22, "R", 503, R=3.09e3); liga("R.4", "o", "fb")
    poe("R.5", 54, 30, "R", 503, R=1e3); liga("R.5", "fb", "gnd")
    poe("U.2", 30, 26, "U", 503); liga("U.2", "on", "gnd")
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_on"}), "U.2")
    sinal("SIGNAL.1", 4, 40, "SIGNAL", saida="liga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.95, phase=18.0)
    sinal("NOT.1", 14, 40, "NOT", saida="desliga", entradas=("liga",))
    sinal("GAIN.1", 22, 40, "GAIN", saida="u_on", entradas=("desliga",), r0=5.0)
    sinal("SIGNAL.2", 4, 46, "SIGNAL", saida="carga", type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.2, phase=108.0)
    gate("GATE.1", 14, 46, "carga", "S.1")
    mede("VOLT.1", 64, 40, "v_o", no1="o", no2="gnd"); mede("AMP.1", 64, 44, "i_L", componente="L.1")
    mede("VOLT.2", 64, 48, "v_sw", no1="sw", no2="gnd"); mede("VOLT.3", 64, 52, "v_on", no1="on", no2="gnd")
    for canal, sinal_, comp in (("v_o", "+", "R.2"), ("v_o", "-", "R.2"), ("v_sw", "+", "D.1"), ("v_sw", "-", "D.1"),
                                ("v_on", "+", "U.2"), ("v_on", "-", "U.2")):
        ok(api("editor/ponta", {"canal": canal, "sinal": sinal_, "componente": comp}), f"ponta {canal}")
    return dict(dt=0.05e-6, tfim=0.01, amostras=20000)


def ci_tca785_ponte():
    """O TCA785 (aba CI da paleta) disparando uma ponte monofásica de quatro tiristores: 127 V, 60 Hz, carga RL (10 Ω e
    100 mH). O chip se sincroniza com a rede por 1 MΩ no VSYNC; R9 = 60,4 kΩ e C10 = 47 nF dão uma rampa de ~1200 V/s (de
    0,2 a ~10 V em cada meia onda): V11 = 3,5 V dispara em ~2,8 ms, α ≈ 61°. Q2 dispara T1 e T2 (meia onda positiva), Q1
    dispara T3 e T4 (negativa); 150 pF no C12 dão pulsos de ~120 µs. Cada porta é um resistor de 200 Ω (a corrente de
    porta); o tiristor conduz com a tensão dele acima de 1 V. Com a corrente contínua na carga: V_dc = 0,9·127·cos α ≈ 56 V."""
    poe("U.1", 4, 10, "U", 503, type=402, uMAX=179.6, f=60.0, phase=0.0); _liga("U.1", "a", "n")
    for k, (an, ca, x, y) in enumerate((("a", "p", 14, 6), ("neg", "n", 20, 12), ("n", "p", 20, 6), ("neg", "a", 14, 12))):
        poe(f"THYR.{k + 1}", x, y, "THYR", 501); _liga(f"THYR.{k + 1}", an, ca)
    poe("R.1", 28, 6, "R", 503, R=10.0); _liga("R.1", "p", "y")
    poe("L.1", 28, 12, "L", 503, L=0.1); _liga("L.1", "y", "neg")
    _ci_regulador("TCA785", 44, 6, {"VS": "vs", "GND": "n", "VSYNC": "s", "V11": "v11", "R9": "r9", "C10": "c10", "I": "inh",
                                    "L": "l", "C12": "c12", "Q1": "q1", "Q2": "q2", "Q1N": "q1n", "Q2N": "q2n", "QU": "qu",
                                    "QZ": "qz", "VREF": "vref"})
    poe("U.2", 36, 26, "U", 503, type=401, uDC=15.0); _liga("U.2", "vs", "n")
    poe("R.2", 40, 26, "R", 503, R=1e6); _liga("R.2", "a", "s")
    poe("U.3", 44, 26, "U", 503, type=401, uDC=3.5); _liga("U.3", "v11", "n")
    poe("R.3", 48, 26, "R", 503, R=60.4e3); _liga("R.3", "r9", "n")
    poe("C.1", 52, 26, "C", 503, C=47e-9); _liga("C.1", "c10", "n")
    poe("C.2", 56, 26, "C", 503, C=150e-12); _liga("C.2", "c12", "n")
    poe("R.4", 60, 26, "R", 503, R=10e3); _liga("R.4", "vs", "inh")
    poe("R.5", 64, 26, "R", 503, R=200.0); _liga("R.5", "q2", "n")
    poe("R.6", 68, 26, "R", 503, R=200.0); _liga("R.6", "q1", "n")
    mede("VOLT.1", 4, 34, "v_ac", no1="a", no2="n"); mede("VOLT.2", 14, 34, "v_dc", no1="p", no2="neg")
    mede("AMP.1", 24, 34, "i_dc", componente="L.1"); mede("VOLT.3", 34, 34, "v_rampa", no1="c10", no2="n")
    mede("VOLT.4", 44, 34, "v_q2", no1="q2", no2="n"); mede("VOLT.5", 54, 34, "v_q1", no1="q1", no2="n")
    sinal("SIGNAL.1", 4, 42, "SIGNAL", saida="vth", type=402, amplMAX=0.0, offset=1.0, f=50.0)
    sinal("GT.1", 14, 42, "GT", saida="g_pos", entradas=("v_q2", "vth")); sinal("GT.2", 14, 46, "GT", saida="g_neg", entradas=("v_q1", "vth"))
    gate("GATE.1", 24, 42, "g_pos", "THYR.1"); gate("GATE.2", 30, 42, "g_pos", "THYR.2")
    gate("GATE.3", 24, 46, "g_neg", "THYR.3"); gate("GATE.4", 30, 46, "g_neg", "THYR.4")
    return dict(dt=1e-6, tfim=0.08, amostras=16000)


def ci_moc_triac():
    """O MOC3021 e o MOC3041 (aba CI da paleta) acionando dois TRIACs de potência na rede de 127 V, 60 Hz, cada um com uma
    carga de 50 Ω. O lado do microcontrolador (5 V por 220 Ω em cada LED: ~17 mA, acima dos 15 mA garantidos) tem o
    terra próprio; o sinal liga aos 4,2 ms, no pico da rede. O MOC3021 dispara na hora (a corrente da carga pula para
    ~3,6 A); o MOC3041 espera a próxima passagem por zero (8,3 ms) e liga sem degrau. Cada TRIAC de potência: dois
    tiristores em antiparalelo; 180 Ω entre o MT2 dele e o do MOC (a corrente de porta) e 47 Ω no lugar da porta: ele
    conduz com mais de 30 mA (1,4 V nos 47 Ω)."""
    poe("U.1", 4, 10, "U", 503, type=402, uMAX=179.6, f=60.0, phase=0.0); _liga("U.1", "ac", "n")
    sinal("SIGNAL.1", 4, 40, "SIGNAL", saida="sq", type=404, amplMAX=5.0, offset=0.0, f=1.0, d=0.5)
    sinal("DELAY.1", 12, 40, "DELAY", saida="u_led", entradas=("sq",), T=4.2e-3)
    poe("U.2", 4, 26, "U", 503); _liga("U.2", "p", "k")
    ok(api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_led"}), "U.2")
    for j, (ident, x0) in enumerate((("MOC3021", 14), ("MOC3041", 46)), start=1):
        poe(f"R.{j}", x0, 6, "R", 503, R=50.0); _liga(f"R.{j}", "ac", f"m{j}")
        poe(f"THYR.{2 * j - 1}", x0 + 6, 12, "THYR", 501); _liga(f"THYR.{2 * j - 1}", f"m{j}", "n")
        poe(f"THYR.{2 * j}", x0 + 10, 12, "THYR", 501); _liga(f"THYR.{2 * j}", "n", f"m{j}")
        poe(f"R.{2 + j}", x0 + 16, 6, "R", 503, R=180.0); _liga(f"R.{2 + j}", f"m{j}", f"o{j}")
        poe(f"R.{4 + j}", x0 + 20, 12, "R", 503, R=47.0); _liga(f"R.{4 + j}", f"g{j}", "n")
        poe(f"R.{6 + j}", x0, 26, "R", 503, R=220.0); _liga(f"R.{6 + j}", "p", f"a{j}")
        ok(api("editor/ci", {"acao": "inserir", "id": ident, "x": x0 + 8, "y": 22, "folha": "0"}), ident)
        u = f"U{j}"; e = els()[u]; rot = {"A": f"a{j}", "K": "k", "MT2": f"o{j}", "MT1": f"g{j}"}
        assert e.get("ci") == ident and sorted(t["interno"] for t in e["terminais"]) == sorted(rot), e
        for k, t in enumerate(e["terminais"]):
            cmd("INNODE", u, k, rot[t["interno"]])
        num = ident[3:]
        mede(f"AMP.{j}", 4 + 10 * (j - 1), 34, f"i_{num}", componente=f"R.{j}")
        mede(f"VOLT.{j}", 24 + 10 * (j - 1), 34, f"v_g{j}", no1=f"g{j}", no2="n")
        yy = 44 + 8 * (j - 1)
        sinal(f"SIGNAL.{2 * j}", 4, yy, "SIGNAL", saida=f"lim{j}", type=402, amplMAX=0.0, offset=1.4, f=50.0)
        sinal(f"SIGNAL.{2 * j + 1}", 4, yy + 4, "SIGNAL", saida=f"mlim{j}", type=402, amplMAX=0.0, offset=-1.4, f=50.0)
        sinal(f"GT.{2 * j - 1}", 12, yy, "GT", saida=f"gp{j}", entradas=(f"v_g{j}", f"lim{j}"))
        sinal(f"GT.{2 * j}", 12, yy + 4, "GT", saida=f"gn{j}", entradas=(f"mlim{j}", f"v_g{j}"))
        sinal(f"OR.{j}", 20, yy, "OR", saida=f"g_triac{j}", entradas=(f"gp{j}", f"gn{j}"))
        gate(f"GATE.{2 * j - 1}", 28, yy, f"g_triac{j}", f"THYR.{2 * j - 1}"); gate(f"GATE.{2 * j}", 34, yy, f"g_triac{j}", f"THYR.{2 * j}")
    mede("VOLT.3", 44, 34, "v_ac", no1="ac", no2="n"); mede("VOLT.4", 54, 34, "v_led", no1="p", no2="k")
    return dict(dt=1e-6, tfim=0.05, amostras=10000)


MONTA = {"buck": buck, "buck_degrau": buck_degrau, "buck_pi_blocos": buck_pi_blocos, "buck_termico": buck_termico, "boost": boost, "buck_boost": buck_boost, "retificador_trifasico": retificador, "inversor_ponte_completa": inversor,
         "inversor_trifasico": inversor_trifasico, "inversor_meia_ponte": inversor_meia_ponte, "ponte_h_cc": ponte_h_cc,
         "retificador_monofasico": retificador_monofasico, "retificador_trifasico_controlado": retificador_controlado,
         "motor_cc": motor_cc, "motor_cc_blocos": motor_cc_blocos, "pmsm": pmsm, "555_astavel": ci_555_astavel, "sg3525_buck": ci_sg3525_buck, "pc817_isolado": ci_pc817_isolado, "tl431_shunt": ci_tl431_shunt, "uc3843_boost": ci_uc3843_boost, "ir2110_meia_ponte": ci_ir2110_meia_ponte, "7805_fonte": ci_7805_fonte, "lm317_ajustavel": ci_lm317_ajustavel, "74hc_logica": ci_74hc_logica, "tlp250_igbt": ci_tlp250_igbt, "ir2104_meia_ponte": ci_ir2104_meia_ponte, "tc4420_boost": ci_tc4420_boost, "lm358_lm393_corrente": ci_lm358_lm393_corrente, "acs712_chopper": ci_acs712_chopper, "amc1301_shunt": ci_amc1301_shunt, "tca785_ponte": ci_tca785_ponte, "moc_triac": ci_moc_triac, "tl494_buck": ci_tl494_buck, "lm2596_buck": ci_lm2596_buck, "irs2153_meia_ponte": ci_irs2153_meia_ponte, "tl072_filtro": ci_tl072_filtro, "lm324_lm339_pwm": ci_lm324_lm339_pwm, "reguladores_simetrica": ci_reguladores_simetrica, "uc3844_flyback": ci_uc3844_flyback, "6n137_hcpl3120_acionamento": ci_6n137_hcpl3120_acionamento, "ina240_meia_ponte": ci_ina240_meia_ponte, "mc34063_buck": ci_mc34063_buck}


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
