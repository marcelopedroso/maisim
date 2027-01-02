<p align="center"><img src="app/public/marca/maisim-logo.svg" alt="MaiSim" width="360"></p>

# MaiSim

[English](README.md) | **Português**

[![verify](https://github.com/marcelopedroso/maisim/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/marcelopedroso/maisim/actions/workflows/verify.yml) [![full suite](https://github.com/marcelopedroso/maisim/actions/workflows/full-suite.yml/badge.svg?branch=main)](https://github.com/marcelopedroso/maisim/actions/workflows/full-suite.yml) [![packages: Windows · Linux · ARM · Android](https://img.shields.io/github/actions/workflow/status/marcelopedroso/maisim/pacotes.yml?branch=main&label=packages%3A%20Windows%20%C2%B7%20Linux%20%C2%B7%20ARM%20%C2%B7%20Android&logo=github)](https://github.com/marcelopedroso/maisim/actions/workflows/pacotes.yml) [![release](https://img.shields.io/github/v/release/marcelopedroso/maisim?label=release&color=7c3aed)](https://github.com/marcelopedroso/maisim/releases/latest) [![license: GPL-3.0](https://img.shields.io/github/license/marcelopedroso/maisim?color=blue)](LICENSE) [![CodeQL](https://github.com/marcelopedroso/maisim/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/marcelopedroso/maisim/actions/workflows/codeql.yml) [![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/marcelopedroso/maisim/badge)](https://scorecard.dev/viewer/?uri=github.com/marcelopedroso/maisim) [![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17002/badge)](https://www.bestpractices.dev/projects/17002) [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24913880.svg)](https://doi.org/10.5281/zenodo.24913880)

**Simulador de circuitos gratuito e de código aberto, com IA: potência, analógica, digital, controle analógico e controle digital.**

O MaiSim roda no seu navegador, na sua máquina, com o [GeckoCIRCUITS](https://github.com/geckocircuits/GeckoCIRCUITS)
como motor de simulação. Você monta o circuito, escreve o controle digital em C ou Python, simula e mede, e pode pedir a
um assistente de IA (Claude Code) que vê o circuito, o código de controle e as rodadas. O mesmo C que rodou na simulação
pode ser exportado para TI C2000, STM32, Simulink/OPAL-RT, Typhoon HIL, PLECS e FPGA (Vitis HLS).

> A interface é em português e em inglês: na primeira vez segue o idioma do navegador, e o botão PT/EN no pé do menu
> lateral troca.

| Módulo | O que faz | Documentação |
|---|---|---|
| **simu** (`/maisim/simu`) | o editor de circuitos (paleta, fios, subcircuitos, variáveis globais), o controle digital em C ou Python amostrado a cada Ts, as rodadas e a conversa com a IA | [`simu/LEIA.md`](simu/LEIA.md), [`simu/GUIA_CONTROLE.md`](simu/GUIA_CONTROLE.md) |
| **scope** (`/maisim/scope`) | os gráficos das rodadas: ao vivo, comparar duas rodadas, seções e painéis, vistas exportáveis | [`scope/LEIA.md`](scope/LEIA.md) |
| **figuras** (`/maisim/figuras`) | figuras para artigo a partir das rodadas gravadas: gráficos empilhados ou lado a lado, estilos de revista (IEEE, Elsevier, MDPI, tese, slides), Times New Roman/STIX/Arial, PDF, SVG e EPS (vetoriais, as fontes embutidas) e PNG/TIFF a 600 dpi, comparando quantas rodadas quiser (matplotlib); cada figura também como pacote MATLAB (os dados em `.mat` + o script `.m` que a redesenha), e um `.mat` do MATLAB entra como uma rodada para comparar | [`scope/figura.py`](scope/figura.py) |
| **gecko** (`/maisim/gecko`) | a janela do GeckoCIRCUITS de verdade, numa tela virtual, aberta no navegador (noVNC), para depurar o Gecko; desligada por padrão (`MAISIM_TELA_GECKO=1` no `.env`) | [`gecko/LEIA.md`](gecko/LEIA.md) |
| **app** | a página inicial e o menu lateral (servidos pelo Python, `app/pagina.py`), que levam aos outros módulos; instalável como aplicativo (PWA) | [`app/public/marca/LEIA.md`](app/public/marca/LEIA.md) |

Exemplos prontos ficam em [`exemplos/`](exemplos/), com os medidores no lugar:

- **potência:** buck, boost, buck-boost, ponte H CC, inversores em meia ponte, em ponte completa e trifásico,
  retificadores monofásico, trifásico e trifásico controlado;
- **analógica e digital:** filtro ativo com o TL072, oscilador com o 555, lógica com a família 74HC, reguladores lineares
  (7805, LM317), medição de corrente (LM358, INA240, ACS712), optoacopladores e acionadores de porta (PC817, TLP250, IR2110);
- **controle analógico:** conversores regulados por um CI de controle (SG3525, TL494, UC3843);
- **controle digital:** PI de corrente, buck com o PWM e o PI no código, modulação por vetores espaciais, acionamento de
  motor CC e de PMSM.

## Baixar

| | |
|---|---|
| **Windows** (Microsoft Store) | <a href="https://apps.microsoft.com/detail/9NT6S0SV4XCB?cid=github-readme"><picture><source media="(prefers-color-scheme: dark)" srcset="https://get.microsoft.com/images/pt-br%20dark.svg"><img src="https://get.microsoft.com/images/pt-br%20light.svg" alt="Baixe na Microsoft Store" height="44"></picture></a> |
| **Windows** (instalador) | [**MaiSim-Setup.exe**](https://github.com/marcelopedroso/maisim/releases/latest/download/MaiSim-Setup.exe) |
| **Linux** (AppImage, sem instalar) | [**MaiSim-x86_64.AppImage**](https://github.com/marcelopedroso/maisim/releases/latest/download/MaiSim-x86_64.AppImage) |
| **Linux ARM** (aarch64: Raspberry Pi 4/5, notebooks ARM; experimental) | [**MaiSim-aarch64.AppImage**](https://github.com/marcelopedroso/maisim/releases/latest/download/MaiSim-aarch64.AppImage) · em pasta, para o Android: [**MaiSim-aarch64.tar.gz**](https://github.com/marcelopedroso/maisim/releases/latest/download/MaiSim-aarch64.tar.gz) |
| **Android** (celulares ARM de 64 bits; o app, sem Termux) | [**MaiSim-Android.apk**](https://github.com/marcelopedroso/maisim/releases/latest/download/MaiSim-Android.apk) |
| Versões anteriores e de teste (`-rc`) | [Releases](https://github.com/marcelopedroso/maisim/releases) |

Cada arquivo tem o seu `.sha256` ao lado, na página de Releases, e um atestado de procedência assinado pelo GitHub (como conferir: [SECURITY.md](SECURITY.md)). Vai tudo dentro (Python, Java, GeckoCIRCUITS): depois de
baixar, não precisa de internet nem de instalar mais nada. A exceção é o app do Android: pequeno para baixar, ele se monta
sozinho na primeira abertura.

- **Microsoft Store: Windows 10 (2004+) ou 11, 64 bits.** Instala sem o aviso do SmartScreen e atualiza sozinho. Uma
  versão nova pode chegar lá alguns dias depois do instalador.
- **Instalador: Windows 10 (1809+) ou 11, 64 bits**, cerca de 250 MB, Edge ou Chrome; instala só para o seu usuário, **sem
  administrador**. Instalar uma versão nova por cima da antiga atualiza e mantém os seus circuitos e configurações. O
  instalador ainda não tem assinatura de código: se o SmartScreen avisar, escolha **Mais informações → Executar assim
  mesmo**. Veja a **[política de assinatura de código](CODE_SIGNING_POLICY.md#política-de-assinatura-de-código)**.
- **Linux x86_64** (glibc 2.17+) com o Xvfb (`sudo apt install xvfb`): `chmod +x MaiSim-x86_64.AppImage` e execute.
- **Linux ARM (aarch64), experimental**: o mesmo, com o `MaiSim-aarch64.AppImage`. Mais lento que num PC (um Raspberry
  Pi 5 roda os exemplos; rodadas longas demoram mais).
- **Android 10+ (ARM de 64 bits), experimental**: instale o `MaiSim-Android.apk` (o Android pede uma vez para permitir
  instalar pelo navegador) e abra. Na primeira abertura ele monta a base Linux que vem dentro do app e baixa o MaiSim (uns
  175 MB, alguns minutos; se a internet cair, continua de onde parou). Precisa de 1 GB livre. Depois o MaiSim abre no app do
  celular: abas Início, Circuito, Scope, Controle e IA, feitas para o toque. Roda tudo no próprio celular. Os circuitos ficam no app; Início → Ajustes → Atualizar atualiza o MaiSim; Exportar
  `.msd` leva um circuito, o controle e as rodadas para o PC. Sem Termux. (Quem desenvolve ainda pode rodar num Ubuntu
  dentro do [Termux](https://termux.dev): `curl -fsSL https://raw.githubusercontent.com/marcelopedroso/maisim/main/pacote/android/instala.sh | bash`.)
- **IA (opcional):** uma conta Claude. No Windows, o MaiSim instala o Claude Code para você, pela janela de contas da IA.

Os seus circuitos e rodadas ficam numa pasta à vista: `Documentos\MaiSim` no Windows (dá para escolher outra ao
instalar), `~/MaiSim` no Linux.

Para mexer no código, rode a partir do código-fonte (abaixo).

## Rodar a partir do código-fonte (para programadores)

### Requisitos

Linux (testado no Ubuntu 22.04 e no WSL2):

- **Python 3** com **numpy** (e o **matplotlib**, para o módulo Figuras: `pip install matplotlib`);
- **Java 11 (JDK)**, **Maven** e **git**, para construir o GeckoCIRCUITS;
- **Node.js 22** só para rodar os testes de tela (a página é servida pelo Python, `app/pagina.py`);
- a tela virtual e o noVNC: `xvfb x11vnc novnc websockify x11-utils libxtst6` (mais o `openbox`, opcional, para as
  janelas do Gecko terem borda e abrirem maximizadas).

```bash
sudo apt install -y python3 python3-numpy openjdk-11-jdk maven git xvfb x11vnc novnc websockify x11-utils libxtst6 openbox
```

O MaiSim trabalha com a IA instalada no seu computador (opcional): o [Claude Code](https://claude.com/claude-code)
(`claude`). O login é feito pela própria tela do MaiSim e fica numa pasta separada (`~/.claude-maisim`), sem mexer no
seu login de sempre. Outras IAs (por exemplo, um modelo local) podem vir depois.

### Instalar e rodar

```bash
git clone https://github.com/marcelopedroso/maisim.git && cd maisim
simu/vendor.sh                # o editor de código (Monaco) aqui, para o MaiSim funcionar sem internet
gecko/construir.sh            # o GeckoCIRCUITS original num commit fixo + o patch do MaiSim → gecko/build/gecko-lote.jar
app/scripts/maisim.sh --abrir # sobe tudo e abre a janela do MaiSim (ou: cd app && npm run abrir)
```

Com `--abrir` ele usa o mesmo lançador do instalador do Windows e do AppImage (`app/lancador.py`): fechar a última janela
do MaiSim desliga o MaiSim uns 20 s depois (nunca no meio de uma rodada; o Gecko fica se houver circuito sem salvar), e
rodar de novo com o MaiSim no ar só abre a janela outra vez. No WSL a janela abre no Chrome ou no Edge do Windows
(`MAISIM_NAVEGADOR` escolhe outro navegador, com opções). Sem `--abrir` (`npm run maisim`, ou `app/scripts/sobe_fundo.sh`
em segundo plano) o MaiSim fica no ar até o Ctrl+C (ou `app/scripts/para_fundo.sh`), com a janela aberta ou não;
`MAISIM_PAGINA=vite` serve a página pelo Vite nesse modo.

**No Windows com o WSL, um atalho na área de trabalho:** `app/scripts/atalho_windows.sh` (rodado uma vez no WSL) cria o
**MaiSim (dev)** na área de trabalho do Windows. Dois cliques ligam o MaiSim no WSL com o `--abrir` e abrem a janela,
sem janela de console. Para a janela com o ícone grande na barra de tarefas, instale o MaiSim como app no Chrome ou no
Edge uma vez (⋮ → Transmitir, salvar e compartilhar → Instalar página como app) e ponha o id do app (aparece em
`chrome://web-app-internals`) no `.env` como `MAISIM_APP_ID=…`: o lançador passa a abrir o app instalado em vez de uma
janela `--app` comum. `--remover` apaga o atalho.

Abra **http://localhost:7100**. Para usar outra porta, passe com `-p`: `npm run maisim -- -p 8100` serve a página na 8100
e os outros serviços nas portas logo depois (8101–8106). Para ficar de vez com outra porta, uma linha num `.env` na raiz:
`MAISIM_PORTA=8100` (útil quando a 7100 já está em uso na sua máquina). As portas (7100–7106 por padrão, só `localhost`) e as pastas ficam
em [`config/padrao.env`](config/padrao.env); para mudar de vez na sua máquina, crie um `.env` na raiz do repositório só
com o que muda.

Os seus dados (circuitos, subcircuitos, rodadas, contextos da IA) ficam em `~/.local/share/maisim`; o que dá para
refazer (estado do editor, conversas, registros, Gecko), em `~/.cache/maisim`.

## Levar um circuito para outra máquina

Na página inicial, **Exportar**, na linha de um circuito, grava um arquivo `<nome>.msd`: o circuito (com os subcircuitos),
o controle, a aparência e o layout padrão do scope, e as rodadas que você marcar (nenhuma por padrão; o tamanho estimado
aparece antes). **Importar…**, no cabeçalho de Circuitos, lê um `.msd` em qualquer MaiSim (Windows, WSL ou Linux), mostra
o que vem e, se o nome já existe, sugere `<nome>_2` (substituir pede confirmação). As rodadas chegam ligadas ao circuito
importado. Um `.msd` é um zip com um `manifest.json` que lista cada arquivo com o SHA-256; nada é gravado se algum não conferir.

## Testes e como contribuir

Tudo entra por pull request, com os testes rodando no GitHub Actions (testes de API em Python e de tela com o
Playwright, numa instância de teste isolada). O fluxo, as versões e como rodar os testes na sua máquina estão no
[`CONTRIBUTING.md`](CONTRIBUTING.md) (em inglês) e no [`simu/validacao/LEIA.md`](simu/validacao/LEIA.md).

## Como citar o MaiSim

Se você usar o MaiSim num artigo, numa dissertação ou num material de aula, cite-o. Os dados da citação estão no
[`CITATION.cff`](CITATION.cff); no GitHub, **Cite this repository** (na barra da direita) dá a citação em APA e BibTeX.
Cada versão fica arquivada na [Zenodo](https://doi.org/10.5281/zenodo.24913880): o DOI abaixo, [`10.5281/zenodo.24913880`](https://doi.org/10.5281/zenodo.24913880),
vale para todas as versões; a página da Zenodo traz também o DOI de cada versão. Ponha a versão que você usou (a que
aparece embaixo da marca, no menu lateral, ou a do [`VERSION`](VERSION)):

```bibtex
@software{pedroso_maisim,
  author  = {Pedroso, Marcelo Dias},
  title   = {{MaiSim}: open-source power electronics simulation and control platform},
  year    = {2027},
  version = {0.10.1},
  doi     = {10.5281/zenodo.24913880},
  url     = {https://github.com/marcelopedroso/maisim}
}
```

## Licença

[GNU GPL v3](LICENSE). Autor: Marcelo Pedroso.

## Créditos

- **[GeckoCIRCUITS](https://github.com/geckocircuits/GeckoCIRCUITS)** (GPLv3): o simulador de circuitos por trás do
  MaiSim. O `gecko/construir.sh` baixa o original num commit fixo e aplica o patch de [`gecko/patches/`](gecko/patches/)
  (leitura e escrita em lote pela interface remota); o código-fonte dele não faz parte deste repositório.
- **[KaTeX](https://katex.org)** (MIT): as equações nas respostas da IA, em [`simu/static/katex/`](simu/static/katex/)
  com a licença dele.
- **[uPlot](https://github.com/leeoniya/uPlot)** (MIT): os gráficos do Scope, em [`scope/static/`](scope/static/). **[marked](https://github.com/markedjs/marked)** (MIT):
  o guia do controle e as notas de versão, em [`simu/static/`](simu/static/). Cada um vai com a licença dele.
- **[Monaco Editor](https://microsoft.github.io/monaco-editor/)** (MIT): o editor de código. **[TinyCC](https://bellard.org/tcc/)** (LGPL v2.1): compila o controle em C.
- **[noVNC](https://novnc.com)** (MPL 2.0) e **websockify** (LGPLv3), do sistema: a tela do Gecko no navegador.
- **[Vite](https://vite.dev)** (MIT): o servidor da página na versão de programador (`npm run maisim`). **[Playwright](https://playwright.dev)** (Apache 2.0): os
  testes de tela.
- **IA:** o MaiSim chama o programa oficial [Claude Code](https://claude.com/claude-code) (Anthropic), sem modificação;
  ele segue os próprios termos de uso. O MaiSim não tem vínculo com a Anthropic.
- **Logo:** conceito e direção de Marcelo Pedroso, desenhado com o Claude ([`app/public/marca/`](app/public/marca/)).
