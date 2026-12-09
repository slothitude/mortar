# COMPETITION PLAN — MORTAR × ARC Prize

2026-12-09. Competition lane. Sources: arcprize.org official pages (benchmark, 2026
results, 2026 archive, track rules, testing policy, guide, 2025 announcement, docs
starter kit) + github.com/arcprize/ARC-AGI-2. Every fact below cites its page;
unverifiable-from-static-pages items are flagged.

---

## 1. COMPETITION FACTS

### 1.1 The critical fact first

**ARC Prize 2026 is finished** (results announced 2026-12-04). "We'll be back in
2027." ARC-AGI-4 details promised "in the coming months," with a **Q1 2027 launch
target** (competitions/2026 + blog/arc-prize-2026-results-analysis).

So Mortar cannot enter the current edition. The entry target is **ARC Prize 2027**,
whose rules do not exist yet. Everything below is (a) the 2026 rules as the best
available template, and (b) a plan that adapts when the 2027 rules publish.

### 1.2 Edition history and pattern

| Edition | Opened | Submissions due | Results | Prize pool |
|---|---|---|---|---|
| 2024 | — | — | — | (ARC-AGI-1 era, older Kaggle contest) |
| 2025 | Mar 26, 2025 | Nov 3, 2025 | — | $1M (Grand $700k, Top Score $75k, Paper $50k, +$175k TBA) |
| 2026 | Mar 25, 2026 | Nov 2, 2026 (papers Nov 8) | Dec 4, 2026 | $2M across 3 tracks |
| 2027 | expected Q1 2027 | expected ~Nov 2027 | expected ~Dec 2027 | unknown |

2026 track dates (competitions/2026/archive): competition starts **March 25, 2026**;
ARC-AGI-3 Milestone #1 **June 30**; Milestone #2 **September 30**; submissions due
**November 2, 2026**; papers due **November 8, 2026**; results **December 4, 2026**.

2026 results context (blog/arc-prize-2026-results-analysis): 3,543 teams on the
ARC-AGI-2 Kaggle competition, 98,208 total entries across both tracks. ARC-AGI-2
private-set winners: 91.25% (1st, $427,500 incl. Grand Prize), 90.00%, 87.22%,
85.56%. Four teams cleared 85%. The winning shape is instructive: 1st place ran
"two agents wrote and tested solutions independently, then a third compared their
answers"; 2nd place used one harness that "writes its own emulator and tries out a
plan"; the 2nd-place paper was a **76M-parameter from-scratch model** (proof the
efficiency limits admit small systems); a recurring theme was "symbolic modeling
with learning outside the weights."

### 1.3 Prize structure (2026 ARC-AGI-2 track, competitions/2026/arc-agi-2)

Total **$700,000** for the static-grid track:
- **Progress Prizes $275,000**: 1st $75k, 2nd $50k, 3rd $40k, 4th $35k, 5th $25k,
  6th $20k, 7th $15k, 8th $15k.
- **Grand Prize $275,000**: awarded to the highest-scoring Solution Writeup on six
  criteria, "each criterion is scored on a scale from 0 (lowest) to 5 (highest)",
  final score averages all six. Artifacts due within 7 days of the submission
  deadline.
- **Bonus Prize $150,000**: "Awarded to the first eligible solution that scores at
  least 85% on the private evaluation set." "If not met, we intend to roll this
  forward to 2027."

(ARC-AGI-3 interactive track and the Paper Prize track were separate in 2026; the
ARC-AGI-3 $700k Grand Prize went unclaimed.)

### 1.4 Scoring metric (the exact rule, verbatim)

From competitions/2026/arc-agi-2:

> "For each task, you should predict exactly 2 outputs for every test input grid."
> "If any of the 2 predicted outputs matches the ground truth exactly, you score 1
> for that task, otherwise 0."
> "The final score is the average across all task test outputs."

This is **pass@2 at the task level**: two attempts per test input, success is
binary-per-task (the 2025 announcement calls it "a pass@2 system ... AI systems get
two attempts per task"). A valid answer is "a pixel-perfect description (color and
position) of the final task's output" (guide/1). Exact match only — shape, colors,
positions must all match; the scoring code ships on Kaggle and GitHub.

**Pixel correctness exists only as a diagnostic**: guide/1 — "Pixel correctness:
percentage of correctly identified pixels — used by some teams as a supplementary
diagnostic, not the official score."

**Efficiency metric** (arc-agi/2 page): ARC-AGI-2 added an efficiency dimension —
cost is "the most directly comparable between human and AI performance"; brute-force
search is explicitly against the spirit of the benchmark. On Kaggle this lands as
the hardware/runtime quota (1.6).

### 1.5 Dataset status (what is public now)

ARC-AGI-2 repo (github.com/arcprize/ARC-AGI-2, Apache-2.0):

| Set | Tasks | Public? | Used for |
|---|---|---|---|
| Training | 1,000 | Yes | learning the priors |
| Public Eval | 120 | Yes | testing your own system |
| Semi-Private Eval | 120 | No | Kaggle live leaderboard + Verified Leaderboard |
| Private Eval | 120 | No | final contest leaderboard, never exposed |

Format: JSON per task — `{"train": [{input, output} × 2–10, typically 3],
"test": [{input, output} × 1–3, typically 1]}`, grids are lists of lists of ints
0–9, 1×1 to 30×30. Success requires exactly correct outputs for all test inputs
including grid dimensions. All eval sets are calibrated to <1pp difficulty spread;
every eval task is solvable by ≥2 humans within 2 attempts; average human
performance on public eval ≈ 66%.
**Mortar currently holds only a 400-task subset of ARC-AGI-1 training** (data/arc_training/).

### 1.6 Evaluation environment

Two lanes, do not confuse them (policy page):

- **Kaggle competition lane** (the entry lane): "Solutions must be submitted via a
  Kaggle notebook and run in **<12 hours**" (policy). It is a code competition —
  "you submit a notebook, Kaggle runs it twice" (save-run validation, then the
  competition rerun on hidden tasks); the artifact is `submission.parquet`
  (docs.arcprize.org/arc-prize-2026.md). **"No internet access during evaluation"**
  — the 2026 archive states it flatly: "Internet access is not available during
  Kaggle evaluation (no API-based systems like GPT/Claude/etc.)". Accelerator
  options in the official starter kit: `cpu` (no GPU — "suitable for non-ML agents
  like the random starter"), T4×2, P100 (rtx6000 is ARC-AGI-3-exclusive). 2025
  precedent: L4×4 ≈ "$50 worth of compute per submission" (announcing-arc-prize-2025).
  Exact 2026 GPU-hours per track are on the Kaggle page only (JS-rendered; could
  not be read statically — flag).
- **Verified Leaderboard lane** (arcprize.org, non-Kaggle): "$10,000 USD is the
  maximum amount that can be spent on runtime costs, including calling commercial
  APIs"; one run per evaluation; commercial APIs require ">$10M USD gross
  revenue/mo"; reimbursements "up to $2,500" for verified high-score reproduction.
  Semi-private scores accepted only when Public and Semi-Private agree within
  **±3 percentage points for ARC-AGI-2** (±10pp for ARC-AGI-1).

### 1.7 Non-LLM / classical systems — legality (quotes)

- Policy page: "The leaderboard is **open to all model types**." (Multimodality is
  explicitly not required.)
- Official starter kit: the `cpu` accelerator exists precisely for "non-ML agents
  like the random starter" — non-ML agents are an expected, supported submission
  class.
- The Kaggle internet ban bans hosted APIs, not algorithms. guide/1 lists **DSL
  program synthesis** and **discrete program search** as first-class historical
  solution approaches; Chollet's stated hope is "combining discrete program search
  with deep-learning intuition."
- Open-source mandate (2026 archive, verbatim): "all code and methods authored by
  the submitter must be made open source under a permissive public domain license"
  (CC0 or MIT-0 cited), third-party code "must be available under, at least, an
  open source license which allows public sharing (eg. Apache-2.0, GPLv3)";
  "Participants must open source their solutions before receiving official private
  evaluation scores."

**Verdict: Mortar is legal and the rules actively favor its compute profile** — no
LLM in the answer path, CPU-class, sub-millisecond per task, tiny memory. What the
rules do NOT forgive is abstention scored as an answer (section 4).

---

## 2. MORTAR'S FIT

### 2.1 What Mortar is (competition-relevant summary)

Walls (SSD phrase/keyed tables) answered by BM25 + term-coverage gate; a tiny
closed-enum decider (tev1); graph traversal with first-class edges carrying
validity conditions; composition discovery under the M13 recurrence law; temporal
ledger + Monte Carlo futures; **no LLM in the answer path** — the stitcher is
optional and never invents facts; **honest abstention** as a first-class outcome
("UNKNOWN is a first-class answer, never silently upgraded"); audit trails citing
pair+cells for every claim. Sub-millisecond, CPU-only, <1 GB RAM class.

For ARC specifically: the ARC lane (arc_loader.py → arc_adapter.py → arc_draw.py →
arc_solve.py) maps grids into Mortar records (nouns/shapes/states/relations/
changes), hypothesizes a rule ONLY if it recurs consistently across ALL train pairs,
then applies the discovered rule to the test input. Scoring is external — the
engine never sees held-out truth.

### 2.2 Measured state (from the repo's own ledger)

- 2026-12-09 commit 1402232: "let mortar draw: generative operator vocabulary —
  **rerun 6/10 (honest)**" — on ARC-AGI-1 training tasks: 3 seed-42 tasks + 7
  seed-43 tasks, one pass, external scorer.
- Trajectory: first attempt 0/3 (transform vocabulary only) → drawing vocabulary
  added (draw_line, connect, extend, symmetrize, spiral, component_recolor,
  surround, fill_rect, stamp, count_place) → 6/10. The named gap: "the 93.5%
  structural class needs GENERATIVE DRAWING" (arc_solve.py header).
- Prior-art sweep committed (bba0ca2): 10 systems + open sweep, honest verdicts —
  closest relative is ACT-R declarative retrieval (verdict OVERLAPPING: "retrieve,
  don't generate" is established; Mortar's claim must rest on the gate, the graph,
  and the theory). No project = Mortar's exact shape.
- ARC-AGI-2 has **never been run**: the loader covers ARC-AGI-1, and only a
  400-task subset of its training set.

### 2.3 GAP ANALYSIS — what stands between Mortar and a legitimate entry

1. **The hidden-eval adapter.** Mortar has no Kaggle submission path at all. Needed:
   task JSON → predictions JSON → `submission.parquet` in a no-internet notebook
   that runs the whole hidden set inside the runtime cap, emitting **exactly 2
   outputs per test input** (the format rule Mortar's abstention law violates —
   see section 4). Plus a local harness that simulates the two-phase Kaggle run
   (save-run validation then hidden rerun).
2. **Operator vocabulary coverage.** Mortar's current ARC vocabulary is 5 transform
   ops + 10 drawing ops, discovered as single-parameter rules that must reproduce
   every train pair. ARC-AGI-2 is built specifically to break this: "symbolic
   interpretation", "compositional reasoning" (multiple interacting rules at once),
   and "contextual rule application" (same rules, different context) are the
   designed difficulty axes. Mortar's composition-discovery engine exists
   (composition_discovery.py, M13 recurrence law) but has never composed GRID
   operators into chains. This is the single biggest technical gap, and it is a
   research gap, not an engineering one.
3. **Data scale.** 400 ARC-AGI-1 tasks held → full 1,000 ARC-AGI-1 training set +
   120 public eval + (decide: ARC-AGI-2's 1,000 training + 120 eval) to be loaded
   and surveyed before any 2027 campaign claim is made.
4. **Compute constraints — favorable but must be proven.** Mortar runs CPU-class;
   the starter kit explicitly supports non-ML agents on CPU. The risk is not
   hardware, it is **time budget**: search depth on 30×30 grids must fit <12 h
   across 120 hidden tasks. Needs a measured wall-clock-per-task budget with a
   hard cutoff-and-fallback policy inside the notebook.
5. **Attempt budget management.** 2 predictions per test input, no feedback between
   the two. Mortar abstains when no rule recurs; the submission must instead spend
   both attempts on its two best-effort hypotheses (or one hypothesis + one
   size-matched structural default). The abstention law stays INTERNAL: it decides
   *which* fallback gets emitted and is reported in the writeup — it never leaves
   a blank on the leaderboard.
6. **Open-sourcing.** Prize eligibility requires CC0/MIT-0 for own code. Mortar is
   currently a private repo. Opensourcing the ARC lane (and whatever the wall
   layer the entry uses) is an **owner decision** and a prerequisite gate.
7. **The unknown 2027 shape.** If ARC-AGI-4 is interactive (as ARC-AGI-3 is) and
   the static-grid track is retired, Mortar's grid machinery ports to the record/
   wall paradigm but the whole interaction loop (explore/plan/act) is a new build.
   Watch the Q1 2027 announcement before committing the plan's shape.

---

## 3. ENTRY PLAN

Dates are provisional (2027 rules not yet published) and keyed to the observed
pattern: open late March, submissions due ~Nov 2, results ~Dec 4. Every milestone
is one pass, external scorer, honest ledger — no tuning-after-the-fact.

| # | Milestone | Window | Exit gate |
|---|---|---|---|
| M0 | Rules watch + registration: read the 2027 rules page the week it publishes; confirm tracks, Kaggle mechanics, compute limits, submission cadence; register the team account | Dec 2026 – Mar 2027 | 2027 rules digested into an addendum to this file; entry lane chosen |
| M1 | Full ARC-AGI-1 audit: load all 1,000 training tasks + 120 public eval; one-pass run of the current engine; refusal ledger produces the named gap list (which task classes abstain, and why) | Jan 2027 | full-set honest score published in-repo; gap list classified (vocabulary vs paradigm) |
| M2 | ARC-AGI-2 baseline: 1,000 ARC-AGI-2 training + 120 public eval loaded; one-pass honest number (expected: low single digits — recorded as-is) | Feb 2027 | first ARC-2 honest number committed; abstention rate measured |
| M3 | Compositional operator layer: composition_discovery over grid ops (rule chains, context-conditioned rules, symbolic-interpretation operators); the wall paradigm applied — operator compositions become wall entries keyed by observed structural motifs | Mar – May 2027 | ARC-2 public eval score ≥ ARC-1 score on re-run (no regression), with named remaining gap |
| M4 | Submission adapter + Kaggle harness: parquet format, 2-predictions-per-input emitter, fallback chain (no-rule → best-effort structural default), no-internet notebook, CPU profile, wall-clock budget with hard cutoff | May – Jun 2027 | end-to-end local dry run: 120 public tasks inside the time cap, format validated by the public scoring code |
| M5 | Overfitting guard: hold-out discipline (never iterate on the same 120), simulated semi-private split, public-vs-private gap check (the ±3pp rule means ANY public-eval tuning is a liability) | Jul 2027 | gap < 3pp across two disjoint hold-outs |
| M6 | Live campaign: submit during the open window under the daily cadence; every submission logged with its hypothesis; writeup drafted in parallel (Grand Prize = writeup-scored — the honesty gate is a paper-grade story) | Aug – Oct 2027 | final submission ≤ deadline; writeup ≤ 7 days after |
| — | Deadline (assumed) | ~Nov 2, 2027 | — |

**Parallel lane — the Paper Prize.** Mortar's competitive story is not the score; it
is the honesty gate (refusal pressure, abstention as measured signal, evidence
classes) applied to ARC-AGI-2 — "ideas matter more than raw score" is the stated
paper-track criterion (2025 announcement). A credible paper with a modest score is
the respectable outcome; a leaderboard row of zeros is not. Plan for the paper as
the primary deliverable, the leaderboard as the stretch.

**Owner gates required before M4:** open-source license decision (CC0/MIT-0),
Kaggle account, and confirmation that publishing the ARC lane does not leak
anything the owner wants private.

### Honest risk section — what makes an entry embarrassing rather than respectable

- **Abstaining on 90% of hidden tasks.** On the leaderboard that is literally a ~0%
  score (section 4). The mitigation is structural: abstention NEVER reaches the
  submission surface; it drives fallback selection and the writeup narrative. The
  embarrassing failure mode is submitting raw abstention "as a statement". Don't.
- **ARC-2's designed difficulty axes are outside the current paradigm.** Symbolic
  interpretation and contextual rules may simply not fall out of recurrence-based
  single-rule discovery. If M3 stalls, the honest response is to scope the entry to
  what Mortar honestly solves and let the score be what it is — with the paper
  carrying the contribution. A double-digit ARC-2 score from a CPU-only no-LLM
  system would itself be a result (2nd-place paper in 2026 was a 76M-param model
  at 35.69% public).
- **Public-eval overfitting.** The ±3pp semi-private agreement rule means tuned-to-
  death submissions get caught and the score may be refused. The hold-out
  discipline in M5 is not optional.
- **Time-cap blowout.** Search that hits the notebook runtime cap mid-run scores
  zero on everything after the cutoff. Hard per-task budgets with an ordered
  fallback are mandatory in the harness.
- **The 2027 edition may not have a static-grid track** (ARC-AGI-4 is announced as
  a new benchmark; if interactive, the plan pivots in M0 — a month's notice, a
  different build).
- **Small-sample noise.** 120 tasks: each task is 0.83pp. Differences under ~5pp
  across runs are noise; never claim progress from them.

---

## 4. RULES-LAWYERING — abstention / no-answer scoring

What the rules actually say (verbatim, competitions/2026/arc-agi-2 — the best
available template for 2027):

> "For each task, you should predict exactly 2 outputs for every test input grid."
> "If any of the 2 predicted outputs matches the ground truth exactly, you score 1
> for that task, otherwise 0."
> "The final score is the average across all task test outputs."

Consequences, read carefully:

1. **There is no abstention channel.** The submission format REQUIRES two grids per
   test input. A blank/missing answer simply "matches the ground truth" — no — so
   it scores 0.
2. **A blank scores exactly the same as a wrong answer.** 0 either way. There is no
   honesty credit, no penalty asymmetry, no "abstention beats wrongness" rule
   anywhere in the 2026 rules, the policy page, or the guide. (The policy page's
   scoring section addresses agreement between eval sets, not abstention; the
   results-analysis blog does not mention partial credit at all.)
3. **No partial grid credit in the official score.** Pixel-overlap exists only as a
   supplementary diagnostic (guide/1). A grid that is 95% right scores the same 0
   as a blank grid.
4. **The two attempts are per test input and both are visible to the scorer** —
   "if ANY of the 2 predicted outputs matches the ground truth exactly, you score
   1". So the two slots should carry two DIFFERENT hypotheses, never two copies.
   (2025 announcement: pass@2 exists "to account for the fact that certain tasks
   have explicit ambiguity" — the ambiguity is answered by offering two outputs,
   not by declining to answer.)

**Verdict for Mortar: honest abstention is FATAL as a submission behavior and
COMPETITIVE as an internal policy.** On the leaderboard, every abstention is a
certain 0; the only winning move is to always emit best-effort predictions for both
slots. Internally, the abstention law is Mortar's edge: it is the measured signal
that (a) ranks which tasks get the search budget, (b) selects which fallback
hypotheses fill the two slots, (c) sizes the confidence reported in the writeup,
and (d) is itself the paper's subject. The architecture that survives contact with
this rule set: abstain internally → choose fallback → emit both → report the
abstention rate honestly in the writeup. The one thing Mortar must never do on a
scoreboard is leave a blank.

---

## Sources (all read 2026-12-09)

- https://arcprize.org/arc-agi/2/ — benchmark, dataset table, efficiency metric
- https://arcprize.org/competitions/2026 — edition status, winners, "back in 2027"
- https://arcprize.org/competitions/2026/archive — 2026 dates, open-source mandate
- https://arcprize.org/competitions/2026/arc-agi-2 — track rules, scoring verbatim, $700k
- https://arcprize.org/policy — Verified Leaderboard rules, $10k cap, "open to all model types", <12h
- https://arcprize.org/guide + /guide/1 — task format, scoring methods, solution approaches
- https://arcprize.org/blog/announcing-arc-prize-2025 — 2025 dates/prizes/L4×4
- https://arcprize.org/blog/arc-prize-2026-results-analysis — participation, winners' methods
- https://docs.arcprize.org/arc-prize-2026.md — starter kit: parquet, accelerators, daily submission
- https://github.com/arcprize/ARC-AGI-2 — public data counts, format, license
- Unverified (JS-rendered): exact Kaggle per-track GPU-hours and the numeric daily
  submission cap for 2026 — read when M0 registers (Kaggle rules page).
