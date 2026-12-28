"""Um Run (modo contínuo) de mentira para os testes de tela do gatilho: um servidor do scope só dele, numa porta livre, e uma
fonte v publicada como o simu publica (scope/publica.py), com os saltos entre os quadros e a vigia. Uso:
    python3 _run_de_teste.py [online | comfim]
Um quadro de 20 ms a cada 0,25 s, e o resto em saltos, 1 s simulado por segundo. A 1ª linha da saída é {"porta"}; cada linha da
entrada muda a fonte e responde {"t": agora}: {"v": 5}, {"v": 0.13, "anda": 0.0045} (e mais 4,5 mV por segundo), {"fim": 1} (o Parar), {"sai": 1}.
comfim: uma rodada comum ao vivo (com tempo final), sem saltos: 100 ms simulados por segundo, todas as amostras na página."""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[3]
ONLINE, COMFIM = "online" in sys.argv[1:], "comfim" in sys.argv[1:]
DT, J = 1e-5, 2000


def livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


with tempfile.TemporaryDirectory(prefix="maisim_run_") as tmp:
    P = livre()
    amb = dict(os.environ, MAISIM_PORTA_SCOPE=str(P), MAISIM_PORTA_SIMU=str(livre()), MAISIM_PORTA_PAGINA=str(P), MAISIM_RODADAS=tmp + "/rodadas",
               MAISIM_DADOS=tmp + "/dados", MAISIM_CACHE=tmp + "/cache", MAISIM_SCOPE_PASTAS="", MAISIM_ONLINE="1" if ONLINE else "0")
    os.environ.update(amb)
    sys.path.insert(0, str(R / "scope"))
    import publica
    srv = subprocess.Popen([sys.executable, str(R / "scope" / "servidor.py"), "--porta", str(P)], env=amb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(150):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{P}/maisim/scope/rodadas", timeout=5).read()
            break
        except OSError:
            time.sleep(0.1)
    pub = publica.PublicadorScope(f"http://127.0.0.1:{P}/maisim/scope", {"planta": "gecko-maisim", "rotulo": "run", "modelo": "teste.ipes", "dt": DT, **({} if COMFIM else {"bancada": {"janela": J}})}, janela=None if COMFIM else J)
    fonte, k = {"v": 0.0, "anda": 0.0, "fim": 0}, 0
    print(json.dumps({"porta": P}), flush=True)

    def bloco(n):
        global k
        tt = (k + 1 + np.arange(n)) * DT
        k += n
        return {"t": tt, "v": float(fonte["v"]) + fonte["anda"] * tt, "w": np.sin(100 * np.pi * tt)}

    def laco_comfim():
        while not fonte["fim"]:
            c = bloco(500)
            for i in range(500):
                pub.amostra({s: float(x[i]) for s, x in c.items()})
            time.sleep(0.05)
        pub.fecha()

    def laco():
        while not fonte["fim"]:
            t0 = time.monotonic()
            pub.quadro_novo()
            c = bloco(J)
            for i in range(J):
                pub.amostra({s: float(x[i]) for s, x in c.items()})
            while time.monotonic() - t0 < 0.25 and not fonte["fim"]:
                c = bloco(round(0.05 / DT))
                if pub.atento():
                    pub.bloco_atento(c)
                pub.salto({s: float(x[-1]) for s, x in c.items()})
                time.sleep(0.05)
        pub.fecha()

    th = threading.Thread(target=laco_comfim if COMFIM else laco)
    th.start()
    try:
        for linha in sys.stdin:
            c = json.loads(linha)
            if c.get("sai"):
                break
            fonte.update(c)
            print(json.dumps({"t": k * DT}), flush=True)
    finally:
        fonte["fim"] = 1
        th.join(timeout=10)
        srv.terminate()
        srv.wait(timeout=10)
