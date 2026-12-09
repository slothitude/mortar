# ARC WORLDLOOP R4 FINDINGS — ORDER-BOUND ACTS (the temporal wall, part 2)

Lane: ARC world-loop · date: 2026-12-10 · script: `arc_worldloop_r4.py`
Prior verdicts: r1 0/20 (a430544) · r2 1/20 (23ecc9f) · r3 1/20 (TEMPORAL_BINDING_FINDINGS, 6a9b1ed)
The wall's r3 verdict, quoted: **"ARC patterns are not calendar-like on the grid row/column
axes ... the time domain of an ARC pattern lives in ORDER (the chain, the path, the episode
sequence), not in a row/column modulus."** r4 is that claim made mechanical: acts bound by
ORDER — what came before — on the SAME 20 tasks, r2 scoring discipline.

**HEADLINE: r4 = 2/20 (aabf363d + 5792cb4d), +1 over r2/r3, REGRESSION CLEAN vs both
(re-measured live). The chain layer bound exactly one rule — the chainpath MIRROR — and
its projection scored exact on the held-out test output. The across-episode layer (R3/R4/R5)
bound nothing anywhere: the ORDER that binds in ARC is the WITHIN-GRID chain order, not the
episode sequence.**

---

## 0. PRE-REGISTERED CANDIDATE RULES (declared BEFORE the r4 run)

Declared from the wall's measured verdict and validated WELL-FORMED on train inputs
only (no test output consulted at any point, declared here before the run):

- **R1 — chain recolor (the wall's named closure; rule (b) chain-continuation).**
  The k-th cell along a discovered chainpath takes the color of the cell at position
  p(k), p ∈ {identity (control), mirror, rot+1, rot-1, rot+2, rot-2, rot+3, rot-3
  (mod the chain's length)}. ONE p for every chain, every episode; M13 exact.
- **R2 — chain slide.** Every chain's ink advances s ∈ {+1, -1, +2, -2} positions along
  its OWN chain (lift-all-ink, write at the slid positions, wrapping at the ends). ONE s for
  every chain, every episode; M13 exact. (A slide cannot conjure ink any more than a
  clock can — added-ink tasks are refused by name.)
- **R3 — delta-chained motion (rule (a)).** Per object SIGNATURE (color+mask), the move
  delta is constant across the episodes where that object appears — chained along the
  object's own episode sequence, not pooled across objects (different classes may carry
  different deltas). The test episode applies the class's chained delta. A class whose
  delta (or recolor) is inconsistent across episodes refuses the whole rule.
- **R4 — episode-cycle gating (rule (c)).** Per object signature, the act-form SEQUENCE
  across episodes is periodic with period m < n; the test episode (index n) applies the
  phase-(n mod m) act, with the params MEASURED at that phase. A hole (a class present in
  one episode, absent in another) refuses the rule.
- **R5 — first-vs-last asymmetry (rule (d)).** Episode 0's act set differs from episodes
  1+'s (start-state acts vs end-state acts); the test episode applies the episodes-1+ set.
- **Order axes (declared).** `chainpath` — 4-connected ink components (background =
  dominant color), each of max degree <= 2 (a simple path), joined where two path ENDS
  touch DIAGONALLY (corner joints; the 8-connected view's corner chords are exactly what
  this excludes); each final chain ordered from its smaller (r,c) end. `rowmajor` and
  `colmajor` — all ink cells as one sorted sequence: declared CONTROLS (if a control
  binds where chainpath does not, that is itself the finding).
- **Attempt order (declared).** Chain layer first (R1's map list in the declared order,
  then R2's slides; axes chainpath → rowmajor → colmajor), then the episode layer
  (R3 → R4 → R5). First genuine bind = slot 1; a DISTINCT bind from another layer = slot 2
  (ARC's 2-submission rule; duplicates refused).
- **Refusals (declared, honest).** Branching ink (any 4-component with degree >= 3 — a
  tree, not a path) refuses the chain layer for that grid, by name. Added ink with no
  input source refuses the chain layer (no map/slide conjures ink). Canvas change
  (crop/resize) refuses the chain layer (maps and slides preserve dims). The episode
  layer's 2-3-episode identification limit is declared up front: per-episode measured
  params are weakly identified; M13 + the external scorer remain the only judges.
- **Regression law (declared).** The r2 path runs FIRST, imported and untouched; a bound
  r2 body is final and r4 adds nothing to it — aabf363d's solve must ride the identical
  r2 code path. r3 is re-run live on the same code path for the delta table; its recorded
  1/20 must not regress.
- **Measured declaration made before the run:** 99caaf76's ink measures BRANCHING under
  the declared grammar (max 4-connected degree 4 in all three train pairs — a tree, not
  a path): the chain layer will refuse it by name, and its episode-layer chances are
  declared weak. f341894c measures as pairwise 6/1 domino swaps (three swapped adjacent
  pairs in pair 0, two in pair 1, two in pair 2) — outside both the map and the slide
  grammar unless some order axis explains the swap CONDITION.
- **Honest expectation, stated before the run:** maybe +1 (5792cb4d is the wall's named
  chain candidate and R1-mirror is measured well-formed on both its train pairs); +0 is
  a fine outcome — r3 already proved the null result is publishable.

---

## 1. RESULTS — 2/20 (r2 live: 1/20 · r3 live: 1/20 · r3 recorded: 1/20)

| | ARC-1 seed-44 | AGI-2 seed-45 | total |
|---|---|---|---|
| r2 (re-measured live this run) | 1/10 (aabf363d) | 0/10 | 1/20 |
| r3 (re-measured live this run) | 1/10 (aabf363d) | 0/10 | 1/20 |
| **r4** | 1/10 (aabf363d) | **1/10 (5792cb4d)** | **2/20** |

**The 19 r2 abstentions partition cleanly (measured, not assumed):**

| declared reach | tasks | r4 outcome |
|---|---|---|
| canvas change (CROPPED/RESIZED) — chain layer refuses by law | 3f7978a0, 4c4377d9, 6773b310, 80af3007, 8be77c9e, e3497940, 83b6b474, 79cce52d (8) | all abstained, cause named |
| added ink with no input source — no map/slide conjures ink | 0ca9ddb6, 29c11459, b27ca6d3, 902510d5, 84ba50d3, 17829a00, 7d7772cc, e45ef808 (8) | all abstained, cause named |
| order candidates — the r2/r3 partial-binding class | 5792cb4d, 99caaf76, f341894c (3) | **1 solved, 2 abstained with measured causes (§2)** |

**Layer results:**

- **Chain layer: exactly ONE bind in 19 attempts — 5792cb4d, chainpath axis, R1-mirror**
  ("every discovered chainpath: each cell takes the MIRRORED position's color — the chain
  reverses"). Train chains measured: pair 0 = ONE chainpath of 8 cells; pair 1 = ONE of
  12; the test INPUT orders as ONE chainpath of 28 cells; the same rule projected it and
  the external scorer scored slot 1 EXACT. The declared controls (rowmajor, colmajor)
  never bound anywhere; the rotation maps and the slides never bound anywhere.
- **Episode layer: ZERO binds in 19 attempts (R3, R4 and R5 each refused on both segs in
  every task).** The dominant measured refusals: "class X is ambiguous inside episode i
  (two objects, different acts)" — two objects sharing one color+mask signature act
  differently WITHIN a single episode — and "a class is absent from some episode yet acts
  in another (a hole with ink)". The across-episode ORDER carries no bindable rule on
  this cohort at the declared grammar: with 2-4 episodes, episode sequences are too short
  and too inhomogeneous to gate acts.

**The honest shape of the +1:** the win came from the INTRA-GRID order (the path an object
sits on), not the INTER-EPISODE order (what happened before, across pairs). The wall said
"order, not position"; r4 splits that claim: ARC's binding order is the chain order
inside one grid — the episode sequence is not a usable schedule.

---

## 2. THE THREE PARTIAL-BINDING TASKS, INDIVIDUALLY

| task | r2/r3 failure | r4 outcome |
|---|---|---|
| 5792cb4d | recolors bind, moves have no consistent destination | **SOLVED (slot 1, exact).** The chain layer bound R1-mirror on the chainpath axis: the task is a chain REVERSAL — pair 0's ink is one 8-cell chainpath whose colors read 4,7,1,6,5,6,1,2 forward and 2,1,6,5,6,1,7,4 mirrored; pair 1 the same on a 12-cell chainpath; ONE rule, every chain, every episode, M13 exact. The test input's 28-cell chainpath mirrored under the same rule hit the held-out output exactly. The "moves" that defeated r2/r3 were the mirror's endpoint swaps — no destination exists because nothing moves; the COLORS reverse in place along the chain. |
| 99caaf76 | same | **NOT bound — refused by name, as pre-registered.** The ink measures max 4-connected degree 4 in ALL THREE train pairs: the ink is a TREE (a cross/junction), not a path — the chain grammar refuses it, and no map/slide exists to try. The episode layer refused too (in-episode signature ambiguity in both segs). Named closure for r5: relational acts over BRANCHING ink (a graph, not a path — e.g. "the color at a junction flows to its arms"), or a sprite-grain chain. |
| f341894c | same | **NOT bound.** Chainpaths discovered on every pair (sizes 1-7) but NO map or slide in the declared grammar reproduced any episode. The measured change structure: pairwise 6/1 DOMINO SWAPS — adjacent (6,1) cell pairs exchange colors — which is neither a position-map nor a slide, and WHICH dominoes swap is conditional on global structure this grammar does not carry (measured: some 6/1 pairs swap, others identically-shaped pairs in the same grid do not). The episode layer refused (in-episode ambiguity: the 7-class and others mix acts inside single episodes). Named closure for r5: CONDITIONAL pairwise acts ("an adjacent 6/1 pair swaps iff <condition>"), whose condition is the missing piece. |

---

## 3. REGRESSION PROOF

- **aabf363d (r2's solve): CLEAN.** The run prints `r2 path: BOUND (71 act(s)) — r3 and
  r4 add nothing (no-regression law)` and scores SOLVED on slot 2 exactly as r2 did
  (projection 1 honest abstain, projection 2 projected). The r4 fallback never fired on
  it — the chain/episode layers run only where r2 found no body.
- **r2 live: 1/20** (aabf363d) — reproduced verbatim by its own imported, unedited code.
- **r3 live: 1/20** (aabf363d) — `arc_worldloop_r3.run_task_r3` re-run per task this run;
  matches its recorded 1/20 (6a9b1ed).
- `REGRESSION vs r2: CLEAN (none)` · `REGRESSION vs r3: CLEAN (none)` — printed by the run.
- Improvements: exactly ['5792cb4d']. No task's verdict degraded: the 18 other
  abstentions stayed abstentions (no order-bound rule genuinely bound them).

---

## 4. THE HONEST VERDICT AND THE TEMPORAL WALL'S RUNNING LAW

**Verdict: order-binding DOES solve abstentions — but only the within-grid order.** The
wall's r3 claim ("ARC time lives in ORDER") is confirmed and sharpened by one measured
solve: 5792cb4d was beyond both the signature scopes (r2) and the axis clocks (r3) and
yields to the chain order — ONE mirror rule, every chain, every episode, exact on the
held-out output. The other half of the wall's suggestion did NOT hold: the episode
sequence (what came before, across pairs) bound nothing on this cohort at the declared
grammar — in-episode signature ambiguity and holes refuse every R3/R4/R5 attempt. And
the order grammar has named limits: branching ink (99caaf76's trees) and conditional
pairwise swaps (f341894c) are order structures this grammar cannot express.

**The temporal wall's running law (this lane's answer):**

- **Trading = position on the calendar axis: REAL.** The wall's §2: month-clocks at
  survival 0.82-1.00 vs chance 0.17, 7/7 reproduced; a pattern is a shape with a schedule.
- **ARC = order, now measured, with the axis named: the chain an object sits ON, not the
  episode it sits IN.** r3 measured ARC's grid axes NOT calendar-like (row/column
  moduli fail); r4 measured the chainpath axis as ARC's binding order (one REAL solve:
  chain reversal, survival-of-the-rule = M13-exact on all episodes + exact on the held-out
  test) and measured the episode axis as carrying NO bindable schedule (0 binds in 19
  tasks). "Like in the ark" holds: the ark's time is the path's order — read along the
  chain, not across the examples.
- **What r5 must look at (named by the measured refusals):** (a) relational acts over
  BRANCHING ink — graphs, not paths (99caaf76); (b) conditional pairwise acts — the
  domino-swap condition (f341894c); (c) added-ink generators (8 tasks no order rule can
  touch) and crop-canvas tasks (8 more) remain outside every act vocabulary so far.

## 5. HONESTY

- The grammar was pre-registered in this file BEFORE the run (the run prints it); the
  pre-run validation touched TRAIN inputs only — the test INPUT was read for chain
  discovery and the projection only, and the test OUTPUT was touched by nothing except
  the external scorer (arc_solve.score), run last.
- Projections are SIMULATED; abstentions stayed abstentions except where a rule bound
  M13-exact on every train episode; every refusal is named in the run output and here.
- The episode layer's binds are declared weakly identified (2-4 episodes) — it bound
  nothing anyway, so no weak claim entered any verdict.
- arc_worldloop.py, arc_worldloop_r2.py, arc_worldloop_r3.py, temporal_binding.py were
  imported, never edited; r2's and r3's recorded verdicts were re-reproduced live inside
  this run. 0 LLM calls. Full run: 0.8s wall.
