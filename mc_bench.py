"""MORTAR Monte Carlo projector - Tier-1 machinery benchmark (mc_bench.py).

The benchmark audits the MACHINERY of mc.Projection, not its truth: is the
sampler deterministic, is P monotone in a condition probability, are fired
trials sound against the real graph, do the degenerate bounds collapse
exactly, and does the projector stay silent where the graph cannot reach.

Method notes (all substitutions are done WITHOUT editing mc.py):
  * MONOTONICITY - a Projection subclass overrides _p_of and returns the
    override for exactly ONE edge (matched by src/dst/rel), delegating to
    mc's own rule for every other condition. The chosen edge,
    solar.charge controller -supplies-> solar.appliance priority, sits on
    the winning path (and the runner-up), so it gates both worlds.
  * PATH SOUNDNESS - the trial loop of Projection.run is replayed verbatim
    against a fresh Projection with the same seed, recording every roll
    (path index, edge, uniform, p). Fidelity of the replay is itself
    verified: its fired count must equal mc's own run() on the same seed.
    Then 500 fired trials are audited: every path edge is a real
    relationships.EDGES tuple, the chain is connected, and each roll held
    (u < p) with the earlier-path failures consistent with first_fail.
  * DEGENERATE COLLAPSE - a Projection subclass forces _p_of to a constant
    for EVERY condition: 1.0 must fire all trials, 0.0 must fire none.

Run:  python mc_bench.py     # exit 0 only if all five tests pass
"""
import sys
from collections import Counter

import mc
import mortar  # noqa: F401  (imported transitively by mc; kept explicit)
from relationships import WorldGraph, EDGES, _n

BASELINE_Q = ("why does my solar battery stop charging when I connect "
              "another appliance?")
SEED = 42
N_MAIN = 3000
N_AUDIT_RUN = 1000   # replay window; >=500 fired trials expected at ~0.70
N_AUDITED = 500
N_DEGENERATE = 1000
MONO_PS = (0.3, 0.5, 0.7, 0.9)
SILENCE_Q = "why is the moon cheese?"

results = []  # (name, ok, lines)


# ---------------------------------------------------------------------------
# Substitutions - subclasses only; mc.py is never touched.
# ---------------------------------------------------------------------------
class SingleEdgeProjection(mc.Projection):
    """mc.Projection with ONE edge's probability substituted."""

    def __init__(self, question, graph, target_key, forced_p, n, seed):
        super().__init__(question, graph, n=n, seed=seed)
        self.target_key, self.forced_p = target_key, forced_p

    def _p_of(self, edge, nouns):
        key = (edge.src, edge.dst, edge.rel)
        if key == self.target_key:
            return (self.forced_p, "bench-patched")
        return super()._p_of(edge, nouns)


class ForcedProjection(mc.Projection):
    """mc.Projection with EVERY condition probability forced to a constant."""

    def __init__(self, question, graph, forced_p, n, seed):
        super().__init__(question, graph, n=n, seed=seed)
        self.forced_p = forced_p

    def _p_of(self, edge, nouns):
        return (self.forced_p, "forced")


# ---------------------------------------------------------------------------
def snapshot(result):
    """Seed-stable view of a run() result: no live Edge objects inside."""
    return {
        "verdict": result["verdict"], "n": result["n"],
        "p_outcome": result["p_outcome"], "fired": result.get("fired", 0),
        "cond_fail": dict(result.get("cond_fail", {})),
        "trials": [(t["fired"], t["first_fail"]) for t in result.get("trials", [])],
        "paths": [[repr(e) for e in path] for path in result.get("paths", [])],
        "nouns": list(result.get("nouns", [])),
    }


def replay_with_rolls(proj):
    """Verbatim replay of Projection.run's trial loop, recording every roll.

    Draw order (and therefore the RNG stream) is identical to mc.Projection.run:
    per trial, per path, per edge - one _p_of call then one rng.random() -
    breaking on first failure inside a path and on first fully-held path.
    """
    nouns = proj.ex.get("nouns", [])
    trials = []
    for _t in range(proj.n):
        fired, first_fail, fired_pi = False, None, None
        rolls = []  # (path_index, edge_index, edge, uniform, p, kind)
        for pi, path in enumerate(proj.paths):
            all_hold = True
            for ei, e in enumerate(path):
                p_, kind = proj._p_of(e, nouns)
                u = proj.rng.random()
                rolls.append((pi, ei, e, u, p_, kind))
                if u >= p_:
                    all_hold = False
                    first_fail = (pi, repr(e), p_, kind)
                    break
            if all_hold:
                fired, fired_pi = True, pi
                break
        trials.append({"fired": fired, "first_fail": first_fail,
                       "fired_pi": fired_pi, "rolls": rolls})
    return trials


def fired_trial_audit(proj, replay, need):
    """Audit `need` fired trials against the real graph and the sampled rolls.

    mc.Projection.run semantics being verified per fired trial:
      * the fired path is the first fully-held one: its roll sequence is
        exactly one roll per edge, and every roll held (u < p);
      * every path attempted earlier failed at exactly one edge - the last
        roll of that path - with all rolls before it held;
      * every edge appearing in any roll of the trial (fired or attempted)
        is a real relationships.EDGES tuple;
      * the fired path's chain is connected (e[i].dst == e[i+1].src);
      * the recorded first_fail is the LAST failing path's first failure
        (mc overwrites first_fail per failing path and never clears it,
        so a fired trial legitimately carries one).
    """
    edge_set = set(EDGES)
    audited = edge_checks = rolls_held = fail_path_checks = 0
    connect_checks = ff_checks = 0
    violations = []

    def by_edge(rolls, pi):
        return sorted((r for r in rolls if r[0] == pi), key=lambda r: r[1])

    for tr in replay:
        if audited >= need:
            break
        if not tr["fired"]:
            continue
        fired_pi = tr["fired_pi"]
        path = proj.paths[fired_pi]
        if not (0 <= fired_pi < len(proj.paths)):
            violations.append(f"trial {audited}: fired_pi {fired_pi} out of range")
            continue
        # membership of every edge drawn in this trial
        for r in tr["rolls"]:
            if (r[2].src, r[2].dst, r[2].rel, r[2].condition) not in edge_set:
                violations.append(
                    f"trial {audited}: edge not in relationships.EDGES: {repr(r[2])}")
            edge_checks += 1
        # fired path: one roll per edge, all held
        fr = by_edge(tr["rolls"], fired_pi)
        if len(fr) != len(path) or [r[1] for r in fr] != list(range(len(path))):
            violations.append(f"trial {audited}: fired-path roll sequence wrong")
        for r in fr:
            if not r[3] < r[4]:
                violations.append(
                    f"trial {audited}: roll DID NOT hold on fired path "
                    f"(u={r[3]:.6f} >= p={r[4]}) {repr(r[2])}")
            rolls_held += 1
        # earlier attempted paths: exactly one failure, the final roll, rest held
        for pi in range(fired_pi):
            pr = by_edge(tr["rolls"], pi)
            bad = [r for r in pr if r[3] >= r[4]]
            if len(pr) < 1 or len(bad) != 1 or bad[0] is not pr[-1]:
                violations.append(
                    f"trial {audited}: attempted path {pi} failure pattern wrong "
                    f"({len(pr)} rolls, {len(bad)} failures)")
            else:
                for r in pr[:-1]:
                    if not r[3] < r[4]:
                        violations.append(
                            f"trial {audited}: path {pi} failed late "
                            f"(edge {r[1]} held={r[3] >= r[4]} before the failure)")
                    rolls_held += 1
            fail_path_checks += 1
        # chain connectivity of the fired path
        for i in range(len(path) - 1):
            if path[i].dst != path[i + 1].src:
                violations.append(f"trial {audited}: chain broken at edge {i}")
            connect_checks += 1
        # no rolls beyond the fired path
        if any(r[0] > fired_pi for r in tr["rolls"]):
            violations.append(f"trial {audited}: rolls past the fired path")
        audited += 1

    # first_fail consistency: last failing path's first failure
    audited = 0
    for tr in replay:
        if audited >= need:
            break
        if not tr["fired"]:
            continue
        failing = []
        for pi in range(tr["fired_pi"]):
            pr = by_edge(tr["rolls"], pi)
            bad = [r for r in pr if r[3] >= r[4]]
            if bad:
                failing.append((pi, bad[0]))
        if failing:
            pi, first = failing[-1]
            expect = (pi, repr(first[2]), first[4], first[5])
            if tr["first_fail"] != expect:
                violations.append(f"trial {audited}: first_fail mismatch "
                                  f"({tr['first_fail']!r} != {expect!r})")
        ff_checks += 1
        audited += 1
    return (audited, edge_checks, rolls_held, fail_path_checks,
            connect_checks, ff_checks, violations)


# ---------------------------------------------------------------------------
def test_determinism():
    lines, ok = [], True
    a = snapshot(mc.Projection(BASELINE_Q, WorldGraph(), n=N_MAIN, seed=SEED).run())
    b = snapshot(mc.Projection(BASELINE_Q, WorldGraph(), n=N_MAIN, seed=SEED).run())
    same_seed = a == b
    ok &= same_seed
    lines.append(f"  same seed {SEED} x2 -> identical P: {same_seed} "
                 f"(P={a['p_outcome']:.3f} = {a['fired']}/{a['n']}, "
                 f"trials match: {a['trials'] == b['trials']}, "
                 f"cond_fail match: {a['cond_fail'] == b['cond_fail']})")
    c = snapshot(mc.Projection(BASELINE_Q, WorldGraph(), n=N_MAIN,
                               seed=SEED + 1).run())
    lines.append(f"  seed {SEED + 1} -> P={c['p_outcome']:.3f} "
                 f"({c['fired']}/{c['n']}) "
                 f"different P (expected): {c['p_outcome'] != a['p_outcome']}")
    if c["p_outcome"] == a["p_outcome"]:
        ok = False
        lines.append("  FAIL: different seed produced an identical P")
    return ok, lines


def test_monotonicity():
    lines, ok = [], True
    probe = mc.Projection(BASELINE_Q, WorldGraph(), n=N_MAIN, seed=SEED)
    path0 = probe.paths[0]
    target = (path0[0].src, path0[0].dst, path0[0].rel)
    lines.append(f"  patched condition: {repr(path0[0])} "
                 f"(edge 0 of the winning path; others at mc baseline)")
    prev = -1.0
    curve = []
    for p in MONO_PS:
        r = SingleEdgeProjection(BASELINE_Q, WorldGraph(), target, p,
                                 N_MAIN, SEED).run()
        curve.append((p, r["p_outcome"], r["fired"]))
    for p, pop, fired in curve:
        mono = pop >= prev
        ok &= mono
        lines.append(f"  p={p:.1f} -> P={pop:.4f} ({fired}/{N_MAIN}) "
                     f"{'' if mono else '  <<< NON-MONOTONE'}")
        prev = pop
    return ok, lines


def test_path_soundness():
    lines, ok = [], True
    proj = mc.Projection(BASELINE_Q, WorldGraph(), n=N_AUDIT_RUN, seed=SEED)
    mc_fired = proj.run()["fired"]
    # fresh projection with the same seed: the one above has consumed its RNG
    rproj = mc.Projection(BASELINE_Q, WorldGraph(), n=N_AUDIT_RUN, seed=SEED)
    replay = replay_with_rolls(rproj)
    rep_fired = sum(1 for t in replay if t["fired"])
    faithful = rep_fired == mc_fired
    ok &= faithful
    lines.append(f"  replay fidelity: replay fired {rep_fired} vs mc.run fired "
                 f"{mc_fired} over n={N_AUDIT_RUN} seed {SEED} -> "
                 f"{'identical stream' if faithful else 'REPLAY MISMATCH'}")
    if not faithful:
        ok = False
        lines.append(f"  FAIL: replay does not reproduce mc's trial stream")
        return ok, lines
    if rep_fired < N_AUDITED:
        ok = False
        lines.append(f"  FAIL: cannot audit {N_AUDITED} fired trials "
                     f"(only {rep_fired} available)")
        return ok, lines
    audited, edges, rolls, fails, conns, ffs, viol = fired_trial_audit(
        rproj, replay, N_AUDITED)
    clean = not viol and audited == N_AUDITED
    ok &= clean
    lines.append(f"  audited fired trials: {audited}/{N_AUDITED} | "
                 f"edges verified in relationships.EDGES: {edges} | "
                 f"rolls verified held (u < p): {rolls} | "
                 f"failed-path failure patterns verified: {fails} | "
                 f"chain-connectivity checks: {conns} | "
                 f"first_fail checks: {ffs} | "
                 f"violations: {len(viol)}")
    for v in viol[:5]:
        lines.append(f"    {v}")
    return ok, lines


def test_degenerate():
    lines, ok = [], True
    hi = ForcedProjection(BASELINE_Q, WorldGraph(), 1.0, N_DEGENERATE, SEED).run()
    hi_ok = hi["verdict"] == "simulated" and hi["p_outcome"] == 1.0 \
        and hi["fired"] == N_DEGENERATE and len(hi["cond_fail"]) == 0 \
        and sum(1 for t in hi["trials"] if not t["fired"]) == 0
    ok &= hi_ok
    lines.append(f"  all conditions forced 1.0 -> P={hi['p_outcome']:.4f} "
                 f"({hi['fired']}/{hi['n']} fired, "
                 f"{sum(1 for t in hi['trials'] if not t['fired'])} failures, "
                 f"{len(hi['cond_fail'])} condition-fail events) "
                 f"{'' if hi_ok else '  <<< FAIL'}")
    lo = ForcedProjection(BASELINE_Q, WorldGraph(), 0.0, N_DEGENERATE, SEED).run()
    lo_ok = lo["verdict"] == "simulated" and lo["p_outcome"] == 0.0 \
        and lo["fired"] == 0 and sum(1 for t in lo["trials"] if t["fired"]) == 0
    ok &= lo_ok
    lines.append(f"  all conditions forced 0.0 -> P={lo['p_outcome']:.4f} "
                 f"({lo['fired']}/{lo['n']} fired, "
                 f"{sum(1 for t in lo['trials'] if t['fired'])} fired trials) "
                 f"{'' if lo_ok else '  <<< FAIL'}")
    return ok, lines


def test_silence():
    lines, ok = [], True
    proj = mc.Projection(SILENCE_Q, WorldGraph(), n=2000, seed=SEED)
    state_before = proj.rng.getstate()
    r = proj.run()
    state_after = proj.rng.getstate()
    silent = (r["verdict"] == "silence" and r["n"] == 0
              and len(r["trials"]) == 0 and r["p_outcome"] == 0.0
              and not proj.paths)
    ok &= silent
    lines.append(f"  question: {SILENCE_Q!r}")
    lines.append(f"  verdict={r['verdict']!r} | n={r['n']} trials | "
                 f"P={r['p_outcome']:.1f} | graph candidates: {len(proj.paths)} | "
                 f"RNG untouched: {state_before == state_after}")
    lines.append(f"  note: {r['note']}")
    if state_before != state_after:
        ok = False
        lines.append("  FAIL: silence consumed RNG draws (trials ran)")
    return ok, lines


# ---------------------------------------------------------------------------
def main():
    global results
    print("=== MORTAR mc_bench - Tier-1 machinery benchmark ===")
    print(f"question: {BASELINE_Q!r} | seed {SEED} | n={N_MAIN} "
          f"| audit n={N_AUDIT_RUN} (auditing {N_AUDITED} fired trials) "
          f"| degenerate n={N_DEGENERATE}\n")

    for name, fn in [
        ("TEST 1 DETERMINISM", test_determinism),
        ("TEST 2 MONOTONICITY", test_monotonicity),
        ("TEST 3 PATH SOUNDNESS", test_path_soundness),
        ("TEST 4 DEGENERATE COLLAPSE", test_degenerate),
        ("TEST 5 SILENCE", test_silence),
    ]:
        ok, lines = fn()
        results.append((name, ok, lines))
        print(f"{name}: {'PASS' if ok else 'FAIL'}")
        for line in lines:
            print(line)
        print()

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    verdict = "ALL PASS" if passed == total else "FAILURES PRESENT"
    print(f"VERDICT: {verdict} - {passed}/{total} benchmark tests passed "
          f"(mc.py untouched, read-only audit)")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
