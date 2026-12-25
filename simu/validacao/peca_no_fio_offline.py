"""O corte do fio debaixo de uma peça (simu/servidor.py: curtos_da_folha, plano_separa, separa, corta_ao_por), sem servidor no
ar e com um Gecko de mentira (o texto do arquivo e os comandos que o editor usa). Quem confere é a regra de ligação do Gecko
escrita aqui à parte (PotentialArea e NetzlisteAllg: a ordem das junções, a prioridade dos nomes, os terminais de cada peça na
geometria dele). Em folhas sorteadas e nos circuitos de exemplo, com e sem os nomes que uma rodada escreve: a peça sai do curto,
nenhuma ligação nova aparece e nada do que estava no nó fica fora dos dois lados. E os casos achados nas revisões de 24/12: motor,
transformador, indutor acoplado, acoplamento magnético, bloco dentro de bloco, nome só no fio que saiu, fio à vista ao lado de
um bloco, peça desativada, girar duas vezes, dois pedidos ao mesmo tempo, simulação andando."""
import collections
import copy
import importlib.util
import io
import itertools
import json
import os
import random
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
T = Path(tempfile.mkdtemp(prefix="peca_no_fio_"))
sys.dont_write_bytecode = True
os.environ.update(MAISIM_PERFIL="teste", MAISIM_PORTA_MOTOR="1", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"),
                  MAISIM_SIMU_CACHE=str(T / "cache"), MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                  MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"), MAISIM_CONTEXTOS=str(T / "dados" / "contextos"),
                  MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"),
                  MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_PUBLICA_SCOPE="nenhum")
sys.path.insert(0, str(P))
import ipes  # noqa: E402
spec = importlib.util.spec_from_file_location("srv", P / "servidor.py")
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


# ------------------------------------------------------------------------------------------------ a regra do Gecko, à parte
def terminais(e):
    """[(peça, índice, ponto, nome)]: os terminais de potência como o Gecko os tem."""
    if e["tipo"] in ("SUBCIRCUIT", "TERM"):
        return [(e["nome"], i, (t["x"], t["y"]), (e["entradas"] or [""])[0] if e["tipo"] == "TERM" else t.get("rotulo") or "")
                for i, t in enumerate(e["terminais"]) if (t.get("dom") or e["dom"]) == "LK"]
    if e["dom"] != "LK":
        return []
    g, out = ipes.GEOMETRIA[e["id_gecko"]], []
    sx, sy = {503: (0, 1), 501: (0, -1), 502: (1, 0), 504: (-1, 0)}[e["dir"]]
    for lista, nomes in ((g["entradas"], e["entradas"]), (g["saidas"], e["saidas"])):
        for k, p in enumerate(lista):
            if p is not None:
                ponto = (e["x"] + sx * p["dist"], e["y"] + sy * p["dist"]) if isinstance(p, dict) else ipes.ponto_gecko(e, *p)
                out.append((e["nome"], len(out), ponto, nomes[k] if k < len(nomes) else ""))
    return out


def nos(fl, escreve=False, nomes=True):
    """{(peça, terminal) ou ("w", k): número do nó} de uma folha. Os trechos se juntam na ordem do Gecko (testMergeConnection), e o
    nome de maior prioridade fica (com a mesma, o do primeiro). escreve: os nomes finais vão para a folha, como no fim de uma
    rodada; nomes=False: só o que os fios ligam."""
    fios = [w for w in fl["fios"] if w["dom"] == "LK"]
    for p in reversed(fl.get("pontos", [])):             # os fios de um ponto só, que o desenho não mostra
        fios.insert(p["antes"], p)
    fios = [w for w in fios if w.get("ativo", True) and not w.get("magnetico")]
    ts = [(e, t) for e in fl["elementos"] if e["ativo"] for t in terminais(e)]
    areas = [[set(map(tuple, w["pts"])), {tuple(w["pts"][0]), tuple(w["pts"][-1])}, w["rotulo"] or "", [("w", k)]] for k, w in enumerate(fios)]
    areas += [[{t[2]}, {t[2]}, t[3], [(t[0], t[1])]] for _, t in ts]
    def junta(a, b):
        a[0] |= b[0]; a[1] |= b[1]; a[2] = a[2] or b[2]; a[3] = a[3] + b[3]
    mudou = True
    while mudou:
        mudou, lista, ja = False, list(areas), set()
        for i, a in enumerate(lista):
            for b in lista[i + 1:]:
                if id(b) not in ja and (a[0] & b[1] or b[0] & a[1]):
                    junta(a, b)
                    ja.add(id(b))
                    areas = [x for x in areas if x is not a and x is not b] + [a]
                    mudou = True
    if escreve:
        nome = {m: a[2] or f"n{k}" for k, a in enumerate(areas) for m in a[3]}      # sem nome, o Gecko dá um número: único aqui
        for k, w in enumerate(fios):
            w["rotulo"] = nome["w", k]
        for e, t in ts:
            poe_nome(e, t[1], nome[t[0], t[1]])
    grupo, out = {}, {}
    for k, a in enumerate(areas):
        n = grupo.setdefault(a[2], k) if a[2] and nomes else k
        out.update({m: n for m in a[3]})
    return out


def poe_nome(e, i, nome):
    if e["tipo"] in ("SUBCIRCUIT", "TERM"):
        e["entradas"] = (e["entradas"] + [""] * (i + 1))[:max(len(e["entradas"]), i + 1)]
        e["entradas"][i] = e["terminais"][i]["rotulo"] = nome
        return
    n = len(ipes.GEOMETRIA[e["id_gecko"]]["entradas"])
    lista, k = ("entradas", i) if i < n else ("saidas", i - n)
    e[lista] = (e[lista] + [""] * (k + 1))[:max(len(e[lista]), k + 1)]
    e[lista][k] = nome
    if i < len(e["terminais"]):
        e["terminais"][i]["rotulo"] = nome


def confere(antes, depois, nome):
    """O que o corte da peça nome estragou (None: nada): ainda em curto, ligação nova, ou alguém do nó que ficou fora dos dois lados."""
    a, d = nos(antes), nos(depois)
    if d[nome, 0] == d[nome, 1]:
        return "ainda em curto"
    termos = [t for t in a if t[0] != "w"]
    por_no = {}
    for t in termos:
        if a[t] != por_no.setdefault(d[t], a[t]):
            return f"ligação nova em {t}"
    lados = {d[nome, 0], d[nome, 1]}
    fora = [t for t in termos if a[t] == a[nome, 0] and d[t] not in lados]
    if fora:
        return f"{fora[0]} ficou fora dos dois lados"
    partidos = {}
    for t in termos:
        if a[t] != a[nome, 0]:
            partidos.setdefault(a[t], set()).add(d[t])
    if any(len(x) > 1 for x in partidos.values()):
        return "outro nó se partiu"
    return None


# ------------------------------------------------------------------------------------------------ o arquivo e o Gecko de mentira
NIX = "NIX_NIX_NIX"
TYP = {"R": 1, "C": 3, "U": 4, "K": 9, "Lc": 12, "M-DC": 14, "PMSM": 15, "OP-AMP": 22, "Trans": 23, "TERM": 29, "BJT": 33}
TYP.update({i: t for (fam, t), (i, _) in ipes.CATALOGO.items() if fam == "C" and i in TYP})
uids = itertools.count(1000)


def el(nome, tipo, x, y, dir=503, nomes=(), folha="0", uid=None, ativo=1, dom="LK", typ=None, mais=""):
    g = ipes.GEOMETRIA.get(tipo) or {"entradas": [0], "saidas": [0]}
    n = len(g["entradas"]) if tipo != "TERM" else 1
    nomes = list(nomes) + [""] * (n + len(g["saidas"]) - len(nomes))
    lin = lambda v: "".join("/" + (s or NIX) for s in v)
    return (f"\ne{dom} (0)\n<Element{dom}>\nlabelAnfangsKnoten[] {lin(nomes[:n])}\nlabelEndKnoten[] {lin(nomes[n:])}\nenabledShorted {ativo}\n"
            f"parentSheetIdentifier {folha}\ntyp {typ or TYP[tipo]}\nuniqueObjectIdentifier {uid or next(uids)}\nx {x}\ny {y}\nparameter[] 0.0 \n"
            f"parameterString[] /{NIX}/{NIX}/0\norientierung {dir}\nidStringDialog {nome}\n{mais}dxTxt 2.0\ndyTxt 2.0\n<\\Element{dom}>\n")


def bloco(nome, uid, x, y, folha="0", nomes=(), bx=6, by=5):
    lab = "".join("/" + (s or NIX) for s in nomes)
    return re.sub(r"labelAnfangsKnoten\[\] [^\n]*\nlabelEndKnoten\[\] [^\n]*", lambda _: f"labelAnfangsKnoten[] {lab}\nlabelEndKnoten[] ",
                  el(nome, "SUB", x, y, folha=folha, uid=uid, dom="SPECIAL", typ=27, mais=f"blockSizeX {bx}\nblockSizeY {by}\nworksheetSizeX 60\nworksheetSizeY 50\n"))


def fio(*cantos, rot="", folha="0"):
    p = srv.expande(cantos)
    return (f"\nverbindungLK  (0)\n<Verbindung>\nlabel {rot or NIX}\nx[] {' '.join(str(x) for x, _ in p)} \ny[] {' '.join(str(y) for _, y in p)} \n"
            f"enabledShorted 1\nparentSheetIdentifier {folha}\nconnectorType 0\n<\\Verbindung>\n")


FIM = "\noptimizerName[] \noptimizerValue[]  \n\ndt 1.0E-6\ntDURATION 0.001\nsolverType 0\nworksheetSizeX 160\nworksheetSizeY 100\n"
GIRA = {503: 504, 504: 501, 501: 502, 502: 503}


class Gecko:
    """O outro lado da conexão do motor: o texto do arquivo e os comandos que mudam uma peça."""
    def __init__(self, texto):
        self.texto, self.pedidos, self.r, self.atraso = texto, [], "", {}

    def write(self, linha):
        p = linha.split(); c = p[0]; self.pedidos.append(c)
        time.sleep(self.atraso.get(c, 0))
        self.r = "OK "
        if c == "SAVEAS":
            Path(linha.rstrip("\n")[7:]).write_text(self.texto, encoding="utf-8", newline="\n")      # como o Gecko grava, também no Windows
        elif c == "OPEN":
            self.texto = Path(linha.rstrip("\n")[5:]).read_text(encoding="utf-8")
        elif c == "CREATE":
            self.texto = el(p[1], p[4], int(p[2]), int(p[3])) + self.texto
        elif c in ("ROTATE", "MOVE"):
            m = next(m for m, n, _, _ in srv.blocos_elementos(self.texto) if n == p[1].split("#")[-1])
            b = m.group(0)
            b = re.sub(r"\norientierung (\d+)", lambda q: f"\norientierung {GIRA[int(q.group(1))]}", b) if c == "ROTATE" else \
                re.sub(r"\ny \S+", f"\ny {p[3]}", re.sub(r"\nx \S+", f"\nx {p[2]}", b, count=1), count=1)
            self.texto = self.texto[:m.start()] + b + self.texto[m.end():]
        elif c == "POS":
            b = next(m for m, n, _, _ in srv.blocos_elementos(self.texto) if n == p[1].split("#")[-1]).group(0)
            self.r = "OK " + re.search(r"\nx (\S+)", b).group(1) + " " + re.search(r"\ny (\S+)", b).group(1)
        elif c == "SETP":
            m = next(m for m, n, _, _ in srv.blocos_elementos(self.texto) if n == p[1])
            if p[2] == "enabled":
                self.texto = self.texto[:m.start()] + re.sub(r"\nenabledShorted \d", f"\nenabledShorted {int(float(p[3]))}", m.group(0)) + self.texto[m.end():]
        elif c == "GETP":
            self.r = "OK 0.5"

    def flush(self):
        pass

    def readline(self):
        return self.r + "\n"


def abre(*blocos):
    """O circuito no Gecko de mentira; devolve ele e o estado como a página o vê."""
    m = srv.Motor(1)
    m.f, m.vigia = Gecko("".join(blocos) + FIM), None
    srv.MOTOR = m
    srv.pilha.clear()
    srv.editor.update(aberto=None, ultimo=None, assinatura=None, base=None, cortes=None, cortes_antes=None)
    srv.rodada["estado"] = ""
    r = srv.estado()
    srv.marca_base()
    return m.f, r


class Pedido(srv.Manipulador):
    def __init__(self, rota, corpo):
        b = json.dumps(corpo).encode()
        self.path, self.rfile, self.saiu, self.client_address, self._pedido_id = "/maisim/simu" + rota, io.BytesIO(b), None, ("127.0.0.1", 1), None
        self._edita = False
        self.headers = {"Content-Length": str(len(b)), "Content-Type": "application/json"}

    def _resposta(self, codigo, dados, *a, **k):
        self.saiu = (codigo, json.loads(json.dumps(dados)))


srv.pedido_local = srv.host_local = lambda *a: True


def pede(rota, **corpo):
    p = Pedido(rota, corpo)
    p._do_post()
    return p.saiu


cmd = lambda op, *a: pede("/editor/cmd", op=op, args=list(a))
separa = lambda nome, *folhas: pede("/editor/separar", nome=nome, folhas=list(folhas) or ["0"])
folha = lambda r, f="0": r[1]["folhas"][f] if isinstance(r, tuple) else r["folhas"][f]
fios = lambda r, f="0": sorted((tuple(w["pts"][0]), tuple(w["pts"][-1]), w["rotulo"]) for w in folha(r, f)["fios"])
curtos = lambda r, f="0": folha(r, f).get("curtos") or {}
ALTO, BAIXO = ((4, 9), (4, 6), (24, 6), (24, 9)), ((4, 13), (4, 16), (24, 16), (24, 13))


def malha(*mais, rot="", nomes=("", "")):
    """U.1 à esquerda, R.1 à direita e o fio de cima em y = 6; nomes: os dos terminais (os que uma rodada escreve)."""
    return abre(el("U.1", "U", 4, 11, nomes=nomes), el("R.1", "R", 24, 11, nomes=nomes), fio(*ALTO, rot=rot), fio(*BAIXO, rot=nomes[1]), *mais)


# 1. folhas sorteadas
R = random.Random(int(os.environ.get("SEMENTE", 2412)))


def sorteia():
    L, A = 13, 8
    nome = lambda: R.choice(["", "", "", "", "a", "a", "b"])
    out = []
    for k in range(R.randint(1, 5)):
        tipo = R.choice(["R", "R", "R", "R", "C", "Lc", "BJT", "OP-AMP", "K", "Trans", "PMSM"])
        out.append(el(f"X.{k}", tipo if k else "R", R.randint(2, L - 2), R.randint(2, A - 2), R.choice([503, 501, 502, 502, 504]), [nome() for _ in range(5)], ativo=int(R.random() > .07)))
    if R.random() < .15:
        u = str(next(uids))
        out += [bloco("S.1", u, R.randint(2, 5), R.randint(1, 3), nomes=[nome(), nome()], bx=R.randint(2, 6), by=3),
                re.sub(r"\ntyp 29", "\nterminalLocation 1\ntyp 29", el("T.a", "TERM", 0, 20, folha=u)),
                re.sub(r"\ntyp 29", f"\nterminalLocation {R.choice([1, 2])}\ntyp 29", el("T.b", "TERM", 60, 40, folha=u))]
    for k in range(R.randint(1, 6)):
        c, deitado = [(R.randint(0, L), R.randint(0, A))], R.random() < .7
        if k == 0 and R.random() < .8:                    # um fio que passa pela primeira peça
            x, y, d = (int(re.search(rf"\n{q} (\d+)", out[0]).group(1)) for q in ("x", "y", "orientierung"))
            a, b, sx, sy = R.randint(2, 5), R.randint(2, 5), int(d in (502, 504)), int(d in (501, 503))
            c = [(x - a * sx, y - a * sy), (x + b * sx, y + b * sy)]
            if R.random() < .5:
                c.reverse()
        for _ in range(R.choice([0, 0, 1, 2]) if len(c) > 1 else R.choice([1, 1, 2, 2, 3])):
            x, y = c[-1]
            q = (R.randint(0, L), y) if deitado else (x, R.randint(0, A))
            deitado = not deitado
            if q != c[-1]:
                c.append(q)
        if len(c) > 1:
            out.append(fio(*c, rot=nome()))
    return out


def limpa_volta(fl):
    """A folha com os nomes já de uma rodada (nos escreve)."""
    fl = copy.deepcopy(fl)
    nos(fl, escreve=True)
    return fl


def experimenta(fl, conta, ex):
    """Cada peça em curto da folha: a marca confere com a regra e o corte não estraga nada."""
    n = nos(fl)
    dois = [e["nome"] for e in fl["elementos"] if e["ativo"] and e["tipo"] != "TERM" and len(terminais(e)) == 2 and len({t[2] for t in terminais(e)}) == 2]
    c = srv.curtos_da_folha(fl)
    for x in dois:
        if (n[x, 0] == n[x, 1]) != (x in c):
            conta["marca"] = conta.get("marca", 0) + 1; ex.setdefault("marca", (x, fl))
    if set(c) - set(dois):
        conta["marca"] = conta.get("marca", 0) + 1; ex.setdefault("marca", (set(c) - set(dois), fl))
    for x in c:
        p = srv.plano_separa(srv._folha_lk(fl), x)
        conta["em curto"] = conta.get("em curto", 0) + 1
        if p is None:
            continue
        conta["cortes"] = conta.get("cortes", 0) + 1
        d = copy.deepcopy(fl)
        por = {e["nome"]: e for e in d["elementos"]}
        novos = []
        vez = collections.Counter()
        for w in d["fios"]:
            c_ = (tuple(map(tuple, w["pts"])), w["rotulo"] or "")
            novos += [dict(w, pts=[list(q) for q in pts], rotulo=rot) for pts, rot in p["fios"].get((*c_, vez[c_]), [(w["pts"], w["rotulo"])])] if w["dom"] == "LK" else [w]
            vez[c_] += w["dom"] == "LK"
        d["fios"] = novos
        for (peca, lista, k, _), (_, novo) in p["rotulos"].items():
            e = por[peca]
            i = k if lista == "e" else len(ipes.GEOMETRIA[e["id_gecko"]]["entradas"]) + k
            poe_nome(e, i, novo)
        erro = confere(fl, d, x)
        if erro:
            conta["estragos"] = conta.get("estragos", 0) + 1; ex.setdefault("estragos", (erro, x, fl))


def mostra(ex):
    for k, v in ex.items():
        fl = v[-1]
        print("     ", k, v[:-1], "|", [(e["nome"], e.get("id_gecko"), e["x"], e["y"], e["dir"], e["entradas"], e["saidas"], e["ativo"]) for e in fl["elementos"]],
              [(w["pts"][0], w["pts"][-1], len(w["pts"]), w["rotulo"]) for w in fl["fios"]])


def le(blocos):
    arq = T / "folha.ipes"
    arq.write_text("".join(blocos) + FIM, encoding="utf-8", newline="\n")
    return ipes.monta(arq)["folhas"]["0"]


conta, ex = {}, {}
for _ in range(int(os.environ.get("SORTEIOS", 600))):
    fl = le(sorteia())
    experimenta(limpa_volta(fl), conta, ex)              # com os nomes de uma rodada
    for e in fl["elementos"]:                            # e só com os dos fios (o circuito ainda não rodou)
        for i in range(len(terminais(e))):
            poe_nome(e, i, "")
    por_trecho, g = {}, nos(fl, nomes=False)
    for k, w in enumerate([w for w in fl["fios"] if w["dom"] == "LK"]):       # um nome por trecho, em parte dos fios dele
        w["rotulo"] = por_trecho.setdefault(g["w", k], w["rotulo"]) if R.random() < .7 else ""
    experimenta(fl, conta, ex)
ok(not conta.get("marca") and not conta.get("estragos") and conta["cortes"] > 300, f"folhas sorteadas: a marca segue a regra do Gecko e nenhum corte estraga nada ({conta})")
mostra(ex)

# 2. os circuitos de exemplo: nenhum marcado à toa; e um resistor posto em cada trecho reto de fio
conta, ex, marcados, n_arq = {}, {}, [], 0
for arq in sorted({*(P.parent / "exemplos").rglob("*.ipes"), *P.rglob("*.ipes")}):
    r = srv.poe_curtos(ipes.monta(arq))
    n_arq += 1
    for fid, fl in r["folhas"].items():
        marcados += [(arq.name, x) for x in fl.get("curtos") or {}]
        if any(terminais(e) and None in ipes.GEOMETRIA.get(e.get("id_gecko"), {}).get("entradas", []) for e in fl["elementos"]):
            continue
        for k, w in enumerate(fl["fios"][:12]):          # (todos os trechos de todos os fios levariam minutos)
            retos = [i for i in range(len(w["pts"]) - 4) if len({x for x, _ in w["pts"][i:i + 5]}) == 1 or len({y for _, y in w["pts"][i:i + 5]}) == 1] if w["dom"] == "LK" else []
            for i in retos[:1]:
                (x, y), deitado = w["pts"][i + 2], w["pts"][i][1] == w["pts"][i + 4][1]
                novo = copy.deepcopy(fl)
                novo["elementos"].append(dict(dom="LK", typ=1, tipo="R", id_gecko="R", nome="R.novo", uid="1", x=x, y=y, dir=502 if deitado else 503, ativo=True, entradas=[""], saidas=[""],
                                              par={}, terminais=[{"rotulo": ""}, {"rotulo": ""}]))
                experimenta(limpa_volta(novo) if k % 2 else novo, conta, ex)
ok(not marcados, f"nos {n_arq} circuitos que acompanham o MaiSim, nenhuma peça marcada em curto {marcados[:3]}")
ok(not conta.get("marca") and not conta.get("estragos") and conta["cortes"] > 100, f"um resistor em cima dos fios deles: {conta}")
mostra(ex)

# 3. os terminais que não são o 1º: o nome repetido sai do certo (antes ia o comando do terminal 0)
for tipo, x, y, i in (("PMSM", 26, 7, 1), ("Trans", 25, 11, 1), ("Lc", 24, 11, 0), ("BJT", 26, 9, 1)):
    peca = el("X.1", tipo, x, y)
    pos = terminais(le([peca]) ["elementos"][0])[i][2]
    nomes = [f"z{k}" for k in range(5)]; nomes[i] = "vin"
    g, r = abre(el("U.1", "U", 4, 11, nomes=("vin", "gnd")), el("X.1", tipo, x, y, nomes=nomes), fio((4, 9), (4, 6), (20, 6), (20, pos[1]), pos, rot="vin"), el("R.2", "R", 14, 6))
    r = cmd("ROTATE", "R.2")
    e = next(q for q in folha(r)["elementos"] if q["nome"] == "X.1")
    v = [t[3] for t in terminais(e)]
    ok([c["nome"] for c in r[1].get("cortados") or []] == ["R.2"] and nos(folha(r))["R.2", 0] != nos(folha(r))["R.2", 1] and v[i] == "" and [q for k, q in enumerate(v) if k != i] == [q for k, q in enumerate(nomes[:len(v)]) if k != i],
       f"{tipo}: o nome sai só do terminal {i} ({v})")

# 4. o acoplamento magnético (K) não tem terminais: o fio que passa por ele fica inteiro
g, r = abre(el("U.1", "U", 10, 2), el("R.1", "R", 10, 22), fio((10, 4), (10, 20)))
r = cmd("CREATE", "K.1", 10, 12, "K"); ok(not r[1].get("cortados") and not curtos(r) and fios(r) == [((10, 4), (10, 20), "")], f"o acoplamento K em cima de um fio: nada ({fios(r)})")

# 5. o nome escrito só no fio que saiu inteiro: continua do lado do começo dele, e quem dependia dele também
g, r = abre(el("U.1", "U", 4, 11), el("R.1", "R", 24, 11), fio((4, 9), (4, 6), (12, 6)), fio((12, 6), (16, 6), rot="vin"), fio((16, 6), (24, 6), (24, 9)),
            fio((34, 6), (34, 9), rot="vin"), el("C.1", "C", 34, 11), el("R.2", "R", 14, 16, 502))
r = cmd("MOVE", "R.2", 14, 6); n = nos(folha(r))
ok(r[1]["cortados"][0]["no"] == "vin" and n["U.1", 0] == n["C.1", 0] == n["R.2", 0] != n["R.2", 1] == n["R.1", 0], f"o nome do fio que saiu fica do lado do começo dele ({fios(r)})")
g, r = abre(el("U.1", "U", 12, 8), el("R.1", "R", 24, 8), fio((12, 6), (24, 6), rot="vin"), fio((34, 6), (34, 9), rot="vin"), el("C.1", "C", 34, 11), el("R.2", "R", 14, 16, 502))
r = cmd("MOVE", "R.2", 14, 6); n = nos(folha(r))
ok(bool(r[1].get("cortados")) and n["U.1", 0] == n["C.1", 0] != n["R.1", 0] == n["R.2", 1], f"e quando o fio começa no terminal da peça também ({fios(r)})")

g, r = abre(el("U.1", "U", 34, 11), el("R.1", "R", 24, 11), fio((12, 6), (24, 6), (24, 9), rot="vin"), fio((34, 6), (34, 9), rot="vin"), el("R.2", "R", 14, 16, 502))
r = cmd("MOVE", "R.2", 14, 6); n = nos(folha(r)); ok(bool(r[1].get("cortados")) and n["U.1", 0] == n["R.1", 0] != n["R.2", 0], f"um fio que começa solto na peça: o nome não fica no lado vazio ({fios(r)})")
g, r = abre(el("R.1", "R", 16, 8, nomes=("a", "")), fio((4, 9), (4, 6), (16, 6), rot="b"), el("U.1", "U", 4, 11), fio((34, 6), (34, 9), rot="a"), el("C.1", "C", 34, 11), el("R.2", "R", 14, 16, 502))
r = cmd("MOVE", "R.2", 14, 6); n = nos(folha(r)); ok(bool(r[1].get("cortados")) and n["R.1", 0] == n["R.2", 1] != n["C.1", 0], f"um nome velho num terminal, que não valia: o corte não o faz ligar a outro nó ({fios(r)})")
D = "7003"
g, r = abre(bloco("S.9", D, 10, 10), el("U.1", "U", 4, 11, folha=D), fio((4, 9), (4, 6), (24, 6), (24, 9), rot="x", folha=D), el("T.a", "TERM", 24, 9, nomes=("x", ""), folha=D), el("R.2", "R", 14, 6, 502, folha=D))
r = separa("R.2", D); ta = next(e for e in folha(r, D)["elementos"] if e["nome"] == "T.a") if r[0] == 200 else {"entradas": None}
ok(r[0] == 200 and ta["entradas"] == ["x"] and ((4, 9), (12, 6), "") in fios(r, D), f"o terminal de um subcircuito guarda o nome dele ({ta['entradas']}, {fios(r, D) if r[0] == 200 else r[1]})")

# 6. o nome fica do lado que tem mais fios com ele: um medidor do nó continua no nó grande
g, r = abre(el("U.1", "U", 4, 11), el("R.1", "R", 24, 11), fio((12, 6), (4, 6), (4, 9), rot="gnd"), fio((12, 6), (24, 6), (24, 9), rot="gnd"), fio((24, 6), (34, 6), rot="gnd"), fio((34, 6), (34, 9), rot="gnd"),
            el("C.1", "C", 34, 11), el("R.2", "R", 14, 6))
r = cmd("ROTATE", "R.2"); ok([w[2] for w in fios(r)].count("gnd") == 3 and ((4, 9), (12, 6), "") in [(b, a, c) if a > b else (a, b, c) for a, b, c in fios(r)], f"o nome fica do lado com mais fios dele ({fios(r)})")

# 7. renomeado um dos fios, a marca de curto pelo nome sai (os terminais ainda têm o nome velho; no Gecko vale o do fio)
g, r = abre(el("U.1", "U", 4, 11, nomes=("a", "g")), el("R.1", "R", 24, 11, nomes=("a", "g")), fio((4, 9), (4, 6), (12, 6), rot="a"), fio((16, 6), (24, 6), (24, 9), rot="a"), el("R.2", "R", 14, 6, 502, ("a", "a")))
ok(curtos(r)["R.2"]["causa"] == "nome", "dois fios de mesmo nome: em curto pelo nome")
r = pede("/editor/fio", acao="rotulo", cantos=[[16, 6], [24, 6], [24, 9]], rotulo="b", folhas=["0"]); ok(not curtos(r), f"renomeado um deles, a marca sai ({curtos(r)})")
g, r = abre(el("U.1", "U", 4, 11), fio((4, 9), (4, 6), (12, 6), rot="a"), fio((16, 6), (24, 6), (24, 9), rot="a"), el("R.2", "R", 14, 6, 502))
r = separa("R.2"); ok(r[0] == 200 and r[1]["cortados"][0]["fio"] is False and r[1]["cortados"][0]["no"] == "a", f"separar pelo nome não diz que cortou um fio ({r[1]['cortados']})")

# 8. um bloco dentro de outro: nenhum comando pelo nome (o Gecko só procura um subcircuito na folha principal)
A, B2 = "7001", "7002"
nomes_x = el("C.1", "C", 24, 11, nomes=("x", "g"), folha=B2) + el("U.5", "U", 4, 11, nomes=("x", "g"), folha=B2)
g, r = abre(el("C.1", "C", 50, 50, nomes=("fora", "g")), bloco("SM.1", A, 10, 10), bloco("HB.1", B2, 20, 10, folha=A), nomes_x, fio(*ALTO, rot="x", folha=B2), el("R.5", "R", 14, 6, 502, ("x", "x"), folha=B2))
r = separa("R.5", B2); de_fora = next(e for e in folha(r)["elementos"] if e["nome"] == "C.1") if r[0] == 200 else {}
ok(r[0] == 200 and not curtos(r, B2) and de_fora["entradas"] == ["fora"] and not {"INNODE", "OUTNODE"} & set(g.pedidos), f"dentro de um bloco que está noutro bloco ({r[1].get('erro')})")
g, r = abre(el("U.1", "U", 4, 11, nomes=("x", "g")), bloco("S.1", A, 25, 8, nomes=["x", "y"], by=5), fio((4, 9), (4, 6), (24, 6), (24, 8), rot="x"), el("R.2", "R", 14, 6),
            re.sub(r"\ntyp 29", "\nterminalLocation 1\ntyp 29", el("T.a", "TERM", 0, 5, nomes=("i", "x"), folha=A)), re.sub(r"\ntyp 29", "\nterminalLocation 2\ntyp 29", el("T.b", "TERM", 60, 5, nomes=("j", "y"), folha=A)))
r = cmd("ROTATE", "R.2"); dentro = {e["nome"]: e["entradas"] + e["saidas"] for e in folha(r, A)["elementos"]}; s1 = next(e for e in folha(r)["elementos"] if e["nome"] == "S.1")
ok(bool(r[1].get("cortados")) and s1["entradas"] == ["", "y"] and dentro == {"T.a": ["i", ""], "T.b": ["j", "y"]}, f"o borne de um bloco: o nome sai do bloco e do terminal de dentro ({s1['entradas']}, {dentro})")

# 9. o fio à vista entre dois bornes do mesmo lado de um bloco não está "debaixo" dele: fica
g, r = abre(bloco("S.1", A, 30, 6, bx=8, by=5), re.sub(r"\ntyp 29", "\nterminalLocation 1\ntyp 29", el("T.a", "TERM", 0, 10, folha=A)), re.sub(r"\ntyp 29", "\nterminalLocation 1\ntyp 29", el("T.b", "TERM", 0, 30, folha=A)))
ts = [(t["x"], t["y"]) for t in next(e for e in folha(r)["elementos"] if e["nome"] == "S.1")["terminais"]]
r = pede("/editor/fio", acao="novo", cantos=[list(q) for q in ts], dom="LK", rotulo="", folhas=["0"])
ok(not r[1].get("cortados") and len(fios(r)) == 1 and curtos(r)["S.1"]["corta"] is False, f"o fio entre dois bornes do mesmo lado de um bloco fica ({fios(r)}, {curtos(r)})")

# 10. a peça desativada no lado que perde o nome: também o perde (ligada de novo, não refaz o curto)
g, r = malha(el("R.2", "R", 14, 6), el("C.9", "C", 20, 8, nomes=("vin", ""), ativo=0), rot="vin", nomes=("vin", "g"))
r = cmd("ROTATE", "R.2"); r2 = cmd("SETP", "C.9", "enabled", 1); ok(bool(r[1].get("cortados")) and not curtos(r2), f"uma peça desativada, ligada depois do corte: o curto não volta ({curtos(r2)})")

# 11. a peça que cortou o fio e sai dali em seguida devolve o fio inteiro
g, r = malha(el("R.2", "R", 14, 6), rot="vin", nomes=("vin", "g")); de_antes = fios(r); els0 = [(e["nome"], e["entradas"], e["saidas"]) for e in folha(r)["elementos"] if e["nome"] != "R.2"]
r1 = cmd("ROTATE", "R.2"); r2 = cmd("ROTATE", "R.2")
ok(bool(r1[1].get("cortados")) and fios(r2) == de_antes and r2[1]["refeitos"] == ["R.2"] and [(e["nome"], e["entradas"], e["saidas"]) for e in folha(r2)["elementos"] if e["nome"] != "R.2"] == els0,
   f"girada duas vezes, o fio volta a ficar inteiro, com os nomes ({fios(r2)})")
r = cmd("ROTATE", "R.2"); r = cmd("MOVE", "R.2", 14, 30); ok(fios(r) == de_antes, "girada em cima do fio e arrastada para longe: também")
r = cmd("MOVE", "R.2", 14, 30); r = cmd("ROTATE", "R.2"); r = cmd("ROTATE", "R.2"); r = cmd("MOVE", "R.2", 14, 6); r = cmd("MOVE", "R.2", 18, 6)
r = r if r[1].get("cortados") else cmd("ROTATE", "R.2")
ok(((4, 9), (16, 6), "vin") in fios(r) and ((20, 6), (24, 9), "") in fios(r) and len(fios(r)) == 3, f"arrastada ao longo do fio: um corte só, no lugar novo ({fios(r)})")
r1 = cmd("CREATE", "C.7", 50, 30, "C"); r = cmd("MOVE", "R.2", 18, 40); ok(((4, 9), (16, 6), "vin") in fios(r) and len(fios(r)) == 3, "depois de outra mudança, tirar a peça deixa o fio aberto, como em série")
g, r = malha(el("R.2", "R", 14, 6, 502), fio((4, 30), (40, 30), rot="b"), rot="vin"); r = cmd("MOVE", "R.2", 20, 30)
ok([c["nome"] for c in r[1].get("cortados") or []] == ["R.2"] and not curtos(r) and ((4, 9), (24, 9), "vin") in fios(r), f"a que já estava em curto, levada para cima de outro fio: ele é cortado ({fios(r)})")

# 12. o que foi colado já vem em pedaços (a página seleciona e arrasta o grupo com eles)
g, r = malha(el("R.3", "R", 14, 26, 502))
certo = pede("/editor/copiar", nomes=["R.3"], fios=[], folha="0"); srv_fio = {"fios_colados": [[list(p) for p in srv.expande([(12, 40), (20, 40)])]]}
f = srv.corta_ao_por(lambda: {**srv.fio_novo([[12, 40], [20, 40]], "LK"), **srv_fio}); g.texto = g.texto.replace("\nx 14\ny 26\n", "\nx 16\ny 40\n"); srv.editor["ultimo"] = None; srv.estado(); srv.editor["ultimo"]["folhas"]["0"].pop("curtos", None)
r = f(); ok([[q[0], q[-1]] for q in r["fios_colados"]] == [[[12, 40], [14, 40]], [[18, 40], [20, 40]]], f"o fio colado e cortado: a seleção fica com os dois pedaços ({[[q[0], q[-1]] for q in r['fios_colados']]})")

# 13. recusas: simulando, sem curto, a volta por fora; e o passo do desfazer não sobra
g, r = malha(el("R.2", "R", 14, 6, 502), rot="vin"); srv.rodada["estado"] = "rodando"; g.pedidos.clear(); r = separa("R.2"); srv.rodada["estado"] = ""
ok(r[0] == 409 and "OPEN" not in g.pedidos, f"com a simulação andando: recusado, sem tocar no Gecko ({r[1].get('erro')})")
r = separa("R.2"); n = len(srv.pilha); r2 = separa("R.2"); r3 = separa("R.1"); ok(r[0] == 200 and r2[0] == r3[0] == 409 and len(srv.pilha) == n == 1, f"clicado duas vezes: o segundo recusa, sem passo vazio no desfazer ({r2[1].get('erro')})")
g, r = malha(el("R.2", "R", 14, 26, 502), fio((12, 26), (12, 30), (16, 30), (16, 26))); r = separa("R.2"); ok(r[0] == 409 and not srv.pilha, f"o fio que dá a volta por fora: recusado ({r[1].get('erro')})")
ok(all(pede("/editor/cmds", cmds=v)[0] == 409 for v in (5, True, "x", None)), "um lote que não é uma lista: recusado, como antes")

# 14. um nome com barra invertida (arquivo de fora) não derruba o pedido
g, r = malha(el("R.2", "R", 14, 6), rot="V\\in"); r = cmd("ROTATE", "R.2"); ok(r and r[0] == 200 and bool(r[1].get("cortados")) and ((4, 9), (12, 6), "V\\in") in fios(r), f"um nome com barra invertida ({fios(r) if r else r})")

# 15. dois pedidos quase juntos: o segundo não some no reabrir do primeiro
perdidos = 0
for k in range(12):
    g, r = malha(el("R.2", "R", 14, 6), el("C.5", "C", 50, 30)); g.atraso.update(SAVEAS=0.004, OPEN=0.02)
    a = threading.Thread(target=cmd, args=("ROTATE", "R.2")); a.start(); time.sleep(0.004 * k)
    b = threading.Thread(target=cmd, args=("MOVE", "C.5", 70, 40)); b.start(); a.join(); b.join()
    g.atraso.clear(); fl = srv.estado()["folhas"]["0"]; c5 = next(e for e in fl["elementos"] if e["nome"] == "C.5"); perdidos += (c5["x"], c5["y"]) != (70, 40)
ok(not perdidos, f"girar uma peça e mover outra logo em seguida: nenhum pedido perdido ({perdidos} de 12)")

# 16. o corte de um circuito não se refaz noutro (o mesmo arquivo salvo com outro nome tem as mesmas peças)
def arquivo(nome, texto):
    (T / "dados" / "circuitos").mkdir(parents=True, exist_ok=True)
    a = T / "dados" / "circuitos" / nome
    a.write_text(texto, encoding="utf-8", newline="\n")
    return a


srv.modelo_em = lambda c: Path(c)
srv.carrega_controle_de = srv.carrega_aparencia_de = srv.salva_controle_junto = srv.salva_aparencia_junto = srv.nuvem_salvou = srv.muda_solver = lambda *a, **k: None
P2 = [el("U.1", "U", 4, 11, uid="501"), el("R.1", "R", 24, 11, uid="502"), fio(*ALTO, rot="vin"), el("C.5", "C", 50, 30, uid="503")]
g, r = abre(*P2, el("R.2", "R", 14, 6, uid="504")); r = cmd("ROTATE", "R.2"); cortado = bool(r[1].get("cortados"))
aberto = re.sub(r"\nx 14\ny 6\n", "\nx 60\ny 50\n", g.texto)
r = pede("/editor/abrir", arq=str(arquivo("outro.ipes", aberto)), modo="descartar"); antes = fios(r); r = cmd("MOVE", "C.5", 52, 30)
ok(cortado and r[0] == 200 and not r[1].get("refeitos") and fios(r) == antes, f"o fio cortado num circuito não volta a ficar inteiro noutro ({r[1].get('refeitos')}, {fios(r)})")

# 17. o fio inteiro de volta no lugar dele no arquivo: num nó com dois nomes, continua a valer o do primeiro fio
g, r = abre(el("U.1", "U", 4, 11), el("R.1", "R", 24, 11), fio((4, 9), (4, 6), (10, 6), rot="a"), fio((10, 6), (24, 6), (24, 9), rot="b"), el("C.1", "C", 40, 11), fio((40, 9), (40, 6), rot="b"),
            el("C.2", "C", 50, 11), fio((50, 9), (50, 6), rot="a"), el("R.2", "R", 15, 6))
n0 = nos(folha(r)); r1 = cmd("ROTATE", "R.2"); r = cmd("ROTATE", "R.2"); n = nos(folha(r))
ok(bool(r1[1].get("cortados")) and n0["U.1", 0] == n0["C.2", 0] == n["U.1", 0] == n["C.2", 0] != n["C.1", 0] and [w["rotulo"] for w in folha(r)["fios"]] == ["a", "b", "b", "a"],
   f"num nó com dois nomes, o fio volta ao lugar dele no arquivo ({[w['rotulo'] for w in folha(r)['fios']]})")
g, r = abre(el("U.1", "U", 4, 11), fio((4, 9), (4, 6), (12, 6), rot="p"), fio((12, 6), (16, 6), rot="q"), fio((16, 6), (24, 6), (24, 9), rot="r"), el("R.1", "R", 24, 11), el("R.2", "R", 14, 6))
r1 = cmd("ROTATE", "R.2"); r = cmd("ROTATE", "R.2"); ok(len(folha(r1)["fios"]) == 2 and [w["rotulo"] for w in folha(r)["fios"]] == ["p", "q", "r"], f"o que saiu inteiro também ({[w['rotulo'] for w in folha(r)['fios']]})")

# 18. separada pelo botão e levada para outro lugar: o nome que a deixava em curto não volta para os dois terminais
g, r = malha(el("R.2", "R", 14, 6, 502, ("vin", "vin")), el("L.1", "R", 40, 30), fio((40, 28), (40, 24)), el("C.8", "C", 44, 30), fio((44, 28), (44, 24)), rot="vin", nomes=("vin", "g"))
r1 = separa("R.2"); r = cmd("MOVE", "R.2", 42, 24); n = nos(folha(r))
ok(r1[0] == 200 and not curtos(r) and n["R.2", 0] != n["R.2", 1] and n["L.1", 0] != n["C.8", 0] and ((4, 9), (24, 9), "vin") in fios(r), f"separada e levada para outro lugar: segue fora do curto, e o fio de antes inteiro ({curtos(r)}, {fios(r)})")

# 18b. o mesmo com um bloco de dois bornes (um filtro, um CI de dois pinos): o nome dele está também nos terminais de dentro, e o Gecko
# refaz o de fora por eles; arrastado ao longo do fio ele segue em série, e tirado dali não volta a ficar em curto pelo nome
lado = lambda n, t: re.sub(r"\ntyp 29", f"\nterminalLocation {n}\ntyp 29", t)
for nome_fio in ("vin", ""):
    for px, py in ((16, 6), (12, 40)):
        g, r = malha(bloco("S.1", A, 12, 6, nomes=["vin", "vin"], by=5), lado(1, el("T.a", "TERM", 0, 5, nomes=("i", "vin"), folha=A)), lado(2, el("T.b", "TERM", 60, 5, nomes=("j", "vin"), folha=A)), rot=nome_fio)
        ts = [(t["x"], t["y"]) for t in next(e for e in folha(r)["elementos"] if e["nome"] == "S.1")["terminais"]]; assert [q[1] for q in ts] == [6, 6], ts
        r1 = separa("S.1"); r = cmd("MOVE", "S.1", px, py); n = nos(folha(r)); no_fio = py == 6
        ok(r1[0] == 200 and r[1].get("refeitos") == ["S.1"] and bool(r[1].get("cortados")) == no_fio and not curtos(r) and n["S.1", 0] != n["S.1", 1] and len(fios(r)) == (3 if no_fio else 2)
           and [(q["entradas"] + q["saidas"])[1] for q in folha(r, A)["elementos"]] == next(q["entradas"] for q in folha(r)["elementos"] if q["nome"] == "S.1"),
           f"um bloco de dois bornes, separado e {'arrastado ao longo do fio' if no_fio else 'tirado dali'} (fio {nome_fio or 'sem nome'}): ({curtos(r)}, {r[1].get('refeitos')}, {fios(r)})")

# 19. uma mudança recusada no meio não gasta a volta do fio
g, r = malha(el("R.2", "R", 14, 6), rot="vin"); de_antes = fios(r); cmd("ROTATE", "R.2"); r0 = cmd("NAO_EXISTE", "R.2"); r = cmd("ROTATE", "R.2")
ok(r0[0] in (400, 409) and fios(r) == de_antes, f"recusado um pedido no meio, girar de novo ainda devolve o fio ({r0[0]}, {fios(r)})")

# 20. duas peças coladas no mesmo fio: tirar qualquer uma devolve o pedaço dela, e a outra continua em série
for sai, fica, px in (("R.2", "R.3", 20), ("R.3", "R.2", 10)):
    g, r = malha(el("R.2", "R", 10, 30, 502), el("R.3", "R", 20, 30, 502), rot="vin")
    r1 = pede("/editor/grupo", acao="mover", nomes=["R.2", "R.3"], fios=[], dx=0, dy=-24, folha="0"); r = cmd("MOVE", sai, 60, 40); n = nos(folha(r))
    ok(len(r1[1].get("cortados") or []) == 2 and r[1].get("refeitos") == [sai] and not r[1].get("cortados") and not curtos(r) and {(4, 9), (px - 2, 6), (px + 2, 6), (24, 9)} == {p for w in fios(r) for p in w[:2]} - {(4, 13), (24, 13)}
       and n[fica, 0] != n[fica, 1], f"duas no mesmo fio, {sai} sai: só o lugar de {fica} fica cortado ({fios(r)}, {r[1].get('refeitos')}, {r[1].get('cortados')})")
    troca = r[1]["fios_trocados"]["0"]; ok(len(troca[0][1]) == 1 and len(troca[-1][1]) == (2 if sai == "R.2" else 1), f"e a resposta diz à página que pedaços viraram o quê ({len(troca)} trocas)")

# 20b. a que já estava em curto naquele fio, solta pelo corte de outra: quando a outra sai, volta a ser como era (marcada, sem corte)
g, r = malha(el("R.2", "R", 14, 6, 502), el("R.3", "R", 40, 30, 502), rot="vin"); de_antes = fios(r); r1 = cmd("MOVE", "R.3", 14, 6); r = cmd("MOVE", "R.3", 40, 30)
ok(bool(r1[1].get("cortados")) and "R.2" not in curtos(r1) and fios(r) == de_antes and "R.2" in curtos(r) and not r[1].get("cortados"), f"a que já estava em curto volta a ser como era ({fios(r)}, {curtos(r)})")

# 20c. idas e voltas sorteadas: um resistor vai para cima de um fio qualquer (o corte) e sai na mudança seguinte: os nós são os de antes
def partes(fl):
    p = {}
    for q, v in nos(fl).items():
        if q[0] != "w":
            p.setdefault(v, set()).add(q)
    return {frozenset(x) for x in p.values()}


conta = collections.Counter(); ex = None
for _ in range(int(os.environ.get("SORTEIOS", "400"))):
    b = [x for x in sorteia() if "<ElementSPECIAL>" not in x]
    if not any("<Verbindung>" in x for x in b):
        continue
    fio_ = R.choice([x for x in b if "<Verbindung>" in x]); xs, ys = (list(map(int, re.search(rf"\n{q}\[\] ([^\n]*)", fio_).group(1).split())) for q in ("x", "y")); m_ = R.randrange(len(xs))
    deitada = len(xs) > 1 and ys[m_] == ys[m_ - 1 if m_ else 1]
    g, r0 = abre(*b, el("X.9", "R", 40, 40, 502 if deitada else 503, [R.choice(["", "a", "c"]), R.choice(["", "b", "d"])])); r1 = cmd("MOVE", "X.9", xs[m_], ys[m_])
    if r1[1].get("cortados"):
        r2 = cmd("MOVE", "X.9", 44, 40); conta["idas"] += 1
        if partes(folha(r2)) != partes(folha(r0)) or [w["rotulo"] for w in folha(r2)["fios"]] != [w["rotulo"] for w in folha(r0)["fios"]]:
            conta["diferentes"] += 1; ex = ex or (fios(r0), fios(r2))
ok(not conta["diferentes"] and conta["idas"], f"idas e voltas sorteadas: os nós e os nomes são os de antes ({dict(conta)}) {ex or ''}")

# 21. o separar que o Gecko não aceitou: o circuito volta e não sobra passo no desfazer
g, r = malha(el("R.2", "R", 14, 6, 502), rot="vin"); certo, vez = srv.reabre, []
srv.reabre = lambda t, gz: (vez.append(1), certo(t, gz))[1] if vez else (vez.append(1), (_ for _ in ()).throw(srv.ErroMotor("não abriu")))[1]
de_antes = fios(r); r0 = separa("R.2"); srv.reabre = certo; r = pede("/editor/separar", nome="R.2")
ok(r0[0] == 409 and len(vez) == 2 and r[0] == 200 and len(srv.pilha) == 1, f"o separar que falha volta o circuito e não deixa passo no desfazer ({len(srv.pilha)} depois do que deu certo)")

# 22. args que não é lista: recusado, com resposta
ok(all((pede("/editor/cmd", op="MOVE", args=v) or (0,))[0] in (400, 409) for v in (5, {"a": 1}, None)), "um pedido com os argumentos malfeitos: recusado, com resposta")

# 23. salvar e abrir com uma edição no meio; e a edição que esperava quando a simulação começou
def junto(primeiro, segundo, espera=0.012):
    a = threading.Thread(target=primeiro); a.start(); time.sleep(espera); s_ = []; b = threading.Thread(target=lambda: s_.append(segundo())); b.start(); a.join(); b.join(); return s_[0]


ruins = 0
for k in range(6):
    g, r = malha(el("R.2", "R", 14, 6), rot="vin"); g.atraso.update(SAVEAS=0.005, OPEN=0.015)
    r = junto(lambda: cmd("ROTATE", "R.2"), lambda: pede("/editor/salvar", nome="gravado", sobrescrever=True), 0.004 + 0.006 * k); g.atraso.clear()
    ruins += r[0] != 200 or bool(srv.poe_curtos(ipes.monta(T / "dados" / "circuitos" / "gravado.ipes"))["folhas"]["0"].get("curtos"))
ok(not ruins, f"salvar logo depois de girar a peça em cima do fio: o arquivo já vem com o corte ({ruins} de 6 sem ele)")
ruins, B = 0, arquivo("b.ipes", "".join([el("C.77", "C", 9, 9)]) + FIM)
for k in range(6):
    g, r = malha(el("R.2", "R", 14, 6), rot="vin"); g.atraso.update(SAVEAS=0.005, OPEN=0.015)
    junto(lambda: cmd("ROTATE", "R.2"), lambda: pede("/editor/abrir", arq=str(B), modo="descartar"), 0.004 + 0.006 * k); g.atraso.clear(); ruins += "C.77" not in g.texto
ok(not ruins, f"abrir outro circuito logo depois: o que fica no Gecko é o aberto ({ruins} de 6 errados)")
rodou = srv._rodar; srv._rodar = lambda c, x=None: (srv.rodada.update(estado="rodando"), g.pedidos.clear(), {})[2]
g, r = malha(el("R.2", "R", 14, 6), rot="vin"); g.atraso.update(SAVEAS=0.005, OPEN=0.03); r = []
ts = [threading.Thread(target=f) for f in (lambda: r.append(cmd("ROTATE", "R.2")), lambda: srv.rodar({}), lambda: r.append(cmd("MOVE", "R.2", 40, 40)))]
for x in ts:
    x.start(); time.sleep(0.008)
for x in ts:
    x.join()
mexeu = [c for c in g.pedidos if c in ("OPEN", "MOVE", "ROTATE", "CREATE")] if srv.rodada["estado"] == "rodando" else ["não rodou"]; srv._rodar = rodou; srv.rodada["estado"] = ""; g.atraso.clear()
ok(not mexeu, f"o ▶ com uma edição no meio e outra na fila: nada mexe no circuito depois que a simulação começa ({mexeu})")

# 24. nós com dois nomes: vale o que o Gecko escolhe, que nem sempre é o do primeiro fio do arquivo (conferido com as classes dele)
g, r = abre(fio((8, 2), (20, 2), rot="out"), fio((4, 6), (24, 6), rot="vcc"), fio((8, 2), (8, 10), rot="out"), el("U.1", "U", 24, 8), el("C.1", "C", 20, 4), el("R.1", "R", 8, 12), el("R.2", "R", 40, 20, 502))
r = cmd("MOVE", "R.2", 10, 6); n = nos(folha(r))
ok((n["R.2", 0] == n["R.2", 1]) == ("R.2" in curtos(r)), f"nó com dois nomes: a peça que segue em curto pelo nome não fica sem a marca ({r[1].get('cortados')}, {curtos(r)})")
g, r = abre(fio((4, 6), (4, 2), (10, 2), rot="vdc"), fio((14, 6), (14, 4), rot="vin"), fio((4, 6), (14, 6)), fio((14, 6), (24, 6)), fio((34, 6), (34, 9), rot="vin"), el("U.1", "U", 4, 8), el("R.1", "R", 24, 8),
            el("C.1", "C", 34, 11), el("R.2", "R", 9, 16, 502))
r = cmd("MOVE", "R.2", 9, 6); n = nos(folha(r))
ok(bool(r[1].get("cortados")) and n["R.2", 0] != n["R.2", 1] and n["C.1", 0] in (n["R.2", 0], n["R.2", 1]), f"e o corte não solta quem estava ligado pelo nome que valia ({r[1].get('cortados')})")

# 25. um fio desenhado por cima de outro: ao refazer, o de quem desenhou fica
g, r = abre(fio((4, 6), (12, 6), rot="vin"), fio((4, 6), (24, 6)), fio((34, 6), (34, 9), rot="vin"), el("U.1", "U", 4, 8), el("R.1", "R", 24, 8), el("C.1", "C", 34, 11), el("R.2", "R", 14, 6))
de_antes = fios(r); r1 = cmd("ROTATE", "R.2"); r = cmd("ROTATE", "R.2")
ok(bool(r1[1].get("cortados")) and sorted(fios(r)) == sorted(de_antes), f"um fio por cima do outro: girar duas vezes devolve os dois ({fios(r)})")
g, r = abre(fio((8, 6), (16, 6)), fio((8, 6), (16, 6)), fio((12, 6), (16, 6), rot="vin"), fio((16, 6), (24, 6)), fio((34, 6), (34, 9), rot="vin"), el("U.1", "U", 8, 8), el("R.1", "R", 24, 8), el("C.1", "C", 34, 11),
            el("R.2", "R", 14, 20, 502))
r = cmd("MOVE", "R.2", 14, 6); n = nos(folha(r))
ok(n["C.1", 0] in (n["R.2", 0], n["R.2", 1]) and (n["R.2", 0] != n["R.2", 1] or "R.2" in curtos(r)), f"o mesmo fio desenhado duas vezes: o nome não se perde ({fios(r)})")

for rot in ("", "vin"):                                  # os dois inteiros debaixo da peça: os dois são cortados, e os dois voltam
    g, r = abre(fio((8, 6), (24, 6), rot=rot), fio((8, 6), (24, 6), rot=rot), el("U.1", "U", 8, 8), el("R.1", "R", 24, 8), el("R.2", "R", 14, 20, 502))
    de_antes = fios(r); r1 = cmd("MOVE", "R.2", 14, 6); n = nos(folha(r1)); r = cmd("MOVE", "R.2", 14, 20)
    ok(bool(r1[1].get("cortados")) and n["R.2", 0] != n["R.2", 1] and not curtos(r1) and len(fios(r1)) == 4 and sorted(fios(r)) == sorted(de_antes),
       f"o mesmo fio desenhado duas vezes debaixo da peça{', com nome' if rot else ''}: os dois cortados, e os dois de volta ({fios(r1)})")
# a última conferência do corte (_estraga): nenhum sorteio precisou dela até hoje, e por isso ela é conferida aqui, com folhas "depois" erradas de propósito
g, r = abre(fio((4, 6), (24, 6)), fio((34, 6), (40, 6)), el("U.1", "U", 4, 8), el("R.1", "R", 24, 8), el("C.1", "C", 34, 8), el("C.2", "C", 40, 8), el("R.2", "R", 14, 6, 502))
antes = srv._folha_lk(folha(r)); par = lambda *q: dict(tipo="fio", dom="LK", pts=[list(x) for x in q], rotulo="")
corte = [par((4, 6), (12, 6)), par((16, 6), (24, 6))]; outro = par((34, 6), (40, 6))
estraga = lambda *fs: srv._estraga(antes, srv._nomeia(list(fs), antes["els"], antes["cegas"]), "R.2")
ok([estraga(*corte, outro), estraga(*corte, outro, par((24, 6), (34, 6))), estraga(*corte), estraga(corte[0], outro)] == [False, True, True, True],
   "a última conferência deixa o corte certo e recusa o que liga outro nó, solta outro nó ou solta quem estava no nó da peça")

# 26. o circuito magnético não se liga no elétrico: um resistor em cima de um fio de relutância não o corta
mag = fio((4, 6), (24, 6)).replace("connectorType 0", "connectorType 2")
g, r = abre(el("Rel.1", "Rel", 4, 8, typ=24), el("Rel.2", "Rel", 24, 8, typ=24), mag, el("R.2", "R", 14, 20, 502)); r = cmd("MOVE", "R.2", 14, 6)
ok(not r[1].get("cortados") and not curtos(r) and len(fios(r)) == 1, f"um resistor em cima de um fio magnético: nada a cortar ({r[1].get('cortados')}, {curtos(r)})")

# 27. duas peças no mesmo lugar, postas juntas em cima do fio: um corte serve às duas
g, r = malha(el("R.2", "R", 14, 30, 502), el("C.2", "C", 14, 30, 502), rot="vin"); r = pede("/editor/grupo", acao="mover", nomes=["R.2", "C.2"], fios=[], dx=0, dy=-24, folha="0")
ok(len(r[1].get("cortados") or []) == 1 and not curtos(r), f"duas peças no mesmo lugar: um corte só, e nenhuma em curto ({r[1].get('cortados')}, {curtos(r)})")

# 28. um fio de um ponto só no cruzamento (sobra do Gecko): liga os dois fios ali, e cortar soltaria o outro
um = re.sub(r"\nx\[\] [^\n]*\ny\[\] [^\n]*", "\nx[] 14 \ny[] 6 ", fio((14, 6), (15, 6)))
g, r = malha(fio((14, 2), (14, 10)), um, el("C.1", "C", 14, 12), el("R.2", "R", 14, 30, 502)); r = cmd("MOVE", "R.2", 14, 6)
ok(not r[1].get("cortados") and curtos(r).get("R.2", {}).get("corta") is False, f"um fio de um ponto só no meio: marca, e não corta ({r[1].get('cortados')}, {curtos(r)})")

# 29. desativados: o fio que o Gecko deixa de fora não põe ninguém em curto; a peça que ele troca por um fio põe
morto = fio((4, 9), (4, 6), (24, 6), (24, 9)).replace("enabledShorted 1", "enabledShorted 0")
g, r = abre(el("U.1", "U", 4, 11), el("R.1", "R", 24, 11), el("R.2", "R", 14, 6, 502), morto, fio((4, 13), (24, 13))); ok(not curtos(r), f"um fio desativado debaixo da peça: não está em curto ({curtos(r)})")
g, r = abre(el("U.1", "U", 4, 11), el("R.1", "R", 24, 11), fio((4, 9), (4, 6), (12, 6)), fio((16, 6), (24, 6), (24, 9)), fio((4, 13), (24, 13)), el("R.2", "R", 14, 6, 502), el("C.2", "C", 14, 6, 502, ativo=2))
ok(curtos(r).get("R.2", {}).get("causa") == "fio" and not curtos(r)["R.2"]["corta"], f"em paralelo com uma peça posta em curto no Gecko: em curto também, sem fio para cortar ({curtos(r)})")

# 30. o botão também vale para os nomes que o Gecko aceita e o editor não
for nome in ("Lo/2", "R carga"):
    g, r = malha(el(nome, "R", 14, 6, 502)); r = separa(nome); ok(r[0] == 200 and not curtos(r), f"o botão numa peça de nome {nome!r} ({r[0]}, {r[1].get('erro')})")

# 31. a mesma peça em curto em muitos subcircuitos iguais: um passe só pelo arquivo (e não um por folha)
vezes, certo = [], srv._escreve_rotulos
srv._escreve_rotulos = lambda t, q: (vezes.append(1), certo(t, q))[1]
muitos = [x for k in range(12) for x in (bloco(f"S.{k}", str(9000 + k), 10 + 10 * k, 30), el("U.1", "U", 4, 11, folha=str(9000 + k)), el("R.1", "R", 24, 11, folha=str(9000 + k)), el("R.2", "R", 14, 6, 502, folha=str(9000 + k)),
                                         fio(*ALTO, folha=str(9000 + k)), fio(*BAIXO, folha=str(9000 + k)))]
g, r = abre(*muitos); r = pede("/editor/separar", nome="R.2", folhas=[str(9000 + k) for k in range(12)]); srv._escreve_rotulos = certo
ok(r[0] == 200 and len(r[1]["cortados"]) == 12 and not any(fl.get("curtos") for fl in r[1]["folhas"].values()) and len(vezes) == 1, f"em 12 subcircuitos de uma vez ({r[0]}, {len(r[1].get('cortados') or [])}, {len(vezes)} passe)")

shutil.rmtree(T, ignore_errors=True)
print("todos OK" if not falhas else f"{falhas} falha(s)")
sys.exit(1 if falhas else 0)
