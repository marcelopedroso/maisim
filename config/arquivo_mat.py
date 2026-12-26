"""Arquivos .mat do MATLAB (Marcelo, 23/12: os coautores usam MATLAB; o resultado do MaiSim tem de abrir lá), por código
próprio: só a biblioteca padrão e o numpy, sem scipy (o MaiSim instalado não a leva).

grava(arq, variaveis) escreve o formato v5 ("MATLAB 5.0 MAT-file", sem compressão: o `load` de qualquer MATLAB e do Octave
lê). Cada variável pode ser:
- um número, uma lista ou uma matriz numérica do numpy (até 2 dimensões; um vetor sai em coluna, como o MATLAB espera de um
  sinal no tempo) → double;
- um texto → char;
- um dict → struct 1×1, com um campo por chave (os valores, de novo um destes).
As mensagens de erro (ErroMat) são em inglês: o módulo também é usado de dentro do script de quem usa (modo script).
Os nomes de variável e de campo têm de ser nomes válidos do MATLAB: nome_valido(texto) faz um a partir de qualquer texto e
nomes_validos(textos) faz vários sem repetir.

O formato (MAT-File Format, MathWorks): o cabeçalho de 128 bytes e, por variável, um elemento miMATRIX com os subelementos
(as marcas, as dimensões, o nome e os dados), cada um alinhado em 8 bytes; um dado de até 4 bytes vai no formato curto."""
import re
import struct
import time

import numpy as np

MAX_NOME = 63                                            # o namelengthmax do MATLAB
RESERVADAS = {"break", "case", "catch", "classdef", "continue", "else", "elseif", "end", "for", "function", "global", "if",
              "otherwise", "parfor", "persistent", "return", "spmd", "switch", "try", "while"}
miINT8, miINT32, miUINT32, miDOUBLE, miMATRIX, miUINT16 = 1, 5, 6, 9, 14, 4
mxSTRUCT, mxCHAR, mxDOUBLE = 2, 4, 6


class ErroMat(ValueError):
    pass


def nome_valido(texto, prefixo="x"):
    """Um nome que o MATLAB aceita (letra no começo, depois letras, algarismos e _, até 63) a partir de qualquer texto:
    "v(R1)" → "v_R1", "2a" → "x2a", "end" → "end_"."""
    n = re.sub(r"[^A-Za-z0-9_]+", "_", str(texto)).strip("_")
    if not n or not n[0].isalpha():
        n = prefixo + ("_" if n and not n[0].isdigit() else "") + n
    if n in RESERVADAS:
        n += "_"
    return n[:MAX_NOME]


def nomes_validos(textos, usados=()):
    """{texto: nome válido}, sem dois iguais (nem iguais aos `usados`): o repetido ganha _2, _3…"""
    ja, out = set(usados), {}
    for tx in textos:
        base, n, k = nome_valido(tx), None, 1
        while n is None or n in ja:
            suf = "" if k == 1 else f"_{k}"
            n, k = base[:MAX_NOME - len(suf)] + suf, k + 1
        ja.add(n)
        out[tx] = n
    return out


def _elem(tipo, dados):
    """Um elemento: a etiqueta (tipo e tamanho) e os dados, completados até 8 bytes; até 4 bytes, o formato curto."""
    n = len(dados)
    if 0 < n <= 4:
        return struct.pack("<HH", tipo, n) + dados.ljust(4, b"\0")
    return struct.pack("<II", tipo, n) + dados + b"\0" * (-n % 8)


def _matriz(nome, valor):
    """O elemento miMATRIX de um valor (ver o cabeçalho do módulo)."""
    nome_b = nome.encode("ascii")
    if isinstance(valor, dict):
        campos = list(valor)
        for c in campos:
            if nome_valido(c) != c:
                raise ErroMat(f"not a valid MATLAB field name: {c!r}")
        larg = max([len(c) for c in campos] + [1]) + 1   # cada nome num espaço fixo, com o zero no fim
        corpo = (_elem(miUINT32, struct.pack("<II", mxSTRUCT, 0)) + _elem(miINT32, struct.pack("<ii", 1, 1)) + _elem(miINT8, nome_b)
                 + _elem(miINT32, struct.pack("<i", larg)) + _elem(miINT8, b"".join(c.encode("ascii").ljust(larg, b"\0") for c in campos))
                 + b"".join(_matriz("", valor[c]) for c in campos))
    elif isinstance(valor, str):
        u = valor.encode("utf-16-le")                    # (fora do plano básico, o par substituto: como o MATLAB guarda)
        corpo = (_elem(miUINT32, struct.pack("<II", mxCHAR, 0)) + _elem(miINT32, struct.pack("<ii", 1 if u else 0, len(u) // 2))
                 + _elem(miINT8, nome_b) + _elem(miUINT16, u))
    else:
        try:
            a = np.asarray(valor, dtype=np.float64)
        except (TypeError, ValueError) as e:
            raise ErroMat(f"cannot write a {type(valor).__name__} to a .mat file") from e
        if a.ndim > 2:
            raise ErroMat("only arrays of up to 2 dimensions")
        a = a.reshape(1, 1) if a.ndim == 0 else a.reshape(-1, 1) if a.ndim == 1 else a
        corpo = (_elem(miUINT32, struct.pack("<II", mxDOUBLE, 0)) + _elem(miINT32, struct.pack("<ii", *a.shape)) + _elem(miINT8, nome_b)
                 + _elem(miDOUBLE, a.astype("<f8").tobytes(order="F")))    # por colunas, como o MATLAB
    if len(corpo) >= 1 << 32:
        raise ErroMat("variable too large for the v5 format (4 GB)")
    return struct.pack("<II", miMATRIX, len(corpo)) + corpo


def conteudo(variaveis, descricao="MaiSim"):
    """Os bytes do .mat v5 com as variáveis ({nome: valor}), na ordem do dict."""
    for n in variaveis:
        if nome_valido(n) != n:
            raise ErroMat(f"not a valid MATLAB variable name: {n!r}")
    texto = f"MATLAB 5.0 MAT-file, Platform: {descricao}, Created on: {time.strftime('%a %b %d %H:%M:%S %Y')}"
    cab = texto.encode("ascii", "replace")[:116].ljust(116, b" ") + b" " * 8 + struct.pack("<H", 0x0100) + b"IM"
    return cab + b"".join(_matriz(n, v) for n, v in variaveis.items())


def grava(arq, variaveis, descricao="MaiSim"):
    with open(arq, "wb") as f:
        f.write(conteudo(variaveis, descricao))
