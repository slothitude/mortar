"""MORTAR / ARC lane -- GENERATIVE DRAWING OPERATORS (STEP 5).

The first honest attempt (arc_solve.py, seed 42, 0/3) named its own gap: the
rule vocabulary only had recolor / dihedral / crop, and the ~93.5% structural
class needs GENERATIVE DRAWING -- ink must be ADDED, not just transformed.
This module is that layer: each operator is a function
    ground(grid, params) -> new grid or None (inapplicable)
plus a bounded symbolic parameter space the discovery searches.

Operator semantics are engine-owned (hand-declared, the way arc_loader owns
the 8 dihedral symmetries). NO fact about which task needs which operator is
stored anywhere -- discovery proposes, the M13 recurrence law disposes:

    a rule survives ONLY if ground(input_i, params) == output_i for EVERY
    train pair of the task (all pairs, ONE parameter set).  Anything less is
    not a rule.  No rule = honest abstention (NO RULE), never a guess.

The prediction is the SAME ground() applied to the test input -- the engine
never sees the expected test output; scoring is external (arc_solve.score).
Painting never overwrites foreign ink (a cell is painted only if it is empty
or already the requested color), so operators compose without clobbering.

Vocabulary (declaration order = preference when several rules fit):
  draw_line         extend marker(s) to full row/column stripes, optionally
                    tiled forward with period = 2x the marker spacing
  connect           L-path from each marker toward a corner (horizontal arm
                    first), each arm stopping at foreign ink
  extend            grow multi-cell straight lines to the grid edge from the
                    endpoint farthest from the shape centroid (ties -> both)
  symmetrize        complete the ink to full d4 symmetry about the ink's own
                    bounding-box centre (stamp of the 8 dihedral transforms)
  spiral            one continuous inward spiral path on an empty canvas
  component_recolor recolor every component of size >= min_size to a target
  surround          draw a rectangle border around the ink bbox (+margin)
  fill_rect         fill the ink bbox (+margin)
  stamp             paste one dihedral transform of the ink about its centre
  count_place       paste n-1 extra copies of the ink at a fixed offset

STEP 6 (ARC wave 2) adds three operator classes named by the wave-1
abstentions:
  bounce_wave       periodic tiling: the canvas is filled with one color,
                    threaded by a beam in the single marker's color whose
                    column triangle-wave bounces off the side walls (period,
                    phase and direction are the symbolic params; the marker
                    grounds the phase)
  staircase_weave   periodic tiling: each marker emits dashed 45-degree
                    stripes (offset-parity family) inside its own half-band
                    territory, threads crossing leave a hole
  region_symmetry   complete the grid to a d4 symmetry about the GRID itself
                    (not the ink bbox): cells holding a noise color are
                    replaced by their symmetry partner's value (orbit
                    fallback); axis cells are left empty -- symmetry
                    completes only what symmetry constrains
  count_report      count-and-report: count per-color components of a size
                    class in the INPUT, render the ranked colors (count
                    descending, dominant optionally skipped) as a vertical
                    bar column -- the output is computed counts drawn as
                    marks, so its dims differ from the input's

Every operator carries a precondition guard (e.g. spiral needs an empty
canvas, draw_line tiling needs exactly two single-cell markers); a guard
failure means the operator is INAPPLICABLE for the pair -- reported, never
silently skipped.
"""
from arc_loader import grid_dims

# ---------------------------------------------------------------------------
# paint helpers (no mutation; cells painted only onto empty/same-color cells)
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


def _markers(g):
    """Single-cell components -- the things a marker-drawing operator extends."""
    comps = _components(g, conn8=False)
    return [c for c in comps if c["size"] == 1]


def _components(g, conn8):
    """Connected same-color components (4- or 8-connected), deterministic
    row-major discovery order. Same shape as arc_loader.components."""
    h, w = grid_dims(g)
    neigh = ((1, 0), (-1, 0), (0, 1), (0, -1)) + \
        (((1, 1), (1, -1), (-1, 1), (-1, -1)) if conn8 else ())
    seen = [[False] * w for _ in range(h)]
    out = []
    for r in range(h):
        for c in range(w):
            if seen[r][c] or g[r][c] == 0:
                seen[r][c] = True
                continue
            col, stack, cells = g[r][c], [(r, c)], []
            seen[r][c] = True
            while stack:
                cr, cc = stack.pop()
                cells.append((cr, cc))
                for dr, dc in neigh:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < h and 0 <= nc < w and not seen[nr][nc] \
                            and g[nr][nc] == col:
                        seen[nr][nc] = True
                        stack.append((nr, nc))
            cells.sort()
            rs = [x for x, _ in cells]
            cs = [y for _, y in cells]
            out.append({"color": col, "cells": cells, "size": len(cells),
                        "r0": min(rs), "c0": min(cs),
                        "h": max(rs) - min(rs) + 1, "w": max(cs) - min(cs) + 1})
    out.sort(key=lambda d: (d["r0"], d["c0"]))
    return out


def _centroid2(g):
    """(sum_r, sum_c, n) of the nonzero cells -- integral form of the mean,
    so n^2 * squared distance stays exact. None if the grid is empty."""
    pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v]
    if not pts:
        return None
    n = len(pts)
    return (sum(r for r, _ in pts), sum(c for _, c in pts), n)


def _dist2(cen, r, c):
    """n^2 x squared distance from the mean centroid -- exact integers."""
    sr, sc, n = cen
    return (n * r - sr) ** 2 + (n * c - sc) ** 2


# ---------------------------------------------------------------------------
# 1. draw_line -- markers extended to full stripes (optionally tiled)
# ---------------------------------------------------------------------------
DRAW_LINE_PARAMS = [
    {"axis_rule": "row", "extent": "both", "repeat": "none"},
    {"axis_rule": "col", "extent": "both", "repeat": "none"},
    {"axis_rule": "row", "extent": "forward", "repeat": "none"},
    {"axis_rule": "col", "extent": "forward", "repeat": "none"},
    {"axis_rule": "edge_span", "extent": "forward", "repeat": "2x_spacing"},
    {"axis_rule": "edge_span", "extent": "both", "repeat": "2x_spacing"},
]


def _stripe_axis(mks, h, w, rule):
    """'v' = vertical stripes (full columns), 'h' = horizontal (full rows).
    edge_span: markers spanning the top+bottom edges (or sharing a row) run
    the stripes vertically; spanning left+right edges (or sharing a column)
    run them horizontally. None = the pair does not resolve (inapplicable)."""
    if rule == "row":
        return "h"
    if rule == "col":
        return "v"
    (ra, ca), (rb, cb) = mks[0]["cells"][0], mks[1]["cells"][0]
    if rule == "edge_span":
        if ra == rb or {ra, rb} == {0, h - 1}:
            return "v"
        if ca == cb or {ca, cb} == {0, w - 1}:
            return "h"
    return None


def ground_draw_line(g, params):
    mks = _markers(g)
    if params["repeat"] == "2x_spacing":
        if len(mks) != 2:
            return None  # the period is defined by exactly two markers
    elif len(mks) < 1:
        return None
    h, w = grid_dims(g)
    axis = _stripe_axis(mks, h, w, params["axis_rule"])
    if axis is None:
        return None
    bound = w if axis == "v" else h
    anchors = []  # (position along the repeat axis, color)
    for m in mks:
        (r, c) = m["cells"][0]
        anchors.append((c if axis == "v" else r, m["color"]))
    period = 0
    if params["repeat"] == "2x_spacing":
        period = 2 * abs(anchors[0][0] - anchors[1][0])
        if period == 0:
            return None
    out = _blank(g)
    cells = []
    for pos, col in anchors:
        ks = [0]
        if period:
            fwd = list(range(0, (bound - 1 - pos) // period + 1))
            ks = fwd if params["extent"] == "forward" else \
                [-k for k in range(1, pos // period + 1)] + fwd
        for k in ks:
            p = pos + k * period
            if not (0 <= p < bound):
                continue
            if axis == "v":
                cells.extend((rr, p, col) for rr in range(h))
            else:
                cells.extend((p, cc, col) for cc in range(w))
    if not _paint(out, cells):
        return None
    return out


# ---------------------------------------------------------------------------
# 2. connect -- L-path from each marker toward a corner, stopping at foreign ink
# ---------------------------------------------------------------------------
CONNECT_PARAMS = [
    {"corner": "br", "order": "h_then_v"},
    {"corner": "bl", "order": "h_then_v"},
    {"corner": "tr", "order": "h_then_v"},
    {"corner": "tl", "order": "h_then_v"},
    {"corner": "br", "order": "v_then_h"},
    {"corner": "bl", "order": "v_then_h"},
    {"corner": "tr", "order": "v_then_h"},
    {"corner": "tl", "order": "v_then_h"},
]


def ground_connect(g, params):
    mks = _markers(g)
    if not mks:
        return None
    h, w = grid_dims(g)
    corner = params["corner"]
    ccol = w - 1 if corner[1] == "r" else 0
    crow = h - 1 if corner[0] == "b" else 0
    out = _blank(g)

    def segment(r0, c0, r1, c1, col):
        """Walk straight from (r0,c0) toward (r1,c1); paint until foreign ink."""
        dr = (r1 > r0) - (r1 < r0)
        dc = (c1 > c0) - (c1 < c0)
        r, c = r0, c0
        while True:
            if not _paint(out, [(r, c, col)]):
                return
            if (r, c) == (r1, c1):
                return
            r, c = r + dr, c + dc

    h_arms, v_arms = [], []
    for m in mks:
        (r, c), col = m["cells"][0], m["color"]
        h_arms.append((r, c, r, ccol, col))
        v_arms.append((r, ccol, crow, ccol, col))
    # arms are phased, not interleaved: every horizontal arm is drawn before
    # any vertical arm (or vice versa) so crossings resolve consistently
    arms = (h_arms + v_arms) if params["order"] == "h_then_v" \
        else (v_arms + h_arms)
    for (r0, c0, r1, c1, col) in arms:
        segment(r0, c0, r1, c1, col)
    return out


# ---------------------------------------------------------------------------
# 3. extend -- grow multi-cell straight lines to the grid edge
# ---------------------------------------------------------------------------
EXTEND_PARAMS = [
    {"line_class": "diagonal", "min_len": 2, "endpoint_rule": "farthest"},
    {"line_class": "diagonal", "min_len": 2, "endpoint_rule": "both"},
    {"line_class": "orthogonal", "min_len": 2, "endpoint_rule": "farthest"},
    {"line_class": "any", "min_len": 2, "endpoint_rule": "farthest"},
    {"line_class": "diagonal", "min_len": 3, "endpoint_rule": "farthest"},
    {"line_class": "diagonal", "min_len": 3, "endpoint_rule": "both"},
]

_EXT_DIRS = [(1, 1), (1, -1), (1, 0), (0, 1)]  # \, /, vertical, horizontal


def _runs(cells, dr, dc):
    """Split sorted cells into consecutive runs stepping (dr, dc)."""
    runs, cur = [], []
    for cell in cells:
        if cur and (cell[0] - cur[-1][0], cell[1] - cur[-1][1]) != (dr, dc):
            runs.append(cur)
            cur = []
        cur.append(cell)
    if cur:
        runs.append(cur)
    return runs


def ground_extend(g, params):
    cen = _centroid2(g)
    if cen is None:
        return None
    cls = params["line_class"]
    dirs = [(dr, dc) for (dr, dc) in _EXT_DIRS
            if cls == "any" or (cls == "diagonal") == (dr != 0 and dc != 0)]
    h, w = grid_dims(g)
    by_color = {}
    for r, row in enumerate(g):
        for c, v in enumerate(row):
            if v:
                by_color.setdefault(v, []).append((r, c))
    out = _blank(g)
    drew = False
    for col in sorted(by_color):
        cells = sorted(by_color[col])
        for (dr, dc) in dirs:
            if dc == 0:
                keyed = {}
                for (r, c) in cells:
                    keyed.setdefault(c, []).append((r, c))
            elif dr == 0:
                keyed = {}
                for (r, c) in cells:
                    keyed.setdefault(r, []).append((r, c))
            elif dc == 1:
                keyed = {}
                for (r, c) in cells:
                    keyed.setdefault(r - c, []).append((r, c))
            else:
                keyed = {}
                for (r, c) in cells:
                    keyed.setdefault(r + c, []).append((r, c))
            for key in sorted(keyed):
                for run in _runs(sorted(keyed[key]), dr, dc):
                    if len(run) < params["min_len"]:
                        continue
                    ends = [(run[0], (-dr, -dc)), (run[-1], (dr, dc))]
                    if params["endpoint_rule"] == "farthest":
                        d0, d1 = _dist2(cen, *run[0]), _dist2(cen, *run[-1])
                        ends = ends if d0 == d1 else \
                            [max(ends, key=lambda e: _dist2(cen, e[0][0],
                                                            e[0][1]))]
                    for ((er, ec), (sdr, sdc)) in ends:
                        r, c = er + sdr, ec + sdc
                        while 0 <= r < h and 0 <= c < w:
                            if not _paint(out, [(r, c, col)]):
                                break
                            drew = True
                            r, c = r + sdr, c + sdc
    return out if drew else None


# ---------------------------------------------------------------------------
# 4. symmetrize -- complete the ink to full d4 symmetry about its own centre
# ---------------------------------------------------------------------------
SYMMETRIZE_PARAMS = [{"centre": "bbox"}]

# the 8 dihedral maps in doubled offset space: each = (swap, sign_a, sign_b)
# with (a, b) = (dc, dr) if swap else (dr, dc) and (dr', dc') = (sign_a*a,
# sign_b*b): identity, flip-h, flip-v, rot180, transpose, anti-transpose,
# rot90, rot270
_D4_MAPS = [(0, 1, 1), (0, 1, -1), (0, -1, 1), (0, -1, -1),
            (1, 1, 1), (1, -1, -1), (1, 1, -1), (1, -1, 1)]


def _map_offset(m, dr, dc):
    swap, sa, sb = m
    a, b = (dc, dr) if swap else (dr, dc)
    return (sa * a, sb * b)


def ground_symmetrize(g, params):
    pts = [(r, c, g[r][c]) for r, row in enumerate(g)
           for c, v in enumerate(row) if v]
    if not pts:
        return None
    rs = [r for r, _, _ in pts]
    cs = [c for _, c, _ in pts]
    R2 = min(rs) + max(rs)  # doubled centre row
    C2 = min(cs) + max(cs)  # doubled centre col
    out = _blank(g)
    cells = []
    for (r, c, col) in pts:
        dr, dc = 2 * r - R2, 2 * c - C2
        for m in _D4_MAPS:
            nd, nc = _map_offset(m, dr, dc)
            if (nd + R2) % 2 == 0 and (nc + C2) % 2 == 0:
                cells.append(((nd + R2) // 2, (nc + C2) // 2, col))
    if not _paint(out, cells):
        return None
    return out


# ---------------------------------------------------------------------------
# 5. spiral -- one continuous inward spiral on an empty canvas
# ---------------------------------------------------------------------------
_DIRS = [(0, 1), (1, 0), (0, -1), (-1, 0)]  # R, D, L, U
_SPIRAL_START = {("tl", "cw"): 0, ("tr", "cw"): 1, ("br", "cw"): 2,
                 ("bl", "cw"): 3, ("tl", "ccw"): 1, ("tr", "ccw"): 2,
                 ("br", "ccw"): 3, ("bl", "ccw"): 0}


def ground_spiral(g, params, color):
    if any(v for row in g for v in row):
        return None  # precondition: an empty canvas
    h, w = grid_dims(g)
    di = _SPIRAL_START[(params["corner"], params["turn"])]
    step = 1 if params["turn"] == "cw" else -1
    # inward targets per direction; the 4th direction of the opening loop
    # starts one gap inward (it runs alongside the coil drawn by the 1st)
    targets = [w - 1, h - 1, 0, 0]
    fourth = (di + 3 * step) % 4
    targets[fourth] += 2 if fourth in (2, 3) else -2
    r = h - 1 if params["corner"][0] == "b" else 0
    c = w - 1 if params["corner"][1] == "r" else 0
    out = _blank(g)
    path = [(r, c, color)]
    while True:
        dr, dc = _DIRS[di]
        steps = (targets[di] - c) * dc if dc else (targets[di] - r) * dr
        if steps <= 0:
            break
        for _ in range(steps):
            r, c = r + dr, c + dc
            path.append((r, c, color))
        if di == 0 or di == 1:
            targets[di] -= 2
        else:
            targets[di] += 2
        di = (di + step) % 4
    if not _paint(out, path):
        return None
    return out


# ---------------------------------------------------------------------------
# 6. component_recolor -- recolor whole components by a size predicate
# ---------------------------------------------------------------------------
def ground_component_recolor(g, params, color):
    comps = _components(g, conn8=params["connectivity"] == 8)
    out = _blank(g)
    changed = False
    for comp in comps:
        if comp["size"] >= params["min_size"]:
            for (r, c) in comp["cells"]:
                out[r][c] = color
                changed = True
    return out if changed else None


# ---------------------------------------------------------------------------
# 7-10. surround / fill_rect / stamp / count_place (generic region drawers)
# ---------------------------------------------------------------------------
def _ink_bbox(g):
    pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v]
    if not pts:
        return None
    rs = [r for r, _ in pts]
    cs = [c for _, c in pts]
    return min(rs), min(cs), max(rs), max(cs)


def ground_surround(g, params, color):
    bb = _ink_bbox(g)
    if bb is None:
        return None
    h, w = grid_dims(g)
    m = params["margin"]
    r0, c0, r1, c1 = bb
    r0, r1 = max(0, r0 - m), min(h - 1, r1 + m)
    c0, c1 = max(0, c0 - m), min(w - 1, c1 + m)
    out = _blank(g)
    cells = []
    for c in range(c0, c1 + 1):
        cells += [(r0, c, color), (r1, c, color)]
    for r in range(r0, r1 + 1):
        cells += [(r, c0, color), (r, c1, color)]
    if not _paint(out, cells):
        return None
    return out


def ground_fill_rect(g, params, color):
    bb = _ink_bbox(g)
    if bb is None:
        return None
    h, w = grid_dims(g)
    m = params["margin"]
    r0, c0, r1, c1 = bb
    r0, r1 = max(0, r0 - m), min(h - 1, r1 + m)
    c0, c1 = max(0, c0 - m), min(w - 1, c1 + m)
    out = _blank(g)
    cells = [(r, c, color) for r in range(r0, r1 + 1)
             for c in range(c0, c1 + 1) if g[r][c] == 0]
    if not _paint(out, cells):
        return None
    return out


def ground_stamp(g, params):
    pts = [(r, c, g[r][c]) for r, row in enumerate(g)
           for c, v in enumerate(row) if v]
    if not pts:
        return None
    rs = [r for r, _, _ in pts]
    cs = [c for _, c, _ in pts]
    R2, C2 = min(rs) + max(rs), min(cs) + max(cs)
    m = _D4_MAPS[params["k"]]
    out = _blank(g)
    cells = []
    for (r, c, col) in pts:
        nd, nc = _map_offset(m, 2 * r - R2, 2 * c - C2)
        if (nd + R2) % 2 == 0 and (nc + C2) % 2 == 0:
            cells.append(((nd + R2) // 2, (nc + C2) // 2, col))
    if not _paint(out, cells):
        return None
    return out


def ground_count_place(g, params):
    pts = [(r, c, g[r][c]) for r, row in enumerate(g)
           for c, v in enumerate(row) if v]
    if not pts:
        return None
    h, w = grid_dims(g)
    dr, dc = _DIRS[params["direction"]]
    sp = params["spacing"]
    out = _blank(g)
    placed = False
    for k in range(1, params["n"]):
        cells = [(r + k * sp * dr, c + k * sp * dc, col)
                 for (r, c, col) in pts]
        if not all(0 <= r < h and 0 <= c < w for (r, c, _c) in cells):
            return None  # a copy would fall off the canvas: inapplicable
        if _paint(out, cells):
            placed = True
    return out if placed else None


# ---------------------------------------------------------------------------
# 11. bounce_wave -- fill + a bouncing beam threaded through it (periodic)
# ---------------------------------------------------------------------------
BOUNCE_WAVE_PARAMS = [{"direction": 1}, {"direction": -1}]


def _bounce(c, lo, hi):
    """Triangle-wave fold of c into [lo, hi] -- period 2*(hi-lo)."""
    span = hi - lo
    m = (c - lo) % (2 * span)
    return lo + (m if m <= span else 2 * span - m)


def ground_bounce_wave(g, params):
    """The canvas is painted `fill`, threaded by a beam in the single
    marker's color: the beam column triangle-waves off the side walls, at the
    marker's own column on the marker's row (the marker grounds the phase),
    stepping `direction` per row. Guard: exactly one single-cell marker."""
    fill = params["fill"]
    singles = _markers(g)
    if len(singles) != 1:
        return None
    m = singles[0]
    h, w = grid_dims(g)
    beam_col = {}
    for r in range(h):
        beam_col[r] = _bounce(m["cells"][0][1] + params["direction"] * (r - m["cells"][0][0]),
                              0, w - 1)
    out = _blank(g)
    for r in range(h):  # fill first, beam cell of each row left open
        if not _paint(out, [(r, c, fill) for c in range(w) if c != beam_col[r]]):
            return None
    if not _paint(out, [(r, beam_col[r], m["color"]) for r in range(h)]):
        return None
    return out


# ---------------------------------------------------------------------------
# 12. staircase_weave -- dashed 45-degree stripes from every marker
# ---------------------------------------------------------------------------
STAIRCASE_WEAVE_PARAMS = [
    {"spacing": 1, "phase": 0, "crossing": "hole"},
    {"spacing": 1, "phase": 1, "crossing": "hole"},
    {"spacing": 2, "phase": 0, "crossing": "hole"},
    {"spacing": 2, "phase": 1, "crossing": "hole"},
    {"spacing": 2, "phase": 2, "crossing": "hole"},
    {"spacing": 2, "phase": 3, "crossing": "hole"},
    {"spacing": 1, "phase": 0, "crossing": "first"},
    {"spacing": 1, "phase": 1, "crossing": "first"},
    {"spacing": 2, "phase": 0, "crossing": "first"},
    {"spacing": 2, "phase": 2, "crossing": "first"},
]


def ground_staircase_weave(g, params):
    """Every marker emits dashed diagonal stripes: a cell (r,c) is claimed by
    the marker at (mr,mc) iff max(|r-mr|, |c-mc|) advances the family with the
    given spacing/phase (the staircase stride). Each weave owns its half-band
    territory -- the rows on its marker's side of the horizontal midline,
    split at the vertical midline only when another marker shares that row
    band. Threads crossing (a cell claimed by 2+ weaves) leave a hole (the
    weave), or the first color wins. Guards: at least one marker."""
    marks = _components(g, conn8=False)
    if not marks:
        return None
    h, w = grid_dims(g)
    mid_r, mid_c = h // 2, w // 2
    sp, ph = params["spacing"], params["phase"]
    claims = {}
    for m in marks:
        mr, mc = m["cells"][0]
        top = mr < mid_r
        band = [x for x in marks if (x["cells"][0][0] < mid_r) == top]
        shared = len(band) > 1
        for r in range(h):
            if (r < mid_r) != top:
                continue
            for c in range(w):
                if shared and ((c < mid_c) != (mc < mid_c)):
                    continue
                d = max(abs(r - mr), abs(c - mc))
                if (d + ph) % (2 * sp) < sp:
                    claims.setdefault((r, c), set()).add(m["color"])
    out = _blank(g)
    for (r, c) in sorted(claims):
        cols = claims[(r, c)]
        if params["crossing"] == "hole" and len(cols) > 1:
            continue  # the threads cross here: neither passes
        col = min(cols)
        if not _paint(out, [(r, c, col)]):
            return None
    changed = any(claims)
    return out if changed else None


# ---------------------------------------------------------------------------
# 13. region_symmetry -- complete to a symmetry ABOUT THE GRID (a region axis)
# ---------------------------------------------------------------------------
REGION_SYMMETRY_MAPS = [6, 2, 4, 5, 1, 3, 7]  # transpose, rot180, flip-h,
# flip-v, rot90, rot270, anti-transpose -- declaration order = preference


def ground_region_symmetry(g, params):
    """Complete the grid to the d4 symmetry `map` about the GRID centre: every
    cell holding the `noise` color is replaced by its partner's value under
    that map; a partner still holding noise falls back to the declared orbit
    (map first, then the rest). Axis cells -- self-partnered under the map --
    are erased to background: symmetry completes only what symmetry
    constrains; what the axis should hold is the underlying pattern's own
    business. Guard: the map's axis must exist (square grid for the
    diagonal maps)."""
    import arc_loader
    k = params["map"]
    if k in (1, 3, 6, 7):  # rot90/rot270/transpose/anti need a square grid
        h, w = grid_dims(g)
        if h != w:
            return None
    noise = params["noise"]
    h, w = grid_dims(g)
    idx = [[(r, c) for c in range(w)] for r in range(h)]
    prim = arc_loader.dihedral(idx, k)
    orbit = [arc_loader.dihedral(idx, kk)
             for kk in REGION_SYMMETRY_MAPS
             if kk != k and (kk not in (1, 3, 6, 7) or h == w)]
    out = _blank(g)
    changed = False
    ph = len(prim)
    pw = len(prim[0]) if ph else 0
    for r in range(h):
        for c in range(w):
            if g[r][c] != noise:
                continue
            if r >= ph or c >= pw:
                continue  # outside the primitive's frame: unconstrained cell
            pr, pc = prim[r][c]
            if (pr, pc) == (r, c):
                out[r][c] = 0  # axis cell: not constrained by the symmetry
                changed = True
                continue
            pick = None
            if pr < len(g) and pc < len(g[pr]) and g[pr][pc] != noise:
                pick = g[pr][pc]
            else:
                for mp in orbit:
                    if r >= len(mp) or c >= len(mp[0]):
                        continue
                    qr, qc = mp[r][c]
                    if (qr, qc) != (r, c) and qr < len(g) and qc < len(g[qr]) and g[qr][qc] != noise:
                        pick = g[qr][qc]
                        break
            if pick is None:
                pick = 0
            out[r][c] = pick
            changed = True
    return out if changed else None


# ---------------------------------------------------------------------------
# 14. count_report -- count instances in the input, draw the tally
# ---------------------------------------------------------------------------
COUNT_REPORT_PARAMS = [
    {"min_size": 1, "skip_top": True},
    {"min_size": 1, "skip_top": False},
    {"min_size": 2, "skip_top": True},
    {"min_size": 2, "skip_top": False},
    {"min_size": 3, "skip_top": True},
    {"min_size": 4, "skip_top": True},
    {"min_size": 4, "skip_top": False},
]


def ground_count_report(g, params):
    """Count-and-report: count the per-color components of size >= min_size
    in the INPUT, rank the colors by count descending (ties -> smaller color
    first), optionally skip the dominant color, and draw the ranking as a
    vertical mark column -- one cell per reported color, top = most counted.
    The output is computed counts rendered as marks, so its height is the
    number of reported colors and its width is 1 (dims differ from the
    input's by design)."""
    comps = _components(g, conn8=False)
    big = [c for c in comps if c["size"] >= params["min_size"]]
    counts = {}
    for c in big:
        counts[c["color"]] = counts.get(c["color"], 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    if params["skip_top"]:
        ranked = ranked[1:]
    if not ranked:
        return None
    return [[col] for col, _ in ranked]


# ---------------------------------------------------------------------------
# discovery -- bounded parameter search under the M13 recurrence law
# ---------------------------------------------------------------------------
def _output_colors(pairs):
    cols = set()
    for p in pairs:
        for row in p["output"]:
            cols.update(v for v in row if v)
    return sorted(cols)


def _check(ground, pairs, **kw):
    """ground(input_i, **kw) == output_i for EVERY pair, else False."""
    for p in pairs:
        out = ground(p["input"], **kw)
        if out is None or out != p["output"]:
            return False
    return True


def _near_miss(ground, pairs, **kw):
    """How close a failed setting came: the fewest wrong cells any single
    train pair left (None if every ground() was inapplicable). Evidence for
    naming the abstention gap, never used to upgrade a rule."""
    best = None
    for p in pairs:
        out = ground(p["input"], **kw)
        if out is None or grid_dims(out) != grid_dims(p["output"]):
            continue
        mm = sum(1 for r in range(len(out))
                 for c in range(len(out[0])) if out[r][c] != p["output"][r][c])
        if best is None or mm < best:
            best = mm
    return best


def discover_draw_rule(pairs):
    """Search the drawing vocabulary for a rule that explains EVERY train pair.
    Returns (rule, tried) -- rule None = honest NO RULE; tried records what
    was searched so the abstention names its gap precisely."""
    tried = []
    ocols = _output_colors(pairs)
    n = len(pairs)

    def hit(op, params, words):
        return {"kind": "draw", "op": op, "params": params, "words": words,
                "evidence": ["pair%d reproduced by %s %s" % (i, op, params)
                             for i in range(n)]}, tried

    for params in DRAW_LINE_PARAMS:
        ok = _check(ground_draw_line, pairs, params=params)
        tried.append({"op": "draw_line", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            axis = _stripe_axis(_markers(pairs[0]["input"]),
                                grid_dims(pairs[0]["input"])[0],
                                grid_dims(pairs[0]["input"])[1],
                                params["axis_rule"])
            tail = (", tiled forward with period = 2x the marker spacing"
                    if params["repeat"] == "2x_spacing"
                    else " (%s extent)" % params["extent"])
            words = ("draw_line: markers extended to full %s stripes%s"
                     % ("vertical (columns)" if axis == "v"
                        else "horizontal (rows)", tail))
            return hit("draw_line", params, words)

    for params in CONNECT_PARAMS:
        ok = _check(ground_connect, pairs, params=params)
        tried.append({"op": "connect", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            return hit("connect", params,
                       "connect: each marker draws an L-path to the %s corner "
                       "(%s), every arm stops at foreign ink" % (
                           params["corner"], params["order"]))

    for params in EXTEND_PARAMS:
        ok = _check(ground_extend, pairs, params=params)
        tried.append({"op": "extend", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            return hit("extend", params,
                       "extend: every multi-cell %s line of length >= %d grows "
                       "from its %s endpoint to the grid edge" % (
                           params["line_class"], params["min_len"],
                           "farthest-from-centroid (both ends on ties)"
                           if params["endpoint_rule"] == "farthest"
                           else "two endpoints"))

    for params in SYMMETRIZE_PARAMS:
        ok = _check(ground_symmetrize, pairs, params=params)
        tried.append({"op": "symmetrize", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            return hit("symmetrize", params,
                       "symmetrize: the ink is completed to full d4 symmetry "
                       "about its own bounding-box centre (stamp of all 8 "
                       "dihedral transforms)")

    for corner in ("tl", "tr", "br", "bl"):
        for turn in ("cw", "ccw"):
            for col in ocols:
                params = {"corner": corner, "turn": turn, "color": col}
                ok = _check(ground_spiral, pairs, params=params, color=col)
                tried.append({"op": "spiral", "params": params,
                              "verdict": "fit" if ok else "no"})
                if ok:
                    return hit("spiral", params,
                               "spiral: one continuous inward spiral path from "
                               "the %s corner turning %s, color %d, on the "
                               "empty canvas" % (corner, turn, col))

    for conn in (4, 8):
        for msize in (2, 3, 4):
            for col in ocols:
                params = {"connectivity": conn, "min_size": msize,
                          "color": col}
                ok = _check(ground_component_recolor, pairs,
                            params=params, color=col)
                tried.append({"op": "component_recolor", "params": params,
                              "verdict": "fit" if ok else "no"})
                if ok:
                    return hit("component_recolor", params,
                               "component_recolor: every %d-connected "
                               "component of size >= %d is recolored %d" % (
                                   conn, msize, col))

    for margin in (0, 1, 2):
        for col in ocols:
            params = {"margin": margin, "color": col}
            ok = _check(ground_surround, pairs, params=params, color=col)
            tried.append({"op": "surround", "params": params,
                          "verdict": "fit" if ok else "no"})
            if ok:
                return hit("surround", params,
                           "surround: rectangle border drawn around the ink "
                           "bbox (+%d margin) in color %d" % (margin, col))

    for margin in (-1, 0, 1):
        for col in ocols:
            params = {"margin": margin, "color": col}
            ok = _check(ground_fill_rect, pairs, params=params, color=col)
            tried.append({"op": "fill_rect", "params": params,
                          "verdict": "fit" if ok else "no"})
            if ok:
                return hit("fill_rect", params,
                           "fill_rect: the ink bbox (+%d margin) filled with "
                           "color %d" % (margin, col))

    for k in range(1, 8):
        params = {"k": k}
        ok = _check(ground_stamp, pairs, params=params)
        tried.append({"op": "stamp", "params": params,
                      "verdict": "fit" if ok else "no"})
        if ok:
            return hit("stamp", params,
                       "stamp: one dihedral transform (k=%d) of the ink "
                       "pasted about its own centre" % k)

    for nplace in (2, 3, 4):
        for direction in range(4):
            for spacing in (1, 2, 3):
                params = {"n": nplace, "direction": direction,
                          "spacing": spacing}
                ok = _check(ground_count_place, pairs, params=params)
                tried.append({"op": "count_place", "params": params,
                              "verdict": "fit" if ok else "no"})
                if ok:
                    return hit("count_place", params,
                               "count_place: %d copies of the ink at spacing "
                               "%d along direction %d" % (nplace, spacing,
                                                          direction))

    for direction in (1, -1):
        for col in ocols:
            params = {"direction": direction, "fill": col}
            ok = _check(ground_bounce_wave, pairs, params=params)
            tried.append({"op": "bounce_wave", "params": params,
                          "verdict": "fit" if ok else "no",
                          "near": None if ok else _near_miss(
                              ground_bounce_wave, pairs, params=params)})
            if ok:
                return hit("bounce_wave", params,
                           "bounce_wave: the canvas is filled with color %d "
                           "and threaded by a beam in the marker's color, the "
                           "beam column bouncing off the side walls (triangle "
                           "wave, phase grounded at the marker, stepping %s "
                           "per row)" % (col, "down-right" if direction == 1
                                         else "down-left"))

    for params in STAIRCASE_WEAVE_PARAMS:
        ok = _check(ground_staircase_weave, pairs, params=params)
        tried.append({"op": "staircase_weave", "params": params,
                      "verdict": "fit" if ok else "no",
                      "near": None if ok else _near_miss(
                          ground_staircase_weave, pairs, params=params)})
        if ok:
            return hit("staircase_weave", params,
                       "staircase_weave: every marker emits dashed 45-degree "
                       "stripes (spacing %d, phase %d) inside its half-band "
                       "territory; crossings leave a hole" % (
                           params["spacing"], params["phase"]))

    for k in REGION_SYMMETRY_MAPS:
        for noise in range(1, 10):
            params = {"map": k, "noise": noise}
            ok = _check(ground_region_symmetry, pairs, params=params)
            tried.append({"op": "region_symmetry", "params": params,
                          "verdict": "fit" if ok else "no",
                          "near": None if ok else _near_miss(
                              ground_region_symmetry, pairs, params=params)})
            if ok:
                return hit("region_symmetry", params,
                           "region_symmetry: cells holding color %d are "
                           "replaced by their %s partner about the grid "
                           "centre (orbit fallback for doubly-noised cells, "
                           "axis cells left empty), completing the grid to "
                           "that symmetry" % (
                               noise, {6: "transpose", 2: "rot180",
                                       4: "flip-h", 5: "flip-v", 1: "rot90",
                                       3: "rot270",
                                       7: "anti-transpose"}[k]))

    for params in COUNT_REPORT_PARAMS:
        ok = _check(ground_count_report, pairs, params=params)
        tried.append({"op": "count_report", "params": params,
                      "verdict": "fit" if ok else "no",
                      "near": None if ok else _near_miss(
                          ground_count_report, pairs, params=params)})
        if ok:
            return hit("count_report", params,
                       "count_report: per-color components of size >= %d "
                       "counted in the input; the colors ranked by count "
                       "%s rendered as a vertical mark column, one cell "
                       "each, top = most counted" % (
                           params["min_size"],
                           "descending (dominant skipped), " if
                           params["skip_top"] else "descending, "))

    return None, tried


def apply_draw_rule(rule, grid):
    """The SAME ground() that passed discovery, applied to a held-out input."""
    op, params = rule["op"], rule["params"]
    if op == "draw_line":
        return ground_draw_line(grid, params)
    if op == "connect":
        return ground_connect(grid, params)
    if op == "extend":
        return ground_extend(grid, params)
    if op == "symmetrize":
        return ground_symmetrize(grid, params)
    if op == "spiral":
        return ground_spiral(grid, params, params["color"])
    if op == "component_recolor":
        return ground_component_recolor(grid, params, params["color"])
    if op == "surround":
        return ground_surround(grid, params, params["color"])
    if op == "fill_rect":
        return ground_fill_rect(grid, params, params["color"])
    if op == "stamp":
        return ground_stamp(grid, params)
    if op == "count_place":
        return ground_count_place(grid, params)
    if op == "bounce_wave":
        return ground_bounce_wave(grid, params)
    if op == "staircase_weave":
        return ground_staircase_weave(grid, params)
    if op == "region_symmetry":
        return ground_region_symmetry(grid, params)
    if op == "count_report":
        return ground_count_report(grid, params)
    raise ValueError("unknown draw op %r" % op)
