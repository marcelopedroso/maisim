"""O "não salvo" em volta de uma rodada (simu/servidor.py: situacao_gecko, copia_da_rodada, base_depois_da_rodada), com um
Gecko de mentira e sem servidor no ar. Ao simular, o Gecko escreve nos bornes os nomes dos nós, e no fim o MaiSim devolve o
circuito como estava. A página pergunta a cada poucos segundos, também no instante em que a rodada começa ou termina: lida a
cópia num instante e a referência no outro, um circuito salvo aparecia como não salvo. As duas ordens são forçadas aqui. E o
contrário, que perderia trabalho: a edição que passou um instante antes do ▶ e chegou ao Gecko no meio da rodada continua por
salvar, mesmo quando parece um nome que o próprio Gecko escreveu."""
import gzip
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
T = Path(tempfile.mkdtemp(prefix="salvo_na_rodada_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def _texto(arq):                                         # o .ipes pode vir comprimido (a cópia ajustada à folha)
    b = Path(arq).read_bytes()
    return (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b).decode("utf-8")


class Gecko:
    """O outro lado da conexão do motor (motor.py, de verdade): recebe a linha e responde. gancho(comando, linha) roda antes da
    resposta e pode devolver outra (ou levantar um OSError: ninguém respondeu)."""
    def __init__(self, texto):
        self.texto, self.gancho, self.t, self.pedidos, self.r, self.gz = texto, None, 0.0, [], "", False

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
            Path(linha[7:]).write_bytes(gzip.compress(self.texto.encode()) if self.gz else self.texto.encode())
        r = self.gancho(c, linha) if self.gancho else None
        if r is not None:
            return r
        if c == "OPEN" and Path(linha[5:]).is_file():
            if self.gz and Path(linha[5:]).read_bytes()[:2] != b"\x1f\x8b":        # o que ele grava comprimido, só abre comprimido
                return "ERR java.lang.NullPointerException"
            self.texto = _texto(linha[5:])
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
    escritos = lambda g: g.texto.count(BORNE_COM) - SEM.count(BORNE_COM)                # quantos nomes o Gecko escreveu e ficaram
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
        srv.controle_rodada["copia"] = None; srv.reabriu(); srv.editor.pop("gecko_novo", None)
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
    ok(escritos(g) == 0 and s["circuito"] is False and s["visto"] is True, "terminada: o borne sem o nome que o Gecko escreveu, salvo, e o editor já o viu")
    r = roda(g, None); ok(r == "fim" and escritos(g) == 0 and nao_salvo() is False, "e outra rodada em seguida também")
    g.texto = OUTRO(g.texto); ok(nao_salvo() is True, "uma mudança de verdade aparece")

    # 4. a edição que passou pelo ocupado() antes do ▶ e chegou ao Gecko depois da cópia: um nome num borne vazio
    def edita(c, linha):
        if c == "SAVEAS" and linha.endswith(os.sep + "x.ipes"):
            srv.MOTOR.cmd("INNODE R.1 0 meu_no")
    g = cena("parada"); r = roda(g, edita)
    ok(r == "fim" and "/meu_no" in g.texto and nao_salvo() is True, f"um nome posto num borne no instante do ▶ continua por salvar ({r})")

    # e a que chega no fim, entre a conferência e a reabertura do circuito do começo: espera, e vale depois dela
    g = cena("parada"); abre, ts = srv.abre, []

    def no_fim(de):
        ts.append(threading.Thread(target=lambda: srv.MOTOR.cmd("INNODE R.1 0 meu_no"), daemon=True)); ts[-1].start(); ts[-1].join(0.4)
        return abre(de)
    srv.abre = no_fim
    try:
        r = roda(g, None)
    finally:
        srv.abre = abre
    [t.join(5) for t in ts]
    ok(r == "fim" and len(ts) == 1 and "/meu_no" in g.texto and nao_salvo() is True, f"um nome posto no instante em que a rodada acaba não se perde ({r}, {len(ts)})")

    # um Gecko que normaliza um campo ao reabrir (a fonte criada agora): o circuito reaberto é a referência, e continua salvo
    g = cena("parada"); g.gancho = None

    def normaliza(c, linha):
        if c == "OPEN" and linha.endswith("antes_da_rodada.ipes"):
            g.texto = SEM.replace("labelEndKnoten[] /o", "labelEndKnoten[] /o\ncampoDoGecko 1", 1)
            return "OK "
    r = roda(g, normaliza); ok(r == "fim" and "campoDoGecko" in g.texto and nao_salvo() is False, f"um campo que o Gecko normaliza ao reabrir não o deixa por salvar ({r})")

    # o Δt e o tempo final: o arquivo salvo guarda os da última rodada, e a reabertura não os leva de volta
    TEMPOS = lambda t: (re.search(r"\ndt ([^\n]*)", t).group(1), re.search(r"\ntDURATION ([^\n]*)", t).group(1))
    g = cena("parada"); antes = TEMPOS(g.texto)

    def com_tempos(c, linha):
        if c == "INIT":
            dt, tfim = linha.split()[1:3]
            g.texto = re.sub(r"\ntDURATION [^\n]*", f"\ntDURATION {tfim}", re.sub(r"\ndt [^\n]*", f"\ndt {dt}", g.texto))
    r = roda(g, com_tempos); depois = TEMPOS(g.texto)
    ok(r == "fim" and escritos(g) == 0 and tuple(map(float, depois)) == (1e-6, 1e-3) != tuple(map(float, antes)), f"o Δt e o tempo final da rodada ficam no circuito ({antes} → {depois})")

    # o Gecko que não reabre: a 2ª tentativa; o que ele tinha no fim; e, se nada abre, a cópia, o aviso e um editor sem arquivo
    def nao_abre(ate):
        n = [0]

        def gancho(c, linha):
            if c == "OPEN":
                n[0] += 1
                if n[0] <= ate:
                    g.texto = "folha vazia"          # o Gecko esvazia a folha antes de ler o arquivo
                    return "ERR nao abriu"
        return gancho
    g = cena("parada"); r = roda(g, nao_abre(1)); ok(r == "fim" and escritos(g) == 0 and nao_salvo() is False and not srv.rodada.get("avisos"), f"o Gecko falha uma vez ao reabrir: a segunda resolve ({r})")
    g = cena("parada"); g.gz = True; r = roda(g, None); ok(r == "fim" and escritos(g) == 0 and nao_salvo() is False, f"o arquivo comprimido, como o Gecko o grava, continua comprimido ({r}, {escritos(g)})")
    g = cena("parada"); r = roda(g, nao_abre(2)); ok(r == "fim" and escritos(g) == 1 and nao_salvo() is False and not srv.rodada.get("avisos"), f"falha duas: fica o do fim da rodada, inteiro ({r}, {escritos(g)} nome escrito)")
    web = ThreadingHTTPServer(("127.0.0.1", 0), srv.Manipulador); threading.Thread(target=web.serve_forever, daemon=True).start()

    def salvar_da_pagina():
        """O Salvar como a página o pede: a rota de verdade, com o nome do arquivo e sobrescrever. Devolve o código."""
        q = urllib.request.Request(f"http://127.0.0.1:{web.server_address[1]}{srv.PREFIXO}/editor/salvar", headers={"Content-Type": "application/json", "X-MaiSim": "1"},
                                   data=json.dumps({"nome": arq.stem, "pasta": "circuitos", "sobrescrever": True}).encode())
        try:
            return urllib.request.urlopen(q, timeout=30).status
        except urllib.error.HTTPError as e:
            return e.code
    vazia = lambda: srv._texto(arq)[0] == "folha vazia"
    g = cena("parada"); r = roda(g, nao_abre(9)); av = (srv.rodada.get("avisos") or [""])[0]; guardada = Path(srv.editor.get("nao_reabriu") or "nada")
    ok(r == "fim" and guardada.is_file() and srv.assinatura(srv.monta(guardada)) == srv.assinatura(srv.monta(copia)) and str(guardada) in av == srv.rodada.get("nao_reabriu"), f"não reabre nada: o aviso com a cópia inteira ({av[:90]}…)")
    recusas = []
    for grava in (lambda: srv.salva_aberto(), lambda: salvar_da_pagina()):
        try:
            recusas.append(grava())
        except srv.ErroMotor as e:
            recusas.append(e.extra.get("codigo"))
    ok(recusas[0] == "nao_reabriu" and recusas[1] == 409 and not vazia(), f"o Salvar, o da página também, não grava a folha vazia por cima do arquivo ({recusas[0]}, {recusas[1]})")
    srv.abre(arq); srv.estado(); srv.marca_base(); ok(salvar_da_pagina() == 200 and not vazia() and not srv.rodada.get("nao_reabriu"), "aberto de novo o arquivo, o Salvar volta a valer")
    g = cena("parada"); metade = lambda c, l: (Path(l[7:]).write_bytes(gzip.compress(SEM.encode())[:200]) and "OK ") if c == "SAVEAS" and "reaberto" in l else None
    r = roda(g, metade); ok(r == "fim" and srv.editor.get("nao_reabriu") and srv.rodada.get("nao_reabriu"), f"o Gecko reabre e grava pela metade: também avisa ({r})")
    g = cena("parada"); falta = SEM.replace(SEM[SEM.index("<ElementLK>"):SEM.index("<\\ElementLK>")], "", 1); r = roda(g, lambda c, l: (setattr(g, "texto", falta) or "OK ") if c == "OPEN" else None)
    ok(r == "fim" and srv.rodada.get("avisos") and srv.editor.get("nao_reabriu"), "o Gecko reabre sem uma das peças: também avisa, em vez de dar por salvo")
    g = cena("parada"); r = roda(g, lambda c, l: ("ERR circuito sem referencia" if c == "INIT" else nao_abre(9)(c, l)))
    ok(r.startswith("recusada") and srv.editor.pop("gecko_novo", [("", 0)])[0][0] == "rodada.nao_reabriu", f"recusada e sem reabrir: a página diz na próxima resposta ({r})")

    # um arquivo de dados externo é procurado a partir da pasta do circuito aberto: reabrir de outra podia perdê-lo
    bloco = lambda ext: f"\n<GeckoFile>\nhashValue 1\nabsPath /x.txt\nrelPath x.txt\nfileSep /\nisExternal {ext}\nusageList 1\n<\\GeckoFile>\n"
    for ext in (0, 1):
        g = cena("parada"); g.texto = SEM + bloco(ext); r = roda(g, None); ok(r == "fim" and escritos(g) == ext, f"com um arquivo de dados {'externo: não reabre' if ext else 'dentro do circuito: reabre'} ({r}, {escritos(g)})")

    # 5. a rodada recusada no INIT, que já escreveu os nomes
    g = cena("parada"); r = roda(g, lambda c, linha: "ERR circuito sem referencia" if c == "INIT" else None)
    ok(r.startswith("recusada") and escritos(g) == 0 and nao_salvo() is False, f"a rodada recusada também devolve o circuito, e não o deixa por salvar ({r})")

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
    for linha in ("PING", f"SAVEAS {copia}", "INIT 1 2", "INITB 1", "PREP a", "STEPA 5", "STEPCS 1", "SETM a:const:1", "GETM a", "INICIAL a", "END"):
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

    # 9. "Virar rodada": as posições só entram no circuito com nada andando
    def vira(gancho=None, outra_janela=False, n=2):
        """O pedido, com a rodada que acaba enquanto ele espera. outra_janela: o ▶ dela chega logo depois do fim."""
        g = cena("rodando"); srv.esquece(tudo=True); g.pedidos.clear(); g.gancho = gancho
        srv.controle_rodada.update(parar=threading.Event(), posicoes=lambda: [{"alvo": f"CONST.{i}", "valor": i, "bloco": f"CONST.{i}", "pot": False} for i in range(1, n + 1)])
        r = []

        def pede():
            try:
                srv.virar_rodada(); r.append("virou")
            except srv.ErroMotor as e:
                r.append(str(e))
        t = threading.Thread(target=pede, daemon=True); t.start(); srv.controle_rodada["parar"].wait(5)
        with srv.trava_edicao:
            srv.rodada["estado"] = "parada"
            if outra_janela:
                time.sleep(0.3); srv.rodada["estado"] = "preparando"         # (o que o rodar faz, com a trava)
        t.join(10); g.gancho = None; srv.controle_rodada["posicoes"] = None
        return r[0] if r else "sem resposta", g.pedidos.count("SETP"), len(srv.pilha)
    r = vira(); ok(r == ("virou", 2, 1), f"virar rodada: as duas posições escritas, num passo do desfazer {r}")
    esperado = srv.lingua.tr("rodada.ocupado")
    r = vira(outra_janela=True); ok(r == (esperado, 0, 0), f"com o ▶ de outra janela logo depois do fim, nada é escrito na rodada dela {r}")
    r = vira(outra_janela=True, n=0); ok(r == (esperado, 0, 0), f"e, sem nenhuma posição, o circuito também não é lido no meio dela {r}")
    r = vira(lambda c, linha: "ERR nao" if c == "SETP" and "CONST.2" in linha else None); ok(r[1:] == (2, 1), f"a segunda posição recusada: o passo do desfazer fica, para a primeira poder voltar {r}")

    # 10. o potenciômetro mudado em dois subcircuitos iguais, e o Gecko que falha no meio
    def pot(falha_no):
        g = cena("parada"); srv.esquece(tudo=True); n = [0]; de_antes = srv.pots_do_elemento

        def gancho(c, linha):
            if c == falha_no[0]:
                n[0] += 1
                if n[0] == falha_no[1]:
                    return "ERR nao"
        srv.pots_do_elemento = lambda nome, folhas: (None, [{"aw": f"S.{f}#a", "wb": f"S.{f}#b"} for f in folhas]); g.gancho = gancho
        try:
            srv.com_desfazer(lambda: srv.pot_muda("SM.1", ["1", "2"], 1000, None), "pot")()
        except srv.ErroMotor:
            return len(srv.pilha)
        finally:
            srv.pots_do_elemento = de_antes; g.gancho = None
    r = pot(("SETP", 3)), pot(("GETP", 3)), pot(("GETP", 1))
    ok(r == (1, 1, 0), f"a falha no segundo: o passo do desfazer fica, para o primeiro poder voltar; antes de escrever, não fica passo nenhum {r}")
finally:
    shutil.rmtree(T, ignore_errors=True)

print("todos OK" if not falhas else f"{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
