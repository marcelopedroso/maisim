# Guia do script do MaiSim

## O que é
Um programa Python comum. O MaiSim roda o script num processo à parte, na pasta dele, com prazo (padrão 120 s), e mostra
o que ele imprime (print) e os erros. Não há circuito nem passo de simulação imposto: o script decide o tempo, o passo e
as contas (laço passo a passo ou numpy vetorizado).

## Mandar para o Scope
```python
import numpy as np
import maisim

t = np.arange(0, 0.05, 1e-6)                    # o tempo em segundos, crescente
v = 311 * np.sin(2 * np.pi * 60 * t)
i = 10 * np.sin(2 * np.pi * 60 * t - 0.5)
maisim.scope("nome_da_rodada", t, {"v_saida": v, "i_carga": i},
             panels=[["v_saida"], ["i_carga"]])
```
- Cada chamada grava uma rodada no Scope (a pessoa clica em "Ver no Scope"). Pode chamar mais de uma vez (casos
  diferentes, para comparar).
- `t`: um vetor com pelo menos 2 amostras, estritamente crescente. Cada sinal: um vetor do tamanho de `t`.
- Nomes de sinais: letras, números e `_` (outros caracteres viram `_`); `t` e `meta` são reservados.
- `panels` (ou `paineis`): a lista de painéis, cada um com os sinais que aparecem juntos. Fica como o layout padrão do
  Scope para este script.

## Pronto para as Figuras (artigo)
O módulo Figuras do MaiSim faz a figura de artigo a partir da rodada. Para ela sair boa sem retrabalho:
- Nomes com a grandeza na frente, que viram rótulo com subscrito: `v_o`, `i_L`, `v_ref`, `P_out`, `theta` (vira θ). O
  Figuras sugere a unidade pelo nome: `v…` V, `i…` A, `P…` W, `T…`/`Tj…` °C, `theta` rad.
- Um painel por grandeza (tensões juntas, correntes juntas); no máximo 3 ou 4 sinais por painel.
- Grave só a janela que interessa (o regime, o transitório) e um passo que não deixe o arquivo enorme: para figura,
  algumas dezenas de milhares de pontos bastam (sub-amostre o resultado, não a simulação).
- Sinais em unidades do SI (o Figuras escolhe ms, µs… no eixo do tempo).

## Projeto de controle: da planta aos ganhos
O módulo `maisim_control` calcula o compensador e mostra a malha que de fato roda, com a amostragem e o atraso:
```python
import maisim_control as mc

Ts = 10e-6                                      # o período de amostragem, em segundos
parts = [("V", "U.1", "vin", "0", 48), ("S", "S.1", "vin", "sw", 10e-3), ("D", "D.1", "0", "sw", 10e-3, 0.6),
         ("L", "L.1", "sw", "o", 1e-3), ("C", "C.1", "o", "0", 100e-6), ("R", "R.1", "o", "0", 10)]
plant = mc.circuit(parts, driven="S.1", output="o", target=24, fs=1 / Ts)
comp = mc.design(plant, "type3", fc=2.5e3, pm=55, Ts=Ts, fp=30e3)
loop = mc.Loop(plant, comp, Ts)
print(comp.parameters(), loop.margins())
mc.plot(loop, "loop.png", step=0.2)
```
- A planta vem de `mc.circuit` (a lista de componentes: o modelo médio, em condução contínua, no ponto de operação; os
  diodos que conduzem são achados sozinhos) ou de `mc.tf("48", "1 + 1e-4 s + 1e-7 s^2")` (digitada, como no bloco TF).
- `mc.design(plant, tipo, fc, pm, Ts)` devolve o compensador do cruzamento `fc` (Hz) e da margem `pm` (graus): `"pi"`,
  `"type2"`, `"type3"` ou `"pid"`. `fp` fixa os polos; quanto mais altos, maior o `ki` e mais rápida a volta depois de
  um degrau de carga, e mais o ruído da medida é amplificado. `mc.suggest(plant, Ts, pm=60)` compara os tipos.
- `comp.parameters()` são os parâmetros do painel (`ki`, `fz1`, `fz2`, `fp1`, `fp2`, em Hz) do módulo `compensador` da
  biblioteca de controle, em Python e em C: não há coeficiente a converter.
- O caminho contrário, dos ganhos à margem: `mc.Loop(plant, mc.Compensator(ki, fz1, fz2, fp1, fp2), Ts).margins()`; um
  PID vira esse bloco com `mc.from_pid(kp, ki, kd, ff)`.
- `loop.margins()`, `loop.root_locus()`, `loop.poles()`, `loop.step(...)` e `mc.plot(...)` (Bode, lugar das raízes e
  degrau numa figura). Sem `Ts`, a malha é analógica, em s.
- Duas malhas em cascata: `mc.cascade(corrente, plant_v)` devolve a planta que a malha externa vê, com a interna fechada como ela
  roda. `plant_i` e `plant_v` vêm de `mc.circuit` com os mesmos componentes e a mesma razão cíclica (`duty=`), e
  `corrente = mc.Loop(plant_i, mc.design(plant_i, "pi", 5e3, 60, Ts), Ts)`; a externa é projetada como qualquer outra. `loop.step_inside(...)`
  dá o degrau com a referência da interna, a medida dela e a razão cíclica, cada uma com os seus limites. Com plantas digitadas,
  `mc.cascade(corrente, after=mc.tf("1", "5e-3 s"))`: a segunda vai da medida interna até a saída (num motor, da corrente à velocidade).
- O modelo médio vale até cerca de um décimo da frequência de chaveamento e só em condução contínua: com `fs`, a
  descontínua é recusada. Confira o resultado com o circuito chaveado.
- Exemplo: `control/buck_compensator_design`, e o mesmo projeto no circuito `exemplo_buck_compensador`.

## Projeto em pastas
- O script roda na pasta dele; os outros .py da mesma pasta importam-se normalmente (`from calc import f`).
- Uma subpasta vira pacote: `from libs import modulacao`, `from libs.carga import CargaRL`.
- Uma pasta `libs/` na raiz dos scripts da pessoa serve a todos os scripts.

## Boas práticas
- Parâmetros no começo, com a unidade no comentário.
- Imprima um resumo curto no fim (valores de regime, erros, o que conferir no Scope).
- Sem janelas: matplotlib roda sem tela (Agg); para ver, use o Scope (ou salve uma imagem, se a pessoa pedir).
- Sem rede, sem instalar pacotes, sem ler ou escrever fora da pasta do script.
- Resultados do MATLAB ou do Simulink: `d = maisim.load_mat("resultados.mat")` lê um `.mat` (v5 ou v7) que está na pasta
  do script e devolve as variáveis num dicionário: um vetor vira um array do numpy, um struct vira um dicionário
  (`d["D"]["caso1"]["Vdc"]`). Um arquivo salvo com `-v7.3` não é lido: no MATLAB, salvar de novo com `-v7`.
- Bibliotecas: numpy e matplotlib sempre estão lá (o MaiSim instalado leva as duas); scipy, sympy e python-control não.
  Uma função de transferência vira equações de estado integradas com numpy (RK4 com passo bem menor que a menor
  constante de tempo); um controlador discreto, a equação de diferenças dele no laço.
