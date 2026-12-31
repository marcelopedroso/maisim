/* compensador — MaiSim library: PI, type II, type III and PID with a filter in one block, with saturation and anti-windup.
     C(s) = (ki/s) · (1 + s/wz1)·(1 + s/wz2) / ((1 + s/wp1)·(1 + s/wp2)),  w = 2π·f  (f = 0: without that zero or pole)
     PI: fz1 · type II: fz1 and fp1 · type III: fz1, fz2, fp1 and fp2 · PID with a filter: fz1, fz2 and fp1
   The parameters are those of the design in s: ki and the frequencies of the zeros and poles, in Hz. The digital coefficients
   come from them and from Ts here (Tustin): changing Ts asks for no new sums. The output is ki/s plus a filter:
   only the integrator saturates.
   The same operations, in the same order, as compensador.py: Compare Python × C gives bit-identical results.
   Use, in controle.c:
     #include "compensador.h"
     in the Estado struct: CompensadorEstado comp;
     in maisim_iniciar: compensador_iniciar(&e->comp, p[P_ki], p[P_fz1], p[P_fz2], p[P_fp1], p[P_fp2], p[P_Ts], 0.0, 0.95, 0.0);
     in maisim_passo:   maisim_real d = compensador_passo(&e->comp, p[P_v_ref] - m[M_v_o]); */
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
