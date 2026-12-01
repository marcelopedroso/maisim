"""Um caminho vindo de um pedido, só dentro das pastas que o servidor serve (o scope e o simu usam o mesmo teste).

O jeito de antes (Path.resolve() e `base in p.parents`) está certo, mas o CodeQL não o reconhece (py/path-injection): ele só
aceita o os.path.realpath seguido de um startswith no valor resolvido, e o caminho usado depois tem de ser o conferido."""
import os
from pathlib import Path


def dentro_de(caminho, *bases):
    """O caminho real (links e .. resolvidos), só se ficar DENTRO de uma das bases (a base mesma não); senão None.
    os.path.realpath + startswith no ramo verdadeiro: a forma que o CodeQL reconhece (py/path-injection)."""
    p = os.path.realpath(caminho)
    for b in bases:
        if p.startswith(os.path.join(os.path.realpath(b), "")):
            return Path(p)
    return None
