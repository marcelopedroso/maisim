"""Os exemplos montados por exemplos_monta.py desenhados com fios, como numa placa (18/12), sem servidor: em cada
exemplos/exemplo_<nome>.ipes, um rótulo de fio não junta pedaços que só o nome liga (o terra, a alimentação e os poucos nós
que atravessam um CI de um lado ao outro são a exceção, listados aqui), e toda entrada de bloco de controle chega por um fio.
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
    els, fios, _ = ipes.le(arq)
    fios = [f for f in fios if f["folha"] == "0"]
    r = pedacos(fios)
    grupos = collections.defaultdict(set)
    for k, f in enumerate(fios):
        if f["rotulo"]:
            grupos[(f["dom"], f["rotulo"])].add(r(k))
    livres = SIMBOLOS | ATRAVESSA.get(nome, set())
    so_nome = sorted(f"{d}:{rot}" for (d, rot), g in grupos.items() if len(g) > 1 and rot not in livres)
    no_fio = {f["rotulo"] for f in fios if f["dom"] == "CONTROL"}
    sem_fio = sorted({rot for e in els if e["dom"] == "CONTROL" and e["folha"] == "0" for rot in e["entradas"]
                      if rot and rot not in no_fio})
    ok(not so_nome and not sem_fio, f"{nome}: ligado por fios" + (f" — só pelo nome: {so_nome}" if so_nome else "")
       + (f" — entradas de controle sem fio: {sem_fio}" if sem_fio else ""))

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHA(S)'}")
sys.exit(1 if falhas else 0)
