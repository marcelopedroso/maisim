"""O envio do Run no MaiSim online (F6 do plano; scope/servidor.py: reduz_tela, tela_para, o ritmo no /eventos), com o
servidor do scope de verdade numa porta livre, só neste processo, e uma bancada publicada como o simu publica (4 000
amostras × 6 sinais, um quadro a cada 0,25 s). Antes, cada página aberta recebia a tela inteira a cada quadro (~1 MiB/s, ~3,5
GB/h, tudo pelo gateway). Confere: a tela reduzida guarda o mínimo e o máximo de cada coluna (um pico de uma amostra não some;
uma coluna sem valor fica sem valor; um sinal com outro número de amostras não vai; 7 algarismos; uma tela que já cabe vai
como está); online, a página recebe só "tela" (nunca "quadro" ou "dados"), reduzida, no orçamento (~32 KiB/s) e ainda viva
(~1 por segundo); parada a bancada (a pausa), chega a tela inteira, uma vez; andando de novo, reduzida de novo; antes do
fim, a inteira; quem abre no meio recebe a reduzida (não a janela inteira); uma rodada nova não recebe a tela da outra; no
desktop (sem MAISIM_ONLINE), tudo como antes (o quadro inteiro, a cada quadro). O /xy (o painel XY com a tela reduzida): as
amostras de verdade, todos os sinais no mesmo instante, de passo em passo, terminando na de agora; os últimos segundos, de/até;
um sinal que a rodada não tem não vai; outra rodada, 409; um campo fora do esperado, 400."""
import json, os, socket, sys, threading, time, urllib.error, urllib.parse, urllib.request
import importlib.util
import numpy as np

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path[:0] = [os.path.join(RAIZ, "config"), os.path.join(RAIZ, "scope")]
import ler_config  # noqa: E402
for k, v in ler_config.carrega("teste").items():
    os.environ.setdefault(k, v)
spec = importlib.util.spec_from_file_location("scope_servidor", os.path.join(RAIZ, "scope", "servidor.py"))
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)

falhas, total = 0, 0


def ok(c, t):
    global falhas, total
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c); total += 1


# 1. a tela reduzida
N, J = 4000, 4000
t = [round(i * 1e-6 + 3600.0, 9) for i in range(N)]
seno = [48 + 0.001234 * np.sin(2 * np.pi * i / 400) for i in range(N)]
pulso = [0.0] * N; pulso[1234] = 7.5                     # um pico de uma amostra só
furo = [1.0] * N
for i in range(0, 40):
    furo[i] = None                                       # a primeira coluna sem valor
dados = {"t": t, "v": seno, "p": pulso, "f": furo, "fino_x": [1.0] * 17}
lote, red = srv.reduz_tela(dados, orcamento=32 * 1024)
nc = len(lote.get("t", [])) // 2
ok(red and srv.ENVIO_COLUNAS[0] <= nc <= srv.ENVIO_COLUNAS[1] and all(len(lote[k]) == 2 * nc for k in ("t", "v", "p", "f")),
   f"a tela reduzida: {nc} colunas, o mín. e o máx. de cada uma (2 × {nc} valores por sinal)")
ok("fino_x" not in lote, "um sinal com outro número de amostras não vai na reduzida")
ok(max(x for x in lote["p"] if x is not None) == 7.5 and lote["p"].count(7.5) == 1, "um pico de uma amostra só continua na tela")
ok(abs(max(lote["v"]) - 48.001234) <= 1e-5 and abs(min(lote["v"]) - 47.998766) <= 1e-5,
   f"a ondulação pequena sobre 48 continua (7 algarismos): {min(lote['v'])} a {max(lote['v'])}")
b = (np.arange(nc) * N) // nc
vazias = int(np.sum(np.append(b[1:], N) <= 40))          # as colunas inteiras dentro das 40 amostras sem valor
ok(vazias >= 1 and lote["f"][:2 * vazias] == [None] * (2 * vazias) and lote["f"][2 * vazias] == 1.0,
   f"a coluna sem valor fica sem valor ({vazias}); a seguinte tem")
ok(lote["t"][0] == lote["t"][1] == 3600.0 and all(a <= b for a, b in zip(lote["t"], lote["t"][1:])) and lote["t"][-1] < t[-1],
   "o eixo: o começo de cada coluna, repetido (como a envoltória do gatilho), em ordem")
pequena = {"t": t[:150], "v": seno[:150]}
ok(srv.reduz_tela(pequena, orcamento=32 * 1024) == (pequena, False), "uma tela que já cabe vai como está")
lote6, _ = srv.reduz_tela({"t": t, **{f"s{i}": seno for i in range(6)}})
tam = len(srv.codifica("tela", {"lote": lote6, "reduzida": True, "kib_s": 32}))
ok(tam <= 1.3 * srv.ENVIO_BPS * srv.ENVIO_QUADRO_S, f"6 sinais: um quadro reduzido tem {tam / 1024:.1f} KiB (o orçamento: {srv.ENVIO_BPS / 1024:.0f} KiB/s)")

# 2. o servidor do scope de verdade
servidor = srv.ThreadingHTTPServer(("127.0.0.1", 0), srv.Manipulador)
servidor.daemon_threads = True
threading.Thread(target=servidor.serve_forever, daemon=True).start()
PORTA = servidor.server_address[1]
URL = f"http://127.0.0.1:{PORTA}/maisim/scope"
NUM = {"rodada": None}


def posta(obj):
    if obj.get("tipo") != "inicio":
        obj = dict(obj, rodada=NUM["rodada"])
    q = urllib.request.Request(URL + "/publicar", data=json.dumps(obj).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=10) as r:
        j = json.loads(r.read())
        if obj.get("tipo") == "inicio":
            NUM["rodada"] = j.get("rodada")
        return j


# o Único com o Run pausado mostra o que a tela tem; um Run que manda uma tela a cada 3 s não está pausado, só é lento
def armado(parada, ritmo, passo=1e-3, tela=5000):
    """O estado do Único num sinal de 1 Hz, com a última amostra há "parada" segundos e um envio a cada "ritmo" segundos."""
    posta({"tipo": "inicio", "meta": {"planta": "gecko-maisim", "rotulo": "lento", "dt": passo, "bancada": {"janela": tela}}})
    for k in range(4):                                             # 0,6 s simulados por envio
        with srv.trava:
            srv.vivo["amostra"] -= ritmo
        t_ = np.arange(k * 600, (k + 1) * 600) * passo
        posta({"tipo": "dados", "lote": {"t": t_.tolist(), "v": (np.mod(t_, 1.0) >= 0.49).astype(float).tolist()}})
    with srv.trava:
        srv.vivo["amostra"] -= parada
    q_ = urllib.parse.urlencode({"rodada": NUM["rodada"], "fonte": "v", "canais": "v", "nivel": 0.5, "hist": 0.1, "janela": 1.5, "pre": 0.5, "modo": "unico", "desde": 0.1, "n": 1, "pontos": 100})
    with urllib.request.urlopen(f"{URL}/gatilho?{q_}", timeout=10) as r:
        b = r.read()
    return json.loads(b[8:8 + int.from_bytes(b[4:8], "little")])["estado"]


r_ = [armado(0.1, 0.2), armado(2.6, 0.2), armado(2.6, 3.0), armado(12.0, 3.0)]
ok(r_ == ["armado", "disparo", "armado", "disparo"], f"o Único sem a janela cheia: espera com o Run andando, mostra com ele pausado, e um Run lento (uma tela a cada 3 s) não conta como pausado ({r_})")
cabe, srv.gatilho.VIGIA_AMOSTRAS = srv.gatilho.VIGIA_AMOSTRAS, 1000
r_ = [armado(0.1, 0.2, tela=5000), armado(0.1, 0.2, tela=8000)]
srv.gatilho.VIGIA_AMOSTRAS = cabe
ok(r_ == ["disparo", "armado"], f"com a janela grande demais para a vigia: espera a varredura cheia se a tela a guarda; se não, mostra o que tem ({r_})")


class Leitor:
    """Uma página do /eventos: guarda cada evento com a hora, o tamanho e o conteúdo."""

    def __init__(self):
        self.ev, self.vivo = [], True
        self.s = socket.create_connection(("127.0.0.1", PORTA))
        self.s.sendall(f"GET /maisim/scope/eventos HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
        threading.Thread(target=self._le, daemon=True).start()

    def _le(self):
        buf, ev = b"", None
        f = self.s.makefile("rb")
        while self.vivo:
            linha = f.readline()
            if not linha:
                return
            if linha.startswith(b"event: "):
                ev = linha[7:].strip().decode()
            elif linha.startswith(b"data: ") and ev:
                self.ev.append((time.monotonic(), ev, len(linha), json.loads(linha[6:])))
                ev = None

    def desde(self, t0, tipo=None):
        return [e for e in self.ev if e[0] >= t0 and (tipo is None or e[1] == tipo)]

    def fecha(self):
        self.vivo = False
        self.s.close()


def quadro(k):
    tt = [round((k * J + i) * 1e-6, 9) for i in range(J)]
    return {"tipo": "quadro", "lote": {"t": tt, **{f"s{c}": [round(float(np.sin(2 * np.pi * 1000 * x + c)), 6) for x in tt] for c in range(6)}}}


# o começo que falta numa captura do gatilho (a vigia do Run começou depois do clique) vem das amostras que a tela já tem
def captura_completa(tela, ini, T=1.0, antes=0.02, fim=1.05, passo=1e-4):
    """A 1ª amostra da captura depois de completada, e se ela ficou sem buraco e com os valores certos."""
    srv.vivo["dados"] = {"t": [float(x) for x in tela], "a": [2 * float(x) for x in tela]}
    t_ = np.arange(round(ini / passo), round(fim / passo)) * passo
    c = {"t": T, "lote": {"t": t_, "a": 2 * t_, "b": np.ones(t_.size)}}
    srv.completa_captura(c, antes); L = c["lote"]
    n = L["t"].size - t_.size
    return round(float(L["t"][0]), 6), bool(np.diff(L["t"]).max() < 1.5 * passo and np.allclose(L["a"], 2 * L["t"]) and np.isnan(L["b"][:n]).all() and L["b"].size == L["t"].size)


rola = np.arange(5000, 10_300) * 1e-4                          # a tela que rola: 0,5 a 1,03 s, sem buraco
r_ = captura_completa(rola, 0.99)
ok(0.9797 <= r_[0] <= 0.98 and r_[1], f"captura sem o começo: completado com as amostras da tela, até o pré-disparo ({r_})")
ok(captura_completa(np.arange(9850, 10_300) * 1e-4, 0.99) == (0.985, True), "a tela só tem uma parte: completa até onde dá")
r_ = captura_completa(np.concatenate([rola[rola < 0.982], rola[(rola > 0.9849)]]), 0.99)
ok(r_ == (0.985, True), f"com um buraco na tela (dois quadros), só o que emenda ({r_})")
ok(captura_completa(rola[rola < 0.97], 0.99) == (0.99, True), "a tela não emenda com a captura: fica como veio")
ok(captura_completa(rola, 0.97) == (0.97, True), "a captura inteira não muda")
srv.vivo["dados"] = {}

QUADROS = [quadro(k) for k in range(8)]


def publica(segundos, k0=0):
    fim = time.monotonic() + segundos
    k = k0
    while time.monotonic() < fim:
        posta(QUADROS[k % len(QUADROS)])
        posta({"tipo": "bancada", "t": k * J * 1e-6, "atual": {"s0": 0.5}})
        k += 1
        time.sleep(0.25)
    return k


def inicio(rotulo):
    return posta({"tipo": "inicio", "meta": {"planta": "bancada-teste", "rotulo": rotulo, "dt": 1e-6, "bancada": {"janela": J}}})


srv.ONLINE = True
inicio("online")
pg = Leitor()
time.sleep(0.3)
t0 = time.monotonic()
k = publica(6)
dur = time.monotonic() - t0
telas = pg.desde(t0, "tela")
red_ = [e for e in telas if e[3]["reduzida"]]
bytes_tela = sum(e[2] for e in telas)
ok(not pg.desde(t0, "quadro") and not pg.desde(t0, "dados"), "online, a página não recebe o quadro inteiro nem as amostras")
ok(len(red_) >= 4 and len(red_) == len(telas), f"recebe a tela reduzida, ainda viva: {len(red_)} em {dur:.1f} s")
ok(bytes_tela / dur <= 1.25 * srv.ENVIO_BPS, f"no orçamento: {bytes_tela / dur / 1024:.1f} KiB/s (antes, o quadro inteiro: "
   f"{len(json.dumps(QUADROS[0]['lote'])) * 4 / 1024:.0f} KiB/s)")
ok(all(e[3]["kib_s"] == srv.ENVIO_BPS / 1024 for e in telas), "cada tela diz o orçamento (a página espaça o gatilho por ele)")
n_ = len(pg.desde(t0, "bancada"))                             # (quantos vão em 6 s depende do computador: contam os que foram)
ok(k >= 8 and n_ >= k - 1, f"o mostrador segue indo (pequeno, como antes): chegaram {n_} de {k}")

# a pausa: nada novo por ENVIO_QUIETO_S → a tela inteira, uma vez
tp = time.monotonic()                                     # (o último envio foi 0,25 s antes: a espera do laço)
time.sleep(srv.ENVIO_QUIETO_S + 1.5)
inteiras = [e for e in pg.desde(tp, "tela") if not e[3]["reduzida"]]
ok(len(inteiras) == 1 and len(inteiras[0][3]["lote"]["t"]) == J and inteiras[0][3]["lote"] == QUADROS[(k - 1) % 8]["lote"],
   f"parada, chega a tela inteira, uma vez ({len(inteiras)}; {len(inteiras[0][3]['lote']['t']) if inteiras else 0} amostras), a última")
ok(srv.ENVIO_QUIETO_S - 0.3 <= inteiras[0][0] - tp <= 2.6 if inteiras else False, f"depois de ~{srv.ENVIO_QUIETO_S:.0f} s parada" +
   (f" ({inteiras[0][0] - tp:.2f} s)" if inteiras else ""))
time.sleep(1.5)
ok(not pg.desde(inteiras[0][0] + 0.01 if inteiras else tp, "tela"), "e nada mais enquanto parada")

# andando de novo: reduzida de novo; quem abre no meio recebe a reduzida
ta = time.monotonic()
pg2 = Leitor()
k = publica(2.5, k)
ok(len([e for e in pg.desde(ta, "tela") if e[3]["reduzida"]]) >= 2, "andando de novo, a tela volta reduzida")
p2 = [e[1] for e in pg2.ev]
ok(p2[:1] == ["inicio"] and "dados" not in p2 and "quadro" not in p2 and pg2.desde(0, "tela") and pg2.desde(0, "tela")[0][3]["reduzida"],
   f"quem abre no meio recebe o início e a tela reduzida, não a janela inteira ({p2[:4]})")

# o Parar: a tela inteira antes do fim
tf = time.monotonic()
posta(QUADROS[k % 8])
posta({"tipo": "fim"})
time.sleep(0.8)
ult = [(e[1], e[3].get("reduzida")) for e in pg.desde(tf) if e[1] in ("tela", "fim")]
ok(ult[-2:] == [("tela", False), ("fim", None)] and len(pg.desde(tf, "tela")[-1][3]["lote"]["t"]) == J,
   f"no Parar, a tela inteira e depois o fim ({ult[-3:]})")

# uma rodada nova: a tela dela só depois do início dela
tn = time.monotonic()
inicio("online2")
publica(1.5)
seq = [(e[1], e[3].get("_rodada_vivo") if e[1] == "inicio" else None) for e in pg.desde(tn) if e[1] in ("inicio", "tela")]
ok(seq and seq[0] == ("inicio", NUM["rodada"]) and all(s[0] == "tela" for s in seq[1:]) and len(seq) >= 2,
   f"rodada nova: o início dela, depois a tela dela ({seq[:3]})")
posta({"tipo": "fim"})
pg.fecha(); pg2.fecha()

# 3. o painel XY com a tela reduzida (/xy): as amostras de verdade, todos os sinais no mesmo instante, de passo em passo
def xy(**q):
    url = URL + "/xy?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            corpo = r.read()
            return r.status, json.loads(corpo), len(corpo)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read()), 0


inicio("xy")
R = NUM["rodada"]
posta(QUADROS[3])
Q = QUADROS[3]["lote"]
st, j, tam = xy(rodada=R, canais="s0,s1", max=1000)
L = j.get("lote", {})
idx = [Q["t"].index(x) for x in L.get("t", [])]
ok(st == 200 and j["passo"] == 4 and len(L["t"]) == 1000 and L["t"][-1] == Q["t"][-1],
   f"a tela toda: 1 amostra a cada {j.get('passo')}, {len(L.get('t', []))} pontos, a última é a de agora")
ok(all(b - a == 4 for a, b in zip(idx, idx[1:])) and all(L[c][n] == Q[c][k] for c in ("s0", "s1") for n, k in enumerate(idx)),
   "cada ponto: os dois sinais no mesmo instante (as amostras de verdade, não o mín. e o máx. de colunas)")
ok(tam <= 1.25 * srv.ENVIO_BPS, f"1 000 pontos de 2 sinais: {tam / 1024:.1f} KiB (~1 s do orçamento da página)")
st, j, _ = xy(rodada=R, canais="s2", ultimos=0.0005, max=5000)
ok(st == 200 and j["passo"] == 1 and len(j["lote"]["t"]) == 501 and j["lote"]["s2"] == Q["s2"][-501:],
   f"os últimos 0,5 ms: todas as amostras ({len(j['lote']['t']) if st == 200 else st})")
a0, a1 = Q["t"][1000], Q["t"][1999]
st, j, _ = xy(rodada=R, canais="s3", de=a0, ate=a1, max=250)
ok(st == 200 and j["passo"] == 4 and j["lote"]["t"][-1] == a1 and j["lote"]["t"][0] >= a0 and len(j["lote"]["t"]) == 250,
   f"de/até: o trecho, terminando no fim dele ({j.get('passo')}, {len(j['lote']['t']) if st == 200 else st} pontos)")
st, j, _ = xy(rodada=R, canais="t,s0,nada", max=10)
ok(st == 200 and set(j["lote"]) == {"t", "s0"}, f"um sinal que a rodada não tem não vai ({sorted(j.get('lote', {}))})")
ok(xy(rodada="outra", canais="s0")[0] == 409, "outra rodada: 409 (a página espera a dela)")
ok(all(xy(rodada=R, **q)[0] == 400 for q in ({"canais": ""}, {"canais": "s0", "max": "0"}, {"canais": "s0", "max": "x"},
                                            {"canais": "s0", "ultimos": "-1"}, {"canais": "s0", "max": str(srv.XY_MAX + 1)})),
   "um campo fora do esperado: 400")
posta({"tipo": "fim"})

# 4. o desktop (sem MAISIM_ONLINE): como antes, o quadro inteiro a cada quadro
srv.ONLINE = False
inicio("desktop")
pd = Leitor()
time.sleep(0.3)
td = time.monotonic()
kd = publica(2)
qd = pd.desde(td, "quadro")
ok(kd >= 3 and len(qd) >= kd - 1 and not pd.desde(td, "tela") and len(qd[0][3]["t"]) == J,
   f"no desktop, o quadro inteiro a cada quadro, como antes ({len(qd)} de {kd}, de {J} amostras)")
posta({"tipo": "fim"})
pd.fecha()
servidor.shutdown()

print(f"\n{total - falhas} de {total} OK")
sys.exit(1 if falhas else 0)
