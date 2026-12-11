"""A conta MaiSim no desktop (e no celular, que é o mesmo MaiSim): entrar pelo código do aparelho, como numa TV (o plano no
repositório maisim-cloud, docs/PLANO_MAISIM_CLOUD.md, seção 2 e etapa 5; o lado do maisim.io no maisim-io, docs/NUVEM.md).

1. O MaiSim pede um código ao maisim.io (POST /api/v1/aparelho/codigo, com o nome deste aparelho) e mostra o código curto
   e o endereço maisim.io/dispositivo.
2. A pessoa abre a página, entra com o Google (lá, nunca aqui) e aprova.
3. O MaiSim pergunta de tempos em tempos (POST /api/v1/aparelho/chave) e recebe a chave do aparelho, uma vez só.

A chave fica só neste computador, em MAISIM_DADOS/.nuvem/conta.json (permissão 0600), e só serve para os circuitos desta
pessoa no maisim.cloud. "Sair" desliga a chave no maisim.io e apaga o arquivo; "Desconectar" em Minha conta (no maisim.io)
também a desliga, e o MaiSim percebe na próxima conversa com a nuvem.

No MaiSim online não há nada disto: lá a conta já é a do maisim.io, e o gateway liga a nuvem sozinho (nuvem.py)."""
import json
import os
import platform
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import lingua

ENDERECO = "https://maisim.io"
CODIGO = re.compile(r"^[B-Z]{4}-[B-Z]{4}$")
CHAVE = re.compile(r"^msk_[A-Za-z0-9_-]{20,}$")


def nome_do_aparelho():
    """O nome que aparece na confirmação e em Minha conta: o nome do computador e o sistema (ex.: "lab-03 (Windows)")."""
    sistema = {"Windows": "Windows", "Darwin": "macOS"}.get(platform.system(), "Android" if "ANDROID_ROOT" in os.environ else "Linux")
    pc = re.sub(r"[^\w .-]", "", platform.node() or "").strip()[:40]
    return f"{pc} ({sistema})" if pc else f"MaiSim ({sistema})"


def troca(tmp, arq, vezes=20):
    """os.replace (inteiro ou nada), com novas tentativas no Windows: lá, um arquivo aberto por um instante (outro processo
    do MaiSim, o antivírus, a indexação) faz o replace falhar com "Access is denied"."""
    for i in range(vezes):
        try:
            os.replace(tmp, arq)
            return
        except PermissionError:
            if os.name != "nt" or i == vezes - 1:
                raise
            time.sleep(0.05)



# o plano da nuvem, pelo /eu do maisim.io: "free" | "cloud" | "admin", os circuitos guardados, o limite do grátis (None no
# Cloud) e onde assinar (um maisim.io de antes não manda: a janela mostra o plano como antes)
PLANO_NUVEM = ("plano_nuvem", "circuitos", "limite_circuitos", "assinar")

class Conta:
    def __init__(self, dados, endereco=None, online=False, nome=None):
        self.arq = Path(dados) / ".nuvem" / "conta.json"
        self.endereco = (endereco or os.environ.get("MAISIM_CONTA_URL") or ENDERECO).rstrip("/")
        self.online, self.nome = online, nome or nome_do_aparelho()
        self.trava = threading.Lock()
        self.trava_arq = threading.Lock()   # ler e gravar o conta.json, um de cada vez (no Windows, trocar um arquivo aberto
                                            # por outra thread dá "Access is denied")
        self.pedido = None              # o login em andamento: {codigo, url, expira, segredo, intervalo, erro}
        self.erro = ""                  # o código do último problema (a tela traduz: conta.erro_<código>)
        self.visto = 0                  # quando o /eu respondeu pela última vez
        self.geracao = 0                # um Entrar novo (ou Cancelar) faz o acompanhamento antigo parar

    # ------------------------------------------------------------ o arquivo (só neste computador)
    def _le(self):
        try:
            with self.trava_arq:
                d = json.loads(self.arq.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and CHAVE.match(str(d.get("chave") or "")) else None
        except (OSError, ValueError):
            return None

    def _grava(self, d):
        self.arq.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arq.with_name("conta.json.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        with self.trava_arq:
            troca(tmp, self.arq)

    def chave(self):
        """A chave do aparelho (a sincronização a usa), ou None se não está conectado."""
        d = self._le()
        return d["chave"] if d else None

    def api(self):
        return f"{self.endereco}/api/v1"

    # ------------------------------------------------------------ o que a tela pergunta
    def estado(self, atualiza=False):
        """A conta como a tela mostra. atualiza (a janela abriu): pergunta ao maisim.io quem é (o espaço, o plano) e se a chave
        ainda vale (no máximo a cada 3 s)."""
        if self.online:
            return {"disponivel": False}
        d = self._le()
        if d and atualiza and time.time() - self.visto > 3:
            d = self._eu(d) or self._le()
        p = self.pedido
        if d and p and not d.get("email"):          # a chave acabou de chegar e o /eu ainda responde: segue "esperando"
            d = None
        out = {"disponivel": True, "conectada": bool(d), "endereco": self.endereco, "aparelho": self.nome, "erro": self.erro}
        if d:
            out.update({k: d.get(k) for k in ("email", "plano", "usado", "limite", "so_leitura", *PLANO_NUVEM)})
            out["aparelho"] = d.get("aparelho") or self.nome
        if p and not (d and d.get("email")):
            out["andamento"] = {"codigo": p["codigo"], "url": p["url"], "endereco": p["endereco"],
                                "expira_em": max(0, int(p["expira"] - time.time()))}
        return out

    def _eu(self, d):
        try:
            eu = self._pede("GET", "/eu", chave=d["chave"])
        except ErroConta as e:
            if e.codigo == "chave_invalida":           # desconectado em Minha conta (ou Sair de todos os aparelhos)
                self._apaga()
                self.erro = "desconectado"
            return None
        except OSError:
            return None                                # sem internet: fica o que já sabíamos
        self.visto = time.time()
        d.update({"email": eu.get("email"), "plano": eu.get("plano"), "usado": eu.get("usado"), "limite": eu.get("limite"),
                  "so_leitura": bool(eu.get("so_leitura")), "aparelho": eu.get("aparelho") or d.get("aparelho"),
                  **{k: eu.get(k) for k in PLANO_NUVEM}})
        self._grava(d)
        return d

    # ------------------------------------------------------------ entrar, cancelar, sair
    def entra(self):
        """Pede um código ao maisim.io e fica perguntando pela aprovação em segundo plano."""
        if self.online:
            raise ErroConta("so_desktop")
        with self.trava:
            self.erro = ""
            try:
                r = self._pede("POST", "/aparelho/codigo", {"nome": self.nome})
            except ErroConta as e:                     # muitos pedidos, nuvem desligada…: o aviso na janela
                self.erro = e.codigo
                return self.estado()
            except OSError:
                self.erro = "sem_rede"
                return self.estado()
            if not CODIGO.match(str(r.get("codigo") or "")) or not str(r.get("codigo_aparelho") or "").startswith("msd_"):
                self.erro = "resposta"
                return self.estado()
            url = str(r.get("endereco_completo") or "")
            if not url.startswith(self.endereco + "/"):    # o link que a tela abre: só o do próprio maisim.io
                url = f"{self.endereco}/dispositivo?codigo={r['codigo']}"
            self.geracao += 1
            self.pedido = {"codigo": r["codigo"], "url": url, "endereco": f"{self.endereco}/dispositivo",
                           "segredo": r["codigo_aparelho"], "intervalo": max(2, min(30, int(r.get("intervalo") or 5))),
                           "expira": time.time() + max(60, min(3600, int(r.get("expira_em") or 900)))}
            lingua.thread(self._acompanha, self.geracao, nome="conta").start()
            return self.estado()

    def _acompanha(self, geracao):
        while geracao == self.geracao and self.pedido:
            p = self.pedido
            time.sleep(p["intervalo"])
            if geracao != self.geracao:
                return
            if time.time() > p["expira"]:
                self.pedido, self.erro = None, "expirado"
                return
            try:
                r = self._pede("POST", "/aparelho/chave", {"codigo_aparelho": p["segredo"]})
            except ErroConta as e:
                if e.codigo in ("aguardando", "devagar"):
                    continue
                if geracao == self.geracao:
                    self.pedido, self.erro = None, e.codigo if e.codigo in ("recusado", "expirado") else "falhou"
                return
            except OSError:
                continue                               # a internet caiu um instante: pergunta de novo
            if geracao != self.geracao:
                return
            if r.get("estado") == "pronto" and CHAVE.match(str(r.get("chave") or "")):
                d = {"chave": r["chave"], "aparelho": r.get("aparelho") or self.nome, "endereco": self.endereco, "desde": time.time()}
                self._grava(d)
                self._eu(d)                            # o e-mail e o espaço antes de a janela sair do "esperando"
                self.pedido, self.erro = None, ""
                return

    def perdeu(self):
        """A nuvem respondeu chave_invalida (desconectado em Minha conta): apaga a chave e avisa na janela."""
        self._apaga()
        self.erro = "desconectado"

    def cancela(self):
        self.geracao += 1
        self.pedido, self.erro = None, ""
        return self.estado()

    def sai(self):
        """Desliga a chave no maisim.io (se der: sem internet, apaga daqui e ela fica em Minha conta para Desconectar)."""
        d = self._le()
        if d:
            try:
                self._pede("POST", "/aparelho/sair", {}, chave=d["chave"])
            except (ErroConta, OSError):
                pass
        self._apaga()
        self.geracao += 1
        self.pedido, self.erro = None, ""
        return self.estado()

    def _apaga(self):
        try:
            self.arq.unlink()
        except FileNotFoundError:
            pass

    # ------------------------------------------------------------ a conversa com o maisim.io
    def _pede(self, metodo, caminho, corpo=None, chave=None):
        h = {"Accept": "application/json", "Accept-Language": lingua.atual(),
             "User-Agent": "MaiSim"}
        if corpo is not None:
            h["Content-Type"] = "application/json"
        if chave:
            h["Authorization"] = f"Bearer {chave}"
        req = urllib.request.Request(self.api() + caminho, data=json.dumps(corpo).encode() if corpo is not None else None,
                                     headers=h, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                j = json.loads(r.read() or b"{}")
                if r.status == 202:
                    raise ErroConta(j.get("estado") or "aguardando")
                return j
        except urllib.error.HTTPError as e:
            try:
                j = json.loads(e.read() or b"{}")
            except ValueError:
                j = {}
            raise ErroConta(str(j.get("erro") or f"http_{e.code}")) from None
        except ValueError:
            raise ErroConta("resposta") from None


class ErroConta(Exception):
    def __init__(self, codigo):
        super().__init__(codigo)
        self.codigo = codigo
