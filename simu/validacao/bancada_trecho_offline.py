"""O "Gravar daqui" da bancada, sem Gecko: o trecho do publicador (scope/publica.py: as próximas amostras em resolução cheia,
à parte da janela; fecha sozinho nos segundos pedidos, nas duas pontas, ou no limite de amostras, noutra linha; o Parar no
meio fecha o que foi gravado, marcado incompleto; um de cada vez; um canal que falte numa amostra vira NaN; as amostras do
salto não entram), e quem lê a pasta do trecho: a lista do scope (de onde veio, nos dois idiomas) e o resumo da rodada."""
import json, math, os, sys, tempfile, threading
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


TMP = tempfile.mkdtemp(prefix="bancada_trecho_")
for k, v in ler_config.carrega("teste").items():
    os.environ.setdefault(k, v)
os.environ["MAISIM_RODADAS"] = TMP
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("scope_servidor", os.path.join(RAIZ, "scope", "servidor.py"))
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)
import lingua  # noqa: E402
import resumo_rodada  # noqa: E402

DT = 1e-4
meta_rodada = {"planta": "gecko-maisim", "rotulo": "bancada_teste", "modelo": "circuitos/b.ipes", "dt": DT}


class Fim:
    """O ao_fim do trecho: guarda o que veio e de que linha."""
    def __init__(self):
        self.ev, self.tr, self.completo, self.linha = threading.Event(), None, None, None

    def __call__(self, tr, completo):
        self.tr, self.completo, self.linha = tr, completo, threading.current_thread()
        self.ev.set()


def anda(p, i0, n, extra=None):
    for i in range(i0, i0 + n):
        t = i * DT
        c = {"t": t, "v": 2.0, "s": math.sin(2 * math.pi * 50 * t)}
        if extra:
            c.update(extra(i))
        p.amostra(c)
    return i0 + n


# 1. o trecho completo: 0,01 s com Δt de amostra 1e-4 são 101 amostras (as duas pontas), contíguas, sem buraco
p = PublicadorScope("nenhum", meta_rodada, janela=200)
i = anda(p, 0, 5000)
f1 = Fim()
prog = {"feito": 0.0}
ok(p.grava_trecho(0.01, 101, f1, prog) is True and p.trecho_gravando(), "o pedido: o trecho começa a gravar")
ok(p.grava_trecho(0.01, 101, Fim()) is False, "um de cada vez: um segundo pedido com um trecho gravando é recusado")
i = anda(p, i, 100)
ok(not f1.ev.is_set() and p.trecho_gravando() and abs(prog["feito"] - 0.0099) < 1e-12, f"100 amostras de 101: ainda gravando (o andamento: {prog['feito']:.4f} s)")
i = anda(p, i, 1)
f1.ev.wait(5)
tr = f1.tr or {}
d = tr.get("dados") or {}
tt = np.frombuffer(d["t"], dtype=float) if "t" in d else np.array([])
ok(f1.completo is True and tr.get("n") == 101 and len(tt) == 101 and abs(tt[0] - 0.5) < 1e-12 and abs(tt[-1] - 0.51) < 1e-12
   and np.allclose(np.diff(tt), DT) and f1.linha is not threading.main_thread() and not p.trecho_gravando(),
   f"completo: 101 amostras de t = 0,5 a 0,51 s, contíguas, fechado noutra linha ({tr.get('n')}, {tt[:1]}…{tt[-1:]})")
ok(sorted(d) == ["s", "t", "v"] and all(len(v) == 101 for v in d.values()) and set(np.frombuffer(d["v"], dtype=float)) == {2.0},
   f"os canais todos, do mesmo tamanho ({sorted(d)})")
i = anda(p, i, 50)
ok(f1.tr["n"] == 101, "depois de fechado, o trecho não cresce (a bancada segue sem ele)")

# 2. o limite de amostras: o trecho fecha nele mesmo com segundos sobrando
f2 = Fim()
p.grava_trecho(10.0, 37, f2)
i = anda(p, i, 60)
f2.ev.wait(5)
ok(f2.completo is True and (f2.tr or {}).get("n") == 37, f"o limite de amostras fecha o trecho ({(f2.tr or {}).get('n')})")

# 3. um canal que falte numa amostra vai como NaN; o salto (a bancada andando sem ler) não entra
f3 = Fim()
p.grava_trecho(0.0009, 10, f3)
i = anda(p, i, 3)
p.salto({"t": i * DT + 0.5 * DT, "v": 99.0, "s": 0.0})
p.amostra({"t": i * DT, "v": 3.0}); i += 1             # sem o "s"
i = anda(p, i, 10)
f3.ev.wait(5)
d3 = (f3.tr or {}).get("dados") or {}
s3, v3 = np.frombuffer(d3.get("s", b""), dtype=float), np.frombuffer(d3.get("v", b""), dtype=float)
ok(f3.tr and f3.tr["n"] == 10 and 99.0 not in v3 and math.isnan(s3[3]) and v3[3] == 3.0,
   f"o canal que falta: NaN; a amostra do salto não entra ({v3[:6]}, {s3[3:6]})")

# 4. o Parar no meio: o fecha() da bancada fecha o trecho com o que foi gravado, marcado incompleto (na mesma linha: o simu
# grava a pasta antes de a rodada acabar)
f4 = Fim()
p.grava_trecho(1.0, 10001, f4)
i = anda(p, i, 30)
pasta = os.path.join(TMP, "2026-12-20_150000_bancada_teste")
os.makedirs(pasta)
p.fecha(os.path.join(pasta, "scope_bancada_teste.npz"))
ok(f4.ev.is_set() and f4.completo is False and f4.tr["n"] == 30 and f4.linha is threading.main_thread() and not p.trecho_gravando(),
   f"o Parar no meio: o trecho fecha com as 30 amostras, incompleto ({f4.completo}, {(f4.tr or {}).get('n')})")
p5 = PublicadorScope("nenhum", meta_rodada, janela=200)
f5 = Fim()
p5.grava_trecho(1.0, 10001, f5)
p5.fecha(None)
ok(not f5.ev.is_set() and not p5.trecho_gravando(), "o Parar antes da 1ª amostra do trecho: nada a gravar (o ao_fim não vem)")
try:
    PublicadorScope("nenhum", meta_rodada).grava_trecho(1.0, 10, Fim())
    ok(False, "fora da bancada: recusado")
except ValueError:
    ok(True, "fora da bancada: recusado")

# 5. quem lê a pasta do trecho: a lista do scope e o resumo
dt = os.path.join(TMP, "2026-12-20_150100_bancada_teste_trecho2")
os.makedirs(dt)
npz = os.path.join(dt, "scope_bancada_teste.npz")
mt = dict(meta_rodada, origem="trecho", trecho={"n": 2, "t0": 0.5, "t1": 0.51, "pedido": 0.01, "completo": True, "bancada": os.path.basename(pasta)},
          vivos_agora=[{"alvo": "Vref", "valor": 3.5}])
np.savez_compressed(npz, meta=np.array(json.dumps(mt)), **{k: np.frombuffer(v, dtype=float) for k, v in d.items()})
with lingua.com("pt"):
    o_pt = srv.origem_rodada(mt)
    o_pt_parado = srv.origem_rodada(dict(mt, trecho=dict(mt["trecho"], completo=False)))
with lingua.com("en"):
    o_en = srv.origem_rodada(mt)
ok(o_pt.startswith("trecho 2 do Run: ") and ("0,01 s" in o_pt or "0.01 s" in o_pt), f"a lista do scope, em português: {o_pt!r}")
ok(o_en.startswith("stretch 2 of the continuous run: ") and "from" in o_en, f"a lista do scope, em inglês: {o_en!r}")
ok(o_pt_parado.endswith("(parado antes do fim)"), f"o trecho parado antes do fim diz isso: {o_pt_parado!r}")
with lingua.com("pt"):
    resumo_rodada.escreve(npz, dt, estado={"estado": "fim"})
md = open(os.path.join(dt, "resumo.md"), encoding="utf-8").read()
ok("trecho 2 de um Run" in md and os.path.basename(pasta) in md and "vivos.jsonl" in md and "o Parar veio antes" not in md,
   "o resumo diz que é um trecho da bancada, de qual pasta, e onde estão os movimentos de antes")
np.savez_compressed(npz, meta=np.array(json.dumps(dict(mt, trecho=dict(mt["trecho"], completo=False)))), **{k: np.frombuffer(v, dtype=float) for k, v in d.items()})
with lingua.com("en"):
    resumo_rodada.escreve(npz, dt, estado={"estado": "parada"})
md = open(os.path.join(dt, "resumo.md"), encoding="utf-8").read()
ok("stretch 2 of a continuous run" in md and "Stop came before the" in md, "em inglês, incompleto: o resumo diz que o Parar veio antes")

# o trecho completo fecha noutra linha: no idioma de quem começou o Run (o resumo dele saía sempre em português)
class Idioma(Fim):
    def __call__(self, tr, completo):
        self.idioma = lingua.atual()
        super().__call__(tr, completo)
with lingua.com("en"):
    p6, f6 = PublicadorScope("nenhum", meta_rodada, janela=200), Idioma()
    p6.grava_trecho(0.002, 100, f6)
    anda(p6, 0, 60)
    f6.ev.wait(10)
p6.fecha(None)
ok(f6.completo is True and f6.idioma == "en", f"o trecho completo fecha no idioma do Run: {getattr(f6, 'idioma', None)}")

# o resumo e as séries de um trecho longe do zero: os instantes com os algarismos que o trecho pede (com 4, "de 1235 a 1235 s")
tl = 1234.57 + np.arange(2001) * 1e-5
np.savez_compressed(npz, meta=np.array(json.dumps(dict(mt, trecho=dict(mt["trecho"], t0=tl[0], t1=tl[-1])))), t=tl, s=np.sin(tl))
with lingua.com("pt"):
    resumo_rodada.escreve(npz, dt, estado={"estado": "fim"})
md = open(os.path.join(dt, "resumo.md"), encoding="utf-8").read()
ts = [x.split(",")[0] for x in open(os.path.join(dt, "serie", "s.csv"), encoding="utf-8").read().splitlines()[1:]]
ok("1234.57" in md and "1234.59" in md and "1235" not in md and len(set(ts)) == len(ts) > 100,
   f"o resumo diz de 1234.57 a 1234.59 s, e a série tem um instante por ponto: {len(set(ts))} de {len(ts)}")

import shutil  # noqa: E402
shutil.rmtree(TMP, ignore_errors=True)
print(f"{total - falhas} de {total}")  # i18n-ok (log)
raise SystemExit(1 if falhas else 0)
