# Guia do Controle — MaiSim / simu

Este guia explica como o código de controle (`controle.py`, painel **Controle** do `/maisim/simu`) conversa com a simulação
no GeckoCIRCUITS. Ele cobre onde se configura cada coisa, a linha do tempo de uma amostra e o atraso de uma atuação até o
circuito. Também traz os cuidados que evitam resultados errados, os dois exemplos prontos e, no fim, o roteiro para quem
automatiza (inclusive o Claude Code). Os números citados foram medidos neste MaiSim: os scripts dos ensaios estão em
`simu/validacao/` e as rodadas de referência dos exemplos em `~/.local/share/maisim/rodadas/`. O que ainda não foi
testado está marcado como tal.

## 1. O que acontece numa rodada

O Gecko integra o circuito com passo fixo Δt. O controle é amostrado com período Ts = n·Δt (n inteiro). A cada amostra k,
no instante t_k = k·Ts:

1. o servidor lê as medidas no instante t_k (`m`);
2. chama `passo(t_k, m, p, e)` do seu código, num processo Python separado;
3. escreve as atuações devolvidas nos blocos **CONST** marcados como atuação;
4. manda o Gecko andar n passos (Ts).

```
   amostra k (t_k = k·Ts)                           amostra k+1 (t_k + Ts)
   │ m = medidas em t_k                             │ m = medidas em t_k + Ts
   │ a = passo(t_k, m, p, e)                        │
   ├────Δt────┼────Δt────┼──── … ────┼────Δt────────┤
   └─ o circuito sente a em t_k + d·Δt (d do painel: logo = 1, amostra = n, ou latência τ)
```

A atuação fica valendo até ser escrita de novo. Se `passo()` não devolver um atuador numa amostra, o CONST mantém o
último valor.

## 2. Onde se configura cada coisa

| O quê | Onde | Observações |
|---|---|---|
| Δt (passo do Gecko) e tempo final | botão **⚙** (Parâmetros da simulação), ao lado do ▶, que roda com eles sem perguntar | Ao abrir um modelo diferente do último, a tela adota o Δt e o tempo final gravados no `.ipes` (o Gecko guarda os da última rodada). Assim um modelo feito para Δt = 1 µs não roda com o Δt que sobrou de outro. Reabrir o mesmo modelo não mexe no que você escolheu. |
| amostra do scope a cada | botão **⚙**, ao lado do ▶ | O intervalo entre as amostras do scope (ex.: `2µ`; o ⚙ mostra quantas amostras dá). Com o controle ligado e o intervalo menor que o Ts, o scope grava também dentro do Ts; maior, a cada `cada` períodos de controle (o painel mostra quantos). |
| Ts | painel Controle | Vira n = round(Ts/Δt) passos; o código recebe o efetivo em `p["Ts"] = n·Δt`. Ts menor que Δt vira Δt. O painel avisa quando Ts não é múltiplo de Δt e mostra quantas vezes `passo()` vai rodar. |
| atraso da atuação | painel Controle | **logo** (t + Δt), **amostra seguinte** (t + Ts, como num DSP que atualiza o PWM na amostra seguinte) ou **latência** τ (t + round(τ/Δt)·Δt, entre Δt e Ts). |
| atuações | painel Controle, lista **atuações** | Cada bloco CONST do circuito é um atuador possível; o nome no código é o rótulo da saída dele (ou o nome do bloco). Dentro de um subcircuito, leva o nome dele na frente: `Sub_1_x` para o SUBCIRCUIT.1 do Gecko, ou o nome que você deu ao bloco (renomeado `filtro`: `filtro_x`). O painel mostra aonde cada um chega (ex.: `CONST.1 → chave S.1`). |
| medidas | automáticas | Na folha principal, as saídas dos blocos de controle e dos medidores (nome = rótulo da saída; um bloco de várias saídas, como o abc>>dq, dá uma medida por saída: sem rótulo, `<bloco>_<saída>`, ex. `ABCDQ_1_d`); dentro dos subcircuitos, os medidores e as tags, com o nome do subcircuito na frente (`Sub_1_vCSm`; renomeado `SM1`: `SM1_vCSm`). São as chaves de `m` e as colunas do scope; no painel do componente, duas caixinhas dizem para onde vai cada uma: **→ Scope** (coluna gravada na rodada) e **→ Controle** (chave de `m`). Só no controle, ela não é gravada (rodadas menores), e o código ainda a manda ao scope com `scope("x", m["x"])`; só no scope, ler `m["x"]` é erro. A **tag** (paleta, aba Measure) dá a qualquer ponto de controle o nome que se quiser: por exemplo, um voltímetro de dentro de um subcircuito sai por um Control Terminal e, no Main, a tag dá o nome. |
| parâmetros | painel Controle | `p["nome"]`; ganhos, referências, limites. Podem mudar no meio da rodada por um acionamento. |
| acionamentos | painel Controle | Mudanças no tempo, com ou sem o controle: um CONST (ex.: degrau de carga) ou um `p[...]` (ex.: degrau de referência). |
| controles ao vivo | painel Controle, tabela **Ao vivo** | Um CONST que você mexe com a rodada andando, com ou sem o controle: **botão** (gira de mín a máx, com passo ou contínuo), **chave** (liga e desliga) ou **pulso** (liga pela largura, em tempo simulado, e volta). Com a rodada andando, um cartão embaixo do desenho traz cada um; o valor entra no CONST no começo do bloco seguinte (com o controle, no começo do Ts seguinte). Cada movimento fica em `vivos.jsonl`, na pasta da rodada (o passo, o nome e o valor), e **↻ repetir os movimentos** roda de novo com os mesmos valores nos mesmos passos: com o mesmo Δt, o resultado sai igual, número por número. Um CONST que o código também escreve (uma atuação marcada) fica de fora. Para ver o valor no Scope, marque **→ Scope** na saída do CONST. O alvo também pode ser um **potenciômetro** (o CI POT da paleta): o botão gira o cursor, em % (0 a 100, de 0,5 em 0,5), e as duas metades mudam no mesmo passo. Com a rodada andando, só isso muda: o valor de um CONST e a posição de um potenciômetro; o resto do circuito (C, L, R, fontes, o que fica dentro de um CI) fica travado até a rodada parar. |
| peças interativas | paleta, aba **Interativos** | **Chave**, **Botão de apertar**, **LED** e **Potenciômetro**: funcionam com a rodada andando, sem nada neste painel. Clique na chave do desenho para abrir ou fechar, segure o botão, arraste a seta do potenciômetro ao longo do resistor (ou use a roda do mouse sobre a peça, com Shift para o ajuste fino, ou o cartão; com "Usar só 2 pinos" nas propriedades, ele é um resistor variável); o LED acende pela corrente média (brilho cheio com 10 mA). Os movimentos ficam na rodada e se repetem. |
| limite de velocidade | botão **⚙**, e o cartão dos controles ao vivo | Quanto tempo simulado anda por segundo de relógio (ex.: `10m`: 10 ms por segundo): vazio, o mais rápido que der. Dá tempo de mexer nos controles ao vivo. Muda no meio da rodada pelo cartão; o computador que não acompanha avisa ("agora: … por segundo"). |
| Run (sem fim; o nome técnico é `bancada`) | botão **∞ Run**, ao lado do ▶ | Ligado, a simulação anda até o **Parar**, como um circuito ligado na bancada; cada bloco começa de onde o anterior parou (e o `e` do código também). O tempo final vira a janela do Scope: só os últimos segundos ficam na memória e na gravação do Parar. Uma janela curta vai em quadros, como num osciloscópio: a tela mostra um quadro inteiro novo a cada ~0,25 s, e o trecho entre um e outro anda sem passar pelo Python amostra a amostra (a janela curta não deixa o Run mais lento). Com o código: um erro **pausa** o Run, com a linha e a tela como estavam (só dá para parar: a rodada usa o código do início); o `controle.log` guarda só o fim (passou de 2 MB, o de antes vai para `controle.log.1`). A IA no modo autônomo roda só com fim. No MaiSim online, o Run pausa sozinho depois dos minutos seguidos do plano, ou quando ninguém está com a página aberta (**Continuar** segue de onde parou), e usa até meio núcleo do processador. |
| código | editor do painel | Guardado numa cópia de trabalho e, ao salvar o circuito (disquete), em `<modelo>.controle.json` ao lado do `.ipes`. |

Durante a rodada o painel e o editor ficam travados (o servidor também recusa mudanças: HTTP 409). Ao fim, os CONST
escritos pela rodada voltam ao valor de antes; se o servidor cair no meio, ele os devolve na próxima partida.

## 3. O código: `iniciar` e `passo`

```python
def iniciar(p, e):          # uma vez, antes da 1ª amostra
    e["integral"] = 0.0


def passo(t, m, p, e):      # a cada Ts
    erro = p["i_ref"] - m["i_L"]
    e["integral"] += erro * p["Ts"]
    u = p["Kp"] * erro + p["Ki"] * e["integral"]
    scope("u", u)           # manda uma variável sua para o scope
    return {"u_ctrl": u}    # atuações: {atuador: valor}
```

* `t`: tempo da amostra (s); a primeira é t = 0.
* `m`: medidas no instante `t`. Em t = 0, o estado inicial do circuito: com as condições iniciais dele (o uC(0) de um
  capacitor, o Temp(0) de uma Cth, o y0 de um integrador, a velocidade inicial da máquina) e, sem elas, o valor de partida
  (a corrente de um indutor 0, a máquina parada); as perdas (FLOW de um Pv) valem 0 — nada foi dissipado ainda.
* `p`: parâmetros do painel, mais `p["Ts"]` (o efetivo).
  O scope pode gravar mais fino que o Ts (a amostra pedida menor): dentro do Ts, o circuito a cada amostra, e as colunas do
  `scope()` com o valor do instante do Ts; o `m` continua só no instante do Ts.
* `e`: dicionário seu, que persiste entre amostras.
* O retorno é um dicionário `{atuador: valor}` (ou `None`). Cada chave tem de ser uma atuação marcada no painel, e cada
  valor tem de virar `float` finito; senão a rodada para com erro.
* `scope("nome", valor)` cria uma coluna no scope. As colunas se fixam na **primeira amostra**: chame `scope()` com os
  mesmos nomes em toda amostra (guarde o valor em `e` e mande sempre). Um nome que aparece depois não vai para o scope, e
  a rodada avisa. O nome de um sinal que a rodada já grava (ou `t`) vira `ctrl_x` (`scope("v_o", …)` → `ctrl_v_o`).
* `print()` vai para a saída do controle (embaixo do editor) e para `controle.log` da rodada.
* `math` e `scope` já vêm prontos. Pode importar o que estiver no Python do sistema (a biblioteca padrão, e o numpy 1.21).
  O processo roda com `python3 -I` (isolado: sem o diretório do usuário nem PYTHONPATH).
* Prazos: `iniciar` (com o carregamento) tem 20 s; cada `passo` tem 5 s. Estourou (laço infinito?), a rodada para com
  erro. Um erro no seu código mostra a linha e o rastro só com as linhas do `controle.py`.

### 3.0 Onde fica o painel

O painel do controle abre na doca do simu (o botão `</>` do cabeçalho) ou numa **janela só dele**, pelo `</>` do trilho
do MaiSim: para deixar o circuito num monitor e o código no outro. A janela do código fica ligada ao circuito aberto no
simu; o ▶ fica na janela do circuito (é ela que roda e chama os controladores), e a do código trava a edição durante a
rodada. O botão no começo da barra do editor recolhe a coluna da esquerda (mais espaço para o código).

### 3.0.1 Módulos: ler → controlar → escrever (o padrão)

O circuito novo vem com três arquivos, no caminho de uma amostra de um DSP:

```
amostra k:  leitura.py (ADC e sensores)  →  controle.py (o orquestrador e o controle)  →  escrita.py (PWM/DAC)
```

**Todo `.py` que não é controlador é um módulo**: o `controle.py` (ou outro módulo) faz `import leitura` e chama — no
mesmo processo e na **mesma amostra**, sem atraso. A ordem é a ordem das chamadas; chamar 1 ou 10 vezes (um PLL por
fase) é só um `for`. Contrato de todo módulo:

```python
def iniciar(p):                  # roda uma vez: devolve o estado do módulo (um dicionário seu)
    return {}

def passo(entrada, p, estado):   # a cada chamada: devolve a saída
    return entrada
```

O `controle.py` do modelo guarda o estado de cada módulo em `e` e chama os três:

```python
import leitura
import pll
import escrita

def iniciar(p, e):
    e["leitura"], e["pll"], e["escrita"] = leitura.iniciar(p), pll.iniciar(p), escrita.iniciar(p)

def passo(t, m, p, e):
    x = leitura.passo(m, p, e["leitura"])        # 1. ler: medidas tratadas (ganho, offset, quantização do ADC…)
    th = pll.passo(x, p, e["pll"])                # 2. controlar: os módulos, na ordem
    u = {"u_ctrl": ...}
    return escrita.passo(u, p, e["escrita"])     # 3. escrever: saturação, resolução do PWM… → as atuações
```

* **Mesma amostra, prova:** o PI de corrente do exemplo escrito em módulos (`leitura → pi → escrita`) dá o MESMO
  resultado, bit a bit, que o PI todo no `controle.py` (`validacao/modulos_api.py`).
* **Módulo × controlador.** Módulo organiza o código (sem atraso). Controlador (§3.1) é um processo à parte, que emula
  outro DSP e conversa com ≥ 1 amostra de atraso: só para controle distribuído de verdade — **nunca** para dividir um
  laço (o atraso entraria na malha). Na árvore: "Virar controlador" (o botão ⤴) e "Virar módulo". "+ Arquivo" cria um
  módulo.
* **O tempo de cálculo é zero dentro da amostra.** Ler, calcular e escrever acontecem no mesmo instante simulado,
  quantos arquivos houver. O atraso real (conversão do ADC, cálculo, atualização do PWM) é o do painel (§4): `logo`,
  `amostra` (o clássico: calcula durante o período, atualiza no começo do próximo) ou uma latência τ.
* **Os riscos que o MaiSim acusa:** nome de módulo do Python (`json.py`, `math.py`: erro, renomeie); `import` de arquivo que
  não existe (erro); `import` de um controlador (erro: o atraso entraria na malha); módulo que ninguém importa (aviso: não
  roda); imports em ciclo (aviso); módulo com `passo(t, m, p, e)` — cara de controlador (aviso); o mesmo módulo em dois
  controladores (aviso: cada um tem a sua cópia, sem memória comum). Erro dentro de um módulo aponta o arquivo e a linha
  dele.
* **A ordem é conferida** no `passo()` de cada controlador: `leitura.passo()` é a 1ª chamada de módulo e `escrita.passo()`
  a última, e o `return` devolve o que o escrita devolveu (senão os limites do atuador ficam de fora); todo módulo chamado
  no `passo()` é iniciado no `iniciar()`. Desvio vira aviso na tela e no contexto do Claude, que corrige junto.
* **O Claude do MaiSim** edita o `controle.py` e os módulos e cria módulos novos (só `.py` na pasta dele), seguindo o
  contrato e a ordem; a proposta mostra a diferença de cada arquivo (uma aba por arquivo), aplicar leva os módulos, e
  "voltar ao de antes" e "ver a mudança" também. Ele não apaga arquivos nem transforma módulo em controlador.
* **Controle de antes dos módulos** continua como era (só o `controle.py`); na árvore, "Organizar como um DSP" cria o
  `leitura.py` e o `escrita.py` dos modelos sem mexer no `controle.py`.

### 3.1 Vários controladores (controle distribuído)

Um circuito pode ter mais de um controlador: aquisição e controle, um por submódulo, um por fase, um central e vários
locais… **Cada arquivo `.py` é um controlador** (com o mesmo `iniciar`/`passo`), com o nome do arquivo:
`aquisicao.py` é o controlador `aquisicao` (o destino de `envia` e o `p["id"]`). No painel, a coluna da esquerda tem
duas abas: **Variáveis** (Ts, atuações, medidas, parâmetros, acionamentos) e **Arquivos** (os `.py` e, embaixo de cada
um, **lê** — algumas medidas ou **todas** —, **escreve** e **em subcircuitos**; e a rede). O `+` ao lado das abas do
editor (ou "+ Arquivo") cria um módulo (§3.0.1); "Virar controlador" (o botão ⤴), na árvore, o põe a rodar à parte; duplo clique
renomeia (o controlador acompanha); o × apaga o arquivo e o controlador dele. Marcar uma atuação num controlador tira dos outros (um dono só).

* **Isolados e em paralelo.** Cada controlador roda no seu processo Python: sem memória comum (o que um guarda num
  módulo, o outro não vê). A cada amostra, o MaiSim entrega as medidas a todos ao mesmo tempo, eles calculam juntos e o MaiSim
  recolhe as atuações.
* **Visão local imposta.** `m` só tem as medidas do controlador; ler outra é erro (`KeyError`, com o arquivo e a linha).
  Devolver uma atuação que não é dele também é erro. Cada atuação tem **um dono só**.
* **Um código, várias instâncias.** Um controlador pode valer **em subcircuitos**: uma instância por subcircuito
  (`sm_Sub_1`, `sm_Sub_2`, …), cada uma lendo as medidas e escrevendo as atuações de dentro do seu subcircuito **sem o
  prefixo** (`m["vCSm"]`, não `m["Sub_3_vCSm"]`). O mesmo código serve para todos; `p["id"]` é o nome da instância e
  `p["subcircuito"]`, o subcircuito dela.
* **Mensagens.** `envia("controle", {"i": x})` manda (a um controlador ou a uma lista); `recebe()` devolve o que chegou:
  `[{"de": nome, "t": instante do envio, "dados": {...}}]`. Como todos calculam juntos, **uma mensagem nunca chega na
  mesma amostra**: chega na 1ª amostra depois do envio com t ≥ t_envio + latência da rede (latência 0: na amostra
  seguinte, como entre dois DSPs). Latência τ: atraso de max(1, ⌈τ/Ts⌉) amostras.
  Cada valor da mensagem é um número, `None` (sem valor ainda) ou uma lista curta de números (até 64): um fasor vai
  como `(re, im)` e chega como `[re, im]` (`re, im = msg["dados"]["vf1"]`). Nada de texto nem de dicionário dentro.
* **Scope e print.** As variáveis do `scope()` dos outros controladores levam o nome da instância na frente
  (`aquisicao_x`); as do `controle.py` ficam com os nomes de sempre (as colunas das rodadas não mudam só por existir
  outro controlador). O `print()` vai para o log com `[instância]` na frente.
* **Sem nenhum controlador na lista**, vale o de sempre: o `controle.py` lê todas as medidas e escreve as atuações
  marcadas. O primeiro "Virar controlador" põe esse na lista (com a mesma visão) e acrescenta o novo.

Exemplo (aquisição + controle, com o PI do `exemplo_controle_pi`):

```python
# aquisicao.py — lê i_L
def passo(t, m, p, e):
    envia("controle", {"i": m["i_L"]})

# controle.py — escreve u_ctrl; não lê i_L: recebe pela rede
def iniciar(p, e):
    e["integral"] = 0.0
    e["i"] = 0.0

def passo(t, m, p, e):
    for msg in recebe():
        e["i"] = msg["dados"]["i"]
    erro = p["i_ref"] - e["i"]
    ...
```

Conferido na instância de teste (`validacao/controladores_api.py`): este par dá **exatamente** a mesma corrente que um
controlador único que usa a medida de 1 amostra atrás (latência 0) ou de 3 amostras atrás (latência 2,5·Ts) — diferença
0,0 nas 301 amostras.

## 4. Tempo e atraso: o que o circuito sente, e quando

### 4.1 O atraso próprio do Gecko e a compensação

Dentro de um passo, o Gecko faz, nesta ordem (`SimulationsKern.simulateOneTimeStep`):

1. a chave lê a entrada do GATE;
2. o circuito é resolvido;
3. as fontes controladas por sinal leem o sinal (valem no passo seguinte);
4. os blocos de controle calculam, todos numa passada.

Escrever um CONST muda a saída dele na hora. Por isso, uma escrita feita antes do passo s chega ao circuito em momentos
diferentes conforme o caminho do CONST até o destino. Medido com Δt = 1 µs:

| Caminho | O circuito sente no passo |
|---|---|
| CONST → GATE → chave | s |
| CONST → bloco(s) → GATE → chave | s + 1 |
| CONST → fonte controlada por sinal | s + 1 |
| CONST → bloco(s) → fonte | s + 2 |
| CONST_S1 → SM (terminal → AND, ou NOT → AND → GATE) → IGBT, modelo 03 | s + 1 |

O terminal de subcircuito não acrescenta passo, porque o Gecko liga o rótulo de fora ao de dentro como uma só rede. O
passo a mais no SM do modelo 03 vem do AND (lógica de tempo morto).

O servidor segue as ligações de controle de cada atuação até a chave ou a fonte e **escreve mais cedo o quanto for
preciso**. Assim o circuito sente a atuação em t + d·Δt **em qualquer destino**. A mesma compensação vale para os
acionamentos de CONST. O traçado segue o que o Gecko faz:

* usa rótulos (inclusive o de dentro do terminal de subcircuito), conexões e a regra de ligação (há ligação onde uma
  ponta cai noutra conexão; cruzamento sem ponta não liga);
* atravessa blocos, subcircuitos e terminais globais de controle (os de mesmo nome são a mesma rede, em qualquer folha);
* ignora elemento desativado e GATE sem chave, que o Gecko também ignora;
* só conta uma fonte controlada por sinal quando um bloco da mesma folha dela alimenta o rótulo, porque o Gecko procura
  o sinal só entre as saídas de blocos daquela folha.

O que não dá para compensar fica avisado no painel e na rodada, inclusive nos acionamentos de CONST:

* **o mínimo do Gecko é maior que o pedido**: por exemplo, atraso "logo" (1 Δt) com um bloco antes de uma fonte, que
  precisa de 2 Δt;
* **o mesmo CONST chega a destinos com atrasos diferentes**: o que sente primeiro fica exato e os outros sentem depois;
* **a atuação não chega a chave nem a fonte** pelo traçado: o atraso é tratado como o de uma fonte, sem garantia.

A coluna do próprio CONST no scope mostra o instante da escrita, que pode vir até 2 passos antes do circuito sentir.
Os blocos do seu circuito continuam agindo por cima (por exemplo, o tempo morto dos DELAY dentro do SM).

### 4.2 Acionamentos

* Um acionamento de **CONST** em t vale no circuito a partir do passo j = round(t/Δt), compensado como acima.
* Um acionamento de **`p[...]`** vale na primeira amostra com t_k ≥ t (o código o vê nessa amostra).
* As marcas no scope ficam nesses instantes efetivos. Se dois acionamentos caem no mesmo instante, vale o último (com
  aviso). Acionamento depois do fim não acontece (com aviso).

### 4.3 Medidas

As medidas em `m` são as do instante t_k, já com o efeito do que foi aplicado até t_k. Atenção às grandezas chaveadas:
amostrar a corrente do indutor sempre no começo do período de chaveamento pega o vale da ondulação, não a média. O
exemplo do buck tira a média do período no próprio código. Outra saída é amostrar no meio do tempo ligado: com o PWM dos
registradores (4.4) no sobe-desce e a interrupção em CTR = 0, a amostra cai no meio do pulso, onde a corrente é a média.

As **perdas** (os medidores FLOW de um Pv: `Pv_…`, `Pcond_…`, `Psw_…`) são a exceção: em `m` vem a **média do último
Ts**, não o valor do instante. A perda de chaveamento do Gecko é E/Δt num passo só (o da comutação), e o valor do instante
seria zero quase sempre e um pico às vezes. A temperatura (`Tj_…`) vem no instante, como as outras.

### 4.4 O PWM do DSP no código: os registradores, o Ts e o atraso

Num DSP, o PWM é um periférico (o ePWM do C2000): um contador a f_clk gera os pulsos, o evento dele dispara a interrupção
(o ADC e o controle) e o código só escreve o comparador. No MaiSim é igual: o PWM fica no código (o módulo `pwm` da
biblioteca) e os registradores dele são **parâmetros** do painel, com os nomes do C2000:

| parâmetro | o que é |
|---|---|
| `f_clk` | o clock do contador (TBCLK), em Hz |
| `TBPRD` | o período, em contagens |
| `CTRMODE` | 0 = crescente (período TBPRD + 1), 1 = decrescente, 2 = sobe-desce (período 2·TBPRD, pulso centrado no zero) |
| `SHDWAMODE` | quando o CMPA escrito entra em vigor (registrador sombra): 0 = em CTR = 0, 1 = em CTR = PRD, 2 = nos dois |
| `INTSEL` | o evento da interrupção: 1 = CTR = 0, 2 = CTR = PRD, 3 = os dois |
| `DB` | o tempo morto, em contagens (atrasa a subida da saída A e da complementar B) |

- **O Ts sai dos registradores**: com `f_clk` e `TBPRD` no painel, Ts = o período do PWM (2·TBPRD/f_clk no sobe-desce,
  (TBPRD + 1)/f_clk no crescente), ou a metade com INTSEL = 3. O campo do Ts fica só leitura e mostra a conta.
- **No código**: `e["pwm"] = pwm.iniciar_registradores(p)` no `iniciar`; no `passo`, `a, b = pwm.pulsos(e["pwm"], t,
  CMPA)` e `return {"g": a}`. `a` e `b` são o pulso do intervalo inteiro, um valor por Δt (o padrão dentro da amostra),
  contado pelo contador: as bordas caem onde o contador manda (arredondadas ao Δt), não na grade do Ts. Em C, o mesmo
  `pwm.c`: `pwm_pulsos(&e->pwm, t, CMPA, U_g, U_g_baixo)` (o pulso vai às atuações pelo `maisim_padrao`).
- **A linha do tempo de uma amostra**, a que entra no projeto dos ganhos:
  - em t = k·Ts (o evento da interrupção) o ADC lê `m`;
  - o `passo()` calcula e escreve o CMPA;
  - o CMPA novo só vale no evento de carga seguinte (SHDWAMODE).
  Com a interrupção e a carga em CTR = 0, o atraso da malha fica em cerca de 1,5·Ts (a amostra, a carga no zero
  seguinte e o meio pulso). No cruzamento fc, ele tira 360°·fc·1,5·Ts de fase: a 500 Hz com Ts = 100 µs, 27°; a 1 kHz,
  54°. Com SHDWAMODE = 2 e INTSEL = 3, o atraso cai pela metade.
- Use a Atuação **Logo**: o atraso é o do registrador sombra, e o pulso que o código devolve começa no passo seguinte à
  amostra (a rodada avisa se não for).
- Exemplo: `exemplo_controle_pwm` (10 kHz, interrupção em CTR = 0, Ts = 100 µs, PI com cruzamento em 500 Hz).

### 4.5 O projeto dos ganhos: o módulo `compensador` e o `maisim_control`

O módulo `compensador` da biblioteca ("+ Arquivo" → Compensador) é um PI, um tipo II, um tipo III ou um PID com filtro, com
saturação e anti-windup: C(s) = (ki/s)·(1 + s/wz1)·(1 + s/wz2)/((1 + s/wp1)·(1 + s/wp2)). Os parâmetros do painel são o
`ki` e as frequências `fz1`, `fz2`, `fp1` e `fp2`, em Hz (0: sem aquele zero ou polo); os coeficientes digitais saem deles e do
Ts, no `iniciar`. O mesmo bloco existe em Python e em C, igual bit a bit.

Quem calcula os parâmetros é o `maisim_control`, no modo script (o guia do script explica): a planta sai da lista de
componentes ou é digitada, o projeto parte do cruzamento e da margem de fase, e as margens, o lugar das raízes e o degrau são
os da malha digital, com o atraso do 4.4. Exemplo: `exemplo_buck_compensador` (6.3).

### 4.6 A tela de projeto (**Controle**, na barra lateral)

O item **Controle** da barra lateral, ou o botão **Projetar** do painel Controle, abre as mesmas contas numa tela: por cima do circuito no computador (o botão
de seta volta ao tamanho do painel) e com um gráfico por vez no celular. São quatro cartões, na ordem do projeto:

1. **Planta**: a do circuito aberto, com o nome dele no cartão (clique no nome para abrir outro; com várias chaves ou medidas, escolha o comando e a saída controlada; a função de transferência, a razão cíclica e o ponto
   de operação aparecem na hora) ou uma digitada em s, como `48` e `1 + 1e-4 s + 1e-7 s^2`. A do circuito é o modelo médio no
   modo de condução contínua: com motor, transformador, tiristor ou fonte CA, a tela diz por que não dá e a saída é digitar.
2. **Sintonia**: "Ganhos do painel" mostra a malha com os parâmetros que estão no painel; "Projetar" calcula um PI, um tipo II, um
   tipo III ou um PID para o cruzamento e a margem de fase pedidos. O **Sugerir** propõe um ponto de partida. **Cascata** troca a
   malha única por duas (abaixo).
3. **Amostragem**: a malha do `.c`, com o Ts e o atraso do painel (4.4), ou a analógica, para comparar.
4. **Código e simulação**: os valores do painel ao lado dos do projeto. **Usar estes ganhos** os escreve no painel, e os dois códigos, em
   Python e em C, leem de lá. Quando a saída do projeto não é a referência do painel, a tela pergunta se ela vai junto, com o degrau. **Criar o controle** aparece quando o circuito ainda não tem controle: escreve o laço completo nas
   duas linguagens, com o PWM do circuito ou no código. **Simular e comparar** roda o circuito e desenha o degrau simulado sobre o
   calculado; com ganhos ainda não usados, o botão é **Usar e simular** e faz os dois passos. **Ver o controle.c** abre o código que
   roda, e **Exportar o .c** faz o pacote para o microcontrolador, o Simulink, o PLECS, o Typhoon HIL ou a FPGA.

O título de cada cartão o recolhe, com um resumo à vista, e a página lembra quais estavam abertos. Num circuito de muitas chaves, a
malha é a de um comando: em "Outras chaves", diga o que cada uma das outras faz enquanto ele muda (a do par da mesma perna já vem como
complementar). Num inversor trifásico ou num MMC, em que cada chave tem o seu sinal, digite a planta da malha: a corrente de uma
fase, com carga RL equilibrada e a razão cíclica como comando, é `Vcc / (L s + R)`.

**Duas malhas em cascata.** A malha externa controla a saída e pede uma referência à interna, que quase sempre é a corrente do
indutor; a interna calcula a razão cíclica. Escolha **Cascata** na Sintonia: a tela já traz uma sugestão para as duas, e as abas
**Externa** e **Interna** dizem de qual são os campos e os gráficos. Comece pela interna: quando ela muda, a externa é recalculada, porque a
planta da externa é a interna fechada, como ela roda, com a amostragem e o atraso. O usual é a externa cruzar umas 5 vezes abaixo da
interna. O **limite da i_ref** é a maior corrente que a externa pode pedir. Criar o controle escreve as duas malhas em Python e em C, com
um `compensador` para cada uma: os ganhos da externa terminam em `_v` e os da interna em `_i` (a letra da medida), e o painel ganha
`i_min`, `i_max` e o valor de partida `i0`. As duas rodam na mesma amostra, a externa primeiro. A cascata precisa de duas medidas que
não pulem junto com a chave: a tensão num capacitor e a corrente de um indutor servem; a corrente da chave, não. As opções são os
medidores do circuito: para ter outra, ponha um voltímetro ou um amperímetro.

O cartão **Como as duas malhas se ligam** mostra o caminho do sinal em blocos. A malha 1 é a externa e a malha 2, a interna: `C₁(s)` e
`C₂(s)` são os controladores, `G₂(s)` vai da atuação até a medida interna, e `G₁(s)`, dela até a saída. A saída de `C₁` é o pedido da
malha 2. Cada bloco traz a função de transferência com os números do circuito aberto. Clicar numa malha leva os campos e os gráficos
para ela, e o tipo de cada controlador (PI, tipo II, tipo III ou PID) se escolhe no próprio bloco.

**Quando a planta não sai do circuito** (um motor, um transformador, um inversor trifásico), a cascata também aceita as duas
**digitadas**: a interna, da atuação até a medida interna, e a externa, da medida interna até a saída. No `exemplo_motor_cc`, com a
atuação em volts, a da corrente é `1` sobre `0.5 + 5e-3 s` (Ra e La), e a da velocidade, `1` sobre `5e-3 s` (J sobre a constante do
motor). Dê às medidas os nomes que elas têm no seu controle: a primeira letra diz quais ganhos do painel são de cada malha (`Kp_w` e `Ki_w`,
`Kp_i` e `Ki_i`), e **Usar estes ganhos** os escreve lá. Sem esses ganhos no painel, copie os valores para o seu código.

Os gráficos são o Bode da malha, da planta e do compensador, o lugar das raízes (no plano s ou no z) e o degrau na referência (a
saída ou a atuação). No Bode, arraste o ponto do ganho para mudar o cruzamento e o da fase para mudar a margem; com o teclado, as
setas fazem o mesmo. A régua "ganho" multiplica o ganho inteiro e mostra a que distância está o limite da estabilidade.

Os ganhos têm um dono só, o painel: a tela lê os valores de lá e só escreve neles quando você manda. A faixa verde
"Sincronizado" quer dizer que o painel e o projeto têm os mesmos números. Enquanto a simulação roda, nada é escrito.

A comparação precisa de um degrau na referência depois que a partida do circuito assentou; sem ele, a tela oferece um. O passo da
simulação também conta: a largura do pulso só muda de Δt em Δt, e com Δt = 500 ns em 20 kHz são 100 larguras. No `exemplo_buck`,
cada uma muda a saída em 0,48 V, e o degrau de 2,4 V sai com 19 % de diferença; com Δt = 50 ns, com 2 %. Quando o Δt do painel é
grosso para o degrau, a rodada da comparação usa um menor (só ela), e a tela diz qual.

## 5. Como não errar (lista de conferência)

1. **Δt resolve o circuito**: bem menor que as constantes de tempo e que o período de chaveamento. O Gecko usa Euler
   implícito por padrão (`solverType 0`). As referências independentes só batem até a precisão de máquina com Euler
   implícito; com a exponencial exata sobra um erro pequeno (1e-4 A em 5 A no exemplo do PI).
2. **Ts múltiplo de Δt**: o painel avisa; o código recebe o Ts efetivo em `p["Ts"]`.
3. **PWM feito no código**: as bordas caem na grade de Ts, e a resolução do ciclo de trabalho é Ts·fsw (Ts = 2 µs a
   5 kHz dá 1 %). O PI então alterna d entre dois degraus vizinhos para acertar a média. No buck do exemplo, no patamar
   de 10 A, o tempo ligado alterna entre 40 e 42 µs. O PWM dos registradores (4.4) evita isso: o contador anda a f_clk,
   as bordas caem na grade de Δt e o Ts volta a ser a amostragem.
4. **Custo**: `passo()` roda tfim/Ts vezes, e cada chamada custa de 1 a 3 ms no buck do exemplo (medido, já com o
   Gecko, que num circuito pequeno é rápido; num MMC grande o Gecko pesa mais). O painel faz a conta. O buck do exemplo
   (5 000 chamadas) levou de 5 a 13 s, e uma vez 19 s com a máquina ocupada. Numa medição, o atraso "amostra" levou
   5 s contra 10 s do "logo": a escrita cai no começo do trecho e o Gecko anda o período de uma vez.
5. **PWM mais barato e com o tempo certo**: o PWM dos registradores (4.4), com a interrupção uma vez por período
   (Ts = 1/fsw) e o pulso contado a f_clk. No teste, 18× mais rápido que o PWM comparado a cada Ts = 1 µs.
6. **Parâmetros de componente (R, L, …) não mudam no meio da rodada** no Gecko: a mudança não tem efeito. Para um
   degrau de carga, use uma chave comandada por um CONST (como o `CONST_CARGA` do modelo 03) ou uma fonte controlada.
7. **GATE**: entrada > 0,5 liga a chave e ≤ 0,5 desliga (S, MOSFET, IGBT; `SimulationsKern.checkForSwitchAction`). O
   tiristor é diferente: > 0,5 dispara, e ele só bloqueia quando a corrente zera.
8. **scope()**: os mesmos nomes desde a primeira amostra.
9. **Uma rodada por vez** no Gecko do MaiSim (ele é um só).
10. **Confira contra uma referência**: um modelo pequeno resolvido à parte (como nos testes abaixo). Com o atraso
    trocado, a diferença tem de aparecer; senão, o teste não está medindo nada.

## 6. Exemplos prontos (Abrir → `exemplo…`)

### 6.1 `exemplo_controle_pi`: PI de corrente num RL

* **Circuito**: fonte controlada pelo sinal `u_ctrl` → R = 1 Ω → L = 10 mH → fonte de perturbação `v_dist` → volta.
* **Controle**: Ts = 100 µs, atraso "amostra seguinte", PI com anti-windup (Kp = L·ωc, Ki = R·ωc, fc = 200 Hz).
* **Acionamentos**: i_ref 5 → 8 A em 12 ms; v_dist = 20 V em 22 ms.
* **Validação**:
  * contra o RL resolvido à parte por Euler implícito (a regra do Gecko), com o mesmo PI e o mesmo atraso, o erro é de
    **1,4e-13 A**, precisão de máquina, nos modos "logo" e "amostra" (1,6e-13 A com latência de 30 µs);
  * com a exponencial exata no lugar de Euler, ficava em 9,4e-5 A (logo), 1,1e-4 A (amostra) e 9,8e-5 A (latência 30 µs);
  * com o atraso trocado na referência, a diferença vira 0,63 A ou 0,18 A, ou seja, o teste distingue os modos.

### 6.2 `exemplo_controle_pwm`: buck com o PWM feito no `controle.py`

* **Circuito**: Vdc = 100 V → chave ideal S.1 → L = 1 mH → R = 2 Ω, com diodo de roda livre D.1. O CONST.1 (atuação
  `g`) entra no GATE.1, que comanda a S.1. Medidores: `v_sw` (tensão chaveada), `v_o` e `i_L`.
* **Δt** = 1 µs, **Ts** = 2 µs, **tempo final** = 10 ms (gravados no arquivo).
* **Controle**:
  * a cada Ts, uma portadora dente de serra a fsw = 5 kHz é comparada com o ciclo de trabalho d, o que dá `g` = 1 ou 0;
  * no começo de cada período, um PI roda sobre a média de i_L no período anterior, com
    Kp = 1,885 V/A, Ki = 3 770 V/(A·s) e d limitado a [0; 0,95].
* **Acionamento**: i_ref 10 → 15 A em 5 ms.
* **Resultado**:
  * `v_sw` só assume 0 V ou 100 V (cerca de −0,7 V na roda livre: 0,6 V do diodo mais rON·i); período de 200,0 µs;
  * ⟨i_L⟩ = 10,008 A e 15,026 A, com d = 0,200 e 0,300;
  * no patamar de 10 A (d ≈ 0,2), o tempo ligado alterna entre 40 e 42 µs (a resolução de 1 %), e a ondulação período
    a período (3,24 a 3,31 A) bate com (Vdc − v_o)·t_on/L (3,20 a 3,36 A).
* **Validação**:
  * contra a referência independente (o mesmo código e o buck resolvido por Euler implícito), o erro é de **1,0e-5 A**
    em 5 000 amostras, que é a fuga pela chave aberta (100 V / rOFF de 10 MΩ = 1e-5 A, que a referência não modela), e
    as 5 000 decisões de chaveamento são idênticas;
  * nos modos "logo" e "amostra", o modo certo dá 1,0e-5 A e os errados dão 0,26 A.

### 6.3 `exemplo_buck_compensador`: buck com um compensador tipo III

* **Circuito**: Vdc = 48 V, L = 1 mH, C = 100 µF, R = 10 Ω, partindo do regime em 24 V; a chave S.2 liga outros 10 Ω em 4 ms.
* **Δt** = 10 ns, **Ts** = 10 µs (o PWM de 100 kHz do módulo `pwm`), **tempo final** = 7 ms.
* **Controle**: o módulo `compensador`, com ki = 146,09, zeros em 347 Hz e polos em 30 kHz. O projeto é o do script
  `control/buck_compensator_design`: cruzamento em 2,5 kHz, 55° de margem de fase e 4,3 vezes de margem de ganho.
* **Acionamento**: v_ref 24 → 24,2 V em 2 ms.
* **Resultado**: o degrau de 0,2 V do circuito chaveado difere em menos de 10 mV do que o `maisim_control` calcula, e o pico
  da razão cíclica é 0,832 nos dois; com o dobro da carga, v_o cai a 22,6 V e volta em cerca de 2 ms.

## 7. Arquivos

| Arquivo | O que é |
|---|---|
| `<pasta dos circuitos>/<modelo>.ipes` | o circuito (o Gecko o abre) |
| `<pasta dos circuitos>/<modelo>.controle.json` | o controle do modelo: `ativo`, `Ts`, `atuacoes`, `parametros`, `atraso`, `acionamentos`, `codigo` (o controle.py), `arquivos` (os outros .py: módulos, e os controladores da lista), `controladores` e `rede` |
| `~/.local/share/maisim/rodadas/<data>_<nome>/` | uma rodada: `<nome>.ipes` (o circuito exato), `controle.py` (e os outros .py), `controle.json`, `controle.log`, `scope_<nome>.npz` |
| `scope_<nome>.npz` | colunas `t`, as medidas, as variáveis do `scope()` e `meta` (JSON). No `meta`: `dt_gecko` é o Δt; `dt` e `Ts` são o intervalo entre as amostras do scope; `controle.Ts` é o do controle; e há `controle.atraso_passos`, `controle.escrita_passos`, `controle.destinos` e os `acionamentos` efetivos. |
| `simu/controle_worker.py` | o processo que roda o código de um controlador (um por controlador; protocolo JSON por linha); importa os módulos da memória |
| `simu/{controle,leitura,escrita,modulo}_modelo.py` | os modelos: o controle.py do circuito novo, o leitura.py, o escrita.py e o de um módulo novo |
| `simu/projeto_controle.py`, `simu/static/projeto.js` | a tela de projeto (4.6): as contas pedidas ao `maisim_control` e a página; as escolhas ficam na chave `projeto` do `.controle.json` |
| `simu/servidor.py` | o laço da rodada (`_rodar`), o traçado (`destinos_controle`), a configuração (`confere_controle`) |

## 8. Para automatizar (e para o Claude Code)

O servidor do simu atende em `http://localhost:7101/maisim/simu/` (MAISIM_PORTA_SIMU; o `npm run maisim` o sobe). Tudo o que o painel faz passa
por estas rotas (JSON):

| Rota | Para quê |
|---|---|
| `POST editor/abrir {"arq": "exemplos/exemplo_controle_pwm.ipes"}` | abre um modelo no Gecko do MaiSim (o controle dele vem junto). O servidor só recusa (e pede `"descartar": true`) quando o modelo mudou fora do editor, pela janela do Gecko. Mudança feita pelo editor e não salva se perde sem aviso: veja antes `GET editor/pendente` (`{"pendente": true}` = há o que salvar). |
| `POST editor/abrir_gravacao {"arq": "<rodada>/scope_<nome>.npz"}` | abre, como um circuito novo (sem arquivo), o circuito exato que gerou uma gravação, com o controle dela; rodar de novo com o `dt`, o `tfim` e as `amostras` que vêm em `gravacao` dá as mesmas formas de onda. O circuito de origem não muda. Com mudanças não salvas, recusa e pede `"modo": "descartar"` ou `"salvar"` |
| `GET editor/controle` | a configuração (`controle`), erros e avisos do código, `entradas` (as medidas), `atuadores` (com `destinos` e `atraso_gecko`) |
| `POST editor/controle {"controle": {...}}` | grava a configuração (recusada durante a rodada) |
| `POST editor/controle/projeto {"modo": "projeto", "tipo": "type3", "fc": 2500, "pm": 55}` | as contas da tela de projeto (4.6) sem mudar nada: `planta`, `margens`, `bode`, `raizes`, `degrau` e `painel` (os parâmetros a escrever); com `"cascata": true`, as duas malhas (`"interna": {"fc": 5000, "pm": 60}`, e `"malha"` diz de qual são as curvas); `POST editor/controle/projeto/compara {}`: a última rodada contra o calculado |
| `POST editor/destino {"uid": "…", "scope": true, "controle": false}` | para onde vai o sinal de um componente (as caixinhas → Scope e → Controle; recusado durante a rodada); `GET editor/estado` traz `fora_scope` e `fora_controle` |
| `POST editor/rodar {"dt": "1e-6", "tfim": "0.01", "nome": "teste", "amostras": "100000"}` | começa a rodada (o controle vai junto se `ativo`) |
| `GET editor/rodada` | `estado` (preparando, rodando, pausada, fim, erro ou parada), `t`, `avisos`, `erro`, `erro_controle` (`linha`, `rastro`), `saida_controle`, `arquivo` (o `.npz`), `segundos` |
| `POST editor/pausar`, `editor/continuar`, `editor/parar` | durante a rodada |

Roteiro de uma alteração no controle, sem a tela:

```python
import json, time, urllib.request
import numpy as np
B = "http://localhost:7101/maisim/simu/"
def api(rota, corpo=None):
    req = urllib.request.Request(B + rota, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=600).read())

c = api("editor/controle")["controle"]            # a configuração atual do modelo aberto
c["codigo"] = open("controle.py").read()           # o código novo
api("editor/controle", {"controle": c})
j = api("editor/rodar", {"dt": "1e-6", "tfim": "0.01", "nome": "teste", "amostras": "100000"})
while j["estado"] in ("preparando", "rodando", "pausada"):
    time.sleep(0.5); j = api("editor/rodada")
print(j["estado"], j.get("erro"), j.get("avisos"))
d = np.load(j["arquivo"])                          # caminho relativo à raiz do projeto (ou absoluto)
```

Regras para quem mexe no controle, gente ou agente:

* Só escreva atuações marcadas no painel. Não mude parâmetros de componente no meio da rodada (seção 5, item 6).
* Mantenha os nomes do `scope()` desde a primeira amostra.
* O Gecko do MaiSim roda uma rodada por vez. Antes de rodar, veja se `editor/rodada` não está `rodando`.
* Confira o resultado com números (médias, ondulação, frequência) e, quando der, contra uma referência independente.
  Registre falhas e avisos como vieram; não esconda nem arredonde para caber.
* O texto para o usuário é em português.
