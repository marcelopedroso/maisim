"""Duas contas MaiSim no mesmo PC (simu/nuvem_desktop.py), sem o maisim.io: uma nuvem de mentira com duas contas (a Ana e a
Bia), o contrato da API v1 e o compartilhar (GET e PUT /circuitos/{id} valem para quem recebeu, com "papel").

A pasta dos circuitos é do PC (de quem entrar); o que cada conta sincronizou é dela. Confere, com a Ana saindo e a Bia
entrando no mesmo PC: o aviso de "o que enviar" e a pergunta "apagar da nuvem também?" são da conta de agora; Enviar um
circuito com o nome de um da Ana (que ela compartilhou com a Bia, Pode editar) cria um circuito da Bia e nunca vira uma
versão no da Ana; a Bia não troca nem apaga o registro da Ana (de volta à Ana: mudou aqui é "mudou aqui", e o que ela pôs
na lixeira da nuvem não volta com o Sincronizar tudo); as marcas e a hora da última sincronização não passam de uma conta
para a outra; quem atualiza o MaiSim (um estado.json só, de antes) continua com o que tinha, e a outra conta não o herda."""
import io
import json
import shutil
import sys
import tempfile
import threading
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


# ---------------------------------------------------------------- a nuvem de mentira (duas contas e o compartilhar)
CHAVES = {"msk_chave_da_ana_0123456789abcdef": "ana", "msk_chave_da_bia_0123456789abcdef": "bia"}
CHAVE = {quem: chave for chave, quem in CHAVES.items()}
EMAIL = {"ana": "ana@exemplo.com", "bia": "bia@exemplo.com"}


class Falsa:
    def __init__(self):
        self.circ = {}          # id → {dono, nome, versao, versoes: {n: {sufixo: bytes}}, por: {n: quem}, apagado}
        self.comp = {}          # id → {quem: papel}

    def novo(self, dono, nome, arqs):
        cid = uuid.uuid4().hex
        self.circ[cid] = {"dono": dono, "nome": nome, "versao": 1, "versoes": {1: arqs}, "por": {1: dono}, "apagado": False}
        return cid

    def muda(self, cid, arqs, por=None):
        """Uma versão nova (outro aparelho do dono, ou quem recebeu com Pode editar)."""
        c = self.circ[cid]
        c["versao"] += 1
        c["versoes"][c["versao"]] = arqs
        c["por"][c["versao"]] = por or c["dono"]

    def atual(self, cid):
        c = self.circ[cid]
        return c["versoes"][c["versao"]][".ipes"]

    def de(self, quem, nome):
        return next((i for i, c in self.circ.items() if c["dono"] == quem and c["nome"].lower() == nome.lower() and not c["apagado"]), None)

    def entrada(self, cid, quem):
        c = self.circ[cid]
        e = {"id": cid, "nome": c["nome"], "versao": c["versao"], "sha": nuvem.sha_conjunto(c["versoes"][c["versao"]]),
             **({"apagado_em": "x"} if c["apagado"] else {})}
        if c["dono"] != quem:
            e.update(dono=EMAIL[c["dono"]], papel=self.comp[cid][quem])
        return e

    def papel(self, cid, quem):
        c = self.circ.get(cid)
        if not c:
            return None
        if c["dono"] == quem:
            return "dono"
        return None if c["apagado"] else self.comp.get(cid, {}).get(quem)   # na lixeira do dono: quem recebeu não acha


F = Falsa()


def de_msd(dados):
    man = msd.le(dados)
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        return man["circuito"], {a["caminho"][len("circuito/" + man["circuito"]):]: z.read(a["caminho"]) for a in man["arquivos"]}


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
        quem = CHAVES.get((self.headers.get("Authorization") or "")[len("Bearer "):])
        if not quem:
            return self._r(401, {"erro": "chave_invalida"})
        p = self.path[len("/api/v1"):]
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        partes = p.split("?")[0].strip("/").split("/")
        if partes == ["circuitos"] and self.command == "GET":
            lixo = "lixeira=1" in p
            return self._r(200, {"circuitos": [F.entrada(i, quem) for i, c in F.circ.items() if c["dono"] == quem and c["apagado"] == lixo]})
        if partes == ["circuitos"] and self.command == "POST":
            nome, arqs = de_msd(corpo)
            i = F.de(quem, nome)
            if i:
                return self._r(409, {"erro": "nome_existe", "id": i, "versao": F.circ[i]["versao"],
                                     "igual": nuvem.sha_conjunto(F.circ[i]["versoes"][F.circ[i]["versao"]]) == nuvem.sha_conjunto(arqs)})
            cid = F.novo(quem, nome, arqs)
            return self._r(201, {"id": cid, "versao": 1, "sha": nuvem.sha_conjunto(arqs)})
        cid = partes[1] if len(partes) > 1 else ""
        papel = F.papel(cid, quem)
        if not papel:
            return self._r(404, {"erro": "nao_achado"})
        c = F.circ[cid]
        if len(partes) == 2 and self.command == "GET":
            return self._r(200, F.entrada(cid, quem))
        if len(partes) == 2 and self.command == "PUT":
            if papel == "ver":
                return self._r(403, {"erro": "so_ver"})
            if c["apagado"]:
                return self._r(409, {"erro": "na_lixeira"})
            _, arqs = de_msd(corpo)
            if nuvem.sha_conjunto(arqs) == nuvem.sha_conjunto(c["versoes"][c["versao"]]):
                return self._r(200, {"id": cid, "versao": c["versao"], "sha": nuvem.sha_conjunto(arqs), "sem_mudanca": True})
            if int(self.headers.get("If-Match", "-1")) != c["versao"]:
                return self._r(409, {"erro": "conflito", "atual": c["versao"]})
            F.muda(cid, arqs, por=quem)
            return self._r(200, {"id": cid, "versao": c["versao"], "sha": nuvem.sha_conjunto(arqs)})
        if papel != "dono" and (self.command == "DELETE" or (len(partes) == 3 and partes[2] == "restaurar")):
            return self._r(404, {"erro": "nao_achado"})    # apagar e restaurar da lixeira: só o dono
        if len(partes) == 2 and self.command == "DELETE":
            c["apagado"] = True
            return self._r(200, F.entrada(cid, quem))
        if len(partes) == 3 and partes[2] == "restaurar":
            c["apagado"] = False
            return self._r(200, {"id": cid})
        if len(partes) == 4 and partes[2] == "versoes":
            arqs = c["versoes"][int(partes[3][:-4])]
            dados, _ = msd.monta(c["nome"], arqs[".ipes"], {s: b for s, b in arqs.items() if s != ".ipes"}, autor="nuvem")
            return self._r(200, dados, bruto=True)
        return self._r(404, {"erro": "nao_achado"})

    do_GET = do_POST = do_PUT = do_DELETE = _trata


srv = ThreadingHTTPServer(("127.0.0.1", 0), API)
threading.Thread(target=srv.serve_forever, daemon=True).start()
API_URL = f"http://127.0.0.1:{srv.server_address[1]}/api/v1"

# ---------------------------------------------------------------- um PC, duas contas
tmp = Path(tempfile.mkdtemp(prefix="nuvem_contas_offline_"))
salvos, rodadas, dados = tmp / "circuitos", tmp / "rodadas", tmp
salvos.mkdir()
lixeira = []
N = nuvem_desktop.NuvemDesktop(salvos, rodadas, dados, aberto=lambda: None, apaga_local=lixeira.append)
PASTA_ESTADO = dados / ".nuvem"


def entra(quem):
    """A conta conectada neste PC passa a ser esta (como o servidor faz a cada pedido: a chave e o e-mail juntos)."""
    N.usa(API_URL, CHAVE[quem], EMAIL[quem])


def estados():
    return {c["nome"]: c["estado"] for c in N.situacao()["circuitos"]}


def ipes(nome, texto):
    (salvos / f"{nome}.ipes").write_bytes(texto)


try:
    # ---- a Ana usa este PC: dois circuitos, enviados para a nuvem dela
    ipes("buck", b"<c>buck v1</c>")
    ipes("boost", b"<c>boost v1</c>")
    entra("ana")
    ok(estados() == {"boost": "so_aqui", "buck": "so_aqui"}, "a ana entra: os circuitos deste PC, só aqui")
    N.faz("enviar", "buck")
    N.faz("enviar", "boost")
    buck_ana, boost_ana = F.de("ana", "buck"), F.de("ana", "boost")
    ok(estados() == {"boost": "igual", "buck": "igual"} and N.pendentes_aqui(EMAIL["ana"]) == 0 and N.id_sincronizado("buck", EMAIL["ana"]) == buck_ana,
       "enviados: em dia, nada a enviar, e o Apagar do MaiSim saberia o id do buck na nuvem dela")

    # ---- a Ana sai e a Bia entra no mesmo PC: os arquivos são do PC; o que foi sincronizado era da Ana
    N.marcas["buck"], N.ultima = "erro", 123.0
    entra("bia")
    ok(N.marcas == {} and N.ultima is None, "as marcas e a hora da última sincronização eram da ana: não passam para a bia")
    ok(N.pendentes_aqui(EMAIL["bia"]) == 2, f"o aviso de \"o que enviar\" é o da bia: os dois circuitos, que ela nunca enviou ({N.pendentes_aqui(EMAIL['bia'])})")
    ok(N.id_sincronizado("buck", EMAIL["bia"]) is None, "\"apagar da nuvem também?\" não é perguntado à bia com o id do circuito da ana")
    ok(estados() == {"boost": "so_aqui", "buck": "so_aqui"}, "para a bia: os circuitos deste PC, só aqui (com o Enviar)")
    try:
        N.apaga_id("buck", buck_ana)
        ok(False, "apagar com o id da ana deveria ser recusado")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "nao_achado" and not F.circ[buck_ana]["apagado"], "apagar da nuvem pelo id do circuito da ana, com a conta da bia: recusado")

    # ---- o buck da Ana está compartilhado com a Bia (Pode editar), e o celular da Ana mandou uma versão nova dele
    F.comp[buck_ana] = {"bia": "editar"}
    F.muda(buck_ana, {".ipes": b"<c>buck v2, do celular da ana</c>"})
    ipes("buck", b"<c>buck mexido neste PC</c>")
    r = N.faz("enviar", "buck")
    buck_bia = F.de("bia", "buck")
    ok(F.atual(buck_ana) == b"<c>buck v2, do celular da ana</c>" and F.circ[buck_ana]["versao"] == 2,
       f"a bia envia o buck deste PC: o circuito da ana não ganha versão nenhuma (versão {F.circ[buck_ana]['versao']}, por {F.circ[buck_ana]['por'].get(3)})")
    ok(bool(buck_bia) and buck_bia != buck_ana and F.atual(buck_bia) == b"<c>buck mexido neste PC</c>" and r["enviados"] == ["buck"],
       "vira um circuito da bia, na nuvem dela")
    ok(N.id_sincronizado("buck", EMAIL["bia"]) == buck_bia and N.id_sincronizado("buck", EMAIL["ana"]) == buck_ana,
       "cada conta guarda o que ela sincronizou: o buck da bia e o buck da ana")

    # um registro da bia que apontasse para o circuito da ana (não deveria existir) nunca recebe a versão: o circuito é de
    # outra pessoa (a nuvem responde com "papel")
    F.circ[buck_bia]["apagado"] = True                  # (a bia apagou o dela de vez, noutro lugar: a nuvem não o lista)
    F.circ.pop(buck_bia)
    arq_bia = N.arq_estado
    est = json.loads(arq_bia.read_text())
    est["buck"] = {"id": buck_ana, "base": 2, "sha": "x"}
    arq_bia.write_text(json.dumps(est))
    ipes("buck", b"<c>buck da bia, de novo</c>")
    N.faz("enviar", "buck")
    ok(F.atual(buck_ana) == b"<c>buck v2, do celular da ana</c>" and F.de("bia", "buck") not in (None, buck_ana),
       "mesmo com um registro apontando para o circuito de outra pessoa: Enviar cria um da conta, não uma versão no dela")
    buck_bia = F.de("bia", "buck")

    # ---- a Bia tem na nuvem dela um boost igual ao deste PC (enviado de outro lugar): anota como sincronizado, no estado dela
    F.novo("bia", "boost", {".ipes": b"<c>boost v1</c>"})
    ok(estados()["boost"] == "igual" and N.id_sincronizado("boost", EMAIL["bia"]) == F.de("bia", "boost"), "a bia tem um boost igual na nuvem dela: em dia, anotado para ela")

    # ---- de volta à Ana: o que ela sincronizou continua como ela deixou
    entra("ana")
    ok(N.id_sincronizado("buck", EMAIL["ana"]) == buck_ana and N.id_sincronizado("boost", EMAIL["ana"]) == boost_ana,
       "a ana volta: os registros dela não foram trocados pelos da bia")
    ok(estados() == {"boost": "igual", "buck": "conflito"}, f"o boost em dia; o buck mudou aqui (a bia mexeu) e na nuvem (o celular): os dois mudaram ({estados()})")
    ipes("boost", b"<c>boost v2, da ana</c>")
    ok(estados()["boost"] == "mudou_aqui" and N.pendentes_aqui(EMAIL["ana"]) == 2, f"a ana mexe no boost: \"mudou aqui\", para enviar ({estados()['boost']})")
    N.faz("enviar", "boost")
    ok(F.atual(boost_ana) == b"<c>boost v2, da ana</c>" and F.circ[boost_ana]["versao"] == 2, "e vai como a versão 2 do boost dela")
    F.circ[boost_ana]["apagado"] = True                 # a ana apaga o boost no maisim.cloud (vai para a lixeira de lá)
    ok(estados()["boost"] == "na_lixeira_la", f"apagado no maisim.cloud: \"na lixeira da nuvem\" (não \"só aqui\") ({estados()['boost']})")
    r = N.tudo()
    ok(F.circ[boost_ana]["apagado"] and F.de("ana", "boost") is None and "boost" in r["decidir"],
       "Sincronizar tudo não o cria de novo: fica para a ana decidir")

    # ---- quem atualiza o MaiSim: um estado.json só, de antes (sem dizer de qual conta)
    F.circ[boost_ana]["apagado"] = False
    antigo = PASTA_ESTADO / "estado.json"
    da_ana = json.loads(N.arq_estado.read_text())
    for f in PASTA_ESTADO.glob("estado-*.json"):
        f.unlink()
    antigo.write_text(json.dumps(da_ana))
    ok(N.pendentes_aqui(EMAIL["ana"]) == 1 and N.id_sincronizado("boost", EMAIL["ana"]) == boost_ana,
       "depois de atualizar, antes de abrir o painel: o aviso e a pergunta do Apagar seguem pelo estado de antes")
    ok(N.pendentes_aqui(None) == 1 and N.id_sincronizado("boost", None) == boost_ana,
       "(e sem o e-mail da conta, logo depois de entrar sem rede: também pelo de antes, enquanto nenhuma conta tem o seu)")
    entra("bia")                                        # a bia abre o painel primeiro: não herda o que era da ana
    estados()
    da_bia = {v["id"] for v in json.loads(N.arq_estado.read_text()).values()}
    ok(N.id_sincronizado("buck", EMAIL["bia"]) == buck_bia and N.id_sincronizado("boost", EMAIL["bia"]) is None and da_bia == {buck_bia}
       and json.loads(antigo.read_text()) == da_ana, f"a bia abre o painel: fica só com os dela, e o estado de antes continua lá ({len(da_bia)} registro)")
    entra("ana")
    ok(N.id_sincronizado("boost", EMAIL["ana"]) is None, "(a ana ainda não abriu o painel depois de a bia abrir: nada dela anotado ainda)")
    ok(estados() == {"boost": "igual", "buck": "conflito"} and N.id_sincronizado("boost", EMAIL["ana"]) == boost_ana
       and N.id_sincronizado("buck", EMAIL["ana"]) == buck_ana, f"a ana abre o painel: adota do estado de antes os circuitos que são dela ({estados()})")
    ok(sorted(f.name for f in PASTA_ESTADO.glob("estado*.json")) == sorted(["estado.json", N._arq_de(EMAIL["ana"]).name, N._arq_de(EMAIL["bia"]).name])
       and N._arq_de("ANA@exemplo.com ") == N._arq_de(EMAIL["ana"]), "um arquivo de estado por conta (o e-mail sem diferenciar maiúsculas), mais o de antes")
    ok(N.pendentes_aqui(None) == 2 and N.id_sincronizado("boost", None) is None,
       "sem o e-mail da conta (o maisim.io ainda não disse de quem é a chave): o aviso (os 2 deste PC, como para quem nunca sincronizou aqui) e a pergunta do Apagar não vêm do estado de antes, que já foi de outra conta")

    # ---- Sincronizar tudo cortado no meio (a chave desligada em outra aba): o que já foi enviado fica anotado
    for n in ("t1", "t2", "t3"):
        ipes(n, f"<c>{n}</c>".encode())
    pede_antes, posts = N._pede, [0]

    def pede_cortado(metodo, caminho, *a, **k):
        if metodo == "POST" and caminho == "/circuitos":
            posts[0] += 1
            if posts[0] == 3:
                raise nuvem.ErroNuvem("chave_invalida")
        return pede_antes(metodo, caminho, *a, **k)

    N._pede = pede_cortado
    try:
        N.tudo()
        ok(False, "o Sincronizar tudo cortado deveria dar chave_invalida")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "chave_invalida", "(a chave é desligada no terceiro envio)")
    finally:
        N._pede = pede_antes
    anotado = json.loads(N.arq_estado.read_text())
    ok(F.de("ana", "t1") and F.de("ana", "t2") and (anotado.get("t1") or {}).get("id") == F.de("ana", "t1")
       and (anotado.get("t2") or {}).get("id") == F.de("ana", "t2") and "t3" not in anotado,
       "Sincronizar tudo cortado no meio: os dois que subiram ficam anotados (o aviso e o Apagar sabem deles)")
    for n in ("t1", "t2", "t3"):
        (salvos / f"{n}.ipes").unlink()

    # ---- quem atualiza com um circuito na lixeira da nuvem: adota também o que está lá (não vira "só aqui", nem um segundo)
    def so_o_de_antes():
        for f in PASTA_ESTADO.glob("estado-*.json"):
            f.unlink()
        antigo.write_text(json.dumps(da_ana))

    so_o_de_antes()
    F.circ[boost_ana]["apagado"] = True
    entra("ana")
    ok(estados()["boost"] == "na_lixeira_la", f"depois de atualizar, o boost na lixeira da nuvem: \"na lixeira da nuvem\" ({estados()['boost']})")
    r = N.tudo()
    ok(F.de("ana", "boost") is None and "boost" in r["decidir"], "e o Sincronizar tudo não cria um segundo boost")
    F.circ[boost_ana]["apagado"] = False

    # ---- depois de atualizar, a primeira coisa é o Apagar do MaiSim (o painel nunca abriu): a nuvem diz o que é da conta
    so_o_de_antes()
    entra("ana")
    cid = N.id_sincronizado("boost", EMAIL["ana"])
    try:
        N.apaga_id("boost", cid)
        ok(cid == boost_ana and F.circ[boost_ana]["apagado"], "depois de atualizar, Apagar da nuvem também antes de abrir o painel: vai para a lixeira de lá")
    except nuvem.ErroNuvem as x:
        ok(False, f"depois de atualizar, Apagar da nuvem também antes de abrir o painel: {x.codigo}")
    F.circ[boost_ana]["apagado"] = False

    # ---- sem o e-mail (o online, e o que não separa por conta): o estado.json de sempre
    N.usa(API_URL, CHAVE["ana"])
    ok(N.arq_estado == antigo, "sem dizer a conta: o estado.json de sempre (o online)")
finally:
    srv.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{'tudo certo' if not falhas else f'{falhas} falha(s)'}")
sys.exit(1 if falhas else 0)
