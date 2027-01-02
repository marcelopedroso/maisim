#!/usr/bin/env bash
# Os testes do MaiSim num comando só, na instância de teste já no ar (./sobe_teste.sh; perfil config/teste.env) — o que o
# GitHub Actions roda, e o mesmo na sua máquina:
#   ./ci.sh rapido     a verificação de cada PR (~10 min): os offline e o essencial de API e de tela
#   ./ci.sh completo   a bateria inteira (~70 min): tela, API, offline e, na instância isolada (sobe_fila.sh), o scope ao vivo
#   ./ci.sh <teste>…   só os testes dados (ex.: ./ci.sh inicio_tela amostra_t0_api)
# Um teste falha se sair com código diferente de 0, escrever uma linha FALHA (ou "· FALHA"), um Traceback, ou nenhum OK.
# Termina com código 1 se algum falhou. Registros e fotos em ~/.cache/maisim_teste/bateria/ (o resumo em resumo.txt).
# No CI (CI=true) ficam de fora os que dependem do login de verdade do Claude (SO_NA_MAQUINA).
set -u
V="$(cd "$(dirname "$0")" && pwd)"
unset $(compgen -v MAISIM_); eval "$(python3 "$V/../../config/ler_config.py" --shell teste)"
L="$MAISIM_DADOS/bateria"; mkdir -p "$L"; : > "$L/resumo.txt"
export NODE_PATH=${NODE_PATH:-$HOME/ns-test/node_modules}

OFFLINE="vigia_gatilho_offline validador_offline scope_lista_offline passos_max_offline rodada_partida_offline gecko_sem_ss_offline salvo_na_rodada_offline sil_limite_offline script_isolado_offline processos_vivo_offline arquivo_aberto_offline biblioteca_offline projeto_controle_offline projeto_tela_offline tcc_offline casos_tracado claude_offline claude_instala_offline ia_online_offline lingua_offline config_offline msd_offline contextos_corrida_offline nuvem_offline conta_offline nuvem_desktop_offline nuvem_contas_offline nuvem_compartilhados_offline atualizacao_offline atualizacao_volta_offline loja_offline cursor_offline icones_offline lancador_app_offline lancador_trava_x_offline lancador_espera_sair_offline pagina_vida_offline resumo_fasores_offline figura_offline figura_matlab_offline importa_mat_offline rt_hil_offline controle_de_fora_offline controle_gravacao_offline controle_confirmar_offline entrada_de_fora_offline escapes_offline ci_offline exemplos_fios_offline gatilho_offline scope_envio_online_offline bancada_offline bancada_captura_offline bancada_trecho_offline peca_no_fio_offline exemplos_fios_offline portas_perfil_offline"
TELA="pecas_firme_tela scope_run_firme_tela scope_gatilho_mudanca_tela scope_gatilho_rearme_tela scope_gatilho_ao_vivo_tela memoria_inicio_api scope_envio_online_tela scope_escala_run_tela memoria_tela largura_tela trafo_tela ia_lado_tela scope_menu_tela contextos_tela erro_copia_tela claude_tex_tela scope_soma_tela scope_ultima_amostra_tela scope_escala_parada_tela scope_parada_run_tela scope_recarregar_tela scope_potencia_tela scope_tema_tela scope_visoes_tela scope_xy_tela scope_digital_tela scope_cabecalho_tela salvar_svg_tela figuras_tela script_tela script_ia_tela
  diagrama_zoom_tela gravacao_circuito_tela envia_for_tela sem_esquema_tela renomear_tela sub_iguais_tela desativar_tela diagrama_tela escolha_tela mensagens_tela
  claude_controladores_tela arvore_tela tabelas_tela saida_tela giro_tela atalhos_tela claude_modulos_tela modulos_tela editor_codigo_de_novo_tela beira_tela
  scope_cursores_tela eixo_numeros_tela variaveis_tela parametros_tela selecao_tela fechar_tela abrir_recusado_tela trilho_ia_tela ia_contas_tela conta_tela servidor_fora_tela janela_na_pagina_tela nuvem_painel_tela compartilhados_tela controle_confirmar_tela scope_fora_tela scope_no_painel_tela scope_padrao_tela copia_tela tag_tela rede_tela app_tela movel_tela inicio_tela inicio_circuitos_tela codigo_tela controladores_tela dica_tela dicas_tela sub_terminais_tela
  lingua_tela sub_novo_tela claude_chat_tela escala_tela quebra_tela pontas_tela tema_tela cores_tela cabecalho_tela validador_tela ajustes_tela atualizacao_tela online_tela
  claude_tela claude_instala_tela cursor_tela pwm_tela pwm_dsp_tela controle_tela controle_c_tela controle_roda_tela projeto_controle_tela projeto_ao_sair_tela projeto_cascata_tela projeto_zoom_tela projeto_controle_movel_tela cadeado_controle_tela controladores_c_tela biblioteca_tela passo2_tela revisao_tela guia_tela offline_tela scope_notacao_tela varias_saidas_tela msd_tela conteudo_de_fora_tela fecha_pagina_tela solver_tela termica_tela paleta_tela dropdown_tela motores_tela tf_tela blocos_tela conectores_tela fio_terminal_tela peca_no_fio_tela unidades_tela scope_novo_lingua_tela ci_tela salvar_antes_tela circuito_do_servidor_tela simbolo_tiristor_tela potenciometro_tela pecas_vivas_tela vivos_tela bancada_tela bancada_artigo_tela"
API="run_firme_api fila_conexoes_api gatilho_run_api memoria_api lingua_api script_api script_ia_api lingua_ia_api claude_instala_api rodadas_api exemplos_api amostra_t0_api ia_troca_api deepseek_api cursor_api claude_renova_api contextos_api padrao_janela_api pwm_dsp_api svm_api claude_autonomo_api segue_codigo_api
  renomear_api janela_gecko_api colar_sms_api desativar_api fonte_gerador_api gerador_pulsos_api gerador_triangular_api ultima_amostra_api nomes_ocultos_api claude_controladores_api ia_circuito_api atuacoes_modulos_api biblioteca_rotulos_api modulos_api
  move_api variaveis_api ponta_migra_api controladores_api teste_controle teste_passo2 teste_revisao atraso_caminhos atraso_sub
  sub_terminais_api claude_pedido_api nao_salvo_api gravacao_circuito_api assinatura_api destino_api varias_saidas_api gecko_novo_api msd_api compartilhados_api controle_confirmar_api conta_troca_api solver_api termica_api termica_gecko_api termica_sub_api desempenho_api atualizacao_api atualizacao_git_api religa_gecko_api trafo_api fase_fontes_api ia_sinais_api figura_api pedido_recusado_api seguranca_api paleta_oculto_api motores_api blocos_controle_api gira_controle_api nome_principal_api uso_real_api controle_c_api controladores_c_api exporta_c_api biblioteca_api claude_c_api tf_api fio_junta_api peca_no_fio_api nomes_apos_rodada_api rodada_lingua_api ci_api potenciometro_api pecas_vivas_api vivos_api bancada_api bancada_artigo_api run_online_api"
ISOLADOS="fila_tema_tela scope_painel_tela comparar_tela scope_cores_tela scope_recolher_tela scope_apagar_tela scope_gatilho_tela scope_gatilho_medir_tela bancada_scope_tela bancada_scope_paineis_tela"   # na instância isolada (sobe_fila.sh): o scope ao vivo
RAPIDO="$OFFLINE eixo_numeros_tela seguranca_api compartilhados_api controle_confirmar_api conta_troca_api script_api script_ia_api script_tela trafo_api fase_fontes_api ia_sinais_api trafo_tela amostra_t0_api assinatura_api peca_no_fio_api nomes_apos_rodada_api nao_salvo_api gravacao_circuito_api controladores_api teste_controle controle_c_api controladores_c_api exporta_c_api biblioteca_api claude_c_api atraso_caminhos atraso_sub pwm_dsp_api
  biblioteca_rotulos_api ia_troca_api contextos_api largura_tela ia_lado_tela lingua_tela inicio_tela app_tela movel_tela scope_visoes_tela cabecalho_tela validador_tela
 controle_tela pwm_dsp_tela controle_c_tela controle_roda_tela cadeado_controle_tela controladores_c_tela biblioteca_tela lingua_api destino_api nomes_ocultos_api fonte_gerador_api gerador_pulsos_api gerador_triangular_api ultima_amostra_api varias_saidas_api termica_tela atualizacao_api atualizacao_tela online_tela conta_tela servidor_fora_tela janela_na_pagina_tela nuvem_painel_tela compartilhados_tela controle_confirmar_tela ci_api ci_tela"
SO_NA_MAQUINA="claude_tela"                          # o link do login de verdade do Claude (às vezes atrasa)

falhou=0
roda() {                                              # um teste: o tipo vem do nome (_tela: Playwright; o resto: Python)
  local t=$1 log="$L/$1.log" ini cod ok fa r="ok"
  if [ "${CI:-}" = true ] && [[ " $SO_NA_MAQUINA " == *" $t "* ]]; then
    printf "%-28s pulado (só na máquina: depende do login de verdade do Claude)\n" "$t" | tee -a "$L/resumo.txt"; return; fi
  ini=$(date +%s)
  if [[ $t == *_tela ]]; then (cd "$V/tela" && NODE_OPTIONS="--require \"$V/tela/_lingua.js\"${NODE_OPTIONS:+ $NODE_OPTIONS}" timeout 600 node "$t.js") > "$log" 2>&1
  else (cd "$V" && timeout 900 python3 "$t.py") > "$log" 2>&1; fi
  cod=$?
  ok=$(grep -cE '^OK|· OK' "$log"); fa=$(grep -cE '^FALHA|· FALHA|Traceback' "$log")
  if [ "$cod" -ne 0 ] || [ "$fa" -gt 0 ] || [ "$ok" -eq 0 ]; then r="FALHOU"; falhou=1; fi
  printf "%-28s %-7s OK %3s · falhas %2s · saída %3s · %4ss\n" "$t" "$r" "$ok" "$fa" "$cod" "$(( $(date +%s) - ini ))" | tee -a "$L/resumo.txt"
  if [ "$r" = FALHOU ]; then grep -E '^FALHA|· FALHA|Error|Traceback' "$log" | head -3 | cut -c1-240 | sed 's/^/    /' | tee -a "$L/resumo.txt"; fi
  mv "$V"/tela/*.png "$L/" 2>/dev/null || true       # as fotos dos testes de tela: com os registros, fora do repositório
}

case "${1:-}" in
  rapido) LISTA=$RAPIDO; ISO="";;
  completo) LISTA="$TELA $API $OFFLINE"; ISO=$ISOLADOS;;
  "") echo "uso: ci.sh rapido | completo | <teste>…"; exit 2;;
  *) LISTA="$*"; ISO="";;
esac
bash "$V/reinicia_servidor_teste.sh"; sleep 1          # o simulador de teste do zero (o Gecko e o motor ficam)
echo "maisim: testes ($1) na instância de teste — registros em $L"
for t in $LISTA; do roda "$t"; done
if [ -n "$ISO" ]; then
  bash "$V/desce_fila.sh" > /dev/null 2>&1          # sobra de uma vez anterior
  bash "$V/sobe_fila.sh" > "$L/sobe_fila.log" 2>&1 || { echo "a instância isolada não subiu (veja $L/sobe_fila.log)" | tee -a "$L/resumo.txt"; falhou=1; }
  for t in $ISO; do roda "$t"; done
  bash "$V/desce_fila.sh" > /dev/null 2>&1
fi
n=$(grep -cE ' (ok|FALHOU) ' "$L/resumo.txt"); f=$(grep -c ' FALHOU ' "$L/resumo.txt")
echo "maisim: $((n - f)) de $n passaram$( [ "$f" -gt 0 ] && echo "; FALHARAM: $(grep ' FALHOU ' "$L/resumo.txt" | awk '{print $1}' | tr '\n' ' ')")" | tee -a "$L/resumo.txt"
exit $falhou
