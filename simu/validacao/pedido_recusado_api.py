"""Um POST recusado (403, 404, 421) antes de o servidor ler o corpo: a resposta tem de chegar inteira e a conexão fechar
limpa. Fechar com o corpo ainda por ler faz o sistema mandar um RST; no Windows ele chega a apagar a resposta que já estava
a caminho ("Remote end closed connection without response": o figura_api caiu assim na suíte do Windows da 0.8.0). Aqui,
no Linux, a resposta e o fim chegam, mas o RST vem atrás: escrever depois do fim falha (BrokenPipeError), o que não
acontece com a conexão fechada limpa. É o que o teste olha, no simu (7201), no scope (7202, que serve o /maisim/figuras), pela página (7200) e na própria página, com um corpo de
300 kB."""
import re
import socket
import time
from pathlib import Path

_CONF = Path(__file__).resolve().parents[2] / "config/teste.env"
_txt = _CONF.read_text() if _CONF.exists() else ""
def porta(nome, padrao):
    m = re.search(rf"(?m)^{nome}=(\d+)", _txt)
    return int(m.group(1)) if m else padrao
PAGINA, SIMU, SCOPE = porta("MAISIM_PORTA_PAGINA", 7200), porta("MAISIM_PORTA_SIMU", 7201), porta("MAISIM_PORTA_SCOPE", 7202)
CORPO = b'{"x":"' + b"a" * 300_000 + b'"}'
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c)


def pede(p, rota, host=None, cabs=()):
    """O POST cru (o corpo todo de uma vez, como o urllib e o navegador) e o que voltou: (código, como fechou)."""
    s = socket.create_connection(("127.0.0.1", p), timeout=30)
    linhas = [f"POST {rota} HTTP/1.1", f"Host: {host or f'127.0.0.1:{p}'}", "Content-Type: application/json",
              f"Content-Length: {len(CORPO)}", "Connection: close", *cabs]
    try:
        s.sendall(("\r\n".join(linhas) + "\r\n\r\n").encode() + CORPO)
    except OSError as e:                     # o servidor fechou antes de o corpo terminar de ir
        return None, f"no envio: {type(e).__name__}"
    time.sleep(0.5)                          # o tempo de um RST chegar, se vier
    dados, fim = b"", "limpo"
    try:
        while True:
            x = s.recv(65536)
            if not x:
                break
            dados += x
        time.sleep(0.3)                      # o fim (FIN) chegou; se um RST veio atrás dele, escrever falha (EPIPE)
        s.send(b"x")
    except OSError as e:
        fim = type(e).__name__
    finally:
        s.close()
    m = re.match(rb"HTTP/1\.[01] (\d{3})", dados)
    return (int(m.group(1)) if m else None), fim


casos = [
    ("scope: /figura sem o X-MaiSim", SCOPE, "/maisim/figuras/figura", None, (), 403),
    ("scope: /apagar sem o X-MaiSim", SCOPE, "/maisim/scope/apagar", None, (), 403),
    ("scope: rota que não existe", SCOPE, "/maisim/scope/nada", None, (), 404),
    ("scope: Host de fora", SCOPE, "/maisim/figuras/figura", "exemplo.invalid", (), 421),
    ("simu: Origin de fora", SIMU, "/maisim/simu/editor/cmd", None, ("Origin: http://exemplo.invalid",), 403),
    ("simu: Host de fora", SIMU, "/maisim/simu/editor/cmd", "exemplo.invalid", (), 421),
    ("pela página: /figura sem o X-MaiSim", PAGINA, "/maisim/figuras/figura", None, (), 403),
    ("a página: a senha da tela sem o X-MaiSim", PAGINA, "/maisim/gecko-senha", None, (), 403),
]
for nome, p, rota, host, cabs, esperado in casos:
    cod, fim = pede(p, rota, host, cabs)
    ok(cod == esperado and fim == "limpo", f"{nome}: {cod} (esperado {esperado}), a conexão fechou {fim}")
raise SystemExit(1 if falhas else 0)
