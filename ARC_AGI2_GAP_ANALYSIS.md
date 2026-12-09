# ARC-AGI-2 RECON — public data status, survey, gap analysis per design axis

2026-12-09. AGI-2 lane of the ARC push (COMPETITION_PLAN.md gap #2 = ARC-AGI-2's
designed axes; gap #3 = data scale). This file is the recon the plan's M2
baseline stands on. **No solver ran on any ARC-AGI-2 task** — survey and gap
analysis only, per the lane's contract. 0 LLM calls in any measurement below;
every number is a deterministic cheap check (arc_loader.py's own functions).

---

## 1. PUBLIC DATA STATUS (what exists now, and what was taken)

ARC-AGI-2 is fully public for the two open sets. Source: github.com/arcprize/ARC-AGI-2
cloned 2026-12-09 at commit `f3283f727488ad98fe575ea6a5ac981e4a188e49`
(repo last updated 2025-05-15; changelog shows only minor pair fixes since release).

| Set | Tasks | Public? | In Mortar? |
|---|---|---|---|
| Training | 1,000 | Yes | **YES — `data/arc_agi2/training/`** (1,000 JSONs) |
| Public Eval | 120 | Yes | **YES — `data/arc_agi2/evaluation/`** (120 JSONs) |
| Semi-Private Eval | 120 | No (Kaggle live leaderboard) | no |
| Private Eval | 120 | No (final contest board) | no |

- **License: Apache-2.0** (`data/arc_agi2/LICENSE`, copied verbatim from the repo).
  Copying + redistribution is permitted; the competition's own open-source rule
  (CC0/MIT-0 for own code) treats Apache-2.0 third-party data as acceptable
  (COMPETITION_PLAN.md 1.7).
- Format is **the same grid JSON as ARC-1**: `{"train": [...], "test": [...]}`,
  pairs of `input`/`output`, rectangular list-of-lists of ints 0–9, 1×1..30×30
  (readme, copied to `data/arc_agi2/readme.md`). All 1,120 files pass
  `arc_loader.load_task` validation unmodified — **the existing loader needs zero
  format work**, only a split entry.
- readme caveat: the README's testing-interface section says "3 trials" while the
  success criterion says 2 — the competition rule is 2 (pass@2; COMPETITION_PLAN.md 1.4).

### 1.1 Version overlap — a split-law hazard the survey exposed

Comparing task IDs against Mortar's ARC-1 sets (`data/arc_training/`,
`data/arc_eval/`):

- 391/400 of ARC-1 **training** reappear inside AGI-2 training.
- **376/400 of ARC-1 *evaluating* reappear inside AGI-2 *training*.** Mortar's
  held-out ARC-1 eval split is therefore burned the moment any tuning touches
  AGI-2 training data. The plan's M5 hold-out discipline must treat
  `arc_eval/` as spent once the AGI-2 lane opens; a clean hold-out has to come
  from AGI-2's own training pool held back by ID.
- 6 tasks sit in both public evals: `0934a4d8 136b0064 16b78196 981571dc
  aa4ec2a5 da515329` (ARC-1 eval ∩ AGI-2 eval). Tiny, but any ARC-1-vs-AGI-2
  score comparison is 5pp-contaminated by them on the 120-task AGI-2 eval.
- ARC-1 training ∩ AGI-2 training = 767 tasks carried over; **233 tasks are new
  AGI-2-designed tasks** (the set the designed axes live in).

---

## 2. SURVEY (arc_loader's cheap checks, honest — same survey as the ARC-1 lane)

Method: `arc_loader.classify_pair_via_bbox` per train pair (identity /
color_remap / geometric / both / structural), identical settings to the ARC-1
surveys, invoked on the new splits. A pair the cheap checks cannot explain is
`structural` — never upgraded.

### 2.1 Pair-level classification (train pairs)

| Split | tasks | train pairs | identical | color_remap | geometric | both | structural |
|---|---|---|---|---|---|---|---|
| ARC-1 training | 400 | 1,302 | 0.4% | 4.7% | 1.5% | 0.0% | **93.5%** |
| ARC-1 evaluating | 400 | 1,363 | 0.2% | 2.6% | 0.2% | 0.0% | 97.0% |
| AGI-2 training | 1,000 | 3,232 | 0.3% | 3.5% | 0.7% | 0.0% | **95.4%** |
| AGI-2 public eval | 120 | 359 | 0.3% | 0.6% | 0.0% | 0.0% | **99.2%** |

Task-level majority: AGI-2 training 93.7% structural + 3.5% mixed (35 tasks);
AGI-2 eval **98.3% structural** + 1.7% mixed, zero all-color_remap or
all-geometric tasks (ARC-1 eval had 0.8% / 0.2%).

Splitting AGI-2 training by origin: carried-over ARC-1 pairs are 95.1%
structural, the **233 new AGI-2-designed tasks are 96.5% structural** — the
cheap checks barely separate new from old at pair level. The designed
difficulty concentrates in the **eval set** (99.2% structural): ARC-AGI-2's
difficulty is not "more structural pairs", it is structural pairs that no
flat transform explains.

### 2.2 Load-bearing facts

- Grid sizes: AGI-2 training spans 396 distinct (h,w) (ARC-1 training: 238),
  1×1..30×30, top sizes 10x10 / 3x3 / 9x9. The **eval set skews larger** — top
  sizes 20x20, 10x10, 16x16, 12x12, 30x30 (ARC-1 eval's top was 10x10/3x3).
  Bigger canvases, more objects per task.
- Demonstration pairs: 3.23 train pairs/task (like ARC-1's 3.26), but the three
  axis-example tasks named in the technical report have only **2 train pairs**
  (e3721c99, cbebaa4b) — fewer demonstrations, thinner recurrence evidence, and
  cbebaa4b's test input (26×26) is a *different size* than its train inputs (22×22):
  the rule must generalize across canvas size, not just content.
- Colors: all 10 colors used; training cells 55.7% background (black), then blue
  15.2%, cyan 10.8%, orange 6.8%. Eval leans cyan/blue hard (47k/33k of 158k
  non-background). No color is privileged as a constant — consistent with the
  symbolic axis (colors must be read as roles, not literals).
- Test pairs: 1,076 in training (1.08/task), 167 in eval (1.39/task) — the eval
  asks for more test outputs per task than ARC-1 did.

---

## 3. GAP ANALYSIS PER DESIGN AXIS

The axes (arcprize.org/arc-agi/2/ + the ARC-AGI-2 technical report, read
2026-12-09): (1) **symbolic interpretation** — "symbols to be interpreted as
having meaning beyond their visual patterns"; current systems "fail to assign
semantic significance to the symbols themselves" (example eval task `e3721c99`);
(2) **compositional reasoning** — "simultaneous application of ... rules, or
application of multiple rules that interact" (example `cbebaa4b`); (3)
**contextual rule application** — "rules must be applied differently based on
context"; systems "fixate on superficial patterns rather than understanding the
underlying selection principles" (example `b5ca7ac4`). Tasks susceptible to
brute-force program search were explicitly removed. A fourth, unnamed axis: the
**efficiency metric** (cost) — brute force may win eventually but "intelligence
is about finding the solution efficiently".

All three example tasks are in Mortar's local `data/arc_agi2/evaluation/`; all
three classify `structural` on every train pair; two of them demonstrate with
only 2 pairs (§2.2).

### 3.1 Symbolic interpretation — **MISSING**

**Mortar covers:** nothing semantic. The adapter's state vocabulary renders
every symbol as its literal color name (`arc_adapter.grid_records`: "cell r3c4
IS blue"); the only operators that touch "meaning" are `count_report` /
`count_place` (arc_draw wave 2), whose semantics are hardcoded (count ->
ranked bar column), not *discovered* per task. A symbol meaning "player",
"wall", "copy of me", or "this direction" has no representation Mortar can
hypothesize over.

**Missing:** color-as-variable. AGI-2 tasks use colors as roles whose identity
changes per instance (the recolor axis) and as tokens in a per-task lexicon
(the symbolic axis). Mortar's rule space quantifies over colors only inside
`recolor(map)` maps derived from pair 0 — a lookup, not an interpretation.

**Smallest experiment (survey-class, no solver):** a **color-canonicalization
probe**. Extend the survey with one cheap check: canonicalize each grid by
relabeling colors in first-appearance rank order, then re-run the existing
dihedral/translate equality on the canonical forms. Measure how many of AGI-2
training's 3,083 `structural` train pairs collapse to "geometric under color
relabeling". If a real fraction collapses, the gap is one operator wide
(relabel-to-role) and arc_compose can carry it. If it stays ~0, the symbols
carry non-relabeling semantics (counting, ordering, direction) and the gap is a
paradigm gap — exactly the finding M3 needs before any vocabulary is built.
Cost: one pass over 3,232 pairs, pure CPU, deterministic.

### 3.2 Compositional reasoning — **PARTIAL**

**Mortar covers:** the chain layer exists — `arc_compose.py` discovers an
ordered pipeline of 1–3 stages (BFS over arc_draw's ten original drawing
operators + dihedral/crop_bbox/derived-recolor), under the same M13 recurrence
law (one chain, one parameter set per stage, must reproduce EVERY train pair),
with a sound partial-chain-equivalence bound and declared compute caps. It is a
declared superset of the wave-1 single-operator vocabulary. This is genuinely
the right shape for "multiple rules applied simultaneously".

**Missing:** (a) the four wave-2 operators (`bounce_wave`, `staircase_weave`,
`region_symmetry`, `count_report`) are **not in arc_compose's stage
vocabulary** — the chains cannot use the newest ops; (b) depth 3 is an
untested ceiling — the technical report's "rules that interact" may need 4+
stages, and interacting rules that *re-enter* (rule B reads rule A's output
structure, not just its grid) are outside a straight pipeline; (c) nothing is
known about chain-found rate on AGI-2 — compose has never run on any AGI-2
task (and will not in this lane, per the no-solver law).

**Smallest experiment:** a **seed-matched A/B one-pass compose run**: 10
ARC-1 training tasks vs 10 tasks sampled from the 233 new AGI-2 tasks, same
seed discipline as arc_solve (declared seed, one pass, external scorer). Record
chain-found rate and the chain-length histogram per cohort. Then classify each
AGI-2 failure as *depth gap* (chain exists, BFS hit depth 3) vs *vocabulary
gap* (no stage combination explains the pairs) by re-running failed tasks at
depth 4 once. One run each, honest numbers, tells M3 whether to deepen the
search or widen the ops — and it is exactly the M2/M3 milestone measurement.

### 3.3 Contextual rule application — **MISSING**

**Mortar covers:** nothing context-conditioned. The M13 recurrence law is
*global by construction*: a rule survives only if one operator/one parameter
set reproduces every train pair. There is no predicate vocabulary ("apply only
to blue things", "only inside the box", "only when two shapes touch"), no
per-region rule selection, no conditional stage in chains. Worse, the law's
strength (all-pairs consistency) is exactly what a context axis defeats: a
correct rule that fires on a subset of cells will *fail* the all-pairs check
because the untouched remainder differs.

**Missing:** context predicates as first-class rule components — selection
(color, size class, position, relation-to-marker) plus a default behavior for
unselected cells — while keeping the recurrence law honest (the chain
"select(S) -> transform T -> keep rest" must still reproduce every pair; the
context is just another declared parameter, so the law survives intact).

**Smallest experiment (survey-class, no solver):** a **subset-rule probe**.
For each `structural` train pair, test the bounded family: one dihedral k
(0..7) applied *only* to cells of color c (10) — or only to components of size
class s (small/medium/large) — with the rest identity. 8×10 + 8×3 = 104 checks
per pair, deterministic, pure CPU. Count how many of AGI-2's 3,083 structural
pairs collapse. A collapse fraction here measures context-conditionality
directly; ~0 means context is selection-on-structure (relations), which would
push the design toward the adapter's relation records as predicates instead of
colors/sizes.

### 3.4 The efficiency axis — Mortar's natural home (no gap claimed)

The benchmark added cost as a scored dimension specifically to punish
exhaustive search. Mortar's profile — CPU-only, declared bounded search
(MAX_COMPUTES, frontier caps, depth caps — all disclosed when they fire),
sub-millisecond per task — is aligned with the axis by construction. The
honest caveat: the caps must be *measured* on AGI-2-sized canvases (the eval
set skews to 20×20–30×30, §2.2), not asserted from ARC-1 experience.

---

## 4. DIFFICULTY PROFILE: AGI-2 vs AGI-1 (from the docs)

- **Humans:** public eval average **66%** (400 participants, 1,417 unique tasks
  in calibration; inclusion bar = solved by ≥2 humans in ≤2 attempts; ~9–10
  participants per task, mean solve 2.3 min). 100% of tasks are human-solvable —
  AGI-2 was calibrated to stay easy for humans.
- **AI at publication (2025-03):** "none of the leading AI models have surpassed
  a **5%** success rate" on ARC-AGI-2, while comparable models score **20–50%**
  on ARC-AGI-1. (Later, per COMPETITION_PLAN.md 1.2: 2026 Kaggle winners reached
  91.25% on the private set — the axis-resistance was broken by symbolic
  modeling + program-search harnesses, which is the direction M3 bets on.)
- **Anti-brute-force design:** brute-force-susceptible tasks were removed;
  tasks are unique/non-memorizable and need only elementary Core Knowledge.
- **Cheap-check corroboration (this survey):** the eval set is 99.2%
  structural at pair level with near-zero color_remap/geometric — the sets
  where ARC-1's cheap vocabulary scored are emptied out. The measured shape of
  the difficulty matches the documented axes: nothing left that a flat
  transform explains.

---

## 5. COMPLIANCE + HONESTY LAWS (this lane's contract)

- **No solver runs on ARC-AGI-2 tasks.** Nothing in this lane called
  arc_solve / arc_adapter.solve_task / arc_compose.solve_composite on any
  `data/arc_agi2/` task. The survey used `arc_loader.load_task`,
  `classify_pair_via_bbox`, `grid_stats` only.
- Classification = deterministic cheap checks; every unexplained pair is
  `structural`, never upgraded. 0 LLM calls in any measurement.
- AGI-2 public eval was loaded for the survey only; it was not tuned against,
  and per the readme's own caveat it must never drive algorithm changes
  (M5's hold-out discipline; note §1.1: ARC-1's eval split is already burned
  by 376 of its tasks sitting in AGI-2 training).
- Data taken under Apache-2.0 with LICENSE retained in
  `data/arc_agi2/LICENSE`; provenance commit `f3283f72` recorded above.

## Sources

- https://arcprize.org/arc-agi/2/ — dataset table, the three capability axes,
  efficiency metric
- https://arcprize.org/blog/arc-agi-2-technical-report — axis definitions,
  example eval tasks (e3721c99 / cbebaa4b / b5ca7ac4), human calibration
  (400 participants, 66%), AI <5% at publication, anti-brute-force design
- https://github.com/arcprize/ARC-AGI-2 — repo, Apache-2.0 LICENSE, readme
  (format, counts, success criterion), changelog (v2 released 2025-03-24)
- Local: `arc_loader.py` (survey method), `arc_adapter.py`, `arc_draw.py`,
  `arc_compose.py` (vocabulary state), `COMPETITION_PLAN.md` (gaps #2/#3, 2026
  results context)
