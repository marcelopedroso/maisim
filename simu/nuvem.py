"""A nuvem (maisim.cloud) no MaiSim online: os seus circuitos sincronizados sozinhos (o plano no repositório maisim-cloud,
docs/PLANO_MAISIM_CLOUD.md, seção 10; a API em maisim.io/api/v1).

No online, a nuvem é a verdade e o disco da máquina é a cópia de trabalho:
- ao ligar, o gateway passa o endereço e uma chave (nova a cada vez que a máquina liga, só desta pessoa; nunca a chave do
  armazém) e o MaiSim sincroniza tudo: baixa o que está mais novo na nuvem e envia o que só está aqui;
- ao salvar, envia aquele circuito em segundo plano;
- ao pausar, o gateway pede para enviar o que falta e espera.

O que viaja é sempre um .msd (msd.monta / msd.instala), só com o circuito (as rodadas ficam para depois). Nada é
sobrescrito sem que exista em outro lugar:
- envia só a partir da versão-base (If-Match). Se a nuvem mudou e o disco também, fica a daqui como versão nova, e a da
  nuvem continua no histórico dela (dá para restaurar no maisim.cloud);
- baixa por cima só quando o disco não mudou desde a base (o que está no disco já está na nuvem);
- um arquivo que sumiu do disco desce de novo. Só o "Apagar" do MaiSim apaga da nuvem, e lá vai para a lixeira de 30 dias.

O estado de cada circuito fica em MAISIM_DADOS/.nuvem/estado.json: {nome: {"id", "base", "sha"}}. "sha" é o SHA do
conjunto (o mesmo cálculo da nuvem: sha256 das linhas "<sufixo>:<sha256 do arquivo>" em ordem)."""
import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import arquivos
import lingua
import msd

RESERVADOS = msd.RESERVADOS                              # os nomes de aparelho do Windows (con, nul, com1…)


def sha_conjunto(arqs):
    """arqs: {sufixo: bytes} → o SHA do conjunto (igual ao da nuvem: o nome do circuito não entra)."""
    linhas = sorted(f"{s}:{hashlib.sha256(b).hexdigest()}" for s, b in arqs.items())
    return hashlib.sha256("\n".join(linhas).encode()).hexdigest()


def marca_de(codigo):
    """A marca de um circuito que não subiu: "espaco" (espaço cheio), "limite" (o plano grátis guarda até N circuitos) ou
    "erro" (tenta de novo)."""
    return {"espaco_cheio": "espaco", "limite_circuitos": "limite"}.get(codigo, "erro")


class ErroNuvem(Exception):
    def __init__(self, codigo, texto="", extra=None):
        super().__init__(f"{codigo}: {texto}")
        self.codigo, self.texto, self.extra = codigo, texto, extra or {}


class Nuvem:
    def __init__(self, salvos, rodadas, dados, aberto=lambda: None, apaga_local=None, modelo_de=None):
        """salvos: a pasta dos circuitos; rodadas: a das rodadas; dados: MAISIM_DADOS; aberto() → o nome do circuito aberto
        no editor (ou None); apaga_local(nome): manda o circuito para a .lixeira local; modelo_de: o relativo() do servidor."""
        self.salvos, self.rodadas = Path(salvos), Path(rodadas)
        self.arq_estado = Path(dados) / ".nuvem" / "estado.json"
        self.aberto, self.apaga_local, self.modelo_de = aberto, apaga_local, modelo_de
        self.api = self.chave = None
        self.trava = threading.RLock()            # uma sincronização de cada vez
        self.disco = threading.RLock()            # instalar um baixado e o Apagar do MaiSim não se cruzam (o servidor a usa)
        self.fila, self.apagar, self.enviando = set(), set(), set()
        self.baixar = set()                       # esperavam o circuito aberto fechar (a marca ↓): descem agora
        self.marcas = {}                          # nome → "erro" | "espaco" | "limite" | "aberto" (o que deu errado da última vez)
        self.acorda = threading.Event()
        self.ultima, self.trabalhador = None, None

    # ------------------------------------------------------------ ligar
    @property
    def ligada(self):
        return bool(self.api and self.chave)

    def liga(self, api, chave):
        """O gateway passou o endereço e a chave: sincroniza tudo (devolve o resumo) e fica atenta ao salvar."""
        self.api, self.chave = str(api).rstrip("/"), str(chave)
        if self.trabalhador is None:
            self.trabalhador = lingua.thread(self._laco, nome="nuvem")
            self.trabalhador.start()
        return self.sincroniza()

    # ------------------------------------------------------------ o que a tela pergunta
    def marca(self, nome):
        """A marca de um circuito na lista: "ok" (na nuvem, igual), "enviando", "pendente" (mudou e ainda não foi),
        "espaco" (não coube), "limite" (o limite de circuitos do plano grátis), "erro" (tenta de novo ao salvar), "aberto" (chegou versão nova; troca ao fechar) ou None."""
        if not self.ligada:
            return None
        if nome in self.fila or nome in self.enviando:
            return "enviando"
        if nome in self.marcas:
            return self.marcas[nome]
        e = self._estado().get(nome)
        arqs = self._local(nome)
        if e and arqs is not None and sha_conjunto(arqs) == e.get("sha"):
            return "ok"
        return "pendente"

    # ------------------------------------------------------------ o que o servidor avisa
    def agenda(self, nome):
        """Um circuito foi salvo: vai para a nuvem em segundo plano (alguns segundos depois: salvamentos seguidos viram um)."""
        if self.ligada and msd.NOME.match(nome or ""):
            self.marcas.pop(nome, None)
            self.fila.add(nome)
            self.acorda.set()

    def apaga(self, nome):
        """O "Apagar" do MaiSim: na nuvem, vai para a lixeira (30 dias). O servidor chama antes de tirar o arquivo do disco,
        com a trava do disco: uma sincronização no meio não o baixa de volta."""
        if self.ligada and msd.NOME.match(nome or ""):
            with self.disco:
                self.fila.discard(nome)
                self.baixar.discard(nome)
                self.apagar.add(nome)
            self.acorda.set()

    def solta(self):
        """O circuito aberto no editor mudou (fechou, abriu outro): o que esperava por ele (a marca ↓) desce agora."""
        if not self.ligada:
            return
        agora = self.aberto()
        for nome, m in list(self.marcas.items()):
            if m == "aberto" and nome != agora:
                self.baixar.add(nome)
        if self.baixar:
            self.acorda.set()

    def _laco(self):
        while True:
            self.acorda.wait()
            time.sleep(1.5)                           # salvamentos seguidos (o circuito, o scope) viram um envio só
            self.acorda.clear()
            try:
                with self.trava:
                    self._apaga_pendentes(self._estado())
                    while self.fila:
                        nome = self.fila.pop()
                        self.enviando.add(nome)
                        try:
                            self._sincroniza_um(nome)
                        finally:
                            self.enviando.discard(nome)
                    while self.baixar:
                        self._sincroniza_um(self.baixar.pop(), so_envia=False)
            except Exception as e:  # noqa: BLE001 — a nuvem nunca derruba o MaiSim; tenta de novo no próximo salvar
                print(f"nuvem: {e}", flush=True)

    # ------------------------------------------------------------ sincronizar
    def sincroniza(self):
        """Tudo: os apagados, depois cada circuito daqui e da nuvem. Devolve o resumo (o gateway o registra)."""
        if not self.ligada:
            return {"ligada": False}
        with self.trava:
            resumo = {"enviados": [], "baixados": [], "apagados": [], "falhas": [], "conflitos": []}
            estado = self._estado()
            self.fila.clear()
            self.baixar.clear()
            resumo["apagados"] += self._apaga_pendentes(estado)
            nuvem = {c["nome"].lower(): c for c in self._lista()}
            lixo = {c["id"]: c for c in self._lista(lixeira=True)}
            nomes = {n for n in self._locais()} | {c["nome"] for c in nuvem.values()}
            for nome in sorted(nomes, key=str.lower):
                try:
                    self._um(nome, nuvem.get(nome.lower()), lixo, estado, resumo)
                    if self.marcas.get(nome) in ("erro", "espaco", "limite"):
                        self.marcas.pop(nome, None)
                except ErroNuvem as e:
                    self.marcas[nome] = marca_de(e.codigo)
                    resumo["falhas"].append({"nome": nome, "erro": e.codigo, "texto": e.texto[:200]})
            self._grava_estado(estado)
            self.ultima = time.time()
            return resumo

    def _sincroniza_um(self, nome, so_envia=True):
        """Depois de salvar: só este circuito (a lista da nuvem, um pedido, e o envio). so_envia=False: também desce (o
        circuito aberto que fechou)."""
        estado = self._estado()
        resumo = {"enviados": [], "baixados": [], "apagados": [], "falhas": [], "conflitos": []}
        try:
            nuvem = {c["nome"].lower(): c for c in self._lista()}
            self._um(nome, nuvem.get(nome.lower()), None, estado, resumo, so_envia=so_envia)
            self.marcas.pop(nome, None)
        except ErroNuvem as e:
            self.marcas[nome] = marca_de(e.codigo)
        self._grava_estado(estado)
        return resumo

    def _um(self, nome, c, lixo, estado, resumo, so_envia=False):
        if nome in self.apagar:                       # apagado aqui e ainda não na nuvem: nem desce nem sobe
            return
        e = estado.get(nome)
        arqs = self._local(nome)
        if arqs is None:                              # não está no disco: desce (no online, sumir não é apagar)
            if c and not so_envia:
                self._baixa(c, estado, resumo)
            return
        sha = sha_conjunto(arqs)
        if c is None:
            if e and lixo is not None and e.get("id") in lixo:      # apagado na nuvem (no maisim.cloud)
                if sha == e.get("sha") and self.apaga_local:       # e sem mudança aqui: sai daqui também (para a .lixeira)
                    self.apaga_local(nome)
                    estado.pop(nome, None)
                    resumo["apagados"].append(nome)
                    return
                self._pede("POST", f"/circuitos/{e['id']}/restaurar")   # mudou aqui: volta da lixeira e recebe esta
                cur = self._pede("GET", f"/circuitos/{e['id']}")
                self._envia(nome, arqs, e["id"], cur["versao"], estado, resumo)
                return
            if e and lixo is None:                    # depois de salvar, sem a lixeira na mão: talvez esteja nela
                try:
                    cur = self._pede("GET", f"/circuitos/{e['id']}")
                    if cur.get("apagado_em"):
                        self._pede("POST", f"/circuitos/{e['id']}/restaurar")
                        self._envia(nome, arqs, e["id"], cur["versao"], estado, resumo)
                        return
                except ErroNuvem as x:
                    if x.codigo != "nao_achado":
                        raise
            self._cria(nome, arqs, estado, resumo)
            return
        if c["sha"] == sha:                           # igual dos dois lados: só anota
            estado[nome] = {"id": c["id"], "base": c["versao"], "sha": sha}
            return
        mesmo = bool(e) and e.get("id") == c["id"]
        mudou_aqui = not mesmo or sha != e.get("sha")
        mudou_la = not mesmo or c["versao"] != e.get("base")
        if not mudou_aqui and mudou_la:
            if not so_envia:
                self._baixa(c, estado, resumo)
            return
        if mesmo and mudou_la:
            resumo["conflitos"].append(nome)          # os dois mudaram: fica a daqui; a da nuvem segue no histórico
        self._envia(nome, arqs, c["id"], c["versao"], estado, resumo)

    def _apaga_pendentes(self, estado):
        feitos = []
        for nome in sorted(self.apagar):
            e = estado.get(nome)
            if e:
                try:
                    self._pede("DELETE", f"/circuitos/{e['id']}")
                except ErroNuvem as x:
                    if x.codigo != "nao_achado":
                        continue                       # tenta de novo na próxima
                estado.pop(nome, None)
                feitos.append(nome)
            self.apagar.discard(nome)
        if feitos:
            self._grava_estado(estado)
        return feitos

    # ------------------------------------------------------------ enviar e baixar
    def _msd(self, nome, arqs):
        """O .msd do circuito daqui. Um que não se empacota (ValueError: o .ipes grande demais, um nome inválido) é uma
        falha deste circuito (ErroNuvem), não da sincronização: os outros seguem."""
        try:
            dados, _ = msd.monta(nome, arqs[".ipes"], {s: b for s, b in arqs.items() if s != ".ipes"}, autor="")
        except ValueError as x:
            raise ErroNuvem("msd_invalido", str(x))
        return dados

    def _cria(self, nome, arqs, estado, resumo):
        try:
            r = self._pede("POST", "/circuitos", self._msd(nome, arqs))
        except ErroNuvem as x:
            if x.codigo != "nome_existe" or not x.extra.get("id"):
                raise
            if x.extra.get("igual"):                  # o mesmo conteúdo já está lá: liga
                estado[nome] = {"id": x.extra["id"], "base": x.extra["versao"], "sha": sha_conjunto(arqs)}
                return
            self._envia(nome, arqs, x.extra["id"], x.extra["versao"], estado, resumo)   # fica a daqui; a de lá no histórico
            return
        estado[nome] = {"id": r["id"], "base": r["versao"], "sha": r["sha"]}
        resumo["enviados"].append(nome)

    def _envia(self, nome, arqs, cid, base, estado, resumo, tentativa=0):
        try:
            r = self._pede("PUT", f"/circuitos/{cid}", self._msd(nome, arqs), {"If-Match": str(base)})
        except ErroNuvem as x:
            if x.codigo == "conflito" and tentativa == 0 and isinstance(x.extra.get("atual"), int):
                resumo["conflitos"].append(nome)      # outro mandou no meio: fica a daqui, a outra no histórico
                return self._envia(nome, arqs, cid, x.extra["atual"], estado, resumo, 1)
            raise
        estado[nome] = {"id": cid, "base": r["versao"], "sha": r["sha"]}
        if not r.get("sem_mudanca"):
            resumo["enviados"].append(nome)

    def _baixa(self, c, estado, resumo):
        nome = c["nome"]
        if self.aberto() == nome:                     # aberto no editor: troca quando fechar (a próxima sincronização)
            self.marcas[nome] = "aberto"
            return
        antes = self._local(nome)                     # o que está no disco agora (o que a decisão de baixar viu)
        dados = self._pede("GET", f"/circuitos/{c['id']}/versoes/{c['versao']}.msd", bruto=True)
        with self.disco:                              # conferido e instalado sem um Apagar no meio
            if nome in self.apagar:
                return                                # apagado enquanto baixava: não volta
            agora = self._local(nome)
            if (antes is None) != (agora is None) or (agora is not None and sha_conjunto(agora) != sha_conjunto(antes)) \
                    or self.aberto() == nome:
                self.marcas[nome] = "aberto" if self.aberto() == nome else self.marcas.get(nome, "pendente")
                return                                # salvo (ou aberto) enquanto baixava: não troca; a próxima resolve
            try:
                msd.instala(dados, self.salvos, self.rodadas, nome=nome, rodadas=[], substituir=True, modelo_de=self.modelo_de)
            except ValueError as x:
                raise ErroNuvem("msd_invalido", str(x))
        arqs = self._local(nome) or {}
        estado[nome] = {"id": c["id"], "base": c["versao"], "sha": sha_conjunto(arqs)}
        self.marcas.pop(nome, None)
        resumo["baixados"].append(nome)

    # ------------------------------------------------------------ o disco
    def _locais(self):
        return [f.stem for f in sorted(self.salvos.glob("*.ipes"))
                if msd.NOME.match(f.stem) and f.stem.lower() not in RESERVADOS and f.is_file()]

    def _local(self, nome):
        ipes = self.salvos / f"{nome}.ipes"
        try:
            arqs = {".ipes": ipes.read_bytes()}
        except OSError:
            return None
        for s in msd.IRMAOS:
            try:
                arqs[s] = (self.salvos / f"{nome}{s}").read_bytes()
            except OSError:
                pass
        return arqs

    def _estado(self):
        try:
            d = json.loads(self.arq_estado.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _grava_estado(self, estado):
        self.arq_estado.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arq_estado.with_name(self.arq_estado.name + ".tmp")
        tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
        arquivos.troca(tmp, self.arq_estado)   # inteiro ou nada; no Windows, tenta de novo se alguém estiver lendo

    # ------------------------------------------------------------ a API
    def _lista(self, lixeira=False):
        """Os circuitos da nuvem; só os de nome válido (o nome vira caminho no disco: o mesmo do Salvar, sem os reservados)."""
        return separa_nomes(self._pede("GET", "/circuitos" + ("?lixeira=1" if lixeira else "")).get("circuitos", []))[0]

    def _pede(self, metodo, caminho, corpo=None, cabecalhos=None, bruto=False, prazo=60):
        if not self.ligada:
            raise ErroNuvem("desligada")
        return pede(self.api, self.chave, metodo, caminho, corpo, cabecalhos, bruto, prazo)


def nome_valido(c):
    """Um circuito da lista da nuvem com um nome que vira arquivo aqui: o mesmo do Salvar e nenhum nome de aparelho do Windows
    (em todo sistema: o circuito anda entre o Linux e o Windows)."""
    return isinstance(c, dict) and isinstance(c.get("nome"), str) and bool(msd.NOME.match(c["nome"])) \
        and c["nome"].lower() not in RESERVADOS


def separa_nomes(cs):
    """(os circuitos de nome válido, os nomes dos outros — só para mostrar, cortados). Um nome que não vira arquivo aqui
    não entra na sincronização; o painel da nuvem do desktop o mostra à parte, para a pessoa saber que ele ficou lá."""
    cs = cs if isinstance(cs, list) else []
    fora = [str(c.get("nome"))[:120] for c in cs if isinstance(c, dict) and not nome_valido(c) and c.get("nome")]
    return [c for c in cs if nome_valido(c)], fora[:50]


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    """Um redirecionamento vira erro (http_3xx): o urllib o seguiria levando a chave do aparelho (Authorization) junto,
    mesmo para outro endereço."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def pede(api, chave, metodo, caminho, corpo=None, cabecalhos=None, bruto=False, prazo=60):
    """Um pedido à API (pelo proxy da máquina: o urllib usa o HTTPS_PROXY sozinho). Erro → ErroNuvem(código)."""
    if not (api and chave):
        raise ErroNuvem("desligada")
    h = {"Authorization": f"Bearer {chave}", "User-Agent": "MaiSim", "Accept-Language": lingua.atual()}
    if corpo is not None:
        h["Content-Type"] = "application/zip"
    req = urllib.request.Request(str(api).rstrip("/") + caminho, data=corpo, method=metodo, headers={**h, **(cabecalhos or {})})
    try:
        with urllib.request.build_opener(SemRedirecionar).open(req, timeout=prazo) as r:   # o proxy da máquina continua
            dados = r.read()
        if bruto:
            return dados
        return json.loads(dados or b"{}")
    except urllib.error.HTTPError as x:
        try:
            d = json.loads(x.read() or b"{}")
        except ValueError:
            d = {}
        raise ErroNuvem(d.get("erro") or f"http_{x.code}", d.get("texto") or "", d)
    except (urllib.error.URLError, OSError, ValueError) as x:
        raise ErroNuvem("rede", str(x))
