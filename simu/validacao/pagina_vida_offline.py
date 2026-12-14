"""O sinal de vida das páginas (app/pagina.py: sinal_de_vida e vida), sem servidor e sem navegador. É por ele que o lançador
(app/lancador.py --abrir, sem_janela) decide que a janela do MaiSim fechou e desliga o MaiSim.

Marcelo, 14/12: a janela do MaiSim ficou aberta, escondida atrás de outras, e o lançador desligou o MaiSim às 08:17 ("a janela
do MaiSim fechou: desligando"). A página continuou na tela, sem servidor: a janela da conta mostrava "Conectado como …" (o que
ela tinha lido antes) e a lista da nuvem dava "Failed to fetch", e o Tentar de novo também (como todo o resto da página). Com a
janela escondida, o Chrome espaça os relógios da página (medido no PC dele: um sinal por minuto, o pedido é a cada 15 s) e às
vezes a deixa calada por mais tempo. Uma escondida que passava 3 min calada contava como fechada.

Confere:
- uma página à vista que fica calada (o navegador travou, foi fechado à força) sai depois do prazo, como antes;
- uma página escondida, ou congelada, só sai quando avisa que fechou: calada 2 h, continua aberta;
- o aviso de fechar (pagehide → sendBeacon) a tira na hora, e um sinal atrasado dela não a traz de volta;
- de volta à vista, ela volta ao prazo curto."""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "app"))
import pagina  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


AGORA = [1_000_000.0]
pagina.time.time = lambda: AGORA[0]                      # o relógio do teste (o módulo time inteiro, como o pagina.py o usa)


def passa(s):
    AGORA[0] += s


def sinal(pid, s=None, fechou=False):
    q = {"id": [pid]}
    if s:
        q["s"] = [s]
    if fechou:
        q["fechou"] = ["1"]
    pagina.sinal_de_vida(q)


def abertas():
    return pagina.vida()["abas"]


def zera():
    pagina.VIVAS.clear()
    pagina.FECHADAS.clear()
    pagina.VIDA.update(ultimo=None, fechou=None)


# à vista e calada: sai depois do prazo (o navegador fechado à força não avisa)
zera()
sinal("a", "visivel")
passa(30)
ok(abertas() == 1, "à vista, 30 s calada: aberta")
passa(30)
ok(abertas() == 0, "à vista, 60 s calada: fechada (o prazo curto continua)")

# escondida: o Chrome espaça os relógios (1 por minuto medido no Windows, às vezes mais) — calada não é fechada
zera()
sinal("b", "visivel")
passa(5)
sinal("b", "oculta")                                     # o visibilitychange ao esconder
escondeu = AGORA[0]
for minutos in (2, 4, 10, 30, 120):
    AGORA[0] = escondeu + minutos * 60
    ok(abertas() == 1, f"escondida, {minutos} min calada: continua aberta (só sai quando avisa que fechou)")

# congelada: idem
zera()
sinal("c", "congelada")
passa(3 * 3600)
ok(abertas() == 1, "congelada, 3 h calada: aberta")

# o aviso de fechar a tira na hora, escondida ou não; um sinal atrasado dela não a reabre
zera()
sinal("d", "oculta")
passa(600)
sinal("d", fechou=True)
ok(abertas() == 0, "escondida que avisou que fechou: fechada na hora")
sinal("d", "oculta")
ok(abertas() == 0, "e o sinal atrasado dela não a traz de volta")

# de volta à vista: o prazo volta a ser o curto
zera()
sinal("e", "oculta")
passa(900)
sinal("e", "visivel")
passa(60)
ok(abertas() == 0, "escondida que voltou à vista e ficou 60 s calada: fechada (o prazo curto de novo)")

print("\n" + ("tudo OK" if not falhas else f"{falhas} FALHA(S)"))
sys.exit(1 if falhas else 0)
