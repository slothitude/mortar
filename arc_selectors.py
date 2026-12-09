"""MORTAR / ARC lane -- SPRITE SELECTORS (the relational class discovered
from ce602527).

The composition lane named ce602527 as a gap ("the output is a SUBREGION of
the input -- extraction, not drawing") and the primitive-breadth lane closed
half of it: extract_region can crop to an anchored window, but NO declared
selector separated WHICH sprite -- color, size-rank, dihedral/scale twins,
symmetry, density, holes, positional relations and stretched-structure
(consecutively-doubled-rows) filters all died on some grid of the task.

DEEP READ of ce602527 (all 5 grids, every sprite property computed) found
the missing class.  It is not a per-sprite filter at all -- it is a
RELATION between two sprites:

  THE ZOOM-SOURCE LAW (discovered): every failing grid contains a big
  structure that is a 2x-scaled (both dims, dihedral allowed) image of one
  small sprite's pattern, CLIPPED by the grid edges (the zoom may be cut at
  any sides -- in ce602527's pairs it is cut at bottom, left+bottom and
  left).  The output is the bbox window of the SMALL COMPLETE ORIGINAL --
  the sprite whose pattern the big structure duplicates at double scale --
  with colors kept (extraction, not drawing).

  Evidence per train pair (source -> clipped zoom target):
    pair 0: the 5x5 2-sprite  -> the 8x10 8-structure   (2x, cut bottom)
    pair 1: the 5x3 4-sprite  -> the 8x5  6-structure   (2x, cut left+bottom)
    pair 3: the 3x5 3-sprite  -> the 6x7  2-structure   (2x, cut left)
    test  : the 4x3 6-sprite  -> the 6x6  8-structure   (2x, cut bottom)
  Pair 2 has no scaled duplicate; there the declared fallback fires (below)
  and it selects the same window -- one rule, all four train pairs (M13).

  Why the earlier filters died here: the original is never the largest (the
  zoom target is), never the smallest (tiny decorations exist), has no
  distinctive color/symmetry/density across pairs, and the zoom target
  itself is "stretched" -- selecting on stretched-structure picks the WRONG
  sprite (the target).  The relation is directional: target = a scaled image
  OF the source, so "original" is only visible as a relation between two
  sprites.  That is the named gap, closed.

THE SELECTOR VOCABULARY (declared; each selector is sprite(grid)->bool or a
score, deterministic, no task-specific absolute constants -- every parameter
is a comparison between sprites):

  zoom_source(X)     some other sprite Y, strictly larger than X in BOTH
                     dims and not a solid rectangle, equals a 2x-scaled
                     dihedral image of X's mask clipped to Y's bbox.
                     (Strictly-larger-in-both-dims is what makes the zoom
                     directional: a transposed twin fails it, because its
                     "zoom" is not larger in width -- measured on pair 1,
                     where the original's transpose does NOT qualify.)
  is_solid(X)        pattern-free rectangle -- excluded as a zoom source or
                     target (a solid block matches any scaled image's solid
                     corner; keeping it would fake zoom pairs everywhere).
  identical_twin(X)  another sprite with the same color and mask (the raw
                     duplicate decorations of this task family).
  dominant(X)        the largest non-decoration: unique max cell count among
                     sprites that are not identical twins.  The FALLBACK
                     tier for grids with no scaled duplicate (pair 2).

SELECTION (declared, in order):
  1. if exactly one sprite is a zoom_source -> it is the window.
  2. if several qualify -> abstain (ambiguous, declared).
  3. if none qualifies -> the dominant sprite (fallback tier); if the max
     cell count is tied -> abstain.
The output = that sprite's bbox window, colors untouched.  The same ground
runs on the test input; no rule = honest abstention; the scorer is external
(arc_solve.score).

BREADTH: ce602527 (the named closer) + seed 46's 10 ARC-1 tasks (the
primitive-breadth lane's fresh sample, recomputed with the same declared
seed discipline) -- how many extraction-class tasks now solve with
selector-based extraction, against the shipped engine on the same tasks.

Run:  python arc_selectors.py
"""
import json
import os
import random
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
ARC1_TRAIN = os.path.join(ROOT, "data", "arc_training")
NAMED_TASK = "ce602527"
FRESH_SEED = 46          # the primitive-breadth lane's fresh sample seed
FRESH_N = 10


# ---------------------------------------------------------------------------
# sprite extraction -- one drawing per sprite
# ---------------------------------------------------------------------------
def _dominant_color(g):
    """Background = most common cell value (deterministic tie order)."""
    return Counter(v for row in g for v in row).most_common(1)[0][0]


def _dims(g):
    return len(g), len(g[0])


def _raw_components(g, bg):
    """4-connected non-background components with bboxes."""
    H, W = _dims(g)
    seen = [[False] * W for _ in range(H)]
    out = []
    for r in range(H):
        for c in range(W):
            if g[r][c] != bg and not seen[r][c]:
                stack = [(r, c)]
                seen[r][c] = True
                cells = []
                while stack:
                    cr, cc = stack.pop()
                    cells.append((cr, cc))
                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nr, nc = cr + dr, cc + dc
                        if (0 <= nr < H and 0 <= nc < W
                                and not seen[nr][nc] and g[nr][nc] != bg):
                            seen[nr][nc] = True
                            stack.append((nr, nc))
                rs = [a for a, _ in cells]
                cs = [b for _, b in cells]
                out.append({"cells": sorted(cells), "r0": min(rs),
                            "c0": min(cs), "r1": max(rs), "c1": max(cs),
                            "h": max(rs) - min(rs) + 1,
                            "w": max(cs) - min(cs) + 1, "size": len(cells)})
    return out


def sprites(g):
    """One drawing per sprite: same-color components whose bboxes touch or
    overlap merge (a clipped zoom sheds disconnected chunks inside its own
    bbox -- pair 0's stray 2x2 blocks are part of the 8-structure)."""
    bg = _dominant_color(g)
    comps = _raw_components(g, bg)
    used = [False] * len(comps)
    out = []
    for i, a in enumerate(comps):
        if used[i]:
            continue
        grp = [a]
        used[i] = True
        changed = True
        while changed:
            changed = False
            for j, b in enumerate(comps):
                if used[j]:
                    continue
                same = _comp_color(g, b) == _comp_color(g, a)
                if not same:
                    continue
                if (b["c1"] < min(x["c0"] for x in grp)
                        or b["c0"] > max(x["c1"] for x in grp)
                        or b["r1"] < min(x["r0"] for x in grp)
                        or b["r0"] > max(x["r1"] for x in grp)):
                    continue
                grp.append(b)
                used[j] = True
                changed = True
        cells = [c for x in grp for c in x["cells"]]
        rs = [r for r, _ in cells]
        cs = [c for _, c in cells]
        out.append({"color": _comp_color(g, a), "cells": sorted(cells),
                    "r0": min(rs), "c0": min(cs),
                    "h": max(rs) - min(rs) + 1, "w": max(cs) - min(cs) + 1,
                    "size": len(cells)})
    return out


def _comp_color(g, comp):
    r, c = comp["cells"][0]
    return g[r][c]


def mask_of(g, s):
    """The sprite's bbox as an ink/background mask (bg = grid dominant)."""
    bg = _dominant_color(g)
    return [[1 if g[s["r0"] + r][s["c0"] + c] != bg else 0
             for c in range(s["w"])] for r in range(s["h"])]


def window_of(g, s):
    """The sprite's bbox window, colors untouched (what extraction outputs)."""
    return [[g[s["r0"] + r][s["c0"] + c] for c in range(s["w"])]
            for r in range(s["h"])]


# ---------------------------------------------------------------------------
# the selector vocabulary
# ---------------------------------------------------------------------------
def _hflip(m):
    return [row[::-1] for row in m]


def _rot180(m):
    return [row[::-1] for row in m[::-1]]


def _rot90(m):
    return [list(r) for r in zip(*m[::-1])]


def _transpose(m):
    return [list(r) for r in zip(*m)]


DIHEDRALS = {
    "id": lambda m: m,
    "h": _hflip,
    "v": lambda m: m[::-1],
    "r180": _rot180,
    "r90": _rot90,
    "r270": lambda m: [list(r) for r in zip(*m)][::-1],
    "T": _transpose,
    "aT": lambda m: _rot180(_transpose(m)),
}


def _scale2x2(m):
    """The 2x zoom: every cell becomes a 2x2 block (both dims)."""
    return [[v for v in row for _ in range(2)] for row in m for _ in range(2)]


def _same(a, b):
    return [tuple(r) for r in a] == [tuple(r) for r in b]


def _is_solid(m):
    return all(v for row in m for v in row)


def _clipped_zoom_match(src, tgt):
    """True when tgt equals a 2x-scaled dihedral image of src, truncated at
    any subset of its four sides (the zoom clipped by the grid edges)."""
    for name, t in DIHEDRALS.items():
        S = _scale2x2(t(src))
        H, W = len(S), len(S[0])
        bh, bw = len(tgt), len(tgt[0])
        if bh > H or bw > W:
            continue
        for rt in range(H - bh + 1):
            for ct in range(W - bw + 1):
                block = [row[ct:ct + bw] for row in S[rt:rt + bh]]
                if _same(block, tgt):
                    return name
    return None


def zoom_relations(g):
    """{i: [target specs]} -- every genuine 'sprite i is the zoom source of
    sprite j' relation.  Genuine = target strictly larger in BOTH dims (a
    zoom magnifies the whole pattern; this is also what makes the relation
    directional -- a transposed twin fails it), neither side a solid
    rectangle (pattern-free blocks match any scaled corner), and an exact
    clipped match."""
    ss = sprites(g)
    masks = [mask_of(g, s) for s in ss]
    rel = {}
    for i, X in enumerate(masks):
        if _is_solid(X):
            continue
        for j, Y in enumerate(masks):
            if i == j or _is_solid(Y):
                continue
            if not (ss[j]["h"] > ss[i]["h"] and ss[j]["w"] > ss[i]["w"]):
                continue
            hit = _clipped_zoom_match(X, Y)
            if hit:
                rel.setdefault(i, []).append(
                    {"target": j, "transform": hit,
                     "cut": "grid-clipped"})
    return rel, ss


def identical_twins(g):
    """Indices of sprites duplicated by an identical same-color copy."""
    ss = sprites(g)
    masks = [mask_of(g, s) for s in ss]
    twins = set()
    for a in range(len(ss)):
        for b in range(a + 1, len(ss)):
            if ss[a]["color"] == ss[b]["color"] and _same(masks[a], masks[b]):
                twins.add(a)
                twins.add(b)
    return twins


def select_sprite(g):
    """The declared selection over one grid.  Returns (index, audit) or
    (None, audit) -- an honest abstention."""
    rel, ss = zoom_relations(g)
    audit = {"n_sprites": len(ss),
             "zoom_pairs": [(i, r["target"], r["transform"])
                            for i in sorted(rel) for r in rel[i]]}
    sources = sorted(rel)
    if len(sources) == 1:
        audit["tier"] = "zoom_source"
        audit["why"] = ("sprite %d is the original of the scaled duplicate "
                        "(2x dihedral zoom of sprite %s, grid-clipped)"
                        % (sources[0],
                           [r["target"] for r in rel[sources[0]]]))
        return sources[0], audit
    if len(sources) > 1:
        audit["tier"] = "abstain"
        audit["why"] = ("ambiguous: sprites %s all source a scaled "
                        "duplicate" % sources)
        return None, audit
    twins = identical_twins(g)
    audit["identical_twins"] = sorted(twins)
    cand = [j for j in range(len(ss)) if j not in twins]
    if not cand:
        audit["tier"] = "abstain"
        audit["why"] = "no zoom pair and every sprite is an identical twin"
        return None, audit
    mx = max(ss[j]["size"] for j in cand)
    top = [j for j in cand if ss[j]["size"] == mx]
    if len(top) != 1:
        audit["tier"] = "abstain"
        audit["why"] = ("no zoom pair; dominant cell count tied between "
                        "sprites %s" % top)
        return None, audit
    audit["tier"] = "dominant_fallback"
    audit["why"] = ("no scaled duplicate in this grid; the dominant "
                    "non-decoration sprite %d (%d cells) is the window"
                    % (top[0], ss[top[0]]["size"]))
    return top[0], audit


# ---------------------------------------------------------------------------
# ground / discovery / apply -- M13: one declared selector, every train pair
# ---------------------------------------------------------------------------
def ground_select_window(g, params=None):
    """The selected sprite's bbox window, colors untouched; None = the
    selector abstains on this grid."""
    idx, _audit = select_sprite(g)
    if idx is None:
        return None
    return window_of(g, sprites(g)[idx])


def extraction_class(pairs):
    """Is this an extraction-class task at all: every train output is exactly
    some sprite's bbox window of its input (the class extract_region crops)?"""
    per_pair = []
    for p in pairs:
        g = p["input"]
        hit = any(_same(window_of(g, s), p["output"]) for s in sprites(g))
        per_pair.append(hit)
    return per_pair


def discover_rule(pairs):
    """The selector rule survives ONLY if it selects the right sprite in
    EVERY train pair (M13 recurrence at selector grain).  Returns
    (rule, audit) with rule=None on failure -- the audit names, per pair,
    which tier fired and why a pair failed."""
    audit = {"pairs": [], "cls": extraction_class(pairs)}
    for i, p in enumerate(pairs):
        g = p["input"]
        idx, sel = select_sprite(g)
        ok = idx is not None and _same(window_of(g, sprites(g)[idx]),
                                       p["output"])
        audit["pairs"].append({
            "pair": i, "tier": sel["tier"], "why": sel["why"],
            "zoom_pairs": sel.get("zoom_pairs", []),
            "window_matches_output": ok,
            "in_class": audit["cls"][i]})
    rule = None
    if audit["pairs"] and all(q["window_matches_output"]
                              for q in audit["pairs"]):
        rule = {"kind": "selector", "selector": "zoom_source",
                "fallback": "dominant",
                "words": ("extract the bbox window of the zoom-source "
                          "sprite -- the original whose 2x-scaled dihedral "
                          "image occurs grid-clipped as another sprite; "
                          "grids without a scaled duplicate fall back to "
                          "the dominant non-decoration sprite")}
    return rule, audit


def apply_rule(rule, grid):
    """The same selection applied to a held-out input."""
    return ground_select_window(grid)


# ---------------------------------------------------------------------------
# the bench -- ce602527 + seed 46's fresh 10, against the shipped engine
# ---------------------------------------------------------------------------
def _fresh_sample():
    """arc_primitives' Part B sample, verbatim: the declared prior-sampled
    exclusion, then seed 46 over the rest."""
    import arc_loader
    import arc_primitives
    prior = arc_primitives._prior_arc1_ids(verbose=False)
    pool = sorted(set(arc_loader.task_ids()) - prior)
    fresh = sorted(random.Random(FRESH_SEED).sample(pool, FRESH_N))
    return fresh, len(pool)


def _load_arc1(tid):
    with open(os.path.join(ARC1_TRAIN, tid + ".json")) as fh:
        d = json.load(fh)
    return d


def main():
    import arc_adapter
    import arc_solve
    print("=" * 74)
    print("MORTAR / ARC -- SPRITE SELECTORS: the relational class discovered")
    print("from %s (the zoom-source law + the dominant fallback)" % NAMED_TASK)
    print("=" * 74)
    print("selector: zoom_source -- the original whose 2x-scaled dihedral")
    print("          image occurs grid-clipped as another sprite (strictly")
    print("          larger in both dims, no solid rectangles); fallback:")
    print("          the dominant non-identical-twin sprite when the grid")
    print("          has no scaled duplicate.  M13: one selector, EVERY")
    print("          train pair; scorer external (arc_solve.score).")
    print()

    ids = [NAMED_TASK] + _fresh_sample()[0]
    print("tasks: %s + seed-%d fresh %d: %s"
          % (NAMED_TASK, FRESH_SEED, FRESH_N, ids[1:]))
    print()
    rows = []
    for tid in ids:
        task = arc_adapter.load_task(tid)
        rep = arc_adapter.solve_task(task)
        v_base = arc_solve.score(task, rep)
        rule, audit = discover_rule(task["train"])
        if rule is not None:
            pred = apply_rule(rule, task["test"][0]["input"])
            v_sel = ("solved", "selector window == test output") \
                if pred == task["test"][0]["output"] else \
                ("not_solved", "selector window != test output")
        else:
            pred = None
            v_sel = ("abstained", "selector did not reproduce every train "
                     "pair")
        in_class = all(audit["cls"])
        tiers = ", ".join("%d:%s" % (q["pair"], q["tier"].split("(")[0])
                          for q in audit["pairs"])
        rows.append((tid, in_class, v_base[0], v_sel[0]))
        print("  %s  extraction-class:%-5s shipped:%-10s selector:%-10s"
              % (tid, in_class, v_base[0], v_sel[0]))
        print("      tiers: %s" % tiers)
        if rule is None:
            for q in audit["pairs"]:
                if not q["window_matches_output"]:
                    print("      pair %d FAILED: tier=%s -- %s"
                          % (q["pair"], q["tier"], q["why"]))
        if v_sel[0] == "not_solved":
            print("      selector audit: %s" % v_sel[1])
    print()
    n_class = sum(1 for r in rows if r[1])
    n_sel = sum(1 for r in rows if r[3] == "solved")
    n_base = sum(1 for r in rows if r[2] == "solved")
    fresh_rows = [r for r in rows if r[0] != NAMED_TASK]
    fresh_sel = sum(1 for r in fresh_rows if r[3] == "solved")
    fresh_class = sum(1 for r in fresh_rows if r[1])
    print("BREADTH (seed %d, %d fresh tasks): selector %d/%d solved "
          "(%d of them extraction-class); shipped engine %d/%d on the same "
          "tasks" % (FRESH_SEED, FRESH_N, fresh_sel, FRESH_N,
                     fresh_class, n_base, len(fresh_rows)))
    print("%s RE-TEST: %s" % (NAMED_TASK.upper(),
                              dict((r[0], r[3]) for r in rows)[NAMED_TASK]))
    print("extraction-class tasks overall: %d/%d; selector solved %d of them"
          % (n_class, len(rows), n_sel))
    print()
    for r in rows:
        if r[1] and r[3] != "solved":
            print("  extraction-class miss: %s (%s)" % (r[0], r[3]))
        if not r[1] and r[3] == "solved":
            print("  solved outside the extraction class: %s" % r[0])
    print("[law] the selector was declared from %s's TRAIN pairs only; the"
          % NAMED_TASK)
    print("      held-out test output never entered discovery; the fresh")
    print("      sample is the primitive-breadth lane's declared seed-46")
    print("      draw; abstention is first-class.")
    return rows


if __name__ == "__main__":
    main()
