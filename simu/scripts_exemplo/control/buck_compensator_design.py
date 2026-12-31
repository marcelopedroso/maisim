"""Projeto de um compensador tipo III para um buck / Design of a type III compensator for a buck.

pt: do circuito aos ganhos que rodam no controle.c. A planta sai da lista de componentes (o modelo médio); o maisim_control
    calcula o compensador para o cruzamento e a margem pedidos, já na malha digital (com a amostragem e o atraso), confere
    com a metade e com o dobro da resistência de carga, manda a resposta ao degrau para o Scope e salva o Bode, o lugar das raízes
    e o degrau numa figura, na pasta deste script. O exemplo "Buck com compensador tipo III" é este projeto no circuito.
en: from the circuit to the gains that run in controle.c. The plant comes from the parts list (the averaged model);
    maisim_control calculates the compensator for the crossover and the margin asked for, in the digital loop (with the
    sampling and the delay), checks it at half and at twice the load resistance, sends the step response to the Scope and saves the
    Bode plot, the root locus and the step in a figure, in this script's folder. The example "Buck with a type III
    compensator" is this design in the circuit.
"""
import maisim
import maisim_control as mc

# pt: o circuito: 48 V → 24 V, 100 kHz / en: the circuit
Vin, L, C, R = 48.0, 1e-3, 100e-6, 10.0      # V, H, F, Ω
v_ref, fs = 24.0, 100e3                      # V, Hz
Ts = 1 / fs                                  # pt: uma amostra por período do PWM / en: one sample per PWM period
# pt: o que se quer da malha / en: what the loop must have
fc, pm = 2.5e3, 55.0                         # pt: cruzamento (Hz) e margem de fase (graus) / en: crossover and phase margin
fp = 30e3                                    # pt: os dois polos (Hz); None: pelo fator K / en: the two poles; None: by the K factor


def buck(r):
    return mc.circuit([("V", "U.1", "vin", "0", Vin), ("S", "S.1", "vin", "sw", 10e-3), ("D", "D.1", "0", "sw", 10e-3, 0.6),
                       ("L", "L.1", "sw", "o", L), ("C", "C.1", "o", "0", C), ("R", "R.1", "o", "0", r)],
                      driven="S.1", output="o", target=v_ref, fs=fs)


plant = buck(R)
comp = mc.design(plant, "type3", fc, pm, Ts, fp=fp)
loop = mc.Loop(plant, comp, Ts)

print(f"D = {plant.point['duty']:.4f};  G(s) = ({', '.join(f'{x:.4g}' for x in plant.num)}) / ({', '.join(f'{x:.4g}' for x in plant.den)})")
print("parâmetros do painel / panel parameters:")
for name, value in comp.parameters().items():
    print(f"  {name:4s} = {value:.6g}{'' if name == 'ki' else ' Hz'}")
print("  carga / load   fc (Hz)   margem / margin   ganho / gain   Ms")
for r in (R / 2, R, 2 * R):                  # pt: o mesmo compensador com outras cargas / en: the same compensator, other loads
    m = mc.Loop(buck(r), comp, Ts).margins()
    print(f"  {r:8.1f} Ω   {m['fc']:7.0f}   {m['pm']:10.1f}°   {m['gm']:10.2f} ×   {m['ms']:.2f}{'' if m['stable'] else '   instável / unstable'}")

t, v, d = loop.step(0.2, time=2e-3, limits=(0.0, 0.95))     # pt: a referência sobe 0,2 V / en: the reference rises 0.2 V
maisim.scope("buck_compensator", t, {"v_ref": 0 * t + v_ref + 0.2, "v_o": v, "d": d}, panels=[["v_ref", "v_o"], ["d"]])
print("sugestões com esta margem / suggestions with this margin:")
for kind, c, m in mc.suggest(plant, Ts, pm=pm):
    print(f"  {kind:6s} ki = {c.ki:7.2f}   fc = {m['fc']:5.0f} Hz   Ms = {m['ms']:.2f}")
print("figura / figure:", mc.plot(loop, "buck_compensator_design.png", step=0.2, limits=(0.0, 0.95), title="Buck, type III"))
