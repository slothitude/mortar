"""MORTAR / ARC lane -- ENTRY R2: the two MEASURED contextual bases
(ARC_CONTEXT_FINDINGS.md s6, ranked by measured frequency on the 30
seed-45 global-search-failing AGI-2 tasks).

The research's verdict: AGI-2's context in this class mostly does NOT live on
any static per-cell predicate.  The 24 nulls decompose into
  - per-cell DECISION recolors (multi-valued maps, 12/24 nulls): the same
    from-color goes to DIFFERENT to-colors inside one pair -- the to-color is
    decided per cell by LOCAL STRUCTURE, not owned by any fixed predicate;
  - object-relative GENERATIVE drawing (added ink, 11/24 nulls): the changed
    cells are NEW structure computed from the objects' geometry (halos,
    extension tips, reflections) -- the scope is generative geometry.
This module is exactly that vocabulary, M13-identical to arc_draw /
arc_primitives / arc_physics:

    ground(grid, params) -> new grid or None (inapplicable)
    a rule survives ONLY if ground(input_i, params) == output_i for EVERY
    train pair -- ONE parameter set, all pairs (recurrence = len(train)).
    No rule = honest abstention; the scorer is external (arc_solve.score);
    the engine never sees the held-out test output.

Vocabulary (declaration order = preference):
  cell_decision_recolor  every cell recolors to a target decided by ITS OWN
                         LOCAL FEATURES (same-color 4/8-neighbour counts,
                         distinct neighbour colors, line-middle role,
                         enclosed-hole contact).  The feature->new-color map
                         is DERIVED from the train pairs and accepted only if
                         it is CONSISTENT across all pairs: every feature key
                         observed anywhere must vote for exactly ONE new
                         color (one key -> two colors = inapplicable, never a
                         silent pick).
  object_relative_draw   generative ink drawn AROUND each object:
                         halo -- at outward distance k from each selected
                             edge (top / bottom / left / right run of the
                             object), a centered run of (extent - step*k)
                             cells, k rising until the width runs out
                             (step=2 is the tapered pyramid: 9772c176's
                             halos + extension tips) or step=0 keeps the
                             edge's own width (a thick ring), bounded by
                             `layers`;
                         companion -- one mark at a fixed (dr, dc) offset
                         from each object's anchor (bbox top-left or middle).
                         Paint never overwrites foreign ink; cells that fall
                         off the canvas or onto ink are skipped (clipped),
                         the layer still draws its remaining cells.

Registration lives in register(); arc_solve.py carries the hook (searched
only when every earlier vocabulary abstains).  Worked example targeted:
9772c176 -- cyan blobs, output draws yellow halos AROUND them PLUS tapered
extension tips in open space; all changed cells are background->yellow whose
positions are computed from the blobs' geometry.

Run:  python arc_round2.py    # the four-part bench (worked example, the
                              # research's 30-task cohort, fresh seed-47
                              # delta, wave-1 regression)
"""
import glob
import json
import os
import random

from arc_loader import COLOR_NAMES, components, grid_dims

# NOTE: agi2_probes is imported LAZILY (inside main/_cohort_ids) -- this
# module is registered by arc_solve at import time, and agi2_probes ->
# arc_compose -> arc_solve would be a circular import at module load.

ROOT = os.path.dirname(os.path.abspath(__file__))
AGI2_TRAIN_DIR = os.path.join(ROOT, "data", "arc_agi2", "training")

# ---------------------------------------------------------------------------
# 1. cell_decision_recolor -- local-structure feature sets
# ---------------------------------------------------------------------------
_NEIGH4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
_NEIGH8 = _NEIGH4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))

ROLE_NAMES = {0: "isolated", 1: "endpoint", 3: "tee", 4: "interior"}


def _at(g, r, c):
    return 0 <= r < len(g) and 0 <= c < len(g[0])


def _feat_n_same4(g, r, c):
    return sum(1 for dr, dc in _NEIGH4
               if _at(g, r + dr, c + dc) and g[r + dr][c + dc] == g[r][c])


def _feat_n_same8(g, r, c):
    return sum(1 for dr, dc in _NEIGH8
               if _at(g, r + dr, c + dc) and g[r + dr][c + dc] == g[r][c])


def _feat_n_diff8(g, r, c):
    return sum(1 for dr, dc in _NEIGH8
               if _at(g, r + dr, c + dc) and g[r + dr][c + dc] not in
               (0, g[r][c]))


def _feat_ndistinct8(g, r, c):
    return len({g[r + dr][c + dc] for dr, dc in _NEIGH8
                if _at(g, r + dr, c + dc) and g[r + dr][c + dc] not in
                (0, g[r][c])})


def _feat_role(g, r, c):
    """Same-color 4-neighbourhood role: isolated / endpoint / line-middle
    (2 opposite) / corner (2 orthogonal) / tee / interior."""
    n = _feat_n_same4(g, r, c)
    if n in (0, 1, 3, 4):
        return n
    opp = ((_at(g, r - 1, c) and g[r - 1][c] == g[r][c])
           == (_at(g, r + 1, c) and g[r + 1][c] == g[r][c])) or \
          ((_at(g, r, c - 1) and g[r][c - 1] == g[r][c])
           == (_at(g, r, c + 1) and g[r][c + 1] == g[r][c]))
    return 2 if opp else -2  # -2 = corner


def _hole_mask(g):
    """Background cells NOT 4-connected to the border through background
    (the research's enclosed-hole basis, _holes in arc_context_research)."""
    h, w = grid_dims(g)
    seen = [[g[r][c] != 0 for c in range(w)] for r in range(h)]
    stack = [(r, c) for r in range(h) for c in range(w)
             if g[r][c] == 0 and (r in (0, h - 1) or c in (0, w - 1))]
    for r, c in stack:
        seen[r][c] = True
    while stack:
        r, c = stack.pop()
        for dr, dc in _NEIGH4:
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w and not seen[nr][nc]:
                seen[nr][nc] = True
                stack.append((nr, nc))
    return [[g[r][c] == 0 and not seen[r][c] for c in range(w)]
            for r in range(h)]


def _feat_hole_adj(g, r, c):
    """True when the cell IS an enclosed hole or 4-touches one."""
    hm = _hole_mask(g)
    if hm[r][c]:
        return True
    return any(_at(g, r + dr, c + dc) and hm[r + dr][c + dc]
               for dr, dc in _NEIGH4)


# DECLARED feature vocabulary (the research's named per-cell features).
FEATURE_SETS = {
    "n_same4": _feat_n_same4,        # count of same-color 4-neighbours
    "n_same8": _feat_n_same8,        # count of same-color 8-neighbours
    "n_diff8": _feat_n_diff8,        # count of foreign-ink 8-neighbours
    "ndistinct8": _feat_ndistinct8,  # distinct neighbour ink colors (8)
    "role": _feat_role,              # line-middle / corner / endpoint / ...
    "hole_adj": _feat_hole_adj,      # inside a loop / touching one
}


def ground_cell_decision_recolor(g, params):
    """Every cell (background included) recolors to params['map'][(own,
    feature)].  The map was derived at discovery; an unobserved key is not
    in it -- the cell keeps its color."""
    f = FEATURE_SETS[params["feature_set"]]
    m = params["map"]
    out = [[m.get((v, f(g, r, c)), v) for c, v in enumerate(row)]
           for r, row in enumerate(g)]
    return out if out != g else None


def _derive_decision_map(pairs, fset):
    """The feature->new-color map DERIVED from all train pairs; every feature
    key observed anywhere must vote for exactly ONE new color (M13: the same
    features -> the same new color in every pair).  None = ambiguous."""
    f = FEATURE_SETS[fset]
    votes = {}
    for p in pairs:
        if grid_dims(p["input"]) != grid_dims(p["output"]):
            return None  # a recolor keeps the canvas, dims must match
        gi, go = p["input"], p["output"]
        for r, row in enumerate(gi):
            for c, v in enumerate(row):
                votes.setdefault((v, f(gi, r, c)), set()).add(go[r][c])
    if not votes:
        return None
    if any(len(v) != 1 for v in votes.values()):
        return None  # one feature key -> two colors: not a decision map
    return {k: next(iter(v)) for k, v in votes.items()}


def _decision_words(params):
    fs = params["feature_set"]
    moves = sorted((a, fa, b) for (a, fa), b in params["map"].items() if a != b)
    txt = "; ".join("cells of %s with %s=%s -> %s" % (
        COLOR_NAMES.get(a, str(a)), fs, fa, COLOR_NAMES.get(b, str(b)))
        for a, fa, b in moves[:6])
    more = "" if len(moves) <= 6 else " (+%d more)" % (len(moves) - 6)
    return ("cell_decision_recolor[%s]: every cell's new color is decided by "
            "its own local structure -- %s%s" % (fs, txt or "identity", more))


# ---------------------------------------------------------------------------
# 2. object_relative_draw -- halos, extension tips, companion marks
# ---------------------------------------------------------------------------
def _edge_runs(comp, edges, step, layers):
    """The drawn cell offsets per edge, as (r, c) positions relative to the
    grid (absolute), for ONE object.  Each selected edge = the object's
    extreme row/column run; at outward distance k the drawn run is
    (extent - step*k) cells centered on the edge's own centre (step=0 keeps
    the extent -- a ring -- for `layers` layers; step>=1 tapers until the
    width runs out)."""
    r0, c0 = comp["r0"], comp["c0"]
    cells = comp["cells"]
    out = []
    picks = (("top", "bottom") if edges == "vert" else
             ("left", "right") if edges == "horiz" else
             ("top", "bottom", "left", "right"))
    for edge in picks:
        if edge == "top":
            run = sorted(c for (r, c) in cells if r == r0)
            base, axis, sgn = r0, 0, -1  # rows shrink outward
            other = (0, 1)
        elif edge == "bottom":
            run = sorted(c for (r, c) in cells if r == r0 + comp["h"] - 1)
            base, axis, sgn = r0 + comp["h"] - 1, 0, 1
            other = (0, 1)
        elif edge == "left":
            run = sorted(r for (r, c) in cells if c == c0)
            base, axis, sgn = c0, 1, -1
            other = (1, 0)
        else:
            run = sorted(r for (r, c) in cells if c == c0 + comp["w"] - 1)
            base, axis, sgn = c0 + comp["w"] - 1, 1, 1
            other = (1, 0)
        if not run:
            continue
        extent = len(run)
        mid = (run[0] + run[-1]) // 2
        k = 1
        while True:
            width = extent - step * k
            if width < 1 or (layers is not None and k > layers):
                break
            start = mid - (width - 1) // 2
            for t in range(width):
                a = start + t
                if axis == 0:  # horizontal run on row base + sgn*k
                    out.append((base + sgn * k, a))
                else:          # vertical run on col base + sgn*k
                    out.append((a, base + sgn * k))
            k += 1
    return out


def ground_object_relative_draw(g, params):
    """Draw `ink` around every selected object: the halo/tip geometry of
    _edge_runs, painted onto background cells only (clipped at the canvas,
    never over foreign ink).  Returns None when nothing was drawn."""
    objs = [c for c in components(g)
            if params["obj_color"] == "any" or c["color"] == params["obj_color"]]
    if not objs:
        return None
    out = [row[:] for row in g]
    h, w = grid_dims(g)
    ink = params["ink"]
    painted = False
    for comp in objs:
        for (r, c) in _edge_runs(comp, params["edges"], params["step"],
                                 params.get("layers")):
            if 0 <= r < h and 0 <= c < w and out[r][c] == 0:
                out[r][c] = ink
                painted = True
    return out if painted else None


def ground_companion_mark(g, params):
    """One mark per object at a fixed (dr, dc) from the object's anchor (the
    bbox top-left or its middle cell), background-only paint."""
    objs = [c for c in components(g)
            if params["obj_color"] == "any" or c["color"] == params["obj_color"]]
    if not objs:
        return None
    out = [row[:] for row in g]
    h, w = grid_dims(g)
    painted = False
    for comp in objs:
        if params["anchor"] == "topleft":
            ar, ac = comp["r0"], comp["c0"]
        else:
            ar = comp["r0"] + (comp["h"] - 1) // 2
            ac = comp["c0"] + (comp["w"] - 1) // 2
        r, c = ar + params["dr"], ac + params["dc"]
        if 0 <= r < h and 0 <= c < w and out[r][c] == 0:
            out[r][c] = params["ink"]
            painted = True
    return out if painted else None


def _halo_words(p):
    shape = {2: "tapered pyramid (extension tips)", 1: "tapered by 1",
             0: "ring at the edge's own width"}[p["step"]]
    edges = {"all": "all four edges", "vert": "top + bottom edges",
             "horiz": "left + right edges"}[p["edges"]]
    oc = ("every ink object" if p["obj_color"] == "any"
          else "every %s object" % COLOR_NAMES.get(p["obj_color"],
                                                   p["obj_color"]))
    return ("object_relative_draw: %s draws a %s outward from its %s, in "
            "color %d, on background cells only" % (oc, shape, edges,
                                                    p["ink"]))


def _companion_words(p):
    oc = ("every ink object" if p["obj_color"] == "any"
          else "every %s object" % COLOR_NAMES.get(p["obj_color"],
                                                   p["obj_color"]))
    return ("companion_mark: %s gets one %s mark at offset (%+d,%+d) from "
            "its %s" % (oc, p["ink"], p["dr"], p["dc"], p["anchor"]))


# ---------------------------------------------------------------------------
# discovery -- bounded parameter search under the M13 recurrence law
# ---------------------------------------------------------------------------
def discover_round2_rule(pairs):
    """Search this vocabulary for a rule that explains EVERY train pair.
    Returns (rule, tried) -- rule None = honest NO RULE; tried records what
    was searched so the abstention names its gap precisely."""
    tried = []

    def hit(kind, op, params, words):
        return {"kind": kind, "op": op, "params": params, "words": words,
                "evidence": ["pair%d reproduced by %s" % (i, op)
                             for i in range(len(pairs))]}, tried

    # -- 1. the per-cell decision recolor (map derived, M13 over all pairs) --
    for fset in FEATURE_SETS:
        m = _derive_decision_map(pairs, fset)
        tried.append({"op": "cell_decision_recolor",
                      "params": {"feature_set": fset},
                      "verdict": "fit" if m is not None else "no"})
        if m is None:
            continue
        params = {"feature_set": fset, "map": m}
        if all(ground_cell_decision_recolor(p["input"], params) == p["output"]
               for p in pairs):
            return hit("round2", "cell_decision_recolor", params,
                       _decision_words(params))

    # -- 2. object-relative drawing (halo / tips / ring) --
    iflat = sorted({v for p in pairs for row in p["input"] for v in row if v})
    ocols = sorted({v for p in pairs for row in p["output"] for v in row if v})
    for obj_color in iflat + ["any"]:
        for ink in ocols:
            for step in (2, 1, 0):
                for edges in ("all", "vert", "horiz"):
                    layer_opts = (None,) if step else (1, 2)
                    for layers in layer_opts:
                        params = {"obj_color": obj_color, "ink": ink,
                                  "step": step, "edges": edges,
                                  "layers": layers}
                        ok = all(
                            ground_object_relative_draw(p["input"], params)
                            == p["output"] for p in pairs)
                        tried.append({"op": "object_relative_draw",
                                      "params": params,
                                      "verdict": "fit" if ok else "no"})
                        if ok:
                            return hit("round2", "object_relative_draw",
                                       params, _halo_words(params))

    # -- 3. companion marks --
    for obj_color in iflat + ["any"]:
        for ink in ocols:
            for anchor in ("topleft", "center"):
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        params = {"obj_color": obj_color, "ink": ink,
                                  "anchor": anchor, "dr": dr, "dc": dc}
                        ok = all(ground_companion_mark(p["input"], params)
                                 == p["output"] for p in pairs)
                        tried.append({"op": "companion_mark",
                                      "params": params,
                                      "verdict": "fit" if ok else "no"})
                        if ok:
                            return hit("round2", "companion_mark", params,
                                       _companion_words(params))

    return None, tried


def apply_round2_rule(rule, grid):
    """The SAME ground() that passed discovery, applied to a held-out input."""
    op, params = rule["op"], rule["params"]
    if op == "cell_decision_recolor":
        return ground_cell_decision_recolor(grid, params)
    if op == "object_relative_draw":
        return ground_object_relative_draw(grid, params)
    if op == "companion_mark":
        return ground_companion_mark(grid, params)
    raise ValueError("unknown round2 op %r" % op)


# ---------------------------------------------------------------------------
# registration -- how this vocabulary reaches the solver (arc_solve's hook
# calls register; the wrapper mirrors arc_primitives / arc_physics)
# ---------------------------------------------------------------------------
def register(adapter):
    """Wrap arc_adapter.hypothesize_rule / apply_rule: when every earlier
    vocabulary abstains, this vocabulary is searched under the same M13 law;
    rules of kind 'round2' dispatch to apply_round2_rule.  set_enabled turns
    the layer off without unwrapping (the A/B baseline)."""
    if getattr(register, "_done", False):
        return
    register._done = True
    base_hyp = adapter.hypothesize_rule
    base_apply = adapter.apply_rule

    def hypothesize_rule(pairs):
        rep = base_hyp(pairs)
        if rep["rule"] is None and getattr(adapter, "_round2_enabled", False):
            rule, tried = discover_round2_rule(pairs)
            if rule is not None:
                rep["rule"] = rule
                rep["all_consistent"] = \
                    list(rep["all_consistent"]) + ["%s:%s" % (rule["kind"],
                                                             rule["op"])]
                rep["recurrence"][rule["op"]] = "all %d pairs" % len(pairs)
                rep["gap"] = None
            else:
                rep["gap"] = ("%s; round2 vocabulary: %d settings searched "
                              "(%s), none reproduced every pair"
                              % (rep["gap"], len(tried),
                                 ", ".join(sorted({t["op"] for t in tried}))))
        return rep

    def apply_rule(rule, grid):
        if rule is not None and rule.get("kind") == "round2":
            out = apply_round2_rule(rule, grid)
            if out is None:
                return None, ("round2 rule '%s' failed its precondition on "
                              "the test input -- no prediction (honest "
                              "abstention)" % rule["op"])
            return out, ("%s applied (same ground() that passed recurrence "
                         "on all train pairs)" % rule["op"])
        return base_apply(rule, grid)

    adapter.hypothesize_rule = hypothesize_rule
    adapter.apply_rule = apply_rule
    adapter._round2_enabled = True


def set_enabled(adapter, flag):
    """Round-2 layer on/off (the A/B baseline runs with it off -- the shipped
    engine)."""
    adapter._round2_enabled = bool(flag)


# ---------------------------------------------------------------------------
# the bench -- the four declared tests, one pass, external scorer
# ---------------------------------------------------------------------------
WORKED_EXAMPLE = "9772c176"   # the contextual research's verified halo+tips
COHORT_SEED = 45              # the research's declared sampling seed
COHORT_N = 30                 # the research's declared sample size
FRESH_SEED = 47               # DECLARED: this round's fresh AGI-2 sample
FRESH_N = 10


def _agi2():
    """Lazy agi2_probes access (the circular-import note at the top)."""
    import agi2_probes
    return agi2_probes.agi2_task_ids, agi2_probes.load_agi2_task


def _cohort_ids():
    """The research's 30-task cohort, REGENERATED under the shipped engine
    (round-2 off): sorted pool, seed-45 shuffle, keep the first 30 tasks
    where arc_adapter.hypothesize_rule returns None and >=1 same-dims pair
    has a changed cell (arc_context_research.run's declared rule)."""
    import arc_adapter
    agi2_task_ids, load_agi2_task = _agi2()
    set_enabled(arc_adapter, False)
    order = sorted(agi2_task_ids())
    random.Random(COHORT_SEED).shuffle(order)
    kept = []
    for tid in order:
        if len(kept) == COHORT_N:
            break
        t = load_agi2_task(tid)
        if arc_adapter.hypothesize_rule(t["train"])["rule"] is not None:
            continue
        pm = [p for p in t["train"]
              if grid_dims(p["input"]) == grid_dims(p["output"])]
        if not pm or not any(any(a != b for ra, rb in zip(p["input"], p["output"])
                                 for a, b in zip(ra, rb)) for p in pm):
            continue
        kept.append(tid)
    set_enabled(arc_adapter, True)
    return kept


def _fresh_ids(cohort):
    """Seed-47 fresh AGI-2 sample, disjoint from the cohort, from probe-2's
    cohort B (the only AGI-2 tasks a solver ever ran before), and from every
    prior lane's sampled ids (arc_primitives._prior_arc1_ids -- ARC-1 ids
    reappear inside AGI-2, so they are excluded too)."""
    import arc_adapter
    import arc_primitives
    agi2_task_ids, load_agi2_task = _agi2()
    prior = arc_primitives._prior_arc1_ids(verbose=False)
    ids = sorted(agi2_task_ids())
    random.Random(45).shuffle(ids)           # probe-2's cohort B, verbatim
    cohort_b = []
    for tid in ids:
        t = load_agi2_task(tid)
        from arc_loader import classify_pair_via_bbox
        if all(classify_pair_via_bbox(p["input"], p["output"])[0] ==
               "structural" for p in t["train"]):
            cohort_b.append(tid)
            if len(cohort_b) == 10:
                break
    pool = sorted(set(agi2_task_ids()) - set(cohort) - set(cohort_b) - prior)
    return sorted(random.Random(FRESH_SEED).sample(pool, FRESH_N))


def main():
    import arc_adapter
    import arc_solve
    _agi2_task_ids, load_agi2_task = _agi2()

    def run_one(tid):
        task = load_agi2_task(tid)
        rep = arc_adapter.solve_task(task)
        return arc_solve.score(task, rep), rep

    print("=" * 74)
    print("MORTAR / ARC -- ENTRY R2: the measured contextual bases")
    print("operators: cell_decision_recolor (local-structure feature map) |")
    print("           object_relative_draw (halo/tips/ring) | companion_mark")
    print("law: M13 recurrence -- ONE parameter set reproduces EVERY train")
    print("     pair; searched only on earlier-vocabulary abstention; scorer")
    print("     external; abstention first-class; 0 LLM calls.")
    print("=" * 74)

    # ---- PART A: the worked example ----------------------------------------
    print("-" * 74)
    print("PART A -- the worked example %s (halo + extension tips)" % WORKED_EXAMPLE)
    print("-" * 74)
    set_enabled(arc_adapter, False)
    (bv, _), = [run_one(WORKED_EXAMPLE)]
    set_enabled(arc_adapter, True)
    (v, rep) = run_one(WORKED_EXAMPLE)
    print("  baseline (round-2 off): %s" % bv[0])
    print("  round-2 VERDICT: %s -- %s" % (v[0].upper(), v[1]))
    print("  rule: %s" % arc_solve.describe(rep))
    part_a = v[0]

    # ---- PART B: the research's 30 failing tasks ---------------------------
    print()
    print("-" * 74)
    print("PART B -- the contextual research's seed-%d cohort (%d global"
          % (COHORT_SEED, COHORT_N))
    print("          failures, regenerated under the shipped engine)")
    print("-" * 74)
    cohort = _cohort_ids()
    print("  cohort: %s" % ", ".join(cohort))
    rows_b = []
    for tid in cohort:
        (v, rep) = run_one(tid)
        rows_b.append((tid, v[0], rep))
        op = rep["rule"]["op"] if rep["rule"] else "-"
        print("  %s  %s  %s" % (tid, v[0].ljust(10), arc_solve.describe(rep)[:80]))
    solved_b = sum(1 for _t, v, _r in rows_b if v == "solved")
    print()
    print("COHORT: %d/%d solved  (%s)" % (
        solved_b, len(rows_b),
        ", ".join("%s:%s%s" % (t, v.split("_")[0],
                               "" if r["rule"] is None else "(%s)" % r["rule"]["op"])
                  for t, v, r in rows_b)))

    # ---- PART C: fresh seed-47 delta ---------------------------------------
    print()
    print("-" * 74)
    print("PART C -- fresh AGI-2 tasks (seed %d, %d tasks, disjoint from the"
          % (FRESH_SEED, FRESH_N))
    print("          cohort and every prior lane's sample): the round-2 delta")
    print("-" * 74)
    fresh = _fresh_ids(cohort)
    print("  fresh sample: %s" % ", ".join(fresh))
    rows_c = []
    for tid in fresh:
        set_enabled(arc_adapter, False)
        bv, _ = run_one(tid)
        set_enabled(arc_adapter, True)
        v, rep = run_one(tid)
        rows_c.append((tid, bv[0], v[0], rep))
        print("  %s  baseline:%-10s round2:%-10s %s" % (
            tid, bv[0], v[0],
            "" if rep["rule"] is None else "(%s)" % rep["rule"]["op"]))
    old_c = sum(1 for _t, a, _b, _r in rows_c if a == "solved")
    new_c = sum(1 for _t, _a, b, _r in rows_c if b == "solved")
    print()
    print("FRESH DELTA: baseline %d/%d -> round2 %d/%d (%+d)" % (
        old_c, FRESH_N, new_c, FRESH_N, new_c - old_c))

    # ---- PART D: the wave-1 regression -------------------------------------
    print()
    print("-" * 74)
    print("PART D -- REGRESSION: arc_solve's wave-1 sample (seed 42 + the")
    print("          seed-43 drawing rerun) with round-2 enabled")
    print("-" * 74)
    import arc_solve as _as
    wave1 = sorted(set(_as.RETRY_IDS) | {tid for tid, _ in _as.fresh_sample()})
    from arc_loader import load_task
    from arc_primitives import WAVE1_SOLVED
    rows_d = []
    for tid in wave1:
        task = load_task(tid)
        rep = arc_adapter.solve_task(task)
        v = arc_solve.score(task, rep)
        rows_d.append((tid, v[0]))
        flag = " (was wave-1-solved)" if tid in WAVE1_SOLVED else ""
        print("  %s  %s%s" % (tid, v[0], flag))
    must = [t for t in wave1 if t in WAVE1_SOLVED]
    kept_solved = sum(1 for t, v in rows_d if t in WAVE1_SOLVED and v == "solved")
    total_d = sum(1 for _t, v in rows_d if v == "solved")
    print()
    print("REGRESSION: %d/%d wave-1-solved tasks still solved; %d/%d total"
          " solved (must be >= the wave-1 record of %d)" % (
              kept_solved, len(must), total_d, len(wave1), len(must)))
    clean = kept_solved == len(must) and total_d >= len(must)

    print()
    print("[law] one pass, one verdict; the operator classes were declared")
    print("      from ARC_CONTEXT_FINDINGS.md's measured bases and the TRAIN")
    print("      pairs only; held-out test outputs never self-graded.")
    return {"part_a": part_a, "cohort": rows_b, "fresh": rows_c,
            "regression": rows_d, "clean": clean}


if __name__ == "__main__":
    main()
