"""As figuras para artigo do módulo Figuras (/maisim/figuras; Marcelo, 29/10: "o MATLAB tem umas figuras muito boas, nós
só salvamos PNG"): de uma rodada gravada (scope_*.npz), os painéis empilhados com o tempo comum, no tamanho exato de uma
coluna de revista, em PDF/SVG/EPS (vetoriais, as fontes embutidas) e PNG/TIFF a 600 dpi, pelo matplotlib.

- os estilos prontos (ESTILOS): IEEE (1 e 2 colunas), Elsevier, MDPI, tese (UTFPR/ABNT), slides e pôster; cada campo pode
  vir trocado no pedido (largura, altura, fonte, corpo);
- os nomes com a notação do MaiSim (a regra do scope: v_o → v com índice o) em mathtext; a unidade sugerida do eixo Y pelo
  nome (v → V, i → A…), que o pedido pode trocar;
- curva com mais pontos visíveis que MAX_PONTOS: o envelope (mínimo e máximo de cada fatia, na ordem), que mantém os
  pulsos do PWM sem um PDF gigante;
- a comparação: a rodada B na mesma cor, mais clara e tracejada; o preto e branco: cinzas e traços diferentes.

figura(pedido) → (bytes, tipo). Sem o matplotlib, ErroFigura com o que instalar."""
import io
import re
import threading
from pathlib import Path

import numpy as np

import lingua

MAX_PONTOS = 4000
CM = 1 / 2.54
# (largura em cm, fonte, corpo em pt, espessura da linha, altura de cada painel em cm, altura fixa em cm ou None)
ESTILOS = {
    "ieee1": dict(largura=8.89, fonte="serif", corpo=8, linha=0.9, painel=3.0),
    "ieee2": dict(largura=18.2, fonte="serif", corpo=8, linha=0.9, painel=3.4),
    "elsevier1": dict(largura=9.0, fonte="serif", corpo=8, linha=0.9, painel=3.0),
    "elsevier2": dict(largura=19.0, fonte="serif", corpo=8, linha=0.9, painel=3.4),
    "mdpi1": dict(largura=8.5, fonte="sans", corpo=8, linha=0.9, painel=3.0),
    "mdpi2": dict(largura=17.0, fonte="sans", corpo=8, linha=0.9, painel=3.4),
    "tese": dict(largura=16.0, fonte="serif", corpo=10, linha=1.0, painel=4.0, lingua="pt"),
    "slides": dict(largura=25.4, fonte="sans", corpo=16, linha=1.8, painel=5.0, altura=14.3),
    "poster": dict(largura=30.0, fonte="sans", corpo=20, linha=2.2, painel=7.0),
}
FORMATOS = {"previa": ("png", "image/png"), "png": ("png", "image/png"), "tiff": ("tiff", "image/tiff"),
            "pdf": ("pdf", "application/pdf"), "svg": ("svg", "image/svg+xml"), "eps": ("eps", "application/postscript")}
TRACOS = {"continua": "-", "tracejada": "--", "pontilhada": ":", "traco_ponto": "-."}
TRACOS_COMP = ["--", ":", "-.", (0, (5, 1, 1, 1, 1, 1)), (0, (8, 2))]   # as rodadas comparadas: B, C, D…
CLARO = [0.35, 0.5, 0.62, 0.72, 0.8]
PB = [("#000000", "-"), ("#000000", "--"), ("#555555", "-"), ("#000000", ":"), ("#555555", "--"), ("#000000", "-.")]
GREGAS = {"theta", "omega", "alpha", "beta", "gamma", "delta", "phi", "psi", "tau", "lambda", "mu", "sigma", "eta", "rho"}
TEXTOS = ("pt", "en")                                 # os idiomas da figura; os rótulos (figura.eixo.*) no textos_scope.py
GRANDEZAS = {"V": "tensao", "A": "corrente", "W": "potencia", "°C": "temperatura", "rpm": "velocidade", "rad": "angulo",
             "rad/s": "vel_angular", "N·m": "torque"}


def lingua_em(lg, chave, **params):
    """Um texto da figura no idioma dela (com parâmetros)."""
    with lingua.com(lg):
        return lingua.tr(chave, **params)


def fmt_dur(s):
    """Um instante da bancada (horas de simulação), como a página do Scope: 12.3 s · 5 min 07 s · 2 h 05 min."""
    if not isinstance(s, (int, float)) or s != s or s in (float("inf"), float("-inf")):
        return "–"
    if s < 60:
        return f"{s:.4g} s"
    if s < 3600:
        return f"{int(s // 60)} min {int(s % 60):02d} s"
    return f"{int(s // 3600)} h {int(s % 3600 // 60):02d} min"


def ref_tempo(meta, t0, t1):
    """O instante de onde o eixo do tempo conta: o começo do trecho, num trecho longe do zero de um Run; senão 0."""
    do_run = isinstance(meta, dict) and bool(meta.get("bancada") or meta.get("origem"))
    return t0 if do_run and t0 > 0 and t0 >= 10 * (t1 - t0) else 0.0


def rotulo(chave, lg):
    """Um rótulo da figura (o tempo, a grandeza do eixo Y) no idioma dela, não no do pedido."""
    with lingua.com(lg):
        return lingua.tr(f"figura.eixo.{chave}")
RE_NOME = re.compile(r"^([A-Za-z]{1,6})((?:_[A-Za-z0-9]+)*)$")
trava = threading.Lock()                                 # o rcParams do matplotlib é global: uma figura por vez


# as fontes (Marcelo, 30/10: "Times New Roman, por exemplo"): a família, as da lista em ordem e a matemática que combina;
# "precisa": a que tem de estar instalada (senão a seguinte da lista, que vem com o matplotlib). As do Windows são lidas da
# pasta de fontes dele (no WSL, /mnt/c/Windows/Fonts)
FONTES = {
    "times": dict(familia="serif", lista=["Times New Roman", "STIXGeneral"], mat="stix", precisa="Times New Roman"),
    "arial": dict(familia="sans-serif", lista=["Arial", "DejaVu Sans"], mat="stixsans", precisa="Arial"),
    "stix": dict(familia="serif", lista=["STIXGeneral"], mat="stix"),
    "dejavu": dict(familia="sans-serif", lista=["DejaVu Sans"], mat="dejavusans"),
}
_ANTIGAS = {"serif": "stix", "sans": "arial"}             # o que o estilo pronto diz (serifada: a STIX é a padrão) e os ajustes de antes
_registradas = []


def registra_fontes():
    """As fontes do Windows que a lista usa (Times New Roman, Arial), uma vez; sem a pasta, nada."""
    if _registradas:
        return
    import os
    from matplotlib import font_manager
    pastas = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"] if os.name == "nt" else [Path("/mnt/c/Windows/Fonts")]
    for pasta in pastas:
        for nome in ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf", "arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"):
            arq = pasta / nome
            if arq.is_file():
                try:
                    font_manager.fontManager.addfont(str(arq))
                except (OSError, RuntimeError):
                    pass
    _registradas.append(True)


def fontes():
    """{id: instalada?} (as que não precisam de nada, sempre)."""
    from matplotlib import font_manager
    registra_fontes()
    nomes = {f.name for f in font_manager.fontManager.ttflist}
    return {k: (f.get("precisa") in nomes if f.get("precisa") else True) for k, f in FONTES.items()}


class ErroFigura(ValueError):
    pass


def nome_mat(canal):
    """O nome em mathtext com a notação do MaiSim: v_o → $v_{\\mathrm{o}}$, Tj_IGBT1 → $\\mathrm{Tj}_{\\mathrm{IGBT1}}$,
    theta → $\\theta$; o que não é um nome simples fica como texto (sem $)."""
    m = RE_NOME.match(str(canal))
    if not m:
        return str(canal).replace("$", r"\$")
    base, sub = m.group(1), [s for s in m.group(2).split("_") if s]
    b = "\\" + base if base.lower() in GREGAS and base.islower() else (base if len(base) == 1 else r"\mathrm{" + base + "}")
    return f"${b}_{{\\mathrm{{{','.join(sub)}}}}}$" if sub else f"${b}$"


def unidade(canal):
    """A unidade sugerida pelo nome (a 1ª letra, ou a palavra): "" quando não dá para saber (d, g, m…)."""
    c = str(canal)
    base = c.split("_")[0]
    if base.lower() in ("theta", "th", "ang"):
        return "rad"
    if base.lower() in ("omega", "w", "wm", "we"):
        return "rad/s"
    if base in ("n",) or base.startswith("n") and len(base) > 1 and base[1:].isupper():
        return "rpm"
    if base in ("Tel", "Te", "Tm", "Tl", "Tc_m"):
        return "N·m"
    p = base[:1]                                         # (potência só com P maiúsculo: "portadora" não é W)
    return {"v": "V", "u": "V", "V": "V", "U": "V", "i": "A", "I": "A", "P": "W", "T": "°C"}.get(p, "")


def rotulo_y(sinais, lingua_fig):
    """O rótulo do eixo Y de um painel: um sinal → o nome e a unidade; vários da mesma unidade → a grandeza e a unidade."""
    us = {unidade(s) for s in sinais}
    u = us.pop() if len(us) == 1 else ""
    if len(sinais) == 1:
        return f"{nome_mat(sinais[0])} ({u})" if u else nome_mat(sinais[0])
    return f"{rotulo(GRANDEZAS[u], lingua_fig)} ({u})" if u in GRANDEZAS else ""


def envelope(t, y, max_pontos=MAX_PONTOS):
    """Menos pontos sem perder os picos: em cada fatia, o mínimo e o máximo, na ordem em que aparecem."""
    n = len(y)
    if n <= max_pontos:
        return t, y
    k = int(np.ceil(n / (max_pontos // 2)))
    m = n // k * k
    blocos = y[:m].reshape(-1, k)
    validos = ~np.all(np.isnan(blocos), axis=1)
    bl = np.where(np.isnan(blocos), np.nanmean(blocos[validos]) if validos.any() else 0.0, blocos)
    i_min, i_max = bl.argmin(axis=1), bl.argmax(axis=1)
    base = np.arange(blocos.shape[0]) * k
    idx = np.sort(np.stack([base + np.minimum(i_min, i_max), base + np.maximum(i_min, i_max)], axis=1), axis=1).ravel()
    idx = np.concatenate([idx, np.arange(m, n)])
    return t[idx], y[idx]


def le_rodada(arq):
    """{canal: (t, y)} e a meta de um scope_*.npz; os canais finos (mais amostras que o tempo) com o tempo deles."""
    import json
    d = np.load(arq, allow_pickle=False)
    meta = json.loads(str(d["meta"])) if "meta" in d.files else {}
    if "t" not in d.files:
        raise ErroFigura(lingua.tr("figura.sem_tempo"))
    t = np.asarray(d["t"], dtype=float)
    out = {}
    for k in d.files:
        if k in ("meta", "t", "bancada"):                # bancada: o mostrador e a tendência (JSON), não um canal
            continue
        y = np.ravel(d[k]).astype(float)
        if len(y) == len(t):
            out[k] = (t, y)
        elif len(y) > len(t) > 1:                          # passo fino: n amostras por intervalo do tempo
            out[k] = (np.linspace(t[0], t[-1] + (t[-1] - t[-2]) * (1 - len(t) / len(y)), len(y)), y)
    return out, meta


def _chave_nome(nome):
    return str(nome).replace("_", "").lower()


def casa_nomes(A, F):
    """Uma rodada comparada (F) vista com os nomes da rodada A: o sinal de mesmo nome e, sem ele, o que só difere nas
    maiúsculas e nos _ (v_dc e Vdc: a rodada que veio de um .mat do MATLAB e a do MaiSim)."""
    por = {}
    for k in F:
        por.setdefault(_chave_nome(k), k)
    return {**{a: F[por[_chave_nome(a)]] for a in A if a not in F and _chave_nome(a) in por}, **F}


def _clareia(cor, f=0.45):
    from matplotlib.colors import to_rgb
    r, g, b = to_rgb(cor)
    return (r + (1 - r) * f, g + (1 - g) * f, b + (1 - b) * f)


def _unidade_tempo(t0, t1):
    """A unidade do eixo do tempo pelo fim da janela (de 10 a 10,5 ms: "ms", não "10000 µs")."""
    fim = max(abs(t0), abs(t1))
    return (1e6, "µs") if fim < 2e-3 else (1e3, "ms") if fim < 2 else (1.0, "s")


def figura(pedido, resolve=lambda rel: Path(rel), info=None):
    """O arquivo da figura (bytes, tipo MIME). pedido: {arq, rotuloA?, comparar?: [{arq, rotulo?}], t0?, t1?, paineis: [{sinais: [{canal, cor?, esp?, traco?,
    ganho?, desloc?}], ylabel?, ymin?, ymax?}], estilo: {preset, largura?, altura?, fonte?, corpo?, grade?, legenda?, pb?,
    letras?, lingua?}, formato}; um painel com legenda_xy: [x, y] (fração dos eixos, 0 a 1) põe a legenda dele nesse ponto.
    info: um dict que, se vier, recebe "eixos" — onde cada gráfico ficou ([x0, y0, largura, altura] em fração da figura) — para a
    página saber em que gráfico a pessoa clicou na prévia. resolve: o caminho de uma rodada (o servidor confere que é uma gravação permitida)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib.figure import Figure
    except ImportError as e:
        raise ErroFigura(lingua.tr("figura.sem_matplotlib")) from e
    formato = str(pedido.get("formato") or "previa")
    if formato not in FORMATOS:
        raise ErroFigura(lingua.tr("figura.formato", formato=formato))
    paineis = [p for p in pedido.get("paineis") or [] if p.get("sinais")]
    if not paineis:
        raise ErroFigura(lingua.tr("figura.sem_sinais"))
    est = dict(ESTILOS.get(str((pedido.get("estilo") or {}).get("preset") or "ieee1"), ESTILOS["ieee1"]))
    est.update({k: v for k, v in (pedido.get("estilo") or {}).items() if v not in (None, "") and k != "preset"})
    lg = est.get("lingua") if est.get("lingua") in TEXTOS else lingua.atual() if lingua.atual() in TEXTOS else "pt"
    A, meta = le_rodada(resolve(pedido["arq"]))
    # as rodadas comparadas (Marcelo, 30/10: "um + para comparar mais de 2 casos"), cada uma com o rótulo da legenda (B, C… sem um)
    comp = [c for c in (pedido.get("comparar") or ([{"arq": pedido["arqB"]}] if pedido.get("arqB") else [])) if c and c.get("arq")]
    RODADAS = [(A, str(pedido.get("rotuloA") or ("A" if comp else "")), 0)] + \
              [(casa_nomes(A, le_rodada(resolve(c["arq"]))[0]), str(c.get("rotulo") or chr(66 + i)), i + 1) for i, c in enumerate(comp[:8])]
    tudo = [v[0] for v in A.values()]
    t_ini = min(float(x[0]) for x in tudo) if tudo else 0.0
    t_fim = max(float(x[-1]) for x in tudo) if tudo else 1.0
    t0 = float(pedido["t0"]) if pedido.get("t0") is not None else t_ini
    t1 = float(pedido["t1"]) if pedido.get("t1") is not None else t_fim
    if not t1 > t0:
        raise ErroFigura(lingua.tr("figura.janela"))
    # um trecho longe do zero de um Run (a janela dos 37 min, uma captura, um "Gravar daqui"): o eixo conta desde o começo do
    # trecho ("Tempo desde 37 min 12 s (ms)"), não 2232,0001… s, em que os números do eixo nem se distinguem. A rodada com
    # fim fica como sempre: refazer a figura de um artigo dá o mesmo eixo
    ref = ref_tempo(meta, t0, t1)
    esc, ut = _unidade_tempo(t0 - ref, t1 - ref)
    largura = float(est["largura"])
    n = len(paineis)
    cols = max(1, min(3, int(est.get("colunas") or 1), n))     # gráficos por linha (Marcelo, 30/10: "2 ou 3 por linha")
    linhas = -(-n // cols)
    altura = float(est.get("altura") or min(24.0, 1.2 + est["painel"] * linhas))
    registra_fontes()
    fid = _ANTIGAS.get(est.get("fonte"), est.get("fonte"))
    fonte = FONTES.get(fid, FONTES["stix"])
    if fonte.get("precisa") and not fontes().get(fid, True):  # sem a Times (ou a Arial) instalada: a que vem com o matplotlib
        fonte = FONTES["stix" if fonte["familia"] == "serif" else "dejavu"]
    corpo = float(est.get("corpo") or 8)
    rc = {"font.family": fonte["familia"], "font.serif": fonte["lista"] + ["DejaVu Serif"], "font.sans-serif": fonte["lista"] + ["DejaVu Sans"],
          "mathtext.fontset": fonte["mat"],
          "font.size": corpo, "axes.labelsize": corpo, "xtick.labelsize": corpo * 0.92, "ytick.labelsize": corpo * 0.92,
          "legend.fontsize": corpo * 0.88, "axes.linewidth": 0.6 * corpo / 8, "xtick.major.width": 0.6 * corpo / 8,
          "ytick.major.width": 0.6 * corpo / 8, "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True,
          "ytick.right": True, "grid.color": "#c8c8c8", "grid.linewidth": 0.4 * corpo / 8, "lines.linewidth": float(est["linha"]),
          "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "path",   # (SVG: o texto em contornos, igual em qualquer máquina) "axes.unicode_minus": True,
          "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white"}
    with trava, matplotlib.rc_context(rc):
        fig = Figure(figsize=(largura * CM, altura * CM), layout="constrained")
        grade = fig.subplots(linhas, cols, sharex=True, squeeze=False)
        axs = grade.ravel()[:n]                              # na ordem da lista, linha a linha
        for ax in grade.ravel()[n:]:                         # a grade incompleta: as casas vazias somem
            ax.set_visible(False)
        for k, (ax, p) in enumerate(zip(axs, paineis)):
            nomes = []
            for j, s in enumerate(p["sinais"]):
                canal = s["canal"] if isinstance(s, dict) else str(s)
                s = s if isinstance(s, dict) else {"canal": canal}
                if canal not in A:
                    continue
                nomes.append(canal)
                cor, traco = (PB[j % len(PB)] if est.get("pb") else (s.get("cor") or f"C{j}", TRACOS.get(s.get("traco"), "-")))
                larg = float(est["linha"]) * float(s.get("esp") or 1.3) / 1.3
                ganho, desloc = float(s.get("ganho") or 1), float(s.get("desloc") or 0)
                for F, rot, i in RODADAS:                    # a A como escolhida; as outras na mesma cor, mais claras e com outro traço
                    if canal not in F:
                        continue
                    t, y = F[canal]
                    sel = (t >= t0) & (t <= t1)
                    tt, yy = envelope(t[sel], y[sel] * ganho + desloc)
                    ax.plot((tt - ref) * esc, yy, color=_clareia(cor, CLARO[(i - 1) % len(CLARO)]) if i else cor,
                            linestyle=TRACOS_COMP[(i - 1) % len(TRACOS_COMP)] if i else traco, linewidth=larg,
                            label=nome_mat(canal) + (f" ({rot.replace('$', chr(92) + '$')})" if rot else ""))
            ax.set_xlim((t0 - ref) * esc, (t1 - ref) * esc)
            if p.get("ymin") is not None or p.get("ymax") is not None:
                ax.set_ylim(p.get("ymin"), p.get("ymax"))
            yl = p.get("ylabel")
            ax.set_ylabel(rotulo_y(nomes, lg) if yl is None else yl)
            if est.get("grade", True):
                ax.grid(True)
            leg = {"melhor": "auto"}.get(est.get("legenda"), est.get("legenda") or "auto")
            letras = {True: "embaixo", False: "", None: ""}.get(est.get("letras"), est.get("letras"))
            if letras == "em_cima" and n > 1:                # em cima do gráfico, à esquerda (a legenda automática não a cobre);
                if leg == "acima":                            # com a legenda acima, dentro, no canto
                    ax.text(0.012, 0.96, f"({chr(97 + k)})", transform=ax.transAxes, va="top", ha="left")
                else:
                    ax.set_title(f"({chr(97 + k)})", loc="left", fontsize=corpo, pad=2)
            if leg != "nenhuma" and (len(nomes) > 1 or len(RODADAS) > 1):
                if leg == "acima":
                    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0, 1, 0.2), mode="expand", ncol=min(4, max(1, len(ax.lines))),
                              frameon=False, borderaxespad=0.2, handlelength=1.8)
                elif _xy(p.get("legenda_xy")):               # onde a pessoa pôs na prévia (arrastou ou clicou): o canto de
                    x, y = _xy(p.get("legenda_xy"))          # cima à esquerda da legenda exatamente nesse ponto (fração dos eixos)
                    ax.legend(loc="upper left", bbox_to_anchor=(x, y), borderaxespad=0, frameon=True, framealpha=1.0,
                              edgecolor="#bbbbbb", fancybox=False, handlelength=1.8).set_in_layout(False)   # o layout não a
                    # empurra: a legenda fica onde a pessoa soltou, e os gráficos não mudam de tamanho por causa dela
                else:                                        # automático (o canto mais livre) ou um dos quatro cantos
                    loc = {"sd": "upper right", "se": "upper left", "id": "lower right", "ie": "lower left"}.get(leg, "best")
                    ax.legend(loc=loc, frameon=True, framealpha=1.0, edgecolor="#bbbbbb", fancybox=False, handlelength=1.8)
        letras = {True: "embaixo", False: "", None: ""}.get(est.get("letras"), est.get("letras"))
        for k, ax in enumerate(axs):                         # o tempo embaixo de cada coluna (o último gráfico dela); a letra
            embaixo = f"({chr(97 + k)})" if letras == "embaixo" and n > 1 else ""   # (a), (b)… embaixo de cada um, no centro
            if k + cols >= n:                                # (o padrão IEEE; no último, logo abaixo do tempo)
                tempo = rotulo("tempo", lg) if not ref else lingua_em(lg, "figura.eixo.tempo_desde", t=f"{ref:.10g} s")   # exato: o eixo conta a partir dele
                ax.set_xlabel(f"{tempo} ({ut})" + (f"\n{embaixo}" if embaixo else ""), linespacing=1.6)
                ax.xaxis.set_tick_params(labelbottom=True)
            elif embaixo:
                ax.set_xlabel(embaixo)
        ext, tipo = FORMATOS[formato]
        buf = io.BytesIO()
        extra = {"dpi": 600} if formato in ("png", "tiff") else {"dpi": 300} if formato == "previa" else {}   # a prévia: 300 para ficar nítida ampliada na tela
        if formato == "tiff":
            extra["pil_kwargs"] = {"compression": "tiff_lzw"}
        fig.savefig(buf, format=ext, **extra)
        if info is not None:                                 # depois de salvar: o layout já posicionou os gráficos
            info["eixos"] = [[round(float(b), 4) for b in ax.get_position().bounds] for ax in axs[:n]]
            inv = fig.transFigure.inverted()                 # e a caixa de cada legenda (para arrastar na prévia), ou None
            def caixa(ax):
                lg = ax.get_legend()
                if lg is None:
                    return None
                (a, b), (c, d) = inv.transform(lg.get_window_extent())
                return [round(float(a), 4), round(float(b), 4), round(float(c - a), 4), round(float(d - b), 4)]
            info["legendas"] = [caixa(ax) for ax in axs[:n]]
    return buf.getvalue(), tipo


def _xy(v):
    """[x, y] de legenda_xy (o canto de cima à esquerda da legenda, em fração dos eixos; um pouco para fora vale: uma legenda
    ao lado do gráfico); None se não vier ou não servir."""
    try:
        x, y = (float(a) for a in v)
    except (TypeError, ValueError):
        return None
    return (x, y) if -0.5 <= x <= 1.5 and -0.5 <= y <= 1.5 else None
