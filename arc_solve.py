"""MORTAR / ARC lane -- the FIRST HONEST 3-TASK ATTEMPT (STEP 4) and the
GENERATIVE DRAWING RERUN (STEP 5).

One pass, one verdict. STEP 4: 3 training tasks picked by deterministic seed
(42) against the transform-only vocabulary -- 0/3, the gap named honestly:
the 93.5% structural class needs GENERATIVE DRAWING. STEP 5 (arc_draw.py)
adds that vocabulary; this module reruns the same 3 failed tasks plus a
fresh deterministic seed-43 sample of 7 structural-majority tasks.

Pipeline per task: grids -> Mortar records -> change observations -> rule
hypothesis (recurrence across ALL train pairs, transform vocabulary first,
drawing vocabulary second) -> predict the test output -> scored against the
task's own test output by an EXTERNAL checker (never self-graded: the
engine's apply_rule never sees the expected output).

Run:  python arc_solve.py            # the seed-42 attempt (kept as history)
      python arc_solve.py --draw     # the 10-task drawing rerun
"""
import random
import sys

from arc_adapter import solve_task, describe
from arc_loader import (load_task, task_ids, grid_dims,
                        classify_pair_via_bbox)

# PRIMITIVE-BREADTH (wave 3): arc_primitives.py registers the extraction /
# translation / context-recolor vocabulary into the adapter -- searched only
# when the transform + drawing vocabulary abstains, same M13 law.
import arc_adapter
import arc_primitives
arc_primitives.register(arc_adapter)

# PHYSICS (wave 4): arc_physics.py registers the gravity/support vocabulary
# (drop | roll | settle | sink_float) -- searched only when every earlier
# vocabulary abstains, same M13 law.
import arc_physics
arc_physics.register(arc_adapter)

# ENTRY R2: arc_round2.py registers the measured contextual bases (per-cell
# decision recolors + object-relative drawing) -- searched last, same M13 law.
import arc_round2
arc_round2.register(arc_adapter)


def grids_equal(a, b):
    return a == b


def score(task, report):
    """External scorer: exact grid match against the task's own test output.
    Lives outside the engine on purpose -- held-out truth is never fed to the
    rule hypothesis or the prediction."""
    expected = task["test"][0]["output"]
    pred = report["prediction"]
    if pred is None:
        return "abstained", "engine made no prediction (no rule found)"
    if grids_equal(pred, expected):
        return "solved", "predicted grid == held-out test output (exact)"
    return "not_solved", ("predicted %s != expected %s"
                          % (grid_dims(pred), grid_dims(expected)))


def run(seed=42, n=3):
    ids = task_ids()
    rng = random.Random(seed)
    chosen = sorted(rng.sample(ids, n))
    print("=" * 74)
    print("MORTAR / ARC -- FIRST HONEST ATTEMPT (seed=%d, %d tasks, one pass)"
          % (seed, n))
    print("engine vocabulary: identity | dihedral | recolor | recolor+dihedral"
          " | crop_bbox | crop_bbox+dihedral + the STEP 5 drawing layer")
    print("(historical note: the pre-drawing vocabulary scored 0/3 here)")
    print("=" * 74)
    results = []
    for tid in chosen:
        task = load_task(tid)
        report = solve_task(task)
        verdict, why = score(task, report)
        results.append((tid, verdict))
        print()
        print("task %s   (%d train pairs)" % (tid, report["n_train"]))
        print("  rule hypothesis: %s" % describe(report))
        print("  consistent rule kinds: %s" %
              (report["all_consistent"] or "none"))
        print("  prediction: %s" % report["prediction_note"])
        print("  VERDICT: %s -- %s" % (verdict.upper(), why))
        print("  evidence classes:")
        print("    observed  : %d change records citing pair+cells"
              % len(report["observations"]))
        print("    derived   : rule from recurrence across all %d train pairs%s"
              % (report["n_train"],
                 "" if report["rule"] else " -- FAILED, no rule"))
        print("    inferred  : %s"
              % ("prediction applied to the test input (never self-checked)"
                 if report["rule"] else "none (abstention)"))
    solved = sum(1 for _t, v in results if v == "solved")
    print()
    print("SCORE: %d/%d" % (solved, n))
    print("[law] one pass, one verdict; no tuning before this run; the scorer")
    print("      is external to the engine (held-out truth never self-graded);")
    print("      abstention is a first-class outcome, not a failure to guess.")
    return results


# ---------------------------------------------------------------------------
# STEP 5 -- the drawing rerun: the 3 failed tasks + a fresh seed-43 sample
# ---------------------------------------------------------------------------
RETRY_IDS = ["0a938d79", "28e73c20", "d22278a0"]
FRESH_SEED = 43
FRESH_N = 7


def fresh_sample(seed=FRESH_SEED, n=FRESH_N):
    """Deterministic sample of n tasks with the declared seed, checked against
    the survey's cheap structural-majority classification (the class the
    drawing vocabulary targets). The check is reported, not used to filter
    after the fact -- the sample is whatever the seed draws, and each task's
    class is printed alongside the results."""
    ids = task_ids()
    rng = random.Random(seed)
    chosen = sorted(rng.sample(ids, n))
    out = []
    for tid in chosen:
        t = load_task(tid)
        labels = [classify_pair_via_bbox(p["input"], p["output"])[0]
                  for p in t["train"]]
        top = max(set(labels), key=labels.count)
        out.append((tid, "structural-majority" if top == "structural"
                    and labels.count(top) == len(labels)
                    else "majority=%s" % top))
    return out


def run_draw():
    print("=" * 74)
    print("MORTAR / ARC -- GENERATIVE DRAWING RERUN (STEP 5)")
    print("tasks: the 3 seed-42 failures %s + a fresh seed-%d sample of %d"
          % (RETRY_IDS, FRESH_SEED, FRESH_N))
    print("engine vocabulary: STEP 4 transforms (kept first) + STEP 5 drawing")
    print("operators: draw_line | connect | extend | symmetrize | spiral |")
    print("           component_recolor | surround | fill_rect | stamp |")
    print("           count_place")
    print("law: a rule survives only if it reproduces EVERY train pair (M13")
    print("     recurrence); abstention = NO RULE; the scorer is external.")
    print("=" * 74)
    sample = fresh_sample()
    print()
    print("fresh sample class check (survey cheap checks, declared seed %d):"
          % FRESH_SEED)
    for tid, cls in sample:
        print("    %s  %s" % (tid, cls))
    ids = RETRY_IDS + [tid for tid, _ in sample]
    results = []
    for tid in ids:
        task = load_task(tid)
        report = solve_task(task)
        verdict, why = score(task, report)
        results.append((tid, verdict))
        print()
        print("task %s   (%d train pairs)" % (tid, report["n_train"]))
        rule = report["rule"]
        if rule is not None and rule["kind"] == "draw":
            print("  OPERATOR DISCOVERED: %s" % rule["op"])
            print("  parameters: %s" % rule["params"])
        print("  rule hypothesis: %s" % describe(report))
        print("  consistent rule kinds: %s" %
              (report["all_consistent"] or "none"))
        print("  prediction: %s" % report["prediction_note"])
        print("  VERDICT: %s -- %s" % (verdict.upper(), why))
        if rule is None:
            fits = sum(1 for t in report["draw_tried"] if t["verdict"] == "fit")
            print("  abstention audit: %d drawing-operator settings searched "
                  "(%s); %d reproduced every train pair (must be >= 1 to "
                  "predict)" % (len(report["draw_tried"]),
                                ", ".join(sorted({t["op"] for t in
                                                  report["draw_tried"]})),
                                fits))
    solved = sum(1 for _t, v in results if v == "solved")
    print()
    print("SCORE: %d/%d  (%s)" % (
        solved, len(results),
        ", ".join("%s:%s" % (tid, {"solved": "SOLVED", "abstained": "abstain",
                                   "not_solved": "miss"}[v])
                  for tid, v in results)))
    print("[law] same external scorer, same one-pass discipline; the drawing")
    print("      vocabulary is hand-declared operator semantics (like the 8")
    print("      dihedral symmetries), no LLM anywhere, held-out truth never")
    print("      self-graded, abstention kept first-class.")
    return results


# ---------------------------------------------------------------------------
# STEP 6 -- ARC wave 2: the periodic/region/tally operator classes land;
# the 4 wave-1 abstentions rerun plus a fresh seed-44 sample of 10.
# ---------------------------------------------------------------------------
ABSTAINED_IDS = ["e179c5f4", "3631a71a", "d22278a0", "f8b3ba0a"]
WAVE2_SEED = 44
WAVE2_N = 10


def run_wave2():
    print("=" * 74)
    print("MORTAR / ARC -- WAVE 2 (STEP 6): tiling / region / tally operators")
    print("tasks: the 4 wave-1 abstentions %s + a fresh seed-%d sample of %d"
          % (ABSTAINED_IDS, WAVE2_SEED, WAVE2_N))
    print("new operators: bounce_wave | staircase_weave (periodic tiling) |")
    print("               region_symmetry | count_report")
    print("law: same M13 recurrence (one rule explains EVERY train pair),")
    print("     same external scorer, zero tuning against test outputs.")
    print("=" * 74)
    sample = fresh_sample(seed=WAVE2_SEED, n=WAVE2_N)
    print()
    print("fresh sample class check (survey cheap checks, declared seed %d):"
          % WAVE2_SEED)
    for tid, cls in sample:
        print("    %s  %s" % (tid, cls))
    ids = ABSTAINED_IDS + [tid for tid, _ in sample]
    results = []
    for tid in ids:
        task = load_task(tid)
        report = solve_task(task)
        verdict, why = score(task, report)
        results.append((tid, verdict))
        print()
        print("task %s   (%d train pairs)" % (tid, report["n_train"]))
        rule = report["rule"]
        if rule is not None and rule["kind"] == "draw":
            print("  OPERATOR DISCOVERED: %s" % rule["op"])
            print("  parameters: %s" % rule["params"])
        print("  rule hypothesis: %s" % describe(report))
        print("  prediction: %s" % report["prediction_note"])
        print("  VERDICT: %s -- %s" % (verdict.upper(), why))
        if rule is None:
            fits = sum(1 for t in report["draw_tried"] if t["verdict"] == "fit")
            ops = sorted({t["op"] for t in report["draw_tried"]})
            print("  abstention audit: %d operator settings searched (%s); "
                  "%d reproduced every train pair (must be >= 1 to predict)"
                  % (len(report["draw_tried"]), ", ".join(ops), fits))
            near = [t for t in report["draw_tried"] if t.get("near") is not None]
            for t in near[:3]:
                print("    nearest miss: %s %s -- %s" % (t["op"], t["params"],
                                                         t["near"]))
    solved = sum(1 for _t, v in results if v == "solved")
    print()
    print("SCORE: %d/%d  (%s)" % (
        solved, len(results),
        ", ".join("%s:%s" % (tid, {"solved": "SOLVED", "abstained": "abstain",
                                   "not_solved": "miss"}[v])
                  for tid, v in results)))
    print("[law] one pass, one verdict; the new operator classes were declared")
    print("      from the wave-1 abstention gaps and the TRAIN pairs only; the")
    print("      held-out test outputs were never opened during design.")
    return results


if __name__ == "__main__":
    if "--wave2" in sys.argv:
        run_wave2()
    elif "--draw" in sys.argv:
        run_draw()
    elif "--predicates" in sys.argv:
        import arc_predicates          # AGI-2 contextual axis: M13 qualified
        arc_predicates.main()          # by relation records (probe + fresh 10)
    else:
        seed = 42
        for a in sys.argv[1:]:
            if not a.startswith("--"):
                seed = int(a)
        run(seed)
