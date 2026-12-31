// MaiSim / simu — os textos da tela de projeto do controle (projeto.js: o botão "Projetar" do painel Controle), em português e inglês (maisim-i18n.js: tr("chave"), data-tr* no HTML).
// Todo texto novo entra aqui com os dois idiomas lado a lado (a trava: simu/validacao/lingua_offline.py).
maisimI18n.add({
  "proj.bt": { pt: " Projetar", en: " Design" },
  "proj.t_bt": { pt: "projetar o controle: a planta do circuito, o Bode, o lugar das raízes, o degrau e a sintonia", en: "design the control: the plant of the circuit, the Bode plot, the root locus, the step and the tuning" },
  "proj.titulo": { pt: "Projeto do controle", en: "Control design" },
  "proj.t_titulo": { pt: "a planta sai do circuito aberto (ou é digitada), o compensador sai do cruzamento e da margem que você pede, e as curvas são as da malha que roda, com a amostragem e o atraso. Os ganhos ficam nos parâmetros do painel: aqui eles são lidos, e só mudam no Usar estes ganhos",
    en: "the plant comes from the open circuit (or is typed), the compensator comes from the crossover and the margin you ask for, and the curves are those of the loop that runs, with the sampling and the delay. The gains live in the panel's parameters: here they are read, and they only change with Use these gains" },
  "proj.t_fecha": { pt: "fechar o projeto e voltar ao código", en: "close the design and go back to the code" },
  "proj.t_fecha_trilho": { pt: "fechar o projeto e voltar ao circuito", en: "close the design and go back to the circuit" },
  "proj.circuito": { pt: "Circuito", en: "Circuit" },
  "proj.t_circuito": { pt: "a planta sai deste circuito, o que está aberto no editor. Clique para abrir outro", en: "the plant comes from this circuit, the one open in the editor. Click to open another" },
  "proj.varios": { pt: "Este circuito tem mais de uma chave ou medida. Escolha abaixo as da malha que você quer projetar.", en: "This circuit has more than one switch or measurement. Choose below the ones of the loop you want to design." },
  "proj.t_larga": { pt: "tela larga: o projeto por cima do circuito", en: "wide screen: the design over the circuit" },
  "proj.t_estreita": { pt: "voltar ao painel, ao lado do circuito", en: "back to the panel, beside the circuit" },

  // os gráficos
  "proj.v_bode": { pt: "Bode", en: "Bode" },
  "proj.v_raizes": { pt: "Raízes", en: "Roots" },
  "proj.v_degrau": { pt: "Degrau", en: "Step" },
  "proj.bode": { pt: "Diagrama de Bode", en: "Bode plot" },
  "proj.leg_malha": { pt: "malha aberta", en: "open loop" },
  "proj.leg_planta": { pt: "planta", en: "plant" },
  "proj.leg_comp": { pt: "compensador", en: "compensator" },
  "proj.a_ganho": { pt: "o ganho da malha, da planta e do compensador, em dB, pela frequência", en: "the gain of the loop, the plant and the compensator, in dB, against the frequency" },
  "proj.a_fase": { pt: "a fase da malha, em graus, pela frequência", en: "the phase of the loop, in degrees, against the frequency" },
  "proj.a_raizes": { pt: "o lugar das raízes, com os polos da malha fechada", en: "the root locus, with the closed-loop poles" },
  "proj.a_degrau": { pt: "a resposta ao degrau na referência", en: "the response to a step in the reference" },
  "proj.a_puxa_fc": { pt: "frequência de cruzamento: arraste, ou use as setas do teclado", en: "crossover frequency: drag it, or use the arrow keys" },
  "proj.a_puxa_pm": { pt: "margem de fase: arraste, ou use as setas do teclado", en: "phase margin: drag it, or use the arrow keys" },
  "proj.dica_arrasta": { pt: "Arraste o ponto do ganho para mudar o cruzamento e o da fase para mudar a margem.", en: "Drag the point on the gain to change the crossover, and the one on the phase to change the margin." },
  "proj.ganho_db": { pt: "Ganho (dB)", en: "Gain (dB)" },
  "proj.fase_graus": { pt: "Fase da malha (graus)", en: "Phase of the loop (degrees)" },
  "proj.raizes": { pt: "Lugar das raízes", en: "Root locus" },
  "proj.t_raizes": { pt: "onde ficam os polos da malha fechada quando o ganho vai de zero a infinito. Os círculos cheios são os polos com o ganho de agora; na área sombreada, a malha é instável",
    en: "where the closed-loop poles go as the gain goes from zero to infinity. The filled circles are the poles with the present gain; in the shaded area, the loop is unstable" },
  "proj.plano_s": { pt: "plano s", en: "s-plane" },
  "proj.plano_z": { pt: "plano z", en: "z-plane" },
  "proj.t_plano_s": { pt: "os polos da malha digital levados ao plano s (s = ln z / Ts), em Hz", en: "the poles of the digital loop taken to the s-plane (s = ln z / Ts), in Hz" },
  "proj.t_plano_z": { pt: "os polos da malha digital no plano z: estável dentro do círculo de raio 1", en: "the poles of the digital loop in the z-plane: stable inside the unit circle" },
  "proj.eixo_s": { pt: "Plano s: parte real e imaginária, em Hz", en: "s-plane: real and imaginary parts, in Hz" },
  "proj.eixo_z": { pt: "Plano z: parte real e imaginária", en: "z-plane: real and imaginary parts" },
  "proj.p_aberto": { pt: "polo da malha aberta", en: "open-loop pole" },
  "proj.p_zero": { pt: "zero da malha aberta", en: "open-loop zero" },
  "proj.p_fechado": { pt: "polo da malha fechada", en: "closed-loop pole" },
  "proj.p_limite": { pt: "no limite da estabilidade", en: "at the stability limit" },
  "proj.limite_x": { pt: "limite: ganho {k}×", en: "limit: gain {k}×" },
  "proj.ganho_k": { pt: "ganho", en: "gain" },
  "proj.t_k1": { pt: "voltar ao ganho do projeto", en: "back to the design's gain" },
  "proj.degrau_de": { pt: "Degrau de {v} na referência", en: "Step of {v} in the reference" },
  "proj.ve_y": { pt: "saída", en: "output" },
  "proj.ve_u": { pt: "atuação", en: "actuation" },
  "proj.eixo_y": { pt: "{nome} ({u})", en: "{nome} ({u})" },
  "proj.eixo_u": { pt: "Razão cíclica d", en: "Duty cycle d" },
  "proj.eixo_u_v": { pt: "Tensão da fonte (V)", en: "Source voltage (V)" },
  "proj.leg_calc": { pt: "calculado", en: "calculated" },
  "proj.leg_sim": { pt: "simulado no circuito", en: "simulated in the circuit" },

  // 1. a planta
  "proj.planta": { pt: "Planta", en: "Plant" },
  "proj.f_circuito": { pt: "Do circuito", en: "From the circuit" },
  "proj.t_f_circuito": { pt: "a função de transferência sai do circuito aberto, no ponto de operação dele", en: "the transfer function comes from the open circuit, at its operating point" },
  "proj.f_digitada": { pt: "Digitada", en: "Typed" },
  "proj.t_f_digitada": { pt: "você digita o numerador e o denominador em s", en: "you type the numerator and the denominator in s" },
  "proj.comando": { pt: "Comando", en: "Command" },
  "proj.t_comando": { pt: "o que o controle aciona: a chave (pela razão cíclica) ou a fonte comandada", en: "what the control drives: the switch (through its duty cycle) or the commanded source" },
  "proj.saida": { pt: "Saída controlada", en: "Controlled output" },
  "proj.t_saida": { pt: "a medida que a malha controla", en: "the measurement the loop controls" },
  "proj.alvo": { pt: "Valor da saída", en: "Output value" },
  "proj.t_alvo": { pt: "o ponto de operação: a saída em regime. A razão cíclica sai daqui. Vazio: a referência do painel", en: "the operating point: the steady output. The duty cycle comes from it. Empty: the panel's reference" },
  "proj.mais": { pt: "Frequência do PWM e outras chaves", en: "PWM frequency and other switches" },
  "proj.fpwm": { pt: "Frequência do PWM", en: "PWM frequency" },
  "proj.t_fpwm": { pt: "a frequência de chaveamento. Vazio: a do circuito ou a dos registradores do painel", en: "the switching frequency. Empty: the circuit's, or the one of the panel's registers" },
  "proj.entrega": { pt: "Saída do controle", en: "Control output" },
  "proj.t_entrega": { pt: "o que o compensador entrega: a razão cíclica, ou uma tensão que o código divide pela do barramento", en: "what the compensator gives: the duty cycle, or a voltage that the code divides by the bus voltage" },
  "proj.entrega_d": { pt: "razão cíclica", en: "duty cycle" },
  "proj.entrega_v": { pt: "tensão (÷ barramento)", en: "voltage (÷ bus)" },
  "proj.vbase": { pt: "Barramento", en: "Bus" },
  "proj.t_vbase": { pt: "a tensão pela qual o código divide a saída do compensador", en: "the voltage by which the code divides the compensator's output" },
  "proj.chave_x": { pt: "Chave {nome}", en: "Switch {nome}" },
  "proj.est_aberta": { pt: "aberta", en: "open" },
  "proj.est_fechada": { pt: "fechada", en: "closed" },
  "proj.est_complementar": { pt: "complementar", en: "complementary" },
  "proj.num": { pt: "Numerador", en: "Numerator" },
  "proj.t_num": { pt: "em s, com ponto decimal: 48 ou 48*(1 + 1e-5 s). Ou os coeficientes, de s⁰ para cima: [48, 4.8e-4]", en: "in s: 48 or 48*(1 + 1e-5 s). Or the coefficients, from s⁰ up: [48, 4.8e-4]" },
  "proj.den": { pt: "Denominador", en: "Denominator" },
  "proj.t_den": { pt: "em s, com ponto decimal: 1 + 1e-4 s + 1e-7 s^2. Ou os coeficientes, de s⁰ para cima: [1, 1e-4, 1e-7]", en: "in s: 1 + 1e-4 s + 1e-7 s^2. Or the coefficients, from s⁰ up: [1, 1e-4, 1e-7]" },
  "proj.tit_interna": { pt: "Interna: da atuação u até {i}", en: "Inner: from the actuation u to {i}" },
  "proj.tit_externa": { pt: "Externa: de {i} até {y}", en: "Outer: from {i} to {y}" },
  "proj.nome_interna": { pt: "Medida interna", en: "Inner measurement" },
  "proj.nome_externa": { pt: "Saída controlada", en: "Controlled output" },
  "proj.t_nome": { pt: "o nome que ela tem no seu controle: a primeira letra vai para o fim dos nomes dos ganhos (ki_v, ki_i). Com o nome de um medidor do circuito, a unidade vem dele", en: "its name in your control: the first letter goes at the end of the gains' names (ki_v, ki_i). With the name of a meter in the circuit, the unit comes from it" },
  "proj.sem_limite": { pt: "sem limite", en: "no limit" },
  "proj.atraso_planta": { pt: "Atraso da planta", en: "Plant delay" },
  "proj.t_atraso_planta": { pt: "um atraso puro da planta (transporte, sensor), além do atraso do controle", en: "a pure delay of the plant (transport, sensor), besides the control's delay" },

  // 2. a sintonia
  "proj.sintonia": { pt: "Sintonia", en: "Tuning" },
  "proj.sugere": { pt: "Sugerir", en: "Suggest" },
  "proj.t_sugere": { pt: "o MaiSim procura o compensador mais rápido que cumpre a margem de fase pedida, com 2 vezes de margem de ganho", en: "MaiSim looks for the fastest compensator that meets the phase margin you asked for, with a gain margin of 2 times" },
  "proj.m_painel": { pt: "Ganhos do painel", en: "Panel gains" },
  "proj.t_m_painel": { pt: "analisar a malha com os ganhos que estão nos parâmetros do painel", en: "analyse the loop with the gains that are in the panel's parameters" },
  "proj.m_projeto": { pt: "Projetar", en: "Design" },
  "proj.t_m_projeto": { pt: "calcular os ganhos a partir do cruzamento e da margem de fase", en: "calculate the gains from the crossover and the phase margin" },
  "proj.conjunto": { pt: "Malha", en: "Loop" },
  "proj.t_conjunto": { pt: "qual conjunto de ganhos do painel", en: "which set of gains of the panel" },
  "proj.pi": { pt: "PI", en: "PI" },
  "proj.t_pi": { pt: "PI: um integrador e um zero", en: "PI: an integrator and a zero" },
  "proj.type2": { pt: "Tipo II", en: "Type II" },
  "proj.t_type2": { pt: "tipo II: um integrador, um zero e um polo", en: "type II: an integrator, a zero and a pole" },
  "proj.type3": { pt: "Tipo III", en: "Type III" },
  "proj.t_type3": { pt: "tipo III: um integrador, dois zeros e dois polos. É o do buck com malha de tensão", en: "type III: an integrator, two zeros and two poles. It is the one for a buck with a voltage loop" },
  "proj.pid": { pt: "PID", en: "PID" },
  "proj.t_pid": { pt: "PID com filtro na derivada: dois zeros e um polo uma década acima do cruzamento", en: "PID with a filter on the derivative: two zeros and a pole a decade above the crossover" },
  "proj.fc": { pt: "Cruzamento", en: "Crossover" },
  "proj.t_fc": { pt: "a frequência em que a malha cruza 0 dB: quanto maior, mais rápida a resposta", en: "the frequency at which the loop crosses 0 dB: the higher it is, the faster the response" },
  "proj.pm": { pt: "Margem de fase", en: "Phase margin" },
  "proj.t_pm": { pt: "quanta fase falta para −180° no cruzamento: de 45° a 70° é o usual", en: "how much phase is left to −180° at the crossover: 45° to 70° is usual" },
  "proj.gm": { pt: "Margem de ganho", en: "Gain margin" },
  "proj.fp": { pt: "Polos em", en: "Poles at" },
  "proj.t_fp": { pt: "a frequência dos polos do compensador, acima do cruzamento. Mais alta: volta mais rápido de um distúrbio e amplifica mais o ruído. Vazio: o MaiSim calcula", en: "the frequency of the compensator's poles, above the crossover. Higher: a faster return after a disturbance and more noise gain. Empty: MaiSim calculates it" },
  "proj.auto": { pt: "automático", en: "automatic" },
  "proj.zeros": { pt: "zeros", en: "zeros" },
  "proj.polos": { pt: "polos", en: "poles" },
  "proj.dois": { pt: "dois iguais", en: "two equal" },

  // 3. a amostragem
  "proj.amostragem": { pt: "Amostragem", en: "Sampling" },
  "proj.digital": { pt: "Digital (.c)", en: "Digital (.c)" },
  "proj.t_digital": { pt: "a malha como roda no código: amostrada a cada Ts e com o atraso da atuação", en: "the loop as it runs in the code: sampled at every Ts and with the delay of the actuation" },
  "proj.analogico": { pt: "Analógico", en: "Analogue" },
  "proj.t_analogico": { pt: "a malha contínua, sem amostragem", en: "the continuous loop, without sampling" },
  "proj.Ts": { pt: "Ts", en: "Ts" },
  "proj.t_Ts": { pt: "o período de amostragem. Vazio: o do painel", en: "the sampling period. Empty: the panel's" },
  "proj.atraso": { pt: "Atraso", en: "Delay" },
  "proj.t_atraso": { pt: "o tempo entre medir e a atuação valer. Vazio: o do painel", en: "the time between measuring and the actuation taking effect. Empty: the panel's" },
  "proj.ts_painel": { pt: "São os do painel Controle.", en: "They are the ones of the Control panel." },
  "proj.ts_mudado": { pt: "Mudados só aqui: no painel, Ts = {ts}. Apague para voltar.", en: "Changed only here: in the panel, Ts = {ts}. Clear them to go back." },

  // 4. no circuito
  "proj.no_circuito": { pt: "Código e simulação", en: "Code and simulation" },
  "proj.col_painel": { pt: "no painel", en: "in the panel" },
  "proj.col_projeto": { pt: "deste projeto", en: "of this design" },
  "proj.s_igual": { pt: "✓ Sincronizado: o painel e o código em {ling} usam estes ganhos.", en: "✓ In sync: the panel and the {ling} code use these gains." },
  "proj.s_igual_desl": { pt: "✓ Sincronizado: o painel tem estes ganhos. O controle está desligado.", en: "✓ In sync: the panel has these gains. The control is off." },
  "proj.s_difere": { pt: "O painel ainda usa outros ganhos.", en: "The panel still uses other gains." },
  "proj.s_troca": { pt: "O código de agora é um PI (Kp e Ki). Este tipo pede o módulo compensador: crie o controle, ou escolha PI.", en: "The present code is a PI (Kp and Ki). This type needs the compensador module: create the control, or choose PI." },
  "proj.s_sem": { pt: "Este circuito ainda não tem um controle com estes ganhos.", en: "This circuit does not have a control with these gains yet." },
  "proj.s_sem_atu": { pt: "Para o controle acionar esta chave, ligue um bloco CONST ao GATE dela.", en: "For the control to drive this switch, connect a CONST block to its GATE." },
  "proj.s_digitada": { pt: "Copie estes valores para o seu controle.", en: "Copy these values to your control." },
  "proj.usa": { pt: "Usar estes ganhos", en: "Use these gains" },
  "proj.cria": { pt: "Criar o controle", en: "Create the control" },
  "proj.usa_ref": { pt: "Este projeto é para {para}, e a {ref} do painel está em {de}. Levar {para} para a {ref} também? O degrau dela e o d0, se houver, acompanham.", en: "This design is for {para}, and the panel's {ref} is at {de}. Take {para} to {ref} too? Its step and d0, if any, follow." },
  "proj.usa_ref_sim": { pt: "Levar {para} também", en: "Take {para} too" },
  "proj.usa_ref_nao": { pt: "Só os ganhos", en: "Only the gains" },
  "proj.s_ref": { pt: "O painel tem estes ganhos, mas a {ref} dele está em {de}, e o projeto é para {para}.", en: "The panel has these gains, but its {ref} is at {de}, and the design is for {para}." },
  "proj.simula_com": { pt: "Usar e simular", en: "Use and simulate" },
  "proj.ver": { pt: "Ver o {arq}", en: "See {arq}" },
  "proj.t_ver": { pt: "abrir o código que roda, ao lado do circuito. O Controle da barra lateral volta a esta tela", en: "open the code that runs, beside the circuit. Control in the sidebar comes back to this screen" },
  "proj.exporta": { pt: "Exportar o .c", en: "Export the .c" },
  "proj.t_exporta": { pt: "o mesmo código, num pacote para o microcontrolador, o Simulink, o PLECS, o Typhoon HIL ou a FPGA", en: "the same code, in a package for the microcontroller, Simulink, PLECS, Typhoon HIL or the FPGA" },
  "proj.mini_igual": { pt: "✓ sincronizado", en: "✓ in sync" },
  "proj.mini_difere": { pt: "ganhos ainda não usados", en: "gains not used yet" },
  "proj.t_dobra": { pt: "recolher ou abrir este cartão", en: "collapse or open this card" },
  "proj.k_nota": { pt: "Com o ganho em {k}× (régua do lugar das raízes), a malha cruza em {fc}.", en: "With the gain at {k}× (slider of the root locus), the loop crosses at {fc}." },
  "proj.simula": { pt: "Simular e comparar", en: "Simulate and compare" },
  "proj.usados": { pt: "no painel: {lista}", en: "in the panel: {lista}" },
  "proj.nao_gravou": { pt: "os ganhos não foram para o painel: há um campo inválido nele", en: "the gains did not go to the panel: it has an invalid field" },
  "proj.cria_texto": { pt: "O MaiSim escreve o controle em Python e em C: a cada amostra ele lê {saida} e o compensador calcula a razão cíclica.", en: "MaiSim writes the control in Python and in C: at every sample it reads {saida} and the compensator calculates the duty cycle." },
  "proj.cria_troca": { pt: "O código de controle deste circuito vai ser trocado por um novo, em Python e em C: a cada amostra ele lê {saida} e o compensador calcula a razão cíclica. Os ganhos do código de agora saem do painel; os outros parâmetros ficam.", en: "The control code of this circuit will be replaced by a new one, in Python and in C: at every sample it reads {saida} and the compensator calculates the duty cycle. The gains of the present code leave the panel; the other parameters stay." },
  "proj.cria_pwm": { pt: "O PWM também fica no código, e aciona {atu}.", en: "The PWM is in the code too, and it drives {atu}." },
  "proj.cria_d": { pt: "O código escreve a razão cíclica em {atu}, e o PWM continua sendo o do circuito.", en: "The code writes the duty cycle to {atu}, and the PWM is still the circuit's." },
  "proj.cria_gerador": { pt: "O bloco {gerador}, que hoje dá o pulso fixo, vira um CONST ligado no mesmo lugar (dá para desfazer).", en: "The {gerador} block, which now gives the fixed pulse, becomes a CONST connected in the same place (this can be undone)." },
  "proj.d_gerador": { pt: "{gerador} trocado por {nome}, para o controle acionar a chave", en: "{gerador} replaced by {nome}, for the control to drive the switch" },
  "proj.criado": { pt: "controle criado, em Python e em C", en: "control created, in Python and in C" },
  "proj.simula_degrau": { pt: "Para comparar, a referência {ref} precisa de um degrau durante a simulação. Criar um acionamento de {de} para {para} em {t}?", en: "To compare, the reference {ref} needs a step during the simulation. Create an event from {de} to {para} at {t}?" },
  "proj.criar_degrau": { pt: "Criar e simular", en: "Create and simulate" },
  "proj.sem_ref": { pt: "Não achei nos parâmetros a referência desta saída (por exemplo, v_ref).", en: "The reference of this output (for example, v_ref) was not found in the parameters." },
  "proj.simulando": { pt: "Simulando…", en: "Simulating…" },
  "proj.simula_dura": { pt: "A simulação passa a durar {tfim}, para a partida assentar antes do degrau.", en: "The simulation will last {tfim}, so the start settles before the step." },
  "proj.compara_passo": { pt: "Esta rodada usou um passo de {dt}, para o PWM ter larguras mais finas.", en: "This run used a time step of {dt}, so the PWM has finer widths." },
  "proj.compara_ok": { pt: "Degrau de {deg}: a maior diferença entre o calculado e o simulado, na média de cada período do PWM, foi {dif} ({pct} % do degrau).", en: "Step of {deg}: the largest difference between the calculated and the simulated, averaged over each PWM period, was {dif} ({pct} % of the step)." },

  // o que a malha faz
  "proj.explica": { pt: "O que esta malha faz", en: "What this loop does" },
  "proj.instavel": { pt: "instável", en: "unstable" },
  "proj.x_instavel": { pt: "A malha é instável: a saída cresce em vez de parar na referência. Diminua o ganho ou o cruzamento.", en: "The loop is unstable: the output grows instead of settling at the reference. Lower the gain or the crossover." },
  "proj.x_cruza": { pt: "A malha cruza 0 dB em {fc}, com {pm}° de margem de fase.", en: "The loop crosses 0 dB at {fc}, with a phase margin of {pm}°." },
  "proj.x_varias": { pt: "O ganho passa por 0 dB em {quantos} frequências: a margem mostrada é a menor delas.", en: "The gain goes through 0 dB at {quantos} frequencies: the margin shown is the smallest of them." },
  "proj.x_lento": { pt: "Depois de {t}, a saída ainda está longe da referência: faltam {pct} % do degrau. Esta malha corrige o fim do erro devagar.", en: "After {t}, the output is still far from the reference: {pct} % of the step is missing. This loop corrects the last part of the error slowly." },
  "proj.x_lento_zeros": { pt: "Os zeros do compensador foram parar em {fz}, bem abaixo do cruzamento. Baixe o cruzamento ou a margem, ou suba os polos.", en: "The zeros of the compensator ended up at {fz}, far below the crossover. Lower the crossover or the margin, or raise the poles." },
  "proj.x_pm_baixa": { pt: "É pouca margem: a saída oscila antes de parar.", en: "It is a small margin: the output oscillates before settling." },
  "proj.x_pm_media": { pt: "É uma margem curta: a saída passa da referência antes de parar.", en: "It is a short margin: the output goes past the reference before settling." },
  "proj.x_pm_boa": { pt: "É uma margem usual.", en: "It is a usual margin." },
  "proj.x_pm_alta": { pt: "É bastante margem.", en: "It is a large margin." },
  "proj.x_gm": { pt: "O ganho pode crescer {gm} vezes antes de a malha oscilar, em {fg}.", en: "The gain can grow {gm} times before the loop oscillates, at {fg}." },
  "proj.x_gm_inf": { pt: "Neste modelo, aumentar o ganho não leva à oscilação.", en: "In this model, raising the gain does not lead to oscillation." },
  "proj.x_pico": { pt: "No degrau, a saída passa {pct} % da referência.", en: "In the step, the output goes {pct} % past the reference." },
  "proj.x_sem_pico": { pt: "No degrau, a saída não passa da referência.", en: "In the step, the output does not go past the reference." },
  "proj.x_assenta": { pt: "Ela fica a menos de 2 % do valor final em {t}.", en: "It stays within 2 % of the final value after {t}." },
  "proj.x_satura": { pt: "Neste degrau, a atuação chega ao limite.", en: "In this step, the actuation reaches its limit." },
  "proj.x_fc_alta": { pt: "O cruzamento passou de um décimo da frequência do PWM ({f}): perto dela, o modelo médio perde precisão.", en: "The crossover is above a tenth of the PWM frequency ({f}): close to it, the averaged model loses accuracy." },
  "proj.x_zero": { pt: "A planta tem um zero no semiplano direito em {f}: a saída primeiro vai para o lado contrário. O cruzamento precisa ficar bem abaixo dele.", en: "The plant has a zero in the right half-plane at {f}: the output first goes the opposite way. The crossover has to stay well below it." },

  // as malhas em cascata
  "proj.uma": { pt: "Uma malha", en: "One loop" },
  "proj.t_uma": { pt: "um compensador só: o erro da saída vira a razão cíclica", en: "a single compensator: the output's error becomes the duty cycle" },
  "proj.cascata": { pt: "Cascata", en: "Cascade" },
  "proj.t_cascata": { pt: "duas malhas: a externa calcula a referência da interna (uma corrente, por exemplo), e a interna calcula a razão cíclica", en: "two loops: the outer one calculates the inner one's reference (a current, for instance), and the inner one calculates the duty cycle" },
  "proj.interna": { pt: "Interna", en: "Inner" },
  "proj.externa": { pt: "Externa", en: "Outer" },
  "proj.t_malha": { pt: "qual das duas malhas os campos e os gráficos mostram. As duas são calculadas juntas", en: "which of the two loops the fields and the charts show. Both are calculated together" },
  "proj.mede_interna": { pt: "Medida interna", en: "Inner measurement" },
  "proj.medidores": { pt: "As opções são os medidores do circuito.", en: "The options are the circuit's meters." },
  "proj.pulam": { pt: "Não servem, por pular junto com a chave: {nomes}.", en: "Not suitable, because they jump with the switch: {nomes}." },
  "proj.t_mede_interna": { pt: "o que a malha interna controla: quase sempre a corrente do indutor", en: "what the inner loop controls: almost always the inductor's current" },
  "proj.imax": { pt: "Limite da referência", en: "Reference limit" },
  "proj.imax_de": { pt: "Limite da {ref}", en: "{ref} limit" },
  "proj.t_imax": { pt: "o maior valor que a malha externa pode pedir à interna: é o que protege o circuito numa partida ou sobrecarga. Vazio: o do painel, ou duas vezes o pico deste ponto (com as plantas digitadas, sem limite)", en: "the highest value the outer loop can ask the inner one for: it protects the circuit during a start or an overload. Empty: the panel's, or twice the peak at this point (with typed plants, no limit)" },
  "proj.g_ideal": { pt: "É o que a malha externa controla: de {ref} até {y}, como se {i} obedecesse na hora. As curvas já contam o tempo que {i} leva.", en: "It is what the outer loop controls: from {ref} to {y}, as if {i} obeyed at once. The curves already count the time {i} takes." },
  "proj.falta_externa": { pt: "A malha externa ainda não fecha: {motivo}", en: "The outer loop does not close yet: {motivo}" },
  "proj.ml_titulo": { pt: "Como as duas malhas se ligam", en: "How the two loops connect" },
  "proj.ml_titulo_1": { pt: "Como a malha se fecha", en: "How the loop closes" },
  "proj.ml_externa": { pt: "Malha 1, externa", en: "Loop 1, outer" },
  "proj.ml_interna": { pt: "Malha 2, interna", en: "Loop 2, inner" },
  "proj.t_ml_malha": { pt: "ver e ajustar esta malha", en: "see and tune this loop" },
  "proj.t_ml_tipo": { pt: "o tipo deste controlador", en: "the type of this controller" },
  "proj.ml_controle": { pt: "Controle de {x}", en: "{x} control" },
  "proj.ml_circuito": { pt: "Circuito: {de} → {ate}", en: "Circuit: {de} → {ate}" },
  "proj.ml_planta": { pt: "Planta: {de} → {ate}", en: "Plant: {de} → {ate}" },
  "proj.ml_ref": { pt: "o que você quer", en: "what you want" },
  "proj.ml_iref": { pt: "o pedido da externa", en: "the outer loop's request" },
  "proj.ml_iref_lim": { pt: "pedido, de {de} a {ate}", en: "request, {de} to {ate}" },
  "proj.ml_d": { pt: "razão cíclica", en: "duty cycle" },
  "proj.ml_v": { pt: "tensão pedida", en: "voltage asked" },
  "proj.ml_u": { pt: "atuação", en: "actuation" },
  "proj.ml_i": { pt: "medida interna", en: "inner measurement" },
  "proj.ml_y": { pt: "saída medida", en: "measured output" },
  "proj.ml_eq_i": { pt: "Malha 2, fechada:", en: "Loop 2, closed:" },
  "proj.ml_eq_v": { pt: "Malha 1, com a 2 dentro:", en: "Loop 1, with loop 2 inside:" },
  "proj.ml_nota": { pt: "A interna é {n} vezes mais rápida. Quando a externa pede {ref}, {i} chega lá antes de {y} mudar muito. Por isso cada malha se projeta por vez: primeiro a interna, depois a externa, já com a interna fechada dentro dela.", en: "The inner loop is {n} times faster. When the outer one asks for {ref}, {i} gets there before {y} changes much. That is why each loop is designed in turn: first the inner one, then the outer one, with the inner one already closed inside it." },
  "proj.ml_nota_perto": { pt: "A interna é só {n} vezes mais rápida: a externa pede {ref}, e {i} ainda não chegou lá quando {y} já mudou. O usual é 5 vezes: suba o cruzamento da interna ou baixe o da externa.", en: "The inner loop is only {n} times faster: the outer one asks for {ref}, and {i} is not there yet when {y} has already changed. The usual is 5 times: raise the crossover of the inner loop or lower that of the outer one." },
  "proj.ml_nota_inst": { pt: "Uma das malhas está instável. Comece pela interna: a externa só funciona com ela estável.", en: "One of the loops is unstable. Start with the inner one: the outer one only works when it is stable." },
  "proj.ml_nota_1": { pt: "O controle compara {ref} com {y} medido e muda {u} até a diferença sumir.", en: "The control compares {ref} with the measured {y} and changes {u} until the difference is gone." },
  "proj.t_tres": { pt: "cruzamento · margem de fase · margem de ganho", en: "crossover · phase margin · gain margin" },
  "proj.x_interna": { pt: "Dentro dela, a malha de {nome} cruza em {fc}, com {pm}° de margem: {n} vezes mais rápida.", en: "Inside it, the loop of {nome} crosses at {fc}, with a margin of {pm}°: {n} times faster." },
  "proj.x_externa": { pt: "A malha externa, de {nome}, cruza em {fc}, com {pm}° de margem: {n} vezes mais lenta.", en: "The outer loop, of {nome}, crosses at {fc}, with a margin of {pm}°: {n} times slower." },
  "proj.x_perto": { pt: "As duas malhas estão próximas. O usual é a externa cruzar umas 5 vezes abaixo da interna.", en: "The two loops are close to each other. The outer one usually crosses about 5 times below the inner one." },
  "proj.x_satura_ref": { pt: "Neste degrau, a {ref} chega ao limite.", en: "In this step, {ref} reaches its limit." },
  "proj.x_fora": { pt: "Neste ponto de operação, {nome} vale {i0}, e o limite da {ref} não deixa chegar lá. Mude o limite.", en: "At this operating point, {nome} is {i0}, and the limit of {ref} does not let it get there. Change the limit." },
  "proj.cria_texto_2": { pt: "O MaiSim escreve as duas malhas em Python e em C: a cada amostra o código lê {saida} e {interna}; a externa calcula a {l}_ref, e a interna, a razão cíclica.", en: "MaiSim writes the two loops in Python and in C: at every sample the code reads {saida} and {interna}; the outer loop calculates {l}_ref, and the inner one, the duty cycle." },
  "proj.cria_troca_2": { pt: "O código de controle deste circuito vai ser trocado por um novo, com as duas malhas, em Python e em C: a cada amostra ele lê {saida} e {interna}; a externa calcula a {l}_ref, e a interna, a razão cíclica. Os ganhos do código de agora saem do painel; os outros parâmetros ficam.", en: "The control code of this circuit will be replaced by a new one, with the two loops, in Python and in C: at every sample it reads {saida} and {interna}; the outer loop calculates {l}_ref, and the inner one, the duty cycle. The gains of the present code leave the panel; the other parameters stay." },

  // o controle criado (controle.py e controle.c)
  "proj.cod_py": { pt: `# Malha de {saida} com o módulo compensador, criada pela tela de projeto do MaiSim.
#   C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)): ki, fz1, fz2, fp1 e fp2 estão no painel, em Hz
#   (0: sem aquele zero ou polo); cruzamento em {fc} com {pm}° de margem de fase, já com a amostragem e o atraso.
# O PWM é o do módulo pwm: a frequência sai do f_clk e do TBPRD do painel, e o Ts sai deles.
# A cada amostra: lê {saida}, o compensador calcula a razão cíclica d, e o CMPA = d·TBPRD vale na amostra seguinte.
import compensador
import pwm


def iniciar(p, e):
    e["pwm"] = pwm.iniciar_registradores(p)
    # o integrador começa em d0, a razão cíclica do regime
    e["comp"] = compensador.iniciar(p["ki"], p["fz1"], p["fz2"], p["fp1"], p["fp2"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    d = compensador.passo(e["comp"], p["{ref}"] - m["{saida}"])
    a, b = pwm.pulsos(e["pwm"], t, d * p["TBPRD"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    return {"{atu}": a}
`, en: `# Loop of {saida} with the compensador module, created by MaiSim's design screen.
#   C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)): ki, fz1, fz2, fp1 and fp2 are in the panel, in Hz
#   (0: without that zero or pole); crossover at {fc} with a phase margin of {pm}°, with the sampling and the delay included.
# The PWM is the pwm module's: its frequency comes from the panel's f_clk and TBPRD, and Ts comes from them.
# At every sample: it reads {saida}, the compensator calculates the duty cycle d, and CMPA = d·TBPRD holds in the next one.
import compensador
import pwm


def iniciar(p, e):
    e["pwm"] = pwm.iniciar_registradores(p)
    # the integrator starts at d0, the steady-state duty cycle
    e["comp"] = compensador.iniciar(p["ki"], p["fz1"], p["fz2"], p["fp1"], p["fp2"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    d = compensador.passo(e["comp"], p["{ref}"] - m["{saida}"])
    a, b = pwm.pulsos(e["pwm"], t, d * p["TBPRD"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    return {"{atu}": a}
` },
  "proj.cod_c": { pt: `/* Malha de {saida} com o módulo compensador: o mesmo do controle.py, em C (o que vai para o alvo).
   Os parâmetros (ki e as frequências dos zeros e polos, em Hz) estão no painel; o PWM e o Ts saem do f_clk e do TBPRD.
   A cada amostra: lê {saida}, calcula a razão cíclica d e escreve CMPA = d·TBPRD, que vale na amostra seguinte. */
#include "maisim_controle.h"
#include "compensador.h"
#include "pwm.h"

typedef struct {
    CompensadorEstado comp;
    PwmRegistradores pwm;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    pwm_iniciar_registradores(&e->pwm, p);
    /* o integrador começa em d0, a razão cíclica do regime */
    compensador_iniciar(&e->comp, p[P_ki], p[P_fz1], p[P_fz2], p[P_fp1], p[P_fp2], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real d = compensador_passo(&e->comp, p[P_{ref}] - m[M_{saida_c}]);
    (void)u;
    pwm_pulsos(&e->pwm, t, d * p[P_TBPRD], U_{atu_c}, -1);
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
}
`, en: `/* Loop of {saida} with the compensador module: the same as controle.py, in C (what goes to the target).
   The parameters (ki and the frequencies of the zeros and poles, in Hz) are in the panel; the PWM and Ts come from f_clk and TBPRD.
   At every sample: it reads {saida}, calculates the duty cycle d and writes CMPA = d·TBPRD, which holds in the next one. */
#include "maisim_controle.h"
#include "compensador.h"
#include "pwm.h"

typedef struct {
    CompensadorEstado comp;
    PwmRegistradores pwm;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    pwm_iniciar_registradores(&e->pwm, p);
    /* the integrator starts at d0, the steady-state duty cycle */
    compensador_iniciar(&e->comp, p[P_ki], p[P_fz1], p[P_fz2], p[P_fp1], p[P_fp2], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real d = compensador_passo(&e->comp, p[P_{ref}] - m[M_{saida_c}]);
    (void)u;
    pwm_pulsos(&e->pwm, t, d * p[P_TBPRD], U_{atu_c}, -1);
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
}
` },
  "proj.cod_py_d": { pt: `# Malha de {saida} com o módulo compensador, criada pela tela de projeto do MaiSim.
#   C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)): ki, fz1, fz2, fp1 e fp2 estão no painel, em Hz
#   (0: sem aquele zero ou polo); cruzamento em {fc} com {pm}° de margem de fase, já com a amostragem e o atraso.
# O PWM é o do circuito: {atu} é comparado com a portadora, e o Ts é o período dela.
# A cada amostra: lê {saida}, o compensador calcula a razão cíclica d, e ela vale na amostra seguinte (como num DSP).
import compensador


def iniciar(p, e):
    # o integrador começa em d0, a razão cíclica do regime
    e["comp"] = compensador.iniciar(p["ki"], p["fz1"], p["fz2"], p["fp1"], p["fp2"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    d = compensador.passo(e["comp"], p["{ref}"] - m["{saida}"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    return {"{atu}": {conta}}
`, en: `# Loop of {saida} with the compensador module, created by MaiSim's design screen.
#   C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)): ki, fz1, fz2, fp1 and fp2 are in the panel, in Hz
#   (0: without that zero or pole); crossover at {fc} with a phase margin of {pm}°, with the sampling and the delay included.
# The PWM is the circuit's: {atu} is compared with the carrier, and Ts is its period.
# At every sample: it reads {saida}, the compensator calculates the duty cycle d, and it holds in the next sample (as in a DSP).
import compensador


def iniciar(p, e):
    # the integrator starts at d0, the steady-state duty cycle
    e["comp"] = compensador.iniciar(p["ki"], p["fz1"], p["fz2"], p["fp1"], p["fp2"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    d = compensador.passo(e["comp"], p["{ref}"] - m["{saida}"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    return {"{atu}": {conta}}
` },
  "proj.cod_c_d": { pt: `/* Malha de {saida} com o módulo compensador: o mesmo do controle.py, em C (o que vai para o alvo).
   Os parâmetros (ki e as frequências dos zeros e polos, em Hz) estão no painel. O PWM é o do circuito: {atu} é comparado com a portadora.
   A cada amostra: lê {saida} e calcula a razão cíclica d, que vale na amostra seguinte. */
#include "maisim_controle.h"
#include "compensador.h"

typedef struct {
    CompensadorEstado comp;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    /* o integrador começa em d0, a razão cíclica do regime */
    compensador_iniciar(&e->comp, p[P_ki], p[P_fz1], p[P_fz2], p[P_fp1], p[P_fp2], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real d = compensador_passo(&e->comp, p[P_{ref}] - m[M_{saida_c}]);
    (void)t;
    u[U_{atu_c}] = {conta};
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
}
`, en: `/* Loop of {saida} with the compensador module: the same as controle.py, in C (what goes to the target).
   The parameters (ki and the frequencies of the zeros and poles, in Hz) are in the panel. The PWM is the circuit's: {atu} is compared with the carrier.
   At every sample: it reads {saida} and calculates the duty cycle d, which holds in the next sample. */
#include "maisim_controle.h"
#include "compensador.h"

typedef struct {
    CompensadorEstado comp;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    /* the integrator starts at d0, the steady-state duty cycle */
    compensador_iniciar(&e->comp, p[P_ki], p[P_fz1], p[P_fz2], p[P_fp1], p[P_fp2], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real d = compensador_passo(&e->comp, p[P_{ref}] - m[M_{saida_c}]);
    (void)t;
    u[U_{atu_c}] = {conta};
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
}
` },
  "proj.cod_py_2": { pt: `# Malhas em cascata, criadas pela tela de projeto do MaiSim, com o módulo compensador (um para cada malha).
#   externa: o erro de {saida} vira a referência {l}_ref, entre {l}_min e {l}_max; cruza em {fcv} com {pmv}° de margem de fase
#   interna: o erro de {interna} vira a razão cíclica d; cruza em {fci} com {pmi}°, já com a amostragem e o atraso
# Os ganhos estão no painel: os da externa terminam em {se}, e os da interna, em {si}. As frequências são em Hz (0: sem aquele zero ou polo).
# O PWM é o do módulo pwm: a frequência sai do f_clk e do TBPRD do painel, e o Ts sai deles.
# A cada amostra: a externa, a interna, e o CMPA = d·TBPRD, que vale na amostra seguinte.
import compensador
import pwm


def iniciar(p, e):
    e["pwm"] = pwm.iniciar_registradores(p)
    # os integradores começam no regime: a externa em {l}0, a interna em d0
    e["externa"] = compensador.iniciar(p["ki{se}"], p["fz1{se}"], p["fz2{se}"], p["fp1{se}"], p["fp2{se}"], p["Ts"],
                                       p["{l}_min"], p["{l}_max"], p["{l}0"])
    e["interna"] = compensador.iniciar(p["ki{si}"], p["fz1{si}"], p["fz2{si}"], p["fp1{si}"], p["fp2{si}"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    {l}_ref = compensador.passo(e["externa"], p["{ref}"] - m["{saida}"])
    d = compensador.passo(e["interna"], {l}_ref - m["{interna}"])
    a, b = pwm.pulsos(e["pwm"], t, d * p["TBPRD"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    scope("{l}_ref", {l}_ref)
    return {"{atu}": a}
`, en: `# Loops in cascade, created by MaiSim's design screen, with the compensador module (one for each loop).
#   outer: the error of {saida} becomes the reference {l}_ref, between {l}_min and {l}_max; it crosses at {fcv} with a {pmv}° phase margin
#   inner: the error of {interna} becomes the duty cycle d; it crosses at {fci} with {pmi}°, with the sampling and the delay included
# The gains are in the panel: the outer ones end in {se}, and the inner ones, in {si}. The frequencies are in Hz (0: without that zero or pole).
# The PWM is the pwm module's: its frequency comes from the panel's f_clk and TBPRD, and Ts comes from them.
# At every sample: the outer loop, the inner loop, and CMPA = d·TBPRD, which holds in the next one.
import compensador
import pwm


def iniciar(p, e):
    e["pwm"] = pwm.iniciar_registradores(p)
    # the integrators start at the steady state: the outer one at {l}0, the inner one at d0
    e["externa"] = compensador.iniciar(p["ki{se}"], p["fz1{se}"], p["fz2{se}"], p["fp1{se}"], p["fp2{se}"], p["Ts"],
                                       p["{l}_min"], p["{l}_max"], p["{l}0"])
    e["interna"] = compensador.iniciar(p["ki{si}"], p["fz1{si}"], p["fz2{si}"], p["fp1{si}"], p["fp2{si}"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    {l}_ref = compensador.passo(e["externa"], p["{ref}"] - m["{saida}"])
    d = compensador.passo(e["interna"], {l}_ref - m["{interna}"])
    a, b = pwm.pulsos(e["pwm"], t, d * p["TBPRD"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    scope("{l}_ref", {l}_ref)
    return {"{atu}": a}
` },
  "proj.cod_c_2": { pt: `/* Malhas em cascata com o módulo compensador: as mesmas do controle.py, em C (o que vai para o alvo).
     externa: o erro de {saida} vira a referência {l}_ref, entre {l}_min e {l}_max
     interna: o erro de {interna} vira a razão cíclica d
   Os ganhos estão no painel: os da externa terminam em {se}, e os da interna, em {si} (as frequências, em Hz).
   O PWM e o Ts saem do f_clk e do TBPRD. O CMPA = d·TBPRD escrito numa amostra vale na seguinte. */
#include "maisim_controle.h"
#include "compensador.h"
#include "pwm.h"

typedef struct {
    CompensadorEstado externa, interna;
    PwmRegistradores pwm;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    pwm_iniciar_registradores(&e->pwm, p);
    /* os integradores começam no regime: a externa em {l}0, a interna em d0 */
    compensador_iniciar(&e->externa, p[P_ki{se}], p[P_fz1{se}], p[P_fz2{se}], p[P_fp1{se}], p[P_fp2{se}], p[P_Ts],
                        p[P_{l}_min], p[P_{l}_max], p[P_{l}0]);
    compensador_iniciar(&e->interna, p[P_ki{si}], p[P_fz1{si}], p[P_fz2{si}], p[P_fp1{si}], p[P_fp2{si}], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real {l}_ref = compensador_passo(&e->externa, p[P_{ref}] - m[M_{saida_c}]);
    maisim_real d = compensador_passo(&e->interna, {l}_ref - m[M_{interna_c}]);
    (void)u;
    pwm_pulsos(&e->pwm, t, d * p[P_TBPRD], U_{atu_c}, -1);
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
    maisim_scope("{l}_ref", {l}_ref);
}
`, en: `/* Loops in cascade with the compensador module: the same as controle.py, in C (what goes to the target).
     outer: the error of {saida} becomes the reference {l}_ref, between {l}_min and {l}_max
     inner: the error of {interna} becomes the duty cycle d
   The gains are in the panel: the outer ones end in {se}, and the inner ones, in {si} (the frequencies, in Hz).
   The PWM and Ts come from f_clk and TBPRD. The CMPA = d·TBPRD written in one sample holds in the next. */
#include "maisim_controle.h"
#include "compensador.h"
#include "pwm.h"

typedef struct {
    CompensadorEstado externa, interna;
    PwmRegistradores pwm;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    pwm_iniciar_registradores(&e->pwm, p);
    /* the integrators start at the steady state: the outer one at {l}0, the inner one at d0 */
    compensador_iniciar(&e->externa, p[P_ki{se}], p[P_fz1{se}], p[P_fz2{se}], p[P_fp1{se}], p[P_fp2{se}], p[P_Ts],
                        p[P_{l}_min], p[P_{l}_max], p[P_{l}0]);
    compensador_iniciar(&e->interna, p[P_ki{si}], p[P_fz1{si}], p[P_fz2{si}], p[P_fp1{si}], p[P_fp2{si}], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real {l}_ref = compensador_passo(&e->externa, p[P_{ref}] - m[M_{saida_c}]);
    maisim_real d = compensador_passo(&e->interna, {l}_ref - m[M_{interna_c}]);
    (void)u;
    pwm_pulsos(&e->pwm, t, d * p[P_TBPRD], U_{atu_c}, -1);
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
    maisim_scope("{l}_ref", {l}_ref);
}
` },
  "proj.cod_py_2d": { pt: `# Malhas em cascata, criadas pela tela de projeto do MaiSim, com o módulo compensador (um para cada malha).
#   externa: o erro de {saida} vira a referência {l}_ref, entre {l}_min e {l}_max; cruza em {fcv} com {pmv}° de margem de fase
#   interna: o erro de {interna} vira a razão cíclica d; cruza em {fci} com {pmi}°, já com a amostragem e o atraso
# Os ganhos estão no painel: os da externa terminam em {se}, e os da interna, em {si}. As frequências são em Hz (0: sem aquele zero ou polo).
# O PWM é o do circuito: {atu} é comparado com a portadora, e o Ts é o período dela.
# A cada amostra: a externa, a interna, e a razão cíclica d, que vale na amostra seguinte (como num DSP).
import compensador


def iniciar(p, e):
    # os integradores começam no regime: a externa em {l}0, a interna em d0
    e["externa"] = compensador.iniciar(p["ki{se}"], p["fz1{se}"], p["fz2{se}"], p["fp1{se}"], p["fp2{se}"], p["Ts"],
                                       p["{l}_min"], p["{l}_max"], p["{l}0"])
    e["interna"] = compensador.iniciar(p["ki{si}"], p["fz1{si}"], p["fz2{si}"], p["fp1{si}"], p["fp2{si}"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    {l}_ref = compensador.passo(e["externa"], p["{ref}"] - m["{saida}"])
    d = compensador.passo(e["interna"], {l}_ref - m["{interna}"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    scope("{l}_ref", {l}_ref)
    return {"{atu}": {conta}}
`, en: `# Loops in cascade, created by MaiSim's design screen, with the compensador module (one for each loop).
#   outer: the error of {saida} becomes the reference {l}_ref, between {l}_min and {l}_max; it crosses at {fcv} with a {pmv}° phase margin
#   inner: the error of {interna} becomes the duty cycle d; it crosses at {fci} with {pmi}°, with the sampling and the delay included
# The gains are in the panel: the outer ones end in {se}, and the inner ones, in {si}. The frequencies are in Hz (0: without that zero or pole).
# The PWM is the circuit's: {atu} is compared with the carrier, and Ts is its period.
# At every sample: the outer loop, the inner loop, and the duty cycle d, which holds in the next sample (as in a DSP).
import compensador


def iniciar(p, e):
    # the integrators start at the steady state: the outer one at {l}0, the inner one at d0
    e["externa"] = compensador.iniciar(p["ki{se}"], p["fz1{se}"], p["fz2{se}"], p["fp1{se}"], p["fp2{se}"], p["Ts"],
                                       p["{l}_min"], p["{l}_max"], p["{l}0"])
    e["interna"] = compensador.iniciar(p["ki{si}"], p["fz1{si}"], p["fz2{si}"], p["fp1{si}"], p["fp2{si}"], p["Ts"], 0.0, p["dmax"], p["d0"])


def passo(t, m, p, e):
    {l}_ref = compensador.passo(e["externa"], p["{ref}"] - m["{saida}"])
    d = compensador.passo(e["interna"], {l}_ref - m["{interna}"])
    scope("d", d)
    scope("{ref}", p["{ref}"])
    scope("{l}_ref", {l}_ref)
    return {"{atu}": {conta}}
` },
  "proj.cod_c_2d": { pt: `/* Malhas em cascata com o módulo compensador: as mesmas do controle.py, em C (o que vai para o alvo).
     externa: o erro de {saida} vira a referência {l}_ref, entre {l}_min e {l}_max
     interna: o erro de {interna} vira a razão cíclica d
   Os ganhos estão no painel: os da externa terminam em {se}, e os da interna, em {si} (as frequências, em Hz).
   O PWM é o do circuito: {atu} é comparado com a portadora. O d de uma amostra vale na seguinte. */
#include "maisim_controle.h"
#include "compensador.h"

typedef struct {
    CompensadorEstado externa, interna;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    /* os integradores começam no regime: a externa em {l}0, a interna em d0 */
    compensador_iniciar(&e->externa, p[P_ki{se}], p[P_fz1{se}], p[P_fz2{se}], p[P_fp1{se}], p[P_fp2{se}], p[P_Ts],
                        p[P_{l}_min], p[P_{l}_max], p[P_{l}0]);
    compensador_iniciar(&e->interna, p[P_ki{si}], p[P_fz1{si}], p[P_fz2{si}], p[P_fp1{si}], p[P_fp2{si}], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real {l}_ref = compensador_passo(&e->externa, p[P_{ref}] - m[M_{saida_c}]);
    maisim_real d = compensador_passo(&e->interna, {l}_ref - m[M_{interna_c}]);
    (void)t;
    u[U_{atu_c}] = {conta};
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
    maisim_scope("{l}_ref", {l}_ref);
}
`, en: `/* Loops in cascade with the compensador module: the same as controle.py, in C (what goes to the target).
     outer: the error of {saida} becomes the reference {l}_ref, between {l}_min and {l}_max
     inner: the error of {interna} becomes the duty cycle d
   The gains are in the panel: the outer ones end in {se}, and the inner ones, in {si} (the frequencies, in Hz).
   The PWM is the circuit's: {atu} is compared with the carrier. The d of one sample holds in the next. */
#include "maisim_controle.h"
#include "compensador.h"

typedef struct {
    CompensadorEstado externa, interna;
} Estado;

size_t maisim_tamanho_estado(void) { return sizeof(Estado); }

void maisim_iniciar(const maisim_real p[MAISIM_N_P], void *estado) {
    Estado *e = (Estado *)estado;
    /* the integrators start at the steady state: the outer one at {l}0, the inner one at d0 */
    compensador_iniciar(&e->externa, p[P_ki{se}], p[P_fz1{se}], p[P_fz2{se}], p[P_fp1{se}], p[P_fp2{se}], p[P_Ts],
                        p[P_{l}_min], p[P_{l}_max], p[P_{l}0]);
    compensador_iniciar(&e->interna, p[P_ki{si}], p[P_fz1{si}], p[P_fz2{si}], p[P_fp1{si}], p[P_fp2{si}], p[P_Ts], 0.0, p[P_dmax], p[P_d0]);
}

void maisim_passo(maisim_real t, const maisim_real m[MAISIM_N_M], const maisim_real p[MAISIM_N_P], void *estado,
                  maisim_real u[MAISIM_N_U]) {
    Estado *e = (Estado *)estado;
    maisim_real {l}_ref = compensador_passo(&e->externa, p[P_{ref}] - m[M_{saida_c}]);
    maisim_real d = compensador_passo(&e->interna, {l}_ref - m[M_{interna_c}]);
    (void)t;
    u[U_{atu_c}] = {conta};
    maisim_scope("d", d);
    maisim_scope("{ref}", p[P_{ref}]);
    maisim_scope("{l}_ref", {l}_ref);
}
` },
});
