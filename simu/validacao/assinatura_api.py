"""A comparação Gecko × arquivo (pendente) na instância de teste: sem falso alarme ao abrir e depois de rodar; pega as
edições que a versão anterior não via (campo fora da lista, o que o medidor mede, desativar)."""
import json, time, urllib.request
from pathlib import Path
from _servidor import SIMU_URL, PASTA_SALVOS  # noqa: E402
B = SIMU_URL + "/maisim/simu/"
def api(rota, corpo=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None, headers={"Content-Type": "application/json"})
    try: return json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e: return {"ERRO": e.code, **json.loads(e.read())}
falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)
pend = lambda: api("editor/pendente").get("pendente")
for arq in ("exemplos/exemplo_controle_pwm.ipes", str(PASTA_SALVOS / "exemplo_cascata_hb.ipes")):
    api("editor/abrir", {"arq": arq, "modo": "descartar"})
    ok(pend() is False, f"aberto sem mexer, nada pendente: {arq.split('/')[-1]}")
PI = "exemplos/exemplo_controle_pi.ipes"
api("editor/abrir", {"arq": PI, "modo": "descartar"})
j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.002", "nome": "assin", "amostras": "100"})
while j.get("estado") in ("rodando", "pausada", "preparando"): time.sleep(0.3); j = api("editor/rodada")
ok(j.get("estado") == "fim" and pend() is False, f"depois de uma rodada (2 ms, outro tfim), nada pendente ({j.get('estado')})")
for nome, cmd in (("U.1 upperLimit (fora da lista antiga)", {"op": "SETP", "args": ["U.1", "upperLimit", 50.0]}),
                  ("U.1 offset", {"op": "SETP", "args": ["U.1", "offset", 1.5]})):
    api("editor/abrir", {"arq": PI, "modo": "descartar"}); r = api("editor/cmd", cmd)
    ok("ERRO" not in r and pend() is True, f"{nome}: pendente ({r.get('erro', 'ok')})")
api("editor/abrir", {"arq": "exemplos/exemplo_controle_pwm.ipes", "modo": "descartar"})
r = api("editor/cmd", {"op": "SETP", "args": ["D.1", "uF", 0.9]}); ok("ERRO" not in r and pend() is True, f"D.1 uF (queda do diodo): pendente ({r.get('erro', 'ok')})")
api("editor/abrir", {"arq": "exemplos/exemplo_controle_pwm.ipes", "modo": "descartar"})
r = api("editor/mede", {"nome": "VOLT.2", "tipo": "V", "no1": "sw", "no2": "gnd"}); ok("ERRO" not in r and pend() is True, f"VOLT.2 passa a medir outro nó: pendente ({r.get('erro', 'ok')})")
# um voltímetro num fio com nome, os bornes sem nome: ao simular, o Gecko escreve o nome do nó em cada borne, e todo circuito
# salvo assim aparecia como não salvo depois de qualquer rodada (e abrir outro perguntava o que fazer)
def roda(nome, tfim="0.001"):
    global durante
    j = api("editor/rodar", {"dt": "1e-6", "tfim": tfim, "nome": nome, "amostras": "100"})
    durante = pend() if j.get("estado") == "rodando" else None; durante = durante if api("editor/rodada").get("estado") == "rodando" else None
    while j.get("estado") in ("rodando", "pausada", "preparando"): time.sleep(0.2); j = api("editor/rodada")
    return j
def abre_fio():
    return api("editor/abrir", {"arq": FIO, "modo": "descartar"})
c = lambda op, *a: api("editor/cmd", {"op": op, "args": list(a)})
api("editor/novo", {"modo": "descartar"}); c("CREATE", "U.1", 4, 10, "U"); c("CREATE", "R.1", 14, 10, "R")
c("SETP", "U.1", "sourceType", 401); c("SETP", "U.1", "uDC", 12)
c("CREATE", "R.2", 34, 10, "R"); c("INNODE", "R.2", 0, "n2"); c("OUTNODE", "R.2", 0, "gnd"); c("SETP", "R.2", "enabled", 0)   # (para a recusada, no fim)
t = {e["nome"]: e for e in api("editor/estado")["folhas"]["0"]["elementos"]}
borne = lambda n, lado: [t[n]["terminais"][lado]["x"], t[n]["terminais"][lado]["y"]] if isinstance(t[n].get("terminais"), dict) else [[k["x"], k["y"]] for k in t[n]["terminais"]][lado]
for lado, y, rot in ((0, 5, "n1"), (1, 15, "gnd")):
    p, q = borne("U.1", lado), borne("R.1", lado)
    r = api("editor/fio", {"acao": "novo", "dom": "LK", "cantos": [p, [p[0], y], [q[0], y], q], "rotulo": rot}); assert "ERRO" not in r, r
c("CREATE", "VOLT.1", 24, 10, "VOLT"); c("OUTNODE", "VOLT.1", 0, "v_n1")
r = api("editor/mede", {"nome": "VOLT.1", "tipo": "V", "no1": "n1", "no2": "gnd"}); assert "ERRO" not in r, r
FIO = api("editor/salvar", {"nome": "assin_fio", "pasta": "circuitos", "sobrescrever": True})["salvo"]
nomes = lambda: [x for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] in ("U.1", "R.1") for x in (*e["entradas"], *e["saidas"]) if x]
abre_fio(); antes = nomes(); j = roda("fio"); depois = nomes()
ok(j.get("estado") == "fim" and not antes and sorted(depois) == ["gnd", "gnd", "n1", "n1"], f"a rodada escreve o nome do nó nos bornes: {antes} → {depois} ({j.get('erro') or j.get('estado')})")
ok(pend() is False, "e o circuito salvo continua salvo")
abre_fio(); roda("fio_longa", "1"); ok(durante is False and pend() is False, f"nem no meio da rodada ({durante})")
# do END ao "fim" o servidor ainda grava os sinais e o resumo (aqui, um .npz de 200 mil amostras): a pergunta feita aí
abre_fio(); j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.2", "nome": "fio_grande", "amostras": "200000"}); respostas = []
while j.get("estado") in ("rodando", "pausada", "preparando"): respostas.append(pend()); j = api("editor/rodada")
ok(j.get("estado") == "fim" and len(respostas) > 5 and True not in respostas and pend() is False, f"nem enquanto ela grava o resultado ({len(respostas)} perguntas, {respostas.count(True)} com \"não salvo\")")
r = api("editor/abrir", {"arq": PI}); ok("ERRO" not in r, f"abrir outro não pergunta nada ({r.get('erro', 'ok')})")
abre_fio(); c("SETP", "R.1", "R", 47); roda("fio"); ok(pend() is True, "uma mudança de antes da rodada continua por salvar")
abre_fio(); roda("fio"); r = c("SETP", "R.1", "R", 47); ok("ERRO" not in r and pend() is True, "e uma de depois também")
abre_fio(); r = api("editor/solver", {"solver": 1}); antes = pend(); roda("fio"); ok("ERRO" not in r and antes is True and pend() is True, f"o método de integração trocado no ⚙ e não salvo, também ({r.get('erro', 'ok')})")
abre_fio(); r = c("INNODE", "R.1", 0, "outro"); roda("fio"); ok("ERRO" not in r and pend() is True, "um borne com o nome trocado, também")
# a rodada que o Gecko recusa ao montar a rede (um voltímetro num nó que só toca uma peça desativada) já escreveu os nomes
abre_fio(); c("CREATE", "VOLT.2", 24, 14, "VOLT"); c("OUTNODE", "VOLT.2", 0, "v_n2"); api("editor/mede", {"nome": "VOLT.2", "tipo": "V", "no1": "n2", "no2": "gnd"})
api("editor/salvar", {"nome": "assin_fio", "pasta": "circuitos", "sobrescrever": True}); abre_fio(); antes = nomes(); j = roda("fio"); depois = nomes()
ok("ERRO" in j and not antes and depois and pend() is False, f"a rodada recusada também não o deixa por salvar: {antes} → {depois} ({str(j.get('erro'))[:60]})")
Path(FIO).unlink()
api("editor/abrir", {"arq": "exemplos/exemplo_controle_pwm.ipes", "modo": "descartar"})
print("falhas:", falhas)
