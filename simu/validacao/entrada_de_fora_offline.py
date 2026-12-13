"""O que entra de fora no desktop (simu/msd.py, ipes.py, nuvem.py, nuvem_compartilhados.py, conta.py), sem servidor e sem o
maisim.io: o nome de um circuito e a pasta de uma rodada são exatos (sem quebra de linha no fim), o id de um compartilhado
também; um circuito com nome reservado do Windows (con, nul, com1…) não vira arquivo ao instalar um .msd (o erro nos dois
idiomas); um .ipes comprimido que se abre além do teto para no teto (o erro nos dois idiomas), um normal abre como sempre,
a leitura vai aos pedaços (sem reservar o teto inteiro a cada vez) e um cortado continua dando erro (também ao exportar);
na sincronização, um circuito que não se empacota é uma falha só dele (os outros seguem; num compartilhado, a marca não fica
"enviando"); a lista da nuvem só traz nomes válidos e o painel do desktop mostra os outros à parte; e os pedidos à nuvem e à
conta não seguem um redirecionamento (a chave do aparelho não vai a outro endereço: o redirecionamento vira erro)."""
import gzip
import hashlib
import io
import json
import shutil
import sys
import tempfile
import threading
import tracemalloc
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "simu"))
sys.path.insert(0, str(RAIZ / "config"))
import conta  # noqa: E402
import ipes  # noqa: E402
import lingua  # noqa: E402
import msd  # noqa: E402
import nuvem  # noqa: E402
import nuvem_compartilhados  # noqa: E402
import nuvem_desktop  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


tmp = Path(tempfile.mkdtemp(prefix="entrada_de_fora_"))
try:
    # ---- nomes exatos
    ok(msd.NOME.match("buck_1") and not msd.NOME.match("buck\n") and not msd.NOME.match(""), "msd.NOME: exato (sem quebra de linha no fim)")
    ok(msd.PASTA.match("2026-01-01_120000_buck") and not msd.PASTA.match("rodada\n"), "msd.PASTA: exata (sem quebra de linha no fim)")
    ok(nuvem_compartilhados.ID.match("a" * 32) and not nuvem_compartilhados.ID.match("a" * 32 + "\n"), "id de compartilhado: exato")

    def pacote(nome, ipes_b=b"<ipes>\n"):
        arqs = {f"circuito/{nome}.ipes": ipes_b}
        m = {"formato": msd.FORMATO, "versao": 1, "circuito": nome, "rodadas": [],
             "arquivos": [{"caminho": k, "tamanho": len(b), "sha256": hashlib.sha256(b).hexdigest()} for k, b in arqs.items()]}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("manifest.json", json.dumps(m))
            for k, b in arqs.items():
                z.writestr(k, b)
        return buf.getvalue()

    def instala(dados, nome=None, salvos="salvos"):
        try:
            return msd.instala(dados, tmp / salvos, tmp / "rodadas", nome=nome)
        except ValueError as e:
            return e

    r = instala(pacote("buck\n"))
    ok(isinstance(r, ValueError), f"um .msd com nome terminado em quebra de linha: recusado ({r})")
    for nome in ("con", "NUL", "Com1", "lpt9"):
        r = instala(pacote(nome))
        ok(isinstance(r, ValueError) and not (tmp / "salvos" / f"{nome}.ipes").exists(), f"nome reservado do Windows {nome}: recusado ({r})")
    r = instala(pacote("buck"), nome="aux")
    ok(isinstance(r, ValueError), f"renomear para um nome reservado (aux): recusado ({r})")
    r_pt = instala(pacote("prn"), salvos="salvos_pt")     # cada idioma numa pasta vazia: o erro só pode ser o do nome
    with lingua.com("en"):
        r_en = instala(pacote("prn"), salvos="salvos_en")
        esperado_en = lingua.tr("msd.nome_reservado", nome="prn")
    ok(isinstance(r_pt, ValueError) and isinstance(r_en, ValueError) and str(r_pt) == lingua.tr("msd.nome_reservado", nome="prn")
       and str(r_en) == esperado_en and str(r_pt) != str(r_en), f"o erro do nome reservado nos dois idiomas ({r_pt} / {r_en})")
    r = instala(pacote("console"))
    ok(isinstance(r, dict) and (tmp / "salvos" / "console.ipes").is_file(), "um nome comum que começa como um reservado (console): instala")

    # ---- o .ipes comprimido: teto ao abrir
    normal = (tmp / "normal.ipes")
    ex = (RAIZ / "exemplos" / "exemplo_buck.ipes").read_bytes()   # um exemplo como o Gecko grava (já comprimido)
    normal.write_bytes(ex)
    txt = ipes._texto(normal)
    ok(ex[:2] == b"\x1f\x8b" and "<Verbindung>" in txt and "<Element" in txt and txt == gzip.decompress(ex).decode("utf-8", "replace"),
       "um .ipes comprimido normal abre (o mesmo texto do gzip.decompress)")
    tracemalloc.start()
    for _ in range(3):
        ipes.descomprime(gzip.compress(b"<Element>\n" * 200_000))
    pico = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    ok(pico < 32 * 2**20, f"a leitura vai aos pedaços: um .ipes de 2 MB não reserva o teto ({pico / 2**20:.1f} MB no pico)")
    bomba = tmp / "grande.ipes"
    z, bloco, n = zlib.compressobj(1, zlib.DEFLATED, 31), bytes(1 << 20), ipes.MAX_IPES // (1 << 20) + 1
    with open(bomba, "wb") as f:
        for _ in range(n):
            f.write(z.compress(bloco))
        f.write(z.flush())
    try:
        ipes._texto(bomba)
        ok(False, "um .ipes que se abre além do teto: deveria recusar")
    except ValueError as e:
        ok(isinstance(e, ipes.IpesGrande), f"um .ipes que se abre além do teto: recusado ({e})")
    try:
        msd.monta("grande", bomba.read_bytes())
        ok(False, "exportar um .ipes que se abre além do teto: deveria recusar")
    except ValueError as e:
        ok(True, f"exportar um .ipes que se abre além do teto: recusado ({e})")
    pt = str(ipes.IpesGrande(ipes.MAX_IPES))
    with lingua.com("en"):
        en = str(ipes.IpesGrande(ipes.MAX_IPES))
    ok(pt != en and "MB" in pt and "MB" in en, f"o erro do teto nos dois idiomas ({pt} / {en})")
    try:
        ipes.descomprime(gzip.compress(b"x" * 1000)[:-8])
        ok(False, "um gzip cortado: deveria dar o erro de sempre")
    except EOFError:
        ok(True, "um gzip cortado: o EOFError de sempre (a leitura espera o Gecko terminar de gravar)")
    try:
        msd.monta("buck", ex[: len(ex) // 2])
        ok(False, "exportar um .ipes cortado: deveria dar erro (não empacotar meio circuito)")
    except EOFError:
        ok(True, "exportar um .ipes cortado: o EOFError de sempre (meio circuito não vai num .msd)")
    ok(isinstance(msd.monta("cru", b"<ipes sem gzip>\n")[0], bytes), "exportar um .ipes sem compressão: como sempre")

    # ---- a sincronização: um circuito que não se empacota é uma falha só dele (com um teto pequeno, para ir rápido)
    teto, ipes.MAX_IPES = ipes.MAX_IPES, 2**20
    grande_b = gzip.compress(bytes(2 * 2**20))
    s3 = tmp / "salvos3"
    s3.mkdir()
    (s3 / "a_grande.ipes").write_bytes(grande_b)
    (s3 / "b_normal.ipes").write_bytes(ex)
    enviados = []

    def pede_falso(metodo, caminho, corpo=None, *a, **k):
        if metodo == "GET":
            return {"circuitos": []}
        enviados.append((metodo, caminho))
        return {"id": "f" * 32, "versao": 1, "sha": "x"}

    nv = nuvem.Nuvem(s3, tmp / "rodadas", tmp / "dados3")
    nv.api, nv.chave, nv._pede = "http://nuvem.invalid", "chave-de-teste", pede_falso
    try:
        r = nv.sincroniza()
        f = {x["nome"]: x["erro"] for x in r["falhas"]}
        ok(f == {"a_grande": "msd_invalido"} and enviados == [("POST", "/circuitos")] and nv.marcas.get("a_grande") == "erro",
           f"sincronizar: o circuito grande demais falha sozinho e o outro sobe ({f}, {enviados})")
    except Exception as e:  # noqa: BLE001
        ok(False, f"sincronizar: um circuito grande demais derrubou tudo ({type(e).__name__}: {e})")
    comp = nuvem_compartilhados.Compartilhados(tmp / "comp", s3, tmp / "rodadas", tmp / "dados3", lambda: ("http://nuvem.invalid", "k"))
    cid = "c" * 32
    comp._estado = lambda: {cid: {"nome": "a_grande", "sha": "outro", "base": 1, "papel": "editar"}}
    comp._local = lambda c, n: {".ipes": grande_b}
    comp._pede = pede_falso
    try:
        comp.envia(cid)
        ok(False, "compartilhado grande demais: deveria falhar")
    except nuvem.ErroNuvem as e:
        ok(e.codigo == "msd_invalido" and comp.marcas.get(cid) == "erro",
           f"compartilhado grande demais: ErroNuvem e a marca não fica 'enviando' ({e.codigo}, {comp.marcas.get(cid)})")
    except Exception as e:  # noqa: BLE001
        ok(False, f"compartilhado grande demais: levantou {type(e).__name__} e a marca ficou {comp.marcas.get(cid)}")
    ipes.MAX_IPES = teto

    # ---- a nuvem e a conta: um redirecionamento vira erro e a chave não sai
    vistos = []

    class Outro(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            vistos.append(self.headers.get("Authorization"))
            self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
        do_POST = do_GET

    outro = ThreadingHTTPServer(("127.0.0.1", 0), Outro)
    threading.Thread(target=outro.serve_forever, daemon=True).start()
    OUTRO = f"http://127.0.0.1:{outro.server_address[1]}"
    LISTA = [{"id": "a" * 32, "nome": "buck", "versao": 1, "sha": ""}, {"id": "b" * 32, "nome": "con", "versao": 1, "sha": ""},
             {"id": "c" * 32, "nome": "x\n", "versao": 1, "sha": ""}, {"id": "d" * 32, "nome": "../x", "versao": 1, "sha": ""},
             {"id": "e" * 32, "nome": 3, "versao": 1, "sha": ""}, "linha"]

    class Api(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.startswith("/circuitos"):
                b = json.dumps({"circuitos": LISTA}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
                return
            self.send_response(302); self.send_header("Location", OUTRO + "/x"); self.send_header("Content-Length", "0"); self.end_headers()
        do_POST = do_GET

    api = ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=api.serve_forever, daemon=True).start()
    API = f"http://127.0.0.1:{api.server_address[1]}"
    try:
        nuvem.pede(API, "chave-de-teste", "GET", "/redireciona")
        ok(False, "nuvem: um redirecionamento deveria dar erro")
    except nuvem.ErroNuvem as e:
        ok(e.codigo == "http_302", f"nuvem: um redirecionamento vira erro ({e.codigo})")
    ok(vistos == [], f"nuvem: a chave não foi ao outro endereço ({vistos})")
    c = conta.Conta(tmp / "dados", endereco=API + "/sem")
    try:
        c._pede("GET", "/eu", chave="chave-de-teste")
        ok(False, "conta: um redirecionamento deveria dar erro")
    except conta.ErroConta as e:
        ok(e.codigo == "http_302", f"conta: um redirecionamento vira erro ({e.codigo})")
    ok(vistos == [], f"conta: a chave não foi ao outro endereço ({vistos})")
    n = nuvem.Nuvem(tmp / "salvos2", tmp / "rodadas", tmp / "dados")
    n.api, n.chave = API, "chave-de-teste"
    ok([x["nome"] for x in n._lista()] == ["buck"], f"a lista da nuvem: só nomes válidos e não reservados ({[x['nome'] for x in n._lista()]})")
    ok(nuvem.RESERVADOS == msd.RESERVADOS and "nul" in nuvem.RESERVADOS, "os nomes reservados: um lugar só (msd)")
    nd = nuvem_desktop.NuvemDesktop(tmp / "salvos4", tmp / "rodadas", tmp / "dados4")
    nd.usa(API, "chave-de-teste")
    sit = nd.situacao()
    ok([x["nome"] for x in sit["circuitos"]] == ["buck"] and sit["fora"] == ["con", "x\n", "../x", "3"],
       f"o painel da nuvem: só os nomes válidos viram linha; os outros vêm à parte ({[x['nome'] for x in sit['circuitos']]}, {sit['fora']})")
    api.shutdown(); outro.shutdown()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
raise SystemExit(1 if falhas else 0)
