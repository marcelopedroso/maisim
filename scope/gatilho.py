"""O gatilho do Scope, como num osciloscópio de bancada: acha os disparos de uma fonte e corta as varreduras em volta deles.

A conta fica no servidor, que vê todas as amostras (a da rodada ao vivo e a de uma gravação), e o navegador recebe só as
varreduras prontas, num número fixo de pontos: a mesma conta serve depois à bancada (rodada sem fim), onde a página não
recebe mais todas as amostras (PLANO_CONTROLES_AO_VIVO.md, §9, "O gatilho").

- Disparo: a fonte cruza o nível na borda pedida. A histerese arma o gatilho só depois de a fonte passar do outro lado do
  nível por essa margem (na subida, abaixo de nível − histerese), para a ondulação de um PWM não disparar várias vezes.
  O instante é o do cruzamento do nível, interpolado entre as duas amostras (sem o tremor de meia amostra).
- Rearme: depois de um disparo, o próximo só vale passado o fim da varredura (o pós-disparo) e o holdoff, como num
  osciloscópio: com a janela de 2 períodos e 10 % de pré-disparo, dispara um período sim, outro não.
- Varredura: de −pré a +pós em volta do disparo, num número fixo de pontos. Com mais amostras do que pontos, cada ponto
  vira o mínimo e o máximo das amostras dele (a envoltória: o pico de um pulso estreito não some); com menos, a
  interpolação linear (sinal digital: o valor mantido até a amostra seguinte, sem rampa inventada).
- Modos: Auto desenha sem disparo quando a fonte fica parada (ao vivo: sem disparo por mais de duas janelas);
  Normal só com disparo; Único, a partir de um instante (o do clique), o primeiro disparo, e congela.

Só numpy: tudo por vetores, menos o rearme (um laço por disparo aceito, com busca binária)."""
import math
import time

import numpy as np

BORDAS = ("subida", "descida", "qualquer")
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


def calcula(t, fonte, canais, cfg, vivo=False, T_aceitos=None):
    """O pedido inteiro. t, fonte: vetores; canais: {nome: vetor} (do mesmo tamanho de t); cfg: nivel, borda, hist, janela,
    pre (0…1), holdoff, modo, n, k (índice do disparo mais novo à vista; negativo conta do fim), em (s: o disparo mais perto
    dele, no lugar do k), desde (Único: s), parou (Único: não vem mais amostra), pontos.
    vivo: a rodada em andamento (no Auto, a fonte parada há mais de duas janelas desenha sem disparo).
    T_aceitos: os disparos já aceitos (o cache do servidor), para não refazer a conta ao navegar.
    Devolve {estado, disparos, k, t, t_fim, x, env, y: {canal: [varreduras]}, T_aceitos}."""
    t = np.asarray(t, dtype=float)
    janela = float(cfg["janela"])
    antes = janela * float(cfg["pre"])
    depois = janela - antes
    t_fim = float(t[-1]) if t.size else 0.0
    if T_aceitos is None:
        T = disparos(t, fonte, float(cfg["nivel"]), cfg["borda"], float(cfg["hist"]))
        T = T[T + depois <= t_fim + 1e-15]                     # só a varredura que já chegou inteira
        T_aceitos = rearma(T, depois + float(cfg["holdoff"]))
    T = T_aceitos
    M = int(T.size)
    estado, mostra, k = "disparo", np.zeros(0), None
    modo = cfg["modo"]
    if modo == "unico" and cfg.get("desde") is not None:
        # armado no instante "desde": o rearme conta a partir dali, não dos disparos de antes do clique
        bruto, sobe = junta_bordas([(b, disparos(t, fonte, float(cfg["nivel"]), b, float(cfg["hist"]))) for b in bordas(cfg["borda"])])
        novo = bruto >= float(cfg["desde"])
        bruto, sobe = bruto[novo], sobe[novo]
        um = escolhe(bruto, sobe, sem_buraco(t, bruto, antes, depois), antes, depois, t_fim, bool(cfg.get("parou")))
        if um is not None:
            mostra = np.array([um])
        else:
            estado = "armado"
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
        estado = "esperando"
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
            "y": y, "T_aceitos": T_aceitos}


# ---------------------------------------------------------------- a vigia (o Run)
# No Run com a janela curta a tela vem em quadros, e entre um e outro a rodada anda sem trazer as amostras: um disparo raro (o
# aperto de um botão) quase sempre caía ali, e o Único ficava armado para sempre. Enquanto alguém espera um disparo, o
# publicador olha todas as amostras por aqui e guarda as que ficam em volta dele.
VIGIA_AMOSTRAS = 200_000    # de uma captura (a janela do gatilho), por sinal
VIGIA_VALORES = 4_000_000   # e amostras × sinais (32 MB)
VIGIA_ESPERA = 0.25         # s de relógio entre duas capturas do mesmo pedido, no Normal
VIGIA_PEND = 2048           # amostras avulsas juntadas antes da conta


def vigia_cabe(janela, dt, sinais=1):
    """A janela do gatilho cabe numa captura da vigia?"""
    n = janela / dt + 4 if dt > 0 else math.inf
    return n <= VIGIA_AMOSTRAS and n * max(1, sinais) <= VIGIA_VALORES


class Vigia:
    """Acha os disparos de cada pedido em todas as amostras de uma rodada sem fim, que chegam em blocos ou uma a uma, e corta as
    amostras em volta deles. A mesma regra do disparos(): a histerese lembra, de um bloco para o outro, de que lado a fonte
    estava. Guarda só o que uma captura ainda pode usar (o pré-disparo, ou desde o disparo que espera o fim da janela).
    Um pedido: {id, fonte, borda, nivel, hist, antes, depois, medir, espaco, modo, desde} (medir: até onde o Medir lê, em s do
    disparo; a captura vai até lá). tela: a duração da tela do Run (s): no Normal, com 6 disparos seguidos mais juntos que meia tela, todo
    quadro tem um inteiro, e a vigia larga o pedido (densos); não com a janela maior que a tela, que nenhum quadro tem."""

    def __init__(self, tela=0.0):
        self.tela = float(tela)
        self.pedidos, self.blocos, self.pend, self.feitos = {}, [], [], set()   # feitos: os Únicos que já dispararam
        self.prontas, self.densos = [], []
        self.fim, self.dt = None, 0.0                                 # a última amostra e o passo entre as últimas

    @property
    def ativa(self):
        return bool(self.pedidos)

    def poe(self, lista, parado=None):
        """Os pedidos de agora: entra o que é novo, sai o que não está na lista. parado: a última amostra ({canal: valor}), com a
        rodada pausada: quem arma e aperta o botão antes de continuar quer o disparo do 1º passo, mesmo sem o pré-disparo."""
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
                self.pedidos[i] = dict(c, id=i, lado={}, ant=None, cand=None, desde_t=None, brutos=[], livre=0.0, T=np.zeros(0), sobe=np.zeros(0, dtype=bool))
                if parado and c["fonte"] in parado and "t" in parado:
                    if not self.blocos:
                        self.blocos = [{k: np.array([v], dtype=float) for k, v in parado.items()}]
                    self._procura(self.pedidos[i], np.array([parado["t"]], dtype=float), np.array([parado[c["fonte"]]], dtype=float))
                    if c.get("desde") is not None:
                        self.pedidos[i]["desde"] = min(c["desde"], float(parado["t"]))
        if not self.pedidos:
            self.blocos, self.pend = [], []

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
        self.blocos.append(cols)
        t = cols["t"]
        if t.size > 1:
            self.dt = passo_tipico(t[-3:])
        elif self.fim is not None and t[-1] > self.fim:
            self.dt = float(t[-1]) - self.fim
        self.fim = float(t[-1])
        for i, p in list(self.pedidos.items()):
            self._procura(p, t, cols.get(p["fonte"]))
            if p["cand"] is None and p["T"].size:
                inteiro = p["T"] - p["antes"] >= self.blocos[0]["t"][0] - 1e-3 * self.dt
                p["cand"] = escolhe(p["T"], p["sobe"], inteiro, p["antes"], p["depois"], self.fim)
            fim = max(p["depois"], p.get("medir") or 0.0)
            if p["cand"] is None or self.fim < p["cand"] + fim:
                continue
            T, p["cand"] = p["cand"], None
            # (o 1º pode ter esperado mais de uma janela pela escolha: os que já vieram depois da varredura dele ainda valem)
            k = (p["T"] > T) & (p["T"] >= (T + p["depois"] + p["espaco"] if p["desde_t"] is None else math.inf))
            p["T"], p["sobe"] = p["T"][k], p["sobe"][k]
            self.prontas.append({"id": i, "t": T, "lote": self._corta(T - p["antes"], T + fim)})
            if p["modo"] == "unico":
                del self.pedidos[i]
                self.feitos.add(i)
                continue
            d = np.diff(p["brutos"])
            if d.size >= 5 and float(d.max()) <= 0.5 * self.tela and p["antes"] + p["depois"] <= self.tela:
                self.densos.append(i)
                del self.pedidos[i]
                continue
            p["desde_t"], p["livre"] = T + p["depois"] + p["espaco"], time.monotonic() + VIGIA_ESPERA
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

    def _procura(self, p, t, y):
        if y is None:
            return
        achados = []
        for b in bordas(p["borda"]):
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
        if p["cand"] is not None or (not p["T"].size and time.monotonic() < p["livre"]):
            return
        k = T >= max(p["desde"] if p["desde"] is not None else -math.inf, p["desde_t"] if p["desde_t"] is not None else -math.inf)
        if k.any():
            p["T"], p["sobe"] = np.concatenate([p["T"], T[k]]), np.concatenate([p["sobe"], sobe[k]])

    def _corta(self, t0, t1):
        """As amostras de t0 a t1, com duas de folga de cada lado (a varredura interpola nas pontas)."""
        nomes = list(self.blocos[-1])
        junta = {k: np.concatenate([b.get(k, np.full(b["t"].size, np.nan)) for b in self.blocos]) for k in nomes}
        t = junta["t"]
        a, b = max(0, int(np.searchsorted(t, t0, side="left")) - 2), int(np.searchsorted(t, t1, side="right")) + 2
        return {k: v[a:b].copy() for k, v in junta.items()}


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
    da pessoa e avisa). Fonte sem valor: None."""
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
    return {"nivel": nivel, "hist": hist, "janela": janela, "pre": 0.1}
