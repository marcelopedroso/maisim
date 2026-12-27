"""Abrir o circuito de uma gravação (instância de teste 7201), pedido de Marcelo em 26/12/2026: a partir de uma rodada
gravada, o circuito exato que a gerou abre como um circuito novo, com o controle dela (POST /editor/abrir_gravacao).

O principal: rodar de novo o que abriu dá as mesmas formas de onda, amostra por amostra, com o circuito de origem já mudado
e outra rodada (outro Δt e outro tempo final) no meio. Quatro casos: controle em Python; controle em C (dois arquivos .c/.h
e um .py); sem controle, com outro método de integração, um acionamento e um sinal fora do scope; e movimentos ao vivo,
repetidos com vivos_de. Em cada um: nenhum arquivo aberto, o controle e as cores da rodada, o Δt e o tempo final dela (o .ipes
da pasta guarda os da rodada anterior), e nem o circuito de origem nem a pasta da gravação mudam.

E mais: uma gravação de antes (sem a aparência no meta); salvar pede um nome; as mudanças não salvas (perguntar, salvar,
descartar); a recusa com uma rodada andando; o que falta dito sem abrir nada (o .ipes, o controle.py, o controle.json, um
arquivo do controle em C, um .ipes cortado, a gravação estragada, a de um script, a de um arquivo importado); caminhos de fora
da pasta das rodadas; e o código de outra pessoa, que continua pedindo a confirmação, também com a outra quebra de linha."""
import gzip
import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from _servidor import PASTA_DADOS, PASTA_RODADAS, PASTA_SALVOS, SIMU_URL  # noqa: E402

B = SIMU_URL + "/maisim/simu/"
RAIZ = Path(__file__).resolve().parents[2]
X = {"X-MaiSim": "1"}
PREFIXO = "grav_t_"                                    # os circuitos e as pastas que este teste cria (e apaga no fim)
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


def certo(r, o_que):
    if "ERRO" in r:
        ok(False, f"{o_que}: {r.get('erro') or r}")
    return r


def espera(j):
    while j.get("estado") in ("rodando", "pausada", "preparando"):
        time.sleep(0.1)
        j = api("editor/rodada")
    return j


def roda(nome, dt, tfim, amostras, **mais):
    j = api("editor/rodar", {"dt": repr(dt), "tfim": repr(tfim), "nome": nome, "amostras": str(amostras), **mais})
    if "ERRO" in j:
        ok(False, f"a rodada {nome} não começou: {j.get('erro')}")
        return j
    j = espera(j)
    if j.get("estado") != "fim":
        ok(False, f"a rodada {nome} terminou em {j.get('estado')}: {j.get('erro')}")
    return j


def caminho(rel):
    return Path(rel) if os.path.isabs(rel) else RAIZ / rel


def le(npz):
    with np.load(caminho(npz), allow_pickle=False) as z:
        return {k: z[k] for k in z.files if k != "meta"}, json.loads(str(z["meta"]))


def regrava(npz, muda):
    """O mesmo .npz com o meta mudado (para fazer uma gravação de antes, de um script…)."""
    npz = caminho(npz)
    dados, meta = le(npz)
    np.savez_compressed(npz, meta=np.array(json.dumps(muda(meta), ensure_ascii=False)), **dados)


def digital(pasta):
    """{arquivo: sha256} de uma pasta (ou dos arquivos dados): para ver que nada mudou."""
    arqs = sorted(pasta.rglob("*")) if isinstance(pasta, Path) else pasta
    return {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in arqs if f.is_file()}


def do_circuito(nome):
    return [f for f in sorted(PASTA_SALVOS.glob(nome + ".*")) if f.is_file()]


def so_codigo(c):
    """O que o controle roda e escreve: o que tem de voltar igual."""
    cc = c.get("c") or {}
    return {**{k: c.get(k) for k in ("ativo", "Ts", "atuacoes", "parametros", "codigo", "atraso", "acionamentos", "vivos", "arquivos", "controladores", "rede")},
            "c": {k: cc.get(k) for k in ("usar", "precisao", "arquivos")}}


def compara(titulo, rec, de_novo):
    (a, ma), (b, mb) = le(rec), le(de_novo)
    dif = [k for k in sorted(set(a) | set(b)) if k not in a or k not in b or a[k].shape != b[k].shape or not np.array_equal(a[k], b[k], equal_nan=True)]
    vivo = [k for k in a if k != "t" and np.ptp(a[k]) > 0]
    ok(not dif and len(a["t"]) > 50 and len(vivo) >= 1,
       f"{titulo}: rodar de novo dá as mesmas formas de onda ({len(a) - 1} sinais, {len(vivo)} que variam, {len(a['t'])} amostras; diferentes: {dif})")
    ok(ma["sinais"] == mb["sinais"] and ma["cores"] == mb["cores"] and ma["solver"] == mb["solver"] and (ma["dt"], ma["dt_gecko"], ma["tfim"]) == (mb["dt"], mb["dt_gecko"], mb["tfim"]),
       f"{titulo}: os mesmos sinais, cores ({ma['cores']}), integração ({ma['solver']}), Δt e tempo final")


def confere(titulo, nome, rec, ctl_antes, muda, **mais):
    """O caso inteiro: a rodada rec do circuito salvo `nome`; muda() mexe no circuito e o salva; outra rodada; abre a
    gravação e roda de novo. ctl_antes: o controle de trabalho quando rec rodou. Devolve a resposta do abrir."""
    _, meta = le(rec["arquivo"])
    pasta = caminho(rec["arquivo"]).parent
    muda()
    certo(api("editor/salvar", {"nome": nome, "sobrescrever": True}), "salvar o circuito mudado")
    roda(PREFIXO + "outra", 1e-6, 0.0007, 50)            # deixa outro Δt e outro tempo final no Gecko
    api("editor/abrir", {"arq": str(PASTA_SALVOS / f"{nome}.ipes"), "modo": "descartar"})
    antes, antes_rec = digital(do_circuito(nome)), digital(pasta)
    r = certo(api("editor/abrir_gravacao", {"arq": rec["arquivo"], "modo": "descartar"}), f"{titulo}: abrir a gravação")
    if "ERRO" in r:
        return r
    g, s = r["gravacao"], r.get("simulacao") or {}
    ab = api("editor/aberto")
    ok(r["arq"].startswith("(") and not r.get("dono") and not ab.get("aberto") and not ab.get("fechado"), f"{titulo}: abriu como circuito novo, sem arquivo ({r['arq']})")
    ok(re.fullmatch(nome + r"_\d{4}-\d\d-\d\d_\d{6}", g["nome"]) is not None, f"{titulo}: o nome sugerido diz de que circuito e de quando ({g['nome']})")
    ok((s.get("dt"), s.get("tfim")) == (meta["dt_gecko"], meta["tfim"]) == (g["dt"], g["tfim"]),
       f"{titulo}: o Δt e o tempo final da rodada, no circuito e na resposta (Δt = {s.get('dt')}, até {s.get('tfim')})")
    ctl = api("editor/controle")["controle"]
    ok(so_codigo(ctl) == so_codigo(ctl_antes), f"{titulo}: o controle é o da rodada (ligado: {ctl['ativo']}, {len(ctl['codigo'])} caracteres, arquivos {sorted(ctl.get('arquivos') or {})} {sorted((ctl.get('c') or {}).get('arquivos') or {})})")
    ok({k: v for k, v in r["cores"].items() if k in meta["cores"]} == meta["cores"], f"{titulo}: as cores da rodada ({meta['cores']})")
    de_novo = roda(PREFIXO + "de_novo", g["dt"], g["tfim"], g["amostras"], **mais)
    if de_novo.get("estado") == "fim":
        compara(titulo, rec["arquivo"], de_novo["arquivo"])
    ok(digital(do_circuito(nome)) == antes and digital(pasta) == antes_rec, f"{titulo}: nem o circuito de origem nem a pasta da gravação mudaram")
    return r


def copia_exemplo(exemplo, nome):
    """Um exemplo salvo nos circuitos do teste, com outro nome, aberto."""
    certo(api("editor/abrir", {"arq": f"exemplos/{exemplo}.ipes", "modo": "descartar"}), f"abrir o {exemplo}")
    certo(api("editor/salvar", {"nome": nome, "sobrescrever": True}), "salvar a cópia")


def recusa(titulo, arq, padrao, antes):
    """O pedido é recusado com o motivo, e o circuito aberto e o controle ficam como estavam."""
    r = api("editor/abrir_gravacao", {"arq": arq, "modo": "descartar"})
    e = api("editor/estado")
    agora = (e.get("arq"), sorted(x["nome"] for x in e["folhas"]["0"]["elementos"]), api("editor/controle")["controle"]["codigo"])
    ok(r.get("ERRO") == 409 and re.search(padrao, r.get("erro") or "") and agora == antes, f"{titulo}: recusa, com o motivo, e nada muda ({r.get('erro') or r})")


def gravacao_copiada(rec, sufixo):
    """A pasta de uma gravação copiada para outra (para estragar a cópia)."""
    d = caminho(rec["arquivo"]).parent
    novo = d.with_name(d.name + "_" + sufixo)
    shutil.rmtree(novo, ignore_errors=True)
    shutil.copytree(d, novo)
    return novo, novo / caminho(rec["arquivo"]).name


COMP = PASTA_DADOS / "compartilhados" / "teste_grav_fora_0123456789"
NUVEM = PASTA_DADOS / ".nuvem"
guardados = {f: (f.read_bytes() if f.exists() else None) for f in (NUVEM / "compartilhados.json", NUVEM / "conta.json", NUVEM / "controle_de_fora.json")}
try:
    # ---------------------------------------------------------------- 1. o controle em Python
    PI = PREFIXO + "pi"
    copia_exemplo("exemplo_controle_pi", PI)
    ctl = api("editor/controle")["controle"]
    ctl["codigo"] += "\n# a versão da rodada: çãé\n"
    ctl["acionamentos"] = [{"t": 0.002, "alvo": "p:i_ref", "valor": 8.0}, {"t": 0.003, "alvo": "CONST:v_dist", "valor": 20.0}]
    certo(api("editor/controle", {"controle": ctl}), "guardar o controle")
    canal = sorted(api("editor/estado")["cores"])[0]
    api("editor/cor", {"canal": canal, "cor": "#123456"})
    certo(api("editor/salvar", {"nome": PI, "sobrescrever": True}), "salvar o circuito da rodada")
    ctl_pi = api("editor/controle")["controle"]
    rec_pi = roda(PREFIXO + "pi", 2e-6, 0.005, 200)

    def muda_pi():
        c = api("editor/controle")["controle"]
        c["codigo"] = c["codigo"].replace("# a versão da rodada: çãé", "# outra versão")
        c["parametros"] = [dict(q, valor=q["valor"] * 2) for q in c["parametros"]]
        api("editor/controle", {"controle": c})
        api("editor/cor", {"canal": canal, "cor": "#abcdef"})
        r_ = next(e["nome"] for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["tipo"] == "R")
        certo(api("editor/cmd", {"op": "SETP", "args": [r_, "R", 77.0]}), f"mudar o {r_}")
    r = confere("Python", PI, rec_pi, ctl_pi, muda_pi)
    ok(r.get("cores", {}).get(canal) == "#123456", f"Python: a cor escolhida para {canal} volta ({r.get('cores', {}).get(canal)})")

    # sem arquivo, o servidor diz de qual gravação ele veio (a página aberta de novo o acha com os tempos dele); salvo, não mais
    g = api("editor/aberto").get("gravacao") or {}
    ok(g.get("arq") == r["gravacao"]["arq"] and (g.get("dt"), g.get("tfim")) == (2e-6, 0.005), f"o circuito aberto diz de qual gravação veio, com o Δt e o tempo final ({g.get('nome')}, {g.get('dt')}, {g.get('tfim')})")

    # salvar: sem nome é recusado; com um nome, é um arquivo novo, com o controle e as cores, e o Δt da gravação ao reabrir
    antes = digital(do_circuito(PI))
    s0 = api("editor/salvar", {})
    s1 = certo(api("editor/salvar", {"nome": PREFIXO + "salvo", "sobrescrever": True}), "salvar o circuito da gravação")
    ok("gravacao" not in api("editor/aberto"), "salvo, é um circuito como os outros: não diz mais de qual gravação veio")
    api("editor/novo", {"modo": "descartar"})
    r = certo(api("editor/abrir", {"arq": s1.get("salvo", ""), "modo": "descartar"}), "reabrir o salvo")
    c = api("editor/controle")["controle"]
    ok(s0.get("ERRO") == 409 and so_codigo(c) == so_codigo(ctl_pi) and r["cores"].get(canal) == "#123456" and digital(do_circuito(PI)) == antes,
       f"salvar pede um nome ({s0.get('erro')}); salvo com outro nome, leva o controle e as cores, e o de origem não muda")

    # uma gravação de antes: sem a aparência no meta, a cor sai das gravadas
    velha, npz_velho = gravacao_copiada(rec_pi, "velha")
    regrava(npz_velho, lambda m: {k: v for k, v in m.items() if k != "aparencia"})
    r = certo(api("editor/abrir_gravacao", {"arq": str(npz_velho), "modo": "descartar"}), "abrir a gravação de antes")
    ok(r.get("cores_escolhidas") == {canal: "#123456"} and not r.get("fora_scope"), f"uma gravação de antes (sem a aparência no meta): só a cor que não é a padrão conta como escolhida ({r.get('cores_escolhidas')})")

    # ---------------------------------------------------------------- 2. o controle em C
    PWM = PREFIXO + "pwm"
    copia_exemplo("exemplo_controle_pwm", PWM)
    ctl_c = api("editor/controle")["controle"]
    ctl_c["c"]["arquivos"]["pwm.c"] += "\n/* a da rodada */\n"
    ctl_c["acionamentos"] = [{"t": 0.001, "alvo": "p:i_ref", "valor": 8.0}]
    certo(api("editor/controle", {"controle": ctl_c}), "guardar o controle em C")
    ctl_c = api("editor/controle")["controle"]
    rec_c = roda(PREFIXO + "pwm", 1e-6, 0.003, 400)

    def muda_c():
        c = api("editor/controle")["controle"]
        c["c"]["arquivos"]["pwm.c"] += "\n/* outra */\n"
        c["c"]["usar"] = False
        api("editor/controle", {"controle": c})
    ok(ctl_c["c"]["usar"] and len(ctl_c["c"]["arquivos"]) == 3, f"C: a rodada foi com o controle em C ({sorted(ctl_c['c']['arquivos'])})")
    confere("C", PWM, rec_c, ctl_c, muda_c)

    # ---------------------------------------------------------------- 3 e 4. sem controle
    INT = PREFIXO + "int"
    api("editor/novo", {"modo": "descartar"})
    for a in (("CONST.1", 10, 10, "CONST"), ("INT.1", 20, 10, "INT"), ("CONST.2", 10, 20, "CONST"), ("INT.2", 20, 20, "INT"),
              ("U.1", 4, 30, "U"), ("R.1", 12, 30, "R"), ("C.1", 20, 30, "C"), ("VOLT.1", 30, 30, "VOLT")):
        certo(api("editor/cmd", {"op": "CREATE", "args": list(a)}), f"criar {a[0]}")
    for op, a in (("OUTNODE", ("CONST.1", 0, "u")), ("INNODE", ("INT.1", 0, "u")), ("OUTNODE", ("INT.1", 0, "y")),
                  ("OUTNODE", ("CONST.2", 0, "p")), ("INNODE", ("INT.2", 0, "p")), ("OUTNODE", ("INT.2", 0, "yp")),
                  ("INNODE", ("U.1", 0, "a")), ("OUTNODE", ("U.1", 0, "gnd")), ("INNODE", ("R.1", 0, "a")), ("OUTNODE", ("R.1", 0, "b")),
                  ("INNODE", ("C.1", 0, "b")), ("OUTNODE", ("C.1", 0, "gnd")), ("OUTNODE", ("VOLT.1", 0, "vc")),
                  ("SETP", ("CONST.1", "const", 0.5)), ("SETP", ("CONST.2", "const", 0.0)), ("SETP", ("INT.1", "a1", 1.0)), ("SETP", ("INT.2", "a1", 1.0)),
                  ("SETP", ("R.1", "R", 100.0)), ("SETP", ("C.1", "C", 1e-5))):
        certo(api("editor/cmd", {"op": op, "args": list(a)}), f"{op} {a}")
    certo(api("editor/mede", {"nome": "VOLT.1", "tipo": "V", "no1": "b", "no2": "gnd"}), "medir a tensão do capacitor")
    certo(api("editor/solver", {"solver": 1}), "o método do trapézio")
    ctl = api("editor/controle")["controle"]
    ctl["acionamentos"] = [{"t": 0.002, "alvo": "CONST:u", "valor": 3.0}]
    ctl["vivos"] = [{"alvo": "p", "tipo": "chave", "min": 0, "max": 1, "unidade": "V"}]
    certo(api("editor/controle", {"controle": ctl}), "o acionamento e o controle ao vivo")
    uid = next(e["uid"] for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == "CONST.2")
    certo(api("editor/destino", {"uid": uid, "scope": False, "controle": True}), "o CONST.2 fora do scope")
    api("editor/cor", {"canal": "y", "cor": "#00aa00"})
    certo(api("editor/salvar", {"nome": INT, "sobrescrever": True}), "salvar o circuito sem controle")
    ctl_int = api("editor/controle")["controle"]
    rec_int = roda(PREFIXO + "int", 5e-6, 0.01, 300)
    _, m = le(rec_int["arquivo"])
    ok(m["solver"] == "trapezoidal" and "p" not in [q["canal"] for q in m["sinais"]] and len(m["acionamentos"]) == 1 and "controle" not in m,
       f"sem controle: a rodada tem outra integração, um acionamento e um sinal a menos ({m['solver']}, {[q['canal'] for q in m['sinais']]})")

    def muda_int():
        api("editor/solver", {"solver": 0})
        api("editor/cmd", {"op": "SETP", "args": ["CONST.1", "const", 9.0]})
        api("editor/controle", {"controle": dict(api("editor/controle")["controle"], acionamentos=[], vivos=[])})
    r = confere("sem controle", INT, rec_int, ctl_int, muda_int)
    ok(r.get("fora_scope") == [str(uid)] and r.get("gravacao", {}).get("controle") is False and r["gravacao"]["vivos_n"] == 0,
       f"sem controle: o sinal fora do scope continua fora, e a resposta diz que o controle estava desligado ({r.get('fora_scope')})")
    velha_i, npz_velho = gravacao_copiada(rec_int, "velha")
    regrava(npz_velho, lambda m: {k: v for k, v in m.items() if k != "aparencia"})
    r = certo(api("editor/abrir_gravacao", {"arq": str(npz_velho), "modo": "descartar"}), "abrir a gravação de antes")
    ok(r.get("fora_scope") == [str(uid)] and r.get("cores", {}).get("y") == "#00aa00", f"uma gravação de antes: o componente sem sinal gravado fica fora do scope ({r.get('fora_scope')})")

    api("editor/abrir", {"arq": str(PASTA_SALVOS / f"{INT}.ipes"), "modo": "descartar"})
    certo(api("editor/controle", {"controle": ctl_int}), "o controle ao vivo de volta")
    certo(api("editor/destino", {"uid": uid, "scope": True, "controle": True}), "o CONST.2 no scope")
    certo(api("editor/salvar", {"nome": INT, "sobrescrever": True}), "salvar")
    j = api("editor/rodar", {"dt": "5e-06", "tfim": "0.1", "nome": PREFIXO + "vivo", "amostras": "400", "velocidade": "0.1"})
    for k, v in enumerate((1, 0, 1)):
        time.sleep(0.15)
        api("editor/vivo", {"alvo": "p", "valor": v, "rodada": j.get("inicio"), "seq": k + 1})
    rec_v = espera(api("editor/rodada"))
    ok(rec_v.get("estado") == "fim" and rec_v.get("vivos_n") == 3, f"ao vivo: a rodada com 3 movimentos ({rec_v.get('estado')}, {rec_v.get('vivos_n')})")
    r = confere("ao vivo", INT, rec_v, ctl_int, muda_int, vivos_de=rec_v["arquivo"])
    ok(r.get("gravacao", {}).get("vivos_n") == 3, f"ao vivo: a resposta conta os movimentos a repetir ({r.get('gravacao', {}).get('vivos_n')})")

    # uma captura do Run, na mesma pasta: o circuito é o da pasta, e o controle ao vivo sai do vivos.jsonl
    cap, npz_cap = gravacao_copiada(rec_v, "cap")
    regrava(npz_cap, lambda m: {**{k: v for k, v in m.items() if k != "vivos"}, "origem": "captura"})
    npz_cap = npz_cap.replace(npz_cap.with_name(npz_cap.stem + "_captura1.npz"))
    r = certo(api("editor/abrir_gravacao", {"arq": str(npz_cap), "modo": "descartar"}), "abrir uma captura")
    ok(r.get("gravacao", {}).get("origem") == "captura" and [v["alvo"] for v in api("editor/controle")["controle"]["vivos"]] == ["p"],
       f"uma captura do Run abre o circuito da pasta, com o controle ao vivo ({r.get('gravacao')})")

    # ---------------------------------------------------------------- as mudanças não salvas: como no abrir
    arq_pi = (PASTA_SALVOS / f"{PI}.ipes").as_posix()    # como o servidor o diz (no Windows também com "/")
    api("editor/abrir", {"arq": arq_pi, "modo": "descartar"})
    r = api("editor/abrir_gravacao", {"arq": rec_int["arquivo"]})
    ok("ERRO" not in r, f"sem nada por salvar, abre sem perguntar ({r.get('erro')})")
    api("editor/abrir", {"arq": arq_pi, "modo": "descartar"})
    c = api("editor/controle")["controle"]
    c["codigo"] += "\n# por salvar\n"
    api("editor/controle", {"controle": c})
    r = api("editor/abrir_gravacao", {"arq": rec_int["arquivo"]})
    ok(r.get("ERRO") == 409 and r.get("conflito") and r.get("salvavel") and r.get("itens") == ["o controle"] and api("editor/aberto").get("aberto") == arq_pi,
       f"com o controle não salvo: pergunta, e nada abre ({r.get('erro')})")
    r = api("editor/abrir_gravacao", {"arq": rec_int["arquivo"], "modo": "salvar"})
    salvo = json.loads((PASTA_SALVOS / f"{PI}.controle.json").read_text(encoding="utf-8"))
    ok("ERRO" not in r and salvo["codigo"].endswith("# por salvar\n"), f"salvar: o circuito de antes é gravado, e a gravação abre ({r.get('erro')})")
    r = api("editor/abrir_gravacao", {"arq": rec_pi["arquivo"]})
    ok(r.get("ERRO") == 409 and r.get("conflito") and not r.get("salvavel"), f"o circuito de uma gravação, sem arquivo, também conta como não salvo ({r.get('erro')})")
    r = api("editor/abrir_gravacao", {"arq": rec_pi["arquivo"], "modo": "manter"})
    ok(r.get("ERRO") == 409 and not r.get("conflito"), f"um modo que não existe: recusado ({r.get('erro')})")
    r = api("editor/fechar", {"modo": "descartar"})
    r = api("editor/abrir_gravacao", {"arq": rec_pi["arquivo"]})
    ok("ERRO" not in r and not r.get("fechado") and not api("editor/aberto").get("fechado"), f"com o circuito fechado: abre, sem perguntar ({r.get('erro')})")

    # ---------------------------------------------------------------- com uma rodada andando
    j = api("editor/rodar", {"dt": "1e-06", "tfim": "1", "nome": PREFIXO + "andando", "amostras": "100", "velocidade": "0.01"})
    r = api("editor/abrir_gravacao", {"arq": rec_int["arquivo"], "modo": "descartar"})
    ok(j.get("estado") == "rodando" and r.get("ERRO") == 409 and "rodando" in (r.get("erro") or ""), f"com uma rodada andando: recusa, com o motivo ({r.get('erro')})")
    api("editor/parar", {})
    espera(api("editor/rodada"))

    # ---------------------------------------------------------------- o que falta, dito sem abrir pela metade
    api("editor/abrir", {"arq": arq_pi, "modo": "descartar"})
    e = api("editor/estado")
    antes = (e.get("arq"), sorted(x["nome"] for x in e["folhas"]["0"]["elementos"]), api("editor/controle")["controle"]["codigo"])
    d, npz = gravacao_copiada(rec_pi, "sem_ipes")
    next(d.glob("*.ipes")).unlink()
    recusa("sem o .ipes", str(npz), r"falta o circuito.*\.ipes", antes)
    d, npz = gravacao_copiada(rec_pi, "ipes_cortado")
    f = next(d.glob("*.ipes"))
    b = f.read_bytes()
    f.write_bytes((b if b[:2] == b"\x1f\x8b" else gzip.compress(b))[:900])
    recusa("o .ipes cortado", str(npz), "incompleto ou estragado", antes)
    d, npz = gravacao_copiada(rec_pi, "ipes_vazio")
    next(d.glob("*.ipes")).write_text("isto não é um circuito\n", encoding="utf-8")
    recusa("um .ipes que não é um circuito", str(npz), "incompleto ou estragado", antes)
    d, npz = gravacao_copiada(rec_pi, "sem_py")
    (d / "controle.py").unlink()
    recusa("sem o controle.py", str(npz), r"controle ligado.*: controle\.py\.", antes)
    d, npz = gravacao_copiada(rec_pi, "sem_json")
    (d / "controle.json").unlink()
    recusa("sem o controle.json", str(npz), r"controle ligado.*: controle\.json\.", antes)
    d, npz = gravacao_copiada(rec_c, "c_estragado")
    cj = json.loads((d / "controle.json").read_text(encoding="utf-8"))
    cj["c"]["arquivos"]["../fora.c"] = "int x;\n"
    (d / "controle.json").write_text(json.dumps(cj), encoding="utf-8")
    recusa("um arquivo do controle que o MaiSim não aceita", str(npz), r"controle ligado.*fora\.c", antes)
    # o controle além dos limites do código (#520): o motivo é o limite, e não "falta, ou não dá para ler"; no limite, abre inteiro
    d, npz = gravacao_copiada(rec_c, "c_demais")
    cj = json.loads((d / "controle.json").read_text(encoding="utf-8"))
    meus = [k for k in cj["c"]["arquivos"] if not k.startswith("maisim_")]
    extras = {f"extra_{i:02d}.c": f"/* {i} */\n" for i in range(50 - len(meus))}
    cj["c"]["arquivos"].update({**extras, "a_mais.c": "/* o 51º */\n"})
    (d / "controle.json").write_text(json.dumps(cj), encoding="utf-8")
    recusa("um controle em C com arquivos demais", str(npz), r"passa dos limites.*o controle em C tem 51 arquivos.*nada foi aberto", antes)
    cj["c"]["arquivos"].pop("a_mais.c")
    (d / "controle.json").write_text(json.dumps(cj), encoding="utf-8")
    r = api("editor/abrir_gravacao", {"arq": str(npz), "modo": "descartar"})
    abertos = api("editor/controle")["controle"]["c"]["arquivos"]
    ok("ERRO" not in r and set(extras) <= set(abertos), f"com 50 arquivos em C, o máximo, abre inteiro ({len(abertos)} arquivos; {r.get('erro')})")
    api("editor/abrir", {"arq": arq_pi, "modo": "descartar"})
    d, npz = gravacao_copiada(rec_pi, "py_demais")
    (d / "controle.py").write_text("# grande\n" + "#" * 200_000, encoding="utf-8", newline="\n")
    recusa("um controle.py grande demais", str(npz), r"passa dos limites.*controle\.py: código grande demais.*nada foi aberto", antes)
    d, npz = gravacao_copiada(rec_pi, "npz_cortado")
    npz.write_bytes(npz.read_bytes()[:300])
    recusa("a gravação cortada", str(npz), "não consegui ler a gravação", antes)
    d, npz = gravacao_copiada(rec_pi, "script")
    regrava(npz, lambda m: dict(m, planta="maisim-script"))
    recusa("a gravação de um script", str(npz), "feita por um script", antes)
    d, npz = gravacao_copiada(rec_pi, "mat")
    regrava(npz, lambda m: dict(m, planta="MATLAB"))
    recusa("a de um arquivo importado", str(npz), "não é de uma simulação do MaiSim", antes)
    d, npz = gravacao_copiada(rec_pi, "sumiu")
    shutil.rmtree(d)
    recusa("a gravação apagada", str(npz), "não está mais no disco", antes)

    # ---------------------------------------------------------------- só a pasta das rodadas
    fora = PASTA_DADOS / (PREFIXO + "fora")
    shutil.rmtree(fora, ignore_errors=True)
    shutil.copytree(caminho(rec_pi["arquivo"]).parent, fora)
    npz_fora, so_rodadas = fora / caminho(rec_pi["arquivo"]).name, "da pasta das rodadas"
    recusa("uma pasta fora das rodadas", str(npz_fora), so_rodadas, antes)
    recusa("um caminho com ..", str(PASTA_RODADAS / ".." / fora.name / npz_fora.name), so_rodadas, antes)
    fundo = PASTA_RODADAS / (PREFIXO + "fundo") / "dentro"
    shutil.copytree(fora, fundo, dirs_exist_ok=True)
    recusa("uma pasta dentro de outra", str(fundo / npz_fora.name), so_rodadas, antes)
    recusa("um arquivo que não é a gravação", str(next(caminho(rec_pi["arquivo"]).parent.glob("*.ipes"))), so_rodadas, antes)
    recusa("nada", "", so_rodadas, antes)
    if os.name != "nt":                                  # (no Windows, um atalho pede permissão de administrador)
        (PASTA_RODADAS / (PREFIXO + "atalho")).symlink_to(fora)
        recusa("um atalho para fora", str(PASTA_RODADAS / (PREFIXO + "atalho") / npz_fora.name), so_rodadas, antes)
        d, npz = gravacao_copiada(rec_pi, "ipes_atalho")
        f = next(d.glob("*.ipes"))
        f.unlink()
        f.symlink_to(next(fora.glob("*.ipes")))
        recusa("um .ipes que é um atalho para fora", str(npz), "falta o circuito", antes)

    # ---------------------------------------------------------------- o código de outra pessoa continua perguntando
    conta = {"chave": "msk_conta_da_bia_0123456789abcdef", "email": "bia@exemplo.com", "aparelho": "teste", "plano": "free"}
    NUVEM.mkdir(parents=True, exist_ok=True)
    tmp = NUVEM / "conta.json.teste"
    tmp.write_text(json.dumps(conta))
    os.chmod(tmp, 0o600)
    os.replace(tmp, NUVEM / "conta.json")
    shutil.rmtree(COMP, ignore_errors=True)
    COMP.mkdir(parents=True)
    (NUVEM / "compartilhados.json").write_text(json.dumps({COMP.name: {"nome": "pi", "dono": "ana@exemplo.com", "papel": "editar", "base": 3, "sha": "x", "conta": conta["email"]}}))
    d, npz = gravacao_copiada(rec_pi, "de_fora")
    cod = (d / "controle.py").read_bytes().decode("utf-8").replace("\r\n", "\n") + "# da Ana\n"
    shutil.copyfile(next(d.glob("*.ipes")), COMP / "pi.ipes")
    (COMP / "pi.controle.json").write_text(json.dumps({**json.loads((d / "controle.json").read_text(encoding="utf-8")), "codigo": cod}), encoding="utf-8")
    certo(api("editor/abrir", {"arq": str(COMP / "pi.ipes"), "modo": "descartar"}), "abrir o compartilhado")
    par = {"dt": "2e-06", "tfim": "0.002", "nome": PREFIXO + "fora", "amostras": "50"}
    for quebra, titulo in ((b"\n", "o mesmo código"), (b"\r\n", "o mesmo código com a outra quebra de linha")):
        (d / "controle.py").write_bytes(cod.encode("utf-8").replace(b"\n", quebra))
        r = certo(api("editor/abrir_gravacao", {"arq": str(npz), "modo": "descartar"}), "abrir a gravação com o código de fora")
        j = api("editor/rodar", par)
        ok("ERRO" not in r and j.get("ERRO") == 409 and j.get("codigo") == "confirmar_controle" and j.get("dono") == "ana@exemplo.com",
           f"o controle de outra pessoa, não confirmado, numa gravação ({titulo}): abre, e simular pede a confirmação ({j.get('erro') or j.get('estado')})")
    r = api("editor/controle/confiar", {"digital": j.get("digital")}, X)
    j = espera(api("editor/rodar", par))
    ok(r.get("confiado") is True and j.get("estado") == "fim", f"confirmado, simula ({r}, {j.get('erro') or j.get('estado')})")
    # a gravação de uma rodada feita no próprio compartilhado (o meta diz de qual circuito): pergunta mesmo sem a digital anotada
    (d / "controle.py").write_bytes((cod + "# outra da Ana\n").encode("utf-8"))
    regrava(npz, lambda m: dict(m, modelo=str(COMP / "pi.ipes")))
    certo(api("editor/abrir_gravacao", {"arq": str(npz), "modo": "descartar"}), "abrir a gravação do compartilhado")
    j = api("editor/rodar", par)
    ok(j.get("ERRO") == 409 and j.get("codigo") == "confirmar_controle", f"a gravação de uma rodada do circuito compartilhado: pede a confirmação ({j.get('erro') or j.get('estado')})")
finally:
    api("editor/parar", {})
    espera(api("editor/rodada"))
    api("editor/novo", {"modo": "descartar"})
    for f, b in guardados.items():                       # a conta e os compartilhados da instância de teste voltam
        if b is None:
            f.unlink(missing_ok=True)
        else:
            f.write_bytes(b)
    shutil.rmtree(COMP, ignore_errors=True)
    shutil.rmtree(PASTA_DADOS / (PREFIXO + "fora"), ignore_errors=True)
    for f in PASTA_SALVOS.glob(PREFIXO + "*"):
        f.unlink()
    for x in PASTA_RODADAS.glob("*" + PREFIXO + "*"):
        x.unlink() if x.is_symlink() else shutil.rmtree(x, ignore_errors=True)
print("falhas:", falhas)
raise SystemExit(1 if falhas else 0)
