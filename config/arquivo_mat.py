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

le(arq) lê um .mat v5 ou v7 (o v7 é o v5 com cada variável comprimida pelo zlib; os dois jeitos de ordenar os bytes) e
devolve {nome: valor}: uma matriz numérica → array do numpy com a forma do MATLAB (um vetor: N×1 ou 1×N) e o tipo dela
(double, single, inteiros; lógica → bool; complexa → complex); um texto → str; um struct 1×1 → dict; uma matriz de structs
ou um cell → lista; o que não dá para ler (objetos como timeseries, tabelas, funções, matrizes esparsas) → NaoLido. Um
arquivo v7.3 (HDF5), um que não é .mat ou um estragado: ErroMat com o código (ver a classe).

O formato (MAT-File Format, MathWorks): o cabeçalho de 128 bytes e, por variável, um elemento miMATRIX com os subelementos
(as marcas, as dimensões, o nome e os dados), cada um alinhado em 8 bytes; um dado de até 4 bytes vai no formato curto."""
import re
import struct
import time
import zlib

import numpy as np

MAX_NOME = 63                                            # o namelengthmax do MATLAB
RESERVADAS = {"break", "case", "catch", "classdef", "continue", "else", "elseif", "end", "for", "function", "global", "if",
              "otherwise", "parfor", "persistent", "return", "spmd", "switch", "try", "while"}
miINT8, miINT32, miUINT32, miDOUBLE, miMATRIX, miUINT16 = 1, 5, 6, 9, 14, 4
mxSTRUCT, mxCHAR, mxDOUBLE = 2, 4, 6


class ErroMat(ValueError):
    """codigo: "v73" (o arquivo é do formato 7.3, HDF5), "nao_mat" (não é um .mat v5/v7), "corrompido", "grande"; os de
    gravar, "gravar". Quem mostra na tela traduz pelo código; a mensagem (em inglês) é a do modo script."""

    def __init__(self, mensagem, codigo="gravar"):
        super().__init__(mensagem)
        self.codigo = codigo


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


# ---- ler
MAX_LIDO = 2 << 30                                       # bytes depois de descomprimir, somando as variáveis
MAX_NIVEL = 32                                           # structs dentro de structs
miCOMPRESSED = 15
TIPOS = {1: "i1", 2: "u1", 3: "i2", 4: "u2", 5: "i4", 6: "u4", 7: "f4", 9: "f8", 12: "i8", 13: "u8"}
CLASSES = {6: "f8", 7: "f4", 8: "i1", 9: "u1", 10: "i2", 11: "u2", 12: "i4", 13: "u4", 14: "i8", 15: "u8"}
NOMES_CLASSE = {3: "object", 5: "sparse", 16: "function_handle", 17: "opaque"}
HDF5 = b"\x89HDF\r\n\x1a\n"


class NaoLido:
    """Uma variável que este leitor não lê (um objeto do MATLAB, uma função, uma matriz esparsa): classe diz o quê."""

    def __init__(self, classe):
        self.classe = classe

    def __repr__(self):
        return f"<NaoLido {self.classe}>"


def _corrompido(o_que="unexpected end of data"):
    return ErroMat(f"damaged .mat file ({o_que})", "corrompido")


class _Desconhecido(Exception):
    """Os valores de UMA variável num tipo que este leitor não conhece: ela vira NaoLido e o resto do arquivo é lido."""

    def __init__(self, tipo):
        super().__init__(tipo)
        self.tipo = tipo


TEXTOS = {16: "utf-8", 17: "utf-16", 18: "utf-32"}           # miUTF8, miUTF16, miUTF32 (os dois últimos na ordem do arquivo)


class _Leitor:
    def __init__(self, b, e, gasto):
        self.b, self.e, self.i, self.gasto = b, e, 0, gasto   # gasto: [bytes descomprimidos até aqui] (de todos os leitores)

    def fim(self):
        return self.i >= len(self.b)

    def elem(self):
        """(tipo, dados) do próximo elemento; anda até o seguinte (alinhado em 8 bytes; o comprimido não tem enchimento)."""
        b, i = self.b, self.i
        if i + 8 > len(b):
            raise _corrompido()
        tipo, n = struct.unpack_from(self.e + "II", b, i)
        if tipo >> 16:                                       # o formato curto: o tipo e o tamanho nos mesmos 4 bytes
            n, tipo = tipo >> 16, tipo & 0xFFFF
            if n > 4:
                raise _corrompido("bad small element")
            self.i = i + 8
            return tipo, b[i + 4:i + 4 + n]
        fim = i + 8 + n
        if fim > len(b):
            raise _corrompido()
        self.i = fim if tipo == miCOMPRESSED else fim + (-n % 8)
        return tipo, b[i + 8:fim]

    def numeros(self, dtype=None, dados=False):
        """O próximo elemento como um vetor do numpy (do tipo em que foi guardado, ou convertido). dados: são os valores de
        uma variável (um tipo que este leitor não conhece só tira essa variável: _Desconhecido), não a estrutura do arquivo."""
        tipo, d = self.elem()
        if tipo not in TIPOS:
            raise _Desconhecido(tipo) if dados else _corrompido(f"data type {tipo}")
        dt = np.dtype(self.e + TIPOS[tipo])
        a = np.frombuffer(d, dt, count=len(d) // dt.itemsize)
        return a if dtype is None else a.astype(dtype, copy=False)

    def matriz(self, nivel=0):
        """(nome, valor) do conteúdo de um miMATRIX (este leitor está só sobre ele)."""
        if nivel > MAX_NIVEL:
            raise _corrompido("too many nested levels")
        if self.fim():                                       # a matriz vazia de um campo de struct: []
            return "", np.zeros((0, 0))
        marcas = self.numeros("u4")
        if len(marcas) < 1:
            raise _corrompido("array flags")
        classe, logica, complexa = int(marcas[0]) & 0xFF, bool(int(marcas[0]) & 0x0200), bool(int(marcas[0]) & 0x0800)
        if classe == 17:                                     # opaco (um objeto novo: timeseries, table, string…): sem dimensões
            _, nome = self.elem()
            return bytes(nome).decode("latin-1"), NaoLido("opaque")
        dims = [int(x) for x in self.numeros("i8")]
        _, nome = self.elem()
        nome = bytes(nome).decode("latin-1")
        if any(x < 0 for x in dims) or len(dims) < 2:
            raise _corrompido("dimensions")
        try:
            return nome, self._valor(classe, logica, complexa, dims, nivel)
        except _Desconhecido as x:                           # só esta variável (o elemento dela acaba aqui: o resto segue)
            return nome, NaoLido(f"data type {x.tipo}")

    def _valor(self, classe, logica, complexa, dims, nivel):
        n = int(np.prod(dims, dtype=object))
        if classe in CLASSES:
            a = self.numeros(dados=True)
            if complexa:
                a = a.astype("f8") + 1j * self.numeros("f8", dados=True)[:len(a)]
            if len(a) != n:
                raise _corrompido("array size")
            a = a.astype(bool) if logica else a.astype(CLASSES[classe] if not complexa else "c16", copy=False)
            return a.reshape(dims, order="F")
        if classe == mxCHAR:
            tipo, d = self.elem()
            if tipo in TEXTOS:                               # o texto codificado (o MATLAB grava assim o que sai do ASCII)
                cod = TEXTOS[tipo] + ("" if tipo == 16 else "-le" if self.e == "<" else "-be")
                texto = bytes(d).decode(cod, "replace")
                u = np.frombuffer(texto.encode("utf-16-le", "surrogatepass"), "<u2")   # as dimensões contam unidades UTF-16,
                if len(u) != n:                              # como o char do MATLAB (não bytes; fora do BMP, duas)
                    if dims[0] == 1 or len(texto) == n:      # uma linha (ou contada em caracteres): o texto como veio
                        u = None
                    else:
                        raise _corrompido("char size")
                if u is None:
                    if dims[0] == 1:
                        return texto
                    u = np.array([ord(c) for c in texto], "<u4")
            elif tipo in TIPOS:                              # os códigos como números (uint16, o comum; uint8, o ASCII)
                dt = np.dtype(self.e + TIPOS[tipo])
                u = np.frombuffer(d, dt, count=len(d) // dt.itemsize).astype("<u2" if dt.itemsize <= 2 else "<u4")
                if len(u) != n:
                    raise _corrompido("char size")
            else:
                raise _Desconhecido(tipo)
            cod = "utf-16-le" if u.dtype.itemsize == 2 else "utf-32-le"
            linhas = [u.reshape(dims[0], -1, order="F")[k].tobytes().decode(cod, "replace") for k in range(dims[0])] if n else [""]
            return linhas[0] if len(linhas) == 1 else linhas
        if classe in (mxSTRUCT, 3):
            if classe == 3:                                  # objeto antigo: o nome da classe e depois como um struct
                self.elem()
            larg = self.numeros("i8")
            _, ns = self.elem()
            larg = int(larg[0]) if len(larg) else 0
            if larg <= 0 and len(ns):
                raise _corrompido("field names")
            campos = [bytes(ns[k:k + larg]).split(b"\0")[0].decode("latin-1") for k in range(0, len(ns), larg)] if larg > 0 else []
            if n * max(1, len(campos)) > len(self.b):        # cada campo ocupa pelo menos 8 bytes
                raise _corrompido("struct size")
            itens = [{c: self.sub(nivel) for c in campos} for _ in range(n)]
            return itens[0] if dims == [1, 1] else itens
        if classe == 1:                                      # cell
            if n > len(self.b):
                raise _corrompido("cell size")
            return [self.sub(nivel) for _ in range(n)]
        return NaoLido(NOMES_CLASSE.get(classe, f"class {classe}"))

    def sub(self, nivel):
        tipo, d = self.elem()
        if tipo != miMATRIX:
            raise _corrompido("array expected")
        return _Leitor(d, self.e, self.gasto).matriz(nivel + 1)[1]


def le_bytes(b, max_lido=MAX_LIDO):
    """{nome: valor} dos bytes de um .mat v5/v7 (ver o cabeçalho do módulo)."""
    b = memoryview(bytes(b) if not isinstance(b, (bytes, memoryview)) else b)
    cab = bytes(b[:128])
    if cab.startswith(b"MATLAB 7.3 MAT-file") or cab.startswith(HDF5) or bytes(b[512:520]) == HDF5:
        raise ErroMat("this is a MATLAB 7.3 (HDF5) file, which is not read yet: in MATLAB, save it again with "
                      "save('file.mat', 'variables', '-v7')", "v73")
    if len(cab) < 128 or cab[126:128] not in (b"IM", b"MI") or not cab.startswith(b"MATLAB 5.0 MAT-file"):
        raise ErroMat("not a MATLAB .mat file (v5 or v7)", "nao_mat")
    e = "<" if cab[126:128] == b"IM" else ">"
    gasto, V = [0], {}
    L = _Leitor(b[128:], e, gasto)
    try:
        while not L.fim():
            tipo, d = L.elem()
            if tipo == miCOMPRESSED:
                z = zlib.decompressobj()
                d = z.decompress(d, max_lido - gasto[0] + 1)
                gasto[0] += len(d)
                if gasto[0] > max_lido or z.unconsumed_tail:
                    raise ErroMat("the .mat file is too large to read", "grande")
                tipo, d = _Leitor(memoryview(d), e, gasto).elem()
            if tipo != miMATRIX:                             # (o que não é variável: pula)
                continue
            nome, v = _Leitor(d, e, gasto).matriz()
            if nome:                                         # (sem nome: os dados internos dos objetos)
                V[nome] = v
    except ErroMat:
        raise
    except (struct.error, zlib.error, ValueError, IndexError, OverflowError, MemoryError, RecursionError, UnicodeError) as x:
        raise _corrompido(type(x).__name__) from x
    return V


def le(arq, max_lido=MAX_LIDO):
    with open(arq, "rb") as f:
        return le_bytes(f.read(), max_lido)
