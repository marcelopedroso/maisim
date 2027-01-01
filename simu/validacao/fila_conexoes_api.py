"""As conexões à espera (instância de teste): a página, o editor e o scope recebem muitos pedidos ao mesmo tempo (o editor de
código são dezenas de arquivos, e cada janela tem os seus). Com a fila de 5 do Python, os que sobravam
tentavam de novo 0,5 s (Windows) ou 1 s (Linux) depois, às vezes mais de uma vez. Confere: 40 conexões juntas, várias vezes, em cada servidor: todas respondidas, e quase nenhuma esperando."""
import os
import socket
import sys
import threading
import time
from urllib.parse import urlparse

from _servidor import PAGINA_URL, SCOPE_URL, SIMU_URL

JUNTAS, VOLTAS = 40, 5
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def mede(porta, rota):
    """Abre JUNTAS conexões de uma vez, VOLTAS vezes: (as que caíram, as que esperaram mais de 0,9 s para conectar, a pior)."""
    caiu, demora = [], []

    def um(largada):
        largada.wait()
        t = time.perf_counter()
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=30) as c:
                demora.append(time.perf_counter() - t)
                c.sendall(f"GET {rota} HTTP/1.1\r\nHost: localhost:{porta}\r\nConnection: close\r\n\r\n".encode())
                if not c.recv(20).startswith(b"HTTP/1."):
                    caiu.append("vazio")
        except OSError as e:
            caiu.append(type(e).__name__)
    for _ in range(VOLTAS):
        largada = threading.Barrier(JUNTAS)
        ts = [threading.Thread(target=um, args=(largada,)) for _ in range(JUNTAS)]
        [t.start() for t in ts]
        [t.join() for t in ts]
    return caiu, sum(d > 0.9 for d in demora), max(demora, default=0.0)


for nome, url, rota in (("a página", PAGINA_URL, "/manifest.webmanifest"), ("o editor", SIMU_URL, "/maisim/simu/nada"), ("o scope", SCOPE_URL, "/nada")):
    caiu, lentas, pior = mede(urlparse(url).port, rota)
    ok(not caiu and lentas <= 2, f"{nome}: {JUNTAS * VOLTAS} conexões, {JUNTAS} por vez: {len(caiu)} caíram {sorted(set(caiu)) or ''}, {lentas} esperaram mais de 0,9 s (a pior, {pior:.2f} s)")
if os.name == "nt":                                      # o navegador tenta o ::1 antes do 127.0.0.1: sem resposta ali, 0,3 s a mais em cada pedido
    try:
        with socket.create_connection(("::1", urlparse(PAGINA_URL).port), timeout=10) as c:
            c.sendall(f"GET /manifest.webmanifest HTTP/1.1\r\nHost: localhost:{urlparse(PAGINA_URL).port}\r\nConnection: close\r\n\r\n".encode())
            veio = c.recv(20)
    except OSError as e:
        veio = repr(e).encode()
    ok(veio.startswith(b"HTTP/1.1 200"), f"no Windows, a página também atende em ::1 ({veio[:60]!r})")
print("falhas:", falhas)
sys.exit(1 if falhas else 0)
