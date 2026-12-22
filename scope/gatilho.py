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
    for b in (("subida", "descida") if borda == "qualquer" else (borda,)):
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


def passo_tipico(t):
    """O intervalo de amostragem (mediana dos intervalos das últimas amostras; 0 com menos de duas)."""
    t = np.asarray(t, dtype=float)
    if t.size < 2:
        return 0.0
    d = np.diff(t[-4001:])
    d = d[np.isfinite(d) & (d > 0)]
    return float(np.median(d)) if d.size else 0.0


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
    dele, no lugar do k), desde (Único: s), pontos.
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
        # armado no instante "desde": o 1º disparo com o pré-disparo inteiro depois dele (o rearme conta a partir dali,
        # não dos disparos de antes do clique)
        bruto = disparos(t, fonte, float(cfg["nivel"]), cfg["borda"], float(cfg["hist"]))
        cand = bruto[(bruto - antes >= float(cfg["desde"])) & (bruto + depois <= t_fim + 1e-15)]
        if cand.size:
            mostra = cand[:1]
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
    if dt > 0 and pontos < janela / dt <= 2 * pontos:         # de 1 a 2 amostras por ponto: interpolar pularia amostras (um
        pontos = max(PONTOS_MIN, int(janela / dt) // 2 - 1)   # pulso de uma amostra sumiria); com menos pontos, a envoltória
    x, env = grade(antes, depois, pontos, dt)
    y = {c: [corta(t, v, Ti, antes, depois, x, env, pontos) for Ti in mostra] for c, v in canais.items()}
    return {"estado": estado, "disparos": M, "k": k, "t": [float(v) for v in mostra], "t_fim": t_fim, "x": x, "env": env,
            "y": y, "T_aceitos": T_aceitos}


def sugere(t, x):
    """O ajuste automático (o "Auto set" de um osciloscópio): o nível no meio da faixa da fonte, 3 % dela de histerese e
    a janela de dois períodos, pelos disparos na subida. Sem período (menos de 3 disparos): janela None (fica a de antes).
    Fonte sem valor: None."""
    t = np.asarray(t, dtype=float)[-1_000_000:]
    x = np.asarray(x, dtype=float)[-1_000_000:]
    fin = x[np.isfinite(x)]
    if fin.size < 4:
        return None
    lo, hi = (float(v) for v in np.percentile(fin, [1, 99]))
    if not hi - lo > 1e-12 * max(1.0, abs(hi)):
        return {"nivel": hi, "hist": 0.0, "janela": None, "pre": 0.1}
    nivel, hist = (lo + hi) / 2, 0.03 * (hi - lo)
    T = disparos(t, x, nivel, "subida", hist)
    janela = None
    if T.size >= 3:
        per = float(np.median(np.diff(T)))
        if per > 0:
            janela = 2 * per
    return {"nivel": nivel, "hist": hist, "janela": janela, "pre": 0.1}
