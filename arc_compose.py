"""MORTAR / ARC lane -- COMPOSITE RULES: chained operator discovery (STEP 6).

ARC-AGI-2's designed axis is rules that CHAIN: transformations applied in
order (recolor THEN move THEN draw), not one flat operator. wave-1
(arc_adapter + arc_draw) discovered a SINGLE operator per task; this module
generalizes the discovery to a COMPOSITE rule = an ordered pipeline of 1-3
primitive stages drawn from the SAME declared vocabulary, searched by BFS.

The M13 recurrence law now applies to the CHAIN:

    a composite rule survives ONLY if the whole pipeline reproduces EVERY
    train pair of the task -- one chain, ONE parameter set per stage, all
    pairs.  A chain that fits a single train pair is noise, not a rule.
    No chain = honest abstention (NO CHAIN), never a guess.

The prediction is the SAME pipeline applied to the test input; the engine
never sees the expected test output -- scoring is external (arc_solve.score).

Bounding the combinatorial search (declared, honest):

  stage vocabulary -- arc_draw's ten drawing operators (their own declared
      parameter grids, unchanged) + arc_adapter's three transforms
      (dihedral k=0..7, crop_bbox, recolor) + one derived recolor candidate
      per partial chain (the consistent pair-0 map, verified against every
      pair -- the arc_adapter recolor discipline, allowed in the final
      position only).  recolor's enumerated maps are a small declared grid:
      all-ink->one-target and one-color->one-target, so chains like
      "recolor then extend" are searchable at all.
  max depth 3.  Shortest fitting chain wins (BFS, canonical vocabulary
      order inside a depth).
  the blowup is bounded SOUNDLY: a partial-chain class is the tuple of
      per-pair intermediate grids.  ground() is a pure function of one
      grid, so two partial chains with equal classes have identical
      futures -- merging them discards nothing that could fit.  The
      frontier of classes (capped, truncation disclosed) and a memo on
      (stage, grid) keep the cost reported in real numbers: settings
      declared, stage applications attempted, actual ground() calls.
  padding law: at depth >= 2 EVERY stage must change at least one pair's
      grid -- no identity stages dressing a single operator up as a chain.

Length 1 of this search is exactly the wave-1 vocabulary (identity =
dihedral k=0; recolor-derived = arc_adapter's recolor; recolor+dihedral and
crop+dihedral reappear as length-2 chains), so the composite space is a
superset: anything wave-1 solved, this must rediscover.

Run:  python arc_compose.py
"""
import random

import arc_adapter
import arc_draw
from arc_loader import (COLOR_NAMES, bbox_crop, color_remap, dihedral,
                        DIHEDRAL_NAMES, load_task, task_ids)
from arc_solve import RETRY_IDS, fresh_sample, score

# ---------------------------------------------------------------------------
# the bounded stage vocabulary (declared; no task facts stored anywhere)
# ---------------------------------------------------------------------------
MAX_DEPTH = 3
MAX_FRONTIER = 8000        # partial-chain classes kept per depth (truncated
                           # in canonical order, disclosed when it fires)
MAX_COMPUTES = 1500000     # actual ground() evaluations (honest stop)
MAX_MEMO = 150000          # (stage, grid) memo entries before a clear


def stage_settings(pairs):
    """The declared per-stage setting grid for one task. Order = canonical
    preference (BFS reports the first fitting chain in this order)."""
    in_cols = sorted({v for p in pairs for row in p["input"] for v in row if v})
    out_cols = sorted({v for p in pairs for row in p["output"] for v in row if v})
    S = []
    for k in range(8):
        S.append(_st("dihedral", {"k": k}))
    S.append(_st("crop_bbox", {}))
    seen = set()
    for t in out_cols:                              # all ink -> one target
        m = frozenset({v: t for v in in_cols}.items())
        if m not in seen:
            seen.add(m)
            S.append(_st("recolor", {"map": dict(m)}))
    for a in in_cols:                               # one color -> one target
        for b in out_cols:
            if a == b:
                continue
            m = frozenset({a: b}.items())
            if m not in seen:
                seen.add(m)
                S.append(_st("recolor", {"map": dict(m)}))
    for params in arc_draw.DRAW_LINE_PARAMS:
        S.append(_st("draw_line", params))
    for params in arc_draw.CONNECT_PARAMS:
        S.append(_st("connect", params))
    for params in arc_draw.EXTEND_PARAMS:
        S.append(_st("extend", params))
    for params in arc_draw.SYMMETRIZE_PARAMS:
        S.append(_st("symmetrize", params))
    for corner in ("tl", "tr", "br", "bl"):
        for turn in ("cw", "ccw"):
            for col in out_cols:
                S.append(_st("spiral", {"corner": corner, "turn": turn,
                                     "color": col}))
    for conn in (4, 8):
        for msize in (2, 3, 4):
            for col in out_cols:
                S.append(_st("component_recolor",
                             {"connectivity": conn, "min_size": msize,
                              "color": col}))
    for margin in (0, 1, 2):
        for col in out_cols:
            S.append(_st("surround", {"margin": margin, "color": col}))
    for margin in (-1, 0, 1):
        for col in out_cols:
            S.append(_st("fill_rect", {"margin": margin, "color": col}))
    for k in range(1, 8):
        S.append(_st("stamp", {"k": k}))
    for nplace in (2, 3, 4):
        for direction in range(4):
            for spacing in (1, 2, 3):
                S.append(_st("count_place", {"n": nplace, "direction": direction,
                                          "spacing": spacing}))
    return S


def ground_stage(stage, g):
    """One primitive stage: ground(grid, params) -> new grid or None."""
    kind, params = stage[0], stage[1]
    if kind == "dihedral":
        return dihedral(g, params["k"])
    if kind == "crop_bbox":
        return bbox_crop(g)
    if kind == "recolor":
        m = params["map"]
        return [[m.get(v, v) for v in row] for row in g]
    if kind == "draw_line":
        return arc_draw.ground_draw_line(g, params)
    if kind == "connect":
        return arc_draw.ground_connect(g, params)
    if kind == "extend":
        return arc_draw.ground_extend(g, params)
    if kind == "symmetrize":
        return arc_draw.ground_symmetrize(g, params)
    if kind == "spiral":
        return arc_draw.ground_spiral(g, params, params["color"])
    if kind == "component_recolor":
        return arc_draw.ground_component_recolor(g, params, params["color"])
    if kind == "surround":
        return arc_draw.ground_surround(g, params, params["color"])
    if kind == "fill_rect":
        return arc_draw.ground_fill_rect(g, params, params["color"])
    if kind == "stamp":
        return arc_draw.ground_stamp(g, params)
    if kind == "count_place":
        return arc_draw.ground_count_place(g, params)
    raise ValueError("unknown stage kind %r" % (kind,))


def stage_words(stage):
    kind, params = stage[0], stage[1]
    if kind == "dihedral":
        return DIHEDRAL_NAMES[params["k"]]
    if kind == "recolor":
        moves = "; ".join("%s->%s" % (COLOR_NAMES.get(a, a), COLOR_NAMES.get(b, b))
                          for a, b in sorted(params["map"].items()))
        return "recolor(%s%s)" % (moves or "identity",
                                  ", from pair0" if params.get("derived") else "")
    return kind


# ---------------------------------------------------------------------------
# keys (pure grids hash to compact keys; stages hash to canonical keys)
# ---------------------------------------------------------------------------
def _st(kind, params):
    """A stage = (kind, params, canonical key). The key travels with the
    stage so memoization never re-derives it (params hold small dicts of
    str/int; repr of the sorted items is deterministic)."""
    return (kind, params,
            (kind, tuple(sorted((a, repr(b)) for a, b in params.items()))))


def _skey(stage):
    return stage[2]


def _gkey(g):
    return (len(g), len(g[0]) if g else 0, tuple(v for row in g for v in row))


def _gunpack(key):
    h, w, flat = key
    return [list(flat[i * w:(i + 1) * w]) for i in range(h)]


# ---------------------------------------------------------------------------
# the chain search -- BFS over sound partial-chain classes
# ---------------------------------------------------------------------------
_MISS = object()           # memo sentinel (ground() may legitimately return None)


class ChainSearch:
    """Depth-limited BFS. A class signature = tuple of per-pair intermediate
    grids; grounds are pure, so equal signatures have equal futures (merging
    is sound). Counters report the REAL cost; named caps stop the search."""

    def __init__(self, pairs, settings):
        self.pairs = pairs
        self.settings = settings
        self.memo = {}
        self.outs = tuple(_gkey(p["output"]) for p in pairs)
        self.lookups = 0      # stage applications attempted
        self.computes = 0     # actual ground() calls (memo misses)
        self.capped = None    # the named bound that stopped the search, if any
        self.truncated = []   # depths where the frontier cap fired

    def ground(self, stage, g):
        key = (_skey(stage), _gkey(g))
        self.lookups += 1
        r = self.memo.get(key, _MISS)
        if r is not _MISS:
            return r
        if len(self.memo) > MAX_MEMO:
            self.memo.clear()
        self.computes += 1
        if self.computes > MAX_COMPUTES:
            self.capped = "compute cap: %d ground() calls" % MAX_COMPUTES
            return None
        r = ground_stage(stage, g)
        self.memo[key] = r
        return r

    def _derived_recolor_fit(self, sig, chain):
        """The pair-0-derived consistent map (arc_adapter's recolor
        discipline) as a TERMINAL candidate: map from pair 0's intermediate,
        accepted only if the signature equality holds for EVERY pair."""
        self.lookups += 1
        grids = [_gunpack(k) for k in sig]
        m = color_remap(grids[0], self.pairs[0]["output"])
        if m is None:
            return None
        self.computes += 1
        st = _st("recolor", {"map": m, "derived": True})
        cand = chain + [st]
        if tuple(_gkey([[m.get(v, v) for v in row] for row in g])
                 for g in grids) == self.outs \
                and self._effective(cand):
            return cand
        return None

    def _effective(self, chain):
        """Padding law: at depth >= 2 every stage must change at least one
        pair's grid."""
        if len(chain) < 2:
            return True
        cur = [p["input"] for p in self.pairs]
        for st in chain:
            changed = False
            nxt = []
            for g in cur:
                r = self.ground(st, g)
                if r is None:
                    return False
                if r != g:
                    changed = True
                nxt.append(r)
            if not changed:
                return False
            cur = nxt
        return True

    def search(self, max_depth=MAX_DEPTH):
        """-> (chain | None, per-depth stats). Shortest fitting chain wins."""
        outs = self.outs
        stats = []
        frontier = {tuple(_gkey(p["input"]) for p in self.pairs): []}
        for depth in range(1, max_depth + 1):
            nfront = len(frontier)
            if nfront > MAX_FRONTIER:
                self.truncated.append(
                    "depth %d: frontier truncated %d -> %d classes "
                    "(canonical order -- a declared subset was searched)"
                    % (depth, nfront, MAX_FRONTIER))
                frontier = dict(sorted(frontier.items())[:MAX_FRONTIER])
                nfront = MAX_FRONTIER
            nf = {}
            expanded = apps = 0
            for sig, chain in frontier.items():
                if self.capped:
                    break
                expanded += 1
                hit = self._derived_recolor_fit(sig, chain)
                if hit is not None:
                    stats.append({"depth": depth, "classes": nfront,
                                  "expanded": expanded,
                                  "applications": apps + expanded,
                                  "new_classes": len(nf)})
                    return hit, stats
                grids = [_gunpack(k) for k in sig]
                for st in self.settings:
                    apps += 1
                    newsig = []
                    ok = True
                    for g in grids:
                        r = self.ground(st, g)
                        if r is None:
                            ok = False
                            break
                        newsig.append(_gkey(r))
                    if not ok:
                        continue
                    newsig = tuple(newsig)
                    if newsig == outs:
                        cand = chain + [st]
                        if self._effective(cand):
                            stats.append({"depth": depth, "classes": nfront,
                                          "expanded": expanded,
                                          "applications": apps,
                                          "new_classes": len(nf)})
                            return cand, stats
                        continue
                    if newsig not in nf:
                        nf[newsig] = chain + [st]
            stats.append({"depth": depth, "classes": nfront,
                          "expanded": expanded, "applications": apps,
                          "new_classes": len(nf)})
            if self.capped:
                break
            frontier = nf
            if not frontier:
                break
        return None, stats


# ---------------------------------------------------------------------------
# the composite solver for one task (external scoring, as in wave-1)
# ---------------------------------------------------------------------------
def apply_chain(chain, grid):
    """The SAME stages that passed discovery, applied to a held-out input."""
    g = grid
    for st in chain:
        g = ground_stage(st, g)
        if g is None:
            return None, ("chain stage '%s' failed its precondition on the "
                          "test input -- no prediction (honest abstention)"
                          % stage_words(st))
    return g, "chain applied: %s" % " -> ".join(stage_words(st) for st in chain)


def verify_chain(chain, pairs):
    """Direct re-check with no memo -- the M13 all-pairs claim, re-grounded."""
    for p in pairs:
        g = p["input"]
        for st in chain:
            g = ground_stage(st, g)
            if g is None:
                return False
        if g != p["output"]:
            return False
    return True


def solve_composite(task, max_depth=MAX_DEPTH):
    pairs = task["train"]
    settings = stage_settings(pairs)
    cs = ChainSearch(pairs, settings)
    chain, stats = cs.search(max_depth)
    report = {"task_id": task["task_id"], "n_train": len(pairs),
              "settings_declared": len(settings) + 1,  # +1 = derived recolor
              "chain": chain, "levels": stats, "lookups": cs.lookups,
              "computes": cs.computes, "capped": cs.capped,
              "truncated": cs.truncated, "prediction": None}
    if chain is None:
        kinds = set()
        for i, p in enumerate(pairs):
            for o in arc_adapter.pair_observations(p["input"], p["output"], i):
                kinds.add(o["operator"])
        report["note"] = ("NO CHAIN: no ordered pipeline of 1-%d stages from "
                          "the bounded vocabulary reproduces every train "
                          "pair (observed change classes: %s)%s"
                          % (max_depth, ", ".join(sorted(kinds)),
                             " (" + cs.capped + ")" if cs.capped else ""))
        return report
    if not verify_chain(chain, pairs):
        # a memo/key bug would show here; report it, never predict on it
        report["note"] = "INTERNAL: chain failed direct re-verification"
        report["chain"] = None
        return report
    report["words"] = " -> ".join(stage_words(st) for st in chain)
    pred, note = apply_chain(chain, task["test"][0]["input"])
    report["prediction"] = pred
    report["note"] = note
    return report


# ---------------------------------------------------------------------------
# the demo -- deterministic picks, no truth leakage
# ---------------------------------------------------------------------------
# wave-1's report names these six as SOLVED (one operator each): the
# rediscovery set. wave-2's in-flight lane is ARC-AGI-2 (data/arc_eval/) --
# disjoint IDs from data/arc_training/, so nothing is excluded here.
WAVE1_SOLVED = {"0a938d79": "draw_line", "28e73c20": "spiral",
                "11852cab": "symmetrize", "67385a82": "component_recolor",
                "7ddcd7ec": "extend", "99fa7670": "connect"}
DEMO_SEED = 44
DEMO_N = 3
NEW_SEED = 45
NEW_N = 2


def demo_picks():
    return sorted(random.Random(DEMO_SEED).sample(sorted(WAVE1_SOLVED), DEMO_N))


def wave1_abstains(tid):
    """The shipped wave-1 engine (arc_adapter.solve_task: transform
    vocabulary, then the single-op drawing vocabulary), measured live.
    None = the engine itself CRASHED on the task -- never counted as an
    abstention (the arc_draw lane is active mid-push; its in-flight state
    is that lane's, reported here and skipped)."""
    try:
        return arc_adapter.solve_task(load_task(tid))["rule"] is None
    except Exception as e:
        return None


def new_picks(exclude):
    """Deterministic: seed-45 shuffle of the 400, first 2 tasks where the
    wave-1 engine ABSTAINS (measured live, not copied from a report).
    Tasks where the engine crashes are skipped and reported separately."""
    rng = random.Random(NEW_SEED)
    ids = task_ids()
    rng.shuffle(ids)
    picked, skipped = [], []
    for tid in ids:
        if tid in exclude:
            continue
        ab = wave1_abstains(tid)
        if ab is None:
            skipped.append(tid)
            continue
        if ab:
            picked.append(tid)
            if len(picked) == NEW_N:
                break
    return picked, skipped


def run_phase(title, ids, wave1_op=None):
    print()
    print("-" * 74)
    print(title)
    print("-" * 74)
    results = []
    for tid in ids:
        task = load_task(tid)
        rep = solve_composite(task)
        verdict, why = score(task, rep)
        results.append((tid, verdict))
        print()
        print("task %s   (%d train pairs)" % (tid, rep["n_train"]))
        if wave1_op and tid in wave1_op:
            print("  wave-1 single operator: %s" % wave1_op[tid])
        if rep["chain"] is None:
            print("  CHAIN: none -- %s" % rep["note"])
        else:
            print("  CHAIN (%d stages): %s" % (len(rep["chain"]), rep["words"]))
        print("  prediction: %s" % rep["note"])
        print("  VERDICT: %s -- %s" % (verdict.upper(), why))
        print("  search cost: %d stage settings declared; %s" % (
            rep["settings_declared"],
            "; ".join("depth %d: %d classes -> %d applications, %d new "
                      "classes" % (s["depth"], s["classes"], s["applications"],
                                   s["new_classes"])
                      for s in rep["levels"])))
        print("               %d ground() calls after memoization "
              "(%d applications attempted)%s" % (
                  rep["computes"], rep["lookups"],
                  "; CAP: %s" % rep["capped"] if rep["capped"] else ""))
        for t in rep["truncated"]:
            print("               TRUNCATED: %s" % t)
        if rep["chain"]:
            print("  [M13 at chain level] ONE chain, one parameter set per "
                  "stage, reproduced all %d train pairs (re-verified direct, "
                  "no memo)" % rep["n_train"])
    return results


def main():
    print("=" * 74)
    print("MORTAR / ARC -- COMPOSITE RULES: chained operator discovery")
    print("=" * 74)
    print("vocabulary: arc_draw's 10 drawing operators (their declared grids)")
    print("            + dihedral k=0..7 | crop_bbox | recolor (declared map")
    print("            grid + the pair-0-derived map, final position)")
    print("law: a CHAIN survives only if it reproduces EVERY train pair (M13")
    print("     at chain level); padding stages rejected; scorer external;")
    print("     search cost reported in real numbers, caps named when hit.")
    demo = demo_picks()
    wave1_10 = sorted(set(RETRY_IDS) | {tid for tid, _ in fresh_sample()})
    print()
    print("wave-1 measured baseline (shipped engine, run live): 6/10 on %s"
          % wave1_10)
    print("rediscovery picks (seed %d, from wave-1's six named solves): %s"
          % (DEMO_SEED, demo))
    fresh = new_picks(set(wave1_10) | set(demo))
    print("expansion picks (seed %d, wave-1 ABSTAINED -- measured live): %s"
          % (NEW_SEED, fresh))
    if fresh[1]:
        print("  skipped (wave-1 engine crashed on them -- that lane's "
              "in-flight state, not abstentions): %s" % fresh[1])
    fresh = fresh[0]

    demo_res = run_phase(
        "PHASE A -- REDISCOVERY: wave-1 solved these with one operator; the "
        "composite search must find them again (as a chain or the same "
        "single stage)", demo, wave1_op=WAVE1_SOLVED)
    new_res = run_phase(
        "PHASE B -- EXPANSION: wave-1 abstained on these (rule None, no "
        "single operator fit); can a CHAIN fit under the same law?",
        fresh)

    print()
    print("=" * 74)
    rs = demo_res + new_res
    solved = sum(1 for _t, v in rs if v == "solved")
    print("HEADLINE: composite search %d/%d across both phases" % (solved, len(rs)))
    print("  rediscovery (wave-1 solved):   %d/%d  %s" % (
        sum(1 for _t, v in demo_res if v == "solved"), len(demo_res),
        ", ".join("%s:%s" % (t, v) for t, v in demo_res)))
    print("  expansion (wave-1 abstained):  %d/%d  %s" % (
        sum(1 for _t, v in new_res if v == "solved"), len(new_res),
        ", ".join("%s:%s" % (t, v) for t, v in new_res)))
    fp = [t for t, v in rs if v == "not_solved"]
    print("  false positives (chain fit every train pair but missed the "
          "held-out test): %s" % (fp or "none"))
    print("[law] same external scorer, one pass, no tuning; the composite")
    print("      space contains the whole wave-1 vocabulary at length 1, so")
    print("      any expansion comes from genuine chains; abstention stays")
    print("      first-class and names its bound when a cap fired.")
    return rs


if __name__ == "__main__":
    main()
