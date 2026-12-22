"""O "não salvo" em volta de uma rodada (simu/servidor.py: situacao_gecko, copia_da_rodada, base_depois_da_rodada), com um
Gecko de mentira e sem servidor no ar. Ao simular, o Gecko escreve nos bornes os nomes dos nós, e o MaiSim passa a comparar com
o circuito já com eles. A página pergunta a cada poucos segundos, também no instante em que a rodada começa ou termina: lida a
cópia num instante e a referência no outro, um circuito salvo aparecia como não salvo. As duas ordens são forçadas aqui. E o
contrário, que perderia trabalho: a edição que passou um instante antes do ▶ e chegou ao Gecko no meio da rodada continua por
salvar, mesmo quando parece um nome que o próprio Gecko escreveu."""
import importlib.util
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
T = Path(tempfile.mkdtemp(prefix="salvo_na_rodada_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


class Gecko:
    """O outro lado da conexão do motor (motor.py, de verdade): recebe a linha e responde. gancho(comando, linha) roda antes da
    resposta e pode devolver outra (ou levantar um OSError: ninguém respondeu)."""
    def __init__(self, texto):
        self.texto, self.gancho, self.t, self.pedidos, self.r = texto, None, 0.0, [], ""

    def write(self, linha):
        self.r = self.responde(linha.rstrip("\n"))       # (um gancho pode mandar outro pedido por dentro: a resposta é a deste)

    def flush(self):
        pass

    def readline(self):
        return self.r + "\n"

    def responde(self, linha):
        p = linha.split(); c = p[0]; self.pedidos.append(c)
        if c == "INIT":
            self.texto, self.t = self.texto.replace(BORNE_SEM, BORNE_COM, 1), 0.0          # o que o Gecko faz: o nome do nó no borne vazio
        elif c == "INNODE":
            self.texto = self.texto.replace(BORNE_SEM, f"labelAnfangsKnoten[] /{p[3]}", 1)
        elif c == "SAVEAS":
            Path(linha[7:]).write_text(self.texto, encoding="utf-8")
        r = self.gancho(c, linha) if self.gancho else None
        if r is not None:
            return r
        if c in ("GETM", "INICIAL"):
            return "OK " + " ".join("0" for _ in p[1:])
        if c == "GETP":
            return "OK 0.5"
        if c == "STEP":
            self.t += int(p[1]) * 1e-6
            return f"OK {self.t!r}"
        if c == "STEPS":                                 # STEPS m q n …: q trechos de m passos, com n sinais e as médias
            m, q, n = map(int, p[1:4]); na = int(p[4 + n]); out = []
            for _ in range(q):
                self.t += m * 1e-6; out += [repr(self.t), str(m)] + ["0"] * (n + na)
            return f"OK {q} " + " ".join(out)
        return "OK "


try:
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"), MAISIM_PUBLICA_SCOPE="nenhum")
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)

    BORNE_COM, BORNE_SEM = "labelAnfangsKnoten[] /vin", "labelAnfangsKnoten[] /NIX_NIX_NIX"
    COM = srv._texto(srv.RAIZ / "exemplos" / "exemplo_controle_pwm.ipes")[0]           # o circuito depois do INIT: os bornes com nome
    SEM = COM.replace(BORNE_COM, BORNE_SEM, 1)           # e o salvo: um deles ainda sem
    assert SEM != COM
    OUTRO = lambda t: t.replace("labelEndKnoten[] /o", "labelEndKnoten[] /outro", 1)   # uma edição de verdade
    arq, copia = T / "dados" / "circuitos" / "salvo.ipes", T / "rodada.ipes"
    arq.parent.mkdir(parents=True, exist_ok=True); srv.ESTADO.parent.mkdir(parents=True, exist_ok=True)

    def cena(estado="preparando"):
        """O circuito aberto e salvo (o Gecko ainda sem os nomes), com a rodada pedida ou parada. Devolve o Gecko."""
        arq.write_text(SEM, encoding="utf-8"); copia.write_text(SEM, encoding="utf-8")
        m = srv.Motor(1); m.f = Gecko(SEM); m.vigia = None    # porta 1: ninguém atende, quando a conexão cai
        srv.MOTOR = m
        srv.editor.update(aberto=str(arq), assinatura=srv.assinatura(srv.monta(arq)))
        srv.marca_base()
        srv.controle_rodada["copia"] = None
        srv.rodada.clear(); srv.rodada.update(estado=estado)
        return m.f

    nao_salvo = lambda: srv.situacao_gecko()["circuito"]

    def numa_thread(f, espera=10.0):
        r = []
        t = threading.Thread(target=lambda: r.append(f()), daemon=True); t.start(); t.join(espera)
        return r, t

    def disputa(para_em, outro):
        """A pergunta, numa thread, para em `para_em` (um evento que ela mesma marca); o outro lado tenta passar; ela segue."""
        r, chegou, segue = [], threading.Event(), threading.Event()

        def para():
            if threading.current_thread() is p and not chegou.is_set():
                chegou.set(); segue.wait(10)
        p = threading.Thread(target=lambda: r.append(nao_salvo()), daemon=True)
        solta = para_em(para)
        p.start(); chegou.wait(10)
        o = threading.Thread(target=outro, daemon=True); o.start(); o.join(0.5)      # sem a trava, ele passa inteiro aqui
        segue.set(); p.join(10); o.join(10); solta()
        return r[0] if r else None, not p.is_alive() and not o.is_alive()

    # 1. o fim: a pergunta já escolheu a cópia do começo, e a rodada termina (a referência passa a ter os nomes) antes de ela comparar
    def no_monta(para):
        monta = srv.monta

        def lento(f):
            r = monta(f); para(); return r
        srv.monta = lento
        return lambda: setattr(srv, "monta", monta)
    g = cena(); srv.copia_da_rodada(copia); g.texto = COM; srv.rodada["estado"] = "rodando"
    r, fim = disputa(no_monta, lambda: srv.base_depois_da_rodada(copia, 0))
    ok(r is False and fim, f"a rodada termina no meio da pergunta: continua salvo (não salvo: {r})")
    ok(nao_salvo() is False and srv.controle_rodada["copia"] is None, "e a seguinte, já pelo Gecko, também")

    # 2. o começo: a pergunta viu que ainda não há cópia e vai ler o Gecko, e a rodada faz o INIT (os nomes) antes de ele gravar
    def no_saveas(para):
        conf = srv.salva_conferencia

        def lento():
            para(); return conf()
        srv.salva_conferencia = lento
        return lambda: setattr(srv, "salva_conferencia", conf)

    def comeca():                                        # o que o _rodar faz (conferido abaixo): a cópia responde, e só então o INIT
        srv.copia_da_rodada(copia); srv.MOTOR.cmd("INIT 1 2")
    cena()
    r, fim = disputa(no_saveas, comeca)
    ok(r is False and fim, f"a rodada começa no meio da pergunta: continua salvo (não salvo: {r})")

    # 3. a rodada de verdade (rodar), com a pergunta feita de outra thread em cada INIT e em cada trecho
    PAR = {"dt": "1e-6", "tfim": "0.001", "nome": "x", "amostras": "100"}

    def roda(g, gancho):
        g.gancho = gancho
        try:
            srv.rodar(dict(PAR))
            ate = time.monotonic() + 20
            while srv.rodada.get("estado") in srv.RODANDO and time.monotonic() < ate:
                time.sleep(0.005)
            return srv.rodada.get("estado")
        except srv.ErroMotor as e:
            return f"recusada: {e}"
        finally:
            g.gancho = None
    vistas = []

    def pergunta_no_meio(c, linha):
        if c in ("INIT", "STEPS", "STEP") and len(vistas) < 6:
            r, t = numa_thread(nao_salvo, 3)
            vistas.append((c, r[0] if r else "sem resposta"))
    g = cena("parada"); r = roda(g, pergunta_no_meio)
    ok(r == "fim" and len(vistas) > 1 and vistas[0][0] == "INIT" and all(v is False for _, v in vistas), f"rodando: salvo no INIT e em cada trecho ({r}; {vistas})")
    s = srv.situacao_gecko()
    ok(BORNE_COM in g.texto and s["circuito"] is False and s["visto"] is True, "terminada, com o nome do nó já no borne: salvo, e o editor já o viu")
    g.texto = SEM; ok(nao_salvo() is False, "o desfazer que volta ao circuito do arquivo, sem o nome: salvo")
    r = roda(g, None); ok(r == "fim" and nao_salvo() is False, "e outra rodada a partir dele também")
    g.texto = OUTRO(g.texto); ok(nao_salvo() is True, "uma mudança de verdade aparece")

    # 4. a edição que passou pelo ocupado() antes do ▶ e chegou ao Gecko depois da cópia: um nome num borne vazio
    def edita(c, linha):
        if c == "SAVEAS" and linha.endswith(os.sep + "x.ipes"):
            srv.MOTOR.cmd("INNODE R.1 0 meu_no")
    g = cena("parada"); r = roda(g, edita)
    ok(r == "fim" and "/meu_no" in g.texto and nao_salvo() is True, f"um nome posto num borne no instante do ▶ continua por salvar ({r})")

    # 5. a rodada recusada no INIT, que já escreveu os nomes
    g = cena("parada"); r = roda(g, lambda c, linha: "ERR circuito sem referencia" if c == "INIT" else None)
    ok(r.startswith("recusada") and BORNE_COM in g.texto and nao_salvo() is False, f"a rodada recusada também não o deixa por salvar ({r})")

    # 6. o Gecko trava no meio: nenhum pedido a mais depois do que ficou sem resposta (cada um levaria dois minutos)
    def trava(c, linha):
        if c in ("STEPS", "STEP"):
            raise TimeoutError("timed out")
    g = cena("parada"); chamou = []; base_depois = srv.base_depois_da_rodada
    srv.base_depois_da_rodada = lambda *a: chamou.append(a)
    try:
        r = roda(g, trava)
    finally:
        srv.base_depois_da_rodada = base_depois
    ok(r == "erro" and not chamou and srv.controle_rodada["copia"] is None, f"o Gecko sem resposta: a rodada acaba sem esperar por ele de novo ({r})")

    # 7. outro Gecko no meio da rodada, com o arquivo reaberto do disco: enquanto o resultado é gravado, quem responde é ele
    def troca(c, linha):
        if c in ("STEPS", "STEP"):
            srv.gecko["vez"] += 1; g.texto = SEM
            return "ERR outro Gecko"
    g = cena("parada"); g.texto = OUTRO(SEM); antes = nao_salvo(); durante = []; fecha = srv.PublicadorScope.fecha
    srv.PublicadorScope.fecha = lambda self, *a: (durante.append((srv.rodada["estado"], nao_salvo())), fecha(self, *a))[1]
    try:
        r = roda(g, troca)
    finally:
        srv.PublicadorScope.fecha = fecha
    ok(antes is True and r == "erro" and durante == [("rodando", False)], f"outro Gecko, com o arquivo salvo: salvo, e não a cópia da rodada que caiu ({durante})")

    # 8. o motor.py conta o que muda o circuito, e só isso; e diz quando ninguém respondeu
    g = cena("parada"); m = srv.MOTOR
    for linha in ("PING", f"SAVEAS {copia}", "INIT 1 2", "PREP a", "STEPA 5", "STEPCS 1", "SETM a:const:1", "GETM a", "INICIAL a", "END"):
        m.cmd(linha)
    n0 = m.mexidas
    for linha in ("INNODE R.1 0 x", "OUTNODE R.1 0 x", "SETP R.1 R 5", "CREATE R.2 1 1 R", "MOVE R.2 2 2", "DELETE R.2", "RENAME a b", "OPEN x", "CLEAR"):
        m.cmd(linha)
    ok(n0 == 0 and m.mexidas == 9, f"o motor conta as edições, e não a rodada nem as leituras ({n0} e {m.mexidas})")
    respostas = []
    for g.gancho in (lambda c, linha: "ERR nao", trava):
        try:
            m.cmd("STEP 1"); respostas.append(None)
        except srv.ErroMotor as e:
            respostas.append(e.sem_resposta)
    ok(respostas == [False, True], f"um erro do Gecko é uma resposta; a conexão que cai, não ({respostas})")
finally:
    shutil.rmtree(T, ignore_errors=True)

print("todos OK" if not falhas else f"{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
