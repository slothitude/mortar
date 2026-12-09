# ARC SPRITE SELECTOR -- the relational class discovered from ce602527

**Verdict [MEASURED]:** the gap the primitive-breadth lane named is closed.
ce602527's output is the bbox window of ONE sprite, and no per-sprite filter
(color, size-rank, dihedral/scale twins, symmetry, density, holes, positional
relations, stretched-structure) separates it -- because the selector is not
a property of one sprite. It is a RELATION between two: **the zoom-source
law**. Every failing grid contains a big structure that is a 2x-scaled
(both dims, dihedral allowed) image of one small sprite's pattern, clipped
by the grid edges; **the output is the bbox window of the small complete
ORIGINAL**. ce602527: all 4 train pairs reproduced by one declared selector,
test prediction exact -- **SOLVED** (shipped engine: abstained). Breadth:
the seed-46 fresh 10 contains **0 extraction-class tasks** (none of the 10
train-output sets is a sprite window), so the selector lane scores 0/10
there with every abstention audited -- the class itself is rare; the one
extraction-class task in the 11-task bench (ce602527) now solves.

---

## 1. The deep read (all 5 grids, every sprite property computed)

Each ce602527 grid has a background, 3-4 same-color drawings, and one output
that is exactly one drawing's bbox window (colors kept -- extraction, not
drawing). The gold windows: pair 0 = the 5x5 color-2 sprite, pair 1 = the
5x3 color-4 sprite, pair 2 = the 5x3 color-8 sprite, pair 3 = the 3x5
color-3 sprite, test = the 4x3 color-6 sprite.

The relation that picks them (source = gold, target = the big structure):

| pair | original (source)        | scaled duplicate (target)      | zoom          |
|------|--------------------------|--------------------------------|---------------|
| 0    | 5x5 2-sprite (17 cells)  | 8x10 8-structure (48 cells)    | 2x both, cut bottom |
| 1    | 5x3 4-sprite (9 cells)   | 8x5 6-structure (28 cells)     | 2x both, cut left+bottom |
| 2    | 5x3 8-sprite (11 cells)  | -- no scaled duplicate --      | fallback tier |
| 3    | 3x5 3-sprite (10 cells)  | 6x7 2-structure (30 cells)     | 2x both, cut left |
| test | 4x3 6-sprite (8 cells)   | 6x6 8-structure (20 cells)     | 2x both, cut bottom |

The clipping is the tell: in pair 0 the zoomed image is cut at the bottom
grid edge (the full 5-logical-row zoom would need 10 physical rows and the
grid has 8 left); in pair 1 it is cut at left AND bottom; in pair 3 at the
left. The big structure is a *partial* double-scale print of the small
sprite's pattern -- which is why reading the small one as "the k-th
largest" or "the unstretched one" never isolates it: only the exact
pattern-identity between the two sprites does.

## 2. Why every earlier filter died (measured on this task)

| filter (the prior lane's list)   | measured cause of death on ce602527 |
|---|---|
| color                            | gold's color differs every pair (2, 4, 8, 3, 6); no rank is stable |
| size-rank                        | gold ties smallest in pair 0/1, is largest in pair 2, mid in pair 4 |
| dihedral/scale twins             | pair 1's gold IS the 3x5 sprite's transpose -- twin filters select the wrong member or tie |
| symmetry                         | gold's symmetry group differs per pair (v-only, h+v+r180, r180-only, h+v+r180, h-only) |
| density                          | gold ties max density in pair 0, ties min in pair 1 |
| holes                            | only pair 3's gold has an enclosed hole |
| positional relations             | gold is top-left / mid-right / top / bottom-right / mid-left across pairs |
| stretched-structure (doubled rows) | the STRETCHED sprite is the zoom TARGET -- the filter selects the wrong sprite |

A 26-feature predicate sweep (dims, cells, area, density, perimeter, margin,
symmetry set, doubled rows/cols, row period, max run, edge contact, unique
color, twin/scale-twin flags, max/min forms of each) was run under the
uniqueness discipline: best survivor reached 3/4 train pairs
(`max margin`), nothing reached 4/4. The selector had to be relational.

## 3. The selector vocabulary (declared, in `arc_selectors.py`)

Each selector is a sprite(grid)-level predicate or score, deterministic,
with no task-specific absolute constants -- every parameter is a comparison
between sprites:

- `zoom_source(X)` -- some other sprite Y equals a 2x-scaled (both dims)
  dihedral image of X's mask, truncated at any subset of its four sides
  (grid-clipped), where Y is **strictly larger than X in both dims** and
  neither side is a solid rectangle. The strictness is what makes the
  relation directional: in pair 1 the original's transposed twin does NOT
  qualify (its "zoom" is not larger in width), so the law picks the original
  outright -- no tie-break needed (measured).
- `is_solid(X)` -- pattern-free rectangles are excluded as zoom sources and
  targets: a solid block matches any scaled image's solid corner, and
  keeping it fakes zoom pairs everywhere (measured: the pair-2 bars).
- `identical_twin(X)` -- another sprite with the same color and mask (the
  task family's raw duplicate decorations, e.g. pair 2's two bars).
- `dominant(X)` -- unique max cell count among non-identical-twin sprites.

SELECTION law (one rule, declared order):
1. exactly one zoom_source -> its bbox window (colors untouched);
2. several zoom_sources -> abstain (ambiguous, declared);
3. none -> the dominant sprite (fallback tier); tied cell count -> abstain.

M13 at selector grain: the ONE selector must select the right sprite in
EVERY train pair -- it does (pairs 0, 1, 3: zoom_source; pair 2:
dominant_fallback) -- and the same ground runs on the test input.

## 4. Breadth (seed 46's fresh 10 + the ce602527 re-test)

Bench: `python arc_selectors.py` (deterministic; ARC-1 training only; the
shipped engine -- transforms + drawing + primitives + physics + round2 --
run unmodified on the same tasks as the A/B; external scorer).

| task | extraction-class | shipped engine | selector lane |
|------|------------------|----------------|---------------|
| ce602527 | yes | abstained | **solved** (tiers: zoom_source x3, dominant_fallback x1) |
| 178fcbfb | no | abstained | abstained (no zoom pair; dominant tied) |
| 2281f1f4 | no | abstained | abstained |
| 3bdb4ada | no | abstained | abstained |
| 5582e5ca | no | abstained | abstained |
| 9172f3a0 | no | abstained | abstained |
| b8825c91 | no | solved | abstained (not extraction-class; lane does not override) |
| d06dbe63 | no | abstained | abstained |
| d0f5fe59 | no | abstained | abstained |
| d10ecb37 | no | abstained | abstained |
| dbc1a6ce | no | abstained | abstained |

- **Breadth: 0/10** on the fresh draw -- and the honest decomposition is
  that **0/10 fresh tasks are extraction-class at all** (no train output is
  a sprite bbox window): the selector had no opportunity. The class is
  rare in ARC-1's general population; ce602527-class tasks need a targeted
  class-detector upstream (output dims differ from input dims + output is a
  subwindow) rather than a bigger sample.
- The lane is additive by construction: it never overrides the shipped
  engine's verdicts (b8825c91 stays solved by the shipped stack).
- No zoom-source relation occurred in any of the 10 fresh grids (audited
  per pair) -- the discovery's structure is specific to this family.

## 5. Honest gaps

- **The fallback tier rests on one train pair.** Pair 2 (no scaled
  duplicate) is covered by `dominant` -- the largest non-decoration sprite.
  One pair is weak evidence for that tier's semantics; a zoom-less
  extraction task where the answer is NOT the dominant sprite would break
  it. The tier is declared, not proven.
- **Sprite segmentation is load-bearing.** Sprites = 4-connected non-bg
  components, same-color components merged when their bboxes touch/overlap
  (a clipped zoom sheds disconnected chunks inside its own bbox). A
  different merge law changes the sprite set and could change selections.
- **Ambiguity abstains by law.** Two genuine zoom sources in one grid (not
  observed here) -> abstention, not a guess; a tied dominant cell count in
  the fallback -> abstention (measured on 178fcbfb and dbc1a6ce).
- **No AGI-2 or eval contact.** ARC-1 training tasks only; the held-out
  test output of ce602527 was used by the external scorer only, never fed
  to discovery; the fresh sample is the primitive-breadth lane's declared
  seed-46 draw, disjoint from every prior lane's sampled ids.

*Evidence classes: the ce602527 relation table, the dead-filter autopsy and
the breadth table are MEASURED (deterministic checks in `arc_selectors.py`,
0 LLM calls); the selection law and the fallback tier are DECLARED before
the breadth run. Companion script: `arc_selectors.py`.*
