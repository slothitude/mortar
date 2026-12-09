"""MORTAR / ARC AGI-2 lane -- CONTEXT-BASIS RESEARCH (what the predicates lane
left open: WHY did relation-record predicates capture zero new conditional
collapse beyond the 0.52% color/size baseline?).

The predicates lane (arc_predicates.py) tested 48 predicates over the
adapter's records -- color-is / size-threshold / shape-is-rectangle /
position-quadrant / count-in-grid / touches-edge / contains-object /
moved-direction -- and found conditional-collapse identical to the hardcoded
104-family: 16 of 3,083 structural pairs (0.52%), all caught by the
color/size subfamily.  The basis was wrong.  This module does not guess the
right one; it MEASURES it from AGI-2's own failing tasks:

  1. SAMPLE  -- every AGI-2 training task through the adapter's FULL global
     search (arc_adapter.hypothesize_rule: transform vocabulary THEN drawing
     vocabulary, one rule for every train pair).  A task is kept iff the
     search FAILS (rule is None) -- the class that needs context.  Declared
     sampling rule: sorted pool, seed-45 shuffle (the lane's precedent),
     first 30 failures that have >=1 same-dims pair with a changed cell.
  2. MEASURE -- per kept task, per same-dims train pair: the changed-cell
     mask (in != out), then a DECLARED vocabulary of per-cell scope features
     (13 kinds / 59 settings; strip band parameters are the only derived
     settings -- read off the first changed pair, cross-validated on every
     pair).  PASS 1: a feature SETTING partitions a task when changed ==
     feature on EVERY cell of EVERY same-dims pair -- one setting for the
     whole task (the M13 discipline at feature level), both sides exercised.
     PASS 2 (declared after pass 1's failure mode was measured): color x
     <basis> conjunctions on pass-1 nulls -- one color setting AND one
     non-color setting, 10 x 49 -- because the measured pass-1 failure mode
     is over-selection (only a SUBSET of one color's cells change).
  3. AGGREGATE -- the frequency distribution of the winning scope basis per
     task (pass 1 before pass 2, declared priority order, simple -> complex,
     each task counted once), plus raw per-family coverage, pair-level
     diagnostics, and the honest NULL count (tasks NO feature partitions).
  4. VERDICT -- each measured basis is marked COVERED (expressible by the
     predicates lane's vocabulary) or OUTSIDE (not expressible: that lane
     selects WHOLE shapes -- color/size/quadrant/touches-edge/contains all
     pick shapes and mask every PART_OF cell; no cell-level position,
     parity, ring, region, interior, hole or adjacency basis exists there).

EVIDENCE LAW: 0 LLM calls; every number MEASURED (deterministic CPU checks
over data/arc_agi2/training only), DERIVED (arithmetic), or DECLARED (fixed
before the run).  Read-only on every existing file; eval splits never
touched; no prediction, no scoring -- measurement of structure only.

Run:  python arc_context_research.py            # sample + measure + aggregate
      python arc_context_research.py --n 30     # declared sample size
"""
import random
import sys
import time
from collections import Counter, defaultdict

from arc_adapter import hypothesize_rule
from arc_loader import COLOR_NAMES, components, grid_dims
from agi2_probes import agi2_task_ids, load_agi2_task

SEED = 45                 # DECLARED: the lane's sampling seed (probe2/fresh law)
DEFAULT_N = 30            # DECLARED: tasks to keep
BFS_DEPTHS = (2, 3)       # DECLARED: near-color distances beyond adjacency
RING_KS = (1, 2, 3)       # DECLARED: edge-ring thicknesses

# DECLARED priority order for the canonical one-basis-per-task assignment
# (simple -> complex; first partitioning family wins the task's row)
PRIORITY = ("color", "size-class", "rectangle", "cell-quadrant",
            "h-strip", "v-strip", "edge-ring", "content-bbox-region",
            "shape-interior", "enclosed-hole", "adjacent-color",
            "near-color", "parity")

# DECLARED verdicts vs arc_predicates.py's vocabulary (color-is /
# size-threshold / shape-is-rectangle / position-quadrant / count-in-grid /
# touches-edge / contains-object / moved-direction -- all WHOLE-SHAPE
# selectors over shape-IS / INSIDE / MOVED records)
COVERED = ("color", "size-class", "rectangle")


def verdict(family):
    if family in COVERED:
        return "COVERED"
    return "OUTSIDE"


# ---------------------------------------------------------------------------
# grid helpers
# ---------------------------------------------------------------------------
def _comp_index(in_g):
    """cell -> component dict (nonzero cells), from arc_loader.components."""
    h, w = grid_dims(in_g)
    idx = [[None] * w for _ in range(h)]
    for s in components(in_g):
        for (r, c) in s["cells"]:
            idx[r][c] = s
    return idx


def _neigh4(r, c, h, w):
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < h and 0 <= nc < w:
            yield nr, nc


def _bbox_nonzero(g):
    h, w = grid_dims(g)
    rs = [r for r in range(h) for c in range(w) if g[r][c] != 0]
    cs = [c for r in range(h) for c in range(w) if g[r][c] != 0]
    if not rs:
        return None
    return (min(rs), min(cs), max(rs), max(cs))


SIZE_CLASSES = (("small", lambda n: n <= 2),
                ("medium", lambda n: 3 <= n <= 8),
                ("large", lambda n: n >= 9))


def _holes(g):
    """Background cells NOT 4-connected to the border through background."""
    h, w = grid_dims(g)
    seen = [[g[r][c] != 0 for c in range(w)] for r in range(h)]
    stack = [(r, c) for r in range(h) for c in range(w)
             if g[r][c] == 0 and (r in (0, h - 1) or c in (0, w - 1))]
    for r, c in stack:
        seen[r][c] = True
    while stack:
        r, c = stack.pop()
        for nr, nc in _neigh4(r, c, h, w):
            if not seen[nr][nc]:
                seen[nr][nc] = True
                stack.append((nr, nc))
    return [[g[r][c] == 0 and not seen[r][c] for c in range(w)]
            for r in range(h)]


def _dist_mask(g, cc, d):
    """Cells within 4-conn BFS distance d of any cell of color cc."""
    h, w = grid_dims(g)
    dist = [[None] * w for _ in range(h)]
    frontier = []
    for r in range(h):
        for c in range(w):
            if g[r][c] == cc:
                dist[r][c] = 0
                frontier.append((r, c))
    depth = 0
    while frontier and depth < d:
        depth += 1
        nxt = []
        for r, c in frontier:
            for nr, nc in _neigh4(r, c, h, w):
                if dist[nr][nc] is None:
                    dist[nr][nc] = depth
                    nxt.append((nr, nc))
        frontier = nxt
    return [[dist[r][c] is not None and dist[r][c] <= d for c in range(w)]
            for r in range(h)]


# ---------------------------------------------------------------------------
# the DECLARED per-cell scope-feature vocabulary
# every setting exposes pair_mask(gs, cis) -> [mask per grid]
# ---------------------------------------------------------------------------
def build_vocabulary():
    fams = defaultdict(list)

    for c in range(10):                                   # 1. color(C)
        fams["color"].append({
            "name": "color-is(%s)" % COLOR_NAMES[c],
            "pair_mask": lambda gs, cis, cc=c: [
                [[v == cc for v in row] for row in g] for g in gs]})
    for nm, test in SIZE_CLASSES:                         # 2. size-class
        fams["size-class"].append({
            "name": "component-size(%s)" % nm,
            "pair_mask": lambda gs, cis, t=test: [
                [[bool(cis[i][r][c]) and t(cis[i][r][c]["size"])
                  for c in range(grid_dims(g)[1])]
                 for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    fams["rectangle"].append({                            # 3. rectangle
        "name": "component-is-rectangle",
        "pair_mask": lambda gs, cis: [
            [[bool(cis[i][r][c])
              and cis[i][r][c]["h"] * cis[i][r][c]["w"] == cis[i][r][c]["size"]
              for c in range(grid_dims(g)[1])]
             for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    for q, nm in enumerate(("top-left", "top-right",       # 4. cell-quadrant
                            "bottom-left", "bottom-right")):
        top, left = q < 2, q % 2 == 0
        fams["cell-quadrant"].append({
            "name": "cell-quadrant(%s)" % nm,
            "pair_mask": lambda gs, cis, t=top, l=left: [
                [[(r < grid_dims(g)[0] // 2) == t
                  and (c < grid_dims(g)[1] // 2) == l
                  for c in range(grid_dims(g)[1])]
                 for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    for k in RING_KS:                                     # 5. edge-ring(k)
        fams["edge-ring"].append({
            "name": "edge-ring(%d)" % k,
            "pair_mask": lambda gs, cis, kk=k: [
                [[min(r, grid_dims(g)[0] - 1 - r,
                      c, grid_dims(g)[1] - 1 - c) < kk
                  for c in range(grid_dims(g)[1])]
                 for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    fams["content-bbox-region"].append({                  # 6. nonzero bbox region
        "name": "inside-content-bbox",
        "pair_mask": lambda gs, cis: [
            [[(lambda bb: bool(bb) and bb[0] <= r <= bb[2]
               and bb[1] <= c <= bb[3])(_bbox_nonzero(g))
              for c in range(grid_dims(g)[1])]
             for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    fams["shape-interior"].append({                       # 7. embedded ink
        "name": "shape-interior(all-4-neighbours-ink)",
        "pair_mask": lambda gs, cis: [
            [[g[r][c] != 0 and all(g[nr][nc] != 0
                                   for nr, nc in _neigh4(r, c, *grid_dims(g)))
              for c in range(grid_dims(g)[1])]
             for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    fams["enclosed-hole"].append({                        # 8. enclosed background
        "name": "enclosed-hole(background cut off from the border)",
        "pair_mask": lambda gs, cis: [_holes(g) for g in gs]})
    for c in range(10):                                   # 9. adjacent-color(C)
        fams["adjacent-color"].append({
            "name": "adjacent-to-color(%s)" % COLOR_NAMES[c],
            "pair_mask": lambda gs, cis, cc=c: [
                [[any(g[nr][nc] == cc
                      for nr, nc in _neigh4(r, c, *grid_dims(g)))
                  for c in range(grid_dims(g)[1])]
                 for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    for c in range(10):                                   # 10. near-color(C,d>=2)
        for d in BFS_DEPTHS:
            fams["near-color"].append({
                "name": "within-%d-of-color(%s)" % (d, COLOR_NAMES[c]),
                "pair_mask": lambda gs, cis, cc=c, dd=d: [
                    _dist_mask(g, cc, dd) for g in gs]})
    for nm, fn in (("row-even", lambda r, c: r % 2 == 0),  # 11. parity
                   ("col-even", lambda r, c: c % 2 == 0),
                   ("checker-even", lambda r, c: (r + c) % 2 == 0)):
        fams["parity"].append({
            "name": "parity(%s)" % nm,
            "pair_mask": lambda gs, cis, f=fn: [
                [[f(r, c) for c in range(grid_dims(g)[1])]
                 for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]})
    return fams


def strip_settings(pairs_masked):
    """DERIVED bands: parameters read off the first pair with >=1 changed cell
    (min/max changed row, resp. col), then cross-validated on every pair."""
    out = {}
    for axis, family in ((0, "h-strip"), (1, "v-strip")):
        lo = hi = None
        for _g, _o, m in pairs_masked:
            cells = [(r, c) for r, row in enumerate(m)
                     for c, v in enumerate(row) if v]
            if cells:
                lo = min(x[axis] for x in cells)
                hi = max(x[axis] for x in cells)
                break
        if lo is None:
            continue
        kind = "rows" if axis == 0 else "cols"
        out[family] = [{
            "name": "%s(%s %d..%d)" % (family, kind, lo, hi),
            "pair_mask": lambda gs, cis, a=axis, l=lo, hh=hi: [
                [[(r if a == 0 else c) >= l and (r if a == 0 else c) <= hh
                  for c in range(grid_dims(g)[1])]
                 for r in range(grid_dims(g)[0])] for i, g in enumerate(gs)]}]
    return out


# ---------------------------------------------------------------------------
# the partition test (M13 at feature level: one setting, every pair)
# ---------------------------------------------------------------------------
def mask_partition_one(chg, m):
    """ONE pair: changed == mask exactly, both sides exercised."""
    any_fire = any_not = False
    for row_chg, row_m in zip(chg, m):
        for cv, mv in zip(row_chg, row_m):
            if bool(cv) != bool(mv):
                return False
            if mv:
                any_fire = True
            else:
                any_not = True
    return any_fire and any_not


def partitions_masks(masks, pm):
    """THE TASK: changed == masks on EVERY cell of EVERY same-dims pair, with
    both sides exercised across the whole task."""
    for (_g, _o, chg), m in zip(pm, masks):
        if not mask_partition_one(chg, m):
            return False
    return True


def swap_present(in_g, out_g):
    """MEASURED: does one pair contain BOTH an a->b and a b->a recolor
    (a != b) -- a two-way swap no single one-directional predicate can own."""
    seen = set()
    h, w = grid_dims(in_g)
    for r in range(h):
        for c in range(w):
            a, b = in_g[r][c], out_g[r][c]
            if a != b:
                seen.add((a, b))
    return any((b, a) in seen for (a, b) in seen)


def uniform_change_colors(in_g, chg):
    """MEASURED: the set of input colors on changed cells of ONE pair."""
    h, w = grid_dims(in_g)
    return {in_g[r][c] for r in range(h) for c in range(w) if chg[r][c]}


def transition_counts(pm):
    """MEASURED: the changed cells split by transition class -- ADDED INK
    (background -> color: new structure drawn), REMOVED INK (color ->
    background), RECOLORED INK (color -> color)."""
    added = removed = recolored = 0
    for g, o, m in pm:
        h, w = grid_dims(g)
        for r in range(h):
            for c in range(w):
                if not m[r][c]:
                    continue
                a, b = g[r][c], o[r][c]
                if a == 0 and b != 0:
                    added += 1
                elif a != 0 and b == 0:
                    removed += 1
                else:
                    recolored += 1
    return added, removed, recolored


def recolor_map_kind(pm):
    """MEASURED, ink->ink changes only: is (from -> to) a function within
    each pair, and the same function across pairs?
    -> 'multi-valued' (same from-color -> different to-colors in one pair:
       cell-dependent recolor), 'pair-local' (a function, but a DIFFERENT
       one per pair), 'same-partial-map' (one function, all pairs -- the
       global recolor failed only because it applies to a SUBSET of cells),
       or None (no ink->ink changes)."""
    maps = []
    multi = False
    for g, o, _m in pm:
        h, w = grid_dims(g)
        mp = {}
        for r in range(h):
            for c in range(w):
                if g[r][c] != 0 and o[r][c] != 0:
                    a, b = g[r][c], o[r][c]
                    if a in mp and mp[a] != b:
                        multi = True
                    mp[a] = b
        maps.append(mp)
    if not maps or all(not m for m in maps):
        return None
    if multi:
        return "multi-valued"
    if all(m == maps[0] for m in maps):
        return "same-partial-map"
    return "pair-local"


# ---------------------------------------------------------------------------
# the measurement
# ---------------------------------------------------------------------------
def run(n=DEFAULT_N):
    t0 = time.time()
    ids = sorted(agi2_task_ids())
    order = ids[:]
    random.Random(SEED).shuffle(order)       # DECLARED sampling rule

    kept = []                                # (task, pairs_masked, comp_idxs)
    scanned = failures = 0
    drop_pairs_oodims = drop_tasks_nochg = 0
    for tid in order:
        if len(kept) == n:
            break
        scanned += 1
        t = load_agi2_task(tid)
        if hypothesize_rule(t["train"])["rule"] is not None:
            continue                          # global search succeeded
        failures += 1
        pm = []
        for p in t["train"]:
            if grid_dims(p["input"]) != grid_dims(p["output"]):
                drop_pairs_oodims += 1
                continue
            pm.append((p["input"], p["output"],
                       [[a != b for a, b in zip(ra, rb)]
                        for ra, rb in zip(p["input"], p["output"])]))
        if not pm or not any(any(row) for _g, _o, m in pm for row in m):
            drop_tasks_nochg += 1
            continue                          # nothing to scope
        kept.append((t, pm, [_comp_index(g) for g, _o, _m in pm]))

    fams = build_vocabulary()
    fams.update(strip_settings(kept[0][1]))
    n_settings = sum(len(v) for v in fams.values())

    print("=" * 74)
    print("MORTAR / ARC AGI-2 -- CONTEXT-BASIS MEASUREMENT (the predicates")
    print("lane's open question: what basis does AGI-2's context live on?)")
    print("=" * 74)
    print("sampling [DECLARED]: pool = %d AGI-2 training tasks (sorted, seed-%d"
          % (len(ids), SEED))
    print("  shuffle); keep the first %d tasks where the adapter's FULL global"
          % len(kept))
    print("  search (arc_adapter.hypothesize_rule: transform vocabulary then")
    print("  drawing vocabulary, one rule for every train pair) FAILS and >=1")
    print("  same-dims pair has a changed cell; scanned %d tasks, %d global"
          % (scanned, failures))
    print("  failures; dropped %d dims-differ pairs (out of reach) and %d tasks"
          % (drop_pairs_oodims, drop_tasks_nochg))
    print("  with no same-dims change; scope measured on EVERY same-dims train")
    print("  pair, one feature setting for the WHOLE task (M13 at feature")
    print("  level), both sides exercised.  0 LLM calls; read-only; no")
    print("  predictions, no scoring -- structure measurement only.")
    print()
    print("vocabulary [DECLARED]: %d kinds / %d settings -- %s"
          % (len(PRIORITY), n_settings,
             ", ".join("%s(%d)" % (f, len(v))
                       for f, v in sorted(fams.items()) if v)))

    task_rows = []                           # (tid, npairs, fam, setting, tag, chgfrac)
    fam_tasks = Counter()                    # PASS-1 canonical task coverage
    conj_tasks = Counter()                   # PASS-2 partner-family coverage
    fam_pairs = Counter()                    # per-family pair coverage
    diag = Counter()                         # NULL decomposition
    pairs_any = 0                            # pairs SOME setting explains
    pair_totals = sum(len(pm) for _t, pm, _c in kept)
    conj_partners = [(f, s) for f in PRIORITY if f != "color"
                     for s in fams.get(f, [])]
    for t, pm, cis in kept:
        chg_frac = sum(sum(map(sum, m)) for _g, _o, m in pm) / sum(
            grid_dims(g)[0] * grid_dims(g)[1] for g, _o, _m in pm)
        cache = {}                           # (family, setting) -> per-pair masks

        def cmasks(f, s):
            key = (f, s["name"])
            if key not in cache:
                cache[key] = s["pair_mask"]([g for g, _o, _m in pm], cis)
            return cache[key]

        # PASS 1 -- single settings, declared priority order
        win = None
        pairs_hit = set()
        per_fam_hit = defaultdict(set)
        for f in PRIORITY:
            for s in fams.get(f, []):
                ms = cmasks(f, s)
                if win is None and partitions_masks(ms, pm):
                    win = (f, s["name"])
                for i, (_g, _o, chg) in enumerate(pm):
                    if mask_partition_one(chg, ms[i]):
                        pairs_hit.add(i)
                        per_fam_hit[f].add(i)
        for f, idxs in per_fam_hit.items():
            fam_pairs[f] += len(idxs)
        pairs_any += len(pairs_hit)
        if win:
            fam_tasks[win[0]] += 1
            task_rows.append((t["task_id"], len(pm), win[0], win[1],
                              "PARTITIONED", chg_frac))
            continue
        # PASS 2 -- color x <basis> conjunctions (subset-of-a-color scopes:
        # the measured failure mode of pass 1 is over-selection -- only part
        # of a color's cells change).  DECLARED, bounded: one color setting
        # AND one non-color setting (10 x len(conj_partners) conjunctions).
        cwin = None
        for cs in fams.get("color", []):
            cms = cmasks("color", cs)
            for pf, ps in conj_partners:
                pms = cmasks(pf, ps)
                conj = [[[cv and pv for cv, pv in zip(rc, rp)]
                         for rc, rp in zip(mc, mp)]
                        for mc, mp in zip(cms, pms)]
                if partitions_masks(conj, pm):
                    cwin = (pf, "color-is(%s) AND %s" % (
                        cs["name"][len("color-is("):-1], ps["name"]))
                    break
            if cwin:
                break
        if cwin:
            conj_tasks[cwin[0]] += 1
            task_rows.append((t["task_id"], len(pm), cwin[0], cwin[1],
                              "PARTITIONED (color-conjunction)", chg_frac))
            continue
        # NULL decomposition -- MEASURED texture of what the changed cells
        # share instead: two-way swaps, transition classes (added / removed /
        # recolored ink), recolor-map kind, pair-color-uniformity.
        tags = []
        swap = any(swap_present(g, o) for g, o, _m in pm)
        uni_cols = [tuple(sorted(uniform_change_colors(g, m)))
                    for g, _o, m in pm]
        uni = sum(1 for s in uni_cols if len(s) == 1)
        added, removed, recolored = transition_counts(pm)
        tot = added + removed + recolored
        dominant = max((("added-ink", added), ("removed-ink", removed),
                        ("recolored-ink", recolored)), key=lambda x: x[1])[0]
        rkind = recolor_map_kind(pm)
        if swap:
            tags.append("swap(two-way recolor)")
        if len(pairs_hit) == len(pm):
            tags.append("pair-relative scope")
        if uni == len(pm):
            names = "/".join(COLOR_NAMES[s[0]] for s in uni_cols)
            varies = len(set(uni_cols)) > 1
            tags.append("color-uniform-per-pair(%s%s)"
                        % (names, ", varies across pairs" if varies
                           else ", SAME across pairs"))
        if rkind:
            tags.append("map:%s" % rkind)
        tags.append("dominant:%s(%d/%d cells)"
                    % (dominant, max(added, removed, recolored), tot))
        diag["swap"] += 1 if swap else 0
        diag["pair-relative"] += 1 if len(pairs_hit) == len(pm) else 0
        diag["color-uniform-per-pair"] += 1 if uni == len(pm) else 0
        diag["dominant-added-ink"] += 1 if dominant == "added-ink" else 0
        if rkind:
            diag["map:" + rkind] += 1
        task_rows.append((t["task_id"], len(pm), None,
                          " + ".join(tags) if tags else
                          "no tested texture", "NULL", chg_frac))

    print()
    print("-" * 74)
    print("PER-TASK RESULT (canonical: first partitioning family wins)")
    print("-" * 74)
    for tid, np_, f, nm, tag, cf in task_rows:
        print("  %s  pairs=%d  changed=%4.0f%%  %s"
              % (tid, np_, 100 * cf, tag))
        if f:
            print("      basis: %-18s %s  [%s]" % (f, nm, verdict(f)))
        else:
            print("      texture: %s" % nm)

    print()
    print("=" * 74)
    print("THE DISTRIBUTION -- what basis AGI-2's context lives on "
          "(%d tasks)" % len(kept))
    print("=" * 74)
    nnull = sum(1 for r in task_rows if r[4] == "NULL")
    npass1 = sum(1 for r in task_rows if r[4] == "PARTITIONED")
    npass2 = sum(1 for r in task_rows
                 if r[4] == "PARTITIONED (color-conjunction)")
    print("PASS 1 -- single-feature partitions (one setting, every pair):")
    print("%-22s %6s %8s  %-8s %s"
          % ("basis family", "tasks", "share", "verdict", "pair-level hits"))
    for f in PRIORITY:
        nt = fam_tasks.get(f, 0)
        if nt or fam_pairs.get(f, 0):
            print("%-22s %6d %7.1f%%  %-8s %d/%d pairs"
                  % (f, nt, 100.0 * nt / len(kept), verdict(f),
                     fam_pairs.get(f, 0), pair_totals))
    print("%-22s %6d %7.1f%%  %-8s -"
          % ("no single feature", len(kept) - npass1,
             100.0 * (len(kept) - npass1) / len(kept), "-"))
    print()
    print("PASS 2 -- color x <basis> conjunctions on pass-1 nulls (the")
    print("measured pass-1 failure mode: only a SUBSET of one color's cells")
    print("change -- the scope needs a second condition to finish the cut):")
    print("%-22s %6s %8s  %-8s" % ("partner basis", "tasks", "share",
                                   "verdict"))
    for f, nt in sorted(conj_tasks.items(), key=lambda x: -x[1]):
        print("%-22s %6d %7.1f%%  %-8s"
              % ("color + " + f, nt, 100.0 * nt / len(kept), verdict(f)))
    if not conj_tasks:
        print("  (none)")
    print()
    print("pair-level diagnostics: %d/%d same-dims pairs are partitioned by"
          % (pairs_any, pair_totals))
    print("  SOME pass-1 setting (any family); per family: %s"
          % dict(fam_pairs.most_common()))
    print()
    print("NULL DECOMPOSITION (measured texture of the %d null tasks):" % nnull)
    for k in ("swap", "pair-relative", "color-uniform-per-pair",
              "dominant-added-ink", "map:multi-valued", "map:pair-local",
              "map:same-partial-map"):
        if diag.get(k):
            print("  %-24s %d/%d nulls" % (k, diag.get(k), nnull))
    print()
    missing = Counter()
    for f, nt in fam_tasks.items():
        if f not in COVERED:
            missing[f] += nt
    for f, nt in conj_tasks.items():
        missing["color+" + f] += nt
    outside = sorted(missing.items(), key=lambda x: -x[1])
    print("TOP MISSING BASES (OUTSIDE the predicates vocabulary, by frequency):")
    for i, (f, nt) in enumerate(outside[:3], 1):
        print("  %d. %-24s %d/%d tasks (%.1f%%)"
              % (i, f, nt, len(kept), 100.0 * nt / len(kept)))
    if not outside:
        print("  (none -- every firing basis is already COVERED)")
    print()
    print("honest null: %d/%d tasks (%.1f%%) -- NO tested feature (single OR"
          % (nnull, len(kept), 100.0 * nnull / len(kept)))
    print("  color-conjunction) partitions changed-vs-unchanged perfectly")
    print("  across the task's train pairs.")
    print("[evidence] MEASURED: deterministic CPU checks over "
          "data/arc_agi2/training, 0 LLM calls, %.1fs" % (time.time() - t0))
    return {"kept": len(kept), "fam_tasks": dict(fam_tasks),
            "conj_tasks": dict(conj_tasks), "fam_pairs": dict(fam_pairs),
            "null": nnull, "rows": task_rows, "settings": n_settings}


if __name__ == "__main__":
    n = DEFAULT_N
    if "--n" in sys.argv:
        n = int(sys.argv[sys.argv.index("--n") + 1])
    run(n)
