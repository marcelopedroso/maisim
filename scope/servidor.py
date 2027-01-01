#!/usr/bin/env python3
"""Scope web da co-simulação (MVP). Só biblioteca padrão: HTTP + Server-Sent Events.

- Ao vivo: uma rodada com --scope http://localhost:7102 (MAISIM_PORTA_SCOPE) publica cada passo de controle (POST /publicar,
  em lotes); o servidor guarda a rodada corrente e repassa aos navegadores abertos (GET /eventos, SSE).
- Comparar: lista as rodadas gravadas (scope_*.npz, que o run.py grava ao fim de uma rodada com --scope) e entrega os
  dados de qualquer uma (GET /rodadas, GET /rodada?arq=...), para sobrepor duas no navegador.
Endereços: tudo sob /maisim/scope/ (página, static/, eventos, rodadas, rodada, apagar, publicar), para a página do MaiSim
(MAISIM_PORTA_PAGINA, 7100) encaminhar /maisim/scope para cá; as rotas antigas na raiz continuam (o run.py publica em /publicar) e
/, /maisim-scope e /maisim/scope redirecionam para /maisim/scope/ (a página usa endereços relativos a ele).
uso (da raiz do projeto): python3 scope/servidor.py [--porta 7102]  →  abrir http://localhost:7102/maisim/scope/"""
import argparse
import base64
import bisect
import hashlib
import json
import math
import os
import struct
import sys
import time
import queue
import shutil
import threading
import urllib.request
from collections import OrderedDict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "config"))
import ler_config  # noqa: E402
ler_config.aplica()                          # as portas e as pastas (config/padrao.env, o perfil, o .env)
import lingua  # noqa: E402                    o idioma de cada pedido (português e inglês)
from caminhos import dentro_de  # noqa: E402   um caminho de um pedido só dentro das pastas daqui
from corpo_pedido import LeCorpoAteOFim  # noqa: E402   o corpo de um pedido lido até o fim antes de fechar (o RST no Windows)
import textos_scope  # noqa: E402,F401         os textos do scope nos dois idiomas (registra o catálogo)
import figura  # noqa: E402                     as figuras para artigo (o módulo Figuras; o matplotlib só ao gerar)
import figura_matlab  # noqa: E402              o pacote MATLAB de uma figura (.mat + .m)
import importa_mat  # noqa: E402                um .mat do MATLAB como rodadas daqui
import gatilho  # noqa: E402                    o gatilho de osciloscópio (a conta aqui; a página recebe as varreduras prontas)
from publica import junta_tendencia  # noqa: E402   a tendência da bancada chega por pedaços

AQUI = Path(__file__).parent
RAIZ = AQUI.parent                          # a raiz do projeto
DADOS = Path(os.environ["MAISIM_DADOS"])     # os dados de quem usa (fora do repositório)
# onde procurar scope_*.npz: as rodadas do simu (MAISIM_RODADAS, a mesma pasta que o simu usa) e, se quiser, outras pastas
# (MAISIM_SCOPE_PASTAS, separadas por ":", ex.: as rodadas de um projeto seu)
BUSCA = [Path(os.environ.get("MAISIM_RODADAS") or DADOS / "rodadas")] + \
        [Path(x).expanduser() for x in os.environ.get("MAISIM_SCOPE_PASTAS", "").split(os.pathsep) if x]


def caminho(rel):
    """O arquivo de uma gravação: relativo à raiz do projeto ou absoluto (as pastas de dados ficam fora dele)."""
    p = Path(rel)
    return (p if p.is_absolute() else RAIZ / p).resolve()


def nome(f):
    try:
        return f.relative_to(RAIZ).as_posix()      # sempre com "/" (a página corta o nome pela "/"; o Windows aceita C:/…)
    except ValueError:
        return f.as_posix()


def gravacao(rel):
    """Uma gravação (scope_*) de uma das pastas do scope, já resolvida (rel: relativo à raiz do projeto ou absoluto, como no
    caminho()); nada fora delas: None."""
    arq = dentro_de(os.path.join(RAIZ, rel), *BUSCA)
    return arq if arq is not None and arq.name.startswith("scope_") else None
TIPOS = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css"}

PREFIXO = "/maisim/scope"
# as portas da página do MaiSim (a de uso, a isolada dos testes) e, no main(), a deste servidor: as origens que podem mandar
# os pedidos que mudam algo (apagar, figura); um site qualquer, não (Marcelo, 01/11: "os furos, temos que executar já")
PORTAS_PAGINA = {int(os.environ["MAISIM_PORTA_PAGINA"])} | {int(v) for v in [os.environ.get("MAISIM_PORTA_PAGINA_ISOLADA", "")] if v.isdigit()}
LIMITE_MAT = 256 << 20                      # bytes: o maior .mat que o Figuras importa
LIMITE_PUBLICAR = 256 << 20                  # bytes: o maior lote da publicação ao vivo (uma rodada longa manda vários)
FIGURAS = "/maisim/figuras"                 # o módulo Figuras (figuras para artigo): a página e a figura, com as rodadas daqui
vivo = {"meta": None, "dados": {}, "fim": False, "n": 0, "janela": 0, "bancada": None, "quando": 0.0,
        "amostra": 0.0, "ritmo": 0.0,            # a hora da última amostra e o intervalo entre os envios delas (s)
        "escala": {},                            # o maior |valor| de cada sinal até aqui (a borda Mudança do gatilho)
        "avisos": 0, "aberto": False,            # os envios do Run que já chegaram inteiros; e um no meio: a tela veio, o resto ainda não
        "sabe_mudanca": False}                   # o Run conhece essa borda? (um que já rodava numa atualização a leria como descida)
MUDO_S = 30.0                               # quem está no ao vivo e não manda nada há tanto tempo morreu sem dizer "fim" (um run.py
                                            # interrompido): a bancada que espera a vez pode voltar
FILA_CLIENTE = 2000                         # na bancada (a rodada sem fim), a fila de um cliente do /eventos que fica para trás
FILA_BYTES = 4 << 20                        # (lê mais devagar do que a bancada manda, como um celular nos dados móveis, ou parou:
FILA_MINIMO = 4                             # a aba travada) tem teto, em mensagens e em bytes: passou, o atraso dele vira a marca
                                            # EM_DIA (a tela atual: a janela num quadro e o mostrador com a tendência inteira, feita
                                            # quando ele chega nela, uma vez por envio de verdade; até lá, a tela e o mostrador não
                                            # entram na fila dele, que a marca já os traz), depois do último início e antes do fim
                                            # que esperavam; o lento vê menos quadros, sem cair, e o travado, quando volta a ler, já
                                            # está em dia. Ninguém é desligado. Abaixo de FILA_MINIMO mensagens na fila, nunca: uma
                                            # mensagem grande sozinha não conta. A rodada com fim não tem teto (como antes)
TELA = (b"event: dados\n", b"event: quadro\n")   # o que um quadro novo substitui (a tela inteira)
INICIO, FIM = b"event: inicio\n", b"event: fim\n"
EM_DIA = bytearray()                        # a marca na fila (vazia: não conta bytes; comparada por identidade)
# o Run no MaiSim online (F6 do plano): tudo o que vai à página passa pelo gateway e é cobrado por byte. A tela inteira a cada
# envio dava ~1 MiB/s por página aberta (4 000 amostras × 7 sinais, ~3,5 vezes por segundo: ~3,5 GB/h). Online, a tela do
# Run vai reduzida (o mínimo e o máximo de cada coluna: a ondulação e os picos ficam) e no ritmo de um orçamento de bytes por
# página (~1 tela por segundo); parada por ENVIO_QUIETO_S (a pausa, o teto, o Parar), vai a tela inteira, uma vez: o Medir e
# o que a página faz com as amostras voltam a valer. No desktop (sem MAISIM_ONLINE) e na rodada com fim, nada muda
ONLINE = os.environ.get("MAISIM_ONLINE") == "1"
try:
    ENVIO_BPS = min(1e5, max(4.0, float(os.environ.get("MAISIM_SCOPE_ENVIO_KIB_S") or 32))) * 1024
except ValueError:
    ENVIO_BPS = 32 * 1024
ENVIO_QUADRO_S = 1.0                        # a tela reduzida mira um quadro por segundo dentro do orçamento
ENVIO_COLUNAS = (100, 1000)                 # as colunas da tela reduzida (a página tem ~1 000 px)
ENVIO_MIN_S = 0.25                          # nunca mais de 4 telas por segundo (o publicador manda a cada 0,25 s)
ENVIO_QUIETO_S = 1.0
ACORDA = bytearray()                        # na fila de uma página com ritmo: a tela mudou (comparada por identidade)
PARTIDA = time.strftime("%Y%m%d%H%M%S")   # com o número da rodada, identifica cada rodada publicada (mesmo depois de reiniciar)
clientes = []
trava = threading.Lock()
chegou = threading.Condition(trava)         # chegou algo do Run (espera_captura)
trava_apagar = threading.Lock()                         # um "apagar" por vez (dois cliques seguidos: o 2º espera o 1º)


def origens_maisim():
    return {f"http://{h}:{p}" for h in ("localhost", "127.0.0.1", "[::1]") for p in PORTAS_PAGINA}


def host_local(h):
    """O Host, se veio, é desta máquina: um site com DNS rebinding (o nome dele apontando para 127.0.0.1) leria as gravações
    direto na porta do scope."""
    host = h.headers.get("Host")
    return host is None or host.rsplit(":", 1)[0].strip("[]").lower() in ("localhost", "127.0.0.1", "::1")


def pedido_local(h, post):
    """Um pedido da página do MaiSim, na própria máquina (o mesmo critério do simu, simu/servidor.py): Host local (barra o
    DNS rebinding), Origin, se veio, uma das origens do MaiSim, Sec-Fetch-Site, se veio, same-origin; nos POST, o cabeçalho
    X-MaiSim (sem CORS, um site não consegue mandá-lo; um POST "no-cors" de outro site chega sem ele)."""
    host = (h.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
    origem, sitio = h.headers.get("Origin"), h.headers.get("Sec-Fetch-Site")
    if host not in ("localhost", "127.0.0.1", "::1") or (origem is not None and origem.lower() not in origens_maisim()) \
            or (sitio is not None and sitio not in ("same-origin", "none")):
        return False
    return not post or h.headers.get("X-MaiSim") == "1"


def publicacao_valida(h):
    """A publicação ao vivo (POST /publicar) vem do simu ou de um run.py, pelo urllib (scope/publica.py): JSON, sem Origin e
    sem Sec-Fetch-*; um navegador mandando de outro site traz a Origin dele (ou Sec-Fetch-Site: cross-site), e um POST
    "no-cors" não consegue mandar application/json. Recusa também o lote grande demais (a memória do vivo)."""
    tipo = (h.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    origem, sitio = h.headers.get("Origin"), h.headers.get("Sec-Fetch-Site")
    try:
        tam = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        return False
    return tipo == "application/json" and (origem is None or origem.lower() in origens_maisim()) \
        and sitio in (None, "same-origin", "none") and 0 <= tam <= LIMITE_PUBLICAR


class FilaCliente(queue.Queue):
    """A fila de um cliente do /eventos, que conta também os bytes (_put e _get rodam com a trava da fila)."""

    def _init(self, maxsize):
        super()._init(maxsize)
        self.nbytes = 0
        self.em_dia = False                     # a marca EM_DIA na fila (com a trava global): a tela atual vai quando ele chegar
        # o ritmo online (tela_para): a tela mudou desde a última enviada (com a trava global), quando ela mudou, quando a
        # próxima pode ir, se a última foi reduzida (falta a inteira, quando parar), a rodada que a página tem e um ACORDA na fila
        self.suja, self.mudou, self.prox, self.inteira_falta, self.rodada, self.acordando = False, 0.0, 0.0, False, None, False

    def _put(self, item):
        super()._put(item)
        self.nbytes += len(item)

    def _get(self):
        item = super()._get()
        self.nbytes -= len(item)
        return item


def em_dia(q):
    """A tela atual, para quem ficou para trás na bancada, quando ele chega na marca EM_DIA (o /eventos): a janela num quadro
    (substitui a tela) e o mostrador com a tendência inteira, emendada (a página emenda nela os pedaços seguintes). Copiada
    com a trava, junto com o fim da marca (o que vier depois é novo para ele); o JSON sai fora da trava, uma vez por envio."""
    with trava:
        if not q.em_dia:                         # uma rodada nova chegou depois da marca: a tela da anterior não vai
            return b""
        dados = {k: list(v) for k, v in vivo["dados"].items()}
        bancada = vivo["bancada"]                # trocado inteiro a cada mensagem (nunca mudado no lugar)
        q.em_dia = False
    out = f"event: quadro\ndata: {json.dumps(dados, separators=(',', ':'))}\n\n".encode()
    if bancada is not None:
        out += f"event: bancada\ndata: {json.dumps(bancada, separators=(',', ':'))}\n\n".encode()
    return out


def reduz_tela(dados, orcamento=None):
    """A tela do Run reduzida para o envio online: cada sinal em n colunas, com o mínimo e o máximo de cada uma (o eixo t
    repetido, como a envoltória do gatilho: a ondulação e um pico estreito não somem). n cabe no orçamento de um quadro;
    uma tela que já cabe vai como está. Devolve (lote, reduzida). O sinal com outro número de amostras não vai."""
    t = dados.get("t") or []
    n = len(t)
    canais = [k for k, v in dados.items() if k != "t" and len(v) == n]
    orc = ENVIO_BPS * ENVIO_QUADRO_S if orcamento is None else orcamento
    ncol = max(ENVIO_COLUNAS[0], min(ENVIO_COLUNAS[1], int(orc / (2 * (9 * len(canais) + 14)))))
    if n <= 2 * ncol:
        return dados, False
    b = (np.arange(ncol) * n) // ncol            # o começo de cada coluna
    lote = {"t": [float(f"{x:.12g}") for x in np.repeat(np.asarray(t, dtype=float)[b], 2)]}
    par = np.empty(2 * ncol)
    with np.errstate(invalid="ignore"):          # uma coluna toda sem valor (None/NaN) fica sem valor
        for k in canais:
            v = np.asarray(dados[k], dtype=float)
            par[0::2], par[1::2] = np.fmin.reduceat(v, b), np.fmax.reduceat(v, b)
            lote[k] = [float(f"{x:.7g}") if np.isfinite(x) else None for x in par]
    return lote, True


def tela_para(q, inteira):
    """A tela do Run para uma página com ritmo (o envio online): reduzida, ou inteira (parada há ENVIO_QUIETO_S, o fim). Só a
    da rodada que a página tem (um início novo ainda na fila dela: espera ele). Marca quando a próxima pode ir."""
    with trava:
        meta = vivo["meta"]
        if meta is None or not vivo["janela"] or meta.get("_rodada_vivo") != q.rodada:
            q.suja = q.inteira_falta = False
            return b""
        dados = {k: list(v) for k, v in vivo["dados"].items()}
        q.suja = False
    lote, reduzida = (dados, False) if inteira else reduz_tela(dados)
    msg = codifica("tela", {"lote": lote, "reduzida": reduzida, "kib_s": ENVIO_BPS / 1024})
    q.inteira_falta = reduzida
    q.prox = time.monotonic() + max(ENVIO_MIN_S, min(len(msg), 2 * ENVIO_BPS) / ENVIO_BPS)   # a inteira (rara) conta até 2 s
    return msg


def codifica(evento, obj):
    return f"event: {evento}\ndata: {json.dumps(obj, separators=(',', ':'))}\n\n".encode()


def difunde(evento, obj):
    msg = codifica(evento, obj)
    with trava:
        difunde_com_trava(evento, msg)


def difunde_com_trava(evento, msg):
    """Põe a mensagem na fila de cada cliente (com a trava: o /publicar muda o vivo e põe nas filas de uma vez, e quem chega
    no meio recebe a foto e só o que veio depois dela)."""
    teto = vivo["janela"] > 0                    # só na bancada (vivo["janela"]: a rodada ao vivo é uma bancada)
    tela = evento in ("dados", "quadro", "bancada")
    ritmo = ONLINE and teto and evento in ("dados", "quadro")
    for q in list(clientes):
        if ritmo:                                # online: a tela não entra na fila; a página recebe a atual no ritmo dela
            q.suja, q.mudou = True, time.monotonic()
            if not q.acordando:
                q.acordando = True
                q.put(ACORDA)
            continue
        if q.em_dia:
            if tela:
                continue                         # a marca já traz a tela e o mostrador de quando ele chegar nela
            if evento == "inicio":               # uma rodada nova: a tela da anterior não serve mais
                with q.mutex:
                    q.queue = deque(x for x in q.queue if x is not EM_DIA)
                q.em_dia = False
        if teto:
            with q.mutex:
                if evento == "quadro" and any(x.startswith(TELA) for x in q.queue):
                    q.queue = deque(x for x in q.queue if not x.startswith(TELA))   # o quadro substitui a tela: os quadros
                    q.nbytes = sum(len(x) for x in q.queue)   # e as amostras que ainda esperavam não servem
                na_fila, nb = len(q.queue), q.nbytes
            if na_fila >= FILA_MINIMO and (na_fila >= FILA_CLIENTE or nb + len(msg) > FILA_BYTES):
                poe_em_dia(q, evento, msg)
                continue
        q.put(msg)


def poe_em_dia(q, evento, msg):
    """Quem ficou para trás na bancada (com a trava): no lugar do atraso, o último início que esperava (o que vem antes dele
    é de uma rodada que a página troca ao recebê-lo), a marca EM_DIA (a tela atual) e o fim, se a rodada acabou."""
    with q.mutex:
        atual = list(q.queue)
        if evento == "inicio":                   # a mensagem é o início de uma rodada nova: só ela
            fila = [msg]
        else:
            ini = max((i for i, x in enumerate(atual) if x is not EM_DIA and x.startswith(INICIO)), default=None)
            fila = ([] if ini is None else [atual[ini]]) + [EM_DIA]
            fim = msg if evento == "fim" else next((x for x in reversed(atual[ini or 0:]) if x is not EM_DIA and x.startswith(FIM)), None)
            if fim is not None:
                fila.append(fim)
        q.queue = deque(fila)
        q.nbytes = sum(len(x) for x in fila)
        q.acordando = False                      # (um ACORDA que estava na fila saiu com o atraso)
        q.em_dia = evento != "inicio"            # (a marca: comparada por identidade, nunca com ==)


DO_SCRIPT = "maisim-script"                     # rodadas do modo script (#258): maisim.scope() no script do usuário
DO_SIMU = ("gecko-maisim", "gecko-pew")         # rodadas do simulador (gecko-pew: as gravadas quando ele se chamava PEW)


# o meta de cada gravação e o tamanho da pasta dela, guardados (Marcelo, 22/10: a página inicial demorava ~1 s para listar
# 145 gravações — cada pedido abria todos os .npz e somava todas as pastas): só relê o que mudou (o .npz pelo instante e
# o tamanho; a pasta pelo instante do .npz e da pasta)
_cache_meta, _cache_pasta = {}, {}


def le_meta(f, st=None):
    try:
        st = st or f.stat()
        chave = (str(f), st.st_mtime_ns, st.st_size)
        if chave in _cache_meta:
            return _cache_meta[chave]
        m = json.loads(str(np.load(f, allow_pickle=False)["meta"]))
    except Exception:
        return {}
    _cache_meta[chave] = m
    return m


def resumo_meta(f, meta=None):
    """O que a página inicial mostra de uma rodada: o nome dela, o circuito de origem e se é do simulador."""
    meta = le_meta(f) if meta is None else meta
    return {"nome": str(meta.get("rotulo") or f.parent.name), "modelo": str(meta.get("modelo") or ""), "do_simu": meta.get("planta") in DO_SIMU}


# apagar uma gravação do simu é apagar a pasta da rodada inteira (Marcelo, 22/10: só o .npz saía e as pastas ficavam —
# a cópia do circuito daquela rodada, o controle, o log, as séries): só a pasta de uma rodada do simu, direto em
# MAISIM_RODADAS; o circuito em "meus circuitos" nunca é tocado. Uma rodada guardada (.guardada) só com pedido explícito;
# a que está rodando, nunca
RODADAS_SIMU = BUSCA[0]
GUARDADA = ".guardada"


def pasta_da_rodada(f, meta, reais=None):
    """A pasta inteira da rodada, se a gravação é de uma rodada do simu (senão None: só o .npz). reais: os caminhos já
    resolvidos nesta varredura (a lista resolve cada pasta uma vez, não uma por gravação)."""
    if not (meta.get("planta") in DO_SIMU or meta.get("planta") in (DO_SCRIPT, importa_mat.PLANTA)):   # (a importada de um .mat: uma pasta por rodada)
        return None
    try:
        reais = {} if reais is None else reais
        for x in (f.parent.parent, RODADAS_SIMU):
            if x not in reais:
                reais[x] = x.resolve()
        if reais[f.parent.parent] == reais[RODADAS_SIMU]:
            return f.parent
    except OSError:
        pass
    return None


def tamanho_pasta(d):
    try:
        chave = (str(d), d.stat().st_mtime_ns, max((f.stat().st_mtime_ns for f in d.glob("scope_*.npz")), default=0))
    except OSError:
        return 0
    if chave not in _cache_pasta:
        soma = 0
        for pasta, _, arqs in os.walk(d):
            for x in arqs:
                try:
                    soma += os.stat(os.path.join(pasta, x)).st_size
                except OSError:                          # um temporário que saiu no meio da conta
                    pass
        _cache_pasta[chave] = soma
    return _cache_pasta[chave]


def rodando_agora():
    """A pasta da rodada que o simu está rodando (o .npz só é escrito no fim): ela fica fora de qualquer apagar. None se
    não há; "?" se o simu não respondeu."""
    try:
        url = f"http://127.0.0.1:{os.environ['MAISIM_PORTA_SIMU']}/maisim/simu/editor/rodada"   # 127.0.0.1: no Windows o localhost tenta o ::1 antes (~2 s, mais que o timeout)
        r = json.loads(urllib.request.urlopen(url, timeout=2).read())
    except Exception:
        return "?"
    if r.get("estado") in ("preparando", "rodando", "pausada"):
        return caminho(r["modelo"]).parent if r.get("modelo") else "?"   # preparando, ainda sem a pasta dita: as recentes ficam
    return None


def pastas_orfas():
    """As pastas de rodada do simu sem gravação (sobras de quando só o .npz era apagado), menos a que está rodando (sem
    resposta do simu, menos as mexidas nos últimos 10 min)."""
    if not RODADAS_SIMU.is_dir():
        return []
    agora, viva = time.time(), rodando_agora()
    out = []
    for d in RODADAS_SIMU.iterdir():
        if not d.is_dir() or d.name.startswith(".") or any(d.glob("scope_*.npz")):
            continue
        if viva == "?" and agora - max([d.stat().st_mtime] + [x.stat().st_mtime for x in d.iterdir()]) < 600:
            continue
        if viva not in (None, "?") and d.resolve() == viva.resolve():
            continue
        out.append(d)
    return out


def varre_rodadas():
    """Todas as gravações das pastas do scope, as mais novas primeiro (a lista da página inicial, do scope e do celular). Uma
    rodada apagada no meio da varredura só não entra: a pasta que sumia derrubava a lista inteira, e a página ficava sem ela."""
    lst, reais = [], {}
    for base in BUSCA:
        for pasta, subs, arqs in os.walk(base):              # (o os.walk pula a pasta que sumiu; o rglob dava erro)
            subs[:] = [x for x in subs if not x.startswith(".")]   # uma importação (.msd_*) pela metade
            for f in (Path(pasta) / x for x in arqs if x.startswith("scope_") and x.endswith(".npz")):
                try:
                    st = f.stat()
                    meta = le_meta(f, st)
                    if not meta and not f.exists():          # apagada depois do stat: o le_meta não achou o arquivo (e não diz)
                        continue
                    d = pasta_da_rodada(f, meta, reais)      # pasta: apagar leva a pasta inteira (e o tamanho é o dela)
                    lst.append({"arq": nome(f), "mtime": st.st_mtime, "tamanho": st.st_size, "rotulo": rotulo_rodada(f, meta, st),
                                "pasta": bool(d), "pasta_tam": tamanho_pasta(d) if d else st.st_size,
                                "guardada": bool(d and (d / GUARDADA).exists()), **resumo_meta(f, meta)})
                except (FileNotFoundError, PermissionError):   # (no Windows, um arquivo sendo apagado dá o segundo)
                    continue
    return sorted(lst, key=lambda x: -x["mtime"])


class Junta:
    """Os pedidos que chegam juntos dividem uma varredura só (Marcelo, 20/12: com 1870 rodadas, cada pedido varria tudo por
    conta própria, a página que desistia não parava a varredura, e vários juntos (a página inicial, o scope, o celular)
    dividiam o processador: a fila chegou a 60–90 s). Quem chega com uma varredura em andamento espera a seguinte, que
    começa depois dele (a rodada gravada antes do pedido está na lista); todos os que esperam por ela recebem o mesmo
    resultado. No máximo uma varredura por vez, e no máximo uma esperando."""

    def __init__(self, fn):
        self.fn, self.cond = fn, threading.Condition()
        self.feitas, self.andando, self.resultado, self.erro = 0, False, None, None

    def __call__(self):
        with self.cond:
            alvo = self.feitas + (2 if self.andando else 1)  # a varredura que começa depois deste pedido
            while self.feitas < alvo:
                if self.andando:
                    self.cond.wait()
                    continue
                self.andando = True
                self.cond.release()
                try:
                    r, e = self.fn(), None
                except Exception as x:                       # a falha vai a quem esperava esta (a seguinte tenta de novo)
                    r, e = None, x
                finally:
                    self.cond.acquire()
                self.resultado, self.erro, self.andando = r, e, False
                self.feitas += 1
                self.cond.notify_all()
            if self.erro is not None:
                raise self.erro
            return self.resultado


_juntas_lista = {l: Junta(lambda l=l: _varre_em(l)) for l in lingua.LINGUAS}   # uma por idioma: os rótulos saem no idioma


def _varre_em(l):                                        # de quem pediu (dois pedidos em idiomas diferentes não dividem)
    with lingua.com(l):
        return varre_rodadas()


def lista_rodadas():
    """A lista de rodadas no idioma deste pedido, dividida com os pedidos que chegam juntos no mesmo idioma."""
    return _juntas_lista.get(lingua.atual(), _juntas_lista["pt"])()


def origem_rodada(meta):
    """De onde veio uma gravação da bancada (o texto, no idioma), ou "" (uma rodada com fim: a gravação inteira)."""
    b = meta.get("bancada") if isinstance(meta.get("bancada"), dict) else {}
    t0, t1 = b.get("t0"), b.get("t1")
    jan = figura.fmt_dur(t1 - t0) if isinstance(t0, (int, float)) and isinstance(t1, (int, float)) else "–"
    tc = meta.get("trecho") if isinstance(meta.get("trecho"), dict) else None
    if meta.get("origem") == "trecho" and tc:            # "Gravar daqui": um trecho inteiro, em resolução cheia
        a, b = tc.get("t0"), tc.get("t1")
        dur = figura.fmt_dur(b - a) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else "–"
        return lingua.tr("scope_srv.origem_trecho", n=tc.get("n") or "", dur=dur, t0=figura.fmt_dur(a)) + \
            ("" if tc.get("completo", True) else lingua.tr("scope_srv.origem_trecho_parado"))
    if meta.get("origem") == "captura":
        return lingua.tr("scope_srv.origem_captura", n=meta.get("captura") or "", t=figura.fmt_dur(meta.get("t_captura")), jan=jan, t0=figura.fmt_dur(t0))
    if meta.get("origem") == "bancada" or t1 is not None:
        return lingua.tr("scope_srv.origem_bancada", jan=jan, t0=figura.fmt_dur(t0))
    return ""


def rotulo_rodada(f, meta=None, st=None):
    """Nome legível de uma rodada gravada: planta · pasta · data e hora."""
    meta = le_meta(f) if meta is None else meta
    planta = "MaiSim / simu" if meta.get("planta") in DO_SIMU else {"gecko": "Gecko", "python": lingua.tr("scope_srv.planta_python")}.get(meta.get("planta", ""), meta.get("planta", "?"))
    pasta = f.parent.name.replace("2026-10-17_", "").replace("_", " ")
    circuito = ""
    if meta.get("planta") == DO_SCRIPT:                  # o script de origem no lugar do circuito
        planta, pasta, circuito = lingua.tr("scope_srv.planta_script"), meta.get("rotulo", pasta), \
            meta.get("script") or Path(str(meta.get("modelo") or "")).stem   # o caminho dele nos scripts (projeto/main)
    if meta.get("planta") == importa_mat.PLANTA:         # a importada de um .mat: o arquivo de origem e o grupo dele
        planta, pasta, circuito = "MATLAB", meta.get("rotulo", pasta), str(meta.get("arquivo") or "")
        pasta = "" if Path(circuito).stem == pasta else pasta
    if meta.get("planta") in DO_SIMU:
        pasta = meta.get("rotulo", pasta)
        mod = str(meta.get("modelo") or "")
        circuito = Path(mod).stem      # o circuito (Marcelo, 19/10: as rodadas se chamavam todas Teste2)
        if mod == "novo (sem arquivo)" or mod.startswith("novo:"):   # i18n-ok (a marca do meta de um circuito novo): mostrada no idioma
            circuito = lingua.tr("scope_srv.circuito_novo")
    origem = origem_rodada(meta)                              # da bancada: a última janela (o Parar) ou uma captura
    if origem:
        pasta = f"{pasta} · {origem}" if pasta else origem
    intervalo = meta.get("Ts") or meta.get("dt")              # o intervalo entre as amostras guardadas (comparar: ver se casam)
    intv = (f"{intervalo * 1e3:.4g} ms" if intervalo >= 1e-3 else f"{intervalo * 1e6:.4g} µs") if isinstance(intervalo, (int, float)) and intervalo > 0 else ""
    lt = time.localtime((st or f.stat()).st_mtime)
    quando = lingua.tr("scope_srv.quando", dia=f"{lt.tm_mday:02d}", mes=f"{lt.tm_mon:02d}", hora=f"{lt.tm_hour:02d}", min=f"{lt.tm_min:02d}")
    return " · ".join(x for x in (planta, circuito, pasta, quando, intv) if x)


def le_npz(caminho):
    d = np.load(caminho, allow_pickle=False)
    meta = json.loads(str(d["meta"])) if "meta" in d.files else {}
    dados = {}
    for k in d.files:
        if k in NAO_CANAIS:
            continue
        v = d[k].astype(float).round(6)
        # amostra que falta vai como null (JSON não tem NaN), igual à publicação ao vivo (publica.py); antes ia como 0,
        # o que punha um zero falso no gráfico e na medição
        dados[k] = [None if x != x else x for x in v.tolist()] if np.isnan(v).any() else v.tolist()
    return dict({"meta": meta, "dados": dados}, **({"bancada": le_bancada(d)} if "bancada" in d.files else {}))


# as chaves de uma gravação que não são canais: o meta e, numa gravação da bancada (o Parar ou uma captura), o mostrador e a
# tendência (JSON; os painéis Mostrador e Rolagem de quem a abre)
NAO_CANAIS = ("meta", "bancada")


def le_bancada(d):
    try:
        b = json.loads(str(d["bancada"]))
        return b if isinstance(b, dict) else None
    except (ValueError, KeyError):
        return None


def le_npz_bin(caminho):
    """Gravação em binário para o navegador (GET rodada.bin): b"MAIS", uint32 com o tamanho do cabeçalho JSON, o
    cabeçalho {meta, canais: [{nome, tipo, n, desloc}]}, e os vetores little-endian, cada um alinhado a 8 bytes; desloc
    conta a partir do início dos dados = 8 + cabeçalho arredondado para cima a múltiplo de 8. Valores exatos do .npz
    (float64, sem o arredondamento de 6 casas do JSON; NaN continua NaN). Vetor de inteiros guardado em float (padrão de
    chaveamento) vai como uint32/int32 quando é exato; int64 vira int32/uint32 se cabe, senão float64 (sem BigInt)."""
    d = np.load(caminho, allow_pickle=False)
    meta = json.loads(str(d["meta"])) if "meta" in d.files else {}
    canais, vetores, desloc = [], [], 0
    for k in d.files:
        if k in NAO_CANAIS:
            continue
        v = np.ravel(d[k])
        if v.dtype.kind == "b":
            v = v.astype(np.uint8)
        elif v.size and (v.dtype.kind in "iu" or (v.dtype.kind == "f" and np.all(np.isfinite(v)) and np.all(v == np.round(v)))):
            if v.min() >= 0 and v.max() < 2 ** 32:
                v = v.astype(np.uint32)
            elif v.min() >= -2 ** 31 and v.max() < 2 ** 31:
                v = v.astype(np.int32)
            else:
                v = v.astype(np.float64)
        v = np.ascontiguousarray(v, dtype=v.dtype.newbyteorder("<"))
        tipo = {"f": "f", "i": "i", "u": "u"}[v.dtype.kind] + str(v.dtype.itemsize)
        desloc = (desloc + 7) // 8 * 8
        canais.append({"nome": k, "tipo": tipo, "n": int(v.size), "desloc": desloc})
        vetores.append(v)
        desloc += v.nbytes
    cab = dict({"meta": meta, "canais": canais}, **({"bancada": le_bancada(d)} if "bancada" in d.files else {}))
    cab = json.dumps(cab, separators=(",", ":")).encode()
    base = (8 + len(cab) + 7) // 8 * 8
    return b"MAIS" + struct.pack("<I", len(cab)) + cab + bytes(base - 8 - len(cab)), canais, vetores, desloc


# ---------------------------------------------------------------- o gatilho (GET gatilho, gatilho/ajuste)
# as gravações abertas no gatilho (as duas últimas: A e B do Comparar), só os canais pedidos; e os disparos aceitos de cada
# configuração (navegar de um disparo ao outro não refaz a conta). O .npz é lido e fechado (no Windows, um arquivo aberto
# não se apaga)
_cache_vetores, _cache_disparos = OrderedDict(), OrderedDict()
trava_gat = threading.Lock()


def vetores_da_gravacao(arq, nomes):
    """(chave da gravação, {canal: vetor float}) dos canais pedidos que a gravação tem."""
    st = arq.stat()
    chave = (str(arq), st.st_mtime_ns, st.st_size)
    with trava_gat:
        d = _cache_vetores.pop(chave, None) or {}
        _cache_vetores[chave] = d
        while len(_cache_vetores) > 2:
            _cache_vetores.popitem(last=False)
    faltam = [k for k in nomes if k not in d and k not in NAO_CANAIS]
    if faltam:
        with np.load(arq, allow_pickle=False) as z:
            for k in faltam:
                if k in z.files:
                    d[k] = np.ravel(z[k]).astype(float)
    return chave, {k: d[k] for k in nomes if k in d}


VIVO_PROCURA_MAX = 250_000    # ao vivo, sem as n varreduras no fim: procura para trás até tantas amostras (~60 ms), não a rodada toda


def vetores_vivo(nomes, rodada, ultimos_s=None, desde=None, amostras=None):
    """Da rodada ao vivo (a mesma da página: rodada = o _rodada_vivo dela), o trecho do fim: os últimos ultimos_s
    segundos, ou desde o instante desde, ou as últimas amostras. (t, {canal: vetor}, inteira?) ou None (outra rodada)."""
    with trava:                                  # só a cópia das listas na trava (a /publicar não espera a conta)
        meta = vivo["meta"]
        if meta is None or meta.get("_rodada_vivo") != rodada:
            return None
        d = vivo["dados"]
        t = d.get("t") or []
        L = min([len(t)] + [len(d[k]) for k in nomes if k in d])
        if L == 0:
            i0 = 0
        elif desde is not None:
            i0 = bisect.bisect_left(t, desde, 0, L)
        elif ultimos_s is not None:
            i0 = bisect.bisect_left(t, t[L - 1] - ultimos_s, 0, L)
        else:
            i0 = max(0, L - amostras)
        tt = t[i0:L]
        cs = {k: d[k][i0:L] for k in nomes if k in d}
    return np.array(tt, dtype=float), {k: np.array(v, dtype=float) for k, v in cs.items()}, i0 == 0


XY_MAX = 20_000                                  # o painel XY da página não desenha mais que isso (XY_MAX_PONTOS no scope.js)


def amostras_xy(nomes, rodada, de=None, ate=None, ultimos_s=None, maximo=1000):
    """O painel XY com o Run online: a tela chega reduzida (o mínimo e o máximo de cada coluna, de instantes diferentes em
    cada sinal: juntar o x de um com o y de outro desenha cantos que o circuito nunca fez). Aqui, as amostras de verdade da
    tela, todos os sinais no mesmo instante, uma a cada passo, no trecho que o painel mostra (de/ate em s, ou os últimos
    ultimos_s, ou a tela toda), no máximo `maximo`; a última sempre vai (o ● de agora). (lote, passo) ou None (outra rodada)."""
    with trava:                                  # só a cópia na trava (a /publicar não espera a conta)
        meta = vivo["meta"]
        if meta is None or meta.get("_rodada_vivo") != rodada:
            return None
        d = vivo["dados"]
        t = d.get("t") or []
        nomes = [k for k in dict.fromkeys(nomes) if k != "t" and k in d]
        L = min([len(t)] + [len(d[k]) for k in nomes])
        i0, i1 = 0, L
        if L and ultimos_s is not None:
            i0 = bisect.bisect_left(t, t[L - 1] - ultimos_s, 0, L)
        if L and de is not None:
            i0 = max(i0, bisect.bisect_left(t, de, 0, L))
        if L and ate is not None:
            i1 = min(i1, bisect.bisect_right(t, ate, 0, L))
        if i1 <= i0:
            return {"t": [], **{k: [] for k in nomes}}, 1
        passo = -(-(i1 - i0) // max(1, maximo))
        a = i0 + (i1 - 1 - i0) % passo           # de passo em passo, terminando na última
        cs = {k: d[k][a:i1:passo] for k in ["t"] + nomes}
    tt = [float(f"{x:.12g}") for x in cs.pop("t")]
    lote = {"t": tt}
    for k, v in cs.items():
        lote[k] = [float(f"{x:.7g}") if x is not None and math.isfinite(x) else None for x in v]
    return lote, passo


def pedido_gatilho(q):
    """Os parâmetros do gatilho num GET: (cfg, None) ou (None, o campo errado)."""
    def um(k, pad=None):
        v = q.get(k, [pad])[0]
        return pad if v in (None, "") else v

    def num(k, pad, lo=-np.inf, hi=np.inf):
        try:
            v = float(um(k, pad))
        except (TypeError, ValueError):
            raise ValueError(k) from None
        if not (np.isfinite(v) and lo <= v <= hi):
            raise ValueError(k)
        return v
    try:
        cfg = {"fonte": um("fonte", ""), "borda": um("borda", "subida"), "modo": um("modo", "auto")}
        if not cfg["fonte"] or len(cfg["fonte"]) > 200:
            raise ValueError("fonte")
        if cfg["borda"] not in gatilho.BORDAS:
            raise ValueError("borda")
        if cfg["modo"] not in gatilho.MODOS:
            raise ValueError("modo")
        canais = [c for c in (um("canais", "") or "").split(",") if c]
        if len(canais) > gatilho.CANAIS_MAX or any(len(c) > 200 for c in canais):
            raise ValueError("canais")
        cfg["canais"] = list(dict.fromkeys(canais))
        cfg["nivel"] = num("nivel", 0)
        cfg["hist"] = num("hist", 0, 0)
        cfg["janela"] = num("janela", 0.02, 1e-12, 1e6)
        cfg["pre"] = num("pre", 0.1, 0, 1)
        cfg["holdoff"] = num("holdoff", 0, 0, 1e6)
        cfg["n"] = int(num("n", 1, 1, gatilho.N_MAX))
        cfg["medir"] = num("medir", 0, 0, 1e6)           # até onde o Medir lê (s do disparo): a captura do Run vai até lá
        cfg["vive"] = num("vive", VIGIA_VIVE_S, 1, 90)   # por quanto tempo o Run segue vigiando sem outro pedido (s)
        cfg["k"] = int(num("k", -1, -1e9, 1e9))
        cfg["pontos"] = int(num("pontos", 1000, 1, 1e5))
        cfg["desde"] = None if um("desde") is None else num("desde", 0)
        cfg["de"] = None if um("de") is None else num("de", 0)        # Único: os dados a partir daqui (a página já viu antes)
        cfg["em"] = None if um("em") is None else num("em", 0)
        a, _, b = (um("quem", "") or "")[:40].rpartition(".")        # o painel que pede e a vez dele, e a captura que ele tem na tela
        cfg["quem"], cfg["tem"] = (a, int(b)) if a and b.isdecimal() else ("", 0), um("tem", "")
        cfg["so"] = um("so") == "1"                      # só para seguir armado (o Pausar, a aba escondida): a página não desenha a resposta
    except ValueError as e:
        return None, str(e)
    return cfg, None


# ---------------------------------------------------------------- a vigia (o Run: gatilho.Vigia, do lado do publicador)
# Um painel que espera um disparo (Único, ou o Normal sem nenhum na tela) registra o pedido aqui; a resposta do /publicar o leva
# ao Run, que passa a olhar todas as amostras, e o disparo volta inteiro ("disparo"). Sem isto, com a tela de 20 ms, o aperto de
# um botão caía entre dois quadros e o Único ficava armado para sempre.
vigias = OrderedDict()                       # id → {cfg, quando, vigiando, capturas}, só da rodada ao vivo (com a trava)
VIGIA_VIVE_S = 10.0                          # a página que não pergunta há tanto tempo fechou, ou saiu do gatilho
VIGIAS_MAX = 16
VIGIA_DEIXADA_S = 5.0                        # quem espera pergunta a cada 3,5 s (com a aba escondida, avisa outro prazo: vive)
PAROU_S = 2.0                                # sem amostra nova há tanto tempo (e há 3 envios): o Run está pausado (ou acabou)
CAPTURA_S = 2.0                              # o Único com o disparo na tela espera por tanto tempo o que a vigia pegou (espera_captura)
DENSO_S = 5.0                                # disparos juntos (todo quadro tem um): por tanto tempo, o Normal vive só dos quadros


def atentos():
    """Os pedidos que o Run ainda deve vigiar, como o gatilho.Vigia os lê."""
    agora, saida = time.monotonic(), []
    with trava:
        dt = float((vivo["meta"] or {}).get("dt") or 0)
        for i, v in vigias.items():
            c = v["cfg"]
            if agora - v["quando"] > c["vive"] or agora < v["denso"] or (c["modo"] == "unico" and v["capturas"]):
                continue
            if c["borda"] == "mudanca" and not vivo["sabe_mudanca"]:
                continue
            antes, desde = c["janela"] * c["pre"], c["desde"]
            if v["capturas"]:                    # religado (a página voltou a perguntar): o que já foi capturado e ainda está na tela não volta
                # (uma amostra adiante ao menos: com o pré-disparo de 100 %, a janela acaba no próprio disparo)
                desde = max(desde or 0.0, v["capturas"][-1]["t"] + max(c["janela"] - antes + c["holdoff"], dt))
            saida.append({"id": i, "fonte": c["fonte"], "borda": c["borda"], "nivel": c["nivel"], "hist": c["hist"],
                          "escala": vivo["escala"].get(c["fonte"], 0.0), "antes": antes,
                          "depois": c["janela"] - antes, "medir": c["medir"], "espaco": c["holdoff"], "modo": c["modo"], "desde": desde})
    return saida


def anota_escala(maior):
    """O maior |valor| de cada sinal da rodada ao vivo, com o de mais um envio. Com a trava."""
    for k, m in maior.items():
        vivo["escala"][k] = max(m, vivo["escala"].get(k, 0.0))


def anota_vigia(vigiando=(), densos=(), medindo=()):
    """O que o Run diz a cada envio: os pedidos que está vigiando, os que largou (os disparos são juntos) e os da mudança que ainda
    esperam a fonte ficar estável. Com a trava."""
    for i, v in vigias.items():
        v["vigiando"], v["medindo"] = i in vigiando, i in medindo
        if i in densos:
            v["denso"] = time.monotonic() + DENSO_S


def guarda_captura(corpo):
    """Uma captura do Run (as amostras em volta do disparo, float64 em base64). Com a trava."""
    v = vigias.get(corpo.get("id"))
    if v is None or (v["cfg"]["modo"] == "unico" and v["capturas"]):   # o pedido já saiu, ou o Único já tem a dele (a 1ª)
        return
    v["capturas"].append({"t": float(corpo["t"]), "lote": {k: np.frombuffer(base64.b64decode(x), dtype="<f8") for k, x in corpo["lote"].items()}})
    tam = lambda: sum(x.size for w in vigias.values() for c in w["capturas"] for x in c["lote"].values())
    for w in vigias.values():                # a memória fixa: saem as mais velhas (a última de cada pedido fica)
        while len(w["capturas"]) > 1 and tam() > 2 * gatilho.VIGIA_VALORES:
            w["capturas"].popleft()


def espera_captura(i, t0):
    """O Único com um disparo na tela (em t0): vale a captura da vigia? O Run manda a tela primeiro, em seguida o que a vigia pegou e,
    por último, o aviso do que ela vigia. A pergunta que cai no meio espera o resto desse envio (nunca um que ainda não começou):
    sem isto a tela respondia sozinha, a página congelava, e a captura que chegava logo depois se perdia, com o pré-disparo de
    antes do quadro. False: vale a tela, porque a vigia não tem esse disparo (só viu um de depois), ou o envio parou no meio (CAPTURA_S)."""
    with trava:
        v = vigias.get(i)
        if v is None:
            return False
        ate = vivo["avisos"] + vivo["aberto"]
        chegou.wait_for(lambda: v["capturas"] or vigias.get(i) is not v or vivo["fim"] or vivo["avisos"] >= ate, CAPTURA_S)
        return vigias.get(i) is v and bool(v["capturas"]) and v["capturas"][0]["t"] <= t0


def completa_captura(c, antes):
    """O começo que falta numa captura (o disparo logo depois de armar: a vigia ainda não guardava), das amostras que a tela tem,
    se emendam sem buraco. Com a trava."""
    ts, tl = vivo["dados"].get("t") or [], c["lote"]["t"]
    if not len(ts) or tl.size < 2:
        return
    dt = gatilho.passo_tipico(tl)
    if tl[0] <= c["t"] - antes + 1e-3 * dt:
        return
    b, a = bisect.bisect_left(ts, tl[0] - 0.5 * dt), bisect.bisect_left(ts, c["t"] - antes - 2.5 * dt)
    x = np.array(ts[a:b], dtype=float)
    if not x.size or tl[0] - x[-1] > 1.5 * dt:
        return
    a += int(np.flatnonzero(np.diff(x) > 1.5 * dt)[-1]) + 1 if np.any(np.diff(x) > 1.5 * dt) else 0
    d = vivo["dados"]
    c["lote"] = {k: np.concatenate([np.array(d[k][a:b] if k in d and len(d[k]) >= b else [np.nan] * (b - a), dtype=float), v]) for k, v in c["lote"].items()}


def solta_os_de_antes(quem, vez, fica):
    """Um painel tem um pedido por vez: os de antes (armou de novo, mudou o nível, a janela) saem, se eram só dele. Ficam o de agora e o
    da captura que ele ainda mostra (fica). A vez: um pedido atrasado na rede não solta o que veio depois dele. Com a trava."""
    for k in [k for k, v in vigias.items() if k not in fica and v["quem"].get(quem, vez) < vez]:
        del vigias[k]["quem"][quem]
        if not vigias[k]["quem"]:
            del vigias[k]


def vigia_que_sai(fica, agora):
    """Com pedidos demais, o que sai (nunca o fica): o que espera e ninguém pergunta mais; senão, a captura mais velha de um Único
    (ela já está na tela, e só faria falta com a página recarregada); um que ainda pergunta, por último. Com a trava."""
    def ordem(v):
        c = v["cfg"]
        if c["modo"] == "unico" and v["capturas"]:
            return 1
        return 0 if agora - v["quando"] > (VIGIA_DEIXADA_S if c["vive"] <= VIGIA_VIVE_S else c["vive"]) else 2
    return min((k for k in vigias if k != fica), key=lambda k: ordem(vigias[k]))   # (min: o 1º dos iguais, o mais velho)


def vigia_do(rodada, cfg, registra=True, na_tela=False):
    """O registro do pedido da página, ou None: {id, vigiando, capturas}. registra: passa a valer (se ainda não havia); na_tela: a
    tela já tem uma varredura inteira, até onde o Medir lê, e sem captura a vigia não precisa seguir (nos disparos juntos, ela só
    atrasava o Run)."""
    chave = [rodada] + [cfg[k] for k in ("modo", "fonte", "borda", "nivel", "hist", "janela", "pre", "holdoff")] + [
        cfg["desde"] if cfg["modo"] != "auto" else None]   # cada vez que se arma é outro pedido, com as suas capturas
    i = hashlib.sha1(json.dumps(chave).encode()).hexdigest()[:16]
    agora, (quem, vez) = time.monotonic(), cfg["quem"]
    with trava:
        if quem:
            solta_os_de_antes(quem, vez, (i, cfg["tem"]))
        v, n = vigias.get(i), cfg["n"] if cfg["modo"] == "normal" else 1   # n: a persistência de quem pede (dois painéis iguais dividem)
        if v is None:
            if not registra:
                return None
            v = vigias[i] = {"cfg": dict(cfg), "vigiando": False, "medindo": False, "denso": 0.0, "quem": {}, "capturas": deque(maxlen=gatilho.N_MAX)}
            v["quando"] = agora
            while len(vigias) > VIGIAS_MAX:
                vigias.pop(vigia_que_sai(i, agora))
        v["quem"][quem] = max(vez, v["quem"].get(quem, 0))
        v["cfg"].update(medir=cfg["medir"], vive=cfg["vive"])
        if v["denso"] and agora >= v["denso"]:   # acabou o descanso: as capturas de antes dele já são velhas
            v["denso"] = 0.0
            v["capturas"].clear()
        v["quando"] = agora if not na_tela or (v["capturas"] and not v["denso"]) else float("-inf")
        vigias.move_to_end(i)
        for c in v["capturas"]:
            completa_captura(c, cfg["janela"] * cfg["pre"])
        return {"id": i, "vigiando": v["vigiando"], "medindo": v["medindo"], "denso": agora < v["denso"], "capturas": list(v["capturas"])[-n:]}


def corpo_gatilho(r, canais, extra):
    """A resposta em binário: b"MAIG", uint32 com o tamanho do cabeçalho JSON, o cabeçalho, zeros até um múltiplo de 4 e
    os float32 little-endian: o eixo (s, relativo ao disparo; n_x valores) e, por varredura (da mais velha à mais nova),
    cada canal de "canais" na ordem (NaN: sem amostra)."""
    tem = [c for c in canais if c in r["y"]]
    cab = dict({k: r[k] for k in ("fora", "medindo") if r.get(k)}, **extra, estado=r["estado"], disparos=r["disparos"], k=r["k"], t=r["t"], t_fim=r["t_fim"], env=r["env"],
               n_x=int(r["x"].size), canais=tem, faltam=[c for c in canais if c not in r["y"]])
    cab = json.dumps(cab, separators=(",", ":")).encode()
    partes = [r["x"]] + [r["y"][c][i] for i in range(len(r["t"])) for c in tem]
    dados = np.concatenate(partes).astype("<f4").tobytes() if partes else b""
    base = (8 + len(cab) + 3) // 4 * 4
    return b"MAIG" + struct.pack("<I", len(cab)) + cab + bytes(base - 8 - len(cab)) + dados


class Manipulador(LeCorpoAteOFim, BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _resposta(self, codigo, corpo, tipo="application/json", extra=None):
        corpo = corpo if isinstance(corpo, bytes) else json.dumps(corpo, separators=(",", ":")).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _rota(self):
        """(url, rota sem o prefixo /maisim/scope ou /maisim/figuras): /maisim/scope/eventos e /eventos dão a mesma rota."""
        u = urlparse(self.path)
        for pre in (PREFIXO, FIGURAS):
            if u.path.startswith(pre + "/"):
                return u, u.path[len(pre):]
        return u, u.path

    def do_GET(self):
        lingua.do_pedido(self.headers)
        if not host_local(self):
            return self._resposta(421, {"erro": lingua.tr("scope_srv.so_maisim")})
        u, rota = self._rota()
        if u.path in ("/", "/index.html", "/maisim-scope", "/maisim-scope/", PREFIXO):
            self.send_response(302)
            q = u.query.replace("\n", "").replace("\r", "")
            self.send_header("Location", PREFIXO + "/" + (("?" + q) if q else ""))
            self.end_headers()
            return
        if u.path == PREFIXO + "/":
            return self._resposta(200, (AQUI / "static" / "index.html").read_bytes(), TIPOS[".html"])
        if u.path == FIGURAS:
            self.send_response(302)
            q = u.query.replace("\n", "").replace("\r", "")
            self.send_header("Location", FIGURAS + "/" + (("?" + q) if q else ""))
            self.end_headers()
            return
        if u.path == FIGURAS + "/":
            return self._resposta(200, (AQUI / "static" / "figuras" / "index.html").read_bytes(), TIPOS[".html"])
        if rota.startswith("/static/"):
            n = Path(rota).name
            arq = dentro_de(AQUI / "static" / n, AQUI / "static")
            if u.path.startswith(FIGURAS + "/"):                                 # os do Figuras; o resto, os do scope
                fig = dentro_de(AQUI / "static" / "figuras" / n, AQUI / "static" / "figuras")
                if fig is not None and fig.is_file():
                    arq = fig
            if rota in ("/static/maisim-i18n.js", "/static/maisim-dica.js"):   # as traduções e as dicas: um arquivo só, o da
                arq = RAIZ / "app" / "public" / Path(rota).name                   # página inicial (app/public)
            if arq is not None and arq.is_file():
                return self._resposta(200, arq.read_bytes(), TIPOS.get(arq.suffix, "application/octet-stream"))
            return self._resposta(404, {"erro": lingua.tr("scope_srv.nao_achei")})
        if rota == "/rodadas":                         # (uma varredura para os pedidos que chegam juntos: Junta)
            return self._resposta(200, lista_rodadas())
        if rota == "/estilos":                         # o Figuras: os estilos prontos (largura, fonte, corpo) e as fontes instaladas
            try:
                fs = figura.fontes()
            except ImportError:                        # sem o matplotlib: a página mostra o aviso ao gerar
                fs = {k: not f.get("precisa") for k, f in figura.FONTES.items()}
            return self._resposta(200, {"estilos": figura.ESTILOS, "fontes": fs})
        if rota == "/canais":                          # o Figuras: os sinais, a meta e o começo e o fim do tempo de uma rodada
            arq = gravacao(parse_qs(u.query).get("arq", [""])[0])
            if arq is None or not arq.is_file():
                return self._resposta(400, {"erro": lingua.tr("scope_srv.arquivo_invalido")})
            d = np.load(arq, allow_pickle=False)
            t = d["t"] if "t" in d.files else np.zeros(1)
            return self._resposta(200, {"meta": json.loads(str(d["meta"])) if "meta" in d.files else {},
                                        "canais": [k for k in d.files if k not in NAO_CANAIS and k != "t"],
                                        "t0": float(t[0]) if len(t) else 0.0, "t1": float(t[-1]) if len(t) else 0.0})
        if rota == "/orfas":                           # as pastas de rodada sem gravação (para apagar junto)
            ps = pastas_orfas()
            return self._resposta(200, {"n": len(ps), "tamanho": sum(tamanho_pasta(d) for d in ps)})
        if rota in ("/rodada", "/rodada.bin"):
            rel = parse_qs(u.query).get("arq", [""])[0]
            arq = gravacao(rel)
            if arq is None or not arq.is_file():
                return self._resposta(400, {"erro": lingua.tr("scope_srv.arquivo_invalido")})
            if rota == "/rodada":                    # JSON (o de antes; a página usa o binário e cai neste se faltar)
                return self._resposta(200, le_npz(arq))
            inicio, canais, vetores, tam = le_npz_bin(arq)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(inicio) + tam))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(inicio)
            pos = 0
            for c, v in zip(canais, vetores):        # vetor a vetor, sem montar tudo de novo na memória
                self.wfile.write(bytes(c["desloc"] - pos))
                self.wfile.write(memoryview(v).cast("B"))
                pos = c["desloc"] + v.nbytes
            return
        if rota == "/xy":
            return self._xy(parse_qs(u.query))
        if rota == "/gatilho/amostras":                  # as amostras de uma captura da vigia, para o Medir: já não estão na tela
            return self._amostras_da_captura(parse_qs(u.query))
        if rota in ("/gatilho", "/gatilho/ajuste"):
            return self._gatilho(parse_qs(u.query), rota == "/gatilho/ajuste")
        if rota == "/eventos":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            self.close_connection = True         # quando o fluxo acaba, a conexão fecha (não fica aberta, muda)
            q = FilaCliente()
            pq = parse_qs(u.query)
            so_ativa = pq.get("ativa") == ["1"]   # ?ativa=1 (o scope aberto pelo trilho): a já terminada não vem, salvo para
            tinha = (pq.get("rodada") or [None])[0]   # a página que já a tinha (rodada=, a aba que volta): ela fica sabendo do fim
            with trava:                          # quem chega no meio recebe o que já veio: a foto e a inscrição juntas (o que
                foto = None                      # chegar depois vai para a fila, na ordem); o JSON sai fora da trava, para
                if vivo["meta"] is not None and not (so_ativa and vivo["fim"] and vivo["meta"].get("_rodada_vivo") != tinha):   # uma rodada grande não parar o servidor a cada aba que volta
                    ritmo = ONLINE and vivo["janela"] > 0 and not vivo["fim"]   # online, o Run em andamento: a tela vem no ritmo
                    foto = (vivo["meta"], None if ritmo else {k: list(v) for k, v in vivo["dados"].items()}, vivo["fim"], vivo["bancada"])
                    q.rodada, q.suja = vivo["meta"].get("_rodada_vivo"), ritmo
                clientes.append(q)
            try:
                self.wfile.write(b": ok\n\n")         # um byte já: a página sabe que conectou (o proxy da página só abre com dados)
                self.wfile.flush()
                if foto is not None:
                    meta, dados, fim, bancada = foto
                    self.wfile.write(f"event: inicio\ndata: {json.dumps(meta)}\n\n".encode())
                    if dados is not None:
                        self.wfile.write(f"event: dados\ndata: {json.dumps(dados, separators=(',', ':'))}\n\n".encode())
                    if bancada is not None:
                        self.wfile.write(f"event: bancada\ndata: {json.dumps(bancada, separators=(',', ':'))}\n\n".encode())
                    if fim:
                        self.wfile.write(b"event: fim\ndata: {}\n\n")
                    self.wfile.flush()
                while True:
                    espera = 15
                    if q.suja or q.inteira_falta:        # online, o Run: a tela atual quando o ritmo deixa; parada, a inteira
                        espera = (q.prox if q.suja else max(q.prox, q.mudou + ENVIO_QUIETO_S)) - time.monotonic()
                        if espera <= 0:
                            msg = tela_para(q, inteira=not q.suja)
                            if msg:
                                self.wfile.write(msg)
                                self.wfile.flush()
                                # um link lento demora mais a levar a tela do que o ritmo dela: sem esta folga, a volta
                                # mandaria outra tela e nunca leria a fila (o mostrador e a tendência parariam)
                                q.prox = max(q.prox, time.monotonic() + 0.05)
                            continue
                        espera = min(15, espera)
                    try:
                        msg = q.get(timeout=espera)
                    except queue.Empty:
                        if q.suja or q.inteira_falta:
                            continue
                        msg = b": ping\n\n"
                    if msg is ACORDA:
                        q.acordando = False
                        continue
                    if msg is EM_DIA:                    # ficou para trás: a tela atual, feita agora
                        msg = em_dia(q)
                        if not msg:
                            continue
                    elif msg.startswith(FIM) and (q.suja or q.inteira_falta):   # o Parar: a tela inteira antes do fim
                        self.wfile.write(tela_para(q, inteira=True))
                    elif msg.startswith(INICIO):         # outra rodada: a tela que vier é a dela (a inteira da anterior não)
                        q.rodada = json.loads(msg.split(b"data: ", 1)[1]).get("_rodada_vivo")
                        q.inteira_falta = False
                    self.wfile.write(msg)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):   # a página fechou (Aborted: o 10053 do Windows)
                pass
            finally:
                with trava:
                    if q in clientes:
                        clientes.remove(q)
            return
        return self._resposta(404, {"erro": lingua.tr("scope_srv.rota_desconhecida")})

    def do_POST(self):
        lingua.do_pedido(self.headers)
        if not host_local(self):
            return self._resposta(421, {"erro": lingua.tr("scope_srv.so_maisim")})
        rota = self._rota()[1]
        if rota == "/apagar":
            if not pedido_local(self, True):
                return self._resposta(403, {"erro": lingua.tr("scope_srv.so_maisim")})
            return self._apagar()
        if rota == "/figura":
            return self._figura()
        if rota == "/importar_mat":
            return self._importar_mat()
        if rota != "/publicar":
            return self._resposta(404, {"erro": lingua.tr("scope_srv.rota_desconhecida")})
        if not publicacao_valida(self):
            return self._resposta(403, {"erro": lingua.tr("scope_srv.so_maisim")})
        corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        tipo = corpo.get("tipo")
        # o JSON de cada mensagem sai antes da trava; o vivo e as filas mudam juntos, com ela (quem conecta no meio recebe a
        # foto e só o que veio depois: nunca um lote duas vezes)
        if tipo == "inicio":
            with trava:                          # a meta não identifica a rodada (repetir a mesma dá meta igual): o número
                if corpo.get("retoma") and vivo["meta"] is not None and not vivo["fim"] and time.monotonic() - vivo["quando"] < MUDO_S:
                    retomada = False             # a bancada que volta (o scope reiniciou, ou outra rodada a tirou do ao vivo)
                else:                            # só entra com o ao vivo livre: nunca tira uma rodada que está andando
                    retomada = True
                if retomada:
                    vivo["n"] += 1               # separa, na página, uma rodada nova de uma reconexão na mesma rodada
                    rodada = f"{PARTIDA}-{vivo['n']}"
                    meta = dict(corpo["meta"], _rodada_vivo=rodada)
                    janela = (meta.get("bancada") or {}).get("janela") if isinstance(meta.get("bancada"), dict) else None
                    vivo.update(meta=meta, dados={}, fim=False, bancada=None, quando=time.monotonic(), amostra=time.monotonic(), ritmo=0.0, escala={}, sabe_mudanca=False, avisos=0, aberto=False,
                                janela=int(janela) if isinstance(janela, (int, float)) and janela > 0 else 0)
                    vigias.clear()
                    chegou.notify_all()
                    difunde_com_trava("inicio", codifica("inicio", meta))
            if not retomada:
                return self._resposta(409, {"erro": lingua.tr("scope_srv.outra_rodada"), "codigo": "outra_rodada"})
            return self._resposta(200, {"ok": True, "rodada": rodada, "vendo": len(clientes)})   # quem publica manda a rodada nas mensagens seguintes
        if tipo not in ("dados", "quadro", "bancada", "vigia", "disparo", "fim"):
            return self._resposta(200, {"ok": True})
        sabe = "medindo" in corpo and tipo in ("bancada", "vigia")
        vigia = {k: corpo.pop(k, None) or [] for k in ("vigiando", "densos", "medindo")} if tipo in ("bancada", "vigia") else {}   # (não é da página)
        msg = b"" if tipo in ("disparo", "vigia") else codifica(tipo, {} if tipo == "fim" else corpo if tipo == "bancada" else corpo["lote"])
        maior = {k: float(m) for k, v in corpo["lote"].items() if len(v) and np.isfinite(m := np.fmax.reduce(np.abs(np.array(v, dtype=float))))
                 } if tipo in ("dados", "quadro") else {}
        with trava:
            sem_inicio, vivo["sabe_mudanca"] = vivo["meta"] is None, vivo["sabe_mudanca"] or sabe
            # o publicador daqui manda sempre o número da rodada (None: o início dele não chegou); um de antes, nunca
            numerada = "rodada" in corpo
            outra = not sem_inicio and (corpo["rodada"] != vivo["meta"].get("_rodada_vivo") if numerada
                                        else vivo["janela"] > 0)
            if not outra and tipo != "vigia":    # (o Run pausado que só pergunta não segura o ao vivo)
                vivo["quando"] = time.monotonic()
                if tipo in ("dados", "quadro"):
                    vivo["ritmo"] = max(min(vivo["quando"] - vivo["amostra"], 5.0), vivo["ritmo"] / 2)   # (uma pausa some em poucos envios)
                    vivo["amostra"] = vivo["quando"]
            if outra:
                pass                             # outra rodada começou a publicar depois desta (um run.py com --scope no meio
                                                 # da bancada), ou esta não tem número e a do ao vivo é uma bancada: não entra
                                                 # (misturadas, as amostras de uma cresceriam sem fim na outra, e o fim de
                                                 # uma terminaria a outra); o 409 diz a quem publica para ceder
            elif sem_inicio:
                # sem o "inicio" (o scope reiniciou, ou subiu, com a rodada no meio): nada a guardar (sem a janela, a bancada
                # cresceria sem fim). Os dados ainda vão às páginas abertas, como antes (a que já tinha a rodada segue
                # desenhando); o 409 diz ao publicador da bancada para mandar o início e a tela de novo. O fim vai também
                if tipo in ("dados", "fim"):
                    if tipo == "fim":
                        vivo["fim"] = True
                    difunde_com_trava(tipo, msg)
            elif tipo == "dados":
                anota_escala(maior)
                for k, v in corpo["lote"].items():
                    d = vivo["dados"].setdefault(k, [])
                    d.extend(v)
                    if vivo["janela"] and len(d) > vivo["janela"]:   # a bancada: só a última janela (a rodada não tem fim)
                        del d[:len(d) - vivo["janela"]]
                difunde_com_trava("dados", msg)
            elif tipo == "quadro":               # a bancada em quadros (a janela curta): a tela inteira de uma vez, substitui
                j = vivo["janela"]
                anota_escala(maior)
                vivo["dados"] = {k: list(v[-j:] if j else v) for k, v in corpo["lote"].items()}
                difunde_com_trava("quadro", msg)
            elif tipo == "bancada":              # o mostrador e a tendência: vale o último (tamanho fixo); a tendência vem
                guardado = {k: v for k, v in corpo.items() if k != "rodada"}   # ~1 vez/s e por pedaços: guardada emendada,
                guardado["tendencia"] = junta_tendencia(vivo["bancada"] and vivo["bancada"].get("tendencia"),   # inteira, para
                                                        corpo.get("tendencia"))   # a foto de quem chega (a página emenda o resto)
                vivo["bancada"] = guardado
                anota_vigia(**vigia)
                difunde_com_trava("bancada", msg)
            elif tipo == "vigia":                # o Run pausado: só o que ele vigia (e a resposta, com quem espera)
                anota_vigia(**vigia)
            elif tipo == "disparo":              # um disparo que a vigia do Run pegou: a página o recebe no próximo pedido dela
                guarda_captura(corpo)
            else:
                vivo["fim"] = True
                difunde_com_trava("fim", msg)
            if not outra and not sem_inicio:
                vivo["aberto"] = tipo in ("dados", "quadro") or (tipo == "disparo" and vivo["aberto"])
                vivo["avisos"] += tipo in ("bancada", "vigia")
                chegou.notify_all()
        if outra:
            return self._resposta(409, {"erro": lingua.tr("scope_srv.outra_rodada"), "codigo": "outra_rodada"})
        if sem_inicio and tipo != "fim":         # (um publicador de antes, sem o número, não conhece o 409: para ele, 200)
            return self._resposta(409 if numerada else 200, {"erro": lingua.tr("scope_srv.sem_inicio"), "codigo": "sem_inicio"})
        # vendo: as páginas do Scope abertas (o Run online pausa sem ninguém); atentos: os gatilhos armados nelas (o Run não pula amostra)
        return self._resposta(200, dict({"ok": True, "vendo": len(clientes)}, **({"atentos": atentos()} if vivo["janela"] else {})))

    def _amostras_da_captura(self, q):
        with trava:
            v = vigias.get(q.get("vigia", [""])[0])
            c = v["capturas"][-1] if v and v["capturas"] else None
        if c is None:
            return self._resposta(404, {"erro": lingua.tr("scope_srv.gatilho_sem_captura")})
        nomes = ["t"] + [k for k in q.get("canais", [""])[0].split(",") if k in c["lote"] and k != "t"][:gatilho.CANAIS_MAX]
        cab = json.dumps({"disparo": c["t"], "canais": nomes, "n": int(c["lote"]["t"].size)}, separators=(",", ":")).encode()
        cab += b" " * (-(8 + len(cab)) % 8)              # b"MAIA", o tamanho do cabeçalho, ele e os float64 (o t e cada canal)
        self._resposta(200, b"MAIA" + struct.pack("<I", len(cab)) + cab + b"".join(c["lote"][k].astype("<f8").tobytes() for k in nomes),
                       "application/octet-stream")

    def _do_run(self, rodada, cfg, t, fonte, extra):
        """O Único e o Normal num Run: o disparo que a vigia dele pegou, ou a espera por ela; None: vale a tela, como numa
        rodada comum (a vigia ainda não começou, os disparos são juntos ou a janela é grande demais para ela: extra diz)."""
        with trava:
            dt, J, n_can = float((vivo["meta"] or {}).get("dt") or 0), vivo["janela"], len(vivo["dados"])
            anda = J > 0 and not vivo["fim"]             # (com fim, a rodada traz todas as amostras; a que acabou não espera nada)
        cabe = anda and gatilho.vigia_cabe(cfg["janela"], dt, n_can)
        cfg0 = cfg
        if not gatilho.vigia_cabe(cfg["janela"] * cfg["pre"] + cfg["medir"], dt, n_can):
            cfg = dict(cfg, medir=0)                     # o Medir longo demais: a captura fica na janela do gatilho
        registra, na_tela, ate_medir = cabe, False, False
        muda = cfg["borda"] == "mudanca"
        if registra and cfg["modo"] == "normal" and not muda:   # o Normal só quando a tela, já cheia, não tem uma varredura inteira
            tela = vetores_vivo(["t", cfg["fonte"]], rodada, amostras=J)
            registra = tela is not None and tela[0].size >= J - 1 and cfg["fonte"] in tela[1]
            if registra:
                T = gatilho.so_desde(gatilho.disparos(tela[0], tela[1][cfg["fonte"]], cfg["nivel"], cfg["borda"], cfg["hist"]), tela[0], cfg["desde"])
                antes = cfg["janela"] * cfg["pre"]
                T = T[(T - antes >= tela[0][0]) & (T + cfg["janela"] - antes <= tela[0][-1])]
                na_tela = bool(T.size) and not cfg["so"]   # (a página não a desenha: quem pega o disparo para ela é a vigia)
                ate_medir = na_tela and bool(np.any(T + cfg["medir"] <= tela[0][-1]))   # (senão, a captura que a vigia ainda junta vale)
                registra = not na_tela
        v = vigia_do(rodada, cfg, registra, ate_medir)
        if na_tela and v and not v["capturas"]:
            return None
        if v and v["capturas"] and not v["denso"]:       # (densos: a tela mostra os mais novos)
            rs = [gatilho.da_captura(c, cfg["canais"], cfg) for c in v["capturas"]]
            r = rs[-1]
            rs = [q for q in rs if q["x"].size == r["x"].size and q["y"].keys() == r["y"].keys()]
            r = dict(r, t=[q["t"][0] for q in rs], y={c: [q["y"][c][0] for q in rs] for c in r["y"]}, disparos=len(rs), k=None)
            extra.update(vigia=v["id"], captura=True)
            if muda and cfg["modo"] == "normal":         # a próxima: a página diz se a fonte ainda se acomoda
                extra.update(vigiando=anda and v["vigiando"], medindo=anda and v["vigiando"] and v["medindo"])
            return r
        if anda and not cabe:
            extra["demais"] = True                       # a página avisa: um disparo entre duas telas pode passar
            if muda and J * dt < cfg["janela"] * (2 - cfg["pre"]):   # a mudança precisa, na tela, de uma janela parada e do que vem depois dela
                extra["nunca"] = True
            if J * dt < 4 * cfg["janela"]:               # e a tela não guarda a espera pela varredura cheia (escolhe): vale o que ela tem
                cfg0["parou"] = True
        if not (anda and v) or v["denso"]:
            return None
        extra.update(vigia=v["id"], vigiando=v["vigiando"])
        if muda:                                          # só a vigia: a tela vem em quadros, e não diz onde a fonte estava antes deles
            extra["medindo"] = v["vigiando"] and v["medindo"]
        elif not v["vigiando"] or cfg["modo"] == "unico":   # o Único olha também a tela: o disparo pode ter chegado antes da vigia
            return None
        r = gatilho.calcula(t, fonte, {c: t for c in cfg["canais"]}, dict(cfg, modo="normal", em=None), T_aceitos=np.zeros(0))
        return dict(r, estado="esperando" if cfg["modo"] == "normal" else "medindo" if extra.get("medindo") else "armado")

    def _gatilho(self, q, ajuste):
        """As varreduras do gatilho (ou, no ajuste, o nível, a histerese e a janela sugeridos) de uma gravação (arq) ou da
        rodada ao vivo (rodada: o _rodada_vivo da página; outra rodada → 409, a página espera a dela)."""
        cfg, errado = pedido_gatilho(q)
        if cfg is None:
            return self._resposta(400, {"erro": lingua.tr("scope_srv.gatilho_campo", campo=errado)})
        rel, rodada = q.get("arq", [""])[0], q.get("rodada", [""])[0]
        nomes = list(dict.fromkeys(["t", cfg["fonte"]] + cfg["canais"]))
        janela, antes = cfg["janela"], cfg["janela"] * cfg["pre"]
        if rel:
            arq = gravacao(rel)
            if arq is None or not arq.is_file():
                return self._resposta(400, {"erro": lingua.tr("scope_srv.arquivo_invalido")})
            chave, vs = vetores_da_gravacao(arq, nomes)
            vivo_ = False
        else:
            muda, historia, J = cfg["borda"] == "mudanca" and not ajuste, 0.0, 0
            if muda:                                # a mudança olha também para trás: onde a fonte estava antes dela (Mudanca)
                with trava:
                    m, J, cfg["acabou"], cfg["escala"] = vivo["meta"] or {}, vivo["janela"], vivo["fim"], vivo["escala"].get(cfg["fonte"], 0.0)
                    cfg["run"] = J > 0
                    dt = float(m["dt"]) if isinstance(m.get("dt"), (int, float)) else 0.0
                historia = 5 * max(janela, 128 * dt)   # (as 4 janelas do trecho mais longo e o que uma referência vale)
            if ajuste:
                got = vetores_vivo(nomes, rodada, amostras=1_000_000)
            elif cfg["modo"] == "unico" and cfg["desde"] is not None:   # armado: desde o clique (ou de onde a página já olhou)
                got = vetores_vivo(nomes, rodada, desde=max(cfg["desde"], cfg["de"] or 0) - 1.001 * antes - historia)   # (com o pré-disparo)
                with trava:
                    cfg["parou"] = vivo["fim"] or time.monotonic() - vivo["amostra"] > max(PAROU_S, 3 * vivo["ritmo"])
            else:                                   # do fim para trás, até achar as n varreduras (ou a rodada inteira)
                got = vetores_vivo(nomes, rodada, ultimos_s=4 * cfg["n"] * (janela + cfg["holdoff"]) + 3 * janela + historia)
            if got is None:
                return self._resposta(409, {"erro": lingua.tr("scope_srv.gatilho_outra_rodada")})
            t, vs, inteira = got
            vs["t"] = t
            chave, vivo_, cfg["inicio"] = None, True, inteira and not J
            if muda and not J and not inteira and cfg["desde"] is not None:   # o que se achar antes de "de" é do corte (sem corte, não:
                cfg["desde"] = max(cfg["desde"], cfg["de"] or 0)   # a da 1ª janela só se confirma nove janelas depois). No Run, o desde é da vigia
        if "t" not in vs or cfg["fonte"] not in vs:
            return self._resposta(404, {"erro": lingua.tr("scope_srv.gatilho_sem_fonte", fonte=cfg["fonte"])})
        t, fonte = vs["t"], vs[cfg["fonte"]]
        if ajuste:
            return self._resposta(200, {"ajuste": gatilho.sugere(t, fonte)})
        canais = {c: vs[c] for c in cfg["canais"] if c in vs and c != "t"}
        extra = {"rodada": rodada, "vivo": True}
        if vivo_ and cfg["modo"] != "auto" and not (cfg["modo"] == "unico" and cfg["desde"] is None):
            r = self._do_run(rodada, cfg, t, fonte, extra)
            if r is not None:
                return self._resposta(200, corpo_gatilho(r, cfg["canais"], extra), "application/octet-stream")
        if vivo_:
            r = gatilho.calcula(t, fonte, canais, cfg, vivo=True)
            # poucos disparos: mais para trás, 4× por vez, até VIVO_PROCURA_MAX amostras (a página pede a cada ~400 ms: numa
            # rodada longa com a fonte parada, não relê a rodada inteira a cada pedido; o Normal guarda a última na tela)
            while not inteira and cfg["modo"] != "unico" and r["disparos"] < cfg["n"] and t.size < VIVO_PROCURA_MAX:
                got = vetores_vivo(nomes, rodada, amostras=min(VIVO_PROCURA_MAX, max(1000, 4 * t.size)))
                if got is None:
                    return self._resposta(409, {"erro": lingua.tr("scope_srv.gatilho_outra_rodada")})
                t, vs, inteira = got
                cfg["inicio"] = inteira and not J
                canais = {c: vs[c] for c in cfg["canais"] if c in vs and c != "t"}
                r = gatilho.calcula(t, vs[cfg["fonte"]], canais, cfg, vivo=True)
            if "vigia" in extra and r["t"] and not cfg["so"]:   # a tela já tem o disparo
                i, captura = extra.pop("vigia"), None
                extra.pop("vigiando")
                meio = 0.5 * gatilho.passo_tipico(t)
                if cfg["modo"] == "unico" and espera_captura(i, r["t"][0] + meio):
                    captura = self._do_run(rodada, cfg, t, fonte, extra)
                # (a vigia que começou pouco antes do disparo não tem o pré-disparo todo; se a tela dele já saiu, a daqui vale mais)
                cheia = lambda q: sum(float(np.isfinite(v[0]).mean()) for v in q["y"].values())
                if captura and (captura["t"][0] < r["t"][0] - meio or cheia(captura) > cheia(r) - 0.01):
                    r = captura
                else:                                    # este painel não espera mais
                    with trava:
                        v = vigias.get(i)
                        if v:
                            v["quem"].pop(cfg["quem"][0], None)
                            if not v["quem"]:            # (outro, com o Pausar, pode esperar o mesmo)
                                del vigias[i]
                    for k in ("vigia", "vigiando", "captura"):   # (as do 2º _do_run)
                        extra.pop(k, None)
        else:
            ck = (chave, cfg["fonte"], cfg["borda"], cfg["nivel"], cfg["hist"], janela - antes, cfg["holdoff"], cfg["borda"] == "mudanca" and janela,
                  cfg["modo"] == "normal" and cfg["desde"])
            with trava_gat:
                T = _cache_disparos.get(ck)
            r = gatilho.calcula(t, fonte, canais, cfg, T_aceitos=T)
            if T is None and cfg["modo"] != "unico" and r.get("fora") is None:   # (o "fora" sai da conta: não a pula)
                with trava_gat:
                    _cache_disparos[ck] = r["T_aceitos"]
                    while len(_cache_disparos) > 8:
                        _cache_disparos.popitem(last=False)
            extra = {"arq": rel, "vivo": False}
        return self._resposta(200, corpo_gatilho(r, cfg["canais"], extra), "application/octet-stream")

    def _xy(self, q):
        """O painel XY com o Run online (amostras_xy): canais (separados por vírgula), rodada (o _rodada_vivo da página;
        outra rodada → 409), de/ate ou ultimos (s) e max (pontos)."""
        def num(k, lo, hi):
            v = q.get(k, [""])[0]
            if v == "":
                return None
            x = float(v)                         # (ValueError: o campo errado)
            if not (lo <= x <= hi):
                raise ValueError
            return x
        campo = "canais"
        try:
            canais = [c for c in q.get("canais", [""])[0].split(",") if c][:12]
            if not canais or any(len(c) > 200 for c in canais):
                raise ValueError
            campo, de = "de", num("de", -1e12, 1e12)
            campo, ate = "ate", num("ate", -1e12, 1e12)
            campo, ultimos = "ultimos", num("ultimos", 0, 1e12)
            campo, maximo = "max", num("max", 1, XY_MAX)
        except ValueError:
            return self._resposta(400, {"erro": lingua.tr("scope_srv.xy_campo", campo=campo)})
        rodada = q.get("rodada", [""])[0]
        got = amostras_xy(canais, rodada, de=de, ate=ate, ultimos_s=ultimos, maximo=int(maximo or 1000))
        if got is None:
            return self._resposta(409, {"erro": lingua.tr("scope_srv.xy_outra_rodada")})
        lote, passo = got
        return self._resposta(200, {"rodada": rodada, "passo": passo, "lote": lote})

    def _figura(self):
        """A figura para artigo (figura.py): o arquivo no formato pedido, ou a prévia em PNG. Só a página do MaiSim
        (X-MaiSim): gera arquivo a partir das gravações daqui."""
        if not pedido_local(self, True):
            return self._resposta(403, {"erro": lingua.tr("figura.so_maisim")})
        try:
            corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self._resposta(400, {"erro": lingua.tr("scope_srv.arquivo_invalido")})
        def resolve(rel):
            arq = gravacao(str(rel or ""))
            if arq is None or not arq.is_file():
                raise figura.ErroFigura(lingua.tr("scope_srv.arquivo_invalido"))
            return arq
        try:
            info = {}
            if corpo.get("formato") == "matlab":         # o pacote MATLAB: os dados (.mat) e o script que redesenha (.m)
                dados, tipo = figura_matlab.pacote(corpo, resolve)
            else:
                dados, tipo = figura.figura(corpo, resolve, info)
        except figura.ErroFigura as e:
            return self._resposta(503 if "matplotlib" in str(e) else 400, {"erro": str(e)})
        return self._resposta(200, dados, tipo, {"X-Eixos": json.dumps(info.get("eixos") or []),
                                                     "X-Legendas": json.dumps(info.get("legendas") or [])})   # onde ficou cada gráfico e cada legenda

    def _importar_mat(self):
        """Um .mat do MATLAB (o corpo do pedido, os bytes do arquivo; ?nome= o nome dele, ?tempo= o vetor do tempo, se a
        pessoa escolheu) vira rodadas daqui (importa_mat.py). Só a página do MaiSim (X-MaiSim): grava nas rodadas."""
        if not pedido_local(self, True):
            return self._resposta(403, {"erro": lingua.tr("scope_srv.so_maisim")})
        try:
            tam = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            tam = 0
        if tam <= 0:
            return self._resposta(400, {"erro": lingua.tr("scope_srv.arquivo_invalido")})
        if tam > LIMITE_MAT:
            return self._resposta(413, {"erro": lingua.tr("importa_mat.grande")})
        q = parse_qs(urlparse(self.path).query)
        dados = self.rfile.read(tam)
        try:
            feitos = importa_mat.importa(dados, q.get("nome", [""])[0], BUSCA[0], q.get("tempo", [""])[0] or None)
        except importa_mat.ErroImporta as e:
            return self._resposta(400, {"erro": str(e), "candidatos": e.candidatos})
        except OSError:
            return self._resposta(500, {"erro": lingua.tr("importa_mat.gravar")})
        return self._resposta(200, {"rodadas": [{"arq": nome(f), "rotulo": le_meta(f).get("rotulo", "")} for f in feitos]})

    def _apagar(self):
        """Apaga gravações pedidas pela tela: só scope_*.npz das pastas do scope; de uma rodada do simu, a pasta inteira
        (pasta_da_rodada). Recusa a que está rodando e, sem "guardadas": true, as guardadas. "orfas": true apaga também as
        pastas de rodada sem gravação."""
        corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        with trava_apagar:
            r = self._apaga(corpo)
        return self._resposta(200, r)

    def _apaga(self, corpo):
        apagados, recusados, ja, viva = [], [], [], rodando_agora()
        for rel in corpo.get("arqs", []):
            arq = gravacao(rel)
            if arq is not None and arq.suffix == ".npz" and not arq.exists():
                ja.append(rel)                          # já tinha saído (outro pedido, outra aba): não é erro
                continue
            if not (arq is not None and arq.suffix == ".npz" and arq.is_file()):
                recusados.append({"arq": rel, "por": lingua.tr("scope_srv.nao_gravacao"), "codigo": "nao_gravacao"})
                continue
            d = pasta_da_rodada(arq, le_meta(arq))
            if d and viva not in (None, "?") and d.resolve() == viva.resolve():
                recusados.append({"arq": rel, "por": lingua.tr("scope_srv.rodando"), "codigo": "rodando"})
                continue
            if d and (d / GUARDADA).exists() and not corpo.get("guardadas"):
                recusados.append({"arq": rel, "por": lingua.tr("scope_srv.guardada"), "codigo": "guardada"})
                continue
            tam = tamanho_pasta(d) if d else arq.stat().st_size
            if d:
                shutil.rmtree(d, onerror=_some_ja_saiu)
            else:
                arq.unlink(missing_ok=True)
            apagados.append({"arq": rel, "tamanho": tam, "pasta": bool(d)})
        orfas = []
        if corpo.get("orfas"):
            for d in pastas_orfas():
                tam = tamanho_pasta(d)
                shutil.rmtree(d, onerror=_some_ja_saiu)
                orfas.append({"pasta": d.name, "tamanho": tam})
        print(f"apagadas pela tela: {len(apagados)} ({sum(a['tamanho'] for a in apagados) / 1e6:.1f} MB) + {len(orfas)} pastas sem gravação;"   # i18n-ok (log)
              f" já tinham saído: {len(ja)}; recusadas: {recusados}", flush=True)
        return {"apagados": apagados, "recusados": recusados, "ja": ja, "orfas": orfas}


def _some_ja_saiu(func, caminho_, info):
    """rmtree: um arquivo que sumiu no meio (outro pedido apagando a mesma pasta) não é erro; o resto é."""
    if not issubclass(info[0], FileNotFoundError):
        raise info[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=int(os.environ["MAISIM_PORTA_SCOPE"]))
    a = ap.parse_args()
    PORTAS_PAGINA.add(a.porta)                       # a página do scope servida direto por ele (sem a do MaiSim)
    ThreadingHTTPServer.request_queue_size = 128         # conexões à espera, como no app/pagina.py
    srv = ThreadingHTTPServer(("127.0.0.1", a.porta), Manipulador)
    def aquece():                                        # a 1ª lista já rápida: lê os metas em segundo plano ao subir
        for base in BUSCA:
            for f in (base.rglob("scope_*.npz") if base.is_dir() else []):
                d = pasta_da_rodada(f, le_meta(f))
                if d:
                    tamanho_pasta(d)
    lingua.thread(aquece).start()
    srv.daemon_threads = True
    print(f"maisim-scope em http://localhost:{a.porta}{PREFIXO}/", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
