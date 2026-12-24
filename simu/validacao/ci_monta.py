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
O UC3843 (controlador PWM em modo corrente; DIP-8: 1 COMP, 2 VFB, 3 ISENSE, 4 RT/CT, 5 GND, 6 OUTPUT, 7 VCC, 8 VREF):
- VREF de 5,0 V ligado pelo UVLO (8,4 / 7,6 V, com histerese); consumo de 30 kΩ mais ~11 mA ligado;
- oscilador: o RT carrega o CT do VREF; de 2,8 V a chave descarrega até 1,2 V no tempo de ~8,3 mA (saída desligada);
- amplificador de erro: o amp-op do Gecko (90 dB, polo em 30 kHz, saída de 0,7 a 6,2 V) com o NI em 2,5 V; o COMP
  fornece ~1 mA (5,6 kΩ) e puxa mais (diodo com 1 kΩ);
- a saída liga no fim da descarga e desliga (trava até o próximo ciclo) quando o ISENSE passa de (V_COMP − 1,4)/3, no
  máximo 1 V; totem-pole com 1,5 V de queda em cima.
O IR2110 (driver de meia ponte; DIP-14: 1 LO, 2 COM, 3 VCC, 5 VS, 6 VB, 7 HO, 9 VDD, 10 HIN, 11 SD, 12 LIN, 13 VSS; 4, 8 e 14
sem ligação):
- saídas: duas chaves de 7,5 Ω cada (alta entre VB e VS, baixa entre VCC e COM);
- entradas contra VDD/2 sobre o VSS; SD desliga as duas; UVLO do VCC e do VBS (8,6 / 8,2 V, com histerese);
- consumo por resistores; entradas com 750 kΩ para o VSS; 10 MΩ entre o VSS e o COM.
O LM317 (TO-220: 1 ADJ, 2 OUT, 3 IN) e o 7805 (1 IN, 2 GND, 3 OUT), reguladores lineares, o mesmo miolo (regulador()):
- amplificador de erro: amp-op do Gecko (ganho 3000, polo 3,3 kHz) com a saída sobre um nó 45 V abaixo do IN (a corrente
  vem do IN; o estado inicial é o desligado), entrada presa em ±50 mV por diodos (o limite do amp-op age um passo depois);
- queda mínima pelo limite de cima do amp-op; diodo e 0,1 Ω até o OUT; limite de corrente por um segundo amp-op em série
  com a referência (sem diodo: um diodo puxando a referência fazia o Gecko abortar);
- I_ADJ 50 µA (LM317) ou I_Q 4,2 mA (7805) por fonte de corrente.
Os 74HC (DIP-14, VCC no 14, GND no 7; ci_74()): 74HC00 NAND, 74HC02 NOR, 74HC04 NOT, 74HC08 AND, 74HC14 NOT Schmitt,
74HC32 OR, 74HC86 XOR, 74HC74 dois flip-flops D:
- entradas: 10 MΩ ao GND e comparador contra VCC/2 (o 74HC14: 0,53 e 0,31·VCC, com memória);
- lógica em blocos de controle (o 74HC74: mestre-escravo de AND/OR/NOT, PRE e CLR forçando os dois);
- saídas: duas chaves de 50 Ω (VCC e GND).
O TLP250 (DIP-8: 2 A, 3 K, 5 GND, 6 VO, 8 VCC): LED 1,45 V/12 Ω; a corrente medida acima de 1,5 mA liga a saída 0,15 µs
depois (bloco DELAY, parâmetro T); saída por duas chaves de 8 Ω; 5·10¹⁰ Ω de isolamento.
O IR2104 (DIP-8: 1 VCC, 2 IN, 3 SD, 4 COM, 5 LO, 6 VS, 7 HO, 8 VB): entradas contra 1,9 V; IN atrasado 150 ns e cada saída
só liga com o seu lado pedido há 520 ns (o tempo morto); UVLO do VCC 8,9/8,2 V; SD ativo em 0; saídas 70 Ω/42 Ω.
O TC4420 (DIP-8: VDD 1/8, IN 2, GND 4/5, OUT 6/7): entrada contra 1,6 V, saída 55 ns depois por duas chaves de 2,5 Ω.
O LM358 (amp_op()): ganho 10⁵ referido à entrada −, polo de 10 Hz fora (1 GΩ, 16 pF, preso entre GND e VCC − 1,5 V por
diodos) e um seguidor; o LM393: comparador de controle, 0,3 µs, chave de 60 Ω em coletor aberto.
O ACS712 (acs712(): 05B 185 mV/A, 20A 100 mV/A, 30A 66 mV/A): 1,2 mΩ isolado; VCC·(0,5 + S·I/5) numa fonte controlada,
1,7 kΩ ao FILTER com ~1,2 nF (80 kHz) e um seguidor até o VIOUT.
O AMC1301: 8,2 · (INP − INN) num bloco, cortado em ±2,49 V, 0,8 µs de atraso, metade para cada saída em torno de 1,39 V,
cada uma por fonte controlada, RC de 200 kHz e seguidor; 22 kΩ de entrada, 10 GΩ entre GND1 e GND2.
O TCA785 (DIP-16, controle de fase): VSYNC preso por dois diodos, a meia onda pelo sinal dele; em cada passagem por zero uma
chave de 1 Ω leva o C10 a 0,225 V por 80 µs; o R9 preso em 3,1 V e a corrente dele · 1,1 carrega o C10 do VS (teto VS − 2 V
por diodo); a rampa passando do V11 dispara Q2 (meia onda positiva) ou Q1 (negativa) até o C12 (+ ~48 pF de dentro, ~4 µA)
chegar a 2,5 V; I, L, Q1N, Q2N, QU e QZ em blocos; Q1 e Q2 por 2 Ω de VS − 2 V, os de coletor aberto por 200 Ω.
O MOC3021 e o MOC3041 (moc30xx(); DIP-6: 1 A, 2 K, 4 MT1, 6 MT2): LED de 1,15 ou 1,25 V; o TRIAC em dois tiristores
antiparalelos (1,0 V + 8 Ω, 10 MΩ desligado), com a porta liberada pela corrente do LED acima de 8 mA; o MOC3041 só com
menos de 5 V entre MT2 e MT1 (o detector de zero); 5·10¹⁰ Ω de isolamento.
O POT (potenciômetro; 1 A, 2 W, 3 B): duas chaves S sempre ligadas (o GATE num SIGNAL de amplitude 0 e offset 1), com
rON = R·k entre o A e o cursor W e R·(1 − k) entre o W e o B (no mínimo 1 mΩ cada); R e k mudam pelas propriedades do bloco
(POST /editor/pot) e, com a rodada andando, pelo controle ao vivo (o servidor escreve o rON das duas no mesmo passo).
Montado com 10 kΩ e k = 0,5. Sem perdas de chaveamento: as chaves nunca chaveiam. O RVAR (A, B) é o mesmo
potenciômetro só com 2 pinos, como resistor variável: o R·k entre o A e o B, com o W ligado no B por dentro.
A CHAVE e o BOTAO (1, 2): uma chave S de 10 mΩ/1 GΩ comandada por um CONST de dentro (CMD, 0 ou 1), que o servidor escreve com
a rodada andando (o clique no desenho) e com ela parada (a posição de repouso). O LED (1 A, 2 K): um diodo de 1,8 V/10 Ω e a
corrente dele num integrador (INT_q), de onde sai a média do brilho.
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


def ci_pot():
    """O POT (1 A, 2 W, 3 B): o potenciômetro. Bloco 4 × 4, folha 40 × 40: o A à esquerda, o B à direita e o cursor W em
    cima, como no símbolo. As chaves S_aw e S_wb são as que o servidor procura (potenciometros())."""
    sub_grande(4, 4, 40, 40)
    P = dict(sx=40, sy=40)
    pino("A", 3, 20, "a", **P); pino("W", 20, 3, "w", **P); pino("B", 37, 20, "b", **P)
    peca("S_aw", 12, 20, "S", ("a", "w"), 503, rON=5e3, rOFF=1e9)
    peca("S_wb", 28, 20, "S", ("w", "b"), 503, rON=5e3, rOFF=1e9)
    bloco("ON", 12, 30, "SIGNAL", saida="on", type=402, amplMAX=0.0, offset=1.0, f=50.0)
    bloco("GATE_aw", 18, 30, "GATE", entradas=("on",))
    ok(api("editor/mede", {"nome": "GATE_aw", "tipo": "G", "componente": "S_aw", "folhas": [folha()]}), "GATE_aw")
    bloco("GATE_wb", 26, 30, "GATE", entradas=("on",))
    ok(api("editor/mede", {"nome": "GATE_wb", "tipo": "G", "componente": "S_wb", "folhas": [folha()]}), "GATE_wb")
    confere_rotulos()


def ci_rvar():
    """O RVAR (1 A, 2 B): o potenciômetro só com 2 pinos (o resistor variável): o R·k entre o A e o cursor, que está ligado no B por
    dentro; o resto da trilha fica solto aqui dentro. As mesmas S_aw e S_wb do POT, para o servidor ler e mudar os dois do mesmo
    jeito, e o A e o B no mesmo lugar: pot_pinos (servidor) troca um pelo outro sem mexer nos fios. Bloco 4 × 4, folha 40 × 40."""
    sub_grande(4, 4, 40, 40)
    P = dict(sx=40, sy=40)
    pino("A", 3, 20, "a", **P); pino("B", 37, 20, "w", **P)
    peca("S_aw", 12, 20, "S", ("a", "w"), 503, rON=5e3, rOFF=1e9)
    peca("S_wb", 28, 12, "S", ("w", "b"), 503, rON=5e3, rOFF=1e9)
    bloco("ON", 12, 30, "SIGNAL", saida="on", type=402, amplMAX=0.0, offset=1.0, f=50.0)
    bloco("GATE_aw", 18, 30, "GATE", entradas=("on",))
    ok(api("editor/mede", {"nome": "GATE_aw", "tipo": "G", "componente": "S_aw", "folhas": [folha()]}), "GATE_aw")
    bloco("GATE_wb", 26, 30, "GATE", entradas=("on",))
    ok(api("editor/mede", {"nome": "GATE_wb", "tipo": "G", "componente": "S_wb", "folhas": [folha()]}), "GATE_wb")
    confere_rotulos()


def contato():
    """A CHAVE e o BOTAO (1 e 2, os dois lados do contato): uma chave S (10 mΩ fechada, 1 GΩ aberta) com o GATE num CONST de
    dentro, o CMD: 0 aberta, 1 fechada. O CMD é o que o servidor escreve (pecas_vivas()): com a simulação parada, a posição em
    que a peça fica no arquivo; com ela rodando, o clique no desenho. Bloco 4 × 3, folha 40 × 30, os pinos na linha do meio."""
    sub_grande(4, 3, 40, 30)
    P = dict(sx=40, sy=30)
    pino("1", 3, 15, "a", **P); pino("2", 37, 15, "b", **P)
    peca("S_c", 20, 12, "S", ("a", "b"), 503, rON=10e-3, rOFF=1e9)
    bloco("CMD", 10, 24, "CONST", saida="cmd", const=0.0)
    bloco("GATE_c", 18, 24, "GATE", entradas=("cmd",))
    ok(api("editor/mede", {"nome": "GATE_c", "tipo": "G", "componente": "S_c", "folhas": [folha()]}), "GATE_c")
    confere_rotulos()


def ci_chave(): contato()
def ci_botao(): contato()


def ci_led():
    """O LED (1 A, 2 K): um diodo de 1,8 V com 10 Ω (2,0 V com 20 mA, o vermelho; a cor muda a tensão, LED_CORES no servidor)
    e a corrente dele num integrador, INT_q: o servidor lê a carga de tempos em tempos e a diferença dividida pelo tempo é a
    corrente média exata do trecho, que dá o brilho (um PWM acende menos). Bloco 4 × 3, folha 40 × 30."""
    sub_grande(4, 3, 40, 30)
    P = dict(sx=40, sy=30)
    pino("A", 3, 15, "a", **P); pino("K", 37, 15, "k", **P)
    peca("D_led", 20, 12, "D", ("a", "k"), 503, uF=1.8, rON=10.0, rOFF=1e8)
    bloco("A_led", 10, 24, "AMP", saida="i_f")
    ok(api("editor/mede", {"nome": "A_led", "tipo": "I", "componente": "D_led", "folhas": [folha()]}), "A_led")
    bloco("INT_q", 20, 24, "INT", saida="q", entradas=("i_f",), a1=1.0, y0=0.0, min=-1e9, max=1e9)
    confere_rotulos()


def uc384x(v_on=8.4, v_off=7.6, metade=False):
    """O UC3842/3/4/5 (DIP-8): controlador PWM em modo corrente, uma saída. v_on / v_off: o UVLO (16 / 10 V no UC3842 e no
    UC3844, 8,4 / 7,6 V no UC3843 e no UC3845); metade: o flip-flop de dentro do UC3844 e do UC3845, que deixa a saída ligar
    só em ciclos alternados do oscilador (a saída em metade da frequência, até 50 %). Bloco 8 × 6, folha 80 × 60 (o pino fica em ⌊x/10⌋,
    ⌊y/10⌋), com os pinos na ordem do chip: à esquerda 1 COMP, 2 VFB, 3 ISENSE, 4 RTCT (o RT/CT do chip); à direita 8 VREF, 7 VCC, 6 OUTPUT,
    5 GND."""
    sub_grande(8, 6, 80, 60)
    P = dict(sx=80, sy=60)
    pino("COMP", 3, 15, "comp", **P); pino("VFB", 3, 25, "vfb", **P); pino("ISENSE", 3, 35, "isense", **P); pino("RTCT", 3, 45, "rtct", **P)
    pino("VREF", 77, 15, "vref", **P); pino("VCC", 77, 25, "vcc", **P); pino("OUTPUT", 77, 35, "out", **P); pino("GND", 77, 45, "gnd", **P)
    # consumo: ~0,5 mA abaixo do UVLO (a partida por um resistor) e ~11 mA ligado
    peca("R_q", 8, 8, "R", ("vcc", "gnd"), 503, R=30e3)
    peca("S_q", 12, 8, "S", ("vcc", "q"), 503, rON=1.0, rOFF=1e8)
    peca("R_q2", 16, 8, "R", ("q", "gnd"), 503, R=1.4e3)
    # a referência de 5,0 V: só com o VCC acima do UVLO (como no chip), com ~1 Ω de saída
    peca("U_ref", 8, 14, "U", ("vref_i", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "U_ref", "sinal": "u_ref", "folhas": [folha()]}), "U_ref")
    peca("R_ref", 12, 14, "R", ("vref_i", "vref"), 503, R=1.0)
    # o oscilador: o RT (de fora) carrega o CT do VREF; no pico (2,8 V) o chip descarrega o CT até o vale (1,2 V), com a
    # saída desligada. A descarga: uma chave para U_DESC com RD (o tempo de uma descarga de ~8,3 mA, a do chip; mais
    # devagar perto do vale, para o CT não passar do vale num passo)
    peca("S_dis", 8, 20, "S", ("rtct", "desc"), 503, rON=RD_UC, rOFF=1e8)
    peca("U_desc", 12, 20, "U", ("desc", "gnd"), 503, type=401, uDC=V_DESC_UC)
    peca("R_is", 16, 20, "R", ("isense", "gnd"), 503, R=10e6)
    # o amplificador de erro: o amp-op do Gecko (resolvido com o circuito) com o NI numa referência interna de 2,5 V,
    # 90 dB, saída de 0,7 a 6,2 V; a saída fornece ~1 mA (5,6 kΩ) e puxa mais (um diodo com 1 kΩ), como no chip, onde um
    # optoacoplador no COMP manda no PWM. O polo fica em 30 kHz (e não nos ~30 Hz do chip): no amp-op do Gecko o limite
    # da saída vem antes do polo, e com 30 Hz a saída levava ~10 ms para sair de um limite; com 30 kHz, ~5 µs. Quem
    # manda na malha é a compensação de fora
    peca("U_ea", 8, 26, "U", ("ni_i", "gnd"), 503, type=401, uDC=2.5)
    cmd("CREATE", f"{SUB}#EA", 16, 32, "OP-AMP")
    for k, v in (("gain", 10 ** 4.5), ("fp", 2 * math.pi * 30e3), ("U_max", 6.2 * 1.01), ("U_min", 0.7 * 1.01), ("rIN", 10e6), ("rOUT", 1.0)):
        cmd("SETP", f"{SUB}#EA", k, v)
    cmd("INNODE", f"{SUB}#EA", 0, "ni_i"); cmd("INNODE", f"{SUB}#EA", 1, "vfb")
    cmd("OUTNODE", f"{SUB}#EA", 0, "ea"); cmd("OUTNODE", f"{SUB}#EA", 1, "gnd")
    peca("R_ea", 22, 26, "R", ("ea", "comp"), 503, R=5.6e3)
    peca("D_ea", 22, 32, "D", ("comp", "ea"), 503, uF=0.0, rON=1e3, rOFF=1e8)
    # o teto do COMP: um diodo para 6,2 V. O amp-op do Gecko passa do limite nos primeiros µs depois de ligar (com 2,5 V de
    # erro na entrada, a saída chega a centenas de volts antes de o limite pegar); sem o diodo o COMP mostrava esse pico
    peca("U_cl", 8, 44, "U", ("vcl", "gnd"), 503, type=401, uDC=6.2)
    peca("D_cl", 12, 44, "D", ("comp", "vcl"), 503, uF=0.0, rON=1.0, rOFF=1e8)
    # a saída totem-pole: em cima uma chave do VCC e um diodo de 1,5 V (a queda do Darlington), embaixo uma chave para o GND
    peca("S_h", 22, 8, "S", ("vcc", "x"), 503, rON=2.0, rOFF=1e8)
    peca("D_h", 26, 8, "D", ("x", "out"), 503, uF=1.5, rON=2.0, rOFF=1e8)
    peca("S_l", 30, 8, "S", ("out", "gnd"), 503, rON=5.0, rOFF=1e8)
    # o controle, em colunas de 7 e linhas de 4: medidas e referências
    volt("V_vcc", 36, 6, "v_vcc", "vcc", "gnd"); volt("V_ct", 36, 10, "v_ct", "rtct", "gnd")
    volt("V_comp", 36, 14, "v_comp", "comp", "gnd"); volt("V_is", 36, 18, "v_is", "isense", "gnd")
    for nome, y, rot, v in (("REF_pk", 22, "ref_pk", 2.8), ("REF_vl", 26, "ref_vl", 1.2), ("REF_on", 30, "ref_on", v_on),
                            ("REF_off", 34, "ref_off", v_off), ("REF_2d", 38, "ref_2d", 1.4), ("REF_1", 42, "ref_1", 1.0)):
        bloco(nome, 36, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    # comparadores
    bloco("CMP_pk", 43, 6, "GT", saida="pk", entradas=("v_ct", "ref_pk"))
    bloco("CMP_vl", 43, 10, "GT", saida="vl", entradas=("ref_vl", "v_ct"))
    bloco("CMP_on", 43, 14, "GT", saida="uvon", entradas=("v_vcc", "ref_on"))
    bloco("CMP_off", 43, 18, "GT", saida="uvoff", entradas=("ref_off", "v_vcc"))
    # o limiar da corrente: (COMP − 2 diodos)/3, no máximo 1 V
    bloco("SUB_th", 43, 22, "SUB", saida="th1", entradas=("v_comp", "ref_2d"))
    bloco("GAIN_th", 43, 26, "GAIN", saida="th2", entradas=("th1",), r0=1.0 / 3.0)
    bloco("MIN_th", 43, 30, "MIN", saida="vth", entradas=("th2", "ref_1"))
    bloco("CMP_is", 43, 34, "GE", saida="ioff", entradas=("v_is", "vth"))   # ≥: com o COMP lá embaixo, desligada
    # o UVLO com histerese: liga acima de 8,4 V, desliga abaixo de 7,6 V
    bloco("NOT_off", 50, 6, "NOT", saida="nuvoff", entradas=("uvoff",))
    bloco("AND_uvh", 50, 10, "AND", saida="uvh", entradas=("uv", "nuvoff"))
    bloco("OR_uv", 50, 14, "OR", saida="uv", entradas=("uvon", "uvh"))
    bloco("GAIN_ref", 50, 18, "GAIN", saida="u_ref", entradas=("uv",), r0=5.0)
    bloco("GAIN_q", 50, 22, "GATE", entradas=("uv",))
    ok(api("editor/mede", {"nome": "GAIN_q", "tipo": "G", "componente": "S_q", "folhas": [folha()]}), "GAIN_q")
    # o relógio (a descarga do CT): liga no pico, desliga no vale
    bloco("NOT_vl", 57, 6, "NOT", saida="nvl", entradas=("vl",))
    bloco("AND_hold", 57, 10, "AND", saida="hold", entradas=("clk", "nvl"))
    bloco("OR_clk", 57, 14, "OR", saida="clk", entradas=("pk", "hold"))
    bloco("NOT_clk", 57, 18, "NOT", saida="nclk", entradas=("clk",))
    bloco("GATE_dis", 57, 22, "GATE", entradas=("clk",))
    ok(api("editor/mede", {"nome": "GATE_dis", "tipo": "G", "componente": "S_dis", "folhas": [folha()]}), "GATE_dis")
    # a trava do PWM: a corrente passou do limiar, a saída fica desligada até o próximo ciclo
    bloco("AND_plh", 64, 6, "AND", saida="plh", entradas=("pl", "nclk"))
    bloco("OR_pl", 64, 10, "OR", saida="pl", entradas=("ioff", "plh"))
    bloco("NOT_pl", 64, 14, "NOT", saida="npl", entradas=("pl",))
    bloco("NOT_io", 64, 18, "NOT", saida="nio", entradas=("ioff",))   # o 1º passo, antes da trava valer (como no SG3525)
    # a saída: fora da descarga, sem a trava, com o VCC acima do UVLO
    bloco("AND_o1", 71, 6, "AND", saida="o1", entradas=("nclk", "npl"))
    bloco("AND_o2", 71, 10, "AND", saida="o2", entradas=("uv", "nio"))
    if metade:
        # o flip-flop: conta as subidas do relógio e zera ao chegar em 2 (como no SG3525); a saída só no ciclo em que a conta
        # vale 1
        for nome, y, rot, v in (("REF_meio", 46, "ref_meio", 0.5), ("REF_1e5", 50, "ref_1e5", 1.5)):
            bloco(nome, 36, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
        bloco("CNT", 57, 26, "COUNTER", saida="cnt", entradas=("clk", "rcnt"))
        bloco("CMP_c1", 57, 30, "GT", saida="k1", entradas=("cnt", "ref_meio"))
        bloco("CMP_c2", 57, 34, "GT", saida="k2", entradas=("ref_1e5", "cnt"))
        bloco("CMP_rc", 64, 22, "GT", saida="rcnt", entradas=("cnt", "ref_1e5"))
        bloco("AND_s", 64, 26, "AND", saida="s", entradas=("k1", "k2"))
        bloco("AND_t", 64, 30, "AND", saida="o1t", entradas=("o1", "s"))
    bloco("AND_o", 71, 14, "AND", saida="o", entradas=("o1t" if metade else "o1", "o2"))
    bloco("NOT_o", 71, 18, "NOT", saida="no", entradas=("o",))
    for nome, y, ent, chave in (("GATE_h", 22, "o", "S_h"), ("GATE_l", 26, "no", "S_l")):
        bloco(nome, 71, y, "GATE", entradas=(ent,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave, "folhas": [folha()]}), nome)
    confere_rotulos()


def ci_uc3843():
    uc384x()


def ci_uc3842():
    uc384x(16.0, 10.0)


def ci_uc3844():
    uc384x(16.0, 10.0, metade=True)


def ci_uc3845():
    uc384x(8.4, 7.6, metade=True)


# a descarga do UC3843: a chave para U_DESC com RD leva o CT de 2,8 a 1,2 V no tempo de 8,3 mA constantes:
# RD·CT·ln((2,8 − U_DESC)/(1,2 − U_DESC)) = 1,6·CT/8,3 mA
V_DESC_UC = 1.0
RD_UC = 1.6 / 8.3e-3 / math.log((2.8 - V_DESC_UC) / (1.2 - V_DESC_UC))


def ci_ir2110():
    """O IR2110 (DIP-14): driver de meia ponte, uma saída alta flutuante (bootstrap) e uma baixa. Bloco 10 × 8, folha 100 × 80
    (o pino fica em ⌊x/10⌋, ⌊y/10⌋), pela função e não pela ordem do chip: à esquerda a lógica (VDD, HIN, SD, LIN, VSS), à
    direita a potência (VB, HO, VS em cima; VCC, LO, COM embaixo). Os pinos 4, 8 e 14 (sem ligação no chip) ficam de fora."""
    sub_grande(10, 8, 100, 80)
    P = dict(sx=100, sy=80)
    pino("VDD", 3, 15, "vdd", **P); pino("HIN", 3, 25, "hin", **P); pino("SD", 3, 35, "sd", **P); pino("LIN", 3, 45, "lin", **P); pino("VSS", 3, 55, "vss", **P)
    pino("VB", 97, 15, "vb", **P); pino("HO", 97, 25, "ho", **P); pino("VS", 97, 35, "vs", **P)
    pino("VCC", 97, 45, "vcc", **P); pino("LO", 97, 55, "lo", **P); pino("COM", 97, 65, "com", **P)
    # consumo (~125 µA no VBS, ~180 µA no VCC, ~15 µA no VDD com 15 V), as entradas com ~20 µA para o VSS (soltas, valem 0) e
    # 10 MΩ entre o VSS e o COM (no chip os dois terras podem ficar até ±5 V um do outro; sem nada, um lado solto não teria
    # referência)
    peca("R_bs", 8, 8, "R", ("vb", "vs"), 503, R=120e3); peca("R_cc", 12, 8, "R", ("vcc", "com"), 503, R=83e3)
    peca("R_dd", 16, 8, "R", ("vdd", "vss"), 503, R=1e6)
    peca("R_hin", 8, 14, "R", ("hin", "vss"), 503, R=750e3); peca("R_sd", 12, 14, "R", ("sd", "vss"), 503, R=750e3)
    peca("R_lin", 16, 14, "R", ("lin", "vss"), 503, R=750e3); peca("R_gnd", 20, 14, "R", ("vss", "com"), 503, R=10e6)
    # as saídas: chaves de ~7,5 Ω (os ~2 A de pico do chip com 15 V), a alta entre o VB e o VS, a baixa entre o VCC e o COM
    peca("S_hh", 24, 8, "S", ("vb", "ho"), 503, rON=7.5, rOFF=1e8); peca("S_hl", 28, 8, "S", ("ho", "vs"), 503, rON=7.5, rOFF=1e8)
    peca("S_lh", 24, 14, "S", ("vcc", "lo"), 503, rON=7.5, rOFF=1e8); peca("S_ll", 28, 14, "S", ("lo", "com"), 503, rON=7.5, rOFF=1e8)
    # o controle, em colunas de 7 e linhas de 4: medidas (a lógica sobre o VSS) e referências
    volt("V_vdd", 36, 6, "v_vdd", "vdd", "vss"); volt("V_hin", 36, 10, "v_hin", "hin", "vss"); volt("V_lin", 36, 14, "v_lin", "lin", "vss")
    volt("V_sd", 36, 18, "v_sd", "sd", "vss"); volt("V_vcc", 36, 22, "v_vcc", "vcc", "com"); volt("V_vbs", 36, 26, "v_vbs", "vb", "vs")
    for nome, y, rot, v in (("REF_on", 30, "ref_on", 8.6), ("REF_off", 34, "ref_off", 8.2)):
        bloco(nome, 36, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    # as entradas lógicas (Schmitt no chip: 1 acima de ~0,63·VDD, 0 abaixo de ~0,4·VDD): o modelo vira no meio, 0,5·VDD
    bloco("GAIN_th", 43, 6, "GAIN", saida="th", entradas=("v_vdd",), r0=0.5)
    bloco("CMP_h", 43, 10, "GT", saida="h_in", entradas=("v_hin", "th"))
    bloco("CMP_l", 43, 14, "GT", saida="l_in", entradas=("v_lin", "th"))
    bloco("CMP_sd", 43, 18, "GT", saida="sdon", entradas=("v_sd", "th"))
    # UVLO do VCC e do VBS, com histerese: liga acima de 8,6 V, desliga abaixo de 8,2 V
    for lado, y, med in (("cc", 22, "v_vcc"), ("bs", 34, "v_vbs")):
        bloco(f"CMP_{lado}on", 43, y, "GT", saida=f"{lado}on", entradas=(med, "ref_on"))
        bloco(f"CMP_{lado}off", 43, y + 4, "GT", saida=f"{lado}off", entradas=("ref_off", med))
        bloco(f"NOT_{lado}", 50, y, "NOT", saida=f"n{lado}off", entradas=(f"{lado}off",))
        bloco(f"AND_{lado}", 50, y + 4, "AND", saida=f"{lado}h", entradas=(f"uv{lado}", f"n{lado}off"))
        bloco(f"OR_{lado}", 57, y, "OR", saida=f"uv{lado}", entradas=(f"{lado}on", f"{lado}h"))
    # a lógica: o SD (ou o VCC baixo) desliga as duas saídas; o VBS baixo, só a alta
    bloco("NOT_sd", 50, 6, "NOT", saida="nsd", entradas=("sdon",))
    bloco("AND_ok", 50, 10, "AND", saida="ok1", entradas=("uvcc", "nsd"))
    bloco("AND_h1", 57, 6, "AND", saida="h1", entradas=("h_in", "ok1"))
    bloco("AND_h", 57, 10, "AND", saida="h", entradas=("h1", "uvbs"))
    bloco("AND_l", 57, 14, "AND", saida="l", entradas=("l_in", "ok1"))
    bloco("NOT_h", 64, 6, "NOT", saida="nh", entradas=("h",))
    bloco("NOT_l", 64, 10, "NOT", saida="nl", entradas=("l",))
    for nome, y, ent, chave in (("GATE_hh", 14, "h", "S_hh"), ("GATE_hl", 18, "nh", "S_hl"), ("GATE_lh", 22, "l", "S_lh"), ("GATE_ll", 26, "nl", "S_ll")):
        bloco(nome, 64, y, "GATE", entradas=(ent,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave, "folhas": [folha()]}), nome)
    confere_rotulos()


def ci_ir2104():
    """O IR2104 (DIP-8: 1 VCC, 2 IN, 3 SD, 4 COM, 5 LO, 6 VS, 7 HO, 8 VB): driver de meia ponte com uma entrada só e tempo
    morto interno; uma saída alta flutuante (bootstrap) e uma baixa. Bloco 8 × 5, folha 80 × 50: à esquerda VCC, IN, SD e COM,
    à direita VB, HO, VS e LO. O SD é ativo em 0 (o chip escreve SD com barra)."""
    sub_grande(8, 5, 80, 50)
    P = dict(sx=80, sy=50)
    pino("VCC", 3, 15, "vcc", **P); pino("IN", 3, 25, "in", **P); pino("SD", 3, 35, "sd", **P); pino("COM", 3, 45, "com", **P)
    pino("VB", 77, 15, "vb", **P); pino("HO", 77, 25, "ho", **P); pino("VS", 77, 35, "vs", **P); pino("LO", 77, 45, "lo", **P)
    # consumo (~30 µA no VBS, ~150 µA no VCC com 15 V) e as entradas com ~3 µA para o COM (soltas valem 0: o SD solto desliga)
    peca("R_bs", 8, 8, "R", ("vb", "vs"), 503, R=500e3); peca("R_cc", 12, 8, "R", ("vcc", "com"), 503, R=100e3)
    peca("R_in", 16, 8, "R", ("in", "com"), 503, R=1.7e6); peca("R_sd", 20, 8, "R", ("sd", "com"), 503, R=1.7e6)
    # as saídas: ~210 mA para cima (70 Ω com 15 V) e ~360 mA para baixo (42 Ω), como no chip
    peca("S_hh", 24, 8, "S", ("vb", "ho"), 503, rON=70.0, rOFF=1e8); peca("S_hl", 28, 8, "S", ("ho", "vs"), 503, rON=42.0, rOFF=1e8)
    peca("S_lh", 24, 14, "S", ("vcc", "lo"), 503, rON=70.0, rOFF=1e8); peca("S_ll", 28, 14, "S", ("lo", "com"), 503, rON=42.0, rOFF=1e8)
    volt("V_vcc", 36, 6, "v_vcc", "vcc", "com"); volt("V_in", 36, 10, "v_in", "in", "com"); volt("V_sd", 36, 14, "v_sd", "sd", "com")
    for nome, y, rot, v in (("REF_th", 18, "th", 1.9), ("REF_on", 22, "ref_on", 8.9), ("REF_off", 26, "ref_off", 8.2)):
        bloco(nome, 36, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    # as entradas (TTL: 1 acima de 3 V, 0 abaixo de 0,8 V no chip): o modelo vira em 1,9 V, sem depender do VCC
    bloco("CMP_in", 43, 6, "GT", saida="in1", entradas=("v_in", "th"))
    bloco("CMP_sd", 43, 10, "GT", saida="sd1", entradas=("v_sd", "th"))
    # UVLO do VCC com histerese: liga acima de 8,9 V, desliga abaixo de 8,2 V
    bloco("CMP_on", 43, 14, "GT", saida="ccon", entradas=("v_vcc", "ref_on"))
    bloco("CMP_off", 43, 18, "GT", saida="ccoff", entradas=("ref_off", "v_vcc"))
    bloco("NOT_off", 50, 14, "NOT", saida="nccoff", entradas=("ccoff",))
    bloco("AND_uv", 50, 18, "AND", saida="cch", entradas=("uv", "nccoff"))
    bloco("OR_uv", 57, 14, "OR", saida="uv", entradas=("ccon", "cch"))
    # o atraso de desligar (~150 ns) e o tempo morto (~520 ns): cada saída só liga se o seu lado já estava pedido há 520 ns
    # (liga ~670 ns depois do IN, desliga ~150 ns depois)
    bloco("DLY_in", 50, 6, "DELAY", saida="ind", entradas=("in1",), T=150e-9)
    bloco("NOT_in", 50, 10, "NOT", saida="nind", entradas=("ind",))
    bloco("DLY_h", 57, 6, "DELAY", saida="indd", entradas=("ind",), T=520e-9)
    bloco("DLY_l", 57, 10, "DELAY", saida="nindd", entradas=("nind",), T=520e-9)
    bloco("AND_ok", 57, 18, "AND", saida="ok1", entradas=("uv", "sd1"))
    bloco("AND_h1", 64, 6, "AND", saida="h1", entradas=("ind", "indd"))
    bloco("AND_l1", 64, 10, "AND", saida="l1", entradas=("nind", "nindd"))
    bloco("AND_h", 64, 14, "AND", saida="h", entradas=("h1", "ok1"))
    bloco("AND_l", 64, 18, "AND", saida="l", entradas=("l1", "ok1"))
    bloco("NOT_h", 64, 22, "NOT", saida="nh", entradas=("h",))
    bloco("NOT_l", 64, 26, "NOT", saida="nl", entradas=("l",))
    for nome, y, ent, chave in (("GATE_hh", 22, "h", "S_hh"), ("GATE_hl", 26, "nh", "S_hl"), ("GATE_lh", 30, "l", "S_lh"), ("GATE_ll", 34, "nl", "S_ll")):
        bloco(nome, 57, y, "GATE", entradas=(ent,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave, "folhas": [folha()]}), nome)
    confere_rotulos()


def ci_tc4420():
    """O TC4420 (DIP-8: 1 e 8 VDD, 2 IN, 4 e 5 GND, 6 e 7 OUT, 3 sem ligação): driver de porta rápido de 6 A, não inversor,
    para uma chave no lado baixo. Bloco 6 × 4, folha 60 × 40: à esquerda IN e GND, à direita VDD e OUT (os pinos repetidos do
    chip ficam de fora: são os mesmos nós)."""
    sub_grande(6, 4, 60, 40)
    P = dict(sx=60, sy=40)
    pino("IN", 3, 15, "in", **P); pino("GND", 3, 35, "gnd", **P)
    pino("VDD", 57, 15, "vdd", **P); pino("OUT", 57, 25, "out", **P)
    # consumo (~0,3 mA com 12 V) e a entrada de alta impedância (10 MΩ ao GND só para não ficar solta)
    peca("R_dd", 10, 8, "R", ("vdd", "gnd"), 503, R=40e3); peca("R_in", 14, 8, "R", ("in", "gnd"), 503, R=10e6)
    # a saída: ~2,5 Ω para cima e para baixo (os 6 A de pico do chip com 15 V)
    peca("S_h", 40, 15, "S", ("vdd", "out"), 503, rON=2.5, rOFF=1e8)
    peca("S_l", 40, 30, "S", ("out", "gnd"), 503, rON=2.5, rOFF=1e8)
    # a entrada (TTL: 1 acima de 2,4 V, 0 abaixo de 0,8 V no chip): o modelo vira em 1,6 V; a saída segue 55 ns depois
    volt("V_in", 18, 6, "v_in", "in", "gnd")
    bloco("REF_th", 18, 12, "SIGNAL", saida="th", type=402, amplMAX=0.0, offset=1.6, f=50.0)
    bloco("CMP_in", 25, 6, "GT", saida="in1", entradas=("v_in", "th"))
    bloco("DLY", 25, 12, "DELAY", saida="o", entradas=("in1",), T=55e-9)
    bloco("NOT_o", 25, 18, "NOT", saida="no", entradas=("o",))
    bloco("GATE_h", 32, 6, "GATE", entradas=("o",)); ok(api("editor/mede", {"nome": "GATE_h", "tipo": "G", "componente": "S_h", "folhas": [folha()]}), "GATE_h")
    bloco("GATE_l", 32, 12, "GATE", entradas=("no",)); ok(api("editor/mede", {"nome": "GATE_l", "tipo": "G", "componente": "S_l", "folhas": [folha()]}), "GATE_l")
    confere_rotulos()


def amp_op(n, mais, menos, saida, x, y, ganho=1e5, c_p=16e-12, u_lim=4800.0, baixo="gnd", ref="gnd", fp2=1e3, ref2=None, u2=1e3):
    """Um amp-op do LM358 (o n-ésimo, com os rótulos dos seus pinos), sem o amp-op do Gecko sozinho: ele tem 10 MΩ entre a
    entrada − e a referência da saída (uma fuga na malha de realimentação) e o limite antes do polo (saturado, a saída anda
    U_max/τ, ~1 V/ms com o polo de 10 Hz). Aqui:
    - A1: ganho 10⁵, polo rápido, limite ±4800 V, a saída referida à própria entrada − (a fuga de 10 MΩ fica em curto);
    - o polo dominante fora dele: 1 GΩ e 16 pF (10 Hz; banda de 10⁵·10 Hz = 1 MHz; a 4800 V/16 ms = 0,3 V/µs de slew), com
      diodos que prendem o nó entre o GND e o VCC − 1,5 V (a excursão da saída do chip);
    - A2: um seguidor rápido (10 MHz) que leva esse nó à saída sem carregá-lo.
    Os outros amp-ops (TL072…) mudam o ganho, o polo (c_p), o slew (u_lim / (1 GΩ · c_p)), o piso da saída (baixo), a
    referência do polo (ref), a do seguidor (ref2, por onde volta a corrente da carga: um nó firme; sem ela, ref) e o polo
    do seguidor (fp2: a banda dele é 10⁴ · fp2; u2: o limite dele, que dá um slew próprio de u2 · 2π · fp2)."""
    a1, c, vh = f"a1_{n}", f"c_{n}", "vh"
    cmd("CREATE", f"{SUB}#A1_{n}", x, y, "OP-AMP")
    for k, v in (("gain", ganho), ("fp", 2 * math.pi * 1e7), ("U_max", u_lim * 1.01), ("U_min", -u_lim * 1.01), ("rIN", 1e9), ("rOUT", 1.0)):
        cmd("SETP", f"{SUB}#A1_{n}", k, v)
    cmd("INNODE", f"{SUB}#A1_{n}", 0, mais); cmd("INNODE", f"{SUB}#A1_{n}", 1, menos)
    cmd("OUTNODE", f"{SUB}#A1_{n}", 0, a1); cmd("OUTNODE", f"{SUB}#A1_{n}", 1, menos)
    peca(f"R_p{n}", x - 12, y + 30, "R", (a1, c), 503, R=1e9)
    peca(f"C_p{n}", x - 8, y + 30, "C", (c, ref), 503, C=c_p)
    peca(f"D_lo{n}", x - 4, y + 30, "D", (baixo, c), 503, uF=0.0, rON=1.0, rOFF=1e12)
    peca(f"D_hi{n}", x, y + 30, "D", (c, vh), 503, uF=0.0, rON=1.0, rOFF=1e12)
    cmd("CREATE", f"{SUB}#A2_{n}", x + 14, y, "OP-AMP")
    for k, v in (("gain", 1e4), ("fp", 2 * math.pi * fp2), ("U_max", u2 * 1.01), ("U_min", -u2 * 1.01), ("rIN", 1e13), ("rOUT", 1.0)):
        cmd("SETP", f"{SUB}#A2_{n}", k, v)
    cmd("INNODE", f"{SUB}#A2_{n}", 0, c); cmd("INNODE", f"{SUB}#A2_{n}", 1, saida)
    cmd("OUTNODE", f"{SUB}#A2_{n}", 0, saida); cmd("OUTNODE", f"{SUB}#A2_{n}", 1, ref2 or ref)


def ci_lm358():
    """O LM358 (DIP-8: 1 1OUT, 2 1IN−, 3 1IN+, 4 GND, 5 2IN+, 6 2IN−, 7 2OUT, 8 VCC): dois amp-ops de fonte simples. Bloco
    8 × 6, folha 80 × 60: à esquerda as entradas, à direita VCC, as saídas e GND."""
    sub_grande(8, 6, 80, 60)
    P = dict(sx=80, sy=60)
    pino("1IN+", 3, 15, "p1", **P); pino("1IN-", 3, 25, "m1", **P); pino("2IN+", 3, 35, "p2", **P); pino("2IN-", 3, 45, "m2", **P)
    pino("VCC", 77, 15, "vcc", **P); pino("1OUT", 77, 25, "o1", **P); pino("2OUT", 77, 35, "o2", **P); pino("GND", 77, 45, "gnd", **P)
    # o teto da saída (VCC − 1,5 V) e o consumo (~0,7 mA com 5 V nos dois)
    peca("U_h", 60, 50, "U", ("vcc", "vh"), 503, type=401, uDC=1.5)
    peca("R_q", 64, 50, "R", ("vcc", "gnd"), 503, R=7e3)
    amp_op(1, "p1", "m1", "o1", 22, 8)
    amp_op(2, "p2", "m2", "o2", 50, 8)
    confere_rotulos()


def ci_lm393():
    """O LM393 (DIP-8: 1 1OUT, 2 1IN−, 3 1IN+, 4 GND, 5 2IN+, 6 2IN−, 7 2OUT, 8 VCC): dois comparadores com saída em coletor
    aberto. Bloco 8 × 6, folha 80 × 60, como o LM358."""
    sub_grande(8, 6, 80, 60)
    P = dict(sx=80, sy=60)
    pino("1IN+", 3, 15, "p1", **P); pino("1IN-", 3, 25, "m1", **P); pino("2IN+", 3, 35, "p2", **P); pino("2IN-", 3, 45, "m2", **P)
    pino("VCC", 77, 15, "vcc", **P); pino("1OUT", 77, 25, "o1", **P); pino("2OUT", 77, 35, "o2", **P); pino("GND", 77, 45, "gnd", **P)
    # consumo (~0,4 mA com 5 V) e as entradas (alta impedância: 10 GΩ ao GND só para não ficarem soltas)
    peca("R_q", 8, 8, "R", ("vcc", "gnd"), 503, R=12e3)
    for k, r in enumerate(("p1", "m1", "p2", "m2")):
        peca(f"R_{r}", 12 + 4 * k, 8, "R", (r, "gnd"), 503, R=1e10)
    # cada saída: uma chave de 60 Ω do OUT ao GND (~0,25 V com 4 mA), fechada com a entrada + abaixo da −, 0,3 µs depois
    # (o tempo de resposta com sinal grande; com poucos mV acima do limiar o chip leva ~1,3 µs)
    for n, y in ((1, 6), (2, 22)):
        peca(f"S_o{n}", 34 + 8 * (n - 1), 50, "S", (f"o{n}", "gnd"), 503, rON=60.0, rOFF=1e9)
        volt(f"V_p{n}", 36, y, f"v_p{n}", f"p{n}", "gnd"); volt(f"V_m{n}", 36, y + 4, f"v_m{n}", f"m{n}", "gnd")
        bloco(f"CMP_{n}", 43, y, "GT", saida=f"lo{n}", entradas=(f"v_m{n}", f"v_p{n}"))
        bloco(f"DLY_{n}", 50, y, "DELAY", saida=f"g{n}", entradas=(f"lo{n}",), T=0.3e-6)
        bloco(f"GATE_{n}", 57, y, "GATE", entradas=(f"g{n}",))
        ok(api("editor/mede", {"nome": f"GATE_{n}", "tipo": "G", "componente": f"S_o{n}", "folhas": [folha()]}), f"GATE_{n}")
    confere_rotulos()


def acs712(sens):
    """O ACS712 (SOIC-8: 1 e 2 IP+, 3 e 4 IP−, 5 GND, 6 FILTER, 7 VIOUT, 8 VCC): sensor de corrente por efeito Hall, isolado.
    sens: a sensibilidade em V/A com 5 V. Bloco 6 × 5, folha 60 × 50: à esquerda o caminho da corrente (IP+ em cima, IP−
    embaixo), à direita VCC, VIOUT, FILTER e GND."""
    sub_grande(6, 5, 60, 50)
    P = dict(sx=60, sy=50)
    pino("IP+", 3, 15, "ipp", **P); pino("IP-", 3, 45, "ipm", **P)
    pino("VCC", 57, 15, "vcc", **P); pino("VIOUT", 57, 25, "out", **P); pino("FILTER", 57, 35, "filt", **P); pino("GND", 57, 45, "gnd", **P)
    # o caminho da corrente (1,2 mΩ), isolado do resto (10 GΩ só para o nó não ficar sem referência) e o consumo (~10 mA)
    peca("R_ip", 8, 30, "R", ("ipp", "ipm"), 503, R=1.2e-3)
    peca("R_iso", 12, 30, "R", ("ipm", "gnd"), 503, R=1e10)
    peca("R_q", 50, 8, "R", ("vcc", "gnd"), 503, R=500.0)
    # o Hall: VCC · (0,5 + sens · I / 5 V) (a saída é proporcional ao VCC: com 5 V, 2,5 V sem corrente)
    bloco("A_ip", 18, 6, "AMP", saida="i_p")
    ok(api("editor/mede", {"nome": "A_ip", "tipo": "I", "componente": "R_ip", "folhas": [folha()]}), "A_ip")
    volt("V_cc", 18, 12, "v_cc", "vcc", "gnd")
    bloco("REF_m", 18, 18, "SIGNAL", saida="meio", type=402, amplMAX=0.0, offset=0.5, f=50.0)
    bloco("GAIN_s", 25, 6, "GAIN", saida="is", entradas=("i_p",), r0=sens / 5.0)
    bloco("ADD_h", 25, 12, "ADD", saida="rh", entradas=("is", "meio"))
    bloco("MUL_h", 32, 6, "MUL", saida="u_h", entradas=("rh", "v_cc"))
    peca("U_h", 24, 30, "U", ("h", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "U_h", "sinal": "u_h", "folhas": [folha()]}), "U_h")
    # o filtro de dentro (1,7 kΩ até o pino FILTER, ~1,2 nF: 80 kHz; um capacitor no FILTER baixa a banda) e o buffer de saída
    peca("R_f", 28, 30, "R", ("h", "filt"), 503, R=1.7e3)
    peca("C_f", 32, 30, "C", ("filt", "gnd"), 503, C=1.17e-9)
    cmd("CREATE", f"{SUB}#BUF", 42, 26, "OP-AMP")
    for k, v in (("gain", 1e4), ("fp", 2 * math.pi * fp2), ("U_max", u2 * 1.01), ("U_min", -u2 * 1.01), ("rIN", 1e13), ("rOUT", 1.0)):
        cmd("SETP", f"{SUB}#BUF", k, v)
    cmd("INNODE", f"{SUB}#BUF", 0, "filt"); cmd("INNODE", f"{SUB}#BUF", 1, "out")
    cmd("OUTNODE", f"{SUB}#BUF", 0, "out"); cmd("OUTNODE", f"{SUB}#BUF", 1, "gnd")
    confere_rotulos()


def ci_acs712_05b():
    acs712(0.185)


def ci_acs712_20a():
    acs712(0.100)


def ci_acs712_30a():
    acs712(0.066)


def ci_amc1301():
    """O AMC1301 (SOIC-8: 1 VDD1, 2 INP, 3 INN, 4 GND1, 5 GND2, 6 OUTN, 7 OUTP, 8 VDD2): amplificador isolado para shunt,
    ganho 8,2, saída diferencial em torno de 1,39 V. Bloco 8 × 5, folha 80 × 50: à esquerda o lado do shunt (VDD1, INP, INN,
    GND1), à direita o lado do ADC (VDD2, OUTP, OUTN, GND2)."""
    sub_grande(8, 5, 80, 50)
    P = dict(sx=80, sy=50)
    pino("VDD1", 3, 15, "vdd1", **P); pino("INP", 3, 25, "inp", **P); pino("INN", 3, 35, "inn", **P); pino("GND1", 3, 45, "gnd1", **P)
    pino("VDD2", 77, 15, "vdd2", **P); pino("OUTP", 77, 25, "outp", **P); pino("OUTN", 77, 35, "outn", **P); pino("GND2", 77, 45, "gnd2", **P)
    # a entrada (22 kΩ diferencial), o isolamento entre os dois lados (10 GΩ só para referência) e o consumo (~5 mA por lado)
    peca("R_in", 8, 30, "R", ("inp", "inn"), 503, R=22e3)
    peca("R_iso", 12, 30, "R", ("gnd1", "gnd2"), 503, R=1e10)
    peca("R_q1", 16, 30, "R", ("vdd1", "gnd1"), 503, R=1e3); peca("R_q2", 20, 30, "R", ("vdd2", "gnd2"), 503, R=1e3)
    # o sinal: 8,2 · (INP − INN), cortado em ±2,49 V (a saída do chip satura com ~±300 mV na entrada), 0,8 µs de atraso (a
    # modulação delta-sigma através da barreira; com o RC de saída, a metade do degrau chega em ~1,6 µs, como no chip), metade para cada saída em torno de 1,39 V
    volt("V_in", 18, 6, "v_in", "inp", "inn")
    bloco("GAIN_g", 25, 6, "GAIN", saida="d0", entradas=("v_in",), r0=8.2)
    bloco("REF_max", 18, 12, "SIGNAL", saida="lmax", type=402, amplMAX=0.0, offset=2.49, f=50.0)
    bloco("REF_min", 18, 18, "SIGNAL", saida="lmin", type=402, amplMAX=0.0, offset=-2.49, f=50.0)
    bloco("REF_cm", 18, 24, "SIGNAL", saida="cm", type=402, amplMAX=0.0, offset=1.39, f=50.0)
    bloco("MIN_d", 25, 12, "MIN", saida="d1", entradas=("d0", "lmax"))
    bloco("MAX_d", 25, 18, "MAX", saida="d2", entradas=("d1", "lmin"))
    bloco("DLY", 32, 6, "DELAY", saida="d", entradas=("d2",), T=0.8e-6)
    bloco("GAIN_h", 32, 12, "GAIN", saida="dh", entradas=("d",), r0=0.5)
    bloco("ADD_p", 39, 6, "ADD", saida="u_p", entradas=("cm", "dh"))
    bloco("SUB_n", 39, 12, "SUB", saida="u_n", entradas=("cm", "dh"))
    # cada saída: uma fonte, 1 kΩ e 0,8 nF (200 kHz de banda) e um seguidor até o pino
    for k, (lado, x) in enumerate((("p", 30), ("n", 50))):
        peca(f"U_{lado}", x, 30, "U", (f"h{lado}", "gnd2"), 503)
        ok(api("editor/fonte_sinal", {"nome": f"U_{lado}", "sinal": f"u_{lado}", "folhas": [folha()]}), f"U_{lado}")
        peca(f"R_{lado}", x + 4, 30, "R", (f"h{lado}", f"f{lado}"), 503, R=1e3)
        peca(f"C_{lado}", x + 8, 30, "C", (f"f{lado}", "gnd2"), 503, C=0.8e-9)
        cmd("CREATE", f"{SUB}#BUF_{lado}", x + 2, 42, "OP-AMP")
        for kk, v in (("gain", 1e4), ("fp", 2 * math.pi * 1e3), ("U_max", 1e3 * 1.01), ("U_min", -1e3 * 1.01), ("rIN", 1e13), ("rOUT", 1.0)):
            cmd("SETP", f"{SUB}#BUF_{lado}", kk, v)
        cmd("INNODE", f"{SUB}#BUF_{lado}", 0, f"f{lado}"); cmd("INNODE", f"{SUB}#BUF_{lado}", 1, f"out{lado}")
        cmd("OUTNODE", f"{SUB}#BUF_{lado}", 0, f"out{lado}"); cmd("OUTNODE", f"{SUB}#BUF_{lado}", 1, "gnd2")
    confere_rotulos()


def ina240(ganho):
    """O INA240 (SOIC-8: 1 IN−, 2 GND, 3 REF2, 4 NC, 5 OUT, 6 VS, 7 REF1, 8 IN+): amplificador de shunt bidirecional, modo
    comum de −4 a 80 V com fonte de 2,7 a 5,5 V, ganho fixo (20, 50, 100 ou 200). Bloco 6 × 5, folha 60 × 50: à esquerda
    as entradas e as referências, à direita VS, OUT e GND."""
    sub_grande(6, 5, 60, 50)
    P = dict(sx=60, sy=50)
    pino("IN+", 3, 15, "inp", **P); pino("IN-", 3, 25, "inn", **P); pino("REF1", 3, 35, "r1", **P); pino("REF2", 3, 45, "r2", **P)
    pino("VS", 57, 15, "vs", **P); pino("OUT", 57, 25, "out", **P); pino("GND", 57, 45, "gnd", **P)
    # as entradas (~90 µA cada com 12 V de modo comum: 133 kΩ ao GND), o divisor das referências (50 kΩ de cada pino ao
    # meio; 10 GΩ só para o meio não ficar solto) e o consumo (1,8 mA com 5 V)
    peca("R_bp", 8, 32, "R", ("inp", "gnd"), 503, R=133e3)
    peca("R_bn", 12, 32, "R", ("inn", "gnd"), 503, R=133e3)
    peca("R_r1", 16, 32, "R", ("r1", "rm"), 503, R=50e3)
    peca("R_r2", 20, 32, "R", ("r2", "rm"), 503, R=50e3)
    peca("R_rm", 24, 32, "R", ("rm", "gnd"), 503, R=1e10)
    peca("R_q", 50, 8, "R", ("vs", "gnd"), 503, R=2.78e3)
    # o sinal: G · (IN+ − IN−) + a média das referências, preso entre 1 mV e VS − 50 mV (a excursão da saída)
    volt("V_in", 18, 6, "v_in", "inp", "inn")
    volt("V_rm", 18, 12, "v_rm", "rm", "gnd")
    volt("V_vs", 18, 18, "v_vs", "vs", "gnd")
    bloco("GAIN_g", 25, 6, "GAIN", saida="d", entradas=("v_in",), r0=float(ganho))
    bloco("ADD_o", 32, 6, "ADD", saida="u0", entradas=("d", "v_rm"))
    bloco("REF_h", 18, 24, "SIGNAL", saida="folga", type=402, amplMAX=0.0, offset=0.05, f=50.0)
    bloco("SUB_h", 25, 18, "SUB", saida="teto", entradas=("v_vs", "folga"))
    bloco("REF_l", 25, 24, "SIGNAL", saida="piso", type=402, amplMAX=0.0, offset=0.001, f=50.0)
    bloco("MIN_o", 39, 6, "MIN", saida="u1", entradas=("u0", "teto"))
    bloco("MAX_o", 39, 12, "MAX", saida="u_h", entradas=("u1", "piso"))
    # a banda (1 kΩ e 350 pF: com o seguidor, 0,40 µs de constante, 400 kHz) e o seguidor até o OUT, com o slew de 2 V/µs (medido: o limite de 636 V · π · 1 kHz)
    peca("U_h", 30, 32, "U", ("h", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "U_h", "sinal": "u_h", "folhas": [folha()]}), "U_h")
    peca("R_f", 34, 32, "R", ("h", "filt"), 503, R=1e3)
    peca("C_f", 38, 32, "C", ("filt", "gnd"), 503, C=350e-12)
    cmd("CREATE", f"{SUB}#BUF", 44, 26, "OP-AMP")
    for k, v in (("gain", 1e4), ("fp", 2 * math.pi * 1e3), ("U_max", 636.0 * 1.01), ("U_min", -636.0 * 1.01), ("rIN", 1e13), ("rOUT", 1.0)):
        cmd("SETP", f"{SUB}#BUF", k, v)
    cmd("INNODE", f"{SUB}#BUF", 0, "filt"); cmd("INNODE", f"{SUB}#BUF", 1, "out")
    cmd("OUTNODE", f"{SUB}#BUF", 0, "out"); cmd("OUTNODE", f"{SUB}#BUF", 1, "gnd")
    confere_rotulos()


def ci_ina240a1():
    ina240(20)


def ci_ina240a2():
    ina240(50)


def ci_ina240a3():
    ina240(100)


def ci_ina240a4():
    ina240(200)


def ci_mc34063():
    """O MC34063A (DIP-8: 1 SWC, 2 SWE, 3 TC, 4 GND, 5 CII, 6 VCC, 7 IPK, 8 DRC): conversor CC-CC com a chave dentro
    (abaixador, elevador ou inversor), referência de 1,25 V, oscilador pelo CT e limite de corrente pelo IPK. Bloco 6 × 5,
    folha 60 × 50: à esquerda VCC, IPK, CII e TC; à direita DRC, SWC, SWE e GND."""
    sub_grande(6, 5, 60, 50)
    P = dict(sx=60, sy=50)
    pino("VCC", 3, 15, "vcc", **P); pino("IPK", 3, 25, "ipk", **P); pino("CII", 3, 35, "cii", **P); pino("TC", 3, 45, "ct", **P)
    pino("DRC", 57, 15, "drc", **P); pino("SWC", 57, 25, "swc", **P); pino("SWE", 57, 35, "swe", **P); pino("GND", 57, 45, "gnd", **P)
    # as entradas (alta impedância: 100 MΩ ao GND só para não ficarem soltas) e o consumo (~2,5 mA, uma fonte de corrente;
    # abaixo de 2,5 V no VCC, 1 kΩ)
    peca("R_ipk", 8, 32, "R", ("ipk", "gnd"), 503, R=1e8)
    peca("R_cii", 12, 32, "R", ("cii", "gnd"), 503, R=1e8)
    peca("R_ct", 16, 32, "R", ("ct", "gnd"), 503, R=1e9)
    peca("I_q", 20, 32, "I", ("vcc", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_q", "sinal": "i_q", "folhas": [folha()]}), "I_q")
    # o oscilador: uma fonte de corrente no CT (35 µA para cima, 220 µA para baixo)
    peca("I_ct", 24, 32, "I", ("gnd", "ct"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_ct", "sinal": "i_ct", "folhas": [folha()]}), "I_ct")
    # a chave: o Q2 (do DRC à base do Q1, 20 Ω) e o Q1 (do SWC ao SWE: 0,3 Ω e um diodo de 0,7 V; ~1 V com 1 A, como o par
    # Darlington), com 100 Ω e o diodo base–emissor do Q1
    peca("S_d", 30, 32, "S", ("drc", "b"), 503, rON=20.0, rOFF=1e9)
    peca("D_be", 34, 32, "D", ("b", "swe"), 503, uF=0.7, rON=1.0, rOFF=1e9)
    peca("R_be", 38, 32, "R", ("b", "swe"), 503, R=100.0)
    peca("S_q", 42, 32, "S", ("swc", "n1"), 503, rON=0.3, rOFF=1e9)
    peca("D_q", 46, 32, "D", ("n1", "swe"), 503, uF=0.7, rON=0.001, rOFF=1e9)
    volt("V_vcc", 18, 4, "v_vcc", "vcc", "gnd"); volt("V_ipk", 18, 8, "v_sc", "vcc", "ipk"); volt("V_ct", 18, 12, "v_ct", "ct", "gnd")
    volt("V_cii", 18, 16, "v_cii", "cii", "gnd"); volt("V_drv", 18, 20, "v_drv", "drc", "swe")
    for k, (nome, rot, v) in enumerate((("REF_hi", "hi", 1.25), ("REF_lo", "lo", 0.39), ("REF_ref", "vref", 1.25), ("REF_sc", "vsc", 0.3),
                                        ("REF_drv", "vdrv", 0.6), ("REF_ch", "ich", 35e-6 + 220e-6), ("REF_dis", "idis", 220e-6), ("REF_iq", "iqmax", 2.5e-3))):
        bloco(nome, 11, 4 + 3 * k, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    # o consumo: min(v_vcc / 1 kΩ, 2,5 mA)
    bloco("GAIN_q", 25, 24, "GAIN", saida="iq0", entradas=("v_vcc",), r0=1e-3)
    bloco("MIN_q", 32, 24, "MIN", saida="i_q", entradas=("iq0", "iqmax"))
    # o oscilador: carrega até 1,25 V, descarrega até 0,39 V (o piso de 0,75 V da folha mais o que o CT anda durante o
    # atraso do comparador; com os dois passos do laço daqui, o CT desce a ~0,34 V e, com 35/220 µA e 1 nF, dá os 33 kHz
    # da folha com passo de 0,1 µs); chg = 1 carregando
    bloco("CMP_hi", 25, 4, "GE", saida="em_cima", entradas=("v_ct", "hi"))
    bloco("CMP_lo", 25, 8, "GT", saida="em_baixo", entradas=("lo", "v_ct"))
    bloco("NOT_hi", 32, 4, "NOT", saida="n_cima", entradas=("em_cima",))
    bloco("AND_ch", 39, 4, "AND", saida="ch_a", entradas=("chg", "n_cima"))
    bloco("OR_ch", 46, 4, "OR", saida="chg", entradas=("em_baixo", "ch_a"))
    bloco("MUL_ct", 46, 12, "MUL", saida="i_ch", entradas=("chg", "ich"))
    bloco("SUB_ct", 53, 12, "SUB", saida="i_ct", entradas=("i_ch", "idis"))
    # o limite de corrente: com 0,3 V do VCC ao IPK, a chave desliga até o próximo ciclo (blk fica em 1 até a carga do CT
    # acabar). No chip, o IPK acelera a carga do CT e o atraso do comparador o leva além do limiar, o que estica o tempo
    # desligado; aqui o tempo desligado é o resto da carga mais a descarga, e a corrente não escala ciclo a ciclo
    bloco("CMP_sc", 25, 12, "GT", saida="lim", entradas=("v_sc", "vsc"))
    bloco("OR_blk", 32, 12, "OR", saida="lb", entradas=("lim", "blk"))
    bloco("AND_blk", 39, 12, "AND", saida="blk", entradas=("lb", "chg"))
    bloco("NOT_blk", 53, 16, "NOT", saida="nblk", entradas=("blk",))
    # o latch: liga na carga com o CII abaixo de 1,25 V e fica ligado até a carga acabar (ou até o limite); o Q1 só conduz
    # com o DRC acima do SWE (o Q2 tem por onde puxar a base)
    bloco("CMP_fb", 25, 16, "GT", saida="baixo", entradas=("vref", "v_cii"))
    bloco("AND_s", 32, 16, "AND", saida="s", entradas=("chg", "baixo"))
    bloco("OR_q", 39, 16, "OR", saida="sq", entradas=("s", "q"))
    bloco("AND_qc", 46, 16, "AND", saida="sqc", entradas=("sq", "chg"))
    bloco("AND_q", 53, 20, "AND", saida="q", entradas=("sqc", "nblk"))
    bloco("CMP_drv", 32, 20, "GT", saida="drv", entradas=("v_drv", "vdrv"))
    bloco("AND_sw", 39, 20, "AND", saida="q1", entradas=("q", "drv"))
    bloco("GATE_d", 46, 24, "GATE", entradas=("q",))
    ok(api("editor/mede", {"nome": "GATE_d", "tipo": "G", "componente": "S_d", "folhas": [folha()]}), "GATE_d")
    bloco("GATE_q", 53, 24, "GATE", entradas=("q1",))
    ok(api("editor/mede", {"nome": "GATE_q", "tipo": "G", "componente": "S_q", "folhas": [folha()]}), "GATE_q")
    confere_rotulos()


G_REG = 3e3   # o ganho do amplificador de erro dos reguladores


def regulador(ref, vref, iq, vdrop, ilim, neg=False):
    """O miolo de um regulador linear (o LM317 e o 78xx; com neg, o LM337 e o 79xx: o mesmo circuito espelhado, com as
    peças polarizadas viradas e os limites dos amp-ops trocados de sinal). Bloco 6 × 4, folha 60 × 40 (o pino fica em ⌊x/10⌋, ⌊y/10⌋): IN à
    esquerda, OUT à direita, ADJ (ou GND) embaixo. ref: o rótulo do pino de baixo; vref: a tensão que o laço mantém entre o
    OUT e esse pino."""
    sub_grande(6, 4, 60, 40)
    P = dict(sx=60, sy=40)
    pino("IN", 3, 15, "in", **P); pino("OUT", 57, 15, "out", **P); pino(ref.upper(), 30, 37, ref, **P)
    v = (lambda a, b: (b, a)) if neg else (lambda a, b: (a, b))       # os dois nós de uma peça polarizada
    lim = (lambda hi, lo: (-lo, -hi)) if neg else (lambda hi, lo: (hi, lo))   # (U_max, U_min) de um amp-op
    # a referência (sobre o pino de baixo), em série com a saída do limite de corrente (0 V até o limite, negativa passando
    # dele), chega ao amplificador por 10 kΩ
    # (mais o erro do laço num ponto típico, 7 V entre o IN e o OUT: com ganho G a saída fica x/G abaixo da referência, x =
    # 45 V − 7 V a tensão do amplificador; o 1,01 é o divisor da saída do amp-op do Gecko)
    peca("U_vr", 8, 26, "U", v("vr0", ref), 503, type=401, uDC=vref + (45.0 - 7.0) * 1.01 / G_REG)
    peca("R_vr", 12, 26, "R", ("vrl", "vr"), 503, R=10e3)
    # a corrente que o chip tira do pino de baixo (o I_ADJ do LM317 sai do ADJ; o I_Q do 78xx vai ao GND): uma fonte de
    # corrente constante, a partir do IN
    bloco("SIG_q", 40, 30, "SIGNAL", saida="i_q", type=402, amplMAX=0.0, offset=iq, f=50.0)
    peca("I_q", 16, 26, "I", v("in", ref), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_q", "sinal": "i_q", "folhas": [folha()]}), "I_q")
    # o transistor de passagem: o amp-op do Gecko com a saída sobre um nó 45 V abaixo do IN (U_45). Assim a corrente da
    # saída vem do IN (o que entra é o que sai, mais o consumo), o estado inicial (0 V) é o desligado (sem pico na partida)
    # e o limite de cima (45 V − a queda mínima) é a queda mínima entre o IN e o OUT. Ganho 3000 e polo em 3,3 kHz (10 MHz de
    # produto ganho × banda): estável com passo de até 2 µs (com o produto em 100 MHz, um 7805 com 1 µF oscilava com passo
    # de 1 µs), partida em ~0,2 ms, e ~0,3 mV/V de regulação de linha na referência
    peca("U_45", 8, 8, "U", v("in", "ib"), 503, type=401, uDC=45.0)
    # a entrada do amplificador presa em ±50 mV por dois diodos: o limite de saída do amp-op do Gecko vale do passo seguinte
    # em diante e, sem isso, o ganho vezes os volts de erro da partida carregariam o polo de uma vez (um pico até o IN)
    peca("D_c1", 16, 32, "D", v("vr", "out"), 503, uF=0.05, rON=10.0, rOFF=1e9)
    peca("D_c2", 20, 32, "D", v("out", "vr"), 503, uF=0.05, rON=10.0, rOFF=1e9)
    cmd("CREATE", f"{SUB}#EA", 22, 12, "OP-AMP")
    u_max, u_min = lim((45.0 - vdrop) * 1.01, 0.0)
    for k, x in (("gain", G_REG), ("fp", 2 * math.pi * 3.3e3), ("U_max", u_max), ("U_min", u_min), ("rIN", 1e9), ("rOUT", 0.3)):
        cmd("SETP", f"{SUB}#EA", k, x)
    cmd("INNODE", f"{SUB}#EA", 0, "vr"); cmd("INNODE", f"{SUB}#EA", 1, "out")
    cmd("OUTNODE", f"{SUB}#EA", 0, "o"); cmd("OUTNODE", f"{SUB}#EA", 1, "ib")
    # um diodo (o chip não puxa corrente da saída) e 0,1 Ω, onde o limite de corrente mede
    peca("D_p", 30, 8, "D", v("o", "p"), 503, uF=0.0, rON=0.01, rOFF=1e8)
    peca("R_s", 34, 8, "R", ("p", "out"), 503, R=0.1)
    # o limite de corrente: um segundo amp-op compara a queda em R_s com ilim · 0,1 Ω e soma a diferença (40 dB, de 0 a
    # −(vref + 1 V): o bastante para levar a saída a 0 V num curto) à referência: passou do limite, a referência baixa e a corrente fica presa ~5 % acima de ilim. Sem diodo:
    # um diodo puxando a referência liga e desliga a cada passo, e o Gecko aborta
    peca("U_il", 8, 32, "U", v("ilr", "out"), 503, type=401, uDC=ilim * 0.1)
    cmd("CREATE", f"{SUB}#CL", 22, 26, "OP-AMP")
    u_max, u_min = lim(0.0, -(vref + 1.0) * 1.01)
    # (o ganho cresce com a referência acima de 5 V: para baixar 12 V de referência com 100 seriam 1,2 A além do limite)
    for k, x in (("gain", 100.0 * max(1.0, vref / 5.0)), ("fp", 2 * math.pi * 1e4), ("U_max", u_max), ("U_min", u_min), ("rIN", 1e9), ("rOUT", 1.0)):
        cmd("SETP", f"{SUB}#CL", k, x)
    cmd("INNODE", f"{SUB}#CL", 0, "ilr"); cmd("INNODE", f"{SUB}#CL", 1, "p")
    cmd("OUTNODE", f"{SUB}#CL", 0, "vrl"); cmd("OUTNODE", f"{SUB}#CL", 1, "vr0")
    confere_rotulos()


def ci_lm317():
    """O LM317 (TO-220: 1 ADJ, 2 OUT, 3 IN): regulador linear ajustável, 1,25 V entre o OUT e o ADJ."""
    regulador("adj", 1.25, 50e-6, 1.3, 2.2)


def ci_7805():
    """O 7805 (TO-220: 1 IN, 2 GND, 3 OUT): regulador linear fixo de 5 V."""
    regulador("gnd", 5.0, 4.2e-3, 1.6, 2.2)


# o 7812 e o 7815 (a folha da TI do LM340 / LM78xx, SNOSBT0L): 2 V de queda com 1 A e 2,4 A de pico, como o 7805 (a folha
# não dá o consumo típico, só o máximo de 8 mA: o modelo usa os ~4,3 mA do 7805 crescendo com a saída). O 7905 e o LM337
# (as folhas do LM79xx, SNOSBQ7C, e do LM337, SLVS047L): os mesmos, negativos; o LM79xx cai 1,1 V com 1 A, consome 1 mA
# (o −5) e tem 2,2 A de pico; o LM337 mantém −1,25 V entre o OUT e o ADJ, com 65 µA saindo do ADJ
def ci_7812():
    """O 7812 (TO-220: 1 IN, 2 GND, 3 OUT): regulador linear fixo de 12 V."""
    regulador("gnd", 12.0, 4.3e-3, 1.6, 2.2)


def ci_7815():
    """O 7815 (TO-220: 1 IN, 2 GND, 3 OUT): regulador linear fixo de 15 V."""
    regulador("gnd", 15.0, 4.4e-3, 1.6, 2.2)


def ci_7905():
    """O 7905 (TO-220: 1 GND, 2 IN, 3 OUT): regulador linear fixo de −5 V (a entrada e a saída negativas)."""
    regulador("gnd", 5.0, 1e-3, 0.7, 2.0, neg=True)


def ci_lm337():
    """O LM337 (TO-220: 1 ADJ, 2 IN, 3 OUT): regulador linear ajustável negativo, −1,25 V entre o OUT e o ADJ."""
    regulador("adj", 1.25, 65e-6, 1.3, 2.0, neg=True)


# os 74HC: DIP-14 com o VCC no 14 e o GND no 7. Bloco 6 × 8, folha 60 × 80: os pinos 1 a 7 descem pela esquerda e os 14 a 8
# pela direita, como no chip visto de cima
P_74_QUAD = {"1A": 1, "1B": 2, "1Y": 3, "2A": 4, "2B": 5, "2Y": 6, "GND": 7, "3Y": 8, "3A": 9, "3B": 10, "4Y": 11, "4A": 12, "4B": 13, "VCC": 14}
P_74_NOR = {"1Y": 1, "1A": 2, "1B": 3, "2Y": 4, "2A": 5, "2B": 6, "GND": 7, "3A": 8, "3B": 9, "3Y": 10, "4A": 11, "4B": 12, "4Y": 13, "VCC": 14}
P_74_HEX = {"1A": 1, "1Y": 2, "2A": 3, "2Y": 4, "3A": 5, "3Y": 6, "GND": 7, "4Y": 8, "4A": 9, "5Y": 10, "5A": 11, "6Y": 12, "6A": 13, "VCC": 14}
P_74_FF = {"1CLR": 1, "1D": 2, "1CLK": 3, "1PRE": 4, "1Q": 5, "1QN": 6, "GND": 7, "2QN": 8, "2Q": 9, "2PRE": 10, "2CLK": 11, "2D": 12, "2CLR": 13, "VCC": 14}
R_74 = 50.0          # a saída: ~50 Ω para cima e para baixo (os 4 mA com ~0,2 V de queda do 74HC com 4,5 V)
SCHMITT_74 = (0.53, 0.31)   # o 74HC14: sobe acima de 0,53·VCC, desce abaixo de 0,31·VCC (os típicos com 4,5 V)


def ci_74(pinos, logica):
    """Um 74HC. pinos: {nome: número}; logica(e, sai) monta a lógica com e(pino) (o sinal 0/1 da entrada) e
    sai(pino, alto, baixo) (os sinais que ligam a chave de cima e a de baixo da saída)."""
    sub_grande(6, 8, 60, 80)
    P = dict(sx=60, sy=80)
    rot = {n: "p" + n.lower() for n in pinos}
    for n, k in pinos.items():
        pino(n, 3 if k <= 7 else 57, (10 * k + 5) if k <= 7 else (10 * (15 - k) + 5), rot[n], **P)
    # uma grade de 7 × 15 (as peças de dois terminais vão de y − 2 a y + 2: a 4 de distância, a ponta de uma tocaria a da
    # de baixo e juntaria os nós)
    celulas = iter([(x, y) for y in range(6, 77, 5) for x in (8, 15, 22, 29, 36, 43, 50)])
    cel = lambda: next(celulas)
    vcc, gnd = rot["VCC"], rot["GND"]
    peca("R_cc", *cel(), "R", (vcc, gnd), 503, R=1e6)
    volt("V_cc", *cel(), "v_cc", vcc, gnd)
    feitos = {}

    def limiar(f):
        if f not in feitos:
            feitos[f] = f"th{len(feitos)}"
            bloco(f"GAIN_{feitos[f]}", *cel(), "GAIN", saida=feitos[f], entradas=("v_cc",), r0=f)
        return feitos[f]

    def e(n, schmitt=False):
        """A entrada n: 10 MΩ para o GND (solta, vale 0) e o nível lógico (1 acima de VCC/2; no Schmitt, com histerese)."""
        r = rot[n]
        peca(f"R_{r}", *cel(), "R", (r, gnd), 503, R=10e6)
        volt(f"V_{r}", *cel(), f"v_{r}", r, gnd)
        if not schmitt:
            bloco(f"CMP_{r}", *cel(), "GT", saida=f"l_{r}", entradas=(f"v_{r}", limiar(0.5)))
            return f"l_{r}"
        sobe, desce = limiar(SCHMITT_74[0]), limiar(SCHMITT_74[1])
        bloco(f"CMPon_{r}", *cel(), "GT", saida=f"on_{r}", entradas=(f"v_{r}", sobe))
        bloco(f"CMPoff_{r}", *cel(), "GT", saida=f"off_{r}", entradas=(desce, f"v_{r}"))
        bloco(f"NOToff_{r}", *cel(), "NOT", saida=f"noff_{r}", entradas=(f"off_{r}",))
        bloco(f"ANDh_{r}", *cel(), "AND", saida=f"h_{r}", entradas=(f"l_{r}", f"noff_{r}"))
        bloco(f"ORh_{r}", *cel(), "OR", saida=f"l_{r}", entradas=(f"on_{r}", f"h_{r}"))
        return f"l_{r}"

    def sai(n, alto, baixo):
        r = rot[n]
        peca(f"S_h{r}", *cel(), "S", (vcc, r), 503, rON=R_74, rOFF=1e8)
        peca(f"S_l{r}", *cel(), "S", (r, gnd), 503, rON=R_74, rOFF=1e8)
        for chave, sinal in ((f"S_h{r}", alto), (f"S_l{r}", baixo)):
            bloco(f"GATE_{chave}", *cel(), "GATE", entradas=(sinal,))
            ok(api("editor/mede", {"nome": f"GATE_{chave}", "tipo": "G", "componente": chave, "folhas": [folha()]}), chave)

    def blk(tipo, saida, *ent):
        bloco(f"{tipo}_{saida}", *cel(), tipo, saida=saida, entradas=ent)
        return saida
    logica(e, sai, blk)
    confere_rotulos()


def portas_2(tipo, inverte):
    """As 4 portas de 2 entradas (AND, OR ou XOR, invertida no NAND e no NOR)."""
    def logica(e, sai, blk):
        for g in "1234":
            x = blk(tipo, f"x{g}", e(f"{g}A"), e(f"{g}B"))
            nx = blk("NOT", f"nx{g}", x)
            sai(f"{g}Y", nx, x) if inverte else sai(f"{g}Y", x, nx)
    return logica


def inversores(schmitt):
    def logica(e, sai, blk):
        for g in "123456":
            a = e(f"{g}A", schmitt)
            sai(f"{g}Y", blk("NOT", f"na{g}", a), a)
    return logica


def flipflops(e, sai, blk):
    """Os 2 flip-flops D do 74HC74, mestre-escravo: o mestre copia o D com o CLK em 0, o escravo copia o mestre com o CLK
    em 1 (a saída muda na subida do CLK). PRE e CLR em 0 forçam os dois (Q = 1 e Q = 0); os dois em 0 dão Q = QN = 1."""
    for g in "12":
        d, clk, pre, clr = e(f"{g}D"), e(f"{g}CLK"), e(f"{g}PRE"), e(f"{g}CLR")
        nclk = blk("NOT", f"nclk{g}", clk)
        pre_on = blk("NOT", f"pre{g}", pre)
        clr_on = blk("NOT", f"clr{g}", clr)
        m1 = blk("AND", f"ma{g}", nclk, d); m2 = blk("AND", f"mb{g}", clk, f"m{g}")
        mo = blk("OR", f"mo{g}", m1, m2); mc = blk("AND", f"mc{g}", mo, clr)
        blk("OR", f"m{g}", mc, pre_on)
        q1 = blk("AND", f"qa{g}", clk, f"m{g}"); q2 = blk("AND", f"qb{g}", nclk, f"q{g}")
        qo = blk("OR", f"qo{g}", q1, q2); qc = blk("AND", f"qc{g}", qo, clr)
        q = blk("OR", f"q{g}", qc, pre_on)
        nq = blk("NOT", f"nq{g}", q)
        qn = blk("OR", f"qn{g}", nq, clr_on)
        nqn = blk("NOT", f"nqn{g}", qn)
        sai(f"{g}Q", q, nq)
        sai(f"{g}QN", qn, nqn)


def ci_74hc00(): ci_74(P_74_QUAD, portas_2("AND", True))
def ci_74hc02(): ci_74(P_74_NOR, portas_2("OR", True))
def ci_74hc04(): ci_74(P_74_HEX, inversores(False))
def ci_74hc08(): ci_74(P_74_QUAD, portas_2("AND", False))
def ci_74hc14(): ci_74(P_74_HEX, inversores(True))
def ci_74hc32(): ci_74(P_74_QUAD, portas_2("OR", False))
def ci_74hc86(): ci_74(P_74_QUAD, portas_2("XOR", False))
def ci_74hc74(): ci_74(P_74_FF, flipflops)


def driver_opto(terra="GND", led=(1.45, 12.0), r_iso=5e10, r_cc=1.5e3, rh=8.0, rl=8.0, if_th=1.5e-3, atraso=0.15e-6, uvlo=None):
    """Um driver de porta optoacoplado (DIP-8: 2 A, 3 K, 5 o terra da saída, 6 VO, 8 VCC; 1 e 4 sem ligação, o 7 é o mesmo VO
    do 6): um LED e uma saída totem-pole isolada. Bloco 6 × 4, folha 60 × 40: à esquerda o LED (A, K), à direita VCC, VO e
    o terra (terra: o nome do pino 5). led: o diodo (uF, rON); rh / rl: as chaves da saída; if_th: o limiar da corrente do
    LED; atraso: o de propagação; uvlo: (liga, desliga) do VCC sobre o pino 5, ou None."""
    sub_grande(6, 4, 60, 40)
    P = dict(sx=60, sy=40)
    pino("A", 3, 15, "a", **P); pino("K", 3, 35, "k", **P)
    pino("VCC", 57, 15, "vcc", **P); pino("VO", 57, 25, "vo", **P); pino(terra, 57, 35, "gnd", **P)
    # o LED; o isolamento entre os lados (como no PC817: sem ele um lado sem terra próprio ficaria solto) e o consumo do lado
    # da saída
    peca("D_led", 10, 15, "D", ("a", "k"), 503, uF=led[0], rON=led[1], rOFF=1e8)
    peca("R_iso", 10, 30, "R", ("k", "gnd"), 503, R=r_iso)
    peca("R_cc", 50, 8, "R", ("vcc", "gnd"), 503, R=r_cc)
    # a saída: duas chaves, a de cima com o LED aceso
    peca("S_h", 40, 15, "S", ("vcc", "vo"), 503, rON=rh, rOFF=1e8)
    peca("S_l", 40, 30, "S", ("vo", "gnd"), 503, rON=rl, rOFF=1e8)
    # o controle: a corrente do LED acima do limiar liga a saída, depois do atraso de propagação
    bloco("A_led", 18, 6, "AMP", saida="i_f")
    ok(api("editor/mede", {"nome": "A_led", "tipo": "I", "componente": "D_led", "folhas": [folha()]}), "A_led")
    bloco("REF_if", 18, 12, "SIGNAL", saida="if_th", type=402, amplMAX=0.0, offset=if_th, f=50.0)
    bloco("CMP_if", 25, 6, "GT", saida="led", entradas=("i_f", "if_th"))
    bloco("DLY", 25, 12, "DELAY", saida="od" if uvlo else "o", entradas=("led",), T=atraso)
    if uvlo:
        # o UVLO com histerese: liga acima de uvlo[0] e desliga abaixo de uvlo[1] (o VCC sobre o pino 5); parado, a saída fica
        # embaixo
        volt("V_vcc", 18, 18, "v_vcc", "vcc", "gnd")
        for nome, y, rot, v in (("REF_on", 24, "ref_on", uvlo[0]), ("REF_off", 30, "ref_off", uvlo[1])):
            bloco(nome, 18, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
        bloco("CMP_on", 25, 24, "GT", saida="uvon", entradas=("v_vcc", "ref_on"))
        bloco("CMP_off", 25, 30, "GT", saida="uvoff", entradas=("ref_off", "v_vcc"))
        bloco("NOT_off", 32, 18, "NOT", saida="nuvoff", entradas=("uvoff",))
        bloco("AND_uvh", 32, 24, "AND", saida="uvh", entradas=("uv", "nuvoff"))
        bloco("OR_uv", 32, 30, "OR", saida="uv", entradas=("uvon", "uvh"))
        bloco("AND_o", 25, 36, "AND", saida="o", entradas=("od", "uv"))
    bloco("NOT_o", 25, 18, "NOT", saida="no", entradas=("o",))
    bloco("GATE_h", 32, 6, "GATE", entradas=("o",)); ok(api("editor/mede", {"nome": "GATE_h", "tipo": "G", "componente": "S_h", "folhas": [folha()]}), "GATE_h")
    bloco("GATE_l", 32, 12, "GATE", entradas=("no",)); ok(api("editor/mede", {"nome": "GATE_l", "tipo": "G", "componente": "S_l", "folhas": [folha()]}), "GATE_l")
    confere_rotulos()


def ci_tlp250():
    """O TLP250: LED de 1,45 V e 12 Ω (1,57 V com 10 mA), isolamento de 5·10¹⁰ Ω, consumo de ~10 mA com 15 V, chaves de 8 Ω
    (~1,5 A de pico com 15 V e uma porta de ~2 Ω, como no chip), limiar de 1,5 mA (o típico; garantido até 5 mA), 0,15 µs
    de atraso (o típico)."""
    driver_opto()


def ci_hcpl3120():
    """O HCPL-3120 (Broadcom): a pinagem do TLP250, com o pino 5 chamado VEE. LED de 1,38 V e 12 Ω (1,5 V com 10 mA, o
    típico), isolamento de 10¹¹ Ω, ~2,5 mA de consumo com 15 V, chaves de 2,7 Ω em cima (1,5 A com VO = VCC − 4 V) e de
    1,2 Ω embaixo (2 A com VO = 2,5 V), limiar de 2,3 mA (o típico; garantido até 5 mA), 0,3 µs de atraso e UVLO de 12,3 /
    10,7 V (os típicos)."""
    driver_opto("VEE", led=(1.38, 12.0), r_iso=1e11, r_cc=6e3, rh=2.7, rl=1.2, if_th=2.3e-3, atraso=0.3e-6, uvlo=(12.3, 10.7))


def ci_4n35():
    """O 4N35 (DIP-6: 1 A, 2 K, 3 sem ligação, 4 E, 5 C, 6 B): optoacoplador com fototransistor e o pino de base. Bloco
    6 × 4, folha 60 × 40: à esquerda o LED (A em cima, K no meio), à direita B, C e E, de cima para baixo (a ordem do chip).
    A luz do LED vira uma corrente do C para a base (o fotodiodo da junção coletor-base, 0,2 % da corrente do LED, atrasada
    pelo polo do fototransistor); o transistor multiplica a corrente que entra na junção base-emissor por 500: com a base
    solta, CTR = 100 % (o mínimo da folha de dados com 10 mA). Um resistor de fora da base ao emissor rouba parte da
    corrente da base e baixa o CTR."""
    sub_grande(6, 4, 60, 40)
    P = dict(sx=60, sy=40)
    pino("A", 3, 15, "a", **P); pino("K", 3, 25, "k", **P)
    pino("B", 57, 15, "b", **P); pino("C", 57, 25, "c", **P); pino("E", 57, 35, "e", **P)
    # o LED: 1,15 V e 15 Ω (1,3 V com 10 mA, o típico)
    peca("D_led", 10, 15, "D", ("a", "k"), 503, uF=1.15, rON=15.0, rOFF=1e8)
    # o isolamento (10¹¹ Ω, o mínimo da folha de dados)
    peca("R_iso", 10, 32, "R", ("k", "e"), 503, R=1e11)
    # o fotodiodo: uma fonte de corrente do C para a base; a junção base-emissor: um diodo de 0,6 V com 500 Ω
    peca("I_ph", 30, 15, "I", ("c", "b"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_ph", "sinal": "i_ph", "folhas": [folha()]}), "I_ph")
    peca("D_be", 36, 15, "D", ("b", "e"), 503, uF=0.6, rON=500.0, rOFF=1e9)
    # o transistor: 500 vezes a corrente da junção, do C para o E; na saturação um diodo do E para o C segura o VCE em
    # 0,2 V e leva o que sobra; a fuga do C para o E (~5 nA com 10 V)
    peca("I_c", 42, 15, "I", ("c", "e"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_c", "sinal": "i_c", "folhas": [folha()]}), "I_c")
    peca("D_sat", 48, 15, "D", ("e", "c"), 503, uF=-0.2, rON=0.5, rOFF=1e8)
    peca("R_ce", 52, 15, "R", ("c", "e"), 503, R=2e9)
    bloco("A_led", 16, 22, "AMP", saida="i_f")
    ok(api("editor/mede", {"nome": "A_led", "tipo": "I", "componente": "D_led", "folhas": [folha()]}), "A_led")
    # o polo do fototransistor: 4,3 µs (ton e toff de ~10 µs, como na folha de dados, com 100 Ω de carga)
    bloco("PT1_ph", 24, 22, "PT1", saida="i_f2", entradas=("i_f",), T=4.3e-6)
    bloco("GAIN_ph", 24, 28, "GAIN", saida="i_ph", entradas=("i_f2",), r0=0.002)
    bloco("A_be", 32, 22, "AMP", saida="i_be")
    ok(api("editor/mede", {"nome": "A_be", "tipo": "I", "componente": "D_be", "folhas": [folha()]}), "A_be")
    bloco("GAIN_c", 32, 28, "GAIN", saida="i_c", entradas=("i_be",), r0=500.0)
    confere_rotulos()


def ci_6n137():
    """O 6N137 (DIP-8: 2 A, 3 K, 5 GND, 6 VO, 7 VE, 8 VCC; 1 e 4 sem ligação): optoacoplador rápido (10 Mbit/s) com saída
    lógica em dreno aberto. Bloco 6 × 5, folha 60 × 50: à esquerda o LED (A, K), à direita VCC, VE, VO e GND. O LED aceso
    (acima de 2,4 mA, o limiar típico) e o VE em alto puxam o VO para baixo, ~50 ns depois; o VE solto fica em alto (o
    pull-up de dentro)."""
    sub_grande(6, 5, 60, 50)
    P = dict(sx=60, sy=50)
    pino("A", 3, 15, "a", **P); pino("K", 3, 25, "k", **P)
    pino("VCC", 57, 15, "vcc", **P); pino("VE", 57, 25, "ve", **P); pino("VO", 57, 35, "vo", **P); pino("GND", 57, 45, "gnd", **P)
    # o LED: 1,28 V e 12 Ω (1,4 V com 10 mA, o típico); o isolamento; o consumo (~3,3 mA com 5 V); o pull-up do VE (~0,8 mA
    # com o VE em 0,5 V)
    peca("D_led", 10, 15, "D", ("a", "k"), 503, uF=1.28, rON=12.0, rOFF=1e8)
    peca("R_iso", 10, 34, "R", ("k", "gnd"), 503, R=1e11)
    peca("R_cc", 50, 8, "R", ("vcc", "gnd"), 503, R=1.5e3)
    peca("R_ve", 46, 22, "R", ("vcc", "ve"), 503, R=5.6e3)
    # a saída: um transistor para o GND, de ~15 Ω (0,2 V com 13 mA)
    peca("S_o", 40, 36, "S", ("vo", "gnd"), 503, rON=15.0, rOFF=1e9)
    bloco("A_led", 18, 6, "AMP", saida="i_f")
    ok(api("editor/mede", {"nome": "A_led", "tipo": "I", "componente": "D_led", "folhas": [folha()]}), "A_led")
    bloco("REF_if", 18, 12, "SIGNAL", saida="if_th", type=402, amplMAX=0.0, offset=2.4e-3, f=50.0)
    bloco("CMP_if", 25, 6, "GT", saida="led", entradas=("i_f", "if_th"))
    volt("V_ve", 18, 18, "v_ve", "ve", "gnd")
    bloco("REF_ve", 18, 24, "SIGNAL", saida="ve_th", type=402, amplMAX=0.0, offset=1.4, f=50.0)
    bloco("CMP_ve", 25, 18, "GT", saida="en", entradas=("v_ve", "ve_th"))
    bloco("AND_o", 25, 24, "AND", saida="on", entradas=("led", "en"))
    bloco("DLY", 25, 30, "DELAY", saida="o", entradas=("on",), T=50e-9)
    bloco("GATE_o", 32, 30, "GATE", entradas=("o",)); ok(api("editor/mede", {"nome": "GATE_o", "tipo": "G", "componente": "S_o", "folhas": [folha()]}), "GATE_o")
    confere_rotulos()


# o TCA785: a rampa, o pulso e as referências da folha de dados
K_TCA = 1.10          # I10 = VREF·K/R9
V_REF_TCA = 3.1
V_SAT_TCA = 0.225     # o mínimo da rampa (a tensão de saturação no C10)
T_RET_TCA = 80e-6     # o tempo de retorno da rampa (a descarga do C10 depois de cada passagem por zero)
V_PULSO_TCA = 2.5     # o limiar do C12: I12·620 µs/nF = 2,5 V
I_PULSO_TCA = V_PULSO_TCA / 620e-6 * 1e-9
C_PULSO_TCA = 30e-6 * I_PULSO_TCA / V_PULSO_TCA   # o C de dentro: 30 µs com o pino 12 aberto


def ci_tca785():
    """O TCA785 (DIP-16): controle de fase para tiristores e TRIACs, sincronizado com a rede. Bloco 10 × 8, folha 100 × 80:
    à esquerda as entradas (VSYNC, V11, I, L, C12), à direita as saídas (Q2, Q1, Q2N, Q1N, QU, QZ), em cima VS e VREF,
    embaixo R9, C10 e GND."""
    sub_grande(10, 8, 100, 80)
    P = dict(sx=100, sy=80)
    pino("VSYNC", 3, 15, "sync", **P); pino("V11", 3, 25, "v11", **P); pino("I", 3, 35, "inh", **P)
    pino("L", 3, 45, "l", **P); pino("C12", 3, 55, "c12", **P)
    pino("Q2", 97, 15, "q2", **P); pino("Q1", 97, 25, "q1", **P); pino("Q2N", 97, 35, "q2n", **P)
    pino("Q1N", 97, 45, "q1n", **P); pino("QU", 97, 55, "qu", **P); pino("QZ", 97, 65, "qz", **P)
    pino("VS", 25, 3, "vs", **P); pino("VREF", 75, 3, "vref", **P)
    pino("R9", 25, 77, "r9", **P); pino("C10", 45, 77, "c10", **P); pino("GND", 75, 77, "gnd", **P)
    # consumo (~6,5 mA com 12 V), referência de 3,1 V (só fornece corrente: 10 Ω), o nó VS − 2 V (o alto das saídas e o
    # teto da rampa)
    peca("R_q", 8, 8, "R", ("vs", "gnd"), 503, R=1.8e3)
    peca("U_ref", 8, 14, "U", ("vref_i", "gnd"), 503, type=401, uDC=V_REF_TCA)
    peca("R_ref", 12, 14, "R", ("vref_i", "vref"), 503, R=10.0)
    peca("U_q", 16, 14, "U", ("vs", "vq"), 503, type=401, uDC=2.0)
    # a rampa: o R9 (de fora) preso em VREF por dentro, a corrente dele vezes K carrega o C10 (de fora) do VS; teto em VS − 2 V
    # (um diodo para o nó VS − 2 V); a descarga: uma chave de 1 Ω para V_SAT durante T_RET depois de cada passagem por zero
    peca("U_9", 8, 20, "U", ("r9", "gnd"), 503, type=401, uDC=V_REF_TCA)
    peca("I_10", 8, 26, "I", ("vs", "c10"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_10", "sinal": "i_10", "folhas": [folha()]}), "I_10")
    peca("D_10", 12, 26, "D", ("c10", "vq"), 503, uF=0.0, rON=1.0, rOFF=1e10)
    peca("S_d", 16, 26, "S", ("c10", "vsat"), 503, rON=1.0, rOFF=1e10)
    peca("U_sat", 20, 26, "U", ("vsat", "gnd"), 503, type=401, uDC=V_SAT_TCA)
    # as entradas: V11 com 15 kΩ; VSYNC preso por dois diodos (a corrente vem por um resistor alto da rede); I com 16 kΩ
    # para o GND (aberto, as saídas ficam desligadas: o I vai ao VS); L com 100 kΩ para o VS (aberto, pulso curto)
    peca("R_11", 8, 32, "R", ("v11", "gnd"), 503, R=15e3)
    peca("D_5a", 8, 38, "D", ("sync", "gnd"), 503, uF=0.6, rON=100.0, rOFF=1e10)
    peca("D_5b", 12, 38, "D", ("gnd", "sync"), 503, uF=0.6, rON=100.0, rOFF=1e10)
    peca("R_6", 8, 44, "R", ("inh", "gnd"), 503, R=16e3)
    peca("R_13", 12, 44, "R", ("l", "vs"), 503, R=100e3)
    # o pulso: com o disparo, uma corrente de ~4 µA carrega o C12 (de fora) e um C de dentro; o pulso acaba em 2,5 V (30 µs
    # aberto, 620 µs/nF); o C12 no GND: até o fim da meia onda. Fora do pulso, uma chave descarrega o C12; um diodo para o
    # VREF segura o fim
    peca("I_12", 8, 50, "I", ("gnd", "c12"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_12", "sinal": "i_12", "folhas": [folha()]}), "I_12")
    peca("C_12", 12, 50, "C", ("c12", "gnd"), 503, C=C_PULSO_TCA)
    peca("S_12", 16, 50, "S", ("c12", "gnd"), 503, rON=1e3, rOFF=1e10)
    peca("D_12", 20, 50, "D", ("c12", "vref"), 503, uF=0.0, rON=1.0, rOFF=1e10)
    # as saídas Q1 e Q2: em cima uma chave de 2 Ω do nó VS − 2 V (VS − 2,5 V com 250 mA), embaixo 400 Ω (0,8 V com 2 mA);
    # Q1N, Q2N, QU e QZ: coletor aberto, 200 Ω (0,4 V com 2 mA)
    for k, (q, y) in enumerate((("q2", 8), ("q1", 20))):
        peca(f"S_h{q[1]}", 82, y, "S", ("vq", q), 503, rON=2.0, rOFF=1e10)
        peca(f"S_l{q[1]}", 86, y, "S", (q, "gnd"), 503, rON=400.0, rOFF=1e10)
    for q, y in (("q2n", 32), ("q1n", 38), ("qu", 44), ("qz", 50)):
        peca(f"S_{q}", 84, y, "S", (q, "gnd"), 503, rON=200.0, rOFF=1e10)
    # o controle, em colunas de 7 e linhas de 4: medidas e referências
    volt("V_5", 30, 6, "v5", "sync", "gnd"); volt("V_10", 30, 10, "v10", "c10", "gnd")
    volt("V_11", 30, 14, "vc", "v11", "gnd"); volt("V_12", 30, 18, "v12", "c12", "gnd")
    volt("V_6", 30, 22, "v6", "inh", "gnd"); volt("V_13", 30, 26, "v13", "l", "gnd")
    bloco("A_9", 30, 30, "AMP", saida="i9")
    ok(api("editor/mede", {"nome": "A_9", "tipo": "I", "componente": "U_9", "folhas": [folha()]}), "A_9")
    bloco("GAIN_10", 30, 34, "GAIN", saida="i_10", entradas=("i9",), r0=-K_TCA)   # a corrente do U_9 sai do +: o sinal troca
    for nome, y, rot, v in (("REF_0", 38, "ref_0", 0.0), ("REF_12", 42, "ref_12", V_PULSO_TCA), ("REF_6", 46, "ref_6", 3.3),
                            ("REF_13", 50, "ref_13", 2.5), ("REF_i12", 54, "i_12", I_PULSO_TCA)):
        bloco(nome, 30, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    # o sincronismo: a meia onda (VSYNC > 0) e a janela da descarga (T_RET depois de cada passagem por zero)
    bloco("CMP_pos", 37, 6, "GT", saida="pos", entradas=("v5", "ref_0"))
    bloco("NOT_pos", 37, 10, "NOT", saida="neg", entradas=("pos",))
    bloco("DLY_pos", 37, 14, "DELAY", saida="posd", entradas=("pos",), T=T_RET_TCA)
    bloco("XOR_dis", 37, 18, "XOR", saida="dis", entradas=("pos", "posd"))
    bloco("NOT_dis", 37, 22, "NOT", saida="ndis", entradas=("dis",))
    bloco("GATE_d", 37, 26, "GATE", entradas=("dis",))
    ok(api("editor/mede", {"nome": "GATE_d", "tipo": "G", "componente": "S_d", "folhas": [folha()]}), "GATE_d")
    # o disparo: a rampa passou do V11 (fora da descarga); fica até a próxima passagem por zero
    bloco("CMP_r", 44, 6, "GT", saida="r", entradas=("v10", "vc"))
    bloco("AND_t", 44, 10, "AND", saida="trig", entradas=("r", "ndis"))
    bloco("NOT_t", 44, 14, "NOT", saida="ntrig", entradas=("trig",))
    bloco("GATE_12", 44, 18, "GATE", entradas=("ntrig",))
    ok(api("editor/mede", {"nome": "GATE_12", "tipo": "G", "componente": "S_12", "folhas": [folha()]}), "GATE_12")
    bloco("AND_l2", 44, 22, "AND", saida="l2", entradas=("trig", "pos"))     # do disparo até 180°: meia onda positiva
    bloco("AND_l1", 44, 26, "AND", saida="l1", entradas=("trig", "neg"))     # e negativa
    # o pulso: do disparo até o C12 chegar a 2,5 V
    bloco("CMP_12", 51, 6, "GT", saida="c12f", entradas=("v12", "ref_12"))
    bloco("NOT_12", 51, 10, "NOT", saida="c12ok", entradas=("c12f",))
    bloco("AND_s", 51, 14, "AND", saida="sh", entradas=("trig", "c12ok"))
    bloco("AND_s2", 51, 18, "AND", saida="s2", entradas=("sh", "pos"))
    bloco("AND_s1", 51, 22, "AND", saida="s1", entradas=("sh", "neg"))
    # I acima de 3,3 V libera Q1, Q2, Q1N e Q2N; L abaixo de 2,5 V: Q1N e Q2N do disparo até 180°
    bloco("CMP_en", 51, 26, "GT", saida="en", entradas=("v6", "ref_6"))
    bloco("CMP_lg", 51, 30, "GT", saida="lg", entradas=("ref_13", "v13"))
    bloco("NOT_lg", 51, 34, "NOT", saida="nlg", entradas=("lg",))
    bloco("AND_q2", 58, 6, "AND", saida="q2o", entradas=("s2", "en"))
    bloco("AND_q1", 58, 10, "AND", saida="q1o", entradas=("s1", "en"))
    bloco("NOT_q2", 58, 14, "NOT", saida="nq2o", entradas=("q2o",))
    bloco("NOT_q1", 58, 18, "NOT", saida="nq1o", entradas=("q1o",))
    for n, (l, s) in (("2", ("l2", "s2")), ("1", ("l1", "s1"))):
        y = 22 if n == "2" else 38
        bloco(f"AND_b{n}a", 58, y, "AND", saida=f"b{n}a", entradas=("lg", l))
        bloco(f"AND_b{n}b", 58, y + 4, "AND", saida=f"b{n}b", entradas=("nlg", s))
        bloco(f"OR_b{n}", 58, y + 8, "OR", saida=f"b{n}", entradas=(f"b{n}a", f"b{n}b"))
        bloco(f"AND_b{n}", 58, y + 12, "AND", saida=f"q{n}n_on", entradas=(f"b{n}", "en"))
    # QZ: o NOR de Q1 e Q2 (o transistor conduz durante um pulso); QU: alto do disparo da meia onda negativa ao da positiva
    bloco("OR_z", 65, 6, "OR", saida="qz_on", entradas=("q1o", "q2o"))
    bloco("NOT_l2", 65, 10, "NOT", saida="nl2", entradas=("l2",))
    bloco("AND_uh", 65, 14, "AND", saida="uh", entradas=("u", "nl2"))
    bloco("OR_u", 65, 18, "OR", saida="u", entradas=("l1", "uh"))
    bloco("NOT_u", 65, 22, "NOT", saida="qu_on", entradas=("u",))
    for nome, y, ent, chave in (("GATE_h2", 26, "q2o", "S_h2"), ("GATE_l2", 30, "nq2o", "S_l2"), ("GATE_h1", 34, "q1o", "S_h1"),
                                ("GATE_l1", 38, "nq1o", "S_l1"), ("GATE_n2", 42, "q2n_on", "S_q2n"), ("GATE_n1", 46, "q1n_on", "S_q1n"),
                                ("GATE_u", 50, "qu_on", "S_qu"), ("GATE_z", 54, "qz_on", "S_qz")):
        bloco(nome, 65, y, "GATE", entradas=(ent,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave, "folhas": [folha()]}), nome)
    confere_rotulos()


def moc30xx(zero, vf, ron_led):
    """O MOC3021 (disparo a qualquer momento) e o MOC3041 (só perto do zero): optoacoplador com saída TRIAC (DIP-6: 1 A,
    2 K, 4 MT1, 6 MT2; 3 e 5 sem ligação). Bloco 6 × 4, folha 60 × 40: à esquerda o LED, à direita MT2 e MT1."""
    sub_grande(6, 4, 60, 40)
    P = dict(sx=60, sy=40)
    pino("A", 3, 15, "a", **P); pino("K", 3, 35, "k", **P)
    pino("MT2", 57, 15, "mt2", **P); pino("MT1", 57, 35, "mt1", **P)
    # o LED (VF da folha de dados) e o isolamento entre os lados
    peca("D_led", 10, 15, "D", ("a", "k"), 503, uF=vf, rON=ron_led, rOFF=1e8)
    peca("R_iso", 10, 30, "R", ("k", "mt1"), 503, R=5e10)
    # o TRIAC: dois tiristores em antiparalelo, 1,0 V + 8 Ω (1,8 V com 100 mA, o VTM típico); desligados, os 10 MΩ do
    # tiristor do Gecko (com mais, ele não dispara numa tensão alternada)
    peca("T_a", 40, 15, "THYR", ("mt2", "mt1"), 503, uF=1.0, rON=8.0)
    peca("T_b", 46, 15, "THYR", ("mt1", "mt2"), 503, uF=1.0, rON=8.0)
    # o controle: a corrente do LED acima de ~8 mA (o típico; o chip garante o disparo até 15 mA) libera a porta dos dois
    bloco("A_led", 18, 6, "AMP", saida="i_f")
    ok(api("editor/mede", {"nome": "A_led", "tipo": "I", "componente": "D_led", "folhas": [folha()]}), "A_led")
    bloco("REF_if", 18, 10, "SIGNAL", saida="if_th", type=402, amplMAX=0.0, offset=8e-3, f=50.0)
    bloco("CMP_if", 25, 6, "GT", saida="led", entradas=("i_f", "if_th"))
    g = "led"
    if zero:
        # o MOC3041: só dispara com menos de ~5 V entre MT2 e MT1 (o detector de zero; até 20 V na folha de dados)
        volt("V_mt", 18, 14, "v_mt", "mt2", "mt1")
        bloco("REF_vih", 18, 18, "SIGNAL", saida="vih", type=402, amplMAX=0.0, offset=5.0, f=50.0)
        bloco("REF_mvih", 18, 22, "SIGNAL", saida="mvih", type=402, amplMAX=0.0, offset=-5.0, f=50.0)
        bloco("CMP_hi", 25, 10, "GT", saida="hi", entradas=("v_mt", "vih"))
        bloco("CMP_lo", 25, 14, "GT", saida="lo", entradas=("mvih", "v_mt"))
        bloco("OR_fora", 25, 18, "OR", saida="fora", entradas=("hi", "lo"))
        bloco("NOT_fora", 25, 22, "NOT", saida="perto", entradas=("fora",))
        bloco("AND_g", 32, 6, "AND", saida="g", entradas=("led", "perto"))
        g = "g"
    for nome, y, t in (("GATE_a", 26, "T_a"), ("GATE_b", 30, "T_b")):
        bloco(nome, 32, y, "GATE", entradas=(g,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": t, "folhas": [folha()]}), nome)
    confere_rotulos()


def ci_moc3021(): moc30xx(False, 1.0, 15.0)      # VF 1,15 V com 10 mA
def ci_moc3041(): moc30xx(True, 1.05, 6.7)       # VF 1,25 V com 30 mA


def confere_rotulos():
    """Nenhum rótulo mudou ao montar: pinos que se tocam viram o mesmo nó e o editor iguala os rótulos (uma saída
    aparece em dois blocos)."""
    els = [e for e in api("editor/estado")["folhas"][folha()]["elementos"] if e["dom"] == "CONTROL" and e["saidas"]]
    for e in els:
        outros = [x["nome"] for x in els if x["nome"] != e["nome"] and e["saidas"][0] in x["saidas"]]
        if e["saidas"][0] and outros:
            sys.exit(f"ERRO: a saída {e['saidas'][0]} de {e['nome']} também é de {outros}")


# o TL494: a rampa do CT vai de 0 a 3 V com a corrente 3 V/RT (f = 1/(RT·CT)); o tempo morto mínimo vem dos 110 mV do DTC
# e o PWM compara a rampa com o FEEDBACK menos 0,5 V (97% com 0,5 V, zero com 3,5 V)
V_RAMPA_TL = 3.0
K_TL = 1.2      # a folha: f = 1/(RT·CT) na conta, mas 10 kHz típicos com 12 kΩ e 10 nF (o modelo segue o medido)
V_DTC_TL = 0.11
V_FB_TL = 0.5
V_UVLO_TL = 6.5


def ci_tl494():
    """O TL494 (DIP-16: 1 1IN+, 2 1IN−, 3 FEEDBACK, 4 DTC, 5 CT, 6 RT, 7 GND, 8 C1, 9 E1, 10 E2, 11 C2, 12 VCC,
    13 OUTPUT CTRL, 14 REF, 15 2IN−, 16 2IN+): controlador PWM de frequência fixa com dois amplificadores de erro, controle
    de tempo morto e dois transistores de saída livres (coletor e emissor), em paralelo ou alternados (push-pull). Bloco
    10 × 8, folha 100 × 80: à esquerda os amplificadores, o FEEDBACK e o DTC; à direita o REF, o OUTCTRL e as saídas; em
    cima o VCC, embaixo CT, RT e GND."""
    sub_grande(10, 8, 100, 80)
    P = dict(sx=100, sy=80)
    pino("1IN+", 3, 15, "p1", **P); pino("1IN-", 3, 25, "m1", **P); pino("FEEDBACK", 3, 35, "fb", **P)
    pino("DTC", 3, 45, "dtc", **P); pino("2IN+", 3, 55, "p2", **P); pino("2IN-", 3, 65, "m2", **P)
    pino("REF", 97, 15, "ref", **P); pino("OUTCTRL", 97, 25, "oc", **P)
    pino("C1", 97, 35, "c1", **P); pino("E1", 97, 45, "e1", **P); pino("C2", 97, 55, "c2", **P); pino("E2", 97, 65, "e2", **P)
    pino("VCC", 50, 3, "vcc", **P)
    pino("CT", 25, 77, "ct", **P); pino("RT", 50, 77, "rt", **P); pino("GND", 75, 77, "gnd", **P)
    # consumo (~1,5 mA com 15 V), referência de 5 V (só acima de ~6,5 V no VCC), o RT espelhado no CT e a descarga
    peca("R_q", 8, 8, "R", ("vcc", "gnd"), 503, R=10e3)
    peca("U_ref", 8, 14, "U", ("ref_i", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "U_ref", "sinal": "u_ref", "folhas": [folha()]}), "U_ref")
    peca("R_ref", 12, 14, "R", ("ref_i", "ref"), 503, R=0.5)
    peca("U_rt", 8, 20, "U", ("rt", "gnd"), 503, type=401, uDC=V_RAMPA_TL)
    peca("I_ct", 8, 26, "I", ("gnd", "ct"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_ct", "sinal": "i_ct", "folhas": [folha()]}), "I_ct")
    peca("S_dis", 12, 26, "S", ("ct", "gnd"), 503, rON=5.0, rOFF=1e9)
    # os amplificadores de erro: os amp-ops do LM358 (1 MHz de ganho × banda, 0,3 V/µs; o amp-op do Gecko sozinho subia a
    # ~2 V/ms saturado), a saída de 0 a VCC − 1,5 V, que só puxa para cima (um diodo de cada um ao FEEDBACK); o FEEDBACK
    # puxado para baixo por 0,7 mA: o amplificador que pede o pulso mais curto manda
    peca("U_h", 30, 70, "U", ("vcc", "vh"), 503, type=401, uDC=1.5)
    for n, mais, menos, x in (("1", "p1", "m1", 16), ("2", "p2", "m2", 50)):
        amp_op(n, mais, menos, f"ea{n}", x, 40)
        peca(f"D_ea{n}", x + 18, 46, "D", (f"ea{n}", "fb"), 503, uF=0.0, rON=1.0, rOFF=1e12)
        peca(f"R_in{mais}", x + 18, 52, "R", (mais, "gnd"), 503, R=10e6); peca(f"R_in{menos}", x + 22, 52, "R", (menos, "gnd"), 503, R=10e6)
    peca("I_fb", 8, 32, "I", ("fb", "gnd"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_fb", "sinal": "i_fb", "folhas": [folha()]}), "I_fb")
    peca("R_dtc", 8, 58, "R", ("dtc", "gnd"), 503, R=10e6)
    peca("R_oc", 12, 58, "R", ("oc", "gnd"), 503, R=10e3)
    # os transistores de saída, livres: o coletor e o emissor nos pinos (0,5 V com 200 mA)
    peca("S_1", 20, 64, "S", ("c1", "e1"), 503, rON=2.5, rOFF=1e8)
    peca("S_2", 24, 64, "S", ("c2", "e2"), 503, rON=2.5, rOFF=1e8)
    # o controle, em colunas de 7 e linhas de 4
    volt("V_vcc", 36, 6, "v_vcc", "vcc", "gnd"); volt("V_ct", 36, 10, "v_ct", "ct", "gnd"); volt("V_fb", 36, 14, "v_fb", "fb", "gnd")
    volt("V_dtc", 36, 18, "v_dtc", "dtc", "gnd"); volt("V_oc", 36, 22, "v_oc", "oc", "gnd")
    bloco("A_rt", 36, 26, "AMP", saida="i_rt")
    ok(api("editor/mede", {"nome": "A_rt", "tipo": "I", "componente": "U_rt", "folhas": [folha()]}), "A_rt")
    for nome, y, rot, v in (("REF_pk", 30, "ref_pk", V_RAMPA_TL), ("REF_vl", 34, "ref_vl", 0.02), ("REF_dtc", 38, "ref_dtc", -V_DTC_TL),
                            ("REF_fb", 42, "ref_fb", V_FB_TL), ("REF_uv", 46, "ref_uv", V_UVLO_TL), ("REF_oc", 50, "ref_oc", 2.5),
                            ("REF_meio", 54, "ref_meio", 0.5), ("REF_1e5", 58, "ref_1e5", 1.5), ("REF_ifb", 62, "i_fb", 0.7e-3)):
        bloco(nome, 36, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    bloco("GAIN_ct", 43, 6, "GAIN", saida="i_ct", entradas=("i_rt",), r0=-K_TL)   # a corrente do U_rt sai do + : o sinal troca
    bloco("CMP_pk", 43, 10, "GE", saida="pk", entradas=("v_ct", "ref_pk"))
    bloco("CMP_vl", 43, 14, "GT", saida="vl", entradas=("ref_vl", "v_ct"))
    bloco("SUB_dtc", 43, 18, "SUB", saida="ldtc", entradas=("v_dtc", "ref_dtc"))
    bloco("SUB_fb", 43, 22, "SUB", saida="lfb", entradas=("v_fb", "ref_fb"))
    bloco("CMP_uv", 43, 26, "GT", saida="uv", entradas=("v_vcc", "ref_uv"))
    bloco("CMP_oc", 43, 30, "GT", saida="pp", entradas=("v_oc", "ref_oc"))
    bloco("NOT_vl", 50, 6, "NOT", saida="nvl", entradas=("vl",))
    bloco("CMP_dtc", 50, 10, "GT", saida="okd", entradas=("v_ct", "ldtc"))
    bloco("CMP_fb", 50, 14, "GT", saida="okf", entradas=("v_ct", "lfb"))
    bloco("GAIN_ref", 50, 18, "GAIN", saida="u_ref", entradas=("uv",), r0=5.0)
    bloco("NOT_pp", 50, 22, "NOT", saida="npp", entradas=("pp",))
    bloco("AND_hold", 57, 6, "AND", saida="hold", entradas=("clk", "nvl"))
    bloco("AND_ok", 57, 10, "AND", saida="ok1", entradas=("okd", "okf"))
    bloco("OR_clk", 64, 6, "OR", saida="clk", entradas=("pk", "hold"))
    bloco("NOT_clk", 64, 10, "NOT", saida="nclk", entradas=("clk",))
    bloco("GATE_dis", 71, 6, "GATE", entradas=("clk",))
    ok(api("editor/mede", {"nome": "GATE_dis", "tipo": "G", "componente": "S_dis", "folhas": [folha()]}), "GATE_dis")
    bloco("AND_ok2", 71, 10, "AND", saida="ok2", entradas=("ok1", "nclk"))
    bloco("AND_on", 78, 10, "AND", saida="on", entradas=("ok2", "uv"))
    # o flip-flop que alterna as saídas: conta as subidas do relógio e zera ao chegar em 2 (como no SG3525)
    bloco("CNT", 57, 18, "COUNTER", saida="cnt", entradas=("clk", "rcnt"))
    bloco("CMP_c1", 64, 18, "GT", saida="k1", entradas=("cnt", "ref_meio"))
    bloco("CMP_c2", 64, 22, "GT", saida="k2", entradas=("ref_1e5", "cnt"))
    bloco("CMP_rc", 64, 26, "GT", saida="rcnt", entradas=("cnt", "ref_1e5"))
    bloco("AND_s", 71, 18, "AND", saida="s", entradas=("k1", "k2"))
    bloco("NOT_s", 71, 22, "NOT", saida="ns", entradas=("s",))
    bloco("OR_q1", 78, 18, "OR", saida="sel1", entradas=("s", "npp"))
    bloco("OR_q2", 78, 22, "OR", saida="sel2", entradas=("ns", "npp"))
    bloco("AND_q1", 85, 18, "AND", saida="q1", entradas=("on", "sel1"))
    bloco("AND_q2", 85, 22, "AND", saida="q2", entradas=("on", "sel2"))
    for nome, y, ent, chave in (("GATE_1", 30, "q1", "S_1"), ("GATE_2", 34, "q2", "S_2")):
        bloco(nome, 85, y, "GATE", entradas=(ent,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave, "folhas": [folha()]}), nome)
    confere_rotulos()


# o LM2596: referência de 1,23 V; rampa interna de 0 a 1 V em 150 kHz; o amplificador de erro é uma transcondutância
# (GM_LM, corrente até ±I_EA_LM) numa rede RC por dentro (R_C_LM em série com C_C_LM, C_P_LM em paralelo; a compensação do
# chip não é publicada: valores escolhidos para o projeto típico da folha); a chave Darlington com 0,8 V + 0,12 Ω (1,16 V com
# 3 A); limite de 4,5 A de pico, ciclo a ciclo
V_REF_LM = 1.23
F_OSC_LM = 150e3
C_OSC_LM = 1e-9
GM_LM = 1e-3
I_EA_LM = 200e-6
R_C_LM = 10e3
C_C_LM = 16e-9
C_P_LM = 330e-12
I_LIM_LM = 4.5


def lm2596(vout=None):
    """O LM2596 (TO-220 de 5 pinos: 1 VIN, 2 OUTPUT, 3 GND, 4 FB, 5 ON/OFF): regulador buck de 3 A com a chave dentro,
    150 kHz. vout None é o ajustável (o FB direto no amplificador de erro); 3,3, 5 ou 12 são as versões fixas (o FB vai a
    um divisor de dentro, 1 kΩ embaixo). Bloco 6 × 4, folha 60 × 40: à esquerda VIN e ON/OFF, à direita OUTPUT e FB,
    embaixo GND."""
    sub_grande(6, 4, 60, 40)
    P = dict(sx=60, sy=40)
    pino("VIN", 3, 15, "vin", **P); pino("ONOFF", 3, 25, "onoff", **P)
    pino("OUTPUT", 57, 15, "out", **P); pino("FB", 57, 25, "fb", **P)
    pino("GND", 30, 37, "gnd", **P)
    # consumo: ~80 µA desligado (ON/OFF alto), ~5 mA ligado (com 12 V)
    peca("R_qs", 6, 6, "R", ("vin", "gnd"), 503, R=150e3)
    peca("S_q", 10, 6, "S", ("vin", "q"), 503, rON=1.0, rOFF=1e9); peca("R_q", 14, 6, "R", ("q", "gnd"), 503, R=2.4e3)
    peca("R_onoff", 6, 12, "R", ("onoff", "gnd"), 503, R=500e3)
    # a chave: 0,8 V + 0,12 Ω
    peca("S_sw", 18, 6, "S", ("vin", "x"), 503, rON=1e-3, rOFF=1e9)
    peca("D_sw", 22, 6, "D", ("x", "out"), 503, uF=0.8, rON=0.12, rOFF=1e9)
    # o FB: o ajustável direto (10 nA de entrada); o fixo por um divisor de dentro
    if vout is None:
        peca("R_fb", 26, 6, "R", ("fb", "gnd"), 503, R=100e6)
        fbi = "fb"
    else:
        peca("R_ft", 26, 6, "R", ("fb", "fbi"), 503, R=1e3 * (vout / V_REF_LM - 1)); peca("R_fbb", 30, 6, "R", ("fbi", "gnd"), 503, R=1e3)
        fbi = "fbi"
    # o oscilador: 150 µA num capacitor de 1 nF de dentro (0 a 1 V em 1/150 kHz), descarregado ao chegar a 1 V
    peca("I_osc", 6, 18, "I", ("gnd", "osc"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_osc", "sinal": "i_osc", "folhas": [folha()]}), "I_osc")
    peca("C_osc", 10, 18, "C", ("osc", "gnd"), 503, C=C_OSC_LM)
    peca("S_osc", 14, 18, "S", ("osc", "gnd"), 503, rON=5.0, rOFF=1e9)
    # o amplificador de erro: uma corrente gm·(1,23 − FB) na rede de compensação, presa entre 0 e 1,1 V (logo acima da
    # rampa: com mais, ela subia na partida, no limite de corrente, e a saída passava ~12% do alvo)
    peca("I_ea", 18, 18, "I", ("gnd", "comp"), 503)
    ok(api("editor/fonte_sinal", {"nome": "I_ea", "sinal": "i_ea", "folhas": [folha()]}), "I_ea")
    peca("R_c", 22, 18, "R", ("comp", "cz"), 503, R=R_C_LM); peca("C_c", 26, 18, "C", ("cz", "gnd"), 503, C=C_C_LM)
    peca("C_p", 30, 18, "C", ("comp", "gnd"), 503, C=C_P_LM)
    peca("U_h", 34, 18, "U", ("vh", "gnd"), 503, type=401, uDC=1.1)
    peca("D_hi", 38, 18, "D", ("comp", "vh"), 503, uF=0.0, rON=1.0, rOFF=1e12)
    peca("D_lo", 42, 18, "D", ("gnd", "comp"), 503, uF=0.0, rON=1.0, rOFF=1e12)
    # o controle, em colunas de 7 e linhas de 4
    volt("V_fb", 6, 26, "v_fbi", fbi, "gnd"); volt("V_osc", 6, 30, "v_osc", "osc", "gnd"); volt("V_comp", 6, 34, "v_comp", "comp", "gnd")
    volt("V_onoff", 13, 26, "v_onoff", "onoff", "gnd")
    bloco("A_sw", 13, 30, "AMP", saida="i_sw")
    ok(api("editor/mede", {"nome": "A_sw", "tipo": "I", "componente": "D_sw", "folhas": [folha()]}), "A_sw")
    for nome, x, y, rot, v in (("REF_v", 20, 26, "ref_v", V_REF_LM), ("REF_pk", 20, 30, "ref_pk", 1.0), ("REF_vl", 20, 34, "ref_vl", 0.02),
                               ("REF_on", 27, 26, "ref_on", 1.3), ("REF_lim", 27, 30, "ref_lim", I_LIM_LM),
                               ("REF_osc", 27, 34, "i_osc", C_OSC_LM * 1.0 * F_OSC_LM)):
        bloco(nome, x, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    bloco("SUB_e", 34, 26, "SUB", saida="e", entradas=("ref_v", "v_fbi"))
    bloco("GAIN_e", 34, 30, "GAIN", saida="ie1", entradas=("e",), r0=GM_LM)
    bloco("LIM_e", 34, 34, "LIMIT", saida="ie2", entradas=("ie1",), min=-I_EA_LM, max=I_EA_LM)
    bloco("CMP_pk", 41, 26, "GE", saida="pk", entradas=("v_osc", "ref_pk"))
    bloco("CMP_vl", 41, 30, "GT", saida="vl", entradas=("ref_vl", "v_osc"))
    bloco("CMP_on", 41, 34, "GT", saida="en", entradas=("ref_on", "v_onoff"))
    bloco("NOT_vl", 48, 26, "NOT", saida="nvl", entradas=("vl",))
    bloco("AND_hold", 48, 30, "AND", saida="hold", entradas=("clk", "nvl"))
    bloco("OR_clk", 48, 34, "OR", saida="clk", entradas=("pk", "hold"))
    bloco("GATE_osc", 55, 26, "GATE", entradas=("clk",))
    ok(api("editor/mede", {"nome": "GATE_osc", "tipo": "G", "componente": "S_osc", "folhas": [folha()]}), "GATE_osc")
    bloco("GATE_q", 55, 30, "GATE", entradas=("en",))
    ok(api("editor/mede", {"nome": "GATE_q", "tipo": "G", "componente": "S_q", "folhas": [folha()]}), "GATE_q")
    # a corrente do amplificador só com o regulador ligado (desligado, a rede descarrega pelo D_lo... e pelo zero dela)
    bloco("MUL_ea", 34, 38, "MUL", saida="i_ea", entradas=("ie2", "en"))
    # o PWM: liga com o COMP acima da rampa e sem o limite de corrente (travado até o próximo ciclo); com o COMP no teto
    # (acima da rampa toda), 100% (a queda: a entrada perto da saída)
    bloco("CMP_pwm", 41, 38, "GT", saida="pwm", entradas=("v_comp", "v_osc"))
    bloco("CMP_lim", 48, 38, "GT", saida="ilim", entradas=("i_sw", "ref_lim"))
    bloco("NOT_clk", 20, 38, "NOT", saida="nclk", entradas=("clk",))
    bloco("AND_lh", 27, 38, "AND", saida="lh", entradas=("lim", "nclk"))
    bloco("OR_lim", 13, 38, "OR", saida="lim", entradas=("ilim", "lh"))
    bloco("NOT_lim", 6, 38, "NOT", saida="nlim", entradas=("lim",))
    bloco("AND_2", 55, 38, "AND", saida="g2", entradas=("pwm", "nlim"))
    bloco("AND_3", 52, 22, "AND", saida="g3", entradas=("g2", "en"))
    bloco("GATE_sw", 45, 22, "GATE", entradas=("g3",))
    ok(api("editor/mede", {"nome": "GATE_sw", "tipo": "G", "componente": "S_sw", "folhas": [folha()]}), "GATE_sw")
    confere_rotulos()


def ci_lm2596_adj():
    lm2596(None)


def ci_lm2596_33():
    lm2596(3.3)


def ci_lm2596_50():
    lm2596(5.0)


def ci_lm2596_12():
    lm2596(12.0)


# o IRS2153D: o oscilador do 555 (o RT, ligado ao VCC ou ao COM, carrega e descarrega o CT entre 1/3 e 2/3 do VCC), com um
# atraso de comparador de T_CMP_IRS. A folha: 19 kHz com 36,5 kΩ e 93 kHz com 7,15 kΩ (1 nF), ou seja, um período de
# 1,427·RT·CT + 0,55 µs: os limiares efetivos um pouco além de 1/3 e 2/3 (K_CT_IRS: ln((1 − K)/K) = 0,7135) e um atraso curto, os dois ajustados nas duas medidas
K_CT_IRS = 0.3289
T_CMP_IRS = 0.06e-6


def irs2153(td):
    """O IRS2153D / IRS21531D (DIP-8: 1 VCC, 2 RT, 3 CT, 4 COM, 5 LO, 6 VS, 7 HO, 8 VB): oscilador e driver de meia ponte
    de 600 V, 50% com tempo morto td (1,1 ou 0,6 µs), UVLO de 11/9 V, zener de 15,4 V no VCC, desligamento pelo CT abaixo de
    1/6 do VCC e o FET de bootstrap de dentro. Bloco 6 × 5, folha 60 × 50: à esquerda VCC, RT, CT, COM; à direita VB, HO,
    VS, LO."""
    sub_grande(6, 5, 60, 50)
    P = dict(sx=60, sy=50)
    pino("VCC", 3, 15, "vcc", **P); pino("RT", 3, 25, "rt", **P); pino("CT", 3, 35, "ct", **P); pino("COM", 3, 45, "gnd", **P)
    pino("VB", 57, 15, "vb", **P); pino("HO", 57, 25, "ho", **P); pino("VS", 57, 35, "vs", **P); pino("LO", 57, 45, "lo", **P)
    # o VCC: o zener de 15,4 V (com 5 mA), 130 µA antes do UVLO, mais ~0,8 mA ligado; o VB: 60 µA
    peca("D_z", 6, 6, "D", ("vcc", "gnd"), 503, uF=15.3, rON=20.0, rOFF=1e9)
    peca("R_q0", 10, 6, "R", ("vcc", "gnd"), 503, R=69e3)
    peca("S_q", 14, 6, "S", ("vcc", "q"), 503, rON=1.0, rOFF=1e9); peca("R_q", 18, 6, "R", ("q", "gnd"), 503, R=17.5e3)
    peca("R_qb", 22, 6, "R", ("vb", "vs"), 503, R=230e3)
    # o RT: ligado ao VCC (carga do CT) ou ao COM (descarga), 100 Ω de cada lado; o CT puxado para baixo no UVLO (0,3 mA com 7 V)
    peca("S_rth", 6, 12, "S", ("vcc", "rt"), 503, rON=100.0, rOFF=1e9); peca("S_rtl", 10, 12, "S", ("rt", "gnd"), 503, rON=100.0, rOFF=1e9)
    peca("S_ctuv", 14, 12, "S", ("ct", "gnd"), 503, rON=23e3, rOFF=1e9)
    peca("R_ct", 18, 12, "R", ("ct", "gnd"), 503, R=1e9)
    # as saídas: 180 mA de fonte e 260 mA de dreno com 14 V (~70 e ~50 Ω)
    peca("S_lh", 6, 18, "S", ("vcc", "lo"), 503, rON=70.0, rOFF=1e9); peca("S_ll", 10, 18, "S", ("lo", "gnd"), 503, rON=50.0, rOFF=1e9)
    peca("S_hh", 14, 18, "S", ("vb", "ho"), 503, rON=70.0, rOFF=1e9); peca("S_hl", 18, 18, "S", ("ho", "vs"), 503, rON=50.0, rOFF=1e9)
    # o FET de bootstrap: do VCC ao VB com o LO ligado (13,7 V no VB; ~55 mA com o capacitor vazio, 12 mA com 10 V)
    peca("S_bt", 22, 18, "S", ("vcc", "xb"), 503, rON=1.0, rOFF=1e9); peca("D_bt", 26, 18, "D", ("xb", "vb"), 503, uF=0.3, rON=300.0, rOFF=1e9)
    # o controle, em colunas de 7 e linhas de 4
    volt("V_vcc", 6, 24, "v_vcc", "vcc", "gnd"); volt("V_ct", 6, 28, "v_ct", "ct", "gnd"); volt("V_bs", 6, 32, "v_bs", "vb", "vs")
    for nome, y, rot, v in (("REF_on", 36, "ref_on", 11.0), ("REF_off", 40, "ref_off", 9.0), ("REF_bon", 44, "ref_bon", 9.0)):
        bloco(nome, 6, y, "SIGNAL", saida=rot, type=402, amplMAX=0.0, offset=v, f=50.0)
    bloco("REF_boff", 13, 24, "SIGNAL", saida="ref_boff", type=402, amplMAX=0.0, offset=8.0, f=50.0)
    bloco("GAIN_lo", 13, 28, "GAIN", saida="v_lo3", entradas=("v_vcc",), r0=K_CT_IRS)
    bloco("GAIN_hi", 13, 32, "GAIN", saida="v_hi3", entradas=("v_vcc",), r0=1 - K_CT_IRS)
    bloco("GAIN_sd", 13, 36, "GAIN", saida="v_sd6", entradas=("v_vcc",), r0=1 / 6)
    # o UVLO do VCC (11/9 V) e o do VB (9/8 V), com histerese
    bloco("CMP_on", 13, 40, "GT", saida="c_on", entradas=("v_vcc", "ref_on"))
    bloco("CMP_off", 13, 44, "GT", saida="c_off", entradas=("v_vcc", "ref_off"))
    bloco("AND_en", 20, 24, "AND", saida="en_h", entradas=("en", "c_off"))
    bloco("OR_en", 20, 28, "OR", saida="en", entradas=("c_on", "en_h"))
    bloco("CMP_bon", 20, 32, "GT", saida="b_on", entradas=("v_bs", "ref_bon"))
    bloco("CMP_boff", 20, 36, "GT", saida="b_off", entradas=("v_bs", "ref_boff"))
    bloco("AND_ben", 20, 40, "AND", saida="ben_h", entradas=("ben", "b_off"))
    bloco("OR_ben", 20, 44, "OR", saida="ben", entradas=("b_on", "ben_h"))
    # o oscilador: o flip-flop do RT (liga abaixo de 1/3, desliga acima de 2/3), cada comparador com o seu atraso
    bloco("CMP_lo", 27, 24, "GT", saida="c_lo", entradas=("v_lo3", "v_ct"))
    bloco("CMP_hi", 27, 28, "GT", saida="c_hi", entradas=("v_ct", "v_hi3"))
    bloco("DLY_lo", 27, 32, "DELAY", saida="s_osc", entradas=("c_lo",), T=T_CMP_IRS)
    bloco("DLY_hi", 27, 36, "DELAY", saida="r_osc", entradas=("c_hi",), T=T_CMP_IRS)
    bloco("NOT_r", 27, 40, "NOT", saida="nr_osc", entradas=("r_osc",))
    bloco("AND_q", 27, 44, "AND", saida="q_h", entradas=("osc", "nr_osc"))
    bloco("OR_q", 34, 24, "OR", saida="osc", entradas=("s_osc", "q_h"))
    bloco("AND_rt", 34, 28, "AND", saida="rth", entradas=("osc", "en"))
    bloco("NOT_rt", 34, 32, "NOT", saida="rtl", entradas=("rth",))
    bloco("NOT_en", 34, 36, "NOT", saida="uv", entradas=("en",))
    # o desligamento: o CT abaixo de 1/6 do VCC; as saídas: o LO na carga do CT, o HO na descarga, cada uma td depois
    bloco("CMP_sd", 34, 40, "GT", saida="sd", entradas=("v_sd6", "v_ct"))
    bloco("NOT_sd", 34, 44, "NOT", saida="nsd", entradas=("sd",))
    bloco("DLY_l", 41, 24, "DELAY", saida="rth_d", entradas=("rth",), T=td)
    bloco("DLY_h", 41, 28, "DELAY", saida="rtl_d", entradas=("rtl",), T=td)
    bloco("AND_l1", 41, 32, "AND", saida="l1", entradas=("rth", "rth_d"))
    bloco("AND_h1", 41, 36, "AND", saida="h1", entradas=("rtl", "rtl_d"))
    bloco("AND_ok", 41, 40, "AND", saida="ok", entradas=("en", "nsd"))
    bloco("AND_lo", 48, 24, "AND", saida="lo_on", entradas=("l1", "ok"))
    bloco("AND_h2", 48, 28, "AND", saida="h2", entradas=("h1", "ok"))
    bloco("AND_ho", 48, 32, "AND", saida="ho_on", entradas=("h2", "ben"))
    bloco("NOT_lo", 48, 36, "NOT", saida="lo_off", entradas=("lo_on",))
    bloco("NOT_ho", 48, 40, "NOT", saida="ho_off", entradas=("ho_on",))
    for nome, x, y, ent, chave in (("GATE_rth", 55, 24, "rth", "S_rth"), ("GATE_rtl", 55, 28, "rtl", "S_rtl"), ("GATE_uv", 55, 32, "uv", "S_ctuv"),
                                   ("GATE_q", 55, 36, "en", "S_q"), ("GATE_lh", 55, 40, "lo_on", "S_lh"), ("GATE_ll", 55, 44, "lo_off", "S_ll"),
                                   ("GATE_hh", 48, 44, "ho_on", "S_hh"), ("GATE_hl", 41, 44, "ho_off", "S_hl"), ("GATE_bt", 13, 20, "lo_on", "S_bt")):
        bloco(nome, x, y, "GATE", entradas=(ent,))
        ok(api("editor/mede", {"nome": nome, "tipo": "G", "componente": chave, "folhas": [folha()]}), nome)
    confere_rotulos()


def ci_irs2153d():
    irs2153(1.1e-6)


def ci_irs21531d():
    irs2153(0.6e-6)


# o TL072 / TL082 (a folha da TI, ±15 V, encapsulamento PDIP): 3 MHz de banda, 20 V/µs de slew, a saída até 1,5 V de cada
# trilho (±13,5 V com 10 kΩ) e 1,4 mA por amp-op. O ganho em malha aberta: 30 V/mV (a folha: 25 mín., 200 típ.); com os
# 200 típicos o limite de dentro (slew × τ) passa de 2·10⁵ V e o Gecko perde a estabilidade das chaves
GANHO_TL, F_POLO_TL, SR_TL = 3e4, 100.0, 20e6


def tl07x():
    """O TL072 / TL082 (DIP-8: 1 1OUT, 2 1IN−, 3 1IN+, 4 VCC−, 5 2IN+, 6 2IN−, 7 2OUT, 8 VCC+): dois amp-ops de entrada JFET,
    de fonte dupla. Bloco 8 × 6, folha 80 × 60: à esquerda as entradas, à direita VCC+, as saídas e VCC−. O polo e o seguidor
    se referem ao VCC− (um nó firme: a corrente do polo e a da carga voltam por ele); por isso a saída parte do piso
    (VCC− + 1,5 V) e chega ao ponto de trabalho em ~1 µs."""
    sub_grande(8, 6, 80, 60)
    P = dict(sx=80, sy=60)
    pino("1IN+", 3, 15, "p1", **P); pino("1IN-", 3, 25, "m1", **P); pino("2IN+", 3, 35, "p2", **P); pino("2IN-", 3, 45, "m2", **P)
    pino("VCC+", 77, 15, "vcc", **P); pino("1OUT", 77, 25, "o1", **P); pino("2OUT", 77, 35, "o2", **P); pino("VCC-", 77, 45, "vee", **P)
    peca("U_h", 60, 50, "U", ("vcc", "vh"), 503, type=401, uDC=1.5)
    peca("U_l", 56, 50, "U", ("vl", "vee"), 503, type=401, uDC=1.5)
    peca("R_q", 72, 50, "R", ("vcc", "vee"), 503, R=30.0 / 2.8e-3)
    c_p = 1 / (2 * math.pi * F_POLO_TL * 1e9); u = SR_TL * 1e9 * c_p
    amp_op(1, "p1", "m1", "o1", 22, 8, ganho=GANHO_TL, c_p=c_p, u_lim=u, baixo="vl", ref="vee", fp2=3e3, u2=2e4)
    amp_op(2, "p2", "m2", "o2", 50, 8, ganho=GANHO_TL, c_p=c_p, u_lim=u, baixo="vl", ref="vee", fp2=3e3, u2=2e4)
    confere_rotulos()


def ci_tl072():
    tl07x()


def ci_tl082():
    tl07x()


# o LM324 (a folha da TI SLOS066AE, o LM324 sem letra): o mesmo amp-op do LM358, mais rápido: 1,2 MHz de banda e 0,5 V/µs,
# ganho de 100 V/mV, a saída até o VCC − 1,5 V e 0,7 mA no chip todo com 5 V
C_P_324 = 1 / (2 * math.pi * 12.0 * 1e9)     # o polo de 12 Hz: 10⁵ · 12 Hz = 1,2 MHz
U_LIM_324 = 0.5e6 * 1e9 * C_P_324            # 0,5 V/µs = U / (1 GΩ · C)


def ci_lm324():
    """O LM324 (DIP-14: 1 1OUT, 2 1IN−, 3 1IN+, 4 VCC, 5 2IN+, 6 2IN−, 7 2OUT, 8 3OUT, 9 3IN−, 10 3IN+, 11 GND, 12 4IN+,
    13 4IN−, 14 4OUT): quatro amp-ops de fonte simples. Bloco 8 × 10, folha 80 × 100: à esquerda as oito entradas, à direita
    o VCC, as quatro saídas e o GND."""
    sub_grande(8, 10, 80, 100)
    P = dict(sx=80, sy=100)
    for n in range(1, 5):
        pino(f"{n}IN+", 3, 20 * n - 5, f"p{n}", **P); pino(f"{n}IN-", 3, 20 * n + 5, f"m{n}", **P)
        pino(f"{n}OUT", 77, 10 * n + 15, f"o{n}", **P)
    pino("VCC", 77, 15, "vcc", **P); pino("GND", 77, 65, "gnd", **P)
    peca("U_h", 66, 92, "U", ("vcc", "vh"), 503, type=401, uDC=1.5)
    peca("R_q", 70, 92, "R", ("vcc", "gnd"), 503, R=5.0 / 0.7e-3)
    for n, (x, y) in enumerate(((22, 8), (50, 8), (22, 50), (50, 50)), 1):
        amp_op(n, f"p{n}", f"m{n}", f"o{n}", x, y, c_p=C_P_324, u_lim=U_LIM_324)
    confere_rotulos()


def ci_lm339():
    """O LM339 (DIP-14, a numeração da TI: 1 1OUT, 2 2OUT, 3 VCC, 4 2IN−, 5 2IN+, 6 1IN−, 7 1IN+, 8 3IN−, 9 3IN+, 10 4IN−,
    11 4IN+, 12 GND, 13 4OUT, 14 3OUT; outros fabricantes trocam os nomes dos canais 1 e 2, mas os pinos são os mesmos):
    quatro comparadores com saída em coletor aberto, como o LM393. Bloco 8 × 10, folha 80 × 100."""
    sub_grande(8, 10, 80, 100)
    P = dict(sx=80, sy=100)
    for n in range(1, 5):
        pino(f"{n}IN+", 3, 20 * n - 5, f"p{n}", **P); pino(f"{n}IN-", 3, 20 * n + 5, f"m{n}", **P)
        pino(f"{n}OUT", 77, 10 * n + 15, f"o{n}", **P)
    pino("VCC", 77, 15, "vcc", **P); pino("GND", 77, 65, "gnd", **P)
    # consumo (0,8 mA com 5 V nos quatro) e as entradas (10 GΩ ao GND só para não ficarem soltas)
    peca("R_q", 8, 8, "R", ("vcc", "gnd"), 503, R=5.0 / 0.8e-3)
    for k, r in enumerate(f"{t}{n}" for n in range(1, 5) for t in "pm"):
        peca(f"R_{r}", 8 + 4 * k, 92, "R", (r, "gnd"), 503, R=1e10)
    # cada saída: uma chave de 37,5 Ω do OUT ao GND (150 mV com 4 mA), fechada com a entrada + abaixo da −, 0,3 µs depois
    # (o tempo de resposta com sinal grande; com 5 mV de sobretensão o chip leva ~1,3 µs)
    for n in range(1, 5):
        y = 18 * n - 10
        peca(f"S_o{n}", 46 + 6 * (n - 1), 92, "S", (f"o{n}", "gnd"), 503, rON=37.5, rOFF=1e9)
        volt(f"V_p{n}", 36, y, f"v_p{n}", f"p{n}", "gnd"); volt(f"V_m{n}", 36, y + 4, f"v_m{n}", f"m{n}", "gnd")
        bloco(f"CMP_{n}", 43, y, "GT", saida=f"lo{n}", entradas=(f"v_m{n}", f"v_p{n}"))
        bloco(f"DLY_{n}", 50, y, "DELAY", saida=f"g{n}", entradas=(f"lo{n}",), T=0.3e-6)
        bloco(f"GATE_{n}", 57, y, "GATE", entradas=(f"g{n}",))
        ok(api("editor/mede", {"nome": f"GATE_{n}", "tipo": "G", "componente": f"S_o{n}", "folhas": [folha()]}), f"GATE_{n}")
    confere_rotulos()


CIS = {"CHAVE": ci_chave, "BOTAO": ci_botao, "LED": ci_led, "RVAR": ci_rvar, "555": ci_555, "SG3525": ci_sg3525, "PC817": ci_pc817, "TL431": ci_tl431, "UC3843": ci_uc3843, "IR2110": ci_ir2110, "LM317": ci_lm317, "7805": ci_7805, "74HC00": ci_74hc00, "74HC02": ci_74hc02, "74HC04": ci_74hc04, "74HC08": ci_74hc08, "74HC14": ci_74hc14, "74HC32": ci_74hc32, "74HC86": ci_74hc86, "74HC74": ci_74hc74, "TLP250": ci_tlp250, "IR2104": ci_ir2104, "TC4420": ci_tc4420, "LM358": ci_lm358, "LM393": ci_lm393, "ACS712-05B": ci_acs712_05b, "ACS712-20A": ci_acs712_20a, "ACS712-30A": ci_acs712_30a, "AMC1301": ci_amc1301, "TCA785": ci_tca785, "MOC3021": ci_moc3021, "MOC3041": ci_moc3041, "TL494": ci_tl494, "LM2596-ADJ": ci_lm2596_adj, "LM2596-3V3": ci_lm2596_33, "LM2596-5V": ci_lm2596_50, "LM2596-12V": ci_lm2596_12, "IRS2153D": ci_irs2153d, "IRS21531D": ci_irs21531d, "TL072": ci_tl072, "TL082": ci_tl082, "LM324": ci_lm324, "LM339": ci_lm339, "7812": ci_7812, "7815": ci_7815, "7905": ci_7905, "LM337": ci_lm337, "UC3842": ci_uc3842, "UC3844": ci_uc3844, "UC3845": ci_uc3845, "HCPL-3120": ci_hcpl3120, "4N35": ci_4n35, "6N137": ci_6n137, "INA240A1": ci_ina240a1, "INA240A2": ci_ina240a2, "INA240A3": ci_ina240a3, "INA240A4": ci_ina240a4, "MC34063": ci_mc34063, "POT": ci_pot}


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
