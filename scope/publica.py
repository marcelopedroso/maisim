"""Publicador do scope: o run.py (com --scope URL) entrega uma amostra por passo de controle; uma thread envia em lotes
ao servidor (POST /publicar), para não atrasar a simulação; ao fim grava tudo em scope_<tag>.npz (modo Comparar).
Se o servidor não estiver de pé, a simulação segue e só o arquivo é gravado."""
import base64
import contextvars
import json
import math
import threading
from array import array
import time
import urllib.error
import urllib.request
from collections import deque

import numpy as np

import gatilho

TWO_PI = 2 * np.pi
TENTA_S = 1.0                          # a bancada cujo envio falhou: a tela inteira de novo, no máximo a cada segundo
VIGIA_PERGUNTA_S = 1.0                 # sem nada a enviar (o Run pausado), pergunta ao scope se alguém armou um gatilho
DISPAROS_MAX = 8                       # capturas à espera do envio (o scope fora do ar, ou outra rodada no ao vivo)
ATENTO_S = 10.0                        # os envios falham há tanto tempo: o scope caiu, e a vigia para
RETOMA_S = 2.0                         # a bancada que cedeu o ao vivo a outra rodada tenta voltar a cada 2 s (só volta com ele livre)


def mascaras_pwm(m, ph, act, t0, fc, dt, n, fb=False):
    """Padrão de chaveamento comandado de cada SM numa janela de controle, na mesma conta da planta
    (plant_trifasico._sw_real): portadora própria comparada com m no meio de cada passo fino. Devolve, por SM, um
    inteiro cujo bit i é 1 se o SM está inserido (+1) no passo i, e outro para −1 (só no FB). m, ph, act: K × N."""
    i = np.arange(n)
    tm = t0 + (i + 0.5) * dt
    x = fc * tm[:, None, None] + np.asarray(ph)[None] / TWO_PI
    frac = x - np.floor(x)
    m = np.asarray(m)[None]
    if fb:
        c = 4.0 * np.abs(frac - 0.5) - 1.0
        s = (m > c).astype(int) - (-m > c).astype(int)
    else:
        s = (m > 2.0 * np.abs(frac - 0.5)).astype(int)
    s = s * np.asarray(act)[None]
    pesos = (1 << i)[:, None, None]
    return (pesos * (s == 1)).sum(axis=0), (pesos * (s == -1)).sum(axis=0)


class Tendencia:
    """A tendência da bancada (o modo Rolagem do Scope): toda a sessão em no máximo n colunas, cada uma com o mínimo e o
    máximo de cada canal no trecho dela (a ondulação aparece como envoltória). Quando enche, as colunas se juntam duas a duas
    e cada uma passa a cobrir o dobro do tempo: a memória fica fixa, qualquer que seja a duração. A cada junção a versão
    muda: quem guarda a tendência por pedaços (o scope, a página) recebe a inteira de novo (junta_tendencia)."""

    def __init__(self, largura, n=1000):
        self.n = max(4, int(n)) & ~1       # par: juntar duas a duas não deixa sobra
        self.largura = float(largura)      # s simulados por coluna (dobra a cada vez que enche)
        self.t0, self.t1, self.mn, self.mx = [], [], {}, {}
        self.atual = None                  # a coluna em andamento: [t0, t1, {mín}, {máx}]
        self.versao = 0                    # muda a cada junção (as colunas já enviadas deixam de valer)

    def amostra(self, t, canais):
        c = self.atual
        if c is None or t >= c[0] + self.largura:
            if c is not None:
                self._fecha()
            c = self.atual = [t, t, {}, {}]
        c[1] = t
        mn, mx = c[2], c[3]
        for k, v in canais.items():
            if k == "t" or v != v:          # o NaN (o controle não escreveu nessa amostra) não entra no mín/máx
                continue
            if k not in mn:
                mn[k] = mx[k] = v
            elif v < mn[k]:
                mn[k] = v
            elif v > mx[k]:
                mx[k] = v

    def _fecha(self):
        t0, t1, mn, mx = self.atual
        i = len(self.t0)
        self.t0.append(t0); self.t1.append(t1)
        for k in set(mn) | set(self.mn):
            self.mn.setdefault(k, [None] * i).append(mn.get(k))
            self.mx.setdefault(k, [None] * i).append(mx.get(k))
        if len(self.t0) >= self.n:          # cheia: junta duas a duas (metade das colunas, o dobro do tempo cada)
            junta = lambda xs, f: [f([v for v in par if v is not None]) if any(v is not None for v in par) else None
                                   for par in zip(xs[0::2], xs[1::2])]
            self.t0, self.t1 = self.t0[0::2], self.t1[1::2]
            self.mn = {k: junta(v, min) for k, v in self.mn.items()}
            self.mx = {k: junta(v, max) for k, v in self.mx.items()}
            self.largura *= 2
            self.versao += 1

    def foto(self, desde=0):
        """As colunas fechadas a partir da desde e a em andamento: {versao, largura, i0, t0, t1, min: {canal: [...]},
        max: {...}} (None onde não houve valor; mín e máx com 6 algarismos, o que a tela mostra). desde = 0: a tendência
        inteira; senão, o pedaço que junta_tendencia emenda no que já foi (a em andamento da vez anterior vem de novo, fechada)."""
        i0 = max(0, min(int(desde), len(self.t0)))
        t0, t1 = self.t0[i0:], self.t1[i0:]
        mn = {k: [_sig(x) for x in v[i0:]] for k, v in self.mn.items()}
        mx = {k: [_sig(x) for x in v[i0:]] for k, v in self.mx.items()}
        if self.atual is not None:
            a0, a1, amn, amx = self.atual
            t0.append(a0); t1.append(a1)
            for k in set(amn) | set(mn):
                mn.setdefault(k, [None] * (len(t0) - 1)).append(_sig(amn.get(k)))
                mx.setdefault(k, [None] * (len(t0) - 1)).append(_sig(amx.get(k)))
        return {"versao": self.versao, "largura": self.largura, "i0": i0, "t0": t0, "t1": t1, "min": mn, "max": mx}


def junta_tendencia(velha, nova):
    """Emenda um pedaço da tendência (Tendencia.foto(desde)) na que já veio; i0 = 0 é a inteira e substitui. Um pedaço fora
    de passo (outra versão, um pedaço que faltou) não entra: fica a de antes até a próxima inteira (no máximo ~30 s)."""
    if nova is None:
        return velha
    i0 = int(nova.get("i0") or 0)
    if i0 == 0:
        return nova
    if not velha or velha.get("versao") != nova.get("versao") or len(velha.get("t0", [])) < i0:
        return velha
    n = len(nova["t0"])
    out = {"versao": nova["versao"], "largura": nova["largura"], "i0": 0,
           "t0": velha["t0"][:i0] + nova["t0"], "t1": velha["t1"][:i0] + nova["t1"]}
    for lado in ("min", "max"):
        a, b = velha.get(lado) or {}, nova.get(lado) or {}
        out[lado] = {k: (a[k][:i0] if k in a else [None] * i0) + (b[k] if k in b else [None] * n) for k in set(a) | set(b)}
    return out


def _num(x):
    return None if x is None or x != x or math.isinf(x) else x


def _sig(x):
    return None if x is None or x != x or math.isinf(x) else float(f"{x:.6g}")


def _limpo(o):
    """O objeto com todo número não finito trocado por None (o JSON.parse da página não aceita NaN nem Infinity)."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: _limpo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_limpo(v) for v in o]
    return o


class PublicadorScope:
    def __init__(self, url, meta, periodo=0.25, janela=None):
        """janela (o modo bancada, uma rodada sem fim): o número de amostras que ficam — a gravação do fim, o que vai ao ao
        vivo a cada período e o que o scope guarda são só as últimas janela amostras (a memória fica fixa por mais que a
        rodada dure). Junto vão a tendência de toda a sessão (Tendencia) e o valor atual de cada sinal, com a média e o
        valor eficaz da janela (o mostrador)."""
        self.rede = bool(url) and url.strip().lower() != "nenhum"   # "nenhum": não publica (só o .npz no fim), sem tentar a rede
        self.url = url.rstrip("/") + "/publicar"
        self.meta = meta
        self.periodo = periodo
        self.visto = 0.0                   # a última vez que o scope disse ter uma página aberta (time.monotonic)
        self.janela = int(janela) if janela else None
        self.tudo = {}                     # para o .npz (na bancada: só as últimas janela amostras)
        self.lote = {}
        self.tendencia = None
        self.ultimo = {}                   # bancada: o valor mais recente de cada canal (o mostrador)
        self.vezes = 0
        self.tend_versao, self.tend_n = None, 0    # a tendência já enviada: a versão e as colunas fechadas dela
        self.tend_inteira, self.falhou = 0.0, False   # quando foi a última inteira; um envio que falhou (a próxima vai inteira)
        self.enchendo = None               # bancada em quadros: o quadro que está sendo capturado (vai inteiro quando enche)
        self.pronto = False                # um quadro novo inteiro em tudo, para ir ao scope no próximo envio
        self.novo = False                  # bancada: chegou amostra desde o último envio (o mostrador vai, também em quadros)
        self.reinicia = False              # bancada: o scope não tem o início (reiniciou no meio): vão o início e a tela de novo
        if self.janela:
            dt_am = float(meta.get("dt") or 0) or 1e-6
            self.tendencia = Tendencia(largura=dt_am * self.janela / 50)   # a janela da tela em ~50 colunas, no começo
        self.trava = threading.Lock()
        self.vivo = True
        self.avisou = False
        self.rodada = None                 # o número que o scope deu a esta rodada (vai em cada mensagem: a de outra é recusada)
        self.cedida = False                # bancada: outra rodada está no ao vivo; esta tenta voltar a cada RETOMA_S
        self.prox_retoma = 0.0
        self.prox_tenta = 0.0              # bancada: depois de um envio que falhou, só tenta de novo a partir daqui
        self.ao_ceder = None               # bancada: chamado com True ao ceder o ao vivo e False ao voltar (o aviso do simu)
        self.trecho = None                 # bancada: o "Gravar daqui" em andamento (grava_trecho), ou None
        # bancada: os gatilhos armados nas páginas do Scope (vêm na resposta de cada envio): com um deles, a rodada não pula
        # amostra, e o disparo vai inteiro ao scope ("disparo"), por mais curta que seja a tela
        self.vigia = gatilho.Vigia((float(meta.get("dt") or 0) or 1e-6) * self.janela) if self.janela else None
        self.prox_pergunta = self.mexeu = 0.0      # mexeu: quando veio a última amostra
        self.sem_scope, self.disparos = None, []   # sem_scope: desde quando os envios falham (pausado, não há envio: segue armado)
        self._inicio()
        self.th = threading.Thread(target=self._laco, daemon=True)   # i18n-ok (sem texto; o run.py de fora importa este arquivo sem o config/)
        self.th.start()

    def _inicio(self, retoma=False):
        """O início no scope; retoma: a bancada que volta (só entra com o ao vivo livre). True se entrou."""
        r = self._post(dict({"tipo": "inicio", "meta": self.meta}, **({"retoma": True} if retoma else {})))
        if not (isinstance(r, dict) and r.get("rodada")):
            return False
        self.rodada = r["rodada"]
        if self.cedida:
            self.cedida = False
            self._avisa(False)
        return True

    def _avisa(self, cedeu):
        if self.ao_ceder is not None:
            try:
                self.ao_ceder(cedeu)
            except Exception:
                pass

    def _post(self, obj):
        """Manda ao scope; a resposta (o JSON), ou None."""
        if not self.rede:
            return None
        if obj.get("tipo") != "inicio":    # sempre, também sem número (o início não chegou): o scope sabe que é daqui
            obj = dict(obj, rodada=self.rodada)
        try:
            try:
                corpo = json.dumps(obj, separators=(",", ":"), allow_nan=False)
            except ValueError:             # um NaN ou Infinity escapou: vai null (a página não leria a mensagem)
                corpo = json.dumps(_limpo(obj), separators=(",", ":"))
            req = urllib.request.Request(self.url, data=corpo.encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                resp = r.read()
            try:
                j = json.loads(resp or b"null")
            except ValueError:
                return None
            if self.vigia is not None and isinstance(j, dict) and isinstance(j.get("atentos"), list):
                with self.trava:
                    self.vigia.poe(j["atentos"], self.ultimo if time.monotonic() - self.mexeu > 0.8 else None)
                    self.sem_scope = None
            if isinstance(j, dict) and j.get("vendo"):   # uma página do Scope aberta: alguém olhando (o Run online pausa sem ninguém)
                self.visto = time.monotonic()
            return j
        except Exception as e:             # o scope é opcional: avisa uma vez e segue
            codigo, self.sem_scope = None, self.sem_scope or time.monotonic()
            if isinstance(e, urllib.error.HTTPError) and e.code == 409:
                try:                       # sem o código (um scope antigo), o 409 era só o sem_inicio
                    codigo = json.loads(e.read() or b"{}").get("codigo") or "sem_inicio"
                except Exception:
                    codigo = "sem_inicio"
            if codigo == "outra_rodada":   # outra rodada está no ao vivo (as duas se revezando misturariam a tela)
                if self.janela:            # a bancada cede e volta quando o ao vivo ficar livre (a outra terminou)
                    if not self.cedida:
                        self.cedida, self.prox_retoma, self.falhou = True, time.monotonic() + RETOMA_S, True
                        print(f"scope: outra rodada está no ao vivo em {self.url}; a bancada volta a ele quando ela terminar")   # i18n-ok (log)
                        self._avisa(True)
                    return None
                self.rede = False          # a rodada com fim para de publicar; ela segue e grava o .npz no fim
                print(f"scope: outra rodada passou a publicar em {self.url}; esta segue sem o ao vivo e o .npz é gravado no fim")   # i18n-ok (log)
                return None
            sem_inicio = codigo == "sem_inicio"
            if sem_inicio and not self.janela:
                return                     # a rodada com fim e o scope que subiu de novo no meio: as páginas abertas recebem os
            self.falhou = True             # dados, o scope só não os guarda (como antes, sem aviso: nada falhou aqui)
            if sem_inicio:                 # o scope subiu de novo no meio da bancada: o próximo envio refaz o início e a tela
                self.reinicia = True       # (sem aviso: a bancada volta sozinha)
                return None
            if not self.avisou:
                print(f"scope: não consegui publicar em {self.url} ({e}); a rodada segue e o .npz é gravado no fim")   # i18n-ok (log)
                self.avisou = True
            return None

    def amostra(self, canais):
        """canais: {nome: valor} (escalares) — uma amostra por passo de controle."""
        with self.trava:
            if self.janela:
                self._amostra_bancada(canais)
                return
            for k, v in canais.items():
                v = float(v)
                self.lote.setdefault(k, []).append(v)
                self.tudo.setdefault(k, []).append(v)

    def quadro_novo(self):
        """A bancada em quadros (a janela curta, como um osciloscópio): a rodada andou sem ler (salto) e começa a capturar um
        quadro. As amostras seguintes enchem o quadro sem ir ao ao vivo; quando ele tem a janela inteira, substitui a tela
        (tudo) e vai ao scope num envio só ("quadro"): a tela nunca mostra dois pedaços de tempo emendados."""
        with self.trava:
            self.enchendo = {}

    def atento(self):
        """Alguém espera um disparo (o gatilho no Único ou no Normal de um painel): a rodada passa por aqui todas as amostras."""
        if self.vigia is None or not self.vigia.ativa:
            return False
        if self.sem_scope is not None and time.monotonic() - self.sem_scope > ATENTO_S:
            with self.trava:
                self.vigia.poe([])
            return False
        return True

    def bloco_atento(self, cols):
        """Um bloco do salto em resolução cheia ({canal: vetor}), com um gatilho armado: só a vigia o vê."""
        with self.trava:
            self.vigia.bloco(cols)

    def salto(self, canais, densa=False):
        """Uma amostra do trecho que a rodada anda sem ler (entre um quadro e outro): só a tendência e o valor atual. densa: a
        rodada está lendo todas (um gatilho armado), e esta ainda não passou pela vigia."""
        with self.trava:
            cv = {k: float(v) for k, v in canais.items()}
            if densa:
                self.vigia.amostra(cv)
            self._ultimo(cv)
            self.tendencia.amostra(cv.get("t", 0.0), cv)
            self.novo = True

    def _ultimo(self, cv):
        """O valor atual de cada sinal (o mostrador). O NaN (o controle não escreveu nessa amostra, como na do fim) não
        apaga o último que houve."""
        for k, v in cv.items():
            if v == v or k not in self.ultimo:
                self.ultimo[k] = v

    def grava_trecho(self, segundos, n_max, ao_fim, progresso=None):
        """Gravar daqui (a bancada): as próximas amostras em resolução cheia, por segundos simulados (no máximo n_max
        amostras), guardadas à parte (array de float: 8 bytes por valor). O trecho fecha sozinho e ao_fim(trecho, completo)
        é chamado noutra linha (o laço não espera o disco); o Parar no meio o fecha no fecha(), com completo=False. Quem o
        pede não deixa a bancada saltar entre quadros enquanto ele grava (o simu: trecho_gravando). progresso: um dict que
        recebe os segundos já gravados ("feito"; a página mostra o andamento por ele: o trecho começa na próxima amostra
        lida, que numa bancada rápida pode vir bem depois do pedido). False: já há um."""
        if not self.janela:
            raise ValueError("grava_trecho: só na bancada")   # i18n-ok (erro de programação: o simu só chama na bancada)
        with self.trava:
            if self.trecho is not None:
                return False
            self.trecho = {"segundos": float(segundos), "n_max": int(n_max), "t0": None, "t": None, "n": 0, "canais": None,
                           "dados": {}, "ao_fim": ao_fim, "progresso": progresso}
            return True

    def trecho_gravando(self):
        """Há um trecho sendo gravado (o simu não salta entre quadros enquanto isso)."""
        return self.trecho is not None

    def _no_trecho(self, cv):
        """Uma amostra em resolução cheia no trecho em gravação (com a trava). Os canais são os da 1ª amostra; um que falte
        numa amostra vai como NaN (os vetores ficam do mesmo tamanho)."""
        tr = self.trecho
        t = cv.get("t")
        if t is None:
            return
        if tr["canais"] is None:
            tr["canais"], tr["t0"] = list(cv), t
            tr["dados"] = {k: array("d") for k in tr["canais"]}
        for k in tr["canais"]:
            tr["dados"][k].append(cv.get(k, math.nan))
        tr["n"] += 1
        tr["t"] = t
        if tr["progresso"] is not None:
            tr["progresso"]["feito"] = t - tr["t0"]
        meio = 0.5 * float(self.meta.get("dt") or 0)    # os segundos pedidos inteiros: de t0 a t0 + segundos, as duas pontas
        if t - tr["t0"] >= tr["segundos"] - meio or tr["n"] >= tr["n_max"]:
            self.trecho = None
            ctx = contextvars.copy_context()   # o idioma de quem começou o Run (o resumo do trecho sai nele, como no Parar)
            threading.Thread(target=ctx.run, args=(self._fecha_trecho, tr, True), daemon=True).start()   # i18n-ok (o idioma vai no ctx)

    @staticmethod
    def _fecha_trecho(tr, completo):
        try:
            tr["ao_fim"](tr, completo)
        except Exception as e:             # o trecho não gravou: o simu avisa (ao_fim); aqui, só o registro
            print(f"scope: o trecho da bancada não foi gravado: {e}")   # i18n-ok (log)

    def _amostra_bancada(self, canais):
        j = self.janela
        cv = {k: float(v) for k, v in canais.items()}
        self.novo = True
        if self.trecho is not None:        # "Gravar daqui": a amostra vai também para o trecho
            self._no_trecho(cv)
        if self.vigia.ativa:               # um gatilho armado
            self.vigia.amostra(cv)
        if self.enchendo is not None:      # capturando um quadro
            q = self.enchendo
            for k, v in cv.items():
                q.setdefault(k, []).append(v)
            self._ultimo(cv)
            self.tendencia.amostra(cv.get("t", 0.0), cv)
            if len(q.get("t", ())) >= j:   # cheio: vira a tela (o que vier depois, até o próximo salto, rola como antes)
                self.tudo = {k: deque(v, maxlen=j) for k, v in q.items()}
                self.lote, self.enchendo, self.pronto = {}, None, True
            return
        for k, v in cv.items():
            lt = self.lote.get(k)
            if lt is None:                 # o lote recomeça a cada envio; a tela (tudo) não: fica a janela inteira
                lt = self.lote[k] = deque(maxlen=j)
                if k not in self.tudo:
                    self.tudo[k] = deque(maxlen=j)
            lt.append(v)
            self.tudo[k].append(v)
        self._ultimo(cv)
        self.tendencia.amostra(cv.get("t", 0.0), cv)

    def amostra_fina(self, formas):
        """formas: {nome: vetor de amostras a cada passo fino, contíguas às anteriores} — guardadas como fino_<nome>."""
        with self.trava:
            for k, v in formas.items():
                v = [float(x) for x in v]
                self.lote.setdefault("fino_" + k, []).extend(v)
                self.tudo.setdefault("fino_" + k, []).extend(v)

    def _vence_vigia(self):
        """Sem o scope (ou com outra rodada no ao vivo) ninguém espera os disparos desta: nada se acumula."""
        if self.vigia is not None and (self.cedida or self.sem_scope is not None and time.monotonic() - self.sem_scope > ATENTO_S):
            with self.trava:
                self.vigia.poe([])
                self.vigia.prontas, self.vigia.densos, self.disparos = [], [], []

    def _envia(self, final=False):
        self._vence_vigia()
        if self.cedida:                    # outra rodada no ao vivo: nada vai; de tempos em tempos, tenta voltar (a tela
            if final or time.monotonic() < self.prox_retoma:   # inteira e a tendência inteira, como depois de um reinício)
                with self.trava:
                    self.lote, self.novo = {}, False
                return
            self.prox_retoma = time.monotonic() + RETOMA_S
            with self.trava:
                self.reinicia = True
        if self.janela and not final and time.monotonic() < self.prox_tenta:   # o envio de antes falhou: as amostras seguem na
            return                                                  # janela (tudo), que vai inteira na próxima
        with self.trava:
            lote, self.lote = self.lote, {}
            quadro, reinicio = None, self.reinicia and not final
            if self.pronto or reinicio:        # um quadro novo (ou o scope que reiniciou): vai a tela inteira, e o lote não
                quadro, lote, self.pronto, self.reinicia = {k: list(v) for k, v in self.tudo.items()}, {}, False, False
            foto, densos = None, []
            if self.janela:
                self.vigia.olha()
                self.disparos += self.vigia.prontas
                self.vigia.prontas, densos = [], self.vigia.densos
                self.vigia.densos = []
                del self.disparos[:-DISPAROS_MAX]
            if self.janela and (lote or quadro or self.novo or final):   # copiado aqui, calculado fora da trava (a rodada
                self.novo, self.mexeu = False, time.monotonic()           # não espera a conta)
                self.vezes += 1                    # a tendência: ~1 vez/s, e a última no fim
                manda_tend = (final or reinicio or self.periodo >= 1   # (de volta ao ao vivo: já com a tendência inteira)
                              or self.vezes % max(1, round(1.0 / self.periodo)) == 1)
                foto = (dict(self.ultimo), {k: list(v) for k, v in self.tudo.items() if k != "t"},
                        self._tendencia() if manda_tend else None)
        # o tempo até o picossegundo (com 6 casas, amostras a menos de 1 µs caíam no mesmo instante) e os valores com 9
        # algarismos (com 6 casas, uma corrente de 0,3 µA ia como 0)
        arred = lambda d: {k: [(round(x, 12) if k == "t" else float(f"{x:.9g}")) if math.isfinite(x) else None for x in v] for k, v in d.items()}
        if reinicio and not self._inicio(retoma=True):   # o início de novo (o scope reiniciou, ou a outra rodada acabou):
            self.falhou = True             # a rodada reaparece ao vivo, com a tela atual; não entrou: nada vai (a tendência,
            return                         # quando entrar, vai inteira)
        if quadro:                         # a tela inteira de uma vez
            self._entrega({"tipo": "quadro", "lote": arred(quadro)})
        if lote:
            self._entrega({"tipo": "dados", "lote": arred(lote)})
        while self.disparos:               # o que a vigia pegou, antes do aviso de que ela largou o pedido
            d = self.disparos[0]
            if self._post({"tipo": "disparo", "id": d["id"], "t": d["t"], "lote": {
                    k: base64.b64encode(np.asarray(v, dtype="<f8").tobytes()).decode() for k, v in d["lote"].items()}}) is None and self.rede:
                break                      # não chegou: tenta de novo no próximo envio
            self.disparos.pop(0)
        if foto is not None:               # (o pedido que veio na resposta do envio acima já conta: a página sabe antes)
            self._post(dict(self._foto_bancada(*foto), vigiando=list(self.vigia.pedidos), densos=densos))
            self.prox_pergunta = time.monotonic() + VIGIA_PERGUNTA_S
        elif self.janela and not final and time.monotonic() >= self.prox_pergunta:   # pausado: quem arma agora já vale na volta
            antes = list(self.vigia.pedidos)
            self._post({"tipo": "vigia", "vigiando": antes})
            self.prox_pergunta = time.monotonic() + (VIGIA_PERGUNTA_S if list(self.vigia.pedidos) == antes else 0)   # mudou: já diz

    def _entrega(self, obj):
        """As amostras ao scope. Na bancada, um envio que não chegou deixaria um buraco na tela até rolar para fora: a próxima
        vai com a tela inteira (daqui a TENTA_S: com o scope fora do ar, não refaz a janela a cada período)."""
        if self._post(obj) is None and self.janela and self.rede and not (self.reinicia or self.cedida):   # (esses já refazem)
            with self.trava:
                self.pronto = True
            self.prox_tenta = time.monotonic() + TENTA_S

    def _tendencia(self):
        """O que vai da tendência (com a trava): só as colunas novas (a inteira tinha ~100 kB a cada segundo, 3/4 do que ia
        ao scope); inteira quando as colunas se juntaram, a cada 30 s (quem chegou fora de passo se acerta), depois de um
        envio que falhou e no fim."""
        T, agora = self.tendencia, time.monotonic()
        inteira = (not self.vivo or self.falhou or T.versao != self.tend_versao or agora - self.tend_inteira >= 30)
        f = T.foto(0 if inteira else self.tend_n)
        self.tend_versao, self.tend_n, self.falhou = T.versao, len(T.t0), False
        if inteira:
            self.tend_inteira = agora
        return f

    @staticmethod
    def _foto_bancada(ultimo, janela, tendencia):
        """O mostrador: o valor atual, a média e o eficaz da janela de cada sinal; e a tendência, quando veio."""
        out = {"tipo": "bancada", "t": _num(ultimo.get("t")), "atual": {k: _num(v) for k, v in ultimo.items() if k != "t"}}
        media, eficaz = {}, {}
        for k, v in janela.items():
            a = np.asarray(v, dtype=float)
            a = a[np.isfinite(a)]
            if a.size:                     # pela escala do maior: um sinal que diverge (1e200) não estoura a conta
                s = float(np.max(np.abs(a))) or 1.0
                b = a / s
                media[k], eficaz[k] = _num(s * float(b.mean())), _num(s * float(np.sqrt(np.mean(b * b))))
        out.update(media=media, eficaz=eficaz)
        if tendencia is not None:
            out["tendencia"] = tendencia
        return out

    def _laco(self):
        while self.vivo:
            time.sleep(self.periodo)
            self._envia()

    def fecha(self, arquivo=None):
        self.vivo = False
        self.th.join(timeout=5)
        self._envia(final=True)
        if not self.cedida:                # cedida, o ao vivo é de outra rodada: o fim desta não vai
            self._post({"tipo": "fim"})
        with self.trava:                   # o Parar no meio de um "Gravar daqui": o que foi gravado vai, marcado incompleto
            tr, self.trecho = self.trecho, None
        if tr is not None and tr["n"]:
            self._fecha_trecho(tr, False)
        if arquivo is not None:
            if self.janela:                # a bancada: a gravação é a última janela (o meta diz de quando a quando), com o
                self.meta["origem"] = "bancada"   # mostrador e a tendência da sessão
            self._grava(arquivo, self.meta, *self.foto_tela())
            print("scope gravado:", arquivo)

    def foto_tela(self):
        """O que a bancada tem agora (a trava só para copiar): a janela, o valor atual de cada sinal e a tendência inteira."""
        with self.trava:
            janela = {k: list(v) for k, v in self.tudo.items()}
            return janela, dict(self.ultimo), (self.tendencia.foto(0) if self.tendencia is not None else None)

    def _grava(self, arquivo, meta, janela, ultimo, tend):
        """O .npz. Na bancada, o meta diz de quando a quando é a janela, e a chave bancada (JSON) leva o mostrador e a
        tendência (os painéis Mostrador e Rolagem de quem abrir a gravação): fora dos canais e fora do meta, que a lista
        de rodadas lê de cada gravação."""
        extra = {}
        if self.janela:
            t = janela.get("t") or []
            if t:
                meta.setdefault("bancada", {}).update(t0=t[0], t1=t[-1], janela=self.janela)
            most = self._foto_bancada(ultimo, {k: v for k, v in janela.items() if k != "t"}, None)
            most.pop("tipo", None)
            extra["bancada"] = np.array(json.dumps(_limpo({"mostrador": most, "tendencia": tend}), separators=(",", ":")))
        np.savez_compressed(arquivo, meta=np.array(json.dumps(meta, ensure_ascii=False)), **extra,
                            **{k: np.array(v) for k, v in janela.items()})

    def captura(self, arquivo, extra=None):
        """Capturar a tela da bancada (a rodada segue): a janela, o mostrador e a tendência de agora num .npz que abre no
        Comparar e no Figuras. O meta diz que é uma captura e em que instante (extra: o que o simu acrescenta, como a posição
        dos controles ao vivo). Devolve (o instante simulado, o número de amostras)."""
        if not self.janela:
            raise ValueError("captura: só na bancada")   # i18n-ok (erro de programação: o simu só chama na bancada)
        janela, ultimo, tend = self.foto_tela()
        t = janela.get("t") or []
        meta = json.loads(json.dumps(self.meta))           # uma cópia: o meta da rodada (o do Parar) não muda
        meta.update(extra or {}, origem="captura", t_captura=ultimo.get("t", t[-1] if t else None))
        self._grava(arquivo, meta, janela, ultimo, tend)
        return meta["t_captura"], len(t)
