"""O servidor do teste que abre o app num Android (pacote/android/emulador/prova.sh): entrega o pacote do MaiSim e o .sha256
dele, com Range, e derruba o download duas vezes, como uma internet ruim: aos 30 % a conexão cai e por 15 s ninguém responde;
aos 70 % cai de novo e por 5 s o servidor diz 503. Cada pedido vira uma linha do registro: "<hora> <o quê> <do byte> <até o byte>".
Com "devagar", não cai nenhuma vez, mas entrega a uns 10 MB/s (dá tempo de matar o app no meio); com "estragado", também não
cai, e um byte do arquivo vem trocado.
uso: python3 servidor.py <porta> <arquivo.tar.gz> <registro> [devagar | estragado]"""
import hashlib, http.server, os, sys, threading, time

PORTA, ARQ, REG = int(sys.argv[1]), sys.argv[2], sys.argv[3]
MODO = sys.argv[4] if len(sys.argv) > 4 else "cai"
NOME, TAM = "/" + os.path.basename(ARQ), os.path.getsize(ARQ)
SOMA = hashlib.sha256(open(ARQ, "rb").read()).hexdigest()
QUEDAS = [(int(TAM * 0.3), 15, "calado"), (int(TAM * 0.7), 5, "503")] if MODO == "cai" else []      # (onde cai, por quantos segundos, como responde)
fora = [0.0, ""]
trava = threading.Lock()


def anota(*o):
    with trava, open(REG, "a") as f:
        print(f"{time.time():.1f}", *o, file=f)


class P(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if time.time() < fora[0]:
            anota("recusado", fora[1], 0)
            if fora[1] == "503":
                self.send_response(503); self.send_header("Content-Length", "0"); self.end_headers()
            self.close_connection = True
            return
        if self.path == NOME + ".sha256":
            c = f"{SOMA}  {NOME[1:]}\n".encode()
            self.send_response(200); self.send_header("Content-Length", str(len(c))); self.end_headers(); self.wfile.write(c)
            return
        if self.path != NOME:
            anota("404", self.path, 0)
            self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers()
            return
        r = self.headers.get("Range"); ini, _, ate = r.split("=")[1].partition("-") if r else ("0", "", ""); ini = int(ini)
        if ate:                                                          # o app só quer saber se o arquivo existe (um byte)
            anota("sonda", ini, ate)
            self.send_response(206); self.send_header("Content-Length", "1"); self.send_header("Content-Range", f"bytes 0-0/{TAM}"); self.end_headers()
            self.wfile.write(open(ARQ, "rb").read(1))
            return
        self.send_response(206 if r else 200); self.send_header("Content-Length", str(TAM - ini))
        if r:
            self.send_header("Content-Range", f"bytes {ini}-{TAM - 1}/{TAM}")
        self.end_headers()
        pos = ini; anota("ini", ini, 0)
        try:
            with open(ARQ, "rb") as f:
                f.seek(ini)
                while b := f.read(1 << 18):
                    if MODO == "estragado" and pos <= TAM // 2 < pos + len(b):
                        b = b[:TAM // 2 - pos] + bytes([b[TAM // 2 - pos] ^ 1]) + b[TAM // 2 - pos + 1:]
                    if MODO == "devagar":
                        time.sleep(0.025)
                    self.wfile.write(b); pos += len(b)
                    if QUEDAS and pos >= QUEDAS[0][0]:
                        _, seg, como = QUEDAS.pop(0)
                        fora[:] = [time.time() + seg, como]
                        anota("caiu", ini, pos); self.close_connection = True; self.connection.shutdown(2)
                        return
            anota("inteiro" if pos == TAM else "parcial", ini, pos)
        except OSError:
            anota("desistiu", ini, pos)                                  # (o pedido que só confere se o arquivo existe)


anota("no-ar", TAM, 0)
http.server.ThreadingHTTPServer(("127.0.0.1", PORTA), P).serve_forever()
