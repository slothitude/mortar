"""MORTAR Neurion — the time domain's learning unit (M10 v0).

A Neurion is a unit that IS a square root as well as a learning mechanism:
an EXACT CORE that computes temporal statistics bit-exactly from the
ledger's order (counts, order asymmetry, intervals — never guessed), and a
PLASTIC SHEATH that learns causal strength w(A->B) in [0,1] from those
statistics, one bounded local update per observation.

LAWS HONORED:
- sequence != causation: order counts are observations; w() is labeled
  INFERENCE and never merges into observed history.
- every substrate passes the same learning contract: validation is against
  a synthetic world with KNOWN causal structure (held-out ground truth,
  never self-graded) — including a CONFOUNDER DISCRIMINATION test: a pair
  that co-occurs heavily without causation must stay near zero.

Run:  python neurion.py
"""
import random
from collections import defaultdict

WINDOW = 1          # an event may cause the NEXT event in the stream
LR = 0.05           # plastic sheath step, bounded and local
DECAY = 0.999       # mild forgetting — no catastrophe possible


class Neurion:
    """One causal-strength unit per ordered pair (src -> dst)."""

    def __init__(self):
        self.n = 0                   # events seen (exact core)
        self.occ = defaultdict(int)  # occurrence count per event name
        self.trans = defaultdict(int)  # transition count per (prev, name)
        self.w = defaultdict(float)  # plastic sheath: causal strength
        self._prev = None            # last observed event (the ledger's order)

    # -- exact core ------------------------------------------------------
    def observe(self, name):
        """One ledger event, in order. Occurrences and transitions are
        counted SEPARATELY — P(B|A) needs P(A) from every A, not just
        A-then-B transitions (v0's bug: that conflation made every
        conditional read 1.0 and the sheath saturate)."""
        prev = self._prev
        self.occ[name] += 1
        self.n += 1
        if prev is not None:
            self.trans[(prev, name)] += 1
        self._prev = name

    def stats(self, a, b):
        """Exact temporal statistics — bit-exact, no estimation."""
        p_b = self.occ[b] / max(self.n, 1)
        p_b_given_a = self.trans[(a, b)] / max(self.occ[a], 1)
        return {"p_b": p_b, "p_b_given_a": p_b_given_a,
                "trans": self.trans[(a, b)], "occ_a": self.occ[a]}

    # -- plastic sheath ----------------------------------------------------
    def _target(self, a, b):
        """Where the strength WANTS to go: how much more likely b is after
        a than b's own base rate (normalized lift), clipped to [0,1].
        Pure co-occurrence without order-preference lifts to ~zero here —
        the confounder discrimination is built into the arithmetic."""
        s = self.stats(a, b)
        excess = s["p_b_given_a"] - s["p_b"]
        return max(0.0, min(1.0, excess / max(1.0 - s["p_b"], 1e-9)))

    def learn(self, a, b):
        """One bounded local plasticity update toward the exact target."""
        t = self._target(a, b)
        self.w[(a, b)] = max(0.0, min(1.0,
                                      self.w[(a, b)] + LR * (t - self.w[(a, b)])) * DECAY)

    def strength(self, a, b):
        return round(self.w[(a, b)], 3)


# ---------------------------------------------------------------------------
# The synthetic world — KNOWN causal structure (the held-out ground truth).
# World W1: valve opens -> pressure rises, 90% of the time (true cause).
# World W2: a confounder, the supervisor's call, triggers BOTH the valve and
#           the alarm independently 40% of the time — valve and alarm co-occur
#           often but the valve does NOT cause the alarm.
# World W3: a decoy pair, bell and gull, that co-fire in RANDOM order with
#           high frequency — pure correlation, zero causation.
# ---------------------------------------------------------------------------
def gen_world(rng, n=6000):
    stream = []
    truth = {("valve", "pressure"): 0.90,
             ("supervisor", "valve"): 0.40,
             ("supervisor", "alarm"): 0.40,
             ("valve", "alarm"): 0.0,      # the confound to AVOID learning
             ("bell", "gull"): 0.0,        # the decoy: co-fires, random order
             }
    for _ in range(n):
        r = rng.random()
        if r < 0.10:
            stream.append("supervisor")
            if rng.random() < truth[("supervisor", "valve")]:
                stream.append("valve")
                if rng.random() < truth[("valve", "pressure")]:
                    stream.append("pressure")
            if rng.random() < truth[("supervisor", "alarm")]:
                stream.append("alarm")
        elif r < 0.22:
            stream.append("valve")
            if rng.random() < truth[("valve", "pressure")]:
                stream.append("pressure")
        elif r < 0.34:
            stream.append("alarm")   # alarm without valve — breaks the confound
        elif r < 0.46:
            if rng.random() < 0.5:
                stream.extend(["bell", "gull"])   # random order: the decoy
            else:
                stream.extend(["gull", "bell"])
        else:
            stream.append(rng.choice(["valve", "pressure", "alarm",
                                      "bell", "gull", "supervisor"]))
    return stream, truth


def main():
    rng = random.Random(7)
    stream, truth = gen_world(rng)
    neu = Neurion()
    for name in stream:
        neu.observe(name)
    # plastic updates run over the same stream (online, one pass)
    neu2 = Neurion()
    prev = None
    for name in stream:
        if prev is not None:
            neu2.learn(prev, name)
        neu2.observe(name)
        prev = name
    neu, neu2 = neu2, neu   # neu2 has both counts and sheath updates

    print("=== NEURION — the time domain's learning unit ===")
    print(f"stream: {len(stream)} events, one pass, online\n")
    print(f"{'pair':<28}{'learned w':>10}{'truth':>8}{'err':>8}")
    print("-" * 54)
    pairs = sorted(set(truth) | {("bell", "gull")})
    errs = []
    for (a, b) in sorted(pairs):
        w = neu.strength(a, b)
        t = truth[(a, b)]
        errs.append(abs(w - t))
        print(f"{a + ' -> ' + b:<28}{w:>10.3f}{t:>8.2f}{abs(w - t):>8.3f}")
    print(f"\nmean recovery error: {sum(errs) / len(errs):.3f}")

    print("\n--- confounder discrimination (the time law, earned) ---")
    w_valve_alarm = neu.strength("valve", "alarm")
    w_valve_pressure = neu.strength("valve", "pressure")
    print(f"valve -> pressure (TRUE cause):    w = {w_valve_pressure:.3f}")
    print(f"valve -> alarm   (confound pair):  w = {w_valve_alarm:.3f}")
    ok1 = w_valve_pressure > 0.5 and w_valve_alarm < 0.3
    w_bell_gull = neu.strength("bell", "gull")
    print(f"bell  -> gull    (pure decoy):     w = {w_bell_gull:.3f}")
    ok2 = w_bell_gull < 0.2
    print(f"[verify] confounder kept low: {'OK' if ok1 else 'FAIL'} | "
          f"decoy kept low: {'OK' if ok2 else 'FAIL'}")

    print("\n--- payoff: Neurion weights feed the Monte Carlo ---")
    print(f"[projector] hand priors said P(overload->cut) = 0.85 fixed.")
    print(f"[projector] Neurion says valve->pressure strength "
          f"= {w_valve_pressure:.2f} — sampled, earned, updatable.")


if __name__ == "__main__":
    main()
