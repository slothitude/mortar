"""MORTAR Neurion — INTERVENTION tier: the do-operator (M10 v0).

The gap this closes
-------------------
The observational tier (neurion.py) scores the decoy pair bell -> gull at
w ~= 0.26: predictively real, causally false. bell and gull co-fire in
random order, so P(gull | bell-adjacent) beats gull's base rate and the
plastic sheath lifts. Only a do-operator separates causation from
prediction: FORCE A to happen — do(A) — independent of the world's natural
causes, and ask whether B's distribution shifts.

    do(A): press the button. A occurs with probability 1. The rest of the
    world — its confounders, its other mechanisms — runs exactly as
    before. A's own downstream mechanism stays intact: do(valve) still
    raises pressure, because valve really does cause pressure.

    causal effect (ATE) = P(target | do(A)) - P(target)   [natural rate]

If a hidden confounder drives BOTH A and B (both follow E), forcing A
changes nothing about B -> effect ~= 0, the causal weight collapses.
If A truly causes B, forcing A raises B -> the weight survives.
The observational adjacency P(target | A-adjacent) is reported alongside
so the lie is visible: the decoy lifts observationally (~+0.24) and
collapses interventionally (~0).

LAWS:
- interventional evidence is typed INTERVENTION — a new entry type
  alongside observation and inference; it lives in its own structure and
  is logged with its type. It never merges into observed history.
- the observational ledger (occurrence/transition counts, fed ONLY by
  neurion.Neurion.observe) is NEVER modified by this tier; the verify
  block proves it bit-exact.
- deterministic seeds only (SEED_* constants; no entropy anywhere).

Run:  python intervention.py
"""
import random

import neurion  # the observational tier — imported read-only, never modified

# -- deterministic seeds ----------------------------------------------------
SEED_OBS = 7         # the observational world (same seed as neurion.main)
SEED_DO_VALVE = 11   # the do(valve) world
SEED_DO_BELL = 13    # the do(bell) world

# The world's truth values, taken from neurion.gen_world's OWN return so the
# interventional twin cannot drift from the observational ground truth.
_, TRUTH = neurion.gen_world(random.Random(0), 1)

# Branch cutoffs of neurion.gen_world, replicated verbatim — they are inline
# constants there, not part of its returned truth dict (documented, not guessed).
P_SUPERVISOR = 0.10   # r < 0.10: supervisor step (the confounder)
P_VALVE_STEP = 0.22   # r < 0.22: free valve step
P_ALARM_STEP = 0.34   # r < 0.34: alarm without valve — breaks the confound
P_PAIR_STEP = 0.46    # r < 0.46: bell/gull decoy pair
P_PAIR_ORDER = 0.50   # coin: which of bell/gull fires first (random order)
TAIL = ["valve", "pressure", "alarm", "bell", "gull", "supervisor"]


def gen_world_intervention(rng, n, do_event):
    """Interventional twin of neurion.gen_world.

    Same world, same truth values (imported from gen_world's own return),
    one addition: every step BEGINS with do_event forced — the button is
    pressed, A occurs with probability 1. do_event's own downstream
    mechanism fires as usual (a forced valve still raises pressure 90% of
    the time). Everything else — the supervisor confounder, the decoy
    pair, the random tail — runs at exactly its natural rates.
    """
    stream = []
    for _ in range(n):
        stream.append(do_event)                       # do(A)
        if do_event == "valve" and rng.random() < TRUTH[("valve", "pressure")]:
            stream.append("pressure")                 # the forced valve's own effect
        r = rng.random()
        if r < P_SUPERVISOR:
            stream.append("supervisor")
            if rng.random() < TRUTH[("supervisor", "valve")]:
                stream.append("valve")
                if rng.random() < TRUTH[("valve", "pressure")]:
                    stream.append("pressure")
            if rng.random() < TRUTH[("supervisor", "alarm")]:
                stream.append("alarm")
        elif r < P_VALVE_STEP:
            stream.append("valve")
            if rng.random() < TRUTH[("valve", "pressure")]:
                stream.append("pressure")
        elif r < P_ALARM_STEP:
            stream.append("alarm")                    # alarm without valve
        elif r < P_PAIR_STEP:
            if rng.random() < P_PAIR_ORDER:
                stream.extend(["bell", "gull"])       # random order: the decoy
            else:
                stream.extend(["gull", "bell"])
        else:
            stream.append(rng.choice(TAIL))
    return stream, TRUTH


def intervene(stream_generator, do_event, target, n_do=3000, *,
              do_generator=None, seed):
    """Run the do-operator on a world and return one INTERVENTION entry.

    stream_generator: callable (rng, n) -> (stream, truth), like
        neurion.gen_world — the OBSERVATIONAL world.
    do_generator:     callable (rng, n, do_event) -> (stream, truth), the
        interventional twin (gen_world_intervention for this world). A
        plain stream generator cannot be do-ified from outside, so it is
        required (or supplied as a `do_variant` attribute).
    seed:             deterministic seed; the interventional pass uses it,
        the natural-world pass uses the fixed SEED_OBS (one canonical
        observational world; its first n_do events are a prefix of the
        seed-7 stream the demo learns on).

    The entry (typed INTERVENTION):
        p_do            P(target | A-adjacent) measured in the do-world —
                        every A is forced or natural, mechanisms intact
        p_natural       P(target) in the natural world — no intervention
        p_obs_adjacent  P(target | A-adjacent) in the natural world — what
                        observational lift keys on
        effect          p_do - p_natural  — the ATE, i.e. the causal weight
        obs_lift        p_obs_adjacent - p_natural — the observational lift
                        (can lie: it cannot tell cause from confounder)
    """
    if do_generator is None:
        do_generator = getattr(stream_generator, "do_variant", None)
    if do_generator is None:
        raise ValueError("pass do_generator=(rng, n, do_event) -> stream")

    # -- the natural world: the untouched observational ledger --------------
    obs_stream, _ = stream_generator(random.Random(SEED_OBS), n_do)
    obs_core = neurion.Neurion()          # exact core only: counts, no sheath
    for name in obs_stream:
        obs_core.observe(name)
    s_nat = obs_core.stats(do_event, target)
    p_natural, p_obs_adjacent = s_nat["p_b"], s_nat["p_b_given_a"]

    # -- the interventional world: do(A) every step --------------------------
    do_stream, _ = do_generator(random.Random(seed), n_do, do_event)
    do_core = neurion.Neurion()
    for name in do_stream:
        do_core.observe(name)
    p_do = do_core.stats(do_event, target)["p_b_given_a"]

    return {"type": "INTERVENTION", "do": do_event, "target": target,
            "p_do": p_do, "p_natural": p_natural,
            "p_obs_adjacent": p_obs_adjacent,
            "effect": p_do - p_natural, "obs_lift": p_obs_adjacent - p_natural,
            "n_do": n_do, "seed": seed}


class InterventionalNeurion(neurion.Neurion):
    """Neurion whose plastic sheath prefers INTERVENTION over observation.

    Same exact core (observe/stats) and same bounded sheath update as the
    parent. One change: _target() aims at the ATE from interventional
    evidence when it exists for the pair (a, b); pairs without evidence
    keep the parent's observational lift — the tier is additive, not a
    replacement.

    The observational ledger (occ/trans, fed only by observe()) is never
    touched by interventions: they live in self.interventions and are
    logged as typed INTERVENTION entries in self.entry_log.
    """

    def __init__(self):
        super().__init__()
        self.interventions = {}   # (a, b) -> typed INTERVENTION entry
        self.entry_log = []       # typed entries (new type alongside obs/inf)

    def record_intervention(self, entry):
        """Store one typed INTERVENTION entry as sheath evidence."""
        if entry.get("type") != "INTERVENTION":
            raise ValueError("only typed INTERVENTION entries are recorded")
        self.interventions[(entry["do"], entry["target"])] = entry
        self.entry_log.append(entry)

    def _target(self, a, b):
        ev = self.interventions.get((a, b))
        if ev is not None:
            # causal weight = average treatment effect, clipped to [0,1].
            # A confounder-driven pair scores <= 0 and clips to 0 — the
            # decoy cannot lift on interventional evidence.
            return max(0.0, min(1.0, ev["effect"]))
        return super()._target(a, b)


def _counts(neu):
    """Ledger content, zero-defaultdict artifacts stripped (the parent's
    stats() inserts zeros on reads; content equality is what the law needs)."""
    return ({k: v for k, v in neu.occ.items() if v},
            {k: v for k, v in neu.trans.items() if v})


def main():
    rng = random.Random(SEED_OBS)
    stream, truth = neurion.gen_world(rng, 6000)

    # the untouched exact core — the ledger the law protects
    ledger = neurion.Neurion()
    for name in stream:
        ledger.observe(name)

    # BEFORE: one-pass observational learning (same loop as neurion.main)
    neu = InterventionalNeurion()
    prev = None
    for name in stream:
        if prev is not None:
            neu.learn(prev, name)
        neu.observe(name)
        prev = name
    before = dict(neu.w)

    print("=== NEURION INTERVENTION - the do-operator ===")
    print(f"observational world: {len(stream)} events, seed {SEED_OBS}\n")

    # the two interventions (deterministic, separately seeded)
    eff_valve = intervene(neurion.gen_world, "valve", "pressure", n_do=3000,
                          do_generator=gen_world_intervention, seed=SEED_DO_VALVE)
    eff_bell = intervene(neurion.gen_world, "bell", "gull", n_do=3000,
                         do_generator=gen_world_intervention, seed=SEED_DO_BELL)

    print("--- do-operator: P(target | do(A)) vs the natural world (n=3000 each) ---")
    print(f"{'pair':<20}{'P(t|do A)':>10}{'P(t) nat':>10}{'CAUSAL EFFECT':>15}"
          f"{'P(t|A-adj obs)':>16}{'obs lift':>10}")
    print("-" * 81)
    for e in (eff_valve, eff_bell):
        pair = f"{e['do']} -> {e['target']}"
        print(f"{pair:<20}{e['p_do']:>10.3f}{e['p_natural']:>10.3f}"
              f"{e['effect']:>+15.3f}{e['p_obs_adjacent']:>16.3f}"
              f"{e['obs_lift']:>+10.3f}")
    print()
    print(f"valve->pressure: causal effect {eff_valve['effect']:+.3f} - HIGH: "
          f"forcing the valve raises pressure far above its natural rate. TRUE CAUSE.")
    print(f"bell->gull:      causal effect {eff_bell['effect']:+.3f} - ~0: gull follows "
          f"forced bells at exactly its natural rate. DECOY COLLAPSES.")
    print(f"  (the decoy's observational adjacency {eff_bell['p_obs_adjacent']:.3f} "
          f"lifts {eff_bell['obs_lift']:+.3f} - pure co-firing, causally empty)")

    # AFTER: record the INTERVENTION entries, re-aim the sheath on the SAME
    # frozen ledger — observe() is NOT called again, the ledger cannot move.
    for e in (eff_valve, eff_bell):
        neu.record_intervention(e)
    prev = None
    for name in stream:
        if prev is not None:
            neu.learn(prev, name)
        prev = name
    after = dict(neu.w)

    print("\n--- Neurion before/after: observational lift vs INTERVENTION ---")
    print(f"{'pair':<20}{'truth':>7}{'w before':>11}{'w after':>9}   (evidence)")
    print("-" * 70)
    show = [("valve", "pressure"), ("bell", "gull")]
    for (a, b) in show:
        ev = "INTERVENTION" if (a, b) in neu.interventions else "observation"
        print(f"{a + ' -> ' + b:<20}{truth[(a, b)]:>7.2f}"
              f"{before[(a, b)]:>11.3f}{after[(a, b)]:>9.3f}   ({ev})")
    w_va = after[("valve", "alarm")]
    print(f"{'valve -> alarm':<20}{truth[('valve', 'alarm')]:>7.2f}"
          f"{before[('valve', 'alarm')]:>11.3f}{w_va:>9.3f}   (confounder, untouched)")

    print("\n--- ledger law: the observational ledger is never modified ---")
    occ_ok = _counts(neu)[0] == _counts(ledger)[0]
    trans_ok = _counts(neu)[1] == _counts(ledger)[1]
    print(f"[verify] occurrences bit-exact:  {'OK' if occ_ok else 'FAIL'}  "
          f"({sum(neu.occ.values())} events)")
    print(f"[verify] transitions bit-exact:  {'OK' if trans_ok else 'FAIL'}  "
          f"({sum(neu.trans.values())} transitions)")
    print(f"[verify] entry log: {len(neu.entry_log)} INTERVENTION entries typed and logged; "
          f"observed history untouched")

    # the verdict
    ok = (eff_valve["effect"] > 0.4 and abs(eff_bell["effect"]) < 0.05
          and before[("bell", "gull")] > 0.15 and after[("bell", "gull")] < 0.05
          and after[("valve", "pressure")] > 0.5 and occ_ok and trans_ok)
    print(f"\n[verify] do-operator closes the decoy gap: "
          f"{'OK' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
