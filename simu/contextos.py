"""Os contextos salvos do MaiSim (Marcelo, 21/10: "um resultado muito bom… não podemos perder: um botãozinho para salvar isso
na memória não volátil, até para usar em outras conversas", e depois em outras IAs e com o time de pesquisa).

Um contexto é uma pasta em MAISIM_CONTEXTOS (padrão ~/.local/share/maisim/contextos — dados do MaiSim, fora do repositório e do
cache), uma por contexto:
  meta.json     versão do formato, título, etiquetas, circuito, quando, IA, modelo, autor, a conversa de origem, o que tem
  contexto.md   o título e a nota de quem salvou (o que achou importante lembrar; resumo.md guarda o texto da nota)
  conversa.md   a conversa (pedido e resposta, com o modelo e o gasto), tirada do histórico do MaiSim
  controle/     o controle daquele momento (controle.json e os .py), como em rodadas/<rodada>/
  rodada/       resumo.md e serie/ da rodada mais nova (os "olhos")
  anexos/       os anexos da conversa (opcional)
  anterior.md   só num contexto que continua de outro ("juntar com o contexto em uso"): o contexto.md daquele (a nota e o
                resumo pela IA dele); a conversa.md traz as duas conversas em ordem e o resumo pela IA é um só, do todo
Usar num pedido: o contexto é copiado para a pasta da conversa, em contextos/<id>/, e o pedido diz para ler o contexto.md.
Exportar/importar: um .maisimctx (zip da pasta); nada do que vem é executado (o controle só entra se aplicado como proposta).
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

for _p in (Path(__file__).resolve().parents[1] / "config", Path(__file__).resolve().parent):   # lingua e textos (o servidor já os põe)
    if str(_p) not in sys.path:
        sys.path.append(str(_p))
import arquivos  # noqa: E402                 trocar o meta.json sem quebrar no Windows
import lingua  # noqa: E402                    as mensagens no idioma do pedido
import textos  # noqa: E402,F401

VERSAO = 1
ID = re.compile(r"[\w][\w.\-]{0,95}")
MAX_ARQS = 500                       # arquivos num .maisimctx
MAX_BYTES = 80 * 2**20               # o .maisimctx descompactado
MAX_TEXTO = 400_000                  # resumo, título e etiquetas


def pasta_padrao():
    return Path(os.environ.get("MAISIM_CONTEXTOS") or Path(os.environ.get("MAISIM_DADOS") or Path.home() / ".local" / "share" / "maisim") / "contextos")


def slug(t):
    s = re.sub(r"[^\w\-]+", "_", str(t), flags=re.ASCII).strip("_").lower()
    return s[:48] or "contexto"


def autor():
    """Quem salva: o nome do git (o mesmo dos commits), senão o usuário da máquina."""
    try:
        r = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True, timeout=3)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return os.environ.get("USER", "")


def _confere_id(cid):
    if not ID.fullmatch(str(cid or "")) or ".." in str(cid):
        raise ValueError(lingua.tr("contextos.invalido", cid=repr(cid)))
    return str(cid)


def _arquivos(d):
    """Os arquivos da pasta, em ordem: [(caminho, tamanho)]. Outra thread pode gravar o meta.json no meio (o resumo pela IA, o
    renomear): o temporário dele não conta, e um arquivo que saiu entre a lista e a leitura fica de fora, em vez de derrubar o pedido."""
    out = []
    for pasta, _, nomes in os.walk(d):
        for n in nomes:
            if n.startswith(".meta_") and n.endswith(".tmp"):
                continue
            f = Path(pasta) / n
            try:
                if f.is_file():
                    out.append((f, f.stat().st_size))
            except OSError:
                continue
    meta = d / "meta.json"
    if arquivos.WIN and all(f != meta for f, _ in out) and _no_meio_da_troca(d):   # sumiu por um instante: já voltou
        try:
            out.append((meta, arquivos.de_novo(meta.stat).st_size))
        except OSError:
            pass
    return sorted(out)


def _no_meio_da_troca(d):
    """No Windows, o meta.json no meio do os.replace de outra thread: além do "Permission denied" (arquivos.de_novo), por um
    instante ele não está lá (raro: 3 em 2108 pedidos, com a troca sem parar). O temporário dele ainda está: espera a troca
    terminar (até 2 s) e diz se o meta.json voltou. Sem o temporário, não há troca, e uma pasta sem meta.json responde na hora."""
    if not arquivos.WIN:
        return False
    for _ in range(arquivos.VEZES):
        if (d / "meta.json").exists() or not any(d.glob(".meta_*.tmp")):
            break
        time.sleep(arquivos.ESPERA)
    return (d / "meta.json").exists()


def _de_novo_meta(d, f):
    """f(), que lê o meta.json, com as novas tentativas do Windows: negado (arquivos.de_novo) ou sumido no meio da troca."""
    for _ in range(5):
        try:
            return arquivos.de_novo(f)
        except FileNotFoundError:
            if not _no_meio_da_troca(d):
                raise
    return arquivos.de_novo(f)


def _tem_meta(d):
    return (d / "meta.json").is_file() or _no_meio_da_troca(d)


def _tamanho(p):
    return sum(t for _, t in _arquivos(p))


def _le_meta(d):
    """O meta.json, ou None se não há. No Windows, lido no instante em que outra thread o troca (o resumo pela IA, o renomear),
    abri-lo dava "Permission denied" (ou ele não estava lá): o contexto sumia da lista e "não havia" por um momento. Agora tenta
    de novo, como quem grava."""
    try:
        m = json.loads(_de_novo_meta(d, (d / "meta.json").read_text))
        return m if isinstance(m, dict) else None
    except (OSError, ValueError):
        return None


def _grava_meta(d, m):
    """Grava o meta.json de uma vez (arquivo ao lado + troca): quem lê no meio (a página, a cada segundo) nunca o vê vazio."""
    tmp = d / f".meta_{uuid.uuid4().hex}.tmp"
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n")
    arquivos.troca(tmp, d / "meta.json")   # no Windows, a página lendo no mesmo instante fazia a troca falhar


def lista(base):
    """Os contextos salvos, o mais novo primeiro: meta + id, tamanho e o que tem."""
    out = []
    if base.is_dir():
        for d in base.iterdir():
            if not d.is_dir() or d.name.startswith("."):
                continue
            m = _le_meta(d)
            if m is None:
                continue
            m.update(id=d.name, tamanho=_tamanho(d),
                     tem={k: (d / k).exists() for k in ("conversa.md", "controle", "rodada", "anexos")})
            out.append(m)
    return sorted(out, key=lambda m: str(m.get("quando", "")), reverse=True)


def meta(base, cid):
    """Só o meta.json (leve: a página pergunta a cada segundo); None se não há."""
    try:
        return _le_meta(base / _confere_id(cid))
    except ValueError:
        return None


def le(base, cid):
    d = base / _confere_id(cid)
    m = _le_meta(d)
    if m is None:
        raise FileNotFoundError(lingua.tr("contextos.nao_ha", cid=cid))
    txt = lambda n: (d / n).read_text(errors="replace") if (d / n).is_file() else ""
    return dict(meta=dict(m, id=cid), contexto=txt("contexto.md"), conversa=txt("conversa.md"), resumo=txt("resumo.md"), resumo_ia=txt("resumo_ia.md"),
                arquivos=[{"nome": str(f.relative_to(d)), "tamanho": t} for f, t in _arquivos(d)])


def contexto_md(meta, resumo, resumo_ia=""):
    """O contexto.md, no idioma do pedido que o (re)escreve (salvar, renomear, o resumo pela IA)."""
    tr = lingua.tr
    linhas = [f"# {meta['titulo']}", ""]
    ant = meta.get("continua_de") or {}
    linhas += [tr(k, v=v) for k, v in (("contexto_md.circuito", meta.get("circuito")), ("contexto_md.quando", meta.get("quando")),
                                       ("contexto_md.ia", " · ".join(x for x in (meta.get("ia"), meta.get("modelo")) if x)),
                                       ("contexto_md.autor", meta.get("autor")), ("contexto_md.etiquetas", ", ".join(meta.get("etiquetas") or [])),
                                       ("contexto_md.continua_de", f"{ant.get('titulo')} ({ant.get('id')})" if ant else ""))
               if v]
    tem = meta.get("tem") or {}
    linhas += ["", resumo.strip() or tr("contexto_md.sem_nota"), ""]
    if resumo_ia.strip():                     # o resumo pela IA (feito depois de salvar, a partir da conversa guardada)
        corpo = re.sub(r"(?m)^(#{1,5}) ", r"#\1 ", resumo_ia.strip())      # as seções dele ficam um nível abaixo
        mod = (meta.get("resumo_ia") or {}).get("modelo")
        linhas += [tr("contexto_md.resumo_ia_modelo", modelo=meta['resumo_ia'].get('modelo')) if mod else tr("contexto_md.resumo_ia"), "", corpo, ""]
    linhas += [tr("contexto_md.arquivos"), ""]
    if tem.get("conversa.md"):
        linhas.append(tr("contexto_md.a_conversa_junta" if ant else "contexto_md.a_conversa"))
    if tem.get("anterior.md"):
        linhas.append(tr("contexto_md.a_anterior"))
    if tem.get("controle"):
        linhas.append(tr("contexto_md.a_controle"))
    if tem.get("rodada"):
        linhas.append(tr("contexto_md.a_rodada"))
    if tem.get("anexos"):
        linhas.append(tr("contexto_md.a_anexos"))
    return "\n".join(linhas) + "\n"


# o título "## Arquivos deste contexto" (ou o inglês): o anterior.md é o contexto.md de lá até ele (um ou outro idioma)
ARQUIVOS_MD = re.compile("\n(?:" + "|".join(re.escape(textos.T["contexto_md.arquivos"][l]) for l in lingua.LINGUAS) + ")")


def conversa_md(hist, titulo="", de=1):
    """A conversa do histórico do MaiSim em markdown: cada pedido, quem respondeu e a resposta (ou o erro). de: o número
    do primeiro pedido (numa junção, a conversa nova segue a numeração da anterior)."""
    tr = lingua.tr
    L = [tr("conversa_md.titulo_de", titulo=titulo) if titulo else tr("conversa_md.titulo"), ""]
    data = "%d/%m/%Y %H:%M" if lingua.atual() == "pt" else "%Y-%m-%d %H:%M"
    for k, h in enumerate(hist or [], de):
        quando = time.strftime(data, time.localtime(h["quando"])) if isinstance(h.get("quando"), (int, float)) else ""
        L += [tr("conversa_md.pedido_quando", k=k, quando=quando) if quando else tr("conversa_md.pedido", k=k), "",
              str(h.get("pedido") or "").strip(), ""]
        if h.get("anexos"):
            L += [tr("conversa_md.anexos", lista=', '.join(h['anexos'])), ""]
        g = h.get("gasto") or {}
        info = " · ".join(x for x in (h.get("ia") or "", h.get("modelo") or "",
                                       f"{g['segundos']:.0f} s" if isinstance(g.get("segundos"), (int, float)) else "",
                                       tr("conversa_md.aplicada") if h.get("aplicada") else "",
                                       tr("conversa_md.desfeita") if h.get("desfeita") else "") if x)
        L += [tr("conversa_md.resposta_info", info=info) if info else tr("conversa_md.resposta"), ""]
        corpo = h.get("resposta") or h.get("fala") or ""
        L += [str(corpo).strip() or tr("conversa_md.sem_resposta"), ""]
        if h.get("erro"):
            L += [tr("conversa_md.erro", erro=h['erro']), ""]
    return "\n".join(L) + "\n"


PEDIDO_MD = re.compile(r"(?m)^## \d+\. (?:Pedido|Request)")   # a conversa em português ou inglês


def conversa_junta(base, anterior, hist, titulo=""):
    """As duas conversas em ordem: a do contexto anterior (como foi guardada) e depois esta, com os pedidos numerados em
    sequência. Se o anterior já era uma junção, a corrente vem inteira, da conversa mais velha à mais nova."""
    d = base / _confere_id(anterior)
    m = _le_meta(d)
    if m is None:
        raise FileNotFoundError(lingua.tr("contextos.nao_ha", cid=anterior))
    antes = (d / "conversa.md").read_text(errors="replace").rstrip() + "\n\n" if (d / "conversa.md").is_file() else ""
    return antes + conversa_md(hist, lingua.tr("conversa_md.continua_de", titulo=titulo, de=m.get('titulo', anterior)),
                               de=len(PEDIDO_MD.findall(antes)) + 1)


def _escreve_controle(destino, c):
    destino.mkdir(parents=True, exist_ok=True)
    arquivos = {"controle.py": c.get("codigo") or "", **{k: v for k, v in (c.get("arquivos") or {}).items() if k != "controle.py"}}
    for nome, cod in arquivos.items():
        if re.fullmatch(r"[\w\-]+\.py", nome):
            (destino / nome).write_text(cod)
    (destino / "controle.json").write_text(json.dumps({k: v for k, v in c.items() if k != "codigo"}, ensure_ascii=False, indent=1) + "\n")


def salva(base, titulo, resumo, etiquetas=(), conversa=None, controle=None, rodada=None, anexos=None, extra=None, anterior=None):
    """Grava um contexto novo (numa pasta temporária, depois o nome final) e devolve o id. conversa: o texto de
    conversa.md; controle: o dict do controle; rodada: a pasta da rodada (resumo.md, serie/); anexos: a pasta dos anexos;
    anterior: o id do contexto de onde este continua (a junção: o contexto.md dele vira anterior.md; ele fica como está)."""
    titulo = str(titulo or "").strip()[:200] or "contexto"
    resumo = str(resumo or "")[:MAX_TEXTO]
    etiquetas = [str(e).strip()[:40] for e in etiquetas or [] if str(e).strip()][:20]
    ant = None
    if anterior:
        da = base / _confere_id(anterior)
        ma = _le_meta(da)
        if ma is None:
            raise FileNotFoundError(lingua.tr("contextos.nao_ha", cid=anterior))
        ant = {"id": anterior, "titulo": ma.get("titulo", anterior)}
    base.mkdir(parents=True, exist_ok=True)
    tmp = base / f".tmp_{uuid.uuid4().hex}"
    tmp.mkdir()
    try:
        tem = {}
        if ant:                                # a lista de arquivos dele fala dos arquivos de lá: fica de fora
            txt = (da / "contexto.md").read_text(errors="replace") if (da / "contexto.md").is_file() else f"# {ant['titulo']}\n"
            (tmp / "anterior.md").write_text(ARQUIVOS_MD.split(txt, 1)[0].rstrip() + "\n")
            tem["anterior.md"] = True
        if conversa:
            (tmp / "conversa.md").write_text(conversa)
            tem["conversa.md"] = True
        if controle:
            _escreve_controle(tmp / "controle", controle)
            tem["controle"] = True
        if rodada and (Path(rodada) / "resumo.md").is_file():
            (tmp / "rodada").mkdir()
            shutil.copyfile(Path(rodada) / "resumo.md", tmp / "rodada" / "resumo.md")
            if (Path(rodada) / "serie").is_dir():
                shutil.copytree(Path(rodada) / "serie", tmp / "rodada" / "serie")
            tem["rodada"] = True
            tem["rodada_nome"] = Path(rodada).name
        if anexos and Path(anexos).is_dir() and any(f.is_file() for f in Path(anexos).iterdir()):
            shutil.copytree(anexos, tmp / "anexos", ignore=lambda d, fs: [f for f in fs if not (Path(d) / f).is_file()])
            tem["anexos"] = True
        meta = dict(versao=VERSAO, titulo=titulo, etiquetas=etiquetas, quando=time.strftime("%Y-%m-%d %H:%M"), autor=autor(),
                    **(extra or {}), **({"continua_de": ant} if ant else {}), tem=tem)
        (tmp / "contexto.md").write_text(contexto_md(meta, resumo))
        (tmp / "resumo.md").write_text(resumo)
        (tmp / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
        cid = _livre(base, f"{time.strftime('%Y-%m-%d_%H%M')}_{slug(titulo)}")
        os.replace(tmp, base / cid)
        return cid
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def _livre(base, cid):
    k, out = 1, cid
    while (base / out).exists():
        k += 1
        out = f"{cid}_{k}"
    return out


def _ia(d):
    return (d / "resumo_ia.md").read_text() if (d / "resumo_ia.md").is_file() else ""


def poe_resumo_ia(base, cid, estado, texto=None, erro=None, modelo=None):
    """O estado do resumo pela IA no meta (gerando | pronto | falhou) e, pronto, o texto em resumo_ia.md e no contexto.md."""
    d = base / _confere_id(cid)
    m = _le_meta(d)
    if m is None:
        raise FileNotFoundError(lingua.tr("contextos.nao_ha", cid=cid))
    m["resumo_ia"] = {k: v for k, v in dict(estado=estado, quando=time.strftime("%Y-%m-%d %H:%M"), erro=erro, modelo=modelo).items() if v}
    if texto is not None:
        (d / "resumo_ia.md").write_text(texto)
    res = (d / "resumo.md").read_text() if (d / "resumo.md").is_file() else ""
    (d / "contexto.md").write_text(contexto_md(m, res, _ia(d)))
    _grava_meta(d, m)
    return m


def muda(base, cid, titulo=None, etiquetas=None, resumo=None):
    """Renomear (o título), etiquetar, ou trocar o resumo (o contexto.md é refeito)."""
    d = base / _confere_id(cid)
    m = _le_meta(d)
    if m is None:
        raise FileNotFoundError(lingua.tr("contextos.nao_ha", cid=cid))
    if titulo is not None:
        m["titulo"] = str(titulo).strip()[:200] or m["titulo"]
    if etiquetas is not None:
        m["etiquetas"] = [str(e).strip()[:40] for e in etiquetas if str(e).strip()][:20]
    res = (d / "resumo.md").read_text() if (d / "resumo.md").is_file() else ""
    if resumo is not None:
        res = str(resumo)[:MAX_TEXTO]
        (d / "resumo.md").write_text(res)
    (d / "contexto.md").write_text(contexto_md(m, res, _ia(d)))
    _grava_meta(d, m)
    return dict(m, id=cid)


def apaga(base, cid):
    d = base / _confere_id(cid)
    if not (d / "meta.json").is_file():
        raise FileNotFoundError(lingua.tr("contextos.nao_ha", cid=cid))
    shutil.rmtree(d)


def exporta(base, cid, anexos=True):
    """O .maisimctx: o zip da pasta do contexto (sem os anexos, se pedido)."""
    d = base / _confere_id(cid)
    if not _tem_meta(d):
        raise FileNotFoundError(lingua.tr("contextos.nao_ha", cid=cid))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f, _ in _arquivos(d):
            rel = f.relative_to(d)
            if anexos or rel.parts[0] != "anexos":     # (o arquivo é aberto antes de a entrada começar: tentar de novo não a duplica)
                grava = lambda f=f, rel=rel: z.write(f, f"{cid}/{rel.as_posix()}")
                _de_novo_meta(d, grava) if rel == Path("meta.json") else arquivos.de_novo(grava)
    return buf.getvalue()


def importa(base, dados, nome=""):
    """Põe um .maisimctx na biblioteca (com um id novo se já houver um igual). Confere tudo antes de escrever: uma pasta só,
    sem caminho absoluto nem "..", até MAX_ARQS arquivos e MAX_BYTES descompactados, meta.json válido e contexto.md."""
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
    except zipfile.BadZipFile:
        raise ValueError(lingua.tr("contextos.zip_invalido"))
    infos = [i for i in z.infolist() if not i.is_dir()]
    if not infos or len(infos) > MAX_ARQS:
        raise ValueError(lingua.tr("contextos.muitos_arquivos", n=len(infos), max=MAX_ARQS))
    if sum(i.file_size for i in infos) > MAX_BYTES:
        raise ValueError(lingua.tr("contextos.grande", mb=MAX_BYTES // 2**20))
    topos = set()
    for i in infos:
        p = Path(i.filename)
        if p.is_absolute() or ".." in p.parts or not p.parts or "\\" in i.filename:
            raise ValueError(lingua.tr("contextos.caminho_invalido", arq=i.filename))
        topos.add(p.parts[0])
    if len(topos) != 1:
        raise ValueError(lingua.tr("contextos.uma_pasta"))
    topo = topos.pop()
    nomes = {Path(i.filename).relative_to(topo).as_posix(): i for i in infos if len(Path(i.filename).parts) > 1}
    if "meta.json" not in nomes or "contexto.md" not in nomes:
        raise ValueError(lingua.tr("contextos.sem_meta"))
    try:
        meta = json.loads(z.read(nomes["meta.json"]))
        assert isinstance(meta, dict) and isinstance(meta.get("titulo"), str)
    except (ValueError, AssertionError):
        raise ValueError(lingua.tr("contextos.meta_invalido"))
    base.mkdir(parents=True, exist_ok=True)
    tmp = base / f".tmp_{uuid.uuid4().hex}"
    try:
        for rel, i in nomes.items():
            alvo = tmp / rel
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_bytes(z.read(i))
        meta["importado"] = {"quando": time.strftime("%Y-%m-%d %H:%M"), "arquivo": Path(str(nome)).name, "autor_original": meta.get("autor", "")}
        (tmp / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
        cid = _livre(base, slug(topo) if ID.fullmatch(topo) else f"{time.strftime('%Y-%m-%d_%H%M')}_{slug(meta['titulo'])}")
        os.replace(tmp, base / cid)
        return cid
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def poe_na_conversa(base, ids, pasta_conversa):
    """A pasta da conversa fica com exatamente estes contextos em contextos/<id>/ (cópia feita a cada pedido: um contexto
    renomeado, mudado ou apagado na biblioteca acompanha). Devolve os que existem: [{id, titulo}]."""
    destino = pasta_conversa / "contextos"
    ok = []
    if destino.is_dir():
        for d in destino.iterdir():
            if d.name not in ids:
                shutil.rmtree(d, ignore_errors=True) if d.is_dir() else d.unlink()
    for cid in ids:
        try:
            d = base / _confere_id(cid)
        except ValueError:
            continue
        m = _le_meta(d)
        if m is None:
            continue
        alvo = destino / cid
        shutil.rmtree(alvo, ignore_errors=True)
        shutil.copytree(d, alvo)
        ok.append({"id": cid, "titulo": m.get("titulo", cid)})
    return ok
