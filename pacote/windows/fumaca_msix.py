"""O teste de fumaça do pacote MSIX (o formato da Microsoft Store), num Windows de verdade (o CI: o job "msix" do
pacotes.yml, só no "test only"). O mesmo roteiro do instalador (pacote/windows/fumaca.py) até onde o MSIX tem o mesmo passo:
  1. assina o pacote com um certificado de teste feito na hora (na loja, quem assina é a Microsoft) e instala;
  2. abre o MaiSim como o menu Iniciar abre (o app do pacote, sem argumentos nem variáveis nossas), com o Edge, e espera ele
     ficar pronto; confere a porta e a pasta que o lançador escolheu (aqui não há assistente), que nada foi parar na cópia
     particular do AppData, e mostra quais processos têm a identidade do pacote;
  3. a janela de atualização: quem atualiza é a loja (nada de procurar no GitHub, e o Atualizar é recusado);
  4. o buck, o PDF, o controle em C e todos os exemplos (pacote/fumaca_api.py) e, com MAISIM_FUMACA_TELAS=1, as telas;
  5. nada escrito na pasta do programa;
  6. instala uma versão maior com o MaiSim aberto (só mostra o que o Windows responde); fecha a janela e espera o MaiSim
     desligar sozinho; instala a maior de novo, já fechado, e confere que a config ficou e que ele abre;
  7. desinstala e confere que os circuitos ficaram em Documentos e que a pasta do pacote saiu.
Não confere o que só a loja faz: a certificação, a assinatura da Microsoft e a atualização automática.
Só num Windows descartável: grava um certificado de teste nos confiáveis da máquina (precisa de administrador).
uso: python pacote\\windows\\fumaca_msix.py <pasta do pacote> <saída.msix>"""
import ctypes
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import msix  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
LOGS = Path("fumaca-logs").resolve()
CERTIFICADO = "MaiSim-teste.cer"
for s in (sys.stdout, sys.stderr):
    s.reconfigure(encoding="utf-8", errors="replace")


def fala(msg):
    print(f"fumaça: {msg}", flush=True)


def ps(comando, erro_ok=False, prazo=600):
    """O PowerShell do Windows (5.1): o módulo Appx não carrega direito no 7."""
    comando = "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; " + comando
    amb = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}   # (o do pwsh 7 esconde os módulos do 5.1)
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", comando], capture_output=True,
                       encoding="utf-8", errors="replace", timeout=prazo, env=amb)
    if r.returncode != 0 and not erro_ok:
        falhou(f"o PowerShell falhou: {comando[-200:]}\n{r.stderr[-2000:]}")
    return r


FAMILIA = None


def pasta_dados():
    return Path(os.environ["LOCALAPPDATA"]) / "Packages" / (FAMILIA or "?")


def falhou(msg):
    fala(f"FALHOU — {msg}")
    LOGS.mkdir(exist_ok=True)
    if FAMILIA:
        for a in [*sorted((pasta_dados() / "LocalCache" / "MaiSim").glob("logs/*.log")), pasta_dados() / "LocalCache" / "MaiSim" / "lancador.json",
                  pasta_dados() / "LocalState" / "MaiSim" / "maisim.env"]:
            try:
                print(f"--- {a}\n" + "\n".join(a.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]), flush=True)
                shutil.copy(a, LOGS / a.name)
            except OSError:
                pass
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Get-AppxLog -ErrorAction SilentlyContinue | Select-Object -First 40 | Format-List TimeCreated, Message"],
                           capture_output=True, encoding="utf-8", errors="replace")
        (LOGS / "appx.log").write_text(r.stdout, encoding="utf-8")
    sys.exit(1)


def no_ar(porta):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", porta)) == 0


def espera(cond, segundos, passo=1):
    fim = time.time() + segundos
    while time.time() < fim:
        if cond():
            return True
        time.sleep(passo)
    return bool(cond())


def le_json(arq):
    try:
        return json.loads(Path(arq).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def assina(arq, editor):
    """Um certificado de teste com o nome do editor do manifesto (o Windows exige o mesmo), confiado só nesta máquina."""
    cer = LOGS.parent / CERTIFICADO
    if not cer.exists():
        ps("$c = New-SelfSignedCertificate -Type Custom -Subject '" + editor + "' -KeyUsage DigitalSignature -FriendlyName 'MaiSim MSIX test' "
           "-CertStoreLocation 'Cert:\\CurrentUser\\My' -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}'); "
           f"Export-Certificate -Cert $c -FilePath '{cer}' | Out-Null; "
           f"Import-Certificate -FilePath '{cer}' -CertStoreLocation 'Cert:\\LocalMachine\\TrustedPeople' | Out-Null")
    digital = ps(f"(New-Object Security.Cryptography.X509Certificates.X509Certificate2 '{cer}').Thumbprint").stdout.strip()
    msix.roda(msix.sdk("signtool.exe"), "sign", "/fd", "SHA256", "/sha1", digital, arq)


def pacote_instalado(nome):
    r = ps(f"Get-AppxPackage -Name '{nome}' | Select-Object PackageFamilyName, PackageFullName, InstallLocation, Version, SignatureKind | ConvertTo-Json")
    return json.loads(r.stdout) if r.stdout.strip() else None


ABRE = """
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
[ComImport, Guid("2e941141-7f97-4756-ba1d-9decde894a3d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IApplicationActivationManager {
  void ActivateApplication([MarshalAs(UnmanagedType.LPWStr)] string id, [MarshalAs(UnmanagedType.LPWStr)] string args, int options, out uint pid);
}
[ComImport, Guid("45BA127D-10A8-46EA-8AB7-56EA9078943C")] class ApplicationActivationManager {}
public static class Abre { public static uint App(string id) { uint pid;
  ((IApplicationActivationManager)new ApplicationActivationManager()).ActivateApplication(id, null, 0, out pid); return pid; } }
'@
[Abre]::App('%s')
"""


def identidade(pid):
    """A família do pacote de um processo; "" se roda fora de um pacote; None se já saiu."""
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return None
    try:
        n = ctypes.c_uint32(256)
        b = ctypes.create_unicode_buffer(256)
        return b.value if k.GetPackageFamilyName(ctypes.c_void_p(h), ctypes.byref(n), b) == 0 else ""
    finally:
        k.CloseHandle(ctypes.c_void_p(h))


def abre():
    """Abre o app como o menu Iniciar e espera o MaiSim pronto (o Gecko e o motor no ar). Devolve o lancador.json."""
    t0 = time.time()
    est = pasta_dados() / "LocalCache" / "MaiSim" / "lancador.json"
    est.unlink(missing_ok=True)
    pid = ps(ABRE % f"{FAMILIA}!MaiSim").stdout.strip()
    fala(f"aberto pelo menu Iniciar (processo {pid})")
    if not espera(lambda: le_json(est).get("pronto") or identidade(pid) is None, 360, 2) or not le_json(est).get("pronto"):
        falhou(f"o MaiSim do pacote não ficou pronto em {time.time() - t0:.0f} s (o processo {pid}: {'saiu' if identidade(pid) is None else 'no ar'}; "
               f"o lancador.json em {est}: {est.exists()})")
    fala(f"pronto em {time.time() - t0:.0f} s")
    return le_json(est)


def config():
    arq = pasta_dados() / "LocalState" / "MaiSim" / "maisim.env"
    txt = arq.read_text(encoding="utf-8") if arq.exists() else ""
    m = re.search(r"^MAISIM_PORTA=(\d+)\s*$", txt, re.M)
    if not m:
        falhou(f"o lançador não gravou a porta em {arq}: {txt!r}")
    return txt, int(m.group(1))


def pede(porta, rota, corpo=None):
    b = f"http://127.0.0.1:{porta}"
    q = urllib.request.Request(b + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json", "X-MaiSim": "1", "Origin": b})
    try:
        with urllib.request.urlopen(q, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def desligou(porta, segundos):
    return espera(lambda: not any(no_ar(p) for p in range(porta, porta + 7)), segundos)


def main():
    global FAMILIA
    pacote, saida = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    LOGS.mkdir(exist_ok=True)
    texto = (pacote / "AppxManifest.xml").read_text(encoding="utf-8")
    nome, editor, versao = (re.search(rf'<Identity[^>]*\b{k}="([^"]+)"', texto).group(1) for k in ("Name", "Publisher", "Version"))
    fala(f"Windows {sys.getwindowsversion().major}.{sys.getwindowsversion().build}; {nome} {versao} ({editor})")

    # 1. o pacote e um de versão maior (a atualização), assinados com o certificado de teste
    a, b, c, _ = versao.split(".")
    maior = f"{a}.{b}.{int(c) + 1}.0"
    saida2 = LOGS.parent / "maior" / saida.name
    msix.empacota(pacote, saida)
    try:
        (pacote / "AppxManifest.xml").write_text(texto.replace(f'Version="{versao}"', f'Version="{maior}"', 1), encoding="utf-8")
        msix.empacota(pacote, saida2)
    finally:
        (pacote / "AppxManifest.xml").write_text(texto, encoding="utf-8")
    for arq in (saida, saida2):
        assina(arq, editor)
    t0 = time.time()
    ps(f"Add-AppxPackage -Path '{saida}'")
    p = pacote_instalado(nome)
    if not p:
        falhou("instalou sem erro, mas o Windows não lista o pacote")
    FAMILIA, programa = p["PackageFamilyName"], Path(p["InstallLocation"])
    fala(f"instalou em {time.time() - t0:.0f} s em {programa} (família {FAMILIA}, versão {p['Version']})")
    antes = {x.relative_to(programa) for x in programa.rglob("*")}
    if Path("jre/legal/java.base/LICENSE") not in antes:
        falhou(f"falta a licença do Java em {programa / 'jre' / 'legal'}")

    # 2. abre como o menu Iniciar
    est = abre()
    txt, porta = config()
    if not all(no_ar(x) for x in range(porta, porta + 3)):
        falhou(f"pronto, mas a página, o simulador ou o scope não responde a partir da {porta}")
    fala(f"no ar em http://localhost:{porta}/, com a config em {pasta_dados() / 'LocalState' / 'MaiSim'}")
    ids = {n: identidade(pid) for n, pid in {"lançador": est["lancador"], **est.get("processos", {})}.items()}
    fala("processos com a identidade do pacote: " + ", ".join(f"{n} {'sim' if i == FAMILIA else 'não' if i == '' else i}" for n, i in ids.items()))
    if ids["lançador"] != FAMILIA:
        falhou(f"o lançador não roda como o app do pacote ({ids['lançador']!r}): não foi o pacote que abriu")
    r = ps("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -like '*--app=http://localhost:" + str(porta)
           + "/*' } | Select-Object -First 1 -ExpandProperty ProcessId", erro_ok=True).stdout.strip()
    if r.isdigit() and identidade(r):
        falhou("o Edge abriu dentro do pacote: gravaria o perfil da pessoa na cópia particular do AppData")
    fala(f"o Edge: {'aberto, fora do pacote' if r.isdigit() else 'não achei a janela do MaiSim (o Edge pode ter passado para outro processo)'}")

    # 3. a atualização é da loja
    cod, e = pede(porta, "/maisim/simu/atualizacao/verificar", {})
    if cod != 200 or e.get("tipo") != "loja" or e.get("nova"):
        falhou(f"a janela de atualização não sabe que é da loja: {cod} {e}")
    cod, e = pede(porta, "/maisim/simu/atualizacao/aplicar", {})
    if cod < 400 and not e.get("erro"):
        falhou(f"o Atualizar do MaiSim devia ser recusado no pacote da loja: {cod} {e}")
    fala(f"a atualização é da loja (tipo loja; o Atualizar recusado: {e.get('erro')})")

    # 4. o mesmo roteiro do instalador
    if subprocess.run([sys.executable, "-X", "utf8", str(RAIZ / "pacote" / "fumaca_api.py"), str(porta), str(RAIZ)]).returncode != 0:
        falhou("o roteiro da API")
    telas = "não rodaram (sem MAISIM_FUMACA_TELAS)"
    if os.environ.get("MAISIM_FUMACA_TELAS") == "1":
        node = shutil.which("node") or falhou("MAISIM_FUMACA_TELAS pede as telas, e não há node nesta máquina")
        if subprocess.run([node, str(RAIZ / "pacote" / "fumaca_tela.js"), str(porta)]).returncode != 0:
            falhou("as telas")
        telas = "passaram"

    # 5. o que ficou onde não devia: a pasta do programa, o AppData comum e a cópia particular dele
    novos = {x.relative_to(programa) for x in programa.rglob("*")} - antes
    fora = [str(x) for x in (Path(os.environ[v]) / "MaiSim" for v in ("LOCALAPPDATA", "APPDATA")) if x.exists()]
    copiados = [str(x) for d in ("Local", "Roaming") for x in (pasta_dados() / "LocalCache" / d).rglob("*") if x.is_file()]
    if novos or fora or any("maisim" in x.lower().split("localcache", 1)[1] for x in copiados):
        falhou(f"arquivos fora do lugar: no programa {sorted(map(str, novos))[:10]}; no AppData {fora}; na cópia particular {copiados[:10]}")
    fala(f"nada escrito na pasta do programa nem no AppData comum; na cópia particular do pacote: {len(copiados)} arquivos {copiados[:5]}")

    # 6. a atualização com o MaiSim aberto (só para saber) e a janela fechada
    r = ps(f"Add-AppxPackage -Path '{saida2}'", erro_ok=True)
    recusa = re.search(r"0x[0-9A-Fa-f]{8}", r.stderr)
    fala(f"instalar a {maior} com o MaiSim aberto: {'aceito' if r.returncode == 0 else 'recusado ' + (recusa.group(0) if recusa else r.stderr[-300:])}")
    vida = pede(porta, "/maisim/vivo/ultimo")[1] if no_ar(porta) else {}
    if vida.get("abas"):
        ps("Get-Process msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | ForEach-Object { $_.CloseMainWindow() | Out-Null }")
        if not desligou(porta, 120):
            falhou("fechei a janela do Edge, e o MaiSim não desligou em 2 min")
        fala("fechar a janela desligou o MaiSim")
    elif no_ar(porta):
        fala(f"a página não deu sinal de vida neste Windows ({vida}): fechar a janela NÃO foi conferido; paro pelo pedido do --parar")
        (pasta_dados() / "LocalCache" / "MaiSim" / "lancador.parar").write_text("parar")
        if not desligou(porta, 90):
            falhou("o MaiSim não parou com o pedido do --parar")
    if pacote_instalado(nome)["Version"] != maior:       # (aceito com o MaiSim aberto: já está)
        ps(f"Add-AppxPackage -Path '{saida2}'")
    p = pacote_instalado(nome)
    if p["PackageFamilyName"] != FAMILIA or p["Version"] != maior or config()[0] != txt:
        falhou(f"a atualização para a {maior} não ficou certa: {p}; a config {config()[0]!r}, antes {txt!r}")
    abre()
    if config()[1] != porta or not no_ar(porta):
        falhou(f"depois de atualizar, o MaiSim não voltou na porta {porta}")
    fala(f"atualizou para a {maior}: a mesma config, e abriu")
    (pasta_dados() / "LocalCache" / "MaiSim" / "lancador.parar").write_text("parar")
    if not desligou(porta, 90):
        falhou("depois de atualizar, o MaiSim não parou com o pedido do --parar")

    # 7. desinstalar: os circuitos ficam
    dados = Path.home() / "Documents" / "MaiSim"
    n = sum(1 for x in dados.rglob("*") if x.is_file())
    ps(f"Get-AppxPackage -Name '{nome}' | Remove-AppxPackage")
    if pacote_instalado(nome) or not espera(lambda: not (pasta_dados() / "LocalState").exists(), 60):
        falhou(f"desinstalou, mas sobrou o pacote ou a pasta {pasta_dados()}")
    if not n or sum(1 for x in dados.rglob("*") if x.is_file()) != n:
        falhou(f"desinstalar mexeu em {dados} (havia {n} arquivos)")
    fala(f"desinstalou: a pasta do pacote saiu, e os {n} arquivos de {dados} ficaram")
    fala(f"ok — o MSIX instalou, abriu pelo menu Iniciar, rodou o roteiro do instalador, as telas {telas}, atualizou e desinstalou")


if __name__ == "__main__":
    if os.name != "nt" or len(sys.argv) != 3:
        sys.exit(__doc__)
    main()
