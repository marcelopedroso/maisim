"""Compartilhados comigo no servidor de verdade (instância de teste, 7201): as rotas (sem conta, a lista vem vazia e as
ações recusam; os POST pedem o X-MaiSim), o grupo no Abrir, o estado do editor (de quem é e o papel), e o Salvar — com Pode
ver, só uma cópia nos seus circuitos (o original não muda); com Pode editar, no lugar, e só com o nome dele. Um circuito
compartilhado é posto no disco como o abrir deixaria (compartilhados/<id>/ e .nuvem/compartilhados.json, com a conta que o
abriu), e essa conta, como o Entrar a deixaria (.nuvem/conta.json): no PC, um compartilhado é da conta que o abriu (a troca
de conta é do conta_troca_api). A conversa com a nuvem é do nuvem_compartilhados_offline: aqui nenhuma rota fala com ela."""
import gzip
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
CID = "teste_comp_0123456789"
PASTA = DADOS / "compartilhados" / CID
ESTADO = DADOS / ".nuvem" / "compartilhados.json"
CONTA = DADOS / ".nuvem" / "conta.json"
EMAIL = "bia@exemplo.com"
SALVOS = DADOS / "circuitos"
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


def texto(f):
    b = f.read_bytes()
    return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b


def papel(p):
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps({CID: {"nome": "buck", "dono": "ana@exemplo.com", "papel": p, "base": 3, "sha": "x", "conta": EMAIL}}))


def entra():
    """A conta conectada neste PC (a que abriu o compartilhado), como o Entrar deixa o arquivo."""
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONTA.with_name("conta.json.teste")
    tmp.write_text(json.dumps({"chave": "msk_conta_da_bia_0123456789abcdef", "email": EMAIL, "aparelho": "teste", "plano": "free"}))
    os.chmod(tmp, 0o600)
    os.replace(tmp, CONTA)


X = {"X-MaiSim": "1"}
antes_estado = ESTADO.read_bytes() if ESTADO.exists() else None
antes_conta = CONTA.read_bytes() if CONTA.exists() else None
CONTA.unlink(missing_ok=True)
try:
    # ---- sem conta
    r = api("nuvem/compartilhados")
    ok(r.get("disponivel") is False and r.get("circuitos") == [], f"sem conta: a lista vem vazia ({r})")
    r = api("nuvem/compartilhados/abrir", {"id": CID})
    ok(r.get("ERRO") == 403, f"POST sem o X-MaiSim: recusado ({r.get('ERRO')})")
    r = api("nuvem/compartilhados/abrir", {"id": CID}, X)
    ok(r.get("ERRO") == 409 and r.get("erro") == "desligada", f"sem conta: abrir diz que a nuvem está desligada ({r})")

    # ---- um compartilhado no disco (aberto pela conta conectada), Pode ver
    entra()
    shutil.rmtree(PASTA, ignore_errors=True)
    PASTA.mkdir(parents=True)
    shutil.copyfile(RAIZ / "exemplos" / "exemplo_buck.ipes", PASTA / "buck.ipes")
    original = (PASTA / "buck.ipes").read_bytes()
    papel("ver")
    lst = api("modelos")
    it = next((m for m in lst if m.get("id_grupo") == "compartilhados"), None)
    ok(it and it["nome"] == "buck.ipes" and it["grupo"] == "compartilhados comigo" and it["compartilhado"]["dono"] == "ana@exemplo.com"
       and it["compartilhado"]["papel"] == "ver" and not it.get("apagavel"), f"o Abrir: o grupo compartilhados comigo, com de quem é ({it})")
    arq = it["arq"] if it else ""
    r = api("editor/abrir", {"arq": arq, "modo": "descartar"})
    j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.002", "nome": "comp", "amostras": "100"}) if "ERRO" not in r else r
    while j.get("estado") in ("rodando", "pausada", "preparando"):
        time.sleep(0.3)
        j = api("editor/rodada")
    ok("ERRO" not in r and j.get("estado") == "fim", f"abre e simula como qualquer circuito ({r.get('erro')}, {j.get('estado')})")
    e = api("editor/estado")
    ok(e.get("compartilhado", {}).get("papel") == "ver" and e["compartilhado"]["dono"] == "ana@exemplo.com" and not e.get("dono"),
       "o estado do editor: compartilhado, Pode ver, e sem lugar para salvar (dono vazio)")
    r = api("editor/salvar", {"nome": "buck", "pasta": "compartilhado", "sobrescrever": True})
    ok(r.get("ERRO") and (PASTA / "buck.ipes").read_bytes() == original, "Pode ver: salvar no lugar é recusado, e o original não muda")
    (SALVOS / "buck_copia.ipes").unlink(missing_ok=True)
    r = api("editor/salvar", {"nome": "buck_copia", "pasta": "circuitos", "sobrescrever": True})
    ok("ERRO" not in r and (SALVOS / "buck_copia.ipes").exists() and (PASTA / "buck.ipes").read_bytes() == original
       and not (r.get("compartilhado") or {}).get("id"), "Salvar uma cópia: vai para os seus circuitos e vira um circuito seu")

    # ---- Pode editar
    papel("editar")
    api("editor/abrir", {"arq": arq, "modo": "descartar"})
    e = api("editor/estado")
    ok(e.get("compartilhado", {}).get("papel") == "editar" and e.get("dono") == {"pasta": "compartilhado", "nome": "buck"},
       f"Pode editar: o editor salva no lugar ({e.get('dono')})")
    r = api("editor/cmd", {"op": "SETP", "args": ["U.1", "offset", 1.5]})
    ok("ERRO" not in r and api("editor/pendente").get("pendente") is True, f"mexido: pendente ({r.get('erro', 'ok')})")
    r = api("editor/salvar", {"nome": "buck", "pasta": "compartilhado", "sobrescrever": True})
    ok("ERRO" not in r and r.get("salvo") == arq and b"offset 1.5" in texto(PASTA / "buck.ipes") and "envio" not in r,
       f"Pode editar: salvo no lugar, no arquivo do compartilhado (fora do online, o envio é pelo painel) ({r.get('erro')})")
    r = api("editor/salvar", {"nome": "outro_nome", "pasta": "compartilhado", "sobrescrever": True})
    ok(r.get("ERRO") and not (PASTA / "outro_nome.ipes").exists(), "na pasta do compartilhado, só com o nome dele")
    ok(api("editor/pendente").get("pendente") is False, "salvo: nada pendente")
finally:                                             # os arquivos primeiro: a instância de teste pode nem responder mais
    if antes_estado is None:
        ESTADO.unlink(missing_ok=True)
    else:
        ESTADO.write_bytes(antes_estado)
    if antes_conta is None:
        CONTA.unlink(missing_ok=True)
    else:
        CONTA.write_bytes(antes_conta)
    shutil.rmtree(PASTA, ignore_errors=True)
    for f in SALVOS.glob("buck_copia*"):
        f.unlink(missing_ok=True)
    try:
        api("editor/abrir", {"arq": "exemplos/exemplo_buck.ipes", "modo": "descartar"})
    except Exception as x:                           # noqa: BLE001 (sem a instância: o que importa já voltou)
        print(f"(o editor não voltou ao exemplo: {x!r})")

print(f"\n{'tudo certo' if not falhas else f'{falhas} falha(s)'}")
sys.exit(1 if falhas else 0)
