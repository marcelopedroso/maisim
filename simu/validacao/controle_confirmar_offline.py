"""O código de controle de outra pessoa (simu/servidor.py e simu/nuvem_compartilhados.py), sem Gecko e sem servidor no ar.
Um circuito compartilhado (Compartilhados comigo) pode trazer código de controle, e ele roda neste computador: antes de
rodar, o servidor recusa com "confirmar_controle" (o dono e a digital do conteúdo) até a pessoa confirmar ESTE conteúdo.

Confere: um circuito seu com código não pergunta; o compartilhado com código pergunta (o "testar" do painel também), e o
só com os modelos não; a confirmação vale para esta digital, fica no registro do circuito (por conta: outra conta deste PC
pergunta de novo; um MaiSim reaberto, não); o código mudou (uma versão nova), pergunta de novo; o que a pessoa guarda a
partir de um código confirmado é dela (não pergunta), a partir de um não confirmado, não; a confirmação de uma digital
velha não confirma o conteúdo de agora; uma cópia na .lixeira pergunta (e a confirmação fica só na memória); baixar uma
versão nova não apaga as confirmações (o mesmo código não pergunta de novo). A pergunta segue o conteúdo: o "Salvar uma
cópia" nos seus, a cópia do "as duas", o controle de trabalho sem circuito aberto e o código de fora editado continuam
perguntando até a confirmação; a versão que desce já fica anotada; uma aba velha que guarda o código de fora sobre os
modelos não o confirma; o controle.c modelo (pt ou en) não é código de ninguém."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
RAIZ = P.parent
T = Path(tempfile.mkdtemp(prefix="controle_confirmar_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def entra(email):
    """A conta conectada neste PC, como o Entrar deixa o arquivo."""
    f = T / "dados" / ".nuvem" / "conta.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"chave": f"msk_conta_{email.split('@')[0]}_0123456789abcdef", "email": email, "aparelho": "teste", "plano": "free"}))
    os.chmod(f, 0o600)


def recusa(f):
    """O ErroMotor de confirmar_controle que f() levanta (ou None, se rodou sem perguntar)."""
    try:
        f()
    except srv.ErroMotor as e:
        if e.extra.get("codigo") == "confirmar_controle":
            return e
        print("      (passou da pergunta e parou adiante:", e, ")")   # o testar sem o Gecko: rodaria sem perguntar
    return None


try:
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"))
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)
    import nuvem_compartilhados  # noqa: E402 (o sys.path do servidor)

    entra("bia@exemplo.com")
    CID = "comp_teste_0123456789"
    pasta = srv.COMPARTILHADOS / CID
    pasta.mkdir(parents=True)
    (pasta / "buck.ipes").write_text("")
    est = srv.DADOS / ".nuvem" / "compartilhados.json"
    est.write_text(json.dumps({CID: {"nome": "buck", "dono": "ana@exemplo.com", "papel": "editar", "base": 2, "sha": "x", "conta": "bia@exemplo.com"}}))
    meu = srv.SALVOS / "meu.ipes"
    meu.parent.mkdir(parents=True, exist_ok=True)
    meu.write_text("")
    codigo = "import os\n\ndef passo(t, m, p, e):\n    return {}\n"
    com_codigo = dict(srv.controle_padrao(), ativo=True, codigo=codigo)

    def abre(arq, c):                                    # o que o /editor/abrir deixa: o aberto e o controle de trabalho
        srv.editor["aberto"] = srv.relativo(arq)
        srv.grava_controle(c)

    # ---- os seus circuitos: nada muda
    abre(meu, com_codigo)
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "um circuito seu, com código: roda sem perguntar")
    srv.editor["aberto"] = "exemplos/exemplo_buck.ipes"
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "um exemplo: roda sem perguntar")

    # ---- o compartilhado
    abre(pasta / "buck.ipes", srv.controle_padrao())
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "compartilhado só com os modelos (código de ninguém): não pergunta")
    abre(pasta / "buck.ipes", com_codigo)
    e = recusa(lambda: srv.confere_de_fora(srv.le_controle()))
    d1 = srv.digital_controle(srv.le_controle())
    ok(e is not None and e.extra.get("dono") == "ana@exemplo.com" and e.extra.get("digital") == d1 and len(d1) == 64
       and "ana@exemplo.com" in str(e), f"compartilhado com código: recusa com confirmar_controle, o dono e a digital ({e and e.extra})")
    e = recusa(lambda: srv.testa_controle(1e-6))
    ok(e is not None, "o testar do painel também pergunta (antes de abrir o processo do controle)")
    ok(recusa(lambda: srv.confia_de_fora("0" * 64)) is not None, "confirmar outra digital (o código mudou depois da pergunta): pergunta de novo")
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "a confirmação de uma digital velha não confirma o conteúdo de agora")
    r = srv.confia_de_fora(d1)
    ok(r.get("confiado") and recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, f"confirmado: roda ({r})")
    reg = json.loads(est.read_text())[CID]
    ok(reg.get("confiados") == {"bia@exemplo.com": [d1]}, f"a confirmação fica no registro do circuito, da conta de agora ({reg.get('confiados')})")
    ok(srv.digital_controle(dict(srv.le_controle(), parametros=[{"nome": "k", "valor": 2.0, "unidade": ""}], ativo=False)) == d1,
       "a digital é só do código (os parâmetros e o ligar não mudam a pergunta)")
    outra = nuvem_compartilhados.Compartilhados(srv.COMPARTILHADOS, srv.SALVOS, srv.RODADAS, srv.DADOS, srv.credencial_compartilhados, por_conta=True)
    ok(outra.confiado(outra.origem(pasta / "buck.ipes"), d1), "um MaiSim reaberto (o estado do disco): continua confirmado")

    # ---- outra conta no mesmo PC
    entra("cai@exemplo.com")
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "outra conta deste PC: pergunta de novo (a cópia não é dela)")
    entra("bia@exemplo.com")
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "de volta à conta que confirmou: roda")

    # ---- uma versão nova (o código mudou): pergunta de novo
    abre(pasta / "buck.ipes", dict(com_codigo, codigo=codigo + "# v3\n"))
    e = recusa(lambda: srv.confere_de_fora(srv.le_controle()))
    ok(e is not None and e.extra["digital"] != d1, "o código mudou (versão nova): outra digital, pergunta de novo")
    abre(pasta / "buck.ipes", dict(com_codigo, arquivos={"aux.py": "x = 1\n"}))
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "um módulo novo também muda a digital")
    abre(pasta / "buck.ipes", dict(com_codigo, c=dict(srv.controle_padrao()["c"], arquivos={"controle.c": "int x;\n"})))
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "o código em C também entra na digital")

    # ---- o que a pessoa guarda pela página
    abre(pasta / "buck.ipes", com_codigo)                   # d1, confirmado
    antes = srv.le_controle()
    depois = dict(antes, codigo=codigo + "x = 2\n")
    srv.grava_controle(depois)
    srv.segue_confianca(antes, depois)
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "editou o código confirmado e guardou: é seu, roda sem perguntar")
    abre(pasta / "buck.ipes", dict(com_codigo, codigo=codigo + "# de fora\n"))   # não confirmado
    antes = srv.le_controle()
    depois = dict(antes, codigo=antes["codigo"] + "y = 3\n")
    srv.grava_controle(depois)
    srv.segue_confianca(antes, depois)
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "editou o código de outra pessoa sem confirmar: continua perguntando")
    abre(pasta / "buck.ipes", srv.controle_padrao())
    antes = srv.le_controle()
    depois = dict(antes, codigo="def passo(t, m, p, e):\n    return {'meu': 1}\n")
    srv.grava_controle(depois)
    srv.segue_confianca(antes, depois)
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "escreveu o código num compartilhado que só tinha os modelos: é seu")

    # ---- uma cópia na .lixeira (sem registro): pergunta; a confirmação fica na memória
    lixo = srv.COMPARTILHADOS / ".lixeira" / f"{CID}_20261213-120000"
    lixo.mkdir(parents=True)
    (lixo / "buck.ipes").write_text("")
    abre(lixo / "buck.ipes", com_codigo)
    e = recusa(lambda: srv.confere_de_fora(srv.le_controle()))
    ok(e is not None, f"uma cópia na .lixeira: pergunta ({e and e.extra.get('dono')})")
    srv.confia_de_fora(e.extra["digital"] if e else "")
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "confirmada: roda (só na memória)")
    ok(not outra.confiado(outra.origem(lixo / "buck.ipes"), d1), "e não fica no disco")

    # ---- baixar uma versão nova não apaga as confirmações (o mesmo código não pergunta de novo)
    class V:
        conta = "bia@exemplo.com"

        def pede(self, *a, **k):                         # o .msd da versão nova (o instala é de mentira)
            return b""
    import msd  # noqa: E402
    instala = msd.instala
    msd.instala = lambda *a, **k: None
    try:
        e_ = json.loads(est.read_text())
        srv.COMP._baixa(V(), CID, {"versao": 3}, e_, {"nome": "buck", "dono": "ana@exemplo.com", "papel": "editar", "conta": "bia@exemplo.com"})
    finally:
        msd.instala = instala
    reg = json.loads(est.read_text())[CID]
    ok(reg.get("base") == 3 and d1 in (reg.get("confiados") or {}).get("bia@exemplo.com", []),
       "baixar a versão nova guarda as confirmações (o código igual não pergunta de novo)")

    # ---- a pergunta segue o conteúdo, não a pasta
    def abre_arquivo(arq, c=None):                       # como o /editor/abrir: o controle de ao lado do arquivo
        if c is not None:
            srv.arquivo_controle(arq).write_text(json.dumps(c))
        srv.editor["aberto"] = srv.relativo(arq)
        srv.carrega_controle_de(arq)

    def salva_como(dest):                                # o que o /editor/salvar (Salvar como, "Salvar uma cópia") faz com o controle
        dest.write_text("")
        srv.editor["aberto"] = srv.relativo(dest)
        srv.salva_controle_junto(dest)

    de_ana = dict(com_codigo, codigo=codigo + "# da ana, v4\n")
    abre_arquivo(pasta / "buck.ipes", de_ana)
    d4 = srv.digital_controle(srv.le_controle())
    salva_como(srv.SALVOS / "buck_copia.ipes")
    e = recusa(lambda: srv.confere_de_fora(srv.le_controle()))
    ok(e is not None and e.extra.get("digital") == d4 and e.extra.get("dono") == "ana@exemplo.com",
       f"Salvar uma cópia nos seus (sem confirmar): o código da Ana continua perguntando ({e and e.extra})")
    ok(recusa(lambda: srv.testa_controle(1e-6)) is not None, "e o testar do painel também")
    abre_arquivo(srv.SALVOS / "buck_copia.ipes")
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "reaberta dos seus circuitos: pergunta")
    for k in range(250):                                 # muitas outras versões de fora depois: a desta cópia não sai da lista
        srv.COMP.anota_de_fora(f"{k:064x}", "outra@exemplo.com")
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "depois de 250 outros códigos de fora anotados: ainda pergunta")
    srv.editor["aberto"] = None                          # o Gecko caiu e o servidor desistiu do arquivo (marca_aberto(None))
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "sem circuito aberto, com o código da Ana no controle de trabalho: pergunta")
    srv.editor["aberto"] = srv.relativo(srv.SALVOS / "buck_copia.ipes")
    antes = srv.le_controle()
    depois = dict(antes, codigo=antes["codigo"] + "z = 1\n")
    srv.grava_controle(depois)
    srv.segue_confianca(antes, depois)
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "editou o código da Ana (não confirmado) na cópia: continua perguntando")
    srv.grava_controle(antes)
    r = srv.confia_de_fora(d4)
    ok(r.get("confiado") and recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, f"confirmado na cópia: roda ({r})")
    ok(srv.COMP.de_fora(d4) is None, "e sai das de fora")
    abre_arquivo(meu, dict(com_codigo, codigo=codigo + "# meu\n"))
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "um circuito seu com o seu código: continua sem perguntar")

    de_ana5 = dict(com_codigo, codigo=codigo + "# da ana, v5\n")
    abre_arquivo(pasta / "buck.ipes", de_ana5)
    r = srv.confia_de_fora(srv.digital_controle(srv.le_controle()))
    salva_como(srv.SALVOS / "buck_copia2.ipes")
    ok(r.get("confiado") and recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "confirmado no compartilhado e depois copiado: não pergunta de novo")

    # ---- o que desce já fica de fora (o "as duas" e o .msd exportado sem abrir antes)
    de_ana6 = dict(com_codigo, codigo=codigo + "# da ana, v6\n")
    instala = msd.instala
    msd.instala = lambda *a, **k: srv.arquivo_controle(pasta / "buck.ipes").write_text(json.dumps(de_ana6))
    try:
        e_ = json.loads(est.read_text())
        srv.COMP._baixa(V(), CID, {"versao": 6}, e_, {"nome": "buck", "dono": "ana@exemplo.com", "papel": "editar", "conta": "bia@exemplo.com"})
    finally:
        msd.instala = instala
    d6 = srv.digital_controle(srv.enxuga_controladores(srv.controle_do_arquivo(pasta / "buck.ipes")))
    ok(srv.COMP.de_fora(d6) == "ana@exemplo.com", "a versão que desceu fica anotada como de fora (sem abrir)")
    copia = srv.COMP._copia("buck", srv.COMP._local(CID, "buck"))
    abre_arquivo(copia)
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, f"a cópia do \"as duas\" nos seus ({copia.name}): pergunta")

    # ---- uma aba velha que guarda o código de fora num compartilhado só com os modelos: não fica confirmado
    abre_arquivo(pasta / "buck.ipes", srv.controle_padrao())
    antes = srv.le_controle()
    srv.grava_controle(de_ana6)
    srv.segue_confianca(antes, srv.le_controle())
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "guardar a versão de fora sobre os modelos não a confirma")

    # ---- o controle.c modelo (o botão "controle.c" do painel, nos dois idiomas) não é código de ninguém
    for lg in ("pt", "en"):
        modelo = (P / "controle_c" / ("controle_modelo.en.c" if lg == "en" else "controle_modelo.c")).read_text()
        abre_arquivo(pasta / "buck.ipes", dict(srv.controle_padrao(), c=dict(srv.controle_padrao()["c"], arquivos={"controle.c": modelo})))
        ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, f"só o controle.c modelo ({lg}): não pergunta")

    # ---- um exemplo do MaiSim compartilhado sem mudar o código: no compartilhado pergunta, nas cópias suas do exemplo não
    ex = srv.MODELOS / "exemplo_controle_pi.ipes"
    abre_arquivo(pasta / "buck.ipes", json.loads(srv.arquivo_controle(ex).read_text(encoding="utf-8")))
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is not None, "o exemplo PI compartilhado por alguém: no compartilhado, pergunta")
    shutil.copyfile(ex, srv.SALVOS / "meu_pi.ipes"); shutil.copyfile(srv.arquivo_controle(ex), srv.arquivo_controle(srv.SALVOS / "meu_pi.ipes"))
    abre_arquivo(srv.SALVOS / "meu_pi.ipes")
    ok(recusa(lambda: srv.confere_de_fora(srv.le_controle())) is None, "a sua cópia do mesmo exemplo: roda sem perguntar (o código é o do MaiSim)")
finally:
    shutil.rmtree(T, ignore_errors=True)
print(f"\n{'tudo certo' if not falhas else f'{falhas} falha(s)'}")
raise SystemExit(1 if falhas else 0)
