"""O ambiente do simulador de teste (a porta 7201 do perfil de teste), para os testes que leem as pastas dele
(MAISIM_CLAUDE_DIR, MAISIM_SALVOS…). No Linux, o do próprio processo (/proc/<pid>/environ: o que ele recebeu de fato);
fora do Linux (o Windows, onde não há /proc nem ss), o perfil de teste (config/teste.env), que é o que o lançador deu a
ele (MAISIM_PERFIL=teste).

As portas, os endereços e as pastas da instância de teste, para os testes, saem daqui (PERFIL, PORTA_*, *_URL, PASTA_*):
do perfil de teste, lido como o sobe_teste.sh e o ci.sh o leem. Com um config/teste.env trocado (outras portas, outra
pasta), os testes vão à instância daquele perfil, e não à 7200–7206 de outra sessão."""
import os, subprocess, sys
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


if __name__ == "__main__":                      # para os testes de tela (node): o ambiente (ou, com --perfil, o perfil) em JSON
    import json
    print(json.dumps(PERFIL if sys.argv[1:] == ["--perfil"] else ambiente(int(sys.argv[1]) if len(sys.argv) > 1 else None)))
