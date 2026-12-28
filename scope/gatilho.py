"""O gatilho do Scope, como num osciloscópio de bancada: acha os disparos de uma fonte e corta as varreduras em volta deles.

A conta fica no servidor, que vê todas as amostras (a da rodada ao vivo e a de uma gravação), e o navegador recebe só as
varreduras prontas, num número fixo de pontos: a mesma conta serve depois à bancada (rodada sem fim), onde a página não
recebe mais todas as amostras (PLANO_CONTROLES_AO_VIVO.md, §9, "O gatilho").

- Disparo: a fonte cruza o nível na borda pedida. A histerese arma o gatilho só depois de a fonte passar do outro lado do
  nível por essa margem (na subida, abaixo de nível − histerese), para a ondulação de um PWM não disparar várias vezes.
  O instante é o do cruzamento do nível, interpolado entre as duas amostras (sem o tremor de meia amostra).
- Mudança: a borda sem nível. A fonte sai do valor em que estava parada, ou da faixa em que se repetia (a ondulação, um PWM),
  para cima ou para baixo. A classe Mudanca aprende onde ela está enquanto as amostras passam, e é a mesma numa gravação (tudo
  de uma vez) e no Run (aos blocos, na vigia).
- Rearme: depois de um disparo, o próximo só vale passado o fim da varredura (o pós-disparo) e o holdoff, como num
  osciloscópio: com a janela de 2 períodos e 10 % de pré-disparo, dispara um período sim, outro não.
- Varredura: de −pré a +pós em volta do disparo, num número fixo de pontos. Com mais amostras do que pontos, cada ponto
  vira o mínimo e o máximo das amostras dele (a envoltória: o pico de um pulso estreito não some); com menos, a
  interpolação linear (sinal digital: o valor mantido até a amostra seguinte, sem rampa inventada).
- Modos: Auto desenha sem disparo quando a fonte fica parada (ao vivo: sem disparo por mais de duas janelas);
  Normal só com disparo; Único, a partir de um instante (o do clique), o primeiro disparo, e congela.

Só numpy: tudo por vetores, menos o rearme (um laço por disparo aceito, com busca binária)."""
import itertools
import math
import time

import numpy as np

BORDAS = ("subida", "descida", "qualquer", "mudanca")
MODOS = ("auto", "normal", "unico")
N_MAX = 20                  # varreduras sobrepostas (a persistência)
CANAIS_MAX = 12             # sinais por pedido
PONTOS_MIN, PONTOS_MAX = 50, 4000
# o maior pedido: 4000 pontos (8000 na envoltória: o mínimo e o máximo de cada um) × (20 varreduras × 12 canais + 1) ≈ 1,9 milhão de float32, ~8 MB


def disparos(t, x, nivel, borda="subida", hist=0.0):
    """Os instantes (s, em ordem) em que x cruza o nível na borda pedida, com a histerese (≥ 0, nas unidades de x).
    Amostra NaN não arma nem dispara."""
    t = np.asarray(t, dtype=float)
    x = np.asarray(x, dtype=float)
    h = max(0.0, float(hist))
    saida = []
    for b in bordas(borda):
        y = (x - nivel) if b == "subida" else (nivel - x)          # a descida é a subida de −x
        rot = np.zeros(y.size, dtype=np.int8)
        with np.errstate(invalid="ignore"):
            rot[y >= 0] = 1                                         # do lado de cá do nível: dispara se estava armado
            rot[(y < 0) & (y <= -h)] = -1                           # do outro lado, além da histerese: arma
        idx = np.flatnonzero(rot)
        if idx.size < 2:
            continue
        r = rot[idx]
        i = idx[1:][(r[:-1] == -1) & (r[1:] == 1)]                  # a 1ª amostra que cruza depois de armado
        if not i.size:
            continue
        y0, y1 = y[i - 1], y[i]
        ok = np.isfinite(y0) & (y0 < 0) & (y1 > y0)
        fr = np.where(ok, -np.where(ok, y0, 0) / np.where(ok, y1 - y0, 1), 1.0)   # a fração entre as amostras i−1 e i
        saida.append(t[i - 1] + fr * (t[i] - t[i - 1]))
    if not saida:
        return np.zeros(0)
    return np.sort(np.concatenate(saida))


def rearma(T, espaco):
    """Os disparos aceitos: depois de um, o próximo só a partir de espaco (s) depois dele."""
    T = np.asarray(T, dtype=float)
    if espaco <= 0 or T.size < 2:
        return T
    aceitos, k = [], 0
    while k < T.size:
        aceitos.append(k)
        k = int(np.searchsorted(T, T[k] + espaco, side="left"))
        if k <= aceitos[-1]:
            k = aceitos[-1] + 1
    return T[aceitos]


def bordas(borda):
    return ("subida", "descida") if borda == "qualquer" else (borda,)


def rola(a, w, f):
    """O mínimo (f = np.fmin) ou o máximo (np.fmax) de cada w valores seguidos de a: [f(a[0:w]), f(a[1:w+1]), …]."""
    if w <= 1 or a.size < w:
        return a.copy() if w <= 1 else a[:0]
    m = -(-a.size // w) * w
    b = np.concatenate([a, np.full(m - a.size, np.nan)]).reshape(-1, w)
    ida, volta = f.accumulate(b, axis=1).ravel(), f.accumulate(b[:, ::-1], axis=1)[:, ::-1].ravel()
    return f(volta[:a.size - w + 1], ida[w - 1:a.size])


class Mudanca:
    """A borda Mudança, com as amostras em blocos de qualquer tamanho: a fonte faz algo mais brusco do que vinha fazendo. Em pedaços
    de 1/8 da janela do gatilho (q amostras), olha os últimos trechos seguidos (NIVEIS) e quanto o mínimo e o máximo de um diferem
    dos do outro (dif). A fonte está estável se dif é até metade da faixa deles, ou se a faixa é até 5 % do maior valor que ela
    já teve (parada, no fim de uma acomodação, ou andando bem devagar).
    A referência é a faixa mais a folga: 0,1 % do valor e 0,02 % do maior que a fonte já teve; um quarto da faixa (até 0,6 dela com menos
    de 1000 amostras); e a dif vezes ANDA, o que a fonte ainda pode andar até cada pedaço à frente. É por isso que uma onda mais lenta que
    a janela não dispara, nem a de crista achatada (a rede, a referência com 3ª harmônica): além do trecho visto, ela anda como uma
    potência da distância, e a folga cresce junto. No sentido contrário ao de quem só vinha subindo (ou descendo) cada vez mais devagar,
    não cresce: a volta de uma crista passa antes pelo que já se viu, e o botão com RC solto no fim da carga é uma mudança. (Quem desce no
    mesmo passo é o capacitor de um retificador, e a recarga dele não é.) Se a fonte está parada ou se repete, a dif é quase zero, e a
    folga não cresce. Valem juntas todas as referências que ainda valem: elas andam com a fonte, e acabam se ela não se mostra estável de
    novo. A mudança é a 1ª amostra além dela; depois, aprende de novo, dali.
    n: as amostras da janela; escala: o maior |valor| que a fonte já teve, se não vem nas amostras."""
    VALE = 6                                                  # pedaços: o mais que uma referência vale
    # (pedaços por trecho, pedaços no total, o menos que a dif conta, por quantos pedaços vale): do período de até 1/8 de janela
    # ao de uma janela inteira. ANDA: a potência 6, do meio do que foi visto (o topo da crista) até d pedaços à frente
    NIVEIS = ((1, 8, 3.5, 3), (2, 16, 3.5, 6), (4, 16, 4.0, 6), (8, 32, 4.0, 6))
    ANDA = {n: np.array([[max(n[2], 2 * ((1 + 2 * d / n[1]) ** 6 - 1))] for d in range(1, n[3] + 1)]) for n in NIVEIS}

    def __init__(self, n, escala=0.0):
        self.q = max(16, int(n) // 8)
        self.escala, self.fim, self.dt = float(escala or 0.0), None, 0.0
        self.faixas = []                                      # a referência de que cada mudança do último le() saiu
        self.zera()

    def zera(self):
        self.lo = self.hi = np.zeros(0)                       # o mínimo e o máximo de cada pedaço desde a última mudança
        self.t, self.x = np.zeros(0), np.zeros(0)             # o pedaço que ainda não encheu
        self.abaixo, self.acima = np.full((2, self.VALE), np.nan)   # a referência deste pedaço e dos seguintes, pelo que já se viu

    @property
    def armada(self):
        """Há de onde mudar? (não: a fonte ainda se acomoda, ou nunca para)"""
        return bool(np.isfinite(self.abaixo[0]))

    def le(self, t, x):
        """Mais amostras (os vetores t e x, em ordem). Os instantes das mudanças achadas nelas, com o cruzamento interpolado."""
        t, x = np.asarray(t, dtype=float), np.asarray(x, dtype=float)
        x = np.where(np.isfinite(x), x, np.nan)
        if self.fim is not None and t.size and t[0] <= self.fim[0]:   # já lidas (na tela do Run, e as mesmas nas avulsas da vigia): o tempo não volta
            k = int(np.searchsorted(t, self.fim[0], side="right"))
            t, x = t[k:], x[k:]
        self.faixas = []
        achados, i, passo = [], 0, max(65536, 64 * self.q)       # (o trecho de cada conta: curto depois de uma mudança, e dobra)
        self.dt = self.dt or passo_tipico(t)
        antes = t[:1] if self.fim is None else [self.fim[0]]
        cortes = [int(k) for k in np.flatnonzero(np.diff(np.concatenate([antes, t])) > 3 * self.dt)] if self.dt else []
        cortes.append(t.size)                                 # um buraco (de um quadro do Run a outro): segue se ela continua ali
        while i < t.size:
            while cortes[0] < i:
                cortes.pop(0)
            if cortes[0] == i:
                cortes.pop(0)
                self.t, self.x = self.t[:0], self.x[:0]
                if not self.abaixo[0] <= x[i] <= self.acima[0]:
                    self.zera()
            j = min(t.size, i + passo, cortes[0])
            passo = min(2 * passo, max(65536, 64 * self.q))
            k = self._trecho(t[i:j], x[i:j])
            if k is None:
                i = j
                self.fim = (float(t[i - 1]), float(x[i - 1]))
                continue
            i += k                                            # a amostra i saiu: o instante, pelo limite que ela passou
            if i:
                self.fim = (float(t[i - 1]), float(x[i - 1]))
            abaixo, acima, T = float(self.abaixo[0]), float(self.acima[0]), float(t[i])
            if self.fim is not None:
                (ta, ya), nivel = self.fim, acima if x[i] > acima else abaixo
                if ya == ya and x[i] != ya:
                    T = ta + min(1.0, max(0.0, (nivel - ya) / (x[i] - ya))) * (T - ta)
            achados.append(T)
            self.faixas.append((abaixo, acima))
            self.zera()
            passo = 32 * self.q
        return achados

    def _trecho(self, t, x):
        """Um trecho sem buraco: a posição (nele) da 1ª amostra que sai da referência, ou None, e o que se aprendeu até ali."""
        q, resto = self.q, self.x.size
        tt, xx = np.concatenate([self.t, t]), np.concatenate([self.x, x])
        N = xx.size // q
        cheios = xx[:N * q].reshape(N, q)
        velhos = self.lo.size
        lo, hi = np.concatenate([self.lo, np.fmin.reduce(cheios, axis=1)]), np.concatenate([self.hi, np.fmax.reduce(cheios, axis=1)])
        esc = np.fmax(self.escala, np.fmax.accumulate(np.fmax(np.abs(lo[velhos:]), np.abs(hi[velhos:])))) if N else np.zeros(0)
        # a referência de cada pedaço novo, do que ainda não encheu e dos seguintes: a mais justa de todas as que valem ali
        ra, rc = np.full(N + self.VALE, np.nan), np.full(N + self.VALE, np.nan)
        ra[:self.VALE], rc[:self.VALE] = self.abaixo, self.acima
        for anda, menos, a, c, dif, sobe, desce in self._refs(lo, hi, np.concatenate([np.full(velhos, self.escala), esc]), velhos) if N else ():
            for d, (ya, yc) in enumerate(zip(a - np.where(sobe, menos, anda) * dif, c + np.where(desce, menos, anda) * dif), 1):
                ra[d:N + d], rc[d:N + d] = np.fmax(ra[d:N + d], ya), np.fmin(rc[d:N + d], yc)
        pmin, pmax = np.append(lo[velhos:], np.nan), np.append(hi[velhos:], np.nan)
        if xx.size > N * q:
            pmin[N], pmax[N] = np.fmin.reduce(xx[N * q:]), np.fmax.reduce(xx[N * q:])
        k = np.flatnonzero((pmin < ra[:N + 1]) | (pmax > rc[:N + 1]))
        if k.size:
            k = int(k[0])
            p = xx[k * q:(k + 1) * q]
            f = k * q + int(np.flatnonzero((p < ra[k]) | (p > rc[k]))[0])
            self.abaixo[0], self.acima[0] = ra[k], rc[k]
            m = np.fmax.reduce(np.abs(xx[:f + 1]))
            self.escala = float(np.fmax(self.escala, m))
            return f - resto
        self.lo, self.hi = lo[-32:], hi[-32:]
        self.t, self.x = tt[N * q:], xx[N * q:]
        if N:
            self.escala = float(esc[-1])
        self.abaixo, self.acima = ra[N:], rc[N:]
        return None

    def _refs(self, lo, hi, esc, velhos):
        """[(ANDA, o menos dela, abaixo, acima, dif, só subia e parava, só descia e parava)] de cada nível, para cada pedaço novo (dos velhos em diante);
        NaN: a fonte não está estável."""
        sai = []
        for nivel in self.NIVEIS:
            w, total = nivel[:2]
            if lo.size < total:
                break
            # o mínimo e o máximo dos trechos em todas as posições (só nas de w em w, uma crista simétrica esconderia a dif)
            m, M, j = rola(lo, w, np.fmin), rola(hi, w, np.fmax), total - w + 1
            a, b, e = rola(m, j, np.minimum), rola(M, j, np.maximum), esc[total - 1:]
            ma, Mb = rola(m, j, np.maximum), rola(M, j, np.minimum)
            dif = np.maximum(ma - a, b - Mb)
            m0, m1, M0, M1, g = m[:a.size], m[j - 1:], M[:a.size], M[j - 1:], 0.02 * dif   # o 1º trecho e o último: só subia? só descia?
            h, s = (j - 1) // 2, m + M                        # e parando: no fim anda até 0,7 do que andava no começo
            para = np.abs(s[j - 1:] - s[j - 1 - h:s.size - h]) <= 0.7 * np.abs(s[h:h + a.size] - s[:a.size])
            sobe = para & (m0 <= a + g) & (m1 >= ma - g) & (M0 <= Mb + g) & (M1 >= b - g)
            desce = para & (m0 >= ma - g) & (m1 <= a + g) & (M0 >= b - g) & (M1 <= Mb + g)
            f = 1e-3 * np.fmax(np.abs(a), np.abs(b)) + 2e-4 * e + 1e-12
            # (com poucas amostras, a faixa de um ruído ainda não apareceu inteira)
            sobra = f + (0.25 + 0.35 * max(0.0, 1 - total * self.q / 1000)) * (b - a)
            dif[~((dif <= 0.5 * (b - a) + f / 2) | (b - a <= 0.05 * e))] = np.nan
            vazio = np.full(max(0, total - 1 - velhos), np.nan)
            corta = max(0, velhos - total + 1)
            sai.append((self.ANDA[nivel], nivel[2], *(np.concatenate([vazio, y[corta:]]) for y in (a - sobra, b + sobra, dif, sobe, desce))))
        return sai


def volta_sempre(x, i, a, b, janela=0, forma=0):
    """x sai de entre a e b na amostra i: ele volta sempre ali? Outras duas vezes ou mais, e de saída, por pelo menos 1/5 do tempo
    em que ficou até i. Com a janela (amostras): só se ficou menos que ela, e basta uma volta pelo mesmo tempo, com 2 % de folga
    (quem aperta um botão não repete tão certo). Com a forma (amostras): só contam as vezes em que ele saiu igual a agora."""
    d = np.concatenate([[False], (x >= a) & (x <= b) | np.isnan(x)])
    troca = np.flatnonzero(np.diff(d))                        # entra, sai, entra, sai… (a última, se não acabou, não conta)
    sai = troca[1::2]
    ficou, k = sai - troca[::2][:sai.size], int(np.searchsorted(sai, i))
    if k >= sai.size or 0 < janela <= ficou[k]:
        return False
    outras = np.delete(ficou, k)
    if forma:
        de = np.delete(sai, k)
        perto = np.argsort(np.abs(de - i))[:16]               # (as mais perto bastam)
        L = min(forma, x.size - i)
        alto = 0.05 * float(np.fmax.reduce(np.abs(x[i:i + L] - (a + b) / 2)))
        igual = [L >= 8 and s + L <= x.size and np.mean(np.abs(x[s:s + L] - x[i:i + L]) <= alto) >= 0.9 for s in de[perto]]
        outras = outras[perto][np.array(igual, dtype=bool)]
    return bool(np.count_nonzero(outras >= 0.2 * ficou[k]) >= 2 or (janela > 0 and np.any(np.abs(outras - ficou[k]) <= 0.02 * ficou[k] + 1)))


def mudancas(t, x, janela, escala=0.0, inicio=True, acabou=True):
    """(os instantes de todas as mudanças de x, em ordem; ela está estável no fim?). inicio: t começa com a rodada; acabou: não
    vem mais nada depois."""
    t, x = np.asarray(t, dtype=float), np.asarray(x, dtype=float)
    dt = passo_tipico(t)
    if not dt or t.size < 64:
        return np.zeros(0), False
    d = np.diff(t)
    longo = d > 3 * dt                                        # o passo variável de um script: vários longos seguidos não são buracos
    if max(np.count_nonzero(longo), np.count_nonzero(d < dt / 3)) > 0.01 * t.size or np.count_nonzero(longo[1:] & longo[:-1]) > 8:
        dt = max(min(dt, float(np.percentile(d[d > 0], 10)), janela / 1000), float(t[-1] - t[0]) / 2_000_000)
        u = t[0] + dt * np.arange(int((t[-1] - t[0]) / dt) + 1)
        k = np.rint((t - t[0]) / dt).astype(np.int64)
        ini = np.flatnonzero(np.concatenate([[True], np.diff(k) > 0]))
        varias = np.flatnonzero(np.diff(np.append(ini, t.size)) > 1)   # mais de uma amostra num ponto da grade: fica a mais longe do anterior
        lo, hi, k, y = np.fmin.reduceat(x, ini)[varias], np.fmax.reduceat(x, ini)[varias], k[ini][varias], np.interp(u, t, x)   # (um pulso curto não some)
        lo, hi, k = lo[k < u.size], hi[k < u.size], k[k < u.size]
        de = y[np.maximum(k - 1, 0)]
        y[k] = np.where(hi - de >= de - lo, hi, lo)
        t, x = u, y
    N = t.size
    n = pedida = int(max(64, round(janela / dt), N // 8000))
    if acabou:                                                # (numa gravação curta, menos que a janela; ao vivo, espera por ela)
        n = max(64, min(N // 4, n))
    m = Mudanca(n, escala)
    m.dt = dt
    T, faixas, i0 = [], [], 0
    if inicio:                                                # uma mudança antes de haver uma janela inteira (a carga que entra no
        k = 2 * m.q                                           # começo da gravação): um quarto dela, parada, já serve,
        a, b = float(np.fmin.reduce(x[:k])), float(np.fmax.reduce(x[:k]))
        f = 1e-3 * max(abs(a), abs(b)) + 2e-4 * escala + 1e-12
        if b - a <= f / 16:                                   # se a fonte não volta sempre ali (o 1º "desligado" de um PWM)
            fora = np.flatnonzero((x[:8 * m.q + 1] < a - f) | (x[:8 * m.q + 1] > b + f))
            if fora.size and (acabou or N >= 9 * n) and not volta_sempre(x[:9 * n], int(fora[0]), a - f, b + f):
                m.abaixo[0], m.acima[0], i0 = a - f, b + f, int(fora[0]) - 1
    if i0:
        T, faixas = m.le(t[i0:i0 + 2], x[i0:i0 + 2]), m.faixas
        i0 += 2
    T = np.array(T + m.le(t[i0:], x[i0:]), dtype=float)
    faixas = faixas + m.faixas
    if n < pedida and T.size:                                 # a janela não coube quatro vezes: os pulsos que se repetem, com menos
        # de uma janela entre eles, não são mudanças
        fica = []
        for i, (a, b) in zip(np.searchsorted(t, T), faixas):
            y = x[max(0, int(i) - m.q):int(i)]                # e o fim da cauda de um pulso que decai, se ele sai igual às outras vezes
            c, d = (float(np.fmin.reduce(y)), float(np.fmax.reduce(y))) if y.size else (np.nan, np.nan)
            f = 1e-3 * max(abs(c), abs(d)) + 0.25 * (d - c) + 1e-12
            fica.append(not (volta_sempre(x, int(i), a, b, pedida) or volta_sempre(x, int(i), c - f, d + f, pedida, 2 * m.q)))
        T = T[fica]
    return T, m.armada


def junta_bordas(achados):
    """[(borda, disparos dela)] → (todos os disparos em ordem, quais são de subida)."""
    T = np.concatenate([a for _, a in achados])
    k = np.argsort(T, kind="stable")
    return T[k], np.concatenate([np.full(a.size, b == "subida") for b, a in achados])[k]


def repete(a, x, janela, viu):
    """Os disparos seguintes x (da mesma borda, em ordem) dizem que o sinal se repete, e não que o botão repicou ou foi apertado de
    novo? O maior intervalo dele (s), ou 0: não se repete. None: até o instante viu ainda não dá para saber. Olha sempre o mesmo
    trecho (pouco mais de uma janela), para a resposta não depender do tamanho dos blocos."""
    perto = x[x <= a + 1.05 * janela][:2]
    fim = a + max(1.05 * janela, 2.25 * (perto[-1] - a) if perto.size else 0.0)   # cabem dois períodos, com um pulso ou dois em cada
    if viu < fim:
        return None
    d = np.diff(np.concatenate([[a], x[x <= fim]]))
    if not d.size:
        return 0.0
    c, folga = d[:64], 0.25 if d.size >= 4 else 0.06     # (com três disparos só, quem aperta no mesmo ritmo erra mais do que isso)
    for m in range(1, min(12, c.size // 2) + 1):         # m pulsos por período: os intervalos voltam, todos, de m em m
        if np.all(np.abs(c[m:] - c[:-m]) <= folga * c[:-m]):
            return float(d.max())
    # sem período à vista (uma histerese, ruído): vários, e parecidos, o que os repiques de um botão e o aperto seguinte não são;
    # ou mais do que dois apertos que repicam (o SPWM de três níveis, uma rajada: muitos pulsos e uma pausa longa)
    return float(d.max()) if d.size >= 14 or (d.size >= 4 and np.median(d) >= 0.1 * d.max()) else 0.0


def escolhe(T, sobe, inteiro, antes, depois, viu, parou=False):
    """O disparo que vale, dos que vieram depois de armar (T, em ordem; sobe: a borda; inteiro: as amostras vão, sem buraco, do
    pré-disparo em diante), ou None: ainda espera. É o 1º, mesmo sem o pré-disparo inteiro: num Run lento, ou com a janela larga,
    juntá-lo leva segundos, e o aperto do botão se perdia com a tela dizendo "armado"; o que falta fica vazio. Só num sinal que se
    repete vale o seguinte da mesma borda com a janela cheia, que vem até um intervalo depois do pré-disparo do 1º. viu: até onde
    há amostras; parou: não vem mais nenhuma."""
    if not T.size:
        return None
    a = float(T[0])
    if not inteiro[0]:
        k = np.flatnonzero((sobe == sobe[0]) & (T > a))
        g = repete(a, T[k], antes + depois, math.inf if parou else viu)
        if g is None:
            return None
        if g:
            fim = a + antes + 1.25 * g
            c = k[inteiro[k] & (T[k] <= fim)]
            if c.size and (T[c[0]] + depois <= viu + 1e-15 or not parou):
                a = float(T[c[0]])
            elif not c.size and not parou and viu < fim:
                return None
    return a if a + depois <= viu + 1e-15 else None


def passo_tipico(t):
    """O intervalo de amostragem (mediana dos intervalos das últimas amostras; 0 com menos de duas)."""
    t = np.asarray(t, dtype=float)
    if t.size < 2:
        return 0.0
    d = np.diff(t[-4001:])
    d = d[np.isfinite(d) & (d > 0)]
    return float(np.median(d)) if d.size else 0.0


def sem_buraco(t, T, antes, depois):
    """Quais disparos têm as amostras de T − antes a T + depois sem buraco (entre dois quadros do Run não há amostra); a ponta
    da direita que ainda não chegou não conta como buraco."""
    if t.size < 2:
        return np.zeros(T.size, dtype=bool)
    dt = passo_tipico(t)
    c = np.flatnonzero(np.diff(t) > 3 * dt)
    k = np.searchsorted(t[c + 1], T, side="right")
    ini, fim = np.concatenate([t[:1], t[c + 1]])[k], np.concatenate([t[c], [np.inf]])[k]
    return (T - antes >= ini - 1e-3 * dt) & (T + depois <= fim + 1e-3 * dt)


def grade(antes, depois, pontos, dt):
    """O eixo das varreduras (s, relativo ao disparo) e se é a envoltória (mín e máx por ponto: x repetido)."""
    janela = antes + depois
    env = dt > 0 and janela / dt > 2 * pontos
    if env:
        borda = np.linspace(-antes, depois, pontos + 1)
        return np.repeat((borda[:-1] + borda[1:]) / 2, 2), True
    return np.linspace(-antes, depois, pontos), False


def corta(t, y, T, antes, depois, x, env, pontos):
    """A varredura de y em volta do disparo T, no eixo x (da grade()). Fora dos dados: NaN."""
    n = t.size
    i0 = max(0, int(np.searchsorted(t, T - antes, side="left")) - 1)
    i1 = min(n, int(np.searchsorted(t, T + depois, side="right")) + 1)
    ts, v = t[i0:i1] - T, np.asarray(y[i0:i1], dtype=float)
    out = np.full(x.size, np.nan)
    if ts.size == 0:
        return out
    if env:
        m = (ts >= -antes) & (ts <= depois) & np.isfinite(v)
        ts, v = ts[m], v[m]
        if not ts.size:
            return out
        b = np.clip(((ts + antes) / (antes + depois) * pontos).astype(np.int64), 0, pontos - 1)
        ini = np.flatnonzero(np.r_[True, np.diff(b) != 0])
        lo, hi = np.full(pontos, np.nan), np.full(pontos, np.nan)
        lo[b[ini]] = np.minimum.reduceat(v, ini)
        hi[b[ini]] = np.maximum.reduceat(v, ini)
        out[0::2], out[1::2] = lo, hi
        return out
    fin = v[np.isfinite(v)]
    if fin.size and np.all((fin == 0) | (fin == 1)):          # digital: o valor mantido até a amostra seguinte
        j = np.searchsorted(ts, x, side="right") - 1
        out = np.where(j >= 0, v[np.clip(j, 0, ts.size - 1)], np.nan)
    else:
        out = np.interp(x, ts, v, left=np.nan, right=np.nan)
    out[(x < ts[0]) | (x > ts[-1])] = np.nan                  # antes da 1ª amostra e depois da última: nada
    return out


def so_desde(T, t, desde):
    """Os disparos T a partir de desde (None: todos), com a folga do arredondamento: a página manda o instante com 12 casas."""
    return T if desde is None else T[T >= float(desde) - 1e-3 * passo_tipico(t)]


def calcula(t, fonte, canais, cfg, vivo=False, T_aceitos=None):
    """O pedido inteiro. t, fonte: vetores; canais: {nome: vetor} (do mesmo tamanho de t); cfg: nivel, borda, hist, janela,
    pre (0…1), holdoff, modo, n, k (índice do disparo mais novo à vista; negativo conta do fim), em (s: o disparo mais perto
    dele, no lugar do k), desde (Único e Normal: s), parou (Único: não vem mais amostra), pontos; na mudança, escala, inicio e acabou, como no mudancas(), e run (as amostras são a tela de um Run).
    vivo: a rodada em andamento (no Auto, a fonte parada há mais de duas janelas desenha sem disparo).
    T_aceitos: os disparos já aceitos (o cache do servidor), para não refazer a conta ao navegar.
    Devolve {estado, disparos, k, t, t_fim, x, env, y: {canal: [varreduras]}, T_aceitos} e, na mudança, fora (a 1ª que valeria,
    quando a janela não cabe depois dela e não vem mais nada) e medindo (ao vivo, a fonte ainda não está estável)."""
    t = np.asarray(t, dtype=float)
    janela = float(cfg["janela"])
    antes = janela * float(cfg["pre"])
    depois = janela - antes
    t_fim = float(t[-1]) if t.size else 0.0
    modo, muda, estavel, todas = cfg["modo"], cfg["borda"] == "mudanca", True, None
    if muda and (T_aceitos is None or modo == "unico"):
        todas, estavel = mudancas(t, fonte, janela, cfg.get("escala") or 0.0, cfg.get("inicio", True),
                                  cfg.get("acabou", True) and not cfg.get("run"))   # (no Run, a tela é curta porque é a tela: a janela não encolhe)
    if T_aceitos is None:
        T = todas if muda else disparos(t, fonte, float(cfg["nivel"]), cfg["borda"], float(cfg["hist"]))
        if modo == "normal":                                   # armado no instante "desde": os de antes são da vez passada
            T = so_desde(T, t, cfg.get("desde"))
            todas = T if muda else todas
        T = T[T + depois <= t_fim + 1e-15]                     # só a varredura que já chegou inteira
        T_aceitos = rearma(T, depois + float(cfg["holdoff"]))
    T = T_aceitos
    M = int(T.size)
    acabou = not vivo or bool(cfg.get("acabou"))
    fora = float(todas[0]) if muda and not M and todas is not None and todas.size and acabou else None   # uma mudança que há, sem a janela inteira depois dela
    estado, mostra, k = "disparo", np.zeros(0), None
    if modo == "unico" and cfg.get("desde") is not None:
        # armado no instante "desde": o rearme conta a partir dali, não dos disparos de antes do clique
        bruto, sobe = (todas, np.ones(todas.size, dtype=bool)) if muda else junta_bordas(
            [(b, disparos(t, fonte, float(cfg["nivel"]), b, float(cfg["hist"]))) for b in bordas(cfg["borda"])])
        novo = bruto >= float(cfg["desde"])
        bruto, sobe = bruto[novo], sobe[novo]
        # (a 1ª mudança é sempre a que vale: antes dela a fonte estava estável, e o que se repete depois é consequência dela)
        inteiro = np.ones(bruto.size, dtype=bool) if muda else sem_buraco(t, bruto, antes, depois)
        um = escolhe(bruto, sobe, inteiro, antes, depois, t_fim, bool(cfg.get("parou")))
        if um is not None:
            mostra = np.array([um])
            fora = None
        else:
            fora = float(bruto[0]) if muda and bruto.size and acabou else None
            estado = "armado" if estavel or bruto.size or acabou else "medindo"   # medindo: a fonte ainda não parou, não há de onde mudar
    elif M:
        if cfg.get("em") is not None:                          # o disparo mais perto de um instante (mudou o nível: fica ali)
            k = int(np.argmin(np.abs(T - float(cfg["em"]))))
        else:
            k = int(cfg.get("k", -1))
            k = min(M - 1, max(0, k + M if k < 0 else k))
        n = max(1, min(N_MAX, int(cfg["n"])))
        mostra = T[max(0, k - n + 1):k + 1]
        if vivo and modo == "auto" and (t_fim - depois) - mostra[-1] > 2 * (janela + float(cfg["holdoff"])):
            estado, mostra, k = "auto", np.array([t_fim - depois]), None
    elif modo == "normal":
        estado = "esperando" if estavel or cfg.get("acabou") or (todas is not None and todas.size) else "medindo"   # (a janela da última ainda chega)
    else:
        estado = "auto"
        if t.size and t_fim - t[0] >= 0:
            mostra = np.array([max(t[0] + antes, t_fim - depois)])
    pontos, dt = max(PONTOS_MIN, min(PONTOS_MAX, int(cfg["pontos"]))), passo_tipico(t)
    if dt > 0:                                                # o passo sai de uma subtração (…9,9999 µs): sem o arredondamento,
        dt = janela / max(1e-3, round(janela / dt, 3))        # duas varreduras iguais davam eixos de tamanhos diferentes
    if dt > 0 and pontos < janela / dt <= 2 * pontos:         # de 1 a 2 amostras por ponto: interpolar pularia amostras (um
        pontos = max(PONTOS_MIN, int(janela / dt + 1e-6) // 2 - 1)   # pulso de uma amostra sumiria); com menos pontos, a envoltória
    x, env = grade(antes, depois, pontos, dt)
    y = {c: [corta(t, v, Ti, antes, depois, x, env, pontos) for Ti in mostra] for c, v in canais.items()}
    return {"estado": estado, "disparos": M, "k": k, "t": [float(v) for v in mostra], "t_fim": t_fim, "x": x, "env": env,
            "y": y, "T_aceitos": T_aceitos, "fora": fora,
            "medindo": estado != "armado" and not (estado == "disparo" and modo == "unico") and muda and not estavel and not acabou}


# ---------------------------------------------------------------- a vigia (o Run)
# No Run com a janela curta a tela vem em quadros, e entre um e outro a rodada anda sem trazer as amostras: um disparo raro (o
# aperto de um botão) quase sempre caía ali, e o Único ficava armado para sempre. Enquanto alguém espera um disparo, o
# publicador olha todas as amostras por aqui e guarda as que ficam em volta dele.
VIGIA_AMOSTRAS = 200_000    # de uma captura (a janela do gatilho), por sinal
VIGIA_VALORES = 4_000_000   # e amostras × sinais (32 MB)
VIGIA_ESPERA = 0.25         # s de relógio entre duas capturas do mesmo pedido, no Normal
VIGIA_PEND = 2048           # amostras avulsas juntadas antes da conta


def enxuga(fila):
    """As capturas à espera do envio ({id, t, lote}), sem encher a memória: as N_MAX últimas de cada pedido, e 2 × VIGIA_VALORES
    no total. Saem as mais velhas de quem tem outra mais nova: a última de cada pedido fica (a do Único é a única dele)."""
    quantas, tam = {}, sum(np.size(v) for d in fila for v in d["lote"].values())
    for d in fila:
        quantas[d["id"]] = quantas.get(d["id"], 0) + 1
    fica = []
    for d in fila:
        if quantas[d["id"]] > N_MAX or (quantas[d["id"]] > 1 and tam > 2 * VIGIA_VALORES):
            quantas[d["id"]] -= 1
            tam -= sum(np.size(v) for v in d["lote"].values())
        else:
            fica.append(d)
    return fica


def vigia_cabe(janela, dt, sinais=1):
    """A janela do gatilho cabe numa captura da vigia?"""
    n = janela / dt + 4 if dt > 0 else math.inf
    return n <= VIGIA_AMOSTRAS and n * max(1, sinais) <= VIGIA_VALORES


class Vigia:
    """Acha os disparos de cada pedido em todas as amostras de uma rodada sem fim, que chegam em blocos ou uma a uma, e corta as
    amostras em volta deles. A mesma regra do disparos(): a histerese lembra, de um bloco para o outro, de que lado a fonte
    estava; e a Mudanca, onde ela estava estável. Guarda só o que uma captura ainda pode usar (o pré-disparo, ou desde o disparo que espera o fim da janela).
    Um pedido: {id, fonte, borda, nivel, hist, escala, antes, depois, medir, espaco, modo, desde} (escala: a da Mudanca; medir: até onde o Medir lê, em s do
    disparo; a captura vai até lá). tela: a duração da tela do Run (s): no Normal, com 6 disparos seguidos mais juntos que meia tela, todo
    quadro tem um inteiro, e a vigia larga o pedido (densos); não com a janela maior que a tela, que nenhum quadro tem."""

    def __init__(self, tela=0.0, dt=0.0):
        self.tela, self.passo = float(tela), float(dt)
        self.pedidos, self.blocos, self.pend, self.feitos = {}, [], [], set()   # feitos: os Únicos que já dispararam
        self.prontas, self.densos = [], []
        self.fim, self.dt = None, 0.0                                 # a última amostra e o passo entre as últimas

    @property
    def ativa(self):
        return bool(self.pedidos)

    @property
    def medindo(self):
        """Os pedidos da mudança que ainda não têm de onde mudar: a fonte se acomoda, ou não para. (Quem publica lê sem a trava.)"""
        return [i for i, p in list(self.pedidos.items()) if p["borda"] == "mudanca" and not (p["mud"] and p["mud"].armada)]

    def poe(self, lista, parado=None, tela=None):
        """Os pedidos de agora: entra o que é novo, sai o que não está na lista. parado: a última amostra ({canal: valor}), com a
        rodada pausada: quem arma e aperta o botão antes de continuar quer o disparo do 1º passo, mesmo sem o pré-disparo.
        tela: as amostras da tela do Run, de onde a mudança tira o valor em que a fonte está (senão, esperaria uma janela). O pedido
        chega até um envio depois do clique: uma mudança desse meio-tempo está nela, e vale."""
        novos = {str(c["id"]): c for c in lista}
        if parado and self.pedidos:            # outro pedido já vigiava: a última amostra é a que a vigia tem
            self.olha()
            parado = {k: float(v[-1]) for k, v in self.blocos[-1].items()} if self.blocos else parado
        for i in [i for i in self.pedidos if i not in novos]:
            del self.pedidos[i]
        self.feitos &= set(novos)              # o scope ainda o lista até a captura chegar lá: não arma de novo
        for i, c in novos.items():
            if i in self.feitos:
                continue
            if i in self.pedidos:
                self.pedidos[i]["medir"] = c.get("medir") or 0.0
            else:
                self.pedidos[i] = dict(c, id=i, lado={}, ant=None, cand=None, desde_t=None, brutos=[], mud=None, tela=None, horas=[], livre=0.0, T=np.zeros(0), sobe=np.zeros(0, dtype=bool))
                if c["borda"] == "mudanca" and self.passo > 0:
                    self.pedidos[i]["mud"] = m = Mudanca(round((c["antes"] + c["depois"]) / self.passo), c.get("escala"))
                    m.dt = self.passo
                    self._ja_visto(self.pedidos[i], tela)
        for p in list(self.pedidos.values()) if parado and "t" in parado else ():
            if p["fonte"] not in parado:
                continue
            agora = float(parado["t"])
            if not self.blocos:
                self.blocos, self.fim, self.dt = [{k: np.array([v], dtype=float) for k, v in parado.items()}], agora, self.passo
            if p["ant"] is None:                # (ainda não viu amostra nenhuma)
                self._procura(p, np.array([agora]), np.array([parado[p["fonte"]]], dtype=float))
                if p["desde"] is not None and (not self.passo or p["desde"] < agora + 2 * self.passo):   # (o clique; o holdoff, não)
                    p["desde"] = min(p["desde"], agora)
            self._colhe(p)                      # a mudança que a tela já tem inteira: não vem outra amostra que a entregue
        if not self.pedidos:
            self.blocos, self.pend = [], []

    def _ja_visto(self, p, tela):
        """O que já se sabe da fonte de um pedido novo da mudança: a tela do Run e o que a vigia guarda para os outros pedidos. As
        mudanças de depois do clique que estão aí já são dele. As amostras que só a tela tem ficam com ele (p["tela"]): entre elas
        e as da vigia pode faltar um pedaço, e os outros pedidos contam com as da vigia sem buraco."""
        fonte = p["fonte"]
        t, y = (np.array((tela or {}).get(k, ()), dtype=float) for k in ("t", fonte))
        if t.size != y.size:
            t, y = t[:0], y[:0]
        dela = self.blocos + ([{k: np.array([cv.get(k, np.nan) for cv in self.pend], dtype=float) for k in ("t", fonte)}] if self.pend else [])
        k = int(np.searchsorted(t, dela[0]["t"][0] - 0.5 * self.passo)) if dela else t.size
        T = []
        for b in [{"t": t[:k], fonte: y[:k]}, *dela, {"t": t[k:], fonte: y[k:]}]:   # na ordem do tempo (o que se repete, o le() pula)
            if b["t"].size and fonte in b:
                T += p["mud"].le(b["t"], b[fonte])
        T = np.array([v for v in T if p["desde"] is not None and v >= p["desde"]], dtype=float)
        if not T.size:
            return
        p["T"], p["sobe"] = T, np.ones(T.size, dtype=bool)
        a = max(0, int(np.searchsorted(t, T[0] - p["antes"])) - 2)   # (só o que a captura usa)
        if a < k:
            p["tela"] = {c: np.array(list(itertools.islice(v, a, k)), dtype=float) for c, v in tela.items() if len(v) == t.size}

    def amostra(self, cv):
        """Uma amostra: {canal: valor}, com o t."""
        if self.pedidos and "t" in cv:
            self.pend.append(cv)
            if len(self.pend) >= VIGIA_PEND:
                self.olha()

    def olha(self):
        """As avulsas viram um bloco."""
        if self.pend:
            p, self.pend = self.pend, []
            self._bloco({k: np.array([cv.get(k, np.nan) for cv in p], dtype=float) for k in p[-1]})

    def bloco(self, cols):
        """Um bloco de amostras: {canal: vetor}, com o t."""
        if self.pedidos and np.size(cols["t"]):
            self.olha()
            self._bloco({k: np.asarray(v, dtype=float) for k, v in cols.items()})

    def _bloco(self, cols):
        if not self.blocos:                    # a vigia começa agora: a última amostra que ela viu é de outra vez
            self.fim, self.dt = None, self.passo
        self.blocos.append(cols)
        t = cols["t"]
        if t.size > 1:
            self.dt = passo_tipico(t[-3:])
        elif self.fim is not None and t[-1] > self.fim:
            self.dt = float(t[-1]) - self.fim
        self.fim = float(t[-1])
        for p in list(self.pedidos.values()):
            self._procura(p, t, cols.get(p["fonte"]))
            self._colhe(p)
        if not self.pedidos:
            self.blocos, self.pend = [], []
            return
        # só o que ainda serve: do pré-disparo (do disparo à espera, ou de agora) em diante, com duas amostras de folga
        de = lambda p: p["cand"] if p["cand"] is not None else float(p["T"][0]) if p["T"].size else self.fim
        guarda = min(de(p) - p["antes"] for p in self.pedidos.values()) - 2 * self.dt
        n = 0
        while n < len(self.blocos) - 1 and self.blocos[n]["t"][-1] < guarda:
            n += 1
        del self.blocos[:n]
        for p in self.pedidos.values():
            if p["tela"] and p["tela"]["t"][-1] < de(p) - p["antes"] - 2 * self.dt:
                p["tela"] = None

    def _colhe(self, p):
        """As capturas do pedido que as amostras de até agora já completam."""
        i = p["id"]
        if p["cand"] is None and p["T"].size:
            inteiro = (p["T"] - p["antes"] >= self.blocos[0]["t"][0] - 1e-3 * self.dt) | (p["borda"] == "mudanca")
            p["cand"] = escolhe(p["T"], p["sobe"], inteiro, p["antes"], p["depois"], self.fim)
        fim, muda = max(p["depois"], p.get("medir") or 0.0), p["borda"] == "mudanca"
        if p["cand"] is None or self.fim < p["cand"] + fim:
            return
        if muda and p["modo"] != "unico":               # todas as do bloco, e não só a 1ª: o ritmo do Run não muda o que se vê
            while p["cand"] is not None and self.fim >= p["cand"] + fim:
                T = p["cand"]
                p["horas"].append(time.monotonic())
                p["desde_t"] = T + p["depois"] + p["espaco"]
                p["T"] = p["T"][(p["T"] > T) & (p["T"] >= p["desde_t"])]   # (com o pré-disparo de 100 %, desde_t é o próprio T)
                p["cand"] = float(p["T"][0]) if p["T"].size else None
                self.prontas.append({"id": i, "t": T, "lote": self._corta(p, T - p["antes"], T + fim)})
                if len(p["horas"]) >= 16:               # tantas em 3 s: descansa (cada captura vai inteira ao scope)
                    if p["horas"][-1] - p["horas"][0] < 3:
                        p["T"], p["cand"], p["livre"] = p["T"][:0], None, p["horas"][-1] + VIGIA_ESPERA
                    p["horas"] = p["horas"][-15:]
            p["sobe"] = np.ones(p["T"].size, dtype=bool)
            d = np.diff(p["brutos"])
            if d.size >= 5 and float(d.max()) <= 0.5 * self.tela and p["antes"] + p["depois"] <= self.tela:
                self.densos.append(i)
                del self.pedidos[i]
            return
        T, p["cand"] = p["cand"], None
        # (o 1º pode ter esperado mais de uma janela pela escolha: os que já vieram depois da varredura dele ainda valem)
        k = (p["T"] > T) & (p["T"] >= (T + p["depois"] + p["espaco"] if p["desde_t"] is None else math.inf))
        p["T"], p["sobe"] = p["T"][k], p["sobe"][k]
        self.prontas.append({"id": i, "t": T, "lote": self._corta(p, T - p["antes"], T + fim)})
        if p["modo"] == "unico":
            del self.pedidos[i]
            self.feitos.add(i)
            return
        d = np.diff(p["brutos"])
        if d.size >= 5 and float(d.max()) <= 0.5 * self.tela and p["antes"] + p["depois"] <= self.tela:
            self.densos.append(i)
            del self.pedidos[i]
            return
        p["desde_t"], p["livre"] = T + p["depois"] + p["espaco"], time.monotonic() + VIGIA_ESPERA

    def _procura(self, p, t, y):
        if y is None:
            return
        achados = []
        if p["borda"] == "mudanca":
            achados.append(("subida", np.array(p["mud"].le(t, y) if p["mud"] else [], dtype=float)))
        for b in bordas(p["borda"]) if not achados else ():
            lado, ant = p["lado"].get(b), p["ant"]
            pre = [q for q in (lado, ant) if q is not None]     # a última de um dos lados do nível e a última de todas
            tt = np.concatenate([[q[0] for q in pre], t])
            yy = np.concatenate([[q[1] for q in pre], y])
            achados.append((b, disparos(tt, yy, p["nivel"], b, p["hist"])))
            v = (y - p["nivel"]) if b == "subida" else (p["nivel"] - y)
            with np.errstate(invalid="ignore"):
                j = np.flatnonzero((v >= 0) | ((v < 0) & (v <= -p["hist"])))
            if j.size:
                p["lado"][b] = (float(t[j[-1]]), float(y[j[-1]]))
        p["ant"] = (float(t[-1]), float(y[-1]))
        T, sobe = junta_bordas(achados)
        if not T.size:
            return
        for v in T[-400:]:                                   # os últimos 6, a um quarto de tela um do outro: um botão que repica,
            if not p["brutos"] or v - p["brutos"][-1] >= 0.25 * self.tela:   # ou um pulso curto no "qualquer", é um só
                p["brutos"] = p["brutos"][-5:] + [float(v)]
        if (p["cand"] is not None and p["borda"] != "mudanca") or (not p["T"].size and time.monotonic() < p["livre"]):
            return
        k = T >= max(p["desde"] if p["desde"] is not None else -math.inf, p["desde_t"] if p["desde_t"] is not None else -math.inf)
        if k.any():
            p["T"], p["sobe"] = np.concatenate([p["T"], T[k]]), np.concatenate([p["sobe"], sobe[k]])

    def _corta(self, p, t0, t1):
        """As amostras de t0 a t1, com duas de folga de cada lado (a varredura interpola nas pontas). Onde não houve amostra (da tela
        que o pedido trouxe ao que a vigia viu, ou da última antes de um envio demorado), uma vazia: o desenho para ali, em vez de
        ligar os dois lados com uma reta."""
        blocos, tela = self.blocos, p["tela"]
        if tela:
            k = int(np.searchsorted(tela["t"], blocos[0]["t"][0] - 0.5 * self.passo))
            blocos = [{c: v[:k] for c, v in tela.items()}] + blocos
        junta = {k: np.concatenate([b.get(k, np.full(b["t"].size, np.nan)) for b in blocos]) for k in blocos[-1]}
        t = junta["t"]
        a, b = max(0, int(np.searchsorted(t, t0, side="left")) - 2), int(np.searchsorted(t, t1, side="right")) + 2
        lote = {k: v[a:b].copy() for k, v in junta.items()}
        dt = max(self.passo, passo_tipico(lote["t"]))        # (o típico: uma amostra sozinha depois do buraco não o esconde)
        c = np.flatnonzero(np.diff(lote["t"]) > 3 * dt) + 1 if dt > 0 else ()
        if len(c):
            de = lote["t"][c - 1] + dt
            lote = {k: np.insert(v, c, de if k == "t" else np.nan) for k, v in lote.items()}
        return lote


def da_captura(c, canais, cfg):
    """A resposta do calcula() para uma captura da vigia ({t, lote}): o disparo é o dela."""
    lote = c["lote"]
    t = lote["t"]
    fonte = lote.get(cfg["fonte"], np.full(t.size, np.nan))
    return calcula(t, fonte, {k: lote[k] for k in canais if k in lote and k != "t"}, dict(cfg, modo="normal", k=-1, n=1, em=None),
                   T_aceitos=np.array([c["t"]]))


def sugere(t, x):
    """O ajuste automático (o "Auto set" de um osciloscópio): o nível no meio da faixa da fonte, 3 % dela de histerese e
    a janela de dois períodos, pelos disparos na subida. Sem período (menos de 3 disparos): janela None (fica a de antes).
    Fonte parada (um botão solto): "parado", o valor dela; um nível igual a ele nunca dispararia, e a página não o usa (mantém o
    da pessoa e avisa). Fonte que só anda, bem devagar (um capacitor carregando pela fuga da chave aberta): "devagar", o valor
    dela agora; o nível no meio da tela já ficou para trás, e a página, na 1ª vez, escolhe a Mudança. Fonte sem valor: None."""
    t = np.asarray(t, dtype=float)[-1_000_000:]
    x = np.asarray(x, dtype=float)[-1_000_000:]
    fin = x[np.isfinite(x)]
    if fin.size < 4:
        return None
    lo, hi = (float(v) for v in np.percentile(fin, [1, 99]))
    parada = lambda lo, hi: hi - lo <= max(1e-12, 1e-6 * max(abs(lo), abs(hi)))     # (o resto numérico do solver não é variação)
    if parada(lo, hi):                                   # um pulso mais estreito que 1 % da tela não chega aos percentis
        lo, hi = float(fin.min()), float(fin.max())
    if parada(lo, hi):
        return {"nivel": hi, "hist": 0.0, "janela": None, "pre": 0.1, "parado": float(fin[-1])}
    nivel, hist = (lo + hi) / 2, 0.03 * (hi - lo)
    T = disparos(t, x, nivel, "subida", hist)
    janela = None
    if T.size >= 3:
        per = float(np.median(np.diff(T)))
        if per > 0:
            janela = 2 * per
    r = {"nivel": nivel, "hist": hist, "janela": janela, "pre": 0.1}
    if anda_devagar(fin):
        r["devagar"] = float(fin[-1])
    return r


def anda_devagar(x):
    """x só sobe (ou só desce) aos poucos, do começo ao fim, no máximo 5 % do valor (a mesma conta da Mudanca)? Não: a ondulação e
    a onda (voltam), o degrau (tudo num canto) e a rampa que passa de 5 %. x sem NaN."""
    a, w = float(np.ptp(x)), max(1, x.size // 16)
    if x[-1] < x[0]:
        x = -x
    return bool(a <= 0.05 * np.max(np.abs(x)) and np.max(np.maximum.accumulate(x) - x) <= 0.1 * a   # volta no máximo 10 % do que andou
                and x.size > w and np.max(x[w:] - x[:-w]) <= 0.5 * a)      # e nenhum 1/16 da tela tem mais de metade do caminho
