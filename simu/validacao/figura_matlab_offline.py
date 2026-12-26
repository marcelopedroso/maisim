"""O pacote MATLAB do módulo Figuras (config/arquivo_mat.py e scope/figura_matlab.py), sem servidor:
- o .mat v5: o cabeçalho, e a ida e volta de vetores double (em coluna), de uma matriz, de um número, de um texto com
  acento e de um struct com vários sinais, lidos aqui por um leitor à parte (pela especificação, não pelo código que grava);
- os nomes: de qualquer texto sai um nome que o MATLAB aceita, sem repetir; um nome inválido não é gravado;
- o pacote de uma figura: o .zip com <nome>.mat e <nome>.m; os dados na janela de tempo, com todos os pontos; um struct por
  rodada comparada; o sinal de passo fino com o tempo dele; o script com um plot por curva, os rótulos, as letras, o
  tamanho, o ganho, e o exportgraphics; os parênteses e as aspas de cada linha do script fecham;
- os pedidos inválidos: sem sinais e a janela vazia."""
import io, json, re, struct, sys, tempfile, zipfile
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "config"), str(R / "scope")]
import lingua  # noqa: E402
import textos_scope  # noqa: E402,F401
import arquivo_mat  # noqa: E402
import figura  # noqa: E402
import figura_matlab  # noqa: E402
falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)


# ---- um leitor do v5 só para este teste (sem compressão, little-endian): {nome: valor}
def le_elem(b, i):
    tipo, n = struct.unpack_from("<II", b, i)
    if tipo >> 16:                                           # o formato curto
        return tipo & 0xFFFF, b[i + 4:i + 4 + (tipo >> 16)], i + 8
    return tipo, b[i + 8:i + 8 + n], i + 8 + n + (-n % 8)
def le_matriz(b):
    _, marcas, i = le_elem(b, 0); _, dims, i = le_elem(b, i); _, nome, i = le_elem(b, i)
    classe, dims = marcas[0], struct.unpack(f"<{len(dims) // 4}i", dims)
    if classe == 6:
        tipo, d, i = le_elem(b, i); assert tipo == 9
        return nome.decode(), np.frombuffer(d, "<f8").reshape(dims, order="F")
    if classe == 4:
        tipo, d, i = le_elem(b, i); assert tipo == 4
        return nome.decode(), d.decode("utf-16-le")
    if classe == 2:
        _, larg, i = le_elem(b, i); larg = struct.unpack("<i", larg)[0]
        _, ns, i = le_elem(b, i)
        campos, S = [ns[k:k + larg].split(b"\0")[0].decode() for k in range(0, len(ns), larg)], {}
        for c in campos:
            tipo, d, i = le_elem(b, i); assert tipo == 14
            S[c] = le_matriz(d)[1]
        return nome.decode(), S
    raise AssertionError(f"classe {classe}")
def le_mat(b):
    assert b[:19] == b"MATLAB 5.0 MAT-file" and b[124:128] == b"\x00\x01IM", "cabeçalho"
    i, V = 128, {}
    while i < len(b):
        assert i % 8 == 0, "alinhamento"
        tipo, d, i = le_elem(b, i); assert tipo == 14
        n, v = le_matriz(d); V[n] = v
    return V


# ---- o .mat
t = np.arange(0, 0.02, 1e-6)
v = 24 * (1 - np.exp(-t * 300))
M = np.arange(6.0).reshape(2, 3)
b = arquivo_mat.conteudo({"t": t, "M": M, "k": 3.5, "nome": "Tensão de saída", "vazio": "", "abc": "abc",
                          "S": {"t": t, "v_o": v, "i_L": list(range(5)), "dentro": {"x": 1}}})
ok(len(b) % 8 == 0 and b[:19] == b"MATLAB 5.0 MAT-file" and b[126:128] == b"IM", "o cabeçalho do v5 (128 bytes, IM)")
V = le_mat(b)
ok(V["t"].shape == (len(t), 1) and np.array_equal(V["t"][:, 0], t), "um vetor double vai e volta igual, em coluna")
ok(np.array_equal(V["M"], M), "uma matriz 2×3 volta igual (por colunas)")
ok(V["k"].shape == (1, 1) and V["k"][0, 0] == 3.5, "um número: 1×1")
ok(V["nome"] == "Tensão de saída" and V["vazio"] == "" and V["abc"] == "abc", "os textos (com acento, vazio, e o de 3 letras no formato curto)")
S = V["S"]
ok(list(S) == ["t", "v_o", "i_L", "dentro"] and np.array_equal(S["v_o"][:, 0], v) and np.array_equal(S["i_L"][:, 0], np.arange(5.0))
   and S["dentro"]["x"][0, 0] == 1, "um struct com vários sinais (e um struct dentro)")
with tempfile.TemporaryDirectory() as d:
    arquivo_mat.grava(Path(d) / "a.mat", {"x": [1, 2, 3]})
    ok(np.array_equal(le_mat((Path(d) / "a.mat").read_bytes())["x"][:, 0], [1, 2, 3]), "grava() num arquivo")
# os nomes
casos = {"v_o": "v_o", "v(R1)": "v_R1", "2a": "x2a", "_x": "x", "end": "end_", "tensão saída": "tens_o_sa_da", "": "x", "i.L": "i_L"}
ok(all(arquivo_mat.nome_valido(a) == b_ for a, b_ in casos.items()), f"nome_valido: {[arquivo_mat.nome_valido(a) for a in casos]}")
re_nome = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,62}$")
ns = arquivo_mat.nomes_validos(["i.L", "i_L", "i L", "t", "a" * 80, "a" * 81], usados=["t"])
ok(len(set(ns.values())) == 6 and "t" not in ns.values() and all(re_nome.match(n) for n in ns.values()), f"nomes_validos sem repetir: {list(ns.values())[:4]}")
for ruim in ({"2x": 1}, {"a b": 1}, {"S": {"v(1)": 1}}):
    try:
        arquivo_mat.conteudo(ruim); ok(False, f"gravou um nome inválido: {ruim}")
    except arquivo_mat.ErroMat:
        ok(True, f"nome inválido recusado: {list(ruim)[0]}")
try:
    arquivo_mat.conteudo({"x": np.zeros((2, 2, 2))}); ok(False, "gravou 3 dimensões")
except arquivo_mat.ErroMat:
    ok(True, "3 dimensões: recusado")

# ---- o pacote de uma figura
T = Path(tempfile.mkdtemp(prefix="maisim-figura-matlab-"))
car = (t * 20e3) % 1
def grava(nome, kp):
    a = T / f"scope_{nome}.npz"
    np.savez(a, meta=json.dumps({"planta": "gecko", "modelo": "exemplos/exemplo_buck.ipes"}), t=t, v_o=24 * (1 - np.exp(-t * 300 * kp)),
             i_L=10 + (car - 0.5), **{"v(R1)": car, "fino": np.repeat(car, 2)})
    return str(a)
A, B = grava("a", 1), grava("b", 2)
P = [{"sinais": [{"canal": "v_o", "cor": "#1f77b4", "ganho": 2, "desloc": -1}], "ymin": 0, "ymax": 60},
     {"sinais": [{"canal": "i_L"}, {"canal": "v(R1)", "traco": "tracejada"}, {"canal": "fino"}, {"canal": "nao_existe"}], "ylabel": "It's $i_L$"}]
def pacote(**kw):
    z, tipo = figura_matlab.pacote({"arq": A, "paineis": P, "t0": 0.010, "t1": 0.0105, "estilo": {"preset": "ieee1", "lingua": "pt", "letras": "embaixo"},
                                    "nome": "figura_buck_1", "formato": "matlab", **kw})
    zf = zipfile.ZipFile(io.BytesIO(z))
    return tipo, zf.namelist(), le_mat(zf.read(zf.namelist()[0])), zf.read(zf.namelist()[1]).decode("utf-8")
tipo, nomes, V, m = pacote()
ok(tipo == "application/zip" and nomes == ["figura_buck_1.mat", "figura_buck_1.m"], f"o .zip com o .mat e o .m: {nomes}")
sel = (t >= 0.010) & (t <= 0.0105)
ok(list(V) == ["A", "info"] and list(V["A"])[0] == "t" and np.array_equal(V["A"]["t"][:, 0], t[sel]), f"o struct A com o tempo da janela ({sel.sum()} pontos, todos)")
ok(np.array_equal(V["A"]["v_o"][:, 0], (24 * (1 - np.exp(-t * 300)))[sel]), "o sinal como foi gravado (o ganho fica no script)")
ok("v_R1" in V["A"] and "v_R1 = v(R1)" in V["info"]["sinais"], "o sinal de nome estranho com um nome do MATLAB, e o info diz qual é")
ok("t_fino" in V["A"] and len(V["A"]["t_fino"]) == len(V["A"]["fino"]) > sel.sum(), "o sinal de passo fino com o tempo dele (t_fino)")
ok("nao_existe" not in V["A"] and V["info"]["t0"][0, 0] == 0.010 and V["info"]["modelo"] == "exemplos/exemplo_buck.ipes", "o info: a janela e o circuito")
def fecha(linha):                                            # fora dos textos, os parênteses, colchetes e chaves fecham
    s = re.sub(r"'(?:[^']|'')*'", "''", linha)
    return s.count("'") % 2 == 0 and all(s.count(a) == s.count(b_) for a, b_ in ("()", "[]", "{}"))
cod = [l for l in m.splitlines() if l.strip() and not l.startswith("%")]
ok(all(fecha(l) for l in cod) and all(l.rstrip().endswith(";") for l in cod), "cada linha do script fecha os parênteses e as aspas e termina em ;")
ok(m.count("plot(ax(") == 4 and "load(fullfile(aqui, 'figura_buck_1.mat'))" in m and "tiledlayout(fig, 2, 1" in m, "um plot por curva, o load do .mat e a grade 2×1")
ok("'Position', [2 2 8.89 7.2]" in m and "'FontSize', 8" in m and "'Times New Roman'" in m, "o tamanho da coluna IEEE (8,89 cm), o corpo e a fonte")
ok("S.A.v_o * 2 + -1" in m and "S.A.t * 1000" in m and "S.A.t_fino * 1000, S.A.fino" in m and "ylim(ax(1), [0 60])" in m, "o ganho, o deslocamento, o tempo em ms e os limites")
ok("'Color', [0.1216 0.4667 0.7059]" in m and "'LineStyle', '--'" in m and "'LineWidth', 0.9" in m, "a cor, o traço e a espessura")
ok("ylabel(ax(1), '{\\itv}_{o} (V)', 'Interpreter', 'tex')" in m and "ylabel(ax(2), 'It''s $i_L$', 'Interpreter', 'latex')" in m, "os rótulos: o automático em tex, o da pessoa (com aspas e $) em latex")
ok("xlabel(ax(2), {'Tempo (ms)', '(b)'}" in m and "xlabel(ax(1), '(a)'" in m and "set(ax(1), 'XTickLabel', [])" in m, "o tempo embaixo e as letras (a), (b)")
ok(m.count("exportgraphics(fig") == 2 and "'ContentType', 'vector'" in m and "'Resolution', 600" in m and "linkaxes(ax, 'x')" in m, "o exportgraphics (PDF vetorial e PNG a 600 dpi)")
ok(m.startswith("% figura_buck_1: figura feita no MaiSim"), "o comentário do começo em português")
_, _, _, m = pacote(estilo={"preset": "ieee2", "lingua": "en", "colunas": 2, "letras": "em_cima", "legenda": "acima", "pb": True, "grade": False})
ok(m.startswith("% figura_buck_1: figure made with MaiSim") and "'Time (ms)'" in m and "tiledlayout(fig, 1, 2" in m and "title(ax(2), '(b)'" in m
   and "'northoutside'" in m and "'XGrid', 'off'" in m and "'Color', [0.0000 0.0000 0.0000]" in m, "em inglês, 2 por linha, as letras em cima, a legenda acima, preto e branco, sem grade")
# a comparação e a legenda à mão
P2 = [{"sinais": [{"canal": "v_o"}], "legenda_xy": [0.5, 0.9]}]
_, _, V, m = pacote(paineis=P2, comparar=[{"arq": B, "rotulo": "kp = 2"}], rotuloA="kp_1", nome="2 figura-é")
ok(list(V) == ["A", "B", "info"] and not np.array_equal(V["A"]["v_o"], V["B"]["v_o"]) and np.array_equal(V["A"]["t"], V["B"]["t"]), "comparar: um struct por rodada (A, B)")
ok("S.B.t * 1000, S.B.v_o" in m and "'{\\itv}_{o} (kp = 2)'" in m and "'{\\itv}_{o} (kp\\_1)'" in m and "'LineStyle', '--'" in m, "a rodada B tracejada, com o rótulo na legenda")
ok("set(lg1, 'Position', [pa(1) + 0.5 * pa(3), pa(2) + 0.9 * pa(4) - pl(4)" in m and "drawnow;" in m, "a legenda onde a pessoa pôs")
ok("load(fullfile(aqui, 'figura2_figura.mat'))" in m, "o nome dos arquivos vira um nome do MATLAB")
# a curva grande: o envelope
antes = figura_matlab.MAX_PONTOS_MAT; figura_matlab.MAX_PONTOS_MAT = 100
_, _, V, m = pacote(paineis=[{"sinais": [{"canal": "i_L"}]}])
figura_matlab.MAX_PONTOS_MAT = antes
y = (10 + (car - 0.5))[sel]
ok(len(V["A"]["i_L"]) <= 100 and V["A"]["i_L"].max() == y.max() and V["A"]["i_L"].min() == y.min() and "t_i_L" in V["A"] and "envelope" in m,
   f"uma curva grande demais vai pelo envelope ({len(V['A']['i_L'])} pontos, os mesmos extremos) e o script avisa")
# um trecho longe do zero de um Run: o eixo conta desde o começo do trecho, como na figura do MaiSim; os dados ficam como estão
def de_run(origem):
    a = T / f"scope_run_{origem or 'fim'}.npz"
    tt = np.arange(0.4, 0.42, 1e-5)
    np.savez(a, meta=json.dumps(dict({"planta": "gecko"}, **({"origem": origem} if origem else {}))), t=tt, v_o=tt)
    z, _ = figura_matlab.pacote({"arq": str(a), "paineis": [{"sinais": [{"canal": "v_o"}]}], "estilo": {"preset": "ieee1", "lingua": "en"}, "nome": "f"})
    zf = zipfile.ZipFile(io.BytesIO(z))
    return le_mat(zf.read("f.mat")), zf.read("f.m").decode("utf-8")
V, m = de_run("captura")
ok("plot(ax(1), (S.A.t - 0.4) * 1000, S.A.v_o" in m and "xlim(ax(1), [0 " in m and "'Time since t = 0.4 s (ms)'" in m and all(fecha(x) for x in m.splitlines()),
   "o trecho de um Run: o eixo conta desde o começo do trecho")
ok(V["A"]["t"][0, 0] == 0.4 and V["info"]["t_ref"][0, 0] == 0.4, "o .mat guarda o tempo como foi gravado, e o info diz de onde o eixo conta")
V, m = de_run("")
ok("plot(ax(1), S.A.t * 1000, S.A.v_o" in m and "'Time (ms)'" in m and V["info"]["t_ref"][0, 0] == 0, "a rodada com fim: o eixo de sempre")
# os pedidos inválidos
for ped, nome in (({"arq": A, "paineis": []}, "sem sinais"), ({"arq": A, "paineis": P, "t0": 1, "t1": 0}, "a janela vazia"),
                  ({"arq": A, "paineis": [{"sinais": [{"canal": "nao_existe"}]}]}, "só um sinal que não existe")):
    try:
        figura_matlab.pacote(ped); ok(False, nome)
    except figura.ErroFigura as e:
        ok(bool(str(e)), f"{nome}: {e}")
print("\nTUDO OK" if not falhas else f"\n{falhas} FALHA(S)"); sys.exit(1 if falhas else 0)
