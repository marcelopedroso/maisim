"""Compartilhados comigo (simu/nuvem_compartilhados.py), sem o maisim.io: uma nuvem de mentira aqui mesmo, com o contrato da
API v1 para os compartilhados (GET /compartilhados; ler, baixar e, com Pode editar, enviar ao circuito do dono; 403
so_ver; 409 conflito).

A Ana compartilha o buck dela com a Bia; a Bia também tem um buck dela. Confere, do lado da Bia: a lista; abrir baixa para
compartilhados/<id>/ e nunca toca no buck dela; a sincronização dos circuitos dela ignora a pasta; versão nova lá desce ao
abrir (não com o circuito aberto no editor); Pode ver não envia (so_ver); Pode editar envia ao circuito da Ana; o conflito
não sobrescreve, e as três escolhas (a minha, a da nuvem, as duas); tirado o acesso, a cópia daqui fica (só aqui) e sai com
Tirar daqui; sem rede, a lista mostra o que está aqui; antes de desligar (online), os Pode editar salvos vão; e, no mesmo
PC, a Ana entra no lugar da Bia: a cópia da Bia fica no disco, mas não aparece para a Ana (nem como "acesso tirado"), não é
um compartilhado no editor e não é enviada com a chave dela; de volta à Bia, nada se perdeu."""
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
CHAVES = {"msk_chave_da_ana_0123456789abcdef": "ana", "msk_chave_da_bia_0123456789abcdef": "bia", "msk_chave_da_cai_0123456789abcdef": "cai"}
EMAIL = {"ana": "ana@exemplo.com", "bia": "bia@exemplo.com", "cai": "cai@exemplo.com"}


class Falsa:
    def __init__(self):
        self.circ = {}          # id → {dono, nome, versao, versoes: {n: {sufixo: bytes}}, por: {n: quem}}
        self.comp = {}          # id → {quem: papel}
        self.fora = False
        self.pedidos = []       # (quem, método, caminho): com a chave de quem veio cada pedido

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
        F.pedidos.append((quem, self.command, p))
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
CHAVE_DE = {quem: chave for chave, quem in CHAVES.items()}

# ---------------------------------------------------------------- o MaiSim da Bia
tmp = Path(tempfile.mkdtemp(prefix="compartilhados_offline_"))
salvos, rodadas, dados, pasta = tmp / "circuitos", tmp / "rodadas", tmp, tmp / "compartilhados"
salvos.mkdir()
aberto, copias, conectada = [None], [], ["bia"]          # conectada: a conta MaiSim deste PC agora (sair e entrar com outra)
sem_email, troca_no_meio, leituras = [False], [None], [0]


def credencial():
    """A conta deste PC: (api, chave, e-mail), lidos juntos. sem_email: o maisim.io ainda não disse de quem é a chave;
    troca_no_meio: da segunda leitura em diante, outra conta (a pessoa saiu e entrou com outra no meio de um pedido)."""
    leituras[0] += 1
    quem = troca_no_meio[0] if troca_no_meio[0] and leituras[0] > 1 else conectada[0]
    return API_URL, CHAVE_DE[quem], None if sem_email[0] else EMAIL[quem].upper()


C = nuvem_compartilhados.Compartilhados(pasta, salvos, rodadas, dados, credencial, aberto=lambda: aberto[0],
                                        modelo_de=lambda p: str(p), copiou=copias.append, por_conta=True)   # como no PC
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

    # ---- outra conta no mesmo PC: a Bia sai e a Ana (a dona do buck) entra
    conectada[0] = "ana"
    ok(C.lista()["circuitos"] == [], "a ana entra neste PC: a cópia que a bia abriu não aparece (nem como \"acesso tirado\")")
    ok(C.info(f) is None, "no editor, a cópia da bia não é um compartilhado da ana (só para ler: salvar vira Salvar como)")
    f.write_bytes(b"<c>mexido com a ana</c>")
    try:
        C.envia(buck_ana)
        ok(False, "enviar com a conta da ana deveria ser recusado")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "nao_achado" and F.atual(buck_ana) == b"<c>bia antes da pausa</c>", "enviar a cópia da bia com a chave da ana: recusado (nada muda lá)")
    ok(C.envia_pendentes() == {"enviados": [], "falhas": []}, "nem antes de desligar")
    try:
        C.remove(buck_ana)
        ok(False, "tirar com a conta da ana deveria ser recusado")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "nao_achado" and f.exists(), "tirar daqui a cópia da bia com a conta da ana: recusado")
    no_lixo = len(list((pasta / ".lixeira").glob(f"{buck_ana}_*")))
    for escolha in ("nuvem", "minha"):
        try:
            C.resolve(buck_ana, escolha)
            ok(False, f"resolver ({escolha}) com a conta da ana deveria ser recusado")
        except nuvem.ErroNuvem as x:
            ok(x.codigo == "nao_achado" and f.read_bytes() == b"<c>mexido com a ana</c>" and F.atual(buck_ana) == b"<c>bia antes da pausa</c>"
               and len(list((pasta / ".lixeira").glob(f"{buck_ana}_*"))) == no_lixo,
               f"resolver ({escolha}) a cópia da bia com a conta da ana: recusado (nada vai para a lixeira, nada desce nem sobe)")
    f.write_bytes(b"<c>bia antes da pausa</c>")
    F.fora = True
    try:
        C.abre(buck_ana)
        ok(False, "abrir sem rede com a conta da ana deveria ser recusado")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "rede", "sem rede, abrir a cópia da bia com a conta da ana: recusado (não é um compartilhado dela)")
    F.fora = False
    est = json.loads((dados / ".nuvem" / "compartilhados.json").read_text())
    ok(est.get(buck_ana, {}).get("conta") == "bia@exemplo.com", f"a cópia guarda a conta que a abriu ({est.get(buck_ana, {}).get('conta')})")
    conectada[0] = "bia"
    C.lista()
    C.marcas[buck_ana] = "conflito"                     # (a marca do último envio da bia)
    conectada[0] = "ana"
    C.lista()
    ok(C.marcas == {}, "as marcas do último envio eram da conta de antes: não ficam para a que entrou")
    arq_est = dados / ".nuvem" / "compartilhados.json"
    arq_est.write_text(json.dumps({**est, buck_ana: {**est[buck_ana], "conta": "ana@exemplo.com"}}))   # (anotada para a dona: não deveria existir)
    ok(C.lista()["circuitos"] == [] and C.info(f) is None, "uma cópia anotada para a própria dona do circuito: não é \"compartilhado com ela\"")
    est[buck_ana].pop("conta")                          # uma cópia de antes desta versão (sem a conta anotada)
    arq_est.write_text(json.dumps(est))
    ok(C.lista()["circuitos"] == [] and C.info(f) is None, "uma cópia de antes, sem a conta: um circuito da própria ana nunca é \"compartilhado com ela\"")
    conectada[0] = "bia"
    acesso = F.comp.pop(buck_ana)                       # sem a conta anotada e fora da lista da nuvem (o acesso tirado)
    it = C.lista()["circuitos"]
    ok(it == [] and C.info(f) is None and "conta" not in json.loads(arq_est.read_text())[buck_ana],
       "uma cópia de antes (sem a conta anotada) que a nuvem não lista para esta conta: não aparece (pode ser de outra conta deste PC)")

    def sem_conta_anotada():
        e_ = json.loads(arq_est.read_text())
        e_[buck_ana].pop("conta", None)
        arq_est.write_text(json.dumps(e_))

    sem_conta_anotada()
    F.fora = True
    r = C.lista()
    ok(r["circuitos"] == [], "sem rede, uma cópia de antes (sem a conta anotada): não aparece (a nuvem não pôde dizer de quem é)")
    sem_conta_anotada()
    try:
        C.abre(buck_ana)
        ok(False, "sem rede, uma cópia de antes (sem a conta anotada): não abre")
    except nuvem.ErroNuvem as x:
        ok(x.codigo == "rede", f"sem rede, uma cópia de antes (sem a conta anotada): não abre ({x.codigo})")
    F.fora = False
    F.comp[buck_ana] = acesso
    it = C.lista()["circuitos"]
    ok(len(it) == 1 and it[0]["estado"] == "igual" and it[0]["papel"] == "editar" and C.info(f)["papel"] == "editar"
       and json.loads(arq_est.read_text())[buck_ana].get("conta") == "bia@exemplo.com",
       "de volta à bia: a cópia dela, em dia, Pode editar, e a conta anotada de novo (nada se perdeu)")

    # a conta de uma operação é lida uma vez só (a chave e o e-mail juntos): a pessoa sai e entra com outra no meio
    F.muda(buck_ana, b"<c>ana v9</c>")
    antes, leituras[0], troca_no_meio[0] = len(F.pedidos), 0, "ana"
    r = C.abre(buck_ana)
    troca_no_meio[0] = None
    quem_pediu = {q for q, _, _ in F.pedidos[antes:]}
    ok(r["baixou"] and quem_pediu == {"bia"} and json.loads(arq_est.read_text())[buck_ana].get("conta") == "bia@exemplo.com",
       f"a conta troca no meio de um Abrir: os pedidos seguem com a chave de quem pediu, e a cópia é anotada para ela ({sorted(quem_pediu)})")

    # o maisim.io ainda não disse de quem é a chave (sem rede logo depois de entrar): não se sabe de quem são as cópias
    sem_email[0] = True
    antes_est = arq_est.read_text()
    r = C.lista()
    ok(r["circuitos"] == [] and r["fora"] == "rede" and C.info(f) is None, "sem saber de quem é a chave: a lista fica vazia (\"sem rede\") e o editor não trata a cópia como compartilhada")
    for nome_op, op in (("abrir", lambda: C.abre(buck_ana)), ("enviar", lambda: C.envia(buck_ana)), ("tirar", lambda: C.remove(buck_ana)),
                        ("resolver", lambda: C.resolve(buck_ana, "minha"))):
        try:
            op()
            ok(False, f"{nome_op} sem saber de quem é a chave deveria ser recusado")
        except nuvem.ErroNuvem as x:
            ok(x.codigo == "rede" and f.exists() and arq_est.read_text() == antes_est, f"{nome_op} sem saber de quem é a chave: recusado, nada muda aqui ({x.codigo})")
    sem_email[0] = False

    # ---- a cai (com quem a ana também compartilhou o buck) entra no lugar da bia, que salvou aqui e não enviou: a pasta é
    # uma só por circuito, e o que a bia salvou continua dela
    F.comp[buck_ana]["cai"] = "editar"
    f.write_bytes(b"<c>da bia, nao enviado</c>")
    conectada[0] = "cai"
    it = C.lista()["circuitos"]
    ok(len(it) == 1 and it[0]["estado"] == "so_la" and it[0]["arq"] is None and C.info(f) is None
       and json.loads(arq_est.read_text())[buck_ana].get("conta") == "bia@exemplo.com",
       f"a cai entra: o buck aparece só da nuvem; a cópia daqui tem o que a bia não enviou e continua dela ({[x['estado'] for x in it]})")
    antes = len(F.pedidos)
    for nome_op, op, cod in (("abrir", lambda: C.abre(buck_ana), "outra_conta"), ("enviar", lambda: C.envia(buck_ana), "nao_achado"),
                             ("tirar", lambda: C.remove(buck_ana), "nao_achado"), ("resolver", lambda: C.resolve(buck_ana, "nuvem"), "nao_achado")):
        try:
            op()
            ok(False, f"{nome_op} com a cai deveria ser recusado")
        except nuvem.ErroNuvem as x:
            ok(x.codigo == cod and f.read_bytes() == b"<c>da bia, nao enviado</c>", f"{nome_op} com a cai: recusado ({x.codigo}), o que a bia salvou fica")
    ok(not [c for _, m, c in F.pedidos[antes:] if m == "PUT" or "/versoes/" in c], "nada desce por cima nem sobe com a chave da cai")
    conectada[0] = "bia"
    it = C.lista()["circuitos"]
    ok(len(it) == 1 and it[0]["estado"] == "mudou_aqui" and f.read_bytes() == b"<c>da bia, nao enviado</c>", "de volta à bia: o que ela salvou aqui, para enviar")
    f.write_bytes(F.atual(buck_ana))                    # (a bia desfaz: nada por enviar)
    conectada[0] = "cai"
    it = C.lista()["circuitos"]
    ok(len(it) == 1 and it[0]["estado"] == "igual" and it[0]["arq"] == str(f) and json.loads(arq_est.read_text())[buck_ana].get("conta") == "cai@exemplo.com",
       "sem nada por enviar, a cópia passa para a cai (a nuvem diz que está compartilhada com ela)")
    conectada[0] = "bia"
    C.lista()
    del F.comp[buck_ana]["cai"]

    # no online a sessão é de uma conta só (a credencial sem e-mail, sem separar por conta): tudo como antes
    ONLINE = nuvem_compartilhados.Compartilhados(pasta, salvos, rodadas, dados, lambda: (API_URL, CHAVE_BIA), modelo_de=lambda p: str(p))
    est = json.loads(arq_est.read_text())
    est[buck_ana].pop("conta")
    arq_est.write_text(json.dumps(est))
    it = ONLINE.lista()["circuitos"]
    ok(len(it) == 1 and it[0]["estado"] == "igual" and ONLINE.info(f)["papel"] == "editar" and "conta" not in json.loads(arq_est.read_text())[buck_ana],
       "no online (uma conta só): a lista e o editor como sempre, sem anotar conta")
    C.lista()                                           # (de volta ao PC: a bia adota a cópia de novo)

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
