"""MORTAR / ARC lane -- PHYSICAL SEMANTICS (wave 4): gravity, support,
buoyancy.

The semantic wave (arc_draw ops 15) measured counting / ordering / direction,
but nothing in any vocabulary could state the simplest rule a child knows:
THINGS FALL.  This module adds the physical-semantics operator class -- ARC
tasks where objects OBEY GRAVITY AND SUPPORT: things fall until resting,
stack, roll to walls, sink/float at a liquid line.  The parameters are
PHYSICS (down is +1 gravity; rest = supported from below), measured per grid,
so the searched space stays small while the motion is computed:

  gravity_drop     every object falls straight down until a cell of its own
                   color, a foreign cell or the floor supports it.
                   per_object=False: per-column drop -- every ink cell falls
                   down its own column, vertical order preserved (sand).
                   per_object=True: rigid drop -- every component falls whole,
                   each fall measured against the input's other ink.
  gravity_roll     objects fall AND roll: drop one cell when the whole space
                   below is free, else roll one cell sideways (declared
                   direction, or toward the nearest wall) until neither is
                   possible -- the rest point is a wall, a gap (the roll falls
                   into it), or an earlier roller.
  stack_settle     gravity passes repeated until stable: every object comes
                   to rest on the floor, on the ink below it, or on an
                   earlier pass's resting position (a second pass drops
                   objects ONTO the first pass's stack).
  sink_float       a full-width color row is a LIQUID LINE (the topmost such
                   row is the surface; the line itself never moves):
                   float_rule 'lighter' -- every object lighter than the
                   liquid (lower color index) floats, placed as low as the
                   air above the line allows; everything else sinks below the
                   line and rests on the floor or on earlier sinkers.
                   (float_colors as an enumerated set would explode the
                   space; the physics IS the parameter rule: lighter floats.)

Every operator keeps the lane's contract: ground(grid, params) -> new grid or
None (inapplicable); painting never overwrites foreign ink (arc_draw's
no-overwrite law); a rule survives ONLY if ground(input_i, params) ==
output_i for EVERY train pair (M13 recurrence, ONE parameter set).  No fact
about which task needs which operator is stored anywhere -- discovery
proposes, the recurrence law disposes; no rule = honest abstention.  The
scorer is external (arc_solve.score); the engine never sees the held-out
test output.

Discovery: physics operators have SMALL param spaces -- 2 drop modes,
3 roll directions, 1 settle, 9x2 liquid/float rules -- because the physics,
not a symbolic grid, is the parameter rule.  Registration lives in
register(); arc_solve.py carries the hook (searched only when every earlier
vocabulary abstains, so transforms -> drawing -> primitives -> physics).

The gravity-shape FILTER used by the bench is deterministic and train-pairs
only: a task looks physical iff every train pair shows its objects moved
DOWN (every input object that reappears in the output has a non-decreasing
row sum -- nothing rose -- an unchanged column sum -- columns preserved --
and at least one object strictly fell).  Held-out test outputs are never
opened for filtering, and the eval split is scanned for the COUNT only (the
split law keeps eval out of the solver).

Run:  python arc_physics.py    # the three-part test (ARC-1 physical 10,
                               # AGI-2 first contact 10, wave-1 regression)
"""
import random

from arc_loader import COLOR_NAMES, components, grid_dims, task_ids

# ---------------------------------------------------------------------------
# paint helpers (the no-overwrite law: ink is painted only onto empty or
# same-color cells -- arc_draw's contract, reused verbatim)
# ---------------------------------------------------------------------------
def _blank(g):
    return [row[:] for row in g]


def _paint(g, cells):
    """cells = [(r, c, color)]; paint onto empty or same-color cells only.
    Returns False on the first foreign-ink or out-of-bounds cell."""
    h, w = grid_dims(g)
    for r, c, col in cells:
        if not (0 <= r < h and 0 <= c < w):
            return False
        if g[r][c] not in (0, col):
            return False
        g[r][c] = col
    return True


def _bottom_first(comps):
    """Deterministic processing order: bottom-most object first (the thing
    nearest the floor claims its rest before anything above it)."""
    return sorted(comps, key=lambda c: (-max(r for r, _c in c["cells"]),
                                        c["r0"], c["c0"]))


def _fall_distance(cells, other, h):
    """How far a rigid cell set can fall before some cell would leave the
    canvas or land on foreign ink (`other` must not contain own cells)."""
    d = 0
    while all(r + d + 1 < h and (r + d + 1, c) not in other
              for (r, c) in cells):
        d += 1
    return d


# ---------------------------------------------------------------------------
# 1. gravity_drop -- straight down until supported from below
# ---------------------------------------------------------------------------
GRAVITY_DROP_PARAMS = [{"per_object": False}, {"per_object": True}]


def _column_gravity(g):
    """Per-column drop: each ink cell falls down its own column through empty
    cells until the floor or another cell (own or foreign) supports it; the
    cells of one column keep their vertical order (sand, not mud)."""
    h, w = grid_dims(g)
    out = _blank(g)
    while True:
        moved = False
        for c in range(w):
            for r in range(h - 2, -1, -1):
                if out[r][c] and out[r + 1][c] == 0:
                    out[r + 1][c] = out[r][c]
                    out[r][c] = 0
                    moved = True
        if not moved:
            return out


def ground_gravity_drop(g, params):
    """gravity_drop: down is +1 gravity; a thing rests when a cell of its own
    color, a foreign cell or the floor is beneath it.
    per_object=False: the per-column drop (cells fall independently).
    per_object=True: the rigid drop -- every component falls whole, its fall
    measured against the INPUT's other ink (objects fall past each other only
    when their landings do not collide; a collision leaves the operator
    inapplicable, never a silent merge)."""
    if params["per_object"]:
        comps = components(g)
        if not comps:
            return None
        h, _w = grid_dims(g)
        all_cells = {(r, c) for comp in comps for (r, c) in comp["cells"]}
        out = _blank(g)
        for comp in comps:  # a fall MOVES: the old cells empty first
            for (r, c) in comp["cells"]:
                out[r][c] = 0
        landing = []
        for comp in comps:
            cells = comp["cells"]
            d = _fall_distance(cells, all_cells - set(cells), h)
            landing.extend((r + d, c, comp["color"]) for (r, c) in cells)
        if not _paint(out, landing):
            return None  # two landings collided: not a physical outcome
        return out
    return _column_gravity(g)


# ---------------------------------------------------------------------------
# 2. gravity_roll -- fall, then roll along the floor to wall or gap
# ---------------------------------------------------------------------------
GRAVITY_ROLL_PARAMS = [{"direction": "left"}, {"direction": "right"},
                       {"direction": "nearest"}]


def _step_free(cur, other, h, w, dr, dc):
    """The whole rigid set can step by (dr, dc): in bounds, off foreign ink."""
    return all(0 <= r + dr < h and 0 <= c + dc < w
               and (r + dr, c + dc) not in other for (r, c) in cur)


def ground_gravity_roll(g, params):
    """gravity_roll: repeatedly, drop one cell when the whole space below is
    free, else roll one cell sideways (direction: left / right / nearest wall
    -- centroid left of the grid centre rolls left, ties right) when the
    whole space to the side is free; stop when neither is possible.  The rest
    point is a wall, a gap (the roll falls into it), or an earlier roller.
    Objects are processed bottom-most first, each rolling against the ink
    already at rest, so rollers pile at the wall instead of colliding."""
    comps = components(g)
    if not comps:
        return None
    h, w = grid_dims(g)
    out = _blank(g)
    occ = {(r, c) for comp in comps for (r, c) in comp["cells"]}
    for comp in _bottom_first(comps):
        for (r, c) in comp["cells"]:
            out[r][c] = 0
        cur = set(comp["cells"])
        occ -= cur
        side = params["direction"]
        if side == "nearest":
            mc = sum(c for _r, c in comp["cells"]) / len(comp["cells"])
            side = "left" if 2 * mc < w - 1 else "right"
        dc = -1 if side == "left" else 1
        while True:
            if _step_free(cur, occ, h, w, 1, 0):
                cur = {(r + 1, c) for (r, c) in cur}
            elif _step_free(cur, occ, h, w, 0, dc):
                cur = {(r, c + dc) for (r, c) in cur}
            else:
                break
        occ |= cur
        if not _paint(out, [(r, c, comp["color"]) for (r, c) in sorted(cur)]):
            return None
    return out


# ---------------------------------------------------------------------------
# 3. stack_settle -- gravity passes repeated until stable
# ---------------------------------------------------------------------------
STACK_SETTLE_PARAMS = [{}]


def _settle_pass(g):
    """One gravity pass over the CURRENT grid: every object falls rigidly as
    far as the ink already at rest allows (bottom-most first, so later
    objects land ON earlier resting positions).  Returns the pass's grid
    (equal to g when nothing could fall), or None on a paint collision."""
    comps = components(g)
    if not comps:
        return _blank(g)
    h, _w = grid_dims(g)
    out = _blank(g)
    occ = {(r, c) for comp in comps for (r, c) in comp["cells"]}
    for comp in _bottom_first(comps):
        for (r, c) in comp["cells"]:
            out[r][c] = 0
        cur = list(comp["cells"])
        occ -= set(cur)
        d = _fall_distance(cur, occ, h)
        cur = [(r + d, c) for (r, c) in cur]
        occ |= set(cur)
        if not _paint(out, [(r, c, comp["color"]) for (r, c) in cur]):
            return None
    return out


def ground_stack_settle(g, params):
    """stack_settle: gravity passes repeated until stable -- every object
    comes to rest on the floor, on the ink below it, or on an earlier pass's
    stack (a second pass drops objects onto the first pass's resting
    positions).  Falls are monotone (down only), so the settle reaches a
    fixed point; the pass cap is a declared guard, never a tune."""
    cur = g
    for _pass in range(16):
        nxt = _settle_pass(cur)
        if nxt is None:
            return None
        if nxt == cur:
            return cur
        cur = nxt
    return cur


# ---------------------------------------------------------------------------
# 4. sink_float -- a liquid line divides floaters from sinkers
# ---------------------------------------------------------------------------
SINK_FLOAT_LIQUIDS = range(1, 10)
SINK_FLOAT_RULES = ("none", "lighter")


def ground_sink_float(g, params):
    """sink_float: a full-width row of one color is a LIQUID LINE (the
    topmost such row is the surface; the line itself never moves).
    float_rule 'lighter': every object lighter than the liquid (lower color
    index) floats -- placed as low as the AIR above the line allows, so it
    rests on the surface or on the floaters below it (an underwater floater
    lifts).  Everything else sinks: placed as low as the WATER below the line
    allows, resting on the floor or on earlier sinkers.  Objects are
    processed bottom-most first; the liquid (the full line rows, plus any ink
    connected into them) is the medium -- it never moves and is never
    overwritten.  An object that cannot reach its region (blocked or too
    shallow water) leaves the operator inapplicable."""
    h, w = grid_dims(g)
    liq = params["liquid_color"]
    full = [r for r in range(h) if all(g[r][c] == liq for c in range(w))]
    if not full:
        return None
    surf = full[0]
    liquid = {(r, c) for r in full for c in range(w)}
    objs = [comp for comp in components(g)
            if not any(r in full for r, _c in comp["cells"])]
    out = _blank(g)
    for comp in objs:
        for (r, c) in comp["cells"]:
            out[r][c] = 0
    floats = params["float_rule"] == "lighter"
    occ = set(liquid)
    for comp in _bottom_first(objs):
        cells = sorted(comp["cells"])
        bot = max(r for r, _c in cells)
        height = bot - min(r for r, _c in cells) + 1
        placed = None
        if floats and comp["color"] < liq:
            for b in range(surf - 1, height - 2, -1):   # as low as air allows
                cand = [(r + b - bot, c) for (r, c) in cells]
                if all(0 <= rr <= surf - 1 and (rr, cc) not in occ
                       for rr, cc in cand):
                    placed = cand
                    break
        else:
            for b in range(h - 1, surf + height - 1, -1):  # as low as water
                cand = [(r + b - bot, c) for (r, c) in cells]
                if all(surf < rr <= h - 1 and (rr, cc) not in occ
                       for rr, cc in cand):
                    placed = cand
                    break
        if placed is None:
            return None  # cannot reach its region: inapplicable
        occ |= {(rr, cc) for rr, cc in placed}
        if not _paint(out, [(rr, cc, comp["color"]) for rr, cc in placed]):
            return None
    return out


# ---------------------------------------------------------------------------
# discovery -- bounded parameter search under the M13 recurrence law
# ---------------------------------------------------------------------------
def _max_column_fall(in_g, out_g):
    """Largest downward shift any (column, color) cell made between an input
    and its output (aligned top-down per key), or None when not measurable."""
    h, w = grid_dims(in_g)
    cols_in, cols_out = {}, {}
    for r in range(h):
        for c in range(w):
            if in_g[r][c]:
                cols_in.setdefault((c, in_g[r][c]), []).append(r)
            if out_g[r][c]:
                cols_out.setdefault((c, out_g[r][c]), []).append(r)
    fall = 0
    for key, rs in cols_in.items():
        rs_out = cols_out.get(key)
        if rs_out is None or len(rs_out) != len(rs):
            return None
        for a, b in zip(sorted(rs), sorted(rs_out)):
            fall = max(fall, b - a)
    return fall


def _check(ground, pairs, **kw):
    """ground(input_i, **kw) == output_i for EVERY pair, else False."""
    for p in pairs:
        out = ground(p["input"], **kw)
        if out is None or out != p["output"]:
            return False
    return True


def discover_physics_rule(pairs):
    """Search the physics vocabulary for a rule that explains EVERY train
    pair.  Returns (rule, tried) -- rule None = honest NO RULE; tried records
    what was searched so the abstention names its gap precisely."""
    tried = []

    def hit(op, params, words):
        return {"kind": "physics", "op": op, "params": params, "words": words,
                "evidence": ["pair%d reproduced by %s" % (i, op)
                             for i in range(len(pairs))]}, tried

    for params in GRAVITY_DROP_PARAMS:
        ok = _check(ground_gravity_drop, pairs, params=params)
        tried.append({"op": "gravity_drop", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            f = _max_column_fall(pairs[0]["input"], pairs[0]["output"])
            tail = "" if f is None else " (deepest fall in pair 0: %d " \
                "cells)" % f
            if params["per_object"]:
                words = ("gravity_drop: every object fell rigidly straight "
                         "down until the floor, a foreign cell or its own "
                         "lower ink supported it" + tail)
            else:
                words = ("gravity_drop: every ink cell fell down its own "
                         "column until the floor, a foreign cell or a cell "
                         "of its own color supported it (per-column drop, "
                         "vertical order preserved)" + tail)
            return hit("gravity_drop", params, words)

    for params in GRAVITY_ROLL_PARAMS:
        ok = _check(ground_gravity_roll, pairs, params=params)
        tried.append({"op": "gravity_roll", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            side = params["direction"]
            return hit("gravity_roll", params,
                       "gravity_roll: every object fell, then rolled %s "
                       "until it came to rest -- at a wall, in a gap, or "
                       "against an earlier roller" % (
                           "toward its nearest wall" if side == "nearest"
                           else side))

    for params in STACK_SETTLE_PARAMS:
        ok = _check(ground_stack_settle, pairs, params=params)
        tried.append({"op": "stack_settle", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            return hit("stack_settle", params,
                       "stack_settle: gravity passes repeated until stable -- "
                       "every object came to rest on the floor, on the ink "
                       "below it, or on an earlier pass's stack")

    for liq in SINK_FLOAT_LIQUIDS:
        for fr in SINK_FLOAT_RULES:
            params = {"liquid_color": liq, "float_rule": fr}
            ok = _check(ground_sink_float, pairs, params=params)
            tried.append({"op": "sink_float", "params": params,
                          "verdict": "fit" if ok else "no"})
            if ok:
                if fr == "lighter":
                    fl = ", ".join(COLOR_NAMES.get(c, str(c))
                                   for c in range(1, liq)) or "none"
                    words = ("sink_float: the liquid line is the full-width "
                             "%s row; objects lighter than the liquid (%s) "
                             "float on its surface, everything else sank "
                             "below the line and rested on the floor" % (
                                 COLOR_NAMES.get(liq, str(liq)), fl))
                else:
                    words = ("sink_float: the liquid line is the full-width "
                             "%s row; nothing floats -- every object sank "
                             "below the line and rested on the floor" %
                             COLOR_NAMES.get(liq, str(liq)))
                return hit("sink_float", params, words)

    return None, tried


def apply_physics_rule(rule, grid):
    """The SAME ground() that passed discovery, applied to a held-out input."""
    op, params = rule["op"], rule["params"]
    if op == "gravity_drop":
        return ground_gravity_drop(grid, params)
    if op == "gravity_roll":
        return ground_gravity_roll(grid, params)
    if op == "stack_settle":
        return ground_stack_settle(grid, params)
    if op == "sink_float":
        return ground_sink_float(grid, params)
    raise ValueError("unknown physics op %r" % op)


# ---------------------------------------------------------------------------
# registration -- how this vocabulary reaches the solver (the arc_solve hook
# calls register; the wrapper mirrors arc_primitives' integration: transforms
# -> drawing -> primitives -> physics)
# ---------------------------------------------------------------------------
def register(adapter):
    """Wrap arc_adapter.hypothesize_rule / apply_rule: when EVERY earlier
    vocabulary abstains, the physics vocabulary is searched under the same
    M13 law; rules of kind 'physics' dispatch to apply_physics_rule.
    set_enabled turns the layer off without unwrapping (the A/B baseline)."""
    if getattr(register, "_done", False):
        return
    register._done = True
    base_hyp = adapter.hypothesize_rule
    base_apply = adapter.apply_rule

    def hypothesize_rule(pairs):
        rep = base_hyp(pairs)
        if rep["rule"] is None and getattr(adapter, "_physics_enabled",
                                           False):
            rule, tried = discover_physics_rule(pairs)
            if rule is not None:
                rep["rule"] = rule
                rep["all_consistent"] = \
                    list(rep["all_consistent"]) + ["%s:%s" % (rule["kind"],
                                                             rule["op"])]
                rep["recurrence"][rule["op"]] = "all %d pairs" % len(pairs)
                rep["gap"] = None
            else:
                rep["gap"] = ("%s; physics vocabulary: %d settings "
                              "searched (%s), none reproduced every pair"
                              % (rep["gap"], len(tried),
                                 ", ".join(sorted({t["op"] for t in tried}))))
        return rep

    def apply_rule(rule, grid):
        if rule is not None and rule.get("kind") == "physics":
            out = apply_physics_rule(rule, grid)
            if out is None:
                return None, ("physics rule '%s' failed its precondition on "
                              "the test input -- no prediction (honest "
                              "abstention)" % rule["op"])
            return out, ("%s applied (same ground() that passed recurrence "
                         "on all train pairs)" % rule["op"])
        return base_apply(rule, grid)

    adapter.hypothesize_rule = hypothesize_rule
    adapter.apply_rule = apply_rule
    adapter._physics_enabled = True


def set_enabled(adapter, flag):
    """Physics layer on/off (the A/B baseline runs with it off)."""
    adapter._physics_enabled = bool(flag)


# ---------------------------------------------------------------------------
# the gravity-shape filter -- deterministic, train pairs only
# ---------------------------------------------------------------------------
def _shape_sig(comp):
    """Translation-invariant signature: (color, normalized cell pattern)."""
    return (comp["color"], tuple(sorted((r - comp["r0"], c - comp["c0"])
                                        for r, c in comp["cells"])))


def _pair_objects_fall(in_g, out_g):
    """ONE pair shows objects moved DOWN: same dims; every input object
    (4-connected component) that reappears in the output (same color, same
    normalized shape -- the adapter's own MOVED matching) has a
    non-decreasing row sum (nothing rose), an unchanged column sum (columns
    preserved), and at least one matched object strictly fell.  Added or
    removed ink is not forbidden -- the filter measures the objects' motion,
    the M13 recurrence decides the rule."""
    hi, wi = grid_dims(in_g)
    ho, wo = grid_dims(out_g)
    if (hi, wi) != (ho, wo):
        return False
    out_by = {}
    for comp in components(out_g):
        out_by.setdefault(_shape_sig(comp), []).append(comp)
    matched = fell = 0
    used = set()
    for comp in components(in_g):
        for cand in out_by.get(_shape_sig(comp), []):
            if id(cand) in used:
                continue
            used.add(id(cand))
            matched += 1
            if sum(r for r, _c in cand["cells"]) < \
                    sum(r for r, _c in comp["cells"]):
                return False  # an object rose: not gravity
            if sum(c for _r, c in cand["cells"]) != \
                    sum(c for _r, c in comp["cells"]):
                return False  # columns moved: not a straight drop
            if sum(r for r, _c in cand["cells"]) > \
                    sum(r for r, _c in comp["cells"]):
                fell += 1
            break
    return matched > 0 and fell > 0


def _pair_moves_pure(in_g, out_g):
    """The PURE vertical-move sub-check: per (column, color) cell counts
    unchanged (nothing recolored, added or removed) and, aligned top-down,
    every cell lands at an equal-or-lower row in its own column."""
    hi, wi = grid_dims(in_g)
    ho, wo = grid_dims(out_g)
    if (hi, wi) != (ho, wo):
        return False
    cols_in, cols_out = {}, {}
    for r in range(hi):
        for c in range(wi):
            if in_g[r][c]:
                cols_in.setdefault((c, in_g[r][c]), []).append(r)
            if out_g[r][c]:
                cols_out.setdefault((c, out_g[r][c]), []).append(r)
    if set(cols_in) != set(cols_out):
        return False
    moved = False
    for key, rs_in in cols_in.items():
        rs_out = cols_out[key]
        if len(rs_in) != len(rs_out):
            return False
        for a, b in zip(sorted(rs_in), sorted(rs_out)):
            if b < a:
                return False
            if b > a:
                moved = True
    return moved


def looks_physical(task):
    """A task looks gravity-shaped iff EVERY train pair shows objects moved
    down with columns preserved (the declared filter).  Deterministic; train
    pairs only -- held-out test outputs are never opened for filtering."""
    return bool(task["train"]) and \
        all(_pair_objects_fall(p["input"], p["output"])
            for p in task["train"])


# ---------------------------------------------------------------------------
# the test bench -- deterministic, one pass, external scorer
# ---------------------------------------------------------------------------
ARC1_SEED = 45
ARC1_N = 10
AGI2_SEED = 46
AGI2_N = 10
REGRESSION_SEED = 42   # the wave-1 sample that must stay solved


def _verdict(tid, loader):
    """solve + external score (arc_solve.score), with the physics layer as
    shipped (enabled, on top of every earlier vocabulary)."""
    import arc_adapter
    import arc_solve
    task = loader(tid)
    rep = arc_adapter.solve_task(task)
    return arc_solve.score(task, rep), rep


def _rule_tag(rep):
    """Which vocabulary won, and with what: 'physics:gravity_drop{...}' or
    the earlier layer's op, or '-' for an abstention."""
    rule = rep["rule"]
    if rule is None:
        return "-"
    kind = rule.get("kind", "transform")
    if "op" in rule:
        return "%s:%s %s" % (kind, rule["op"], rule["params"])
    return "%s %s" % (kind, rule.get("k", ""))


def main():
    import arc_adapter
    import arc_primitives
    import arc_solve
    print("=" * 74)
    print("MORTAR / ARC -- PHYSICAL SEMANTICS (wave 4): gravity | support | "
          "buoyancy")
    print("operators: gravity_drop (per-column | rigid) | gravity_roll")
    print("           (left | right | nearest) | stack_settle | sink_float")
    print("           (liquid line, lighter floats)")
    print("law: transforms -> drawing -> primitives -> physics; M13 "
          "recurrence --")
    print("     ONE parameter set reproduces EVERY train pair; scorer "
          "external;")
    print("     the gravity filter is train-pairs only; eval is counted, "
          "never solved.")
    print("=" * 74)
    print()

    # ---- PART A: the ARC-1 physical family ---------------------------------
    print("-" * 74)
    print("PART A -- ARC-1 gravity-shaped tasks (filter: every train pair "
          "shows objects")
    print("moved down, columns preserved; sample: seed-%d order, up to %d)"
          % (ARC1_SEED, ARC1_N))
    print("-" * 74)
    train_hits = [t for t in task_ids() if looks_physical(load_task_safe(t))]
    eval_hits = [t for t in task_ids("evaluating")
                 if looks_physical(load_task_safe(t, "evaluating"))]
    print("filter count: %d/%d training + %d/%d evaluating look gravity-"
          "shaped (eval counted only -- the split law keeps eval out of the "
          "solver)" % (len(train_hits), len(task_ids()),
                       len(eval_hits), len(task_ids("evaluating"))))
    pure = sum(1 for t in train_hits
               if all(_pair_moves_pure(p["input"], p["output"])
                      for p in load_task_safe(t)["train"]))
    print("  of the %d training hits, %d are PURE vertical moves (per-cell: "
          "counts unchanged, no recolor, cells only fall)" % (len(train_hits),
                                                              pure))
    ids = sorted(train_hits)
    random.Random(ARC1_SEED).shuffle(ids)
    sample = ids[:ARC1_N]
    print("sample: %s" % sample)
    print()
    res = []
    for tid in sample:
        (verdict, why), rep = _verdict(tid, load_task_safe)
        res.append((tid, verdict, _rule_tag(rep)))
        print("  %s  %-10s %s" % (tid, verdict.upper(), _rule_tag(rep)))
        if rep["rule"] is None:
            print("      abstention audit: %s" % (rep["gap"] or "")[:160])
    n_solved = sum(1 for _t, v, _o in res if v == "solved")
    print()
    print("ARC-1 PHYSICAL: %d/%d  (%s)" % (n_solved, len(res),
          ", ".join("%s:%s" % (t, v) for t, v, _o in res)))
    print()
    print()

    # ---- PART B: AGI-2 first contact ---------------------------------------
    print("-" * 74)
    print("PART B -- AGI-2 gravity family? (data/arc_agi2/training, seed %d, "
          "up to %d)" % (AGI2_SEED, AGI2_N))
    print("-" * 74)
    agi2_ids = arc_primitives.agi2_task_ids()
    agi2_hits = [t for t in agi2_ids
                 if looks_physical(arc_primitives.load_agi2_task(t))]
    print("filter count: %d/%d AGI-2 training tasks look gravity-shaped"
          % (len(agi2_hits), len(agi2_ids)))
    ids2 = sorted(agi2_hits)
    random.Random(AGI2_SEED).shuffle(ids2)
    sample2 = ids2[:AGI2_N]
    print("sample: %s" % sample2)
    print()
    res2 = []
    for tid in sample2:
        (verdict, why), rep = _verdict(tid,
                                       arc_primitives.load_agi2_task)
        res2.append((tid, verdict))
        print("  %s  %-10s %s" % (tid, verdict.upper(), _rule_tag(rep)))
        if rep["rule"] is None:
            print("      abstention audit: %s" % (rep["gap"] or "")[:160])
    n_agi2 = sum(1 for _t, v in res2 if v == "solved")
    print()
    print("AGI-2 CONTACT: %d/%d  (%s)" % (n_agi2, len(res2),
          ", ".join("%s:%s" % (t, v) for t, v in res2)))
    print("gravity-family finding: AGI-2 physical rate %d/%d vs ARC-1 %d/%d"
          % (len(agi2_hits), len(agi2_ids), len(train_hits),
             len(task_ids())))
    print()
    print()

    # ---- PART C: regression -------------------------------------------------
    print("-" * 74)
    print("PART C -- REGRESSION: the wave-1 seed-%d sample, physics ON vs OFF"
          % REGRESSION_SEED)
    print("(the sample's verdicts must be UNCHANGED by the physics layer;")
    print(" d22278a0 is a HISTORICAL abstention -- arc_solve.ABSTAINED_IDS --")
    print(" so the pass law is 'nothing solved became unsolved', not '3/3')")
    print("-" * 74)
    import arc_adapter
    reg = sorted(random.Random(REGRESSION_SEED).sample(sorted(task_ids()), 3))
    ok = True
    for tid in reg:
        set_enabled(arc_adapter, False)   # the pre-physics engine
        (v_off, _), _rep_off = _verdict(tid, load_task_safe)
        set_enabled(arc_adapter, True)
        (v_on, _), rep_on = _verdict(tid, load_task_safe)
        same = v_off == v_on
        ok = ok and same
        print("  %s  physics-off:%-10s physics-on:%-10s %s  %s" % (
            tid, v_off.upper(), v_on.upper(),
            "unchanged" if same else "CHANGED", _rule_tag(rep_on)))
    print()
    print("REGRESSION: %s -- the physics layer %s the seed-%d sample's "
          "verdicts" % ("PASS" if ok else "FAIL",
                        "did not change" if ok else "CHANGED",
                        REGRESSION_SEED))
    print()
    print("[law] one pass, one verdict; the operators were declared from the")
    print("      physics (down = +1 gravity, rest = supported from below),")
    print("      not from any task's held-out truth; the filter reads TRAIN")
    print("      pairs only; the scorer is external; abstention first-class.")
    return res, res2, ok


def load_task_safe(tid, split="training"):
    """arc_loader.load_task, imported lazily so the module stays importable
    from arc_solve without cycles."""
    import arc_loader
    return arc_loader.load_task(tid, split)


if __name__ == "__main__":
    main()
