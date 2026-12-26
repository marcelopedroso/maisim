"""O código de controle de outra pessoa no servidor de verdade (instância de teste, 7201): um circuito compartilhado
(Compartilhados comigo) com o controle ligado só roda depois de a pessoa confirmar este conteúdo.

Confere: um circuito seu com o controle ligado simula sem perguntar; o compartilhado recusa o simular, o "testar" do painel
e o modo autônomo da IA com 409 "confirmar_controle" (o dono e a digital), sem começar nada; a confirmação pede o X-MaiSim
e a digital de agora; confirmado, simula e testa; fica no registro do circuito (por conta); o que a pessoa guarda pelo
painel a partir dele é dela (não pergunta); uma versão nova do código (o arquivo de ao lado mudou e o circuito reabriu)
pergunta de novo; "Salvar uma cópia" nos seus circuitos sem confirmar continua perguntando (e confirmado lá, simula); com o
controle desligado, simular não pergunta. O compartilhado é posto no disco como o abrir deixaria
(como no compartilhados_api)."""
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from _servidor import SIMU_URL, PASTA_DADOS  # noqa: E402

B = SIMU_URL + "/maisim/simu/"
RAIZ = Path(__file__).resolve().parents[2]
DADOS = PASTA_DADOS
CID = "teste_ctl_fora_0123456789"
PASTA = DADOS / "compartilhados" / CID
ESTADO = DADOS / ".nuvem" / "compartilhados.json"
CONTA = DADOS / ".nuvem" / "conta.json"
DE_FORA = DADOS / ".nuvem" / "controle_de_fora.json"
EMAIL = "bia@exemplo.com"
SALVOS = DADOS / "circuitos"
EX = RAIZ / "exemplos" / "exemplo_controle_pi"
X = {"X-MaiSim": "1"}
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def api(rota, corpo=None, cab=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Content-Type": "application/json", **(cab or {})})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e:
        try:
            return {"ERRO": e.code, **json.loads(e.read())}
        except ValueError:
            return {"ERRO": e.code}


def entra():
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONTA.with_name("conta.json.teste")
    tmp.write_text(json.dumps({"chave": "msk_conta_da_bia_0123456789abcdef", "email": EMAIL, "aparelho": "teste", "plano": "free"}))
    os.chmod(tmp, 0o600)
    os.replace(tmp, CONTA)


def roda(nome):
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.002", "nome": nome, "amostras": "100"})
    if "ERRO" in j:
        return j
    while j.get("estado") in ("rodando", "pausada", "preparando"):
        time.sleep(0.3)
        j = api("editor/rodada")
    return j


def registro():
    return json.loads(ESTADO.read_text()).get(CID, {})


antes_estado = ESTADO.read_bytes() if ESTADO.exists() else None
antes_conta = CONTA.read_bytes() if CONTA.exists() else None
antes_de_fora = DE_FORA.read_bytes() if DE_FORA.exists() else None
try:
    entra()
    # ---- um circuito seu, com o controle ligado: nada muda
    SALVOS.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(EX.with_suffix(".ipes"), SALVOS / "meu_ctl_pi.ipes")
    shutil.copyfile(EX.with_suffix(".controle.json"), SALVOS / "meu_ctl_pi.controle.json")
    r = api("editor/abrir", {"arq": str(SALVOS / "meu_ctl_pi.ipes"), "modo": "descartar"})
    j = roda("meu_ctl")
    ok("ERRO" not in r and j.get("estado") == "fim", f"um circuito seu com o controle ligado: simula sem perguntar ({r.get('erro')}, {j.get('erro') or j.get('estado')})")

    # ---- o compartilhado, com o mesmo controle
    shutil.rmtree(PASTA, ignore_errors=True)
    PASTA.mkdir(parents=True)
    shutil.copyfile(EX.with_suffix(".ipes"), PASTA / "pi.ipes")
    shutil.copyfile(EX.with_suffix(".controle.json"), PASTA / "pi.controle.json")
    ESTADO.write_text(json.dumps({CID: {"nome": "pi", "dono": "ana@exemplo.com", "papel": "editar", "base": 3, "sha": "x", "conta": EMAIL}}))
    arq = str(PASTA / "pi.ipes")
    r = api("editor/abrir", {"arq": arq, "modo": "descartar"})
    ok("ERRO" not in r and (r.get("compartilhado") or {}).get("dono") == "ana@exemplo.com", f"abre o compartilhado ({r.get('erro')})")
    ultima = api("editor/rodada")
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.002", "nome": "fora", "amostras": "100"})
    d1 = j.get("digital") or ""
    ok(j.get("ERRO") == 409 and j.get("codigo") == "confirmar_controle" and j.get("dono") == "ana@exemplo.com" and len(d1) == 64,
       f"simular: recusado com confirmar_controle, o dono e a digital ({j})")
    ok(api("editor/rodada").get("arquivo") == ultima.get("arquivo"), "nada começou (a rodada de antes continua a última)")
    t = api("editor/controle/testar", {"dt": 1e-6})
    ok(t.get("ERRO") == 409 and t.get("codigo") == "confirmar_controle" and t.get("digital") == d1, f"o testar do painel: recusado igual ({t})")
    a = api("claude/pedir", {"texto": "melhore", "dt": 1e-6, "tfim": 0.002, "modelo": "", "esforco": "", "autonomo": 2, "ia": "claude"}, X)
    ok(a.get("ERRO") == 409 and a.get("codigo") == "confirmar_controle", f"o modo autônomo da IA: recusado antes de começar ({a})")

    # ---- a confirmação
    r = api("editor/controle/confiar", {"digital": d1})
    ok(r.get("ERRO") == 403 and not registro().get("confiados"), f"confirmar sem o X-MaiSim: recusado ({r.get('ERRO')})")
    r = api("editor/controle/confiar", {"digital": "0" * 64}, X)
    ok(r.get("ERRO") == 409 and r.get("codigo") == "confirmar_controle" and r.get("digital") == d1 and not registro().get("confiados"),
       f"confirmar outra digital (o código mudou depois da pergunta): pergunta de novo ({r.get('codigo')})")
    r = api("editor/controle/confiar", {"digital": d1}, X)
    ok(r.get("confiado") is True and registro().get("confiados") == {EMAIL: [d1]}, f"confirmado: no registro do circuito, da conta ({r}, {registro().get('confiados')})")
    j = roda("fora")
    ok(j.get("estado") == "fim", f"confirmado: simula ({j.get('erro') or j.get('estado')})")
    t = api("editor/controle/testar", {"dt": 1e-6})
    ok(t.get("ok") is True, f"e o testar roda ({t.get('erro') or t.get('codigo') or 'ok'})")

    # ---- a pessoa edita pelo painel (a partir do confirmado): é dela
    c = api("editor/controle")["controle"]
    r = api("editor/controle", {"controle": dict(c, codigo=c["codigo"] + "\n# meu ajuste\n")})
    j = roda("fora_meu")
    ok("ERRO" not in r and j.get("estado") == "fim" and len(registro().get("confiados", {}).get(EMAIL, [])) == 2,
       f"editou e guardou pelo painel: o código é seu, simula sem perguntar ({j.get('erro') or j.get('estado')})")

    # ---- uma versão nova do código (o arquivo de ao lado mudou) pergunta de novo
    d = json.loads((PASTA / "pi.controle.json").read_text())
    d["codigo"] += "\n# versão 4 da Ana\n"
    (PASTA / "pi.controle.json").write_text(json.dumps(d))
    api("editor/abrir", {"arq": arq, "modo": "descartar"})
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.002", "nome": "fora", "amostras": "100"})
    ok(j.get("codigo") == "confirmar_controle" and j.get("digital") not in (d1, None), f"versão nova do código: pergunta de novo ({j.get('codigo')})")
    d4 = j.get("digital")

    # ---- "Salvar uma cópia" nos seus circuitos, sem confirmar: o código da Ana continua perguntando (a pergunta segue o conteúdo)
    r = api("editor/salvar", {"nome": "meu_ctl_pi_copia", "pasta": "circuitos", "sobrescrever": True})
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.002", "nome": "copia", "amostras": "100"})
    ok("ERRO" not in r and j.get("codigo") == "confirmar_controle" and j.get("digital") == d4 and j.get("dono") == "ana@exemplo.com",
       f"salvo como um circuito seu: ainda pergunta ({r.get('erro')}, {j.get('codigo') or j.get('estado')})")
    r = api("editor/controle/confiar", {"digital": d4}, X)
    j = roda("copia")
    ok(r.get("confiado") is True and j.get("estado") == "fim", f"confirmado na cópia: simula ({r}, {j.get('erro') or j.get('estado')})")

    # ---- com o controle desligado, simular não roda código: não pergunta
    d["ativo"] = False
    (PASTA / "pi.controle.json").write_text(json.dumps(d))
    api("editor/abrir", {"arq": arq, "modo": "descartar"})
    j = roda("fora_desligado")
    ok(j.get("estado") == "fim", f"controle desligado: simula sem perguntar ({j.get('erro') or j.get('codigo') or j.get('estado')})")
finally:                                             # os arquivos primeiro: a instância de teste pode nem responder mais
    if antes_estado is None:
        ESTADO.unlink(missing_ok=True)
    else:
        ESTADO.write_bytes(antes_estado)
    if antes_conta is None:
        CONTA.unlink(missing_ok=True)
    else:
        CONTA.write_bytes(antes_conta)
    if antes_de_fora is None:
        DE_FORA.unlink(missing_ok=True)
    else:
        DE_FORA.write_bytes(antes_de_fora)
    shutil.rmtree(PASTA, ignore_errors=True)
    for f in SALVOS.glob("meu_ctl_pi*"):
        f.unlink(missing_ok=True)
    try:
        api("editor/abrir", {"arq": "exemplos/exemplo_buck.ipes", "modo": "descartar"})
    except Exception as x:                           # noqa: BLE001 (sem a instância: o que importa já voltou)
        print(f"(o editor não voltou ao exemplo: {x!r})")

print(f"\n{'tudo certo' if not falhas else f'{falhas} falha(s)'}")
sys.exit(1 if falhas else 0)
