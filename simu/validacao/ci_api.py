"""Os CIs do MaiSim (a aba "CI" da paleta; ci/<id>.ipes, montados pelo ci_monta.py) na instância de teste (7201): o
catálogo (/ci) com os pinos do chip; pôr o 555 (U1, U2…, reconhecido pela marca de dentro; a cópia colada é o próximo U); o 555 contra a teoria
(astável: f ≈ 1,44/((R1 + 2·R2)·C) e a razão cíclica; o capacitor entre 1/3 e 2/3 de VCC; monoestável: 1,1·R·C; RESET
baixo segura a saída; a corrente de repouso de ~3 mA em 5 V e ~10 mA em 15 V); as medidas de dentro fora do Scope; o
CI continua reconhecido depois de salvar e reabrir e depois de salvar na biblioteca; o desfazer tira o CI; e o contexto
da IA diz o CI e os pinos, sem as peças de dentro. O SG3525 contra a teoria: o oscilador (f ≈ 1/(CT·(0,7·RT + 3·RD)), o CT
entre 0,9 e 3,3 V), o VREF de 5,1 V, as saídas A e B alternadas na metade da frequência e a largura do pulso pelo COMP, a
subida do SS (50 µA/C), o SYNC puxando o oscilador, o SD e a subtensão desligando as saídas."""
import gzip, json, os, sys, time, urllib.request
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _servidor import ambiente  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
ENV = ambiente()
B = f"http://127.0.0.1:{ENV.get('MAISIM_PORTA_SIMU', '7201')}/maisim/simu/"
DADOS = Path(ENV.get("MAISIM_DADOS", str(Path.home() / ".cache/maisim_teste")))
CONF = Path(ENV.get("MAISIM_CLAUDE_DIR", str(DADOS / "claude-maisim")))   # onde a IA de mentira lê o cenário


def api(rota, corpo=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Content-Type": "application/json", "X-MaiSim": "1"})   # como a página (a IA só atende a ela)
    try:
        return json.loads(urllib.request.urlopen(req, timeout=600).read())
    except urllib.error.HTTPError as e:
        return {"ERRO": e.code, **json.loads(e.read() or b"{}")}


falhas = total = 0


def ok(c, t):
    global falhas, total
    total += 1
    print(("OK   " if c else "FALHA"), t)
    falhas += (not c)


def cmd(op, *a):
    r = api("editor/cmd", {"op": op, "args": list(a)})
    assert not r.get("ERRO") and not r.get("erro"), (op, a, r)
    return r


def els(folha="0"):
    return {e["nome"]: e for e in api("editor/estado")["folhas"][folha]["elementos"]}


def poe_ci(x=20, y=10, id_="555"):
    r = api("editor/ci", {"acao": "inserir", "id": id_, "x": x, "y": y, "folha": "0"})
    assert "ERRO" not in r, r
    return r["inserido"]


def liga(nome, rotulos):
    """Os rótulos de fora de cada pino do CI ({pino: rótulo})."""
    for k, t in enumerate(els()[nome]["terminais"]):
        cmd("INNODE", nome, k, rotulos.get(t["interno"], "NIX_NIX_NIX"))


def peca(nome, tipo, a, b, x, **par):
    cmd("CREATE", nome, x, 30, tipo)
    for k, v in par.items():
        cmd("SETP", nome, k, v)
    cmd("INNODE", nome, 0, a)
    cmd("OUTNODE", nome, 0, b)


def volt(nome, rotulo, a, b, x):
    cmd("CREATE", nome, x, 40, "VOLT")
    cmd("OUTNODE", nome, 0, rotulo)
    api("editor/mede", {"nome": nome, "tipo": "V", "no1": a, "no2": b})


def roda(nome, dt, tfim):
    t0 = time.time()
    r = api("editor/rodar", {"dt": repr(dt), "tfim": repr(tfim), "nome": nome, "amostras": str(int(round(tfim / dt)))})
    while r.get("estado") in ("preparando", "rodando", "pausada"):
        time.sleep(0.3)
        r = api("editor/rodada")
    arq = r.get("arquivo", "")
    z = np.load(arq if os.path.isabs(arq) else RAIZ / arq) if r.get("estado") == "fim" and arq else None
    return z, time.time() - t0, r


def bordas(t, v, nivel):
    alto = v > nivel
    return t[1:][alto[1:] & ~alto[:-1]], t[1:][~alto[1:] & alto[:-1]]


VCC = 9.0
api("editor/novo", {"modo": "descartar"})
try:
    # 1. o catálogo: o 555 com os 8 pinos, cada um com o número do chip
    cis = {c["id"]: c for c in api("ci") if not c.get("erro")}
    c = cis.get("555", {})
    ok(sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and sorted(c.get("pinos", {}).values()) == list(range(1, 9))
       and c.get("exemplo") == "exemplos/exemplo_555_astavel.ipes" and (RAIZ / c["exemplo"]).is_file(),
       f"/ci: o 555 com os pinos 1 a 8 ({c.get('pinos')}) iguais aos terminais de dentro ({c.get('terminais')}) e o exemplo")
    c = cis.get("SG3525", {})
    ok(sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and sorted(c.get("pinos", {}).values()) == list(range(1, 17))
       and c.get("exemplo") == "exemplos/exemplo_sg3525_buck.ipes" and (RAIZ / c["exemplo"]).is_file(),
       f"/ci: o SG3525 com os pinos 1 a 16 iguais aos terminais de dentro e o exemplo ({c.get('exemplo')})")
    c = cis.get("PC817", {})
    ok(sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and sorted(c.get("pinos", {}).values()) == list(range(1, 5))
       and c.get("exemplo") == "exemplos/exemplo_pc817_isolado.ipes" and (RAIZ / c["exemplo"]).is_file(),
       f"/ci: o PC817 com os pinos 1 a 4 iguais aos terminais de dentro e o exemplo ({c.get('exemplo')})")
    c = cis.get("TL431", {})
    ok(sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and sorted(c.get("pinos", {}).values()) == list(range(1, 4))
       and c.get("exemplo") == "exemplos/exemplo_tl431_shunt.ipes" and (RAIZ / c["exemplo"]).is_file(),
       f"/ci: o TL431 com os pinos 1 a 3 iguais aos terminais de dentro e o exemplo ({c.get('exemplo')})")
    for ident in ("UC3842", "UC3844", "UC3845"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"COMP": 1, "VFB": 2, "ISENSE": 3, "RTCT": 4, "GND": 5, "OUTPUT": 6, "VCC": 7, "VREF": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {}))
           and c.get("exemplo") == ("exemplos/exemplo_uc3844_flyback.ipes" if ident == "UC3844" else None),
           f"/ci: o {ident} com os pinos 1 a 8 do UC3843 e o exemplo ({c.get('exemplo')})")
    c = cis.get("UC3843", {})
    ok(sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and sorted(c.get("pinos", {}).values()) == list(range(1, 9))
       and c.get("exemplo") == "exemplos/exemplo_uc3843_boost.ipes" and (RAIZ / c["exemplo"]).is_file(),
       f"/ci: o UC3843 com os pinos 1 a 8 iguais aos terminais de dentro e o exemplo ({c.get('exemplo')})")
    c = cis.get("IR2110", {})
    ok(sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and sorted(c.get("pinos", {}).values()) == [1, 2, 3, 5, 6, 7, 9, 10, 11, 12, 13]
       and c.get("exemplo") == "exemplos/exemplo_ir2110_meia_ponte.ipes" and (RAIZ / c["exemplo"]).is_file(),
       f"/ci: o IR2110 com os pinos do chip (sem o 4, o 8 e o 14) iguais aos terminais de dentro e o exemplo ({c.get('exemplo')})")
    for ident, pinos_, ex in (("LM317", {"ADJ": 1, "OUT": 2, "IN": 3}, "exemplos/exemplo_lm317_ajustavel.ipes"), ("7805", {"IN": 1, "GND": 2, "OUT": 3}, "exemplos/exemplo_7805_fonte.ipes"),
                              ("7812", {"IN": 1, "GND": 2, "OUT": 3}, None), ("7815", {"IN": 1, "GND": 2, "OUT": 3}, "exemplos/exemplo_reguladores_simetrica.ipes"),
                              ("7905", {"GND": 1, "IN": 2, "OUT": 3}, None), ("LM337", {"ADJ": 1, "IN": 2, "OUT": 3}, "exemplos/exemplo_reguladores_simetrica.ipes")):
        c = cis.get(ident, {})
        ok(c.get("pinos") == pinos_ and sorted(c.get("terminais", [])) == sorted(pinos_) and c.get("exemplo") == ex and (ex is None or (RAIZ / ex).is_file()),
           f"/ci: o {ident} com os pinos do chip ({c.get('pinos')}) iguais aos terminais de dentro e o exemplo ({c.get('exemplo')})")
    for ident in ("74HC00", "74HC02", "74HC04", "74HC08", "74HC14", "74HC32", "74HC86", "74HC74"):
        c = cis.get(ident, {})
        pn = c.get("pinos", {})
        ok(sorted(pn.values()) == list(range(1, 15)) and pn.get("VCC") == 14 and pn.get("GND") == 7 and sorted(c.get("terminais", [])) == sorted(pn),
           f"/ci: o {ident} com os 14 pinos do chip (VCC no 14, GND no 7) iguais aos terminais de dentro")
    c = cis.get("TLP250", {})
    ok(c.get("pinos") == {"A": 2, "K": 3, "GND": 5, "VO": 6, "VCC": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_tlp250_igbt.ipes",
       f"/ci: o TLP250 com os pinos do chip ({c.get('pinos')}), o 1, o 4 e o 7 de fora, e o exemplo ({c.get('exemplo')})")
    for ident, pinos_, nc in (("HCPL-3120", {"A": 2, "K": 3, "VEE": 5, "VO": 6, "VCC": 8}, [1, 4, 7]), ("4N35", {"A": 1, "K": 2, "E": 4, "C": 5, "B": 6}, [3]),
                              ("6N137", {"A": 2, "K": 3, "GND": 5, "VO": 6, "VE": 7, "VCC": 8}, [1, 4])):
        c = cis.get(ident, {})
        ex = c.get("exemplo")
        ok(c.get("pinos") == pinos_ and sorted(c.get("terminais", [])) == sorted(pinos_) and (ex is None or (RAIZ / ex).is_file()),
           f"/ci: o {ident} com os pinos do chip ({c.get('pinos')}), {nc} de fora, e o exemplo ({ex})")
    c = cis.get("IR2104", {})
    ok(c.get("pinos") == {"VCC": 1, "IN": 2, "SD": 3, "COM": 4, "LO": 5, "VS": 6, "HO": 7, "VB": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_ir2104_meia_ponte.ipes",
       f"/ci: o IR2104 com os 8 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    c = cis.get("TC4420", {})
    ok(c.get("pinos") == {"VDD": 8, "IN": 2, "GND": 4, "OUT": 6} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_tc4420_boost.ipes",
       f"/ci: o TC4420 com os pinos do chip ({c.get('pinos')}), os repetidos de fora, e o exemplo ({c.get('exemplo')})")
    for ident in ("LM358", "LM393"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"1OUT": 1, "1IN-": 2, "1IN+": 3, "GND": 4, "2IN+": 5, "2IN-": 6, "2OUT": 7, "VCC": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_lm358_lm393_corrente.ipes",
           f"/ci: o {ident} com os 8 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    for ident, pinos in (("LM324", {"1OUT": 1, "1IN-": 2, "1IN+": 3, "VCC": 4, "2IN+": 5, "2IN-": 6, "2OUT": 7, "3OUT": 8, "3IN-": 9, "3IN+": 10, "GND": 11, "4IN+": 12, "4IN-": 13, "4OUT": 14}),
                         ("LM339", {"1OUT": 1, "2OUT": 2, "VCC": 3, "2IN-": 4, "2IN+": 5, "1IN-": 6, "1IN+": 7, "3IN-": 8, "3IN+": 9, "4IN-": 10, "4IN+": 11, "GND": 12, "4OUT": 13, "3OUT": 14})):
        c = cis.get(ident, {})
        ok(c.get("pinos") == pinos and sorted(c.get("terminais", [])) == sorted(pinos) and c.get("exemplo") == "exemplos/exemplo_lm324_lm339_pwm.ipes",
           f"/ci: o {ident} com os 14 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    for ident in ("ACS712-05B", "ACS712-20A", "ACS712-30A"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"IP+": 1, "IP-": 3, "GND": 5, "FILTER": 6, "VIOUT": 7, "VCC": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == ("exemplos/exemplo_acs712_chopper.ipes" if ident == "ACS712-20A" else None),
           f"/ci: o {ident} com os pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    for ident in ("INA240A1", "INA240A2", "INA240A3", "INA240A4"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"IN-": 1, "GND": 2, "REF2": 3, "OUT": 5, "VS": 6, "REF1": 7, "IN+": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == ("exemplos/exemplo_ina240_meia_ponte.ipes" if ident == "INA240A2" else None),
           f"/ci: o {ident} com os pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    c = cis.get("MC34063", {})
    ok(c.get("pinos") == {"SWC": 1, "SWE": 2, "TC": 3, "GND": 4, "CII": 5, "VCC": 6, "IPK": 7, "DRC": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_mc34063_buck.ipes",
       f"/ci: o MC34063 com os 8 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    c = cis.get("AMC1301", {})
    ok(c.get("pinos") == {"VDD1": 1, "INP": 2, "INN": 3, "GND1": 4, "GND2": 5, "OUTN": 6, "OUTP": 7, "VDD2": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_amc1301_shunt.ipes",
           f"/ci: o AMC1301 com os 8 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    c = cis.get("TCA785", {})
    ok(c.get("pinos") == {"GND": 1, "Q2N": 2, "QU": 3, "Q1N": 4, "VSYNC": 5, "I": 6, "QZ": 7, "VREF": 8, "R9": 9, "C10": 10, "V11": 11, "C12": 12, "L": 13, "Q1": 14, "Q2": 15, "VS": 16}
       and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_tca785_ponte.ipes",
       f"/ci: o TCA785 com os 16 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    for ident in ("MOC3021", "MOC3041"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"A": 1, "K": 2, "MT1": 4, "MT2": 6} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {}))
           and c.get("exemplo") == "exemplos/exemplo_moc_triac.ipes", f"/ci: o {ident} com os pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    c = cis.get("TL494", {})
    ok(c.get("pinos") == {"1IN+": 1, "1IN-": 2, "FEEDBACK": 3, "DTC": 4, "CT": 5, "RT": 6, "GND": 7, "C1": 8, "E1": 9, "E2": 10, "C2": 11, "VCC": 12,
                          "OUTCTRL": 13, "REF": 14, "2IN-": 15, "2IN+": 16}
       and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {})) and c.get("exemplo") == "exemplos/exemplo_tl494_buck.ipes",
       f"/ci: o TL494 com os 16 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    for ident in ("LM2596-ADJ", "LM2596-3V3", "LM2596-5V", "LM2596-12V"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"VIN": 1, "OUTPUT": 2, "GND": 3, "FB": 4, "ONOFF": 5} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {}))
           and c.get("exemplo") == ("exemplos/exemplo_lm2596_buck.ipes" if ident == "LM2596-ADJ" else None), f"/ci: o {ident} com os 5 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    for ident in ("IRS2153D", "IRS21531D"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"VCC": 1, "RT": 2, "CT": 3, "COM": 4, "LO": 5, "VS": 6, "HO": 7, "VB": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {}))
           and c.get("exemplo") == ("exemplos/exemplo_irs2153_meia_ponte.ipes" if ident == "IRS2153D" else None), f"/ci: o {ident} com os 8 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    for ident in ("TL072", "TL082"):
        c = cis.get(ident, {})
        ok(c.get("pinos") == {"1OUT": 1, "1IN-": 2, "1IN+": 3, "VCC-": 4, "2IN+": 5, "2IN-": 6, "2OUT": 7, "VCC+": 8} and sorted(c.get("terminais", [])) == sorted(c.get("pinos", {}))
           and c.get("exemplo") == ("exemplos/exemplo_tl072_filtro.ipes" if ident == "TL072" else None), f"/ci: o {ident} com os 8 pinos do chip ({c.get('pinos')}) e o exemplo ({c.get('exemplo')})")
    r = api("editor/ci", {"acao": "inserir", "id": "nada", "x": 1, "y": 1, "folha": "0"})
    ok("ERRO" in r and "nada" in r.get("erro", ""), f"um CI que não existe: erro ({r.get('erro')})")

    # 2. pôr dois: U1 e U2, reconhecidos como 555; o desfazer tira o 2º
    n1, n2 = poe_ci(), poe_ci(40, 10)
    e = els()
    ok(n1 == "U1" and n2 == "U2" and e["U1"].get("ci") == "555" and e["U2"].get("ci") == "555",
       f"dois 555: {n1} e {n2}, os dois com ci = 555 ({e['U1'].get('ci')}, {e['U2'].get('ci')})")
    d = api("editor/desfazer", {})
    ok("U2" not in els() and "U1" in els(), f"desfazer tira o U2 ({d.get('ERRO') or 'ok'})")
    # copiar e colar: a cópia continua sendo um 555 e ganha o próximo U (U2), não "U1_2"; desfazer a tira
    api("editor/grupo", {"acao": "copiar", "nomes": ["U1"], "fios": [], "folha": "0"})
    api("editor/colar", {"x": 40, "y": 10, "folha": "0"})
    e = els()
    ok(e.get("U2", {}).get("ci") == "555" and "U1_2" not in e, f"colado: {sorted(k for k in e if k.startswith('U'))}, a cópia um 555")
    api("editor/desfazer", {})

    # 3. astável: R1 1 kΩ, R2 10 kΩ, C 100 nF (f ≈ 686 Hz, D ≈ 52,4 %), CTRL com 10 nF, 1 kΩ de carga
    liga("U1", {"RESET": "vcc", "VCC": "vcc", "DIS": "dis", "THR": "thr", "TRIG": "thr", "OUT": "out", "GND": "gnd", "CTRL": "ctrl"})
    peca("U.1", "U", "vcc", "gnd", 4, uDC=VCC)
    peca("R.1", "R", "vcc", "dis", 8, R=1e3); peca("R.2", "R", "dis", "thr", 12, R=10e3)
    peca("C.1", "C", "thr", "gnd", 16, C=100e-9); peca("C.2", "C", "ctrl", "gnd", 20, C=10e-9); peca("R.3", "R", "out", "gnd", 24, R=1e3)
    volt("VOLT.1", "v_C", "thr", "gnd", 30); volt("VOLT.2", "v_out", "out", "gnd", 34)
    z, seg, r = roda("ci_astavel", 1e-6, 0.012)
    ok(z is not None, f"o astável roda ({r.get('estado')}: {r.get('erro')}; {seg:.1f} s de relógio para 12 ms com Δt = 1 µs)")
    if z is not None:
        t, vo, vc = z["t"], z["v_out"], z["v_C"]
        sobe, desce = bordas(t, vo, VCC / 2)
        sobe = sobe[sobe > 0.004]
        T = float(np.diff(sobe).mean())
        desce = desce[desce > sobe[0]][:len(sobe) - 1]
        D = float(np.mean(desce - sobe[:len(desce)])) / T
        f0, D0 = 1.44 / (21e3 * 100e-9), 11 / 21
        ok(abs(1 / T - f0) <= 0.03 * f0 and abs(D - D0) <= 0.02,
           f"astável: f = {1 / T:.1f} Hz (1,44/((R1 + 2·R2)·C) = {f0:.1f}, ±3 %); razão cíclica {D:.3f} ({D0:.3f}, ±0,02)")
        reg = t > 0.004
        ok(abs(vc[reg].min() - VCC / 3) < 0.02 * VCC and abs(vc[reg].max() - 2 * VCC / 3) < 0.02 * VCC,
           f"o capacitor entre {vc[reg].min():.3f} e {vc[reg].max():.3f} V (1/3 e 2/3 de VCC: {VCC / 3:.2f} e {2 * VCC / 3:.2f})")
        alto = vo[reg].max()
        ok(abs(alto - (VCC - 1.5) * 1e3 / 1005) < 0.05 and vo[reg].min() < 0.05,
           f"a saída: {alto:.3f} V em nível alto ((VCC − 1,5 V) com 5 Ω e 1 kΩ: {(VCC - 1.5) * 1e3 / 1005:.3f}) e {vo[reg].min():.3f} V em nível baixo")
        dentro = [k for k in z.files if k.startswith("U1") or k.startswith("Sub")]
        ok(sorted(k for k in z.files if k not in ("t", "meta")) == ["v_C", "v_out"] and not dentro,
           f"o Scope só com os sinais do circuito ({sorted(z.files)}): as medidas de dentro do CI ficam fora")

    # 4. RESET no GND: a saída fica baixa
    liga("U1", {"RESET": "gnd", "VCC": "vcc", "DIS": "dis", "THR": "thr", "TRIG": "thr", "OUT": "out", "GND": "gnd", "CTRL": "ctrl"})
    z, _, r = roda("ci_reset", 1e-6, 0.004)
    ok(z is not None and float(z["v_out"].max()) < 0.05, f"RESET no GND: a saída fica em {float(z['v_out'].max()) if z is not None else '?'} V")

    # 5. corrente de repouso: TRIG e THR no GND (saída alta, sem carga): ~3 mA em 5 V, ~10 mA em 15 V
    for k in ("R.1", "R.2", "C.1", "C.2", "R.3", "VOLT.1", "VOLT.2"):
        cmd("DELETE", k)
    liga("U1", {"RESET": "vcc", "VCC": "vcc", "DIS": "nada", "THR": "gnd", "TRIG": "gnd", "OUT": "out", "GND": "gnd", "CTRL": "ctrl"})
    cmd("CREATE", "AMP.1", 30, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_vcc")
    api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.1"})
    i = {}
    for v in (5.0, 15.0):
        cmd("SETP", "U.1", "uDC", v)
        z, _, _ = roda(f"ci_repouso_{int(v)}", 1e-6, 2e-4)
        i[v] = abs(float(z["i_vcc"][-50:].mean())) * 1e3 if z is not None else 0.0
    ok(2.7 < i[5.0] < 3.7 and 9.0 < i[15.0] < 11.0, f"corrente de repouso: {i[5.0]:.2f} mA em 5 V (~3) e {i[15.0]:.2f} mA em 15 V (~10)")

    # 6. monoestável: R 10 kΩ, C 100 nF (1,1·R·C = 1,1 ms); o TRIG cai a 0 por 50 µs aos 2 ms (fonte por sinal). Na
    # partida o TRIG ainda está em 0 V no 1º passo e o 555 dispara uma vez (o chip também): o pulso medido é o de 2 ms
    api("editor/novo", {"modo": "descartar"})
    poe_ci()
    liga("U1", {"RESET": "vcc", "VCC": "vcc", "DIS": "thr", "THR": "thr", "TRIG": "trg", "OUT": "out", "GND": "gnd", "CTRL": "ctrl"})
    peca("U.1", "U", "vcc", "gnd", 4, uDC=VCC)
    peca("R.1", "R", "vcc", "thr", 8, R=10e3); peca("C.1", "C", "thr", "gnd", 12, C=100e-9); peca("C.2", "C", "ctrl", "gnd", 16, C=10e-9)
    peca("R.3", "R", "out", "gnd", 24, R=1e3)          # uma carga: sem peça de verdade no nó, o Gecko recusa o voltímetro
    peca("U.2", "U", "trg", "gnd", 20)
    r = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "s_trg"}); assert "ERRO" not in r, r
    # o disparo: 9 V, e 0 V de 2,00 a 2,05 ms (TIME: s_trg = 9·(t < 2 ms ou t ≥ 2,05 ms))
    cmd("CREATE", "TIME.1", 4, 50, "TIME"); cmd("OUTNODE", "TIME.1", 0, "tempo")
    cmd("CREATE", "SIGNAL.1", 4, 56, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "t1")
    for k, v in (("type", 402), ("amplMAX", 0.0), ("offset", 2e-3), ("f", 50.0)):
        cmd("SETP", "SIGNAL.1", k, v)
    cmd("CREATE", "SIGNAL.2", 4, 60, "SIGNAL"); cmd("OUTNODE", "SIGNAL.2", 0, "t2")
    for k, v in (("type", 402), ("amplMAX", 0.0), ("offset", 2.05e-3), ("f", 50.0)):
        cmd("SETP", "SIGNAL.2", k, v)
    cmd("CREATE", "GT.1", 12, 50, "GT"); cmd("INNODE", "GT.1", 0, "t1"); cmd("INNODE", "GT.1", 1, "tempo"); cmd("OUTNODE", "GT.1", 0, "antes")
    cmd("CREATE", "GE.1", 12, 56, "GE"); cmd("INNODE", "GE.1", 0, "tempo"); cmd("INNODE", "GE.1", 1, "t2"); cmd("OUTNODE", "GE.1", 0, "depois")
    cmd("CREATE", "OR.1", 18, 52, "OR"); cmd("INNODE", "OR.1", 0, "antes"); cmd("INNODE", "OR.1", 1, "depois"); cmd("OUTNODE", "OR.1", 0, "alto")
    cmd("CREATE", "GAIN.1", 24, 52, "GAIN"); cmd("SETP", "GAIN.1", "r0", VCC); cmd("INNODE", "GAIN.1", 0, "alto"); cmd("OUTNODE", "GAIN.1", 0, "s_trg")
    volt("VOLT.1", "v_out", "out", "gnd", 30); volt("VOLT.2", "v_trg", "trg", "gnd", 34)
    z, _, r = roda("ci_mono", 1e-6, 0.005)
    if z is not None:
        sobe, desce = bordas(z["t"], z["v_out"], VCC / 2)
        sobe, desce = sobe[sobe > 0.0015], desce[desce > 0.0015]
        larg = float(desce[0] - sobe[0]) if len(sobe) and len(desce) else 0.0
        _, cai = bordas(z["t"], z["v_trg"], VCC / 3)
        cai = cai[cai > 0.0015]
        atraso = float(sobe[0] - cai[0]) if len(sobe) and len(cai) else 1.0
        ok(len(sobe) == 1 and len(desce) >= 1 and abs(larg - 1.1e-3) < 0.03 * 1.1e-3 and 0 <= atraso <= 5e-6,
           f"monoestável: um pulso de {larg * 1e3:.3f} ms (1,1·R·C = 1,100 ms, ±3 %) que começa {atraso * 1e6:.0f} µs depois do TRIG cair (até 5 µs: poucos passos de Δt)")
    else:
        ok(False, f"monoestável: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")

    # 7. salvar, reabrir e a biblioteca: o CI continua sendo um 555
    s = api("editor/salvar", {"nome": "ci_teste", "pasta": "circuitos", "sobrescrever": True})
    a = api("editor/abrir", {"arq": s.get("salvo", ""), "modo": "descartar"})
    ok("ERRO" not in a and els().get("U1", {}).get("ci") == "555", f"salvo e reaberto: o U1 ainda é o 555 ({s.get('salvo')})")
    b = api("editor/biblioteca", {"acao": "salvar", "nome": "U1", "folha": "0", "nome_lib": "ci_teste_lib", "sobrescrever": True})
    api("editor/novo", {"modo": "descartar"})
    i = api("editor/biblioteca", {"acao": "inserir", "nome_lib": "ci_teste_lib", "x": 10, "y": 10, "folha": "0"})
    ok("ERRO" not in b and "ERRO" not in i and els().get(i.get("inserido"), {}).get("ci") == "555",
       f"salvo na biblioteca e trazido de volta: {i.get('inserido')} ainda é o 555")
    for f in (DADOS / "subcircuitos" / "ci_teste_lib.ipes", DADOS / "circuitos" / "ci_teste.ipes"):
        f.unlink(missing_ok=True)

    # 8. o contexto da IA: o CI e os pinos, sem as peças de dentro (a IA de mentira lê o CONTEXTO.md)
    if ENV.get("MAISIM_CLAUDE_BIN", "").endswith("claude_falso.py"):
        api("editor/abrir", {"arq": "exemplos/exemplo_555_astavel.ipes", "modo": "descartar"})
        (CONF / "falso_cenario").write_text("ganho"); (CONF / "falso_logado").write_text("")
        n0 = len((CONF / "falso_chamadas.jsonl").read_text().splitlines()) if (CONF / "falso_chamadas.jsonl").exists() else 0
        api("claude/pedir", {"texto": "o que é o U1?", "dt": 1e-6, "tfim": 0.002})
        for _ in range(120):
            if not api("claude/pedido").get("andamento"):
                break
            time.sleep(0.5)
        # a pasta do pedido: a da chamada que a IA de mentira registrou (a última com o CONTEXTO.md)
        novas = [json.loads(x) for x in (CONF / "falso_chamadas.jsonl").read_text().splitlines()[n0:]]
        ctx = next((Path(c["cwd"]) / "CONTEXTO.md" for c in reversed(novas) if (Path(c["cwd"]) / "CONTEXTO.md").exists()), None)
        txt = ctx.read_text() if ctx else ""
        ok("555" in txt and "RESET, VCC, DIS, THR, TRIG, OUT, GND, CTRL" in txt and "R_div1" not in txt and "CMP_thr" not in txt,
           f"o CONTEXTO.md diz o CI 555 e a ordem dos pinos, sem as peças de dentro ({ctx})")

    # 9. o SG3525: RT 10 kΩ, CT 10 nF, RD 100 Ω (f ≈ 1/(CT·(0,7·RT + 3·RD)) = 13,7 kHz), SS 100 nF (500 V/s), o amplificador
    # de erro como seguidor de 2,1 V (VREF·7/17 no NI, INV no COMP), as saídas com 1 kΩ, o OSC com 10 kΩ
    def sg3525(vin, sd, nome, tfim, sync=False):
        api("editor/novo", {"modo": "descartar"})
        poe_ci(id_="SG3525")
        liga("U1", {"INV": "comp", "NI": "ref", "COMP": "comp", "SS": "ss", "SD": sd, "SYNC": "sync" if sync else "gnd", "VREF": "vref", "OSC": "osc",
                    "OUTA": "outa", "OUTB": "outb", "VIN": "vin", "VC": "vin", "RT": "rt", "CT": "ct", "DIS": "dis", "GND": "gnd"})
        peca("U.1", "U", "vin", "gnd", 2, uDC=vin)
        peca("R.1", "R", "rt", "gnd", 6, R=10e3); peca("C.1", "C", "ct", "gnd", 8, C=10e-9); peca("R.2", "R", "ct", "dis", 10, R=100.0)
        peca("C.2", "C", "ss", "gnd", 12, C=100e-9); peca("R.3", "R", "vref", "ref", 14, R=10e3); peca("R.4", "R", "ref", "gnd", 16, R=7e3)
        peca("R.5", "R", "outa", "gnd", 18, R=1e3); peca("R.6", "R", "outb", "gnd", 20, R=1e3); peca("R.7", "R", "osc", "gnd", 22, R=10e3)
        peca("R.8", "R", "comp", "gnd", 24, R=10e6)       # uma peça de verdade no nó do COMP: sem ela, o Gecko recusa o voltímetro
        if sync:                                          # pulsos de 5 V a 20 kHz (5 % do período) no SYNC, por uma fonte por sinal
            peca("U.9", "U", "sync", "gnd", 26); peca("R.9", "R", "sync", "gnd", 28, R=10e3)
            r = api("editor/fonte_sinal", {"nome": "U.9", "sinal": "s_sync"}); assert "ERRO" not in r, r
            cmd("CREATE", "SIGNAL.9", 4, 60, "SIGNAL"); cmd("OUTNODE", "SIGNAL.9", 0, "q")
            for k, v in (("type", 404), ("f", 20e3), ("d", 0.05), ("phase", 0.0)):
                cmd("SETP", "SIGNAL.9", k, v)
            cmd("CREATE", "GAIN.9", 10, 60, "GAIN"); cmd("SETP", "GAIN.9", "r0", 5.0); cmd("INNODE", "GAIN.9", 0, "q"); cmd("OUTNODE", "GAIN.9", 0, "s_sync")
        for i, (n, a) in enumerate((("v_ct", "ct"), ("v_a", "outa"), ("v_b", "outb"), ("v_ss", "ss"), ("v_comp", "comp"), ("v_osc", "osc"), ("v_ref", "vref"))):
            volt(f"VOLT.{i + 1}", n, a, "gnd", 30 + 4 * i)
        return roda(nome, 1e-7, tfim)

    z, seg, r = sg3525(15.0, "gnd", "ci_sg3525", 0.02)
    ok(z is not None and not r.get("avisos"),
       f"o SG3525 roda sem aviso ({r.get('estado')}: {r.get('erro')}; avisos {r.get('avisos')}; {seg:.1f} s de relógio para 20 ms com Δt = 0,1 µs): "
       "a corrente do RT, medida e usada dentro do CI, não vira o aviso do sinal da corrente de fonte")
    if z is not None:
        t = z["t"]; reg = t > 0.015
        f0 = 1 / (10e-9 * (0.7 * 10e3 + 3 * 100))
        sobe, _ = bordas(t[reg], z["v_osc"][reg], 1.8)
        fo = 1 / float(np.diff(sobe).mean())
        ct = z["v_ct"][reg]
        ok(abs(fo - f0) <= 0.03 * f0 and abs(ct.min() - 0.9) < 0.05 and abs(ct.max() - 3.3) < 0.05,
           f"SG3525, oscilador: f = {fo:.0f} Hz (1/(CT·(0,7·RT + 3·RD)) = {f0:.0f}, ±3 %); o CT de {ct.min():.3f} a {ct.max():.3f} V (0,9 e 3,3)")
        vref, vc = float(z["v_ref"][reg].mean()), float(z["v_comp"][reg].mean())
        ok(abs(vref - 5.1) < 0.05 and abs(vc - 5.1 * 7 / 17) < 0.02,
           f"SG3525: VREF = {vref:.3f} V (5,1); o amplificador de erro seguidor dá {vc:.3f} V no COMP ({5.1 * 7 / 17:.3f})")
        a, b = z["v_a"][reg] > 6, z["v_b"][reg] > 6
        fa, fb = (1 / float(np.diff(bordas(t[reg], z[k][reg], 6)[0]).mean()) for k in ("v_a", "v_b"))
        d0 = (vc - 0.9) / 2.4 * 0.7 * 10e3 / (0.7 * 10e3 + 3 * 100) / 2     # por saída: a rampa até o COMP, um ciclo em dois
        alto = float(z["v_a"][reg].max())
        ok(not (a & b).any() and abs(fa - f0 / 2) <= 0.03 * f0 / 2 and abs(fb - f0 / 2) <= 0.03 * f0 / 2
           and abs(a.mean() - d0) < 0.02 and abs(b.mean() - d0) < 0.02 and abs(alto - 13.5 * 1e3 / 1004) < 0.1,
           f"SG3525, saídas: A e B nunca juntas, {fa:.0f} e {fb:.0f} Hz (f/2 = {f0 / 2:.0f}); ligadas {a.mean():.3f} e {b.mean():.3f} "
           f"do tempo (pelo COMP: {d0:.3f}, ±0,02); nível alto {alto:.2f} V ((VC − 1,5 V) com 4 Ω e 1 kΩ: {13.5 * 1e3 / 1004:.2f})")
        m = (z["v_ss"] > 1) & (z["v_ss"] < 4)
        incl = float(np.polyfit(t[m], z["v_ss"][m], 1)[0]) if m.sum() > 10 else 0.0
        ok(abs(incl - 500) < 25, f"SG3525, partida suave: o SS sobe {incl:.0f} V/s (50 µA/100 nF = 500, ±5 %)")
    # SYNC: pulsos de 20 kHz num oscilador que sozinho dá 13,7 kHz → o relógio segue os pulsos; cada saída a 10 kHz
    z, _, r = sg3525(15.0, "gnd", "ci_sg3525_sync", 0.006, sync=True)
    if z is not None:
        reg = z["t"] > 0.003
        fo, fa = (1 / float(np.diff(bordas(z["t"][reg], z[k][reg], n)[0]).mean()) for k, n in (("v_osc", 1.8), ("v_a", 6)))
        ok(abs(fo - 20e3) < 100 and abs(fa - 10e3) < 50, f"SG3525, SYNC a 20 kHz: o oscilador em {fo:.0f} Hz e a saída A em {fa:.0f} Hz (20 e 10 kHz)")
    else:
        ok(False, f"SG3525, SYNC: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # SD no VREF: as saídas desligadas e o SS preso em 0; VIN de 6 V (abaixo da subtensão): as saídas desligadas
    z, _, r = sg3525(15.0, "vref", "ci_sg3525_sd", 0.003)
    ok(z is not None and float(np.maximum(z["v_a"], z["v_b"]).max()) < 0.1 and float(z["v_ss"].max()) < 0.1,
       f"SG3525, SD no VREF: saídas até {float(np.maximum(z['v_a'], z['v_b']).max()) if z is not None else 9:.3f} V, SS até {float(z['v_ss'].max()) if z is not None else 9:.3f} V (desde o 1º passo)")
    z, _, r = sg3525(6.0, "gnd", "ci_sg3525_uv", 0.003)
    ok(z is not None and float(np.maximum(z["v_a"], z["v_b"]).max()) < 0.1 and abs(float(z["v_ref"][-100:].mean()) - 4.0) < 0.05,
       f"SG3525, VIN de 6 V (subtensão): saídas até {float(np.maximum(z['v_a'], z['v_b']).max()) if z is not None else 9:.3f} V; VREF {float(z['v_ref'][-100:].mean()) if z is not None else 0:.3f} V (VIN − 2 V)")

    # 10. o PC817, cada lado com o seu terra (gnd e gnd2, sem ligação entre eles): na região linear (IF de 2 mA, 100 Ω até
    # 10 V) IC = CTR·IF com o CTR de 100 %, VF = 1,05 V + 7,5 Ω·IF e a subida de 10 a 90 % em ~4 µs (o polo de ~80 kHz);
    # como chave (0/5 V com 330 Ω no LED, 1 kΩ de pull-up a 5 V) o transistor satura em ~0,2 V e a saída sai invertida
    def pc817(nome, linear):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="PC817")
        liga(u, {"A": "a", "K": "gnd", "C": "c", "E": "gnd2"})
        cmd("CREATE", "SIGNAL.1", 4, 50, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "tri")
        for k, v in (("type", 403), ("amplMAX", 0.5), ("offset", 0.5), ("f", 50.0 if linear else 10e3)):
            cmd("SETP", "SIGNAL.1", k, v)
        cmd("CREATE", "SIGNAL.2", 4, 56, "SIGNAL"); cmd("OUTNODE", "SIGNAL.2", 0, "meio")      # um nível fixo sem CONST (um CONST vira atuação)
        for k, v in (("type", 402), ("amplMAX", 0.0), ("offset", 0.5 if not linear else 0.5025), ("f", 50.0)):
            cmd("SETP", "SIGNAL.2", k, v)
        cmd("CREATE", "GE.1", 12, 52, "GE"); cmd("INNODE", "GE.1", 0, "meio" if not linear else "tri"); cmd("INNODE", "GE.1", 1, "tri" if not linear else "meio"); cmd("OUTNODE", "GE.1", 0, "q")
        cmd("CREATE", "GAIN.1", 18, 52, "GAIN"); cmd("SETP", "GAIN.1", "r0", 5.0); cmd("INNODE", "GAIN.1", 0, "q"); cmd("OUTNODE", "GAIN.1", 0, "u_in")
        peca("U.1", "U", "vin", "gnd", 4)
        ok_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_in"}); assert "ERRO" not in ok_, ok_
        peca("R.1", "R", "vin", "a", 8, R=(5 - 1.065) / 2e-3 if linear else 330.0)
        peca("U.2", "U", "vcc", "gnd2", 40, type=401, uDC=10.0 if linear else 5.0)
        peca("R.2", "R", "vcc", "c", 44, R=100.0 if linear else 1e3)
        volt("VOLT.1", "v_in", "vin", "gnd", 50); volt("VOLT.2", "v_ce", "c", "gnd2", 54); volt("VOLT.3", "v_led", "a", "gnd", 58)
        for k, (n, comp) in enumerate((("i_f", "R.1"), ("i_c", "R.2"))):
            cmd("CREATE", f"AMP.{k + 1}", 62 + 4 * k, 40, "AMP"); cmd("OUTNODE", f"AMP.{k + 1}", 0, n)
            api("editor/mede", {"nome": f"AMP.{k + 1}", "tipo": "I", "componente": comp})
        return roda(nome, 0.1e-6, 60e-6 if linear else 0.3e-3)

    z, seg, r = pc817("ci_pc817_linear", True)
    if z is not None:
        t, i_f, ic = z["t"], z["i_f"], z["i_c"]
        f_, c_ = float(i_f[-1]), float(ic[-1])
        ic = np.where(t > 1e-6, ic, 0.0)              # (o instante 0 é o estado inicial, antes de qualquer passo)
        sobe = t[ic > 0.1 * c_][0], t[ic > 0.9 * c_][0]
        ok(not r.get("avisos") and abs(c_ / f_ - 1) < 0.02 and abs(float(z["v_led"][-1]) - (1.05 + 7.5 * f_)) < 0.01 and abs(float(z["v_ce"][-1]) - (10 - 100 * c_)) < 0.01,
           f"PC817, linear (terras separados): IF {f_ * 1e3:.3f} mA, IC {c_ * 1e3:.3f} mA (CTR {c_ / f_:.3f}, 1,00 ±2 %); VF {float(z['v_led'][-1]):.3f} V (1,05 + 7,5·IF = {1.05 + 7.5 * f_:.3f}); VCE {float(z['v_ce'][-1]):.3f} V; sem aviso")
        ok(3.5e-6 < sobe[1] - sobe[0] < 4.6e-6, f"PC817, resposta: subida de 10 a 90 % em {(sobe[1] - sobe[0]) * 1e6:.2f} µs (2,2·τ = 4,4 com τ = 2 µs, o polo de ~80 kHz)")
    else:
        ok(False, f"PC817, linear: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = pc817("ci_pc817_chave", False)
    if z is not None:
        t, vi, vo = z["t"], z["v_in"], z["v_ce"]
        on = vi > 2.5
        baixo, alto = float(vo[on][-50:].mean()), float(vo[~on][-50:].mean())
        prox = lambda a, ds: min([d for d in ds if d >= a], default=np.inf)
        s1, d1 = bordas(t, vi, 2.5)
        s2, d2 = bordas(t, vo, 2.5)
        liga_, desl = max(prox(a, d2) - a for a in s1), max(prox(a, s2) - a for a in d1)
        ok(abs(baixo - 0.2) < 0.02 and abs(alto - 5.0) < 0.01 and liga_ < 2e-6 and 2e-6 < desl < 5e-6,
           f"PC817, como chave: saída invertida, {baixo:.3f} V com o LED aceso (saturado, ~0,2) e {alto:.3f} V apagado; atraso {liga_ * 1e6:.1f} µs para ligar e {desl * 1e6:.1f} µs para desligar")
    else:
        ok(False, f"PC817, chave: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")

    # 11. o TL431: a fonte sobe e desce de 8 a 16 V (triangular de 250 Hz) com 1 kΩ até o K. REF no K: o K em 2,495 V
    # (±0,5 %) e a impedância dinâmica de ~0,2 Ω; com o divisor 10 kΩ / 10 kΩ, 2,495·2 + 2 µA·10 kΩ; com o REF no A, desligado
    # (nenhuma corrente); e a partida: regulando em menos de 50 µs
    def tl431(nome, ref):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="TL431")
        liga(u, {"K": "k", "REF": ref, "A": "gnd"})
        cmd("CREATE", "SIGNAL.1", 4, 50, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_s")
        for k, v in (("type", 403), ("amplMAX", 4.0), ("offset", 12.0), ("f", 250.0)):
            cmd("SETP", "SIGNAL.1", k, v)
        peca("U.1", "U", "vs", "gnd", 4)
        r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_s"}); assert "ERRO" not in r_, r_
        peca("R.1", "R", "vs", "k", 8, R=1e3)
        if ref == "ref":
            peca("R.2", "R", "k", "ref", 12, R=10e3); peca("R.3", "R", "ref", "gnd", 16, R=10e3)
        volt("VOLT.1", "v_k", "k", "gnd", 50)
        cmd("CREATE", "AMP.1", 54, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_r")
        api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "R.1"})
        return roda(nome, 1e-7, 4e-3)

    z, seg, r = tl431("ci_tl431_shunt", "k")
    if z is not None:
        t, vk, ir = z["t"], z["v_k"], z["i_r"]
        m = t > 0.1e-3
        zd = float(np.polyfit(ir[m], vk[m], 1)[0])
        ok(not r.get("avisos") and abs(float(vk[m].mean()) - 2.495) < 0.0125 and 0.1 < zd < 0.4,
           f"TL431, REF no K: o K de {vk[m].min():.4f} a {vk[m].max():.4f} V (2,495 ±0,5 %) com {ir[m].min() * 1e3:.1f} a {ir[m].max() * 1e3:.1f} mA; impedância dinâmica {zd:.2f} Ω (~0,2); sem aviso")
        pronto = t[np.argmax((np.abs(vk - 2.495) < 0.01) & (t > 0))]
        ok(pronto < 50e-6 and float(np.abs(vk[t > pronto] - 2.495).max()) < 0.01, f"TL431, partida: regulando aos {pronto * 1e6:.0f} µs (menos de 50) e sem sair mais")
    else:
        ok(False, f"TL431, REF no K: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = tl431("ci_tl431_divisor", "ref")
    if z is not None:
        vk = z["v_k"][z["t"] > 0.1e-3]; alvo = 2.495 * 2 + 2e-6 * 10e3
        ok(abs(float(vk.mean()) - alvo) < 0.005 * alvo, f"TL431, divisor 10 kΩ / 10 kΩ: o K em {vk.min():.4f} a {vk.max():.4f} V (2,495·2 + 2 µA·10 kΩ = {alvo:.3f}, ±0,5 %)")
    else:
        ok(False, f"TL431, divisor: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = tl431("ci_tl431_desligado", "gnd")
    if z is not None:
        m = z["t"] > 0.1e-3
        ok(float(np.abs(z["i_r"][m]).max()) < 1e-6, f"TL431, REF no A: desligado, até {float(np.abs(z['i_r'][m]).max()) * 1e6:.3f} µA pelo K (o K segue a fonte)")
    else:
        ok(False, f"TL431, desligado: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")

    # 12. o UC3843 sozinho: RT 10 kΩ do VREF ao RTCT, CT 2,2 nF, 1 kΩ na saída, o VFB e o ISENSE em fontes fixas. Com o VFB
    # em 0 (o COMP em cima) e o ISENSE em 0: f = 1,72/(RT·CT) (±5 %), ciclo de 90 a 100 %, VREF 5,0 V; o ISENSE em 1,2 V
    # (acima do limite de 1 V) ou o VFB em 2,6 V (o COMP embaixo): saída parada; o VCC numa triangular de 0 a 12 V: liga com
    # 8,4 V e desliga com 7,6 V, com ~0,5 mA antes de ligar
    def uc3843(nome, vfb, isense, uvlo=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="UC3843")
        liga(u, {"COMP": "comp", "VFB": "vfb", "ISENSE": "is", "RTCT": "ct", "GND": "gnd", "OUTPUT": "out", "VCC": "vcc", "VREF": "vref"})
        peca("R.1", "R", "vref", "ct", 8, R=10e3); peca("C.1", "C", "ct", "gnd", 12, C=2.2e-9)
        peca("R.2", "R", "out", "gnd", 16, R=1e3); peca("R.3", "R", "comp", "gnd", 20, R=10e6)
        if uvlo:
            cmd("CREATE", "SIGNAL.1", 4, 50, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_vcc")
            for k, v in (("type", 403), ("amplMAX", 6.0), ("offset", 6.0), ("f", 250.0)):
                cmd("SETP", "SIGNAL.1", k, v)
            peca("U.1", "U", "vcc", "gnd", 4)
            r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_vcc"}); assert "ERRO" not in r_, r_
        else:
            peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=15.0)
        peca("U.2", "U", "vfb", "gnd", 24, type=401, uDC=vfb); peca("U.3", "U", "is", "gnd", 28, type=401, uDC=isense)
        volt("VOLT.1", "v_out", "out", "gnd", 50); volt("VOLT.2", "v_vref", "vref", "gnd", 54); volt("VOLT.3", "v_vcc", "vcc", "gnd", 58)
        cmd("CREATE", "AMP.1", 62, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_vcc")
        api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.1"})
        return roda(nome, 5e-8, 4e-3 if uvlo else 0.5e-3)

    z, seg, r = uc3843("ci_uc3843_livre", 0.0, 0.0)
    if z is not None:
        t, vo = z["t"], z["v_out"]
        m = t > 0.1e-3
        sub = np.where((vo[:-1] < 6) & (vo[1:] >= 6) & m[1:])[0]
        f = (len(sub) - 1) / (t[sub[-1]] - t[sub[0]]) if len(sub) > 2 else 0.0
        alvo = 1.72 / (10e3 * 2.2e-9); duty = float(np.mean(vo[m] > 6))
        ok(not r.get("avisos") and abs(f / alvo - 1) < 0.05 and 0.9 < duty < 1.0 and abs(float(z["v_vref"][m].mean()) - 5.0) < 0.02
           and float(vo[m].max()) > 13,
           f"UC3843, solto: {f / 1e3:.1f} kHz (1,72/(RT·CT) = {alvo / 1e3:.1f}, ±5 %), ciclo {duty:.3f} (0,9 a 1), VREF {float(z['v_vref'][m].mean()):.3f} V, saída até {float(vo[m].max()):.2f} V (VCC − 1,5); sem aviso")
    else:
        ok(False, f"UC3843, solto: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    for nome, vfb, isense, txt in (("ci_uc3843_limite", 0.0, 1.2, "o ISENSE em 1,2 V (acima do limite de 1 V)"),
                                   ("ci_uc3843_fb_alto", 2.6, 0.0, "o VFB em 2,6 V (o COMP embaixo)")):
        z, seg, r = uc3843(nome, vfb, isense)
        if z is not None:
            m = z["t"] > 0.1e-3
            ok(float(z["v_out"][m].max()) < 0.5, f"UC3843, {txt}: a saída parada (até {float(z['v_out'][m].max()):.3f} V)")
        else:
            ok(False, f"UC3843, {txt}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = uc3843("ci_uc3843_uvlo", 0.0, 0.0, uvlo=True)
    if z is not None:
        t, vo, vv, vr = z["t"], z["v_out"], z["v_vcc"], z["v_vref"]
        liga_ = int(np.argmax(vr > 2.5)); desl = liga_ + int(np.argmax(vr[liga_:] < 2.5))
        antes = float(np.abs(z["i_vcc"][(t > 0.5e-3) & (vv < 7.0) & (vr < 1)]).max())
        ok(abs(float(vv[liga_]) - 8.4) < 0.05 and abs(float(vv[desl]) - 7.6) < 0.05 and 0.1e-3 < antes < 0.6e-3 and float(vo[:liga_ - 2].max()) < 0.5,
           f"UC3843, UVLO: liga com {float(vv[liga_]):.2f} V (8,4) e desliga com {float(vv[desl]):.2f} V (7,6); {antes * 1e3:.2f} mA antes de ligar (até 0,5); saída parada antes (o VREF, uma fonte que segue o controle, sobe um passo depois)")
    else:
        ok(False, f"UC3843, UVLO: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")

    # 13. o IR2110 sozinho: VDD 5 V, VCC 15 V, o VBS numa fonte entre o VB e o VS, o VS numa fonte sobre o terra; HIN e LIN
    # em quadradas de 0 a 5 V, 20 kHz, opostas; 1 kΩ em cada saída. O HO segue o HIN e o LO segue o LIN (de 0 a ~15 V); com
    # o VS em 200 V a saída alta flutua (200 a 215 V sobre o terra); o SD em 5 V desliga as duas; o VBS em 7 V (abaixo do
    # UVLO) desliga só a alta; o VCC e o VBS numa triangular de 0 a 12 V: liga com 8,6 V e desliga com ~8,2 V
    def ir2110(nome, sd=0.0, vbs=15.0, vs=0.0, uvlo=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="IR2110")
        liga(u, {"VDD": "vdd", "HIN": "hin", "SD": "sd", "LIN": "lin", "VSS": "gnd", "VB": "vb", "HO": "ho", "VS": "vs", "VCC": "vcc", "LO": "lo", "COM": "gnd"})
        peca("U.1", "U", "vdd", "gnd", 4, type=401, uDC=5.0)
        for k, (nome_s, tipo, par) in enumerate((("u_h", 404, dict(amplMAX=5.0, offset=0.0, f=20e3, d=0.5)), ("u_l", 404, dict(amplMAX=5.0, offset=0.0, f=20e3, d=0.5, phase=180.0)),
                                                 ("u_v", 403, dict(amplMAX=6.0, offset=6.0, f=250.0)))):
            cmd("CREATE", f"SIGNAL.{k + 1}", 4 + 12 * k, 55, "SIGNAL"); cmd("OUTNODE", f"SIGNAL.{k + 1}", 0, nome_s)
            for kk, v in dict(type=tipo, **par).items():
                cmd("SETP", f"SIGNAL.{k + 1}", kk, v)
        if uvlo:
            peca("U.2", "U", "vcc", "gnd", 8); peca("U.3", "U", "vb", "vs", 12)
            for f_ in ("U.2", "U.3"):
                r_ = api("editor/fonte_sinal", {"nome": f_, "sinal": "u_v"}); assert "ERRO" not in r_, r_
        else:
            peca("U.2", "U", "vcc", "gnd", 8, type=401, uDC=15.0); peca("U.3", "U", "vb", "vs", 12, type=401, uDC=vbs)
        peca("U.4", "U", "vs", "gnd", 16, type=401, uDC=vs)
        peca("U.5", "U", "hin", "gnd", 20); peca("U.6", "U", "lin", "gnd", 24)
        for f_, s_ in (("U.5", "u_h"), ("U.6", "u_l")):
            r_ = api("editor/fonte_sinal", {"nome": f_, "sinal": s_}); assert "ERRO" not in r_, r_
        peca("U.7", "U", "sd", "gnd", 28, type=401, uDC=sd)
        peca("R.1", "R", "ho", "vs", 32, R=1e3); peca("R.2", "R", "lo", "gnd", 36, R=1e3)
        volt("VOLT.1", "v_ho", "ho", "vs", 50); volt("VOLT.2", "v_lo", "lo", "gnd", 54); volt("VOLT.3", "v_hin", "hin", "gnd", 58)
        volt("VOLT.4", "v_cc", "vcc", "gnd", 62); volt("VOLT.5", "v_hs", "ho", "gnd", 66)
        return roda(nome, 1e-7, 4e-3 if uvlo else 0.5e-3)

    def ir_le(z):
        m = z["t"] > 0.1e-3; hi = z["v_hin"][m] > 2.5
        return m, float(np.mean((z["v_ho"][m] > 7) == hi)), float(np.mean((z["v_lo"][m] > 7) == ~hi))
    for nome, kw, txt, conf in (
            ("ci_ir2110_segue", {}, "HO segue o HIN e LO segue o LIN", lambda z, m, a, b: a > 0.99 and b > 0.99 and 14.5 < float(z["v_ho"][m].max()) < 15.1),
            ("ci_ir2110_flutua", dict(vs=200.0), "VS em 200 V: a saída alta flutua", lambda z, m, a, b: a > 0.99 and abs(float(z["v_hs"][m].max()) - 214.9) < 0.3 and abs(float(z["v_hs"][m].min()) - 200) < 0.1),
            ("ci_ir2110_sd", dict(sd=5.0), "SD em 5 V: as duas paradas", lambda z, m, a, b: float(z["v_ho"][m].max()) < 0.5 and float(z["v_lo"][m].max()) < 0.5),
            ("ci_ir2110_vbs", dict(vbs=7.0), "VBS em 7 V (abaixo do UVLO): só a alta parada", lambda z, m, a, b: float(z["v_ho"][m].max()) < 0.5 and b > 0.99)):
        z, seg, r = ir2110(nome, **kw)
        if z is not None:
            m, a, b = ir_le(z)
            ok(not r.get("avisos") and conf(z, m, a, b), f"IR2110, {txt}: HO de {float(z['v_ho'][m].min()):.2f} a {float(z['v_ho'][m].max()):.2f} V (ao terra {float(z['v_hs'][m].min()):.1f} a {float(z['v_hs'][m].max()):.1f}), "
               f"LO de {float(z['v_lo'][m].min()):.2f} a {float(z['v_lo'][m].max()):.2f} V; segue {a:.3f} / {b:.3f}")
        else:
            ok(False, f"IR2110, {txt}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 14. os reguladores: VIN numa fonte DC, 1 µF e RL na saída (o LM317 com R1 = 240 Ω e R2 = 720 Ω: 1,25·4 + 50 µA·720 Ω =
    # 5,036 V), passo de 1 µs (o laço tem de ser estável com ele), 2 ms (a partida leva ~0,2 ms); a medida, no último 0,5 ms
    def regulador(ident, nome, vin, rl):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"IN": "in", "OUT": "out", "ADJ": "adj", "GND": "gnd"})
        peca("U.1", "U", "in", "gnd", 4, type=401, uDC=vin)
        if ident == "LM317":
            peca("R.1", "R", "out", "adj", 8, R=240.0); peca("R.2", "R", "adj", "gnd", 12, R=720.0)
        peca("R.3", "R", "out", "gnd", 16, R=rl); peca("C.1", "C", "out", "gnd", 20, C=1e-6)
        volt("VOLT.1", "v_o", "out", "gnd", 50)
        z, seg, r = roda(nome, 1e-6, 2e-3)
        if z is None:
            return None, r
        m = z["t"] > 1.5e-3
        return (float(z["v_o"][m].mean()), float(np.ptp(z["v_o"][m])), float(z["v_o"].max())), r
    for ident, vo_ideal in (("7805", 5.0), ("LM317", 1.25 * 4 + 50e-6 * 720)):
        res = {}
        for caso, vin, rl in (("12V", 12.0, 10.0), ("8V", 8.0, 10.0), ("25V", 25.0, 10.0), ("queda", 6.0, 5.0), ("limite", 12.0, 1.0), ("curto", 12.0, 0.01)):
            v, r = regulador(ident, f"ci_{ident}_{caso}", vin, rl)
            res[caso] = v
            if v is None:
                ok(False, f"{ident}, {caso}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
        if None in res.values():
            continue
        v12, ond, pico = res["12V"]
        ok(abs(v12 - vo_ideal) < 0.005 * vo_ideal and ond < 1e-3 and pico < vo_ideal * 1.02,
           f"{ident}, 12 V e 10 Ω: {v12:.4f} V ({vo_ideal:.3f} ±0,5 %), parado (ondulação {ond * 1e3:.2f} mV), sem pico na partida (máximo {pico:.3f} V)")
        dl = res["25V"][0] - res["8V"][0]
        ok(0 <= dl < 0.0004 * vo_ideal * 17, f"{ident}, regulação de linha: de 8 a 25 V a saída muda {dl * 1e3:.1f} mV ({dl / vo_ideal / 17 * 100:.4f} %/V; até 0,04 %/V)")
        vq = res["queda"][0]
        ok(1.4 < 6.0 - vq < 2.3, f"{ident}, 6 V na entrada com ~1 A: a saída acompanha o IN, {6.0 - vq:.2f} V abaixo (a queda mínima)")
        il, ic = res["limite"][0] / 1.0, res["curto"][0] / 0.01
        ok(2.1 < il < 2.6 and 2.1 < ic < 2.9, f"{ident}, limite de corrente: {il:.2f} A com 1 Ω e {ic:.2f} A em curto (~2,2 A)")
    # 15. os 74HC com 5 V: todas as entradas "A" (e "D") numa quadrada de 10 kHz (no 74HC14, numa triangular de 0 a 5 V), todas
    # as "B" (e "CLK") numa de 20 kHz (50 kHz no 74HC74), PRE e CLR em 1 por 0,8 ms e 0 depois; 10 kΩ em cada saída. A saída
    # é a função das entradas do passo anterior
    def logica(ident):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        nomes = [t["interno"] for t in els()[u]["terminais"]]

        def rot(n):
            if n in ("VCC", "GND"):
                return n.lower()
            if n[1:] in ("A", "D"):
                return "a"
            if n[1:] in ("B", "CLK"):
                return "b"
            if n[1:] in ("PRE", "CLR"):
                return "pc"
            return "o" + n.lower()
        liga(u, {n: rot(n) for n in nomes})
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0)
        tri = ident == "74HC14"
        for k, (nome_s, par) in enumerate((("u_a", dict(type=403, amplMAX=2.5, offset=2.5, f=10e3) if tri else dict(type=404, amplMAX=5.0, offset=0.0, f=7e3 if ident == "74HC74" else 10e3, d=0.5)),
                                           ("u_b", dict(type=404, amplMAX=5.0, offset=0.0, f=50e3 if ident == "74HC74" else 20e3, d=0.5)),
                                           ("u_pc", dict(type=404, amplMAX=5.0, offset=0.0, f=1e3, d=0.8)))):
            cmd("CREATE", f"SIGNAL.{k + 1}", 4 + 12 * k, 55, "SIGNAL"); cmd("OUTNODE", f"SIGNAL.{k + 1}", 0, nome_s)
            for kk, v in par.items():
                cmd("SETP", f"SIGNAL.{k + 1}", kk, v)
            fonte = f"U.{k + 2}"
            peca(fonte, "U", nome_s[2:], "gnd", 8 + 4 * k)
            r_ = api("editor/fonte_sinal", {"nome": fonte, "sinal": nome_s}); assert "ERRO" not in r_, r_
        saidas = sorted({rot(n) for n in nomes if rot(n).startswith("o")})
        for k, o in enumerate(saidas):
            peca(f"R.{k + 1}", "R", o, "gnd", 24 + 4 * k, R=10e3)
            volt(f"VOLT.{k + 1}", "v_" + o, o, "gnd", 24 + 4 * k)
        volt("VOLT.20", "v_a", "a", "gnd", 90); volt("VOLT.21", "v_b", "b", "gnd", 94); volt("VOLT.22", "v_pc", "pc", "gnd", 98)
        z, seg, r = roda(f"ci_{ident}", 1e-7, 1e-3)
        return z, saidas, r
    tabela = {"74HC00": lambda a, b: ~(a & b), "74HC02": lambda a, b: ~(a | b), "74HC04": lambda a, b: ~a, "74HC08": lambda a, b: a & b,
              "74HC32": lambda a, b: a | b, "74HC86": lambda a, b: a ^ b}
    for ident, f in tabela.items():
        z, saidas, r = logica(ident)
        if z is None:
            ok(False, f"{ident}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})"); continue
        m = z["t"][1:] > 5e-6
        esp = f(z["v_a"] > 2.5, z["v_b"] > 2.5)[:-1]
        bate = [float(((z["v_" + o] > 2.5)[1:] == esp)[m].mean()) for o in saidas]
        alto = min(float(z["v_" + o].max()) for o in saidas)
        ok(not r.get("avisos") and min(bate) == 1.0 and len(saidas) == (6 if ident == "74HC04" else 4) and abs(alto - 5 * 10e3 / (10e3 + 50)) < 0.01,
           f"{ident}: as {len(saidas)} saídas seguem a tabela-verdade ({', '.join(f'{b:.4f}' for b in bate)}), de 0 a {alto:.3f} V com 10 kΩ (50 Ω de saída)")
    z, saidas, r = logica("74HC14")
    if z is not None:
        t, v = z["t"], z["v_a"]; ys = [z["v_" + o] > 2.5 for o in saidas]
        y = ys[0]; k0 = t[1:] > 5e-6
        desce = v[1:][k0 & y[:-1] & ~y[1:]]; sobe = v[1:][k0 & ~y[:-1] & y[1:]]
        # as 6 iguais, a menos de um passo (o Gecko calcula as memórias das portas numa ordem; uma pode virar um passo depois)
        dif = [(yy != y) & (t > 5e-6) for yy in ys]
        iguais = all(not (d_[1:] & d_[:-1]).any() for d_ in dif)
        ok(len(desce) > 5 and abs(float(desce.mean()) - 2.65) < 0.05 and abs(float(sobe.mean()) - 1.55) < 0.05 and iguais,
           f"74HC14: a saída vai a 0 com a entrada subindo em {float(desce.mean()):.3f} V (0,53·VCC = 2,65) e volta a 1 descendo em {float(sobe.mean()):.3f} V (0,31·VCC = 1,55); as 6 iguais a menos de um passo ({iguais})")
    else:
        ok(False, f"74HC14: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, saidas, r = logica("74HC74")
    if z is not None:
        t = z["t"]; da, ck, pc = z["v_a"] > 2.5, z["v_b"] > 2.5, z["v_pc"] > 2.5
        res = []
        for g in "12":
            q, qn = z[f"v_o{g}q"] > 2.5, z[f"v_o{g}qn"] > 2.5
            sub = [k for k in range(1, len(t) - 2) if ck[k] and not ck[k - 1] and pc[k] and t[k] > 5e-6]
            res.append((len(sub), float(np.mean([q[k + 2] == da[k - 1] for k in sub])), float((q != qn)[pc & (t > 5e-6)].mean()),
                        float(q[(~pc) & (t > 0.81e-3)].mean()), float(qn[(~pc) & (t > 0.81e-3)].mean())))
        ok(all(n > 30 and c == 1.0 and o == 1.0 and a == 1.0 and b == 1.0 for n, c, o, a, b in res),
           f"74HC74: nas subidas do CLK o Q copia o D ({', '.join(f'{c:.3f} em {n}' for n, c, *_ in res)}), Q e QN opostos ({', '.join(f'{o:.4f}' for _, _, o, *_ in res)}); PRE = CLR = 0 dá Q = QN = 1 ({res[0][3:]})")
    else:
        ok(False, f"74HC74: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 16. o TLP250: um PWM de 0/5 V a 20 kHz no LED por R_led (o lado do LED com terra próprio, a 1 Ω do da saída: só o
    # isolamento os liga), VCC 15 V, porta de 10 Ω + 10 nF. Com 330 Ω (~10 mA) a saída segue o LED ~0,15 µs depois e a porta
    # sobe em ~2,2·18 Ω·10 nF ≈ 0,4 µs; com 3,3 kΩ (~1 mA, abaixo do limiar) a saída fica em 0
    def tlp250(nome, rled):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="TLP250")
        liga(u, {"A": "a", "K": "k", "VCC": "vcc", "VO": "vo", "GND": "gnd"})
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_pwm")
        for kk, v in dict(type=404, amplMAX=5.0, offset=0.0, f=20e3, d=0.5).items():
            cmd("SETP", "SIGNAL.1", kk, v)
        peca("U.1", "U", "p", "k", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_pwm"}); assert "ERRO" not in r_, r_
        peca("R.1", "R", "p", "a", 8, R=rled); peca("U.2", "U", "vcc", "gnd", 12, type=401, uDC=15.0)
        peca("R.2", "R", "vo", "g", 16, R=10.0); peca("C.1", "C", "g", "gnd", 20, C=10e-9); peca("R.9", "R", "k", "gnd", 24, R=1.0)
        volt("VOLT.1", "v_g", "g", "gnd", 50); volt("VOLT.2", "v_p", "p", "k", 54); volt("VOLT.3", "v_vo", "vo", "gnd", 58)
        return roda(nome, 1e-8, 0.2e-3)
    z, seg, r = tlp250("ci_tlp250", 330.0)
    if z is not None:
        t, vp, vg, vo = z["t"], z["v_p"], z["v_g"], z["v_vo"]
        su = [k for k in range(1, len(t)) if vp[k] > 2.5 >= vp[k - 1] and t[k] > 20e-6]
        de = [k for k in range(1, len(t)) if vp[k] < 2.5 <= vp[k - 1] and t[k] > 20e-6]
        at_l = np.mean([(t[k + int(np.argmax(vo[k:] > 7.5))] - t[k]) * 1e6 for k in su])
        at_d = np.mean([(t[k + int(np.argmax(vo[k:] < 7.5))] - t[k]) * 1e6 for k in de])
        sob = np.mean([(t[k + int(np.argmax(vg[k:] > 13.5))] - t[k + int(np.argmax(vg[k:] > 1.5))]) * 1e6 for k in su])
        ok(len(su) > 2 and abs(float(vo.max()) - 15) < 0.05 and abs(at_l - 0.15) < 0.03 and abs(at_d - 0.15) < 0.03 and abs(sob - 2.2 * 18 * 10e-9 * 1e6) < 0.06,
           f"TLP250 com ~10 mA no LED: a saída vai de {float(vo.min()):.2f} a {float(vo.max()):.2f} V, {at_l:.3f} µs depois de ligar e {at_d:.3f} µs depois de desligar o LED (0,15); a porta sobe em {sob:.3f} µs (2,2·18 Ω·10 nF = 0,40)")
    else:
        ok(False, f"TLP250: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = tlp250("ci_tlp250_fraco", 3300.0)
    ok(z is not None and float(z["v_vo"].max()) < 0.1, f"TLP250 com ~1 mA no LED (abaixo do limiar): a saída fica em 0 ({float(z['v_vo'].max()) if z is not None else None})")
    # 17. o IR2104: IN numa quadrada de 0/5 V a 20 kHz, VBS 15 V fixo, 1 kΩ em cada saída. Com SD em 5 V cada saída liga
    # ~670 ns depois do IN (150 + 520 de tempo morto) e desliga ~150 ns depois, nunca as duas juntas; SD em 0 para as duas;
    # VS em 300 V: a alta flutua; o VCC numa triangular de 0 a 12 V: liga em 8,9 V subindo e para em 8,2 V descendo
    def ir2104(nome, sd=5.0, vs=0.0, rampa=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="IR2104")
        liga(u, {"VCC": "vcc", "IN": "in", "SD": "sd", "COM": "gnd", "VB": "vb", "HO": "ho", "VS": "vs", "LO": "lo"})
        for k, (nome_s, par) in enumerate((("u_in", dict(type=404, amplMAX=5.0, offset=0.0, f=20e3, d=0.5)), ("u_v", dict(type=403, amplMAX=6.0, offset=6.0, f=250.0)))):
            cmd("CREATE", f"SIGNAL.{k + 1}", 4 + 12 * k, 55, "SIGNAL"); cmd("OUTNODE", f"SIGNAL.{k + 1}", 0, nome_s)
            for kk, v in par.items():
                cmd("SETP", f"SIGNAL.{k + 1}", kk, v)
        peca("U.1", "U", "in", "gnd", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_in"}); assert "ERRO" not in r_, r_
        if rampa:
            peca("U.2", "U", "vcc", "gnd", 8); r_ = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_v"}); assert "ERRO" not in r_, r_
        else:
            peca("U.2", "U", "vcc", "gnd", 8, type=401, uDC=15.0)
        peca("U.3", "U", "vb", "vs", 12, type=401, uDC=15.0); peca("U.4", "U", "vs", "gnd", 16, type=401, uDC=vs)
        peca("U.5", "U", "sd", "gnd", 20, type=401, uDC=sd)
        peca("R.1", "R", "ho", "vs", 24, R=1e3); peca("R.2", "R", "lo", "gnd", 28, R=1e3)
        volt("VOLT.1", "v_ho", "ho", "vs", 50); volt("VOLT.2", "v_lo", "lo", "gnd", 54); volt("VOLT.3", "v_in", "in", "gnd", 58)
        volt("VOLT.4", "v_cc", "vcc", "gnd", 62); volt("VOLT.5", "v_hs", "ho", "gnd", 66)
        return roda(nome, 5e-8 if rampa else 1e-8, 4e-3 if rampa else 0.2e-3)

    def ir4_tempos(z):
        t = z["t"]; vi, ho, lo = z["v_in"] > 2.5, z["v_ho"] > 7.5, z["v_lo"] > 7.5
        su = np.where(vi[1:] & ~vi[:-1] & (t[1:] > 20e-6))[0] + 1; de = np.where(~vi[1:] & vi[:-1] & (t[1:] > 20e-6))[0] + 1
        def at(ks, y, val):
            return float(np.mean([(t[k + int(np.argmax(y[k:] == val))] - t[k]) * 1e9 for k in ks]))
        return at(su, lo, False), at(su, ho, True), at(de, ho, False), at(de, lo, True), int((ho & lo).sum()), len(su)
    for nome, kw, txt in (("ci_ir2104", {}, "com o VS no terra"), ("ci_ir2104_flutua", dict(vs=300.0), "com o VS em 300 V (a alta flutua)")):
        z, seg, r = ir2104(nome, **kw)
        if z is not None:
            lo_d, ho_l, ho_d, lo_l, juntos, n = ir4_tempos(z)
            alto = float(z["v_hs"].max()) - kw.get("vs", 0.0)
            ok(not r.get("avisos") and n > 2 and all(abs(x - 670) < 30 for x in (ho_l, lo_l)) and all(abs(x - 150) < 30 for x in (lo_d, ho_d)) and juntos == 0 and abs(alto - 15e3 / 1070) < 0.05,
               f"IR2104 {txt}: o HO liga {ho_l:.0f} ns e o LO {lo_l:.0f} ns depois do IN (150 + 520 de tempo morto), desligam em {ho_d:.0f} / {lo_d:.0f} ns (150); juntos em {juntos} passos; HO {alto:.2f} V acima do VS (15 V por 70 Ω em 1 kΩ: 14,02)")
        else:
            ok(False, f"IR2104 {txt}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = ir2104("ci_ir2104_sd", sd=0.0)
    ok(z is not None and float(z["v_ho"].max()) < 0.1 and float(z["v_lo"].max()) < 0.1, f"IR2104 com o SD em 0: as duas saídas paradas ({float(z['v_ho'].max()) if z is not None else None}, {float(z['v_lo'].max()) if z is not None else None})")
    z, seg, r = ir2104("ci_ir2104_uvlo", rampa=True)
    if z is not None:
        t, vc = z["t"], z["v_cc"]; on = (z["v_lo"] > 4) | (z["v_ho"] > 4); n = int(round(50e-6 / (t[1] - t[0])))
        a = on[:len(on) // n * n].reshape(-1, n).any(1); v = vc[:len(on) // n * n].reshape(-1, n)
        ks = np.where(a[1:] != a[:-1])[0] + 1
        lig = [float(v[i].min()) for i in ks if a[i]]; des = [float(v[i - 1].min()) for i in ks if not a[i]]
        ok(len(lig) == 1 and len(des) == 1 and abs(lig[0] - 8.9) < 0.35 and abs(des[0] - 8.2) < 0.35,
           f"IR2104 com o VCC subindo e descendo: liga com {lig} V (8,9) e para com {des} V (8,2), em janelas de 50 µs")
    else:
        ok(False, f"IR2104 UVLO: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 18. o TC4420: IN numa quadrada de 0/3,3 V a 500 kHz, VDD 12 V, porta de 2,2 Ω + 4,7 nF, passo de 1 ns: a saída segue
    # ~55 ns depois e a porta sobe (10 a 90 %) em ~2,2·4,7 Ω·4,7 nF ≈ 49 ns
    api("editor/novo", {"modo": "descartar"})
    u = poe_ci(id_="TC4420")
    liga(u, {"IN": "in", "GND": "gnd", "VDD": "vdd", "OUT": "out"})
    cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_in")
    for kk, v in dict(type=404, amplMAX=3.3, offset=0.0, f=500e3, d=0.5).items():
        cmd("SETP", "SIGNAL.1", kk, v)
    peca("U.1", "U", "in", "gnd", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_in"}); assert "ERRO" not in r_, r_
    peca("U.2", "U", "vdd", "gnd", 8, type=401, uDC=12.0); peca("R.1", "R", "out", "g", 12, R=2.2); peca("C.1", "C", "g", "gnd", 16, C=4.7e-9)
    volt("VOLT.1", "v_in", "in", "gnd", 50); volt("VOLT.2", "v_out", "out", "gnd", 54); volt("VOLT.3", "v_g", "g", "gnd", 58)
    z, seg, r = roda("ci_tc4420", 1e-9, 20e-6)
    if z is not None:
        t, vi, vo, vg = z["t"], z["v_in"] > 1.65, z["v_out"], z["v_g"]
        su = np.where(vi[1:] & ~vi[:-1] & (t[1:] > 2e-6))[0] + 1; de = np.where(~vi[1:] & vi[:-1] & (t[1:] > 2e-6))[0] + 1
        at_l = float(np.mean([(t[k + int(np.argmax(vo[k:] > 6))] - t[k]) * 1e9 for k in su]))
        at_d = float(np.mean([(t[k + int(np.argmax(vo[k:] < 6))] - t[k]) * 1e9 for k in de]))
        sob = float(np.mean([(t[k + int(np.argmax(vg[k:] > 10.8))] - t[k + int(np.argmax(vg[k:] > 1.2))]) * 1e9 for k in su]))
        ok(not r.get("avisos") and len(su) > 5 and abs(at_l - 55) < 8 and abs(at_d - 55) < 8 and abs(sob - 49) < 6 and abs(float(vg.max()) - 12) < 0.05,
           f"TC4420 com 3,3 V na entrada: a saída segue {at_l:.0f} / {at_d:.0f} ns depois (55), a porta vai de {float(vg.min()):.2f} a {float(vg.max()):.2f} V e sobe em {sob:.0f} ns (2,2·4,7 Ω·4,7 nF = 49)")
    else:
        ok(False, f"TC4420: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 19. o LM358 com 12 V, o amp-op 1 em não inversor (o amp-op 2 em seguidor de 0 V): ganho 11 com 0,5 ± 0,2 V a 1 kHz (e
    # com passo de 1 µs); 1,0 ± 1,5 V satura entre 0 e 10,5 V; ganho 101 a 10 kHz cai para ~71 (a banda de 1 MHz); um seguidor
    # num degrau de 0 a 5 V sobe a 0,3 V/µs
    def lm358(nome, modo, dt=1e-7):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="LM358")
        liga(u, {"1IN+": "p", "1IN-": "m", "2IN+": "gnd", "2IN-": "o2", "VCC": "vcc", "1OUT": "o", "2OUT": "o2", "GND": "gnd"})
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=12.0)
        par = {"ganho": dict(type=402, amplMAX=0.2, offset=0.5, f=1e3), "sat": dict(type=402, amplMAX=1.5, offset=1.0, f=1e3),
               "banda": dict(type=402, amplMAX=0.02, offset=0.05, f=10e3), "slew": dict(type=404, amplMAX=5.0, offset=0.0, f=10e3, d=0.5)}[modo]
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_in")
        for kk, v in par.items():
            cmd("SETP", "SIGNAL.1", kk, v)
        if modo == "slew":
            peca("R.2", "R", "o", "m", 12, R=1.0)
        else:
            peca("R.1", "R", "m", "gnd", 8, R=1e3 if modo == "banda" else 10e3); peca("R.2", "R", "o", "m", 12, R=100e3)
        peca("U.2", "U", "p", "gnd", 16); r_ = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_in"}); assert "ERRO" not in r_, r_
        peca("R.3", "R", "o", "gnd", 20, R=10e3)
        volt("VOLT.1", "v_o", "o", "gnd", 50); volt("VOLT.2", "v_p", "p", "gnd", 54)
        return roda(nome, dt, 3e-3 if modo in ("ganho", "sat") else 0.5e-3)
    for nome, modo, dt in (("ci_lm358_ganho", "ganho", 1e-7), ("ci_lm358_ganho_1us", "ganho", 1e-6)):
        z, seg, r = lm358(nome, modo, dt)
        if z is not None:
            m = z["t"] > 2e-3; g = float(np.polyfit(z["v_p"][m], z["v_o"][m], 1)[0])
            ok(not r.get("avisos") and abs(g - 11 / (1 + 11 / 1e5)) < 0.002, f"LM358 não inversor (10 kΩ e 100 kΩ), passo de {dt * 1e6:g} µs: ganho {g:.4f} (11 com 100 dB: 10,9988)")
        else:
            ok(False, f"LM358 {modo}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = lm358("ci_lm358_sat", "sat")
    ok(z is not None and abs(float(z["v_o"].max()) - 10.5) < 0.01 and float(z["v_o"][z["t"] > 1e-3].min()) < 0.005,
       f"LM358 saturando com 12 V: a saída vai de {float(z['v_o'][z['t'] > 1e-3].min()) if z is not None else None:.4f} a {float(z['v_o'].max()) if z is not None else None:.4f} V (0 e VCC − 1,5 = 10,5)")
    z, seg, r = lm358("ci_lm358_banda", "banda")
    if z is not None:
        m = z["t"] > 0.3e-3; g = float((z["v_o"][m].max() - z["v_o"][m].min()) / (z["v_p"][m].max() - z["v_p"][m].min()))
        ok(abs(g - 101 / 2 ** 0.5) < 6, f"LM358 com ganho 101 a 10 kHz: {g:.1f} (a banda de 1 MHz põe o polo em ~9,9 kHz: 101/√2 = 71,4)")
    else:
        ok(False, f"LM358 banda: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = lm358("ci_lm358_slew", "slew")
    if z is not None:
        t, vo = z["t"], z["v_o"]; k = np.where(np.diff(t) > 0)[0]; d = np.diff(vo)[k] / np.diff(t)[k] / 1e6
        ok(abs(float(d.max()) - 0.3) < 0.02 and abs(float(d.min()) + 0.3) < 0.02 and abs(float(vo.max()) - 5) < 0.01,
           f"LM358 seguidor num degrau de 0 a 5 V: sobe a {float(d.max()):.3f} V/µs e desce a {float(d.min()):.3f} V/µs (0,3), sem sobressinal ({float(vo.max()):.4f} V)")
    else:
        ok(False, f"LM358 slew: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 20. o LM393 com 5 V: a entrada + numa senoide de 2,5 ± 1 V a 10 kHz, a − em 2,5 V, 10 kΩ de pull-up ao 5 V; o comparador 2
    # com a + no 5 V (saída solta, puxada)
    api("editor/novo", {"modo": "descartar"})
    u = poe_ci(id_="LM393")
    liga(u, {"1IN+": "p", "1IN-": "ref", "2IN+": "vcc", "2IN-": "ref", "VCC": "vcc", "1OUT": "o", "2OUT": "o2", "GND": "gnd"})
    peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0); peca("U.3", "U", "ref", "gnd", 8, type=401, uDC=2.5)
    cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_in")
    for kk, v in dict(type=402, amplMAX=1.0, offset=2.5, f=10e3).items():
        cmd("SETP", "SIGNAL.1", kk, v)
    peca("U.2", "U", "p", "gnd", 12); r_ = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_in"}); assert "ERRO" not in r_, r_
    peca("R.1", "R", "vcc", "o", 16, R=10e3); peca("R.2", "R", "vcc", "o2", 20, R=10e3)
    volt("VOLT.1", "v_o", "o", "gnd", 50); volt("VOLT.2", "v_p", "p", "gnd", 54); volt("VOLT.3", "v_o2", "o2", "gnd", 58)
    z, seg, r = roda("ci_lm393", 1e-8, 0.3e-3)
    if z is not None:
        t, vp, vo = z["t"], z["v_p"], z["v_o"]; m = t > 20e-6; ac = vp > 2.5; sai = vo > 2.5
        cr = np.where((ac[1:] != ac[:-1]) & m[1:])[0] + 1
        at = float(np.mean([(t[k + int(np.argmax(sai[k:] == ac[k]))] - t[k]) * 1e6 for k in cr]))
        ok(not r.get("avisos") and len(cr) > 4 and abs(at - 0.3) < 0.03 and abs(float(vo[m].min()) - 5 * 60 / 10060) < 0.005 and abs(float(vo.max()) - 5) < 0.01 and float(z["v_o2"][m].min()) > 4.99,
           f"LM393: a saída segue a comparação {at:.3f} µs depois (0,3), vai de {float(vo[m].min()):.4f} V (60 Ω contra 10 kΩ: 0,030) a {float(vo.max()):.3f} V; a saída solta fica no pull-up ({float(z['v_o2'][m].min()):.3f} V)")
    else:
        ok(False, f"LM393: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 21. o ACS712: uma corrente pelo IP+ → IP− (o IP− em 100 V: o caminho é isolado), VCC de 5 V (ou 4,5 V: a saída é
    # proporcional ao VCC), 10 kΩ no VIOUT. A senoide de 1 kHz dá VIOUT = VCC/2 + S·I·VCC/5; o degrau de 0 a 5 A sobe com a
    # constante de 1,7 kΩ · 1,17 nF ≈ 2 µs, ou 1,7 kΩ · 11,2 nF ≈ 19 µs com 10 nF no FILTER
    def acs(nome, ident, forma, amp, vcc=5.0, cf=None):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"IP+": "ipp", "IP-": "hv", "VCC": "vcc", "VIOUT": "out", "FILTER": "filt", "GND": "gnd"})
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=vcc); peca("U.9", "U", "hv", "gnd", 8, type=401, uDC=100.0)
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "i_in")
        par = dict(type=402, amplMAX=amp, offset=0.0, f=1e3) if forma == "seno" else dict(type=404, amplMAX=amp, offset=0.0, f=10e3, d=0.5)
        for kk, v in par.items():
            cmd("SETP", "SIGNAL.1", kk, v)
        peca("I.1", "I", "hv", "ipp", 12); r_ = api("editor/fonte_sinal", {"nome": "I.1", "sinal": "i_in"}); assert "ERRO" not in r_, r_
        peca("R.1", "R", "out", "gnd", 16, R=10e3)
        if cf:
            peca("C.1", "C", "filt", "gnd", 20, C=cf)
        volt("VOLT.1", "v_out", "out", "gnd", 50)
        cmd("CREATE", "AMP.1", 54, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_p"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "I.1"})
        return roda(nome, 1e-7, 3e-3 if forma == "seno" else 0.3e-3)
    for ident, sens, amp, vcc in (("ACS712-05B", 0.185, 4.0, 5.0), ("ACS712-20A", 0.100, 15.0, 5.0), ("ACS712-30A", 0.066, 25.0, 5.0), ("ACS712-05B", 0.185, 4.0, 4.5)):
        z, seg, r = acs(f"ci_{ident}_{int(vcc * 10)}", ident, "seno", amp, vcc)
        if z is not None:
            m = z["t"] > 1e-3; a_, b_ = np.polyfit(z["i_p"][m], z["v_out"][m], 1); esp = sens * vcc / 5
            ok(not r.get("avisos") and abs(abs(a_) - esp) < 0.01 * esp and abs(b_ - vcc / 2) < 0.005,
               f"{ident} com VCC de {vcc:g} V e o IP− em 100 V: VIOUT = {b_:.4f} V + {abs(a_) * 1e3:.1f} mV/A · I ({vcc / 2:g} V + {esp * 1e3:.1f} mV/A)")
        else:
            ok(False, f"{ident}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    for cf, tau in ((None, 1.7e3 * 1.17e-9), (10e-9, 1.7e3 * 11.17e-9)):
        z, seg, r = acs("ci_acs712_degrau" + ("_cf" if cf else ""), "ACS712-05B", "degrau", 5.0, cf=cf)
        if z is not None:
            t, i_, v = z["t"], z["i_p"], z["v_out"]; k = int(np.argmax((t > 0.1e-3) & (i_ > 2.5) & (np.roll(i_, 1) < 2.5)))
            alvo = 2.5 + 0.63 * 0.185 * 5; j = k + int(np.argmax(v[k:] > alvo)); tt = (t[j] - t[k]) * 1e6
            ok(abs(tt - tau * 1e6) < 0.15 * tau * 1e6, f"ACS712 num degrau de 5 A{' com 10 nF no FILTER' if cf else ''}: 63 % em {tt:.2f} µs (1,7 kΩ · {(1.17e-9 + (cf or 0)) * 1e9:.2f} nF = {tau * 1e6:.2f} µs)")
        else:
            ok(False, f"ACS712 degrau: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 22. o AMC1301: o lado de entrada (GND1, INN) numa quadrada de 0 a 300 V a 20 kHz, INP = INN + uma senoide de ±200 mV a
    # 1 kHz (ou ±400 mV: corta), VDD1 e VDD2 de 5 V, 10 kΩ em cada saída. OUTP − OUTN = 8,2 · v_in, em torno de 1,39 V, sem
    # nada do salto de 300 V; o degrau chega à metade ~1,6 µs depois
    def amc(nome, amp, forma="seno"):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="AMC1301")
        liga(u, {"VDD1": "vdd1", "INP": "inp", "INN": "g1", "GND1": "g1", "VDD2": "vdd2", "OUTP": "op", "OUTN": "on", "GND2": "gnd"})
        for k_, (nome_s, par) in enumerate((("u_cm", dict(type=404, amplMAX=300.0, offset=0.0, f=20e3, d=0.5)),
                                            ("u_in", dict(type=402, amplMAX=amp, offset=0.0, f=1e3) if forma == "seno" else dict(type=404, amplMAX=amp, offset=0.0, f=10e3, d=0.5)))):
            cmd("CREATE", f"SIGNAL.{k_ + 1}", 4 + 12 * k_, 55, "SIGNAL"); cmd("OUTNODE", f"SIGNAL.{k_ + 1}", 0, nome_s)
            for kk, v in par.items():
                cmd("SETP", f"SIGNAL.{k_ + 1}", kk, v)
        peca("U.1", "U", "g1", "gnd", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_cm"}); assert "ERRO" not in r_, r_
        peca("U.2", "U", "inp", "g1", 8); r_ = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_in"}); assert "ERRO" not in r_, r_
        peca("U.3", "U", "vdd1", "g1", 12, type=401, uDC=5.0); peca("U.4", "U", "vdd2", "gnd", 16, type=401, uDC=5.0)
        peca("R.1", "R", "op", "gnd", 20, R=10e3); peca("R.2", "R", "on", "gnd", 24, R=10e3)
        volt("VOLT.1", "v_op", "op", "gnd", 50); volt("VOLT.2", "v_on", "on", "gnd", 54); volt("VOLT.3", "v_in", "inp", "g1", 58)
        return roda(nome, 1e-7, 3e-3 if forma == "seno" else 0.2e-3)
    z, seg, r = amc("ci_amc1301", 0.2)
    if z is not None:
        t = z["t"]; m = t > 1e-3; d = z["v_op"] - z["v_on"]; cm = (z["v_op"] + z["v_on"]) / 2
        # a saída atrasada de ~1,6 µs: compara com a entrada 16 amostras antes
        g, b = np.polyfit(z["v_in"][:-16][m[16:]], d[16:][m[16:]], 1)
        ok(not r.get("avisos") and abs(g - 8.2) < 0.08 and abs(b) < 0.005 and abs(float(cm[m].mean()) - 1.39) < 0.005 and float(cm[m].max() - cm[m].min()) < 0.01,
           f"AMC1301 com o lado de entrada pulando de 0 a 300 V: OUTP − OUTN = {g:.3f} · v_in {b:+.4f} (8,2), em torno de {float(cm[m].mean()):.4f} V (1,39), o modo comum variando {float(cm[m].max() - cm[m].min()) * 1e3:.2f} mV")
    else:
        ok(False, f"AMC1301: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = amc("ci_amc1301_corta", 0.4)
    ok(z is not None and abs(float((z["v_op"] - z["v_on"]).max()) - 2.49) < 0.01 and abs(float((z["v_op"] - z["v_on"]).min()) + 2.49) < 0.01,
       f"AMC1301 com ±400 mV na entrada: a saída corta em {float((z['v_op'] - z['v_on']).min()) if z is not None else None:.3f} e {float((z['v_op'] - z['v_on']).max()) if z is not None else None:.3f} V (±2,49)")
    z, seg, r = amc("ci_amc1301_degrau", 0.2, "degrau")
    if z is not None:
        t = z["t"]; d = z["v_op"] - z["v_on"]; vi = z["v_in"]
        su = np.where((vi[1:] > 0.1) & (vi[:-1] < 0.1) & (t[1:] > 20e-6))[0] + 1
        at = float(np.mean([(t[k + int(np.argmax(d[k:] > 0.82))] - t[k]) * 1e6 for k in su]))
        ok(len(su) > 0 and abs(at - 1.6) < 0.15, f"AMC1301 num degrau de 200 mV: metade da saída em {at:.2f} µs (~1,6 no chip: 0,8 µs de atraso, o RC de 0,8 µs e o passo da medida)")
    else:
        ok(False, f"AMC1301 degrau: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 23. o TCA785 com 15 V: a rede (127 V, 60 Hz) por 1 MΩ no VSYNC, R9 = 60,4 kΩ e C10 = 47 nF (rampa de 3,1·1,1/(R9·C10)
    # ≈ 1201 V/s, de 0,225 V, 80 µs depois de cada passagem por zero), V11 numa fonte, 150 Ω em Q1 e Q2, 10 kΩ de pull-up
    # em Q1N, Q2N, QU e QZ, I no VS por 10 kΩ. O disparo em 80 µs + (V11 − 0,225)/1201 depois de cada zero: Q2 na meia onda
    # positiva, Q1 na negativa, 30 µs cada (620 µs/nF com o C12)
    def tca(nome, v11=3.5, c12=None, pino12=False, longo=False, inibe=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="TCA785")
        liga(u, {"VS": "vs", "GND": "gnd", "VSYNC": "s", "V11": "v11", "R9": "r9", "C10": "c10", "I": "inh", "L": "l", "C12": "c12",
                 "Q1": "q1", "Q2": "q2", "Q1N": "q1n", "Q2N": "q2n", "QU": "qu", "QZ": "qz", "VREF": "vref"})
        peca("U.1", "U", "vs", "gnd", 4, type=401, uDC=15.0); peca("U.2", "U", "ac", "gnd", 8, type=402, uMAX=179.6, f=60.0, phase=0.0)
        peca("R.1", "R", "ac", "s", 12, R=1e6); peca("U.3", "U", "v11", "gnd", 16, type=401, uDC=v11)
        peca("R.2", "R", "r9", "gnd", 20, R=60.4e3); peca("C.1", "C", "c10", "gnd", 24, C=47e-9)
        peca("R.3", "R", "inh", "gnd" if inibe else "vs", 28, R=10e3)
        peca("R.4", "R", "q1", "gnd", 32, R=150.0); peca("R.5", "R", "q2", "gnd", 36, R=150.0)
        for k_, q in enumerate(("q1n", "q2n", "qu", "qz")):
            peca(f"R.{10 + k_}", "R", "vs", q, 40 + 4 * k_, R=10e3)
        peca("R.8", "R", "vref", "gnd", 64, R=10e3)
        if c12:
            peca("C.2", "C", "c12", "gnd", 56, C=c12)
        if pino12:
            peca("R.6", "R", "c12", "gnd", 56, R=1e-3)
        if longo:
            peca("R.7", "R", "l", "gnd", 60, R=1e-3)
        for k_, (rot, no) in enumerate((("v_c10", "c10"), ("v_q1", "q1"), ("v_q2", "q2"), ("v_q1n", "q1n"), ("v_q2n", "q2n"), ("v_qu", "qu"), ("v_qz", "qz"), ("v_ref", "vref"))):
            volt(f"VOLT.{k_ + 1}", rot, no, "gnd", 4 + 6 * k_)
        return roda(nome, 1e-6, 0.04)
    MEIA = 1 / 120
    def disparos(z, sinal="v_q2", nivel=5.0):
        sobe, desce = bordas(z["t"], z[sinal], nivel)
        return sobe, desce, [float((x % MEIA) * 1e3) for x in sobe]
    z, seg, r = tca("ci_tca785")
    if z is not None:
        t = z["t"]; esp = (80e-6 + (3.5 - 0.225) / (3.1 * 1.1 / (60.4e3 * 47e-9))) * 1e3
        s2, d2, f2 = disparos(z); s1, d1, f1 = disparos(z, "v_q1")
        pos2 = all((x % (1 / 60)) < MEIA for x in s2); neg1 = all((x % (1 / 60)) > MEIA for x in s1)
        larg = [(b - a) * 1e6 for a, b in zip(list(s2) + list(s1), list(d2) + list(d1))]
        m = t > 0.02
        ok(len(s2) == 3 and len(s1) == 2 and pos2 and neg1 and all(abs(x - esp) < 0.01 for x in f2 + f1) and all(abs(x - 30) < 1.5 for x in larg)
           and abs(float(z["v_q2"].max()) - 12.83) < 0.1,
           f"TCA785, V11 = 3,5 V: Q2 dispara {['%.3f' % x for x in f2]} ms depois do zero na meia onda positiva, Q1 {['%.3f' % x for x in f1]} na negativa ({esp:.3f}: α ≈ {esp * 21.6:.1f}°), {['%.0f' % x for x in larg]} µs (30), alto {float(z['v_q2'].max()):.2f} V (VS − 2 V − 2 Ω·85 mA)")
        ok(abs(float(z["v_c10"][m].max()) - 10.14) < 0.05 and abs(float(z["v_c10"][m].min()) - 0.225) < 0.01 and abs(float(z["v_ref"].mean()) - 3.1) < 0.01,
           f"TCA785: a rampa de {float(z['v_c10'][m].min()):.3f} a {float(z['v_c10'][m].max()):.2f} V (0,225 a 10,14), VREF {float(z['v_ref'].mean()):.3f} V (3,1)")
        su, de = bordas(t, z["v_qu"], 7.5); zs_, zd = bordas(t, z["v_qz"], 7.5); ns, nd = bordas(t, z["v_q2n"], 7.5)
        ok([round(x, 4) for x in su] == [round(x, 4) for x in s1] and [round(x, 4) for x in de[1:]] == [round(x, 4) for x in s2[1:]]
           and len(zd) == 5 and all(abs((b - a) * 1e6 - 30) < 1.5 for a, b in zip(zd, zs_)) and [round(x, 4) for x in nd] == [round(x, 4) for x in s2],
           f"TCA785: QU sobe no disparo de Q1 e desce no de Q2 (sobe {['%.3f' % (x * 1e3) for x in su]} ms), QZ baixo em cada pulso ({len(zd)}), Q2N o inverso de Q2")
    else:
        ok(False, f"TCA785: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = tca("ci_tca785_v9", v11=9.0); z2, seg, r2 = tca("ci_tca785_v11", v11=11.0)
    f2 = disparos(z)[2] if z is not None else []; n2 = len(disparos(z2)[0]) if z2 is not None else -1
    esp = (80e-6 + (9.0 - 0.225) / (3.1 * 1.1 / (60.4e3 * 47e-9))) * 1e3
    ok(f2 and all(abs(x - esp) < 0.01 for x in f2) and n2 == 0,
       f"TCA785: V11 = 9 V dispara em {['%.3f' % x for x in f2]} ms ({esp:.3f}: α ≈ {esp * 21.6:.0f}°); V11 = 11 V, acima do pico da rampa: {n2} pulsos (0)")
    z, seg, r = tca("ci_tca785_c12", c12=1e-9)
    s2, d2, _ = disparos(z) if z is not None else ([], [], [])
    lg = [(b - a) * 1e6 for a, b in zip(s2, d2)]
    ok(lg and all(530 < x < 760 for x in lg), f"TCA785 com C12 = 1 nF: pulsos de {['%.0f' % x for x in lg]} µs (530 a 760, 620 típico)")
    z, seg, r = tca("ci_tca785_p12", pino12=True)
    s2, d2, _ = disparos(z) if z is not None else ([], [], [])
    fim = [float((b % (1 / 60)) * 1e3) for b in d2]
    ok(fim and all(abs(x - MEIA * 1e3) < 0.01 for x in fim), f"TCA785 com o pino 12 no GND: Q2 vai até {['%.3f' % x for x in fim]} ms (180°: 8,333)")
    z, seg, r = tca("ci_tca785_l", longo=True)
    if z is not None:
        sobe, desce = bordas(z["t"], z["v_q2n"], 7.5); s2, d2, _ = disparos(z)
        fim = [float((b % (1 / 60)) * 1e3) for b in sobe]
        ok(fim and all(abs(x - MEIA * 1e3) < 0.01 for x in fim) and all(abs((b - a) * 1e6 - 30) < 1.5 for a, b in zip(s2, d2)),
           f"TCA785 com o L no GND: Q2N fica baixo do disparo até {['%.3f' % x for x in fim]} ms (180°); Q2 segue curto")
    else:
        ok(False, f"TCA785 L: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = tca("ci_tca785_i", inibe=True)
    ok(z is not None and float(z["v_q1"].max()) < 0.1 and float(z["v_q2"].max()) < 0.1 and float(z["v_q1n"].min()) > 14.9 and float(z["v_qz"].min()) > 14.9 and float(z["v_qu"].min()) < 1,
       f"TCA785 com o I no GND: Q1, Q2, Q1N, Q2N e QZ parados ({float(z['v_q2'].max()) if z is not None else float('nan'):.2f} V); o QU segue")
    # 24. o MOC3021 e o MOC3041. Em CC (o LED de 5 V por R_led, com terra próprio, aceso aos 4,2 ms; o MOC3021 com 100 V
    # por 1 kΩ entre MT2 e MT1, o MOC3041 com 4 V por 22 Ω, dentro da janela do zero): com ~17 mA no LED o TRIAC conduz com
    # 1,8 V (o VTM típico com 100 mA); com 7 mA não, com 9 mA sim (o limiar típico de 8 mA); o MOC3041 com 100 V não liga.
    # Na rede de 127 V (50 Ω, o LED aceso aos 4,2 ms, no pico): o MOC3021 conduz na hora; o MOC3041 espera o zero
    def moc(nome, ident, r_led=220.0, ca=False, vdc=None):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"A": "a", "K": "k", "MT2": "o", "MT1": "gnd"})
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "sq")
        for kk, v in dict(type=404, amplMAX=5.0, offset=0.0, f=1.0, d=0.5).items():
            cmd("SETP", "SIGNAL.1", kk, v)
        cmd("CREATE", "DELAY.1", 12, 55, "DELAY"); cmd("INNODE", "DELAY.1", 0, "sq"); cmd("OUTNODE", "DELAY.1", 0, "u_led"); cmd("SETP", "DELAY.1", "T", 4.2e-3)
        peca("U.1", "U", "p", "k", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_led"}); assert "ERRO" not in r_, r_
        peca("R.1", "R", "p", "a", 8, R=r_led)
        if ca:
            peca("U.2", "U", "ac", "gnd", 12, type=402, uMAX=179.6, f=60.0, phase=0.0); peca("R.2", "R", "ac", "o", 16, R=50.0)
        else:
            vdc = vdc or (4.0 if ident == "MOC3041" else 100.0)
            peca("U.2", "U", "ac", "gnd", 12, type=401, uDC=vdc); peca("R.2", "R", "ac", "o", 16, R=1e3 if vdc > 50 else 22.0)
        volt("VOLT.1", "v_led", "a", "k", 50); volt("VOLT.2", "v_mt", "o", "gnd", 56); volt("VOLT.3", "v_ac", "ac", "gnd", 62)
        cmd("CREATE", "AMP.1", 68, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_mt"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "R.2"})
        cmd("CREATE", "AMP.2", 74, 40, "AMP"); cmd("OUTNODE", "AMP.2", 0, "i_led"); api("editor/mede", {"nome": "AMP.2", "tipo": "I", "componente": "R.1"})
        return roda(nome, 1e-6, 0.03 if ca else 6e-3)
    for ident, vf, i_vf in (("MOC3021", 1.15, 10e-3), ("MOC3041", 1.25, 30e-3)):
        z, seg, r = moc(f"ci_{ident.lower()}", ident)
        z7, seg, r7 = moc(f"ci_{ident.lower()}_7ma", ident, r_led=(5.0 - 1.1) / 7e-3)
        z9, seg, r9 = moc(f"ci_{ident.lower()}_9ma", ident, r_led=(5.0 - 1.1) / 9e-3)
        zf, seg, rf = moc(f"ci_{ident.lower()}_vf", ident, r_led=(5.0 - vf) / i_vf)
        zh = moc("ci_moc3041_100v", ident, vdc=100.0)[0] if ident == "MOC3041" else z
        if None not in (z, z7, z9, zf, zh):
            v0 = float(z["v_ac"][-1])
            ok(abs(float(z["v_mt"][-1]) - 1.79) < 0.03 and abs(float(z["i_mt"][-1]) - 0.1) < 0.005 and float(z["v_mt"][3000]) > v0 - 0.1
               and float(z7["v_mt"][-1]) > v0 - 0.1 and float(z9["v_mt"][-1]) < 2 and abs(float(zf["v_led"][-1]) - vf) < 0.01 and (ident != "MOC3041" or float(zh["v_mt"][-1]) > 99),
               f"{ident} em CC ({v0:.0f} V): antes do LED {float(z['v_mt'][3000]):.1f} V; com o LED, {float(z['v_mt'][-1]):.3f} V com {float(z['i_mt'][-1]) * 1e3:.1f} mA (VTM 1,8 V com 100 mA); "
               f"7 mA no LED: {float(z7['v_mt'][-1]):.1f} V (não dispara), 9 mA: {float(z9['v_mt'][-1]):.2f} V (dispara); VF {float(zf['v_led'][-1]):.3f} V com {i_vf * 1e3:.0f} mA ({vf}); "
               + (f"com 100 V: {float(zh['v_mt'][-1]):.1f} V (fora da janela do zero: não liga)" if ident == "MOC3041" else "liga com qualquer tensão"))
        else:
            ok(False, f"{ident} em CC: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    za, seg, ra = moc("ci_moc3021_ca", "MOC3021", ca=True); zb, seg, rb = moc("ci_moc3041_ca", "MOC3041", ca=True)
    if za is not None and zb is not None:
        t = za["t"]; ia = int(np.argmax(np.abs(za["i_mt"]) > 0.1)); ib = int(np.argmax(np.abs(zb["i_mt"]) > 0.1))
        m = t >= t[-1] - 1 / 60
        efa, efb = (float(np.sqrt(np.mean(z_["i_mt"][m] ** 2))) for z_ in (za, zb))
        ok(abs(t[ia] - 4.2e-3) < 20e-6 and abs(float(za["v_ac"][ia])) > 179 and 8.34e-3 < t[ib] < 8.6e-3 and abs(float(zb["v_ac"][ib])) < 20
           and abs(efa - 2.17) < 0.03 and abs(efb - 2.17) < 0.03,
           f"na rede, LED aos 4,2 ms: o MOC3021 conduz em {t[ia] * 1e3:.3f} ms com a rede em {float(za['v_ac'][ia]):.0f} V; o MOC3041 espera o zero e conduz em {t[ib] * 1e3:.3f} ms, "
           f"com {float(zb['v_ac'][ib]):.1f} V (menos de 20 V); depois, {efa:.3f} e {efb:.3f} A eficazes (127 V / (50 + 8 Ω) menos 1 V do TRIAC de saída)")
    else:
        ok(False, f"MOC na rede: a rodada não terminou ({ra.get('estado')}: {ra.get('erro')} / {rb.get('estado')}: {rb.get('erro')})")
    # 25. o TL494 com 15 V, RT 12 kΩ e CT 10 nF (o teste da folha: 10 kHz típicos). Os amplificadores parados (+ no GND, −
    # no REF) ou seguidores de uma tensão (o FEEDBACK nela); os coletores com 1 kΩ ao VCC e os emissores no GND
    def tl494(nome, vcc=15.0, dtc=None, fb1=None, fb2=None, oc="ref", seguidor=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="TL494")
        liga(u, {"1IN+": "p1", "1IN-": "m1", "FEEDBACK": "fb", "DTC": "dtc", "CT": "ct", "RT": "rt", "GND": "gnd", "C1": "c1", "E1": "e1",
                 "E2": "e2", "C2": "c2", "VCC": "vcc", "OUTCTRL": "oc", "REF": "ref", "2IN-": "m2", "2IN+": "p2"})
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=vcc)
        peca("R.1", "R", "rt", "gnd", 8, R=12e3); peca("C.1", "C", "ct", "gnd", 12, C=10e-9)
        if dtc is None:
            peca("R.2", "R", "dtc", "gnd", 16, R=1.0)
        else:
            peca("U.2", "U", "dtc", "gnd", 16, type=401, uDC=dtc)
        for n, fb, x in (("1", fb1, 20), ("2", fb2, 28)):
            if fb is None:
                peca(f"R.p{n}", "R", f"p{n}", "gnd", x, R=1.0); peca(f"R.m{n}", "R", f"m{n}", "ref", x + 4, R=1e3)
            else:
                peca(f"U.p{n}", "U", f"p{n}", "gnd", x, type=401, uDC=fb); peca(f"R.m{n}", "R", f"m{n}", "fb", x + 4, R=1e3)
        peca("R.3", "R", "oc", oc, 36, R=1.0)
        peca("R.4", "R", "vcc", "c1", 40, R=1e3); peca("R.5", "R", "vcc", "c2", 44, R=1e3)
        peca("R.6", "R", "e1", "gnd", 48, R=1e3 if seguidor else 1e-3); peca("R.7", "R", "e2", "gnd", 52, R=1e-3)
        if seguidor:
            peca("R.8", "R", "c1", "vcc", 56, R=1e-3)
        peca("R.9", "R", "ref", "gnd", 60, R=10e3); peca("R.10", "R", "fb", "gnd", 64, R=10e6)
        volt("VOLT.1", "v_ct", "ct", "gnd", 50); volt("VOLT.2", "v_c1", "c1", "gnd", 56); volt("VOLT.3", "v_c2", "c2", "gnd", 62)
        volt("VOLT.4", "v_fb", "fb", "gnd", 68); volt("VOLT.5", "v_ref", "ref", "gnd", 74); volt("VOLT.6", "v_e1", "e1", "gnd", 80)
        return roda(nome, 0.05e-6, 2e-3)

    def pulsos(z, rot, nivel=7.5):
        """A frequência e a fração de cada pulso (saída baixa), na 2ª metade."""
        t = z["t"]; m = t > t[-1] / 2; on = z[rot][m] < nivel; tm = t[m]
        sob = np.where(on[1:] & ~on[:-1])[0]; des = np.where(~on[1:] & on[:-1])[0]
        if len(sob) < 2:
            return 0.0, float(on.mean())
        T = float(np.mean(np.diff(tm[sob])))
        w = [tm[d] - tm[a] for a in sob for d in des[des > a][:1]]
        return 1 / T, float(np.mean(w)) / T

    z, seg, r = tl494("ci_tl494_osc")
    if z is not None:
        m = z["t"] > 1e-3; f_ct = pulsos({"t": z["t"], "v": -z["v_ct"]}, "v", -0.3)[0]
        (f1, d1), (f2, d2) = pulsos(z, "v_c1"), pulsos(z, "v_c2")
        ok(abs(f_ct - 10e3) < 200 and float(z["v_ct"][m].min()) < 0.05 and abs(float(z["v_ct"][m].max()) - 3.0) < 0.02 and abs(f1 - f_ct / 2) < 50
           and abs(f2 - f_ct / 2) < 50 and abs(d1 - 0.48) < 0.01 and abs(d2 - 0.48) < 0.01 and abs(float(z["v_ref"][-1]) - 5.0) < 0.02,
           f"TL494, oscilador: {f_ct:.0f} Hz (10 kHz típicos com 12 kΩ / 10 nF), rampa de {float(z['v_ct'][m].min()):.3f} a {float(z['v_ct'][m].max()):.3f} V (3 V); "
           f"push-pull: C1 {f1:.0f} Hz com {d1:.1%}, C2 {f2:.0f} Hz com {d2:.1%} (metade da frequência; ~3% de tempo morto); REF {float(z['v_ref'][-1]):.3f} V")
    else:
        ok(False, f"TL494, oscilador: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = tl494("ci_tl494_dtc", dtc=1.5)
    if z is not None:
        (f1, d1), (f2, d2) = pulsos(z, "v_c1"), pulsos(z, "v_c2")
        ok(abs(d1 - (3.0 - 1.61) / 3 / 2) < 0.005 and abs(d2 - d1) < 0.002,
           f"TL494, DTC em 1,5 V: C1 {d1:.1%}, C2 {d2:.1%} ((3 − 1,5 − 0,11)/3 de cada ciclo, metade para cada saída: 23,2%)")
    else:
        ok(False, f"TL494, DTC: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    res = {}
    for fb in (0.5, 2.0, 3.6):
        z, seg, r = tl494(f"ci_tl494_fb{int(fb * 10)}", fb1=fb, oc="gnd")
        res[fb] = (float(z["v_fb"][-1]), pulsos(z, "v_c1"), pulsos(z, "v_c2")) if z is not None else None
    z, seg, r = tl494("ci_tl494_ea2", fb1=1.0, fb2=2.5, oc="gnd")
    res["ea2"] = (float(z["v_fb"][-1]), pulsos(z, "v_c1"), pulsos(z, "v_c2")) if z is not None else None
    if None not in res.values():
        ok(abs(res[0.5][0] - 0.5) < 0.01 and abs(res[0.5][1][1] - 0.963) < 0.01 and abs(res[2.0][1][1] - 0.5) < 0.01
           and res[3.6][1][1] == 0 and abs(res["ea2"][0] - 2.5) < 0.01 and abs(res["ea2"][1][1] - 1 / 3) < 0.01
           and all(abs(v[1][1] - v[2][1]) < 0.002 and (v[1][1] == 0 or abs(v[1][0] - 9960) < 200) for v in res.values()),
           f"TL494, FEEDBACK (saídas em paralelo, {res[2.0][1][0]:.0f} Hz): 0,5 V → {res[0.5][1][1]:.1%} (97%); 2 V → {res[2.0][1][1]:.1%}; "
           f"3,6 V → {res[3.6][1][1]:.1%} (zero acima de 3,5 V); o amplificador 1 em 1 V e o 2 em 2,5 V: FEEDBACK {res['ea2'][0]:.3f} V, "
           f"{res['ea2'][1][1]:.1%} (o que pede o pulso mais curto manda)")
    else:
        ok(False, f"TL494, FEEDBACK: uma rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z6, seg, r6 = tl494("ci_tl494_6v", vcc=6.0); z7, seg, r7 = tl494("ci_tl494_7v", vcc=7.0)
    zs, seg, rs = tl494("ci_tl494_seg", seguidor=True, oc="gnd")
    if None not in (z6, z7, zs):
        ok(abs(float(z6["v_ref"][-1])) < 0.01 and float(z6["v_c1"].min()) > 5.9 and abs(float(z7["v_ref"][-1]) - 5.0) < 0.02 and pulsos(z7, "v_c1", 3.5)[1] > 0.4
           and abs(float(zs["v_e1"].max()) - 15 * 1e3 / (1e3 + 2.5)) < 0.01,
           f"TL494: com 6 V no VCC, REF {float(z6['v_ref'][-1]):.2f} V e as saídas paradas; com 7 V, REF {float(z7['v_ref'][-1]):.3f} V e pulsando; "
           f"a saída como seguidor de emissor (1 kΩ ao GND): {float(zs['v_e1'].max()):.3f} V com 15 V no coletor")
    else:
        ok(False, f"TL494, VCC / seguidor: uma rodada não terminou ({r6.get('estado')}: {r6.get('erro')})")
    # 26. o LM2596: um buck com L 33 µH, C 220 µF (50 mΩ de ESR) e um diodo Schottky; o ajustável com R1 1 kΩ e R2 3,01 kΩ
    # (1,23·4,01 = 4,93 V), a carga de 10 Ω e, aos 6 ms, mais 3,33 Ω em paralelo (0,5 → 2 A)
    def lm2596(nome, ident="LM2596-ADJ", vin=12.0, vo=None, L=33e-6, onoff=None, curto=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"VIN": "vin", "OUTPUT": "sw", "GND": "gnd", "FB": "fb" if ident == "LM2596-ADJ" else "o", "ONOFF": "on"})
        r1, r2 = ((vo or 5.0) / 0.5, (vo or 5.0) / 1.5) if vo else (10.0, 10.0 / 3)
        peca("U.1", "U", "vin", "gnd", 4, type=401, uDC=vin)
        peca("L.1", "L", "sw", "o", 8, L=L); peca("D.1", "D", "gnd", "sw", 12, uF=0.4, rON=0.03, rOFF=1e8)
        peca("C.1", "C", "o", "ce", 16, C=220e-6); peca("R.1", "R", "ce", "gnd", 20, R=0.05)
        peca("R.2", "R", "o", "gnd", 24, R=r1)
        peca("S.1", "S", "o", "x", 28); peca("R.3", "R", "x", "gnd", 32, R=0.05 if curto else r2)
        if ident == "LM2596-ADJ":
            peca("R.4", "R", "fb", "gnd", 36, R=1e3); peca("R.5", "R", "o", "fb", 40, R=3.01e3)
        if onoff is None:
            peca("R.6", "R", "on", "gnd", 44, R=1.0)
        else:
            peca("U.2", "U", "on", "gnd", 44, type=401, uDC=onoff)
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "deg")
        for kk, v in dict(type=404, amplMAX=1.0, offset=0.0, f=50.0, d=0.5, phase=108.0).items():
            cmd("SETP", "SIGNAL.1", kk, v)
        cmd("CREATE", "GATE.1", 12, 55, "GATE"); cmd("INNODE", "GATE.1", 0, "deg"); api("editor/mede", {"nome": "GATE.1", "tipo": "G", "componente": "S.1"})
        volt("VOLT.1", "v_o", "o", "gnd", 50); volt("VOLT.2", "v_sw", "sw", "gnd", 56)
        cmd("CREATE", "AMP.1", 62, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_L"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "L.1"})
        cmd("CREATE", "AMP.2", 68, 40, "AMP"); cmd("OUTNODE", "AMP.2", 0, "i_in"); api("editor/mede", {"nome": "AMP.2", "tipo": "I", "componente": "U.1"})
        return roda(nome, 0.05e-6, 10e-3)

    def janela(z, k, a, b):
        m = (z["t"] >= a) & (z["t"] < b); return z[k][m]

    def comuta(z, a, b):
        """A frequência e o pulso do OUTPUT (acima de 2 V) na janela."""
        m = (z["t"] >= a) & (z["t"] < b); on = z["v_sw"][m] > 2; tm = z["t"][m]
        sob = np.where(on[1:] & ~on[:-1])[0]
        return (1 / float(np.mean(np.diff(tm[sob]))) if len(sob) > 2 else 0.0), float(on.mean())

    z, seg, r = lm2596("ci_lm2596")
    if z is not None:
        v1, v2, dip = janela(z, "v_o", 4e-3, 6e-3), janela(z, "v_o", 8e-3, 10e-3), float(janela(z, "v_o", 6e-3, 6.3e-3).min())
        il = janela(z, "i_L", 4e-3, 6e-3); f, d = comuta(z, 4e-3, 6e-3); pico = float(janela(z, "v_o", 0, 2e-3).max())
        ok(abs(float(v1.mean()) - 4.932) < 0.01 and abs(float(v2.mean()) - 4.932) < 0.01 and 140e3 < f < 155e3 and 0.55 < float(il.max() - il.min()) < 0.7
           and 4.75 < dip < 4.9 and abs(float(janela(z, "v_o", 6.4e-3, 7e-3).mean()) - 4.932) < 0.01 and pico < 5.4,
           f"LM2596-ADJ, 12 → 1,23·(1 + 3,01) = 4,93 V: {float(v1.mean()):.3f} V com 0,5 A e {float(v2.mean()):.3f} V com 2 A; {f / 1e3:.0f} kHz (150 típicos), "
           f"pulso {d:.1%}; ondulação de {float(il.max() - il.min()):.2f} A no indutor (0,62 A na conta da folha); o degrau de 0,5 → 2 A: "
           f"mínimo {dip:.3f} V, de volta em ~0,3 ms; na partida, até {pico:.2f} V")
    else:
        ok(False, f"LM2596-ADJ: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    res = {}
    for vin in (7.0, 40.0):
        z, seg, r = lm2596(f"ci_lm2596_{int(vin)}v", vin=vin)
        res[vin] = (float(janela(z, "v_o", 8e-3, 10e-3).mean()), float(np.ptp(janela(z, "v_o", 8e-3, 10e-3)))) if z is not None else None
    z, seg, r = lm2596("ci_lm2596_queda", vin=5.5)
    res["queda"] = (comuta(z, 8e-3, 10e-3)[1], float(janela(z, "v_o", 8e-3, 10e-3).mean())) if z is not None else None
    if None not in res.values():
        ok(all(abs(res[v][0] - 4.932) < 0.03 and res[v][1] < 0.08 for v in (7.0, 40.0)) and res["queda"][0] == 1.0 and 4.3 < res["queda"][1] < 4.6,
           f"LM2596-ADJ com 2 A: com 7 V na entrada, {res[7.0][0]:.3f} V ({res[7.0][1] * 1e3:.0f} mV de ondulação); com 40 V, {res[40.0][0]:.3f} V "
           f"({res[40.0][1] * 1e3:.0f} mV); com 5,5 V, a chave sempre ligada ({res['queda'][0]:.0%}) e {res['queda'][1]:.2f} V (5,5 − 1,16 V da chave − a queda no indutor)")
    else:
        ok(False, f"LM2596-ADJ, entrada: uma rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    zc, seg, rc = lm2596("ci_lm2596_curto", curto=True); zf, seg, rf = lm2596("ci_lm2596_off", onoff=2.0); zn, seg, rn = lm2596("ci_lm2596_on", onoff=1.0)
    if None not in (zc, zf, zn):
        ilc, iin = janela(zc, "i_L", 8e-3, 10e-3), abs(float(janela(zc, "i_in", 8e-3, 10e-3).mean()))
        ok(abs(float(ilc.max()) - 4.5) < 0.1 and float(janela(zc, "v_o", 8e-3, 10e-3).mean()) < 0.5 and iin < 0.5 and float(zf["v_o"].max()) < 0.01
           and abs(abs(float(zf["i_in"][-1])) - 80e-6) < 10e-6 and abs(float(zn["v_o"][-1]) - 4.932) < 0.03,
           f"LM2596-ADJ: em curto (0,05 Ω), {float(ilc.max()):.2f} A de pico (o limite de 4,5 A), {float(janela(zc, 'v_o', 8e-3, 10e-3).mean()):.2f} V e {iin:.2f} A médios da entrada; "
           f"ON/OFF em 2 V: desligado, {abs(float(zf['i_in'][-1])) * 1e6:.0f} µA da entrada (80 típicos); ON/OFF em 1 V: ligado, {float(zn['v_o'][-1]):.3f} V")
    else:
        ok(False, f"LM2596-ADJ, curto e ON/OFF: uma rodada não terminou ({rc.get('estado')}: {rc.get('erro')})")
    for ident, vo, vin, L in (("LM2596-3V3", 3.3, 12.0, 33e-6), ("LM2596-5V", 5.0, 12.0, 33e-6), ("LM2596-12V", 12.0, 24.0, 68e-6)):
        z, seg, r = lm2596(f"ci_{ident.lower().replace('-', '_')}", ident=ident, vin=vin, vo=vo, L=L)
        if z is not None:
            v1, v2 = float(janela(z, "v_o", 4e-3, 6e-3).mean()), float(janela(z, "v_o", 8e-3, 10e-3).mean())
            ok(abs(v1 - vo) < 0.01 * vo and abs(v2 - vo) < 0.01 * vo,
               f"{ident}, {vin:.0f} V na entrada: {v1:.3f} V com 0,5 A e {v2:.3f} V com 2 A ({vo} V; o FB direto na saída)")
        else:
            ok(False, f"{ident}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 27. o IRS2153D / IRS21531D com o VCC de 14 V, RT 36,5 kΩ (ou 7,15 kΩ) do RT ao CT, CT 1 nF, bootstrap de 100 nF e
    # 1 nF em cada saída (as condições da folha): 19 kHz (18,4 a 19,6) ou 93 kHz (88 a 100), 50%, o tempo morto de 1,1 µs
    # (0,6 no IRS21531D), 1,8 mA de consumo com 36,9 kΩ; 130 µA antes do UVLO; o UVLO em 11 / 9 V; o zener de 15,4 V; o CT
    # puxado ao terra para as duas saídas e o chip volta sozinho
    def irs(nome, ident="IRS2153D", rt=36.5e3, vcc=14.0, rv=1.0, rampa=False, sd=False, tfim=0.5e-3):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"VCC": "vcc", "RT": "rt", "CT": "ct", "COM": "gnd", "LO": "lo", "VS": "vs", "HO": "ho", "VB": "vb"})
        if rampa:
            cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_v")
            for kk, v in dict(type=403, amplMAX=7.0, offset=7.0, f=250.0).items():
                cmd("SETP", "SIGNAL.1", kk, v)
            peca("U.1", "U", "fv", "gnd", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_v"}); assert "ERRO" not in r_, r_
        else:
            peca("U.1", "U", "fv", "gnd", 4, type=401, uDC=vcc)
        peca("R.1", "R", "fv", "vcc", 8, R=rv); peca("C.1", "C", "vcc", "gnd", 12, C=10e-9)
        peca("R.2", "R", "rt", "ct", 16, R=rt); peca("C.2", "C", "ct", "gnd", 20, C=1e-9)
        peca("C.3", "C", "vb", "vs", 24, C=0.1e-6); peca("R.3", "R", "vs", "gnd", 28, R=1.0)
        peca("C.4", "C", "lo", "gnd", 32, C=1e-9); peca("C.5", "C", "ho", "vs", 36, C=1e-9)
        if sd:
            peca("S.1", "S", "ct", "gnd", 40, rON=10.0)
            cmd("CREATE", "SIGNAL.2", 16, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.2", 0, "sd")
            for kk, v in dict(type=404, amplMAX=1.0, offset=0.0, f=1 / (2 * tfim), d=0.1, phase=360 * 0.3e-3 / (2 * tfim)).items():
                cmd("SETP", "SIGNAL.2", kk, v)
            cmd("CREATE", "GATE.1", 24, 55, "GATE"); cmd("INNODE", "GATE.1", 0, "sd"); api("editor/mede", {"nome": "GATE.1", "tipo": "G", "componente": "S.1"})
        volt("VOLT.1", "v_lo", "lo", "gnd", 50); volt("VOLT.2", "v_ho", "ho", "vs", 54); volt("VOLT.3", "v_ct", "ct", "gnd", 58)
        volt("VOLT.4", "v_cc", "vcc", "gnd", 62); volt("VOLT.5", "v_bs", "vb", "vs", 66)
        cmd("CREATE", "AMP.1", 70, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_cc"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "R.1"})
        return roda(nome, 2e-8 if not rampa else 5e-8, tfim)

    def irs_osc(z, a=0.2e-3):
        t = z["t"]; m = t >= a; t, lo, ho = t[m], z["v_lo"][m] > 7, z["v_ho"][m] > 7
        lu = t[1:][lo[1:] & ~lo[:-1]]; ld = t[1:][~lo[1:] & lo[:-1]]; hu = t[1:][ho[1:] & ~ho[:-1]]; hd = t[1:][~ho[1:] & ho[:-1]]
        f = 1 / float(np.mean(np.diff(lu))) if len(lu) > 2 else 0.0
        if len(lu) > 2:                                 # ciclos inteiros: do 1º ao último início do LO
            c = (z["t"] >= lu[0]) & (z["t"] < lu[-1]); lo, ho = z["v_lo"][c] > 7, z["v_ho"][c] > 7
        mlh = [h - l for l in ld for h in hu if 0 < h - l < 5e-6]; mhl = [l - h for h in hd for l in lu if 0 < l - h < 5e-6]
        return f, (float(np.mean(mlh)) if mlh else 0.0), (float(np.mean(mhl)) if mhl else 0.0), float(lo.mean()), float(ho.mean()), int((lo & ho).sum())
    for ident, rt, f0, fa, fb, td in (("IRS2153D", 36.5e3, 19.0, 18.4, 19.6, 1.1), ("IRS2153D", 7.15e3, 93.0, 88.0, 100.0, 1.1), ("IRS21531D", 36.5e3, 19.0, 18.4, 19.6, 0.6)):
        z, seg, r = irs(f"ci_irs_{ident.lower()}_{rt / 1e3:.0f}k", ident=ident, rt=rt)
        if z is not None:
            f, dlh, dhl, dl, dh, juntos = irs_osc(z); icc = float(np.mean(z["i_cc"][z["t"] >= 0.2e-3])); vbs = float(z["v_bs"][-1])
            ok(not r.get("avisos") and fa < f / 1e3 < fb and abs(dlh * 1e6 - td) < 0.1 and abs(dhl * 1e6 - td) < 0.1 and juntos == 0 and abs(dl - 0.5 + td * 1e-6 * f) < 0.01 and abs(dh - 0.5 + td * 1e-6 * f) < 0.01
               and vbs > 12.5 and (rt < 10e3 or 1.5e-3 < icc < 2.1e-3),
               f"{ident}, RT {rt / 1e3:.2f} kΩ e CT 1 nF: {f / 1e3:.2f} kHz ({f0:.0f} típicos, {fa:.1f} a {fb:.1f}); tempo morto {dlh * 1e6:.2f} / {dhl * 1e6:.2f} µs ({td}); "
               f"LO {dl:.1%} e HO {dh:.1%} do tempo ({0.5 - td * 1e-6 * f:.1%}: a metade menos o tempo morto), juntos em {juntos} passos; VBS {vbs:.2f} V pelo FET de dentro (13,7 sem carga); consumo {icc * 1e3:.2f} mA (1,8 com 36,9 kΩ)")
        else:
            ok(False, f"{ident}, RT {rt / 1e3:.2f} kΩ: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    zq, seg, rq = irs("ci_irs_micro", vcc=8.0, tfim=0.2e-3); zz, seg, rz = irs("ci_irs_zener", vcc=20.0, rv=1e3, tfim=0.3e-3)
    zs_, seg, rs_ = irs("ci_irs_sd", sd=True, rt=13.7e3)
    if None not in (zq, zz, zs_):
        iq = float(np.mean(zq["i_cc"][-1000:])); vz = float(zz["v_cc"][-1]); t = zs_["t"]
        lig = lambda a, b: float(((zs_["v_lo"] > 7) | (zs_["v_ho"] > 7))[(t >= a) & (t < b)].mean())
        ok(100e-6 < iq < 170e-6 and float(zq["v_lo"].max()) < 0.1 and float(zq["v_ho"].max()) < 0.1 and abs(vz - 15.4) < 0.3
           and lig(0.31e-3, 0.4e-3) == 0 and abs(lig(0.45e-3, 0.5e-3) - (1 - 2 * 1.1e-6 * 50e3)) < 0.02 and float(zs_["v_ct"][(t >= 0.31e-3) & (t < 0.4e-3)].max()) < 0.5,
           f"IRS2153D: com 8 V (abaixo do UVLO), {iq * 1e6:.0f} µA (130 típicos) e as saídas paradas; 20 V por 1 kΩ: o zener segura o VCC em {vz:.2f} V (15,4); "
           f"o CT puxado ao terra de 0,3 a 0,4 ms: as saídas param e voltam sozinhas depois (uma das duas ligada {lig(0.45e-3, 0.5e-3):.0%} do tempo: 89% a 50 kHz, fora os dois tempos mortos)")
    else:
        ok(False, "IRS2153D, consumo, zener e desligamento: uma rodada não terminou")
    z, seg, r = irs("ci_irs_uvlo", rampa=True, tfim=4e-3)
    if z is not None:
        t, vc = z["t"], z["v_cc"]; on = (z["v_lo"] > 4) | (z["v_ho"] > 4); n = int(round(50e-6 / (t[1] - t[0])))
        a = on[:len(on) // n * n].reshape(-1, n).any(1); v = vc[:len(on) // n * n].reshape(-1, n)
        ks = np.where(a[1:] != a[:-1])[0] + 1
        lig_ = [float(v[i].min()) for i in ks if a[i]]; des = [float(v[i - 1].min()) for i in ks if not a[i]]
        i1 = int(np.argmax(on))
        ok(len(lig_) == 1 and len(des) == 1 and abs(lig_[0] - 11.0) < 0.4 and abs(des[0] - 9.0) < 0.4 and bool(z["v_lo"][i1] > 4),
           f"IRS2153D com o VCC subindo e descendo: liga com {[round(x, 2) for x in lig_]} V (11) e para com {[round(x, 2) for x in des]} V (9), em janelas de 50 µs; o primeiro pulso é o do LO (carrega o bootstrap)")
    else:
        ok(False, f"IRS2153D UVLO: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 28. o TL072 / TL082 com ±15 V e 10 kΩ de carga: o amp-op 1 inversor (10 kΩ e 100 kΩ: −10) ou não inversor (1 kΩ e
    # 100 kΩ: 101) ou seguidor, o 2 seguidor no terra. Um seno de 1 V a 1 kHz: −10 e 180°, 2,8 mA da fonte (1,4 por amp-op);
    # 2 V: satura em ±13,5 V; um seguidor numa quadrada de ±10 V: 20 V/µs; o ganho 101 a 30 kHz: 3 dB abaixo e −45° (3 MHz)
    def tl07(nome, ident="TL072", sinal=None, inv=None, nao_inv=None, tfim=3e-3, dt=10e-9):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        if inv:
            p_, m_ = "gnd", "m"
        elif nao_inv:
            p_, m_ = "s", "m"
        else:
            p_, m_ = "s", "o"
        liga(u, {"1IN+": p_, "1IN-": m_, "1OUT": "o", "2IN+": "gnd", "2IN-": "o2", "2OUT": "o2", "VCC+": "vp", "VCC-": "vn"})
        peca("U.1", "U", "vp", "gnd", 4, type=401, uDC=15.0); peca("U.2", "U", "gnd", "vn", 8, type=401, uDC=15.0)
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_s")
        for kk, v in sinal.items():
            cmd("SETP", "SIGNAL.1", kk, v)
        peca("U.3", "U", "s", "gnd", 12); r_ = api("editor/fonte_sinal", {"nome": "U.3", "sinal": "u_s"}); assert "ERRO" not in r_, r_
        if inv:
            peca("R.1", "R", "s", "m", 16, R=10e3); peca("R.2", "R", "m", "o", 20, R=inv * 10e3)
        elif nao_inv:
            peca("R.1", "R", "m", "gnd", 16, R=1e3); peca("R.2", "R", "m", "o", 20, R=(nao_inv - 1) * 1e3)
        peca("R.3", "R", "o", "gnd", 24, R=10e3)
        volt("VOLT.1", "v_s", "s", "gnd", 50); volt("VOLT.2", "v_o", "o", "gnd", 54)
        cmd("CREATE", "AMP.1", 62, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_p"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.1"})
        return roda(nome, dt, tfim)

    def harm(z, k, f, a):
        t = z["t"]; m = t >= a; v, tt = z[k][m], t[m]
        c, s_ = 2 * np.mean(v * np.cos(2 * np.pi * f * tt)), 2 * np.mean(v * np.sin(2 * np.pi * f * tt))
        return float(np.hypot(c, s_)), float(np.degrees(np.arctan2(c, s_)))
    for ident in ("TL072", "TL082"):
        z, seg, r = tl07(f"ci_{ident.lower()}_inv", ident=ident, sinal=dict(type=402, amplMAX=1.0, offset=0.0, f=1e3), inv=10)
        zs_, seg, rs_ = tl07(f"ci_{ident.lower()}_sat", ident=ident, sinal=dict(type=402, amplMAX=2.0, offset=0.0, f=1e3), inv=10)
        if None not in (z, zs_):
            (ao, fo), (ai, fi) = harm(z, "v_o", 1e3, 1e-3), harm(z, "v_s", 1e3, 1e-3); ip = abs(float(np.mean(z["i_p"][z["t"] >= 1e-3])))
            vs = zs_["v_o"][zs_["t"] >= 0.1e-3]
            ok(abs(ao / ai - 10) < 0.02 and abs(abs(fo - fi) - 180) < 1 and abs(ip - 2.8e-3) < 0.2e-3 and abs(float(vs.max()) - 13.5) < 0.1 and abs(float(vs.min()) + 13.5) < 0.1,
               f"{ident} inversor (10 kΩ e 100 kΩ), 1 V a 1 kHz: ganho {ao / ai:.3f} (10) e {abs(fo - fi):.1f}° (180); {ip * 1e3:.2f} mA da fonte (2 × 1,4); "
               f"com 2 V, satura em {float(vs.max()):.2f} / {float(vs.min()):.2f} V (±13,5 com ±15 V e 10 kΩ)")
        else:
            ok(False, f"{ident} inversor: uma rodada não terminou ({r.get('estado')}: {r.get('erro')}; {rs_.get('erro')})")
    z, seg, r = tl07("ci_tl072_slew", sinal=dict(type=404, amplMAX=20.0, offset=-10.0, f=50e3, d=0.5), tfim=0.1e-3, dt=2e-9)
    zb, seg, rb = tl07("ci_tl072_banda", sinal=dict(type=402, amplMAX=0.01, offset=0.0, f=30e3), nao_inv=101, tfim=0.3e-3)
    if None not in (z, zb):
        t = z["t"]; v = z["v_o"]; m = t > 0.02e-3; t, v = t[m], v[m]
        def rampa(sobe):
            ks = np.where((v[1:] > 0) & (v[:-1] <= 0))[0] if sobe else np.where((v[1:] < 0) & (v[:-1] >= 0))[0]
            k = int(ks[0]); a_ = v < -8 if sobe else v > 8; b_ = v > 8 if sobe else v < -8
            i0 = k - int(np.argmax(a_[k::-1])); i1 = k + int(np.argmax(b_[k:]))
            return 16 / float(t[i1] - t[i0]) / 1e6
        su, de = rampa(True), rampa(False)
        (ao, fo), (ai, fi) = harm(zb, "v_o", 30e3, 0.1e-3), harm(zb, "v_s", 30e3, 0.1e-3)
        ok(abs(su - 20) < 2 and abs(de - 20) < 2 and abs(ao / ai - 101 / 2 ** 0.5) < 0.05 * 101 / 2 ** 0.5 and abs(fo - fi + 45) < 5,
           f"TL072 seguidor numa quadrada de ±10 V: sobe a {su:.1f} V/µs e desce a {de:.1f} (20); não inversor 101 com 30 kHz: ganho {ao / ai:.1f} "
           f"({101 / 2 ** 0.5:.1f}, 3 dB abaixo) e {fo - fi:.1f}° (−45): a banda de 3 MHz")
    else:
        ok(False, f"TL072 slew e banda: uma rodada não terminou ({r.get('estado')}: {r.get('erro')}; {rb.get('erro')})")
    # 29. o LM324 com ±15 V (VCC e GND nos trilhos), 10 kΩ de carga: o amp-op n inversor (10 kΩ e 100 kΩ: −10), os outros três
    # seguidores no terra; cada um dos quatro com 1 V a 1 kHz dá −10 e 180°; com 2 V satura em 13,5 V e no GND; um seguidor
    # numa quadrada de ±10 V anda 0,5 V/µs; o ganho 101 cai 3 dB em ~12 kHz (1,2 MHz). O LM339 com 5 V e os pull-ups de
    # 10 kΩ numa fonte à parte: o comparador 1 com a senoide de 2,5 ± 1 V na + e 2,5 V na −, o 2 com as entradas trocadas, o 3
    # com a + no VCC (saída solta) e o 4 com a + no GND (saída baixa); 0,8 mA do VCC
    def lm324(nome, n=1, sinal=None, inv=None, nao_inv=None, tfim=3e-3, dt=1e-7):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="LM324")
        p_, m_ = ("gnd", "m") if inv else ("s", "m") if nao_inv else ("s", "o")
        rot = {"VCC": "vp", "GND": "vn"}
        for k in range(1, 5):
            rot.update({f"{k}IN+": p_, f"{k}IN-": m_, f"{k}OUT": "o"} if k == n else {f"{k}IN+": "gnd", f"{k}IN-": f"o{k}", f"{k}OUT": f"o{k}"})
        liga(u, rot)
        peca("U.1", "U", "vp", "gnd", 4, type=401, uDC=15.0); peca("U.2", "U", "gnd", "vn", 8, type=401, uDC=15.0)
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_s")
        for kk, v in sinal.items():
            cmd("SETP", "SIGNAL.1", kk, v)
        peca("U.3", "U", "s", "gnd", 12); r_ = api("editor/fonte_sinal", {"nome": "U.3", "sinal": "u_s"}); assert "ERRO" not in r_, r_
        if inv:
            peca("R.1", "R", "s", "m", 16, R=10e3); peca("R.2", "R", "m", "o", 20, R=inv * 10e3)
        elif nao_inv:
            peca("R.1", "R", "m", "gnd", 16, R=1e3); peca("R.2", "R", "m", "o", 20, R=(nao_inv - 1) * 1e3)
        peca("R.3", "R", "o", "gnd", 24, R=10e3)
        volt("VOLT.1", "v_s", "s", "gnd", 50); volt("VOLT.2", "v_o", "o", "gnd", 54)
        cmd("CREATE", "AMP.1", 62, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_p"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.1"})
        return roda(nome, dt, tfim)
    res = []
    for n in range(1, 5):
        z, seg, r = lm324(f"ci_lm324_inv{n}", n=n, sinal=dict(type=402, amplMAX=1.0, offset=0.0, f=1e3), inv=10)
        if z is None:
            res.append(None); continue
        (ao, fo), (ai, fi) = harm(z, "v_o", 1e3, 1e-3), harm(z, "v_s", 1e3, 1e-3)
        res.append((ao / ai, abs(fo - fi), abs(float(np.mean(z["i_p"][z["t"] >= 1e-3])))))
    ok(None not in res and all(abs(g - 10 / (1 + 11 / 1e5)) < 0.005 and abs(f_ - 180) < 1 for g, f_, _ in res) and abs(res[0][2] - 30 / (5 / 0.7e-3)) < 0.1e-3,
       f"LM324 inversor (10 kΩ e 100 kΩ), 1 V a 1 kHz, amp-op 1 a 4: ganhos {[round(x[0], 4) for x in res if x]} (10 com 100 dB: 9,9989) e "
       f"fases {[round(x[1], 1) for x in res if x]}° (180); {res[0][2] * 1e3 if res[0] else 0:.2f} mA da fonte (o resistor de 7,1 kΩ: 0,7 mA com 5 V, 4,2 com 30)")
    z, seg, r = lm324("ci_lm324_sat", sinal=dict(type=402, amplMAX=2.0, offset=0.0, f=1e3), inv=10)
    vs = z["v_o"][z["t"] >= 0.5e-3] if z is not None else np.zeros(1)
    ok(z is not None and abs(float(vs.max()) - 13.5) < 0.05 and abs(float(vs.min()) + 15) < 0.02,
       f"LM324 com 2 V: satura em {float(vs.max()):.2f} V (VCC − 1,5 = 13,5) e {float(vs.min()):.2f} V (o GND, −15)")
    z, seg, r = lm324("ci_lm324_slew", sinal=dict(type=404, amplMAX=20.0, offset=-10.0, f=5e3, d=0.5), tfim=0.4e-3, dt=5e-8)
    zb, seg, rb = lm324("ci_lm324_banda", sinal=dict(type=402, amplMAX=0.01, offset=0.0, f=12e3), nao_inv=101, tfim=1e-3, dt=5e-8)
    if None not in (z, zb):
        t = z["t"]; v = z["v_o"]; m = t > 0.1e-3; t, v = t[m], v[m]
        def rampa(sobe):
            ks = np.where((v[1:] > 0) & (v[:-1] <= 0))[0] if sobe else np.where((v[1:] < 0) & (v[:-1] >= 0))[0]
            k = int(ks[0]); a_ = v < -8 if sobe else v > 8; b_ = v > 8 if sobe else v < -8
            i0 = k - int(np.argmax(a_[k::-1])); i1 = k + int(np.argmax(b_[k:]))
            return 16 / float(t[i1] - t[i0]) / 1e6
        su, de = rampa(True), rampa(False)
        (ao, fo), (ai, fi) = harm(zb, "v_o", 12e3, 0.3e-3), harm(zb, "v_s", 12e3, 0.3e-3)
        ok(abs(su - 0.5) < 0.03 and abs(de - 0.5) < 0.03 and abs(ao / ai - 101 / 2 ** 0.5) < 6,
           f"LM324 seguidor numa quadrada de ±10 V: sobe a {su:.2f} V/µs e desce a {de:.2f} (0,5); não inversor 101 com 12 kHz: ganho {ao / ai:.1f} "
           f"({101 / 2 ** 0.5:.1f}, 3 dB abaixo: a banda de 1,2 MHz) e {fo - fi:.1f}°")
    else:
        ok(False, f"LM324 slew e banda: uma rodada não terminou ({r.get('estado')}: {r.get('erro')}; {rb.get('erro')})")
    api("editor/novo", {"modo": "descartar"})
    u = poe_ci(id_="LM339")
    liga(u, {"1IN+": "p", "1IN-": "ref", "2IN+": "ref", "2IN-": "p", "3IN+": "vcc", "3IN-": "ref", "4IN+": "gnd", "4IN-": "ref",
             "1OUT": "o1", "2OUT": "o2", "3OUT": "o3", "4OUT": "o4", "VCC": "vcc", "GND": "gnd"})
    peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0); peca("U.3", "U", "ref", "gnd", 8, type=401, uDC=2.5)
    peca("U.4", "U", "vpu", "gnd", 10, type=401, uDC=5.0)
    cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_in")
    for kk, v in dict(type=402, amplMAX=1.0, offset=2.5, f=10e3).items():
        cmd("SETP", "SIGNAL.1", kk, v)
    peca("U.2", "U", "p", "gnd", 12); r_ = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_in"}); assert "ERRO" not in r_, r_
    for k in range(1, 5):
        peca(f"R.{k}", "R", "vpu", f"o{k}", 12 + 4 * k, R=10e3)
        volt(f"VOLT.{k}", f"v_o{k}", f"o{k}", "gnd", 46 + 4 * k)
    volt("VOLT.5", "v_p", "p", "gnd", 70)
    cmd("CREATE", "AMP.1", 78, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_cc"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.1"})
    z, seg, r = roda("ci_lm339", 1e-8, 0.3e-3)
    if z is not None:
        t, vp = z["t"], z["v_p"]; m = t > 20e-6; ac = vp > 2.5; baixo = 5 * 37.5 / 10037.5
        cr = np.where((ac[1:] != ac[:-1]) & m[1:])[0] + 1
        def atraso(vo, alto):
            sai = vo > 2.5
            return float(np.mean([(t[k + int(np.argmax(sai[k:] == (ac[k] == alto)))] - t[k]) * 1e6 for k in cr]))
        at1, at2 = atraso(z["v_o1"], True), atraso(z["v_o2"], False); icc = abs(float(np.mean(z["i_cc"][m])))
        ok(not r.get("avisos") and len(cr) > 4 and abs(at1 - 0.3) < 0.03 and abs(at2 - 0.3) < 0.03 and all(abs(float(z[k][m].min()) - baixo) < 0.002 for k in ("v_o1", "v_o2", "v_o4"))
           and abs(float(z["v_o1"].max()) - 5) < 0.01 and float(z["v_o3"][m].min()) > 4.99 and float(z["v_o4"][m].max()) < 0.03 and abs(icc - 0.8e-3) < 0.02e-3,
           f"LM339: os comparadores 1 e 2 seguem a comparação {at1:.3f} / {at2:.3f} µs depois (0,3), em fases opostas; a saída baixa fica em "
           f"{float(z['v_o1'][m].min()):.4f} V (37,5 Ω contra 10 kΩ: {baixo:.4f}); o 3 fica solto ({float(z['v_o3'][m].min()):.3f} V) e o 4 baixo "
           f"({float(z['v_o4'][m].max()):.4f} V); {icc * 1e3:.2f} mA do VCC (0,8)")
    else:
        ok(False, f"LM339: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 30. o 7812, o 7815, o 7905 e o LM337 como no 14 (o LM337 com 120 Ω do OUT ao ADJ e 360 Ω do ADJ ao GND: −1,25·4 −
    # 65 µA·360 Ω = −5,023 V), a entrada |VO| + 7 V e ~0,5 A; a regulação de linha de |VO| + 3 a |VO| + 20 V; a queda com 1 A;
    # o limite de corrente com |VO|/2 Ω e em curto. Os negativos com tudo espelhado (o IN e a saída abaixo do GND)
    def reg2(ident, nome, vin, rl):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"IN": "in", "OUT": "out", "ADJ": "adj", "GND": "gnd"})
        peca("U.1", "U", *(("in", "gnd") if vin > 0 else ("gnd", "in")), 4, type=401, uDC=abs(vin))
        if ident == "LM337":
            peca("R.1", "R", "out", "adj", 8, R=120.0); peca("R.2", "R", "adj", "gnd", 12, R=360.0)
        peca("R.3", "R", "out", "gnd", 16, R=rl); peca("C.1", "C", "out", "gnd", 20, C=1e-6)
        volt("VOLT.1", "v_o", "out", "gnd", 50)
        z, seg, r = roda(nome, 1e-6, 2e-3)
        if z is None:
            return None, r
        m = z["t"] > 1.5e-3
        return (float(z["v_o"][m].mean()), float(np.ptp(z["v_o"][m])), float(np.abs(z["v_o"]).max())), r
    for ident, vo_ideal, queda, ilim in (("7812", 12.0, 2.0, 2.2), ("7815", 15.0, 2.0, 2.2), ("7905", -5.0, 1.1, 2.0), ("LM337", -(1.25 * 4 + 65e-6 * 360), 1.6, 2.0)):
        sg, a_ = (1 if vo_ideal > 0 else -1), abs(vo_ideal)
        res = {}
        for caso, vin, rl in (("nominal", a_ + 7, a_ / 0.5), ("baixa", a_ + 3, a_ / 0.5), ("alta", a_ + 20, a_ / 0.5), ("queda", a_ + 1, a_ / 1.0),
                              ("limite", a_ + 7, a_ / 2 / 2), ("curto", a_ + 7, 0.01)):
            v, r = reg2(ident, f"ci_{ident}_{caso}", sg * vin, rl)
            res[caso] = v
            if v is None:
                ok(False, f"{ident}, {caso}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
        if None in res.values():
            continue
        vn, ond, pico = res["nominal"]
        dl = abs(res["alta"][0] - res["baixa"][0]); vq = abs(res["queda"][0])
        il, ic = abs(res["limite"][0]) / (a_ / 4), abs(res["curto"][0]) / 0.01
        ok(abs(vn - vo_ideal) < 0.005 * a_ and ond < 1e-3 and pico < a_ * 1.02 and dl < 0.0004 * a_ * 17 and abs((a_ + 1 - vq) - queda) < 0.4
           and ilim - 0.1 < il < ilim + 0.4 and ilim - 0.1 < ic < ilim + 0.7,
           f"{ident}, {a_ + 7:.1f} V e {a_ / 0.5:.1f} Ω: {vn:.4f} V ({vo_ideal:.3f} ±0,5 %), parado (ondulação {ond * 1e3:.2f} mV), sem pico na partida (máximo {pico:.3f} V); "
           f"linha: {dl * 1e3:.1f} mV de {a_ + 3:.1f} a {a_ + 20:.1f} V; com 1 A e {a_ + 1:.1f} V na entrada, {a_ + 1 - vq:.2f} V de queda ({queda}); "
           f"limite: {il:.2f} A ({a_ / 4:.2f} Ω) e {ic:.2f} A em curto (~{ilim})")
    # 31. o UC3842, o UC3844 e o UC3845 como o UC3843 do 12: solto (o VFB e o ISENSE em 0), o oscilador em 1,72/(RT·CT) e a
    # saída nele (UC3842) ou em metade dele, até 50 % (UC3844 e UC3845: o flip-flop de dentro); o VCC numa triangular de 0 a
    # 20 V: liga com 16 V e desliga com 10 V (UC3842 e UC3844) ou com 8,4 e 7,6 V (UC3845), com ~0,5 mA antes de ligar; o
    # COMP (só 10 MΩ ao terra) não passa de ~6,2 V ao ligar
    def uc384(nome, ident, uvlo=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"COMP": "comp", "VFB": "vfb", "ISENSE": "is", "RTCT": "ct", "GND": "gnd", "OUTPUT": "out", "VCC": "vcc", "VREF": "vref"})
        peca("R.1", "R", "vref", "ct", 8, R=10e3); peca("C.1", "C", "ct", "gnd", 12, C=2.2e-9)
        peca("R.2", "R", "out", "gnd", 16, R=1e3); peca("R.3", "R", "comp", "gnd", 20, R=10e6)
        if uvlo:
            cmd("CREATE", "SIGNAL.1", 4, 50, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_vcc")
            for k, v in (("type", 403), ("amplMAX", 10.0), ("offset", 10.0), ("f", 250.0)):
                cmd("SETP", "SIGNAL.1", k, v)
            peca("U.1", "U", "vcc", "gnd", 4)
            r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_vcc"}); assert "ERRO" not in r_, r_
        else:
            peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=18.0)
        peca("U.2", "U", "vfb", "gnd", 24, type=401, uDC=0.0); peca("U.3", "U", "is", "gnd", 28, type=401, uDC=0.0)
        volt("VOLT.1", "v_out", "out", "gnd", 50); volt("VOLT.2", "v_vref", "vref", "gnd", 54); volt("VOLT.3", "v_vcc", "vcc", "gnd", 58)
        volt("VOLT.4", "v_comp", "comp", "gnd", 66)
        cmd("CREATE", "AMP.1", 62, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_vcc")
        api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.1"})
        return roda(nome, 5e-8, 4e-3 if uvlo else 0.5e-3)
    for ident, metade, v_on, v_off in (("UC3842", False, 16.0, 10.0), ("UC3844", True, 16.0, 10.0), ("UC3845", True, 8.4, 7.6)):
        z, seg, r = uc384(f"ci_{ident.lower()}_livre", ident)
        zu, seg, ru = uc384(f"ci_{ident.lower()}_uvlo", ident, uvlo=True)
        if None in (z, zu):
            ok(False, f"{ident}: uma rodada não terminou ({r.get('estado')}: {r.get('erro')}; {ru.get('erro')})"); continue
        t, vo = z["t"], z["v_out"]; m = t > 0.1e-3
        sub = np.where((vo[:-1] < 6) & (vo[1:] >= 6) & m[1:])[0]
        f = (len(sub) - 1) / (t[sub[-1]] - t[sub[0]]) if len(sub) > 2 else 0.0
        alvo = 1.72 / (10e3 * 2.2e-9) / (2 if metade else 1); duty = float(np.mean(vo[m] > 6))
        t, vo, vv, vr = zu["t"], zu["v_out"], zu["v_vcc"], zu["v_vref"]
        # a triangular parte do meio (10 V, subindo): o UC3845 já liga no início; vale a última subida e a primeira descida
        sobe = np.where((vr[:-1] < 2.5) & (vr[1:] >= 2.5))[0] + 1; desce = np.where((vr[:-1] >= 2.5) & (vr[1:] < 2.5))[0] + 1
        liga_ = int(sobe[-1]) if len(sobe) else 0; desl = int(desce[0]) if len(desce) else 0
        ligado = vr >= 2.5                              # o VREF segue o controle um passo depois: folga de 3 amostras
        perto = np.convolve(ligado.astype(float), np.ones(7), mode="same") > 0
        parado = (t > 0.5e-3) & (vr < 1) & ~perto
        antes = float(np.abs(zu["i_vcc"][parado & (vv < v_on - 0.5)]).max())
        ok(not r.get("avisos") and abs(f / alvo - 1) < 0.05 and ((0.45 < duty <= 0.5) if metade else (0.9 < duty < 1.0)) and abs(float(z["v_vref"][m].mean()) - 5.0) < 0.02
           and abs(float(vv[liga_]) - v_on) < 0.1 and abs(float(vv[desl]) - v_off) < 0.1 and 0.1e-3 < antes < 1e-3 and float(vo[parado].max()) < 0.5
           and float(z["v_comp"].max()) < 8,
           f"{ident}: o COMP até {float(z['v_comp'].max()):.2f} V ao ligar (o teto de 6,2 V; sem o diodo, centenas de volts); a saída em {f / 1e3:.1f} kHz ({alvo / 1e3:.1f}: 1,72/(RT·CT){' / 2' if metade else ''}), ciclo {duty:.3f} ({'até 0,5' if metade else '0,9 a 1'}), VREF {float(z['v_vref'][m].mean()):.3f} V; "
           f"liga com {float(vv[liga_]):.2f} V ({v_on}) e desliga com {float(vv[desl]):.2f} V ({v_off}); {antes * 1e3:.2f} mA antes de ligar (até 1), a saída parada fora dele")
    # 32. os optoacopladores. O HCPL-3120 como o TLP250 do 16 (PWM de 20 kHz no LED, VCC 15 V, porta de 10 Ω + 10 nF): com
    # 330 Ω no LED a saída segue ~0,3 µs depois e a porta sobe em ~2,2·12,7 Ω·10 nF; com 3,3 kΩ (~1 mA, abaixo do limiar de
    # 2,3 mA) fica em 0; o LED aceso e o VCC numa triangular de 0 a 20 V: a saída liga com 12,3 V e desliga com 10,7 V
    def hcpl(nome, rled, uvlo=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="HCPL-3120")
        liga(u, {"A": "a", "K": "k", "VCC": "vcc", "VO": "vo", "VEE": "gnd"})
        for k, (nome_s, par) in enumerate((("u_pwm", dict(type=404, amplMAX=5.0, offset=0.0, f=20e3, d=0.5)), ("u_v", dict(type=403, amplMAX=10.0, offset=10.0, f=250.0)))):
            cmd("CREATE", f"SIGNAL.{k + 1}", 4 + 12 * k, 55, "SIGNAL"); cmd("OUTNODE", f"SIGNAL.{k + 1}", 0, nome_s)
            for kk, v in par.items():
                cmd("SETP", f"SIGNAL.{k + 1}", kk, v)
        if uvlo:
            peca("U.1", "U", "p", "k", 4, type=401, uDC=5.0)
            peca("U.2", "U", "vcc", "gnd", 12); r_ = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_v"}); assert "ERRO" not in r_, r_
        else:
            peca("U.1", "U", "p", "k", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_pwm"}); assert "ERRO" not in r_, r_
            peca("U.2", "U", "vcc", "gnd", 12, type=401, uDC=15.0)
        peca("R.1", "R", "p", "a", 8, R=rled)
        peca("R.2", "R", "vo", "g", 16, R=10.0); peca("C.1", "C", "g", "gnd", 20, C=10e-9); peca("R.9", "R", "k", "gnd", 24, R=1.0)
        volt("VOLT.1", "v_g", "g", "gnd", 50); volt("VOLT.2", "v_p", "p", "k", 54); volt("VOLT.3", "v_vo", "vo", "gnd", 58); volt("VOLT.4", "v_vcc", "vcc", "gnd", 62)
        return roda(nome, 1e-7 if uvlo else 1e-8, 4e-3 if uvlo else 0.2e-3)
    z, seg, r = hcpl("ci_hcpl3120", 330.0)
    if z is not None:
        t, vp, vg, vo = z["t"], z["v_p"], z["v_g"], z["v_vo"]
        su = [k for k in range(1, len(t)) if vp[k] > 2.5 >= vp[k - 1] and t[k] > 20e-6]
        de = [k for k in range(1, len(t)) if vp[k] < 2.5 <= vp[k - 1] and t[k] > 20e-6]
        at_l = np.mean([(t[k + int(np.argmax(vo[k:] > 7.5))] - t[k]) * 1e6 for k in su])
        at_d = np.mean([(t[k + int(np.argmax(vo[k:] < 7.5))] - t[k]) * 1e6 for k in de])
        sob = np.mean([(t[k + int(np.argmax(vg[k:] > 13.5))] - t[k + int(np.argmax(vg[k:] > 1.5))]) * 1e6 for k in su])
        ok(len(su) > 2 and abs(float(vo.max()) - 15) < 0.05 and abs(at_l - 0.3) < 0.03 and abs(at_d - 0.3) < 0.03 and abs(sob - 2.2 * 12.7 * 10e-9 * 1e6) < 0.05,
           f"HCPL-3120 com ~10 mA no LED: a saída vai de {float(vo.min()):.2f} a {float(vo.max()):.2f} V, {at_l:.3f} µs depois de ligar e {at_d:.3f} µs depois de desligar o LED (0,3); a porta sobe em {sob:.3f} µs (2,2·12,7 Ω·10 nF = 0,28)")
    else:
        ok(False, f"HCPL-3120: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = hcpl("ci_hcpl3120_fraco", 3300.0)
    ok(z is not None and float(z["v_vo"].max()) < 0.1, f"HCPL-3120 com ~1 mA no LED (abaixo do limiar de 2,3 mA): a saída fica em 0 ({float(z['v_vo'].max()) if z is not None else None})")
    z, seg, r = hcpl("ci_hcpl3120_uvlo", 330.0, uvlo=True)
    if z is not None:
        vv, vo = z["v_vcc"], z["v_vo"]; alto = (vo > 0.5 * vv) & (vv > 1.0)
        sobe = np.where(alto[1:] & ~alto[:-1])[0] + 1; desce = np.where(~alto[1:] & alto[:-1])[0] + 1
        lg = float(vv[sobe[-1]]) if len(sobe) else 0.0; dl = float(vv[desce[0]]) if len(desce) else 0.0
        ok(abs(lg - 12.3) < 0.1 and abs(dl - 10.7) < 0.1 and float(vo[vv < 10.0].max()) < 0.5,
           f"HCPL-3120, UVLO: a saída liga com o VCC em {lg:.2f} V (12,3) e desliga com {dl:.2f} V (10,7); embaixo de 10 V fica em 0")
    else:
        ok(False, f"HCPL-3120, UVLO: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")

    # o 4N35: o LED com ~10 mA (5 V e 370 Ω), o C numa fonte de 10 V sobre o E (por 1 Ω, para medir a corrente): com a base
    # solta, CTR = 100 %; com 100 kΩ da base ao E, menos. Com 2 mA no LED e 100 Ω de carga do C a 10 V (a montagem da folha
    # de dados), a corrente de coletor chega a 90 % ~10 µs depois de o LED acender e cai a 10 % ~10 µs depois de apagar; com
    # 10 kΩ de pull-up a 5 V e 10 mA no LED o transistor satura (~0,2 V)
    def opto4n35(nome, rled, rbe=None, rl=1.0, vcc=10.0, pulso=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="4N35")
        liga(u, {"A": "a", "K": "gnd", "C": "c", "E": "gnd", "B": "b"})
        if pulso:
            cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_led")
            for kk, v in dict(type=404, amplMAX=5.0, offset=0.0, f=10e3, d=0.5).items():
                cmd("SETP", "SIGNAL.1", kk, v)
            peca("U.1", "U", "p", "gnd", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_led"}); assert "ERRO" not in r_, r_
        else:
            peca("U.1", "U", "p", "gnd", 4, type=401, uDC=5.0)
        peca("R.1", "R", "p", "a", 8, R=rled); peca("U.2", "U", "vc", "gnd", 12, type=401, uDC=vcc); peca("R.2", "R", "vc", "c", 16, R=rl)
        if rbe:
            peca("R.3", "R", "b", "gnd", 20, R=rbe)
        volt("VOLT.1", "v_rl", "vc", "c", 50); volt("VOLT.2", "v_ce", "c", "gnd", 54); volt("VOLT.3", "v_p", "p", "gnd", 58)
        cmd("CREATE", "AMP.1", 62, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_f")
        api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "R.1"})
        return roda(nome, 1e-7, 0.4e-3)
    ctr = {}
    for nome, rbe in (("ci_4n35_ctr", None), ("ci_4n35_rbe", 100e3)):
        z, seg, r = opto4n35(nome, 370.0, rbe)
        if z is not None:
            m = z["t"] > 0.1e-3
            ctr[nome] = (float(z["v_rl"][m].mean()) / 1.0) / float(z["i_f"][m].mean()), float(z["i_f"][m].mean())
        else:
            ctr[nome] = (0.0, 0.0)
    a_, b_ = ctr["ci_4n35_ctr"], ctr["ci_4n35_rbe"]
    ok(abs(a_[0] - 1.0) < 0.03 and abs(a_[1] - 10e-3) < 0.6e-3 and 0.4 < b_[0] < 0.9,
       f"4N35 com {a_[1] * 1e3:.2f} mA no LED e o VCE em 10 V: CTR {a_[0] * 100:.1f} % (100, o mínimo da folha de dados) com a base solta e {b_[0] * 100:.1f} % com 100 kΩ da base ao E")
    z, seg, r = opto4n35("ci_4n35_tempo", 1850.0, rl=100.0, pulso=True)
    if z is not None:
        t, ic, vp = z["t"], z["v_rl"] / 100.0, z["v_p"]
        top = float(ic[(t > 0.05e-3) & (vp > 2.5)].max())
        su = [k for k in range(1, len(t)) if vp[k] > 2.5 >= vp[k - 1] and t[k] > 20e-6]
        de = [k for k in range(1, len(t)) if vp[k] < 2.5 <= vp[k - 1] and t[k] > 20e-6]
        ton = np.mean([(t[k + int(np.argmax(ic[k:] > 0.9 * top))] - t[k]) * 1e6 for k in su])
        toff = np.mean([(t[k + int(np.argmax(ic[k:] < 0.1 * top))] - t[k]) * 1e6 for k in de])
        ok(abs(top - 2e-3) < 0.3e-3 and 8 < ton < 12 and 8 < toff < 12,
           f"4N35 com ~2 mA no LED e 100 Ω de carga: a corrente de coletor chega a {top * 1e3:.2f} mA; ton {ton:.1f} µs e toff {toff:.1f} µs (~10 na folha de dados)")
    else:
        ok(False, f"4N35, tempos: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = opto4n35("ci_4n35_sat", 370.0, rl=10e3, vcc=5.0)
    ok(z is not None and 0.1 < float(z["v_ce"][z["t"] > 0.1e-3].mean()) < 0.3,
       f"4N35 saturado (10 mA no LED, 10 kΩ de pull-up a 5 V): VCE {float(z['v_ce'][z['t'] > 0.1e-3].mean()) if z is not None else None:.3f} V (até 0,3 na folha de dados)")

    # o 6N137: VCC 5 V, 350 Ω de pull-up no VO e 15 pF (a montagem da folha de dados), o LED com uma quadrada de 0/5 V a 1 MHz
    # por 470 Ω (~7,7 mA): o VO cai ~50 ns depois de o LED acender e volta ~50 ns depois de apagar, até ~0,2 V embaixo; o VE
    # em 0 V ou o LED com ~1,7 mA (2,2 kΩ, abaixo do limiar de 2,4 mA): o VO fica em cima; o VE solto: o VO segue o LED
    def opto6n137(nome, rled, ve=None):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="6N137")
        liga(u, {"A": "a", "K": "k", "VCC": "vcc", "VE": "ve" if ve is not None else "NIX_ve", "VO": "vo", "GND": "gnd"})
        cmd("CREATE", "SIGNAL.1", 4, 55, "SIGNAL"); cmd("OUTNODE", "SIGNAL.1", 0, "u_led")
        for kk, v in dict(type=404, amplMAX=5.0, offset=0.0, f=1e6, d=0.5).items():
            cmd("SETP", "SIGNAL.1", kk, v)
        peca("U.1", "U", "p", "k", 4); r_ = api("editor/fonte_sinal", {"nome": "U.1", "sinal": "u_led"}); assert "ERRO" not in r_, r_
        peca("R.1", "R", "p", "a", 8, R=rled); peca("U.2", "U", "vcc", "gnd", 12, type=401, uDC=5.0)
        peca("R.2", "R", "vcc", "vo", 16, R=350.0); peca("C.1", "C", "vo", "gnd", 20, C=15e-12); peca("R.9", "R", "k", "gnd", 24, R=1.0)
        if ve is not None:
            peca("U.3", "U", "ve", "gnd", 28, type=401, uDC=ve)
        volt("VOLT.1", "v_vo", "vo", "gnd", 50); volt("VOLT.2", "v_p", "p", "k", 54)
        return roda(nome, 2e-9, 10e-6)
    z, seg, r = opto6n137("ci_6n137", 470.0)
    if z is not None:
        t, vo, vp = z["t"], z["v_vo"], z["v_p"]
        su = [k for k in range(1, len(t)) if vp[k] > 2.5 >= vp[k - 1] and t[k] > 2e-6]
        de = [k for k in range(1, len(t)) if vp[k] < 2.5 <= vp[k - 1] and t[k] > 2e-6]
        tphl = np.mean([(t[k + int(np.argmax(vo[k:] < 1.5))] - t[k]) * 1e9 for k in su])
        tplh = np.mean([(t[k + int(np.argmax(vo[k:] > 1.5))] - t[k]) * 1e9 for k in de])
        vol = float(vo[t > 2e-6].min())
        ok(len(su) > 3 and 40 < tphl < 65 and 40 < tplh < 70 and 0.15 < vol < 0.3 and float(vo.max()) > 4.95,
           f"6N137 com ~7,7 mA a 1 MHz: o VO cai {tphl:.0f} ns depois de o LED acender (tPHL, 50 típico) e volta {tplh:.0f} ns depois de apagar (tPLH, 48), de {float(vo.max()):.2f} a {vol:.3f} V (VOL 0,2 com 13 mA)")
    else:
        ok(False, f"6N137: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    for nome, rled, ve, txt in (("ci_6n137_ve0", 470.0, 0.0, "o VE em 0 V"), ("ci_6n137_fraco", 2200.0, None, "~1,7 mA no LED (abaixo do limiar de 2,4 mA)")):
        z, seg, r = opto6n137(nome, rled, ve)
        ok(z is not None and float(z["v_vo"][z["t"] > 1e-6].min()) > 4.9, f"6N137 com {txt}: o VO fica em cima (até {float(z['v_vo'][z['t'] > 1e-6].min()) if z is not None else None:.3f} V)")
    # 33. o INA240: o IN− num nó de modo comum que salta de 0 a 48 V a 20 kHz (um PWM), o IN+ = IN− + uma senoide de
    # ±2 V/G a 1 kHz, VS 5 V, REF1 no VS e REF2 no GND (o meio em 2,5 V), 10 kΩ no OUT: OUT = G · v + 2,5 V, sem nada do
    # salto de 48 V. Com VS 3,3 V, o meio vai a 1,65 V. Com as duas referências no GND (unidirecional), a saída para em
    # ~1 mV na metade negativa; com as duas no VS, em VS − 50 mV na positiva. Com o modo comum fixo em 12 V: um degrau
    # pequeno sobe com ~0,4 µs de constante (400 kHz), um degrau de 3 V sobe a 2 V/µs, e cada entrada tira ~90 µA
    def ina(nome, ident, amp, forma="seno", vs=5.0, refs=("vs", "gnd"), cm=None, dt=1e-7, tfim=2e-3):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_=ident)
        liga(u, {"IN+": "inp", "IN-": "cm", "REF1": refs[0], "REF2": refs[1], "VS": "vs", "OUT": "out", "GND": "gnd"})
        peca("U.1", "U", "vs", "gnd", 4, type=401, uDC=vs)
        sinais = [("u_in", dict(type=402, amplMAX=amp, offset=0.0, f=1e3) if forma == "seno" else dict(type=404, amplMAX=amp, offset=0.0, f=50e3, d=0.5))]
        if cm is None:
            sinais.append(("u_cm", dict(type=404, amplMAX=48.0, offset=0.0, f=20e3, d=0.5)))
        for k_, (nome_s, par) in enumerate(sinais):
            cmd("CREATE", f"SIGNAL.{k_ + 1}", 4 + 12 * k_, 55, "SIGNAL"); cmd("OUTNODE", f"SIGNAL.{k_ + 1}", 0, nome_s)
            for kk, v in par.items():
                cmd("SETP", f"SIGNAL.{k_ + 1}", kk, v)
        peca("U.2", "U", "inp", "cm", 8); r_ = api("editor/fonte_sinal", {"nome": "U.2", "sinal": "u_in"}); assert "ERRO" not in r_, r_
        if cm is None:
            peca("U.3", "U", "cm", "gnd", 12); r_ = api("editor/fonte_sinal", {"nome": "U.3", "sinal": "u_cm"}); assert "ERRO" not in r_, r_
        else:
            peca("U.3", "U", "cm", "gnd", 12, type=401, uDC=cm)
        peca("R.1", "R", "out", "gnd", 16, R=10e3)
        volt("VOLT.1", "v_out", "out", "gnd", 50); volt("VOLT.2", "v_s", "inp", "cm", 54); volt("VOLT.3", "v_cm", "cm", "gnd", 58)
        cmd("CREATE", "AMP.1", 62, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_p"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.2"})
        return roda(nome, dt, tfim)
    for ident, g, vs in (("INA240A1", 20, 5.0), ("INA240A2", 50, 5.0), ("INA240A3", 100, 5.0), ("INA240A4", 200, 5.0), ("INA240A4", 200, 3.3)):
        z, seg, r = ina(f"ci_{ident}_{int(vs * 10)}", ident, 0.4 * vs / g, vs=vs)
        if z is not None:
            m = z["t"] > 0.2e-3; a_, b_ = np.polyfit(z["v_s"][m], z["v_out"][m], 1); res = float(np.abs(z["v_out"][m] - (a_ * z["v_s"][m] + b_)).max())
            saltos = int(np.sum(np.abs(np.diff(z["v_cm"][m])) > 40))
            ok(not r.get("avisos") and abs(a_ - g) < 0.003 * g and abs(b_ - vs / 2) < 0.005 and res < 0.02 and saltos > 50,
               f"{ident} com VS {vs:g} V e o modo comum saltando 0–48 V ({saltos} saltos): OUT = {b_:.4f} V + {a_:.2f} · v ({vs / 2:g} V + {g}), o maior desvio {res * 1e3:.1f} mV")
        else:
            ok(False, f"{ident}: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    for refs, txt, lo, hi in ((("gnd", "gnd"), "as duas referências no GND", 0.001, 2.0), (("vs", "vs"), "as duas referências no VS", 3.0, 4.95)):
        z, seg, r = ina("ci_ina240_" + refs[0], "INA240A1", 0.1, refs=refs)
        if z is not None:
            vo = z["v_out"][z["t"] > 0.2e-3]
            ok(abs(float(vo.min()) - lo) < 0.01 and abs(float(vo.max()) - hi) < 0.01, f"INA240A1 com {txt} e ±100 mV: a saída vai de {float(vo.min()):.3f} a {float(vo.max()):.3f} V ({lo:g} a {hi:g})")
        else:
            ok(False, f"INA240 ({txt}): a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = ina("ci_ina240_degrau", "INA240A1", 0.02, forma="degrau", refs=("gnd", "gnd"), cm=12.0, dt=1e-8, tfim=60e-6)
    if z is not None:
        t, vs_, vo = z["t"], z["v_s"], z["v_out"]; k = int(np.argmax((t > 10e-6) & (vs_ > 0.01) & (np.roll(vs_, 1) < 0.01)))
        j = k + int(np.argmax(vo[k:] > 0.001 + 0.63 * 0.4)); tt = (t[j] - t[k]) * 1e6
        ib = float(np.abs(z["i_p"][t > 10e-6]).mean()) * 1e6
        ok(abs(tt - 0.4) < 0.03 and abs(ib - 90) < 5, f"INA240A1 num degrau de 20 mV (0,4 V na saída): 63 % em {tt:.2f} µs (0,40 µs: 400 kHz); cada entrada tira {ib:.1f} µA com 12 V de modo comum (90)")
    else:
        ok(False, f"INA240, degrau: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = ina("ci_ina240_slew", "INA240A1", 0.15, forma="degrau", refs=("gnd", "gnd"), cm=12.0, dt=1e-8, tfim=60e-6)
    if z is not None:
        t, vs_, vo = z["t"], z["v_s"], z["v_out"]; k = int(np.argmax((t > 10e-6) & (vs_ > 0.075) & (np.roll(vs_, 1) < 0.075)))
        j1 = k + int(np.argmax(vo[k:] > 0.6)); j2 = k + int(np.argmax(vo[k:] > 2.4)); sr = 1.8 / ((t[j2] - t[j1]) * 1e6)
        ok(abs(sr - 2.0) < 0.3 and abs(float(vo[t > 10e-6].max()) - 3.001) < 0.01, f"INA240A1 num degrau de 150 mV: sobe a {sr:.2f} V/µs de 20 a 80 % (2) até {float(vo[t > 10e-6].max()):.3f} V (3,0)")
    else:
        ok(False, f"INA240, slew: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 34. o MC34063: VCC 5 V, CT de 1 nF, o par Darlington (DRC no SWC) com 4 Ω do VCC ao SWC e o SWE no GND. Com o CII em
    # 0 V (a saída abaixo da referência), a chave liga em toda carga do CT: 33 kHz (35 µA para cima, 220 µA para baixo),
    # ~86 % ligada, ~1 V sobre a chave com 1 A. Com o CII em 1,3 V, ou com o DRC solto, ela não liga (e o chip consome
    # ~2,5 mA). Com 1 Ω do VCC ao IPK (o SWC e o DRC no IPK) e 200 µH com 1 Ω no SWE, o limite de 0,3 V corta a corrente
    # em ~0,3 A
    def mc(nome, cii, drc="swc", lim=False):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="MC34063")
        sw = "ipk" if lim else "swc"
        liga(u, {"VCC": "vcc", "IPK": "ipk" if lim else "vcc", "CII": "cii", "TC": "ct", "DRC": sw if drc == "swc" else "NIX_drc",
                 "SWC": sw, "SWE": "swe" if lim else "gnd", "GND": "gnd"})
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0); peca("U.2", "U", "cii", "gnd", 8, type=401, uDC=cii)
        peca("C.1", "C", "ct", "gnd", 12, C=1e-9)
        if lim:
            peca("R.1", "R", "vcc", "ipk", 16, R=1.0); peca("L.1", "L", "swe", "x", 20, L=200e-6); peca("R.2", "R", "x", "gnd", 24, R=1.0)
            peca("D.1", "D", "gnd", "swe", 28)
            cmd("CREATE", "AMP.2", 62, 40, "AMP"); cmd("OUTNODE", "AMP.2", 0, "i_L"); api("editor/mede", {"nome": "AMP.2", "tipo": "I", "componente": "L.1"})
        else:
            peca("R.1", "R", "vcc", "swc", 16, R=4.0)
        volt("VOLT.1", "v_ct", "ct", "gnd", 50); volt("VOLT.2", "v_sw", sw, "gnd", 54)
        cmd("CREATE", "AMP.1", 58, 40, "AMP"); cmd("OUTNODE", "AMP.1", 0, "i_cc"); api("editor/mede", {"nome": "AMP.1", "tipo": "I", "componente": "U.1"})
        return roda(nome, 1e-7, 0.5e-3)
    z, seg, r = mc("ci_mc34063", 0.0)
    if z is not None:
        t, vct, vsw = z["t"], z["v_ct"], z["v_sw"]; m = t > 0.1e-3; on = vsw[m] < 2.5
        sob = t[m][1:][on[1:] & ~on[:-1]]; f = 1 / float(np.diff(sob).mean()) if len(sob) > 2 else 0.0
        vsat = float(np.median(vsw[m][on]))
        ok(not r.get("avisos") and abs(f - 33e3) < 0.05 * 33e3 and abs(float(on.mean()) - 0.863) < 0.03 and abs(vsat - 1.0) < 0.1
           and float(vct[m].max()) < 1.3 and float(vct[m].min()) > 0.28,
           f"MC34063 com o CII em 0 V e 1 nF no CT: {f / 1e3:.1f} kHz (33), ligado {float(on.mean()) * 100:.1f} % (86), {vsat:.2f} V sobre a chave com ~1 A (1,0), o CT de {float(vct[m].min()):.2f} a {float(vct[m].max()):.2f} V")
    else:
        ok(False, f"MC34063: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    for nome, cii, drc, txt in (("ci_mc34063_cii", 1.3, "swc", "o CII em 1,3 V (acima da referência)"), ("ci_mc34063_drc", 0.0, None, "o DRC solto (sem corrente de base)")):
        z, seg, r = mc(nome, cii, drc)
        if z is not None:
            m = z["t"] > 0.1e-3; icc = float(np.abs(z["i_cc"][m]).mean()) * 1e3
            ok(float(z["v_sw"][m].min()) > 4.99 and abs(icc - 2.5) < 0.1, f"MC34063 com {txt}: a chave não liga (o SWC fica em {float(z['v_sw'][m].min()):.3f} V) e o chip consome {icc:.2f} mA (2,5)")
        else:
            ok(False, f"MC34063 ({txt}): a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    z, seg, r = mc("ci_mc34063_lim", 0.0, lim=True)
    if z is not None:
        m = z["t"] > 0.1e-3; ipk = float(z["i_L"][m].max())
        ok(0.29 < ipk < 0.35, f"MC34063 com 1 Ω no IPK: a corrente de pico fica em {ipk:.3f} A (0,3 V / 1 Ω = 0,3)")
    else:
        ok(False, f"MC34063, limite: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 35. um voltímetro num nó que só toca pinos de CI (as duas saídas de um LM393 sem mais nada nelas). O Gecko procurava o nó
    # só nas peças soltas da folha e recusava ("references to a disabled component"); com o patch 0017 ele acha também os pinos
    # dos subcircuitos. A saída 2 está em 0 (o transistor dela conduz); a 1, com 10 kΩ ao VCC, em 5 V
    api("editor/novo", {"modo": "descartar"})
    u = poe_ci(id_="LM393")
    liga(u, {"1IN+": "vcc", "1IN-": "gnd", "1OUT": "o1", "2IN+": "gnd", "2IN-": "vcc", "2OUT": "o2", "VCC": "vcc", "GND": "gnd"})
    peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0); peca("R.1", "R", "vcc", "o1", 8, R=10e3)
    volt("VOLT.1", "v_o1", "o1", "gnd", 50); volt("VOLT.2", "v_o2", "o2", "gnd", 54)
    z, seg, r = roda("ci_medida_so_pinos", 1e-6, 1e-4)
    if z is not None:
        ok(abs(float(z["v_o1"][-1]) - 5.0) < 0.01 and abs(float(z["v_o2"][-1])) < 0.01,
           f"um voltímetro num nó que só toca pinos de CI mede: a saída 1 em {float(z['v_o1'][-1]):.3f} V (5) e a 2 em {float(z['v_o2'][-1]):.4f} V (0)")
    else:
        ok(False, f"um voltímetro num nó que só toca pinos de CI: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
    # 36. um pino encostado no fundo de um fio em U: o Gecko comparava só a caixa das duas pontas do fio e deixava o pino de fora,
    # com a bolinha de ligação no desenho (patch 0018). A U.1 e o R.3 nas pontas do U, o R.2 no fundo, o R.4 do R.2 ao U.1
    api("editor/novo", {"modo": "descartar"})
    for n, t, x, y in (("U.1", "U", 30, 30), ("R.3", "R", 40, 30), ("R.2", "R", 35, 40)):
        cmd("CREATE", n, x, y, t)
    cmd("SETP", "U.1", "type", 401); cmd("SETP", "U.1", "uDC", 5.0); cmd("SETP", "R.3", "R", 1e3); cmd("SETP", "R.2", "R", 1e3)
    cmd("INNODE", "U.1", 0, "p"); cmd("INNODE", "R.3", 0, "p"); cmd("OUTNODE", "R.2", 0, "q"); peca("R.4", "R", "q", "p", 50, R=1e3)
    api("editor/fio", {"cantos": [[30, 32], [30, 38], [40, 38], [40, 32]], "dom": "LK"})
    volt("VOLT.1", "v_pq", "p", "q", 60)
    z, seg, r = roda("ci_fio_em_u", 1e-5, 1e-3)
    v = float(z["v_pq"][-1]) if z is not None else float("nan")
    ok(abs(v - 2.5) < 1e-6, f"o pino no fundo de um fio em U está ligado: {v:.4f} V no R.4 (2,5; sem a ligação, 0) {r.get('erro') or ''}")
    # 37. um voltímetro num pino em que nada está ligado, nem dentro nem fora (o terminal de um subcircuito vazio), ou numa peça com
    # as duas pontas no mesmo nó solto: o Gecko tira esse nó da rede, e o índice dele seria o 0, que é o de outro nó (a rodada
    # terminava com a tensão do vcc no medidor). Agora a rodada é recusada, dizendo o medidor e o nó
    for caso in ("pino", "peca"):
        api("editor/novo", {"modo": "descartar"})
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0); peca("R.1", "R", "vcc", "gnd", 8, R=1e3)
        if caso == "pino":
            cmd("CREATE", "SUBCIRCUIT.1", 30, 20, "SUBCIRCUIT"); cmd("CREATE", "SUBCIRCUIT.1#CIRCUIT_TERMINAL.1", 5, 9, "CIRCUIT_TERMINAL")
            liga("SUBCIRCUIT.1", {"CIRCUIT_TERMINAL.1": "solto"})
        else:
            peca("R.2", "R", "solto", "solto", 12, R=1e3)
        volt("VOLT.1", "v_x", "solto", "gnd", 50)
        z, seg, r = roda(f"ci_medida_solta_{caso}", 1e-6, 1e-4); erro = str(r.get("erro") or "")
        ok(z is None and "VOLT.1" in erro and '"solto"' in erro,
           f"um voltímetro num nó em que nada está ligado ({caso}): recusado com o aviso, e não a tensão de outro nó ({erro[:80] or [float(z['v_x'][-1]) if z is not None else r]})")
    # e dois pinos sem nada dentro, um ligado no outro: o nó ficava na rede sem nenhuma peça (a matriz sem solução, "singular", ou
    # o nó como a referência de todos, e o medidor nele com a tensão de outro). Com o medidor, recusado; sem ele, a rodada anda
    def dois_vazios(antes):
        def vazios():
            for k_, x_ in ((1, 30), (2, 45)):
                cmd("CREATE", f"SUBCIRCUIT.{k_}", x_, 20, "SUBCIRCUIT"); cmd("CREATE", f"SUBCIRCUIT.{k_}#CIRCUIT_TERMINAL.1", 5, 9, "CIRCUIT_TERMINAL")
                liga(f"SUBCIRCUIT.{k_}", {"CIRCUIT_TERMINAL.1": "solto"})
        api("editor/novo", {"modo": "descartar"})
        if antes:
            vazios()
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0); peca("R.1", "R", "vcc", "gnd", 8, R=1e3)
        if not antes:
            vazios()
    for antes in (True, False):
        dois_vazios(antes); volt("VOLT.1", "v_x", "vcc", "gnd", 50)
        z, seg, r = roda("ci_dois_vazios", 1e-6, 1e-4)
        ok(z is not None and abs(float(z["v_x"][-1]) - 5.0) < 1e-6, f"dois pinos vazios ligados um no outro ({'antes' if antes else 'depois'} do resto) não param a rodada ({float(z['v_x'][-1]) if z is not None else r.get('erro')} V)")
        volt("VOLT.2", "v_y", "solto", "gnd", 54)
        z, seg, r = roda("ci_dois_vazios_medido", 1e-6, 1e-4); erro = str(r.get("erro") or "")
        ok(z is None and "VOLT.2" in erro and '"solto"' in erro, f"e um voltímetro nesse nó é recusado com o aviso ({erro[:80] or [float(z['v_y'][-1]) if z is not None else r]})")
    # o mesmo com uma peça de duas pontas no nó, as duas nele (ela não o liga a nada)
    dois_vazios(True); peca("R.2", "R", "solto", "solto", 20, R=1e3); volt("VOLT.1", "v_x", "vcc", "gnd", 50)
    z, seg, r = roda("ci_vazio_e_peca", 1e-6, 1e-4)
    ok(z is not None and abs(float(z["v_x"][-1]) - 5.0) < 1e-6, f"nem com uma peça que tem as duas pontas nesse nó ({float(z['v_x'][-1]) if z is not None else r.get('erro')} V)")
    # 38. o nome de um nó de fora igual ao de um de dentro do CI: o medidor de dentro achava primeiro o de fora, escrito no pino.
    # O HCPL-3120 no alto de uma meia-ponte: o K no gnd do controle, e o VEE (que por dentro se chama gnd) a 40 V. Com 5 V entre VCC
    # e VEE, a subtensão segura a saída; medida contra o gnd de fora, a alimentação parecia ter 45 V, e a saída ligava
    for vcc_ in (5.0, 15.0):
        api("editor/novo", {"modo": "descartar"})
        u = poe_ci(id_="HCPL-3120")
        liga(u, {"A": "a", "K": "gnd", "VCC": "vb", "VO": "vo", "VEE": "sw"})
        peca("U.1", "U", "sw", "gnd", 40, type=401, uDC=40.0); peca("U.2", "U", "vb", "sw", 44, type=401, uDC=vcc_)
        peca("U.3", "U", "p", "gnd", 48, type=401, uDC=5.0); peca("R.1", "R", "p", "a", 52, R=330.0); peca("R.2", "R", "vo", "sw", 56, R=1e3)
        volt("VOLT.1", "v_vo", "vo", "sw", 60)
        z, seg, r = roda("ci_hcpl3120_alto", 1e-8, 2e-5)
        v = float(z["v_vo"][-1]) if z is not None else float("nan")
        ok(v < 0.5 if vcc_ < 10 else v > 12, f"HCPL-3120 no alto (VEE a 40 V, K no gnd), {vcc_:g} V de alimentação: a saída a {v:.2f} V do VEE ({'segura pela subtensão' if vcc_ < 10 else 'ligada'}) {r.get('erro') or ''}")
    # e o medidor de dentro num nó de dentro que está vazio é recusado: ele lia o nó de fora de mesmo nome, noutro pino (aqui, o
    # OUT, que fora se chama "in" como a entrada da etapa seguinte)
    for ligado in (False, True):
        api("editor/novo", {"modo": "descartar"})
        cmd("CREATE", "SUBCIRCUIT.1", 30, 20, "SUBCIRCUIT")
        for k_, dentro in enumerate(("in", "out", "g")):
            cmd("CREATE", f"SUBCIRCUIT.1#CIRCUIT_TERMINAL.{k_ + 1}", 5, 9 + 8 * k_, "CIRCUIT_TERMINAL"); cmd("INNODE", f"SUBCIRCUIT.1#CIRCUIT_TERMINAL.{k_ + 1}", 0, dentro)
        cmd("CREATE", "SUBCIRCUIT.1#U.9", 14, 12, "U"); cmd("SETP", "SUBCIRCUIT.1#U.9", "type", 401); cmd("SETP", "SUBCIRCUIT.1#U.9", "uDC", 10.0)
        cmd("INNODE", "SUBCIRCUIT.1#U.9", 0, "out"); cmd("OUTNODE", "SUBCIRCUIT.1#U.9", 0, "g")
        cmd("CREATE", "SUBCIRCUIT.1#VOLT.9", 20, 12, "VOLT"); cmd("OUTNODE", "SUBCIRCUIT.1#VOLT.9", 0, "v_dentro")
        dentro = [k_ for k_ in api("editor/estado")["folhas"] if k_ != "0"]
        r = api("editor/mede", {"nome": "VOLT.9", "tipo": "V", "no1": "in", "no2": "g", "folhas": dentro}); assert not r.get("ERRO") and not r.get("erro"), r
        liga("SUBCIRCUIT.1", {"CIRCUIT_TERMINAL.1": "sinal" if ligado else "NIX_NIX_NIX", "CIRCUIT_TERMINAL.2": "in", "CIRCUIT_TERMINAL.3": "gnd"})
        peca("U.1", "U", "sinal", "gnd", 4, type=401, uDC=3.0); peca("R.1", "R", "sinal", "gnd", 8, R=1e3); peca("R.2", "R", "in", "gnd", 12, R=1e3)
        volt("VOLT.1", "v_in", "in", "gnd", 60)
        z, seg, r = roda("ci_nome_de_fora", 1e-6, 1e-4); erro = str(r.get("erro") or "")
        v = {k_: float(z[k_][-1]) for k_ in ("v_in", "Sub_1_v_dentro") if k_ in z.files} if z is not None else {}
        if ligado:
            ok(abs(v.get("v_in", 0) - 10.0) < 1e-6 and abs(v.get("Sub_1_v_dentro", 0) - 3.0) < 1e-6, f"com o pino ligado, o medidor de dentro lê o nó dele ({v}) {erro}")
        else:
            ok(z is None and "VOLT.9" in erro and '"in"' in erro, f"o medidor de dentro num nó vazio é recusado, e não lê o de fora de mesmo nome ({erro[:90] or v})")
    # 39. uma peça em curto (o Gecko: enabledShorted 2) virada para cima: o fio do curto corria para o lado contrário e encostava
    # num pino até 3 quadrados abaixo dela. O R.1 em curto, dos 12 V à carga; o y, no meio de um divisor de 10 V, logo abaixo
    def encosta(n, x, y, giros, nomes):                    # um resistor com os nomes nos pinos pela posição: {(x, y) do pino: nome}
        cmd("CREATE", n, x, y, "R")
        for _ in range(giros):
            cmd("ROTATE", n)
        for op, t in zip(("INNODE", "OUTNODE"), els()[n]["terminais"]):
            if (t["x"], t["y"]) in nomes:
                cmd(op, n, 0, nomes.pop((t["x"], t["y"])))
        assert not nomes, (n, nomes, els()[n]["terminais"])
    for giros in (0, 2):
        api("editor/novo", {"modo": "descartar"})
        encosta("R.1", 30, 30, giros, {}); encosta("R.5", 30, 26, 0, {(30, 24): "gnd", (30, 28): "v12"})
        encosta("R.4", 32, 32, 1, {(30, 32): "carga", (34, 32): "gnd"}); encosta("R.3", 30, 36, 0, {(30, 34): "y", (30, 38): "gnd"})
        for n in ("R.3", "R.4", "R.5"):
            cmd("SETP", n, "R", 1e3)
        peca("U.1", "U", "v12", "gnd", 60, type=401, uDC=12.0); peca("U.2", "U", "v10", "gnd", 68, type=401, uDC=10.0); peca("R.2", "R", "v10", "y", 72, R=1e3)
        volt("VOLT.1", "v_y", "y", "gnd", 60); volt("VOLT.2", "v_carga", "carga", "gnd", 64)
        arq = Path(api("editor/salvar", {"nome": "ci_teste", "pasta": "circuitos", "sobrescrever": True})["salvo"])
        arq = arq if arq.is_absolute() else RAIZ / arq
        bruto = arq.read_bytes(); gz = bruto[:2] == b"\x1f\x8b"; txt = (gzip.decompress(bruto) if gz else bruto).decode()
        i = txt.index("idStringDialog R.1\n"); ini, fim = txt.rfind("<ElementLK>", 0, i), txt.index("<\\ElementLK>", i)
        bloco = txt[ini:fim]; assert bloco.count("enabledShorted 1") == 1, bloco
        txt = txt[:ini] + bloco.replace("enabledShorted 1", "enabledShorted 2") + txt[fim:]
        arq.write_bytes(gzip.compress(txt.encode()) if gz else txt.encode())
        r = api("editor/abrir", {"arq": str(arq), "modo": "descartar"}); assert not r.get("ERRO"), r
        curto = els()["R.1"].get("curto")
        z, seg, r = roda("ci_curto_virado", 1e-6, 1e-4)
        vy, vc = (float(z["v_y"][-1]), float(z["v_carga"][-1])) if z is not None else (float("nan"),) * 2
        ok(curto and abs(vy - 5.0) < 1e-6 and abs(vc - 12.0) < 1e-6,
           f"uma peça em curto ({'virada' if giros else 'como nasce'}) liga só as duas pontas dela: a carga em {vc:.3f} V (12) e o nó de baixo em {vy:.3f} V (5) {r.get('erro') or ''}")
    # 40. o mesmo nome num nó do circuito e num do domínio magnético (dois pinos, de subcircuitos diferentes): o voltímetro mede o
    # do circuito, e não a força magnetomotriz do outro, em qualquer ordem
    def magnetico():
        cmd("CREATE", "SUBCIRCUIT.1", 30, 20, "SUBCIRCUIT"); cmd("CREATE", "SUBCIRCUIT.1#RELUCTANCE_TERMINAL.1", 5, 9, "RELUCTANCE_TERMINAL")
        cmd("INNODE", "SUBCIRCUIT.1#RELUCTANCE_TERMINAL.1", 0, "m")
        for n, x_ in (("Rel.1", 12), ("MMF.1", 18)):
            cmd("CREATE", f"SUBCIRCUIT.1#{n}", x_, 12, n.split(".")[0]); cmd("INNODE", f"SUBCIRCUIT.1#{n}", 0, "m"); cmd("OUTNODE", f"SUBCIRCUIT.1#{n}", 0, "m0")
        cmd("INNODE", "SUBCIRCUIT.1", 0, "n")            # direto: o servidor não lista os pinos das peças magnéticas
    def divisor():
        peca("U.1", "U", "vcc", "gnd", 4, type=401, uDC=5.0); peca("R.1", "R", "vcc", "gnd", 8, R=1e3)
        cmd("CREATE", "SUBCIRCUIT.2", 50, 20, "SUBCIRCUIT")
        for k_, (n, dentro) in enumerate((("CIRCUIT_TERMINAL.1", "a"), ("CIRCUIT_TERMINAL.2", "v"), ("CIRCUIT_TERMINAL.3", "g"))):
            cmd("CREATE", f"SUBCIRCUIT.2#{n}", 5, 9 + 8 * k_, "CIRCUIT_TERMINAL"); cmd("INNODE", f"SUBCIRCUIT.2#{n}", 0, dentro)
        for n, a_, b_, x_ in (("R.2", "v", "a", 12), ("R.3", "a", "g", 16)):
            cmd("CREATE", f"SUBCIRCUIT.2#{n}", x_, 12, "R"); cmd("SETP", f"SUBCIRCUIT.2#{n}", "R", 1e3)
            cmd("INNODE", f"SUBCIRCUIT.2#{n}", 0, a_); cmd("OUTNODE", f"SUBCIRCUIT.2#{n}", 0, b_)
        liga("SUBCIRCUIT.2", {"CIRCUIT_TERMINAL.1": "n", "CIRCUIT_TERMINAL.2": "vcc", "CIRCUIT_TERMINAL.3": "gnd"})
    for ordem, partes in (("o magnético antes", (magnetico, divisor)), ("o circuito antes", (divisor, magnetico))):
        api("editor/novo", {"modo": "descartar"})
        for parte in partes:
            parte()
        volt("VOLT.1", "v_n", "n", "gnd", 60)
        z, seg, r = roda("ci_dois_dominios", 1e-6, 1e-4)
        v = float(z["v_n"][-1]) if z is not None else float("nan")
        ok(abs(v - 2.5) < 1e-6, f"o mesmo nome num nó do circuito e num do magnético ({ordem}): o voltímetro mede o do circuito ({v:.3f} V; 2,5) {r.get('erro') or ''}")
    z, seg, r = ir2110("ci_ir2110_uvlo", uvlo=True)
    if z is not None:
        on = (z["v_lo"] > 7) | (z["v_ho"] > 7); vcc = z["v_cc"]
        i1 = int(np.argmax(on)); i2 = i1 + int(np.argmax(~on[i1:] & (vcc[i1:] < 8.5)))
        ok(abs(float(vcc[i1]) - 8.6) < 0.05 and abs(float(vcc[i2]) - 8.2) < 0.1, f"IR2110, UVLO: liga com {float(vcc[i1]):.2f} V (8,6) e desliga com {float(vcc[i2]):.2f} V (8,2)")
    else:
        ok(False, f"IR2110, UVLO: a rodada não terminou ({r.get('estado')}: {r.get('erro')})")
finally:
    api("editor/novo", {"modo": "descartar"})

print(f"\n{total - falhas}/{total}")
raise SystemExit(1 if falhas else 0)
