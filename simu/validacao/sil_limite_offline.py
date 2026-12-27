"""O controle em C (o SIL) com muitos valores por amostra, sem Gecko e sem servidor no ar: os processos de verdade
(controle_worker_c.py e controle_worker.py) e a rede de verdade entre eles (Controladores, do servidor.py). Um central manda
centenas ou milhares de valores a dois submódulos e recebe outros tantos deles, em malha fechada: em C dá EXATAMENTE o mesmo
que em Python (as atuações, o scope e as chaves das mensagens), com o TinyCC e com o gcc, o que houver. No limite por amostra
(MAISIM_SIL_MAX, do maisim_sil.c) tudo chega; um valor a mais é erro no maisim_scope, no maisim_envia e no que chega, com o
arquivo e o número, nunca um corte em silêncio. E: o mesmo nome de novo vale o último; de duas mensagens na mesma amostra
vale a mais recente; nomes que só diferem em onde acaba o do controlador não se confundem."""
import importlib.util
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

P = Path(__file__).resolve().parent.parent               # simu/
T = Path(tempfile.mkdtemp(prefix="sil_limite_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


CAB = r'''#include <stdio.h>
#include "maisim_controle.h"
typedef struct { maisim_real x[4000]; int n; } Estado;
size_t maisim_tamanho_estado(void) { return sizeof(Estado); }
void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) { (void)p; (void)estado; }
void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    int i, k, n = (int)p[P_n];
    char nome[32], sm[8];
    maisim_real v, s = 0.0;
    (void)e; (void)i; (void)k; (void)n; (void)nome; (void)sm; (void)v; (void)s; (void)t; (void)m; (void)u;
'''
# o central: n referências a cada submódulo, que dependem do que cada um devolveu; os submódulos devolvem n valores
CENTRAL_C = CAB + r'''    for (k = 0; k < 2; k++) {
        sprintf(sm, "sm_%d", k);
        for (i = 0; i < n; i++) {
            sprintf(nome, "y_%d", i);
            if (maisim_recebeu(sm, nome, &v)) e->x[k * n + i] = v;
        }
        for (i = 0; i < n; i++) {
            sprintf(nome, "ref_%d", i);
            maisim_envia(sm, nome, 0.5 * e->x[k * n + i] + m[M_v] * (i + 1) + 0.1 * k);
        }
    }
    for (i = 0; i < n; i++) { sprintf(nome, "x_%d", i); maisim_scope(nome, e->x[i] - e->x[n + i]); s += e->x[i]; }
    u[U_g] = s;
}
'''
CENTRAL_PY = '''def iniciar(p, e):
    e["x"] = {}


def passo(t, m, p, e):
    n = int(p["n"])
    for msg in recebe():
        for k, v in msg["dados"].items():
            e["x"][msg["de"], k] = v
    x = lambda k, i: e["x"].get((f"sm_{k}", f"y_{i}"), 0.0)
    for k in range(2):
        envia(f"sm_{k}", {f"ref_{i}": 0.5 * x(k, i) + m["v"] * (i + 1) + 0.1 * k for i in range(n)})
    s = 0.0
    for i in range(n):
        scope(f"x_{i}", x(0, i) - x(1, i))
        s += x(0, i)
    return {"g": s}
'''
SM_C = CAB + r'''    for (i = 0; i < n; i++) {
        sprintf(nome, "ref_%d", i);
        if (maisim_recebeu("central", nome, &v)) e->x[i] = v;
        s += e->x[i];
        sprintf(nome, "y_%d", i);
        maisim_envia("central", nome, e->x[i] / 3.0 + m[M_v]);
    }
    maisim_scope("soma", s);
}
'''
SM_PY = '''def iniciar(p, e):
    e["x"] = {}


def passo(t, m, p, e):
    n = int(p["n"])
    for msg in recebe():
        e["x"].update(msg["dados"])
    s, y = 0.0, {}
    for i in range(n):
        x = e["x"].get(f"ref_{i}", 0.0)
        s += x
        y[f"y_{i}"] = x / 3.0 + m["v"]
    envia("central", y)
    scope("soma", s)
'''
# o que um controlador manda e o outro devolve ao scope, para o limite: n vem da medida, para mudar de uma amostra para a outra
SCOPE_C = CAB + '    for (i = 0; i < (int)m[M_v]; i++) { sprintf(nome, "s_%d", i); maisim_scope(nome, i + 0.5); }\n}\n'
ENVIA_C = CAB + '    for (i = 0; i < (int)m[M_v]; i++) { sprintf(nome, "s_%d", i); maisim_envia("b", nome, i + 0.5); }\n}\n'
ENVIA_PY = 'def passo(t, m, p, e):\n    envia("b", {f"s_{i}": i + 0.5 for i in range(int(m["v"]))})\n'
RECEBE_C = CAB + r'''    for (i = 0, k = 0; i < (int)p[P_lim] + 1; i++) { sprintf(nome, "s_%d", i); if (maisim_recebeu("a", nome, &v)) { k++; s += v; } }
    maisim_scope("quantos", k);
    maisim_scope("soma", s);
}
'''


def inst(nome, cod, medidas=("v",), atuacoes=(), p=()):
    """Um controlador como o servidor o passa ao Controladores: em C se o código for C."""
    c = "maisim_passo" in cod
    q = {"nome": nome, "arquivo": f"{nome}.{'c' if c else 'py'}", "codigo": "" if c else cod, "medidas": {x: x for x in medidas}, "atuacoes": None}
    if c:
        q.update(linguagem="c", precisao="double", arquivos_c={f"{nome}.c": cod},
                 sinais={"m": list(medidas), "p": ["n", "lim", "Ts", "dt", *p], "u": list(atuacoes)})
    return q


def pasta(nome):                                         # cada rodada na sua pasta (o worker compila no cwd dele)
    d = T / nome
    d.mkdir()
    return open(d / "controle.log", "w")


def roda(rotulo, insts, amostras, n=0, latencia=0.0):
    """As respostas de cada amostra [(t, v)…] ou a mensagem do erro, e as chaves que foram nas mensagens."""
    with pasta(rotulo) as log:
        cs = srv.Controladores(insts, {"n": n, "lim": LIM, "Ts": 1e-4, "dt": 1e-6}, log, latencia)
        try:
            out = []
            for t, v in amostras:
                try:
                    r = cs.pede({"op": "passo", "t": t, "m": {"v": v}}, 60)
                    out.append((r["a"], r["s"]))
                except srv.ErroControle as e:
                    out.append(e)
            return out, {k: list(x) for k, x in cs.vistas.items()}
        finally:
            cs.fecha()


try:
    # o perfil de teste, com todas as pastas aqui (nada da instância de teste nem dos dados de quem usa)
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"), MAISIM_LINGUA="pt")
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)
    import sinais_c  # noqa: E402
    LIM = int(re.search(r"#define MAISIM_SIL_MAX (\d+)", (P / "controle_c" / "maisim_sil.c").read_text(encoding="utf-8")).group(1))
    ok(LIM >= 28 * 300, f"o limite por amostra ({LIM}) dá para algumas centenas de submódulos com 28 valores cada")

    # os compiladores: o que o MaiSim usa aqui e, no Linux, também o TinyCC dos pacotes (o CI o monta) e o gcc (no Windows, só
    # o do instalador: o gcc que houver na máquina não é o que o MaiSim usa)
    ccs, tcc = {}, os.environ.get("MAISIM_TCC_TESTE") or str(P.parent / "pacote/.build/tcc/tcc")
    outros = [] if os.name == "nt" else [tcc if Path(tcc).is_file() else None, shutil.which("gcc")]
    for cc in [(sinais_c.compilador() or [None])[0], *outros]:
        if cc:
            ccs.setdefault("tcc" if "tcc" in Path(cc).name.lower() else Path(cc).stem, cc)
    ok(bool(ccs), f"há compilador de C: {', '.join(f'{k} ({v})' for k, v in ccs.items())}")

    # 1. malha fechada: 600 e 3000 valores por amostra em cada sentido no central, C ≡ Python
    for por_sm, passos in ((300, 100), (1500, 12)):
        am = [(k * 1e-4, 1.0 + 0.01 * ((k * 7) % 13)) for k in range(passos)]
        py, vis_py = roda(f"py_{por_sm}", [inst("central", CENTRAL_PY), inst("sm_0", SM_PY), inst("sm_1", SM_PY)], am, por_sm)
        ok(all(isinstance(x, tuple) for x in py) and len(py[-1][1]) == por_sm + 2 and py[-1][0]["g"] != 0.0,
           f"em Python: {2 * por_sm} valores por amostra em cada sentido, {passos} amostras")
        for nome_cc, cc in ccs.items():
            os.environ["MAISIM_CC"] = cc
            c, vis_c = roda(f"{nome_cc}_{por_sm}", [inst("central", CENTRAL_C, atuacoes=("g",)), inst("sm_0", SM_C), inst("sm_1", SM_C)], am, por_sm)
            erro = next((str(x) for x in c if not isinstance(x, tuple)), "")
            ok(c == py, f"{nome_cc}: o central manda e recebe {2 * por_sm} valores por amostra, igual ao Python, bit a bit, "
                        f"nas atuações e no scope de {passos} amostras {erro}")
            ok(vis_c == vis_py and len(vis_c["central|sm_1"]) == por_sm, f"{nome_cc}: as mesmas chaves nas mensagens, na mesma ordem")

    # 2. no limite tudo passa; um a mais é erro, com o arquivo e o número; e a amostra seguinte começa limpa
    for nome_cc, cc in ccs.items():
        os.environ["MAISIM_CC"] = cc
        r, _ = roda(f"{nome_cc}_scope", [inst("a", SCOPE_C)], [(0.0, LIM), (1e-4, LIM + 1), (2e-4, 3)])
        ok(isinstance(r[0], tuple) and len(r[0][1]) == LIM and r[0][1][f"s_{LIM - 1}"] == LIM - 0.5, f"{nome_cc}: maisim_scope com {LIM} sinais: chegam todos")
        ok(isinstance(r[1], srv.ErroControle) and "maisim_scope" in str(r[1]) and str(LIM) in str(r[1]) and r[1].arquivo == "a.c",
           f"{nome_cc}: maisim_scope com {LIM + 1}: erro, não um corte em silêncio ({str(r[1])[:110]})")
        ok(isinstance(r[2], tuple) and r[2][1] == {"s_0": 0.5, "s_1": 1.5, "s_2": 2.5}, f"{nome_cc}: a amostra seguinte começa limpa")
        for quem, cod, arq in (("C", ENVIA_C, "a.c"), ("Python", ENVIA_PY, "b.c")):   # em C quem acusa é o maisim_envia; do Python, quem recebe
            r, _ = roda(f"{nome_cc}_envia_{quem}", [inst("a", cod), inst("b", RECEBE_C)], [(0.0, LIM), (1e-4, LIM + 1), (2e-4, 0)])
            chegou = r[1][1] if isinstance(r[1], tuple) else {}
            e = r[1] if quem == "C" else r[2]
            if quem == "Python":
                ok(chegou.get("b_quantos") == LIM and chegou.get("b_soma") == LIM * LIM / 2, f"{nome_cc}: {LIM} valores chegam ao maisim_recebeu ({chegou})")
            ok(isinstance(e, srv.ErroControle) and str(LIM) in str(e) and e.arquivo == arq,
               f"{nome_cc}: {LIM + 1} valores mandados pelo {quem}: erro no {arq} ({str(e)[:110]})")

    # 3. o mesmo nome de novo, duas mensagens na mesma amostra e nomes que se confundiriam se fossem colados
    A_C = CAB + r'''    maisim_scope("x", 1.0); maisim_scope("y", 5.0); maisim_scope("x", 2.0);
    maisim_envia("b", "cd", m[M_v]); maisim_envia("b", "k", -1.0); maisim_envia("bc", "d", 100.0 + m[M_v]); maisim_envia("b", "k", 10.0 * m[M_v]);
}
'''
    B_C = CAB + r'''    if (maisim_recebeu("a", "k", &v)) maisim_scope("k", v);
    if (maisim_recebeu("a", "cd", &v)) maisim_scope("cd", v);
    if (maisim_recebeu("a", "d", &v)) maisim_scope("d", v);
    if (maisim_recebeu("a", "nada", &v) || maisim_recebeu("nada", "k", &v)) maisim_scope("fantasma", v);
}
'''
    for nome_cc, cc in ccs.items():
        os.environ["MAISIM_CC"] = cc
        # a latência faz as mensagens de t = 0 e de 1e-4 chegarem juntas em 1e-3
        r, vis = roda(f"{nome_cc}_nomes", [inst("a", A_C), inst("b", B_C), inst("bc", B_C)], [(0.0, 1.0), (1e-4, 2.0), (1e-3, 3.0)], latencia=2.5e-4)
        ok(all(isinstance(x, tuple) for x in r) and r[0][1] == {"a_x": 2.0, "a_y": 5.0}, f"{nome_cc}: o mesmo nome duas vezes no scope vale o último ({r[0]})")
        ok(isinstance(r[2], tuple) and {k: v for k, v in r[2][1].items() if k[0] == "b"} == {"b_k": 20.0, "b_cd": 2.0, "bc_d": 102.0},
           f"{nome_cc}: a chave repetida vale a última, de duas mensagens vale a mais recente, e (b, cd) não é (bc, d) ({r[2]})")
finally:
    shutil.rmtree(T, ignore_errors=True)
raise SystemExit(1 if falhas else 0)
