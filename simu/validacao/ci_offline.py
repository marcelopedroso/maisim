"""Os CIs do MaiSim (ci/), sem servidor: cada CI de ci/ci.json tem o seu ci/<id>.ipes, com a marca "MaiSim CI: <id>"
(o que o reconhece), os terminais iguais aos pinos do catálogo (os números de 1 a N, sem repetir), nenhum CONST dentro
(só o CMD da chave e do botão), nenhum caminho da máquina de quem o montou; o exemplo do catálogo existe e usa o
CI; e os textos da folha de dados existem nos dois idiomas (simu.ci.<id>.descr, .resumo e um por pino)."""
import gzip
import json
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


cat = json.loads((RAIZ / "ci" / "ci.json").read_text())
textos = (RAIZ / "simu" / "static" / "textos_simu.js").read_text()


def tem_texto(chave):
    """A chave no dicionário da página com os dois idiomas (pt e en) na mesma entrada."""
    m = re.search(r'"' + re.escape(chave) + r'":\s*\{\s*pt:\s*"(?:[^"\\]|\\.)+",\s*en:\s*"(?:[^"\\]|\\.)+"', textos)
    return bool(m)


ok(bool(cat), f"ci/ci.json com {len(cat)} CI(s): {sorted(cat)}")
soltos = sorted(p.stem for p in (RAIZ / "ci").glob("*.ipes") if p.stem not in cat)
ok(not soltos, f"nenhum ci/*.ipes fora do catálogo ({soltos or 'nenhum'})")
for ident, info in sorted(cat.items()):
    arq = RAIZ / "ci" / f"{ident}.ipes"
    if not arq.is_file():
        ok(False, f"{ident}: falta o ci/{ident}.ipes")
        continue
    txt = gzip.decompress(arq.read_bytes()).decode("latin-1")
    j = ipes.monta(str(arq))
    sub = [(fid, f) for fid, f in j["folhas"].items() if fid != "0"]
    raiz = j["folhas"]["0"]["elementos"]
    blocos = [e for e in raiz if e["tipo"] == "SUBCIRCUIT"]
    ok(len(blocos) == 1 and len(sub) == 1 and sub[0][1].get("ci") == ident and blocos[0].get("ci") == ident,
       f"{ident}: um subcircuito só, reconhecido pela marca \"MaiSim CI: {ident}\" ({[b.get('ci') for b in blocos]})")
    pinos = info.get("pinos") or {}
    terms = [t.get("interno") for t in blocos[0].get("terminais", [])] if blocos else []
    # "nc": os pinos sem ligação no chip (o IR2110: 4, 8 e 14); com eles, os números vão de 1 a N sem buraco nem repetição
    nc = info.get("nc") or []
    ok(sorted(terms) == sorted(pinos) and sorted(list(pinos.values()) + nc) == list(range(1, len(pinos) + len(nc) + 1)),
       f"{ident}: os terminais {terms} são os pinos do catálogo, numerados de 1 a {len(pinos) + len(nc)} sem repetir ({pinos}; sem ligação {nc})")
    dentro = sub[0][1]["elementos"] if sub else []
    esperado = ["CMD"] if ident in ("CHAVE", "BOTAO") else []   # o contato, que os controles ao vivo escrevem
    ok([e["nome"] for e in dentro if e["tipo"] == "CONST"] == esperado, f"{ident}: nenhum CONST dentro{' além do CMD' if esperado else ''} (as referências são SIGNAL com amplitude 0)")
    caminhos = [l for l in txt.splitlines() if l.startswith("path ")]
    ok(caminhos == [f"path {ident}.ipes"] and "/home/" not in txt and "C:\\" not in txt,
       f"{ident}: sem caminho da máquina de quem montou ({caminhos})")
    ex = info.get("exemplo")
    if ex:
        exj = ipes.monta(str(RAIZ / ex)) if (RAIZ / ex).is_file() else None
        usa = exj and any(e.get("ci") == ident for e in exj["folhas"]["0"]["elementos"])
        ok(bool(usa), f"{ident}: o exemplo {ex} existe e usa o CI")
    chaves = [f"simu.ci.{ident}.descr", f"simu.ci.{ident}.resumo"] + [f"simu.ci.{ident}.pino.{p}" for p in pinos]
    faltam = [k for k in chaves if not tem_texto(k)]
    ok(not faltam, f"{ident}: o nome, o resumo e cada pino na folha de dados, em pt e en ({faltam or 'todos'})")

print("\nOK" if not falhas else f"\n{falhas} falha(s)")
raise SystemExit(1 if falhas else 0)
