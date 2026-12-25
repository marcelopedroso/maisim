"""A fonte triangular sem deriva (instância de teste 7201; outra com um config/teste.env trocado). O Gecko somava a triangular passo a
passo e a cortava em ±amplitude: a soma quase nunca cai em cima do pico, então cada meio período durava um número inteiro de
passos, muitas vezes um a mais. A portadora de 20 kHz com passo de 1 µs (a do motor_cc_blocos) tinha 52 passos por período
em vez de 50 (19,2 kHz) e um PWM com d = 0,3 ficava alto 16 de 52 passos (0,31); 60 Hz com passo de 1 µs tinha 16 668 µs de
período em vez de 16 666,7 (0,029° por ciclo); e a partida era achada em passos de 1/1000 do período (até 0,36°). O patch
0020 tira a onda dos ciclos contados a partir do tempo, como o 0019 fez com a retangular. Confere, com uma amostra por passo,
em duas rodadas (passo de 1 µs por 200 ms; passo de 0,1 µs por 20 ms):
- cada amostra de cada triangular (60 Hz a 30° com d = 0,5, 60 Hz a 75° com d = 0,3, a portadora de 20 kHz de 0 a 1 e, na
  de 0,1 µs, uma de 20 kHz a 45°) é a triangular exata no instante da amostra, a menos de um milésimo do que ela anda num
  passo (o valor gravado em t é o do passo anterior, como o seno, que o teste confere; e o valor de um passo é o do fim
  dele, como antes: a portadora que não derivava, como a de 20 kHz com 0,5 µs, continua onde estava);
- o PWM g = d ≥ portadora tem o número exato de passos em todo ciclo: 50 por período e 15 altos com d = 0,3 a 1 µs; 500 e
  250 com d = 0,5 a 0,1 µs (o cruzamento cai em cima de um passo: conta no mesmo passo em todo ciclo).
E numa terceira rodada, de 9,4 milhões de passos de 0,1 µs (0,94 s), gravada a cada 250 passos, em cima dos cruzamentos: a
portadora é a exata em n·Δt, e o PWM e uma retangular de 20 kHz trocam de valor no passo certo em todo ciclo. O Gecko soma o
tempo passo a passo, e a soma passa de um milésimo de passo de n·Δt no passo 7 153 446 (0,715 s): as duas fontes contam o tempo
em passos inteiros.
Antes (o Gecko sem o 0020): a portadora de 1 µs errava até 1 inteiro (o dobro da amplitude) e o PWM tinha 52 passos; a
de 60 Hz errava 27 passos do que ela anda num passo no fim; a de 45° a 0,1 µs, meio passo."""
import json, os, time, urllib.request
from pathlib import Path
import numpy as np
RAIZ_PROJ = str(Path(__file__).resolve().parents[2])   # a raiz do projeto (validacao → simu → raiz)
from _servidor import SIMU_URL  # noqa: E402
B = SIMU_URL + "/maisim/simu/"
def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None, headers={"Content-Type": "application/json"})
    try: return json.loads(urllib.request.urlopen(q, timeout=300).read())
    except urllib.error.HTTPError as e: return {"ERRO": e.code, **json.loads(e.read() or b"{}")}
falhas = total = 0
def ok(c, t):
    global falhas, total; print(("OK   " if c else "FALHA"), t); falhas += (not c); total += 1
c = lambda op, *a: api("editor/cmd", {"op": op, "args": list(a)})


def exata(s, a, d):
    """A triangular exata em ciclos s: sobe pelo meio em s = 0, do fundo ao topo em d do período, e desce no resto."""
    u = np.mod(s + d / 2, 1.0)
    return np.where(u < d, -a + 2 * a * u / d, a - 2 * a * (u - d) / (1 - d))


def sinal(nome, saida, x, **par):
    r = c("CREATE", nome, x, 30, "SIGNAL"); ok(not r.get("erro"), f"CREATE {nome} {r.get('erro', '')}")
    for p, v in par.items():
        c("SETP", nome, p, v)
    c("OUTNODE", nome, 0, saida)


def rodada(dt, tfim, tris, pwm):
    """tris: (saída, f, fase em graus, d, amplitude, offset); pwm: (o nível d, a saída da portadora, passos por período,
    passos altos)."""
    api("editor/novo", {"modo": "descartar"})
    for a in (("U.1", 10, 10, "U"), ("R.1", 20, 10, "R")):              # um circuito mínimo: a rodada precisa de um
        r = c("CREATE", *a); ok(not r.get("erro"), f"CREATE {a[0]} {r.get('erro', '')}")
    c("INNODE", "U.1", 0, "a"); c("OUTNODE", "U.1", 0, "gnd"); c("INNODE", "R.1", 0, "a"); c("OUTNODE", "R.1", 0, "gnd")
    c("SETP", "U.1", "uDC", 1.0); c("SETP", "R.1", "R", 1.0)
    for k, (saida, f, fase, d, a, off) in enumerate(tris):
        sinal(f"SIGNAL.{k + 1}", saida, 10 + 10 * k, type=403, amplMAX=a, offset=off, f=f, phase=fase, d=d)
    sinal("SIGNAL.8", "seno", 70, type=402, amplMAX=1.0, offset=0.0, f=60.0, phase=30.0)   # a referência do passo da gravação
    nivel, portadora, _, _ = pwm                                         # o nível fixo: um seno sem amplitude (um CONST vira atuação)
    sinal("SIGNAL.9", "nivel", 80, type=402, amplMAX=0.0, offset=nivel, f=60.0)
    r = c("CREATE", "GE.1", 90, 30, "GE"); ok(not r.get("erro"), f"CREATE GE.1 {r.get('erro', '')}")
    c("INNODE", "GE.1", 0, "nivel"); c("INNODE", "GE.1", 1, portadora); c("OUTNODE", "GE.1", 0, "g")
    api("editor/controle", {"controle": {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": []}})
    j = api("editor/rodar", {"dt": str(dt), "tfim": str(tfim), "nome": "gerador_triangular_api", "amostras": str(int(round(tfim / dt)) + 1)})
    while j.get("estado") in ("rodando", "pausada", "preparando"): time.sleep(0.3); j = api("editor/rodada")
    ok(j.get("estado") == "fim", f"Δt = {dt * 1e6:g} µs: rodada até o fim ({j.get('estado')} {j.get('erro', '')})")
    if j.get("estado") != "fim":
        return None
    p = j["arquivo"] if os.path.isabs(j["arquivo"]) else os.path.join(RAIZ_PROJ, j["arquivo"])
    z = np.load(p); t = z["t"]
    ok(abs((t[1] - t[0]) - dt) < 1e-12 * dt / 1e-6, f"Δt = {dt * 1e6:g} µs: uma amostra por passo ({(t[1] - t[0]) * 1e6:.3f} µs)")
    if "seno" in z:
        e = np.abs(z["seno"][5:] - np.sin(2 * np.pi * 60 * (t[5:] - dt) - np.radians(30))).max()
        ok(e < 1e-9, f"Δt = {dt * 1e6:g} µs: o seno gravado em t é o do passo anterior, sin(ωt − ωΔt − φ) (diferença máxima {e:.1e})")
    else:
        ok(False, f"Δt = {dt * 1e6:g} µs: seno na gravação")
    for saida, f, fase, d, a, off in tris:
        if saida not in z:
            ok(False, f"{saida} na gravação"); continue
        passo = 2 * a * f * dt / min(d, 1 - d)                           # o que a triangular anda num passo (a subida mais íngreme)
        e = np.abs(z[saida] - off - exata(f * t - fase / 360, a, d))
        # o milésimo de passo da regra do cruzamento, mais o erro do tempo que o Gecko soma passo a passo (até ~1e-5 passo
        # nestas rodadas)
        ok(e.max() <= 1.01e-3 * passo + 1e-9,
           f"Δt = {dt * 1e6:g} µs, {saida} ({f:g} Hz, {fase:g}°, d = {d:g}): a triangular exata no instante de cada amostra, a "
           f"menos de {e.max() / passo:.1e} do que ela anda num passo (até 1e-3); no último ciclo {e[t >= t[-1] - 1 / f].max() / passo:.1e}")
    nivel, portadora, periodo, altos = pwm
    g = z["g"] > 0.5 if "g" in z else np.zeros(1, bool)
    sobe = np.where(g[1:] & ~g[:-1])[0] + 1
    per = np.diff(sobe)
    alto = [int(g[s0:s1].sum()) for s0, s1 in zip(sobe[:-1], sobe[1:])]
    ok(len(per) > 10 and set(per.tolist()) == {periodo} and set(alto) == {altos},
       f"Δt = {dt * 1e6:g} µs: o PWM g = {nivel:g} ≥ {portadora} com {periodo} passos por período em todos os {len(per)} ciclos "
       f"(achados: {sorted(set(per.tolist()))}) e {altos} altos em cada um (achados: {sorted(set(alto))})")
    return p


def rodada_longa():
    """9,4 milhões de passos de 0,1 µs (0,94 s), gravados a cada 250 passos: as amostras caem em cima dos cruzamentos do
    PWM de 20 kHz (500 passos por período) e das bordas de uma retangular de 20 kHz a 359,28° (um passo antes do 0°). O
    Gecko soma o tempo passo a passo, e a soma se afasta de n·Δt: passa de um milésimo de passo no passo 7 153 446
    (0,715 s). As duas fontes contam o tempo em passos inteiros; com o tempo somado, a partir daí a portadora se afastava
    da exata e um cruzamento ou uma borda pulava para o passo seguinte."""
    api("editor/novo", {"modo": "descartar"})
    for a in (("U.1", 10, 10, "U"), ("R.1", 20, 10, "R")):
        r = c("CREATE", *a); ok(not r.get("erro"), f"CREATE {a[0]} {r.get('erro', '')}")
    c("INNODE", "U.1", 0, "a"); c("OUTNODE", "U.1", 0, "gnd"); c("INNODE", "R.1", 0, "a"); c("OUTNODE", "R.1", 0, "gnd")
    c("SETP", "U.1", "uDC", 1.0); c("SETP", "R.1", "R", 1.0)
    sinal("SIGNAL.1", "portadora", 10, type=403, amplMAX=0.5, offset=0.5, f=20e3, phase=0.0, d=0.5)
    sinal("SIGNAL.2", "ret", 20, type=404, amplMAX=1.0, offset=0.0, f=20e3, phase=359.28, d=0.5)
    sinal("SIGNAL.9", "nivel", 80, type=402, amplMAX=0.0, offset=0.5, f=60.0)
    r = c("CREATE", "GE.1", 90, 30, "GE"); ok(not r.get("erro"), f"CREATE GE.1 {r.get('erro', '')}")
    c("INNODE", "GE.1", 0, "nivel"); c("INNODE", "GE.1", 1, "portadora"); c("OUTNODE", "GE.1", 0, "g")
    api("editor/controle", {"controle": {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": []}})
    dt, n, cada = 1e-7, 9400000, 250
    t0 = time.time()
    j = api("editor/rodar", {"dt": str(dt), "tfim": str(n * dt), "nome": "gerador_triangular_longa", "amostras": str(n // cada)})
    while j.get("estado") in ("rodando", "pausada", "preparando"): time.sleep(0.5); j = api("editor/rodada")
    ok(j.get("estado") == "fim", f"0,94 s com Δt = 0,1 µs: rodada até o fim em {time.time() - t0:.0f} s ({j.get('estado')} {j.get('erro', '')})")
    if j.get("estado") != "fim":
        return None
    p = j["arquivo"] if os.path.isabs(j["arquivo"]) else os.path.join(RAIZ_PROJ, j["arquivo"])
    z = np.load(p); t = z["t"]
    k = np.rint(t / dt)                                  # o passo de cada amostra
    ok(len(t) > 30000 and set(np.diff(k).tolist()) == {cada}, f"uma amostra a cada {cada} passos ({sorted(set(np.diff(k).tolist()))[:3]}, {len(t)} amostras)")
    if not all(x in z for x in ("portadora", "ret", "g")):
        ok(False, "portadora, ret e g na gravação"); return p
    # o valor gravado em t é o do passo anterior, e o valor de um passo da triangular é o do fim dele: a onda em t, mais o
    # milésimo de passo da regra do cruzamento
    passo = 2 * 0.5 * 20e3 * dt / 0.5
    # (menos a amostra de t = 0: a avaliação do estado inicial, com passo 0, sem o milésimo de passo)
    e = np.abs(z["portadora"] - 0.5 - exata(20e3 * k * dt + 1e-3 * 20e3 * dt, 0.5, 0.5))[1:]
    tarde = k[1:] * dt > 0.715
    ok(e.max() <= 1e-4 * passo,
       f"a portadora é a triangular exata em n·Δt em todas as amostras: a menos de {e.max() / passo:.1e} do que ela anda num "
       f"passo (até 1e-4); depois de 0,715 s {e[tarde].max() / passo:.1e}")
    ok(np.abs(z["portadora"][1:] - 0.5).max() < 2e-3 * passo, "as amostras caem em cima dos cruzamentos (a portadora a 0,5 nelas)")
    par = (k.astype(np.int64) // cada) % 2 == 0                 # a amostra de um passo múltiplo de 500
    errados = lambda x, esperado: np.where((x[1:] > 0.5) != esperado[1:])[0] + 1
    for nome, esperado, conta in (("g", ~par, "o PWM g = 0,5 ≥ portadora sobe no passo do cruzamento da descida da portadora "
                                                  "e desce no da subida"),
                                  ("ret", par, "a retangular sobe e desce no passo da borda")):
        ruins = errados(z[nome], esperado)
        ok(len(ruins) == 0, f"{conta}, em todos os {len(t) - 1} cruzamentos" + (
            f": {len(ruins)} errados, o primeiro em {t[ruins[0]]:.4f} s" if len(ruins) else ""))
    return p


feitas = []
try:
    feitas.append(rodada_longa())
    feitas.append(rodada(1e-6, 0.2, (("t30", 60.0, 30.0, 0.5, 1.0, 0.0), ("t75", 60.0, 75.0, 0.3, 1.0, 0.0),
                                    ("portadora", 20e3, 0.0, 0.5, 0.5, 0.5)), (0.3, "portadora", 50, 15)))
    feitas.append(rodada(1e-7, 0.02, (("t30", 60.0, 30.0, 0.5, 1.0, 0.0), ("t45", 20e3, 45.0, 0.5, 1.0, 0.0),
                                     ("portadora", 20e3, 0.0, 0.5, 0.5, 0.5)), (0.5, "portadora", 500, 250)))
finally:
    api("editor/novo", {"modo": "descartar"})
    import shutil
    for p in feitas:
        if p:
            shutil.rmtree(os.path.dirname(p), ignore_errors=True)
print(f"\n{total - falhas}/{total}")
raise SystemExit(1 if falhas else 0)
