"""Trocar e apagar um arquivo sem quebrar no Windows. Lá, um arquivo aberto por um instante por outro (uma thread do
servidor lendo, a página perguntando a cada segundo, o Gecko, o antivírus, a indexação) faz os.replace e unlink falharem
com "Access is denied" (PermissionError): o pedido quebrava, ou a tarefa em segundo plano morria (nos testes do Windows,
o resumo pela IA de um contexto ficou "gerando" para sempre, e abrir um circuito quebrou ao apagar o conferencia.ipes).
Tenta de novo por até 2 s; no Linux e no macOS isso não acontece, e o primeiro erro sobe como antes. Quem lê também: o
arquivo no meio da troca dá o mesmo erro a quem o abre (de_novo). Um lugar só: o servidor, os contextos, a conta, a nuvem,
as IAs e a atualização usam estas."""
import os
import time
from pathlib import Path

WIN = os.name == "nt"
VEZES, ESPERA = 40, 0.05


def _de_novo(f):
    for i in range(VEZES):
        try:
            return f()
        except PermissionError:
            if not WIN or i == VEZES - 1:
                raise
            time.sleep(ESPERA)


def de_novo(f):
    """f(), com as mesmas novas tentativas no Windows: para ler um arquivo que outro está trocando naquele instante (lá, abrir o
    meta.json no meio do os.replace de outra thread dá "Permission denied", e o contexto parecia não existir)."""
    return _de_novo(f)


def troca(tmp, arq):
    """os.replace(tmp, arq): o arquivo inteiro ou nada, com novas tentativas no Windows."""
    _de_novo(lambda: os.replace(tmp, arq))


def grava(arq, texto):
    """Grava o texto inteiro ou nada: num provisório ao lado, trocado no fim. Interrompida no meio, fica o que havia. Se a troca não
    passa no Windows (outro programa com o arquivo aberto o tempo todo), grava direto. Uma gravação por vez: a trava é de quem chama."""
    arq = Path(arq)
    tmp = arq.with_name(f".{arq.name}.novo")
    tmp.write_text(texto)
    try:
        troca(tmp, arq)
    except PermissionError:
        arq.write_text(texto)
        apaga(tmp)


def apaga(arq):
    """Apaga o arquivo (se existir), com novas tentativas no Windows."""
    _de_novo(lambda: Path(arq).unlink(missing_ok=True))
