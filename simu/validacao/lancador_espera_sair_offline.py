"""O lançador espera o que derrubou sair de fato (Marcelo, 10/12: o Atualizar da 0.7.7-rc4 parou o MaiSim e subiu de novo
logo em seguida; o simu velho ainda estava na porta e foi adotado, a página nova deu "Address already in use" e o Xvfb novo
"Server is already active" — a janela abriu com erro e o Gecko não subiu). app/lancador.py espera_sair e para():
- um processo que demora ~2 s para sair depois do SIGTERM: espera_sair só volta depois que ele saiu;
- um que ignora o SIGTERM: depois do prazo, SIGKILL, e ele sai;
- para() (o --parar do Atualizar) só volta com o simu derrubado fora do ar (sem a espera, voltava com ele vivo);
- nada para esperar: volta na hora."""
import os, signal, socket, subprocess, sys, tempfile, time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "app"))
import lancador  # noqa: E402

falhas = 0
def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def filho(ao_terminar):
    """Um processo numa sessão própria (como o lançador sobe os dele) que, no SIGTERM, faz `ao_terminar`."""
    cod = ("import signal, sys, time\n"
           f"signal.signal(signal.SIGTERM, {ao_terminar})\n"
           "print('pronto', flush=True)\n"
           "time.sleep(120)\n")
    p = subprocess.Popen([sys.executable, "-c", cod], stdout=subprocess.PIPE, text=True, start_new_session=True)
    p.stdout.readline()                                  # o tratador do SIGTERM já está no lugar
    return p


DEMORA = "lambda *a: (time.sleep(2), sys.exit(0))"     # sai, mas 2 s depois do SIGTERM (o simu fechando as conexões)
IGNORA = "signal.SIG_IGN"                              # não sai com SIGTERM

t0 = time.monotonic()
ok(lancador.espera_sair([]) and time.monotonic() - t0 < 0.5, "nada para esperar: volta na hora")

p = filho(DEMORA)
lancador.termina(p.pid)
t0 = time.monotonic()
saiu = lancador.espera_sair([p])
ok(saiu and p.poll() is not None and time.monotonic() - t0 >= 1.5,
   f"demora 2 s para sair: espera_sair volta só depois ({time.monotonic() - t0:.1f} s)")

p = filho(IGNORA)
lancador.termina(p.pid)
t0 = time.monotonic()
saiu = lancador.espera_sair([p], segundos=1)
ok(saiu and p.poll() == -signal.SIGKILL, f"ignora o SIGTERM: depois do prazo, SIGKILL (saída {p.poll()})")
if p.poll() is None:
    os.killpg(p.pid, signal.SIGKILL); p.wait()

# para(): o mesmo caminho do --parar do Atualizar, com o simu numa porta onde ninguém atende (pendente desconhecido)
s = socket.socket(); s.bind(("127.0.0.1", 0)); livre = s.getsockname()[1]; s.close()
with tempfile.TemporaryDirectory() as base:
    lc = lancador.Lancador.__new__(lancador.Lancador)
    lc.cfg = {"MAISIM_PORTA_SIMU": str(livre)}
    lc.estado = Path(base) / "lancador.json"
    lc.abrir, lc.sem_gecko, lc.parando, lc.pronto = True, False, False, True
    simu = filho(DEMORA)
    lc.subiu = {"simu": simu}
    lc.para()
    vivo_depois = simu.poll() is None
    ok(not vivo_depois, "para() só volta com o simu fora do ar (o lançador novo não o adota)")
    if vivo_depois:
        os.killpg(simu.pid, signal.SIGKILL); simu.wait()
    ok(lc.subiu == {} and lc.parando, "para(): nada fica na lista do lançador")

print(f"\nlancador_espera_sair_offline: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
