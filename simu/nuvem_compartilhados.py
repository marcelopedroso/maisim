"""Compartilhados comigo: os circuitos que outras pessoas compartilharam com quem usa este MaiSim, no PC, no celular e no
online, pela API v1 do maisim.io (GET /compartilhados; o plano no repositório maisim-cloud, PLANO_MAISIM_CLOUD.md §11.5).

Cada um fica na sua pasta, fora dos seus circuitos: MAISIM_DADOS/compartilhados/<id>/<nome>.ipes, com os de ao lado.
Assim o buck que a Ana compartilhou nunca se confunde com um buck seu: a sincronização dos seus (nuvem.py e
nuvem_desktop.py, pelo nome, só em circuitos/) nem olha esta pasta, e aqui tudo é pelo id. O estado fica em
MAISIM_DADOS/.nuvem/compartilhados.json: {id: {"nome", "dono", "papel", "base", "sha", "conta"}} ("sha": o do conjunto, o
mesmo cálculo da nuvem, nuvem.sha_conjunto; "conta": o e-mail de quem o abriu neste PC; "confiados": {conta: [digitais]}, o
código de controle que cada conta disse que pode rodar neste computador, origem/confiado/confia). Em
MAISIM_DADOS/.nuvem/controle_de_fora.json: {conta: {digital: dono}}, o código de outra pessoa ainda não confirmado (o que
desceu, o que abriu daqui), para a pergunta seguir o conteúdo aonde ele for (de_fora/anota_de_fora).

A pasta e o estado são do PC, e no PC dá para sair de uma conta e entrar com outra (por_conta). Lá, uma cópia é da conta
que a abriu: a de outra conta deste PC e um circuito da própria conta (que nunca é "compartilhado comigo") ficam no disco,
mas não aparecem na lista, não são um compartilhado no editor (abrem só para ler: salvar vira Salvar como) e não são
enviadas nem tiradas com a conta de agora. Se a nuvem diz que o circuito também está compartilhado com a conta de agora, a
cópia passa a ser dela, mas só se não tem nada que a outra conta salvou aqui e não enviou (o sha daqui é o anotado): com
isso, a da outra conta fica dela, a conta de agora vê o circuito só da nuvem, e Abrir é recusado (outra_conta: baixar
seria na mesma pasta, por cima). Uma cópia de antes de a conta ser anotada (as primeiras versões de teste) só passa a ser
de uma conta quando a nuvem diz que o circuito está compartilhado com ela (a lista a anota então): sem isso (sem rede, ou o
acesso já tirado) ela fica no disco, sem aparecer, porque poderia ser de outra conta deste PC, e de alguém com quem o
circuito nunca foi compartilhado. Cada operação lê a conta uma vez só, no começo
(a chave e o e-mail juntos): o que uma conta pediu nunca é anotado para a outra. No online, a sessão é de uma conta só:
nada a separar.

- Pode ver: abre e simula; salvar vira uma cópia nos seus circuitos (o Salvar como do editor). O original nunca muda.
- Pode editar: salva no lugar e envia a versão para o circuito do dono (PUT com If-Match): no online, ao salvar; no PC,
  pelo painel Nuvem. Num conflito (o dono, ou outra pessoa, mudou depois), nada se sobrescreve: a pessoa escolhe ficar
  com a sua (vira a versão nova; a outra fica no histórico), com a da nuvem (a sua vai para a .lixeira desta pasta) ou com
  as duas (a sua vira uma cópia nos seus circuitos).
- Tirado o acesso: a cópia daqui continua ("só aqui"); dá para salvar uma cópia nos seus ou tirar daqui.
- Nunca troca o arquivo aberto no editor: baixa quando ele fechar (a próxima vez que abrir).
- O código de controle de um compartilhado roda neste computador, com as permissões de quem usa o MaiSim: antes da primeira
  vez de cada versão dele, a pessoa confirma (o servidor recusa com "confirmar_controle"; ver confere_de_fora no
  servidor.py). A confirmação fica no registro do circuito, por conta (a digital do conteúdo: outra versão pergunta de
  novo); uma cópia sem registro (de antes, na .lixeira) fica confirmada só enquanto o MaiSim está aberto. A pergunta segue o
  conteúdo, não a pasta: o "Salvar uma cópia", o "as duas" do conflito e o .msd exportado daqui levam o código de outra
  pessoa para os seus circuitos, e lá ele continua perguntando até ser confirmado (a digital fica em controle_de_fora.json
  ao descer ou abrir; baixou(Path) é o aviso ao servidor de que uma versão desceu)."""
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

import arquivos
import msd
from caminhos import dentro_de
from nuvem import ErroNuvem, pede, sha_conjunto

ID = re.compile(r"^[A-Za-z0-9_-]{8,64}\Z")          # o id da nuvem (o gateway usa uuid4().hex; \Z: sem quebra de linha no fim)
FORA = ("rede", "desligada", "muitos_pedidos", "nao_achado", "http_404", "http_502", "http_503")   # sem a lista: mostra o que está aqui
ESCOLHAS = ("minha", "nuvem", "duas")


class _Vez:
    """A conta de uma operação, lida uma vez só no começo: a API, a chave e o e-mail (em minúsculas; None se não se sabe)."""
    def __init__(self, api, chave, conta):
        self.api, self.chave, self.conta = api, chave, conta

    def pede(self, *a, **k):
        return pede(self.api, self.chave, *a, **k)


class Compartilhados:
    def __init__(self, pasta, salvos, rodadas, dados, credencial, aberto=lambda: None, modelo_de=None, copiou=None, por_conta=False,
                 baixou=None):
        """pasta: MAISIM_DADOS/compartilhados; salvos: os seus circuitos (para onde vai uma cópia); credencial() → (api,
        chave, conta): conta é o e-mail da conta conectada (ou None; quem não separa por conta pode devolver só (api,
        chave)); aberto() → o Path (resolvido) do circuito aberto no editor, ou None; modelo_de(Path) → o caminho como a
        página o usa (o relativo() do servidor); copiou(Path): uma cópia entrou nos seus circuitos (no online, ela sobe
        como sua); por_conta: neste aparelho dá para trocar de conta (o PC e o celular): cada cópia é da conta que a abriu;
        baixou(Path): uma versão desceu para este arquivo (o servidor anota o código de controle dela como de fora)."""
        self.pasta, self.salvos, self.rodadas = Path(pasta), Path(salvos), Path(rodadas)
        self.arq_estado = Path(dados) / ".nuvem" / "compartilhados.json"
        self.arq_de_fora = Path(dados) / ".nuvem" / "controle_de_fora.json"
        self.baixou = baixou or (lambda p: None)
        self.credencial, self.aberto = credencial, aberto
        self.modelo_de = modelo_de or (lambda p: str(p))
        self.copiou = copiou or (lambda p: None)
        self.por_conta = bool(por_conta)
        self.trava = threading.RLock()              # um pedido de cada vez (baixar, enviar, resolver)
        self.marcas = {}                             # id → "enviando" | "conflito" | "erro" | "espaco" (o último envio)
        self.marcas_de = None                        # de qual conta são as marcas (trocou: eram da de antes)
        self.confiados_soltos = set()                # (chave, conta, digital) das cópias sem registro: só na memória

    # ------------------------------------------------------------ o que a tela pede
    @property
    def disponivel(self):
        v = self._vez(marcas=False)
        return bool(v.api and v.chave)

    def lista(self):
        """Os compartilhados com esta conta: os da nuvem (com o que já desceu) e os que só estão aqui (o acesso foi
        tirado, ou sem rede); "conta": a conta para a qual a lista foi lida (o e-mail; None no online). Cada um: id, nome,
        dono, papel, estado, versao, data, tamanho, arq (o arquivo daqui, se desceu), aberto, marca. estado: so_la (ainda não desceu), igual, mudou_la (versão nova lá), mudou_aqui (Pode
        editar: salvo aqui e não enviado), conflito (os dois), so_aqui (o acesso foi tirado) ou fora (sem rede)."""
        with self.trava:
            v = self._vez()
            atual = v.conta
            if self.por_conta and not atual:           # não se sabe de quem é a chave (sem rede logo depois de entrar):
                return {"disponivel": True, "fora": "rede", "circuitos": [], "conta": None}   # nem de quem são as cópias daqui
            est = self._estado()
            fora, nuvem = None, None
            try:
                nuvem = v.pede("GET", "/compartilhados").get("circuitos", [])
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
                if e and self.por_conta and e.get("conta") != atual:  # compartilhado (também) com esta conta: a cópia passa a ser dela,
                    if self._de_outra(cid, e, atual):          # menos a de outra conta com o que ela não enviou (fica dela; aqui,
                        e = None                               # o circuito só da nuvem)
                    else:
                        e["conta"] = atual
                        mudou = True
                if e and any(e.get(k) != v for k, v in info.items()):        # o papel mudou (o dono trocou, ou o plano dele)
                    e.update(info)
                    mudou = True
                itens.append(self._item(cid, info, e, c))
            for cid, e in list(est.items()):
                if cid in vistos or not ID.match(cid) or not self._meu(e, atual):   # de outra conta deste PC: fica como está
                    continue
                if self._local(cid, e.get("nome")) is None:
                    if nuvem is not None:                  # não está lá nem aqui: sai do estado
                        del est[cid]
                        mudou = True
                    continue
                itens.append(self._item(cid, e, e, None, "fora" if nuvem is None else "so_aqui"))
            if mudou:
                self._grava(est)
        return {"disponivel": True, "fora": fora, "circuitos": itens, "conta": atual}

    def abre(self, cid):
        """Abrir: se a nuvem tem uma versão mais nova e aqui nada mudou, ela desce para a pasta dele; devolve o arquivo
        para o editor abrir ({"arq", "baixou"}; "espera": a versão nova espera o editor fechar este circuito). Sem rede, ou sem acesso, abre o que está aqui (se está)."""
        if not ID.match(str(cid)):
            raise ErroNuvem("nao_achado")
        with self.trava:
            v = self._vez(exige=True)
            atual = v.conta
            est = self._estado()
            e = est.get(cid)
            if self._de_outra(cid, e, atual):              # a cópia de outra conta, com o que ela não enviou: nada desce por cima
                raise ErroNuvem("outra_conta")
            try:
                c = v.pede("GET", f"/circuitos/{cid}")
            except ErroNuvem as x:
                if self._meu(e, atual) and self._local(cid, e.get("nome")) is not None and x.codigo in FORA:
                    return {"arq": self.modelo_de(self._arq(cid, e["nome"])), "baixou": False}
                raise
            if c.get("papel") not in ("ver", "editar") or not msd.NOME.match(str(c.get("nome") or "")):
                raise ErroNuvem("nao_achado")              # um circuito seu (sem papel) não é aberto como compartilhado
            info = {"nome": c["nome"], "dono": str(c.get("dono") or ""), "papel": c["papel"], **({"conta": atual} if self.por_conta else {})}
            arqs = self._local(cid, info["nome"]) if e else None
            f = self._arq(cid, info["nome"])
            baixar = arqs is None or (int(c.get("versao") or 0) > int(e.get("base") or 0) and sha_conjunto(arqs) == e.get("sha"))
            espera = bool(baixar and self._esta_aberto(f))
            if espera:
                baixar = False                             # aberto no editor: desce quando ele fechar (abrir de novo)
            if baixar:
                self._baixa(v, cid, c, est, info)
            else:
                est[cid] = {**(e or {"base": 0, "sha": ""}), **info}
                self._grava(est)
            return {"arq": self.modelo_de(f), "baixou": baixar, **({"espera": True} if espera else {})}

    def remove(self, cid):
        """Tirar daqui: a pasta dele vai para a .lixeira desta pasta (não some). Não mexe na nuvem."""
        with self.trava:
            v = self._vez(exige=True)
            est = self._estado()
            e = est.get(cid)
            if not ID.match(str(cid)) or not self._meu(e, v.conta):   # nunca a cópia de outra conta deste PC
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
        if not e or e.get("nome") != f.stem or not self._meu(e, self._vez(marcas=False).conta):
            return None
        return {"id": cid, "nome": e["nome"], "dono": e.get("dono", ""), "papel": e.get("papel", "ver"), "marca": self.marcas.get(cid)}

    # ------------------------------------------------------------ o código de controle de fora: confirmado por versão
    def origem(self, arq):
        """Se o arquivo está nesta pasta (a cópia de um compartilhado, de qualquer conta deste aparelho, ou uma que foi
        para a .lixeira), {chave, id, dono, nome}: o código dele é de outra pessoa. chave: o id do circuito (o registro, se
        ele é deste arquivo) ou o caminho dentro desta pasta. Fora dela, None."""
        try:
            f = dentro_de(arq, self.pasta)
            if f is None or f.suffix != ".ipes":
                return None
            rel = Path(os.path.relpath(f, os.path.realpath(self.pasta)))
        except (OSError, ValueError, TypeError):
            return None
        cid = rel.parts[0] if len(rel.parts) == 2 and ID.match(rel.parts[0]) else None
        e = self._estado().get(cid) if cid else None
        if not e or e.get("nome") != f.stem:
            return {"chave": rel.parent.as_posix(), "id": None, "dono": "", "nome": f.stem}
        return {"chave": cid, "id": cid, "dono": str(e.get("dono") or ""), "nome": f.stem}

    def confiado(self, o, digital):
        """A conta de agora já confirmou que este conteúdo (a digital) pode rodar? o: o que origem() devolveu."""
        quem = self._vez(marcas=False).conta or ""     # (sem a trava: ela fica com quem fala com a nuvem; o arquivo troca inteiro)
        if o.get("id"):
            e = self._estado().get(o["id"]) or {}
            conf = e.get("confiados") if isinstance(e.get("confiados"), dict) else {}
            if digital in (conf.get(quem) or []):
                return True
        return (o["chave"], quem, digital) in self.confiados_soltos

    def de_fora(self, digital):
        """O dono do código de controle com esta digital, se ele veio de outra pessoa e a conta de agora ainda não o
        confirmou (onde quer que esteja agora: uma cópia nos seus circuitos, um .msd importado); senão None."""
        quem = self._vez(marcas=False).conta or ""
        x = (self._le_de_fora().get(quem) or {}).get(digital)
        return x if isinstance(x, str) else None

    def anota_de_fora(self, digital, dono):
        """Esta digital é código de outra pessoa ainda não confirmado (da conta de agora). Sem limite: uma digital só sai
        quando a pessoa a confirma (cortar as antigas faria uma cópia antiga rodar sem perguntar); cada uma ocupa ~100 bytes."""
        quem = self._vez(marcas=False).conta or ""
        with self.trava:
            todos = self._le_de_fora()
            d = todos.get(quem) if isinstance(todos.get(quem), dict) else {}
            if d.get(digital) == str(dono or ""):
                return
            d.pop(digital, None)
            d[digital] = str(dono or "")
            todos[quem] = d
            self._grava_de_fora(todos)

    def confia(self, o, digital):
        """Anota a confirmação (no registro do circuito, por conta; as 20 últimas). Sem registro: só na memória. Em todo
        caso a digital sai das de fora da conta (uma cópia dela nos seus circuitos não pergunta mais). o None: só isso."""
        quem = self._vez(marcas=False).conta or ""
        with self.trava:
            todos = self._le_de_fora()
            if isinstance(todos.get(quem), dict) and digital in todos[quem]:
                del todos[quem][digital]
                self._grava_de_fora(todos)
            if not o:
                return
            est = self._estado()
            e = est.get(o["id"]) if o.get("id") else None
            if not e:
                self.confiados_soltos.add((o["chave"], quem, digital))
                return
            conf = e["confiados"] if isinstance(e.get("confiados"), dict) else {}
            lst = [d for d in (conf.get(quem) or []) if isinstance(d, str) and d != digital]
            conf[quem] = (lst + [digital])[-20:]
            e["confiados"] = conf
            self._grava(est)

    # ------------------------------------------------------------ Pode editar: enviar ao dono
    def envia(self, cid, base=None, _vez=None):
        """Manda o que está aqui como versão nova no circuito do dono, a partir da base (If-Match). Igual ao da última vez:
        nada. 409 conflito: nada se sobrescreve (a marca "conflito"; a pessoa escolhe em resolve). 403 so_ver: o papel
        mudou (o dono trocou, ou voltou ao grátis): fica Pode ver. Devolve {"enviado", "versao"}."""
        with self.trava:
            v = _vez or self._vez(exige=True)          # (_vez: a conta da operação que chamou, o resolve)
            est = self._estado()
            e = est.get(cid)
            arqs = self._local(cid, e.get("nome")) if e else None
            if not ID.match(str(cid)) or arqs is None or not self._meu(e, v.conta):   # nunca com a chave de outra conta
                raise ErroNuvem("nao_achado")
            if base is None and sha_conjunto(arqs) == e.get("sha"):
                return {"enviado": False, "versao": e.get("base")}
            self.marcas[cid] = "enviando"
            try:
                try:                                  # não se empacota (o .ipes grande demais): falha deste, sem ficar "enviando"
                    corpo, _ = msd.monta(e["nome"], arqs[".ipes"], {s: b for s, b in arqs.items() if s != ".ipes"}, autor="")
                except ValueError as x:
                    raise ErroNuvem("msd_invalido", str(x))
                r = v.pede("PUT", f"/circuitos/{cid}", corpo, {"If-Match": str(base if base is not None else e.get("base") or 0)})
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
            v = self._vez(exige=True)
            atual = v.conta
            est = self._estado()
            e = est.get(cid)
            arqs = self._local(cid, e.get("nome")) if e else None
            if not ID.match(str(cid)) or arqs is None or not self._meu(e, atual):
                raise ErroNuvem("nao_achado")
            c = v.pede("GET", f"/circuitos/{cid}")
            if escolha == "minha":
                return {**self.envia(cid, base=int(c.get("versao") or 0), _vez=v), "arq": self.modelo_de(self._arq(cid, e["nome"]))}
            if self._esta_aberto(self._arq(cid, e["nome"])):
                raise ErroNuvem("aberto")
            copia = None
            if escolha == "duas":
                copia = self._copia(e["nome"], arqs)
                self.copiou(copia)
            else:
                self._para_lixeira(cid)
            info = {"nome": c["nome"], "dono": str(c.get("dono") or ""), "papel": "editar" if c.get("papel") == "editar" else "ver",
                    **({"conta": atual} if self.por_conta else {})}
            self._baixa(v, cid, c, est, info)
            self.marcas.pop(cid, None)
            return {"arq": self.modelo_de(self._arq(cid, info["nome"])), "copia": self.modelo_de(copia) if copia else None}

    def envia_pendentes(self):
        """Antes da máquina do online desligar: os Pode editar salvos aqui e não enviados vão agora (um conflito fica para
        a pessoa decidir). Devolve {"enviados": [nomes], "falhas": [nomes]}."""
        r = {"enviados": [], "falhas": []}
        v = self._vez(marcas=False)
        if not (v.api and v.chave):
            return r
        for cid, e in list(self._estado().items()):
            if e.get("papel") != "editar" or self.marcas.get(cid) == "conflito" or not self._meu(e, v.conta):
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
    def _vez(self, exige=False, marcas=True):
        """A conta desta operação: a API, a chave e o e-mail, lidos juntos e uma vez só. exige: onde dá para trocar de conta,
        sem saber de quem é a chave nada é feito ("rede": o maisim.io ainda não disse). marcas: a conta trocou, as marcas do
        último envio eram da de antes (só dentro da trava)."""
        api, chave, *resto = self.credencial()
        conta = str(resto[0]).strip().lower() if resto and resto[0] else None
        if exige and self.por_conta and chave and not conta:
            raise ErroNuvem("rede")
        if marcas and self.por_conta and conta != self.marcas_de:
            self.marcas.clear()
            self.marcas_de = conta
        return _Vez(api, chave, conta)

    def _meu(self, e, atual):
        """Esta cópia é da conta de agora? Onde dá para trocar de conta (o PC e o celular), só a que ela abriu ou adotou
        (lista e abre: a nuvem disse que está compartilhada com ela). A de outra conta, a de antes de a conta ser anotada
        (até a nuvem a listar para esta conta) e um circuito da própria conta (o dono nunca o recebe em Compartilhados comigo) não são. No
        online, todas."""
        if not e:
            return False
        if not self.por_conta:
            return True
        return bool(atual) and e.get("conta") == atual and str(e.get("dono") or "").strip().lower() != atual

    def _de_outra(self, cid, e, atual):
        """A cópia é de outra conta deste PC e tem o que ela salvou aqui e não enviou (o sha daqui não é o anotado; um
        conflito também é isso): não passa para a conta de agora, e nada desce por cima dela."""
        if not (self.por_conta and e and e.get("conta") and e.get("conta") != atual):
            return False
        arqs = self._local(cid, e.get("nome"))
        return arqs is not None and sha_conjunto(arqs) != e.get("sha")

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

    def _baixa(self, v, cid, c, est, info):
        dados = v.pede("GET", f"/circuitos/{cid}/versoes/{int(c['versao'])}.msd", bruto=True)
        try:
            d = self._dir(cid)
            if d is None:
                raise ErroNuvem("nao_achado")
            msd.instala(dados, d, self.rodadas, nome=info["nome"], rodadas=[], substituir=True, modelo_de=self.modelo_de)
        except ValueError as x:
            raise ErroNuvem("msd_invalido", str(x))
        arqs = self._local(cid, info["nome"]) or {}
        conf = (est.get(cid) or {}).get("confiados")     # as confirmações seguem (a versão nova tem outra digital, se o código mudou)
        est[cid] = {**info, "base": int(c["versao"]), "sha": sha_conjunto(arqs), **({"confiados": conf} if isinstance(conf, dict) else {})}
        self._grava(est)
        try:
            self.baixou(self._arq(cid, info["nome"]))   # o código de controle que desceu é de fora (até ser confirmado)
        except (OSError, ValueError):
            pass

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

    def _estado(self):
        try:
            d = json.loads(self.arq_estado.read_text(encoding="utf-8"))
            return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _le_de_fora(self):
        try:
            d = json.loads(self.arq_de_fora.read_text(encoding="utf-8"))
            return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _grava_de_fora(self, todos):
        self.arq_de_fora.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arq_de_fora.with_name(self.arq_de_fora.name + ".tmp")
        tmp.write_text(json.dumps(todos, ensure_ascii=False, indent=1), encoding="utf-8")
        arquivos.troca(tmp, self.arq_de_fora)

    def _grava(self, est):
        self.arq_estado.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arq_estado.with_name(self.arq_estado.name + ".tmp")
        tmp.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
        arquivos.troca(tmp, self.arq_estado)   # inteiro ou nada; no Windows, tenta de novo se alguém estiver lendo
