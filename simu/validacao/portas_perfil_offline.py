"""Nenhum teste tem a porta, a tela ou a pasta da instância de teste escrita no código (sem servidor). Elas vêm do perfil
de teste (config/teste.env), pelo _servidor.py (PORTA_*, *_URL, PASTA_*, PERFIL) ou pelo tela/_servidor.js: escritas no
código, um config/teste.env trocado (uma 2ª instância, ao lado da 7200 de outra sessão) não as muda, e o teste vai à
instância de outra sessão (23/12/2026: descartou o circuito do editor dela e criou conversas de mentira).
Confere os .py e os .js de simu/validacao (com tela/ e site_video/), fora os comentários e as docstrings: as portas
7200–7211, a tela ":72" e a pasta .cache/maisim_teste. Uma linha que precisa mesmo do número (um dado que não é a porta da
instância de teste) leva, num comentário, "fixo de propósito".
    python3 portas_perfil_offline.py [pasta]   (padrão: esta)"""
import io, re, sys, tokenize
from pathlib import Path

PASTA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
PORTA = re.compile(r"(?<![\w.])72(?:0\d|1[01])(?![\d])")             # 7200–7211 (o perfil de teste e a instância isolada)
TELA = re.compile(r"(?<![\w.]):72(?!\d)")                             # a tela virtual :72
CACHE = re.compile(r"\.cache\W{0,6}maisim_teste")                     # ~/.cache/maisim_teste, ".cache" / "maisim_teste"…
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


arqs = sorted(p for p in [*PASTA.glob("*.py"), *PASTA.glob("*/*.py"), *PASTA.glob("*/*.js")]
              if p.name != Path(__file__).name and "node_modules" not in p.parts)
vistos = 0
for arq in arqs:
    fonte = arq.read_text(encoding="utf-8")
    linhas = fonte.split("\n")
    try:
        partes = py(fonte) if arq.suffix == ".py" else js(fonte)
    except (tokenize.TokenError, SyntaxError, IndentationError) as e:
        ok(False, f"{arq.relative_to(PASTA)}: não consegui ler ({e})"); continue
    vistos += 1
    por_linha = {}
    for n, texto in partes:
        por_linha.setdefault(n, []).append(texto)
    for n, textos in sorted(por_linha.items()):
        a = achados(" ".join(textos))
        if a and MARCA not in linhas[n - 1]:
            ok(False, f"{arq.relative_to(PASTA)}:{n}: {' e '.join(a)} da instância de teste no código; use o _servidor (PORTA_*, *_URL, PASTA_*, PERFIL) — {linhas[n - 1].strip()[:160]}")
ok(vistos > 100 and not falhas, f"nenhuma porta, tela ou pasta da instância de teste escrita no código ({vistos} arquivos)")
sys.exit(1 if falhas else 0)
