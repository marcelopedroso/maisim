"""O ambiente do simulador de teste (a porta 7201 do perfil de teste), para os testes que leem as pastas dele
(MAISIM_CLAUDE_DIR, MAISIM_SALVOS…). No Linux, o do próprio processo (/proc/<pid>/environ: o que ele recebeu de fato);
fora do Linux (o Windows, onde não há /proc nem ss), o perfil de teste (config/teste.env), que é o que o lançador deu a
ele (MAISIM_PERFIL=teste).

As portas, os endereços e as pastas da instância de teste, para os testes, saem daqui (PERFIL, PORTA_*, *_URL, PASTA_*):
do perfil de teste, lido como o sobe_teste.sh e o ci.sh o leem. Com um config/teste.env trocado (outras portas, outra
pasta), os testes vão à instância daquele perfil, e não à 7200–7206 de outra sessão."""
import os, re, shutil, subprocess, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def perfil():
    """O perfil de teste (config/teste.env por cima do config/padrao.env), sem os MAISIM_* do ambiente de quem chama: o
    sobe_teste.sh, o ci.sh e o ci.py --sobe também os tiram antes de subir a instância."""
    sys.path.insert(0, str(RAIZ / "config"))
    try:
        import ler_config
    finally:
        sys.path.remove(str(RAIZ / "config"))       # o sys.path do teste fica como ele o pôs
    fora = {k: os.environ.pop(k) for k in [k for k in os.environ if k.startswith("MAISIM_")]}
    try:
        return ler_config.carrega("teste")
    finally:
        os.environ.update(fora)


PERFIL = perfil()
PORTA_PAGINA, PORTA_SIMU, PORTA_SCOPE, PORTA_GECKO, PORTA_MOTOR, PORTA_PAGINA_ISOLADA, PORTA_SCOPE_ISOLADO = (
    int(PERFIL[f"MAISIM_PORTA_{n}"]) for n in ("PAGINA", "SIMU", "SCOPE", "GECKO", "MOTOR", "PAGINA_ISOLADA", "SCOPE_ISOLADO"))
PAGINA_URL, SIMU_URL, SCOPE_URL = (f"http://127.0.0.1:{p}" for p in (PORTA_PAGINA, PORTA_SIMU, PORTA_SCOPE))   # sem a "/" do fim
PASTA_DADOS, PASTA_SALVOS, PASTA_BIBLIOTECA, PASTA_RODADAS, PASTA_SIMU_CACHE = (
    Path(PERFIL[f"MAISIM_{n}"]) for n in ("DADOS", "SALVOS", "BIBLIOTECA", "RODADAS", "SIMU_CACHE"))

# As instâncias à parte: os testes que sobem um MaiSim inteiro pelo lançador (app/lancador.py --abrir), fora da instância
# de teste, cada um com as suas sete portas (página, simu, scope, Gecko, motor, tela, VNC) e a sua tela virtual. O bloco k
# começa 10·k portas depois da página do perfil, e a tela é a do perfil com o k no fim: no perfil de teste (7200, :72), o
# fecha_pagina_tela na 7220–7226 e na :722, o atualizacao_git_api na 7230–7236 e na :723, o religa_gecko_api na
# 7240–7246 e na :724. O k começa em 2: o bloco 1 cairia na 7210/7211 da instância isolada. Num perfil de outra base
# (7600, :76) os blocos vão junto (7620…, :762…). Antes, as portas eram fixas (7300, 7400 e 7480), e a 7400 com a :74 é a
# do MaiSim de teste do mantenedor: com ele no ar o teste não rodava, e fora do ar o teste tomava as portas e a tela dele.
# O portas_perfil_offline confere a regra.
A_PARTE = {"fecha_pagina_tela": 2, "atualizacao_git_api": 3, "religa_gecko_api": 4}


def a_parte(teste, perfil=None):
    """(porta, tela) da instância à parte do teste (um nome de A_PARTE): a primeira das sete portas e a tela virtual
    (":723"), a partir da página e da tela do perfil de teste (ou do perfil dado)."""
    perfil = perfil or PERFIL
    k = A_PARTE[teste]
    base = int(perfil["MAISIM_PORTA_PAGINA"]) + 10 * k
    tela = f":{int(perfil['MAISIM_TELA_X'].lstrip(':')) * 10 + k}"
    bate = sorted(n for n, v in perfil.items() if n.startswith("MAISIM_PORTA_") and v.isdigit() and base <= int(v) < base + 7)
    if bate:
        raise ValueError(f"a instância à parte do {teste} ({base}–{base + 6}) bate na porta do perfil: {', '.join(bate)}")
    return base, tela


# A instância isolada do scope ao vivo (sobe_fila.sh: a página e o scope nas MAISIM_PORTA_*_ISOLAD* do perfil) guarda os
# registros dela em fila/, dentro da pasta da instância de teste (MAISIM_DADOS), ao lado do bateria/ do ci.sh: dois perfis
# (7200 em ~/.cache/maisim_teste, 7600 em ~/.cache/maisim_teste_76) nunca caem na mesma pasta, e o desce_teste.sh a apaga
# com o resto. Antes era ~/.cache/maisim_fila_teste, a mesma em todo perfil. O portas_perfil_offline confere a regra.
def pasta_fila(perfil=None):
    """A pasta dos registros da instância isolada (sobe_fila.sh), no perfil de teste (ou no perfil dado)."""
    return Path((perfil or PERFIL)["MAISIM_DADOS"]) / "fila"


# O desce_teste.sh apaga a pasta do perfil em uso (MAISIM_DADOS, com o bateria/ e a fila/) só se ela for, escrita assim,
# ~/.cache/maisim_teste ou ~/.cache/maisim_teste_<letras e números> (a de outro perfil: ~/.cache/maisim_teste_76), logo
# abaixo da $HOME/.cache, e não for um atalho. O caminho não é resolvido, é comparado como está: o vazio, um "..", a barra
# no fim, uma subpasta, um caminho relativo e qualquer outro nome são recusados, e as pastas do MaiSim de uso
# (~/.cache/maisim, ~/.cache/maisim-run, ~/.local/share/maisim, ~/MaiSim) nunca são apagadas. O portas_perfil_offline
# confere os casos numa pasta pessoal de mentira.
def pasta_de_teste(caminho):
    """A pasta, se o desce_teste.sh pode apagá-la; senão, None."""
    pai, nome = os.path.split(caminho or "")
    ok = (pai == str(Path.home() / ".cache") and re.fullmatch(r"maisim_teste(?:_[A-Za-z0-9]+)?", nome)
          and not os.path.islink(caminho))
    return Path(caminho) if ok else None


def apaga_pasta_de_teste(caminho):
    """Apaga a pasta (o desce_teste.sh, com --apaga-pasta-de-teste), se o pasta_de_teste deixar. True se deixou."""
    p = pasta_de_teste(caminho)
    if p is None:
        return False
    if p.exists():
        shutil.rmtree(p)            # (num atalho, o rmtree se recusa: um atalho posto ali depois da conferência não passa)
    return True


def ambiente(porta=None):
    porta = porta or PORTA_SIMU
    if Path("/proc").is_dir():
        try:
            pid = subprocess.run(f"ss -ltnp | grep ':{porta} ' | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -1", shell=True,
                                 capture_output=True, text=True).stdout.strip()
            if pid:
                return dict(x.split("=", 1) for x in Path(f"/proc/{pid}/environ").read_bytes().decode().split("\0") if "=" in x)
        except OSError:
            pass
    sys.path.insert(0, str(RAIZ / "config"))
    import ler_config
    return ler_config.carrega("teste")


def processos_com(trecho):
    """Os pid (texto) dos processos cuja linha de comando tem o trecho: no Linux pelo /proc; no Windows pelo CIM."""
    out = []
    if Path("/proc").is_dir():
        for d in Path("/proc").iterdir():
            try:
                if d.name.isdigit() and any(trecho.encode() in x for x in (d / "cmdline").read_bytes().split(b"\0")):
                    out.append(d.name)
            except OSError:
                pass
        return out
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }"],
                       capture_output=True, text=True, timeout=60).stdout
    return [l.split("\t", 1)[0] for l in r.splitlines() if "\t" in l and trecho in l.split("\t", 1)[1] and "powershell" not in l.lower()]


if __name__ == "__main__":     # para os testes de tela (node): o ambiente (ou, com --perfil, o perfil; com --a-parte <teste>,
    import json                 # a porta e a tela da instância à parte dele) em JSON; para o sobe_fila.sh, com --pasta-fila,
    a = sys.argv[1:]            # a pasta dos registros da instância isolada, em texto; para o desce_teste.sh, com
    if a[:1] == ["--apaga-pasta-de-teste"]:   # --apaga-pasta-de-teste <pasta>, apaga a pasta se ela é de teste
        c = a[1] if len(a) == 2 else ""
        try:
            sys.exit(0 if apaga_pasta_de_teste(c) else f"não apago {c} (não é uma pasta de teste)")
        except OSError as e:
            sys.exit(f"não consegui apagar {c}: {e}")
    print(pasta_fila() if a == ["--pasta-fila"] else
          json.dumps(PERFIL if a == ["--perfil"] else a_parte(a[1]) if a[:1] == ["--a-parte"] and len(a) == 2
                     else ambiente(int(a[0]) if a else None)))
