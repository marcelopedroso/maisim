"""MaiSim control design: from the plant to the gains that run in controle.py and controle.c.

    import maisim_control as mc

    plant = mc.tf("48", "1 + 1e-4 s + 1e-7 s^2")                    # typed: duty cycle -> output voltage
    comp = mc.design(plant, "type3", fc=2e3, pm=55, Ts=10e-6)       # crossover (Hz) and phase margin (degrees) -> gains
    loop = mc.Loop(plant, comp, Ts=10e-6)                           # the loop as it runs: sampled, with the delay
    print(comp.parameters(), loop.margins())

The plant is typed (tf) or comes from the circuit (circuit: the averaged model in continuous conduction). The compensator is
the one of the control library (compensador.py / compensador.c): ki and the frequencies of the zeros and poles, in Hz, are
the parameters of the control panel, with nothing to convert. With Ts, every result (margins, root locus, step) is the one
of the digital loop: the compensator with the library's own operations, the plant sampled with a zero-order hold and the
delay of the actuation. Without Ts, the loop is analog, in s.

numpy only (matplotlib, for plot). Messages in English: this module runs inside the user's script, like `maisim`; each
error has a key (ControlError.key), which MaiSim's own pages translate."""
import importlib.util
import math
from pathlib import Path

import numpy as np

__all__ = ["ControlError", "Plant", "tf", "circuit", "Compensator", "from_pid", "Loop", "cascade", "design", "suggest", "plot"]

HERE = Path(__file__).resolve().parent
MESSAGES = {
    "tf": "transfer function: {why}",
    "improper": "the numerator has a higher degree than the denominator: this plant cannot exist in a circuit",
    "delay": "the delay is a number of seconds, zero or more",
    "kind": "unknown compensator {kind!r}: use one of {kinds}",
    "poles_missing": "two zeros need at least one pole (fp1): the derivative without a filter amplifies the noise without limit",
    "comp_number": "{name} must be a finite number, zero or more",
    "pid_complex": "these PID gains give complex zeros (kp too small for this ki and kd): this block has real zeros only",
    "fc_nyquist": "the crossover ({fc:.4g} Hz) must be below half the sampling frequency ({nyq:.4g} Hz)",
    "fc": "the crossover frequency and the sampling period are positive numbers",
    "pm": "the phase margin is an angle between 0 and 180 degrees",
    "phase": "a {kind} compensator cannot reach a {pm:.4g} degree margin at {fc:.4g} Hz: the plant and the delay ask for {need:.0f} "
             "degrees of phase lead over the integrator, and this type gives from 0 to {most:.0f}. {hint}",
    "phase_low": "at {fc:.4g} Hz the plant alone has more phase than a {pm:.4g} degree margin asks for ({need:.0f} degrees): raise the "
                 "crossover or the margin",
    "fp": "the poles go above the crossover ({fc:.4g} Hz)",
    "zero_gain": "the plant has no gain at {fc:.4g} Hz",
    "no_design": "no compensator reaches a {pm:.4g} degree margin for this plant: lower the margin or check the plant",
    "part": "circuit: {part!r} is not (kind, name, node, node, value), with kind R, L, C, V, S or D",
    "part_value": "circuit: the value of {name} must be a positive number",
    "part_name": "circuit: there is no part named {name!r}",
    "output": "circuit: the output is a node, a pair of nodes or a part's current, as \"i(L1)\"",
    "duty": "circuit: the duty cycle is a number between 0 and 1",
    "duty_or_target": "circuit: give the duty cycle or the target output value",
    "target": "circuit: no duty cycle gives an output of {target:.6g} (from {low:.6g} to {high:.6g} between 2 % and 98 %)",
    "diodes": "circuit: {n} diodes are too many to find which ones conduct (up to 8)",
    "conduction": "circuit: at this operating point no combination of conducting diodes is consistent: the averaged model does not apply",
    "discontinuous": "circuit: the current of {name} reaches zero within the period (discontinuous conduction): the averaged model "
                     "of continuous conduction does not apply",
    "singular": "circuit: the nodes cannot be solved: check the connections (a node without a path to ground, or sources in a loop)",
    "cascade": "the two outputs of a cascade come from the same circuit, at the same operating point",
    "after_delay": "in a cascade of typed plants, the delay goes in the inner one: between the actuation and both outputs",
    "limits": "the upper limit must be greater than the lower one",
    "delay_long": "the delay is {n:.4g} sampling periods; the calculation goes up to {most}: check Ts and the delay",
}


class ControlError(ValueError):
    """An error with a key and its values: MaiSim's pages show it in the person's language."""

    def __init__(self, key, **values):
        super().__init__("maisim_control: " + MESSAGES[key].format(**values))
        self.key, self.values = key, values


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------------------------------ matrices
def _expm(m):
    """The matrix exponential (scaling and squaring, Taylor of degree 18)."""
    norm = np.linalg.norm(m, 1)
    s = max(0, int(math.ceil(math.log2(norm)))) + 2 if norm > 0 else 0
    x, e, term = m / 2.0 ** s, np.eye(len(m)), np.eye(len(m))
    for i in range(1, 19):
        term = term @ x / i
        e = e + term
    for _ in range(s):
        e = e @ e
    return e


def _hold(a, b, t):
    """The exact step of x' = A x + B u with u held during t: x(t) = F x(0) + G u."""
    n, m = b.shape
    big = np.zeros((n + m, n + m))
    big[:n, :n], big[:n, n:] = a * t, b * t
    e = _expm(big)
    return e[:n, :n], e[:n, n:]


def _response(a, b, c, d, x):
    """C (x I - A)^-1 B + D at each complex x."""
    x = np.atleast_1d(np.asarray(x, dtype=complex))
    n = len(a)
    if n == 0:
        return np.full(x.shape, complex(d))
    m = x[:, None, None] * np.eye(n) - a
    v = np.linalg.solve(m, np.broadcast_to(b.astype(complex), (len(x), n, 1)))
    return (c @ v)[:, 0, 0] + d


def _series(first, second):
    """second(first(u)): the state-space of two blocks in a row."""
    a1, b1, c1, d1 = first
    a2, b2, c2, d2 = second
    n1, n2 = len(a1), len(a2)
    a = np.zeros((n1 + n2, n1 + n2))
    a[:n1, :n1], a[n1:, n1:], a[n1:, :n1] = a1, a2, b2 @ c1
    return a, np.vstack([b1, b2 * d1]), np.hstack([d2 * c1, c2]), d2 * d1


def _realize(num, den):
    """num/den (descending powers) as a state-space, with time scaled by the plant's own speed (well-conditioned numbers)."""
    n = len(den) - 1
    num = np.concatenate([np.zeros(n + 1 - len(num)), num]) / den[0]
    den = den / den[0]
    d = float(num[0])
    if n == 0:
        return np.zeros((0, 0)), np.zeros((0, 1)), np.zeros((1, 0)), d
    w = max((abs(den[i]) ** (1.0 / i) for i in range(1, n + 1)), default=0.0) or 1.0
    scale = w ** np.arange(n + 1)
    dn, nn = den / scale, num / scale
    a = np.zeros((n, n))
    a[0] = -dn[1:]
    a[np.arange(1, n), np.arange(n - 1)] = 1.0
    b = np.zeros((n, 1))
    b[0, 0] = w
    return a * w, b, (nn[1:] - d * dn[1:]).reshape(1, n), d


def _polynomials(a, b, c, d):
    """The state-space as num/den (descending powers), without the rounding residues in the numerator."""
    n = len(a)
    if n == 0:
        return np.array([float(d)]), np.array([1.0])
    w = float(np.max(np.abs(np.linalg.eigvals(a)))) or 1.0
    den = np.real(np.poly(a / w))
    num = np.real(np.poly((a - b @ c) / w)) + (d - 1.0) * den
    num[np.abs(num) < 1e-9 * np.max(np.abs(num))] = 0.0
    scale = w ** np.arange(n + 1)
    return _trim(num * scale), den * scale


def _trim(p):
    p = np.atleast_1d(np.asarray(p, dtype=float))
    k = np.flatnonzero(p)
    return p[k[0]:] if len(k) else np.zeros(1)


def _cancel(num, den):
    """num/den (descending powers) without the factors that they share (roots equal within a thousandth)."""
    zeros, poles = [], list(np.roots(den))
    for z in np.roots(num):
        k = int(np.argmin([abs(z - p) for p in poles])) if poles else -1
        if k >= 0 and abs(z - poles[k]) <= 1e-3 * max(abs(z), abs(poles[k])):
            poles.pop(k)
        else:
            zeros.append(z)
    return _trim(num)[0] * np.atleast_1d(np.real(np.poly(zeros))), _trim(den)[0] * np.atleast_1d(np.real(np.poly(poles)))


def _in_a_row(first, after):
    """Two typed plants in a row, u -> first -> after, as one system with two outputs: (u -> first's, u -> after's), with the same
    states. What cancels between them is one thing, and is counted once: in a motor, the inertia is a zero of the current and the
    pole of the speed."""
    n, d = _cancel(first.num, after.den)
    den = np.polymul(first.den, d)
    return [Plant(*_realize(_trim(np.polymul(x, y)), den), first.delay, _trim(np.polymul(x, y)), den) for x, y in ((first.num, d), (n, after.num))]


def _pade(delay, order=4):
    """exp(-s delay) as a rational function, for the poles of an analog loop."""
    num, den, c = [], [], 1.0
    for i in range(order + 1):
        num.append(c * (-delay) ** i)
        den.append(c * delay ** i)
        c *= (order - i) / ((2 * order - i) * (i + 1))
    return np.array(num[::-1]), np.array(den[::-1])


# ------------------------------------------------------------------------------------------------ the plant
class Plant:
    """What the compensator controls: x' = A x + B u, y = C x + D u, plus a pure delay. Made by tf() or circuit().

    num, den   the transfer function, in descending powers of s
    delay      seconds
    point      the operating point ({"duty":…, "output":…, "states": {…}}), when it comes from a circuit"""

    def __init__(self, a, b, c, d, delay=0.0, num=None, den=None, point=None):
        self.a, self.b, self.c, self.d, self.delay = a, b, c, float(d), float(delay)
        if not (math.isfinite(self.delay) and self.delay >= 0):
            raise ControlError("delay")
        self.num, self.den = (num, den) if num is not None else _polynomials(a, b, c, self.d)
        self.point = point or {}

    def __call__(self, f):
        """The complex response at the frequencies f (Hz)."""
        s = 2j * np.pi * np.atleast_1d(np.asarray(f, dtype=float))
        return _response(self.a, self.b, self.c, self.d, s) * np.exp(-s * self.delay)

    def __mul__(self, other):
        """In a row with another plant (a sensor, a filter), or with a constant gain."""
        if isinstance(other, Plant):
            return Plant(*_series((self.a, self.b, self.c, self.d), (other.a, other.b, other.c, other.d)), self.delay + other.delay,
                         _trim(np.polymul(self.num, other.num)), np.polymul(self.den, other.den), self.point)
        k = float(other)
        return Plant(self.a, self.b, self.c * k, self.d * k, self.delay, self.num * k, self.den, self.point)

    __rmul__ = __mul__

    @property
    def poles(self):
        return np.linalg.eigvals(self.a) if len(self.a) else np.zeros(0)

    @property
    def zeros(self):
        return np.roots(self.num)

    @property
    def gain(self):
        """The gain at zero frequency (infinite with an integrator)."""
        return float(self.num[-1] / self.den[-1]) if self.den[-1] else math.inf

    def _timing(self, Ts, delay):
        """The sampling period and the delay of a loop around this plant."""
        return Ts, delay

    def _lag(self, f, Ts, delay):
        """The phase at f (degrees, as if the gain were positive), counted from zero frequency through each pole and zero: which turn
        of 360 degrees the exact phase is in."""
        w, turn = 2 * math.pi * f, lambda r: math.degrees(math.atan2(w - r.imag, -r.real) if r.real <= 0 else -math.atan2(w - r.imag, r.real))
        return sum(turn(complex(z)) for z in self.zeros) - sum(turn(complex(p)) for p in self.poles) - 360 * f * (self.delay + delay + (Ts or 0.0) / 2)

    def _top(self):
        """The highest crossover (Hz) that makes sense for a reason of the plant's own."""
        return math.inf

    def sampled(self, Ts, delay):
        """Seen by a digital control: a zero-order hold and `delay` seconds between the sample and the actuation. The measurement
        is read before the actuation of the same instant. Returns F, G, C (strictly proper: the states keep the past actuations)."""
        total = delay + self.delay
        if not total / Ts <= 50:                             # each period of delay is one more state
            raise ControlError("delay_long", n=total / Ts, most=50)
        q = int(math.floor(total / Ts + 1e-9))
        r = max(0.0, total - q * Ts)
        if r < 1e-9 * Ts:
            r = 0.0
        n = len(self.a)
        f, _ = _hold(self.a, self.b, Ts)
        fr, g0 = _hold(self.a, self.b, Ts - r)
        g1 = fr @ _hold(self.a, self.b, r)[1] if r else np.zeros_like(self.b)
        size = n + q + 1                                      # the plant and u[k-1] … u[k-q-1]
        ff, gg, cc = np.zeros((size, size)), np.zeros((size, 1)), np.zeros((1, size))
        ff[:n, :n], cc[0, :n], cc[0, n + q] = f, self.c, self.d
        ff[:n, n + q:n + q + 1] = g1
        if q:
            ff[:n, n + q - 1:n + q] += g0
        else:
            gg[:n] = g0
        gg[n, 0] = 1.0
        for i in range(1, q + 1):
            ff[n + i, n + i - 1] = 1.0
        if not r and not self.d:                              # no fraction of a period: the oldest one is not used
            ff, gg, cc = ff[:-1, :-1], gg[:-1], cc[:, :-1]
        return ff, gg, cc


_tf = []


def tf(num, den="1", delay=0.0):
    """A typed plant: num/den as text, written as in MaiSim's TF block: tf("48", "1 + 1e-4 s + 1e-7 s^2"),
    tf("2 (1 + s/1000)", "s (1 + s/50)"). `delay` in seconds."""
    if not _tf:
        _tf.append(_load("_maisim_tf", HERE.parent / "tf.py"))
    if not all(isinstance(x, (str, int, float)) for x in (num, den)):
        raise ControlError("tf", why='write each polynomial as text, as "1 + 1e-3 s + 1e-6 s^2"')
    try:
        n, d = (_trim(_tf[0].polinomio(x, q)[::-1]) for x, q in ((num, "num"), (den, "den")))
    except _tf[0].ErroTF as e:
        err = ControlError("tf", why=f"could not read {num!r} / {den!r}")
        err.tf = e                                            # the reader's own error, which the pages translate
        raise err from None
    if not np.any(d) or not np.any(n):
        raise ControlError("tf", why="the numerator and the denominator cannot be zero")
    if len(n) > len(d):
        raise ControlError("improper")
    return Plant(*_realize(n, d), delay, n, d)


# ------------------------------------------------------------------------------------------------ the plant from the circuit
_OPEN = 1e-7                                                  # conductance of an open switch (S)


def _check_parts(parts):
    out = []
    for p in parts:
        if not isinstance(p, (tuple, list)) or len(p) not in (5, 6) or p[0] not in ("R", "L", "C", "V", "S", "D"):
            raise ControlError("part", part=p)
        value = float(p[4])
        if not math.isfinite(value) or (value <= 0 and p[0] != "V"):
            raise ControlError("part_value", name=p[1])
        out.append((p[0], str(p[1]), str(p[2]), str(p[3]), value, float(p[5]) if len(p) == 6 else 0.0))
    return out


def _cannot_solve(parts, esr):
    """True when the nodal equations of these parts have no single answer, read from the connections: the arithmetic alone may miss it,
    since the rounding depends on the processor. Either part of the circuit reaches the rest only through inductors (the neutral of a
    star: the currents would have to add to zero), or sources and capacitors close a loop. An open switch still conducts a little."""
    def groups(kinds):
        root = {"0": "0"}

        def find(n):
            root.setdefault(n, n)
            while root[n] != n:
                n = root[n]
            return n
        loop = False
        for p in parts:
            a, b = find(p[2]), find(p[3])
            if p[0] in kinds:
                loop = loop or a == b
                root[b if b != "0" else a] = a if b != "0" else b
        return find, loop
    find, _ = groups("RSDCV")
    if any(find(n) != "0" for p in parts for n in p[2:4]):
        return True
    return groups("V" if esr else "CV")[1]


def _position(parts, closed, esr=0.0):
    """One position of the switches: the nodal equations with every L as a current source and every C as a voltage source.
    → {A, B} of x' = A x + B u, with x = [i_L…, v_C…] and u = [sources…, diode drops…], and the maps from (x, u) to the node
    voltages and to the current of each part."""
    kinds = {k: [p for p in parts if p[0] == k] for k in "RLCVSD"}
    nodes = {n: i for i, n in enumerate(sorted({n for p in parts for n in p[2:4]} - {"0"}))}
    imposed = kinds["C"] + kinds["V"]
    nl, nc, nv, nd, nn = len(kinds["L"]), len(kinds["C"]), len(kinds["V"]), len(kinds["D"]), len(nodes)
    size, nx = nn + len(imposed), nl + nc
    y, e = np.zeros((size, size)), np.zeros((size, nx + nv + nd))
    at = lambda n: nodes.get(n, -1)

    def conductance(p, g):
        a, b = at(p[2]), at(p[3])
        for i, j, sign in ((a, a, 1), (b, b, 1), (a, b, -1), (b, a, -1)):
            if i >= 0 and j >= 0:
                y[i, j] += sign * g
    for p in kinds["R"]:
        conductance(p, 1 / p[4])
    g_of = {p[1]: 1 / p[4] if p[1] in closed else _OPEN for p in kinds["S"] + kinds["D"]}
    for p in kinds["S"] + kinds["D"]:
        conductance(p, g_of[p[1]])
    for k, p in enumerate(kinds["D"]):                        # a closed diode: i = (v - drop) / r
        if p[1] in closed:
            for n, sign in ((at(p[2]), 1), (at(p[3]), -1)):
                if n >= 0:
                    e[n, nx + nv + k] += sign * g_of[p[1]]
    for k, p in enumerate(imposed):
        for n, sign in ((at(p[2]), 1), (at(p[3]), -1)):
            if n >= 0:
                y[n, nn + k] += sign
                y[nn + k, n] += sign
        if p[0] == "C":
            y[nn + k, nn + k] -= esr
        e[nn + k, nl + k] = 1.0
    for k, p in enumerate(kinds["L"]):
        for n, sign in ((at(p[2]), -1), (at(p[3]), 1)):
            if n >= 0:
                e[n, k] += sign
    try:
        v = np.full_like(e, np.nan) if _cannot_solve(parts, esr) else np.linalg.solve(y, e)
    except np.linalg.LinAlgError:
        v = np.full_like(e, np.nan)
    if not np.all(np.isfinite(v)) or np.max(np.abs(y @ v - e)) > 1e-6 * max(1.0, np.max(np.abs(e))):
        if esr:
            raise ControlError("singular")
        return _position(parts, closed, 1e-3)                 # two capacitors in parallel, or one on a source: 1 mΩ in series
    zero = np.zeros(e.shape[1])
    node = lambda n: v[at(n)] if at(n) >= 0 else zero
    current = {}
    for p in parts:
        across = node(p[2]) - node(p[3])
        if p[0] == "R":
            current[p[1]] = across / p[4]
        elif p[0] in "SD":
            row = across * g_of[p[1]]
            if p[0] == "D" and p[1] in closed:
                row = row.copy()
                row[nx + nv + [q[1] for q in kinds["D"]].index(p[1])] -= g_of[p[1]]
            current[p[1]] = row
    for k, p in enumerate(kinds["L"]):
        current[p[1]] = np.eye(e.shape[1])[k]
    for k, p in enumerate(imposed):
        current[p[1]] = v[nn + k]
    rows = [(node(p[2]) - node(p[3])) / p[4] for p in kinds["L"]] + [v[nn + k] / p[4] for k, p in enumerate(kinds["C"])]
    ab = np.array(rows).reshape(nx, e.shape[1])
    return {"a": ab[:, :nx], "b": ab[:, nx:], "node": node, "current": current}


def _output_row(pos, output):
    if isinstance(output, (tuple, list)) and len(output) == 2:
        return pos["node"](str(output[0])) - pos["node"](str(output[1]))
    text = str(output)
    if text.startswith("i(") and text.endswith(")"):
        if text[2:-1] not in pos["current"]:
            raise ControlError("part_name", name=text[2:-1])
        return pos["current"][text[2:-1]]
    return pos["node"](text)


def circuit(parts, driven, output, duty=None, target=None, complementary=(), fs=None):
    """The plant of a switching converter, from its parts: the averaged model in continuous conduction, linearized at the
    operating point. The input is the duty cycle of the `driven` switches; the output is what `output` names.

    parts          a list of (kind, name, node, node, value), node "0" being the ground. The kinds: R, L, C and V (a DC source, + first);
                   S, a switch, the value being its on resistance; D, a diode (anode first), the value being its on resistance,
                   with the forward drop (V) as an optional sixth item.
    driven         the names of the switches that conduct during D·T; or the name of a V: a source the control commands (the input is
                   then its voltage, there is no duty cycle, and the operating point is the parts' own values)
    complementary  the names of the switches that conduct during the rest of the period (a synchronous rectifier)
    output         a node ("out"), a pair of nodes (("a", "b")) or a part's current ("i(L1)")
    duty / target  the duty cycle, or the output value it must give
    fs             the switching frequency (Hz): with it, discontinuous conduction is refused instead of answered wrong

    Which diodes conduct in each part of the period is found by the function: the only combination consistent with the
    currents and voltages of the operating point."""
    parts = _check_parts(parts)
    names, nodes = [p[1] for p in parts], {n for p in parts for n in p[2:4]}
    driven, complementary = ([x] if isinstance(x, str) else list(x) for x in (driven, complementary))
    for n in [*driven, *complementary]:
        if n not in names:
            raise ControlError("part_name", name=n)
    asked = output if isinstance(output, (tuple, list)) else [output]
    if len(asked) not in (1, 2) or not all(str(n) in nodes or (len(asked) == 1 and str(n).startswith("i(")) for n in asked):
        raise ControlError("output")
    source = len(driven) == 1 and next(p[0] for p in parts if p[1] == driven[0]) == "V"
    if not source and (duty is None) == (target is None):
        raise ControlError("duty_or_target")
    diodes = [p for p in parts if p[0] == "D"]
    states = [p[1] for p in parts if p[0] == "L"] + [p[1] for p in parts if p[0] == "C"]
    u = np.array([p[4] for p in parts if p[0] == "V"] + [p[5] for p in diodes])
    if len(diodes) > 8:
        raise ControlError("diodes", n=len(diodes))
    subsets = [frozenset(p[1] for i, p in enumerate(diodes) if k >> i & 1) for k in range(2 ** len(diodes))]
    cache = {}

    def position(switches, on):
        key = (tuple(switches), on)
        if key not in cache:
            cache[key] = _position(parts, set(switches) | on)
        return cache[key]

    def consistent(pos, on, x):
        xu = np.concatenate([x, u])
        for p in diodes:
            v = float((pos["node"](p[2]) - pos["node"](p[3])) @ xu)
            i = float(pos["current"][p[1]] @ xu)
            if (i < -1e-6 * max(1.0, float(np.max(np.abs(x), initial=0.0)))) if p[1] in on else (v > p[5] + 1e-6 * max(1.0, abs(v))):
                return False
        return True

    if source:
        for on in subsets:
            pos = position(complementary, on)
            try:
                x = -np.linalg.solve(pos["a"], pos["b"] @ u) if states else np.zeros(0)
            except np.linalg.LinAlgError:
                continue
            if np.all(np.isfinite(x)) and consistent(pos, on, x):
                k, row = [p[1] for p in parts if p[0] == "V"].index(driven[0]), _output_row(pos, output)
                n = len(states)
                point = {"input": float(u[k]), "output": float(row @ np.concatenate([x, u])), "states": dict(zip(states, x.tolist())),
                         "ripple": {}, "on": [sorted(on)]}
                return Plant(pos["a"], pos["b"][:, [k]], row[:n].reshape(1, n), float(row[n + k]), point=point)
        raise ControlError("conduction")

    def solve(d, hint=None):
        """The operating point at the duty cycle d: (x, position 1, position 2, diodes on in each)."""
        pairs = [(one, two) for one in subsets for two in subsets]
        if hint in pairs:
            pairs.remove(hint)
            pairs.insert(0, hint)
        for one, two in pairs:
            p1, p2 = position(driven, one), position(complementary, two)
            a, b = d * p1["a"] + (1 - d) * p2["a"], (d * p1["b"] + (1 - d) * p2["b"]) @ u
            try:
                x = -np.linalg.solve(a, b)
            except np.linalg.LinAlgError:
                continue
            if np.all(np.isfinite(x)) and consistent(p1, one, x) and consistent(p2, two, x):
                return x, p1, p2, one, two
        raise ControlError("conduction")

    def value(d, sol):
        x, p1, p2 = sol[:3]
        return float((d * _output_row(p1, output) + (1 - d) * _output_row(p2, output)) @ np.concatenate([x, u]))
    if duty is not None:
        d = float(duty)
        if not 0 < d < 1:
            raise ControlError("duty")
        sol = solve(d)
    else:
        grid, vals, last = np.linspace(0.02, 0.98, 49), [], None
        for g in grid:
            try:
                s = solve(g, last)
                last = s[3:]
                vals.append(value(g, s))
            except ControlError:
                vals.append(math.nan)
        vals, target = np.array(vals), float(target)
        good = [k for k in range(48) if (vals[k] - target) * (vals[k + 1] - target) <= 0]
        if not good:
            if np.all(np.isnan(vals)):
                raise ControlError("conduction")
            raise ControlError("target", target=target, low=float(np.nanmin(vals)), high=float(np.nanmax(vals)))
        lo, hi, sign = grid[good[0]], grid[good[0] + 1], 1.0 if vals[good[0] + 1] > vals[good[0]] else -1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if sign * (value(mid, solve(mid, last)) - target) < 0 else (lo, mid)
        d = float((lo + hi) / 2)
        sol = solve(d, last)
    x, p1, p2, one, two = sol
    xu, nx = np.concatenate([x, u]), len(states)
    rate = p1["a"] @ x + p1["b"] @ u                          # the ripple: ± rate·D·T/2 around the average
    if fs:
        for sign in (-1, 1):
            edge = np.concatenate([x + sign * rate * d / (2 * float(fs)), u])
            for pos, on in ((p1, one), (p2, two)):
                for p in diodes:
                    if p[1] in on and pos["current"][p[1]] @ edge < 0:
                        raise ControlError("discontinuous", name=p[1])
    a = d * p1["a"] + (1 - d) * p2["a"]
    b = (rate - p2["a"] @ x - p2["b"] @ u).reshape(nx, 1)
    r1, r2 = _output_row(p1, output), _output_row(p2, output)
    c, direct = (d * r1 + (1 - d) * r2)[:nx].reshape(1, nx), float((r1 - r2) @ xu)
    if abs(direct) < 1e-6 * max(1.0, float(np.max(np.abs(xu)))):   # open switches leak: not a path from the duty cycle to the output
        direct = 0.0
    point = {"duty": d, "output": value(d, sol), "states": dict(zip(states, x.tolist())),
             "ripple": dict(zip(states, np.abs(rate * d / float(fs)).tolist())) if fs else {}, "on": [sorted(one), sorted(two)]}
    return Plant(a, b, c, direct, point=point)


class _InnerClosed(Plant):
    """The plant of the outer loop of a cascade (made by cascade()): the input is the reference of the inner loop, which is closed."""

    def __init__(self, inner, plant, after):
        own = inner.plant
        if after is not None:
            if plant is not None or isinstance(own, _InnerClosed):
                raise ControlError("cascade")
            if after.delay:
                raise ControlError("after_delay")
            alone, (own, plant) = own, _in_a_row(own, after)
        if isinstance(own, _InnerClosed) or own.a.shape != plant.a.shape or not (np.allclose(own.a, plant.a, rtol=1e-9) and np.allclose(own.b, plant.b, rtol=1e-9)) \
                or own.delay != plant.delay:
            raise ControlError("cascade")
        self.inner, self.delay = inner, 0.0
        # the small signal of the power stage alone, with an ideal inner loop: (output/duty)/(inner output/duty)
        self.num, self.den = (_trim(plant.num), _trim(own.num)) if after is None else (_trim(after.num), _trim(after.den))
        if not self.den.any():
            raise ControlError("zero_gain", fc=0.0)
        self.point = {**plant.point, "reference": own.point.get("output", 0.0)} if after is None else {**after.point, "reference": alone.point.get("output", 0.0)}
        if inner.Ts:                                          # one sampled plant with two outputs (the oldest delay state may not be used by one)
            f, g, ci = own.sampled(inner.Ts, inner.delay)
            f2, g2, cv = plant.sampled(inner.Ts, inner.delay)
            if len(f2) > len(f):
                f, g, ci = f2, g2, np.pad(ci, ((0, 0), (0, 1)))
            elif len(f) > len(f2):
                cv = np.pad(cv, ((0, 0), (0, 1)))
            di = dv = 0.0
        else:
            f, g, ci, cv, di, dv = own.a, own.b, own.c, plant.c, own.d, plant.d
            wait = inner.delay + own.delay
            if wait:                                          # the delay is before the power stage: the two outputs share it
                p = _realize(*_pade(wait))
                f, g, ci, di2 = _series(p, (own.a, own.b, own.c, own.d))
                _, _, cv, dv2 = _series(p, (own.a, own.b, plant.c, plant.d))
                di, dv = di2, dv2
        self._open = (f, g, ci, cv)
        ac, bc, cc, dc = inner.comp.states(inner.Ts)
        k, n1, n2 = 1 / (1 + dc * di), len(ac), len(f)
        act, act_r = k * np.hstack([cc, -dc * ci]), k * dc    # the actuation, from the states and from the reference
        seen, seen_r = np.hstack([np.zeros((1, n1)), ci]) + di * act, di * act_r
        a = np.zeros((n1 + n2, n1 + n2))
        a[:n1, :n1], a[n1:, n1:] = ac, f
        self.a = a + np.vstack([-bc @ seen, g @ act])
        self.b = np.vstack([bc * (1 - seen_r), g * act_r])
        self.c, self.d = np.hstack([np.zeros((1, n1)), cv]) + dv * act, float(dv * act_r)

    def __mul__(self, other):
        raise ControlError("cascade")

    __rmul__ = __mul__

    @property
    def poles(self):
        return np.roots(self.den)

    def _timing(self, Ts, delay):
        return self.inner.Ts, 0.0                             # the two compensators run in the same sample: the delay is inside

    def _lag(self, f, Ts, delay):
        inside = complex(self.inner(f)[0])
        return super()._lag(f, None, 0.0) + math.degrees(np.angle(inside / (1 + inside)))

    def _top(self):
        return self.inner.margins()["fc"] / 5

    def sampled(self, Ts, delay):
        return self.a, self.b, self.c


def cascade(inner, plant=None, after=None):
    """The plant that the outer loop of a cascade controls: the inner loop closed, exactly as it runs.

    inner   the inner Loop (a current, for instance)
    plant   the outer output, from circuit() with the same parts and the same duty cycle as the inner loop's plant
    after   or, with typed plants, what goes from the inner output to the outer one: in a motor, from the current to the speed

        gid, gvd = (mc.circuit(parts, "S1", out, duty=0.5) for out in ("i(L1)", "out"))
        current = mc.Loop(gid, mc.design(gid, "pi", 5e3, 55, Ts), Ts)
        gvi = mc.cascade(current, gvd)                       # reference of the current -> output voltage
        voltage = mc.Loop(gvi, mc.design(gvi, "pi", 500, 60))

        current = mc.Loop(gia, mc.design(gia, "pi", 500, 60, Ts), Ts)      # a motor: gia = mc.tf("1", "0.5 + 5e-3 s")
        gwi = mc.cascade(current, after=mc.tf("1", "5e-3 s"))              # reference of the current -> speed

    In the digital loop the two compensators run in the same sample, the outer one first; Ts and the delay are the inner loop's.
    num/den are the ones of an ideal inner loop (the textbook's); every calculation uses the real one."""
    if (plant is None) == (after is None):
        raise ControlError("cascade")
    return _InnerClosed(inner, plant, after)


# ------------------------------------------------------------------------------------------------ the compensator
KINDS = {"pi": (1, 0), "type2": (1, 1), "type3": (2, 2), "pid": (2, 1)}   # how many zeros and poles besides the integrator
_NAMES = {"pi": "PI", "type2": "type II", "type3": "type III", "pid": "PID"}


class Compensator:
    """C(s) = (ki/s) (1 + s/wz1)(1 + s/wz2) / ((1 + s/wp1)(1 + s/wp2)), with ki in 1/s and the frequencies in Hz (0: without it).

    The same block as the control library's compensador.py / compensador.c: parameters() are the panel's parameters.
    integrator="backward" is the library's older `pi` module, whose integral adds ki·Ts·error (it only has one zero)."""

    def __init__(self, ki, fz1=0.0, fz2=0.0, fp1=0.0, fp2=0.0, integrator="tustin"):
        for name, v in (("ki", ki), ("fz1", fz1), ("fz2", fz2), ("fp1", fp1), ("fp2", fp2)):
            if not math.isfinite(float(v)) or (float(v) < 0 and name != "ki"):
                raise ControlError("comp_number", name=name)
        self.ki, self.fz1, self.fz2, self.fp1, self.fp2 = (float(v) for v in (ki, fz1, fz2, fp1, fp2))
        self.integrator = integrator
        if self.fz1 and self.fz2 and not (self.fp1 or self.fp2):
            raise ControlError("poles_missing")
        t = lambda f: 1 / (2 * math.pi * f) if f else 0.0
        n1, n2, self._d1, self._d2 = t(self.fz1) + t(self.fz2), t(self.fz1) * t(self.fz2), t(self.fp1) + t(self.fp2), t(self.fp1) * t(self.fp2)
        self._r0, self._r1 = self.ki * (n1 - self._d1), self.ki * (n2 - self._d2)
        self.num = _trim([self.ki * n2, self.ki * n1, self.ki])
        self.den = _trim([self._d2, self._d1, 1.0, 0.0])

    def __repr__(self):
        return f"Compensator({', '.join(f'{k}={v:.6g}' for k, v in self.parameters().items())})"

    def parameters(self):
        """The parameters of the control panel (and of compensador_iniciar)."""
        return {"ki": self.ki, "fz1": self.fz1, "fz2": self.fz2, "fp1": self.fp1, "fp2": self.fp2}

    @property
    def kp(self):
        """The proportional gain of the PI (the `pi` module takes kp and ki)."""
        return self._r0

    def pid(self):
        """kp, ki, kd and the derivative filter's frequency (Hz) of C = kp + ki/s + kd s/(1 + s/wf), for one pole at most."""
        if self._d2:
            raise ControlError("kind", kind="type3", kinds="pi, type2, pid")
        kd = self._r1 - self._r0 * self._d1
        return {"kp": self._r0, "ki": self.ki, "kd": kd, "ff": self.fp1 or self.fp2} if self._d1 else {"kp": self._r0, "ki": self.ki, "kd": 0.0, "ff": 0.0}

    def __call__(self, f, Ts=None):
        """The complex response at the frequencies f (Hz): in s, or as it runs, with the sampling period Ts."""
        w = 2 * np.pi * np.atleast_1d(np.asarray(f, dtype=float))
        if Ts is None:
            s = 1j * w
            return np.polyval(self.num, s) / np.polyval(self.den, s)
        return _response(*self.states(Ts), np.exp(1j * w * Ts))

    def states(self, Ts=None):
        """The compensator as a state-space: in s, or in z, with the coefficients of the library's compensador_iniciar."""
        if Ts is None:
            filt = _realize(_trim([self._r1, self._r0]), _trim([self._d2, self._d1, 1.0]))
            integ = (np.zeros((1, 1)), np.array([[1.0]]), np.array([[self.ki]]), 0.0)
        else:
            e = _library().iniciar(self.ki, self.fz1, self.fz2, self.fp1, self.fp2, Ts, -math.inf, math.inf)
            n = 2 if self._d2 else 1 if self._d1 else 0
            a = np.array([[-e["a1"], 1.0], [-e["a2"], 0.0]])[:n, :n]
            b = np.array([[e["b1"] - e["a1"] * e["b0"]], [e["b2"] - e["a2"] * e["b0"]]])[:n]
            filt = (a, b, np.array([[1.0, 0.0]])[:, :n], e["b0"])
            back = self.integrator == "backward"
            integ = (np.eye(1), np.array([[self.ki * Ts]]), np.array([[1.0]]), self.ki * Ts if back else e["ki_t2"])
        n = len(filt[0])                                      # side by side: the same error goes into both, and the outputs add
        a = np.zeros((n + 1, n + 1))
        a[:n, :n], a[n:, n:] = filt[0], integ[0]
        return a, np.vstack([filt[1], integ[1]]), np.hstack([filt[2], integ[2]]), filt[3] + integ[3]


def from_pid(kp, ki, kd=0.0, ff=0.0):
    """The Compensator equal to kp + ki/s + kd s/(1 + s/(2π ff)): a PI (kd = 0) or a PID with a filter in the derivative."""
    kp, ki, kd, ff = float(kp), float(ki), float(kd), float(ff)
    if not kd:
        return Compensator(ki, ki / (2 * math.pi * kp) if kp else 0.0)
    if ff <= 0:
        raise ControlError("poles_missing")
    t = 1 / (2 * math.pi * ff)
    n1, n2 = (kp + ki * t) / ki, (kp * t + kd) / ki           # 1 + n1 s + n2 s^2
    disc = n1 * n1 - 4 * n2
    if disc < 0:
        raise ControlError("pid_complex")
    big = (n1 + math.sqrt(disc)) / 2
    return Compensator(ki, 1 / (2 * math.pi * big), big / (2 * math.pi * n2), ff)


_lib = []


def _library():
    """The control library's own compensador.py: the step response and the coefficients come from the code that runs."""
    if not _lib:
        _lib.append(_load("_maisim_compensador", HERE.parent / "biblioteca_controle" / "compensador.py"))
    return _lib[0]


# ------------------------------------------------------------------------------------------------ the loop
class Loop:
    """The open loop L = C·G and what closing it gives.

    Ts      the sampling period (s): the digital loop, as it runs. Without it, the analog loop.
    delay   between the sample and the actuation, in seconds. Default: one Ts (the actuation calculated in a sample applies in
            the next one, as in a DSP); zero for the analog loop. The hold (half a Ts more, on average) is already counted."""

    def __init__(self, plant, comp, Ts=None, delay=None):
        Ts, delay = plant._timing(Ts, delay)
        if Ts is not None and not (math.isfinite(float(Ts)) and Ts > 0):
            raise ControlError("fc")
        self.plant, self.comp, self.Ts = plant, comp, None if Ts is None else float(Ts)
        self.delay = (self.Ts or 0.0) if delay is None else float(delay)
        if not (math.isfinite(self.delay) and self.delay >= 0):
            raise ControlError("delay")
        if self.Ts:
            f, g, c = plant.sampled(self.Ts, self.delay)
            self._plant_z = (f, g, c, 0.0)
            block = self._plant_z
        else:
            block = (plant.a, plant.b, plant.c, plant.d)
            wait = self.delay + plant.delay
            if wait:                                          # the poles, the locus and the step need a rational delay
                block = _series(block, _realize(*_pade(wait)))
        self.a, self.b, self.c, self.d = _series(comp.states(self.Ts), block)
        # a plant with a zero at s = 0 (the current of a motor without friction) hides the compensator's integrator: that pole stays
        # at the limit with any gain, and what is controlled does not see it
        self._hidden = len(plant.num) > 1 and plant.num[-1] == 0

    def plant_response(self, f):
        """The plant as the control sees it: with the delay and, in the digital loop, the hold."""
        f = np.atleast_1d(np.asarray(f, dtype=float))
        if self.Ts:
            return _response(*self._plant_z, np.exp(2j * np.pi * f * self.Ts))
        return self.plant(f) * np.exp(-2j * np.pi * f * self.delay)

    def __call__(self, f):
        """L at the frequencies f (Hz)."""
        return self.comp(f, self.Ts) * self.plant_response(f)

    def frequencies(self, n=600):
        """A grid (Hz) that covers the whole response, with more points around each resonance."""
        corners = [abs(p) / (2 * math.pi) for p in [*self.plant.poles, *self.plant.zeros] if abs(p) > 0]
        corners += [x for x in (self.comp.fz1, self.comp.fz2, self.comp.fp1, self.comp.fp2) if x]
        top = 0.5 / self.Ts if self.Ts else 100 * max(corners or [1.0])
        corners = [x for x in corners if x < top] or [top / 100]
        low = min(min(corners) / 30, top / 1e4)
        f = [np.geomspace(low, top, n)]
        for p in [*self.plant.poles, *self.plant.zeros]:
            w = abs(p)
            if w > 0 and abs(p.imag) > 0.1 * w:
                f.append(w / (2 * math.pi) * (1 + max(abs(p.real) / w, 1e-6) * np.sinh(np.linspace(-6, 6, 61))))
        f = np.unique(np.concatenate(f))
        return f[(f >= low) & (f <= top)]

    def poles(self, k=1.0):
        """The closed-loop poles with the gain multiplied by k (in z for the digital loop, in s for the analog one)."""
        return np.linalg.eigvals(self._closed(np.array([float(k)]))[0])

    def _closed(self, k):
        k = np.asarray(k, dtype=float)[:, None, None]
        return self.a - k / (1 + k * self.d) * (self.b @ self.c)

    def _excess(self, poles):
        """How far outside the stable region the worst pole is (negative: stable)."""
        if self._hidden:
            poles = np.delete(poles, np.argmin(np.abs(poles - (1.0 if self.Ts else 0.0))))
        return float(np.max(np.abs(poles)) - 1) if self.Ts else float(np.max(poles.real))

    @property
    def stable(self):
        return self._excess(self.poles()) < 0

    def margins(self):
        """What the loop as it runs has:

        stable               the closed-loop poles say it (the margins only mean something in a stable loop)
        fc, pm               the crossover (Hz) and its phase margin (degrees); with several crossovers, the one closest to -180°
        fg, gm               where the phase crosses -180° (Hz) and how many times the gain can grow (inf: no limit)
        gm_low               how many times the gain can fall before the loop is unstable (0: no limit)
        ms                   the peak of the sensitivity 1/|1 + L|: up to 2 is a robust loop
        crossovers           every (fc, pm)"""
        f = self.frequencies()
        h = self(f)
        cross = []
        for k in np.flatnonzero(np.diff(np.sign(np.abs(h) - 1)) != 0):
            fc = self._refine(f[k], f[k + 1], lambda x: abs(x) - 1)
            if not cross or abs(fc / cross[-1][0] - 1) > 1e-9:
                cross.append((fc, math.degrees(np.angle(self(fc)[0])) % 360 - 180))
        gains = []
        for k in np.flatnonzero((np.diff(np.sign(h.imag)) != 0) & (h.real[:-1] < 0) & (h.real[1:] < 0)):
            fg = self._refine(f[k], f[k + 1], lambda x: x.imag)
            gains.append((fg, 1 / float(abs(self(fg)[0]))))
        if self.Ts:                                           # at half the sampling frequency L is a real number
            end = float(self(0.5 / self.Ts)[0].real)
            if end < 0:
                gains.append((0.5 / self.Ts, -1 / end))
        gains = [g for g in gains if g[1] < 1e9]              # a zero at z = -1 leaves only rounding there (1e-20): no limit
        up, down = [g for g in gains if g[1] > 1], [g[1] for g in gains if g[1] <= 1]
        worst = min(cross, key=lambda c: abs(c[1])) if cross else (math.nan, math.inf)   # the one that passes closest to -1
        first = min(up, key=lambda g: g[1]) if up else (math.nan, math.inf)
        stable = self.stable
        return {"stable": stable, "fc": worst[0], "pm": worst[1], "fg": first[0], "gm": first[1],
                "gm_low": max(down) if down else 0.0, "ms": float(np.max(1 / np.abs(1 + h))), "crossovers": cross}

    def _refine(self, a, b, what):
        """The frequency between a and b where what(L) changes sign: each turn looks at 32 intervals at once."""
        for _ in range(10):
            f = np.geomspace(a, b, 33)
            up = what(self(f)) > 0
            turn = np.flatnonzero(up != up[0])
            if not len(turn):
                break
            a, b = f[turn[0] - 1], f[turn[0]]
        return math.sqrt(a * b)

    def critical_gain(self, most=1e4):
        """The gain multiplier that brings a closed-loop pole to the stability limit (inf: none up to `most`). It comes from the
        poles, without the frequency response: the independent check of the gain margin."""
        ks = np.geomspace(1.0, most, 400)
        out = lambda k: self._excess(self.poles(k)) >= 0
        for a, b in zip(ks[:-1], ks[1:]):
            if out(b):
                if out(a):
                    return 1.0
                for _ in range(60):
                    m = math.sqrt(a * b)
                    a, b = (a, m) if out(m) else (m, b)
                return math.sqrt(a * b)
        return math.inf

    def root_locus(self, most=None, n=300):
        """The closed-loop poles as the gain goes from zero to `most` times the designed one: (k, poles), one column per branch."""
        gm = self.critical_gain()
        most = most or (3 * gm if math.isfinite(gm) else 30.0)
        k = np.unique(np.concatenate([[0.0, 1.0], np.geomspace(1e-4, most, n), np.linspace(0, most, n)]))
        poles = np.linalg.eigvals(self._closed(k))
        view = np.max(np.abs(poles[0])) or 1.0
        for _ in range(6):                                    # finer steps where a branch moves fast (near a breakaway)
            poles = _branches(poles)
            jump = np.max(np.abs(np.diff(poles, axis=0)), axis=1) > 0.02 * view
            if not jump.any() or len(k) > 4000:
                break
            extra = (k[:-1] + k[1:])[jump] / 2
            order = np.argsort(np.concatenate([k, extra]), kind="stable")
            poles = np.concatenate([poles, np.linalg.eigvals(self._closed(extra))])[order]
            k = np.concatenate([k, extra])[order]
        return k, _branches(poles)

    def step(self, size=1.0, time=None, limits=None, start=None):
        """The response to a step of `size` in the reference: (t, y, u). In the digital loop, sample by sample, with the library's
        own compensador.py; `limits` = (lowest, highest) actuation, with its anti-windup, and `start` = (y, u) before the
        step (default: the circuit's operating point, or zero). It is the linear model: large steps in a converter differ."""
        closed = isinstance(self.plant, _InnerClosed)         # the actuation of an outer loop is the reference of the inner one
        point = self.plant.point
        y0, u0 = start if start is not None else (point.get("output", 0.0), point.get("reference", 0.0) if closed else point.get("duty", point.get("input", 0.0)))
        if time is None:
            p = self.poles()
            rate = np.abs(np.log(np.abs(p[np.abs(p) > 1e-6]))) / self.Ts if self.Ts else np.abs(p.real)
            rate = rate[rate > 1e-9 * np.max(rate, initial=0.0)] if len(rate) else rate
            time = 7 / float(np.min(rate)) if len(rate) and self.stable else 50 / max(self.margins()["fc"] or 1.0, 1e-9)
        if not self.Ts:
            t = np.linspace(0, time, 1501)
            a = self.a - self.b @ self.c / (1 + self.d)
            f, g = _hold(a, self.b / (1 + self.d), t[1])
            u_c, u_d = (self.comp.states()[2], self.comp.states()[3])
            x, y, u = np.zeros((len(a), 1)), [], []
            for _ in t:
                yk = float((self.c @ x)[0, 0] + self.d) / (1 + self.d)
                y.append(yk)
                u.append(float((u_c @ x[:u_c.shape[1]])[0, 0]) + u_d * (1 - yk))
                x = f @ x + g
            return t, y0 + size * np.array(y), u0 + size * np.array(u)
        low, high = limits if limits is not None else (-math.inf, math.inf)
        if not low < high:
            raise ControlError("limits")
        n = min(int(math.ceil(time / self.Ts)) + 1, 200_000)
        if closed:
            r = self.step_inside(size, n, (low, high), (y0, u0))
            return r["t"], r["y"], r["reference"]
        f, g, c, _ = self._plant_z
        x, y, u = np.zeros(len(f)), np.empty(n), np.empty(n)
        g, c = g[:, 0], c[0]
        run = _running(self.comp, self.Ts, low, high, u0)
        for k in range(n):
            y[k] = c @ x
            u[k] = run(size - y[k])
            x = f @ x + g * (u[k] - u0)
        return np.arange(n) * self.Ts, y0 + y, u

    def step_inside(self, size=1.0, n=1000, limits=(-math.inf, math.inf), start=None, inner_limits=(-math.inf, math.inf)):
        """The step in the reference of the outer loop of a cascade, with what happens inside, sample by sample: a dict with t, y,
        reference (of the inner loop), inner (its output) and u (its actuation). `limits` are the reference's; `inner_limits`, the
        actuation's. start: (output, reference of the inner loop, actuation), by default the operating point's."""
        if not isinstance(self.plant, _InnerClosed) or not self.Ts:
            raise ControlError("cascade")
        if not (limits[0] < limits[1] and inner_limits[0] < inner_limits[1]):
            raise ControlError("limits")
        point, inside = self.plant.point, self.plant.inner
        y0, i0, *d0 = start if start is not None else (point.get("output", 0.0), point.get("reference", 0.0))
        d0 = d0[0] if d0 else inside.plant.point.get("duty", inside.plant.point.get("input", 0.0))
        f, g, ci, cv = self.plant._open
        g, ci, cv, x, out = g[:, 0], ci[0], cv[0], np.zeros(len(f)), np.empty((4, n))
        outer, inner = _running(self.comp, self.Ts, *limits, i0), _running(inside.comp, self.Ts, *inner_limits, d0)
        for k in range(n):
            y, i = cv @ x, ci @ x
            ref = outer(size - y)
            u = inner(ref - i0 - i)
            x = f @ x + g * (u - d0)
            out[:, k] = y0 + y, ref, i0 + i, u
        return {"t": np.arange(n) * self.Ts, **dict(zip(("y", "reference", "inner", "u"), out))}


def _running(comp, Ts, low, high, start):
    """The library's own module with these gains: a function from the error to the actuation, one sample per call."""
    backward = comp.integrator == "backward"
    lib = _load("_maisim_pi", HERE.parent / "biblioteca_controle" / "pi.py") if backward else _library()
    e = lib.iniciar(comp.kp, comp.ki, Ts, low, high, start) if backward else lib.iniciar(*comp.parameters().values(), Ts, low, high, start)
    return lambda error: lib.passo(e, error)


def _branches(poles):
    """Each column one branch: every pole goes to the nearest one of the next gain (the closest pairs first)."""
    out = poles.astype(complex).copy()
    n = out.shape[1]
    for i in range(1, len(out)):
        dist = np.abs(out[i - 1][:, None] - out[i][None, :])
        best = np.argmin(dist, axis=1)
        if len(set(best.tolist())) == n:
            out[i] = out[i][best]
            continue
        order, row = np.full(n, -1), out[i].copy()
        for flat in np.argsort(dist, axis=None):
            a, b = divmod(int(flat), n)
            if order[a] < 0 and b not in order:
                order[a] = b
        out[i] = row[order]
    return out


# ------------------------------------------------------------------------------------------------ the design
def design(plant, kind, fc, pm, Ts=None, delay=None, fp=None):
    """The compensator that crosses at `fc` (Hz) with a phase margin of `pm` degrees.

    kind    "pi", "type2", "type3" (the K factor: zeros below and poles above the crossover, by the same factor) or "pid" (two
            equal zeros and the filter a decade above)
    fp      the poles' frequency (Hz), above the crossover, instead of the one above. The zeros then go where the margin asks: the higher
            the poles, the higher the zeros and ki (a faster return after a disturbance), and the more the noise is amplified.
    A plant with a negative gain gets a negative ki.
    Ts, delay  as in Loop. With Ts the margin asked for is the one of the digital loop, exactly: the hold, the delay and the
            conversion of the compensator to z are inside the calculation, and no pole goes above 0.4/Ts."""
    if kind not in KINDS:
        raise ControlError("kind", kind=kind, kinds=", ".join(KINDS))
    Ts, delay = plant._timing(Ts, delay)
    fc, pm = float(fc), float(pm)
    if not (math.isfinite(fc) and fc > 0):
        raise ControlError("fc")
    if not 0 < pm < 180:
        raise ControlError("pm")
    if Ts and fc >= 0.5 / Ts:
        raise ControlError("fc_nyquist", fc=fc, nyq=0.5 / Ts)
    nz, np_ = KINDS[kind]
    if fp is not None and not (math.isfinite(float(fp)) and fp > fc):
        raise ControlError("fp", fc=fc)
    asked, nyquist = fp, 0.4 / Ts if Ts else math.inf
    seen = Loop(plant, Compensator(1.0), Ts, delay).plant_response(fc)[0] * _sign(plant)
    if abs(seen) == 0:
        raise ControlError("zero_gain", fc=fc)
    angle, lag = math.degrees(np.angle(seen)), plant._lag(fc, Ts, (Ts or 0.0) if delay is None else float(delay))
    angle += 360 * round((lag - angle) / 360)                 # a plant 340 degrees behind is not one 20 degrees ahead
    ratio, comp = 1.0 + 0j, None                              # C in z over C in s at fc: converges in a few turns
    for _ in range(60):
        lead = pm - 90 - angle - math.degrees(np.angle(ratio))   # over the -90° of the integrator
        if lead <= 0:
            raise ControlError("phase_low", fc=fc, pm=pm, need=-lead)
        most = 90.0 * nz
        fp = 0.0
        if np_:
            fp = float(asked) if asked else 10 * fc if kind == "pid" else fc * _k_factor(min(lead, most - 1e-3), nz)
            fp = max(min(fp, nyquist), fc * 1.0001)
        zero = (lead + np_ * math.degrees(math.atan2(fc, fp) if fp else 0.0)) / nz
        if not 0 < zero < 89.9:
            raise ControlError("phase", kind=_NAMES[kind], pm=pm, fc=fc, need=lead, most=most, hint=_hint(kind, lead))
        fz = fc / math.tan(math.radians(zero))
        new = Compensator(1.0, fz, fz if nz == 2 else 0.0, fp, fp if np_ == 2 else 0.0)
        before = ratio
        if Ts:
            ratio = complex(new(fc, Ts)[0] / new(fc)[0])
        comp = Compensator(_sign(plant) / abs(new(fc)[0] * seen * ratio), new.fz1, new.fz2, new.fp1, new.fp2)
        if abs(ratio - before) < 1e-13:
            break
    return comp


def _sign(plant):
    """-1 for a plant whose output falls when the actuation rises (a buck-boost measured to ground): ki is then negative."""
    return -1.0 if float(plant.num[-1]) * next((d for d in reversed([float(x) for x in plant.den]) if d), 1.0) < 0 else 1.0


def _k_factor(lead, nz):
    """How far above (and below) the crossover the poles (and the zeros) go to give this lead."""
    return math.tan(math.radians(lead / (2 * nz) + 45))


def _hint(kind, lead):
    if kind in ("pi", "type2") and lead < 175:
        return "Use a type III, or lower the crossover or the margin."
    return "Lower the crossover or the margin."


def suggest(plant, Ts=None, delay=None, pm=60.0, gm=2.0, ms=2.0, kinds=("pi", "type2", "type3")):
    """The compensator that best rejects disturbances within the margins: [(kind, comp, margins)…], the first being the
    recommended one, the simplest that gets close to the best.

    The criterion is the largest ki: after a load or supply step, the integral of the error is proportional to 1/ki. Every candidate
    is checked in the loop as it runs: stable, the phase margin at every crossover, `gm` times the gain both ways and a
    sensitivity peak of up to `ms`. The crossover stays below a tenth of the sampling frequency and a third of a
    right-half-plane zero, where the averaged model is good, and below a fifth of the inner loop's, in a cascade.

    A plant that alone has more phase than `pm` asks for (a resistive load seen by a current loop) gets a larger margin: the
    first, in steps of 5 degrees up to 120, that a compensator can give. The margin used is the "pm" of the result."""
    Ts, delay = plant._timing(Ts, delay)
    corners = [abs(p) / (2 * math.pi) for p in [*plant.poles, *plant.zeros] if abs(p) > 0]
    top = min(0.1 / Ts if Ts else 10 * max(corners or [1.0]), plant._top())
    wait = plant.delay + (delay if delay is not None else Ts or 0.0)
    if wait:
        top = min(top, 0.15 / wait)
    for z in plant.zeros:
        if z.real > 0:
            top = min(top, abs(z) / (2 * math.pi) / 3)
    low = min([top / 1e3] + [c / 30 for c in corners])
    found, spare = _candidates(plant, Ts, delay, pm, gm, ms, kinds, top, low)
    more = pm
    while not found and spare and more < 120:                 # every refusal was for having phase to spare
        more = min(120.0, 5.0 * math.floor(more / 5 + 1))
        found, spare = _candidates(plant, Ts, delay, more, gm, ms, kinds, top, low)
    if not found:
        if spare:                                             # still to spare: the reason of `design`, not "lower the margin"
            design(plant, kinds[0], top, more, Ts, delay)
        raise ControlError("no_design", pm=pm)
    best = max(abs(c.ki) for _, c, _ in found)
    pick = next(x for x in found if abs(x[1].ki) >= 0.7 * best)    # the kinds go from the simplest to the largest
    return [pick] + sorted((x for x in found if x is not pick), key=lambda x: -abs(x[1].ki))


def _candidates(plant, Ts, delay, pm, gm, ms, kinds, top, low):
    """The best of each kind for this margin, and whether every design was refused for the plant having phase to spare."""
    found, spare = [], True
    for kind in kinds:
        good = []
        for fc in np.geomspace(top, low, 40):
            for fp in (None, 4 * fc, 16 * fc) if KINDS[kind][1] else (None,):
                try:
                    comp = design(plant, kind, fc, pm, Ts, delay, fp)
                except ControlError as e:
                    spare = spare and e.key == "phase_low"
                    continue
                spare = False
                if good and abs(comp.ki) <= abs(good[-1][1].ki):        # no better than the one that already passed
                    continue
                m = Loop(plant, comp, Ts, delay).margins()
                if m["stable"] and m["pm"] > pm - 0.5 and m["gm"] >= gm and m["gm_low"] <= 1 / gm and m["ms"] <= ms:
                    good.append((kind, comp, m))
        found += good[-1:]
    return found, spare


# ------------------------------------------------------------------------------------------------ the figure
def plot(loop, path, step=1.0, limits=None, title=""):
    """Bode (magnitude and phase, with the margins), root locus and step response in one image, saved to `path` (.png, .svg
    or .pdf; a relative path goes to the script's folder). Returns the path."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt
    ink, soft, grid, main, alt, bad = "#1f2430", "#667085", "#e4e7ec", "#6d28d9", "#0f766e", "#b91c1c"
    m, f = loop.margins(), loop.frequencies()
    f = f[:-1] if loop.Ts else f                              # at half the sampling frequency the gain may be zero
    h, hp = loop(f), loop.plant_response(f)
    style = {"font.size": 9, "axes.edgecolor": grid, "axes.labelcolor": soft, "xtick.color": soft, "ytick.color": soft,
             "axes.grid": True, "grid.color": grid, "grid.linewidth": 0.6, "axes.titlesize": 9.5, "axes.titleweight": "bold",
             "axes.titlelocation": "left", "axes.titlecolor": ink, "axes.axisbelow": True}
    with plt.rc_context(style):
        fig, ax = plt.subplots(2, 2, figsize=(10, 6.6), constrained_layout=True)
        mag, loc, pha, st = ax[0, 0], ax[0, 1], ax[1, 0], ax[1, 1]
        db = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-300))
        deg = lambda x: np.degrees(np.unwrap(np.angle(x)))
        phase, plant_phase = deg(h), deg(hp)
        box, shift = {"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.85}, 0.0
        if m["crossovers"]:                                   # the phase drawn so that the margin is read from -180°
            at = float(np.interp(math.log(m["fc"]), np.log(f), phase))
            shift = 360 * round((m["pm"] - 180 - at) / 360)
        plant_phase += 360 * round((phase[0] + shift + 90 - plant_phase[0]) / 360)
        mag.semilogx(f, db(hp), color=soft, lw=1.2, label="plant G")
        mag.semilogx(f, db(h), color=main, lw=2, label="loop L = C·G")
        mag.axhline(0, color=ink, lw=0.8)
        pha.semilogx(f, plant_phase, color=soft, lw=1.2)
        pha.semilogx(f, phase + shift, color=main, lw=2)
        pha.axhline(-180, color=ink, lw=0.8)
        if m["crossovers"]:
            pha.plot([m["fc"]] * 2, [-180, m["pm"] - 180], color=alt, lw=2.5, solid_capstyle="butt")
            pha.annotate(f"{m['pm']:.1f}° at {_hz(m['fc'])}", (m["fc"], m["pm"] / 2 - 180), xytext=(6, 0), textcoords="offset points", color=ink, va="center", bbox=box)
        if math.isfinite(m["gm"]):
            mag.plot([m["fg"]] * 2, [0, -20 * math.log10(m["gm"])], color=alt, lw=2.5, solid_capstyle="butt")
            mag.annotate(f"{m['gm']:.2f} times ({20 * math.log10(m['gm']):.1f} dB)", (m["fg"], -10 * math.log10(m["gm"])), xytext=(-6, 0),
                         textcoords="offset points", color=ink, va="center", ha="right", bbox=box)
        shown = np.concatenate([db(h), db(hp)])
        mag.set_ylim(max(np.min(shown), -80) - 5, np.max(shown) + 8)
        pha.set_ylim(max(min(np.min(phase + shift), np.min(plant_phase)), -450) - 10, max(np.max(phase + shift), np.max(plant_phase), -90) + 15)
        mag.set_title("Gain (dB)"), pha.set_title("Phase (degrees)"), pha.set_xlabel("frequency (Hz)")
        mag.legend(frameon=False, labelcolor=ink, loc="lower left")
        k, r = loop.root_locus()
        for j in range(r.shape[1]):
            loc.plot(r[:, j].real, r[:, j].imag, color=main, lw=1.4)
        now = loop.poles()
        loc.plot(r[0].real, r[0].imag, "x", color=soft, ms=7)
        loc.plot(now.real, now.imag, "s", color=alt if m["stable"] else bad, ms=6)
        if loop.Ts:
            a = np.linspace(0, 2 * np.pi, 400)
            loc.plot(np.cos(a), np.sin(a), color=ink, lw=0.8)
            loc.set_xlim(-1.75, 1.75), loc.set_ylim(-1.15, 1.15), loc.set_aspect("equal")
        else:
            loc.axvline(0, color=ink, lw=0.8)
            far = 1.6 * max(np.max(np.abs(now)), 1e-9)
            loc.set_xlim(-far, 0.5 * far), loc.set_ylim(-far, far)
        loc.set_title(f"Root locus in {'z' if loop.Ts else 's'} (squares: the poles with this gain)")
        t, y, _ = loop.step(step, limits=limits)
        unit, k = (1e3, "ms") if t[-1] < 1 else (1, "s")
        (st.step if loop.Ts else st.plot)(t * unit, y, color=main, lw=2, **({"where": "post"} if loop.Ts else {}))
        st.axhline(y[0] + step, color=soft, lw=1, ls="--")
        st.set_title("Step response"), st.set_xlabel(f"time ({k})")
        if title:
            fig.suptitle(title, color=ink, fontsize=11, x=0.01, ha="left")
        fig.savefig(path, dpi=150)
        plt.close(fig)
    return path


def _hz(f):
    return f"{f / 1e3:.3g} kHz" if f >= 1e3 else f"{f:.3g} Hz"
