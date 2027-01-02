#!/usr/bin/env python3
"""MaiSim / simu: o circuito dos modelos do GeckoCIRCUITS desenhado no navegador, a partir do .ipes (ipes.py).
Só biblioteca padrão. Tudo sob /maisim/simu/ (página, static/, modelos, circuito?arq=…); / redireciona.
A página do MaiSim (MAISIM_PORTA_PAGINA, 7100) encaminha /maisim/simu para cá.
uso (da raiz do projeto): python3 simu/servidor.py [--porta 7101]  →  http://localhost:7101/maisim/simu/"""
import argparse
import atexit
import base64
import bisect
import glob
import gzip
import hashlib
import heapq
import json
import math
import sys
import time
import os
import uuid
import io
import zipfile
import random
import shutil
import signal
import re
import queue
import subprocess
import tempfile
import threading
from collections import Counter, OrderedDict, defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "config"))
import ler_config  # noqa: E402
ler_config.aplica()                          # as portas e as pastas (config/padrao.env, o perfil, o .env), antes de ler o ambiente
import lingua  # noqa: E402                    o idioma de cada pedido (português e inglês)
from caminhos import dentro_de  # noqa: E402   um caminho de um pedido só dentro das pastas daqui
from corpo_pedido import LeCorpoAteOFim  # noqa: E402   o corpo de um pedido lido até o fim antes de fechar (o RST no Windows)
import textos  # noqa: E402,F401               os textos do simu nos dois idiomas (registra o catálogo)

import projeto_controle
from ipes import descomprime, monta, LED_CORES, SOLVERS, solver_do_texto, solver_valido, troca_solver, TRAFOS
from motor import ErroMotor, Motor, desconhece
import arquivos  # noqa: E402                 trocar e apagar arquivos sem quebrar no Windows
import contextos
import ia as ias_maisim
import janelas_gecko
import atualizacao
import msd
import nuvem
import conta
import nuvem_desktop
import nuvem_compartilhados
import processos  # noqa: E402                as IAs e o login: num grupo próprio (Linux e Windows)
import resumo_rodada
import sinais_c
import tf  # noqa: E402                         a função de transferência do bloco TF (ler H(s), as regras do Gecko)

sys.path.insert(0, str(Path(__file__).parents[1] / "scope"))
from publica import PublicadorScope  # noqa: E402  (o mesmo publicador do run.py)

AQUI = Path(__file__).parent
RAIZ = AQUI.parent                           # a raiz do projeto
MODELOS = RAIZ / "exemplos"                  # os circuitos de exemplo (no repositório)
DADOS = Path(os.environ["MAISIM_DADOS"])     # os dados de quem usa (fora do repositório)
PREFIXO = "/maisim/simu"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css", ".json": "application/json",
         ".woff2": "font/woff2"}
SALVOS = Path(os.environ.get("MAISIM_SALVOS") or DADOS / "circuitos")   # onde o editor salva (aparece na lista de modelos)
COMPARTILHADOS = DADOS / "compartilhados"    # os circuitos compartilhados com esta conta: um por pasta (<id>/), fora dos seus
RECENTES = DADOS / "recentes.json"           # os circuitos abertos por último (anota_recente)
# MAISIM_SIMU_CACHE, MAISIM_PORTA_MOTOR e MAISIM_TELA_X: outra instância (de teste) com o seu Gecko, sem mexer no do MaiSim
ESTADO = Path(os.environ.get("MAISIM_SIMU_CACHE") or Path(os.environ["MAISIM_CACHE"]) / "simu") / "estado.ipes"   # o Gecko salva aqui o que está aberto
lingua.guarda_ultima_em(ESTADO.parent / "lingua.txt")   # a última língua vista: a das threads que sobem com o servidor
ESTADO.parent.mkdir(parents=True, exist_ok=True)   # numa instalação nova a pasta não existe, e o Gecko não a cria ao salvar
MOTOR = Motor(int(os.environ["MAISIM_PORTA_MOTOR"]))
TELA = os.environ["MAISIM_TELA_X"]
editor = {"aberto": None}                    # o modelo que o editor abriu no Gecko do MaiSim (guardado em ABERTO: sobrevive a reiniciar)
ABERTO = ESTADO.with_name("aberto.txt")
try:
    editor["aberto"] = ABERTO.read_text().strip().replace("\\", "/") or None   # uma versão de antes gravava com "\\" no Windows
except OSError:
    pass


# fechado (Marcelo, 22/10: "fechar o circuito, para não ficar sempre um aberto"): o Gecko vazio e o simu sem circuito
# nenhum, até abrir um, começar um novo ou pôr um componente; sobrevive a reiniciar (o arquivo FECHADO)
FECHADO = ESTADO.with_name("fechado")
editor["fechado"] = FECHADO.exists()


def marca_fechado(sim):
    editor["fechado"] = bool(sim)
    try:
        FECHADO.touch() if sim else FECHADO.unlink(missing_ok=True)
    except OSError:
        pass


def marca_aberto(rel):
    editor["aberto"] = rel
    editor["gravacao"] = None                    # (só o abre_gravacao o marca, logo depois)
    try:
        ABERTO.parent.mkdir(parents=True, exist_ok=True)
        ABERTO.write_text(rel or "")
    except OSError:
        pass
    if rel:
        anota_recente(rel)
    if globals().get("NUVEM") is not None:            # no online: o que esperava este circuito fechar desce agora
        NUVEM.solta()


RECENTES_N = 20


def anota_recente(rel):
    """Os circuitos abertos por último (a tela inicial: "Recentes"; Marcelo, 24/10): {arq: quando}, os RECENTES_N mais novos,
    em MAISIM_DADOS/recentes.json. Abrir e salvar passam por aqui (marca_aberto); um circuito novo sem nome não."""
    try:
        r = json.loads(RECENTES.read_text()) if RECENTES.is_file() else {}
        r[rel] = time.time()
        r = dict(sorted(r.items(), key=lambda kv: -kv[1])[:RECENTES_N])
        RECENTES.parent.mkdir(parents=True, exist_ok=True)
        RECENTES.write_text(json.dumps(r))
    except (OSError, ValueError, TypeError):
        pass


NOME = re.compile(r"^[A-Za-z0-9_.#$+\-]+\Z")   # nome de componente / variável (sem espaço)
ROTULO = re.compile(r"^[A-Za-z0-9_.$+\-]*\Z")


def assinatura(r):
    """O que importa de um modelo lido: cada elemento inteiro (todas as linhas do bloco menos as que o Gecko muda sozinho:
    ipes._bruto), fios e variáveis globais. Antes eram só alguns campos, e edições como a tensão inicial do capacitor, a
    queda do diodo ou o que o medidor mede passavam despercebidas (e eram descartadas sem pergunta)."""
    els = sorted((fid, e["nome"], e.get("bruto") or (e["tipo"], e["x"], e["y"], e["dir"], tuple(e["entradas"]), tuple(e["saidas"]),
                  tuple(e["mede"]), tuple(sorted((k, v) for k, v in e["par"].items() if isinstance(v, float) and not k.endswith("_guardado")))))
                 for fid, fl in r["folhas"].items() for e in fl["elementos"])
    fios = sorted((f["folha"], f["dom"], f["rotulo"], tuple(map(tuple, f["pts"]))) for fl in r["folhas"].values() for f in fl["fios"])
    solver = (r.get("simulacao") or {}).get("solver") or 0   # o método de integração (⚙) também é do circuito: trocar é mudança
    return (els, fios, sorted(r.get("globais", {}).items())) + ((solver,) if solver else ())   # o padrão (0) não muda a assinatura de antes


VISTO = ESTADO.with_name("visto.txt")
BASE = ESTADO.with_name("base.txt")       # o circuito como o Gecko o tem logo depois de abrir/salvar/novo (a referência do "não salvo")
trava_base = threading.RLock()            # o circuito lido e a referência com que ele é comparado são do mesmo instante, também quando
                                          # uma rodada começa ou termina no meio da pergunta. Só pede a do motor por dentro, nunca o
                                          # contrário: o que roda dentro de um MOTOR.cmd (confere_gecko) não a pede


def marca_base():
    """Depois de abrir, salvar ou começar um novo: o estado atual do Gecko (o último estado()) é a referência do "não salvo".
    Compara-se com ele, e não com o texto do arquivo: o Gecko normaliza campos ao carregar (ex.: a fonte U criada pela
    interface remota tem lowerLimit 4.9E-324, que vira −1.79E308 ao reabrir) e o arquivo recém-aberto parecia mudado."""
    editor["base"] = hash_assinatura(editor["assinatura"]); editor["iguais"] = set()
    reabriu()
    try:
        BASE.write_text(editor["base"])
    except OSError:
        pass


def reabriu():
    """Há de novo um circuito inteiro no Gecko (aberto, novo, desfeito): o Salvar volta a valer (base_depois_da_rodada)."""
    if editor.pop("nao_reabriu", None):
        rodada.pop("nao_reabriu", None)


def confere_reabriu():
    """Antes de gravar num arquivo de quem usa: depois de uma rodada que não reabriu o circuito, a folha do Gecko está vazia."""
    if editor.get("nao_reabriu"):
        raise ErroMotor(lingua.tr("rodada.nao_reabriu", copia=editor["nao_reabriu"]), codigo="nao_reabriu")


def mesmo_circuito(antes, depois):
    """As mesmas peças (ativas ou não), fios e nomes nos bornes (os outros campos o Gecko pode normalizar ao reabrir)?"""
    def resumo(a):
        els, fios, globais = a[:3]
        return [(f, n, [x for x in b if isinstance(x, str) and x.startswith(("labelAnfangsKnoten[]", "labelEndKnoten[]", "enabledShorted "))]) for f, n, b in els], fios, globais
    return resumo(antes) == resumo(depois)


def tempos_da_rodada(copia, depois):
    """O arquivo da cópia do começo com o Δt e o tempo final que a rodada deixou no Gecko: o arquivo salvo guarda os da última
    rodada, e a página os usa ao abrir (usaSimulacaoDoArquivo). None: o circuito usa um arquivo de dados externo; o Gecko o
    procura a partir da pasta do circuito aberto, e reaberto de outra pasta podia perdê-lo, ou achar outro."""
    gz = Path(copia).read_bytes()[:2] == b"\x1f\x8b"     # comprimido, se estava: o Gecko não abre como texto o que ele grava assim
    t, d = ((descomprime(b) if (b := Path(a).read_bytes())[:2] == b"\x1f\x8b" else b).decode("latin-1") for a in (copia, depois))   # (latin-1: byte a byte)
    if "<GeckoFile>" in t and re.search(r"\nisExternal 1\b", t):
        return None
    for chave in ("tDURATION", "dt"):
        linha = re.search(rf"\n{chave} [^\n]*", d)
        if linha:
            t = re.sub(rf"\n{chave} [^\n]*", lambda _, l=linha.group(0): l, t, count=1)
    return gzip.compress(t.encode("latin-1")) if gz else t.encode("latin-1")


def base_depois_da_rodada(copia, mexidas):
    """O fim da rodada devolve o circuito como estava no começo dela. Ao simular, o Gecko escreve em cada borne e em cada fio o
    nome do nó, e nomes iguais ligam: cortado o fio, as peças continuavam ligadas sem nada à vista, e um resistor posto no
    lugar dele ficava em curto (corrente zero). E toda simulação acendia o "não salvo". copia: o .ipes que a rodada gravou
    antes do INIT; mexidas: o MOTOR.mexidas de antes dela. Uma edição que passou pelo ocupado() um instante antes do ▶ e
    chegou ao Gecko depois da cópia não se perde: o circuito e a referência ficam como estão, e na dúvida vem a pergunta.
    Se o Gecko não reabre o de antes, volta o que ele tinha no fim da rodada; se nem esse, a folha dele está vazia: o Salvar
    é recusado (confere_reabriu) até haver outro circuito aberto, e a página diz onde está a cópia."""
    tmp, volta, voltou = (ESTADO.with_name(n) for n in ("depois_da_rodada.ipes", "antes_da_rodada.ipes", "reaberto_da_rodada.ipes"))
    with trava_base:
        try:
            arquivos.apaga(tmp)
            MOTOR.cmd(f"SAVEAS {tmp}")
            if MOTOR.mexidas != mexidas:
                return
            antes, no_fim = assinatura(monta(copia)), assinatura(monta(tmp))
            arquivo = tempos_da_rodada(copia, tmp) if antes != no_fim else None
            if arquivo is None:
                return
            with MOTOR.trava:                            # nenhuma edição entre a conferência e a reabertura
                if MOTOR.mexidas != mexidas:
                    return
                volta.write_bytes(arquivo)               # (fora da pasta da rodada, como os outros passos do editor)
                depois = None
                for arq, certo in ((volta, antes), (volta, antes), (tmp, no_fim)):
                    try:
                        abre(arq)
                        arquivos.apaga(voltou)
                        MOTOR.cmd(f"SAVEAS {voltou}")
                        depois = assinatura(monta(voltou))
                        if mesmo_circuito(certo, depois):
                            break
                        erro = "outro circuito"  # i18n-ok (log)
                    except Exception as e:               # também o arquivo que o Gecko gravou pela metade (EOFError)
                        erro = e
                        if getattr(e, "sem_resposta", False):    # cada pedido a mais levaria dois minutos
                            depois = None
                            break
                    depois = None
                    print(f"{time.strftime('%H:%M:%S')} depois da rodada, {arq.name} não reabriu: {erro}", flush=True)  # i18n-ok (log)
                if depois is None:
                    GECKO_COPIAS.mkdir(parents=True, exist_ok=True)
                    guardada = GECKO_COPIAS / f"{Path(editor['aberto']).stem if editor.get('aberto') else 'novo'}_{_hora()}.ipes"
                    shutil.copyfile(volta, guardada)
                    editor["nao_reabriu"] = str(guardada)
                    if rodada.get("estado") == "preparando":     # recusada no INIT: a página diz na próxima resposta do editor
                        editor["gecko_novo"] = [("rodada.nao_reabriu", {"copia": str(guardada)})]
                    else:
                        rodada["nao_reabriu"] = lingua.tr("rodada.nao_reabriu", copia=guardada)
                        rodada.setdefault("avisos", []).append(rodada["nao_reabriu"])
                    return
            if antes == depois:
                return
            # o Gecko normaliza campos ao reabrir (marca_base): o circuito reaberto é o mesmo, e passa a ser a referência.
            # a igualdade exata, e não o bate_com: ele aceita a assinatura sem o método de integração, e um método trocado no
            # ⚙ e ainda não salvo passava por salvo
            h0, h = hash_assinatura(antes), hash_assinatura(depois)
            iguais = editor.get("iguais") or set()       # os estados iguais à referência a menos dos nomes: o desfazer volta a um deles
            if base_conhecida() == h0 or h0 in iguais:
                editor["base"], editor["iguais"] = h, iguais | {h0}
                BASE.write_text(h)
            visto = editor["assinatura"] == antes if editor.get("assinatura") is not None else VISTO.exists() and VISTO.read_text().strip() == h0
            if visto:
                editor["assinatura"] = depois
                VISTO.write_text(h)
        except Exception as e:                           # nunca derruba o fim da rodada: no pior caso, a pergunta de antes
            print(f"{time.strftime('%H:%M:%S')} base depois da rodada: {e}", flush=True)  # i18n-ok (log)
        finally:                                         # daqui ao "fim" (o .npz e o resumo ainda sendo gravados) vale o Gecko, já com
            controle_rodada["copia"] = None              # os valores de volta: a cópia, sem os nomes, diferia da referência nova


def copia_da_rodada(copia):
    """A cópia do começo da rodada passa a responder pelo circuito (situacao_gecko). Antes do INIT, que escreve os nomes: uma
    pergunta que já estava lendo o Gecko termina primeiro. None: volta a responder o Gecko (ele é outro, ou não responde)."""
    with trava_base:
        controle_rodada["copia"] = copia


def base_conhecida():
    if editor.get("base"):
        return editor["base"]
    try:
        return BASE.read_text().strip() or None
    except OSError:
        return None


def hash_assinatura(a):
    import hashlib
    return hashlib.sha1(repr(a).encode()).hexdigest()


def bate_com(agora, h, solver_arquivo=None):
    """A assinatura agora tem o hash h? Também no formato de antes do método de integração (três partes): um BASE ou VISTO
    gravado por uma versão anterior, com um circuito salvo em trapézio ou Gear e o Gecko ainda aberto na atualização. O de
    antes vale só se o método do Gecko for o do arquivo (solver_arquivo; None: não conferir) — senão a troca é mudança."""
    if hash_assinatura(agora) == h:
        return True
    return len(agora) == 4 and hash_assinatura(agora[:3]) == h and solver_arquivo in (None, agora[3])


def ja_visto(agora):
    """O editor já viu este estado do Gecko? (na memória; depois de reiniciar o servidor, pelo arquivo VISTO)"""
    if editor.get("assinatura") is not None:
        return editor["assinatura"] == agora
    try:
        return bate_com(agora, VISTO.read_text().strip())
    except OSError:
        return False


def salva_conferencia():
    """O que está no Gecko agora, num arquivo (conferencia.ipes) para comparar; se o Gecko não conseguiu gravar (ele abre
    uma janela de aviso e deixa o arquivo vazio ou nem o cria), um erro que a tela mostra, em vez de derrubar o pedido."""
    tmp = ESTADO.with_name("conferencia.ipes")
    arquivos.apaga(tmp)   # no Windows, o arquivo ainda aberto (o Gecko, outra conferência) fazia o apagar falhar e o pedido quebrar
    MOTOR.cmd(f"SAVEAS {tmp}")
    if not tmp.is_file() or tmp.stat().st_size < 200:
        raise ErroMotor(lingua.tr("editor.gecko_nao_gravou_conferencia", arq=tmp))
    return tmp


def mudou_fora():
    """True se o Gecko do MaiSim tem algo que o editor não viu: compara com o último estado visto; sem estado visto (o servidor
    reiniciou), com o arquivo aberto, no disco — o "*" do título não serve (a interface remota deixa o "*" mesmo depois de
    salvar, e o aviso saía falso a cada reinício). Sem arquivo, o "*" é o que sobra."""
    agora = assinatura(monta(salva_conferencia()))
    if editor.get("assinatura") is not None or VISTO.exists():
        return not ja_visto(agora)
    arq = (RAIZ / editor["aberto"]) if editor.get("aberto") else None
    if arq is not None and arq.is_file():
        return agora != assinatura(monta(arq))
    return gecko_alterado()


class ErroConflito(ErroMotor):
    """Mudança no Gecko que o editor não viu: a tela pergunta o que fazer (com os dados para montar as opções)."""
    def __init__(self, msg, **extra):
        super().__init__(msg, **extra)


class Aviso(str):
    """Um aviso (texto, como os outros) com um código: o que a página confere, nunca o texto (que muda com o idioma)."""
    def __new__(cls, texto, codigo=None):
        o = str.__new__(cls, texto)
        o.codigo = codigo
        return o


def com_codigo(avisos, codigo):
    """Os avisos da lista com o código dado (a página separa por eles, sem procurar frase)."""
    return [str(a) for a in avisos if getattr(a, "codigo", None) == codigo]


def situacao_gecko():
    """O que não está salvo, em relação ao arquivo aberto: o circuito (o Gecko difere do arquivo no disco; sem arquivo, tem
    algum elemento), o controle de trabalho (difere do <nome>.controle.json; sem arquivo, está em uso) e as cores dos canais
    (diferem do <nome>.cores.json; sem arquivo, alguma escolhida). E se o editor já viu o circuito como está (visto).
    Com uma rodada andando, o Gecko tem os valores dela (os CONST que ela escreve, os nomes dos nós): vale a cópia do começo
    (o circuito não muda durante a rodada)."""
    with trava_base:
        copia = controle_rodada["copia"] if rodada.get("estado") in RODANDO else None
        r = monta(copia if copia and copia.is_file() else salva_conferencia())
        agora = assinatura(r)
        base, visto, iguais = base_conhecida(), ja_visto(agora), editor.get("iguais") or ()
    arq = (RAIZ / editor["aberto"]) if editor.get("aberto") else None
    if arq is not None and arq.is_file():
        circuito = (hash_assinatura(agora) not in iguais and not bate_com(agora, base, solver_do_texto(_texto(arq)[0]) or 0)) if base else (agora != assinatura(monta(arq)))
        # o mesmo que a abertura carrega, em qualquer idioma (aberto em pt e conferido em en, ou o contrário, não é mudança)
        atual = canon_controle(le_controle())
        controle = True
        for l in lingua.LINGUAS:
            with lingua.com(l):
                controle = controle and atual != canon_controle(controle_do_arquivo(arq))
        a = le_aparencia()
        cores = a != aparencia_do_arquivo(arq)
    else:
        circuito = any(fl["elementos"] for fl in r["folhas"].values())
        a = le_aparencia()
        controle, cores = controle_em_uso(le_controle()), bool(a["cores"] or a["pontas"] or a["fora_scope"] or a["fora_controle"])
    itens = [lingua.tr(n) for n, v in (("editor.item_circuito", circuito), ("editor.item_controle", controle),
                                         ("editor.item_aparencia", cores)) if v]
    return {"pendente": bool(itens), "circuito": circuito, "controle": controle, "cores": cores, "itens": itens, "visto": visto}


def salva_aberto():
    """Grava o que está no Gecko (e o controle e as cores) no arquivo aberto — só arquivo da pasta do MaiSim."""
    if not aberto_salvavel():
        raise ErroMotor(lingua.tr("editor.aberto_fora_da_pasta"))
    confere_reabriu()
    dest = RAIZ / editor["aberto"]
    MOTOR.cmd(f"SAVEAS {dest}")
    salva_controle_junto(dest)
    salva_aparencia_junto(dest)
    estado()
    marca_base()
    nuvem_salvou(dest)


def nome_aberto():
    return Path(editor["aberto"]).name if editor.get("aberto") else lingua.tr("editor.circuito_novo_sem_arquivo")


def lista_itens(itens):
    return itens[0] if len(itens) == 1 else lingua.tr("editor.lista_e", antes=", ".join(itens[:-1]), ultimo=itens[-1])


def aberto_salvavel():
    """O arquivo aberto pode ser regravado pelo MaiSim? (só os da pasta do MaiSim: os modelos originais nunca)"""
    if not editor.get("aberto"):
        return False
    try:
        arq = (RAIZ / editor["aberto"]).resolve()
        if arq.parent == SALVOS.resolve():
            return True
    except OSError:
        return False
    c = compartilhado_aberto()                       # um compartilhado com Pode editar: salva no lugar (e vai ao dono)
    return bool(c and c["papel"] == "editar")


def compartilhado_aberto():
    """{id, nome, dono, papel, marca, pasta} do circuito aberto no editor, se ele é um compartilhado com esta conta."""
    if not editor.get("aberto") or globals().get("COMP") is None:
        return None
    arq = RAIZ / editor["aberto"]
    c = COMP.info(arq)
    return dict(c, pasta=arq.resolve().parent) if c else None


def gecko_alterado():
    """True se o modelo aberto no Gecko do MaiSim tem alteração não salva (título com "*")."""
    try:
        r = subprocess.run(["xwininfo", "-root", "-tree"], env=dict(os.environ, DISPLAY=TELA), capture_output=True, text=True, timeout=5)
        return bool(re.search(r"\.ipes\*", r.stdout))
    except (OSError, subprocess.SubprocessError):
        return False


# ---------------------------------------------------------------- o Gecko não pode ficar esperando um OK que ninguém vê
# (Marcelo, 19/10: colou a perna do MMC abaixo da beira da folha principal, de 160 × 100, e o MaiSim travou). Ao abrir um arquivo,
# o Gecko confere se tudo da folha principal cabe no tamanho gravado (worksheetSizeX/Y, no fim do arquivo); se não cabe, abre
# uma janela de erro e espera o OK — na tela escondida do Gecko do MaiSim. O pedido fica parado, e o MaiSim inteiro com ele; e,
# como o tamanho não muda, todo reabrir seguinte (mover em grupo, apagar, desfazer, colar) cai na mesma janela.
# Duas camadas: (1) abre(): antes de qualquer reabrir, a folha principal cresce para caber tudo (com folga); (2) a vigia do
# motor: se um pedido demora, ela olha a tela do Gecko e fecha com OK uma janela de erro (a foto fica em janelas_gecko/), e
# a página diz o que houve, em vez de travar.
FOLGA_FOLHA = 6                                      # quadrados além do componente mais longe (o Gecko conta o desenho todo)


def cabe_na_folha(t, arq):
    """O texto do arquivo com a folha principal grande o bastante para tudo o que está nela (o mesmo texto, se já cabe)."""
    m = None
    for m in re.finditer(r"\nworksheetSizeX (\d+)[ \t]*\nworksheetSizeY (\d+)", t):
        pass
    if m is None or m.start() < t.rfind("<\\Element"):    # o do fim do arquivo (o da folha principal), não o de um SM
        return t
    try:
        f0 = monta(arq)["folhas"].get("0") or {"elementos": [], "fios": []}
    except Exception:                                # não deu para ler: abre como está (a vigia cuida, se o Gecko reclamar)
        return t
    xs, ys = [0], [0]
    for e in f0["elementos"]:
        bx, by = (e.get("tamanho") or [0, 0]) if e["tipo"] == "SUBCIRCUIT" else (0, 0)
        xs.append(e["x"] + bx)
        ys.append(e["y"] + by)
    for w in f0["fios"]:
        xs += [q[0] for q in w["pts"]]
        ys += [q[1] for q in w["pts"]]
    sx, sy = int(m.group(1)), int(m.group(2))
    nx, ny = max(xs) + FOLGA_FOLHA, max(ys) + FOLGA_FOLHA
    if nx <= sx and ny <= sy:
        return t
    nx, ny = max(sx, -(-nx // 10) * 10), max(sy, -(-ny // 10) * 10)
    return t[:m.start()] + f"\nworksheetSizeX {nx}\nworksheetSizeY {ny}" + t[m.end():]


def abre(arq):
    """O Gecko reabre um arquivo (o editado aqui, um passo do desfazer, um modelo), com a folha principal grande o bastante:
    se o arquivo precisa crescer, abre uma cópia ajustada (o modelo do Marcelo em disco não muda)."""
    arq = Path(arq)
    t, gz = _texto(arq)
    t2 = cabe_na_folha(t, arq)
    if t2 is not t:
        arq = ESTADO.with_name("ajustado.ipes")
        arq.write_bytes(gzip.compress(t2.encode()) if gz else t2.encode())
    MOTOR.cmd(f"OPEN {arq}")


DIALOGOS = Path(os.environ.get("MAISIM_GECKO_DIALOGOS") or Path(os.environ["MAISIM_CACHE"]) / "gecko" / "dialogos.txt")


def dialogos_gecko():
    """Os diálogos que a vigia do próprio Gecko fechou (patch 0003: com -Dmaisim.dialogos, ele anota "título TAB texto" por
    linha e aperta o botão padrão; no Windows e no Linux, sem X11): lidos e apagados."""
    lido = DIALOGOS.with_suffix(".lido")
    try:
        os.replace(DIALOGOS, lido)
        linhas = lido.read_text(encoding="utf-8", errors="replace").splitlines()
        lido.unlink()
    except OSError:
        return []
    out = []
    for l in linhas:
        tit, _, txt = l.partition("\t")
        out.append(f"{tit}: {txt[:200]}" if txt else tit)
        print(f"{time.strftime('%H:%M:%S')} diálogo do Gecko fechado pela vigia dele: {out[-1]}", flush=True)  # i18n-ok (log)
    return out


def vigia_gecko():
    """Chamada pelo motor quando um pedido demora: fecha as janelas de erro do Gecko (a foto fica para depois); sem X11 (o
    Windows), só o que a vigia do próprio Gecko fechou (dialogos_gecko)."""
    if os.name == "nt":
        return dialogos_gecko()
    fechadas = janelas_gecko.fecha(TELA, ESTADO.parent / "janelas_gecko")
    for tit, foto in fechadas:
        print(f"{time.strftime('%H:%M:%S')} janela de erro do Gecko fechada com OK: {tit} (foto: {foto})", flush=True)  # i18n-ok (log)
    return [tit for tit, _ in fechadas]


MOTOR.vigia = vigia_gecko


def aviso_janelas(gecko_novo=False):
    """O que a vigia fechou durante o pedido, para a página dizer (e zera); com gecko_novo (uma resposta do editor que a página
    mostra), também o Gecko novo que o servidor refez (confere_gecko) — as outras rotas o deixam para a próxima."""
    js, MOTOR.janelas = MOTOR.janelas + dialogos_gecko(), []
    partes = [lingua.tr(k, **a) for k, a in (editor.pop("gecko_novo", None) or [] if gecko_novo else [])]
    if js:
        partes.append(lingua.tr("editor.janelas_gecko_fechadas", n=len(js), titulos=", ".join(sorted(set(js)))))
    return "; ".join(partes)


def estado():
    """O que está aberto no Gecko agora: ele salva em ESTADO e o ipes.py lê (o Gecko é a fonte da verdade)."""
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    r = poe_curtos(monta(ESTADO))
    r["desfazer"] = {"n": min(len(pilha), DESFAZER_N), "ultimo": pilha[-1][1] if pilha else ""}   # a pilha é aparada depois
    editor["ultimo"] = r
    editor["assinatura"] = assinatura(r)
    try:                                             # o que o editor viu, também em disco: depois de reiniciar o servidor, abrir
        VISTO.write_text(hash_assinatura(editor["assinatura"]))   # o mesmo modelo não pergunta à toa
    except OSError:
        pass
    r["arq"] = editor["aberto"] or lingua.tr("editor.arq_sem_nome")   # entre parênteses: a página reconhece pelo "(" do começo
    r["chave_layout"] = chave_layout()
    aberto = (RAIZ / editor["aberto"]).resolve() if editor["aberto"] else None       # arquivo do MaiSim? (Salvar grava por cima)
    pasta = next((k for k, d in (("circuitos", SALVOS), ("subcircuitos", LIB)) if aberto and aberto.parent == d.resolve()), None)
    r["dono"] = {"pasta": pasta, "nome": aberto.stem} if pasta else None
    c = compartilhado_aberto() if aberto else None   # compartilhado com você: de quem é e o que você pode
    r["compartilhado"] = {k: c[k] for k in ("id", "dono", "papel", "marca")} if c else None
    if c and c["papel"] == "editar":                 # Pode editar: o Salvar grava no lugar
        r["dono"] = {"pasta": "compartilhado", "nome": aberto.stem}
    r["editor"] = True
    r["fechado"] = editor.get("fechado", False)
    r["cores"] = cores_efetivas(r)                   # {canal: cor} (escolhida ou padrão)
    r["cores_escolhidas"] = le_cores()
    r["pontas"] = le_pontas()                        # {canal: {"+": componente, "-": componente}}
    ap = le_aparencia()                              # para onde vai o sinal de cada componente (identificadores):
    r["fora"] = ap["fora"]                           # fora do scope e do controle,
    r["fora_scope"], r["fora_controle"] = ap["fora_scope"], ap["fora_controle"]   # fora de um deles
    r["canais"] = dict(sinais_da_rodada(r))          # {componente (ou SM#componente): canal}: o nome que a rodada usa (com o "_" de desempate)
    r["canais_saidas"] = canais_por_saida(r, ap)     # {bloco: [canal de cada saída]}: os de várias saídas (bloco@saída em canais)
    r["nos_medidos"] = nos_medidos(r)                # {folha: {rótulo: [{nome, x, y}]}}
    r["cursores"] = cursores(r)                      # {folha: {potenciômetro: onde o W está ligado}}
    return r


# ---------------------------------------------------------------- desfazer (Ctrl+Z): antes de cada mudança, o Gecko salva o
# estado de agora; desfazer = ele reabre esse arquivo. Até DESFAZER_N passos; abrir outro modelo zera a pilha.
DESFAZER_N = 20
pilha = []                                   # (arquivo com o estado de antes, descrição da mudança); a mais recente no fim


def guarda(descr):
    pasta = ESTADO.parent / "desfazer"
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / f"{time.time_ns()}.ipes"
    MOTOR.cmd(f"SAVEAS {arq}")
    pilha.append((arq, str(descr)[:200]))


def apara():
    """Até DESFAZER_N passos (só depois que a mudança vale: uma que falha sem mexer não leva o passo mais antigo)."""
    while len(pilha) > DESFAZER_N:
        pilha.pop(0)[0].unlink(missing_ok=True)


def esquece(tudo=False):
    if tudo:                                         # outro circuito (ou outro Gecko): o fio cortado era do de antes
        editor["cortes"] = editor["cortes_antes"] = None
    while pilha:
        pilha.pop()[0].unlink(missing_ok=True)
        if not tudo:
            break


trava_edicao = threading.RLock()              # uma edição por vez, inteira (abrir e salvar também): quase todas salvam, mudam o
                                              # texto e reabrem, e a que chegasse no meio (o R apertado duas vezes depressa) sumiria sem aviso


def com_desfazer(f, descr, manter_se_falhar=False):
    """A mudança f com o estado de antes guardado; se ela falhar sem mexer no circuito, a pilha volta como estava."""
    def g():
        with trava_edicao:
            editor["cortes_antes"], editor["cortes"] = editor.get("cortes"), None   # o corte de um fio vale só para a mudança seguinte
            guarda(descr)
            try:
                r = f()
            except Exception as e:
                if not manter_se_falhar and not getattr(e, "mexeu", False):
                    esquece()
                    editor["cortes"] = editor.get("cortes_antes")   # recusada sem mexer: a mudança seguinte ainda é a próxima
                apara()
                raise
            apara()
            return r
    return g


# ---------------------------------------------------------------- um Gecko novo (24/10: o Gecko foi parado e o MaiSim
# reiniciado; o servidor voltou com o arquivo do Marcelo no editor, mas o Gecko novo tinha o modelo da partida — o editor
# mostrava outro circuito com o nome do arquivo, "sem salvar", e Salvar gravaria o modelo da partida por cima dele). O Gecko
# costuma sobreviver a reiniciar o servidor; quando ele é outro (caiu, para.sh, reboot, atualização), o servidor o põe como
# o editor o tinha: reabre o arquivo aberto (do disco; nunca grava nele) ou deixa a folha vazia (circuito novo, fechado).
# Nada se perde em silêncio: o que o Gecko novo tinha e a última cópia do que não estava salvo no de antes (ESTADO) ficam em
# GECKO_COPIAS, e a página avisa. Quando: na 1ª conexão com cada motor (o sobe.sh sobe um motor novo com cada Gecko), antes do
# pedido que a abriu, e na partida do servidor assim que o motor responder (o maisim.sh sobe o Gecko junto: até ~1 min). O
# pedido que encontrou o Gecko novo não segue (salvar gravaria o arquivo reaberto, ou a folha vazia, por cima de outro;
# uma edição cairia no circuito reaberto): recusado com o código "gecko_novo", e a página relê o estado. Leituras (GET, a
# conferência da partida) seguem: já leem o Gecko refeito.
GECKO_VISTO = ESTADO.with_name("gecko_visto.txt")     # o processo do Gecko que o editor conhece (boot, pid e partida)
GECKO_COPIAS = ESTADO.with_name("gecko_reiniciado")   # o que um Gecko novo tinha e o que não estava salvo num que saiu
GECKO_COPIAS_N = 40                                   # as mais novas ficam
GECKO_TENTATIVAS = 3                                  # refazer falhou: tenta de novo nos próximos pedidos, até aqui
GECKO_FOLGA = 30                                      # sem registro: só é novo o Gecko que subiu bem depois da última leitura (s)
gecko = {"vez": 0, "falhas": 0, "sem_ss": False}      # vez: quantos Geckos novos (uma rodada no meio de uma troca não devolve CONST)
pedido_leitura = threading.local()                    # .sim: o pedido desta thread só lê (GET, a conferência da partida)


def pid_do_gecko():
    """O pid do Gecko: o processo que escuta na porta dele (ss) ou, onde não há ss (a base Linux do app do Android, que também não
    deixa um app ver as portas), o que o lançador subiu (lancador.json), se ainda é ele pela linha de comando."""
    porta = os.environ["MAISIM_PORTA_GECKO"]
    try:
        r = subprocess.run(["ss", "-ltnpH", f"sport = :{porta}"], capture_output=True, text=True, timeout=5)
        m = re.search(r"pid=(\d+)", r.stdout)
        if m:
            return int(m.group(1))
    except (OSError, subprocess.SubprocessError):
        pass
    pid = int(json.loads((Path(os.environ["MAISIM_CACHE"]) / "lancador.json").read_text())["processos"]["gecko"])
    linha = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
    if "-jar" not in linha or linha[-3:-1] != ["-p", porta]:
        raise ValueError(pid)                          # o número já é de outro processo
    return pid


def processo_gecko():
    """O processo que escuta na porta do Gecko: ("boot pid partida", há quantos segundos subiu), ou None. A partida (de
    /proc) distingue um Gecko novo que pegou o mesmo pid; o boot, um reboot. A idade é do relógio do boot (o do /proc/uptime, que
    o Android não deixa ler), que não pula quando o WSL acerta o relógio da parede (o btime pula)."""
    if os.name == "nt":
        return processo_gecko_windows()
    try:
        pid = pid_do_gecko()
        partida = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])   # o 22º campo: tiques desde o boot
        try:
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        except OSError:                                  # (um Android que não deixa: o pid e a partida já distinguem)
            boot = "-"
        idade = time.clock_gettime(time.CLOCK_BOOTTIME) - partida / os.sysconf("SC_CLK_TCK")
        return f"{boot} {pid} {partida}", idade
    except (OSError, KeyError, AttributeError, ValueError, IndexError, subprocess.SubprocessError) as e:
        if not gecko["sem_ss"]:
            gecko["sem_ss"] = True
            print(f"{time.strftime('%H:%M:%S')} Gecko novo: não sei qual processo é o Gecko ({e}); sem a conferência", flush=True)  # i18n-ok (log)
        return None


def processo_gecko_windows():
    """O mesmo no Windows: o pid pela porta (netstat -ano) e a hora em que o processo começou (GetProcessTimes), que
    distingue um Gecko novo com o mesmo pid; a idade, pelo relógio do sistema."""
    try:
        import ctypes
        from ctypes import wintypes
        porta = os.environ["MAISIM_PORTA_GECKO"]
        r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=10,
                           encoding="oem", errors="replace")   # o netstat em português ("Conexões") vem no código do console
        pid = next(int(c[-1]) for c in (l.split() for l in r.stdout.splitlines())
                   if len(c) >= 5 and c[-2].upper() == "LISTENING" and c[1].endswith(f":{porta}"))
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
        cria, x1, x2, x3 = (wintypes.FILETIME() for _ in range(4))
        ok = ctypes.windll.kernel32.GetProcessTimes(h, ctypes.byref(cria), ctypes.byref(x1), ctypes.byref(x2), ctypes.byref(x3))
        ctypes.windll.kernel32.CloseHandle(h)
        if not ok:
            raise OSError("GetProcessTimes")
        partida = (cria.dwHighDateTime << 32) | cria.dwLowDateTime                # centésimos de µs desde 1601
        idade = time.time() - (partida / 1e7 - 11644473600)
        return f"win {pid} {partida}", idade
    except (OSError, KeyError, StopIteration, ValueError, subprocess.SubprocessError) as e:
        if not gecko["sem_ss"]:
            gecko["sem_ss"] = True
            print(f"{time.strftime('%H:%M:%S')} Gecko novo: não sei qual processo é o Gecko ({e}); sem a conferência", flush=True)  # i18n-ok (log)
        return None


def _hora():
    """Para o nome das cópias: até o milésimo (duas no mesmo segundo não se sobrescrevem)."""
    t = time.time()
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(t)) + f"-{int(t * 1000) % 1000:03d}"


def _copia_gecko(nome):
    """O que o Gecko tem agora, numa cópia em GECKO_COPIAS (as mais antigas além de GECKO_COPIAS_N saem)."""
    GECKO_COPIAS.mkdir(parents=True, exist_ok=True)
    arq = GECKO_COPIAS / f"{nome}_{_hora()}.ipes"
    MOTOR.cmd(f"SAVEAS {arq}")
    for velho in sorted(GECKO_COPIAS.glob("*.ipes"), key=lambda f: f.stat().st_mtime)[:-GECKO_COPIAS_N]:
        velho.unlink(missing_ok=True)
    return arq


def _parece_novo(idade):
    """Sem registro (a 1ª partida com esta conferência): é outro Gecko se subiu bem depois da última leitura do editor (o mesmo
    só é lido segundos depois de subir: o motor sobe depois dele) E tem outra coisa que o editor viu por último. Na dúvida,
    não: um Gecko tomado por novo reabriria o arquivo por cima do que só ele tinha (ficaria numa cópia, mas a troca assusta)."""
    if not ESTADO.is_file() or time.time() - ESTADO.stat().st_mtime < idade + GECKO_FOLGA:
        return False
    try:
        return VISTO.read_text().strip() != hash_assinatura(assinatura(monta(salva_conferencia())))
    except (OSError, ErroMotor, ValueError):
        return False


def _registra_gecko(ident):
    try:
        GECKO_VISTO.write_text(ident)
    except OSError:
        pass


def confere_gecko():
    """Chamada pelo motor na 1ª conexão com cada motor (e de novo enquanto refazer falha): se o Gecko não é o que o editor
    conhece, põe nele o que o editor tem; o pedido que o encontrou é recusado (ErroMotor "gecko_novo"), menos as leituras."""
    p = processo_gecko()
    if p is None:                                    # sem o ss ou sem o /proc: como antes
        MOTOR.conferir = False
        return
    ident, idade = p
    try:
        conhecido = GECKO_VISTO.read_text().strip() or None
    except OSError:
        conhecido = None
    if conhecido == ident or (conhecido is None and not _parece_novo(idade)):
        _registra_gecko(ident)
        MOTOR.conferir = False
        return
    try:
        aviso = refaz_gecko()
    except Exception as e:                           # tenta de novo no próximo pedido; depois de GECKO_TENTATIVAS, desiste
        gecko["falhas"] += 1
        print(f"{time.strftime('%H:%M:%S')} Gecko novo: não consegui refazer o editor nele ({e}), tentativa {gecko['falhas']}", flush=True)  # i18n-ok (log)
        if gecko["falhas"] < GECKO_TENTATIVAS:
            raise ErroMotor(lingua.tr("editor.gecko_novo_falhou", erro=e), codigo="gecko_novo")
        gecko["falhas"] = 0
        _registra_gecko(ident)
        MOTOR.conferir = False
        if editor.get("aberto"):                     # o editor deixa de dizer que é o arquivo (Salvar pede um nome)
            marca_aberto(None)
        raise ErroMotor(lingua.tr("editor.gecko_novo_desistiu", erro=e), codigo="gecko_novo")
    gecko["falhas"] = 0
    _registra_gecko(ident)
    MOTOR.conferir = False
    print(f"{time.strftime('%H:%M:%S')} Gecko novo ({ident}): o editor refeito nele ({aviso})", flush=True)  # i18n-ok (log)
    if aviso and not getattr(pedido_leitura, "sim", False):
        editor.pop("gecko_novo", None)               # a mensagem vai no erro
        raise ErroMotor(lingua.tr("editor.gecko_novo_pedido", aviso="; ".join(lingua.tr(k, **a) for k, a in aviso)),
                        codigo="gecko_novo")


def refaz_gecko():
    """O Gecko novo com o que o editor tem: o arquivo aberto, do disco, ou a folha vazia (circuito novo, fechado). Devolve os
    avisos para a página (vazio: fechado, nada a dizer; None: nada mudou)."""
    visto = hash_assinatura(editor["assinatura"]) if editor.get("assinatura") is not None else None
    if visto is None:
        try:
            visto = VISTO.read_text().strip() or None
        except OSError:
            pass
    base = base_conhecida()
    arq = (RAIZ / editor["aberto"]) if editor.get("aberto") else None
    if arq is None and base is None and not editor.get("fechado"):
        return None                                  # o editor nunca abriu nem começou um circuito: o Gecko fica com o dele
    gecko["vez"] += 1
    DEVOLVER.unlink(missing_ok=True)                 # os CONST de uma rodada eram do Gecko de antes (não vão para o arquivo reaberto)
    DEVOLVER_ANTES.unlink(missing_ok=True)
    copia = None
    if visto and base and visto != base and ESTADO.is_file():   # havia o que não estava salvo: a última cópia vista fica
        GECKO_COPIAS.mkdir(parents=True, exist_ok=True)
        copia = GECKO_COPIAS / f"{arq.stem if arq else 'novo'}_{_hora()}.ipes"
        shutil.copy2(ESTADO, copia)
    try:                                             # o que o Gecko novo tinha (um modelo da partida, algo feito na tela dele)
        do_novo = _copia_gecko("gecko_novo")
    except (ErroMotor, OSError) as e:                # sem a cópia, nada é refeito: o que o Gecko novo tem é a única cópia
        print(f"{time.strftime('%H:%M:%S')} Gecko novo: não consegui guardar o que ele tinha ({e}); não refaço", flush=True)  # i18n-ok (log)
        raise                                        # conta como falha (o pedido é recusado, a próxima conexão tenta de novo)
    reaberto = arq is not None and arq.is_file()
    if reaberto:
        abre(arq)
        aviso = [("editor.gecko_novo_reaberto", {"nome": arq.name})]
    else:
        MOTOR.cmd("CLEAR")
        if arq is not None:                          # o arquivo sumiu do disco: fica um circuito novo
            marca_aberto(None)
            aviso = [("editor.gecko_novo_sumiu", {"nome": arq.name})]
        else:
            aviso = [] if editor.get("fechado") else [("editor.gecko_novo_vazio", {})]
    esquece(tudo=True)                               # os passos do desfazer eram do Gecko de antes
    estado()
    marca_base()
    if gecko.get("partida") and copia is None and all(k in ("editor.gecko_novo_reaberto", "editor.gecko_novo_vazio") for k, _ in aviso):
        aviso = []                                   # a abertura do MaiSim: o Gecko é sempre novo e nada se perdeu — só no log
                                                     # (o arquivo que sumiu do disco continua avisado)
    if aviso:
        if copia is not None:
            aviso.append(("editor.gecko_novo_copia", {"copia": str(copia)}))
        if do_novo is not None:
            aviso.append(("editor.gecko_novo_tinha", {"copia": str(do_novo)}))
        editor["gecko_novo"] = aviso                 # a página diz na próxima resposta do editor (aviso_janelas)
    print(f"{time.strftime('%H:%M:%S')} Gecko novo: " + (f"reaberto {arq}" if reaberto else "folha vazia")  # i18n-ok (log)
          + (f"; o que ele tinha em {do_novo}" if do_novo else "") + (f"; o que não estava salvo em {copia}" if copia else ""), flush=True)  # i18n-ok (log)
    return aviso


MOTOR.ao_conectar = confere_gecko


def espera_gecko():
    """Partida do servidor: assim que o motor responder, a conferência do Gecko (sem esperar um pedido) e, depois dela, os CONST
    de uma rodada interrompida (antes, os dois corriam juntos: os CONST de antes caíam no arquivo recém-reaberto)."""
    pedido_leitura.sim = True
    gecko["partida"] = True                          # a 1ª conferência é a da abertura (o refaz_gecko não avisa se nada se perdeu)
    try:
        for _ in range(200):                         # ~10 min (o Gecko sobe junto com o servidor e leva até ~1 min)
            try:
                MOTOR.cmd("PING")
                break
            except ErroMotor:
                time.sleep(3)
        else:
            return
    finally:
        gecko["partida"] = False
    pedido_leitura.sim = False
    with trava_rodada:                               # nunca no meio de uma rodada que começou enquanto o Gecko subia
        recupera_rodada_interrompida()


def _texto(arq):
    b = Path(arq).read_bytes()
    return (descomprime(b).decode("utf-8", "replace") if b[:2] == b"\x1f\x8b" else b.decode("utf-8", "replace")), b[:2] == b"\x1f\x8b"


def blocos_elementos(t):
    """Cada bloco <Element…> do arquivo: (match, nome, uniqueObjectIdentifier, folha)."""
    for m in re.finditer(r"<Element(\w+)>\n(.*?)<\\Element\1>", t, re.S):
        d = dict(l.split(" ", 1) for l in m.group(2).split("\n") if " " in l)
        yield m, d.get("idStringDialog", "").strip(), d.get("uniqueObjectIdentifier", "").strip(), d.get("parentSheetIdentifier", "0").strip()


def acopla(nome, campos, ref=None, folhas=None, dominio="CONTROL", losscomp=None):
    """Medidor (VOLT/AMP/TEMP/FLOW), GATE ou Pv: o que ele mede, comanda ou aquece, na folha principal ou dentro de
    subcircuitos (folhas = "0" ou o identificador do subcircuito; vários de uma vez para os SMs iguais). A interface remota
    do Gecko não tem isso; o Gecko salva o estado, escrevemos o acoplamento no bloco (parameterString e, para corrente, a
    referência ao componente DA MESMA folha: os nomes se repetem de um SM para outro) e o Gecko reabre o arquivo: quem valida
    é ele. losscomp: no FLOW, que perda ele lê do Pv (total, conduction, switching; a linha losscomp do bloco)."""
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folhas = folhas_ok(folhas, t)
    blocos = list(blocos_elementos(t))
    partes, fim, feitas = [], 0, set()
    for m, n, uid, fo in blocos:
        if n != nome or fo not in folhas or fo in feitas or m.group(1) != dominio:
            continue
        b = re.sub(r"parameterString\[\] [^\n]*", "parameterString[] /" + "/".join(campos), m.group(0))
        if ref is not None:
            alvo = next((u for _, n2, u, f2 in blocos if n2 == ref and f2 == fo), None)
            if not alvo:
                raise ErroMotor(lingua.tr("editor.nao_achei_componente" if fo == "0" else "editor.nao_achei_componente_sub", ref=ref))
            b = re.sub(r"\ncoupledReferenceID\[\] [^\n]*", f"\ncoupledReferenceID[] {alvo} ", b)
            b = re.sub(r"\ncopyCoupledReferenceID\[\] [^\n]*", f"\ncopyCoupledReferenceID[] {alvo} ", b)
        if losscomp:                                    # o FLOW de antes do Gecko gravar o losscomp (ou um bloco sem ele): entra antes do fim
            b = re.sub(r"\nlosscomp [^\n]*", f"\nlosscomp {losscomp}", b) if "\nlosscomp " in b else \
                re.sub(r"(\n<\\ElementCONTROL>)", f"\nlosscomp {losscomp}\\1", b, count=1)
        partes += [t[fim:m.start()], b]
        fim = m.end()
        feitas.add(fo)
    faltam = [f for f in folhas if f not in feitas]
    if faltam:
        raise ErroMotor(lingua.tr("editor.nao_achei_na_principal", nome=nome) if faltam == ["0"] else
                        lingua.tr("editor.nao_achei_em_subs", nome=nome, n=len(faltam)))
    arq = ESTADO.with_name("acoplado.ipes")
    t2 = "".join(partes) + t[fim:]
    arq.write_bytes(gzip.compress(t2.encode()) if gz else t2.encode())
    abre(arq)
    r = estado()
    esperado = [c if c != "NIX_NIX_NIX" else "" for c in campos[:2]]
    for fo in folhas:
        e = next((x for x in r["folhas"].get(fo, {"elementos": []})["elementos"] if x["nome"] == nome), None)
        if e is None or [x or "" for x in e["mede"][:len(esperado)]] != esperado or (losscomp and e.get("losscomp") != losscomp):
            raise ErroMotor(lingua.tr("editor.gecko_recusou_acoplamento", nome=nome, ficou=e and e['mede']))
    return r


def grava_tf(nome, num, den, folhas=None):
    """A TF (ReglerTransferFunction): o numerador e o denominador, já validados (tf.valida). Eles não são parâmetros da
    interface remota (o setNumeratorPolynom dela não volta ao arquivo pelo motor): como no acopla(), o Gecko salva o estado,
    escrevemos as duas linhas (20 valores crescentes) e o polynomMode true no bloco — sem ele, o diálogo do Gecko refaria os
    polinômios a partir dos polos e zeros dele — e o Gecko reabre o arquivo: quem lê e confere é ele."""
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folhas = folhas_ok(folhas, t)
    partes, fim, feitas = [], 0, set()
    for m, n, uid, fo in blocos_elementos(t):
        if n != nome or fo not in folhas or fo in feitas or m.group(1) != "CONTROL":
            continue
        b = m.group(0)
        if "\nnominatorPolynom " not in b or "\ndenominatorPolynom " not in b:
            raise ErroMotor(lingua.tr("editor.tf_nao_e_tf", comp=repr(nome)))
        b = re.sub(r"\nnominatorPolynom [^\n]*", lambda _: "\nnominatorPolynom " + tf.linha(num), b)
        b = re.sub(r"\ndenominatorPolynom [^\n]*", lambda _: "\ndenominatorPolynom " + tf.linha(den), b)
        b = re.sub(r"\npolynomMode [^\n]*", "\npolynomMode true", b)
        partes += [t[fim:m.start()], b]
        fim = m.end()
        feitas.add(fo)
    faltam = [f for f in folhas if f not in feitas]
    if faltam:
        raise ErroMotor(lingua.tr("editor.nao_achei_na_principal", nome=nome) if faltam == ["0"] else
                        lingua.tr("editor.nao_achei_em_subs", nome=nome, n=len(faltam)))
    arq = ESTADO.with_name("tf.ipes")
    t2 = "".join(partes) + t[fim:]
    arq.write_bytes(gzip.compress(t2.encode()) if gz else t2.encode())
    abre(arq)
    r = estado()
    igual = lambda a, b: len(a) == len(b) and all(abs(x - y) <= 1e-12 * max(abs(x), abs(y), 1e-300) for x, y in zip(a, b))
    for fo in folhas:
        e = next((x for x in r["folhas"].get(fo, {"elementos": []})["elementos"] if x["nome"] == nome), None)
        h = (e or {}).get("tf") or {}
        if not (igual(h.get("num") or [], num) and igual(h.get("den") or [], den)):
            raise ErroMotor(lingua.tr("editor.gecko_recusou_tf", nome=nome))
    return r


# ---------------------------------------------------------------- fios
# A interface remota do Gecko cria fio sem tipo e sem rótulo (createConnector incompleto); então, como nos medidores, o
# Gecko salva o estado, escrevemos o fio no arquivo (o mesmo bloco que ele grava) e ele reabre: quem valida é ele.
# O fio guarda um ponto por passo da grade; a ligação é pelos pontos que coincidem com terminais e outros fios.
TIPO_FIO = {"LK": 0, "CONTROL": 1, "THERM": 4}       # ConnectorType.ordinal() do Gecko
BLOCO_FIO = re.compile(r"\nverbindung(\w+)\s+\(\d+\)\n<Verbindung>\n(.*?)<\\Verbindung>", re.S)   # sem a quebra do fim: o Gecko às vezes cola o bloco seguinte


def expande(cantos):
    """Os cantos do fio → um ponto por passo da grade (como o Gecko grava); só trechos na horizontal ou na vertical."""
    pts = [tuple(map(int, cantos[0]))]
    for (x0, y0), (x1, y1) in zip(cantos, cantos[1:]):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        if x0 != x1 and y0 != y1:
            raise ErroMotor(lingua.tr("editor.conexao_reta"))
        sx, sy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
        pts += [(x0 + sx * k, y0 + sy * k) for k in range(1, abs(x1 - x0) + abs(y1 - y0) + 1)]
    if len(pts) < 2 or len(pts) > 2000 or any(abs(c) > 100000 for p in pts for c in p):
        raise ErroMotor(lingua.tr("editor.conexao_invalida"))
    return pts


def acha_fio(t, pts, folha="0"):
    """O bloco do fio com estes pontos (em qualquer sentido) na folha."""
    alvo = [tuple(p) for p in pts]
    for m in BLOCO_FIO.finditer(t):
        d = dict(l.split(" ", 1) for l in m.group(2).split("\n") if " " in l)
        xy = list(zip(map(int, d.get("x[]", "").split()), map(int, d.get("y[]", "").split())))
        if d.get("parentSheetIdentifier", "0").strip() == folha and (xy == alvo or xy[::-1] == alvo):
            return m
    return None


def reabre(t, gz):
    arq = ESTADO.with_name("fios.ipes")
    arq.write_bytes(gzip.compress(t.encode()) if gz else t.encode())
    abre(arq)
    return estado()


FOLHA = re.compile(r"^(0|-?[0-9]+)\Z")                   # 0 = folha principal; senão, o uniqueObjectIdentifier do subcircuito


def folhas_ok(folhas, t):
    """As folhas pedidas: "0" ou subcircuitos que existem no arquivo."""
    folhas = [str(f) for f in (folhas or ["0"])]
    if not folhas or len(folhas) > 200 or len(set(folhas)) != len(folhas):
        raise ErroMotor(lingua.tr("editor.folhas_invalidas"))
    for f in folhas:
        if not FOLHA.match(f) or (f != "0" and f"\nuniqueObjectIdentifier {f}\n" not in t):
            raise ErroMotor(lingua.tr("editor.folha_desconhecida", folha=f))
    return folhas


def tem_fio(r, pts, folha="0"):
    alvo = [tuple(p) for p in pts]
    fl = r["folhas"].get(folha)
    return bool(fl) and any([tuple(p) for p in f["pts"]] in (alvo, alvo[::-1]) for f in fl["fios"])


def _xy_bloco(corpo):
    d = dict(l.split(" ", 1) for l in corpo.split("\n") if " " in l)
    return list(zip(map(int, d.get("x[]", "").split()), map(int, d.get("y[]", "").split()))), d.get("parentSheetIdentifier", "0").strip()


def _com_xy(corpo, xy):
    corpo = re.sub(r"(?m)^x\[\] [^\n]*", "x[] " + " ".join(str(x) for x, _ in xy) + " ", corpo, count=1)
    return re.sub(r"(?m)^y\[\] [^\n]*", "y[] " + " ".join(str(y) for _, y in xy) + " ", corpo, count=1)


def divide_nas_juntas(t, pts, dom, folha):
    """O Gecko liga dois fios pelas pontas; uma ponta encostada no MEIO de outro fio (um canto ou um ponto qualquer dele)
    só conduz se o fio que encosta vai a um terminal: um toco solto ali (o do conector) fica de fora, e um voltímetro que
    mede no nome dele zera a rodada inteira, sem erro (Marcelo, 30/10). Então a junção vira ponta com ponta: cada fio
    desta folha e deste domínio com uma ponta do fio novo no meio é dividido ali (os dois pedaços com o mesmo rótulo).
    Devolve o texto e os pedaços do fio novo, dividido nas pontas dos fios que encostam no meio dele."""
    pontas = {pts[0], pts[-1]}
    cortes_novo, saida, fim = set(), [], 0
    for m in BLOCO_FIO.finditer(t):
        if m.group(1) != dom:
            continue
        xy, fl = _xy_bloco(m.group(2))
        if fl != folha or len(xy) < 2:
            continue
        cortes_novo.update(p for p in (xy[0], xy[-1]) if p in pts[1:-1])
        meio = [i for i in range(1, len(xy) - 1) if xy[i] in pontas]
        if not meio:
            continue
        idx = [0] + meio + [len(xy) - 1]
        pedacos = [xy[a:b + 1] for a, b in zip(idx, idx[1:])]
        cab = t[m.start():m.start(2)]
        novos = "".join(cab + _com_xy(m.group(2), p) + "<\\Verbindung>" for p in pedacos)
        saida.append(t[fim:m.start()] + novos); fim = m.end()
    t = "".join(saida) + t[fim:]
    if saida:                                        # os blocos deste domínio numerados de novo, em sequência
        n = iter(range(10 ** 6))
        t = re.sub(r"\nverbindung" + dom + r"\s+\(\d+\)\n", lambda _: f"\nverbindung{dom}  ({next(n)})\n", t)
    idx = [0] + sorted(pts.index(p) for p in cortes_novo) + [len(pts) - 1]
    return t, [pts[a:b + 1] for a, b in zip(idx, idx[1:])]


def fio_novo(cantos, dom, rotulo="", folhas=None):
    if dom not in TIPO_FIO:
        raise ErroMotor(lingua.tr("editor.dominio_conexao", dominios=", ".join(TIPO_FIO)))
    if not ROTULO.match(rotulo):
        raise ErroMotor(lingua.tr("editor.rotulo_sem_espaco"))
    pts = expande(cantos)
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folhas = folhas_ok(folhas, t)
    novos = []
    for f in folhas:
        t, pedacos = divide_nas_juntas(t, pts, dom, f)
        novos += [(f, p) for p in pedacos]
    k = len(re.findall(r"\nverbindung" + dom + r"\s+\(", t))
    blocos = "".join(f"\nverbindung{dom}  ({k + i})\n<Verbindung>\nlabel {rotulo or 'NIX_NIX_NIX'}\n"
                     f"x[] {' '.join(str(x) for x, _ in p)} \ny[] {' '.join(str(y) for _, y in p)} \n"
                     f"enabledShorted 1\nparentSheetIdentifier {f}\nconnectorType {TIPO_FIO[dom]}\n<\\Verbindung>\n"
                     for i, (f, p) in enumerate(novos))
    r = reabre(blocos + t, gz)
    if len(novos) > len(folhas):                     # o fio novo foi em pedaços: confere cada um
        faltam = [f for f, p in novos if not tem_fio(r, p, f)]
        if faltam:
            raise ErroMotor(lingua.tr("editor.gecko_recusou_conexao", n=len(set(faltam)), total=len(folhas)))
        return r
    faltam = [f for f in folhas if not tem_fio(r, pts, f)]
    if faltam:
        raise ErroMotor(lingua.tr("editor.gecko_recusou_conexao", n=len(faltam), total=len(folhas)))
    return r


def fio_muda(cantos, apagar=False, rotulo=None, folhas=None):
    pts = expande(cantos)
    if not apagar and not ROTULO.match(rotulo or ""):
        raise ErroMotor(lingua.tr("editor.rotulo_sem_espaco"))
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folhas = folhas_ok(folhas, t)
    for f in folhas:
        m = acha_fio(t, pts, f)
        if m is None:
            raise ErroMotor(lingua.tr("editor.nao_achei_conexao" if f == "0" else "editor.nao_achei_conexao_sub"))
        if apagar:
            t = t[:m.start()] + t[m.end():]
        else:
            t = t[:m.start()] + re.sub(r"\nlabel [^\n]*", "\nlabel " + (rotulo or "NIX_NIX_NIX"), m.group(0), count=1) + t[m.end():]
    r = reabre(t, gz)
    alvo = [tuple(p) for p in pts]
    for f in folhas:
        fl = r["folhas"].get(f, {"fios": []})["fios"]
        mesmos = [w for w in fl if [tuple(p) for p in w["pts"]] in (alvo, alvo[::-1])]
        if apagar and mesmos:
            raise ErroMotor(lingua.tr("editor.gecko_manteve_conexao"))
        if not apagar and not any(w["rotulo"] == (rotulo or "") for w in mesmos):
            raise ErroMotor(lingua.tr("editor.gecko_recusou_rotulo"))
    return r


# ---------------------------------------------------------------- biblioteca de subcircuitos (simu/gecko/subcircuitos/<nome>.ipes)
# O Gecko não exporta nem importa subcircuito: ele só existe dentro do .ipes. Salvar = um .ipes só com o bloco (na folha
# principal) e tudo o que está dentro dele (subcircuitos dentro de subcircuitos também) e as variáveis $; o próprio Gecko
# abre e regrava esse arquivo. Usar = copiar o bloco e o conteúdo para o circuito aberto com identificadores novos e um
# nome novo, juntando as variáveis $ que faltarem; o Gecko reabre e confere.
LIB = Path(os.environ.get("MAISIM_BIBLIOTECA") or DADOS / "subcircuitos")   # a instância de teste usa outra pasta
if not LIB.exists():                                   # a 1ª vez: a biblioteca começa com os subcircuitos de exemplo
    try:
        LIB.mkdir(parents=True)
        for f in (MODELOS / "subcircuitos").glob("*.ipes"):
            shutil.copyfile(f, LIB / f.name)
    except OSError:
        pass
NOME_ARQ = re.compile(r"^[A-Za-z0-9_\-]{1,40}\Z")
BLOCO_EL = re.compile(r"\n(\w+)\s+\(\d+\)\n<Element(\w+)>\n(.*?)<\\Element\2>", re.S)          # idem (3 blocos colados no modelo 03)


def _campos(corpo):
    return dict(l.split(" ", 1) for l in corpo.split("\n") if " " in l)


def subarvore(t, uid):
    """O identificador do subcircuito e os dos subcircuitos dentro dele (as folhas que vão junto)."""
    pais = {}
    for m in BLOCO_EL.finditer(t):
        d = _campos(m.group(3))
        pais[d.get("uniqueObjectIdentifier", "").strip()] = d.get("parentSheetIdentifier", "0").strip()
    usadas = set(pais.values()) | {_campos(m.group(2)).get("parentSheetIdentifier", "0").strip() for m in BLOCO_FIO.finditer(t)}
    folhas, mudou = {uid}, True
    while mudou:
        novas = {u for u, pai in pais.items() if pai in folhas and u in usadas} - folhas
        folhas |= novas
        mudou = bool(novas)
    return folhas


def _globais(t):
    nomes = re.search(r"\noptimizerName\[\] ([^\n]*)", t)
    vals = re.search(r"\noptimizerValue\[\] ([^\n]*)", t)
    if not nomes or not vals:
        return None
    n = [x for x in nomes.group(1).strip().split("/") if x]
    return n, vals.group(1).split()[:len(n)]


# ---------------------------------------------------------------- variáveis globais ($) — Tools > Parameters do Gecko
# A interface remota só muda o valor de uma variável que existe (SETG). Criar, apagar e ligar um parâmetro a uma variável
# é no arquivo, como o Gecko grava: a lista "optimizerName[] /$a/$b" + "optimizerValue[] 1.0 2.0"; no componente, a linha
# "<identificador>$ParameterName $a" (antes da "<identificador> valor"; o Gecko só lê a primeira se a segunda existir) e o
# nameOpt[] antigo, pelo índice. O nome que a tela mostra (o da interface remota: uMAX, f) → o identificador do arquivo
# (amplitude, frequency) vem do próprio Gecko (motor/src/maisim/MaiSimParametros.java → parametros_gecko.json).
PARAMETROS = {}
try:
    PARAMETROS = {g["id"]: g["parametros"] for g in json.loads((Path(__file__).parent / "parametros_gecko.json").read_text()) if "erro" not in g}
except (OSError, ValueError, KeyError):
    pass
VARIAVEL = re.compile(r"^\$[A-Za-z_][A-Za-z0-9_]{0,39}\Z")


def parametro_gecko(dom, typ, curto):
    """O parâmetro (dict do parametros_gecko.json) pelo nome que a tela mostra, ou None."""
    import ipes
    idg = ipes.CATALOGO.get((ipes.FAMILIA.get(dom, dom), int(typ)), (None,))[0]
    c, ps = str(curto).lower(), PARAMETROS.get(idg, [])
    # na ordem do Gecko (setAccessibleParameter): o nome curto de agora primeiro, os alternativos por último — o alternativo
    # do uDC da fonte é "uMAX", o nome do parâmetro da amplitude (achado pela tela: o uMAX aparecia ligado com o uDC)
    for campo in ("curto", "curtos", "alternativos"):
        p = next((p for p in ps if c in [x.lower() for x in ([p[campo]] if campo == "curto" else p[campo])]), None)
        if p:
            return p
    return None


def params_do_elemento(nome, dom="", typ=""):
    """Os parâmetros de um componente como o painel os mostra (editor/params; também o contexto e a proposta da IA): o nome
    do Gecko, a unidade, a descrição e o valor de agora; com dom e typ, o identificador no arquivo, o tipo e se pode vir de $."""
    typ = str(typ)
    if not NOME.match(nome):
        raise ErroMotor(lingua.tr("editor.nome_invalido", nome=repr(nome)))
    lst = []
    for ent in MOTOR.cmd(f"PARAMS {nome}").split("||"):
        campos = ent.split("\t")
        if not campos[0]:
            continue
        item = dict(nome=campos[0], unidade=campos[2] if len(campos) > 2 else "", descricao=campos[3] if len(campos) > 3 else "")
        try:
            item["valor"] = float(MOTOR.cmd(f"GETP {nome} {campos[0]}"))
        except (ErroMotor, ValueError) as e:
            item["erro"] = str(e)
        p = parametro_gecko(dom, typ, campos[0]) if dom and typ.lstrip("-").isdigit() else None
        if p:                                # o identificador no arquivo (o $ligado vem em par[id + "_var"])
            item["id"], item["pode_var"] = p["id"], p["valor"] in ("Double", "Integer")
            item["tipo"] = p["valor"]        # o tipo no Gecko (Boolean, ControlSourceType…): a tela escolhe o campo
        lst.append(item)
    return lst


def _num_gecko(v):
    """Como o Gecko grava um double (repr do Python: o Java lê 1e-07 e 325.0)."""
    return repr(float(v))


def _poe_globais(t, nomes, valores):
    # como o Gecko grava: "optimizerName[] /$a/$b" SEM espaço no fim — ele separa só pela "/", e um espaço depois do último
    # nome entra no nome ("$b "): o parâmetro ligado a $b não acharia a variável e valeria NaN (achado no teste)
    corpo_n = "/" + "/".join(n.strip() for n in nomes) if nomes else ""
    corpo_v = (" ".join(valores) + " ") if valores else " "
    if not re.search(r"\noptimizerName\[\][^\n]*", t) or not re.search(r"\noptimizerValue\[\][^\n]*", t):
        raise ErroMotor(lingua.tr("editor.sem_lista_globais"))
    t = re.sub(r"\noptimizerName\[\][^\n]*", lambda m: "\noptimizerName[] " + corpo_n, t, count=1)
    return re.sub(r"\noptimizerValue\[\][^\n]*", lambda m: "\noptimizerValue[] " + corpo_v, t, count=1)


def _liga_no_bloco(corpo, p, var, valor):
    """O bloco do componente com o parâmetro p ligado à variável var (ou desligado, var vazia), com o valor escrito."""
    ident = re.escape(p["id"])
    corpo = re.sub(rf"\n{ident}\$ParameterName [^\n]*", "", corpo)
    num = str(int(round(valor))) if p["valor"] == "Integer" else _num_gecko(valor)
    linha = (f"\n{p['id']}$ParameterName {var}" if var else "") + f"\n{p['id']} {num}"
    if re.search(rf"\n{ident} [^\n]*", corpo):
        corpo = re.sub(rf"\n{ident} [^\n]*", lambda m: linha, corpo, count=1)
    else:                                              # sem a linha do valor o Gecko não lê o nome: escreve as duas
        corpo = corpo.rstrip("\n") + linha + "\n"
    if p["indice"] >= 0:                               # o nameOpt[] antigo, pelo índice (o Gecko lê os dois)
        def opt(m):
            v = m.group(1).split("/")[1:] if m.group(1).startswith("/") else []
            v += ["NIX_NIX_NIX"] * (p["indice"] + 1 - len(v))
            v[p["indice"]] = var or "NIX_NIX_NIX"
            return "\nnameOpt[] /" + "/".join(v)
        corpo = re.sub(r"\nnameOpt\[\] ([^\n]*)", opt, corpo, count=1)
    return corpo


def variavel(corpo):
    """acao: nova (nome, valor) | apaga (nome, ou nomes: os parâmetros ligados a ela ficam com o valor dela) | liga (componente,
    parametro, nome; folhas — a variável que não existe é criada com valor, ou com o valor do parâmetro) | desliga
    (componente, parametro, valor; folhas). O Gecko reabre o arquivo e confere."""
    acao, var = str(corpo.get("acao", "")), str(corpo.get("nome", "")).strip()
    if acao not in ("nova", "apaga", "liga", "desliga"):
        raise ErroMotor(lingua.tr("editor.variavel_acao"))
    lista = [str(x).strip() for x in corpo["nomes"]] if acao == "apaga" and isinstance(corpo.get("nomes"), list) else [var]
    if acao != "desliga" and (not lista or len(lista) > 500 or not all(VARIAVEL.match(x) for x in lista)):
        raise ErroMotor(lingua.tr("editor.variavel_nome"))
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    g = _globais(t)
    if g is None:
        raise ErroMotor(lingua.tr("editor.sem_lista_globais"))
    nomes, valores = list(g[0]), list(g[1])
    def valor_de(v, padrao=None):
        try:
            x = float(v)
        except (TypeError, ValueError):
            x = None
        if x is None or not math.isfinite(x):
            if padrao is not None:
                return padrao
            raise ErroMotor(lingua.tr("editor.variavel_valor"))
        return x
    if acao == "nova":
        if var in nomes:
            raise ErroMotor(lingua.tr("editor.variavel_existe", var=var))
        nomes.append(var); valores.append(_num_gecko(valor_de(corpo.get("valor"))))
        t = _poe_globais(t, nomes, valores)
    elif acao == "apaga":
        for var in lista:
            if var not in nomes:
                raise ErroMotor(lingua.tr("editor.variavel_nao_ha", var=var))
            val = float(valores[nomes.index(var)])
            partes, fim = [], 0
            for m in BLOCO_EL.finditer(t):             # quem a usa fica com o valor dela, sem a ligação
                b = m.group(3)
                usos = re.findall(rf"\n(\w+)\$ParameterName {re.escape(var)}[ \t]*(?=\n)", "\n" + b)
                if not usos:
                    continue
                d = _campos(b)
                for ident in usos:
                    p = next((x for x in PARAMETROS.get(_id_gecko(m.group(2), d), []) if x["id"] == ident), None) or \
                        dict(id=ident, indice=-1, valor="Double")
                    b = _liga_no_bloco("\n" + b, p, "", val)[1:]
                partes += [t[fim:m.start(3)], b]
                fim = m.end(3)
            t = "".join(partes) + t[fim:]
            i = nomes.index(var); nomes.pop(i); valores.pop(i)
        t = _poe_globais(t, nomes, valores)
    else:
        comp, curto = str(corpo.get("componente", "")), str(corpo.get("parametro", ""))
        if not NOME.match(comp) or "#" in comp:
            raise ErroMotor(lingua.tr("editor.componente_invalido", comp=repr(comp)))
        folhas = folhas_ok(corpo.get("folhas"), t)
        if acao == "liga" and var not in nomes:        # nova: com o valor pedido (ou o do parâmetro)
            nomes.append(var); valores.append(_num_gecko(valor_de(corpo.get("valor"))))
            t = _poe_globais(t, nomes, valores)
        partes, fim, feitas = [], 0, set()
        for m in BLOCO_EL.finditer(t):
            d = _campos(m.group(3))
            fo = d.get("parentSheetIdentifier", "0").strip()
            if d.get("idStringDialog", "").strip() != comp or fo not in folhas or fo in feitas:
                continue
            p = parametro_gecko(m.group(2), d.get("typ", -1), curto)
            if p is None:
                raise ErroMotor(lingua.tr("editor.sem_parametro", comp=comp, par=curto))
            if p["valor"] not in ("Double", "Integer"):
                raise ErroMotor(lingua.tr("editor.parametro_nao_numero", par=curto))
            val = float(valores[nomes.index(var)]) if acao == "liga" else valor_de(corpo.get("valor"))
            partes += [t[fim:m.start(3)], _liga_no_bloco("\n" + m.group(3), p, var if acao == "liga" else "", val)[1:]]
            fim = m.end(3)
            feitas.add(fo)
        faltam = [f for f in folhas if f not in feitas]
        if faltam:
            raise ErroMotor(lingua.tr("editor.nao_achei_na_principal", nome=comp) if faltam == ["0"] else
                            lingua.tr("editor.nao_achei_em_subs", nome=comp, n=len(faltam)))
        t = "".join(partes) + t[fim:]
    r = reabre(t, gz)
    # conferência: o Gecko releu o que escrevemos
    if acao == "nova" and var not in r["globais"]:
        raise ErroMotor(lingua.tr("editor.gecko_recusou_variavel", var=var))
    if acao == "apaga" and (set(lista) & set(r["globais"]) or any(v in lista for f in r["folhas"].values() for e in f["elementos"]
                                                                   for k, v in e["par"].items() if k.endswith("_var"))):
        raise ErroMotor(lingua.tr("editor.gecko_manteve_variavel"))
    if acao in ("liga", "desliga"):
        for fo in folhas:
            e = next((x for x in r["folhas"].get(fo, {"elementos": []})["elementos"] if x["nome"] == comp), None)
            p = e and parametro_gecko(e["dom"], e["typ"], curto)
            ligada = e and p and e["par"].get(p["id"] + "_var", "")
            if not e or (acao == "liga" and ligada != var) or (acao == "desliga" and ligada):
                raise ErroMotor(lingua.tr("editor.gecko_recusou_ligacao_a", comp=comp, par=curto, var=var) if acao == "liga" else
                                lingua.tr("editor.gecko_recusou_ligacao", comp=comp, par=curto))
    return r


def _id_gecko(dom, d):
    import ipes
    try:
        return ipes.CATALOGO.get((ipes.FAMILIA.get(dom, dom), int(d.get("typ", -1))), (None,))[0]
    except ValueError:
        return None


def _tira_rotulos(b, campo):
    return re.sub(r"\n" + campo + r"\[\] ([^\n]*)", lambda m: f"\n{campo}[] " + "".join("/NIX_NIX_NIX" for x in m.group(1).split("/")[1:]), b)


TERMINAIS_SUB = {("LK", "29"), ("THERM", "49"), ("CONTROL", "78"), ("REL", "30"), ("RELUCTANCE", "30")}   # os de subcircuito (não os globais)


def _sem_rotulos_de_fora(t, uid):
    """O subcircuito uid sem os rótulos de nó de FORA: os do bloco e os dos terminais da folha dele. O Gecko guarda o nome
    de fora nos dois (no terminal de dentro, em labelEndKnoten) e, ao abrir, refaz o do bloco pelos terminais: limpar só o
    bloco não basta. Na biblioteca e no colar, o bloco novo não liga por rótulo a nós do circuito de onde veio (achado de
    Marcelo, 19/10: o SM-HB da biblioteca chegava com vap, EXT_S3 e VC_SM3 do MMC)."""
    def troca(m):
        d = _campos(m.group(3))
        if d.get("uniqueObjectIdentifier", "").strip() == uid:
            return _tira_rotulos(_tira_rotulos(m.group(0), "labelAnfangsKnoten"), "labelEndKnoten")
        if d.get("parentSheetIdentifier", "0").strip() == uid and (m.group(2), d.get("typ", "").strip()) in TERMINAIS_SUB:
            return _tira_rotulos(m.group(0), "labelEndKnoten")
        return m.group(0)
    return BLOCO_EL.sub(troca, t)


def salva_sub(nome, folha, nome_lib, sobrescrever=False):
    if not NOME_ARQ.match(nome_lib):
        raise ErroMotor(lingua.tr("biblioteca.nome_invalido"))
    destino = LIB / f"{nome_lib}.ipes"
    if destino.exists() and not sobrescrever:
        raise ErroMotor(lingua.tr("biblioteca.sobrescrever", nome=nome_lib), codigo="confirmar",
                        pergunta=lingua.tr("biblioteca.sobrescrever_pergunta", nome=nome_lib))
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folha = folhas_ok([folha], t)[0]
    alvo = next((m for m in BLOCO_EL.finditer(t) if _campos(m.group(3)).get("idStringDialog", "").strip() == nome
                 and _campos(m.group(3)).get("parentSheetIdentifier", "0").strip() == folha), None)
    if alvo is None:
        raise ErroMotor(lingua.tr("biblioteca.nao_achei_sub", nome=nome))
    uid = _campos(alvo.group(3)).get("uniqueObjectIdentifier", "").strip()
    folhas = subarvore(t, uid)
    if folhas == {uid} and f"\nparentSheetIdentifier {uid}\n" not in t:
        raise ErroMotor(lingua.tr("biblioteca.nao_e_sub", nome=nome))

    def fica(m, corpo):                              # o bloco do subcircuito e tudo o que está dentro dele
        d = _campos(corpo)
        return d.get("uniqueObjectIdentifier", "").strip() == uid or d.get("parentSheetIdentifier", "0").strip() in folhas

    def troca_el(m):
        if not fica(m, m.group(3)):
            return ""
        b = m.group(0)
        if _campos(m.group(3)).get("uniqueObjectIdentifier", "").strip() == uid:   # vai para a folha principal, sem rótulos de fora
            b = re.sub(r"\nparentSheetIdentifier [^\n]*", "\nparentSheetIdentifier 0", b)
            b = re.sub(r"\nx [^\n]*", "\nx 10", b, count=1)
            b = re.sub(r"\ny [^\n]*", "\ny 10", b, count=1)
            b = _tira_rotulos(_tira_rotulos(b, "labelAnfangsKnoten"), "labelEndKnoten")
        return b
    t2 = _sem_rotulos_de_fora(BLOCO_EL.sub(troca_el, t), uid)    # o bloco e os terminais de dentro: sem os nomes de fora
    t2 = BLOCO_FIO.sub(lambda m: m.group(0) if _campos(m.group(2)).get("parentSheetIdentifier", "0").strip() in folhas else "", t2)
    bruto = ESTADO.with_name("biblioteca_bruto.ipes")
    bruto.write_bytes(gzip.compress(t2.encode()) if gz else t2.encode())
    LIB.mkdir(parents=True, exist_ok=True)
    try:                                             # o Gecko abre o recorte e regrava; depois volta ao circuito de antes
        abre(bruto)
        MOTOR.cmd(f"SAVEAS {destino}")
    finally:
        abre(ESTADO)
    r = monta(destino)
    sub = [e for e in r["folhas"]["0"]["elementos"] if e["tipo"] == "SUBCIRCUIT"]
    if len(sub) != 1 or len(r["folhas"]) < 2:
        destino.unlink(missing_ok=True)
        raise ErroMotor(lingua.tr("biblioteca.gecko_nao_regravou"))
    return dict(estado(), biblioteca=lista_biblioteca(), salvo=relativo(destino))


def lista_biblioteca():
    out = []
    for f in sorted(LIB.glob("*.ipes")):
        try:
            r = monta(f)
            sub = next(e for e in r["folhas"]["0"]["elementos"] if e["tipo"] == "SUBCIRCUIT")
            dentro = r["folhas"].get(sub["uid"], {"elementos": []})["elementos"]
            out.append(dict(nome=f.stem, arq=relativo(f), elementos=len(dentro), tamanho=sub.get("tamanho"),
                            terminais=[t.get("interno", "") for t in sub["terminais"]]))
        except Exception as e:                       # arquivo que o leitor não entende: aparece com o erro, não derruba a lista
            out.append(dict(nome=f.stem, arq=relativo(f), erro=str(e)))
    return out


def _sub_para_por(L, t, nome_lib):
    """O subcircuito da folha principal do arquivo L, pronto para entrar no circuito t: (o bloco, o que está dentro dele, as
    conexões de dentro), com identificadores que t não tem e sem os rótulos de fora."""
    bloco = next((m for m in BLOCO_EL.finditer(L) if _campos(m.group(3)).get("parentSheetIdentifier", "0").strip() == "0"
                  and f"\nparentSheetIdentifier {_campos(m.group(3)).get('uniqueObjectIdentifier', '').strip()}\n" in L), None)
    if bloco is None:
        raise ErroMotor(lingua.tr("biblioteca.sem_sub_na_principal", nome=nome_lib))
    uid = _campos(bloco.group(3)).get("uniqueObjectIdentifier", "").strip()
    L = _sem_rotulos_de_fora(L, uid)                     # um arquivo da biblioteca de antes ainda traz os nomes de fora
    bloco = next(m for m in BLOCO_EL.finditer(L) if _campos(m.group(3)).get("uniqueObjectIdentifier", "").strip() == uid)
    folhas = subarvore(L, uid)
    partes = [bloco.group(0), "".join(m.group(0) for m in BLOCO_EL.finditer(L) if _campos(m.group(3)).get("parentSheetIdentifier", "0").strip() in folhas),
              "".join(m.group(0) for m in BLOCO_FIO.finditer(L) if _campos(m.group(2)).get("parentSheetIdentifier", "0").strip() in folhas)]
    # identificadores novos (os de antes podem existir no circuito aberto), em tudo o que os cita
    usados = set(re.findall(r"\nuniqueObjectIdentifier (\S+)", t))
    for v in set(re.findall(r"\nuniqueObjectIdentifier (\S+)", partes[0] + partes[1])):
        n = str(random.randint(-2**62, 2**62))
        while n in usados:
            n = str(random.randint(-2**62, 2**62))
        usados.add(n)
        partes = [re.sub(r"(?<![\d-])" + re.escape(v) + r"(?!\d)", n, x) for x in partes]
    return partes


def insere_sub(nome_lib, x, y, folha="0", pasta=None, prefixo="SUBCIRCUIT."):
    """Copia o subcircuito <pasta>/<nome_lib>.ipes (a biblioteca da pessoa; ou ci/, os CIs do MaiSim) para o circuito
    aberto, com o nome <prefixo>k seguinte (SUBCIRCUIT.k, como o Gecko nomeia; U1, U2… para um CI)."""
    pasta = pasta or LIB
    if not NOME_ARQ.match(nome_lib) or not (pasta / f"{nome_lib}.ipes").is_file():
        raise ErroMotor(lingua.tr("biblioteca.nao_ha", nome=nome_lib))
    L, _ = _texto(pasta / f"{nome_lib}.ipes")
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folha = folhas_ok([folha], t)[0]
    cab, resto, novos_fios = _sub_para_por(L, t, nome_lib)
    # o bloco: nome novo (o prefixo e o número seguinte), posição e folha de destino
    ks = [int(k) for k in re.findall(r"\nidStringDialog " + re.escape(prefixo) + r"(\d+)\n", t)]
    nome = f"{prefixo}{max(ks, default=0) + 1}"
    cab = re.sub(r"\nidStringDialog [^\n]*", f"\nidStringDialog {nome}", cab, count=1)
    cab = re.sub(r"\nx [^\n]*", f"\nx {int(x)}", cab, count=1)
    cab = re.sub(r"\ny [^\n]*", f"\ny {int(y)}", cab, count=1)
    cab = re.sub(r"\nparentSheetIdentifier [^\n]*", f"\nparentSheetIdentifier {folha}", cab, count=1)
    # junto ao fim dos blocos do circuito aberto; as conexões, no começo (como o Gecko lê: por nome do bloco)
    ultimo = max((m.end() for m in BLOCO_EL.finditer(t)), default=None)
    if ultimo is None:
        t2 = novos_fios + t + cab + resto
    else:
        t2 = novos_fios + t[:ultimo] + cab + resto + t[ultimo:]
    # variáveis $ do subcircuito que o circuito aberto não tem
    gl, gt = _globais(L), _globais(t2)
    faltam = [(k, v) for k, v in zip(*gl) if k not in gt[0]] if gl and gt else []
    if faltam:
        t2 = re.sub(r"\noptimizerName\[\] ([^\n]*)", lambda m: "\noptimizerName[] " + m.group(1).rstrip() + "".join("/" + k for k, _ in faltam), t2, count=1)
        t2 = re.sub(r"\noptimizerValue\[\] ([^\n]*)", lambda m: "\noptimizerValue[] " + m.group(1).rstrip() + " " + " ".join(v for _, v in faltam) + " ", t2, count=1)
    elif gl and not gt and gl[0]:
        raise ErroMotor(lingua.tr("biblioteca.sem_lista_globais"))
    arq = ESTADO.with_name("biblioteca_inserido.ipes")
    arq.write_bytes(gzip.compress(t2.encode()) if gz else t2.encode())
    abre(arq)
    r = estado()
    e = next((x for x in r["folhas"].get(folha, {"elementos": []})["elementos"] if x["nome"] == nome), None)
    if e is None or e["uid"] not in r["folhas"]:
        raise ErroMotor(lingua.tr("biblioteca.gecko_recusou_sub"))
    r["inserido"] = nome
    r["globais_novas"] = [k for k, _ in faltam]
    return r


# ---------------------------------------------------------------- CIs do MaiSim (a categoria "CI" da paleta)
# Cada CI é um subcircuito feito de peças do Gecko, com os pinos do chip, montado pelo simu/validacao/ci_monta.py e
# entregue com o MaiSim em ci/<id>.ipes (pronto para todo mundo, diferente da biblioteca de cada pessoa). ci/ci.json diz
# o número de cada pino (o desenho do bloco e a folha de dados); os textos ficam nos dicionários (simu.ci.<id>.*). Dentro
# do CI, a caixa de texto "MaiSim CI: <id>" é a marca (ipes.ci_da_folha): as medidas de dentro não viram sinal.
CIS = RAIZ / "ci"


def catalogo_ci():
    """{id: {"pinos": {nome do pino: número}, "exemplo": caminho ou None}} de ci/ci.json ({} sem o arquivo)."""
    try:
        return json.loads((CIS / "ci.json").read_text())
    except (OSError, ValueError):
        return {}


def lista_cis():
    """Os CIs da paleta: [{id, pinos, exemplo, terminais}] (só os que têm o arquivo; um ilegível vem com o erro)."""
    out = []
    for ident, info in catalogo_ci().items():
        f = CIS / f"{ident}.ipes"
        if not NOME_ARQ.match(ident) or not f.is_file():
            continue
        try:
            r = monta(f)
            sub = next(e for e in r["folhas"]["0"]["elementos"] if e["tipo"] == "SUBCIRCUIT")
            out.append(dict(id=ident, pinos=info.get("pinos", {}), exemplo=info.get("exemplo"),
                            terminais=[t.get("interno", "") for t in sub["terminais"]], tamanho=sub.get("tamanho")))
        except Exception as e:
            out.append(dict(id=ident, erro=str(e)))
    return out


def insere_ci(ident, x, y, folha="0"):
    """Põe o CI <ident> no circuito aberto, com o nome U<k> seguinte, como no esquema de uma placa (a chave, SW<k>; o botão de
    apertar, BT<k>; o LED, LED<k>; o resistor variável, RV<k>; o potenciômetro, POT<k>)."""
    if ident not in catalogo_ci():
        raise ErroMotor(lingua.tr("ci.nao_ha", id=ident))
    r = insere_sub(ident, x, y, folha, pasta=CIS, prefixo=PREFIXO_PECA.get(ident, "U"))
    r["ci"] = ident
    return r


# ---------------------------------------------------------------- o potenciômetro (o CI POT da paleta; a F3 dos controles ao vivo)
# Duas chaves S sempre ligadas (ci_monta.ci_pot; o GATE num SIGNAL constante, como as referências dos outros CIs): rON = R·k entre o A e o cursor W (S_aw) e R·(1 − k) entre o W e o B (S_wb),
# no mínimo POT_R_MIN cada. A posição vai em % (0 a 100), em degraus de POT_PASSO: cada posição nova é uma matriz nova no
# Gecko (a decomposição LU vai para o cache dele, até 1000), e o degrau limita quantas (201 por combinação das outras chaves).
# R e a posição mudam pelas propriedades do bloco (POST /editor/pot) e, com a rodada andando, pelo controle ao vivo (o rON das
# duas no mesmo passo; checkForSwitchAction refaz a matriz quando o rON muda) — é a única coisa fora de um CONST que a rodada
# escreve (confere_escritas). O R vai de 1 Ω a 1 GΩ: com o degrau de 0,5 %, só as pontas (0 e 100 %) ficam no mínimo de 1 mΩ
# O CI RVAR é o mesmo potenciômetro só com 2 pinos (o resistor variável): o R·k, com o W ligado no B por dentro. Na paleta há só
# o Potenciômetro; os 2 pinos são uma opção das propriedades dele (pot_pinos)
POT_R_MIN, POT_PASSO, POT_R_LIM = 1e-3, 0.5, (1.0, 1e9)
PECA_GIRA = ("POT", "RVAR")


def pot_pos(x):
    """A posição (%) no degrau, de 0 a 100."""
    return float(min(100.0, max(0.0, round(float(x) / POT_PASSO) * POT_PASSO)))


def pot_rons(R, pos):
    """(rON de S_aw, rON de S_wb) do potenciômetro de R ohms na posição pos (%)."""
    k = pot_pos(pos) / 100.0
    return max(POT_R_MIN, R * k), max(POT_R_MIN, R * (1.0 - k))


def nome_da_peca(fid, fl, e):
    """O nome de uma peça que se mexe ao vivo, como o de um atuador: um identificador (dentro de um subcircuito, com o prefixo
    dele; "_" na frente de um algarismo — é o que o registro dos movimentos aceita ao repetir)."""
    nome = re.sub(r"[^A-Za-z0-9_]", "_", e["nome"] if fid == "0" else prefixo_sub(fl["nome"]) + "_" + e["nome"])
    return "_" + nome if nome[:1].isdigit() else nome


def potenciometros(r):
    """Os potenciômetros do circuito: o nome (como o de um atuador: dentro de um subcircuito, com o prefixo dele) →
    {bloco, folha, elemento, aw, wb} (aw e wb: as chaves de dentro, com o nome que o SETM e o GETP usam)."""
    out = {}
    for fid, fl in r["folhas"].items():
        if fl.get("ci"):
            continue
        for e in fl["elementos"]:
            if e.get("ci") not in PECA_GIRA or e.get("uid") not in r["folhas"]:
                continue
            bloco = e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}"      # o Gecko quer o caminho: SM1#U1#S_aw
            nome = nome_da_peca(fid, fl, e)
            out[nome] = {"bloco": bloco, "folha": fid, "elemento": e["nome"], "ci": e["ci"], "aw": f"{bloco}#S_aw", "wb": f"{bloco}#S_wb", "uid": e["uid"]}
    return out


def pot_le(p):
    """(R em ohms, posição em %) de um potenciômetro, pelo rON das duas chaves (numa ponta, a metade no mínimo de 1 mΩ não
    conta no R)."""
    a, b = (float(MOTOR.cmd(f"GETP {p[x]} rON")) for x in ("aw", "wb"))
    if a <= POT_R_MIN * 1.000001 < b:
        return b, 0.0
    if b <= POT_R_MIN * 1.000001 < a:
        return a, 100.0
    return a + b, (pot_pos(100.0 * a / (a + b)) if a + b > 0 else 50.0)


def cursores(r):
    """Onde o cursor W de cada potenciômetro está ligado: {folha: {nome: "A", "B", "solto", "livre" ou ""}}. "A" ou "B": no
    mesmo nó dessa ponta (reostato: o circuito vê só a parte entre o W e a outra ponta; com o A solto e o W e o B em nós
    diferentes, é também a do W ao B: "A"); "solto": em nada, com o A ou o B ligado (girar não muda nada: entre o A e o B, sempre o R
    inteiro); "livre": nenhum dos três ligado (a peça que acabou de entrar); "": noutro nó (o divisor). É com isso que o desenho
    diz a resistência que o circuito vê (giroTexto no simu.js)."""
    out = {}
    for fid, fl in r["folhas"].items():
        pots = [e for e in fl["elementos"] if e.get("ci") == "POT" and e.get("ativo", True)]
        if not pots:
            continue
        rede, rot, terms = redes_basicas(fl, "LK")
        quantos = defaultdict(int)
        for e, i, _t in terms:
            quantos[rede(e, i)] += 1
        medidas = {rot(n) for e in fl["elementos"] if e["tipo"] == "VOLT" for n in (e["mede"] or [])[:2] if n}
        com_fio = {tuple(p) for f in fl["fios"] if f["dom"] == "LK" for p in f["pts"]}
        # peças do Gecko que o leitor não sabe onde têm os pinos (OP-AMP, BJT...) e peças em curto: um fio pode acabar numa delas
        cega = any(e["dom"] == "LK" and (not e.get("terminais") or not e.get("ativo", True)) for e in fl["elementos"])

        def solto(e, i, t):
            """O pino sem nada ligado: nenhum outro pino nem voltímetro no nó dele (um fio que não chega a lugar nenhum não conta)."""
            return quantos[rede(e, i)] < 2 and not t.get("rotulo") and rede(e, i) not in medidas and not (cega and (t["x"], t["y"]) in com_fio)

        for e in pots:
            nos = {t.get("interno"): (rede(e, i), solto(e, i, t)) for i, t in enumerate(e["terminais"])}
            if not {"A", "B", "W"} <= set(nos):
                continue
            (a, a_so), (b, b_so), (w, w_so) = nos["A"], nos["B"], nos["W"]
            out.setdefault(fid, {})[e["nome"]] = ("livre" if a_so and b_so else "solto") if w_so else \
                "A" if w == a else "B" if w == b else "A" if a_so and not b_so else ""
    return out


def cursor_solto(r, p):
    """O cursor W de um potenciômetro sem nada ligado (também com um fio que não chega a lugar nenhum): girar não muda nada
    entre o A e o B, e a rodada avisa."""
    return p["ci"] == "POT" and cursores(r).get(p["folha"], {}).get(p["elemento"]) in ("solto", "livre")


def pots_do_elemento(nome, folhas):
    """(O estado, os potenciômetros de um bloco: o nome dele em cada uma das folhas), ou ErroMotor. Com a rodada andando, pelo
    estado guardado (o do Gecko não é lido no meio da rodada)."""
    r = editor.get("ultimo") if rodada.get("estado") in RODANDO and editor.get("ultimo") else estado()
    todos = {(p["elemento"], p["folha"]): p for p in potenciometros(r).values()}
    if not folhas or any((nome, f) not in todos for f in folhas):
        raise ErroMotor(lingua.tr("pot.nao_e", nome=nome))
    return r, [todos[nome, f] for f in dict.fromkeys(folhas)]


def pot_do_elemento(nome, folha):
    """O potenciômetro de um bloco (o nome dele na folha), ou ErroMotor."""
    return pots_do_elemento(nome, [folha])[1][0]


def nas_folhas(corpo, f):
    """A mesma mudança em cada folha de corpo["folhas"] (os subcircuitos iguais, com "mudar os N juntos"; sem a lista, só em
    corpo["folha"]), num passo só do desfazer. Volta a resposta da última: o estado com todas mudadas."""
    fs = corpo.get("folhas")
    fs = [str(x) for x in fs][:200] if isinstance(fs, list) and fs else [str(corpo.get("folha", "0"))]
    for x in fs:
        r = f(x)
    return r


def pot_muda(nome, folhas, R, pos):
    """As propriedades do potenciômetro: R (ohms) e a posição do cursor (%); o que vier vazio fica como está. Em várias folhas (os
    subcircuitos iguais), a mesma mudança em todas. Volta {R, pos} como ficaram na primeira."""
    ps = pots_do_elemento(nome, folhas)[1]
    try:
        R, pos = (None if v in (None, "") else float(v) for v in (R, pos))
    except (TypeError, ValueError):
        raise ErroMotor(lingua.tr("pot.valor_invalido")) from None
    if R is not None and not (math.isfinite(R) and POT_R_LIM[0] <= R <= POT_R_LIM[1]):
        raise ErroMotor(lingua.tr("pot.r_faixa", min=f"{POT_R_LIM[0]:g}", max=f"{POT_R_LIM[1]:g}"))
    if pos is not None and not (math.isfinite(pos) and 0 <= pos <= 100):
        raise ErroMotor(lingua.tr("pot.pos_faixa"))
    mexeu = False
    try:
        for p in ps:
            R0, pos0 = pot_le(p)
            mexeu = True
            pot_escreve(p, R0 if R is None else R, pos0 if pos is None else pos)
        return dict(estado(), pot=dict(zip(("R", "pos"), pot_le(ps[0]))))
    except ErroMotor as e:
        e.mexeu = mexeu                                  # parte já escrita: o passo do desfazer fica (com_desfazer)
        raise


def pot_escreve(p, R, pos):
    for x, v in zip(("aw", "wb"), pot_rons(R, pos)):
        MOTOR.cmd(comando("SETP", [p[x], "rON", v]))


def _sai_o_w(fl, e):
    """O que muda na folha quando o W de um potenciômetro sai (ele passa a ter 2 pinos, com o W ligado no B por dentro): (o rótulo
    do B, {conexão: (os pontos que ficam, o rótulo)}).
    - O nome do W não se perde (há quem esteja ligado só por ele): com o W no nó do B, passa ao B, se ele não tiver um; senão, a uma
      conexão do W sem nome.
    - A conexão que só servia para ligar o W ao B sai, do W até o primeiro ponto em que toca noutra coisa (um pino, a ponta de outra
      conexão). Só sai se, sem ela, todo o resto da folha continuar ligado como estava."""
    e = {**e, "ativo": True}                             # (desativado, ele sai da netlist, mas os fios dele são os mesmos)
    outros = [x for x in fl["elementos"] if x["uid"] != e["uid"]]
    iw, ib = (next(k for k, t in enumerate(e["terminais"]) if t.get("interno") == q) for q in ("W", "B"))
    w, nome_w, nome_b = (e["terminais"][iw]["x"], e["terminais"][iw]["y"]), e["terminais"][iw].get("rotulo") or "", e["terminais"][ib].get("rotulo") or ""
    chave = lambda f: tuple(tuple(p) for p in f["pts"])
    fios = [f for f in fl["fios"] if f["dom"] == "LK" and len(f["pts"]) > 1]
    no_w = [f for f in fios if w in chave(f)]
    antes = redes_basicas({"fios": fios, "elementos": outros + [e]}, "LK")
    junto = antes[0](e, iw) == antes[0](e, ib)
    if nome_w and junto and not nome_b:
        nome_b = nome_w
    elif nome_w and nome_w != nome_b:
        f = next((f for f in no_w if not f.get("rotulo")), None)
        return nome_b, {chave(f): (chave(f), nome_w)} if f else {}
    pinos = {(t["x"], t["y"]) for x in outros for t in x.get("terminais") or []} | {(t["x"], t["y"]) for k, t in enumerate(e["terminais"]) if k != iw}
    if not junto or len(no_w) != 1 or w in pinos or w not in (chave(no_w[0])[0], chave(no_w[0])[-1]) or \
            any(x["dom"] == "LK" and not x.get("terminais") for x in outros):      # (uma peça do Gecko que o leitor não sabe onde tem os pinos)
        return nome_b, {}
    f = no_w[0]
    toca = pinos | {chave(g)[k] for g in fios if g is not f for k in (0, -1)}
    pts = chave(f) if chave(f)[0] == w else chave(f)[::-1]
    k = next((i for i in range(1, len(pts)) if pts[i] in toca), len(pts) - 1)
    fica = pts[k:] if len(pts) - k > 1 else ()
    sem_w = {**e, "terminais": [{**t, "dom": "-"} if k == iw else {**t, "rotulo": nome_b} if k == ib else t for k, t in enumerate(e["terminais"])]}
    depois = redes_basicas({"fios": [g for g in fios if g is not f] + ([{**f, "pts": fica}] if fica else []), "elementos": outros + [sem_w]}, "LK")
    nomes = {g.get("rotulo") for g in fios} | {t.get("rotulo") for _x, _i, t in antes[2]} | {x["entradas"][0] for x in outros if x["tipo"] == "TERM" and x["entradas"]} | \
            {n for x in outros if x["tipo"] == "VOLT" for n in (x["mede"] or [])[:2]}

    def divisao(redes):                                  # quem está com quem: os pinos (menos o W) e os nomes dos nós
        ids = [redes[0](x, i) for x, i, _t in antes[2] if (x["uid"], i) != (e["uid"], iw)] + [redes[1](n) for n in sorted(filter(None, nomes))]
        return [ids.index(v) for v in ids]
    return nome_b, {chave(f): (fica, f.get("rotulo") or "")} if divisao(antes) == divisao(depois) else {}


def _troca_pinos(r, t, p, L, novo):
    """O circuito t com o miolo do potenciômetro p trocado pelo do CI `novo` (o arquivo L). O bloco fica como está, com os rótulos de
    fora do A e do B."""
    folha, uid = p["folha"], p["uid"]
    cab, resto, novos_fios = _sub_para_por(L, t, novo)
    uid_ci = re.search(r"\nuniqueObjectIdentifier (\S+)", cab).group(1)
    resto, novos_fios = (re.sub(r"(?<![\d-])" + re.escape(uid_ci) + r"(?!\d)", uid, x) for x in (resto, novos_fios))
    e = next(x for x in r["folhas"][folha]["elementos"] if x["uid"] == uid)
    nome_b, fios = _sai_o_w(r["folhas"][folha], e) if novo == "RVAR" else (None, {})
    # os rótulos de fora: o de cada terminal de dentro, pelo lugar (o A e o B não mudam de lugar)
    lugar = lambda d: (d.get("x", "").strip(), d.get("y", "").strip())
    terminal = lambda m, d: (m.group(2), d.get("typ", "").strip()) in TERMINAIS_SUB and d.get("parentSheetIdentifier", "0").strip() == uid
    rot = {lugar(d): d.get("labelEndKnoten[]", "").strip() for m in BLOCO_EL.finditer(t) for d in [_campos(m.group(3))] if terminal(m, d)}
    de_fora = []

    def rotula(m):
        d = _campos(m.group(3))
        if not terminal(m, d):
            return m.group(0)
        de_fora.append(f"/{nome_b}" if nome_b and d.get("idStringDialog", "").strip() == "B" else rot.get(lugar(d)) or "/NIX_NIX_NIX")
        return re.sub(r"\nlabelEndKnoten\[\] [^\n]*", lambda _: f"\nlabelEndKnoten[] {de_fora[-1]}", m.group(0), count=1)
    resto = BLOCO_EL.sub(rotula, resto)
    folhas = subarvore(t, uid)

    def troca_el(m):
        d = _campos(m.group(3))
        if d.get("uniqueObjectIdentifier", "").strip() == uid:
            return re.sub(r"\nlabelAnfangsKnoten\[\] [^\n]*", lambda _: "\nlabelAnfangsKnoten[] " + "".join(de_fora), m.group(0), count=1) + resto
        return "" if d.get("parentSheetIdentifier", "0").strip() in folhas else m.group(0)

    def troca_fio(m):
        d = _campos(m.group(2))
        dela, pts = d.get("parentSheetIdentifier", "0").strip(), tuple(_pts_fio(m.group(2)))
        if dela in folhas:
            return ""
        if dela != folha or m.group(1) != "LK" or pts not in fios:
            return m.group(0)
        ficam, nome = fios[pts]
        b = m.group(0) if ficam else ""
        for c, v in (("x[]", " ".join(str(q[0]) for q in ficam) + " "), ("y[]", " ".join(str(q[1]) for q in ficam) + " "), ("label", nome or "NIX_NIX_NIX")):
            b = re.sub(rf"\n{re.escape(c)} [^\n]*", lambda _, c=c, v=v: f"\n{c} {v}", b, count=1)
        return b
    return novos_fios + BLOCO_FIO.sub(troca_fio, BLOCO_EL.sub(troca_el, t))


def pot_pinos(nome, folhas, pinos):
    """O potenciômetro com 3 pinos (o CI POT) ou só com 2 (o RVAR: o W ligado no B por dentro; Marcelo, 23/12: "ele ser só
    potenciômetro"), também em várias folhas (os subcircuitos iguais). É a mesma peça: o miolo é trocado no arquivo e o bloco fica,
    com o nome, o lugar, o tamanho, o identificador, os rótulos do A e do B, o R e a posição."""
    if pinos not in (2, 3):
        raise ErroMotor(lingua.tr("pot.pinos_invalido"))
    novo = "RVAR" if pinos == 2 else "POT"
    r, ps = pots_do_elemento(nome, folhas)               # (o estado() salvou em ESTADO o circuito de agora)
    ps = [p for p in ps if p["ci"] != novo]
    if not ps:
        return r
    valores, (t0, gz), L = [pot_le(p) for p in ps], _texto(ESTADO), _texto(CIS / f"{novo}.ipes")[0]
    t = t0
    for p in ps:
        t = _troca_pinos(r, t, p, L, novo)
    arq = ESTADO.with_name("pot_pinos.ipes")
    grava = lambda txt: arq.write_bytes(gzip.compress(txt.encode()) if gz else txt.encode())
    try:
        grava(t)
        abre(arq)
        for p, (R, pos) in zip(ps, valores):
            pot_escreve(p, R, pos)
        r = estado()
        es = {x["uid"]: x for fl in r["folhas"].values() for x in fl["elementos"]}
        if any((es.get(p["uid"]) or {}).get("ci") != novo for p in ps):
            raise ErroMotor(lingua.tr("biblioteca.gecko_recusou_sub"))
    except Exception:                                    # nada pela metade: o circuito de antes volta
        grava(t0)
        abre(arq)
        estado()
        raise
    # o W que volta pode cair em cima de um fio que passa ali, ou de outro pino, e o Gecko liga: a página diz
    encostou = lambda fl, e: any(t.get("interno") == "W" and (
        any(q["dom"] == "LK" and (t["x"], t["y"]) in [tuple(v) for v in q["pts"][1:-1]] for q in fl["fios"])
        or any((t["x"], t["y"]) == (z["x"], z["y"]) for x in fl["elementos"] if x["uid"] != e["uid"] for z in x.get("terminais") or [])) for t in e["terminais"])
    return dict(r, aviso=lingua.tr("pot.w_encostou", nome=nome)) if any(encostou(r["folhas"][p["folha"]], es[p["uid"]]) for p in ps) else r


# ---------------------------------------------------------------- a chave, o botão de apertar e o LED do desenho
# Marcelo, 21/12: "as chaves que vamos alterar em tempo real… penso leds também, para eletrônica digital, ele acender e apagar".
# São peças elétricas da paleta (ci_monta.contato e ci_led), para servirem com os CIs de verdade (os 74HC têm tensão nos
# pinos): a CHAVE e o BOTAO, um contato comandado por um CONST de dentro (CMD: 0 aberto, 1 fechado); o LED, um diodo com a
# corrente num integrador (INT_q). Toda chave e todo botão do circuito valem na rodada sem configurar nada no painel Controle:
# o clique no desenho escreve o CMD pelo mesmo caminho dos controles ao vivo (no passo certo, anotado para repetir, e o valor
# de antes volta no fim). Do LED, a rodada lê a carga a cada LED_PERIODO de relógio: a diferença dividida pelo tempo simulado
# é a corrente média exata do trecho, em qualquer velocidade (um PWM rápido acende menos, como para o olho)
PREFIXO_PECA = {"CHAVE": "SW", "BOTAO": "BT", "LED": "LED", "RVAR": "RV", "POT": "POT"}
PECA_VIVA = ("CHAVE", "BOTAO", "LED")                    # as que têm um valor próprio (o POT e o RVAR: potenciometros())
TIPO_PECA = {"CHAVE": "chave", "BOTAO": "aperta"}        # o tipo do controle ao vivo (aperta: fechado enquanto a mão segura)
LED_PERIODO = 0.15                                       # s de relógio entre duas leituras dos LEDs


def fora_da_rodada(r):
    """As folhas que o Gecko não monta: a de um subcircuito (ou CI) desativado e as de dentro dela. (Um bloco desativado não dá
    erro no GETM: vem o valor de outro.)"""
    filhas = {fid: [(e["uid"], e.get("ativo", True)) for e in fl["elementos"] if e.get("uid") in r["folhas"]] for fid, fl in r["folhas"].items()}
    fora, fila = set(), [("0", True)]
    while fila:
        fid, viva = fila.pop()
        if not viva:
            fora.add(fid)
        fila.extend((uid, viva and ativo) for uid, ativo in filhas.get(fid, []))
    return fora


def pecas_do_circuito(r):
    """As chaves, os botões e os LEDs do circuito: o nome (como o de um atuador, com o prefixo do subcircuito) →
    {ci, bloco, folha, elemento} (bloco: o caminho que o Gecko quer, SM1#SW1)."""
    out = {}
    for fid, fl in r["folhas"].items():
        if fl.get("ci"):
            continue
        for e in fl["elementos"]:
            if e.get("ci") not in PECA_VIVA or e.get("uid") not in r["folhas"]:
                continue
            nome = nome_da_peca(fid, fl, e)
            out[nome] = {"ci": e["ci"], "bloco": e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}", "folha": fid, "elemento": e["nome"], "uid": e["uid"]}
    return out


def peca_muda(nome, folha, ligada=None, cor=None):
    """As propriedades de uma peça com a simulação parada: a posição de uma chave (ligada) ou a cor de um LED."""
    q = next((q for q in pecas_do_circuito(estado()).values() if q["elemento"] == nome and q["folha"] == folha), None)
    if q and q["ci"] == "CHAVE" and isinstance(ligada, bool):
        MOTOR.cmd(comando("SETP", [f"{q['bloco']}#CMD", "const", 1.0 if ligada else 0.0]))
    elif q and q["ci"] == "LED" and isinstance(cor, str) and cor in LED_CORES:
        MOTOR.cmd(comando("SETP", [f"{q['bloco']}#D_led", "uF", LED_CORES[cor]]))
    else:
        raise ErroMotor(lingua.tr("peca.nao_e", nome=nome))
    return estado()


# ---------------------------------------------------------------- copiar, recortar e colar (Ctrl+C, Ctrl+X, Ctrl+V na tela)
# O Gecko não copia pela interface remota: como na biblioteca, o servidor guarda o bloco do componente (de um subcircuito,
# o bloco e tudo o que está dentro, com as conexões de dentro) e colar o insere com nome e identificadores novos, na folha
# e no ponto pedidos; o Gecko reabre e confere. A cópia não leva os rótulos de nó de fora (ligaria por rótulo, sem fio à
# vista, aos nós do original); colada noutra folha, um GATE ou amperímetro perde o acoplamento (a chave ou o componente
# dele são da folha de origem). A área de transferência fica no servidor: vale entre as janelas e entre circuitos.
COPIA = ESTADO.with_name("copia.json")


def _pts_fio(corpo):
    d = _campos(corpo)
    return list(zip(map(int, d.get("x[]", "").split()), map(int, d.get("y[]", "").split())))


def _blocos_grupo(t, nomes, fios, folha):
    """Os blocos dos componentes (pelo nome, na folha) e das conexões (pelos pontos) de uma seleção."""
    els = {}
    for m in BLOCO_EL.finditer(t):
        d = _campos(m.group(3))
        n = d.get("idStringDialog", "").strip()
        if n in nomes and d.get("parentSheetIdentifier", "0").strip() == folha:
            els[n] = m
    faltam = [n for n in nomes if n not in els]
    if faltam:
        raise ErroMotor(lingua.tr("editor.nao_achei_nesta_folha", nomes=", ".join(faltam)))
    alvo = {tuple(map(tuple, p)) for p in fios}
    fs = [m for m in BLOCO_FIO.finditer(t) if _campos(m.group(2)).get("parentSheetIdentifier", "0").strip() == folha
          and (tuple(_pts_fio(m.group(2))) in alvo or tuple(_pts_fio(m.group(2))[::-1]) in alvo)]
    if len(fs) < len(alvo):
        raise ErroMotor(lingua.tr("editor.nao_achei_conexoes_selecao"))
    return [els[n] for n in nomes], fs


def _desloca_fio(bloco, dx, dy, folha=None):
    """Uma conexão andando (dx, dy) (e, se pedido, para outra folha)."""
    b = re.sub(r"\nx\[\] ([^\n]*)", lambda m: "\nx[] " + " ".join(str(int(v) + dx) for v in m.group(1).split()) + " ", bloco, count=1)
    b = re.sub(r"\ny\[\] ([^\n]*)", lambda m: "\ny[] " + " ".join(str(int(v) + dy) for v in m.group(1).split()) + " ", b, count=1)
    return re.sub(r"\nparentSheetIdentifier [^\n]*", f"\nparentSheetIdentifier {folha}", b, count=1) if folha is not None else b


def copia_grupo(nomes, fios, folha):
    """Guarda a cópia de componentes (de um subcircuito, com o que tem dentro) e das conexões selecionadas."""
    if not nomes and not fios:
        raise ErroMotor(lingua.tr("editor.nada_para_copiar"))
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, _ = _texto(ESTADO)
    folha = folhas_ok([folha], t)[0]
    els, fs = _blocos_grupo(t, nomes, fios, folha)
    itens = []
    for nome, alvo in zip(nomes, els):
        uid = _campos(alvo.group(3)).get("uniqueObjectIdentifier", "").strip()
        eh_sub = alvo.group(2) == "SPECIAL" and _campos(alvo.group(3)).get("typ", "").strip() == "27"
        folhas = subarvore(t, uid) if eh_sub else set()   # um subcircuito leva a folha dele (e as de dentro dela)
        itens.append(dict(nome=nome, bloco=alvo.group(0), folhas=sorted(folhas),
                          dentro=[m.group(0) for m in BLOCO_EL.finditer(t) if _campos(m.group(3)).get("parentSheetIdentifier", "0").strip() in folhas],
                          fios=[m.group(0) for m in BLOCO_FIO.finditer(t) if _campos(m.group(2)).get("parentSheetIdentifier", "0").strip() in folhas],
                          x=int(_campos(alvo.group(3)).get("x", "0")), y=int(_campos(alvo.group(3)).get("y", "0"))))
    pts = [(it["x"], it["y"]) for it in itens] + [p for m in fs for p in _pts_fio(m.group(2))]
    COPIA.write_text(json.dumps(dict(itens=itens, fios=[m.group(0) for m in fs], folha=folha, globais=_globais(t),
                                     ref=[min(p[0] for p in pts), min(p[1] for p in pts)])))
    return dict(copiado=nomes, fios=len(fs), dentro=sum(len(it["dentro"]) for it in itens))


def cola_grupo(x, y, folha, folhas=None):
    """Insere a cópia guardada com o canto de cima à esquerda em (x, y): nomes e identificadores novos (as referências de
    dentro do grupo, como o GATE e a chave dele, acompanham), sem os rótulos de nó de fora; as conexões copiadas andam junto.
    folhas: colar em vários subcircuitos iguais de uma vez (o "mudar os N juntos" dentro de um SM; Marcelo, 19/10: o Ctrl+V
    só ia para o SM aberto e ele deixava de ser igual aos outros): a mesma posição e o MESMO nome em todos (livre em cada um),
    para continuarem iguais; um passo do desfazer."""
    try:
        c = json.loads(COPIA.read_text())
    except (OSError, ValueError):
        raise ErroMotor(lingua.tr("editor.nada_copiado"))
    if "itens" not in c:                               # cópia da versão anterior (um componente só)
        c = dict(itens=[dict(nome=c["nome"], bloco=c["bloco"], dentro=c.get("dentro", []), fios=c.get("fios", []), folhas=c.get("folhas", []),
                             x=c["x"], y=c["y"])], fios=[], folha=c["folha"], globais=c.get("globais"), ref=[c["x"], c["y"]])
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    alvos = folhas_ok(list(folhas) if folhas else [folha], t)
    if folha not in alvos:
        alvos = [str(folha)] + alvos
    for f_ in alvos:
        if any(f_ in it["folhas"] for it in c["itens"]):
            raise ErroMotor(lingua.tr("editor.sub_dentro_dele"))
    dx, dy = int(x) - c["ref"][0], int(y) - c["ref"][1]
    usados = set(re.findall(r"\nuniqueObjectIdentifier (\S+)", t))
    # nomes: um componente só numa folha, o de antes se livre (recortar e colar não muda o nome), senão o próximo da série
    # (R.3 → R.k) em todo o circuito; em vários subcircuitos, o mesmo nome em todos, livre em cada um
    if len(alvos) == 1:
        tomados = [set(re.findall(r"\nidStringDialog ([^\n]*)", t))]
    else:
        tomados = [{_campos(m_.group(3)).get("idStringDialog", "").strip() for m_ in BLOCO_EL.finditer(t)
                    if _campos(m_.group(3)).get("parentSheetIdentifier", "0").strip() == f_} for f_ in alvos]
    livre = lambda n_: all(n_ not in tm for tm in tomados)
    mapa = {}
    for it in c["itens"]:
        velho = it["nome"]
        m = re.match(r"^(.*)\.(\d+)$", velho)
        u = re.match(r"^(U|SW|BT|LED|POT|RV)(\d+)$", velho)   # um CI (U1, U2…), uma chave, um LED, um potenciômetro: a cópia é o próximo livre, como numa placa
        if livre(velho):
            novo = velho
        elif u:
            k = max([int(x_.group(1)) for tm in tomados for x_ in (re.match(rf"^{u.group(1)}(\d+)$", n_) for n_ in tm) if x_] + [0]) + 1
            while not livre(f"{u.group(1)}{k}"):
                k += 1
            novo = f"{u.group(1)}{k}"
        elif m:
            k = max([int(x_.group(1)) for tm in tomados for x_ in (re.match(re.escape(m.group(1)) + r"\.(\d+)$", n_) for n_ in tm) if x_] + [0]) + 1
            while not livre(f"{m.group(1)}.{k}"):
                k += 1
            novo = f"{m.group(1)}.{k}"
        else:
            k = 2
            while not livre(f"{velho}_{k}"):
                k += 1
            novo = f"{velho}_{k}"
        for tm in tomados:
            tm.add(novo)
        mapa[velho] = novo
    todos_blocos, todos_fios = "", ""
    for folha_ in alvos:                               # uma cópia em cada folha, com identificadores novos em cada uma
        cabs = [it["bloco"] for it in c["itens"]]
        restos = ["".join(it["dentro"]) for it in c["itens"]]
        fios_dentro = ["".join(it["fios"]) for it in c["itens"]]
        fios_sel = [_desloca_fio(f, dx, dy, folha_) for f in c["fios"]]
        novos = set()
        for v in set(re.findall(r"\nuniqueObjectIdentifier (\S+)", "".join(cabs + restos))):
            n = str(random.randint(-2**62, 2**62))
            while n in usados:
                n = str(random.randint(-2**62, 2**62))
            usados.add(n)
            novos.add(n)
            troca = lambda txt, v=v, n=n: re.sub(r"(?<![\d-])" + re.escape(v) + r"(?!\d)", n, txt)
            cabs, restos, fios_dentro, fios_sel = [troca(x_) for x_ in cabs], [troca(x_) for x_ in restos], [troca(x_) for x_ in fios_dentro], [troca(x_) for x_ in fios_sel]
        for i, it in enumerate(c["itens"]):
            cab = cabs[i]
            cab = re.sub(r"\nidStringDialog [^\n]*", f"\nidStringDialog {mapa[it['nome']]}", cab, count=1)
            cab = re.sub(r"\nx [^\n]*", f"\nx {it['x'] + dx}", cab, count=1)
            cab = re.sub(r"\ny [^\n]*", f"\ny {it['y'] + dy}", cab, count=1)
            cab = re.sub(r"\nparentSheetIdentifier [^\n]*", f"\nparentSheetIdentifier {folha_}", cab, count=1)
            cab = _tira_rotulos(_tira_rotulos(cab, "labelAnfangsKnoten"), "labelEndKnoten")   # sem ligar por rótulo aos nós do original
            ref = re.search(r"\ncoupledReferenceID\[\] (\S+)", cab)
            if ref and ref.group(1) in novos:          # acoplado a outro membro do grupo: o nome dele no texto também muda
                cab = re.sub(r"\nparameterString\[\] ([^\n]*)", lambda m_: "\nparameterString[] " + "/".join(mapa.get(p_, p_) for p_ in m_.group(1).split("/")), cab, count=1)
            elif ref and ref.group(1) != "0" and folha_ != c["folha"]:   # acoplado a um componente da folha de origem: lá ele não existe
                cab = re.sub(r"\ncoupledReferenceID\[\] [^\n]*", "\ncoupledReferenceID[] 0 ", cab)
                cab = re.sub(r"\ncopyCoupledReferenceID\[\] [^\n]*", "\ncopyCoupledReferenceID[] 0 ", cab)
                cab = re.sub(r"\nparameterString\[\] /[^/\n]*", "\nparameterString[] /NIX_NIX_NIX", cab, count=1)
            cabs[i] = cab
        blocos = "".join(cabs) + "".join(restos)
        for cab in cabs:                                 # um subcircuito colado: os terminais de dentro também sem os nomes de fora
            if "<ElementSPECIAL>" in cab and re.search(r"\ntyp 27\s*\n", cab):
                blocos = _sem_rotulos_de_fora(blocos, re.search(r"\nuniqueObjectIdentifier (\S+)", cab).group(1))
        todos_blocos += blocos
        todos_fios += "".join(fios_dentro) + "".join(fios_sel)
    ultimo = max((m_.end() for m_ in BLOCO_EL.finditer(t)), default=None)
    t2 = todos_fios + (t + todos_blocos if ultimo is None else t[:ultimo] + todos_blocos + t[ultimo:])
    gl, gt = c.get("globais"), _globais(t2)                  # variáveis $ que o circuito de destino não tem (veio de outro)
    faltam = [(k_, v) for k_, v in zip(*gl) if k_ not in gt[0]] if gl and gt else []
    if faltam:
        t2 = re.sub(r"\noptimizerName\[\] ([^\n]*)", lambda m_: "\noptimizerName[] " + m_.group(1).rstrip() + "".join("/" + k_ for k_, _ in faltam), t2, count=1)
        t2 = re.sub(r"\noptimizerValue\[\] ([^\n]*)", lambda m_: "\noptimizerValue[] " + m_.group(1).rstrip() + " " + " ".join(v for _, v in faltam) + " ", t2, count=1)
    arq = ESTADO.with_name("colado.ipes")
    arq.write_bytes(gzip.compress(t2.encode()) if gz else t2.encode())
    abre(arq)
    r = estado()
    for folha_ in alvos:
        presentes = {e["nome"] for e in r["folhas"].get(folha_, {"elementos": []})["elementos"]}
        if not all(n in presentes for n in mapa.values()):
            raise ErroMotor(lingua.tr("editor.gecko_recusou_colado"))
    r["colado"] = [mapa[it["nome"]] for it in c["itens"]]
    r["colado_em"] = alvos
    r["fios_colados"] = [[[a + dx, b + dy] for a, b in _pts_fio(re.search(r"<Verbindung>\n(.*?)<\\Verbindung>", f_, re.S).group(1))] for f_ in c["fios"]]
    r["globais_novas"] = [k_ for k_, _ in faltam]
    return r


def move_grupo(nomes, fios, dx, dy, folha, para=None):
    """Componentes e conexões selecionados andando juntos (dx, dy): as conexões de dentro do grupo vão junto, nada se solta.
    para=(x, y): um componente só, para esse ponto. O Gecko não aceita x nem y menor que 1 (põe em 1, sem avisar:
    getCheckedSheetPosition) — o caso do Marcelo (18/10): as fontes em x = 1, arrastadas para a esquerda, voltavam. Na
    folha principal, o que passar da beira de cima ou da esquerda abre espaço: o circuito todo anda para a direita e para
    baixo o que faltar (r["deslocado"] = [sx, sy]; a tela anda a vista junto e nada pula)."""
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folha = folhas_ok([folha], t)[0]
    els, fs = _blocos_grupo(t, nomes, fios, folha)
    if para is not None:
        d = _campos(els[0].group(3))
        dx, dy = para[0] - int(d.get("x", "0")), para[1] - int(d.get("y", "0"))
    sx = sy = 0
    if folha == "0" and els:
        sx = max(0, 1 - min(int(_campos(m.group(3)).get("x", "0")) + dx for m in els))
        sy = max(0, 1 - min(int(_campos(m.group(3)).get("y", "0")) + dy for m in els))
    no_grupo = {m.start() for m in els} | {m.start() for m in fs}
    outros_els = [m for m in BLOCO_EL.finditer(t) if (sx or sy) and m.start() not in no_grupo
                  and _campos(m.group(3)).get("parentSheetIdentifier", "0").strip() == "0"]
    outros_fs = [m for m in BLOCO_FIO.finditer(t) if (sx or sy) and m.start() not in no_grupo
                 and _campos(m.group(2)).get("parentSheetIdentifier", "0").strip() == "0"]
    trocas = []
    for m, ex, ey in [(m, dx + sx, dy + sy) for m in els] + [(m, sx, sy) for m in outros_els]:
        d = _campos(m.group(3))
        b = re.sub(r"\nx [^\n]*", f"\nx {int(d.get('x', '0')) + ex}", m.group(0), count=1)
        trocas.append((m.start(), m.end(), re.sub(r"\ny [^\n]*", f"\ny {int(d.get('y', '0')) + ey}", b, count=1)))
    trocas += [(m.start(), m.end(), _desloca_fio(m.group(0), dx + sx, dy + sy)) for m in fs]
    trocas += [(m.start(), m.end(), _desloca_fio(m.group(0), sx, sy)) for m in outros_fs]
    t2, fim = [], 0
    for a, b, novo in sorted(trocas):
        t2 += [t[fim:a], novo]
        fim = b
    arq = ESTADO.with_name("grupo.ipes")
    txt = "".join(t2) + t[fim:]
    arq.write_bytes(gzip.compress(txt.encode()) if gz else txt.encode())
    abre(arq)
    r = estado()
    if sx or sy:
        r["deslocado"] = [sx, sy]
    return r


def apaga_grupo(nomes, fios, folha):
    """Apaga a seleção: as conexões pelo arquivo (o Gecko reabre) e os componentes pelo Gecko (um subcircuito leva o que
    tem dentro; um terminal de SM leva o borne do bloco)."""
    MOTOR.cmd(f"SAVEAS {ESTADO}")
    t, gz = _texto(ESTADO)
    folha = folhas_ok([folha], t)[0]
    _, fs = _blocos_grupo(t, [], fios, folha)
    if fs:
        t2, fim = [], 0
        for m in sorted(fs, key=lambda m_: m_.start()):
            t2 += [t[fim:m.start()]]
            fim = m.end()
        arq = ESTADO.with_name("grupo.ipes")
        txt = "".join(t2) + t[fim:]
        arq.write_bytes(gzip.compress(txt.encode()) if gz else txt.encode())
        abre(arq)
    sm = None if folha == "0" else next((f["nome"] for k, f in (editor.get("ultimo") or estado())["folhas"].items() if k == folha), None)
    for n in nomes:
        MOTOR.cmd(f"DELETE {n if sm is None else sm + '#' + n}")
    return estado()


def apaga_arquivo(rel, de_vez=False, da_nuvem=None):
    """Circuito salvo pelo MaiSim ou subcircuito da biblioteca: vai para a .lixeira da pasta dele (não some); de_vez (a tela
    inicial, depois de confirmar; Marcelo, 24/10: a .lixeira fica numa pasta que a pessoa nem acha): apagado de verdade,
    com os arquivos de ao lado."""
    arq = (RAIZ / str(rel)).resolve()
    pastas = [SALVOS.resolve(), LIB.resolve()]
    if arq.suffix != ".ipes" or not arq.is_file() or arq.parent not in pastas:
        raise ErroMotor(lingua.tr("modelos.so_apaga_do_maisim"))
    if de_vez and editor.get("aberto") and (RAIZ / str(editor["aberto"])).resolve() == arq:
        raise ErroMotor(lingua.tr("modelos.apagar_aberto"))   # o aberto no editor não se apaga de vez (outra aba pode tê-lo aberto)
    ao_lado = [f for f in (arquivo_controle(arq), arquivo_aparencia(arq), arquivo_cores(arq), arquivo_scope(arq)) if f.exists()]
    with NUVEM.disco:                                    # no online, a nuvem não baixa este circuito de volta no meio
        if arq.parent == SALVOS.resolve():               # e ele sai da nuvem também (para a lixeira dela, 30 dias)
            NUVEM.apaga(arq.stem)
        if de_vez:
            for f in [arq, *ao_lado]:
                f.unlink()
            dest = None
        lixo = arq.parent / ".lixeira"
        if not de_vez:
            lixo.mkdir(exist_ok=True)
            dest = lixo / f"{arq.stem}_{time.strftime('%Y%m%d-%H%M%S')}.ipes"
            arq.rename(dest)
            for f in ao_lado:                            # os de ao lado vão junto (senão um circuito novo com o mesmo nome
                f.rename(dest.with_name(dest.stem + f.name[len(arq.stem):]))   # os herdaria)
    try:                                                 # e sai dos Recentes da tela inicial
        r = json.loads(RECENTES.read_text()) if RECENTES.is_file() else {}
        if r.pop(relativo(arq), None) is not None:
            RECENTES.write_text(json.dumps(r))
    except (OSError, ValueError):
        pass
    r = dict(apagado=relativo(arq), lixeira=relativo(dest) if dest else None, biblioteca=lista_biblioteca())
    if da_nuvem and arq.parent == SALVOS.resolve():      # desktop: "Apagar da nuvem também" (depois do disco, fora da trava),
        r["nuvem"] = nuvem_desktop_apaga(arq.stem, da_nuvem)   # pelo id que a pergunta viu
    return r


def pastas_extras():
    """[(nome do grupo, pasta)]: as de MAISIM_PASTAS_CIRCUITOS ("nome=pasta" ou só a pasta, separadas por ":"; sem nome, o
    da pasta) e, com MAISIM_EXEMPLOS_GECKO=1, os exemplos que vêm com o GeckoCIRCUITS (Marcelo, 22/10: escondidos por
    padrão — nem todos rodam no MaiSim; os nossos, em exemplos/, rodam e têm os medidores nomeados)."""
    r = []
    for x in os.environ.get("MAISIM_PASTAS_CIRCUITOS", "").split(os.pathsep):
        nome, _, p = x.strip().rpartition("=")
        p = Path(p).expanduser() if p else None
        if p and p.is_dir():
            r.append((nome.strip() or p.name, p.resolve()))
    g = RAIZ / "gecko" / "build" / "GeckoCIRCUITS" / "resources"
    if g.is_dir() and os.environ.get("MAISIM_EXEMPLOS_GECKO", "0") == "1":
        r.append((lingua.tr("modelos.grupo_exemplos_gecko"), g.resolve()))
    return r


def lista_modelos():
    """Os circuitos que dá para abrir, em grupos: os exemplos (do repositório), os seus (salvos pelo editor), a biblioteca
    de subcircuitos, as pastas extras. Cada um: arq (a chave: relativo à raiz, ou absoluto fora dela), nome (dentro da
    pasta do grupo), grupo, apagavel (só os seus e os da biblioteca: vão para a .lixeira) e a pasta de gravação deles."""
    itens, vistos = [], set()
    try:
        recentes = json.loads(RECENTES.read_text()) if RECENTES.is_file() else {}
        recentes = {k.replace("\\", "/"): x for k, x in recentes.items()}   # idem
    except (OSError, ValueError):
        recentes = {}
    def tem_controlador(f):                          # o exemplo vem com o controlador digital ligado (o <nome>.controle.json ao lado)?
        try:
            return bool(json.loads(f.with_suffix(".controle.json").read_text(encoding="utf-8")).get("ativo"))
        except (OSError, ValueError, AttributeError):
            return False
    def poe(grupo, pasta, arqs, gravacao=None, id_grupo="extra"):   # id_grupo: o que a página confere (o grupo é texto)
        for f in sorted(arqs):
            if f.resolve() in vistos or any(s.startswith(".") for s in f.relative_to(pasta).parts):
                continue
            vistos.add(f.resolve())
            try:
                alterado = f.stat().st_mtime
            except OSError:
                alterado = None
            itens.append(dict(arq=relativo(f), nome=f.relative_to(pasta).as_posix(), grupo=grupo, id_grupo=id_grupo, apagavel=bool(gravacao), pasta=gravacao,
                              alterado=alterado, aberto_em=recentes.get(relativo(f)),
                              **({"controlador": tem_controlador(f)} if id_grupo == "exemplos" else {}),   # só os exemplos (a etiqueta da página inicial)
                              **({"nuvem": NUVEM.marca(f.stem)} if id_grupo == "circuitos" and NUVEM.ligada else {}),   # o ✓ da nuvem (online)
                              **({"compartilhado": COMP.info(f)} if id_grupo == "compartilhados" else {})))   # de quem é e o papel
    poe(lingua.tr("modelos.grupo_exemplos"), MODELOS, MODELOS.glob("*.ipes"), id_grupo="exemplos")
    poe(lingua.tr("modelos.grupo_meus"), SALVOS, SALVOS.glob("*.ipes"), "circuitos", "circuitos")
    poe(lingua.tr("modelos.grupo_biblioteca"), LIB, LIB.glob("*.ipes"), "subcircuitos", "subcircuitos")
    try:                                             # os compartilhados com você que já desceram (um por pasta, pelo id)
        pastas_c = sorted(d for d in COMPARTILHADOS.iterdir() if d.is_dir() and not d.name.startswith("."))
    except OSError:
        pastas_c = []
    for d in pastas_c:
        poe(lingua.tr("modelos.grupo_compartilhados"), d, [f for f in d.glob("*.ipes") if COMP.info(f)], id_grupo="compartilhados")
    for nome, p in pastas_extras():                  # até três níveis de subpastas (ex.: a pasta de cada circuito)
        poe(nome, p, [f for f in p.rglob("*.ipes") if len(f.relative_to(p).parts) <= 4])
    return itens


def modelo_em(arq):
    """O caminho real de um arquivo que o MaiSim pode abrir: nos exemplos, nos seus circuitos, na biblioteca ou numa das
    pastas extras; fora delas, None."""
    return dentro_de(arq, MODELOS, SALVOS, LIB, COMPARTILHADOS, *(d for _, d in pastas_extras()))


def relativo(arq):
    """Caminho relativo à raiz do projeto (os exemplos); fora dela (as pastas de dados), o absoluto. Sempre com "/" (no
    Windows também: a página corta o nome pela "/", e o Windows aceita C:/…)."""
    try:
        return Path(arq).relative_to(RAIZ).as_posix()
    except ValueError:
        return Path(arq).as_posix()


def fonte_sinal(nome, sinal, folhas=None):
    """Fonte (U ou I) controlada por sinal (tipo 400): o valor vem do sinal de controle com este rótulo, na mesma folha
    (SimulationsKern.definiereInteraktion_SignalgesteuerteQuelle_Regler: parameterString[0]). A interface remota não
    escreve esse campo: tipo pela interface, rótulo pelo arquivo (como nos medidores); o Gecko reabre e confere."""
    if not sinal or not ROTULO.match(sinal):
        raise ErroMotor(lingua.tr("editor.sinal_rotulo"))
    folhas = [str(f) for f in (folhas or ["0"])]
    ult = editor.get("ultimo") or estado()
    for f in folhas:
        fl = ult["folhas"].get(f)
        if fl is None:
            raise ErroMotor(lingua.tr("editor.folha_desconhecida", folha=f))
        MOTOR.cmd(f"SETP {nome if f == '0' else fl['nome'] + '#' + nome} type 400")
    return acopla(nome, [sinal, "NIX_NIX_NIX", "0"], folhas=folhas, dominio="LK")


# ---------------------------------------------------------------- controle (painel "Controle" do /maisim/simu)
# O código Python do usuário roda num processo à parte (controle_worker.py). A cada Ts o laço da rodada lê as medidas
# (GETM), chama passo(t, m, p, e), escreve as atuações nos blocos CONST marcados (SETM, parâmetro "const") e anda Ts no
# Gecko. A configuração fica numa cópia de trabalho (cache) e, ao salvar o circuito, ao lado do .ipes
# (<nome>.controle.json); ao abrir um modelo, vem a dele (ou a padrão). A rodada guarda controle.py/.json/.log.
# Atraso: o circuito sente a atuação em t + d·Δt (d do painel) em todo destino que der — o servidor segue cada CONST até a
# chave ou a fonte (destinos_controle) e desconta o atraso próprio do Gecko no instante da escrita. Guia: GUIA_CONTROLE.md.
CONTROLE = ESTADO.with_name("controle.json")
# os modelos de código que vão para o editor: o controle.py do circuito novo; o circuito novo vem com o caminho de um DSP:
# leitura (ADC) → controle → escrita (PWM/DAC); os módulos (todo .py que não é controlador) rodam no processo de quem os
# importa, na mesma amostra (pedido de Marcelo, 19/10); "outro" é o de um controlador à parte. Cada um nos dois idiomas
# (<nome>_modelo.py e <nome>_modelo.en.py: o mesmo código, só os comentários traduzidos — a trava confere), escolhido pelo
# idioma do pedido: modelo_codigo("controle")
MODELOS_CODIGO = {nome: {"pt": (AQUI / f"{nome}_modelo.py").read_text(), "en": (AQUI / f"{nome}_modelo.en.py").read_text()}
                  for nome in ("controle", "leitura", "escrita", "modulo", "outro")}


def modelo_codigo(nome):
    """O modelo de código no idioma do pedido."""
    return MODELOS_CODIGO[nome].get(lingua.atual()) or MODELOS_CODIGO[nome]["pt"]


def modelos_arquivos():
    """Os arquivos do circuito novo além do controle.py (no idioma do pedido)."""
    return {"leitura.py": modelo_codigo("leitura"), "escrita.py": modelo_codigo("escrita")}


# um texto que é um modelo intocado, em qualquer idioma → o modelo em português (o controle aberto em pt e conferido num pedido
# en, ou o contrário, continua "o modelo")
_CANON_MODELO = {v.strip(): t["pt"] for t in MODELOS_CODIGO.values() for v in t.values()}


def canon_codigo(txt):
    return _CANON_MODELO.get(txt.strip(), txt) if isinstance(txt, str) else txt
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\Z")   # \Z, e não $: o $ aceita uma quebra de linha no fim do nome


class ErroControle(ErroMotor):
    def __init__(self, msg, linha=None, rastro="", arquivo=None, instancia=None):
        arquivo = arquivo or "controle.py"
        onde = lingua.tr("controle.arquivo_linha", arquivo=arquivo, linha=linha) if linha else arquivo
        super().__init__(f"{onde}{f' ({instancia})' if instancia else ''}: {msg}")
        self.linha, self.rastro, self.arquivo, self.instancia = linha, rastro, arquivo, instancia


ATRASOS = ("logo", "amostra", "tempo")       # atuação em t + Δt (logo), em t + Ts (amostra seguinte) ou em t + τ


# a biblioteca de controle (Marcelo, 06/11: "pwm.py e pwm.c, pi.py e pi.c… ter ali e usar ou não"): módulos prontos, cada
# um em Python e em C com as mesmas contas na mesma ordem (o Comparar Python × C dá igual bit a bit: biblioteca_offline.py);
# o "+ Arquivo" do painel os insere (o .py na visão Python; o par .h/.c na visão C), com os que eles usam (o pll usa o pi)
BIBLIOTECA = AQUI / "biblioteca_controle"
BIB_MODULOS = {"pi": [], "pwm": [], "passa_baixa": [], "rampa": [], "pll": ["pi"], "compensador": []}   # o módulo: os que ele importa


def biblioteca_controle():
    """Os módulos da biblioteca no idioma do pedido: {nome: {"py": {arq: texto}, "c": {arq: texto}, "precisa": [nomes]}}."""
    sufixo = ".en" if lingua.atual() == "en" else ""
    le = lambda m, x: (BIBLIOTECA / f"{m}{sufixo}.{x}").read_text()
    return {m: {"py": {f"{m}.py": le(m, "py")}, "c": {f"{m}.h": le(m, "h"), f"{m}.c": le(m, "c")}, "precisa": precisa}
            for m, precisa in BIB_MODULOS.items()}


def modelo_c():
    """O controle.c de um circuito novo (o modelo, no idioma do pedido): o botão "controle.c" do painel o cria."""
    arq = AQUI / "controle_c" / ("controle_modelo.en.c" if lingua.atual() == "en" else "controle_modelo.c")
    try:
        return arq.read_text()
    except OSError:
        return '#include "maisim_controle.h"\n'


def compara_rodadas(a, b):
    """O "Comparar Python × C" do painel: a maior diferença de cada coluna numérica entre duas rodadas (as do C e do Python
    no mesmo circuito); iguais = bit a bit (o NaN no mesmo lugar conta como igual). Só rodadas da pasta das rodadas."""
    import numpy as np
    arqs = []
    for x in (a, b):
        f = dentro_de(str(x), RODADAS)
        if f is None or not f.is_file() or f.suffix != ".npz":
            raise ErroMotor(lingua.tr("controle.compara_sem_rodada"))
        arqs.append(np.load(f))
    za, zb = arqs
    cols = []
    for k in sorted(set(za.files) & set(zb.files)):
        va, vb = za[k], zb[k]
        if not (np.issubdtype(va.dtype, np.number) and np.issubdtype(vb.dtype, np.number)) or k == "t":
            continue
        mesmo_n = len(va) == len(vb)                     # tamanhos diferentes: diferentes (a sobra não some na comparação; Codex, #225)
        n = min(len(va), len(vb))
        va, vb = va[:n].astype(float), vb[:n].astype(float)
        iguais = mesmo_n and bool(np.array_equal(va, vb, equal_nan=True))
        d = np.abs(va - vb)
        d = d[np.isfinite(d)]
        esc = float(np.nanmax(np.abs(va))) if np.isfinite(va).any() else 0.0
        cols.append({"nome": k, "iguais": iguais, **({} if mesmo_n else {"amostras": [len(za[k]), len(zb[k])]}), "max": float(d.max()) if d.size else 0.0,
                     "rel": float(d.max() / esc) if d.size and esc > 0 else 0.0})
    return {"ok": True, "colunas": cols, "iguais": all(c["iguais"] for c in cols)}


def projeta_controle(pedido, comparar=False):
    """A tela de projeto do controle (projeto_controle.py) com o circuito aberto e o painel guardado; comparar: o degrau da última
    rodada deste circuito contra o calculado."""
    r, c = editor.get("ultimo") if not editor.get("fechado") else None, le_controle()
    dados_ = (r, c, atuadores_disponiveis(r) if r else [], redes_basicas, ts_do_pwm(c.get("parametros") or []), ts_efetivo(c))
    if not comparar:
        return projeto_controle.calcula(pedido, *dados_)
    arq = RAIZ / rodada["arquivo"] if rodada.get("arquivo") and rodada.get("estado") == "fim" else None
    if r is None or arq is None or not arq.is_file() or rodada.get("circuito") != chave_layout():
        raise projeto_controle.erro("sem_rodada")
    return projeto_controle.compara(arq, pedido, *dados_)


def controle_padrao():
    return {"ativo": False, "Ts": 1e-4, "atuacoes": [], "parametros": [], "codigo": modelo_codigo("controle"),
            "atraso": {"modo": "logo", "tempo": 0.0}, "acionamentos": [], "vivos": [],
            "arquivos": modelos_arquivos(), "controladores": [],
            "rede": {"latencia": 0.0}, "c": {"usar": False, "precisao": "double", "arquivos": {}, "sinc_auto": False, "sinc": {}}}


def completa_controle(salvo):
    """Uma configuração guardada: o que faltar vem do padrão, menos os arquivos — um controle de antes dos módulos continua
    como era (sem ganhar o leitura.py e o escrita.py do circuito novo, que o código dele não importa)."""
    if not isinstance(salvo, dict) or "codigo" not in salvo:
        return controle_padrao()
    return {**controle_padrao(), "arquivos": {}, **salvo}


SEM_PAR = re.compile(r"[\ud800-\udfff]")                     # um surrogate sozinho (o JSON aceita "\ud800"; o UTF-8, não)


def texto_limpo(s):
    """Um texto que vai para um arquivo em UTF-8 e para o compile(): o surrogate sozinho vira U+FFFD e o caractere nulo sai."""
    return SEM_PAR.sub("\ufffd", s).replace("\x00", "")


TIPOS_VIVO = ("botao", "chave", "pulso")               # o controle ao vivo: régua (valor contínuo), chave (dois valores), pulso
VIVOS_MAX = 50


def vivo_conferido(q):
    """Um controle ao vivo (Marcelo, 19/12: o V11 do TCA785 num botão, mexido com a simulação rodando): o bloco CONST que ele
    escreve (alvo, o nome do atuador), o tipo e a faixa. botao: valor de min a max, em degraus de passo (0 = contínuo); chave:
    min (desligada) ou max (ligada); pulso: max por "largura" segundos de tempo simulado, depois min. Devolve o controle
    conferido ou a chave do erro (texto em controle.vivo_*)."""
    if not isinstance(q, dict):
        return "controle.vivo_malformado"
    alvo, tipo = q.get("alvo"), q.get("tipo")
    if not isinstance(alvo, str) or not IDENT.match(alvo):
        return "controle.vivo_alvo"
    if tipo not in TIPOS_VIVO:
        return "controle.vivo_tipo"
    vals = {}
    for k, pad in (("min", 0.0), ("max", 1.0), ("passo", 0.0), ("largura", 1e-3)):
        x = q.get(k, pad)
        if isinstance(x, bool) or not isinstance(x, (int, float, str)):
            return "controle.vivo_numeros"
        try:
            x = float(x)
        except (ValueError, OverflowError):
            return "controle.vivo_numeros"
        if not math.isfinite(x):
            return "controle.vivo_numeros"
        vals[k] = x
    if tipo == "botao" and not vals["min"] < vals["max"]:
        return "controle.vivo_faixa"
    if tipo != "botao" and vals["min"] == vals["max"]:
        return "controle.vivo_dois_valores"
    if tipo == "botao" and not 0.0 <= vals["passo"] <= vals["max"] - vals["min"]:
        return "controle.vivo_passo"
    if tipo == "pulso" and not 1e-9 <= vals["largura"] <= 1e3:
        return "controle.vivo_largura"
    un = q.get("unidade", "")
    out = {"alvo": alvo, "tipo": tipo, "min": vals["min"], "max": vals["max"],
           "unidade": texto_limpo(un[:20]) if isinstance(un, str) else ""}
    if tipo == "botao":
        out["passo"] = vals["passo"]
    if tipo == "pulso":
        out["largura"] = vals["largura"]
    return out


def valor_do_vivo(v, x):
    """O valor que o controle ao vivo v aceita mais perto de x: o botão na faixa e no degrau; a chave e o pulso, o mais perto
    dos dois valores (min ou max)."""
    if v["tipo"] != "botao":
        return v["max"] if abs(x - v["max"]) <= abs(x - v["min"]) else v["min"]
    x = min(max(x, v["min"]), v["max"])
    if v.get("passo"):
        x = min(v["min"] + round((x - v["min"]) / v["passo"]) * v["passo"], v["max"])
    return float(x)


# os limites do código do controle, os mesmos ao guardar (confere_controle) e ao abrir: caracteres por arquivo, arquivos .py,
# arquivos .c e .h, e o controle inteiro
ARQ_TAM_MAX, ARQS_PY_MAX, ARQS_C_MAX, CONTROLE_TAM_MAX = 200_000, 1000, 50, 20_000_000
ARQS_C_DO_MAISIM = ("maisim_controle.h", "maisim_sinais.h", "maisim_sil.c")


def passa_do_limite(d):
    """O que, no controle lido do disco (o JSON), passa dos limites do código: a frase, ou None. O limpa_controle deixaria de
    fora o que passa; sem dizer nada, o circuito abria sem parte do código, e o próximo Salvar o apagava do arquivo."""
    if not isinstance(d, dict):
        return None
    dic = lambda x: x if isinstance(x, dict) else {}
    cod = d.get("codigo") if isinstance(d.get("codigo"), str) else ""
    py = {k: v for k, v in dic(d.get("arquivos")).items() if ARQ_PY.match(k) and k != "controle.py" and isinstance(v, str)}
    em_c = {k: v for k, v in dic(dic(d.get("c")).get("arquivos")).items() if ARQ_C.match(k) and k not in ARQS_C_DO_MAISIM and isinstance(v, str)}
    grandes = [k for k, v in {"controle.py": cod, **py, **em_c}.items() if len(v) > ARQ_TAM_MAX]
    if grandes:
        return lingua.tr("controle.arquivo_grande", arq=", ".join(grandes[:5]) + (", …" if len(grandes) > 5 else ""))
    if len({k.lower() for k in em_c}) > ARQS_C_MAX:
        return lingua.tr("controle.arquivos_c_demais", n=len(em_c), max=ARQS_C_MAX)
    if len(py) > ARQS_PY_MAX:
        return lingua.tr("controle.arquivos_demais")
    if len(cod) + sum(len(v) for v in py.values()) > CONTROLE_TAM_MAX:
        return lingua.tr("controle.controle_grande")
    return None


def confere_limites_do_arquivo(arq_ipes):
    """Antes de abrir um circuito: se o controle salvo com ele passa dos limites, o erro diz qual (nada abre nem muda)."""
    f = arquivo_controle(arq_ipes)
    try:
        d = json.loads(f.read_text())
    except (OSError, ValueError, RecursionError):        # sem controle, ou ilegível: abre com o padrão, como sempre
        return
    motivo = passa_do_limite(d)
    if motivo:
        raise ErroMotor(lingua.tr("controle.nao_abre_limite", nome=Path(arq_ipes).stem, motivo=motivo, arq=f.name), codigo="controle_limite")


def limpa_controle(d):
    """Um controle lido do disco (o <nome>.controle.json ao lado do circuito, que pode ter vindo de outra pessoa, e o
    controle de trabalho): as regras do confere_controle sem recusar — a linha ou a chave que não passa sai, o resto fica,
    e nunca levanta (o circuito abre). Só as chaves conhecidas, números finitos, nomes e tamanhos conferidos; uma chave que
    não veio continua de fora (o completa_controle a completa), então um controle salvo por um MaiSim sai igual."""
    if not isinstance(d, dict) or "codigo" not in d:
        return controle_padrao()
    def numero(x, pad=0.0):                          # um número finito (sem valor: pad), ou None
        x = pad if x is None else x
        if isinstance(x, bool) or not isinstance(x, (int, float, str)):
            return None
        try:
            v = float(x)
        except (ValueError, OverflowError):
            return None
        return v if math.isfinite(v) else None
    lista = lambda x: x if isinstance(x, list) else []
    texto = lambda x, n: texto_limpo(x[:n]) if isinstance(x, str) else ""
    out = {}
    out["codigo"] = texto_limpo(d["codigo"]) if isinstance(d["codigo"], str) and len(d["codigo"]) <= ARQ_TAM_MAX else controle_padrao()["codigo"]
    if "ativo" in d:
        out["ativo"] = bool(d["ativo"])
    if "Ts" in d:
        Ts = numero(d["Ts"], None)
        if Ts is not None and 1e-8 <= Ts <= 1.0:
            out["Ts"] = Ts
    if "atuacoes" in d:
        out["atuacoes"] = [a for a in lista(d["atuacoes"]) if isinstance(a, str) and IDENT.match(a)][:500]
    if "parametros" in d:
        pars, vistos = [], set()
        for q in lista(d["parametros"])[:200]:
            nome = q.get("nome").strip() if isinstance(q, dict) and isinstance(q.get("nome"), str) else ""
            valor = numero(q.get("valor")) if nome else None
            if not IDENT.match(nome) or nome == "Ts" or nome in vistos or valor is None:
                continue
            vistos.add(nome)
            pars.append({"nome": nome, "valor": valor, **({"unidade": texto(q["unidade"], 20)} if "unidade" in q else {})})
        out["parametros"] = pars
    if "atraso" in d:
        at = d["atraso"] if isinstance(d["atraso"], dict) else {}
        tau = numero(at.get("tempo"))
        out["atraso"] = {"modo": at.get("modo") if at.get("modo") in ATRASOS else "logo",
                         "tempo": tau if tau is not None and 0.0 <= tau <= 1.0 else 0.0}
    if "acionamentos" in d:
        acs = []
        for q in lista(d["acionamentos"])[:500]:
            alvo = q.get("alvo") if isinstance(q, dict) and isinstance(q.get("alvo"), str) else ""
            tipo, _, nome = alvo.partition(":")
            t_ac, v_ac = (numero(q.get("t")), numero(q.get("valor"))) if alvo else (None, None)
            if tipo in ("CONST", "p") and IDENT.match(nome) and t_ac is not None and 0.0 <= t_ac < 1e3 and v_ac is not None:
                acs.append({"t": t_ac, "alvo": alvo, "valor": v_ac})
        out["acionamentos"] = sorted(acs, key=lambda q: q["t"])
    if "vivos" in d:
        vivos = []
        for q in lista(d["vivos"])[:VIVOS_MAX]:
            v = vivo_conferido(q)
            if isinstance(v, dict) and not any(x["alvo"] == v["alvo"] for x in vivos):
                vivos.append(v)
        out["vivos"] = vivos
    if d.get("projeto"):                                 # as escolhas da tela de projeto (cruzamento, margem, a planta digitada)
        out["projeto"] = projeto_controle.limpa(d["projeto"])
    arqs = {}
    if "arquivos" in d:
        total = len(out["codigo"])
        for k, v in (d["arquivos"] if isinstance(d["arquivos"], dict) else {}).items():
            if ARQ_PY.match(k) and k != "controle.py" and isinstance(v, str) and len(v) <= ARQ_TAM_MAX and len(arqs) < ARQS_PY_MAX \
                    and total + len(v) <= CONTROLE_TAM_MAX:
                arqs[k] = texto_limpo(v)
                total += len(v)
        out["arquivos"] = arqs
    if "controladores" in d:
        ctls = []
        for q in lista(d["controladores"])[:500]:
            if not isinstance(q, dict):
                continue
            nome, arq = q.get("nome", ""), q.get("arquivo", "controle.py")
            nome = nome.strip() if isinstance(nome, str) else ""
            if not IDENT.match(nome) or not isinstance(arq, str) or (arq != "controle.py" and arq not in arqs) \
                    or any(x["nome"] == nome for x in ctls):
                continue
            nomes = lambda k, rx: list(dict.fromkeys(x for x in lista(q.get(k)) if isinstance(x, str) and rx.match(x)))[:500]
            todas, subs = bool(q.get("todas")), nomes("subcircuitos", NOME)
            if todas and subs:
                continue
            ctls.append({"nome": nome, "arquivo": arq, "todas": todas, "medidas": [] if todas else nomes("medidas", NOME_SINAL),
                         "atuacoes": nomes("atuacoes", NOME_SINAL), "subcircuitos": subs})
        out["controladores"] = ctls
    if "rede" in d:
        rede = d["rede"] if isinstance(d["rede"], dict) else {}
        lat = numero(rede.get("latencia"))
        out["rede"] = {"latencia": lat if lat is not None and 0.0 <= lat <= 1.0 else 0.0}
    if "c" in d:
        cc = d["c"] if isinstance(d["c"], dict) else {}
        arqs_c = {}
        for k, v in (cc.get("arquivos") if isinstance(cc.get("arquivos"), dict) else {}).items():
            if ARQ_C.match(k) and k not in ARQS_C_DO_MAISIM and isinstance(v, str) \
                    and len(v) <= ARQ_TAM_MAX and len(arqs_c) < ARQS_C_MAX and not any(a.lower() == k.lower() for a in arqs_c):
                arqs_c[k] = texto_limpo(v)
        sinc = cc.get("sinc") if isinstance(cc.get("sinc"), dict) else {}
        out["c"] = {**({"usar": bool(cc["usar"])} if "usar" in cc else {}),
                    **({"precisao": "float" if cc["precisao"] == "float" else "double"} if "precisao" in cc else {}),
                    **({"arquivos": arqs_c} if "arquivos" in cc else {}),
                    **({"sinc_auto": bool(cc["sinc_auto"])} if "sinc_auto" in cc else {}),
                    **({"sinc": {"py": texto(sinc.get("py"), 40), "c": texto(sinc.get("c"), 40), "ok": bool(sinc.get("ok"))}
                        if sinc else {}} if "sinc" in cc else {})}
    return completa_controle(out)


def canon_controle(c):
    """O controle com os modelos intocados (em qualquer idioma) no português: para comparar sem o idioma contar."""
    return {**c, "codigo": canon_codigo(c.get("codigo")),
            "arquivos": {k: canon_codigo(v) for k, v in (c.get("arquivos") or {}).items()}}


# os exemplos (exemplos/, do repositório) nos dois idiomas: ao lado do <nome>.controle.json e do <nome>.scope.json (que
# ficam como sempre), o <nome>.controle.en.json ({"codigo": {"controle.py": "…"}}: o código com os comentários traduzidos)
# e o <nome>.scope.en.json ({"titulos": {"título em pt": "em inglês"}}: os do layout do scope). Valem só ao abrir da pasta
# dos exemplos, no idioma do pedido; a cópia salva fica no idioma em que o exemplo foi aberto
def traducao_exemplo(arq, l=None):
    """A tradução de um arquivo de ao lado (arq: o <nome>.controle.json ou o .scope.json) de um exemplo, no idioma l (o do
    pedido): {} fora dos exemplos, em português ou sem tradução."""
    l = l or lingua.atual()
    try:
        if l == "pt" or Path(arq).resolve().parent != MODELOS.resolve():
            return {}
        t = json.loads(Path(arq).with_suffix(f".{l}.json").read_text())
    except (OSError, ValueError):
        return {}
    return t if isinstance(t, dict) else {}


def controle_do_arquivo(arq_ipes):
    """O controle salvo ao lado do .ipes, como a abertura o carrega (completa_controle: um controle de antes dos módulos fica
    como era; um exemplo, no idioma do pedido); sem arquivo (ou ilegível), o padrão. O código traduzido só entra se for o
    mesmo código do original (só os comentários mudam): uma tradução atrasada em relação ao código não roda — fica o original."""
    f = arquivo_controle(arq_ipes)
    try:
        d = json.loads(f.read_text())
    except (OSError, ValueError, RecursionError):   # RecursionError: um JSON aninhado demais
        return controle_padrao()
    cod = traducao_exemplo(f).get("codigo")
    if isinstance(d, dict) and isinstance(cod, dict) and cod:
        troca = lambda arq, orig: cod[arq] if isinstance(orig, str) and isinstance(cod.get(arq), str) and lingua.mesmo_codigo(orig, cod[arq]) else orig
        d = dict(d)
        if "codigo" in d:
            d["codigo"] = troca("controle.py", d["codigo"])
        if isinstance(d.get("arquivos"), dict):
            d["arquivos"] = {k: troca(k, v) for k, v in d["arquivos"].items()}
        cc = d.get("c")                                  # os .c/.h do exemplo: a mesma regra (o código igual, só os comentários mudam)
        if isinstance(cc, dict) and isinstance(cc.get("arquivos"), dict):
            troca_c = lambda arq, orig: cod[arq] if isinstance(orig, str) and isinstance(cod.get(arq), str) and \
                sem_comentario_c(orig) == sem_comentario_c(cod[arq]) else orig
            d["c"] = {**cc, "arquivos": {k: troca_c(k, v) for k, v in cc["arquivos"].items()}}
    return limpa_controle(d)                             # o arquivo pode ter vindo de outra pessoa: conferido ao abrir


def sem_comentario_c(txt):
    """O C sem os comentários (/* … */ e // …) e sem os espaços: para ver se a tradução de um exemplo é o mesmo código."""
    sem = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", txt, flags=re.S))
    return re.sub(r"\s+", "", sem)


# Vários controladores (passo 1 do controle distribuído): além do controle.py, outros arquivos .py ("arquivos"); cada
# controlador da lista ("controladores") tem um arquivo, as medidas que lê e as atuações que escreve — ou vale em
# subcircuitos: uma instância por subcircuito, com a visão dele sem o prefixo (o mesmo código para todos). Eles conversam
# por mensagens (envia/recebe) com a latência da rede ("rede"). Sem controladores na lista: controle.py vê tudo (o de sempre).
# um nome de arquivo do controle: simples (aux.py e afins valem: o Windows de hoje os grava como arquivos comuns)
ARQ_PY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,40}\.py\Z")
ARQ_C = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,40}\.[ch]\Z")   # o controle em C (o SIL: controle_worker_c.py)
NOME_SINAL = re.compile(r"^[A-Za-z0-9_]{1,80}\Z")


def enxuga_controladores(c):
    """Só o controle.py na lista ("controle", sem subcircuitos): é o de sempre — lê todas as medidas e escreve as atuações
    marcadas. A lista volta vazia: um controlador só não tem por que ler menos (e uma página desatualizada que grave a lista
    com ele lendo nada não quebra o controle)."""
    cs = c.get("controladores") or []
    if len(cs) == 1 and cs[0]["nome"] == "controle" and cs[0]["arquivo"] == "controle.py" and not cs[0]["subcircuitos"]:
        c["controladores"] = []
    return c


def arquivos_de(c):
    """Os arquivos do controle: {nome.py: código}, o controle.py primeiro."""
    return {"controle.py": c["codigo"], **{k: v for k, v in (c.get("arquivos") or {}).items() if k != "controle.py"}}


def arquivos_controladores(c):
    """Os .py que rodam como controlador (um processo cada): os da lista; sem lista, só o controle.py (o de sempre)."""
    return {q["arquivo"] for q in c.get("controladores") or []} or {"controle.py"}


def modulos_de(c):
    """Os módulos: todo .py da árvore que não é código de controlador (nem o controle.py). Quem importa chama, no processo
    dele e na mesma amostra (sem atraso); cada controlador tem a sua cópia (sem memória comum)."""
    ctl = arquivos_controladores(c)
    return {k: v for k, v in arquivos_de(c).items() if k not in ctl and k != "controle.py"}


# os riscos do fluxo de arquivos (pedido de Marcelo: "vamos só alertar aos riscos"): erros impedem rodar (o import falharia
# ou o nome esconde um módulo do Python); avisos ficam na tela (módulo que ninguém importa, ciclo, módulo com cara de
# controlador, o mesmo módulo em dois controladores)
NOMES_RESERVADOS = set(sys.stdlib_module_names) | {"numpy", "scipy", "controle", "controle_worker", "scope", "envia", "recebe"}


def _importavel(nome):
    """Um módulo do Python ou instalado (fora a pasta do MaiSim, que o processo do controle não enxerga)."""
    if nome in sys.stdlib_module_names:
        return True
    import importlib.util
    try:
        spec = importlib.util.find_spec(nome)
    except (ImportError, ValueError):
        return False
    # nem o simu/ nem o config/ (o lingua, o ler_config): o processo do controle não os enxerga como módulos do usuário
    return bool(spec) and not (spec.origin and Path(spec.origin).resolve().parent in (AQUI.resolve(), (RAIZ / "config").resolve()))


def ordem_do_fluxo(arqs, mods, ctl, imports):
    """A ordem de uma amostra, como num DSP (pedido de Marcelo, 19/10: "um padrão de como cada .py conversa, na ordem
    certa; o Claude manjar disso e sempre corrigir"): no passo() de cada controlador, leitura.passo() é a 1ª chamada de
    módulo e escrita.passo() a última, e o return devolve o que o escrita devolveu; todo módulo chamado no passo() é
    iniciado no iniciar(). Avisos (a tela e o CONTEXTO.md do Claude mostram)."""
    import ast
    avisos = []
    for arq in sorted(ctl & set(arqs)):
        try:
            arv = ast.parse(arqs[arq])
        except (SyntaxError, ValueError):
            continue
        nomes_mod = {n for n, _ in imports.get(arq, []) if n + ".py" in mods}
        funcs = {f.name: f for f in arv.body if isinstance(f, ast.FunctionDef)}
        def chamadas(fn, metodo):
            out = []
            for n in ast.walk(fn):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == metodo \
                        and isinstance(n.func.value, ast.Name) and n.func.value.id in nomes_mod:
                    out.append((n.lineno, n.col_offset, n.func.value.id, n))
            return sorted(out, key=lambda x: (x[0], x[1]))
        passo = funcs.get("passo")
        if not passo:
            continue
        cs = chamadas(passo, "passo")
        ordem = [x[2] for x in cs]
        if "leitura" in ordem and ordem[0] != "leitura":
            avisos.append(lingua.tr("controle.leitura_primeiro", arq=arq, linha=cs[0][0], mod=ordem[0]))
        if "escrita" in ordem:
            if ordem[-1] != "escrita":
                avisos.append(lingua.tr("controle.escrita_por_ultimo", arq=arq, linha=cs[-1][0], mod=ordem[-1]))
            chamada = next(x[3] for x in reversed(cs) if x[2] == "escrita")
            ligados = {t.id for n in ast.walk(passo) if isinstance(n, ast.Assign) and n.value is chamada for t in n.targets if isinstance(t, ast.Name)}
            rets = [n for n in ast.walk(passo) if isinstance(n, ast.Return) and n.value is not None]
            if not rets or not all(r.value is chamada or (isinstance(r.value, ast.Name) and r.value.id in ligados) for r in rets):
                avisos.append(lingua.tr("controle.return_escrita", arq=arq))
        ini = funcs.get("iniciar")
        iniciados = {x[2] for x in chamadas(ini, "iniciar")} if ini else set()
        for m in sorted(set(ordem)):
            tem_iniciar = any(isinstance(f, ast.FunctionDef) and f.name == "iniciar" for f in (ast.parse(mods[m + ".py"]).body if _sintaxe_ok(mods[m + ".py"]) else []))
            if tem_iniciar and m not in iniciados:
                avisos.append(lingua.tr("controle.iniciar_modulo", arq=arq, m=m))
    return avisos


def _sintaxe_ok(cod):
    try:
        compile(cod, "x", "exec", flags=0x400, dont_inherit=True)
        return True
    except (SyntaxError, ValueError):   # ValueError: um caractere nulo (Python 3.10, 3.11)
        return False


def analisa_modulos(c):
    import ast
    arqs, mods, ctl = arquivos_de(c), modulos_de(c), arquivos_controladores(c)
    erros, avisos, imports = [], [], {}
    for k in mods:
        if k[:-3] in NOMES_RESERVADOS:
            erros.append({"arquivo": k, "linha": 1, "coluna": 1, "msg": lingua.tr("controle.nome_reservado", nome=k[:-3])})
    for arq, cod in arqs.items():
        try:
            arv = ast.parse(cod)
        except (SyntaxError, ValueError):
            continue
        im = []
        for n in ast.walk(arv):
            if isinstance(n, ast.Import):
                im += [(a.name.split(".")[0], n.lineno) for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                im.append((n.module.split(".")[0], n.lineno))
        imports[arq] = im
        for nome, lin in im:
            if nome + ".py" in ctl and nome + ".py" != arq:
                erros.append({"arquivo": arq, "linha": lin, "coluna": 1, "msg": lingua.tr("controle.import_controlador", nome=nome)})
            elif nome + ".py" not in mods and not _importavel(nome):
                erros.append({"arquivo": arq, "linha": lin, "coluna": 1, "msg": lingua.tr("controle.import_nao_ha", nome=nome)})
        if arq in mods:
            f = next((n for n in arv.body if isinstance(n, ast.FunctionDef) and n.name == "passo"), None)
            if f and [a.arg for a in f.args.args] == ["t", "m", "p", "e"]:
                avisos.append(lingua.tr("controle.modulo_com_passo", arq=arq))
    avisos += ordem_do_fluxo(arqs, mods, ctl, imports)
    filhos = {a: [n + ".py" for n, _ in imports.get(a, []) if n + ".py" in mods] for a in arqs}
    alcance, fila = set(), [a for a in ctl if a in arqs]
    while fila:
        for m in filhos.get(fila.pop(), []):
            if m not in alcance:
                alcance.add(m); fila.append(m)
    avisos += [lingua.tr("controle.modulo_sem_import", k=k) for k in mods if k not in alcance]
    ciclos, cor = set(), {}
    def anda(a, pilha):
        cor[a] = 1
        for m in filhos.get(a, []):
            if cor.get(m) == 1:
                ciclos.add(" → ".join(pilha[pilha.index(m):] + [m]))
            elif not cor.get(m):
                anda(m, pilha + [m])
        cor[a] = 2
    for k in mods:
        if not cor.get(k):
            anda(k, [k])
    avisos += [lingua.tr("controle.import_ciclo", ciclo=x) for x in sorted(ciclos)]
    if len(ctl) > 1:
        for m in mods:
            quem = sorted(a for a in ctl if m in filhos.get(a, []))
            if len(quem) > 1:
                avisos.append(Aviso(lingua.tr("controle.importado_compartilhado", m=m, quem=", ".join(quem)), "importado_compartilhado"))
    return erros, avisos


# o PWM do controle como no ePWM de um DSP: os registradores são parâmetros do painel (nomes do C2000), e o período da
# interrupção sai deles. Período do PWM: 2·TBPRD/f_clk no sobe-desce (CTRMODE 2), (TBPRD + 1)/f_clk no crescente ou no
# decrescente (CTRMODE 0 ou 1); a interrupção a cada período (INTSEL 1: CTR = 0; 2: CTR = PRD) ou nos dois (3): o período/2
REGISTRADORES_PWM = ("f_clk", "TBPRD", "CTRMODE", "SHDWAMODE", "INTSEL", "DB", "TBPHS")
# no Exportar C, o que o pwm_pulsos do SIL vira no alvo (o CMPA no periférico de PWM)
CHAVE_PWM_REGS = {"c2000": "exporta.pwm_regs_c2000", "stm32": "exporta.pwm_regs_stm32"}


def ts_do_pwm(parametros):
    """O Ts amarrado aos registradores do PWM ({ts, periodo, f_pwm, ctrmode, intsel}), ou None se o painel não tem f_clk e
    TBPRD (o Ts digitado vale)."""
    v = {q["nome"]: float(q["valor"]) for q in parametros if q.get("nome") in REGISTRADORES_PWM}
    if "f_clk" not in v or "TBPRD" not in v or not (v["f_clk"] > 0 and v["TBPRD"] >= 1):
        return None
    ctrmode, intsel = int(v.get("CTRMODE", 2)), int(v.get("INTSEL", 1))
    periodo = (2 * v["TBPRD"] if ctrmode == 2 else v["TBPRD"] + 1) / v["f_clk"]
    return {"ts": periodo / 2 if intsel == 3 else periodo, "periodo": periodo, "f_pwm": 1 / periodo, "ctrmode": ctrmode, "intsel": intsel}


def ts_efetivo(c):
    """O Ts do controle: o dos registradores do PWM, se o painel os tem; senão, o digitado."""
    am = ts_do_pwm(c.get("parametros") or [])
    return am["ts"] if am else c["Ts"]


def sinais_do_c(c, r):
    """Os nomes do maisim_sinais.h, na ordem do painel: as medidas "→ Controle", os parâmetros (e o Ts) e as atuações marcadas."""
    nomes_p = [q["nome"] for q in c["parametros"]]
    return {"m": [k for _, k in sinais_da_rodada(r, "controle")] if r else [], "p": nomes_p + ["Ts"] + ([] if "dt" in nomes_p else ["dt"]),
            "u": list(c["atuacoes"])}


def raiz_c(arq):
    """O arquivo em C de um controlador: o nome do .py dele (controle.py → controle.c, aquisicao.py → aquisicao.c)."""
    return arq[:-3] + ".c" if arq.endswith(".py") else arq


def instancias_controle(c, r):
    """Os controladores como instâncias para o processo do controle: (instâncias, erros, avisos). Sem controladores na
    lista, um só: controle.py, com todas as medidas e as atuações marcadas (o de sempre). Num controlador que vale em
    subcircuitos, uma instância por subcircuito ("<controlador>_<prefixo>"), que lê as medidas e escreve as atuações
    marcadas de dentro dele com o nome sem o prefixo; as medidas e atuações da lista dele valem com o nome do circuito.
    Rodando em C, os mesmos controladores, cada um no .c com o nome do .py dele (instancias_c)."""
    insts, erros, avisos = instancias_py(c, r)
    if (c.get("c") or {}).get("usar"):
        return instancias_c(c, r, insts, erros, avisos)
    return insts, erros, avisos


def instancias_c(c, r, insts, erros, avisos):
    """O controle em C (o SIL), com os mesmos controladores do Python (nomes, medidas, atuações, subcircuitos, a rede): cada
    um compila o .c dele (raiz_c) com os módulos (os .c e .h que não são de nenhum controlador: um leitura.c usado por
    dois DSPs entra nos dois, e cada um roda a sua cópia) e um maisim_sinais.h só com as medidas e as atuações dele."""
    cc, arqs = c["c"], dict((c["c"].get("arquivos") or {}))
    raizes = {raiz_c(i["arquivo"]) for i in insts} | {"controle.c"}   # o controle.c é sempre de um controlador (o de sempre)
    modulos = {k: v for k, v in arqs.items() if k not in raizes}
    glob, out = sinais_do_c(c, r), []
    for i in insts:
        arq = raiz_c(i["arquivo"])
        if arq not in arqs:
            erros.append(lingua.tr("controle.c_sem_arquivo") if arq == "controle.c" and not c.get("controladores")
                         else lingua.tr("controle.c_falta_raiz", arq=arq, nome=i["nome"], py=i["arquivo"]))
            continue
        out.append({**i, "arquivo": arq, "codigo": arqs[arq], "linguagem": "c", "arquivos_c": {arq: arqs[arq], **modulos},
                    "precisao": cc.get("precisao", "double"), "modulos": {}, "outros": [],
                    "sinais": {"m": glob["m"] if i["medidas"] is None else list(i["medidas"]), "p": glob["p"],
                               "u": glob["u"] if i["atuacoes"] is None else list(i["atuacoes"])}})
    return out, erros, avisos


# o "Exportar C" (Marcelo, 06/11: "bota o seletor + exportar C2000"): o mesmo C do SIL, empacotado para o alvo
DIR_EXPORTA = Path(sinais_c.DIR_C) / "exportar"
ALVOS_EXPORTA = {"c2000": "TI C2000", "stm32": "STM32", "simulink": "Simulink / OPAL-RT (S-function)", "typhoon": "Typhoon HIL",
                 "plecs": "PLECS", "fpga_hls": "FPGA (Vitis HLS)"}
INCLUDE_LOCAL = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"]+)"[ \t]*\n?', re.M)


def amalgama_c(i, contrato, sinais_h, params_h, alvo_c):
    """O controle num texto só (os blocos de código do Typhoon e do PLECS têm um campo só): os .h do MaiSim e os dos módulos,
    na ordem dos #include (quem é incluído vem antes), depois os .c dos módulos, o do controlador e o maisim_alvo.c, sem
    os #include locais (os de sistema, como o <math.h>, ficam)."""
    arqs = i["arquivos_c"]
    hs = {"maisim_controle.h": contrato.replace('#include "maisim_sinais.h"', sinais_h), "maisim_parametros.h": params_h,
          **{k: v for k, v in arqs.items() if k.endswith(".h")}}
    ordem, vistos = [], set()

    def visita(h):
        if h in vistos or h not in hs:
            return
        vistos.add(h)
        for dep in INCLUDE_LOCAL.findall(hs[h]):
            visita(dep)
        ordem.append(h)
    for h in ["maisim_controle.h", "maisim_parametros.h", *sorted(hs)]:
        visita(h)
    cs = [(k, arqs[k]) for k in sorted(arqs) if k.endswith(".c") and k != i["arquivo"]] + [(i["arquivo"], arqs[i["arquivo"]]), ("maisim_alvo.c", alvo_c)]
    return "\n".join([f"/* ---- {h} ---- */\n" + INCLUDE_LOCAL.sub("", hs[h]) for h in ordem] +
                     [f"/* ---- {k} ---- */\n" + INCLUDE_LOCAL.sub("", v) for k, v in cs])


def texto_c(s):
    """Um texto como literal de C ("…", com \\ e \" escapados)."""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def parametros_h(nomes_p, valores):
    """O maisim_parametros.h: o Ts e os valores dos parâmetros do painel, o p[] de partida (na ordem do maisim_sinais.h)."""
    v = lambda n: repr(float(valores.get(n, 0.0)))
    return "\n".join([f"/* {lingua.tr('exporta.param_h')} */", "#ifndef MAISIM_PARAMETROS_H", "#define MAISIM_PARAMETROS_H", "",
                      '#include "maisim_controle.h"', "", f"#define MAISIM_TS {v('Ts')}", "",
                      "static const maisim_real maisim_p_iniciais[MAISIM_N_P] = {",
                      *[f"    [P_{sinais_c.ident(n)}] = {v(n)}," for n in nomes_p], "};", "", "#endif", ""])


def exporta_c(alvo, precisao="float"):
    """O pacote do "Exportar C" (um .zip, em bytes, e o nome dele): uma pasta por controlador (um firmware cada), com o C
    dele e os módulos (os mesmos do SIL), o maisim_controle.h na precisão escolhida, o maisim_sinais.h e o
    maisim_parametros.h dele, o maisim_alvo.c (scope e mensagens), o que é do alvo (alvos/<alvo>/: arquivos_do_alvo) e o
    teste/replay.c (o mesmo controle no PC, a partir de um CSV de medidas); na raiz, o LEIA.md (o comum e o do alvo)."""
    if alvo not in ALVOS_EXPORTA:
        raise ErroMotor(lingua.tr("exporta.alvo", alvo=alvo))
    precisao = "float" if precisao == "float" else "double"
    c = completa_controle(le_controle())
    insts, erros, _ = instancias_controle({**c, "c": {**(c.get("c") or {}), "usar": True}}, editor.get("ultimo"))
    if erros:
        raise ErroMotor(erros[0])
    if not insts:
        raise ErroMotor(lingua.tr("exporta.sem_c"))
    en = lingua.atual() == "en"
    le = lambda arq: (DIR_EXPORTA / (arq.replace(".", ".en.", 1) if en else arq)).read_text()
    circuito = Path(editor.get("aberto") or "circuito").stem
    pasta = re.sub(r"[^\w\-]", "_", circuito) + "_" + alvo
    valores = {q["nome"]: q["valor"] for q in c["parametros"]} | {"Ts": ts_efetivo(c)}
    valores.setdefault("dt", float(((editor.get("ultimo") or {}).get("simulacao") or {}).get("dt") or 1e-6))   # o passo do SIL
    contrato = (Path(sinais_c.DIR_C) / "maisim_controle.h").read_text().replace("#define MAISIM_REAL double", f"#define MAISIM_REAL {precisao}")
    grupos = {}                                         # o controlador (as instâncias de um subcircuito: o mesmo código)
    for i in insts:
        grupos.setdefault((i.get("p") or {}).get("controlador") or i["nome"], i)
    buf, lista = io.BytesIO(), []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, i in grupos.items():
            d, m, u = f"{pasta}/{nome}/", i["sinais"]["m"], i["sinais"]["u"]
            for arq, cod in i["arquivos_c"].items():
                z.writestr(d + arq, cod)
            z.writestr(d + "maisim_controle.h", contrato)
            z.writestr(d + "maisim_sinais.h", sinais_c.gera_sinais_h(i["sinais"]))
            z.writestr(d + "maisim_parametros.h", parametros_h(i["sinais"]["p"], valores))
            z.writestr(d + "maisim_alvo.c", le("maisim_alvo.c"))
            for arq, cod in arquivos_do_alvo(alvo, le, i, m, u, c["Ts"], contrato, valores).items():
                z.writestr(d + arq, cod)
            z.writestr(d + "teste/replay.c", le("replay.c").replace("{{NOMES_M}}", ", ".join(map(texto_c, m)) or "0")
                       .replace("{{NOMES_U}}", ", ".join(map(texto_c, u)) or "0").replace("{{N_M_CSV}}", str(len(m))))
            lista.append(lingua.tr("exporta.leia_ctl", nome=nome, arq=i["arquivo"], m=", ".join(m) or "—", u=", ".join(u) or "—"))
        z.writestr(f"{pasta}/LEIA.md", le("LEIA.md").replace("{{CIRCUITO}}", circuito).replace("{{PRECISAO}}", precisao)
                   .replace("{{CONTROLADORES}}", "\n".join(lista)).replace("{{ALVO}}", ALVOS_EXPORTA[alvo])
                   .replace("{{SECAO_ALVO}}", le(f"LEIA_{alvo}.md")))
    return buf.getvalue(), pasta + ".zip"


def arquivos_do_alvo(alvo, le, i, m, u, ts, contrato, valores):
    """O que é do alvo, na pasta do controlador ({caminho: texto}): o esqueleto (c2000, stm32), a S-function (simulink), o
    código para colar no bloco (typhoon, plecs: o controle num texto só) ou a função de topo e o testbench (fpga_hls)."""
    idm, idu = [sinais_c.ident(k) for k in m], [sinais_c.ident(k) for k in u]
    ordem_m, ordem_u = ", ".join(m) or "—", ", ".join(u) or "—"
    if alvo in ("c2000", "stm32"):
        todo_m, todo_u = ("exporta.todo_m", "exporta.todo_u") if alvo == "c2000" else ("exporta.todo_m_stm32", "exporta.todo_u_stm32")
        leit = "\n".join(f"    m[M_{x}] = 0;   /* TODO: {lingua.tr(todo_m, k=k)} */" for k, x in zip(m, idm)) or "    (void)m;"
        esc = "\n".join(f"    if (u[U_{x}] == u[U_{x}]) {{ /* TODO: {lingua.tr(todo_u, k=k, u='U_' + x)} */ }}" for k, x in zip(u, idu)) or "    (void)u;"
        if "TBPRD" in valores and "f_clk" in valores:      # o PWM dos registradores: no alvo, o pwm_pulsos vira o CMPA do periférico
            esc = f"    /* {lingua.tr(CHAVE_PWM_REGS[alvo])} */\n" + esc
        arq = "c2000_isr.c" if alvo == "c2000" else "stm32.c"
        return {f"alvos/{alvo}/{arq}": le(arq).replace("{{LEITURAS}}", leit).replace("{{ESCRITAS}}", esc).replace("{{TS}}", num_txt(ts))}
    if alvo == "simulink":
        return {"alvos/simulink/simulink_sfun.c": le("simulink_sfun.c").replace("{{ORDEM_M}}", ordem_m).replace("{{ORDEM_U}}", ordem_u)}
    if alvo == "fpga_hls":
        return {"alvos/fpga_hls/hls_top.c": le("hls_top.c").replace("{{ORDEM_M}}", ordem_m).replace("{{ORDEM_U}}", ordem_u),
                "alvos/fpga_hls/hls_tb.c": le("hls_tb.c").replace("{{NOMES_M}}", ", ".join(map(texto_c, m)) or "0")
                .replace("{{NOMES_U}}", ", ".join(map(texto_c, u)) or "0").replace("{{N_M_CSV}}", str(len(m)))}
    codigo = amalgama_c(i, contrato, sinais_c.gera_sinais_h(i["sinais"]), parametros_h(i["sinais"]["p"], valores), le("maisim_alvo.c"))
    if alvo == "typhoon":                               # as portas: m_<medida> e u_<atuação> (a medida e a atuação podem ter o mesmo nome)
        lei = "\n".join(f"    maisim_m[M_{x}] = m_{x};" for x in idm)
        esc = "\n".join(f"    u_{x} = maisim_ultima[U_{x}];" for x in idu)
        txt = le("typhoon.txt").replace("{{ENTRADAS}}", ", ".join(f"m_{x}" for x in idm) or "—").replace("{{SAIDAS}}", ", ".join(f"u_{x}" for x in idu) or "—")
        return {"alvos/typhoon/typhoon.txt": txt.replace("{{CODIGO}}", codigo).replace("{{LE_ENTRADAS}}", lei).replace("{{ESCREVE_SAIDAS}}", esc).replace("{{TS}}", num_txt(ts))}
    lei = "\n".join(f"    maisim_m[M_{x}] = InputSignal(0, {k});" for k, x in enumerate(idm))
    esc = "\n".join(f"    OutputSignal(0, {k}) = maisim_ultima[U_{x}];" for k, x in enumerate(idu))
    return {"alvos/plecs/plecs.txt": le("plecs.txt").replace("{{CODIGO}}", codigo).replace("{{LE_ENTRADAS}}", lei).replace("{{ESCREVE_SAIDAS}}", esc)
            .replace("{{N_M}}", str(len(m))).replace("{{N_U}}", str(len(u))).replace("{{ORDEM_M}}", ordem_m).replace("{{ORDEM_U}}", ordem_u).replace("{{TS}}", num_txt(ts))}


def confere_c(c, arqs_c, r, precisao="double"):
    """O C (a proposta da IA) compilado até o objeto, sem rodar: com vários controladores, cada um com os módulos e os
    índices dele (o maisim_sinais.h só com as medidas e as atuações dele). [] ou [{arquivo, linha, coluna, msg}], sem
    repetir o erro de um módulo que entra em dois controladores."""
    if not c.get("controladores"):
        return sinais_c.confere(arqs_c, sinais_do_c(c, r), precisao)
    insts, _, _ = instancias_controle({**c, "c": {**(c.get("c") or {}), "usar": True, "arquivos": arqs_c}}, r)
    erros, feitos, vistos = [], set(), set()
    for i in insts:
        chave = (i["arquivo"], tuple(i["sinais"]["m"]), tuple(i["sinais"]["u"]))   # as instâncias de um subcircuito: uma vez
        if chave in feitos:
            continue
        feitos.add(chave)
        for e in sinais_c.confere(i["arquivos_c"], i["sinais"], precisao):
            if (e["arquivo"], e["linha"], e["msg"]) not in vistos:
                vistos.add((e["arquivo"], e["linha"], e["msg"]))
                erros.append(e)
    return erros


def instancias_py(c, r):
    """As instâncias em Python (instancias_controle)."""
    if not c.get("controladores"):
        return [{"nome": "controle", "arquivo": "controle.py", "codigo": c["codigo"], "medidas": None, "atuacoes": None,
                 "modulos": modulos_de(c), "outros": []}], [], []
    arqs, erros, avisos, out, dono = arquivos_de(c), [], [], [], {}
    entradas = [k for _, k in sinais_da_rodada(r, "controle")] if r else None
    so_scope = so_scope_de(r)
    atu = atuadores_disponiveis(r) if r else []
    marcadas = set(c["atuacoes"])
    for q in c["controladores"]:
        visoes = []
        for sub in q["subcircuitos"]:
            if r is None:
                erros.append(lingua.tr("controle.ctl_subs_sem_edicao", nome=q['nome']))
                break
            fids = [k for k, f in r["folhas"].items() if k != "0" and f["nome"] == sub]
            if not fids:
                erros.append(lingua.tr("controle.ctl_sem_sub", nome=q['nome'], sub=sub))
                continue
            pref = prefixo_sub(sub) + "_"
            med = {k[len(pref):]: k for k in entradas if k.startswith(pref)}
            at = {a["nome"][len(pref):]: a["nome"] for a in atu if a["folha"] == fids[0] and a["nome"] in marcadas and a["nome"].startswith(pref)}
            visoes.append((f"{q['nome']}_{prefixo_sub(sub)}", med, at, {"controlador": q["nome"], "subcircuito": sub}))
        if not q["subcircuitos"]:
            visoes.append((q["nome"], {}, {}, {"controlador": q["nome"]}))
        for nome, med, at, extra in visoes:
            if q.get("todas"):                           # lê todas as medidas do circuito, com o nome dele (como o de sempre)
                med = None
            for k in ([] if med is None else q["medidas"]):
                if entradas is not None and k in so_scope:
                    erros.append(lingua.tr("controle.ctl_le_so_scope", nome=q['nome'], k=k, comp=so_scope[k]))
                elif entradas is not None and k not in entradas:
                    erros.append(lingua.tr("controle.ctl_le_nao_medida", nome=q['nome'], k=k))
                med[k] = k
            for k in q["atuacoes"]:
                if k not in marcadas:
                    erros.append(lingua.tr("controle.ctl_escreve_nao_marcada", nome=q['nome'], k=k))
                at[k] = k
            for k in at.values():
                if k in dono and dono[k] != nome:
                    erros.append(lingua.tr("controle.atuacao_dois_donos", k=k, a=dono[k], b=nome))
                dono.setdefault(k, nome)
            out.append({"nome": nome, "arquivo": q["arquivo"], "codigo": arqs.get(q["arquivo"], ""), "medidas": med, "atuacoes": at, "p": extra,
                        "modulos": modulos_de(c), "outros": sorted(arquivos_controladores(c) - {q["arquivo"]})})
    nomes = [i["nome"] for i in out]
    erros += [lingua.tr("controle.ctl_nome_repetido", nome=n) for n in sorted({x for x in nomes if nomes.count(x) > 1})]
    avisos += [lingua.tr("controle.atuacao_sem_dono", k=k) for k in sorted(marcadas - set(dono))]
    return out, erros, avisos


def verifica_arquivos(c, usados):
    """verifica_codigo de cada arquivo usado (os controladores: sintaxe e passo()) e dos módulos (sintaxe), e os erros do fluxo
    de imports (analisa_modulos): erros ({arquivo, linha, coluna, msg}) impedem rodar; avisos também (sem passo())."""
    erros, avisos, mods = [], [], modulos_de(c)
    for arq, cod in arquivos_de(c).items():
        if arq not in usados and arq not in mods:
            continue
        e_, a_ = verifica_codigo(cod)
        erros += [dict(x, arquivo=arq) for x in e_]
        if arq in usados:
            avisos += [x if arq == "controle.py" else f"{arq}: {x}" for x in a_]
    erros += analisa_modulos(c)[0]
    return erros, avisos


trava_guardados = threading.RLock()        # o controle de trabalho e a aparência: ninguém lê no meio de uma gravação (vinha em branco)


def le_guardado(arq):
    with trava_guardados:
        return json.loads(arquivos.de_novo(arq.read_text))


def grava_guardado(arq, d):
    with trava_guardados:
        arq.parent.mkdir(parents=True, exist_ok=True)
        arquivos.grava(arq, json.dumps(d, ensure_ascii=False, indent=1))


def le_controle():
    try:
        return enxuga_controladores(limpa_controle(le_guardado(CONTROLE)))
    except (OSError, ValueError, RecursionError):
        return controle_padrao()


def grava_controle(c):
    grava_guardado(CONTROLE, c)


editor["controle_id"] = uuid.uuid4().hex   # muda quando o controle de trabalho passa a ser o de outro circuito


def troca_controle(c):
    """O controle de trabalho passa a ser o de outro circuito. A página que ainda mostra o de antes manda ao sair a mudança que
    faltava com o controle_id dele: não é mais o daqui, e ela não cai no circuito novo."""
    with trava_guardados:
        editor["controle_id"] = uuid.uuid4().hex
        grava_controle(c)


def arquivo_controle(arq_ipes):
    arq_ipes = Path(arq_ipes)
    return arq_ipes.with_name(arq_ipes.stem + ".controle.json")


def controle_em_uso(c):
    return bool(c["ativo"] or c["atuacoes"] or c["parametros"] or c.get("acionamentos") or c.get("vivos") or canon_codigo(c["codigo"]) != MODELOS_CODIGO["controle"]["pt"]
                or arquivos_em_uso(c.get("arquivos") or {}) or c.get("controladores") or (c.get("c") or {}).get("arquivos"))


def arquivos_em_uso(arqs):
    """Os arquivos do controle além do controle.py contam como uso só se não forem os modelos que todo circuito novo já
    traz (leitura.py e escrita.py intocados, em qualquer idioma: modelos_arquivos); antes, um circuito novo parecia ter
    sempre um controle sem salvar (o MaiSim perguntava por ele ao fechar, e o lançador deixava o Gecko no ar)."""
    modelos = {f"{k}.py": MODELOS_CODIGO[k]["pt"] for k in ("leitura", "escrita")}
    return set(arqs) - set(modelos) != set() or any(canon_codigo(v) != modelos[k] for k, v in arqs.items() if k in modelos)


# ---------------------------------------------------------------- o código de controle de outra pessoa
# Um circuito compartilhado com você (Compartilhados comigo) pode trazer código de controle, e ele roda neste computador
# com as suas permissões (o processo do controle não é uma caixa fechada). Antes de qualquer caminho que o roda (simular com
# o controle ligado, o "testar" do painel, o teste e o modo autônomo da IA), confere_de_fora recusa com o código
# "confirmar_controle" (o dono e a digital do conteúdo) até a pessoa confirmar ESTE conteúdo: a página pergunta, manda a
# confirmação (/editor/controle/confiar) e repete o pedido. Uma vez por versão: outra digital (uma versão nova baixada, ou
# o código mudou) pergunta de novo. A pergunta segue o CONTEÚDO, não a pasta: a digital do código que desceu ou abriu de um
# compartilhado fica anotada como de fora (COMP.anota_de_fora) até ser confirmada, então o "Salvar uma cópia" nos seus
# circuitos, o "as duas" do conflito, o .msd exportado e importado e o controle de trabalho que fica sem circuito aberto
# (o Gecko caiu) continuam perguntando. O que a pessoa edita e guarda pela página a partir de um código já confirmado (ou
# dos modelos, se o novo não é o de uma versão de fora) é dela: a digital nova fica confirmada; a partir de um não
# confirmado, a nova também fica de fora (segue_confianca). O online pergunta também (o código roda na máquina da sessão,
# mas com o que a pessoa guardou lá). Os seus circuitos e os exemplos: nada muda.
_CANON_C = {}


def canon_c(arqs):
    """Os .c/.h com o controle.c modelo intocado (em qualquer idioma) no português."""
    if not _CANON_C:
        for nome in ("controle_modelo.c", "controle_modelo.en.c"):
            try:
                _CANON_C[(AQUI / "controle_c" / nome).read_text().strip()] = (AQUI / "controle_c" / "controle_modelo.c").read_text()
            except OSError:
                pass
    return {k: (_CANON_C.get(v.strip(), v) if k == "controle.c" and isinstance(v, str) else v) for k, v in (arqs or {}).items()}


def digital_controle(c):
    """sha256 do que roda: os .py (o controle.py, os controladores e os módulos) e os .c/.h; os modelos intocados em
    qualquer idioma contam como o português (trocar o idioma não pergunta de novo)."""
    cc = canon_controle(c)
    corpo = {"py": arquivos_de(cc), "c": canon_c((cc.get("c") or {}).get("arquivos"))}
    return hashlib.sha256(json.dumps(corpo, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def tem_codigo(c):
    """O controle tem código de alguém (não só os modelos que todo circuito novo traz, o controle.c do botão também)?"""
    c_arqs = canon_c((c.get("c") or {}).get("arquivos"))
    so_modelo_c = set(c_arqs) <= {"controle.c"} and all(v in _CANON_C.values() for v in c_arqs.values())
    return bool(canon_codigo(c.get("codigo")) != MODELOS_CODIGO["controle"]["pt"] or arquivos_em_uso(c.get("arquivos") or {})
                or not so_modelo_c)


def origem_de_fora():
    """O circuito aberto é a cópia de um compartilhado (COMP.origem: {chave, id, dono, nome})? Senão None."""
    if not editor.get("aberto") or globals().get("COMP") is None:
        return None
    return COMP.origem(RAIZ / editor["aberto"])


def pendente_de_fora(c):
    """O código c é de outra pessoa e a conta de agora não o confirmou? (dono, digital, nome do circuito) ou None. Aberto
    um compartilhado: o registro dele decide. Fora dele (um circuito seu, nenhum aberto): a digital anotada como de fora."""
    if globals().get("COMP") is None or not tem_codigo(c):
        return None
    d = digital_controle(c)
    o = origem_de_fora()
    if o:
        return None if COMP.confiado(o, d) else (o["dono"], d, o["nome"])
    dono = COMP.de_fora(d)
    if dono is None or de_exemplo(d):                    # o código de um exemplo do MaiSim, igual: não é de outra pessoa
        return None
    return dono, d, Path(editor.get("aberto") or "").stem


def de_exemplo(d):
    """A digital d é a do controle de um exemplo do MaiSim (o original ou como ele abre no idioma de agora)? Alguém que
    compartilha um exemplo sem mudar o código não faz as cópias que a pessoa tem desse exemplo perguntarem."""
    for f in MODELOS.glob("*.ipes"):
        a = arquivo_controle(f)
        if not a.exists():
            continue
        try:
            original = limpa_controle(json.loads(a.read_text(encoding="utf-8")))
        except (OSError, ValueError, RecursionError):
            original = None
        if any(c is not None and digital_controle(c) == d for c in (original, controle_do_arquivo(f))):
            return True
    return False


def confere_de_fora(c):
    """Antes de rodar o código de controle c (o de trabalho): o de outra pessoa só com a confirmação deste conteúdo; senão
    ErroMotor 409 "confirmar_controle" (dono, digital, circuito)."""
    p = pendente_de_fora(c)
    if not p:
        return
    o = origem_de_fora()
    if o:
        COMP.anota_de_fora(p[1], p[0])                     # (uma cópia salva daqui a pouco nos seus continua perguntando)
    dono = p[0] or lingua.tr("controle.de_fora_alguem")
    raise ErroMotor(lingua.tr("controle.de_fora_confirmar", dono=dono), codigo="confirmar_controle", dono=dono, digital=p[1], circuito=p[2])


def anota_se_de_fora(arq_ipes, c):
    """O controle c, do arquivo arq_ipes (aberto ou que acabou de descer): se o arquivo é a cópia de um compartilhado e c
    tem código que a conta não confirmou, a digital fica anotada como de fora (segue o conteúdo aonde ele for)."""
    if globals().get("COMP") is None:
        return
    o = COMP.origem(arq_ipes)
    if o and tem_codigo(c):
        d = digital_controle(c)
        if not COMP.confiado(o, d):
            COMP.anota_de_fora(d, o["dono"])


def confia_de_fora(digital):
    """A página confirmou: só a digital do controle de trabalho de agora (se mudou no meio, a pergunta volta)."""
    c = le_controle()
    p = pendente_de_fora(c)
    if not p:
        return {"confiado": False}
    if str(digital or "") != p[1]:
        confere_de_fora(c)                                 # o conteúdo mudou depois da pergunta: pergunta de novo (409)
    COMP.confia(origem_de_fora(), p[1])
    return {"confiado": True}


def segue_confianca(antes, depois):
    """A pessoa guardou o controle pela página. A partir de um conteúdo confirmado, ou só dos modelos (e o novo não é o de
    uma versão de fora, como uma aba velha que guarda o código do dono), o novo é dela: num compartilhado aberto, fica
    confirmado. A partir de um de fora não confirmado, o novo também fica de fora (editar o código de outra pessoa não o
    confirma, nem num circuito seu)."""
    if globals().get("COMP") is None or not tem_codigo(depois):
        return
    da, dd = digital_controle(antes), digital_controle(depois)
    if da == dd:
        return
    p = pendente_de_fora(antes)
    o = origem_de_fora()
    if p:
        COMP.anota_de_fora(dd, p[0])
    elif o and COMP.de_fora(dd) is None:
        COMP.confia(o, dd)


def arred(x):
    """Arredonda como o Math.round da tela (meio para cima): o painel e a rodada contam os mesmos passos."""
    return int(math.floor(x + 0.5))


def passos_de_atraso(atraso, nTs, dt):
    """d, em passos de Δt, entre a amostra e o instante em que o circuito sente a atuação: 1 ≤ d ≤ n (até uma amostra).
    A escrita de cada atuação acontece antes do passo k·n + d − (atraso do Gecko até o destino dela: 0 para chave direto
    no GATE, 1 para fonte, + 1 com bloco no meio; ver destinos_controle)."""
    modo = atraso.get("modo", "logo")
    if modo == "amostra":
        return nTs
    if modo == "tempo":
        return min(nTs, max(1, arred(float(atraso.get("tempo", 0.0)) / dt)))
    return 1


# aparência dos medidores, ao lado do .ipes (<nome>.aparencia.json, como o controle): {"cores": {canal: "#rrggbb"},
# "pontas": {canal: {"+": componente, "-": componente}}} — a cor do canal (borda das marcas e meta da rodada) e em que
# componente ficam as pontas de prova do voltímetro, como se põe a ponteira no terminal de verdade (sem ponta escolhida, a
# marca vai no primeiro ponto do nó). Lê também o <nome>.cores.json antigo.
APARENCIA = ESTADO.with_name("aparencia.json")
trava_aparencia = threading.Lock()                       # cor e ponta: ler-mudar-gravar sem dois pedidos se atropelarem
COR = re.compile(r"^#[0-9a-fA-F]{6}\Z")
CANAL = re.compile(r"^[A-Za-z0-9_]{1,80}\Z")                # o canal de uma cor ou de uma ponta (o rótulo do medidor)
UID = re.compile(r"^-?[0-9]+\Z")                              # o identificador de um componente (fora_scope, fora_controle)


def limpa_aparencia(a):
    a = a if isinstance(a, dict) else {}
    cores = a.get("cores") if isinstance(a.get("cores"), dict) else {}
    pontas = a.get("pontas") if isinstance(a.get("pontas"), dict) else {}
    uids = lambda k: {str(u) for u in (a.get(k) if isinstance(a.get(k), list) else []) if UID.match(str(u))}
    # para onde vai o sinal de cada componente (Marcelo, 24/10: duas caixinhas, "→ Scope" e "→ Controle"): fora_scope, os
    # identificadores que não viram coluna gravada na rodada; fora_controle, os que não ficam no m[...] do controle. Um
    # arquivo de antes só tem "fora" (fora dos dois): vale para os dois. "fora" continua, derivado (os que estão fora dos
    # dois), para quem lê só ele (a página, um MaiSim de antes abrindo o arquivo novo)
    novo = "fora_scope" in a or "fora_controle" in a
    fs, fc = (uids("fora_scope"), uids("fora_controle")) if novo else (uids("fora"), uids("fora"))
    # os canais como as rotas /editor/cor e /editor/ponta os aceitam: um arquivo de fora não traz outra coisa
    return {"cores": {k: v for k, v in cores.items() if CANAL.match(k) and isinstance(v, str) and COR.match(v)},
            "pontas": {k: {s_: c for s_, c in v.items() if s_ in ("+", "-") and isinstance(c, str) and NOME.match(c)}
                       for k, v in pontas.items() if CANAL.match(k) and isinstance(v, dict)},
            "fora_scope": sorted(fs), "fora_controle": sorted(fc), "fora": sorted(fs & fc)}


def le_aparencia():
    try:
        return limpa_aparencia(le_guardado(APARENCIA))
    except (OSError, ValueError, RecursionError):
        return limpa_aparencia({})


def grava_aparencia(a):
    a = limpa_aparencia(a)
    a["pontas"] = {k: v for k, v in a["pontas"].items() if v}
    grava_guardado(APARENCIA, a)


def le_cores():
    return le_aparencia()["cores"]


def grava_cores(c):
    a = le_aparencia(); a["cores"] = c; grava_aparencia(a)


def le_pontas():
    return le_aparencia()["pontas"]


def arquivo_aparencia(arq_ipes):
    arq_ipes = Path(arq_ipes)
    return arq_ipes.with_name(arq_ipes.stem + ".aparencia.json")


def arquivo_cores(arq_ipes):                             # o formato antigo (só cores)
    arq_ipes = Path(arq_ipes)
    return arq_ipes.with_name(arq_ipes.stem + ".cores.json")


def aparencia_do_arquivo(arq_ipes):
    """A aparência guardada ao lado do .ipes (ou a do .cores.json antigo, ou vazia)."""
    try:
        return limpa_aparencia(json.loads(arquivo_aparencia(arq_ipes).read_text()))
    except (OSError, ValueError, RecursionError):
        pass
    try:
        return limpa_aparencia({"cores": json.loads(arquivo_cores(arq_ipes).read_text())})
    except (OSError, ValueError, RecursionError):
        return limpa_aparencia({})


CANAIS_V = ("#eab308", "#06b6d4", "#d946ef", "#22c55e")   # como os canais de um osciloscópio: amarelo, ciano, magenta, verde
COR_HALL = "#0ea5e9"                                       # corrente: o azul de um sensor Hall
COR_TERMICA = "#f97316"                                    # temperatura e perda (TEMP, FLOW): o laranja da aba Térmica


def cores_efetivas(r, ap=None):
    """A cor de cada canal de medidor (o escolhido, ou o padrão: voltímetros na ordem dos canais do osciloscópio, amperímetros
    no azul Hall) e dos outros sinais com cor escolhida (tags, saídas de blocos; sem escolha, o scope dá a da paleta dele):
    {canal no scope: cor}. Uma fonte só para o desenho e para o meta da rodada. Todos os sinais (scope e controle): a cor
    padrão de um voltímetro não muda quando outro sai do scope. ap: a aparência de outro circuito (a do editor, sem ela)."""
    escolhidas, out, nv = (ap or le_aparencia())["cores"], {}, 0
    tipos = {(e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}"): e["tipo"] for fid, fl in r["folhas"].items() for e in fl["elementos"]}
    for el, canal in sinais_da_rodada(r, ap=ap):
        t = tipos.get(el)
        if t == "VOLT":
            out[canal] = escolhidas.get(canal, CANAIS_V[nv % len(CANAIS_V)]); nv += 1
        elif t == "AMP":
            out[canal] = escolhidas.get(canal, COR_HALL)
        elif t in ("TEMP", "FLOW"):
            out[canal] = escolhidas.get(canal, COR_TERMICA)
        elif canal in escolhidas:
            out[canal] = escolhidas[canal]
    return out


def carrega_aparencia_de(arq_ipes):
    grava_aparencia(aparencia_do_arquivo(arq_ipes))


# o layout padrão do scope de um circuito (Marcelo, 23/10), ao lado do .ipes (<nome>.scope.json): o scope o guarda
# ("guardar como padrão deste circuito") e volta a ele; um circuito sem layout no navegador começa por ele; vai junto no
# "salvar como"; os exemplos vêm com o deles (só leitura). O do dia a dia continua no navegador, livre para mexer
CHAVES_PAINEL = ("titulo", "sinais", "altura", "largura", "yFixo", "pFixo", "ganhos", "modo", "solto", "recolhido", "med", "xy", "gat", "banc")
# xy: o painel XY (o scope confere campo a campo, novoXY); gat: o gatilho do painel (aqui só os tipos, _limpa_gat; novoGat confere)
# banc: o modo do painel no Run (rolagem ou mostrador; qualquer outra coisa sai)


def arquivo_scope(arq_ipes):
    return arq_ipes.with_name(arq_ipes.stem + ".scope.json")


def _numero_layout(x):
    """Um número finito do layout (um texto com número vira número); senão, None."""
    if isinstance(x, bool) or not isinstance(x, (int, float, str)):
        return None
    try:
        v = float(x)
    except (ValueError, OverflowError):
        return None
    return (int(v) if isinstance(x, int) else v) if math.isfinite(v) else None


def _limpa_med(m):
    """A medição de um painel (o MED_PADRAO do scope.js): cada chave com o tipo que o scope espera; o resto sai."""
    if not isinstance(m, dict):
        return None
    out = {k: bool(m[k]) for k in ("aberto", "fourier") if k in m}
    out.update({k: v for k in ("t0", "n", "f0", "tg") if (v := _numero_layout(m.get(k))) is not None})
    out.update({k: m[k][:200] for k in ("hs", "comb") if isinstance(m.get(k), str)})
    if isinstance(m.get("oculta"), dict):
        out["oculta"] = {k[:200]: bool(v) for k, v in list(m["oculta"].items())[:500] if isinstance(k, str)}
    tipos = {"imp": {"on": bool, "ate": float}, "par": {"on": bool, "ate": float},
             "esp": {"aberto": bool, "hmax": float, "log": bool, "dec": float},
             "cur": {"on": bool, "a": None, "b": None, "yon": bool, "ya": None, "yb": None}}   # None: um número ou null
    for k, campos in tipos.items():
        if not isinstance(m.get(k), dict):
            continue
        sub = {}
        for c, t in campos.items():
            if c not in m[k]:
                continue
            v = m[k][c]
            if t is bool:
                sub[c] = bool(v)
            elif (n := _numero_layout(v)) is not None:
                sub[c] = n
            elif t is None and v is None:
                sub[c] = None
        out[k] = sub
    if isinstance(m.get("pot"), dict):
        pares = m["pot"].get("pares")
        out["pot"] = {"on": bool(m["pot"].get("on")),
                      "pares": [{"v": x["v"][:120], "i": x["i"][:120]} for x in pares[:50]
                                if isinstance(x, dict) and isinstance(x.get("v"), str) and isinstance(x.get("i"), str)]
                      if isinstance(pares, list) else None}
    return out


def _limpa_gat(g):
    """O gatilho de um painel (Gatilho ▾ do scope): só as chaves dele, com o tipo de cada uma; o que não serve sai (o scope usa o
    padrão). Os limites de cada número o scope confere (novoGat)."""
    if not isinstance(g, dict):
        return None
    out = {k: bool(g[k]) for k in ("on",) if k in g}
    if isinstance(g.get("fonte"), str):
        out["fonte"] = g["fonte"][:200]
    out.update({k: g[k] for k, ok in (("borda", ("subida", "descida", "qualquer", "mudanca")), ("modo", ("auto", "normal", "unico"))) if g.get(k) in ok})
    out.update({k: v for k in ("nivel", "hist", "janela", "janela0", "pre", "holdoff", "n") if (v := _numero_layout(g.get(k))) is not None})
    if isinstance(g.get("cur"), dict):
        c = g["cur"]
        out["cur"] = {**({"on": bool(c["on"])} if "on" in c else {}),
                      **{k: v for k in ("a", "b") if (v := _numero_layout(c.get(k))) is not None}}
    return out


def limpa_layout(L):
    """Só o que o scope entende, com tamanhos limitados (o arquivo vai para o repositório nos exemplos)."""
    if not isinstance(L, dict) or not isinstance(L.get("itens"), list) or not 0 < len(L["itens"]) <= 500:
        raise ErroMotor(lingua.tr("scope.layout_invalido"))
    if len(json.dumps(L)) > 400_000:
        raise ErroMotor(lingua.tr("scope.layout_grande"))
    nome = lambda x: isinstance(x, str) and 0 < len(x) <= 120
    itens = []
    for x in L["itens"]:
        if not isinstance(x, dict):
            continue
        if nome(x.get("secao")):
            itens.append({"secao": x["secao"], **({"recolhida": True} if x.get("recolhida") else {})})
        elif isinstance(x.get("sinais"), list):
            p = {k: x[k] for k in CHAVES_PAINEL if k in x}
            p["titulo"] = str(p.get("titulo") or "")[:200]
            p["sinais"] = [c for c in x["sinais"] if nome(c)][:200]
            if not isinstance(p.get("xy"), dict):
                p.pop("xy", None)
            # cada chave com o tipo que o scope espera (um layout de fora, num .scope.json, não o faz quebrar): o número
            # em texto vira número; o que não serve sai e o scope usa o padrão
            for k in ("altura", "largura"):
                if k in p:
                    p[k] = _numero_layout(p[k])
                    if p[k] is None:
                        del p[k]
            for k in ("yFixo", "pFixo"):
                if k in p:
                    par = [_numero_layout(v) for v in p[k]] if isinstance(p[k], list) and len(p[k]) == 2 else [None]
                    if None in par:
                        del p[k]
                    else:
                        p[k] = par
            if "ganhos" in p:
                g = p["ganhos"] if isinstance(p["ganhos"], dict) else {}
                p["ganhos"] = {c: v for c, v in ((c, _numero_layout(v)) for c, v in list(g.items())[:200]) if nome(c) and v is not None}
            if "modo" in p and p["modo"] not in ("xy", "x", "y"):
                del p["modo"]
            if "banc" in p and p["banc"] not in ("rolagem", "mostrador"):
                del p["banc"]
            for k in ("solto", "recolhido"):
                if k in p:
                    p[k] = bool(p[k])
            for k, limpa in (("med", _limpa_med), ("gat", _limpa_gat)):
                if k in p:
                    p[k] = limpa(p[k])
                    if p[k] is None:
                        del p[k]
            itens.append(p)
    if not itens:
        raise ErroMotor(lingua.tr("scope.layout_vazio"))
    out = {"itens": itens}
    if L.get("colunas") in (1, 2, 3):
        out["colunas"] = L["colunas"]
    return out


def ipes_do_modelo(modelo):
    """O .ipes do circuito de uma rodada (o meta.modelo dela)."""
    modelo = str(modelo or "")
    if not modelo or modelo.startswith("novo"):
        raise ErroMotor(lingua.tr("scope.padrao_salve_antes"))
    arq = modelo_em(RAIZ / modelo)                    # absoluto: RAIZ / modelo é ele mesmo
    if arq is None or arq.suffix != ".ipes":
        raise ErroMotor(lingua.tr("scope.padrao_fora_das_pastas"))
    return arq


def layout_do_arquivo(arq_ipes, l=None):
    """O layout padrão ao lado do .ipes, limpo (num exemplo, os títulos no idioma l, o do pedido: traducao_exemplo); sem, None."""
    f = arquivo_scope(arq_ipes)
    if not f.exists():
        return None
    d = json.loads(f.read_text())
    tit = traducao_exemplo(f, l).get("titulos")
    tit = tit if isinstance(tit, dict) else {}
    if tit and isinstance(d, dict) and isinstance(d.get("itens"), list):
        d = {**d, "itens": [{**x, **{k: tit[x[k]] for k in ("secao", "titulo") if isinstance(x.get(k), str) and isinstance(tit.get(x[k]), str)}}
                            if isinstance(x, dict) else x for x in d["itens"]]}
    return limpa_layout(d)


def scope_padrao_le(modelo, rodada=""):
    if str(modelo or "").endswith(".py"):               # rodada de um script (#258): o layout que ele gravou (paineis=)
        import modo_script
        f = modo_script.arquivo_layout(modelo) if modo_script.eh_script(modelo) else None
        try:
            d = json.loads(f.read_text()) if f and f.is_file() else None
            por = d.get("rodadas") if isinstance(d, dict) and isinstance(d.get("rodadas"), dict) else {}
            if rodada and isinstance(por.get(rodada), dict):   # cada rodada com os painéis dela (um script, várias rodadas)
                d = por[rodada]
            return {"layout": limpa_layout(d) if d else None}
        except (ErroMotor, OSError, ValueError, RecursionError):
            return {"layout": None}
    try:
        return {"layout": layout_do_arquivo(ipes_do_modelo(modelo))}
    except (ErroMotor, OSError, ValueError, RecursionError):
        return {"layout": None}


def scope_padrao_grava(modelo, layout, rodada=""):
    if str(modelo or "").endswith(".py"):               # rodada de um script (#258): o "Layout ▾" guarda nos seus scripts
        import modo_script
        if not modo_script.eh_script(modelo):
            raise ErroMotor(lingua.tr("scope.padrao_fora_das_pastas"))
        f = modo_script.arquivo_layout(modelo)
        f.parent.mkdir(parents=True, exist_ok=True)
        try:
            antes = json.loads(f.read_text()) if f.is_file() else {}
            por = antes.get("rodadas") if isinstance(antes, dict) and isinstance(antes.get("rodadas"), dict) else {}
        except (OSError, ValueError):
            por = {}
        novo = limpa_layout(layout)
        if rodada:                                       # o padrão desta rodada (as outras rodadas do script ficam como estão)
            por[str(rodada)] = novo
        f.write_text(json.dumps({**novo, "rodadas": por} if por else novo, ensure_ascii=False, indent=1) + "\n")
        return {"ok": True, "arquivo": str(f)}
    arq = ipes_do_modelo(modelo)
    if not arq.is_file():                                # apagado (ou nunca salvo): o padrão ficaria órfão ao lado de nada
        raise ErroMotor(lingua.tr("scope.padrao_circuito_sumiu"))
    if arq.parent.resolve() not in (SALVOS.resolve(), LIB.resolve()):
        raise ErroMotor(lingua.tr("scope.padrao_so_leitura"))
    f = arquivo_scope(arq)
    f.write_text(json.dumps(limpa_layout(layout), ensure_ascii=False, indent=1) + "\n")
    nuvem_salvou(arq)
    return {"ok": True, "arquivo": relativo(f)}


def salva_aparencia_junto(dest):
    """Grava a aparência (cores e pontas escolhidas) ao lado do .ipes; sem nada escolhido, apaga o arquivo antigo (senão ele
    voltaria ao reabrir). O .cores.json antigo sai: agora vai tudo no .aparencia.json."""
    a = le_aparencia()
    if a["cores"] or a["pontas"] or a["fora_scope"] or a["fora_controle"]:
        arquivo_aparencia(dest).write_text(json.dumps(a, ensure_ascii=False, indent=1))
    else:
        arquivo_aparencia(dest).unlink(missing_ok=True)
    arquivo_cores(dest).unlink(missing_ok=True)


def salva_controle_junto(dest):
    """Grava o controle ao lado do .ipes; sem controle em uso, apaga o arquivo antigo (senão ele voltaria ao reabrir)."""
    if controle_em_uso(le_controle()):
        arquivo_controle(dest).write_text(json.dumps(le_controle(), ensure_ascii=False, indent=1))
    else:
        arquivo_controle(dest).unlink(missing_ok=True)


def carrega_controle_de(arq_ipes):
    troca_controle(controle_do_arquivo(arq_ipes))
    anota_se_de_fora(arq_ipes, le_controle())             # o de um compartilhado, não confirmado: de fora aonde for


def verifica_codigo(codigo):
    """Erros de sintaxe (linha, coluna) e avisos (sem passo())."""
    if "\x00" in codigo:                                  # um caractere nulo: o mesmo aviso em qualquer versão do Python
        return [{"linha": 1, "coluna": 1, "msg": lingua.tr("controle.caractere_nulo")}], []
    try:
        arvore = compile(codigo, "controle.py", "exec", flags=0x400, dont_inherit=True)   # 0x400 = PyCF_ONLY_AST
    except SyntaxError as e:
        return [{"linha": e.lineno or 1, "coluna": e.offset or 1, "msg": e.msg}], []
    except ValueError:                                   # um caractere nulo: no Python 3.10 e 3.11, ValueError (não SyntaxError)
        return [{"linha": 1, "coluna": 1, "msg": lingua.tr("controle.caractere_nulo")}], []
    funcs = {n.name for n in arvore.body if n.__class__.__name__ == "FunctionDef"}
    return [], ([] if "passo" in funcs else [lingua.tr("controle.sem_passo")])


def confere_codigo(codigo, parametros, atuacoes, entradas=None, atuadores=None, extras=(), so_scope=None):
    """O validador do painel: o que o código pede e o painel não tem, com linha e coluna (sublinhado no editor, como aviso:
    não impede guardar nem rodar). Confere, pelo nome que o código dá aos argumentos (passo(t, m, p, e), iniciar(p, e)):
    p["x"] lido sem o parâmetro x no painel (nem Ts, nem criado no próprio código com p["x"] = …); m["x"] que não é medida do
    circuito (só com o circuito conhecido: entradas); as chaves do dicionário literal devolvido por passo() que não são
    atuação marcada (e, se o circuito é conhecido, se existem); e passo() sem os 4 argumentos."""
    try:
        arvore = compile(codigo, "controle.py", "exec", flags=0x400, dont_inherit=True)
    except (SyntaxError, ValueError):
        return []
    import ast
    funcs = {n.name: n for n in arvore.body if isinstance(n, ast.FunctionDef)}
    pars = {q["nome"] for q in parametros} | {"Ts", "dt"} | set(extras)
    out, linhas_cod = [], codigo.split("\n")
    def col(lin, off):                                   # o ast dá a coluna em bytes UTF-8; o editor conta caracteres
        t = linhas_cod[lin - 1] if 0 < lin <= len(linhas_cod) else ""
        return len(t.encode()[:off].decode(errors="ignore")) + 1
    def marca(no, msg, codigo=None):
        fim = no.end_col_offset if getattr(no, "end_lineno", no.lineno) == no.lineno and no.end_col_offset else None
        out.append({"linha": no.lineno, "coluna": col(no.lineno, no.col_offset), "fim": col(no.lineno, fim) if fim else 1000, "msg": msg,
                    **({"codigo": codigo} if codigo else {})})
    def anda(fn):                                        # o corpo da função, sem descer em funções, lambdas e classes de dentro
        pilha = list(ast.iter_child_nodes(fn))
        while pilha:
            no = pilha.pop()
            yield no
            if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                pilha.extend(ast.iter_child_nodes(no))
    def chave(no):                                       # p["x"] → "x" (só índice literal de texto)
        sl = no.slice
        return sl.value if isinstance(sl, ast.Constant) and isinstance(sl.value, str) else None
    def nomes_args(fn):
        return [a.arg for a in fn.args.posonlyargs + fn.args.args]
    # chaves de p criadas ou conferidas no próprio código (p["x"] = …, p.setdefault("x", …), p.update(x=…) ou ({"x": …}),
    # "x" in p): não são erro
    criadas = set()
    for fn, pos in ((funcs.get("passo"), 2), (funcs.get("iniciar"), 0)):
        if fn and len(nomes_args(fn)) > pos:
            pn = nomes_args(fn)[pos]
            eh_p = lambda x: isinstance(x, ast.Name) and x.id == pn
            for no in anda(fn):
                if isinstance(no, ast.Subscript) and eh_p(no.value) and isinstance(no.ctx, ast.Store) and chave(no):
                    criadas.add(chave(no))
                elif isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute) and eh_p(no.func.value):
                    if no.func.attr == "setdefault" and no.args and isinstance(no.args[0], ast.Constant) and isinstance(no.args[0].value, str):
                        criadas.add(no.args[0].value)
                    elif no.func.attr == "update":
                        criadas.update(k.arg for k in no.keywords if k.arg)
                        for a in no.args:
                            if isinstance(a, ast.Dict):
                                criadas.update(k.value for k in a.keys if isinstance(k, ast.Constant) and isinstance(k.value, str))
                elif isinstance(no, ast.Compare) and isinstance(no.left, ast.Constant) and isinstance(no.left.value, str) \
                        and any(isinstance(o, (ast.In, ast.NotIn)) for o in no.ops) and any(eh_p(c) for c in no.comparators):
                    criadas.add(no.left.value)
    passo = funcs.get("passo")
    if passo and not passo.args.vararg:
        n_arg, n_pad = len(nomes_args(passo)), len(passo.args.defaults)
        if not (n_arg - n_pad <= 4 <= n_arg):
            marca(passo, lingua.tr("controle.passo_4_args", n=n_arg))
    for fn, pos_p, pos_m in ((passo, 2, 1), (funcs.get("iniciar"), 0, None)):
        if not fn:
            continue
        args = nomes_args(fn)
        pn = args[pos_p] if len(args) > pos_p else None
        mn = args[pos_m] if pos_m is not None and len(args) > pos_m else None
        for no in anda(fn):
            if not (isinstance(no, ast.Subscript) and isinstance(no.value, ast.Name) and isinstance(no.ctx, ast.Load)):
                continue
            k = chave(no)
            if k is None:
                continue
            if no.value.id == pn and k not in pars and k not in criadas:
                marca(no, lingua.tr("controle.p_nao_existe", k=k))
            elif no.value.id == mn and entradas is not None and k not in entradas and k in (so_scope or {}):
                marca(no, lingua.tr("controle.m_so_scope", k=k, comp=so_scope[k]))     # é medida, mas só vai para o scope
            elif no.value.id == mn and entradas is not None and k not in entradas:
                lista = f"{', '.join(entradas[:12])}{'…' if len(entradas) > 12 else ''}" if entradas else ""
                chave_m = {(True, True): "controle.m_nao_medida_ctl_lista", (True, False): "controle.m_nao_medida_ctl",
                           (False, True): "controle.m_nao_medida_lista", (False, False): "controle.m_nao_medida"}[(bool(extras), bool(entradas))]
                marca(no, lingua.tr(chave_m, k=k, medidas=lista))
    if passo:
        disp = {a["nome"] for a in atuadores} if atuadores is not None else None
        for no in anda(passo):
            if isinstance(no, ast.Return) and isinstance(no.value, ast.Dict):
                for kn in no.value.keys:
                    if not (isinstance(kn, ast.Constant) and isinstance(kn.value, str)):
                        continue
                    k = kn.value
                    if k in atuacoes and (disp is None or k in disp):
                        continue
                    if disp is not None and k not in disp and extras:
                        marca(kn, lingua.tr("controle.nao_atuacao_ctl_lista", k=k, lista=", ".join(sorted(disp)[:12])) if disp else
                             lingua.tr("controle.nao_atuacao_ctl_nenhuma", k=k))
                    elif disp is not None and k not in disp:
                        marca(kn, lingua.tr("controle.nao_atuador_lista", k=k, lista=", ".join(sorted(disp)[:12])) if disp else
                             lingua.tr("controle.nao_atuador_nenhum", k=k))
                    else:
                        marca(kn, lingua.tr("controle.atuacao_nao_marcada", k=k), "atuacao_nao_marcada")
        # o fluxo com escrita.py: u = {"g": …} e return escrita.passo(u, …) — um dicionário fora do return com a chave de um
        # atuador do circuito que não está marcado (só atuadores: um dicionário qualquer não é saída)
        if disp:
            nos_ret = {id(no.value) for no in anda(passo) if isinstance(no, ast.Return) and isinstance(no.value, ast.Dict)}
            for no in anda(passo):
                if isinstance(no, ast.Dict) and id(no) not in nos_ret:
                    for kn in no.keys:
                        if isinstance(kn, ast.Constant) and isinstance(kn.value, str) and kn.value in disp and kn.value not in atuacoes:
                            marca(kn, lingua.tr("controle.atuacao_nao_marcada", k=kn.value), "atuacao_nao_marcada")
    return sorted(out, key=lambda c: (c["linha"], c["coluna"]))      # de cima para baixo (a linha de estado mostra o primeiro)


def prefixo_sub(nome):
    """O prefixo dos nomes de dentro de um subcircuito (canais do scope, atuações): o nome dele — subcircuito é qualquer
    coisa, não só um submódulo; o padrão do Gecko, SUBCIRCUIT.k, fica Sub_k; renomeado (filtro, SM1…), vale o nome —
    só com letras, números e _."""
    return re.sub(r"[^A-Za-z0-9_]", "_", re.sub(r"^SUBCIRCUIT\.(\d+)$", r"Sub.\1", nome))


def eh_tag(e):
    """A tag do MaiSim (scope e controle): um ganho 1 chamado TAG.k — a saída dela é um sinal no scope e no m[...] do controle."""
    return e["tipo"] == "GAIN" and bool(re.match(r"^TAG\.\d+$", e["nome"]))


DESTINOS = ("scope", "controle")


def saidas_gecko(e):
    """[(saída para o GETM, nome dela no canal)] de um bloco de controle com mais de uma saída, na ordem dos bornes. O Gecko
    só lê o bloco de uma saída sem dizer qual (getOutput(bloco): "has more than one output"); com várias, cada saída pelo
    nome que o bloco dá (getOutput(bloco, saída); os nomes, getOutputNames, vêm do próprio Gecko em geometria_gecko.json,
    nomes_saida; também dos que o de fábrica tem uma saída só e o arquivo pode dar mais: o Sliding DFT, uma por frequência,
    e o From EXTERNAL). Os que numeram as saídas (Java, C/C++: "0", "1", …, tantos quantas forem) entram com o número; o
    DEMUX e o From EXTERNAL só nomeiam "0", "1", "2" e "etc." (a 4ª), e o Sliding DFT só "DFT" (a 1ª, qualquer que seja a
    frequência): as outras o Gecko não acha (getOutput: "does not exist"), e elas nem viram sinal (nem no painel do
    controle nem no desenho: seriam aceitas no código e cairiam em toda rodada). Uma saída que ainda falhe na rodada fica
    de fora com aviso (sinal_ilegivel).
    No canal, + − * do nome viram p, n e _ref (s1+ e s1− do Sparse não colidem; v_q* → v_q_ref)."""
    import ipes
    nomes = (ipes.GEOMETRIA.get(e.get("id_gecko")) or {}).get("nomes_saida") or []
    numera = not nomes or nomes[0] == "0"
    out = []
    for i in range(len(e["saidas"])):
        if nomes and not all(n.isdigit() for n in nomes) and i >= len(nomes):
            break                                       # sem nome no Gecko (a 5ª do DEMUX em diante): não se lê
        g = str(i) if numera and all(n.isdigit() for n in nomes) else nomes[i] if i < len(nomes) else str(i)
        out.append((g, str(i) if numera else g.replace("+", "p").replace("-", "n").replace("*", "_ref")))
    return out


MEDIDORES = ("VOLT", "AMP", "TEMP", "FLOW")         # os que viram sinal também dentro de um subcircuito (TEMP: a temperatura
                                                    # entre dois rótulos térmicos; FLOW: a perda que um Pv calcula)


def elemento_do_sinal(el):
    """O componente de um sinal da rodada, sem a saída (a de um bloco de várias saídas: "ABCDQ.1@d" → "ABCDQ.1")."""
    return el.rpartition("@")[0] or el


MEDIA_INTERVALO = ("FLOW",)                  # os gravados pela média do intervalo (o FLOW: a perda do Pv, total/condução/chaveamento)


def sinais_de_media(r, sinais):
    """Os elementos do GETM (de sinais, na ordem) que a rodada grava como a média do intervalo entre amostras, não o ponto:
    pelo tipo do componente (MEDIA_INTERVALO), não pelo nome. A perda de chaveamento do Gecko é E/Δt só no passo da
    comutação: uma leitura a cada N passos quase nunca a pega (o Psw de média 0 e o Pv = Pcond); a média de todos os passos
    do intervalo (STEPA no motor) dá a potência certa. O resto (PWM, tensões…) segue em ponto."""
    tipos = {(e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}"): e["tipo"]
             for fid, fl in r["folhas"].items() for e in fl["elementos"]}
    return [el for el, _ in sinais if tipos.get(elemento_do_sinal(el)) in MEDIA_INTERVALO]


NOMES_DO_NPZ = ("t", "meta", "bancada", "file")        # os nomes da própria gravação (e o 1º argumento do np.savez): um sinal
                                                       # chamado assim ganha "_" (sem isso, a rodada não gravava)


def sinais_da_rodada(r, destino=None, ap=None):
    """(elemento para o GETM, canal no scope): saídas dos blocos de controle da folha principal e medidores dos subcircuitos
    — menos os marcados fora (as duas caixinhas do painel, na aparência). destino "scope": os que viram coluna gravada na
    rodada; "controle": os que ficam no m[...] do controle; None: os dois juntos (o que a rodada lê do Gecko). Os nomes saem
    sempre da mesma lista (a dos dois juntos), para um sinal ter o mesmo nome no scope e no m[...]. Um bloco com várias
    saídas (abc>>dq, DEMUX, Java…) dá um sinal por saída, "bloco@saída" no GETM (saidas_gecko), com o rótulo da saída ou
    <bloco>_<saída>; as duas caixinhas valem para o bloco inteiro (são do componente). Bloco sem saída fica de fora.
    ap: a aparência de outro circuito (a do editor, sem ela)."""
    if destino not in (None,) + DESTINOS:
        raise ValueError(destino)
    ap = ap or le_aparencia()
    fs, fc = set(ap["fora_scope"]), set(ap["fora_controle"])
    sinais, uids = [], []

    def poe(el, canal, uid):
        canal = re.sub(r"[^A-Za-z0-9_]", "_", canal)
        while canal in [s_[1] for s_ in sinais] or canal in NOMES_DO_NPZ:
            canal += "_"
        sinais.append((el, canal))
        uids.append(uid)
    for fid, fl in r["folhas"].items():
        for e in fl["elementos"]:
            if e.get("uid") in fs and e.get("uid") in fc:
                continue
            if fid == "0":
                if e["dom"] != "CONTROL" or e["tipo"] in ("TERM", "GATE", "SCOPE") or not e["saidas"]:
                    continue
                if len(e["saidas"]) > 1:
                    for (g, n), rot in zip(saidas_gecko(e), e["saidas"]):
                        poe(f"{e['nome']}@{g}", rot or f"{e['nome']}_{n}", e.get("uid"))
                else:
                    poe(e["nome"], e["saidas"][0] or e["nome"], e.get("uid"))
            else:                                   # dentro de um subcircuito: os medidores e as tags (regra: medidor vai para o scope)
                if fl.get("ci"):                    # menos dentro de um CI: as medidas dele são o modelo, não sinais do circuito
                    continue
                if (e["tipo"] not in MEDIDORES and not eh_tag(e)) or not e["saidas"]:
                    continue
                poe(f"{fl['nome']}#{e['nome']}", f"{prefixo_sub(fl['nome'])}_" + (e["saidas"][0] or e["nome"]), e.get("uid"))
    fora = {"scope": fs, "controle": fc}.get(destino, set())
    return [x for x, u in zip(sinais, uids) if u not in fora]


def canais_por_saida(r, ap=None):
    """{bloco: [canal de cada saída]} dos blocos da folha principal com várias saídas (a página põe a etiqueta de cada uma
    no borne dela, e o painel escolhe a cor e o painel do scope de cada uma; o canal do bloco, nos outros lugares, é o da
    1ª). Também os de um bloco fora do scope e do controle (que a rodada nem lê): o nome que ele teria com todos dentro, sem
    pegar o de um sinal da rodada — sem isso a página montava um nome só do bloco (ABCDQ_1 em vez de ABCDQ_1_d), e uma cor
    escolhida ali ficava num nome que o bloco não usa; assim o nome não muda com as caixinhas."""
    ap = ap or le_aparencia()
    out, usados = {}, set()
    for el, canal in sinais_da_rodada(r, ap=ap):
        usados.add(canal)
        if "@" in el and "#" not in el:
            out.setdefault(elemento_do_sinal(el), []).append(canal)
    fora = {}
    for el, canal in sinais_da_rodada(r, ap=dict(ap, fora_scope=[], fora_controle=[])):   # todos dentro
        b = elemento_do_sinal(el)
        if "@" in el and "#" not in el and b not in out:
            while canal in usados:
                canal += "_"
            usados.add(canal)
            fora.setdefault(b, []).append(canal)
    out.update(fora)
    return out


def em_fonte_de_tensao(r):
    """{elemento para o GETM: (folha, amperímetro)} dos amperímetros que medem uma fonte de tensão da mesma folha (a
    referência do medidor é sempre da folha dele): a corrente que o MaiSim lê como gerador (sentido_gerador)."""
    out = {}
    for fid, fl in r["folhas"].items():
        lk = {e["nome"]: e for e in fl["elementos"] if e["dom"] == "LK"}
        for e in fl["elementos"]:
            if e["tipo"] == "AMP" and e.get("mede") and lk.get(e["mede"][0], {}).get("tipo") == "U":
                out[e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}"] = (fl, e)
    return out


def sentido_gerador(r, sinais):
    """O fator de cada sinal lido do Gecko (1 ou −1), na ordem de sinais. O Gecko mede toda corrente na convenção de
    receptor (do terminal 1 para o 2, por dentro do componente): o amperímetro numa fonte de tensão, que tem o + no
    terminal 1, lê −5 A quando ela entrega 5 A. O MaiSim mostra a fonte de tensão como gerador (a corrente sai pelo +, e a
    seta do desenho também): a corrente dela chega trocada ao scope, ao Medir e ao m[...] do controle. O arquivo do Gecko
    não muda: um bloco do próprio Gecko ligado ao amperímetro ainda vê o sinal do Gecko (a rodada avisa, gerador_no_gecko).
    A fonte de corrente empurra a corrente do terminal 1 para o 2: o Gecko já a mede como gerador, sem troca."""
    trocar = em_fonte_de_tensao(r)
    return [-1.0 if el in trocar else 1.0 for el, _ in sinais]


def gerador_no_gecko(r):
    """Os avisos dos amperímetros de fonte de tensão cuja saída também entra num bloco do Gecko (ganho, tag, soma…): lá
    dentro a corrente vale com o sinal do Gecko, o oposto do que o MaiSim mostra (sentido_gerador)."""
    avisos = []
    for fl, e in em_fonte_de_tensao(r).values():
        if fl.get("ci"):                                  # dentro de um CI do MaiSim: o modelo já conta com o sinal do Gecko
            continue
        rot = e["saidas"][0] if e["saidas"] else ""
        usam = sorted(x["nome"] for x in fl["elementos"] if rot and x["dom"] == "CONTROL" and rot in x["entradas"])
        if usam:
            avisos.append(lingua.tr("rodada.gerador_no_gecko", canal=rot, fonte=e["mede"][0], blocos=", ".join(usam)))
    return avisos


def canais_por_uid(r, destino=None):
    """{identificador do medidor: canal no scope} (sinais_da_rodada, pelo identificador: sobrevive a renomear o medidor ou
    o subcircuito; a saída de um bloco de várias, pelo identificador@saída)."""
    uid = {(e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}"): e["uid"] for fid, fl in r["folhas"].items() for e in fl["elementos"]}
    out = {}
    for el, canal in sinais_da_rodada(r, destino):            # uma saída de um bloco de várias: "identificador@saída"
        b = elemento_do_sinal(el)
        if b in uid:
            out[uid[b] + el[len(b):]] = canal
    return out


def so_scope_de(r):
    """{canal: componente} dos sinais que vão só para o scope ("→ Controle" desmarcado): o código que lê m["canal"] de um
    deles erra (KeyError) — o painel, o validador e a rodada dizem qual caixinha marcar."""
    if not r:
        return {}
    ctl = {k for _, k in sinais_da_rodada(r, "controle")}
    return {k: elemento_do_sinal(el) for el, k in sinais_da_rodada(r) if k not in ctl}


def nomes_por_uid(r, destino=None):
    """{(identificador, "med" | "atu"): nome no controle} — as medidas (o canal no scope, o m[...]; destino como em
    sinais_da_rodada) e as atuações (CONST, como em atuadores_disponiveis): o identificador sobrevive a renomear o
    componente ou o subcircuito."""
    out = {(u, "med"): n for u, n in canais_por_uid(r, destino).items()}
    vistos = set()
    for fid, fl in r["folhas"].items():
        for e in fl["elementos"]:
            if e["tipo"] != "CONST":
                continue
            nome = re.sub(r"[^A-Za-z0-9_]", "_", e["saidas"][0] if e["saidas"] and e["saidas"][0] else e["nome"])
            if fid != "0":
                nome = prefixo_sub(fl["nome"]) + "_" + nome
            if nome[:1].isdigit():
                nome = "_" + nome
            while nome in vistos:
                nome += "_"
            vistos.add(nome)
            out[(e["uid"], "atu")] = nome
    for nome, q in potenciometros(r).items():            # um potenciômetro com faixa na tabela "Ao vivo": a linha acompanha
        out[(q["uid"], "pot")] = nome
    return out


def renomeados(antes, depois):
    """[(nome de antes, nome novo)] dos sinais que mudaram de nome numa edição (o nome de antes não pode ter ficado com outro
    componente: aí o controle continua certo para ele)."""
    if not antes or not depois:
        return []
    a, d = nomes_por_uid(antes), nomes_por_uid(depois)
    agora = set(d.values())
    pares = {}
    for k, velho in a.items():
        if k in d and d[k] != velho and velho not in agora:
            pares.setdefault(velho, d[k])
    return sorted(pares.items())


def _literal(nomes):
    """O nome entre aspas no código ("x" ou 'x'), como em m["x"], return {"x": …}, MEDIDA = "x"."""
    return re.compile(r"([\"'])(" + "|".join(re.escape(n) for n in sorted(nomes, key=len, reverse=True)) + r")\1")


def arquivos_de_codigo(c):
    return {"controle.py": c.get("codigo") or "", **(c.get("arquivos") or {})}


def usos_no_controle(c, nomes):
    """{nome: [onde]} — no código (entre aspas, arquivo:linha), nos cartões dos controladores, nas atuações marcadas e nos
    acionamentos (Marcelo, 19/10: "quando a gente muda uma variável de nome e ela está sendo usada no código… mudar todos
    os lugares, ou pelo menos alertar num modal")."""
    usos = {n: [] for n in nomes}
    if not nomes:
        return usos
    rx = _literal(nomes)
    for arq, txt in arquivos_de_codigo(c).items():
        for i, linha in enumerate(txt.split("\n"), 1):
            for m in rx.finditer(linha):
                usos[m.group(2)].append({"onde": f"{arq}:{i}", "linha": linha.strip()[:140]})
    for q in c.get("controladores") or []:
        for n in nomes:
            if n in (q.get("medidas") or []):
                usos[n].append({"onde": lingua.tr("controle.uso_cartao", nome=q['nome']), "linha": lingua.tr("controle.uso_le")})
            if n in (q.get("atuacoes") or []):
                usos[n].append({"onde": lingua.tr("controle.uso_cartao", nome=q['nome']), "linha": lingua.tr("controle.uso_escreve")})
    for n in nomes:
        if n in (c.get("atuacoes") or []):
            usos[n].append({"onde": lingua.tr("controle.uso_atuacoes"), "linha": lingua.tr("controle.uso_marcada")})
        k = sum(1 for q in c.get("acionamentos") or [] if q.get("alvo") == f"CONST:{n}")
        if k:
            usos[n].append({"onde": lingua.tr("controle.uso_acionamentos"), "linha": lingua.tr("controle.uso_n_acionamentos", n=k)})
        if any(q.get("alvo") == n for q in c.get("vivos") or []):
            usos[n].append({"onde": lingua.tr("controle.uso_vivos"), "linha": lingua.tr("controle.uso_vivo")})
    return usos


ident_c = sinais_c.ident                               # o nome de um sinal em C, como o maisim_sinais.h (M_<nome>…)


def renomeia_no_controle(c, pares):
    """O controle com os nomes trocados (todos de uma vez: a → b e b → c não viram a → c). Devolve (controle, trocas)."""
    mapa = {str(a): str(b) for a, b in pares if a and b and a != b}
    if not mapa:
        return c, 0
    rx, n = _literal(mapa), [0]

    def troca_txt(txt):
        def f(m):
            n[0] += 1
            return m.group(1) + mapa[m.group(2)] + m.group(1)
        return rx.sub(f, txt or "")

    def troca_lista(lst):
        out = []
        for x in lst or []:
            if x in mapa:
                n[0] += 1
            y = mapa.get(x, x)
            if y not in out:
                out.append(y)
        return out
    c = json.loads(json.dumps(c))
    c["codigo"] = troca_txt(c.get("codigo"))
    c["arquivos"] = {a: troca_txt(t) for a, t in (c.get("arquivos") or {}).items()}
    for q in c.get("controladores") or []:
        q["medidas"], q["atuacoes"] = troca_lista(q.get("medidas")), troca_lista(q.get("atuacoes"))
    c["atuacoes"] = troca_lista(c.get("atuacoes"))
    if (c.get("c") or {}).get("arquivos"):            # no controle em C, o índice do maisim_sinais.h: m[M_<nome>], u[U_<nome>]
        mapa_c = {ident_c(a): ident_c(b) for a, b in mapa.items()}
        rx_c = re.compile(r"\b([MU])_(" + "|".join(re.escape(x) for x in sorted(mapa_c, key=len, reverse=True)) + r")\b")

        def troca_c(m):
            n[0] += 1
            return f"{m.group(1)}_{mapa_c[m.group(2)]}"
        c["c"]["arquivos"] = {a: rx_c.sub(troca_c, t) for a, t in c["c"]["arquivos"].items()}
    for q in c.get("acionamentos") or []:            # o alvo é CONST:<atuador> (ou p:<parâmetro>, que não muda aqui)
        tipo, _, nome = str(q.get("alvo", "")).partition(":")
        if tipo == "CONST" and nome in mapa:
            q["alvo"] = f"CONST:{mapa[nome]}"
            n[0] += 1
    for q in c.get("vivos") or []:                    # o controle ao vivo segue o bloco CONST renomeado
        if q.get("alvo") in mapa:
            q["alvo"] = mapa[q["alvo"]]
            n[0] += 1
    return c, n[0]


# ---------------------------------------------------------------- os cartões seguem o código (Marcelo, 19/10: os SMs mudaram
# de nome, o código foi acertado e os cartões ficaram com vc_smap_1 e sm_ap_1_s — "as variáveis nem existem mais"; escolheu
# "o cartão segue o código"): o que cada controlador lê e escreve é o que o código dele lê e escreve, mais o que foi posto à
# mão e existe no esquema; o que não existe no esquema sai sozinho. O aviso que fica é o do código: "a variável x do código
# não existe no esquema", e a página tem a lista para trocar por outra ("ter uma lista para tentar colocar outra").
def _sem_comentario(t):
    return "\n".join(l.split("#", 1)[0] for l in t.split("\n"))


def _alcancados(arq, arqs, outros_ctl):
    """O arquivo e os módulos que ele importa (de módulo em módulo), sem os arquivos dos outros controladores."""
    vistos, fila = [arq], [arq]
    while fila:
        for m in re.finditer(r"^[ \t]*(?:import[ \t]+([\w., \t]+)|from[ \t]+(\w+)[ \t]+import\b)", arqs.get(fila.pop(0), ""), re.M):
            for n in ([x.strip().split()[0].split(".")[0] for x in m.group(1).split(",") if x.strip()] if m.group(1) else [m.group(2)]):
                f = n + ".py"
                if f in arqs and f not in vistos and f not in outros_ctl:
                    vistos.append(f)
                    fila.append(f)
    return vistos


def _no_esquema(r):
    """(medidas, atuadores) do circuito: os nomes que o controle pode ler e escrever."""
    nomes = nomes_por_uid(r, "controle")
    return {n for (_, t), n in nomes.items() if t == "med"}, {n for (_, t), n in nomes.items() if t == "atu"}


def le_e_escreve_do_codigo(c, q, medidas, atuadores):
    """O que o código do controlador q lê (o nome de uma medida do esquema entre aspas, fora de comentário: m["x"],
    MEDIDA = "x", listas) e escreve (as chaves que o passo() escreve: chaves_devolvidas), nos arquivos dele."""
    arqs = arquivos_de(c)
    meus = _alcancados(q["arquivo"], arqs, arquivos_controladores(c) - {q["arquivo"]})
    txt = "\n".join(_sem_comentario(arqs[a]) for a in meus)
    lidas = {n for n in medidas if re.search(r"[\"']" + re.escape(n) + r"[\"'](?!\s*:)", txt)}
    escritas = chaves_devolvidas(arqs.get(q["arquivo"], ""), [arqs[a] for a in meus[1:]]) & set(atuadores)
    return lidas, escritas


def segue_codigo(c, r, derivados=None):
    """Os cartões dos controladores (sem instâncias em subcircuitos: lá os nomes são os de dentro) e as atuações marcadas
    seguem o código, com o circuito aberto (r). Muda c e devolve c; derivados (um dict) recebe, por controlador, o que veio
    do código ({medidas, atuacoes}: a página trava esses no cartão)."""
    if not r or not c.get("controladores"):
        return c
    tem_m, tem_a = _no_esquema(r)
    tem_m = tem_m | set(so_scope_de(r))                # só no scope: fica no cartão (o aviso diz para marcar "→ Controle")
    cod = {q["nome"]: le_e_escreve_do_codigo(c, q, tem_m, tem_a) for q in c["controladores"] if not q.get("subcircuitos")}
    for q in c["controladores"]:
        if q["nome"] not in cod:
            continue
        lidas, escritas = cod[q["nome"]]
        de_outro = {k for n, (_, e) in cod.items() if n != q["nome"] for k in e} - escritas   # quem escreve no código é o dono
        if derivados is not None:
            derivados[q["nome"]] = {"medidas": [] if q.get("todas") else sorted(lidas), "atuacoes": sorted(escritas)}
        if not q.get("todas"):
            q["medidas"] = [k for k in q["medidas"] if k in tem_m] + sorted(lidas - set(q["medidas"]))
        q["atuacoes"] = [k for k in q["atuacoes"] if k in tem_a and k not in de_outro] + sorted(escritas - set(q["atuacoes"]))
    escritas = [k for q in c["controladores"] for k in q["atuacoes"]]
    c["atuacoes"] = [k for k in c["atuacoes"] if k in tem_a] + [k for k in dict.fromkeys(escritas) if k not in c["atuacoes"]]
    return c


def variaveis_sem_esquema(c, r):
    """As variáveis do código que não existem no esquema (com o circuito aberto): m["x"] — ou m[NOME], com NOME = "x" no
    mesmo arquivo (a linha é a do "x") — que não é medida; e a chave que o passo() de um controlador devolve (return {"x": …}
    ou return f({"x": …}, …)) e que não é atuador. Sem os controladores com instâncias em subcircuitos (lá os nomes são os
    de dentro). [{nome, tipo: "medida" | "atuação", usos: [{arquivo, linha}], so_scope: o componente, se a medida só vai
    para o scope}]"""
    if not r:
        return []
    import ast
    tem_m, tem_a = _no_esquema(r)
    so_scope = so_scope_de(r)                       # medida que só vai para o scope: o item diz o componente (so_scope)
    arqs, ctls = arquivos_de(c), arquivos_controladores(c)
    out, vistos = {}, set()

    def poe(nome, tipo, arq, lin):
        x = out.setdefault((nome, tipo), {"nome": nome, "tipo": tipo, "usos": [],
                                          **({"so_scope": so_scope[nome]} if tipo == "medida" and nome in so_scope else {})})
        if {"arquivo": arq, "linha": lin} not in x["usos"]:
            x["usos"].append({"arquivo": arq, "linha": lin})
    for q in c.get("controladores") or [{"arquivo": "controle.py"}]:
        if q.get("subcircuitos"):
            continue
        for a in _alcancados(q["arquivo"], arqs, ctls - {q["arquivo"]}):
            if a in vistos:
                continue
            vistos.add(a)
            linhas = [l.split("#", 1)[0] for l in arqs[a].split("\n")]
            consts = {}
            for i, l in enumerate(linhas, 1):
                m = re.match(r"^[ \t]*([A-Za-z_]\w*)[ \t]*=[ \t]*[\"']([A-Za-z_]\w*)[\"'][ \t]*$", l)
                if m:
                    consts[m.group(1)] = (m.group(2), i)
            for i, l in enumerate(linhas, 1):
                for m in re.finditer(r"\bm\s*\[\s*(?:[\"']([A-Za-z_]\w*)[\"']|([A-Za-z_]\w*))\s*\]", l):
                    nome, lin = (m.group(1), i) if m.group(1) else consts.get(m.group(2), (None, i))
                    if nome and nome not in tem_m:
                        poe(nome, "medida", a, lin)
        try:
            arv = ast.parse(arqs.get(q["arquivo"], ""))
        except (SyntaxError, ValueError):
            continue
        for fn in arv.body:
            if not (isinstance(fn, ast.FunctionDef) and fn.name == "passo"):
                continue
            pilha, nos = list(ast.iter_child_nodes(fn)), []     # o corpo do passo(), sem descer nas funções de dentro dele
            while pilha:                                         # (Marcelo, 20/10: o _msg() do central devolvia o dicionário da
                no = pilha.pop()                                 # mensagem, e as chaves dela saíam como "atuação que não existe")
                nos.append(no)
                if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                    pilha.extend(ast.iter_child_nodes(no))
            for no in nos:
                if not (isinstance(no, ast.Return) and no.value is not None):
                    continue
                dics = [no.value] if isinstance(no.value, ast.Dict) else \
                    [x for x in no.value.args if isinstance(x, ast.Dict)] if isinstance(no.value, ast.Call) else []
                for d in dics:
                    for k in d.keys:
                        if isinstance(k, ast.Constant) and isinstance(k.value, str) and k.value not in tem_a:
                            poe(k.value, "atuação", q["arquivo"], k.lineno)  # i18n-ok (o tipo é código: a página confere)
    return list(out.values())


NOME_TROCA = re.compile(r"^[A-Za-z0-9_]{1,120}\Z")              # os nomes de editor/controle/renomeia
ROTAS_EDICAO = {"/editor/cmd", "/editor/cmds", "/editor/mede", "/editor/grupo", "/editor/colar", "/editor/fonte_sinal",
                "/editor/fora", "/editor/destino", "/editor/desfazer", "/editor/biblioteca", "/editor/ci"}     # as que podem mudar o nome de um sinal


def renomes_com_uso(antes, depois):
    """Os sinais renomeados nesta edição que o controle usa: [{de, para, usos}] (vazio se nenhum)."""
    pares = renomeados(antes, depois)
    if not pares:
        return []
    usos = usos_no_controle(le_controle(), [a for a, _ in pares])
    return [{"de": a, "para": b, "usos": usos[a]} for a, b in pares if usos[a]]


def migra_aparencia(antes, depois):
    """Um medidor que mudou de nome no scope (renomeado, o nome automático acompanhando o que ele mede, ou o subcircuito
    renomeado): a ponta, a garra e a cor dele, guardadas pelo nome do canal, vão para o nome novo. True se mudou algo."""
    if not antes:
        return False
    a, d = canais_por_uid(antes), canais_por_uid(depois)
    pares = [(a[u], d[u]) for u in a if u in d and a[u] != d[u]]
    if not pares:
        return False
    mudou = False
    with trava_aparencia:
        ap = le_aparencia()
        for velho, novo in pares:
            for k in ("pontas", "cores"):
                if velho in ap[k] and novo not in ap[k]:
                    ap[k][novo] = ap[k].pop(velho)
                    mudou = True
        if mudou:
            grava_aparencia(ap)
    return mudou


def _redes(fl, dominio, nomes=True):
    """As redes de um domínio numa folha, com a regra de ligação do Gecko (redes_basicas): (o representante de um item: ("w",
    k) o k-ésimo fio devolvido, ("t", nome, i) um terminal, ("p", x, y) uma ponta, ("r", rótulo); os fios do domínio, os
    terminais dele e o rótulo de um terminal). nomes=False: só o que os fios ligam."""
    pai = {}
    def acha(x):
        pai.setdefault(x, x)
        while pai[x] != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x
    une = lambda a, b: pai.__setitem__(acha(a), acha(b))
    dom = lambda e, t: t.get("dom") or (e["dom"] if e["dom"] in ("CONTROL", "THERM") else "LK")
    fios = [w for w in fl["fios"] if w["dom"] == dominio and w["pts"]]
    terms = [(e, i, t) for e in fl["elementos"] if e["tipo"] != "SCOPE" and e.get("ativo", True)   # desativado: fora da netlist
             for i, t in enumerate(e.get("terminais") or []) if dom(e, t) == dominio]
    rot = lambda e, t: (e["entradas"][0] if e["tipo"] == "TERM" and e["entradas"] else t.get("rotulo"))   # TERM: o rótulo de dentro
    pontas = {tuple(w["pts"][k]) for w in fios for k in (0, -1)} | {(t["x"], t["y"]) for _, _, t in terms}
    for wi, w in enumerate(fios):
        for k, p in enumerate(w["pts"]):
            if k in (0, len(w["pts"]) - 1) or tuple(p) in pontas:
                une(("w", wi), ("p",) + tuple(p))
        if nomes and w.get("rotulo"):
            une(("w", wi), ("r", w["rotulo"]))
    for e, i, t in terms:
        une(("t", e["nome"], i), ("p", t["x"], t["y"]))
        if nomes and rot(e, t):
            une(("t", e["nome"], i), ("r", rot(e, t)))
    return acha, fios, terms, rot


def redes_basicas(fl, dominio):
    """As redes de um domínio ("CONTROL" ou "LK") numa folha, com a regra de ligação do Gecko (há ligação onde uma ponta, de
    conexão ou terminal, cai noutra conexão; cruzamento sem ponta não liga; o mesmo rótulo é a mesma rede): (rede de um
    terminal, rede de um rótulo, os terminais do domínio)."""
    acha, _, terms, _ = _redes(fl, dominio)
    return (lambda e, i: acha(("t", e["nome"], i))), (lambda r: acha(("r", r))), terms


# ---------------------------------------------------------------- peça em curto: os dois terminais dela no mesmo nó
# Uma peça posta em cima de um fio (ou um fio passado por cima dela) parece em série, mas o fio continua inteiro por baixo e
# liga um terminal ao outro: a corrente vai toda por ele, e a da peça dá zero sem nada à vista (Marcelo, 24/12: "não está
# medindo corrente"). O editor corta o fio ali, como em outros simuladores, e marca no desenho a peça que está em curto.
# O corte é escrito no arquivo (fios e nomes de uma vez) e o Gecko reabre: por comandos, um nome tirado de um terminal some da
# rede toda, e o INNODE/OUTNODE não alcança o subcircuito de dentro de outro
def _terminais_lk(e):
    """Os terminais de potência de uma peça: [{"x", "y", "rotulo", "lista": "e" (labelAnfangsKnoten) | "s" (labelEndKnoten),
    "k", "interno" (o de dentro de um bloco)}]; None: o Gecko os põe onde não sabemos (LISN). A posição é a da geometria do Gecko
    também nas peças que o desenho mostra sem terminais (Lc, BJT, amplificador operacional); o acoplamento magnético (K) não tem."""
    if e["tipo"] == "SUBCIRCUIT":
        return [dict(x=t["x"], y=t["y"], rotulo=t.get("rotulo") or "", lista="e", k=k, interno=t.get("interno"))
                for k, t in enumerate(e.get("terminais") or []) if (t.get("dom") or "LK") == "LK"]
    if e["dom"] != "LK":
        return []
    if e["tipo"] == "TERM":
        return [dict(x=e["x"], y=e["y"], rotulo=(e["entradas"] or [""])[0], lista="e", k=0)]
    import ipes
    geo = ipes.GEOMETRIA.get(e.get("id_gecko"))
    if geo is None:
        return [dict(x=t["x"], y=t["y"], rotulo=t.get("rotulo") or "", lista="s" if i else "e", k=0) for i, t in enumerate(e.get("terminais") or [])]
    out = []
    for lista, nomes in (("e", e["entradas"]), ("s", e["saidas"])):
        for k, g in enumerate(geo.get("entradas" if lista == "e" else "saidas") or []):
            if isinstance(g, dict) and "dist" in g:
                sx, sy = ipes.DIRECAO.get(g.get("dir", e["dir"]), (0, 1))
                x, y = e["x"] + sx * g["dist"], e["y"] + sy * g["dist"]
            elif isinstance(g, list):
                x, y = ipes.ponto_gecko(e, *g)
            else:
                return None
            out.append(dict(x=x, y=y, rotulo=nomes[k] if k < len(nomes) else "", lista=lista, k=k))
    return out


MAGNETICAS = {"Rel", "NLRel", "MMF", "RELUCTANCE_TERMINAL", "REL_GLOBAL"}    # o circuito magnético: ElementLK no arquivo, mas não liga no elétrico


def _folha_lk(fl):
    """O circuito de potência de uma folha, para as contas de curto: {"fios", "els" ({nome: peça com os terminais de
    _terminais_lk}), "acha" (o trecho ligado por fio de um item, como em _redes), "nome" ({trecho: nome}, _nomeia), "cegas" (os
    nomes escritos nas peças de terminais desconhecidos)}. Os fios na ordem do arquivo, também os de um ponto só (ligam dois que
    se cruzam ali); sem os desativados e os magnéticos; e, no fim, o que o Gecko põe no lugar de uma peça "em curto" ("ponte")."""
    els, cegas, pontes = {}, set(), []
    for e in fl["elementos"]:
        if e.get("id_gecko") in MAGNETICAS:
            continue
        ts = _terminais_lk(e)
        if ts and e.get("id_gecko") == "LRel":          # o indutor-relutância: elétrico de um lado, magnético do outro
            ts = [t for t in ts if t["lista"] == "e"]
        if ts is None:
            cegas |= {r for r in e["entradas"] + e["saidas"] if r}
        elif ts:
            els[e["nome"]] = dict(nome=e["nome"], uid=e["uid"], tipo=e["tipo"], dom="LK", ativo=e.get("ativo", True), entradas=[], x=e["x"], y=e["y"],
                                  tamanho=e.get("tamanho") if e["tipo"] == "SUBCIRCUIT" else None, id_gecko=e.get("id_gecko"), terminais=ts)
            if e.get("curto") and e["tipo"] != "SUBCIRCUIT":
                lado = lambda q: [[t["x"], t["y"]] for t in ts if t["lista"] == q]
                pontes += [dict(dom="LK", pts=_passo_a_passo([a, b]) if a < b else [a, b], rotulo="", ponte=True) for a, b in zip(lado("e"), lado("s"))]
    fios = [w for w in fl["fios"] if w["dom"] == "LK" and w["pts"]]
    for p in reversed(fl.get("pontos") or []):
        fios.insert(p["antes"], p)
    return _nomeia([w for w in fios if w.get("ativo", True) and not w.get("magnetico")] + pontes, els, cegas)


def _nomeia(fios, els, cegas):
    """Quem está ligado com quem, e o nome de cada trecho: o único que há nele ou, com nomes diferentes, o que o Gecko escolhe."""
    acha, _, terms, _ = _redes({"fios": fios, "elementos": [dict(e, terminais=[dict(t, dom="LK") for t in e["terminais"]]) for e in els.values()]}, "LK", nomes=False)
    areas = defaultdict(list)                        # {trecho: [[pontos, pontas, nome]]}, os fios e depois os terminais
    for k, w in enumerate(fios):
        areas[acha(("w", k))].append((w["pts"], w["pts"][:1] + w["pts"][-1:], w.get("rotulo") or ""))
    for e, i, t in terms:
        areas[acha(("t", e["nome"], i))].append(([(t["x"], t["y"])],) * 2 + (t["rotulo"] or "",))
    nome = {}
    for x, lista in areas.items():
        nomes = {r for _, _, r in lista if r}
        if nomes:
            nome[x] = nomes.pop() if len(nomes) == 1 else _nome_no_gecko(lista)
    return {"fios": fios, "els": els, "acha": acha, "nome": nome, "cegas": cegas}


def _nome_no_gecko(lista):
    """O nome que vale num trecho com nomes diferentes, juntando os pedaços dele na ordem do Gecko (NetzlisteAllg.testMergeConnection
    e PotentialArea.mergePotential): cada um com os seguintes que encostam nele, e vale o nome do primeiro; o que juntou vai para o
    fim da lista, e começa outra volta. Por isso não é sempre o do primeiro fio do arquivo."""
    areas = [[set(map(tuple, pts)), set(map(tuple, pontas)), r] for pts, pontas, r in lista]
    juntou = True
    while juntou and len(areas) > 1:
        juntou, ja, ordem = False, set(), dict(enumerate(areas))        # ordem: a lista desta volta, com o que juntou no fim
        em, na_ponta = defaultdict(list), defaultdict(list)             # {ponto: quem passa por ele}, {ponto: quem tem uma ponta nele}
        for j, a in enumerate(areas):
            for p in a[0]:
                em[p].append(j)
        for j, a in enumerate(areas):                    # um ponto que só um tem não junta mais ninguém: sai da conta
            a[0], a[1] = {p for p in a[0] if len(em[p]) > 1}, {p for p in a[1] if len(em[p]) > 1}
            for p in a[1]:
                na_ponta[p].append(j)
        encostam = lambda x, k: [j for p in x[0] for j in na_ponta.get(p, ()) if j > k] + [j for p in x[1] for j in em[p] if j > k]
        for i, a in enumerate(areas):
            fila = encostam(a, i)                        # os seguintes que encostam nele, um a um na ordem da lista; o que ele
            heapq.heapify(fila)                          # junta traz os que encostam no que juntou, daquele ponto em diante
            while fila:
                j = heapq.heappop(fila)
                if j in ja:
                    continue
                b = areas[j]
                for x in encostam(b, j):
                    heapq.heappush(fila, x)
                a[0] |= b[0]
                a[1] |= b[1]
                a[2] = a[2] or b[2]
                ja.add(j)
                ordem.pop(i, None)
                ordem.pop(j, None)
                ordem[i] = a
                juntou = True
        areas = list(ordem.values())
    return areas[0][2] or next((a[2] for a in areas if a[2]), "")


def _causa_do_curto(g, e):
    """"fio" (os fios já ligam os dois terminais da peça), "nome" (só o nome igual) ou None (não está em curto)."""
    if e["tipo"] == "TERM" or e["id_gecko"] in ("CKT_GLOBAL", "LRel") or not e["ativo"] or len(e["terminais"]) != 2:
        return None
    a, b = e["terminais"]
    if (a["x"], a["y"]) == (b["x"], b["y"]):         # dois terminais de dentro no mesmo borne: a tela já avisa
        return None
    ra, rb = (g["acha"](("t", e["nome"], i)) for i in (0, 1))
    return "fio" if ra == rb else "nome" if g["nome"].get(ra) and g["nome"].get(ra) == g["nome"].get(rb) else None


def _passo_a_passo(pts):
    """Os pontos de um fio, um por passo da grade."""
    out = [tuple(pts[0])]
    for x1, y1 in map(tuple, pts[1:]):
        x0, y0 = out[-1]
        sx, sy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
        if sx and sy:                                # torto (o Gecko não faz): fica como está
            out.append((x1, y1))
            continue
        out += [(x0 + sx * k, y0 + sy * k) for k in range(1, abs(x1 - x0) + abs(y1 - y0) + 1)]
    return out


def _sem_o_trecho(g, e):
    """Os fios da folha sem o trecho reto de um terminal ao outro da peça: {índice do fio: [pedaços que sobram]}, só os que
    mudam. None: não há fio no trecho todo, ele não passa por baixo da peça (os dois bornes do mesmo lado de um bloco) ou outra
    ligação chega no meio dele (cortar soltaria o que não é da peça)."""
    a, b = ((t["x"], t["y"]) for t in e["terminais"])
    if a[0] != b[0] and a[1] != b[1]:
        return None
    (x0, x1), (y0, y1) = sorted((a[0], b[0])), sorted((a[1], b[1]))
    dentro = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    meio = {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)} - {a, b}
    if e["tamanho"] and not any(e["x"] <= x < e["x"] + e["tamanho"][0] and e["y"] <= y < e["y"] + e["tamanho"][1] for x, y in meio):
        return None
    if any((t["x"], t["y"]) in meio for x in g["els"].values() for t in x["terminais"]):
        return None
    if "passos" not in g:                            # (a mesma folha serve a todas as peças marcadas)
        g["passos"] = [_passo_a_passo(w["pts"]) for w in g["fios"]]
    mudam, cobertos, pontas, sobram = {}, set(), set(), []
    for k, w in enumerate(g["fios"]):
        pts, pedacos, atual = g["passos"][k], [], []
        if len(pts) == 1 or w.get("ponte"):              # um ponto só ou uma peça "em curto" do Gecko: não é fio de cortar, mas liga ali
            sobram.append([pts[0], pts[-1]])
            continue
        for p, q in zip(pts, pts[1:]):
            if dentro(p) and dentro(q):
                cobertos.add(frozenset((p, q)))
                pedacos.append(atual); atual = []
            else:
                atual = (atual or [p]) + [q]
        pedacos = [p for p in pedacos + [atual] if len(p) > 1]
        if pedacos != [pts]:
            mudam[k] = pedacos
            pontas |= {pts[0], pts[-1]}
        sobram += pedacos
    if len(cobertos) < (x1 - x0) + (y1 - y0):
        return None
    if any({p[0], p[-1]} & meio or set(p) & meio & pontas for p in sobram):
        return None
    return mudam


def plano_separa(g, nome):
    """O que separa os terminais de uma peça em curto, sem mexer em nada (g: _folha_lk): {"fios": {(pontos, rótulo, vez) de um fio
    (vez: o k-ésimo igual da folha): [(pontos, rótulo) do que fica]}, "rotulos": {(peça, lista, k, interno): (o nome de antes, o novo)}, "no": o nome do nó, que ficou
    de um lado só, "fio": algum fio foi cortado, "depois": a folha já separada}. None: não é só tirar o trecho debaixo dela e o
    nome repetido (o fio dá a volta por fora, outra ligação chega no meio, os nomes se misturam).
    Cortado o fio, o nome fica em cada metade, e nomes iguais ligam: ele continua de um lado só, o que tem mais fios com ele (os
    que não foram cortados) e, no empate, o do começo do fio cortado, onde o desenho o escreve. O plano que criasse uma ligação
    nova ou soltasse o que não é da peça (_estraga) não sai: ela fica só marcada."""
    e = g["els"].get(nome)
    causa = _causa_do_curto(g, e) if e else None
    if causa is None:
        return None
    bornes = [("t", nome, i) for i in (0, 1)]
    no = g["nome"].get(g["acha"](bornes[0]), "")
    mudam = _sem_o_trecho(g, e) if causa == "fio" else {}
    if mudam is None or no and no in g["cegas"]:
        return None
    novos = [(k, dict(w, pts=[list(q) for q in p]) if k in mudam else w) for k, w in enumerate(g["fios"]) for p in mudam.get(k, [w["pts"]])]
    n = _nomeia([w for _, w in novos], g["els"], g["cegas"])
    lados = [n["acha"](b) for b in bornes]
    if lados[0] == lados[1]:                         # ainda ligados por fora
        return None
    nomes = [n["nome"].get(x, "") for x in lados]
    fios = [[j for j in range(len(novos)) if n["acha"](("w", j)) == x] for x in lados]
    ts = [[(x["nome"], i) for x in g["els"].values() if x["ativo"] for i in range(len(x["terminais"])) if n["acha"](("t", x["nome"], i)) == lado] for lado in lados]
    tira, poe = {}, {}                               # {índice do fio novo: nome}, {(peça, terminal): nome}
    if no:
        com_nome = [sum(1 for j in fios[l] if novos[j][0] not in mudam and novos[j][1].get("rotulo") == no) for l in (0, 1)]
        comeco = next((tuple(g["fios"][k]["pts"][0]) for k in sorted(mudam) if g["fios"][k].get("rotulo") == no), None)
        fica = 0 if com_nome[0] > com_nome[1] else 1 if com_nome[1] > com_nome[0] else 1 if comeco and n["acha"](("p",) + comeco) == lados[1] else 0
        so_ela = [not fios[l] and ts[l] == [(nome, l)] for l in (0, 1)]          # um lado sem mais nada além da peça
        # o terminal do subcircuito (e o global) guarda o nome dele
        externo = [any((g["els"][x]["tipo"] == "TERM" or g["els"][x]["id_gecko"] == "CKT_GLOBAL") and g["els"][x]["terminais"][i]["rotulo"] == no
                       for x, i in ts[l]) for l in (0, 1)]
        if so_ela[fica] and not so_ela[1 - fica] or externo[1 - fica]:
            if externo[fica]:
                return None
            fica = 1 - fica
        elif nomes[fica] and nomes[fica] != no and nomes[1 - fica] == no and not externo[fica]:
            fica = 1 - fica                          # deste lado outro nome já responde
        if nomes[fica] != no:                        # o fio do nome saiu inteiro: o nome vai para o que ficou daquele lado
            if nomes[fica]:                          # (que já responde por outro)
                return None
            if fios[fica]:
                tira[fios[fica][0]] = no
            else:
                poe[next((t for t in ts[fica] if t[0] != nome), (nome, fica))] = no
        sai = 1 - fica
        outros = {v for x, v in n["nome"].items() if x not in lados} | n["cegas"]
        limpa = lambda r: nomes[sai] == no or nomes[sai] in outros or r == no   # o nome que não valia: não liga nada de novo nem volta a valer
        if any(novos[j][1].get("rotulo") and limpa(novos[j][1]["rotulo"]) for j in fios[sai]) or \
                any(r and limpa(r) for x, i in ts[sai] for r in [g["els"][x]["terminais"][i]["rotulo"]]):
            tira.update({j: "" for j in fios[sai] if limpa(novos[j][1].get("rotulo") or "")})
            pontos = {tuple(p) for j in fios[sai] for p in novos[j][1]["pts"]} | {(g["els"][x]["terminais"][i]["x"], g["els"][x]["terminais"][i]["y"]) for x, i in ts[sai]}
            poe.update({(x["nome"], i): "" for x in g["els"].values() for i, t in enumerate(x["terminais"])   # a desativada também
                        if t["rotulo"] and limpa(t["rotulo"]) and ((x["nome"], i) in ts[sai] or not x["ativo"] and (t["x"], t["y"]) in pontos)})
            if any(g["els"][x]["id_gecko"] == "CKT_GLOBAL" for x, _ in poe):
                return None
    novos = [(k, dict(w, rotulo=tira.get(j, w.get("rotulo") or ""))) for j, (k, w) in enumerate(novos)]
    els = {x: dict(v, terminais=[dict(t, rotulo=poe.get((x, i), t["rotulo"])) for i, t in enumerate(v["terminais"])]) for x, v in g["els"].items()}
    depois = _nomeia([w for _, w in novos], els, g["cegas"])
    if _causa_do_curto(depois, els[nome]) or _estraga(g, depois, nome):
        return None
    chave = lambda w: (tuple(map(tuple, w["pts"])), w.get("rotulo") or "")
    trocas, vez, viram = {}, Counter(), defaultdict(list)
    for k, w in novos:
        viram[k].append(chave(w))
    for k, w in enumerate(g["fios"]):
        fim = viram[k]
        if fim != [chave(w)]:
            if len(w["pts"]) < 2 or w.get("ponte"):      # (um nome que só um fio de um ponto tem)
                return None
            trocas[(*chave(w), vez[chave(w)])] = fim
        vez[chave(w)] += 1
    rotulos = {(x, t["lista"], t["k"], t.get("interno")): (t["rotulo"], poe[x, i]) for x, i in poe for t in [g["els"][x]["terminais"][i]] if t["rotulo"] != poe[x, i]}
    if not trocas and not rotulos:
        return None
    return {"fios": trocas, "rotulos": rotulos, "no": no, "fio": bool(mudam), "depois": depois}


def _estraga(g, depois, nome):
    """O corte da peça ligou o que estava separado, ou separou o que não é ela? Todo terminal do nó dela fica de um dos dois
    lados, e nenhum outro nó muda."""
    no = lambda f, t: f["nome"].get(f["acha"](t)) or f["acha"](t)
    ts = [("t", e["nome"], i) for e in g["els"].values() if e["ativo"] for i in range(len(e["terminais"]))]
    lados, veio, foi = {no(depois, ("t", nome, i)) for i in (0, 1)}, {}, {}
    for t in ts:
        a, d = no(g, t), no(depois, t)
        if veio.setdefault(d, a) != a or a == no(g, ("t", nome, 0)) and d not in lados or a != no(g, ("t", nome, 0)) and foi.setdefault(a, d) != d:
            return True
    return False


def curtos_da_folha(fl):
    """As peças de dois terminais em curto numa folha: {nome: {"uid", "causa": "fio" (os fios já ligam os dois) | "nome" (só o
    nome igual), "no": o nome do nó, "corta": o editor sabe separar (plano_separa), "bornes": onde estão os dois terminais}}."""
    g, out = _folha_lk(fl), {}
    for e in g["els"].values():
        causa = _causa_do_curto(g, e)
        if causa:
            out[e["nome"]] = {"uid": e["uid"], "causa": causa, "no": g["nome"].get(g["acha"](("t", e["nome"], 0)), ""), "corta": plano_separa(g, e["nome"]) is not None,
                              "bornes": [[t["x"], t["y"]] for t in e["terminais"]]}
    return out


def poe_curtos(r):
    """As peças em curto de cada folha, para a página marcar (folhas[f]["curtos"], só onde há)."""
    for fl in r["folhas"].values():
        c = curtos_da_folha(fl)
        if c:
            fl["curtos"] = c
    return r


def _escreve_rotulos(t, trocas):
    """Os nomes de nó escritos no arquivo: trocas = {(folha, peça, "e" | "s", k): (o de antes, o novo)}; onde já não é o de antes,
    fica como está."""
    por_peca = {}
    for (fid, nome, lista, k), par in trocas.items():
        por_peca.setdefault((fid, nome), []).append((lista, k, par))
    def troca(m):
        d = _campos(m.group(3))
        b = m.group(0)
        for lista, k, (antes, novo) in por_peca.get((d.get("parentSheetIdentifier", "0").strip(), d.get("idStringDialog", "").strip()), ()):
            campo = "labelAnfangsKnoten[]" if lista == "e" else "labelEndKnoten[]"
            nomes = d.get(campo, "").strip().split("/")[1:]
            if k < len(nomes) and nomes[k] == (antes or "NIX_NIX_NIX"):
                nomes[k] = novo or "NIX_NIX_NIX"
                d[campo] = "".join("/" + x for x in nomes)
                b = re.sub(r"\n" + re.escape(campo) + r" [^\n]*", lambda _: f"\n{campo} {d[campo]}", b, count=1)
        return b
    return BLOCO_EL.sub(troca, t) if por_peca else t


def _chave_fio(m):
    """(folha, pontos, rótulo) do bloco de um fio do arquivo; None: um que _folha_lk não conta entre os que se cortam."""
    d = _campos(m.group(2))
    xy, folha = _xy_bloco(m.group(2))
    rot = d.get("label", "").strip()
    if len(xy) < 2 or d.get("connectorType", "").strip() == "2" or d.get("enabledShorted", "1").strip() == "0":
        return None
    return folha, tuple(xy), "" if rot == "NIX_NIX_NIX" else rot


def _numera_fios(t):
    """Os blocos dos fios de potência numerados de novo, em sequência."""
    n = iter(range(10 ** 6))
    return re.sub(r"\nverbindungLK\s+\(\d+\)\n", lambda _: f"\nverbindungLK  ({next(n)})\n", t)


def _era_pelo_nome(g, e):
    """"nome" se a peça já tinha o mesmo nome escrito nos dois terminais (um arquivo salvo depois de uma rodada)."""
    nomes = [q["rotulo"] for q in e["terminais"]]
    return "nome" if nomes[0] and nomes[0] == nomes[-1] else ""


def _corta(t, folhas, pares):
    """O texto do arquivo com as peças pares = [(folha, nome)] separadas: (texto, [{"folha", "nome", "no", "fio"}], [o que cada
    corte mudou, para _refaz])."""
    gs, feitos, cortes, trocas = {}, [], [], {}
    partes, fim = [], 0                              # [texto, fio, texto, fio, …, texto]; um fio: [chave, o bloco dele]
    for m in BLOCO_FIO.finditer(t):
        if m.group(1) == "LK":
            partes += [t[fim:m.start()], [_chave_fio(m), m.group(0)]]
            fim = m.end()
    partes.append(t[fim:])
    por_nome = {}
    for fid, nome in pares:
        g = gs.get(fid) or _folha_lk(folhas[fid])
        e = g["els"].get(nome)
        if e and not _causa_do_curto(g, e):          # o corte de outra, no mesmo lugar, já a separou
            continue
        plano = plano_separa(g, nome)
        if plano is None:
            raise ErroMotor(lingua.tr("editor.nao_separa", nome=nome))
        fios, fica, vez, k = [], [], Counter(), -1
        for w in partes:
            if isinstance(w, str):
                fica.append(w)
                continue
            k += 1                                   # o lugar dele entre os fios do arquivo
            novos = None
            if w[0] and w[0][0] == fid:
                novos = plano["fios"].get((*w[0][1:], vez[w[0]]))
                vez[w[0]] += 1
            if novos is None:
                fica.append(w)
                continue
            m = BLOCO_FIO.match(w[1])
            fica += [[(fid, p, r), w[1][:m.start(2)] + re.sub(r"(?m)^label [^\n]*", lambda _: "label " + (r or "NIX_NIX_NIX"), _com_xy(m.group(2), list(p)), count=1)
                      + "<\\Verbindung>"] for p, r in novos]
            fios.append((w[1], w[0][1], novos, k))
        partes = fica
        if fid not in por_nome:
            por_nome[fid] = {x["nome"]: x for x in folhas[fid]["elementos"]}
        rotulos = {}
        for (x, lista, i, interno), par in plano["rotulos"].items():
            rotulos[fid, x, lista, i] = par
            if interno:                              # o nome de fora de um borne: também no terminal de dentro (o Gecko o refaz por ele)
                rotulos[por_nome[fid][x]["uid"], interno, "s", 0] = par
        for q, (antes, novo) in rotulos.items():
            trocas[q] = (trocas[q][0] if q in trocas else antes, novo)
        gs[fid] = plano["depois"]                    # a peça seguinte da mesma folha parte deste resultado
        feitos.append({"folha": fid, "nome": nome, "no": plano["no"], "fio": plano["fio"]})
        cortes.append({"folha": fid, "uid": e["uid"], "nome": nome, "bornes": [(q["x"], q["y"]) for q in e["terminais"]], "fios": fios, "rotulos": rotulos,
                       "era": _era_pelo_nome(g, e), "ja": set()})
    return _numera_fios(_escreve_rotulos("".join(w if isinstance(w, str) else w[1] for w in partes), trocas)), feitos, cortes


def _refaz(t, corte):
    """O texto com o fio de um corte inteiro de novo, no lugar dele no arquivo (entre nomes de mesma força vale o do fio que vem
    antes); None: algum pedaço dele já não está como o corte o deixou."""
    onde, partes, fim, pos = {}, [], 0, []
    for m in BLOCO_FIO.finditer(t):
        if m.group(1) == "LK":
            pos.append(m.start())
            onde.setdefault(_chave_fio(m), []).append((m.start(), m.end()))
    trocas = []
    for bloco, _, novos, k in corte["fios"]:
        lugar = []
        for p, r in novos:
            if not onde.get((corte["folha"], p, r)):
                return None
            lugar.append(onde[corte["folha"], p, r].pop(0))
        lugar = sorted(lugar) or [(pos[k] if k < len(pos) else len(t),) * 2]   # o fio que saiu inteiro: antes do que era o seguinte
        trocas += [(*lugar[0], bloco)] + [(i, f, "") for i, f in lugar[1:]]
    for i, f, bloco in sorted(trocas):
        partes += [t[fim:i], bloco]
        fim = f
    rotulos, dela = {}, {}
    for (fid, nome, lista, k), (antes, novo) in corte["rotulos"].items():
        # (num bloco, os dos terminais de dentro também são dela: o Gecko refaz os bornes por eles)
        (dela if (fid, nome) == (corte["folha"], corte["nome"]) or fid == corte["uid"] else rotulos)[fid, nome, lista, k] = (novo, antes)
    if corte["era"] != "nome":                       # os dela também, menos o que a deixaria em curto outra vez, pelo nome
        rotulos.update(dela)
    return _numera_fios(_escreve_rotulos("".join(partes) + t[fim:], rotulos))


def _com_os_de_depois(cortes, saiu):
    """Os cortes a desfazer para as peças que saíram: os delas e, da mesma mudança, os que vieram depois no mesmo fio (dois
    resistores colados nele: o corte do segundo partiu um pedaço do primeiro; o que não saiu é cortado de novo)."""
    out = set()
    for i, c in enumerate(cortes):
        if c not in saiu:
            continue
        out.add(i)
        pedacos = {p for _, _, novos, _ in c["fios"] for p, _ in novos}
        for j in range(i + 1, len(cortes)):
            d = cortes[j]
            if d["folha"] == c["folha"] and any(p in pedacos for _, p, _, _ in d["fios"]):
                out.add(j)
                pedacos |= {p for _, _, novos, _ in d["fios"] for p, _ in novos}
    return [cortes[i] for i in sorted(out, reverse=True)]


def _poe_no_gecko(t, t0, gz, feitos):
    """O texto t no Gecko, conferido: as peças de feitos já não estão em curto. Se não deu, o circuito volta ao de antes (t0)."""
    try:
        novo = reabre(t, gz)
        for f in feitos:
            if f["nome"] in (novo["folhas"][f["folha"]].get("curtos") or {}):
                raise ErroMotor(lingua.tr("editor.nao_separa", nome=f["nome"]))
    except Exception as e:
        try:
            reabre(t0, gz)
        except Exception:
            e.mexeu = True                           # nem voltar deu: o passo do desfazer fica (com_desfazer)
            raise e
        raise
    return novo


def _anota_corte(novo, feitos, cortes, refeitos=()):
    """Na resposta: cortados (para a mensagem) e fios_trocados ({folha: [[pontos de antes, [pontos do que ficou]]]}, na ordem em
    que aconteceram: a seleção da página acompanha); e o corte, guardado até a próxima mudança (corta_ao_por)."""
    novo["cortados"] = feitos
    trocas, lista = {}, lambda p: list(map(list, p))
    for c in refeitos:
        trocas.setdefault(c["folha"], []).extend([lista(q), [lista(p)]] for _, p, novos, _ in c["fios"] for q, _ in novos)
    for c in cortes:
        trocas.setdefault(c["folha"], []).extend([lista(p), [lista(q) for q, _ in novos]] for _, p, novos, _ in c["fios"])
    novo["fios_trocados"] = trocas
    editor["cortes"] = cortes
    return novo


def separa(pares):
    """Corta o fio debaixo de peças em curto e tira o nome repetido de um dos lados: pares = [(folha, nome)]. O Gecko reabre o
    circuito uma vez; se o resultado não é o do plano, ele volta ao que era e o erro diz que não deu."""
    arq = ESTADO.with_name("corte.ipes")             # (não o ESTADO: a leitura de outra aba o regrava)
    MOTOR.cmd(f"SAVEAS {arq}")
    t0, gz = _texto(arq)
    folhas = poe_curtos(monta(arq))["folhas"]
    ja = {(fid, c["uid"]) for fid, fl in folhas.items() for nome, c in (fl.get("curtos") or {}).items() if (fid, nome) not in pares}
    t, feitos, cortes = _corta(t0, folhas, pares)
    if not feitos:
        raise ErroMotor(lingua.tr("editor.nao_separa", nome=pares[0][1]))
    for c in cortes:                                 # as outras que estavam em curto antes deste corte (corta_ao_por)
        c["ja"] = ja
    return _anota_corte(_poe_no_gecko(t, t0, gz, feitos), feitos, cortes)


def corta_ao_por(f, alvos=()):
    """A mudança f (pôr, mover ou girar peças, passar um fio) e, se ela deixou uma peça em cima de um fio, o corte dele ali: um
    passo só do desfazer. O que já estava em curto antes dela fica como está (a página marca e oferece o corte), menos as peças
    que ela põe noutro lugar (alvos: os nomes, "SM#nome" num subcircuito). E a peça que acabou de cortar um fio e sai dali na
    mudança seguinte (girada de novo, arrastada mais um pouco) devolve o fio inteiro."""
    alvos = {tuple(str(a).split("#")[-2:]) for a in alvos}
    eh_alvo = lambda fid, fl, nome: ((nome,) if fid == "0" else (fl["nome"], nome)) in alvos
    def arruma(r, ja):
        em_curto = lambda folhas: [(fid, nome) for fid, fl in folhas.items() for nome, c in (fl.get("curtos") or {}).items()
                                   if c["causa"] == "fio" and c["corta"] and (fid, c["uid"]) not in ja]
        bornes = lambda c: next((_terminais_lk(e) for e in (r["folhas"].get(c["folha"]) or {"elementos": []})["elementos"] if e["uid"] == c["uid"]), None)
        saiu = [c for c in editor.get("cortes_antes") or [] if bornes(c) and [(q["x"], q["y"]) for q in bornes(c)] != c["bornes"]]
        novos = em_curto(r["folhas"])
        if not saiu and not novos:
            return r
        arq = ESTADO.with_name("corte.ipes")         # (não o ESTADO: a leitura de outra aba o regrava)
        MOTOR.cmd(f"SAVEAS {arq}")
        t0, gz = _texto(arq)
        t, folhas, refeitos = t0, r["folhas"], []
        for c in _com_os_de_depois(editor.get("cortes_antes") or [], saiu):
            inteiro = _refaz(t, c)
            if inteiro is not None:
                t = inteiro
                refeitos.append(c)
        if refeitos:                                 # com o fio inteiro de novo, a peça pode estar noutro ponto dele
            movidas = {(fid, e["uid"]) for fid, fl in r["folhas"].items() for e in fl["elementos"] if eh_alvo(fid, fl, e["nome"])}
            ja |= {q for c in refeitos for q in c["ja"]} - movidas   # as que já estavam em curto antes dele voltam a estar
            arq.write_bytes(gzip.compress(t.encode()) if gz else t.encode())
            folhas = poe_curtos(monta(arq))["folhas"]
            novos = em_curto(folhas)
        elif not novos:
            return r
        t, feitos, cortes = _corta(t, folhas, novos) if novos else (t, [], [])
        for c in cortes:
            c["ja"] = set(ja)
        novo = _anota_corte(_poe_no_gecko(t, t0, gz, feitos), feitos, cortes, refeitos)
        ficou = {(c["folha"], c["nome"]) for c in refeitos if c not in saiu}   # cortado de novo no mesmo lugar: nada a dizer
        novo["cortados"] = [f for f in feitos if (f["folha"], f["nome"]) not in ficou]
        novo["refeitos"] = list(dict.fromkeys(c["nome"] for c in refeitos if c in saiu))
        if r.get("fios_colados"):                    # os do que foi colado, já em pedaços
            trocas = {tuple(map(tuple, p)): novos_ for lista in novo["fios_trocados"].values() for p, novos_ in lista}
            novo["fios_colados"] = [q for w in r["fios_colados"] for q in trocas.get(tuple(map(tuple, w)), [w])]
        return {**r, **novo}
    def g():
        antes = editor.get("ultimo") or estado()
        ja = {(fid, c["uid"]) for fid, fl in antes["folhas"].items() for nome, c in (fl.get("curtos") or {}).items() if not eh_alvo(fid, fl, nome)}
        r = f()
        try:
            return arruma(r, ja)
        except Exception as e:                       # a mudança pedida vale; a peça em curto fica marcada no desenho
            print(f"{time.strftime('%H:%M:%S')} o fio debaixo da peça não foi cortado: {e!r}", flush=True)  # i18n-ok (log)
            return {**r, **(editor.get("ultimo") or {})}
    return g


def redes_controle(fl):
    """As redes de controle de uma folha (redes_basicas): (rede de um terminal, rede de um rótulo, leitores de cada rede —
    entradas de bloco, GATE, terminal de subcircuito —, fontes controladas por sinal da folha)."""
    rede, rot, terms = redes_basicas(fl, "CONTROL")
    leitores = defaultdict(list)
    for e, i, t in terms:
        if e["tipo"] in ("TERM", "SUBCIRCUIT") or t.get("lado") == "e":
            leitores[rede(e, i)].append((e, i))
    fontes = [e for e in fl["elementos"] if e["dom"] == "LK" and e["tipo"] in ("U", "I") and e.get("ativo", True)
              and int(e["par"].get("sourceType", 0)) == 400 and e["mede"] and e["mede"][0]]
    return rede, rot, leitores, fontes


def nos_medidos(r):
    """Os componentes ligados a cada nó medido por um voltímetro, com o terminal que está no nó: {folha: {rótulo: [{nome,
    x, y}]}} — onde a tela pode pôr a ponta de prova (escolhida pelo usuário, como no terminal de verdade)."""
    out = {}
    for fid, fl in r["folhas"].items():
        rotulos = {n for e in fl["elementos"] if e["tipo"] == "VOLT" for n in (e["mede"] or [])[:2] if n}
        if not rotulos:
            continue
        rede, rot, terms = redes_basicas(fl, "LK")
        d = {}
        for rotulo in sorted(rotulos):
            alvo, vistos = rot(rotulo), set()
            for e, i, t in terms:
                if e["tipo"] != "TERM" and e["nome"] not in vistos and rede(e, i) == alvo:
                    vistos.add(e["nome"])
                    d.setdefault(rotulo, []).append({"nome": e["nome"], "x": t["x"], "y": t["y"], "cx": e["x"], "cy": e["y"]})
        out[fid] = d
    return out


def destinos_controle(r):
    """Aonde chega cada bloco CONST pelas ligações de controle, atravessando os outros blocos de controle e os terminais de
    subcircuito (o Gecko liga o rótulo de fora ao de dentro: é a mesma rede, sem cálculo — o ReglerTERMINAL não leva o
    sinal): num GATE (a chave que ele comanda) ou numa fonte controlada por sinal. Para cada destino, o atraso próprio do
    Gecko entre escrever o CONST (antes do passo s) e o circuito sentir — a ordem de um passo do Gecko é chave lê o GATE →
    resolve o circuito → fontes leem o sinal (valem no passo seguinte) → blocos de controle calculam (todos, numa passada);
    medido: CONST → GATE, s; CONST → fonte, s + 1; com bloco(s) no meio, + 1 (no modelo 03, CONST_S1 → SM → AND → GATE: s + 1).
    Também atravessa o terminal global de controle (o Gecko junta os de mesmo nome, de qualquer folha). Fica de fora o que
    o Gecko ignora: elemento desativado, GATE sem chave. Uma fonte controlada só conta se a rede com o rótulo dela, na folha
    dela, é alimentada por um bloco da mesma folha (o Gecko procura o sinal pelo rótulo entre as saídas de blocos daquela
    folha; o terminal de subcircuito não é bloco).
    Devolve {(folha, nome do CONST): [{"tipo": "chave"|"fonte"|"subcircuito", "nome", "folha", "via", "atraso"}]}."""
    redes = {fid: redes_controle(fl) for fid, fl in r["folhas"].items()}
    globais = defaultdict(list)                          # nome → [(folha, terminal global)]
    for fid, fl in r["folhas"].items():
        for e in fl["elementos"]:
            if e["tipo"] == "GLOBAL_CONTROL" and e.get("ativo", True) and e.get("terminais"):
                globais[e["nome"]].append((fid, e))
    chaves = {fid: {e["nome"] for e in fl["elementos"] if e["tipo"] in CHAVES and e.get("ativo", True)} for fid, fl in r["folhas"].items()}
    nome_folha = {fid: fl["nome"] for fid, fl in r["folhas"].items()}
    subs = {e["uid"]: (fid, e) for fid, fl in r["folhas"].items() for e in fl["elementos"] if e["tipo"] == "SUBCIRCUIT"}
    out = {}
    for fid0, fl0 in r["folhas"].items():
        for c in fl0["elementos"]:
            if c["tipo"] != "CONST" or not c.get("ativo", True):
                continue
            saidas = [i for i, t in enumerate(c.get("terminais") or []) if t.get("lado") == "s"]
            dest = []
            if saidas:
                ini = (fid0, redes[fid0][0](c, saidas[0]))
                visto = {ini: ([], 0)}                   # (folha, rede) → (por onde passou, blocos que calculam no caminho)
                por_bloco = {ini}                        # redes alimentadas por um bloco da própria folha (podem acionar fonte)
                fila = [ini]
                while fila:
                    fid, r_ = fila.pop(0)
                    via, nb = visto[(fid, r_)]
                    rede, _, leitores, _ = redes[fid]
                    for e, i in leitores[r_]:
                        prox = []                        # (folha, rede, via, blocos) a seguir
                        if e["tipo"] == "SUBCIRCUIT":     # entra no SM: a rede do terminal de mesmo nome lá dentro
                            t = e["terminais"][i]
                            dentro = next((x for x in r["folhas"].get(e["uid"], {"elementos": []})["elementos"]
                                           if x["tipo"] == "TERM" and x["nome"] == t.get("interno")), None)
                            if dentro is None:
                                dest.append(dict(tipo="subcircuito", nome=e["nome"], folha=nome_folha[fid], via=via, atraso=None))
                            else:
                                prox.append((e["uid"], redes[e["uid"]][0](dentro, 0), via + [f"{e['nome']}:{t.get('interno')}"], nb))
                        elif e["tipo"] == "TERM":         # sai do SM: a rede do terminal do bloco SUBCIRCUIT na folha de cima
                            pai_ = subs.get(fid)
                            if pai_:
                                fp, sb = pai_
                                k = next((k for k, t in enumerate(sb["terminais"]) if t.get("interno") == e["nome"]), None)
                                if k is not None:
                                    prox.append((fp, redes[fp][0](sb, k), via + [f"{sb['nome']}:{e['nome']}"], nb))
                        elif e["tipo"] == "GLOBAL_CONTROL":  # o mesmo nome em qualquer folha: a mesma rede, sem cálculo
                            prox += [(fx, redes[fx][0](g, 0), via + [f"global {e['nome']}"], nb) for fx, g in globais[e["nome"]] if g is not e]
                        elif e["tipo"] == "GATE":            # só o que comanda uma chave desta folha (sem chave, o Gecko o ignora)
                            ch = (e["mede"] or [""])[0]
                            if ch in chaves[fid]:
                                dest.append(dict(tipo="chave", nome=ch, gate=e["nome"], folha=nome_folha[fid], via=via, atraso=1 if nb else 0))
                        elif e is not c:
                            prox += [(fid, rede(e, j), via + [e["nome"]], nb + 1, True) for j, t in enumerate(e["terminais"]) if t.get("lado") == "s"]
                        for fx, rx, vx, bx, *bloco in prox:
                            if bloco:
                                por_bloco.add((fx, rx))
                            if (fx, rx) not in visto:
                                visto[(fx, rx)] = (vx, bx)
                                fila.append((fx, rx))
                for fid, (_, rot, _, fontes) in redes.items():
                    for f in fontes:
                        q = visto.get((fid, rot(f["mede"][0])))
                        if q and (fid, rot(f["mede"][0])) in por_bloco:
                            dest.append(dict(tipo="fonte", nome=f["nome"], folha=nome_folha[fid], via=q[0], atraso=2 if q[1] else 1))
            out[(fid0, c["nome"])] = dest
    return out


def destinos_fora_do_passo(a, pedido, escrita):
    """Os destinos de um atuador que NÃO sentem no passo pedido, com a escrita no passo dado: [(destino, passo em que sente,
    motivo)]. Destino sem atraso conhecido: passo None."""
    out = []
    for q in a["destinos"]:
        tipo = {"chave": "rodada.destino_chave", "fonte": "rodada.destino_fonte"}.get(q["tipo"], "rodada.destino_subcircuito")
        alvo = lingua.tr(tipo, nome=q['nome'] or q.get('gate', '')) + \
            (f" ({q['folha']})" if q.get("folha") not in (None, "principal") else "")
        if q["atraso"] is None:
            out.append((alvo, None, lingua.tr("rodada.caminho_sub_perdido")))
        elif escrita + q["atraso"] != pedido:
            out.append((alvo, escrita + q["atraso"], lingua.tr("rodada.gecko_leva_minimo", n=q['atraso']) if q["atraso"] == a["atraso_gecko"]
                        else lingua.tr("rodada.atrasos_diferentes")))
    return out


def atraso_gecko(destinos):
    """O atraso próprio do Gecko que o agendamento compensa num atuador: o do destino que sente primeiro (nenhum destino
    se adianta ao pedido; um destino que sentiria depois é avisado). Sem chave nem fonte conhecida: 1 (o da fonte)."""
    conhecidos = [q["atraso"] for q in destinos if q["atraso"] is not None]
    return min(conhecidos) if conhecidos else 1


def atuadores_disponiveis(r):
    """Blocos CONST que o controle pode escrever: nome no código (o rótulo da saída, ou o nome do bloco; dentro de um
    subcircuito, com o prefixo dele na frente: prefixo_sub) → bloco para o SETM, e aonde ele chega (destinos_controle)."""
    out, vistos = [], set()
    destinos = destinos_controle(r)
    for fid, fl in r["folhas"].items():
        if fl.get("ci"):                                 # o CMD de dentro de uma chave ou de um botão é da peça, não do código
            continue
        for e in fl["elementos"]:
            if e["tipo"] != "CONST":
                continue
            bloco = e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}"
            nome = re.sub(r"[^A-Za-z0-9_]", "_", e["saidas"][0] if e["saidas"] and e["saidas"][0] else e["nome"])
            if fid != "0":
                nome = prefixo_sub(fl["nome"]) + "_" + nome
            if nome[:1].isdigit():                       # nome no código (e alvo de acionamento) é um identificador
                nome = "_" + nome
            while nome in vistos:
                nome += "_"
            vistos.add(nome)
            dest = destinos.get((fid, e["nome"]), [])
            out.append({"nome": nome, "bloco": bloco, "folha": fid, "elemento": e["nome"], "destinos": dest,
                        "atraso_gecko": atraso_gecko(dest)})
    return out


# o que foi de fato nas mensagens entre os controladores (Marcelo, 22/10: no diagrama, o rótulo dizia só "mensagem" quando
# o conteúdo era montado em outro arquivo — envia("controle", c["sobe"]), com o dicionário feito num laço no módulo): a cada
# "testar" e a cada rodada, as chaves de cada par de/para, por circuito, com a assinatura do código daquele momento (o diagrama
# diz quando o código mudou depois). Fica no cache (sobrevive a reiniciar); nada vai para o circuito do usuário
VISTAS = ESTADO.with_name("mensagens_vistas.json")


def assinatura_codigo(c):
    return hashlib.sha1(json.dumps(arquivos_de(c), sort_keys=True).encode()).hexdigest()[:16]


def guarda_vistas(trab, c, fonte):
    if not trab:                                         # sem controle: nada a dizer; com controle e nenhuma mensagem, fica
        return                                           # registrado que nada foi (o de antes não passa por atual)
    try:
        d = json.loads(VISTAS.read_text()) if VISTAS.exists() else {}
    except (OSError, ValueError):
        d = {}
    d[str(editor.get("aberto") or "")] = dict(fonte=fonte, quando=time.strftime("%Y-%m-%d %H:%M"), assinatura=assinatura_codigo(c),
                                              pares={k: list(v) for k, v in (trab.vistas or {}).items()})
    try:
        VISTAS.parent.mkdir(parents=True, exist_ok=True)
        tmp = VISTAS.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        arquivos.troca(tmp, VISTAS)
    except OSError:
        pass


def muda_chave_vistas(antiga, nova):
    """Salvar com nome: o registro segue o circuito. De um sem arquivo ("") ele passa para o nome; de outro arquivo (salvar
    como), copia (o arquivo antigo continua com o dele)."""
    try:
        d = json.loads(VISTAS.read_text()) if VISTAS.exists() else {}
        if antiga == nova or antiga not in d:
            return
        d[nova] = d.pop(antiga) if antiga == "" else d[antiga]
        VISTAS.write_text(json.dumps(d, ensure_ascii=False))
    except (OSError, ValueError):
        pass


def esquece_vistas(chave):
    try:
        d = json.loads(VISTAS.read_text()) if VISTAS.exists() else {}
        if d.pop(chave, None) is not None:
            VISTAS.write_text(json.dumps(d, ensure_ascii=False))
    except (OSError, ValueError):
        pass


def vistas_do_circuito(c):
    try:
        v = json.loads(VISTAS.read_text()).get(str(editor.get("aberto") or "")) if VISTAS.exists() else None
    except (OSError, ValueError):
        v = None
    return dict(v, atual=v.get("assinatura") == assinatura_codigo(c)) if v else None


def painel_controle(c=None):
    cid = editor["controle_id"]                         # antes de ler: se outro circuito entra no meio, este id já não vale
    c = c or le_controle()
    ult = editor.get("ultimo")
    do_codigo = {}
    segue_codigo(c, ult, do_codigo)                    # os cartões seguem o código
    insts, erros_ctl, avisos_ctl = instancias_controle(c, ult)
    usados = {i["arquivo"] for i in insts}
    erros, avisos = verifica_arquivos(c, usados)
    entradas = [k for _, k in sinais_da_rodada(ult, "controle")] if ult else []
    atu = atuadores_disponiveis(ult) if ult else []
    nomes = {a["nome"] for a in atu}
    pots = sorted(potenciometros(ult)) if ult else []    # os potenciômetros (o controle ao vivo também mexe neles)
    avisos += [lingua.tr("controle.atuador_nao_existe", a=a) for a in c["atuacoes"] if ult and a not in nomes]
    for v in c.get("vivos") or []:                       # os controles ao vivo que a rodada vai deixar de fora (a página avisa antes)
        if ult and v["alvo"] not in nomes and v["alvo"] not in pots:
            avisos.append(lingua.tr("rodada.vivo_sem_const", alvo=v["alvo"]))
        elif c.get("ativo") and v["alvo"] in c["atuacoes"]:
            avisos.append(lingua.tr("rodada.vivo_e_atuacao", alvo=v["alvo"]))
    avisos += analisa_modulos(c)[1]                     # os riscos do fluxo de módulos (não impedem rodar)
    conferencia = []
    for arq in [a for a in arquivos_de(c) if a in usados and not any(x["arquivo"] == a for x in erros)]:
        cod = arquivos_de(c)[arq]
        if not c.get("controladores"):                  # um controlador só: o de sempre
            conferencia += [dict(x, arquivo=arq) for x in confere_codigo(cod, c["parametros"], c["atuacoes"], entradas if ult else None, atu if ult else None,
                                                                         so_scope=so_scope_de(ult))]
            continue
        vis = [i for i in insts if i["arquivo"] == arq]
        locais_m = entradas if any(i["medidas"] is None for i in vis) else sorted({k for i in vis for k in i["medidas"]})   # "todas": as do circuito
        locais_a = sorted({k for i in vis for k in i["atuacoes"]})
        conferencia += [dict(x, arquivo=arq) for x in confere_codigo(cod, c["parametros"], locais_a, locais_m if ult else None,
                                                                    [{"nome": k} for k in locais_a], extras={"id", "controlador", "subcircuito"},
                                                                    so_scope=so_scope_de(ult))]
    return dict(controle_id=cid, modelo_c=modelo_c(), controle=c, erros=erros, avisos=erros_ctl + avisos + avisos_ctl, erros_controladores=erros_ctl, conferencia=conferencia,
                compartilhados=com_codigo(avisos + avisos_ctl, "importado_compartilhado"),
                entradas=entradas, atuadores=atu, pots=pots, modelo=modelo_codigo("controle"), circuito=bool(ult),
                modelos={**modelos_arquivos(), "modulo": modelo_codigo("modulo"), "outro": modelo_codigo("outro")}, lingua=lingua.atual(),
                modulos=sorted(modulos_de(c)), sem_esquema=variaveis_sem_esquema(c, ult), do_codigo=do_codigo, mensagens_vistas=vistas_do_circuito(c),
                instancias=[{"nome": i["nome"], "arquivo": i["arquivo"], "controlador": (i.get("p") or {}).get("controlador"),
                             "subcircuito": (i.get("p") or {}).get("subcircuito"), "medidas": sorted(i["medidas"]) if i["medidas"] is not None else None,
                             "atuacoes": sorted(i["atuacoes"]) if i["atuacoes"] is not None else None} for i in insts])


def testa_controle(dt, n=3, c=None, pasta_nome="teste_controle"):
    """O botão "testar" do painel: roda iniciar() e n passo() do código guardado (ou de c: a proposta do Claude), no mesmo
    processo à parte da rodada, sem o Gecko: medidas zeradas, os parâmetros do painel e o Ts efetivo (com o Δt da tela).
    Devolve o que o código devolveria (e o que não é atuação marcada), o que mandou ao scope e o que imprimiu; um erro volta
    com a linha, como na rodada."""
    base = le_controle()                                 # uma leitura só: o conferido é o que roda
    confere_de_fora(base)                                # o de outra pessoa: só confirmado (a proposta da IA parte dele)
    c = completa_controle(c or base)
    pasta = ESTADO.with_name(pasta_nome)
    (pasta / "controle.log").unlink(missing_ok=True)     # a saída mostrada é só a deste teste
    ult = editor.get("ultimo")
    if not ult:
        raise ErroMotor(lingua.tr("controle.teste_sem_edicao"))
    segue_codigo(c, ult)
    insts, erros_ctl, _ = instancias_controle(c, ult)
    if erros_ctl:
        raise ErroMotor(erros_ctl[0])
    erros, _ = verifica_arquivos(c, {i["arquivo"] for i in insts})
    if erros:
        raise ErroControle(erros[0]["msg"], erros[0]["linha"], arquivo=erros[0]["arquivo"])
    if not (dt > 0):
        raise ErroMotor(lingua.tr("controle.dt_invalido"))
    entradas = [k for _, k in sinais_da_rodada(ult, "controle")]
    marcadas = set(c["atuacoes"]) & {a["nome"] for a in atuadores_disponiveis(ult)}
    Ts = max(1, arred(ts_efetivo(c) / dt)) * dt
    params = {q["nome"]: q["valor"] for q in c["parametros"]}
    params["Ts"] = Ts
    params.setdefault("dt", dt)                          # o passo da simulação (o PWM no código conta por ele)
    pasta.mkdir(parents=True, exist_ok=True)
    log = open(pasta / "controle.log", "w")
    passos, trab = [], None
    try:
        trab = Controladores(insts, params, log, c["rede"]["latencia"])
        for k in range(n):
            res = trab.pede({"op": "passo", "t": k * Ts, "m": {x: 0.0 for x in entradas}})
            s_ = {x: (v if math.isfinite(v) else None) for x, v in res["s"].items()}   # NaN/infinito no scope(): null (JSON válido)
            passos.append({"t": k * Ts, "a": res["a"], "s": s_, "fora": sorted(x for x in res["a"] if x not in marcadas)})
        if pasta_nome == "teste_controle":               # o do painel (o da proposta da IA não é o código guardado)
            guarda_vistas(trab, c, "testar")
    finally:
        if trab:
            trab.fecha()
        log.close()
    return {"ok": True, "passos": passos, "medidas": entradas, "Ts": Ts, "saida": (pasta / "controle.log").read_text()[-3000:],
            "controladores": [i["nome"] for i in insts] if c.get("controladores") else []}


def confere_controle(c):
    """A configuração que veio da tela, conferida (o código é guardado mesmo com erro de sintaxe, para não se perder)."""
    if not isinstance(c, dict) or not isinstance(c.get("atraso", {}), dict) or \
            not all(isinstance(q, dict) for q in list(c.get("parametros") or []) + list(c.get("acionamentos") or [])):
        raise ErroMotor(lingua.tr("controle.config_malformada"))
    out = controle_padrao()
    out["ativo"] = bool(c.get("ativo"))
    Ts = float(c.get("Ts", out["Ts"]))
    if not (1e-8 <= Ts <= 1.0):
        raise ErroMotor(lingua.tr("controle.ts_faixa"))
    out["Ts"] = Ts
    out["atuacoes"] = [str(a) for a in c.get("atuacoes", []) if IDENT.match(str(a))][:500]
    pars = []
    for q in c.get("parametros", [])[:200]:
        nome = str(q.get("nome", "")).strip()
        if not IDENT.match(nome) or nome == "Ts":
            raise ErroMotor(lingua.tr("controle.parametro_invalido", nome=repr(nome)))
        valor = float(q.get("valor", 0.0))
        if not math.isfinite(valor):
            raise ErroMotor(lingua.tr("controle.parametro_finito", nome=nome))
        pars.append({"nome": nome, "valor": valor, "unidade": str(q.get("unidade", ""))[:20]})
    if len({q["nome"] for q in pars}) != len(pars):
        raise ErroMotor(lingua.tr("controle.parametros_repetidos"))
    out["parametros"] = pars
    at = c.get("atraso") or {}
    modo = str(at.get("modo", "logo"))
    if modo not in ATRASOS:
        raise ErroMotor(lingua.tr("controle.atraso_modos", modos=", ".join(ATRASOS)))
    tau = float(at.get("tempo", 0.0))
    if not (0.0 <= tau <= 1.0):
        raise ErroMotor(lingua.tr("controle.latencia_faixa"))
    out["atraso"] = {"modo": modo, "tempo": tau}
    acs = []
    for q in (c.get("acionamentos") or [])[:500]:     # mudanças no tempo: um bloco CONST ou um parâmetro do controle
        alvo = str(q.get("alvo", ""))
        tipo, _, nome = alvo.partition(":")
        if tipo not in ("CONST", "p") or not IDENT.match(nome):
            raise ErroMotor(lingua.tr("controle.acionamento_alvo", alvo=repr(alvo)))
        t_ac, v_ac = float(q.get("t", 0.0)), float(q.get("valor", 0.0))
        if not (0.0 <= t_ac < 1e3) or not math.isfinite(v_ac):
            raise ErroMotor(lingua.tr("controle.acionamento_valores", alvo=alvo))
        acs.append({"t": t_ac, "alvo": alvo, "valor": v_ac})
    out["acionamentos"] = sorted(acs, key=lambda q: q["t"])
    vivos = c.get("vivos") or []
    if not isinstance(vivos, list) or len(vivos) > VIVOS_MAX:
        raise ErroMotor(lingua.tr("controle.vivos_demais", n=VIVOS_MAX))
    out["vivos"] = []
    for q in vivos:
        v = vivo_conferido(q)
        if not isinstance(v, dict):
            raise ErroMotor(lingua.tr(v, alvo=repr(q.get("alvo", "")) if isinstance(q, dict) else "?"))
        if any(x["alvo"] == v["alvo"] for x in out["vivos"]):
            raise ErroMotor(lingua.tr("controle.vivo_repetido", alvo=v["alvo"]))
        out["vivos"].append(v)
    if c.get("projeto"):                                 # as escolhas da tela de projeto (só com elas a chave existe)
        out["projeto"] = projeto_controle.limpa(c["projeto"])
    codigo = str(c.get("codigo", ""))
    if len(codigo) > ARQ_TAM_MAX:
        raise ErroMotor(lingua.tr("controle.codigo_grande"))
    out["codigo"] = codigo
    arqs = {}
    for k, v in (c.get("arquivos") or {}).items():
        if not ARQ_PY.match(str(k)) or k == "controle.py":
            raise ErroMotor(lingua.tr("controle.arquivo_invalido", arq=repr(k)))
        if not isinstance(v, str) or len(v) > ARQ_TAM_MAX:
            raise ErroMotor(lingua.tr("controle.arquivo_grande", arq=k))
        arqs[str(k)] = v
    # limites só contra um pedido desgovernado (Marcelo, 19/10: o MMC trifásico com 19 DSPs passou dos 30 arquivos de antes)
    if len(arqs) > ARQS_PY_MAX:
        raise ErroMotor(lingua.tr("controle.arquivos_demais"))
    if len(codigo) + sum(len(v) for v in arqs.values()) > CONTROLE_TAM_MAX:
        raise ErroMotor(lingua.tr("controle.controle_grande"))
    out["arquivos"] = arqs
    ctls = []
    if len(c.get("controladores") or []) > 500:
        raise ErroMotor(lingua.tr("controle.controladores_demais"))
    for q in (c.get("controladores") or []):
        if not isinstance(q, dict):
            raise ErroMotor(lingua.tr("controle.controlador_malformado"))
        nome, arq = str(q.get("nome", "")).strip(), str(q.get("arquivo", "controle.py"))
        if not IDENT.match(nome):
            raise ErroMotor(lingua.tr("controle.controlador_nome", nome=repr(nome)))
        if arq != "controle.py" and arq not in arqs:
            raise ErroMotor(lingua.tr("controle.controlador_sem_arquivo", nome=nome, arq=arq))
        lista = lambda k: [str(x) for x in (q.get(k) or []) if isinstance(x, str)][:500]
        meds, atus, subs = lista("medidas"), lista("atuacoes"), lista("subcircuitos")
        if not all(NOME_SINAL.match(x) for x in meds + atus) or not all(NOME.match(x) for x in subs):
            raise ErroMotor(lingua.tr("controle.controlador_nomes_invalidos", nome=nome))
        todas = bool(q.get("todas"))
        if todas and subs:
            raise ErroMotor(lingua.tr("controle.controlador_todas_subs", nome=nome))
        ctls.append({"nome": nome, "arquivo": arq, "todas": todas, "medidas": [] if todas else list(dict.fromkeys(meds)),
                     "atuacoes": list(dict.fromkeys(atus)), "subcircuitos": list(dict.fromkeys(subs))})
    if len({q["nome"] for q in ctls}) != len(ctls):
        raise ErroMotor(lingua.tr("controle.controladores_repetidos"))
    out["controladores"] = ctls
    enxuga_controladores(out)
    lat = float((c.get("rede") or {}).get("latencia", 0.0))
    if not (0.0 <= lat <= 1.0):
        raise ErroMotor(lingua.tr("controle.latencia_rede_faixa"))
    out["rede"] = {"latencia": lat}
    cc = c.get("c") or {}                              # o controle em C: o controle.c (e outros .c/.h dele), à parte dos .py
    if not isinstance(cc, dict) or not isinstance(cc.get("arquivos") or {}, dict):
        raise ErroMotor(lingua.tr("controle.config_malformada"))
    arqs_c = {}
    for k, v in (cc.get("arquivos") or {}).items():
        if not ARQ_C.match(str(k)) or str(k) in ARQS_C_DO_MAISIM:
            raise ErroMotor(lingua.tr("controle.arquivo_c_invalido", arq=repr(k)))
        if not isinstance(v, str) or len(v) > ARQ_TAM_MAX:
            raise ErroMotor(lingua.tr("controle.arquivo_grande", arq=k))
        igual = next((a for a in arqs_c if a.lower() == str(k).lower()), None)
        if igual:                                      # foo.c e Foo.c: no Windows seriam o mesmo arquivo (e a guarda FOO_H, a mesma)
            raise ErroMotor(lingua.tr("controle.arquivo_c_repetido", a=igual, b=k))
        arqs_c[str(k)] = v
    if len(arqs_c) > ARQS_C_MAX:
        raise ErroMotor(lingua.tr("controle.arquivos_c_demais", n=len(arqs_c), max=ARQS_C_MAX))
    sinc = cc.get("sinc") if isinstance(cc.get("sinc"), dict) else {}   # a última comparação Python × C (as impressões dos dois)
    out["c"] = {"usar": bool(cc.get("usar")), "precisao": "float" if cc.get("precisao") == "float" else "double", "arquivos": arqs_c,
                "sinc_auto": bool(cc.get("sinc_auto")),
                "sinc": {"py": str(sinc.get("py", ""))[:40], "c": str(sinc.get("c", ""))[:40], "ok": bool(sinc.get("ok"))} if sinc else {}}
    return out


# como o servidor conversa com os processos dos controladores: "conexao" (multiprocessing.connection — um socket Unix no
# Linux, um pipe nomeado no Windows, com chave; o laço lê as respostas direto, na ordem dos controladores, sem threads) ou
# "pipe" (o stdin/stdout de cada um, com uma thread leitora e uma fila por controlador: o de antes, e o do laço "antigo").
# No Windows, "pipe" até a conexão ser conferida no .exe; MAISIM_CONTROLADORES escolhe
CONEXAO_CONTROLADORES = os.environ.get("MAISIM_CONTROLADORES") or ("pipe" if os.name == "nt" else "conexao")


class Trabalhador:
    """O processo de um controlador (controle_worker.py): manda um pedido e lê a resposta com prazo (separados, para os
    controladores calcularem juntos). conexao: por multiprocessing.connection (o processo se liga ao endereço que recebe
    no ambiente; conecta() espera por ele) em vez do stdin/stdout e da thread leitora."""
    def __init__(self, log, conexao=False, worker="controle_worker.py"):
        env = {**os.environ, "MAISIM_LINGUA": lingua.atual()}   # as mensagens do controle_worker no idioma do pedido
        self.conn = self.ouvinte = None
        if conexao:
            from multiprocessing.connection import Listener
            chave = os.urandom(32)
            self.ouvinte = Listener(authkey=chave)       # o endereço: um socket Unix num arquivo temporário / um pipe nomeado
            env.update(MAISIM_CTL_ENDERECO=self.ouvinte.address, MAISIM_CTL_CHAVE=chave.hex())
            self.proc = subprocess.Popen([sys.executable, "-I", str(AQUI / worker)], stdin=subprocess.DEVNULL,
                                         stdout=log, stderr=log, cwd=str(Path(log.name).parent), env=env)
            return
        self.proc = subprocess.Popen([sys.executable, "-I", str(AQUI / worker)], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=log, text=True, bufsize=1, cwd=str(Path(log.name).parent),
                                     env=env)
        self.fila = queue.Queue()
        lingua.thread(self._le).start()

    def conecta(self, prazo=20):
        """conexao: espera o processo se ligar (até prazo s, ou até ele terminar antes disso)."""
        if self.ouvinte is None:
            return
        aceito = {}

        def aceita():
            try:
                aceito["c"] = self.ouvinte.accept()
            except Exception:                         # o ouvinte fechado (o processo não veio) ou a chave errada
                pass
        th = lingua.thread(aceita, nome="controlador-conecta")
        th.start()
        fim = time.monotonic() + prazo
        while th.is_alive() and time.monotonic() < fim and self.proc.poll() is None:
            th.join(0.05)
        th.join(0.5)                                 # o processo pode ter se ligado e saído logo depois
        try:
            self.ouvinte.close()
        except OSError:
            pass
        self.ouvinte = None
        if "c" not in aceito:
            self.fecha()
            raise ErroControle(lingua.tr("controle.processo_terminou"))
        self.conn = aceito["c"]

    def _le(self):
        for linha in self.proc.stdout:
            self.fila.put(linha)
        self.fila.put(None)

    def manda(self, pedido):
        try:
            if self.conn is not None:
                self.conn.send_bytes(json.dumps(pedido).encode())
                return
            self.proc.stdin.write(json.dumps(pedido) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError, EOFError):
            raise ErroControle(lingua.tr("controle.processo_terminou"))

    def resposta(self, prazo=5):
        if self.conn is not None:
            try:
                pronto = self.conn.poll(prazo)       # o processo que terminou também fica "pronto": o recv dá EOF
                linha = self.conn.recv_bytes() if pronto else None
            except (EOFError, OSError):
                raise ErroControle(lingua.tr("controle.processo_terminou"))
            if not pronto:
                self.fecha()
                raise ErroControle(lingua.tr("controle.nao_respondeu", s=prazo))
        else:
            try:
                linha = self.fila.get(timeout=prazo)
            except queue.Empty:
                self.fecha()
                raise ErroControle(lingua.tr("controle.nao_respondeu", s=prazo))
            if linha is None:
                raise ErroControle(lingua.tr("controle.processo_terminou"))
        r = json.loads(linha)
        if not r.get("ok"):
            raise ErroControle(r.get("erro", "erro"), r.get("linha"), r.get("traceback", ""), r.get("arquivo"), r.get("instancia"))
        return r

    def pede(self, pedido, prazo=5):
        self.manda(pedido)
        return self.resposta(prazo)

    def fecha(self):
        try:
            self.proc.kill()
            self.proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        for f in (self.proc.stdin, self.proc.stdout, self.conn, self.ouvinte):
            try:
                if f is not None:
                    f.close()
            except OSError:
                pass


class Controladores:
    """Os controladores da rodada, cada um no seu processo (isolados: sem memória comum), calculando juntos a cada amostra:
    o servidor manda a amostra a todos e depois recolhe (em paralelo). Cada um recebe só as medidas dele (com o nome local).
    A rede entre eles leva as mensagens: enviada na amostra t, chega na 1ª amostra DEPOIS dela com t_k ≥ t + latência (com
    latência 0, na seguinte: eles calculam juntos, ninguém vê o que o outro mandou na mesma amostra).
    Sem lista de controladores, um só (o controle.py, com tudo): o de sempre."""
    def __init__(self, insts, params, log, latencia=0.0, conexao=None):
        if isinstance(insts, str):                       # só um código: o controle.py de sempre
            insts = [{"nome": "controle", "arquivo": "controle.py", "codigo": insts, "medidas": None, "atuacoes": None}]
        self.insts, self.latencia, self.fila, self.seq, self.trabs = insts, float(latencia), [], 0, []
        self.vistas = {}                                 # "de|para" → as chaves que foram nas mensagens, na ordem do código (mensagens_vistas)
        nomes, prefixar = [i["nome"] for i in insts], len(insts) > 1
        try:
            conexao = CONEXAO_CONTROLADORES == "conexao" if conexao is None else conexao
            for i in insts:                              # os processos sobem juntos; depois, cada um se liga (conexao)
                self.trabs.append(Trabalhador(log, conexao, "controle_worker_c.py" if i.get("linguagem") == "c" else "controle_worker.py"))
            for tb in self.trabs:
                tb.conecta()
            for i, tb in zip(insts, self.trabs):        # carregam juntos
                # scope(): o nome da instância na frente quando há várias — menos o controle.py de sempre ("controle"), que
                # fica com os nomes de antes (as colunas das rodadas não mudam só por existir outro controlador)
                sempre = i["nome"] == "controle" and i["arquivo"] in ("controle.py", "controle.c")
                tb.manda({"op": "carrega", "codigo": i["codigo"], "arquivo": i["arquivo"], "nome": i["nome"], "atuacoes": i["atuacoes"],
                          "p": dict(params, **({"id": i["nome"], **i["p"]} if i.get("p") is not None else {})), "nomes": nomes,
                          "prefixar": prefixar and not sempre, "varios": prefixar,   # o C também: os mesmos nomes no scope
                          "modulos": i.get("modulos") or {}, "outros": i.get("outros") or [],
                          **({"arquivos_c": i["arquivos_c"], "sinais": i["sinais"], "precisao": i["precisao"]} if i.get("linguagem") == "c" else {})})
            for tb in self.trabs:
                tb.resposta(20)
        except BaseException:
            self.fecha()
            raise

    def pede(self, pedido, prazo=5):
        if pedido["op"] != "passo":                      # parâmetros (acionamento de p[...]): para todos
            for tb in self.trabs:
                tb.manda(pedido)
            for tb in self.trabs:
                tb.resposta(prazo)
            return {"ok": True}
        t, m = pedido["t"], pedido["m"]
        folga = 1e-12 * max(1.0, abs(t))
        for i, tb in zip(self.insts, self.trabs):        # a amostra para todos (e as mensagens que chegaram a cada um)
            chegou = sorted((x for x in self.fila if x[2] == i["nome"] and x[0] <= t + folga), key=lambda x: (x[0], x[1]))
            if chegou:
                self.fila = [x for x in self.fila if not (x[2] == i["nome"] and x[0] <= t + folga)]
            mi = m if i["medidas"] is None else {k: m[v] for k, v in i["medidas"].items() if v in m}
            tb.manda({"op": "passo", "t": t, "m": mi, "msgs": [x[3] for x in chegou]})
        a, sc, novas = {}, {}, []
        for i, tb in zip(self.insts, self.trabs):        # e recolhe (eles calcularam juntos)
            r = tb.resposta(prazo)
            a.update(r["a"])
            sc.update(r["s"])
            for env in r.get("env") or []:
                self.vistas.setdefault(f'{i["nome"]}|{env["para"]}', {}).update(dict.fromkeys(env["dados"]))
                self.seq += 1
                novas.append((t + self.latencia, self.seq, env["para"], {"de": i["nome"], "t": t, "dados": env["dados"]}))
        self.fila += novas                               # só depois de todos: nada chega na mesma amostra
        return {"ok": True, "a": a, "s": sc}

    def fecha(self):
        for tb in self.trabs:
            tb.fecha()


RODADAS = Path(os.environ.get("MAISIM_RODADAS") or DADOS / "rodadas")   # scope_*.npz das rodadas (o /maisim/scope lista tudo sob simu/)
# onde as rodadas são publicadas ao vivo ("nenhum": só o .npz). Por 127.0.0.1, não "localhost": o scope só escuta no IPv4,
# e no Windows o "localhost" tenta o ::1 antes, com ~2 s perdidos em cada conexão recusada (eram ~9 s a cada rodada)
SCOPE = os.environ.get("MAISIM_PUBLICA_SCOPE") or f"http://127.0.0.1:{os.environ['MAISIM_PORTA_SCOPE']}"


rodada = {"estado": "parada"}                 # parada | rodando | pausada | fim | erro; t, tfim, progresso, arquivo …
controle_rodada = {"pausa": threading.Event(), "parar": threading.Event(), "copia": None}   # copia: o .ipes de antes do INIT


CHAVES = {"S", "IGBT", "MOSFET", "THYR"}            # o que um GATE pode comandar
COM_PERDA = CHAVES | {"D", "R"}                     # o que um Pv pode aquecer: os LossCalculatable do Gecko (os semicondutores
                                                    # e o resistor do circuito, i²R; ThermPvChip.checkComponentCompatibility)
PERDAS = ("total", "conduction", "switching")       # o que o FLOW lê do Pv (LossComponent.getSaveString)
COM_FLUXO = {"Pv", "Rth", "Cth", "HEAT-SOURCE", "DT"}   # onde um FLOW mede (o CurrentMeasurable térmico: ReglerFlowMeter);
                                                    # o losscomp só vale no Pv (nos outros, o fluxo de calor que passa)
LACOS = ("novo", "antigo")                          # o laço da rodada: sem controle em Python, em blocos (laco_simples, STEPS);
                                                    # com ele, um Ts numa chamada (laco_controle, STEPC); "antigo", um STEP,
                                                    # SETM e GETM por vez, fica para a comparação (desempenho_api.py)
trava_rodada = threading.Lock()
DEVOLVER = ESTADO.with_name("devolver.json")           # CONST de uma rodada em andamento (servidor caiu no meio: devolve na partida)
DEVOLVER_ANTES = ESTADO.with_name("devolver_antes.json")   # o que o servidor de antes deixou (separa_devolver, na partida)
RODANDO = ("preparando", "rodando", "pausada")


def separa_devolver():
    """Na partida, antes de o servidor atender: o devolver.json que existe é de uma rodada interrompida, e vai para outro nome.
    A conferência espera o Gecko (segundos), e lia o mesmo arquivo que uma rodada nova escreve: o ▶ apertado logo depois de
    abrir o MaiSim era tomado por rodada interrompida, e o END no meio dele fazia a simulação recomeçar do zero, sem aviso."""
    try:
        if DEVOLVER.exists():
            arquivos.troca(DEVOLVER, DEVOLVER_ANTES)
    except OSError as e:
        print(f"rodada interrompida: não consegui separar o {DEVOLVER.name} ({e})", flush=True)  # i18n-ok (log)


def recupera_rodada_interrompida(no_comeco=False):
    """Depois da partida (ou logo antes da 1ª rodada, o que vier primeiro; com a trava_rodada): se uma rodada foi interrompida
    (servidor derrubado no meio), termina a simulação no Gecko e devolve os CONST que ela escrevia ao valor de antes.
    no_comeco: a chamada é a do ▶. Sem a resposta do Gecko a rodada é recusada, com o aviso dele: se ele ainda sobe, ela
    poderia pegá-lo pronto um instante depois, com os CONST da interrompida; se é outro, o circuito foi reaberto do arquivo, e
    ela sairia de um desenho que não é o da página, sem dizer onde ficou o que não foi salvo."""
    if gecko.get("devolveu") or not DEVOLVER_ANTES.exists() or rodada.get("estado") in RODANDO:
        return
    try:
        MOTOR.cmd("PING")
    except ErroMotor:                                # o Gecko ainda subindo: fica para a conferência da partida (ou o próximo ▶)
        if no_comeco:
            raise
        return
    if not DEVOLVER_ANTES.exists():                  # o PING conferiu o Gecko, e ele é outro: os valores eram do de antes
        return
    gecko["devolveu"] = True                         # uma vez por partida: o circuito aberto depois já pode ser outro
    try:
        valores = json.loads(DEVOLVER_ANTES.read_text())
        try:
            MOTOR.cmd("END")
        except ErroMotor:
            pass
        if valores:
            MOTOR.cmd(setm_devolve(valores))
        DEVOLVER_ANTES.unlink(missing_ok=True)
        print(f"rodada interrompida: devolvi {len(valores)} CONST ao valor de antes", flush=True)  # i18n-ok (log)
    except (ErroMotor, ValueError, OSError) as e:
        print(f"rodada interrompida: não consegui devolver os CONST ({e}); fica para a próxima partida", flush=True)  # i18n-ok (log)


def escritas_da_rodada(blocos_const, pots, contatos=()):
    """O que uma rodada pode escrever no Gecko ("bloco:parâmetro"): o const de um CONST do circuito, o rON das duas chaves de
    um potenciômetro (potenciometros()) e o CMD de uma chave ou de um botão (contatos: os blocos CMD)."""
    return ({f"{b}:const" for b in blocos_const.values()} | {f"{b}:const" for b in contatos} |
            {f"{q[x]}:rON" for q in pots.values() for x in ("aw", "wb")})


def confere_escritas(lista, permitidas):
    """As escritas de um SETM ("bloco:parâmetro:valor"), conferidas contra a lista do que a rodada pode escrever: uma de fora
    (um C, um parâmetro de fonte, o que fica dentro de um CI) levanta ErroMotor e nada vai para o Gecko."""
    for e in lista:
        alvo = e.rsplit(":", 1)[0]
        if alvo not in permitidas:
            raise ErroMotor(lingua.tr("rodada.escrita_proibida", escrita=alvo))
    return lista


def setm_devolve(valores):
    """O SETM que devolve o que a rodada escreveu: a chave é o nome do CONST, ou "nome:parâmetro" (o rON de um potenciômetro)."""
    return "SETM " + " ".join(f"{b}:{v}" if ":" in b else f"{b}:const:{v}" for b, v in valores.items())


def ocupado():
    if rodada.get("estado") in RODANDO:
        raise ErroMotor(lingua.tr("rodada.ocupado"))


# o Run no MaiSim online (F6 do plano): uma rodada sem fim gasta as horas do plano da pessoa e a CPU da máquina dela. Lá
# ele tem um teto de minutos seguidos (o gateway manda o do plano em /online/limites; sem ele, o menor), pausa sozinho
# quando ninguém está olhando (nem a página do simu nem um Scope abertos) e usa no máximo uma parte da CPU, para o editor
# seguir leve. Continuar dá outro teto inteiro. No desktop, nada disso: o Run anda até o Parar.


def _seg_do_ambiente(nome, padrao):
    """Uma variável em segundos (mais de 0); o que não for número (um erro de digitação) vale o padrão: não impede de subir."""
    try:
        v = float(os.environ.get(nome) or padrao)
    except ValueError:
        v = padrao
    return v if math.isfinite(v) and v > 0 else padrao


RUN_SEM_NINGUEM_S = _seg_do_ambiente("MAISIM_RUN_SEM_NINGUEM_S", 60)   # sem a página do simu e sem um Scope abertos
                                                    # por tanto tempo: pausa (a variável: só os testes encurtam)
RUN_MAX_MIN_PADRAO = 10                             # o teto online quando o gateway não mandou o do plano
run_online = {"max_min": None, "visto": 0.0, "andou": 0.0, "pub": None}


def online():
    return os.environ.get("MAISIM_ONLINE") == "1"


def run_max_min():
    """O teto do Run online, em minutos seguidos rodando: o do plano (gateway, de 1 a 1440), o de MAISIM_RUN_MAX_MIN (a
    imagem; os testes põem frações de minuto) ou o padrão."""
    if not online():
        return None
    if run_online["max_min"]:
        return float(run_online["max_min"])
    try:
        v = float(os.environ.get("MAISIM_RUN_MAX_MIN") or 0)
    except ValueError:
        v = 0
    return v if 0.01 <= v <= 24 * 60 else float(RUN_MAX_MIN_PADRAO)


def run_cpu_teto():
    """A fração de um núcleo que o Run online pode usar (MAISIM_RUN_CPU, padrão 0,5); no desktop, sem freio (None)."""
    if not online():
        return None
    try:
        v = float(os.environ.get("MAISIM_RUN_CPU") or 0.5)
    except ValueError:
        v = 0.5
    return v if 0.05 <= v < 1 else None


def vigia_run_online(inicio):
    """Online, enquanto o Run desta partida anda: pausa no teto (minutos seguidos rodando; a pausa não conta) e quando
    ninguém olha por RUN_SEM_NINGUEM_S (a página do simu pergunta pela rodada com ?vista=1; o Scope aberto chega pela
    resposta do publicador). A pausa vem com o motivo (pausa_motivo), para a página dizer por quê."""
    run_online.update(visto=time.monotonic(), andou=0.0)
    ultimo = time.monotonic()
    while rodada.get("inicio") == inicio and rodada.get("estado") in ("rodando", "pausada"):
        time.sleep(1)
        agora = time.monotonic()
        passo_, ultimo = agora - ultimo, agora
        if rodada.get("inicio") != inicio:                # a rodada mudou durante a espera (parou e outra começou): não é dela
            return
        if rodada.get("estado") != "rodando" or controle_rodada["pausa"].is_set() or controle_rodada["parar"].is_set():
            continue
        run_online["andou"] += passo_
        pub = run_online.get("pub")
        visto = max(run_online["visto"], getattr(pub, "visto", 0.0) or 0.0)
        teto = run_max_min()
        motivo = "teto" if teto and run_online["andou"] >= teto * 60 else \
            "sem_ninguem" if agora - visto >= RUN_SEM_NINGUEM_S else None
        if motivo:
            rodada.update(pausa_motivo=motivo, pausa_teto_min=teto)
            controle_rodada["pausa"].set()
            print(f"o Run pausou sozinho ({motivo}): {run_online['andou'] / 60:.1f} min rodando")   # i18n-ok (log)


def passos_max():
    """O teto de passos por rodada: só onde a máquina é dividida (o MaiSim online põe MAISIM_PASSOS_MAX); no desktop, sem teto."""
    try:
        return max(0, int(os.environ.get("MAISIM_PASSOS_MAX") or 0))
    except ValueError:
        return 0


def velocidade_do_pedido(v):
    """O limite de velocidade da rodada (s simulados por s de relógio): vazio ou 0, sem limite (None); senão de 1e-9 a 1e3."""
    if v in (None, "", 0, "0"):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        x = float("nan")
    if isinstance(v, bool) or not (math.isfinite(x) and 1e-9 <= x <= 1e3):
        raise ErroMotor(lingua.tr("rodada.velocidade_faixa"))
    return x


# os controles ao vivo da rodada em andamento: a página manda o valor (POST /editor/vivo) e o laço da rodada o escreve no
# CONST no começo do bloco seguinte (sem controle em Python) ou do Ts seguinte (com ele). A página nunca fala com o Gecko:
# o valor espera aqui, e só a thread da rodada o aplica — no passo certo, e anotado (vivos.jsonl) para a rodada se repetir
vivos_fila = {"trava": threading.Lock(), "rodada": None, "def": {}, "pend": {}, "seq": {}, "valores": {}}


LOG_TETO = 2 << 20                                     # bytes: o controle.log de uma bancada guarda só o fim (apara_log)
LOG_OLHA = 0.1                                         # s de relógio entre duas olhadas no tamanho do controle.log
QUADRO_PERIODO = 0.25                                  # s de relógio: a bancada em quadros mostra um quadro novo a cada ~0,25 s
SALTO_AMOSTRAS = 2000                                  # por s de relógio, no máximo, no salto entre os quadros (só a tendência)
ATENTO_VALORES = 1_000_000                             # amostras × sinais num bloco do salto com um gatilho armado (8 MB)
VIVOS_ARQ = "vivos.jsonl"                              # na pasta da rodada: o cabeçalho e um movimento por linha
TRECHO_MAX = 1_000_000                                 # "Gravar daqui" (a bancada): amostras de um trecho, no máximo, e
TRECHO_VALORES = 20_000_000                            # amostras × sinais (8 bytes por valor na memória enquanto grava: ~160 MB)
TRECHO_COPIA = (".ipes", ".py", ".c", ".h")            # o que vai da pasta da bancada para a do trecho (com o controle.json e
                                                       # o vivos.jsonl): o circuito, o controle e os movimentos até ali
VIVOS_META = 500                                       # os primeiros movimentos também no meta do .npz (o resumo, a IA)


def movimentos_da_rodada(rel, dt):
    """Os movimentos dos controles ao vivo de uma rodada (o vivos.jsonl da pasta dela), para repetir: [{passo, alvo, valor}],
    na ordem em que foram escritos. rel: a pasta da rodada ou o scope_*.npz dela. O Δt tem que ser o mesmo (o passo é a
    posição do movimento)."""
    p = (RAIZ / rel if not Path(rel).is_absolute() else Path(rel)).resolve()
    d = p.parent if p.is_file() else p
    f = d / VIVOS_ARQ
    if d.parent.resolve() != RODADAS.resolve() or not f.is_file():
        raise ErroMotor(lingua.tr("rodada.vivo_repetir_sem_log"))
    out, dt0 = [], None
    try:
        with open(f, encoding="utf-8") as arq:
            for i, linha in enumerate(arq):
                if i > 1_000_000:
                    break
                if i and not linha.endswith("\n"):     # a última linha pela metade (o MaiSim caiu no meio dela): fica de fora
                    break
                q = json.loads(linha)
                if not isinstance(q, dict):
                    raise ValueError(linha)
                if i == 0:
                    dt0 = float(q.get("dt"))
                    continue
                passo, alvo, valor = int(q["passo"]), str(q["alvo"]), float(q["valor"])
                if passo < 0 or not IDENT.match(alvo) or not math.isfinite(valor):
                    raise ValueError(linha)
                out.append({"passo": passo, "alvo": alvo, "valor": valor})
    except (OSError, ValueError, TypeError, KeyError) as e:
        raise ErroMotor(lingua.tr("rodada.vivo_repetir_ilegivel", erro=e)) from e
    if dt0 is None or abs(dt0 - dt) > 1e-12 * dt:
        raise ErroMotor(lingua.tr("rodada.vivo_repetir_dt", dt0=f"{dt0:g}" if dt0 else "?", dt=f"{dt:g}"))
    return out


def mostra_vivos():
    """As posições dos controles ao vivo (vivos_fila["valores"]) no andamento da rodada, que a página lê (com a trava dos
    vivos): já quando o valor chega, e não só quando o laço o aplica — pausada, ou num bloco demorado, o desenho voltaria."""
    vals = vivos_fila["valores"]
    rodada["vivos"] = [dict(x, valor=vals.get(x["alvo"], x["valor"])) for x in rodada.get("vivos") or []]


def vivo_recebe(corpo):
    """POST /editor/vivo {alvo, valor, rodada?, seq?, quem?}: guarda o valor para o laço aplicar (o último de cada controle vale).
    rodada: o "inicio" da rodada que a página viu (um valor de uma rodada que já acabou não vale para a seguinte); seq: a ordem
    dos movimentos de um controle (um pedido repetido pela rede que chega depois de um mais novo não volta o botão); quem: a
    página que mandou — a ordem é só entre os pedidos dela (o seq é o relógio do aparelho, e o de outro pode estar adiantado:
    entre duas páginas, vale o que chegou por último)."""
    alvo = str(corpo.get("alvo", ""))
    with vivos_fila["trava"]:
        if rodada.get("estado") not in ("rodando", "pausada") or vivos_fila["rodada"] is None:
            raise ErroMotor(lingua.tr("rodada.nenhuma_rodando"))
        if corpo.get("rodada") not in (None, "") and str(corpo.get("rodada")) != str(vivos_fila["rodada"]):
            raise ErroMotor(lingua.tr("rodada.vivo_outra_rodada"))
        v = vivos_fila["def"].get(alvo)
        if v is None:
            raise ErroMotor(lingua.tr("rodada.vivo_desconhecido", alvo=alvo))
        x = corpo.get("valor")
        if isinstance(x, bool) and v["tipo"] != "botao":
            x = v["max"] if x else v["min"]
        try:
            x = float(x)
        except (TypeError, ValueError):
            x = float("nan")
        if not math.isfinite(x):
            raise ErroMotor(lingua.tr("rodada.vivo_valor", alvo=alvo))
        seq = corpo.get("seq")
        seq = int(seq) if isinstance(seq, (int, float)) and not isinstance(seq, bool) and math.isfinite(seq) else None
        quem = (alvo, str(corpo.get("quem") or "")[:40])
        if seq is not None and seq <= vivos_fila["seq"].get(quem, -1):
            return {"ok": True, "ignorado": True, "valores": dict(vivos_fila["valores"])}
        if seq is not None:
            vivos_fila["seq"][quem] = seq
        x = valor_do_vivo(v, x)
        if v["tipo"] == "aperta":                        # o botão de apertar: todos os apertos e solturas, com o instante do
            vivos_fila["pend"].setdefault(alvo, []).append((x, time.monotonic()))   # relógio (um clique cabe num bloco só: o
        else:                                            # último valor sozinho o perderia)
            vivos_fila["pend"][alvo] = x
        if v["tipo"] != "pulso":                         # a página mostra já o valor pedido (o pulso volta sozinho)
            vivos_fila["valores"][alvo] = x
            mostra_vivos()
        return {"ok": True, "valor": x, "valores": dict(vivos_fila["valores"])}


def virar_rodada():
    """POST /editor/virar_rodada (a bancada): as posições de agora dos controles ao vivo viram os valores do circuito (o
    CONST de cada botão e chave; a posição de cada potenciômetro), numa edição que o Ctrl+Z desfaz, e a bancada para. A
    página começa então uma rodada normal, com fim, de t = 0: o resultado se refaz só com o .ipes (o que vai para o artigo).
    A ordem importa: a foto das posições antes do Parar (no fim, os valores dos controles somem e os CONST voltam ao de
    antes), e a escrita depois do fim (com a rodada andando, o circuito não muda)."""
    f = controle_rodada.get("posicoes")
    if rodada.get("estado") not in ("rodando", "pausada") or f is None:
        raise ErroMotor(lingua.tr("rodada.virar_sem_bancada"))
    pos = f()
    controle_rodada["parar"].set()
    prazo = time.time() + 60
    while rodada.get("estado") in RODANDO and time.time() < prazo:
        time.sleep(0.05)
    if rodada.get("estado") in RODANDO:
        raise ErroMotor(lingua.tr("rodada.virar_nao_parou"))
    lista = [{"alvo": q["alvo"], "valor": q["valor"]} for q in pos]

    def escreve():
        for q in pos:
            if q["pot"]:
                pot_muda(q["elemento"], [q["folha"]], None, q["valor"])
            else:
                executa("SETP", [q["bloco"], "const", q["valor"]])
        return dict(estado(), posicoes=lista, rodada=dict(rodada))
    with trava_edicao:
        ocupado()                                        # o ▶ de outra janela pode ter vindo logo depois do fim
        if not pos:                                      # sem controle ao vivo: só para (a rodada nova é a de sempre)
            return dict(estado(), posicoes=lista, rodada=dict(rodada))
        return com_desfazer(escreve, lingua.tr("rodada.virar_descr", lista=", ".join(f"{q['alvo']} = {q['valor']:g}" for q in pos)),
                            manter_se_falhar=True)()     # (parte das posições pode já ter sido escrita)


def rodar(c, ctl_de_fora=None):
    """Uma rodada por vez: a preparação (ler o circuito, abrir o processo do controle, INIT) já conta como ocupado.
    ctl_de_fora: um controle que não é o guardado (a proposta do Claude, no modo autônomo) — só por chamada interna."""
    with trava_edicao, trava_rodada:                     # a edição que está no meio termina antes (e a que espera é recusada)
        ocupado()
        editor["cortes"] = None                          # a rodada escreve nomes em todos os terminais: o corte de antes já não se refaz
        recupera_rodada_interrompida(no_comeco=True)   # o ▶ antes da conferência da partida: primeiro os valores de antes voltam
        anterior = dict(rodada)
        rodada.clear()
        controle_rodada["copia"] = None
        rodada.update(estado="preparando")
    try:
        return _rodar(c, ctl_de_fora)
    except BaseException:
        if rodada.get("estado") == "preparando":
            rodada.clear()
            rodada.update(anterior)
        raise


MEDIDA_SEM_PECA = re.compile(r'Error in measurement component (\S+)\s+The label reference "([^"]*)" references to a disabled component')


def inicia_gecko(dt, tfim, bancada=False):
    """O INIT da rodada. Um medidor de um nó sem nenhuma peça ativa ligada o Gecko recusa ("references to a disabled
    component"; um nó só com pinos de CI ou de subcircuito ele mede, com o patch 0017); antes do patch 0015 ele só imprimia o
    erro e a rodada andava num núcleo sem preparo, toda em zero e sem aviso. Agora o erro volta com a mensagem do MaiSim.
    bancada: o INIT sem fim (INITB, patch 0016) — o Gecko anda até o END, sem a gravação por passo dele (a parede de 2³¹
    passos, ~36 min com Δt = 1 µs) e sem gravar o tfim no circuito (o Salvar gravaria o tfim enorme de um INIT comum)."""
    try:
        MOTOR.cmd(f"INITB {dt!r}" if bancada else f"INIT {dt!r} {tfim!r}")
    except ErroMotor as e:
        if bancada and ("SEM_BANCADA" in str(e) or desconhece(e, "INITB")):
            raise ErroMotor(lingua.tr("rodada.bancada_sem_patch")) from e
        m = MEDIDA_SEM_PECA.search(str(e))
        if m:
            raise ErroMotor(lingua.tr("rodada.medida_sem_peca", med=m.group(1), rotulo=m.group(2))) from e
        raise


def _rodar(c, ctl_de_fora=None):
    """Começa a simulação do circuito aberto (em segundo plano) e publica no /maisim/scope: ao vivo e scope_<nome>.npz
    (Comparar), com o .ipes exato ao lado. Sinais: a saída de cada bloco de controle da folha principal (medidores e o
    resto), com o nome do rótulo da saída, e os medidores de dentro dos subcircuitos (SM_1_<rótulo>). Pausar, continuar e parar entre um bloco de passos e outro."""
    dt, tfim = float(c.get("dt", 1e-6)), float(c.get("tfim", 0.04))
    nome = str(c.get("nome", "") or lingua.tr("editor.nome_rodada_padrao")).strip()
    if not re.match(r"^[A-Za-z0-9_\-]{1,40}\Z", nome):
        raise ErroMotor(lingua.tr("rodada.nome_invalido"))
    if not (1e-9 <= dt <= 1e-2) or not (dt < tfim <= 10.0):
        raise ErroMotor(lingua.tr("rodada.passo_tfim_faixa"))
    # a bancada (o modo run, §9 do plano): uma simulação só, sem fim, que anda em blocos até o Parar; o tfim do pedido vira a
    # janela da tela (o Scope mostra os últimos tfim segundos, e só isso fica na memória e na gravação do fim). A IA no modo
    # autônomo só roda com fim (o resultado dela tem que acabar); o MaiSim online ainda não tem a bancada (o gateway acha a
    # máquina "ocupada" para sempre e as horas do plano iriam embora: F6 do plano)
    bancada = str(c.get("bancada", "")).lower() in ("1", "true", "sim")
    if bancada and ctl_de_fora:
        raise ErroMotor(lingua.tr("rodada.bancada_ia"))
    if bancada and passos_max() and not online():     # o teto de passos sem o MaiSim online (outra máquina dividida): sem Run
        raise ErroMotor(lingua.tr("rodada.bancada_online"))
    n_tela = arred(tfim / dt)                       # os passos da janela (numa rodada com fim, os da rodada inteira)
    n = math.inf if bancada else n_tela
    teto = passos_max()
    if teto and n_tela > teto:                       # no Run (online), a janela: quem limita o Run é o teto de minutos (run_max_min)
        mil = "." if lingua.atual() == "pt" else ","        # 10.000.000 / 10,000,000
        raise ErroMotor(lingua.tr("rodada.passos_demais", n=f"{n:,}".replace(",", mil), max=f"{teto:,}".replace(",", mil)))
    solver = c.get("solver")                        # o método de integração do ⚙ (solverType); sem ele, o que o Gecko já tem
    if solver not in (None, ""):
        solver = solver_valido(solver)
        if solver is None:
            raise ErroMotor(lingua.tr("rodada.solver_invalido", v=c.get("solver")))
    else:
        solver = None
    laco = str(c.get("laco") or os.environ.get("MAISIM_LACO") or "novo")   # o caminho sem Python: em blocos (novo) ou um a um
    if laco not in LACOS:
        raise ErroMotor(lingua.tr("rodada.laco_invalido", v=laco, lista=", ".join(LACOS)))
    velocidade = None if ctl_de_fora else velocidade_do_pedido(c.get("velocidade"))   # s simulados por s de relógio (None: sem limite)
    r = estado()
    if bancada:                                     # o CISPR16 guarda tfim/Δt amostras: sem fim, estouraria no INIT
        cispr = sorted(e["nome"] for fl in r["folhas"].values() for e in fl["elementos"]   # o desativado não conta: o
                       if e["tipo"] == "CISPR16" and (e.get("ativo", True) or e.get("curto")))   # Gecko nem o monta
        if cispr:
            raise ErroMotor(lingua.tr("rodada.bancada_cispr16", nome=cispr[0]))
    amostras = max(10, min(n_tela, int(c.get("amostras", 4000))))
    m = max(1, math.ceil(n_tela / amostras))
    # o autônomo sempre cria nova; a bancada também (a gravação dela é só a última janela: não substitui uma rodada inteira)
    por_cima = str(c.get("por_cima", "")).lower() in ("1", "true", "sim") and not ctl_de_fora and not bancada
    ctl = completa_controle(confere_controle(dict(ctl_de_fora))) if ctl_de_fora else le_controle()
    if ctl["ativo"]:                                 # o código de outra pessoa: só confirmado (a proposta da IA parte do de trabalho)
        confere_de_fora(le_controle() if ctl_de_fora else ctl)
    if c.get("linguagem") in ("python", "c") and ctl.get("c"):   # o "Comparar Python × C": a rodada diz a linguagem (o guardado fica)
        ctl = {**ctl, "c": {**ctl["c"], "usar": c["linguagem"] == "c"}}
    # para onde vai cada sinal (as caixinhas "→ Scope" e "→ Controle"): a rodada lê do Gecko os dois juntos (sem controle, só
    # os do scope), grava só os do scope (rodadas menores) e entrega ao m[...] só os do controle
    canais_scope = [k for _, k in sinais_da_rodada(r, "scope")]
    canais_ctl = [k for _, k in sinais_da_rodada(r, "controle")] if ctl["ativo"] else []
    sinais = sinais_da_rodada(r) if ctl["ativo"] else sinais_da_rodada(r, "scope")
    if not sinais:                                  # sem medidor, mas com LED (5 V, uma chave e um LED): roda, com a corrente de cada um
        sinais = [(f"{q['bloco']}#A_led", f"i_{nome_}") for nome_, q in pecas_do_circuito(r).items() if q["ci"] == "LED" and q["uid"] not in fora_da_rodada(r)]
        canais_scope = [k for _, k in sinais]
    if not sinais:
        raise ErroMotor(lingua.tr("rodada.sem_medidas" if not sinais_da_rodada(r) else "rodada.sem_scope"))
    fator = sentido_gerador(r, sinais)              # a corrente da fonte de tensão como gerador (sentido_gerador)
    valores_gecko = lambda vs: {canal: f * float(v) for (_, canal), f, v in zip(sinais, fator, vs)}
    le_gecko = lambda: valores_gecko(MOTOR.cmd("GETM " + " ".join(el for el, _ in sinais)).split())
    ao_scope = lambda v: {k: v[k] for k in canais_scope if k in v}
    ao_controle = lambda v: {k: v[k] for k in canais_ctl if k in v}
    todos_atu = atuadores_disponiveis(r)
    lag = {a["nome"]: a["atraso_gecko"] for a in todos_atu}     # o atraso do próprio Gecko, por atuador (destinos_controle)
    avisos_rodada = gerador_no_gecko(r)
    if ctl["ativo"]:                                   # controle ligado: confere tudo antes de começar
        segue_codigo(ctl, r)
        insts, erros_ctl, avisos_ctl = instancias_controle(ctl, r)
        if erros_ctl:
            raise ErroMotor(erros_ctl[0])
        avisos_rodada += avisos_ctl
        erros, avisos = verifica_arquivos(ctl, {i["arquivo"] for i in insts})
        if erros:
            raise ErroControle(erros[0]["msg"], erros[0]["linha"], arquivo=erros[0]["arquivo"])
        if avisos:
            raise ErroControle(avisos[0])
        so_scope = [x for x in variaveis_sem_esquema(ctl, r) if x.get("so_scope")]
        if so_scope:                                   # o passo() morreria no KeyError: diz antes qual caixinha marcar
            raise ErroMotor(lingua.tr("controle.m_so_scope", k=so_scope[0]["nome"], comp=so_scope[0]["so_scope"]))
        if not canais_scope:                           # nada gravado do circuito: o .npz só com t e as colunas do scope()
            avisos_rodada.append(lingua.tr("rodada.nada_no_scope"))
        atu = {a["nome"]: a["bloco"] for a in todos_atu}
        faltam = [a for a in ctl["atuacoes"] if a not in atu]
        if faltam:
            raise ErroMotor(lingua.tr("rodada.atuadores_faltam", lista=", ".join(faltam)))
        ts_ctl = ts_efetivo(ctl)                       # com os registradores do PWM no painel, o Ts sai deles
        nTs = max(1, arred(ts_ctl / dt))
        if abs(nTs * dt - ts_ctl) > 1e-9 * ts_ctl:
            avisos_rodada.append(lingua.tr("rodada.ts_nao_multiplo", Ts=f"{ts_ctl:g}", dt=f"{dt:g}", n=nTs, efetivo=f"{nTs * dt:g}"))
        if ts_do_pwm(ctl["parametros"]) and ctl["atraso"].get("modo") != "logo":
            avisos_rodada.append(lingua.tr("rodada.pwm_atraso_logo"))
        d_atu = passos_de_atraso(ctl["atraso"], nTs, dt)
        # cada atuação é escrita antes do passo k·n + desl: o circuito sente em k·n + d em todos os destinos que der
        desl = {x: max(0, d_atu - lag[x]) for x in ctl["atuacoes"]}
        for a in todos_atu:
            if a["nome"] not in ctl["atuacoes"]:
                continue
            if not a["destinos"]:
                avisos_rodada.append(lingua.tr("rodada.atuacao_sem_destino", nome=a['nome']))
            for alvo, passo_, motivo in destinos_fora_do_passo(a, d_atu, desl[a["nome"]]):
                avisos_rodada.append(lingua.tr("rodada.atuacao_destino_motivo", nome=a['nome'], alvo=alvo, motivo=motivo) if passo_ is None else
                                     lingua.tr("rodada.atuacao_destino_sente", nome=a['nome'], alvo=alvo, passo=passo_, d=d_atu, motivo=motivo))
    # acionamentos: CONST valendo no circuito a partir do passo j = round(t/Δt) (escrita antes do passo j − atraso do Gecko:
    # j − 1 para fonte, j para chave direto no GATE); p[...] na 1ª amostra ≥ t
    blocos_const = {a["nome"]: a["bloco"] for a in todos_atu}
    escritas_ev, params_ev = {}, {}
    for q in ctl.get("acionamentos", []):
        tipo, _, alvo = q["alvo"].partition(":")
        j_ev = arred(q["t"] / dt)
        if j_ev >= n:
            avisos_rodada.append(lingua.tr("rodada.acionamento_depois_do_fim", alvo=alvo, t=q['t'])); continue
        if tipo == "CONST":
            if alvo not in blocos_const:
                raise ErroMotor(lingua.tr("rodada.acionamento_sem_const", alvo=alvo))
            escritas_ev.setdefault(max(0, j_ev - lag[alvo]), []).append(f"{blocos_const[alvo]}:const:{q['valor']!r}")
            a = next(x for x in todos_atu if x["nome"] == alvo)   # o que não dá para compensar, avisado (uma vez cada)
            fora = [] if a["destinos"] else [("", None, lingua.tr("rodada.const_sem_destino"))]
            for alvo2, passo_, motivo in fora + destinos_fora_do_passo(a, j_ev, max(0, j_ev - lag[alvo])):
                destino = f" → {alvo2}" if alvo2 else ""
                txt = lingua.tr("rodada.acionamento_motivo", alvo=alvo, t=q['t'], destino=destino, motivo=motivo) if passo_ is None else \
                    lingua.tr("rodada.acionamento_sente", alvo=alvo, t=q['t'], destino=destino, ts=f"{passo_ * dt:g}", motivo=motivo)
                if txt not in avisos_rodada:
                    avisos_rodada.append(txt)
        elif not ctl["ativo"]:
            avisos_rodada.append(lingua.tr("rodada.acionamento_p_desligado", alvo=alvo))
        elif alvo not in {x["nome"] for x in ctl["parametros"]}:
            raise ErroMotor(lingua.tr("rodada.acionamento_p_sem_parametro", alvo=alvo))
        elif -(-j_ev // nTs) * nTs >= n:
            avisos_rodada.append(lingua.tr("rodada.acionamento_p_depois", alvo=alvo, t=q['t']))
        else:
            params_ev.setdefault(-(-j_ev // nTs), {})[alvo] = q["valor"]   # k = ⌈j/n⌉: a 1ª amostra em t ≥ t do acionamento
    # quando cada acionamento de fato acontece (as marcas no scope): CONST no passo j (≥ o atraso do Gecko); p[...] na amostra k
    efetivos = {}                                   # (alvo, instante efetivo) → o último prevalece (como na escrita)
    for q in ctl.get("acionamentos", []):
        tipo, _, alvo = q["alvo"].partition(":")
        j_ev = arred(q["t"] / dt)
        if j_ev >= n or (tipo == "p" and (not ctl["ativo"] or -(-j_ev // nTs) * nTs >= n)):
            continue
        t_ef = max(lag.get(alvo, 1), j_ev) * dt if tipo == "CONST" else -(-j_ev // nTs) * nTs * dt
        chave = (q["alvo"], round(t_ef / dt))
        if chave in efetivos:
            avisos_rodada.append(lingua.tr("rodada.acionamento_substituido", alvo=alvo, t1=efetivos[chave]['t_pedido'], t2=q['t']))
        efetivos[chave] = dict(q, t=t_ef, t_pedido=q["t"])
    acionamentos_efetivos = sorted(efetivos.values(), key=lambda q: q["t"])
    # os controles ao vivo: o CONST de cada um (um que o código do controle também escreve não vale: o código o cobriria a
    # cada Ts) e, ao repetir uma rodada, os movimentos dela nos mesmos passos (vivos_de: a pasta ou o .npz da rodada)
    escritos_ctl = set(ctl["atuacoes"]) if ctl["ativo"] else set()
    # os potenciômetros (o CI POT): o controle ao vivo de um deles escreve o rON das duas chaves de dentro (a posição em %,
    # no degrau de POT_PASSO; o R é o do circuito, lido agora)
    pots = potenciometros(r)
    pots_r = {a: pot_le(q)[0] for a, q in pots.items()}
    # as chaves e os botões do desenho (o CMD de cada um) e os LEDs, sem configuração nenhuma (um CONST ou um potenciômetro
    # de mesmo nome fica na frente); as desativadas ficam de fora
    desativadas = fora_da_rodada(r)
    pecas = {a: q for a, q in pecas_do_circuito(r).items() if q["uid"] not in desativadas}
    contatos = {a: f"{q['bloco']}#CMD" for a, q in pecas.items() if q["ci"] in TIPO_PECA and a not in blocos_const and a not in pots}
    leds = [dict(elemento=q["elemento"], folha=q["folha"], ponto=f"{q['bloco']}#INT_q") for q in pecas.values() if q["ci"] == "LED"]

    def escritas_do_alvo(alvo, x):
        """As escritas (o texto do SETM) que levam o alvo de um controle ao vivo ao valor x: o CONST, ou as duas chaves do
        potenciômetro."""
        if alvo in blocos_const:
            return [f"{blocos_const[alvo]}:const:{x!r}"]
        if alvo in contatos:
            return [f"{contatos[alvo]}:const:{x!r}"]
        a, b = pot_rons(pots_r[alvo], x)
        return [f"{pots[alvo]['aw']}:rON:{a!r}", f"{pots[alvo]['wb']}:rON:{b!r}"]
    vivos_def = {}
    for a, b in [] if ctl_de_fora else contatos.items():
        vivos_def[a] = {"alvo": a, "tipo": TIPO_PECA[pecas[a]["ci"]], "min": 0.0, "max": 1.0, "unidade": "", "bloco": b,
                        "elemento": pecas[a]["elemento"], "folha": pecas[a]["folha"]}
    for a in [] if ctl_de_fora else pots:            # o potenciômetro também vale sozinho, de 0 a 100 % (a tabela "Ao vivo" do
        if a not in blocos_const and pots[a]["uid"] not in desativadas:   # painel Controle ainda pode dar a ele outra faixa ou outro tipo)
            vivos_def[a] = {"alvo": a, "tipo": "botao", "min": 0.0, "max": 100.0, "passo": POT_PASSO, "unidade": "%", "pot": True}
            if cursor_solto(r, pots[a]):
                avisos_rodada.append(lingua.tr("rodada.pot_cursor_solto", nome=a))
    for v in [] if ctl_de_fora else ctl.get("vivos") or []:   # a rodada do modo autônomo da IA: sem controle ao vivo (um
        if v["alvo"] in pots and v["alvo"] not in blocos_const:   # movimento mudaria o resultado dela sem ela saber)
            lo, hi = sorted((pot_pos(v["min"]), pot_pos(v["max"])))
            vivos_def[v["alvo"]] = dict(v, min=lo, max=hi, passo=max(1, round((v.get("passo") or 0) / POT_PASSO)) * POT_PASSO, unidade="%", pot=True)
            if lo == hi and v["tipo"] == "botao":
                vivos_def[v["alvo"]]["max"] = min(100.0, lo + POT_PASSO)
        elif v["alvo"] in contatos:                      # a peça já vale sozinha
            continue
        elif v["alvo"] not in blocos_const:
            avisos_rodada.append(lingua.tr("rodada.vivo_sem_const", alvo=v["alvo"]))
        elif v["alvo"] in escritos_ctl:
            avisos_rodada.append(lingua.tr("rodada.vivo_e_atuacao", alvo=v["alvo"]))
        else:
            vivos_def[v["alvo"]] = dict(v, bloco=blocos_const[v["alvo"]])
    for a, v in vivos_def.items():                   # o desenho gira a peça pelo mesmo controle, e mostra a resistência
        if v.get("pot"):
            v.update(elemento=pots[a]["elemento"], folha=pots[a]["folha"], ci=pots[a]["ci"], r=pots_r[a])
    repetidos = movimentos_da_rodada(str(c["vivos_de"]), dt) if c.get("vivos_de") and not ctl_de_fora else []
    depois_do_fim = 0
    for q in repetidos:
        if q["alvo"] not in blocos_const and q["alvo"] not in pots and q["alvo"] not in contatos:
            raise ErroMotor(lingua.tr("rodada.vivo_repetir_sem_const", alvo=q["alvo"]))
        if q["passo"] >= n:
            depois_do_fim += 1
            continue
        escritas_ev.setdefault(q["passo"], []).extend(escritas_do_alvo(q["alvo"], q["valor"]))
    if depois_do_fim:
        avisos_rodada.append(lingua.tr("rodada.vivo_repetir_depois", n=depois_do_fim))
    repetidos = [q for q in repetidos if q["passo"] < n]
    # os CONST que a rodada escreve voltam ao valor de antes no fim (senão a próxima rodada começa de outro estado)
    escritos = sorted({blocos_const[x] for x in (ctl["atuacoes"] if ctl["ativo"] else []) if x in blocos_const} |
                      {e.split(":")[0] for v in escritas_ev.values() for e in v if e.split(":")[1] == "const"} |
                      {v["bloco"] for v in vivos_def.values() if not v.get("pot")})
    valores_antes = {b: MOTOR.cmd(f"GETP {b} const") for b in escritos}
    # e o rON das chaves dos potenciômetros que a rodada pode mexer (a chave "nome:rON"; os CONST ficam só com o nome)
    pots_usados = {q["alvo"] for q in repetidos if q["alvo"] in pots and q["alvo"] not in blocos_const} | {a for a, v in vivos_def.items() if v.get("pot")}
    for a in sorted(pots_usados):
        for x in ("aw", "wb"):
            valores_antes[f"{pots[a][x]}:rON"] = MOTOR.cmd(f"GETP {pots[a][x]} rON")
    # o que a rodada pode escrever no Gecko (Marcelo, 20/12: "poucas coisas serão interativas durante a simulação"): o valor
    # de um CONST do circuito (as atuações do código, os acionamentos, os controles ao vivo), o rON das chaves de um
    # potenciômetro e o CMD de uma chave ou de um botão. C, L, R, os parâmetros das fontes e o resto não mudam com a rodada
    # andando (§1e do plano: C e Cth mudados no meio deixam a matriz A com o valor velho); qualquer outra escrita é recusada
    # (escrita_ok)
    permitidas = escritas_da_rodada(blocos_const, pots, contatos.values())
    escrita_ok = lambda lista: confere_escritas(lista, permitidas)
    vez_gecko = gecko["vez"]                             # um Gecko novo no meio: os CONST de antes não vão para o arquivo reaberto
    t0 = time.time()                                     # uma pasta só desta rodada: duas no mesmo segundo, a 2ª vai para o
    for k in range(120):                                 # segundo seguinte (o nome continua data_hora_nome; "por cima" a reconhece)
        pasta = RODADAS / f"{time.strftime('%Y-%m-%d_%H%M%S', time.localtime(t0 + k))}_{nome}"
        try:
            pasta.mkdir(parents=True)
            break
        except FileExistsError:
            continue
    else:
        raise ErroMotor(lingua.tr("rodada.sem_pasta", nome=nome))
    trab = None
    if ctl["ativo"]:
        for arq_py, cod in arquivos_de(ctl).items():      # todos os arquivos do controle, como estavam (só um nome
            if ARQ_PY.match(str(arq_py)):                 # simples vira arquivo: nada fora da pasta da rodada)
                (pasta / arq_py).write_text(cod)
        for arq_c, cod in (ctl.get("c") or {}).get("arquivos", {}).items():   # e os do C (o worker do C compila ali)
            if ARQ_C.match(str(arq_c)):
                (pasta / arq_c).write_text(cod)
        (pasta / "controle.json").write_text(json.dumps({k: v for k, v in ctl.items() if k != "codigo"}, ensure_ascii=False, indent=1))
        (pasta / "controle.log.1").unlink(missing_ok=True)   # o começo cortado de uma bancada de antes nesta pasta
        log = open(pasta / "controle.log", "w")
        params = {q["nome"]: q["valor"] for q in ctl["parametros"]}
        params["Ts"] = nTs * dt
        params.setdefault("dt", dt)                      # o passo da simulação (o PWM no código conta por ele)
        try:
            trab = Controladores(insts, params, log, ctl["rede"]["latencia"], conexao=None if laco == "novo" else False)
        except ErroControle:
            log.close()
            raise
    meta = dict(planta="gecko-maisim", rotulo=nome, modelo=circuito_aberto(), chave_layout=chave_layout(), dt=dt * m, Ts=dt * m, n_fino=1,
                dt_gecko=dt, tfim=tfim, sinais=[{"canal": k, "elemento": el, **({"gerador": True} if f < 0 else {})}   # gerador: o sinal trocado (sentido_gerador)
                                    for (el, k), f in zip(sinais, fator) if k in canais_scope],
                cores=cores_efetivas(r), aparencia={k: v for k, v in le_aparencia().items() if v},   # (a escolhida: abre_gravacao)
                acionamentos=acionamentos_efetivos)
    # a frequência da fonte de sinal mais rápida do circuito (o SIGNAL: a portadora de um PWM…): com a amostra mais longa que
    # meio período dela, o scope avisa nos sinais digitais (0/1) que mudam — o chaveamento entre as amostras não aparece
    f_sinais = max((float(e["par"].get("frequenz") or 0) for fl in r["folhas"].values()
                    for e in fl["elementos"] if e["tipo"] == "SIGNAL" and e.get("ativo", True)), default=0.0)
    if f_sinais > 0:
        meta["f_sinais"] = f_sinais
    # a frequência das fontes senoidais do circuito (U e I; a menor, a da rede): o resumo da rodada calcula os fasores nela
    # quando o controle não tem f_nom (antes, 50 Hz também num circuito de 60 Hz só de fontes e diodos)
    f_fontes = min((float(e["par"].get("frequency") or 0) for fl in r["folhas"].values() for e in fl["elementos"]
                    if e["tipo"] in ("U", "I") and e.get("ativo", True) and fonte_senoidal(e)
                    and float(e["par"].get("frequency") or 0) > 0), default=0.0)
    if f_fontes > 0:
        meta["f_fontes"] = f_fontes
    # sem fonte senoidal, a dos SIGNAL senoidais (a referência de um inversor; a menor): nos inversores de 60 Hz os fasores
    # saíam em 50 Hz. O de amplitude 0 não conta (é uma constante: a referência de um CI), nem a portadora triangular
    f_seno = min((float(e["par"].get("frequenz") or 0) for fl in r["folhas"].values() for e in fl["elementos"]
                  if e["tipo"] == "SIGNAL" and e.get("ativo", True) and codigo_par(e, "typQuelle") == 402
                  and float(e["par"].get("amplitudeAC") or 0) != 0 and float(e["par"].get("frequenz") or 0) > 0), default=0.0)
    if f_seno > 0:
        meta["f_seno"] = f_seno
    if trab:
        cada = max(1, math.ceil(math.ceil(n_tela / nTs) / amostras))   # amostras publicadas: a cada "cada" períodos de controle
        meta.update(dt=dt * nTs * cada, Ts=dt * nTs * cada, controle=dict(Ts=nTs * dt, atuacoes=ctl["atuacoes"],
                    parametros={q["nome"]: q["valor"] for q in ctl["parametros"]}, atraso_passos=d_atu, atraso=d_atu * dt,
                    escrita_passos=desl, destinos={a["nome"]: a["destinos"] for a in todos_atu if a["nome"] in ctl["atuacoes"]},
                    **({"controladores": [{k: i[k] for k in ("nome", "arquivo", "medidas", "atuacoes")} for i in insts],
                        "rede": ctl["rede"]} if ctl["controladores"] else {})))
    mexidas = MOTOR.mexidas
    try:
        MOTOR.cmd(f"SAVEAS {pasta / (nome + '.ipes')}")      # o circuito exato desta rodada, ao lado do resultado
        with MOTOR.trava:
            m0 = MOTOR.mexidas
            meta["solver"] = SOLVERS[aplica_solver(pasta / (nome + ".ipes"), solver)]   # e com o método de integração dela
            mexidas += MOTOR.mexidas - m0                # (a reabertura dele é da rodada, e não uma edição: base_depois_da_rodada)
        copia_da_rodada(pasta / (nome + ".ipes"))
        if valores_antes:                                # se o servidor cair no meio, a próxima partida devolve os CONST
            DEVOLVER.write_text(json.dumps(valores_antes))
        inicia_gecko(dt, tfim, bancada)
        # a amostra de t = 0: o estado INICIAL do circuito, com as condições iniciais dele (o uC(0) de um capacitor, o
        # Temp(0) de uma Cth, a velocidade inicial da máquina, o y0 de um integrador) e, sem condição inicial, o valor
        # natural de partida — nunca o resto da rodada anterior nem o efeito de um passo (Marcelo, 26/10). Antes do 1º
        # passo as saídas do Gecko valem 0 (nada calculado: os SMs nasceriam com v_C = 0 e o PLL leria 0, achado de
        # 20/10); o INICIAL do motor (patch 0009) lê o que o Gecko resolve no INIT, sem andar, e a simulação recomeça do
        # zero (INIT de novo). Um Gecko sem o patch: o passo de prova de antes (o estado de t = Δt)
        iniciais = None
        if sinais:
            prova = dict(usa=False)

            def le_t0(lista):
                nomes = " ".join(el for el, _ in lista)
                if not prova["usa"]:
                    try:
                        return MOTOR.cmd("INICIAL " + nomes).split()
                    except ErroMotor as e_:
                        if "SEM_INICIAL" not in str(e_):
                            raise
                        prova["usa"] = True
                        MOTOR.cmd("STEP 1")
                return MOTOR.cmd("GETM " + nomes).split()
            try:
                iniciais = valores_gecko(le_t0(sinais))
            except ErroMotor:
                # um sinal que o Gecko não lê (o Data from File sem os dados: "has no output"; a 5ª saída do DEMUX) derrubava
                # a rodada inteira: um a um, e os que falham ficam fora dela (scope e m[...]), com aviso
                ruins = []
                for s_ in sinais:
                    try:
                        le_t0([s_])
                    except ErroMotor as e_:
                        ruins.append(s_)
                        avisos_rodada.append(lingua.tr("rodada.sinal_ilegivel", canal=s_[1], comp=elemento_do_sinal(s_[0]), erro=e_))
                if not ruins:
                    raise
                sem = {k for _, k in ruins}
                fator[:] = [f for s_, f in zip(sinais, fator) if s_[1] not in sem]
                sinais[:] = [s_ for s_ in sinais if s_[1] not in sem]
                canais_scope[:] = [k for k in canais_scope if k not in sem]
                canais_ctl[:] = [k for k in canais_ctl if k not in sem]
                meta["sinais"] = [x for x in meta["sinais"] if x["canal"] not in sem]
                iniciais = valores_gecko(le_t0(sinais))
            inicia_gecko(dt, tfim, bancada)
    except BaseException as e:
        if trab:
            trab.fecha()
            log.close()
        DEVOLVER.unlink(missing_ok=True)
        if not getattr(e, "sem_resposta", False) and gecko["vez"] == vez_gecko and (pasta / (nome + ".ipes")).is_file():
            base_depois_da_rodada(pasta / (nome + ".ipes"), mexidas)     # recusada no INIT: os nomes já foram escritos
        else:
            copia_da_rodada(None)
        raise
    # as perdas (sinais_de_media): cada amostra gravada é a média dos passos desde a anterior (somas em anda, por STEPA);
    # o m[...] do controle também recebe a média, a do último Ts (o valor do passo só pegaria a perda de chaveamento, E/Δt
    # num passo, quando a amostra caísse nele: zero quase sempre e um pico às vezes); em t = 0, o ponto inicial
    els_media = sinais_de_media(r, sinais)
    canal_media = [(k, f) for (el, k), f in zip(sinais, fator) if el in els_media]     # (canal, fator), na ordem de els_media
    meta["media_intervalo"] = [k for k, _ in canal_media if k in canais_scope]
    soma_media = dict(n=0, s=[0.0] * len(els_media))   # desde a última amostra gravada (o scope)
    soma_ts = dict(n=0, s=[0.0] * len(els_media))      # desde a última amostra do controle (o m[...])
    relogio = dict(t=0.0, andou=0.0)                    # o tempo do Gecko no fim do último STEPA (depois do INIT: 0); andou:
                                                        # o do último trecho, de qualquer comando

    def media(soma=soma_media):
        """{canal: média do intervalo} das perdas desde a última amostra (e zera); nada se nenhum passo andou."""
        q = soma["n"]
        if not q:
            return {}
        out = {k: f * v / q for (k, f), v in zip(canal_media, soma["s"])}
        soma.update(n=0, s=[0.0] * len(els_media))
        return out

    def andou(q, t1, feitos=None):
        """O Run (sem fim): o Gecko andou mesmo? Um bloco que dá erro no meio do passo (uma fonte com a frequência negativa por
        um controle ao vivo) o Gecko engole, e o tempo dele para; com fim, a rodada acaba assim mesmo; sem fim, ela giraria
        parada para sempre, dizendo que roda. feitos: os passos que ele diz ter dado; sem isso, pelo tempo (metade do pedido:
        num Δt pequeno e um tempo longo, a soma dos passos arredonda)."""
        antes_, relogio["andou"] = relogio["andou"], t1
        if bancada and q > 0 and (feitos < q if feitos is not None else t1 - antes_ < 0.5 * q * dt):
            raise ErroMotor(lingua.tr("rodada.gecko_parou", t=f"{t1:.10g}"))

    def passos(q):
        """STEP q (com as perdas: STEPA, que soma a média dos q passos em soma_media) → o tempo no fim."""
        if not els_media:
            t1 = float(MOTOR.cmd(f"STEP {q}"))
            andou(q, t1)
            return t1
        v = MOTOR.cmd(f"STEPA {q} " + " ".join(els_media)).split()
        t1 = float(v[0])
        soma_trecho(q, t1, v[1:])
        andou(q, t1)
        return t1

    def soma_trecho(q, t1, medias):
        """Um trecho de q passos que terminou em t1, com as médias (texto, como vieram do motor) das perdas: nas somas."""
        feitos = max(0, min(q, arred((t1 - relogio["t"]) / dt)))   # o Gecko pode parar no meio (um erro dele, engolido como no
        relogio["t"] = t1                                          # STEP): a média é dos passos que ele andou, com esse peso
        if feitos != q and not relogio.get("avisou"):
            relogio["avisou"] = True
            avisos_rodada.append(lingua.tr("rodada.gecko_parou_trecho", q=q, feitos=feitos, t=f"{t1:g}"))
        for soma in (soma_media, soma_ts):
            soma["s"] = [a + feitos * float(b) for a, b in zip(soma["s"], medias)]
            soma["n"] += feitos

    controle_rodada["pausa"].clear(); controle_rodada["parar"].clear()
    arq = pasta / f"scope_{nome}.npz"
    # o registro dos movimentos (vivos.jsonl): o cabeçalho (o Δt: o passo é a posição) e, ao repetir, os movimentos da
    # rodada de antes já de saída (assim esta rodada também se repete inteira); os de agora entram à medida que acontecem
    movs = []                                            # [passo, alvo, valor] (os primeiros, para o meta do .npz)
    log_vivos = None                                     # aberto no 1º movimento: uma rodada em que ninguém mexeu não tem o arquivo

    def anota_vivo(passo_, alvo, valor):
        nonlocal log_vivos
        if log_vivos is None:
            log_vivos = open(pasta / VIVOS_ARQ, "w", encoding="utf-8")
            log_vivos.write(json.dumps({"vivos": 1, "dt": dt, "controles": [{k: v for k, v in x.items() if k != "bloco"}
                                                                            for x in vivos_def.values()]}) + "\n")
        log_vivos.write(json.dumps({"passo": passo_, "t": passo_ * dt, "alvo": alvo, "valor": valor}) + "\n")
        log_vivos.flush()                                # um movimento não se perde se o MaiSim cair no meio
        if len(movs) < VIVOS_META:
            movs.append([passo_, alvo, valor])
        rodada["vivos_n"] = rodada.get("vivos_n", 0) + 1
    inicio = time.time()
    def antes_do_vivo(a, v):
        if not v.get("pot"):
            return float(valores_antes[v["bloco"]])
        ra, rb = (float(valores_antes[f"{pots[a][x]}:rON"]) for x in ("aw", "wb"))
        return pot_pos(100.0 * ra / (ra + rb))
    valores_vivos = {a: antes_do_vivo(a, v) for a, v in vivos_def.items()}
    with vivos_fila["trava"]:                            # daqui em diante a página pode mexer nos controles
        vivos_fila.update(rodada=inicio, pend={}, seq={}, valores=dict(valores_vivos),
                          **{"def": {a: {k: x for k, x in v.items() if k != "bloco"} for a, v in vivos_def.items()}})
    ritmo = controle_rodada["ritmo"] = dict(vel=velocidade, t0=None, r0=None, mt=None, mr=None)
    # sem o clear() (só há o "preparando" do rodar()): entre ele e o update a rodada ficava sem estado, como se não houvesse uma
    rodada.update(estado="rodando", nome=nome, t=0.0, tfim=tfim, dt=dt, passos=None if bancada else n, amostras=0, sinais=list(canais_scope),
                  bancada=bancada, circuito=chave_layout(),   # de qual circuito é (a página só liga as peças do desenho dele)
                  arquivo=relativo(arq), modelo=relativo(pasta / (nome + ".ipes")), inicio=inicio, avisos=avisos_rodada,
                  laco=laco, controle_py=bool(trab), velocidade=velocidade, ritmo=None, vivos_n=0,
                  vivos=[dict({k: x for k, x in v.items() if k != "bloco"}, valor=valores_vivos[a]) for a, v in vivos_def.items()])
    for q in repetidos:
        anota_vivo(q["passo"], q["alvo"], q["valor"])
    run_online["pub"] = None
    if bancada and online():
        lingua.thread(vigia_run_online, inicio, nome="vigia_run_online").start()
    eventos, eventos_set = sorted(escritas_ev), set(escritas_ev)   # os passos com escrita de CONST: o bloco para antes
    a_mostrar = deque(sorted((q for q in repetidos if q["alvo"] in vivos_def), key=lambda q: q["passo"]))   # os movimentos
                                                         # repetidos que ainda não chegaram: a posição muda no instante de cada um
    aperta_ate = {}                                      # o último passo com escrita de cada botão de apertar
    pulso_ate = {}                                       # o pulso em andamento: até que passo (outro clique antes disso não vale)

    def agenda_vivo(kk, alvo, x):
        escritas_ev.setdefault(kk, []).extend(escritas_do_alvo(alvo, x))
        if kk not in eventos_set:
            eventos_set.add(kk)
            bisect.insort(eventos, kk)
        anota_vivo(kk, alvo, x)

    led_lido = {"q": None, "t": 0.0, "prox": time.monotonic() + LED_PERIODO}   # (a 1ª leitura já com um trecho inteiro)

    def le_leds(k):
        """A corrente média de cada LED desde a leitura de antes (a carga dividida pelo tempo simulado), para a página."""
        agora = time.monotonic()
        if not leds or agora < led_lido["prox"] or k * dt <= led_lido["t"]:
            return
        qs = [float(x) for x in MOTOR.cmd("GETM " + " ".join(q["ponto"] for q in leds)).split()]
        t_, antes = k * dt, led_lido["q"] or [0.0] * len(leds)
        rodada["leds"] = [{"elemento": q["elemento"], "folha": q["folha"], "i": (b - a) / (t_ - led_lido["t"])} for q, a, b in zip(leds, antes, qs)]
        led_lido.update(q=qs, t=t_, prox=agora + LED_PERIODO)

    def aplica_vivos(k):
        """Os valores que chegaram da página desde o último bloco: escritos antes do passo k (o próximo a andar), na ordem
        dos nomes (dois controles no mesmo passo saem sempre na mesma ordem). O pulso: max agora e min depois da largura."""
        le_leds(k)
        if a_mostrar and a_mostrar[0]["passo"] <= k:     # os da rodada de antes: as escritas já estão na agenda; aqui, a
            with vivos_fila["trava"]:                    # posição que a página mostra (e a que o "Virar rodada" grava)
                while a_mostrar and a_mostrar[0]["passo"] <= k:
                    q = a_mostrar.popleft()
                    if vivos_def[q["alvo"]]["tipo"] != "pulso":
                        vivos_fila["valores"][q["alvo"]] = q["valor"]
                for a, x in vivos_fila["pend"].items():  # a mão que mexeu nele neste mesmo bloco é escrita depois: vale ela
                    if vivos_def[a]["tipo"] != "pulso":
                        vivos_fila["valores"][a] = x[-1][0] if isinstance(x, list) else x
                mostra_vivos()
        if not vivos_def or not vivos_fila["pend"]:
            return
        with vivos_fila["trava"]:
            pend, vivos_fila["pend"] = vivos_fila["pend"], {}
        for alvo, x in sorted(pend.items()):
            v = vivos_def[alvo]
            if v["tipo"] == "aperta":                    # o 1º agora; os seguintes, à mesma distância de quando a mão os
                kk, antes = k, None                      # fez, na velocidade da rodada (ao menos um passo entre dois)
                for y, quando in x:
                    if antes is not None:
                        kk += arred(min(quando - antes, 1.0) * (rodada.get("ritmo") or 0.0) / dt)
                    kk = aperta_ate[alvo] = max(kk, aperta_ate.get(alvo, -1) + 1)
                    antes = quando
                    if kk < n:
                        agenda_vivo(kk, alvo, y)
            elif v["tipo"] != "pulso":
                agenda_vivo(k, alvo, x)
            elif k >= pulso_ate.get(alvo, -1):
                k_fim = k + max(1, arred(v["largura"] / dt))
                agenda_vivo(k, alvo, v["max"])
                pulso_ate[alvo] = k_fim
                if k_fim < n:
                    agenda_vivo(k_fim, alvo, v["min"])

    def mede_ritmo(tt, agora):
        """A velocidade de verdade (s simulados por s de relógio), medida a cada ~0,5 s: a página mostra x0,4 quando não acompanha."""
        if ritmo["mt"] is None:
            ritmo.update(mt=tt, mr=agora)
        elif agora - ritmo["mr"] >= 0.5:
            rodada["ritmo"] = (tt - ritmo["mt"]) / (agora - ritmo["mr"])
            ritmo.update(mt=tt, mr=agora)

    teto_cpu = run_cpu_teto() if bancada else None

    def freia_cpu():
        """Online, o Run usa no máximo teto_cpu de um núcleo: o tempo trabalhado desde a última marca vira uma dívida de
        espera (trabalho × (1/teto − 1)), paga em pedaços de 20 ms ou mais. A pausa, o parar e um controle ao vivo acordam."""
        agora = time.perf_counter()
        if ritmo.get("cpu_t") is None:
            ritmo["cpu_t"], ritmo["cpu_divida"] = agora, 0.0
            return
        ritmo["cpu_divida"] = ritmo.get("cpu_divida", 0.0) + (agora - ritmo["cpu_t"]) * (1 / teto_cpu - 1)
        ritmo["cpu_t"] = agora
        if ritmo["cpu_divida"] < 0.02:
            return
        fim = agora + min(ritmo["cpu_divida"], 1.0)
        ritmo["cpu_divida"] = 0.0
        while not (controle_rodada["parar"].is_set() or controle_rodada["pausa"].is_set()):
            falta = fim - time.perf_counter()
            if falta <= 0:
                break
            if vivos_fila["pend"]:                       # um controle ao vivo entra já; o que faltava esperar continua devido
                ritmo["cpu_divida"] = falta              # (arrastar sem parar passaria do limite)
                break
            time.sleep(min(falta, 0.05))

    def compassa(tt):
        if teto_cpu:
            freia_cpu()
        compassa_ritmo(tt)
        if teto_cpu:
            ritmo["cpu_t"] = time.perf_counter()       # a espera do limite de velocidade não conta como trabalho

    def compassa_ritmo(tt):
        """O limite de velocidade: espera até o relógio alcançar o tempo simulado tt (a âncora é o primeiro bloco depois de
        começar, de continuar ou de trocar a velocidade). Atrasado mais de 0,5 s (o computador não acompanha, ou o laptop
        dormiu), ancora de novo em vez de correr para alcançar. A pausa, o parar e a velocidade trocada acordam a espera. Um
        controle ao vivo só acorda uma espera longa (em câmera muito lenta, uma amostra leva segundos), e uma vez até o
        relógio alcançar: se cada movimento acordasse, arrastar adiantaria uma amostra por vez, e a rodada pararia depois."""
        vel = ritmo["vel"]                               # (a linha do HTTP troca vel e t0 a qualquer instante: lidos uma vez)
        if not vel and not vivos_def:                    # sem limite e sem controle ao vivo: nada a fazer (o caminho de sempre)
            return
        agora = time.perf_counter()
        mede_ritmo(tt, agora)
        if not vel:
            return
        t0_, r0_ = ritmo["t0"], ritmo["r0"]
        if t0_ is None or r0_ is None:
            ritmo.update(t0=tt, r0=agora)
            return
        alvo_ = r0_ + (tt - t0_) / vel
        if alvo_ - agora < -0.5:
            ritmo.update(t0=tt, r0=agora)
            return
        while not (controle_rodada["parar"].is_set() or controle_rodada["pausa"].is_set() or ritmo["vel"] != vel):
            falta = alvo_ - time.perf_counter()
            if falta <= 0.002:
                return
            if falta > 0.3 and vivos_fila["pend"] and alvo_ - falta >= ritmo.get("adiantou", 0.0):
                ritmo["adiantou"] = alvo_                # a amostra seguinte agora; outra adiantada, só depois da hora desta
                return
            time.sleep(min(falta, 0.05))

    def pausado():
        """A pausa: o ritmo recomeça de onde estiver ao continuar (não corre para alcançar o tempo parado)."""
        rodada["estado"] = "pausada"
        ritmo.update(t0=None, mt=None, cpu_t=None)      # a pausa não conta como trabalho nem como atraso
        time.sleep(0.1)

    def anda(k0, npassos, escritas):
        """Anda npassos a partir do passo k0, escrevendo (SETM) antes do passo k0 + o cada lista de escritas[o]."""
        feito, tt = 0, None
        for o in sorted(x for x in escritas if 0 <= x < npassos):
            if o > feito:
                tt = passos(o - feito); feito = o
            MOTOR.cmd("SETM " + " ".join(escrita_ok(escritas[o])))
        if npassos > feito:
            tt = passos(npassos - feito)
        return tt

    agenda = {}                                     # escritas do controle por passo absoluto (a de uma amostra pode cair no trecho seguinte)

    def escritas_do_trecho(k0, npassos):
        """As escritas que caem em [k0, k0 + npassos): as do controle (agenda) e as dos acionamentos de CONST."""
        esc = {w - k0: agenda.pop(w) for w in sorted(agenda) if k0 <= w < k0 + npassos}
        i1 = bisect.bisect_left(eventos, k0 + npassos)
        for w in eventos[bisect.bisect_left(eventos, k0):i1]:
            esc.setdefault(w - k0, []).extend(escritas_ev[w])   # na mesma escrita, o acionamento vem depois (prevalece); só os
        if bancada and i1:                                      # do trecho (uma rodada longa junta muitos movimentos); na
            for w in eventos[:i1]:                              # bancada, os já escritos saem (horas de botão não acumulam)
                escritas_ev.pop(w, None)
                eventos_set.discard(w)
            del eventos[:i1]
        return esc

    stepc = dict(usa=laco == "novo", idx={b: i for i, b in enumerate(escritos)})   # o Ts numa chamada (PREP/STEPC, patch 0010)
    # as amostras de dentro do Ts (patch 0011, STEPCS): com controle em Python, o scope grava no intervalo pedido (m passos)
    # mesmo menor que o Ts — a cada k passos, k o maior divisor de nTs que não passa de m (o intervalo uniforme e os
    # instantes do Ts entre eles); o controle continua recebendo só o instante do Ts. k = 0: só o instante do Ts (o de antes)
    dentro = dict(k=max(d for d in range(1, m + 1) if nTs % d == 0) if trab and m < nTs else 0)

    def prepara_controle():
        """Antes do 1º Ts (e antes do meta ir ao scope): o PREP e, para as amostras de dentro do Ts, se o Gecko tem o
        STEPCS (uma chamada de 0 passos: nada anda); sem ele, o scope grava no instante do Ts, como antes."""
        if stepc["usa"]:
            prepara_stepc()
        rodada["stepc"] = stepc["usa"]                   # o Ts numa chamada valendo (a comparação confere)
        if dentro["k"] and stepc["usa"]:
            try:
                MOTOR.cmd(f"STEPCS {dentro['k']} 0 0")
            except ErroMotor as e:
                if "SEM_STEPCS" not in str(e):
                    raise
                dentro["k"] = 0
        else:
            dentro["k"] = 0
        if dentro["k"]:
            meta.update(dt=dt * dentro["k"], Ts=dt * dentro["k"])
        rodada["amostra_dentro_ts"] = dentro["k"] * dt    # o intervalo de gravação dentro do Ts (0: só o instante do Ts)

    def prepara_stepc():
        """O PREP: os nomes lidos no fim de cada Ts (os sinais), os das médias (as perdas) e os CONST que a rodada escreve
        (as atuações e os acionamentos), registrados uma vez no Gecko; sem o patch 0010 (SEM_STEPC), o caminho de antes."""
        nomes = [el for el, _ in sinais]
        try:
            MOTOR.cmd(f"PREP {len(nomes)} {' '.join(nomes)} {len(els_media)} {' '.join(els_media)} {len(escritos)} {' '.join(escritos)}")
        except ErroMotor as e:
            if "SEM_STEPC" not in str(e):
                raise
            stepc["usa"] = False

    def anda_stepc(npassos, escritas, sem_dentro=False):
        """Um Ts numa chamada (STEPC): os mesmos trechos, escritas e leituras do anda() + le_gecko() — cada escrita antes do
        passo dela, na ordem da lista (o controle, depois o acionamento: o último prevalece); as médias das perdas pela mesma
        conta (soma_trecho, trecho a trecho). Devolve (o tempo no fim, os valores), ou None se o Gecko não tem o patch.
        sem_dentro: sem as amostras de dentro do Ts (o salto da bancada em quadros: o trecho que a tela não mostra)."""
        kd = 0 if sem_dentro else dentro["k"]
        offs = sorted(x for x in escritas if 0 <= x < npassos)
        fora = {o: [e_ for e_ in escrita_ok(escritas[o]) if e_.split(":")[1] != "const"] for o in offs}
        if any(fora[o] for o in offs if o > 0):
            return None                                  # o caminho de antes (anda) faz a escrita no passo certo
        if fora.get(0):
            MOTOR.cmd("SETM " + " ".join(fora[0]))
            escritas = {**escritas, 0: [e_ for e_ in escritas[0] if e_.split(":")[1] == "const"]}
        ws, qs, feito = [], [], 0
        for o in offs:
            if o > feito:                                # os trechos do anda(): até cada escrita e o resto
                qs.append(o - feito); feito = o
            for e_ in escritas[o]:
                b, _, v = e_.split(":", 2)               # "bloco:const:valor" (o mesmo texto do SETM)
                ws.append(f"{o} {stepc['idx'][b]} {v}")
        if npassos > feito:
            qs.append(npassos - feito)
        pedido = f"{npassos} {len(ws)} {' '.join(ws)}".rstrip()
        try:
            v = MOTOR.cmd(f"STEPCS {kd} {pedido}" if kd else f"STEPC {pedido}").split()
        except ErroMotor as e:
            if "SEM_STEPC" not in str(e):                # SEM_STEPC ou SEM_STEPCS: o Gecko não andou
                raise
            stepc["usa"] = False                         # este Ts e os seguintes pelo caminho de antes (no instante do Ts)
            dentro["k"] = 0
            return None
        w, np_, na = 2 + len(els_media), len(sinais), len(els_media)
        if int(v[0]) != len(qs):
            raise ErroMotor(f"STEPC: {v[0]} != {len(qs)}")   # i18n-ok (protocolo: o motor e o servidor discordam)
        tt = None
        for i, q in enumerate(qs):
            reg = v[1 + i * w: 1 + (i + 1) * w]
            tt = float(reg[0])
            if els_media:
                soma_trecho(q, tt, reg[2:])
            andou(q, tt, int(float(reg[1])))
        pos = 1 + len(qs) * w
        vals_ = valores_gecko(v[pos:pos + np_])
        if not kd:
            return tt, vals_, [], None
        # as amostras de dentro do Ts: {t, passo, pontos, médias das perdas desde a anterior}; e a cauda (as médias desde a
        # última até o fim do Ts: as perdas da amostra do instante do Ts)
        pos += np_
        ns, wa, subs = int(float(v[pos])), 2 + np_ + na, []
        pos += 1
        for i in range(ns):
            reg = v[pos + i * wa: pos + (i + 1) * wa]
            subs.append((float(reg[0]), valores_gecko(reg[2:2 + np_]),
                         {k_: f * float(x) for (k_, f), x in zip(canal_media, reg[2 + np_:])}))
        pos += ns * wa
        cauda = {k_: f * float(x) for (k_, f), x in zip(canal_media, v[pos + 1:pos + 1 + na])} if int(float(v[pos])) else {}
        return tt, vals_, subs, cauda

    teto_log = dict(prox=0.0)

    def apara_log():
        """A bancada: o controle.log guarda só o fim (um print() a cada Ts por horas encheria o disco). Olha a cada 0,1 s
        de relógio (o tamanho do arquivo aberto: ~1 µs); passou de LOG_TETO, o que veio até ali vai para controle.log.1 (o de
        antes sai) e o controle.log recomeça com o aviso: no máximo ~2 × LOG_TETO no disco, mais o que o código imprimir em
        0,1 s (o controle só escreve quando o laço pede um Ts). O corte é pelo arquivo aberto aqui (o log), que o processo do controle
        herdou: a posição de escrita é uma só para os dois (no Linux e no Windows), e ela volta ao começo junto com o corte
        (cortado por fora, o controle seguiria escrevendo na posição antiga, depois de um buraco de zeros, no Windows).
        Roda entre dois Ts, com o controle parado esperando o pedido seguinte: ninguém escreve no meio."""
        if not (bancada and trab):
            return                                       # a rodada com fim: nada (nem o relógio)
        agora = time.monotonic()
        if agora < teto_log["prox"]:
            return
        teto_log["prox"] = agora + LOG_OLHA
        arq_log = pasta / "controle.log"
        try:
            if os.fstat(log.fileno()).st_size <= LOG_TETO:
                return
            shutil.copyfile(arq_log, arq_log.with_name("controle.log.1"))
            fd = log.fileno()
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, (lingua.tr("rodada.bancada_log_cortado") + "\n").encode())
        except OSError:
            pass

    def espera_parar_no_erro(e):
        """A bancada não acaba num erro do código do controle: pausa e mostra a linha (erro_pausa), com a tela (a última
        janela) como estava, para ver o que aconteceu antes. Seguir não dá (o código teria que mudar e a rodada só usa o do
        início): só o Parar encerra, e a janela é gravada."""
        rodada.update(estado="pausada", erro_pausa=dict(erro=str(e), erro_controle=dict(linha=e.linha, rastro=e.rastro, arquivo=e.arquivo)))
        ritmo.update(t0=None, mt=None)
        while not controle_rodada["parar"].is_set():
            time.sleep(0.1)

    def laco_controle(pub):
        """A cada Ts: medidas → passo() do usuário → atuações nos CONST → Ts no Gecko. Publica a cada "cada" períodos."""
        k, j, tt, regs, avisados = 0, 0, 0.0, None, set()
        cauda = None                                     # amostras de dentro do Ts: as perdas da amostra do instante do Ts
        veio_do_salto = False                            # o Ts de antes foi do salto (sem as de dentro, sem cauda)
        vals = dict(iniciais) if iniciais else le_gecko()       # t = 0: o estado inicial (INICIAL), não os zeros
        media(soma_ts)
        mts = {}                                         # as perdas do m[...]: a média do último Ts (em t = 0, o ponto)
        while k < n and not controle_rodada["parar"].is_set():
            if controle_rodada["pausa"].is_set():
                pausado(); continue
            rodada["estado"] = "rodando"
            aplica_vivos(k)                              # os controles ao vivo: escritos no começo deste Ts
            salto = saltando(pub)                        # a bancada em quadros: entre um quadro e outro, sem as de dentro do Ts
            if j in params_ev:                           # acionamentos de p[...]: valem a partir desta amostra
                trab.pede({"op": "parametros", "p": params_ev[j]})
            res = trab.pede({"op": "passo", "t": tt, "m": ao_controle(dict(vals, **mts))})
            a, sreg = res["a"], res["s"]
            fora = [x for x in a if x not in atu or x not in ctl["atuacoes"]]
            if fora:
                raise ErroControle(lingua.tr("rodada.devolveu_nao_marcada", lista=", ".join(fora)))
            passo = min(nTs, n - k)
            for x, v in a.items():                       # vale no circuito em k + d (antes do passo k + desl, ver destinos_controle)
                if isinstance(v, list):                  # o padrão dentro da amostra: o valor o vale em k + d + o (escrito só onde muda)
                    if len(v) != nTs:
                        raise ErroControle(lingua.tr("rodada.padrao_tamanho", x=x, n=len(v), nTs=nTs))
                    ant = None
                    for o, vo in enumerate(v):
                        if vo != ant:
                            agenda.setdefault(k + desl[x] + o, []).append(f"{atu[x]}:const:{vo!r}")
                            ant = vo
                else:
                    agenda.setdefault(k + desl[x], []).append(f"{atu[x]}:const:{v!r}")
            if regs is None:                             # as variáveis do scope() ficam fixas na 1ª amostra (colunas alinhadas)
                # (um sinal só do controle não é coluna: scope("x", m["x"]) o grava com o nome dele); o nome de uma coluna
                # gravada (ou t) vira ctrl_x, e o que ainda colidir ganha "_" (dois nomes iguais derrubariam a rodada)
                regs, usadas = {}, set(canais_scope) | set(NOMES_DO_NPZ)
                for x in sorted(sreg):
                    if not IDENT.match(x):
                        continue
                    col = x if x not in usadas else "ctrl_" + x
                    while col in usadas:
                        col += "_"
                    usadas.add(col)
                    regs[x] = col
                avisados = set(regs)
            for x in (sorted(set(sreg) - avisados) if len(avisados) - len(regs) < 6 else ()):   # o que não vai para o
                avisados.add(x)                          # scope: avisa uma vez (não some calado)
                if len(avisados) - len(regs) == 6:       # nome novo a cada amostra: um aviso só, e o conjunto para de crescer
                    avisos_rodada.append(lingua.tr("rodada.scope_mais_nomes"))   # (a bancada não tem fim)
                    break
                avisos_rodada.append(lingua.tr("rodada.scope_nome_invalido", x=x) if not IDENT.match(x) else
                                     lingua.tr("rodada.scope_nome_tarde", x=x, t=f"{tt:g}"))
            no_quadro = False
            if j % cada == 0:
                if salto and time.monotonic() < quadro["prox"]:   # no salto, no máximo SALTO_AMOSTRAS/s; a que não vai
                    if cauda is None:                    # zera as médias das perdas: a próxima cobre só o trecho dela
                        media()
                else:                                    # a 1ª do quadro, com as de dentro do Ts, vem depois de um Ts do salto
                    # (sem cauda: as perdas dela seriam a média do Ts inteiro, não do trecho de k passos das vizinhas): só na
                    # tendência; o quadro começa na 1ª de dentro do Ts
                    no_quadro = not salto and not (veio_do_salto and dentro["k"] and stepc["usa"])
                    (pub.amostra if no_quadro else pub.salto)(dict(t=tt, **ao_scope(dict(vals, **(media() if cauda is None else cauda))),
                                                                  **{col: sreg.get(x, float("nan")) for x, col in regs.items()}))
                    if salto:
                        quadro["prox"] = time.monotonic() + 1 / SALTO_AMOSTRAS
                    elif no_quadro:
                        conta_quadro(1)
            esc = escritas_do_trecho(k, passo)
            r_ = anda_stepc(passo, esc, sem_dentro=salto) if stepc["usa"] else None
            if r_ is None:                               # o caminho de antes: STEP/SETM por trecho e o GETM no fim
                r_ = anda(k, passo, esc), le_gecko(), [], None
            tt, vals, subs, cauda_ = r_
            for ts, vs, fs in subs:                      # dentro do Ts: o circuito a cada k passos; o controle, o do instante do Ts
                pub.amostra(dict(t=ts, **ao_scope(dict(vs, **fs)), **{col: sreg.get(x, float("nan")) for x, col in regs.items()}))
            conta_quadro(len(subs))
            if cauda_ is not None:
                media()                                  # as somas das perdas por trecho: o scope usa as médias de dentro do Ts
                cauda = cauda_
            elif salto:                                  # o salto anda sem as de dentro: a amostra do Ts volta às médias do Ts
                cauda = None
            k += passo; j += 1
            veio_do_salto = salto
            mts = media(soma_ts)
            rodada.update(t=tt, amostras=rodada["amostras"] + (1 if (no_quadro if bancada else j % cada == 0) else 0) + len(subs))
            compassa(tt)
            apara_log()
        # a amostra do fim; na bancada, só na tendência (nela o código não escreveu nada: na tela, os sinais dele acabariam num
        # buraco, e o Medir diria que falta uma amostra; parada num salto, ela ainda emendaria no último quadro)
        (pub.salto if bancada else pub.amostra)(dict(t=tt, **ao_scope(dict(vals, **(media() if cauda is None else cauda))),
                                                                     **{col: float("nan") for col in (regs or {}).values()}))
        return k

    lote = dict(usa=laco == "novo", q=8)                # amostras por bloco (STEPS): cresce até o bloco levar ~0,05–0,2 s

    def amostras_do_bloco(k, teto=None):
        """Quantas amostras inteiras (m passos cada) a partir do passo k cabem num bloco: sem escrita de CONST dentro (a amostra
        com uma escrita, mesmo no 1º passo dela, vai pelo caminho de uma a uma, que a faz no passo certo) e sem a última
        amostra mais curta."""
        q = min(lote["q"] if teto is None else teto, (n - k) // m)
        i = bisect.bisect_left(eventos, k)
        if i < len(eventos):
            q = min(q, (eventos[i] - k) // m)
        vel = ritmo["vel"]
        if vel:                                          # com limite de velocidade, blocos de ~50 ms de relógio: o controle
            q = min(q, max(1, int(vel * 0.05 / (m * dt))))   # ao vivo responde rápido
        return q

    def anda_bloco(pub, k, q, mm=None, salto=False):
        """q amostras de m passos numa chamada (STEPS): as mesmas contas da amostra a amostra (soma_trecho, valores_gecko,
        media), publicadas uma a uma; devolve o passo seguinte, ou None se o Gecko não tem o lote (jar sem o patch 0008).
        salto: o trecho entre dois quadros da bancada, em amostras de mm passos (esparsas: só a tendência e o valor atual)."""
        mm = mm or m
        nomes = [el for el, _ in sinais]
        t0 = time.perf_counter()
        try:
            v = MOTOR.cmd(f"STEPS {mm} {q} {len(nomes)} {' '.join(nomes)} {len(els_media)} {' '.join(els_media)}".rstrip()).split()
        except ErroMotor as e:
            if "SEM_LOTE" not in str(e):
                raise
            lote["usa"] = False                         # o Gecko não andou: segue uma a uma (o caminho de antes)
            return None
        w, np_ = 2 + len(nomes) + len(els_media), len(nomes)
        regs = int(v[0])
        tt = None
        destino = pub.salto if salto else pub.amostra
        for i in range(regs):
            reg = v[1 + i * w: 1 + (i + 1) * w]
            tt = float(reg[0])
            andou(mm, tt, int(float(reg[1])))
            if els_media:
                soma_trecho(mm, tt, reg[2 + np_:])
            k += mm
            destino(dict(dict(t=tt, **valores_gecko(reg[2:2 + np_])), **media()))
        if regs:
            rodada.update(t=tt, amostras=rodada["amostras"] + (0 if salto else regs))
        gasto = time.perf_counter() - t0                 # o bloco seguinte: ~0,05–0,2 s (a pausa, o parar e o ao vivo entre blocos)
        if salto:                                        # no salto, blocos curtos (~20–50 ms): o quadro seguinte começa na hora;
            qm = q * mm // m                             # em amostras de m passos (a medida do quadro)
            quadro["q"] = min(qm * 2, 10_000_000) if gasto < 0.02 else max(1, qm // 2) if gasto > 0.05 else max(1, qm)
            quadro["taxa"] = qm / max(gasto, 1e-6)
        else:
            lote["q"] = min(lote["q"] * 2, 100_000) if gasto < 0.05 else max(1, lote["q"] // 2) if gasto > 0.2 else lote["q"]
        return k

    quadro = dict(janela=0, n=0, t0=None, ate=None, q=1000, taxa=None, prox=0.0, qa=1000, taxa_a=None)   # a bancada em quadros (conta_quadro)

    def conta_quadro(nq):
        """A bancada em quadros (a janela curta, como um osciloscópio): nq amostras entraram na tela. Com a janela cheia em
        menos de QUADRO_PERIODO de relógio, a rodada anda sem ler até completar o período (o salto: o mesmo circuito, passo a
        passo no Gecko, só sem trazer cada amostra ao Python) e captura a seguinte; a tela mostra um quadro novo a cada
        ~0,25 s, e a janela curta não deixa a bancada mais lenta. A janela que leva mais que isso (a longa, ou a rodada
        lenta) rola, como antes."""
        if not quadro["janela"] or not nq:
            return
        agora = time.monotonic()
        if quadro["t0"] is None:
            quadro["t0"] = agora
        quadro["n"] += nq
        if quadro["n"] >= quadro["janela"]:
            if agora - quadro["t0"] < QUADRO_PERIODO:
                quadro["ate"] = quadro["t0"] + QUADRO_PERIODO
            quadro.update(n=0, t0=None if quadro["ate"] else agora)

    def saltando(pub, em_lote=False):
        """True no salto entre dois quadros; acabado o período, começa a captura do quadro seguinte. em_lote: o laço sabe andar
        o salto em resolução cheia (anda_atento), para o gatilho armado numa página do Scope não perder um disparo nele."""
        if quadro["ate"] is None:
            return False
        if pub.trecho_gravando() or (pub.atento() and not em_lote):   # "Gravar daqui", ou um gatilho armado: resolução cheia
            quadro.update(ate=None, n=0, t0=time.monotonic())   # (a tela rola, a partir de um quadro novo: sem emendar no de antes do salto)
            pub.quadro_novo()
            return False
        if time.monotonic() < quadro["ate"]:
            return True
        quadro.update(ate=None, n=0, t0=time.monotonic())
        pub.quadro_novo()
        return False

    def anda_salto(pub, k):
        """Um bloco do salto: amostras de mm passos (um múltiplo de m: a grade das amostras não muda), esparsas — umas 8 por
        coluna da tendência, e no máximo SALTO_AMOSTRAS por segundo de relógio (as colunas do começo são estreitas: a regra
        das 8 sozinha leria quase todo passo). O bloco não passa do fim do período. None: nada cabe (uma escrita logo ali):
        o caminho de uma a uma, que a faz no passo certo."""
        livre = amostras_do_bloco(k, teto=quadro["q"])  # em amostras de m passos (até uma escrita, o limite de velocidade)
        if quadro["taxa"]:
            livre = min(livre, max(1, int(quadro["taxa"] * (quadro["ate"] - time.monotonic()))))
        if livre <= 0:
            return None
        f_tend = int(pub.tendencia.largura / (8 * m * dt)) if pub.tendencia else 1
        f_orc = quadro["taxa"] / SALTO_AMOSTRAS if quadro["taxa"] else livre / 20   # o 1º bloco: no máximo 20 amostras
        f = max(1, min(livre, max(f_tend, math.ceil(f_orc))))   # ao menos uma amostra no bloco; o orçamento arredondado
                                                         # para cima (com int, entre 2000 e 4000 amostras/s passava tudo)
        return anda_bloco(pub, k, livre // f, mm=m * f, salto=True)

    def anda_atento(pub, k):
        """Um bloco do salto com um gatilho armado (o Único ou o Normal de um painel do Scope): todas as amostras de m passos,
        numa chamada e em vetores (o caminho da tela, uma a uma no Python, seria 5 a 20 vezes mais lento), para a vigia do
        publicador achar o disparo; a tendência e o valor atual seguem com as esparsas, como no anda_salto."""
        w, np_ = 2 + len(sinais) + len(els_media), len(sinais)
        livre = amostras_do_bloco(k, teto=min(quadro["qa"], ATENTO_VALORES // w))
        if quadro["taxa_a"]:
            livre = min(livre, max(1, int(quadro["taxa_a"] * (quadro["ate"] - time.monotonic()))))
        if livre <= 0:
            return None
        f = max(1, min(livre, max(int(pub.tendencia.largura / (8 * m * dt)) if pub.tendencia else 1,
                                  math.ceil(quadro["taxa_a"] / SALTO_AMOSTRAS if quadro["taxa_a"] else livre / 20))))
        q = livre // f * f
        nomes = [el for el, _ in sinais]
        t0 = time.perf_counter()
        pede = f"{m} {q} {len(nomes)} {' '.join(nomes)} {len(els_media)} {' '.join(els_media)}".rstrip()
        try:
            v = MOTOR.cmd(("STEPSB " if lote.get("bin", True) else "STEPS ") + pede)
        except ErroMotor as e:
            if desconhece(e, "STEPSB"):      # um motor de antes, que ainda não o conhece: em texto
                lote["bin"] = False
                return anda_atento(pub, k)
            if "SEM_LOTE" not in str(e):
                raise
            lote["usa"] = False
            return None
        import numpy as np
        a = (np.frombuffer(base64.b64decode(v), dtype="<f8") if lote.get("bin", True) else np.array(v.split()[1:], dtype=float)).reshape(-1, w)
        regs = len(a)
        if not regs:
            return k
        curtas = np.flatnonzero(a[:, 1] < m)             # (o Gecko parou no meio: o erro de sempre)
        parou = a[int(curtas[0])] if curtas.size else a[-1]
        a = a[:int(curtas[0])] if curtas.size else a     # as de antes da parada ainda valem: o disparo pode estar nelas
        regs = len(a)
        cols = {"t": a[:, 0]}
        cols.update({canal: fa * a[:, 2 + j] for j, ((_, canal), fa) in enumerate(zip(sinais, fator))})
        medias = {k_: fa * a[:, 2 + np_ + j] for j, (k_, fa) in enumerate(canal_media)}
        cols.update(medias)                              # as perdas: a média de cada amostra
        if regs:
            pub.bloco_atento(cols)
        for i in range(f - 1, regs, f):
            pub.salto(dict({c: float(x[i]) for c, x in cols.items()}, **{c: float(x[i - f + 1:i + 1].mean()) for c, x in medias.items()}))
        andou(m, float(parou[0]), int(parou[1]))
        if els_media:
            relogio["t"] = float(a[-1, 0])
        rodada.update(t=float(a[-1, 0]))
        gasto = time.perf_counter() - t0
        quadro["qa"] = min(q * 2, 1_000_000) if gasto < 0.02 else max(1, q // 2) if gasto > 0.05 else q
        quadro["taxa_a"] = q / max(gasto, 1e-6)
        return k + regs * m

    def laco_simples(pub):
        """Sem controle: anda m passos, lê e publica — em blocos de amostras (STEPS, laco "novo") ou uma a uma."""
        k = 0
        pub.amostra(dict(t=0.0, **(iniciais or le_gecko())))
        while k < n and not controle_rodada["parar"].is_set():
            if controle_rodada["pausa"].is_set():
                pausado(); continue
            rodada["estado"] = "rodando"
            aplica_vivos(k)                              # os controles ao vivo: escritos antes do passo k (o bloco para ali)
            salto = saltando(pub, lote["usa"])           # a bancada em quadros: entre um quadro e outro, sem ler
            if lote["usa"]:
                if salto:
                    k2 = (anda_atento if pub.atento() else anda_salto)(pub, k)
                else:
                    q = amostras_do_bloco(k)
                    if quadro["janela"]:                 # o bloco para no fim do quadro (a decisão de saltar vem ali)
                        q = min(q, quadro["janela"] - quadro["n"])
                    k2 = anda_bloco(pub, k, q) if q > 0 else None
                    if k2 is not None:
                        conta_quadro((k2 - k) // m)
                if k2 is not None:
                    k = k2
                    compassa(rodada["t"])
                    continue
            passo = min(m, n - k)
            tt = anda(k, passo, escritas_do_trecho(k, passo)); k += passo
            amostra = dict(dict(t=tt, **le_gecko()), **media())
            if salto:
                pub.salto(amostra, densa=True)
            else:
                pub.amostra(amostra)
                conta_quadro(1)
            rodada.update(t=tt, amostras=rodada["amostras"] + (0 if salto else 1))
            compassa(tt)
        return k

    def laco():
        erro_prep = None
        if trab:
            try:
                prepara_controle()                       # o PREP antes do meta ir ao scope (o intervalo de dentro do Ts)
            except Exception as e:
                erro_prep = e
        janela = None
        if bancada:                                      # as amostras da janela da tela (tfim): o que fica, até o fim
            janela = max(10, math.ceil(tfim / meta["dt"] - 1e-9) + 1)
            meta["bancada"] = {"janela": janela}
            quadro["janela"] = janela
        pub = PublicadorScope(SCOPE, meta, janela=janela)
        if bancada:
            run_online["pub"] = pub                      # o Scope aberto conta como alguém olhando (vigia_run_online)
        if bancada:                                      # outra rodada no Scope ao vivo (um run.py com --scope): a bancada
            cedeu, voltou = lingua.tr("rodada.scope_cedido"), lingua.tr("rodada.scope_retomado")   # cede, e volta quando
            pub.ao_ceder = lambda c: avisos_rodada.append(cedeu if c else voltou)   # ela terminar; o aviso diz
            capturas = {"n": 0, "trava": threading.Lock()}

            def captura():                               # "Capturar a tela" (o Scope): a janela, o mostrador e a tendência
                with capturas["trava"]:                  # de agora, na pasta da rodada; a bancada segue
                    capturas["n"] += 1
                    f = pasta / f"scope_{nome}_captura{capturas['n']}.npz"
                    while f.exists():                    # (uma pasta antiga com capturas de uma bancada de mesmo nome)
                        capturas["n"] += 1
                        f = pasta / f"scope_{nome}_captura{capturas['n']}.npz"
                    vivos_agora = [dict(x) for x in rodada.get("vivos") or []]
                    t, n_am = pub.captura(f, {"captura": capturas["n"], "vivos_agora": vivos_agora} if vivos_agora
                                          else {"captura": capturas["n"]})
                return {"ok": True, "arq": relativo(f), "t": t, "amostras": n_am, "captura": capturas["n"]}
            controle_rodada["captura"] = captura
            trechos = {"n": 0, "trava": threading.Lock()}

            def trecho_pronto(tr, completo, n_tr, segundos, vivos_ini):
                """O trecho do "Gravar daqui" fechado: uma pasta de rodada à parte (<data>_<nome>_trecho<N>, que o "por cima"
                de uma rodada de mesmo nome não confunde com a anterior), com a gravação em resolução cheia, o circuito, o
                controle e os movimentos da bancada até ali, e o resumo; o Comparar e o Figuras a abrem como uma rodada."""
                import numpy as np                       # só aqui (como no substitui_anteriores)
                tt = tr["dados"]["t"]
                t0_, t1_ = float(tt[0]), float(tt[-1])
                agora = time.time()
                for k_ in range(120):
                    d = RODADAS / f"{time.strftime('%Y-%m-%d_%H%M%S', time.localtime(agora + k_))}_{nome}_trecho{n_tr}"
                    try:
                        d.mkdir(parents=True)
                        break
                    except FileExistsError:
                        continue
                else:
                    raise ErroMotor(lingua.tr("rodada.sem_pasta", nome=nome))
                m_ = json.loads(json.dumps(pub.meta))    # o meta da bancada, sem a janela (esta gravação é inteira)
                m_.pop("bancada", None); m_.pop("origem", None)
                m_.update(origem="trecho", trecho=dict(n=n_tr, t0=t0_, t1=t1_, pedido=segundos, completo=completo,
                                                       bancada=pasta.name), vivos_agora=vivos_ini)
                npz = d / f"scope_{nome}.npz"
                np.savez_compressed(npz, meta=np.array(json.dumps(m_, ensure_ascii=False)),
                                    **{k_: np.frombuffer(v_, dtype=float) for k_, v_ in tr["dados"].items()})
                for f_ in pasta.iterdir():
                    if f_.is_file() and (f_.suffix in TRECHO_COPIA or f_.name in ("controle.json", VIVOS_ARQ)):
                        shutil.copy2(f_, d / f_.name)
                try:
                    resumo_rodada.escreve(npz, d, estado={"estado": "fim" if completo else "parada"})
                except Exception as e:
                    print(f"{time.strftime('%H:%M:%S')} resumo do trecho {n_tr} de {nome}: {e}", flush=True)  # i18n-ok (log)
                if rodada.get("inicio") == inicio:       # (a bancada já acabou e outra rodada começou: não é dela)
                    rodada.setdefault("trechos", []).append(dict(n=n_tr, arq=relativo(npz), t0=t0_, t1=t1_, completo=completo))
                    if (rodada.get("gravando") or {}).get("n") == n_tr:
                        rodada.pop("gravando", None)

            def trecho_falhou(n_tr, e):
                if rodada.get("inicio") == inicio:
                    avisos_rodada.append(lingua.tr("rodada.trecho_falhou", n=n_tr, erro=e))
                    if (rodada.get("gravando") or {}).get("n") == n_tr:
                        rodada.pop("gravando", None)

            def gravar_daqui(segundos):
                """"Gravar daqui": os próximos segundos simulados em resolução cheia, numa pasta de rodada à parte."""
                try:
                    segundos = float(segundos)
                except (TypeError, ValueError):
                    segundos = float("nan")
                if not (math.isfinite(segundos) and segundos > 0):
                    raise ErroMotor(lingua.tr("rodada.trecho_segundos"))
                n_am = math.floor(segundos / meta["dt"] + 1e-9) + 1
                teto_am = min(TRECHO_MAX, TRECHO_VALORES // (len(pub.ultimo) or len(canais_scope) + 1))   # (ultimo: com o t)
                if n_am > teto_am:
                    raise ErroMotor(lingua.tr("rodada.trecho_demais", s=f"{segundos:g}", n=n_am, max=teto_am,
                                              s_max=f"{(teto_am - 1) * meta['dt']:.4g}"))
                with trechos["trava"]:
                    n_tr = trechos["n"] + 1
                    vivos_ini = [dict(x) for x in rodada.get("vivos") or []]

                    def ao_fim(tr, completo):
                        try:
                            trecho_pronto(tr, completo, n_tr, segundos, vivos_ini)
                        except Exception as e:
                            trecho_falhou(n_tr, e)
                            raise
                    if pub.trecho_gravando():
                        raise ErroMotor(lingua.tr("rodada.trecho_ja"))
                    antes_g = rodada.get("gravando")     # antes do pedido: um trecho curto pode fechar (e tirar a marca)
                    rodada["gravando"] = prog = dict(n=n_tr, segundos=segundos, amostras=n_am, feito=0.0)   # antes desta linha voltar
                    if not pub.grava_trecho(segundos, n_am, ao_fim, prog):
                        rodada["gravando"] = antes_g
                        raise ErroMotor(lingua.tr("rodada.trecho_ja"))
                    trechos["n"] = n_tr
                return {"ok": True, "trecho": n_tr, "segundos": segundos, "amostras": n_am}
            controle_rodada["gravar_daqui"] = gravar_daqui

            def posicoes():
                """"Virar rodada": a posição de agora de cada controle ao vivo (o pulso e o botão de apertar não: voltam sozinhos)."""
                with vivos_fila["trava"]:
                    vals = dict(vivos_fila["valores"])
                out = []
                for a_, v_ in sorted(vivos_def.items()):
                    if v_["tipo"] in ("pulso", "aperta"):
                        continue
                    q_ = dict(alvo=a_, valor=float(vals.get(a_, valores_vivos[a_])), pot=bool(v_.get("pot")))
                    if v_.get("pot"):
                        q_.update(elemento=pots[a_]["elemento"], folha=pots[a_]["folha"])
                    else:
                        q_["bloco"] = v_["bloco"]
                    out.append(q_)
                return out
            controle_rodada["posicoes"] = posicoes
        try:
            if erro_prep is not None:
                raise erro_prep
            k = laco_controle(pub) if trab else laco_simples(pub)
            final = dict(estado="fim" if k >= n else "parada")
        except ErroControle as e:                                # erro no código do usuário: linha e rastro para o editor
            if bancada and erro_prep is None:
                espera_parar_no_erro(e)
            final = dict(estado="erro", erro=str(e), erro_controle=dict(linha=e.linha, rastro=e.rastro, arquivo=e.arquivo))
        except Exception as e:                                   # simulação que o Gecko recusa (ex.: circuito sem referência)
            final = dict(estado="erro", erro=str(e))
        finally:
            for k_ in ("captura", "gravar_daqui", "posicoes"):   # a bancada acabou: um pedido destes agora é recusado
                controle_rodada.pop(k_, None)
            with vivos_fila["trava"]:                    # a rodada acabou: um valor que chegar agora é recusado (não vale
                vivos_fila.update(rodada=None, pend={}, seq={}, valores={}, **{"def": {}})   # para a próxima)
            if log_vivos is not None:
                try:
                    log_vivos.close()
                except OSError:                          # disco cheio: o que não coube já se perdeu; o fim da rodada segue
                    pass
            if vivos_def or movs:                        # o .npz diz que houve controles ao vivo e os primeiros movimentos
                meta["vivos"] = {"controles": [{k: v for k, v in x.items() if k != "bloco"} for x in vivos_def.values()],
                                 "n": rodada.get("vivos_n", 0), "movimentos": movs}
            if trab:
                try:                                     # nada aqui pode impedir o fim da rodada (o END, os valores de volta,
                    guarda_vistas(trab, ctl, "rodada")   # a gravação): o estado ficaria "rodando" até reiniciar o MaiSim
                    trab.fecha()
                    log.close()
                    rodada["saida_controle"] = (pasta / "controle.log").read_text(errors="replace")[-4000:]   # (um código em C
                except Exception as e:                   # pode imprimir um byte qualquer)
                    print(f"{time.strftime('%H:%M:%S')} fim do controle da rodada {nome}: {e}", flush=True)  # i18n-ok (log)
            responde = True
            try:
                MOTOR.cmd("END")
            except ErroMotor as e:
                responde = not e.sem_resposta
            try:                                         # os CONST escritos pela rodada voltam ao valor de antes
                if valores_antes and gecko["vez"] == vez_gecko:
                    MOTOR.cmd(setm_devolve(valores_antes))
                arquivos.apaga(DEVOLVER)
            except ErroMotor as e:
                rodada.setdefault("avisos", []).append(lingua.tr("rodada.nao_devolveu_const", erro=e))
            except OSError as e:                         # no Windows, um antivírus com o arquivo aberto
                print(f"{time.strftime('%H:%M:%S')} {DEVOLVER.name} não apagado: {e}", flush=True)  # i18n-ok (log)
            if responde and gecko["vez"] == vez_gecko:   # (um Gecko travado levaria mais dois minutos para dizer que não responde)
                base_depois_da_rodada(pasta / (nome + ".ipes"), mexidas)
            else:
                copia_da_rodada(None)
            fim_ = locals().get("final") or dict(estado="erro", erro=lingua.tr("rodada.sem_estado"))
            try:
                pub.fecha(arq)                                   # grava o .npz antes de dizer "fim" (a tela abre o arquivo)
            except Exception as e:                               # disco cheio: a rodada acaba com o erro, e não fica "rodando"
                fim_ = dict(fim_, estado="erro", erro=(fim_["erro"] + " · " if fim_.get("erro") else "") + lingua.tr("rodada.nao_gravou", erro=e))
            rodada.update(segundos=round(time.time() - rodada["inicio"], 2), amostras=len(pub.tudo.get("t", [])))
            try:                                         # os "olhos" do Claude do MaiSim: o resumo ao lado do .npz
                resumo_rodada.escreve(arq, pasta, estado=dict(fim_, segundos=rodada.get("segundos")),
                                      saida_controle=rodada.get("saida_controle") or "")
            except Exception as e:
                print(f"{time.strftime('%H:%M:%S')} resumo da rodada {nome}: {e}", flush=True)  # i18n-ok (log)
            if por_cima and fim_.get("estado") in ("fim", "parada"):
                try:
                    fim_["substituidas"] = substitui_anteriores(nome, meta["modelo"], pasta)
                except OSError as e:
                    rodada.setdefault("avisos", []).append(lingua.tr("rodada.nao_tirou_anterior", erro=e))
            rodada.pop("erro_pausa", None)
            rodada.update(fim_)
    lingua.thread(laco).start()                       # os avisos da rodada no idioma de quem a começou
    return dict(rodada)


# a rodada "por cima" (Marcelo, 22/10: "não encher o disco"): a rodada nova continua numa pasta nova (sem misturar arquivos
# velhos nem ler o .npz pela metade) e, só depois de terminar bem (fim ou parada; com erro, a anterior fica), saem as pastas
# anteriores com o mesmo nome E do mesmo circuito que não estejam guardadas (.guardada). O modo autônomo da IA sempre cria
# nova; pela API, o padrão é criar nova (a tela manda por_cima)
GUARDADA = ".guardada"


def aplica_solver(arq, solver):
    """O método de integração (solverType) que vale na rodada, a partir do arquivo que o Gecko acabou de gravar (arq, a cópia
    da rodada): se o ⚙ pede outro, a linha é reescrita e o Gecko reabre o arquivo — ele só lê o solverType ao abrir (não há
    chamada remota para trocar, e cada componente guarda o seu ao nascer). A página já o aplica ao trocar no ⚙ (muda_solver);
    aqui fica o pedido pela API (e o Gecko fica com ele: o Salvar o grava no modelo). Devolve o que vale (0, 1, 2)."""
    b = Path(arq).read_bytes()
    gz = b[:2] == b"\x1f\x8b"
    t = (descomprime(b) if gz else b).decode("latin-1")   # latin-1: ida e volta byte a byte (o resto do arquivo intocado)
    atual = solver_do_texto(t)
    if solver is None or solver == atual:
        return 0 if atual is None else atual             # sem a linha, o Gecko usa o padrão dele (Euler implícito)
    t = troca_solver(t, solver).encode("latin-1")
    Path(arq).write_bytes(gzip.compress(t) if gz else t)
    abre(arq)
    return solver


def muda_solver(solver):
    """O ⚙ trocou o método de integração: vale já no circuito de trabalho (o Gecko salva, a linha muda e ele reabre), como uma
    variável global — o Salvar grava o que o ⚙ mostra, trocar marca "não salvo" (assinatura) e o Ctrl+Z desfaz."""
    arq = ESTADO.with_name("solver.ipes")
    MOTOR.cmd(f"SAVEAS {arq}")
    aplica_solver(arq, solver)


def rotulos_termicos(r, folhas=None):
    """Os rótulos dos nós térmicos das folhas (os terminais dos elementos THERM e as conexões térmicas): o que o TEMP mede."""
    out = set()
    for f in (folhas or ["0"]):
        fl = r["folhas"].get(str(f)) or {"elementos": [], "fios": []}
        out |= {t["rotulo"] for e in fl["elementos"] if e["dom"] == "THERM" for t in e.get("terminais", []) if t.get("rotulo")}
        out |= {x for e in fl["elementos"] if e["dom"] == "THERM" for x in e["entradas"] + e["saidas"] if x}
        out |= {w["rotulo"] for w in fl["fios"] if w["dom"] == "THERM" and w["rotulo"]}
    return out


def circuito_aberto():
    """O circuito como a rodada o grava no meta (e no resumo.md): o arquivo aberto ou "novo (sem arquivo)"."""
    return editor["aberto"] or "novo (sem arquivo)"  # i18n-ok (marcador: o meta e o resumo.md o comparam)


def chave_layout():
    """De quem é o layout do scope (guardado no navegador): o caminho do circuito; um novo, o momento em que foi criado (cada
    circuito novo com o seu). A página do simu e o meta da rodada dizem o mesmo, e as duas páginas leem o mesmo layout."""
    return editor["aberto"] or (f"novo:{editor['novo_desde']:.0f}" if editor.get("novo_desde") else "novo (sem arquivo)")  # i18n-ok (marcador)


def substitui_anteriores(nome, modelo, pasta_nova):
    if modelo == "novo (sem arquivo)":  # i18n-ok (marcador)                   # os circuitos sem arquivo são todos "novo": não dá para saber se é o mesmo
        return []
    import numpy as np                                   # só aqui: ler o meta das rodadas antigas
    padrao, out = re.compile(r"^\d{4}-\d\d-\d\d_\d{6}_" + re.escape(nome) + "$"), []
    for d in RODADAS.iterdir() if RODADAS.is_dir() else []:
        if not d.is_dir() or d == pasta_nova or not padrao.match(d.name) or (d / GUARDADA).exists():
            continue
        if any(d.glob(f"scope_{glob.escape(nome)}_captura*.npz")):   # uma bancada com capturas ("Capturar a tela", o Scope):
            continue                                     # o usuário pediu para guardar aquela tela — fica, como uma guardada
        f = d / f"scope_{nome}.npz"
        try:
            meta = json.loads(str(np.load(f, allow_pickle=False)["meta"]))
        except Exception:
            continue                                     # sem gravação (ou ilegível): não é "a anterior" — fica
        if meta.get("modelo") != modelo:
            continue                                     # o mesmo nome, outro circuito: fica
        tam = sum(x.stat().st_size for x in d.rglob("*") if x.is_file())
        shutil.rmtree(d, ignore_errors=True)
        out.append({"pasta": d.name, "tamanho": tam})
    return out


def guarda_rodada(rel, guardar=True):
    """Guarda (ou não) a rodada: a pasta dela ganha .guardada — o "por cima" não a substitui; apagar pede confirmação."""
    arq = (RAIZ / rel if not Path(rel).is_absolute() else Path(rel)).resolve()
    d = arq.parent
    if d.parent.resolve() != RODADAS.resolve() or not arq.name.startswith("scope_") or not arq.is_file():
        raise ErroMotor(lingua.tr("rodada.so_do_simu_guarda"))
    if guardar:
        (d / GUARDADA).write_text(time.strftime("%Y-%m-%d %H:%M") + "\n")
    else:
        (d / GUARDADA).unlink(missing_ok=True)
    return {"guardada": guardar, "pasta": d.name}


# ---------------------------------------------------------------- o circuito de uma gravação (Marcelo, 26/12/2026)
# A pasta de cada rodada guarda o circuito exato dela (<nome>.ipes) e, com o controle ligado, o controle.json e o
# controle.py. "Abrir o circuito desta simulação" (a lista de gravações e o Scope) os abre como um circuito novo, sem
# arquivo: o de onde a rodada veio pode ter mudado, e não é tocado; Salvar pede um nome. Rodar de novo dá as mesmas formas
# de onda. Tudo é lido e conferido antes de mexer no circuito aberto: ou abre inteiro, ou diz o que falta. A pasta da
# gravação só é lida.
DO_SIMU = ("gecko-maisim", "gecko-pew")                # o meta["planta"] de uma rodada do simulador (o DO_SIMU do scope)


def le_gravacao(rel):
    """(o scope_*.npz, o meta) de uma gravação do simulador. Só de uma pasta direto em RODADAS: outro caminho, uma gravação
    de um script ou de um arquivo importado (não há circuito) e uma ilegível são recusados, cada um com o motivo."""
    import numpy as np                                   # só aqui (como no substitui_anteriores)
    arq = dentro_de(RAIZ / str(rel or ""), RODADAS)      # (o caminho real: um atalho para fora não passa)
    if arq is None or arq.parent.parent != Path(os.path.realpath(RODADAS)) or not (arq.name.startswith("scope_") and arq.suffix == ".npz"):
        raise ErroMotor(lingua.tr("gravacao.fora"))
    if not arq.is_file():
        raise ErroMotor(lingua.tr("gravacao.sumiu", pasta=arq.parent.name))
    try:
        with np.load(arq, allow_pickle=False) as z:
            meta = json.loads(str(z["meta"]))
        if not isinstance(meta, dict):
            raise ValueError("meta")
    except Exception as e:                               # cortada, estragada, sem o meta: o que o zip e o NumPy levantam varia
        raise ErroMotor(lingua.tr("gravacao.ilegivel", pasta=arq.parent.name)) from e
    if meta.get("planta") == "maisim-script":
        raise ErroMotor(lingua.tr("gravacao.de_script"))
    if meta.get("planta") not in DO_SIMU:
        raise ErroMotor(lingua.tr("gravacao.sem_circuito"))
    return arq, meta


def tempos_do_meta(meta):
    """(Δt, tempo final) da rodada, ou None se o meta não os traz (ou traz o que uma rodada não aceita)."""
    try:
        dt, tfim = float(meta["dt_gecko"]), float(meta["tfim"])
    except (KeyError, TypeError, ValueError):
        return None
    return (dt, tfim) if 1e-9 <= dt <= 1e-2 and dt < tfim <= 10.0 else None


def circuito_da_gravacao(d, meta):
    """O arquivo que o Gecko abre: uma cópia do .ipes da pasta d, com o Δt e o tempo final da rodada (o .ipes é gravado
    antes de ela começar, com os da rodada anterior). Um circuito que usa um arquivo de dados externo abre da própria
    pasta, como está: o Gecko procura os dados a partir dela (tempos_da_rodada)."""
    achados = [x for x in sorted(d.glob("*.ipes")) if dentro_de(x, d) is not None and x.is_file()]
    arq = next((x for x in achados if x.stem == str(meta.get("rotulo"))), achados[0] if len(achados) == 1 else None)
    if arq is None:
        raise ErroMotor(lingua.tr("gravacao.sem_ipes", pasta=d.name))
    try:
        b = arq.read_bytes()
        gz = b[:2] == b"\x1f\x8b"
        t = (descomprime(b) if gz else b).decode("latin-1")   # latin-1: ida e volta byte a byte
        tempos = tempos_do_meta(meta)
        if tempos and not ("<GeckoFile>" in t and re.search(r"\nisExternal 1\b", t)):
            for chave, v in zip(("dt", "tDURATION"), tempos):
                t = re.sub(rf"\n{chave} [^\n]*", lambda _, l=f"\n{chave} {v!r}": l, t, count=1)
            arq = ESTADO.with_name("da_gravacao.ipes")
            arq.parent.mkdir(parents=True, exist_ok=True)
            arq.write_bytes(gzip.compress(t.encode("latin-1")) if gz else t.encode("latin-1"))
        r = monta(arq)
    except Exception as e:                               # um gzip cortado, um arquivo que não é um circuito: não vai ao Gecko
        raise ErroMotor(lingua.tr("gravacao.ipes_ilegivel", pasta=d.name)) from e
    if not any(fl["elementos"] for fl in r["folhas"].values()):   # (toda rodada mede alguma coisa: vazio, não é o dela)
        raise ErroMotor(lingua.tr("gravacao.ipes_ilegivel", pasta=d.name))
    return arq, r


def controle_da_gravacao(d, meta):
    """O controle da rodada, e as outras formas de escrever o mesmo controle.py (a quebra de linha). Ligado, os arquivos dele
    estão na pasta d; falta algum (ou não dá para ler), recusa. Desligado, o código não rodou e não foi gravado: vem o
    padrão, com o que valeu na rodada mesmo assim: os acionamentos e os controles ao vivo."""
    if not meta.get("controle"):
        lista = lambda x: x if isinstance(x, list) else []
        acs = [dict(q, t=q.get("t_pedido", q.get("t"))) for q in lista(meta.get("acionamentos")) if isinstance(q, dict)]
        vivos = (meta.get("vivos") or {}).get("controles") if isinstance(meta.get("vivos"), dict) else None
        if vivos is None:                                # uma captura ou um trecho do Run: o cabeçalho do vivos.jsonl
            try:
                with open(d / VIVOS_ARQ, encoding="utf-8") as f:
                    vivos = json.loads(f.readline(1 << 20)).get("controles")
            except (OSError, ValueError, AttributeError):
                pass
        # as peças do desenho (a chave, o botão, o potenciômetro inteiro) valem sozinhas em toda rodada: não vão para a tabela
        sozinha = lambda q: (q.get("elemento") and not q.get("pot")) or (q.get("pot") and q.get("tipo") == "botao"
                                                                        and (q.get("min"), q.get("max"), q.get("passo")) == (0.0, 100.0, POT_PASSO))
        return limpa_controle(dict(controle_padrao(), acionamentos=acs,
                                   vivos=[q for q in lista(vivos) if isinstance(q, dict) and not sozinha(q)])), []
    faltam, cj, cru = [], None, None
    try:
        cj = json.loads((d / "controle.json").read_bytes().decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        pass
    if not isinstance(cj, dict):
        faltam.append("controle.json")
    try:
        cru = (d / "controle.py").read_bytes().decode("utf-8")
    except (OSError, ValueError):
        faltam.append("controle.py")
    if not faltam:
        # a rodada o grava com write_text: no Windows, cada fim de linha ganha um "\r". Aqui ele volta como era
        limpo = cru.replace("\r\n", "\n")
        cod, outro = (limpo, cru) if os.name == "nt" else (cru, limpo)
        motivo = passa_do_limite({**cj, "codigo": cod})      # como no abrir (#520): o motivo certo, antes de a limpeza deixar código de fora
        if motivo:
            raise ErroMotor(lingua.tr("gravacao.controle_limite", pasta=d.name, motivo=motivo), codigo="controle_limite")
        c = enxuga_controladores(limpa_controle({**cj, "codigo": cod}))
        # o que a limpeza recusou (um arquivo mexido à mão, grande demais): abrir sem ele seria abrir pela metade
        c_antes = cj.get("c") if isinstance(cj.get("c"), dict) else {}
        for antes, depois in ((cj.get("arquivos"), c.get("arquivos")), (c_antes.get("arquivos"), (c.get("c") or {}).get("arquivos"))):
            faltam += [str(k) for k, v in (antes if isinstance(antes, dict) else {}).items() if (depois or {}).get(k) != v]
        if c["codigo"] != cod:
            faltam.append("controle.py")
    if faltam:
        raise ErroMotor(lingua.tr("gravacao.sem_controle", pasta=d.name, lista=", ".join(faltam)))
    return c, ([] if outro == cod else [dict(c, codigo=outro)])


def aparencia_da_gravacao(r, meta):
    """As cores dos canais como a rodada as gravou, e para onde ia cada sinal. As gravações de antes de 26/12/2026 só têm a
    cor de cada canal e a lista dos gravados: a cor que não é a padrão conta como escolhida, e o componente sem sinal gravado,
    como fora do scope (as pontas de prova não estavam na gravação)."""
    sinais = [q for q in meta.get("sinais") or [] if isinstance(q, dict)] if isinstance(meta.get("sinais"), list) else []
    if isinstance(meta.get("aparencia"), dict):
        ap = limpa_aparencia(meta["aparencia"])
    else:
        ap, gravados = limpa_aparencia({}), {elemento_do_sinal(str(q.get("elemento"))) for q in sinais}
        uid = {(e["nome"] if fid == "0" else f"{fl['nome']}#{e['nome']}"): e["uid"] for fid, fl in r["folhas"].items() for e in fl["elementos"]}
        fora = {elemento_do_sinal(el) for el, _ in sinais_da_rodada(r, ap=ap)} - gravados
        if gravados:
            ap = limpa_aparencia({"fora_scope": [uid[x] for x in fora if x in uid]})
    padrao, cores = cores_efetivas(r, ap), meta.get("cores")
    outras = {k: v for k, v in (cores if isinstance(cores, dict) else {}).items() if padrao.get(k) != v}
    return limpa_aparencia(dict(ap, cores={**ap["cores"], **outras}))


def nome_da_gravacao(d, meta):
    """O nome que o circuito aberto da gravação ganha até ser salvo: o do circuito de origem e a data da rodada."""
    modelo = str(meta.get("modelo") or "")
    base = Path(modelo).stem if modelo.endswith(".ipes") else str(meta.get("rotulo") or "")
    data = re.match(r"\d{4}-\d\d-\d\d_\d{6}", d.name)
    return "_".join(x for x in (re.sub(r"[^A-Za-z0-9_\-]+", "_", base)[:40].strip("_") or "circuito", data and data.group(0)) if x)


def abre_gravacao(rel, modo=""):
    """Abre o circuito de uma gravação como um circuito novo. modo: como no /editor/abrir, "" (com mudanças não salvas,
    pergunta: ErroConflito), "descartar" ou "salvar"."""
    if modo not in ("", "descartar", "salvar"):
        raise ErroMotor(lingua.tr("gravacao.modo"))
    npz, meta = le_gravacao(rel)
    d = npz.parent
    arq, lido = circuito_da_gravacao(d, meta)
    c, outras = controle_da_gravacao(d, meta)
    ap = aparencia_da_gravacao(lido, meta)
    if modo == "salvar":
        salva_aberto()
    elif modo == "" and not editor.get("fechado"):
        sit = situacao_gecko()
        if sit["pendente"]:
            raise ErroConflito(lingua.tr("editor.conflito_abrir", nome=nome_aberto(), itens=lista_itens(sit["itens"])),
                               conflito=True, mesmo=False, aberto=editor.get("aberto"), salvavel=aberto_salvavel(), itens=sit["itens"])
    abre(arq)
    marca_aberto(None)                                   # sem arquivo, como o Novo: nada do circuito de origem é tocado
    editor["novo_desde"] = time.time()
    marca_fechado(False)
    claude_esquece("(sem arquivo)")                      # i18n-ok (a chave da conversa)
    esquece_vistas("")
    anota_da_gravacao(meta, c, outras)                   # (antes: o controle de trabalho nunca fica com o de fora sem anotar)
    troca_controle(c)
    grava_aparencia(ap)
    esquece(tudo=True)                                   # outro circuito: o desfazer recomeça
    r = estado()
    marca_base()
    tempos = tempos_do_meta(meta)
    try:
        n_vivos = len(movimentos_da_rodada(str(npz), tempos[0])) if tempos else 0
    except ErroMotor:                                    # ninguém mexeu (não há o arquivo), ou ele não se lê
        n_vivos = 0
    passo = meta.get("dt")                               # o intervalo da gravação, com as mesmas amostras ao rodar de novo
    amostras = math.ceil(tempos[1] / passo - 1e-6) if tempos and isinstance(passo, (int, float)) and passo >= tempos[0] else None
    r["gravacao"] = {"arq": relativo(npz), "pasta": d.name, "nome": nome_da_gravacao(d, meta), "controle": bool(meta.get("controle")),
                     "origem": str(meta.get("origem") or ""), "vivos_n": n_vivos,
                     **({"dt": tempos[0], "tfim": tempos[1]} if tempos else {}), **({"amostra": passo, "amostras": amostras} if amostras else {})}
    editor["gravacao"] = r["gravacao"]                   # até ter um arquivo: a página aberta de novo o acha com o nome e os tempos dele
    return r


def anota_da_gravacao(meta, c, outras):
    """O código de outra pessoa continua pedindo a confirmação (confere_de_fora): a digital segue o conteúdo, e a gravação de
    uma rodada feita no circuito compartilhado traz o mesmo código. outras: o mesmo código com a outra quebra de linha (uma
    pasta que veio de outro sistema), cuja digital pode ser a que está anotada."""
    if globals().get("COMP") is None or not tem_codigo(c):
        return
    anota_se_de_fora(RAIZ / str(meta.get("modelo") or "-"), c)
    d = digital_controle(c)
    for dono in (COMP.de_fora(digital_controle(x)) for x in outras):
        if dono is not None and COMP.de_fora(d) is None:
            COMP.anota_de_fora(d, dono)


BLOCO_PAR = {"blocksizex": "blockSizeX", "blocksizey": "blockSizeY"}


def normaliza(op, a):
    """O tamanho do bloco pelo painel de parâmetros vem com o nome do Gecko (BlockSizeX): é o mesmo pedido que blockSizeX, e
    a conferência dos bornes e o reabrir (que recalcula as posições) valem para os dois."""
    if op == "SETP" and len(a) > 1 and str(a[1]).lower() in BLOCO_PAR:
        a[1] = BLOCO_PAR[str(a[1]).lower()]
    return a


def comando(op, a):
    """Um pedido de edição, com os argumentos conferidos, no protocolo do motor."""
    num = lambda v: repr(float(v))
    inteiro = lambda v: str(int(v))
    nome = lambda v: v if NOME.match(str(v)) else (_ for _ in ()).throw(ErroMotor(lingua.tr("editor.nome_invalido", nome=repr(v))))
    rot = lambda v: v if ROTULO.match(str(v)) else (_ for _ in ()).throw(ErroMotor(lingua.tr("editor.rotulo_invalido", rotulo=repr(v))))
    # o nome do parâmetro como o Gecko o dá (PARAMS): alguns têm parênteses, como a temperatura inicial da Cth, Temp(0)
    par = lambda v: v if re.match(r"^[A-Za-z0-9_.()\-]+\Z", str(v)) else (_ for _ in ()).throw(ErroMotor(lingua.tr("editor.nome_invalido", nome=repr(v))))
    if op == "CREATE":
        if not re.match(r"^[A-Za-z0-9_ .\->]+\Z", str(a[3])):
            raise ErroMotor(lingua.tr("editor.tipo_invalido", tipo=repr(a[3])))
        return f"CREATE {nome(a[0])} {inteiro(a[1])} {inteiro(a[2])} {a[3]}"
    formas = {"DELETE": (nome,), "ROTATE": (nome,), "MOVE": (nome, inteiro, inteiro), "RENAME": (nome, nome),
              "SETP": (nome, par, num), "SETG": (nome, num), "INNODE": (nome, inteiro, rot), "OUTNODE": (nome, inteiro, rot)}
    if op not in formas or len(a) != len(formas[op]):
        raise ErroMotor(lingua.tr("editor.pedido_desconhecido", op=op, args=a))
    return " ".join([op] + [f(v) for f, v in zip(formas[op], a)])


# ---------------------------------------------------------------- terminal de subcircuito (o borne do bloco)
# Regras do Gecko (TerminalToWrap, SubcircuitBlock): o terminal arrastado na folha de dentro encosta na borda mais próxima
# (as diagonais da folha dividem os quatro lados) e essa borda é o lado do borne no bloco; a posição no lado é proporcional
# (⌊blockSizeY · y / worksheetSizeY⌋ à esquerda e à direita, ⌊blockSizeX · x / worksheetSizeX⌋ em cima e embaixo). Dois
# terminais na mesma posição dão dois bornes no mesmo ponto (o aviso do Gecko para isso está desligado no código dele):
# aqui o terminal vai para a posição livre mais perto, na mesma borda. Pela interface remota, o Gecko só encosta ao mover
# (criar deixa o terminal onde está, com o lado padrão, esquerda) e ignora um passo com dx == dy (moveComponent).
TIPOS_TERMINAL = {"CIRCUIT_TERMINAL", "CONTROL_TERMINAL", "THERM_TERMINAL", "RELUCTANCE_TERMINAL"}   # (os quatro: AbstractCircuitTerminal ou o de controle)
LADO_NOME = {0: "editor.lado_cima", 1: "editor.lado_esquerda", 2: "editor.lado_direita", 3: "editor.lado_embaixo"}   # lingua.tr(…)
LADO_ID = "cedb"                                       # o lado como a página o conhece (ipes.py: t["lado"], o LADO_TXT do simu.js)


def borda_gecko(x, y, sx, sy):
    """(x, y, lado) onde o Gecko põe o terminal levado até (x, y) — TerminalToWrap.reCalculateLocation."""
    x, y = min(x, sx - 1), min(y, sy - 1)
    if y > x * 1.0 * sy / sx:
        return (1, y, 1) if y < sy - x * 1.0 * sy / sx else (x, sy - 1, 3)
    return (x, 2, 0) if y < sy - x * 1.0 * sy / sx else (sx - 1, y, 2)


def borne_relativo(lado, x, y, bx, by, sx, sy):
    """O borne no bloco (relativo ao bloco) de um terminal em (x, y) — SubcircuitBlock.recalculateTerminalPositions."""
    if lado in (0, 3):
        return (int(bx * 1.0 * x / sx), -1 if lado == 0 else by)
    return (-1 if lado == 1 else bx, int(by * 1.0 * y / sy))


def sm_da_folha(r, prefixo):
    """(bloco, folha) do subcircuito chamado prefixo (o nome antes do # nos pedidos)."""
    fids = [k for k, f in r["folhas"].items() if k != "0" and f["nome"] == prefixo]
    if len(fids) != 1:
        raise ErroMotor(lingua.tr("biblioteca.nao_achei_sub", nome=prefixo) if not fids else
                        lingua.tr("editor.subs_mesmo_nome", n=len(fids), nome=prefixo))
    bloco = next((e for f in r["folhas"].values() for e in f["elementos"] if e["tipo"] == "SUBCIRCUIT" and e["uid"] == fids[0]), None)
    if bloco is None or "tamanho" not in r["folhas"][fids[0]]:
        raise ErroMotor(lingua.tr("editor.nao_achei_bloco_sub", nome=prefixo))
    return bloco, r["folhas"][fids[0]]


def plano_terminal(op, a, r):
    """CREATE de terminal num subcircuito, ou MOVE de um: onde ele fica (na borda, num borne livre). None se não é o caso;
    ErroMotor (antes de mexer em nada) se não há borne livre naquele lado."""
    if op not in ("CREATE", "MOVE") or "#" not in str(a[0]):
        return None
    if op == "CREATE" and str(a[3]) not in TIPOS_TERMINAL:
        return None
    prefixo, nome = str(a[0]).rsplit("#", 1)
    bloco, folha = sm_da_folha(r, prefixo)
    if op == "MOVE" and not any(e["nome"] == nome and e["tipo"] == "TERM" for e in folha["elementos"]):
        return None
    (sx, sy), (bx, by) = folha["tamanho"], bloco["tamanho"]
    x, y = max(0, min(int(a[1]), sx - 1)), max(0, min(int(a[2]), sy - 1))
    px, py, lado = borda_gecko(x, y, sx, sy)
    ocupados = {(t["x"] - bloco["x"], t["y"] - bloco["y"]) for t in bloco["terminais"] if t.get("interno") != nome}
    # pontos da mesma borda que o Gecko mantém nela (encostar de novo não muda), do mais perto ao mais longe do pedido
    if lado in (1, 2):
        linha = [(px, v) for v in sorted(range(sy), key=lambda v: (abs(v - py), v))]
    else:
        linha = [(v, py) for v in sorted(range(sx), key=lambda v: (abs(v - px), v))]
    linha = [p for p in linha if borda_gecko(p[0], p[1], sx, sy) == (p[0], p[1], lado)]
    for p in linha:
        if borne_relativo(lado, p[0], p[1], bx, by, sx, sy) not in ocupados:
            vizinhos = sorted((q for q in linha if q != p), key=lambda q: abs(q[0] - p[0]) + abs(q[1] - p[1]))[:4]
            return dict(nome=str(a[0]), curto=nome, sm=prefixo, ponto=p, lado=lado, pedido=[int(a[1]), int(a[2])], vizinhos=vizinhos,
                        borne=borne_relativo(lado, p[0], p[1], bx, by, sx, sy), deslizou=p != (px, py), criado=op == "CREATE")
    n = by if lado in (1, 2) else bx
    raise ErroMotor(lingua.tr("editor.sem_borne_livre", bloco=prefixo, lado=lingua.tr(LADO_NOME[lado]), n=n))


def poe_terminal(p):
    """Leva o terminal ao ponto do plano. O Gecko decide o lado pelo ponto; um passo com dx == dy ele ignora, e o terminal
    recém-criado já está no ponto mas com o lado padrão (esquerda): nesses casos ele passa antes por um vizinho da borda."""
    nome, (tx, ty) = p["nome"], p["ponto"]
    pos = lambda: tuple(int(v) for v in MOTOR.cmd(f"POS {nome}").split())
    cx, cy = pos()
    if (cx, cy) == (tx, ty) and not (p["criado"] and p["lado"] != 1):
        return
    if (cx, cy) != (tx, ty) and tx - cx != ty - cy:
        MOTOR.cmd(f"MOVE {nome} {tx} {ty}")
        if pos() == (tx, ty):
            return
    for vx, vy in p["vizinhos"]:
        cx, cy = pos()
        if vx - cx == vy - cy:
            continue
        MOTOR.cmd(f"MOVE {nome} {vx} {vy}")
        MOTOR.cmd(f"MOVE {nome} {tx} {ty}")
        if pos() == (tx, ty):
            return
    raise ErroMotor(lingua.tr("editor.gecko_nao_levou", nome=nome, x=tx, y=ty))


def confere_terminal(r, p):
    """O borne ficou onde o plano disse? (o Gecko é quem decide; o desenho vem do que ele salvou)"""
    bloco, _ = sm_da_folha(r, p["sm"])
    t = next((t for t in bloco["terminais"] if t.get("interno") == p["curto"]), None)
    feito = t is not None and (t["x"] - bloco["x"], t["y"] - bloco["y"]) == tuple(p["borne"])
    return dict(nome=p["curto"], lado=lingua.tr(LADO_NOME[p["lado"]]), lado_id=LADO_ID[p["lado"]], ponto=list(p["ponto"]),
                pedido=p["pedido"], deslizou=p["deslizou"], ok=feito,
                **({} if feito else {"aviso": p.get("falhou") or lingua.tr("editor.borne_fora", nome=p['curto'], bloco=p['sm'])}))


def confere_tamanho(r, nome, par, valor, tam=None):
    """Mudar o tamanho do bloco não pode juntar dois bornes no mesmo ponto (a posição é proporcional ao tamanho).
    tam: o tamanho de partida (num lote, o que os pedidos de antes no mesmo bloco deixaram). Devolve o tamanho novo."""
    folha_pai = "0"
    if "#" in nome:
        prefixo, nome = nome.rsplit("#", 1)
        folha_pai = sm_da_folha(r, prefixo)[0]["uid"]
    bloco = next((e for e in r["folhas"].get(folha_pai, {"elementos": []})["elementos"] if e["nome"] == nome and e["tipo"] == "SUBCIRCUIT"), None)
    if bloco is None or bloco["uid"] not in r["folhas"]:
        return tam
    folha = r["folhas"][bloco["uid"]]
    (sx, sy), (bx, by) = folha["tamanho"], (tam or bloco["tamanho"])

    def pares(bx, by):                                  # pares de terminais que caem no mesmo borne
        onde = {}
        for t in folha["elementos"]:
            if t["tipo"] == "TERM":
                onde.setdefault(borne_relativo(int(t["par"].get("terminalLocation", 1)), t["x"], t["y"], bx, by, sx, sy), []).append(t["nome"])
        return {(a, b) for v in onde.values() for a in v for b in v if a < b}
    novos = pares(*((valor, by) if par == "blockSizeX" else (bx, valor))) - pares(bx, by)   # os que já estavam juntos não impedem
    if novos:
        juntos = "; ".join(lingua.tr("editor.lista_e", antes=a_, ultimo=b_) for a_, b_ in sorted(novos))
        raise ErroMotor(lingua.tr("editor.bornes_juntos_largura" if par == "blockSizeX" else "editor.bornes_juntos_altura",
                                  valor=valor, pares=juntos))
    return [valor, by] if par == "blockSizeX" else [bx, valor]


def talvez_terminal(op, a):
    """Pode ser um terminal de subcircuito? (para não ler o estado do Gecko à toa a cada componente movido num SM)"""
    if op == "CREATE":
        return str(a[3]) in TIPOS_TERMINAL
    ult = editor.get("ultimo")
    if not ult:
        return True
    prefixo, nome = str(a[0]).rsplit("#", 1)
    tipos = {e["tipo"] for k, f in ult["folhas"].items() if k != "0" and f["nome"] == prefixo for e in f["elementos"] if e["nome"] == nome}
    return not tipos or "TERM" in tipos


# Os padrões de um bloco de controle criado agora (v0.3.1): os do Gecko dão um PI de ganho negativo (r0 = a1 = −1), uma
# histerese de largura negativa (h = −1), um integrador preso em ±1, PT1 e PT2 de 1 s e uma Sliding DFT de 10 µs a 500 Hz.
# Valem para todo CREATE (a paleta, os scripts e a API, no mesmo passo do desfazer); um circuito aberto, uma cópia colada e
# um subcircuito da biblioteca ficam com os valores que têm. O LIMIT fica em ±1, o do Gecko.
PADROES_CONTROLE = {"PI": (("r0", 1.0), ("a1", 100.0)),          # Kp = 1, Ki = 100 1/s
                    "HYS": (("h", 0.5),),                         # meia largura 0,5 (a saída é ±1)
                    "INT": (("min", -1e9), ("max", 1e9)),         # praticamente sem limite
                    "PT1": (("T", 1e-3),), "PT2": (("T", 1e-3),),
                    "SDFT": (("T", 0.02), ("F1", 50.0))}          # janela de 20 ms (um ciclo de 50 Hz), em 50 Hz


def executa(op, a, r=None):
    """Um pedido de edição no motor, com as regras do terminal de subcircuito e do tamanho do bloco. Devolve o plano do
    terminal (ou None). r: o estado de agora (para o plano; lido do Gecko se não vier)."""
    a = normaliza(op, a)
    linha = comando(op, a)
    plano = None
    if op in ("CREATE", "MOVE") and "#" in str(a[0]) and talvez_terminal(op, a):
        plano = plano_terminal(op, a, r or estado())
    if op == "SETP" and str(a[1]) in ("blockSizeX", "blockSizeY"):
        if not (float(a[2]).is_integer() and 2 <= float(a[2]) <= 40):
            raise ErroMotor(lingua.tr("editor.tamanho_bloco"))
        confere_tamanho(r or estado(), str(a[0]), str(a[1]), int(float(a[2])))
    if plano and op == "CREATE":
        linha = comando(op, [a[0], plano["ponto"][0], plano["ponto"][1], a[3]])
    if not (plano and op == "MOVE"):
        MOTOR.cmd(linha)
    if op == "CREATE":                               # o bloco de controle novo nasce com valores que funcionam
        for p, v in PADROES_CONTROLE.get(str(a[3]), ()):
            MOTOR.cmd(comando("SETP", [a[0], p, v]))
    if plano:
        try:                                         # depois de mexer, não levanta erro: o desfazer fica com o passo
            poe_terminal(plano)
        except ErroMotor as e:
            plano["falhou"] = str(e)
    if op == "SETP" and str(a[1]) in ("blockSizeX", "blockSizeY"):
        # o Gecko só reposiciona os bornes de baixo e da direita ao mudar o tamanho; reabrir recalcula todos (como ao abrir
        # o arquivo), e o desenho e a simulação ficam iguais
        arq = ESTADO.with_name("bloco.ipes")
        MOTOR.cmd(f"SAVEAS {arq}")
        abre(arq)
    return plano



# ---------------------------------------------------------------- Claude do MaiSim (login; o "pedir ao Claude" vem depois)
# O MaiSim usa o CLI oficial (`claude`), sem modificação, com uma pasta de configuração só dele (CLAUDE_CONFIG_DIR =
# ~/.claude-maisim, fora do repositório: uma busca ou um zip da pasta da tese não levam a credencial): o login do MaiSim não
# mexe no ~/.claude do usuário. O login é o do próprio CLI (`claude auth
# login`, que imprime o link e lê o código colado pela entrada padrão, e ao mesmo tempo espera o retorno automático num
# localhost): a autenticação acontece na página da Anthropic; o servidor só mostra os links e, se o retorno automático não
# chegar, repassa ao CLI o código que o usuário colar. O servidor nunca lê nem guarda a credencial (quem grava
# .claude-maisim/.credentials.json é o CLI). O processo filho recebe um ambiente limpo (lista branca): variáveis de uma sessão
# do Claude Code (ANTHROPIC_BASE_URL, CLAUDE_CODE_*…) ou uma ANTHROPIC_API_KEY não vazam para ele. Conferido com o CLI 2.1.273.
# As IAs do MaiSim (ia/, etapa 2 do hub de IA): cada uma é uma peça com o seu comando, a sua pasta de configuração e a
# leitura da saída dela; o resto (a pasta de trabalho, o registro da conversa, os contextos) é igual para todas.
IAS = ias_maisim.registro()                                     # o Claude; na instância de teste (MAISIM_IA_TESTE=1), também o Eco
CLAUDE = IAS["claude"]
for _a in IAS.values():                                      # o que cada peça põe em dia ao subir (em segundo plano)
    with lingua.com(lingua.ultima()):                 # na partida não há pedido: a última língua vista
        lingua.thread(_a.ao_iniciar).start()
CLAUDE_DIR = CLAUDE.pasta                                   # MAISIM_CLAUDE_DIR / MAISIM_CLAUDE_BIN: testes; o caminho do `claude` é
                                                            # CLAUDE.bin (procurado de novo enquanto não existe: instalado depois)
CLAUDE_URL_AUTO = ESTADO.with_name("claude_url_auto.txt")   # o claude_navegador.sh grava aqui a URL de retorno automático
claude_login = {}                                            # o login em andamento (um por vez): proc, andamento, urls, erro…
trava_claude = threading.Lock()
ESC = re.compile(r"\x1b\]8;;[^\x07]*\x07|\x1b\[[0-9;?]*[A-Za-z]")   # hiperlink OSC 8 e cores ANSI


def ambiente_claude(**extra):
    """O ambiente do `claude` filho, por lista branca, com a pasta de configuração do MaiSim (ia/claude.py)."""
    return CLAUDE.ambiente(**extra)


def claude_estado():
    """O login do Claude do MaiSim (`claude auth status --json` na pasta do MaiSim) e o login em andamento, se houver."""
    out = {"pasta": str(CLAUDE_DIR).replace(str(Path.home()), "~", 1), "instalado": CLAUDE.instalado(), "logado": False,
           "sistema": SISTEMA, "pode_instalar": CLAUDE.comando_instala() is not None, "online": ias_maisim.base.ONLINE}
    if out["instalado"] and pedido_rodando() and estado_cache["v"]:    # um pedido rodando: o estado guardado (sem outro `claude`)
        out.update(estado_cache["v"])
    elif out["instalado"]:
        CLAUDE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            with trava_cli:
                r = subprocess.run(CLAUDE.comando_estado(), env=ambiente_claude(), capture_output=True,
                                   text=True, timeout=30, stdin=subprocess.DEVNULL)
            out.update(CLAUDE.le_estado(json.loads(r.stdout or "{}")))
            estado_cache["v"] = {k: out.get(k) for k in ("logado", "metodo", "email", "plano", "organizacao")}
        except (subprocess.TimeoutExpired, ValueError, OSError) as e:
            out["erro"] = f"claude auth status: {e}"
    with trava_claude:
        if claude_login:
            out["login"] = {k: claude_login.get(k) for k in ("andamento", "url_auto", "url_manual", "erro", "mensagem", "desde")}
    if claude_instala:                                   # a instalação pelo botão (a janela reaberta no meio dela a mostra)
        out["instalacao"] = claude_instala_estado()
    return out


def _le_login(proc):
    """Lê a saída do `claude auth login` (sem quebra de linha no "Paste code here if prompted > "): tira a URL manual e,
    no fim, o resultado. Só guarda a URL e as linhas de erro (o código colado não passa por aqui: o CLI não o ecoa)."""
    texto = ""
    while True:
        bloco = proc.stdout.read1(4096)
        if not bloco:
            break
        texto = (texto + bloco.decode(errors="replace"))[-20000:]
        limpo = ESC.sub("", texto)
        m = ias_maisim.claude.URL_MANUAL.search(limpo)
        with trava_claude:
            if m and claude_login.get("proc") is proc:
                claude_login["url_manual"] = m.group(1)
    proc.wait()
    limpo = ESC.sub("", texto).replace("Paste code here if prompted > ", "\n")   # o resultado vem colado no prompt
    with trava_claude:
        if claude_login.get("proc") is not proc:
            return
        claude_login.update(andamento=False, proc=None)
        if proc.returncode == 0 and "Login successful" in limpo:
            claude_login.update(mensagem=lingua.tr("login.feito"), erro=None)
        elif not claude_login.get("erro"):
            linhas = [x.strip() for x in limpo.splitlines() if re.search(r"(?i)error|failed|invalid|expired", x)]
            claude_login["erro"] = (linhas[-1] if linhas else lingua.tr("login.terminou", saida=proc.returncode))[:300]


def claude_login_inicia():
    """Começa o `claude auth login` (um por vez) e espera os links aparecerem."""
    with trava_claude:
        p = claude_login.get("proc")
        if p is not None and p.poll() is None:
            em_andamento = True
        else:
            em_andamento = False
            if not CLAUDE.instalado():
                raise ErroMotor(lingua.tr("login.claude_nao_instalado"))
            CLAUDE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
            CLAUDE_URL_AUTO.unlink(missing_ok=True)
            # no Linux (e no WSL) o "navegador" é o claude_navegador.sh, que só guarda a URL para a tela; no Windows o
            # navegador é o da própria pessoa, neste computador: o claude o abre sozinho e o retorno em localhost chega (um
            # .sh nem rodaria lá) — a tela fica com o link manual
            nav = {} if processos.WIN else dict(BROWSER=str(AQUI / "claude_navegador.sh"), MAISIM_CLAUDE_URL_ARQ=str(CLAUDE_URL_AUTO))
            proc = subprocess.Popen([*CLAUDE.argv0(), "auth", "login", "--claudeai"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, cwd=str(CLAUDE_DIR), **processos.GRUPO, env=ambiente_claude(**nav))
            claude_login.clear()
            claude_login.update(proc=proc, andamento=True, desde=time.time(), url_auto=None, url_manual=None, erro=None, mensagem=None)
            lingua.thread(_le_login, proc).start()
            # sem prazo (pedido do Marcelo): o login espera a autorização o tempo que for, até ela chegar ou o cancelar
    if not em_andamento:
        for _ in range(200):                             # até 20 s pelos dois links (o automático vem logo depois do manual)
            with trava_claude:
                if claude_login.get("url_manual") and (CLAUDE_URL_AUTO.exists() or processos.WIN) or not claude_login.get("andamento"):
                    break
            time.sleep(0.1)
    with trava_claude:
        if CLAUDE_URL_AUTO.exists() and claude_login.get("andamento") and not claude_login.get("url_auto"):
            u = CLAUDE_URL_AUTO.read_text().strip()
            # no MaiSim online, o retorno automático cairia no localhost do computador da pessoa, não nesta máquina: só o
            # link manual (a página da Anthropic mostra o código, e a pessoa o cola aqui)
            claude_login["url_auto"] = u if u.startswith("https://") and not ias_maisim.base.ONLINE else None
    return claude_estado()


def claude_login_codigo(codigo):
    """O código que a página da Anthropic mostrou (forma xxxx#yyyy), repassado ao `claude auth login`."""
    codigo = re.sub(r"\s+", "", str(codigo))
    if not re.fullmatch(r"[A-Za-z0-9_.~\-]+#[A-Za-z0-9_.~\-]+", codigo) or len(codigo) > 2000:
        raise ErroMotor(lingua.tr("login.codigo_forma"))
    with trava_claude:
        p = claude_login.get("proc")
        if p is None or p.poll() is not None:
            raise ErroMotor(lingua.tr("login.sem_andamento"))
        p.stdin.write((codigo + "\n").encode())
        p.stdin.flush()
    for _ in range(300):                                 # a troca do código leva uns segundos
        if p.poll() is not None:
            break
        time.sleep(0.1)
    time.sleep(0.3)                                      # o leitor fecha o resultado
    return claude_estado()


def claude_login_cancela(proc=None, motivo=None):
    motivo = motivo or lingua.tr("login.cancelado")
    with trava_claude:
        p = claude_login.get("proc")
        if p is None or (proc is not None and p is not proc):
            return
        claude_login.update(proc=None, andamento=False, erro=motivo)
    try:
        processos.encerra(p.pid)
    except OSError:
        pass
    CLAUDE_URL_AUTO.unlink(missing_ok=True)


def claude_sai():
    claude_login_cancela()
    try:
        r = subprocess.run([*CLAUDE.argv0(), "auth", "logout"], env=ambiente_claude(), capture_output=True, text=True, timeout=30,
                           stdin=subprocess.DEVNULL)
    except (subprocess.SubprocessError, OSError) as e:
        raise ErroMotor(f"claude auth logout: {e}")
    with trava_claude:
        claude_login.clear()
    out = claude_estado()
    if out["logado"]:
        raise ErroMotor(lingua.tr("login.logout_falhou", saida=(r.stdout + r.stderr).strip()[-200:]))
    return out


# ---------------------------------------------------------------- instalar o Claude Code pela janela das contas (Windows)
# No Windows, quem baixa o MaiSim em geral não tem o Claude Code: o botão Instalar roda o instalador oficial da Anthropic
# (PowerShell: `irm https://claude.ai/install.ps1 | iex`; sem administrador: o claude.exe vai para %USERPROFILE%\.local\bin,
# que ia/__init__.py procura pelo caminho — o PATH do MaiSim aberto não o tem), em segundo plano, sem janela, a saída num
# registro no cache (a tela mostra o fim dele). Um por vez, com prazo; no fim, procura o claude de novo (sem reiniciar) e a
# janela oferece o "Entrar". Fora do Windows não há botão (a tela mostra o comando do Linux/macOS), a não ser nos testes:
# MAISIM_INSTALA_CLAUDE_CMD troca o instalador por outro comando (um de mentira), em qualquer sistema. O comando é da peça
# de cada IA (ia/: comando_instala; o do Claude em ia/claude.py): a IA que roda pelo Claude Code usa o mesmo instalador.
SISTEMA = "windows" if processos.WIN else "mac" if sys.platform == "darwin" else "linux"
CLAUDE_INSTALA_LOG = ESTADO.with_name("claude_instala.log")
CLAUDE_INSTALA_PRAZO = 15 * 60                    # s: baixar ~100 MB numa rede lenta cabe; travado, para
claude_instala = {}                               # a instalação em andamento ou a última: proc, andamento, desde, fim, codigo, ok, erro_t
trava_instala = threading.Lock()


def claude_instala_para():
    """O servidor saindo (fechar o MaiSim, reiniciar): o instalador em andamento cai junto — senão ele seguiria sozinho,
    e o servidor seguinte, sem saber dele, poderia abrir um segundo instalador no mesmo destino."""
    proc = claude_instala.get("proc")
    if proc is not None and proc.poll() is None:
        processos.encerra(proc.pid, forte=True)


def claude_instala_estado():
    """{pode, andamento, ok, erro, saida (o fim do registro), desde, fim}: o erro no idioma deste pedido."""
    with trava_instala:
        st = {k: claude_instala.get(k) for k in ("andamento", "ok", "desde", "fim", "codigo", "ia")}
        cod = claude_instala.get("erro_t")
    st["pode"] = (IAS.get(st.get("ia") or "claude") or CLAUDE).comando_instala() is not None
    st["erro"] = lingua.tr(f"instala.{cod[0]}", **cod[1]) if cod else None
    try:                                              # a saída: o PowerShell escreve na página de código do console
        b = CLAUDE_INSTALA_LOG.read_bytes()[-6000:] if claude_instala else b""
        try:
            txt = b.decode("utf-8")
        except UnicodeDecodeError:
            txt = b.decode("cp850" if processos.WIN else "latin-1", errors="replace")
        st["saida"] = "\n".join(x.rstrip() for x in ESC.sub("", txt).replace("\r\n", "\n").split("\n")[-40:]).strip()
    except OSError:
        st["saida"] = ""
    return st


def _acompanha_instala(proc, a=None):
    a = a or CLAUDE
    try:
        proc.wait(timeout=CLAUDE_INSTALA_PRAZO)
        erro = None if proc.returncode == 0 else ("falhou", {"codigo": proc.returncode})
    except subprocess.TimeoutExpired:
        processos.encerra(proc.pid, forte=True)
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            pass
        erro = ("prazo", {"min": max(1, CLAUDE_INSTALA_PRAZO // 60)})
    achou = a.instalado()                             # procura de novo: o claude.exe novo, fora do PATH deste processo
    for x in IAS.values():                            # e as outras IAs que usam a mesma ferramenta
        x.instalado()
    if erro is None and not achou:
        erro = ("nao_achou", {"pasta": str(Path(a.bin).parent), "programa": Path(a.bin).name})   # (claude, cursor-agent…)
    with trava_instala:
        if claude_instala.get("proc") is proc:
            claude_instala.update(proc=None, andamento=False, fim=time.time(), codigo=proc.returncode, ok=erro is None, erro_t=erro)
    print(f"instalação ({a.id}): saída {proc.returncode}, {'achado em ' + a.bin if achou else 'não achado'}", flush=True)  # i18n-ok (log)


def claude_instala_inicia(ia="claude"):
    """Começa o instalador da ferramenta de uma IA (um por vez; já instalada, nada a fazer) e devolve o estado da instalação."""
    a = IAS.get(str(ia or "claude"))
    if a is None:
        raise ErroMotor(lingua.tr("login.ia_desconhecida", ia=ia))
    with trava_instala:
        p = claude_instala.get("proc")
        if p is None or p.poll() is not None:
            cmd = a.comando_instala()
            if not cmd:
                raise ErroMotor(lingua.tr("instala.so_windows"))
            if a.instalado():
                raise ErroMotor(lingua.tr("instala.ja_instalado", caminho=a.bin))
            CLAUDE_INSTALA_LOG.parent.mkdir(parents=True, exist_ok=True)
            with open(CLAUDE_INSTALA_LOG, "wb") as log:  # o filho fica com a sua cópia do arquivo
                try:
                    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                            cwd=str(Path.home()), **processos.GRUPO)
                except OSError as e:
                    raise ErroMotor(lingua.tr("instala.nao_abriu", erro=str(e)))
            claude_instala.clear()
            claude_instala.update(proc=proc, andamento=True, desde=time.time(), fim=None, codigo=None, ok=None, erro_t=None, ia=a.id)
            lingua.thread(_acompanha_instala, proc, a).start()
    return claude_instala_estado()


# ---------------------------------------------------------------- as contas das outras IAs (etapa 3 do hub de IA)
# O login de uma IA que não é o Claude é da peça dela (ia/<nome>.py: estado, entrar, o código colado, cancelar, sair).
# O servidor só escolhe a peça e passa os erros para a tela. No modo da chave de API (ia/base.py, ComChave), o "código"
# é a chave colada: a peça a guarda num arquivo 0600 na pasta dela, e o estado só leva o começo e os 4 últimos caracteres
# (a chave nunca volta para a página nem vai para um registro).
def ia_com_login(ia):
    a = IAS.get(str(ia or ""))
    if a is None or not a.tem_login:
        raise ErroMotor(lingua.tr("login.ia_desconhecida", ia=ia))
    return a


def ia_logada(a):
    if a.tem_login and not a.estado().get("logado"):
        raise ErroMotor(lingua.tr("login.chave_antes" if a.modo_login == "chave" else "login.entre_antes", ia=a.nome))


def ia_conta(ia, acao, *args):
    a = ia_com_login(ia)
    if not hasattr(a, acao):
        acoes = {"entra": "login.acao_entra", "codigo": "login.acao_codigo", "cancela": "login.acao_cancela", "sai": "login.acao_sai"}
        raise ErroMotor(lingua.tr("login.acao_indisponivel", ia=a.nome,
                                  acao=lingua.tr(acoes[acao]) if acao in acoes else acao.replace('_', ' ')))
    try:
        return getattr(a, acao)(*args) if acao != "cancela" else (a.cancela(), a.estado())[1]
    except ValueError as e:
        raise ErroMotor(str(e))


# ---------------------------------------------------------------- Claude do MaiSim: uso da conta e "pedir ao Claude" (passo 3b)
# O usuário monta o circuito; o Claude do MaiSim cuida do controle (e propõe valores do circuito, no circuito.json). Cada
# conversa (uma por circuito, até "nova conversa") tem uma pasta própria, que é o cwd do `claude` (a retomada de uma sessão
# exige o mesmo cwd). A cada pedido o MaiSim reescreve nela o estado atual: controle.py, parametros.json, acionamentos.json,
# circuito.json (vazio), CONTEXTO.md (o circuito, as medidas, as atuações, Ts, Δt e tfim) e o GUIA_CONTROLE.md. Os anexos
# (PDF de artigo, foto) ficam em anexos/ e o Claude Code os lê direto.
# O `claude` roda restrito: --restricted (sem terminal nem internet; os arquivos ficam na pasta), só Read/Glob/Grep/Edit,
# Edit só nesses três arquivos, --permission-mode dontAsk + --permission-prompts none (o que pediria permissão é negado).
# No fim, o MaiSim lê os arquivos de volta, valida e testa a proposta (iniciar e 3 passo, sem simular) e a tela mostra a
# diferença: o usuário aplica ou descarta. A credencial continua só com o CLI (o servidor não a lê).
CLAUDE_CASA = ESTADO.with_name("claude")
CLAUDE_CONVERSAS = CLAUDE_CASA / "conversas"
CLAUDE_SESSOES = CLAUDE_CASA / "sessoes.json"
EDITAVEIS = ("controle.py", "controle.c", "parametros.json", "acionamentos.json", "controladores.json", "memoria.md", "circuito.json")
CONTEXTOS = contextos.pasta_padrao()               # os contextos salvos (contextos.py): dados do MaiSim, fora do repositório
CLAUDE_MEMORIA = CLAUDE_CASA / "memoria.md"      # a memória do MaiSim: vale em todas as conversas (o usuário edita; o Claude propõe)
ANEXO_TIPOS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".txt", ".md", ".csv"}
ANEXO_MAX = 25 * 1024 * 1024                      # por arquivo (um PDF de artigo cabe com folga)
ANEXOS_MAX = 12
CLAUDE_PRAZO = 40 * 60                            # uma chamada do Claude não passa disto (s)
CLAUDE_PASSOS = 100                               # passos (turnos) por chamada: a Etapa 3 do MMC (26 arquivos) estourou os 30 de antes
claude_pedido = {}                                # o pedido em andamento ou o último: proc, andamento, eventos, resposta, proposta…
uso_cache = {"t": 0.0, "v": None}
trava_uso = threading.Lock()
# os `claude` curtos (auth status, /usage) e a partida de um pedido não rodam juntos: dois processos renovando o login ao
# mesmo tempo dão "Failed to refresh OAuth token: another Claude Code process is refreshing it" (Marcelo, 21/10: o
# "gerar com a IA" logo depois do F5 caiu nisso — a página pediu o estado e o uso enquanto o pedido partia). Durante um
# pedido, o estado e o uso respondem com o que já tinham
trava_cli = threading.Lock()
estado_cache = {"v": None}
resumos_ativos = set()                               # os contextos com o resumo pela IA na fila ou rodando (contextos salvos)


def pedido_rodando():
    return bool(claude_pedido.get("andamento") or claude_pedido.get("proc") or resumos_ativos)


def limpa_trava_login(idade=5, ia=None):
    """A trava da renovação do login do CLI (CLAUDE_DIR/.oauth_refresh.lock, uma pasta) órfã: um `claude` saiu no meio da
    renovação e todo pedido seguinte dá "another Claude Code process is refreshing it" (Marcelo, 21/10: o login não renovava
    desde a noite anterior e a trava ficou sem dono). Tirada só se tem mais de `idade` s e NENHUM processo usa a pasta."""
    ia = ia or CLAUDE
    t = ia.trava_login()
    if t is None:
        return False
    try:
        if not t.exists() or time.time() - t.stat().st_mtime < idade:
            return False
    except OSError:
        return False
    alvo = f"{ia.variavel_pasta}={ia.pasta}".encode()
    if Path("/proc").is_dir():
        for p in Path("/proc").iterdir():
            if p.name.isdigit():
                try:
                    if alvo in (p / "environ").read_bytes().split(b"\0"):
                        return False
                except OSError:
                    pass
    else:
        # sem /proc (o Windows) não dá para ler o ambiente dos outros processos: a trava só sai se não há nenhum claude.exe
        # rodando. Antes, a leitura do /proc estourava e TODO pedido à IA falhava enquanto a trava órfã existisse
        try:
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq claude.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                               timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) if os.name == "nt" else None
        except (OSError, subprocess.SubprocessError):
            return False
        if r is None or r.returncode != 0 or "claude.exe" in r.stdout.lower():
            return False
    shutil.rmtree(t, ignore_errors=True)
    print(f"a trava de login órfã {t} foi tirada", flush=True)  # i18n-ok (log)
    return True
trava_sessoes = threading.Lock()                  # sessoes.json: ler-mudar-gravar (ordem: trava_claude → trava_sessoes, nunca o contrário)
# as regras do MaiSim para a IA (o prompt de sistema): ia/regras.pt.md e ia/regras.en.md, no idioma do pedido (regras_da);
# o lingua_offline.py confere que os dois têm os mesmos títulos e o mesmo código
REGRAS = AQUI / "ia"


def regras_texto(l=None):
    """(as regras, o idioma delas) no idioma l (o do pedido, se não dado); sem o arquivo do idioma, as em português."""
    l = l or lingua.atual()
    arq = REGRAS / f"regras.{l}.md"
    if not arq.is_file():
        l, arq = "pt", REGRAS / "regras.pt.md"
    return arq.read_text(encoding="utf-8").removesuffix("\n"), l


def limites_texto(l):
    """Os limites do conteúdo (ia/limites.<idioma>.md): o assunto e o que a IA nunca escreve. Vão no fim das regras de toda IA, as
    do controle e as do script (a Microsoft Store pede: Store Policies, 11.16). São instruções, não um filtro do que ela responde."""
    arq = REGRAS / f"limites.{l}.md"
    return "\n\n" + (arq if arq.is_file() else REGRAS / "limites.pt.md").read_text(encoding="utf-8").removesuffix("\n")


def uso_texto(texto):
    """As linhas do /usage ("Current session: 39% used · resets Oct 18, 1:50pm (…)") em {rotulo, pct, renova}."""
    meses = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
    def renova(txt):
        m = re.match(r"(?:([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+)?(\d{1,2})(?::(\d{2}))?\s*([ap]m)", (txt or "").strip(), re.I)
        if not m:
            return (txt or "").strip()
        mes, dia, h, mi, ap = m.groups()
        hora = lingua.tr("uso.hora", h=f"{int(h) % 12 + (12 if ap.lower() == 'pm' else 0):02d}", m=f"{int(mi or 0):02d}")
        if not mes:
            return lingua.tr("uso.as_hora", hora=hora)
        n_mes, hoje, amanha = meses.get(mes.lower()), time.localtime(), time.localtime(time.time() + 86400)
        if (n_mes, int(dia)) == (hoje.tm_mon, hoje.tm_mday):
            return lingua.tr("uso.hoje_as", hora=hora)
        if (n_mes, int(dia)) == (amanha.tm_mon, amanha.tm_mday):
            return lingua.tr("uso.amanha_as", hora=hora)
        return lingua.tr("uso.dia_as", dia=f"{int(dia):02d}", mes=f"{n_mes or 0:02d}", hora=hora)
    def rotulo(r):
        r = r.strip()
        if re.match(r"current session", r, re.I):
            return lingua.tr("uso.sessao")      # a página tira o " (5 h)" na barra curta
        m = re.match(r"current week\s*(?:\((.+)\))?", r, re.I)
        if m:
            return lingua.tr("uso.semana") if not m.group(1) or m.group(1).lower() == "all models" else \
                lingua.tr("uso.semana_modelo", modelo=m.group(1))   # o "·": a página separa por ele
        return r
    itens = []
    for m in re.finditer(r"^\s*([^:\n]+?):\s*(\d+(?:[.,]\d+)?)\s*%\s*used(?:\s*[·•|-]\s*resets\s+(.+?))?\s*$", texto or "", re.M | re.I):
        itens.append({"rotulo": rotulo(m.group(1)), "pct": float(m.group(2).replace(",", ".")), "renova": renova(m.group(3)) if m.group(3) else ""})
    return itens


def claude_uso(forca=False):
    """O uso da conta, o mesmo do /usage do Claude Code (sessão de 5 h e semana), por `claude -p "/usage"`: não chama o
    modelo (0 turnos, 0 tokens), só consulta o medidor da conta. NÃO é documentado (conferido no CLI 2.1.273): se o texto
    mudar, volta o texto como veio e a tela diz que não conseguiu ler. Guardado por 60 s — só o que veio (o texto, a saída,
    o erro): os rótulos e as datas são montados a cada pedido, no idioma dele (uso_montado)."""
    with trava_uso:
        if not forca and uso_cache["v"] is not None and time.time() - uso_cache["t"] < 60:
            return uso_montado(uso_cache["v"])
        if pedido_rodando():                             # um pedido rodando: o guardado (sem outro `claude` renovando o login)
            return uso_montado(uso_cache["v"]) or {"itens": [], "texto": "", "quando": time.time()}
        vazio = CLAUDE_CASA / "uso"
        vazio.mkdir(parents=True, exist_ok=True)
        try:
            with trava_cli:
                r = subprocess.run(CLAUDE.comando_uso(), env=ambiente_claude(), cwd=str(vazio), capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            j = json.loads(r.stdout or "{}")
            texto = str(j.get("result") or "").strip()
            v = {"texto": texto, "quando": time.time(), "is_error": bool(j.get("is_error")), "stderr": r.stderr.strip(), "saida": r.returncode}
        except (subprocess.SubprocessError, OSError, ValueError) as e:
            v = {"texto": "", "quando": time.time(), "falha": str(e)}
        uso_cache.update(t=time.time(), v=v)
        return uso_montado(v)


def uso_montado(v):
    """O uso para a tela, no idioma do pedido, do que veio do `claude` (uso_cache guarda só isso)."""
    if v is None:
        return None
    if "falha" in v:
        return {"itens": [], "texto": "", "quando": v["quando"], "erro": lingua.tr("uso.nao_leu", erro=v["falha"])}
    texto = v["texto"]
    out = {"itens": uso_texto(texto), "texto": texto[:1000], "quando": v["quando"]}
    if v.get("is_error") or not texto:
        out["erro"] = (texto or v.get("stderr") or lingua.tr("uso.saida", saida=v.get("saida")))[:300]
    return out


def le_memoria():
    try:
        return CLAUDE_MEMORIA.read_text()
    except OSError:
        return ""


def grava_memoria(texto):
    texto = str(texto or "")
    if len(texto) > 20_000:
        raise ErroMotor(lingua.tr("pedido.memoria_grande"))
    grava_atomico(CLAUDE_MEMORIA, texto)
    return {"texto": texto}


def le_sessoes():
    try:
        return json.loads(CLAUDE_SESSOES.read_text())
    except (OSError, ValueError):
        return {}


def grava_atomico(arq, texto):
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_name(arq.name + ".tmp")
    tmp.write_text(texto)
    arquivos.troca(tmp, arq)   # no Windows, alguém lendo no mesmo instante fazia a troca falhar


def grava_sessoes(d):
    grava_atomico(CLAUDE_SESSOES, json.dumps(d, ensure_ascii=False, indent=1))


def conversa_atual(nova=False):
    """A conversa do circuito aberto (uma por circuito): {id, iniciada, anexos_vistos} e a pasta dela."""
    return conversa_de(editor.get("aberto") or "(sem arquivo)", nova)  # i18n-ok (a chave da conversa, não é texto)


def conversa_de(chave, nova=False):
    """A conversa de uma chave (o circuito, ou "script:<caminho>" na IA do script): {id, iniciada, …} e a pasta dela."""
    with trava_sessoes:
        d = le_sessoes()
        if nova or chave not in d or not re.fullmatch(r"[0-9a-f-]{36}", str(d[chave].get("id", ""))):
            d[chave] = {"id": str(uuid.uuid4()), "iniciada": False, "anexos_vistos": []}
            grava_sessoes(d)
        conv = dict(d[chave])
    pasta = CLAUDE_CONVERSAS / conv["id"]
    (pasta / "anexos").mkdir(parents=True, exist_ok=True)
    return chave, conv, pasta


def marca_iniciada(sid, anexos):
    """A conversa começou (o CLI gravou a sessão): os anexos já vistos não são mais novos."""
    with trava_sessoes:
        d = le_sessoes()
        for v in d.values():
            if v.get("id") == sid:
                v.update(iniciada=True, anexos_vistos=anexos)
        grava_sessoes(d)


def claude_muda_chave(antiga, nova):
    """Salvar como: a conversa (e o pedido dela) seguem o circuito com o nome novo."""
    if antiga == nova:
        return
    with trava_sessoes:
        d = le_sessoes()
        if antiga in d:
            d[nova] = d.pop(antiga)
            grava_sessoes(d)
    with trava_claude:
        if claude_pedido.get("circuito") == antiga:
            claude_pedido["circuito"] = nova


def claude_esquece(chave):
    """Circuito novo (folha em branco): a conversa de "(sem arquivo)" recomeça."""
    with trava_sessoes:
        d = le_sessoes()
        if d.pop(chave, None) is not None:
            grava_sessoes(d)


def historico(sid):
    """A conversa (o que se pediu, o que o Claude respondeu, o gasto, se foi aplicada), fora da pasta de trabalho."""
    try:
        return json.loads((CLAUDE_CASA / "historico" / f"{sid}.json").read_text())
    except (OSError, ValueError):
        return []


HISTORICO_MAX, MUDANCAS_MAX = 2000, 60     # entradas guardadas; as "mudança" (o código antes/depois, grande) só nas mais novas
# (Marcelo, 21/10: a conversa das 19 tentativas tinha passado das 60 entradas e o começo dela já tinha saído do histórico)


def grava_historico(sid, h):
    h = h[-HISTORICO_MAX:]
    for x in h[:-MUDANCAS_MAX]:
        x.pop("mudanca", None)
    grava_atomico(CLAUDE_CASA / "historico" / f"{sid}.json", json.dumps(h, ensure_ascii=False, indent=1))


def lista_anexos(pasta):
    a = pasta / "anexos"
    return [{"nome": f.name, "tamanho": f.stat().st_size} for f in sorted(a.iterdir()) if f.is_file()] if a.is_dir() else []


def claude_anexa(nome, dados_b64):
    """Guarda um anexo (PDF, imagem, texto) na pasta da conversa do circuito aberto."""
    nome = re.sub(r"[^\w.\- ]", "_", Path(str(nome)).name).strip() or "anexo"
    if Path(nome).suffix.lower() not in ANEXO_TIPOS:
        raise ErroMotor(lingua.tr("pedido.anexo_tipo", veio=Path(nome).suffix or lingua.tr("pedido.sem_extensao")))
    try:
        dados = base64.b64decode(dados_b64 or "", validate=True)
    except ValueError:
        raise ErroMotor(lingua.tr("pedido.anexo_malformado"))
    if not dados or len(dados) > ANEXO_MAX:
        raise ErroMotor(lingua.tr("pedido.anexo_tamanho", mb=ANEXO_MAX // 2**20))
    _, _, pasta = conversa_atual()
    if len(lista_anexos(pasta)) >= ANEXOS_MAX and not (pasta / "anexos" / nome).exists():
        raise ErroMotor(lingua.tr("pedido.anexos_demais", n=ANEXOS_MAX))
    (pasta / "anexos" / nome).write_bytes(dados)
    return claude_pedido_estado()


def claude_tira_anexo(nome):
    _, _, pasta = conversa_atual()
    (pasta / "anexos" / Path(str(nome)).name).unlink(missing_ok=True)
    return claude_pedido_estado()


def claude_nova():
    claude_para()
    conversa_atual(nova=True)
    with trava_claude:
        claude_pedido.clear()
    return claude_pedido_estado()


# ---- contextos salvos (contextos.py; Marcelo, 21/10: "salvar isso na memória não volátil… usar em outras conversas")
# o resumo pela IA, opcional, DEPOIS de salvar (o salvar nunca depende dele) e invisível: um `claude` à parte, na pasta do
# contexto, só com leitura, lendo a conversa guardada pelo MaiSim (não a sessão de uma IA: qualquer IA poderá fazer igual no
# hub); não entra na conversa nem na sessão dela. Falhou: tenta de novo uma vez no erro passageiro do login; senão, fica
# "falhou" e a biblioteca oferece gerar de novo (Marcelo: "invisível… mas tem que ser SEM RISCO de falha")
# o pedido do resumo: lingua.tr("ia.resumo_pedido"); a junção ("juntar com o contexto em uso"): um resumo só, do contexto
# anterior e da conversa que continuou dele, lingua.tr("ia.resumo_junta") — no idioma de quem pediu (a thread leva)
trava_resumo = threading.Lock()                      # um resumo por vez


def _resumo_ia(cid, modelo, esforco, ia="claude"):
    a = IAS.get(ia) or CLAUDE
    try:
        with trava_resumo:
            for tentativa in (1, 2):
                try:
                    contextos.poe_resumo_ia(CONTEXTOS, cid, "gerando", modelo=modelo or None)
                except FileNotFoundError:
                    return                               # apagado antes de começar
                erro, texto, usado = None, None, modelo
                try:
                    pedido = lingua.tr("ia.resumo_junta" if (CONTEXTOS / cid / "anterior.md").is_file() else "ia.resumo_pedido")
                    cmd = a.comando_resumo(pedido, modelo, esforco, pasta=CONTEXTOS / cid)
                    with trava_cli:
                        limpa_trava_login(ia=a)
                        proc = subprocess.Popen(cmd, cwd=str(CONTEXTOS / cid), env=a.ambiente(), stdin=subprocess.DEVNULL,
                                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **processos.GRUPO)
                    try:
                        out, errs = proc.communicate(timeout=CLAUDE_PRAZO)
                    except subprocess.TimeoutExpired:
                        processos.encerra(proc.pid)
                        out, errs = proc.communicate()
                        erro = lingua.tr("pedido.passou_prazo", min=CLAUDE_PRAZO // 60)
                    if not erro:
                        j = _json_da_saida(out) or _json_da_saida(errs)
                        r = a.le_resultado_json(j) or {}
                        if r.get("texto") and not r.get("erro"):
                            texto, usado = str(r["texto"]).strip(), r.get("modelo") or modelo
                        else:
                            erro = str(r.get("texto") or "; ".join(r.get("erros") or []) or
                                       ((errs or "").strip().splitlines() or [lingua.tr("uso.saida", saida=proc.returncode)])[-1])[:400]
                except (OSError, ValueError) as e:
                    erro = str(e)
                try:
                    if texto:
                        contextos.poe_resumo_ia(CONTEXTOS, cid, "pronto", texto=texto, modelo=usado or None)
                        return
                    if tentativa == 1 and a.erro_passageiro(erro):
                        time.sleep(5)
                        continue
                    contextos.poe_resumo_ia(CONTEXTOS, cid, "falhou", erro=erro, modelo=modelo or None)
                    return
                except FileNotFoundError:
                    return                               # apagado no meio
    except OSError as e:                                 # um erro de arquivo inesperado: "falhou" (com o porquê, e dá para pedir
        try:                                             # de novo), nunca "gerando" para sempre como antes no Windows
            contextos.poe_resumo_ia(CONTEXTOS, cid, "falhou", erro=str(e)[:400], modelo=modelo or None)
        except OSError:
            pass
    finally:
        resumos_ativos.discard(cid)


def _json_da_saida(texto):
    """O JSON de uma saída de chamada única: o texto inteiro (uma IA que escreve em várias linhas) ou a última linha (o Claude)."""
    texto = (texto or "").strip()
    for t in (texto, texto.splitlines()[-1] if texto else ""):
        try:
            j = json.loads(t)
            if isinstance(j, dict):
                return j
        except ValueError:
            pass
    return {}


def _confere_ia_resumo(ia, modelo, esforco):
    if ia not in IAS or modelo not in IAS[ia].modelos or esforco not in IAS[ia].esforcos:
        raise ErroMotor(lingua.tr("pedido.ia_modelo_esforco"))
    ia_logada(IAS[ia])


def claude_contexto_resumo_ia(cid, modelo="", esforco="", ia="claude"):
    """Pede (ou pede de novo) o resumo pela IA de um contexto salvo: em segundo plano, na fila, pela IA escolhida."""
    ia = str(ia or "claude")
    _confere_ia_resumo(ia, modelo, esforco)
    m = contextos.meta(CONTEXTOS, cid)
    if m is None:
        raise ErroMotor(lingua.tr("pedido.sem_contexto", cid=cid))
    if cid in resumos_ativos:
        raise ErroMotor(lingua.tr("pedido.resumo_em_andamento"))
    if not (CONTEXTOS / cid / "conversa.md").is_file():
        raise ErroMotor(lingua.tr("pedido.contexto_sem_conversa"))
    resumos_ativos.add(cid)
    contextos.poe_resumo_ia(CONTEXTOS, cid, "gerando", modelo=modelo or None)
    lingua.thread(_resumo_ia, cid, modelo, esforco, ia).start()
    return claude_contextos()
def _ctx(f):
    """Os erros do contextos.py viram a mensagem da tela."""
    try:
        return f()
    except (ValueError, FileNotFoundError) as e:
        raise ErroMotor(str(e))


def circuito_da_conversa(sid):
    return next((k for k, v in le_sessoes().items() if v.get("id") == sid), "")


def conversas_anteriores(atual):
    """As conversas que o "nova" deixou (o histórico continua em disco): para salvar como contexto."""
    out = []
    for f in (CLAUDE_CASA / "historico").glob("*.json"):
        if f.stem == atual or not re.fullmatch(r"[0-9a-f-]{36}", f.stem):
            continue
        h = historico(f.stem)
        if h:
            out.append({"id": f.stem, "pedidos": len(h), "primeiro": str(h[0].get("pedido", ""))[:140], "de": h[0].get("quando"),
                        "ate": h[-1].get("quando"), "circuito": circuito_da_conversa(f.stem)})
    return sorted(out, key=lambda x: x.get("ate") or 0, reverse=True)[:60]


def controle_aplicado(sid):
    """O controle de uma conversa antiga: o da última proposta aplicada nela (o histórico guarda a mudança)."""
    for h in reversed(historico(sid)):
        m = h.get("mudanca")
        if m and not h.get("desfeita") and isinstance(m.get("codigo"), str):
            return {k: m[k] for k in ("codigo", "parametros", "acionamentos", "arquivos", "controladores", "rede") if k in m}
    return None


def claude_contextos():
    _, conv, _ = conversa_atual()
    lst = contextos.lista(CONTEXTOS)
    for c in lst:
        r = c.get("resumo_ia") or {}
        if r.get("estado") == "gerando" and c["id"] not in resumos_ativos:
            c["resumo_ia"] = dict(r, estado="falhou", erro=lingua.tr("pedido.resumo_interrompido"))
    return {"contextos": lst, "usados": list(conv.get("contextos") or []),
            "anteriores": conversas_anteriores(conv["id"]), "conversa": conv["id"]}


def claude_contexto_salva(corpo):
    """Salva a conversa aberta (ou uma anterior: corpo["conversa"]) como contexto: o resumo, a conversa, o controle e a
    rodada daquele momento, e os anexos se pedido. corpo["juntar"]: o id de um contexto em uso nesta conversa — o contexto
    novo continua dele (as duas conversas em ordem, o anterior.md e um resumo só pela IA, sempre); ele fica como está."""
    chave, conv, _ = conversa_atual()
    sid = str(corpo.get("conversa") or conv["id"])
    if not re.fullmatch(r"[0-9a-f-]{36}", sid):
        raise ErroMotor(lingua.tr("pedido.conversa_invalida"))
    atual, inc = sid == conv["id"], dict({"conversa": True, "controle": True, "rodada": True, "anexos": False}, **(corpo.get("incluir") or {}))
    hist = historico(sid)
    juntar = str(corpo.get("juntar") or "")
    if juntar:
        if not atual or juntar not in (conv.get("contextos") or []):
            raise ErroMotor(lingua.tr("pedido.juntar_so_em_uso"))
        if (contextos.meta(CONTEXTOS, juntar) or {}).get("conversa") == sid:
            raise ErroMotor(lingua.tr("pedido.juntar_mesma_conversa"))
        if not hist:
            raise ErroMotor(lingua.tr("pedido.juntar_sem_pedidos"))
        inc["conversa"], corpo["resumo_ia"] = True, True     # a junção é o resumo único pela IA, da conversa inteira
    if not hist and not str(corpo.get("resumo") or "").strip():
        raise ErroMotor(lingua.tr("pedido.conversa_vazia"))
    ia_resumo = str(corpo.get("ia") or "claude")
    if corpo.get("resumo_ia") and inc["conversa"] and hist:   # antes de salvar: sem login, nada fica salvo pela metade
        _confere_ia_resumo(ia_resumo, str(corpo.get("modelo") or ""), str(corpo.get("esforco") or ""))
    titulo = str(corpo.get("titulo") or "").strip() or \
        f"{Path(chave).stem if atual else lingua.tr('pedido.conversa')} {time.strftime(lingua.tr('pedido.formato_data'))}"
    c = (le_controle() if atual else controle_aplicado(sid)) if inc["controle"] else None
    rod = resumo_rodada.ultima(RODADAS, circuito_aberto()) if inc["rodada"] and atual else None
    anexos = CLAUDE_CONVERSAS / sid / "anexos" if inc["anexos"] else None
    modelo = next((h.get("modelo") for h in reversed(hist) if h.get("modelo")), "")
    ia_conv = next((h.get("ia") or "claude" for h in reversed(hist) if h.get("resposta") or h.get("fala")), "claude")   # a última que respondeu
    etiquetas = corpo.get("etiquetas") or []
    if isinstance(etiquetas, str):
        etiquetas = [e for e in re.split(r"[,;]", etiquetas)]
    conversa = None
    if inc["conversa"] and hist:
        conversa = _ctx(lambda: contextos.conversa_junta(CONTEXTOS, juntar, hist, titulo)) if juntar else contextos.conversa_md(hist, titulo)
    cid = _ctx(lambda: contextos.salva(CONTEXTOS, titulo, corpo.get("resumo", ""), etiquetas, conversa=conversa,
                                       controle=c, rodada=rod, anexos=anexos, anterior=juntar or None,
                                       extra=dict(circuito=chave if atual else circuito_da_conversa(sid), ia=ia_conv, modelo=modelo,
                                                  conversa=sid, pedidos=len(contextos.PEDIDO_MD.findall(conversa or "")) or len(hist))))
    if corpo.get("resumo_ia") and inc["conversa"] and hist:
        claude_contexto_resumo_ia(cid, str(corpo.get("modelo") or ""), str(corpo.get("esforco") or ""), ia_resumo)
    return dict(claude_contextos(), id=cid)


def claude_contexto_usa(cid, usar):
    """Usar (ou não) um contexto na conversa do circuito aberto: fica marcado nela e vai para contextos/<id>/ da pasta."""
    chave, conv, pasta = conversa_atual()
    if usar:
        _ctx(lambda: contextos.le(CONTEXTOS, cid))
    with trava_sessoes:
        d = le_sessoes()
        v = d.get(chave)
        if v and v.get("id") == conv["id"]:
            ids = [x for x in v.get("contextos") or [] if x != cid] + ([cid] if usar else [])
            v["contextos"] = ids[-8:]
            grava_sessoes(d)
            conv = dict(v)
    contextos.poe_na_conversa(CONTEXTOS, conv.get("contextos") or [], pasta)
    return dict(claude_pedido_estado(), **{"contextos_lista": claude_contextos()})


def claude_contexto_importa(dados_b64, nome):
    """Um .maisimctx de um colega na biblioteca (importa primeiro, depois a lista: a lista já o mostra)."""
    cid = _ctx(lambda: contextos.importa(CONTEXTOS, base64.b64decode(dados_b64 or "", validate=True), nome))
    return dict(claude_contextos(), id=cid)


def num_txt(x):
    return f"{x:.6g}" if isinstance(x, (int, float)) else str(x)


# A fase das fontes senoidais e do SIGNAL no Gecko é um ATRASO: a fonte U/I faz uMAX·sin(2πft − φ) + offset (LKMatrices) e
# o SIGNAL senoidal amplMAX·sin(2πft − φ) + offset (SignalCalculatorSinus); a triangular e a retangular vêm φ/360 de período
# mais tarde. O CONTEXTO.md diz isso: sem a convenção, a IA supôs sin(ωt + φ) e leu a-b-c como a-c-b (o vídeo C6, 12/2026).
FONTE_SENO = (402, 1)                               # QUELLE_SIN e QUELLE_SIN_NEW (SourceType do Gecko: os dois são a senoidal)
SIGNAL_COM_FASE = (402, 403, 404)                   # a senoidal, a triangular e a retangular (a aleatória e o arquivo não têm fase)


def codigo_par(e, k):
    """Um parâmetro de código do arquivo (o sourceType da fonte, o typQuelle do SIGNAL) como inteiro; 0 se não houver."""
    try:
        return int(float((e.get("par") or {}).get(k) or 0))
    except (TypeError, ValueError):
        return 0


def fonte_senoidal(e):
    """A fonte U ou I é senoidal (o sourceType do arquivo)?"""
    return codigo_par(e, "sourceType") in FONTE_SENO


# o que vale do painel de uma fonte U ou I em cada modo dela (o sourceType; os nomes do arquivo). O Gecko guarda os outros
# valores, mas não os usa: a IA leu o uDC de fábrica (10 V) de uma fonte comandada por sinal e avisou que ela "está em 10 V"
# (o vídeo M1, 12/2026). O ganho e a corrente inicial são dos modos de fonte controlada direto, que não estão aqui: esses
# mostram tudo
FONTE_PARS = {"dcValue", "amplitude", "frequency", "phaseDegrees", "offset", "directPotentialGain", "didtInitialCurrent"}
FONTE_SINAL = 400                                   # a fonte comandada por um sinal do controle (o nome dele em mede[0])
FONTE_VALE = {FONTE_SINAL: set(), 401: {"dcValue"}, **{k: {"amplitude", "frequency", "phaseDegrees", "offset"} for k in FONTE_SENO}}
# com a caixinha das entradas externas marcada, estes vêm das entradas do bloco e os do painel não valem (o EXTERNA do simu.js)
EXTERNOS = {"SIGNAL": {"amplitudeAC", "frequenz", "anteilDC", "phase", "tastverhaeltnis"}, "LIMIT": {"minLimit", "maxLimit"}, "HYS": {"h"}}
SIGNAL_FORMAS = {402: "seno", 403: "tri", 404: "ret", 405: "aleat", 406: "arq"}
# dos blocos de controle, o que não diz nada do circuito (o tamanho do bloco e o que aparece no desenho)
PARS_BLOCO = {"numberinputterminals", "numberoutputterminals", "showname", "outputbuswidth", "fixedbusenabled", "usematrix", "display"}


def pars_sem_efeito(e):
    """Os parâmetros (nomes do arquivo) que o painel guarda e que não valem no modo de agora do componente."""
    if e["tipo"] in ("U", "I"):
        modo = codigo_par(e, "sourceType")
        return FONTE_PARS - FONTE_VALE[modo] if modo in FONTE_VALE else set()
    return {"tastverhaeltnis"} if e["tipo"] == "SIGNAL" and codigo_par(e, "typQuelle") == 402 else set()   # a senoidal não tem razão cíclica


def bloco_do_sinal(fl, sinal):
    """O bloco de controle da folha cuja saída está na rede deste nome, ou "" (o sinal vem de fora da folha)."""
    rede, rot, terms = redes_basicas(fl, "CONTROL")
    return next((e["nome"] for e, i, t in terms if e["tipo"] not in ("TERM", "SUBCIRCUIT") and t.get("lado") == "s" and rede(e, i) == rot(sinal)), "")


def tem_params(e):
    """O bloco de controle tem algum parâmetro que interessa à IA? (Só então vale perguntar ao Gecko.)"""
    return e["tipo"] != "TEXT" and any(p["valor"] in ("Double", "Integer", "Boolean") and p["curto"].lower() not in PARS_BLOCO
                                       for p in PARAMETROS.get(e.get("id_gecko"), []))


def params_contexto(e, nome, visto=None):
    """A linha do CONTEXTO.md com os parâmetros do painel de um componente (o nome do Gecko, o valor e a unidade: o que o
    circuito.json usa), ou None. O que vem de uma variável $ diz qual; o Gecko fora do ar não impede o pedido. Em visto
    ficam os valores que a IA leu (o "de" da proposta é o deles, não o de quando ela termina). O que não vale no modo de
    agora (pars_sem_efeito, as entradas externas) fica de fora da linha."""
    try:
        lst = params_do_elemento(nome, e["dom"], e["typ"])
    except Exception:                                    # o contexto sai sem a linha (o resto do pedido segue)
        return None
    pars, fora = [], pars_sem_efeito(e)
    if any(q.get("id") == "useExternal" and q.get("valor") == 1 for q in lst):
        fora = fora | EXTERNOS.get(e["tipo"], set())
    for q in lst:
        if "erro" in q or q["nome"].lower() in PARS_DESENHO or q.get("tipo") not in (None, "Double", "Integer", "Boolean"):
            continue
        var = q.get("id") and (e.get("par") or {}).get(q["id"] + "_var")
        if visto is not None:
            visto.setdefault(nome, {})[q["nome"]] = q["valor"]
        if q.get("id") in fora or abs(q["valor"]) > 1e300 or (e["dom"] == "CONTROL" and q["nome"].lower() in PARS_BLOCO):   # (1,8e308: sem limite)
            continue
        pars.append(f"`{q['nome']}` = {num_txt(q['valor'])}" + (f" {q['unidade']}" if q.get("unidade") else "") + (f" (`{var}`)" if var else ""))
    return lingua.tr("ia_contexto.elemento_params", nome=nome, lista=", ".join(pars)) if pars else None


def claude_contexto(c, dt, tfim, visto=None):
    """O CONTEXTO.md: o que o Claude precisa saber do circuito aberto e do controle, gerado do estado do MaiSim (no idioma do
    pedido; os nomes de arquivo, de bloco e do código ficam como são). Em visto (se dado) ficam os valores do circuito que a IA
    leu: {"pecas": {nome: {parâmetro: valor}}, "ativo": {nome: 1|0|2}, "globais": {$x: valor}}."""
    tr = lingua.tr
    ult = editor.get("ultimo")
    if visto is not None:
        visto.update(pecas={}, ativo={}, globais=dict((ult or {}).get("globais") or {}))
    L = [tr("ia_contexto.titulo"), "", tr("ia_contexto.gerado"), ""]
    L += [tr("ia_contexto.circuito", arq=editor.get('aberto') or tr("ia_contexto.sem_arquivo")),
          tr("ia_contexto.passo", dt=num_txt(dt), tfim=num_txt(tfim))]
    nTs = max(1, arred(ts_efetivo(c) / dt)) if dt > 0 else 1
    am_pwm = ts_do_pwm(c.get("parametros") or [])
    at = c.get("atraso") or {}
    d_at = passos_de_atraso(at, nTs, dt) if dt > 0 else 1   # o atraso efetivo, em Δt (a latência fica entre Δt e Ts)
    modo = at.get('modo', 'logo')
    modo_txt = tr(f"ia_contexto.modo_{modo}") if modo in ("logo", "amostra", "tempo") else str(modo)
    L += [tr("ia_contexto.ts", ts=num_txt(ts_efetivo(c)), ef=num_txt(nTs * dt), nts=nTs,
             vezes=int(tfim / (nTs * dt)) if dt > 0 and tfim > 0 else '?'),
          *([tr("ia_contexto.ts_pwm", f=num_txt(am_pwm["f_pwm"]), ts=num_txt(am_pwm["ts"]),
                onde=tr({1: "ia_contexto.int_zero", 2: "ia_contexto.int_prd", 3: "ia_contexto.int_ambos"}.get(am_pwm["intsel"], "ia_contexto.int_zero")))]
            if am_pwm else []),
          tr("ia_contexto.atraso_tempo", modo=modo_txt, d=d_at, tau=num_txt(at.get('tempo'))) if at.get("modo") == "tempo"
          else tr("ia_contexto.atraso", modo=modo_txt, d=d_at),
          tr("ia_contexto.ligado_sim" if c["ativo"] else "ia_contexto.ligado_nao"),
          tr("ia_contexto.ling_c" if (c.get("c") or {}).get("usar") else "ia_contexto.ling_py"), ""]   # o seletor Python | C
    if not ult:
        L += [tr("ia_contexto.sem_circuito"), ""]
    else:
        sinais = sinais_da_rodada(ult)                  # m[...]: os do controle; os só do scope vêm à parte, depois
        no_ctl, no_scope = {k for _, k in sinais_da_rodada(ult, "controle")}, {k for _, k in sinais_da_rodada(ult, "scope")}
        atu, fontes = atuadores_disponiveis(ult), em_fonte_de_tensao(ult)
        L += [tr("ia_contexto.medidas"), ""]
        for el, canal in [x for x in sinais if x[1] in no_ctl]:
            base = elemento_do_sinal(el)                # uma saída de um bloco de várias: bloco@saída
            fid, _, nome_el = base.rpartition("#") if "#" in base else ("0", "", base)
            fl = next((f for k, f in ult["folhas"].items() if (k == "0" and fid == "0") or f.get("nome") == fid), None)
            e = next((x for x in (fl or {}).get("elementos", []) if x["nome"] == nome_el), None)
            if e and base != el:
                o = tr("ia_contexto.m_bloco_saida", saida=dict(saidas_gecko(e)).get(el[len(base) + 1:], el[len(base) + 1:]),
                       nome=e['nome'], tipo=e['nome_tipo'])
            elif e and e["tipo"] == "VOLT":
                o = tr("ia_contexto.m_tensao", a=e['mede'][0] or '?', b=e['mede'][1] or '?')
            elif e and e["tipo"] == "AMP":
                o = tr("ia_contexto.m_corrente_fonte" if el in fontes else "ia_contexto.m_corrente", c=e['mede'][0] or '?')
            elif e and e["tipo"] == "TEMP":
                o = tr("ia_contexto.m_temp", a=e['mede'][0] or '?', b=e['mede'][1] or '?')
            elif e and e["tipo"] == "FLOW":
                o = tr({"conduction": "ia_contexto.m_flow_conduction", "switching": "ia_contexto.m_flow_switching"}.get(
                    e.get("losscomp"), "ia_contexto.m_flow_total"), pv=e['mede'][0] or '?')
            elif e and e["tipo"] == "VIEWMOT" and e.get("grandeza"):
                o = tr("ia_contexto.m_maquina", q=e["grandeza"], maq=e["mede"][1] or "?")
            elif e and e["tipo"] == "CONST":
                o = tr("ia_contexto.m_const", nome=e['nome'])
            else:
                o = tr("ia_contexto.m_bloco_tipo", nome=e['nome'], tipo=e['nome_tipo']) if e else tr("ia_contexto.m_bloco", nome=el)
            L.append((tr("ia_contexto.medida_dentro", canal=canal, o=o, sub=fid) if fid != "0" else tr("ia_contexto.medida", canal=canal, o=o)) +
                     ("" if canal in no_scope else tr("ia_contexto.so_controle")))
        if not no_ctl:
            L.append(tr("ia_contexto.nenhum"))
        so_scope = [k for _, k in sinais if k in no_scope and k not in no_ctl]
        if so_scope:
            L += ["", tr("ia_contexto.so_scope", lista=", ".join(f"`{k}`" for k in so_scope))]
        L += ["", tr("ia_contexto.atuacoes"), ""]
        marcadas = set(c["atuacoes"])
        principal = (ult["folhas"].get("0") or {}).get("nome")

        def destino(q):
            em = q.get("folha") and q["folha"] != principal
            if q["tipo"] == "chave":
                return (tr("ia_contexto.d_chave_em", nome=q['nome'], folha=q['folha'], gate=q.get('gate')) if em
                        else tr("ia_contexto.d_chave", nome=q['nome'], gate=q.get('gate')))
            if q["tipo"] == "fonte":
                return tr("ia_contexto.d_fonte_em", nome=q['nome'], folha=q['folha']) if em else tr("ia_contexto.d_fonte", nome=q['nome'])
            return tr("ia_contexto.d_sub", nome=q['nome'])
        for a in atu:
            dest = ", ".join(destino(q) for q in a["destinos"]) or tr("ia_contexto.d_nenhum")
            lag = a["atraso_gecko"]
            comp = (tr("ia_contexto.compensa", lag=lag) if lag <= d_at else
                    tr("ia_contexto.compensa_parte", lag=lag, d=d_at, resto=lag - d_at))
            L.append(tr("ia_contexto.atuacao" if a["nome"] in marcadas else "ia_contexto.atuacao_nao_marcada",
                        nome=a['nome'], bloco=a['bloco'], dest=dest, comp=comp))
        if not atu:
            L.append(tr("ia_contexto.sem_atuacao"))
        L += ["", tr("ia_contexto.circuito_titulo"), ""]
        n_pars = n_blocos = 0                           # os componentes e os blocos com os parâmetros do painel (cada um pergunta ao Gecko)
        do_codigo = {a["bloco"] for a in atu if a["nome"] in marcadas} if c["ativo"] else set()   # as CONST que o controle escreve
        tem_uk = False                                  # algum mostra `uK`: a nota do que ele é (uma vez, depois do circuito)
        nota_signal = False                             # a convenção da fase do SIGNAL, junto do primeiro (em qualquer folha)
        for fid, fl in ult["folhas"].items():
            if fl.get("ci"):                            # um CI do MaiSim: o bloco dele (na folha de fora) basta; o de dentro é o modelo
                continue
            rede, rot, terms = redes_basicas(fl, "LK")
            nomes_rede, k = {}, 0
            for e, i, t in terms:
                rotulo = e["entradas"][0] if e["tipo"] == "TERM" and e["entradas"] else t.get("rotulo")
                if rotulo:
                    nomes_rede.setdefault(rede(e, i), rotulo)
            for w in fl.get("fios", []):
                if w.get("dom") == "LK" and w.get("rotulo"):
                    nomes_rede.setdefault(rot(w["rotulo"]), w["rotulo"])
            nos = defaultdict(list)
            for e, i, t in terms:
                r_ = rede(e, i)
                if r_ not in nomes_rede:
                    k += 1
                    nomes_rede[r_] = f"n{k}"
                nos[e["nome"]].append(nomes_rede[r_])
            if fid != "0":
                L.append(tr("ia_contexto.dentro_de", nome=fl.get('nome')))
            for e in fl["elementos"]:                    # os de potência e os subcircuitos (SMs), com os nós dos terminais
                if e["tipo"] != "TERM" and e["dom"] != "CONTROL" and (e["dom"] == "LK" or e["nome"] in nos):
                    fora = pars_sem_efeito(e)
                    par = ", ".join(f"{k_} = {num_txt(v)}" for k_, v in (e.get("par") or {}).items() if k_.split("_")[0] not in fora)
                    pc = e.get("peca") or {}
                    tipo = (tr("ia_contexto.peca_chave", estado=tr("ia_contexto.fechada" if pc.get("ligada") else "ia_contexto.aberta")) if e.get("ci") == "CHAVE"
                            else tr("ia_contexto.peca_botao") if e.get("ci") == "BOTAO"
                            else tr("ia_contexto.peca_led", v=num_txt(LED_CORES.get(pc.get("cor"), 1.8))) if e.get("ci") == "LED"
                            else tr("ia_contexto.ci_tipo", id=e["ci"], pinos=", ".join(t.get("interno", "") for t in e.get("terminais", [])))
                            if e.get("ci") else e.get('nome_tipo') or e['tipo'])
                    L.append(tr("ia_contexto.elemento" if e.get('ativo', True) else "ia_contexto.elemento_desativado",
                                nome=e['nome'], tipo=tipo, nos=', '.join(nos.get(e['nome'], [])) or '?')
                             + (f"; {par}" if par else ""))
                    ns_ = nos.get(e["nome"], [])
                    if e.get("id_gecko") in TRAFOS and len(ns_) == 4:   # quais nós são o primário e o secundário
                        pr = e.get("par") or {}
                        L.append(tr("ia_contexto.trafo", p1=ns_[0], p2=ns_[1], s1=ns_[2], s2=ns_[3], n1=num_txt(pr.get("windings1", 1)),
                                    n2=num_txt(pr.get("windings2", 1)),
                                    pol=tr("ia_contexto.trafo_inv" if pr.get("reversed") == 1 else "ia_contexto.trafo_fase")))
                    if e["tipo"] in ("U", "I") and fonte_senoidal(e):   # a fase do Gecko é um atraso: sin(2πft − φ)
                        L.append(tr("ia_contexto.fonte_seno_i") if e["tipo"] == "I" else
                                 tr("ia_contexto.fonte_seno_u", a=ns_[0] if len(ns_) == 2 else "?", b=ns_[1] if len(ns_) == 2 else "?"))
                    if e["tipo"] in ("U", "I") and codigo_par(e, "sourceType") == FONTE_SINAL:   # quem manda é o sinal, não o painel
                        sinal = (e.get("mede") or [""])[0]
                        bloco = bloco_do_sinal(fl, sinal) if sinal else ""
                        L.append(tr("ia_contexto.fonte_sem_sinal") if not sinal else
                                 tr("ia_contexto.fonte_sinal", q="i" if e["tipo"] == "I" else f"v({','.join(ns_) or '?'})", sinal=sinal,
                                    origem=tr("ia_contexto.fonte_sinal_bloco", bloco=bloco) if bloco else ""))
                    nome_painel = e["nome"] if fid == "0" else f"{fl.get('nome')}#{e['nome']}"
                    if visto is not None:
                        visto["ativo"][nome_painel] = 2.0 if e.get("curto") else 1.0 if e.get("ativo", True) else 0.0
                    if e["tipo"] != "SUBCIRCUIT" and n_pars < CONTEXTO_PARAMS_MAX:   # os nomes e valores que o circuito.json usa
                        n_pars += 1
                        linha = params_contexto(e, nome_painel, visto["pecas"] if visto is not None else None)
                        if linha:
                            L.append(linha)
                            tem_uk = tem_uk or "`uK` =" in linha
                    elif e["tipo"] != "SUBCIRCUIT" and n_pars == CONTEXTO_PARAMS_MAX:
                        n_pars += 1
                        L.append(tr("ia_contexto.params_cortado", n=CONTEXTO_PARAMS_MAX))
            outros = [e for e in fl["elementos"] if e["dom"] == "CONTROL" and e["tipo"] not in ("VOLT", "AMP", "TERM", "SCOPE")]
            for e in outros:
                tipo = e.get('nome_tipo') or e['tipo']
                if e["tipo"] == "SIGNAL" and codigo_par(e, "typQuelle") in SIGNAL_FORMAS:   # a forma (o painel a tem como código)
                    tipo += ", " + tr(f"ia_contexto.forma_{SIGNAL_FORMAS[codigo_par(e, 'typQuelle')]}")
                L.append(tr("ia_contexto.bloco_gate", nome=e['nome'], tipo=tipo, alvo=e['mede'][0])
                         if e["tipo"] == "GATE" and e["mede"] and e["mede"][0] else tr("ia_contexto.bloco", nome=e['nome'], tipo=tipo))
                if not nota_signal and e["tipo"] == "SIGNAL" and codigo_par(e, "typQuelle") in SIGNAL_COM_FASE:
                    nota_signal = True                  # uma vez só (uma ponte de tiristores tem seis geradores de pulso)
                    L.append(tr("ia_contexto.signal_fase"))
                if n_blocos <= CONTEXTO_PARAMS_MAX and tem_params(e):   # os valores do bloco (a amplitude do SIGNAL, os ganhos do PI…)
                    n_blocos += 1
                    nome_painel = e["nome"] if fid == "0" else f"{fl.get('nome')}#{e['nome']}"
                    linha = (tr("ia_contexto.blocos_cortado", n=CONTEXTO_PARAMS_MAX) if n_blocos > CONTEXTO_PARAMS_MAX
                             else params_contexto(e, nome_painel, visto["pecas"] if visto is not None else None))
                    if linha:
                        L.append(linha + (tr("ia_contexto.const_do_codigo") if nome_painel in do_codigo and n_blocos <= CONTEXTO_PARAMS_MAX else ""))
        if tem_uk:
            L += ["", tr("ia_contexto.perdas_uk")]
        if ult.get("globais"):                          # as variáveis $ (Parameters do Gecko): a IA pode propor o valor delas
            L += ["", tr("ia_contexto.globais"), ""]
            L += [f"- `{n}` = {num_txt(v)}" for n, v in ult["globais"].items()]
        L.append("")
    L += [tr("ia_contexto.parametros"), ""]
    L += [f"- `p[\"{q['nome']}\"]` = {num_txt(q['valor'])} {q.get('unidade', '')}".rstrip() for q in c["parametros"]] or [tr("ia_contexto.nenhum")]
    L += ["", tr("ia_contexto.acionamentos"), ""]
    L += [f"- t = {num_txt(q['t'])} s: {q['alvo']} = {num_txt(q['valor'])}" for q in c.get("acionamentos") or []] or [tr("ia_contexto.nenhum")]
    if c.get("vivos"):                                  # os controles ao vivo: só para saber (a IA não os propõe)
        L += ["", tr("ia_contexto.vivos"), ""]
        L += [f"- `{q['alvo']}`: {q['tipo']}, {num_txt(q['min'])} … {num_txt(q['max'])} {q.get('unidade', '')}".rstrip()
              + (f", {num_txt(q['largura'])} s" if q["tipo"] == "pulso" else "") for q in c["vivos"]]
        L += ["", tr("ia_contexto.vivos_nota")]
    erros, avisos = verifica_codigo(c["codigo"])
    conf = [] if erros or not ult else confere_codigo(c["codigo"], c["parametros"], c["atuacoes"], [k for _, k in sinais_da_rodada(ult, "controle")], atuadores_disponiveis(ult),
                                                       so_scope=so_scope_de(ult))
    if erros or avisos or conf:
        L += ["", tr("ia_contexto.acusa"), ""]
        L += [tr("ia_contexto.linha", linha=x.get('linha', '?'), msg=x['msg']) for x in list(erros) + list(conf)] + [f"- {a}" for a in avisos]
    if c.get("controladores"):                        # vários controladores: o Claude vê todos e muda pelo controladores.json
        L += ["", tr("ia_contexto.controladores"), ""]
        L += [tr("ia_contexto.controlador_subs" if q["subcircuitos"] else "ia_contexto.controlador", nome=q['nome'], arq=q['arquivo'],
                 le=', '.join(q['medidas']) or '—', escreve=', '.join(q['atuacoes']) or '—', subs=', '.join(q['subcircuitos']))
              for q in c["controladores"]]
        L += [tr("ia_contexto.rede", lat=c.get('rede', {}).get('latencia', 0.0))]
    mods = modulos_de(c)
    erros_m, avisos_m = analisa_modulos(c)
    if mods or erros_m or avisos_m:
        L += ["", tr("ia_contexto.arquivos"), "", tr("ia_contexto.arq_controle")]
        L += [tr("ia_contexto.arq_controlador" if k in arquivos_controladores(c) else "ia_contexto.arq_modulo", arq=k)
              for k in arquivos_de(c) if k != "controle.py"]
        L += [tr("ia_contexto.acusa_arquivo", arq=x['arquivo'], linha=x['linha'], msg=x['msg']) for x in erros_m]
        L += [tr("ia_contexto.avisa", aviso=a) for a in avisos_m]
    if c.get("arquivos"):
        L += ["", tr("ia_contexto.leia_arquivos")]
    L += ["", tr("ia_contexto.codigo"), "", "```python", c["codigo"].rstrip(), "```", ""]
    return "\n".join(L)


# ---- a IA do script (modo script, #258): a mesma IA e o mesmo motor do controle (o login, a sessão, um pedido por vez no
# MaiSim todo, o que ela está fazendo), com a conversa do script ("script:<caminho>"), as regras e o guia do script, e a
# proposta: os .py do projeto que ela mudou ou criou. Nada roda nem é salvo sozinho: Aplicar grava; quem roda é a pessoa.
def _chave_script(nome):
    import modo_script
    return f"script:{modo_script.caminho(nome)}"


def script_conversas_seguem(antigo, novo=None, pasta=False):
    """Renomear ou mover um script (ou uma pasta): a conversa da IA de cada script vai junto, para o caminho novo, como a
    do circuito no Salvar como. Apagar (novo=None): a conversa sai da lista, e um script novo com o mesmo nome começa vazio."""
    import modo_script
    antigo = modo_script.caminho(antigo)
    novo = modo_script.caminho(novo) if novo else None
    pre = f"script:{antigo}"
    with trava_sessoes:
        chaves = [k for k in le_sessoes() if k == pre or pasta and k.startswith(pre + "/")]   # uma pasta: os scripts dela
    for k in chaves:
        if novo:
            claude_muda_chave(k, f"script:{novo}{k[len(pre):]}")
        else:
            claude_esquece(k)


def regras_script(a):
    l = lingua.atual()
    arq = REGRAS / f"regras_script.{l}.md"
    if not arq.is_file():
        l, arq = "pt", REGRAS / "regras_script.pt.md"
    return arq.read_text(encoding="utf-8").removesuffix("\n") + limites_texto(l)   # "a IA do MaiSim": serve para qualquer IA (sem o nome dela)


def script_ia_pede(nome, texto, modelo="", esforco="", ia="claude"):
    import modo_script
    chave = _chave_script(nome)
    ia = str(ia or "claude")
    if ia not in IAS:
        raise ErroMotor(lingua.tr("pedido.ia_desconhecida", ia=ia, ias=", ".join(IAS)))
    a = IAS[ia]
    modelo, esforco = str(modelo or ""), str(esforco or "")
    if modelo not in a.modelos or esforco not in a.esforcos:
        raise ErroMotor(lingua.tr("pedido.modelo_esforco_invalido", modelos=", ".join(m for m in a.modelos if m),
                                  esforcos=", ".join(e for e in a.esforcos if e)))
    texto = str(texto or "").strip()
    if not texto:
        raise ErroMotor(lingua.tr("pedido.vazio"))
    if len(texto) > 20_000:
        raise ErroMotor(lingua.tr("pedido.longo"))
    if not modo_script.arquivo(nome).is_file():
        raise ErroMotor(lingua.tr("script.nao_achei", nome=modo_script.caminho(nome)))
    if not a.instalado():
        raise ErroMotor(lingua.tr("login.claude_nao_instalado") if ia == "claude" else lingua.tr("pedido.ferramenta_nao_instalada", ia=a.nome))
    ia_logada(a)
    vez = uuid.uuid4().hex
    with trava_claude:                                   # um pedido por vez no MaiSim todo (o do circuito também)
        if claude_pedido.get("andamento"):
            raise ErroMotor(lingua.tr("pedido.em_andamento", ia=(IAS.get(claude_pedido.get('ia')) or a).nome))
        claude_pedido.clear()
        claude_pedido.update(proc=None, vez=vez, andamento=True, desde=time.time(), pedido=texto, eventos=[], fala="", resposta=None,
                             proposta=None, erro=None, gasto=None, negados=[], modelo=None, anexos=[], ia=ia, auto=None,
                             script=modo_script.caminho(nome))
    try:
        _chave, conv, pasta = conversa_de(chave)
        antes = modo_script.monta_conversa(nome, pasta)
        _base, rel, _topo = modo_script.projeto(nome)
        prompt = texto + "\n\n" + lingua.tr("script.ia_nota", arq=rel)
        return _claude_lanca(prompt, antes, 0.0, vez, chave, conv, pasta, [], "", modelo, esforco, ia,
                             regras_script(a), ("**/*.py",))
    except Exception as e:
        with trava_claude:
            if claude_pedido.get("vez") == vez:
                claude_pedido.update(andamento=False, erro=lingua.tr("pedido.nao_comecou", erro=e))
        raise


def script_ia_estado(nome):
    """O que a página do script vê: a conversa dele e, se o pedido de agora (ou o último) é dele, o andamento e a proposta;
    se a IA está noutro lugar, só que está ocupada (e onde)."""
    chave = _chave_script(nome)
    _c, conv, _p = conversa_de(chave)
    with trava_claude:
        p = {k: v for k, v in claude_pedido.items() if k not in ("proc", "lancado")}
    meu = p.get("circuito") == chave or (p.get("script") and f"script:{p['script']}" == chave)
    hist = [dict({k: v for k, v in x.items() if k != "mudanca"}, i=i) for i, x in enumerate(historico(conv["id"]))][-30:]
    out = {"historico": hist, "iniciada": conv["iniciada"], "pedido": p if meu else None,
           "ocupada_noutro": bool(p.get("andamento") and not meu),
           "onde": (p.get("circuito") or "").removeprefix("script:") if p.get("andamento") and not meu else ""}
    if meu and p.get("andamento") and p.get("desde"):
        out["pedido"]["decorrido"] = round(time.time() - p["desde"], 1)
    return out


def script_ia_nova(nome):
    chave = _chave_script(nome)
    with trava_claude:
        meu = claude_pedido.get("circuito") == chave or f"script:{claude_pedido.get('script')}" == chave
    if meu:
        claude_para()
        with trava_claude:
            claude_pedido.clear()
    conversa_de(chave, nova=True)
    return script_ia_estado(nome)


def script_ia_aplica(nome, recusados=()):
    """Grava a proposta guardada no servidor (nunca a da página) nos seus scripts, só dentro do projeto do script; os
    arquivos recusados no Revisar ficam como estão (todos recusados: nada a aplicar)."""
    import modo_script
    chave = _chave_script(nome)
    with trava_claude:
        prop = claude_pedido.get("proposta")
        if claude_pedido.get("andamento") or not prop or prop.get("tipo") != "script" or f"script:{prop.get('script')}" != chave \
                or not prop.get("mudou") or claude_pedido.get("aplicada"):
            raise ErroMotor(lingua.tr("script.ia_nada"))
        recusados = [str(x) for x in (recusados or []) if isinstance(x, str)]
        if not set(prop.get("arquivos", {})) - set(recusados):
            raise ErroMotor(lingua.tr("script.ia_nada"))
        r = modo_script.aplica(nome, prop, recusados)
        claude_pedido["aplicada"] = True
        pasta = claude_pedido.get("pasta")
    if pasta:                                            # a conversa: a última resposta foi aplicada
        h = historico(pasta)
        if h:
            h[-1]["aplicada"] = True
            grava_historico(pasta, h)
    return r


def script_ia_descarta(nome):
    chave = _chave_script(nome)
    with trava_claude:
        if not claude_pedido.get("andamento") and f"script:{claude_pedido.get('script')}" == chave:
            claude_pedido["proposta"] = None
            claude_pedido["aplicada"] = False
    return script_ia_estado(nome)


def claude_pedido_estado():
    """O que a tela vê do pedido (sem o processo), a conversa do circuito aberto e o uso guardado."""
    chave, conv, pasta = conversa_atual()
    with trava_claude:
        out = {k: v for k, v in claude_pedido.items() if k not in ("proc", "lancado")}   # lancado: os argumentos (para tentar de novo)
    hist = [dict({k: v for k, v in x.items() if k != "mudanca"}, i=i) for i, x in enumerate(historico(conv["id"]))][-30:]   # a mudança: à parte (/claude/mudanca)
    usados = []
    for cid in conv.get("contextos") or []:
        m = contextos.meta(CONTEXTOS, cid)
        if m:                                            # apagado da biblioteca: some da conversa
            usados.append({"id": cid, "titulo": m.get("titulo", cid), "desta": m.get("conversa") == conv["id"]})   # desta: salvo desta conversa (não junta)
    out["conversa"] = {"circuito": chave, "iniciada": conv["iniciada"], "anexos": lista_anexos(pasta), "historico": hist, "contextos": usados}
    out["outro_circuito"] = bool(out.get("circuito") and out["circuito"] != chave)
    if out.get("andamento") and out.get("desde"):        # o tempo do pedido medido aqui: o relógio do WSL e o do navegador (Windows)
        out["decorrido"] = round(time.time() - out["desde"], 1)   # podem diferir de minutos (o contador saía negativo: "-120 s")
    out["uso"] = uso_montado(uso_cache["v"])
    return out


# o modelo e o esforço escolhidos na tela (pedido de Marcelo, 19/10: "escolher o modelo antes de enviar, até para controle
# de consumo"): os apelidos do `claude --model` e os níveis de `--effort`; vazio = o padrão da conta
MODELOS_CLAUDE, ESFORCOS_CLAUDE = CLAUDE.modelos, CLAUDE.esforcos     # os de cada IA: IAS[id].modelos / .esforcos


AUTONOMO_MAX = 20                                       # voltas do modo autônomo por pedido

# o lembrete do formato, no fim de cada pedido (Marcelo, 20/10: numa conversa longa o Claude do MaiSim seguia o costume das
# respostas antigas — as leis do artigo numa tabela, em crases — mesmo com a regra no prompt de sistema): lingua.tr("ia.lembrete_formato"),
# que termina com o idioma da resposta (a conversa retomada depois de trocar o idioma segue o novo)


def claude_pede(texto, dt, tfim, modelo="", esforco="", autonomo=0, ia="claude"):
    """Começa um pedido (um por vez): reescreve a pasta da conversa com o estado atual e roda o `claude` restrito.
    autonomo = N > 0: o modo em que o MaiSim simula cada versão proposta (sem aplicar) e chama o Claude de novo com o resumo,
    até ele dizer [PRONTO] ou acabarem as N rodadas (Marcelo, 19/10: "ter os dois já pode ser vantagem")."""
    modelo, esforco = str(modelo or ""), str(esforco or "")
    try:
        autonomo = int(autonomo or 0)
    except (TypeError, ValueError):
        raise ErroMotor(lingua.tr("pedido.autonomo_numero"))
    if not 0 <= autonomo <= AUTONOMO_MAX:
        raise ErroMotor(lingua.tr("pedido.autonomo_faixa", max=AUTONOMO_MAX))
    ia = str(ia or "claude")
    if ia not in IAS:
        raise ErroMotor(lingua.tr("pedido.ia_desconhecida", ia=ia, ias=", ".join(IAS)))
    a = IAS[ia]
    if modelo not in a.modelos or esforco not in a.esforcos:
        raise ErroMotor(lingua.tr("pedido.modelo_esforco_invalido", modelos=", ".join(m for m in a.modelos if m),
                                  esforcos=", ".join(e for e in a.esforcos if e)))
    texto = str(texto or "").strip()
    if not texto:
        raise ErroMotor(lingua.tr("pedido.vazio"))
    if len(texto) > 20_000:
        raise ErroMotor(lingua.tr("pedido.longo"))
    if not (dt > 0) or not (tfim > 0):
        raise ErroMotor(lingua.tr("pedido.dt_tfim"))
    if autonomo:                                         # o autônomo roda o código: o de outra pessoa, só confirmado (antes de começar)
        confere_de_fora(le_controle())
    if not a.instalado():
        raise ErroMotor(lingua.tr("login.claude_nao_instalado") if ia == "claude" else lingua.tr("pedido.ferramenta_nao_instalada", ia=a.nome))
    ia_logada(a)
    vez = uuid.uuid4().hex
    with trava_claude:                                   # reserva já: um segundo pedido junto é recusado aqui
        if claude_pedido.get("andamento"):
            raise ErroMotor(lingua.tr("pedido.em_andamento", ia=(IAS.get(claude_pedido.get('ia')) or a).nome))
        claude_pedido.clear()
        claude_pedido.update(proc=None, vez=vez, andamento=True, desde=time.time(), pedido=texto, eventos=[], fala="", resposta=None,
                             proposta=None, erro=None, gasto=None, negados=[], modelo=None, anexos=[], ia=ia,
                             auto={"max": autonomo, "feitas": 0, "dt": dt, "tfim": tfim, "modelo": modelo, "esforco": esforco, "ia": ia} if autonomo else None)
    try:
        return _claude_comeca(texto, dt, tfim, vez, modelo, esforco, ia)
    except Exception as e:
        with trava_claude:
            if claude_pedido.get("vez") == vez:
                claude_pedido.update(andamento=False, erro=lingua.tr("pedido.nao_comecou", erro=e))
        raise


def guia_controle():
    """O guia do controle no idioma do pedido (GUIA_CONTROLE.en.md em inglês)."""
    return AQUI / ("GUIA_CONTROLE.en.md" if lingua.atual() == "en" else "GUIA_CONTROLE.md")


def _claude_comeca(texto, dt, tfim, vez, modelo="", esforco="", ia="claude"):
    c = le_controle()
    chave, conv, pasta = conversa_atual()
    for f in pasta.iterdir():                            # o estado atual (os anexos ficam)
        if f.is_file():
            f.unlink()
    (pasta / "controle.py").write_text(c["codigo"])
    for arq_py, cod in (c.get("arquivos") or {}).items():   # os módulos e os outros controladores (etapa B: ele edita e cria)
        if ARQ_PY.match(arq_py):
            (pasta / arq_py).write_text(cod)
    # o controle em C: o controle.c (o modelo, se ainda não há: a IA o edita), os .c/.h dele, o maisim_sinais.h gerado do
    # painel (os índices M_/P_/U_) e o maisim_controle.h (o contrato) — só para ler
    arqs_c = dict((c.get("c") or {}).get("arquivos") or {})
    for arq_c, cod in ({"controle.c": modelo_c()} | arqs_c).items():
        if ARQ_C.match(str(arq_c)):                      # só um nome simples vira arquivo (como os .py acima)
            (pasta / arq_c).write_text(cod)
    try:
        (pasta / "maisim_sinais.h").write_text(sinais_c.gera_sinais_h(sinais_do_c(c, editor.get("ultimo"))))
    except sinais_c.NomeRepetido:
        pass
    shutil.copyfile(Path(sinais_c.DIR_C) / "maisim_controle.h", pasta / "maisim_controle.h")
    (pasta / "parametros.json").write_text(json.dumps(c["parametros"], ensure_ascii=False, indent=1) + "\n")
    (pasta / "acionamentos.json").write_text(json.dumps(c.get("acionamentos") or [], ensure_ascii=False, indent=1) + "\n")
    (pasta / "controladores.json").write_text(json.dumps({"controladores": c.get("controladores") or [], "rede": c.get("rede") or {"latencia": 0.0}},
                                                         ensure_ascii=False, indent=1) + "\n")
    (pasta / "circuito.json").write_text(json.dumps(CIRCUITO_VAZIO, ensure_ascii=False, indent=1) + "\n")   # a IA preenche (só valores)
    memoria = le_memoria()
    (pasta / "memoria.md").write_text(memoria)
    visto = {}
    (pasta / "CONTEXTO.md").write_text(claude_contexto(c, dt, tfim, visto))
    circuito_visto[str(pasta)] = visto
    shutil.copyfile(guia_controle(), pasta / "GUIA_CONTROLE.md")   # o guia no idioma do pedido, com o nome de sempre
    ult = resumo_rodada.ultima(RODADAS, circuito_aberto())   # os "olhos": o resumo da rodada mais nova deste circuito
    tem_rodada = bool(ult) and resumo_rodada.copia_para(ult, pasta)
    anexos = [a["nome"] for a in lista_anexos(pasta)]
    vistos = set(conv.get("anexos_vistos") or [])
    nota = [lingua.tr("ia.nota_inicio")]
    if tem_rodada:
        nota.append(lingua.tr("ia.nota_rodada", rodada=ult.name))
    else:
        resumo_rodada.copia_para(Path("/nao/existe"), pasta)   # tira o que houver de uma rodada velha
    if anexos:
        nota.append(lingua.tr("ia.nota_anexos", lista=", ".join(lingua.tr("ia.nota_anexo_novo", nome=a) if a not in vistos else f"anexos/{a}"
                                                                for a in anexos)))
    usados = contextos.poe_na_conversa(CONTEXTOS, conv.get("contextos") or [], pasta)
    if usados:
        nota.append(lingua.tr("ia.nota_contextos", lista=", ".join(f"contextos/{u['id']}/contexto.md ({u['titulo']})" for u in usados)))
    # a conversa até aqui no registro do MaiSim (de qualquer IA): CONVERSA.md, citado quando esta IA não a viu — trocou de IA
    # no meio da conversa, ou a sessão dela não existe (etapa 2 do hub de IA)
    hist = historico(conv["id"])
    if hist:
        (pasta / "CONVERSA.md").write_text(contextos.conversa_md(hist, lingua.tr("ia.esta_conversa")))
        ultima = next((h.get("ia") or "claude" for h in reversed(hist) if h.get("resposta") or h.get("fala")), ia)
        if ultima != ia or not IAS[ia].sessao_existe(sessao_da_ia(chave, conv, ia)):
            nota.append(lingua.tr("ia.nota_conversa"))
    prompt = lingua.tr("ia.pedido_usuario", texto=texto, nota=" ".join(nota), lembrete=lingua.tr("ia.lembrete_formato"))
    with trava_claude:
        if claude_pedido.get("auto") is not None:
            claude_pedido["auto"]["conv"] = conv["id"]
    return _claude_lanca(prompt, c, dt, vez, chave, conv, pasta, anexos, memoria, modelo, esforco, ia)


def sessao_da_ia(chave, conv, ia):
    """A sessão de cada IA na conversa: a do Claude é o próprio id da conversa (o nome da pasta, como sempre foi); a de
    outra IA fica em sessoes.json (conv["sessoes"][ia]), criada no 1º pedido dela — cada IA retoma a sua quando volta."""
    if ia == "claude":
        return conv["id"]
    with trava_sessoes:
        d = le_sessoes()
        v = d.get(chave)
        if not v or v.get("id") != conv["id"]:
            return str(uuid.uuid4())
        s = v.setdefault("sessoes", {})
        if not re.fullmatch(r"[0-9A-Za-z_-]{8,80}", str(s.get(ia, ""))):   # um uuid do MaiSim, ou o id que a IA deu
            s[ia] = str(uuid.uuid4())
            grava_sessoes(d)
        return s[ia]


def guarda_sessao_da_ia(chave, conv_id, ia, sid):
    """A IA que dá ela mesma o id da sessão (o id da conversa dela): o MaiSim guarda o que ela devolveu, para retomar."""
    if ia == "claude" or not re.fullmatch(r"[0-9A-Za-z_-]{8,80}", str(sid or "")):
        return
    with trava_sessoes:
        d = le_sessoes()
        v = d.get(chave)
        if v and v.get("id") == conv_id and v.setdefault("sessoes", {}).get(ia) != sid:
            v["sessoes"][ia] = sid
            grava_sessoes(d)


def regras_da(a):
    """As regras do MaiSim para a IA, no idioma do pedido (as mesmas para todas; só o nome dela no começo)."""
    r, l = regras_texto()
    with lingua.com(l):                                 # a frase do nome no idioma das regras que vieram (sem o .en.md, as pt)
        r = r if a.id == "claude" else r.replace(lingua.tr("ia.voce_claude"), lingua.tr("ia.voce_ia", nome=a.nome), 1)
    return r + limites_texto(l)


def _claude_lanca(prompt, c, dt, vez, chave, conv, pasta, anexos, memoria, modelo="", esforco="", ia="claude", regras=None, editaveis=None):
    """Roda a IA (ia/) restrita na pasta da conversa (retomando a sessão dela se existe) e acompanha em segundo plano.
    regras e editaveis: os da IA do script (senão, os do controle)."""
    a = IAS[ia]
    sid = sessao_da_ia(chave, conv, ia)
    try:
        cmd = a.comando(prompt, sid, a.sessao_existe(sid), regras if regras is not None else regras_da(a), modelo, esforco,
                        CLAUDE_PASSOS, EDITAVEIS if editaveis is None else editaveis, pasta=pasta)
    except ValueError as e:                              # a IA não garante as restrições: não roda
        raise ErroMotor(str(e))
    with trava_cli:                                      # espera um `auth status` ou `/usage` que já esteja rodando
        limpa_trava_login(ia=a)
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace",   # um byte fora do UTF-8 não derruba quem acompanha a saída
                                cwd=str(pasta), env=a.ambiente(), **processos.GRUPO)
    with trava_claude:
        nosso = claude_pedido.get("vez") == vez and claude_pedido.get("andamento")
        if nosso:
            claude_pedido.update(proc=proc, circuito=chave, pasta=pasta.name, anexos=anexos,
                                 lancado=(prompt, c, dt, vez, chave, conv, pasta, anexos, memoria, modelo, esforco, ia, regras, editaveis))
    if not nosso:                                        # parado enquanto preparava
        try:
            processos.encerra(proc.pid)
        except OSError:
            pass
        return claude_pedido_estado()
    lingua.thread(_acompanha_claude, proc, c, dt, chave, pasta, anexos, memoria, ia).start()
    return claude_pedido_estado()


def _linha_do_erro(txt):
    """A linha que diz o erro na saída de erro de uma ferramenta: não a última da pilha ("at …", Marcelo 21/10: um pedido
    mostrou só "at process.processTicksAndRejections…") nem as chaves de um objeto impresso."""
    linhas = [x.strip() for x in (txt or "").splitlines() if x.strip()]
    uteis = [x for x in linhas if not x.startswith("at ") and not re.fullmatch(r"[\[\]{}(),]+", x)]
    com_erro = [x for x in uteis if re.search(r"(?i)\berror\b|Error:|erro", x)]
    return ((com_erro or uteis or [""])[-1])[:400]


def _evento_ferramenta(nome, ent):
    arq = Path(str(ent.get("file_path") or ent.get("path") or ent.get("pattern") or "")).name
    chave = {"Read": "pedido.ev_lendo", "Edit": "pedido.ev_editando", "Write": "pedido.ev_escrevendo", "Glob": "pedido.ev_procurando_arquivos",
             "Grep": "pedido.ev_procurando"}.get(nome)
    return lingua.tr(chave, arq=arq, padrao=ent.get('pattern', '')) if chave else nome


def _acompanha_claude(proc, antes, dt, chave, pasta, anexos, memoria="", ia="claude"):
    """Lê a saída da IA (traduzida pela peça dela em eventos comuns: o que ela está fazendo, a resposta, o gasto); no fim,
    monta a proposta."""
    a = IAS.get(ia) or CLAUDE
    prazo = threading.Timer(CLAUDE_PRAZO, lambda: (processos.encerra(proc.pid) if proc.poll() is None else None))
    prazo.daemon = True
    prazo.start()
    resultado, erro_txt, est = None, "", {}             # est: o estado desta chamada, para a peça da IA (ia/)
    try:
        for linha in proc.stdout:
            try:
                ev = json.loads(linha)
            except ValueError:
                continue
            with trava_claude:
                if claude_pedido.get("proc") is not proc:
                    break
                for e in a.traduz(ev, est):
                    t = e["tipo"]
                    if t == "inicio":
                        claude_pedido["modelo"] = e.get("modelo")
                    elif t == "texto":
                        claude_pedido["fala"] = (claude_pedido["fala"] + "\n\n" + e["texto"]).strip()[-6000:]
                    elif t == "ferramenta":
                        claude_pedido["eventos"] = (claude_pedido["eventos"] + [_evento_ferramenta(e.get("nome"), e.get("entrada") or {})])[-40:]
                    elif t == "recusa":
                        claude_pedido["eventos"] = (claude_pedido["eventos"] + [lingua.tr("pedido.ev_recusado", msg=e['msg'][:160])])[-40:]
                    elif t == "resultado":
                        resultado = e
                        if e.get("modelo"):                  # o que respondeu de fato (a IA pode começar no "auto")
                            claude_pedido["modelo"] = e["modelo"]
        if resultado and resultado.get("sessao"):            # a sessão que a IA criou (se ela der o id): para retomar
            guarda_sessao_da_ia(chave, pasta.name, ia, resultado["sessao"])
        erro_txt = proc.stderr.read()[-2000:] if proc.stderr else ""
        proc.wait(timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        erro_txt = str(e)
    finally:
        prazo.cancel()
    proposta, erro, erro_no_texto = None, None, False
    if resultado is None:
        erro = a.erro_conhecido(erro_txt) or _linha_do_erro(erro_txt) or lingua.tr("pedido.ia_parou", ia=a.nome, saida=proc.returncode)
    elif not resultado["erro"] and not resultado.get("texto") and a.erro_conhecido(erro_txt):
        erro = a.erro_conhecido(erro_txt)               # terminou "bem" mas sem resposta: parou numa permissão negada
    else:
        if resultado["erro"]:                          # erros de execução vêm em "erros" (sem texto); erro da API, no texto
            bruto = str(resultado.get("texto") or "; ".join(resultado.get("erros") or []) or resultado.get("subtipo") or "erro")[:600]
            erro = a.erro_conhecido(bruto) or bruto      # o que a IA sabe explicar (sem saldo, chave recusada…) em vez do cru
            erro_no_texto = bool(resultado.get("texto"))  # o erro da API já é o texto falado: não aparece duas vezes
            if resultado.get("limite_passos"):
                erro = lingua.tr("pedido.limite_passos", ia=a.nome, n=CLAUDE_PASSOS)
        try:
            with trava_claude:
                script = claude_pedido.get("script") if claude_pedido.get("proc") is proc else None
            if script:                                     # a IA do script: os .py do projeto que ela mudou ou criou
                import modo_script
                proposta = modo_script.proposta(pasta, antes, script)
            else:
                proposta = claude_proposta(pasta, antes, dt, chave, memoria)
        except Exception as e:                         # a proposta é só leitura de arquivos e teste: não derruba o servidor
            proposta = {"erro": lingua.tr("pedido.proposta_falhou", erro=e)}
        if resultado["erro"] and not proposta.get("mudou"):
            proposta = None                            # deu erro sem mexer em nada: não há proposta (com mudança parcial, há)
    if erro and a.erro_passageiro(erro):                 # passageiro: outro processo renovava o login — tenta de novo, uma vez
        with trava_claude:
            lanc = claude_pedido.get("lancado")
            if claude_pedido.get("proc") is proc and lanc and not claude_pedido.get("tentou_de_novo"):
                claude_pedido.update(proc=None, tentou_de_novo=True,
                                     eventos=(claude_pedido.get("eventos") or []) + [lingua.tr("pedido.ev_login_renovando")])
                lingua.thread(lambda: (time.sleep(5), _claude_lanca(*lanc))).start()
                return
    uso = (resultado or {}).get("uso") or {}
    gasto = None if resultado is None else {
        "turnos": resultado.get("turnos"), "segundos": round((resultado.get("ms") or 0) / 1000, 1),
        "entrada": int(uso.get("entrada") or 0), "saida": int(uso.get("saida") or 0), "custo_estimado": resultado.get("custo")}
    resposta = resultado.get("texto") if resultado and not resultado["erro"] else None
    with trava_claude:                                       # tudo gravado antes de a tela saber que terminou
        if claude_pedido.get("proc") is not proc:           # parado (ou outro pedido começou): não mexe
            return
        h = historico(pasta.name)                            # a conversa, para a tela
        h.append({"quando": time.time(), "pedido": claude_pedido.get("pedido"), "anexos": anexos, "resposta": resposta,
                  "fala": None if resposta or erro_no_texto else claude_pedido.get("fala"), "erro": erro, "gasto": gasto, "modelo": claude_pedido.get("modelo"),
                  "mudou": bool(proposta and proposta.get("mudou")), "aplicada": False, "ia": ia})
        grava_historico(pasta.name, h)
        if resultado is not None:                            # a conversa começou: os anexos de agora não são mais novos
            marca_iniciada(pasta.name, anexos)
        auto = claude_pedido.get("auto")                     # o modo autônomo: simula esta versão e chama de novo?
        motivo_fim = None
        segue = bool(auto) and bool(resultado) and bool(resultado.get("limite_passos")) and auto.get("seguidas", 0) < 3
        if auto and not segue:
            if erro or not proposta:
                motivo_fim = lingua.tr("pedido.fim_sem_versao", ia=a.nome) if not erro else None
            elif "[PRONTO]" in (resposta or ""):
                motivo_fim = lingua.tr("pedido.fim_pronto", ia=a.nome)
            elif not proposta.get("mudou"):
                motivo_fim = lingua.tr("pedido.fim_sem_mudanca", ia=a.nome)
            elif proposta.get("erro") or proposta.get("erros"):
                motivo_fim = lingua.tr("pedido.fim_versao_com_erros")
            elif auto["feitas"] >= auto["max"]:
                motivo_fim = lingua.tr("pedido.fim_rodadas_acabaram", n=auto['max'])
            if motivo_fim:
                auto["fim"] = motivo_fim
        continua = bool(auto) and not motivo_fim and (segue or not erro)
        if continua and segue:                               # chegou ao limite de passos: continua de onde parou (sem simular)
            auto["seguidas"] = auto.get("seguidas", 0) + 1
            claude_pedido["eventos"] = (claude_pedido["eventos"] + [lingua.tr("pedido.ev_limite_continua", n=CLAUDE_PASSOS)])[-40:]
        elif continua:
            auto["feitas"] += 1
            auto["seguidas"] = 0
            claude_pedido["eventos"] = (claude_pedido["eventos"] + [lingua.tr("pedido.ev_simulando", k=auto['feitas'], n=auto['max'])])[-40:]
        claude_pedido.update(proc=None, andamento=continua, resposta=resposta, proposta=proposta, erro=erro, gasto=gasto,
                             negados=[f"{d.get('nome')} {json.dumps(d.get('entrada') or {}, ensure_ascii=False)[:120]}"
                                      for d in (resultado or {}).get("negados") or []][:10])
        vez = claude_pedido.get("vez")
    if continua:
        lingua.thread(_claude_continua if segue else _claude_volta_autonoma, antes, dt, chave, pasta, memoria, vez).start()
    try:
        claude_uso(forca=True)                               # o uso depois do pedido
    except Exception:
        pass


def _claude_continua(antes, dt, chave, pasta, memoria, vez):
    """Modo autônomo: a chamada chegou ao limite de passos no meio da versão — chama de novo, na mesma conversa, para
    terminar de onde parou (os arquivos da pasta estão como ele deixou); o MaiSim simula quando ele terminar."""
    with trava_claude:
        if claude_pedido.get("vez") != vez or not claude_pedido.get("andamento"):
            return
        auto = dict(claude_pedido.get("auto") or {})
        claude_pedido.update(pedido=lingua.tr("pedido.auto_continua"), fala="", resposta=None)
    prompt = lingua.tr("ia.prompt_continua", n=CLAUDE_PASSOS, lembrete=lingua.tr("ia.lembrete_formato"))
    _, conv, _ = conversa_atual()
    try:
        _claude_lanca(prompt, antes, dt, vez, chave, conv, pasta, [], memoria, auto.get("modelo", ""), auto.get("esforco", ""), auto.get("ia", "claude"))
    except Exception as e:
        with trava_claude:
            if claude_pedido.get("vez") == vez:
                claude_pedido.update(andamento=False, erro=lingua.tr("pedido.auto_parou_chamar", erro=e))


def _claude_volta_autonoma(antes, dt, chave, pasta, memoria, vez):
    """Uma volta do modo autônomo: simula a versão proposta (sem aplicar: o controle do usuário não muda), põe o resumo na
    pasta do Claude e o chama de novo na mesma conversa. Quem roda o código é o MaiSim, no mesmo processo à parte do
    "testar"; o Claude continua só com Read/Edit/Write nos arquivos da pasta."""
    def vivo():
        with trava_claude:
            return claude_pedido.get("vez") == vez and claude_pedido.get("andamento")

    def fim(motivo, erro=None):
        with trava_claude:
            if claude_pedido.get("vez") != vez:
                return
            if claude_pedido.get("auto"):
                claude_pedido["auto"]["fim"] = motivo
            claude_pedido.update(andamento=False, **({"erro": erro} if erro else {}))
            claude_pedido["eventos"] = (claude_pedido["eventos"] + [motivo])[-40:]

    with trava_claude:
        auto = dict(claude_pedido.get("auto") or {})
        p = dict(claude_pedido.get("proposta") or {})
    i, nome = auto["feitas"], f"Claude_{auto['feitas']}"
    c = dict(le_controle(), ativo=True, codigo=p["codigo"], parametros=p["parametros"], acionamentos=p["acionamentos"],
             atuacoes=p.get("atuacoes") or [])
    if p.get("controladores") is not None:
        c.update(controladores=p["controladores"], rede=p.get("rede") or c.get("rede"))
    if p.get("arquivos") is not None:
        arquivos_da_proposta(c, p)
    try:
        rodar({"dt": auto["dt"], "tfim": auto["tfim"], "nome": nome, "amostras": 2500}, ctl_de_fora=c)
    except Exception as e:
        fim(lingua.tr("pedido.auto_parou_rodada", i=i, erro=e), erro=lingua.tr("pedido.rodada_nao_comecou", i=i, erro=e))
        return
    while rodada.get("estado") in ("preparando", "rodando", "pausada"):
        if not vivo() and rodada.get("nome") == nome:    # parado pelo usuário: para a rodada também
            controle_rodada["parar"].set()
        time.sleep(0.3)
    if not vivo():
        return
    est = rodada.get("estado")
    pasta_r = (RAIZ / rodada["arquivo"]).parent if rodada.get("arquivo") and rodada.get("nome") == nome else None
    tem = bool(pasta_r) and resumo_rodada.copia_para(pasta_r, pasta)
    with trava_claude:
        if claude_pedido.get("vez") != vez:
            return
        claude_pedido["eventos"] = (claude_pedido["eventos"] + [lingua.tr("pedido.ev_rodada", i=i, estado=est)
                                                                 + (f" ({rodada.get('erro')})" if rodada.get("erro") else "")])[-40:]
        claude_pedido.update(pedido=lingua.tr("pedido.auto_resultado", i=i, n=auto['max']), fala="", resposta=None)
    est_l = resumo_rodada.estado_txt(est)            # em inglês, "finished"…; em português, a palavra de sempre
    estado_txt = lingua.tr("ia.prompt_rodada_erro", estado=est_l, erro=rodada.get("erro")) if rodada.get("erro") else est_l
    prompt = lingua.tr("ia.prompt_rodada", i=i, n=auto["max"], estado=estado_txt,
                       resumo=lingua.tr("ia.prompt_rodada_tem_resumo" if tem else "ia.prompt_rodada_sem_resumo"),
                       lembrete=lingua.tr("ia.lembrete_formato"))
    _, conv, _ = conversa_atual()
    try:
        _claude_lanca(prompt, antes, dt, vez, chave, conv, pasta, [], memoria, auto.get("modelo", ""), auto.get("esforco", ""), auto.get("ia", "claude"))
    except Exception as e:
        fim(lingua.tr("pedido.auto_parou_chamar", erro=e), erro=str(e))


def chaves_devolvidas(codigo, modulos=()):
    """As chaves de texto que passo() escreve (leitura do código, sem executar): as dos dicionários literais ({"x": …}),
    de dict(x=…) e de u["x"] = …, no passo() do controle e no dos módulos. Com o fluxo leitura → controle → escrita, o
    controle monta u = {…} e devolve escrita.passo(u, …), sem dicionário literal no return — só o return {…} (como era
    até 19/10) não achava nada e as atuações ficavam sem marcar (achado de Marcelo: "não é atuação marcada" no testar).
    Quem chama cruza com os atuadores do circuito: uma chave que não é atuador não conta."""
    import ast
    out = set()
    for cod in (codigo, *modulos):
        try:
            arvore = ast.parse(cod)
        except (SyntaxError, ValueError):
            continue
        for fn in arvore.body:
            if not (isinstance(fn, ast.FunctionDef) and fn.name == "passo"):
                continue
            for no in ast.walk(fn):
                if isinstance(no, ast.Dict):
                    out.update(k.value for k in no.keys if isinstance(k, ast.Constant) and isinstance(k.value, str))
                elif isinstance(no, ast.Call) and isinstance(no.func, ast.Name) and no.func.id == "dict":
                    out.update(k.arg for k in no.keywords if k.arg)
                elif isinstance(no, ast.Subscript) and isinstance(no.ctx, ast.Store) and isinstance(no.slice, ast.Constant) \
                        and isinstance(no.slice.value, str):
                    out.add(no.slice.value)
    return out


# a IA propõe valores do circuito (Marcelo, 02/11: o retificador com ΔV ≤ 10 % — ela explica com as contas e propõe
# C.1 · C: 100 µF → 820 µF): circuito.json na pasta do pedido, só valores de componentes e de variáveis $ que já existem —
# nada de pôr, tirar, religar ou renomear. O MaiSim confere cada item com o circuito aberto (o que o painel lê do Gecko) e a
# tela mostra de → para; só vale quando o usuário aplica, como uma edição do editor (o desfazer volta).
CIRCUITO_VAZIO = {"pecas": [], "globais": {}}
CIRCUITO_MAX = 200                                   # mudanças por proposta (o lote do editor aceita 400)
# os valores do circuito que a IA leu no começo de cada pedido (pela pasta dele): o "de" da proposta é o que ela viu; se a
# pessoa mexeu no circuito enquanto a IA trabalhava, o valor de agora é outro e o Aplicar pergunta antes de passar por cima
circuito_visto = {}
PARS_DESENHO = {"blocksizex", "blocksizey", "worksheetsizex", "worksheetsizey", "terminallocation"}   # do desenho, não do circuito
CONTEXTO_PARAMS_MAX = 150                            # componentes com os parâmetros do painel no CONTEXTO.md (cada um pergunta ao Gecko)


def elemento_do_circuito(ult, nome):
    """O componente pelo nome que o editor usa: "C.1" na folha principal, "<subcircuito>#C.1" dentro de um subcircuito."""
    fol, _, el = str(nome).rpartition("#")
    fl = (ult["folhas"].get("0") if not fol else
          next((f for k, f in ult["folhas"].items() if k != "0" and f.get("nome") == fol), None))
    return next((e for e in (fl or {}).get("elementos", []) if e["nome"] == el), None)


def _numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def circuito_proposto(pasta, ult):
    """O circuito.json conferido: ([{peca, parametro, de, para, unidade, motivo}], [{nome, de, para}], avisos). O item que
    não confere sai, com um aviso: componente ou parâmetro que não existe, valor que não é número, parâmetro do desenho ou
    que vem de uma variável $ (aí quem muda é a variável), variável que não existe (a IA não cria variáveis)."""
    tr = lingua.tr
    try:
        cj = json.loads((pasta / "circuito.json").read_text())
    except OSError:
        return [], [], []
    except ValueError as e:
        return [], [], [tr("pedido.circuito_json", erro=e)]
    if not isinstance(cj, dict) or not isinstance(cj.get("pecas", []), list) or not isinstance(cj.get("globais", {}), dict):
        return [], [], [tr("pedido.circuito_formato")]
    itens, globs = cj.get("pecas", []), cj.get("globais", {})
    if not itens and not globs:
        return [], [], []
    if not ult:                                          # outro circuito aberto no meio: os nomes não são os do pedido
        return [], [], [tr("pedido.circuito_outro")]
    avisos = [tr("pedido.circuito_muitos", n=CIRCUITO_MAX)] if len(itens) + len(globs) > CIRCUITO_MAX else []
    pecas, lidos, visto = {}, {}, circuito_visto.get(str(pasta)) or {}
    for i, q in enumerate(itens[:CIRCUITO_MAX]):
        if not isinstance(q, dict) or not isinstance(q.get("peca"), str) or not isinstance(q.get("parametro"), str):
            avisos.append(tr("pedido.circuito_item", i=i + 1))
            continue
        nome, par, valor = q["peca"].strip(), q["parametro"].strip(), q.get("valor")
        e = elemento_do_circuito(ult, nome) if NOME.match(nome) else None
        if not e or e["tipo"] in ("TERM", "SUBCIRCUIT"):
            avisos.append(tr("pedido.circuito_sem_peca", peca=nome))
            continue
        if not _numero(valor):
            avisos.append(tr("pedido.circuito_valor", peca=nome, parametro=par))
            continue
        if par == "enabled":                             # o "desativar" do painel: 1 ativo, 0 desativado (2, em curto, fica de fora)
            if valor not in (0, 1):
                avisos.append(tr("pedido.circuito_enabled", peca=nome))
                continue
            de, un = (2.0 if e.get("curto") else 1.0 if e.get("ativo", True) else 0.0), ""
            de = (visto.get("ativo") or {}).get(nome, de)   # o que a IA viu (mudou no meio: o Aplicar confere e pergunta)
        else:
            if par.lower() in PARS_DESENHO:
                avisos.append(tr("pedido.circuito_desenho", peca=nome, parametro=par))
                continue
            try:                                         # o que o painel mostra: o nome do Gecko, a unidade e o valor de agora
                if nome not in lidos:
                    lidos[nome] = params_do_elemento(nome, e["dom"], e["typ"])
            except ErroMotor as x:
                avisos.append(tr("pedido.circuito_gecko", peca=nome, erro=x))
                continue
            lst = [x for x in lidos[nome] if x["nome"].lower() not in PARS_DESENHO]
            g = next((x for x in lst if x["nome"] == par), None) or next((x for x in lst if x["nome"].lower() == par.lower()), None)
            if not g or "erro" in g:
                avisos.append(tr("pedido.circuito_sem_param", peca=nome, parametro=par, lista=", ".join(x["nome"] for x in lst) or "—"))
                continue
            if g.get("tipo") not in (None, "Double", "Integer", "Boolean") or (g.get("tipo") == "Boolean" and valor not in (0, 1)):
                avisos.append(tr("pedido.circuito_tipo", peca=nome, parametro=g["nome"], tipo=g.get("tipo")))
                continue
            var = g.get("id") and (e.get("par") or {}).get(g["id"] + "_var")
            if var:
                avisos.append(tr("pedido.circuito_ligado", peca=nome, parametro=g["nome"], var=var))
                continue
            par, de, un = g["nome"], g["valor"], g.get("unidade") or ""
            de = ((visto.get("pecas") or {}).get(nome) or {}).get(par, de)
        pecas.pop((nome, par), None)                     # o mesmo parâmetro duas vezes: vale o último
        if float(valor) != de:
            pecas[(nome, par)] = {"peca": nome, "parametro": par, "de": de, "para": float(valor), "unidade": un,
                                  "motivo": str(q.get("motivo") or "")[:300]}
    existentes, globais = ult.get("globais") or {}, {}
    for n, v in list(globs.items())[:max(0, CIRCUITO_MAX - len(itens))]:
        n = str(n).strip()
        n = n if n.startswith("$") else "$" + n
        if n not in existentes:
            avisos.append(tr("pedido.circuito_sem_global", nome=n))
        elif not _numero(v):
            avisos.append(tr("pedido.circuito_valor_global", nome=n))
        else:
            globais.pop(n, None)
            de = (visto.get("globais") or {}).get(n, existentes[n])
            if float(v) != de:
                globais[n] = {"nome": n, "de": de, "para": float(v)}
    return list(pecas.values()), list(globais.values()), avisos


def claude_proposta(pasta, antes, dt, chave=None, memoria=""):
    """Lê de volta o que o Claude deixou nos três arquivos e confere, SEM EXECUTAR o código (formato, sintaxe, medidas,
    parâmetros e atuações): o código proposto só roda quando o usuário pede o teste (claude_testa) ou aplica e simula — um
    anexo mal-intencionado poderia induzir código perigoso, e ele tem de ser visto antes. Marca as atuações que o código
    devolve e que existem no circuito, e liga o controle."""
    cod = (pasta / "controle.py").read_text(errors="replace")
    try:
        mem = (pasta / "memoria.md").read_text(errors="replace")[:20_000]
    except OSError:
        mem = memoria
    arqs_antes = dict(antes.get("arquivos") or {})
    arqs = {f.name: f.read_text(errors="replace") for f in sorted(pasta.glob("*.py")) if f.name != "controle.py"}   # os módulos (e os criados)
    # o controle em C: o controle.c (e outros .c/.h) que a IA deixou; o modelo intocado de um circuito sem C não conta
    cc_antes = dict((antes.get("c") or {}).get("arquivos") or {})
    arqs_c = {f.name: f.read_text(errors="replace") for f in sorted(list(pasta.glob("*.c")) + list(pasta.glob("*.h")))
              if f.name not in sinais_c.GERADOS and ARQ_C.match(f.name)}
    if not cc_antes and arqs_c.get("controle.c", "").strip() == modelo_c().strip() and len(arqs_c) == 1:
        arqs_c = {}
    out = {"codigo_antes": antes["codigo"], "codigo": cod, "parametros_antes": antes["parametros"],
           "acionamentos_antes": antes.get("acionamentos") or [], "memoria_antes": memoria, "memoria": mem,
           "arquivos_antes": {**arqs_antes, **cc_antes}, "arquivos": {**arqs, **arqs_c}, "c_mudou": arqs_c != cc_antes}
    ctls_antes, rede_antes = antes.get("controladores") or [], antes.get("rede") or {"latencia": 0.0}
    out.update(controladores_antes=ctls_antes, rede_antes=rede_antes)
    try:
        pars = json.loads((pasta / "parametros.json").read_text())
        acs = json.loads((pasta / "acionamentos.json").read_text())
        if not isinstance(pars, list) or not isinstance(acs, list):
            raise ValueError(lingua.tr("pedido.json_listas"))
        try:                                             # os controladores (Marcelo, 19/10: "3 DSPs… uma trava no Claude")
            cj = json.loads((pasta / "controladores.json").read_text())
        except OSError:
            cj = {"controladores": ctls_antes, "rede": rede_antes}
        if not isinstance(cj, dict) or not isinstance(cj.get("controladores", []), list) or not isinstance(cj.get("rede", {}), dict):
            raise ValueError(lingua.tr("pedido.json_controladores"))
    except (OSError, ValueError) as e:
        out.update(erro=lingua.tr("pedido.arquivo_invalido", erro=e), parametros=antes["parametros"], acionamentos=out["acionamentos_antes"],
                   controladores=ctls_antes, rede=rede_antes)
        return out
    ctls = cj.get("controladores", [])
    for q in ctls:                                       # o nome padrão é o do arquivo
        if isinstance(q, dict) and not q.get("nome") and isinstance(q.get("arquivo"), str):
            q["nome"] = q["arquivo"].removesuffix(".py")
    try:
        c2 = confere_controle(dict(antes, codigo=cod, parametros=pars, acionamentos=acs, arquivos=arqs, controladores=ctls,
                                   rede=cj.get("rede", rede_antes)))
    except (ErroMotor, ValueError, TypeError) as e:
        out.update(erro=lingua.tr("pedido.proposta_invalida", erro=e), parametros=pars, acionamentos=acs, controladores=ctls_antes, rede=rede_antes)
        return out
    muda_ctl = c2.get("controladores", []) != ctls_antes or (c2.get("rede") or {}) != rede_antes
    out.update(parametros=c2["parametros"], acionamentos=c2["acionamentos"], controladores=c2.get("controladores", []), rede=c2.get("rede") or rede_antes,
               mudou=(cod != antes["codigo"] or c2["parametros"] != antes["parametros"] or c2["acionamentos"] != (antes.get("acionamentos") or [])
                      or mem.strip() != memoria.strip() or arqs != arqs_antes or muda_ctl or arqs_c != cc_antes))
    erros, avisos = verifica_codigo(cod)
    for arq_py, cod_py in arqs.items():                  # a sintaxe dos outros .py e os riscos do fluxo de módulos
        if cod_py != arqs_antes.get(arq_py):
            erros += [dict(x, arquivo=arq_py) for x in verifica_codigo(cod_py)[0]]
    if arqs_c != cc_antes and arqs_c:                    # o C proposto: compila até o objeto (não roda), para o erro na linha
        erros += confere_c(c2, arqs_c, editor.get("ultimo"), (antes.get("c") or {}).get("precisao", "double"))
    erros_m, avisos_m = analisa_modulos(c2)
    erros += erros_m
    avisos += avisos_m
    ult = editor.get("ultimo")
    if chave is not None and (editor.get("aberto") or "(sem arquivo)") != chave:  # i18n-ok (a chave da conversa)
        ult = None                                       # outro circuito aberto no meio: medidas e atuações não são as do pedido
    circ, globs, avisos_c = circuito_proposto(pasta, ult)   # os valores do circuito (circuito.json): só valem ao aplicar
    avisos += avisos_c
    out.update(circuito=circ, globais=globs, avisos_circuito=avisos_c)   # (à parte também: a tela os mostra sem outra mudança)
    if circ or globs:
        out["mudou"] = True
    atu = atuadores_disponiveis(ult) if ult else []
    if not erros and ult:                                # marca o que o código (módulos e controladores) e os controladores escrevem
        escritas = chaves_devolvidas(cod, list(arqs.values())) | {k for q in c2.get("controladores", []) for k in q["atuacoes"]}
        novas = sorted((escritas & {a["nome"] for a in atu}) - set(c2["atuacoes"]))
        if novas:
            c2["atuacoes"] = sorted(set(c2["atuacoes"]) | set(novas))
        out["marcar"] = novas
    if c2.get("controladores"):                          # os controladores propostos: dono único de cada atuação, arquivos, medidas
        _, erros_ctl, avisos_ctl = instancias_controle({**c2, "c": {**(c2.get("c") or {}), "arquivos": arqs_c}}, ult)   # com o C proposto
        erros += [{"arquivo": "controladores.json", "linha": 1, "coluna": 1, "msg": x} for x in erros_ctl]
        avisos += [x for x in avisos_ctl if x not in avisos]
    out.update(erros=erros, avisos=avisos, compartilhados=com_codigo(avisos, "importado_compartilhado"))
    out["conferencia"] = [] if erros or not ult else confere_codigo(cod, c2["parametros"], c2["atuacoes"], [k for _, k in sinais_da_rodada(ult, "controle")], atu,
                                                                            so_scope=so_scope_de(ult))
    out["atuacoes"] = c2["atuacoes"]
    so_memoria = cod == antes["codigo"] and c2["parametros"] == antes["parametros"] and c2["acionamentos"] == (antes.get("acionamentos") or []) and arqs == arqs_antes and not muda_ctl and arqs_c == cc_antes
    out["ligar"] = bool(out.get("mudou")) and not so_memoria and not antes["ativo"] and not erros and bool(ult)
    return out


def arquivos_da_proposta(c, p, testa_c=False):
    """Os arquivos de uma proposta da IA na configuração c: os .py em "arquivos", os .c/.h no controle em C ("c"). testa_c:
    a proposta mexe no C → roda o C (o teste da proposta é o do que ela propõe)."""
    c["arquivos"] = {k: v for k, v in p["arquivos"].items() if not ARQ_C.match(k)}
    arqs_c = {k: v for k, v in p["arquivos"].items() if ARQ_C.match(k)}
    if p.get("c_mudou"):
        c["c"] = {**(c.get("c") or {}), "arquivos": arqs_c, **({"usar": True} if testa_c and arqs_c else {})}


def claude_testa(dt):
    """O teste da proposta, a pedido do usuário (depois de ver a diferença): iniciar e 3 passo do código proposto, sem
    simular, com os parâmetros propostos (testa_controle, no processo à parte de sempre)."""
    with trava_claude:
        p = dict(claude_pedido.get("proposta") or {})
        if claude_pedido.get("andamento") or not p.get("mudou"):
            raise ErroMotor(lingua.tr("pedido.sem_proposta"))
    c = dict(le_controle(), codigo=p["codigo"], parametros=p["parametros"], acionamentos=p["acionamentos"], atuacoes=p.get("atuacoes") or [])
    if p.get("controladores") is not None:
        c.update(controladores=p["controladores"], rede=p.get("rede") or c.get("rede"))
    if p.get("arquivos") is not None:
        arquivos_da_proposta(c, p, testa_c=True)
    try:
        t = testa_controle(dt, c=c, pasta_nome="teste_claude")
        teste = {"ok": True, "passos": t["passos"], "saida": t["saida"]}
    except ErroControle as e:
        teste = {"ok": False, "erro": str(e), "linha": e.linha, "arquivo": e.arquivo}
    with trava_claude:
        if claude_pedido.get("proposta") and claude_pedido["proposta"].get("codigo") == p["codigo"]:
            claude_pedido["proposta"]["teste"] = teste
    return claude_pedido_estado()


def claude_para():
    with trava_claude:
        if not claude_pedido.get("andamento"):
            return None
        p = claude_pedido.get("proc")
        claude_pedido.update(proc=None, andamento=False, erro="parado")
        pasta, pedido = claude_pedido.get("pasta"), claude_pedido.get("pedido")
    if pasta:
        h = historico(pasta)
        h.append({"quando": time.time(), "pedido": pedido, "anexos": [], "resposta": None, "fala": None, "erro": "parado", "gasto": None, "mudou": False, "aplicada": False})
        grava_historico(pasta, h)
    if p is not None and p.poll() is None:
        try:
            processos.encerra(p.pid)
        except OSError:
            pass
    return None


def claude_descarta():
    with trava_claude:
        if not claude_pedido.get("andamento"):
            claude_pedido["proposta"] = None
            claude_pedido["aplicada"] = False
    return claude_pedido_estado()


def _resumo_mudanca(m):
    """Linhas que entram e saem do controle.py (como no git diff) e quantas outras coisas mudaram (parâmetros, acionamentos)."""
    import difflib
    mais = menos = 0
    antes = {"controle.py": m["codigo_antes"], **(m.get("arquivos_antes") or {})}
    depois = {"controle.py": m["codigo"], **(m.get("arquivos") or {})}
    arquivos = []
    for arq in sorted(set(antes) | set(depois), key=lambda a: (a != "controle.py", a)):
        if antes.get(arq) == depois.get(arq):
            continue
        n_mais = n_menos = 0
        for linha in difflib.unified_diff((antes.get(arq) or "").splitlines(), (depois.get(arq) or "").splitlines(), lineterm="", n=0):
            if linha.startswith("+") and not linha.startswith("+++"):
                n_mais += 1
            elif linha.startswith("-") and not linha.startswith("---"):
                n_menos += 1
        arquivos.append({"arquivo": arq, "mais": n_mais, "menos": n_menos, "novo": arq not in antes})
        mais, menos = mais + n_mais, menos + n_menos
    return {"mais": mais, "menos": menos, "arquivos": arquivos,
            "outros": int(m["parametros_antes"] != m["parametros"]) + int(m["acionamentos_antes"] != m["acionamentos"])
                      + int((m.get("controladores_antes") or []) != (m.get("controladores") or []) or (m.get("rede_antes") or {}) != (m.get("rede") or {}))
                      + int(bool(m.get("circuito") or m.get("globais")))}


def claude_aplicada(antes=None, aplicado=None, recusados=None):
    """A proposta aplicada (pela tela). O histórico da conversa guarda o que mudou — o código, os parâmetros e os acionamentos
    de antes (o que estava na tela ao aplicar, se a tela mandar; senão, o do pedido) e os da proposta —, para ver depois
    ("ver a mudança", pedido de Marcelo em 19/10: saber o que mudou depois de aprovar). Aplicada em parte (arquivos recusados,
    os parâmetros de fora), a tela manda o que foi de fato aplicado: é isso que fica (e o que controle_aplicado devolve)."""
    with trava_claude:
        p = claude_pedido.get("proposta")
        if p:
            claude_pedido["aplicada"] = True
    _, conv, _ = conversa_atual()
    h = historico(conv["id"])
    if h:
        h[-1]["aplicada"] = True
        if p and p.get("mudou"):
            a = antes if isinstance(antes, dict) else {}
            d = aplicado if isinstance(aplicado, dict) else {}
            m = {"codigo_antes": str(a.get("codigo", p.get("codigo_antes") or "")), "codigo": str(d.get("codigo", p.get("codigo") or "")),
                 "parametros_antes": a.get("parametros", p.get("parametros_antes") or []), "parametros": d.get("parametros", p.get("parametros") or []),
                 "acionamentos_antes": a.get("acionamentos", p.get("acionamentos_antes") or []), "acionamentos": d.get("acionamentos", p.get("acionamentos") or []),
                 "arquivos_antes": a.get("arquivos", p.get("arquivos_antes") or {}), "arquivos": d.get("arquivos", p.get("arquivos") or {}),
                 "controladores_antes": a.get("controladores", p.get("controladores_antes") or []), "controladores": d.get("controladores", p.get("controladores") or []),
                 "rede_antes": a.get("rede", p.get("rede_antes")), "rede": d.get("rede", p.get("rede")),
                 "circuito": d.get("circuito", p.get("circuito") or []), "globais": d.get("globais", p.get("globais") or []),   # os valores do circuito (de → para)
                 "quando": time.time()}
            if recusados:
                m["recusados"] = [str(x) for x in recusados][:50]
            if len(json.dumps(m, ensure_ascii=False)) < 400_000:
                h[-1]["mudanca"], h[-1]["mudanca_resumo"] = m, _resumo_mudanca(m)
        grava_historico(conv["id"], h)
    return claude_pedido_estado()


def claude_desfeita():
    """A proposta aplicada e desfeita ("voltar ao de antes"): fica marcado no histórico."""
    _, conv, _ = conversa_atual()
    h = historico(conv["id"])
    if h and h[-1].get("aplicada"):
        h[-1]["desfeita"] = True
        grava_historico(conv["id"], h)
    return claude_pedido_estado()


def claude_mudanca(i):
    """O que mudou numa proposta aplicada (o i-ésimo pedido da conversa do circuito aberto)."""
    _, conv, _ = conversa_atual()
    h = historico(conv["id"])
    if not (0 <= i < len(h)) or not h[i].get("mudanca"):
        raise ErroMotor(lingua.tr("pedido.sem_mudanca_guardada"))
    return dict(h[i]["mudanca"], pedido=h[i].get("pedido") or "", desfeita=bool(h[i].get("desfeita")))


# levar um circuito para outro MaiSim (msd.py; Marcelo, 24/10): exportar o circuito com o que o acompanha e as rodadas
# escolhidas; importar em duas etapas: o arquivo cru vai para o cache (a prévia, com um token) e só depois é gravado
MSD_CACHE = ESTADO.parent / "msd"


def msd_circuito(rel):
    arq = modelo_em(RAIZ / str(rel or ""))
    if arq is None or arq.suffix != ".ipes" or not arq.is_file():
        raise ErroMotor(lingua.tr("msd.so_circuitos"))
    return arq


def msd_irmaos(arq):
    """O que acompanha o .ipes no pacote (só os que existem): o controle, a aparência (ou a do .cores.json antigo) e o layout."""
    out = {}
    if arquivo_controle(arq).is_file():
        out[".controle.json"] = arquivo_controle(arq).read_bytes()
    if arquivo_aparencia(arq).is_file():
        out[".aparencia.json"] = arquivo_aparencia(arq).read_bytes()
    elif arquivo_cores(arq).is_file():
        out[".aparencia.json"] = json.dumps(aparencia_do_arquivo(arq), ensure_ascii=False, indent=1).encode()
    if arquivo_scope(arq).is_file():
        out[".scope.json"] = arquivo_scope(arq).read_bytes()
    return out


def msd_info(rel):
    arq = msd_circuito(rel)
    return {"arq": relativo(arq), "nome": arq.stem, "tamanho": arq.stat().st_size, "irmaos": sorted(msd_irmaos(arq)),
            "valido": bool(msd.NOME.match(arq.stem))}


def msd_exporta(rel, pastas):
    """O .msd do circuito com as rodadas pedidas (as pastas em RODADAS; só as deste circuito)."""
    import numpy as np
    arq = msd_circuito(rel)
    ds = []
    for p in pastas:
        d = RODADAS / p
        if not msd.PASTA.match(p) or not d.is_dir():
            raise ErroMotor(lingua.tr("msd.rodada_invalida", pasta=p))
        try:
            meta = json.loads(str(np.load(next(d.glob("scope_*.npz")), allow_pickle=False)["meta"]))
        except Exception:
            meta = {}
        if str(meta.get("modelo") or "").replace("\\", "/") != relativo(arq):
            raise ErroMotor(lingua.tr("msd.rodada_de_outro", pasta=p))
        ds.append(d)
    tmp = tempfile.TemporaryFile()                  # o .msd vai para o disco, não para a memória (rodadas grandes)
    try:
        _, avisos = msd.monta(arq.stem, arq.read_bytes(), msd_irmaos(arq), ds, destino=tmp)
    except ValueError as e:
        tmp.close()
        raise ErroMotor(str(e))
    return tmp, avisos


def msd_limpa_cache(idade=3600):
    for f in MSD_CACHE.glob("*.msd") if MSD_CACHE.is_dir() else []:
        try:
            if time.time() - f.stat().st_mtime > idade:
                f.unlink()
        except OSError:
            pass


def msd_token(token):
    f = MSD_CACHE / f"{token}.msd"
    if not re.fullmatch(r"[0-9a-f]{32}", str(token or "")) or not f.is_file():
        raise ErroMotor(lingua.tr("msd.token"))
    return f


def msd_previa(f, token):
    man = msd.le(f)
    nome = man["circuito"]
    return {"token": token, "circuito": nome, "autor": man["autor"], "sistema": man["sistema"], "maisim": man["maisim"], "criado": man["criado"],
            "versao": man["versao"], "irmaos": man["irmaos"], "rodadas": man["rodadas"], "avisos": man["avisos"], "tamanho": man["tamanho"],
            "conflito": msd.ocupado(SALVOS, nome), "sugerido": msd.livre(SALVOS, nome), "pasta": str(SALVOS)}


def msd_importa(corpo):
    f = msd_token(corpo.get("token"))
    nome = str(corpo.get("nome") or "").strip()
    rods = corpo.get("rodadas")
    rods = [str(x) for x in rods] if isinstance(rods, list) else None
    substituir = corpo.get("substituir") is True
    if substituir and editor.get("aberto") and (RAIZ / editor["aberto"]).resolve() == (SALVOS / f"{nome}.ipes").resolve():
        raise ErroMotor(lingua.tr("msd.aberto", nome=nome))
    if msd.ocupado(SALVOS, nome) and not substituir:
        raise ErroMotor(lingua.tr("msd.ja_existe", nome=nome), codigo="confirmar", sugerido=msd.livre(SALVOS, nome))
    try:
        r = msd.instala(f, SALVOS, RODADAS, nome, rods, substituir, relativo)
    except ValueError as e:
        raise ErroMotor(str(e))
    f.unlink(missing_ok=True)
    rel = relativo(r["ipes"])
    anota_recente(rel)
    nuvem_salvou(r["ipes"])
    return {"arq": rel, "nome": r["nome"], "rodadas": r["rodadas"]}


def atualizacao_ocupada():
    """Um motivo para não atualizar agora (o MaiSim fecha para atualizar): uma rodada em andamento, um circuito sem salvar."""
    if rodada.get("estado") in RODANDO:
        return lingua.tr("atualiza.rodando")
    try:
        sit = situacao_gecko()
    except Exception:                                 # sem o Gecko no ar: nada a perder
        return None
    return lingua.tr("atualiza.sem_salvar", itens=lista_itens(sit["itens"])) if sit["pendente"] else None


# a versão e a atualização automática (atualizacao.py): a verificação começa no main()
ATUALIZA = atualizacao.Atualizacao(DADOS, os.environ["MAISIM_CACHE"], atualizacao_ocupada)


PORTAS_PAGINA = {int(os.environ["MAISIM_PORTA_PAGINA"])}  # a página do MaiSim (Vite) e, no main(), a porta deste servidor


def origens_maisim():
    return {f"http://{h}:{p}" for h in ("localhost", "127.0.0.1", "[::1]") for p in PORTAS_PAGINA}


def host_local(h):
    """O Host, se veio, é desta máquina: um site com DNS rebinding (o nome dele apontando para 127.0.0.1) chega com o Host
    dele e leria, direto na porta do simu, as rotas que não passam pelo pedido_local (o circuito, o controle, as rodadas)."""
    host = h.headers.get("Host")
    return host is None or host.rsplit(":", 1)[0].strip("[]").lower() in ("localhost", "127.0.0.1", "::1")


def pedido_local(h, post):
    """Rotas do Claude: só a página do MaiSim, na própria máquina. Host local (barra DNS rebinding); Origin, se veio, igual a
    uma das origens do MaiSim, com a porta (outra página em localhost:N não serve: pelo Vite, o CORS dele deixaria passar);
    Sec-Fetch-Site, se veio, same-origin; e, nos POST, o cabeçalho X-MaiSim (sem CORS, um site não consegue mandá-lo)."""
    host = (h.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
    origem = h.headers.get("Origin")
    sitio = h.headers.get("Sec-Fetch-Site")
    if host not in ("localhost", "127.0.0.1", "::1") or (origem is not None and origem.lower() not in origens_maisim()) \
            or (sitio is not None and sitio not in ("same-origin", "none")):
        return False
    return not post or h.headers.get("X-MaiSim") == "1"


# os pedidos de mudança já atendidos (a etiqueta X-MaiSim-Pedido → a resposta), para a página repetir sem fazer duas vezes
pedidos_feitos = OrderedDict()
trava_pedidos = threading.Lock()


def nuvem_aberto():
    """O nome do circuito aberto no editor, se for um dos seus (a nuvem não troca um circuito aberto)."""
    try:
        a = (RAIZ / str(editor.get("aberto") or "")).resolve()
        return a.stem if editor.get("aberto") and a.parent == SALVOS.resolve() else None
    except (OSError, ValueError):
        return None


NUVEM = nuvem.Nuvem(SALVOS, RODADAS, DADOS, aberto=nuvem_aberto, modelo_de=relativo,
                    apaga_local=lambda nome: apaga_arquivo(relativo(SALVOS / f"{nome}.ipes")))


CONTA = conta.Conta(DADOS, online=os.environ.get("MAISIM_ONLINE") == "1")   # a conta MaiSim no desktop (o código do aparelho)
# a nuvem do desktop: manual (o painel Nuvem). Não fica ligada ao salvar nem ao Apagar do MaiSim (isso é o NUVEM, do online)
NUVEM_DESKTOP = nuvem_desktop.NuvemDesktop(SALVOS, RODADAS, DADOS, aberto=nuvem_aberto, modelo_de=relativo,
                                           apaga_local=lambda nome: apaga_arquivo(relativo(SALVOS / f"{nome}.ipes")))
NUVEM_DESKTOP.disco = NUVEM.disco          # a mesma trava do disco: baixar e o Apagar do MaiSim (apaga_arquivo) não se cruzam


def conta_do_pc():
    """(api, chave, e-mail) da conta MaiSim conectada neste PC, lidos juntos (a conta pode trocar entre duas leituras); sem
    conta, ou no online, (None, None, None). O e-mail é None enquanto o maisim.io não disse de quem é a chave (sem rede logo
    depois de entrar): quem chama não usa a nuvem, porque o que este PC guarda dela é de cada conta."""
    if CONTA.online:
        return None, None, None
    chave, email = CONTA.credencial()
    return (CONTA.api(), chave, email) if chave else (None, None, None)


def mesma_conta(a, b):
    return bool(a) and bool(b) and str(a).strip().lower() == str(b).strip().lower()


def nuvem_desktop_rota(acao, corpo=None):
    """O painel Nuvem (desktop): a situação de cada circuito e as ações. Sem a conta, 409 sem_conta; a chave desligada no
    maisim.io → a conta percebe e pede para entrar de novo. As ações valem pelo nome do circuito, e duas contas podem ter um
    com o mesmo nome: cada pedido diz para qual conta a página leu a lista ("conta"), e se a conectada agora é outra (saiu e
    entrou em outra aba, ou no meio de um Sincronizar tudo), nada é feito: 409 conta_mudou, e a página lê de novo. A conta
    é lida e usada com a trava do painel: outra conta não entra no meio de uma ação."""
    if CONTA.online:
        return 404, {"erro": lingua.tr("servidor.rota_desconhecida")}
    with NUVEM_DESKTOP.trava:
        api, chave, email = conta_do_pc()
        if not chave:
            return 409, {"erro": "sem_conta"}
        if not email:
            return 502, {"erro": "rede"}
        if acao != "situacao" and not mesma_conta((corpo or {}).get("conta"), email):
            return 409, {"erro": "conta_mudou"}
        NUVEM_DESKTOP.usa(api, chave, email)
        try:
            if acao == "situacao":
                return 200, dict(NUVEM_DESKTOP.situacao(), conta=email)
            if acao == "tudo":
                return 200, NUVEM_DESKTOP.tudo()
            nome = str((corpo or {}).get("nome") or "")
            if acao not in ("enviar", "baixar", "apagar") or not msd.NOME.match(nome):
                return 400, {"erro": "acao_invalida"}
            return 200, NUVEM_DESKTOP.faz(acao, nome, conflito=(corpo or {}).get("conflito") is True)
        except nuvem.ErroNuvem as e:
            if e.codigo == "chave_invalida":
                CONTA.perdeu(chave)
            return (409 if e.codigo in ("conflito", "aberto", "nome_existe", "espaco_cheio", "na_lixeira") else 502), \
                {"erro": e.codigo, "extra": {k: v for k, v in e.extra.items() if k in ("atual", "nome", "limite")}}


def nuvem_desktop_tem(rel):
    """O "Apagar" do MaiSim (desktop) pergunta "Apagar da nuvem também?": a conta conectada e o circuito já sincronizado.
    Devolve o id dele na nuvem (ou None). Só compara textos: um circuito dos seus é "<pasta dos seus>/<nome>.ipes"."""
    chave, email = (None, None) if CONTA.online else CONTA.guardada()
    if not chave:
        return None
    rel, pref = str(rel), relativo(SALVOS).rstrip("/") + "/"
    nome = rel[len(pref):-len(".ipes")] if rel.startswith(pref) and rel.endswith(".ipes") else ""
    return NUVEM_DESKTOP.id_sincronizado(nome, email) if msd.NOME.match(nome) else None   # o que esta conta sincronizou


def nuvem_desktop_pendentes(email=None):
    """Quantos circuitos deste aparelho têm o que enviar para a conta (sem rede: comparados com a última sincronização
    dela); 0 no online, onde salvar já envia."""
    if CONTA.online:
        return 0
    try:
        return NUVEM_DESKTOP.pendentes_aqui(email)
    except (OSError, ValueError):
        return 0


def nuvem_desktop_apaga(nome, cid):
    """Apaga da nuvem (vai para a lixeira de lá, 30 dias) um circuito que acabou de sair do disco, pelo id que a pergunta
    viu. Devolve "apagado" ou o código do erro: o arquivo daqui já saiu, e o painel Nuvem mostra o circuito com "Apagar da
    nuvem" para tentar de novo."""
    with NUVEM_DESKTOP.trava:                          # a conta e o pedido juntos (como em nuvem_desktop_rota)
        api, chave, email = conta_do_pc()
        if not chave:
            return "sem_conta"
        if not email:
            return "rede"
        NUVEM_DESKTOP.usa(api, chave, email)
        try:
            NUVEM_DESKTOP.apaga_id(nome, str(cid))
            return "apagado"
        except nuvem.ErroNuvem as e:
            if e.codigo == "chave_invalida":
                CONTA.perdeu(chave)
            return e.codigo


def nuvem_salvou(arq):
    """Um arquivo dos seus circuitos foi gravado: no online, vai para a nuvem em segundo plano."""
    try:
        arq = Path(arq).resolve()
        if arq.parent == SALVOS.resolve():
            NUVEM.agenda(arq.stem)
    except (OSError, ValueError):
        pass


def credencial_compartilhados():
    """(api, chave, e-mail) da conta, para os compartilhados: no online, a que o gateway passou ao ligar (NUVEM; uma conta
    só, sem e-mail); no PC e no celular, a da conta MaiSim (o código do aparelho), como o arquivo guarda (sem perguntar ao
    maisim.io: o editor consulta isto a cada pedido). Sem conta: (None, None, None)."""
    if CONTA.online:
        return (NUVEM.api, NUVEM.chave, None) if NUVEM.ligada else (None, None, None)
    chave, email = CONTA.guardada()
    return (CONTA.api(), chave, email) if chave else (None, None, None)


COMP = nuvem_compartilhados.Compartilhados(COMPARTILHADOS, SALVOS, RODADAS, DADOS, credencial_compartilhados,
                                           aberto=lambda: (RAIZ / editor["aberto"]) if editor.get("aberto") else None,
                                           modelo_de=relativo, copiou=lambda p: nuvem_salvou(p),
                                           por_conta=not CONTA.online,   # no PC dá para trocar de conta: cada uma, os seus
                                           baixou=lambda f: anota_se_de_fora(f, enxuga_controladores(controle_do_arquivo(f))))


def compartilhados_rota(acao, corpo=None):
    """Compartilhados comigo (no PC, no celular e no online): a lista, abrir (desce a versão nova), tirar daqui e, com Pode
    editar, enviar ao dono e resolver um conflito. Sem conta: disponivel false."""
    if not COMP.disponivel and acao == "lista":
        return 200, {"disponivel": False, "circuitos": [], "online": CONTA.online}
    chave = conta_do_pc()[1]                          # (no PC: pergunta ao maisim.io de quem é a chave, se ainda não se sabe)
    try:
        if acao == "lista":
            return 200, dict(COMP.lista(), online=CONTA.online)
        cid = str((corpo or {}).get("id") or "")
        if acao == "abrir":
            return 200, COMP.abre(cid)
        if acao == "remover":
            return 200, COMP.remove(cid)
        if acao == "enviar":
            return 200, COMP.envia(cid)
        if acao == "resolver":
            return 200, COMP.resolve(cid, str((corpo or {}).get("escolha") or ""))
        return 400, {"erro": "acao_invalida"}
    except nuvem.ErroNuvem as e:
        if e.codigo == "chave_invalida" and not CONTA.online:
            CONTA.perdeu(chave)
        status = 404 if e.codigo == "nao_achado" else 409 if e.codigo in ("conflito", "aberto", "so_ver", "espaco_cheio", "na_lixeira",
                                                                            "desligada", "escolha_invalida", "outra_conta") else 502
        return status, {"erro": e.codigo, "extra": {k: v for k, v in e.extra.items() if k in ("atual",)}}


def online_rota(rota, corpo):
    """/online/limites {run_max_min}: o teto do Run do plano da pessoa, que o gateway manda ao ligar a máquina (o
    maisim.io fecha esta rota para o navegador). Fora do MaiSim online, 404."""
    if not online() or rota != "/online/limites":
        return 404, {"erro": lingua.tr("servidor.rota_desconhecida")}
    v = corpo.get("run_max_min")
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 400, {"erro": lingua.tr("rodada.run_teto_invalido")}
    if not 1 <= v <= 24 * 60:
        return 400, {"erro": lingua.tr("rodada.run_teto_invalido")}
    run_online["max_min"] = v
    return 200, {"run_max_min": v}


def nuvem_rota(rota, corpo):
    """As rotas da nuvem. /nuvem/ligar: só o gateway chega nela (o maisim.io a fecha para o navegador)."""
    if os.environ.get("MAISIM_ONLINE") != "1":
        return 404, {"erro": lingua.tr("servidor.rota_desconhecida")}
    if rota == "/nuvem/ligar":
        api, chave = str(corpo.get("api") or ""), str(corpo.get("chave") or "")
        if not re.match(r"^https?://[^\s]+/api/v1\Z", api) or not re.match(r"^msk_[A-Za-z0-9_-]{20,}\Z", chave):
            return 400, {"erro": lingua.tr("nuvem.ligar_invalido")}
        return 200, {"ligada": True, "resumo": NUVEM.liga(api, chave)}
    if rota == "/nuvem/sincronizar":
        r = NUVEM.sincroniza()
        c = COMP.envia_pendentes()                    # os compartilhados com Pode editar salvos aqui (um conflito fica)
        if isinstance(r, dict) and (c["enviados"] or c["falhas"]):
            r = dict(r, compartilhados=c, falhas=list(r.get("falhas") or []) + [f"{n} (compartilhado)" for n in c["falhas"]])  # i18n-ok (o log do gateway)
        return 200, r
    return 404, {"erro": lingua.tr("servidor.rota_desconhecida")}


class Manipulador(LeCorpoAteOFim, BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _resposta(self, codigo, corpo, tipo="application/json", extra=None):
        corpo = corpo if isinstance(corpo, bytes) else json.dumps(corpo, separators=(",", ":")).encode()
        pid = getattr(self, "_pedido_id", None)
        if pid:                                          # a resposta deste pedido fica guardada (a página pode repetir o pedido)
            with trava_pedidos:
                pedidos_feitos[pid] = (codigo, corpo, tipo)
                while len(pedidos_feitos) > 300:
                    pedidos_feitos.popitem(last=False)
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        lingua.do_pedido(self.headers)
        if not host_local(self):
            return self._resposta(421, {"erro": lingua.tr("servidor.so_local")})
        pedido_leitura.sim = True                     # um GET só lê: encontrar um Gecko novo não o recusa (confere_gecko)
        u = urlparse(self.path)
        rota = u.path[len(PREFIXO):] if u.path.startswith(PREFIXO + "/") else u.path
        self._rota, self._caminho, self._edita = None, rota, False
        if u.path in ("/", PREFIXO):
            self.send_response(302)
            q = u.query.replace("\n", "").replace("\r", "")
            self.send_header("Location", PREFIXO + "/" + (("?" + q) if q else ""))
            self.end_headers()
            return
        if u.path == PREFIXO + "/":
            return self._resposta(200, (AQUI / "static" / "index.html").read_bytes(), TIPOS[".html"])
        if rota.startswith("/static/vendor/"):         # o Monaco local (simu/vendor.sh), com as subpastas dele
            base = AQUI / "static" / "vendor"
            arq = dentro_de(base / rota[len("/static/vendor/"):], base)
            if arq is not None and arq.is_file():
                return self._resposta(200, arq.read_bytes(), TIPOS.get(arq.suffix, "application/octet-stream"))
            return self._resposta(404, {"erro": lingua.tr("servidor.nao_achei")})
        if rota.startswith("/static/"):                # arquivos soltos; e os do KaTeX (as equações do chat), na pasta deles
            pasta = AQUI / "static" / ("katex" if rota.startswith("/static/katex/") else "")
            arq = dentro_de(pasta / Path(rota).name, pasta)
            if rota in ("/static/maisim-i18n.js", "/static/maisim-dica.js"):   # as traduções e as dicas: um arquivo só, o da
                arq = RAIZ / "app" / "public" / Path(rota).name                   # página inicial (app/public)
            if arq is not None and arq.is_file():
                return self._resposta(200, arq.read_bytes(), TIPOS.get(arq.suffix, "application/octet-stream"))
            return self._resposta(404, {"erro": lingua.tr("servidor.nao_achei")})
        if rota == "/conta/nuvem":                    # o painel Nuvem (desktop): cada circuito, daqui e da nuvem
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            return self._resposta(*nuvem_desktop_rota("situacao"))
        if rota == "/conta/nuvem/tem":                # o Apagar pergunta "da nuvem também?" (sem rede: o que este PC já sincronizou)
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            cid = nuvem_desktop_tem((parse_qs(u.query).get("arq") or [""])[0])
            return self._resposta(200, {"tem": bool(cid), "id": cid})
        if rota == "/conta/estado":                   # a conta MaiSim (desktop): conectada, o código em andamento, o espaço
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            est = CONTA.estado(atualiza="atualiza" in parse_qs(u.query))
            if est.get("conectada"):                  # o aviso no ícone da nuvem: quantos circuitos daqui têm o que enviar
                est["pendentes"] = nuvem_desktop_pendentes(est.get("email"))
            return self._resposta(200, est)
        if rota == "/atualizacao":                    # a versão, o jeito de instalação, o canal e a release nova (o trilho)
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            return self._resposta(200, ATUALIZA.estado())
        if rota in ("/claude/estado", "/claude/uso", "/claude/pedido", "/claude/memoria", "/claude/mudanca", "/claude/contextos",
                    "/claude/contexto", "/claude/contexto/exportar", "/claude/ias", "/claude/ia/uso", "/claude/instalacao"):
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            if rota == "/claude/ias":                  # as IAs do MaiSim (ia/): o seletor da conversa e as contas (o estado do
                return self._resposta(200, [{"id": a.id, "nome": a.nome, "instalado": a.instalado(), "modelos": list(a.modelos),   # login
                                             "esforcos": list(a.esforcos), "tem_login": a.tem_login, "rotulos": a.rotulos(),   # das outras IAs:
                                             "modo_login": a.modo_login, "pode_instalar": a.comando_instala() is not None,   # arquivos, rápido
                                             **({"estado": a.estado()} if a.tem_login else {})} for a in IAS.values()])
            if rota == "/claude/instalacao":           # a instalação do Claude Code (o botão Instalar): a tela acompanha
                return self._resposta(200, claude_instala_estado())
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if rota == "/claude/ia/uso":               # os limites da conta de uma outra IA (se a peça informar)
                return self._editor(lambda: ia_com_login(q.get("ia")).uso("forca" in q) or {"itens": [], "sem_limites": True, "painel": ia_com_login(q.get("ia")).painel_uso})
            if rota == "/claude/contextos":            # os contextos salvos, os usados nesta conversa e as conversas anteriores
                return self._editor(claude_contextos)
            if rota == "/claude/contexto":             # um contexto: meta, contexto.md, conversa.md e os arquivos
                return self._editor(lambda: _ctx(lambda: contextos.le(CONTEXTOS, q.get("id", ""))))
            if rota == "/claude/contexto/exportar":    # o .maisimctx (zip); anexos=0 deixa os anexos de fora
                try:
                    return self._resposta(200, contextos.exporta(CONTEXTOS, q.get("id", ""), q.get("anexos", "1") != "0"), "application/zip")
                except (ValueError, FileNotFoundError) as e:
                    return self._resposta(409, {"erro": str(e)})
            if rota == "/claude/uso":                  # o uso da conta (sessão de 5 h e semana): `claude -p "/usage"`, 0 tokens
                return self._resposta(200, claude_uso(forca="forca" in parse_qs(u.query)))
            if rota == "/claude/pedido":               # o pedido ao Claude em andamento (ou o último) e a conversa do circuito
                return self._editor(claude_pedido_estado)
            if rota == "/claude/memoria":              # a memória do MaiSim (todas as conversas)
                return self._resposta(200, {"texto": le_memoria()})
            if rota == "/claude/mudanca":              # o que mudou numa proposta aplicada (?i= o pedido na conversa)
                q = parse_qs(u.query).get("i", [""])[0]
                return self._editor(lambda: claude_mudanca(int(q)))
            return self._resposta(200, claude_estado())
        if rota == "/guia":                            # o guia do controle (o "?" do painel o mostra em static/guia.html)
            return self._resposta(200, guia_controle().read_bytes(), "text/markdown; charset=utf-8")
        if rota == "/script":                          # o modo script (#258): a página
            return self._resposta(200, (AQUI / "static" / "script.html").read_bytes(), TIPOS[".html"])
        if rota == "/scripts/ia":                         # a IA do script: a conversa dele, o andamento e a proposta
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            try:
                return self._resposta(200, script_ia_estado({k: v[0] for k, v in parse_qs(u.query).items()}.get("nome")))
            except Exception as e:                       # nome inválido (ErroScript) e afins: 409 com o motivo
                return self._resposta(409, {"erro": str(e)})
        if rota in ("/scripts", "/scripts/ler", "/scripts/novo", "/scripts/ultima"):   # a lista, um script, o modelo de um novo, a última rodada
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            import modo_script                            # só quando usado: desligado, a partida não muda
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if rota == "/scripts":
                    return self._resposta(200, modo_script.lista())
                if rota == "/scripts/novo":
                    return self._resposta(200, {"codigo": modo_script.novo_codigo()})
                if rota == "/scripts/ultima":            # a rodada que a coluna do Scope abre quando ainda não se rodou nesta tela
                    return self._resposta(200, modo_script.ultima_rodada(q.get("nome")))
                return self._resposta(200, modo_script.le(q.get("nome"), q.get("grupo", "meus")))
            except modo_script.ErroScript as e:
                return self._resposta(409, {"erro": str(e)})
        if rota == "/modelos":
            return self._resposta(200, lista_modelos())
        if rota == "/nuvem/compartilhados":           # Compartilhados comigo (PC, celular e online)
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            return self._resposta(*compartilhados_rota("lista"))
        if rota == "/nuvem/estado":
            return self._resposta(200, {"ligada": NUVEM.ligada, "ultima": NUVEM.ultima})
        if rota in ("/msd/info", "/msd/exportar"):      # o .msd: o que vai junto; e o arquivo (?arq=…&rodadas=pasta,pasta)
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if rota == "/msd/info":
                return self._editor(lambda: msd_info(q.get("arq")))
            try:
                tmp, avisos = msd_exporta(q.get("arq"), [p for p in q.get("rodadas", "").split(",") if p])
            except ErroMotor as e:
                return self._resposta(409, {"erro": str(e)})
            nome = re.sub(r"[^\w\-]", "_", Path(q.get("arq", "")).stem)
            with tmp:                                  # do arquivo temporário para a página, em pedaços
                self.send_response(200)
                for k, v in (("Content-Type", "application/octet-stream"), ("Content-Length", str(tmp.tell())), ("Cache-Control", "no-store"),
                             ("Content-Disposition", f'attachment; filename="{nome}.msd"'), ("X-MaiSim-Avisos", json.dumps(avisos))):
                    self.send_header(k, v)
                self.end_headers()
                tmp.seek(0)
                shutil.copyfileobj(tmp, self.wfile, 1 << 20)
            return
        if rota == "/modelos/pastas":                  # onde ficam os circuitos (a tela inicial e o Abrir mostram)
            return self._resposta(200, {"meus": str(SALVOS), "biblioteca": str(LIB), "extras": [[n, str(d)] for n, d in pastas_extras()], "online": online()})
        if rota == "/scope/padrao":                    # o layout padrão do scope de um circuito (?modelo= o meta.modelo da rodada)
            q = parse_qs(u.query)
            return self._resposta(200, scope_padrao_le(q.get("modelo", [""])[0], q.get("rodada", [""])[0]))
        if rota == "/editor/aberto":                   # leve (sem pedir nada ao Gecko): o que o editor tem aberto, ou fechado
            ab, fechado = editor.get("aberto"), bool(editor.get("fechado"))   # existe: o arquivo dele ainda está no disco; novo: um circuito novo, sem arquivo
            return self._resposta(200, {"aberto": ab, "fechado": fechado, "existe": bool(ab) and (RAIZ / ab).is_file(),
                                        "novo": not ab and not fechado and bool(editor.get("novo_desde")),
                                        **({"gravacao": editor["gravacao"]} if editor.get("gravacao") and not fechado else {})})
        if rota == "/circuito":
            rel = parse_qs(u.query).get("arq", [""])[0]
            arq = modelo_em(RAIZ / rel)
            if arq is None or arq.suffix != ".ipes" or not arq.is_file():
                return self._resposta(400, {"erro": lingua.tr("modelos.invalido")})
            try:
                r = monta(arq)
            except Exception as e:                   # arquivo que o leitor não entende: dizer, não derrubar
                return self._resposta(500, {"erro": lingua.tr("modelos.nao_leu", arq=rel, erro=e)})
            r["arq"] = rel
            r["canais_saidas"] = canais_por_saida(r, aparencia_do_arquivo(arq))   # os blocos de várias saídas: um canal por saída
            r["cursores"] = cursores(r)                 # e o que o desenho do potenciômetro diz
            return self._resposta(200, poe_curtos(r))
        if rota == "/editor/controle":
            return self._resposta(200, painel_controle())
        if rota == "/editor/controle/exportar":        # o "Exportar C": o .zip para o alvo (?alvo=c2000&precisao=float)
            if not pedido_local(self, False):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_local")})
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                dados_zip, nome = exporta_c(q.get("alvo", "c2000"), q.get("precisao", "float"))
            except ErroMotor as e:
                return self._resposta(409, {"erro": str(e)})
            return self._resposta(200, dados_zip, "application/zip", {"Content-Disposition": f'attachment; filename="{nome}"'})
        if rota == "/editor/controle/biblioteca":      # os módulos prontos (pi, pwm, passa_baixa, rampa, pll, compensador) em Python e em C
            return self._resposta(200, {"modulos": biblioteca_controle()})
        if rota == "/editor/pendente":               # o Gecko do MaiSim tem algo não salvo? (para quem vai derrubá-lo: npm run maisim)
            try:                                     # o circuito, o controle e as cores, contra o arquivo aberto (situacao_gecko)
                sit = situacao_gecko()
                return self._resposta(200, {"pendente": sit["pendente"], "arquivo": editor["aberto"], "itens": sit["itens"],
                                            "motivo": lingua.tr("editor.itens_sem_salvar", itens=lista_itens(sit['itens'])) if sit["itens"] else ""})
            except Exception as e:                   # sem motor (Gecko fora do ar) ou arquivo ilegível: não dá para saber
                return self._resposta(200, {"pendente": None, "motivo": str(e)})
        if rota == "/biblioteca":
            return self._resposta(200, lista_biblioteca())
        if rota == "/ci":
            return self._resposta(200, lista_cis())
        if rota == "/editor/rodada":
            if parse_qs(u.query).get("vista"):           # a página do simu acompanhando (o gateway pergunta sem isso)
                run_online["visto"] = time.monotonic()
            r = dict(rodada)
            if not r.get("arquivo"):              # servidor recém-aberto: a última rodada gravada (o scope abre nela)
                ult = max(RODADAS.glob("*/scope_*.npz"), key=lambda f: f.stat().st_mtime, default=None)
                if ult is not None:
                    r["ultimo"] = relativo(ult)
            return self._resposta(200, r)
        if rota == "/editor/estado":
            if rodada.get("estado") in RODANDO and editor.get("ultimo"):
                return self._resposta(200, editor["ultimo"])
            def le():                                  # nunca no meio de uma edição (o circuito de antes do corte)
                with trava_edicao:
                    if rodada.get("estado") in RODANDO and editor.get("ultimo"):   # começou enquanto este pedido esperava
                        return editor["ultimo"]
                    return estado()
            return self._editor(le)
        if rota == "/editor/pot":                      # ?nome=&folha=: o R e a posição de um potenciômetro (as propriedades)
            q = parse_qs(u.query)
            def le_pot():                              # (lê o circuito do Gecko: também não no meio de uma edição)
                with trava_edicao:
                    return dict(zip(("R", "pos"), pot_le(pot_do_elemento(q.get("nome", [""])[0], q.get("folha", ["0"])[0]))))
            return self._editor(le_pot)
        if rota == "/editor/params":
            q = parse_qs(u.query)
            nome, dom, typ = q.get("nome", [""])[0], q.get("dom", [""])[0], q.get("typ", [""])[0]
            return self._editor(lambda: params_do_elemento(nome, dom, typ))
        return self._resposta(404, {"erro": lingua.tr("servidor.rota_desconhecida")})

    def _editor(self, f):
        try:
            if self._edita:
                with trava_edicao:
                    ocupado()                            # o ▶ pode ter vindo enquanto este pedido esperava o anterior
                    antes = editor.get("ultimo") if getattr(self, "_rota", None) in ROTAS_EDICAO else None
                    r = f()
            else:
                antes, r = None, f()
            aviso = aviso_janelas(isinstance(r, dict) and str(getattr(self, "_caminho", "")).startswith("/editor/"))
            if aviso and isinstance(r, dict):
                r["aviso_gecko"] = aviso
            if antes is not None and isinstance(r, dict):
                try:                                     # um sinal que o controle usa mudou de nome: a página pergunta
                    ren = renomes_com_uso(antes, editor.get("ultimo"))
                    if ren:
                        r["renomeados"] = ren
                except Exception as e:                   # a conferência não pode estragar a edição que já foi feita
                    print(f"renomeados: {e}", flush=True)
            return self._resposta(200, r)
        except ErroMotor as e:
            aviso = aviso_janelas(str(getattr(self, "_caminho", "")).startswith("/editor/"))
            return self._resposta(409, {"erro": str(e) + (f" ({aviso})" if aviso else ""), **getattr(e, "extra", {})})
        except (ValueError, TypeError, IndexError, AttributeError, KeyError) as e:
            return self._resposta(400, {"erro": lingua.tr("servidor.pedido_invalido", erro=e)})

    def do_POST(self):
        """Um pedido de mudança pode chegar duas vezes: quando a conexão cai no caminho (a ponte Windows ↔ WSL), a página repete
        com a mesma etiqueta (X-MaiSim-Pedido). Se o primeiro chegou, volta a resposta dele — a mudança não é feita de novo; se
        ele ainda está em andamento, espera por ele."""
        lingua.do_pedido(self.headers)
        self._pedido_id = None
        if not host_local(self):
            return self._resposta(421, {"erro": lingua.tr("servidor.so_local")})
        pid = str(self.headers.get("X-MaiSim-Pedido", ""))
        if not re.match(r"^[A-Za-z0-9-]{8,64}\Z", pid):
            return self._do_post()
        with trava_pedidos:
            feito = pedidos_feitos.get(pid)
            if feito is None:
                pedidos_feitos[pid] = ev = threading.Event()   # em andamento
        if feito is not None:
            if isinstance(feito, threading.Event):
                feito.wait(900)
                feito = pedidos_feitos.get(pid)
            if isinstance(feito, tuple):
                return self._resposta(*feito)
            return self._resposta(409, {"erro": lingua.tr("servidor.repetido_nao_terminou")})
        self._pedido_id = pid
        try:
            self._do_post()
        finally:
            self._pedido_id = None
            with trava_pedidos:
                if pedidos_feitos.get(pid) is ev:            # terminou sem resposta guardada
                    pedidos_feitos.pop(pid, None)
            ev.set()

    def _do_post(self):
        u = urlparse(self.path)
        rota = u.path[len(PREFIXO):] if u.path.startswith(PREFIXO + "/") else u.path
        self._rota = self._caminho = rota
        self._edita = False                              # (a mesma conexão atende vários pedidos)
        pedido_leitura.sim = False
        # todo POST (guardar e testar o controle, rodar, editar…): só a página do MaiSim, na própria máquina — sem isso, uma
        # página de fora mandaria um controle.py e o testaria (código rodando aqui); o X-MaiSim, só nas rotas do Claude
        if not pedido_local(self, rota.startswith("/claude/")):
            return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
        if rota.startswith("/msd/") and not pedido_local(self, True):   # o .msd grava no disco: só a página do MaiSim (X-MaiSim)
            return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
        if rota == "/msd/ver":                         # o .msd cru no corpo (sem base64: as rodadas são grandes), com teto
            try:
                n = int(self.headers.get("Content-Length", 0))
            except ValueError:
                n = -1
            if not 0 < n <= msd.MAX_BYTES:
                return self._resposta(413, {"erro": lingua.tr("msd.grande", mb=msd.MAX_BYTES // 2**20, max=msd.MAX_ARQS)})
            msd_limpa_cache()
            MSD_CACHE.mkdir(parents=True, exist_ok=True)
            token = uuid.uuid4().hex
            f = MSD_CACHE / f"{token}.msd"
            try:
                with open(f, "wb") as out:
                    while n > 0:
                        bloco = self.rfile.read(min(n, 1 << 20))
                        if not bloco:
                            break
                        out.write(bloco); n -= len(bloco)
                return self._resposta(200, msd_previa(f, token))
            except (ValueError, OSError) as e:
                f.unlink(missing_ok=True)
                return self._resposta(400, {"erro": str(e)})
        try:
            corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self._resposta(400, {"erro": lingua.tr("servidor.json_invalido")})
        if rota in ("/conta/nuvem/enviar", "/conta/nuvem/baixar", "/conta/nuvem/apagar", "/conta/nuvem/tudo"):   # o painel Nuvem
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            return self._resposta(*nuvem_desktop_rota(rota.rsplit("/", 1)[1], corpo))
        if rota in ("/conta/entrar", "/conta/cancelar", "/conta/sair"):   # entrar pelo código do aparelho, desistir, sair
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            if CONTA.online:
                return self._resposta(404, {"erro": lingua.tr("servidor.rota_desconhecida")})
            return self._resposta(200, {"/conta/entrar": CONTA.entra, "/conta/cancelar": CONTA.cancela, "/conta/sair": CONTA.sai}[rota]())
        if rota in ("/nuvem/compartilhados/abrir", "/nuvem/compartilhados/remover", "/nuvem/compartilhados/enviar",
                    "/nuvem/compartilhados/resolver"):   # Compartilhados comigo: grava no disco e fala com a nuvem (X-MaiSim)
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            return self._resposta(*compartilhados_rota(rota.rsplit("/", 1)[1], corpo))
        if rota.startswith("/nuvem/"):                 # a nuvem (online): o gateway liga e pede para sincronizar
            return self._resposta(*nuvem_rota(rota, corpo))
        if rota.startswith("/online/"):                # o MaiSim online: o gateway manda o teto do Run do plano
            return self._resposta(*online_rota(rota, corpo))
        if rota.startswith("/scripts/ia/"):              # a IA do script: pedir, nova conversa, aplicar, descartar
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            acoes = {"/scripts/ia/pedir": lambda: script_ia_pede(corpo.get("nome"), corpo.get("texto", ""), corpo.get("modelo", ""),
                                                                 corpo.get("esforco", ""), corpo.get("ia", "claude")),
                     "/scripts/ia/nova": lambda: script_ia_nova(corpo.get("nome")),
                     "/scripts/ia/aplicar": lambda: script_ia_aplica(corpo.get("nome"), corpo.get("recusados") or []),
                     "/scripts/ia/descartar": lambda: script_ia_descarta(corpo.get("nome"))}
            if rota not in acoes:
                return self._resposta(404, {"erro": lingua.tr("servidor.rota_desconhecida")})
            try:
                return self._resposta(200, acoes[rota]())
            except Exception as e:                       # ErroMotor, ErroScript: 409 com o motivo
                return self._resposta(409, {"erro": str(e)})
        if rota in ("/scripts/salvar", "/scripts/apagar", "/scripts/rodar", "/scripts/pasta/criar", "/scripts/pasta/apagar",
                    "/scripts/copiar_exemplo", "/scripts/mover", "/scripts/renomear"):   # o modo script (#258): grava e roda código
            if not pedido_local(self, True):           # aqui: só a página do MaiSim (X-MaiSim)
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            import modo_script
            try:
                if rota == "/scripts/salvar":
                    return self._resposta(200, modo_script.salva(corpo.get("nome"), corpo.get("codigo"), bool(corpo.get("sobrescrever"))))
                if rota == "/scripts/apagar":
                    r = modo_script.apaga(corpo.get("nome"))
                    script_conversas_seguem(corpo.get("nome"))
                    return self._resposta(200, r)
                if rota == "/scripts/pasta/criar":
                    return self._resposta(200, modo_script.cria_pasta(corpo.get("nome")))
                if rota == "/scripts/pasta/apagar":
                    r = modo_script.apaga_pasta(corpo.get("nome"))
                    script_conversas_seguem(corpo.get("nome"), pasta=True)
                    return self._resposta(200, r)
                if rota == "/scripts/mover":            # a conversa da IA de cada script vai junto
                    r = modo_script.move(corpo.get("nome"), corpo.get("destino", ""))
                    script_conversas_seguem(corpo.get("nome"), r["nome"], pasta=not (modo_script.pasta_scripts() / f"{r['nome']}.py").is_file())
                    return self._resposta(200, r)
                if rota == "/scripts/copiar_exemplo":
                    return self._resposta(200, modo_script.copia_exemplo(corpo.get("nome"), corpo.get("destino", "")))
                if rota == "/scripts/renomear":
                    r = modo_script.renomeia(corpo.get("nome"), corpo.get("novo", ""))
                    script_conversas_seguem(corpo.get("nome"), r["nome"], pasta=not (modo_script.pasta_scripts() / f"{r['nome']}.py").is_file())
                    return self._resposta(200, r)
                return self._resposta(200, modo_script.roda(corpo.get("nome"), corpo.get("grupo", "meus"), corpo.get("rodada", "substitui")))
            except modo_script.ErroScript as e:
                return self._resposta(409, {"erro": str(e)})
        if rota.startswith("/atualizacao/"):           # verificar agora, o canal, a procura sozinha, atualizar: só a página do MaiSim (X-MaiSim)
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            acoes = {"/atualizacao/verificar": ATUALIZA.verifica, "/atualizacao/canal": lambda: ATUALIZA.muda_canal(corpo.get("canal")),
                     "/atualizacao/sozinho": lambda: ATUALIZA.muda_sozinho(corpo.get("sozinho")),
                     "/atualizacao/aplicar": ATUALIZA.aplica}
            if rota not in acoes:
                return self._resposta(404, {"erro": lingua.tr("servidor.nao_achei")})
            try:
                return self._resposta(200, acoes[rota]())
            except (ValueError, OSError) as e:
                return self._resposta(400, {"erro": str(e), **ATUALIZA.estado()})
        if rota == "/msd/importar":                    # {token, nome, rodadas: [pastas], substituir}: grava o que a prévia mostrou
            return self._editor(lambda: msd_importa(corpo))
        if rota.startswith("/claude/"):                # o login do Claude do MaiSim
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            acoes = {"/claude/login": claude_login_inicia, "/claude/instalar": lambda: claude_instala_inicia(corpo.get("ia", "claude")), "/claude/codigo": lambda: claude_login_codigo(corpo.get("codigo", "")),
                     "/claude/cancelar": lambda: (claude_login_cancela(), claude_estado())[1], "/claude/sair": claude_sai,
                     # as contas das outras IAs: {"ia": id}
                     "/claude/ia/entrar": lambda: ia_conta(corpo.get("ia"), "entra"),
                     "/claude/ia/codigo": lambda: ia_conta(corpo.get("ia"), "codigo", corpo.get("codigo", "")),
                     "/claude/ia/cancelar": lambda: ia_conta(corpo.get("ia"), "cancela"),
                     "/claude/ia/sair": lambda: ia_conta(corpo.get("ia"), "sai"),
                     # o "pedir ao Claude" (passo 3b): pedido, parar, conversa nova, anexos, proposta descartada ou aplicada
                     "/claude/pedir": lambda: claude_pede(corpo.get("texto", ""), float(corpo.get("dt", 0)), float(corpo.get("tfim", 0)),
                                                          corpo.get("modelo", ""), corpo.get("esforco", ""), corpo.get("autonomo", 0),
                                                          corpo.get("ia", "claude")),
                     "/claude/parar": lambda: (claude_para(), claude_pedido_estado())[1], "/claude/nova": claude_nova,
                     "/claude/anexo": lambda: claude_anexa(corpo.get("nome", ""), corpo.get("dados", "")),
                     "/claude/tira_anexo": lambda: claude_tira_anexo(corpo.get("nome", "")),
                     "/claude/descartar": claude_descarta, "/claude/aplicada": lambda: claude_aplicada(corpo.get("antes"), corpo.get("aplicado"),
                                                                                  corpo.get("recusados")),
                     "/claude/desfeita": claude_desfeita,
                     "/claude/testar": lambda: claude_testa(float(corpo.get("dt", 1e-6))),
                     "/claude/memoria": lambda: grava_memoria(corpo.get("texto", "")),
                     # os contextos salvos (contextos.py)
                     "/claude/contexto/salvar": lambda: claude_contexto_salva(corpo),
                     "/claude/contexto/mudar": lambda: dict(_ctx(lambda: contextos.muda(CONTEXTOS, corpo.get("id", ""), corpo.get("titulo"),
                                                                                    corpo.get("etiquetas"), corpo.get("resumo"))), lista=claude_contextos()),
                     "/claude/contexto/apagar": lambda: (_ctx(lambda: contextos.apaga(CONTEXTOS, corpo.get("id", ""))), claude_contextos())[1],
                     "/claude/contexto/usar": lambda: claude_contexto_usa(corpo.get("id", ""), bool(corpo.get("usar", True))),
                     "/claude/contexto/importar": lambda: claude_contexto_importa(corpo.get("dados"), corpo.get("nome", "")),
                     "/claude/contexto/resumo_ia": lambda: claude_contexto_resumo_ia(corpo.get("id", ""), corpo.get("modelo", ""), corpo.get("esforco", ""),
                                                                                     corpo.get("ia", "claude"))}
            if rota not in acoes:
                return self._resposta(404, {"erro": lingua.tr("servidor.nao_achei")})
            return self._editor(acoes[rota])
        # simulando, nada muda o circuito nem o que vai para o scope (22/10: a ponta, o "fora", a cor e apagar arquivo escapavam)
        if rota in ("/editor/abrir", "/editor/cmd", "/editor/cmds", "/editor/novo", "/editor/mede", "/editor/salvar", "/editor/fio", "/editor/desfazer",
                    "/editor/biblioteca", "/editor/ci", "/editor/fonte_sinal", "/editor/copiar", "/editor/colar", "/editor/grupo", "/editor/variavel",
                    "/editor/ponta", "/editor/fora", "/editor/destino", "/editor/cor", "/editor/apagar_arquivo", "/editor/fechar",
                    "/editor/solver", "/editor/separar", "/editor/pot", "/editor/peca", "/editor/abrir_gravacao"):
            try:
                ocupado()
            except ErroMotor as e:
                return self._resposta(409, {"erro": str(e)})
            # (_editor: com a trava das edições, e a conferência de novo dentro dela; apagar um arquivo não mexe no Gecko e pode esperar a rede)
            self._edita = rota != "/editor/apagar_arquivo"
            if editor.get("fechado") and rota not in ("/editor/fechar", "/editor/novo", "/editor/abrir", "/editor/abrir_gravacao", "/editor/salvar", "/editor/apagar_arquivo", "/editor/desfazer"):
                marca_fechado(False)                   # o 1º componente: deixa de estar fechado (abrir e novo cuidam disso eles mesmos)
        if rota == "/editor/abrir":                    # modo: (nada) | descartar | manter (o mesmo modelo, com as mudanças do Gecko) | salvar
            def abrir():
                arq = modelo_em(RAIZ / str(corpo.get("arq", "")))
                if arq is None or arq.suffix != ".ipes" or not arq.is_file():
                    raise ErroMotor(lingua.tr("modelos.invalido"))
                modo = str(corpo.get("modo") or ("descartar" if corpo.get("descartar") else ""))
                if modo not in ("", "descartar", "manter", "salvar"):
                    raise ErroMotor(lingua.tr("editor.abrir_modo"))
                mesmo = bool(editor.get("aberto")) and (RAIZ / editor["aberto"]).resolve() == arq
                if mesmo and modo in ("", "manter"):     # o mesmo arquivo: nunca reabre (só no descartar) — entrar de novo na edição
                    sit = situacao_gecko()              # não pode jogar fora nada; o controle e as cores de trabalho ficam
                    if modo == "" and sit["circuito"] and not sit["visto"]:
                        raise ErroConflito(lingua.tr("editor.conflito_nao_visto", nome=nome_aberto()), conflito=True, mesmo=True, aberto=editor.get("aberto"),
                                           salvavel=aberto_salvavel(), itens=sit["itens"])
                    r = estado()
                    r["mantido"] = sit["pendente"]
                    return r
                if modo == "manter":
                    raise ErroMotor(lingua.tr("editor.manter_so_aberto"))
                confere_limites_do_arquivo(arq)         # antes de salvar ou trocar qualquer coisa
                if modo == "salvar":                    # grava o modelo do Gecko no arquivo dele e então abre o pedido
                    salva_aberto()
                elif modo == "" and not editor.get("fechado"):   # fechado: nada a perder
                    sit = situacao_gecko()
                    if sit["pendente"]:
                        raise ErroConflito(lingua.tr("editor.conflito_abrir", nome=nome_aberto(), itens=lista_itens(sit['itens'])),
                                           conflito=True, mesmo=False, aberto=editor.get("aberto"), salvavel=aberto_salvavel(), itens=sit["itens"])
                abre(arq)
                marca_aberto(relativo(arq))
                marca_fechado(False)
                carrega_controle_de(arq)                # o controle salvo junto (<nome>.controle.json), ou o padrão
                editor["lingua_aberto"] = lingua.atual()   # (um exemplo abre no idioma do pedido: o "salvar como" o segue)
                carrega_aparencia_de(arq)               # e a aparência (<nome>.aparencia.json)
                esquece(tudo=True)                      # outro modelo: o desfazer recomeça
                r = estado()
                marca_base()
                return r
            return self._editor(abrir)
        if rota == "/editor/cmd":
            def cmd():
                antes = editor.get("ultimo")
                op = str(corpo.get("op", ""))
                a = normaliza(op, list(corpo.get("args", [])))
                if op == "MOVE" and len(a) == 3 and "#" not in str(a[0]) and NOME.match(str(a[0])) and \
                        min(int(float(a[1])), int(float(a[2]))) < 1:      # além da beira da folha principal: abre espaço
                    return move_grupo([str(a[0])], [], None, None, "0", para=(int(float(a[1])), int(float(a[2]))))
                plano = executa(op, a)
                r = estado()
                if migra_aparencia(antes, r):             # a ponta, a garra e a cor seguem o medidor renomeado
                    r = estado()
                if plano:
                    r["terminal"] = confere_terminal(r, plano)
                return r
            poe = corpo.get("op") in ("CREATE", "MOVE", "ROTATE") and isinstance(corpo.get("args"), list)
            return self._editor(com_desfazer(corta_ao_por(cmd, corpo["args"][:1]) if poe else cmd, corpo.get("descr") or corpo.get("op")))
        if rota in ("/editor/copiar", "/editor/grupo"):  # a seleção: {nomes (ou nome), fios: [[[x, y], …], …], folha} (+ acao, dx, dy)
            nomes = [str(n) for n in (corpo.get("nomes") or ([corpo["nome"]] if corpo.get("nome") else []))]
            fios = corpo.get("fios") or []
            if not all(NOME.match(n) for n in nomes) or not isinstance(fios, list) or len(nomes) + len(fios) > 2000 or \
                    not all(isinstance(w, list) and all(isinstance(p, list) and len(p) == 2 for p in w) for w in fios):
                return self._resposta(400, {"erro": lingua.tr("editor.selecao_invalida")})
            folha, acao = str(corpo.get("folha", "0")), ("copiar" if rota == "/editor/copiar" else str(corpo.get("acao", "")))
            if acao == "copiar":
                return self._editor(lambda: copia_grupo(nomes, fios, folha))
            if acao == "mover":
                return self._editor(com_desfazer(corta_ao_por(lambda: move_grupo(nomes, fios, int(corpo.get("dx", 0)), int(corpo.get("dy", 0)), folha)),
                                                 corpo.get("descr") or lingua.tr("editor.desfazer_grupo_movido"), manter_se_falhar=True))
            if acao == "apagar":
                return self._editor(com_desfazer(lambda: apaga_grupo(nomes, fios, folha), corpo.get("descr") or lingua.tr("editor.desfazer_grupo_apagado"), manter_se_falhar=True))
            return self._resposta(400, {"erro": lingua.tr("editor.grupo_acao")})
        if rota == "/editor/colar":                     # {x, y, folha}: insere a cópia guardada (o canto de cima à esquerda em x, y)
            alvos_c = corpo.get("folhas") if isinstance(corpo.get("folhas"), list) else None     # vários SMs iguais de uma vez
            return self._editor(com_desfazer(corta_ao_por(lambda: cola_grupo(int(corpo.get("x", 0)), int(corpo.get("y", 0)), str(corpo.get("folha", "0")), alvos_c)),
                                             corpo.get("descr") or lingua.tr("editor.desfazer_colado"), manter_se_falhar=True))
        if rota == "/editor/biblioteca":                # acao: salvar (nome, folha, nome_lib, sobrescrever) | inserir (nome_lib, x, y, folha)
            acao = str(corpo.get("acao", ""))
            if acao == "salvar":
                return self._editor(lambda: salva_sub(str(corpo.get("nome", "")), str(corpo.get("folha", "0")), str(corpo.get("nome_lib", "")).strip(),
                                                      bool(corpo.get("sobrescrever"))))
            if acao == "inserir":
                return self._editor(com_desfazer(corta_ao_por(lambda: insere_sub(str(corpo.get("nome_lib", "")), int(corpo.get("x", 0)), int(corpo.get("y", 0)),
                                                                    str(corpo.get("folha", "0")))), corpo.get("descr") or lingua.tr("editor.desfazer_sub_biblioteca"),
                                                 manter_se_falhar=True))
            return self._resposta(400, {"erro": lingua.tr("biblioteca.acao")})
        if rota == "/editor/ci":                       # acao: inserir (id, x, y, folha)
            if str(corpo.get("acao", "")) != "inserir":
                return self._resposta(400, {"erro": lingua.tr("biblioteca.acao")})
            ident = str(corpo.get("id", ""))
            return self._editor(com_desfazer(corta_ao_por(lambda: insere_ci(ident, int(corpo.get("x", 0)), int(corpo.get("y", 0)), str(corpo.get("folha", "0")))),
                                             corpo.get("descr") or lingua.tr("editor.desfazer_ci", id=ident), manter_se_falhar=True))
        if rota == "/editor/separar":                 # {nome, folhas}: corta o fio debaixo de uma peça em curto (e o nome repetido)
            nome, fs = str(corpo.get("nome", "")), corpo.get("folhas") or ["0"]
            if not nome or not isinstance(fs, list) or not 1 <= len(fs) <= 200 or not all(FOLHA.match(str(f)) for f in fs):
                return self._resposta(400, {"erro": lingua.tr("editor.selecao_invalida")})
            def sep():
                with trava_edicao:
                    folhas = (editor.get("ultimo") or estado())["folhas"]
                    for f in fs:                       # recusa antes de mexer (e sem um passo vazio no desfazer)
                        c = ((folhas.get(str(f)) or {}).get("curtos") or {}).get(nome)
                        if not c or not c["corta"]:
                            raise ErroMotor(lingua.tr("editor.nao_separa" if c else "editor.nao_em_curto", nome=nome))
                    return com_desfazer(lambda: separa([(f, nome) for f in dict.fromkeys(map(str, fs))]),
                                        corpo.get("descr") or lingua.tr("editor.desfazer_separado", nome=nome))()
            return self._editor(sep)
        if rota == "/editor/ponta":                   # {canal, sinal "+"|"-", componente}: em que componente fica a ponta (vazio: automático)
            def ponta():
                canal, sinal, comp = str(corpo.get("canal", "")), str(corpo.get("sinal", "")), str(corpo.get("componente", ""))
                if not CANAL.match(canal) or sinal not in ("+", "-") or (comp and not NOME.match(comp)):
                    raise ErroMotor(lingua.tr("editor.ponta_invalida"))
                with trava_aparencia:
                    a = le_aparencia()
                    p = a["pontas"].setdefault(canal, {})
                    if comp:
                        p[sinal] = comp
                    else:
                        p.pop(sinal, None)
                    grava_aparencia(a)
                return estado()
            return self._editor(ponta)
        if rota in ("/editor/fora", "/editor/destino"):
            # /editor/destino {uid, scope, controle}: para onde vai o sinal deste componente (as duas caixinhas do painel);
            # /editor/fora {uid, fora}, o de antes: fora dos dois (ou de volta aos dois)
            def destino():
                uid = str(corpo.get("uid", ""))
                if not UID.match(uid):
                    raise ErroMotor(lingua.tr("editor.fora_invalido"))
                if rota == "/editor/fora":
                    vai = {"scope": not corpo.get("fora"), "controle": not corpo.get("fora")}
                else:
                    if not all(isinstance(corpo.get(k), bool) for k in DESTINOS):
                        raise ErroMotor(lingua.tr("editor.destino_invalido"))
                    vai = {k: corpo[k] for k in DESTINOS}
                with trava_aparencia:
                    a = le_aparencia()
                    for k in DESTINOS:
                        a["fora_" + k] = sorted(set(a["fora_" + k]) - {uid} | (set() if vai[k] else {uid}))
                    grava_aparencia(a)
                return estado()
            return self._editor(destino)
        if rota == "/editor/cor":                     # {canal, cor}: a cor do canal (cor vazia volta ao padrão)
            def cor():
                canal, c = str(corpo.get("canal", "")), str(corpo.get("cor", ""))
                if not CANAL.match(canal) or (c and not COR.match(c)):
                    raise ErroMotor(lingua.tr("editor.cor_invalida"))
                with trava_aparencia:
                    cs = le_cores()
                    if c:
                        cs[canal] = c.lower()
                    else:
                        cs.pop(canal, None)
                    grava_cores(cs)
                return estado()
            return self._editor(cor)
        if rota == "/editor/controle/compara":         # o "Comparar Python × C": duas rodadas, coluna a coluna
            try:
                return self._resposta(200, compara_rodadas(corpo.get("a"), corpo.get("b")))
            except ErroMotor as e:
                return self._resposta(409, {"erro": str(e)})
        if rota in ("/editor/controle/projeto", "/editor/controle/projeto/compara"):   # a tela de projeto: só lê o circuito e o painel
            try:
                return self._resposta(200, projeta_controle(corpo, rota.endswith("/compara")))
            except projeto_controle.ErroProjeto as e:
                return self._resposta(409, {"erro": str(e)})
        if rota == "/editor/controle/testar":          # roda iniciar() e alguns passo() sem simular (o validador do painel)
            try:
                return self._resposta(200, testa_controle(float(corpo.get("dt", 1e-6))))
            except ErroControle as e:
                saida = ESTADO.with_name("teste_controle") / "controle.log"
                return self._resposta(200, {"ok": False, "erro": str(e), "linha": e.linha, "rastro": e.rastro, "arquivo": e.arquivo,
                                            "saida": saida.read_text()[-3000:] if saida.exists() else ""})
            except ErroMotor as e:
                return self._resposta(409, {"erro": str(e), **getattr(e, "extra", {})})   # (confirmar_controle: o dono e a digital)
            except (ValueError, TypeError) as e:
                return self._resposta(400, {"erro": lingua.tr("servidor.pedido_invalido", erro=e)})
        if rota == "/editor/controle/renomeia":        # pares [[de, para], …]: o código (entre aspas), os cartões, as atuações e os acionamentos
            if rodada.get("estado") in RODANDO:
                return self._resposta(409, {"erro": lingua.tr("controle.travado_rodando")})
            def renomeia():
                pares = corpo.get("pares")
                if not isinstance(pares, list) or not all(isinstance(q, list) and len(q) == 2 and all(isinstance(x, str) and NOME_TROCA.match(x) for x in q) for q in pares):
                    raise ErroMotor(lingua.tr("controle.pares_invalidos"))
                antes = le_controle()
                c, n = renomeia_no_controle(antes, pares)
                c = confere_controle(c)
                grava_controle(c)
                segue_confianca(antes, c)
                r = painel_controle(c)
                r["trocas"] = n
                return r
            return self._editor(renomeia)
        if rota == "/editor/controle":                 # guarda a configuração do controle (sempre; erros de sintaxe voltam)
            if editor.get("fechado"):                  # fechado: nada a controlar (e o abrir/novo de depois não perguntaria)
                return self._resposta(409, {"erro": lingua.tr("editor.nenhum_aberto")})
            if rodada.get("estado") in RODANDO:
                return self._resposta(409, {"erro": lingua.tr("controle.travado_rodando")})
            def guarda():
                if corpo.get("controle_id") not in (None, editor["controle_id"]):
                    raise ErroMotor(lingua.tr("controle.outro_circuito"))
                pedido = corpo.get("controle") or {}
                antes = le_controle()
                if isinstance(pedido, dict):             # quem não manda o controle em C ou as escolhas da tela de projeto não os apaga
                    pedido = {**{k: antes[k] for k in ("c", "projeto") if k in antes}, **pedido}
                c = segue_codigo(confere_controle(pedido), editor.get("ultimo"))
                grava_controle(c)
                segue_confianca(antes, c)               # editou o que já confiava: o novo é seu
                return painel_controle(c)
            return self._editor(guarda)
        if rota == "/editor/controle/confiar":         # {digital}: "Rodar o código" de outra pessoa (só a página do MaiSim, X-MaiSim)
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("servidor.so_pagina_local")})
            return self._editor(lambda: confia_de_fora(corpo.get("digital")))
        if rota == "/editor/fonte_sinal":
            def fonte():
                nome = str(corpo.get("nome", ""))
                if not NOME.match(nome):
                    raise ErroMotor(lingua.tr("editor.nome_invalido", nome=repr(nome)))
                return fonte_sinal(nome, str(corpo.get("sinal", "")).strip(), corpo.get("folhas"))
            return self._editor(com_desfazer(fonte, corpo.get("descr") or lingua.tr("editor.desfazer_fonte_sinal"), manter_se_falhar=True))
        if rota == "/editor/apagar_arquivo":
            return self._editor(lambda: apaga_arquivo(corpo.get("arq", ""), de_vez=corpo.get("de_vez") is True,
                                                      da_nuvem=corpo.get("da_nuvem") if isinstance(corpo.get("da_nuvem"), str) else None))
        if rota == "/editor/desfazer":
            def desfazer():
                with trava_edicao:
                    editor["cortes"] = None
                    if not pilha:
                        raise ErroMotor(lingua.tr("editor.nada_para_desfazer"))
                    arq, descr = pilha.pop()
                    abre(arq)
                    reabriu()
                    r = estado()
                    r["desfeito"] = descr
                    arq.unlink(missing_ok=True)
                    return r
            return self._editor(desfazer)
        if rota == "/editor/cmds":                     # a mesma mudança em vários subcircuitos iguais (SUBCIRCUIT.k#nome)
            def cmds():
                lst = corpo.get("cmds")
                if not isinstance(lst, list) or not 1 <= len(lst) <= 400:
                    raise ErroMotor(lingua.tr("editor.lote_tamanho"))
                ultimo0 = editor.get("ultimo")              # o estado de antes (a ponta e a cor seguem o medidor renomeado)
                pedidos = [(str(c.get("op", "")), normaliza(str(c.get("op", "")), list(c.get("args", [])))) for c in lst]
                for op, a in pedidos:                     # confere todos antes
                    comando(op, a)
                antes = estado() if any((op in ("CREATE", "MOVE") and "#" in str(a[0]) and talvez_terminal(op, a))
                                        or (op == "SETP" and str(a[1]) in ("blockSizeX", "blockSizeY")) for op, a in pedidos) else None
                if antes:                                 # terminal sem borne livre, bloco pequeno demais: antes de mexer
                    tams = {}                             # largura e altura do mesmo bloco no lote: confere com as duas
                    for op, a in pedidos:
                        if op in ("CREATE", "MOVE"):
                            plano_terminal(op, a, antes)
                        elif op == "SETP" and str(a[1]) in ("blockSizeX", "blockSizeY"):
                            tams[str(a[0])] = confere_tamanho(antes, str(a[0]), str(a[1]), int(float(a[2])), tams.get(str(a[0])))
                planos = []
                for k, (op, a) in enumerate(pedidos):     # cada pedido num subcircuito diferente: o estado de antes serve
                    try:
                        planos.append(executa(op, a, antes))
                    except ErroMotor as e:
                        raise ErroMotor(lingua.tr("editor.lote_falhou", k=k, n=len(pedidos), onde=str(a[0]) if a else op, erro=e))
                    if op == "SETP" and str(a[1]) in ("blockSizeX", "blockSizeY") and k + 1 < len(pedidos):
                        antes = estado()                  # o bloco mudou (e o arquivo foi reaberto): o próximo confere com o novo
                r = estado()
                if migra_aparencia(ultimo0, r):
                    r = estado()
                if planos and planos[0]:
                    r["terminal"] = confere_terminal(r, planos[0])
                return r
            poe = [(c.get("args") or [""])[0] for c in corpo["cmds"] if isinstance(c, dict) and c.get("op") in ("CREATE", "MOVE", "ROTATE")
                   and isinstance(c.get("args") or [""], list)] if isinstance(corpo.get("cmds"), list) else []
            return self._editor(com_desfazer(corta_ao_por(cmds, poe) if poe else cmds, corpo.get("descr") or lingua.tr("editor.desfazer_lote"), manter_se_falhar=True))   # parte pode ter sido aplicada
        if rota in ("/editor/novo", "/editor/fechar"):
            fechar = rota == "/editor/fechar"
            def novo():                                # modo: (nada) | descartar | salvar — como no abrir
                modo = str(corpo.get("modo") or ("descartar" if corpo.get("descartar") else ""))
                if modo == "salvar":
                    salva_aberto()
                elif modo != "descartar" and not editor.get("fechado"):
                    sit = situacao_gecko()
                    if sit["pendente"]:
                        raise ErroConflito(lingua.tr("editor.conflito_fechar" if fechar else "editor.conflito_novo", nome=nome_aberto(),
                                                     itens=lista_itens(sit['itens'])),
                                           conflito=True, mesmo=False, novo=True, aberto=editor.get("aberto"), salvavel=aberto_salvavel(),
                                           itens=sit["itens"])
                MOTOR.cmd("CLEAR")
                muda_solver(0)                       # o CLEAR deixa o método de integração do circuito de antes: o novo nasce no padrão
                marca_aberto(None)
                editor["novo_desde"] = time.time()   # as rodadas deste circuito novo (vão junto quando ele ganhar nome)
                marca_fechado(fechar)
                if fechar:
                    esquece(tudo=True)               # fechado não se desfaz (o circuito está no arquivo, se foi salvo); as cópias saem do disco
                claude_esquece("(sem arquivo)")      # folha nova: conversa nova com o Claude  # i18n-ok (a chave da conversa)
                esquece_vistas("")                   # e sem o que foi nas mensagens da folha sem arquivo de antes
                troca_controle(controle_padrao())
                grava_aparencia({})
                r = estado()
                marca_base()
                return r
            return self._editor(novo if fechar else com_desfazer(novo, lingua.tr("editor.desfazer_folha_em_branco")))
        if rota == "/editor/abrir_gravacao":           # {arq: o scope_*.npz, modo: (nada) | descartar | salvar, como no abrir}
            return self._editor(lambda: abre_gravacao(corpo.get("arq"), str(corpo.get("modo") or "")))
        if rota == "/editor/mede":
            def mede():
                nome, tipo = str(corpo.get("nome", "")), str(corpo.get("tipo", ""))
                if not NOME.match(nome):
                    raise ErroMotor(lingua.tr("editor.nome_invalido", nome=repr(nome)))
                if tipo == "V":
                    n1, n2 = str(corpo.get("no1", "")).strip(), str(corpo.get("no2", "")).strip()
                    if not (n1 and ROTULO.match(n1) and ROTULO.match(n2)):
                        raise ErroMotor(lingua.tr("editor.mede_nos"))
                    return acopla(nome, [n1, n2 or "NIX_NIX_NIX", "0"], folhas=corpo.get("folhas"))
                if tipo == "I":
                    comp = str(corpo.get("componente", ""))
                    if not NOME.match(comp):
                        raise ErroMotor(lingua.tr("editor.componente_invalido", comp=repr(comp)))
                    return acopla(nome, [comp, "NIX_NIX_NIX", "0"], ref=comp, folhas=corpo.get("folhas"))
                if tipo == "G":                          # GATE: a chave que ele comanda (o mesmo acoplamento do amperímetro)
                    comp = str(corpo.get("componente", ""))
                    ult = editor.get("ultimo") or {"folhas": {}}
                    tipos = {e["tipo"] for f in (corpo.get("folhas") or ["0"]) for e in ult["folhas"].get(str(f), {"elementos": []})["elementos"]
                             if e["nome"] == comp}
                    if not NOME.match(comp) or (tipos and not tipos & CHAVES):
                        raise ErroMotor(lingua.tr("editor.nao_e_chave", comp=repr(comp)))
                    return acopla(nome, [comp, "NIX_NIX_NIX", "0"], ref=comp, folhas=corpo.get("folhas"))
                ult = editor.get("ultimo") or {"folhas": {}}
                def els_de(n):                          # os elementos com este nome nas folhas pedidas
                    return [e for f in (corpo.get("folhas") or ["0"]) for e in ult["folhas"].get(str(f), {"elementos": []})["elementos"] if e["nome"] == n]
                def tipos_de(n):                        # os tipos com este nome nas folhas pedidas (vazio: o Gecko decide)
                    return {e["tipo"] for e in els_de(n)}
                if tipo == "H":                          # TF: H(s) = num/den — polinômios em s (texto ou lista, crescentes) ou
                    if tipos_de(nome) and tipos_de(nome) != {"TF"}:   # polos, zeros e ganho (a conta em numpy; só os polinômios vão)
                        raise ErroMotor(lingua.tr("editor.tf_nao_e_tf", comp=repr(nome)))
                    try:
                        if corpo.get("polos") is not None or corpo.get("zeros") is not None:
                            num, den = tf.de_polos_zeros(corpo.get("zeros") or [], corpo.get("polos") or [], corpo.get("ganho", 1))
                        else:
                            num, den = tf.polinomio(corpo.get("num"), "num"), tf.polinomio(corpo.get("den"), "den")
                        num, den = tf.valida(num, den)
                    except tf.ErroTF as x:
                        quem = {"num": "editor.tf_quem_num", "den": "editor.tf_quem_den", "zeros": "editor.tf_quem_zeros", "polos": "editor.tf_quem_polos"}
                        raise ErroMotor(lingua.tr(x.chave, **{k: lingua.tr(quem[v]) if k == "quem" else v for k, v in x.args_tr.items()}))
                    return grava_tf(nome, num, den, folhas=corpo.get("folhas"))
                if tipo == "P":                          # Pv: a chave (ou o diodo) que ele aquece — a perda dela vira calor no nó térmico
                    comp = str(corpo.get("componente", ""))
                    if not NOME.match(comp) or (tipos_de(comp) and not tipos_de(comp) & COM_PERDA) or \
                            ("R" in tipos_de(comp) and not any(e["dom"] == "LK" for e in els_de(comp))):
                        raise ErroMotor(lingua.tr("editor.sem_perda", comp=repr(comp)))
                    return acopla(nome, [comp, "NIX_NIX_NIX", "0"], ref=comp, folhas=corpo.get("folhas"), dominio="THERM")
                if tipo == "T":                          # TEMP: a temperatura entre dois rótulos térmicos (como o voltímetro)
                    n1, n2 = str(corpo.get("no1", "")).strip(), str(corpo.get("no2", "")).strip()
                    if not (n1 and ROTULO.match(n1) and ROTULO.match(n2)):
                        raise ErroMotor(lingua.tr("editor.mede_nos"))
                    termicos = rotulos_termicos(ult, corpo.get("folhas"))   # um rótulo do circuito ou do controle não tem temperatura
                    fora = [x for x in (n1, n2) if x and x not in termicos]
                    if fora:
                        raise ErroMotor(lingua.tr("editor.nao_termico", rot=", ".join(fora), lista=", ".join(sorted(termicos)) or "—"))
                    return acopla(nome, [n1, n2 or "NIX_NIX_NIX", "0"], folhas=corpo.get("folhas"))
                if tipo == "F":                          # FLOW: a perda de um Pv (total, de condução ou de chaveamento)
                    pv, lc = str(corpo.get("componente", "")), str(corpo.get("losscomp") or "total")
                    if not NOME.match(pv) or (tipos_de(pv) and not tipos_de(pv) & COM_FLUXO) or \
                            any(e["dom"] != "THERM" for e in els_de(pv) if e["tipo"] in COM_FLUXO):
                        raise ErroMotor(lingua.tr("editor.nao_e_pv", comp=repr(pv)))
                    if lc not in PERDAS:
                        raise ErroMotor(lingua.tr("editor.losscomp", lista=", ".join(PERDAS)))
                    if tipos_de(pv) and "Pv" not in tipos_de(pv):
                        lc = "total"                     # Rth, Cth, fonte de calor, DT: o fluxo de calor (o losscomp não vale)
                    return acopla(nome, [pv, "NIX_NIX_NIX", "0"], ref=pv, folhas=corpo.get("folhas"), losscomp=lc)
                def motor_de(n):                        # o elemento da máquina com este nome (o 1º das folhas pedidas), ou None
                    return next((e for f in (corpo.get("folhas") or ["0"]) for e in ult["folhas"].get(str(f), {"elementos": []})["elementos"]
                                 if e["nome"] == n and e.get("grandezas")), None)
                if tipo == "L":                          # a máquina: o torque de carga vem do sinal de controle com este rótulo
                    s = str(corpo.get("sinal", "")).strip()   # (AbstractMotor: parameterString[0]; vazio = sem carga)
                    if not ROTULO.match(s):
                        raise ErroMotor(lingua.tr("editor.sinal_rotulo"))
                    if not motor_de(nome):
                        raise ErroMotor(lingua.tr("editor.nao_e_maquina", comp=repr(nome)))
                    return acopla(nome, [s or "NIX_NIX_NIX", "NIX_NIX_NIX", "0"], folhas=corpo.get("folhas"), dominio="LK")
                if tipo == "M":                          # VIEWMOT: uma grandeza interna da máquina (parameterString máquina.grandeza,
                    maq, q = str(corpo.get("componente", "")), str(corpo.get("grandeza", ""))   # máquina, grandeza)
                    m = motor_de(maq) if NOME.match(maq) else None
                    if not m:
                        raise ErroMotor(lingua.tr("editor.nao_e_maquina", comp=repr(maq)))
                    if q not in m["grandezas"]:
                        raise ErroMotor(lingua.tr("editor.grandeza_maquina", lista=", ".join(m["grandezas"])))
                    # [0] "máquina.grandeza", como o Gecko (patch 0006) o refaz ao abrir e ao simular
                    return acopla(nome, [f"{maq}.{q}", maq, q], ref=maq, folhas=corpo.get("folhas"))
                raise ErroMotor(lingua.tr("editor.mede_tipo"))
            return self._editor(com_desfazer(mede, corpo.get("descr") or lingua.tr("editor.desfazer_medidor"), manter_se_falhar=True))
        if rota == "/editor/solver":                   # {solver: 0 | 1 | 2}: o método de integração do ⚙, já no circuito
            def solver():
                s = solver_valido(corpo.get("solver"))
                if s is None:
                    raise ErroMotor(lingua.tr("rodada.solver_invalido", v=corpo.get("solver")))
                muda_solver(s)
                return estado()
            return self._editor(com_desfazer(solver, corpo.get("descr") or lingua.tr("editor.desfazer_solver")))
        if rota == "/editor/variavel":                 # acao: nova | apaga | liga | desliga (ver variavel())
            return self._editor(com_desfazer(lambda: variavel(corpo), corpo.get("descr") or lingua.tr("editor.desfazer_variavel"), manter_se_falhar=True))
        if rota == "/editor/fio":                      # acao: novo (cantos, dom, rotulo) | apagar (cantos) | rotulo (cantos, rotulo)
            def fio():
                cantos, acao = corpo.get("cantos") or [], str(corpo.get("acao", "novo"))
                if not isinstance(cantos, list) or not all(isinstance(c, list) and len(c) == 2 for c in cantos) or len(cantos) < 2:
                    raise ErroMotor(lingua.tr("editor.cantos_invalidos"))
                folhas = corpo.get("folhas")
                if folhas is not None and not isinstance(folhas, list):
                    raise ErroMotor(lingua.tr("editor.folhas_lista"))
                if acao == "novo":
                    return fio_novo(cantos, str(corpo.get("dom", "LK")), str(corpo.get("rotulo", "")).strip(), folhas)
                if acao in ("apagar", "rotulo"):
                    return fio_muda(cantos, apagar=acao == "apagar", rotulo=str(corpo.get("rotulo", "")).strip(), folhas=folhas)
                raise ErroMotor(lingua.tr("editor.fio_acao"))
            return self._editor(com_desfazer(corta_ao_por(fio) if str(corpo.get("acao", "novo")) == "novo" else fio, corpo.get("descr") or lingua.tr("editor.desfazer_conexao"), manter_se_falhar=True))
        if rota == "/editor/rodar":
            if editor.get("fechado"):
                return self._resposta(409, {"erro": lingua.tr("editor.nenhum_aberto")})
            return self._editor(lambda: rodar(corpo))
        if rota == "/scope/padrao":                    # {modelo, layout}: guardar como o padrão do scope do circuito
            return self._editor(lambda: scope_padrao_grava(corpo.get("modelo"), corpo.get("layout"), str(corpo.get("rodada") or "")))
        if rota == "/editor/rodada/guardar":          # {arq: o scope_*.npz, guardar: true|false}: "por cima" não a substitui
            return self._editor(lambda: guarda_rodada(str(corpo.get("arq", "")), corpo.get("guardar", True) is not False))
        if rota == "/editor/pot":                      # {nome, folhas (ou folha), R, pos}: as propriedades de um potenciômetro; ou {…, pinos: 2 | 3}
            nome, folhas = str(corpo.get("nome", "")), corpo.get("folhas") or [corpo.get("folha", "0")]
            if not isinstance(folhas, list) or len(folhas) > 200:
                return self._resposta(400, {"erro": lingua.tr("editor.folhas_invalidas")})
            folhas, pinos = [str(f) for f in folhas], corpo.get("pinos")
            f = (lambda: pot_muda(nome, folhas, corpo.get("R"), corpo.get("pos"))) if pinos is None else (lambda: pot_pinos(nome, folhas, pinos))
            return self._editor(com_desfazer(f, corpo.get("descr") or lingua.tr("pot.descr" if pinos is None else "pot.descr_pinos", nome=nome)))
        if rota == "/editor/peca":                     # {nome, folha, ligada | cor}: a posição de uma chave, a cor de um LED
            return self._editor(com_desfazer(lambda: nas_folhas(corpo, lambda f: peca_muda(str(corpo.get("nome", "")), f, corpo.get("ligada"), corpo.get("cor"))),
                                             corpo.get("descr") or lingua.tr("peca.descr", nome=str(corpo.get("nome", ""))),
                                             manter_se_falhar=len(corpo.get("folhas") or []) > 1))
        if rota == "/editor/vivo":                     # um controle ao vivo mexido: o laço o escreve no bloco seguinte
            return self._editor(lambda: vivo_recebe(corpo))
        if rota == "/editor/captura":                  # "Capturar a tela" da bancada (o Scope): grava a tela de agora
            def captura_pede():
                f = controle_rodada.get("captura")
                if rodada.get("estado") not in ("rodando", "pausada") or f is None:
                    raise ErroMotor(lingua.tr("rodada.captura_sem_bancada"))
                return f()
            return self._editor(captura_pede)
        if rota == "/editor/gravar_daqui":             # {segundos}: "Gravar daqui" da bancada, numa pasta de rodada à parte
            def gravar_pede():
                f = controle_rodada.get("gravar_daqui")
                if rodada.get("estado") not in ("rodando", "pausada") or f is None:
                    raise ErroMotor(lingua.tr("rodada.trecho_sem_bancada"))
                return f(corpo.get("segundos"))
            return self._editor(gravar_pede)
        if rota == "/editor/virar_rodada":             # "Virar rodada": os controles viram o circuito e a bancada para
            return self._editor(virar_rodada)
        if rota == "/editor/ritmo":                    # {velocidade}: o limite de velocidade da rodada em andamento
            def ritmo_muda():
                vel = velocidade_do_pedido(corpo.get("velocidade"))
                if rodada.get("estado") not in ("rodando", "pausada") or "ritmo" not in controle_rodada:
                    raise ErroMotor(lingua.tr("rodada.nenhuma_rodando"))
                controle_rodada["ritmo"].update(vel=vel, t0=None)
                rodada["velocidade"] = vel
                return dict(rodada)
            return self._editor(ritmo_muda)
        if rota in ("/editor/pausar", "/editor/continuar", "/editor/parar"):
            def muda():
                if rodada.get("estado") not in ("rodando", "pausada"):
                    raise ErroMotor(lingua.tr("rodada.nenhuma_rodando"))
                if rota == "/editor/continuar" and rodada.get("erro_pausa"):
                    raise ErroMotor(lingua.tr("rodada.bancada_erro_continuar"))
                if rota == "/editor/continuar":              # o Run online: outro teto inteiro, e quem continuou está olhando
                    rodada.pop("pausa_motivo", None); rodada.pop("pausa_teto_min", None)
                    run_online.update(andou=0.0, visto=time.monotonic())
                {"/editor/pausar": controle_rodada["pausa"].set, "/editor/continuar": controle_rodada["pausa"].clear,
                 "/editor/parar": controle_rodada["parar"].set}[rota]()
                return dict(rodada)
            return self._editor(muda)
        if rota == "/editor/salvar" and editor.get("fechado"):   # fechado: não há o que salvar (gravaria um arquivo vazio)
            return self._resposta(409, {"erro": lingua.tr("editor.nenhum_aberto")})
        if rota == "/editor/salvar":
            def salvar():
                confere_reabriu()
                nome = str(corpo.get("nome", "")).strip()
                if not re.match(r"^[A-Za-z0-9_\-]{1,60}\Z", nome):
                    raise ErroMotor(lingua.tr("editor.nome_arquivo"))
                pasta = {"circuitos": SALVOS, "subcircuitos": LIB}.get(str(corpo.get("pasta", "circuitos")))   # o MaiSim só grava nessas duas
                comp = compartilhado_aberto() if corpo.get("pasta") == "compartilhado" else None
                if comp and comp["papel"] == "editar" and nome == comp["nome"]:   # e no compartilhado aberto, com Pode editar
                    pasta = comp["pasta"]
                if pasta is None:
                    raise ErroMotor(lingua.tr("editor.pasta_invalida"))
                pasta.mkdir(parents=True, exist_ok=True)
                dest = pasta / f"{nome}.ipes"
                if dest.exists() and not corpo.get("sobrescrever"):
                    raise ErroMotor(lingua.tr("editor.sobrescrever", arq=relativo(dest)), codigo="confirmar",
                                    pergunta=lingua.tr("editor.sobrescrever_pergunta", arq=relativo(dest)))
                MOTOR.cmd(f"SAVEAS {dest}")
                antiga = editor.get("aberto") or "(sem arquivo)"  # i18n-ok (a chave da conversa)
                chave_vistas = str(editor.get("aberto") or "")
                if chave_vistas:                          # o padrão do scope vai junto para a cópia
                    try:
                        antes_ipes = ipes_do_modelo(chave_vistas)
                        antes = arquivo_scope(antes_ipes)
                        if antes.exists() and antes != arquivo_scope(dest):
                            l_ab = editor.get("lingua_aberto") or lingua.atual()   # o idioma em que o exemplo foi aberto (o do controle)
                            if traducao_exemplo(antes, l_ab).get("titulos"):        # um exemplo traduzido: os títulos nesse idioma
                                tmp = arquivo_scope(dest).with_name(arquivo_scope(dest).name + ".tmp")   # inteiro ou nada
                                tmp.write_text(json.dumps(layout_do_arquivo(antes_ipes, l_ab), ensure_ascii=False, indent=1) + "\n")
                                arquivos.troca(tmp, arquivo_scope(dest))
                            else:
                                shutil.copyfile(antes, arquivo_scope(dest))
                    except (ErroMotor, OSError, ValueError, RecursionError):
                        pass                                  # como antes: uma falha ao copiar não apaga o padrão que o destino tinha
                if not chave_vistas or not arquivo_scope(ipes_do_modelo(chave_vistas)).exists():
                    arquivo_scope(dest).unlink(missing_ok=True)   # sem padrão na origem: o que estava no destino era de outro circuito
                era = chave_layout()
                marca_aberto(str(relativo(dest)))
                if rodada.get("circuito") == era:       # salvo (com outro nome): a rodada continua a ser deste circuito
                    rodada["circuito"] = chave_layout()
                if not chave_vistas:                      # um circuito novo ganhou nome: as rodadas dele vão junto (a IA as acha)
                    resumo_rodada.muda_modelo(RODADAS, "novo (sem arquivo)", str(relativo(dest)), editor.get("novo_desde"))  # i18n-ok (marcador)
                muda_chave_vistas(chave_vistas, str(relativo(dest)))   # o que foi nas mensagens também segue
                claude_muda_chave(antiga, str(relativo(dest)))   # a conversa com o Claude segue o circuito
                salva_controle_junto(dest)                # o controle e as cores dos canais vão junto, ao lado do .ipes
                salva_aparencia_junto(dest)
                r = estado()
                marca_base()
                r["salvo"] = editor["aberto"]
                nuvem_salvou(dest)
                return r, comp if comp and pasta == comp["pasta"] and CONTA.online else None
            def salva_e_manda():
                with trava_edicao:                       # (o que está no Gecko, inteiro: não no meio de um corte)
                    ocupado()
                    r, comp = salvar()
                if comp:                                 # online: vai ao dono agora (um conflito volta para a página)
                    try:
                        r["envio"] = COMP.envia(comp["id"])
                    except nuvem.ErroNuvem as e:
                        r["envio"] = {"erro": e.codigo, "atual": e.extra.get("atual")}
                    agora = compartilhado_aberto()       # (o papel pode ter mudado: so_ver)
                    r["compartilhado"] = {k: agora[k] for k in ("id", "dono", "papel", "marca")} if agora else None
                return r
            self._edita = False                          # (a trava é só do salvar: o envio pela rede não segura as edições)
            return self._editor(salva_e_manda)
        return self._resposta(404, {"erro": lingua.tr("servidor.rota_desconhecida")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=int(os.environ["MAISIM_PORTA_SIMU"]))
    a = ap.parse_args()
    PORTAS_PAGINA.add(a.porta)                       # a página aberta direto neste servidor também é do MaiSim
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # kill: sai pelo atexit (o login em andamento não fica órfão)
    atexit.register(claude_login_cancela)
    atexit.register(claude_para)
    atexit.register(claude_instala_para)
    ThreadingHTTPServer.request_queue_size = 128         # conexões à espera, como no app/pagina.py
    srv = ThreadingHTTPServer(("127.0.0.1", a.porta), Manipulador)   # a porta ocupada sai aqui, antes de mexer no cache
    srv.daemon_threads = True
    separa_devolver()                                # antes de atender: daqui em diante o devolver.json é das rodadas novas
    for arq in (ESTADO.parent / "desfazer").glob("*.ipes"):        # a pilha é da memória: o que ficou de antes é órfão
        arq.unlink(missing_ok=True)
    print(f"maisim-simu em http://localhost:{a.porta}{PREFIXO}/", flush=True)
    with lingua.com(lingua.ultima()):                 # na partida não há pedido: a última língua vista
        lingua.thread(espera_gecko).start()        # o Gecko conferido e, depois, os CONST de uma rodada interrompida
        ATUALIZA.start()                              # a release nova: na partida e a cada 6 h (sem rede: quieta)
    srv.serve_forever()


if __name__ == "__main__":
    main()
