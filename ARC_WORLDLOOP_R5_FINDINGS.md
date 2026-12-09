# ARC WORLDLOOP R5 FINDINGS — RELATIONAL AND CONDITIONAL ACTS (the two r4 closures)

Lane: ARC world-loop · date: 2026-12-10 · script: `arc_worldloop_r5.py`
Prior verdicts: r1 0/20 (a430544) · r2 1/20 (23ecc9f) · r3 1/20 (TEMPORAL_BINDING_FINDINGS, 6a9b1ed) ·
r4 2/20 (ARC_WORLDLOOP_R4_FINDINGS: aabf363d + 5792cb4d, regression clean).
r4 named the two closures left standing: **99caaf76** (branching ink — a tree, max 4-connected
degree 4, which the chainpath grammar refuses by name) and **f341894c** (conditional 6/1 domino
swaps — which no map, slide, or order rule can carry). r5 is those two closures made mechanical:
relational acts over branching ink, and pairwise acts under a declared predicate.

---

## 0. PRE-REGISTERED CANDIDATE RULES (declared BEFORE the r5 run)

The grammar below was declared from the r4 refusals and validated against TRAIN inputs/outputs
only; the test INPUT is read for tree/pair discovery and the projection only, and the test
OUTPUT is touched by nothing except the external scorer (arc_solve.score), run last.

**Prior paths (regression law, declared):** r4.run_task_r4 — which internally re-runs r2 and r3 —
executes unchanged inside every task, before any r5 layer. aabf363d must ride the identical r2
path; 5792cb4d the identical r4 chainpath path. r5's new layers fire ONLY where r4 produced no
projection. Both recorded verdicts are re-scored live this run.

### BUILD 1 — the TREE LAYER (r4's named closure #1: branching-ink relational acts)

Discovery: each grid's ink (non-dominant cells) forms 4-connected MIXED-COLOR components
(r2's objects are same-color blobs and shatter a tree — this is why r4's episode layer saw
"in-episode signature ambiguity" here). A TREE is a component with a JUNCTION — the unique
cell of maximum degree when that degree is >= 3. A component that branches (max degree >= 3)
without a unique max-degree junction refuses the grid, by name. Arms are the straight runs out
of the junction in U/L/R/D, each a color sequence read outward from the junction.

Declared act candidates, in attempt order (ONE rule for every tree, every episode; M13 exact
on the whole grid; >= 1 changed cell):

- **TA — traversal-mirror.** The tree's cells ordered junction-first, then arms U, L, R, D
  outward (a DFS from the measured anchor — the junction). The k-th cell takes the
  (n+1−k)-th's color. Two declared variants: **FULL** (all cells) and **RING** (the
  distance-1 cells only — the chain mirror applied to the ring around the junction).
- **TB — traversal-reversal with rotation.** The k-th cell takes the ((k+r) mod n)-th's color,
  r ∈ {+1, −1, +2, −2, +3, −3} (FULL order).
- **TC — degree-keyed recolor.** Color as a function of node degree: the declared permutations
  over the degree classes {1=leaf, 2=mid, 4=junction} — swap(1,2), swap(1,4), swap(2,4), and
  the two 3-cycles. Every cell of degree d takes the color of the first cell of degree perm[d]
  in its own tree (deterministic order).
- **TD — opposite-arm symmetric recolor** (the measured correspondence — subtree symmetry):
  at the junction, each distance-1 cell swaps colors with the distance-1 cell in the OPPOSITE
  direction (U↔D, L↔R); deeper cells and the junction keep their colors.
- **TE — short-tip-to-edge slide.** Every tree slides along its SHORT side — the direction
  opposite its unique long arm — by exactly the distance from its short-arm tip to the grid
  edge in that direction (the tip lands ON the edge). Non-tree ink (isolated cells, dominoes)
  rides the delta of its nearest tree (Manhattan distance to the junction; ties → the smaller
  (r,c) junction). Declared ALONE, and **COMBINED with TD** ("slide to the edge, swap the
  ring") as ONE rule: r4 measured this task as "recolors bind, moves have no consistent
  destination" — the tree frame supplies both halves, so the compound is declared up front,
  not assembled by search.

Refusals (declared): branching ink without a unique junction; canvas change (maps and slides
preserve dims); inert test firing (a rule that changes no cell on the test input cannot
ground it).

### BUILD 2 — the PAIRWISE LAYER (r4's named closure #2: conditional pairwise acts)

Discovery: every adjacent (4-conn) cell pair with c1 ≠ c2 is a candidate pair; the act SWAP
exchanges the two colors in place. From the train pairs the binder MEASURES, for every
candidate pair of every episode, whether the output exchanged its colors.

What "conditional 6/1" means, measured from the tape BEFORE the run (train pairs only):
the colors are literally **6 and 1** — f341894c's grids are background 8, isolated single-cell
7s, and 6/1 dominoes (adjacent 6-1 cell pairs; pair 2 also holds one 2x2 block
[[6,1],[1,6]]). Counts per grid are exactly equal — 6s = 1s = 7s (5/5/5, 4/4/4, 7/7/7).
Measured swap decisions: **7 of the 18 candidate 6/1 pairs swap** (3 in pair 0, 2 in pair 1,
2 in pair 2 — matching r4's count), 11 stay; a swap preserves the color multiset exactly
(counts 6/1/7 identical in input and output, every pair of diffs is an exchange).
The pre-run condition table (all 18 dominoes, features: orientation H/V, reading order
"61"/"16", 6→1 direction, row band, col band, alignment with a 7 in the same row/col and in
each direction, Chebyshev/Manhattan distance to the nearest 7) shows **no separating predicate
in any declared class**: every class mixes swap and stay (e.g. 61-vertical swaps twice and
stays three times; the p1 twin vertical dominoes in the same rows, cols 1 and 7, split one
swap / one stay; the p2 2x2 block swaps its top row and keeps its bottom row).

Declared predicate classes, in attempt order (ONE predicate everywhere; it decides EVERY
candidate pair — a class that mixes swap and stay refuses by M13; params shared by every
episode; M13 exact; >= 1 changed cell):

- **PA — color-pair-keyed.** A measured swap-set of unordered color pairs; every candidate
  pair whose colors are in the set swaps.
- **PB — adjacency-keyed (declared control).** Degenerate by construction (every candidate
  pair touches — it collapses to "all pairs swap").
- **PC — orientation/shape-keyed.** Predicate over (orientation H/V, first-cell color).
- **PD — position-class-keyed.** ONE row or column band [a, b] shared by every episode;
  swap only inside the band.

### Honest expectations, stated before the run

- BUILD 1: the compound TD+TE was derived from the measured arm table of 99caaf76's three
  train pairs (junctions (2,4),(6,3) → (2,6),(6,1) [deltas (0,±2)]; (3,1) → (1,1) [(−2,0)];
  (4,5),(4,10),(4,1) → (7,5),(7,10),(1,1) [(±3,0)]; ring colors U↔D and L↔R exchanged, arms
  and junction otherwise unchanged; non-tree singles ride the nearest tree's delta). It is
  expected to bind all three train pairs; the projection on the test input (4 trees + 8
  non-tree cells) may solve the task — **maybe +1**. TA/TB/TC are declared but expected to
  refuse (the measured permutation is the ring swap, not a full mirror; the junction keeps
  its color, so full-tree mirrors fail).
- BUILD 2: expected to bind NOTHING on f341894c — the pre-run table shows the swap condition
  is outside PA-PD. The honest FAIL names what r6 must carry. +0 overall is a fine outcome.

---

## 1. RESULTS — 3/20 (r2 live: 1/20 · r3 live: 1/20 · r4 live: 2/20 — all recorded verdicts reproduced)

| | ARC-1 seed-44 | AGI-2 seed-45 | total |
|---|---|---|---|
| r2 (re-measured live) | 1/10 (aabf363d) | 0/10 | 1/20 |
| r3 (re-measured live) | 1/10 (aabf363d) | 0/10 | 1/20 |
| r4 (re-measured live) | 1/10 (aabf363d) | 1/10 (5792cb4d) | 2/20 |
| **r5** | 1/10 (aabf363d) | **2/10 (5792cb4d, 99caaf76)** | **3/20** |

**Headline: r5 = 3/20, +1 over r4, REGRESSION CLEAN. The tree layer bound exactly one rule —
the TD+TE compound ("slide to the edge, swap the ring") — on 99caaf76, and its projection
scored slot-1 EXACT on the held-out test output (18x17, 4 trees). The pairwise layer bound
nothing anywhere: all four declared condition classes refused on every task that has swaps.**

**Layer results:**

- **Tree layer: exactly ONE bind in 19 attempts** — 99caaf76, TD+TE compound. Every other
  tree attempt refused (canvas law 8; no branching ink 4; branching ink without a unique
  junction 2 — a NEW measured distinction the r4 grammar could not even name; tree maps all
  M13-refused 1 — 17829a00 HAS unique-junction trees but no declared tree act reproduces it).
- **Pairwise layer: ZERO binds in 19 attempts.** Of the tasks with measured adjacent swaps
  (f341894c, 902510d5, 17829a00, 99caaf76 — 99caaf76's are sub-sumed by its tree rule), every
  one refused at PA/PB ("a swap-set class mixes swap and stay across the grids"), PC
  ("an orientation/first-color class mixes swap and stay"), and PD ("no single row/col band
  separates swap from stay across every episode"). The pre-registered control PB and the
  band search both confirmed: the f341894c condition is not any declared predicate.

**Per-task deltas vs r4 (all 20):** exactly one verdict changed — 99caaf76 abstained → solved.
The other 19 are byte-identical to r4's run (18 abstentions stayed abstentions, both prior
solves rode their untouched prior paths).

**The 17 r5 abstentions partition cleanly (measured, not assumed):**

| declared reach | tasks | r5 outcome |
|---|---|---|
| canvas change (CROPPED/RESIZED) — tree and pairwise layers refuse by law | 3f7978a0, 4c4377d9, 6773b310, 80af3007, 8be77c9e, e3497940, 83b6b474, 79cce52d (8) | abstained, cause named |
| no branching ink; no adjacent mixed-color swaps either | 0ca9ddb6, 29c11459, b27ca6d3, 84ba50d3 (4) | abstained, cause named |
| branching ink WITHOUT a unique max-degree junction (new named refusal); no swaps | 7d7772cc, e45ef808 (2) | abstained, cause named |
| trees present, unique junction — but no declared tree act binds; swaps exist but no declared predicate binds | 17829a00, 902510d5 (2) | abstained, cause named |
| the conditional 6/1 domino swaps — r4's named closure #2 | f341894c (1) | **abstained: all four predicate classes refused (§2)** |
| order candidates solved earlier | aabf363d (r2 path), 5792cb4d (r4 path), 99caaf76 (tree layer) | 3 solved |

---

## 2. THE TWO NAMED CLOSURES, INDIVIDUALLY

| task | r4 failure | r5 outcome |
|---|---|---|
| 99caaf76 | chain layer refused: "branching ink: max degree >= 3 (a tree, not a path)"; episode layer refused (in-episode ambiguity) | **SOLVED (slot 1, exact).** The tree layer bound the **TD+TE compound**: every tree slides toward its short side (the direction opposite its unique long arm) until the short arm's tip lands ON the grid edge, and at the junction the distance-1 cells swap colors with their opposite-direction cell (U↔D, L↔R); deeper arm cells, the junction, and non-tree ink (which rides its nearest tree's delta) are otherwise preserved. Measured on train: junctions (2,4),(6,3) → (2,6),(6,1) [deltas (0,+2),(0,−2)]; (3,1) → (1,1) [(−2,0)]; (4,5),(4,10),(4,1) → (7,5),(7,10),(1,1) [(+3,0),(+3,0),(−3,0)] — each delta is exactly the short-tip-to-edge distance. The declared alternatives all refused M13: TA-full, TA-ring, TB ±1..±3, all five TC degree permutations, TD alone (colors right, cells unmoved), TE alone (cells right, colors unmoved). The test input (4 trees, 8 non-tree cells) projected 18x17 and the external scorer scored slot 1 EXACT. The pre-registered suspicion that TA's traversal mirror would carry it was wrong in an instructive way: the ring swap IS a mirror of the ring — but only under the opposite-arm correspondence, not the traversal order, and it cannot be separated from the slide. |
| f341894c | "pairwise 6/1 domino swaps — WHICH dominoes swap is conditional on global structure this grammar does not carry" | **NOT bound — refused at every declared predicate class, as the pre-registered expectation stated.** The measured tape (§0): colors are literally 6 and 1; 7 of 18 candidate dominoes swap (3/2/2), 11 stay; every swap is an in-place color exchange (color counts identical in/out). The binder refused PA (the 6/1 class mixes swap and stay — the same unordered color pair swaps at (4,4)-(4,5) and stays at (2,0)-(2,1)), PB (not all pairs swap), PC (every (orientation, first-color) class mixes: 61-H swaps 2/2 but 61-V is 2 swap / 3 stay, 16-V is 2/2, 16-H is 1/4), PD (no single row or column band separates swap from stay across the three grids — pair 0's swaps sit in a row band but pair 2's span rows 4 and 12-13 while rows 5-10 stay). The pre-run feature table (alignment with a 7 in the same row/col/each direction, Chebyshev and Manhattan distance to the nearest 7, reading order, 6→1 direction) shows the same mixing. The discriminating variable is still unnamed — this is the honest wall, now with all four declared condition classes eliminated. |

---

## 3. REGRESSION PROOF

- **aabf363d (r2's solve): CLEAN.** The run prints `prior path: BOUND -- r5's layers not
  attempted (no-regression law)`; r4.run_task_r4 ran r2's imported, unedited code and scored
  slot-2 SOLVED exactly as r2/r4 did.
- **5792cb4d (r4's solve): CLEAN.** Same print; the chainpath-mirror projection scored slot-1
  SOLVED on the identical r4 code path.
- **r2 live: 1/20** (aabf363d) — matches its recorded 1/20 (23ecc9f).
- **r3 live: 1/20** (aabf363d) — re-run inside r4's loop, matches its recorded 1/20 (6a9b1ed).
- **r4 live: 2/20** (aabf363d, 5792cb4d) — matches its recorded 2/20 (ARC_WORLDLOOP_R4_FINDINGS).
- `REGRESSION vs r2/r3/r4: CLEAN (none)` — printed by the run.
- Improvements: exactly ['99caaf76']. No task's verdict degraded: the 17 other abstentions
  stayed abstentions; no new rule bound where a prior rule already governed.

---

## 4. THE HONEST VERDICT AND THE TEMPORAL WALL'S RUNNING LAW

**Verdict: the tree closure binds — as a RELATIONAL compound, not as an order.** 99caaf76
yielded to the tree frame's two measured relations at once: the junction's opposite-arm
correspondence (which cells are "the same arm, other side") and the short-side-to-edge
destination (where the tree must sit). Neither half alone was M13-exact (TD alone: colors
right, cells unmoved — refused; TE alone: cells right, colors unmoved — refused); the bind
is the compound, one rule, every tree, every episode, exact on the held-out output. The
declared traversal mirrors (TA/TB) and degree recolors (TC) bound nothing: the chain mirror's
generalization to trees is NOT the traversal order — it is the junction-anchored arm
correspondence. The conditional-pairwise closure did NOT bind: f341894c's swap condition
survived all four declared predicate classes with its discriminator still unnamed.

**The temporal wall's running law (this lane's answer, r5 filling the ??? cell):**

- **Trading = position on the calendar axis: REAL.** (Unchanged: month-clocks at survival
  0.82-1.00 vs chance 0.17, 7/7 reproduced; a pattern is a shape with a schedule.)
- **ARC = order along chains: REAL** (r4: 5792cb4d's chainpath mirror), **absent across
  episodes** (r4: 0 episode-layer binds in 19 tasks), **and on trees-and-conditions — the
  ??? cell — now split by r5**: the TREE half of the ??? is REAL but it is RELATIONAL, not
  temporal — the binding structure is the junction frame (opposite arms correspond; the short
  side points at the destination edge), which no order (traversal, episode, clock) expresses;
  the CONDITION half of the ??? stays CLOSED — the 6/1 swap predicate is measured (7/18 swap,
  counts preserved, every simple condition class mixes swap and stay) but its discriminating
  variable is still outside the declared grammar. "Like in the ark" sharpens once more: the
  ark's animals pair by KIND (relational correspondence), and the ark sits where the water's
  edge says — but what makes ONE pair swap and its twin stay is still unsaid.
- **What r6 must look at (named by the measured refusals):** (a) f341894c's swap condition —
  needs a derivation vocabulary beyond keyed classes (the condition correlates with none of
  {color-pair, adjacency, orientation/reading-order, row/col band, 7-alignment, distance-to-7};
  the remaining candidates are global structural derivations: a matching/partition over the
  dominoes, or a system read off the 7s' arrangement); (b) 17829a00 — it HAS unique-junction
  trees, and all 16 declared tree acts refused M13: its tree acts are outside the declared
  set (different arm correspondence, or a motion law other than short-tip-to-edge); (c)
  7d7772cc, e45ef808 — branching ink WITHOUT a unique max-degree junction: the tree grammar
  needs a tie-break or a multi-junction frame; (d) the 16 canvas-change and added-ink tasks
  remain outside every act vocabulary so far (unchanged from r4).

## 5. HONESTY

- The grammar (both builds) was pre-registered in this file BEFORE the run; the run prints it
  and matches it. The pre-run validation (the arm table, the 18-domino condition table,
  the 7/18 swap count) touched TRAIN inputs and outputs only.
- The test INPUT was read for tree/pair discovery and the projection only; the test OUTPUT was
  touched by nothing except the external scorer (arc_solve.score), run last. Projections are
  SIMULATED.
- Abstentions stayed abstentions except where a rule bound M13-exact on every train episode
  (the one tree compound); the TD+TE compound was declared before the run as one rule with its
  derivation named (r4's "moves have no consistent destination" refusal), not assembled by
  search — its two halves were also declared and tried alone, and both refused.
- Every refusal is named in the run output and here; the pairwise layer's predicate decides
  every candidate pair (a class that mixes swap and stay refuses by M13), not only the
  measured swappers.
- arc_worldloop.py, arc_worldloop_r2.py, arc_worldloop_r3.py, arc_worldloop_r4.py were
  imported, never edited; their recorded verdicts (1/20, 1/20, 2/20) were re-reproduced live
  inside this run. 0 LLM calls. Full run: 0.9s wall.
