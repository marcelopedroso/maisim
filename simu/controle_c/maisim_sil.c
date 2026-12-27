/* O calço do SIL (controle_worker_c.py): guarda o que o controle mandou com maisim_scope() nesta amostra, para o worker
   ler e mandar ao Scope, e as mensagens (as que chegaram nesta amostra, para o maisim_recebeu, e as que o controle mandou
   com o maisim_envia, para o worker levar à rede). Compilado junto com o controle.c, só dentro do MaiSim (no alvo, o
   maisim_scope e as mensagens são do usuário). */
#include <string.h>
#include <stdlib.h>
#include "maisim_controle.h"

/* quantos valores DIFERENTES cabem numa amostra, em cada um dos três: o maisim_scope, o maisim_envia e o que chegou (o worker
   lê daqui, com o maisim_sil_max). Um central com 28 valores por submódulo passa de 580 submódulos */
#define MAISIM_SIL_MAX 16384
#define MAISIM_SIL_NOME 64
#define MAISIM_SIL_CASAS (2 * MAISIM_SIL_MAX)      /* potência de 2, com folga: a busca acha quase sempre na 1ª casa */

/* os valores de uma amostra, na ordem em que apareceram, com o nome de cada um: (o outro controlador, a chave) nas
   mensagens, ("", o nome) no scope. A casa vem de um hash do nome (guarda o índice + 1; 0 é vazia): com milhares de valores,
   comparar com todos os nomes a cada chamada custava dezenas de ms por amostra. A memória é zerada e só se gasta a que se usa */
typedef struct {
    int n, estouro;
    int casa[MAISIM_SIL_CASAS], onde[MAISIM_SIL_MAX];   /* onde: a casa de cada valor, para limpar só as usadas */
    double valor[MAISIM_SIL_MAX];
    char nome[MAISIM_SIL_MAX][2][MAISIM_SIL_NOME];
} Tabela;
static Tabela tab_scope, tab_env, tab_rec;
static int nome_longo;                             /* um nome que não cabe (cortado viraria outro): o worker acusa */

static unsigned mistura(unsigned h, const char *s) {   /* FNV-1a */
    while (*s) h = (h ^ (unsigned char)*s++) * 16777619u;
    return (h ^ 0xffu) * 16777619u;                    /* o fim do nome conta: ("ab", "c") não é ("a", "bc") */
}

/* a casa deste nome: a dele ou, se ele ainda não apareceu, a vazia onde entra (sempre há: metade das casas sobra) */
static int acha(const Tabela *t, const char *a, const char *b) {
    int c = (int)(mistura(mistura(2166136261u, a), b) & (MAISIM_SIL_CASAS - 1)), i;
    while ((i = t->casa[c]) != 0 && (strcmp(t->nome[i - 1][1], b) != 0 || strcmp(t->nome[i - 1][0], a) != 0))
        c = (c + 1) & (MAISIM_SIL_CASAS - 1);
    return c;
}

static void poe(Tabela *t, const char *a, const char *b, double valor) {
    int c;
    if (strlen(a) >= MAISIM_SIL_NOME || strlen(b) >= MAISIM_SIL_NOME) { nome_longo = 1; return; }
    c = acha(t, a, b);
    if (t->casa[c]) { t->valor[t->casa[c] - 1] = valor; return; }   /* o mesmo nome de novo nesta amostra: vale o último */
    if (t->n >= MAISIM_SIL_MAX) { t->estouro = 1; return; }
    strncpy(t->nome[t->n][0], a, MAISIM_SIL_NOME);     /* o strncpy completa com zeros: o worker compara os nomes em bloco */
    strncpy(t->nome[t->n][1], b, MAISIM_SIL_NOME);
    t->valor[t->n] = valor;
    t->onde[t->n] = c;
    t->casa[c] = ++t->n;
}

static void limpa(Tabela *t) {
    int i;
    for (i = 0; i < t->n; i++) t->casa[t->onde[i]] = 0;
    t->n = 0; t->estouro = 0;
}

void maisim_scope(const char *nome, maisim_real valor) {
    if (nome) poe(&tab_scope, "", nome, (double)valor);
}

void maisim_envia(const char *para, const char *chave, maisim_real valor) {
    if (para && chave) poe(&tab_env, para, chave, (double)valor);
}

int maisim_recebeu(const char *de, const char *chave, maisim_real *valor) {
    int i;
    if (!de || !chave) return 0;
    i = tab_rec.casa[acha(&tab_rec, de, chave)];
    if (!i) return 0;
    if (valor) *valor = (maisim_real)tab_rec.valor[i - 1];
    return 1;
}

/* o que o worker lê e escreve, em bloco (uma chamada por valor pesava mais que o controle): os nomes são 2 × 64 bytes por
   valor, completados com zeros */
int maisim_sil_max(void) { return MAISIM_SIL_MAX; }
int maisim_sil_nome_longo(void) { return nome_longo; }
int maisim_sil_scope_n(void) { return tab_scope.n; }
int maisim_sil_scope_estouro(void) { return tab_scope.estouro; }
const void *maisim_sil_scope_nomes(void) { return tab_scope.nome; }
const void *maisim_sil_scope_valores(void) { return tab_scope.valor; }
int maisim_sil_env_n(void) { return tab_env.n; }
int maisim_sil_env_estouro(void) { return tab_env.estouro; }
const void *maisim_sil_env_nomes(void) { return tab_env.nome; }
const void *maisim_sil_env_valores(void) { return tab_env.valor; }
int maisim_sil_recebidas(int n, const char *nomes, const double *valores) {   /* na ordem de chegada; 0: não couberam */
    int i;
    for (i = 0; i < n; i++)
        poe(&tab_rec, nomes + (size_t)i * 2 * MAISIM_SIL_NOME, nomes + ((size_t)i * 2 + 1) * MAISIM_SIL_NOME, valores[i]);
    return !tab_rec.estouro;
}

/* o padrão dentro da amostra (maisim_padrao): Ts/Δt valores por atuação, guardados aqui até o worker ler */
static double *pad_valor[MAISIM_N_U];
static int pad_usado[MAISIM_N_U], pad_n, pad_fora;

int maisim_sil_passos(int n) {                     /* o worker diz quantos passos tem a amostra (Ts/Δt) */
    int u;
    if (n < 1) n = 1;
    for (u = 0; u < MAISIM_N_U; u++) {
        free(pad_valor[u]);
        pad_valor[u] = (double *)calloc((size_t)n, sizeof(double));
        if (!pad_valor[u]) return 0;
    }
    pad_n = n;
    return 1;
}

void maisim_padrao(int u, int o, maisim_real valor) {
    if (u < 0 || u >= MAISIM_N_U || o < 0 || o >= pad_n || !pad_valor[u]) { pad_fora = 1; return; }
    pad_valor[u][o] = (double)valor;
    pad_usado[u] = 1;
}

int maisim_sil_padrao_usado(int u) { return u >= 0 && u < MAISIM_N_U ? pad_usado[u] : 0; }
double maisim_sil_padrao_valor(int u, int o) { return pad_valor[u][o]; }
int maisim_sil_padrao_fora(void) { return pad_fora; }

void maisim_sil_limpa(void) {
    int u;
    limpa(&tab_scope); limpa(&tab_env); limpa(&tab_rec);
    nome_longo = 0; pad_fora = 0;
    for (u = 0; u < MAISIM_N_U; u++) pad_usado[u] = 0;
}
