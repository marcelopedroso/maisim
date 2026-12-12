"""Trocar e apagar um arquivo que alguém está lendo, como no Windows (sem instância de teste). Lá, um arquivo aberto por um
instante por outro faz os.replace e unlink falharem com PermissionError ("Access is denied"): na suíte do Windows, o
resumo pela IA de um contexto ficou "gerando" para sempre (contextos._grava_meta) e abrir um circuito quebrou ao apagar o
conferencia.ipes. Aqui o Windows é simulado (arquivos.WIN e um os.replace / unlink que recusa as primeiras vezes).
Confere:
- arquivos.troca e arquivos.apaga: tentam de novo e conseguem; o arquivo fica inteiro;
- com recusas demais, o erro sobe (não fica preso para sempre); fora do Windows, o primeiro erro sobe como antes;
- contextos.poe_resumo_ia (o meta.json que a página lê a cada segundo) grava mesmo com as primeiras trocas recusadas."""
import json, os, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI.parents[1] / "config")]
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c)


import arquivos  # noqa: E402
import contextos  # noqa: E402

arquivos.ESPERA = 0.001                                  # o teste não precisa esperar de verdade
original_replace, original_unlink = os.replace, Path.unlink


def recusa(n, f):
    """f, mas as primeiras n chamadas falham como no Windows com o arquivo aberto."""
    conta = {"n": 0}

    def g(*a, **k):
        conta["n"] += 1
        if conta["n"] <= n:
            raise PermissionError(13, "Access is denied")
        return f(*a, **k)
    return g, conta


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    try:
        arquivos.WIN = True
        # troca: 5 recusas, depois consegue
        (d / "a.json").write_text("velho")
        (d / "a.tmp").write_text("novo")
        os.replace, c = recusa(5, original_replace)
        arquivos.troca(d / "a.tmp", d / "a.json")
        ok((d / "a.json").read_text() == "novo" and not (d / "a.tmp").exists() and c["n"] == 6,
           f"troca: recusada 5 vezes (alguém lendo), conseguiu na {c['n']}ª; o arquivo novo inteiro")
        # apaga: 3 recusas, depois consegue; e um que não existe não é erro
        (d / "b.ipes").write_text("x")
        Path.unlink, c = recusa(3, original_unlink)
        arquivos.apaga(d / "b.ipes"); arquivos.apaga(d / "nao_existe.ipes")
        Path.unlink = original_unlink
        ok(not (d / "b.ipes").exists() and c["n"] == 5, f"apaga: recusado 3 vezes, conseguiu; um que não existe não é erro ({c['n']} chamadas)")
        # recusas demais: o erro sobe (não fica tentando para sempre)
        (d / "c.tmp").write_text("x")
        os.replace, c = recusa(10 ** 6, original_replace)
        try:
            arquivos.troca(d / "c.tmp", d / "c.json"); subiu = False
        except PermissionError:
            subiu = True
        ok(subiu and c["n"] == arquivos.VEZES, f"recusado sempre: o erro sobe depois de {c['n']} tentativas")
        # fora do Windows: o primeiro erro sobe, como antes
        arquivos.WIN = False
        os.replace, c = recusa(1, original_replace)
        try:
            arquivos.troca(d / "c.tmp", d / "c.json"); subiu = False
        except PermissionError:
            subiu = True
        ok(subiu and c["n"] == 1, "fora do Windows: o primeiro erro sobe (nada muda no Linux e no macOS)")
        # o meta.json de um contexto: o "gerando" do resumo pela IA grava mesmo com a página lendo
        arquivos.WIN = True
        os.replace = original_replace
        base = d / "contextos"
        cid = contextos.salva(base, "Teste", "uma nota", conversa="## 1. Pedido\nx\n")
        os.replace, c = recusa(4, original_replace)
        contextos.poe_resumo_ia(base, cid, "gerando", modelo="m")
        os.replace = original_replace
        m = json.loads((base / cid / "meta.json").read_text())
        ok((m.get("resumo_ia") or {}).get("estado") == "gerando" and c["n"] == 5,
           f"contextos: o meta.json com o resumo \"gerando\", mesmo com as 4 primeiras trocas recusadas ({c['n']} chamadas)")
    finally:
        os.replace, Path.unlink = original_replace, original_unlink

print(f"arquivo_aberto_offline: {'tudo certo' if not falhas else f'{falhas} falha(s)'}")
sys.exit(1 if falhas else 0)
