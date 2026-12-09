"""MORTAR / ARC lane -- THE GRID ADAPTER (STEP 3).

Maps an ARC grid pair into Mortar's representation, and turns the train pairs
into change-observations that Mortar's discovery machinery can hypothesize a
rule from. NO LLM in the answer path -- everything here is deterministic
structure + recurrence.

Representation (the Mortar vocabulary over a grid):

  nouns       "cell r3c4"                 a cell as a first-class noun
              "shape1"                    a 4-connected same-color component
  states      "cell r3c4 is blue"         (cell, IS, <color>)
              "shape1 is a 3x2 orange rectangle at rows 2-4"
              (shape, IS, <color>-<h>x<w>-<size>); membership via PART_OF
  relations   ABOVE / BELOW / LEFT_OF / RIGHT_OF / ADJACENT_TO / INSIDE
              (shape-to-shape, cited by the cell pair that proves them)
  changes     BECAME  (cell r3c4 orange -> red)         -- recolor
              MOVED   (shape k moved by (dr,dc))        -- translation
              ADDED / REMOVED (cells/objects)
              CROPPED (output = the content's bounding box)

Discovery discipline (inherited from composition_discovery.py /
rule_discovery.py -- M13 recurrence law):
  - every change observation cites its pair and the grid cells that prove it
  - a rule is proposed ONLY if it recurs consistently across ALL train pairs
    (recurrence = len(train)); partial recurrence is reported, never upgraded
  - the hypothesis space is the adapter's own operator vocabulary:
    identity | dihedral(k) | recolor(map) | recolor+dihedral | crop_bbox
    [+ crop_bbox+dihedral, translate-with-placement only if honest]
  - STEP 5 (arc_draw.py): when the transform vocabulary fails, the search
    continues into the GENERATIVE DRAWING vocabulary (draw_line, connect,
    extend, symmetrize, spiral, component_recolor, surround, fill_rect,
    stamp, count_place) -- same law: one parameter set must reproduce EVERY
    train pair, else the operator is reported inconsistent, never upgraded
  - no rule found = honest NULL with the named gap.

Evidence classes used in reporting:
  observed  -- a per-pair change record (cites grid coordinates)
  derived   -- the rule, from cross-pair recurrence (cites every pair)
  inferred  -- the prediction (the rule applied to the test input; never
               checked against truth by the engine itself)
"""
import os
import sys
from collections import defaultdict

from arc_loader import (COLOR_NAMES, components, grid_dims, bbox, bbox_crop,
                        dihedral, DIHEDRAL_NAMES, color_remap, load_task)
import arc_draw

# ---------------------------------------------------------------------------
# Mortar operator vocabulary over ARC (adapter-owned semantics)
# ---------------------------------------------------------------------------
STATE_OPS = {"IS", "PART_OF", "AT"}
REL_OPS = {"ABOVE", "BELOW", "LEFT_OF", "RIGHT_OF", "ADJACENT_TO", "INSIDE"}
CHANGE_OPS = {"BECAME", "MOVED", "ADDED", "REMOVED", "CROPPED", "KEPT"}


def color_name(v):
    return COLOR_NAMES.get(v, "color%s" % v)


# ---------------------------------------------------------------------------
# grid -> Mortar records
# ---------------------------------------------------------------------------
def grid_records(grid, tag):
    """One grid -> cell nouns, shape organs, relations.
    tag = 'pair<i>input' | 'pair<i>output' | 'testinput' (cited in evidence)."""
    recs = []
    h, w = grid_dims(grid)
    for r in range(h):
        for c in range(w):
            recs.append({
                "subject": "cell r%dc%d" % (r, c), "operator": "IS",
                "object": color_name(grid[r][c]),
                "evidence": "%s cell (%d,%d)" % (tag, r, c),
                "class": "observed"})
    shapes = components(grid)
    for i, s in enumerate(shapes, 1):
        name = "shape%d" % i
        recs.append({
            "subject": name, "operator": "IS",
            "object": "%s %dx%d (size %d) at rows %d-%d cols %d-%d" % (
                color_name(s["color"]), s["h"], s["w"], s["size"],
                s["r0"], s["r0"] + s["h"] - 1, s["c0"], s["c0"] + s["w"] - 1),
            "evidence": "%s cells %s" % (tag, s["cells"][:6]),
            "class": "observed"})
        for (r, c) in s["cells"]:
            recs.append({
                "subject": "cell r%dc%d" % (r, c), "operator": "PART_OF",
                "object": name,
                "evidence": "%s cell (%d,%d)" % (tag, r, c),
                "class": "observed"})
    # shape-to-shape relations: cited by the cells that prove them
    for i, a in enumerate(shapes):
        for j, b in enumerate(shapes):
            if i == j:
                continue
            rel = _relation(a, b)
            if rel:
                recs.append({
                    "subject": "shape%d" % (i + 1), "operator": rel,
                    "object": "shape%d" % (j + 1),
                    "evidence": "%s: shape%d cells %s vs shape%d cells %s" % (
                        tag, i + 1, a["cells"][:2], j + 1, b["cells"][:2]),
                    "class": "observed"})
    return recs


def _relation(a, b):
    """Cheap preposition between two components (a 'above' b etc.).
    INSIDE when b's bbox contains a's; ADJACENT_TO on a touching cell pair."""
    if (a["r0"] >= b["r0"] and a["c0"] >= b["c0"]
            and a["r0"] + a["h"] <= b["r0"] + b["h"]
            and a["c0"] + a["w"] <= b["c0"] + b["w"]):
        return "INSIDE"
    if a["r0"] + a["h"] <= b["r0"]:
        return "ABOVE"
    if b["r0"] + b["h"] <= a["r0"]:
        return "BELOW"
    if a["c0"] + a["w"] <= b["c0"]:
        return "LEFT_OF"
    if b["c0"] + b["w"] <= a["c0"]:
        return "RIGHT_OF"
    ac = set(a["cells"])
    for (r, c) in b["cells"]:
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (r + dr, c + dc) in ac:
                return "ADJACENT_TO"
    return None


# ---------------------------------------------------------------------------
# pair -> change observations (the things the rule must explain)
# ---------------------------------------------------------------------------
def pair_observations(in_g, out_g, pair_idx):
    """What changed: per-cell recolors, per-shape moves, adds/removes, crop.
    Every record cites the pair and the cells."""
    obs = []
    hi, wi = grid_dims(in_g)
    ho, wo = grid_dims(out_g)
    ptag = "pair%d" % pair_idx

    if (hi, wi) != (ho, wo):
        bb_in, bb_out = bbox(in_g), bbox(out_g)
        if bb_out and bb_in and bbox_crop(in_g) == bbox_crop(out_g) \
                or (bb_in == bb_out):
            pass  # dims differ: handled below via crop check
        obs.append({
            "subject": "grid", "operator": "CROPPED" if ho < hi or wo < wi
            else "RESIZED",
            "object": "%dx%d -> %dx%d" % (hi, wi, ho, wo),
            "evidence": "%s dims in=%dx%d out=%dx%d" % (ptag, hi, wi, ho, wo),
            "class": "observed"})

    if (hi, wi) == (ho, wo):
        recolors = defaultdict(int)  # (from,to) -> count
        moved_cells = []
        for r in range(hi):
            for c in range(wi):
                a, b = in_g[r][c], out_g[r][c]
                if a != b:
                    recolors[(a, b)] += 1
                    obs.append({
                        "subject": "cell r%dc%d" % (r, c), "operator": "BECAME",
                        "object": "%s -> %s" % (color_name(a), color_name(b)),
                        "evidence": "%s cell (%d,%d)" % (ptag, r, c),
                        "class": "observed"})
        in_shapes, out_shapes = components(in_g), components(out_g)
        sig = lambda s: (s["color"], tuple(sorted(
            (r - s["r0"], c - s["c0"]) for r, c in s["cells"])))
        out_by_sig = defaultdict(list)
        for s in out_shapes:
            out_by_sig[sig(s)].append(s)
        used = set()
        for i, s in enumerate(in_shapes):
            cand = out_by_sig.get(sig(s), [])
            delta = None
            for o in cand:
                d = (o["r0"] - s["r0"], o["c0"] - s["c0"])
                if (i, d) not in used:
                    delta, match = d, o
                    break
            if delta is None:
                obs.append({
                    "subject": "shape%d" % (i + 1), "operator": "REMOVED",
                    "object": color_name(s["color"]),
                    "evidence": "%s in-shape%d cells %s has no output match"
                                % (ptag, i + 1, s["cells"][:4]),
                    "class": "observed"})
            else:
                used.add((i, delta))
                if delta != (0, 0):
                    obs.append({
                        "subject": "shape%d" % (i + 1), "operator": "MOVED",
                        "object": "by (%+d,%+d)" % delta,
                        "evidence": "%s in-shape%d at (%d,%d) == out at (%d,%d)"
                                    % (ptag, i + 1, s["r0"], s["c0"],
                                       match["r0"], match["c0"]),
                        "class": "observed"})
        # unmatched output shapes = added
        in_sigs = {sig(s) for s in in_shapes}
        for i, s in enumerate(out_shapes):
            if sig(s) not in in_sigs:
                obs.append({
                    "subject": "shape%d" % (i + 1), "operator": "ADDED",
                    "object": color_name(s["color"]),
                    "evidence": "%s out-shape%d cells %s has no input match"
                                % (ptag, i + 1, s["cells"][:4]),
                    "class": "observed"})
    return obs


# ---------------------------------------------------------------------------
# rule hypothesis space -- recurrence across ALL train pairs (M13 law)
# ---------------------------------------------------------------------------
RULE_KINDS = ("identity", "dihedral", "recolor", "recolor+dihedral",
              "crop_bbox", "crop_bbox+dihedral")


def _try_rule(kind, pairs):
    """-> rule dict if `kind` explains EVERY pair, else None.
    Global consistency: one parameter set for the whole task (recurrence over
    all pairs), not a per-pair fit."""
    if kind == "identity":
        if all(p["input"] == p["output"] for p in pairs):
            return {"kind": "identity", "words": "output is the input, unchanged",
                    "evidence": ["pair%d grids equal" % i
                                 for i in range(len(pairs))]}
        return None
    if kind == "dihedral":
        for k in range(8):
            if all(dihedral(p["input"], k) == p["output"] for p in pairs):
                return {"kind": "dihedral", "k": k,
                        "words": "output = input %s" % DIHEDRAL_NAMES[k],
                        "evidence": ["pair%d = %s" % (i, DIHEDRAL_NAMES[k])
                                     for i in range(len(pairs))]}
        return None
    if kind == "recolor":
        m = color_remap(pairs[0]["input"], pairs[0]["output"])
        if m is None:
            return None
        for p in pairs[1:]:
            m2 = color_remap(p["input"], p["output"])
            if m2 is None or m2 != m:
                return None
        words = "; ".join("%s -> %s" % (color_name(a), color_name(b))
                          for a, b in sorted(m.items()) if a != b)
        return {"kind": "recolor", "map": m,
                "words": "recolor: %s (all else kept)" % (words or "identity"),
                "evidence": ["pair%d consistent map" % i
                             for i in range(len(pairs))]}
    if kind == "recolor+dihedral":
        for k in range(8):
            m = color_remap(dihedral(pairs[0]["input"], k), pairs[0]["output"])
            if m is None:
                continue
            ok = True
            for p in pairs[1:]:
                m2 = color_remap(dihedral(p["input"], k), p["output"])
                if m2 is None or m2 != m:
                    ok = False
                    break
            if ok:
                words = "; ".join("%s -> %s" % (color_name(a), color_name(b))
                                  for a, b in sorted(m.items()) if a != b)
                return {"kind": "recolor+dihedral", "k": k, "map": m,
                        "words": "output = %s of input, then recolor %s" % (
                            DIHEDRAL_NAMES[k], words or "(none)"),
                        "evidence": ["pair%d = %s + consistent map" % (
                            i, DIHEDRAL_NAMES[k]) for i in range(len(pairs))]}
        return None
    if kind == "crop_bbox":
        if all(bbox_crop(p["input"]) == p["output"] for p in pairs):
            return {"kind": "crop_bbox",
                    "words": "output = the input's nonzero content, cropped to "
                             "its bounding box",
                    "evidence": ["pair%d bbox crop == output" % i
                                 for i in range(len(pairs))]}
        return None
    if kind == "crop_bbox+dihedral":
        for k in range(8):
            if all(bbox_crop(dihedral(p["input"], k)) == p["output"]
                   for p in pairs):
                return {"kind": "crop_bbox+dihedral", "k": k,
                        "words": "output = %s of the input, cropped to its "
                                 "content bounding box" % DIHEDRAL_NAMES[k],
                        "evidence": ["pair%d bbox(%s) == output" % (
                            i, DIHEDRAL_NAMES[k]) for i in range(len(pairs))]}
        return None
    raise ValueError("unknown rule kind %r" % kind)


def hypothesize_rule(pairs):
    """The honest hypothesis pass. Returns a report dict; rule=None means the
    vocabulary could not explain the pairs (named gap, never a guess).
    Transform vocabulary first (simplest), generative drawing vocabulary
    second (STEP 5); a drawing rule survives only under the same M13 law."""
    consistent, recurrence = [], {}
    for kind in RULE_KINDS:
        r = _try_rule(kind, pairs)
        recurrence[kind] = "all %d pairs" % len(pairs) if r else "no"
        if r:
            consistent.append(r)
    rule = consistent[0] if consistent else None
    draw_tried = []
    if rule is None:
        draw_rule, draw_tried = arc_draw.discover_draw_rule(pairs)
        if draw_rule is not None:
            rule = draw_rule
            consistent.append(draw_rule)
            recurrence["draw:" + draw_rule["op"]] = \
                "all %d pairs" % len(pairs)
    gap = None
    if rule is None:
        n_draw = len(draw_tried)
        gap = ("no rule in the adapter + drawing vocabulary explains all %d "
               "train pairs (representation gap: %d drawing-operator settings "
               "searched -- %s -- none reproduced every pair)" % (
                   len(pairs), n_draw,
                   ", ".join(sorted({t["op"] for t in draw_tried}))))
    return {"rule": rule, "all_consistent": [r["kind"] for r in consistent],
            "recurrence": recurrence, "draw_tried": draw_tried, "gap": gap}


def apply_rule(rule, grid):
    """Apply a hypothesized rule to a held-out input. Returns (grid, note)."""
    if rule is None:
        return None, "no rule: no prediction made (honest abstention)"
    k = rule.get("kind")
    if k == "draw":
        out = arc_draw.apply_draw_rule(rule, grid)
        if out is None:
            return None, ("rule found on train but its precondition failed on "
                          "the test input -- no prediction (honest abstention)")
        return out, ("%s applied (same ground() that passed recurrence on all "
                     "train pairs)" % rule["op"])
    if k == "identity":
        return [row[:] for row in grid], "identity applied"
    if k == "dihedral":
        return dihedral(grid, rule["k"]), "%s applied" % DIHEDRAL_NAMES[rule["k"]]
    if k == "recolor":
        return [[rule["map"].get(v, v) for v in row] for row in grid], \
            "recolor map applied"
    if k == "recolor+dihedral":
        t = dihedral(grid, rule["k"])
        return [[rule["map"].get(v, v) for v in row] for row in t], \
            "%s then recolor applied" % DIHEDRAL_NAMES[rule["k"]]
    if k == "crop_bbox":
        return bbox_crop(grid), "bbox crop applied"
    if k == "crop_bbox+dihedral":
        return bbox_crop(dihedral(grid, rule["k"])), \
            "%s then bbox crop applied" % DIHEDRAL_NAMES[rule["k"]]
    raise ValueError(k)


# ---------------------------------------------------------------------------
# the full pipeline for one task (STEP 4 runs this)
# ---------------------------------------------------------------------------
def solve_task(task):
    """grids -> records -> change observations -> rule hypothesis -> predict
    the test output. Scoring happens OUTSIDE the engine (in arc_solve)."""
    tid = task["task_id"]
    report = {"task_id": tid, "n_train": len(task["train"]),
              "records": 0, "observations": [], "rule": None}

    # 1. representation: cells/shapes/relations for every train grid
    for i, pair in enumerate(task["train"]):
        report["records"] += len(grid_records(pair["input"], "pair%dinput" % i))
        report["records"] += len(grid_records(pair["output"], "pair%doutput" % i))
    # 2. change observations per pair (what the rule must explain)
    for i, pair in enumerate(task["train"]):
        report["observations"].extend(pair_observations(pair["input"],
                                                        pair["output"], i))
    # 3. rule hypothesis by cross-pair recurrence (M13 law)
    hyp = hypothesize_rule(task["train"])
    report.update({k: hyp[k] for k in ("rule", "all_consistent", "recurrence",
                                       "gap", "draw_tried")})
    # 4. prediction on the test input (inferred; never self-graded here)
    test_in = task["test"][0]["input"]
    pred, note = apply_rule(report["rule"], test_in)
    report["prediction"] = pred
    report["prediction_note"] = note
    report["test_dims"] = (grid_dims(test_in), grid_dims(pred) if pred else None)
    return report


def describe(report):
    """One-line human rule description for the report."""
    if report["rule"]:
        return report["rule"]["words"]
    return "NO RULE: " + (report["gap"] or "")


if __name__ == "__main__":
    tid = sys.argv[1] if len(sys.argv) > 1 else "007bbfb7"
    t = load_task(tid)
    r = solve_task(t)
    print("task %s  records=%d  observations=%d" % (
        tid, r["records"], len(r["observations"])))
    print("recurrence:", r["recurrence"])
    print("consistent rules:", r["all_consistent"])
    print("RULE:", describe(r))
    print("prediction:", r["prediction_note"])
