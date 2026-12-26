"""O Scope de bancada, sem Gecko: o "Capturar a tela" do publicador (scope/publica.py: a janela, o mostrador e a tendência de
agora num .npz, com o meta dizendo que é uma captura e de quando; a bancada segue e o meta da rodada não muda), a gravação do
Parar com o mostrador e a tendência (a chave bancada, fora dos canais e fora do meta), e quem lê essas gravações: o servidor do
scope (o binário e o JSON da página levam a chave à parte; a lista diz de onde veio cada uma, nos dois idiomas), o Figuras
(a chave não vira sinal; um trecho longe do zero tem o eixo contado desde o começo dele) e o resumo da rodada."""
import json, math, os, re, sys, tempfile
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(AQUI, "..", "..")
sys.path[:0] = [os.path.join(RAIZ, "scope"), os.path.join(RAIZ, "config"), os.path.join(RAIZ, "simu")]
from publica import PublicadorScope  # noqa: E402
import ler_config  # noqa: E402

falhas, total = 0, 0


def ok(c, t):
    global falhas, total
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c); total += 1


TMP = tempfile.mkdtemp(prefix="bancada_captura_")
for k, v in ler_config.carrega("teste").items():
    os.environ.setdefault(k, v)
os.environ["MAISIM_RODADAS"] = TMP                        # as gravações deste teste (o servidor do scope só lê as das pastas dele)
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("scope_servidor", os.path.join(RAIZ, "scope", "servidor.py"))
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)
import lingua  # noqa: E402
import figura  # noqa: E402

# 1. a captura: a janela de agora, o mostrador e a tendência; o meta diz captura e quando; a bancada segue
DT = 1e-4
meta_rodada = {"planta": "gecko-maisim", "rotulo": "bancada_teste", "modelo": "circuitos/b.ipes", "dt": DT}
p = PublicadorScope("nenhum", meta_rodada, janela=200)
for i in range(50_000):
    t = i * DT
    p.amostra({"t": t, "v": 2.0, "s": math.sin(2 * math.pi * 50 * t)})
pasta = os.path.join(TMP, "2026-12-20_150000_bancada_teste")
os.makedirs(pasta)
cap = os.path.join(pasta, "scope_bancada_teste_captura1.npz")
vivos = [{"alvo": "Vref", "tipo": "botao", "valor": 3.5}]
t_cap, n_cap = p.captura(cap, {"captura": 1, "vivos_agora": vivos})
z = np.load(cap)
mc = json.loads(str(z["meta"]))
ok(abs(t_cap - 4.9999) < 1e-9 and n_cap == 200, f"a captura devolve o instante e as amostras da janela ({t_cap}, {n_cap})")
ok(sorted(z.files) == ["bancada", "meta", "s", "t", "v"] and len(z["t"]) == 200 and abs(z["t"][-1] - 4.9999) < 1e-9,
   f"a captura: a janela inteira de agora, mais o meta e a chave bancada ({sorted(z.files)})")
ok(mc.get("origem") == "captura" and mc.get("captura") == 1 and abs(mc.get("t_captura") - 4.9999) < 1e-9
   and mc.get("vivos_agora") == vivos and mc.get("bancada") == {"t0": float(z["t"][0]), "t1": float(z["t"][-1]), "janela": 200}
   and mc.get("rotulo") == "bancada_teste",
   f"o meta da captura: a origem, o número, o instante, a posição dos controles e de quando a quando ({ {k: mc.get(k) for k in ('origem', 'captura', 't_captura')} })")
b = json.loads(str(z["bancada"]))
T = b.get("tendencia") or {}
ok(b["mostrador"]["atual"]["v"] == 2.0 and abs(b["mostrador"]["eficaz"]["s"] - 1 / math.sqrt(2)) < 1e-3 and "tipo" not in b["mostrador"]
   and abs(b["mostrador"]["t"] - 4.9999) < 1e-9,
   "a chave bancada: o mostrador de agora (o valor atual, a média e o eficaz da janela)")
ok(len(T.get("t0", [])) > 10 and T["i0"] == 0 and abs(min(x for x in T["min"]["s"] if x is not None) + 1) < 1e-3
   and abs(max(x for x in T["max"]["s"] if x is not None) - 1) < 1e-3 and T["t0"][0] == 0.0,
   f"a chave bancada: a tendência inteira da sessão, desde t = 0 ({len(T.get('t0', []))} colunas, o seno entre −1 e 1)")
ok("origem" not in meta_rodada and "t_captura" not in p.meta and "captura" not in p.meta,
   "o meta da rodada não muda com a captura (o do Parar continua o da bancada)")
for i in range(50_000, 60_000):                           # a bancada segue depois da captura
    p.amostra({"t": i * DT, "v": 2.0, "s": math.sin(2 * math.pi * 50 * i * DT)})
ok(len(p.tudo["t"]) == 200 and abs(p.tudo["t"][-1] - 5.9999) < 1e-9, "a bancada segue depois da captura (a janela anda)")

# 2. a gravação do Parar: a última janela, com a origem e a chave bancada (o mostrador e a tendência inteira)
fim = os.path.join(pasta, "scope_bancada_teste.npz")
p.fecha(fim)
zf = np.load(fim)
mf, bf = json.loads(str(zf["meta"])), json.loads(str(zf["bancada"]))
ok(mf.get("origem") == "bancada" and mf["bancada"]["t1"] == float(zf["t"][-1]) and sorted(zf.files) == ["bancada", "meta", "s", "t", "v"],
   f"o Parar: a última janela, com a origem e a chave bancada ({mf.get('origem')}, {sorted(zf.files)})")
ok(len(bf["tendencia"]["t0"]) >= len(T["t0"]) and bf["tendencia"]["t1"][-1] >= 5.99 and bf["mostrador"]["atual"]["v"] == 2.0,
   f"o Parar: a tendência até o fim ({len(bf['tendencia']['t0'])} colunas, até {bf['tendencia']['t1'][-1]:.3f} s) e o mostrador")

# a rodada com fim: nada muda (sem chave bancada, sem origem); a captura só na bancada
q = PublicadorScope("nenhum", {"dt": DT})
for i in range(100):
    q.amostra({"t": i * DT, "v": 1.0})
com_fim = os.path.join(TMP, "scope_com_fim.npz")
q.fecha(com_fim)
zq = np.load(com_fim)
ok(sorted(zq.files) == ["meta", "t", "v"] and "origem" not in json.loads(str(zq["meta"])), "a rodada com fim grava como antes (sem a chave bancada, sem origem)")
try:
    q.captura(os.path.join(TMP, "scope_x.npz"))
    recusou = False
except ValueError:
    recusou = True
ok(recusou and not os.path.exists(os.path.join(TMP, "scope_x.npz")), "a captura numa rodada com fim é recusada (só a bancada)")

# 3. o servidor do scope: a chave bancada não é canal; vai no cabeçalho do binário e no JSON; a lista diz de onde veio
cab_bin, canais, _, _ = srv.le_npz_bin(cap)
H = int.from_bytes(cab_bin[4:8], "little")
cab = json.loads(cab_bin[8:8 + H])
ok(sorted(c["nome"] for c in canais) == ["s", "t", "v"] and cab.get("bancada", {}).get("mostrador", {}).get("atual", {}).get("v") == 2.0
   and len(cab["bancada"]["tendencia"]["t0"]) == len(T["t0"]),
   f"o binário da página: os canais sem a chave bancada, que vai no cabeçalho ({sorted(c['nome'] for c in canais)})")
js = srv.le_npz(cap)
ok(sorted(js["dados"]) == ["s", "t", "v"] and js.get("bancada", {}).get("mostrador", {}).get("atual", {}).get("v") == 2.0,
   "o JSON da página (o caminho de antes): a mesma coisa")
cab_q, canais_q, _, _ = srv.le_npz_bin(com_fim)
ok("bancada" not in json.loads(cab_q[8:8 + int.from_bytes(cab_q[4:8], "little")]) and sorted(c["nome"] for c in canais_q) == ["t", "v"],
   "uma gravação sem a chave: o cabeçalho como antes")
with lingua.com("pt"):
    r_cap, r_fim, r_q = srv.rotulo_rodada(srv.Path(cap)), srv.rotulo_rodada(srv.Path(fim)), srv.rotulo_rodada(srv.Path(com_fim))
with lingua.com("en"):
    e_cap, e_fim = srv.rotulo_rodada(srv.Path(cap)), srv.rotulo_rodada(srv.Path(fim))
ok(re.search(r"captura 1 do Run em 5 s \(janela de [\d.]+ s em [\d.]+ s\)", r_cap) and re.search(r"continuous-run capture 1 at 5 s \([\d.]+ s window at [\d.]+ s\)", e_cap),
   f"a lista: a captura diz o que é, quando e de quando é a janela, nos dois idiomas ({r_cap!r} / {e_cap!r})")
ok("Run: a última janela (0.0199 s em 5.98 s)" in r_fim and "Continuous: the last window (0.0199 s at 5.98 s)" in e_fim,   # 200 amostras: 199 Δt
   f"a lista: o Parar da bancada diz que é a última janela, de que tamanho e de quando ({r_fim!r})")
# (o nome da pasta temporária é ao acaso: pode ter "captura 1…")
ok("última janela" not in r_q and "captura 1 do Run" not in r_q, f"a lista: uma rodada com fim, sem origem ({r_q!r})")
antiga = dict(mf); antiga.pop("origem")                   # uma gravação do Parar de antes (a F4: o meta.bancada, sem a origem)
ok(srv.origem_rodada(antiga).startswith(lingua.tr("scope_srv.origem_bancada", jan="", t0="")[:8]),
   "a lista: uma gravação da bancada de antes (sem a origem) também diz que é a última janela")
ok(srv.figura.fmt_dur(37) == "37 s" and srv.figura.fmt_dur(2232.4) == "37 min 12 s" and srv.figura.fmt_dur(7530) == "2 h 05 min",
   "o instante da bancada como a página o escreve (37 s · 37 min 12 s · 2 h 05 min)")

# 4. o Figuras: a chave bancada não vira sinal; um trecho longe do zero conta o eixo desde o começo dele
sinais, _ = figura.le_rodada(cap)
ok(sorted(sinais) == ["s", "v"], f"o Figuras lê a captura sem a chave bancada ({sorted(sinais)})")
try:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.axes import Axes
    rotulos, limites = [], []
    set_xlabel, set_xlim = Axes.set_xlabel, Axes.set_xlim
    Axes.set_xlabel = lambda self, s, *a, **k: (rotulos.append(s), set_xlabel(self, s, *a, **k))[1]
    Axes.set_xlim = lambda self, *a, **k: (limites.append(a) if len(a) == 2 and all(isinstance(x, float) for x in a) else None,
                                           set_xlim(self, *a, **k))[1]   # só as do figura.py (o matplotlib também chama)
    pedido = {"arq": cap, "paineis": [{"sinais": [{"canal": "s"}]}], "estilo": {"preset": "ieee1", "lingua": "pt"}, "formato": "previa"}
    figura.figura(pedido, resolve=lambda rel: rel)
    ok(rotulos and rotulos[-1].startswith("Tempo desde t = 4.98 s (ms)") and limites and abs(limites[-1][0]) < 1e-9 and abs(limites[-1][1] - 19.9) < 1e-6,
       f"o Figuras: a captura aos 5 s, janela de 20 ms, tem o eixo em ms desde o começo dela ({rotulos[-1]!r}, {limites[-1]})")
    rotulos.clear(); limites.clear()
    figura.figura(dict(pedido, arq=com_fim), resolve=lambda rel: rel)
    ok(rotulos and rotulos[-1].startswith("Tempo (ms)") and abs(limites[-1][0]) < 1e-9,
       f"o Figuras: uma rodada que começa em 0 continua como antes ({rotulos[-1]!r})")
    rotulos.clear()
    figura.figura(dict(pedido, estilo={"preset": "ieee1", "lingua": "en"}), resolve=lambda rel: rel)
    ok(rotulos and rotulos[-1].startswith("Time since t = 4.98 s (ms)"), f"o Figuras em inglês ({rotulos[-1]!r})")
    Axes.set_xlabel, Axes.set_xlim = set_xlabel, set_xlim
except ImportError:
    print("--    sem o matplotlib: o eixo do Figuras não foi conferido")

# 5. o resumo da rodada lê o Parar da bancada (a chave bancada não é um sinal)
import resumo_rodada  # noqa: E402
destino = os.path.join(TMP, "resumo")
os.makedirs(destino)
try:
    resumo_rodada.escreve(fim, destino, estado={"estado": "parada", "segundos": 1.0})
    texto = open(os.path.join(destino, "resumo.md"), encoding="utf-8").read()
    escreveu = True
except Exception as e:
    texto, escreveu = repr(e), False
ok(escreveu and "| bancada " not in texto and "`bancada`" not in texto and "s" in texto,
   f"o resumo da rodada lê o Parar da bancada sem tomar a chave bancada por sinal ({texto[:80]!r})")

import shutil  # noqa: E402
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{total - falhas}/{total} OK" if not falhas else f"\n{falhas} FALHA(S) de {total}")
sys.exit(1 if falhas else 0)
