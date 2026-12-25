"""A trava da tela virtual que sobrou (Marcelo, 18/11: depois do Atualizar, o Xvfb antigo tinha morrido sem apagar
/tmp/.X71-lock; o novo recusou e o Gecko ficou "sem o motor do editor"). app/lancador.py limpa_trava_x, numa pasta
temporária (nunca o /tmp de verdade):
- o dono da trava morreu: apaga a trava e o socket velho;
- o dono é um zumbi (morreu, o pai não recolheu — o caso de 18/11): apaga;
- o dono está vivo: não mexe;
- sem trava, ou ilegível: nada.
E o mesmo trecho do gecko/sobe.sh (o modo programador, as instâncias de teste), com set -euo pipefail: sem trava ele tem
que seguir (20/11: o cat da trava que não existe derrubava o script calado, e o Gecko não subia).
Os registros (gecko.log, motor.log) ficam vazios antes de o programa novo subir, nos dois roteiros que esperam o "pronto" neles:
quem os limpava era o programa novo, em segundo plano, e com a máquina cheia a espera achava o "pronto" do anterior (22/12). A
espera do motor, rodada de verdade com um programa que só abre o registro 0,3 s depois."""
import os, subprocess, sys, tempfile, time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "app"))
import lancador  # noqa: E402

falhas = 0
def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


with tempfile.TemporaryDirectory() as base:
    b = Path(base); (b / ".X11-unix").mkdir()
    def poe(pid):
        (b / ".X71-lock").write_text(f"{pid:>10}\n"); (b / ".X11-unix" / "X71").write_text("")
    p = subprocess.Popen(["true"]); p.wait()            # um pid que já morreu (e foi recolhido)
    poe(p.pid)
    ok(lancador.limpa_trava_x(":71", base) and not (b / ".X71-lock").exists() and not (b / ".X11-unix" / "X71").exists(),
       "o dono morreu: a trava e o socket velho saem")
    z = subprocess.Popen(["true"]); time.sleep(0.5)     # sem o wait: um zumbi
    poe(z.pid)
    ok(lancador.limpa_trava_x(":71", base) and not (b / ".X71-lock").exists(), "o dono é um zumbi (o caso de 18/11): a trava sai")
    z.wait()
    poe(os.getpid())
    ok(not lancador.limpa_trava_x(":71", base) and (b / ".X71-lock").exists(), "o dono está vivo: não mexe")
    (b / ".X71-lock").unlink()
    ok(not lancador.limpa_trava_x(":71", base), "sem trava: nada")
    (b / ".X71-lock").write_text("lixo")
    ok(not lancador.limpa_trava_x(":71.0", base) and (b / ".X71-lock").exists(), "trava ilegível (e a tela com .0): não mexe")

# o trecho do gecko/sobe.sh, do DONO= até o fi, rodado com as opções do script e o /tmp trocado pela pasta temporária
linhas = (R / "gecko" / "sobe.sh").read_text().splitlines()
i = next(k for k, l in enumerate(linhas) if "DONO=" in l); j = next(k for k in range(i, len(linhas)) if linhas[k].strip() == "fi")
def roda_sh(base):
    sh = "set -euo pipefail\nTELA=:71\n" + "\n".join(linhas[i:j + 1]).replace("/tmp/", base + "/") + "\necho seguiu\n"
    r = subprocess.run(["bash", "-c", sh], capture_output=True, text=True)
    return r.returncode == 0 and "seguiu" in r.stdout
with tempfile.TemporaryDirectory() as base:
    b = Path(base); (b / ".X11-unix").mkdir()
    ok(roda_sh(base), "gecko/sobe.sh sem trava: segue (não sai calado)")
    p = subprocess.Popen(["true"]); p.wait()
    (b / ".X71-lock").write_text(f"{p.pid:>10}\n"); (b / ".X11-unix" / "X71").write_text("")
    ok(roda_sh(base) and not (b / ".X71-lock").exists(), "gecko/sobe.sh, o dono morreu: apaga a trava e segue")
    (b / ".X71-lock").write_text(f"{os.getpid():>10}\n")
    ok(roda_sh(base) and (b / ".X71-lock").exists(), "gecko/sobe.sh, o dono vivo: não mexe e segue")

# os registros da partida anterior: o trecho da limpeza e o da subida e espera do motor, com o programa novo demorando a abrir o
# registro (o que a máquina cheia faz); "nao" = desistiu ou deu por pronto um motor que ainda não subiu
def espera_motor(arq, var):
    ls = (R / arq).read_text().splitlines()
    limpa = [l for l in ls if l.startswith(": > ") and "motor.log" in l]
    k = next(n for n, l in enumerate(ls) if "nohup java $MAISIM_JAVA_MOTOR" in l)
    laco = next(l.strip() for l in ls[k:] if l.strip().startswith("for _ in") and "ouvindo" in l)
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "motor.log").write_text("ouvindo (o de antes)\n"); (Path(d) / "gecko.log").write_text("")
        novo = f'( sleep 0.3; echo "ouvindo (o novo)" > "{d}/motor.log" ) &'
        sh = "\n".join([f"{var}={d}", *limpa, novo, laco, f'cat "{d}/motor.log"; wait'])
        return subprocess.run(["bash", "-c", sh], capture_output=True, text=True, timeout=30).stdout.strip()
for arq, var in (("gecko/sobe.sh", "C"), ("simu/validacao/reinicia_gecko_teste.sh", "T")):
    r = espera_motor(arq, var); ok(r == "ouvindo (o novo)", f"{arq}: a espera é pelo motor novo, não pelo registro do anterior ({r})")
    t = (R / arq).read_text()
    ok(all(0 <= t.find(f': > "${var}/{n}.log"') < t.find(f'> "${var}/{n}.log" 2>&1') for n in ("gecko", "motor")), f"{arq}: os dois registros vazios antes de subir")

print(f"\nlancador_trava_x_offline: {falhas} falha(s)")
sys.exit(1 if falhas else 0)
