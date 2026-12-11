"""Compartilhados comigo (simu/nuvem_compartilhados.py), sem o maisim.io: uma nuvem de mentira aqui mesmo, com o contrato da
API v1 para os compartilhados (GET /compartilhados; ler, baixar e, com Pode editar, enviar ao circuito do dono; 403
so_ver; 409 conflito).

A Ana compartilha o buck dela com a Bia; a Bia também tem um buck dela. Confere, do lado da Bia: a lista; abrir baixa para
compartilhados/<id>/ e nunca toca no buck dela; a sincronização dos circuitos dela ignora a pasta; versão nova lá desce ao
abrir (não com o circuito aberto no editor); Pode ver não envia (so_ver); Pode editar envia ao circuito da Ana; o conflito
não sobrescreve, e as três escolhas (a minha, a da nuvem, as duas); tirado o acesso, a cópia daqui fica (só aqui) e sai com
Tirar daqui; sem rede, a lista mostra o que está aqui; antes de desligar (online), os Pode editar salvos vão."""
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
import nuvem_compartilhados  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


# ---------------------------------------------------------------- a nuvem de mentira (duas contas)
CHAVES = {"msk_chave_da_ana_0123456789abcdef": "ana", "msk_chave_da_bia_0123456789abcdef": "bia"}
EMAIL = {"ana": "ana@exemplo.com", "bia": "bia@exemplo.com"}


class Falsa:
    def __init__(self):
        self.circ = {}          # id → {dono, nome, versao, versoes: {n: {sufixo: bytes}}, por: {n: quem}}
        self.comp = {}          # id → {quem: papel}
        self.fora = False

    def novo(self, dono, nome, ipes):
        cid = uuid.uuid4().hex
        self.circ[cid] = {"dono": dono, "nome": nome, "versao": 1, "versoes": {1: {".ipes": ipes}}, "por": {1: dono}}
        return cid

    def muda(self, cid, ipes, por=None):
        c = self.circ[cid]
        c["versao"] += 1
        c["versoes"][c["versao"]] = {".ipes": ipes}
        c["por"][c["versao"]] = por or c["dono"]

    def atual(self, cid):
        c = self.circ[cid]
        return c["versoes"][c["versao"]][".ipes"]

    def entrada(self, cid, quem):
        c = self.circ[cid]
        e = {"id": cid, "nome": c["nome"], "versao": c["versao"], "sha": nuvem.sha_conjunto(c["versoes"][c["versao"]])}
        if c["dono"] != quem:
            e.update(dono=EMAIL[c["dono"]], papel=self.comp[cid][quem])
        return e

    def acesso(self, cid, quem):
        c = self.circ.get(cid)
        if not c:
            return None
        if c["dono"] == quem:
            return "dono"
        return self.comp.get(cid, {}).get(quem)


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
        quem = CHAVES.get((self.headers.get("Authorization") or "")[len("Bearer "):])
        if not quem:
            return self._r(401, {"erro": "chave_invalida"})
        p = self.path[len("/api/v1"):]
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        partes = p.split("?")[0].strip("/").split("/")
        if p == "/compartilhados":
            return self._r(200, {"circuitos": [F.entrada(i, quem) for i, s in F.comp.items() if quem in s]})
        if p.startswith("/circuitos") and len(partes) == 1:
            if self.command == "GET":
                return self._r(200, {"circuitos": [] if "lixeira" in p else [F.entrada(i, quem) for i, c in F.circ.items() if c["dono"] == quem]})
            man = msd.le(corpo)
            with zipfile.ZipFile(io.BytesIO(corpo)) as z:
                ipes = z.read(f"circuito/{man['circuito']}.ipes")
            for i, c in F.circ.items():
                if c["dono"] == quem and c["nome"].lower() == man["circuito"].lower():
                    return self._r(409, {"erro": "nome_existe", "id": i, "versao": c["versao"], "igual": F.atual(i) == ipes})
            cid = F.novo(quem, man["circuito"], ipes)
            return self._r(201, {"id": cid, "versao": 1, "sha": nuvem.sha_conjunto({".ipes": ipes})})
        cid = partes[1] if len(partes) > 1 else ""
        papel = F.acesso(cid, quem)
        if not papel:
            return self._r(404, {"erro": "nao_achado"})
        c = F.circ[cid]
        if len(partes) == 2 and self.command == "GET":
            return self._r(200, F.entrada(cid, quem))
        if len(partes) == 2 and self.command == "PUT":
            if papel == "ver":
                return self._r(403, {"erro": "so_ver"})
            man = msd.le(corpo)
            with zipfile.ZipFile(io.BytesIO(corpo)) as z:
                arqs = {".ipes": z.read(f"circuito/{man['circuito']}.ipes")}
            if arqs[".ipes"] == F.atual(cid):
                return self._r(200, {"id": cid, "versao": c["versao"], "sha": nuvem.sha_conjunto(arqs), "sem_mudanca": True})
            if int(self.headers.get("If-Match", "-1")) != c["versao"]:
                return self._r(409, {"erro": "conflito", "atual": c["versao"]})
            F.muda(cid, arqs[".ipes"], por=quem)
            return self._r(200, {"id": cid, "versao": c["versao"], "sha": nuvem.sha_conjunto(arqs)})
        if len(partes) == 4 and partes[2] == "versoes":
            arqs = c["versoes"][int(partes[3][:-4])]
            dados, _ = msd.monta(c["nome"], arqs[".ipes"], {}, autor="nuvem")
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
CHAVE_BIA = "msk_chave_da_bia_0123456789abcdef"

# ---------------------------------------------------------------- o MaiSim da Bia
tmp = Path(tempfile.mkdtemp(prefix="compartilhados_offline_"))
salvos, rodadas, dados, pasta = tmp / "circuitos", tmp / "rodadas", tmp, tmp / "compartilhados"
salvos.mkdir()
aberto, copias = [None], []
C = nuvem_compartilhados.Compartilhados(pasta, salvos, rodadas, dados, lambda: (API_URL, CHAVE_BIA), aberto=lambda: aberto[0],
                                        modelo_de=lambda p: str(p), copiou=copias.append)
SEUS = nuvem.Nuvem(salvos, rodadas, dados, aberto=lambda: None)

try:
    # a Ana tem o buck dela; a Bia tem um buck dela, aqui e na nuvem
    buck_ana = F.novo("ana", "buck", b"<c>da ana v1</c>")
    (salvos / "buck.ipes").write_bytes(b"<c>o buck da bia</c>")
    SEUS.api, SEUS.chave = API_URL, CHAVE_BIA
    SEUS.sincroniza()
    buck_bia = next(i for i, c in F.circ.items() if c["dono"] == "bia")
    ok(C.lista()["circuitos"] == [], "antes de compartilhar: nada em Compartilhados comigo")

    # ---- Pode ver
    F.comp[buck_ana] = {"bia": "ver"}
    lst = C.lista()["circuitos"]
    it = lst[0] if lst else {}
    ok(len(lst) == 1 and it["id"] == buck_ana and it["nome"] == "buck" and it["dono"] == "ana@exemplo.com" and it["papel"] == "ver"
       and it["estado"] == "so_la" and it["arq"] is None, "a lista: o buck da ana, Pode ver, só na nuvem")
    r = C.abre(buck_ana)
    f = pasta / buck_ana / "buck.ipes"
    ok(r["baixou"] and r["arq"] == str(f) and f.read_bytes() == b"<c>da ana v1</c>", "abrir baixa para compartilhados/<id>/buck.ipes")
    ok((salvos / "buck.ipes").read_bytes() == b"<c>o buck da bia</c>", "o buck da bia (mesmo nome) não é tocado")
    antes = {i: c["versao"] for i, c in F.circ.items()}
    SEUS.sincroniza()
    ok({i: c["versao"] for i, c in F.circ.items()} == antes and sorted(p.name for p in salvos.glob("*.ipes")) == ["buck.ipes"]
       and F.atual(buck_bia) == b"<c>o buck da bia</c>",
       "a sincronização dos circuitos da bia ignora os compartilhados (nada sobe, nada desce, nada se troca)")
    ok(C.lista()["circuitos"][0]["estado"] == "igual", "depois de abrir: em dia")
    info = C.info(f)
    ok(info and info["id"] == buck_ana and info["papel"] == "ver" and info["dono"] == "ana@exemplo.com" and C.info(salvos / "buck.ipes") is None,
       "info: o arquivo compartilhado diz de quem é e o papel; um circuito dela não é compartilhado")

    F.muda(buck_ana, b"<c>da ana v2</c>")
    ok(C.lista()["circuitos"][0]["estado"] == "mudou_la", "a ana mudou: versão nova lá")
    aberto[0] = f
    r = C.abre(buck_ana)
    ok(not r["baixou"] and r.get("espera") and f.read_bytes() == b"<c>da ana v1</c>", "aberto no editor: a versão nova não troca o arquivo (e espera ele fechar)")
    aberto[0] = None
    r = C.abre(buck_ana)
    ok(r["baixou"] and "espera" not in r and f.read_bytes() == b"<c>da ana v2</c>", "fechado: abrir traz a versão 2")

    f.write_bytes(b"<c>a bia mexeu</c>")
    try:
        C.envia(buck_ana)
        ok(False, "Pode ver não envia")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "so_ver" and F.circ[buck_ana]["versao"] == 2, "Pode ver: enviar dá so_ver, e o circuito da ana não muda")
    f.write_bytes(b"<c>da ana v2</c>")

    # ---- Pode editar
    F.comp[buck_ana]["bia"] = "editar"
    ok(C.lista()["circuitos"][0]["papel"] == "editar" and C.info(f)["papel"] == "editar", "a ana trocou para Pode editar: a lista e o arquivo sabem")
    f.write_bytes(b"<c>bia v3</c>")
    ok(C.lista()["circuitos"][0]["estado"] == "mudou_aqui", "salvo aqui: para enviar")
    r = C.envia(buck_ana)
    ok(r["enviado"] and r["versao"] == 3 and F.atual(buck_ana) == b"<c>bia v3</c>" and F.circ[buck_ana]["por"][3] == "bia"
       and C.lista()["circuitos"][0]["estado"] == "igual", "Pode editar: a versão 3 entra no circuito da ana, feita pela bia")
    ok(C.envia(buck_ana) == {"enviado": False, "versao": 3}, "enviar de novo sem mudança: nada")

    # ---- o conflito: as três escolhas
    def conflito(minha, dela):
        f.write_bytes(minha)
        F.muda(buck_ana, dela)
        try:
            C.envia(buck_ana)
            return False
        except nuvem.ErroNuvem as x:
            return x.codigo == "conflito"

    ok(conflito(b"<c>bia 4</c>", b"<c>ana 4</c>") and F.atual(buck_ana) == b"<c>ana 4</c>" and C.lista()["circuitos"][0]["estado"] == "conflito"
       and C.info(f)["marca"] == "conflito", "os dois mudaram: o envio dá conflito, nada se sobrescreve, e a lista mostra")
    aberto[0] = f
    try:
        C.resolve(buck_ana, "duas")
        ok(False, "o aberto não é trocado")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "aberto", "com o circuito aberto no editor, as duas e a da nuvem esperam ele fechar")
    aberto[0] = None
    r = C.resolve(buck_ana, "duas")
    ok(r["copia"] == str(salvos / "buck_copia.ipes") and (salvos / "buck_copia.ipes").read_bytes() == b"<c>bia 4</c>"
       and f.read_bytes() == b"<c>ana 4</c>" and copias == [salvos / "buck_copia.ipes"] and (salvos / "buck.ipes").read_bytes() == b"<c>o buck da bia</c>",
       "as duas: a da bia vira buck_copia nos circuitos dela (e sobe como dela), e a da ana desce")
    ok(conflito(b"<c>bia 6</c>", b"<c>ana 5</c>"), "outro conflito")
    r = C.resolve(buck_ana, "minha")
    ok(r["enviado"] and F.atual(buck_ana) == b"<c>bia 6</c>" and F.circ[buck_ana]["versao"] == 6 and C.lista()["circuitos"][0]["estado"] == "igual",
       "a minha: a da bia vira a versão 6 (a da ana fica no histórico)")
    ok(conflito(b"<c>bia 7</c>", b"<c>ana 7</c>"), "mais um conflito")
    r = C.resolve(buck_ana, "nuvem")
    lixo = list((pasta / ".lixeira").glob(f"{buck_ana}_*/buck.ipes"))
    ok(f.read_bytes() == b"<c>ana 7</c>" and any(x.read_bytes() == b"<c>bia 7</c>" for x in lixo),
       "a da nuvem: a da bia vai para a lixeira dos compartilhados, e a da ana desce")
    ok(sorted(x["id"] for x in C.lista()["circuitos"]) == [buck_ana], "a lixeira não aparece na lista")

    # ---- antes de desligar (online): o salvo aqui vai
    f.write_bytes(b"<c>bia antes da pausa</c>")
    r = C.envia_pendentes()
    ok(r == {"enviados": ["buck"], "falhas": []} and F.atual(buck_ana) == b"<c>bia antes da pausa</c>", "antes de desligar: o Pode editar salvo aqui vai")

    # ---- sem rede
    F.fora = True
    r = C.lista()
    ok(r["fora"] == "rede" and [x["estado"] for x in r["circuitos"]] == ["fora"], "sem rede: a lista mostra o que está aqui")
    r = C.abre(buck_ana)
    ok(r["arq"] == str(f) and not r["baixou"], "sem rede: abre o que está aqui")
    F.fora = False

    # ---- tirado o acesso
    del F.comp[buck_ana]
    it = C.lista()["circuitos"]
    ok(len(it) == 1 and it[0]["estado"] == "so_aqui" and f.exists(), "tirado o acesso: a cópia daqui fica (só aqui)")
    ok(C.abre(buck_ana)["arq"] == str(f), "e ainda abre (para salvar uma cópia nos seus)")
    aberto[0] = f
    try:
        C.remove(buck_ana)
        ok(False, "o aberto não sai")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "aberto", "Tirar daqui com ele aberto no editor: recusado")
    aberto[0] = None
    C.remove(buck_ana)
    ok(not f.exists() and C.lista()["circuitos"] == [] and list((pasta / ".lixeira").glob(f"{buck_ana}_*")),
       "Tirar daqui: vai para a lixeira dos compartilhados e sai da lista")
    ok((salvos / "buck.ipes").read_bytes() == b"<c>o buck da bia</c>" and F.atual(buck_bia) == b"<c>o buck da bia</c>",
       "no fim, o buck da bia continua o dela, aqui e na nuvem")
    try:
        C.abre("../../etc")
        ok(False, "id inválido")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "nao_achado", "um id inventado (com ../) é recusado antes de tocar no disco")
finally:
    srv.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{'tudo certo' if not falhas else f'{falhas} falha(s)'}")
sys.exit(1 if falhas else 0)
