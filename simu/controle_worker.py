"""Processo de UM controlador do /maisim/simu (painel "Controle"): o servidor manda pedidos em JSON, um por linha, e lê uma
resposta por linha. Cada controlador (cada instância) roda no seu processo: isolado (sem memória comum com os outros) e em
paralelo com eles (o servidor manda a amostra a todos e depois recolhe). Um erro ou um laço infinito no código do usuário
não derruba o servidor (que mata o processo se ele não responder no prazo). O print() do usuário vai para a saída de erro
(o log da rodada, com o nome da instância na frente quando há mais de uma), não para o protocolo.

Pedidos: {"op": "carrega", "codigo", "arquivo", "nome", "p": {parâmetros}, "atuacoes": {local: do circuito} | null (todas),
"nomes": [os controladores da rodada], "prefixar": bool, "modulos": {"x.py": código}, "outros": [arquivos de outros
controladores]} → executa o código, confere passo() e chama iniciar(p, e). Os módulos (os .py que não são controladores)
são importados da memória (import x), neste processo: rodam na mesma amostra de quem os chama, sem atraso;
{"op": "passo", "t": t, "m": {medidas DESTE controlador}, "msgs": [mensagens que chegaram]} → chama passo(t, m, p, e) e
devolve as atuações {"a": {nome no circuito: valor}}, o que foi para o scope {"s": {nome: valor}} e as mensagens enviadas
{"env": [{"para", "dados"}]}; {"op": "parametros", "p": {…}} → acionamento de p[...].
Erro: {"ok": false, "erro": "...", "arquivo": "x.py", "linha": n, "instancia": nome, "traceback": "..."}.
"""
import importlib.abc
import importlib.util
import json
import math
import sys
import traceback
import os

# os textos nos dois idiomas (config/lingua.py, simu/textos.py): importados e logo tirados do sys.path e do sys.modules (a pasta
# do MaiSim não é importável pelo código do usuário: um textos.py dele é o dele). O idioma vem do servidor em MAISIM_LINGUA
_AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(_AQUI), "config"), _AQUI]
import lingua  # noqa: E402
import textos  # noqa: E402,F401
del sys.path[:2]
for _m in ("lingua", "textos"):
    sys.modules.pop(_m, None)
LINGUA = os.environ.get("MAISIM_LINGUA") or "pt"


def Path_ok(d):
    return os.path.abspath(d) == os.path.dirname(os.path.abspath(__file__))

# o protocolo (no modo pipe, o do Windows: o stdout) fica num descritor só dele, e o fd 1 passa a ser o log (o stderr): o que
# o código escreve direto na saída (um os.write(1, …), uma biblioteca em C, um programa que ele chama) vai para o
# controle.log em vez de virar uma "resposta", que travava a rodada até o prazo; o mesmo do controle_worker_c.py
saida = os.fdopen(os.dup(1), "w", buffering=1)
os.dup2(2, 1)
# no Windows isso não chega à msvcrt.dll, que tem a sua própria tabela de descritores (uma DLL do MinGW ou do TinyCC), nem, com o
# pythonw.exe (o do atalho), ao STD_OUTPUT_HANDLE (uma DLL que escreve pelo WriteFile): o texto se perdia; os dois também viram o log
# (só o de um programa chamado sem captura, com o pythonw.exe, continua sem aparecer)
if os.name == "nt":
    import ctypes
    import msvcrt
    try:
        _log = msvcrt.get_osfhandle(2)
        ctypes.windll.kernel32.SetStdHandle(-11, ctypes.c_void_p(_log))       # -11: STD_OUTPUT_HANDLE
        _crt = ctypes.cdll.msvcrt
        _crt._open_osfhandle.argtypes, _crt._open_osfhandle.restype = [ctypes.c_void_p, ctypes.c_int], ctypes.c_int
        _fd = _crt._open_osfhandle(ctypes.c_void_p(_log), 0)
        if _fd >= 0:
            _crt._dup2(_fd, 1)
    except (OSError, AttributeError):
        pass


class Saida:
    """print() do usuário: para o log, com o nome da instância na frente de cada linha (quando há mais de uma)."""
    def __init__(self):
        self.quem, self.inicio = "", True

    def write(self, s):
        for parte in s.splitlines(keepends=True):
            sys.stderr.write((f"[{self.quem}] " if self.inicio and self.quem else "") + parte)
            self.inicio = parte.endswith("\n")
        return len(s)

    def flush(self):
        sys.stderr.flush()


log = sys.stdout = Saida()
cfg = {"nome": "controle", "arquivo": "controle.py", "atuacoes": None, "nomes": [], "prefixar": False, "varios": False}
ns, p, e, reg, linhas, caixa, enviadas = {}, {}, {}, {}, {}, [], []    # linhas: {arquivo: [linhas]} (o controlador e os módulos)


def scope(nome, valor):
    """Manda uma variável do controle para o scope (vale para esta amostra)."""
    reg[(f"{cfg['nome']}_{nome}" if cfg["prefixar"] else str(nome))] = float(valor)


def _valor_msg(k, v):
    """Um valor de mensagem: número, None ("sem valor ainda") ou uma lista curta de números — um fasor (re, im), um vetor
    (Marcelo, 19/10: a estratégia de controle manda fasores do central às células, e o envia só aceitava número)."""
    if v is None:
        return None
    if isinstance(v, (list, tuple)):
        if len(v) > 64:
            raise ValueError(lingua.tr("worker.envia_lista_longa", k=repr(k), n=len(v)))
        try:
            return [float(x) for x in v]
        except (TypeError, ValueError):
            raise TypeError(lingua.tr("worker.envia_lista_numeros", k=repr(k), v=repr(v))) from None
    try:
        return float(v)
    except (TypeError, ValueError):
        raise TypeError(lingua.tr("worker.envia_valor", k=repr(k), v=repr(v))) from None


def envia(para, dados):
    """Manda uma mensagem a outro controlador (ou a uma lista deles): dados = {nome: valor}, com valor um número, None ou
    uma lista de números (um fasor (re, im) chega como [re, im]). Os controladores calculam
    juntos; a mensagem chega na 1ª amostra depois desta com t ≥ agora + a latência da rede (nunca na mesma amostra)."""
    destinos = [para] if isinstance(para, str) else list(para)
    for d in destinos:
        if d not in cfg["nomes"] or d == cfg["nome"]:
            raise NameError(lingua.tr("worker.envia_sem_controlador", d=repr(d),
                                      outros=', '.join(x for x in cfg['nomes'] if x != cfg['nome']) or lingua.tr("worker.nenhum")))
    if not isinstance(dados, dict):
        raise TypeError(lingua.tr("worker.envia_dados"))
    msg = {str(k): _valor_msg(k, v) for k, v in dados.items()}
    enviadas.extend({"para": d, "dados": dict(msg)} for d in destinos)


def recebe():
    """As mensagens que chegaram desde a última chamada, na ordem: [{"de", "t" (instante do envio), "dados"}]."""
    out = list(caixa)
    caixa.clear()
    return out


class Modulos(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Os módulos do controle: `import aquisicao` acha o aquisicao.py que veio no carrega (da memória, sem disco). Rodam
    neste processo, quando o controlador chama: na mesma amostra, sem atraso. Um .py que é de outro controlador (processo
    à parte) não se importa: o erro diz isso."""
    def __init__(self):
        self.fontes, self.outros = {}, set()

    def find_spec(self, nome, caminho=None, alvo=None):
        if nome in self.fontes:
            return importlib.util.spec_from_loader(nome, self, origin=f"{nome}.py")
        if nome in self.outros:
            raise ImportError(lingua.tr("worker.modulo_de_outro", nome=nome))
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, mod):
        mod.__dict__.update(scope=scope, envia=envia, recebe=recebe, math=math, __file__=f"{mod.__name__}.py")
        exec(compile(self.fontes[mod.__name__], f"{mod.__name__}.py", "exec"), mod.__dict__)


modulos = Modulos()
sys.meta_path.insert(0, modulos)
if sys.path and sys.path[0] and Path_ok(sys.path[0]):           # a pasta do MaiSim (a deste arquivo) não é importável pelo usuário
    sys.path.pop(0)


# o canal com o servidor: o stdin/stdout (um pedido e uma resposta por linha) ou, com MAISIM_CTL_ENDERECO, uma conexão do
# multiprocessing (socket Unix no Linux, pipe nomeado no Windows; a chave em MAISIM_CTL_CHAVE): uma mensagem por pedido e por
# resposta, e o servidor lê as respostas direto, sem uma thread por controlador. O endereço e a chave saem do ambiente (o
# código do usuário não os vê); o stdout, nesse caso, vai para o controle.log, como o stderr
_ENDERECO = os.environ.pop("MAISIM_CTL_ENDERECO", None)
_CHAVE = os.environ.pop("MAISIM_CTL_CHAVE", "")
_conexao = None
if _ENDERECO:
    from multiprocessing.connection import Client
    _conexao = Client(_ENDERECO, authkey=bytes.fromhex(_CHAVE))


def responde(obj):
    if _conexao is not None:
        _conexao.send_bytes(json.dumps(obj).encode())
        return
    saida.write(json.dumps(obj) + "\n")
    saida.flush()


def pedidos():
    """Os pedidos do servidor, um a um, até ele fechar o canal."""
    if _conexao is None:
        yield from sys.stdin
        return
    while True:
        try:
            yield _conexao.recv_bytes().decode()
        except (EOFError, OSError):
            return


def erro(exc):
    quadros = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename in linhas]   # só o código do usuário (e os módulos)
    if isinstance(exc, SyntaxError) and exc.filename in linhas:     # sintaxe de um módulo (ao importar): o arquivo e a linha dele
        arq, linha = exc.filename, exc.lineno
    else:
        arq = quadros[-1].filename if quadros else cfg["arquivo"]
        linha = quadros[-1].lineno if quadros else getattr(exc, "lineno", None)
    texto = "".join(lingua.tr("worker.quadro", arq=f.filename, linha=f.lineno, func=f.name,
                              codigo=linhas[f.filename][f.lineno - 1].strip() if 0 < f.lineno <= len(linhas[f.filename]) else '')
                    for f in quadros)
    responde({"ok": False, "erro": f"{type(exc).__name__}: {exc}", "arquivo": arq, "linha": linha,
              "instancia": cfg["nome"] if cfg["varios"] else None,
              "traceback": (lingua.tr("worker.onde", texto=texto) if texto else "")[-3000:]})


class Medidas(dict):
    """O m deste controlador: só as medidas dele; pedir outra diz quais existem (em vez de um KeyError seco)."""
    def __missing__(self, k):
        raise KeyError(lingua.tr("worker.medida_nao_ha", k=repr(k), medidas=', '.join(sorted(self)) or lingua.tr("worker.nenhuma")))


with lingua.com(LINGUA):                          # os erros no idioma de quem começou a rodada
    for pedido_txt in pedidos():
        try:
            pedido = json.loads(pedido_txt)
            if pedido["op"] == "carrega":
                cfg.update({k: pedido[k] for k in ("nome", "arquivo", "atuacoes", "nomes", "prefixar", "varios") if k in pedido})
                log.quem = cfg["nome"] if cfg["varios"] else ""
                ns = {"__name__": cfg["nome"], "scope": scope, "envia": envia, "recebe": recebe, "math": math}
                for nome in list(modulos.fontes):            # os módulos de antes saem (cada carrega importa de novo)
                    sys.modules.pop(nome, None)
                modulos.fontes = {k[:-3]: v for k, v in (pedido.get("modulos") or {}).items()}
                modulos.outros = {k[:-3] for k in (pedido.get("outros") or [])}
                linhas = {cfg["arquivo"]: pedido["codigo"].split("\n"), **{k: v.split("\n") for k, v in (pedido.get("modulos") or {}).items()}}
                exec(compile(pedido["codigo"], cfg["arquivo"], "exec"), ns)
                if not callable(ns.get("passo")):
                    raise NameError(lingua.tr("worker.precisa_passo", arq=cfg['arquivo']))
                p, e = dict(pedido["p"]), {}
                if callable(ns.get("iniciar")):
                    ns["iniciar"](p, e)
                responde({"ok": True})
            elif pedido["op"] == "passo":
                reg.clear(); enviadas.clear()
                caixa.extend(pedido.get("msgs") or [])
                a = ns["passo"](pedido["t"], Medidas(pedido["m"]), p, e)
                if a is None:
                    a = {}
                if not isinstance(a, dict):
                    raise TypeError(lingua.tr("worker.passo_nao_dict", tipo=type(a).__name__))
                out, mapa = {}, cfg["atuacoes"]
                for k, v in a.items():
                    k = str(k)
                    if mapa is not None and k not in mapa:
                        raise KeyError(lingua.tr("worker.nao_atuacao", k=repr(k), atuacoes=', '.join(sorted(mapa)) or lingua.tr("worker.nenhuma")))
                    if isinstance(v, (list, tuple)) or getattr(v, "ndim", 0) == 1:
                        # o padrão dentro da amostra: um valor por Δt do Gecko (o timer de PWM do SM, que compara a portadora
                        # a cada Δt com m fixo na amostra — Marcelo, 20/10: rodar no MaiSim o controle do artigo)
                        v = [float(x) for x in v]
                        if not v or not all(math.isfinite(x) for x in v):
                            raise ValueError(lingua.tr("worker.padrao_invalido", k=k))
                    else:
                        v = float(v)
                        if not math.isfinite(v):
                            raise ValueError(lingua.tr("worker.nao_finito", k=k, v=v))
                    out[mapa[k] if mapa is not None else k] = v
                responde({"ok": True, "a": out, "s": dict(reg), "env": list(enviadas)})
            elif pedido["op"] == "parametros":           # acionamento de p[...] durante a rodada
                p.update(pedido["p"])
                responde({"ok": True})
            else:
                responde({"ok": False, "erro": lingua.tr("worker.pedido_desconhecido", op=pedido.get('op'))})
        except Exception as exc:                      # erro no código do usuário: arquivo, linha e traceback para a tela
            erro(exc)
