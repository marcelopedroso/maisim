"""O "não salvo" perguntado no instante em que uma rodada começa ou termina (simu/servidor.py: situacao_gecko, copia_da_rodada,
base_depois_da_rodada), sem Gecko e sem servidor no ar. A página pergunta a cada poucos segundos; ao simular, o Gecko escreve
nos bornes os nomes dos nós, e o MaiSim passa a comparar com o circuito já com eles. Lida a cópia num instante e a referência
no outro, um circuito salvo aparecia como não salvo por um momento. As duas ordens são forçadas aqui: a pergunta para no meio,
o outro lado tenta passar, e só depois ela segue."""
import importlib.util
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
T = Path(tempfile.mkdtemp(prefix="salvo_na_rodada_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


class Motor:                                             # o Gecko: um texto (.ipes) que o SAVEAS grava
    def __init__(self, texto):
        self.texto, self.no_saveas = texto, None

    def cmd(self, linha):
        if linha.startswith("SAVEAS "):
            if self.no_saveas:
                self.no_saveas(linha)
            Path(linha[7:]).write_text(self.texto)
        return ""


try:
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"))
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)

    COM = srv._texto(srv.RAIZ / "exemplos" / "exemplo_controle_pwm.ipes")[0]           # o circuito depois do INIT: os bornes com nome
    SEM = COM.replace("labelAnfangsKnoten[] /vin", "labelAnfangsKnoten[] /NIX_NIX_NIX", 1)   # e o salvo: um deles ainda sem
    assert SEM != COM
    arq, copia = T / "salvo.ipes", T / "rodada.ipes"
    srv.ESTADO.parent.mkdir(parents=True, exist_ok=True)

    def cena():
        """O circuito aberto e salvo, com a rodada pedida (o Gecko ainda sem os nomes)."""
        arq.write_text(SEM); copia.write_text(SEM)
        srv.MOTOR = Motor(SEM)
        srv.editor.update(aberto=str(arq), assinatura=srv.assinatura(srv.monta(arq)))
        srv.marca_base()
        srv.controle_rodada["copia"] = None
        srv.rodada.clear(); srv.rodada.update(estado="preparando")

    def pergunta(guarda):
        guarda.append(srv.situacao_gecko()["circuito"])

    def disputa(para_em, outro):
        """A pergunta, numa thread, para em `para_em` (um evento que ela mesma marca); o outro lado tenta passar; ela segue."""
        r, chegou, segue = [], threading.Event(), threading.Event()

        def para():
            if threading.current_thread() is p and not chegou.is_set():
                chegou.set(); segue.wait(10)
        p = threading.Thread(target=pergunta, args=(r,), daemon=True)
        solta = para_em(para)
        p.start(); chegou.wait(10)
        o = threading.Thread(target=outro, daemon=True); o.start(); o.join(0.5)      # sem a trava, ele passa inteiro aqui
        segue.set(); p.join(10); o.join(10); solta()
        return r[0] if r else None, not p.is_alive() and not o.is_alive()

    # 0. sem disputa: salvo antes, durante e depois; e uma mudança de verdade continua por salvar
    cena(); a = srv.situacao_gecko()["circuito"]
    srv.copia_da_rodada(copia); srv.MOTOR.texto = COM; srv.rodada["estado"] = "rodando"; b = srv.situacao_gecko()["circuito"]
    srv.base_depois_da_rodada(copia); c = srv.situacao_gecko(); srv.rodada["estado"] = "fim"
    ok([a, b, c["circuito"], c["visto"], srv.situacao_gecko()["circuito"]] == [False, False, False, True, False], "o circuito salvo continua salvo antes, durante e depois da rodada")
    srv.MOTOR.texto = COM.replace("labelEndKnoten[] /o", "labelEndKnoten[] /outro", 1)
    ok(srv.situacao_gecko()["circuito"] is True, "e uma mudança de verdade aparece")

    # 1. o fim: a pergunta já escolheu a cópia do começo, e a rodada termina (a referência passa a ter os nomes) antes de ela comparar
    def no_monta(para):
        monta = srv.monta

        def lento(f):
            r = monta(f); para(); return r
        srv.monta = lento
        return lambda: setattr(srv, "monta", monta)
    cena(); srv.copia_da_rodada(copia); srv.MOTOR.texto = COM; srv.rodada["estado"] = "rodando"
    r, fim = disputa(no_monta, lambda: srv.base_depois_da_rodada(copia))
    ok(r is False and fim, f"a rodada termina no meio da pergunta: continua salvo (não salvo: {r})")
    ok(srv.situacao_gecko()["circuito"] is False and srv.controle_rodada["copia"] is None, "e a seguinte, já pelo Gecko, também")

    # 2. o começo: a pergunta viu que ainda não há cópia e vai ler o Gecko, e a rodada faz o INIT (os nomes) antes de ele gravar
    def no_saveas(para):
        srv.MOTOR.no_saveas = lambda linha: para()
        return lambda: setattr(srv.MOTOR, "no_saveas", None)

    def comeca():                                        # o que o _rodar faz: a cópia passa a responder, e só então o INIT
        srv.copia_da_rodada(copia); srv.MOTOR.texto = COM
    cena()
    r, fim = disputa(no_saveas, comeca)
    ok(r is False and fim, f"a rodada começa no meio da pergunta: continua salvo (não salvo: {r})")
finally:
    shutil.rmtree(T, ignore_errors=True)

print("todos OK" if not falhas else f"{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
