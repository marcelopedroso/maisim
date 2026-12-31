"""A frequência dos fasores no resumo da rodada (o ULTIMA_RODADA.md que a IA lê). Marcelo, 06/12: num retificador
trifásico só de fontes e diodos, a 60 Hz, o resumo calculava os fasores em 50 Hz (o padrão sem o f_nom do controle), e a
IA explicou na tela que a coluna não valia. simu/resumo_rodada.py, numa pasta temporária:
- o f_nom do controle manda;
- sem ele, a frequência das fontes senoidais do circuito (meta["f_fontes"], gravado pela rodada);
- sem elas, a do SIGNAL senoidal (meta["f_seno"]: a referência de um inversor; os exemplos de 60 Hz saíam em 50 Hz);
- sem nenhum dos três, 50 Hz, e o resumo diz que é o padrão;
- um f_nom ilegível ou zero não vale: passa para o seguinte."""
import json, math, sys, tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import resumo_rodada  # noqa: E402

falhas = 0
def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


f = resumo_rodada.frequencia_fasores
ok(f({}) == (50.0, "padrao"), "sem f_nom e sem fontes: 50 Hz, o padrão")
ok(f({"f_fontes": 60.0}) == (60.0, "fontes"), "sem f_nom: a frequência das fontes (60 Hz)")
ok(f({"f_seno": 60.0}) == (60.0, "sinais"), "sem f_nom e sem fontes: a do SIGNAL senoidal (60 Hz)")
ok(f({"f_fontes": 50.0, "f_seno": 60.0}) == (50.0, "fontes"), "uma fonte senoidal vale antes do SIGNAL")
ok(f({"f_seno": 60.0, "controle": {"parametros": {"f_nom": 50}}}) == (50.0, "f_nom"), "o f_nom vale antes do SIGNAL")
ok(f({"f_fontes": 60.0, "controle": {"parametros": {"f_nom": 50}}}) == (50.0, "f_nom"), "com f_nom: o f_nom manda")
ok(f({"f_fontes": 60.0, "controle": {"parametros": {"f_nom": "x"}}}) == (60.0, "fontes"), "f_nom ilegível: passa para as fontes")
ok(f({"controle": {"parametros": {"f_nom": 0}}}) == (50.0, "padrao"), "f_nom zero e sem fontes: o padrão")

# o resumo de verdade: 250 ms de uma fase de 60 Hz (100 sen ωt = 100 cos(ωt − 90°))
t = np.arange(0, 0.25 + 5e-6, 1e-5)
v = 100 * np.sin(2 * math.pi * 60 * t)
with tempfile.TemporaryDirectory() as base:
    for caso, meta in (("fontes", {"rotulo": "r", "f_fontes": 60.0}), ("sinais", {"rotulo": "r", "f_seno": 60.0}), ("padrao", {"rotulo": "r"})):
        d = Path(base) / caso; d.mkdir()
        np.savez(d / "scope_r.npz", t=t, v_an=v, meta=np.array(json.dumps(meta)))
        md = resumo_rodada.escreve(d / "scope_r.npz", d).read_text()
        linha = next((l for l in md.split("\n") if l.startswith("| v_an")), "")
        if caso != "padrao":
            fas = linha.split("|")[-2].strip()                         # "99.98 ∠ -90.0°"
            try:
                mag, fase = float(fas.split("∠")[0]), float(fas.split("∠")[1].strip(" °"))
            except (IndexError, ValueError):
                mag, fase = 0.0, 0.0
            ok("60 Hz" in md and abs(mag - 100) < 0.5 and abs(fase + 90) < 0.5, f"{caso} a 60 Hz: o fasor de v_an é 100 ∠ -90° ({fas})")
        else:
            ok("50 Hz" in md and linha.count("|") == 8, "sem nada: 50 Hz, e o resumo sai mesmo assim")

print(f"\nresumo_fasores_offline: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
