"""MORTAR / ARC lane -- ARC-AGI-1 loader and the 400-task survey (STEP 2).

Data: the public ARC-AGI-1 training set (400 tasks) at
  data/arc_training/<task_id>.json   -- {"train": [{"input","output"}...],
                                         "test":  [{"input","output"...}]}
and the disjoint public evaluating set (400 tasks) at data/arc_eval/ --
select with split="evaluating"; default split is "training" everywhere.
Grids are lists of lists of ints 0-9 (10 colors, 0 = black/empty).

Loader contract:
  load_task(name)      -> Task dict, validated (no mutation, no invention)
  grid_stats(grid)     -> cheap deterministic facts (dims, colors, objects)
  survey()             -> honest classification of all 400 training tasks by
                          CHEAP CHECKS ONLY: identity / color remap / geometric
                          (dihedral + translate) / both / structural / other.
                          Anything the cheap checks cannot explain is 'other' --
                          the survey never upgrades a guess to a classification.

Honesty laws carried over from records.py / composition_discovery.py:
  - a claim cites the check that produced it (evidence class is recorded)
  - UNKNOWN/'other' is a first-class answer, never silently upgraded
  - no RNG in classification; the only RNG is the declared task-sample seed.

Run:  python arc_loader.py            # the survey
      python arc_loader.py --task 007bbfb7   # one task, verbose
"""
import json
import glob
import os
import random
import sys
from collections import Counter, defaultdict

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data",
                        "arc_training")
# Split law: training and evaluating are DISJOINT held-out sets from the same
# public fchollet/ARC-AGI source. The split is sacred -- eval is touched only
# by the loader and the survey, never by a solver and never by tuning
# (held-out truth is never self-graded; the hidden competition set grades).
SPLIT_DIRS = {
    "training": DATA_DIR,
    "evaluating": os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "data", "arc_eval"),
}
DEFAULT_SPLIT = "training"

COLOR_NAMES = {0: "black", 1: "blue", 2: "red", 3: "green", 4: "yellow",
               5: "grey", 6: "magenta", 7: "orange", 8: "cyan", 9: "brown"}


# ---------------------------------------------------------------------------
# core grid helpers (deterministic, no mutation)
# ---------------------------------------------------------------------------
def grid_dims(g):
    return (len(g), len(g[0]) if g else 0)


def grid_colors(g):
    return Counter(v for row in g for v in row)


def nonzero_count(g):
    return sum(1 for row in g for v in row if v != 0)


def bbox(g):
    """Bounding box (r0, c0, r1_excl, c1_excl) of the nonzero cells; None if empty."""
    rs = [r for r, row in enumerate(g) for v in row if v != 0]
    cs = [c for r, row in enumerate(g) for c, v in enumerate(row) if v != 0]
    if not rs:
        return None
    return (min(rs), min(cs), max(rs) + 1, max(cs) + 1)


def bbox_crop(g):
    """The nonzero content cropped to its bounding box; None if the grid is empty."""
    bb = bbox(g)
    if bb is None:
        return None
    r0, c0, r1, c1 = bb
    return [row[c0:c1] for row in g[r0:r1]]


def dihedral(g, k):
    """The 8 square symmetries, k in 0..7: identity, rot90, rot180, rot270,
    flip-h, flip-v, transpose, anti-transpose (row/col flip after transpose)."""
    if not g:
        return g
    h, w = grid_dims(g)
    if k == 0:
        return [row[:] for row in g]
    if k == 1:   # rot90 CW: (r,c) -> (c, h-1-r)
        return [[g[h - 1 - c][r] for c in range(h)] for r in range(w)]
    if k == 2:   # rot180
        return [[g[h - 1 - r][w - 1 - c] for c in range(w)] for r in range(h)]
    if k == 3:   # rot270
        return [[g[c][w - 1 - r] for c in range(h)] for r in range(w)]
    if k == 4:   # flip horizontal (mirror left-right)
        return [[g[r][w - 1 - c] for c in range(w)] for r in range(h)]
    if k == 5:   # flip vertical
        return [row[::-1] for row in g[::-1]]
    if k == 6:   # transpose
        return [[g[r][c] for r in range(h)] for c in range(w)]
    if k == 7:   # anti-transpose
        return [[g[h - 1 - r][w - 1 - c] for r in range(h)] for c in range(w)]
    raise ValueError("k must be 0..7")


DIHEDRAL_NAMES = {0: "identity", 1: "rot90", 2: "rot180", 3: "rot270",
                  4: "flip-h", 5: "flip-v", 6: "transpose", 7: "anti-transpose"}


def color_remap(in_g, out_g):
    """The consistent per-color map in_g -> out_g, or None if no such function
    exists (same dims required; a color must map to exactly one color)."""
    hi, wi = grid_dims(in_g)
    ho, wo = grid_dims(out_g)
    if (hi, wi) != (ho, wo):
        return None
    m = {}
    for r in range(hi):
        for c in range(wi):
            src, dst = in_g[r][c], out_g[r][c]
            if src in m and m[src] != dst:
                return None
            m[src] = dst
    return m


# ---------------------------------------------------------------------------
# task IO
# ---------------------------------------------------------------------------
def _split_dir(split=DEFAULT_SPLIT):
    if split not in SPLIT_DIRS:
        raise ValueError("split must be one of %s" % sorted(SPLIT_DIRS))
    return SPLIT_DIRS[split]


def task_path(name, split=DEFAULT_SPLIT):
    d = _split_dir(split)
    if name.endswith(".json"):
        return os.path.join(d, name)
    return os.path.join(d, name + ".json")


def load_task(name, split=DEFAULT_SPLIT):
    """Load + validate one ARC task. Validation is a real check: grids are
    rectangular lists of lists of ints 0-9, and every train pair has an output
    (test pairs may lack 'output' in the eval harness; training tasks never do).
    split: 'training' (default) or 'evaluating' -- disjoint sets, never mixed."""
    p = task_path(name, split)
    if not os.path.exists(p):
        raise FileNotFoundError("no such task: %s (%s)" % (name, p))
    with open(p) as fh:
        d = json.load(fh)
    for split in ("train", "test"):
        for pair in d[split]:
            for key in ("input", "output"):
                if key not in pair:
                    if split == "train" and key == "output":
                        raise ValueError("%s: train pair missing output" % name)
                    continue
                g = pair[key]
                if not isinstance(g, list) or not g or not isinstance(g[0], list):
                    raise ValueError("%s: %s/%s not a grid" % (name, split, key))
                w = len(g[0])
                for row in g:
                    if len(row) != w:
                        raise ValueError("%s: ragged grid" % name)
                    for v in row:
                        if not isinstance(v, int) or not 0 <= v <= 9:
                            raise ValueError("%s: bad cell value %r" % (name, v))
    d["task_id"] = os.path.basename(p).replace(".json", "")
    return d


def task_ids(split=DEFAULT_SPLIT):
    return sorted(os.path.basename(p).replace(".json", "")
                  for p in glob.glob(os.path.join(_split_dir(split), "*.json")))


# ---------------------------------------------------------------------------
# grid_stats -- the cheap deterministic facts the adapter builds on
# ---------------------------------------------------------------------------
def components(g, color=None, background=0):
    """4-connected same-color components -> list of dicts
    {color, cells, h, w, r0, c0}. Deterministic order (row-major discovery)."""
    h, w = grid_dims(g)
    seen = [[False] * w for _ in range(h)]
    out = []
    for r in range(h):
        for c in range(w):
            if seen[r][c] or g[r][c] == background:
                seen[r][c] = True
                continue
            if color is not None and g[r][c] != color:
                seen[r][c] = True
                continue
            col = g[r][c]
            stack, cells = [(r, c)], []
            seen[r][c] = True
            while stack:
                cr, cc = stack.pop()
                cells.append((cr, cc))
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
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


def grid_stats(g):
    return {"dims": grid_dims(g), "colors": dict(grid_colors(g)),
            "nonzero": nonzero_count(g), "bbox": bbox(g),
            "objects": len(components(g))}


# ---------------------------------------------------------------------------
# the cheap-pair classification (STEP 2 survey)
#   each returns None if the cheap check fails -- never a guess
# ---------------------------------------------------------------------------
def classify_pair(in_g, out_g):
    """-> (label, evidence) with label in:
    identical | color_remap | geometric | both | structural | other"""
    hi, wi = grid_dims(in_g)
    ho, wo = grid_dims(out_g)
    same_dims = (hi, wi) == (ho, wo)
    if in_g == out_g:
        return "identical", {"check": "grids equal"}
    if same_dims:
        m = color_remap(in_g, out_g)
        if m is not None:
            return "color_remap", {"check": "consistent color function",
                                   "map": {str(k): COLOR_NAMES[v]
                                           for k, v in sorted(m.items())}}
        for k in range(8):
            if dihedral(in_g, k) == out_g:
                return "geometric", {"check": "dihedral", "k": k,
                                     "name": DIHEDRAL_NAMES[k]}
        # composite: some dihedral then some color function explains it
        for k in range(8):
            t = dihedral(in_g, k)
            m = color_remap(t, out_g)
            if m is not None:
                return "both", {"check": "dihedral+color", "k": k,
                                "name": DIHEDRAL_NAMES[k],
                                "map": {str(a): COLOR_NAMES[b]
                                        for a, b in sorted(m.items())}}
        return "structural", {"check": "same dims, no simple explanation "
                                       "(same-canvas rearrangement)"}
    # dims differ -> structural by construction (objects added/removed/cropped)
    return "structural", {"check": "dims differ %sx%s -> %sx%s"
                                   % (hi, wi, ho, wo)}


def classify_pair_via_bbox(in_g, out_g):
    """Second cheap pass used for the SURVEY headline: same classification but
    with translate-in-canvas allowed (bbox crops compared under the 8
    symmetries). 'geometric'/'both' detected here means a translation was part
    of the move."""
    hi, wi = grid_dims(in_g)
    ho, wo = grid_dims(out_g)
    if (hi, wi) != (ho, wo) or in_g == out_g:
        return classify_pair(in_g, out_g)
    ci, co = bbox_crop(in_g), bbox_crop(out_g)
    if ci is None or co is None:
        return classify_pair(in_g, out_g)
    if grid_dims(ci) != grid_dims(co):
        return classify_pair(in_g, out_g)
    m = color_remap(ci, co)
    if m is not None:
        return "color_remap", {"check": "consistent color function (bbox)",
                               "map": {str(k): COLOR_NAMES[v]
                                       for k, v in sorted(m.items())}}
    for k in range(8):
        if dihedral(ci, k) == co:
            return "geometric", {"check": "dihedral (bbox = move incl. translate)",
                                 "k": k, "name": DIHEDRAL_NAMES[k]}
    for k in range(8):
        t = dihedral(ci, k)
        m = color_remap(t, co)
        if m is not None:
            return "both", {"check": "dihedral+color (bbox)",
                            "k": k, "name": DIHEDRAL_NAMES[k],
                            "map": {str(a): COLOR_NAMES[b]
                                    for a, b in sorted(m.items())}}
    return "structural", {"check": "no simple explanation (bbox)"}


# ---------------------------------------------------------------------------
# STEP 2 SURVEY
# ---------------------------------------------------------------------------
def survey(split=DEFAULT_SPLIT):
    ids = task_ids(split)
    pair_counts = Counter()
    size_counter = Counter()
    task_majority = Counter()
    task_mixed = []
    total_pairs = 0
    test_pairs = 0
    per_class_pairs = defaultdict(int)

    for tid in ids:
        t = load_task(tid, split)
        test_pairs += len(t["test"])
        labels = []
        for pair in t["train"]:
            total_pairs += 1
            label, ev = classify_pair_via_bbox(pair["input"], pair["output"])
            labels.append(label)
            pair_counts[label] += 1
            per_class_pairs[label] += 1
            size_counter[grid_dims(pair["input"])] += 1
            size_counter[grid_dims(pair["output"])] += 1
        # task majority: the class covering ALL pairs, else 'mixed'
        top, n = Counter(labels).most_common(1)[0]
        if n == len(labels):
            task_majority[top] += 1
        else:
            task_majority["mixed"] += 1
            task_mixed.append((tid, labels))

    n_tasks = len(ids)
    print("=" * 74)
    print("MORTAR / ARC -- %d-TASK %s SURVEY (cheap checks, honest)"
          % (n_tasks, split.upper()))
    print("=" * 74)
    print("tasks: %d   train pairs: %d   test pairs: %d (each test pair has an "
          "output in the public set)" % (n_tasks, total_pairs, test_pairs))
    print()
    print("[pair-level classification]  %d pairs total" % total_pairs)
    for k in ("identical", "color_remap", "geometric", "both", "structural",
              "other"):
        n = pair_counts.get(k, 0)
        print("    %-12s %4d  (%4.1f%%)" % (k, n, 100.0 * n / total_pairs))
    print()
    print("[task-level majority]  %d tasks" % n_tasks)
    for k, n in task_majority.most_common():
        print("    %-12s %4d  (%4.1f%%)" % (k, n, 100.0 * n / n_tasks))
    print()
    print("[grid sizes]  %d distinct (h,w) across train+test grids; top 8:" %
          len(size_counter))
    for (h, w), n in size_counter.most_common(8):
        print("    %2dx%-2d  %4d grids" % (h, w, n))
    lo = min(size_counter); hi = max(size_counter)
    print("    dims range %dx%d .. %dx%d" % (lo[0], lo[1], hi[0], hi[1]))
    print()
    mixed_preview = ", ".join("%s(%s)" % (t, "+".join(l[0] for l in ls[:3]))
                              for t, ls in task_mixed[:6])
    print("mixed tasks (classes differ across train pairs): %d -- e.g. %s" %
          (len(task_mixed), mixed_preview))
    print()
    print("[law] classification = deterministic cheap checks only; every pair")
    print("      the checks could not explain is labelled structural/other,")
    print("      never upgraded. 0 LLM calls were made.")
    print("[split law] '%s' tasks only; train/eval splits never mixed." % split)
    return {"n_tasks": n_tasks, "total_pairs": total_pairs,
            "pair_counts": dict(pair_counts),
            "task_majority": dict(task_majority),
            "sizes": len(size_counter), "mixed": len(task_mixed)}


def _demo_task(tid, split=DEFAULT_SPLIT):
    t = load_task(tid, split)
    print("task %s: %d train pairs, %d test pairs" %
          (tid, len(t["train"]), len(t["test"])))
    for i, pair in enumerate(t["train"]):
        label, ev = classify_pair_via_bbox(pair["input"], pair["output"])
        si, so = grid_stats(pair["input"]), grid_stats(pair["output"])
        print("  pair %d: %s  %s" % (i, label, ev))
        print("    in : %sx%s nonzero=%s objects=%s" %
              (si["dims"][0], si["dims"][1], si["nonzero"], si["objects"]))
        print("    out: %sx%s nonzero=%s objects=%s" %
              (so["dims"][0], so["dims"][1], so["nonzero"], so["objects"]))


if __name__ == "__main__":
    args = sys.argv[1:]
    split = DEFAULT_SPLIT
    if "--split" in args:
        i = args.index("--split")
        split = args[i + 1]
        args = args[:i] + args[i + 2:]
    if args and args[0] == "--task":
        _demo_task(args[1], split)
    else:
        survey(split)
