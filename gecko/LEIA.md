# MaiSim / gecko — o GeckoCIRCUITS dentro do navegador
O GeckoCIRCUITS roda aqui na máquina numa tela virtual (Xvfb) e aparece numa aba do navegador pelo noVNC: é a janela
de verdade, com menus, diálogos e edição do circuito. Crédito: GeckoCIRCUITS, simulador de código aberto
(github.com/geckocircuits/GeckoCIRCUITS, GPLv3), montado por `construir.sh`: o original num commit fixo mais os patches
de `patches/`: `0001` a leitura e a escrita em lote pela interface remota; `0002` os nomes das peças escondidas (as duas
fontes "U" de dentro da relutância não linear, NLRel, ficavam com os nomes U.1 e U.2 para sempre — nem apagar nem um
circuito novo os soltava, e criar uma fonte U.1 dava "nome em uso"; achado da vistoria dos componentes, 24/10). `0003`: o
Gecko sem quem olhe a tela — com `-Dmaisim.oculto=true` a janela principal não aparece (o MaiSim é a tela; o Windows usa,
sem tela virtual) e, com `-Dmaisim.dialogos=ARQUIVO`, uma vigia dentro do próprio Gecko acha cada diálogo (erro, aviso),
anota "título TAB texto" no arquivo e aperta o botão padrão: um pedido nunca fica esperando um OK que ninguém vê, no Linux
e no Windows, sem X11 (o simu lê o arquivo e avisa a página). `0005`: `simulateStepsAveraged`, os passos com a média de
saídas escolhidas lidas depois de cada um (o STEPA do motor: as perdas do FLOW, cuja de chaveamento dura um passo só, vão
ao scope como a média do intervalo entre amostras). `0006`: o nome da grandeza no bloco Grandeza da máquina (VIEWMOT)
estável — o Gecko punha o nome da máquina na frente de novo a cada abertura ("M-DC.1M-DC.1.n [rpm]"…) e trocava o campo
depois de cada simulação (o circuito parecia sem salvar); agora fica sempre "M-DC.1.n [rpm]". `0007`: os blocos de controle
quebrados (v0.3.1) — o POW (x^y) com as duas entradas de verdade (o calculador nascia com uma: ligar a 2ª não valia e o
passo dava ArrayIndexOutOfBounds); a TF com o termo de 2ª derivada dividido por dt² (era por dt: um numerador com 2 graus a
mais que o denominador dava a 2ª derivada vezes dt², quase nada); no `PolynomTools` do diálogo da TF (polos e zeros →
polinômios), a parte imaginária somada com a imaginária (somava a real: raízes complexas depois de uma real davam os
coeficientes errados) e o corte dos zeros do fim pelo módulo e sem passar do índice 0 (com ganho negativo, ia até −1 e
caía), e o resto da divisão de polinômios nunca mais longo que o denominador (o arredondamento deixava um coeficiente
"quase zero" e a TF lia o vetor de estado no índice −1); o DELAY conta os passos com tolerância (T = 70 µs com Δt = 10
µs dava 6,999… → 6 passos; agora 7); e a TF nova nasce 1/(1 + 1e-3 s) em modo polinômio (era 1/1, e o
diálogo, no modo polos e zeros, a refazia com o polo 2 e o zero 1 de enfeite: (s − 1)/(s − 2), instável). Os circuitos
salvos antes não mudam: o arquivo guarda os polinômios e o modo. O MaiSim escreve a TF pelo arquivo (`editor/mede` tipo H),
como os medidores. `0008`: `simulateStepsSampled`, muitas amostras numa chamada — para cada uma, os passos dela, a leitura das
saídas pedidas no fim e a média das de perda (FLOW) a cada passo, os mesmos números do `simulateSteps` + `getOutputs` (e do
`simulateStepsAveraged`) amostra a amostra (o STEPS do motor: a rodada sem controle em Python vai em blocos, sem duas idas e
voltas até o Gecko por amostra; ~0,3 ms cada, contra ~1 µs de cálculo por passo no buck). Um passo que falha encerra o bloco
depois do registro daquela amostra, como o `simulateSteps` engole o erro e segue. `0009`: `initialOutputs`, as saídas em t = 0
sem passo nenhum (o INICIAL do motor): depois do `initSimulation`, as tensões e temperaturas da solução inicial que o próprio
Gecko faz com as condições iniciais (uC(0), Temp(0); a solução dele é tomada em t = −1 ns: uma senoide sai −7e-5 V em vez de 0)
vão aos medidores, a máquina como começa, e os blocos de controle são calculados uma vez em t = 0 com passo zero (o
integrador dá y0, a portadora o valor de t = 0); um FLOW das perdas de um Pv dá 0 (o cálculo das perdas guarda o último
valor da rodada anterior até o 1º passo) e um valor não finito (uma derivada em t = 0) dá 0. O estado mexido nessa conta
some no `initSimulation` seguinte (o servidor inicializa de novo antes de andar). As chaves ainda não leram o GATE em t = 0
(o Gecko as comanda no 1º passo): a tensão de uma chave aberta sai do divisor das resistências de bloqueio. `0010`:
`prepareControlSteps` e `stepControl`, um período de amostragem do controle em Python numa chamada (o PREP e o STEPC do
motor): o PREP registra uma vez os nomes lidos no fim, os das médias (perdas) e os CONST que a rodada escreve; o STEPC anda
n passos com as escritas (deslocamento, índice, valor) antes dos passos certos e na ordem delas, os trechos entre duas
escritas como o `simulateSteps`/`simulateStepsAveraged` e as escritas como o `setParameter(…, "const", …)` — devolve, por
trecho, o tempo no fim, os passos feitos e as médias, e depois os valores lidos: os mesmos números das chamadas separadas.
`0011`: `stepControlSampled`, o `stepControl` com as amostras de dentro do período (o STEPCS do motor): a cada k passos, o
tempo, o passo, os valores lidos e as médias das perdas desde a amostra anterior, e no fim a cauda (as médias desde a última);
os passos, as escritas e os números dos trechos são os do `stepControl` (as leituras a mais não mudam a simulação).
`0012`: os blocos de controle giram (o `rotiereSymbol()` do bloco era vazio: eles ficavam sempre para baixo); os terminais
acompanham a orientação, então um fio ligado a um bloco girado conecta na simulação. `0013`: um nome sem o caminho da folha
é o da folha principal (com uma peça de mesmo nome dentro de um subcircuito, o Gecko dizia "Name ambiguousness error"; a
de dentro se chama pelo caminho, `SUBCIRCUIT.1#GATE.2`). `0014`: o fim da simulação sem a espera de 300 ms (o
`lastUpdateOfScope` dormia para não brigar com a atualização das janelas de scope do Gecko, que o MaiSim nunca abre: só
espera com uma delas na tela; cada rodada termina ~0,25 s antes, os números iguais bit a bit). `0015`: o erro do início
da simulação volta a quem pediu (o `initializeSimulation` da interface remota só o imprimia: um medidor num nó que só toca
pinos de CI ou de subcircuito — "references to a disabled component" — deixava a rodada andar num núcleo sem preparo, toda
em zero e sem aviso; agora o simu mostra o medidor, o nó e o que fazer). `0016`: a rodada sem fim (a bancada, o INITB do motor): o
`initSimulationEndless` inicia a simulação sem o tempo final (o fim do núcleo vai para 1e30 s), desliga a cópia por passo dos
sinais para o contêiner global do Gecko (o `writeData`: um índice `int` que parava o Gecko depois de 2³¹ passos, ~36 min com
Δt = 1 µs, e uma memória sem fim com blocos SCOPE do Gecko — as janelas SCOPE dele ficam vazias na bancada; o MaiSim lê pelos
medidores) e não grava o tempo final no circuito (o INIT comum o grava: o Salvar levaria o tfim enorme). Um circuito com o bloco
CISPR16 ativo é recusado (ele guarda tfim/Δt amostras; o desativado o Gecko nem monta). O INIT seguinte é o comum de novo.
`0017`: um voltímetro mede também um nó que só toca pinos de CI ou de subcircuito (o `findIndexFromLabelInSheet` só procurava
o rótulo nas peças soltas da folha; o pino é um terminal de dentro, já na lista, no mesmo nó); vale o rótulo da folha e do
domínio do medidor (um medidor de dentro de um CI pegava o nó de fora de mesmo nome, e um do circuito, o do magnético); um nó em
que nada está ligado é recusado (ele sai da rede, e o índice dele ficava no 0: a tensão de outro nó), e um nó só de pinos vazios
(ou de peças com todas as pontas nele) sai da rede (nada o define, e a matriz ficava singular). `0018`: um pino encostado no
meio de um fio em U liga (a caixa que o `geometricOnSamePotential` compara antes dos pontos vinha só das duas pontas do fio, e
um pino fora dela ficava desligado, com a bolinha de ligação no desenho); o fio de uma peça em curto vai direto de uma ponta à
outra (numa peça virada ele passava além dela e encostava no pino vizinho). `0019`: o gerador retangular (a fonte de sinal
`RECTANGLE`) sem atraso: a onda sai dos ciclos contados a partir do tempo da simulação (a subida em t = fase/(2πf) + k/f),
e não mais de uma triangular somada passo a passo e cortada em ±1, que fazia cada meio período durar um número inteiro de
passos (60 Hz com passo de 1 µs: 0,029° de atraso por ciclo) e achava a partida em passos de 1/1000 do período (até 0,36°);
uma borda a menos de um milésimo de passo depois do tempo de um passo conta nele, e um PWM com período de um número inteiro de
passos tem o mesmo número de passos em todo ciclo. `0020`: a fonte triangular (`TRIANGLE`, a portadora do PWM) sem deriva: a
onda sai dos ciclos contados a partir do tempo da simulação, como no `0019`, e não mais de uma soma passo a passo cortada em
±amplitude, que quase nunca caía em cima do pico e fazia cada meio período durar um número inteiro de passos, muitas vezes um a
mais (a portadora de 20 kHz com passo de 1 µs: 52 passos por período em vez de 50, 19,2 kHz; 60 Hz com 1 µs: 0,029° por ciclo)
e achava a partida em passos de 1/1000 do período (até 0,36°); o valor de um passo continua sendo o do fim dele (o código
antigo andava um passo antes de escrever: a portadora que não derivava, como a de 20 kHz com 0,5 µs, fica onde estava), e um
cruzamento a menos de um milésimo de passo depois dele conta nele (o PWM que cruza a portadora em cima de um passo tem o mesmo
número de passos em todo ciclo). O `0020` também faz as duas fontes (a retangular do `0019` e a triangular) contarem o tempo em
passos inteiros (`StepTime`): o Gecko soma o tempo passo a passo, e a soma se afasta de n·Δt; depois de uns 7 milhões de passos
(0,7 s com passo de 0,1 µs) passa de um milésimo de passo, e daí em diante uma borda em cima de um passo pulava, em alguns
ciclos, para o passo seguinte.

**Tudo de uma vez (recomendado):** em `app/`, `npm run maisim` sobe o scope, o simulador, este Gecko e a página, e o
Ctrl+C derruba o que ele subiu (o Gecko só se não houver circuito sem salvar; ver `app/scripts/maisim.sh`).
**Subir só o Gecko:** `gecko/sobe.sh [modelo.ipes]` (padrão: uma cópia do exemplo do buck em `$MAISIM_CACHE/gecko/`).
**Parar:** `para.sh` (só os processos que o sobe.sh subiu). Portas e tela virtual: `config/padrao.env` (o `.env` da
raiz muda o que for seu).
**Abrir:** pelo MaiSim, **http://localhost:7100/maisim/gecko/** (fora do menu lateral: é o "backend", só para depurar o
Gecko; pelo lançador, só com `MAISIM_TELA_GECKO=1` no `.env`, desligada por padrão; a página encaminha /maisim/gecko,
websocket incluído, e entrega a senha da tela, sorteada a cada partida; **só para ver**: o x11vnc roda com `-viewonly`).
Direto em http://localhost:7105/ a tela não abre (sem a senha): a página diz para abrir pelo MaiSim. A página é o
index.html desta pasta: barra com o estado da conexão, tela cheia, a tela do Gecko pelo núcleo do noVNC (reconecta
sozinha) e o menu lateral do MaiSim (/maisim-nav.js do maisim-app). O sobe.sh monta a pasta servida em ~/.cache/maisim/gecko/web
(essa página + atalho novnc/ para o noVNC do sistema).

Pacotes: `sudo apt install -y xvfb x11vnc novnc websockify openbox`. Portas (config/padrao.env): MAISIM_PORTA_VNC
(7106) e MAISIM_PORTA_TELA (7105, noVNC), só em localhost; MAISIM_PORTA_GECKO (7103, a interface remota do Gecko, que ele
abre em todas as interfaces); MAISIM_PORTA_MOTOR (7104, o motor do editor, `simu/motor`), só em 127.0.0.1. O sobe.sh sobe o
motor (compila o motor se o .java for mais novo); o para.sh derruba tudo.

## Cuidados
- **Modelo:** o padrão é uma cópia, então salvar pela tela não mexe no modelo do repositório. Passar um modelo do
  repositório como argumento faz o Gecko trabalhar nele.
- **Pasta pessoal própria:** o Gecko guarda `~/.GeckoCIRCUITS/autoBackup.ipes` e as preferências, comuns a todas as
  instâncias; um autoBackup mais novo que o modelo trava o Gecko num diálogo ("carregar o backup?"). Por isso o sobe.sh
  dá ao Java a pasta pessoal `~/.cache/maisim/gecko/home` (`-Duser.home`): este Gecko não vê nem mexe no autoBackup dos
  outros e sobe sem diálogo. Se algum diálogo aparecer, responder pelo navegador; o sobe.sh avisa quando o Gecko não
  fica pronto em 60 s.
- **Alterações não salvas:** o para.sh não derruba o Gecko se o título mostra o modelo com * (alteração não salva);
  salvar pelo navegador ou usar `para.sh -f`. O autoBackup que uma sessão deixa (inclusive com edições não salvas) é
  guardado pelo próximo sobe.sh em `~/.cache/maisim/gecko/backups/autoBackup_<data>.ipes`, e o Gecko sobe sem o diálogo.
- **Outro Gecko aberto:** esta instância usa outra porta (43050) e não tem ponte; não é co-simulação e não interfere
  na rodada de outro chat.
- **WSL:** `/tmp/.X11-unix` é do WSLg e só de leitura, então o Xvfb fica no socket abstrato (DISPLAY=:99 funciona);
  o x11vnc desiste se vê `WAYLAND_DISPLAY`, então o sobe.sh roda ele sem essa variável.
- **Gerenciador de janelas:** com o openbox instalado (`sudo apt install -y openbox`), o sobe.sh o liga na tela
  virtual: as janelas ganham borda, se movem e vêm para a frente, e a janela principal do Gecko abre maximizada (regra
  pelo título "… - GeckoCIRCUITS" numa cópia da configuração padrão, em ~/.cache/maisim/gecko/openbox_rc.xml). Sem ele,
  as janelas ficam paradas, sem borda, com faixa preta em volta.
- Primeiro teste (17/10): o clique no navegador fechou o diálogo do autoBackup, o Gecko ficou pronto e o menu
  Simulation abriu, pela página do MaiSim (Vite) e direto.
