/* compensador.c — PI, tipo II, tipo III e PID com filtro (veja o compensador.h). */
#include "compensador.h"

static maisim_real tau(maisim_real f) {
    return f > 0.0 ? 1.0 / (6.283185307179586 * f) : 0.0;
}

void compensador_iniciar(CompensadorEstado *e, maisim_real ki, maisim_real fz1, maisim_real fz2, maisim_real fp1,
                         maisim_real fp2, maisim_real ts, maisim_real minimo, maisim_real maximo, maisim_real inicial) {
    maisim_real n1 = tau(fz1) + tau(fz2);
    maisim_real n2 = tau(fz1) * tau(fz2);
    maisim_real d1 = tau(fp1) + tau(fp2);
    maisim_real d2 = tau(fp1) * tau(fp2);
    maisim_real r0 = ki * (n1 - d1);  /* C(s) − ki/s = (r0 + r1·s)/(1 + d1·s + d2·s²) */
    maisim_real r1 = ki * (n2 - d2);
    maisim_real k = 2.0 / ts;  /* Tustin: s → k·(z − 1)/(z + 1) */
    maisim_real a0;
    e->b0 = r0; e->b1 = 0.0; e->b2 = 0.0; e->a1 = 0.0; e->a2 = 0.0;  /* sem polos: o PI (b0 é o ganho proporcional) */
    if (d2 > 0.0) {  /* dois polos (tipo III) */
        a0 = 1.0 + d1 * k + d2 * k * k;
        e->b0 = (r0 + r1 * k) / a0;
        e->b1 = 2.0 * r0 / a0;
        e->b2 = (r0 - r1 * k) / a0;
        e->a1 = (2.0 - 2.0 * d2 * k * k) / a0;
        e->a2 = (1.0 - d1 * k + d2 * k * k) / a0;
    } else if (d1 > 0.0) {  /* um polo (tipo II, PID com filtro) */
        a0 = 1.0 + d1 * k;
        e->b0 = (r0 + r1 * k) / a0;
        e->b1 = (r0 - r1 * k) / a0;
        e->a1 = (1.0 - d1 * k) / a0;
    }
    e->ki_t2 = ki * ts / 2.0; e->s1 = 0.0; e->s2 = 0.0; e->integral = inicial; e->erro_1 = 0.0;
    e->minimo = minimo; e->maximo = maximo;
}

maisim_real compensador_passo(CompensadorEstado *e, maisim_real erro) {
    maisim_real filtro = e->b0 * erro + e->s1;
    maisim_real integral = e->integral + e->ki_t2 * (erro + e->erro_1);
    maisim_real u;
    e->s1 = e->b1 * erro - e->a1 * filtro + e->s2;
    e->s2 = e->b2 * erro - e->a2 * filtro;
    e->erro_1 = erro;
    u = filtro + integral;
    if (u > e->maximo) {
        u = e->maximo;
        if (e->ki_t2 * erro > 0.0) integral = e->integral;  /* saturado em cima: o integral não cresce mais (anti-windup) */
    } else if (u < e->minimo) {
        u = e->minimo;
        if (e->ki_t2 * erro < 0.0) integral = e->integral;  /* saturado embaixo: o integral não desce mais */
    }
    e->integral = integral;
    return u;
}
