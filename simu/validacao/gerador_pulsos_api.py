"""O gerador de pulsos retangular sem atraso (instância de teste 7201; outra com um config/teste.env trocado). O gerador do Gecko
integrava uma triangular passo a passo e a cortava em ±1: cada meio período durava um número inteiro de passos (60 Hz com
passo de 1 µs: período de 16 668 µs em vez de 16 666,7 µs, 0,029° de atraso por ciclo), e a partida era achada em passos de
1/1000 do período (até 0,36° de atraso). Achado no vídeo da ponte de Graetz com motor CC (22/12/2026): no fim de 200 ms o
disparo de um tiristor vinha 0,4° a 0,7° atrasado, e com 0,5 Ω na armadura a corrente saía 2 A abaixo da conta. O patch 0019
tira a onda da fase acumulada no tempo. Confere, com passo de 1 µs e uma amostra por passo: três geradores de 60 Hz com
pulsos de 90° (fases 15°, 75° e 135°, as do disparo de uma ponte de seis pulsos) sobem em cada um dos 12 ciclos no passo
certo e ficam altos 90°; um de 50 Hz com fase −30° e razão cíclica 0,6 também (a fase negativa e outra frequência). "No
passo certo": o valor gravado em t é o do passo anterior (o seno do Gecko, que sempre saiu do tempo, também: o teste confere
isso nele), então a subida aparece entre um e dois passos depois do instante exato, sem crescer de um ciclo para o outro.
Antes, para a fase de 75°: 0,25° (12 µs) no 1º ciclo e 0,55° (26 µs) no último."""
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
DT, TFIM = 1e-6, 0.2
GER = (("g15", 60.0, 15.0, 0.25), ("g75", 60.0, 75.0, 0.25), ("g135", 60.0, 135.0, 0.25), ("g50", 50.0, -30.0, 0.6))
api("editor/novo", {"modo": "descartar"})
for a in (("U.1", 10, 10, "U"), ("R.1", 20, 10, "R")):                  # um circuito mínimo: a rodada precisa de um
    r = c("CREATE", *a); ok(not r.get("erro"), f"CREATE {a[0]} {r.get('erro', '')}")
c("INNODE", "U.1", 0, "a"); c("OUTNODE", "U.1", 0, "gnd"); c("INNODE", "R.1", 0, "a"); c("OUTNODE", "R.1", 0, "gnd")
c("SETP", "U.1", "uDC", 1.0); c("SETP", "R.1", "R", 1.0)
for k, (nome, f, fase, d) in enumerate(GER):
    s = f"SIGNAL.{k + 1}"
    r = c("CREATE", s, 10 + 10 * k, 30, "SIGNAL"); ok(not r.get("erro"), f"CREATE {s} {r.get('erro', '')}")
    for p, v in (("type", 404), ("amplMAX", 1.0), ("offset", 0.0), ("f", f), ("phase", fase), ("d", d)):
        c("SETP", s, p, v)
    c("OUTNODE", s, 0, nome)
r = c("CREATE", "SIGNAL.9", 60, 30, "SIGNAL"); ok(not r.get("erro"), f"CREATE SIGNAL.9 {r.get('erro', '')}")
for p, v in (("type", 402), ("amplMAX", 1.0), ("offset", 0.0), ("f", 60.0), ("phase", 75.0)):   # o seno: a referência do passo da gravação
    c("SETP", "SIGNAL.9", p, v)
c("OUTNODE", "SIGNAL.9", 0, "seno")
api("editor/controle", {"controle": {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": []}})
j = api("editor/rodar", {"dt": str(DT), "tfim": str(TFIM), "nome": "gerador_pulsos_api", "amostras": str(int(round(TFIM / DT)) + 1)})
while j.get("estado") in ("rodando", "pausada", "preparando"): time.sleep(0.3); j = api("editor/rodada")
ok(j.get("estado") == "fim", f"rodada até o fim ({j.get('estado')} {j.get('erro', '')})")
p = None
if j.get("estado") == "fim":
    p = j["arquivo"] if os.path.isabs(j["arquivo"]) else os.path.join(RAIZ_PROJ, j["arquivo"])
    z = np.load(p); t = z["t"]
    ok(abs((t[1] - t[0]) - DT) < 1e-12, f"uma amostra por passo ({(t[1] - t[0]) * 1e6:.3f} µs)")
    if "seno" in z:
        e = np.abs(z["seno"][5:] - np.sin(2 * np.pi * 60 * (t[5:] - DT) - np.radians(75))).max()
        ok(e < 1e-9, f"o seno gravado em t é o do passo anterior, sin(ωt − ωΔt − φ) (diferença máxima {e:.1e})")
    else:
        ok(False, "seno na gravação")
    for nome, f, fase, d in GER:
        g = z[nome] if nome in z else None
        if g is None:
            ok(False, f"{nome} na gravação"); continue
        sobe = t[1:][(g[1:] > 0.5) & (g[:-1] <= 0.5)]
        desce = t[1:][(g[1:] <= 0.5) & (g[:-1] > 0.5)]
        T = 1 / f; t0 = (fase / 360 % 1) * T
        exatos = t0 + T * np.arange(int(np.ceil((TFIM - t0) / T)))
        exatos = exatos[exatos > DT]                                       # uma borda em t = 0 não aparece como subida
        n = min(len(sobe), len(exatos))
        atraso = (sobe[:n] - exatos[:n]) if n else np.array([np.inf])
        ok(len(sobe) == len(exatos) and atraso.min() >= DT - 1e-9 and atraso.max() <= 2 * DT + 1e-9,
           f"{nome} ({f:g} Hz, {fase:g}°): {len(sobe)} subidas (esperadas {len(exatos)}), de {atraso.min() * 1e6:.2f} a "
           f"{atraso.max() * 1e6:.2f} µs depois do instante exato (entre um e dois passos, sem crescer)")
        alto = [x - s0 for s0 in sobe for x in desce[desce > s0][:1]]
        ok(len(alto) > 0 and abs(np.mean(alto) - d * T) <= DT + 1e-9,
           f"{nome}: alto por {np.mean(alto) * 1e6 if alto else float('nan'):.1f} µs (d·T = {d * T * 1e6:.1f} µs)")
api("editor/novo", {"modo": "descartar"})
if p:
    import shutil; shutil.rmtree(os.path.dirname(p), ignore_errors=True)
print(f"\n{total - falhas}/{total}")
raise SystemExit(1 if falhas else 0)
