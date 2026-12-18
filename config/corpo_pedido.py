"""O corpo de um pedido HTTP lido até o fim antes de fechar a conexão (o simu e o scope usam o mesmo).

Um servidor que responde sem ler o corpo (um 403, um 404, um 421, antes de chegar ao json.loads) e fecha a conexão com ele
ainda por ler faz o sistema mandar um RST no lugar do fim limpo. No Linux a resposta chega antes dele; no Windows o RST às
vezes apaga a resposta que já estava a caminho, e quem pediu fica com "Remote end closed connection without response" (o
figura_api caiu assim na suíte do Windows da 0.8.0). Com o LeCorpoAteOFim na classe do manipulador, o corpo é contado ao
ser lido, e o que sobrou é lido e jogado fora antes de fechar (até TETO, com um prazo: um pedido que mente o tamanho não
prende a conexão, nem um que manda aos pouquinhos: o prazo vale para a leitura toda)."""
import time

TETO = 64 << 20          # acima disso, fecha sem ler (um pedido desses já foi recusado pelo tamanho)
PRAZO = 5                # s, para o resto chegar (o total, não cada leitura)


class _Contado:
    """O rfile do pedido, contando os bytes do corpo lidos (read e readline; o resto passa direto)."""

    def __init__(self, f, tamanho):
        self.f, self.tamanho, self.lidos = f, tamanho, 0

    def read(self, n=-1):
        x = self.f.read(n)
        self.lidos += len(x)
        return x

    def readline(self, *a):
        x = self.f.readline(*a)
        self.lidos += len(x)
        return x

    def __getattr__(self, k):
        return getattr(self.f, k)


class LeCorpoAteOFim:
    """Mistura para um BaseHTTPRequestHandler: conta o corpo de cada pedido e, ao fechar, lê o que não foi lido."""

    def parse_request(self):
        if isinstance(self.rfile, _Contado):          # o pedido anterior da mesma conexão
            self.rfile = self.rfile.f
        if not super().parse_request():
            return False
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tamanho = 0
        if tamanho > 0:
            self.rfile = _Contado(self.rfile, tamanho)
        return True

    def finish(self):
        try:
            c = self.rfile
            falta = c.tamanho - c.lidos if isinstance(c, _Contado) else 0
            if 0 < falta <= TETO:
                descarta(self.connection, getattr(c.f, "read1", c.f.read), falta)   # read1: uma leitura do socket por vez
        except (OSError, ValueError):
            pass
        finally:
            super().finish()


def descarta(conexao, ler, falta):
    """Lê e joga fora `falta` bytes com ler(n), em até PRAZO segundos no total: antes de cada leitura, o socket ganha só o
    tempo que resta (um pedido que manda um byte de cada vez não segura a conexão além do prazo)."""
    fim = time.monotonic() + PRAZO
    try:
        while falta > 0:
            resta = fim - time.monotonic()
            if resta <= 0:
                break
            conexao.settimeout(resta)
            x = ler(min(falta, 1 << 16))
            if not x:
                break
            falta -= len(x)
    except (OSError, ValueError):
        pass
