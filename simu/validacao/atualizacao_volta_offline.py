"""A volta sozinha da atualização na pasta do .tar.gz (o celular), sem servidor e sem rede: o AppRun de verdade (o de
pacote/linux/monta.sh) numa pasta de mentira, com o Python dela trocado por um script que só diz que rodou.

Depois de uma troca, a pasta de antes (.maisim-app.antigo) fica até a nova subir com o Gecko e o motor (o lançador a apaga:
confirma_atualizacao); cada partida da nova sem isso conta uma tentativa (.maisim-app.tentativas); na terceira, o AppRun
volta para a de antes e deixa a versão que falhou em .maisim-app.voltou, que a janela da atualização mostra uma vez. O
--parar não conta nem volta. Uma extração interrompida (.maisim-app.novo) é apagada na partida. A troca zera a contagem.
No Windows não há o AppRun (é o do Linux e do celular): só as partes em Python."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "config"), str(R / "simu"), str(R / "app")]
for k in [k for k in os.environ if k.startswith("MAISIM_")] + ["APPIMAGE", "APPDIR"]:
    os.environ.pop(k, None)
import lingua  # noqa: E402
import textos  # noqa: E402,F401
import atualizacao as A  # noqa: E402
falhas = 0


def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)


def apprun():
    """O AppRun que o monta.sh escreve no pacote (o texto entre <<'RUN' e RUN)."""
    s = (R / "pacote/linux/monta.sh").read_text(encoding="utf-8")
    ini = s.index("cat > \"$A/AppRun\" <<'RUN'\n") + len("cat > \"$A/AppRun\" <<'RUN'\n")
    return s[ini:s.index("\nRUN\n", ini) + 1]


def pasta(raiz, versao, run):
    """Uma pasta do programa de mentira: o AppRun dado, o fala.sh, a VERSION e um "python3" que diz a versão que rodou."""
    p = raiz / "maisim-app"
    (p / "maisim" / "config").mkdir(parents=True)
    shutil.copy(R / "config/fala.sh", p / "maisim/config/fala.sh")
    (p / "maisim" / "VERSION").write_text(versao + "\n")
    (p / "python" / "bin").mkdir(parents=True)
    py = p / "python/bin/python3"
    py.write_text(f"#!/bin/sh\necho rodou {versao}\n"); py.chmod(0o755)
    (p / "AppRun").write_text(run); (p / "AppRun").chmod(0o755)
    return p


def roda(app, *args):
    falsos = app.parent / "falsos"
    falsos.mkdir(exist_ok=True)
    (falsos / "dpkg").write_text("#!/bin/sh\nexit 0\n"); (falsos / "dpkg").chmod(0o755)   # o sistema já tem o que o MaiSim pede
    env = {"PATH": f"{falsos}:/usr/bin:/bin", "HOME": str(app.parent), "LANG": "C.UTF-8", "MAISIM_NAVEGADOR": "nenhum"}
    r = subprocess.run(["bash", str(app / "AppRun"), *args], capture_output=True, text=True, env=env, timeout=60)
    return r.stdout + r.stderr


if os.name != "nt":
    run = apprun()
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        velha = d / "velha"; velha.mkdir(); pasta(velha, "1.0.0", run)
        app = pasta(d, "2.0.0", run)                       # a nova, já no lugar; a de antes em .maisim-app.antigo
        shutil.move(str(velha / "maisim-app"), str(d / ".maisim-app.antigo"))
        ant, tent, volt, novo = (d / f".maisim-app.{x}" for x in ("antigo", "tentativas", "voltou", "novo"))
        novo.mkdir(); (novo / "pela-metade").write_text("x")

        s = roda(app, "--parar")
        ok(ant.is_dir() and not tent.exists() and novo.exists() and "rodou 2.0.0" in s,
           "o --parar (o do Atualizar, antes de ligar a nova): não conta, não volta, não apaga nada")
        s = roda(app)
        ok("rodou 2.0.0" in s and tent.read_text().strip() == "1" and ant.is_dir() and not novo.exists(),
           f"1ª partida da nova: roda, conta 1, guarda a de antes; a extração pela metade apagada ({s.strip()!r})")
        s = roda(app)
        ok("rodou 2.0.0" in s and tent.read_text().strip() == "2" and ant.is_dir(), "2ª partida sem subir inteira: roda e conta 2")
        s = roda(app)
        ok("rodou 1.0.0" in s and (app / "maisim/VERSION").read_text().strip() == "1.0.0" and not ant.exists()
           and not tent.exists() and volt.read_text().strip() == "2.0.0" and not (d / ".maisim-app.falhou").exists(),
           f"3ª partida: volta sozinha para a 1.0.0, avisa a 2.0.0 em .voltou, nada sobra ({s.strip()!r})")
        s = roda(app)
        ok("rodou 1.0.0" in s and not tent.exists(), "depois de voltar: a de antes roda normal, sem contar")

        # a de antes sem o AppRun não serve para voltar: some, e a nova roda sem contar
        (d / ".maisim-app.antigo").mkdir(); s = roda(app)
        ok("rodou 1.0.0" in s and not ant.exists() and not tent.exists(), "uma pasta de antes sem o AppRun: apagada, sem contagem")

        # o lançador: subiu inteira (o Gecko e o motor) → a de antes e a contagem vão; fora da pasta (MAISIM_PACOTE), nada
        import lancador  # noqa: E402
        ant.mkdir(); tent.write_text("1")
        lancador.confirma_atualizacao(app)
        ok(ant.is_dir() and tent.exists(), "fora da pasta do .tar.gz (sem MAISIM_PACOTE=pasta): o lançador não apaga nada")
        os.environ["MAISIM_PACOTE"] = "pasta"
        lancador.confirma_atualizacao(app)
        os.environ.pop("MAISIM_PACOTE")
        ok(not ant.exists() and not tent.exists(), "a pasta do .tar.gz, subiu inteira: o lançador apaga a de antes e a contagem")

# a troca zera a contagem (uma partida antiga não conta contra a versão nova)
import io, tarfile  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    d = Path(d); app = d / "maisim-app"; (app / "maisim").mkdir(parents=True)
    (app / "AppRun").write_text("velho"); (app / "maisim" / "VERSION").write_text("1.0.0"); (d / ".maisim-app.tentativas").write_text("2")
    tgz = d / "bom.tar.gz"
    with tarfile.open(tgz, "w:gz") as t:
        for nome, txt in {"maisim-app/AppRun": "#!/bin/bash\n", "maisim-app/maisim/VERSION": "2.0.0"}.items():
            i = tarfile.TarInfo(nome); i.size = len(txt.encode()); i.mode = 0o755; t.addfile(i, io.BytesIO(txt.encode()))
    A.troca_pasta(tgz, app)
    ok((app / "maisim/VERSION").read_text() == "2.0.0" and (d / ".maisim-app.antigo/AppRun").read_text() == "velho"
       and not (d / ".maisim-app.tentativas").exists(), "a troca: a nova no lugar, a de antes guardada, a contagem zerada")

    # a versão que voltou mostra o aviso uma vez (a janela da atualização, a fase "erro"), nos dois idiomas
    (d / ".maisim-app.voltou").write_text("2.0.0\n")
    at = A.Atualizacao.__new__(A.Atualizacao); at.aplicando = None
    tipo = A.tipo_instalacao; A.tipo_instalacao = lambda: "pasta"
    try:
        with lingua.com("en"):
            at._voltou(app)
        en = (at.aplicando or {}).get("erro", "")
        (d / ".maisim-app.voltou").write_text("2.0.0\n"); at.aplicando = None
        with lingua.com("pt"):
            at._voltou(app)
        pt = (at.aplicando or {}).get("erro", "")
        depois = A.Atualizacao.__new__(A.Atualizacao); depois.aplicando = None; depois._voltou(app)
    finally:
        A.tipo_instalacao = tipo
    ok(at.aplicando["fase"] == "erro" and "2.0.0" in en and "went back" in en and "voltou sozinho" in pt
       and not (d / ".maisim-app.voltou").exists() and depois.aplicando is None,
       f"o aviso da volta, uma vez: {pt!r}")

print("TUDO OK" if not falhas else f"{falhas} FALHA(S)")
sys.exit(1 if falhas else 0)
