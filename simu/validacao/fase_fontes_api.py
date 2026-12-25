"""A fase das fontes senoidais (U e I) e do SIGNAL no Gecko é um ATRASO, e o CONTEXTO.md da IA diz isso. Na gravação do
vídeo C6 (12/2026: ponto médio trifásico a tiristor, fontes com phase 0, +120 e −120 para a sequência a-b-c) a IA supôs
v = Vm·sin(ωt + φ), concluiu que o circuito estava ligado a-c-b e que um tiristor nunca conduziria; só acertou quando a
pergunta explicou a convenção. Na instância de teste (o simulador do perfil config/teste.env), confere:
- a rodada: U.1, U.2 e U.3 com phase 0, 120 e −120 têm os picos em 5, 11,67 e 18,33 ms a 50 Hz (a-b-c), com
  v(a,g)(0) = 0, v(b,g)(0) = −86,6 V e v(c,g)(0) = +86,6 V (o terminal 0 é o +); a fonte de corrente com phase 30 passa
  por zero em 1,67 e 11,67 ms (atrasada, não adiantada); o SIGNAL retangular com phase 90 e d = 0,25 sobe em 5 ms e desce
  em 10 ms, o senoidal com phase 90 começa em −1 e o triangular com phase 90 começa em −1;
- o CONTEXTO.md (com o claude de mentira), em português e em inglês: a linha da convenção embaixo de cada fonte senoidal
  (com os nós dela: v(a,g) = uMAX·sin(2π·f·t − φ) + offset), a da fonte de corrente, nenhuma na fonte CC, e a do SIGNAL
  uma vez só;
- a ajuda do parâmetro na tela (textos_simu.js) diz o mesmo: o phase da U, da I e do SIGNAL é um atraso."""
import json, re, sys, time, urllib.request
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exemplos_monta import B, api, poe, fio, mede, els, sinal   # noqa: E402
from _servidor import ambiente                                  # noqa: E402

falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t, flush=True); falhas += (not c)


PORTA = int(re.search(r":(\d+)/", B).group(1))
F, T, DT = 50.0, 0.02, 1e-5


def roda(nome):
    j = api("editor/rodar", {"dt": str(DT), "tfim": "0.04", "nome": nome, "amostras": "50000"})
    while j.get("estado") in ("preparando", "rodando", "pausada"):
        time.sleep(0.3); j = api("editor/rodada")
    if j.get("estado") != "fim":
        return None, j
    z = np.load(j["arquivo"]); return {k: z[k] for k in z.files if z[k].dtype.kind == "f" and z[k].ndim == 1}, j


def api_ia(rota, corpo=None, lingua="pt"):                 # as rotas da IA só aceitam a página do MaiSim (o X-MaiSim)
    q = urllib.request.Request(f"http://127.0.0.1:{PORTA}/maisim/simu/{rota}", data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", "X-MaiSim": "1", "Cookie": f"maisim-lingua={lingua}"})
    return json.loads(urllib.request.urlopen(q, timeout=120).read())


def contexto(lingua):
    """O CONTEXTO.md que o claude de mentira recebeu num pedido nesta língua."""
    env = ambiente(PORTA)
    conf = Path(env["MAISIM_CLAUDE_DIR"]); conf.mkdir(parents=True, exist_ok=True)
    (conf / "falso_logado").write_text(""); (conf / "falso_cenario").write_text("ganho")
    api_ia("claude/nova", {}, lingua)
    api_ia("claude/pedir", {"texto": "qual a sequência de fases?", "dt": DT, "tfim": 0.04}, lingua)
    for _ in range(120):
        if not api_ia("claude/pedido", None, lingua).get("andamento"):
            break
        time.sleep(0.5)
    ch = [json.loads(x) for x in (conf / "falso_chamadas.jsonl").read_text().splitlines() if "stream-json" in x]
    api_ia("claude/nova", {}, lingua)
    return (Path(ch[-1]["cwd"]) / "CONTEXTO.md").read_text() if ch else ""


def depois_de(ctx, inicio):
    """A linha logo abaixo da linha do componente (a que começa com "- <nome> ")."""
    ls = ctx.splitlines()
    i = next((k for k, x in enumerate(ls) if x.startswith(inicio)), None)
    return ls[i + 1] if i is not None and i + 1 < len(ls) else ""


try:
    api("editor/novo", {"descartar": True})
    # 1. a trifásica (a, b, c sobre g), a fonte de corrente (d) e uma fonte CC (e), cada uma com um resistor
    for k, (no, ph) in enumerate((("a", 0.0), ("b", 120.0), ("c", -120.0))):
        x = 4 + 6 * k
        poe(f"U.{k + 1}", x, 10, "U", 503, type=402, uMAX=100.0, f=F, phase=ph)
        poe(f"R.{k + 1}", x + 3, 10, "R", 503, R=10.0)
        fio(no, (x, 8), (x, 6), (x + 3, 6), (x + 3, 8)); fio("g", (x, 12), (x, 14), (x + 3, 14), (x + 3, 12))
        mede(f"VOLT.{k + 1}", 50, 4 + 3 * k, f"v_{no}", no1=no, no2="g")
    poe("I.1", 22, 10, "I", 503, type=402, ampl=1.0, f=F, phase=30.0, offset=0.0)
    poe("R.4", 25, 10, "R", 503, R=1.0)
    fio("d", (22, 8), (22, 6), (25, 6), (25, 8)); fio("g", (22, 12), (22, 14), (25, 14), (25, 12))
    mede("VOLT.4", 50, 13, "v_d", no1="d", no2="g")
    poe("U.4", 28, 10, "U", 503, type=401, uDC=12.0)
    poe("R.5", 31, 10, "R", 503, R=10.0)
    fio("e", (28, 8), (28, 6), (31, 6), (31, 8)); fio("g", (28, 12), (28, 14), (31, 14), (31, 12))
    # 2. os SIGNAL: o retangular (o gerador de pulsos), o senoidal e o triangular, todos com phase 90
    sinal("SIGNAL.1", 40, 4, "SIGNAL", saida="ret", type=404, amplMAX=1.0, offset=0.0, f=F, d=0.25, phase=90.0)
    sinal("SIGNAL.2", 40, 8, "SIGNAL", saida="sen", type=402, amplMAX=1.0, offset=0.0, f=F, phase=90.0)
    sinal("SIGNAL.3", 40, 12, "SIGNAL", saida="tri", type=403, amplMAX=1.0, offset=0.0, f=F, d=0.5, phase=90.0)
    ok(not (api("editor/estado").get("encaixe") or {}).get("soltas"), "o circuito ligado, sem pontas soltas")

    # 3. a rodada: a convenção é a do Gecko de verdade (se um dia mudar, o texto do CONTEXTO.md passa a mentir)
    z, j = roda("fase_fontes")
    if z is None:
        ok(False, f"a rodada: {j}")
    else:
        n = int(round(T / DT))
        picos = [float(z["t"][int(np.argmax(z[f"v_{no}"][:n]))]) * 1e3 for no in "abc"]
        ok(all(abs(p - e) < 0.05 for p, e in zip(picos, (5.0, 11.667, 18.333))),
           f"phase 0, 120 e −120: os picos de a, b e c em {', '.join(f'{p:.2f}' for p in picos)} ms (a-b-c: o phase atrasa)")
        v0 = [float(z[f"v_{no}"][0]) for no in "abc"]
        ok(abs(v0[0]) < 0.1 and abs(v0[1] + 86.6) < 0.1 and abs(v0[2] - 86.6) < 0.1,
           f"em t = 0: v(a,g) = {v0[0]:.2f}, v(b,g) = {v0[1]:.2f} (100·sin(−120°)), v(c,g) = {v0[2]:.2f} V (100·sin 120°)")
        vd = z["v_d"][:n]                                  # o sentido da corrente não importa aqui: os zeros dizem a fase
        zeros = [float(z["t"][k]) * 1e3 for k in range(1, n) if np.sign(vd[k]) != np.sign(vd[k - 1])]
        perto = lambda alvo: any(abs(x - alvo) < 0.05 for x in zeros)
        ok(perto(1.667) and perto(11.667) and not perto(8.333) and not perto(18.333),
           f"a fonte de corrente com phase 30 passa por zero em {', '.join(f'{x:.2f}' for x in zeros)} ms (atrasada: 1,67 e 11,67)")
        r, t = z["ret"], z["t"]
        bordas = [round(float(t[k]) * 1e3, 2) for k in range(1, len(r)) if r[k] != r[k - 1]]
        ok(len(bordas) >= 2 and abs(bordas[0] - 5.0) <= 0.02 and abs(bordas[1] - 10.0) <= 0.02 and r[0] == 0,
           f"o SIGNAL retangular com phase 90 e d = 0,25 sobe e desce em {bordas[:2]} ms (5 e 10)")
        ok(abs(z["sen"][0] + 1) < 1e-6 and abs(z["sen"][int(round(0.005 / DT))]) < 0.01,   # (a saída de controle: um passo depois)
           f"o SIGNAL senoidal com phase 90: {z['sen'][0]:.4f} em t = 0 (sin(−90°)) e 0 em 5 ms")
        ok(abs(z["tri"][0] + 1) < 0.01 and abs(z["tri"][int(round(0.01 / DT))] - 1) < 0.01,
           f"o SIGNAL triangular com phase 90: {z['tri'][0]:.3f} em t = 0 e o pico em 10 ms ({z['tri'][int(round(0.01 / DT))]:.3f})")

    # 4. o que a IA lê (CONTEXTO.md), nas duas línguas
    if ambiente(PORTA).get("MAISIM_CLAUDE_BIN", "").endswith("claude_falso.py"):
        for lingua, atraso, seno_v, seno_i, sig in (
                ("pt", "a fase é um ATRASO", "fonte senoidal: v({a},g) = uMAX·sin(2π·f·t − φ) + offset",
                 "fonte senoidal: i = ampl·sin(2π·f·t − φ) + offset", "nos blocos SIGNAL, φ = `phase` em graus é um ATRASO"),
                ("en", "the phase is a DELAY", "sine source: v({a},g) = uMAX·sin(2π·f·t − φ) + offset",
                 "sine source: i = ampl·sin(2π·f·t − φ) + offset", "in the SIGNAL blocks, φ = `phase` in degrees is a DELAY")):
            ctx = contexto(lingua)
            ok("U.1" in ctx and "SIGNAL.1" in ctx, f"[{lingua}] o CONTEXTO.md tem o circuito ({len(ctx)} caracteres)")
            for k, no in enumerate("abc"):
                linha = depois_de(ctx, f"- U.{k + 1} ")
                ok(seno_v.format(a=no) in linha and atraso in linha, f"[{lingua}] embaixo da U.{k + 1}: {linha.strip()[:120]}…")
            linha = depois_de(ctx, "- U.1 ")
            ok(("b com φ = 120 e c com φ = −120" if lingua == "pt" else "b has φ = 120 and c has φ = −120") in linha,
               f"[{lingua}] a sequência a-b-c dita com os números: {linha.strip()[-70:]}")
            linha = depois_de(ctx, "- I.1 ")
            ok(seno_i in linha and atraso in linha, f"[{lingua}] embaixo da I.1: {linha.strip()[:110]}…")
            linha = depois_de(ctx, "- U.4 ")
            ok("sin(" not in linha and ctx.count("uMAX·sin(2π·f·t − φ)") == 3,
               f"[{lingua}] a fonte CC (U.4) sem a linha da senoide: {linha.strip()[:80]}")
            ok(ctx.count(sig) == 1 and sig in depois_de(ctx, "- bloco SIGNAL.1 " if lingua == "pt" else "- block SIGNAL.1 "),
               f"[{lingua}] a convenção do SIGNAL uma vez só, embaixo do primeiro ({ctx.count(sig)})")
            ok("φ/360" in ctx and ("a retangular sobe a um quarto do período" if lingua == "pt" else "the rectangle rises a quarter period later") in ctx,
               f"[{lingua}] a triangular e a retangular: φ/360 de período mais tarde")
    else:
        print("PULADO o CONTEXTO.md (o servidor de teste sem o claude de mentira)")

    # 5. a ajuda do parâmetro na tela diz o mesmo (o painel da U, da I e do SIGNAL)
    js = (Path(__file__).resolve().parents[1] / "static/textos_simu.js").read_text()
    for chave, pt, en in (("simu.par.U.phase.d", "atraso", "delay"), ("simu.par.I.phase.d", "atraso", "delay"),
                          ("simu.par.SIGNAL.phase.d", "atraso", "delay"), ("simu.descr.SIGNAL", "sin(2πft − φ)", "sin(2πft − φ)")):
        m = re.search(r'"' + re.escape(chave) + r'":\s*\{\s*pt:\s*"([^"]*)",\s*en:\s*"([^"]*)"', js)
        ok(m and pt in m.group(1) and en in m.group(2), f"a ajuda {chave}: {m.group(1)[:70] if m else 'não achada'}")
finally:
    api("editor/novo", {"descartar": True})

print(f"\n{'OK' if not falhas else 'FALHAS: ' + str(falhas)}")
sys.exit(1 if falhas else 0)
