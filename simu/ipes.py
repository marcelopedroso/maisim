"""Leitor de .ipes (GeckoCIRCUITS) para o desenho do circuito no /maisim/simu: folhas (a principal e a de cada
subcircuito), elementos com tipo, posição, orientação, parâmetros e terminais, e fios. Coordenadas na grade do Gecko.

Regras do Gecko (código em MDPGeckoCIRCUITS, ch.technokrat.gecko.geckocircuits.circuit):
- orientação (ComponentDirection): 503 norte→sul, 501 sul→norte, 502 oeste→leste, 504 leste→oeste;
- elemento de dois pinos (TerminalTwoPortComponent): terminais no centro ± 2 na direção da orientação;
- bloco de controle (TerminalRelativePosition, orientação 503): entrada i em (x − d_e, y + i), saída j em (x + d_s, y + j);
  d_e e d_s dependem do tipo de bloco (1 a 4; AND, NOT e DELAY têm saída em x + 1); aqui, a menor distância em que os
  terminais encostam numa ponta de fio (sem fio, 2);
- fio de um ponto só é sobra do editor e fica de fora; ponta solta de fio com rótulo é ligação por rótulo (vale no Gecko);
- variáveis globais (Tools > Parameters): optimizerName[] / optimizerValue[]; um parâmetro ligado a uma variável ($La …)
  vale o da variável, que é o que o Gecko mostra e usa; o valor guardado no próprio elemento pode estar velho.
- subcircuito (SubcircuitBlock): retângulo de (x − ½, y − ½) com blockSizeX × blockSizeY; cada terminal da folha de
  dentro diz o lado (EnumTerminalLocation: 0 cima, 1 esquerda, 2 direita, 3 baixo) e a posição vira proporcional
  (ex.: esquerda → (−1, ⌊blockSizeY · y_dentro / worksheetSizeY⌋)).
"""
import gzip
import io
import json
import re
import time
import zlib
from collections import Counter
from pathlib import Path

LK = {1: "R", 2: "L", 3: "C", 4: "U", 5: "I", 6: "D", 7: "S", 8: "THYR", 9: "MOSFET", 10: "IGBT", 29: "TERM"}
CONTROL = {1: "VOLT", 2: "AMP", 3: "CONST", 4: "SIGNAL", 5: "SCOPE", 6: "GATE", 7: "GAIN", 12: "ADD", 13: "SUB",
           18: "NOT", 19: "AND", 25: "DELAY", 45: "GE", 78: "TERM"}
DOIS_PINOS = {"R", "L", "C", "U", "I", "D", "S", "IGBT", "MOSFET", "THYR"}
# o terminal de subcircuito dos outros domínios (o THERM_TERMINAL e o RELUCTANCE_TERMINAL; servidor.TERMINAIS_SUB) também é
# um "TERM": ganha o pino e vira borne do bloco SUBCIRCUIT, como o do circuito e o do controle (antes a rede térmica que
# atravessava um subcircuito ficava com as pontas soltas e o bloco sem o pino térmico)
TERM_OUTROS = {("THERM", 49), ("REL", 30), ("RELUCTANCE", 30)}
# catálogo da paleta (catalogo_gecko.py): (família do enum, código) → nome curto e nome exibido; LK, THERM e REL
# compartilham o enum CircuitTyp, CONTROL é o ControlTyp, SPECIAL o SpecialTyp
FAMILIA = {"LK": "C", "THERM": "C", "REL": "C", "RELUCTANCE": "C", "CONTROL": "K", "SPECIAL": "S"}
CATALOGO = {}
try:
    for _a in json.loads((Path(__file__).parent / "static" / "catalogo.json").read_text())["abas"]:
        for _i in _a["itens"]:                    # typ_enum: o que grava o código de outro (Data from File: o do SIGNAL)
            if "typ_enum" not in _i:
                CATALOGO[(FAMILIA.get(_i["dom"], _i["dom"]), _i["typ"])] = (_i["id"], _i["nome"])
except (OSError, ValueError, KeyError):
    pass
# geometria dos terminais tirada do próprio Gecko (motor/src/maisim/MaiSimGeometria.java → geometria_gecko.json): por id do tipo,
# (_posX, _posY) crus de cada entrada e saída; o ponto na folha é a conta de TerminalRelativePosition.getPointFromDirection
GEOMETRIA = {}
try:
    GEOMETRIA = {g["id"]: g for g in json.loads((Path(__file__).parent / "geometria_gecko.json").read_text()) if "erro" not in g}
except (OSError, ValueError, KeyError):
    pass


# as entradas que o bloco ganha com useExternal (setExpanded do Gecko; a tabela acima é a do bloco recém-criado, sem elas):
# SIGNAL (ReglerSignalSource): TerminalControlInput(this, -1, -XIN.size() - 2) → as 5 em (x − 1, y + 2 … y + 6), na ordem do
# SignalCalculatorExternalWrapper (amplitude, f, offset, fase, d); LIMIT: (-1, -XIN.size() - 1) → min e max em y + 2, y + 3;
# HYS: (-1, -2) → h em y + 2
EXTERNAS = {"SIGNAL": [(-1, -2), (-1, -3), (-1, -4), (-1, -5), (-1, -6)], "LIMIT": [(-2, 0), (-1, -2), (-1, -3)], "HYS": [(-2, 0), (-1, -2)]}


def ponto_gecko(e, px, py):
    """Ponto na folha de um terminal com posição relativa (px, py), na orientação do elemento (como o Gecko calcula)."""
    x, y, d = e["x"], e["y"], e["dir"]
    return {504: (x + py, y + px), 501: (x - px, y + py), 502: (x - py, y - px)}.get(d, (x + px, y - py))


def _relativos(lista, n):
    """As n posições relativas: as da tabela e, se o bloco tem mais terminais (soma com 3 entradas…), o mesmo passo das últimas."""
    out = [tuple(p) for p in lista[:n]]
    while len(out) < n:
        if len(out) >= 2:
            (a, b), (c, d) = out[-2], out[-1]
            out.append((2 * c - a, 2 * d - b))
        elif out:
            out.append((out[-1][0], out[-1][1] - 1))
        else:
            out.append((0, -len(out)))
    return out


# parâmetros com nome legível no .ipes (o resto fica de fora do desenho)
NOMES = ["resistance", "inductance", "capacitance", "initialCurrent", "initialValue", "amplitude", "frequency", "phaseDegrees",
         "dcValue", "offset", "onResistance", "offResistance", "constantValue", "k", "typQuelle", "amplitudeAC", "frequenz",
         "anteilDC", "phase", "tastverhaeltnis", "uForward", "rOn", "rOff", "delayTime", "blockSizeX", "blockSizeY",
         "worksheetSizeX", "worksheetSizeY", "terminalLocation", "sourceType", "windings1", "windings2", "windingsRatio", "reversed"]
# e os dos blocos de controle (só no domínio CONTROL: o valor embaixo do bloco e a dica, no simu.js; v0.3.1): PI (r0 = Kp,
# a1 = Ki, T_Value só de exibição), PT1/PT2 (T, a1), INT (a1, y0, min, max), PD (a1), HYS (h), LIMIT (minLimit, maxLimit),
# DELAY (tDelay), SDFT (windowSpan, freq_1), TF (constant), THYRISTOR_CONTROL (onTime, initFreq, phaseShift)
NOMES_CONTROLE = ["r0", "a1", "T", "T_Value", "y0", "min", "max", "h", "minLimit", "maxLimit", "tDelay", "windowSpan", "freq_1",
                  "constant", "onTime", "initFreq", "phaseShift"]


def _rotulos(v):
    """'/a/NIX_NIX_NIX/b' → ['a', '', 'b']; vazio → []."""
    v = (v or "").strip()
    return [] if not v else ["" if r == "NIX_NIX_NIX" else r for r in v.split("/")[1:]]


def _coefs(v):
    """Uma linha de números do .ipes ("1.0 0.001 0.0 …") → a lista sem os zeros do fim ([0.0] se nula; None se não der)."""
    try:
        p = [float(x) for x in (v or "").split()]
    except ValueError:
        return None
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p or None


# o .ipes comprimido (gzip) aberto em pedaços, com teto: o maior circuito de verdade tem dezenas de MB descomprimido; um
# arquivo pequeno que se abre em gigabytes (vindo de outra pessoa, num .msd ou num compartilhado) para no teto
MAX_IPES = 256 * 2**20


class IpesGrande(ValueError):
    def __init__(self, maximo):
        import sys
        for p in (Path(__file__).resolve().parents[1] / "config", Path(__file__).resolve().parent):   # lingua e textos
            if str(p) not in sys.path:
                sys.path.append(str(p))
        import lingua
        import textos  # noqa: F401
        super().__init__(lingua.tr("ipes.grande", mb=maximo // 2**20))


PEDACO = 2**20


def descomprime(b, maximo=None):
    """O gzip (bytes) descomprimido aos pedaços de 1 MiB: passou de maximo, IpesGrande (sem chegar a ocupar mais que isso;
    um read(maximo) reservaria os maximo bytes de uma vez, a cada leitura). Os erros de um gzip cortado ou estragado são os
    do gzip.decompress (EOFError, gzip.BadGzipFile, zlib.error): quem lê decide (o _texto espera o Gecko terminar de gravar)."""
    maximo = MAX_IPES if maximo is None else maximo
    partes, n = [], 0
    with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:
        while p := f.read(PEDACO):
            n += len(p)
            if n > maximo:
                raise IpesGrande(maximo)
            partes.append(p)
    return b"".join(partes)


def _texto(caminho):
    """O texto do .ipes (gzip ou não). Um gzip cortado é o Gecko ainda gravando (no Windows, o arquivo às vezes é lido
    logo antes de ele terminar): espera um pouco e lê de novo, por até ~3 s."""
    for k in range(30):
        with open(caminho, "rb") as f:
            b = f.read()
        if b[:2] != b"\x1f\x8b":
            return b.decode("utf-8", errors="replace")
        try:
            return descomprime(b).decode("utf-8", errors="replace")
        except (EOFError, gzip.BadGzipFile, zlib.error):
            if k == 29:
                raise
            time.sleep(0.1)


def le(caminho):
    t = _texto(caminho)
    t = t.replace("\r", "")
    elementos, fios, pontos = [], [], []
    nomes = re.search(r"\noptimizerName\[\] ([^\n]*)", t)
    valores = re.search(r"\noptimizerValue\[\] ([^\n]*)", t)
    globais = {}
    if nomes and valores:
        for n, v in zip(nomes.group(1).strip().split("/")[1:], valores.group(1).split()):
            try:
                globais[n] = float(v)
            except ValueError:
                pass
    for pref, tag, corpo in re.findall(r"\n(\w+) \(\d+\)\n<(Element\w+)>\n(.*?)<\\\2>", t, re.S):
        d = {}
        for linha in corpo.split("\n"):
            if " " in linha:
                k, v = linha.split(" ", 1)
                d.setdefault(k, v)
        dom = tag[len("Element"):]                  # LK, CONTROL, SPECIAL, THERM …
        typ = int(d.get("typ", -1))
        cat = CATALOGO.get((FAMILIA.get(dom, dom), typ)) or (CATALOGO.get(("S", typ)) if dom == "CONTROL" and typ == 70 else None) \
            or (None, None)                         # a caixa de texto (TEXTFIELD, do SpecialTyp) é gravada como ElementCONTROL 70
        tipo = (LK if dom == "LK" else CONTROL if dom == "CONTROL" else {27: "SUBCIRCUIT"} if dom == "SPECIAL" else {}).get(typ) \
            or ("TERM" if (dom, typ) in TERM_OUTROS else None) or cat[0] or f"{dom}{typ}"
        par = {}
        for k in NOMES + (NOMES_CONTROLE if dom == "CONTROL" else []):
            if k in d:
                try:
                    par[k] = float(d[k])
                except ValueError:
                    pass
        for k, v in d.items():                      # nome do parâmetro ($Lf …), quando o valor vem de uma variável
            if k.endswith("$ParameterName") and v.strip() not in ("", "NIX_NIX_NIX"):
                base, var = k.split("$")[0], v.strip()
                par[base + "_var"] = var
                if var in globais:                  # vale o da variável global (o do elemento pode estar velho)
                    if base in par and par[base] != globais[var]:
                        par[base + "_guardado"] = par[base]
                    par[base] = globais[var]
        elementos.append(dict(dom=dom, typ=typ, tipo=tipo, nome=d.get("idStringDialog", "?"), x=int(d.get("x", 0)),
                              y=int(d.get("y", 0)), dir=int(d.get("orientierung", 503)), folha=d.get("parentSheetIdentifier", "0"),
                              uid=d.get("uniqueObjectIdentifier", ""), entradas=_rotulos(d.get("labelAnfangsKnoten[]")),
                              saidas=_rotulos(d.get("labelEndKnoten[]")), mede=_rotulos(d.get("parameterString[]"))[:2],
                              txt=[float(d.get("dxTxt", 0) or 0), float(d.get("dyTxt", 0) or 0)], par=par,
                              id_gecko=cat[0], nome_tipo=cat[1], ativo=d.get("enabledShorted", "1").strip() == "1",
                              curto=d.get("enabledShorted", "1").strip() == "2", bruto=_bruto(corpo, d)))   # Gecko: 0 desativado, 1 ativo, 2 em curto
        if dom == "CONTROL" and cat[0] == "VIEWMOT":    # a grandeza interna da máquina (parameterString: máquina+grandeza, máquina, grandeza)
            ps = _rotulos(d.get("parameterString[]")) + ["", "", ""]
            elementos[-1]["grandeza"] = ps[2] if ps[2] != "0" else ""
        mv = re.search(r"<Verluste>.*?\nverlustTyp[ \t]+(\d+)", corpo, re.S)   # o modo de perda do semicondutor: 1 simples, 2 detalhado
        if mv:                                                                 # (as curvas do .scl; aí uF/rON/k_on/k_off não valem)
            elementos[-1]["perda_modo"] = int(mv.group(1))
        if dom == "CONTROL" and cat[0] == "TF":       # a TF: o numerador e o denominador (crescentes, sem os zeros do fim; tf.py)
            tf = {k: _coefs(d.get(c)) for k, c in (("num", "nominatorPolynom"), ("den", "denominatorPolynom"))}
            if tf["num"] is not None and tf["den"] is not None:
                elementos[-1]["tf"] = tf
        if dom == "CONTROL" and cat[0] == "TEXT":      # a caixa de texto: o título (o Gecko só a edita na janela dele)
            elementos[-1]["titulo"] = "" if d.get("title_string", "").strip() == "NIX_NIX_NIX" else d.get("title_string", "").strip()
        if "losscomp" in d:                         # o FLOW: que perda ele mede (total, conduction, switching; LossComponent do Gecko)
            elementos[-1]["losscomp"] = d["losscomp"].strip()
    for dom, corpo in re.findall(r"\nverbindung(\w+)\s+\(\d+\)\n<Verbindung>\n(.*?)<\\Verbindung>", t, re.S):
        d = dict(l.split(" ", 1) for l in corpo.split("\n") if " " in l)
        xs, ys = list(map(int, d.get("x[]", "").split())), list(map(int, d.get("y[]", "").split()))
        rot = d.get("label", "NIX_NIX_NIX").strip()
        w = dict(dom=dom, pts=list(zip(xs, ys)), rotulo="" if rot == "NIX_NIX_NIX" else rot, folha=d.get("parentSheetIdentifier", "0").strip())
        if d.get("connectorType", "").strip() == "2":   # o de relutância: no arquivo, um verbindungLK como os outros
            w["magnetico"] = True
        if d.get("enabledShorted", "1").strip() == "0":  # desativado no Gecko: fora da netlist
            w["ativo"] = False
        if len(xs) < 2:                                 # sobra do editor (fio de um ponto): não se desenha, mas liga dois fios que se cruzam ali
            if xs and dom == "LK":
                pontos.append(dict(w, antes=sum(1 for f in fios if f["dom"] == "LK" and f["folha"] == w["folha"])))
            continue
        fios.append(w)
    sim = {}                                            # Δt e tempo final guardados no arquivo (os da última rodada no Gecko)
    for chave, campo in (("dt", "dt"), ("tDURATION", "tfim")):
        m = re.search(rf"\n{chave} ([^\n]+)", t)
        try:
            sim[campo] = float(m.group(1)) if m else None
        except ValueError:
            sim[campo] = None
    sim = sim if all(v and v > 0 for v in sim.values()) else {}
    solver = solver_do_texto(t)                         # o método de integração (solverType), à parte: 0 é um valor válido
    if solver is not None:
        sim["solver"] = solver
    # as variáveis globais e o Δt/tempo final voltam junto (não como atributo da função: duas leituras ao mesmo tempo, nos
    # pedidos simultâneos do servidor, trocariam os de um modelo pelos de outro)
    return elementos, fios, dict(globais=globais, simulacao=sim, pontos=pontos)


# o solverType do .ipes (DatenSpeicher do Gecko; o SolverType.getOldGeckoIndex): 0 Euler implícito (backward-euler), 1 trapézio
# (trapezoidal), 2 Gear (gear-shichman, BDF2). O Gecko só o lê ao abrir o arquivo (e cada componente guarda o seu ao nascer):
# não há chamada remota para trocar — quem troca reescreve a linha e reabre o arquivo (servidor.aplica_solver)
SOLVERS = {0: "backward-euler", 1: "trapezoidal", 2: "gear-shichman"}
SOLVER_LINHA = r"\nsolverType[ \t]+(-?\d+)[ \t]*(?=\r?\n|$)"   # a mesma linha para ler e para trocar (com ou sem \r)


def solver_valido(v):
    """O solverType pedido (0, 1, 2) ou None: só inteiros (True, 1.9 e "1.5" não valem; "1" vale, como vem de um formulário)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, str) and re.fullmatch(r"\s*-?\d+\s*", v):
        v = int(v)
    return v if isinstance(v, int) and v in SOLVERS else None


def solver_do_texto(t):
    """O solverType do texto de um .ipes (0, 1, 2) ou None (ausente ou desconhecido)."""
    m = re.search(SOLVER_LINHA, t)
    return int(m.group(1)) if m and int(m.group(1)) in SOLVERS else None


def troca_solver(t, solver):
    """O texto do .ipes com o solverType trocado (ou acrescentado depois do dt, num arquivo que não o tem)."""
    if re.search(SOLVER_LINHA, t):
        return re.sub(SOLVER_LINHA, f"\nsolverType {int(solver)}", t, count=1)
    return re.sub(r"(\ndt [^\n]*)", rf"\1\nsolverType {int(solver)}", t, count=1)


# os da rede térmica com terminal à vista (THERM; geometria_gecko.json): Rth, Cth, DT (temperatura definida) e HEAT-SOURCE têm
# dois, como os de dois pinos do circuito ({"dist": ±2}, na orientação do elemento); o Pv (perda do componente) só a saída
# ({"dist": 2, "dir": 502}: sempre à direita, qualquer que seja a orientação) e o TREF só a entrada ({"dist": -1, "dir": 503}:
# um acima); o outro lado dos dois é o zero térmico ({"fixo": THERMAL_ZERO}), invisível — fica de fora
TERMICOS = {"Rth", "Cth", "DT", "HEAT-SOURCE", "Pv", "TREF"}
DIRECAO = {503: (0, 1), 501: (0, -1), 502: (1, 0), 504: (-1, 0)}    # getPointFromDirection: o sentido de + dist


def _termicos(e):
    """[(x, y, rótulo)] dos terminais de um elemento térmico, onde o Gecko os põe (ver TERMICOS)."""
    geo, out = GEOMETRIA.get(e.get("id_gecko")) or {}, []
    for lista, rots in ((geo.get("entradas") or [], e["entradas"]), (geo.get("saidas") or [], e["saidas"])):
        for k, g in enumerate(lista):
            if not isinstance(g, dict) or "dist" not in g:
                continue
            sx, sy = DIRECAO.get(g.get("dir", e["dir"]), (0, 1))
            out.append((e["x"] + sx * g["dist"], e["y"] + sy * g["dist"], rots[k] if k < len(rots) else ""))
    return out


# as máquinas (Motor & EMI; geometria_gecko.json): os terminais em posição relativa, como os blocos de controle (ponto_gecko
# na orientação). M-DC: entradas armadura + (−2, 0) e campo + (−2, 2), saídas armadura − (2, 0) e campo − (−2, 1); PM-DC só
# a armadura; PMSM e IM-CAGE as três fases em (−2, 1), (−2, 0), (−2, −1). Sem eixo mecânico: o torque de carga é um sinal de
# controle pelo rótulo (parameterString[0], AbstractMotor) e as grandezas internas saem pelo VIEWMOT
MOTORES = {"M-DC", "PM-DC", "PMSM", "IM-CAGE", "SM-SAL", "SM-RO", "IM", "IM-SAT"}
# o transformador ideal do Gecko (IdealTransformer, LK_TRANS): os 4 bornes da geometria do Gecko e a relação de espiras
# (windings1 : windings2; o windingsRatio é a conta, guardada pelo Gecko). Até 11/2026 ele aparecia sem bornes no MaiSim
TRAFOS = {"Trans"}
# o que o VIEWMOT lê de cada uma (getParameterStringIntern do Gecko, o texto exato que vai no parameterString[2])
TRIFASICAS = ["isa [A]", "isb [A]", "isc [A]", "omega", "n [rpm]", "theta [rad]", "Tel [Nm]"]
GRANDEZAS_MOTOR = {"M-DC": ["ia [A]", "ie [A]", "omega", "n [rpm]", "phi [Vs]", "emf [V]", "Tel [Nm]", "theta [rad]"],
                   "PM-DC": ["ia [A]", "omega", "n [rpm]", "emf [V]", "Tel [Nm]", "theta [rad]"],
                   **{k: TRIFASICAS for k in ("PMSM", "IM-CAGE", "SM-SAL", "SM-RO", "IM", "IM-SAT")}}


def _dois_pinos(e):
    x, y, s = e["x"], e["y"], {503: (0, 1), 501: (0, -1), 502: (1, 0), 504: (-1, 0)}.get(e["dir"], (0, 1))
    return [(x - 2 * s[0], y - 2 * s[1]), (x + 2 * s[0], y + 2 * s[1])]


# o que o Gecko muda sozinho ao regravar um modelo sem edição (medido em 18/10 nos modelos 01, 03 e no exemplo do buck):
# o vetor parameter[] (estados internos da simulação), as janelas de scope dele e os valores de campos ligados a variáveis
# globais (a variável é comparada à parte); e os desenhos de texto (dx/dyTxt) não são do circuito
VOLATEIS = ("parameter[]", "saveScreen", "savedSignalNames", "dxTxt", "dyTxt")


def _bruto(corpo, d):
    """Todas as linhas do bloco do elemento, menos as voláteis: é o que a comparação "Gecko × arquivo" (mudanças não
    salvas) usa — enxerga qualquer campo (tensão inicial, queda do diodo, limites, o que o medidor mede, desativado…)."""
    ligados = {k.split("$")[0] for k, v in d.items() if k.endswith("$ParameterName") and v.strip() not in ("", "NIX_NIX_NIX")}
    return tuple(sorted(x.rstrip() for x in corpo.split("\n") if x.strip() and not x.startswith(VOLATEIS)
                        and x.split(" ", 1)[0] not in ligados))


MARCA_CI = re.compile(r"MaiSim CI: ([A-Za-z0-9_\-]{1,40})\Z")


def ci_da_folha(elementos):
    """O id do CI do MaiSim cuja folha é esta (a caixa de texto "MaiSim CI: <id>" que o ci_monta.py grava dentro dele), ou
    None. A marca vai junto ao copiar, colar, salvar na biblioteca e exportar: o CI continua sendo reconhecido."""
    for e in elementos:
        m = e.get("id_gecko") == "TEXT" and MARCA_CI.match(e.get("titulo") or "")
        if m:
            return m.group(1)
    return None


LED_CORES = {"vermelho": 1.8, "amarelo": 1.9, "verde": 2.0, "azul": 3.0, "branco": 3.1}   # a cor do LED é a tensão do diodo


def estado_da_peca(ci, elementos):
    """O que o desenho mostra de uma CHAVE (ligada: a posição, o CONST CMD de dentro) de um LED (cor) ou de um
    potenciômetro ou resistor variável (R, em ohms, e pos, em %: pot_le no servidor); None nos outros CIs."""
    dentro = {e["nome"]: e for e in elementos}
    try:
        if ci == "CHAVE":
            return {"ligada": float(dentro["CMD"]["par"]["constantValue"]) >= 0.5}
        if ci == "LED":
            v = float(next(x.split()[1] for x in dentro["D_led"]["bruto"] if x.startswith("forwardVoltageDrop ")))
            return {"cor": min(LED_CORES, key=lambda c: abs(LED_CORES[c] - v))}
        if ci in ("POT", "RVAR"):
            a, b = (float(dentro[n]["par"]["onResistance"]) for n in ("S_aw", "S_wb"))
            if a <= 1.000001e-3 < b:
                return {"R": b, "pos": 0.0}
            if b <= 1.000001e-3 < a:
                return {"R": a, "pos": 100.0}
            return {"R": a + b, "pos": round(200.0 * a / (a + b)) / 2 if a + b > 0 else 50.0}
    except (KeyError, ValueError, IndexError, StopIteration):
        pass
    return None


def monta(caminho):
    """Folhas prontas para desenhar: {"folhas": {id: {"nome", "tamanho", "elementos", "fios"}}, "principal": "0", "encaixe": …}."""
    elementos, fios, extra = le(caminho)
    por_folha = {}
    for e in elementos:
        por_folha.setdefault(e["folha"], []).append(e)
    pontas = Counter()                                  # (folha, x, y) das pontas de fio
    for f in fios:
        if f["pts"]:
            pontas[(f["folha"],) + tuple(f["pts"][0])] += 1
            pontas[(f["folha"],) + tuple(f["pts"][-1])] += 1
    subs = {e["uid"]: e for e in elementos if e["tipo"] == "SUBCIRCUIT"}
    for e in elementos:
        term = []
        if e["dom"] == "LK" and e["tipo"] in DOIS_PINOS:
            term = [dict(x=px, y=py, rotulo=r) for (px, py), r in zip(_dois_pinos(e), (e["entradas"] + [""])[:1] + (e["saidas"] + [""])[:1])]
        elif e["tipo"] == "TERM":
            term = [dict(x=e["x"], y=e["y"], rotulo="")]
        elif e["dom"] == "LK" and e.get("id_gecko") in TRAFOS and e["id_gecko"] in GEOMETRIA:   # o transformador ideal: 4 bornes
            geo = GEOMETRIA[e["id_gecko"]]                      # (o primário à esquerda: 1 em cima, 2 embaixo; o secundário à direita)
            term = [dict(zip(("x", "y"), ponto_gecko(e, *pr)), rotulo=(rots[k] if k < len(rots) else ""), lado=lado)
                    for lista, rots, lado in ((geo["entradas"], e["entradas"], "e"), (geo["saidas"], e["saidas"], "s"))
                    for k, pr in enumerate(lista) if isinstance(pr, list)]
        elif e["dom"] == "LK" and e.get("id_gecko") in MOTORES and e["id_gecko"] in GEOMETRIA:   # onde o Gecko põe
            geo = GEOMETRIA[e["id_gecko"]]
            term = [dict(zip(("x", "y"), ponto_gecko(e, *pr)), rotulo=(rots[k] if k < len(rots) else ""), lado=lado)
                    for lista, rots, lado in ((geo["entradas"], e["entradas"], "e"), (geo["saidas"], e["saidas"], "s"))
                    for k, pr in enumerate(lista) if isinstance(pr, list)]
            e["grandezas"] = GRANDEZAS_MOTOR[e["id_gecko"]]
        elif e["dom"] == "THERM" and e.get("id_gecko") in TERMICOS:
            term = [dict(x=px, y=py, rotulo=r) for px, py, r in _termicos(e)]
        elif e["dom"] == "CONTROL" and e.get("id_gecko") in GEOMETRIA and e["tipo"] != "TERM":   # onde o Gecko põe
            geo, ne, ns = GEOMETRIA[e["id_gecko"]], len(e["entradas"]), len(e["saidas"])
            ext = EXTERNAS.get(e["id_gecko"])
            rel_e = ext if ext and ne == len(ext) and ne > len(geo["entradas"]) else _relativos(geo["entradas"], ne)
            term = [dict(zip(("x", "y"), ponto_gecko(e, *pr)), rotulo=r, lado="e") for pr, r in zip(rel_e, e["entradas"])] + \
                   [dict(zip(("x", "y"), ponto_gecko(e, *pr)), rotulo=r, lado="s") for pr, r in zip(_relativos(geo["saidas"], ns), e["saidas"])]
            e["d_entrada"] = abs(rel_e[0][0]) if ne else None
            e["d_saida"] = abs(_relativos(geo["saidas"], 1)[0][0]) if ns else None
            e["geometria"] = "gecko"
        elif e["dom"] == "CONTROL":                          # sem geometria na tabela: o palpite pelas pontas das conexões
            ne, ns = len(e["entradas"]), len(e["saidas"])
            def melhor(lado, n):                        # distância do terminal que mais encaixa nas pontas de fio
                for d in (1, 2, 3, 4):
                    if any(pontas[(e["folha"], e["x"] + lado * d, e["y"] + i)] for i in range(n)):
                        return d
                return 2
            de, ds = melhor(-1, ne), melhor(1, ns)
            term = [dict(x=e["x"] - de, y=e["y"] + i, rotulo=r, lado="e") for i, r in enumerate(e["entradas"])] + \
                   [dict(x=e["x"] + ds, y=e["y"] + j, rotulo=r, lado="s") for j, r in enumerate(e["saidas"])]
            e["d_entrada"], e["d_saida"] = de, ds
        elif e["tipo"] == "SUBCIRCUIT":
            bx, by = int(e["par"].get("blockSizeX", 6)), int(e["par"].get("blockSizeY", 3))
            sx, sy = e["par"].get("worksheetSizeX", 60), e["par"].get("worksheetSizeY", 20)
            dentro = [t for t in por_folha.get(e["uid"], []) if t["tipo"] == "TERM"]
            ext = e["entradas"]
            for k, t in enumerate(dentro):
                lado = int(t["par"].get("terminalLocation", 1))
                if lado == 0:
                    rx, ry = int(bx * t["x"] / sx), -1
                elif lado == 3:
                    rx, ry = int(bx * t["x"] / sx), by
                elif lado == 1:
                    rx, ry = -1, int(by * t["y"] / sy)
                else:
                    rx, ry = bx, int(by * t["y"] / sy)
                term.append(dict(x=e["x"] + rx, y=e["y"] + ry, rotulo=ext[k] if k < len(ext) else "", interno=t["nome"],
                                 lado="cedb"[lado], dom=t["dom"]))
            for t in term:                              # dois terminais de dentro no mesmo borne (o Gecko deixa; a tela avisa)
                outros = [u["interno"] for u in term if u is not t and (u["x"], u["y"]) == (t["x"], t["y"])]
                if outros:
                    t["junto"] = outros
            e["tamanho"] = [bx, by]
        e["terminais"] = term
    folhas = {}
    # a principal sempre; e a de todo SM, mesmo vazio (um subcircuito recém-criado: a tela precisa entrar nele para pôr o
    # primeiro terminal)
    for fid in sorted(set(por_folha) | {f["folha"] for f in fios} | {"0"} | set(subs), key=lambda s: (s != "0", s)):
        els = por_folha.get(fid, [])
        fs = [f for f in fios if f["folha"] == fid]
        xs = [p[0] for f in fs for p in f["pts"]] + [e["x"] for e in els]
        ys = [p[1] for f in fs for p in f["pts"]] + [e["y"] for e in els]
        nome = "principal" if fid == "0" else subs.get(fid, {}).get("nome", fid)
        folhas[fid] = dict(nome=nome, elementos=els, fios=fs,
                           limites=[min(xs, default=0), min(ys, default=0), max(xs, default=10), max(ys, default=10)])
        ps = [dict(p, pts=[list(p["pts"][0])]) for p in extra["pontos"] if p["folha"] == fid]
        if ps:                                           # os fios de um ponto só, para as contas de quem liga com quem (servidor._folha_lk)
            folhas[fid]["pontos"] = ps
        if fid in subs:                                  # a folha de um SM tem tamanho fixo (o Gecko encosta na borda o que passa dela)
            par = subs[fid]["par"]
            folhas[fid]["tamanho"] = [int(par.get("worksheetSizeX", 60)), int(par.get("worksheetSizeY", 20))]
            ci = ci_da_folha(els)
            if ci:                                       # um CI do MaiSim (ci/<id>.ipes): a folha e o bloco dele levam o id
                folhas[fid]["ci"] = subs[fid]["ci"] = ci
                peca = estado_da_peca(ci, els)
                if peca:
                    subs[fid]["peca"] = peca
    # encaixe: pontas de fio que caem num terminal ou noutro fio (conferência do desenho)
    alvo = {}
    for e in elementos:
        for tm in e["terminais"]:
            alvo[(e["folha"], tm["x"], tm["y"])] = True
    pts_fio = Counter((f["folha"],) + tuple(p) for f in fios for p in f["pts"])
    tot = ok_term = ok_fio = ok_rot = 0
    soltas = []
    for f in fios:
        for p in f["pts"][:1] + f["pts"][-1:]:
            tot += 1
            chave = (f["folha"],) + tuple(p)
            if chave in alvo:
                ok_term += 1
            elif pts_fio[chave] > 1:
                ok_fio += 1
            elif f["rotulo"]:
                ok_rot += 1
            else:
                soltas.append(list(chave))
    return dict(folhas=folhas, principal="0", globais=extra["globais"], simulacao=extra["simulacao"], encaixe=dict(pontas=tot, em_terminal=ok_term, em_outro_fio=ok_fio,
                                                           soltas_com_rotulo=ok_rot, soltas=soltas))


if __name__ == "__main__":
    import json
    import sys
    r = monta(sys.argv[1])
    p = r["folhas"]["0"]
    print(json.dumps(r["encaixe"]), "| folhas:", len(r["folhas"]), "| principal:", len(p["elementos"]), "elementos,", len(p["fios"]), "fios",
          "| limites", p["limites"])
    print(Counter(e["tipo"] for e in p["elementos"]))
    print("blocos de controle (d_e, d_s):", Counter((e["tipo"], e.get("d_entrada"), e.get("d_saida")) for e in p["elementos"] if e["dom"] == "CONTROL"))
    sub = [e for e in p["elementos"] if e["tipo"] == "SUBCIRCUIT"][0]
    print("SUBCIRCUIT.1:", sub["x"], sub["y"], sub["tamanho"], [(t["interno"], t["x"], t["y"], t["rotulo"]) for t in sub["terminais"]])
