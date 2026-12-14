"""Monta os CIs do MaiSim (a categoria "CI" da paleta): cada um é um subcircuito feito de peças do Gecko, com os pinos do
chip, guardado em ci/<id>.ipes e entregue a todo mundo com o MaiSim. Plano: ~/maisim-workspace/biblioteca-cis/PLANO.md.

Na instância de teste (7201): monta o CI dentro de um SUBCIRCUIT, salva na biblioteca de teste e, com --ci, copia para
ci/ do repositório, com a marca que identifica o CI (uma caixa de texto "MaiSim CI: <id>" dentro da folha dele).
    python3 ci_monta.py [555] [SG3525] [PC817] [TL431] [--ci]

O 555 (modelo comportamental, a partir do diagrama de blocos do datasheet; texto e desenho nossos):
- divisor interno de 3 × 5 kΩ entre VCC e GND: o pino CTRL (5) é o nó de 2/3 de VCC; o nó de baixo, 1/3;
- comparador de cima: THR (6) > CTRL zera o flip-flop; comparador de baixo: TRIG (2) < 1/3 de VCC liga (o TRIG manda
  quando os dois pedem ao mesmo tempo, como no chip); RESET (4) abaixo de 0,7 V zera e manda em tudo;
- flip-flop SR em portas lógicas (a realimentação do Gecko guarda o estado de um passo para o outro);
- saída (3): fonte controlada com Q·(VCC − 1,5 V) e 5 Ω em série; descarga (7): chave de 10 Ω para o GND com a saída
  em nível baixo;
- corrente de repouso: ~3 mA em 5 V e ~10 mA em 15 V (o divisor e um resistor de 1,67 kΩ);
- entradas com 100 MΩ para o GND (THR, TRIG: ~0,1 µA, como a corrente de entrada do chip); RESET com 1 MΩ para o VCC (aberto conta como ligado ao VCC).

O SG3525 (controlador PWM de tensão; modelo comportamental a partir do diagrama de blocos do datasheet):
- VREF (16): fonte com o menor entre 5,1 V e VIN − 2 V, com 1 Ω; consumo: 2,5 kΩ entre VIN e GND;
- oscilador: o RT (6) preso em 2 V por dentro e a corrente dele copiada no CT (5); o relógio (pico 3,3 V ou SYNC acima de
  1,4 V) descarrega o CT pelo DIS (7) até 0,9 V, puxando-o para 0,77 V por 5 Ω (dá o 3·RD·CT da conta de sempre); o OSC
  (4) mostra o relógio (4 V por 1 kΩ);
- amplificador de erro: o amp-op do Gecko (resolvido com o circuito), 80 dB, polo em 200 Hz, saída (COMP, 9) de 0,2 a 5 V;
- PWM: desliga quando o CT passa do menor entre o COMP e o SS (8); trava de um pulso por ciclo; SD (10) acima de 0,8 V e
  VIN abaixo de 7 V desligam as saídas e descarregam o SS (50 µA de carga);
- flip-flop T: o COUNTER do Gecko contando as subidas do relógio; as saídas A (11) e B (14) alternam;
- saídas totem-pole: chave do VC (13) e diodo de 1,5 V em cima, chave de 4 Ω para o GND embaixo.
O PC817 (optoacoplador; os dois lados sem nó em comum):
- LED (A 1, K 2): diodo de 1,05 V com 7,5 Ω; a corrente dele medida;
- fototransistor (C 4, E 3): fonte de corrente do C para o E com a corrente do LED por um atraso de primeira ordem de 2 µs
  (CTR de 100 %); na saturação, um diodo do E para o C (tensão de condução −0,2 V) segura o VCE em ~0,2 V;
- 100 MΩ entre C e E; 5·10¹⁰ Ω de isolamento entre K e E (cada lado pode ter o seu terra).
O TL431 (referência ajustável, regulador shunt; TO-92: 1 REF, 2 A, 3 K):
- referência interna de 2,495 V · 1,001 sobre o A; REF com 1,25 MΩ para o A (~2 µA);
- amplificador: o amp-op do Gecko (60 dB, polo em 100 kHz, saída de −20 a 40 V), resolvido com o circuito;
- saída: diodo do K para a saída do amplificador com 200 Ω (só puxa corrente; ~0,2 Ω de impedância dinâmica com o ganho
  do laço); diodo do A para o K.
As medidas internas (os voltímetros) não vão para o Scope nem para o controle: o servidor pula a folha de um CI."""
import gzip, json, math, re, shutil, sys, urllib.request
from pathlib import Path

_CONF = Path(__file__).resolve().parents[2] / "config/teste.env"
_PORTA = re.search(r"(?m)^MAISIM_PORTA_SIMU=(\d+)", _CONF.read_text()) if _CONF.exists() else None
B = f"http://127.0.0.1:{_PORTA.group(1) if _PORTA else 7201}/maisim/simu/"
LIB = Path.home() / ".cache/maisim_teste/subcircuitos"
CI = Path(__file__).resolve().parents[2] / "ci"
SUB = "SUBCIRCUIT.1"


def api(rota, corpo=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=300).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": json.loads(e.read() or b"{}")}


def ok(r, o):
    if "ERRO" in r or r.get("erro"):
        sys.exit(f"ERRO {o}: {r.get('ERRO') or r.get('erro')}")
    return r


def cmd(op, *args):
    return ok(api("editor/cmd", {"op": op, "args": list(args)}), (op, args))


def folha():
    return next(e for e in api("editor/estado")["folhas"]["0"]["elementos"] if e["nome"] == SUB)["uid"]


def peca(nome, x, y, tipo, nos=(), d=None, **par):
    """Uma peça de potência dentro do CI, ligada por rótulos (nos: o rótulo de cada terminal, na ordem do Gecko)."""
    cmd("CREATE", f"{SUB}#{nome}", x, y, tipo)
    if d is not None:
        for _ in range(4):
            e = next(e for e in api("editor/estado")["folhas"][folha()]["elementos"] if e["nome"] == nome)
            if e["dir"] == d:
                break
            cmd("ROTATE", f"{SUB}#{nome}")
    for k, v in par.items():
        cmd("SETP", f"{SUB}#{nome}", k, v)
    if nos:
        cmd("INNODE", f"{SUB}#{nome}", 0, nos[0])
        cmd("OUTNODE", f"{SUB}#{nome}", 0, nos[1])


def bloco(nome, x, y, tipo, saida=None, entradas=(), **par):
    """Um bloco de controle dentro do CI, ligado por rótulos."""
    cmd("CREATE", f"{SUB}#{nome}", x, y, tipo)
    for k, v in par.items():
        cmd("SETP", f"{SUB}#{nome}", k, v)
    for i, r in enumerate(entradas):
        cmd("INNODE", f"{SUB}#{nome}", i, r)
    if saida:
        cmd("OUTNODE", f"{SUB}#{nome}", 0, saida)


def volt(nome, x, y, rotulo, no1, no2):
    bloco(nome, x, y, "VOLT", saida=rotulo)
    ok(api("editor/mede", {"nome": nome, "tipo": "V", "no1": no1, "no2": no2, "folhas": [folha()]}), nome)


def pino(nome, x, y, rotulo, sx=50, sy=40):
    """Um pino do chip: o terminal na borda da folha (o lado da borda é o lado do pino no bloco) e um toco de fio com o
    rótulo do nó de dentro (sx × sy: o tamanho da folha)."""
    cmd("CREATE", f"{SUB}#CIRCUIT_TERMINAL.{nome}", x, y, "CIRCUIT_TERMINAL")
    cmd("RENAME", f"{SUB}#CIRCUIT_TERMINAL.{nome}", nome)
    e = next(e for e in api("editor/estado")["folhas"][folha()]["elementos"] if e["nome"] == nome)
    px, py = e["terminais"][0]["x"], e["terminais"][0]["y"]
    dx, dy = (2 if px <= 1 else -2 if px >= sx - 1 else 0), (2 if py <= 2 else -2 if py >= sy - 1 else 0)
    ok(api("editor/fio", {"acao": "novo", "cantos": [[px, py], [px + dx, py + dy]], "dom": "LK", "rotulo": rotulo,
                          "folhas": [folha()]}), ("fio", nome))


def ci_555():
    cmd("CREATE", SUB, 20, 10, "SUBCIRCUIT")
    # os pinos, como no símbolo de sempre: RESET e VCC em cima, GND e CTRL embaixo, DIS/THR/TRIG à esquerda, OUT à direita
    # (bloco 8 × 5, folha 50 × 40: o pino fica em ⌊8·x/50⌋ ou ⌊5·y/40⌋)
    pino("RESET", 13, 3, "rst"); pino("VCC", 38, 3, "vcc")
    pino("DIS", 3, 9, "dis"); pino("THR", 3, 17, "thr"); pino("TRIG", 3, 25, "trg")
    pino("OUT", 47, 17, "out")
    pino("GND", 13, 37, "gnd"); pino("CTRL", 38, 37, "ctrl")
    # potência: divisor 3 × 5 kΩ, repouso, entradas, descarga e saída
    peca("R_div1", 8, 8, "R", ("vcc", "ctrl"), 503, R=5e3)
    peca("R_div2", 8, 14, "R", ("ctrl", "low"), 503, R=5e3)
    peca("R_div3", 8, 20, "R", ("low", "gnd"), 503, R=5e3)
    peca("R_q", 12, 14, "R", ("vcc", "gnd"), 503, R=1.67e3)
    peca("R_thr", 16, 8, "R", ("thr", "gnd"), 503, R=100e6)
    peca("R_trg", 16, 14, "R", ("trg", "gnd"), 503, R=100e6)
    peca("R_rst", 16, 20, "R", ("vcc", "rst"), 503, R=1e6)
    peca("S_dis", 20, 8, "S", ("dis", "gnd"), 503, rON=10.0, rOFF=1e8)
    peca("R_out", 20, 14, "R", ("o_int", "out"), 503, R=5.0)
    peca("U_out", 20, 20, "U", ("o_int", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "U_out", "sinal": "u_out", "folhas": [folha()]}), "U_out")
    # o controle em colunas de 6 (a entrada de um bloco fica 2 à esquerda dele e a saída 1 à direita: mais perto, os pinos
    # se tocam e viram o mesmo nó)
    volt("V_vcc", 26, 5, "v_vcc", "vcc", "gnd"); volt("V_thr", 26, 8, "v_thr", "thr", "gnd")
    volt("V_ctrl", 26, 11, "v_ctrl", "ctrl", "gnd"); volt("V_trg", 26, 14, "v_trg", "trg", "gnd")
    volt("V_low", 26, 17, "v_low", "low", "gnd"); volt("V_rst", 26, 20, "v_rst", "rst", "gnd")
    # referências fixas (uma senoide de amplitude zero: um CONST viraria atuação do controle)
    bloco("REF_rst", 26, 24, "SIGNAL", saida="ref_rst", type=402, amplMAX=0.0, offset=0.7, f=50.0)
    bloco("REF_queda", 26, 28, "SIGNAL", saida="queda", type=402, amplMAX=0.0, offset=1.5, f=50.0)
    # comparadores e flip-flop: q = (s ou (q e não r)) e não rst
    bloco("CMP_thr", 32, 8, "GT", saida="r", entradas=("v_thr", "v_ctrl"))
    bloco("CMP_trg", 32, 14, "GT", saida="s", entradas=("v_low", "v_trg"))
    bloco("CMP_rst", 32, 20, "GT", saida="rst_on", entradas=("ref_rst", "v_rst"))
    bloco("NOT_r", 38, 8, "NOT", saida="nr", entradas=("r",))
    bloco("AND_q", 38, 14, "AND", saida="a", entradas=("q", "nr"))
    bloco("NOT_rst", 38, 20, "NOT", saida="nrst", entradas=("rst_on",))
    bloco("OR_s", 44, 14, "OR", saida="so", entradas=("s", "a"))
    bloco("AND_rst", 44, 20, "AND", saida="q", entradas=("so", "nrst"))
    # descarga: liga com a saída em nível baixo
    bloco("NOT_q", 38, 24, "NOT", saida="nq", entradas=("q",))
    bloco("GATE_dis", 44, 24, "GATE", entradas=("nq",))
    ok(api("editor/mede", {"nome": "GATE_dis", "tipo": "G", "componente": "S_dis", "folhas": [folha()]}), "GATE_dis")
    # saída: Q · (VCC − 1,5 V), nunca negativa
    bloco("SUB_alto", 32, 28, "SUB", saida="v_alto", entradas=("v_vcc", "queda"))
    bloco("MUL_out", 38, 28, "MUL", saida="v_q", entradas=("q", "v_alto"))
    bloco("LIM_out", 44, 28, "LIMIT", saida="u_out", entradas=("v_q",), min=0.0, max=1e3)
    cmd("CREATE", f"{SUB}#TEXT.1", 4, 31, "TEXT")
    confere_rotulos()


def sub_grande(bx, by, sx, sy):
    """Um SUBCIRCUIT com o bloco bx × by e a folha de dentro sx × sy. O tamanho da folha não muda pela interface remota do
    Gecko: o subcircuito vazio vai para a biblioteca de teste, o arquivo ganha o tamanho e ele volta para a folha."""
    cmd("CREATE", SUB, 20, 10, "SUBCIRCUIT")
    cmd("SETP", SUB, "blockSizeX", bx); cmd("SETP", SUB, "blockSizeY", by)
    cmd("CREATE", f"{SUB}#TEXT.1", 4, 34, "TEXT")        # a caixa da marca (um subcircuito vazio não vai para a biblioteca)
    ok(api("editor/biblioteca", {"acao": "salvar", "nome": SUB, "nome_lib": "_folha_grande", "sobrescrever": True}), "salvar vazio")
    arq = LIB / "_folha_grande.ipes"
    bruto = arq.read_bytes(); gz = bruto[:2] == b"\x1f\x8b"
    t = (gzip.decompress(bruto) if gz else bruto).decode("latin-1")
    t, n = re.subn(r"\nworksheetSizeX \d+\nworksheetSizeY \d+", f"\nworksheetSizeX {sx}\nworksheetSizeY {sy}", t, count=1)
    assert n == 1, "sem o tamanho da folha"
    arq.write_bytes(gzip.compress(t.encode("latin-1")) if gz else t.encode("latin-1"))
    api("editor/novo", {"modo": "descartar"})
    r = ok(api("editor/biblioteca", {"acao": "inserir", "nome_lib": "_folha_grande", "x": 20, "y": 10, "folha": "0"}), "inserir vazio")
    assert r.get("inserido") == SUB, r
    arq.unlink()


def ci_sg3525():
    """O SG3525 (DIP-16): controlador PWM de tensão com duas saídas alternadas (push-pull, meia ponte). Bloco 10 × 8, folha
    100 × 80 (o pino fica em ⌊x/10⌋, ⌊y/10⌋): à esquerda o amplificador de erro e o controle (INV, NI, COMP, SS, SD,
    SYNC), à direita VREF, OSC e as saídas, em cima VIN e VC, embaixo RT, CT, DIS e GND."""
    sub_grande(10, 8, 100, 80)
    P = dict(sx=100, sy=80)
    pino("INV", 3, 15, "inv", **P); pino("NI", 3, 25, "ni", **P); pino("COMP", 3, 35, "comp", **P)
    pino("SS", 3, 45, "ss", **P); pino("SD", 3, 55, "sd", **P); pino("SYNC", 3, 65, "sync", **P)
    pino("VREF", 97, 15, "vref", **P); pino("OSC", 97, 25, "osc", **P); pino("OUTA", 97, 45, "outa", **P); pino("OUTB", 97, 55, "outb", **P)
    pino("VIN", 25, 3, "vin", **P); pino("VC", 75, 3, "vc", **P)
    pino("RT", 15, 77, "rt", **P); pino("CT", 35, 77, "ct", **P); pino("DIS", 55, 77, "dis", **P); pino("GND", 85, 77, "gnd", **P)
    # potência: consumo, referência de 5,1 V, oscilador (RT espelhado no CT), descarga, partida suave, entradas
    peca("R_q", 8, 8, "R", ("vin", "gnd"), 503, R=2.5e3)
    peca("U_ref", 8, 14, "U", ("vref_i", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "U_ref", "sinal": "u_ref", "folhas": [folha()]}), "U_ref")
    peca("R_ref", 12, 14, "R", ("vref_i", "vref"), 503, R=1.0)
    peca("U_rt", 8, 20, "U", ("rt", "gnd"), 503, type=401, uDC=V_RT)
    peca("I_ct", 8, 26, "I", ("gnd", "ct"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_ct", "sinal": "i_ct", "folhas": [folha()]}), "I_ct")
    # a descarga puxa o DIS para V_DESC (não para 0 V): o CT cai de V_PICO a V_VALE em RD·CT·ln((V_PICO − V_DESC)/(V_VALE −
    # V_DESC)) = 3·RD·CT, o tempo morto da conta de sempre; e, com o comparador do vale um passo atrasado, o CT não despenca
    # até 0 V quando RD·CT é da ordem do passo (o que alongava o período seguinte)
    peca("S_dis", 8, 32, "S", ("dis", "desc"), 503, rON=5.0, rOFF=1e8)
    peca("U_desc", 12, 32, "U", ("desc", "gnd"), 503, type=401, uDC=V_DESC)
    peca("I_ss", 8, 38, "I", ("gnd", "ss"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_ss", "sinal": "i_ss", "folhas": [folha()]}), "I_ss")
    peca("S_ss", 8, 44, "S", ("ss", "gnd"), 503, rON=100.0, rOFF=1e8)
    peca("R_sd", 8, 50, "R", ("sd", "gnd"), 503, R=10e6); peca("R_sync", 12, 50, "R", ("sync", "gnd"), 503, R=10e6)
    peca("R_ni", 16, 50, "R", ("ni", "gnd"), 503, R=10e6); peca("R_inv", 20, 50, "R", ("inv", "gnd"), 503, R=10e6)
    peca("U_osc", 12, 26, "U", ("o_int", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "U_osc", "sinal": "u_osc", "folhas": [folha()]}), "U_osc")
    peca("R_osc", 16, 26, "R", ("o_int", "osc"), 503, R=1e3)
    # o amplificador de erro: o amp-op do Gecko (resolvido com o circuito): 80 dB, polo em 200 Hz (≈ 2 MHz de ganho × banda),
    # saída de 0,2 a 5 V (o limite vale antes do divisor interno de 100/101), entradas com 10 MΩ entre si
    cmd("CREATE", f"{SUB}#EA", 16, 64, "OP-AMP")
    for k, v in (("gain", 1e4), ("fp", 2 * 3.141592653589793 * 200), ("U_max", 5.0 * 1.01), ("U_min", 0.2 * 1.01), ("rIN", 10e6), ("rOUT", 100.0)):
        cmd("SETP", f"{SUB}#EA", k, v)
    cmd("INNODE", f"{SUB}#EA", 0, "ni"); cmd("INNODE", f"{SUB}#EA", 1, "inv")
    cmd("OUTNODE", f"{SUB}#EA", 0, "comp"); cmd("OUTNODE", f"{SUB}#EA", 1, "gnd")
    # saídas totem-pole: em cima uma chave do VC e um diodo de 1,5 V (a queda do par Darlington), embaixo uma chave para o GND
    for lado, y in (("a", 8), ("b", 14)):
        peca(f"S_{lado}h", 20, y, "S", ("vc", f"x{lado}"), 503, rON=2.0, rOFF=1e8)
        peca(f"D_{lado}", 24, y, "D", (f"x{lado}", f"out{lado}"), 503, uF=1.5, rON=2.0, rOFF=1e8)
        peca(f"S_{lado}l", 28, y, "S", (f"out{lado}", "gnd"), 503, rON=4.0, rOFF=1e8)
    # o controle, em colunas de 7 e linhas de 4: medidas e referências
    volt("V_vin", 36, 6, "v_vin", "vin", "gnd"); volt("V_ct", 36, 10, "v_ct", "ct", "gnd"); volt("V_ss", 36, 14, "v_ss", "ss", "gnd")
    volt("V_sd", 36, 18, "v_sd", "sd", "gnd"); volt("V_sync", 36, 22, "v_sync", "sync", "gnd"); volt("V_comp", 36, 26, "v_comp", "comp", "gnd")
    bloco("A_rt", 36, 30, "AMP", saida="i_rt")
    ok(api("editor/mede", {"nome": "A_rt", "tipo": "I", "componente": "U_rt", "folhas": [folha()]}), "A_rt")
    for nome, y, rot, v in (("REF_pk", 34, "ref_pk", V_PICO), ("REF_vl", 38, "ref_vl", V_VALE), ("REF_sd", 42, "ref_sd", 0.8),
                            ("REF_sync", 46, "ref_sync", 1.4), ("REF_uv", 50, "ref_uv", 7.0), ("REF_5", 54, "ref_5", 5.1), ("REF_queda", 58, "ref_queda", 2.0),
                            ("REF_meio", 62, "ref_meio", 0.5), ("REF_1e5", 66, "ref_1e5", 1.5)):
        bloco(nome, 36, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    # comparadores
    bloco("CMP_pk", 43, 6, "GT", saida="pk", entradas=("v_ct", "ref_pk"))
    bloco("CMP_sy", 43, 10, "GT", saida="sy", entradas=("v_sync", "ref_sync"))
    bloco("CMP_vl", 43, 14, "GT", saida="vl", entradas=("ref_vl", "v_ct"))
    bloco("CMP_sd", 43, 18, "GT", saida="sdon", entradas=("v_sd", "ref_sd"))
    bloco("CMP_uv", 43, 22, "GT", saida="uv", entradas=("v_vin", "ref_uv"))
    bloco("CMP_ssm", 43, 26, "GT", saida="ssok", entradas=("ref_5", "v_ss"))
    bloco("SUB_ref", 43, 30, "SUB", saida="vr1", entradas=("v_vin", "ref_queda"))
    bloco("GAIN_ct", 43, 34, "GAIN", saida="i_ct", entradas=("i_rt",), r0=-K_ESPELHO)   # a corrente do U_rt sai do + : o sinal troca
    bloco("MIN_pwm", 43, 38, "MIN", saida="vpwm", entradas=("v_comp", "v_ss"))
    # o relógio (a descarga do CT): liga no pico ou no SYNC, desliga no vale
    bloco("OR_set", 50, 6, "OR", saida="dset", entradas=("pk", "sy"))
    bloco("NOT_vl", 50, 10, "NOT", saida="nvl", entradas=("vl",))
    bloco("NOT_sd", 50, 14, "NOT", saida="nsd", entradas=("sdon",))
    bloco("NOT_uv", 50, 18, "NOT", saida="nuv", entradas=("uv",))
    bloco("LIM_ref", 50, 22, "LIMIT", saida="vr2", entradas=("vr1",), min=0.0, max=1e3)
    bloco("CMP_pwm", 50, 26, "GE", saida="cmpoff", entradas=("v_ct", "vpwm"))   # ≥: com o SS e o CT em 0 (a partida), desligada
    bloco("AND_hold", 57, 6, "AND", saida="hold", entradas=("clk", "nvl"))
    bloco("MIN_ref", 57, 10, "MIN", saida="u_ref", entradas=("vr2", "ref_5"))
    bloco("OR_off", 57, 14, "OR", saida="off1", entradas=("cmpoff", "sdon"))
    bloco("OR_ssd", 57, 18, "OR", saida="ssdis", entradas=("sdon", "nuv"))
    bloco("AND_ss1", 57, 22, "AND", saida="ss1", entradas=("nsd", "ssok"))
    bloco("OR_clk", 64, 6, "OR", saida="clk", entradas=("dset", "hold"))
    bloco("NOT_clk", 64, 10, "NOT", saida="nclk", entradas=("clk",))
    bloco("AND_plh", 64, 14, "AND", saida="plh", entradas=("pl", "nclk"))
    bloco("GATE_ss", 64, 18, "GATE", entradas=("ssdis",))
    ok(api("editor/mede", {"nome": "GATE_ss", "tipo": "G", "componente": "S_ss", "folhas": [folha()]}), "GATE_ss")
    bloco("AND_ss", 64, 22, "AND", saida="ssg", entradas=("ss1", "uv"))
    bloco("GATE_dis", 71, 6, "GATE", entradas=("clk",))
    ok(api("editor/mede", {"nome": "GATE_dis", "tipo": "G", "componente": "S_dis", "folhas": [folha()]}), "GATE_dis")
    bloco("GAIN_osc", 71, 10, "GAIN", saida="u_osc", entradas=("clk",), r0=4.0)
    bloco("OR_pl", 71, 14, "OR", saida="pl", entradas=("off1", "plh"))           # a trava do PWM: um pulso por ciclo
    bloco("GAIN_ss", 71, 18, "GAIN", saida="i_ss", entradas=("ssg",), r0=50e-6)
    # o flip-flop T: o contador do Gecko conta as subidas do relógio (a borda fica dentro dele, sem depender da ordem dos
    # blocos) e zera ao chegar em 2; s = (contagem = 1). Um flip-flop mestre-escravo em portas errava: o "não relógio"
    # chega um passo depois do relógio e apagava o estado na borda
    bloco("NOT_s", 71, 22, "NOT", saida="ns", entradas=("s",))
    bloco("CNT", 71, 26, "COUNTER", saida="cnt", entradas=("clk", "rcnt"))
    bloco("NOT_pl", 78, 6, "NOT", saida="npl", entradas=("pl",))
    bloco("CMP_c1", 78, 26, "GT", saida="c1", entradas=("cnt", "ref_meio"))
    bloco("CMP_c2", 78, 30, "GT", saida="c2", entradas=("ref_1e5", "cnt"))
    bloco("CMP_rc", 78, 34, "GT", saida="rcnt", entradas=("cnt", "ref_1e5"))
    bloco("AND_s", 85, 30, "AND", saida="s", entradas=("c1", "c2"))
    # as saídas: ligadas fora do relógio, antes do PWM desligar, com VIN acima do UVLO; A e B alternam
    bloco("AND_on1", 85, 6, "AND", saida="on1", entradas=("npl", "nclk"))
    # na partida, a trava (que depende dela mesma) ainda vale 0 no 1º passo: o "nem PWM nem SD desligando" direto, sem passar
    # pela trava, segura as saídas nesse passo (no resto do tempo a trava já inclui isso)
    bloco("NOT_off", 78, 10, "NOT", saida="noff", entradas=("off1",))
    bloco("AND_uvo", 78, 14, "AND", saida="uvo", entradas=("uv", "noff"))
    bloco("AND_on", 85, 10, "AND", saida="on", entradas=("on1", "uvo"))
    bloco("AND_a", 85, 14, "AND", saida="a", entradas=("on", "s"))
    bloco("AND_b", 85, 18, "AND", saida="b", entradas=("on", "ns"))
    bloco("NOT_a", 85, 22, "NOT", saida="na", entradas=("a",))
    bloco("NOT_b", 85, 26, "NOT", saida="nb", entradas=("b",))
    for nome, y, ent, chave in (("GATE_ah", 6, "a", "S_ah"), ("GATE_al", 10, "na", "S_al"), ("GATE_bh", 14, "b", "S_bh"), ("GATE_bl", 18, "nb", "S_bl")):
        bloco(nome, 92, y, "GATE", entradas=(ent,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave, "folhas": [folha()]}), nome)
    confere_rotulos()


# o oscilador do SG3525: o CT sobe de V_VALE a V_PICO com a corrente do RT espelhada (k·V_RT/RT); a conta de sempre
# f ≈ 1/(CT·(0,7·RT + 3·RD)) pede k·V_RT = (V_PICO − V_VALE)/0,7
V_PICO, V_VALE, V_RT = 3.3, 0.9, 2.0
K_ESPELHO = (V_PICO - V_VALE) / 0.7 / V_RT
V_DESC = (math.e ** 3 * V_VALE - V_PICO) / (math.e ** 3 - 1)     # ≈ 0,774 V: ln((3,3 − V_DESC)/(0,9 − V_DESC)) = 3


def ci_pc817():
    """O PC817 (DIP-4): optoacoplador, um LED e um fototransistor sem nó em comum. Bloco 6 × 4, folha 60 × 40 (o pino fica
    em ⌊x/10⌋, ⌊y/10⌋): à esquerda o LED (A em cima, K embaixo), à direita o transistor (C em cima, E embaixo), com os
    números do chip (1 A, 2 K, 3 E, 4 C)."""
    sub_grande(6, 4, 60, 40)
    P = dict(sx=60, sy=40)
    pino("A", 3, 15, "a", **P); pino("K", 3, 35, "k", **P)
    pino("C", 57, 15, "c", **P); pino("E", 57, 35, "e", **P)
    # o LED: 1,05 V e 7,5 Ω (1,2 V com 20 mA)
    peca("D_led", 12, 15, "D", ("a", "k"), 503, uF=1.05, rON=7.5, rOFF=1e8)
    # o transistor: a corrente do LED, atrasada (o polo de ~80 kHz do fototransistor) e vezes o CTR, do C para o E; na
    # saturação um diodo do E para o C segura o VCE em 0,2 V e leva o que sobra da corrente
    peca("I_c", 40, 15, "I", ("c", "e"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_c", "sinal": "i_c", "folhas": [folha()]}), "I_c")
    peca("D_sat", 46, 15, "D", ("e", "c"), 503, uF=-0.2, rON=0.5, rOFF=1e8)
    peca("R_ce", 52, 15, "R", ("c", "e"), 503, R=100e6)
    # o isolamento entre os dois lados (5·10¹⁰ Ω, como na folha de dados): sem ele, um lado sem terra próprio ficaria solto
    peca("R_iso", 30, 30, "R", ("k", "e"), 503, R=5e10)
    bloco("A_led", 16, 22, "AMP", saida="i_f")
    ok(api("editor/mede", {"nome": "A_led", "tipo": "I", "componente": "D_led", "folhas": [folha()]}), "A_led")
    bloco("PT1_c", 24, 22, "PT1", saida="i_c", entradas=("i_f",), T=2e-6)
    confere_rotulos()


def ci_tl431():
    """O TL431 (TO-92: 1 REF, 2 A, 3 K): referência ajustável (regulador shunt). Bloco 4 × 4, folha 40 × 40 (o pino fica em
    ⌊x/10⌋, ⌊y/10⌋): o K em cima, o A embaixo, o REF à esquerda, como no símbolo."""
    sub_grande(4, 4, 40, 40)
    P = dict(sx=40, sy=40)
    pino("K", 20, 3, "k", **P); pino("REF", 3, 20, "ref", **P); pino("A", 20, 37, "a", **P)
    # a referência interna sobre o anodo: 2,495 V · 1,001 (o ganho de 60 dB do amplificador deixa 1/1001 de erro: assim o
    # REF fica em 2,495 V regulando) e a corrente de entrada do REF (~2 µA com 2,5 V)
    peca("U_vr", 8, 28, "U", ("vr", "a"), 503, type=401, uDC=2.495 * 1.001)
    peca("R_ref", 12, 28, "R", ("ref", "a"), 503, R=1.25e6)
    # o amplificador: o amp-op do Gecko (resolvido com o circuito), 60 dB (o ganho em baixa frequência do chip) e polo em
    # 100 kHz: saindo do corte ele volta em ~4 µs, como o chip. O polo de ~1 kHz do chip fica de fora: num RC de entrada ou
    # no próprio amp-op, ele faria a saída levar décimos de ms para sair do corte (e o amp-op do Gecko tem ~10 MΩ de
    # entrada, que dividiriam com o RC). O REF acima de 2,495 V baixa a saída, até −20 V (100 mA pelos 200 Ω abaixo)
    cmd("CREATE", f"{SUB}#EA", 20, 20, "OP-AMP")
    for k, v in (("gain", 1e3), ("fp", 2 * math.pi * 1e5), ("U_max", 40.0 * 1.01), ("U_min", -20.0 * 1.01), ("rIN", 10e6), ("rOUT", 1.0)):
        cmd("SETP", f"{SUB}#EA", k, v)
    cmd("INNODE", f"{SUB}#EA", 0, "vr"); cmd("INNODE", f"{SUB}#EA", 1, "ref")
    cmd("OUTNODE", f"{SUB}#EA", 0, "o"); cmd("OUTNODE", f"{SUB}#EA", 1, "a")
    # a saída do chip só puxa corrente (do K para o A): um diodo do K para a saída do amplificador, com 200 Ω (o ganho de
    # 1000 do laço os divide na impedância dinâmica de ~0,2 Ω do chip; 5 A/V de transcondutância); com o REF abaixo da
    # referência a saída sobe e o diodo abre (o K fica solto, com 100 MΩ de fuga). O diodo do A para o K, como no chip: o
    # K não desce mais de ~0,7 V abaixo do A
    peca("D_k", 30, 12, "D", ("k", "o"), 503, uF=0.0, rON=200.0, rOFF=1e8)
    peca("D_inv", 34, 12, "D", ("a", "k"), 503, uF=0.7, rON=1.0, rOFF=1e8)
    confere_rotulos()


def confere_rotulos():
    """Nenhum rótulo mudou ao montar: pinos que se tocam viram o mesmo nó e o editor iguala os rótulos (uma saída
    aparece em dois blocos)."""
    els = [e for e in api("editor/estado")["folhas"][folha()]["elementos"] if e["dom"] == "CONTROL" and e["saidas"]]
    for e in els:
        outros = [x["nome"] for x in els if x["nome"] != e["nome"] and e["saidas"][0] in x["saidas"]]
        if e["saidas"][0] and outros:
            sys.exit(f"ERRO: a saída {e['saidas'][0]} de {e['nome']} também é de {outros}")


CIS = {"555": ci_555, "SG3525": ci_sg3525, "PC817": ci_pc817, "TL431": ci_tl431}


def marca(caminho, ident):
    """Grava a marca do CI na caixa de texto de dentro (o Gecko só edita esse texto na janela dele) e tira a pasta da linha
    path (o arquivo vai para o repositório)."""
    bruto = caminho.read_bytes()
    gz = bruto[:2] == b"\x1f\x8b"
    t = (gzip.decompress(bruto) if gz else bruto).decode("latin-1")
    t, n = re.subn(r"(\ntitle_string)[ \t]+[^\n]*", rf"\1 MaiSim CI: {ident}", t, count=1)
    assert n == 1, "sem caixa de texto"
    t = re.sub(r"(?m)^path [^\n]*$", f"path {ident}.ipes", t)      # sem a pasta de quem montou
    dados = t.encode("latin-1")
    caminho.write_bytes(gzip.compress(dados) if gz else dados)


def main():
    nomes = [a for a in sys.argv[1:] if not a.startswith("--")] or list(CIS)
    for ident in nomes:
        api("editor/novo", {"modo": "descartar"})
        CIS[ident]()
        ok(api("editor/biblioteca", {"acao": "salvar", "nome": SUB, "nome_lib": ident, "sobrescrever": True}), "salvar")
        arq = LIB / f"{ident}.ipes"
        marca(arq, ident)
        print(f"{ident}: {arq}")
        if "--ci" in sys.argv:
            CI.mkdir(exist_ok=True)
            shutil.copy(arq, CI / f"{ident}.ipes")
            print(f"  → {CI / f'{ident}.ipes'}")


if __name__ == "__main__":
    main()
