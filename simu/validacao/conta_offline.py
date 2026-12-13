"""A conta MaiSim no desktop (simu/conta.py), sem o maisim.io: um maisim.io de mentira aqui mesmo, com o mesmo contrato do
código do aparelho (POST /api/v1/aparelho/codigo e /chave, GET /api/v1/eu, POST /api/v1/aparelho/sair).

Confere: Entrar pede o código e mostra o link do próprio maisim.io (um link de outro site vira o de maisim.io/dispositivo);
enquanto ninguém aprova, fica esperando; aprovado, a chave vai para MAISIM_DADOS/.nuvem/conta.json (0600, fora da página) e
o estado mostra o e-mail, o plano e o espaço; Sair desliga a chave no maisim.io e apaga o arquivo; desconectado em Minha
conta → o MaiSim percebe e pede para entrar de novo; recusado e vencido → o aviso; sem rede → o aviso, nada quebra;
Cancelar para de perguntar; no MaiSim online, nada disto existe. E a troca de conta: a chave e o e-mail lidos juntos; logo
depois de entrar, se o maisim.io não disse de quem é a chave, pergunta de novo; a resposta atrasada de uma conta que já saiu
não volta ao arquivo nem derruba a conta de agora."""
import json
import os
import stat
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "simu"))
sys.path.insert(0, str(RAIZ / "config"))
import conta  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


class Falso:
    """O lado do maisim.io: os pedidos de aparelho e as chaves."""
    def __init__(self):
        self.pedidos, self.chaves, self.n, self.link, self.erro_codigo = {}, {}, 0, None, None
        self.segura, self.chegou = None, threading.Event()   # segura: a resposta do /eu espera (a internet lenta)
        self.segura_sair, self.chegou_sair = None, threading.Event()   # e a do /aparelho/sair

    def aprova(self, codigo, aprova=True):
        for p in self.pedidos.values():
            if p["codigo"] == codigo:
                p["decisao"] = aprova

    def responde(self, metodo, caminho, corpo, chave):
        if caminho == "/api/v1/aparelho/codigo" and metodo == "POST":
            if self.erro_codigo:
                return 429, {"erro": self.erro_codigo}
            self.n += 1
            seg, cod = f"msd_segredo{self.n:04d}", ["BCDF-GHJK", "LMNP-QRST", "VWXZ-BCDF", "GHJK-LMNP", "QRST-VWXZ"][self.n % 5]
            self.pedidos[seg] = {"codigo": cod, "nome": corpo.get("nome"), "decisao": None, "saiu": False}
            return 200, {"codigo_aparelho": seg, "codigo": cod, "endereco": BASE + "/dispositivo",
                         "endereco_completo": self.link or f"{BASE}/dispositivo?codigo={cod}", "intervalo": 2, "expira_em": 900}
        if caminho == "/api/v1/aparelho/chave" and metodo == "POST":
            p = self.pedidos.get(corpo.get("codigo_aparelho"))
            if not p:
                return 400, {"erro": "codigo_invalido"}
            if p["saiu"]:
                return 410, {"erro": "expirado"}
            if p["decisao"] is None:
                return 202, {"estado": "aguardando"}
            if p["decisao"] is False:
                return 403, {"erro": "recusado"}
            p["saiu"] = True
            k = f"msk_chave{self.n:04d}abcdefghijklmnopqrstuvwxyz"
            self.chaves[k] = p["nome"]
            return 200, {"estado": "pronto", "chave": k, "aparelho": p["nome"]}
        if chave not in self.chaves:
            return 401, {"erro": "chave_invalida"}
        if caminho == "/api/v1/eu" and metodo == "GET":
            eu = {"email": "ana@exemplo.com", "plano": "free", "aparelho": self.chaves[chave], "tipo": "desktop",
                  "usado": 143000, "limite": 2 ** 30, "so_leitura": False,
                  "plano_nuvem": "free", "circuitos": 7, "limite_circuitos": 10, "assinar": "https://maisim.io/planos#cloud"}
            if self.segura:                          # o pedido chegou com a chave valendo; a resposta demora
                self.chegou.set()
                self.segura.wait(10)
            return 200, eu
        if caminho == "/api/v1/aparelho/sair" and metodo == "POST":
            if self.segura_sair:
                self.chegou_sair.set()
                self.segura_sair.wait(10)
            self.chaves.pop(chave, None)
            return 200, {"ok": True}
        return 404, {"erro": "nao_achado"}


F = Falso()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _faz(self, metodo):
        n = int(self.headers.get("Content-Length") or 0)
        corpo = json.loads(self.rfile.read(n) or b"{}") if n else {}
        auth = self.headers.get("Authorization", "")
        st, d = F.responde(metodo, self.path, corpo, auth[7:] if auth.startswith("Bearer ") else "")
        b = json.dumps(d).encode()
        self.send_response(st)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._faz("GET")

    def do_POST(self):
        self._faz("POST")


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
DADOS = Path(tempfile.mkdtemp())
ARQ = DADOS / ".nuvem" / "conta.json"


def espera(f, s=8):
    fim = time.time() + s
    while time.time() < fim:
        if f():
            return True
        time.sleep(0.2)
    return False


C = conta.Conta(DADOS, endereco=BASE, nome="lab-03 (Windows)")
e = C.estado()
ok(e["disponivel"] and not e["conectada"] and "andamento" not in e and not e["erro"], "antes: não conectado, sem pedido")
ok(conta.nome_do_aparelho().endswith(")") and len(conta.nome_do_aparelho()) <= 52, f"o nome do aparelho: o computador e o sistema ({conta.nome_do_aparelho()})")

# entrar e aprovar
e = C.entra()
a = e.get("andamento") or {}
ok(a.get("codigo") == "LMNP-QRST" and a.get("url") == f"{BASE}/dispositivo?codigo=LMNP-QRST" and a.get("endereco") == BASE + "/dispositivo"
   and 800 < a.get("expira_em", 0) <= 900 and "segredo" not in json.dumps(e) and "msd_" not in json.dumps(e),
   "Entrar: o código e o link (o segredo do aparelho não sai para a página)")
ok(F.pedidos["msd_segredo0001"]["nome"] == "lab-03 (Windows)", "o maisim.io recebe o nome do aparelho")
time.sleep(2.6)
ok("andamento" in C.estado() and not ARQ.exists(), "enquanto ninguém aprova: esperando, sem chave")
F.aprova("LMNP-QRST")
ok(espera(lambda: C.estado()["conectada"]), "aprovado no maisim.io: conectado sozinho")
e = C.estado()
ok(e["email"] == "ana@exemplo.com" and e["plano"] == "free" and e["usado"] == 143000 and e["limite"] == 2 ** 30
   and e["aparelho"] == "lab-03 (Windows)" and "andamento" not in e and "msk_" not in json.dumps(e),
   "o estado: o e-mail, o plano e o espaço (a chave não sai para a página)")
ok(e.get("plano_nuvem") == "free" and e.get("circuitos") == 7 and e.get("limite_circuitos") == 10 and e.get("assinar") == "https://maisim.io/planos#cloud",
   "o estado leva o plano da nuvem do /eu: grátis, 7 de 10 circuitos e onde assinar")
modo = stat.S_IMODE(ARQ.stat().st_mode)
ok(C.chave().startswith("msk_") and (os.name == "nt" or modo == 0o600), f"a chave fica em .nuvem/conta.json, só para o dono ({oct(modo)})")
ok(conta.Conta(DADOS, endereco=BASE).estado()["conectada"], "reabrir o MaiSim: continua conectado (o arquivo)")

# a troca de conta: o que este PC guarda da nuvem é de cada conta, e a chave e o e-mail saem de uma leitura só
chave1 = C.chave()
ok(C.credencial() == (chave1, "ana@exemplo.com") and C.guardada() == (chave1, "ana@exemplo.com"), "a chave e o e-mail da conta, lidos juntos")
d = json.loads(ARQ.read_text())
ARQ.write_text(json.dumps({k: v for k, v in d.items() if k != "email"}))   # logo depois de entrar: o maisim.io não respondeu quem é
ok(C.guardada() == (chave1, None), "sem a resposta do maisim.io, o arquivo ainda não diz de quem é a chave")
ok(C.credencial() == (chave1, "ana@exemplo.com") and json.loads(ARQ.read_text()).get("email") == "ana@exemplo.com",
   "antes de usar a nuvem, o MaiSim pergunta de novo de quem é a chave (e guarda)")
ARQ.write_text(json.dumps({k: v for k, v in d.items() if k != "email"}))
S0 = conta.Conta(DADOS, endereco="http://127.0.0.1:9", nome="x")
ok(S0.credencial() == (chave1, None), "sem rede: a chave fica sem dono conhecido (quem chama não usa a nuvem)")
ARQ.write_text(json.dumps(d))

# sair enquanto o maisim.io ainda responde uma conferência da conta: a resposta atrasada não traz a conta de volta
F.segura, C.visto = threading.Event(), 0
F.chegou.clear()
t = threading.Thread(target=lambda: C.estado(atualiza=True))
t.start()
ok(F.chegou.wait(5), "(a conferência da conta está no maisim.io, sem resposta ainda)")
e = C.sai()
F.segura.set()
t.join(10)
F.segura = None
ok(not e["conectada"] and not ARQ.exists() and not C.estado()["conectada"] and not C.estado()["erro"] and not F.chaves,
   "Sair no meio de uma conferência: a resposta atrasada não devolve a conta ao arquivo")

# a resposta "chave desligada" de um pedido da conta de antes não derruba a conta que entrou depois
C.entra()
F.aprova("VWXZ-BCDF")
espera(lambda: C.estado()["conectada"])
chave2 = C.chave()
C.perdeu(chave1)
ok(chave2 != chave1 and C.chave() == chave2 and C.estado()["conectada"] and not C.estado()["erro"],
   "a chave da conta de antes foi recusada (um pedido que começou antes do Sair): a conta de agora continua")
F.chaves.pop(chave2)                              # (desconectado em Minha conta)
C.perdeu(chave2)
ok(not ARQ.exists() and C.estado()["erro"] == "desconectado", "a chave da conta de agora foi recusada: desconectado, como sempre")
C.erro = ""

# sair
C.entra()
F.aprova("GHJK-LMNP")
espera(lambda: C.estado()["conectada"])
e = C.sai()
ok(not e["conectada"] and not ARQ.exists() and not F.chaves, "Sair: a chave é desligada no maisim.io e o arquivo some")

# desconectado em Minha conta
C.entra()
F.aprova("QRST-VWXZ")
espera(lambda: C.estado()["conectada"])
F.chaves.clear()                                  # Desconectar em Minha conta
C.visto = 0
e = C.estado(atualiza=True)
ok(not e["conectada"] and e["erro"] == "desconectado" and not ARQ.exists(), "desconectado em Minha conta: o MaiSim percebe e pede para entrar de novo")

# recusado, vencido, cancelar
C.entra()
F.aprova("BCDF-GHJK", False)
ok(espera(lambda: C.estado()["erro"] == "recusado") and "andamento" not in C.estado(), "recusado no maisim.io: o aviso, sem pedido")
C.entra()
C.pedido["expira"] = time.time() - 1
ok(espera(lambda: C.estado()["erro"] == "expirado"), "o código vence (15 min): o aviso para pedir outro")
C.entra()
g = C.geracao
e = C.cancela()
ok("andamento" not in e and C.geracao > g and not e["erro"], "Cancelar: para de perguntar")

# um link de outro site não passa; sem rede; online
F.link = "https://evil.example/dispositivo"
e = C.entra()
ok(e["andamento"]["url"].startswith(BASE + "/dispositivo?codigo="), "um link de outro site vira o de maisim.io/dispositivo")
C.cancela()
F.erro_codigo = "muitos_pedidos"
e = C.entra()
ok(e["erro"] == "muitos_pedidos" and "andamento" not in e and not e["conectada"], "o maisim.io responde um erro (muitos pedidos): o aviso na janela, nada quebra")
F.erro_codigo = None
S = conta.Conta(DADOS, endereco="http://127.0.0.1:9", nome="x")
e = S.entra()
ok(e["erro"] == "sem_rede" and not e["conectada"] and "andamento" not in e, "sem rede: o aviso, nada quebra")
O = conta.Conta(DADOS, endereco=BASE, online=True)
ok(O.estado() == {"disponivel": False}, "no MaiSim online: nada disto (a conta é a do maisim.io)")
try:
    O.entra()
    ok(False, "online: Entrar recusado")
except conta.ErroConta as x:
    ok(x.codigo == "so_desktop", "online: Entrar recusado")


def conecta():
    C.entra()
    F.aprova(C.pedido["codigo"])
    espera(lambda: C.guardada()[1] and not C.pedido)
    return C.chave()


# Sair com o maisim.io lento e, no meio, outra aba (que ainda mostrava "Entrar") entra com outra conta: o Sair só apaga o
# arquivo da conta que saiu
chave_a = conecta()
F.segura_sair = threading.Event()
F.chegou_sair.clear()
t = threading.Thread(target=C.sai)
t.start()
ok(F.chegou_sair.wait(5), "(o Sair está no maisim.io, sem resposta ainda)")
chave_b = conecta()
ok(chave_b not in (None, chave_a), "(enquanto isso, outra aba entra com outra conta)")
F.segura_sair.set()
t.join(10)
F.segura_sair = None
ok(C.chave() == chave_b and C.estado()["conectada"] and chave_b in F.chaves and chave_a not in F.chaves,
   "o Sair que terminou depois não apaga a conta que entrou (a dela segue ligada aqui e no maisim.io)")

# no Windows, apagar o conta.json enquanto outra thread o lê falha por um instante ("Access is denied"): tenta de novo, e
# preso de vez não vira um 500 (o Sair e a chave recusada respondem do mesmo jeito)
unlink_de_antes, presa = Path.unlink, [0, False]


def unlink_preso(self, *a, **k):
    if self == ARQ and (presa[1] or presa[0] < 2):
        presa[0] += 1
        raise PermissionError(13, "Access is denied")
    return unlink_de_antes(self, *a, **k)


win_antes = (conta.arquivos.WIN, conta.arquivos.ESPERA)
conta.arquivos.WIN, conta.arquivos.ESPERA = True, 0.01
Path.unlink = unlink_preso
try:
    try:
        e = C.sai()
        ok(not ARQ.exists() and not e["conectada"] and presa[0] == 2, f"Sair com o arquivo preso por um instante: tenta de novo e apaga ({presa[0]} recusas)")
    except OSError as x:
        ok(False, f"Sair com o arquivo preso por um instante: {x!r}")
    conecta()
    presa[1] = True
    for nome_op, op in (("Sair", C.sai), ("a chave recusada", lambda: C.perdeu(C.chave()))):
        try:
            op()
            ok(True, f"{nome_op} com o arquivo preso de vez: responde sem quebrar")
        except OSError as x:
            ok(False, f"{nome_op} com o arquivo preso de vez: {x!r}")
finally:
    Path.unlink = unlink_de_antes
    conta.arquivos.WIN, conta.arquivos.ESPERA = win_antes
C._apaga()
C.erro = ""

srv.shutdown()
print(f"\n{'FALHA' if falhas else 'OK'}: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
