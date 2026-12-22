"""A bancada (o modo run, instância de teste 7201): uma simulação só, sem fim, que anda em blocos até o Parar (Marcelo,
19/12/2026: "deixar rodando… como um conversor ligado na bancada"). O Gecko anda sem o tempo final (INITB, patch 0016: sem a
gravação por passo dele, a parede de 2³¹ passos, e sem mexer no tfim do circuito); o tfim do pedido vira a janela da tela, e
só ela fica na memória (o publicador, o scope e a página) e na gravação do Parar. Confere: a bancada passa do "tfim" e segue;
o estado continua de um bloco para o outro (o integrador não recomeça); um controle ao vivo mexe nela; pausar e continuar; o
Parar grava só a última janela, com o meta e o resumo dizendo de quando a quando; o tfim do circuito não muda; com controle em
Python, um erro do código pausa a bancada (a linha, a tela fica), o continuar é recusado e o Parar encerra; o controle.log fica
com o teto (o fim; o de antes em controle.log.1); o CISPR16 ativo é recusado, o desativado não. A janela curta vai em quadros,
como num osciloscópio: um quadro inteiro a cada ~0,25 s e o resto andado sem ler; ela anda tão rápido quanto a longa, o
estado segue através dos saltos, a gravação é um quadro inteiro e, com o simulador publicando, o scope recebe a tela inteira
de uma vez (quadro), nunca dois pedaços emendados. O scope ao vivo da bancada (a janela, o mostrador, a tendência, o scope que
reinicia) é conferido no bancada_offline, com o servidor do scope numa porta só dele."""
import json, os, re, shutil, threading, time, urllib.request
from pathlib import Path
import numpy as np
RAIZ_PROJ = str(Path(__file__).resolve().parents[2])


def config(chave, padrao):                               # do perfil de teste (config/teste.env)
    try:
        m = re.search(rf"^{chave}=(\S+)", (Path(RAIZ_PROJ) / "config/teste.env").read_text(), re.M)
        return m.group(1) if m else padrao
    except OSError:
        return padrao


B = f"http://127.0.0.1:{config('MAISIM_PORTA_SIMU', '7201')}/maisim/simu/"
SC = f"http://127.0.0.1:{config('MAISIM_PORTA_SCOPE', '7202')}/maisim/scope/"


def api(rota, corpo=None):
    q = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                               headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(q, timeout=300).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


falhas, total = 0, 0


def ok(c, t):
    global falhas, total
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c); total += 1


def cmd(op, *a):
    r = api("editor/cmd", {"op": op, "args": list(a)})
    if r.get("erro") or "ERRO" in r:
        ok(False, f"{op} {a}: {r}")
    return r


def caminho(rel):
    return rel if os.path.isabs(rel) else os.path.join(RAIZ_PROJ, rel)


def espera(j, prazo=60):
    fim = time.time() + prazo
    while j.get("estado") in ("rodando", "pausada", "preparando") and time.time() < fim:
        time.sleep(0.1)
        j = api("editor/rodada")
    return j


def espera_t(t, prazo=30):
    """Espera a bancada passar de t (simulado); devolve o estado da rodada."""
    fim = time.time() + prazo
    j = api("editor/rodada")
    while (j.get("t") or 0) < t and j.get("estado") == "rodando" and time.time() < fim:
        time.sleep(0.05)
        j = api("editor/rodada")
    return j


pastas = []
tfim_circuito = None
try:
    api("editor/novo", {"modo": "descartar"})
    for a in (("CONST.1", 10, 10, "CONST"), ("INT.1", 20, 10, "INT")):
        cmd("CREATE", *a)
    for op, a in (("OUTNODE", ("CONST.1", 0, "u")), ("INNODE", ("INT.1", 0, "u")), ("OUTNODE", ("INT.1", 0, "y")),
                  ("SETP", ("CONST.1", "const", 0.0)), ("SETP", ("INT.1", "a1", 1.0))):
        cmd(op, *a)
    BASE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": [],
            "atraso": {"modo": "logo", "tempo": 0}, "vivos": [{"alvo": "u", "tipo": "botao", "min": 0, "max": 2, "passo": 0.5}]}
    r = api("editor/controle", {"controle": BASE})
    ok("ERRO" not in r, f"o controle ao vivo do u guardado: {r.get('erro', '')}")
    tfim_circuito = api("editor/estado").get("simulacao", {}).get("tfim")

    # 1. a bancada sem controle em Python: passa do tfim (a janela) e segue
    PED = {"dt": "1e-05", "tfim": "0.01", "nome": "bancada_api", "amostras": "100", "bancada": "1"}
    j = api("editor/rodar", PED)
    ok(j.get("estado") == "rodando" and j.get("bancada") is True and j.get("passos") is None,
       f"a bancada começa (bancada, sem número de passos): {j.get('estado')} {j.get('bancada')} {j.get('passos')} {j.get('erro', '')}")
    rid = j.get("inicio")
    j = espera_t(0.05)
    ok(j.get("estado") == "rodando" and j["t"] >= 0.05, f"passa de 5× a janela e segue rodando: t = {j.get('t')} s ({j.get('estado')})")
    r = api("editor/vivo", {"alvo": "u", "valor": 1, "rodada": rid})
    ok(r.get("valor") == 1.0, f"o controle ao vivo mexe na bancada: {r}")
    t_mov = api("editor/rodada")["t"]
    # "Capturar a tela" (o Scope, F5): a janela, o mostrador e a tendência de agora numa gravação na pasta da bancada, que
    # diz de onde veio e com o controle ao vivo daquela hora; a bancada segue; duas capturas, dois arquivos
    time.sleep(0.6)                                       # um quadro depois do movimento
    c1, c2 = api("editor/captura", {}), api("editor/captura", {})
    f1 = Path(caminho(c1.get("arq") or "-")) if c1.get("ok") else None
    ok(c1.get("ok") and c2.get("ok") and c1.get("captura") == 1 and c2.get("captura") == 2 and f1 and f1.name == "scope_bancada_api_captura1.npz"
       and Path(caminho(c2["arq"])).name == "scope_bancada_api_captura2.npz" and c1.get("amostras") == 101 and c2["t"] >= c1["t"] > t_mov,
       f"Capturar a tela: duas capturas na pasta da bancada, da janela inteira (tfim/Δt + 1 = 101 amostras; {c1} / {c2})")
    if f1:
        zc = np.load(f1)
        mc, bc = json.loads(str(zc["meta"])), json.loads(str(zc["bancada"]))
        ok(mc.get("origem") == "captura" and mc.get("captura") == 1 and mc.get("t_captura") == c1["t"] and len(zc["t"]) == mc["bancada"]["janela"] == 101
           and [(v.get("alvo"), v.get("valor")) for v in mc.get("vivos_agora", [])] == [("u", 1.0)]
           and bc["mostrador"]["atual"].get("u") == 1.0 and len(bc["tendencia"]["t0"]) > 0 and mc["bancada"]["t1"] == float(zc["t"][-1]),
           f"a captura diz de onde veio e quando, com o controle ao vivo da hora, o mostrador e a tendência "
           f"({mc.get('origem')}, t = {mc.get('t_captura')}, vivos {mc.get('vivos_agora')}, {len(bc['tendencia']['t0'])} colunas)")
    ok(api("editor/rodada").get("estado") == "rodando", "e a bancada segue rodando depois das capturas")
    j = espera_t(t_mov + 0.1)
    time.sleep(0.6)                                       # ao menos dois quadros depois do movimento (a bancada rápida, a
    # pausar e continuar                                  # mais de 1000 s/s, passa 0,1 s simulado num instante)
    api("editor/pausar", {})
    time.sleep(0.4)
    j1 = api("editor/rodada")
    time.sleep(0.3)
    j2 = api("editor/rodada")
    ok(j1.get("estado") == "pausada" and j1.get("t") == j2.get("t"), f"pausada, o tempo não anda: {j1.get('t')} = {j2.get('t')}")
    api("editor/continuar", {})
    fim = time.time() + 5
    while api("editor/rodada").get("estado") == "pausada" and time.time() < fim:
        time.sleep(0.05)
    j = espera_t(j2["t"] + 0.02)
    ok(j.get("estado") == "rodando" and j["t"] > j2["t"], f"continua de onde parou: {j.get('t')}")
    time.sleep(0.6)                                       # e um quadro inteiro depois de continuar
    api("editor/parar", {})
    j = espera(api("editor/rodada"))
    ok(j.get("estado") == "parada", f"o Parar encerra a bancada ({j.get('estado')} {j.get('erro', '')})")
    r = api("editor/captura", {})
    ok(r.get("ERRO") == 409 and r.get("erro"), f"depois do Parar, capturar a tela é recusado: {r}")
    pastas.append(Path(caminho(j["arquivo"])).parent)
    z = np.load(caminho(j["arquivo"]))
    meta = json.loads(str(z["meta"]))
    t, y = z["t"], z["y"]
    passo_t = np.diff(t)
    ok(len(t) == meta.get("bancada", {}).get("janela") and meta["bancada"].get("t1") == float(t[-1]) and meta["bancada"]["t0"] == float(t[0])
       and t[0] > 0.05 and np.allclose(passo_t, passo_t[0], rtol=1e-6),
       f"a gravação é a última janela inteira e sem emenda: {len(t)} amostras de {t[0]:.4f} a {t[-1]:.4f} s (meta {meta.get('bancada')})")
    # o integrador de u = 1 desde o movimento: y(t) = t − t_mov − Δt/2, com t_mov o passo em que o movimento entrou (o
    # vivos.jsonl; o tempo lido na hora do pedido é só aproximado: o movimento entra no bloco seguinte) e o meio Δt do 1º passo
    # do integrador (trapézio: soma Δt·(1 + 0)/2) — o estado seguiu de um bloco para o outro, através dos saltos e da pausa,
    # sem INIT no meio (um INIT ou uma volta de um bloco tiraria ao menos uma amostra, 1e-4, de y)
    movs = [json.loads(x) for x in (pastas[-1] / "vivos.jsonl").read_text().splitlines()[1:]]
    t_mv = next((m_["t"] for m_ in movs if m_.get("alvo") == "u" and m_.get("valor") == 1.0), None)
    inclin = (y[-1] - y[0]) / (t[-1] - t[0])
    ok(t_mv is not None and t[0] > t_mv and abs(inclin - 1.0) < 1e-6 and abs(y[0] - (t[0] - t_mv)) < 1.5e-5 + 2e-9 * t[0],   # o meio Δt e o arredondamento da soma do t
       f"o estado continua entre os blocos: y sobe 1 V/s ({inclin:.9f}) e vale t − t_mov no começo da janela "
       f"({y[0]:.6f} = {t[0]:.6f} − {t_mv})")
    resumo = (pastas[-1] / "resumo.md").read_text()
    lb = re.search(r"^- (?:Run \(rodada sem fim.*? de (\S+) a (\S+) s;|continuous run \(no end.*? from (\S+) to (\S+) s;)",
                   resumo, re.M)
    t0r, t1r = ([float(x) for x in lb.groups() if x is not None] + [None, None])[:2] if lb else (None, None)
    ok(lb is not None and t0r is not None and abs(t0r - float(t[0])) <= 1e-3 * abs(float(t[0])) + 1e-9
       and abs(t1r - float(t[-1])) <= 1e-3 * abs(float(t[-1])) + 1e-9,
       f"o resumo diz que é a última janela da bancada, de quando a quando: {lb.group(0) if lb else None!r}")
    ok(api("editor/estado").get("simulacao", {}).get("tfim") == tfim_circuito,
       f"o tfim do circuito não muda com a bancada (INITB): {tfim_circuito}")
    ok(not (pastas[-1] / "vivos.jsonl").read_text().count("\n") < 2, "o movimento ficou no vivos.jsonl")

    # 2. com controle em Python: o teto do controle.log e a pausa no erro do código
    COD = ("def passo(t, m, p, e):\n"
           "    print('x' * 300)\n"
           "    if t > 1.5:\n"
           "        raise ValueError('falha de propósito')\n"
           "    return {}\n")
    r = api("editor/controle", {"controle": dict(BASE, ativo=True, codigo=COD, vivos=[])})
    ok("ERRO" not in r, f"o controle com print e erro guardado: {r.get('erro', '')}")
    t_ini = time.monotonic()
    j = api("editor/rodar", dict(PED, nome="bancada_api_ctl"))
    ok(j.get("estado") == "rodando" and j.get("bancada"), f"a bancada com controle começa: {j.get('estado')} {j.get('erro', '')}")
    fim = time.time() + 60
    while time.time() < fim:
        j = api("editor/rodada")
        if j.get("estado") != "rodando":
            break
        time.sleep(0.1)
    taxa_log = 15_000 * 301 / max(time.monotonic() - t_ini, 0.1)   # bytes de print por s de relógio (1,5 s com Ts = 0,1 ms)
    ok(j.get("estado") == "pausada" and (j.get("erro_pausa") or {}).get("erro_controle", {}).get("linha") == 4,
       f"o erro do código pausa a bancada, com a linha: {j.get('estado')} {j.get('erro_pausa')}")
    pasta2 = Path(caminho(j["arquivo"])).parent
    pastas.append(pasta2)
    r = api("editor/continuar", {})
    ok(r.get("ERRO") == 409 and r.get("erro"), f"continuar depois do erro é recusado: {r.get('erro')!r}")
    ok(api("editor/rodada").get("estado") == "pausada", "e a bancada continua pausada (a tela fica)")
    api("editor/parar", {})
    j = espera(api("editor/rodada"))
    ok(j.get("estado") == "erro" and "propósito" in (j.get("erro") or "") and not j.get("erro_pausa"),
       f"o Parar encerra com o erro do código: {j.get('estado')} {j.get('erro')!r}")
    log, log1 = (pasta2 / "controle.log").read_bytes(), pasta2 / "controle.log.1"
    # o servidor olha o tamanho a cada 0,1 s de relógio: cada arquivo passa do teto (2 MB) no máximo o que o código imprime
    # nesse tempo (a margem: 0,3 s, para a máquina carregada); cortado só pelo caminho, sem voltar a posição de escrita, o
    # controle.log teria os ~4,5 MB inteiros
    margem = max(128 << 10, 0.3 * taxa_log)
    ok(len(log) <= (2 << 20) + margem and log1.is_file() and (2 << 20) < log1.stat().st_size <= (2 << 20) + margem,
       f"o controle.log fica no teto de 2 MB (mais ~0,1 s de print, margem {margem / 1e3:.0f} kB): {len(log) / 1e6:.2f} MB, e o "
       f"de antes em controle.log.1 ({log1.stat().st_size / 1e6 if log1.is_file() else 0:.2f} MB)")
    ok(b"[MaiSim]" in log[:64 << 10] and b"controle.log.1" in log[:64 << 10],
       f"o corte é avisado no começo do controle.log: {log[log.find(b'[MaiSim]'):][:60]!r}")
    z = np.load(caminho(j["arquivo"]))
    ok(0 < len(z["t"]) <= 101, f"a janela gravada no Parar, também depois do erro: {len(z['t'])} amostras")

    # 3. o scope ao vivo na bancada (a janela, o mostrador e a tendência no scope, os quadros, o scope que reinicia): no
    # bancada_offline, com o servidor do scope de verdade numa porta só dele (aqui seria o scope de teste, compartilhado:
    # a rodada de mentira ficava nele para os testes seguintes)

    # 4. o CISPR16 (guarda tfim/Δt amostras): a bancada recusa
    r = api("editor/controle", {"controle": BASE})
    cmd("CREATE", "CISPR.1", 40, 10, "CISPR16")
    j = api("editor/rodar", PED)
    ok(j.get("ERRO") == 409 and "CISPR16" in (j.get("erro") or ""), f"com o CISPR16, a bancada é recusada: {j.get('erro')!r}")
    cmd("SETP", "CISPR.1", "enabled", 0)                  # desativado, o Gecko nem o monta: a bancada roda (o servidor e o
    j = api("editor/rodar", PED)                          # INITB do Gecko, os dois, deixam passar)
    if j.get("estado") == "rodando":
        espera_t(1e-3)
    jr = api("editor/rodada")
    ok(j.get("estado") == "rodando" and jr.get("estado") == "rodando" and jr.get("t", 0) > 0,
       f"com o CISPR16 desativado, a bancada roda: {jr.get('estado')} em t = {jr.get('t')} {j.get('erro') or jr.get('erro') or ''}")
    if jr.get("estado") in ("rodando", "pausada", "preparando"):
        api("editor/parar", {})
    j = espera(api("editor/rodada"))
    if j.get("arquivo"):
        pastas.append(Path(caminho(j["arquivo"])).parent)
    cmd("DELETE", "CISPR.1")

    # 5. a janela curta em quadros: cada amostra é um passo (m = 1); sem os quadros, cada passo passaria pelo Python e a
    # bancada andaria uma fração da janela longa (só o Gecko, com as amostras esparsas)
    cmd("SETP", "CONST.1", "const", 1.0)                 # y(t) = t desde o começo
    def velocidade(ped, segundos=2.5):
        j = api("editor/rodar", ped)
        if j.get("estado") != "rodando":
            return 0.0, j
        espera_t(1e-3)
        a, ta = api("editor/rodada")["t"], time.monotonic()
        time.sleep(segundos)
        b, tb = api("editor/rodada")["t"], time.monotonic()
        return (b - a) / (tb - ta), j
    def compara(curta, longa, v_longa):
        """A velocidade da janela curta contra a da longa, e a da longa. As duas são medidas em momentos diferentes: com o
        computador ocupado numa delas, a conta dava menos da metade; aí o par é medido de novo, até duas vezes."""
        v_curta, j = velocidade(curta)
        for _ in range(2):
            if v_curta >= 0.5 * v_longa:
                break
            for ped in (longa, curta):
                api("editor/parar", {})
                pastas.append(Path(caminho(espera(api("editor/rodada"))["arquivo"])).parent)
                v_longa, v_curta = (velocidade(ped)[0], v_curta) if ped is longa else (v_longa, velocidade(ped)[0])
        return v_curta, v_longa
    LONGA = {"dt": "1e-06", "tfim": "2", "nome": "bancada_longa_api", "amostras": "100", "bancada": "1"}
    LONGA_C = dict(LONGA, nome="bancada_longa_ctl_api")
    v_longa, j = velocidade(LONGA)
    ok(v_longa > 0, f"a bancada de janela longa começou e anda: {v_longa:.3g} s/s" + ("" if v_longa > 0 else f" ({j})"))
    api("editor/parar", {})
    j = espera(api("editor/rodada"))
    pastas.append(Path(caminho(j["arquivo"])).parent)
    vistos = {"quadro": [], "dados": 0, "inicio": None, "rodadas": set()}
    def escuta(prazo):                                    # o scope ao vivo, se o simulador publica nele (o de teste, não)
        try:
            with urllib.request.urlopen(SC + "eventos", timeout=5) as f:
                fim, ev = time.time() + prazo, None
                while time.time() < fim:
                    linha = f.readline().decode()
                    if linha.startswith("event: "):
                        ev = linha[7:].strip()
                    elif linha.startswith("data: ") and ev == "inicio":
                        vistos["inicio"] = json.loads(linha[6:]).get("rotulo")
                        vistos["rodadas"].add(vistos["inicio"])
                    elif linha.startswith("data: ") and vistos["inicio"] == "bancada_quadros_api":
                        if ev == "quadro":
                            vistos["quadro"].append(json.loads(linha[6:]))
                        elif ev == "dados":
                            vistos["dados"] += 1
        except OSError:
            pass
    th = threading.Thread(target=escuta, args=(5.0,), daemon=True)
    th.start()
    v_curta, v_longa = compara({"dt": "1e-06", "tfim": "0.001", "nome": "bancada_quadros_api", "amostras": "1000", "bancada": "1"}, LONGA, v_longa)
    ok(v_curta > 0 and v_curta >= 0.5 * v_longa, f"a janela curta (1 ms, um passo por amostra) anda como a longa: {v_curta:.2f} contra {v_longa:.2f} s/s")
    api("editor/parar", {})
    j = espera(api("editor/rodada"))
    pastas.append(Path(caminho(j["arquivo"])).parent)
    z = np.load(caminho(j["arquivo"]))
    meta = json.loads(str(z["meta"]))
    t, y = z["t"], z["y"]
    passo_t = np.diff(t)
    ok(len(t) == meta["bancada"]["janela"] and np.allclose(passo_t, 1e-6, rtol=1e-6) and t[0] > 0.1,
       f"a gravação é um quadro inteiro, sem emenda: {len(t)} amostras a cada {passo_t[0]:.3g} s, de {t[0]:.6f} a {t[-1]:.6f}")
    ok(abs((y[-1] - y[0]) - (t[-1] - t[0])) < 1e-9 and abs(y[0] - t[0]) < 1.5e-6,   # o integrador: meio Δt atrás
       f"o estado segue através dos saltos (andados sem ler): y = t no quadro gravado (y0 = {y[0]:.6f}, t0 = {t[0]:.6f})")
    # com controle em Python (Ts = 100 passos): na janela curta, cada passo é uma amostra de dentro do Ts; no salto o Ts
    # segue (o controle roda a cada Ts), só sem as de dentro
    r = api("editor/controle", {"controle": dict(BASE, ativo=True, vivos=[], codigo="def passo(t, m, p, e):\n    return {}\n")})
    ok("ERRO" not in r, f"o controle em Python guardado: {r.get('erro', '')}")
    v_longa_c, j = velocidade(LONGA_C)
    ok(v_longa_c > 0, f"com controle, a bancada de janela longa começou e anda: {v_longa_c:.3g} s/s" + ("" if v_longa_c > 0 else f" ({j})"))
    api("editor/parar", {})
    pastas.append(Path(caminho(espera(api("editor/rodada"))["arquivo"])).parent)
    v_curta_c, v_longa_c = compara({"dt": "1e-06", "tfim": "0.001", "nome": "bancada_quadros_ctl_api", "amostras": "1000", "bancada": "1"}, LONGA_C, v_longa_c)
    ok(v_curta_c > 0 and v_curta_c >= 0.5 * v_longa_c, f"com controle em Python, a janela curta anda como a longa: {v_curta_c:.3g} contra {v_longa_c:.3g} s/s")
    api("editor/parar", {})
    j = espera(api("editor/rodada"))
    pastas.append(Path(caminho(j["arquivo"])).parent)
    z = np.load(caminho(j["arquivo"]))
    meta_c = json.loads(str(z["meta"]))
    t, y = z["t"], z["y"]
    ok(j.get("estado") == "parada" and len(t) == meta_c["bancada"]["janela"] and np.allclose(np.diff(t), 1e-6, rtol=1e-6)
       and abs((y[-1] - y[0]) - (t[-1] - t[0])) < 1e-9 and abs(y[0] - t[0]) < 1.5e-6,
       f"com controle, a gravação é um quadro inteiro e o estado segue através dos saltos: {len(t)} amostras a cada "
       f"{np.diff(t).min():.4g}–{np.diff(t).max():.4g} s, y0 = {y[0]:.6f}, t0 = {t[0]:.6f}, "
       f"Δy − Δt = {(y[-1] - y[0]) - (t[-1] - t[0]):.3g} ({j.get('estado')} {j.get('erro', '')})")
    api("editor/controle", {"controle": BASE})
    th.join()
    if "bancada_quadros_api" in vistos["rodadas"]:      # o simulador publica neste scope: os quadros chegaram inteiros
        qs = vistos["quadro"]
        inteiros = all(len(q["t"]) == meta["bancada"]["janela"] and np.allclose(np.diff(q["t"]), 1e-6, rtol=1e-4) for q in qs)
        ok(len(qs) >= 4 and inteiros and all(b["t"][0] > a["t"][-1] for a, b in zip(qs, qs[1:])),
           f"o scope recebeu {len(qs)} quadros, cada um a tela inteira e sem emenda, um depois do outro ({vistos['dados']} lotes de dados)")
    else:
        print("--    o simulador de teste não publica no scope: os quadros no scope são conferidos no bancada_offline, com o servidor do scope numa porta só dele")
finally:
    if api("editor/rodada").get("estado") in ("rodando", "pausada"):
        api("editor/parar", {})
        espera(api("editor/rodada"))
    for p in pastas:
        shutil.rmtree(p, ignore_errors=True)
    api("editor/novo", {"modo": "descartar"})

print(f"\n{total - falhas}/{total} OK")
raise SystemExit(1 if falhas else 0)
