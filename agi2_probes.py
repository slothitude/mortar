"""MORTAR / ARC AGI-2 lane -- THE THREE PROBES (ARC_AGI2_GAP_ANALYSIS.md s3, measured).

Owner question this lane answers: can Mortar's discovered structures support
capabilities they were not explicitly built to demonstrate?  The gap analysis
named three axes -- symbolic interpretation (MISSING), compositional depth
(PARTIAL), contextual rules (MISSING) -- and the smallest experiment for each;
this module runs exactly those three on the declared data and reports the
numbers with their evidence classes.

PROBE 1 -- symbolic interpretation (gap s3.1).  Color-canonicalization:
every grid's nonzero colors relabeled 1,2,3,... in first-appearance (row-major)
order.  Declared choice: background 0 stays 0 (the canvas is not a symbol;
the ink is).  The survey's cheap checks (arc_loader.classify_pair_via_bbox:
identical / color_remap / geometric / both / structural) re-run on the
canonical forms of all AGI-2 train pairs.  COLLAPSE RATE = the share of
literal-`structural` pairs that become non-structural under canonical colors.
A relabeling cannot downgrade a check (identity / color_remap / geometric /
both are closed under a consistent bijection); that closure is measured, not
assumed -- the reverse (non-structural -> structural) count is reported and
is expected to be 0.

PROBE 2 -- compositional depth (gap s3.2).  Matched A/B: 10 ARC-1 training
tasks vs 10 AGI-2 training tasks drawn from the 233 NEW (non-ARC-1) AGI-2
tasks.  Declared sampling rule, fixed before any run: seed 45, pool sorted
then shuffled, first 10 tasks whose EVERY train pair classifies `structural`
(the survey's task-majority rule -- checked and reported, the sample is
whatever the seed draws).  One pass of arc_compose's depth<=3 chain search
per task; scoring is external (arc_solve.score -- the engine never sees the
expected test output).  Then ONE depth-4 re-run on every depth-3 failure to
split failures into DEPTH GAP (a chain appears at depth 4) vs VOCABULARY GAP
(still no chain).  Solver contact with AGI-2 data is exactly these 20 tasks
plus their depth-4 reruns; AGI-2 eval is never touched by anything here.

PROBE 3 -- contextual rules (gap s3.3).  The subset-rule family, exactly the
gap analysis's 104 checks/pair: one dihedral k (0..7) applied ONLY to a
selected subset of the canvas -- the selection is either one literal color
(10 choices, 0..9) or one component size class (small <= 2 cells,
3 <= medium <= 8, large >= 9 -- declared thresholds on the 4-connected
same-color component size) -- the rest of the grid identity.  Grounding
(declared): out[r][c] = dihedral_k(input)[r][c] on selected cells, the input
value everywhere else (collision-free, deterministic: the selected pattern is
transformed about the canvas center in place).  CONDITIONAL-COLLAPSE =
structural pairs -- where every GLOBAL rule of the survey vocabulary already
failed -- that some subset rule reproduces exactly.  The per-pair count is
the headline; the stricter task-level M13 reading (ONE subset rule, same
k and same predicate, reproduces EVERY train pair of a task) is reported
alongside, because that is the law Mortar's recurrence actually enforces.

EVIDENCE LAW (this lane's contract): 0 LLM calls anywhere; every number is
labeled MEASURED (deterministic CPU check over the named data), DERIVED
(arithmetic on measured numbers), or DECLARED (a parameter fixed before the
run).  No test-output tuning: the sampling rules and the 104-family were
written before any probe ran and are not touched afterward; probe 2's scorer
is external; abstention stays first-class.

Run:  python agi2_probes.py            # all three probes
      python agi2_probes.py --probe1   # symbolic collapse only
      python agi2_probes.py --probe2   # compositional A/B only
      python agi2_probes.py --probe3   # contextual conditional-collapse only
"""
import glob
import json
import os
import random
import sys
import time
from collections import Counter

from arc_loader import (COLOR_NAMES, DIHEDRAL_NAMES, classify_pair_via_bbox,
                        components, dihedral, grid_dims, load_task, task_ids)
import arc_compose
import arc_solve

ROOT = os.path.dirname(os.path.abspath(__file__))
AGI2_TRAIN_DIR = os.path.join(ROOT, "data", "arc_agi2", "training")

# ---- declared before any run -------------------------------------------------
SEED = 45                 # probe 2 cohort sampling seed (gap analysis: "seed 45")
N_PER_COHORT = 10         # 10 vs 10
DEPTH_BASE = arc_compose.MAX_DEPTH   # 3 -- the shipped, untested ceiling
DEPTH_RECHECK = 4         # one re-run per failure
SIZE_CLASSES = (("small", lambda n: n <= 2),
                ("medium", lambda n: 3 <= n <= 8),
                ("large", lambda n: n >= 9))
SIZE_NAMES = [n for n, _ in SIZE_CLASSES]


# ---------------------------------------------------------------------------
# AGI-2 loading (arc_loader's split dirs are ARC-1's; this loader applies the
# SAME validation discipline to data/arc_agi2/training -- no format work, as
# the gap analysis found)
# ---------------------------------------------------------------------------
def agi2_task_ids():
    return sorted(os.path.basename(p)[:-5]
                  for p in glob.glob(os.path.join(AGI2_TRAIN_DIR, "*.json")))


def load_agi2_task(tid):
    p = os.path.join(AGI2_TRAIN_DIR, tid + ".json")
    with open(p) as fh:
        d = json.load(fh)
    for split in ("train", "test"):
        for pair in d[split]:
            for key in ("input", "output"):
                if key not in pair:
                    if split == "train" and key == "output":
                        raise ValueError("%s: train pair missing output" % tid)
                    continue
                g = pair[key]
                if not isinstance(g, list) or not g or not isinstance(g[0], list):
                    raise ValueError("%s: %s/%s not a grid" % (tid, split, key))
                w = len(g[0])
                for row in g:
                    if len(row) != w:
                        raise ValueError("%s: ragged grid" % tid)
                    for v in row:
                        if not isinstance(v, int) or not 0 <= v <= 9:
                            raise ValueError("%s: bad cell value %r" % (tid, v))
    d["task_id"] = tid
    return d


# ---------------------------------------------------------------------------
# PROBE 1 -- symbolic interpretation: color canonicalization collapse
# ---------------------------------------------------------------------------
def canonical_grid(g):
    """Nonzero colors -> 1,2,3,... by first appearance (row-major).
    Background 0 stays 0 (DECLARED: the canvas is not a symbol)."""
    m = {}
    out = []
    for row in g:
        nr = []
        for v in row:
            if v == 0:
                nr.append(0)
                continue
            if v not in m:
                m[v] = len(m) + 1
            nr.append(m[v])
        out.append(nr)
    return out


def probe1():
    t0 = time.time()
    ids = agi2_task_ids()
    trans = Counter()             # (literal label, canonical label) transitions
    n_pairs = n_struct = collapsed = tasks_hit = 0
    examples = []
    for i, tid in enumerate(ids):
        t = load_agi2_task(tid)
        task_hit = False
        for pi, pair in enumerate(t["train"]):
            n_pairs += 1
            lit, _ = classify_pair_via_bbox(pair["input"], pair["output"])
            can, _ = classify_pair_via_bbox(canonical_grid(pair["input"]),
                                            canonical_grid(pair["output"]))
            trans[(lit, can)] += 1
            if lit == "structural":
                n_struct += 1
                if can != "structural":
                    collapsed += 1
                    task_hit = True
                    if len(examples) < 10:
                        examples.append((tid, pi, lit, can))
        if task_hit:
            tasks_hit += 1
        if (i + 1) % 200 == 0:
            print("  ... %d/%d tasks (%.0fs)" % (i + 1, len(ids),
                                                 time.time() - t0), flush=True)

    down = sum(n for (a, b), n in trans.items()
               if a != "structural" and b == "structural")
    print()
    print("=" * 74)
    print("PROBE 1 -- SYMBOLIC INTERPRETATION: color-canonicalization collapse")
    print("=" * 74)
    print("data      : AGI-2 training, %d tasks / %d train pairs  [MEASURED]"
          % (len(ids), n_pairs))
    print("declared  : nonzero colors -> first-appearance rank 1,2,3,...;")
    print("            background 0 fixed; survey cheap checks re-run on the")
    print("            canonical forms (classify_pair_via_bbox, unchanged)")
    print()
    print("literal-structural pairs                        : %d" % n_struct)
    print("collapsed to non-structural under canonical colors: %d  (%.2f%%)"
          % (collapsed, 100.0 * collapsed / max(n_struct, 1)))
    print("   -> into geometric      : %d" % trans.get(("structural", "geometric"), 0))
    print("   -> into color_remap    : %d" % trans.get(("structural", "color_remap"), 0))
    print("   -> into both           : %d" % trans.get(("structural", "both"), 0))
    print("   -> into identical      : %d" % trans.get(("structural", "identical"), 0))
    print("reverse (non-structural -> structural)          : %d  "
          "(closure check; expected 0)" % down)
    print("tasks with >=1 collapsed pair                   : %d / %d"
          % (tasks_hit, len(ids)))
    print()
    print("first examples (task, pair, literal -> canonical):")
    for tid, pi, a, b in examples:
        print("    %s pair%d  %s -> %s" % (tid, pi, a, b))
    print()
    print("reading [DERIVED]: the collapse rate SIZES the symbolic gap --")
    print("  ~0  => AGI-2's symbols are not hidden in color identities; the")
    print("        gap is counting/ordering/direction semantics, a paradigm gap.")
    print("  big => one operator wide (relabel-to-role); arc_compose could")
    print("        carry it as a declared stage.")
    print("[evidence] MEASURED: deterministic cheap checks, 0 LLM calls, "
          "%.0fs" % (time.time() - t0))
    return {"pairs": n_pairs, "structural": n_struct, "collapsed": collapsed,
            "rate": collapsed / max(n_struct, 1), "reverse": down,
            "tasks_hit": tasks_hit}


# ---------------------------------------------------------------------------
# PROBE 3 -- contextual rules: the 104-check subset-rule family
# ---------------------------------------------------------------------------
def _subset_equal(t, g, o, mask):
    """out[r][c] = t[r][c] on mask cells, g[r][c] elsewhere == o, exactly."""
    for rg, rt, ro, rm in zip(g, t, o, mask):
        for i, mv in enumerate(rm):
            if mv:
                if rt[i] != ro[i]:
                    return False
            elif rg[i] != ro[i]:
                return False
    return True


def _color_masks(g):
    return [[[v == c for v in row] for row in g] for c in range(10)]


def _size_masks(g):
    h, w = grid_dims(g)
    masks = {n: [[False] * w for _ in range(h)] for n in SIZE_NAMES}
    for s in components(g):
        name = next(n for n, pred in SIZE_CLASSES if pred(s["size"]))
        for (r, c) in s["cells"]:
            masks[name][r][c] = True
    return [masks[n] for n in SIZE_NAMES]


FAMILY_NAMES = ["color:%d" % c for c in range(10)] + \
               ["size:%s" % n for n in SIZE_NAMES]     # 10 + 3 predicates

DIM_PRESERVING_K = (0, 2, 4, 5)   # identity, rot180, flip-h, flip-v


def subset_rule_hits(g, o):
    """The declared 104 checks (8 dihedrals x 13 selection predicates).
    -> (hits, oof): hits = set of ((predicate, k)) that reproduce the pair
    exactly; oof True when the pair is out of the family's reach (dims differ).
    DECLARED: a transposing dihedral (k=1,3,6,7) is a canvas-coordinate map
    only on a square grid, so on h!=w grids those 4 k are skipped (52 checks
    instead of 104) -- reported as a non-square count, never silently.
    A same-dims structural pair always has g != o, so k=0 cannot fire."""
    if grid_dims(g) != grid_dims(o):
        return set(), True
    h, w = grid_dims(g)
    ks = range(8) if h == w else DIM_PRESERVING_K
    ts = [(k, dihedral(g, k)) for k in ks]
    masks = _color_masks(g) + _size_masks(g)
    hits = set()
    for k, t in ts:
        for name, m in zip(FAMILY_NAMES, masks):
            if _subset_equal(t, g, o, m):
                hits.add((name, k))
    return hits, False


def probe3():
    t0 = time.time()
    ids = agi2_task_ids()
    n_pairs = n_struct = oof = collapsed = nonsq = 0
    fam_hist = Counter()
    k_hist = Counter()
    tasks_all_struct = tasks_m13 = 0
    m13_families = Counter()
    examples = []
    for i, tid in enumerate(ids):
        t = load_agi2_task(tid)
        per_pair_hits = []
        all_struct = True
        task_oof = False
        for pi, pair in enumerate(t["train"]):
            n_pairs += 1
            lit, _ = classify_pair_via_bbox(pair["input"], pair["output"])
            if lit != "structural":
                all_struct = False
                continue
            n_struct += 1
            hits, out_of_family = subset_rule_hits(pair["input"], pair["output"])
            if out_of_family:
                oof += 1
                task_oof = True
                continue
            if grid_dims(pair["input"])[0] != grid_dims(pair["input"])[1]:
                nonsq += 1   # 4 transposing k skipped on non-square canvases
            per_pair_hits.append(hits)
            if hits:
                collapsed += 1
                name, k = sorted(hits)[0]
                fam_hist[name.split(":")[0]] += 1
                k_hist[DIHEDRAL_NAMES[k]] += 1
                if len(examples) < 10:
                    examples.append((tid, pi, len(hits), sorted(hits)[:3]))
        if all_struct and not task_oof and per_pair_hits:
            tasks_all_struct += 1
            shared = set.intersection(*per_pair_hits) if per_pair_hits else set()
            if shared:
                tasks_m13 += 1
                m13_families[sorted(shared)[0][0].split(":")[0]] += 1
        if (i + 1) % 200 == 0:
            print("  ... %d/%d tasks (%.0fs)" % (i + 1, len(ids),
                                                 time.time() - t0), flush=True)

    print()
    print("=" * 74)
    print("PROBE 3 -- CONTEXTUAL RULES: subset-rule conditional collapse")
    print("=" * 74)
    print("data      : AGI-2 training, %d tasks / %d train pairs  [MEASURED]"
          % (len(ids), n_pairs))
    print("declared  : the gap analysis's 104 checks/pair -- dihedral k=0..7")
    print("            applied ONLY to cells of one color (10) or one component")
    print("            size class (small<=2 / medium 3-8 / large>=9 cells);")
    print("            rest identity; selected cells take the dihedral's value")
    print("            in place (out[r][c] = dihedral_k(in)[r][c] on selection)")
    print()
    print("structural pairs (every GLOBAL survey rule failed): %d" % n_struct)
    print("  out of the family's reach (dims differ)         : %d" % oof)
    print("  on non-square canvases (4 transposing k skipped): %d" % nonsq)
    print("  CONDITIONAL-COLLAPSE (a subset rule reproduces) : %d  (%.2f%% "
          "of structural)" % (collapsed, 100.0 * collapsed / max(n_struct, 1)))
    print("    by predicate kind : %s" % dict(fam_hist))
    print("    by dihedral       : %s" % dict(k_hist))
    print("  M13 task-level (ONE subset rule fits EVERY train pair): %d tasks"
          % tasks_m13)
    print("    (of %d tasks with all pairs structural + in-family)"
          % tasks_all_struct)
    print()
    print("first examples (task, pair, #hits, first hit families):")
    for tid, pi, nh, h3 in examples:
        print("    %s pair%d  %d hit(s): %s" % (tid, pi, nh, h3))
    print()
    print("reading [DERIVED]: the conditional-collapse count = pairs that need")
    print("  a context-conditioned rule Mortar cannot currently express.  ~0")
    print("  means context is selection-on-structure (relations, position,")
    print("  markers) -- push the predicate vocabulary toward the adapter's")
    print("  relation records instead of colors/size classes.")
    print("[evidence] MEASURED: deterministic CPU checks, 0 LLM calls, %.0fs"
          % (time.time() - t0))
    return {"structural": n_struct, "oof": oof, "collapsed": collapsed,
            "tasks_m13": tasks_m13, "tasks_all_struct": tasks_all_struct}


# ---------------------------------------------------------------------------
# PROBE 2 -- compositional depth: matched A/B compose run + depth-4 recheck
# ---------------------------------------------------------------------------
def structural_majority_sample(pool, loader, n=N_PER_COHORT, seed=SEED):
    """DECLARED sampling rule: sorted pool, seed-45 shuffle, first n tasks
    whose every train pair classifies structural (the survey's task-majority
    rule).  The sample is whatever the seed draws under that rule."""
    ids = sorted(pool)
    random.Random(seed).shuffle(ids)
    picked = []
    for tid in ids:
        t = loader(tid)
        labels = [classify_pair_via_bbox(p["input"], p["output"])[0]
                  for p in t["train"]]
        if labels and all(l == "structural" for l in labels):
            picked.append(tid)
            if len(picked) == n:
                break
    return picked


def run_cohort(title, ids, loader, max_depth):
    print()
    print("-" * 74)
    print("%s  (depth<=%d, one pass, external scorer)" % (title, max_depth))
    print("-" * 74)
    results = []
    for tid in ids:
        task = loader(tid)
        t0 = time.time()
        rep = arc_compose.solve_composite(task, max_depth=max_depth)
        verdict, why = arc_solve.score(task, rep)
        results.append({"tid": tid, "verdict": verdict,
                        "chain_len": len(rep["chain"]) if rep["chain"] else 0,
                        "settings": rep["settings_declared"],
                        "computes": rep["computes"],
                        "lookups": rep["lookups"], "capped": rep["capped"],
                        "truncated": rep["truncated"], "secs": time.time() - t0,
                        "words": rep.get("words"), "note": rep["note"]})
        r = results[-1]
        print("  %s  %-10s chain=%s  %d ground() in %.0fs%s"
              % (tid, verdict, r["chain_len"] if r["chain_len"] else "none",
                 r["computes"], r["secs"],
                 "  CAP:" + r["capped"] if r["capped"] else ""), flush=True)
        if r["words"]:
            print("      %s" % r["words"])
    return results


def probe2():
    t0 = time.time()
    arc1_pool = task_ids("training")
    arc1_any = set(arc1_pool) | set(task_ids("evaluating"))
    # cohort B = the 233 AGI-2 tasks carried over from NEITHER ARC-1 set
    # (gap analysis s1.1: 391 train + 376 eval IDs reappear inside AGI-2
    # training; the designed axes live in the 233 that remain)
    new_agi2 = [t for t in agi2_task_ids() if t not in arc1_any]
    print("pools [MEASURED]: ARC-1 training %d tasks; AGI-2 new (in neither "
          "ARC-1 set) %d tasks" % (len(arc1_pool), len(new_agi2)))
    a_ids = structural_majority_sample(arc1_pool, load_task)
    b_ids = structural_majority_sample(new_agi2, load_agi2_task)
    print("cohort A (ARC-1, seed %d, all-pairs-structural): %s" % (SEED, a_ids))
    print("cohort B (AGI-2 new, seed %d, same rule)       : %s" % (SEED, b_ids))

    a = run_cohort("COHORT A -- ARC-1 training", a_ids, load_task, DEPTH_BASE)
    b = run_cohort("COHORT B -- AGI-2 new-designed training", b_ids,
                   load_agi2_task, DEPTH_BASE)

    def summarize(tag, res):
        solved = sum(1 for r in res if r["verdict"] == "solved")
        hist = Counter(r["chain_len"] for r in res)
        print("  %s: solve %d/%d (%.0f%%); chain-length histogram %s "
              "(0 = no chain, honest abstention)"
              % (tag, solved, len(res), 100.0 * solved / len(res), dict(hist)))
        print("      cost [MEASURED]: %s"
              % "; ".join("%s: %d settings declared, %d ground() calls%s"
                          % (r["tid"], r["settings"], r["computes"],
                             ", cap: " + r["capped"] if r["capped"] else "")
                          for r in res))
        for r in res:
            for t in r["truncated"]:
                print("      TRUNCATED %s: %s" % (r["tid"], t))
        return solved, hist

    print()
    print("-" * 74)
    print("DEPTH-3 RESULT (one pass, no tuning)")
    print("-" * 74)
    a_solved, a_hist = summarize("A (ARC-1)", a)
    b_solved, b_hist = summarize("B (AGI-2 new)", b)

    # one depth-4 re-run on every depth-3 failure
    print()
    print("-" * 74)
    print("DEPTH-4 RECHECK -- one re-run per depth-3 failure (declared)")
    print("-" * 74)
    depth_gap, vocab_gap = {"A": [], "B": []}, {"A": [], "B": []}
    for tag, res, loader in (("A", a, load_task), ("B", b, load_agi2_task)):
        fails = [r for r in res if r["verdict"] != "solved"]
        for r in fails:
            task = loader(r["tid"])
            rep = arc_compose.solve_composite(task, max_depth=DEPTH_RECHECK)
            verdict, why = arc_solve.score(task, rep)
            got = rep["chain"] is not None
            bucket = depth_gap if got else vocab_gap
            bucket[tag].append((r["tid"], verdict,
                                len(rep["chain"]) if got else 0, rep["capped"]))
            print("  %s %s: depth4 chain=%s verdict=%s%s"
                  % (tag, r["tid"], len(rep["chain"]) if got else "none",
                     verdict, "  CAP:" + rep["capped"] if rep["capped"] else ""),
                  flush=True)

    print()
    print("=" * 74)
    print("PROBE 2 -- COMPOSITIONAL DEPTH: matched A/B summary")
    print("=" * 74)
    print("data      [MEASURED]: A = ARC-1 training (%d-task pool), B = the %d"
          % (len(arc1_pool), len(new_agi2)))
    print("            new AGI-2-designed tasks; both cohorts sampled by the")
    print("            declared seed-%d all-pairs-structural rule." % SEED)
    print("engine    [DECLARED]: arc_compose unchanged -- stage vocabulary =")
    print("            arc_draw's 10 drawing ops + dihedral/crop_bbox/recolor")
    print("            + pair-0-derived recolor; BFS, shortest chain wins;")
    print("            M13 all-pairs law; caps disclosed when they fire.")
    print()
    print("solve rate  depth<=3 :  A %d/%d (%.0f%%)   vs   B %d/%d (%.0f%%)"
          % (a_solved, len(a), 100.0 * a_solved / len(a),
             b_solved, len(b), 100.0 * b_solved / len(b)))
    print("chain-length histogram A: %s" % dict(sorted(a_hist.items())))
    print("chain-length histogram B: %s" % dict(sorted(b_hist.items())))
    print()
    print("failures re-run at depth 4 (one pass each):")
    for tag in ("A", "B"):
        print("  %s: depth gap (chain appeared) %d -- %s"
              % (tag, len(depth_gap[tag]),
                 ["%s:%s(len %d)" % (x[0], x[1], x[2]) for x in depth_gap[tag]]
                 or "none"))
        v_done = [x for x in vocab_gap[tag] if not x[3]]
        v_cap = [x for x in vocab_gap[tag] if x[3]]
        print("  %s: vocabulary gap (depth 4 completed, still no chain) %d "
              "-- %s" % (tag, len(v_done), [x[0] for x in v_done] or "none"))
        print("  %s: no chain WITHIN the declared budget (depth-4 compute cap "
              "fired) %d -- %s"
              % (tag, len(v_cap), [x[0] for x in v_cap] or "none"))
    print()
    print("cost note [MEASURED, honest]: per-task declared settings + actual")
    print("  ground() calls printed per cohort above (post-memoization); every")
    print("  cap/truncation the engine fired is printed; depth-4 reruns got a")
    print("  fresh declared budget each.  0 LLM calls.  %.0fs wall total."
          % (time.time() - t0))
    print("reading [DERIVED]: if depth-4 converts B failures, the ceiling is")
    print("  depth; if B fails with no chain while A does not, the blocker is")
    print("  the stage VOCABULARY (or the representation behind it), and M3")
    print("  should widen ops/predicates, not deepen the search.")
    return {"a_solved": a_solved, "b_solved": b_solved, "a_hist": a_hist,
            "b_hist": b_hist,
            "a_depth": depth_gap["A"], "b_depth": depth_gap["B"],
            "a_vocab": vocab_gap["A"], "b_vocab": vocab_gap["B"]}


# ---------------------------------------------------------------------------
PROBES = {"--probe1": probe1, "--probe2": probe2, "--probe3": probe3}


def main():
    flags = [a for a in sys.argv[1:] if a in PROBES]
    if not flags:
        flags = ["--probe1", "--probe3", "--probe2"]   # cheap probes first
    print("=" * 74)
    print("MORTAR / ARC AGI-2 -- THE THREE PROBES (gap analysis s3, measured)")
    print("0 LLM calls; deterministic CPU checks; declared rules fixed before")
    print("any run; external scoring; abstention first-class.")
    print("=" * 74)
    for f in flags:
        PROBES[f]()
    print()
    print("[law] every number above is MEASURED over the named data, DERIVED")
    print("      arithmetic, or DECLARED beforehand; no test-output tuning --")
    print("      probe 2's scorer is external and its sample was fixed by seed")
    print("      before the run; AGI-2 eval was never touched.")


if __name__ == "__main__":
    main()
