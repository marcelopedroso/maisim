"""O controle de trabalho e a aparência enquanto são gravados (simu/servidor.py e simu/arquivos.py), sem Gecko e sem servidor no
ar. A gravação era em cima do próprio arquivo: quem lia naquele instante (outra janela, a página recarregando) encontrava o
arquivo vazio e recebia um controle em branco, e uma gravação interrompida perdia o controle. Confere: lendo sem parar durante
muitas gravações, o controle e as cores vêm sempre inteiros, e de uma gravação só; uma gravação interrompida deixa o que havia;
não sobra arquivo provisório; e, no Windows, se a troca não passa (o antivírus com o arquivo aberto), o que vale é o novo."""
import importlib.util
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

P = Path(__file__).resolve().parent.parent               # simu/
T = Path(tempfile.mkdtemp(prefix="controle_gravacao_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def lendo(le, certo, grava, vezes):
    """Quantas leituras, e quantas erradas, em quatro threads enquanto outra grava: (lidas, erradas)."""
    fim, lidas, erradas = threading.Event(), [0] * 4, [0] * 4

    def leitor(k):
        while not fim.is_set():
            lidas[k] += 1
            erradas[k] += not certo(le())
    ts = [threading.Thread(target=leitor, args=(k,)) for k in range(4)]
    [t.start() for t in ts]
    for n in range(vezes):
        grava(n)
        time.sleep(0.001)
    fim.set()
    [t.join() for t in ts]
    return sum(lidas), sum(erradas)


try:
    # o perfil de teste, com todas as pastas aqui (nada da instância de teste nem dos dados de quem usa)
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"))
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)
    for a in (srv.CONTROLE, srv.APARENCIA):
        assert T in a.parents, a                             # nunca o controle de quem usa
    cod = "def passo(t, m, p, e):\n    return {}\n" + "# uma linha de um controle comprido\n" * 3000

    def controle(n):                                         # todos os parâmetros com o mesmo n: uma mistura de duas gravações aparece
        return dict(srv.controle_padrao(), codigo=cod, parametros=[{"nome": f"k{i}", "valor": float(n), "unidade": ""} for i in range(20)])
    srv.grava_controle(controle(0))
    lidas, erradas = lendo(srv.le_controle, lambda c: len(c["parametros"]) == 20 and len({q["valor"] for q in c["parametros"]}) == 1 and c["codigo"] == cod,
                           lambda n: srv.grava_controle(controle(n)), 300)
    ok(lidas > 100 and erradas == 0, f"o controle lido durante 300 gravações vem sempre inteiro: {erradas} em branco ou misturados em {lidas} leituras")
    cores = {f"v{i}": "#12ab34" for i in range(200)}
    srv.grava_aparencia({"cores": cores})
    lidas, erradas = lendo(srv.le_aparencia, lambda a: len(a["cores"]) == 200, lambda n: srv.grava_aparencia({"cores": cores}), 300)
    ok(lidas > 100 and erradas == 0, f"as cores também: {erradas} erradas em {lidas} leituras")
    sobras = [f.name for f in srv.CONTROLE.parent.iterdir() if f.name not in ("controle.json", "aparencia.json") and ("controle" in f.name or "aparencia" in f.name)]
    ok(not sobras, f"nenhum arquivo provisório fica na pasta ({sobras})")

    # interrompida no meio (o computador desligou): o que havia continua lá
    srv.grava_controle(controle(7))
    escreve = Path.write_text

    def cai(self, txt, *a, **k):
        escreve(self, txt[:len(txt) // 2], *a, **k)
        raise KeyboardInterrupt
    Path.write_text = cai
    try:
        srv.grava_controle(controle(8))
    except KeyboardInterrupt:
        pass
    finally:
        Path.write_text = escreve
    c = srv.le_controle()
    ok([q["valor"] for q in c["parametros"]] == [7.0] * 20 and c["codigo"] == cod, f"uma gravação interrompida deixa o controle de antes ({len(c['parametros'])} parâmetros)")

    # a troca que não passa (no Windows, outro programa com o arquivo aberto o tempo todo): grava do jeito direto
    replace = os.replace

    def nega(*a, **k):
        raise PermissionError(13, "Access is denied")
    os.replace = nega
    try:
        srv.grava_controle(controle(9))
    except PermissionError as e:
        print("  ", e)
    finally:
        os.replace = replace
    ok([q["valor"] for q in srv.le_controle()["parametros"]] == [9.0] * 20, "se a troca do arquivo não passa, a mudança é gravada mesmo assim")
finally:
    shutil.rmtree(T, ignore_errors=True)
print("falhas:", falhas)
sys.exit(1 if falhas else 0)
