"""Duas contas MaiSim no mesmo PC, no servidor de verdade (instância de teste, 7201). A conta conectada é posta no disco
como o Entrar a deixaria (.nuvem/conta.json), e um maisim.io de mentira responde aqui mesmo, na 7207 (o MAISIM_CONTA_URL
do perfil de teste): nada vai à rede.

Confere:
- as ações do painel Nuvem (enviar, baixar, apagar, tudo) valem pelo nome do circuito, e cada pedido diz para qual conta a
  página leu a lista. Se a conta conectada é outra (ou o pedido não diz), 409 conta_mudou e nada chega à nuvem; com a conta
  certa, o pedido vai. A situação diz de quem é a lista;
- o aviso de "o que enviar" e a pergunta "apagar da nuvem também?" são da conta de agora;
- um compartilhado que a Bia abriu neste PC: com a Bia conectada, é um compartilhado no Abrir e no editor (Pode editar:
  salva no lugar); com a Ana conectada, ou sem conta, ele não aparece no Abrir, o editor não o trata como compartilhado
  (salvar no lugar é recusado), a lista de Compartilhados comigo não o mostra e Tirar daqui e Enviar são recusados; de
  volta à Bia, está tudo lá."""
import io
import json
import os
import shutil
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from _servidor import SIMU_URL, PASTA_DADOS, PERFIL  # noqa: E402

B = SIMU_URL + "/maisim/simu/"
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "simu"))
sys.path.insert(0, str(RAIZ / "config"))
import msd  # noqa: E402
import nuvem  # noqa: E402
DADOS = PASTA_DADOS
NUVEM = DADOS / ".nuvem"
CONTA = NUVEM / "conta.json"
ESTADO_COMP = NUVEM / "compartilhados.json"
SALVOS = DADOS / "circuitos"
CID = "teste_troca_0123456789"
PASTA = DADOS / "compartilhados" / CID
CHAVES = {"ana": "msk_conta_da_ana_0123456789abcdef", "bia": "msk_conta_da_bia_0123456789abcdef"}
EMAIL = {"ana": "ana@exemplo.com", "bia": "bia@exemplo.com"}
X = {"X-MaiSim": "1"}
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def api(rota, corpo=None, cab=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Content-Type": "application/json", **(cab or {})})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e:
        try:
            return {"ERRO": e.code, **json.loads(e.read())}
        except ValueError:
            return {"ERRO": e.code}


# ---------------------------------------------------------------- o maisim.io de mentira (a 7207 do perfil de teste)
pedidos = []                                         # (quem, método, caminho): o que chegou à nuvem, e com a chave de quem
eu_fora = [False]                                    # o /eu não responde (sem rede logo depois de entrar)
QUEM = {v: k for k, v in CHAVES.items()}


class Falso(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _r(self, cod, corpo):
        b = json.dumps(corpo).encode()
        self.send_response(cod)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _trata(self):
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        quem = QUEM.get((self.headers.get("Authorization") or "")[len("Bearer "):])
        p = self.path[len("/api/v1"):]
        pedidos.append((quem, self.command, p))
        if not quem:
            return self._r(401, {"erro": "chave_invalida"})
        if p == "/eu" and eu_fora[0]:
            return self._r(503, {"erro": "fora"})
        if p == "/eu":
            return self._r(200, {"email": EMAIL[quem], "plano": "free", "aparelho": "teste", "usado": 0, "limite": 2 ** 30, "so_leitura": False})
        if p.startswith("/circuitos") and self.command == "GET" and p.split("?")[0] == "/circuitos":
            return self._r(200, {"circuitos": [], "usado": 0, "limite": 2 ** 30})
        if p == "/compartilhados":
            return self._r(200, {"circuitos": []})
        if p == "/circuitos" and self.command == "POST":        # cria: responde a soma do conjunto, como a nuvem de verdade
            man = msd.le(corpo)
            with zipfile.ZipFile(io.BytesIO(corpo)) as z:
                arqs = {a["caminho"][len("circuito/" + man["circuito"]):]: z.read(a["caminho"]) for a in man["arquivos"]}
            return self._r(201, {"id": f"circ_de_{quem}_0123456789", "versao": 1, "sha": nuvem.sha_conjunto(arqs)})
        return self._r(404, {"erro": "nao_achado"})

    do_GET = do_POST = do_PUT = do_DELETE = _trata


CONTA_PORTA = urllib.parse.urlsplit(PERFIL["MAISIM_CONTA_URL"]).port   # a do MAISIM_CONTA_URL do perfil de teste
try:
    srv = ThreadingHTTPServer(("127.0.0.1", CONTA_PORTA), Falso)
except OSError as e:
    print(f"FALHA a porta {CONTA_PORTA} (o maisim.io de mentira do perfil de teste) está ocupada: {e}")
    sys.exit(1)
threading.Thread(target=srv.serve_forever, daemon=True).start()


def entra(quem, email=True):
    """A conta conectada neste PC passa a ser esta (None: ninguém), como o Entrar e o Sair deixam o arquivo (email=False:
    a chave acabou de chegar e o maisim.io ainda não disse de quem é)."""
    NUVEM.mkdir(parents=True, exist_ok=True)
    if quem is None:
        CONTA.unlink(missing_ok=True)
        return
    tmp = CONTA.with_name("conta.json.teste")
    tmp.write_text(json.dumps({"chave": CHAVES[quem], **({"email": EMAIL[quem]} if email else {}), "aparelho": "teste", "plano": "free", "usado": 0, "limite": 2 ** 30}))
    os.chmod(tmp, 0o600)
    os.replace(tmp, CONTA)


def a_nuvem(desde):
    """O que chegou à nuvem desde então, fora as leituras (quem é, as listas)."""
    return [x for x in pedidos[desde:] if x[1] != "GET"]


def no_abrir():
    return next((m for m in api("modelos") if m.get("id_grupo") == "compartilhados" and m.get("nome") == "buck.ipes"), None)


guardados = {f: f.read_bytes() for f in (CONTA, ESTADO_COMP) if f.exists()}
estados_antes = set(NUVEM.glob("estado-*.json")) if NUVEM.exists() else set()
circ = SALVOS / "troca_teste.ipes"
arq_circ = None
try:
    # ---- o painel Nuvem: a ana conectada, um circuito deste PC para enviar
    shutil.copyfile(RAIZ / "exemplos" / "exemplo_buck.ipes", circ)
    entra("ana")
    r = api("conta/nuvem")
    ok(r.get("conta") == EMAIL["ana"] and any(c["nome"] == "troca_teste" and c["estado"] == "so_aqui" for c in r.get("circuitos", [])),
       f"a situação diz de quem é a lista: {r.get('conta')} (e o circuito deste PC, só aqui)")
    pend_ana = api("conta/estado").get("pendentes")

    n = len(pedidos)
    r = api("conta/nuvem/enviar", {"nome": "troca_teste"}, X)
    ok(r.get("ERRO") == 409 and r.get("erro") == "conta_mudou" and not a_nuvem(n), f"Enviar sem dizer para qual conta a lista foi lida: recusado, nada vai à nuvem ({r})")
    for acao, corpo in (("enviar", {"nome": "troca_teste"}), ("baixar", {"nome": "troca_teste"}), ("apagar", {"nome": "troca_teste"}), ("tudo", {})):
        n = len(pedidos)
        r = api(f"conta/nuvem/{acao}", {**corpo, "conta": EMAIL["bia"]}, X)
        ok(r.get("ERRO") == 409 and r.get("erro") == "conta_mudou" and not a_nuvem(n) and circ.exists(),
           f"{acao} com a lista da bia e a ana conectada: conta_mudou, nada vai à nuvem nem muda aqui ({r.get('erro')})")
    n = len(pedidos)
    r = api("conta/nuvem/enviar", {"nome": "troca_teste", "conta": "ANA@exemplo.com"}, X)
    ok(r.get("enviados") == ["troca_teste"] and a_nuvem(n) == [("ana", "POST", "/circuitos")], f"com a conta certa: enviado, com a chave da ana ({r}, {a_nuvem(n)})")
    arq_circ = next((m["arq"] for m in api("modelos") if m.get("nome") == "troca_teste.ipes"), "")
    tem = api(f"conta/nuvem/tem?arq={urllib.request.quote(arq_circ)}")
    ok(tem.get("tem") is True and tem.get("id") == "circ_de_ana_0123456789" and api("conta/estado").get("pendentes") == pend_ana - 1,
       f"a ana: o circuito está sincronizado (o Apagar perguntaria \"da nuvem também?\"), um a menos para enviar ({tem})")

    # ---- logo depois de entrar, sem rede: o maisim.io não disse de quem é a chave, e nada vai à nuvem (o que este PC guarda
    # dela é de cada conta)
    entra("ana", email=False)
    eu_fora[0] = True
    n = len(pedidos)
    r1, r2 = api("conta/nuvem"), api("conta/nuvem/enviar", {"nome": "troca_teste", "conta": EMAIL["ana"]}, X)
    r3 = api("nuvem/compartilhados")
    ok(r1.get("ERRO") == 502 and r1.get("erro") == "rede" and r2.get("ERRO") == 502 and r2.get("erro") == "rede"
       and r3.get("circuitos") == [] and r3.get("fora") == "rede" and [x for x in pedidos[n:] if x[2] != "/eu"] == [],
       f"sem saber de quem é a chave: o painel Nuvem e o Enviar dão \"sem rede\", Compartilhados comigo vem vazio, e só o /eu é perguntado ({r1.get('erro')}, {r2.get('erro')}, {r3.get('fora')})")
    eu_fora[0] = False

    # ---- a ana sai e a bia entra (o arquivo da conta troca): o que este PC guarda da nuvem é de cada conta
    entra("bia")
    e = api("conta/estado")
    tem = api(f"conta/nuvem/tem?arq={urllib.request.quote(arq_circ)}")
    ok(e.get("email") == EMAIL["bia"] and e.get("pendentes") == pend_ana and tem.get("tem") is False,
       f"a bia: o mesmo circuito ainda é para enviar (ela nunca o enviou) e o Apagar não pergunta pela nuvem ({e.get('pendentes')}, {tem})")
    n = len(pedidos)
    r = api("conta/nuvem/apagar", {"nome": "troca_teste", "conta": EMAIL["ana"]}, X)
    ok(r.get("erro") == "conta_mudou" and not a_nuvem(n), "Apagar da nuvem pedido com a lista da ana, com a bia conectada: recusado")
    r = api("conta/nuvem")
    ok(r.get("conta") == EMAIL["bia"] and any(c["nome"] == "troca_teste" and c["estado"] == "so_aqui" for c in r.get("circuitos", [])),
       "a situação da bia: o circuito deste PC, só aqui")

    # ---- um compartilhado que a bia abriu neste PC (Pode editar)
    shutil.rmtree(PASTA, ignore_errors=True)
    PASTA.mkdir(parents=True)
    shutil.copyfile(RAIZ / "exemplos" / "exemplo_buck.ipes", PASTA / "buck.ipes")
    original = (PASTA / "buck.ipes").read_bytes()
    ESTADO_COMP.write_text(json.dumps({CID: {"nome": "buck", "dono": "caio@exemplo.com", "papel": "editar", "base": 3, "sha": "x", "conta": EMAIL["bia"]}}))
    it = no_abrir()
    arq = it["arq"] if it else ""
    r = api("editor/abrir", {"arq": arq, "modo": "descartar"}, X)
    e = api("editor/estado")
    ok(bool(it) and "ERRO" not in r and e.get("compartilhado", {}).get("papel") == "editar" and e.get("dono") == {"pasta": "compartilhado", "nome": "buck"},
       f"a bia: o compartilhado está no Abrir e o editor salva no lugar ({e.get('compartilhado')})")
    r = api("nuvem/compartilhados")
    ok(r.get("conta") == EMAIL["bia"] and [c["id"] for c in r.get("circuitos", [])] == [CID], f"e está na lista de Compartilhados comigo dela ({r.get('circuitos')})")

    for quem in ("ana", None):
        entra(quem)
        nome = quem or "sem conta"
        e = api("editor/estado")
        ok(no_abrir() is None and not e.get("compartilhado") and not e.get("dono"),
           f"{nome}: a cópia que a bia abriu não está no Abrir, e o editor não a trata como compartilhada (salvar vira Salvar como)")
        r = api("editor/salvar", {"nome": "buck", "pasta": "compartilhado", "sobrescrever": True}, X)
        ok(r.get("ERRO") and (PASTA / "buck.ipes").read_bytes() == original, f"{nome}: salvar no lugar é recusado, e a cópia da bia não muda")
        r = api("nuvem/compartilhados")
        ok(r.get("circuitos") == [] and (quem is None) == (r.get("disponivel") is False), f"{nome}: a lista de Compartilhados comigo não a mostra ({r})")
        if quem:
            n = len(pedidos)
            r1, r2 = api("nuvem/compartilhados/remover", {"id": CID}, X), api("nuvem/compartilhados/enviar", {"id": CID}, X)
            ok(r1.get("ERRO") == 404 and r2.get("ERRO") == 404 and (PASTA / "buck.ipes").exists() and not a_nuvem(n),
               f"{nome}: Tirar daqui e Enviar a cópia da bia são recusados ({r1.get('erro')}, {r2.get('erro')})")

    entra("bia")
    e = api("editor/estado")
    r = api("nuvem/compartilhados")
    ok(no_abrir() is not None and e.get("compartilhado", {}).get("papel") == "editar" and [c["estado"] for c in r.get("circuitos", [])] == ["so_aqui"],
       "de volta à bia: a cópia dela está lá, no Abrir, no editor e na lista")
finally:                                             # os arquivos primeiro: a instância de teste pode nem responder mais
    for f in (CONTA, ESTADO_COMP):
        if f in guardados:
            f.write_bytes(guardados[f])
        else:
            f.unlink(missing_ok=True)
    for f in set(NUVEM.glob("estado-*.json")) - estados_antes:   # os estados das contas de mentira
        f.unlink(missing_ok=True)
    shutil.rmtree(PASTA, ignore_errors=True)
    circ.unlink(missing_ok=True)
    try:
        api("editor/abrir", {"arq": "exemplos/exemplo_buck.ipes", "modo": "descartar"}, X)
    except Exception as x:                           # noqa: BLE001 (sem a instância: o que importa já voltou)
        print(f"(o editor não voltou ao exemplo: {x!r})")
    srv.shutdown()

print(f"\n{'tudo certo' if not falhas else f'{falhas} falha(s)'}")
sys.exit(1 if falhas else 0)
