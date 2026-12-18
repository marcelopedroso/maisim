"""Os exemplos montados por exemplos_monta.py desenhados com fios, como numa placa (18/12), sem servidor: em cada
exemplos/exemplo_<nome>.ipes, um rótulo de fio não junta pedaços que só o nome liga (o terra, a alimentação e os poucos nós
que atravessam um CI de um lado ao outro são a exceção, listados aqui), e toda entrada de bloco de controle tem a ponta de um fio
no seu terminal (não basta o mesmo nome noutro fio).
Antes, o controle e boa parte da potência se ligavam por rótulos espalhados pela folha."""
import collections
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "simu"))
import ipes  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c)


SIMBOLOS = {"gnd", "gnd2", "vcc", "vin", "ref", "Tamb"}           # o terra, a alimentação e o ambiente térmico: símbolos
ATRAVESSA = {"irs2153_meia_ponte": {"sw"}, "lm324_lm339_pwm": {"media", "pwm", "sq"}, "mc34063_buck": {"ipk"},
             "tl072_filtro": {"o"}}                                # nós de um lado do CI ao outro


def pedacos(fios):
    """Os fios ligados entre si: a ponta de um em qualquer ponto de outro (o Gecko grava todos os pontos do fio)."""
    pai = list(range(len(fios)))

    def r(a):
        while pai[a] != a:
            pai[a] = pai[pai[a]]
            a = pai[a]
        return a
    pontos = [set(f["pts"]) for f in fios]
    for i, f in enumerate(fios):
        for p in (f["pts"][0], f["pts"][-1]):
            for j, pts in enumerate(pontos):
                if j != i and fios[j]["dom"] == f["dom"] and p in pts:
                    pai[r(i)] = r(j)
    return r


fonte = (RAIZ / "simu" / "validacao" / "exemplos_monta.py").read_text()
i = fonte.index("\nMONTA = {")
nomes = re.findall(r'"(\w+)": ', fonte[i:fonte.index("}", i)])
ok(len(nomes) >= 40, f"os exemplos montados pelo script: {len(nomes)}")
for nome in nomes:
    arq = RAIZ / "exemplos" / f"exemplo_{nome}.ipes"
    if not arq.exists():
        ok(False, f"{nome}: falta {arq.name}")
        continue
    _, fios, _ = ipes.le(arq)
    desenho = ipes.monta(arq)                                     # os terminais na folha (o ponto de cada entrada)
    fios = [f for f in fios if f["folha"] == "0"]
    r = pedacos(fios)
    grupos = collections.defaultdict(set)
    for k, f in enumerate(fios):
        if f["rotulo"]:
            grupos[(f["dom"], f["rotulo"])].add(r(k))
    livres = SIMBOLOS | ATRAVESSA.get(nome, set())
    so_nome = sorted(f"{d}:{rot}" for (d, rot), g in grupos.items() if len(g) > 1 and rot not in livres)
    # cada entrada ligada de bloco de controle: um fio de controle chega no ponto dela (o mesmo nome noutro fio não basta)
    pontas = {p for f in fios if f["dom"] == "CONTROL" for p in (tuple(f["pts"][0]), tuple(f["pts"][-1]))}
    sem_fio = sorted(f'{e["nome"]}:{t["rotulo"]}' for e in desenho["folhas"]["0"]["elementos"] if e["dom"] == "CONTROL"
                     for t in e.get("terminais", []) if t.get("lado") == "e" and t.get("rotulo") and (t["x"], t["y"]) not in pontas)
    ok(not so_nome and not sem_fio, f"{nome}: ligado por fios" + (f" — só pelo nome: {so_nome}" if so_nome else "")
       + (f" — entradas de controle sem fio: {sem_fio}" if sem_fio else ""))

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHA(S)'}")
sys.exit(1 if falhas else 0)
