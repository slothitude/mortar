"""MORTAR / ARC lane -- the FIRST HONEST 3-TASK ATTEMPT (STEP 4).

One pass, one verdict. 3 training tasks picked by deterministic seed (42).
Pipeline per task: grids -> Mortar records -> change observations -> rule
hypothesis (recurrence across ALL train pairs) -> predict the test output ->
scored against the task's own test output by an EXTERNAL checker (never
self-graded: the engine's apply_rule never sees the expected output).

NO tuning happened before this run. A 0/3 is a legitimate result.

Run:  python arc_solve.py            # the seed-42 attempt
"""
import random
import sys

from arc_adapter import solve_task, describe
from arc_loader import load_task, task_ids, grid_dims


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
          " | crop_bbox | crop_bbox+dihedral")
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


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 42
    run(seed)
