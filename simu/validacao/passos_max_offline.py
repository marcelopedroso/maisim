"""O teto de passos por rodada (simu/servidor.py, passos_max), sem Gecko e sem servidor no ar: no desktop (sem
MAISIM_PASSOS_MAX, vazio ou 0) não há teto, e uma rodada de 10 milhões de passos passa da conferência; com o teto posto
(o MaiSim online), a rodada acima dele é recusada antes de tocar no Gecko, com o teto na mensagem, e a do tamanho do teto
passa. Um valor que não é número vale como sem teto."""
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
T = Path(tempfile.mkdtemp(prefix="passos_max_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


class Passou(Exception):                                 # a conferência dos passos passou: a rodada iria ao Gecko
    pass


try:
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"))
    os.environ.pop("MAISIM_PASSOS_MAX", None)
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)

    def barra():                                         # o que vem logo depois da conferência dos passos
        raise Passou()
    srv.solver_valido = lambda s: barra()
    srv.estado = barra

    def roda(dt, tfim, teto):
        if teto is None:
            os.environ.pop("MAISIM_PASSOS_MAX", None)
        else:
            os.environ["MAISIM_PASSOS_MAX"] = teto
        try:
            srv._rodar({"dt": dt, "tfim": tfim, "nome": "teto"})
        except Passou:
            return "passou"
        except srv.ErroMotor as e:
            return str(e)
        return "?"

    ok(srv.passos_max() == 0, f"sem a variável, sem teto ({srv.passos_max()})")
    ok(roda(1e-8, 0.1, None) == "passou", "sem a variável: 10 milhões de passos passam")
    ok(roda(1e-9, 0.2, "") == "passou", "vazia: 200 milhões de passos passam")
    ok(roda(1e-9, 0.2, "0") == "passou", "0: sem teto")
    ok(roda(1e-9, 0.2, "abc") == "passou", "um valor que não é número: sem teto")
    with srv.lingua.com("pt"):
        r = roda(1e-8, 0.2, "10000000")
    ok("20.000.000" in r and "10.000.000" in r, f"com teto de 10 milhões, 20 milhões são recusados, com o teto na mensagem: {r!r}")
    with srv.lingua.com("en"):
        r = roda(1e-8, 0.2, "10000000")
    ok("20,000,000" in r and "10,000,000" in r, f"em inglês, com os números no formato de lá: {r!r}")
    ok(roda(1e-8, 0.1, "10000000") == "passou", "a rodada do tamanho do teto passa")
finally:
    os.environ.pop("MAISIM_PASSOS_MAX", None)
    shutil.rmtree(T, ignore_errors=True)
raise SystemExit(1 if falhas else 0)
