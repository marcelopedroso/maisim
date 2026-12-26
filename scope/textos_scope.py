"""Os textos do servidor do scope, em português e inglês, lado a lado (o MaiSim bilíngue, 24/10/2026). Usados por
lingua.tr("chave", **params) no idioma do pedido. Não se chama textos.py: o simu/servidor.py põe o scope/ no sys.path (o
publica.py) e o textos do simu é outro. Ver config/lingua.py e CONTRIBUTING.md."""
import lingua

T = {
    # as respostas de erro das rotas
    "scope_srv.nao_achei": {"pt": "não achei", "en": "not found"},
    "scope_srv.arquivo_invalido": {"pt": "arquivo inválido", "en": "invalid file"},
    "scope_srv.rota_desconhecida": {"pt": "rota desconhecida", "en": "unknown route"},
    "scope_srv.sem_inicio": {"pt": "a rodada ao vivo não começou aqui (falta o início)", "en": "the live run did not start here (the start is missing)"},
    "scope_srv.outra_rodada": {"pt": "outra rodada passou a publicar ao vivo depois desta", "en": "another run started publishing live after this one"},
    "scope_srv.so_maisim": {"pt": "só a página do MaiSim, nesta máquina, pode fazer isso", "en": "only the MaiSim page, on this machine, can do that"},
    # apagar gravações: por que uma ficou (o "por" de cada recusada; o "codigo" ao lado não muda com o idioma)
    "scope_srv.nao_gravacao": {"pt": "não é uma gravação do scope", "en": "not a scope recording"},
    "scope_srv.rodando": {"pt": "está rodando", "en": "running"},
    "scope_srv.guardada": {"pt": "guardada", "en": "kept"},
    # o gatilho (GET gatilho): o pedido com um campo fora do lugar, a fonte que a rodada não tem, a rodada que já mudou
    "scope_srv.gatilho_campo": {"pt": "gatilho: o campo {campo} está fora do esperado", "en": "trigger: the {campo} field is out of range"},
    "scope_srv.gatilho_sem_fonte": {"pt": "gatilho: a rodada não tem o sinal {fonte}", "en": "trigger: the run has no signal {fonte}"},
    "scope_srv.gatilho_sem_captura": {"pt": "gatilho: esta captura já não está guardada", "en": "trigger: this capture is no longer kept"},
    "scope_srv.gatilho_outra_rodada": {"pt": "gatilho: a rodada ao vivo já é outra", "en": "trigger: the live run is another one now"},
    "scope_srv.xy_campo": {"pt": "XY: o campo {campo} está fora do esperado", "en": "XY: the {campo} field is out of range"},
    "scope_srv.xy_outra_rodada": {"pt": "XY: a rodada ao vivo já é outra", "en": "XY: the live run is another one now"},
    # o nome de uma rodada gravada na lista (planta · circuito · pasta · data e hora · intervalo)
    "scope_srv.planta_python": {"pt": "planta Python", "en": "Python plant"},
    "scope_srv.planta_script": {"pt": "MaiSim / script", "en": "MaiSim / script"},
    "scope_srv.quando": {"pt": "{dia}/{mes} {hora}:{min}", "en": "{mes}/{dia} {hora}:{min}"},
    "scope_srv.circuito_novo": {"pt": "novo (sem arquivo)", "en": "new (no file)"},
    # de onde veio uma gravação da bancada (na lista de rodadas e no Figuras: uma captura não é uma rodada completa)
    # (a janela é o último quadro em resolução cheia: numa bancada rápida, de antes do "agora" da captura — o texto diz os dois)
    "scope_srv.origem_bancada": {"pt": "Run: a última janela ({jan} em {t0})", "en": "Continuous: the last window ({jan} at {t0})"},
    "scope_srv.origem_trecho": {"pt": "trecho {n} do Run: {dur} a partir de {t0}", "en": "stretch {n} of the continuous run: {dur} from {t0}"},
    "scope_srv.origem_trecho_parado": {"pt": " (parado antes do fim)", "en": " (stopped before the end)"},
    "scope_srv.origem_captura": {"pt": "captura {n} do Run em {t} (janela de {jan} em {t0})", "en": "continuous-run capture {n} at {t} ({jan} window at {t0})"},
    # o módulo Figuras (figura.py)
    "figura.sem_matplotlib": {"pt": "as figuras para artigo usam o matplotlib, que não está instalado (na versão de programador: pip install matplotlib)",
                              "en": "the paper figures use matplotlib, which is not installed (in the developer version: pip install matplotlib)"},
    "figura.formato": {"pt": "formato desconhecido: {formato}", "en": "unknown format: {formato}"},
    "figura.sem_sinais": {"pt": "escolha pelo menos um sinal num painel", "en": "choose at least one signal in a panel"},
    "figura.janela": {"pt": "a janela de tempo está vazia (o fim tem de vir depois do começo)", "en": "the time window is empty (the end must come after the start)"},
    "figura.sem_tempo": {"pt": "a gravação não tem o tempo (t)", "en": "the recording has no time (t)"},
    "figura.eixo.tempo": {"pt": "Tempo", "en": "Time"},
    "figura.eixo.tempo_desde": {"pt": "Tempo desde t = {t}", "en": "Time since t = {t}"},
    "figura.eixo.tensao": {"pt": "Tensão", "en": "Voltage"},
    "figura.eixo.corrente": {"pt": "Corrente", "en": "Current"},
    "figura.eixo.potencia": {"pt": "Potência", "en": "Power"},
    "figura.eixo.temperatura": {"pt": "Temperatura", "en": "Temperature"},
    "figura.eixo.velocidade": {"pt": "Velocidade", "en": "Speed"},
    "figura.eixo.angulo": {"pt": "Ângulo", "en": "Angle"},
    "figura.eixo.vel_angular": {"pt": "Velocidade angular", "en": "Angular speed"},
    "figura.eixo.torque": {"pt": "Torque", "en": "Torque"},
    # o script .m do pacote MATLAB (figura_matlab.py): os comentários do começo, no idioma da figura
    "figura.m.titulo": {"pt": "{nome}: figura feita no MaiSim (maisim.org)", "en": "{nome}: figure made with MaiSim (maisim.org)"},
    "figura.m.dados": {"pt": "Os dados estão em {mat}, na mesma pasta: um struct por rodada (A, B…), com o tempo t em segundos e um campo por sinal.",
                       "en": "The data is in {mat}, in the same folder: one struct per run (A, B…), with the time t in seconds and one field per signal."},
    "figura.m.versao": {"pt": "Rode este script no MATLAB R2020b ou mais novo; ele salva a figura em PDF e em PNG ao lado dele.",
                        "en": "Run this script in MATLAB R2020b or newer; it saves the figure as PDF and PNG next to it."},
    "figura.m.reduzido": {"pt": "Uma curva com mais de {n} pontos na janela foi reduzida ao envelope (o mínimo e o máximo de cada trecho).",
                          "en": "A curve with more than {n} points in the window was reduced to its envelope (the minimum and the maximum of each stretch)."},
    # importar um .mat do MATLAB (importa_mat.py)
    "importa_mat.v73": {"pt": "este arquivo é do formato 7.3 do MATLAB (HDF5), que o MaiSim ainda não lê. No MATLAB, salve de novo com save('arquivo.mat', 'variaveis', '-v7')",
                        "en": "this file is in MATLAB's 7.3 format (HDF5), which MaiSim does not read yet. In MATLAB, save it again with save('file.mat', 'variables', '-v7')"},
    "importa_mat.nao_mat": {"pt": "este arquivo não é um .mat do MATLAB (formato v5 ou v7)", "en": "this file is not a MATLAB .mat file (v5 or v7 format)"},
    "importa_mat.corrompido": {"pt": "o arquivo .mat está incompleto ou estragado", "en": "the .mat file is incomplete or damaged"},
    "importa_mat.grande": {"pt": "o arquivo .mat é grande demais (o limite é 256 MB). No MATLAB, salve só os sinais de que precisa",
                           "en": "the .mat file is too large (the limit is 256 MB). In MATLAB, save only the signals you need"},
    "importa_mat.sem_tempo": {"pt": "não achei o vetor do tempo no arquivo (procurei t, time, tempo e tout): escolha qual é",
                              "en": "could not find the time vector in the file (looked for t, time, tempo and tout): choose which one it is"},
    "importa_mat.sem_sinais": {"pt": "o arquivo não tem sinais: nenhum vetor numérico com um vetor de tempo do mesmo tamanho",
                               "en": "the file has no signals: no numeric vector with a time vector of the same size"},
    "importa_mat.so_objetos": {"pt": "o arquivo só tem objetos do MATLAB (timeseries, Dataset, tabela), que o MaiSim não lê. No MATLAB, guarde o tempo e os sinais como vetores (num struct, por exemplo) e salve de novo",
                               "en": "the file only has MATLAB objects (timeseries, Dataset, table), which MaiSim does not read. In MATLAB, store the time and the signals as vectors (in a struct, for example) and save again"},
    "importa_mat.gravar": {"pt": "não deu para gravar a rodada importada", "en": "could not write the imported run"},
    "figura.so_maisim": {"pt": "só a página do MaiSim gera figuras", "en": "only the MaiSim page makes figures"},
}

lingua.registra(T)
