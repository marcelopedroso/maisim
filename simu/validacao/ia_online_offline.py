"""Offline: as IAs no MaiSim online (MAISIM_ONLINE=1, posto pela imagem da plataforma), sem servidor no ar.
  o Claude Code vem na imagem: nada de instalador (o botão some) e nada de se atualizar sozinho nem de telemetria (a máquina
  só sai para a internet pelo proxy, que só deixa passar as IAs); o proxy (HTTPS_PROXY/NO_PROXY) chega ao filho, no online e
  no desktop (uma rede de empresa); a DeepSeek segue com a chave dela; o Cursor não aparece no online; e fora do online
  continua tudo como antes (o instalador, o Cursor, sem as variáveis do online)."""
import importlib, os, sys, tempfile
from pathlib import Path
P = Path(__file__).resolve().parents[1]                        # simu/
sys.path.insert(0, str(P))
falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)

T = Path(tempfile.mkdtemp(prefix="maisim-ia-online-"))
for k in ("MAISIM_CLAUDE_BIN", "MAISIM_INSTALA_CLAUDE_CMD", "MAISIM_INSTALA_CURSOR_CMD", "MAISIM_IA_TESTE", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)
os.environ.update(MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                  HTTPS_PROXY="http://127.0.0.1:3128", NO_PROXY="localhost,127.0.0.1")
import ia.base as base  # noqa: E402
import ia as ias  # noqa: E402


def recarrega(online):
    if online:
        os.environ["MAISIM_ONLINE"] = "1"
    else:
        os.environ.pop("MAISIM_ONLINE", None)
    importlib.reload(base)
    for m in ("ia.claude", "ia.deepseek", "ia.cursor"):
        importlib.reload(sys.modules[m])
    return importlib.reload(ias)


# ---- o MaiSim online
r = recarrega(True).registro()
ok(base.ONLINE, "MAISIM_ONLINE=1: o modo online")
ok(set(r) == {"claude", "deepseek"}, f"online: só o Claude e a DeepSeek (o Cursor fica no desktop) ({sorted(r)})")
ok(r["claude"].comando_instala() is None and r["deepseek"].comando_instala() is None,
   "online: nada de instalador (o Claude Code vem na imagem; a máquina não baixa nada)")
amb = r["claude"].ambiente()
ok(amb.get("DISABLE_AUTOUPDATER") == "1" and amb.get("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC") == "1",
   "online: o Claude Code não se atualiza sozinho nem manda telemetria")
ok(amb.get("HTTPS_PROXY") == "http://127.0.0.1:3128" and amb.get("NO_PROXY") == "localhost,127.0.0.1",
   "online: o proxy da máquina chega ao claude")
ok(amb.get("CLAUDE_CONFIG_DIR") == str(Path(T / "claude").resolve()) and "ANTHROPIC_API_KEY" not in amb,
   "online: a pasta de configuração do MaiSim e nenhuma chave de fora")
ad = r["deepseek"].ambiente()
ok(ad.get("ANTHROPIC_BASE_URL") == sys.modules["ia.deepseek"].URL_BASE and ad.get("HTTPS_PROXY") and ad.get("DISABLE_AUTOUPDATER") == "1",
   "online: a DeepSeek pela API dela, pelo proxy, sem atualização")
os.environ["MAISIM_INSTALA_CLAUDE_CMD"] = "echo teste"
ok(r["claude"].comando_instala() == ["echo", "teste"], "online: o instalador de mentira dos testes ainda vale")
del os.environ["MAISIM_INSTALA_CLAUDE_CMD"]

# ---- o link manual do login, nos dois formatos do CLI (o online só tem esse link)
import ia.claude as ic  # noqa: E402
antigo = "Opening browser to sign in…\nIf the browser didn't open, visit: https://claude.ai/oauth/authorize?code=true&x=1\nPaste code here if prompted > "
novo = "Opening browser to sign in…\nIf the browser didn't open, visit:\nhttps://claude.ai/oauth/authorize?z-QT-abc\nPaste code here if prompted > "
ok(ic.URL_MANUAL.search(antigo).group(1) == "https://claude.ai/oauth/authorize?code=true&x=1", "login: o link manual na mesma linha (CLI 2.1.273)")
m = ic.URL_MANUAL.search(novo)
ok(m and m.group(1) == "https://claude.ai/oauth/authorize?z-QT-abc", "login: o link manual na linha de baixo (CLI 2.1.332)")

# ---- o desktop: como antes, e o proxy de quem usa também chega
r = recarrega(False).registro()
ok(not base.ONLINE and "cursor" in r, "desktop: o Cursor continua")
amb = r["claude"].ambiente()
ok("DISABLE_AUTOUPDATER" not in amb and "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC" not in amb, "desktop: sem as variáveis do online")
ok(amb.get("HTTPS_PROXY") == "http://127.0.0.1:3128", "desktop: o proxy de quem usa (rede de empresa) chega ao claude")
if os.name != "nt":
    ok(r["claude"].comando_instala() is not None and r["cursor"].comando_instala() is not None, "desktop: o instalador oficial continua")

# ---- os textos que aparecem também no online (no celular) não falam "deste computador", e a linha da chave quebra
import re as _re
js = (P / "static" / "textos_claude.js").read_text(encoding="utf-8")
for k in ("ia.chave_nota", "ia.deepseek_intro", "ia.deslogado_html", "ia.outra_deslogado_html", "cc.sem_conta", "cc.t_testar"):
    m = _re.search(r'"' + _re.escape(k) + r'":\s*\{(.*?)\},\n', js, _re.S)
    ok(m and not _re.search(r"computador|this computer", m.group(1), _re.I), f"texto neutro (vale no online): {k}")
html = (P / "static" / "index.html").read_text(encoding="utf-8")
ok(_re.search(r"label\.cla-cod\s*\{[^}]*flex-wrap:\s*wrap", html) is not None, "a linha da chave quebra numa tela estreita (o botão não sai da janela)")

print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHA(S)'}")
sys.exit(1 if falhas else 0)
