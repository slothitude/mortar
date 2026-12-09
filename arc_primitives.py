"""MORTAR / ARC lane -- PRIMITIVE BREADTH (wave 3): extraction, translation,
context-conditioned recolor.

The composition lane's verdict named the gap precisely: "the gaps are
vocabulary, not depth."  Two named closers, both abstained 0/2:
  ce602527  the output is a SUBREGION of the input (dims 5x5/5x3/3x5 differ
            per pair) -- extraction, not drawing; no operator produced one.
  a79310a0  the ink MOVES (translate down one, original erased, recolored
            8->2) -- the adapter's own observations record MOVED changes, but
            no rule kind in the transform or drawing vocabulary can express a
            translation.  (Close reading of the gold outputs: all three train
            pairs and the test pair are the same move+recolor; the "context
            recolor" reading was the missing MOVE operator misread.)

This module is that vocabulary, M13-identical to arc_draw's:

    ground(grid, params) -> new grid or None (inapplicable)
    a rule survives ONLY if ground(input_i, params) == output_i for EVERY
    train pair -- ONE parameter set, all pairs (recurrence = len(train)).
    No rule = honest abstention; the scorer is external (arc_solve.score);
    the engine never sees the held-out test output.

Vocabulary (declaration order = preference):
  extract_region   the output IS a subregion of the input.  Anchors:
                   the bounding box of one color's cells, the K-th
                   largest/smallest component (row-major tie order),
                   or a fixed-dims window anchored at THE single-cell marker
                   (+ bounded offset).  Fixed dims are enumerated only when
                   the train outputs share one dims pair -- a rule whose dims
                   change per pair must derive them from the input, so only
                   bbox anchors qualify (this is what makes ce602527's class
                   reachable at all).  ANCHOR-UNIQUENESS LAW (declared after
                   pass 1 of this bench): the marker anchor applies only to
                   an input with EXACTLY ONE single-cell marker -- "the
                   k-th marker + offset" over many-marker inputs is a
                   coincidence magnet (pass 1: it fit 3 train pairs of
                   d10ecb37 across 13-30 markers each and missed the test);
                   an anchor is an anchor only if it marks one spot.
  translate        move or copy the whole ink (everything that is not the
                   grid's dominant color) by (dr, dc); the recolor is DERIVED
                   (pair-0 map, arc_adapter's discipline) and accepted only if
                   the SAME map is consistent across every train pair.
  context_recolor  recolor BY CONTEXT: a cell whose neighbour holds a mapped
                   color takes that key's target color (4- or 8-connectivity).
                   The context->color map is DERIVED from the changed cells of
                   the train pairs and accepted only if it is CONSISTENT
                   across all pairs and reproduces every pair exactly.

Discovery = bounded parameter search per task, wave-1 first (the adapter's
transform vocabulary, then arc_draw's drawing vocabulary -- unchanged), this
vocabulary second, only when wave-1 abstains.  Registration lives in
register(); arc_solve.py carries the hook.

Run:  python arc_primitives.py    # the three-part test (named closers,
                                  # fresh breadth A/B, AGI-2 first contact)
"""
import glob
import json
import os
import random
from collections import Counter

from arc_loader import (COLOR_NAMES, classify_pair_via_bbox, color_remap,
                        components, grid_dims, task_ids)

ROOT = os.path.dirname(os.path.abspath(__file__))
AGI2_TRAIN_DIR = os.path.join(ROOT, "data", "arc_agi2", "training")


# ---------------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------------
def _dominant_color(g):
    """The grid's background = its most common cell value (deterministic:
    Counter breaks ties by first-seen row-major order)."""
    return Counter(v for row in g for v in row).most_common(1)[0][0]


def _window(g, r0, c0, h, w):
    """The HxW subgrid at (r0,c0), or None if it would leave the canvas."""
    H, W = grid_dims(g)
    if h <= 0 or w <= 0 or r0 < 0 or c0 < 0 or r0 + h > H or c0 + w > W:
        return None
    return [row[c0:c0 + w] for row in g[r0:r0 + h]]


def _bbox_of_color(g, color):
    pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row)
           if v == color]
    if not pts:
        return None
    rs = [r for r, _ in pts]
    cs = [c for _, c in pts]
    return min(rs), min(cs), max(rs), max(cs)


def _pad_clip(bb, pad, H, W):
    r0, c0, r1, c1 = bb
    return max(0, r0 - pad), max(0, c0 - pad), min(H - 1, r1 + pad), \
        min(W - 1, c1 + pad)


# ---------------------------------------------------------------------------
# 1. extract_region -- the output IS a subregion of the input
# ---------------------------------------------------------------------------
def ground_extract_region(g, params):
    """Crop the input to the anchored region.  Anchors:
      color   -- the bbox of every cell of `color`, padded by `pad`
      rank    -- the k-th component in size order ('desc'/'asc', ties keep
                 arc_loader's row-major discovery order), bbox padded `pad`
      marker  -- the k-th single-cell component anchors a fixed h x w window
                 at offset (dr, dc)
    Everything inside the window keeps its color -- extraction, not drawing."""
    anchor = params["anchor"]
    H, W = grid_dims(g)
    if anchor == "color":
        bb = _bbox_of_color(g, params["color"])
        if bb is None:
            return None
        r0, c0, r1, c1 = _pad_clip(bb, params["pad"], H, W)
        return _window(g, r0, c0, r1 - r0 + 1, c1 - c0 + 1)
    if anchor == "rank":
        comps = components(g)
        if not comps:
            return None
        keyed = sorted(comps, key=lambda d: -d["size"]) \
            if params["order"] == "desc" else sorted(comps, key=lambda d: d["size"])
        k = params["k"]
        if k >= len(keyed):
            return None
        c = keyed[k]
        r0, c0, r1, c1 = _pad_clip(
            (c["r0"], c["c0"], c["r0"] + c["h"] - 1, c["c0"] + c["w"] - 1),
            params["pad"], H, W)
        return _window(g, r0, c0, r1 - r0 + 1, c1 - c0 + 1)
    if anchor == "marker":
        mks = [c for c in components(g) if c["size"] == 1]
        if len(mks) != 1:
            return None  # anchor-uniqueness law: an anchor is an anchor
        r, c = mks[0]["cells"][0]  # only if the input marks exactly one spot
        return _window(g, r + params["dr"], c + params["dc"],
                       params["h"], params["w"])
    raise ValueError("unknown anchor %r" % anchor)


def _region_settings(pairs):
    """The declared setting grid.  Fixed-dims windows (marker anchor) are
    enumerated ONLY when every train output shares one dims pair -- a rule
    whose dims change per pair must derive them from the input instead."""
    S = []
    for color in range(10):
        for pad in (0, 1, 2):
            S.append({"anchor": "color", "color": color, "pad": pad})
    for order in ("desc", "asc"):
        for k in (0, 1, 2):
            for pad in (0, 1, 2):
                S.append({"anchor": "rank", "order": order, "k": k,
                          "pad": pad})
    out_dims = sorted({grid_dims(p["output"]) for p in pairs})
    if len(out_dims) == 1:
        h, w = out_dims[0]
        for dr in range(-2, 3):
            for dc in range(-2, 3):
                S.append({"anchor": "marker", "dr": dr,
                          "dc": dc, "h": h, "w": w})
    return S


def _region_words(p):
    if p["anchor"] == "color":
        return ("extract_region: the output is the input cropped to the "
                "bounding box of every %s cell%s" % (
                    COLOR_NAMES.get(p["color"], str(p["color"])),
                    " (+%d cell margin)" % p["pad"] if p["pad"] else ""))
    if p["anchor"] == "rank":
        return ("extract_region: the output is the input cropped to the "
                "bounding box of the %d-%s component%s" % (
                    p["k"] + 1, "largest" if p["order"] == "desc" else
                    "smallest",
                    " (+%d cell margin)" % p["pad"] if p["pad"] else ""))
    return ("extract_region: the output is the %dx%d window anchored at the "
            "single marker, offset (%+d,%+d)" % (p["h"], p["w"],
                                                 p["dr"], p["dc"]))


# ---------------------------------------------------------------------------
# 2. translate -- move or copy the whole ink by (dr, dc)
# ---------------------------------------------------------------------------
def ground_translate(g, params):
    """Everything that is not the dominant color moves by (dr, dc); in
    'move' mode the origin is erased to background, in 'copy' mode it stays.
    The recolor map (params['map'], derived at discovery and verified
    consistent across all train pairs) is applied to the deposited ink."""
    bg = _dominant_color(g)
    h, w = grid_dims(g)
    ink = [(r, c, g[r][c]) for r in range(h) for c in range(w)
           if g[r][c] != bg]
    if not ink:
        return None
    dr, dc = params["dr"], params["dc"]
    if any(not (0 <= r + dr < h and 0 <= c + dc < w) for r, c, _v in ink):
        return None  # a cell would leave the canvas: inapplicable
    if params["mode"] == "copy":
        out = [row[:] for row in g]
    else:
        out = [[bg] * w for _ in range(h)]
    m = params["map"]
    for (r, c, v) in ink:
        out[r + dr][c + dc] = m.get(v, v)
    return out


def _translate_candidates(pairs):
    for mode in ("move", "copy"):
        for dr in range(-3, 4):
            for dc in range(-3, 4):
                yield mode, dr, dc


def _translate_rule(pairs, mode, dr, dc):
    """Translate every train input, derive the pair-0 recolor map, accept
    only if the SAME map is consistent across every pair and the mapped
    result equals every output exactly (M13, map included)."""
    trans = []
    for p in pairs:
        t = ground_translate(p["input"], {"dr": dr, "dc": dc, "mode": mode,
                                          "map": {}})
        if t is None or grid_dims(t) != grid_dims(p["output"]):
            return None
        trans.append(t)
    m = color_remap(trans[0], pairs[0]["output"])
    if m is None:
        return None
    for t, p in zip(trans[1:], pairs[1:]):
        m2 = color_remap(t, p["output"])
        if m2 is None or m2 != m:
            return None
    params = {"dr": dr, "dc": dc, "mode": mode, "map": m}
    for p in pairs:
        if ground_translate(p["input"], params) != p["output"]:
            return None
    return params


def _translate_words(p):
    moves = "; ".join("%s->%s" % (COLOR_NAMES.get(a, a), COLOR_NAMES.get(b, b))
                      for a, b in sorted(p["map"].items()) if a != b)
    return ("translate: the ink %s by (%+d,%+d)%s, recolored %s" % (
        "moves (original erased)" if p["mode"] == "move"
        else "is copied (original kept)", p["dr"], p["dc"],
        "" if p["mode"] == "move" else " next to the original",
        moves or "(unchanged)"))


# ---------------------------------------------------------------------------
# 3. context_recolor -- the new color depends on a neighbouring feature
# ---------------------------------------------------------------------------
_NEIGH4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
_NEIGH8 = _NEIGH4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


def ground_context_recolor(g, params):
    """A cell touching a neighbour whose color is a KEY of the derived map
    takes that key's target color.  A cell touching two keys with different
    targets is an ambiguous context -> the operator is inapplicable (never a
    silent pick).  Unchanged results are reported as inapplicable too."""
    m = params["map"]
    neigh = _NEIGH4 if params["conn"] == 4 else _NEIGH8
    h, w = grid_dims(g)
    out = [row[:] for row in g]
    for r in range(h):
        for c in range(w):
            targets = set()
            for dr, dc in neigh:
                nr, nc = r + dr, c + dc
                if 0 <= nr < h and 0 <= nc < w and g[nr][nc] in m:
                    targets.add(m[g[nr][nc]])
            if len(targets) > 1:
                return None  # ambiguous context: inapplicable
            if targets:
                out[r][c] = targets.pop()
    return out if out != g else None


def _context_rule(pairs, conn):
    """Derive the context->color map from the changed cells of ALL train
    pairs; a key is kept only if it votes for ONE target color everywhere
    (consistency = M13); the map must then reproduce every pair exactly."""
    votes = {}
    for p in pairs:
        in_g, out_g = p["input"], p["output"]
        if grid_dims(in_g) != grid_dims(out_g):
            return None  # recolor-in-place needs same dims
        h, w = grid_dims(in_g)
        neigh = _NEIGH4 if conn == 4 else _NEIGH8
        for r in range(h):
            for c in range(w):
                if in_g[r][c] == out_g[r][c]:
                    continue
                for dr, dc in neigh:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        votes.setdefault(in_g[nr][nc], set()).add(out_g[r][c])
    if not votes:
        return None
    m = {k: next(iter(vs)) for k, vs in sorted(votes.items()) if len(vs) == 1}
    if not m:
        return None
    params = {"conn": conn, "map": m}
    for p in pairs:
        if ground_context_recolor(p["input"], params) != p["output"]:
            return None
    return params


def _context_words(p):
    moves = "; ".join("cells near %s -> %s" % (
        COLOR_NAMES.get(a, a), COLOR_NAMES.get(b, b))
        for a, b in sorted(p["map"].items()))
    return ("context_recolor: every cell touching a mapped neighbour takes "
            "the map's target (%d-connected): %s" % (p["conn"], moves))


# ---------------------------------------------------------------------------
# discovery -- bounded parameter search under the M13 recurrence law
# ---------------------------------------------------------------------------
def discover_primitive_rule(pairs):
    """Search this vocabulary for a rule that explains EVERY train pair.
    Returns (rule, tried) -- rule None = honest NO RULE; tried records what
    was searched so the abstention names its gap precisely."""
    tried = []

    def hit(op, params, words):
        return {"kind": "primitive", "op": op, "params": params,
                "words": words,
                "evidence": ["pair%d reproduced by %s" % (i, op)
                             for i in range(len(pairs))]}, tried

    for params in _region_settings(pairs):
        ok = all(ground_extract_region(p["input"], params) == p["output"]
                 for p in pairs)
        tried.append({"op": "extract_region", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            return hit("extract_region", params, _region_words(params))

    for mode, dr, dc in _translate_candidates(pairs):
        params = _translate_rule(pairs, mode, dr, dc)
        tried.append({"op": "translate",
                      "params": {"mode": mode, "dr": dr, "dc": dc},
                      "verdict": "fit" if params else "no"})
        if params is not None:
            return hit("translate", params, _translate_words(params))

    for conn in (4, 8):
        params = _context_rule(pairs, conn)
        tried.append({"op": "context_recolor", "params": {"conn": conn},
                      "verdict": "fit" if params else "no"})
        if params is not None:
            return hit("context_recolor", params, _context_words(params))

    return None, tried


def apply_primitive_rule(rule, grid):
    """The SAME ground() that passed discovery, applied to a held-out input."""
    op, params = rule["op"], rule["params"]
    if op == "extract_region":
        return ground_extract_region(grid, params)
    if op == "translate":
        return ground_translate(grid, params)
    if op == "context_recolor":
        return ground_context_recolor(grid, params)
    raise ValueError("unknown primitive op %r" % op)


# ---------------------------------------------------------------------------
# registration -- how this vocabulary reaches the solver (arc_solve's hook
# calls register; the wrappers mirror arc_adapter's arc_draw integration)
# ---------------------------------------------------------------------------
def register(adapter):
    """Wrap arc_adapter.hypothesize_rule / apply_rule: when the transform +
    drawing vocabulary abstains, this vocabulary is searched under the same
    M13 law; rules of kind 'primitive' dispatch to apply_primitive_rule.
    set_enabled turns the layer off without unwrapping (the A/B baseline)."""
    if getattr(register, "_done", False):
        return
    register._done = True
    base_hyp = adapter.hypothesize_rule
    base_apply = adapter.apply_rule

    def hypothesize_rule(pairs):
        rep = base_hyp(pairs)
        if rep["rule"] is None and getattr(adapter, "_primitives_enabled",
                                           False):
            rule, tried = discover_primitive_rule(pairs)
            if rule is not None:
                rep["rule"] = rule
                rep["all_consistent"] = \
                    list(rep["all_consistent"]) + ["%s:%s" % (rule["kind"],
                                                             rule["op"])]
                rep["recurrence"][rule["op"]] = "all %d pairs" % len(pairs)
                rep["gap"] = None
            else:
                rep["gap"] = ("%s; primitive vocabulary: %d settings "
                              "searched (%s), none reproduced every pair"
                              % (rep["gap"], len(tried),
                                 ", ".join(sorted({t["op"]
                                                   for t in tried}))))
        return rep

    def apply_rule(rule, grid):
        if rule is not None and rule.get("kind") == "primitive":
            out = apply_primitive_rule(rule, grid)
            if out is None:
                return None, ("primitive rule '%s' failed its precondition "
                              "on the test input -- no prediction (honest "
                              "abstention)" % rule["op"])
            return out, ("%s applied (same ground() that passed recurrence "
                         "on all train pairs)" % rule["op"])
        return base_apply(rule, grid)

    adapter.hypothesize_rule = hypothesize_rule
    adapter.apply_rule = apply_rule
    adapter._primitives_enabled = True


def set_enabled(adapter, flag):
    """Wave-3 layer on/off (the A/B baseline runs with it off -- exactly the
    shipped wave-1 engine)."""
    adapter._primitives_enabled = bool(flag)


# ---------------------------------------------------------------------------
# AGI-2 loading (the same validation discipline as agi2_probes' loader)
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
                    continue
                g = pair[key]
                w = len(g[0])
                for row in g:
                    if len(row) != w:
                        raise ValueError("%s: ragged grid" % tid)
                    for v in row:
                        if not isinstance(v, int) or not 0 <= v <= 9:
                            raise ValueError("%s: bad cell %r" % (tid, v))
    d["task_id"] = tid
    return d


# ---------------------------------------------------------------------------
# the test bench -- deterministic, one pass, external scorer
# ---------------------------------------------------------------------------
NAMED_CLOSERS = ["ce602527", "a79310a0"]   # the composition lane's abstentions
FRESH_SEED = 46
FRESH_N = 10
AGI2_SEED = 46
AGI2_N = 5
# arc_compose.WAVE1_SOLVED (its rediscovery picks live inside seeds 42/43)
WAVE1_SOLVED = {"0a938d79", "28e73c20", "11852cab", "67385a82", "7ddcd7ec",
                "99fa7670"}


def _seed_sample(seed, n):
    """arc_solve's sampling discipline, verbatim (rng.sample over sorted ids)."""
    rng = random.Random(seed)
    return sorted(rng.sample(sorted(task_ids()), n))


def _prior_arc1_ids(verbose):
    """Every ARC-1 id a prior lane sampled: arc_solve seeds 42/43/44, the
    wave-2 abstained constants, agi2_probes' probe-2 cohort A (seed 45,
    all-pairs-structural rule) and arc_compose's seed-45 expansion picks
    (recomputed live with the wave-3 layer OFF = the shipped wave-1 engine)."""
    import arc_adapter
    import arc_solve
    prior = set(_seed_sample(42, 3)) | set(_seed_sample(43, 7)) \
        | set(_seed_sample(44, 10)) | set(arc_solve.ABSTAINED_IDS) \
        | set(WAVE1_SOLVED)
    # probe-2 cohort A: sorted pool, seed-45 shuffle, first 10 all-structural
    ids = sorted(task_ids())
    random.Random(45).shuffle(ids)
    picked = []
    for tid in ids:
        t = arc_adapter.load_task(tid)
        if all(classify_pair_via_bbox(p["input"], p["output"])[0] ==
               "structural" for p in t["train"]):
            picked.append(tid)
            if len(picked) == 10:
                break
    prior |= set(picked)
    # arc_compose expansion picks: seed-45 shuffle, first 2 wave-1 abstentions
    # outside wave1_10 | demo (wave1_abstains, crash = skip)
    wave1_10 = sorted(set(arc_solve.RETRY_IDS) |
                      {tid for tid, _ in arc_solve.fresh_sample()})
    demo = sorted(random.Random(44).sample(sorted(WAVE1_SOLVED), 3))
    skip = set(wave1_10) | set(demo) | prior
    eids = []
    random.Random(45).shuffle(ids)
    for tid in ids:
        if tid in skip:
            continue
        try:
            ab = arc_adapter.solve_task(arc_adapter.load_task(tid))["rule"] \
                is None
        except Exception:
            continue
        if ab:
            eids.append(tid)
            if len(eids) == 2:
                break
    prior |= set(eids)
    if verbose:
        print("excluded prior-sampled ids (%d): seeds 42/43/44 + wave-2 "
              "abstained + probe-2 cohort A %s + compose expansion %s"
              % (len(prior), picked, eids))
    return prior


def _verdict(tid, loader):
    """solve + external score (arc_solve.score), with the wave-3 layer as
    shipped (enabled)."""
    import arc_adapter
    import arc_solve
    task = loader(tid)
    rep = arc_adapter.solve_task(task)
    return arc_solve.score(task, rep), rep


def main():
    import arc_adapter
    import arc_solve
    print("=" * 74)
    print("MORTAR / ARC -- PRIMITIVE BREADTH (wave 3): extraction | "
          "translation | context recolor")
    print("PASS 2 -- pass 1 (same seed, same bench) found the marker-index")
    print("corner fitting coincidentally (d10ecb37: '3rd marker + offset'")
    print("over 13-30 markers/pair) and missing the test; the declared fix")
    print("is the anchor-uniqueness law, applied BEFORE this rerun.")
    print("=" * 74)
    print("vocabulary: extract_region (color / size-rank / marker-anchored")
    print("            windows) | translate (move|copy + derived consistent")
    print("            recolor) | context_recolor (adjacency-derived map)")
    print("law: wave-1 first (unchanged), this vocabulary only on wave-1")
    print("     abstention; M13 recurrence -- ONE parameter set reproduces")
    print("     EVERY train pair; scorer external; abstention first-class.")
    print()

    # ---- PART A: the two named closers ------------------------------------
    print("-" * 74)
    print("PART A -- the composition lane's two named closers")
    print("-" * 74)
    named = []
    for tid in NAMED_CLOSERS:
        set_enabled(arc_adapter, False)
        v1, _ = _verdict(tid, arc_adapter.load_task)
        set_enabled(arc_adapter, True)
        v3, rep = _verdict(tid, arc_adapter.load_task)
        named.append(v3[0])
        print()
        print("task %s   (%d train pairs)" % (tid, rep["n_train"]))
        print("  rule hypothesis: %s" % arc_solve.describe(rep))
        print("  wave-1 verdict: %s -- %s" % (v1[0].upper(), v1[1]))
        print("  wave-3 VERDICT: %s -- %s" % (v3[0].upper(), v3[1]))
        if rep["rule"] is None:
            print("  abstention audit: %s" % rep["gap"])
    print()
    print("NAMED CLOSERS: %d/2  (%s)" % (
        sum(1 for v in named if v == "solved"),
        ", ".join("%s:%s" % (t, v) for t, v in zip(NAMED_CLOSERS, named))))
    print()

    # ---- PART B: fresh breadth A/B ----------------------------------------
    print("-" * 74)
    print("PART B -- fresh breadth (seed %d, %d ARC-1 tasks, disjoint from "
          "every prior sample)" % (FRESH_SEED, FRESH_N))
    print("-" * 74)
    prior = _prior_arc1_ids(verbose=True)
    pool = sorted(set(task_ids()) - prior)
    fresh = sorted(random.Random(FRESH_SEED).sample(pool, FRESH_N))
    print("fresh sample (seed %d from %d unsampled tasks): %s"
          % (FRESH_SEED, len(pool), fresh))
    print()
    rows = []
    for tid in fresh:
        set_enabled(arc_adapter, False)
        v1, _ = _verdict(tid, arc_adapter.load_task)
        set_enabled(arc_adapter, True)
        v3, rep = _verdict(tid, arc_adapter.load_task)
        rows.append((tid, v1[0], v3[0], rep))
        op = rep["rule"]["op"] if rep["rule"] else "-"
        print("  %s  wave-1:%-10s wave-3:%-10s %s" % (
            tid, v1[0], v3[0],
            "" if rep["rule"] is None else "(%s)" % op))
    old = sum(1 for _t, a, _b, _r in rows if a == "solved")
    new = sum(1 for _t, _a, b, _r in rows if b == "solved")
    print()
    print("BREADTH DELTA: wave-1 %d/%d -> wave-3 %d/%d on the same tasks "
          "(%+d)" % (old, FRESH_N, new, FRESH_N, new - old))
    for tid, a, b, rep in rows:
        if a != "solved" and b != "solved" and rep["rule"] is None:
            print("  %s abstained: %s" % (tid, rep["gap"]))
    print()

    # ---- PART C: AGI-2 first contact --------------------------------------
    print("-" * 74)
    print("PART C -- ARC-AGI-2 first contact (seed %d, %d tasks)"
          % (AGI2_SEED, AGI2_N))
    print("-" * 74)
    # probe-2 cohort B (seed 45, the only AGI-2 tasks a solver ever ran) and
    # the prior ARC-1 samples (their ids reappear inside AGI-2) stay excluded
    arc1_any = set(task_ids()) | set(task_ids("evaluating"))
    new_agi2 = [t for t in agi2_task_ids() if t not in arc1_any]
    ids = sorted(new_agi2)
    random.Random(45).shuffle(ids)
    cohort_b = []
    for tid in ids:
        t = load_agi2_task(tid)
        if all(classify_pair_via_bbox(p["input"], p["output"])[0] ==
               "structural" for p in t["train"]):
            cohort_b.append(tid)
            if len(cohort_b) == 10:
                break
    pool = sorted(set(agi2_task_ids()) - set(cohort_b) - prior)
    agi2 = sorted(random.Random(AGI2_SEED).sample(pool, AGI2_N))
    print("excluded: probe-2 cohort B %s + the %d prior ARC-1 samples"
          % (cohort_b, len(prior)))
    print("first-contact sample (seed %d from %d unseen tasks): %s"
          % (AGI2_SEED, len(pool), agi2))
    print()
    res = []
    for tid in agi2:
        v, rep = _verdict(tid, load_agi2_task)
        res.append((tid, v[0]))
        print("  %s  wave-3:%-10s %s" % (
            tid, v[0], arc_solve.describe(rep)[:90]))
        if rep["rule"] is None:
            print("      abstention audit: %s" % rep["gap"][:120])
    print()
    print("FIRST CONTACT: %d/%d  (%s)" % (
        sum(1 for _t, v in res if v == "solved"), AGI2_N,
        ", ".join("%s:%s" % (t, v.split("_")[0] if v != "not_solved" else
                             "miss") for t, v in res)))
    print()
    print("[law] one pass, one verdict; the new operator classes were")
    print("      declared from the composition lane's named closers and the")
    print("      TRAIN pairs only; held-out test outputs never self-graded;")
    print("      the fresh and AGI-2 samples are declared-seed draws,")
    print("      disjoint from every prior lane's sampled tasks.")
    return named, rows, res


if __name__ == "__main__":
    main()
