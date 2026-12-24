"""O teste de fumaça do instalador do Windows, num Windows de verdade (o CI: o job "windows" do pacotes.yml). O instalador é
montado no Linux (pacote/windows/monta.sh); aqui ele roda onde vai ser usado:
  1. instala o MaiSim-Setup-<versão>.exe em silêncio, como uma instalação nova (a pasta do programa, a porta e a pasta dos
     circuitos padrão) e confere o que ficou: o Python, o Java, o TinyCC, o lançador, o atalho e o maisim.env com a porta;
  2. sobe o MaiSim instalado (o Python, o Java e o Gecko de dentro dele), sem navegador, e espera ele dizer que está no ar;
  3. faz o mesmo que o do Linux (pacote/fumaca_api.py): roda o buck, gera um PDF no Figuras, roda o controle em C e
     abre e roda todos os exemplos; com MAISIM_FUMACA_TELAS=1 (e o Node com o Playwright), passa pelas telas num
     navegador de verdade (pacote/fumaca_tela.js);
  4. para (--parar) e confere as sete portas livres;
  5. atualiza por cima de um maisim.env antigo com acento na pasta dos circuitos (gravado como o instalador de antes
     gravava, na página de código do Windows) e confere que ficou em UTF-8, com a mesma pasta, e que o MaiSim o lê;
  6. a caixa "Procurar versões novas sozinho" nas atualizações: sem mexer, fica a escolha feita no MaiSim; marcada ou
     desmarcada (/PROCURA=0|1), vale já, mesmo quando volta ao valor da instalação anterior.
Não desinstala: o desinstalador pergunta dos circuitos numa caixa de mensagem, que ninguém responde no CI.
Precisa: um Python do sistema (só a biblioteca padrão). Só no Windows. Os registros ficam em fumaca-logs/ (o CI os guarda).
uso: python pacote\\windows\\fumaca.py <o instalador .exe, ou a pasta onde ele está>"""
import glob, json, os, re, shutil, socket, subprocess, sys, time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LOGS = Path("fumaca-logs")
for saida in (sys.stdout, sys.stderr):
    saida.reconfigure(encoding="utf-8", errors="replace")


def fala(msg):
    print(f"fumaça: {msg}", flush=True)


def rabo(arq, n=30):
    try:
        linhas = Path(arq).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return
    print(f"--- {arq}\n" + "\n".join(linhas), flush=True)


def falhou(msg, *arqs):
    fala(f"FALHOU — {msg}")
    cache = Path(os.environ.get("LOCALAPPDATA", "")) / "MaiSim" / "Cache" / "logs"
    for a in [*arqs, *sorted(cache.glob("*.log"))]:
        rabo(a)
        try:
            shutil.copy(a, LOGS / Path(a).name)
        except OSError:
            pass
    sys.exit(1)


def no_ar(porta):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", porta)) == 0


if os.name != "nt":
    sys.exit("fumaça: este teste é do Windows (no Linux: pacote/linux/fumaca.sh)")
LOGS.mkdir(exist_ok=True)
alvo = Path(sys.argv[1])
instalador = alvo if alvo.is_file() else Path((sorted(glob.glob(str(alvo / "MaiSim-Setup-*.exe"))) or [alvo / "MaiSim-Setup-?.exe"])[0])
if not instalador.is_file():
    sys.exit(f"fumaça: não achei o instalador em {alvo}")
programa = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "MaiSim"
config = Path(os.environ["APPDATA"]) / "MaiSim" / "maisim.env"
fala(f"Windows {sys.getwindowsversion().major}.{sys.getwindowsversion().build}, Python {sys.version.split()[0]}; {instalador.name} ({instalador.stat().st_size >> 20} MB)")

# 1. a instalação silenciosa (uma instalação nova: sem maisim.env de antes)
log_inst = LOGS / "instalador.log"


def le_config(log):
    """O maisim.env como o MaiSim o lê (config/ler_config.py: só UTF-8). Em outra codificação o MaiSim não abre."""
    if not config.exists():
        return ""
    b = config.read_bytes()
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError as e:
        falhou(f"o maisim.env não está em UTF-8, e o MaiSim não abriria ({e}): {b!r}", log)


t0 = time.time()
r = subprocess.run([str(instalador), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/LANG=en", f"/LOG={log_inst.resolve()}"], timeout=900)
if r.returncode != 0:
    falhou(f"o instalador saiu com o código {r.returncode}", log_inst)
falta = [p for p in ("python/python.exe", "python/pythonw.exe", "jre/bin/java.exe", "jre/legal/java.base/LICENSE", "maisim/app/lancador.py", "maisim/tcc/tcc.exe",
                     "maisim/gecko/build/gecko-lote.jar", "maisim.ico") if not (programa / p).exists()]
if falta:
    falhou(f"instalou, mas falta em {programa}: {falta}", log_inst)
atalho = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "MaiSim" / "MaiSim.lnk"
txt = le_config(log_inst)
m = re.search(r"^MAISIM_PORTA=(\d+)\s*$", txt, re.M)
if not (m and re.search(r"^MAISIM_DADOS=.+$", txt, re.M)):
    falhou(f"o instalador não gravou a porta e a pasta dos circuitos em {config}: {txt!r}", log_inst)
if not re.search(r"^MAISIM_ATUALIZA_SOZINHO=1\s*$", txt, re.M):   # a caixa da página Privacidade e atualizações: ligada no padrão
    falhou(f"o instalador não gravou a procura de versões novas (ligada) em {config}: {txt!r}", log_inst)
if not atalho.exists():
    falhou(f"o instalador não criou o atalho do menu Iniciar ({atalho})", log_inst)
porta = int(m.group(1))
fala(f"instalou em {time.time() - t0:.0f} s em {programa}; porta {porta}; o atalho e o maisim.env no lugar")

# 2. o MaiSim instalado, sem navegador (o que o atalho roda, com o python.exe no lugar do pythonw.exe para ver a saída)
amb = {k: v for k, v in os.environ.items() if not k.startswith("MAISIM_")}
amb.update(MAISIM_NAVEGADOR="nenhum", PYTHONUNBUFFERED="1")
lanc = [str(programa / "python" / "python.exe"), str(programa / "maisim" / "app" / "lancador.py"), "--produto"]
log_lanc = LOGS / "lancador.log"
t0 = time.time()
with open(log_lanc, "wb") as f:
    proc = subprocess.Popen(lanc, cwd=programa, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=amb,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
subiu = None
while time.time() - t0 < 360 and proc.poll() is None:
    saida = log_lanc.read_text(encoding="utf-8", errors="replace")
    subiu = re.search(r"(?:no ar em|running at) http://localhost:(\d+)/", saida)
    if subiu or re.search(r"Traceback|não ficou pronto|did not get ready", saida):
        break
    time.sleep(2)
if not subiu:
    if proc.poll() is None:
        subprocess.run(lanc + ["--parar", "--forcar"], env=amb, timeout=120)
    falhou(f"o MaiSim instalado não subiu em {time.time() - t0:.0f} s", log_lanc, log_inst)
if int(subiu.group(1)) != porta:
    falhou(f"subiu na porta {subiu.group(1)}, e o instalador gravou a {porta}", log_lanc)
fala(f"o MaiSim instalado subiu em {time.time() - t0:.0f} s (http://localhost:{porta}/)")

# a conexão de um cliente em Python aos servidores do MaiSim (todos escutam só em 127.0.0.1): por "localhost" o Windows
# tenta o ::1 primeiro; a recusa ali custava ~2 s por conexão (o simulador publicava cada rodada no Scope por localhost)
def conecta(host, p):
    t = time.time()
    with socket.create_connection((host, p), timeout=10):
        pass
    return time.time() - t
for nome, p in (("página", porta), ("simulador", porta + 1), ("scope", porta + 2)):
    fala(f"conectar ao {nome}: por localhost {conecta('localhost', p) * 1e3:.0f} ms, por 127.0.0.1 {conecta('127.0.0.1', p) * 1e3:.0f} ms")

# 3. o mesmo que o do Linux: o buck, o PDF do Figuras e o controle em C
ok = subprocess.run([sys.executable, "-X", "utf8", str(RAIZ / "pacote" / "fumaca_api.py"), str(porta), str(RAIZ)]).returncode
# 3b. as telas num navegador de verdade (pacote/fumaca_tela.js; o CI põe o Node e o Playwright e liga MAISIM_FUMACA_TELAS)
telas = "não rodaram (sem MAISIM_FUMACA_TELAS)"
if ok == 0 and os.environ.get("MAISIM_FUMACA_TELAS") == "1":
    node = shutil.which("node")
    if not node:
        falhou("MAISIM_FUMACA_TELAS pede as telas, e não há node nesta máquina", log_lanc)
    ok = subprocess.run([node, str(RAIZ / "pacote" / "fumaca_tela.js"), str(porta)]).returncode
    telas = "passaram" if ok == 0 else "falharam"

# 4. para e confere as sete portas livres
log_parar = LOGS / "parar.log"
with open(log_parar, "wb") as f:
    subprocess.run(lanc + ["--parar"], stdout=f, stderr=subprocess.STDOUT, env=amb, timeout=180)
fim = time.time() + 40
while time.time() < fim and (proc.poll() is None or any(no_ar(p) for p in range(porta, porta + 7))):
    time.sleep(1)
sobra = [p for p in range(porta, porta + 7) if no_ar(p)]
if ok != 0 or sobra or proc.poll() is None:
    if proc.poll() is None:
        subprocess.run(lanc + ["--parar", "--forcar"], env=amb, timeout=120)
    falhou(f"a API: {ok}; portas ainda no ar: {sobra}; o lançador {'ainda no ar' if proc.poll() is None else 'saiu'}", log_lanc, log_parar)

# 5. a atualização por cima de uma config antiga com acento na pasta dos circuitos (C:\Users\João\...): o instalador de
#    antes gravava o maisim.env na página de código do Windows ("mbcs"), que não é UTF-8, e o MaiSim não abria. O de agora
#    lê o antigo e o regrava em UTF-8, com a mesma pasta
pasta = Path(os.environ["USERPROFILE"]) / "Documents" / "Simulações do João"
config.write_bytes(f"# MaiSim: a porta e a pasta dos seus circuitos (o instalador grava; pode editar)\r\nMAISIM_PORTA={porta}\r\n"
                   f"MAISIM_DADOS={pasta}\r\n".encode("mbcs"))
log_atu = LOGS / "instalador-atualiza.log"
try:   # antes de trocar os arquivos, o instalador roda o --parar do MaiSim instalado: se ele não lesse a config antiga,
       # mostraria o erro numa janela, e a atualização em silêncio ficaria esperando alguém clicar
    r = subprocess.run([str(instalador), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/LANG=en", f"/LOG={log_atu.resolve()}"], timeout=300)
except subprocess.TimeoutExpired:
    falhou("a atualização por cima não terminou em 5 min (uma janela esperando resposta?)", log_atu)
if r.returncode != 0:
    falhou(f"a atualização por cima saiu com o código {r.returncode}", log_atu)
txt = le_config(log_atu)
dados = re.search(r"^MAISIM_DADOS=(.*?)\s*$", txt, re.M)
if not (dados and dados.group(1) == str(pasta) and pasta.is_dir()):
    falhou(f"a atualização não manteve a pasta dos circuitos {pasta} (ou não a criou): {txt!r}", log_atu)
if not re.search(r"^MAISIM_ATUALIZA_SOZINHO=1\s*$", txt, re.M):   # a config antiga não tinha a linha: fica o padrão (ligada)
    falhou(f"a atualização por cima de uma config sem a procura de versões novas não a gravou ligada: {txt!r}", log_atu)
# e o MaiSim instalado lê essa config (o mesmo ler_config que o lançador usa ao abrir)
lido = subprocess.run([str(programa / "python" / "python.exe"), "-X", "utf8", "-c",
                       "import sys; sys.path.insert(0, sys.argv[1]); import ler_config; print(ler_config.carrega('produto')['MAISIM_DADOS'])",
                       str(programa / "maisim" / "config")], capture_output=True, encoding="utf-8", errors="replace", env=amb, timeout=60)
if lido.returncode != 0 or lido.stdout.strip() != str(pasta):
    falhou(f"o MaiSim instalado não leu a pasta {pasta} da config: {lido.stdout.strip()!r} {lido.stderr.strip()[-600:]!r}", log_atu)
fala(f"atualizou por cima de uma config antiga com acento ({pasta}): o maisim.env em UTF-8, a mesma pasta, e o MaiSim a lê")

# 6. a caixa "Procurar versões novas sozinho" numa atualização. O MaiSim guarda a escolha no atualizacao.json da pasta dos
#    circuitos (como o json.dumps do simu/atualizacao.py grava: "instalador" é o MAISIM_ATUALIZA_SOZINHO que ele já
#    aplicou). A caixa mostra essa escolha; mudada no instalador, vale já, mesmo quando volta ao valor da instalação
#    anterior: o MaiSim só aplica o MAISIM_ATUALIZA_SOZINHO quando ele muda
escolha = pasta / "atualizacao.json"


def atualiza(nome, *extra):
    log = LOGS / f"instalador-{nome}.log"
    try:
        r = subprocess.run([str(instalador), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-", "/LANG=en", *extra,
                            f"/LOG={log.resolve()}"], timeout=300)
    except subprocess.TimeoutExpired:
        falhou(f"a atualização ({nome}) não terminou em 5 min", log)
    if r.returncode != 0:
        falhou(f"a atualização ({nome}) saiu com o código {r.returncode}", log)
    return log


def procura_do_maisim(log):
    """o que o MaiSim instalado decide ao abrir com a config gravada: o ler_config do lançador e o Atualizacao do simu"""
    r = subprocess.run([str(programa / "python" / "python.exe"), "-X", "utf8", "-c",
                        "import os, sys; sys.path[:0] = sys.argv[1:3]; import ler_config; ler_config.aplica('produto'); "
                        "import atualizacao; print(atualizacao.Atualizacao(os.environ['MAISIM_DADOS'], os.environ['MAISIM_CACHE']).sozinho())",
                        str(programa / "maisim" / "config"), str(programa / "maisim" / "simu")],
                       capture_output=True, encoding="utf-8", errors="replace", env=amb, timeout=60)
    if r.returncode != 0 or r.stdout.strip() not in ("True", "False"):
        falhou(f"o MaiSim instalado não decidiu a procura de versões novas: {r.stdout.strip()!r} {r.stderr.strip()[-600:]!r}", log)
    return r.stdout.strip() == "True"


for nome, extra, antes, depois in (
        # desligou na janela (depois de instalar com a caixa marcada) e atualizou sem mexer: a caixa mostrou desligada
        ("sem-mexer", (), False, False),
        # desligou na janela e, na atualização, marcou a caixa de novo: o mesmo "1" da instalação anterior, e vale
        ("marcou", ("/PROCURA=1",), False, True),
        # o contrário: instalou desmarcada, ligou na janela e desmarcou de novo no instalador
        ("desmarcou", ("/PROCURA=0",), True, False)):
    escolha.write_text(json.dumps({"canal": "teste", "sozinho": antes, "instalador": "0" if antes else "1"}))
    log = atualiza(nome, *extra)
    txt = le_config(log)
    linha = re.search(r"^MAISIM_ATUALIZA_SOZINHO=([01])\s*$", txt, re.M)
    guardada = json.loads(escolha.read_text())
    maisim = procura_do_maisim(log)
    if not (linha and linha.group(1) == ("1" if depois else "0") and guardada.get("sozinho") is depois
            and guardada.get("canal") == "teste" and maisim is depois):
        falhou(f"a caixa da procura ({nome}): esperava {'ligada' if depois else 'desligada'}; o maisim.env "
               f"{linha and linha.group(0)!r}, o atualizacao.json {guardada}, o MaiSim decidiu {maisim}", log)
fala("a caixa da procura de versões novas nas atualizações: sem mexer, fica a escolha do MaiSim; marcada ou desmarcada, vale")
fala(f"ok — instalou, subiu, rodou o buck, gerou o PDF, rodou o controle em C e todos os exemplos, as telas {telas}, parou, "
     "atualizou por cima com acento na pasta e a caixa da procura de versões novas valeu")
