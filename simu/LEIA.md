# MaiSim / simu — monte e simule circuitos

O simu é o editor de circuitos do MaiSim: você monta o circuito no navegador, escreve o controle em Python, simula e vê
as medidas no scope. Quem simula é o GeckoCIRCUITS (o "cérebro"): cada edição na tela vira um pedido ao próprio Gecko,
que aplica e grava o `.ipes`.

Este é o guia de uso. O controle tem um guia próprio, o [`GUIA_CONTROLE.md`](GUIA_CONTROLE.md) (também no botão **?**
do painel Controle), e o diário de como tudo foi feito, com as decisões e os testes, está no
[`HISTORICO.md`](HISTORICO.md).

## Subir e abrir

- Com o MaiSim inteiro: `cd app && npm run maisim` e abra **http://localhost:7100/maisim/simu/** (ou pelo menu lateral,
  cartão "Simu: monte e simule").
- Só o simu: `python3 simu/servidor.py` (da raiz do projeto) e abra http://localhost:7101/maisim/simu/.

As portas e as pastas ficam em [`config/padrao.env`](../config/padrao.env).

## O circuito

- **Abrir** mostra os circuitos em grupos: os exemplos do repositório ([`exemplos/`](../exemplos/)), os seus
  (`~/.local/share/maisim/circuitos`), a biblioteca de subcircuitos e, se o GeckoCIRCUITS foi baixado, os exemplos dele.
- **Arquivo ›** novo circuito, salvar (disquete ou Ctrl+S; o pontinho laranja indica mudança não salva), salvar como…, salvar o desenho
  do circuito em SVG (a folha que está à vista, inteira, com o que o olho mostra; `static/svg.js`).
  Um exemplo do repositório não é gravado por cima: ele vai para os seus circuitos com Salvar como.
- **Editar:** a paleta (as abas do Gecko e a busca) põe componentes na folha; arrastar move, R gira, Delete apaga,
  Shift seleciona vários, Ctrl+C / Ctrl+X / Ctrl+V copiam, recortam e colam, e dá para desfazer. Selecionar mostra o
  painel do componente: nome, parâmetros, ligações (mesmo rótulo, mesmo nó, como no Gecko), o que um medidor mede, e o
  check de desativar (o componente fica no circuito, cinza).
- **Fios:** puxados de um terminal a outro; os rótulos de nó ligam pontos distantes.
- **Subcircuitos:** clicar num subcircuito abre a folha de dentro (editando, o clique seleciona e o duplo clique abre;
  Esc volta). Um subcircuito selecionado pode ir para a
  **biblioteca** (salvar na biblioteca…) e ser posto em outros circuitos pela aba Biblioteca da paleta. Mudanças dentro
  de um subcircuito valem para todos os iguais.
- **Variáveis globais ($)** (Simulação › variáveis globais): um parâmetro ligado a `$La` vale o da variável, como no Gecko.

## Simular

- **▶** (ou Ctrl+Enter) simula; **⚙** ao lado define Δt, tempo final, nome da rodada e a amostra do scope (o intervalo: a cada 2µ…; os números aceitam prefixo, 0,5u, 20m, 1k). Espaço pausa
  e continua. Enquanto roda, o circuito não aceita edição.
- Os sinais são as saídas dos medidores e dos blocos de controle (nome = rótulo da saída; dentro de um subcircuito, com
  o nome dele na frente; um bloco de várias saídas, como abc>>dq, DEMUX ou Java, dá um sinal por saída, sem rótulo
  `<bloco>_<saída>`, e as caixinhas → Scope/→ Controle valem para o bloco inteiro). Eles aparecem ao vivo no scope, que abre ao lado ou embaixo, na mesma janela.
- **∞ Run**, ao lado do ▶: ligado, a simulação anda até o **Parar**, sem tempo final (o tempo final do ⚙ vira a janela do
  Scope). As peças da aba **Interativos** (chave, botão de apertar, resistor variável, potenciômetro, LED) e os CONST da tabela
  **Ao vivo** se mexem com a rodada andando, no desenho ou no cartão; também numa rodada com fim. O limite de velocidade (⚙ ou
  o cartão) dá tempo para isso. **● Gravar daqui…** grava um trecho em resolução cheia, e **Virar rodada** passa as posições
  de agora para o circuito. Os movimentos ficam em `vivos.jsonl`, na pasta da rodada, e **↻ repetir** roda de novo com eles.
  Ver `GUIA_CONTROLE.md`.
- Cada rodada fica em `~/.local/share/maisim/rodadas/<data>_<nome>/`, com o circuito exato, o `.npz` do scope e um
  `resumo.md` (média, pico a pico, eficaz, fasor de cada canal). No scope, o **Comparar** põe duas rodadas lado a lado.

## O controle em Python

O painel **Controle** (aba ao lado do scope, botão `</>`) liga um código Python à simulação, amostrado a cada Ts:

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

- `m` são as medidas (os mesmos nomes do scope), `p` os parâmetros do painel (ganhos, referências, `p["Ts"]`), `e` o
  estado que você guarda entre amostras. As **atuações** são os blocos CONST do circuito marcados no painel.
- No painel: Ts, o **atraso da atuação** (logo, na amostra seguinte, ou uma latência), os parâmetros e os
  **acionamentos** no tempo (um degrau de carga ou de referência, por exemplo).
- **Arquivos:** um circuito novo já vem como um DSP, `leitura.py` → `controle.py` → `escrita.py`. Um `.py` que não é
  controlador é um módulo (quem importa chama, na mesma amostra).
- **Vários controladores:** cada controlador roda num processo à parte, com as medidas que lê e as atuações que escreve,
  ou uma instância por subcircuito. Eles conversam por mensagens (`envia(para, dados)`, `recebe()`), com a latência da
  rede. O **◇ diagrama** mostra quem lê o quê, quem manda para quem e o que sai.
- O código vai junto com o circuito, em `<modelo>.controle.json` ao lado do `.ipes`.

Como o tempo funciona (a linha do tempo de uma amostra, Ts × Δt, PWM no código) e os cuidados estão no
[`GUIA_CONTROLE.md`](GUIA_CONTROLE.md).

## Exemplos

Em [`exemplos/`](../exemplos/), abertos pelo **Abrir**:

- `exemplo_controle_pi.ipes`: PI de corrente num RL;
- `exemplo_controle_pwm.ipes`: buck com PWM de 5 kHz e PI, o PWM feito no código;
- em malha aberta, com o PWM no próprio circuito (portadora triangular + comparador; a razão cíclica num CONST, sem código) e
  os medidores nomeados para o scope: `exemplo_buck.ipes` (48 V → 24 V), `exemplo_boost.ipes` (24 V → 48 V),
  `exemplo_buck_boost.ipes` (24 V → −24 V), `exemplo_ponte_h_cc.ipes` (quatro quadrantes, um motor CC simples),
  `exemplo_inversor_meia_ponte.ipes`, `exemplo_inversor_ponte_completa.ipes` e `exemplo_inversor_trifasico.ipes` (SPWM),
  `exemplo_retificador_monofasico.ipes` (ponte com filtro capacitivo), `exemplo_retificador_trifasico.ipes` (ponte de 6
  diodos) e `exemplo_retificador_trifasico_controlado.ipes` (6 tiristores; α pela variável `$t_alfa` = α/(360·f)).
- `exemplo_555_astavel.ipes`: o CI 555 da paleta (aba CI) num astável de ~686 Hz.
- `exemplo_sg3525_buck.ipes`: o CI SG3525 da paleta regulando um buck de 24 V para 12 V (~47 kHz), com partida suave e
  degrau de carga aos 20 ms.
- `exemplo_pc817_isolado.ipes`: o CI PC817 da paleta (optoacoplador) passando uma onda quadrada de 10 kHz para um lado
  isolado, com terra próprio.
- `exemplo_tl431_shunt.ipes`: o CI TL431 da paleta como regulador shunt de 5 V, com a fonte variando de 8 a 16 V.
- `exemplo_uc3843_boost.ipes`: o CI UC3843 da paleta num boost em modo corrente, 12 → 20 V, com um degrau de carga.
- `exemplo_ir2110_meia_ponte.ipes`: o CI IR2110 da paleta acionando uma meia ponte (buck síncrono de 48 V) com bootstrap e tempo morto.
- `exemplo_7805_fonte.ipes`: o CI 7805 da paleta numa fonte linear completa (ponte de diodos, 2200 µF, degrau de carga).
- `exemplo_lm317_ajustavel.ipes`: o CI LM317 da paleta numa fonte ajustável de 7,56 V, com o limite de corrente segurando um quase curto.
- `exemplo_tlp250_igbt.ipes`: o CI TLP250 da paleta acionando o IGBT de um chopper de 100 V, com o comando isolado.
- `exemplo_ir2104_meia_ponte.ipes`: o CI IR2104 da paleta num buck síncrono de 48 V, com um PWM só e o tempo morto do chip.
- `exemplo_tc4420_boost.ipes`: o CI TC4420 da paleta acionando o MOSFET de um boost de 12 V a partir de um PWM de 3,3 V.
- `exemplo_lm358_lm393_corrente.ipes`: os CIs LM358 e LM393 da paleta medindo a corrente num shunt e dando alarme acima de ~1,2 A.
- `exemplo_acs712_chopper.ipes`: o CI ACS712-20A da paleta medindo a corrente de um chopper de 24 V, isolado da potência.
- `exemplo_amc1301_shunt.ipes`: o CI AMC1301 da paleta lendo um shunt no nó da chave de um chopper de 48 V, com saída isolada.
- `exemplo_tca785_ponte.ipes`: o CI TCA785 da paleta, sincronizado com a rede de 127 V, disparando uma ponte monofásica de quatro tiristores (α ≈ 61°).
- `exemplo_moc_triac.ipes`: os CIs MOC3021 e MOC3041 da paleta ligando dois TRIACs na rede de 127 V no mesmo instante: um na hora, o outro na passagem por zero.
- `exemplo_tl494_buck.ipes`: o CI TL494 da paleta na fonte da folha de dados (buck de 32 V para 5 V / 10 A, 20 kHz), com partida suave pelo DTC e, numa sobrecarga, o limite de corrente pelo amplificador 2.
- `exemplo_lm2596_buck.ipes`: o CI LM2596-ADJ da paleta num buck de 20 V para 5 V (33 µH, 220 µF com 50 mΩ), ligado pelo ON/OFF e com um degrau de carga de 0,5 para 2 A.
- `exemplo_irs2153_meia_ponte.ipes`: o CI IRS2153D da paleta numa meia ponte autoscilante de 310 V (50 kHz, 1 mH e 100 Ω), alimentado pelo resistor do barramento e desligado pelo CT por 0,5 ms.
- `exemplo_tl072_filtro.ipes`: o CI TL072 da paleta num passa-baixas Butterworth de 4ª ordem (~1 kHz, duas seções Sallen-Key) que tira o seno de 60 Hz de um PWM de 10 kHz.
- `exemplo_lm324_lm339_pwm.ipes`: os CIs LM324 e LM339 da paleta num modulador PWM analógico de 12 V: o oscilador de triângulo de ~1 kHz (comparador com histerese e integrador), o PWM de ~70 % contra uma referência e um passa-baixas Sallen-Key que devolve a média.
- `exemplo_reguladores_simetrica.ipes`: os CIs 7815 e LM337 da paleta numa fonte simétrica de ±15 V (transformador com derivação central, ponte de diodos, 2200 µF por trilho, 0,5 A de cada lado).
- `exemplo_uc3844_flyback.ipes`: o CI UC3844 da paleta num flyback isolado de 48 V para 12 V (transformador ideal 2 : 1 com 500 µH de magnetizante), com o TL431 e o PC817 na realimentação; a chave em metade da frequência do oscilador e a carga dobrando aos 10 ms.
- `exemplo_6n137_hcpl3120_acionamento.ipes`: os CIs 6N137 e HCPL-3120 da paleta numa cadeia de acionamento isolado (PWM de 3,3 V a 50 kHz → 6N137 → HCPL-3120 → porta com 15 V), com uma chave e uma carga RL de 48 V; dois terras ligados só por 10 MΩ.
- `exemplo_ina240_meia_ponte.ipes`: o CI INA240A2 da paleta lendo um shunt no nó chaveado de uma meia ponte com SPWM (24 V, 60 Hz, portadora de 20 kHz); a saída em torno de 2,5 V segue a corrente nos dois sentidos.
- `exemplo_mc34063_buck.ipes`: o CI MC34063 da paleta no abaixador da folha de dados (25 V → 5 V com 500 mA), com o limite de corrente pelo shunt de 0,33 Ω.
- `exemplo_74hc_logica.ipes`: três CIs lógicos da paleta (74HC14 oscilador RC, 74HC74 divisor por 2, 74HC08 com ENABLE).
- `exemplo_chave_botao_led.ipes`: as peças da aba Interativos (5 V): a chave E o botão, num 74HC08, acendem o LED verde; o potenciômetro muda o brilho do vermelho. Para mexer com a simulação andando (modo Run).
  Montados por `validacao/exemplos_monta.py` e conferidos com a teoria por `validacao/exemplos_api.py`.

Os CIs da paleta (aba **CI**) ficam em `ci/<id>.ipes` (o número de cada pino em `ci/ci.json`), montados por
`validacao/ci_monta.py` a partir de peças do Gecko: são subcircuitos prontos, entregues a todo mundo com o MaiSim. A caixa
de texto "MaiSim CI: <id>" dentro de cada um é a marca que o reconhece (`ipes.ci_da_folha`); as medidas de dentro de um CI
não viram sinal (nem coluna do Scope nem `m[...]`). Os textos (o nome e a folha de dados) ficam em `simu.ci.<id>.*`.

Os exemplos não usam subcircuitos da biblioteca (o de células em cascata, que usava o SM-HB do MMC, saiu em 22/10; a
cópia congelada para os testes fica em `validacao/dados/`). Um exemplo não se salva por cima: o "salvar" vira "salvar como".

Os exemplos que vêm com o GeckoCIRCUITS ficam fora do **Abrir** (nem todos rodam no MaiSim); `MAISIM_EXEMPLOS_GECKO=1` (em
`config/` ou no `.env`) os mostra.

## O Claude do MaiSim

O botão **✦** no cabeçalho faz o login (Claude Code), numa pasta só do MaiSim (`~/.claude-maisim`), sem tocar no
seu login de sempre. Na aba Controle, o botão **Claude** abre a conversa: ele vê o circuito, as medidas, as atuações, o código e os números da última rodada, e propõe mudanças no controle (código,
parâmetros, acionamentos, módulos e controladores). Nada muda sem você aplicar: dá para ver a diferença, aplicar ou
descartar. Ele não mexe no circuito; se faltar algo, diz o que montar.

O modo **simular sozinho** (até 3, 5, 10 ou 20 rodadas, desligado por padrão) deixa que ele simule cada versão, leia o
resultado e corrija, até dizer que terminou.

## Testes

Os testes do simu (API e tela) estão em [`validacao/`](validacao/LEIA.md); como rodar, no
[`CONTRIBUTING.md`](../CONTRIBUTING.md).
