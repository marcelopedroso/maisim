"""O pacote MSIX do MaiSim (o formato da Microsoft Store), feito da mesma pasta do programa que o instalador .exe leva
(pacote/windows/monta.sh: pacote/.build/win): o Python, o Java, o TinyCC e o MaiSim são os mesmos arquivos. Por enquanto é
um pacote de teste: nada aqui o envia para a loja nem o põe numa Release. Em dois passos:
  monta     junta o programa, o AppxManifest.xml e os ícones numa pasta (em qualquer sistema; precisa do Pillow)
  empacota  faz o .msix dessa pasta com o makepri e o makeappx do Windows SDK (no Windows; no CI, já vem no runner)
O .msix sai sem assinatura: a loja assina com o certificado da Microsoft; para instalar fora dela, o teste
(pacote/windows/fumaca_msix.py) assina com um certificado de teste.

O programa abre com pythonw.exe -m lancador --produto --abrir: a loja abre com a pasta de trabalho do Windows, e o -m acha o
app/lancador.py pelo python311._pth, sem um caminho. É um programa de confiança total (runFullTrust), como o do instalador:
sobe os servidores em 127.0.0.1 e abre o navegador. O que muda no MaiSim: config/ler_config.py (familia_loja).

A identidade (o nome, o editor "CN=…" e o nome do editor) é a que o Partner Center dá ao reservar o nome; sem ela, uma de
teste: MAISIM_MSIX_NOME, MAISIM_MSIX_EDITOR, MAISIM_MSIX_EDITOR_NOME.
uso: python3 pacote/windows/msix.py monta <pacote/.build/win> <pasta do pacote>
     python  pacote/windows/msix.py empacota <pasta do pacote> <saída.msix>"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import quoteattr, escape

RAIZ = Path(__file__).resolve().parents[2]
FUNDO = "transparent"
# os ícones do manifesto: nome → o lado em px a 100 % (cada um sai também a 200 %, para telas de alta densidade)
ICONES = {"StoreLogo": 50, "Square44x44Logo": 44, "Square150x150Logo": 150}
TAMANHOS = (16, 24, 32, 48, 256)     # o ícone da barra de tarefas e do menu Iniciar, sem a placa colorida atrás

MANIFESTO = """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:uap10="http://schemas.microsoft.com/appx/manifest/uap/windows10/10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap uap10 rescap">
  <Identity Name={nome} Publisher={editor} Version="{versao}" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>MaiSim</DisplayName>
    <PublisherDisplayName>{editor_nome}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
    <Resource Language="pt-br" />
  </Resources>
  <Applications>
    <Application Id="MaiSim" Executable="python\\pythonw.exe" uap10:RuntimeBehavior="packagedClassicApp"
                 uap10:TrustLevel="mediumIL" uap10:Parameters="-m lancador --produto --abrir">
      <uap:VisualElements DisplayName="MaiSim" Description="Circuit simulator / Simulador de circuitos"
                          BackgroundColor="{fundo}" Square150x150Logo="Assets\\Square150x150Logo.png"
                          Square44x44Logo="Assets\\Square44x44Logo.png" />
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""


def versao_msix(v):
    """A versão do pacote: a loja quer quatro números, o primeiro nunca 0 e o último sempre 0 (é dela). O MaiSim ainda é
    0.x: o primeiro número vai com 1 a mais (0.8.1 → 1.8.1.0; a 1.0.0 será 2.0.0.0, maior que todas as 0.x)."""
    m = re.match(r"(\d+)\.(\d+)\.(\d+)", v)
    if not m:
        raise ValueError(f"VERSION {v!r}: esperava X.Y.Z")
    a, b, c = (int(x) for x in m.groups())
    return f"{a + 1}.{b}.{c}.0"


def manifesto(versao, nome=None, editor=None, editor_nome=None):
    return MANIFESTO.format(nome=quoteattr(nome or os.environ.get("MAISIM_MSIX_NOME") or "MaiSim.Teste"),
                            editor=quoteattr(editor or os.environ.get("MAISIM_MSIX_EDITOR") or "CN=MaiSim Teste"),
                            editor_nome=escape(editor_nome or os.environ.get("MAISIM_MSIX_EDITOR_NOME") or "MaiSim (teste)"),
                            versao=versao_msix(versao), fundo=FUNDO)


def icones(pasta):
    from PIL import Image
    pasta.mkdir(parents=True, exist_ok=True)
    logo = Image.open(RAIZ / "app" / "public" / "marca" / "maisim-app-512.png").convert("RGBA")
    for nome, lado in ICONES.items():
        for escala in (100, 200):
            px = lado * escala // 100
            logo.resize((px, px), Image.LANCZOS).save(pasta / f"{nome}.scale-{escala}.png")
    for px in TAMANHOS:
        logo.resize((px, px), Image.LANCZOS).save(pasta / f"Square44x44Logo.targetsize-{px}_altform-unplated.png")


def copia(de, para):
    """Um hard link (a pasta tem milhares de arquivos); em outro disco, uma cópia."""
    try:
        os.link(de, para)
    except OSError:
        shutil.copy2(de, para)


def monta(origem, pacote):
    if not (origem / "MaiSim" / "python" / "pythonw.exe").is_file():
        sys.exit(f"msix: não achei o programa em {origem} (rode antes o pacote/windows/monta.sh)")
    shutil.rmtree(pacote, ignore_errors=True)
    shutil.copytree(origem / "MaiSim", pacote, copy_function=copia)
    copia(origem / "imagens" / "maisim.ico", pacote / "maisim.ico")
    icones(pacote / "Assets")
    versao = (RAIZ / "VERSION").read_text().strip()
    (pacote / "AppxManifest.xml").write_text(manifesto(versao), encoding="utf-8")
    print(f"msix: a pasta do pacote em {pacote} (MaiSim {versao} → {versao_msix(versao)})")


def sdk(programa):
    """Um programa do Windows SDK: o da pasta de MAISIM_SDK ou o mais novo instalado."""
    pasta = os.environ.get("MAISIM_SDK")
    if pasta:
        return str(Path(pasta) / programa)
    kits = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"
    achados = sorted(kits.glob(f"10.*/x64/{programa}"), key=lambda p: [int(x) for x in p.parts[-3].split(".")])
    if not achados:
        sys.exit(f"msix: não achei o {programa} do Windows SDK em {kits}")
    return str(achados[-1])


def roda(*cmd):
    r = subprocess.run([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:                                # (o makepri escreve em UTF-16: sem os zeros, dá para ler)
        sys.exit(f"msix: {Path(cmd[0]).name} saiu com o código {r.returncode}\n{r.stdout.replace(bytes(1), b'').decode('utf-8', 'replace')[-3000:]}")


def empacota(pacote, saida):
    # o resources.pri diz ao Windows qual arquivo é cada ícone em cada tamanho. O makepri lista tudo o que há na pasta: vai
    # só com os ícones e o manifesto, e não com os milhares de arquivos do programa
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "p").mkdir()
        shutil.copytree(pacote / "Assets", t / "p" / "Assets")
        shutil.copy(pacote / "AppxManifest.xml", t / "p")
        roda(sdk("makepri.exe"), "createconfig", "/cf", t / "pri.xml", "/dq", "en-US", "/pv", "10.0.0", "/o")
        cfg = (t / "pri.xml").read_text(encoding="utf-8-sig")
        # sem o <packaging>: ele separaria os ícones de 200 % num pacote de recursos à parte
        (t / "pri.xml").write_text(re.sub(r"<packaging>.*?</packaging>", "", cfg, flags=re.S), encoding="utf-8")
        roda(sdk("makepri.exe"), "new", "/pr", t / "p", "/cf", t / "pri.xml", "/mn", t / "p" / "AppxManifest.xml",
             "/of", t / "resources.pri", "/o")
        shutil.copy(t / "resources.pri", pacote / "resources.pri")
    saida.parent.mkdir(parents=True, exist_ok=True)
    roda(sdk("makeappx.exe"), "pack", "/d", pacote, "/p", saida, "/o")   # confere também o manifesto e os ícones citados nele
    print(f"msix: {saida} ({saida.stat().st_size >> 20} MB), sem assinatura")


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 4 or sys.argv[1] not in ("monta", "empacota"):
        sys.exit(__doc__)
    (monta if sys.argv[1] == "monta" else empacota)(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
