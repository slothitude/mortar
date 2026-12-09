# ARC CONTEXT FINDINGS -- the AGI-2 contextual-rules basis, MEASURED

**The open question** (left by the predicates lane, `predicates_run.log`):
relation-record predicates (color-is / size-threshold / shape-is-rectangle /
position-quadrant / count-in-grid / touches-edge / contains-object /
moved-direction -- 48 settings over the adapter's records) captured ZERO new
conditional collapse beyond the 0.52% color/size baseline (16 of 3,083
structural pairs, pair-set identical to the hardcoded 104-family).  The
basis was wrong.  This lane measured the right one from AGI-2's own failing
tasks instead of guessing it.

**One-paragraph verdict [MEASURED]:** on 30 AGI-2 training tasks whose
global rule search fails (seed-45 declared sample, 85 same-dims train
pairs), a 13-kind / 59-setting per-cell scope vocabulary partitions
changed-vs-unchanged perfectly on only 6 tasks: color 5/30 (16.7%, COVERED
by the predicates lane) and enclosed-hole 1/30 (3.3%, OUTSIDE -- the only
OUTSIDE basis that fired).  A declared color-x-basis conjunction pass (490
settings) on the 24 nulls found zero.  The hypothesised missing bases --
row/col bands, shape-interior containment, cell parity, distance-from-marker,
edge rings, quadrants, adjacency-to-marker -- measured **zero** as the scope
basis.  The honest answer: AGI-2's context in this class mostly does NOT
live on any static per-cell predicate at all.  The null decomposition shows
what it actually lives on: newly-drawn structure (added ink, 11/24 nulls),
multi-valued cell-dependent recolors (12/24), two-way swaps (10/24), and
per-pair parameter maps (8/24).  Scope predicates were never going to buy
conditional collapse beyond color -- the contextual axis needs generative
drawing, per-cell decision recolors, and region bases like enclosed-hole.

---

## 1. Method (declared before the run; 0 LLM calls; read-only)

- **Sampling [DECLARED]**: pool = all 1,000 AGI-2 training tasks, sorted,
  seed-45 shuffle (the lane's sampling precedent); keep the first 30 tasks
  where `arc_adapter.hypothesize_rule` -- the adapter's FULL global search,
  transform vocabulary then drawing vocabulary, ONE rule for every train
  pair -- returns `rule=None`, and at least one same-dims pair has a changed
  cell.  Scanned 46, all 46 global failures; 16 dropped (no same-dims
  change); 51 dims-differ pairs out of reach (disclosed, not measured).
- **Measurement**: per kept task, per same-dims pair, the changed-cell mask
  (`in != out`), then a DECLARED per-cell scope vocabulary (below).  A
  feature SETTING partitions a task when `changed == feature` on EVERY cell
  of EVERY same-dims pair -- one setting for the whole task (the M13
  discipline at feature level), both sides exercised (fires somewhere, is
  false somewhere).
- **PASS 2 [DECLARED after pass 1's failure mode was measured]**:
  color-is(C) AND <other-setting> conjunctions, 10 x 49 = 490 settings, on
  pass-1 nulls only -- because the measured pass-1 failure mode is
  over-selection (only a SUBSET of one color's cells change).
- **Runner**: `arc_context_research.py` (deterministic; data/
  `arc_agi2/training` only; no prediction, no scoring, no eval contact).

The declared vocabulary (13 kinds / 59 settings): color(C) x10;
component-size-class x3 (small<=2 / 3-8 / >=9); component-is-rectangle;
cell-quadrant x4; h-strip / v-strip (band parameters DERIVED from the first
changed pair, cross-validated on every pair); edge-ring(k) x3;
content-bbox-region; shape-interior (all 4 neighbours are ink);
enclosed-hole (background not 4-connected to the border); adjacent-color(C)
x10; within-d-of-color(C,d) x20 (BFS distance 2,3 -- the
distance-from-marker basis); parity x3 (row / col / checker).

## 2. The distribution -- where AGI-2's context lives (30 tasks)

| basis family | tasks | share | vs predicates lane | pair-level hits |
|---|---|---|---|---|
| color | 5 | 16.7% | COVERED (color-is) | 14/85 pairs |
| enclosed-hole | 1 | 3.3% | **OUTSIDE** | 4/85 pairs |
| **no single feature** | **24** | **80.0%** | -- | -- |

- PASS 2 (color x basis conjunctions): **0 of the 24 nulls** -- even a
  second condition from the whole vocabulary cannot finish the cut.
- Pair-level diagnostics: only **18/85 pairs (21.2%)** are partitioned by
  SOME single setting; per family: color 14, enclosed-hole 4.  Context
  selection exists at pair grain, but rarely survives task-level M13 with
  one shared setting.
- Sample size is declared n=30: 5/30 and 1/30 carry small-n noise (roughly
  +/-7-15 points at 95%); the 80% null is the robust headline.

## 3. Covered vs OUTSIDE verdict per basis (measured firing)

| basis | fired as scope | verdict vs arc_predicates.py |
|---|---|---|
| color | 5 tasks | COVERED (color-is(C) selects those shapes' cells) |
| component size-class | 0 | COVERED (size-threshold family) |
| rectangle | 0 | COVERED (shape-is-rectangle) |
| enclosed-hole (background cut off from the border) | 1 task | **OUTSIDE** |
| row/col bands (h/v-strip) | 0 | OUTSIDE (no cell-position basis exists there) |
| cell-quadrant | 0 | OUTSIDE (their quadrant selects whole shapes by bbox centre, not quadrant cells) |
| edge-ring | 0 | OUTSIDE (touches-edge selects whole shapes) |
| content-bbox region | 0 | OUTSIDE |
| shape-interior (embedded ink) | 0 | OUTSIDE (contains-object selects whole containers; PART_OF is all-or-nothing per shape) |
| adjacent-color (marker adjacency) | 0 | OUTSIDE (ADJACENT_TO is a shape-shape relation record no predicate reads) |
| within-d-of-color (distance-from-marker) | 0 | OUTSIDE |
| parity (row/col/checker) | 0 | OUTSIDE |

**The hypothesised bases are exonerated**: row/col bands, shape-interior
containment, parity and distance-from-marker -- the natural candidates --
measured ZERO as AGI-2's scope basis in this sample.  Adding them to the
predicate vocabulary would have bought nothing.

## 4. The null decomposition -- what the 24 null tasks actually are [MEASURED]

Texture tags per null task (non-exclusive; measured on every changed cell):

| texture | nulls | reading |
|---|---|---|
| recolor map multi-valued | 12/24 | same from-color goes to DIFFERENT to-colors inside one pair -- the to-color is decided per cell by context; no fixed predicate can own the scope |
| dominant transition = ADDED INK (background -> color) | 11/24 | the changed cells are NEWLY DRAWN STRUCTURE (outlines, extension tips, reflections computed from the objects) -- the scope is generative geometry, not a cell classifier |
| two-way swap (a->b and b->a in the same pair) | 10/24 | needs pairwise color-exchange semantics, not one-directional selection |
| recolor map pair-local | 8/24 | each pair has its own (from->to) function -- the parameter is computed per pair, so no static setting survives task-level M13 |
| color-uniform-per-pair, SAME color across pairs | 10/24 | pass 1's failure mode: only a SUBSET of the active color's cells change -- over-selection; even color x 49 conjunctions cannot finish the cut |
| recolor map same-partial-map | 3/24 | one consistent function, all pairs, but partial scope |

Worked example (`9772c176`, rendered in-session): cyan blobs; the output
draws yellow halos around them PLUS yellow extension tips in open space.
The changed cells are all background->yellow (77/77, new ink) whose
positions are computed from the blobs' geometry.  No per-cell feature --
and no conjunction of two -- can point at "where the drawing goes".

## 5. Cross-checks (all run in-session, deterministic)

- **The 5 color-scope tasks through the predicates lane's own machinery**
  (`arc_predicates.predicated_rules` over all 48 predicates): NO predicated
  rule survives on any of them.  So even where the scope basis IS covered
  (color), the lane's transform family -- dihedral k_a on selected cells,
  k_b on the complement -- cannot express what happens on the selected
  cells.  The 0.52% was a basis AND transform problem; this lane's build
  targets must cover both halves.
- **The enclosed-hole win verified exactly**: `00dbd492`, all 4 pairs,
  changed == enclosed-hole cell-for-cell (56/24/32/8 hole cells).  A real
  region basis, and it is outside the lane's vocabulary.
- Sampling reproducibility: the seed-45 rule is deterministic; reruns give
  identical numbers (verified across three runs, 5.4-13.7s each).

## 6. Top-3 build targets for the contextual axis (ranked by measured frequency)

1. **Per-cell decision recolors (multi-valued maps)** -- 12/24 nulls.  The
   to-color of an ink cell is decided by local structure (its object, its
   neighbourhood), i.e. a per-cell DECISION, not a fixed (predicate, map)
   pair.  This is D1-shaped: propose a recolor, authorize it per cell
   against a relation record.
2. **Object-relative generative drawing** -- 11/24 nulls.  The changed
   cells are new structure computed from input objects (halos, tips,
   reflections).  `arc_draw`'s vocabulary owns some of this globally but
   not conditioned per object; the contextual axis needs
   draw-operators-parameterised-by-each-object, not scope predicates.
3. **Enclosed-region selection (the hole basis)** -- the only OUTSIDE
   single-feature basis that fired (1/30 tasks, exact-verified; 4/85
   pairs).  Cheap to add: "background cells not 4-connected to the border"
   as a cells-level predicate.  Ranked third on frequency, first on build
   cost.

Explicitly NOT targets (measured zero): row/col bands, parity, quadrants,
edge rings, marker distances, adjacency predicates.

## 7. Honest limits

- n=30 declared sample; the firing counts (5, 1) are small-n.
- The measurement is about SCOPE (which cells change), not about the
  transform on those cells -- the cross-check in s5 shows the transform
  half is a separate gap on the very tasks whose scope IS explained.
- Dims-differ pairs (51 in the scanned failures) were declared out of
  reach and excluded; crop/resize contexts are a different axis.
- No eval split was touched; nothing was tuned on test outputs; the only
  derived parameters (strip bands) are cross-validated on every pair.

*Evidence classes: every number above MEASURED (deterministic CPU checks by
`arc_context_research.py` over data/arc_agi2/training, 0 LLM calls) or
DECLARED before the run.  Companion script: `arc_context_research.py`.*
