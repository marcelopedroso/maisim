"""O painel Nuvem do MaiSim desktop (simu/nuvem_desktop.py), sem o maisim.io: a mesma nuvem de mentira do nuvem_offline
(o contrato da API v1), e o modo manual por cima.

Confere: a situação de cada circuito (só aqui, igual, mudou aqui, versão nova na nuvem, novo na nuvem, os dois mudaram,
está na nuvem e não neste PC, na lixeira da nuvem) e as ações de cada um; nada sobe nem desce sem um pedido; Enviar e
Baixar; os dois mudaram → Enviar a daqui (a da nuvem vira histórico) ou Baixar a da nuvem (a daqui vai para a lixeira do
MaiSim); um arquivo que sumiu do disco não é apagar (Sincronizar tudo não o baixa e não o apaga da nuvem); Apagar da nuvem
vai para a lixeira de lá; Restaurar e enviar; o circuito aberto não é trocado; espaço cheio e sem rede não perdem nada."""
import hashlib
import io
import json
import os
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
import nuvem_desktop  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


# ---------------------------------------------------------------- a nuvem de mentira (a mesma do nuvem_offline.py)
class Falsa:
    def __init__(self):
        self.circ = {}          # id → {nome, versao, versoes: {n: {sufixo: bytes}}, apagado}
        self.limite = None      # bytes (None: sem limite)
        self.max_circuitos = None   # o limite de circuitos do plano grátis (None: sem limite)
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
            if F.max_circuitos is not None and sum(1 for c in F.circ.values() if not c["apagado"]) >= F.max_circuitos:
                return self._r(403, {"erro": "limite_circuitos", "texto": "o plano grátis guarda até N circuitos", "max": F.max_circuitos})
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

# ---------------------------------------------------------------- o MaiSim (desktop)
tmp = Path(tempfile.mkdtemp(prefix="nuvem_desktop_offline_"))
salvos, rodadas, dados = tmp / "circuitos", tmp / "rodadas", tmp
salvos.mkdir()
aberto = [None]


def apaga_local(nome):
    (salvos / ".lixeira").mkdir(exist_ok=True)
    for f in salvos.glob(f"{nome}.*"):
        f.rename(salvos / ".lixeira" / f.name)


def escreve(nome, ipes, controle=None):
    (salvos / f"{nome}.ipes").write_bytes(ipes)
    if controle is not None:
        (salvos / f"{nome}.controle.json").write_bytes(controle)


def id_de(nome):
    return next(i for i, c in F.circ.items() if c["nome"] == nome)


D = nuvem_desktop.NuvemDesktop(salvos, rodadas, dados, aberto=lambda: aberto[0], apaga_local=apaga_local)
D.usa(API_URL, CHAVE)
sit = lambda: {c["nome"]: c for c in D.situacao()["circuitos"]}  # noqa: E731

escreve("buck", b"<ipes> buck 1", b'{"py": "a"}')
escreve("boost", b"<ipes> boost 1")
escreve("ponte", b"<ipes> ponte 1")
# o aviso no ícone da nuvem (pendentes_aqui): quantos daqui têm o que enviar, sem nenhum pedido à nuvem
antes_pend = len(F.pedidos)
ok(D.pendentes_aqui() == 3 and len(F.pedidos) == antes_pend, "aviso da nuvem: 3 nunca enviados daqui, e sem pedir nada à nuvem")
s = sit()
ok(s["buck"]["estado"] == "so_aqui" and s["buck"]["acoes"] == ["enviar"] and not F.circ, "só neste PC: Enviar, e nada subiu sozinho")
r = D.faz("enviar", "buck")
s = sit()
ok(r["enviados"] == ["buck"] and s["buck"]["estado"] == "igual" and s["buck"]["acoes"] == [] and s["boost"]["estado"] == "so_aqui",
   "Enviar um: só ele sobe, e fica igual")
ok(D.pendentes_aqui() == 2, f"aviso da nuvem: enviado o buck, faltam 2 ({D.pendentes_aqui()})")

# Sincronizar tudo: o que não precisa de decisão
F.circ[uuid.uuid4().hex] = {"nome": "novo_la", "versao": 1, "versoes": {1: {".ipes": b"<ipes> novo"}}, "apagado": False}
# a data daqui (para a ordem "mais recentes" do painel): o arquivo mais novo do circuito, em ISO UTC; só na nuvem, nenhuma
os.utime(salvos / "boost.ipes", (1765000000, 1765000000))
os.utime(salvos / "buck.ipes", (1765000000, 1765000000)); os.utime(salvos / "buck.controle.json", (1765003600, 1765003600))
s = sit()
ok(s["boost"]["data_local"] == "2025-12-06T05:46:40Z" and s["buck"]["data_local"] == "2025-12-06T06:46:40Z" and s["novo_la"]["data_local"] is None,
   f"data daqui: o arquivo mais novo do circuito (o controle de buck vale), nada para o só na nuvem ({s['buck']['data_local']})")
ok(D.id_sincronizado("buck") == id_de("buck") and D.id_sincronizado("BUCK") == id_de("buck") and D.id_sincronizado("boost") is None
   and D.id_sincronizado("novo_la") is None, "já sincronizado (sem rede): o id de buck, sem diferenciar maiúsculas; boost (só aqui) e novo_la (só lá) não")
# "Apagar da nuvem também": só pelo id que a pergunta viu (outra conta trocada no meio não perde um circuito de mesmo nome)
escreve("tmp_ap", b"<ipes> tmp"); D.faz("enviar", "tmp_ap"); cid = D.id_sincronizado("tmp_ap")
try:
    D.apaga_id("tmp_ap", "outro-id")
    ok(False, "apaga_id com um id que não é o deste circuito: recusado")
except nuvem.ErroNuvem as x:
    ok(x.codigo == "nao_achado" and not F.circ[cid]["apagado"], "apaga_id com um id que não é o deste circuito: recusado, nada apagado na nuvem")
D.apaga_id("tmp_ap", cid)
ok(F.circ[cid]["apagado"] and D.id_sincronizado("tmp_ap") is None, "apaga_id com o id certo: na lixeira da nuvem, e sai do estado")
(salvos / "tmp_ap.ipes").unlink()
ok(s["novo_la"]["estado"] == "so_la" and s["novo_la"]["acoes"] == ["baixar"], "um circuito novo na nuvem: Baixar")
r = D.tudo()
s = sit()
ok(r["enviados"] == ["boost", "ponte"] and r["baixados"] == ["novo_la"] and not r["decidir"] and all(c["estado"] == "igual" for c in s.values())
   and (salvos / "novo_la.ipes").read_bytes() == b"<ipes> novo", "Sincronizar tudo: sobe o que só está aqui e desce o novo de lá")
ok(D.pendentes_aqui() == 0, f"aviso da nuvem: tudo em dia (o baixado também conta como sincronizado) ({D.pendentes_aqui()})")

# mudou aqui / versão nova na nuvem
escreve("buck", b"<ipes> buck 2", b'{"py": "a"}')
F.outro_aparelho(id_de("boost"), {".ipes": b"<ipes> boost 2"})
s = sit()
ok(s["buck"]["estado"] == "mudou_aqui" and s["boost"]["estado"] == "mudou_la" and s["boost"]["acoes"] == ["baixar"],
   "mudou aqui → Enviar; versão nova na nuvem → Baixar")
ok(D.pendentes_aqui() == 1, f"aviso da nuvem: só o que mudou aqui (buck); a versão nova de lá não entra ({D.pendentes_aqui()})")
salvar_antes = len(F.pedidos)
escreve("buck", b"<ipes> buck 3", b'{"py": "a"}')
ok(not any(m in ("PUT", "POST") for m, _ in F.pedidos[salvar_antes:]), "salvar no desktop não envia nada (manual)")
aberto[0] = "boost"
s = sit()
ok(s["boost"]["aberto"], "o circuito aberto no editor aparece como aberto")
r = D.tudo()
ok(r["enviados"] == ["buck"] and "boost" in r["decidir"] and (salvos / "boost.ipes").read_bytes() == b"<ipes> boost 1",
   "Sincronizar tudo não troca o circuito aberto (fica para depois de fechar)")
try:
    D.faz("baixar", "boost")
    ok(False, "Baixar o aberto: recusado")
except nuvem.ErroNuvem as x:
    ok(x.codigo == "aberto" and (salvos / "boost.ipes").read_bytes() == b"<ipes> boost 1", "Baixar o aberto: recusado (feche antes)")
aberto[0] = None
D.faz("baixar", "boost")
ok((salvos / "boost.ipes").read_bytes() == b"<ipes> boost 2" and sit()["boost"]["estado"] == "igual", "fechado: Baixar troca pela da nuvem")

# os dois mudaram
escreve("buck", b"<ipes> buck aqui", b'{"py": "a"}')
F.outro_aparelho(id_de("buck"), {".ipes": b"<ipes> buck la", ".controle.json": b'{"py": "a"}'})
s = sit()
ok(s["buck"]["estado"] == "conflito" and s["buck"]["acoes"] == ["enviar", "baixar"], "os dois mudaram: Enviar a daqui ou Baixar a da nuvem")
r = D.tudo()
ok("buck" in r["decidir"] and (salvos / "buck.ipes").read_bytes() == b"<ipes> buck aqui" and sit()["buck"]["estado"] == "conflito",
   "Sincronizar tudo não decide um conflito por você")
v_antes = F.circ[id_de("buck")]["versao"]
D.faz("enviar", "buck")
c = F.circ[id_de("buck")]
ok(c["versao"] == v_antes + 1 and c["versoes"][c["versao"]][".ipes"] == b"<ipes> buck aqui" and c["versoes"][v_antes][".ipes"] == b"<ipes> buck la",
   "Enviar a daqui: vira a versão nova, e a da nuvem fica no histórico")
escreve("boost", b"<ipes> boost aqui")
F.outro_aparelho(id_de("boost"), {".ipes": b"<ipes> boost la"})
try:
    D.faz("baixar", "boost")
    ok(False, "Baixar num conflito sem a escolha: recusado")
except nuvem.ErroNuvem as x:
    ok(x.codigo == "conflito" and (salvos / "boost.ipes").read_bytes() == b"<ipes> boost aqui", "Baixar num conflito sem a escolha: recusado, nada muda")
D.faz("baixar", "boost", conflito=True)
ok((salvos / "boost.ipes").read_bytes() == b"<ipes> boost la" and (salvos / ".lixeira" / "boost.ipes").read_bytes() == b"<ipes> boost aqui",
   "Baixar a da nuvem: a daqui vai para a lixeira do MaiSim antes de trocar")

# a lista ficou velha: versão nova na nuvem, e salvo aqui depois de o painel olhar
F.outro_aparelho(id_de("ponte"), {".ipes": b"<ipes> ponte la"})
ok(sit()["ponte"]["estado"] == "mudou_la", "(o painel mostra versão nova na nuvem)")
escreve("ponte", b"<ipes> ponte salva depois")
try:
    D.faz("baixar", "ponte")
    ok(False, "Baixar com a lista velha: recusado")
except nuvem.ErroNuvem as x:
    ok(x.codigo == "conflito" and (salvos / "ponte.ipes").read_bytes() == b"<ipes> ponte salva depois" and not (salvos / ".lixeira" / "ponte.ipes").exists(),
       "salvo aqui depois de o painel olhar: Baixar recusa (conflito) e não mexe no que foi salvo")
F.outro_aparelho(id_de("ponte"), {".ipes": b"<ipes> ponte la 2"})
r = D.tudo()
ok("ponte" in r["decidir"] and (salvos / "ponte.ipes").read_bytes() == b"<ipes> ponte salva depois", "Sincronizar tudo também deixa para você")

# maiúsculas: Buck2 aqui e buck2 na nuvem são o mesmo circuito (uma linha, um arquivo)
escreve("Buck2", b"<ipes> b2")
D.faz("enviar", "Buck2")
c2 = F.circ[id_de("Buck2")]
c2["nome"] = "buck2"
F.outro_aparelho(id_de("buck2"), {".ipes": b"<ipes> b2 la"})
s = sit()
ok("Buck2" in s and "buck2" not in s and s["Buck2"]["estado"] == "mudou_la", "Buck2 aqui e buck2 na nuvem: uma linha só, com a grafia deste PC")
D.faz("baixar", "Buck2")
ok((salvos / "Buck2.ipes").read_bytes() == b"<ipes> b2 la" and [f.name for f in salvos.iterdir() if f.name.lower() == "buck2.ipes"] == ["Buck2.ipes"]
   and sit()["Buck2"]["estado"] == "igual",
   "Baixar troca o mesmo arquivo (não cria um segundo com outra grafia)")

# um arquivo que sumiu do disco não é apagar
(salvos / "novo_la.ipes").unlink()
s = sit()
ok(s["novo_la"]["estado"] == "sumiu_aqui" and s["novo_la"]["acoes"] == ["baixar", "apagar"], "sumiu do disco: está na nuvem e não neste PC (Baixar ou Apagar da nuvem)")
r = D.tudo()
ok("novo_la" in r["decidir"] and not (salvos / "novo_la.ipes").exists() and not F.circ[id_de("novo_la")]["apagado"],
   "Sincronizar tudo não baixa de volta nem apaga da nuvem")
D.faz("apagar", "novo_la")
ok(F.circ[id_de("novo_la")]["apagado"] and "novo_la" not in sit(), "Apagar da nuvem: vai para a lixeira de lá")

# apagado no maisim.cloud, ainda aqui
F.circ[id_de("boost")]["apagado"] = True
s = sit()
ok(s["boost"]["estado"] == "na_lixeira_la" and s["boost"]["acoes"] == ["enviar"], "apagado no maisim.cloud: Restaurar e enviar")
D.faz("enviar", "boost")
ok(not F.circ[id_de("boost")]["apagado"] and sit()["boost"]["estado"] == "igual", "Restaurar e enviar: volta da lixeira com a daqui")

# o mesmo circuito copiado para dois aparelhos e enviado pelo outro (Marcelo, 10/12): igual aqui e na nuvem, mas sem o
# registro deste aparelho. O aviso da nuvem o contava para sempre (o painel mostra ✓, sem botão para resolver); o painel
# agora anota o igual, e uma versão nova vinda depois da nuvem é "para baixar", não conflito
copia = {".ipes": b"<ipes> copiado nos dois", ".controle.json": b'{"py": "c"}'}
pend_antes = D.pendentes_aqui()                         # (o que já estava para enviar antes deste caso)
cid_c = uuid.uuid4().hex
F.circ[cid_c] = {"nome": "copiado", "versao": 4, "versoes": {4: dict(copia)}, "apagado": False}
escreve("copiado", copia[".ipes"], copia[".controle.json"])
p0 = D.pendentes_aqui()
s = sit()
ok(s["copiado"]["estado"] == "igual" and s["copiado"]["acoes"] == [], "copiado nos dois aparelhos e enviado pelo outro: ✓ igual, sem botão")
ok(p0 == pend_antes + 1 and D.pendentes_aqui() == pend_antes,
   f"o aviso da nuvem: contava o copiado antes de abrir o painel ({p0 - pend_antes}); depois, o igual fica anotado ({D.pendentes_aqui() - pend_antes})")
ok(D.id_sincronizado("copiado") == cid_c, "e o Apagar do MaiSim já pergunta 'da nuvem também?' por ele")
F.outro_aparelho(cid_c, {".ipes": b"<ipes> copiado v5", ".controle.json": b'{"py": "c"}'})
s = sit()
ok(s["copiado"]["estado"] == "mudou_la" and s["copiado"]["acoes"] == ["baixar"], f"versão nova na nuvem depois: para baixar, não conflito ({s['copiado']['estado']})")
D.faz("baixar", "copiado")

# espaço cheio e sem rede
escreve("grande", b"<ipes> " + b"x" * 5000)
F.limite = F.usado() + 100
r = D.tudo()
s = sit()
ok(r["falhas"] and r["falhas"][0]["erro"] == "espaco_cheio" and s["grande"]["erro"] == "espaco" and (salvos / "grande.ipes").exists(),
   "espaço cheio: não sobe, a marca 'não coube', e o circuito fica neste PC")
F.limite = None

# o limite de circuitos do plano grátis: o novo não sobe, a marca "limite" (não "erro"), e ele fica neste PC
escreve("decimo_primeiro", b"<ipes> 11")
F.max_circuitos = sum(1 for c in F.circ.values() if not c["apagado"])
r = D.tudo()
s = sit()
ok(any(f["nome"] == "decimo_primeiro" and f["erro"] == "limite_circuitos" for f in r["falhas"]) and s["decimo_primeiro"]["erro"] == "limite"
   and (salvos / "decimo_primeiro.ipes").exists(), f"limite de circuitos do grátis: não sobe, a marca 'limite' ({s['decimo_primeiro']['erro']}), fica neste PC")
F.max_circuitos = None
r = D.tudo()
ok("decimo_primeiro" in r["enviados"] and sit()["decimo_primeiro"]["erro"] is None, "com o limite liberado (Cloud), sobe e a marca some")
F.fora = True
try:
    D.situacao()
    ok(False, "sem rede: o erro")
except nuvem.ErroNuvem as x:
    ok(x.codigo == "rede" and (salvos / "grande.ipes").exists(), "sem rede: o erro, e nada muda aqui")
F.fora = False
D.usa(API_URL, "msk_outra_chave_0000000000000000")
try:
    D.situacao()
    ok(False, "chave desligada: chave_invalida")
except nuvem.ErroNuvem as x:
    ok(x.codigo == "chave_invalida", "chave desligada em Minha conta: chave_invalida (a conta pede para entrar de novo)")

srv.shutdown()
print(f"\n{'FALHA' if falhas else 'OK'}: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
