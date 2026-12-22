"""A rodada apertada logo depois de abrir o MaiSim (simu/servidor.py, recupera_rodada_interrompida), sem Gecko e sem servidor no
ar: a conferência da partida, que espera o Gecko, não pode tomar a rodada nova por uma interrompida (mandava END no meio dela,
e a simulação recomeçava do zero sem aviso). E o que ela faz de verdade continua: os CONST de uma rodada que o servidor de
antes deixou no meio voltam ao valor de antes, uma vez, na partida ou logo antes da 1ª rodada."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
T = Path(tempfile.mkdtemp(prefix="rodada_partida_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


class Motor:                                             # anota os pedidos; no_ar = False: o Gecko ainda subindo
    def __init__(self):
        self.pedidos, self.no_ar, self.no_ping = [], True, None

    def cmd(self, linha):
        if not self.no_ar:
            raise srv.ErroMotor("fora do ar")
        if linha == "PING":
            if self.no_ping:
                self.no_ping()
            return "PONG"
        self.pedidos.append(linha)
        return ""


def cena(deixado=None):
    """Uma partida nova do servidor, com o devolver.json que o de antes deixou (ou sem ele)."""
    srv.DEVOLVER.parent.mkdir(parents=True, exist_ok=True)
    for f in (srv.DEVOLVER, srv.DEVOLVER_ANTES):
        f.unlink(missing_ok=True)
    srv.gecko.pop("devolveu", None)
    srv.rodada.clear(); srv.rodada.update(estado="parada")
    srv.MOTOR = Motor()
    if deixado is not None:
        srv.DEVOLVER.write_text(json.dumps(deixado))
    srv.separa_devolver()
    return srv.MOTOR


def comeca():
    """O que a rodada faz de verdade ao começar: marca o estado e anota os CONST que vai escrever."""
    srv.rodada.clear(); srv.rodada.update(estado="rodando")
    srv.DEVOLVER.write_text(json.dumps({"CONST.9": 1.0}))


try:
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"))
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)

    m = cena(); comeca(); srv.espera_gecko()
    ok(m.pedidos == [] and srv.DEVOLVER.exists(), f"a rodada começou antes da conferência da partida: nada vai ao Gecko no meio dela ({m.pedidos})")

    m = cena({"CONST.1": 7.0}); srv.espera_gecko()
    ok(m.pedidos[:1] == ["END"] and len(m.pedidos) == 2 and "CONST.1" in m.pedidos[1] and "7" in m.pedidos[1],
       f"a rodada que o servidor de antes deixou no meio: END e o valor de antes de volta ({m.pedidos})")
    ok(not srv.DEVOLVER.exists() and not srv.DEVOLVER_ANTES.exists(), "o arquivo dela sai")

    m = cena({"CONST.1": 7.0}); no_comeco = []

    def para_aqui(c, ctl):                               # no lugar da rodada: o que já foi ao Gecko quando ela começa
        no_comeco[:] = m.pedidos
        comeca()
    srv._rodar = para_aqui
    srv.rodar({})
    ok(len(no_comeco) == 2 and "CONST.1" in no_comeco[1], f"o ▶ antes da conferência: os valores de antes voltam primeiro ({no_comeco})")
    srv.espera_gecko()
    ok(len(m.pedidos) == 2 and srv.DEVOLVER.exists(), "e a conferência, que chega depois, não toca na rodada")

    m = cena({"CONST.1": 7.0}); m.no_ar = False
    srv.recupera_rodada_interrompida()
    ok(srv.DEVOLVER_ANTES.exists(), "o Gecko ainda subindo: o arquivo fica")
    m.no_ar = True; srv.espera_gecko()
    ok(len(m.pedidos) == 2 and not srv.DEVOLVER_ANTES.exists(), "e os valores voltam quando ele responde")

    m = cena({"CONST.1": 7.0}); m.no_ar = False; no_comeco[:] = ["não rodou"]
    try:
        srv.rodar({}); r = "a rodada começou"
    except srv.ErroMotor as e:
        r = str(e)
    ok(r == "fora do ar" and no_comeco == ["não rodou"] and srv.rodada["estado"] == "parada" and srv.DEVOLVER_ANTES.exists(),
       f"o ▶ com o Gecko ainda subindo é recusado: ele poderia ficar pronto logo depois, com os CONST da interrompida ({r})")
    m.no_ar = True; srv.rodar({})
    ok(len(no_comeco) == 2 and "CONST.1" in no_comeco[1], f"e o ▶ seguinte devolve os valores antes de começar ({no_comeco})")

    m = cena({"CONST.1": 7.0}); m.no_ping = lambda: srv.DEVOLVER_ANTES.unlink(missing_ok=True)   # o que o refaz_gecko faz
    srv.recupera_rodada_interrompida()
    ok(m.pedidos == [], "o Gecko é outro (o circuito reaberto do arquivo): nada é escrito nele")

    def outro_gecko():                                   # o que o confere_gecko faz quando havia o que não estava salvo
        srv.DEVOLVER_ANTES.unlink(missing_ok=True)
        raise srv.ErroMotor("o Gecko foi reiniciado; o que não estava salvo ficou numa cópia", codigo="gecko_novo")
    m = cena({"CONST.1": 7.0}); m.no_ping = outro_gecko; no_comeco[:] = ["não rodou"]
    try:
        srv.rodar({}); r = "a rodada começou"
    except srv.ErroMotor as e:
        r = e.extra.get("codigo")
    ok(r == "gecko_novo" and no_comeco == ["não rodou"] and srv.rodada["estado"] == "parada",
       f"e o ▶ que o encontra é recusado com o aviso (a página relê o circuito), em vez de simular o do arquivo ({r})")
    m = cena({"CONST.1": 7.0}); m.no_ping = outro_gecko
    srv.recupera_rodada_interrompida()                   # a conferência da partida: não há pedido a recusar
    ok(m.pedidos == [], "na conferência da partida, o mesmo aviso não derruba nada")

    trocas, troca = [], os.replace

    def presa(a, b):                                     # o antivírus com o arquivo aberto na 1ª tentativa (Windows)
        trocas.append(1)
        if len(trocas) == 1:
            raise PermissionError(13, "em uso")
        return troca(a, b)
    srv.arquivos.WIN, win, os.replace = True, srv.arquivos.WIN, presa
    try:
        m = cena({"CONST.1": 7.0})
    finally:
        srv.arquivos.WIN, os.replace = win, troca
    srv.espera_gecko()
    ok(len(trocas) == 2 and len(m.pedidos) == 2, f"no Windows, o arquivo preso por um instante: tenta de novo e os valores voltam ({len(trocas)} tentativas, {m.pedidos})")
finally:
    shutil.rmtree(T, ignore_errors=True)

print("todos OK" if not falhas else f"{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
