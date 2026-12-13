"""A nuvem no MaiSim desktop: manual, pelo painel Nuvem da janela da conta (o plano no repositório maisim-cloud,
docs/PLANO_MAISIM_CLOUD.md, seções 10.6 a 10.8).

No online (nuvem.py) a nuvem é a verdade e tudo é automático. No desktop, no começo, nada sobe nem desce sozinho:
- o painel mostra o estado de cada circuito (igual, mudou aqui, mudou na nuvem, os dois mudaram, só aqui, só na nuvem);
- "Enviar", "Baixar" e "Apagar da nuvem" valem para um circuito; "Sincronizar tudo" faz o que não precisa de decisão;
- salvar não envia; o "Apagar" do MaiSim pergunta "Apagar da nuvem também?" só para um circuito já sincronizado
  (id_sincronizado) e, com o sim, apaga_id() — pelo id que a pergunta viu — depois de tirar o arquivo do disco.

As regras que protegem o que é da pessoa:
- **Um arquivo que sumiu do disco não é um pedido de apagar.** Um circuito que já esteve neste PC e não está mais aparece
  como "está na nuvem e não neste PC", com Baixar ou Apagar da nuvem; "Sincronizar tudo" não o baixa de volta.
- **Os dois mudaram:** nada acontece sozinho. "Enviar a daqui" faz dela a versão nova (a da nuvem segue no histórico do
  maisim.cloud); "Baixar a da nuvem" põe a daqui na lixeira do MaiSim antes de trocar.
- **O circuito aberto no editor** não é trocado aqui (o pedido é recusado com "aberto"): o painel pergunta, fecha-o pelo
  editor (que pergunta pelas mudanças não salvas), baixa e o abre de novo.
- **Apagar da nuvem** vai para a lixeira de lá (30 dias, dá para restaurar no maisim.cloud).

O estado de cada circuito ({nome: {"id", "base", "sha"}}, como no online) é de cada conta: no PC dá para sair de uma conta
MaiSim e entrar com outra, e as duas podem ter um circuito com o mesmo nome. Cada conta tem o seu arquivo,
MAISIM_DADOS/.nuvem/estado-<marca do e-mail>.json; com um só para o PC (como era: estado.json), a segunda conta lia as
ligações da primeira — enviava por cima de um circuito dela (pelo id guardado, se ele estava compartilhado com a segunda),
trocava a ligação por uma sua e o aviso de "o que enviar" mentia. Na primeira vez de uma conta neste PC, ela adota do
estado.json de antes só os circuitos que são dela (o id está na nuvem ou na lixeira dela); o resto fica lá, para a outra."""
import hashlib
import json
import time

import msd

import nuvem
from nuvem import ErroNuvem, marca_de, sha_conjunto

# o estado → as ações do painel (a tela mostra os botões nesta ordem)
ACOES = {"igual": [], "so_aqui": ["enviar"], "mudou_aqui": ["enviar"], "mudou_la": ["baixar"], "so_la": ["baixar"],
         "conflito": ["enviar", "baixar"], "sumiu_aqui": ["baixar", "apagar"], "na_lixeira_la": ["enviar"]}
AUTOMATICO = {"so_aqui": "enviar", "mudou_aqui": "enviar", "mudou_la": "baixar", "so_la": "baixar"}   # Sincronizar tudo


def _norma(conta):
    return str(conta).strip().lower() if conta else None


class NuvemDesktop(nuvem.Nuvem):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.arq_antigo = self.arq_estado            # o estado.json de antes (um por PC, sem dizer de qual conta)
        self.conta = None

    def usa(self, api, chave, conta=None):
        """A chave da conta (conta.py) para os pedidos; sem a sincronização automática do online. conta: o e-mail dela
        (o estado é o desta conta; sem ele, o estado.json de antes). Quem chama segura a trava desde aqui até o fim da
        operação: a conta não troca no meio (o estado de uma iria para o arquivo da outra)."""
        conta = _norma(conta)
        if conta != self.conta:                        # as marcas e a hora da última sincronização eram da conta de antes
            self.marcas.clear()
            self.ultima = None
        self.api, self.chave, self.conta = (str(api).rstrip("/") if api else None), (str(chave) if chave else None), conta
        self.arq_estado = self._arq_de(conta)

    def _arq_de(self, conta):
        conta = _norma(conta)
        if not conta:
            return self.arq_antigo
        return self.arq_antigo.with_name(f"estado-{hashlib.sha256(conta.encode('utf-8')).hexdigest()[:16]}.json")

    def _abre_estado(self, meus=None):
        """O estado desta conta, para uma operação. Na primeira vez dela neste PC (o arquivo dela ainda não existe), adota
        do estado.json de antes os circuitos que são dela: o id está na nuvem ou na lixeira dela (meus: esses ids, se quem
        chama já os tem). O que é de outra conta fica lá. O arquivo nasce aqui (mesmo vazio): a adoção é uma vez só."""
        if self.arq_estado == self.arq_antigo or self.arq_estado.exists():
            return self._estado()
        antigo = self._le_arq(self.arq_antigo)
        estado = {}
        if antigo:
            if meus is None:
                meus = {c["id"] for c in self._lista()} | {c["id"] for c in self._lista(lixeira=True)}
            estado = {n: e for n, e in antigo.items() if isinstance(e, dict) and e.get("id") in meus}
        self._grava_estado(estado)
        return estado

    def _estado_sem_rede(self, conta):
        """O estado da conta para o que não fala com a nuvem (o aviso de "o que enviar", a pergunta do Apagar): o dela, se
        já existe. Senão, o estado.json de antes, enquanto nenhuma conta abriu o painel Nuvem neste PC depois de atualizar
        o MaiSim (é de quem o usava); depois disso, nada (esta conta ainda não sincronizou nada por aqui). Sem o e-mail (o
        maisim.io ainda não disse de quem é a chave), a mesma regra: o de antes só enquanto nenhuma conta tem o seu."""
        arq = self._arq_de(conta)
        if arq != self.arq_antigo and arq.exists():
            return self._le_arq(arq)
        try:
            if any(self.arq_antigo.parent.glob("estado-*.json")):
                return {}
        except OSError:
            pass
        return self._le_arq(self.arq_antigo)

    @staticmethod
    def _le_arq(arq):
        try:
            d = json.loads(arq.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    # ------------------------------------------------------------ o painel
    def situacao(self):
        """Cada circuito, daqui e da nuvem, com o estado e as ações; o espaço; a última sincronização."""
        with self.trava:
            lista = self._pede("GET", "/circuitos")
            validos, fora = nuvem.separa_nomes(lista.get("circuitos"))   # o mesmo filtro da sincronização (o nome vira caminho)
            nuvem_ = {c["nome"].lower(): c for c in validos}
            lixo = {c["id"]: c for c in self._lista(lixeira=True)}
            estado = self._abre_estado({c["id"] for c in nuvem_.values()} | set(lixo))
            itens, anotou = [], False
            for nome in self._nomes(nuvem_):
                c = nuvem_.get(nome.lower())
                st = self._estado_de(nome, c, lixo, estado)
                if st == "igual":
                    anotou |= self._anota_igual(nome, c, estado)
                itens.append({"nome": nome, "estado": st, "acoes": ACOES[st], "aberto": self.aberto() == nome,
                              "versao": c["versao"] if c else None, "data": c.get("data") if c else None,
                              "tamanho": c.get("tamanho") if c else None, "data_local": self._data_local(nome),
                              "erro": self.marcas.get(nome)})
            if anotou:
                self._grava_estado(estado)
            return {"circuitos": itens, "fora": fora, "usado": lista.get("usado"), "limite": lista.get("limite"), "ultima": self.ultima}

    def _anota_igual(self, nome, c, estado):
        """Igual aqui e na nuvem, mas sem o registro deste aparelho (enviado por outro aparelho com o mesmo conteúdo — o
        mesmo circuito copiado para o PC do Windows e para o do Linux — ou o registro de uma versão anterior): anota como
        sincronizado nesta versão, como o online faz (nuvem.py, "igual dos dois lados: só anota"). Sem isso, o aviso no ícone
        da nuvem (pendentes_aqui) contava o circuito para sempre, sem botão para resolver (Marcelo, 10/12), e uma versão nova
        que viesse depois da nuvem apareceria como conflito, em vez de "para baixar". Devolve se mudou o estado."""
        novo = {"id": c["id"], "base": c["versao"], "sha": c["sha"]}
        e = estado.get(nome) or {}
        if all(e.get(k) == v for k, v in novo.items()):
            return False
        estado[nome] = novo
        return True

    def _data_local(self, nome):
        """Quando o circuito mudou neste aparelho (o arquivo mais novo dele: .ipes, controle, scope…), em ISO UTC; None se
        não está aqui. Serve só para a ordem "mais recentes" e o "mudou …" do painel."""
        t = None
        for s in (".ipes", *msd.IRMAOS):
            try:
                m = (self.salvos / f"{nome}{s}").stat().st_mtime
            except OSError:
                continue
            t = m if t is None else max(t, m)
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)) if t is not None else None

    def _nomes(self, nuvem_):
        """Um nome por circuito, sem diferenciar maiúsculas (como a nuvem): a grafia deste PC vale; a da nuvem, se só lá."""
        nomes = {n.lower(): n for n in self._locais()}
        for c in nuvem_.values():
            nomes.setdefault(c["nome"].lower(), c["nome"])
        return sorted(nomes.values(), key=str.lower)

    def _estado_de(self, nome, c, lixo, estado):
        e = estado.get(nome)
        arqs = self._local(nome)
        if arqs is None:
            return "sumiu_aqui" if e and c and e.get("id") == c["id"] else "so_la"
        sha = sha_conjunto(arqs)
        if c is None:
            return "na_lixeira_la" if e and e.get("id") in lixo else "so_aqui"
        if c["sha"] == sha:
            return "igual"
        mesmo = bool(e) and e.get("id") == c["id"]
        mudou_aqui = not mesmo or sha != e.get("sha")
        mudou_la = not mesmo or c["versao"] != e.get("base")
        if mudou_aqui and mudou_la:
            return "conflito"
        return "mudou_aqui" if mudou_aqui else "mudou_la"

    def pendentes_aqui(self, conta=None):
        """Quantos circuitos deste aparelho têm o que enviar para a conta (o e-mail dela), sem rede: os que nunca foram
        sincronizados por aqui e os que mudaram desde a última vez (o sha do estado dela). É o aviso no ícone da nuvem (o
        trilho e o botão do topo), consultado a cada 2 min e depois de salvar; o que mudou na nuvem só o painel sabe (ele
        pergunta a ela). Sem a trava: ela fica com o painel durante os pedidos à nuvem, e o estado é trocado inteiro
        (_grava_estado)."""
        estado = {str(k).lower(): v for k, v in self._estado_sem_rede(conta).items() if isinstance(v, dict)}
        n = 0
        for nome in self._locais():
            arqs = self._local(nome)
            if arqs is None:
                continue
            sha = (estado.get(nome.lower()) or {}).get("sha")
            if not sha or sha_conjunto(arqs) != sha:
                n += 1
        return n

    def id_sincronizado(self, nome, conta=None):
        """O id na nuvem deste circuito, se já foi enviado ou baixado por este PC com a conta (o estado dela o guarda): sem
        rede, na hora. É quando o "Apagar" do MaiSim pergunta se apaga da nuvem também; a resposta volta com este id
        (apaga_id)."""
        for k, v in self._estado_sem_rede(conta).items():
            if k.lower() == str(nome).lower() and (v or {}).get("id"):
                return str(v["id"])
        return None

    def apaga_id(self, nome, cid):
        """"Apagar da nuvem também": pelo id que a pergunta viu, e só se o estado ainda o tem para este nome. Nunca procura
        pelo nome na conta de agora (outra conta, trocada no meio, pode ter um circuito com o mesmo nome); um id de outra
        conta a nuvem não acha (nao_achado) e nada é apagado."""
        with self.trava:
            estado = self._abre_estado()
            k = next((k for k, v in estado.items() if k.lower() == str(nome).lower() and str((v or {}).get("id")) == str(cid)), None)
            if not cid or k is None:
                raise ErroNuvem("nao_achado")
            self._pede("DELETE", f"/circuitos/{cid}")
            estado.pop(k, None)
            self._grava_estado(estado)

    # ------------------------------------------------------------ as ações
    def faz(self, acao, nome, conflito=False):
        """Enviar, baixar ou apagar da nuvem um circuito. Devolve o resumo (o que foi feito) ou ErroNuvem. conflito: a pessoa
        escolheu "Baixar a da nuvem" num circuito que mudou aqui (a daqui vai para a lixeira do MaiSim); sem ele, um Baixar
        que encontra mudanças daqui (salvas depois de o painel olhar) é recusado com "conflito"."""
        with self.trava:
            estado = self._abre_estado()
            resumo = {"enviados": [], "baixados": [], "apagados": [], "falhas": [], "conflitos": []}
            try:
                self._faz_um(acao, nome, estado, resumo, conflito)
                self.marcas.pop(nome, None)
            finally:
                self._grava_estado(estado)
            return resumo

    def _faz_um(self, acao, nome, estado, resumo, conflito=False):
        nuvem_ = {c["nome"].lower(): c for c in self._lista()}
        c = nuvem_.get(nome.lower())
        e = estado.get(nome)
        if acao == "enviar":
            arqs = self._local(nome)
            if arqs is None:
                raise ErroNuvem("nao_neste_pc")
            if c:                                        # vira a versão nova; a da nuvem segue no histórico
                self._envia(nome, arqs, c["id"], c["versao"], estado, resumo)
            elif e:                                      # talvez na lixeira de lá: volta e recebe esta
                try:
                    cur = self._pede("GET", f"/circuitos/{e['id']}")
                    if cur.get("papel"):                 # de outra pessoa (compartilhado com esta conta): não é um dos seus
                        raise ErroNuvem("nao_achado")    # (nunca vira uma versão no circuito dela: nasce um seu)
                    if cur.get("apagado_em"):
                        self._pede("POST", f"/circuitos/{e['id']}/restaurar")
                    self._envia(nome, arqs, e["id"], cur["versao"], estado, resumo)
                except ErroNuvem as x:
                    if x.codigo != "nao_achado":
                        raise
                    estado.pop(nome, None)
                    self._cria(nome, arqs, estado, resumo)
            else:
                self._cria(nome, arqs, estado, resumo)
            return
        if acao == "baixar":
            if not c:
                raise ErroNuvem("nao_achado")
            if self.aberto() == nome:
                raise ErroNuvem("aberto")
            arqs = self._local(nome)
            if arqs is not None and sha_conjunto(arqs) != c["sha"]:
                mesmo = bool(e) and e.get("id") == c["id"]
                if not mesmo or sha_conjunto(arqs) != e.get("sha"):   # mudou aqui: só com a escolha (a daqui vai para a lixeira)
                    if not conflito or not self.apaga_local:
                        raise ErroNuvem("conflito")
                    self.apaga_local(nome)
            self._baixa({**c, "nome": nome}, estado, resumo)   # com a grafia deste PC (Buck aqui, buck lá: um arquivo só)
            if self.marcas.get(nome) == "aberto":
                raise ErroNuvem("aberto")
            return
        if acao == "apagar":                             # vai para a lixeira da nuvem (30 dias)
            cid = (c or {}).get("id") or (e or {}).get("id")
            if not cid:
                raise ErroNuvem("nao_achado")
            self._pede("DELETE", f"/circuitos/{cid}")
            estado.pop(nome, None)
            resumo["apagados"].append(nome)
            return
        raise ErroNuvem("acao_invalida")

    def tudo(self):
        """Sincronizar tudo: envia o que só mudou aqui, baixa o que só mudou na nuvem (ou é novo lá). O que precisa de uma
        decisão (os dois mudaram, sumiu daqui, na lixeira de lá) fica para a pessoa, no painel."""
        with self.trava:
            sit = self.situacao()
            resumo = {"enviados": [], "baixados": [], "apagados": [], "falhas": [], "conflitos": [], "decidir": []}
            estado = self._estado()
            try:                                         # (cortado no meio, pela rede ou pela chave: o que já foi fica anotado)
                for it in sit["circuitos"]:
                    acao = AUTOMATICO.get(it["estado"])
                    if not acao:
                        if it["estado"] != "igual":
                            resumo["decidir"].append(it["nome"])
                        continue
                    if acao == "baixar" and it["aberto"]:
                        resumo["decidir"].append(it["nome"])
                        continue
                    try:
                        self._faz_um(acao, it["nome"], estado, resumo)
                        self.marcas.pop(it["nome"], None)
                    except ErroNuvem as x:
                        if x.codigo in ("chave_invalida", "rede"):
                            raise
                        if x.codigo in ("conflito", "aberto"):     # mudou aqui (ou abriu) desde a olhada: fica para a pessoa
                            resumo["decidir"].append(it["nome"])
                            continue
                        self.marcas[it["nome"]] = marca_de(x.codigo)
                        resumo["falhas"].append({"nome": it["nome"], "erro": x.codigo})
            finally:
                self._grava_estado(estado)
            self.ultima = time.time()
            return resumo
