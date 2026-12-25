"""A nuvem no MaiSim online (simu/nuvem.py), sem o maisim.io: uma nuvem de mentira aqui mesmo, com o mesmo contrato da API
v1 (a lista, criar com nome_existe, enviar com If-Match e conflito, baixar a versão como .msd, lixeira, espaço cheio).

Confere: ao ligar, sobe o que só está aqui e liga o que já é igual; salvar envia em segundo plano; o que mudou na nuvem desce
(só se o disco não mudou); os dois mudaram → fica a daqui e a da nuvem segue no histórico; um arquivo que sumiu desce de
novo; o Apagar vai para a lixeira da nuvem e não volta; apagado na nuvem e sem mudança aqui → vai para a .lixeira local;
com mudança aqui → volta da lixeira com a daqui; espaço cheio e sem rede → a marca, e nada se perde; o circuito aberto não
é trocado (troca depois de fechar)."""
import hashlib
import io
import json
import shutil
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "simu"))
sys.path.insert(0, str(RAIZ / "config"))
import msd  # noqa: E402
import nuvem  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


# ---------------------------------------------------------------- a nuvem de mentira
class Falsa:
    def __init__(self):
        self.circ = {}          # id → {nome, versao, versoes: {n: {sufixo: bytes}}, apagado}
        self.limite = None      # bytes (None: sem limite)
        self.fora = False       # "sem rede": recusa a conexão
        self.pedidos = []

    def sha(self, arqs):
        return nuvem.sha_conjunto(arqs)

    def entrada(self, cid):
        c = self.circ[cid]
        return {"id": cid, "nome": c["nome"], "versao": c["versao"], "sha": self.sha(c["versoes"][c["versao"]]),
                **({"apagado_em": "x"} if c["apagado"] else {})}

    def usado(self):
        vistos = {}
        for c in self.circ.values():
            for arqs in c["versoes"].values():
                for b in arqs.values():
                    vistos[hashlib.sha256(b).hexdigest()] = len(b)
        return sum(vistos.values())

    def de_msd(self, dados):
        man = msd.le(dados)
        with zipfile.ZipFile(io.BytesIO(dados)) as z:
            return man["circuito"], {a["caminho"][len("circuito/" + man["circuito"]):]: z.read(a["caminho"]) for a in man["arquivos"]}

    def outro_aparelho(self, cid, arqs):
        """Outro lugar mandou uma versão nova (o desktop, ou restaurar no maisim.cloud)."""
        c = self.circ[cid]
        c["versao"] += 1
        c["versoes"][c["versao"]] = arqs


F = Falsa()


class API(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _r(self, cod, corpo, bruto=False):
        b = corpo if bruto else json.dumps(corpo).encode()
        self.send_response(cod)
        self.send_header("Content-Type", "application/zip" if bruto else "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _trata(self):
        F.pedidos.append((self.command, self.path))
        if self.headers.get("Authorization") != "Bearer msk_chave_de_teste_0123456789abcdef":
            return self._r(401, {"erro": "chave_invalida"})
        p = self.path[len("/api/v1"):]
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        partes = p.split("?")[0].strip("/").split("/")
        if p == "/circuitos" and self.command == "GET":
            return self._r(200, {"circuitos": [F.entrada(i) for i, c in F.circ.items() if not c["apagado"]]})
        if p == "/circuitos?lixeira=1":
            return self._r(200, {"circuitos": [F.entrada(i) for i, c in F.circ.items() if c["apagado"]]})
        if p == "/circuitos" and self.command == "POST":
            nome, arqs = F.de_msd(corpo)
            for i, c in F.circ.items():
                if not c["apagado"] and c["nome"].lower() == nome.lower():
                    return self._r(409, {"erro": "nome_existe", "id": i, "versao": c["versao"],
                                         "igual": F.sha(c["versoes"][c["versao"]]) == F.sha(arqs)})
            if F.limite is not None and F.usado() + sum(len(b) for b in arqs.values()) > F.limite:
                return self._r(507, {"erro": "espaco_cheio", "texto": "cheio"})
            cid = uuid.uuid4().hex
            F.circ[cid] = {"nome": nome, "versao": 1, "versoes": {1: arqs}, "apagado": False}
            return self._r(201, {"id": cid, "versao": 1, "sha": F.sha(arqs)})
        cid = partes[1] if len(partes) > 1 else ""
        if cid not in F.circ:
            return self._r(404, {"erro": "nao_achado"})
        c = F.circ[cid]
        if len(partes) == 2 and self.command == "GET":
            return self._r(200, F.entrada(cid))
        if len(partes) == 2 and self.command == "PUT":
            if c["apagado"]:
                return self._r(409, {"erro": "na_lixeira"})
            _, arqs = F.de_msd(corpo)
            if F.sha(arqs) == F.sha(c["versoes"][c["versao"]]):
                return self._r(200, {"id": cid, "versao": c["versao"], "sha": F.sha(arqs), "sem_mudanca": True})
            base = int(self.headers.get("If-Match", "-1"))
            if base != c["versao"]:
                return self._r(409, {"erro": "conflito", "atual": c["versao"]})
            c["versao"] += 1
            c["versoes"][c["versao"]] = arqs
            return self._r(200, {"id": cid, "versao": c["versao"], "sha": F.sha(arqs)})
        if len(partes) == 2 and self.command == "DELETE":
            c["apagado"] = True
            return self._r(200, F.entrada(cid))
        if len(partes) == 3 and partes[2] == "restaurar":
            c["apagado"] = False
            return self._r(200, {"id": cid})
        if len(partes) == 4 and partes[2] == "versoes":
            n = int(partes[3][:-4])
            arqs = c["versoes"][n]
            dados, _ = msd.monta(c["nome"], arqs[".ipes"], {s: b for s, b in arqs.items() if s != ".ipes"}, autor="nuvem")
            return self._r(200, dados, bruto=True)
        return self._r(404, {"erro": "nao_achado"})

    def _talvez(self):
        if F.fora:
            self.connection.close()
            return
        self._trata()

    do_GET = do_POST = do_PUT = do_DELETE = _talvez


srv = ThreadingHTTPServer(("127.0.0.1", 0), API)
threading.Thread(target=srv.serve_forever, daemon=True).start()
API_URL = f"http://127.0.0.1:{srv.server_address[1]}/api/v1"
CHAVE = "msk_chave_de_teste_0123456789abcdef"

# ---------------------------------------------------------------- o MaiSim
tmp = Path(tempfile.mkdtemp(prefix="nuvem_offline_"))
salvos, rodadas, dados = tmp / "circuitos", tmp / "rodadas", tmp
salvos.mkdir()
aberto = [None]
lixeira_local = []


def apaga_local(nome):
    (salvos / ".lixeira").mkdir(exist_ok=True)
    for f in salvos.glob(f"{nome}.*"):
        f.rename(salvos / ".lixeira" / f.name)
    lixeira_local.append(nome)


def escreve(nome, ipes, controle=None):
    (salvos / f"{nome}.ipes").write_bytes(ipes)
    if controle is not None:
        (salvos / f"{nome}.controle.json").write_bytes(controle)


def espera_fila(n, prazo=10):
    """Até a fila do trabalhador da nuvem esvaziar e a vez dele terminar. Ele tira o nome da fila (baixar.pop) antes de baixar, e
    a espera fixa de 0,2 s não bastava num computador lento: o download ainda estava no meio quando o teste conferia (no #473,
    "fechou: a versão que esperava desce sozinha"). A trava, ele a segura até o fim da vez."""
    fim = time.time() + prazo
    while time.time() < fim and (n.fila or n.enviando or n.baixar or n.apagar or n.acorda.is_set()):
        time.sleep(0.1)
    if n.trava.acquire(timeout=max(0.1, fim - time.time())):
        n.trava.release()
    time.sleep(0.2)


def id_de(nome):
    return next(i for i, c in F.circ.items() if c["nome"] == nome)


N = nuvem.Nuvem(salvos, rodadas, dados, aberto=lambda: aberto[0], apaga_local=apaga_local)
ok(N.marca("buck") is None, "desligada: sem marca nenhuma")

escreve("buck", b"<ipes> buck 1", b'{"py": "a"}')
escreve("boost", b"<ipes> boost 1")
r = N.liga(API_URL, CHAVE)
ok(sorted(r["enviados"]) == ["boost", "buck"] and not r["falhas"], f"ao ligar, sobe o que só está aqui ({r['enviados']})")
ok(N.marca("buck") == "ok" and N.marca("boost") == "ok", "e a marca fica ✓")
est = json.loads((dados / ".nuvem" / "estado.json").read_text())
ok(est["buck"]["base"] == 1 and est["buck"]["id"] == id_de("buck"), "o estado guarda o id e a versão-base")

# salvar
escreve("buck", b"<ipes> buck 2", b'{"py": "a"}')
ok(N.marca("buck") == "pendente", "mudou no disco: marca pendente")
N.agenda("buck")
ok(N.marca("buck") == "enviando", "ao salvar: enviando")
espera_fila(N)
c = F.circ[id_de("buck")]
ok(c["versao"] == 2 and c["versoes"][2][".ipes"] == b"<ipes> buck 2" and N.marca("buck") == "ok",
   "o envio em segundo plano criou a versão 2 (só uma, mesmo com o scope salvo junto)")
N.agenda("buck")
espera_fila(N)
ok(F.circ[id_de("buck")]["versao"] == 2, "salvar sem mudar nada não cria versão")

# mudou na nuvem, não aqui → desce
F.outro_aparelho(id_de("buck"), {".ipes": b"<ipes> buck 3 do desktop", ".controle.json": b'{"py": "b"}'})
r = N.sincroniza()
ok(r["baixados"] == ["buck"] and (salvos / "buck.ipes").read_bytes() == b"<ipes> buck 3 do desktop"
   and (salvos / "buck.controle.json").read_bytes() == b'{"py": "b"}', "o que mudou só na nuvem desce")
ok(N.marca("buck") == "ok", "e fica ✓")

# os dois mudaram → fica a daqui, a de lá no histórico
F.outro_aparelho(id_de("buck"), {".ipes": b"<ipes> buck 4 do desktop"})
escreve("buck", b"<ipes> buck 4 daqui", b'{"py": "b"}')
r = N.sincroniza()
c = F.circ[id_de("buck")]
ok(r["conflitos"] == ["buck"] and c["versao"] == 5 and c["versoes"][5][".ipes"] == b"<ipes> buck 4 daqui"
   and c["versoes"][4][".ipes"] == b"<ipes> buck 4 do desktop", "os dois mudaram: a daqui vira a versão 5; a de lá segue na 4")
ok((salvos / "buck.ipes").read_bytes() == b"<ipes> buck 4 daqui", "e a daqui não foi trocada")

# sumiu do disco → desce
(salvos / "boost.ipes").unlink()
r = N.sincroniza()
ok("boost" in r["baixados"] and (salvos / "boost.ipes").read_bytes() == b"<ipes> boost 1", "um arquivo que sumiu do disco desce de novo")

# Apagar
apaga_local("boost")
lixeira_local.clear()
N.apaga("boost")
espera_fila(N)
ok(F.circ[id_de("boost")]["apagado"] and "boost" not in json.loads((dados / ".nuvem" / "estado.json").read_text()),
   "o Apagar do MaiSim manda para a lixeira da nuvem")
r = N.sincroniza()
ok(not (salvos / "boost.ipes").exists() and "boost" not in r["baixados"], "e não volta na próxima sincronização")

# apagado na nuvem (no site): sem mudança aqui → .lixeira local; com mudança → volta com a daqui
escreve("flyback", b"<ipes> flyback 1")
escreve("forward", b"<ipes> forward 1")
N.sincroniza()
F.circ[id_de("flyback")]["apagado"] = True
F.circ[id_de("forward")]["apagado"] = True
escreve("forward", b"<ipes> forward 2 daqui")
r = N.sincroniza()
ok("flyback" in r["apagados"] and lixeira_local == ["flyback"] and (salvos / ".lixeira" / "flyback.ipes").exists(),
   "apagado na nuvem e sem mudança aqui: vai para a .lixeira local (dá para recuperar)")
c = F.circ[id_de("forward")]
ok(not c["apagado"] and c["versoes"][c["versao"]][".ipes"] == b"<ipes> forward 2 daqui",
   "apagado na nuvem mas mudou aqui: volta da lixeira com a daqui")

# o mesmo conteúdo já lá (o estado se perdeu)
(dados / ".nuvem" / "estado.json").unlink()
antes = {i: c["versao"] for i, c in F.circ.items()}
r = N.sincroniza()
ok(not r["enviados"] and {i: c["versao"] for i, c in F.circ.items()} == antes and N.marca("buck") == "ok",
   "o estado.json perdido: religa pelo conteúdo, sem versões novas")

# espaço cheio
F.limite = F.usado() + 10
escreve("grande", b"x" * 500)
r = N.sincroniza()
ok(any(f["nome"] == "grande" and f["erro"] == "espaco_cheio" for f in r["falhas"]) and N.marca("grande") == "espaco"
   and (salvos / "grande.ipes").exists(), "espaço cheio: a marca, e o circuito fica no disco")
F.limite = None
r = N.sincroniza()
ok("grande" in r["enviados"] and N.marca("grande") == "ok", "com espaço de novo, sobe")

# sem rede
F.fora = True
escreve("buck", b"<ipes> buck 6 sem rede", b'{"py": "b"}')
N.agenda("buck")
espera_fila(N)
ok(N.marca("buck") == "erro" and (salvos / "buck.ipes").read_bytes() == b"<ipes> buck 6 sem rede", "sem rede: marca erro, nada se perde")
F.fora = False
r = N.sincroniza()
ok("buck" in r["enviados"] and N.marca("buck") == "ok", "a rede voltou: a próxima sincronização envia")

# o circuito aberto não é trocado
F.outro_aparelho(id_de("buck"), {".ipes": b"<ipes> buck 8 do desktop", ".controle.json": b'{"py": "b"}'})
aberto[0] = "buck"
N.sincroniza()
ok((salvos / "buck.ipes").read_bytes() == b"<ipes> buck 6 sem rede" and N.marca("buck") == "aberto",
   "chegou versão nova do circuito aberto: não troca, marca ↓")
aberto[0] = None
N.solta()                                             # o servidor chama ao fechar (marca_aberto); nenhuma sincronização inteira
espera_fila(N)
ok((salvos / "buck.ipes").read_bytes() == b"<ipes> buck 8 do desktop" and N.marca("buck") == "ok",
   "fechou: a versão que esperava desce sozinha, sem esperar a próxima sincronização")

# salvo enquanto baixava: o download não passa por cima do que acabou de ser salvo
F.outro_aparelho(id_de("buck"), {".ipes": b"<ipes> buck 9 do desktop"})
real = N._pede
def pede_e_salva(metodo, caminho, *a, **k):
    r = real(metodo, caminho, *a, **k)
    if caminho.endswith(".msd"):                     # no meio do download, a pessoa salva o buck
        escreve("buck", b"<ipes> buck salvo no meio", b'{"py": "b"}')
    return r
N._pede = pede_e_salva
N.sincroniza()
N._pede = real
ok((salvos / "buck.ipes").read_bytes() == b"<ipes> buck salvo no meio", "salvo enquanto baixava: o download não troca o que acabou de ser salvo")
r = N.sincroniza()
c = F.circ[id_de("buck")]
ok(c["versoes"][c["versao"]][".ipes"] == b"<ipes> buck salvo no meio" and c["versoes"][c["versao"] - 1][".ipes"] == b"<ipes> buck 9 do desktop",
   "e a próxima envia o salvo (a da nuvem segue no histórico)")

# apagado no meio de uma sincronização: não desce de volta
escreve("sepic", b"<ipes> sepic 1")
N.sincroniza()
real = N._pede
def pede_e_apaga(metodo, caminho, *a, **k):
    r = real(metodo, caminho, *a, **k)
    if metodo == "GET" and caminho == "/circuitos" and (salvos / "sepic.ipes").exists():
        with N.disco:                                 # como o apaga_arquivo do servidor: avisa a nuvem e tira do disco
            N.apaga("sepic")
            apaga_local("sepic")
    return r
N._pede = pede_e_apaga
N.sincroniza()
N._pede = real
espera_fila(N)
ok(not (salvos / "sepic.ipes").exists() and F.circ[id_de("sepic")]["apagado"],
   "apagado no meio de uma sincronização: não desce de volta, e vai para a lixeira da nuvem")
r = N.sincroniza()
ok(not (salvos / "sepic.ipes").exists() and F.circ[id_de("sepic")]["apagado"], "e não volta depois")

ok(all(p[1].startswith("/api/v1/") for p in F.pedidos), "todos os pedidos foram à API v1")
srv.shutdown()
shutil.rmtree(tmp, ignore_errors=True)
print(f"\n{'tudo certo' if not falhas else f'{falhas} falha(s)'}")
sys.exit(1 if falhas else 0)
