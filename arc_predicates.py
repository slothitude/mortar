"""MORTAR / ARC AGI-2 lane -- PREDICATED RULES: M13 recurrence qualified by
relation records (the contextual-rules axis, ARC_AGI2_GAP_ANALYSIS.md s3.3).

The M13 law is global by construction: one rule, ONE parameter set, EVERY
train pair.  The gap analysis measured what that costs on AGI-2's designed
context axis: the hardcoded subset-rule probe (agi2_probes.probe3, the
declared 104 checks/pair -- one dihedral applied to one literal color or one
size CLASS, rest identity) collapsed only 16 of 3,083 structural pairs
(0.52%), and its own reading said why: context is selection on STRUCTURE, so
predicates must read the adapter's relation records, not just colors/sizes.

This module is that machinery:

  1. PairContext       -- one train pair as Mortar records (arc_adapter's
                          grid_records + pair_observations), indexed for
                          predicate evaluation: shape facts parsed from the
                          shape-IS records, spatial prepositions from the
                          relation records, moves from the MOVED records.
  2. The predicate vocabulary (declared, 8 kinds / 48 settings) -- each
     predicate names the record class it reads:
       color-is(C)          shape-IS records (color)      [10 settings]
       size-threshold(>=k)  shape-IS records (size)      [5: k 2,3,4,6,9]
       shape-is-rectangle   shape-IS records (h*w==size) [1]
       position-quadrant(Q) shape-IS records (position)  [4 quadrants]
       count-in-grid(>=n)   shape-IS records (count)     [18: 9 colors x n 2,3]
       touches-edge         shape-IS records (position)  [1]
       contains-object      INSIDE relation records      [1]
       moved-direction(D)   MOVED change records         [8; NOT testable:
                             a test input has no output to observe]
  3. PREDICATED RULES -- a rule is (transform where P, transform where not-P):
     the base dihedral k_a on the predicate's selected cells, k_b on the
     complement (k_b=0 = pass-through identity; k_a==k_b is NOT a predicated
     rule, it is the plain dihedral the global vocabulary already owns).
     Pair-level predicates (count-in-grid) route the WHOLE pair instead.
  4. THE M13 LAW AT PREDICATE LEVEL (unchanged in strength): a predicated
     rule survives only if ONE (P, k_a, k_b) reproduces EVERY train pair --
     selected cells by k_a, complement by k_b (or by the second rule) -- and
     both sides must actually be exercised by the task.  Global rules remain
     the zero-predicate special case and are tried first.  No rule for an
     unexplained pair = honest abstention, exactly as before.

THE PROBE (the gap analysis's own experiment, now over the machinery): every
AGI-2 training structural pair (where every GLOBAL rule already failed) is
checked against the predicated family.  CONDITIONAL-COLLAPSE = pairs some
predicated rule reproduces exactly -- the generalization of probe3's 16
(0.52%).  Then 10 fresh AGI-2 training tasks (declared seed 45, the lane's
sampling discipline) through the predicated solver, scored by the EXTERNAL
scorer (arc_solve.score -- the engine never sees the expected test output).

EVIDENCE LAW: 0 LLM calls; numbers are MEASURED (deterministic CPU checks
over data/arc_agi2/training only), DERIVED (arithmetic), or DECLARED before
the run.  ARC-1 eval and AGI-2 eval are never loaded by the solver path;
the only eval contact in this module is the id-listing probe2's committed
cohort construction already performs (overlap disclosure, no content).

Run:  python arc_predicates.py          # probe + fresh tasks
      python arc_predicates.py --probe  # conditional-collapse probe only
      python arc_predicates.py --fresh  # the seed-45 fresh 10 only
"""
import random
import re
import sys
import time
from collections import Counter

import arc_adapter
import arc_solve
from arc_adapter import REL_OPS, grid_records, pair_observations
from arc_loader import (COLOR_NAMES, DIHEDRAL_NAMES, classify_pair_via_bbox,
                        components, dihedral, grid_dims, task_ids)
from agi2_probes import (agi2_task_ids, load_agi2_task,
                         structural_majority_sample)

# ---------------------------------------------------------------------------
# PairContext -- one pair's Mortar records, indexed for predicates
# ---------------------------------------------------------------------------
_SHAPE_OBJ_RE = re.compile(
    r"^(\S+) (\d+)x(\d+) \(size (\d+)\) at rows (\d+)-(\d+) cols (\d+)-(\d+)$")
_MOVED_OBJ_RE = re.compile(r"^by \(([+-]?\d+),([+-]?\d+)\)$")
_COLOR_INDEX = {v: k for k, v in COLOR_NAMES.items()}


def _parse_shape_object(obj):
    """arc_adapter's shape-IS record object -> structured fact."""
    m = _SHAPE_OBJ_RE.match(obj)
    if not m:
        return None
    color, h, w, size, r0, r1, c0, c1 = m.groups()
    return {"color": color, "color_idx": _COLOR_INDEX.get(color),
            "h": int(h), "w": int(w), "size": int(size),
            "r0": int(r0), "c0": int(c0)}


class PairContext:
    """The records arc_adapter produces for one pair, plus the parsed index
    predicates read.  The records stay the citation layer: every predicate's
    evidence cites them."""

    def __init__(self, in_g, out_g, pair_idx):
        self.pair = pair_idx
        self.in_grid, self.out_grid = in_g, out_g
        self.h, self.w = grid_dims(in_g)
        # same components() call grid_records made -> shape names align 1:1
        self.shapes = components(in_g)
        recs = grid_records(in_g, "pair%sinput" % pair_idx)
        self.n_records = len(recs)
        self.shape_facts = {}   # "shape3" -> parsed shape-IS fact
        self.relations = []     # (subject, PREPOSITION, object, evidence)
        for rec in recs:
            if rec["operator"] == "IS" and rec["subject"].startswith("shape"):
                f = _parse_shape_object(rec["object"])
                if f:
                    f["evidence"] = rec["evidence"]
                    self.shape_facts[rec["subject"]] = f
            elif rec["operator"] in REL_OPS:
                self.relations.append((rec["subject"], rec["operator"],
                                       rec["object"], rec["evidence"]))
        self.moves = {}          # "shape3" -> (dr, dc), from MOVED records
        self.move_evidence = {}
        self.n_changes = 0
        for rec in pair_observations(in_g, out_g, pair_idx):
            self.n_changes += 1
            if rec["operator"] == "MOVED":
                d = _MOVED_OBJ_RE.match(rec["object"])
                if d:
                    self.moves[rec["subject"]] = (int(d.group(1)),
                                                  int(d.group(2)))
                    self.move_evidence[rec["subject"]] = rec["evidence"]

    def shape_cells(self, name):
        i = int(name[5:]) - 1
        return self.shapes[i]["cells"] if 0 <= i < len(self.shapes) else []

    def _sel_evidence(self, keep):
        return [f["evidence"] for nm, f in sorted(self.shape_facts.items())
                if keep(nm, f)]


# ---------------------------------------------------------------------------
# the predicate vocabulary (declared order = search preference)
# ---------------------------------------------------------------------------
def _cells_mask(ctx, cells):
    m = [[False] * ctx.w for _ in range(ctx.h)]
    for r, c in cells:
        m[r][c] = True
    return m


def _shape_predicate(name, family, keep, evidence_keep=None, **kw):
    """A cells-level predicate over shape-IS facts: select the shapes the
    fact-keeper accepts, mask = their cells (the PART_OF records' union)."""
    def select(ctx):
        cells = []
        for nm, f in sorted(ctx.shape_facts.items()):
            if keep(ctx, nm, f):
                cells.extend(ctx.shape_cells(nm))
        return _cells_mask(ctx, cells)
    ek = evidence_keep or (lambda ctx, nm, f: keep(ctx, nm, f))
    p = {"name": name, "level": "cells", "testable": True, "family": family,
         "select": select}
    p["evidence"] = lambda ctx, ek=ek: ctx._sel_evidence(
        lambda nm, f, ek=ek: ek(ctx, nm, f))[:4]
    p.update(kw)
    return p


def _pred_color_is(c):
    name = COLOR_NAMES[c]
    if c == 0:   # background: the cell-IS records, not a shape
        return {"name": "color-is(%s)" % name, "level": "cells",
                "testable": True, "family": "color",
                "select": lambda ctx: [[v == 0 for v in row]
                                       for row in ctx.in_grid],
                "evidence": lambda ctx: ["cell IS black records (%d cells)"
                                         % sum(map(sum,
                                                   [[v == 0 for v in row]
                                                    for row in ctx.in_grid]))]}
    keep = lambda ctx, nm, f: f["color_idx"] == c
    return _shape_predicate("color-is(%s)" % name, "color", keep)


def _pred_size_ge(k):
    return _shape_predicate("size-threshold(>=%d cells)" % k, "size",
                            lambda ctx, nm, f: f["size"] >= k)


def _pred_rectangle():
    return _shape_predicate("shape-is-rectangle", "shape",
                            lambda ctx, nm, f: f["h"] * f["w"] == f["size"])


QUADRANT_NAMES = ("top-left", "top-right", "bottom-left", "bottom-right")


def _pred_quadrant(q):
    def keep(ctx, nm, f):
        cr = f["r0"] + f["h"] // 2
        cc = f["c0"] + f["w"] // 2
        return (2 * (cr >= ctx.h // 2) + (cc >= ctx.w // 2)) == q
    return _shape_predicate("position-quadrant(%s)" % QUADRANT_NAMES[q],
                            "position", keep)


def _pred_touches_edge():
    def keep(ctx, nm, f):
        return (f["r0"] == 0 or f["c0"] == 0
                or f["r0"] + f["h"] >= ctx.h or f["c0"] + f["w"] >= ctx.w)
    return _shape_predicate("touches-edge", "position", keep)


def _pred_contains_object():
    def keep(ctx, nm, f):
        return any(rel[0] == nm and rel[1] == "INSIDE" for rel in ctx.relations)
    def ev(ctx, nm, f):
        return [rel[3] for rel in ctx.relations if rel[0] == nm]
    return _shape_predicate("contains-object", "relation", keep,
                            evidence_keep=ev)


DIRECTION_NAMES = {(0, 1): "right", (0, -1): "left", (1, 0): "down",
                   (-1, 0): "up", (1, 1): "down-right", (1, -1): "down-left",
                   (-1, 1): "up-right", (-1, -1): "up-left"}


def _sign(x):
    return (x > 0) - (x < 0)


def _pred_moved_direction(d):
    ds = DIRECTION_NAMES[d]
    def keep(ctx, nm, f):
        if nm not in ctx.moves:
            return False
        dr, dc = ctx.moves[nm]
        return (_sign(dr), _sign(dc)) == d
    def ev(ctx, nm, f):
        return [ctx.move_evidence[nm]] if nm in ctx.moves else []
    return _shape_predicate("moved-direction(%s)" % ds, "change", keep,
                            evidence_keep=ev, testable=False)


def _pred_count_ge(color, n):
    def holds(ctx):
        return sum(1 for f in ctx.shape_facts.values()
                   if f["color_idx"] == color) >= n
    def evidence(ctx):
        return ["%d %s shapes in grid (count-in-grid >=%d)"
                % (sum(1 for f in ctx.shape_facts.values()
                       if f["color_idx"] == color), COLOR_NAMES[color], n)]
    return {"name": "count-in-grid(>=%d %s)" % (n, COLOR_NAMES[color]),
            "level": "pair", "testable": True, "family": "count",
            "holds": holds, "evidence": evidence}


def build_predicates():
    """The declared vocabulary: 8 kinds, 48 settings, fixed search order."""
    preds = []
    preds += [_pred_color_is(c) for c in range(10)]          # 10
    preds += [_pred_size_ge(k) for k in (2, 3, 4, 6, 9)]     # 5
    preds += [_pred_rectangle()]                             # 1
    preds += [_pred_quadrant(q) for q in range(4)]           # 4
    preds += [_pred_count_ge(c, n) for c in range(1, 10)
              for n in (2, 3)]                               # 18
    preds += [_pred_touches_edge()]                          # 1
    preds += [_pred_contains_object()]                       # 1
    preds += [_pred_moved_direction(d) for d in DIRECTION_NAMES]  # 8
    return preds


PREDICATES = build_predicates()
CELL_PREDICATES = [p for p in PREDICATES if p["level"] == "cells"]
LEGACY_SUBFAMILY = {"color", "size"}   # probe3's nearest declared relatives


# ---------------------------------------------------------------------------
# predicated grounding + the M13 law at predicate level
# ---------------------------------------------------------------------------
DIM_PRESERVING_K = (0, 2, 4, 5)   # transposing k need a square canvas
FIT_CALLS = 0                     # disclosed search cost


def _ks_for(g):
    h, w = grid_dims(g)
    return list(range(8)) if h == w else list(DIM_PRESERVING_K)


def _class_fit(t, g, o, mask):
    """transform t == output on the mask's cells (complement ignored)."""
    global FIT_CALLS
    FIT_CALLS += 1
    for rt, ro, rm in zip(t, o, mask):
        for i, mv in enumerate(rm):
            if mv and rt[i] != ro[i]:
                return False
    return True


def pair_fit_sets(ctx, predicate):
    """Which dihedral k reproduce ONE pair on the predicate's side (a) and on
    the complement (b).  Pair-level predicates route the whole pair instead.
    -> (a_fit, b_fit, exercised_a_cells/pairs, exercised_b)."""
    g, o = ctx.in_grid, ctx.out_grid
    ks = _ks_for(g)
    if predicate["level"] == "pair":
        full = {k: dihedral(g, k) == o for k in ks}
        holds = predicate["holds"](ctx)
        a = full if holds else dict.fromkeys(ks, True)
        b = dict.fromkeys(ks, True) if holds else full
        return a, b, 1 if holds else 0, 0 if holds else 1
    if grid_dims(g) != grid_dims(o):
        return {}, {}, 0, 0
    mask = predicate["select"](ctx)
    n_a = sum(map(sum, mask))
    n_b = ctx.h * ctx.w - n_a
    ts = {k: dihedral(g, k) for k in ks}
    a = {k: _class_fit(ts[k], g, o, mask) for k in ks}
    nmask = [[not v for v in row] for row in mask]
    b = {k: _class_fit(ts[k], g, o, nmask) for k in ks}
    return a, b, n_a, n_b


def predicated_rules(ctxs, predicate):
    """THE M13 LAW AT PREDICATE LEVEL: one (P, k_a, k_b) for EVERY train
    pair.  k_a == k_b is excluded -- that is the plain dihedral, the
    zero-predicate special case the global vocabulary already owns.  Both
    sides of the split must actually be exercised.  -> [(k_a, k_b), ...]."""
    a_common = b_common = None
    ex_a = ex_b = 0
    for ctx in ctxs:
        a, b, ea, eb = pair_fit_sets(ctx, predicate)
        a_set = {k for k, ok in a.items() if ok}
        b_set = {k for k, ok in b.items() if ok}
        if a_common is None:
            a_common, b_common = a_set, b_set
        else:
            a_common &= a_set
            b_common &= b_set
        ex_a += 1 if ea else 0
        ex_b += 1 if eb else 0
    out = []
    if a_common and b_common and ex_a and ex_b:
        out = [(ka, kb) for ka in sorted(a_common)
               for kb in sorted(b_common) if ka != kb]
    return out


def make_predicated_rule(predicate, ka, kb, ctxs):
    ev = []
    for ctx in ctxs[:2]:
        ev.extend("pair%s: %s" % (ctx.pair, e)
                  for e in predicate["evidence"](ctx)[:2])
    return {"kind": "predicated", "base": "dihedral", "predicate": predicate,
            "k_a": ka, "k_b": kb,
            "words": "%s where %s; %s on the rest" % (
                DIHEDRAL_NAMES[ka], predicate["name"], DIHEDRAL_NAMES[kb]),
            "evidence": ev}


def apply_predicated(rule, grid):
    """The SAME predicated ground applied to a held-out input (the engine
    never sees the expected output).  Predicates that read change records
    cannot be evaluated on a test input -> honest abstention."""
    pred = rule["predicate"]
    if not pred["testable"]:
        return None, ("predicate %s reads change records (it needs the "
                      "output grid) and is not evaluable on a test input -- "
                      "no prediction (honest abstention)" % pred["name"])
    h, w = grid_dims(grid)
    if (rule["k_a"] not in DIM_PRESERVING_K or rule["k_b"] not in
            DIM_PRESERVING_K) and h != w:
        return None, ("rule was grounded only on square canvases; a "
                      "transposing k would resize this %dx%d test input -- "
                      "no prediction (honest abstention)" % (h, w))
    ctx = PairContext(grid, grid, "test")
    if pred["level"] == "pair":
        k = rule["k_a"] if pred["holds"](ctx) else rule["k_b"]
        return dihedral(grid, k), ("%s applied (predicate %s %s)" % (
            DIHEDRAL_NAMES[k], pred["name"],
            "held" if k == rule["k_a"] else "did not hold"))
    mask = pred["select"](ctx)
    ta, tb = dihedral(grid, rule["k_a"]), dihedral(grid, rule["k_b"])
    out = [[ta[r][c] if mask[r][c] else tb[r][c] for c in range(w)]
           for r in range(h)]
    return out, "predicated ground applied: %s" % rule["words"]


# ---------------------------------------------------------------------------
# the predicated solver (global vocabulary FIRST, predicates second)
# ---------------------------------------------------------------------------
def solve_task_predicated(task):
    """Global rules (the zero-predicate special case) first; if none survives
    the M13 law, the predicated search in declared order.  No rule at all =
    honest abstention, the disposal law unchanged."""
    t0 = time.time()
    global FIT_CALLS
    FIT_CALLS = 0
    ctxs = [PairContext(p["input"], p["output"], i)
            for i, p in enumerate(task["train"])]
    g = arc_adapter.hypothesize_rule(task["train"])
    rep = {"task_id": task["task_id"], "n_train": len(task["train"]),
           "ctx_records": sum(c.n_records for c in ctxs),
           "ctx_changes": sum(c.n_changes for c in ctxs),
           "global_gap": g["gap"]}
    if g["rule"]:
        rule, route = g["rule"], "global (zero-predicate)"
        pred_out, note = arc_adapter.apply_rule(
            rule, task["test"][0]["input"])
    else:
        rule, route, surv_n = None, None, 0
        for predicate in PREDICATES:
            surv = predicated_rules(ctxs, predicate)
            if surv:
                ka, kb = surv[0]
                rule = make_predicated_rule(predicate, ka, kb, ctxs)
                route, surv_n = "predicated", len(surv)
                break
        if rule is None:
            pred_out, note = None, ("no rule: no prediction made (honest "
                                    "abstention)")
        else:
            pred_out, note = apply_predicated(rule, task["test"][0]["input"])
        rep["surviving_splits"] = surv_n
    rep.update({"rule": rule, "route": route, "prediction": pred_out,
                "prediction_note": note, "fit_calls": FIT_CALLS,
                "settings_declared": len(PREDICATES) * 8 * 7 + 8,
                "secs": time.time() - t0})
    return rep


# ---------------------------------------------------------------------------
# THE PROBE -- conditional collapse over the AGI-2 training structural pairs
# ---------------------------------------------------------------------------
def probe():
    t0 = time.time()
    ids = agi2_task_ids()
    n_pairs = n_struct = oof = nonsq = collapsed = 0
    fam_hist = Counter()
    pred_hist = Counter()
    split_hist = Counter()
    legacy_caught = 0
    tasks_all = tasks_m13 = 0
    m13_pred_hist = Counter()
    examples = []
    for i, tid in enumerate(ids):
        t = load_agi2_task(tid)
        per_pair = []       # (pred index -> (a, b, ea, eb)) per structural pair
        all_struct, task_oof = True, False
        pair_hits = []
        for pi, pair in enumerate(t["train"]):
            n_pairs += 1
            lit, _ = classify_pair_via_bbox(pair["input"], pair["output"])
            if lit != "structural":
                all_struct = False
                continue
            n_struct += 1
            if grid_dims(pair["input"]) != grid_dims(pair["output"]):
                oof += 1
                task_oof = True
                continue
            if grid_dims(pair["input"])[0] != grid_dims(pair["input"])[1]:
                nonsq += 1
            ctx = PairContext(pair["input"], pair["output"], pi)
            fits, hits = {}, []
            for j, predicate in enumerate(CELL_PREDICATES):
                a, b, ea, eb = pair_fit_sets(ctx, predicate)
                fits[j] = (a, b)
                for ka in (k for k, ok in a.items() if ok):
                    for kb in (k for k, ok in b.items() if ok):
                        if ka != kb:
                            hits.append((j, ka, kb))
            per_pair.append(fits)
            if hits:
                collapsed += 1
                j, ka, kb = sorted(hits)[0]
                pred_hist[CELL_PREDICATES[j]["name"]] += 1
                fam_hist[CELL_PREDICATES[j]["family"]] += 1
                split_hist["%s|%s" % (DIHEDRAL_NAMES[ka],
                                      DIHEDRAL_NAMES[kb])] += 1
                if CELL_PREDICATES[j]["family"] in LEGACY_SUBFAMILY:
                    legacy_caught += 1
                if len(examples) < 12:
                    examples.append((tid, pi, CELL_PREDICATES[j]["name"],
                                     DIHEDRAL_NAMES[ka], DIHEDRAL_NAMES[kb],
                                     len(hits)))
        # task-level M13: ONE predicated rule for EVERY train pair
        if all_struct and not task_oof and per_pair:
            tasks_all += 1
            shared = []
            for j, predicate in enumerate(CELL_PREDICATES):
                a_c = b_c = None
                for fits in per_pair:
                    a, b = fits[j]
                    a_set = {k for k, ok in a.items() if ok}
                    b_set = {k for k, ok in b.items() if ok}
                    a_c = a_set if a_c is None else a_c & a_set
                    b_c = b_set if b_c is None else b_c & b_set
                if a_c and b_c and any(ka != kb for ka in a_c for kb in b_c):
                    shared.append(predicate)
            task_ctxs = [PairContext(p["input"], p["output"], pi)
                         for pi, p in enumerate(t["train"])]
            for predicate in (p for p in PREDICATES if p["level"] == "pair"):
                if predicated_rules(task_ctxs, predicate):
                    shared.append(predicate)
            if shared:
                tasks_m13 += 1
                m13_pred_hist[shared[0]["name"]] += 1
        if (i + 1) % 100 == 0:
            print("  ... %d/%d tasks (%.0fs, collapse %d)"
                  % (i + 1, len(ids), time.time() - t0, collapsed), flush=True)

    print()
    print("=" * 74)
    print("PROBE -- CONTEXTUAL RULES: predicated conditional collapse")
    print("=" * 74)
    print("data      : AGI-2 training, %d tasks / %d train pairs  [MEASURED]"
          % (len(ids), n_pairs))
    fams = sorted({p["family"] for p in PREDICATES})
    print("declared  : the subset-rule experiment generalized past the")
    print("            hardcoded 104-check family: %d predicates over the"
          % len(PREDICATES))
    print("            adapter's records (8 kinds, families %s)," % fams)
    print("            dihedral k_a on the selected cells, k_b on the")
    print("            complement (two-rule conjunction, 8x7 ordered k-")
    print("            splits; transposing k only on square canvases;")
    print("            k_a==k_b excluded = the global special case)")
    print()
    print("structural pairs (every GLOBAL rule failed)      : %d" % n_struct)
    print("  out of reach (dims differ)                     : %d" % oof)
    print("  on non-square canvases (4 transposing k skip)  : %d" % nonsq)
    print("  CONDITIONAL-COLLAPSE (a predicated rule fits)  : %d  (%.2f%%)"
          % (collapsed, 100.0 * collapsed / max(n_struct, 1)))
    print("    (probe3 hardcoded 104-family baseline        : 16  (0.52%))")
    print("    caught by the color/size-threshold subfamily : %d"
          % legacy_caught)
    print("    caught ONLY by new record predicates         : %d"
          % (collapsed - legacy_caught))
    print()
    print("per-predicate usage (pairs each predicate collapsed, top 12):")
    for name, n in pred_hist.most_common(12):
        print("    %-34s %4d" % (name, n))
    print("  by family    : %s" % dict(fam_hist))
    print("  by k_a|k_b   : %s" % dict(split_hist.most_common(8)))
    print()
    print("task-level M13 (ONE predicated rule fits EVERY train pair): %d"
          % tasks_m13)
    print("    (of %d all-pairs-structural in-reach tasks)   first rules: %s"
          % (tasks_all, dict(list(m13_pred_hist.items())[:6])))
    print()
    print("first examples (task, pair, predicate, k_a, k_b, #hits):")
    for tid, pi, name, ka, kb, nh in examples:
        print("    %s pair%d  %-30s %s|%s  (%d splits)"
              % (tid, pi, name, ka, kb, nh))
    print()
    print("reading [DERIVED]: conditional-collapse = pairs that need a")
    print("  context-conditioned rule; the delta over the hardcoded family")
    print("  is what relation-record predicates buy.  ~0 still means the")
    print("  selection lives outside this vocabulary (declared, not hidden).")
    print("[evidence] MEASURED: deterministic CPU checks, 0 LLM calls, %.0fs"
          % (time.time() - t0))
    return {"structural": n_struct, "oof": oof, "collapsed": collapsed,
            "legacy": legacy_caught, "tasks_m13": tasks_m13}


# ---------------------------------------------------------------------------
# FRESH TASKS -- declared seed 45, 10 AGI-2 training tasks, external scorer
# ---------------------------------------------------------------------------
FRESH_SEED = 45
FRESH_N = 10


def fresh_sample():
    """DECLARED sampling rule (the lane's discipline): sorted pool, seed-45
    shuffle, first %d tasks whose EVERY train pair classifies structural --
    the class the predicated vocabulary targets.  The sample is whatever the
    seed draws under the rule.""" % FRESH_N
    ids = sorted(agi2_task_ids())
    random.Random(FRESH_SEED).shuffle(ids)
    picked, scanned = [], 0
    for tid in ids:
        t = load_agi2_task(tid)
        labels = [classify_pair_via_bbox(p["input"], p["output"])[0]
                  for p in t["train"]]
        scanned += 1
        if labels and all(l == "structural" for l in labels):
            picked.append(tid)
            if len(picked) == FRESH_N:
                break
    return picked, scanned


def run_fresh():
    t0 = time.time()
    picked, scanned = fresh_sample()
    print("=" * 74)
    print("PREDICATED SOLVER -- FRESH AGI-2 TRAINING TASKS")
    print("sampling [DECLARED]: pool = all %d AGI-2 training tasks (sorted,"
          " shuffled by seed %d); first %d all-pairs-structural"
          " (scanned %d to fill)"
          % (len(agi2_task_ids()), FRESH_SEED, FRESH_N, scanned))
    print("tasks: %s" % ", ".join(picked))
    print("engine: arc_adapter global vocabulary FIRST (zero-predicate special")
    print("       case), then %d predicates x dihedral k_a|k_b splits; M13 law"
          % len(PREDICATES))
    print("       at predicate level; external scorer (arc_solve.score); the")
    print("       engine never sees the expected test output; abstention")
    print("       first-class.  ARC-1 eval and AGI-2 eval: never loaded.")
    print("=" * 74)
    # overlap disclosure vs the committed probe2 cohort (its own declared
    # seed-45 rule over the 233 new AGI-2 tasks)
    arc1_any = set(task_ids("training")) | set(task_ids("evaluating"))
    new_agi2 = [t for t in agi2_task_ids() if t not in arc1_any]
    cohort_b = structural_majority_sample(new_agi2, load_agi2_task)
    overlap = sorted(set(picked) & set(cohort_b))
    print("overlap with probe2's seed-45 cohort B (%d tasks): %s"
          % (len(cohort_b), overlap or "none"))
    print()
    results, pred_usage = [], Counter()
    total_fits = 0
    for tid in picked:
        task = load_agi2_task(tid)
        rep = solve_task_predicated(task)
        fake = {"prediction": rep["prediction"]}
        verdict, why = arc_solve.score(task, fake)
        results.append((tid, verdict))
        total_fits += rep["fit_calls"]
        rule = rep["rule"]
        print("task %s   (%d train pairs, %d records / %d change records)"
              % (tid, rep["n_train"], rep["ctx_records"], rep["ctx_changes"]))
        if rule is None:
            print("  NO RULE: %s" % rep["global_gap"])
        elif rep["route"] == "global (zero-predicate)":
            print("  route: global (zero-predicate special case)")
            print("  rule: %s" % rule["words"])
        else:
            print("  route: PREDICATED")
            print("  predicate: %s  [family %s, reads %s]"
                  % (rule["predicate"]["name"], rule["predicate"]["family"],
                     "relation/change records" if rule["predicate"]["family"]
                     in ("relation", "change") else "shape-IS records"))
            print("  rule: %s" % rule["words"])
            print("  evidence: %s" % "; ".join(rule["evidence"][:2]))
            pred_usage[rule["predicate"]["name"]] += 1
        print("  prediction: %s" % rep["prediction_note"])
        print("  VERDICT: %s -- %s" % (verdict.upper(), why))
        print("  cost: %d settings declared, %d class-fit checks, %.1fs"
              % (rep["settings_declared"], rep["fit_calls"], rep["secs"]))
        print(flush=True)
    solved = sum(1 for _t, v in results if v == "solved")
    abst = sum(1 for _t, v in results if v == "abstained")
    print("=" * 74)
    print("FRESH SCORE: %d/%d solved, %d honest abstentions, %d misses  (%s)"
          % (solved, len(results), abst, len(results) - solved - abst,
             ", ".join("%s:%s" % (t, {"solved": "SOLVED", "abstained":
                                      "abstain", "not_solved": "miss"}[v])
                       for t, v in results)))
    print("predicates that fired: %s"
          % (dict(pred_usage) or "none (all global or abstained)"))
    print("cost [MEASURED]: %d settings declared per task, %d class-fit"
          " checks total over %d tasks, %.0fs wall"
          % (len(PREDICATES) * 8 * 7 + 8, total_fits, len(results),
             time.time() - t0))
    print("[law] one pass, one verdict; the sampling rule and the predicate")
    print("      vocabulary were declared before the run; the scorer is")
    print("      external; 0 LLM calls.")
    return results


def main():
    flags = [a for a in sys.argv[1:] if a in ("--probe", "--fresh")]
    if not flags:
        flags = ["--probe", "--fresh"]
    print("=" * 74)
    print("MORTAR / ARC AGI-2 -- PREDICATED RULES (M13 qualified by relation")
    print("records).  0 LLM calls; deterministic; declared vocabulary and")
    print("sampling rules; external scoring; abstention first-class.")
    print("=" * 74)
    for f in flags:
        if f == "--probe":
            probe()
        else:
            run_fresh()
    print()
    print("[law] no rule for an unexplained pair = honest abstention; the")
    print("      disposal law is unchanged -- partial recurrence is reported,")
    print("      never upgraded; eval splits were never touched by a solver.")


if __name__ == "__main__":
    main()
