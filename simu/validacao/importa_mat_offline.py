"""Ler arquivos .mat do MATLAB (config/arquivo_mat.py), importá-los como rodadas (scope/importa_mat.py) e o
maisim.load_mat do modo script (simu/script_api/maisim.py), sem servidor, com arquivos pequenos feitos aqui:
- o que o MaiSim grava (v5) volta igual pelo leitor: vetores, matriz, número, textos e struct com vários sinais;
- o v7 (cada variável comprimida pelo zlib) e a outra ordem de bytes (MI), montados aqui byte a byte; os tipos guardados
  menores que a classe (um double guardado em uint8), single, inteiros, lógica, complexa; cell, matriz de structs, a matriz
  vazia de um campo; um objeto (opaco) vem como NaoLido, sem derrubar a leitura;
- os erros com o código: um arquivo 7.3 (HDF5), um que não é .mat, um cortado em qualquer ponto, um zlib estragado, um
  grande demais depois de descomprimir; bytes ao acaso nunca dão outro erro que não o ErroMat;
- importar: um struct por caso (D.caso1, D.caso2) vira uma rodada por caso, com o tempo e os sinais do mesmo tamanho; as
  variáveis soltas viram uma; a matriz N×3, três sinais; o tempo herdado do grupo de cima; sem tempo conhecido, os
  candidatos, e o nome escolhido resolve; só objetos e sem sinais: a mensagem certa, nos dois idiomas;
- a figura compara a rodada importada com a do MaiSim (Vdc casa com v_dc);
- maisim.load_mat: vetores 1-D, números, texto e struct como dicionário; o 7.3 com a mensagem de salvar com -v7."""
import json, random, struct, sys, tempfile, zlib
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "config"), str(R / "scope"), str(R / "simu" / "script_api")]
import lingua  # noqa: E402
import textos_scope  # noqa: E402,F401
import arquivo_mat as am  # noqa: E402
import figura  # noqa: E402
import figura_matlab  # noqa: E402
import importa_mat  # noqa: E402
import maisim  # noqa: E402
falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)
def erro(fn, codigo):
    try:
        fn(); return False
    except am.ErroMat as e:
        return e.codigo == codigo


# ---- a ida e a volta do que o MaiSim grava
t = np.arange(0, 0.02, 1e-5)
v = 400 + 5 * np.sin(2 * np.pi * 60 * t)
M = np.arange(6.0).reshape(2, 3)
b5 = am.conteudo({"t": t, "M": M, "k": 3.5, "nome": "Tensão de saída", "vazio": "", "abc": "abc", "S": {"t": t, "Vdc": v, "d": {"x": 1}}})
V = am.le_bytes(b5)
ok(list(V) == ["t", "M", "k", "nome", "vazio", "abc", "S"] and V["t"].shape == (len(t), 1) and np.array_equal(V["t"][:, 0], t)
   and np.array_equal(V["M"], M) and V["k"][0, 0] == 3.5, "v5: vetor (N×1), matriz e número voltam iguais")
ok(V["nome"] == "Tensão de saída" and V["vazio"] == "" and V["abc"] == "abc", "v5: os textos")
ok(list(V["S"]) == ["t", "Vdc", "d"] and np.array_equal(V["S"]["Vdc"][:, 0], v) and V["S"]["d"]["x"][0, 0] == 1, "v5: o struct com vários sinais")

# ---- arquivos montados aqui, pela especificação (como o MATLAB grava)
def el(e, tipo, d, curto=True):
    if curto and 0 < len(d) <= 4:
        return (struct.pack(e + "HH", tipo, len(d)) if e == "<" else struct.pack(e + "HH", len(d), tipo)) + d.ljust(4, b"\0")
    return struct.pack(e + "II", tipo, len(d)) + d + b"\0" * (-len(d) % 8)
def mat(e, nome, classe, dims, corpo, marcas=0):
    c = el(e, 6, struct.pack(e + "II", classe | marcas, 0)) + el(e, 5, struct.pack(e + f"{len(dims)}i", *dims)) + el(e, 1, nome.encode()) + corpo
    return struct.pack(e + "II", 14, len(c)) + c
def num(e, nome, a, classe=6, tipo=9, dt="f8", marcas=0, dims=None):
    a = np.asarray(a)
    return mat(e, nome, classe, dims or (len(a), 1), el(e, tipo, a.astype(e + dt).tobytes()), marcas)
def arquivo(e, elementos, comprime=False):
    cab = b"MATLAB 5.0 MAT-file, Platform: PCWIN64, Created on: teste".ljust(116) + b"\0" * 8 + struct.pack(e + "H", 0x0100) + (b"IM" if e == "<" else b"MI")
    if comprime:
        elementos = [struct.pack(e + "II", 15, len(z)) + z for z in (zlib.compress(x) for x in elementos)]   # sem enchimento
    return cab + b"".join(elementos)
def struct_(e, nome, campos, dims=(1, 1)):
    larg = 32
    return mat(e, nome, 2, dims, el(e, 5, struct.pack(e + "i", larg)) + el(e, 1, b"".join(c.encode().ljust(larg, b"\0") for c, _ in campos * 1) if dims == (1, 1) else
                                                                      b"".join(c.encode().ljust(larg, b"\0") for c in campos[0])) +
               (b"".join(x for _, x in campos) if dims == (1, 1) else b"".join(campos[1])))
for e, nm in (("<", "IM, a do PC"), (">", "MI, a outra ordem de bytes")):
    caso = lambda k: struct_(e, "", [("t", num(e, "", t)), ("Vdc", num(e, "", v * k)), ("P_Rede", num(e, "", v * 2))])   # noqa: E731
    D = mat(e, "D", 2, (1, 1), el(e, 5, struct.pack(e + "i", 32)) + el(e, 1, b"none".ljust(32, b"\0") + b"aes".ljust(32, b"\0")) + caso(1) + caso(2))
    b7 = arquivo(e, [D, num(e, "u8", [1, 2, 250], tipo=2, dt="u1"), num(e, "f", [1.5, 2.5], classe=7, tipo=7, dt="f4"),
                     num(e, "i", [-3, 4], classe=12, tipo=5, dt="i4"), num(e, "L", [1, 0, 1], classe=9, tipo=2, dt="u1", marcas=0x0200),
                     mat(e, "z", 6, (2, 1), el(e, 9, np.array([1.0, 2.0]).astype(e + "f8").tobytes()) + el(e, 9, np.array([3.0, -4.0]).astype(e + "f8").tobytes()), 0x0800),
                     mat(e, "txt", 4, (1, 3), el(e, 4, "olá".encode("utf-16-le" if e == "<" else "utf-16-be"), curto=False)),
                     mat(e, "c", 1, (1, 2), num(e, "", [1, 2]) + mat(e, "", 4, (1, 2), el(e, 16, b"ab"))),
                     mat(e, "SA", 2, (1, 2), el(e, 5, struct.pack(e + "i", 32)) + el(e, 1, b"a".ljust(32, b"\0")) + num(e, "", [1, 2]) + struct.pack(e + "II", 14, 0)),
                     mat(e, "obj", 17, (), b"")[:0] + struct.pack(e + "II", 14, 16 + 16) + el(e, 6, struct.pack(e + "II", 17, 0)) + el(e, 1, b"obj_nome", curto=False)[:16],
                     num(e, "fim", [7, 8])], comprime=True)
    V = am.le_bytes(b7)
    ok(list(V["D"]) == ["none", "aes"] and np.array_equal(V["D"]["aes"]["Vdc"][:, 0], v * 2) and np.array_equal(V["D"]["none"]["t"][:, 0], t),
       f"v7 ({nm}): o struct de casos, cada variável comprimida")
    ok(V["u8"].dtype == np.float64 and list(V["u8"][:, 0]) == [1, 2, 250] and V["f"].dtype == np.float32 and V["i"].dtype == np.int32 and list(V["i"][:, 0]) == [-3, 4],
       f"v7 ({nm}): o double guardado em uint8, single e int32")
    ok(V["L"].dtype == bool and list(V["L"][:, 0]) == [True, False, True] and list(V["z"][:, 0]) == [1 + 3j, 2 - 4j] and V["txt"] == "olá", f"v7 ({nm}): lógica, complexa e texto")
    ok(isinstance(V["c"], list) and list(V["c"][0][:, 0]) == [1, 2] and V["c"][1] == "ab" and isinstance(V["SA"], list) and len(V["SA"]) == 2
       and V["SA"][1]["a"].shape == (0, 0), f"v7 ({nm}): cell, matriz de structs e o campo vazio")
    ok(isinstance(V["obj_nome"], am.NaoLido) and list(V["fim"][:, 0]) == [7, 8], f"v7 ({nm}): um objeto vem como NaoLido e a leitura segue")

# ---- os erros
hdf = b"MATLAB 7.3 MAT-file, Platform: PCWIN64".ljust(512, b" ") + b"\x89HDF\r\n\x1a\n" + b"\0" * 64
ok(erro(lambda: am.le_bytes(hdf), "v73") and erro(lambda: am.le_bytes(b"\x89HDF\r\n\x1a\n" + b"\0" * 600), "v73"), "um arquivo 7.3 (HDF5): o código v73")
ok(all(erro(lambda x=x: am.le_bytes(x), "nao_mat") for x in (b"", b"PK\x03\x04" + b"\0" * 200, b"x" * 500, b5[:100])), "o que não é .mat: nao_mat")
cortes = [n for n in range(128, len(b7), max(1, len(b7) // 400))]
def le_cortado(x):
    try:
        am.le_bytes(x); return "leu"
    except am.ErroMat as e_:
        return e_.codigo
res = {le_cortado(b7[:n]) for n in cortes} | {le_cortado(b5[:n]) for n in range(129, len(b5), 997)}
ok(res <= {"corrompido", "leu"} and "corrompido" in res, f"um arquivo cortado em qualquer ponto: corrompido (ou o que deu para ler), nunca outro erro ({sorted(res)})")
estragado = bytearray(b7); estragado[200:260] = bytes(60)
ok(le_cortado(bytes(estragado)) == "corrompido", "o zlib estragado: corrompido")
ok(erro(lambda: am.le_bytes(b7, max_lido=1000), "grande"), "grande demais depois de descomprimir: grande")
rnd, outros = random.Random(7), 0
for _ in range(600):
    x = bytearray(b5[:3000] if rnd.random() < 0.5 else arquivo("<", [D, num("<", "a", [1, 2, 3])]))
    for _ in range(rnd.randint(1, 12)):
        x[rnd.randrange(120, len(x))] = rnd.randrange(256)
    try:
        am.le_bytes(bytes(x), max_lido=1 << 24)
    except am.ErroMat:
        pass
    except Exception as e_:                                   # noqa: BLE001
        outros += 1; print("   ", type(e_).__name__, e_)
ok(outros == 0, "600 arquivos com bytes trocados ao acaso: só ErroMat (ou leu)")

# ---- importar como rodadas
T = Path(tempfile.mkdtemp(prefix="maisim-importa-mat-"))
def le_npz(a):
    d = np.load(a, allow_pickle=False)
    return json.loads(str(d["meta"])), {k: d[k] for k in d.files if k != "meta"}
feitos = importa_mat.importa(b7, "C:\\dados\\Dados Figuras.mat", T)
metas = [le_npz(a) for a in feitos]
ok(len(feitos) == 2 and [m["rotulo"] for m, _ in metas] == ["D.none", "D.aes"] and all(a.name.startswith("scope_") and a.parent.parent == T for a in feitos),
   f"um struct por caso: uma rodada por caso ({[a.name for a in feitos]})")
# a pasta das rodadas atrás de um link simbólico (ou num nome curto do Windows): os arquivos vêm sob a pasta PEDIDA, não
# sob o caminho real dela, que é o nome que a lista do Scope dá à rodada
try:
    real = Path(tempfile.mkdtemp(prefix="maisim-importa-real-")); elo = real.parent / (real.name + "-link")
    elo.symlink_to(real, target_is_directory=True)
except (OSError, NotImplementedError):
    elo = None; print("  (sem link simbólico aqui: pulado)")
if elo is not None:
    pelo_link = importa_mat.importa(b7, "Dados Figuras.mat", elo)
    ok(len(pelo_link) == 2 and all(a.parent.parent == elo and a.is_file() and (real / a.parent.name / a.name).is_file() for a in pelo_link),
       "a pasta das rodadas atrás de um link: os arquivos devolvidos ficam sob a pasta pedida")
    try:
        importa_mat._pasta_nova(elo, "x/../../fora"); saiu = False
    except importa_mat.ErroImporta:
        saiu = True
    ok(saiu, "atrás de um link, a pasta que sairia das rodadas continua recusada")
    elo.unlink()
m, d = metas[1]
ok(m["planta"] == "matlab" and m["arquivo"] == "Dados Figuras.mat" and set(d) == {"t", "Vdc", "P_Rede"} and np.array_equal(d["Vdc"], v * 2)
   and d["t"].ndim == 1 and abs(m["dt"] - 1e-5) < 1e-12 and [s["canal"] for s in m["sinais"]] == ["Vdc", "P_Rede"], "a rodada: a planta matlab, o arquivo de origem, o tempo e os sinais")
solto = am.conteudo({"Time": t, "Vdc": v, "abc": np.column_stack([v, v + 1, v + 2]), "curto": [1, 2, 3], "k": 2.0, "nome": "x", "meta": v})
feitos = importa_mat.importa(solto, "solto.mat", T)
m, d = le_npz(feitos[0])
ok(len(feitos) == 1 and m["rotulo"] == "solto" and set(d) == {"t", "Vdc", "abc_1", "abc_2", "abc_3", "meta_"} and np.array_equal(d["abc_3"], v + 2),
   f"as variáveis soltas: uma rodada; o tempo Time, a matriz N×3 em três sinais, o que não tem o tamanho fica fora ({sorted(d)})")
herda = am.conteudo({"R": {"t": t, "caso1": {"Vdc": v}, "caso2": {"Vdc": v * 2, "outro": [1, 2]}}})
ok([le_npz(a)[0]["rotulo"] for a in importa_mat.importa(herda, "h.mat", T)] == ["R.caso1", "R.caso2"], "o tempo do grupo de cima serve aos de dentro")
sem = am.conteudo({"x": t, "y": v, "S": {"tt": t * 2, "w": v}})
try:
    importa_mat.importa(sem, "sem.mat", T); ok(False, "sem tempo conhecido")
except importa_mat.ErroImporta as e_:
    ok(e_.candidatos == ["tt", "x"] and "t, time" in str(e_), f"sem tempo conhecido: os candidatos {e_.candidatos} ({e_})")
feitos = importa_mat.importa(sem, "sem.mat", T, tempo="x")
ok(len(feitos) == 2 and set(le_npz(feitos[0])[1]) == {"t", "y"} and set(le_npz(feitos[1])[1]) == {"t", "tt", "w"}, "com o tempo escolhido (x), importa")
def msg(dados, lg="pt"):
    with lingua.com(lg):
        try:
            importa_mat.importa(dados, "a.mat", T); return ""
        except importa_mat.ErroImporta as e_:
            return str(e_)
so_obj = arquivo("<", [struct.pack("<II", 14, 32) + el("<", 6, struct.pack("<II", 17, 0)) + el("<", 1, b"logsout1", curto=False)[:16]])
ok("timeseries" in msg(so_obj) and "only has MATLAB objects" in msg(so_obj, "en"), f"só objetos: {msg(so_obj)[:60]}…")
ok("não tem sinais" in msg(am.conteudo({"k": 1.0, "s": "x"})) and "no signals" in msg(am.conteudo({"k": 1.0}), "en"), "sem sinais: a mensagem nos dois idiomas")
ok("-v7" in msg(hdf) and "7.3" in msg(hdf) and "save it again" in msg(hdf, "en"), f"o 7.3: {msg(hdf)[:70]}…")
ok("não é um .mat" in msg(b"qualquer coisa" * 30) and "estragado" in msg(b7[:len(b7) // 2]) and "damaged" in msg(b7[:len(b7) // 2], "en"), "o que não é .mat e o cortado: mensagens legíveis")

# ---- a figura compara a rodada importada com a do MaiSim (Vdc ↔ v_dc)
try:
    import matplotlib  # noqa: F401
    tem_mpl = True
except ImportError:
    tem_mpl = False
a = T / "scope_maisim.npz"
np.savez(a, meta=json.dumps({"planta": "gecko-maisim"}), t=t, v_dc=v + 1, i_L=v * 0)
imp = importa_mat.importa(b7, "d.mat", T)[1]
ped = {"arq": str(a), "comparar": [{"arq": str(imp), "rotulo": "Simulink"}], "paineis": [{"sinais": [{"canal": "v_dc"}]}], "estilo": {"preset": "ieee1"}}
casados = figura.casa_nomes(figura.le_rodada(a)[0], figura.le_rodada(imp)[0])
ok("v_dc" in casados and np.array_equal(casados["v_dc"][1], v * 2) and "i_L" not in casados and "Vdc" in casados, "casa_nomes: Vdc da importada casa com v_dc")
if tem_mpl:
    svg = figura.figura({**ped, "formato": "svg"})[0]
    ok(svg.count(b'id="line2d_') > 0 and len(svg) > 5000, "a figura com a rodada do MaiSim e a importada")
z = figura_matlab.pacote({**ped, "formato": "matlab", "nome": "cmp"})[0]
import io, zipfile  # noqa: E402
zf = zipfile.ZipFile(io.BytesIO(z)); Vp = am.le_bytes(zf.read("cmp.mat")); script = zf.read("cmp.m").decode()
ok(list(Vp) == ["A", "B", "info"] and np.array_equal(Vp["B"]["v_dc"][:, 0], v * 2) and "S.B.v_dc" in script and "(Simulink)" in script,
   "o pacote MATLAB dessa figura, lido de volta pelo leitor: A do MaiSim, B a importada")

# ---- maisim.load_mat (o modo script)
arq = T / "r.mat"; arq.write_bytes(b7)
d = maisim.load_mat(arq)
ok(d["D"]["aes"]["Vdc"].shape == (len(t),) and np.array_equal(d["D"]["aes"]["Vdc"], v * 2) and d["txt"] == "olá" and d["c"][1] == "ab", "load_mat: o struct como dicionário, os vetores 1-D")
am.grava(T / "k.mat", {"k": 2.5, "M": M, "S": {"n": 3}})
d = maisim.load_mat(str(T / "k.mat"))
ok(d["k"] == 2.5 and isinstance(d["k"], float) and d["M"].shape == (2, 3) and d["S"]["n"] == 3, "load_mat: um número vira número, a matriz fica 2-D")
(T / "h.mat").write_bytes(hdf)
try:
    maisim.load_mat(T / "h.mat"); ok(False, "load_mat no 7.3")
except ValueError as e_:
    ok("maisim.load_mat:" in str(e_) and "-v7" in str(e_), f"load_mat no 7.3: {str(e_)[:70]}…")
ok("load_mat" in maisim.__all__, "load_mat na API do maisim")
# ---- o texto fora do ASCII, como o MATLAB o grava (miUTF16 = 17, miUTF32 = 18, miUTF8 = 16), e o tipo que não se conhece
for e, nm in (("<", "IM"), (">", "MI")):
    c16, c32 = ("utf-16-le", "utf-32-le") if e == "<" else ("utf-16-be", "utf-32-be")
    fora = "a\U0001D49Cb"                                    # um caractere fora do BMP: duas unidades UTF-16 (o char do MATLAB)
    tres = ["one  ", "two  ", "three"]                       # 3×5, guardado por colunas
    col = "".join(tres[k][j] for j in range(5) for k in range(3))
    acento = ["tensão", "saídas"]                            # 2×6 em UTF-8: as dimensões contam caracteres, não bytes
    col_ac = "".join(acento[k][j] for j in range(6) for k in range(2))
    b = arquivo(e, [num(e, "t", t), num(e, "v", v),
                    mat(e, "rotulo", 4, (1, 6), el(e, 17, "tensão".encode(c16), curto=False)),
                    mat(e, "fora", 4, (1, 4), el(e, 17, fora.encode(c16), curto=False)),
                    mat(e, "u32", 4, (1, 6), el(e, 18, "tensão".encode(c32), curto=False)),
                    mat(e, "linhas8", 4, (3, 5), el(e, 16, col.encode("utf-8"), curto=False)),
                    mat(e, "linhas16", 4, (3, 5), el(e, 17, col.encode(c16), curto=False)),
                    mat(e, "acentos8", 4, (2, 6), el(e, 16, col_ac.encode("utf-8"), curto=False)),
                    mat(e, "uma8", 4, (1, 6), el(e, 16, "tensão".encode("utf-8"), curto=False)),
                    mat(e, "estranho", 6, (2, 1), el(e, 99, b"\0" * 16)),
                    mat(e, "txt_estranho", 4, (1, 2), el(e, 99, b"\0" * 8)),
                    struct_(e, "S", [("t", num(e, "", t)), ("x", num(e, "", v)), ("ruim", mat(e, "", 6, (1, 1), el(e, 99, b"\0" * 8)))]),
                    num(e, "depois", [7.0])], comprime=(e == ">"))
    try:
        V = am.le_bytes(b)
    except am.ErroMat as e_:
        V = {}; ok(False, f"{nm}: o arquivo com texto fora do ASCII é lido: {e_}")
    ok(V.get("rotulo") == "tensão" and V.get("u32") == "tensão" and V.get("uma8") == "tensão", f"{nm}: o texto com acento em miUTF16, miUTF32 e miUTF8: {V.get('rotulo')!r}")
    ok(V.get("fora") == fora, f"{nm}: um caractere fora do BMP em miUTF16 (as dimensões contam as duas unidades): {V.get('fora')!r}")
    ok(V.get("linhas8") == tres and V.get("linhas16") == tres, f"{nm}: o texto de várias linhas (por colunas) em miUTF8 e em miUTF16: {V.get('linhas8')}")
    ok(V.get("acentos8") == acento, f"{nm}: várias linhas com acento em miUTF8 (caracteres, não bytes): {V.get('acentos8')}")
    ok(isinstance(V.get("estranho"), am.NaoLido) and isinstance(V.get("txt_estranho"), am.NaoLido) and isinstance((V.get("S") or {}).get("ruim"), am.NaoLido),
       f"{nm}: os valores num tipo desconhecido tiram só aquela variável (ou aquele campo): {V.get('estranho')}")
    ok(np.array_equal(V.get("v", np.zeros(0)).ravel(), v) and np.array_equal(V["S"]["x"].ravel(), v) and V["depois"][0, 0] == 7, f"{nm}: e o resto do arquivo é lido, antes e depois")
    try:
        fs = importa_mat.importa(b, "texto.mat", T)
    except importa_mat.ErroImporta as e_:
        fs = []; ok(False, f"{nm}: o arquivo com texto fora do ASCII importa: {e_}")
    ok(len(fs) == 2 and all({"t"} < set(le_npz(f)[1]) for f in fs), f"{nm}: e o arquivo importa (os sinais numéricos; os textos e o que não se lê ficam de fora): {len(fs)} rodadas")
# o nome do arquivo vem da pessoa: nada dele sai da pasta das rodadas (py/path-injection)
T2 = Path(tempfile.mkdtemp(prefix="maisim-importa-caminho-")) / "rodadas"; T2.mkdir()
for ruim in ("../../x.mat", "C:\\x.mat", "..", "/etc/x.mat", "..\\..\\x.mat", "a/../../b.mat"):
    fs = importa_mat.importa(solto, ruim, T2)
    ok(bool(fs) and all(f.is_file() and T2.resolve() in f.resolve().parents for f in fs), f"o nome {ruim!r}: a rodada fica dentro da pasta ({fs[0].parent.name[18:]})")
ok(sorted(p.name for p in T2.parent.iterdir()) == ["rodadas"], "nada gravado fora da pasta das rodadas")
for ruim in ("x/../../../fora", "x/../../fora", "x/../.."):           # sem a limpeza do nome (a 1ª tranca), o caminho conferido segura
    try:
        importa_mat._pasta_nova(T2, ruim); ok(False, f"o caminho conferido: {ruim!r}")
    except importa_mat.ErroImporta as e_:
        ok(bool(str(e_)), f"um nome que sairia da pasta ({ruim!r}) é recusado: {e_}")
ok(importa_mat._pasta_nova(T2, "certo").parent == T2, "e o nome certo passa, na pasta como foi pedida")
print("\nTUDO OK" if not falhas else f"\n{falhas} FALHA(S)"); sys.exit(1 if falhas else 0)
