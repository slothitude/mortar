"""MORTAR / ARC lane -- THE WORLD-LOOP r5: RELATIONAL AND CONDITIONAL ACTS
(the two r4 closures: BRANCHING-INK tree acts + CONDITIONAL pairwise acts).

r4's verdict (ARC_WORLDLOOP_R4_FINDINGS): 2/20, regression clean, and the two
named closures left standing -- 99caaf76's ink is a TREE (max 4-connected
degree 4: a junction with arms -- the chainpath grammar refuses it by name)
and f341894c's change is CONDITIONAL 6/1 domino swaps (some adjacent 6/1 pairs
exchange colors, identically-shaped pairs in the same grid do not -- no map,
slide, or order rule carries the condition).  r5 is those two closures made
mechanical: relational acts over branching ink, and pairwise acts under a
declared predicate.

THE r5 MACHINERY (r2 -> r3 -> r4 first, imported and untouched):

  0. the prior paths run FIRST, re-scored live this run: r4.run_task_r4
     executes unchanged inside every task (it internally re-runs r2 and r3;
     aabf363d must ride the identical r2 path, 5792cb4d the identical r4
     chainpath path -- the no-regression constraint, re-proven live).  r5's
     new layers fire ONLY where r4 produced no projection.
  1. the TREE LAYER (cell grain, relational -- r4's named closure #1):
     each grid's ink (non-dominant cells) forms 4-connected MIXED-COLOR
     components (r2's objects are same-color blobs and shatter a tree); a
     TREE is a component with a JUNCTION -- the unique cell of maximum
     degree when that degree is >= 3 (measured on 99caaf76: exactly one
     degree-4 junction per tree, four arms).  Arms are the straight runs
     out of the junction, U/L/R/D, each a color sequence read outward.
     Rules, pre-registered:
       TA traversal-mirror: the tree's cells ordered junction-first then
          arms U,L,R,D outward (a DFS); the k-th cell takes the
          (n+1-k)-th's color.  Two declared variants: FULL (all cells)
          and RING (the distance-1 cells only).
       TB traversal-reversal: the k-th cell takes the ((k+r) mod n)-th's
          color, r in {+1,-1,+2,-2,+3,-3} (FULL order).
       TC degree-keyed recolor: color as a function of node degree -- the
          declared permutations over the degree classes {1, 2, 4}; every
          cell of degree d takes the color of the first cell (deterministic
          order) of degree perm[d] in its own tree.
       TD opposite-arm symmetric recolor (the measured correspondence):
          at the junction, each distance-1 cell swaps colors with the
          distance-1 cell in the OPPOSITE direction (U<->D, L<->R); deeper
          cells and the junction keep their colors.  (Subtree symmetry:
          branches map to their opposite branches, one cell deep.)
       TE slide: every tree slides along its SHORT side -- the direction
          opposite its unique long arm -- by exactly the distance from its
          short-arm tip to the grid edge in that direction (the tip lands
          ON the edge).  Non-tree ink (isolated cells, dominoes) rides the
          delta of its nearest tree (Manhattan distance to the junction;
          ties -> the smaller (r,c) junction).  Declared alone, and
          COMBINED with TD: r4 measured this task as "recolors bind, moves
          have no consistent destination" -- the tree frame supplies both
          halves, so the compound TD+TE is declared before the run as ONE
          rule ("slide to the edge, swap the ring"), not a search product.
     ONE rule for every tree, every episode; M13 exact on the whole grid.
  2. the PAIRWISE LAYER (cell grain, conditional -- r4's named closure #2):
     every adjacent (4-conn) cell pair with c1 != c2 is a candidate pair;
     the act SWAP exchanges the two colors in place.  The bindable content
     is the CONDITION -- which pairs swap.  Declared predicate classes:
       PA color-pair-keyed: a measured swap-set of unordered color pairs
          (every candidate pair whose colors are in the set swaps).
       PB adjacency-keyed: declared but degenerate (every candidate pair
          touches by construction -- it collapses to "all pairs swap";
          kept as the declared control).
       PC orientation-keyed: a predicate over (orientation H/V, first-cell
          color) -- swap only in measured classes.
       PD position-class-keyed: ONE row or column band [a, b] shared by
          every episode -- swap only inside the band.
     The predicate decides EVERY candidate pair (swappers and stayers
     alike -- a class that mixes swap and stay refuses by M13).
     ONE predicate everywhere, every episode; M13 exact; >= 1 changed cell.

BINDING LAW (M13, force unchanged): a rule binds only if applying it to
every train INPUT reproduces every train OUTPUT EXACTLY (direct
re-verification, no memo) AND it changes at least one cell somewhere (the
no-op control may not win).  Scoring: the test INPUT is read for tree/pair
discovery and the projection only; the external scorer (arc_solve.score)
runs last and is the only place truth appears; projections are SIMULATED;
abstentions stay abstentions unless a rule GENUINELY binds.

HONEST EXPECTATIONS, stated before the run: the tree layer's compound TD+TE
is measured well-formed on all three of 99caaf76's train pairs (the arm
table was read from train inputs/outputs only) -- maybe +1 there; the
pairwise layer is expected to bind NOTHING on f341894c (the pre-run
condition table shows no separating predicate in PA-PD: 7 of its 18
dominoes swap and every declared class mixes swap and stay) -- the honest
FAIL names what r6 must carry.  +0 overall is a fine outcome.

REGRESSION: none by construction -- the new layers fire only where r4
abstained; arc_worldloop.py, arc_worldloop_r2.py, arc_worldloop_r3.py,
arc_worldloop_r4.py are imported, never edited.

Run:  python arc_worldloop_r5.py
"""
import time
from collections import deque

import arc_loader
import arc_worldloop
import arc_worldloop_r2 as r2
import arc_worldloop_r4 as r4
from arc_worldloop import agi2_cohort, arc1_cohort, score_two
from arc_loader import grid_dims

_ORTH = ((-1, 0), (1, 0), (0, -1), (0, 1))     # U, D, L, R
_DIRNAME = {(-1, 0): "U", (1, 0): "D", (0, -1): "L", (0, 1): "R"}
_DIRORD = {-1: "U", 1: "D", -2: "L", 2: "R"}   # declared arm order U,L,R,D
_DIRSEQ = ((-1, 0), (0, -1), (0, 1), (1, 0))   # U, L, R, D
_OPP = {(-1, 0): (1, 0), (1, 0): (-1, 0), (0, -1): (0, 1), (0, 1): (0, -1)}


# ---------------------------------------------------------------------------
# the tree layer: discovery (mixed-color 4-connected ink components)
# ---------------------------------------------------------------------------
def _ink(g):
    bg = r2._dominant(g)
    return {(r, c) for r in range(len(g)) for c in range(len(g[0]))
            if g[r][c] != bg}


def _mixed_comps(g):
    """All 4-connected MIXED-COLOR ink components (deterministic order)."""
    ink = _ink(g)
    comps, seen = [], set()
    for s in sorted(ink):
        if s in seen:
            continue
        comp, q = set(), deque([s])
        seen.add(s)
        while q:
            x = q.popleft()
            comp.add(x)
            for dr, dc in _ORTH:
                y = (x[0] + dr, x[1] + dc)
                if y in ink and y not in seen:
                    seen.add(y)
                    q.append(y)
        comps.append(comp)
    return comps


def _degrees(comp):
    return {x: sum(1 for dr, dc in _ORTH if (x[0] + dr, x[1] + dc) in comp)
            for x in comp}


def _tree_of(comp):
    """-> (junction, arms, dist1) | None.  Junction = the unique max-degree
    cell when that degree is >= 3 (ambiguity refuses the component)."""
    deg = _degrees(comp)
    mx = max(deg.values())
    if mx < 3:
        return None
    junc = [x for x in comp if deg[x] == mx]
    if len(junc) != 1:
        return None
    j0 = junc[0]
    arms, dist1 = {}, {}
    for d in _ORTH:
        arm, x = [], (j0[0] + d[0], j0[1] + d[1])
        while x in comp:
            arm.append(x)
            x = (x[0] + d[0], x[1] + d[1])
        if arm:
            arms[d] = arm
            dist1[d] = arm[0]
    return j0, arms, dist1


def grid_trees(g):
    """-> (trees|None, others, why|None): trees = [(junction, arms, dist1)],
    others = every ink cell outside the trees.  A branching component
    without a UNIQUE max-degree junction refuses the grid, by name."""
    trees, others = [], set()
    for comp in _mixed_comps(g):
        t = _tree_of(comp)
        if t is None:
            if max(_degrees(comp).values()) >= 3:
                return None, None, ("branching ink without a unique "
                                    "max-degree junction")
            others |= comp
        else:
            trees.append(t)
            others |= comp - {t[0]} - {x for arm in t[1].values()
                                       for x in arm}
    if not trees:
        return None, None, "no branching ink (no junction of degree >= 3)"
    return trees, others, None


# ---------------------------------------------------------------------------
# the tree rules (TA-TD maps in place, TE the slide, TD+TE the compound)
# ---------------------------------------------------------------------------
def apply_tree_map(g, trees, rule):
    """TA/TB/TC/TD: recolor the tree's own cells in place; nothing moves."""
    out = [row[:] for row in g]
    kind = rule["kind"]
    for j0, arms, dist1 in trees:
        if kind == "TD":                       # opposite-arm ring swap
            for d in dist1:
                o = _OPP[d]
                if o in dist1 and list(_DIRNAME).index(d) < \
                        list(_DIRNAME).index(o):
                    r1, c1 = dist1[d]
                    r2_, c2_ = dist1[o]
                    out[r1][c1], out[r2_][c2_] = g[r2_][c2_], g[r1][c1]
            continue
        if kind == "TA" and rule["variant"] == "ring":
            seq = [dist1[d] for d in _DIRSEQ if d in dist1]
        else:
            seq = [j0]
            for d in _DIRSEQ:
                seq.extend(arms.get(d, []))
        if kind in ("TA", "TB"):
            n = len(seq)
            cols = [g[r][c] for r, c in seq]
            for k, (r, c) in enumerate(seq):
                if kind == "TA":               # mirror
                    j = n - 1 - k
                else:                          # TB reversal with rotation
                    j = (k + rule["r"]) % n
                out[r][c] = cols[j]
    if kind == "TC":                           # degree-keyed recolor
        perm = rule["perm"]
        for j0, arms, dist1 in trees:
            comp = {j0}
            for arm in arms.values():
                comp.update(arm)
            deg = _degrees(comp)
            for d in sorted(perm):
                srcs = sorted(x for x in comp if deg[x] == perm[d])
                if not srcs:
                    continue
                sr, sc = srcs[0]
                for (r, c) in sorted(x for x in comp if deg[x] == d):
                    out[r][c] = g[sr][sc]
    return out


def apply_tree_slide(g, trees, others, with_swap):
    """TE (+TD): every tree slides toward its short side until the short
    arm's tip lands on the grid edge; non-tree ink rides its nearest tree's
    delta.  with_swap: the TD ring swap rides along (the declared
    compound)."""
    H, W = len(g), len(g[0])
    out = [[r2._dominant(g)] * W for _ in range(H)]
    delta_of = {}
    for j0, arms, dist1 in trees:
        long_d = max(arms, key=lambda d: len(arms[d]))
        d0 = _OPP[long_d]
        if d0 not in arms:
            shorts = [d for d in arms if len(arms[d]) == 1]
            d0 = shorts[0] if shorts else long_d
        tip = arms[d0][-1]
        k = {(-1, 0): tip[0], (1, 0): (H - 1) - tip[0],
             (0, -1): tip[1], (0, 1): (W - 1) - tip[1]}[d0]
        delta_of[j0] = (d0[0] * k, d0[1] * k)
    for j0, arms, dist1 in trees:
        dr, dc = delta_of[j0]
        comp = {j0}
        for arm in arms.values():
            comp.update(arm)
        for (r, c) in comp:
            col = g[r][c]
            if with_swap and (r, c) in dist1.values():
                d = next(d for d, x in dist1.items() if x == (r, c))
                o = _OPP[d]
                if o in dist1:
                    rr, cc = dist1[o]
                    col = g[rr][cc]
            rr, cc = r + dr, c + dc
            if 0 <= rr < H and 0 <= cc < W:
                out[rr][cc] = col
    for (r, c) in sorted(others):
        j0 = min(delta_of, key=lambda j: (abs(j[0] - r) + abs(j[1] - c), j))
        dr, dc = delta_of[j0]
        rr, cc = r + dr, c + dc
        if 0 <= rr < H and 0 <= cc < W:
            out[rr][cc] = g[r][c]
    return out


def bind_tree_rule(pairs):
    """-> (rule|None, report).  Declared attempt order: the in-place maps
    TA(full), TA(ring), TB, TC, TD; then the slide TE; then the compound
    TD+TE.  M13 exact on every episode + >= 1 changed cell."""
    rep = {"attempts": []}
    for p in pairs:
        if grid_dims(p["input"]) != grid_dims(p["output"]):
            rep["why"] = ("canvas law: an episode's dims change -- the tree "
                          "layer's maps and slides preserve dims, refused")
            return None, rep
    prepared = []
    for i, p in enumerate(pairs):
        trees, others, why = grid_trees(p["input"])
        if trees is None:
            rep["why"] = "pair %d: %s" % (i, why)
            return None, rep
        prepared.append((trees, others))
    cands = [("TA traversal mirror (full)", {"kind": "TA",
                                             "variant": "full"}),
             ("TA traversal mirror (ring)", {"kind": "TA",
                                             "variant": "ring"})]
    cands += [("TB traversal reversal r%+d" % r, {"kind": "TB", "r": r})
              for r in (1, -1, 2, -2, 3, -3)]
    cands += [("TC degree-keyed %s" % p, {"kind": "TC", "perm": p})
              for p in ({1: 2, 2: 1}, {1: 4, 4: 1}, {2: 4, 4: 2},
                        {1: 2, 2: 4, 4: 1}, {1: 4, 4: 2, 2: 1})]
    cands += [("TD opposite-arm ring swap", {"kind": "TD"})]
    for name, rule in cands:
        outs = [apply_tree_map(p["input"], prepared[i][0], rule)
                for i, p in enumerate(pairs)]
        if all(o == p["output"] for o, p in zip(outs, pairs)):
            if all(o == p["input"] for o, p in zip(outs, pairs)):
                rep["attempts"].append({"rule": name, "inert": True})
                continue
            return rule, rep
        rep["attempts"].append(
            {"rule": name, "refused": "not M13-exact on every episode"})
    for with_swap, name in ((False, "TE short-tip-to-edge slide"),
                            (True, "TD+TE compound (slide + ring swap)")):
        outs = [apply_tree_slide(p["input"], prepared[i][0], prepared[i][1],
                                 with_swap) for i, p in enumerate(pairs)]
        if all(o == p["output"] for o, p in zip(outs, pairs)):
            return {"kind": "TE", "with_swap": with_swap}, rep
        rep["attempts"].append(
            {"rule": name, "refused": "not M13-exact on every episode"})
    rep["why"] = "the tree layer bound nothing: " + "; ".join(
        a.get("refused", "") or ("%s fired inert" % a["rule"])
        for a in rep["attempts"])
    return None, rep


def project_tree(rule, test_in):
    trees, others, why = grid_trees(test_in)
    if trees is None:
        return None, "the test grid refuses the tree layer: %s" % why, {}
    if rule["kind"] == "TE":
        pred = apply_tree_slide(test_in, trees, others, rule["with_swap"])
        words = ("every tree slides toward its short side until the short "
                 "arm's tip lands on the grid edge; non-tree ink rides its "
                 "nearest tree") + \
                ("; the opposite-arm ring swaps" if rule["with_swap"] else "")
    else:
        pred = apply_tree_map(test_in, trees, rule)
        words = {"TA": "traversal mirror (%s order)" % rule["variant"],
                 "TB": "traversal reversal r%+d" % rule["r"],
                 "TC": "degree-keyed recolor %s" % rule["perm"],
                 "TD": "opposite-arm ring swap"}[rule["kind"]]
    if pred == test_in:
        return None, ("the bound rule fires INERT on the test grid (changes "
                      "no cell) -- it cannot ground it"), {}
    return pred, "%d tree(s): %s" % (len(trees), words), {}


# ---------------------------------------------------------------------------
# the pairwise layer: conditional SWAP between adjacent cells
# ---------------------------------------------------------------------------
def _adj_pairs(g):
    """All adjacent (4-conn) cell pairs with c1 != c2, each once, fixed
    order (right, then down)."""
    out = []
    H, W = len(g), len(g[0])
    for r in range(H):
        for c in range(W):
            for d in ((0, 1), (1, 0)):
                rr, cc = r + d[0], c + d[1]
                if rr < H and cc < W and g[r][c] != g[rr][cc]:
                    out.append(((r, c), (rr, cc)))
    return out


def _swap_decisions(gi, go):
    """{pair: True iff the output exchanged the pair's two colors} over all
    candidate pairs of one episode."""
    dec = {}
    for (a, b) in _adj_pairs(gi):
        ca, cb = gi[a[0]][a[1]], gi[b[0]][b[1]]
        da, db = go[a[0]][a[1]], go[b[0]][b[1]]
        dec[(a, b)] = (da, db) == (cb, ca)
    return dec


def _pair_class(pair, gi, cls):
    """The declared predicate classes -> a hashable key for one pair."""
    (r1, c1), (r2, c2) = pair
    if cls in ("PA", "PB"):
        return frozenset((gi[r1][c1], gi[r2][c2]))
    first = min(pair)
    return ("H" if r1 == r2 else "V", gi[first[0]][first[1]])   # PC


def _pred_fire(pair, gi, rule):
    """Does the declared predicate fire for this candidate pair?"""
    cls = rule["cls"]
    if cls in ("PA", "PB", "PC"):
        return _pair_class(pair, gi, cls) in rule["selset"]
    axis, a, b = rule["axis"], rule["band"][0], rule["band"][1]
    v = pair[0][0] if axis == "row" else pair[0][1]
    return a <= v <= b


def _apply_swap(gi, rule):
    out = [row[:] for row in gi]
    for (a, b) in _adj_pairs(gi):
        if _pred_fire((a, b), gi, rule):
            out[a[0]][a[1]], out[b[0]][b[1]] = gi[b[0]][b[1]], gi[a[0]][a[1]]
    return out


def bind_pair_rule(pairs):
    """-> (rule|None, report).  Declared attempt order PA -> PB -> PC -> PD.
    The predicate decides EVERY candidate pair; one predicate, params
    shared by every episode; M13 exact; >= 1 changed cell."""
    rep = {"attempts": []}
    for p in pairs:
        if grid_dims(p["input"]) != grid_dims(p["output"]):
            rep["why"] = ("canvas law: an episode's dims change -- swaps "
                          "preserve dims, the pairwise layer refuses")
            return None, rep
    decs = [_swap_decisions(p["input"], p["output"]) for p in pairs]
    nswap = sum(sum(d.values()) for d in decs)
    if nswap == 0:
        rep["why"] = "no episode swaps any adjacent pair -- nothing to bind"
        return None, rep
    rep["attempts"].append({"measured": "%d swap(s) across %d episode(s)"
                            % (nswap, len(pairs))})
    # PA: the swap-set of unordered color pairs
    sel = frozenset(k for i, p in enumerate(pairs) for pair, did
                    in decs[i].items() if did
                    for k in [_pair_class(pair, p["input"], "PA")])
    for cls, selset, name in (
            ("PA", sel, "PA color-pair swap-set"),
            ("PB", None, "PB all pairs (control)")):
        if selset is None:
            selset = frozenset(k for i, p in enumerate(pairs) for pair
                               in decs[i]
                               for k in [_pair_class(pair, p["input"], cls)])
        rule = {"cls": cls, "selset": selset}
        outs = [_apply_swap(p["input"], rule) for p in pairs]
        if all(o == p["output"] for o, p in zip(outs, pairs)):
            if all(o == p["input"] for o, p in zip(outs, pairs)):
                rep["attempts"].append({"cls": cls, "inert": True})
                continue
            return rule, rep
        rep["attempts"].append(
            {"cls": cls, "refused": "not M13-exact (a swap-set class mixes "
                                    "swap and stay across the grids)"})
    # PC: (orientation, first-color) classes
    sel = frozenset(k for i, p in enumerate(pairs) for pair, did
                    in decs[i].items() if did
                    for k in [_pair_class(pair, p["input"], "PC")])
    rule = {"cls": "PC", "selset": sel}
    outs = [_apply_swap(p["input"], rule) for p in pairs]
    if all(o == p["output"] for o, p in zip(outs, pairs)):
        return rule, rep
    rep["attempts"].append(
        {"cls": "PC", "sel": sorted(sel),
         "refused": "not M13-exact (an orientation/first-color class mixes "
                    "swap and stay)"})
    # PD: ONE row or column band [a, b], shared by every episode
    maxd = max(max(len(p["input"]), len(p["input"][0])) for p in pairs)
    found = None
    for axis in ("row", "col"):
        for a in range(maxd):
            for b in range(a, maxd):
                rule = {"cls": "PD", "axis": axis, "band": (a, b)}
                outs = [_apply_swap(p["input"], rule) for p in pairs]
                if all(o == p["output"] for o, p in zip(outs, pairs)):
                    found = rule
                    break
            if found:
                break
        if found:
            break
    if found:
        if all(_apply_swap(p["input"], found) == p["input"] for p in pairs):
            rep["attempts"].append({"cls": "PD", "inert": True})
        else:
            return found, rep
    else:
        rep["attempts"].append(
            {"cls": "PD", "refused": "no single row/col band separates "
                                     "swap from stay across every episode"})
    rep["why"] = "the pairwise layer bound nothing: " + "; ".join(
        a.get("refused", "") or ("%s fired inert" % a.get("cls"))
        for a in rep["attempts"] if a.get("refused") or a.get("inert"))
    return None, rep


def project_pair(rule, test_in):
    if not _adj_pairs(test_in):
        return None, "the test grid has no adjacent mixed-color pair", {}
    pred = _apply_swap(test_in, rule)
    if pred == test_in:
        return None, ("the bound predicate fires INERT on the test grid "
                      "-- no pair meets the condition, it cannot ground "
                      "it"), {}
    words = {"PA": "every adjacent pair whose unordered color pair is in "
                   "the measured swap-set",
             "PB": "every adjacent mixed-color pair",
             "PC": "every adjacent pair whose (orientation, first color) "
                   "is in the measured classes",
             "PD": "every adjacent pair inside the %s band %s" % (
                 rule["axis"], rule["band"])}[rule["cls"]]
    return pred, "swap under condition: %s" % words, {}


# ---------------------------------------------------------------------------
# one task through the r5 loop (prior paths first, untouched)
# ---------------------------------------------------------------------------
def run_task_r5(tid, loader):
    r4r = r4.run_task_r4(tid, loader)     # r2 and r3 re-run inside, live
    r4_own = r4r["headline"]
    res = dict(r4r)
    res["r4_own"] = r4_own
    res["tree"] = None
    res["pair"] = None
    if r4r["projections"]:
        res["why"] = "r4 bound a projection -- r5 adds nothing " \
                     "(no-regression law)"
        return res
    task = loader(tid)
    test_in = task["test"][0]["input"]
    projections = []
    rule, trep = bind_tree_rule(pairs=task["train"])
    res["tree"] = {"rule": rule, "rep": trep}
    if rule:
        pred, note, _a = project_tree(rule, test_in)
        if pred is None:
            res["tree"]["refused_test"] = note
        else:
            projections.append((pred, note, "SIMULATED"))
    rule2, prep2 = bind_pair_rule(task["train"])
    res["pair"] = {"rule": rule2, "rep": prep2}
    if rule2:
        pred, note, _a = project_pair(rule2, test_in)
        if pred is not None:
            k = tuple(tuple(r) for r in pred)
            if not projections or k != tuple(tuple(r)
                                             for r in projections[0][0]):
                projections.append((pred, note, "SIMULATED"))
    if not projections:
        res.update({"headline": "abstained", "slots": [], "projections": [],
                    "why": trep.get("why") or prep2.get("why")
                    or "r5's new layers bound nothing"})
        return res
    headline, slots = score_two(task, projections)
    res.update({"headline": headline, "slots": slots,
                "projections": projections})
    return res


# ---------------------------------------------------------------------------
# the run -- the SAME 20 tasks, r2/r3/r4 re-measured live
# ---------------------------------------------------------------------------
def _tree_line(res):
    t = res.get("tree")
    if not t:
        return "tree layer: not attempted"
    if t.get("rule"):
        r = t["rule"]
        k = r["kind"]
        if k == "TA":
            w = "traversal mirror (%s order)" % r["variant"]
        elif k == "TB":
            w = "traversal reversal r%+d" % r["r"]
        elif k == "TC":
            w = "degree-keyed recolor %s" % r["perm"]
        elif k == "TD":
            w = "opposite-arm ring swap"
        else:
            w = "short-tip-to-edge slide%s" % (
                " + opposite-ring swap" if r["with_swap"] else "")
        return "tree layer: BOUND -- %s" % w
    att = [a for a in t["rep"].get("attempts", [])
           if a.get("refused") or a.get("inert")]
    det = "; ".join(a.get("refused") or "%s inert" % a["rule"] for a in att)
    return "tree layer: no rule (%s)" % (det or t["rep"].get("why", ""))


def _pair_line(res):
    p = res.get("pair")
    if not p:
        return "pairwise layer: not attempted"
    if p.get("rule"):
        r = p["rule"]
        return "pairwise layer: BOUND -- %s" % r["cls"]
    att = [a for a in p["rep"].get("attempts", [])
           if a.get("refused") or a.get("inert")]
    det = "; ".join(a.get("refused") or "%s inert" % a["cls"] for a in att)
    return "pairwise layer: no rule (%s)" % (det or p["rep"].get("why", ""))


def run_cohort_r5(title, ids, loader):
    print()
    print("-" * 74)
    print("%s  (r2/r3/r4 re-measured live this run)" % title)
    print("-" * 74)
    results = []
    for tid in ids:
        r = run_task_r5(tid, loader)
        results.append(r)
        print()
        print("task %s   (%d train pairs; r2 %s | r3 %s | r4 %s | r5 %s)" % (
            tid, r["n_pairs"], r["r2"]["headline"], r["r3"]["headline"],
            r["r4_own"], r["headline"]))
        if r["projections"] and r.get("why", "").startswith("r4 bound"):
            print("  prior path: BOUND -- r5's layers not attempted "
                  "(no-regression law)")
        else:
            print("  %s" % _tree_line(r))
            print("  %s" % _pair_line(r))
            if r["tree"] and r["tree"].get("refused_test"):
                print("  tree test gate: %s" % r["tree"]["refused_test"])
            if r["pair"] and r["pair"].get("refused_test"):
                print("  pair test gate: %s" % r["pair"]["refused_test"])
        for i, (g, note, label) in enumerate(r["projections"], 1):
            print("  projection %d [%s]: %s" % (
                i, label, "grid %dx%s projected" % (len(g), len(g[0]))
                if g else note))
        if not r["projections"]:
            print("  projections: none -- honest abstain")
        for i, (v, why, _p) in enumerate(r["slots"], 1):
            print("  slot %d VERDICT: %s -- %s" % (i, v.upper(), why))
        print("  HEADLINE: %s   (%.1fs)" % (r["headline"].upper(), r["secs"]))
    solved = sum(1 for r in results if r["headline"] == "solved")
    print()
    print("COHORT SCORE: %d/%d solved" % (solved, len(results)))
    return results


def main():
    t0 = time.time()
    print("=" * 74)
    print("MORTAR / ARC -- THE WORLD-LOOP r5: RELATIONAL AND CONDITIONAL")
    print("ACTS (the two r4 closures: branching-ink trees + conditional")
    print("pairwise swaps)")
    print("=" * 74)
    print("pre-registered grammar (ARC_WORLDLOOP_R5_FINDINGS.md, before the")
    print("run):")
    print("  tree layer (mixed-color 4-conn ink; junction = the unique")
    print("    max-degree cell, degree >= 3; arms U/L/R/D out of it):")
    print("    TA: traversal mirror, junction-first DFS order (FULL | RING)")
    print("    TB: traversal reversal r in +/-1,+2,+3 (FULL order)")
    print("    TC: degree-keyed recolor (declared degree permutations)")
    print("    TD: opposite-arm ring swap (distance-1 cells, U<->D, L<->R)")
    print("    TE: short-tip-to-edge slide; non-tree ink rides its nearest")
    print("        tree; declared alone AND combined with TD (one rule)")
    print("  pairwise layer (adjacent mixed-color cell pairs, act = SWAP):")
    print("    PA color-pair swap-set | PB all pairs (control) | PC")
    print("    (orientation, first color) classes | PD one row/col band")
    print("  law: ONE rule, every tree/pair, every episode; M13 exact;")
    print("       >=1 changed cell; prior paths (r2/r3/r4) untouched and")
    print("       re-scored live; new layers fire only where r4 abstained")
    print()
    print("honesty: rules from TRAIN pairs only; the test INPUT is read for")
    print("tree/pair discovery and the projection only; the external scorer")
    print("runs last; projections SIMULATED; abstentions stay abstentions")
    a_ids = arc1_cohort()
    b_ids = agi2_cohort()
    print()
    print("cohorts [MEASURED, deterministic -- identical to r1-r4]:")
    print("  ARC-1 seed-44 (wave-2 fresh sample): %s" % a_ids)
    print("  AGI-2 seed-45 (probe-2 cohort B)   : %s" % b_ids)

    a = run_cohort_r5("ARC-1 seed-44 (wave-2 fresh sample)", a_ids,
                      arc_loader.load_task)
    b = run_cohort_r5("AGI-2 seed-45 (probe-2 cohort B)", b_ids,
                      arc_worldloop.agi2_probes.load_agi2_task)

    print()
    print("=" * 74)
    print("r5 vs r2/r3/r4 -- the closure delta (and the regression proof)")
    print("=" * 74)
    allr = a + b
    r2_solved = [r["tid"] for r in allr if r["r2"]["headline"] == "solved"]
    r3_solved = [r["tid"] for r in allr if r["r3"]["headline"] == "solved"]
    r4_solved = [r["tid"] for r in allr if r["r4_own"] == "solved"]
    r5_solved = [r["tid"] for r in allr if r["headline"] == "solved"]
    reg = sorted(t for t in set(r2_solved + r3_solved + r4_solved)
                 if t not in r5_solved)
    improved = [t for t in r5_solved if t not in r4_solved]
    tree_bound = [r["tid"] for r in allr if r["tree"] and r["tree"]["rule"]]
    pair_bound = [r["tid"] for r in allr if r["pair"] and r["pair"]["rule"]]
    print("  r2 (live): %d/20 %s  [recorded 1/20]" % (len(r2_solved),
                                                      r2_solved))
    print("  r3 (live): %d/20 %s  [recorded 1/20]" % (len(r3_solved),
                                                      r3_solved))
    print("  r4 (live): %d/20 %s  [recorded 2/20]" % (len(r4_solved),
                                                      r4_solved))
    print("  r5       : %d/20 %s" % (len(r5_solved), r5_solved))
    print("  REGRESSION vs r2/r3/r4: %s" % ("CLEAN (none)" if not reg
                                            else reg))
    print("  improvements: %s" % (improved or "none"))
    print("  tree-layer binds: %s" % (tree_bound or "none"))
    print("  pairwise-layer binds: %s" % (pair_bound or "none"))
    for tid in ("99caaf76", "f341894c", "5792cb4d", "aabf363d"):
        r = next(x for x in allr if x["tid"] == tid)
        print("    %s: r2 %s -> r3 %s -> r4 %s -> r5 %s" % (
            tid, r["r2"]["headline"].upper(), r["r3"]["headline"].upper(),
            r["r4_own"].upper(), r["headline"].upper()))
        print("      %s" % _tree_line(r))
        print("      %s" % _pair_line(r))
    print()
    print("[law] the r2/r3/r4 paths were imported, never edited, and")
    print("      re-scored live this run (their recorded verdicts are")
    print("      reproduced above); r5's layers fired only where r4")
    print("      abstained; every new rule faced the same M13")
    print("      exact-reproduction law and the same external scorer, run")
    print("      last; the test INPUT was read for tree/pair discovery and")
    print("      the projection only; projections SIMULATED.  0 LLM calls.")
    print("      %.1fs wall." % (time.time() - t0))
    return a, b


if __name__ == "__main__":
    main()
