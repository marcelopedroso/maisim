"""Os contextos salvos lidos enquanto outra thread grava o meta.json (simu/contextos.py), sem servidor: o resumo pela IA e o
renomear gravam por um temporário ao lado, e a lista, a leitura e o .maisimctx somavam ou guardavam esse temporário. Se ele
sumia entre a lista e a leitura, o pedido caía com FileNotFoundError; se ficava, ia junto no .maisimctx."""
import io
import shutil
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "simu"))
import contextos  # noqa: E402

T = Path(tempfile.mkdtemp(prefix="contextos_corrida_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def tenta(f):
    try:
        return f(), None
    except Exception as e:  # noqa: BLE001
        return None, repr(e)[:160]


try:
    ID, META = "2026-01-01_000000_teste", {"titulo": "teste", "quando": "2026-01-01T00:00:00"}
    d = T / ID
    (d / "anexos").mkdir(parents=True)
    for nome, txt in (("contexto.md", "# teste\n"), ("conversa.md", "oi\n"), ("resumo.md", "r\n"), ("anexos/a.txt", "abc")):
        (d / nome).write_text(txt)
    contextos._grava_meta(d, META)
    CERTOS = ["anexos/a.txt", "contexto.md", "conversa.md", "meta.json", "resumo.md"]
    soma = sum((d / n).stat().st_size for n in CERTOS)

    # 1. parado: a lista, a leitura e o .maisimctx dizem os mesmos arquivos de sempre
    nomes = [a["nome"].replace("\\", "/") for a in contextos.le(T, ID)["arquivos"]]
    ok(nomes == CERTOS and contextos.lista(T)[0]["tamanho"] == soma, f"parado: os {len(CERTOS)} arquivos, em ordem, e o tamanho certo ({soma})")
    z = zipfile.ZipFile(io.BytesIO(contextos.exporta(T, ID))).namelist()
    sem = zipfile.ZipFile(io.BytesIO(contextos.exporta(T, ID, anexos=False))).namelist()
    ok(z == [f"{ID}/{n}" for n in CERTOS] and sem == [f"{ID}/{n}" for n in CERTOS[1:]], f"o .maisimctx com e sem os anexos ({len(z)} e {len(sem)} arquivos)")

    # 2. um temporário no lugar (a gravação pela metade): fora da soma, da leitura e do .maisimctx
    tmp = d / ".meta_0123.tmp"
    tmp.write_text("{" * 500)
    z = zipfile.ZipFile(io.BytesIO(contextos.exporta(T, ID))).namelist()
    ok(contextos.lista(T)[0]["tamanho"] == soma and len(contextos.le(T, ID)["arquivos"]) == len(CERTOS) and len(z) == len(CERTOS),
       "o temporário do meta.json não entra na soma, na leitura nem no .maisimctx")
    tmp.unlink()

    # 3. a corrida de verdade: uma thread grava o meta sem parar, e os três pedidos seguem respondendo
    fim, gravou = threading.Event(), [0]

    def grava():
        while not fim.is_set():
            contextos._grava_meta(d, META)
            gravou[0] += 1

    th = threading.Thread(target=grava, daemon=True)
    th.start()
    n, erros, ate = 0, [], time.monotonic() + 3
    while time.monotonic() < ate:
        for f in (lambda: contextos.lista(T)[0]["tamanho"] == soma, lambda: len(contextos.le(T, ID)["arquivos"]) == len(CERTOS),
                  lambda: len(zipfile.ZipFile(io.BytesIO(contextos.exporta(T, ID))).namelist()) == len(CERTOS)):
            certo, e = tenta(f)
            n += 1
            if e or not certo:
                erros.append(e or "arquivo a mais ou a menos")
    fim.set()
    th.join(5)
    ok(n > 50 and gravou[0] > 50 and not erros, f"com o meta.json gravado {gravou[0]} vezes no meio: {n} pedidos, {len(erros)} com erro {sorted(set(erros))[:2]}")
finally:
    shutil.rmtree(T, ignore_errors=True)

print("\n" + ("TUDO OK" if not falhas else f"{falhas} FALHA(S)"))
raise SystemExit(1 if falhas else 0)
