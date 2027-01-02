# maisim-scope — scope web da co-simulação
Substitui os scopes do Gecko (que não abriram no WSL e guardam cada ponto de 1 µs) e mostra o que o Gecko não tem: a
corrente de braço estimada pelos SMs ao lado da real e da referência, N̂, P* e Q*, e a comparação de duas rodadas.

**Subir:** pelo MaiSim inteiro (`npm run maisim` em `app/`) e abrir **http://localhost:7100/maisim/scope/**, que a página
encaminha para o scope (MAISIM_PORTA_SCOPE, 7102); sozinho: `python3 scope/servidor.py` e
**http://localhost:7102/maisim/scope/**. A página usa endereços relativos a `/maisim/scope/`, e as rotas na raiz
continuam (quem publica rodadas de fora usa `/publicar`).
**Publicar uma rodada:** `scope/publica.py` (`PublicadorScope("http://localhost:7102")`): ao vivo, e o scope grava
`scope_<tag>.npz`. As rodadas do simulador aparecem sozinhas (MAISIM_RODADAS); outras pastas: MAISIM_SCOPE_PASTAS.

## Uso
- **Ao vivo**: a rodada em andamento (quem abre no meio recebe o que já veio). **Comparar**: A em cores, B (opcional)
  em preto tracejado; a lista mostra "planta · pasta · data hora". Link direto: `/maisim/scope/?a=<npz>&b=<npz>&x=<ms>,<ms>`;
  com `&so=rodada` (como o /maisim/simu abre o scope) ou numa rodada do /maisim/simu, só os painéis com sinais da rodada
  aparecem, e o índice só lista as suas seções (o layout guardado não muda). O gráfico acompanha a largura do cartão
  (ResizeObserver: painel criado com o scope escondido, tela dividida, índice aberto).
- A página abre com os painéis padrão em seções (porta CC e rede; correntes de braço; v_c; PWM; N̂); cada painel tem **Sinais ▾** (variáveis agrupadas: porta CC, potência, rede,
  tensões PWM, cada braço; com busca), título editável, remover (✕) e o menu **⋯** (largura na linha: inteira, 1/2 ou
  1/3; altura; PNG do painel). Cada painel tem a sua largura, então uma linha pode ter 1, 2 ou 3 painéis; **Por linha**
  põe todos com a mesma. **+ Painel**, **+ Seção**, **Layout padrão**; o arranjo fica guardado no navegador (layouts
  antigos: as colunas viram a largura). A ajuda está no **?** do cabeçalho.
- **☰ Índice**: barra ao lado com as seções e os painéis; clicar leva direto ao gráfico. **Uma seção por vez** mostra
  só a seção escolhida, como abas. Soltar um painel (alça ⠿) sobre uma seção do índice leva-o para o início dela.
- **Recolher, expandir, arrastar seções**: a seta ▾ recolhe a seção (os painéis somem) ou o painel (fica o título),
  guardado no layout; **⤢** expande o painel para a janela (Esc volta); a ⠿ da seção a leva inteira, com os painéis
  (no índice, arraste o nome dela). Ver a seção "Recolher, expandir e arrastar seções" abaixo.
- A barra de cada painel: **Sinais · Y fixo · Zoom (Área | X | Y) · ⛶ · 🔗 · Medir · ⋯**. O zoom escolhe o que o arrastar faz
  naquele painel (fica no layout guardado); **⛶** (enquadrar) ou duplo clique = ver tudo naquele painel (vertical automática, ou o **Y fixo** se houver, e o tempo todo).
  O tempo é comum aos painéis ligados (ícone de corrente): zoom X num deles vale para todos os ligados. Clicar na
  corrente solta o painel (corrente partida, laranja): o zoom no tempo, o ⛶ e o passo fino
  passam a valer só para ele. O zoom Y vale só para o painel onde foi feito. **Ctrl + roda** = zoom no tempo;
  Ctrl + Shift + roda = vertical (a roda sozinha rola a página). O cursor continua sincronizado entre todos os painéis.
  **Fixar eixos** (ao vivo não reajusta), **Pausar** (não redesenha). **Salvar figura**: todos os painéis num PNG.
  No ⋯ de um painel: ele em PNG ou em **SVG**, ou todos em SVG, com os traços e os textos da tela (`static/svg.js`).
- **Medir** (em cada painel): média, série de Fourier (pico ∠ fase de cada harmônico pedido) e THD (h 2–50) de cada
  sinal do painel numa janela de **n períodos inteiros de f₀ a partir de t₀**. **Shift + arrastar** no gráfico escolhe o
  intervalo (começa onde o arrasto começa, com os períodos inteiros que cabem; não dá zoom); **usar o visível** pega o
  que está à vista; t₀, n, f₀ e a lista de harmônicos (ex.: `1, 2, 3` ou `1-7`) também se digitam. A janela aparece
  sombreada no gráfico. Mesmo método de `smauto.metrics` (`window`, `harmonic_phasors`, `thd`): amostras com
  t₀ − 1 ns ≤ t < t₀ + n/f₀ − 1 ns, pico = |X_hn|·2/N, fase do cosseno referida ao início da janela. Valor real (sem o
  ×k da tela); canais "passo fino" a cada 1 µs, os outros a cada janela de controle (20 µs); a coluna N mostra as
  amostras e o passo. Se a janela passa do fim dos dados ou tem amostra faltando, a linha diz isso e não mede.
  Conferido contra o `smauto.metrics` na gravação do Gecko de 600 V (8 casos, por janela de controle e no passo fino): diferença ≤ 3·10⁻¹²
  da fundamental. As amostras que faltam nas gravações vão do servidor como null (antes iam como 0).
  Harmônicos: a lista por vírgulas, mais **ímpares até** e/ou **pares até** um valor (marcar e digitar; somam-se).
- **Potência** (na medição, um modo como o Fourier e os cursores): os pares tensão/corrente do painel pelos nomes (`v_X`,
  `V_X`, `u_X` ou `vX` com `i_X`, `I_X` ou `iX` de mesmo sufixo: v_R1 ↔ i_R1, Va ↔ ia; nenhum casado, a 1ª tensão com a
  1ª corrente); as listas v e i de cada par trocam, ✕ tira, **+ par** põe, **Automático** volta aos pelos nomes (os
  escolhidos ficam no layout, em `med.pot.pares`). Cada par vira a curva p(t) = v(t)·i(t) (p_X na legenda, com o W; valores
  reais sem o ×k; clicar na legenda esconde) no **eixo da potência**, à direita, em W (marcas com o prefixo: 500 W, 1.5 kW;
  na cor da curva quando há um par só), com a sua escala automática: v e i ficam com a faixa deles no eixo da esquerda (com
  v ~ 100 V e p ~ 1 kW no mesmo eixo, um dos dois ficava espremido). O zoom vertical (arrastar, Ctrl + Shift + roda) muda
  os dois eixos juntos e o enquadrar volta os dois; **Y fixo** tem também o mín/máx do eixo da potência (em branco,
  automático; no layout, `pFixo`); os cursores y (C, D) leem o eixo da esquerda. Escondidas todas as p(t), o eixo sai.
  O eixo está no PNG (é do gráfico). Cada par também vira uma linha na tabela, na janela do Fourier (t₀, n períodos de f₀,
  à vista mesmo com o Fourier desligado): P = média de v·i, V_rms, I_rms, S = V_rms·I_rms, λ = P/S e, dos fasores de pico
  da fundamental (φ₁ = ∠V₁ − ∠I₁), P₁ = (V₁·I₁/2)·cos φ₁ e Q₁ = (V₁·I₁/2)·sin φ₁ (positiva com a corrente atrasada). Em CC,
  P₁ = Q₁ = 0. Com um canal do passo fino no par, a tabela mede os dois no passo fino e a curva, sem o zoom fino, é a média
  do produto v·i em cada janela de controle (não o produto das médias: a ondulação de chaveamento correlacionada conta).
  Com os cursores t, p em A e em B na leitura. Teste: `scope_potencia_tela`.
- **Espectro** (na medição): barras de CC e h = 1 … h máx (pico) de cada sinal da tabela, escala log (décadas abaixo
  do maior: padrão 4; marcas em 1, 2 e 5 de cada década, para ler um fator 2 no eixo) ou linear; passar o mouse mostra pico ∠ fase e % de h1; clicar no nome de um sinal na tabela tira-o ou põe-o no
  espectro. Com N = n·P amostras (P inteiro por período), os n períodos são somados num só antes da DFT, o que é exato
  para os bins h·n e deixa h máx alto rápido; com P não inteiro (ex.: f₀ = 60 Hz a 20 µs), DFT direta. Conferido
  contra numpy (`harmonic_phasors`) até h = 600, inclusive a DFT direta: ≤ 3·10⁻¹⁴ do maior.
- **Pulsos e tensões PWM** (marcados "passo fino" na lista): o `run.py` publica, por janela de controle, o padrão de
  chaveamento comandado de cada SM (bits por passo fino, mesma conta da portadora que a planta faz). Com zoom abaixo de
  40 ms a página reconstrói os pulsos, a tensão de cada braço Σ s_j·v_c,j e a de perna (v_l − v_u)/2 com a resolução do
  passo fino (1 µs); com zoom maior, mostra a média em cada janela (σ). v_c dentro da janela é o valor do início dela.
  Rodadas gravadas antes desta versão não têm os pulsos. As contas do passo fino usam só vetores numéricos (sem texto
  nos laços) e ficam em cache por faixa de janelas.
- **Medidas no Gecko a cada passo fino** (planta Gecko): tensões de linha no conversor v_ab, v_bc, v_ca (va0 − vb0…),
  correntes da rede e V_dc, como o Gecko as guarda no SCOPE.1 (ponte: SIGDATA, por rótulo). O gateway busca os trechos
  a cada 250 janelas (5 ms simulados; 7 chamadas) e o `run.py` publica como `fino_<nome>` (correntes com o sinal do
  Python). Por isso o SCOPE.1 do modelo 02 tem de ficar: é o gravador.

- **Abrir uma gravação**: a página pede `rodada.bin` (binário: os valores exatos do .npz em float64, sem o
  arredondamento de 6 casas do JSON; NaN continua NaN; padrões de chaveamento como inteiros de 32 bits quando é exato)
  e, se o servidor for antigo, cai no `rodada` (JSON). Na gravação do Gecko de 600 V (84 canais, 94 MB): servidor 1,0 s
  contra 6,1 s do JSON; até os painéis 2,8 s direto e 3,3 s pelo MaiSim, contra 9–12 s e 16–17 s. Conferido: decodificado
  igual ao .npz bit a bit; medição contra smauto.metrics nos dados exatos ≤ 9·10⁻¹³ da fundamental.

- **Rodadas de fora do MMC** (ex.: /maisim/simu): os canais que não são do catálogo do MMC aparecem em "Sinais da
  rodada" no Sinais ▾, e um painel com eles é posto no topo se nenhum painel os mostra. Numa rodada do /maisim/simu, os
  painéis sem dados (os do MMC) se escondem. Ao vivo, painel sem dados não força mais remontar tudo a cada lote.

- **Conexão ao vivo só com a aba à vista** (18/10, chat do simu; pedido de Marcelo: "a lateral some, demora"): o
  navegador abre no máximo 6 conexões HTTP/1.1 por endereço (localhost:7100), somando as abas, e cada `EventSource` do
  ao vivo segura uma. Com 6 abas do scope, ou do simu com o scope embutido, a próxima página do MaiSim ficava na fila,
  sem o trilho. Medido numa instância isolada: com 6 abas à vista, a página inicial não carrega em 6 s; com elas
  escondidas, carrega em ~0,1 s. Agora o `scope.js` fecha o `EventSource` quando a aba vai para o segundo plano
  (`visibilitychange`) e reconecta ao voltar. O servidor manda a rodada desde o começo para quem chega, então nada se
  perde. Aberta em segundo plano, só conecta quando aparece.
  * Só fecha depois de **30 s** escondida (`esperaEscondida`): trocar de aba rápido não reenvia a rodada.
  * **Rodada numerada**: a meta não identifica a rodada (repetir a mesma dá meta igual), então o servidor acrescenta
    `_rodada_vivo` (`<partida do servidor>-<n>`) a cada `inicio` publicado. Na página, só o 1º `inicio` de cada conexão
    (a repetição) com a meta igual é "a mesma rodada": painéis e zoom ficam e a medição recalcula (`A.ger` entra na
    chave). Qualquer outro `inicio` é rodada nova, como antes. Com um servidor antigo (sem o número), vale a regra do
    1º `inicio`.
  * O reenvio para quem conecta é serializado **fora da trava** (antes, dentro): uma rodada grande não para o
    servidor. A foto e a inscrição na fila continuam juntas, então a ordem dos eventos não muda.
  * Revisado por workflow adversarial (8 achados confirmados, todos corrigidos). Teste:
    `simu/validacao/tela/fila_tema_tela.js` 24/24, numa instância isolada (`simu/validacao/sobe_fila.sh`). O
    segundo plano é simulado (`document.hidden` + `visibilitychange`); a fila de 6 conexões é a real do Chromium.
  * O servidor do scope em uso só pega a numeração depois de reiniciado (`npm run maisim`).

- **Cores** (18/10, chat do simu; pedido de Marcelo):
  * **Comparar**: B tinha todos os sinais em preto tracejado (`#111`) e, com vários sinais, não dava para saber quem era
    quem. Agora B usa a cor do mesmo sinal em A, misturada com o branco a 50% (`corClara`), tracejada; legenda, cursor e
    espectro seguem a mesma cor.
  * **A cor de cada sinal**: em Sinais ▾, uma amostra ao lado do ×1 abre a paleta das clássicas (14: vermelho,
    vermelho escuro, laranja, marrom, ouro, verde, verde escuro, ciano, azul, azul escuro, roxo, magenta, cinza,
    preto), um campo `#rrggbb` (Enter; `#rgb` também), o seletor livre do navegador e "padrão" (volta à paleta pela
    ordem). Vale para o mesmo sinal em todos os painéis e fica no navegador (`maisim-scope-cores`).
  * Defeito achado no caminho: um clique num botão que o próprio menu redesenha fechava o menu, porque o botão já tinha
    saído da página quando o clique chegava ao documento. O fechamento agora olha o caminho do clique na hora em que
    ele aconteceu (`composedPath`).
  * Teste: `simu/validacao/tela/scope_cores_tela.js` 10/10, na instância isolada (`sobe_fila.sh`), só lendo duas
    gravações do simu.
- **Sinais digitais** (27/10): um canal só com 0 e 1 (o gate, a saída de um comparador ou de um bloco lógico) é desenhado em
  degrau, o valor mantido até a amostra seguinte (antes, uma reta entre um 0 e um 1 inventava rampas). Um aviso discreto
  embaixo do gráfico ("amostrado a cada X; g chaveia mais rápido que isso — diminua o intervalo de amostra") quando um sinal
  digital muda em mais de 40% das amostras, ou muda com a amostra mais longa que meio período da fonte de sinal mais rápida do
  circuito (`meta.f_sinais`, que o simu grava: a portadora de um PWM). Teste: `simu/validacao/tela/scope_digital_tela.js`.
- **+ Painel XY** (25/10, no lugar das janelas "Space Vector Diagram" e "U-Z*i Diagram" do Gecko, que o MaiSim não mostra):
  um painel de trajetória, configurado em **XY ▾** e explicado no **ⓘ**. *Livre*: Y contra X, quaisquer dois sinais da rodada.
  *Vetor espacial*: três fases a, b, c (achadas pelos nomes: `i_a`, `i_b`, `i_c`) → Clarke invariante em amplitude, a mesma do
  `SpaceVectorDisplay` do Gecko (α = (2a − b − c)/3, β = (b − c)/√3), β contra α; com **dq**, Park pelo ângulo θ (um sinal em
  rad, ou 2π·f·t + φ₀): d = α cos θ + β sin θ, q = −α sin θ + β cos θ. *U–Z·i*: o bloco UZI do Gecko (`ReglerU_ZI` +
  `UZiDisplay`): até dois pares (u, i), cada um com a sua impedância Z (Ω), e o ponto (u, Z·i) — u na horizontal, Z·i na
  vertical, os dois em volts, o 1º par em vermelho e o 2º em azul, como lá. **Média móvel** (µs) = o "Average time" do Gecko;
  **Tempo**: a rodada inteira, os últimos N períodos de f (ao vivo acompanha o fim), t₀–t₁ ou o zoom do tempo dos painéis
  ligados; **Mesma escala nos dois eixos** (o círculo sai círculo). Início ○, fim ●, a seta da origem ao fim (vetor, U–Z·i); o
  mouse mostra o ponto mais perto (t, x, y); o cursor de um painel do tempo marca o instante. Arrastar = zoom; duplo clique ou ⛶
  volta. Calculado no navegador sobre os dados gravados (a simulação não muda); ao vivo, a cada lote. No layout e nas visões
  exportadas (`xy` no item; `sinais` são os que ele usa), e no padrão do circuito (`<nome>.scope.json`): o
  `exemplo_inversor_trifasico` abre com o αβ e o dq (f = −60 Hz) das correntes e o U–Z·i de v_an; o
  `exemplo_inversor_ponte_completa`, com o U–Z·i da carga RL (|Z| = 10,69 Ω, média de 200 µs). Teste: `scope_xy_tela` (os
  dois exemplos, pelo padrão, e o inversor trifásico montado à mão).
- **Gatilho** (19/12, a F2 do plano dos controles ao vivo): um painel do tempo vira a tela de um osciloscópio com gatilho, em
  **Gatilho ▾** (explicado no **?**). Fonte (qualquer sinal da rodada, mesmo fora do painel), borda (subida, descida,
  qualquer), nível com histerese (como um Schmitt: só dispara depois de a fonte ir além do outro lado do nível por essa
  margem; a ondulação de um PWM não dispara várias vezes), janela e pré-disparo, holdoff e persistência (1 a 16 varreduras
  sobrepostas, as de antes mais apagadas; na legenda, só a mais nova). O eixo vira t − t_disparo, com o instante do disparo
  interpolado entre duas amostras. **Ajustar**: o nível no meio da faixa (percentis 1 e 99), a histerese em 3 % dela e a
  janela de dois períodos (pelos disparos); com a fonte parada (um botão solto), avisa e não muda nada: um nível igual ao
  valor dela nunca dispararia. Na 1ª vez que se liga o gatilho num Run, com a fonte parada ou andando bem devagar (o capacitor que
  carrega pela fuga de uma chave aberta: só sobe ou só desce, até 5 % do valor na tela), a borda Mudança já vem escolhida, com o aviso. O passo a passo, com o exemplo de um botão, está no próprio menu, em **Como usar**. A borda **Mudança** dispensa o nível: dispara quando a fonte sai do valor em que estava parada, ou
  da faixa em que se repetia, por uma janela ou mais (numa onda, de duas a quatro janelas, cada uma com um período ou mais). A folga é
  0,1 % do valor, um quarto da faixa e o que a fonte, pelo que vinha andando, ainda pode andar (cresce com a distância, no sentido em que ela vai): assim a crista de
  uma onda lenta não dispara, nem a achatada (a rede, a referência com 3ª harmônica), e um degrau em cima de um sinal que já anda depressa
  precisa ser bem maior que esse andar. Enquanto ela varia demais, não arma, e a tela diz isso. A regra é a classe `Mudanca`, a mesma numa gravação (tudo de uma vez) e no Run (aos blocos, na
  vigia, que começa pelo que a tela já tem). Ao vivo só há o Único e o Normal. Ligar o gatilho pela primeira vez com a fonte parada
  (ou escolher logo depois uma fonte parada) já traz a Mudança, armada. Um PWM que muda de largura fica na mesma faixa e não dispara, nem uma mudança do tamanho da ondulação e mais lenta que a janela. Numa gravação, ◀ ▶ ▶| andam de um disparo a outro (mudar o nível fica no mesmo
  ponto da rodada); no Run, tirar o gatilho devolve a escala de antes (a **Escala** muda também a janela dele) e ligar de novo arma na hora, sem a captura da vez passada (depois do Parar, em que nada mais dispara, vale a última); ao vivo, **Auto** (sem disparo, desenha o fim), **Normal** (só com disparo; senão fica a última) e
  **Único** (arma, captura o 1º disparo e trava, com a rodada andando). À espera do disparo (o Único armado, o Normal antes do 1º), o painel
  segue ao vivo, como os sem gatilho (`esperaGat`, `telaGat`): as amostras são as que a página já tem, a largura é a da janela do gatilho
  (ou a tela toda, se ela for menor), o eixo é o do Run e, nas bordas com nível, a linha dele aparece por cima; o zoom de então muda só a
  largura, em volta de onde o disparo vai aparecer (com a tela parada, abre o trecho escolhido). Cursores A e B (Δt, 1/Δt); o nível se arrasta
  pela linha tracejada com o T; arrastar = zoom; duplo clique volta. A conta é no servidor do scope (`gatilho.py`, numpy;
  `GET /gatilho` e `/gatilho/ajuste`), sobre todas as amostras: com mais amostras que pontos na tela, cada ponto leva o mínimo
  e o máximo delas (a envoltória: um pulso de uma amostra não some), e a resposta é binária (float32, com um cabeçalho em
  JSON); a mesma conta serve ao Run. Numa gravação, os canais ficam num cache (duas gravações) e os disparos
  também: andar de um disparo ao outro custa ~2 ms; ao vivo, um pedido por vez no ritmo do redesenho (≥ 400 ms), sobre o fim
  da rodada. Os sinais do passo fino (que a página reconstrói) ficam fora; comparando, a B dispara pela mesma regra, separada.
  O tempo comum sai do painel com gatilho; o **Medir** fica, com a janela contada a partir do disparo que está na tela (a
  varredura mais nova; comparando, cada rodada do seu), sobre todas as amostras. O PNG leva uma linha com o gatilho e os cursores. No layout, nas visões
  exportadas e no padrão do circuito (`gat` no item): o `exemplo_tca785_ponte` abre com um ciclo disparado na subida da rede
  (a rampa e os pulsos parados na tela; o cursor B no pulso Q2: 2,812 ms = 60,7°). Testes: `gatilho_offline` (a conta e as
  rotas), `scope_gatilho_tela` (gravação, comparação e ao vivo), `scope_gatilho_mudanca_tela` (a Mudança num Run, com um botão), `scope_gatilho_rearme_tela` (armar de novo num Run).

- **Run (sem fim)**: cada painel do tempo ganha **Run ▾**, com três modos: **Janela** (os últimos segundos, a do ⚙),
  **Rolagem** (a sessão inteira, em mínimo e máximo) e **Mostrador** (o valor de agora, a média e o eficaz). **Capturar a
  tela** guarda a janela, o mostrador e a tendência numa gravação à parte, com a rodada andando. **Escala** é o tempo por divisão, como no
  osciloscópio: escolhe quanto da janela aparece, com o 0 à esquerda. Uma janela curta vai em quadros inteiros, uns quatro
  por segundo. **Pausar**, num Run, segura a tela como estava (as medidas e o gatilho leem os mesmos dados) enquanto a
  simulação anda; a rodada seguinte o desliga. No MaiSim online a tela andando vai reduzida (mínimo e máximo de cada
  trecho, `MAISIM_SCOPE_ENVIO_KIB_S`); com a simulação pausada chega inteira, e é aí que o Medir vale. O modo do painel, a
  escala e o gatilho ficam no layout do circuito. `GET /xy` dá a tela inteira de um par de sinais para o painel XY. Testes:
  `scope_run_firme_tela`, `scope_escala_run_tela`, `scope_envio_online_tela`, `bancada_scope_tela`,
  `bancada_scope_paineis_tela`, `scope_gatilho_medir_tela`.

## Arquivos
`servidor.py` (HTTP + Server-Sent Events, só biblioteca padrão), `publica.py` (fila com envio em lotes e as máscaras de
PWM), `static/` (página; uPlot 1.6.30, MIT, cópia local). Sem `--scope`, o `run.py` não muda (séries idênticas).
Próximos: medidas no cursor.

## Painel novo sumindo em "só a rodada" (19/10, achado de Marcelo)
- "Quando coloquei painel novo e selecionei o que medir, ele não apareceu; daí quando fui em + novo painel apareceram os
  dois": marcar o 1º sinal guarda o layout (que recalcula quem aparece) antes de montar o gráfico, e em "só a rodada" um
  painel com sinais e sem gráfico era tratado como painel do MMC e escondido; nada recalculava depois, até a próxima
  mudança no layout. Agora quem decide é a existência dos sinais na rodada (`mostravel`, pelos dados), não ter gráfico.
- O "+ Painel" do topo, em "só a rodada", vai para o fim da seção da rodada (antes ia para o fim do layout, numa seção do
  MMC escondida).
- Prova: `simu/validacao/tela/scope_painel_tela.js` 6/6 na instância isolada (falha no código antigo: o painel
  montado escondido, com 300 px); `fila_tema_tela.js` 24/24.

## Comparar com intervalos diferentes (19/10, achado de Marcelo)
- "Nesse comparar, não seria interessante o nome da simulação? E para comparar, precisa do mesmo passo? Múltiplo?
  Intervalo?" — a pergunta achou um erro: o Comparar casava a amostra k da B com a k da A. Com intervalos de
  amostragem diferentes (o tempo final ÷ as amostras guardadas do ⚙ — as rodadas dele de hoje tinham 100 µs e 200 µs), a B
  aparecia esticada ou encolhida no tempo, sem aviso; e a medição da B usava o intervalo da A.
- Agora: com os mesmos instantes, como sempre (casar pela amostra); com instantes diferentes, o eixo do tempo é a união
  dos instantes das duas e cada série vai nos SEUS (null nos da outra; `spanGaps` liga os pontos), sem inventar valor
  entre amostras — qualquer Δt, intervalo, começo ou duração. O status avisa ("intervalos diferentes (A 100 µs, B 200
  µs): cada uma nos seus instantes"). A medição de cada rodada usa o intervalo dela. O modo fino (canais do gateway do
  MMC) fica desligado quando as grades diferem.
- A lista das gravações mostra o circuito e o intervalo: "MaiSim / simu · marcelo_1 · Teste2 · 19/10 09:48 · 200 µs".
- Prova: `simu/validacao/tela/comparar_tela.js` 6/6 na instância isolada — a mesma senoide de 50 Hz com 100 µs e com
  200 µs: a B nos instantes dela com erro máximo de 3e-13 V (no código antigo, 360 V: o teste falha nele), a medição com o
  intervalo de cada uma, a lista, e A × A sem aviso. `scope_painel_tela.js` 6/6 e `fila_tema_tela.js` 24/24.

## Recolher, expandir e arrastar seções (19/10, pedido de Marcelo)
- "Quando tiver painel, poder expandir, recolher… e se ainda der drag and drop para eles": o arrastar de painel (alça ⠿)
  já existia; entraram:
  * **seta ▾ da seção**: recolhe a seção — os painéis dela somem e o título mostra quantos são ("3 painéis"); no índice
    ela aparece com ▸. Ir a um painel dela pelo índice, soltar um painel nela ou o "+ Painel" abrem a seção;
  * **seta ▾ do painel**: fica só a linha do título (sem as ferramentas); abrir devolve o gráfico na largura certa;
  * os dois ficam no layout guardado (`recolhida` na seção, `recolhido` no painel; layouts antigos abrem tudo aberto);
  * **⤢ expandir**: o painel ocupa a janela inteira (no simu, a doca do scope), com o fundo escurecido; Esc, ⤡ ou um
    clique fora voltam ao tamanho de antes. Enquanto expandido, o ✕ de remover some (ao lado do voltar, apagaria o
    painel por engano). Não fica guardado;
  * **⠿ da seção**: arrasta a seção inteira, com os painéis dela; cai antes da seção que estiver abaixo do mouse, ou no
    fim, se não houver nenhuma (a linha azul mostra onde). No **índice**, o nome da seção também arrasta (layout longo:
    sem rolar a página durante o arrasto).
- Prova: `simu/validacao/tela/scope_recolher_tela.js` 15/15 na instância isolada (três seções sobre uma gravação
  pequena): recolher a seção e o painel, guardados ao recarregar, abrir de novo com o gráfico; expandir (1324 × 1280 px
  numa janela de 1400 × 1300) e voltar ao tamanho exato por Esc e pelo clique fora; a S3 para antes da S1, a S1 para o fim,
  a ordem guardada; o nome da S1 no índice para o topo; e o arrastar de painel dentro de um iframe, como na doca do simu.
  `scope_painel_tela.js` 6/6, `comparar_tela.js` 6/6, `scope_cores_tela.js` 10/10, `fila_tema_tela.js` 24/24.
- Achado ao testar: o `dragAndDrop` do Playwright não começa o arrasto quando precisa rolar a página até o alvo (nenhum
  evento de arrasto sai); o teste arrasta como uma pessoa (desce o botão, anda em passos, solta) numa janela alta.
