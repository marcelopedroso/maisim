"""Compartilhados comigo: os circuitos que outras pessoas compartilharam com quem usa este MaiSim, no PC, no celular e no
online, pela API v1 do maisim.io (GET /compartilhados; o plano no repositório maisim-cloud, PLANO_MAISIM_CLOUD.md §11.5).

Cada um fica na sua pasta, fora dos seus circuitos: MAISIM_DADOS/compartilhados/<id>/<nome>.ipes, com os de ao lado.
Assim o buck que a Ana compartilhou nunca se confunde com um buck seu: a sincronização dos seus (nuvem.py e
nuvem_desktop.py, pelo nome, só em circuitos/) nem olha esta pasta, e aqui tudo é pelo id. O estado fica em
MAISIM_DADOS/.nuvem/compartilhados.json: {id: {"nome", "dono", "papel", "base", "sha"}} ("sha": o do conjunto, o mesmo
cálculo da nuvem, nuvem.sha_conjunto).

- Pode ver: abre e simula; salvar vira uma cópia nos seus circuitos (o Salvar como do editor). O original nunca muda.
- Pode editar: salva no lugar e envia a versão para o circuito do dono (PUT com If-Match): no online, ao salvar; no PC,
  pelo painel Nuvem. Num conflito (o dono, ou outra pessoa, mudou depois), nada se sobrescreve: a pessoa escolhe ficar
  com a sua (vira a versão nova; a outra fica no histórico), com a da nuvem (a sua vai para a .lixeira desta pasta) ou com
  as duas (a sua vira uma cópia nos seus circuitos).
- Tirado o acesso: a cópia daqui continua ("só aqui"); dá para salvar uma cópia nos seus ou tirar daqui.
- Nunca troca o arquivo aberto no editor: baixa quando ele fechar (a próxima vez que abrir)."""
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

import msd
from caminhos import dentro_de
from nuvem import ErroNuvem, pede, sha_conjunto

ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")           # o id da nuvem (o gateway usa uuid4().hex)
FORA = ("rede", "desligada", "muitos_pedidos", "nao_achado", "http_404", "http_502", "http_503")   # sem a lista: mostra o que está aqui
ESCOLHAS = ("minha", "nuvem", "duas")


class Compartilhados:
    def __init__(self, pasta, salvos, rodadas, dados, credencial, aberto=lambda: None, modelo_de=None, copiou=None):
        """pasta: MAISIM_DADOS/compartilhados; salvos: os seus circuitos (para onde vai uma cópia); credencial() → (api,
        chave) ou (None, None); aberto() → o Path (resolvido) do circuito aberto no editor, ou None; modelo_de(Path) → o
        caminho como a página o usa (o relativo() do servidor); copiou(Path): uma cópia entrou nos seus circuitos (no
        online, ela sobe como sua)."""
        self.pasta, self.salvos, self.rodadas = Path(pasta), Path(salvos), Path(rodadas)
        self.arq_estado = Path(dados) / ".nuvem" / "compartilhados.json"
        self.credencial, self.aberto = credencial, aberto
        self.modelo_de = modelo_de or (lambda p: str(p))
        self.copiou = copiou or (lambda p: None)
        self.trava = threading.RLock()              # um pedido de cada vez (baixar, enviar, resolver)
        self.marcas = {}                             # id → "enviando" | "conflito" | "erro" | "espaco" (o último envio)

    # ------------------------------------------------------------ o que a tela pede
    @property
    def disponivel(self):
        api, chave = self.credencial()
        return bool(api and chave)

    def lista(self):
        """Os compartilhados com esta conta: os da nuvem (com o que já desceu) e os que só estão aqui (o acesso foi
        tirado, ou sem rede). Cada um: id, nome, dono, papel, estado, versao, data, tamanho, arq (o arquivo daqui, se
        desceu), aberto, marca. estado: so_la (ainda não desceu), igual, mudou_la (versão nova lá), mudou_aqui (Pode
        editar: salvo aqui e não enviado), conflito (os dois), so_aqui (o acesso foi tirado) ou fora (sem rede)."""
        with self.trava:
            est = self._estado()
            fora, nuvem = None, None
            try:
                nuvem = self._pede("GET", "/compartilhados").get("circuitos", [])
            except ErroNuvem as x:
                if x.codigo not in FORA:
                    raise
                fora = x.codigo
            itens, vistos, mudou = [], set(), False
            for c in nuvem or []:
                cid, nome = str(c.get("id") or ""), str(c.get("nome") or "")
                if not ID.match(cid) or not msd.NOME.match(nome) or cid in vistos:
                    continue
                vistos.add(cid)
                info = {"nome": nome, "dono": str(c.get("dono") or ""), "papel": "editar" if c.get("papel") == "editar" else "ver"}
                e = est.get(cid)
                if e and any(e.get(k) != v for k, v in info.items()):        # o papel mudou (o dono trocou, ou o plano dele)
                    e.update(info)
                    mudou = True
                itens.append(self._item(cid, info, e, c))
            for cid, e in list(est.items()):
                if cid in vistos or not ID.match(cid):
                    continue
                if self._local(cid, e.get("nome")) is None:
                    if nuvem is not None:                  # não está lá nem aqui: sai do estado
                        del est[cid]
                        mudou = True
                    continue
                itens.append(self._item(cid, e, e, None, "fora" if nuvem is None else "so_aqui"))
            if mudou:
                self._grava(est)
        return {"disponivel": True, "fora": fora, "circuitos": itens}

    def abre(self, cid):
        """Abrir: se a nuvem tem uma versão mais nova e aqui nada mudou, ela desce para a pasta dele; devolve o arquivo
        para o editor abrir ({"arq", "baixou"}; "espera": a versão nova espera o editor fechar este circuito). Sem rede, ou sem acesso, abre o que está aqui (se está)."""
        if not ID.match(str(cid)):
            raise ErroNuvem("nao_achado")
        with self.trava:
            est = self._estado()
            e = est.get(cid)
            try:
                c = self._pede("GET", f"/circuitos/{cid}")
            except ErroNuvem as x:
                if e and self._local(cid, e.get("nome")) is not None and x.codigo in FORA:
                    return {"arq": self.modelo_de(self._arq(cid, e["nome"])), "baixou": False}
                raise
            if c.get("papel") not in ("ver", "editar") or not msd.NOME.match(str(c.get("nome") or "")):
                raise ErroNuvem("nao_achado")              # um circuito seu (sem papel) não é aberto como compartilhado
            info = {"nome": c["nome"], "dono": str(c.get("dono") or ""), "papel": c["papel"]}
            arqs = self._local(cid, info["nome"]) if e else None
            f = self._arq(cid, info["nome"])
            baixar = arqs is None or (int(c.get("versao") or 0) > int(e.get("base") or 0) and sha_conjunto(arqs) == e.get("sha"))
            espera = bool(baixar and self._esta_aberto(f))
            if espera:
                baixar = False                             # aberto no editor: desce quando ele fechar (abrir de novo)
            if baixar:
                self._baixa(cid, c, est, info)
            else:
                est[cid] = {**(e or {"base": 0, "sha": ""}), **info}
                self._grava(est)
            return {"arq": self.modelo_de(f), "baixou": baixar, **({"espera": True} if espera else {})}

    def remove(self, cid):
        """Tirar daqui: a pasta dele vai para a .lixeira desta pasta (não some). Não mexe na nuvem."""
        with self.trava:
            est = self._estado()
            e = est.get(cid)
            if not ID.match(str(cid)) or not e:
                raise ErroNuvem("nao_achado")
            if self._esta_aberto(self._arq(cid, e.get("nome"))):
                raise ErroNuvem("aberto")
            self._para_lixeira(cid)
            del est[cid]
            self._grava(est)
            self.marcas.pop(cid, None)
        return {"removido": cid}

    def info(self, arq):
        """{id, nome, dono, papel} do circuito deste arquivo, se ele é um compartilhado (está em <pasta>/<id>/); senão None."""
        try:
            f = dentro_de(arq, self.pasta)
            if f is None or str(f.parent.parent) != os.path.realpath(self.pasta) or f.suffix != ".ipes":
                return None
        except (OSError, ValueError, TypeError):
            return None
        cid = f.parent.name
        e = self._estado().get(cid)
        if not e or e.get("nome") != f.stem:
            return None
        return {"id": cid, "nome": e["nome"], "dono": e.get("dono", ""), "papel": e.get("papel", "ver"), "marca": self.marcas.get(cid)}

    # ------------------------------------------------------------ Pode editar: enviar ao dono
    def envia(self, cid, base=None):
        """Manda o que está aqui como versão nova no circuito do dono, a partir da base (If-Match). Igual ao da última vez:
        nada. 409 conflito: nada se sobrescreve (a marca "conflito"; a pessoa escolhe em resolve). 403 so_ver: o papel
        mudou (o dono trocou, ou voltou ao grátis): fica Pode ver. Devolve {"enviado", "versao"}."""
        with self.trava:
            est = self._estado()
            e = est.get(cid)
            arqs = self._local(cid, e.get("nome")) if e else None
            if not ID.match(str(cid)) or arqs is None:
                raise ErroNuvem("nao_achado")
            if base is None and sha_conjunto(arqs) == e.get("sha"):
                return {"enviado": False, "versao": e.get("base")}
            self.marcas[cid] = "enviando"
            try:
                corpo, _ = msd.monta(e["nome"], arqs[".ipes"], {s: b for s, b in arqs.items() if s != ".ipes"}, autor="")
                r = self._pede("PUT", f"/circuitos/{cid}", corpo, {"If-Match": str(base if base is not None else e.get("base") or 0)})
            except ErroNuvem as x:
                if x.codigo == "so_ver":
                    e["papel"] = "ver"
                    self._grava(est)
                self.marcas[cid] = {"conflito": "conflito", "espaco_cheio": "espaco", "so_ver": "so_ver"}.get(x.codigo, "erro")
                raise
            e.update(base=r["versao"], sha=r.get("sha") or sha_conjunto(arqs))
            self._grava(est)
            self.marcas.pop(cid, None)
            return {"enviado": not r.get("sem_mudanca"), "versao": r["versao"]}

    def resolve(self, cid, escolha):
        """O conflito (mudou aqui e lá): "minha" (a daqui vira a versão nova; a de lá fica no histórico), "nuvem" (a daqui
        vai para a .lixeira desta pasta e a de lá desce) ou "duas" (a daqui vira uma cópia nos seus circuitos, <nome>_copia,
        e a de lá desce). O circuito aberto no editor não é trocado: a página o fecha antes e abre de novo depois."""
        if escolha not in ESCOLHAS:
            raise ErroNuvem("escolha_invalida")
        with self.trava:
            est = self._estado()
            e = est.get(cid)
            arqs = self._local(cid, e.get("nome")) if e else None
            if not ID.match(str(cid)) or arqs is None:
                raise ErroNuvem("nao_achado")
            c = self._pede("GET", f"/circuitos/{cid}")
            if escolha == "minha":
                return {**self.envia(cid, base=int(c.get("versao") or 0)), "arq": self.modelo_de(self._arq(cid, e["nome"]))}
            if self._esta_aberto(self._arq(cid, e["nome"])):
                raise ErroNuvem("aberto")
            copia = None
            if escolha == "duas":
                copia = self._copia(e["nome"], arqs)
                self.copiou(copia)
            else:
                self._para_lixeira(cid)
            info = {"nome": c["nome"], "dono": str(c.get("dono") or ""), "papel": "editar" if c.get("papel") == "editar" else "ver"}
            self._baixa(cid, c, est, info)
            self.marcas.pop(cid, None)
            return {"arq": self.modelo_de(self._arq(cid, info["nome"])), "copia": self.modelo_de(copia) if copia else None}

    def envia_pendentes(self):
        """Antes da máquina do online desligar: os Pode editar salvos aqui e não enviados vão agora (um conflito fica para
        a pessoa decidir). Devolve {"enviados": [nomes], "falhas": [nomes]}."""
        r = {"enviados": [], "falhas": []}
        if not self.disponivel:
            return r
        for cid, e in list(self._estado().items()):
            if e.get("papel") != "editar" or self.marcas.get(cid) == "conflito":
                continue
            arqs = self._local(cid, e.get("nome"))
            if arqs is None or sha_conjunto(arqs) == e.get("sha"):
                continue
            try:
                if self.envia(cid).get("enviado"):
                    r["enviados"].append(e["nome"])
            except ErroNuvem:
                r["falhas"].append(e["nome"])
        return r

    # ------------------------------------------------------------ por dentro
    def _item(self, cid, info, e, c, sem=None):
        nome = info["nome"]
        arqs = self._local(cid, nome) if e else None
        mudou_aqui = bool(arqs is not None and sha_conjunto(arqs) != e.get("sha"))
        if c is None:
            estado = sem
        elif arqs is None:
            estado = "so_la"
        elif int(c.get("versao") or 0) > int(e.get("base") or 0):
            estado = "conflito" if mudou_aqui else "mudou_la"
        else:
            estado = "mudou_aqui" if mudou_aqui else "igual"
        f = self._arq(cid, nome)
        try:
            data_local = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(f.stat().st_mtime)) if arqs is not None else None
        except OSError:
            data_local = None
        return {"id": cid, "nome": nome, "dono": info.get("dono", ""), "papel": info.get("papel", "ver"), "estado": estado,
                "versao": (c or {}).get("versao"), "data": (c or {}).get("data"), "tamanho": (c or {}).get("tamanho"),
                "arq": self.modelo_de(f) if arqs is not None else None, "data_local": data_local,
                "aberto": arqs is not None and self._esta_aberto(f), "marca": self.marcas.get(cid)}

    def _baixa(self, cid, c, est, info):
        dados = self._pede("GET", f"/circuitos/{cid}/versoes/{int(c['versao'])}.msd", bruto=True)
        try:
            d = self._dir(cid)
            if d is None:
                raise ErroNuvem("nao_achado")
            msd.instala(dados, d, self.rodadas, nome=info["nome"], rodadas=[], substituir=True, modelo_de=self.modelo_de)
        except ValueError as x:
            raise ErroNuvem("msd_invalido", str(x))
        arqs = self._local(cid, info["nome"]) or {}
        est[cid] = {**info, "base": int(c["versao"]), "sha": sha_conjunto(arqs)}
        self._grava(est)

    def _copia(self, nome, arqs):
        """A daqui vira um circuito seu, num nome livre (buck_copia, buck_copia2…)."""
        self.salvos.mkdir(parents=True, exist_ok=True)
        novo, i = f"{nome[:54]}_copia", 2
        while msd.ocupado(self.salvos, novo):
            novo, i = f"{nome[:54 - len(str(i))]}_copia{i}", i + 1
        for s, b in arqs.items():
            (self.salvos / f"{novo}{s}").write_bytes(b)
        return self.salvos / f"{novo}.ipes"

    def _dir(self, cid):
        """A pasta de um circuito: só um id válido e só dentro desta pasta (o id vem do pedido). dentro_de: o realpath +
        startswith, a forma que o CodeQL reconhece (py/path-injection); o caminho usado depois é o conferido."""
        if not ID.match(str(cid)):
            return None
        return dentro_de(self.pasta / str(cid), self.pasta)

    def _para_lixeira(self, cid):
        origem = self._dir(cid)
        if origem is not None and origem.is_dir():
            lixo = origem.parent / ".lixeira"
            lixo.mkdir(parents=True, exist_ok=True)
            shutil.move(str(origem), str(lixo / f"{origem.name}_{time.strftime('%Y%m%d-%H%M%S')}"))

    def _arq(self, cid, nome):
        """O arquivo como a página o mostra (para abrir e comparar; a leitura e a escrita passam por _dir)."""
        return self.pasta / cid / f"{nome}.ipes"

    def _esta_aberto(self, f):
        try:
            a = self.aberto()
            return bool(a) and os.path.realpath(a) == os.path.realpath(f)
        except (OSError, ValueError):
            return False

    def _local(self, cid, nome):
        if not msd.NOME.match(str(nome or "")):
            return None
        d = self._dir(cid)
        if d is None:
            return None
        try:
            arqs = {".ipes": (d / f"{nome}.ipes").read_bytes()}
        except OSError:
            return None
        for s in msd.IRMAOS:
            try:
                arqs[s] = (d / f"{nome}{s}").read_bytes()
            except OSError:
                pass
        return arqs

    def _pede(self, *a, **k):
        api, chave = self.credencial()
        return pede(api, chave, *a, **k)

    def _estado(self):
        try:
            d = json.loads(self.arq_estado.read_text(encoding="utf-8"))
            return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _grava(self, est):
        self.arq_estado.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arq_estado.with_name(self.arq_estado.name + ".tmp")
        tmp.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
        for i in range(20):                            # inteiro ou nada (no Windows, um leitor no mesmo instante: de novo)
            try:
                os.replace(tmp, self.arq_estado)
                break
            except PermissionError:
                if os.name != "nt" or i == 19:
                    raise
                time.sleep(0.05)
