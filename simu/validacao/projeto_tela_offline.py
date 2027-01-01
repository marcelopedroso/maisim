"""As contas da tela de projeto do controle (simu/projeto_controle.py), sem a instância de teste, sobre os exemplos de verdade:
- em cada exemplo, ou sai a planta com o Bode, o lugar das raízes e o degrau, ou um motivo escrito (nunca um erro do Python);
- a planta tirada do desenho é a do mesmo circuito escrito à mão no maisim_control;
- os ganhos do painel são os que o exemplo diz ter, e os que a tela manda escrever voltam a dar o mesmo projeto;
- como o código chega à chave: um CONST no GATE, um CONST contra a portadora, um pulso fixo (vira CONST) ou nada disso;
- a cascata: nos exemplos, as duas malhas ou o motivo; os nomes dos ganhos, os limites, a malha à vista, os erros da interna;
- o que fica guardado com o circuito (a chave "projeto") só aceita o conhecido; a planta digitada; os instantes de um pulso lento."""
import json, math, os, re, sys, tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[2]
TMP = tempfile.mkdtemp(prefix="projeto_tela_")
os.environ.update(MAISIM_DADOS=TMP, MAISIM_PORTA_PAGINA="1", MAISIM_PORTA_SIMU="1", MAISIM_PORTA_SCOPE="1")
sys.path[:0] = [str(R / "config"), str(R / "simu"), str(R / "simu/script_api")]
import numpy as np  # noqa: E402
import ipes  # noqa: E402
import servidor as sv  # noqa: E402
import projeto_controle as pc  # noqa: E402
import maisim_control as mc  # noqa: E402

falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t)
    falhas += not c


def dados(nome, muda=None):
    p = R / "exemplos" / f"exemplo_{nome}.ipes"
    r, q = ipes.monta(str(p)), p.with_name(p.stem + ".controle.json")
    c = {**sv.controle_padrao(), **(json.loads(q.read_text(encoding="utf-8")) if q.is_file() else {})}
    if muda:
        muda(r, c)
    return r, c, sv.atuadores_disponiveis(r), sv.redes_basicas, sv.ts_do_pwm(c["parametros"]), sv.ts_efetivo(c)


def pede(nome, muda=None, **pedido):
    a = pc.calcula(pedido, *dados(nome, muda))
    json.dumps(a, allow_nan=False)                       # o JSON do navegador não lê NaN nem Infinity
    return a


# 1. todos os exemplos com chave, com os ganhos dados (a sugestão, mais demorada, tem o teste dela no maisim_control)
com, sem, tortos = [], {}, []
for p in sorted((R / "exemplos").glob("exemplo_*.ipes")):
    n = p.stem.removeprefix("exemplo_")
    try:
        a = pede(n, modo="projeto", tipo="type3", fc=300, pm=50)
        if a.get("erro"):
            sem[n] = a["erro"]
            tortos += [n] if "projeto." in a["erro"] or "{" in a["erro"] else []
        else:
            tortos += [] if a["bode"]["f"] and a["raizes"]["ramos"] and a["degrau"]["t"] and a["painel"]["parametros"] else [n]
        com += [n] if a.get("planta") else []
    except Exception as e:  # noqa: BLE001
        tortos.append(f"{n}: {type(e).__name__} {e}")
ok(not tortos and {"buck", "boost", "buck_boost", "buck_termico", "controle_pi", "controle_pwm", "ponte_h_cc"} <= set(com),
   f"os exemplos: {len(com)} com a planta tirada do desenho ({', '.join(com)}); os outros, com o motivo escrito {tortos or ''}")
ok(all(sem.get(n) for n in ("motor_cc", "pmsm", "uc3844_flyback", "tca785_ponte")), f"motor, máquina, transformador e tiristor: \"{sem.get('uc3844_flyback', '')[:80]}\"")

# 2. a planta do desenho contra a mesma escrita à mão
a = pede("buck_compensador")
mao = mc.circuit([("V", "V1", "in", "0", 48.0), ("S", "S1", "in", "x", 0.01), ("D", "D1", "0", "x", 0.01, 0.6), ("L", "L1", "x", "o", 1e-3), ("C", "C1", "o", "0", 100e-6), ("R", "R1", "o", "0", 10.0)],
                 "S1", "o", target=24.0)
desenho = lambda f: np.polyval(a["planta"]["num"], 2j * np.pi * f) / np.polyval(a["planta"]["den"], 2j * np.pi * f)  # noqa: E731
dif = max(abs(desenho(f) / mao([f])[0] - 1) for f in (10.0, 300.0, 503.0, 2e3, 2e4))
ok(dif < 5e-3 and abs(a["planta"]["ponto"]["d"] - mao.point["duty"]) < 1e-3, f"a planta do desenho é a do circuito escrito à mão (diferença até {100 * dif:.2f} %), com d = {a['planta']['ponto']['d']:.4f}")

# 3. os ganhos do painel, e a volta
m = a["margens"]
ok(a["modo"] == "painel" and a["painel"]["igual"] and abs(m["fc"] - 2500) < 2 and abs(m["pm"] - 55) < 0.05 and abs(m["gm"] - 4.31) < 0.02,
   f"os ganhos do exemplo dão o projeto que ele diz: {m['fc']:.0f} Hz, {m['pm']:.1f} graus, {m['gm']:.2f} vezes")
b = pede("buck_compensador", modo="projeto", tipo="type3", fc=2500, pm=55, fp=30000)
ok(b["painel"]["igual"] and not b["painel"]["troca_forma"], "projetar com os mesmos números dá os mesmos ganhos: sincronizado")
d = pede("buck_compensador", modo="projeto", tipo="type3", fc=1800, pm=60, fp=30000)
def poe(r, c):  # noqa: E302
    v = {q["nome"]: q["valor"] for q in d["painel"]["parametros"]}
    c["parametros"] = [{**q, "valor": v.get(q["nome"], q["valor"])} for q in c["parametros"]]
e = pede("buck_compensador", poe)
ok(not d["painel"]["igual"] and e["modo"] == "painel" and abs(e["margens"]["fc"] - 1800) < 1 and abs(e["margens"]["pm"] - 60) < 0.05, "outros números: diferentes do painel; escritos nele, dão o projeto pedido")
k = pede("buck_compensador", k=2.0)
ok(not k["painel"]["igual"] and abs(k["compensador"]["ki"] / a["compensador"]["ki"] - 2) < 1e-4 and abs(k["margens"]["gm"] / m["gm"] - 0.5) < 1e-3, "o dobro do ganho: o ki dobra e a margem de ganho cai pela metade")
lim = a["raizes"]["limite"]
ok(abs(lim / m["gm"] - 1) < 1e-3 and not pede("buck_compensador", k=1.02 * lim)["margens"]["estavel"] and pede("buck_compensador", k=0.98 * lim)["margens"]["estavel"],
   f"o limite do lugar das raízes ({lim:.2f} vezes) é a margem de ganho, e separa o estável do instável")
v = pede("controle_pwm")
ok(v["planta"]["vbase"] > 0 and v["margens"]["estavel"] and v["painel"]["forma"] == "pi" and pede("controle_pwm", modo="projeto", tipo="type2", fc=300, pm=60)["painel"]["troca_forma"],
   f"um PI que entrega volts é dividido pelo barramento ({v['planta']['vbase']:.0f} V); outro tipo pede o módulo compensador")

# 4. como o código chega à chave
def gerador(r, c):  # o pulso fixo no GATE: sem o CONST e o comparador, o SIGNAL retangular com o nome da rede da chave
    f = r["folhas"]["0"]
    f["elementos"] = [q for q in f["elementos"] if q["nome"] not in ("CONST.1", "GE.1")]
    f["fios"] = [q for q in f["fios"] if q["dom"] != "CONTROL"]
    s = next(q for q in f["elementos"] if q["nome"] == "SIGNAL.1")
    s["par"].update(typQuelle=404.0, tastverhaeltnis=0.4)
    s["saidas"], s["terminais"][0]["rotulo"] = ["g"], "g"
simples = dict(modo="projeto", tipo="pi", fc=50, pm=60)
aciona = {n: pede(n, **simples)["planta"].get("aciona") for n in ("buck_compensador", "buck", "buck_pi_blocos")}
g = pede("buck", gerador, **simples)
ok(aciona["buck_compensador"] == {"modo": "pwm", "nome": "g"} and aciona["buck"] == {"modo": "d", "nome": "d", "faixa": [0.0, 1.0]} and aciona["buck_pi_blocos"] is None,
   "o CONST no GATE (o PWM no código), o CONST contra a portadora (a razão cíclica) e o controle em blocos (nada a criar)")
ok(g["planta"]["aciona"]["modo"] == "troca" and g["planta"]["aciona"]["gerador"] == "SIGNAL.1" and abs(g["planta"]["ponto"]["d"] - 0.4) < 1e-9, "um pulso fixo no GATE: o ponto é o dele (d = 0,4), e ele vira o CONST")

# 4b. muitas chaves: o par da perna é a complementar, a que só divide o barramento não; e a frase diz o que fazer
t = pede("inversor_trifasico", **simples)
est = {q["nome"]: q["estado"] for q in t["opcoes"].get("outras") or []}
ok(len(est) == 5 and [n for n, q in est.items() if q == "complementar"] == ["S.4"], f"o inversor de seis chaves: só o par da mesma perna é complementar ({est})")
ok("6 chaves" in t["erro"] and "Vcc / (L s + R)" in t["erro"] and not t["ver_outras"], f"e a tela diz o que fazer: \"{t['erro'][-92:]}\"")
t = pede("inversor_trifasico", fonte="digitada", num="400", den="0.01 s + 10", Ts=1e-4, atraso=1e-4, modo="projeto", tipo="pi", fc=400, pm=60)
ok(not t.get("erro") and abs(t["margens"]["fc"] - 400) < 0.1 and abs(t["margens"]["pm"] - 60) < 0.01, "a planta de uma fase, digitada: o PI sai com o cruzamento e a margem pedidos")
h = {n: {q["nome"]: q["estado"] for q in pede(n, **simples)["planta"]["outras"]} for n in ("ponte_h_cc", "inversor_ponte_completa", "inversor_meia_ponte")}
ok(all(set(q.values()) == {"complementar"} for q in h.values()) and h["ponte_h_cc"].keys() == {"S.2", "S.3"}, f"nas pontes, as outras são o par das comandadas, mesmo com a f.c.e.m. no meio ({h['ponte_h_cc']})")

# 5. a planta digitada, as recusas e o que fica guardado
t = pede("motor_cc", fonte="digitada", num="48", den="1 + 1e-4 s + 1e-7 s^2", Ts=1e-5, atraso=1e-5, modo="projeto", tipo="type3", fc=2000, pm=55)
ok(t["planta"]["den"] == [1e-7, 1e-4, 1.0] and abs(t["margens"]["fc"] - 2000) < 0.1 and abs(t["margens"]["pm"] - 55) < 0.01, "a planta digitada, mesmo com um circuito que não dá planta aberto")
ruins = [pede("buck", fonte="digitada", **q).get("erro") for q in ({"num": "", "den": ""}, {"num": "__import__('os')", "den": "1"}, {"num": "1", "den": "s", "fc": "x"}, {"num": "1", "den": "s+1", "fc": -5}, {"num": "s^2", "den": "s+1"})]
ok(all(isinstance(q, str) and q and "projeto." not in q for q in ruins), f"o que não dá vira frase: \"{ruins[0]}\"; \"{ruins[2]}\"")
g = pc.limpa({"modo": "projeto", "tipo": "type3", "fc": 2500, "pm": float("nan"), "digital": True, "k": 3, "num": "4" * 400, "comando": "chave:S.1", "estados": {"S.2": "aberta", "S.3": "x"}, "outra": 1, "fonte": "rede"})
ok(g == {"modo": "projeto", "tipo": "type3", "fc": 2500.0, "digital": True, "comando": "chave:S.1", "estados": {"S.2": "aberta"}} and pc.limpa([1]) == {}, "guardado com o circuito: só o conhecido")
r = dados("buck_compensador")[0]
ok(pc.bordas(r, 1e5, 2e-3, 7e-3) == [4e-3] and [round(x, 6) for x in pc.bordas(r, 1e5, 4e-3, 21e-3)] == [0.012, 0.02] and pc.bordas(r, 200.0, 0, 1) == [],
   "a carga que entra em 4 ms encerra a comparação com o calculado; o pulso rápido (o PWM) não conta")
ok(math.isclose(a["degrau"]["tamanho"], 0.2) and a["referencia"] == "v_ref" and a["degrau"]["y"][0] == 24.0, "o degrau mostrado é o do acionamento do painel: v_ref, 0,2 V a partir de 24 V")

# 6. a comparação com a rodada, sobre rodadas feitas aqui com a própria conta (o degrau calculado, com e sem o que atrapalha)
r, c, atu, redes, pwm, Ts = dados("buck_compensador")
par = {q["nome"]: q["valor"] for q in c["parametros"]}
def rodada(tempo=lambda t: 0 * t, dt=1e-8, t0=2e-3, sinal=None):  # noqa: E302
    t = np.arange(0, 7e-3, 1e-6)
    y = 24.0 + np.interp(t - t0, a["degrau"]["t"], np.array(a["degrau"]["y"]) - 24.0, left=0.0) + tempo(t)
    meta = {"dt_gecko": dt, "rotulo": "teste", "acionamentos": [{"t": t0, "alvo": "p:v_ref", "valor": 24.2}] if sinal is None else sinal, "controle": {"parametros": par, "Ts": Ts}}
    np.savez(TMP + "/r.npz", t=t, v_o=y, meta=json.dumps(meta))
    return pc.compara(TMP + "/r.npz", {}, r, c, atu, redes, pwm, Ts)
q = rodada()
ok(q["rel"] < 0.01 and not q["avisos"] and abs(q["tamanho"] - 0.2) < 1e-9 and max(q["t"]) <= 2.0e-3 + 1e-9, f"a rodada igual ao calculado: {100 * q['rel']:.2f} % de diferença, até a carga entrar em 4 ms")
q = rodada(lambda t: 0.08 * np.sin(2 * np.pi * 1e5 * t + 1) - 40 * np.maximum(t - 4e-3, 0) / 1e-3)
ok(q["rel"] < 0.03, f"a ondulação do chaveamento e a carga que entra depois do trecho não contam como diferença: {100 * q['rel']:.2f} %")
q = rodada(lambda t: -0.3 * np.exp(-t / 2e-3))
ok(q["avisos"] and "2 ms" in q["avisos"][0], f"com a partida ainda assentando: \"{q['avisos'][0] if q['avisos'] else ''}\"")
q = rodada(lambda t: -3 * np.exp(-t / 2e-3), t0=4.8e-3)
depois = float(re.findall(r"([\d,.]+) ms", q["avisos"][0])[-1].replace(",", ".")) if q["avisos"] else 0
ok(depois > 9, f"o instante aconselhado fica sempre depois do que o degrau tem: de 4,8 para {depois:g} ms")
q = rodada(lambda t: 0.03 * np.sin(2 * np.pi * 1700 * t), dt=1e-7)
ok(len(q["avisos"]) == 1 and "100" in q["avisos"][0], f"com o passo grosso para o PWM: \"{q['avisos'][0] if q['avisos'] else ''}\"")
try:
    rodada(sinal=[]); m = ""
except Exception as e:  # noqa: BLE001
    m = str(e)
ok("v_ref" in m and "projeto." not in m, f"a rodada sem degrau na referência: \"{m}\"")

e1, e2 = (pede("buck_compensador", modo="projeto", tipo=k, fc=30000, pm=60)["erro"] for k in ("type2", "type3"))
ok("um tipo II não" in e1 and "use o tipo III" in e1 and "um tipo III não" in e2 and "use o tipo III" not in e2, f"o motivo diz o tipo em português, e a dica serve: \"{e2[:60]}… {e2[-38:]}\"")

# a cascata
q = lambda n, muda=None, **k: pede(n, muda, cascata=True, **k)  # noqa: E731
a = q("buck_compensador")
c = a["cascata"]
nomes = [x["nome"] for x in a["painel"]["parametros"]]
ok(c["saida"] == "i_L" and c["medidas"] == ["i_L"] and list(c["sufixos"]) == ["_v", "_i"] and a["planta"]["entrada"] == "i_ref" and a["planta"]["vista"]["saida"] == "v_o" and
   nomes == ["ki_v", "fz1_v", "fz2_v", "fp1_v", "fp2_v", "ki_i", "fz1_i", "fz2_i", "fp1_i", "fp2_i", "i_min", "i_max"] and a["modo"] == "projeto" and not a["opcoes"]["conjuntos"],
   "a cascata do buck: v_o por fora, i_L por dentro, e os ganhos de cada uma com o seu final")
r_ = {n: q(n) for n in ("buck", "boost", "buck_boost", "ponte_h_cc", "controle_pi", "buck_termico", "motor_cc")}
ok(all(r_[n]["cascata"]["interna"]["margens"]["estavel"] and r_[n]["cascata"]["externa"]["margens"]["estavel"] and not r_[n].get("erro") for n in ("buck", "boost", "buck_boost")) and
   all(r_[n].get("erro") and "projeto." not in r_[n]["erro"] and "{" not in r_[n]["erro"] for n in ("ponte_h_cc", "controle_pi", "buck_termico", "motor_cc")), f"nos exemplos, as duas malhas ou o motivo: \"{r_['ponte_h_cc']['erro'][:60]}…\"")
ok(r_["buck_boost"]["painel"]["parametros"][0]["valor"] < 0 < r_["buck_boost"]["painel"]["parametros"][5]["valor"], "no buck-boost, de saída negativa, só o ki da externa é negativo")
f_ = q("controle_pwm")                                   # sem o capacitor, v_o = R·i_L: por dentro da corrente, a planta sozinha quase não atrasa a fase
ok(not f_.get("erro") and f_["pm"] == 80 and abs(f_["margens"]["pm"] - 80) < 0.5 and f_["margens"]["estavel"], f"planta com fase de sobra: a tela parte de uma margem maior ({f_.get('pm'):g} graus), em vez de recusar")
def com_cascata(r, c, par=a["painel"]["parametros"]):  # noqa: E302
    c["parametros"] = [x for x in c["parametros"] if x["nome"] not in ("ki", "fz1", "fz2", "fp1", "fp2")] + [dict(x) for x in par]
b = q("buck_compensador", com_cascata)
ok(b["modo"] == "painel" and b["painel"]["igual"] and len(b["opcoes"]["conjuntos"]) == 2 and abs(b["margens"]["fc"] - a["margens"]["fc"]) < 0.1, "com esses ganhos no painel, a tela lê a mesma cascata, sincronizada")
b = pede("buck_compensador", com_cascata)
ok(b["modo"] == "projeto" and not b["opcoes"]["conjuntos"] and not b.get("erro"), "e uma malha só não usa os ganhos de um código que tem duas")
i = q("buck_compensador", malha="interna", interna={"tipo": "pi", "fc": 6000, "pm": 50})
ok(abs(i["margens"]["fc"] - 6000) < 2 and abs(i["margens"]["pm"] - 50) < 0.1 and i["planta"]["vista"]["saida"] == "i_L" and i["planta"]["entrada"] == "d" and i["degrau"]["i"] is None and i["cascata"]["externa"]["margens"]["fc"] > a["margens"]["fc"],
   "a interna à vista, com o que se pediu a ela; a externa, sem número pedido, acompanha")
e1, e2 = q("buck_compensador", interna={"fc": 30000}), q("buck_compensador", malha="interna", interna={"fc": 30000})
ok("(i_L)" in e1["erro"] and "um PI não" in e1["erro"] and "30000 Hz" in e1["erro"] and "tipo III" in e1["erro"] and e2["erro"] and "(i_L)" not in e2["erro"], f"a interna que não dá, vista de fora: \"{e1['erro'][:80]}…\"")
b = q("buck_compensador", imax=2.45, fc=900, degrau=0.5)
ok(b["degrau"]["satura"] and max(b["degrau"]["u"]) == 2.45 and len(b["degrau"]["i"]) == len(b["degrau"]["u"]) and not b["cascata"]["fora"] and q("buck_compensador", imax=1.0)["cascata"]["fora"], "o limite da i_ref: o degrau para nele; abaixo da corrente do ponto, a tela sabe")
b = q("buck_compensador", lambda r, c: com_cascata(r, c, [*a["painel"]["parametros"][:-1], {"nome": "i_max", "valor": 1.0, "unidade": "A"}]))
ok(b["cascata"]["limites"][1] > 2.4 and not b["painel"]["igual"], "um i_max do painel que não deixa chegar ao ponto não serve: a tela propõe outro")
b = q("buck_compensador", sugerir=True, pm=70, interna={"pm": 50})
ok(abs(b["cascata"]["externa"]["margens"]["pm"] - 70) < 1 and abs(b["cascata"]["interna"]["margens"]["pm"] - 50) < 1, "Sugerir: cada malha com a sua margem")
ok(pc.limpa({"cascata": True, "malha": "interna", "imax": 3, "interna": {"saida": "i_L", "fc": 5000, "x": 1, "interna": {}, "tipo": "nada"}}) == {"cascata": True, "malha": "interna", "imax": 3.0, "interna": {"saida": "i_L", "fc": 5000.0}},
   "o que fica guardado da cascata: só o conhecido")
ok(pc.sufixos("v_o", "i_L") == ("_v", "_i") and pc.sufixos("v_o", "v_c") == ("_ext", "_int") and pc.sufixos("v_o", "d_x") == ("_ext", "_int"), "os finais dos nomes: a letra da medida, ou ext e int quando ela não separa as duas")
def pi_v(r, c):  # o painel de um PI de corrente  # noqa: E302
    c["parametros"] = [{"nome": "i_ref", "valor": 3.0, "unidade": "A"}, {"nome": "Kp", "valor": 0.01, "unidade": ""}, {"nome": "Ki", "valor": 20.0, "unidade": "1/s"}]
b = q("buck", pi_v)
ok(b["planta"]["saida"] == "v_o" and b["cascata"]["saida"] == "i_L" and abs(b["cascata"]["ponto"] - pede("buck", pi_v)["planta"]["ponto"]["saida"]) < 0.02, "um controle de corrente que ganha a malha de tensão por fora, no mesmo ponto")
b, i = q("controle_pwm", modo="projeto"), q("controle_pwm", modo="projeto", saida="v_sw")
ok(b["planta"]["vbase"] > 0 and b["planta"]["saida"] == "v_o" and b["cascata"]["medidas"] == ["i_L"] and i.get("erro") and not i.get("cascata"),
   "com o PWM em volts, a tensão que pula junto com a chave também fica de fora das duas malhas")
# o que o diagrama mostra: as duas plantas ao mesmo tempo, qualquer que seja a malha à vista, e os quatro tipos nas duas
x1, x2 = q("buck_compensador"), q("buck_compensador", malha="interna")
ok(x1["cascata"]["plantas"] == x2["cascata"]["plantas"] and x1["cascata"]["plantas"]["externa"]["num"] == x1["planta"]["num"] and x1["cascata"]["plantas"]["interna"]["den"] == x2["planta"]["den"], "as plantas das duas malhas, para o diagrama")
x_ = [q("buck_compensador", modo="projeto", tipo=a1, fc=700, pm=60, interna={"tipo": b1, "fc": 3500, "pm": 60}) for a1, b1 in (("pid", "pi"), ("type3", "pid"), ("pi", "type3"), ("type2", "type2"))]
ok(all(not x.get("erro") and x["cascata"]["externa"]["margens"]["estavel"] and abs(x["margens"]["fc"] - 700) < 1 and abs(x["margens"]["pm"] - 60) < 0.1 and abs(x["cascata"]["interna"]["margens"]["pm"] - 60) < 0.1 for x in x_),
   "PI, tipo II, tipo III e PID, em qualquer das malhas: o cruzamento e a margem pedidos")
# as duas plantas digitadas
MOTOR = {"fonte": "digitada", "saida": "w", "interna": {"saida": "i_a"}, "inum": "1", "iden": "0.5 + 5e-3 s", "cnum": "1", "cden": "5e-3 s"}   # Ra, La e J/k do exemplo_motor_cc
a = q("motor_cc", **MOTOR)
i, e = a["cascata"]["interna"]["margens"], a["cascata"]["externa"]["margens"]
ok(a["modo"] == "painel" and a["painel"]["igual"] and abs(i["fc"] - 500) < 5 and abs(e["fc"] - 200 / (2 * math.pi)) < 1.5 and i["estavel"] and e["estavel"] and a["planta"]["entrada"] == "i_ref",
   f"o motor, com as plantas digitadas: os ganhos do painel cruzam onde o exemplo diz, 500 Hz e 200 rad/s ({i['fc']:.0f} Hz e {2 * math.pi * e['fc']:.0f} rad/s)")
ok(a["cascata"]["limites"] is None and not a["degrau"]["limites"] and not any(x["nome"].startswith("i_m") for x in a["painel"]["parametros"]) and q("motor_cc", **MOTOR, imax=15)["cascata"]["limites"] == [-15, 15],
   "sem um ponto de operação, a referência da interna só tem limite se a pessoa pedir, nos dois sentidos")
s = q("motor_cc", **MOTOR, sugerir=True)
ok(s["modo"] == "projeto" and not s["painel"]["igual"] and abs(s["margens"]["pm"] - 60) < 1 and not pede("buck_compensador", sugerir=True)["painel"]["igual"], "Sugerir não diz que o painel já tem os ganhos sugeridos")
c_, i_ = q("buck_compensador", fc=700, pm=60, tipo="pi", modo="projeto", interna={"fc": 5000, "pm": 55, "tipo": "pi"}), q("buck_compensador", malha="interna")
coef = lambda x: str([float(v) for v in reversed(x)])  # noqa: E731
d_ = q("buck_compensador", fonte="digitada", saida="v_o", modo="projeto", fc=700, pm=60, tipo="pi", interna={"saida": "i_L", "fc": 5000, "pm": 55, "tipo": "pi"},
       inum=coef(i_["planta"]["num"]), iden=coef(i_["planta"]["den"]), cnum=coef(c_["planta"]["num"]), cden=coef(c_["planta"]["den"]))
gan = lambda x: {y["nome"]: y["valor"] for y in x["painel"]["parametros"] if y["valor"] and not y["nome"].startswith("i_m")}  # noqa: E731
ok(set(gan(c_)) == set(gan(d_)) and all(abs(gan(d_)[n] / v - 1) < 1e-3 for n, v in gan(c_).items()) and d_["cascata"]["unidade"] == "A" and abs(d_["margens"]["gm"] / c_["margens"]["gm"] - 1) < 5e-3,
   f"as plantas do buck, copiadas para os campos, dão os ganhos que o circuito dá ({len(gan(d_))} valores)")
r_ = [q("motor_cc", **{**MOTOR, **k})["erro"] for k in ({"cnum": ""}, {"cnum": "s^2"}, {"iden": "0.5 + x"}, {"saida": "i_a"})]
ok("Digite as duas" in r_[0] and r_[1].startswith("Na planta externa") and r_[2].startswith("Na planta interna") and "mesmo nome" in r_[3], "o que falta ou não dá, escrito, com a planta em que está")
ok(pc.limpa({**MOTOR, "cascata": True}) == {**MOTOR, "cascata": True}, "as duas plantas e os nomes ficam guardados com o circuito")
raise SystemExit(1 if falhas else 0)
