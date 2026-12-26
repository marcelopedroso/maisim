"""O pacote MATLAB de uma figura do módulo Figuras (Marcelo, 23/12: os coautores usam MATLAB): um .zip com
- <nome>.mat: os dados da figura (formato v5, config/arquivo_mat.py), um struct por rodada (A e, ao comparar, B, C…), cada
  um com `t` (segundos) e um campo por sinal, na janela de tempo da figura; um sinal de passo fino (mais amostras que o
  tempo da rodada) leva o tempo dele em `t_<sinal>`; `info` diz de onde veio;
- <nome>.m: o script que carrega o .mat, redesenha a mesma figura (os mesmos gráficos, cores, traços, rótulos, letras
  (a)(b), tamanho em centímetros e fonte) e a salva com exportgraphics (PDF vetorial e PNG a 600 dpi).

Os dados vão como foram gravados (o ganho e o deslocamento de cada sinal ficam no script); só uma curva com mais de
MAX_PONTOS_MAT pontos na janela vai pelo envelope (o mínimo e o máximo de cada fatia), e o script avisa. Não usa o
matplotlib: o pedido é o mesmo do figura.figura()."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np

import arquivo_mat
import figura
import lingua

MAX_PONTOS_MAT = 1_000_000                               # por curva (8 MB cada; a figura inteira fica na memória ao montar o .zip)
TIPO = "application/zip"
TAB10 = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]   # C0…C9
TRACOS_M = {"-": "-", "--": "--", ":": ":", "-.": "-."}
TRACOS_COMP_M = ["--", ":", "-.", "--", ":"]             # as rodadas comparadas (o MATLAB só tem estes quatro traços)
FONTES_M = {"serif": "Times New Roman", "sans-serif": "Arial"}
LEGENDAS_M = {"sd": "northeast", "se": "northwest", "id": "southeast", "ie": "southwest"}


def _rgb(cor):
    """[r, g, b] de 0 a 1 de uma cor do pedido: #rrggbb, #rgb ou C0…C9 (a paleta do matplotlib); o que não der, preto."""
    c = str(cor or "").strip()
    m = re.fullmatch(r"C(\d+)", c)
    if m:
        c = TAB10[int(m.group(1)) % 10]
    if re.fullmatch(r"#[0-9a-fA-F]{3}", c):
        c = "#" + "".join(x * 2 for x in c[1:])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        return (0.0, 0.0, 0.0)
    return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _clareia(rgb, f):
    return tuple(x + (1 - x) * f for x in rgb)


def _txt(s):
    """Um texto do MATLAB entre aspas simples (numa linha só)."""
    return "'" + re.sub(r"[\r\n]+", " ", str(s)).replace("'", "''") + "'"


def _esc_tex(s):
    """Um texto qualquer para o interpretador 'tex' do MATLAB: o que ele leria como comando sai como está escrito."""
    return re.sub(r"([\\_^{}])", r"\\\1", str(s))


def nome_tex(canal):
    """O nome com a notação do MaiSim para o interpretador 'tex' do MATLAB: v_o → {\\itv}_{o}, Tj_IGBT1 → Tj_{IGBT1},
    theta → \\theta; o que não é um nome simples fica como texto."""
    m = figura.RE_NOME.match(str(canal))
    if not m:
        return _esc_tex(canal)
    base, sub = m.group(1), [s for s in m.group(2).split("_") if s]
    b = "\\" + base if base.lower() in figura.GREGAS and base.islower() else ("{\\it" + base + "}" if len(base) == 1 else base)
    return b + ("_{" + ",".join(sub) + "}" if sub else "")


def rotulo_y(sinais, lg):
    """O rótulo do eixo Y, como o figura.rotulo_y, em 'tex'."""
    us = {figura.unidade(s) for s in sinais}
    u = us.pop() if len(us) == 1 else ""
    if len(sinais) == 1:
        return f"{nome_tex(sinais[0])} ({u})" if u else nome_tex(sinais[0])
    return f"{figura.rotulo(figura.GRANDEZAS[u], lg)} ({u})" if u in figura.GRANDEZAS else ""


def _rotulo(texto):
    """(texto, interpretador) de um rótulo escrito pela pessoa: com $…$ (a matemática do matplotlib), 'latex'; senão 'tex'."""
    return (str(texto), "latex") if "$" in str(texto) else (str(texto), "tex")


def _num(x):
    return f"{float(x):.10g}"


def pacote(pedido, resolve=lambda rel: Path(rel)):
    """(bytes do .zip, tipo MIME). pedido: o do figura.figura(), mais "nome" (o nome dos arquivos, sem extensão)."""
    paineis = [p for p in pedido.get("paineis") or [] if p.get("sinais")]
    if not paineis:
        raise figura.ErroFigura(lingua.tr("figura.sem_sinais"))
    est = dict(figura.ESTILOS.get(str((pedido.get("estilo") or {}).get("preset") or "ieee1"), figura.ESTILOS["ieee1"]))
    est.update({k: v for k, v in (pedido.get("estilo") or {}).items() if v not in (None, "") and k != "preset"})
    lg = est.get("lingua") if est.get("lingua") in figura.TEXTOS else lingua.atual() if lingua.atual() in figura.TEXTOS else "pt"
    A, meta = figura.le_rodada(resolve(pedido["arq"]))
    comp = [c for c in (pedido.get("comparar") or ([{"arq": pedido["arqB"]}] if pedido.get("arqB") else [])) if c and c.get("arq")]
    rodadas = [(A, str(pedido.get("rotuloA") or ("A" if comp else "")), "A")] + \
              [(figura.casa_nomes(A, figura.le_rodada(resolve(c["arq"]))[0]), str(c.get("rotulo") or chr(66 + i)), chr(66 + i)) for i, c in enumerate(comp[:8])]
    tudo = [v[0] for v in A.values()]
    t_ini = min(float(x[0]) for x in tudo) if tudo else 0.0
    t_fim = max(float(x[-1]) for x in tudo) if tudo else 1.0
    t0 = float(pedido["t0"]) if pedido.get("t0") is not None else t_ini
    t1 = float(pedido["t1"]) if pedido.get("t1") is not None else t_fim
    if not t1 > t0:
        raise figura.ErroFigura(lingua.tr("figura.janela"))
    ref = figura.ref_tempo(meta, t0, t1)                     # um trecho longe do zero de um Run: o eixo conta desde o começo dele
    esc, ut = figura._unidade_tempo(t0 - ref, t1 - ref)
    nome = arquivo_mat.nome_valido(pedido.get("nome") or "figura_maisim", "figura")   # o script chama-se pelo nome: um nome do MATLAB

    # ---- os dados: um struct por rodada, só com os sinais da figura, na janela
    canais = []
    for p in paineis:
        for s in p["sinais"]:
            c = s["canal"] if isinstance(s, dict) else str(s)
            if c in A and c not in canais:
                canais.append(c)
    if not canais:
        raise figura.ErroFigura(lingua.tr("figura.sem_sinais"))
    campos = arquivo_mat.nomes_validos(canais, usados=["t"])
    campos_t = arquivo_mat.nomes_validos(["t_" + campos[c] for c in canais], usados=["t", *campos.values()])
    variaveis, onde, reduzido = {}, {}, False                # onde[(letra, canal)] = (campo do tempo, campo do sinal)
    for F, _rot, letra in rodadas:
        tempos = [F[c][0] for c in canais if c in F]
        if not tempos:
            continue
        base = min(tempos, key=len)                          # o tempo da rodada (o de passo fino tem mais amostras)
        S = {}
        for c in canais:
            if c not in F:
                continue
            t, y = F[c]
            sel = (t >= t0) & (t <= t1)
            tt, yy = t[sel], y[sel]
            proprio = t is not base and not (len(t) == len(base) and np.array_equal(t, base))
            if len(yy) > MAX_PONTOS_MAT:                     # grande demais: o envelope, com o tempo dele
                tt, yy = figura.envelope(tt, yy, MAX_PONTOS_MAT)
                proprio = reduzido = True
            if proprio:
                ct = campos_t["t_" + campos[c]]
                S[ct] = tt
            else:
                ct = "t"
                S.setdefault("t", tt)
            S[campos[c]] = yy
            onde[(letra, c)] = (ct, campos[c])
        variaveis[letra] = dict(sorted(S.items(), key=lambda kv: kv[0] != "t"))   # o t primeiro
    variaveis["info"] = {"origem": "MaiSim (maisim.org)", "rodada": Path(str(pedido.get("arq") or "")).name,
                         "modelo": str(meta.get("modelo") or "") if isinstance(meta, dict) else "",
                         "t0": t0, "t1": t1, "t_ref": ref, "unidade_t": "s",
                         "sinais": "; ".join(f"{campos[c]} = {c}" for c in canais)}
    mat = arquivo_mat.conteudo(variaveis, "MaiSim")

    # ---- o script
    with lingua.com(lg):
        T = lambda k, **kw: lingua.tr(f"figura.m.{k}", **kw)   # noqa: E731
        L = [f"% {T('titulo', nome=nome)}", f"% {T('dados', mat=nome + '.mat')}", f"% {T('versao')}"]
        if reduzido:
            L.append(f"% {T('reduzido', n=MAX_PONTOS_MAT)}")
        tempo = figura.rotulo("tempo", lg) if not ref else lingua.tr("figura.eixo.tempo_desde", t=f"{ref:.10g} s")
    n = len(paineis)
    cols = max(1, min(3, int(est.get("colunas") or 1), n))
    linhas = -(-n // cols)
    largura = float(est["largura"])
    altura = float(est.get("altura") or min(24.0, 1.2 + est["painel"] * linhas))
    fid = figura._ANTIGAS.get(est.get("fonte"), est.get("fonte"))
    fonte = FONTES_M[figura.FONTES.get(fid, figura.FONTES["stix"])["familia"]]
    corpo = float(est.get("corpo") or 8)
    leg = {"melhor": "auto"}.get(est.get("legenda"), est.get("legenda") or "auto")
    letras = {True: "embaixo", False: "", None: ""}.get(est.get("letras"), est.get("letras"))
    L += ["", "aqui = fileparts(mfilename('fullpath'));", f"S = load(fullfile(aqui, {_txt(nome + '.mat')}));", "",
          f"fig = figure('Units', 'centimeters', 'Position', [2 2 {_num(largura)} {_num(altura)}], 'Color', 'w');",
          f"tl = tiledlayout(fig, {linhas}, {cols}, 'TileSpacing', 'compact', 'Padding', 'compact');",
          f"ax = gobjects({n}, 1);"]
    manuais = []
    for k, p in enumerate(paineis):
        a = f"ax({k + 1})"
        L += ["", f"% ({chr(97 + k)})", f"{a} = nexttile(tl);", f"hold({a}, 'on');"]
        nomes, nlinhas = [], 0
        for j, s in enumerate(p["sinais"]):
            canal = s["canal"] if isinstance(s, dict) else str(s)
            s = s if isinstance(s, dict) else {"canal": canal}
            if canal not in A:
                continue
            nomes.append(canal)
            if est.get("pb"):
                cor, traco = figura.PB[j % len(figura.PB)]
            else:
                cor, traco = s.get("cor") or f"C{j}", figura.TRACOS.get(s.get("traco"), "-")
            rgb = _rgb(cor)
            larg = float(est["linha"]) * float(s.get("esp") or 1.3) / 1.3
            ganho, desloc = float(s.get("ganho") or 1), float(s.get("desloc") or 0)
            for i, (_F, rot, letra) in enumerate(rodadas):
                if (letra, canal) not in onde:
                    continue
                ct, cy = onde[(letra, canal)]
                y = f"S.{letra}.{cy}" + (f" * {_num(ganho)}" if ganho != 1 else "") + (f" + {_num(desloc)}" if desloc else "")
                x = f"S.{letra}.{ct}"
                if ref:
                    x = f"({x} - {_num(ref)})"
                x += f" * {_num(esc)}" if esc != 1 else ""
                c = _clareia(rgb, figura.CLARO[(i - 1) % len(figura.CLARO)]) if i else rgb
                tr_ = TRACOS_COMP_M[(i - 1) % len(TRACOS_COMP_M)] if i else TRACOS_M.get(traco, "-")
                rotulo = nome_tex(canal) + (f" ({_esc_tex(rot)})" if rot else "")
                L.append(f"plot({a}, {x}, {y}, 'Color', [{c[0]:.4f} {c[1]:.4f} {c[2]:.4f}], 'LineStyle', '{tr_}', "
                         f"'LineWidth', {_num(larg)}, 'DisplayName', {_txt(rotulo)});")
                nlinhas += 1
        L.append(f"xlim({a}, [{_num((t0 - ref) * esc)} {_num((t1 - ref) * esc)}]);")
        if p.get("ymin") is not None or p.get("ymax") is not None:
            lim = lambda v, inf: _num(v) if v is not None else inf   # noqa: E731
            L.append(f"ylim({a}, [{lim(p.get('ymin'), '-Inf')} {lim(p.get('ymax'), 'Inf')}]);")
        yl, interp = (rotulo_y(nomes, lg), "tex") if p.get("ylabel") is None else _rotulo(p["ylabel"])
        if yl:
            L.append(f"ylabel({a}, {_txt(yl)}, 'Interpreter', '{interp}');")
        embaixo = f"({chr(97 + k)})" if letras == "embaixo" and n > 1 else ""
        if k + cols >= n:                                    # o tempo embaixo de cada coluna; a letra, logo abaixo dele
            tx = _esc_tex(f"{tempo} ({ut})")
            L.append(f"xlabel({a}, " + (f"{{{_txt(tx)}, {_txt(embaixo)}}}" if embaixo else _txt(tx)) + ", 'Interpreter', 'tex');")
        else:
            L.append(f"set({a}, 'XTickLabel', []);")
            if embaixo:
                L.append(f"xlabel({a}, {_txt(embaixo)}, 'Interpreter', 'tex');")
        if letras == "em_cima" and n > 1:
            L += [f"title({a}, {_txt(f'({chr(97 + k)})')}, 'FontWeight', 'normal', 'Interpreter', 'tex');",
                  f"set({a}, 'TitleHorizontalAlignment', 'left');"]
        if leg != "nenhuma" and (len(nomes) > 1 or len(rodadas) > 1) and nlinhas:
            xy = figura._xy(p.get("legenda_xy"))
            if leg == "acima":
                L.append(f"lg{k + 1} = legend({a}, 'Location', 'northoutside', 'Orientation', 'horizontal', 'Box', 'off', 'Interpreter', 'tex');")
            elif xy:
                L.append(f"lg{k + 1} = legend({a}, 'Interpreter', 'tex');")
                manuais.append((k + 1, xy))
            else:
                L.append(f"lg{k + 1} = legend({a}, 'Location', '{LEGENDAS_M.get(leg, 'best')}', 'Interpreter', 'tex');")
    L += ["", f"set(ax, 'FontName', {_txt(fonte)}, 'FontSize', {_num(corpo)}, 'Box', 'on', 'TickDir', 'in', 'LineWidth', {_num(0.6 * corpo / 8)}, "
              f"'XGrid', '{'on' if est.get('grade', True) else 'off'}', 'YGrid', '{'on' if est.get('grade', True) else 'off'}');",
          "linkaxes(ax, 'x');"]
    if manuais:                                              # a legenda que a pessoa pôs na prévia: o canto de cima à esquerda
        L += ["", "drawnow;"]                                # nesse ponto do gráfico (fração dos eixos)
        for k, (x, y) in manuais:
            L += [f"pa = get(ax({k}), 'Position'); pl = get(lg{k}, 'Position');",
                  f"set(lg{k}, 'Position', [pa(1) + {_num(x)} * pa(3), pa(2) + {_num(y)} * pa(4) - pl(4), pl(3), pl(4)]);"]
    L += ["", f"exportgraphics(fig, fullfile(aqui, {_txt(nome + '.pdf')}), 'ContentType', 'vector');",
          f"exportgraphics(fig, fullfile(aqui, {_txt(nome + '.png')}), 'Resolution', 600);", ""]
    script = "\n".join(L)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(nome + ".mat", mat)
        z.writestr(nome + ".m", script.encode("utf-8"))   # UTF-8, o padrão do MATLAB desde a R2020a
    return buf.getvalue(), TIPO
