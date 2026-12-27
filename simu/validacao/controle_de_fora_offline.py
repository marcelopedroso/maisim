"""O controle que vem do disco (simu/servidor.py), sem Gecko e sem servidor no ar: o <nome>.controle.json ao lado de um
circuito pode ter vindo de outra pessoa (um .msd importado, um compartilhado). Confere: ao abrir (controle_do_arquivo) e ao
ler o controle de trabalho (le_controle), só ficam as chaves conhecidas, números finitos, nomes que o confere_controle
aceita (parâmetros, acionamentos, arquivos .py e .c/.h, controladores) e textos curtos; nada disso levanta (um JSON
estragado ou aninhado demais dá o padrão); todo controle dos exemplos e dos dados de teste sai igual ao de antes
(completa_controle); a aparência só aceita cores e nomes exatos (sem quebra de linha no fim); e o processo do controle em C
recusa gravar um arquivo cujo nome não é um nome simples (nada sai da pasta da rodada)."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
P = AQUI.parent                                          # simu/
RAIZ = P.parent
T = Path(tempfile.mkdtemp(prefix="controle_de_fora_"))
falhas = 0


def ok(c, t):
    global falhas
    print(("OK   " if c else "FALHA"), t, flush=True)
    falhas += (not c)


def limpa_antiga(L):                                     # o limpa_layout de antes das conferências de tipo (para comparar)
    itens = []
    for x in L["itens"]:
        if not isinstance(x, dict):
            continue
        if isinstance(x.get("secao"), str) and 0 < len(x["secao"]) <= 120:
            itens.append({"secao": x["secao"], **({"recolhida": True} if x.get("recolhida") else {})})
        elif isinstance(x.get("sinais"), list):
            p = {k: x[k] for k in srv.CHAVES_PAINEL if k in x}
            p["titulo"] = str(p.get("titulo") or "")[:200]
            p["sinais"] = [c for c in x["sinais"] if isinstance(c, str) and 0 < len(c) <= 120][:200]
            if not isinstance(p.get("xy"), dict):
                p.pop("xy", None)
            itens.append(p)
    return {"itens": itens, **({"colunas": L["colunas"]} if L.get("colunas") in (1, 2, 3) else {})}


try:
    # o perfil de teste, com todas as pastas aqui (nada da instância de teste nem dos dados de quem usa)
    os.environ.update(MAISIM_PERFIL="teste", MAISIM_DADOS=str(T / "dados"), MAISIM_CACHE=str(T / "cache"), MAISIM_SIMU_CACHE=str(T / "cache"),
                      MAISIM_SALVOS=str(T / "dados" / "circuitos"), MAISIM_BIBLIOTECA=str(T / "dados" / "subcircuitos"),
                      MAISIM_RODADAS=str(T / "dados" / "rodadas"), MAISIM_SCRIPTS=str(T / "dados" / "scripts"),
                      MAISIM_CONTEXTOS=str(T / "dados" / "contextos"), MAISIM_CLAUDE_DIR=str(T / "claude"), MAISIM_CURSOR_DIR=str(T / "cursor"),
                      MAISIM_FERRAMENTAS=str(T / "ferramentas"), MAISIM_DEEPSEEK_DIR=str(T / "deepseek"))
    sys.path.insert(0, str(P))
    spec = importlib.util.spec_from_file_location("srv", P / "servidor.py"); srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)
    MARCA = "<i data-marca>"                                 # um texto que só não pode virar número nem nome
    pasta = T / "circuitos"
    pasta.mkdir(parents=True)
    arq = pasta / "de_fora.ipes"
    arq.write_text("")
    fora = {"ativo": True, "Ts": "1e-4", "codigo": "def passo(t, m, p, e):\n    return {}\n", "extra": MARCA,
            "parametros": [{"nome": "k1", "valor": MARCA, "unidade": "V"}, {"nome": "k2", "valor": "nan"}, {"nome": "k3", "valor": 1e999},
                           {"nome": "k4", "valor": 2.5, "unidade": MARCA * 10, "outra": MARCA}, {"nome": "x y", "valor": 1.0},
                           {"nome": MARCA, "valor": 1.0}, {"nome": "Ts", "valor": 1.0}, {"nome": "k4", "valor": 3.0}, "linha", None],
            "acionamentos": [{"t": MARCA, "alvo": "CONST:a", "valor": 1}, {"t": 0.1, "alvo": "CONST:a", "valor": "inf"},
                             {"t": 0.2, "alvo": f"CONST:{MARCA}", "valor": 1}, {"t": 0.3, "alvo": "outro:a", "valor": 1},
                             {"t": 0.05, "alvo": "p:k4", "valor": 7}, {"t": -1, "alvo": "p:k4", "valor": 7}],
            "atraso": {"modo": MARCA, "tempo": MARCA}, "atuacoes": ["CONST_1", MARCA, 3, "y\n"],
            "arquivos": {"bom.py": "x = 1\n", "../fora.py": "x = 1\n", "a.py\n": "x = 1\n", "controle.py": "x = 2\n", "num.py": 3},
            "controladores": [{"nome": "c1", "arquivo": "bom.py", "medidas": ["v1", MARCA], "atuacoes": ["CONST_1"], "subcircuitos": []},
                              {"nome": "c2", "arquivo": "../fora.py"}, {"nome": MARCA, "arquivo": "controle.py"}, {"nome": "c1", "arquivo": "controle.py"},
                              "linha"],
            "rede": {"latencia": MARCA},
            "c": {"usar": True, "precisao": MARCA, "arquivos": {"controle.c": "int x;\n", "../fora.c": "", "maisim_sil.c": "", "Controle.c": ""},
                  "sinc": {"py": MARCA * 20, "c": "", "ok": 1}}}
    srv.arquivo_controle(arq).write_text(json.dumps(fora))
    c = srv.controle_do_arquivo(arq)
    ok("extra" not in c and set(c) <= set(srv.controle_padrao()), f"só as chaves conhecidas ({sorted(set(c) - set(srv.controle_padrao()))})")
    ok(c["Ts"] == 1e-4 and isinstance(c["Ts"], float), f"o Ts vira número ({c['Ts']!r})")
    ok(c["parametros"] == [{"nome": "k4", "valor": 2.5, "unidade": (MARCA * 10)[:20]}],
       f"parâmetros: só os de nome válido e valor finito, sem repetir, a unidade curta ({c['parametros']})")
    ok(all(isinstance(q["valor"], float) for q in c["parametros"]), "o valor de cada parâmetro é número")
    ok(c["acionamentos"] == [{"t": 0.05, "alvo": "p:k4", "valor": 7.0}], f"acionamentos: só os de alvo e números válidos ({c['acionamentos']})")
    ok(c["atraso"] == {"modo": "logo", "tempo": 0.0}, f"o atraso: modo conhecido e tempo numérico ({c['atraso']})")
    ok(c["atuacoes"] == ["CONST_1"], f"atuações: só nomes ({c['atuacoes']})")
    ok(c["arquivos"] == {"bom.py": "x = 1\n"}, f"arquivos .py: só nomes simples, sem o controle.py e só texto ({sorted(c['arquivos'])})")
    ok([q["nome"] for q in c["controladores"]] == ["c1"] and c["controladores"][0]["medidas"] == ["v1"],
       f"controladores: nome válido, arquivo que existe, sem repetir, medidas válidas ({c['controladores']})")
    ok(c["rede"] == {"latencia": 0.0}, f"a latência é número ({c['rede']})")
    ok(c["c"]["arquivos"] == {"controle.c": "int x;\n"} and c["c"]["precisao"] == "double" and c["c"]["usar"] is True,
       f"o C: só nomes simples, sem os do MaiSim nem repetidos por maiúscula, precisão conhecida ({c['c']})")
    ok(c["c"]["sinc"] == {"py": (MARCA * 20)[:40], "c": "", "ok": True}, f"o sinc do C: textos curtos ({c['c']['sinc']})")
    ok(MARCA not in json.dumps({k: v for k, v in c.items() if k not in ("c",)}).replace((MARCA * 10)[:20], ""),
       "a marca não sobra em número, nome ou chave")

    # nada levanta ao abrir: JSON estragado, aninhado demais, de outro tipo, chaves de outro tipo
    for nome, txt in (("JSON estragado", "{"), ("JSON aninhado demais", "[" * 200000 + "]" * 200000), ("uma lista", "[1, 2]"),
                      ("sem código", json.dumps({"ativo": True})),
                      ("tipos trocados", json.dumps({"codigo": 3, "parametros": {"a": 1}, "acionamentos": "x", "arquivos": [1], "controladores": {},
                                                     "rede": [], "atraso": "x", "c": [], "atuacoes": "abc", "Ts": [1]}))):
        srv.arquivo_controle(arq).write_text(txt)
        try:
            c = srv.controle_do_arquivo(arq)
            ok(isinstance(c, dict) and isinstance(c["parametros"], list) and isinstance(c["codigo"], str), f"{nome}: abre (sem erro)")
        except Exception as e:  # noqa: BLE001
            ok(False, f"{nome}: levantou {type(e).__name__}: {str(e)[:80]}")

    # os limites do código: no limite abre com tudo; acima, abrir é um erro que diz o quê (antes, o que passava sumia sem
    # aviso, e o próximo Salvar o apagava do arquivo). O arquivo no disco não muda
    def abre_com(**muda):
        srv.arquivo_controle(arq).write_text(json.dumps({"codigo": "x = 1\n", **muda}))
        antes = srv.arquivo_controle(arq).read_bytes()
        try:
            srv.confere_limites_do_arquivo(arq)
            erro = None
        except srv.ErroMotor as e:
            erro = str(e)
        return erro, srv.arquivo_controle(arq).read_bytes() == antes
    em_c = lambda n: {"usar": True, "arquivos": {f"sm{k}.c": f"int a{k};\n" for k in range(n)}}
    erro, _ = abre_com(c=em_c(srv.ARQS_C_MAX))
    ok(erro is None and len(srv.controle_do_arquivo(arq)["c"]["arquivos"]) == 50, f"50 arquivos em C: abre, com os 50 ({erro})")
    erro, igual = abre_com(c=em_c(55))
    ok(erro and "55" in erro and "50" in erro and "de_fora" in erro and igual, f"55 arquivos em C: não abre e diz quantos são e o máximo ({erro})")
    grande = "x" * (srv.ARQ_TAM_MAX + 1)
    erro, igual = abre_com(c={"arquivos": {"controle.c": "int x;\n", "tabela.h": grande}})
    ok(erro and "tabela.h" in erro and "controle.c" not in erro and igual, f"um .h grande demais: não abre e diz qual ({erro})")
    erro, igual = abre_com(arquivos={"bom.py": "x = 1\n", "tabela.py": grande})
    ok(erro and "tabela.py" in erro and "bom.py" not in erro and igual, f"um .py grande demais: não abre e diz qual ({erro})")
    erro, igual = abre_com(codigo=grande)
    ok(erro and "controle.py" in erro and igual, f"o controle.py grande demais: não abre, em vez de abrir com o modelo no lugar ({erro})")
    erro, igual = abre_com(arquivos={f"m{k}.py": "" for k in range(srv.ARQS_PY_MAX + 1)})
    ok(erro and "1000" in erro and igual, f"1001 arquivos .py: não abre ({erro})")
    erro, igual = abre_com(arquivos={f"m{k}.py": "x" * srv.ARQ_TAM_MAX for k in range(101)})
    ok(erro and "20" in erro and igual, f"o controle inteiro grande demais: não abre ({erro})")
    try:                                                 # e guardar pela página diz o limite do C, não o dos .py (dizia 1000)
        srv.confere_controle({**srv.controle_padrao(), "c": em_c(55)})
        erro = None
    except srv.ErroMotor as e:
        erro = str(e)
    ok(erro and "55" in erro and "50" in erro and "1000" not in erro, f"guardar 55 arquivos em C: o erro diz o limite certo ({erro})")
    acima = [f.name for f in sorted((RAIZ / "exemplos").rglob("*.controle.json")) if srv.passa_do_limite(json.loads(f.read_text()))]
    ok(not acima, f"nenhum exemplo passa dos limites {acima}")

    # os outros arquivos ao lado do circuito (aparência, layout do scope): aninhado demais dá o padrão, sem erro
    FUNDO = "[" * 200000 + "]" * 200000
    srv.arquivo_aparencia(arq).write_text(FUNDO)
    srv.arquivo_cores(arq).write_text(FUNDO)
    try:
        ok(srv.aparencia_do_arquivo(arq) == srv.limpa_aparencia({}), "aparência aninhada demais: a vazia (sem erro)")
    except Exception as e:  # noqa: BLE001
        ok(False, f"aparência aninhada demais: levantou {type(e).__name__}")
    salvo = srv.SALVOS / "de_fora_scope.ipes"
    salvo.parent.mkdir(parents=True, exist_ok=True)
    salvo.write_text("")
    srv.arquivo_scope(salvo).write_text(FUNDO)
    try:
        ok(srv.scope_padrao_le(str(salvo)) == {"layout": None}, "layout do scope aninhado demais: sem layout (sem erro)")
    except Exception as e:  # noqa: BLE001
        ok(False, f"layout do scope aninhado demais: levantou {type(e).__name__}")

    # o .ipes comprimido lido pelo servidor (abrir, trocar o solver): o mesmo teto do ipes.py
    import zlib  # noqa: E402
    import ipes  # noqa: E402
    grande = T / "grande.ipes"
    z = zlib.compressobj(1, zlib.DEFLATED, 31)
    with open(grande, "wb") as f:
        for _ in range(ipes.MAX_IPES // (1 << 20) + 1):
            f.write(z.compress(bytes(1 << 20)))
        f.write(z.flush())
    for nome_f, fn in (("_texto", lambda: srv._texto(grande)), ("aplica_solver", lambda: srv.aplica_solver(grande, 1))):
        try:
            fn()
            ok(False, f"servidor.{nome_f}: um .ipes que se abre além do teto deveria ser recusado")
        except ValueError as e:
            ok(isinstance(e, ipes.IpesGrande), f"servidor.{nome_f}: um .ipes que se abre além do teto é recusado ({type(e).__name__})")
    grande.unlink()

    # o controle de trabalho (o controle.json do cache) também é conferido ao ler
    srv.CONTROLE.parent.mkdir(parents=True, exist_ok=True)
    srv.CONTROLE.write_text(json.dumps(fora))
    c = srv.le_controle()
    ok(c["parametros"] == [{"nome": "k4", "valor": 2.5, "unidade": (MARCA * 10)[:20]}] and c["arquivos"] == {"bom.py": "x = 1\n"},
       "le_controle: o controle de trabalho sai conferido")

    # todo controle salvo por um MaiSim sai igual: os dos exemplos e os dos dados de teste
    iguais, vistos = [], 0
    for f in sorted(list((RAIZ / "exemplos").rglob("*.controle.json")) + list((P / "validacao" / "dados").rglob("*.controle.json"))):
        d = json.loads(f.read_text())
        vistos += 1
        if srv.limpa_controle(d) != srv.completa_controle(d):
            iguais.append(f.name)
        c2 = srv.confere_controle(d)                         # o que o salvar gravaria também passa igual
        if srv.limpa_controle(c2) != srv.completa_controle(c2):
            iguais.append(f.name + " (conferido)")
    ok(vistos >= 5 and not iguais, f"{vistos} controles dos exemplos e dos dados de teste saem iguais ao de antes {iguais}")
    ok(srv.limpa_controle(srv.controle_padrao()) == srv.controle_padrao(), "o controle padrão sai igual")

    # a aparência: cores e nomes exatos (sem a quebra de linha no fim que o $ aceitava)
    a = srv.limpa_aparencia({"cores": {"v1": "#aabbcc", "v2": "#aabbcc\n"}, "pontas": {"v1": {"+": "R1", "-": "R2\n"}}})
    ok(a["cores"] == {"v1": "#aabbcc"} and a["pontas"] == {"v1": {"+": "R1"}}, f"aparência: cor e componente exatos ({a['cores']}, {a['pontas']})")
    ok(not srv.IDENT.match("k1\n") and not srv.ARQ_PY.match("a.py\n") and not srv.ARQ_C.match("a.c\n") and not srv.NOME_SINAL.match("v\n")
       and srv.IDENT.match("k1") and srv.ARQ_PY.match("a.py") and srv.ARQ_C.match("a.h"), "os nomes do controle: exatos (sem quebra de linha no fim)")

    # o processo do controle em C: um nome que não é simples nunca vira arquivo (mesmo sem o servidor conferir antes)
    rod = T / "rodada"
    rod.mkdir()
    ped = {"op": "carrega", "arquivo": "controle.c", "sinais": {"m": [], "p": [], "u": []}, "p": {},
           "arquivos_c": {"controle.c": "int x;\n", "../marca_fora.h": "/* */\n"}}
    r = subprocess.run([sys.executable, "-I", str(P / "controle_worker_c.py")], input=json.dumps(ped) + "\n", capture_output=True, text=True,
                       cwd=str(rod), timeout=60, env={**os.environ, "MAISIM_LINGUA": "pt"})
    resp = json.loads((r.stdout.strip().splitlines() or ["{}"])[0])
    ok(not (T / "marca_fora.h").exists(), "worker C: o arquivo de nome com pasta não foi gravado fora da rodada")
    ok(resp.get("ok") is False and "marca_fora" in str(resp.get("erro")), f"worker C: recusa com o motivo ({str(resp.get('erro'))[:90]})")
    rod2 = T / "rodada2"
    rod2.mkdir()
    ped["arquivos_c"] = {"controle.c": "int x;\n", "a-b.c": "/* */\n"}
    r = subprocess.run([sys.executable, "-I", str(P / "controle_worker_c.py")], input=json.dumps(ped) + "\n", capture_output=True, text=True,
                       cwd=str(rod2), timeout=60, env={**os.environ, "MAISIM_LINGUA": "pt"})
    resp = json.loads((r.stdout.strip().splitlines() or ["{}"])[0])
    ok(resp.get("ok") is False and "a-b.c" in str(resp.get("erro")) and not (rod2 / "a-b.c").exists(),
       f"worker C: um nome fora da regra não vira arquivo ({str(resp.get('erro'))[:90]})")


    # os textos do arquivo vão para arquivos em UTF-8 e para o compile(): o surrogate sozinho vira U+FFFD e o caractere nulo sai
    ruim = {"codigo": "def passo(t, m, p, e):\n    return {}  # \ud800\x00\n", "parametros": [{"nome": "k", "valor": 1, "unidade": "V\udc00\x00"}],
            "arquivos": {"m.py": "x = 1\x00\n# \ud800\n"}, "controladores": [],
            "c": {"usar": False, "arquivos": {"controle.c": "int x;\x00 /* \udfff */\n"}, "sinc": {"py": "a\ud800", "c": "b\x00", "ok": True}}}
    c = srv.limpa_controle(ruim)
    texto_c = json.dumps(c, ensure_ascii=False)
    ok("\x00" not in texto_c and not any("\ud800" <= ch <= "\udfff" for ch in texto_c), "sem caractere nulo nem surrogate sozinho no controle limpo")
    ok(c["codigo"].endswith("# \ufffd\n") and c["arquivos"]["m.py"] == "x = 1\n# \ufffd\n" and c["parametros"][0]["unidade"] == "V\ufffd"
       and c["c"]["arquivos"]["controle.c"] == "int x; /* \ufffd */\n" and c["c"]["sinc"]["py"] == "a\ufffd" and c["c"]["sinc"]["c"] == "b",
       "o surrogate sozinho vira U+FFFD e o nulo sai (código, módulos, C, unidade, sinc)")
    srv.arquivo_controle(arq).write_text(json.dumps(ruim))
    try:
        srv.carrega_controle_de(arq)
        ok(json.loads(srv.CONTROLE.read_text(encoding="utf-8"))["arquivos"] == {"m.py": "x = 1\n# \ufffd\n"},
           "abrir um circuito com esse controle: o controle de trabalho é gravado inteiro")
    except Exception as e:  # noqa: BLE001
        ok(False, f"abrir um circuito com esse controle: levantou {type(e).__name__}")
    srv.arquivo_aparencia(arq).write_text(json.dumps({"cores": {"\ud800": "#aabbcc", "v 1": "#aabbcc", "v1": "#aabbcc"},
                                                      "pontas": {"\ud800": {"+": "R1"}, "v1": {"+": "R1"}}, "fora": ["12", "12\n", "\u0661"]}))
    try:
        srv.carrega_aparencia_de(arq)
        a = srv.le_aparencia()
        ok(a["cores"] == {"v1": "#aabbcc"} and a["pontas"] == {"v1": {"+": "R1"}} and a["fora"] == ["12"],
           f"aparência: só canais e identificadores que as rotas aceitam ({a['cores']}, {a['pontas']}, {a['fora']})")
    except Exception as e:  # noqa: BLE001
        ok(False, f"abrir um circuito com essa aparência: levantou {type(e).__name__}")
    # um caractere nulo no código que chega pela página: o painel do controle nunca quebra (no Python 3.10 e 3.11, ValueError)
    nulo = "def passo(t, m, p, e):\n    return {}\x00\n"
    try:
        erros, _ = srv.verifica_codigo(nulo)
        ok(len(erros) == 1 and erros[0]["msg"] == srv.lingua.tr("controle.caractere_nulo"), f"verifica_codigo: o nulo vira um erro na linha ({erros})")
        ok(srv.confere_codigo(nulo, [], []) == [] and srv._sintaxe_ok(nulo) is False, "confere_codigo e _sintaxe_ok: o nulo não levanta")
        cn = srv.completa_controle({"codigo": nulo, "arquivos": {"m.py": "x = 1\x00\n"}})
        srv.analisa_modulos(cn)
        ok(True, "analisa_modulos: um módulo com nulo não levanta")
        srv.CONTROLE.write_text(json.dumps(cn), encoding="utf-8")
        ok(isinstance(srv.painel_controle(cn), dict), "painel_controle (o GET /editor/controle): responde com um código com nulo")
    except Exception as e:  # noqa: BLE001
        ok(False, f"um código com caractere nulo: levantou {type(e).__name__}: {str(e)[:80]}")

    # aux.py e afins são nomes comuns de módulo (o Windows de hoje os grava como arquivos): continuam
    c = srv.limpa_controle({"codigo": "", "arquivos": {"aux.py": "x = 1\n", "auxiliar.py": "x = 1\n"}, "c": {"arquivos": {"controle.c": "", "com3.c": ""}}})
    ok(sorted(c["arquivos"]) == ["aux.py", "auxiliar.py"] and sorted(c["c"]["arquivos"]) == ["com3.c", "controle.c"], f"limpa_controle: aux.py e com3.c continuam ({c['arquivos']})")

    # as expressões que conferem nomes: exatas (\Z, e não $, que aceita uma quebra de linha no fim)
    ok(all(not rx.match(v + "\n") and rx.match(v) for rx, v in ((srv.ROTULO, "v1"), (srv.FOLHA, "-12"), (srv.NOME_ARQ, "buck"), (srv.VARIAVEL, "$Ra"),
                                                              (srv.NOME_TROCA, "v1"), (srv.CANAL, "v1"), (srv.UID, "12"))) and not srv.UID.match("\u0661"),
       "ROTULO, FOLHA, NOME_ARQ, VARIAVEL, NOME_TROCA, CANAL e UID: exatos")
    import modo_script  # noqa: E402
    ok(modo_script.NOME_OK.match("a") and not modo_script.NOME_OK.match("a\n"), "modo_script.NOME_OK: exato")

    # o que uma rodada pode escrever no Gecko (F3: "poucas coisas serão interativas"): o const de um CONST do circuito e o rON
    # das chaves de um potenciômetro; um C, o rON de outra chave ou o CONST de dentro de um CI levantam, e nada vai
    pots = {"U1": {"aw": "U1#S_aw", "wb": "U1#S_wb"}}
    perm = srv.escritas_da_rodada({"k": "CONST.1", "SM_k": "SM#CONST.2"}, pots)
    ok(perm == {"CONST.1:const", "SM#CONST.2:const", "U1#S_aw:rON", "U1#S_wb:rON"}, f"escritas_da_rodada: os CONST e as chaves do potenciômetro ({sorted(perm)})")
    boas = ["CONST.1:const:1.0", "U1#S_aw:rON:250.0", "U1#S_wb:rON:750.0"]
    ok(srv.confere_escritas(boas, perm) == boas, "confere_escritas: as permitidas passam, na ordem")
    for ruim in ("C.1:C:1e-06", "S.1:rON:0.01", "SM#CONST.9:const:0.0", "CONST.1:enabled:0", "U1#S_aw:rOFF:1.0"):
        try:
            srv.confere_escritas(["CONST.1:const:1.0", ruim], perm)
            ok(False, f"confere_escritas: {ruim} deveria ser recusada")
        except srv.ErroMotor as e:
            ok(ruim.rsplit(":", 1)[0] in str(e), f"confere_escritas: {ruim} recusada ({e})")
    ok([srv.pot_pos(x) for x in (-3, 0.2, 0.3, 33.3, 99.9, 120)] == [0.0, 0.0, 0.5, 33.5, 100.0, 100.0], "pot_pos: no degrau de 0,5 %, de 0 a 100")
    ok(srv.pot_rons(1e3, 25) == (250.0, 750.0) and srv.pot_rons(1e3, 0) == (1e-3, 1e3) and srv.pot_rons(1e3, 100) == (1e3, 1e-3),
       "pot_rons: R·k e R·(1 − k), no mínimo 1 mΩ")
    ok(srv.setm_devolve({"CONST.1": "0.5", "U1#S_aw:rON": "250.0"}) == "SETM CONST.1:const:0.5 U1#S_aw:rON:250.0",
       "setm_devolve: o CONST pelo nome e a chave do potenciômetro pelo nome:parâmetro")

    # o layout do scope (um .scope.json de fora): cada chave com o tipo que o scope espera
    L = srv.limpa_layout({"itens": [{"titulo": "p", "sinais": ["v1"], "altura": "300", "largura": [2], "yFixo": ["a", 1], "pFixo": [0, "5"],
                                     "ganhos": {"v1": "2", "v2": "x", "a b": 3, "v3": True, "": 2}, "modo": {}, "solto": "sim", "recolhido": 0,
                                     "med": {"aberto": 1, "t0": "1.5", "n": [], "hs": 3, "comb": "nenhum", "oculta": {"s": 1, "t": None},
                                             "imp": "x", "esp": {"hmax": "50", "log": "não", "dec": {}}, "cur": {"a": None, "b": "x", "on": 1},
                                             "pot": {"on": 1, "pares": [{"v": "v1", "i": "i1"}, {"v": 1, "i": "i"}, "x"]}, "extra": "<b data-marca>"},
                                     "gat": {"on": 1, "fonte": "v1", "borda": "descida", "modo": "x", "nivel": "2.5", "hist": [], "janela": 0.02, "janela0": "0.05",
                                             "n": 4, "cur": {"on": 0, "a": "1", "b": None}, "extra": "<b data-marca>"}},
                                    {"titulo": "q", "sinais": [], "med": "x", "gat": [1], "yFixo": [0, 1], "altura": 220, "largura": 1.5, "modo": "y"}]})
    p, q = L["itens"]
    ok(p["altura"] == 300.0 and "largura" not in p and "yFixo" not in p and p["pFixo"] == [0, 5.0] and p["ganhos"] == {"v1": 2.0, "a b": 3}
       and "modo" not in p and p["solto"] is True and p["recolhido"] is False, f"layout: números, pares e modos com o tipo certo ({p})")
    ok(p["med"] == {"aberto": True, "t0": 1.5, "comb": "nenhum", "oculta": {"s": True, "t": False}, "esp": {"hmax": 50.0, "log": True},
                    "cur": {"a": None, "on": True}, "pot": {"on": True, "pares": [{"v": "v1", "i": "i1"}]}},
       f"layout: a medição só com as chaves e os tipos do scope ({p['med']})")
    ok(p["gat"] == {"on": True, "fonte": "v1", "borda": "descida", "nivel": 2.5, "janela": 0.02, "janela0": 0.05, "n": 4, "cur": {"on": False, "a": 1.0}}
       and "gat" not in q, f"layout: o gatilho só com as chaves e os tipos do scope ({p['gat']})")
    ok("med" not in q and q["yFixo"] == [0, 1] and q["altura"] == 220 and q["largura"] == 1.5 and q["modo"] == "y",
       f"layout: o que um MaiSim grava passa igual ({q})")
    iguais, vistos = [], 0
    for f in sorted(list((RAIZ / "exemplos").rglob("*.scope*.json")) + list((P / "validacao" / "dados").rglob("*.scope*.json"))):
        try:
            d = json.loads(f.read_text())
            d = d.get("layout", d) if isinstance(d, dict) else d
            antes = srv.limpa_layout(d)
        except (ValueError, srv.ErroMotor):
            continue
        vistos += 1
        if srv.limpa_layout(antes) != antes or json.dumps(antes, sort_keys=True) != json.dumps(limpa_antiga(d), sort_keys=True):
            iguais.append(f.name)
    ok(vistos >= 3 and not iguais, f"{vistos} layouts dos exemplos e dos dados de teste saem iguais ao de antes {iguais}")
finally:
    shutil.rmtree(T, ignore_errors=True)
raise SystemExit(1 if falhas else 0)
