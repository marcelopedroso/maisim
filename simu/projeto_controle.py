"""O projeto do controle na tela (o botão "Projetar" do painel Controle): a planta sai do circuito aberto ou é digitada, o
compensador sai do cruzamento e da margem de fase (ou são os ganhos que já estão no painel), e a malha mostrada é a que roda,
com a amostragem e o atraso.

As contas são as do modo script (simu/script_api/maisim_control.py); aqui ficam só a leitura do circuito, a do painel do
controle e o que a página desenha. Os ganhos têm um dono só, os parâmetros do painel: nada aqui os grava.

O numpy só é importado quando a tela pede (o servidor sobe sem ele)."""
import math
import re
from pathlib import Path

import lingua

SEMICONDUTORES = {"S", "IGBT", "MOSFET"}
TERRA = {"gnd", "0", "terra", "ground", "vss"}
ABERTA, FECHADA, COMPLEMENTAR = "aberta", "fechada", "complementar"
TIPOS = ("pi", "type2", "type3", "pid")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,60}$")


class ErroProjeto(ValueError):
    """Um pedido que não dá para atender, com o motivo já no idioma da página."""


def erro(chave, **v):
    return ErroProjeto(lingua.tr(f"projeto.{chave}", **v))


_mc = []


def contas():
    """O maisim_control: o mesmo arquivo que os scripts importam."""
    if not _mc:
        import importlib.util
        arq = Path(__file__).resolve().parent / "script_api" / "maisim_control.py"
        spec = importlib.util.spec_from_file_location("maisim_control", arq)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _mc.append(mod)
    return _mc[0]


def legivel(x, casas=None):
    """Um número numa frase, com a vírgula ou o ponto do idioma."""
    s = f"{x:.{casas}f}" if casas is not None else f"{x:.4g}"
    if "e+" in s and abs(x) < 1e7:                       # 30000, e não 3e+04
        s = f"{float(s):.0f}"
    return s.replace(".", ",") if lingua.atual() == "pt" else s


def traduz(e, tipos=TIPOS):
    """Um ControlError no idioma da página. tipos: os compensadores que a tela oferece agora (a dica não sugere outro)."""
    v = {k: legivel(x, 0 if k in ("need", "most") else None) if isinstance(x, float) else x for k, x in e.values.items()}
    if "kind" in v:
        k = {n: q for q, n in contas()._NAMES.items()}.get(v["kind"], v["kind"])   # a mensagem traz o nome em inglês
        v["kind"] = lingua.tr(f"projeto.tipo_{k}") if k in TIPOS else k
        if e.key == "phase":
            v["hint"] = lingua.tr("projeto.dica_tipo3" if k != "type3" and "type3" in tipos else "projeto.dica_fase")
    if e.key == "tf":
        v["why"] = str(v.get("why", ""))
    return ErroProjeto(lingua.tr(f"projeto.e_{e.key}", **v))


# ------------------------------------------------------------------------------------------------ o circuito
def _no_bruto(e, chave, pad):
    for x in e.get("bruto") or []:
        if x.startswith(chave + " "):
            try:
                return float(x.split(" ", 1)[1])
            except ValueError:
                return pad
    return pad


def como_aciona(fl, rede, com, atuadores):
    """Como o código chega nesta chave, para a tela criar o controle: {"modo": "pwm"}, um CONST direto no GATE (o código faz o
    PWM); {"modo": "d", "faixa"}, um CONST comparado com a portadora do circuito (o código escreve a razão cíclica);
    {"modo": "troca", "gerador", …}, um SIGNAL de pulso que vai só para estas chaves (vira um CONST). None: outro caminho."""
    el = {e["nome"]: e for e in fl["elementos"] if e.get("ativo", True) and e["dom"] == "CONTROL"}
    a = next((x for x in atuadores if x["nome"] == com["atuacao"]), None)
    if a:
        vias = {tuple(q["via"]) for q in a["destinos"] if q["nome"] in com["pecas"]}
        if vias == {()}:
            return {"modo": "pwm", "nome": a["nome"]}
        comp = el.get(next(iter(vias))[0]) if len(vias) == 1 and len(next(iter(vias))) == 1 else None
        if comp and comp["tipo"] in ("GE", "GT") and a["folha"] == "0" and rede(comp, 0) == rede(el[a["elemento"]], 0):
            s = next((e for e in el.values() if e["tipo"] == "SIGNAL" and e["par"].get("typQuelle") == 403.0 and rede(e, 0) == rede(comp, 1)), None)
            if s:
                meio, meia = s["par"].get("anteilDC", 0.0), abs(s["par"].get("amplitudeAC", 1.0))
                return {"modo": "d", "nome": a["nome"], "faixa": [meio - meia, meio + meia]}
        return None
    portas = [e for e in el.values() if e["tipo"] == "GATE" and (e["mede"] or [""])[0] in com["pecas"]]
    s = next((e for e in el.values() if e["tipo"] == "SIGNAL" and e["par"].get("typQuelle") == 404.0 and portas and rede(e, 0) == rede(portas[0], 0)), None)
    if s is None or len(portas) != len(com["pecas"]):
        return None
    na_rede = [e["nome"] for e in el.values() for i in range(len(e.get("terminais") or [])) if rede(e, i) == rede(s, 0)]
    if sorted(na_rede) != sorted([s["nome"], *(e["nome"] for e in portas)]):
        return None                                      # o pulso vai também para outro lugar
    usados = {x for e in fl["elementos"] for x in (*e.get("entradas", ()), *e.get("saidas", ()))}
    nome = (s["saidas"] or [""])[0] or next(x for x in ("g", *(f"g{i}" for i in range(1, 99))) if x not in usados)
    return {"modo": "troca", "nome": re.sub(r"[^A-Za-z0-9_]", "_", nome), "rotulo": nome, "gerador": s["nome"], "x": s["x"], "y": s["y"],
            "ponta": [s["terminais"][0]["x"], s["terminais"][0]["y"]]}


def comandos(r, atuadores, redes):
    """O que o controle pode comandar na folha principal: [{"id", "rotulo", "tipo": "chave" | "fonte", "pecas", "atuacao", "aciona"}].
    As chaves da mesma rede de controle vão juntas (o mesmo pulso em S.1 e S.4)."""
    fl = r["folhas"]["0"]
    rede, _, _ = redes(fl, "CONTROL")
    pot = {e["nome"]: e for e in fl["elementos"] if e.get("ativo", True) and e["dom"] == "LK"}
    por_rede = {}
    for e in fl["elementos"]:
        alvo = (e["mede"] or [""])[0]
        if e["tipo"] == "GATE" and e.get("ativo", True) and pot.get(alvo, {}).get("tipo") in SEMICONDUTORES:
            por_rede.setdefault(rede(e, 0), []).append(alvo)
    de_atuacao = {}
    for a in atuadores:
        for q in a["destinos"]:
            if q.get("folha") == "principal" and q["tipo"] in ("chave", "fonte"):
                de_atuacao.setdefault(q["nome"], a["nome"])
    out = [{"id": f"chave:{ch[0]}", "tipo": "chave", "pecas": ch, "atuacao": next((de_atuacao[c] for c in ch if c in de_atuacao), None)}
           for ch in por_rede.values()]
    out += [{"id": f"fonte:{n}", "tipo": "fonte", "pecas": [n], "atuacao": a} for n, a in de_atuacao.items() if pot.get(n, {}).get("tipo") == "U"]
    lk, _, _ = redes(fl, "LK")
    nos = {n: {lk(e, i) for i in range(len(e.get("terminais") or []))} for n, e in pot.items() if e["tipo"] != "TERM"}
    ind, semi = ({n for n, e in pot.items() if e["tipo"] in ts} for ts in (("L",), ("D", *SEMICONDUTORES)))
    sinais = {rede(e, i): e["par"] for e in fl["elementos"] if e["tipo"] == "SIGNAL" and e.get("ativo", True) for i in range(len(e["terminais"]))}
    portas = {(e["mede"] or [""])[0]: rede(e, 0) for e in fl["elementos"] if e["tipo"] == "GATE" and e.get("ativo", True)}
    for c in out:
        # a chave que alimenta um indutor junto com um diodo ou outra chave é a do conversor; a que liga uma carga, não
        c["conversor"] = any(any(x in nos[n] for n in ind) and any(x in nos[n] for n in semi - set(c["pecas"])) for p in c["pecas"] for x in nos.get(p, ()))
        par = sinais.get(portas.get(c["pecas"][0])) or {}
        if par.get("typQuelle") == 404.0 and par.get("frequenz", 0) > 0:   # pulso fixo no GATE: a frequência e a razão cíclica dele
            c["pulso"] = {"f": par["frequenz"], "d": par.get("tastverhaeltnis", 0.5)}
        c["aciona"] = como_aciona(fl, rede, c, atuadores) if c["tipo"] == "chave" else None
        c["rotulo"] = " + ".join(c["pecas"]) + (f" ({c['atuacao']})" if c["atuacao"] else "")
    return out


def medidores(r):
    """As medidas da folha principal que servem de saída da planta: [{"nome", "tipo": "V" | "A", "mede"}]."""
    out, vistos = [], set()
    for e in r["folhas"]["0"]["elementos"]:
        if e["tipo"] in ("VOLT", "AMP") and e.get("ativo", True) and any(e["mede"] or []):
            nome = re.sub(r"[^A-Za-z0-9_]", "_", e["saidas"][0] if e["saidas"] and e["saidas"][0] else e["nome"])
            if nome not in vistos:
                vistos.add(nome)
                out.append({"nome": nome, "tipo": "V" if e["tipo"] == "VOLT" else "A", "mede": list(e["mede"])})
    return out


def pecas_do_circuito(r, comando, estados, redes, constantes=None):
    """A lista de componentes do maisim_control.circuit a partir do que está ligado ao comando: (peças, nó de um rótulo ou de um
    terminal, chaves que o comando não mexe, avisos). Um CI ligado ao trecho conta como aberto, com um aviso."""
    fl = r["folhas"]["0"]
    rede, rede_rot, _ = redes(fl, "LK")
    ativos = [e for e in fl["elementos"] if e.get("ativo", True) and e["dom"] == "LK" and e["tipo"] != "TERM" and len(e.get("terminais") or []) >= 2]
    nos = {e["nome"]: [rede(e, i) for i in range(len(e["terminais"]))] for e in ativos}
    por_nome = {e["nome"]: e for e in ativos}
    if any(p not in por_nome for p in comando["pecas"]):
        raise erro("comando_sumiu")
    vizinhos = {}
    for n, ts in nos.items():
        for x in ts:
            vizinhos.setdefault(x, set()).add(n)
    dentro, fila = set(comando["pecas"]), list(comando["pecas"])
    while fila:                                          # só o que está ligado ao comando
        for x in nos[fila.pop()]:
            for n in vizinhos[x] - dentro:
                dentro.add(n)
                fila.append(n)
    usados = {x for n in dentro for x in nos[n]}
    rot = {}
    for e in ativos:
        for i, t in enumerate(e["terminais"]):
            if t.get("rotulo"):
                rot.setdefault(nos[e["nome"]][i], t["rotulo"])
    negativos = [nos[n][1] for n in sorted(dentro) if por_nome[n]["tipo"] == "U" and f"fonte:{n}" != comando["id"]]
    terra = next((x for x in usados if rot.get(x, "").lower() in TERRA), None) or \
        (max(negativos, key=negativos.count) if negativos else max(usados, key=lambda x: len(vizinhos[x])))
    numero = {terra: "0"}
    no = lambda x: numero.setdefault(x, f"n{len(numero)}")
    barras, fontes = {terra}, [set(nos[n]) for n in dentro if por_nome[n]["tipo"] == "U"]
    while any(barras & f and not f <= barras for f in fontes):   # o terra e o que está ligado a ele por fontes: num inversor, é o que
        barras |= set().union(*(f for f in fontes if barras & f))   # todas as pernas dividem (a fonte no meio da ponte, a f.c.e.m., não entra)
    pecas, avisos, outras = [], [], []
    cis = sorted({e["nome"] for e in fl["elementos"] if e["tipo"] == "SUBCIRCUIT" and e.get("ativo", True)
                  for i, t in enumerate(e.get("terminais") or []) if (t.get("dom") or "LK") == "LK" and rede(e, i) in usados})
    if cis:
        avisos.append(lingua.tr("projeto.a_ci", nomes=", ".join(cis)))
    for e in ativos:
        n, tipo, par = e["nome"], e["tipo"], e["par"]
        if n not in dentro:
            continue
        a, b = no(nos[n][0]), no(nos[n][1])
        if a == b:                                       # os dois terminais no mesmo nó: não muda nada
            continue
        if e.get("curto"):                               # em curto pelo editor: um fio
            pecas.append(("R", n, a, b, 1e-4))
        elif tipo == "R":
            pecas.append(("R", n, a, b, par["resistance"]))
        elif tipo in ("L", "C"):
            pecas.append((tipo, n, a, b, par["inductance" if tipo == "L" else "capacitance"]))
            if "isNonlinear true" in (e.get("bruto") or []):
                avisos.append(lingua.tr("projeto.a_nao_linear", nome=n))
        elif tipo == "U":
            modo = int(par.get("sourceType", 401))
            if modo == 401 or comando["id"] == f"fonte:{n}":
                pecas.append(("V", n, a, b, par["dcValue"] if modo == 401 else 0.0))
            elif modo == 400:
                v = (constantes or {}).get((e["mede"] or [""])[0])
                if v is None:
                    v = 0.0
                    avisos.append(lingua.tr("projeto.a_fonte_sinal", nome=n))
                pecas.append(("V", n, a, b, v))
            else:
                raise erro("fonte_alternada", nome=n)
        elif tipo == "D" or tipo in SEMICONDUTORES:
            ron, uf = par["onResistance"] / max(1.0, _no_bruto(e, "numberParalleled", 1.0)), _no_bruto(e, "forwardVoltageDrop", 0.0)
            if tipo == "D":
                pecas.append(("D", n, a, b, ron, uf))
                continue
            comandada = n in comando["pecas"]
            estado = None if comandada else estados.get(n)
            if not comandada:
                if estado not in (ABERTA, FECHADA, COMPLEMENTAR):   # quem divide com a comandada o nó do meio da perna faz par com ela
                    par_ = any((set(nos[n]) & set(nos[c])) - barras for c in comando["pecas"]) and e["nome"] in _com_gate(fl)
                    estado = COMPLEMENTAR if par_ else ABERTA
                outras.append({"nome": n, "estado": estado})
            if estado == ABERTA:
                pecas.append(("R", n, a, b, par.get("offResistance") or 1e7))
                continue
            if uf:                                       # a queda da chave: uma fonte em série
                meio = f"n_{len(pecas)}"
                pecas.append(("V", f"{n} uf", a, meio, uf))
                a = meio
            pecas.append(("R" if estado == FECHADA else "S", n, a, b, ron))
        else:
            raise erro("peca_sem_modelo", nome=n, tipo=e.get("nome_tipo") or tipo)

    def no_da_medida(m):
        """O que o medidor lê, na forma do maisim_control: um par de nós, ou a corrente de uma peça."""
        x = m["mede"][0]
        if m["tipo"] == "A":
            if x not in dentro:
                raise erro("medida_fora", nome=m["nome"])
            return f"i({x})"
        par_ = [nos[x][0], nos[x][1]] if x in nos else [rede_rot(x), rede_rot(m["mede"][1]) if len(m["mede"]) > 1 and m["mede"][1] else terra]
        if any(q not in numero for q in par_):
            raise erro("medida_fora", nome=m["nome"])
        return tuple(numero[q] for q in par_)
    return pecas, no_da_medida, outras, avisos


def _com_gate(fl):
    return {(e["mede"] or [""])[0] for e in fl["elementos"] if e["tipo"] == "GATE" and e.get("ativo", True)}


def constantes_de(r):
    """O valor de cada sinal que sai de um CONST (a fonte comandada por ele vale isso)."""
    return {e["saidas"][0]: e["par"].get("constantValue", 0.0) for e in r["folhas"]["0"]["elementos"]
            if e["tipo"] == "CONST" and e.get("ativo", True) and e["saidas"] and e["saidas"][0]}


# ------------------------------------------------------------------------------------------------ o painel do controle
def conjuntos(parametros):
    """Os compensadores que estão nos parâmetros do painel: [{"id", "forma": "compensador" | "pi", "sufixo", "nomes", "valores"}].
    "compensador": ki e as frequências (o módulo da biblioteca); "pi": o par Kp e Ki. Um sufixo comum separa as malhas (Kp_i, Kp_w)."""
    v = {q["nome"]: float(q["valor"]) for q in parametros or []}
    unid = {q["nome"]: q.get("unidade") or "" for q in parametros or []}
    out = []
    for n in v:
        if n.startswith("ki") and "fz1" + n[2:] in v:
            s = n[2:]
            nomes = {k: k + s for k in ("ki", "fz1", "fz2", "fp1", "fp2") if k + s in v}
            out.append({"id": n, "forma": "compensador", "sufixo": s, "nomes": nomes, "valores": {k: v[x] for k, x in nomes.items()}})
    for n in v:
        m = re.match(r"^([Kk])p(.*)$", n)
        if m and f"{m[1]}i{m[2]}" in v and "fz1" + m[2] not in v:
            nomes = {"kp": n, "ki": f"{m[1]}i{m[2]}"}
            out.append({"id": n, "forma": "pi", "sufixo": m[2], "nomes": nomes, "unidade": unid[n], "valores": {k: v[x] for k, x in nomes.items()}})
    return out


def compensador_de(conj):
    mc, v = contas(), conj["valores"]
    if conj["forma"] == "pi":
        if not v["kp"] and not v["ki"]:
            raise erro("ganhos_zero")
        if not v["ki"]:
            raise erro("sem_integral")
        c = mc.from_pid(v["kp"], v["ki"])
        c.integrator = "backward"                        # o PI da biblioteca (e o dos exemplos) soma ki·Ts·erro
        return c
    if not v["ki"]:
        raise erro("ganhos_zero")
    return mc.Compensator(*(v.get(k, 0.0) for k in ("ki", "fz1", "fz2", "fp1", "fp2")))


def atraso_do_painel(c, pwm, Ts):
    """Entre ler a medida e a atuação valer: uma amostra com o registrador sombra do PWM ou com a Atuação na próxima amostra."""
    modo = (c.get("atraso") or {}).get("modo", "logo")
    if pwm or modo == "amostra":
        return Ts
    return float(c["atraso"].get("tempo") or 0.0) if modo == "tempo" else 0.0


def numero(x, pad=None, minimo=None, maximo=None, nome=""):
    if x is None or x == "":
        return pad
    try:
        v = float(x)
    except (TypeError, ValueError):
        v = math.nan
    if isinstance(x, bool) or not math.isfinite(v) or (minimo is not None and v < minimo) or (maximo is not None and v > maximo):
        raise erro("numero", nome=nome)
    return v


CAMPOS = {"fonte": ("circuito", "digitada"), "tipo": TIPOS, "modo": ("painel", "projeto"), "malha": ("externa", "interna")}
TEXTOS = ("comando", "saida", "num", "den", "conjunto", "referencia", "inum", "iden", "cnum", "cden")   # (inum…: as duas plantas digitadas da cascata)
NUMEROS = ("vbase", "alvo", "d", "fc", "pm", "fp", "fpwm", "Ts", "atraso", "degrau", "tempo", "atraso_planta", "imax")


def limpa(d):
    """O que a tela guarda com o circuito (a chave "projeto" do .controle.json): só o conhecido, no tamanho que faz sentido."""
    out = {}
    if not isinstance(d, dict):
        return out
    for k, vs in CAMPOS.items():
        if d.get(k) in vs:
            out[k] = d[k]
    for k in TEXTOS:
        if isinstance(d.get(k), str) and len(d[k]) <= 300:
            out[k] = re.sub(r"[\ud800-\udfff\x00]", "", d[k])
    for k in NUMEROS:
        if isinstance(d.get(k), (int, float)) and not isinstance(d[k], bool) and math.isfinite(d[k]) and abs(d[k]) < 1e12:
            out[k] = float(d[k])
    for k in ("digital", "cascata"):
        if isinstance(d.get(k), bool):
            out[k] = d[k]
    if isinstance(d.get("interna"), dict):               # a malha interna da cascata: a medida dela e o que se pediu
        out["interna"] = {k: v for k, v in limpa({k: v for k, v in d["interna"].items() if k != "interna"}).items() if k in ("saida", "tipo", "fc", "pm", "fp")}
    if isinstance(d.get("estados"), dict):
        out["estados"] = {str(k)[:60]: v for k, v in list(d["estados"].items())[:50] if v in (ABERTA, FECHADA, COMPLEMENTAR)}
    return out


# ------------------------------------------------------------------------------------------------ o que a página pede
def _lista(x, casas=6):
    """Números para o JSON: curtos, e None no lugar do que não é finito (o JSON do navegador não lê NaN)."""
    return [None if not math.isfinite(v) else float(f"{v:.{casas}g}") for v in (float(q) for q in x)]


def _finito(x):
    return None if x is None or not math.isfinite(x) else float(x)


def opcoes(r, c, atuadores, redes, pwm):
    """O que dá para projetar no circuito aberto: os comandos, as medidas, os ganhos do painel e os valores de partida."""
    com = comandos(r, atuadores, redes) if r else []
    med = medidores(r) if r else []
    pars = {q["nome"]: float(q["valor"]) for q in c.get("parametros") or []}
    refs = [n for n in pars if re.search(r"ref", n)]
    com.sort(key=lambda q: (q["atuacao"] not in (c.get("atuacoes") or []), not q.get("conversor")))
    fpwm = 1 / pwm["periodo"] if pwm else None
    if fpwm is None and r:                               # sem os registradores: a portadora em blocos
        fs = [e["par"].get("frequenz", 0.0) for e in r["folhas"]["0"]["elementos"] if e["tipo"] == "SIGNAL" and e["par"].get("typQuelle") == 403.0]
        fpwm = max(fs) if fs else next((q["pulso"]["f"] for q in com if q.get("pulso")), None)
    return {"comandos": com, "medidas": med, "referencias": [{"nome": n, "valor": pars[n]} for n in refs], "conjuntos": conjuntos(c.get("parametros")),
            "fpwm": fpwm, "pwm": bool(pwm), "vdc": next((pars[n] for n in ("Vdc", "vdc", "V_dc", "Vin", "vin") if pars.get(n, 0) > 0), None)}


def _saida_padrao(op, r, comando):
    """A medida que a malha mais provavelmente controla: a do mesmo nome da referência (v_ref → v_o, i_ref → i_L), ou a tensão de um
    capacitor, ou a primeira."""
    med = op["medidas"]
    letra = next((q["nome"][0].lower() for q in op["referencias"]), None)
    caps = {frozenset(t.get("rotulo") or "" for t in e["terminais"]) for e in r["folhas"]["0"]["elementos"] if e["tipo"] == "C" and e.get("terminais")}
    def nota(m):
        no_cap = m["tipo"] == "V" and frozenset(m["mede"][:2]) in caps
        ind = m["tipo"] == "A" and m["mede"][0].startswith("L")
        return (m["nome"][0].lower() == letra) * 4 + no_cap * 2 + ind * 1
    return max(med, key=nota)["nome"] if med else None


def base_do_painel(op):
    """A tensão que divide a saída do compensador antes do PWM (d = u/Vdc): quando o Kp do painel está em V/A ou V/V e há um Vdc."""
    return op["vdc"] if op["vdc"] and op["conjuntos"] and re.match(r"^V\b", op["conjuntos"][0].get("unidade") or "") else 0.0


def digitada(pedido, num, den, atraso=False):
    num, den = (str(q).replace("²", "^2").replace("³", "^3") for q in (pedido[num], pedido.get(den) or "1"))
    return contas().tf(num, den, numero(pedido.get("atraso_planta"), 0.0, 0.0, 10.0, lingua.tr("projeto.n_atraso")) if atraso else 0.0)


def planta_pedida(pedido, r, op, redes):
    """A planta do pedido: (Plant, o que a página mostra dela)."""
    mc = contas()
    if pedido.get("fonte") == "digitada":
        if not str(pedido.get("num") or "").strip():
            raise erro("falta_planta")
        return digitada(pedido, "num", "den", atraso=True), {"avisos": [], "outras": []}
    if not r:
        raise erro("sem_circuito")
    if not op["comandos"]:
        raise erro("sem_comando")
    if not op["medidas"]:
        raise erro("sem_medida")
    com = next((q for q in op["comandos"] if q["id"] == pedido.get("comando")), None) or op["comandos"][0]
    nome = pedido.get("saida") if any(m["nome"] == pedido.get("saida") for m in op["medidas"]) else _saida_padrao(op, r, com)
    med = next(m for m in op["medidas"] if m["nome"] == nome)
    pecas, le, outras, avisos = pecas_do_circuito(r, com, pedido.get("estados") or {}, redes, constantes_de(r))
    op["outras"] = outras                                # vão mesmo quando a conta não dá: é nelas que se conserta
    comp = [q["nome"] for q in outras if q["estado"] == COMPLEMENTAR]
    d, alvo = numero(pedido.get("d"), None, 0.0, 1.0, lingua.tr("projeto.n_d")), numero(pedido.get("alvo"), None, nome=lingua.tr("projeto.n_alvo"))
    if com["tipo"] == "fonte":
        p = mc.circuit(pecas, com["pecas"][0], le(med), complementary=comp)
    else:
        if d is None and alvo is None:                   # o ponto de operação de partida: a referência do painel, ou metade do período
            ref = next((q["valor"] for q in op["referencias"] if q["nome"][0].lower() == nome[0].lower()), None)
            alvo, d = (ref, None) if ref else (None, min(max((com.get("pulso") or {}).get("d", 0.5), 0.02), 0.98))
        fs = numero(pedido.get("fpwm"), op["fpwm"], 1.0, 1e8, lingua.tr("projeto.n_fpwm"))
        p = mc.circuit(pecas, com["pecas"], le(med), duty=d if alvo is None else None, target=alvo, complementary=comp, fs=fs)
        base = numero(pedido.get("vbase"), base_do_painel(op), 0.0, 1e7, lingua.tr("projeto.n_vbase")) or 0.0
        if base:                                         # o compensador entrega volts: a planta que ele vê é a de d dividida pela base
            p = p * (1 / base)
    return p, {"vbase": base if com["tipo"] == "chave" else 0.0, "comando": com["id"], "saida": nome, "unidade": med["tipo"], "tipo_comando": com["tipo"], "atuacao": com["atuacao"], "aciona": com.get("aciona"), "outras": outras,
               "avisos": avisos, "ponto": {"d": _finito(p.point.get("duty")), "entrada": _finito(p.point.get("input")), "saida": _finito(p.point.get("output")),
                                           "estados": {k: _finito(v) for k, v in p.point.get("states", {}).items()},
                                           "ondulacao": {k: _finito(v) for k, v in p.point.get("ripple", {}).items()}}}


# ------------------------------------------------------------------------------------------------ as malhas em cascata
def _letra(nome):
    return next((x.lower() for x in nome if x.isascii() and x.isalpha()), "x")


def sufixos(externa, interna):
    """Como os parâmetros de cada malha terminam no painel, pela letra da medida: ki_v e ki_i. Com a mesma letra, ki_ext e ki_int."""
    a, b = _letra(externa), _letra(interna)
    return (f"_{a}", f"_{b}") if a != b and b != "d" else ("_ext", "_int")   # (d0 é a razão cíclica de partida)


def pulsa(planta, dela):
    """A medida salta junto com a chave (o v_sw, a corrente da chave): o que o código lê num instante não é a média da conta. O salto
    é o de d de 0 a 1: com o compensador em volts, a planta vem dividida pela base."""
    return abs(planta.d) * (dela.get("vbase") or 1.0) > 0.2 * max(abs(planta.point.get("output") or 0.0), 1e-9)


def _do_indutor(r, op, nome):
    ind = {e["nome"] for e in r["folhas"]["0"]["elementos"] if e["tipo"] == "L"}
    return any(m["nome"] == nome and m["tipo"] == "A" and m["mede"][0] in ind for m in op["medidas"])


def saida_da_cascata(pedido, r, op, redes):
    """A saída de partida da cascata: se a de sempre é a corrente do indutor (o painel já a controla), ela é a da malha interna, e a
    externa controla uma tensão, no mesmo ponto de operação."""
    if any(m["nome"] == pedido.get("saida") for m in op["medidas"]):
        return pedido
    planta, dela = planta_pedida(pedido, r, op, redes)
    if _do_indutor(r, op, dela["saida"]):
        for m in op["medidas"]:
            novo = {**pedido, "saida": m["nome"], "alvo": None, "d": planta.point.get("duty")}
            if m["tipo"] == "V" and not pulsa(*planta_pedida(novo, r, op, redes)):
                return novo
    return pedido


def planta_interna(pedido, planta, dela, r, op, redes):
    """A planta da malha interna (do mesmo comando para a outra medida), no mesmo ponto de operação da externa: (Plant, o que a página
    mostra, os nomes das medidas que servem). Sem escolha, a corrente do indutor."""
    servem = {}
    for m in op["medidas"]:
        if m["nome"] != dela["saida"]:
            p, d = planta_pedida({**pedido, "saida": m["nome"], "alvo": None, "d": planta.point.get("duty"), "vbase": dela["vbase"]}, r, op, redes)
            if not pulsa(p, d):
                servem[m["nome"]] = p, d
    if not servem or pulsa(planta, dela):
        raise erro("sem_interna")
    nome = (pedido.get("interna") or {}).get("saida")
    if nome not in servem:
        nome = max(servem, key=lambda n: 4 * _do_indutor(r, op, n) + 2 * (servem[n][1]["unidade"] == "A"))
    return (*servem[nome], list(servem))


def plantas_digitadas(pedido, op):
    """As duas plantas digitadas de uma cascata: a externa (da medida interna até a saída) e a interna (da atuação até a medida
    interna), cada uma com o que a página mostra dela. Os nomes são os que a pessoa deu; os de um medidor trazem a unidade."""
    nomes = [re.sub(r"[^\w.]", "_", str(x or "").strip())[:40] or pad for x, pad in ((pedido.get("saida"), "y"), ((pedido.get("interna") or {}).get("saida"), "i"))]
    if nomes[0] == nomes[1]:
        raise erro("mesmo_nome", nome=nomes[0])
    if not all(str(pedido.get(k) or "").strip() for k in ("inum", "cnum")):
        raise erro("faltam_plantas", externa=nomes[0], interna=nomes[1])
    out = []
    for nome, num, den, qual in ((nomes[0], "cnum", "cden", "externa"), (nomes[1], "inum", "iden", "interna")):
        try:
            p = digitada(pedido, num, den, atraso=qual == "interna")
        except contas().ControlError as e:
            raise erro(f"na_planta_{qual}", motivo=str(traduz(e))) from None
        unidade = next((m["tipo"] for m in op["medidas"] if m["nome"] == nome), {"i": "A", "v": "V"}.get(_letra(nome), ""))
        out.append((p, {"saida": nome, "unidade": unidade, "avisos": [], "outras": []}))
    return out


def par_do_painel(op, externa, interna):
    """Os dois conjuntos de ganhos do painel que são os destas malhas, ou None: (externa, interna)."""
    par = [next((q for q in op["conjuntos"] if q["sufixo"] == s), None) for s in sufixos(externa, interna)]
    return par if all(par) else None


def painel_em_cascata(op, c):
    """O código do painel é uma cascata feita por esta tela: dois conjuntos, e o limite da referência de um deles."""
    nomes = {q["nome"] for q in c.get("parametros") or []}
    return len(op["conjuntos"]) > 1 and any(f"{q['sufixo'][1:]}_max" in nomes for q in op["conjuntos"] if q["sufixo"][:1] == "_")


def limites_da_referencia(pedido, c, planta, letra):
    """Entre que valores a malha externa pode pedir à interna: o pedido, os do painel, ou duas vezes o pico do ponto de operação."""
    v = {q["nome"]: float(q["valor"]) for q in c.get("parametros") or []}
    i0 = planta.point.get("output") or 0.0
    topo = numero(pedido.get("imax"), None, 1e-12, 1e9, lingua.tr("projeto.n_imax"))
    lo, hi = v.get(f"{letra}_min", 0.0), v.get(f"{letra}_max", 0.0)
    if topo is None and lo < hi and lo <= i0 <= hi:      # (os do painel que não deixam chegar a este ponto não servem)
        return lo, hi
    if not planta.point:                                 # digitada: sem um ponto de operação, o limite é só o que se pedir, nos dois sentidos
        return (-math.inf, math.inf) if topo is None else (-topo, topo)
    if topo is None:
        topo = float(f"{2 * (abs(i0) + max([0.0, *(planta.point.get('ripple') or {}).values()]) / 2) or 1.0:.2g}")
    return (0.0, topo) if i0 >= 0 else (-topo, 0.0)


def _raizes(rs):
    return [[float(f"{z.real:.6g}"), float(f"{z.imag:.6g}")] for z in rs]


def zeros_da_malha(malha):
    """Os zeros da malha aberta (em z na digital), sem os que as contas deixam no infinito."""
    import numpy as np
    num, _ = contas()._polynomials(malha.a, malha.b, malha.c, malha.d)
    zs = np.roots(num)
    perto = 20.0 if malha.Ts else 1e3 * max([1.0, *np.abs(malha.poles(0.0))])
    return [z for z in zs if abs(z) < perto]


def _margens(m):
    return {"estavel": bool(m["stable"]), "fc": _finito(m["fc"]), "pm": _finito(m["pm"]), "fg": _finito(m["fg"]), "gm": _finito(m["gm"]),
            "gm_min": _finito(m["gm_low"]), "ms": _finito(m["ms"]), "cruzamentos": [[_finito(a), _finito(b)] for a, b in m["crossovers"]]}


_sugestoes = {}                                          # as últimas: mexer no ganho ou no Ts mostrado não procura de novo


def sugere(planta, Ts, atraso, pm, tipos=("pi", "type2", "type3"), de=()):
    """de: o que mais a planta tem além do num/den (os ganhos da malha interna)."""
    chave = (tuple(planta.num), tuple(planta.den), planta.delay, Ts, atraso, pm, tipos, de)
    if chave not in _sugestoes:
        while len(_sugestoes) >= 16:
            _sugestoes.pop(next(iter(_sugestoes)))
        _sugestoes[chave] = contas().suggest(planta, Ts, atraso, pm, kinds=tipos)
    return _sugestoes[chave]


def margem_da(m, pm):
    """A margem que a sugestão usou: a pedida, ou uma maior, se a planta sozinha já tem mais fase do que ela pede."""
    return pm if abs(m["pm"] - pm) < 1 else float(round(m["pm"]))


def compensa(planta, q, conj, modo, Ts, atraso, sugerir=False, tipos=("pi", "type2", "type3"), de=()):
    """O compensador de uma malha: o do painel, ou o do cruzamento e da margem de q (sem o cruzamento, o da sugestão)."""
    mc = contas()
    tipo = q.get("tipo") if q.get("tipo") in TIPOS else None
    fc, pm = numero(q.get("fc"), None, 1e-6, 1e9, lingua.tr("projeto.n_fc")), numero(q.get("pm"), None, 1.0, 179.0, lingua.tr("projeto.n_pm"))
    fp = numero(q.get("fp"), None, 1e-6, 1e9, lingua.tr("projeto.n_fp"))
    out, pedida = {}, pm or 60.0
    if sugerir:
        out["sugestoes"] = [{"tipo": k, "fc": _finito(m["fc"]), "pm": _finito(m["pm"]), "ki": s.ki, "fp": s.fp1 or None, "gm": _finito(m["gm"]), "ms": _finito(m["ms"])}
                            for k, s, m in sugere(planta, Ts, atraso, pedida, tipos, de)]
        melhor = out["sugestoes"][0]
        pm = margem_da(melhor, pedida)
        tipo, fc, fp, modo = melhor["tipo"], float(f"{melhor['fc']:.3g}"), float(f"{melhor['fp']:.3g}") if melhor["fp"] else None, "projeto"
    if modo == "painel":
        comp = compensador_de(conj)
    else:
        if fc is None:                                   # a partida: a sugestão
            k, s, m = sugere(planta, Ts, atraso, pedida, tipos, de)[0]
            pm = margem_da(m, pedida)
            tipo, fc, fp = tipo or k, float(f"{m['fc']:.3g}"), float(f"{s.fp1:.3g}") if s.fp1 and (tipo or k) == k else None
        tipo = tipo or ("type3" if "type3" in tipos else "pi")
        comp = mc.design(planta, tipo, fc, pm or 60.0, Ts, atraso, fp if mc.KINDS[tipo][1] and tipo != "pid" else None)
        if conj and conj["forma"] == "pi" and tipo == "pi":   # o PI do painel soma ki·Ts·erro: projeta com a conta dele
            comp.integrator = "backward"
    return {**out, "comp": comp, "modo": modo, "tipo": tipo, "fc": fc, "pm": pm or 60.0, "fp": fp}


def com_ganho(comp, k):
    return comp if k == 1.0 else contas().Compensator(comp.ki * k, comp.fz1, comp.fz2, comp.fp1, comp.fp2, comp.integrator)


def _resumo(s, malha):
    """Uma malha da cascata para o alto da tela e para os campos dela."""
    return {"tipo": s["tipo"], "fc": s["fc"], "pm": s["pm"], "fp": s["fp"], "margens": _margens(malha.margins()),
            "compensador": {n: float(f"{v:.6g}") for n, v in malha.comp.parameters().items()}, "kp": float(f"{malha.comp.kp:.6g}")}


def calcula(pedido, r, c, atuadores, redes, pwm, Ts_painel):
    """A resposta da tela: a planta, o compensador, a malha e as curvas. O que não dá vira {"erro": …} com o que já se sabe (as
    opções e a planta), para a tela continuar de pé. Em cascata, as curvas são as da malha à vista (pedido["malha"]), e
    out["cascata"] traz os números das duas."""
    import numpy as np
    mc = contas()
    op = opcoes(r, c, atuadores, redes, pwm)
    solto = not pwm and not c.get("ativo") and op["fpwm"]     # ninguém escolheu o Ts ainda: uma amostra por período do PWM
    if solto:
        Ts_painel = float(f"{1 / op['fpwm']:.6g}")
    out = {"opcoes": op, "Ts_painel": Ts_painel, "atraso_painel": Ts_painel if solto else atraso_do_painel(c, pwm, Ts_painel), "numero": pedido.get("numero")}
    cas, na_interna, dig = pedido.get("cascata") is True, False, pedido.get("fonte") == "digitada"
    try:
        with np.errstate(all="ignore"):
            if cas and dig:
                (planta, dela), (p_int, dela_int) = plantas_digitadas(pedido, op)
                servem = []                              # (o n_ref em rpm do painel não é a referência de um w em rad/s: só a do mesmo nome)
                op["referencias"] = [q for q in op["referencias"] if _letra(q["nome"]) == _letra(dela["saida"])]
            else:
                pedido = saida_da_cascata(pedido, r, op, redes) if cas and r and op["comandos"] and op["medidas"] else pedido
                planta, dela = planta_pedida(pedido, r, op, redes)
            def mostra(p, **mais):
                out["planta"] = {**dela, "num": _lista(p.num, 5), "den": _lista(p.den, 5), "polos": _raizes(p.poles), "zeros": _raizes(p.zeros),
                                 "ganho": _finito(p.gain), "atraso": p.delay, **mais}
            mostra(planta)
            digital = pedido.get("digital", True) is not False
            Ts = numero(pedido.get("Ts"), Ts_painel, 1e-9, 10.0, "Ts") if digital else None
            atraso = numero(pedido.get("atraso"), out["atraso_painel"] if digital else 0.0, 0.0, 10.0, lingua.tr("projeto.n_atraso"))
            par = None
            if cas:
                if not dig:
                    p_int, dela_int, servem = planta_interna(pedido, planta, dela, r, op, redes)
                par = par_do_painel(op, dela["saida"], dela_int["saida"])
                op["conjuntos"] = par or []
            elif painel_em_cascata(op, c):               # uma malha só, e o código de agora tem duas: os ganhos do painel são de outra conta
                op["conjuntos"] = []
            conj = next((q for q in op["conjuntos"] if q["id"] == pedido.get("conjunto")), op["conjuntos"][0] if op["conjuntos"] else None)
            modo = pedido.get("modo") if pedido.get("modo") in CAMPOS["modo"] else ("painel" if conj else "projeto")
            if modo == "painel" and conj is None:
                modo = "projeto"
            k = numero(pedido.get("k"), 1.0, 1e-6, 1e6, lingua.tr("projeto.n_ganho"))
            sugerir = bool(pedido.get("sugerir"))
            modo = "projeto" if sugerir else modo         # (o painel ainda tem os ganhos dele: os sugeridos são outros)
            out.update(Ts=Ts, atraso=atraso, k=k, modo=modo, referencia=referencia_de(dela.get("saida"), op, pedido.get("referencia")))
            if cas:
                na_interna, conj = pedido.get("malha") == "interna", par and par[0]
                letra = sufixos(dela["saida"], dela_int["saida"])[1][1:]
                lim = limites_da_referencia(pedido, c, p_int, letra)
                out["cascata"] = {"malha": "interna" if na_interna else "externa", "saida": dela_int["saida"], "unidade": dela_int["unidade"], "medidas": servem, "letra": letra,
                                  "sufixos": sufixos(dela["saida"], dela_int["saida"]), "limites": list(lim) if math.isfinite(lim[1]) else None, "ponto": _finito(p_int.point.get("output")),
                                  "fora": not lim[0] <= (p_int.point.get("output") or 0.0) <= lim[1]}
                try:
                    s_int = compensa(p_int, pedido.get("interna") or {}, par and par[1], modo, Ts, atraso, sugerir, ("pi", "type2"))
                except mc.ControlError as e:
                    if na_interna:
                        raise
                    raise erro("na_interna", nome=dela_int["saida"], motivo=str(traduz(e))) from None
                base_int = mc.Loop(p_int, s_int["comp"], Ts, atraso)
                m_int = mc.Loop(p_int, com_ganho(s_int["comp"], k), Ts, atraso) if na_interna and k != 1.0 else base_int
                out["cascata"]["interna"] = _resumo(s_int, m_int)
                if not m_int.stable:
                    if not na_interna:
                        raise erro("interna_instavel", nome=dela_int["saida"])
                    p_ext = None
                else:
                    p_ext = mc.cascade(m_int, after=planta) if dig else mc.cascade(m_int, planta)
                s_ext = m_ext = None
                try:
                    if p_ext is not None:
                        s_ext = compensa(p_ext, pedido, conj, modo, Ts, atraso, sugerir, ("pi", "type2"), tuple(m_int.comp.parameters().values()))
                        m_ext = mc.Loop(p_ext, com_ganho(s_ext["comp"], 1.0 if na_interna else k))
                        out["cascata"]["externa"] = _resumo(s_ext, m_ext)
                except mc.ControlError as e:
                    if not na_interna:
                        mostra(p_ext, vista={"saida": dela["saida"], "unidade": dela["unidade"]}, entrada=f"{letra}_ref")
                        raise
                    out["cascata"]["erro_externa"] = str(traduz(e))
                out["ganho_d"] = _finito(planta.gain)
                if p_ext is not None:                    # as duas, para o diagrama: da atuação à medida interna, e dela à saída
                    out["cascata"]["plantas"] = {n: {"num": _lista(p.num, 5), "den": _lista(p.den, 5), "atraso": p.delay} for n, p in (("interna", p_int), ("externa", p_ext))}
                s, malha, base = (s_int, m_int, base_int) if na_interna else (s_ext, m_ext, m_ext if k == 1.0 else mc.Loop(p_ext, s_ext["comp"]))
                mostra(p_int if na_interna else p_ext, vista={"saida": dela_int["saida"], "unidade": dela_int["unidade"]} if na_interna else
                       {"saida": dela["saida"], "unidade": dela["unidade"]}, entrada=("u" if dig else "d") if na_interna else f"{letra}_ref")
            else:
                s = compensa(planta, pedido, conj, modo, Ts, atraso, sugerir)
                base = mc.Loop(planta, s["comp"], Ts, atraso)
                malha = base if k == 1.0 else mc.Loop(planta, com_ganho(s["comp"], k), Ts, atraso)
            if "sugestoes" in s:
                out["sugestoes"] = s["sugestoes"]
            out.update(tipo=s["tipo"], fc=s["fc"], pm=s["pm"], fp=s["fp"], modo=s["modo"], conjunto=conj and conj["id"])
            curvas(out, malha, base)
            if cas:
                out["degrau"] = degrau(pedido, malha, p_int if na_interna else planta, c, dela_int if na_interna else dela, op, dentro=None if na_interna else lim)
                ganhos = [no_painel(m.comp, q, modo == "painel" and k == 1.0, x) for m, q, x in
                          zip((m_int, m_ext), (par[1], par[0]) if par else (None, None), reversed(out["cascata"]["sufixos"])) if m is not None]
                if m_ext is not None:
                    atuais = {q["nome"]: float(q["valor"]) for q in c.get("parametros") or []}
                    # os limites só vão para um código que os lê: o desta tela, ou um que ainda vai nascer
                    extra = [{"nome": f"{letra}_{n}", "valor": v, "unidade": dela_int["unidade"]} for n, v in zip(("min", "max"), lim)
                             if math.isfinite(v) and (not par or f"{letra}_max" in atuais)]
                    out["painel"] = {"forma": "cascata", "parametros": [x for g in reversed(ganhos) for x in g["parametros"]] + extra, "troca_forma": any(g["troca_forma"] for g in ganhos),
                                     "igual": all(g["igual"] for g in ganhos) and all(abs(atuais.get(x["nome"], math.inf) - x["valor"]) <= 1e-4 * abs(x["valor"]) for x in extra)}
            else:
                out["degrau"] = degrau(pedido, malha, planta, c, dela, op)
                out["painel"] = no_painel(malha.comp, conj, intacto=modo == "painel" and k == 1.0)
    except mc.ControlError as e:
        cis = e.key in ("conduction", "singular") and r and pedido.get("fonte") != "digitada" and \
            sorted(x["nome"] for x in r["folhas"]["0"]["elementos"] if x["tipo"] == "SUBCIRCUIT" and x.get("ativo", True))
        muitas = e.key == "singular" and len(op.get("outras") or []) > 1   # uma carga em estrela: nenhum estado das outras chaves resolve
        out["ver_outras"] = e.key == "conduction" and bool(op.get("outras"))
        out["erro"] = lingua.tr("projeto.com_ci", nomes=", ".join(cis[:4])) if cis else \
            lingua.tr("projeto.muitas_chaves", n=len(op["outras"]) + 1) if muitas else str(traduz(e))
    except ErroProjeto as e:
        out["erro"] = str(e)
    return out


def curvas(out, malha, base):
    """O que a tela desenha de uma malha: as margens, o Bode e o lugar das raízes. base: a mesma malha com o ganho em 1 vez."""
    import numpy as np
    usado, Ts, m = malha.comp, malha.Ts, malha.margins()
    out["margens"] = _margens(m)
    out["compensador"], out["kp"] = {n: float(f"{v:.6g}") for n, v in usado.parameters().items()}, float(f"{usado.kp:.6g}")
    f = malha.frequencies(260)
    if Ts:                                               # em fs/2 o ganho do compensador é zero, e a fase não quer dizer nada
        f = f[f < 0.499 / Ts]
    h, g, cc = malha(f), malha.plant_response(f), usado(f, Ts)
    db = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-12))
    fase = np.degrees(np.unwrap(np.angle(h)))
    i = int(np.argmin(np.abs(np.log(f / m["fc"])))) if _finito(m["fc"]) else 0
    fase += 360 * round(((m["pm"] - 180 if _finito(m["fc"]) else fase[0]) - fase[i]) / 360)
    out["bode"] = {"f": _lista(f), "L": _lista(db(h), 5), "G": _lista(db(g), 5), "C": _lista(db(cc), 5), "fase": _lista(fase, 5),
                   "faseG": _lista(np.degrees(np.unwrap(np.angle(g))), 5), "faseC": _lista(np.degrees(np.unwrap(np.angle(cc))), 5)}
    ks, ps = base.root_locus()
    if len(ks) > 500:                                    # o desenho não precisa de mais: fica o ganho 1 e os extremos
        escolhe = np.unique(np.concatenate([np.linspace(0, len(ks) - 1, 500).astype(int), [int(np.argmin(np.abs(ks - 1)))]]))
        ks, ps = ks[escolhe], ps[escolhe]
    limite = base.critical_gain()
    out["raizes"] = {"k": _lista(ks, 5), "ramos": [[_lista(x.real), _lista(x.imag)] for x in ps.T], "polos": _raizes(malha.poles()), "limite": _finito(limite),
                     "abertos": _raizes(base.poles(0.0)), "zeros": _raizes(zeros_da_malha(base)), "no_limite": _raizes(base.poles(limite)) if math.isfinite(limite) else []}


def limites_do_painel(c, tipo_comando, vbase=0.0):
    v = {q["nome"]: float(q["valor"]) for q in c.get("parametros") or []}
    if tipo_comando == "fonte":
        topo = next((v[n] for n in ("Vmax", "vmax", "umax", "Umax") if v.get(n, 0) > 0), None)
        return (-topo, topo) if topo else None
    if tipo_comando == "chave":
        return 0.0, (v["dmax"] if 0 < v.get("dmax", 0) <= 1 else 1.0) * (vbase or 1.0)
    return None


def degrau(pedido, malha, planta, c, dela, op, dentro=None):
    """A resposta ao degrau na referência, amostra a amostra, com os limites da atuação. dentro: na malha externa de uma cascata, os
    limites da referência da interna; a atuação mostrada é essa referência, e a medida da interna vai junto."""
    import numpy as np
    tam = numero(pedido.get("degrau"), None, nome=lingua.tr("projeto.n_degrau"))
    if not tam:
        tam = tamanho_do_acionamento(c, dela.get("saida"), op) or float(f"{0.01 * abs(planta.point.get('output') or 100):.2g}")
    tempo = numero(pedido.get("tempo"), None, 1e-9, 1e3, lingua.tr("projeto.n_tempo"))
    lim = limites_do_painel(c, dela.get("tipo_comando"), dela.get("vbase"))
    base = dela.get("vbase") or 1.0
    y0, partida = float(planta.point.get("output", 0.0)), planta.point.get("duty", planta.point.get("input", 0.0)) * base
    if lim and not lim[0] < partida < lim[1]:
        lim = None
    if tempo is None:
        fc = malha.margins()["fc"]
        p = malha.poles()
        taxa = -np.log(np.maximum(np.abs(p), 1e-12)) / malha.Ts if malha.Ts else -p.real
        taxa = taxa[taxa > 0]
        tempo = min(5 / float(np.min(taxa)) if malha.stable and len(taxa) else 1e9, 25 / fc if math.isfinite(fc) and fc > 0 else 1e9)
        tempo = float(f"{tempo:.2g}") if tempo < 1e9 else 1e-2
    i, d = None, None
    if dentro and malha.Ts:
        q, i0 = passo_da_cascata(malha, tam, tempo, dentro, lim, partida), malha.plant.point["reference"]
        t, y, u, i, d = q["t"], q["y"], q["reference"], q["inner"], q["u"] / base
        satura_d = bool(lim and (float(d.max()) >= lim[1] / base - 1e-12 or float(d.min()) <= lim[0] / base + 1e-12))
        lim = list(dentro) if dentro[0] <= i0 <= dentro[1] and math.isfinite(dentro[1]) else None
    elif dentro:
        (t, y, u), lim, satura_d = malha.step(tam, time=tempo), None, False
    else:
        t, y, u = malha.step(tam, time=tempo, limits=lim if malha.Ts else None, start=(y0, partida))
        u = u / base
        lim, satura_d = [x / base for x in lim] if lim else None, False
    if len(t) > 1200:
        passo = len(t) // 1000 + 1
        t, y, u, i = t[::passo], y[::passo], u[::passo], i if i is None else i[::passo]
    alto = max(abs(float(v) - y0) for v in y) if len(y) else 0.0
    if alto > 1e6 * abs(tam):                            # instável: corta onde já saiu da tela
        fim = int(np.argmax(np.abs(y - y0) > 50 * abs(tam))) + 1
        t, y, u, i = t[:fim], y[:fim], u[:fim], i if i is None else i[:fim]
    pico = float(((y - y0) / tam).max()) if len(y) else 0.0
    fora = [i for i in range(len(y)) if abs((float(y[i]) - y0) / tam - 1) > 0.02]
    assenta = float(t[fora[-1] + 1]) if fora and fora[-1] + 1 < len(t) else (0.0 if not fora else None)
    return {"t": _lista(t), "y": _lista(y, 8), "u": _lista(u), "i": None if i is None else _lista(i), "satura_d": satura_d, "tamanho": tam, "tempo": tempo, "y0": y0, "limites": list(lim) if lim else None,
            "satura": bool(lim and (float(u.max()) >= lim[1] - 1e-12 or float(u.min()) <= lim[0] + 1e-12)), "pico": pico, "assenta": assenta}


def passo_da_cascata(malha, tam, tempo, da_ref, da_atuacao, partida):
    """O degrau da externa com o que acontece dentro: a referência da interna, a medida dela e a atuação, cada uma com o seu limite."""
    ponto, livre = malha.plant.point, (-math.inf, math.inf)
    i0 = ponto["reference"]
    return malha.step_inside(tam, min(int(math.ceil(tempo / malha.Ts)) + 1, 200_000), da_ref if da_ref[0] <= i0 <= da_ref[1] else livre,
                             (float(ponto.get("output", 0.0)), i0, partida), da_atuacao or livre)


def referencia_de(saida, op, pedida=None):
    """O parâmetro que é a referência da saída: o pedido, ou o do mesmo tipo (v_ref para v_o), ou o único."""
    nomes = [q["nome"] for q in op["referencias"]]
    if pedida in nomes:
        return pedida
    return next((n for n in nomes if saida and n[0].lower() == saida[0].lower()), nomes[0] if len(nomes) == 1 else None)


def tamanho_do_acionamento(c, saida, op):
    ref = referencia_de(saida, op)
    v = next((q["valor"] for q in op["referencias"] if q["nome"] == ref), None)
    for q in c.get("acionamentos") or []:
        if ref and q["alvo"] == f"p:{ref}" and q["valor"] != v:
            return float(f"{q['valor'] - v:.6g}")
    return None


def no_painel(comp, conj, intacto, sufixo=""):
    """Os parâmetros que estes ganhos dão no painel e se já são os que estão lá: {"forma", "parametros": [{nome, valor, unidade}],
    "igual"}. Um par Kp e Ki só guarda um PI: outro tipo pede os parâmetros do módulo compensador."""
    if conj and conj["forma"] == "pi" and not (comp.fz2 or comp.fp1 or comp.fp2):
        novos = {conj["nomes"]["kp"]: comp.kp, conj["nomes"]["ki"]: comp.ki}
        unid = {conj["nomes"]["kp"]: "", conj["nomes"]["ki"]: "1/s"}
        forma, atuais = "pi", {conj["nomes"][k]: v for k, v in conj["valores"].items()}
    else:
        s = conj["sufixo"] if conj else sufixo
        novos = {k + s: v for k, v in comp.parameters().items()}
        unid = {k + s: "1/s" if k == "ki" else "Hz" for k in comp.parameters()}
        forma, atuais = "compensador", {conj["nomes"][k]: v for k, v in conj["valores"].items()} if conj else {}
    pars = [{"nome": n, "valor": float(f"{v:.5g}"), "unidade": unid[n]} for n, v in novos.items()]
    igual = all(n["nome"] in atuais and abs(n["valor"] - atuais[n["nome"]]) <= 1e-4 * max(abs(n["valor"]), abs(atuais[n["nome"]])) for n in pars)
    return {"forma": forma, "parametros": pars, "igual": intacto or igual, "troca_forma": bool(conj and conj["forma"] == "pi" and forma != "pi")}


# ------------------------------------------------------------------------------------------------ a rodada contra o calculado
def bordas(r, fpwm, t0, t1):
    """Os instantes em que um pulso lento do circuito muda entre t0 e t1 (a carga que entra no meio da simulação): a conta é a do
    SIGNAL retangular do motor, em nível alto enquanto a fração de f·t − fase/360 é menor que a razão cíclica."""
    out = []
    for e in r["folhas"]["0"]["elementos"]:
        q = e.get("par") or {}
        f = q.get("frequenz", 0.0)
        if e["tipo"] != "SIGNAL" or not e.get("ativo", True) or q.get("typQuelle") != 404.0 or not 0 < f < (fpwm or math.inf) / 5:
            continue
        for a in (q.get("phase", 0.0) / 360, q.get("phase", 0.0) / 360 + q.get("tastverhaeltnis", 0.5)):
            n = math.floor(t0 * f - a) + 1
            while (n + a) / f < t1 and len(out) < 1000:
                if (n + a) / f > t0 * (1 + 1e-9):
                    out.append((n + a) / f)
                n += 1
    return sorted(out)


def nivel_do_pwm(planta, fpwm, dt):
    """Quanto a saída muda, em regime, quando a largura do pulso muda de um passo da simulação: abaixo disso o PWM não tem como
    acertar, e a saída fica indo e voltando em torno da referência."""
    return abs(planta.gain) * fpwm * dt if fpwm and dt and math.isfinite(planta.gain) else 0.0


def compara(arquivo, pedido, r, c, atuadores, redes, pwm, Ts_painel):
    """O degrau da referência na última rodada contra o calculado com os parâmetros que rodaram: as duas curvas e a maior
    diferença. A rodada guarda no meta os parâmetros e os acionamentos."""
    import json
    import numpy as np
    mc = contas()
    z = np.load(arquivo)
    meta = json.loads(str(z["meta"]))
    rodou = meta.get("controle") or {}
    pars = [{"nome": k, "valor": v} for k, v in (rodou.get("parametros") or {}).items()]
    c2 = {**c, "parametros": pars, "Ts": rodou.get("Ts") or Ts_painel}
    op = opcoes(r, c2, atuadores, redes, pwm)
    cas = pedido.get("cascata") is True
    if cas and pedido.get("fonte") == "digitada":        # os nomes são os da pessoa: não dá para saber qual sinal da rodada é cada um
        raise erro("rodada_sem_ganhos")
    conj = next((q for q in op["conjuntos"] if q["id"] == pedido.get("conjunto")), op["conjuntos"][0] if op["conjuntos"] else None)
    if conj is None or (not cas and painel_em_cascata(op, c2)):
        raise erro("rodada_sem_ganhos")
    try:
        with np.errstate(all="ignore"):
            pedido = saida_da_cascata(pedido, r, op, redes) if cas else pedido
            planta, dela = planta_pedida(pedido, r, op, redes)
            saida = dela.get("saida") or pedido.get("saida")
            ref = referencia_de(saida, op, pedido.get("referencia"))
            if not ref:
                raise erro("sem_referencia")
            ac = next((q for q in meta.get("acionamentos") or [] if q["alvo"] == f"p:{ref}"), None)
            if ac is None:
                raise erro("rodada_sem_degrau", ref=ref)
            if saida not in z.files:
                raise erro("rodada_sem_sinal", nome=saida)
            antes = next(q["valor"] for q in pars if q["nome"] == ref)
            if dela.get("tipo_comando") == "chave" and pedido.get("alvo") is not None and ref[0].lower() == saida[0].lower() and abs(antes - planta.point["output"]) > 1e-6 * abs(antes):
                planta, dela = planta_pedida({**pedido, "alvo": antes, "d": None}, r, op, redes)   # rodou em outro valor: o ponto é o da rodada
            tam = float(ac["valor"]) - antes
            if not tam:
                raise erro("rodada_sem_degrau", ref=ref)
            t, y = z["t"], z[saida]
            t0 = float(ac["t"])
            seguintes = [q["t"] for q in meta.get("acionamentos") or [] if q["t"] > t0]
            fim = min([float(t[-1]), *seguintes])
            fim = min([fim, *bordas(r, op["fpwm"], t0, fim)])   # até a primeira coisa que muda além da referência
            Ts = numero(pedido.get("Ts"), c2["Ts"], 1e-9, 10.0, "Ts") if pedido.get("digital", True) is not False else None
            atraso = numero(pedido.get("atraso"), atraso_do_painel(c, pwm, c2["Ts"]) if Ts else 0.0, 0.0, 10.0, lingua.tr("projeto.n_atraso"))
            entre = None
            if cas:
                p_int, dela_int, _ = planta_interna(pedido, planta, dela, r, op, redes)
                par = par_do_painel(op, dela["saida"], dela_int["saida"])
                if par is None:
                    raise erro("rodada_sem_ganhos")
                malha = mc.Loop(mc.cascade(mc.Loop(p_int, compensador_de(par[1]), Ts, atraso), planta), compensador_de(par[0]))
                entre = limites_da_referencia({}, c2, p_int, sufixos(dela["saida"], dela_int["saida"])[1][1:])
            else:
                malha = mc.Loop(planta, compensador_de(conj), Ts, atraso)
            calc = degrau({}, malha, planta, c2, dela, op, dentro=entre)
            tempo = numero(pedido.get("tempo"), None, 1e-9, 1e3) or calc["tempo"]
            tempo = min(tempo, fim - t0)
            if tempo <= 0:
                raise erro("rodada_sem_degrau", ref=ref)
            lim = limites_do_painel(c2, dela.get("tipo_comando"), dela.get("vbase"))
            base = dela.get("vbase") or 1.0
            partida = planta.point.get("duty", planta.point.get("input", 0.0)) * base
            if entre and Ts:
                q = passo_da_cascata(malha, tam, tempo, entre, lim if lim and lim[0] < partida < lim[1] else None, partida)
                tm, ym = q["t"], q["y"]
            else:
                tm, ym, _ = malha.step(tam, time=tempo, limits=lim if Ts else None, start=(float(planta.point.get("output", 0.0)), partida) if not entre else None)
    except mc.ControlError as e:
        raise traduz(e) from None
    per = 1 / op["fpwm"] if op["fpwm"] else 0.0
    ultimo = t[(t >= t0 - max(per * 5, 2e-3 * (float(t[-1]) - float(t[0])))) & (t <= t0)]
    base = float(np.mean(y[(t >= ultimo[0]) & (t <= t0)])) if len(ultimo) else float(np.interp(t0, t, y))
    dentro = (t >= t0) & (t <= t0 + tempo)
    ts, ys = t[dentro] - t0, y[dentro] - base            # o degrau, a partir do valor médio que a saída tinha
    avisos = []
    # a saída ainda se mexia quando o degrau entrou (a partida do circuito): a média da metade final do trecho logo antes contra a da
    # metade inicial, quando a mudança passa do vaivém em torno dela (a ondulação e os níveis do PWM não são a partida)
    trecho = max(min(tempo / 2, t0 / 2), per * 10)
    a, b = y[(t > t0 - trecho) & (t <= t0 - trecho / 2)], y[(t > t0 - trecho / 2) & (t <= t0)]
    if len(a) > 3 and len(b) > 3 and abs(b.mean() - a.mean()) > max(0.05 * abs(tam), float(np.std(np.concatenate([a - a.mean(), b - b.mean()])))):
        avisos.append(lingua.tr("projeto.av_mexendo", t=legivel(1e3 * t0), depois=legivel(float(f"{1e3 * max(2.2 * (calc['assenta'] or calc['tempo']), 2 * t0):.2g}"))))
    if per and len(t) > 1:                               # a conta é da média: a ondulação do chaveamento não conta como diferença
        area = np.concatenate([[0.0], np.cumsum(np.diff(t) * ((y[1:] + y[:-1]) / 2 - base))])   # (do desvio: os 24 V da saída multiplicariam o arredondamento do t)
        x1 = np.minimum(t0 + tm + per / 2, min(t[-1], fim))   # (sem entrar no que vem depois do trecho, como a carga)
        x0 = np.maximum(x1 - per, t[0])
        ref_m = (np.interp(x1, t, area) - np.interp(x0, t, area)) / np.maximum(x1 - x0, 1e-15)
    else:
        ref_m = np.interp(tm, ts, ys) if len(ts) > 1 else np.zeros_like(tm)
    dif = float(np.max(np.abs(ref_m - (ym - ym[0])))) if len(tm) else 0.0
    nivel = nivel_do_pwm(planta, op["fpwm"], meta.get("dt_gecko"))
    if nivel > abs(tam) / 10 and dif > 0.05 * abs(tam):
        avisos.append(lingua.tr("projeto.av_passo", dt=legivel(1e6 * meta["dt_gecko"]), niveis=round(1 / (meta["dt_gecko"] * op["fpwm"])), nivel=legivel(float(f"{nivel:.2g}"))))
    if len(ts) > 1500:
        passo = len(ts) // 1200 + 1
        ts, ys = ts[::passo], ys[::passo]
    return {"t": _lista(ts), "y": _lista(ys + float(ym[0]), 8), "tm": _lista(tm), "ym": _lista(ym, 8), "tamanho": tam, "t0": t0, "diferenca": dif,
            "rel": dif / abs(tam), "referencia": ref, "saida": saida, "parametros": {q["nome"]: q["valor"] for q in pars}, "rotulo": meta.get("rotulo"), "dt": meta.get("dt_gecko"), "avisos": avisos}
