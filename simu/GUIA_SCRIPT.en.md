# MaiSim script guide

## What it is
A plain Python program. MaiSim runs the script in a separate process, in its own folder, with a time limit (120 s by
default), and shows what it prints and its errors. There is no circuit and no imposed simulation step: the script
chooses the time, the step and the math (a step-by-step loop or vectorised numpy).

## Sending to the Scope
```python
import numpy as np
import maisim

t = np.arange(0, 0.05, 1e-6)                    # time in seconds, increasing
v = 311 * np.sin(2 * np.pi * 60 * t)
i = 10 * np.sin(2 * np.pi * 60 * t - 0.5)
maisim.scope("run_name", t, {"v_out": v, "i_load": i},
             panels=[["v_out"], ["i_load"]])
```
- Each call writes one run in the Scope (the person clicks "View in Scope"). It can be called more than once
  (different cases, to compare).
- `t`: a vector with at least 2 samples, strictly increasing. Each signal: a vector the size of `t`.
- Signal names: letters, digits and `_` (other characters become `_`); `t` and `meta` are reserved.
- `panels` (or `paineis`): the list of panels, each with the signals shown together. It becomes the script's default
  Scope layout.

## Ready for Figures (papers)
MaiSim's Figures module makes the paper figure from the run. For it to come out right without rework:
- Names with the quantity first, which become labels with subscripts: `v_o`, `i_L`, `v_ref`, `P_out`, `theta` (becomes
  θ). Figures suggests the unit from the name: `v…` V, `i…` A, `P…` W, `T…`/`Tj…` °C, `theta` rad.
- One panel per quantity (voltages together, currents together); at most 3 or 4 signals per panel.
- Write only the window that matters (steady state, the transient) and a step that keeps the file small: for a figure,
  a few tens of thousands of points are enough (subsample the result, not the simulation).
- Signals in SI units (Figures picks ms, µs… on the time axis).

## Control design: from the plant to the gains
The `maisim_control` module calculates the compensator and shows the loop that really runs, with the sampling and the delay:
```python
import maisim_control as mc

Ts = 10e-6                                      # the sampling period, in seconds
parts = [("V", "U.1", "vin", "0", 48), ("S", "S.1", "vin", "sw", 10e-3), ("D", "D.1", "0", "sw", 10e-3, 0.6),
         ("L", "L.1", "sw", "o", 1e-3), ("C", "C.1", "o", "0", 100e-6), ("R", "R.1", "o", "0", 10)]
plant = mc.circuit(parts, driven="S.1", output="o", target=24, fs=1 / Ts)
comp = mc.design(plant, "type3", fc=2.5e3, pm=55, Ts=Ts, fp=30e3)
loop = mc.Loop(plant, comp, Ts)
print(comp.parameters(), loop.margins())
mc.plot(loop, "loop.png", step=0.2)
```
- The plant comes from `mc.circuit` (the parts list: the averaged model, in continuous conduction, at the operating point; the
  diodes that conduct are found by it) or from `mc.tf("48", "1 + 1e-4 s + 1e-7 s^2")` (typed, as in the TF block).
- `mc.design(plant, kind, fc, pm, Ts)` returns the compensator for the crossover `fc` (Hz) and the margin `pm` (degrees):
  `"pi"`, `"type2"`, `"type3"` or `"pid"`. `fp` sets the poles; the higher they are, the higher `ki` is and the faster the return
  after a load step, and the more the measurement noise is amplified. `mc.suggest(plant, Ts, pm=60)` compares the types.
- `comp.parameters()` are the panel parameters (`ki`, `fz1`, `fz2`, `fp1`, `fp2`, in Hz) of the control library's
  `compensador` module, in Python and in C: there is no coefficient to convert.
- The other way, from the gains to the margin: `mc.Loop(plant, mc.Compensator(ki, fz1, fz2, fp1, fp2), Ts).margins()`; a
  PID becomes this block with `mc.from_pid(kp, ki, kd, ff)`.
- `loop.margins()`, `loop.root_locus()`, `loop.poles()`, `loop.step(...)` and `mc.plot(...)` (Bode, root locus and step
  in one figure). Without `Ts`, the loop is analog, in s.
- Two loops in cascade: `mc.cascade(current, plant_v)` returns the plant that the outer loop sees, with the inner one closed as it
  runs. `plant_i` and `plant_v` come from `mc.circuit` with the same parts and the same duty cycle (`duty=`), and
  `current = mc.Loop(plant_i, mc.design(plant_i, "pi", 5e3, 60, Ts), Ts)`; the outer loop is designed like any other. `loop.step_inside(...)`
  gives the step with the reference of the inner loop, its measurement and the duty cycle, each with its own limits. With typed plants,
  `mc.cascade(current, after=mc.tf("1", "5e-3 s"))`: the second one goes from the inner measurement to the output (in a motor, from the
  current to the speed).
- The averaged model holds up to about a tenth of the switching frequency and only in continuous conduction: with `fs`,
  the discontinuous one is refused. Check the result with the switching circuit.
- Example: `control/buck_compensator_design`, and the same design in the circuit `exemplo_buck_compensador`.

## Projects in folders
- The script runs in its folder; the other .py files in the same folder import normally (`from calc import f`).
- A subfolder becomes a package: `from libs import modulation`, `from libs.load import RLLoad`.
- A `libs/` folder at the top of the person's scripts serves every script.

## Good practice
- Parameters at the top, with the unit in a comment.
- Print a short summary at the end (steady-state values, errors, what to check in the Scope).
- No windows: matplotlib runs headless (Agg); to look, use the Scope (or save an image, if the person asks).
- No network, no installing packages, no reading or writing outside the script's folder.
- Results from MATLAB or Simulink: `d = maisim.load_mat("results.mat")` reads a `.mat` file (v5 or v7) in the script's
  folder and returns its variables as a dict: a vector becomes a numpy array, a struct becomes a dict
  (`d["D"]["case1"]["Vdc"]`). A file saved with `-v7.3` is not read: in MATLAB, save it again with `-v7`.
- Libraries: numpy and matplotlib are always there (the installed MaiSim ships both); scipy, sympy and python-control
  are not. A transfer function becomes state equations integrated with numpy (RK4 with a step well below the smallest
  time constant); a discrete controller, its difference equation inside the loop.
