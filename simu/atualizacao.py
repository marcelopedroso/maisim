"""A versão do MaiSim e a atualização automática (o plano: as Releases do GitHub, o SHA-256, os canais).

A versão: o arquivo VERSION da raiz; o jeito de instalação: "windows" (o instalador: o perfil produto, com o Python ao
lado do código), "appimage" (o AppImage do Linux, x86_64 ou aarch64: a variável APPIMAGE, que o runtime dele põe), "pasta"
(a pasta maisim-app do .tar.gz do ARM, para onde não há FUSE, como o Ubuntu do Termux: o AppRun dela põe MAISIM_PACOTE=pasta)
"fonte" (o git clone), "online" (o MaiSim online: MAISIM_ONLINE=1, posto pela imagem da plataforma; a versão é a dela, igual para
todos) ou "loja" (o pacote da Microsoft Store: quem baixa e instala as versões novas é ela, e a pasta do programa é só de
leitura). Nestes dois, nada é procurado nem baixado aqui.

A verificação: as releases do repositório (a API pública do GitHub, sem token; MAISIM_RELEASES_URL troca o endereço — um
arquivo .json, file:// ou http: os testes), na partida e a cada 6 h, com prazo curto; sem rede, fica quieta. Os canais:
"estavel" (o padrão: só as releases que não são prerelease) e "teste" (com as prerelease, as -rc), guardados em
MAISIM_DADOS/atualizacao.json. A procura sozinha pode ser desligada ("sozinho": false no mesmo arquivo, pela janela da
atualização ou pela caixa do instalador do Windows): então só o "Procurar agora" pergunta ao GitHub. A caixa do instalador
chega como MAISIM_ATUALIZA_SOZINHO=0|1 (o maisim.env) e vale uma vez, quando muda ("instalador": a última vista); depois
vale a da janela. O instalador lê o arquivo para mostrar a caixa como está (o json.dumps padrão: "sozinho": false) e,
mudada a caixa, troca ali o "sozinho": marcar de novo o valor da instalação anterior não muda o MAISIM_ATUALIZA_SOZINHO.
A comparação é a do semver com o -rc: 0.3.0-rc13 < 0.3.0 < 0.3.1. Só conta uma release
com o arquivo deste jeito de instalação (MaiSim-Setup-<v>.exe, MaiSim-<v>-<x86_64|aarch64>.AppImage, MaiSim-<v>-aarch64.tar.gz)
e o .sha256 dele.

Atualizar: no Windows, baixa o instalador para o cache, confere o SHA-256 (recusa se não bater) e roda ele em silêncio
(/SILENT: o PrepareToInstall dele desliga o MaiSim; a pasta e a porta ficam), por um cmd solto (fora da árvore do
lançador, que o --parar derruba) que depois abre o MaiSim de novo; no AppImage, baixa para <AppImage>.novo, confere,
marca como executável, troca pelo de agora (rename atômico) e reinicia (--parar e o novo com --abrir); na pasta, baixa o
.tar.gz, confere, extrai ao lado, troca a pasta inteira (dois rename: a de agora vira .<nome>.antigo) e reinicia — os dados ficam fora da pasta
(~/MaiSim); se estiverem dentro dela, recusa (apagaria os circuitos). A de antes fica até a nova subir com o Gecko e o
motor (o lançador a apaga então); se a nova não subir em duas partidas, o AppRun dela volta para a de antes e deixa a
versão que falhou em .<nome>.voltou, que a janela da atualização mostra (uma vez).

Na versão de programador (o git clone, aberto pelo lançador), pelo git (MAISIM_ATUALIZA_GIT: o remoto, "origin" no
padrão; vazio, como no perfil de teste, só a dica do "git pull"): busca o main e as tags do remoto; o canal "teste" segue
o main (tudo o que já entrou, antes da release: o VERSION só muda no PR da versão) e o "estavel", a última tag vX.Y.Z; a
novidade é um commit que o daqui não tem (o número da versão pode ser o mesmo: "0.3.5 +2", dois commits depois da v0.3.5).
Atualizar: com o código sem mudanças à mão, vai para o commit novo (o main local avança; um commit solto vai para o
novo), monta o Gecko de novo só se os patches mudaram (o código volta ao de antes se não montar) e reinicia pelo lançador
(--parar e o mesmo modo de antes; a página aberta recarrega sozinha, sem outra janela)."""
import errno
import hashlib
import http.client
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import arquivos
import ler_config
import lingua

RAIZ = Path(__file__).resolve().parents[1]
API = "https://api.github.com/repos/marcelopedroso/maisim/releases"
BAIXAR = "https://github.com/marcelopedroso/maisim/releases/download/"   # de onde vêm os arquivos (fora dos testes)
CANAIS = ("estavel", "teste")
DE_FORA = ("online", "loja")         # a versão é trocada por outro (a plataforma, a Microsoft Store): nada a procurar aqui
INTERVALO = 6 * 3600
PRAZO = 8                            # s: a consulta das releases (sem rede: desiste rápido)
TETO = 2 << 30                       # bytes: o maior arquivo aceito
TENTATIVAS, ESPERA = 10, 2           # o download sem rede: quantas vezes seguidas sem avançar (uns 2 min) e a 1ª espera, em s
WIN = os.name == "nt"
PRAZO_GIT = 60                       # s: o git fetch (sem rede: desiste)
REF = "refs/remotes/maisim-atualiza/main"   # o main do remoto, buscado aqui (sem mexer no origin/main de quem programa)


def versao_atual():
    try:
        return (RAIZ / "VERSION").read_text().strip()
    except OSError:
        return "?"


def arquitetura():
    """x86_64 | aarch64: a do arquivo do Linux a baixar (o AppImage e a pasta são de uma arquitetura só)."""
    return "aarch64" if platform.machine().lower() in ("aarch64", "arm64") else "x86_64"


def tipo_instalacao():
    """windows | loja | appimage | pasta | fonte | online (o jeito de atualizar). online: o MaiSim online (MAISIM_ONLINE=1, posto
    pela imagem da plataforma); a versão é a da plataforma, igual para todos, e ela a troca. loja: o pacote da Microsoft Store,
    que ela mesma atualiza. Nos dois, aqui não se procura nem se baixa nada."""
    if os.environ.get("MAISIM_ONLINE") == "1":
        return "online"
    ai = os.environ.get("APPIMAGE")
    if ai and Path(ai).is_file():
        return "appimage"
    if os.environ.get("MAISIM_PACOTE") == "pasta" and not (RAIZ / ".git").exists():
        return "pasta"
    if ler_config.familia_loja():
        return "loja"
    if WIN and os.environ.get("MAISIM_PERFIL") == "produto" and (RAIZ.parent / "python" / "pythonw.exe").is_file():
        return "windows"
    return "fonte"


def git_remoto():
    """O remoto do git da versão de programador (MAISIM_ATUALIZA_GIT); "" se não há como atualizar pelo git (o perfil de
    teste, o Windows, sem o git, fora de um clone)."""
    r = (os.environ.get("MAISIM_ATUALIZA_GIT") or "").strip()
    return r if r and not WIN and tipo_instalacao() == "fonte" and (RAIZ / ".git").exists() and shutil.which("git") else ""


def git(*args, prazo=30):
    """Um comando do git na raiz do MaiSim (sem perguntar senha); a saída, ou ValueError com a última linha do erro."""
    try:
        r = subprocess.run(["git", "-C", str(RAIZ), *args], capture_output=True, text=True, timeout=prazo,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError(f"git {args[0]}: {e}") from e
    if r.returncode:
        raise ValueError(f"git {args[0]}: " + ((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1])
    return r.stdout.strip()


def git_contem(a, b):
    """O commit b já contém o a (a é ancestral de b, ou o mesmo)?"""
    return subprocess.run(["git", "-C", str(RAIZ), "merge-base", "--is-ancestor", a, b], capture_output=True).returncode == 0


def git_descricao(ref):
    """"0.3.5" (o commit da tag v0.3.5) ou "0.3.5 +2" (dois commits depois dela); o commit curto sem tag nenhuma."""
    try:
        d = git("describe", "--tags", "--match", "v[0-9]*", "--long", ref)
    except ValueError:
        return git("rev-parse", "--short", ref)
    m = re.fullmatch(r"v(.+)-(\d+)-g[0-9a-f]+", d)
    return d if not m else m.group(1) if m.group(2) == "0" else f"{m.group(1)} +{m.group(2)}"


def git_aqui():
    """O commit de agora: {"commit": curto, "depois": commits depois da tag da versão (0 na própria tag; None sem a tag)}."""
    try:
        c = git("rev-parse", "--short", "HEAD")
    except ValueError:
        return {}
    try:
        n = int(git("rev-list", "--count", f"v{versao_atual()}..HEAD"))
    except ValueError:
        n = None
    return {"commit": c, "depois": n}


def git_alvo(canal):
    """O commit do canal, já buscado: o main do remoto (teste) ou a última tag vX.Y.Z sem -rc (estavel); None se não há."""
    if canal == "teste":
        try:
            return git("rev-parse", "--verify", "-q", REF + "^{commit}")
        except ValueError:
            return None
    tags = [t for t in git("tag", "-l", "v[0-9]*").split() if chave(t) and "-" not in t]
    return git("rev-parse", max(tags, key=chave) + "^{commit}") if tags else None


def git_nova(canal):
    """A novidade do canal (o commit que o daqui não tem), com as notas = os títulos dos commits; None se em dia."""
    alvo = git_alvo(canal)
    if not alvo or git_contem(alvo, "HEAD"):
        return None
    n = int(git("rev-list", "--count", f"HEAD..{alvo}"))
    log = git("log", "--format=- %s", "--max-count=40", f"HEAD..{alvo}")
    v = git_descricao(alvo)
    return {"versao": v, "commits": n, "commit": alvo[:7], "alvo": alvo, "notas": log + ("\n- …" if n > 40 else ""),
            "pagina": f"https://github.com/marcelopedroso/maisim/releases/tag/v{v}" if chave(v) else "", "pre": canal == "teste"}


def chave(v):
    """A ordem do semver, com o -rc: (maior, menor, correção, sem pre?, partes da pre); None se não é uma versão.
    As partes da pre em ordem natural ("rc13" > "rc2"), e a sem pre depois de todas as pre da mesma versão."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?", (v or "").strip())
    if not m:
        return None
    pre = m.group(4)
    partes = tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.findall(r"\d+|[^\d.]+", pre)) if pre else ()
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), 0 if pre else 1, partes)


def mais_nova(a, b):
    """a é mais nova que b?"""
    ka, kb = chave(a), chave(b)
    return bool(ka and kb and ka > kb)


def nome_arquivo(tipo, v):
    return {"windows": f"MaiSim-Setup-{v}.exe", "appimage": f"MaiSim-{v}-{arquitetura()}.AppImage",
            "pasta": f"MaiSim-{v}-{arquitetura()}.tar.gz"}.get(tipo)


def escolhe(releases, canal, atual, tipo):
    """A release mais nova que a atual, no canal, com o arquivo deste jeito de instalação (e o .sha256); None se não há
    (e sempre None no MaiSim online: a versão é a da plataforma)."""
    if tipo in DE_FORA:
        return None
    melhor = None
    for r in releases if isinstance(releases, list) else []:
        if not isinstance(r, dict) or r.get("draft"):
            continue
        v = str(r.get("tag_name") or "").lstrip("v")
        if not chave(v) or not mais_nova(v, atual):
            continue
        if canal != "teste" and (r.get("prerelease") or "-" in v):
            continue
        ativos = {a.get("name"): a for a in r.get("assets") or [] if isinstance(a, dict)}
        nome = nome_arquivo(tipo, v)
        if nome and not (nome in ativos and nome + ".sha256" in ativos):
            continue
        if melhor and not mais_nova(v, melhor["versao"]):
            continue
        melhor = {"versao": v, "notas": str(r.get("body") or ""), "pagina": str(r.get("html_url") or ""),
                  "publicada": str(r.get("published_at") or ""), "pre": bool(r.get("prerelease") or "-" in v)}
        if nome:
            melhor["arquivo"] = {"nome": nome, "url": ativos[nome].get("browser_download_url", ""), "tamanho": ativos[nome].get("size") or 0,
                                 "sha256": ativos[nome + ".sha256"].get("browser_download_url", "")}
    return melhor


def _abre(url, prazo, desde=0):
    """Um endereço http(s), file:// ou um caminho de arquivo (os testes); desde: só o que vem a partir desse byte (Range)."""
    if not re.match(r"^[a-z]+://", url):
        url = Path(url).resolve().as_uri()
    cab = {"Accept": "application/vnd.github+json", "User-Agent": "MaiSim", **({"Range": f"bytes={desde}-"} if desde else {})}
    return urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=prazo)


def _insiste(faz, avanco=lambda: 0):
    """Chama faz() de novo enquanto a internet falha (a espera vai de 2 a 15 s); desiste depois de TENTATIVAS seguidas sem
    avançar nada. Um arquivo que não existe (404) ou o disco cheio não são a internet: o erro sai na hora."""
    seguidas, visto = 0, avanco()
    while True:
        try:
            return faz()
        except (OSError, http.client.HTTPException) as e:
            if getattr(e, "errno", None) == errno.ENOSPC or (isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code not in (408, 429)):
                raise
            if avanco() > visto:
                seguidas, visto = 0, avanco()
            seguidas += 1
            if seguidas >= TENTATIVAS:
                raise
            time.sleep(min(ESPERA * 2 ** (seguidas - 1), 15))


def le_releases(url=None, prazo=PRAZO):
    with _abre(url or os.environ.get("MAISIM_RELEASES_URL") or API, prazo) as r:
        return json.loads(r.read(8 << 20))


def sha_do_texto(txt):
    """O SHA-256 de um .sha256 (o do sha256sum: "<hex>  <arquivo>"); None se não tem."""
    m = re.search(r"\b[0-9a-fA-F]{64}\b", txt or "")
    return m.group(0).lower() if m else None


def baixa(url, destino, sha_url, progresso=None, prazo=30):
    """Baixa url para destino conferindo o SHA-256 do .sha256 (sha_url); não bateu (ou falhou): apaga e levanta ValueError.
    Se a internet cai no meio, espera e continua de onde parou (no celular, são 173 MB)."""
    if not os.environ.get("MAISIM_RELEASES_URL") and not (url.startswith(BAIXAR) and sha_url.startswith(BAIXAR)):
        raise ValueError(lingua.tr("atualiza.origem", url=url))

    def le_sha():
        with _abre(sha_url, prazo) as r:
            return sha_do_texto(r.read(4096).decode("utf-8", "replace"))
    esperado = _insiste(le_sha)
    if not esperado:
        raise ValueError(lingua.tr("atualiza.sem_sha"))
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    h, feito = hashlib.sha256(), 0
    try:
        with open(destino, "wb") as f:
            def pedaco():
                nonlocal h, feito
                with _abre(url, prazo, feito) as r:
                    if feito and getattr(r, "status", None) != 206:      # um servidor sem Range manda tudo de novo
                        f.seek(0); f.truncate(); h, feito = hashlib.sha256(), 0
                    resto = int(r.headers.get("Content-Length") or 0)
                    total = feito + resto if resto else 0
                    while True:
                        bloco = r.read(1 << 20)
                        if not bloco:
                            break
                        feito += len(bloco)
                        if feito > TETO:
                            raise ValueError(lingua.tr("atualiza.grande"))
                        h.update(bloco); f.write(bloco)
                        if progresso:
                            progresso(feito, total)
                    if total and feito < total:                        # a conexão fechou antes do fim
                        raise ConnectionError(f"{feito >> 20} / {total >> 20} MB")
            _insiste(pedaco, lambda: feito)
        if h.hexdigest() != esperado:
            raise ValueError(lingua.tr("atualiza.sha_nao_bate", arq=destino.name))
    except BaseException:
        destino.unlink(missing_ok=True)
        raise
    return destino


def troca_appimage(novo, alvo):
    """O AppImage baixado (novo, já conferido) no lugar do de agora: executável e rename atômico (o que roda segue com o
    arquivo antigo aberto até sair)."""
    novo, alvo = Path(novo), Path(alvo)
    novo.chmod(novo.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    os.replace(novo, alvo)


def dados_na_pasta(pasta):
    """Os dados (MAISIM_DADOS) estão dentro da pasta do programa? (a 0.3.8-rc1 extraía em ~/MaiSim, a pasta dos dados)"""
    try:
        d = Path(os.environ.get("MAISIM_DADOS") or "").resolve()
    except OSError:
        return False
    p = Path(pasta).resolve()
    return bool(os.environ.get("MAISIM_DADOS")) and (d == p or p in d.parents)


def troca_pasta(tgz, pasta):
    """O .tar.gz baixado (já conferido) no lugar da pasta do programa: extrai ao lado (.<nome>.novo; sem caminhos para fora
    nem dispositivos: o filtro "data" do tarfile), confere que veio um MaiSim (o AppRun), e troca a pasta inteira: a de
    agora vira .<nome>.antigo (o que roda segue com os arquivos abertos; fica até a nova subir: o lançador dela a apaga, ou
    o AppRun dela volta para ela) e a nova toma o lugar, com a contagem das tentativas zerada."""
    pasta = Path(pasta)
    novo, antigo = pasta.with_name(f".{pasta.name}.novo"), pasta.with_name(f".{pasta.name}.antigo")
    shutil.rmtree(novo, ignore_errors=True)
    novo.mkdir(parents=True)
    try:
        with tarfile.open(tgz) as t:
            t.extractall(novo, filter="data")
        dentro = [d for d in novo.iterdir() if d.is_dir()]
        if len(dentro) != 1 or not (dentro[0] / "AppRun").is_file() or not (dentro[0] / "maisim" / "VERSION").is_file():
            raise ValueError(lingua.tr("atualiza.pasta_invalida"))
        shutil.rmtree(antigo, ignore_errors=True)
        os.rename(pasta, antigo)
        try:
            os.rename(dentro[0], pasta)
        except OSError:
            os.rename(antigo, pasta)                 # volta a de antes
            raise
        pasta.with_name(f".{pasta.name}.tentativas").unlink(missing_ok=True)
    finally:
        shutil.rmtree(novo, ignore_errors=True)


def _ambiente_limpo():
    """O ambiente para o MaiSim novo: sem o que aponta para dentro do AppImage de agora (a pasta montada some ao sair)."""
    d = os.environ.get("APPDIR") or ""
    return {k: v for k, v in os.environ.items() if k not in ("APPIMAGE", "APPDIR", "ARGV0", "OWD") and not (d and d in v)}


class Atualizacao:
    """A situação (versão, canal, release nova) e o atualizar em andamento; a verificação numa thread (start())."""

    def __init__(self, dados, cache, ocupado=None):
        self.arq = Path(dados) / "atualizacao.json"
        self.cache = Path(cache) / "atualizacao"
        self.ocupado = ocupado or (lambda: None)       # → um motivo para não atualizar agora (circuito sem salvar), ou None
        self.trava = threading.Lock()
        self.nova, self.verificado, self.sem_rede, self.aplicando = None, None, False, None
        self.releases = None
        self.aqui = None                                 # a versão de programador: o commit de agora (git_aqui)
        self._acorda = threading.Event()
        self._trava_arq = threading.Lock()
        self._escolha_do_instalador()
        self._voltou()

    def _voltou(self, pasta=None):
        """A pasta do .tar.gz: o AppRun voltou para esta versão porque a nova não subiu (.<pasta>.voltou, com a versão que
        falhou). A janela da atualização diz isso, uma vez; o Atualizar pode tentar de novo."""
        if tipo_instalacao() != "pasta":
            return
        p = Path(pasta or RAIZ.parent)
        arq = p.with_name(f".{p.name}.voltou")
        try:
            v = arq.read_text().strip()
            arq.unlink()
        except OSError:
            return
        self.aplicando = {"fase": "erro", "versao": v, "erro": lingua.tr("atualiza.voltou", versao=v or "?", atual=versao_atual())}

    def _le(self):
        try:
            d = json.loads(self.arq.read_text())
        except (OSError, ValueError):
            d = None
        return d if isinstance(d, dict) else {}

    def _grava(self, **mudanca):
        with self._trava_arq:                            # o canal e a procura sozinha no mesmo arquivo: um não apaga o outro
            d = {**self._le(), **mudanca}
            self.arq.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.arq.with_suffix(".tmp")
            tmp.write_text(json.dumps(d))
            arquivos.troca(tmp, self.arq)              # no Windows, a tela lendo o estado no mesmo instante fazia falhar

    def _escolha_do_instalador(self):
        """A caixa "Procurar versões novas sozinho" do instalador do Windows (MAISIM_ATUALIZA_SOZINHO no maisim.env): vale
        quando muda; a mesma de antes (uma atualização em silêncio, o Avançar sem mexer) não desfaz a escolha da janela."""
        v = (os.environ.get("MAISIM_ATUALIZA_SOZINHO") or "").strip()
        if v in ("0", "1") and self._le().get("instalador") != v:
            try:
                self._grava(sozinho=v == "1", instalador=v)
            except OSError:                              # a pasta dos dados sem escrita: fica o padrão (na partida, sem cair)
                pass

    def canal(self):
        c = self._le().get("canal")
        return c if c in CANAIS else "estavel"

    def sozinho(self):
        """Procurar versões novas sozinho (na partida e a cada 6 h): o padrão é sim."""
        return self._le().get("sozinho") is not False

    def muda_sozinho(self, v):
        if not isinstance(v, bool):
            raise ValueError(lingua.tr("atualiza.sozinho_invalido"))
        self._grava(sozinho=v)
        if v:
            self._acorda.set()                           # ligou: o laço procura já
        return self.estado()

    def muda_canal(self, c):
        if c not in CANAIS:
            raise ValueError(lingua.tr("atualiza.canal_invalido", canal=c))
        self._grava(canal=c)
        if git_remoto():                                 # a versão de programador: o alvo do outro canal (já buscado)
            try:
                nova = git_nova(c)
            except ValueError:
                nova = None
            with self.trava:
                self.nova = nova
            return self.estado()
        with self.trava:                                 # a escolha de novo com as releases já lidas (sem consultar outra vez)
            if self.releases is not None:
                self.nova = escolhe(self.releases, c, versao_atual(), tipo_instalacao())
        return self.estado()

    def verifica(self):
        if tipo_instalacao() in DE_FORA:                # a versão é a da plataforma ou a da loja: nada a procurar
            with self.trava:
                self.nova, self.sem_rede, self.verificado = None, False, time.time()
            return self.estado()
        if git_remoto():
            return self._verifica_git()
        try:
            rel = le_releases()
        except (OSError, ValueError):                   # sem rede, o GitHub fora, o limite da API: quieto, tenta na próxima
            with self.trava:
                self.sem_rede, self.verificado = True, time.time()
            return self.estado()
        with self.trava:
            self.releases, self.sem_rede, self.verificado = rel, False, time.time()
            self.nova = escolhe(rel, self.canal(), versao_atual(), tipo_instalacao())
        return self.estado()

    def _verifica_git(self):
        """A versão de programador: busca o main e as tags do remoto e compara pelo commit."""
        try:
            git("fetch", "-q", "--tags", git_remoto(), f"+refs/heads/main:{REF}", prazo=PRAZO_GIT)
            sem_rede = False
        except ValueError:                              # sem rede: compara com o que já foi buscado antes
            sem_rede = True
        try:
            nova = git_nova(self.canal())
        except ValueError:
            nova = None
        with self.trava:
            self.sem_rede, self.verificado, self.nova, self.aqui = sem_rede, time.time(), nova, git_aqui()
        return self.estado()

    def estado(self):
        with self.trava:
            n = dict(self.nova) if self.nova else None
            if n:
                n.pop("arquivo", None); n.pop("alvo", None)
            if self.aqui is None:
                self.aqui = git_aqui() if tipo_instalacao() == "fonte" else {}
            return {"versao": versao_atual(), "tipo": tipo_instalacao(), "canal": self.canal(), "sozinho": self.sozinho(),
                    "verificado": self.verificado,
                    "sem_rede": self.sem_rede, "nova": n, "aplicando": dict(self.aplicando) if self.aplicando else None,
                    "git": bool(git_remoto()), **self.aqui}

    def _laco(self):
        time.sleep(float(os.environ.get("MAISIM_ATUALIZA_ESPERA", 5)))   # a partida primeiro
        while True:
            if self.sozinho():                           # desligada: só o "Procurar agora" pergunta ao GitHub
                self.verifica()
            self._acorda.wait(INTERVALO)
            self._acorda.clear()

    def start(self):
        if tipo_instalacao() in DE_FORA:                # sem o laço que pergunta ao GitHub
            return
        lingua.thread(self._laco, nome="atualizacao").start()

    def aplica(self):
        """Começa a atualizar (numa thread); a página acompanha pelo estado()["aplicando"]."""
        tipo = tipo_instalacao()
        with self.trava:
            nova, ocupada = self.nova, self.aplicando and self.aplicando.get("fase") not in ("erro",)
        if tipo == "online":
            raise ValueError(lingua.tr("atualiza.online"))
        if tipo == "loja":
            raise ValueError(lingua.tr("atualiza.loja"))
        if tipo == "fonte" and git_remoto():
            return self._aplica_git_inicio(nova, ocupada)
        if tipo == "fonte":
            raise ValueError(lingua.tr("atualiza.fonte", versao=nova["versao"] if nova else "?"))
        if tipo == "pasta" and dados_na_pasta(RAIZ.parent):   # a pasta seria trocada com os dados dentro
            raise ValueError(lingua.tr("atualiza.pasta_dados", pasta=str(RAIZ.parent)))
        if not nova or not nova.get("arquivo"):
            raise ValueError(lingua.tr("atualiza.nada"))
        if ocupada:
            raise ValueError(lingua.tr("atualiza.em_andamento"))
        motivo = self.ocupado()
        if motivo:
            raise ValueError(motivo)
        with self.trava:
            self.aplicando = {"fase": "baixando", "versao": nova["versao"], "feito": 0, "total": nova["arquivo"].get("tamanho") or 0}
        lingua.thread(self._aplica, tipo, nova, nome="atualizacao-aplica").start()
        return self.estado()

    def _aplica_git_inicio(self, nova, ocupada):
        """A versão de programador: o que dá para conferir antes (a página vê o erro na hora); o resto numa thread."""
        if not nova or not nova.get("alvo"):
            raise ValueError(lingua.tr("atualiza.nada"))
        if ocupada:
            raise ValueError(lingua.tr("atualiza.em_andamento"))
        motivo = self.ocupado()
        if motivo:
            raise ValueError(motivo)
        alvo = nova["alvo"]
        if git("status", "--porcelain", "--untracked-files=no"):
            raise ValueError(lingua.tr("atualiza.git_sujo"))
        ramo = subprocess.run(["git", "-C", str(RAIZ), "symbolic-ref", "-q", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        if ramo and ramo != "main":
            raise ValueError(lingua.tr("atualiza.git_ramo", ramo=ramo))
        if ramo and not git_contem("HEAD", alvo):
            raise ValueError(lingua.tr("atualiza.git_divergiu"))
        lanc = lancador_no_ar()
        if not lanc:
            raise ValueError(lingua.tr("atualiza.sem_lancador"))
        patches = bool(git("diff", "--name-only", "HEAD", alvo, "--", "gecko/patches", "gecko/construir.sh"))
        gecko = patches or bool(git("diff", "--name-only", "HEAD", alvo, "--", "simu/motor"))
        if gecko and not lanc.get("sem_gecko") and not all(lanc.get("processos", {}).get(k) for k in ("gecko", "motor")):
            raise ValueError(lingua.tr("atualiza.gecko_alheio"))
        with self.trava:
            self.aplicando = {"fase": "atualizando", "versao": nova["versao"], "feito": 0, "total": 0}
        modo = [x for x, k in (("--abrir", "abrir"), ("--sem-gecko", "sem_gecko")) if lanc.get(k)]   # o lançador de novo, igual
        lingua.thread(self._aplica_git, alvo, ramo, modo, patches, nome="atualizacao-git").start()
        return self.estado()

    def _aplica_git(self, alvo, ramo, modo, patches, reinicia=True):
        log = Path(os.environ.get("MAISIM_CACHE") or "/tmp") / "logs" / "atualizacao.log"
        antes = git("rev-parse", "HEAD")
        try:
            with open(log, "a") as f:
                f.write(f"\n{time.strftime('%F %T')} atualizar pelo git: {antes} → {alvo}\n")
            if git("status", "--porcelain", "--untracked-files=no"):   # de novo: mexido à mão depois do clique (o git manteria a mudança)
                raise ValueError(lingua.tr("atualiza.git_sujo"))
            if ramo:
                git("merge", "-q", "--ff-only", alvo)
            else:
                git("checkout", "-q", "--detach", alvo)
            try:
                if patches:                                 # minutos (o mvn); sem patch novo, o construir.sh só confere
                    self._fase(fase="construindo")
                with open(log, "a") as f:
                    r = subprocess.run(["bash", str(RAIZ / "gecko" / "construir.sh")], stdout=f, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, timeout=3600)
                if r.returncode:
                    raise ValueError(lingua.tr("atualiza.gecko_falhou", log=str(log), commit=antes[:7]))
                self._confere_livre()
            except BaseException:                           # o código volta ao de antes (o MaiSim segue como estava)
                if ramo:
                    git("reset", "-q", "--keep", antes)
                else:
                    git("checkout", "-q", "--detach", antes)
                raise
            if (RAIZ / "simu" / "static" / "vendor" / "monaco" / ".versao").is_file():   # o Monaco local (sem internet): traz o
                with open(log, "a") as f:                   # que mudou nele (o realce do C); sem rede, segue com o que há
                    try:
                        subprocess.run(["bash", str(RAIZ / "simu" / "vendor.sh")], stdout=f, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, timeout=300)
                    except (OSError, subprocess.TimeoutExpired) as e:
                        f.write(f"vendor.sh: {e}\n")
            self._fase(fase="reiniciando")
            if reinicia:
                reinicia_fonte(modo, log)
        except Exception as e:
            self._fase(fase="erro", erro=str(e))

    def _confere_livre(self):
        """Antes de instalar ou trocar: o MaiSim ainda livre (sem rodada, sem circuito sem salvar)? Senão, não instala."""
        motivo = self.ocupado()
        if motivo:
            raise ValueError(motivo)

    def _fase(self, **x):
        with self.trava:
            self.aplicando.update(x)

    def _aplica(self, tipo, nova, reinicia=True):
        a = nova["arquivo"]
        try:
            progresso = lambda f, t: self._fase(feito=f, total=t or a.get("tamanho") or 0)   # noqa: E731
            if tipo == "windows":
                for velho in self.cache.glob("MaiSim-Setup-*.exe"):   # os de antes (o desta vez baixa de novo: confere)
                    velho.unlink(missing_ok=True)
                exe = baixa(a["url"], self.cache / a["nome"], a["sha256"], progresso)
                self._confere_livre()                   # de novo: durante o download pode ter começado uma rodada ou uma edição
                self._fase(fase="instalando")
                if reinicia:
                    instala_windows(exe)
            elif tipo == "pasta":
                pasta = RAIZ.parent
                for velho in self.cache.glob("MaiSim-*.tar.gz"):
                    velho.unlink(missing_ok=True)
                tgz = baixa(a["url"], self.cache / a["nome"], a["sha256"], progresso)
                self._confere_livre()
                self._fase(fase="instalando")
                troca_pasta(tgz, pasta)
                tgz.unlink(missing_ok=True)
                self._fase(fase="reiniciando")
                if reinicia:
                    reinicia_pasta(pasta)
            else:
                alvo = Path(os.environ["APPIMAGE"])
                novo = baixa(a["url"], alvo.with_name(alvo.name + ".novo"), a["sha256"], progresso)
                try:
                    self._confere_livre()
                except ValueError:
                    novo.unlink(missing_ok=True)
                    raise
                troca_appimage(novo, alvo)
                self._fase(fase="reiniciando")
                if reinicia:
                    reinicia_appimage(alvo)
        except Exception as e:                          # a rede caiu, o SHA não bateu, sem permissão na pasta
            self._fase(fase="erro", erro=str(e))


ROTEIRO_WIN = ("@echo off\r\n"                     # só ASCII: os caminhos vêm pelo ambiente (sem problema de acento)
               'start "" /b /wait "%MAISIM_SETUP%" /SILENT /SUPPRESSMSGBOXES /NORESTART\r\n'
               'start "" "%MAISIM_PYW%" "%MAISIM_LANC%" --produto --abrir\r\n')


def instala_windows(exe):
    """O instalador em silêncio e, depois, o MaiSim de novo — por um cmd solto: o primeiro cmd só faz o start /b do segundo
    e sai na hora, e o taskkill /T do --parar (que derruba a árvore do simu) não alcança o segundo (o pai dele já saiu); o
    cmd é o do Windows, fora da pasta do programa (que o instalador esvazia)."""
    roteiro = Path(exe).with_name("atualiza.cmd")
    roteiro.write_bytes(ROTEIRO_WIN.encode("ascii"))
    pyw = Path(sys.executable).with_name("pythonw.exe")
    env = {**os.environ, "MAISIM_SETUP": str(exe), "MAISIM_PYW": str(pyw if pyw.is_file() else sys.executable),
           "MAISIM_LANC": str(RAIZ / "app" / "lancador.py"), "MAISIM_ROTEIRO": str(roteiro)}
    subprocess.Popen('cmd.exe /d /c start "" /b cmd.exe /d /c call "%MAISIM_ROTEIRO%"', env=env, cwd=str(roteiro.parent),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)


def lancador_no_ar():
    """O lancador.json do lançador que abriu este MaiSim, se ele está no ar; None se não (o MaiSim subido à mão)."""
    try:
        e = json.loads(arquivos.de_novo((Path(os.environ["MAISIM_CACHE"]) / "lancador.json").read_text))   # (Windows: lancador.do_registro)
        pid = int(e.get("lancador") or 0)
    except (KeyError, OSError, ValueError, TypeError):
        return None
    import processos                                   # (no Windows, o os.kill(pid, 0) mandaria um Ctrl+C: processos.vivo)
    return e if processos.vivo(pid) else None


def reinicia_fonte(modo, log):
    """A versão de programador: o lançador para (--parar: o que ele subiu, o Gecko também) e sobe de novo, do código novo,
    no mesmo modo (modo: --abrir, em que fechar a janela desliga; --sem-gecko); numa sessão própria (o --parar derruba o
    simu, não ela). Sem abrir outra janela: a página aberta recarrega sozinha (MAISIM_NAVEGADOR=nenhum)."""
    lanc = str(RAIZ / "app" / "lancador.py")
    env = {**os.environ, **({"MAISIM_NAVEGADOR": "nenhum"} if "--abrir" in modo else {})}
    subprocess.Popen(["/bin/sh", "-c", 'sleep 1; "$0" "$1" --parar; exec "$0" "$@"', sys.executable, lanc, *modo],
                     cwd=str(RAIZ), env=env, stdin=subprocess.DEVNULL, stdout=open(log, "a"), stderr=subprocess.STDOUT, start_new_session=True)


def reinicia_pasta(pasta):
    """O MaiSim de agora para (--parar, pelo AppRun da pasta nova: o mesmo lançador) e o novo abre, numa sessão própria (o
    --parar derruba o grupo do simu, não ela); o AppRun escolhe sozinho se vigia a janela (no Android, não)."""
    apprun = str(Path(pasta) / "AppRun")
    log = open(Path(os.environ.get("MAISIM_CACHE") or "/tmp") / "logs" / "atualizacao.log", "a")
    env = {k: v for k, v in os.environ.items() if k not in ("MAISIM_JAVA", "MAISIM_GECKO_JAR")}   # (apontavam para a pasta antiga)
    subprocess.Popen(["/bin/sh", "-c", 'sleep 1; "$0" --parar; exec "$0"', apprun],
                     env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)


def reinicia_appimage(alvo):
    """O MaiSim de agora para (--parar, pelo AppImage novo: o mesmo lançador) e o novo abre (--abrir), numa sessão própria
    (o --parar derruba o grupo do simu, não ela). Sem FUSE (--appimage-extract-and-run), o novo também."""
    extrai = ["--appimage-extract-and-run"] if "appimage_extracted" in (os.environ.get("APPDIR") or "") else []
    log = open(Path(os.environ.get("MAISIM_CACHE") or "/tmp") / "logs" / "atualizacao.log", "a")
    subprocess.Popen(["/bin/sh", "-c", 'sleep 1; "$0" "$@" --parar; exec "$0" "$@" --abrir', str(alvo), *extrai],
                     env=_ambiente_limpo(), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
