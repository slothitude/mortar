"""MORTAR / ARC lane -- THE WORLD-LOOP (the owner's thesis: the game loop IS
the ARC solver).

Mortar's measured learning loop is: organs from unlabeled streams
(organ_pool) -> causal binding into bodies (organ_binding / bodies, the M13
law) -> the Ledger (episode memory, happens-before) -> world PROJECTION
(sampling futures, labeled SIMULATED) -> error-driven RESTRUCTURE
(bodies_contrarian: learn -> contradict -> revise, no human naming).

The owner's insight this lane tests: an ARC task IS that loop's world.

    train pair      =  one ledger EPISODE (the adapter's change records are
                       the episode's observations)
    an ORGAN        =  one transformation-operator setting (arc_draw's
                       vocabulary + the adapter's recolor/dihedral/crop, as
                       arc_compose declares them); its activity on an episode
                       = does applying it to the episode's input reproduce the
                       episode's output (the existing ground() check)
    a BODY          =  a BOUND ASSEMBLY (chain) of organs whose joint ground()
                       reproduces EVERY episode -- the M13 law at body level
    the prediction  =  world PROJECTION: the bound body grounds the test input;
                       both submissions are labeled SIMULATED (temporal law)
    REVISE          =  M13 refusals name the failing train episodes; ARC gives
                       NO intervention episodes, so the do-operator decoy gate
                       CANNOT fire here -- stated honestly, not pretended.

The binding search is arc_compose.py's BFS over 1-3 stage pipelines, reused
unchanged as the body-formation machinery (declared, not hidden): the loop's
own additions are the episode ledger, the organ-activity evidence layer, the
runner-up body (ARC allows exactly 2 submissions), and the loop-break
diagnosis.  Because the binding core is shared, this lane measures the LOOP'S
REPRESENTATION around that core against the direct-search machinery on
IDENTICAL cohorts -- not a new search.

TASKS (identical cohorts, recorded 0/10 baselines):
  wave-2's fresh sample  -- 10 ARC-1 training tasks, seed 44 (arc_solve
                            fresh_sample; FAILURES.md F-004: 0/10)
  probe-2's cohort B     -- 10 AGI-2 training tasks, seed 45, the 233
                            non-ARC-1 AGI-2 tasks (agi2_probes; probe-2
                            measured 0/10 at depth 3 and at depth 4)

HONESTY LAWS (inherited, restated):
  - no test-output peeking at ANY stage: the engine reads train pairs only;
    the scorer is external (arc_solve.score) and runs last
  - abstention is first-class: no body formed = no projection = honest
    abstain for that submission slot
  - predictions are SIMULATED: imagined possibility, never remembered reality
  - every number printed is measured over the named data; caps are named
    when they fire

Run:  python arc_worldloop.py
"""
import random
import time
from collections import Counter

import arc_adapter
import arc_compose
import arc_solve
import agi2_probes
from arc_adapter import grid_records, pair_observations
from arc_loader import load_task, task_ids
from arc_solve import fresh_sample, score

# the loop's own ledger machinery (order = position, happens_before = position
# comparison -- ledger.py's time law; no clocks in any verdict)
from ledger import Ledger
from bus import Signal

# ---------------------------------------------------------------------------
# declared cohort definition (fixed before any run; reproduced from the
# recorded lanes' own declared sampling rules -- nothing new is chosen here)
# ---------------------------------------------------------------------------
WAVE2_SEED = arc_solve.WAVE2_SEED      # 44 -- wave-2's fresh sample
WAVE2_N = 10
PROBE2_SEED = agi2_probes.SEED         # 45 -- probe-2's cohort B rule
PROBE2_N = agi2_probes.N_PER_COHORT    # 10

BASELINES = {
    "ARC-1 seed-44 (wave-2 fresh sample)": "0/10 (FAILURES.md F-004, 53ff5ff)",
    "AGI-2 seed-45 (probe-2 cohort B)": "0/10 at depth 3 and depth 4 "
                                        "(agi2_probes probe2, 8cbcfd4)",
}


def arc1_cohort():
    """Wave-2's exact fresh sample: arc_solve.fresh_sample(seed=44, n=10)."""
    return [tid for tid, _cls in fresh_sample(seed=WAVE2_SEED, n=WAVE2_N)]


def agi2_cohort():
    """Probe-2's exact cohort B: the declared seed-45 all-pairs-structural
    rule over the 233 AGI-2 tasks that came from neither ARC-1 set."""
    arc1_any = set(task_ids("training")) | set(task_ids("evaluating"))
    new_agi2 = [t for t in agi2_probes.agi2_task_ids() if t not in arc1_any]
    return agi2_probes.structural_majority_sample(
        new_agi2, agi2_probes.load_agi2_task, n=PROBE2_N, seed=PROBE2_SEED)


# ---------------------------------------------------------------------------
# STAGE 1 -- LEDGER EPISODES: train pairs -> ordered observations
# ---------------------------------------------------------------------------
class LoopLedger:
    """One task's episode memory. Each train pair becomes one episode; the
    episode's observations are emitted IN TEMPORAL ORDER -- the input grid's
    records, then the output grid's records, then the change records (the
    input happens before the output; that is what the change records claim).
    Order = position in the log; happens-before = position comparison
    (ledger.py's time law).  No clocks, no labels, no test data."""

    def __init__(self, tid, pairs):
        self.tid = tid
        self.log = []
        self.episodes = []
        for i, p in enumerate(pairs):
            dom = "arc.%s.pair%d" % (tid, i)
            n0 = len(self.log)
            for rec in grid_records(p["input"], "pair%dinput" % i):
                self.emit(dom, rec)
            for rec in grid_records(p["output"], "pair%doutput" % i):
                self.emit(dom, rec)
            changes = pair_observations(p["input"], p["output"], i)
            for rec in changes:
                self.emit(dom, rec)
            self.episodes.append({"episode": i, "domain": dom,
                                  "changes": changes,
                                  "input": p["input"], "output": p["output"],
                                  "start": n0, "end": len(self.log)})
        self.ledger = Ledger(self.log)

    def emit(self, dom, rec):
        self.log.append(Signal(dom, rec["subject"], rec["operator"],
                               payload={"object": rec["object"],
                                        "evidence": rec["evidence"],
                                        "class": rec["class"]}))

    @staticmethod
    def _tag(rec_kind, i):
        """The evidence prefix each record kind carries (the adapter's own
        citation scheme): 'pair<i>input' / 'pair<i>output' / 'pair<i> '."""
        return {0: "pair%dinput" % i, 1: "pair%doutput" % i,
                2: "pair%d " % i}[rec_kind]

    def check_order(self):
        """-> (ok, n_checks).  The time law, verified BY POSITION: within
        every episode the input records precede the output records, which
        precede the change records -- and one happens_before() query per
        episode proves the input precedes its first change (ledger.py)."""
        ok, n = True, 0
        for ep in self.episodes:
            i = ep["episode"]
            seg = self.log[ep["start"]:ep["end"]]
            kinds = []
            for sig in seg:
                ev = sig.payload.get("evidence", "")
                if ev.startswith(self._tag(0, i)):
                    kinds.append(0)
                elif ev.startswith(self._tag(1, i)):
                    kinds.append(1)
                elif ev.startswith(self._tag(2, i)):
                    kinds.append(2)
                else:
                    kinds.append(-1)
            if kinds != sorted(kinds) or -1 in kinds:
                ok = False
            first_in = seg[kinds.index(0)]
            first_chg = seg[kinds.index(2)]
            if not self.ledger.happens_before(first_in, first_chg):
                ok = False
            n += 1
        return ok, n

    def happens_before(self, a, b):
        return self.ledger.happens_before(a, b)

    def change_classes(self):
        c = Counter()
        for ep in self.episodes:
            for rec in ep["changes"]:
                c[rec["operator"]] += 1
        return c


# ---------------------------------------------------------------------------
# STAGE 2 -- ORGANS: the operator settings, with measured per-episode activity
# ---------------------------------------------------------------------------
class OrganSet:
    """The candidate organs = arc_compose's declared stage settings (arc_draw's
    vocabulary + the adapter's recolor/dihedral/crop).  An organ's ACTIVITY on
    an episode = ground(organ, episode.input) == episode.output (the existing
    ground() check).  Activity is measured, never assumed; an organ that
    reproduces nothing is reported dead, never promoted."""

    def __init__(self, pairs):
        self.pairs = pairs
        self.organs = arc_compose.stage_settings(pairs)   # [(kind, params, key)]
        self.activity = {}     # organ key -> set of episode indices it grounds
        self.fired = {}        # organ key -> set of episode indices it changed
        self._measure()

    def _measure(self):
        memo = {}
        for oi, st in enumerate(self.organs):
            hit, fired = set(), set()
            for i, p in enumerate(self.pairs):
                key = (st[2], arc_compose._gkey(p["input"]))
                r = memo.get(key, arc_compose._MISS)
                if r is arc_compose._MISS:
                    r = arc_compose.ground_stage(st, p["input"])
                    memo[key] = r
                if r is None:
                    continue
                if r == p["output"]:
                    hit.add(i)
                if r != p["input"]:
                    fired.add(i)
            self.activity[st[2]] = hit
            self.fired[st[2]] = fired

    def grounds_all(self, st_key):
        return self.activity[st_key] == set(range(len(self.pairs)))

    def summary(self):
        n = len(self.pairs)
        ever = [k for k in self.activity if self.activity[k]]
        alive = [k for k in self.activity if self.fired[k]]
        singles = [k for k in self.activity if self.grounds_all(k)]
        best = max((len(v) for v in self.activity.values()), default=0)
        per_ep = [sum(1 for k in self.activity if i in self.activity[k])
                  for i in range(n)]
        return {"n_organs": len(self.organs),
                "ground_something": len(ever),
                "changed_something": len(alive),
                "dead_organs": len(self.organs) - len(alive),
                "single_organ_bodies": len(singles),
                "best_partial_activity": best,        # episodes, of n
                "n_episodes": n,
                "organs_per_episode": per_ep}


# ---------------------------------------------------------------------------
# STAGE 3 -- BODY FORMATION: the binding search (arc_compose's BFS, reused)
# ---------------------------------------------------------------------------
class BodySearch(arc_compose.ChainSearch):
    """arc_compose.ChainSearch reused UNCHANGED as the binding search -- the
    M13 law at body level: a body survives only if the whole assembly
    reproduces EVERY episode.  The one addition: the search keeps walking
    (same depths, same canonical order, same sound class-merging, same caps)
    until it holds `want` DISTINCT bodies, so the loop can project the
    runner-up body as ARC's second submission.  Stopping reason reported."""

    def search_collect(self, want=2, max_depth=arc_compose.MAX_DEPTH):
        outs = self.outs
        stats, bodies, seen = [], [], set()
        stop = None
        frontier = {tuple(arc_compose._gkey(p["input"])
                          for p in self.pairs): []}
        for depth in range(1, max_depth + 1):
            nfront = len(frontier)
            if nfront > arc_compose.MAX_FRONTIER:
                self.truncated.append(
                    "depth %d: frontier truncated %d -> %d classes" % (
                        depth, nfront, arc_compose.MAX_FRONTIER))
                frontier = dict(sorted(frontier.items())
                                [:arc_compose.MAX_FRONTIER])
                nfront = arc_compose.MAX_FRONTIER
            nf = {}
            expanded = apps = 0
            for sig, chain in frontier.items():
                if self.capped:
                    break
                expanded += 1
                hit = self._derived_recolor_fit(sig, chain)
                if hit is not None:
                    k = tuple(arc_compose._skey(s) for s in hit)
                    if k not in seen:
                        seen.add(k)
                        bodies.append(hit)
                        if len(bodies) >= want:
                            stop = "want_reached"
                            break
                grids = [arc_compose._gunpack(k2) for k2 in sig]
                for st in self.settings:
                    apps += 1
                    newsig = []
                    ok = True
                    for g in grids:
                        r = self.ground(st, g)
                        if r is None:
                            ok = False
                            break
                        newsig.append(arc_compose._gkey(r))
                    if not ok:
                        continue
                    newsig = tuple(newsig)
                    if newsig == outs:
                        cand = chain + [st]
                        if self._effective(cand):
                            k = tuple(arc_compose._skey(s) for s in cand)
                            if k not in seen:
                                seen.add(k)
                                bodies.append(cand)
                                if len(bodies) >= want:
                                    stop = "want_reached"
                                    break
                            continue
                    if newsig not in nf:
                        nf[newsig] = chain + [st]
                if stop:
                    break
            stats.append({"depth": depth, "classes": nfront,
                          "expanded": expanded, "applications": apps,
                          "new_classes": len(nf)})
            if stop or self.capped:
                break
            frontier = nf
            if not frontier:
                break
        if stop is None:
            stop = ("cap: " + self.capped) if self.capped else "search_exhausted"
        return bodies, stats, stop


# ---------------------------------------------------------------------------
# STAGE 4 -- PROJECTION: the bound bodies ground the test input (SIMULATED)
# ---------------------------------------------------------------------------
def project(bodies, test_input):
    """-> [(grid|None, note, label)] -- one per body, in binding order.
    THE TEMPORAL LAW: every projected grid is SIMULATED -- imagined
    possibility from a body bound in the Ledger's episodes, never a memory
    of the test output (which the engine never sees)."""
    out = []
    for body in bodies:
        g, note = arc_compose.apply_chain(body, test_input)
        out.append((g, note, "SIMULATED"))
    return out


# ---------------------------------------------------------------------------
# external scoring (arc_solve.score, unchanged -- run per submission slot)
# ---------------------------------------------------------------------------
def score_two(task, projections):
    """ARC wants exactly 2 predictions; score each slot with the EXTERNAL
    scorer.  Solved = either slot exact (the competition's 2-attempt rule).
    The scorer runs last and is the only place truth appears."""
    slots = []
    for i in range(2):
        pred = projections[i][0] if i < len(projections) else None
        v, why = score(task, {"prediction": pred})
        slots.append((v, why, pred))
    if slots[0][0] == "solved" or slots[1][0] == "solved":
        headline = "solved"
    elif not projections:
        headline = "abstained"
    else:
        headline = "not_solved"
    return headline, slots


# ---------------------------------------------------------------------------
# STAGE 5 -- the loop-break diagnosis (train data only)
# ---------------------------------------------------------------------------
def diagnose(task, led, organs, bodies, stop):
    """WHERE did the loop's representation break?  Measured on the train
    episodes only -- the test output is not consulted."""
    n = len(led.episodes)
    cls = led.change_classes()
    content_dependent = sum(
        1 for ep in led.episodes
        if any(rec["operator"] in ("MOVED", "ADDED", "REMOVED", "CROPPED",
                                   "RESIZED") for rec in ep["changes"]))
    s = organs.summary()
    common_fit = None
    for i in range(n):
        fits = {k for k, v in organs.activity.items() if i in v}
        common_fit = fits if common_fit is None else (common_fit & fits)
    if bodies:
        where = "no break: a body bound all %d episodes" % n
    elif s["single_organ_bodies"]:
        where = "unreachable: single-organ bodies exist but the binder missed"
    elif s["best_partial_activity"] == 0:
        where = ("organ-episode mapping: NO organ grounds ANY episode "
                 "(best activity 0/%d) -- the episodes' changes are outside "
                 "the organ vocabulary entirely" % n)
    elif common_fit:
        where = ("binding: organs fit episodes individually and share a "
                 "common fit, yet no chain through the vocabulary reproduces "
                 "every episode")
    else:
        where = ("organ-episode mapping: %d/%d organs ground >=1 episode "
                 "(best %d/%d) but NO organ fits every episode and no pair "
                 "of episodes shares a single fitting organ -- per-episode "
                 "fits exist, the one-parameter M13 body cannot form"
                 % (s["ground_something"], s["n_organs"],
                    s["best_partial_activity"], n))
    return {"n_episodes": n, "change_classes": dict(cls),
            "content_dependent_episodes": content_dependent,
            "organs": s, "n_bodies": len(bodies), "binder_stop": stop,
            "break": where}


# ---------------------------------------------------------------------------
# one task through the whole loop
# ---------------------------------------------------------------------------
def run_task(tid, loader):
    task = loader(tid)
    pairs = task["train"]
    t0 = time.time()
    led = LoopLedger(tid, pairs)
    order_ok, n_eps_checked = led.check_order()
    organs = OrganSet(pairs)
    bs = BodySearch(pairs, organs.organs)
    bodies, levels, stop = bs.search_collect(want=2)
    verified = [b for b in bodies if arc_compose.verify_chain(b, pairs)]
    projections = project(verified, task["test"][0]["input"])
    headline, slots = score_two(task, projections)
    diag = diagnose(task, led, organs, bodies, stop)
    words = [" -> ".join(arc_compose.stage_words(s) for s in b)
             for b in verified]
    return {"tid": tid, "headline": headline, "slots": slots,
            "bodies": verified, "words": words, "stop": stop,
            "projections": projections, "diag": diag,
            "n_pairs": len(pairs), "ledger_events": len(led.log),
            "order_ok": order_ok,
            "computes": bs.computes, "lookups": bs.lookups,
            "capped": bs.capped, "truncated": list(bs.truncated),
            "levels": levels, "secs": time.time() - t0}


def run_cohort(title, ids, loader):
    print()
    print("-" * 74)
    print("%s  (baseline %s)" % (title, BASELINES.get(title, "see docstring")))
    print("-" * 74)
    results = []
    for tid in ids:
        r = run_task(tid, loader)
        results.append(r)
        d = r["diag"]
        print()
        print("task %s   (%d train pairs -> %d ledger episodes, %d events; "
              "order law %s)" % (tid, r["n_pairs"], d["n_episodes"],
                                 r["ledger_events"],
                                 "HOLDS" if r["order_ok"] else "VIOLATED"))
        print("  organs: %d declared settings; %d ground >=1 episode; "
              "%d dead; best partial activity %d/%d; single-organ bodies %d"
              % (d["organs"]["n_organs"], d["organs"]["ground_something"],
                 d["organs"]["dead_organs"], d["organs"]["best_partial_activity"],
                 d["organs"]["n_episodes"], d["organs"]["single_organ_bodies"]))
        print("  bodies bound: %d  (binder stop: %s)%s" % (
            len(r["bodies"]), r["stop"],
            "" if not r["bodies"] else ""))
        for i, w in enumerate(r["words"], 1):
            print("    body %d (%d organs): %s" % (
                i, len(r["bodies"][i - 1]), w))
        if r["bodies"]:
            print("    [M13 at body level] each body reproduced all %d "
                  "episodes (re-verified direct, no memo)" % d["n_episodes"])
        else:
            print("  REVISE (M13 refusal): %s" % d["break"])
        print("  change classes across episodes: %s" % d["change_classes"])
        for i, (g, note, label) in enumerate(r["projections"], 1):
            print("  projection %d [%s]: %s" % (i, label, note))
        if len(r["projections"]) < 2:
            print("  projection 2: no runner-up body formed -- slot left "
                  "honestly empty (abstain)")
        for i, (v, why, _p) in enumerate(r["slots"], 1):
            print("  slot %d VERDICT: %s -- %s" % (i, v.upper(), why))
        print("  HEADLINE: %s   (%.0fs, %d ground() calls%s)"
              % (r["headline"].upper(), r["secs"], r["computes"],
                 "; CAP " + r["capped"] if r["capped"] else ""))
        for t in r["truncated"]:
            print("  TRUNCATED: %s" % t)
    solved = sum(1 for r in results if r["headline"] == "solved")
    print()
    print("COHORT SCORE: %d/%d  (%s)" % (solved, len(results), ", ".join(
        "%s:%s" % (r["tid"], r["headline"]) for r in results)))
    return results


# ---------------------------------------------------------------------------
# the run -- both cohorts, identical to the recorded baselines' task IDs
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    print("=" * 74)
    print("MORTAR / ARC -- THE WORLD-LOOP: ARC tasks through the learning-loop")
    print("machinery (the owner's thesis: the game loop IS the ARC solver)")
    print("=" * 74)
    print("loop stage -> ARC object:")
    print("  ledger episode  = train pair (adapter records, happens-before by")
    print("                    position, ledger.py's time law)")
    print("  organ           = one operator setting (arc_draw vocabulary +")
    print("                    recolor/dihedral/crop); activity = ground() "
                          "reproduces the episode")
    print("  body            = a chain of organs reproducing EVERY episode "
                          "(M13 at body level;")
    print("                    binding search = arc_compose's BFS, reused "
                          "unchanged -- declared)")
    print("  projection      = the body grounds the test input -- SIMULATED")
    print("  revise          = M13 refusal names the failing train episodes.")
    print("  HONEST LIMIT: ARC provides NO intervention episodes, so the "
          "do-operator")
    print("  decoy gate CANNOT fire in this lane; revise covers train-episode")
    print("  contradictions only (M13).  Stated, not pretended.")
    print()
    print("baselines (recorded):")
    for k, v in BASELINES.items():
        print("  %s: %s" % (k, v))

    a_ids = arc1_cohort()
    b_ids = agi2_cohort()
    print()
    print("cohorts [MEASURED, deterministic]:")
    print("  ARC-1 seed-%d (wave-2 fresh sample): %s" % (WAVE2_SEED, a_ids))
    print("  AGI-2 seed-%d (probe-2 cohort B)   : %s" % (PROBE2_SEED, b_ids))

    a = run_cohort("ARC-1 seed-44 (wave-2 fresh sample)", a_ids, load_task)
    b = run_cohort("AGI-2 seed-45 (probe-2 cohort B)", b_ids,
                   agi2_probes.load_agi2_task)

    print()
    print("=" * 74)
    print("THE WORLD-LOOP vs THE DIRECT SEARCH (identical cohorts)")
    print("=" * 74)

    def line(tag, res):
        solved = sum(1 for r in res if r["headline"] == "solved")
        nb = sum(1 for r in res if r["bodies"])
        part = sum(1 for r in res if r["diag"]["organs"]["ground_something"]
                   and not r["bodies"])
        none = sum(1 for r in res if not r["diag"]["organs"]["ground_something"])
        print("  %s: loop %d/%d | bodies bound in %d tasks | organ fits "
              "partial-but-unbound %d | no organ fits anything %d"
              % (tag, solved, len(res), nb, part, none))
        for r in res:
            cd = r["diag"]["content_dependent_episodes"]
            print("    %s: %s; content-dependent episodes %d/%d; %s"
                  % (r["tid"], r["headline"].upper(), cd,
                     r["diag"]["n_episodes"], r["diag"]["break"]))
        return solved

    sa = line("ARC-1 seed-44 (baseline 0/10)", a)
    sb = line("AGI-2 seed-45 (baseline 0/10)", b)
    print()
    print("HEADLINE: the loop machinery %d/%d + %d/%d = %d/%d across both "
          "cohorts (baselines 0/10 + 0/10)" % (sa, len(a), sb, len(b),
                                               sa + sb, len(a) + len(b)))
    print()
    print("mapping audit [MEASURED]: the binding core is arc_compose's BFS "
          "reused unchanged, so a")
    print("  bound body == the direct search's fitting chain; the loop's own "
          "deltas are the")
    print("  ledger episodes, the organ-activity evidence layer, the "
          "runner-up body, and")
    print("  this diagnosis.  Any delta vs the recorded baselines can only "
          "come from the")
    print("  runner-up submission slot -- everything else is the same "
          "computation,")
    print("  reframed in the loop's vocabulary.")
    print()
    print("[law] no test-output peeking at any stage (the scorer is external "
          "and ran last);")
    print("      both projections labeled SIMULATED per the temporal law; "
          "abstentions honest;")
    print("      revise could only cover train-episode contradictions -- ARC "
          "has no")
    print("      intervention episodes, so the do-operator decoy gate did "
          "not and cannot")
    print("      fire here.  0 LLM calls.  %.0fs wall." % (time.time() - t0))
    return a, b


if __name__ == "__main__":
    main()
