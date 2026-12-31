/* compensador — biblioteca do MaiSim: PI, tipo II, tipo III e PID com filtro num bloco só, com saturação e anti-windup.
     C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)),  w = 2π·f  (f = 0: sem aquele zero ou polo)
     PI: fz1 · tipo II: fz1 e fp1 · tipo III: fz1, fz2, fp1 e fp2 · PID com filtro: fz1, fz2 e fp1
   Os parâmetros são os do projeto em s: o ki e as frequências dos zeros e polos, em Hz. Os coeficientes digitais saem
   deles e do Ts aqui (Tustin): quem muda o Ts não refaz conta. A saída é ki/s mais um filtro: só o integrador satura.
   As mesmas contas, na mesma ordem, do compensador.py: o Comparar Python × C dá igual bit a bit.
   Uso, no controle.c:
     #include "compensador.h"
     no struct Estado: CompensadorEstado comp;
     no maisim_iniciar: compensador_iniciar(&e->comp, p[P_ki], p[P_fz1], p[P_fz2], p[P_fp1], p[P_fp2], p[P_Ts], 0.0, 0.95, 0.0);
     no maisim_passo:   maisim_real d = compensador_passo(&e->comp, p[P_v_ref] - m[M_v_o]); */
#ifndef COMPENSADOR_H
#define COMPENSADOR_H

#include "maisim_controle.h"

typedef struct {
    maisim_real ki_t2, b0, b1, b2, a1, a2, s1, s2, integral, erro_1, minimo, maximo;
} CompensadorEstado;

void compensador_iniciar(CompensadorEstado *e, maisim_real ki, maisim_real fz1, maisim_real fz2, maisim_real fp1,
                         maisim_real fp2, maisim_real ts, maisim_real minimo, maisim_real maximo, maisim_real inicial);
maisim_real compensador_passo(CompensadorEstado *e, maisim_real erro);

#endif
