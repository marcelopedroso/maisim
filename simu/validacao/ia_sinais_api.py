"""O que a IA lê dos sinais do circuito (o CONTEXTO.md do pedido e o resumo da rodada). Na gravação de dois vídeos (12/2026)
ela acertou as contas e avisou errado: disse que uma fonte comandada por sinal "está em 10 V" (o uDC de fábrica, que não vale
nesse modo), não viu a amplitude nem a frequência dos SIGNAL (os blocos vinham só com o nome) e recebeu os fasores de um
inversor de 60 Hz calculados em 50 Hz. Na instância de teste (o simulador do perfil config/teste.env), confere:
- a rodada: a fonte comandada segue o sinal, com o uDC de 10 V no painel, e a fonte CC de 12 V não usa o offset, a amplitude
  nem a frequência do painel (se um dia usar, o que o CONTEXTO.md esconde passa a fazer falta);
- o CONTEXTO.md (com o claude de mentira), em português e em inglês: a fonte comandada diz o sinal e o bloco de onde ele sai,
  sem o uDC; a CC só com o uDC, a senoidal sem ele; a forma e os valores do SIGNAL, o ganho, o PI, o LIMIT e a constante, sem
  os que vêm das entradas externas; a CONST que o controle escreve com o aviso; nada do tamanho dos blocos;
- o resumo da rodada: os fasores na frequência do SIGNAL senoidal (60 Hz), não na da portadora nem na do SIGNAL de amplitude
  0 (uma constante); uma fonte senoidal no circuito continua mandando."""
import json, re, sys, time, urllib.request
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exemplos_monta import B, api, cmd, poe, fio, mede, sinal, ok as certo   # noqa: E402
from _servidor import ambiente                                               # noqa: E402

falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t, flush=True); falhas += (not c)


PORTA = int(re.search(r":(\d+)/", B).group(1))
DT, TFIM = 1e-5, 0.1


def roda(nome):
    j = api("editor/rodar", {"dt": str(DT), "tfim": str(TFIM), "nome": nome, "amostras": "50000"})
    while j.get("estado") in ("preparando", "rodando", "pausada"):
        time.sleep(0.3); j = api("editor/rodada")
    if j.get("estado") != "fim":
        return None, "", j
    z = np.load(j["arquivo"])
    return {k: z[k] for k in z.files if z[k].dtype.kind == "f" and z[k].ndim == 1}, (Path(j["arquivo"]).parent / "resumo.md").read_text(), j


def api_ia(rota, corpo=None, lingua="pt"):                 # as rotas da IA só aceitam a página do MaiSim (o X-MaiSim)
    q = urllib.request.Request(f"http://127.0.0.1:{PORTA}/maisim/simu/{rota}", data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", "X-MaiSim": "1", "Cookie": f"maisim-lingua={lingua}"})
    return json.loads(urllib.request.urlopen(q, timeout=120).read())


def contexto(lingua):
    """O CONTEXTO.md que o claude de mentira recebeu num pedido nesta língua."""
    conf = Path(ambiente(PORTA)["MAISIM_CLAUDE_DIR"]); conf.mkdir(parents=True, exist_ok=True)
    (conf / "falso_logado").write_text(""); (conf / "falso_cenario").write_text("ganho")
    api_ia("claude/nova", {}, lingua)
    api_ia("claude/pedir", {"texto": "o que comanda a U.1?", "dt": DT, "tfim": TFIM}, lingua)
    for _ in range(120):
        if not api_ia("claude/pedido", None, lingua).get("andamento"):
            break
        time.sleep(0.5)
    ch = [json.loads(x) for x in (conf / "falso_chamadas.jsonl").read_text().splitlines() if "stream-json" in x]
    api_ia("claude/nova", {}, lingua)
    return (Path(ch[-1]["cwd"]) / "CONTEXTO.md").read_text() if ch else ""


def trecho(ctx, nome):
    """As linhas de um componente ou bloco: a dele e as de baixo, até a do seguinte."""
    ls = ctx.splitlines()
    i = next((k for k, x in enumerate(ls) if re.match(rf"- (bloco |block )?{re.escape(nome)} \(", x)), None)
    if i is None:
        return ""
    f = next((k for k in range(i + 1, len(ls)) if not ls[k].startswith("  ")), len(ls))
    return "\n".join(ls[i:f])


def painel(tx):
    """Os parâmetros da linha do painel: {"uDC": 12.0}."""
    ln = next((x for x in tx.splitlines() if "circuito.json" in x), "")
    return {k: float(v) for k, v in re.findall(r"`([^`]+)` = ([-+\d.e]+)", ln)}


def fonte(x, no, nome, tipo, **par):
    poe(nome, x, 10, tipo, 503, **par)
    poe(f"R.{x}", x + 3, 10, "R", 503, R=10.0)
    fio(no, (x, 8), (x, 6), (x + 3, 6), (x + 3, 8)); fio("g", (x, 12), (x, 14), (x + 3, 14), (x + 3, 12))


try:
    api("editor/novo", {"descartar": True})
    # 1. a U.1 segue um degrau (24 V, e 20 V a partir de 50 ms), a U.2 é CC, a I.1 segue um seno de 60 Hz amplificado
    fonte(4, "a", "U.1", "U")
    fonte(10, "b", "U.2", "U", type=401, uDC=12.0, uMAX=300.0, f=50.0, offset=5.0, phase=30.0)
    fonte(16, "c", "I.1", "I")
    certo(api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_in"}), "U.1"); cmd("SETP", "U.1", "gain", 5)   # (o ganho não vale neste modo)
    certo(api("editor/fonte_sinal", {"nome": "I.1", "sinal": "i_ref"}), "I.1")
    sinal("SIGNAL.1", 40, 4, "SIGNAL", saida="u_in", type=404, amplMAX=4.0, offset=20.0, f=10.0, d=0.5, phase=0.0)
    sinal("SIGNAL.2", 40, 10, "SIGNAL", saida="i_1", type=402, amplMAX=2.0, offset=0.0, f=60.0, phase=0.0, d=0.3)
    sinal("GAIN.1", 46, 10, "GAIN", saida="i_ref", entradas=("i_1",), r0=3.0)
    sinal("SIGNAL.3", 40, 16, "SIGNAL", saida="port", type=403, amplMAX=0.5, offset=0.5, f=20.0)       # a portadora (a menor de todas)
    sinal("SIGNAL.4", 40, 22, "SIGNAL", saida="um", type=402, amplMAX=0.0, offset=1.0, f=50.0)          # amplitude 0: uma constante
    sinal("PI.1", 46, 16, "PI", saida="y_pi", entradas=("um",), r0=0.25, a1=40.0, T=0.002)
    sinal("LIMIT.1", 46, 22, "LIMIT", saida="y_lim", entradas=("um",), min=-2.0, max=7.0)
    sinal("CONST.1", 40, 28, "CONST", saida="k_a", const=0.4)
    sinal("GAIN.2", 46, 28, "GAIN", saida="y_a", entradas=("k_a",), r0=1.0)
    mede("VOLT.1", 60, 4, "v_a", no1="a", no2="g"); mede("VOLT.2", 60, 8, "v_b", no1="b", no2="g"); mede("VOLT.3", 60, 12, "v_c", no1="c", no2="g")
    f1 = next(e for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "U.1")
    ok(f1["par"]["sourceType"] == 400 and f1["par"]["dcValue"] == 10, f"a U.1 é comandada por sinal e guarda o uDC de fábrica ({f1['par']['dcValue']:g} V)")

    # 2. a rodada
    z, md, j = roda("ia_sinais")
    if z is None:
        ok(False, f"a rodada terminou ({j})")
    else:
        t, va, vb, vc = z["t"], z["v_a"], z["v_b"], z["v_c"]
        m1, m2 = (float(np.median(va[(t > a) & (t < b)])) for a, b in ((0.01, 0.04), (0.06, 0.09)))
        ok(abs(m1 - 24) < 0.01 and abs(m2 - 20) < 0.01, f"v(a,g) segue o SIGNAL.1 (offset + amplMAX, depois offset): {m1:.2f} e {m2:.2f} V, não os 10 V do painel nem 5 vezes o sinal")
        ok(abs(vb.max() - 12) < 1e-6 and abs(vb.min() - 12) < 1e-6, f"a fonte CC dá 12 V sempre ({vb.min():g} a {vb.max():g}): offset, uMAX e f do painel não entram")
        fas = next((x for x in md.splitlines() if x.startswith("| v_c ")), "").split("|")[-2].strip()
        mag = float(fas.split("∠")[0]) if "∠" in fas else 0.0
        ok("60 Hz (a dos sinais senoidais do circuito)" in md and abs(mag - 60) < 0.3,
           f"o resumo: fasores em 60 Hz, a do SIGNAL.2, e o de v_c é 2 A × 3 × 10 Ω = 60 V ({fas})")

    # 3. o que a IA lê
    if ambiente(PORTA).get("MAISIM_CLAUDE_BIN", "").endswith("claude_falso.py"):
        for lg, manda, naov, formas, cod in (
                ("pt", "fonte comandada por sinal: v(a,g) = `u_in` a cada instante, a saída do bloco SIGNAL.1", "não valem neste modo", ("retangular", "senoidal", "triangular"), "é o código"),
                ("en", "signal-controlled source: v(a,g) = `u_in` at every instant, the output of block SIGNAL.1", "not used in this mode", ("rectangle", "sine", "triangle"), "the code writes")):
            ctx = contexto(lg)
            u1, u2, i1 = trecho(ctx, "U.1"), trecho(ctx, "U.2"), trecho(ctx, "I.1")
            ok(manda in u1 and naov in u1 and "dcValue" not in u1 and "uDC" not in u1 and "amplitude" not in u1 and not painel(u1), f"[{lg}] a U.1 diz o sinal, sem o uDC: {u1}")
            ok("`i_ref`" in i1 and "GAIN.1" in i1 and "iMAX" not in i1 and "dcValue" not in i1, f"[{lg}] a I.1 segue i_ref, do GAIN.1: {i1}")
            ok(painel(u2) == {"uDC": 12} and "frequency" not in u2 and "offset" not in u2, f"[{lg}] a CC só com o uDC: {u2}")
            ok(("offset no resto" if lg == "pt" else "offset in the rest") in ctx, f"[{lg}] os níveis da retangular: offset + amplMAX e offset, não offset ± amplMAX")
            s1, s2, s3 = (trecho(ctx, f"SIGNAL.{k}") for k in (1, 2, 3))
            ok(all(f", {f})" in s for f, s in zip(formas, (s1, s2, s3))), f"[{lg}] a forma de cada SIGNAL: {', '.join(formas)}")
            ok(painel(s1) == {"amplMAX": 4, "f": 10, "offset": 20, "phase": 0, "d": 0.5, "useExternal": 0}, f"[{lg}] os valores do SIGNAL.1: {painel(s1)}")
            ok(painel(s2) == {"amplMAX": 2, "f": 60, "offset": 0, "phase": 0, "useExternal": 0}, f"[{lg}] os do SIGNAL.2, sem o d (a senoidal não tem): {painel(s2)}")
            ok(painel(trecho(ctx, "GAIN.1")) == {"r0": 3} and painel(trecho(ctx, "PI.1")) == {"r0": 0.25, "a1": 40, "T": 0.002}, f"[{lg}] o ganho e o PI: {painel(trecho(ctx, 'PI.1'))}")
            lim = painel(trecho(ctx, "LIMIT.1"))
            ok(lim.get("min") == -2 and lim.get("max") == 7, f"[{lg}] os limites do LIMIT.1: {lim}")
            ok(painel(trecho(ctx, "CONST.1")) == {"const": 0.4}, f"[{lg}] a constante: {trecho(ctx, 'CONST.1')}")
            ok("numberInputTerminals" not in ctx and "`display`" not in ctx, f"[{lg}] nada do tamanho dos blocos nem do desenho")
        # as entradas externas: os valores do painel não valem
        cmd("SETP", "SIGNAL.3", "useExternal", 1); cmd("SETP", "LIMIT.1", "useExternal", 1)
        # a CONST que o controle escreve (o controle ligado, com a atuação marcada)
        r = api("editor/controle", {"controle": {"ativo": True, "Ts": 1e-4, "atuacoes": ["k_a"], "parametros": [],
                                                 "codigo": "def passo(t, m, p, e):\n    return {'k_a': 0.5}\n"}})
        ok("ERRO" not in r, f"o controle ligado, com a k_a marcada ({str(r)[:80] if 'ERRO' in r else 'ok'})")
        ctx = contexto("pt")
        ok(painel(trecho(ctx, "SIGNAL.3")) == {"useExternal": 1} and painel(trecho(ctx, "LIMIT.1")) == {"useExternal": 1},
           f"com as entradas externas, os valores do painel ficam de fora: {painel(trecho(ctx, 'SIGNAL.3'))}")
        k1 = trecho(ctx, "CONST.1")
        ok("quem escreve este bloco é o código" in k1, f"a CONST que o controle escreve: {k1}")
        cmd("SETP", "SIGNAL.3", "useExternal", 0); cmd("SETP", "LIMIT.1", "useExternal", 0)
    else:
        print("PULADO o CONTEXTO.md (o servidor de teste sem o claude de mentira)")
finally:
    api("editor/novo", {"descartar": True})
print(f"\nia_sinais_api: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
