"""O MaiSim dentro do pacote da Microsoft Store (MSIX: pacote/windows/msix.py), sem Windows e sem servidor: um os com
name = "nt" e uma pasta de pacote de mentira. O pacote num Windows de verdade: pacote/windows/fumaca_msix.py.
- a família do pacote só com o AppxManifest.xml e o nome de pasta que o Windows dá; fora dele (o instalador .exe), tudo igual;
- a config, o cache e o login das IAs na pasta do pacote, pelo caminho de verdade (os processos filhos rodam fora dele);
- a primeira abertura sem assistente: uma porta livre e a pasta dos circuitos de quem tinha o instalador; depois, não mexe;
- quem atualiza é a loja: não consulta o GitHub, não sobe o laço da procura, e o Atualizar é recusado;
- o manifesto: a versão que a loja aceita (nunca 0.x, o último número 0, sempre crescente) e a identidade do ambiente."""
import os, socket, sys, tempfile, types
import xml.etree.ElementTree as ET
from pathlib import Path
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / p) for p in ("config", "simu", "app", "pacote/windows")]
for k in [k for k in os.environ if k.startswith("MAISIM_")] + ["APPIMAGE", "APPDIR"]:
    os.environ.pop(k, None)
import ler_config  # noqa: E402
import textos  # noqa: E402,F401
import atualizacao as A  # noqa: E402
import lancador  # noqa: E402
import msix  # noqa: E402
falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)

h = Path(tempfile.mkdtemp())
os_win = types.ModuleType("os"); os_win.__dict__.update(os.__dict__); os_win.name = "nt"
os.environ["APPDATA"], os.environ["LOCALAPPDATA"] = str(h / "Roaming"), str(h / "Local")
pacote = h / "WindowsApps" / "MaiSim.Teste_1.8.1.0_x64__abc123def4567"
(pacote / "maisim").mkdir(parents=True)
exe = h / "Local" / "Programs" / "MaiSim"; (exe / "maisim").mkdir(parents=True)
raiz = ler_config.RAIZ
def em(pasta):
    """o ler_config como se o código estivesse em <pasta>/maisim (os .env continuam os do repositório)"""
    ler_config.RAIZ = pasta / "maisim"
    if not (pasta / "maisim" / "config").exists():
        os.symlink(raiz / "config", pasta / "maisim" / "config")

ler_config.os = os_win
try:
    em(pacote)
    ok(ler_config.familia_loja() is None, "a pasta com o nome de um pacote, mas sem o AppxManifest.xml: não é a loja")
    (pacote / "AppxManifest.xml").write_text("<Package/>")
    ok(ler_config.familia_loja() == "MaiSim.Teste_abc123def4567", f"no pacote: a família, sem a versão ({ler_config.familia_loja()})")
    dados = h / "Local" / "Packages" / "MaiSim.Teste_abc123def4567"
    v = ler_config.carrega("produto")
    ok(v["MAISIM_CACHE"] == str(dados / "LocalCache" / "MaiSim") and v["MAISIM_CONFIG_PESSOAL"] == str(dados / "LocalState" / "MaiSim" / "maisim.env")
       and v["MAISIM_CLAUDE_DIR"] == str(dados / "LocalState" / "MaiSim" / "claude"),
       f"no pacote: o cache, a config e o login das IAs na pasta do pacote ({v['MAISIM_CACHE']})")
    em(exe); (exe / "AppxManifest.xml").write_text("<Package/>")
    v = ler_config.carrega("produto")
    ok(ler_config.familia_loja() is None and v["MAISIM_CACHE"] == str(h / "Local" / "MaiSim" / "Cache")
       and v["MAISIM_CONFIG_PESSOAL"] == str(h / "Roaming" / "MaiSim" / "maisim.env"), "no instalador .exe: as pastas de antes")
    lancador.prepara_loja()
    ok(not ler_config.arquivo_pessoal().exists(), "no instalador .exe: o lançador não grava config (quem grava é o assistente)")

    # a primeira abertura do pacote: a 7100 livre; ocupada, a 7200; a pasta dos circuitos do MaiSim do .exe
    em(pacote)
    arq = ler_config.arquivo_pessoal()
    ocupadas = set()
    livre, lancador.porta_livre = lancador.porta_livre, lambda p: p not in ocupadas
    lancador.prepara_loja()
    ok("MAISIM_PORTA=7100\n" in arq.read_text() and "MAISIM_DADOS" not in arq.read_text(), f"a primeira abertura, com tudo livre: a 7100, a pasta padrão ({arq.read_text()!r})")
    arq.unlink(); ocupadas.add(7104)
    do_exe = h / "Roaming" / "MaiSim" / "maisim.env"; do_exe.parent.mkdir(parents=True)
    do_exe.write_text("MAISIM_PORTA=7100\nMAISIM_DADOS=D:\\Simulações\n", encoding="utf-8")
    lancador.prepara_loja()
    v = ler_config.carrega("produto")
    ok(v["MAISIM_PORTA_PAGINA"] == "7200" and v["MAISIM_DADOS"] == "D:\\Simulações", f"com a 7104 ocupada e o MaiSim do .exe: a 7200 e a pasta dele ({v['MAISIM_PORTA_PAGINA']}, {v['MAISIM_DADOS']})")   # a 7200 que o lançador escolhe, não a da instância de teste: fixo de propósito
    arq.write_text("MAISIM_PORTA=8100\n"); lancador.prepara_loja()
    ok(arq.read_text() == "MAISIM_PORTA=8100\n", "da segunda vez em diante, a config fica como está")
    lancador.porta_livre = livre
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); s.listen(); p = s.getsockname()[1]
        ok(not lancador.porta_livre(p), "porta_livre: uma porta em uso não serve")
    ok(lancador.porta_livre(p), "porta_livre: a mesma, já solta, serve")

    # quem atualiza é a loja
    ok(A.tipo_instalacao() == "loja", f"o jeito de instalação: {A.tipo_instalacao()}")
    lidas = []; le, A.le_releases = A.le_releases, lambda: lidas.append(1) or []
    at = A.Atualizacao(h / "d", h / "c"); e = at.verifica()
    n = A.threading.active_count(); at.start()
    ok(not lidas and e["tipo"] == "loja" and e["nova"] is None and not e["sem_rede"] and A.threading.active_count() == n, "não consulta o GitHub nem sobe o laço da procura")
    try:
        at.aplica(); ok(False, "o Atualizar devia ser recusado")
    except ValueError as x:
        ok("Microsoft Store" in str(x), f"o Atualizar é recusado ({x})")
    rel = [{"tag_name": "v9.9.0", "prerelease": False, "assets": [{"name": n} for n in ("MaiSim-Setup-9.9.0.exe", "MaiSim-Setup-9.9.0.exe.sha256")]}]
    ok(A.escolhe(rel, "estavel", "0.8.1", "loja") is None and A.escolhe(rel, "estavel", "0.8.1", "windows"), "nenhuma release do GitHub é escolhida para o da loja (para o .exe, sim)")
    A.le_releases = le
finally:
    ler_config.os, ler_config.RAIZ = os, raiz
ok(ler_config.familia_loja() is None and A.tipo_instalacao() != "loja", "fora do Windows: nunca é a loja")

seq = [msix.versao_msix(v) for v in ("0.8.1-rc1", "0.8.2", "0.10.0", "1.0.0", "1.0.1")]
nums = [tuple(map(int, v.split("."))) for v in seq]
ok(seq[0] == "1.8.1.0" and nums == sorted(set(nums)) and all(x[0] > 0 and x[3] == 0 for x in nums), f"a versão do pacote: {' < '.join(seq)}")
os.environ["MAISIM_MSIX_EDITOR"], os.environ["MAISIM_MSIX_EDITOR_NOME"] = "CN=0A1B2C3D-0000-1111-2222-333344445555", "Fulano & Cia"
m = ET.fromstring(msix.manifesto("0.8.1").encode())
F, U10 = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}", "{http://schemas.microsoft.com/appx/manifest/uap/windows10/10}"
i, app = m.find(F + "Identity"), m.find(f"{F}Applications/{F}Application")
ok(i.get("Publisher") == os.environ["MAISIM_MSIX_EDITOR"] and i.get("Version") == "1.8.1.0" and m.find(f"{F}Properties/{F}PublisherDisplayName").text == "Fulano & Cia",
   f"o manifesto com a identidade do ambiente (a do Partner Center): {i.attrib}")
ok(app.get(U10 + "Parameters").split()[:2] == ["-m", "lancador"] and app.get("Id") == "MaiSim", f"o manifesto abre o lançador: {app.get('Executable')} {app.get(U10 + 'Parameters')}")
print("OK" if not falhas else f"FALHA: {falhas}")
sys.exit(1 if falhas else 0)
