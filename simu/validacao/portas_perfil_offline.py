"""Nenhum teste tem a porta, a tela ou a pasta da instância de teste escrita no código (sem servidor). Elas vêm do perfil
de teste (config/teste.env), pelo _servidor.py (PORTA_*, *_URL, PASTA_*, PERFIL) ou pelo tela/_servidor.js: escritas no
código, um config/teste.env trocado (uma 2ª instância, ao lado da 7200 de outra sessão) não as muda, e o teste vai à
instância de outra sessão (23/12/2026: descartou o circuito do editor dela e criou conversas de mentira).
Confere os .py, os .js e os .sh de simu/validacao (com tela/ e site_video/), fora os comentários e as docstrings: as
portas 7200–7211, a tela ":72" e as pastas .cache/maisim_*teste (a da instância de teste e a ~/.cache/maisim_fila_teste
que o sobe_fila.sh teve fixa). Uma linha que precisa mesmo do número (um dado que não é a porta da instância de teste)
leva, num comentário, "fixo de propósito".
Os testes que sobem um MaiSim à parte pelo lançador também tiram as portas e a tela do perfil, pelo a_parte do
_servidor.py: a guarda reprova as que eles tiveram fixas (7300–7306 e :73, 7400–7406 e :74, 7480–7486 e :84; a 7400 com a
:74 é a do MaiSim de teste do mantenedor) e os blocos de agora escritos no código (7220–7246, :722–:724), e confere a regra
num perfil de outra base (7600, :76): cada teste no seu bloco e na sua tela, longe da instância de teste dos dois perfis.
A instância isolada do scope ao vivo (sobe_fila.sh) guarda os registros na pasta que o pasta_fila do _servidor.py dá
(fila/ na pasta do perfil): a guarda confere que o sobe_fila.sh a pede e que os dois perfis não caem na mesma pasta.
O desce_teste.sh derruba também a instância isolada (só o pagina.py e o scope/servidor.py desta raiz) e só apaga a
pasta do perfil se o pasta_de_teste do _servidor.py deixar (~/.cache/maisim_teste ou ~/.cache/maisim_teste_<letras e
números>, escritas assim): a guarda apaga de verdade, numa pasta pessoal de mentira, e confere que só essas duas somem.
    python3 portas_perfil_offline.py [pasta]   (padrão: esta)"""
import io, os, re, sys, tempfile, tokenize
from pathlib import Path

PASTA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
# 7200–7211 (o perfil de teste e a instância isolada); as instâncias à parte: 7220–7246 (os blocos do a_parte) e as fixas
# de antes, 7300–7306, 7400–7406 e 7480–7486
PORTA = re.compile(r"(?<![\w.])(?:72(?:0\d|1[01]|[2-4][0-6])|730[0-6]|74(?:0[0-6]|8[0-6]))(?![\d])")
TELA = re.compile(r"(?<![\w.]):(?:72[2-4]?|7[34]|84)(?!\d)")            # a tela virtual :72; as das instâncias à parte
CACHE = re.compile(r"\.cache\W{0,6}maisim_\w*teste")       # ~/.cache/maisim_teste, ".cache" / "maisim_teste", maisim_fila_teste…
MARCA = "fixo de propósito"
falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)


def achados(texto):
    return [nome for r, nome in ((PORTA, "a porta"), (TELA, "a tela"), (CACHE, "a pasta")) if r.search(texto)]


def py(fonte):
    """(linha, texto do código) sem os comentários e as docstrings (as strings soltas num comando só)."""
    toks = list(tokenize.generate_tokens(io.StringIO(fonte).readline))
    out, antes = [], tokenize.NEWLINE
    for i, t in enumerate(toks):
        if t.type in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER):
            if t.type not in (tokenize.COMMENT, tokenize.NL):
                antes = t.type
            continue
        if t.type == tokenize.STRING and antes in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
            depois = next((u.type for u in toks[i + 1:] if u.type not in (tokenize.COMMENT, tokenize.NL)), tokenize.NEWLINE)
            if depois in (tokenize.NEWLINE, tokenize.ENDMARKER):      # uma docstring (ou uma string solta): não é código
                antes = t.type
                continue
        for k, parte in enumerate(t.string.split("\n")):
            out.append((t.start[0] + k, parte))
        antes = t.type
    return out


def sh(fonte):
    """(linha, texto do código) sem os comentários # (o # que começa uma palavra, fora das aspas; o $# e o ${#…} ficam)."""
    out, buf, n, i, q = [], [], 1, 0, None
    while i < len(fonte):
        c = fonte[i]
        if q:
            buf.append(c)
            if c == "\\" and q == '"' and fonte[i + 1:i + 2] not in ("", "\n"):
                buf.append(fonte[i + 1]); i += 1
            elif c == q:
                q = None
        elif c == "\\" and fonte[i + 1:i + 2] not in ("", "\n"):
            buf += [c, fonte[i + 1]]; i += 2
            continue
        elif c in "\"'":
            q = c; buf.append(c)
        elif c == "#" and (not buf or buf[-1] in " \t;|&()"):
            while i < len(fonte) and fonte[i] != "\n":
                i += 1
            continue
        else:
            buf.append(c)
        if c == "\n":
            out.append((n, "".join(buf))); buf = []; n += 1
        i += 1
    out.append((n, "".join(buf)))
    return out


def js(fonte):
    """(linha, texto do código) sem os comentários // e /* */ (as strings e os templates ficam)."""
    out, buf, n, i, q = [], [], 1, 0, None
    while i < len(fonte):
        c = fonte[i]
        if q:
            buf.append(c)
            if c == "\\" and i + 1 < len(fonte):
                buf.append(fonte[i + 1]); i += 1
            elif c == q:
                q = None
        elif c in "\"'`":
            q = c; buf.append(c)
        elif fonte.startswith("//", i):
            while i < len(fonte) and fonte[i] != "\n":
                i += 1
            continue
        elif fonte.startswith("/*", i):
            fim = fonte.find("*/", i + 2); fim = len(fonte) if fim < 0 else fim + 2
            n += fonte.count("\n", i, fim); i = fim
            continue
        else:
            buf.append(c)
        if c == "\n":
            out.append((n, "".join(buf))); buf = []; n += 1
        i += 1
    out.append((n, "".join(buf)))
    return out


arqs = sorted(p for g in ("*.py", "*/*.py", "*/*.js", "*.sh", "*/*.sh") for p in PASTA.glob(g)
              if p.name != Path(__file__).name and "node_modules" not in p.parts)
vistos = 0
for arq in arqs:
    fonte = arq.read_text(encoding="utf-8")
    linhas = fonte.split("\n")
    try:
        partes = {".py": py, ".sh": sh}.get(arq.suffix, js)(fonte)
    except (tokenize.TokenError, SyntaxError, IndentationError) as e:
        ok(False, f"{arq.relative_to(PASTA)}: não consegui ler ({e})"); continue
    vistos += 1
    por_linha = {}
    for n, texto in partes:
        por_linha.setdefault(n, []).append(texto)
    for n, textos in sorted(por_linha.items()):
        a = achados(" ".join(textos))
        if a and MARCA not in linhas[n - 1]:
            ok(False, f"{arq.relative_to(PASTA)}:{n}: {' e '.join(a)} da instância de teste (ou de uma à parte) no código; use o _servidor (PORTA_*, *_URL, PASTA_*, PERFIL, a_parte, pasta_fila) — {linhas[n - 1].strip()[:160]}")
ok(vistos > 100 and not falhas, f"nenhuma porta, tela ou pasta da instância de teste escrita no código ({vistos} arquivos)")

# a regra das instâncias à parte, no perfil de teste (7200, :72) e num de outra base (7600, :76): cada teste no seu bloco
# de sete portas e na sua tela, longe da instância de teste e da isolada dos dois perfis (base…base+11), do MaiSim de uso
# (7100–7106, :71), das instâncias que ficam no ar na máquina (7400–7406 e :74, 7900–7906 e :79) e dos blocos de antes
# (7300–7306 e :73, 7480–7486 e :84: o mesmo teste, numa worktree de antes)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _servidor  # noqa: E402
fora = {*range(7100, 7107), *range(7300, 7307), *range(7400, 7407), *range(7480, 7487), *range(7900, 7907)}
telas_fora = {":71", ":73", ":74", ":79", ":84"}
blocos = {}
for base in (7200, 7600):
    perfil = {"MAISIM_PORTA_PAGINA": str(base), "MAISIM_TELA_X": f":{base // 100}"}
    fora |= set(range(base, base + 12)); telas_fora.add(perfil["MAISIM_TELA_X"])
    blocos.update({(base, t): _servidor.a_parte(t, perfil) for t in _servidor.A_PARTE})
portas = [p for b, _ in blocos.values() for p in range(b, b + 7)]
telas = [t for _, t in blocos.values()]
ok(not fora & set(portas) and len(set(portas)) == len(portas) and not telas_fora & set(telas) and len(set(telas)) == len(telas),
   "cada instância à parte no seu bloco e na sua tela, nos dois perfis: " + ", ".join(f"{t} {b}–{b + 6} {tl}" for (_, t), (b, tl) in blocos.items()))
for t in _servidor.A_PARTE:
    arq = next(iter(sorted(PASTA.glob(f"{t}.*")) + sorted(PASTA.glob(f"*/{t}.*"))), None)
    ok(arq and re.search(rf"(?:a_parte|aParte)\(\"{t}\"\)", arq.read_text(encoding="utf-8")),
       f"o {t} pede ao a_parte as portas e a tela dele ({arq.relative_to(PASTA) if arq else 'arquivo não achado'})")

# a pasta da instância isolada (sobe_fila.sh), no perfil de teste e num de outra base (7600, com a pasta dele): cada perfil
# na sua, dentro da pasta da instância de teste dele (o desce_teste.sh a apaga com o resto), nenhum na fixa de antes
antiga = Path.home() / ".cache" / "maisim_fila_teste"
perfis = {7200: _servidor.PERFIL,
          7600: {**_servidor.PERFIL, "MAISIM_PORTA_PAGINA": "7600", "MAISIM_DADOS": _servidor.PERFIL["MAISIM_DADOS"] + "_76"}}
filas = {base: _servidor.pasta_fila(pf) for base, pf in perfis.items()}
ok(len(set(filas.values())) == len(filas) and antiga not in filas.values()
   and all(f.parent == Path(perfis[b]["MAISIM_DADOS"]) for b, f in filas.items()),
   "a instância isolada, nos dois perfis, na pasta de cada um: " + ", ".join(f"{b} {f}" for b, f in filas.items()))
fila = PASTA / "sobe_fila.sh"
ok(fila.is_file() and re.search(r"_servidor\.py\"?\s+--pasta-fila", fila.read_text(encoding="utf-8")),
   "o sobe_fila.sh pede ao _servidor.py (pasta_fila) a pasta dos registros da instância isolada")

# o que o desce_teste.sh apaga (apaga_pasta_de_teste), de verdade, numa pasta pessoal de mentira (a HOME e a pasta de
# trabalho temporárias: nada fora dela): as duas pastas aceitas somem; cada caso recusado continua no disco com o arquivo
# dele (o vazio, a própria ~/.cache e a pasta pessoal, a barra no fim, um "..", um ".", caminhos relativos, uma subpasta,
# os nomes fora da regra, a ~/.cache/maisim_fila_teste de antes, as pastas do MaiSim de uso e um atalho de nome aceito)
def tenta(caminho):
    try:
        return _servidor.apaga_pasta_de_teste(caminho)
    except OSError:                 # tentou apagar (num atalho, o rmtree recusa): conta como aceito
        return True


erros, atalho, recusados, tem_atalho = [], "sem o caso do atalho: o sistema não deixou criá-lo", [], False
antes, aqui = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}, os.getcwd()
with tempfile.TemporaryDirectory() as t:
    os.environ.update(HOME=t, USERPROFILE=t)
    os.chdir(t)
    try:
        c = os.path.join(t, ".cache")
        aceitas = [os.path.join(c, "maisim_teste"), os.path.join(c, "maisim_teste_76")]
        ficam = [os.path.join(c, n) for n in ("maisim", "maisim-run", "maisim_fila_teste", "maisim_teste-b", "maisim_teste_7.6",
                                              "maisim_teste_", "maisim_testes", "Maisim_teste", "maisim_teste_76.bak")]
        ficam += [os.path.join(t, ".local", "share", "maisim"), os.path.join(t, "MaiSim")]
        os.makedirs(aceitas[0])
        if os.path.exists(os.path.join(c, "Maisim_teste")):   # um disco que não distingue maiúsculas (o Windows): é a mesma pasta da aceita
            ficam.remove(os.path.join(c, "Maisim_teste"))
        sub = os.path.join(aceitas[0], "bateria")
        for d in aceitas + ficam + [sub]:
            os.makedirs(d, exist_ok=True)
            Path(d, "fica.txt").write_text("x", encoding="utf-8")
        recusados = ["", c, t, aceitas[0] + os.sep, os.path.join(c, "maisim_teste_76", "..", "maisim_teste"),
                     os.path.join(c, ".", "maisim_teste_76"), "maisim_teste", os.path.join(".cache", "maisim_teste"), sub, *ficam]
        try:
            os.symlink(os.path.join(t, "MaiSim"), os.path.join(c, "maisim_teste_atalho"), target_is_directory=True)
            recusados.append(os.path.join(c, "maisim_teste_atalho"))
            atalho, tem_atalho = "com um atalho de nome aceito para fora", True
        except OSError:
            pass
        erros += [f"aceitou {r!r}" for r in recusados if tenta(r)]
        erros += [f"sumiu {d}" for d in aceitas + ficam + [sub] if not Path(d, "fica.txt").is_file()]
        if tem_atalho and not os.path.islink(os.path.join(c, "maisim_teste_atalho")):
            erros.append("sumiu o atalho")
        erros += [f"recusou {a}" for a in aceitas if not tenta(a)]
        erros += [f"ficou {a}" for a in aceitas if os.path.lexists(a)]
        erros += [f"sumiu {d}" for d in ficam if not Path(d, "fica.txt").is_file()]
    finally:
        os.chdir(aqui)
        for k, v in antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
ok(not erros, f"o desce_teste.sh, numa pasta pessoal de mentira, apaga só ~/.cache/maisim_teste e "
   f"~/.cache/maisim_teste_<letras e números> e deixa no disco os {len(recusados)} casos recusados, {atalho}"
   + (f"; erradas: {erros}" if erros else ""))
desce = PASTA / "desce_teste.sh"
txt = desce.read_text(encoding="utf-8") if desce.is_file() else ""
ok(re.search(r"_servidor\.py\"?\s+--apaga-pasta-de-teste", txt)
   and all(x in txt for x in ("MAISIM_PORTA_PAGINA_ISOLADA", "MAISIM_PORTA_SCOPE_ISOLADO", "pagina.py", "scope/servidor.py")),
   "o desce_teste.sh apaga a pasta pelo _servidor.py (apaga_pasta_de_teste) e derruba a instância isolada só se for o "
   "pagina.py ou o scope/servidor.py desta raiz")
sys.exit(1 if falhas else 0)
