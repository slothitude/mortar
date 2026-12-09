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
