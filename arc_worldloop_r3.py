"""MORTAR / ARC lane -- THE WORLD-LOOP r3: PERIODIC SCOPES (temporal binding).

THE QUESTION (the owner's law, 2026-12-09): "everything is learning the time
domain of the patterns.  like in the ark."  r2's acts are bound by WHAT an
object is (signature scopes); r3 asks whether binding also needs WHEN/WHERE
on an axis -- whether ARC's grids have CLOCKS: a pattern repeating every k
columns/rows is a clock on the column/row axis, and an act that holds only
inside that clock is a clock-scoped act.  The clock machinery is NOT new
code: it is temporal_binding.py's wall -- the same machinery that reproduces
the seal gym's dividend clocks -- run on the index axis.

r2's verdict (23ecc9f): 1/20 (aabf363d solved), 19 honest abstentions, in
three named failure classes: added ink with no input source (no act can
produce it), partial bindings (5792cb4d, 99caaf76, f341894c -- the recolors
bind, the moves have no consistent destination), and crop-class canvas
laws.  r3 attacks exactly one of those: the partial bindings -- an act may
additionally be scoped to WHERE on the axis it applies ("objects of red at
columns = 0 (mod 3) BECAME yellow"), and move destinations may be PERIODIC
translations ("by (dr,dc) mod the grid's own period" -- the same move,
wrapping).  A clock cannot conjure ink, so the no-source tasks are declared
outside r3's reach up front and are reported, not retried.

THE r3 MACHINERY (r2 first, unchanged; clocks only where r2 abstained):

  1. the r2 path runs FIRST, imported and untouched: when r2 binds a body
     r3 adds nothing to it -- aabf363d's solve must reproduce identically
     (the no-regression constraint, checked per task and re-scored).
  2. only on an r2 abstention does r3 attempt clock-scoped binding:
     signature scopes x CLOCK scopes, the clocks DISCOVERED by the wall on
     the changed objects' own origins pooled across episodes (the
     act-occurrence axis), periods 2..extent//3 (the wall's declared index
     grammar), a clock eligible only when its events concentrate on it
     (wall survival strictly above chance).
  3. BINDING LAW (M13, force unchanged): a clock-scoped act
     (scope, form, params, clock) survives only if EVERY object instance
     carrying the scope AND covered by the clock proposes the same
     (form, params); an instance covered by the clock that was KEPT blocks
     the act (a schedule may not explain away an unchanged object); every
     changed instance must end up claimed; the body must reproduce EVERY
     train episode EXACTLY (direct re-verification, no memo).  Two declared
     deterministic attempt orders (columns-first, rows-first); a body that
     fails M13 is dropped, the task stays an honest abstention.
  4. scoring: unchanged discipline -- the test INPUT is read for the
     applicability gate and the projection only (>= 1 act must fire);
     the external scorer (arc_solve.score) runs last and is the only place
     truth appears; projections are SIMULATED; 0 LLM calls.

HONEST EXPECTATIONS, stated before the run: maybe +0.  The moves in the
three partial-binding tasks look like color flowing along an ordered CHAIN
(a path through the grid), not like row/column stripes -- an axis-clock may
simply have nothing to say.  "ARC patterns are not calendar-like on the
grid axes" is a real wall result and is the expected headline.

REGRESSION: none by construction -- r3's fallback fires only where r2
found no body, so aabf363d (r2's one solve) rides the identical r2 code
path; the run re-scores it and prints the proof.  arc_worldloop.py and
arc_worldloop_r2.py are imported, never edited.

Run:  python arc_worldloop_r3.py
"""
import time

import arc_worldloop
import arc_worldloop_r2 as r2
import arc_loader
import temporal_binding as tb
from arc_worldloop import BASELINES, LoopLedger, agi2_cohort, arc1_cohort, \
    score_two
from arc_loader import grid_dims

# the declared clock grammar (the wall's index axis, grid extents)
MAX_CLOCK_PERIOD_FRACTION = 3     # periods 2..extent//3 (>= 3 periods visible)


# ---------------------------------------------------------------------------
# instances: r2's matcher + the wrap (periodic-translation) destination
# ---------------------------------------------------------------------------
def _instances_r3(pairs, seg):
    """-> (per_pair instances, unexplained_total, canvas_law, wrap_added).
    r2's _pair_instances runs unchanged; a SHIFT/SHIFT_PAINT destination
    ("by",(dr,dc)) additionally proposes its periodic translation
    ("wrap",((dr)%H,(dc)%W)) whenever the wrap differs -- and only under a
    same-canvas pair (wrap semantics need the grid's own period)."""
    per_pair, unexplained = [], 0
    dims_i, dims_o = set(), set()
    wrap_added = 0
    for i, p in enumerate(pairs):
        inst, unexp, di, do = r2._pair_instances(p, seg)
        unexplained += unexp
        dims_i.add(di)
        dims_o.add(do)
        same = di == do
        for x in inst.values():
            for form in ("SHIFT", "SHIFT_PAINT"):
                ps = x["cands"].get(form)
                if not ps or not same:
                    continue
                H, W = di
                for d in list(ps):
                    dest, m = d
                    if dest[0] != "by":
                        continue
                    w = ("wrap", (dest[1][0] % H, dest[1][1] % W))
                    if w != dest:
                        ps.add((w, m))
                        wrap_added += 1
        per_pair.append(inst)
    if dims_o == dims_i:
        law = "same"
    elif len(dims_o) == 1:
        law = ("fixed", next(iter(dims_o)))
    else:
        law = None
    return per_pair, unexplained, law, wrap_added


def _changed_instances(per_pair):
    """-> [(pair_idx, obj_idx, inst)] for instances that propose acts."""
    out = []
    for i, inst in enumerate(per_pair):
        for j, x in inst.items():
            if x["cands"]:
                out.append((i, j, x))
    return out


def _kept_origins(per_pair):
    """-> [(pair_idx, obj_idx, origin)] for KEPT instances (empty cands)."""
    out = []
    for i, inst in enumerate(per_pair):
        for j, x in inst.items():
            if not x["cands"]:
                out.append((i, j, (x["obj"]["r0"], x["obj"]["c0"])))
    return out


# ---------------------------------------------------------------------------
# the wall, on the grid axes
# ---------------------------------------------------------------------------
def grid_axis_extent(pairs):
    hi = max(max(grid_dims(p["input"])) for p in pairs)
    return hi


def occurrence_clocks(pairs, per_pair, seg):
    """Act-occurrence clocks: the changed objects' origins pooled across
    episodes, per axis, through the wall's discovery.  -> (col_clocks,
    row_clocks, report).  A clock is eligible for scoping only when its
    events concentrate on it (wall survival strictly above chance)."""
    changed = _changed_instances(per_pair)
    cols = sorted({x["obj"]["c0"] for _i, _j, x in changed})
    rows = sorted({x["obj"]["r0"] for _i, _j, x in changed})
    pmax = max(2, grid_axis_extent(pairs) // MAX_CLOCK_PERIOD_FRACTION)
    out, rep = {}, {"n_changed_objects": len(changed),
                    "max_period": pmax, "axes": {}}
    for axis, positions in (("col", cols), ("row", rows)):
        cands = tb.discover_clocks(positions, axis="index", max_period=pmax,
                                   top=50)
        eligible = [c for c in cands if c.survival > c.chance]
        rep["axes"][axis] = {
            "n_event_positions": len(positions),
            "positions": positions,
            "n_discovered": len(cands),
            "discovered": [{"period": c.period, "phases": list(c.phases),
                            "survival": round(c.survival, 3),
                            "chance": round(c.chance, 3)}
                           for c in cands[:3]],
            "n_eligible": len(eligible),
        }
        # declared binding order: tighter period first, lower phase first
        eligible.sort(key=lambda c: (c.period, c.phases))
        for c in eligible:
            c.grid_axis = axis
        out[axis] = eligible
    return out["col"], out["row"], rep


def cell_clocks(pairs):
    """The grids' own clocks, cell grain: columns/rows where the input and
    output differ, pooled across episodes, through the wall's discovery.
    This is the 'are ARC grids calendar-like' measurement."""
    cols, rows = [], []
    for p in pairs:
        gi, go = p["input"], p["output"]
        for r in range(min(len(gi), len(go))):
            for c in range(min(len(gi[0]), len(go[0]))):
                if gi[r][c] != go[r][c]:
                    cols.append(c)
                    rows.append(r)
    pmax = max(2, grid_axis_extent(pairs) // MAX_CLOCK_PERIOD_FRACTION)
    rep = {"n_changed_cells": len(cols), "axes": {}}
    for axis, positions in (("col", cols), ("row", rows)):
        cands = tb.discover_clocks(positions, axis="index", max_period=pmax,
                                   top=50) if positions else []
        # a clock whose phases cover the whole axis (chance 1.0) is no
        # schedule at all -- the report wants the most concentrated one
        informative = [c for c in cands if c.chance < 1.0]
        best = informative[0] if informative else None
        rep["axes"][axis] = {
            "n_event_positions": len(positions),
            "best": None if best is None else
                    {"period": best.period, "phases": list(best.phases),
                     "survival": round(best.survival, 3),
                     "chance": round(best.chance, 3),
                     "verdict": tb._verdict(best.survival, best.chance)},
        }
    return rep


# ---------------------------------------------------------------------------
# clock-scoped binding (M13 at (scope, clock) grain)
# ---------------------------------------------------------------------------
class R3Act:
    """One clock-scoped act: r2's (scope, form, params) + the wall clock."""

    def __init__(self, scope, form, params, clock, instances=0):
        self.scope, self.form, self.params = scope, form, params
        self.clock = clock
        self.instances = instances

    def key(self):
        return (self.scope, self.form, self.params, self.clock.key())

    def words(self):
        return "%s within %s %s" % (r2._scope_words(self.scope),
                                    self.clock.words(), _form_words(self))


def _form_words(a):
    p = a.params
    if a.form == "REMOVED":
        return "-- REMOVED"
    if a.form == "PAINT":
        return "-- BECAME %s" % r2._cword(p)
    if a.form in ("SHIFT", "SHIFT_PAINT"):
        dest, m = p
        col = "" if a.form == "SHIFT" else " and BECAME %s" % r2._cword(m)
        return "-- MOVED %s%s" % (_dword_r3(dest), col)
    if a.form == "REPLACED":
        _h, _w, rel, m = p
        return "-- REPLACED by the %dx%d mask in %s" % (_h, _w, r2._cword(m))
    dest, m = p
    return "-- COPIED to %s in %s" % (_dword_r3(dest), r2._cword(m))


def _dword_r3(d):
    if d[0] == "wrap":
        return "by the periodic translation (%+d,%+d) (mod the grid)" % d[1]
    return r2._dword(d)


def _clock_covers_obj(clock, o):
    """A col-axis clock tests the object's column; a row-axis clock its
    row (the axes are 1-D; a 2-D scope is the conjunction of two clocks,
    which the declared grammar does not mix in one act)."""
    pos = o["c0"] if getattr(clock, "grid_axis", "col") == "col" else o["r0"]
    return clock.covers(pos)


def _common_cands(cands_list):
    """The (form, params) every candidate set proposes -- most preferred
    form first (r2's FORM_PRIORITY), lowest repr(params) inside it."""
    for form in sorted(cands_list[0], key=lambda f: r2.FORM_PRIORITY[f]):
        if not all(form in c for c in cands_list):
            continue
        inter = set.intersection(*(c[form] for c in cands_list))
        if inter:
            return form, sorted(inter, key=repr)[0]
    return None


def _bind_scope(scope, changed, kept, clocks):
    """Greedy first-fit set cover of one scope's changed instances by
    clock-scoped acts.  kept = the (pair, obj, origin) entries of THIS
    scope's KEPT instances (blocking).  -> (acts, uncovered); uncovered
    nonempty means the scope did not bind (reported, never smoothed)."""
    remaining = list(range(len(changed)))
    kept_objs = [{"r0": o[0], "c0": o[1]} for _pi, _ji, o in kept]
    acts = []
    for clock in clocks:
        cov = [i for i in remaining
               if _clock_covers_obj(clock, changed[i][2]["obj"])]
        if not cov:
            continue
        if any(_clock_covers_obj(clock, ko) for ko in kept_objs):
            continue
        common = _common_cands([changed[i][2]["cands"] for i in cov])
        if common is None:
            continue
        form, params = common
        acts.append(R3Act(scope, form, params, clock, instances=len(cov)))
        remaining = [i for i in remaining if i not in cov]
        if not remaining:
            return acts, []
    return acts, [changed[i] for i in remaining]


def bind_clock_body(pairs, seg, order=("col", "row")):
    """-> (body|None, report).  Deterministic: derive instances, discover
    the occurrence clocks, bind each scope in r2's SCOPE_PRIORITY order
    (most specific claims first), M13-verify the assembled body."""
    per_pair, unexplained, law, wrap_added = _instances_r3(pairs, seg)
    rep = {"seg": seg, "law": law, "unexplained": unexplained,
           "wrap_dests_added": wrap_added, "n_instances":
               sum(len(i) for i in per_pair)}
    if law is None:
        rep["why"] = ("canvas law unavailable (crop/generate-class) -- "
                      "outside the act vocabulary, unchanged from r2")
        return None, rep
    col_clocks, row_clocks, orep = occurrence_clocks(pairs, per_pair, seg)
    rep["occurrence_clocks"] = orep
    clocks = []
    for axis, lst in ((order[0], {"col": col_clocks, "row": row_clocks}[order[0]]),
                      (order[1], {"col": col_clocks, "row": row_clocks}[order[1]])):
        clocks.extend(lst)
    if not clocks:
        rep["why"] = ("no eligible occurrence clock: the changed objects' "
                      "positions hold no schedule above chance on either "
                      "axis -- nothing to scope with")
        return None, rep
    changed = _changed_instances(per_pair)
    kept = _kept_origins(per_pair)
    # every instance carries its scope keyset with it (r2 recorded keys)
    by_scope = {}
    for pi, ji, x in changed:
        for k in x["obj"]["keys"]:
            by_scope.setdefault(k, []).append((pi, ji, x))
    kept_by_scope = {}
    for i, inst in enumerate(per_pair):
        for j, x in inst.items():
            if not x["cands"]:
                for k in x["obj"]["keys"]:
                    kept_by_scope.setdefault(k, []).append(
                        (i, j, (x["obj"]["r0"], x["obj"]["c0"])))
    acts, failed_scopes = [], []
    covered = set()
    for scope in sorted(by_scope, key=lambda s: r2.SCOPE_PRIORITY[s[0]]):
        lst = [(pi, ji, x) for pi, ji, x in by_scope[scope]
               if (pi, ji) not in covered]
        if not lst:
            continue
        kk = [(pi, ji, o) for pi, ji, o in kept_by_scope.get(scope, [])]
        bound, unc = _bind_scope(scope, lst, kk, clocks)
        if unc:
            failed_scopes.append((scope, len(unc)))
            continue
        for a in bound:
            acts.append(a)
        covered |= {(pi, ji) for pi, ji, _x in lst}
    missed = [(pi, ji) for pi, ji, _x in changed if (pi, ji) not in covered]
    rep["failed_scopes"] = ["%s (%d uncovered)" % (r2._scope_words(s), n)
                            for s, n in failed_scopes[:5]]
    rep["n_failed_scopes"] = len(failed_scopes)
    if missed or failed_scopes:
        rep["why"] = (
            "clock scoping did not bind: %d changed instance(s) uncovered "
            "across %d scope class(es) -- the acts hold on no axis schedule"
            % (len(missed), len(failed_scopes)))
        return None, rep
    body = {"seg": seg, "law": law, "acts": acts, "mode": "clock-scoped"}
    if not _verify_r3(body, pairs):
        rep["why"] = ("clock-scoped acts assembled but the body did not "
                      "reproduce every episode exactly (M13 refusal)")
        return None, rep
    return body, rep


# ---------------------------------------------------------------------------
# application (r2's semantics + clocks + wrap destinations)
# ---------------------------------------------------------------------------
def _claim_objects_r3(objs, acts):
    """Exclusive claims: most specific scope wins, then the tighter clock,
    then form priority, then deterministic params.  COPIED stays additive."""
    excl = sorted((a for a in acts if a.form != "COPIED"),
                  key=lambda a: (r2.SCOPE_PRIORITY[a.scope[0]],
                                 a.clock.period, len(a.clock.phases),
                                 r2.FORM_PRIORITY[a.form], repr(a.params)))
    claims = {}
    for i, o in enumerate(objs):
        for a in excl:
            if a.scope in o["keyset"] and _clock_covers_obj(a.clock, o):
                claims[i] = a
                break
    return claims


def _verify_r3(body, pairs):
    for p in pairs:
        out, _n, _a = apply_body_r3(body, p["input"])
        if out != p["output"]:
            return False
    return True


def apply_body_r3(body, grid, gate=False):
    """-> (out|None, note, audit).  r2's _apply_body semantics; the deltas
    are clock-aware claims and the wrap destination.  None = the body
    cannot ground this grid (named)."""
    objs = r2._objects(grid, body["seg"])
    if not objs:
        return None, "no objects in the grid", {}
    claims = _claim_objects_r3(objs, body["acts"])
    audit = {"claims": {}, "anchors": {}, "acts_matched": {}}
    for a in body["acts"]:
        n = sum(1 for o in objs if a.scope in o["keyset"]
                and _clock_covers_obj(a.clock, o))
        audit["acts_matched"][a.words()] = n
    dims = grid_dims(grid)
    H, W = dims if body["law"] == "same" else body["law"][1]
    bg = r2._dominant(grid)
    if (H, W) == dims:
        out = [row[:] for row in grid]
    else:
        out = [[bg] * W for _ in range(H)]

    def anchor(sig):
        m = [o for o in objs if sig in o["keyset"]]
        if not m:
            return None
        return m[0]

    def color_of(m):
        if m[0] == "to":
            return m[1]
        if m[0] == "same":
            return None
        x = anchor(m[1])
        return x["color"] if x else None

    def paint(cells, r0, c0, color):
        for dr, dc in cells:
            r, c = r0 + dr, c0 + dc
            if 0 <= r < H and 0 <= c < W:
                out[r][c] = color

    if gate:
        fired = sum(n for n in audit["acts_matched"].values() if n)
        if not fired:
            return None, ("no bound act's scope+clock matches any object "
                          "in this grid -- the body cannot ground it"), audit
    for i, o in enumerate(objs):
        a = claims.get(i)
        if a is None:
            continue
        if a.form == "PAINT":
            continue
        for (r, c) in o["cells"]:
            if 0 <= r < H and 0 <= c < W:
                out[r][c] = bg
    for i, o in enumerate(objs):
        a = claims.get(i)
        if a is None:
            continue
        if a.form == "PAINT":
            col = color_of(a.params)
            if col is None:
                col = o["color"]
            paint(o["rel"], o["r0"], o["c0"], col)
        elif a.form in ("SHIFT", "SHIFT_PAINT"):
            dest, m = a.params
            if dest[0] == "by":
                r0, c0 = o["r0"] + dest[1][0], o["c0"] + dest[1][1]
            elif dest[0] == "wrap":
                r0, c0 = ((o["r0"] + dest[1][0]) % H,
                          (o["c0"] + dest[1][1]) % W)
            else:
                x = anchor(dest[1])
                if x is None:
                    return None, ("SHIFT anchor %s absent"
                                  % r2._sigword(dest[1])), audit
                r0, c0 = x["r0"], x["c0"]
            col = color_of(m) if a.form == "SHIFT_PAINT" else o["color"]
            if col is None:
                col = o["color"]
            paint(o["rel"], r0, c0, col)
        elif a.form == "REPLACED":
            _h, _w, rel, m = a.params
            col = color_of(m)
            if col is None:
                col = o["color"]
            paint(rel, o["r0"], o["c0"], col)
    for a in body["acts"]:
        if a.form != "COPIED":
            continue
        dest, m = a.params
        for o in objs:
            if a.scope not in o["keyset"]:
                continue
            if not _clock_covers_obj(a.clock, o):
                continue
            if dest[0] == "abs":
                r0, c0 = dest[1]
            elif dest[0] == "wrap":
                r0, c0 = ((o["r0"] + dest[1][0]) % H,
                          (o["c0"] + dest[1][1]) % W)
            elif dest[0] == "rel":
                x = anchor(dest[1][0])
                if x is None:
                    return None, "COPIED anchor absent", audit
                r0, c0 = x["r0"] + dest[1][1][0], x["c0"] + dest[1][1][1]
            else:
                continue
            col = color_of(m)
            if col is None:
                col = o["color"]
            paint(o["rel"], r0, c0, col)
    return out, "body applied (%d clock-scoped acts)" % len(body["acts"]), audit


# ---------------------------------------------------------------------------
# one task through the r3 loop
# ---------------------------------------------------------------------------
def run_task_r3(tid, loader):
    task = loader(tid)
    pairs = task["train"]
    t0 = time.time()
    led = LoopLedger(tid, pairs)
    order_ok, n_eps = led.check_order()

    # 1. the r2 path, imported and untouched
    r2r = r2.run_task_r2(tid, loader)
    result = {"tid": tid, "r2": r2r, "n_pairs": len(pairs),
              "n_episodes": n_eps, "order_ok": order_ok,
              "change_classes": dict(led.change_classes()),
              "cell_clocks": cell_clocks(pairs),
              "r3_attempted": False, "r3_body": None, "r3_rep": None,
              "headline": r2r["headline"], "slots": r2r["slots"],
              "projections": r2r["projections"], "secs": time.time() - t0}
    if r2r["bodies"]:
        result["why_not_attempted"] = (
            "r2 bound a body -- the r2 path is preserved untouched "
            "(no-regression law); r3 adds nothing to a bound body")
        return result

    # 2. the clock-scoped fallback, both declared attempt orders
    result["r3_attempted"] = True
    attempts = []
    for seg in r2.SEGS:
        for order in (("col", "row"), ("row", "col")):
            body, rep = bind_clock_body(pairs, seg, order=order)
            attempts.append((seg, order, body, rep))
            if body:
                break
        if body:
            break
    result["r3_attempts"] = [
        {"seg": s, "order": "+".join(o),
         "bound": bool(b),
         "why": rp.get("why"),
         "occurrence_clocks": rp.get("occurrence_clocks"),
         "wrap_dests_added": rp.get("wrap_dests_added"),
         "n_instances": rp.get("n_instances"),
         "law": str(rp.get("law")),
         "failed_scopes": rp.get("failed_scopes")}
        for s, o, b, rp in attempts]
    if not any(b for _s, _o, b, _rp in attempts):
        result["r3_rep"] = attempts[-1][3] if attempts else None
        result["why_not_attempted"] = "clock-scoped binding did not bind"
        return result
    seg, order, body, rep = next((s, o, b, rp) for s, o, b, rp in attempts
                                 if b)
    result["r3_body"], result["r3_rep"] = body, rep
    test_in = task["test"][0]["input"]
    pred, note, audit = apply_body_r3(body, test_in, gate=True)
    projections = [(None, note, "SIMULATED")] if pred is None \
        else [(pred, note, "SIMULATED")]
    result["r3_audit"] = audit
    headline, slots = score_two(task, projections)
    result["headline"], result["slots"] = headline, slots
    result["projections"] = projections
    result["secs"] = time.time() - t0
    return result


# ---------------------------------------------------------------------------
# the run -- the SAME 20 tasks, r2 baselines re-measured live
# ---------------------------------------------------------------------------
def _fmt_clock_line(rep):
    axes = rep["axes"]
    parts = []
    for axis in ("col", "row"):
        a = axes[axis]
        if a["best"] is None:
            parts.append("%s: no events" % axis)
        else:
            b = a["best"]
            parts.append("%s: best clock pos%%%d in %s survival %.2f vs "
                         "chance %.2f (%s)"
                         % (axis, b["period"], b["phases"], b["survival"],
                            b["chance"], b["verdict"]))
    return "; ".join(parts)


def run_cohort_r3(title, ids, loader):
    print()
    print("-" * 74)
    print("%s  (r2 baseline %s)" % (title, "1/10 (arc_worldloop_r2, "
                                             "23ecc9f)" if "ARC-1" in title
                                    else "0/10 (arc_worldloop_r2, 23ecc9f)"))
    print("-" * 74)
    results = []
    for tid in ids:
        r = run_task_r3(tid, loader)
        results.append(r)
        print()
        print("task %s   (%d train pairs -> %d episodes; order law %s; "
              "change records %s)" % (
                  tid, r["n_pairs"], r["n_episodes"],
                  "HOLDS" if r["order_ok"] else "VIOLATED",
                  r["change_classes"]))
        print("  grid clocks (cell grain, the wall): %s"
              % _fmt_clock_line(r["cell_clocks"]))
        r2r = r["r2"]
        if r2r["bodies"]:
            print("  r2 path: BOUND (%d act(s)) -- r3 adds nothing "
                  "(no-regression law)" % len(r2r["bodies"][0][0]["acts"]))
        else:
            print("  r2 path: no body (%s)"
                  % (r2r["segs"][-1][2].get("why") or "no verified body"))
        if not r["r3_attempted"]:
            print("  r3 fallback: not attempted -- %s" % r["why_not_attempted"])
        else:
            for at in r["r3_attempts"]:
                oc = at.get("occurrence_clocks") or {}
                det = "; ".join(
                    "%s: %d eligible occurrence clock(s) of %d discovered"
                    % (axis, oc.get("axes", {}).get(axis, {}).get("n_eligible", 0),
                       oc.get("axes", {}).get(axis, {}).get("n_discovered", 0))
                    for axis in ("col", "row")) if oc else "n/a"
                why = at.get("why") or ""
                if len(why) > 220:
                    why = why[:220] + "..."
                print("  r3 attempt [seg %s, %s-first]: %s -- %s | %s"
                      % (at["seg"], at["order"],
                         "BOUND" if at["bound"] else "no body",
                         why, det))
                if at.get("wrap_dests_added"):
                    print("     periodic-translation destinations proposed: "
                          "%d" % at["wrap_dests_added"])
        if r["r3_body"]:
            a = r["r3_body"]
            print("  r3 BODY [seg %s, canvas %s]: %d clock-scoped act(s) "
                  "(M13: reproduced all %d episodes, re-verified direct)"
                  % (a["seg"], a["law"], len(a["acts"]), r["n_pairs"]))
            for act in a["acts"][:12]:
                print("    - %s   [%d train instances]"
                      % (act.words(), act.instances))
            if len(a["acts"]) > 12:
                print("    - ... %d more" % (len(a["acts"]) - 12))
        for i, (g, note, label) in enumerate(r["projections"], 1):
            print("  projection %d [%s]: %s" % (
                i, label, "grid %sx%s projected" % (len(g), len(g[0]))
                if g else note))
        if len(r["projections"]) < 2:
            print("  projection 2: no distinct runner-up -- slot left "
                  "honestly empty")
        for i, (v, why, _p) in enumerate(r["slots"], 1):
            print("  slot %d VERDICT: %s -- %s" % (i, v.upper(), why))
        delta = "same" if r["headline"] == r2r["headline"] else \
            "CHANGED %s -> %s" % (r2r["headline"].upper(),
                                  r["headline"].upper())
        print("  HEADLINE: %s   (r2: %s; delta: %s)   (%.1fs)"
              % (r["headline"].upper(), r2r["headline"].upper(), delta,
                 r["secs"]))
    solved = sum(1 for r in results if r["headline"] == "solved")
    print()
    print("COHORT SCORE: %d/%d solved  (r2: %d/%d)" % (
        solved, len(results),
        sum(1 for r in results if r["r2"]["headline"] == "solved"),
        len(results)))
    return results


def main():
    t0 = time.time()
    print("=" * 74)
    print("MORTAR / ARC -- THE WORLD-LOOP r3: PERIODIC SCOPES (temporal "
          "binding)")
    print("(the owner's law: a pattern is a shape with a schedule -- grids")
    print(" have clocks too; the wall's index axis scopes the r2 acts)")
    print("=" * 74)
    print("machinery:")
    print("  r2 path   : imported, untouched, runs FIRST -- a bound r2 body")
    print("              is final (the no-regression law)")
    print("  fallback  : clock-scoped acts (scope, form, params, clock)")
    print("  clocks    : temporal_binding.discover_clocks on the changed")
    print("              objects' origins (act-occurrence axis), periods")
    print("              2..extent//%d, eligible only when events concentrate"
              % MAX_CLOCK_PERIOD_FRACTION)
    print("  dest slot : by (dr,dc) | wrap (dr,dc) -- the periodic "
          "translation, mod the grid's own period")
    print("  binding   : M13 unchanged in force -- one act, every covered")
    print("              instance, every episode; a KEPT instance under the")
    print("              clock blocks its act; exact train reproduction")
    print("honesty    : test INPUT read for the gate/projection only; the")
    print("              external scorer runs last; SIMULATED projections;")
    print("              abstentions stay abstentions unless a clock "
          "GENUINELY binds")
    print()
    print("declared before the run: the fallback fires ONLY on r2 "
          "abstentions; two")
    print("deterministic attempt orders (columns-first, rows-first); a "
          "clock cannot")
    print("conjure ink, so the added-ink-no-source tasks are out of r3's "
          "reach and")
    print("are reported as such.  Honest expectation: maybe +0.")
    a_ids = arc1_cohort()
    b_ids = agi2_cohort()
    print()
    print("cohorts [MEASURED, deterministic -- identical to r1/r2]:")
    print("  ARC-1 seed-44 (wave-2 fresh sample): %s" % a_ids)
    print("  AGI-2 seed-45 (probe-2 cohort B)   : %s" % b_ids)

    a = run_cohort_r3("ARC-1 seed-44 (wave-2 fresh sample)", a_ids,
                      arc_loader.load_task)
    b = run_cohort_r3("AGI-2 seed-45 (probe-2 cohort B)", b_ids,
                      arc_worldloop.agi2_probes.load_agi2_task)

    print()
    print("=" * 74)
    print("r3 vs r2 -- the periodic-scope delta (and the no-regression proof)")
    print("=" * 74)
    allr = a + b
    r2_solved = [r["tid"] for r in allr if r["r2"]["headline"] == "solved"]
    r3_solved = [r["tid"] for r in allr if r["headline"] == "solved"]
    regress = [t for t in r2_solved if t not in r3_solved]
    improved = [t for t in r3_solved if t not in r2_solved]
    attempted = [r for r in allr if r["r3_attempted"]]
    bound = [r for r in attempted if r["r3_body"]]
    print("  r2 (re-measured live this run): %d/20 solved %s"
          % (len(r2_solved), r2_solved))
    print("  r3                            : %d/20 solved %s"
          % (len(r3_solved), r3_solved))
    print("  REGRESSION CHECK: tasks r2 solved and r3 did not: %s -> %s"
          % (r2_solved, "CLEAN (none)" if not regress else regress))
    print("  improvements: %s" % (improved or "none"))
    print("  fallback attempted on %d r2 abstentions; clock-scoped bodies "
          "bound in %d; the rest stayed honest abstentions"
          % (len(attempted), len(bound)))
    for tid in ("5792cb4d", "99caaf76", "f341894c"):
        r = next(x for x in allr if x["tid"] == tid)
        at = r["r3_attempts"][-1] if r["r3_attempts"] else {}
        print("    partial-binding %s: r2 %s -> r3 %s | %s"
              % (tid, r["r2"]["headline"], r["headline"],
                 at.get("why") or ("bound: %d act(s)"
                                   % len(r["r3_body"]["acts"]))
                 if r["r3_body"] else at.get("why") or "not attempted"))
    print()
    print("[law] the r2 path was imported, never edited, and re-scored "
          "live this run --")
    print("      its 1/20 is reproduced above verbatim.  The fallback "
          "fired only where r2")
    print("      abstained; every clock-scoped body faced the same M13 "
          "exact-reproduction")
    print("      law and the same external scorer, run last.  The test "
          "INPUT was read for")
    print("      the applicability gate and the projection only.  "
          "Projections SIMULATED.")
    print("      0 LLM calls.  %.1fs wall." % (time.time() - t0))
    return a, b


if __name__ == "__main__":
    main()
