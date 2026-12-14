"""Monta os CIs do MaiSim (a categoria "CI" da paleta): cada um é um subcircuito feito de peças do Gecko, com os pinos do
chip, guardado em ci/<id>.ipes e entregue a todo mundo com o MaiSim. Plano: ~/maisim-workspace/biblioteca-cis/PLANO.md.

Na instância de teste (7201): monta o CI dentro de um SUBCIRCUIT, salva na biblioteca de teste e, com --ci, copia para
ci/ do repositório, com a marca que identifica o CI (uma caixa de texto "MaiSim CI: <id>" dentro da folha dele).
    python3 ci_monta.py [555] [--ci]

O 555 (modelo comportamental, a partir do diagrama de blocos do datasheet; texto e desenho nossos):
- divisor interno de 3 × 5 kΩ entre VCC e GND: o pino CTRL (5) é o nó de 2/3 de VCC; o nó de baixo, 1/3;
- comparador de cima: THR (6) > CTRL zera o flip-flop; comparador de baixo: TRIG (2) < 1/3 de VCC liga (o TRIG manda
  quando os dois pedem ao mesmo tempo, como no chip); RESET (4) abaixo de 0,7 V zera e manda em tudo;
- flip-flop SR em portas lógicas (a realimentação do Gecko guarda o estado de um passo para o outro);
- saída (3): fonte controlada com Q·(VCC − 1,5 V) e 5 Ω em série; descarga (7): chave de 10 Ω para o GND com a saída
  em nível baixo;
- corrente de repouso: ~3 mA em 5 V e ~10 mA em 15 V (o divisor e um resistor de 1,67 kΩ);
- entradas com 100 MΩ para o GND (THR, TRIG: ~0,1 µA, como a corrente de entrada do chip); RESET com 1 MΩ para o VCC (aberto conta como ligado ao VCC).
As medidas internas (os voltímetros) não vão para o Scope nem para o controle: o servidor pula a folha de um CI."""
import gzip, json, re, shutil, sys, urllib.request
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


def pino(nome, x, y, rotulo):
    """Um pino do chip: o terminal na borda da folha (o lado da borda é o lado do pino no bloco) e um toco de fio com o
    rótulo do nó de dentro."""
    cmd("CREATE", f"{SUB}#CIRCUIT_TERMINAL.{nome}", x, y, "CIRCUIT_TERMINAL")
    cmd("RENAME", f"{SUB}#CIRCUIT_TERMINAL.{nome}", nome)
    e = next(e for e in api("editor/estado")["folhas"][folha()]["elementos"] if e["nome"] == nome)
    px, py = e["terminais"][0]["x"], e["terminais"][0]["y"]
    dx, dy = (2 if px <= 1 else -2 if px >= 49 else 0), (2 if py <= 2 else -2 if py >= 39 else 0)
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


def confere_rotulos():
    """Nenhum rótulo mudou ao montar: pinos que se tocam viram o mesmo nó e o editor iguala os rótulos (uma saída
    aparece em dois blocos)."""
    els = [e for e in api("editor/estado")["folhas"][folha()]["elementos"] if e["dom"] == "CONTROL" and e["saidas"]]
    for e in els:
        outros = [x["nome"] for x in els if x["nome"] != e["nome"] and e["saidas"][0] in x["saidas"]]
        if e["saidas"][0] and outros:
            sys.exit(f"ERRO: a saída {e['saidas'][0]} de {e['nome']} também é de {outros}")


CIS = {"555": ci_555}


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
