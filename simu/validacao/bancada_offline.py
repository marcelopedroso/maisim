"""A aquisição da bancada, sem Gecko (scope/publica.py): a tendência de toda a sessão em no máximo n colunas de mínimo e
máximo (Tendencia: cheia, junta duas a duas e cada coluna cobre o dobro do tempo), o publicador com janela (a memória fica
fixa, por mais amostras que cheguem), o mostrador (o valor atual, a média e o eficaz da janela) e a gravação do fim (só a
última janela, com o meta dizendo de quando a quando); a tendência por pedaços; o teto da fila de cada leitor do scope (só
na bancada); e, com o servidor do scope de verdade numa porta livre (só neste processo): o leitor desligado recebe o fim da
conexão (a página reconecta), o scope que reinicia no meio da bancada recebe o início e a tela de novo, o mostrador segue
nos quadros e nada não finito chega à página."""
import contextlib, io, json, math, os, sys, tempfile, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scope"))
from publica import PublicadorScope, Tendencia            # noqa: E402
import publica as publica_mod  # noqa: E402

falhas, total = 0, 0


def ok(c, t):
    global falhas, total
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c); total += 1


def carrega(arq):
    """Os vetores de um .npz, com o arquivo fechado no fim: o Windows não apaga a pasta de um arquivo aberto."""
    with np.load(arq) as z:
        return {k: z[k] for k in z.files}


# 1. a tendência: n colunas no máximo, o mín/máx certo depois de juntar, o NaN fora
T = Tendencia(largura=1e-3, n=10)
for i in range(100_000):                                 # 10 s a cada 0,1 ms: um seno de 1 Hz e uma rampa
    t = i * 1e-4
    T.amostra(t, {"t": t, "s": math.sin(2 * math.pi * t), "r": t, "n": float("nan") if i % 2 else 1.0})
f = T.foto()
ok(len(f["t0"]) <= 10 + 1 and f["t0"][0] == 0.0 and abs(f["t1"][-1] - 9.9999) < 1e-9,
   f"a sessão inteira em no máximo 10 colunas (+ a em andamento): {len(f['t0'])} colunas de {f['largura']:g} s, de {f['t0'][0]} a {f['t1'][-1]:.4f}")
ok(f["largura"] >= 1.0 and f["largura"] == 1e-3 * 2 ** round(math.log2(f["largura"] / 1e-3)),
   f"a largura dobra a cada vez que enche: {f['largura']:g} s")
ok(min(f["min"]["s"]) == -1.0 and max(f["max"]["s"]) == 1.0, f"o seno de pico 1: mín {min(f['min']['s'])}, máx {max(f['max']['s'])}")
ok(all(a <= b for a, b in zip(f["min"]["r"], f["max"]["r"])) and all(f["min"]["r"][i] == float(f"{f['t0'][i]:.6g}") for i in range(len(f["t0"]))),
   "a rampa: o mínimo de cada coluna é o começo dela (com os 6 algarismos que vão à tela)")
ok(all(v == 1.0 for v in f["min"]["n"] + f["max"]["n"]), "o NaN (o controle não escreveu nessa amostra) não entra no mín/máx")
ok("t" not in f["min"], "o t não é coluna da tendência")
# um canal que aparece depois (uma coluna do scope() do controle) fica com None antes
T2 = Tendencia(largura=1.0, n=100)
for i in range(10):
    T2.amostra(float(i), {"a": 1.0, **({"b": 2.0} if i >= 5 else {})})
f2 = T2.foto()
ok(f2["min"]["b"][:5] == [None] * 5 and f2["min"]["b"][5:] == [2.0] * 5 and len(f2["min"]["a"]) == 10,
   f"um canal que chega depois: None nas colunas de antes ({f2['min']['b']})")

# 2. o publicador com janela: memória fixa, o mostrador, a gravação do fim
p = PublicadorScope("nenhum", {"dt": 1e-4}, janela=200)
for i in range(50_000):
    t = i * 1e-4
    p.amostra({"t": t, "v": 2.0, "s": math.sin(2 * math.pi * 50 * t)})
ok(all(len(v) == 200 for v in p.tudo.values()) and all(len(v) == 200 for v in p.lote.values()),
   f"a janela: as últimas 200 amostras na gravação e no lote ({[len(v) for v in p.tudo.values()]})")
foto = PublicadorScope._foto_bancada(dict(p.ultimo), {k: list(v) for k, v in p.tudo.items() if k != "t"}, None)
ok(foto["atual"]["v"] == 2.0 and foto["media"]["v"] == 2.0 and abs(foto["eficaz"]["s"] - 1 / math.sqrt(2)) < 1e-3
   and abs(foto["media"]["s"]) < 1e-9 and "tendencia" not in foto,
   f"o mostrador: o valor atual, a média e o eficaz da janela (o seno: {foto['eficaz']['s']:.5f} ≈ 1/√2)")
with tempfile.TemporaryDirectory() as d:
    arq = os.path.join(d, "scope_b.npz")
    p.fecha(arq)
    z = carrega(arq)
    meta = json.loads(str(z["meta"]))
    ok(len(z["t"]) == 200 and meta["bancada"] == {"t0": float(z["t"][0]), "t1": float(z["t"][-1]), "janela": 200}
       and abs(z["t"][-1] - 4.9999) < 1e-9, f"a gravação do fim: só a última janela, e o meta diz de quando a quando ({meta['bancada']})")
# a janela inteira também com os envios no meio (o lote recomeça a cada envio; a tela não)
p = PublicadorScope("nenhum", {"dt": 1e-4}, periodo=0.25, janela=200)
p.vivo = False
p.th.join()
p.vivo = True
enviados = []
p._post = enviados.append
for i in range(1000):
    p.amostra({"t": i * 1e-4, "v": float(i)})
    if i % 37 == 0:
        p._envia()
ok(len(p.tudo["t"]) == 200 and list(p.tudo["v"]) == [float(i) for i in range(800, 1000)],
   f"com um envio a cada 37 amostras, a tela guarda a janela inteira: {len(p.tudo['t'])} amostras, de {p.tudo['v'][0]:g} a {p.tudo['v'][-1]:g}")

# os quadros (a janela curta, como um osciloscópio): um quadro novo não vai aos pedaços; inteiro, substitui a tela de uma vez;
# o trecho andado sem ler (salto) entra só na tendência e no valor atual; o Parar no meio de um quadro grava o anterior inteiro
enviados.clear()
p.quadro_novo()
for i in range(5000, 5150):                              # depois de um salto: 150 amostras, o quadro de 200 ainda não encheu
    p.amostra({"t": i * 1e-4, "v": float(i)})
p._envia()
ok(not [o for o in enviados if o["tipo"] in ("dados", "quadro")] and list(p.tudo["v"])[-1] == 999.0,
   "o quadro pela metade não vai ao scope, e a tela continua a de antes")
for i in range(5150, 5230):                              # enche (200) e passa: o resto rola depois do quadro
    p.amostra({"t": i * 1e-4, "v": float(i)})
p._envia()
tipos = [o["tipo"] for o in enviados if o["tipo"] in ("dados", "quadro")]
qd = next(o["lote"] for o in enviados if o["tipo"] == "quadro")
ok(tipos == ["quadro"] and qd["v"] == [float(i) for i in range(5030, 5230)],
   "cheio, o quadro vai num envio só: a tela inteira, com o que rolou depois dele (sem as mesmas amostras de novo nos dados)")
for i in range(5230, 5240):
    p.amostra({"t": i * 1e-4, "v": float(i)})
enviados.clear()
p._envia()
ok([o["tipo"] for o in enviados if o["tipo"] in ("dados", "quadro")] == ["dados"]
   and enviados[0]["lote"]["v"] == [float(i) for i in range(5230, 5240)], "depois do quadro, as amostras seguintes rolam (dados)")
ok(list(p.tudo["v"]) == [float(i) for i in range(5040, 5240)], "a tela é a última janela, sem emenda com o que havia antes do salto")
p.salto({"t": 9.0, "v": 1e6})
f = p.tendencia.foto()
ok(max(x for x in f["max"]["v"] if x is not None) == 1e6 and p.ultimo["v"] == 1e6 and list(p.tudo["v"])[-1] == 5239.0,
   "a amostra do salto entra na tendência e no valor atual, não na tela")
p.quadro_novo()
for i in range(10000, 10050):
    p.amostra({"t": i * 1e-4, "v": float(i)})
with tempfile.TemporaryDirectory() as d:
    p.fecha(os.path.join(d, "scope_q.npz"))
    z = carrega(os.path.join(d, "scope_q.npz"))
    ok(list(z["v"]) == [float(i) for i in range(5040, 5240)],
       "o Parar no meio de um quadro grava o último inteiro (a gravação nunca tem dois pedaços de tempo)")

# sem janela (a rodada com fim): tudo, como sempre
q = PublicadorScope("nenhum", {"dt": 1e-4})
for i in range(1000):
    q.amostra({"t": i * 1e-4, "v": 1.0})
ok(len(q.tudo["t"]) == 1000 and q.tendencia is None, "sem janela, a rodada com fim grava tudo (como antes)")
q.fecha()

# 3. a tendência vai por pedaços (só as colunas novas; a inteira tinha ~100 kB a cada segundo): emendados como o scope e a
# página emendam (junta_tendencia), dão a mesma tendência; inteira quando as colunas se juntam e depois de um envio que falhou
from publica import junta_tendencia  # noqa: E402
p = PublicadorScope("nenhum", {"dt": 1e-3}, periodo=0.25, janela=500)
p.vivo = False
p.th.join()
p.vivo = True                                            # o envio feito à mão daqui (o do fio parou)
enviados = []
p._post = enviados.append
guardada, esperada, i = None, None, 0
for quarto in range(800):                                # 200 s de relógio, 4 envios por segundo, 2 s simulados por segundo
    for _ in range(500):
        t = i * 1e-3
        p.amostra({"t": t, "s": math.sin(2 * math.pi * 3 * t) * (1 + t / 100), **({"novo": t} if t > 100 else {})})
        i += 1
    if quarto == 600:
        p.falhou = True                                  # um envio que falhou: a próxima vai inteira
    n_antes = len(enviados)
    p._envia()
    for obj in enviados[n_antes:]:
        if obj["tipo"] == "bancada" and obj.get("tendencia"):
            guardada = junta_tendencia(guardada, json.loads(json.dumps(obj["tendencia"])))   # o caminho do fio
            esperada = p.tendencia.foto(0)
tends = [o["tendencia"] for o in enviados if o["tipo"] == "bancada" and o.get("tendencia")]
inteiras = [x for x in tends if x["i0"] == 0]
pedacos = [len(json.dumps(x)) for x in tends if x["i0"] > 0]
ok(guardada == json.loads(json.dumps(esperada)),
   f"os pedaços emendados dão a tendência inteira ({len(guardada['t0'])} colunas, versão {guardada['versao']}, com o canal que apareceu no meio)")
ok(len(inteiras) == p.tendencia.versao + 2 and any(x["i0"] == 0 for x in tends[150:152]),
   f"inteira só no começo, a cada junção ({p.tendencia.versao}) e depois do envio que falhou: {len(inteiras)} de {len(tends)}")
ok(max(pedacos[-50:]) < len(json.dumps(esperada)) / 20,
   f"um pedaço é pequeno: até {max(pedacos[-50:])} bytes, a inteira {len(json.dumps(esperada))}")
fora = dict(tends[-1], i0=len(guardada["t0"]) + 5)       # um pedaço que não emenda (faltou um): fica a de antes
ok(junta_tendencia(guardada, fora) is guardada and junta_tendencia(guardada, dict(tends[-1], versao=-1, i0=3)) is guardada,
   "um pedaço fora de passo (faltou um, ou de outra versão) não entra: fica a de antes até a próxima inteira")

# 4. o scope: na bancada, a fila de cada leitor do /eventos tem teto (em mensagens e em bytes): quem fica para trás (lento,
# como um celular nos dados móveis, ou parado) fica com a marca da tela atual no lugar do atraso (feita só quando ele chega
# nela) e continua; um quadro novo tira os quadros e as amostras que ainda esperavam; o início e o fim de uma rodada que
# esperavam ficam; ninguém sai; quem está quase em dia nunca, nem com uma mensagem maior que o teto; na rodada com fim, sem
# teto (como antes)
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path[:0] = [os.path.join(RAIZ, "config")]
import importlib.util  # noqa: E402
import ler_config  # noqa: E402
for k, v in ler_config.carrega("teste").items():
    os.environ.setdefault(k, v)
spec = importlib.util.spec_from_file_location("scope_servidor", os.path.join(RAIZ, "scope", "servidor.py"))
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)
srv.vivo["janela"] = 50_000                              # a rodada ao vivo é uma bancada, com a tela e o mostrador guardados
srv.vivo["dados"] = {"t": [i * 1e-6 for i in range(50_000)], "y": [i * 1.000001 for i in range(50_000)],
                     "z": [i * 2.000001 for i in range(50_000)]}   # a janela tem ~2,5 MB em JSON
srv.vivo["bancada"] = {"t": 0.05, "atual": {"y": 49}, "tendencia": {"versao": 1, "largura": 0.01, "i0": 0, "t0": [0.0], "t1": [0.0049],
                                                                    "min": {"y": [0]}, "max": {"y": [49]}}}


class ContaJSON:                                         # conta as vezes que o scope escreve um JSON grande (a janela)
    grandes = 0

    def __getattr__(self, k):
        return getattr(json, k)

    def dumps(self, *a, **k):
        out = json.dumps(*a, **k)
        ContaJSON.grandes += len(out) > 1 << 20
        return out


srv.json = ContaJSON()
parado, lendo = srv.FilaCliente(), srv.FilaCliente()
srv.clientes[:] = [parado, lendo]
pedaco = {"lote": "x" * 30_000}                          # ~30 kB
em_dia_em, maior = None, 0
t_ini = time.monotonic()
for i in range(1000):
    antes = parado.qsize()
    srv.difunde("bancada", pedaco)
    while not lendo.empty():
        lendo.get_nowait()
    maior = max(maior, parado.nbytes)
    if em_dia_em is None and parado.qsize() < antes:
        em_dia_em = i + 1
dur = time.monotonic() - t_ini
fila = list(parado.queue)
ok(parado in srv.clientes and em_dia_em is not None and em_dia_em * 30_000 <= srv.FILA_BYTES + 60_000
   and maior <= srv.FILA_BYTES + 31_000 and len(fila) == 1 and fila[0] is srv.EM_DIA and parado.em_dia,
   f"o leitor parado não cai: o atraso dele vira a marca da tela atual ao passar de ~{srv.FILA_BYTES >> 20} MB (na mensagem "
   f"{em_dia_em}), a fila nunca passa disso ({maior / 2**20:.2f} MB), e a tela que chega depois não entra (a marca já a traz)")
ok(ContaJSON.grandes == 0 and dur < 2,
   f"enquanto ele não lê, a janela nunca é escrita (antes, a cada ~3 mensagens, com a trava do scope): "
   f"{ContaJSON.grandes} vezes, {dur:.2f} s para as 1000 mensagens")
x = parado.get_nowait()                                  # ele volta a ler: na marca, a tela de agora, escrita uma vez
envio = srv.em_dia(parado) if x is srv.EM_DIA else b""
partes = [m for m in envio.split(b"\n\n") if m]
tela = json.loads(partes[0].split(b"data: ", 1)[1]) if partes and partes[0].startswith(b"event: quadro\n") else None
mostr = json.loads(partes[1].split(b"data: ", 1)[1]) if len(partes) > 1 and partes[1].startswith(b"event: bancada\n") else None
ok(tela == srv.vivo["dados"] and mostr is not None and mostr["tendencia"] == srv.vivo["bancada"]["tendencia"]
   and mostr["tendencia"]["i0"] == 0 and ContaJSON.grandes == 1 and not parado.em_dia,
   f"na marca: a janela num quadro (substitui a tela) e o mostrador com a tendência inteira, escritos quando ele chega nela "
   f"({[m[:14] for m in partes]}, {ContaJSON.grandes} vez)")
srv.difunde("dados", {"y": [7]})
ok([m[:13] for m in parado.queue] == [b"event: dados\n"], "e depois dela, as mensagens seguintes entram na fila como antes")
srv.json = json
srv.vivo["janela"] = 50
srv.vivo["dados"] = {"t": [i * 1e-4 for i in range(50)], "y": list(range(50))}
# um quadro novo tira os quadros e as amostras que ainda esperavam (o lento vê menos quadros, sem ficar para trás); o
# mostrador fica (a tendência vem por pedaços)
lento = srv.FilaCliente()
srv.clientes[:] = [lento]
srv.difunde("dados", {"y": [1]}); srv.difunde("quadro", {"y": [2]}); srv.difunde("bancada", {"atual": {"y": 3}}); srv.difunde("dados", {"y": [4]})
srv.difunde("quadro", {"y": [5]})
fila = [x.split(b"\n", 1)[0] + b" " + x.split(b"data: ", 1)[1].strip() for x in lento.queue]
ok(fila == [b'event: bancada {"atual":{"y":3}}', b'event: quadro {"y":[5]}'] and lento.nbytes == sum(len(x) for x in lento.queue),
   f"um quadro novo tira da fila os quadros e as amostras que ainda esperavam, e o mostrador fica: {fila}")


def cabecas(q):
    return [b"EM_DIA" if x is srv.EM_DIA else x.split(b"\n", 1)[0][7:] + (b" " + x.split(b"data: ", 1)[1].strip() if x.startswith(srv.INICIO) else b"")
            for x in q.queue]


# o início e o fim de uma rodada que esperavam na fila ficam: o que vem antes do último início é de uma rodada que a página
# troca ao recebê-lo; a marca vai depois dele, e o fim, se a rodada acabou, depois dela (antes, quem ficava para trás com o
# início ou o fim esperando era desligado, e a página aberta pelo trilho não recebia mais o fim: ficava na tela antiga)
virada = srv.FilaCliente()
srv.clientes[:] = [virada]
srv.difunde("bancada", pedaco); srv.difunde("inicio", {"planta": "outra"})
for i in range(300):
    srv.difunde("bancada", pedaco)
f1 = cabecas(virada)
srv.difunde("fim", {})
f2 = cabecas(virada)
ok(virada in srv.clientes and f1 == [b'inicio {"planta":"outra"}', b"EM_DIA"] and f2 == f1 + [b"fim"],
   f"com o início de uma rodada esperando, quem ficou para trás fica: o início, a marca e depois o fim ({f1} → {f2})")
fim_cheio = srv.FilaCliente()                            # o fim que chega na hora do teto (aqui, o de mensagens) também fica,
srv.clientes[:] = [fim_cheio]                            # depois da marca
for i in range(srv.FILA_CLIENTE):
    srv.difunde("bancada", {"atual": {}})
n_antes = fim_cheio.qsize()
srv.difunde("fim", {})
ok(fim_cheio in srv.clientes and n_antes > srv.FILA_MINIMO and cabecas(fim_cheio) == [b"EM_DIA", b"fim"],
   f"o fim da bancada que chega com a fila no teto: a marca e o fim ({n_antes} mensagens → {cabecas(fim_cheio)})")
ini_cheio = srv.FilaCliente()                            # o início de uma rodada nova na hora do teto: só ele (a tela de antes
srv.clientes[:] = [ini_cheio]                            # não serve), sem marca
for i in range(srv.FILA_CLIENTE):
    srv.difunde("bancada", {"atual": {}})
srv.difunde("inicio", {"planta": "nova"})
ok(ini_cheio in srv.clientes and cabecas(ini_cheio) == [b'inicio {"planta":"nova"}'] and not ini_cheio.em_dia,
   f"o início de uma rodada nova que chega com a fila no teto: só ele ({cabecas(ini_cheio)})")
marca = srv.FilaCliente()                                # a marca esperando e uma rodada nova: a marca sai (a tela seria da
srv.clientes[:] = [marca]                                # anterior); já tirada da fila, ela não manda nada
for i in range(1000):
    if marca.em_dia:
        break
    srv.difunde("bancada", pedaco)
srv.difunde("inicio", {"planta": "outra2"})
pega = srv.FilaCliente()
srv.clientes[:] = [pega]
for i in range(1000):
    if pega.em_dia:
        break
    srv.difunde("bancada", pedaco)
tirada = pega.get_nowait()
srv.difunde("inicio", {"planta": "outra3"})
ok(cabecas(marca) == [b'inicio {"planta":"outra2"}'] and tirada is srv.EM_DIA and srv.em_dia(pega) == b""
   and cabecas(pega) == [b'inicio {"planta":"outra3"}'],
   f"uma rodada nova tira a marca que esperava ({cabecas(marca)}); a que já saiu da fila não manda a tela da anterior")
lendo = srv.FilaCliente()
srv.clientes[:] = [lendo]
for _ in range(srv.FILA_MINIMO - 1):                     # um pouco atrás (o navegador ainda escrevendo uma), com mensagens
    srv.difunde("dados", {"lote": "y" * (srv.FILA_BYTES + 1000)})   # maiores que o teto: fica
ok(srv.clientes == [lendo] and lendo.nbytes > srv.FILA_BYTES,
   f"o leitor que lê nunca sai, nem {srv.FILA_MINIMO - 1} mensagens atrás, cada uma maior que o teto")
while not lendo.empty():
    lendo.get_nowait()
ok(lendo.nbytes == 0, "a conta de bytes volta a zero quando ele lê")
srv.vivo["janela"] = 0                                   # uma rodada com fim: nenhum leitor sai (o caminho de antes)
parado = srv.FilaCliente()
srv.clientes[:] = [parado]
for i in range(400):
    srv.difunde("dados", pedaco)
ok(srv.clientes == [parado] and parado.qsize() == 400, f"na rodada com fim, quem não lê não sai: {parado.qsize()} mensagens na fila (sem teto, como antes)")

# 5. o scope de verdade (o servidor HTTP dele, numa porta livre, só neste processo) com o publicador da bancada
import socket, threading, urllib.error, urllib.request  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402
servidor = ThreadingHTTPServer(("127.0.0.1", 0), srv.Manipulador)
servidor.daemon_threads = True
threading.Thread(target=servidor.serve_forever, daemon=True).start()
PORTA = servidor.server_address[1]
URL = f"http://127.0.0.1:{PORTA}/maisim/scope"
srv.clientes[:] = []
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)


NUMERO = {"rodada": None}                                # o número da última rodada que este teste começou


def posta(obj, numera=True):
    """Publica como o publicador daqui: com o número da rodada (numera=False: como um publicador de antes, sem ele)."""
    if numera and obj.get("tipo") != "inicio" and "rodada" not in obj:
        obj = dict(obj, rodada=NUMERO["rodada"])
    q = urllib.request.Request(URL + "/publicar", data=json.dumps(obj).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(q, timeout=5) as r:
            if obj.get("tipo") == "inicio":
                NUMERO["rodada"] = json.loads(r.read()).get("rodada")
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def posta_json(obj):
    q = urllib.request.Request(URL + "/publicar", data=json.dumps(obj).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=5) as r:
        return json.loads(r.read())


# o leitor de verdade (um socket no /eventos) que para de ler no meio da bancada, enquanto ela acaba e outra começa e acaba:
# ele continua inscrito (ninguém é desligado) e, quando volta a ler, recebe o atraso que já estava nos buffers do sistema e
# depois a rodada nova: o início, a tela atual dela (a marca) e o fim; a conexão segue aberta
ok(posta({"tipo": "inicio", "meta": {"planta": "bancada-teste", "rotulo": "queda", "bancada": {"janela": 50}}}) == 200,
   "uma bancada publicada no scope desta conta")
cli = socket.create_connection(("127.0.0.1", PORTA))     # os buffers normais (um SO_RCVBUF pequeno deixa o TCP pingar o atraso
                                                         # de 4 kB em 4 kB: o teste ficava instável)
cli.sendall(f"GET /maisim/scope/eventos HTTP/1.1\r\nHost: 127.0.0.1:{PORTA}\r\nConnection: keep-alive\r\n\r\n".encode())
fim_t = time.monotonic() + 5
while not srv.clientes and time.monotonic() < fim_t:
    time.sleep(0.01)
inscrito = bool(srv.clientes)
q_cli = srv.clientes[0] if inscrito else None
travado = False
for i in range(3000):                                    # até a fila dele parar de andar: ele não lê mais (os buffers cheios)
    srv.difunde("bancada", pedaco)
    if q_cli is None:
        break
    if q_cli.qsize() >= 4:
        n0 = q_cli.qsize()
        time.sleep(0.3)
        if q_cli.qsize() == n0:
            travado = True
            break
posta({"tipo": "fim"})
posta({"tipo": "inicio", "meta": {"planta": "bancada-teste", "rotulo": "queda2", "bancada": {"janela": 50}}})   # uma rodada nova
posta({"tipo": "dados", "lote": {"t": [i * 1e-4 for i in range(60)], "y": [float(i) for i in range(1000, 1060)]}})
for i in range(600):                                     # ~18 MB que ele não lê
    srv.difunde("bancada", pedaco)
posta({"tipo": "fim"})
fila_cli = cabecas(q_cli) if q_cli is not None else []
ficou = inscrito and travado and q_cli in srv.clientes
cli.settimeout(5)
buf, eof = bytearray(), False
FIM_MSG = b"event: fim\ndata: {}\n\n"
try:
    while True:
        d = cli.recv(1 << 20)
        if not d:
            eof = True
            break
        buf += d
        if len(buf) > 4 << 20:
            del buf[:len(buf) - (4 << 20)]
        if b'"queda2"' in buf and buf.endswith(FIM_MSG):
            break
except socket.timeout:
    pass
cli.close()
with srv.trava:
    if q_cli in srv.clientes:
        srv.clientes.remove(q_cli)
cauda = bytes(buf[buf.rfind(b"event: inicio\n"):]) if b"event: inicio\n" in buf else b""
msgs = [m for m in cauda.split(b"\n\n") if m]
nomes = [m.split(b"\n", 1)[0][7:].decode() for m in msgs]
quadros = [json.loads(m.split(b"data: ", 1)[1]) for m, n in zip(msgs, nomes) if n == "quadro"]
# (no Windows, o sistema às vezes aumenta os buffers da conexão parada: a marca sai antes do fim e outra entra no lugar. Ele recebe a
# tela atual mais de uma vez, e a fila pode já ter saído toda: aí vale o que ele recebeu, sempre a tela atual e sem o atraso)
WIN = os.name == "nt"
em_ordem = nomes[:1] == ["inicio"] and nomes[-1:] == ["fim"] and b'"queda2"' in msgs[0] and (
    "quadro" in nomes and set(nomes[1:-1]) <= {"quadro", "bancada"} and len(nomes) < 300 if WIN else nomes == ["inicio", "quadro", "fim"])
na_fila = [x.split(b" ", 1)[0] for x in fila_cli] == [b"inicio", b"EM_DIA", b"fim"] and b'"queda2"' in fila_cli[0]
ok(ficou and (na_fila or (WIN and em_ordem)),
   f"o leitor que parou de ler fica inscrito, com o início da rodada nova, a marca e o fim no lugar do atraso "
   f"({[x[:24] for x in fila_cli] or nomes[:8]})")
ok(not eof and em_ordem and all(q.get("y") == [float(i) for i in range(1010, 1060)] for q in quadros),
   f"quando volta a ler: o início da rodada nova, a tela atual dela (y de {[(q.get('y') or [None])[0] for q in quadros][:4]} a "
   f"{[(q.get('y') or [None])[-1] for q in quadros][:4]}) e o fim, com a conexão aberta ({len(nomes)}: {nomes[:8]}, EOF {eof})")
ok(posta({"tipo": "bancada", "atual": {}}) == 200, "com a rodada começada, o mostrador é aceito")

def eventos_scope(quais, prazo=10):
    """O /eventos do scope: o 1º de cada evento pedido (a foto de quem chega: inicio, dados e bancada)."""
    out, ev = {}, None
    with urllib.request.urlopen(URL + "/eventos", timeout=prazo) as f:
        fim = time.time() + prazo
        while time.time() < fim and not all(k in out for k in quais):
            linha = f.readline().decode()
            if linha.startswith("event: "):
                ev = linha[7:].strip()
            elif linha.startswith("data: ") and ev in quais and ev not in out:
                out[ev] = json.loads(linha[6:])
    return out


# a bancada ao vivo no scope: só a janela, o mostrador (o valor atual, a média e o eficaz da janela) e a tendência de toda a
# sessão, emendada dos pedaços (a foto de quem chega)
pub = PublicadorScope(URL, {"planta": "bancada-teste", "rotulo": "bancada_scope", "dt": 1e-4, "bancada": {"janela": 50}},
                      periodo=0.1, janela=50)
for i in range(20000):
    tt = i * 1e-4
    pub.amostra({"t": tt, "u": 1.0 if tt >= 1.0 else 0.0, "y": max(0.0, tt - 1.0)})
    if i % 2000 == 0:
        time.sleep(0.12)                                 # alguns envios no meio: a tendência vai por pedaços
pub.fecha()
ev = eventos_scope(("inicio", "dados", "bancada"))
nt = len((ev.get("dados") or {}).get("t", []))
ok((ev.get("inicio") or {}).get("bancada", {}).get("janela") == 50 and nt == 50 and ev["dados"]["t"][-1] == 1.9999,
   f"o scope ao vivo guarda só a janela: {nt} amostras, até t = {(ev.get('dados') or {}).get('t', [None])[-1]}")
b_ = ev.get("bancada") or {}
tend = b_.get("tendencia") or {}
ok((b_.get("atual") or {}).get("u") == 1.0 and abs((b_.get("media") or {}).get("y", 0) - 0.99745) < 1e-6
   and abs((b_.get("eficaz") or {}).get("u", 0) - 1.0) < 1e-12,
   f"o mostrador: o valor atual, a média e o eficaz da janela: atual={b_.get('atual')} média={b_.get('media')}")
ok(tend.get("t0") and tend["t0"][0] == 0.0 and len(tend["t0"]) <= 1000 and tend["t1"][-1] == 1.9999
   and min(x for x in tend["min"]["u"] if x is not None) == 0.0 and max(x for x in tend["max"]["u"] if x is not None) == 1.0,
   f"a tendência cobre a sessão desde t = 0 em no máximo 1000 colunas ({len(tend.get('t0', []))}), com o u de 0 a 1")

# a tela que o scope guarda nos quadros é o último quadro inteiro (a foto de quem chega), sem o pedaço de antes do salto
pub = PublicadorScope(URL, {"planta": "bancada-teste", "rotulo": "bancada_quadro_pub", "dt": 1e-4, "bancada": {"janela": 50}},
                      periodo=0.05, janela=50)
for i in range(50):
    pub.amostra({"t": i * 1e-4, "y": float(i)})
for i in range(50, 5000, 10):
    pub.salto({"t": i * 1e-4, "y": float(i)})
pub.quadro_novo()
for i in range(5000, 5050):
    pub.amostra({"t": i * 1e-4, "y": float(i)})
time.sleep(0.2)
ev = eventos_scope(("inicio", "dados"))
ok((ev.get("inicio") or {}).get("rotulo") == "bancada_quadro_pub" and (ev.get("dados") or {}).get("y") == [float(i) for i in range(5000, 5050)],
   f"o scope guarda o quadro inteiro, sem o pedaço de antes do salto: y de {(ev.get('dados') or {}).get('y', [None])[0]} "
   f"a {(ev.get('dados') or {}).get('y', [None])[-1]}")
pub.fecha()

# o scope que reinicia no meio da bancada: sem o início, ele não guarda nada (sem a janela, a bancada encheria a memória
# dele), responde 409 (os dados ainda vão às páginas abertas, como antes), e o publicador manda o início e a tela de novo:
# a bancada reaparece ao vivo, com a janela inteira na hora
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)
aberta = srv.FilaCliente()
srv.clientes[:] = [aberta]
ok(posta({"tipo": "dados", "lote": {"t": [0.0], "y": [1.0]}}) == 409 and srv.vivo["dados"] == {}
   and aberta.qsize() == 1 and aberta.get_nowait().startswith(b"event: dados\n"),
   "sem o início, os dados não ficam no scope (409), e a página aberta os recebe como antes")
srv.clientes[:] = []
pub = PublicadorScope(URL, {"planta": "bancada-teste", "rotulo": "reinicio", "dt": 1e-4, "bancada": {"janela": 50}},
                      periodo=0.05, janela=50)
for i in range(200):
    pub.amostra({"t": i * 1e-4, "y": float(i)})
time.sleep(0.2)
ok(srv.vivo["meta"]["rotulo"] == "reinicio" and srv.vivo["dados"]["y"] == [float(i) for i in range(150, 200)],
   "a bancada publicada: a janela no scope")
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)   # o scope reiniciou
saida = io.StringIO()
with contextlib.redirect_stdout(saida):                  # (o aviso sairia na linha de comando do publicador)
    pub.amostra({"t": 200e-4, "y": 200.0})               # uma amostra só depois: a janela inteira só vem se a tela for de novo
    fim_t = time.monotonic() + 3
    while time.monotonic() < fim_t and len((srv.vivo["dados"] or {}).get("y") or []) < 50:
        time.sleep(0.02)
    time.sleep(0.15)
vy = (srv.vivo["dados"] or {}).get("y") or []
ok(srv.vivo["meta"] is not None and srv.vivo["meta"].get("rotulo") == "reinicio" and srv.vivo["janela"] == 50
   and vy == [float(i) for i in range(151, 201)] and srv.vivo["bancada"] is not None,
   f"o scope que reiniciou recebe o início e a tela de novo: a janela inteira com uma amostra só depois ({len(vy)} amostras, "
   f"de {vy[0] if vy else None} a {vy[-1] if vy else None}) e o mostrador")
for i in range(201, 400):
    pub.amostra({"t": i * 1e-4, "y": float(i)})
time.sleep(0.3)
ok(srv.vivo["dados"]["y"] == [float(i) for i in range(350, 400)] and "scope:" not in saida.getvalue(),
   f"e segue rolando depois, sem aviso de falha (a bancada voltou sozinha): {saida.getvalue()!r}")
pub.fecha()
# a rodada com fim e o scope que reiniciou no meio: as páginas abertas recebem os dados, o scope não os guarda (409) — sem
# aviso de falha no publicador (nada falhou: como antes), e a tendência não é refeita
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)
pf = PublicadorScope(URL, {"planta": "rodada-teste", "rotulo": "com_fim", "dt": 1e-4}, periodo=0.05)
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)   # o scope reiniciou depois do início
saida = io.StringIO()
with contextlib.redirect_stdout(saida):
    for i in range(20):
        pf.amostra({"t": i * 1e-4, "y": float(i)})
    time.sleep(0.3)
ok(not pf.falhou and not pf.reinicia and "scope:" not in saida.getvalue() and srv.vivo["meta"] is None,
   f"a rodada com fim e o scope reiniciado no meio: sem aviso de falha e sem refazer o início (como antes): {saida.getvalue()!r}")
pf.fecha()

# outra rodada que começa a publicar no meio da bancada (um run.py com --scope): a bancada é recusada (409, outra_rodada),
# não entra no scope nem nas páginas (misturada, cresceria sem fim na outra, que não tem janela), e cede o ao vivo, com uma
# linha no log e o aviso do simu; quando a outra termina, ela volta sozinha, com a tela e a tendência inteiras. Quem publica
# sem o número da rodada (um publicador de antes) entra como antes, menos com uma bancada no ao vivo
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)
srv.clientes[:] = []
pb = PublicadorScope(URL, {"planta": "bancada-teste", "rotulo": "dona", "dt": 1e-4, "bancada": {"janela": 50}},
                     periodo=0.05, janela=50)
avisos_pb = []
pb.ao_ceder = avisos_pb.append
for i in range(100):
    pb.amostra({"t": i * 1e-4, "y": float(i)})
time.sleep(0.25)
ok(pb.rodada and srv.vivo["meta"]["_rodada_vivo"] == pb.rodada and srv.vivo["dados"]["y"] == [float(i) for i in range(50, 100)],
   f"a bancada publica com o número que o scope deu à rodada ({pb.rodada})")
dona = pb.rodada
intrusa = posta_json({"tipo": "inicio", "meta": {"planta": "rodada-teste", "rotulo": "intrusa", "dt": 1e-4}}).get("rodada")
olho = srv.FilaCliente()
srv.clientes[:] = [olho]
saida = io.StringIO()
with contextlib.redirect_stdout(saida):
    for i in range(100, 200):
        pb.amostra({"t": i * 1e-4, "y": float(i)})
    time.sleep(0.3)
    for i in range(200, 300):
        pb.amostra({"t": i * 1e-4, "y": float(i)})
    time.sleep(0.3)
ok(srv.vivo["meta"]["rotulo"] == "intrusa" and srv.vivo["dados"] == {} and srv.vivo["bancada"] is None and olho.qsize() == 0
   and pb.cedida and pb.rede and avisos_pb == [True] and saida.getvalue().count("scope:") == 1,
   f"a bancada depois de outra rodada começar: nada dela no scope nem na página; ela cede o ao vivo, com uma linha no log "
   f"e o aviso ({saida.getvalue().strip()!r}, {avisos_pb})")
st_sem = posta({"tipo": "dados", "lote": {"t": [0.0], "y": [1.0]}}, numera=False)
st_outra = posta({"tipo": "dados", "lote": {"t": [1e-4], "y": [9.0]}, "rodada": dona})
st_certa = posta({"tipo": "dados", "lote": {"t": [2e-4], "y": [2.0]}, "rodada": intrusa})
st_fim = posta({"tipo": "fim", "rodada": dona})
ok(st_sem == 200 and st_outra == 409 and st_certa == 200 and st_fim == 409 and srv.vivo["dados"]["y"] == [1.0, 2.0]
   and srv.vivo["fim"] is False,
   f"com o número da rodada certa, ou sem número (um publicador de antes) numa rodada com fim, entra; com o de outra, não, "
   f"nem o fim: {st_sem}, {st_outra}, {st_certa}, {st_fim}")
# o lote vai ao scope e às filas numa trava só: ninguém se inscreve entre guardar e difundir (a foto já com o lote, e o lote
# de novo na fila: a página o desenharia duas vezes). A trava do scope trocada por uma espiã: cada vez que alguém vai pegá-la,
# um leitor se inscreve antes (a foto e a inscrição, como o /eventos); com duas travas no /publicar, um deles cairia no meio
original = srv.trava


class TravaEspia:                                        # (também logo depois de soltá-la: o que for às filas fora dela)
    def __init__(self):
        self.leitores = []

    def inscreve(self):
        if threading.current_thread() is not threading.main_thread():   # só o /publicar (a thread do servidor)
            with original:
                q = srv.FilaCliente()
                self.leitores.append((list(srv.vivo["dados"].get("t", [])), q))
                srv.clientes.append(q)

    def __enter__(self):
        self.inscreve()
        original.acquire()
        return self

    def __exit__(self, *a):
        original.release()
        self.inscreve()


espia = TravaEspia()
srv.clientes[:] = []
srv.trava = espia
try:
    posta({"tipo": "dados", "lote": {"t": [3e-4], "y": [3.0]}, "rodada": intrusa})
finally:
    srv.trava = original
srv.clientes[:] = []
vistos = [foto + [t for x in q.queue if x.startswith(b"event: dados\n") for t in json.loads(x.split(b"data: ", 1)[1])["t"]]
          for foto, q in espia.leitores]
ok(espia.leitores and all(len(v) == len(set(v)) and 3e-4 in v for v in vistos) and srv.vivo["dados"]["t"] == [0.0, 2e-4, 3e-4],
   f"o /publicar guarda e difunde o lote numa trava só: quem se inscreve a cada vez que ela é pega vê o lote uma vez só "
   f"({len(espia.leitores)} inscrições, {vistos})")
with contextlib.redirect_stdout(saida):                  # a outra termina: a bancada volta sozinha (tenta a cada RETOMA_S)
    posta({"tipo": "fim", "rodada": intrusa})
    for i in range(300, 320):
        pb.amostra({"t": i * 1e-4, "y": float(i)})
    fim_t = time.monotonic() + 3 * publica_mod.RETOMA_S
    while time.monotonic() < fim_t and (srv.vivo["meta"] or {}).get("rotulo") != "dona":
        time.sleep(0.05)
    time.sleep(0.3)
vy, tend = (srv.vivo["dados"] or {}).get("y") or [], (srv.vivo["bancada"] or {}).get("tendencia") or {}
ok(srv.vivo["meta"]["rotulo"] == "dona" and srv.vivo["janela"] == 50 and vy == [float(i) for i in range(270, 320)]
   and tend.get("i0") == 0 and len(tend.get("t0") or []) > 0 and not pb.cedida and avisos_pb == [True, False],
   f"quando a outra termina, a bancada volta ao ao vivo: a janela inteira ({len(vy)} amostras, até {vy[-1] if vy else None}), "
   f"a tendência inteira ({len(tend.get('t0') or [])} colunas) e o aviso de que voltou ({avisos_pb})")
st_antigo = posta({"tipo": "dados", "lote": {"t": [9.0], "y": [9.0]}}, numera=False)
st_nenhum = posta({"tipo": "fim", "rodada": None})
ok(st_antigo == 409 and st_nenhum == 409 and srv.vivo["fim"] is False and 9.0 not in srv.vivo["dados"]["t"],
   f"com uma bancada no ao vivo, quem publica sem número (um de antes, ou um daqui cujo início não chegou) não entra, nem o "
   f"fim dele: {st_antigo}, {st_nenhum}")
# o scope reinicia, e uma rodada nova começa antes de a bancada mandar o início de novo: a bancada não a tira do ao vivo
# (antes, o início de volta entrava sempre, e a rodada que o usuário acabou de começar é que parava de publicar)
with pb.trava:                                           # (a bancada parada um instante, como no meio de um envio)
    pb.reinicia = True                                   # o 409 sem_inicio que ela recebeu do scope reiniciado
    srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)
    nova = posta_json({"tipo": "inicio", "meta": {"planta": "rodada-teste", "rotulo": "nova", "dt": 1e-4}}).get("rodada")
with contextlib.redirect_stdout(saida):
    for i in range(320, 340):
        pb.amostra({"t": i * 1e-4, "y": float(i)})
    time.sleep(0.4)
st_nova = posta({"tipo": "dados", "lote": {"t": [0.0], "y": [5.0]}, "rodada": nova})
ok(srv.vivo["meta"]["rotulo"] == "nova" and pb.cedida and st_nova == 200 and srv.vivo["dados"]["y"] == [5.0],
   f"o scope reiniciado e uma rodada nova antes da bancada voltar: a nova fica no ao vivo e a bancada cede ({st_nova})")
pb.fecha()
ok(srv.vivo["fim"] is False and srv.vivo["meta"]["rotulo"] == "nova", "o fim da bancada que cedeu não termina a outra")
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)   # o scope reiniciou no meio de um run.py de antes
srv.clientes[:] = [olho2 := srv.FilaCliente()]
st_velho = posta({"tipo": "dados", "lote": {"t": [0.0], "y": [1.0]}}, numera=False)
ok(st_velho == 200 and srv.vivo["dados"] == {} and olho2.qsize() == 1,
   f"um publicador de antes, com o scope reiniciado no meio: 200 (ele não conhece o 409: sem aviso falso de falha), os dados "
   f"vão às páginas abertas e não ficam no scope ({st_velho})")
srv.clientes[:] = []
srv.vivo.update(meta=None, dados={}, fim=False, janela=0, bancada=None)

# o mostrador e a tendência seguem nos quadros (a janela curta): um "bancada" a cada envio, com o valor atual andando, também
# quando nada rola (antes, só ia com amostras rolando: nos quadros, nunca)
pq = PublicadorScope("nenhum", {"dt": 1e-4}, periodo=0.25, janela=200)
pq.vivo = False
pq.th.join()
pq.vivo = True
enviados = []
pq._post = enviados.append
for i in range(200):                                     # a 1ª janela rola
    pq.amostra({"t": i * 1e-4, "v": float(i)})
pq._envia()
base = len([o for o in enviados if o["tipo"] == "bancada"])
t_ = 200
for periodo in range(20):                                # salto, quadro novo, quadro cheio, envio
    for _ in range(50):
        pq.salto({"t": t_ * 1e-4, "v": float(t_)}); t_ += 10
    pq.quadro_novo()
    for _ in range(200):
        pq.amostra({"t": t_ * 1e-4, "v": float(t_)}); t_ += 1
    pq._envia()
bs = [o for o in enviados if o["tipo"] == "bancada"][base:]
ok(len(bs) == 20 and len([o for o in enviados if o["tipo"] == "quadro"]) == 20 and bs[-1]["atual"]["v"] == float(t_ - 1)
   and len([b for b in bs if "tendencia" in b]) >= 4,
   f"nos quadros, o mostrador vai a cada envio ({len(bs)} de 20) com o valor atual andando, e a tendência ~1 vez/s")
pq.salto({"t": t_ * 1e-4, "v": 7.0})                     # só o salto (nenhuma amostra na tela): o mostrador vai também
enviados.clear()
pq._envia()
ok([o["tipo"] for o in enviados] == ["bancada"] and enviados[0]["atual"]["v"] == 7.0, "só o salto andou: vai o mostrador, sem dados")
enviados.clear()
pq._envia()
ok(enviados == [], "nada andou: nada vai")

# nada não finito chega à página: o eficaz e a média de um sinal que diverge (1e150…1e160, 1e307) não estouram, e um
# Infinity que escapasse vira null no JSON (o JSON.parse da página recusaria a mensagem e o mostrador parava)
f1 = PublicadorScope._foto_bancada({"t": 1.0, "x": 1e160}, {"x": [10.0 ** e for e in range(150, 161)], "z": [1e307] * 100}, None)
json.dumps(f1, allow_nan=False)
ok(f1["eficaz"]["x"] is not None and 1e159 < f1["eficaz"]["x"] < 1e160 and f1["media"]["z"] == 1e307 and f1["eficaz"]["z"] == 1e307,
   f"o eficaz e a média de um sinal enorme saem finitos: {f1['eficaz']['x']}, {f1['media']['z']}")
pi = PublicadorScope(URL, {"planta": "bancada-teste", "rotulo": "infinito", "dt": 1e-4, "bancada": {"janela": 50}},
                     periodo=10, janela=50)
pi._post({"tipo": "bancada", "t": 1.0, "atual": {"x": float("inf"), "y": float("nan"), "w": 2.0}})
ok(srv.vivo["bancada"]["atual"] == {"x": None, "y": None, "w": 2.0}, f"um Infinity ou NaN chega como null: {srv.vivo['bancada']['atual']}")
pi.vivo = False

# amostras a menos de 1 µs uma da outra: cada uma com o seu instante na tela (com 6 casas, dez caíam no mesmo), e um valor
# pequeno (0,32 µA) não vira 0
def fino():
    pf_ = PublicadorScope(URL, {"planta": "bancada-teste", "rotulo": "fino", "dt": 1e-7, "bancada": {"janela": 50}}, periodo=10, janela=50)
    for i in range(50):
        pf_.amostra({"t": 60 + i * 1e-7, "i": 3.2e-7, "c": 0.25 if i < 40 else 0.5})
    pf_.amostra({"t": 60 + 50 * 1e-7, "i": 3.2e-7, "c": float("nan")})   # a do fim: o código do controle não escreveu
    pf_._envia()
    pf_.vivo = False
    return srv.vivo["dados"], pf_.ultimo
df_, ult = fino()
passos_ = np.diff(df_["t"])
ok(len(set(df_["t"])) == 50 and np.all(np.abs(passos_ - 1e-7) < 1e-11) and df_["i"][0] == 3.2e-7,
   f"amostras a 0,1 µs aos 60 s: {len(set(df_['t']))} instantes diferentes de 50, e 0,32 µA chega como {df_['i'][0]}")
ok(ult["c"] == 0.5, f"a amostra do fim (sem o valor do código) não apaga o valor atual do mostrador: {ult['c']}")

# um envio que falha (o scope ocupado): a tela volta inteira no seguinte, sem um buraco no meio
pb_ = PublicadorScope(URL, {"planta": "bancada-teste", "rotulo": "buraco", "dt": 1e-4, "bancada": {"janela": 300}}, periodo=10, janela=300)
i_ = 0
def anda_(n):
    global i_
    for _ in range(n):
        pb_.amostra({"t": i_ * 1e-4, "y": float(i_)}); i_ += 1
    pb_.prox_tenta = 0.0
    pb_._envia()
anda_(50)
certo_, pb_.url = pb_.url, "http://127.0.0.1:9/maisim/scope/publicar"
with contextlib.redirect_stdout(io.StringIO()):
    anda_(50)
pb_.url = certo_
anda_(50)
ok(srv.vivo["dados"]["y"] == [float(i) for i in range(150)], f"um envio perdido não deixa buraco: {len(srv.vivo['dados']['y'])} amostras de 150")
pb_.vivo = False

# quem estava no ao vivo morreu sem dizer "fim" (um run.py interrompido): o Run que cedeu volta sozinho
posta({"tipo": "inicio", "meta": {"planta": "x", "rotulo": "morta", "dt": 1e-4}})
cedo = posta({"tipo": "inicio", "retoma": True, "meta": {"planta": "x", "rotulo": "volta", "dt": 1e-4, "bancada": {"janela": 5}}})
srv.vivo["quando"] -= srv.MUDO_S + 1
tarde = posta({"tipo": "inicio", "retoma": True, "meta": {"planta": "x", "rotulo": "volta", "dt": 1e-4, "bancada": {"janela": 5}}})
ok(cedo == 409 and tarde == 200 and srv.vivo["meta"]["rotulo"] == "volta", f"o ao vivo de quem não manda nada há {srv.MUDO_S:g} s fica livre: {cedo} → {tarde}")
servidor.shutdown()

# um motor de antes (sem o INITB ou o STEPSB): o servidor o reconhece, seja qual for o idioma da mensagem que a página recebe
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import socketserver, threading  # noqa: E401,E402
import motor as motor_mod  # noqa: E402


class MotorVelho(socketserver.StreamRequestHandler):
    def handle(self):
        for ln in self.rfile:
            self.wfile.write(b"ERR unknown command: " + ln.split()[0] + b" (commands: [PING, INIT])\n")


with socketserver.ThreadingTCPServer(("127.0.0.1", 0), MotorVelho) as velho:
    velho.daemon_threads = True
    threading.Thread(target=velho.serve_forever, daemon=True).start()
    M, ach = motor_mod.Motor(velho.server_address[1]), []
    for c in ("INITB 1e-6", "STEPSB 1 2 0 0"):
        try:
            M.cmd(c)
        except motor_mod.ErroMotor as e:
            ach.append((motor_mod.desconhece(e, c.split()[0]), motor_mod.desconhece(e, "STEPS"), "unknown" in str(e)))
    velho.shutdown()
ok(ach == [(True, False, False)] * 2, f"um motor sem o INITB ou o STEPSB é reconhecido, com a mensagem já traduzida: {ach}")

print(f"\n{total - falhas}/{total} OK")
raise SystemExit(1 if falhas else 0)
