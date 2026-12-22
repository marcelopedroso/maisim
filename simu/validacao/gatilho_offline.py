"""O gatilho do Scope (scope/gatilho.py e as rotas gatilho e gatilho/ajuste do scope/servidor.py), sem o MaiSim no ar:
- a conta, em sinais feitos aqui: o instante do cruzamento interpolado (exato numa rampa), a histerese contra a ondulação,
  a borda de descida e "qualquer", a amostra NaN que não dispara, o rearme (fim da varredura + holdoff);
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
um = lambda nivel, hist: g.calcula(tb, aperto, {"v": aperto}, {"nivel": nivel, "borda": "subida", "hist": hist, "janela": 0.02, "pre": 0.1, "holdoff": 0, "modo": "unico", "n": 1, "pontos": 200, "desde": 0.05})["t"]
r_ = {c: um(*c) for c in ((3.4, 0.0), (3.4, 0.3), (0.0, 4.0), (1.8, 0.0))}
ok(all(len(r_[c]) == 1 and abs(r_[c][0] - 0.12) < 2e-5 for c in ((3.4, 0.0), (3.4, 0.3))) and not len(r_[(0.0, 4.0)]) and not len(r_[(1.8, 0.0)]),
   f"o exemplo do Como usar: nível 3,4 com histerese 0 ou 0,3 pega o aperto; nível 0 com histerese 4, e o nível no valor de solto, nunca ({r_})")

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
