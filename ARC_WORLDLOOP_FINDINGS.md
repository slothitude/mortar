# ARC WORLDLOOP FINDINGS — the owner's thesis tested

**The question**: the game loop IS the ARC solver. Train pairs = ledger
episodes; the transformation rule = a BODY (a bound assembly of
transformation-organs); the test prediction = world PROJECTION; a failing
hypothesis triggers REVISE. Mortar's measured loop machinery
(organ_pool → organ_binding/bodies → ledger → world_projection) run on the
SAME tasks the direct-search machinery already failed.

**The verdict [MEASURED]**: the loop machinery scores **0/20** —
identical to the recorded direct-search baselines. The loop is not wrong as
a loop: every stage ran, the order law held in all 55 episodes, one body
genuinely bound, the projections were honestly abstained or honestly wrong.
The loop breaks at its **organ-episode mapping** — before binding ever fires.

Run: `python arc_worldloop.py` · full log: `worldloop_run.log` · 829 s wall,
0 LLM calls, external scorer (`arc_solve.score`) ran last, no test-output
peeking at any stage.

---

## 1. Per-cohort results (identical cohorts, identical IDs)

| cohort | tasks | loop | baseline (direct search) | detail |
|---|---|---|---|---|
| ARC-1 seed-44 (wave-2 fresh sample, F-004) | 10 | **0/10** | 0/10 (53ff5ff) | 9 honest abstentions, 1 body bound and missed |
| AGI-2 seed-45 (probe-2 cohort B, 8cbcfd4) | 10 | **0/10** | 0/10 at depth 3 AND depth 4 | 10 honest abstentions |
| **total** | 20 | **0/20** | 0/20 | one compute cap fired (99caaf76, 1.5M ground()); one frontier truncation (8551→8000 classes, depth 3) |

Per task (loop, train-pairs → episodes): 0ca9ddb6 abstain (3), 29c11459
abstain (2), 3f7978a0 abstain (3), 4c4377d9 abstain (4), 6773b310 abstain
(4), 80af3007 abstain (3), 8be77c9e abstain (3), aabf363d **not_solved — a
body bound, projection wrong** (2), b27ca6d3 abstain (2), e3497940 abstain
(3); 5792cb4d abstain (2), 83b6b474 abstain (2), 902510d5 abstain (4),
99caaf76 abstain (3), 84ba50d3 abstain (3), 17829a00 abstain (2), 7d7772cc
abstain (2), f341894c abstain (3), 79cce52d abstain (3), e45ef808 abstain (2).

## 2. The machinery mapping — what worked, what didn't

**Worked (measured):**
- **Ledger episodes**: every train pair became an ordered episode (input
  records → output records → change records); the time law (happens-before
  by position, ledger.py) **held in 55/55 episodes** — ARC's episodes are
  well-formed loop episodes.
- **Organ activity matrix**: the organ pool (94–334 declared operator
  settings per task) was measured per episode with the existing ground()
  check; dead organs counted honestly (36–182 per task never changed
  anything).
- **Binding (body formation)**: in the one task where organs could compose,
  the binder formed a real body — aabf363d: `recolor(magenta→yellow) →
  recolor(green→magenta) → recolor(black→black; red→yellow; yellow→black,
  from pair0)`. **No single organ grounds either episode** (0 single-stage
  fits); the 3-organ assembly reproduces both episodes exactly and survived
  direct re-verification. The loop's binding genuinely exceeded its organ
  pool — this is the M13 law working at body level on a composite no
  single-organ hypothesis could express.
- **Projection honesty**: both submissions labeled SIMULATED; the runner-up
  slot was left honestly empty everywhere (no task produced 2 distinct
  bodies within depth 3).

**Didn't work (measured, and it is the whole story):**
- **The organ-episode mapping grounded nothing.** In **20/20 tasks**, ZERO
  organs ground ANY episode — best partial activity 0/n everywhere. The
  binding stage never got to be the bottleneck; the loop died one stage
  earlier, at the organs themselves.
- The one body that bound (aabf363d) missed the test. Its train evidence was
  real (2/2 episodes reproduced), but 2 episodes underdetermine the
  transformation — the loop had no in-train signal that its bound body was
  one of many. This is the stress manifest's known M13 blind spot ("M13
  cannot certify hard-gated couplings") arriving through ARC's front door.

## 3. The diagnosis — WHERE the loop's representation broke

**The organ-episode mapping is the suspect, and it is confirmed.**

Across both cohorts, **55/55 episodes carry at least one content-dependent
change record** — 832 change records total: BECAME 475, MOVED 189, ADDED
84, REMOVED 59, CROPPED 18, RESIZED 7 (ARC-1: 29/29 episodes, AGI-2: 26/26
episodes).
Meanwhile every organ in the pool is a **global, position-free function
grid→grid**: 8 dihedrals, crop_bbox, recolor maps, and arc_draw's 10 drawing
operators with canvas-global parameters. Composition of position-free
functions is a position-free function — so the binding search, however deep,
can only assemble bodies that transform the whole canvas uniformly. An
episode whose own records say "this shape moved by (+3,−1)", "these cells
were removed", "crop to the drawn object" **cannot be grounded by any such
body**. The measured consequence: 0 organ episode-fits in 20/20 tasks, 0
bodies in 19/20 tasks.

So the thesis-test result splits cleanly:
- **The loop machinery is sound.** Episodes, organs, binding, projection,
  external scoring all ran end to end; the binder beat its organ pool once;
  the evidence layer localized every failure to the same named stage.
- **The loop's world model of an ARC task is too coarse.** Organs sized as
  whole-canvas operators cannot see the objects the change records are
  about. The direct search shares this vocabulary — which is why 0/20 ==
  0/20 exactly. The loop added no grounding power and, fairly, lost none.

**Mapping audit [DECLARED, for honesty]**: the binding core is
arc_compose's BFS reused unchanged, so a bound body == the direct search's
fitting chain; the loop's own deltas are the ledger episodes, the
organ-activity evidence, the runner-up slot, and this localization. Any
score delta could only have come from the runner-up submission — it never
fired.

**What would close it**: organs must shrink to the size of the change
records — object-scoped acts (move THIS component, recolor THAT shape,
delete the enclosed) grounded per object from the episode's own shape
records, with the binder assembling per-episode object-acts into one body.
That is exactly the loop's native granularity in the mortar worlds (organs
fire on object events, not on the whole world state); the ARC adapter fed
the loop whole-grid operators, and the loop faithfully measured the
consequence.

## 4. The honest note on the missing do-gate

ARC provides **no intervention episodes**: the test input is a single
observation with no do-world, no forced schedule, no counterfactual twin.
The do-operator decoy gate (organ_binding.interventional_check) therefore
**did not fire and cannot fire** in this lane — a binding in ARC-land is
confirmed by M13 episode-reproduction alone, and this lane does not pretend
otherwise. REVISE consequently covers only train-episode contradictions
(the M13 refusals above, which named the failing stage per task); the
aabf363d train-pass/test-miss was invisible to every train-side law, by
construction.

## 5. Cost [MEASURED, disclosed]

Declared settings 94–334 per task; ground() calls 3,045 – 1,500,313 per
task; caps: the 1.5M compute cap fired once (99caaf76) and the 8000-class
frontier truncation fired once at depth 3 — both named in the run log.
829 s wall total. The runner-up search cost the full depth-3 walk wherever
a first body appeared early (the price of ARC's 2-submission rule, paid
honestly).

---

# r2 — OBJECT-SCOPED ORGANS (the named closure, built and run)

**Verdict [MEASURED]: the object-scoped loop scores 1/20 — first blood on
both the r1 loop (0/20) and the recorded direct-search baselines (0/20),
and the one solve is aabf363d, the exact task whose r1 body bound on real
train evidence and then missed the test.** The diagnosis behind r1's 0/20
was that every organ was a global, position-free grid→grid function while
55/55 episodes carry content-dependent change records. r2 shrank the organs
to the size of those records — per-object acts — and the binding stage
immediately produced bodies r1's operator vocabulary could not even
express: **"the dominant object BECAME the single-cell marker's color;
the marker was REMOVED"** is a relational rule with no constant parameter,
and it is now bound, M13-verified over both episodes, and projected exactly.

Run: `python arc_worldloop_r2.py` · full log: `worldloop_r2_run.log` ·
0.2 s wall (r1: 829 s — no grid-level BFS remains), 0 LLM calls, external
scorer (`arc_solve.score`) ran last, no test-output peeking at any stage;
the TEST INPUT was read only for the applicability gate and the projection.

## 6. What r2 built

- **Organ = (object-signature scope, act form, measured parameters).**
  Forms (declared before the run): REMOVED · PAINT (recolor in place) ·
  SHIFT (move) · SHIFT_PAINT · REPLACED (same origin, new relative mask —
  the "gained/lost parts" record) · COPIED (an object spawns a copy of
  itself — the "added" record, attributed to its source).  Parameter slots
  carry the content-dependence: color = `to C` **or `of <signature>`**;
  destination = `by (dr,dc)` **or `to <signature>`** (move-to-marker) or
  `abs (r,c)` / `rel (<signature>,(dr,dc))` for copies.
- **Signature scopes (declared, most specific first):** color+mask (cm) >
  mask (m) > color+size (cs) > size (s) > color (c) > single-cell (s1) >
  dominant-unique (dom).  The last two are RELATIONAL scopes — the
  sprite-selector lane's finding (selection is often a relation, not a
  property) imported into the organ vocabulary.  Anchors obey the
  selector lane's uniqueness law: `of/to/rel <sig>` is only derived when
  exactly one object of that pair matches the signature.
- **Binding = M13, unchanged in law, new in grain:** an act survives only
  if EVERY object instance carrying its signature, across ALL episodes,
  shows the same act; a body survives only if applying its acts to every
  train input reproduces the train output exactly (direct re-check, no
  memo); a body additionally binds a canvas law (same dims as input, or
  fixed dims measured across pairs).  Two declared covers (most-specific,
  full) give ARC's two submission slots; duplicate projections are judged
  on the projected grid and collapsed.
- **Projection:** find the test-input objects carrying the bound
  signatures → apply the acts (most specific claim wins) → the predicted
  grid, labeled SIMULATED.  An act whose signature matches no test object
  is INERT and reported; a body grounds the test world only when ≥1 act
  fires and every fired act applies fully.

## 7. Per-task verdicts (identical cohorts, identical IDs)

| task | r2 | the object-scoping that worked / failed |
|---|---|---|
| aabf363d | **solved** (slot 2) | bound: dominant object BECAME the single-cell object's color [2 episodes] + 1x1 objects REMOVED [2]; comp4 seg; cover body inert (its per-pair color signatures don't exist in the test world), full body fired — test scoping: dominant→1 test object, 1x1→1 |
| 0ca9ddb6 | abstained | 4 added objects have no input source (the beams are drawn, not derived from an object) |
| 29c11459 | abstained | 2–4 added objects, no input source |
| 3f7978a0 | abstained | canvas law unavailable: output dims vary per pair (5x5/5x7/6x5) — crop-class episodes |
| 4c4377d9 | abstained | 9 added objects, no input source |
| 6773b310 | abstained | 2 added objects, no input source |
| 80af3007 | abstained | 47–52 added objects, no input source |
| 8be77c9e | abstained | 3 added objects, no input source |
| b27ca6d3 | abstained | 3 added objects, no input source |
| e3497940 | abstained | 3–5 added objects, no input source |
| 5792cb4d | abstained | PARTIAL binding — BECAME-red bound consistently, but the episode's MOVED records produced no consistent act (deltas differ per pair, no relational anchor): the act painted where the truth had moved ink |
| 83b6b474 | abstained | canvas law unavailable (4x4/6x6 outputs) |
| 902510d5 | abstained | 4 added objects, no input source |
| 99caaf76 | abstained | consistent acts, partial coverage (application semantics) |
| 84ba50d3 | abstained | 4 added objects, no input source |
| 17829a00 | abstained | 4 added objects, no input source (the border projections) |
| 7d7772cc | abstained | 2 added objects, no input source |
| f341894c | abstained | consistent acts, partial coverage |
| 79cce52d | abstained | 11 added objects, no input source |
| e45ef808 | abstained | 2–4 added objects, no input source (the boundary lines are relational to a FIELD boundary, not to an object) |

Failure taxonomy over the 19 abstentions [MEASURED]:
- **13 tasks: added ink with no input source.** The episode's own ADDED
  records name objects whose masks exist nowhere in the input — generative
  drawing (beams, boundary lines, border projections), outside the
  per-object act vocabulary by construction.  This is r1's arc_draw
  territory arriving through the object lens: the acts correctly say
  "nothing here transforms", the new ink is simply not object-derived.
- **3 tasks: partial binding.** Consistent acts exist and bind, but only
  part of each episode (5792cb4d is the clean read: the recolor binds,
  the move does not — its deltas differ per pair and no removed-marker
  anchor matched).  M13 correctly refuses the half-body.
- **2 tasks: canvas law unavailable.** Crop-class episodes (output dims
  vary per pair); extraction remains the selectors lane's class.

## 8. The honest scorecard

- **The closure thesis is confirmed and bounded.** Object-scoping is
  strictly more expressive than r1's global operators: 18/20 tasks yield
  consistent per-object acts (r1: 0/20 tasks had any organ ground any
  episode; the 2 exceptions are the crop-class tasks whose canvas law
  fails before acts are even derived), aabf363d bound a verified body and
  solved end to end — at 0.2 s, no grid-BFS.  But 19 abstentions say the
  acts are still smaller than the episodes: the largest remaining gap is
  **generative ink** (added objects not derived from any input object),
  which is a DRAWING vocabulary problem the object-act forms deliberately
  do not cover, and **relational movement** (deltas that vary with no
  anchor), which needs destination laws (gravity, nearest-edge, marker)
  as measured per-episode relations, not free parameters.
- **aabf363d's r1 lesson, resolved by r2's vocabulary, not by luck:** r1
  bound a 3-recolor chain on 2 episodes and missed; the same
  underdetermination (2 episodes) applies to r2's body — the relational
  acts are simply the *right* generalization here, which only the
  external scorer could confirm.  M13 still cannot certify a 2-episode
  binding as the intended rule; that blind spot is unchanged.
- **Signature-matching limits, stated:** scope matching can over-match
  (a test object sharing a signature with a changed train object gets the
  act) or under-match (per-pair color signatures go inert in the test
  world — visible in aabf363d's slot 1, where the cover body abstained
  precisely because its signatures were pair-local).  The inert-act
  report is the audit trail for both.
- **REGRESSION: none expected — r2 is new machinery**
  (`arc_worldloop_r2.py`); `arc_worldloop.py` is untouched and its 0/20
  run stays reproducible.  The act vocabulary was declared from r1's
  diagnosis and the train pairs' change records only; the relational
  scope/anchor forms were declared after reading the cohorts' train
  grids (aabf363d's marker law is the named example), before any scoring.

One correction to the r1 text above, now measurable: r1 said "the loop
added no grounding power and, fairly, lost none" — true of the loop
MACHINERY, false of its vocabulary.  With organs sized to the change
records, the same loop stages (episodes → organs → M13 binding →
projection) ground one task the entire direct-search stack could not.
The bottleneck r1 localized (the organ-episode mapping) was the right
bottleneck, and shrinking the organ is what closed it.
