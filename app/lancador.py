"""O lançador do MaiSim, igual no Linux e no Windows (o que os pacotes usam: o instalador do Windows e o AppImage; a versão
de programador também, com app/scripts/maisim.sh --abrir; sem --abrir, o maisim.sh fica no ar até o Ctrl+C). Sobe, nesta
ordem, o que ainda não estiver no ar: a página (app/pagina.py), o scope e o simulador (Python), o Gecko (Java; no Linux
numa tela virtual, Xvfb) e o motor do editor (Java). Espera ficar pronto, abre o navegador como app (--abrir) e fica no ar; Ctrl+C (ou --parar, de outro lugar)
derruba o que ele subiu — o Gecko só se não houver circuito sem salvar (a pergunta ao simulador, como no maisim.sh).
Com --abrir (o atalho do "só usar"), fechar a janela do MaiSim também desliga: as páginas dão sinal de vida à página
(app/pagina.py, /maisim/vivo) e, sem nenhuma aberta (nem rodada em andamento), ele para como o --parar. O ícone de novo,
com o lançador ainda no ar, só abre a janela nele.

uso: python3 app/lancador.py [--produto] [--abrir] [--sem-gecko]     |     python3 app/lancador.py [--produto] --parar
  --produto  o perfil da versão "só usar" (config/produto.env: os dados à vista em ~/MaiSim ou Documentos\\MaiSim)
  MAISIM_JAVA (o java dos pacotes; senão o do sistema), MAISIM_GECKO_JAR (senão gecko/build/gecko-lote.jar),
  MAISIM_NAVEGADOR (o navegador do --abrir, com opções se quiser; "nenhum": não abre — os testes; no WSL, sem ele, o
  Chrome ou o Edge do Windows), MAISIM_TELA_GECKO (1: a tela do Gecko no navegador, para depurar; desligada por padrão)"""
import argparse
import json
import locale
import os
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"
sys.path.insert(0, str(RAIZ / "config"))
sys.path.insert(1, str(RAIZ / "simu"))
import processos  # noqa: E402,F401   no Windows: o tasklist/taskkill e o javac sem janela de prompt piscando
import arquivos  # noqa: E402         o lancador.json trocado de uma vez, com as novas tentativas do Windows
# no Windows, o padrão dos arquivos e do texto é o cp1252 (um "≈" no resumo da rodada derrubava a gravação): os servidores
# Python em UTF-8 (PYTHONUTF8) e os Java também (-Dfile.encoding), como no Linux
UTF8_JAVA = ["-Dfile.encoding=UTF-8"] if WIN else []


def opcoes_java(cfg, chave):
    """As opções de memória de um dos Javas (MAISIM_JAVA_GECKO, MAISIM_JAVA_MOTOR: config/padrao.env), uma por item. Só as que
    começam com "-" (o que vier escrito errado não vira um argumento solto antes do -jar)."""
    return [x for x in shlex.split(str(cfg.get(chave) or ""), posix=True) if x.startswith("-")]
NOVNC = "/usr/share/novnc"                               # o noVNC do sistema (a tela do Gecko no navegador)
if WIN:
    os.environ.setdefault("PYTHONUTF8", "1")


def portugues():
    """As mensagens no idioma do sistema: português se o idioma começa com "pt" (como o config/fala.sh dos scripts)."""
    for k in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(k):
            return os.environ[k].lower().startswith("pt")
    try:
        return (locale.getlocale()[0] or "").lower().startswith(("pt", "portuguese"))
    except ValueError:
        return False


PT = portugues()


def t(pt, en):
    return pt if PT else en


def fala(pt, en):
    print(f"maisim: {pt if PT else en}", flush=True)


def avisa(pt, en):
    """Um erro que quem abriu pelo atalho precisa ver: no terminal e, no Windows (o pythonw não tem terminal), numa janela."""
    fala(pt, en)
    if WIN:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, pt if PT else en, "MaiSim", 0x10)


# a janela do navegador como app no Windows: o Edge/Chrome dá a ela um AppUserModelID dele ("MSEdge.localhost_/.UserData.Profile1",
# do endereço e do perfil) e, sem um app instalado, a barra de tarefas usa o favicon de 16 px esticado (borrado). Com o nosso
# ID e o ícone de relançamento (o maisim.ico, com 16 a 256 px) na janela, a barra mostra o ícone nítido e o nome MaiSim, e fixar
# a janela na barra abre o MaiSim pelo lançador. Os atalhos do instalador têm o mesmo ID (MaiSim.iss): janela e atalho são um só.
AUMID = "MaiSim.MaiSim"


def _propriedades_janela(hwnd, novos=None):
    """Lê o AppUserModelID da janela (de qualquer processo) e, com novos ({pid da PKEY_AppUserModel_*: texto}), grava-os."""
    import ctypes
    import uuid
    from ctypes import wintypes

    class Chave(ctypes.Structure):
        _fields_ = [("fmtid", ctypes.c_ubyte * 16), ("pid", wintypes.DWORD)]

    class Valor(ctypes.Structure):           # PROPVARIANT: vt, três reservados e a união (24 bytes no Windows de 64 bits)
        _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                    ("p", ctypes.c_void_p), ("p2", ctypes.c_void_p)]

    def chave(pid):                          # PKEY_AppUserModel_*: 2 comando, 3 ícone, 4 nome, 5 o ID
        return Chave((ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3").bytes_le), pid)

    iid = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99").bytes_le)  # IPropertyStore
    ps = ctypes.c_void_p()
    if ctypes.windll.shell32.SHGetPropertyStoreForWindow(wintypes.HWND(hwnd), ctypes.byref(iid), ctypes.byref(ps)) != 0 or not ps:
        return None
    tabela = ctypes.cast(ps, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents

    def metodo(i, *args):
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *args)(tabela[i])
    try:
        v = Valor()
        k = chave(5)
        metodo(5, ctypes.POINTER(Chave), ctypes.POINTER(Valor))(ps, ctypes.byref(k), ctypes.byref(v))   # GetValue
        atual = ctypes.wstring_at(v.p) if v.vt == 31 and v.p else ""                                      # VT_LPWSTR
        ctypes.windll.ole32.PropVariantClear(ctypes.byref(v))
        if novos:
            textos = []
            for pid, texto in novos.items():
                textos.append(ctypes.create_unicode_buffer(texto))       # o SetValue copia; o texto vive até lá
                k, v = chave(pid), Valor(vt=31, p=ctypes.addressof(textos[-1]))
                metodo(6, ctypes.POINTER(Chave), ctypes.POINTER(Valor))(ps, ctypes.byref(k), ctypes.byref(v))  # SetValue
            metodo(7)(ps)                                                                                  # Commit
        return atual
    finally:
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(tabela[2])(ps)                                # Release


def marca_janela(novos, segundos=60):
    """Espera a janela do MaiSim no navegador (a que o Edge/Chrome abriu com --app=http://localhost:…, cujo ID tem
    ".localhost_") e põe nela as propriedades novas ({pid da PKEY_AppUserModel_*: texto}: o nosso AppUserModelID, o ícone, o
    comando e o nome de relançamento). Numa linha à parte: a janela leva alguns segundos para aparecer e o lançador segue
    subindo o Gecko."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    ctypes.windll.ole32.CoInitialize(None)
    fim = time.time() + segundos
    while time.time() < fim:
        achadas = []

        def cada(hwnd, _):
            nome = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(wintypes.HWND(hwnd), nome, 64)
            if nome.value == "Chrome_WidgetWin_1" and user32.IsWindowVisible(wintypes.HWND(hwnd)):
                achadas.append(hwnd)
            return True
        user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cada), 0)
        marcou = False
        for hwnd in achadas:
            try:
                if ".localhost_" in (_propriedades_janela(hwnd) or ""):
                    _propriedades_janela(hwnd, novos)
                    marcou = True
            except OSError:
                pass
        if marcou:
            return
        time.sleep(0.5)


def migra_cache_antigo():
    """No Windows, até a 0.3.0-rc2 o cache ficava solto em %LOCALAPPDATA%\\MaiSim (junto do que mais houver lá); agora é
    %LOCALAPPDATA%\\MaiSim\\Cache. Na primeira vez, traz para lá só o que é do MaiSim (a recuperação do editor, as conversas,
    o lancador.json do que estiver no ar): o resto da pasta não é nosso e fica. O que estiver em uso fica onde está."""
    if not WIN or os.environ.get("MAISIM_PERFIL") != "produto":
        return
    import ler_config
    novo = ler_config.pasta_cache()
    if Path(os.environ.get("MAISIM_CACHE", "")) != novo or novo.exists():
        return
    novo.mkdir(parents=True, exist_ok=True)
    for nome in ("simu", "gecko", "logs", "lancador.json"):
        try:
            if (novo.parent / nome).exists():
                shutil.move(str(novo.parent / nome), str(novo / nome))
        except OSError:
            pass


def porta_livre(porta):
    """Dá para escutar nesta porta de 127.0.0.1? (também não dá numa faixa reservada pelo Windows, que o no_ar não vê)"""
    with socket.socket() as s:
        if WIN:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind(("127.0.0.1", porta))
            return True
        except OSError:
            return False


def prepara_loja():
    """Na Microsoft Store não há assistente de instalação. Na primeira vez, grava a config que ele gravaria: a porta (a
    7100 ou, com alguma das sete ocupada, a seguinte de 100 em 100) e a pasta dos circuitos do MaiSim instalado pelo .exe,
    se houver um (quem passa para o da loja continua vendo os seus circuitos)."""
    import ler_config
    if not ler_config.familia_loja() or ler_config.arquivo_pessoal().exists():
        return
    antes = {}
    try:
        antes = ler_config._le(Path(os.environ.get("APPDATA") or "") / "MaiSim" / "maisim.env")
    except ValueError:                                   # a config do outro com uma linha estranha: fica o padrão
        pass
    base = next((b for b in range(7100, 65000, 100) if not ler_config.porta_bloqueada(b)
                 and all(porta_livre(p) for p in range(b, b + len(ler_config.PORTAS)))), 7100)
    linhas = ["# MaiSim: a porta e a pasta dos seus circuitos (gravado na primeira vez; pode editar)", f"MAISIM_PORTA={base}"]
    if antes.get("MAISIM_DADOS"):
        linhas.append(f"MAISIM_DADOS={antes['MAISIM_DADOS']}")
    arq = ler_config.arquivo_pessoal()
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def wsl():
    """Linux dentro do Windows (WSL): o kernel diz "microsoft" no osrelease."""
    try:
        return not WIN and "microsoft" in Path("/proc/sys/kernel/osrelease").read_text().lower()
    except OSError:
        return False


def confirma_atualizacao(pasta=None):
    """A pasta do .tar.gz (MAISIM_PACOTE=pasta, o celular): esta versão subiu com o Gecko e o motor, então a de antes de uma
    atualização (.<pasta>.antigo, que o AppRun guarda até aqui para voltar a ela se esta não subir) e a contagem das
    tentativas (.<pasta>.tentativas) já não fazem falta. Fora da pasta, nada."""
    if os.environ.get("MAISIM_PACOTE") != "pasta":
        return
    p = Path(pasta or RAIZ.parent)
    shutil.rmtree(p.with_name(f".{p.name}.antigo"), ignore_errors=True)
    p.with_name(f".{p.name}.tentativas").unlink(missing_ok=True)


def no_ar(porta):
    try:
        with socket.create_connection(("127.0.0.1", int(porta)), timeout=0.5):
            return True
    except OSError:
        return False


def espera(cond, segundos):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        if cond():
            return True
        time.sleep(0.5)
    return False


def paciencia():
    """Quantas vezes o prazo normal a partida espera (MAISIM_PACIENCIA; o app do Android pede 4: num celular simples, o Python e
    o Java levam muito mais que num computador, e o lançador desistia com eles ainda subindo)."""
    try:
        return max(1.0, float(os.environ.get("MAISIM_PACIENCIA") or 1))
    except ValueError:
        return 1.0


def no_log(arq, texto):
    try:
        return texto in Path(arq).read_text(errors="replace")
    except OSError:
        return False


def limpa_trava_x(tela, base="/tmp"):
    """A trava (/tmp/.X<n>-lock) de uma tela virtual cujo Xvfb morreu (ou virou zumbi) sem apagá-la: o Xvfb novo recusa
    ("Server is already active for display") e o Gecko fica sem tela ("Can't connect to X11", Marcelo em 18/11, depois do
    Atualizar). Apaga a trava e o socket velho só se o dono não está vivo; um Xvfb vivo fica como está. Devolve True se
    limpou."""
    n = str(tela).lstrip(":").split(".")[0]
    trava = Path(base) / f".X{n}-lock"
    try:
        pid = int(trava.read_text().strip())
    except (OSError, ValueError):
        return False                                     # sem trava (ou ilegível): nada a fazer
    vivo = True
    try:
        os.kill(pid, 0)
        estado = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[-1].split()[0]
        vivo = estado != "Z"                             # zumbi: morreu, só falta o pai recolher
    except ProcessLookupError:
        vivo = False
    except (PermissionError, OSError, IndexError):
        vivo = True                                      # de outro usuário ou sem /proc: não mexe
    if vivo:
        return False
    for f in (trava, Path(base) / ".X11-unix" / f"X{n}"):
        try:
            f.unlink()
        except OSError:
            pass                                         # (no WSL, o /tmp/.X11-unix é do WSLg e só de leitura)
    return True


class Lancador:
    def __init__(self, sem_gecko=False):
        import ler_config
        ler_config.aplica()
        self.cfg = os.environ
        self.cache = Path(self.cfg["MAISIM_CACHE"])
        self.logs = self.cache / "logs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.estado = self.cache / "lancador.json"
        self.subiu = {}                                  # nome → Popen (só o que este lançador subiu)
        self.parando = False                             # já derrubando: o ícone de novo espera e sobe outro
        self.pronto = False                              # o Gecko e o motor no ar: a página "Abrindo o MaiSim…" segue (/maisim/pronto)
        self.sem_gecko = sem_gecko
        self.anterior = {}                               # o lancador.json do lançador anterior (adota)
        self.vigiar = False                              # a vigia religa o Gecko e o motor (depois que subiram)
        self.faltou = {}                                 # porta fechada na checagem anterior: nome → 1
        self.religadas = []                              # quando religou (time.monotonic), para o limite
        self.religadas_servidor = []
        self.abrir = False                               # aberto com --abrir (a atualização da versão de programador reabre igual)
        # o Java: o do pacote (a pasta jre ao lado do código, no instalador do Windows), o de MAISIM_JAVA (o AppRun do
        # AppImage) ou o do sistema (a versão de programador)
        junto = RAIZ.parent / "jre" / "bin" / ("java.exe" if WIN else "java")
        self.java = self.cfg.get("MAISIM_JAVA") or (str(junto) if junto.is_file() else None) or shutil.which("java") or "java"
        self.jar = Path(self.cfg.get("MAISIM_GECKO_JAR") or RAIZ / "gecko" / "build" / "gecko-lote.jar")

    def porta(self, k):
        return int(self.cfg[f"MAISIM_PORTA_{k}"])

    def sobe(self, nome, args, log, env=None):
        """Um processo em segundo plano, com o registro dele; no Linux numa sessão própria (o grupo cai junto no fim)."""
        f = open(self.logs / log, "a")
        extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW} if WIN else {"start_new_session": True}
        p = subprocess.Popen(args, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(RAIZ),
                             env={k: v for k, v in {**os.environ, **(env or {})}.items() if v is not None}, **extra)   # None: tira a variável
        self.subiu[nome] = p
        self.grava()
        return p

    def grava(self):
        """O lancador.json, de uma vez (um arquivo ao lado + troca): quem lê no meio nunca o vê vazio. Escrito no lugar, ele ficava
        vazio por um instante, e quem o lia ali (o --parar do Atualizar e do desinstalador, a página "Abrindo o MaiSim…", a
        atualização, outro clique no ícone) achava que não havia lançador no ar: o --parar dizia isso e não parava nada.
        Se a troca não der nem com as novas tentativas (no Windows, o arquivo preso por mais de 2 s), grava no lugar, como antes:
        o pior caso volta a ser um instante vazio, e não o registro velho, ou nenhum (a troca pode tê-lo apagado), até a próxima."""
        tmp = self.estado.with_name(f".lancador_{os.getpid()}.tmp")   # um por processo: um --parar --forcar também grava
        dados = json.dumps({"lancador": os.getpid(), "abrir": self.abrir, "sem_gecko": self.sem_gecko, "parando": self.parando, "pronto": self.pronto, "processos": {n: p.pid for n, p in self.subiu.items()}})
        try:
            tmp.write_text(dados)
            arquivos.troca(tmp, self.estado)             # no Windows, tenta de novo se alguém o lê naquele instante
            return
        except OSError:
            pass
        try:
            self.estado.write_text(dados)
        except OSError:
            pass
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass

    def subindo(self, cond, nomes, segundos):
        """Espera cond() até segundos × paciencia(); para antes se um desses processos saiu (não vai subir mais)."""
        saiu = lambda: any(self.subiu[n].poll() is not None for n in nomes if n in self.subiu)   # noqa: E731
        espera(lambda: cond() or saiu(), segundos * paciencia())
        return bool(cond())

    SERVIDORES = (("pagina", "PAGINA", "app/pagina.py"), ("scope", "SCOPE", "scope/servidor.py"), ("simu", "SIMU", "simu/servidor.py"))

    def servidores(self):
        for nome, k, arq in self.SERVIDORES:
            if no_ar(self.porta(k)):
                fala(f"{nome} já estava no ar (porta {self.porta(k)})", f"{nome} was already running (port {self.porta(k)})")
                continue
            self.sobe(nome, [sys.executable, str(RAIZ / arq), "--porta", str(self.porta(k))], f"{nome}.log")
        ok = self.subindo(lambda: all(no_ar(self.porta(k)) for k in ("PAGINA", "SCOPE", "SIMU")), ("pagina", "scope", "simu"), 30)
        if not ok:
            fala(f"a página, o scope ou o simulador não subiu (veja {self.logs})", f"the page, scope or simulator did not start (see {self.logs})")
        return ok

    def gecko(self):
        """O Gecko e o motor do editor (o gecko/sobe.sh, em Python). No Linux, numa tela virtual (Xvfb) e, se houver o
        x11vnc e o websockify, com a tela no navegador (/maisim/gecko); no Windows, direto (a janela escondida vem com o
        patch do Gecko)."""
        pg, pm = self.porta("GECKO"), self.porta("MOTOR")
        if no_ar(pg) and no_ar(pm):
            fala(f"o Gecko já estava no ar (portas {pg} e {pm})", f"Gecko was already running (ports {pg} and {pm})")
            # o que ficou de um lançador anterior (adotado; talvez de outra versão, depois do Atualizar): a tela e o motor
            # sobem de novo, com as regras desta (a tela antiga podia estar sem senha, o motor antigo sem o filtro); o Gecko
            # e a tela virtual ficam (o circuito sem salvar está nele). O motor não guarda nada: o simulador reconecta
            adotados = {n: p for n, p in self.subiu.items() if isinstance(p, Morto) and p.poll() is None}
            for n, porta in (("websockify", "TELA"), ("x11vnc", "VNC"), ("motor", "MOTOR")):
                if n in adotados:
                    termina(adotados[n].pid)
                    self.subiu.pop(n)
                    espera(lambda: not no_ar(self.porta(porta)), 10)
            if not WIN and "xvfb" in adotados:
                self.tela_gecko(self.cache / "gecko", self.cfg["MAISIM_TELA_X"])
            return self.motor() if "motor" in adotados else True
        if no_ar(pg):
            # pela metade, só o Gecko (o Android matou o motor, ou ele caiu): o Gecko fica (o circuito sem salvar está nele),
            # adotado se for o do lançador anterior, e só o motor sobe. Antes, o lançador desistia e pedia o --parar — no
            # celular ninguém o vê, e o MaiSim ficava "sem o motor do editor" a cada abertura (Marcelo, 10/11)
            fala(f"o Gecko está no ar sem o motor (porta {pm}): subindo só o motor", f"Gecko is running without the engine (port {pm}): starting only the engine")
            self.subiu.update({n: Morto(pid) for n, pid in self.anterior.get("processos", {}).items()
                               if n in ("gecko", "xvfb") and n not in self.subiu and do_maisim(pid, n)})
            self.grava()
            return self.motor()
        if no_ar(pm):
            # pela metade, só o motor (o Gecko caiu): o motor que sobrou sai (só um MaiSimMotor nesta porta: nunca outro
            # programa) e tudo sobe de novo
            sobras = motores(pm)
            if not sobras:
                fala(f"a porta do motor ({pm}) está ocupada por outro programa: feche-o ou mude MAISIM_PORTA",
                     f"the engine port ({pm}) is taken by another program: close it or change MAISIM_PORTA")
                return False
            fala(f"o motor está no ar sem o Gecko (porta {pg}): religando os dois", f"the engine is running without Gecko (port {pg}): restarting both")
            for pid in sobras:
                termina(pid)
            self.subiu.pop("motor", None)
            xvfb = self.anterior.get("processos", {}).get("xvfb")   # a tela virtual que sobrou (a nova usa o mesmo número)
            if not WIN and do_maisim(xvfb, "xvfb"):
                termina(xvfb)
                espera(lambda: not vivo(xvfb), 10)
            if not espera(lambda: not no_ar(pm), 15):
                fala(f"o motor que sobrou não saiu (porta {pm})", f"the leftover engine did not exit (port {pm})")
                return False
        if not self.jar.is_file():
            fala(f"falta o Gecko ({self.jar}); na versão de programador: gecko/construir.sh", f"Gecko is missing ({self.jar}); for developers: gecko/construir.sh")
            return False
        c = self.cache / "gecko"
        (c / "home").mkdir(parents=True, exist_ok=True)
        modelo = c / "exemplo_copia.ipes"
        if not modelo.is_file():
            shutil.copy2(RAIZ / "exemplos" / "exemplo_controle_pwm.ipes", modelo)
        ab = c / "home" / ".GeckoCIRCUITS" / "autoBackup.ipes"     # o de uma sessão anterior: guardado, sem o diálogo
        if ab.is_file():
            (c / "backups").mkdir(exist_ok=True)
            ab.rename(c / "backups" / f"autoBackup_{time.strftime('%Y%m%d-%H%M%S')}.ipes")
        env = {}
        if not WIN:
            tela = self.cfg["MAISIM_TELA_X"]
            if not shutil.which("Xvfb"):
                fala("falta a tela virtual: sudo apt install -y xvfb x11-utils libxtst6", "the virtual display is missing: sudo apt install -y xvfb x11-utils libxtst6")
                return False
            limpa_trava_x(tela)                              # a trava de um Xvfb que morreu (senão o novo não sobe e o Gecko fica sem tela)
            self.sobe("xvfb", ["Xvfb", tela, "-screen", "0", "1600x1000x24", "-nolisten", "tcp"], "xvfb.log")
            time.sleep(1)
            env["DISPLAY"] = tela
            self.tela_gecko(c, tela)
        log = self.logs / "gecko.log"
        log.write_text("")
        # a vigia do próprio Gecko (patch 0003) fecha os diálogos e anota em gecko/dialogos.txt (o simu lê); no Windows, sem
        # a tela virtual, a janela principal fica escondida (o MaiSim é a tela)
        extra = [f"-Dmaisim.dialogos={c / 'dialogos.txt'}"] + (["-Dmaisim.oculto=true"] if WIN else [])
        self.sobe("gecko", [self.java, *opcoes_java(self.cfg, "MAISIM_JAVA_GECKO"), *UTF8_JAVA, f"-Duser.home={c / 'home'}", "-Dpolyglot.js.nashorn-compat=true", *extra, "-jar", str(self.jar), str(modelo), "-p", str(pg)],
                  "gecko.log", env)
        fala("subindo o Gecko (até ~1 min)…", "starting Gecko (up to ~1 min)…")
        if not self.subindo(lambda: no_log(log, "GeckoCIRCUITS is ready"), ("gecko",), 120):
            fala(f"o Gecko não ficou pronto (veja {log})", f"Gecko did not get ready (see {log})")
            return False
        if not self.motor():
            return False
        self.folha_em_branco()
        fala("Gecko e motor do editor prontos", "Gecko and the editor engine are ready")
        return True

    def tela_gecko(self, c, tela):
        """A tela do Gecko no navegador (/maisim/gecko): o x11vnc na tela virtual e o websockify com a página do noVNC. Só
        pedida (MAISIM_TELA_GECKO=1, para depurar o Gecko; o simu faz tudo sem ela) e com os pacotes do sistema; desligada,
        nem o x11vnc nem o websockify sobem (nenhuma porta a mais, e o x11vnc não fica varrendo a tela)."""
        vnc, web, pagina = self.porta("VNC"), self.porta("TELA"), self.porta("PAGINA")
        senha = c / "vnc.senha"
        senha.unlink(missing_ok=True)                        # a de uma partida anterior
        if not (os.environ.get("MAISIM_TELA_GECKO") == "1" and shutil.which("x11vnc") and shutil.which("websockify") and Path(NOVNC).is_dir()):
            return
        # a senha, sorteada a cada partida (sem ela, qualquer site aberto no navegador comandava o Gecko por um websocket: o
        # navegador não aplica a mesma origem a websockets); a página do Gecko a pede à página do MaiSim. Só para ver
        # (-viewonly): o Gecko é o "backend" do MaiSim, ninguém o edita pela tela (a vigia fecha os diálogos direto na tela
        # virtual, sem o VNC)
        with os.fdopen(os.open(senha, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:   # só do dono desde o início
            f.write(secrets.token_urlsafe(6)[:8] + "\n")
        self.sobe("x11vnc", ["x11vnc", "-display", tela, "-rfbport", str(vnc), "-localhost", "-passwdfile", str(senha), "-viewonly", "-forever", "-shared", "-quiet"],
                  "x11vnc.log", {"WAYLAND_DISPLAY": None, "XDG_SESSION_TYPE": None})   # (sem elas: o x11vnc desiste se as vê, mesmo vazias)
        (c / "web").mkdir(exist_ok=True)
        shutil.copy2(RAIZ / "gecko" / "index.html", c / "web" / "index.html")
        if not (c / "web" / "novnc").exists():
            os.symlink(NOVNC, c / "web" / "novnc")
        # o websocket só da página do MaiSim (a origem dela), também direto na porta da tela
        origens = " ".join(f"http://{h}:{pagina}" for h in ("localhost", "127.0.0.1", "[::1]"))
        self.sobe("websockify", ["websockify", "--web", str(c / "web"), "--auth-plugin", "websockify.auth_plugins.ExpectOrigin", "--auth-source", origens,
                                 f"127.0.0.1:{web}", f"127.0.0.1:{vnc}"], "websockify.log")

    def motor(self):
        """O motor do editor (entre o simulador e o Gecko), compilado aqui se o .java for mais novo."""
        pg, pm = self.porta("GECKO"), self.porta("MOTOR")
        m = RAIZ / "simu" / "motor"
        cls, src = m / "bin" / "maisim" / "MaiSimMotor.class", m / "src" / "maisim" / "MaiSimMotor.java"
        javac = shutil.which("javac")
        if javac and (not cls.is_file() or src.stat().st_mtime > cls.stat().st_mtime):   # os pacotes já levam o motor compilado
            subprocess.run([javac, "-nowarn", "-encoding", "UTF-8", "-cp", str(self.jar), "-d", str(m / "bin"), str(src)],
                           stdout=subprocess.DEVNULL, stderr=open(self.logs / "motor_javac.log", "w"))
        mlog = self.logs / "motor.log"
        mlog.write_text("")
        self.sobe("motor", [self.java, *opcoes_java(self.cfg, "MAISIM_JAVA_MOTOR"), *UTF8_JAVA, "-cp", os.pathsep.join([str(self.jar), str(m / "bin")]), "maisim.MaiSimMotor",
                            "--gecko-port", str(pg), "--porta", str(pm)], "motor.log")
        if not self.subindo(lambda: no_log(mlog, "ouvindo"), ("motor",), 30):     # "ouvindo": o que o motor escreve ao subir
            fala(f"o motor do editor não subiu (veja {mlog})", f"the editor engine did not start (see {mlog})")
            return False
        return True

    def folha_em_branco(self):
        """Sem nenhum arquivo aberto no editor, o Gecko novo começa com a folha em branco, e não com o modelo de partida
        dele: senão o modelo contaria como "circuito sem salvar" e o Gecko ficaria no ar a cada vez que se fecha o MaiSim.
        Com um arquivo aberto, o simulador mesmo o reabre no Gecko novo (o Gecko novo é reconhecido; ver refaz_gecko)."""
        try:
            r = urllib.request.urlopen(f"http://127.0.0.1:{self.porta('SIMU')}/maisim/simu/editor/aberto", timeout=10)
            if json.loads(r.read()).get("aberto"):
                return
            # o "Novo circuito" do simulador (a folha, o controle e as cores juntos); antes, uma cópia do controle de trabalho
            # (o código de um circuito novo que não foi salvo) na pasta das cópias do Gecko novo: nada se perde
            simu = Path(os.environ.get("MAISIM_SIMU_CACHE") or self.cache / "simu")
            if (simu / "controle.json").is_file():
                (simu / "gecko_reiniciado").mkdir(parents=True, exist_ok=True)
                shutil.copy2(simu / "controle.json", simu / "gecko_reiniciado" / f"controle_{time.strftime('%Y%m%d-%H%M%S')}.json")
            q = urllib.request.Request(f"http://127.0.0.1:{self.porta('SIMU')}/maisim/simu/editor/novo", data=b'{"modo": "descartar"}',
                                       headers={"Content-Type": "application/json", "Origin": f"http://localhost:{self.porta('PAGINA')}"})
            urllib.request.urlopen(q, timeout=60).read()
        except (OSError, ValueError):
            pass

    def adota(self, anterior):
        """O que ficou no ar de um lançador que já saiu (o Gecko que ficou por um circuito sem salvar): passa a ser deste
        (Morto: só o pid), e o fim deste o derruba com a mesma regra. Só com o Gecko e o motor no ar (pids de outro dia, depois
        de reiniciar o computador, podem ser de outros programas)."""
        self.anterior = anterior
        if vivo(anterior.get("lancador")) or not (no_ar(self.porta("GECKO")) and no_ar(self.porta("MOTOR"))):
            return
        linhas = linhas_de_comando(anterior.get("processos", {}).values())
        self.subiu.update({n: Morto(pid) for n, pid in anterior.get("processos", {}).items()
                           if n in ("gecko", "motor", "xvfb", "x11vnc", "websockify") and do_maisim(pid, n, True, linhas)})

    RELIGA_MAX, RELIGA_JANELA = 3, 600                   # no máximo 3 religadas em 10 min; depois a vigia desiste

    def caiu(self, nome, porta):
        """O processo saiu; só sem o processo (nenhum pid dele), a porta fechada em duas checagens seguidas (uma piscada não
        conta). O processo deste lançador nunca pela porta: o motor atende uma conexão por vez e a do simulador fica aberta,
        então cada checagem esperava na fila dele (10 lugares) e, em ~50 s de uma rodada longa, a fila lotava, a porta
        parecia fechada e a vigia derrubava um motor vivo (a bateria completa de 10/11, fecha_pagina_tela)."""
        p = self.subiu.get(nome)
        if p is not None:
            return p.poll() is not None
        if no_ar(porta):
            self.faltou.pop(nome, None)
            return False
        self.faltou[nome] = self.faltou.get(nome, 0) + 1
        return self.faltou[nome] >= 2

    def vigia_servidores(self):
        """A página, o scope ou o simulador saiu (no Android, o sistema fecha qualquer processo do app quando falta memória; aqui ou
        lá, um crash): sobe de novo, com o mesmo limite do motor. Sem isto, o MaiSim ficava no ar pela metade até alguém o fechar e
        abrir. O circuito não se perde: fica no Gecko, e o simulador novo o reconhece.
        MAISIM_RELIGA_SERVIDORES=0 desliga isto: os testes derrubam e sobem o simulador por conta própria (simu/validacao/ci.py)."""
        if self.parando or os.environ.get("MAISIM_RELIGA_SERVIDORES") == "0":
            return
        for nome, k, arq in self.SERVIDORES:
            p = self.subiu.get(nome)
            if p is None or p.poll() is None or no_ar(self.porta(k)):
                continue
            agora = time.monotonic()
            self.religadas_servidor = [x for x in self.religadas_servidor if agora - x < self.RELIGA_JANELA]
            if len(self.religadas_servidor) >= self.RELIGA_MAX * int(paciencia()):
                continue                                 # (já dito no registro, a cada religada)
            self.religadas_servidor.append(agora)
            fala(f"{nome} caiu: religando", f"{nome} fell: restarting it")
            self.sobe(nome, [sys.executable, str(RAIZ / arq), "--porta", str(self.porta(k))], f"{nome}.log")

    def vigia(self):
        """A cada 5 s, do laço do lançador: o Gecko ou o motor do editor caiu (no Android, o sistema mata processos pesados
        quando falta memória ou o app vai para segundo plano; no PC, falta de memória ou um crash)? Religa. O motor não
        guarda nada (o simulador reconecta); um Gecko novo é reconhecido pelo simulador, que reabre nele o circuito do editor
        (confere_gecko). Enquanto religa, o arquivo lancador.religando diz ao simulador para avisar isso, e não "sem o motor"."""
        if not self.vigiar or self.parando:
            return
        gecko = self.caiu("gecko", self.porta("GECKO"))
        motor = not gecko and self.caiu("motor", self.porta("MOTOR"))
        if not (gecko or motor):
            return
        agora = time.monotonic()
        self.religadas = [x for x in self.religadas if agora - x < self.RELIGA_JANELA]
        maximo = self.RELIGA_MAX * int(paciencia())           # (no celular, o Android fecha o motor cada vez que falta memória)
        if len(self.religadas) >= maximo:
            self.vigiar = False
            fala(f"o {'Gecko' if gecko else 'motor do editor'} caiu de novo: já religado {maximo} vezes em "
                 f"{self.RELIGA_JANELA // 60} min, a vigia parou (veja {self.logs}; feche e abra o MaiSim)",
                 f"{'Gecko' if gecko else 'the editor engine'} fell again: already restarted {maximo} times in "
                 f"{self.RELIGA_JANELA // 60} min, the watchdog stopped (see {self.logs}; close and open MaiSim)")
            return
        self.religadas.append(agora)
        self.faltou.clear()
        marca = self.cache / "lancador.religando"
        try:
            marca.write_text(str(time.time()))
        except OSError:
            pass
        try:
            if motor:
                fala("o motor do editor caiu: religando", "the editor engine fell: restarting it")
                p = self.subiu.pop("motor", None)
                if p is not None and p.poll() is None:   # (a porta fechada, o processo ainda lá)
                    termina(p.pid)
                ok = self.motor()
            else:
                fala("o Gecko caiu: religando o Gecko e o motor (até ~1 min)", "Gecko fell: restarting Gecko and the engine (up to ~1 min)")
                sobras = [p for p in (self.subiu.pop(n, None) for n in ("motor", "gecko", "websockify", "x11vnc", "xvfb")) if p is not None]
                for p in sobras:
                    if p.poll() is None:
                        termina(p.pid)
                espera(lambda: all(p.poll() is not None for p in sobras), 10)   # (a tela virtual nova usa o mesmo número)
                for pid in motores(self.porta("MOTOR")):  # um motor que não é deste lançador (adotado sem o pid)
                    termina(pid)
                espera(lambda: not no_ar(self.porta("GECKO")) and not no_ar(self.porta("MOTOR")), 15)
                ok = self.gecko()
            fala("religado" if ok else f"não religou (veja {self.logs})", "restarted" if ok else f"did not restart (see {self.logs})")
        finally:
            self.grava()
            marca.unlink(missing_ok=True)

    def vida(self):
        """O sinal de vida das páginas (app/pagina.py): {"ultimo", "fechou", "abas"}; None sem a página."""
        try:
            return json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.porta('PAGINA')}/maisim/vivo/ultimo", timeout=5).read())
        except (OSError, ValueError):
            return None

    def segura(self):
        """Um sinal de vida em nome da janela que vai abrir (conta 45 s, como uma página): o lançador no ar não desliga
        enquanto ela carrega."""
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{self.porta('PAGINA')}/maisim/vivo?id=lancador{os.getpid()}", timeout=5).read()
            return True
        except OSError:
            return False

    def sem_janela(self):
        """Fechou a janela do MaiSim? Depois de algum sinal de vida, nenhuma página aberta e 20 s desde o último sinal ou
        aviso de fechar (o recarregar e as trocas de página do MaiSim fecham uma e abrem outra na hora). Uma página à vista
        sem sinal sai em 45 s (app/pagina.py). Com uma rodada em andamento, não: espera ela acabar (a pausada não segura:
        parada, ela esperaria para sempre)."""
        v = self.vida()
        if not v or not v.get("ultimo") or v.get("abas"):
            return False
        if time.time() - max(v["ultimo"], v.get("fechou") or 0) < 20:
            return False
        try:
            r = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.porta('SIMU')}/maisim/simu/editor/rodada", timeout=10).read())
            if r.get("estado") in ("preparando", "rodando"):
                return False
        except (OSError, ValueError):
            pass
        return True

    def abre(self, pagina=""):
        """O navegador como app (uma janela só do MaiSim, sem abas): Edge, Chrome ou Chromium; senão o navegador padrão.
        pagina: "abrindo.html" na partida (a animação até o Gecko ficar pronto; antes, a tela inicial pedia o circuito ao
        motor que ainda subia e ficava com o erro "sem o motor do editor")."""
        url = f"http://localhost:{self.porta('PAGINA')}/{pagina}"
        escolhido = os.environ.get("MAISIM_NAVEGADOR")
        if escolhido == "nenhum":
            fala(f"no ar (sem abrir o navegador): {url}", f"running (browser not opened): {url}")
            return
        nomes = ["msedge", "chrome", "google-chrome", "chromium", "chromium-browser"]
        achados = [shutil.which(n) for n in nomes]
        if WIN:
            for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "")):
                for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                    achados.append(str(Path(base) / rel) if base and (Path(base) / rel).is_file() else None)
        elif wsl():                                  # no WSL, o navegador é o do Windows (o localhost do WSL2 chega nele)
            for rel in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                for base in ("/mnt/c/Program Files", "/mnt/c/Program Files (x86)"):
                    achados.append(f"{base}/{rel}" if Path(base, rel).is_file() else None)
        nav = escolhido or next((a for a in achados if a), None)
        # no Linux, MAISIM_NAVEGADOR pode trazer opções depois do programa ('"/mnt/c/…/chrome.exe" --profile-directory="Profile 1"');
        # no Windows, é só o caminho (com espaços e barras invertidas, como antes)
        cmd = [nav] if nav and (not escolhido or WIN or Path(escolhido).is_file()) else shlex.split(nav or "")
        # com o MaiSim instalado como app no Chrome/Edge (MAISIM_APP_ID, o id dele): abre o app, já nesta página — a janela
        # dele tem o ícone grande do manifest; a do --app usa o favicon pequeno na barra de tarefas (Marcelo, 28/10)
        app_id = (os.environ.get("MAISIM_APP_ID") or "").strip()
        janela = [f"--app-id={app_id}", f"--app-launch-url-for-shortcuts-menu-item={url}"] if app_id else [f"--app={url}"]
        if cmd:
            subprocess.Popen(cmd + janela, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            import webbrowser
            webbrowser.open(url)
        fala(f"aberto: {url}", f"opened: {url}")
        icone = RAIZ.parent / "maisim.ico"           # o do instalador ({app}\maisim.ico); sem ele (em desenvolvimento), nada muda
        if WIN and nav and icone.is_file():
            exe = Path(sys.executable).with_name("pythonw.exe")
            perfil = " --produto" if os.environ.get("MAISIM_PERFIL") == "produto" else ""
            comando = f'"{exe if exe.is_file() else sys.executable}" "{Path(__file__).resolve()}"{perfil} --abrir'
            import ler_config
            familia = ler_config.familia_loja()
            # na loja, o ID do app do pacote (o AppxManifest.xml): o Windows já sabe o nome, o ícone e como abrir, e o caminho
            # do programa muda a cada versão (fixar a janela na barra com ele quebraria na atualização seguinte)
            novos = {5: f"{familia}!MaiSim"} if familia else {5: AUMID, 3: f"{icone},0", 2: comando, 4: "MaiSim"}
            threading.Thread(target=marca_janela, args=(novos,), daemon=True).start()

    def para(self, motivo=""):
        """Derruba o que este lançador subiu; o Gecko (e a tela dele) só sem circuito por salvar."""
        self.parando = True
        self.grava()
        pendente = None
        try:
            r = urllib.request.urlopen(f"http://127.0.0.1:{self.porta('SIMU')}/maisim/simu/editor/pendente", timeout=30)
            pendente = json.loads(r.read()).get("pendente")
        except (OSError, ValueError):
            pass
        gecko = ("gecko", "motor", "xvfb", "x11vnc", "websockify")
        fica = pendente is not False and any(n in self.subiu for n in gecko)   # na dúvida (o simulador fora), o Gecko fica
        saindo = []
        for nome in ["pagina", "simu", "scope"] + ([] if fica else ["motor", "gecko", "websockify", "x11vnc", "xvfb"]):
            p = self.subiu.pop(nome, None)
            if p and p.poll() is None:
                termina(p.pid)
                saindo.append(p)
        espera_sair(saindo)
        if fica and pendente:
            fala("o Gecko FICOU NO AR: há circuito sem salvar (salve no MaiSim e rode --parar; ou --parar --forcar)",
                 "Gecko was LEFT RUNNING: there is an unsaved circuit (save it in MaiSim and run --parar; or --parar --forcar)")
        elif fica:
            fala("o Gecko FICOU NO AR: sem o simulador, não dá para saber se há circuito sem salvar (--parar --forcar derruba)",
                 "Gecko was LEFT RUNNING: without the simulator there is no telling whether a circuit is unsaved (--parar --forcar stops it)")
        self.grava()
        fala("parado" + motivo, "stopped" + motivo)


def vivo(pid):
    if not pid:
        return False
    if WIN:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, encoding="oem", errors="replace")
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


def linhas_de_comando(pids):
    """A linha de comando de cada processo, {pid: linha} (fora quem saiu ou não dá para ler). No Windows, um PowerShell para
    todos: cada um leva segundos para abrir."""
    pids = [int(p) for p in pids if p]
    try:
        if WIN and pids:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter '" + " OR ".join(f"ProcessId={p}" for p in pids)
                                + "' | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"],
                               capture_output=True, text=True, encoding="oem", errors="replace", timeout=30)
            lidas = (li.strip().partition(" ") for li in r.stdout.splitlines())
            return {int(n): c for n, _, c in lidas if n.isdigit() and c}
    except (OSError, subprocess.SubprocessError):
        return {}
    out = {}
    for p in pids:
        try:
            out[p] = Path(f"/proc/{p}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            pass
    return out


def linha_de_comando(pid):
    """A linha de comando de um processo ("" se não der para ler)."""
    return linhas_de_comando([pid]).get(int(pid), "") if pid else ""


MARCAS = {"gecko": "-Dmaisim.dialogos=", "motor": "maisim.MaiSimMotor", "xvfb": "Xvfb", "x11vnc": "x11vnc", "websockify": "websockify",
          "pagina": "app/pagina.py", "scope": "scope/servidor.py", "simu": "simu/servidor.py", "lancador": "lancador.py"}


def do_maisim(pid, nome, sem_ler=False, linhas=None):
    """O pid (de um lancador.json antigo) ainda é aquele processo do MaiSim? Um pid de outro dia pode ser outro programa.
    sem_ler: a resposta quando a linha de comando não dá para ler (o PowerShell bloqueado, no Windows); linhas: as já lidas."""
    if not vivo(pid):
        return False
    c = (linhas if linhas is not None and pid in linhas else linhas_de_comando([pid])).get(pid, "").replace("\\", "/")
    return MARCAS.get(nome, "\0") in c if c else sem_ler


def motores(porta):
    """Os pids dos motores do editor (java … maisim.MaiSimMotor … --porta <porta>) no ar: nunca outro programa."""
    alvo = f"--porta {porta}"
    if WIN:
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "Get-CimInstance Win32_Process -Filter \"CommandLine LIKE '%maisim.MaiSimMotor%'\" | "
                                "ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"],
                               capture_output=True, text=True, encoding="oem", errors="replace", timeout=30)
        except (OSError, subprocess.SubprocessError):
            return []
        linhas = r.stdout.splitlines()
    else:
        linhas = []
        for d in Path("/proc").iterdir():
            if d.name.isdigit():
                try:
                    linhas.append(d.name + " " + (d / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace"))
                except OSError:
                    pass
    pids = []
    for li in linhas:
        pid, _, c = li.strip().partition(" ")
        if pid.isdigit() and "maisim.MaiSimMotor" in c and (c.rstrip().endswith(alvo) or f"{alvo} " in c) and int(pid) != os.getpid():
            pids.append(int(pid))
    return pids


class Morto:
    """Um processo de um lançador que já saiu (só o pid, como os Popen do que ele subiu)."""
    def __init__(self, pid):
        self.pid = pid

    def poll(self):
        return None if vivo(self.pid) else 0


def termina(pid):
    try:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:               # não é líder de grupo (um motor achado pela porta): só ele
                os.kill(pid, signal.SIGTERM)
    except (OSError, ProcessLookupError):
        pass


ESPERA_SAIR = 15                                         # segundos para cada um sair sozinho; depois, SIGKILL


def espera_sair(procs, segundos=None):
    """Espera os processos derrubados saírem de fato; quem passou do prazo leva SIGKILL (no Windows o taskkill /F já é à
    força). O SIGTERM não é na hora, e o lançador que sobe logo depois (o Atualizar: --parar e já sobe de novo) achava o
    simu velho ainda na porta e o adotava ("já estava no ar"), a página nova dava "Address already in use" e o Xvfb novo
    "Server is already active" (a trava do velho, ainda vivo): a janela abria com erro e o Gecko não subia (10/12, 0.7.7-rc4).
    O poll() de um Popen também recolhe o filho (um zumbi pareceria vivo para sempre)."""
    procs = list(procs)
    todos_sairam = lambda: all(p.poll() is not None for p in procs)   # noqa: E731
    if espera(todos_sairam, ESPERA_SAIR if segundos is None else segundos) or WIN:
        return todos_sairam()
    for p in procs:
        if p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (OSError, ProcessLookupError):
                try:
                    os.kill(p.pid, signal.SIGKILL)
                except (OSError, ProcessLookupError):
                    pass
    return espera(todos_sairam, 5)


def apaga_pedido(pedido):
    """Apaga o pedido de parar (lancador.parar). No Windows, quem o escreveu (ou o antivírus, que abre todo arquivo novo)
    pode ainda estar com ele aberto, e apagar dá "em uso por outro processo": o lançador caía aqui, antes de desligar os
    servidores, e o MaiSim ficava no ar sem ninguém para pará-lo. Tenta por 2 s e segue."""
    for _ in range(20):
        try:
            pedido.unlink(missing_ok=True)
            return
        except OSError:
            time.sleep(0.1)


def do_registro(est):
    """O lancador.json de agora ({} se não der para ler). No Windows, lido com novas tentativas: no instante em que o lançador o
    troca (grava), abri-lo dá "Permission denied", e o MaiSim no ar parecia não existir."""
    try:
        return json.loads(arquivos.de_novo(est.read_text))
    except (OSError, ValueError):
        return {}


def forcando(est):
    """Um --parar --forcar no meio do trabalho (lancador.forcando, com o pid dele)? O que ele ainda vai derrubar está no ar: um
    lançador que subisse agora acharia as portas ocupadas, daria a página, o scope e o simulador por prontos e ficaria sem eles.
    Um arquivo de mais de 2 min é de um que caiu no meio (o pid já pode ser de outro programa)."""
    arq = est.with_name("lancador.forcando")
    try:
        return time.time() - arq.stat().st_mtime < 120 and vivo(int(arq.read_text()))
    except (OSError, ValueError):
        return False


def espera_forcado(est):
    if forcando(est):
        fala("um --parar --forcar está terminando; espero e abro em seguida", "a --parar --forcar is finishing; waiting to start")
        espera(lambda: not forcando(est), 60)


def recente(est, segundos=120):
    """O lancador.json é de agora há pouco? O de antes de o computador reiniciar traz um pid que hoje pode ser de outro programa."""
    try:
        return abs(time.time() - est.stat().st_mtime) < segundos
    except OSError:
        return False


def desligando(est, anterior):
    """O lançador anterior ainda está desligando, com a página dele já fora do ar? Só se aquele pid ainda for dele: o número pode ter
    passado a outro programa, e o MaiSim esperaria por ele à toa (sem dar para ler a linha de comando, vale o registro)."""
    return bool(anterior.get("parando")) and recente(est) and "lancador" in (linha_de_comando(anterior["lancador"]) or "lancador")


def vez_de_subir(est, segundos=240):
    """A vez de subir o MaiSim: um lançador por vez, do começo até a página dele estar no ar. O ícone clicado duas vezes subia dois
    (os dois não viam nenhum no ar, ou esperavam juntos o anterior sair), e o --parar só achava um. O segundo espera aqui; depois,
    acha o MaiSim no ar e só abre a janela. A trava é do sistema: some com quem a tem, se ele cair. Devolve o arquivo trancado
    (fechar entrega a vez), ou None onde não dá para trancar ou se a espera passar do prazo: sobe assim mesmo, como antes."""
    try:
        arq = open(est.with_name("lancador.vez"), "a")   # noqa: SIM115
    except OSError:
        return None
    fim, disse = time.monotonic() + segundos, False
    while True:
        try:
            if WIN:
                import msvcrt
                arq.seek(0)
                msvcrt.locking(arq.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(arq, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return arq
        except (BlockingIOError, PermissionError):       # é de outro (no Windows, o "acesso negado")
            if time.monotonic() > fim:
                break
            if not disse:
                fala("outro lançador já está abrindo o MaiSim; espero por ele", "another launcher is already opening MaiSim; waiting for it")
                disse = True
            time.sleep(0.3)
        except (OSError, ImportError):                   # um disco que não tranca
            break
    arq.close()
    return None


def main():
    ap = argparse.ArgumentParser(description=t("MaiSim: sobe, abre e para (Linux e Windows).", "MaiSim: start, open and stop (Linux and Windows)."))
    ap.add_argument("--produto", action="store_true", help=t("o perfil da versão \"só usar\" (config/produto.env)", "the \"just use it\" profile (config/produto.env)"))
    ap.add_argument("--abrir", action="store_true", help=t("abre o navegador como app quando estiver pronto", "opens the browser as an app when ready"))
    ap.add_argument("--parar", action="store_true", help=t("para um lançador que está no ar", "stops a running launcher"))
    ap.add_argument("--sem-gecko", action="store_true", help=t("sem o Gecko (só a página, o scope e o simulador)", "without Gecko (only the page, scope and simulator)"))
    ap.add_argument("--forcar", action="store_true", help=t("com --parar: derruba o Gecko mesmo com circuito sem salvar", "with --parar: stops Gecko even with an unsaved circuit"))
    a = ap.parse_args()
    if a.produto:
        os.environ["MAISIM_PERFIL"] = "produto"
        prepara_loja()
    import ler_config
    try:
        ler_config.aplica()
    except (ValueError, FileNotFoundError) as e:     # a porta da config pessoal que não serve, um perfil que falta
        arq = os.environ.get("MAISIM_CONFIG_PESSOAL") or (ler_config.arquivo_pessoal() if a.produto else ler_config.RAIZ / ".env")
        avisa(f"O MaiSim não abriu: {e}.\nAcerte em {arq} (MAISIM_PORTA=8100, por exemplo) e abra de novo.",
              f"MaiSim did not start: {e}.\nFix it in {arq} (MAISIM_PORTA=8100, for instance) and open it again.")
        return 1
    migra_cache_antigo()
    if a.parar:
        est = Path(os.environ["MAISIM_CACHE"]) / "lancador.json"
        try:
            e = json.loads(arquivos.de_novo(est.read_text))   # (no Windows, com novas tentativas: do_registro)
        except (OSError, ValueError):
            fala("nenhum lançador no ar", "no launcher running"); return 0
        pedido = est.with_name("lancador.parar")
        # um lancador.json de antes (o computador desligado sem fechar o MaiSim) traz números de processo que hoje podem ser de
        # outros programas: só sai o que ainda é do MaiSim, pela linha de comando
        linhas = linhas_de_comando([e.get("lancador"), *e.get("processos", {}).values()])
        no_posto = do_maisim(e.get("lancador"), "lancador", True, linhas)
        if no_posto and not a.forcar:                    # o lançador no ar: ele mesmo derruba (e pergunta do Gecko)
            pedido.write_text("parar")                    # o pedido que ele confere a cada segundo (no Windows não há SIGTERM)
            if espera(lambda: not vivo(e["lancador"]), 60):
                return 0
            fala("o lançador não respondeu; tente --parar --forcar", "the launcher did not respond; try --parar --forcar")
            return 1
        # o lançador já saiu (ou --forcar): o que ficou no ar dele (o Gecko que ficou por um circuito sem salvar)
        if a.forcar:                                     # quem for abrir espera este terminar (o ícone clicado de novo)
            try:
                est.with_name("lancador.forcando").write_text(str(os.getpid()))
            except OSError:
                pass
        if a.forcar and no_posto:                        # o lançador primeiro, e só ele (os filhos, abaixo): vivo, a vigia dele
            if WIN:                                      # via o Gecko derrubado como caído e subia outro, que ficava solto
                subprocess.run(["taskkill", "/PID", str(e["lancador"]), "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                try:
                    os.kill(e["lancador"], signal.SIGKILL)
                except OSError:                          # saiu sozinho nesse instante: os filhos, abaixo, ainda são deste comando
                    pass
            espera(lambda: not vivo(e["lancador"]), 3)
            agora = do_registro(est)                     # a lista de agora (ele pode ter religado algo há pouco); só se ainda for a
            if agora.get("lancador") == e["lancador"]:   # dele: outro lançador (de outra versão, sem o forcando) já podia ter escrito
                e = agora                                # a sua, sem a página, o scope e o simu deste, que ficavam soltos
        lc = Lancador()
        lc.subiu = {n: Morto(pid) for n, pid in e.get("processos", {}).items() if do_maisim(pid, n, True, linhas)}
        if a.forcar:
            for p in lc.subiu.values():
                termina(p.pid)
            espera_sair(lc.subiu.values())
            lc.subiu = {}
            if do_registro(est).get("lancador") in (None, e.get("lancador")):   # nunca por cima do de um lançador novo
                lc.grava()
            try:
                est.with_name("lancador.forcando").unlink(missing_ok=True)
            except OSError:                              # (no Windows, um antivírus com ele aberto) o pid já não vale: este sai agora
                pass
            fala("parado (forçado)", "stopped (forced)")
        else:
            lc.para()
        return 0
    est = Path(os.environ["MAISIM_CACHE"]) / "lancador.json"
    est.parent.mkdir(parents=True, exist_ok=True)
    vez = vez_de_subir(est)
    espera_forcado(est)                                  # antes de olhar o que está no ar: vai sair
    anterior = do_registro(est)
    lc = Lancador(a.sem_gecko)
    lc.abrir = a.abrir
    if a.abrir and vivo(anterior.get("lancador")) and (no_ar(lc.porta("PAGINA")) or desligando(est, anterior)):
        if not anterior.get("parando") and lc.segura():   # o ícone de novo, com o MaiSim no ar: só a janela
            lc.abre("" if anterior.get("pronto", True) else "abrindo.html")   # ainda subindo o Gecko: a mesma espera da 1ª janela
            return 0
        fala("o MaiSim anterior está desligando; espero e abro de novo", "the previous MaiSim is shutting down; waiting to start again")
        espera(lambda: not vivo(anterior["lancador"]), 90)   # (a página dele sai antes do simulador: sem ela no ar, também)
        espera_forcado(est)                              # um --parar --forcar nesse meio tempo: ele saiu, e os filhos ainda não
        anterior = do_registro(est) or anterior          # o que ele deixou no ar (o Gecko de um circuito sem salvar)
    lc.adota(anterior)
    # um pedido de parar de antes não vale; o que chegar depois do registro (ainda subindo) vale assim que ele estiver no ar. Apagado
    # só no fim da partida, o --parar de quem desistiu no meio se perdia, e o MaiSim ficava no ar
    pedido = lc.estado.with_name("lancador.parar")
    apaga_pedido(pedido)
    lc.grava()
    parar = {"ja": False}

    def fim(*_):
        if not parar["ja"]:
            parar["ja"] = True
            lc.para()
        sys.exit(0)
    signal.signal(signal.SIGINT, fim)
    signal.signal(signal.SIGTERM, fim)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, fim)
    fala(f"subindo o MaiSim (registros em {lc.logs})", f"starting MaiSim (logs in {lc.logs})")
    if not lc.servidores():
        fim()
    if vez:                                              # no ar: quem esperava a vez só abre a janela
        vez.close()
    if a.abrir:
        lc.abre("" if a.sem_gecko else "abrindo.html")   # a janela já abre; a tela inicial vem quando o Gecko estiver no ar
    lc.estado.with_name("lancador.religando").unlink(missing_ok=True)   # a de um lançador que caiu religando
    if not a.sem_gecko:
        lc.vigiar = lc.gecko()                           # a vigia só depois de subir (sem o jar, ela não insistiria à toa)
    lc.pronto = True                                     # (também se o Gecko falhou: a tela inicial mostra o erro)
    if a.sem_gecko or lc.vigiar:                         # subiu inteira: a versão de antes de uma atualização pode ir
        confirma_atualizacao()
    lc.grava()
    fala(f"no ar em http://localhost:{lc.porta('PAGINA')}/ — Ctrl+C (ou --parar) derruba o que subiu",
         f"running at http://localhost:{lc.porta('PAGINA')}/ — Ctrl+C (or --parar) stops what it started")
    n = 0
    while True:                                          # o --parar (de outro terminal, ou o atalho "Desligar o MaiSim") pede aqui
        time.sleep(1)
        if pedido.exists():
            apaga_pedido(pedido)                          # (se não der para apagar, para assim mesmo: o pedido já foi visto)
            fim()
        n += 1
        if n % 5 == 0:
            lc.vigia_servidores()                        # a página, o scope ou o simulador caiu: religa
            lc.vigia()                                   # o Gecko ou o motor
        if a.abrir and n % 5 == 0 and lc.sem_janela():   # a janela do MaiSim fechou (e nenhuma outra página dele aberta)
            fala("a janela do MaiSim fechou: desligando", "the MaiSim window was closed: shutting down")
            if not parar["ja"]:
                parar["ja"] = True
                lc.para(t(" (janela fechada)", " (window closed)"))
            return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
