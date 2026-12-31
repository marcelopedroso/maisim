"""Os modelos de exemplo do MaiSim (instância de teste 7201), pedido de Marcelo em 22/10 (e os dois de motor e os dois com o
controle em blocos, v0.3.1): cada um (exemplos/, montados por exemplos_monta.py) abre sem pontas soltas nem variáveis
sobrando, roda com o Δt e o tempo final gravados nele e dá o número da teoria na janela de regime; o "Abrir" mostra os
exemplos e não os do GeckoCIRCUITS (MAISIM_EXEMPLOS_GECKO desligado); os exemplos de antes sem as sobras (o SM solto e o
TAG.1 do PWM; as variáveis $ do MMC)."""
import gzip, json, math, os, re, time, urllib.request
from pathlib import Path
import numpy as np
from _servidor import SIMU_URL, PASTA_SALVOS  # noqa: E402
B = SIMU_URL + "/maisim/simu/"
RAIZ = Path(__file__).resolve().parents[2]


def api(rota, corpo=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None, headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


falhas = 0
def ok(c, t):
    global falhas; print(("OK   " if c else "FALHA"), t); falhas += (not c)


def simulacao(arq):                                     # o Δt e o tempo final gravados no .ipes
    txt = gzip.open(RAIZ / arq, "rt", errors="replace").read()
    return float(re.search(r"(?m)^dt (\S+)", txt).group(1)), float(re.search(r"(?m)^tDURATION (\S+)", txt).group(1))


def roda(arq, amostras=10000):
    j = api("editor/abrir", {"arq": arq, "modo": "descartar"})
    dt, tfim = simulacao(arq)
    r = api("editor/rodar", {"dt": str(dt), "tfim": str(tfim), "nome": "exemplo_teste", "amostras": str(amostras)})
    while r.get("estado") in ("preparando", "rodando", "pausada"):
        time.sleep(0.4); r = api("editor/rodada")
    arq_npz = r.get("arquivo", "")
    z = np.load(arq_npz if os.path.isabs(arq_npz) else RAIZ / arq_npz) if r.get("estado") == "fim" else None
    return j, r, z


def padrao(arq, l):                                     # o layout padrão do scope de um exemplo, no idioma l
    q = urllib.request.Request(B + "scope/padrao?modelo=" + arq, headers={"Cookie": f"maisim-lingua={l}"})
    return (json.loads(urllib.request.urlopen(q, timeout=60).read()).get("layout") or {}).get("itens") or []


def perto(x, alvo, tol):
    return abs(x - alvo) <= tol * abs(alvo)


feitas = []
try:
    # o "Abrir": os exemplos novos no grupo "exemplos"; os do GeckoCIRCUITS escondidos
    mods = api("modelos")
    grupos = {m.get("grupo") for m in mods}
    nomes = {Path(m["arq"]).stem for m in mods if m.get("grupo") == "exemplos"}
    novos = {"exemplo_buck", "exemplo_buck_degrau", "exemplo_buck_termico", "exemplo_boost", "exemplo_buck_boost", "exemplo_retificador_trifasico", "exemplo_inversor_ponte_completa",
             "exemplo_inversor_trifasico", "exemplo_inversor_meia_ponte", "exemplo_ponte_h_cc", "exemplo_retificador_monofasico",
             "exemplo_retificador_trifasico_controlado", "exemplo_motor_cc", "exemplo_pmsm", "exemplo_buck_pi_blocos", "exemplo_motor_cc_blocos", "exemplo_buck_compensador", "exemplo_inversor_svm", "exemplo_555_astavel", "exemplo_sg3525_buck", "exemplo_pc817_isolado", "exemplo_tl431_shunt", "exemplo_uc3843_boost", "exemplo_ir2110_meia_ponte", "exemplo_7805_fonte", "exemplo_lm317_ajustavel", "exemplo_74hc_logica", "exemplo_chave_botao_led", "exemplo_tlp250_igbt", "exemplo_ir2104_meia_ponte", "exemplo_tc4420_boost", "exemplo_lm358_lm393_corrente", "exemplo_acs712_chopper", "exemplo_amc1301_shunt", "exemplo_tca785_ponte", "exemplo_moc_triac", "exemplo_tl494_buck", "exemplo_lm2596_buck", "exemplo_irs2153_meia_ponte", "exemplo_tl072_filtro", "exemplo_lm324_lm339_pwm", "exemplo_reguladores_simetrica", "exemplo_uc3844_flyback", "exemplo_6n137_hcpl3120_acionamento", "exemplo_ina240_meia_ponte", "exemplo_mc34063_buck"}
    sub = list((RAIZ / "exemplos" / "subcircuitos").glob("*.ipes")) if (RAIZ / "exemplos" / "subcircuitos").is_dir() else []
    ok(novos <= nomes and len(nomes) == 48 and "exemplo_cascata_hb" not in nomes and not sub and "exemplos do GeckoCIRCUITS" not in grupos,
       f"o Abrir: os 48 exemplos (sem as células em cascata, que usam o SM-HB do MMC; nenhum subcircuito em exemplos/); sem o grupo do GeckoCIRCUITS ({sorted(grupos)})")
    CONF = [  # arquivo, o que conferir na janela final (a média, salvo dito), alvo, tolerância
        ("buck", "v_o", 24.0, 0.04), ("buck_degrau", "i_L", 24.0 / 5, 0.04),
        # o buck térmico: Tj em regime = 25 °C + P·ΣRth, com P do modo simples do Gecko a 12 A e 48 V (condução
        # 0,5·(12·0,6 + 12²·0,01) = 4,32 W; chaveamento 20 kHz·(3 + 1,5)·10⁻⁵ Ws/A·12 A·48/400 = 1,30 W) e ΣRth = 5 K/W: ≈ 53 °C.
        # Confere a SUBIDA (Tj − 25 ≈ 28 K, ±5% = ±1,4 K): no absoluto, ±5% de 53 °C deixaria passar um chaveamento 40% errado
        ("buck_termico", "Tj_IGBT1 − 25", 5.0 * (0.5 * (12 * 0.6 + 144 * 0.01) + 20e3 * 4.5e-5 * 12 * 48 / 400), 0.05), ("boost", "v_o", 48.0, 0.04), ("buck_boost", "v_o", -24.0, 0.04),
        ("retificador_trifasico", "v_dc", 1.35 * 220, 0.02), ("inversor_ponte_completa", "fundamental de v_ab", 0.8 * 200, 0.02),
        ("inversor_trifasico", "fundamental de v_ab", 0.866 * 0.8 * 400, 0.02), ("inversor_meia_ponte", "fundamental de v_am", 0.8 * 100, 0.02),
        ("ponte_h_cc", "i_a", (0.5 * 100 - 40) / 1.0, 0.05), ("retificador_monofasico", "v_dc", 165.0, 0.05),
        ("retificador_trifasico_controlado", "v_dc", 1.35 * 220 * 0.866, 0.02),
        # os motores com o controle em Python (o .controle.json do exemplo): a velocidade no fim, a referência do último degrau
        ("motor_cc", "n_MDC1", 1500.0, 0.01), ("pmsm", "n_PMSM1", 2000.0, 0.01),
        # os dois com o controle todo em blocos (sem Python, v0.3.1): o buck na referência do último degrau (30 V) e o motor
        # CC na do último degrau de velocidade (1500 rpm); o resto (os degraus, a comparação com o motor_cc) logo abaixo
        # o buck com o compensador tipo III no controle.c: de volta aos 24,2 V depois do degrau de carga
        ("buck_compensador", "v_o", 24.2, 0.002),
        ("buck_pi_blocos", "v_o", 30.0, 0.02), ("motor_cc_blocos", "n_MDC1", 1500.0, 0.01),
        # o 555 astável (o CI da paleta): f ≈ 1,44/((R1 + 2·R2)·C) com 1 kΩ, 10 kΩ e 100 nF; o modelo dá ~1 % abaixo (na
        # descarga, a corrente de R1 passa pela chave do DIS e o pino 7 fica em ~0,09 V, como no chip)
        ("555_astavel", "frequência de v_out", 1.44 / (21e3 * 100e-9), 0.03),
        # o SG3525 num buck em malha fechada (24 → 12 V): v_o = 2,55·(1 + 37/10) no fim (a carga já dobrou aos 20 ms)
        ("sg3525_buck", "v_o", 5.1 / 2 * (1 + 37 / 10), 0.02),
        # o PC817 passando a onda quadrada de 10 kHz para o lado isolado: a saída sobe e desce na mesma frequência
        ("pc817_isolado", "frequência de v_out", 10e3, 0.01),
        # o TL431 regulando 5 V com a fonte de 8 a 16 V: 2,495·(1 + 10/10) + 2 µA·10 kΩ
        ("tl431_shunt", "v_k", 2.495 * 2 + 2e-6 * 10e3, 0.005),
        # o UC3843 no boost: 2,5·(1 + 39/5,6) (a média, com a ondulação e o degrau de carga, fica a menos de 1 %)
        ("uc3843_boost", "v_o", 2.5 * (1 + 39 / 5.6), 0.01),
        # o IR2110 na meia ponte: a chave de cima conduz ~48 % do ciclo (d = 0,5 menos o tempo morto, mais o atraso da porta)
        ("ir2110_meia_ponte", "v_o", 48 * 0.48, 0.02),
        # os reguladores: o 7805 depois da ponte (5 V, com 1 A no fim) e o LM317 com a carga de 1,76 Ω (preso no limite, ~2,26 A)
        ("7805_fonte", "v_o", 5.0, 0.01),
        ("lm317_ajustavel", "i_o", 2.26, 0.03),
        # os 74HC: o 74HC14 oscila entre os limiares (RC = 0,1 ms; 1/(RC·(ln(0,69/0,47) + ln(0,53/0,31))) ≈ 10,9 kHz) e o 74HC74
        # divide por 2
        ("74hc_logica", "frequência v_q", 5433, 0.03),
        # a chave, o botão e o LED: ninguém mexe, e o cursor do potenciômetro (1 kΩ, em 50 %) alimenta o LED vermelho:
        # 2,5 V atrás de 250 Ω, menos a corrente (2,5 − 1,8) / (250 + 330 + 10); os movimentos ficam no pecas_vivas_api.py
        ("chave_botao_led", "v_w", 2.5 - 250 * (2.5 - 1.8) / (250 + 330 + 10), 0.005),
        # o TLP250 no chopper: 100 V · 0,6 / 10 Ω de corrente média na carga (o IGBT conduz 60 % do ciclo)
        ("tlp250_igbt", "i_carga", 6.0, 0.02),
        # o IR2104: 48 V · 0,5 (o tempo morto de dentro tira ~1 %)
        ("ir2104_meia_ponte", "v_o", 24.0, 0.02),
        # o TC4420 no boost: 12 V / (1 − 0,5) menos a queda do diodo
        ("tc4420_boost", "v_o", 24.0 - 0.6, 0.02),
        # o LM358 amplifica a queda no shunt por 21: 0,1 Ω · 1 A (a média da triangular) · 21
        ("lm358_lm393_corrente", "v_amp", 2.1, 0.01),
        # o ACS712: a corrente lida de volta da saída, (VIOUT − 2,5) / 0,1, igual à da carga: (24 V · 0,5 − 0,5 · ~0,7 V) / 4 Ω
        ("acs712_chopper", "i_medida", 2.91, 0.02),
        # o AMC1301: a corrente lida de volta, (OUTP − OUTN) / 0,082, igual à da carga: (48 V · 0,5 − 0,5 · ~0,7 V) / 4,01 Ω
        ("amc1301_shunt", "i_medida", 5.9, 0.02),
        # o TCA785 na ponte de tiristores, V11 = 3,5 V: α = 21 600·(80 µs + (3,5 − 0,225) V / 1201 V/s) ≈ 60,6°; com a corrente
        # contínua, V_dc = 0,9·127·cos α menos dois tiristores de 0,6 V (a média de dois ciclos)
        ("tca785_ponte", "v_dc", 0.9 * 127 * math.cos(math.radians(60.6)) - 1.2, 0.02),
        # o MOC3041 com o LED ligado: a carga de 50 Ω recebe a rede inteira, 127 V / 50 Ω menos o VTM do TRIAC (dois ciclos)
        ("moc_triac", "eficaz de i_3041", 127.0 / 50 - 0.01, 0.02),
        ("tl494_buck", "i_carga", 1.0 / 0.1, 0.06),
        ("lm2596_buck", "v_o", 1.23 * (1 + 3.09), 0.01),
        # o IRS2153D: o nó da chave, em média, no meio do barramento (50% para cada lado; parado, ele fica no ponto médio)
        ("irs2153_meia_ponte", "v_sw", 155.0, 0.02),
        # o TL072 no passa-baixas: a 60 Hz passa o seno de 8 V do PWM (m = 0,8 de ±10 V) inteiro (Butterworth de ~1 kHz)
        ("tl072_filtro", "fundamental v_o", 8.0, 0.01),
        # o LM339 e o LM324 no oscilador de triângulo: cada rampa leva R·C (100 kΩ · 4,7 nF) para ir de um limiar ao outro
        ("lm324_lm339_pwm", "frequência v_pwm", 1 / (2 * 100e3 * 4.7e-9), 0.02),
        # a fonte simétrica: o 7815 no trilho de cima (e o LM337 no de baixo, conferido abaixo)
        ("reguladores_simetrica", "v_o_mais", 15.0, 0.01),
        # o flyback do UC3844: o TL431 regula o secundário em 2,495·(1 + 38,3/10) pelo PC817
        ("uc3844_flyback", "v_o", 2.495 * (1 + 38.3 / 10), 0.01),
        # o acionamento isolado: a carga RL com 0,4 de ciclo em 48 V (menos a queda do diodo de roda livre)
        ("6n137_hcpl3120_acionamento", "i_L", 0.4 * 48.0 / 10.0, 0.03),
        # o INA240 na meia ponte: a corrente da carga (m · 12 V sobre 4,01 Ω e 5 mH a 60 Hz), lida pela saída do chip
        ("ina240_meia_ponte", "eficaz i_medida", 0.8 * 12.0 / abs(4.01 + 2j * np.pi * 60 * 5e-3) / np.sqrt(2), 0.02),
        # o abaixador do MC34063: a saída em 1,25 · (1 + 3,8/1,2) pelo divisor no CII
        ("mc34063_buck", "v_o", 1.25 * (1 + 3.8 / 1.2), 0.01)]
    zs = {}
    for nome, sinal, alvo, tol in CONF:
        arq = f"exemplos/exemplo_{nome}.ipes"
        j, r, z = roda(arq)
        feitas.append(r.get("arquivo"))
        soltas = (j.get("encaixe") or {}).get("soltas")
        usadas = {v for f in j["folhas"].values() for e in f["elementos"] for k, v in e["par"].items() if k.endswith("_var") and v}
        globais = set(j.get("globais") or {}) - usadas                 # as que sobram (o retificador controlado usa $t_alfa)
        if z is None:
            ok(False, f"{nome}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})"); continue
        t = z["t"]; zs[nome] = z
        if sinal.startswith("frequência"):             # pelas subidas da saída na janela final (5 ms)
            v = z[sinal.split()[-1]]; alto = v > 0.5 * float(v.max())
            sobe = t[1:][alto[1:] & ~alto[:-1]]; sobe = sobe[sobe >= t[-1] - 0.005]
            x = 1 / float(np.diff(sobe).mean()) if len(sobe) > 1 else 0.0
        elif sinal.startswith("eficaz"):                # o valor eficaz nos dois últimos ciclos de 60 Hz
            m = t >= t[-1] - 2 / 60; x = float(np.sqrt(np.mean(z[sinal.split()[-1]][m] ** 2)))
        elif sinal.startswith("fundamental"):
            m = t >= t[-1] - 3 / 60; v, tt = z[sinal.split()[-1]][m], t[m]
            x = float(np.hypot(2 * np.mean(v * np.cos(2 * np.pi * 60 * tt)), 2 * np.mean(v * np.sin(2 * np.pi * 60 * tt))))
        else:
            m = t >= t[-1] - (2 / 60 if nome.startswith("retificador") or nome == "tca785_ponte" else 0.0005 if nome == "6n137_hcpl3120_acionamento" else 0.005)
            x = float(z[sinal.split(" − ")[0]][m].mean()) - (float(sinal.split(" − ")[1]) if " − " in sinal else 0.0)
        if nome == "buck_degrau":                       # antes do degrau (10 ms), a carga de 10 Ω: a metade da corrente
            m0 = (t >= 0.005) & (t < 0.0099); x0 = float(z["i_L"][m0].mean())
            ok(perto(x0, 24.0 / 10, 0.05), f"buck_degrau: antes do degrau (5 a 10 ms) i_L = {x0:.2f} (teoria 2,4); depois, a seguir")
        if nome == "moc_triac":                         # o LED liga aos 4,2 ms (no pico): o MOC3021 na hora, o MOC3041 no zero
            ia, ib = (int(np.argmax(np.abs(z[k]) > 0.1)) for k in ("i_3021", "i_3041"))
            ok(abs(t[ia] - 4.2e-3) < 20e-6 and abs(float(z["i_3021"][ia])) > 3 and 8.34e-3 < t[ib] < 8.6e-3 and abs(float(z["i_3041"][ib])) < 0.5,
               f"moc_triac: o MOC3021 liga a carga em {t[ia] * 1e3:.3f} ms com {float(z['i_3021'][ia]):.2f} A (no pico); o MOC3041 em {t[ib] * 1e3:.3f} ms com {float(z['i_3041'][ib]):.2f} A (logo depois do zero)")
        if nome == "6n137_hcpl3120_acionamento":         # a porta segue o PWM do outro lado do isolamento, ~0,4 µs depois
            p_, g_ = z["v_pwm"], z["v_g"]
            su = np.where((p_[1:] > 1.65) & (p_[:-1] <= 1.65))[0] + 1; de = np.where((p_[1:] < 1.65) & (p_[:-1] >= 1.65))[0] + 1
            a1 = float(np.mean([t[k + int(np.argmax(g_[k:] > 7.5))] - t[k] for k in su[2:]])) * 1e6
            a2 = float(np.mean([t[k + int(np.argmax(g_[k:] < 7.5))] - t[k] for k in de[2:]])) * 1e6
            ok(len(su) > 10 and 0.33 < a1 < 0.47 and 0.33 < a2 < 0.47 and float(g_.max()) > 14.9 and float(z["v_o6"].min()) < 0.3,
               f"6n137_hcpl3120_acionamento: a porta (0 a {float(g_.max()):.1f} V) liga {a1:.2f} µs e desliga {a2:.2f} µs depois do PWM (~50 ns do 6N137, ~0,3 µs do HCPL-3120 e a carga da porta); o VO do 6N137 desce a {float(z['v_o6'].min()):.2f} V")
        if nome == "mc34063_buck":                      # o limite de 0,3 V no shunt de 0,33 Ω segura a partida; a saída chega em ~5 ms
            ipk = float(z["i_L"].max()); vo = z["v_o"]; t5 = float(t[int(np.argmax(vo > 5.0))]) * 1e3
            ok(0.85 < ipk < 0.3 / 0.33 * 1.05 and 3 < t5 < 6 and float(np.ptp(vo[t >= t[-1] - 0.003])) < 0.05,
               f"mc34063_buck: a corrente de pico fica em {ipk:.3f} A (0,3 V / 0,33 Ω = 0,91), a saída passa de 5 V em {t5:.1f} ms e oscila {float(np.ptp(vo[t >= t[-1] - 0.003])) * 1e3:.0f} mV de pico a pico")
        if nome == "ina240_meia_ponte":                 # a leitura segue a corrente nos dois sentidos, com o nó chaveado saltando 24 V
            m = t >= t[-1] - 2 / 60; er = float(np.abs(z["i_medida"][m] - z["i_L"][m]).max()); vo = z["v_out"][m]; vsw = z["v_sw"][m]
            ok(er < 0.02 and float(vo.min()) < 1.6 and float(vo.max()) > 3.4 and float(np.ptp(vsw)) > 23.9,
               f"ina240_meia_ponte: a leitura difere da corrente da carga no máximo {er * 1e3:.1f} mA, a saída vai de {float(vo.min()):.2f} a {float(vo.max()):.2f} V em torno de 2,5 V, com o nó chaveado saltando {float(np.ptp(vsw)):.1f} V")
        if nome == "uc3844_flyback":                    # metade da frequência do oscilador, até 50 %, e o laço parado depois do degrau
            m = t >= t[-1] - 0.005; g = z["v_g"][m] > 5; on = float(g.mean())
            sob = t[m][1:][g[1:] & ~g[:-1]]; fs = 1 / float(np.diff(sob).mean()) if len(sob) > 2 else 0.0
            pc = float(np.ptp(z["v_comp"][m])); queda = float(z["v_o"][(t > 0.01) & (t < 0.012)].min())
            ok(abs(fs / (1.72 / (10e3 * 2.2e-9) / 2) - 1) < 0.07 and 0.25 < on < 0.5 and pc < 0.5 and queda > 11.5,
               f"uc3844_flyback: a chave em {fs / 1e3:.1f} kHz (metade de 1,72/(RT·CT) = {1.72 / (10e3 * 2.2e-9) / 2e3:.1f}), ligada {on * 100:.1f} % (até 50); "
               f"o COMP parado depois do degrau ({pc:.2f} V de pico a pico); a saída cai só a {queda:.2f} V quando a carga dobra")
        if nome == "reguladores_simetrica":             # o LM337: −1,25·(1 + 1300/120) − 65 µA·1,3 kΩ, sem a ondulação dos trilhos
            m = t >= t[-1] - 0.005; vn, on_ = float(z["v_o_menos"][m].mean()), float(np.ptp(z["v_o_menos"][m]))
            alvo_n = -(1.25 * (1 + 1300 / 120) + 65e-6 * 1300); oi = float(np.ptp(z["v_menos"][t >= t[-1] - 2 / 60]))
            ok(abs(vn - alvo_n) < 0.01 * abs(alvo_n) and on_ < 0.02 and oi > 1,
               f"reguladores_simetrica: o LM337 dá {vn:.3f} V (teoria {alvo_n:.3f}), com {on_ * 1e3:.1f} mV de ondulação contra {oi:.2f} V no trilho de baixo")
        if nome == "lm324_lm339_pwm":                   # o passa-baixas devolve a média do PWM, com pouca ondulação
            m = t >= t[-1] - 0.005; md, mp = float(z["v_media"][m].mean()), float(z["v_pwm"][m].mean())
            on = float((z["v_pwm"][m] > 6).mean()); dd = float(z["v_media"][m].max() - z["v_media"][m].min())
            ok(abs(md - mp) < 0.1 and dd < 0.2 and 0.68 < on < 0.76,
               f"lm324_lm339_pwm: o PWM fica alto {on * 100:.1f} % do tempo (~70: 7,2 V no triângulo de 3 a 9 V); a média filtrada {md:.2f} V (a do PWM {mp:.2f}), ondulação de {dd * 1e3:.0f} mV")
        if nome == "tl494_buck":                        # antes da sobrecarga (15 ms), a tensão regulada em 2·2,5 V
            m0 = (t >= 0.01) & (t < 0.0149); x0 = float(z["v_o"][m0].mean())
            ok(perto(x0, 5.0, 0.03), f"tl494_buck: antes da sobrecarga (10 a 15 ms) v_o = {x0:.3f} V (2 × 2,5 V, ±3%: o amplificador 1 é proporcional); depois, o limite de corrente")
        if nome == "irs2153_meia_ponte":                # liga com o VCC em 11 V, ~50 kHz (1 / (1,427·13,7 kΩ·1 nF + 0,55 µs)), para com o CT no terra (2 a 2,5 ms)
            on = z["v_gl"] > 7; i1 = int(np.argmax(on)); sobe = t[1:][on[1:] & ~on[:-1]]; sobe = sobe[sobe >= 2.6e-3]
            f = 1 / float(np.diff(sobe).mean()); parado = float(np.abs(z["i_L"][(t >= 2.05e-3) & (t < 2.5e-3)]).max())
            ok(abs(float(z["v_cc"][i1]) - 11.0) < 0.3 and perto(f, 49.8e3, 0.03) and parado < 0.01 and abs(float(z["v_cc"][-1]) - 15.4) < 0.3,
               f"irs2153_meia_ponte: liga em {t[i1] * 1e3:.2f} ms com o VCC em {float(z['v_cc'][i1]):.2f} V (11); {f / 1e3:.1f} kHz (49,8); parado com o CT no terra (|i_L| até {parado:.3f} A); o zener segura {float(z['v_cc'][-1]):.2f} V")
        if nome.endswith("_blocos"):                    # sem Python: nenhum controle.py ativo, nenhum acionamento
            c = api("editor/controle").get("controle") or {}
            ok(not c.get("ativo") and not c.get("acionamentos") and not (RAIZ / arq).with_suffix(".controle.json").exists(),
               f"{nome}: o controle todo no circuito (o controle.py desligado, sem acionamentos nem .controle.json)")
        ok(not soltas and not globais and perto(x, alvo, tol),
           f"{nome}: sem pontas soltas nem variáveis sobrando; {sinal} = {x:.2f} (teoria {alvo:.1f}, ±{tol:.0%}); sinais {sorted(k for k in z.files if k not in ('t', 'meta'))}")
    # o buck com PI em blocos: v_o na referência antes e depois do degrau (24 → 30 V aos 20 ms) e depois do degrau de carga
    # (10 → 5 Ω aos 40 ms: i_L de 3 para 6 A), a d dentro do LIMIT e sem bater nele
    z = zs.get("buck_pi_blocos")
    if z is not None:
        t = z["t"]; med = lambda k, a, b: float(z[k][(t >= a) & (t < b)].mean())
        v1, v2, v3, i2, i3 = med("v_o", .015, .02), med("v_o", .035, .04), med("v_o", .055, .06), med("i_L", .035, .04), med("i_L", .055, .06)
        m = (t >= .02) & (t < .04); sobe = float(z["v_o"][m].max())
        ok(perto(v1, 24, .02) and perto(v2, 30, .02) and perto(v3, 30, .02) and perto(i2, 3, .03) and perto(i3, 6, .03)
           and sobe < 30 * 1.05 and float(z["d"].max()) < 0.95 and float(z["d"].min()) >= 0,
           f"buck_pi_blocos: v_o {v1:.2f} V (ref 24), {v2:.2f} V depois do degrau de referência e {v3:.2f} V depois do de carga "
           f"(ref 30, ±2 %); i_L {i2:.2f} → {i3:.2f} A (3 → 6); pico {sobe:.2f} V no degrau de referência; d de {float(z['d'].min()):.2f} a {float(z['d'].max()):.2f}")
    # o buck com o compensador tipo III: o degrau de referência (0,2 V em 2 ms) da rodada chaveada contra o da malha projetada
    # (maisim_control, com a planta tirada da lista de componentes e os parâmetros do painel); e o de carga (de 10 para 5 Ω)
    z = zs.get("buck_compensador")
    if z is not None:
        import sys
        sys.path.insert(0, str(RAIZ / "simu/script_api"))
        import maisim_control as mc
        par = {x["nome"]: x["valor"] for x in json.loads((RAIZ / "exemplos/exemplo_buck_compensador.controle.json").read_text())["parametros"]}
        planta = mc.circuit([("V", "U.1", "vin", 0, 48), ("S", "S.1", "vin", "sw", 0.01), ("D", "D.1", 0, "sw", 0.01, 0.6), ("L", "L.1", "sw", "o", 1e-3), ("C", "C.1", "o", 0, 1e-4),
                             ("R", "R.1", "o", 0, 10)], "S.1", "o", target=24, fs=1e5)
        malha = mc.Loop(planta, mc.Compensator(*(par[k] for k in ("ki", "fz1", "fz2", "fp1", "fp2"))), 1e-5)
        m, (tm, y, u) = malha.margins(), malha.step(0.2, time=1.9e-3, limits=(0.0, par["dmax"]))
        t, v = z["t"], z["v_o"]
        dif = float(np.max(np.abs(np.interp(2e-3 + tm, t, v) - y)))
        fundo, fim = float(v[(t > 4e-3) & (t < 4.5e-3)].min()), v[t > 6.8e-3]
        ok(abs(m["fc"] - 2500) < 2 and abs(m["pm"] - 55) < 0.1 and dif < 0.012 and 22.4 < fundo < 22.9 and np.max(np.abs(fim - 24.2)) < 0.04,
           f"buck_compensador: {m['fc']:.0f} Hz com {m['pm']:.1f} graus; o degrau de 0,2 V chaveado difere no máximo {dif * 1e3:.1f} mV do calculado; "
           f"com o dobro da carga, v_o cai a {fundo:.2f} V e volta a {fim.mean():.3f} V")
    # o motor CC em blocos contra o de Python: as mesmas velocidades em regime (±1 %), Tel = Tm + fr·ω, e a resposta parecida
    # (o sobressinal de partida e o do degrau de referência abaixo de 3 %, como no de Python)
    zb, zp = zs.get("motor_cc_blocos"), zs.get("motor_cc")
    if zb is not None and zp is not None:
        def nums(z):
            t = z["t"]; med = lambda k, a, b: float(z[k][(t >= a) & (t < b)].mean())
            pico = lambda a, b: float(z["n_MDC1"][(t >= a) & (t < b)].max())
            return dict(n1=med("n_MDC1", .13, .15), n2=med("n_MDC1", .28, .30), n3=med("n_MDC1", .43, .45), tel=med("Tel_MDC1", .43, .45),
                        sob1=pico(0, .15) / 1000 - 1, sob3=pico(.3, .45) / 1500 - 1)
        b, p = nums(zb), nums(zp)
        tel = 8 + 1e-3 * 1500 * 3.141592653589793 / 30
        ok(perto(b["n1"], 1000, .01) and perto(b["n2"], 1000, .01) and perto(b["n3"], 1500, .01) and perto(b["tel"], tel, .02)
           and abs(b["n3"] - p["n3"]) < 15 and b["sob1"] < .03 and b["sob3"] < .03,
           f"motor_cc_blocos: n {b['n1']:.1f} / {b['n2']:.1f} / {b['n3']:.1f} rpm (Python {p['n1']:.1f} / {p['n2']:.1f} / {p['n3']:.1f}); "
           f"Tel {b['tel']:.2f} N·m (Tm + fr·ω = {tel:.2f}); sobressinal na partida {b['sob1']:.1%} e no degrau {b['sob3']:.1%} "
           f"(Python {p['sob1']:.1%} e {p['sob3']:.1%})")
    else:
        ok(False, "motor_cc_blocos: sem as rodadas para comparar com o motor_cc")
    # os layouts padrão do scope dos dois em blocos: os sinais existem na rodada; os títulos em inglês
    for nome, secao_en in (("buck_pi_blocos", "Buck — PI in blocks"), ("motor_cc_blocos", "DC motor — PI in blocks")):
        pt, en = padrao(f"exemplos/exemplo_{nome}.ipes", "pt"), padrao(f"exemplos/exemplo_{nome}.ipes", "en")
        sinais = [s for x in pt for s in x.get("sinais") or []]
        z = zs.get(nome)
        ok(z is not None and sinais and all(s in z.files for s in sinais) and en and en[0].get("secao") == secao_en and len(en) == len(pt),
           f"{nome}: o scope abre com {sinais} (todos na rodada) e o título em inglês ({en[0].get('secao') if en else None})")
    # os de antes, sem as sobras
    j = api("editor/abrir", {"arq": "exemplos/exemplo_controle_pwm.ipes", "modo": "descartar"})
    els = [e["nome"] for e in j["folhas"]["0"]["elementos"]]
    jp = api("editor/abrir", {"arq": "exemplos/exemplo_controle_pi.ipes", "modo": "descartar"})
    ok("TAG.1" not in els and "SM1" not in els and list(j["folhas"]) == ["0"] and not j.get("globais") and not jp.get("globais"),
       f"exemplo_controle_pwm sem o SM solto e o TAG.1; o PWM e o PI sem as variáveis $ do MMC ({els})")
    # o painel XY pronto no layout padrão do scope (<nome>.scope.json, 25/10): o trifásico com o vetor espacial das correntes
    # (αβ e dq a −60 Hz, a sequência do exemplo) e o U–Z·i de v_an; a ponte completa com o U–Z·i de v_ab; os títulos em inglês
    for arq, quer in (("exemplos/exemplo_inversor_trifasico.ipes", [("vetor", False, "i_a"), ("vetor", True, "i_a"), ("uzi", False, "v_an")]),
                      ("exemplos/exemplo_inversor_ponte_completa.ipes", [("uzi", False, "v_ab")])):
        pt, en = padrao(arq, "pt"), padrao(arq, "en")
        xy = [x["xy"] for x in pt if x.get("xy")]
        tem = [(x["modo"], bool(x.get("dq")), x.get("a") or x["pares"][0]["u"]) for x in xy]
        dq_ok = all(x["th"]["f"] == -60 for x in xy if x.get("dq"))
        uzi_ok = all(abs(x["pares"][0]["z"] - 10.69) < 0.01 and x["media"] == 200 for x in xy if x["modo"] == "uzi")
        tit_en = [x.get("titulo") or x.get("secao") for x in en]
        ok(tem == quer and dq_ok and uzi_ok and len(en) == len(pt) and [x.get("xy") for x in en] == [x.get("xy") for x in pt]
           and tit_en != [x.get("titulo") or x.get("secao") for x in pt] and all(t and not re.search(r"[ãçõé]|Tensão|Corrente", t) for t in tit_en),
           f"{Path(arq).stem}: o scope abre com os painéis XY {tem} (dq a −60 Hz, U–Z·i com |Z| = 10,69 Ω e média de 200 µs); em inglês: {tit_en}")
    # o gatilho pronto no layout padrão do TCA785 (19/12): um ciclo disparado na subida da rede v_ac, com o cursor B no começo
    # do pulso Q2 (o ângulo α em tempo): o cursor do layout confere com a rodada (mudou o exemplo, o cursor tem de ir junto)
    pt, en = padrao("exemplos/exemplo_tca785_ponte.ipes", "pt"), padrao("exemplos/exemplo_tca785_ponte.ipes", "en")
    gp = [x for x in pt if (x.get("gat") or {}).get("on")]
    z, alfa = zs.get("tca785_ponte"), None
    if len(gp) == 1 and z is not None and all(c in z.files for c in gp[0]["sinais"] + ["v_ac"]):
        t, v, q2 = z["t"], z["v_ac"], z["v_q2"]
        i = np.where((v[:-1] < 0) & (v[1:] >= 0))[0]
        T = t[i] - v[i] * (t[i + 1] - t[i]) / (v[i + 1] - v[i])                  # as subidas da rede, interpoladas
        ds = []
        for Ti in T[T + 1 / 60 <= t[-1]]:
            k = np.searchsorted(t, Ti); k = k + int(np.argmax(q2[k:] > 5)); ds.append(t[k] - Ti)
        alfa = float(np.median(ds)) * 1e3 if ds else None
    tit_en = [x.get("titulo") for x in en if (x.get("gat") or {}).get("on")]
    ok(len(gp) == 1 and gp[0]["gat"]["fonte"] == "v_ac" and gp[0]["gat"]["borda"] == "subida" and alfa is not None
       and abs(gp[0]["gat"]["cur"]["b"] - alfa) < 0.03 and [x.get("gat") for x in en] == [x.get("gat") for x in pt]
       and tit_en and not re.search(r"[ãçõé]|Rampa|Pulsos", tit_en[0]),
       f"exemplo_tca785_ponte: o scope abre com um painel no gatilho (↑ v_ac), o cursor B em {gp[0]['gat']['cur']['b'] if gp else None} ms "
       f"e o pulso Q2 na rodada a {alfa if alfa is None else round(alfa, 3)} ms do zero da rede; em inglês: {tit_en}")
    # a trava (Marcelo, 22/10: "não poder salvar por cima o exemplo"): um exemplo aberto não tem dono (o "salvar" vira "salvar
    # como") e o servidor só grava em circuitos/ ou subcircuitos/
    j = api("editor/abrir", {"arq": "exemplos/exemplo_buck.ipes", "modo": "descartar"})
    r = api("editor/salvar", {"nome": "exemplo_buck", "pasta": "exemplos", "sobrescrever": True})
    ok(not j.get("dono") and r.get("ERRO") == 409 and "circuitos ou subcircuitos" in r.get("erro", ""),
       f"um exemplo não se salva por cima: sem dono (salvar → salvar como); gravar em exemplos/ recusado ({r.get('erro')})")
finally:
    for a in feitas:
        if a:
            p = Path(a) if os.path.isabs(a) else RAIZ / a
            import shutil; shutil.rmtree(p.parent, ignore_errors=True)
    api("editor/abrir", {"arq": str(PASTA_SALVOS / "exemplo_controle_pwm.ipes"), "modo": "descartar"})
raise SystemExit(1 if falhas else 0)
