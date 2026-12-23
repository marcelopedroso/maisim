"""A lista de rodadas do scope (GET /rodadas) com muitas rodadas, sem a instância de teste: o servidor do scope sobe aqui,
numa porta livre, sobre uma pasta de 2000 rodadas falsas (o .npz com o meta, como o simu grava).

Antes, cada pedido varria todas as rodadas por conta própria, e a página que desistia (ela espera 20 s) não parava a
varredura: com vários pedidos juntos (a página inicial, o scope, o celular), cada um levava o tempo de todos, e a fila
crescia (60 a 90 s com 1870 rodadas, 20/12). Confere:
- 12 pedidos juntos, metade desistindo logo: no máximo 6 varreduras (antes, 12), e todos os que esperam recebem a lista inteira, rápido;
- o pedido que chega com uma varredura em andamento recebe uma que começou depois dele (a rodada criada antes do pedido está
  na lista dele);
- pedidos juntos em português e em inglês recebem os rótulos cada um no seu idioma;
- uma varredura que falha não trava as seguintes;
- uma rodada apagada no meio da varredura só sai da lista (a pasta que sumia derrubava o pedido, sem resposta);
- a lista é a mesma de antes: os mesmos campos, as mais novas primeiro, a rodada do simu com a pasta e o tamanho dela;
- a página dos eventos ao vivo que fecha, com o erro que o Windows dá (ConnectionAbortedError), não vira erro do servidor."""
import json, os, shutil, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[2]
TMP = Path(tempfile.mkdtemp(prefix="scope_lista_"))
RODADAS = TMP / "rodadas"
os.environ.update(MAISIM_DADOS=str(TMP), MAISIM_RODADAS=str(RODADAS), MAISIM_PORTA_PAGINA="1", MAISIM_PORTA_SIMU="1",
                  MAISIM_PORTA_SCOPE="1", MAISIM_SCOPE_PASTAS="")
sys.path[:0] = [str(R / "config"), str(R / "scope")]
import servidor as srv  # noqa: E402

N = 2000
falhas = []


def ok(cond, msg):
    print(("OK    " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def cria(i, nome=None):
    nome = nome or f"r{i:04d}"
    d = RODADAS / f"2026-12-20_{i:06d}_{nome}"
    d.mkdir(parents=True)
    meta = {"planta": "gecko-maisim", "rotulo": nome, "modelo": "circuitos/teste.ipes", "dt": 1e-6}
    np.savez(d / f"scope_{nome}.npz", meta=np.array(json.dumps(meta)), t=np.arange(3.0), y=np.ones(3))
    (d / "simu.log").write_text("x" * 100)
    os.utime(d / f"scope_{nome}.npz", (1.7e9 + i, 1.7e9 + i))
    return d


t0 = time.monotonic()
for i in range(N):
    cria(i)
print(f"{N} rodadas falsas em {time.monotonic() - t0:.1f} s ({TMP})", flush=True)

class Servidor(ThreadingHTTPServer):
    """Guarda os erros dos pedidos em vez de imprimi-los: os clientes que desistem (timeout curto) e a falha de
    disco forçada no item 4 são esperados; qualquer outro erro vira FALHA no fim."""
    erros = []

    def handle_error(self, request, client_address):
        self.erros.append(sys.exc_info()[1])


servidor = Servidor(("127.0.0.1", 0), srv.Manipulador)
servidor.daemon_threads = True
threading.Thread(target=servidor.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{servidor.server_address[1]}/maisim/scope/rodadas"

# quantas varreduras: cada uma lê o meta de cada rodada uma vez; conta as da primeira
original_le_meta, contagem, trava_conta = srv.le_meta, {"n": 0}, threading.Lock()
PRIMEIRA = "scope_r0000.npz"
gancho = {"antes": None}                      # chamado antes de cada leitura (o teste da rodada nova segura a varredura aqui)


def le_meta_contando(f, *a, **k):
    if gancho["antes"] is not None:
        gancho["antes"](f)
    if f.name == PRIMEIRA:
        with trava_conta:
            contagem["n"] += 1
    return original_le_meta(f, *a, **k)


srv.le_meta = le_meta_contando


def pede(timeout=60, lingua=None):
    """(segundos, a lista ou None se desistiu, o código)"""
    a = time.monotonic()
    cab = {"Host": "localhost", **({"Cookie": f"maisim-lingua={lingua}"} if lingua else {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, headers=cab), timeout=timeout) as r:
            return time.monotonic() - a, json.loads(r.read()), r.status
    except urllib.error.HTTPError as e:
        return time.monotonic() - a, None, e.code
    except Exception:
        return time.monotonic() - a, None, None


# 1. a lista, como antes
dur1, lst, st = pede()
dur2, _, _ = pede()
campos = {"arq", "mtime", "tamanho", "rotulo", "pasta", "pasta_tam", "guardada", "nome", "modelo", "do_simu"}
ok(st == 200 and len(lst) == N and all(set(x) == campos for x in lst), f"a lista: {N} rodadas, os mesmos campos ({st}, {len(lst or [])})")
ok([x["mtime"] for x in lst] == sorted((x["mtime"] for x in lst), reverse=True) and lst[0]["nome"] == f"r{N - 1:04d}",
   "as mais novas primeiro")
ok(lst[0]["pasta"] and lst[0]["do_simu"] and lst[0]["pasta_tam"] > lst[0]["tamanho"] and lst[0]["guardada"] is False,
   f"a rodada do simu leva a pasta e o tamanho dela ({lst[0]['pasta_tam']} > {lst[0]['tamanho']})")
print(f"uma lista sozinha: {dur1:.2f} s (fria), {dur2:.2f} s", flush=True)

# 2. 12 pedidos juntos, metade desistindo logo (a página que espera 20 s, aqui 0,05 s)
contagem["n"] = 0
res = [None] * 12
largada = threading.Barrier(12)
ths = [threading.Thread(target=lambda i=i: (largada.wait(), res.__setitem__(i, pede(0.05 if i % 2 else 60)))) for i in range(12)]
a = time.monotonic()
for t in ths:
    t.start()
for t in ths:
    t.join()
total = time.monotonic() - a
time.sleep(max(1.0, 3 * dur2))                # (as varreduras dos que desistiram, se continuarem, terminam aqui)
esperam = [r for i, r in enumerate(res) if i % 2 == 0]
ok(all(r[2] == 200 and r[1] and len(r[1]) == N for r in esperam),
   f"12 pedidos juntos: os 6 que esperam recebem a lista inteira ({[r[2] for r in esperam]})")
# (cada pedido espera a varredura que começa depois dele; com a varredura ocupando o processador, o servidor aceita os
# pedidos aos poucos, e os que chegam com a 2ª andando esperam a 3ª: algumas, não uma por pedido)
ok(contagem["n"] <= 6, f"12 pedidos juntos: {contagem['n']} varredura(s) (antes, uma por pedido)")
ok(total < max(3.0, 4 * dur2), f"12 pedidos juntos: {total:.2f} s para todos (uma lista sozinha: {dur2:.2f} s)")

# 2b. pedidos juntos em português e em inglês: cada um com os rótulos no seu idioma (a data: dia/mês × mês/dia)
dia_mes = time.strftime("%d/%m", time.localtime(lst[0]["mtime"]))
mes_dia = time.strftime("%m/%d", time.localtime(lst[0]["mtime"]))
res = [None] * 8
largada = threading.Barrier(8)
ths = [threading.Thread(target=lambda i=i: (largada.wait(), res.__setitem__(i, pede(60, "en" if i % 2 else "pt")))) for i in range(8)]
for t in ths:
    t.start()
for t in ths:
    t.join()
certos = [r[2] == 200 and r[1] and f" {mes_dia if i % 2 else dia_mes} " in r[1][0]["rotulo"] for i, r in enumerate(res)]
ok(dia_mes != mes_dia and all(certos), f"pedidos juntos em português e em inglês: cada um com a data no seu idioma ({certos}; "
   f"pt {res[0][1][0]['rotulo'] if res[0][1] else None!r}, en {res[1][1][0]['rotulo'] if res[1][1] else None!r})")

# 3. a rodada criada com uma varredura em andamento, antes do pedido: está na lista dele
segura, solta = threading.Event(), threading.Event()


def antes(f):
    if f.name == PRIMEIRA and not segura.is_set():
        segura.set()
        solta.wait(10)


gancho["antes"] = antes
primeiro = {}
th1 = threading.Thread(target=lambda: primeiro.update(r=pede()))
th1.start()
segura.wait(10)                                    # a 1ª varredura está no meio
cria(N, "nova")
segundo = {}
th2 = threading.Thread(target=lambda: segundo.update(r=pede()))
th2.start()
time.sleep(0.3)                                    # o 2º pedido chegou com a 1ª varredura em andamento
solta.set()
th1.join(); th2.join()
gancho["antes"] = None
nomes2 = {x["nome"] for x in (segundo["r"][1] or [])}
ok(segundo["r"][2] == 200 and "nova" in nomes2,
   f"o pedido que chega com uma varredura em andamento recebe uma que começou depois dele (a rodada nova: {'nova' in nomes2})")
ok(primeiro["r"][2] == 200, "e o pedido de antes recebe a dele")

# 4. uma varredura que falha não trava as seguintes
def falha(f):
    if f.name == PRIMEIRA:
        gancho["antes"] = None
        raise OSError("disco saiu")


gancho["antes"] = falha
_, _, st_falha = pede(10)
dur, lst, st = pede(10)
ok(st == 200 and lst and len(lst) == N + 1, f"depois de uma varredura que falhou ({st_falha}), a seguinte responde ({st}, {dur:.2f} s)")

# 5. rodadas apagadas no meio de uma varredura (a página inicial apagando, o scope pedindo a lista): só elas saem da lista
apagadas = [f"r{i:04d}" for i in range(1, N, 40)]


def apaga_no_meio(f):
    gancho["antes"] = None
    for n in apagadas:
        shutil.rmtree(next(RODADAS.glob(f"*_{n}")))


gancho["antes"] = apaga_no_meio
_, lst, st = pede()
ficam = {f"r{i:04d}" for i in range(N)} - set(apagadas) | {"nova"}
ok(st == 200 and lst and ficam <= {x["nome"] for x in lst}, f"{len(apagadas)} rodadas apagadas no meio da varredura: a lista vem, com todas as que ficaram ({st}, {len(lst or [])})")
_, lst, st = pede()
ok(st == 200 and lst and {x["nome"] for x in lst} == ficam, f"e a seguinte só tem as que ficaram ({len(lst or [])})")

# e a que some entre o stat e a leitura dela (ainda sem o meta na memória); uma que está lá e não se lê continua na lista
some = cria(N + 5, "some")
(cria(N + 6, "quebrada") / "scope_quebrada.npz").write_bytes(b"nao e um npz")


def apaga_esta(f):
    if f.name == "scope_some.npz":
        shutil.rmtree(some)


gancho["antes"] = apaga_esta
_, lst, st = pede()
gancho["antes"] = None
arqs = [Path(x["arq"]).name for x in lst or []]
ok(st == 200 and not some.exists() and "scope_some.npz" not in arqs and "scope_quebrada.npz" in arqs,
   f"uma rodada apagada logo antes de ser lida não entra na lista (entrou: {'scope_some.npz' in arqs}); a que não se lê, sim")

# 6. a página dos eventos ao vivo fechou: no Windows, a escrita seguinte dá ConnectionAbortedError (aqui, forçado na fila dela)
forcado = ConnectionAbortedError(10053, "a conexão caiu (teste)")


def fechou(*a, **k):
    raise forcado


eventos = urllib.request.urlopen(urllib.request.Request(URL.replace("/rodadas", "/eventos"), headers={"Host": "localhost"}), timeout=10)
eventos.read(6)                                    # o ": ok" do começo: a página já está na lista do servidor
fila = srv.clientes[-1]
fila.get = fechou
fila.put(b": ping\n\n")                            # acorda a espera; a volta seguinte cai no erro
ate = time.monotonic() + 10
while time.monotonic() < ate and (fila in srv.clientes):
    time.sleep(0.05)
time.sleep(0.2)
eventos.close()
# (só o erro forçado conta: outra conexão que fecha na mesma hora também deixa o dela, e esse é esperado)
ok(fila not in srv.clientes and not any(e is forcado for e in Servidor.erros),
   "a página dos eventos que fecha no Windows sai da lista, sem erro no servidor")

servidor.shutdown()
esperados = (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)   # quem desistiu (Aborted: o 10053 do Windows)
outros = [repr(e) for e in Servidor.erros if not isinstance(e, esperados) and str(e) != "disco saiu"]
ok(not outros, f"nenhum erro inesperado nos pedidos ({len(Servidor.erros)} esperados: clientes que desistiram e a falha forçada"
   f"{'; outros: ' + ', '.join(outros) if outros else ''})")
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{'TUDO OK' if not falhas else f'{len(falhas)} FALHA(S)'}")
sys.exit(1 if falhas else 0)
