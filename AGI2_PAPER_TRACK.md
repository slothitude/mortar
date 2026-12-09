# AGI-2 PAPER TRACK — the day's measured contributions, consolidated for the submission narrative

2026-12-10. Lane: PAPER-TRACK. Everything measured today becomes a paper. This file
is the single narrative the M6 writeup (COMPETITION_PLAN.md: the Grand Prize is
writeup-scored — the honesty gate IS a paper-grade story) draws from. Every number
below is sourced to a committed findings file + commit hash. Nothing is invented;
r5 has since landed (829e898) and its section is filled; the declared r6 space
stands open. 0 LLM calls in any measurement cited.

---

## 1. TITLE + ABSTRACT

**Working title: "Organs Emerge Through Scope Discipline: an Honest-Refusal Entry for ARC-AGI-2"**

*Abstract.* We present one day of measured research on ARC-AGI-2 in which the only
score-climbing lever was a discipline about SIZE: shrink the hypothesis vocabulary
until it is the size of the evidence, and let a reproduction law (M13 — one rule must
reproduce every demonstration pair) do the refusing. The world-loop climb went
0/20 → 1/20 → 1/20 → 2/20 across four rounds (a430544 → 23ecc9f → 6a9b1ed → f6a13ae),
each step named before it ran and each step regression-proved against the previous
round's solve: global operators ground nothing; object-scoped acts bound the first
body; grid row/column "position clocks" measured absent; and the one real win came
from the WITHIN-GRID chain order (a chain-reversal mirror rule, exact on the held-out
output), not the episode sequence. The same clock machinery that reproduces seven
real-world trading calendars at survival 0.82–1.00 against 0.17 chance failed to bind
anywhere on ARC's grid axes — one machinery, two consumers, a two-sided verdict that
is itself the method contribution: ARC's time is ORDER (the chain an object sits on),
not POSITION (the row it sits in). Every abstention is measured, named, and carried
forward as the next round's declared target, including the two order-grammar limits
(branching ink, conditional pairwise swaps) r5 then attacked: the tree bound as a
RELATIONAL junction frame (99caaf76 solved), the 6/1 swap condition honestly stayed
closed after eliminating six condition classes. Nothing was tuned after peeking; the pricing-free
and pricing-free-of-LLM properties hold everywhere; and the day's seven trading
hypotheses were all killed by the same replayable benchmark (KingCoin, 7.15%/yr,
maxDD −25.6%) — the honest-negative ledger is presented as part of the contribution,
not as its absence.

---

## 2. THE MEASURED CONTRIBUTIONS

### (a) The world-loop climb: 0/20 → 1/20 → 1/20 → 2/20 → 3/20

The owner's thesis under test: the game loop IS the ARC solver — train pairs become
ledger episodes, the transformation rule becomes a BODY (a bound assembly of
transformation-organs), the test prediction is world PROJECTION. Identical 20-task
cohorts throughout (ARC-1 seed-44 x10 + AGI-2 seed-45 x10, identical IDs every round).

| round | score | the named discovery | evidence |
|---|---|---|---|
| r1 | **0/20** | **The organ-episode mapping is the bottleneck.** Every organ was a global, position-free grid→grid function; 55/55 episodes carry content-dependent change records (832 total: BECAME 475, MOVED 189, ADDED 84, REMOVED 59, CROPPED 18, RESIZED 7). Composition of position-free functions is position-free — the binder never got to be the bottleneck. The loop MACHINERY is sound (time law held 55/55; one 3-organ body genuinely bound on aabf363d and missed the test — M13's 2-episode underdetermination blind spot, unchanged since). 829 s wall. | ARC_WORLDLOOP_FINDINGS.md · a430544 |
| r2 | **1/20** (aabf363d) | **Object-scoped acts are the right grain.** Organ = (object-signature scope, act form, measured parameters); relational scopes (single-cell, dominant-unique) imported from the selector lane. The first bound body is a relational rule with no constant parameter — "the dominant object BECAME the single-cell marker's color; the marker was REMOVED" — projected exactly. 18/20 tasks yield consistent per-object acts (r1: 0/20 had ANY organ ground ANY episode). 0.2 s wall (r1: 829 s). Failure taxonomy measured: 13 added-ink-no-source, 3 partial bindings, 2 canvas-law-unavailable. | ARC_WORLDLOOP_FINDINGS.md §6-8 · 23ecc9f |
| r3 | **1/20** (identical, regression clean, improvements: none) | **ARC position-clocks are ABSENT.** Grid row/column axes are NOT calendar-like: 19/20 tasks carry change events but the best axis clock per task is weak in 16 (survival 0.53–0.90 vs chance 0.50–0.67 — a boundary artifact, not a schedule); only 3/20 carry a REAL cell-clock and in all three the clock had nothing to scope (added-ink tasks). Clock-scoped bodies bound in 0 of 19 attempts; periodic-translation destinations genuinely exercised (53–98 wrap destinations proposed per attempt), none survived M13. The wall's verdict: "the time domain of an ARC pattern lives in ORDER (the chain, the path, the episode sequence), not in a row/column modulus." | TEMPORAL_BINDING_FINDINGS.md §4 · 6a9b1ed |
| r4 | **2/20** (aabf363d + 5792cb4d) | **Chain-order is REAL; episode-order is ABSENT.** Pre-registered grammar (5 rules, 3 order axes, attempt order, refusals — all declared before the run). The chain layer produced exactly ONE bind in 19 attempts: 5792cb4d, chainpath axis, mirror map — the task is a chain REVERSAL (pair 0: one 8-cell chainpath reading 4,7,1,6,5,6,1,2 forward, 2,1,6,5,6,1,7,4 mirrored; pair 1: the same on 12 cells; ONE rule, every chain, every episode; the test input's 28-cell chainpath mirrored hit the held-out output exactly). The episode layer produced ZERO binds in 19 attempts (in-episode signature ambiguity + holes refuse every R3/R4/R5 attempt). The declared controls (rowmajor/colmajor) never bound; the rotations and slides never bound. 0.8 s wall. | ARC_WORLDLOOP_R4_FINDINGS.md · f6a13ae |
| r5 | **3/20** (aabf363d + 5792cb4d + 99caaf76) | **The tree's binding structure is RELATIONAL, not temporal.** Pre-registered two layers (tree TA-TD/TE, pairwise PA-PD). Exactly one delta: 99caaf76 abstained -> SOLVED (slot 1, exact) — every tree slides toward its short side until the short arm's tip lands on the grid edge, and the junction's opposite arms swap colors (U<->D, L<->R); TD/TE alone refused M13; traversal mirrors and degree recolors bound nothing. f341894c honestly refused: exactly 7/18 dominoes swap, all four condition classes + 7-alignment + distance-to-7 eliminated — the discriminator remains unnamed and names r6. 0.9 s wall, deterministic, reproduced 3x. | ARC_WORLDLOOP_R5_FINDINGS.md · 829e898 |

**The sharpened law (the paper's sentence):** ARC's binding order is the chain an
object sits ON, not the episode it sits IN.

**Regression proofs (every step carries one):**
- r2 re-ran r1's file untouched; 0/20 stays reproducible; r2's solve is the exact
  task whose r1 body bound on real train evidence and missed — vocabulary closed it,
  not luck (ARC_WORLDLOOP_FINDINGS §8, 23ecc9f).
- r3 ran the r2 path FIRST, imported and untouched — aabf363d prints
  `r2 path: BOUND (71 act(s)) — r3 adds nothing (no-regression law)`; all 19 r2
  abstentions stayed abstentions; `REGRESSION CHECK: CLEAN (none)` printed by the run
  (TEMPORAL_BINDING_FINDINGS §4, 6a9b1ed).
- r4 re-measured BOTH priors live on the same code path: r2 live 1/20, r3 live 1/20
  (matches its recorded 1/20), `REGRESSION vs r2: CLEAN (none)` · `vs r3: CLEAN
  (none)`; improvements exactly ['5792cb4d']; no verdict degraded
  (ARC_WORLDLOOP_R4_FINDINGS §3, f6a13ae).

### (b) The temporal binding wall — one machinery, two consumers

The wall (temporal_binding.py, pure stdlib, deterministic): events along an AXIS →
periodic structure over them → a survival test that says the structure is real →
application rules SCOPED by it. The axis is interchangeable: calendar dates (trading)
or integer indices (ARC grid rows/columns, episode order). The declared REAL bar: the
WORSE of {hold, m13-chunks mean} must clear 2x chance (0.333) by ≥ 0.15 — tested on
both measures so a clock cannot buy REAL with its fitted chunk alone.

**The trading consumer — the 7/7 clock reproduction table** (ledger ex-div dates, gym
hygiene clip; quoted [2b] = the gym's numbers, measured = the wall's; **7/7 exact on
(n, months, holds)**):

| ticker | ex-div dates wall [2b] | month-clock wall [2b] | holds wall [2b] | survival wall [2b] | chance | m13-chunks mean | refit agreement | verdict |
|---|---|---|---|---|---|---|---|---|
| BHP | 40 [40] | Mar/Sep [Mar/Sep] | 33/40 [33/40] | 0.82 [0.82] | 0.17 | 0.83 | 20/20 | REAL |
| CBA | 39 [39] | Feb/Aug [Feb/Aug] | 39/39 [39/39] | 1.00 [1.00] | 0.17 | 1.00 | 20/20 | REAL |
| WBC | 39 [39] | May/Nov [May/Nov] | 39/39 [39/39] | 1.00 [1.00] | 0.17 | 1.00 | 20/20 | REAL |
| NST | 30 [30] | Mar/Sep [Mar/Sep] | 25/30 [25/30] | 0.83 [0.83] | 0.17 | 0.81 | 15/15 | REAL |
| CSL | 40 [40] | Mar/Sep [Mar/Sep] | 40/40 [40/40] | 1.00 [1.00] | 0.17 | 0.80 | 20/20 | REAL |
| JBH | 40 [40] | Feb/Aug [Feb/Aug] | 39/40 [39/40] | 0.97 [0.97] | 0.17 | 0.97 | 20/20 | REAL |
| CHC | 39 [39] | Jun/Dec [Jun/Dec] | 39/39 [39/39] | 1.00 [1.00] | 0.17 | 1.00 | 20/20 | REAL |

Blind control (the method's teeth): on the 2nd-percentile overnight-gap tail — ledger
never opened — the same machinery finds the same month-clocks at 0.27–0.41, and 3/7 of
them (CBA, WBC, JBH) clear the REAL bar blind. That is the gym's attribution-bait
warning made mechanical: a blind REAL is why the gym opens the ledger only afterwards.
The ledger clocks (0.82–1.00) are the real ones. (TEMPORAL_BINDING_FINDINGS §2,
6a9b1ed; SEAL_GYM_FINDINGS 2a/2b, b82eb2e.)

**The ARC consumer is r3** (above): the same wall, run on grid-index and
act-occurrence axes, bound nothing — 0 clock-scoped bodies in 19 attempts.

**The two-sided verdict, as method:** trading = position on the calendar axis, REAL
(a pattern is a shape with a schedule); ARC = order, now measured, with the axis NAMED
(the chainpath, not the episode sequence). One machinery, two consumers, one honest
answer on each side — including a REAL bar that survives blind refits on one side and
refuses to fire on the other. The wall's REAL bar is further proposed as the reusable
admission gate for any future "clock" claim in any lane (TEMPORAL_BINDING_FINDINGS §5).

### (c) Sprite selectors (the zoom-source law) + the contextual basis findings

**Sprite selectors** (ARC_SPRITE_SELECTOR.md · arc_selectors.py · 74d15a4): the
extraction class ce602527 is solved by a RELATION, not a property — the **zoom-source
law**: every failing grid contains a big structure that is a 2x-scaled (both dims,
dihedral allowed) image of one small sprite's pattern, clipped by the grid edges; the
output is the bbox window of the small complete ORIGINAL. ce602527: all 4 train pairs
reproduced by one declared selector, test prediction exact — SOLVED (the shipped
engine abstained). All eight per-sprite filter families died with measured causes
(color, size-rank, twins, symmetry, density, holes, positional relations,
stretched-structure — a 26-feature uniqueness-disciplined sweep reached 3/4, nothing
4/4: the selector had to be relational). Breadth honestly measured: **0/10** on the
fresh seed-46 draw — and the decomposition is the finding: **0/10 fresh tasks are
extraction-class at all** (no train output is a sprite window); the class is rare and
needs a targeted class-detector (output dims differ + output is a subwindow), not a
bigger sample. Ambiguity abstains by law.

**Contextual basis** (ARC_CONTEXT_FINDINGS.md · arc_context_research.py · ce5c354):
on 30 AGI-2 training tasks whose FULL global rule search fails (declared seed-45
sample, 85 same-dims pairs), a 13-kind / 59-setting per-cell scope vocabulary
partitions changed-vs-unchanged perfectly on only **6 tasks** — color 5/30 (16.7%,
COVERED by the predicates lane) and **enclosed-hole 1/30 (3.3%, OUTSIDE — the only
outside basis that fired, verified exact on 00dbd492)**. **24/30 (80%) null**: no
single feature, and a declared color-x-basis conjunction pass (490 settings) on the
nulls found zero. The hypothesised bases — row/col bands, shape-interior, cell parity,
distance-from-marker, edge rings, quadrants, adjacency — measured **ZERO**; adding
them would have bought nothing. The null decomposition names where AGI-2's context
actually lives: multi-valued per-cell recolors 12/24, newly-drawn structure 11/24,
two-way swaps 10/24, pair-local parameter maps 8/24. **Top-3 build targets, ranked by
measured frequency:** (1) per-cell decision recolors, (2) object-relative generative
drawing, (3) enclosed-region selection (ranked first on build cost).

**The contextual axis has a first build already** (entry r2, arc_round2.py ·
f4621db): targets 1+2 landed as operators under the standing M13 contract —
**cohort 2/30** (9772c176 solved by object_relative_draw — the halos-and-tips task the
findings' worked example; d511f180 solved by cell_decision_recolor), fresh cohort
0/10, regression clean. The other 28 abstentions stand as named.

**The probes' grid results** (agi2_probes.py · 8cbcfd4) — the gap analysis's three
declared smallest experiments, all run:
- **Symbolic interpretation: a paradigm gap.** Color-canonicalization collapse
  **0/3,083 structural pairs** — symbols carry non-relabeling semantics (counting,
  ordering, direction); the gap is not one operator wide.
- **Compositional reasoning: a vocabulary gap, not a depth gap.** Matched A/B cohorts
  (10 ARC-1 vs 10 new AGI-2 tasks): **0%/0%** at depth ≤3, and the depth-4 re-run
  added zero chains.
- **Contextual rules: the basis lives elsewhere.** Conditional-collapse
  **16/3,083 pairs (0.52%)** for the color/size subset family, pair-set identical to
  the relation-record predicates — the basis work above is what the 0.52% pointed at.

Adjacent same-day AGI-2 contact, for the record: primitive breadth 1/2 named closers,
fresh 1/10, AGI-2 first contact 0/5 (8912890); the audit-named semantic operators
wave-3, cohort 0/10, 2,110 new settings, 0 false positives, M13 held everywhere
(aaa5221, arc_wave3_results.md).

### (d) The honest-refusal ledger as a contribution

Every abstention in the day's runs is MEASURED (the exact refusal stage and cause are
printed by the runs, not inferred afterwards) and NAMED (each one carries its closure
condition). The refusal ledger is the next round's work order:

**The r4 abstention partition (19 tasks, measured, not assumed)** —
ARC_WORLDLOOP_R4_FINDINGS §1:
- 8 tasks: canvas change (CROPPED/RESIZED) — the chain layer refuses by law.
- 8 tasks: added ink with no input source — no map/slide conjures ink.
- 3 order candidates (5792cb4d, 99caaf76, f341894c): 5792cb4d solved by the
  chainpath mirror (r4); 99caaf76 then solved by the junction frame (r5); f341894c
  abstained with a measured cause that NAMES r6 (the swap condition is a derivation
  problem, not a clock).

**The named r5 slots (RESULTS — landed 2026-12-10, commit `829e898`, ARC_WORLDLOOP_R5_FINDINGS.md):**
1. **Branching-ink relational acts: BOUND — 99caaf76 SOLVED (slot 1, exact).** Not as
   order: a relational compound — every tree slides toward its short side until the
   short arm's tip lands on the grid edge, and the junction's distance-1 cells swap
   colors with their opposite arms (U<->D, L<->R); non-tree ink rides the nearest
   tree. TD alone and TE alone both refused M13; traversal mirrors and degree
   recolors bound nothing — the chain mirror's true tree generalization is the
   junction-anchored arm correspondence.
2. **Conditional pairwise acts: NOT bound — the honest FAIL, as pre-registered.**
   Colors literally 6 and 1; exactly 7 of 18 dominoes swap (3/2/2), counts preserved;
   ALL FOUR declared condition classes refused (color-pair set, all-pairs control,
   orientation/first-color, row/col band), plus 7-alignment and distance-to-7 — the
   swap discriminator remains unnamed.
3. **World-loop verdict after r5: 3/20** (aabf363d, 5792cb4d, 99caaf76), regression
   CLEAN vs r2/r3/r4, deterministic re-run reproduced 3x. The temporal wall's final
   cell: on trees-and-conditions the binding structure is RELATIONAL, not temporal —
   the tree half is REAL (junction frame: opposite arms + short-side-to-edge
   destination), the condition half stays CLOSED.
4. **The named r6 closures:** (a) f341894c's swap condition needs a derivation
   vocabulary (matching/partition over dominoes, or a system read off the 7s'
   arrangement); (b) 17829a00 has unique-junction trees but all 16 declared tree acts
   refused — its acts are outside the set; (c) 7d7772cc and e45ef808 carry branching
   ink WITHOUT a unique max-degree junction (new named refusal) — needs a
   tie-break/multi-junction frame; (d) the 16 canvas-change/added-ink tasks remain
   outside every act vocabulary (unchanged from r4).

**The named r6 space (declared, unrun):** added-ink generators (8 tasks no order rule
can touch) and crop-canvas tasks (8 more) — 16 of 20 tasks sit outside every act
vocabulary so far. This is the declared act-vocabulary gap: ARC's largest class is
generative drawing and extraction, which is arc_draw's and the selectors lane's
territory arriving through the object lens.

**The standing registry pattern** (FAILURES.md): 32 entries, 23 OPEN / 9
CLOSED-by-later-work, each with ID · experiment · what failed · the named reason ·
evidence commit · what would close it · status. The culture rule the paper keeps:
refusals are counted, near-misses are named with their nearest-miss evidence, crashes
are never dressed as abstentions (one implementation defect in the whole ledger,
F-006, and it is recorded as a crash), and negatives carry the same commit ceremony
as positives.

---

## 3. THE HONESTY LEDGER — the day's full kill/solve table

### 3.1 The verdict benchmark first: KingCoin

The owner christened and founded the coin the same day (81c0657): **the LP share of a
constant-product VAS:PMGOLD pool — x·y = k, 50/50 at mint, and under Amendment I
(d4c665a) it NEVER re-equalises.** The no-flow pool is buy-and-hold: fixed share
counts. Measured replay over 4,034 shared sessions (2011-01-05 → 2026-12-09):
**CAGR 7.15%/yr, maxDD −25.6%, x3.00, ending weight VAS 31%/PMGOLD 69%.** Every
options study replays the constitution BEFORE using it ("KingCoin replay check
first") and all four replays match. The amendment's cost is measured, not asserted:
0.10pp/yr of forgone harvest gross, beats the daily rule net of brokerage, empty CGT
journal by law; the price is a deeper maxDD (−25.6% vs −19.6%). The coin's second
identity (ee717f8): AUD:KingCoin = 1/NAV → **~6.7%/yr true wealth-inflation**, against
the ABS CPI's claimed ~2.5–4%. (HOUSE_BANK_COIN.md; the pool never trades, which is
why it is the clean bar.)

### 3.2 The kill table — 7 strategies, 7 kills

One row per strategy; option arms shown inside the row; every number is the study's
own primary-window, headline-markup figure from its committed findings file. The two
gym hypotheses were judged against VAS under the standing-pair law (fb34f5f) BEFORE
the coin existed (commits cdf06e0/718758f precede 81c0657); their KingCoin comparison
is the derived arithmetic shown for completeness, at their own windows.

| # | strategy | CAGR (window) | maxDD | verdict | commit |
|---|---|---|---|---|---|
| 1 | **BHP wheel** (CSP → covered call, delta-0.30, 45/30 DTE) | **+2.15%/yr** x1.15 headline (sweep-robust: +0.86 / +2.15 / +2.89) | **−15.06%** (~44% in market) | LOST — KingCoin +7.15%/−25.6% beats it by 4.3pp/yr even at the most generous markup; also loses to VAS +3.97% and to its own underlying BHP RAW +2.76% | bbc15ac |
| 2 | **BHP event straddle** (ex-div + results windows, walk-forward) | **−2.75%/yr** x1.15 headline (sweep: +1.00 / −2.75 / −8.46) | **−54.3%** | LOST — 62 windows bought $60,023 of premium, got $56,462 back; the pricing-free move test agrees (mean move 7.56% vs 9.36% breakeven) — it is the premium, not the pricing | 001cc69 |
| 3 | **BHP iron condor — ARM A "always"** (delta-0.20, $5 wings) | **RUINED** (−4,335 final on $10k; CAGR past bankruptcy meaningless) | **−144.2%** (marked-equity artifact) | LOST — bankrupt in-sample; win rate 1.6% over 188 cycles; collected $9,222, paid $20,649 | d57ddaa |
| 4 | **BHP iron condor — ARM B "quiet-window"** (the REAL calendar as filter) | **−5.88%/yr** | **−62.7%** | LOST — the calendar IS a real filter (danger-window cycles lost ~$7–9k inside ARM A; skipping them keeps the pool alive) but its value is "lose less", not "win" | d57ddaa |
| 5 | **CBA iron condor** (the lib sweep's cleanest plumbing pass) | ARM A: **RUINED** (−4,244), maxDD −143.1%, win 9.6% · ARM B: **−7.61%/yr**, maxDD −72.3% | as listed | LOST both arms, both readings (net reading: −3,529 RUINED / −7.18%/yr) — "PAYS the plumbing" and "WINS walk-forward" are different claims and this study separated them | 3357049 |
| 6 | **CSL iron condor** (strongest clock in the house: 1.00 vs 0.17) | ARM A: **RUINED** (−2,303), maxDD −125.1%, win 23.4% · ARM B: **−8.51%/yr**, maxDD −77.7% | as listed | LOST both arms — even the house's strongest REAL clock, trading a premium that clears its round trip, cannot win | 3357049 |
| 7 | **Gym calendar trades** (rally-into-ex-div, 7 tickers, walk-forward, no lookahead) | **+0.42%/yr** composite (2011-01-01 → 2026-12-09) vs VAS +3.95% → LOST by 3.53pp/yr; derived vs the coin's 7.15%: trails by ~6.7pp | per-ticker equity x0.25–x3.71 (WBC x0.25 the kill) | LOST — win-rate 50.6% (inside the drift band), mean trade +0.13% vs +0.55% drift; the pre-dividend rally is absent on 6 of 7 tapes; the only winner (JBH) wins on results season, not the dividend clock — a confound, named | cdf06e0 |

Supplementary kill, same family (added for completeness, judged vs VAS pre-coin):
**the staggered rotation** (always-in-the-accumulation-window) — **−17.53%/yr** net vs
VAS +4.65%, LOST by 22.18pp/yr, **maxDD −97.0%**; the window itself is a
negative-expectancy holding, so rotating who holds it just rotates the loss (718758f).

**The honest pattern across all seven:** every kill is a pre-registered protocol whose
FAIL was declared a fine outcome before the run; nothing was tuned toward success;
premiums are proxy-grade (rv60 x 1.15, swept 1.00/1.15/1.30, three columns, no
cherry-picking); the REAL clocks repeatedly proved to be real FILTERS (skipping
danger windows is the difference between bankruptcy and survival on all three
tickers) and never a source of edge — the day's most reusable trading sentence is
**"the calendar can keep you alive; it cannot make you win."**

### 3.3 The solve table

| solve | what bound | round | commit |
|---|---|---|---|
| **aabf363d** (ARC-1 seed-44) | dominant object BECAME the single-cell marker's color + 1x1 objects REMOVED — object-scoped relational body, M13-exact over both episodes | r2 (held by r3, r4 via the untouched r2 path) | 23ecc9f |
| **5792cb4d** (AGI-2 seed-45) | chainpath MIRROR — chain reversal; ONE rule, every chain, every episode; exact on the held-out 28-cell test chain | r4 | f6a13ae |
| ce602527 (sprite lane) | zoom-source relational selector (all 4 train pairs, one law) | selector lane | 74d15a4 |
| 9772c176 (contextual) | object_relative_draw — halos + extension tips drawn from each object's own geometry | entry r2 | f4621db |
| d511f180 (contextual) | cell_decision_recolor — per-cell decision recolor | entry r2 | f4621db |

### 3.4 Every correction made today (the credibility section)

Corrections are ledgered with the same ceremony as results. Four this day:

1. **The sqrt mislabel** (240f533). HOUSE_BANK_FINDINGS' founding composite
   √(VAS×PMGOLD) was labelled "never rebalanced" — wrong: that index compounds like a
   CONTINUOUSLY rebalanced 50/50 (which is why it ran 6.62%/−19.5% and why the daily
   rule could "beat" it). The truly never-rebalanced pool — the coin's law under
   Amendment I — is buy-and-hold: **7.15%/yr, maxDD −25.6%**. The founding section is
   kept as written with the correction note, per the ledger's append-only spirit.
   Every downstream document uses the corrected numbers; all four options studies and
   the lib sweep replay the corrected bar.
2. **The ledger rewrite fix** (a3fe93e). The mint ledger was being rewritten in
   place; Amendment II's commit fixed it to **append-only**
   (data/house_bank/mint_ledger.jsonl), and redemption events got their own journal
   (redemptions.jsonl). Custody law (90cc93a): the ledger stays with the KingCoin
   broker — single custodian, every event signed and prev-hash chained
   (tamper-EVIDENT, not tamper-PROOF; the honest trade is stated in the constitution).
3. **The arc_solve recovery** (af4a5a8). Commit f4621db (entry r2) REPLACED
   arc_physics's hook registration in arc_solve.py instead of appending below it, so
   HEAD searched no physics vocabulary at all — contradicting both lanes' declared
   search order. The working tree already held the correct registration; it was
   recovered, restored, and committed with the full history in the message.
4. **The lib-sweep units error** (9ef020d). An earlier draft compared per-share
   option credits against per-contract costs and wrongly failed every ticker; caught,
   fixed, and the units line now lives in the script header. (LIB_FINDINGS §3, which
   also carries the day's false-positive calibration point: PMGOLD "found" a Mar/Aug
   clock on crash gaps — wall-REAL, correctly read as NONE, because the wall needs a
   ledger.)

Honesty infrastructure carried by every run cited here: 0 LLM calls; external scorer
(arc_solve.score) runs LAST; test outputs touched by nothing else; pre-registration
printed by the runs; every survival travels with its chance level; ugly m13-chunks
minima printed, not smoothed; proxy premiums and ASSUMED dates labelled everywhere
they are used.

---

## 4. WHAT REMAINS OPEN

- **The r5 slots (pending — never a result here):** branching-ink relational acts
  (99caaf76) and conditional pairwise acts (f341894c). The final world-loop number
  for the entry package waits on this lane's own findings file.
- **The named r6 space:** added-ink generators (8 tasks) + crop-canvas tasks (8
  tasks) — 16 of the 20-cohort tasks no act vocabulary so far touches; the declared
  act-vocabulary gap.
- **Contextual-basis targets:** #1 (per-cell decision recolors) and #2
  (object-relative drawing) have a first build — cohort 2/30, fresh 0/10 (f4621db);
  the remaining 28 cohort abstentions stand as named. Target #3 (the enclosed-hole
  basis, verified exact on 00dbd492 in the research) is **still unbuilt** — 00dbd492
  abstained in the entry-r2 run.
- **The symbolic axis:** canonicalization collapse 0/3,083 (8cbcfd4) says the gap is
  paradigm-wide — counting/ordering/direction semantics, not relabels. The semantic
  operators are the open build.
- **P1 — real quotes (IBKR paper chains):** every option premium in the day's studies
  is proxy-grade (rv60 x 1.15, no smile, European pricing, American early assignment
  unmodeled); option listings unverified for NST/JBH/CHC/VAS/PMGOLD. The next claim
  ("CBA condors pay at 1 lot") is a live-quote question, not a backtest question
  (LIB_FINDINGS §5).
- **Efficiency-axis caps on AGI-2-sized canvases** (ARC_AGI2_GAP_ANALYSIS §3.4): the
  eval set skews 20x20–30x30; Mortar's declared caps are asserted from ARC-1
  experience and must be MEASURED on AGI-2 sizes before the efficiency claim is made.
- **The full-set honest number (plan M2, Feb 2027):** nothing today touched the full
  1,000/120 sets beyond declared samples; the one-pass baseline is still to run.
- **Hold-out discipline (gap analysis §1.1, FAILURES F-009):** ARC-1's eval split is
  burned (376/400 of its tasks sit in AGI-2 training); a clean hold-out must come
  from AGI-2's own training pool held back by ID; 6 tasks sit in BOTH public evals
  (any ARC-1-vs-AGI-2 comparison is 5pp-contaminated).

---

## 5. SUBMISSION CHECKLIST — what the entry package still needs

1. **Final world-loop number for this cycle** — r5 landed 3/20 (commit `829e898`); the
   headline climbs to 3/20 with the r6 space declared (derivation vocabulary,
   multi-junction frames, the 16 canvas/added-ink tasks), per the
   nothing-invented law.
2. **The probes' grid results referenced** (in hand, 8cbcfd4): symbolic 0/3,083
   collapse; compositional 0%/0% at depth ≤3 with depth-4 adding zero; contextual
   16/3,083 (0.52%). These three numbers are the gap analysis's axis measurements and
   belong in the writeup's motivation section.
3. **From the gap analysis, still unrun:** the efficiency-cap measurement on
   AGI-2-sized canvases (§3.4); the full-set one-pass honest number (plan M2).
4. **Format work (plan M4):** the parquet submission adapter, 2-predictions-per-input
   emitter, fallback chain, no-internet notebook, CPU profile, wall-clock budget —
   none of it exists yet; the readme's "3 trials" vs the competition's pass@2 (2) is
   the rule to encode.
5. **License decision (owner gate before M4):** CC0/MIT-0 for own code per the plan;
   the AGI-2 data is Apache-2.0 with the LICENSE retained in data/arc_agi2/ and
   provenance commit f3283f72 recorded (ARC_AGI2_GAP_ANALYSIS §5).
6. **The honesty appendix — assemble from this file:** the kill table (§3.2), the
   solve table (§3.3), the corrections (§3.4), and the abstention partition
   (§2d) are already written; the writeup-scored Grand Prize (plan M6) is exactly
   this ledger, narrated.
7. **P1 real quotes** — gates any trading claim in the writeup; not an ARC-package
   item, listed so the boundary between the two claims stays visible.

*Evidence classes: every number above is MEASURED (a deterministic check recorded in
a committed findings file) or DERIVED (arithmetic on measured numbers, labelled where
used); nothing DECLARED stands in a results table; the r5 slots are written as slots.
Everything in this file is plain English on purpose — the owner's law and the
competition's scoring rule agree.*
