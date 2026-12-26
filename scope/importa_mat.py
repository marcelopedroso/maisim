"""Um .mat do MATLAB como rodadas do scope (Marcelo, 23/12: trazer o resultado do Simulink de um coautor e comparar com as
rodadas do MaiSim na mesma figura). O arquivo é lido pelo config/arquivo_mat.py (v5 e v7) e cada grupo de sinais com um
tempo vira uma gravação (scope_<nome>.npz, com a planta "matlab"), que o Scope e o Figuras listam como as outras.

Um grupo: as variáveis do arquivo, ou um struct (em qualquer nível: D.caso1), com os vetores numéricos dele. O tempo do
grupo: o vetor chamado t, time, tempo ou tout (maiúsculas ou não), ou o nome que o pedido disser; sem um no grupo, o do
grupo de cima, se o tamanho casa. Os sinais: os vetores reais do tamanho do tempo; uma matriz com uma dimensão do tamanho
do tempo, uma coluna por sinal (nome_1, nome_2…). Sem tempo em grupo nenhum, ErroImporta com os candidatos (os vetores
crescentes), para a página perguntar qual é."""
import json
import os
import re
import time
from pathlib import Path

import numpy as np

import arquivo_mat
from caminhos import dentro_de
import lingua

PLANTA = "matlab"
TEMPOS = ("t", "time", "tempo", "tout")
MAX_RODADAS = 64                                         # de um arquivo só
MAX_LIDO = 1 << 30                                       # bytes do arquivo depois de descomprimir (a memória do servidor)
MAX_COLUNAS = 32                                         # de uma matriz que vira sinais


class ErroImporta(ValueError):
    def __init__(self, mensagem, candidatos=None):
        super().__init__(mensagem)
        self.candidatos = candidatos or []


def _vetor(v):
    """O vetor real (1-D, float) de uma matriz N×1 ou 1×N com pelo menos 2 valores; senão None."""
    if isinstance(v, np.ndarray) and v.ndim == 2 and min(v.shape) == 1 and v.size >= 2 and v.dtype.kind in "fiub":
        return np.ravel(v).astype(float)
    return None


def _e_tempo(v):
    return v is not None and bool(np.all(np.isfinite(v))) and bool(np.all(np.diff(v) >= 0)) and v[-1] > v[0]


def _grupos(no, caminho, tempo_de_cima, quer, nivel=0):
    """Os grupos de um struct (e os de dentro): (caminho, t, {sinal: vetor}); e, sem tempo, (caminho, None, candidatos)."""
    if not isinstance(no, dict) or nivel > 8:
        return
    vet = {k: _vetor(v) for k, v in no.items()}
    vet = {k: v for k, v in vet.items() if v is not None}
    nt = next((k for k in vet if (k == quer if quer else k.lower() in TEMPOS) and _e_tempo(vet[k])), None)
    t = vet[nt] if nt else tempo_de_cima
    if t is not None:
        sinais = {k: v for k, v in vet.items() if k != nt and len(v) == len(t)}
        for k, v in no.items():                              # a matriz N×k (ou k×N): uma coluna por sinal
            if isinstance(v, np.ndarray) and v.ndim == 2 and min(v.shape) > 1 and v.dtype.kind in "fiub" and len(t) in v.shape:
                m = v if v.shape[0] == len(t) else v.T
                if m.shape[1] <= MAX_COLUNAS:
                    sinais.update({f"{k}_{j + 1}": m[:, j].astype(float) for j in range(m.shape[1])})
        if sinais:
            yield caminho, t, sinais
    elif vet:
        yield caminho, None, [k for k, v in vet.items() if _e_tempo(v)]
    for k, v in no.items():
        sub = f"{caminho}.{k}" if caminho else k
        if isinstance(v, dict):
            yield from _grupos(v, sub, t, quer, nivel + 1)
        elif isinstance(v, list) and v and all(isinstance(x, dict) for x in v):   # uma matriz de structs: D(1), D(2)…
            for j, x in enumerate(v[:MAX_RODADAS]):
                yield from _grupos(x, f"{sub}({j + 1})", t, quer, nivel + 1)


def _limpo(nome):
    return re.sub(r"[^A-Za-z0-9_]+", "_", str(nome)).strip("_") or "mat"


def _pasta_nova(pasta, nome):
    """A pasta de uma rodada importada, conferida: o nome vem do arquivo da pessoa e do que há dentro dele, e a pasta tem
    de ficar DENTRO da das rodadas (o _limpo já só deixa letras, números e _; isto é a segunda tranca). Fora: ErroImporta.
    Devolve a pasta como foi PEDIDA (pasta / nome), não o caminho real do dentro_de: com a pasta das rodadas atrás de um link
    (ou num nome curto do Windows) o real é outro, e o nome da rodada tem de ser o mesmo que a lista do Scope dá."""
    d = dentro_de(Path(pasta) / f"{time.strftime('%Y-%m-%d_%H%M%S')}_{nome}", pasta)
    if d is None or d.parent != Path(os.path.realpath(pasta)):   # (uma pasta logo abaixo da das rodadas, nada mais fundo)
        raise ErroImporta(lingua.tr("importa_mat.gravar"))
    return Path(pasta) / d.name


def rodadas(variaveis, tempo=None):
    """[(rótulo, t, {sinal: vetor})] das variáveis de um .mat (ver o cabeçalho); tempo: o nome do vetor do tempo, se a pessoa
    escolheu. Nada para importar: ErroImporta."""
    achados = list(_grupos(variaveis, "", None, str(tempo) if tempo else None))
    bons = [(c, t, s) for c, t, s in achados if t is not None][:MAX_RODADAS]
    if bons:
        return bons
    cand = sorted({k for _c, t, ks in achados if t is None for k in ks})
    if cand:
        raise ErroImporta(lingua.tr("importa_mat.sem_tempo"), cand)
    nao_lidas = sorted({v.classe for v in variaveis.values() if isinstance(v, arquivo_mat.NaoLido)})
    if nao_lidas:                                            # só objetos (timeseries, Dataset do Simulink, tabela)
        raise ErroImporta(lingua.tr("importa_mat.so_objetos"))
    raise ErroImporta(lingua.tr("importa_mat.sem_sinais"))


def erro_de_leitura(e):
    """A mensagem, no idioma do pedido, de um ErroMat ao ler."""
    return lingua.tr({"v73": "importa_mat.v73", "nao_mat": "importa_mat.nao_mat", "grande": "importa_mat.grande"}.get(e.codigo, "importa_mat.corrompido"))


def importa(dados, nome_arq, pasta, tempo=None):
    """Grava em `pasta` (a das rodadas) uma gravação por grupo do .mat em `dados` (bytes); devolve os arquivos gravados, na
    ordem do arquivo. nome_arq: o nome do .mat (vai para o rótulo). Um arquivo que não dá para ler ou sem sinais: ErroImporta."""
    try:
        variaveis = arquivo_mat.le_bytes(dados, MAX_LIDO)
    except arquivo_mat.ErroMat as e:
        raise ErroImporta(erro_de_leitura(e)) from e
    origem = Path(str(nome_arq or "arquivo.mat").replace("\\", "/")).name[:120]
    base, feitos = _limpo(Path(origem).stem)[:40], []
    for caminho, t, sinais in rodadas(variaveis, tempo):
        rotulo = caminho or Path(origem).stem
        canais, usados = {}, {"t", "meta"}
        for k, v in sinais.items():                          # os nomes do MATLAB já servem; só não repetir os reservados
            n = _limpo(k)
            while n in usados:
                n += "_"
            usados.add(n)
            canais[n] = v
        dt = float(np.median(np.diff(t))) if len(t) > 1 else 0.0
        meta = {"planta": PLANTA, "rotulo": rotulo, "modelo": origem, "arquivo": origem, "dt": dt, "Ts": dt,
                "tfim": float(t[-1]), "sinais": [{"canal": k} for k in canais]}
        nome = _limpo(f"{base}_{caminho}" if caminho else base)[:80]
        d, k = _pasta_nova(pasta, nome), 2
        while d.exists():
            d, k = _pasta_nova(pasta, f"{nome}_{k}"), k + 1
        d.mkdir(parents=True)
        arq = d / f"scope_{nome}.npz"
        tmp = d / "gravando.npz"                             # só entra na lista (scope_*) depois de gravada inteira
        np.savez_compressed(tmp, meta=json.dumps(meta, ensure_ascii=False), t=t, **canais)
        tmp.replace(arq)
        feitos.append(arq)
    return feitos
