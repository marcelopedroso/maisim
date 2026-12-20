"""Da bancada para o artigo (F5b; instância de teste 7201). "Gravar daqui": os próximos segundos simulados da bancada em
resolução cheia, numa pasta de rodada à parte (<data>_<nome>_trecho<N>, com o circuito, o controle, os movimentos e o
resumo): contíguos (a bancada não salta entre quadros enquanto grava), um de cada vez, com limite de amostras, e o Parar no
meio grava o que veio, marcado incompleto. "Virar rodada": a posição de agora de cada controle ao vivo vira o valor do
circuito (Ctrl+Z desfaz) e a bancada para; a rodada com fim, de t = 0, sai do .ipes sozinho; o "por cima" dela não leva os
trechos."""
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
RODADAS = Path.home() / ".cache/maisim_teste/rodadas"
CIRC = Path.home() / ".cache/maisim_teste/circuitos"
NOME = "bancada_artigo"


def le_npz(arq):
    z = np.load(caminho(arq))
    return json.loads(str(z["meta"])), {k: z[k] for k in z.files if k not in ("meta", "bancada")}


def pastas_de(sufixo=""):
    return sorted(d for d in RODADAS.glob(f"*_{NOME}{sufixo}") if d.is_dir())


def espera_trechos(n, prazo=60):
    fim = time.time() + prazo
    j = api("editor/rodada")
    while len(j.get("trechos") or []) < n and time.time() < fim:
        time.sleep(0.1)
        j = api("editor/rodada")
    return j


def final_y(tfim="0.01"):
    """Uma rodada com fim (de t = 0), como a página roda depois do Virar rodada; devolve (rodada, y no fim)."""
    j = espera(api("editor/rodar", {"dt": "1e-05", "tfim": tfim, "nome": NOME, "amostras": "100", "bancada": "0", "por_cima": "1"}))
    if j.get("estado") != "fim":
        return j, float("nan")
    _, d = le_npz(j["arquivo"])
    return j, float(d["y"][-1])


antes = set(RODADAS.glob(f"*_{NOME}*"))
try:
    api("editor/novo", {"modo": "descartar"})
    for a in (("CONST.1", 10, 10, "CONST"), ("INT.1", 20, 10, "INT")):
        cmd("CREATE", *a)
    for op, a in (("OUTNODE", ("CONST.1", 0, "u")), ("INNODE", ("INT.1", 0, "u")), ("OUTNODE", ("INT.1", 0, "y")),
                  ("SETP", ("CONST.1", "const", 0.0)), ("SETP", ("INT.1", "a1", 1.0))):
        cmd(op, *a)
    BASE = {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "acionamentos": [], "controladores": [],
            "atraso": {"modo": "logo", "tempo": 0}, "vivos": [{"alvo": "u", "tipo": "botao", "min": 0, "max": 2, "passo": 0.5}]}
    ok("ERRO" not in api("editor/controle", {"controle": BASE}), "o controle ao vivo do u guardado")
    sv = api("editor/salvar", {"nome": NOME, "pasta": "circuitos", "sobrescrever": True})   # com nome: o "por cima" vale para ele
    ok("ERRO" not in sv, f"o circuito salvo com nome ({sv.get('erro', '')})")

    r = api("editor/gravar_daqui", {"segundos": 0.01})
    ok(r.get("ERRO") == 409 and r.get("erro"), f"sem bancada, Gravar daqui é recusado: {r.get('erro')}")
    r = api("editor/virar_rodada", {})
    ok(r.get("ERRO") == 409 and r.get("erro"), f"sem bancada, Virar rodada é recusado: {r.get('erro')}")

    # 1. Gravar daqui: 0,05 s com intervalo de amostra de 1e-4 (tfim 0,01 / 100) são 501 amostras, contíguas (a bancada não
    # salta entre quadros enquanto grava), numa pasta de rodada à parte, com o circuito, o controle e os movimentos
    PED = {"dt": "1e-05", "tfim": "0.01", "nome": NOME, "amostras": "100", "bancada": "1"}
    j = api("editor/rodar", PED)
    rid = j.get("inicio")
    ok(j.get("estado") == "rodando" and j.get("bancada") is True, f"a bancada começa ({j.get('estado')} {j.get('erro', '')})")
    espera_t(0.02)
    ok(api("editor/vivo", {"alvo": "u", "valor": 1, "rodada": rid}).get("valor") == 1.0, "o u vai a 1")
    time.sleep(0.6)
    for ruim, diz in ((0, "zero"), (-1, "negativo"), ("abc", "texto"), (None, "vazio")):
        r = api("editor/gravar_daqui", {"segundos": ruim})
        ok(r.get("ERRO") == 409 and r.get("erro"), f"segundos {diz}: recusado ({r.get('erro')})")
    r = api("editor/gravar_daqui", {"segundos": 1000})
    ok(r.get("ERRO") == 409 and "1000000" in r.get("erro", "").replace(".", "").replace(" ", ""),
       f"segundos demais (1e7 amostras): recusado, com o máximo ({r.get('erro')})")
    g = api("editor/gravar_daqui", {"segundos": 0.05})
    g2 = api("editor/gravar_daqui", {"segundos": 0.05})
    jg = api("editor/rodada")
    ok(g.get("ok") and g.get("trecho") == 1 and g.get("amostras") == 501, f"o pedido: o trecho 1, de 501 amostras ({g})")
    ok(g2.get("ERRO") == 409 and g2.get("erro"), f"um de cada vez: o segundo pedido é recusado ({g2.get('erro')})")
    ok((jg.get("gravando") or {}).get("n") == 1 or len(jg.get("trechos") or []) == 1, f"a rodada diz que grava ({jg.get('gravando')})")
    feitos = []                                           # o andamento: os segundos já gravados, de 0 até o pedido
    for _ in range(200):
        gg = api("editor/rodada").get("gravando")
        if not gg:
            break
        feitos.append(gg.get("feito"))
        time.sleep(0.02)
    ok(all(isinstance(x, float) and 0 <= x <= 0.05 + 1e-9 for x in feitos) and feitos == sorted(feitos),
       f"o andamento só sobe, de 0 até os segundos pedidos ({len(feitos)} leituras: {feitos[:1]}…{feitos[-1:]})")
    j = espera_trechos(1)
    t1 = (j.get("trechos") or [{}])[0]
    ok(t1.get("n") == 1 and t1.get("completo") is True and not j.get("gravando") and j.get("estado") == "rodando",
       f"o trecho 1 pronto, a bancada segue ({t1}, {j.get('estado')})")
    if t1.get("arq"):
        m1, d1 = le_npz(t1["arq"])
        pt = Path(caminho(t1["arq"])).parent
        tt = d1["t"]
        ok(len(tt) == 501 and np.allclose(np.diff(tt), 1e-4, rtol=1e-6) and abs(tt[0] - t1["t0"]) < 1e-12 and abs(tt[-1] - t1["t1"]) < 1e-12,
           f"501 amostras contíguas, sem salto (de {tt[0]:.5f} a {tt[-1]:.5f} s)")
        incl = np.diff(d1["y"]) / np.diff(tt)
        ok(np.allclose(incl, 1.0, atol=1e-6) and np.allclose(d1["u"], 1.0), f"o integrador de u = 1: inclinação 1 o trecho inteiro ({incl.min():.6f}…{incl.max():.6f})")
        ok(m1.get("origem") == "trecho" and m1["trecho"].get("n") == 1 and m1["trecho"].get("completo") is True and "bancada" not in m1
           and m1["trecho"].get("bancada") == Path(caminho(j["arquivo"])).parent.name and m1.get("rotulo") == NOME
           and [(v.get("alvo"), v.get("valor")) for v in m1.get("vivos_agora", [])] == [("u", 1.0)],
           f"o meta diz que é o trecho 1, de qual bancada, com o controle ao vivo da hora ({m1.get('origem')}, {m1.get('trecho')})")
        nomes = {f.name for f in pt.iterdir()}
        ok(re.fullmatch(rf"\d{{4}}-\d\d-\d\d_\d{{6}}_{NOME}_trecho1", pt.name) and {f"{NOME}.ipes", "vivos.jsonl", "resumo.md", f"scope_{NOME}.npz"} <= nomes,
           f"a pasta do trecho: o circuito, os movimentos e o resumo ({pt.name}: {sorted(nomes)})")
        ok("trecho 1" in (pt / "resumo.md").read_text(encoding="utf-8"), "o resumo diz que é um trecho da bancada")

    # 2. o Parar no meio de um trecho: ele vai com o que gravou, marcado incompleto
    g = api("editor/gravar_daqui", {"segundos": 90})
    ok(g.get("ok") and g.get("trecho") == 2, f"o trecho 2 (90 s) começa ({g.get('erro', '')})")
    time.sleep(0.5)
    api("editor/parar", {})
    j = espera(api("editor/rodada"))
    j = espera_trechos(2)
    t2 = (j.get("trechos") or [{}, {}])[-1]
    ok(j.get("estado") == "parada" and t2.get("n") == 2 and t2.get("completo") is False and t2.get("t1", 0) > t2.get("t0", 0),
       f"o Parar no meio: o trecho 2 vai incompleto ({t2})")
    if t2.get("arq"):
        m2, _ = le_npz(t2["arq"])
        ok(m2["trecho"].get("completo") is False and "Parar" in (Path(caminho(t2["arq"])).parent / "resumo.md").read_text(encoding="utf-8"),
           "o meta e o resumo dizem que parou antes")
    r = api("editor/gravar_daqui", {"segundos": 0.01})
    ok(r.get("ERRO") == 409, "depois do Parar, Gravar daqui é recusado")

    # 3. Virar rodada: a posição de agora do u (1,5) vira o CONST do circuito; a bancada para; a rodada com fim, de t = 0,
    # dá y(tfim) = 1,5 · tfim: o resultado sai do .ipes. O Ctrl+Z desfaz (y = 0). E o "por cima" da rodada com fim não
    # leva os trechos (nem a bancada, se ela tiver capturas)
    j = api("editor/rodar", PED)
    rid = j.get("inicio")
    espera_t(0.02)
    api("editor/vivo", {"alvo": "u", "valor": 1.5, "rodada": rid})
    time.sleep(0.6)
    v = api("editor/virar_rodada", {})
    ok("ERRO" not in v and v.get("posicoes") == [{"alvo": "u", "valor": 1.5}] and (v.get("rodada") or {}).get("estado") == "parada",
       f"virar rodada: as posições e a bancada parada ({v.get('posicoes')}, {(v.get('rodada') or {}).get('estado')}, {v.get('erro', '')})")
    trechos_antes = pastas_de("_trecho1") + pastas_de("_trecho2")
    jf, yf = final_y()
    ok(jf.get("estado") == "fim" and abs(yf - 1.5 * (0.01 - 0.5e-5)) < 1e-9,                # (o integrador começa meio Δt depois)
       f"a rodada com fim, de t = 0: y(0,01) = 1,5 × (0,01 − Δt/2) = {yf:.7f}")
    ok(all(p.exists() for p in trechos_antes) and len(trechos_antes) == 2,
       f"o 'por cima' da rodada com fim não levou os trechos ({[p.name for p in trechos_antes]}; substituídas {jf.get('substituidas')})")
    api("editor/desfazer", {})
    _, y0 = final_y()
    ok(abs(y0) < 1e-9, f"o Ctrl+Z desfaz o Virar rodada: y = {y0}")

    # 4. Virar rodada com um potenciômetro (o divisor do potenciometro_api) e um CONST: as duas posições vão para o circuito;
    # o Ctrl+Z volta as duas
    api("editor/novo", {"modo": "descartar"})
    u = api("editor/ci", {"acao": "inserir", "id": "POT", "x": 20, "y": 10, "folha": "0"}).get("inserido")
    api("editor/pot", {"nome": u, "folha": "0", "R": 1e3, "pos": 25})
    for k, t in enumerate({e["nome"]: e for e in api("editor/estado")["folhas"]["0"]["elementos"]}[u]["terminais"]):
        cmd("INNODE", u, k, {"A": "a", "W": "w", "B": "gnd"}[t["interno"]])
    cmd("CREATE", "U.1", 4, 30, "U"); cmd("SETP", "U.1", "type", 401); cmd("SETP", "U.1", "uDC", 10.0)
    cmd("INNODE", "U.1", 0, "a"); cmd("OUTNODE", "U.1", 0, "gnd")
    cmd("CREATE", "C.1", 12, 30, "C"); cmd("SETP", "C.1", "C", 1e-9); cmd("INNODE", "C.1", 0, "w"); cmd("OUTNODE", "C.1", 0, "gnd")
    cmd("CREATE", "VOLT.1", 30, 40, "VOLT"); cmd("OUTNODE", "VOLT.1", 0, "v_w")
    api("editor/mede", {"nome": "VOLT.1", "tipo": "V", "no1": "w", "no2": "gnd"})
    cmd("CREATE", "CONST.1", 10, 50, "CONST"); cmd("OUTNODE", "CONST.1", 0, "k"); cmd("SETP", "CONST.1", "const", 0.0)
    api("editor/controle", {"controle": dict(BASE, vivos=[{"alvo": u, "tipo": "botao", "min": 0, "max": 100, "passo": 0.5, "unidade": "%"},
                                                         {"alvo": "k", "tipo": "botao", "min": 0, "max": 2, "passo": 0.5}])})
    j = api("editor/rodar", {"dt": "1e-06", "tfim": "2e-4", "nome": NOME, "amostras": "200", "bancada": "1"})
    rid = j.get("inicio")
    ok(j.get("estado") == "rodando", f"a bancada do divisor começa ({j.get('estado')} {j.get('erro', '')})")
    espera_t(1e-3)
    api("editor/vivo", {"alvo": u, "valor": 80, "rodada": rid, "seq": 1})
    api("editor/vivo", {"alvo": "k", "valor": 0.5, "rodada": rid, "seq": 1})
    time.sleep(0.6)
    v = api("editor/virar_rodada", {})
    p_ = api(f"editor/pot?nome={u}&folha=0")
    ok("ERRO" not in v and sorted((q["alvo"], q["valor"]) for q in v.get("posicoes", [])) == sorted([(u, 80.0), ("k", 0.5)]) and p_ == {"R": 1e3, "pos": 80.0},
       f"virar rodada com potenciômetro: as posições ({v.get('posicoes')}) e o cursor no circuito ({p_}) {v.get('erro', '')}")
    jf = espera(api("editor/rodar", {"dt": "1e-06", "tfim": "2e-4", "nome": NOME, "amostras": "200", "bancada": "0"}))
    if jf.get("estado") == "fim":
        _, d = le_npz(jf["arquivo"])
        ok(abs(float(d["v_w"][-1]) - 10 * 0.2) < 1e-3 and abs(float(d["k"][-1]) - 0.5) < 1e-12,
           f"a rodada com fim: V_W = {float(d['v_w'][-1]):.5f} V (cursor em 80 %: 10 · 0,2) e k = {float(d['k'][-1])}")
    else:
        ok(False, f"a rodada com fim do divisor: {jf.get('estado')} {jf.get('erro', '')}")
    api("editor/desfazer", {})
    ok(api(f"editor/pot?nome={u}&folha=0") == {"R": 1e3, "pos": 25.0}, "o Ctrl+Z volta o cursor de antes do Virar rodada (25 %)")
finally:
    if api("editor/rodada").get("estado") in ("rodando", "pausada"):
        api("editor/parar", {})
        espera(api("editor/rodada"))
    for d in set(RODADAS.glob(f"*_{NOME}*")) - antes:
        shutil.rmtree(d, ignore_errors=True)
    for ext in (".ipes", ".controle.json", ".aparencia.json"):
        (CIRC / f"{NOME}{ext}").unlink(missing_ok=True)
    api("editor/novo", {"modo": "descartar"})

print(f"\n{total - falhas}/{total} OK")
raise SystemExit(1 if falhas else 0)
