# TEMPORAL BINDING FINDINGS — the unification wall

Lane: TEMPORAL-BINDING · date: 2026-12-10 · scripts: `temporal_binding.py` (the wall + the trading consumer), `arc_worldloop_r3.py` (the ARC consumer)
Law in force (owner, 2026-12-09): **"everything is learning the time domain of the patterns. like in the ark"**

---

## 0. THE LAW

**A pattern is not a shape; it is a shape with a schedule.** The seal gym's
dividend clocks (SEAL_GYM_FINDINGS 2b: CBA steps every Feb/Aug, WBC every
May/Nov, survival 1.00) and the ARC world-loop's object acts (r2: "objects of
red BECAME yellow", bound by WHAT the object is) are the same object seen from
two sides. The wall unifies them: **events along an AXIS -> periodic structure
over them -> a survival test that says the structure is real -> application
rules SCOPED by it.** The axis is interchangeable — calendar dates (trading)
or integer indices (ARC grid rows/columns, episode order). One clock
machinery, two consumers.

## 1. THE WALL'S API (`temporal_binding.py`, pure stdlib, deterministic)

| piece | signature | what it is |
|---|---|---|
| `Clock` | `covers(x)` / `quiet(x)` / `next_window(x)` | one periodic structure on one axis: period, phases (the windows), event memberships. The three questions any consumer asks: does the schedule fire here, is it quiet here, when does it fire next |
| `discover_clocks(events, axis, max_period)` | -> ranked `[Clock]` | histogram of event positions modulo each candidate period. `axis="date"`: the calendar-month lattice (every month, every semi-annual pairing {m, m+6}) + the gym's own top-2 fit rule kept verbatim so the reproduction is a CHECK, not a re-fit. `axis="index"`: every period 2..N/3, single-phase and top-2-bin variants |
| `survival_test(clock, events, method)` | -> dict | `"hold"` = the findings-2b number (fraction of events inside the windows; chance = covered axis share, 2/12 = 0.17). `"m13-chunks"` = the gym's robustness shape mirrored: chunked leave-out — calendar years on the date axis (the gym's own section-7 walk-forward grain), contiguous blocks on the index axis; each chunk held out, the clock REFIT on the rest with the same discovery rule, the held-out chunk scored against the refit clock; phase agreement reported |
| REAL bar | declared | the WORSE of {hold, m13-chunks mean} must clear 2x chance by >= 0.15 — "clearly above the chance level", tested on both measures so a clock cannot buy REAL with its fitted chunk alone |

## 2. TRADING-CLOCK REPRODUCTION — the wall vs the findings, side by side

Ledger ex-div dates clipped to the tape range (the gym's stated 2b rule:
`seal_gym_analysis.load_ledger` + hygiene clip). Quoted numbers are the
findings §2b table; measured numbers are the wall's. **7/7 exact.**

| ticker | ex-div dates wall [2b] | month-clock wall [2b] | holds wall [2b] | survival wall [2b] | chance | m13-chunks (leave-one-year-out refit) | refit phase agreement | verdict |
|---|---|---|---|---|---|---|---|---|
| BHP | 40 [40] | Mar/Sep [Mar/Sep] | 33/40 [33/40] | 0.82 [0.82] | 0.17 | mean 0.83, min 0.00 | 20/20 | REAL |
| CBA | 39 [39] | Feb/Aug [Feb/Aug] | 39/39 [39/39] | 1.00 [1.00] | 0.17 | mean 1.00, min 1.00 | 20/20 | REAL |
| WBC | 39 [39] | May/Nov [May/Nov] | 39/39 [39/39] | 1.00 [1.00] | 0.17 | mean 1.00, min 1.00 | 20/20 | REAL |
| NST | 30 [30] | Mar/Sep [Mar/Sep] | 25/30 [25/30] | 0.83 [0.83] | 0.17 | mean 0.81, min 0.00 | 15/15 | REAL |
| CSL | 40 [40] | Mar/Sep [Mar/Sep] | 40/40 [40/40] | 1.00 [1.00] | 0.17 | mean 1.00, min 1.00 | 20/20 | REAL |
| JBH | 40 [40] | Feb/Aug [Feb/Aug] | 39/40 [39/40] | 0.97 [0.97] | 0.17 | mean 0.97, min 0.50 | 20/20 | REAL |
| CHC | 39 [39] | Jun/Dec [Jun/Dec] | 39/39 [39/39] | 1.00 [1.00] | 0.17 | mean 1.00, min 1.00 | 20/20 | REAL |

The CBA/WBC OFFSET verdict survives the wall too (disjoint months, both
survival 1.00). Honest notes on the m13-chunks minima: BHP/NST have one
held-out year each where the refit clock caught none of that year's dates
(BHP's 2026-09-03 sits 17d from the median-day-of-year prediction; NST's
ledger starts late) — the MEANS are what the REAL bar reads, and every refit
re-derived the same month pair.

**Blind control (2a, re-measured):** the wall's discovery on the 2nd-percentile
overnight-gap tail, ledger never opened, finds the same month-clocks at
0.27-0.41 vs 0.17 — and 3/7 of them (CBA, WBC, JBH) clear the declared REAL
bar blind. That is exactly the findings' attribution-bait warning made
mechanical: a blind REAL is why the gym opened the ledger only afterwards.
The ledger clocks (0.82-1.00) are the real ones.

## 3. THE TRADING CONSUMER — BHP danger calendar

**`data/temporal/bhp_danger_windows.json`** — condor-filter shape, all
sections measured or labeled:

- `clock`: BHP Mar/Sep, survival 0.82 vs chance 0.17, m13-chunks
  mean 0.83, refit agreement 20/20, REAL.
- `measured_ex_div_span`: close j-3 -> j+2 around each BHP ex-div on BHP's own
  tape: **-3.71% mean, 29/33 negative** — the drop is real and measured; this
  is why the months are danger months.
- `storm_months_measured`: BHP's |close-to-close| >= 2% days by month are
  near-UNIFORM (max share 10.1% in Mar vs uniform 8.3%) — **there is no
  second calendar in the tape**; the ex-div clock is the only REAL one.
- `danger_months`: [3, 9] · `quiet_months`: [1, 12] (measured lowest big-move
  shares, <= 7.5%).
- `danger_windows`: 2027-2028, walk-forward predicted ex-div windows
  (median day-of-year of prior years only — no lookahead — +/- 14d, the
  gym's H4) + the results window **labeled ESTIMATE in every record** (BHP's
  announcement dates are NOT in this data; the estimate is derived from the
  ex-div clock as a declared convention).
- `filter_rule`: no new short-premium entry whose expiry lands inside a
  danger window; entries allowed in Jan/Dec; never hold through an ex-div
  window (measured -3.71% mean span).

## 4. THE ARC CONSUMER — world-loop r3 (`arc_worldloop_r3.py`)

**Protocol (declared before the run).** The same 20 tasks as r2 (cohorts
re-derived from the recorded seeds, identical IDs). The r2 path runs FIRST,
imported and untouched; **only on an r2 abstention does r3 attempt
clock-scoped binding** — so aabf363d's solve rides the identical r2 code
path (the no-regression constraint, checked per task). The fallback binds
`(scope, form, params, clock)` acts: clocks DISCOVERED by the wall on the
changed objects' own origins pooled across episodes (the act-occurrence
axis, periods 2..extent//3), eligible only when events concentrate on them
(wall survival strictly above chance); move destinations gain the PERIODIC
translation `("wrap", (dr mod H, dc mod W))`. Binding law — M13, force
unchanged: every instance carrying the scope AND covered by the clock
proposes the same act; a KEPT instance under the clock blocks it (a schedule
may not explain away an unchanged object); every changed instance claimed;
the body reproduces EVERY train episode exactly; external scorer last; two
declared deterministic attempt orders (columns-first, rows-first).

**Results: 1/20 — identical to r2. REGRESSION CLEAN, improvements: none.**

| | ARC-1 seed-44 | AGI-2 seed-45 | total |
|---|---|---|---|
| r2 (re-measured live this run) | 1/10 (aabf363d) | 0/10 | 1/20 |
| r3 | 1/10 (aabf363d) | 0/10 | **1/20** |

**No-regression proof:** r2's own machinery, imported unchanged, re-scored
live this run reproduces 1/20 verbatim; aabf363d prints `r2 path: BOUND
(71 act(s)) — r3 adds nothing (no-regression law)` and scores SOLVED on slot
2 exactly as r2 did (projection 1 honest abstain, projection 2 projected).
`REGRESSION CHECK: tasks r2 solved and r3 did not: CLEAN (none)`.

Per-task deltas: all 19 r2 abstentions stayed abstentions. The fallback was
attempted on all 19 (4 attempts each: comp4/sprite x col/row-first);
**clock-scoped bodies bound in 0** — every attempt failed at one of two
named stages: "clock scoping did not bind: N changed instance(s) uncovered —
the acts hold on no axis schedule" (the greedy first-fit cover found no
clock class whose members agree), or "clock-scoped acts assembled but the
body did not reproduce every episode exactly (M13 refusal)".

**The 3 partial-binding tasks, individually:**

| task | r2 failure | r3 outcome |
|---|---|---|
| 5792cb4d | recolors bind, moves have no consistent destination | **NOT bound.** comp4: 12 changed instances uncovered (0 eligible col clocks of 4 discovered; 53 periodic-translation dests proposed, none survived). sprite: acts assembled, M13 refusal. The measured cause: the task is a color-chain ROTATION — colors flow along an ordered PATH through the grid (the (4,2)->(5,2)->...->(6,7) chain advances one step, wrapping), and a path is not a row/column clock. The binding axis this task wants is the chain order, which the declared grid-axis grammar does not have |
| 99caaf76 | same | **NOT bound.** 34-39 changed instances uncovered (comp4), 12 (sprite); 98 wrap dests proposed. Same cause: 51 MOVED records from chain/path flow, not stripes |
| f341894c | same | **NOT bound.** 46 changed instances uncovered (comp4), 23 (sprite); 68 wrap dests proposed. Same cause: 37 MOVED records |

The periodic-translation destinations were genuinely exercised (53-98 wrap
dests proposed per attempt) — measured, not skipped — and none of them made
a body reproduce the episodes. Periodic destination scopes did NOT bind.

**Are ARC grids calendar-like? The wall's answer: NO, at the declared
grammar.** The cell-grain measurement (columns/rows where input != output,
pooled per task, through the wall): 19/20 tasks have change events, and the
best axis clock per task is WEAK in 16 of them — period-2/3 concentrations
at survival 0.53-0.90 against chance 0.50-0.67, i.e. barely above the
candidate grammar's own prior (the concentration is mostly "changes happen
everywhere except the far edge", a boundary artifact, not a schedule). Only
3/20 tasks carry a REAL cell-clock (29c11459: rows pos%2=[1] survival 1.00
vs 0.50; 4c4377d9: rows pos%2=[0] 1.00 vs 0.50; e45ef808: cols pos%4=[0,3]
1.00 vs 0.50) — and in all three the clock had nothing to scope (they are
added-ink tasks; a schedule cannot conjure ink). On the act-occurrence
grain, eligible clocks existed (up to 9 per axis) but no clock-scoped body
ever survived M13. **The honest verdict: ARC patterns are not calendar-like
on the grid row/column axes. A r2-grade +0 is the wall result, and it is a
real one — the time domain of an ARC pattern lives in ORDER (the chain, the
path, the episode sequence), not in a row/column modulus.**

## 5. WHAT THIS UNLOCKS

- **ARC r4: acts conditioned on clock PHASE, not just clock SCOPE** — and,
  sharper, the measured r3 failure points at the real axis: a binding axis
  that is the object ORDER (chain/path position — "the k-th cell along the
  path takes the previous cell's color, mod the chain length") — the wall's
  machinery is axis-agnostic, so the chain axis is exactly one more
  `discover_clocks` call once change records carry chain positions. That is
  r2's three partial-bindings' named closure.
- **Trading: divergence-timed filters** — the wall's `next_window()` gives a
  condor filter the forward calendar (the JSON's danger windows are already
  walk-forward); the measured storm-month near-uniformity says a BHP
  volatility filter should be EVENT-timed (gap/tide triggers), not
  calendar-timed beyond the ex-div clock.
- The wall's REAL bar (2x chance, +0.15, on the worse of hold/m13-chunks)
  is reusable as the admission gate for any future "clock" claim in any
  lane — including the blind-attribution-bait case the gym warned about.

## 6. HONESTY

- Quoted findings numbers are marked [2b]; the reproduction is 7/7 exact on
  (n, months, holds); every survival travels with its chance level.
- The m13-chunks test is the wall's own mirror of the gym's walk-forward
  rule, not the gym's code; where its minima are ugly (BHP/NST, one
  held-out year at 0.00) it is printed, not smoothed.
- The BHP results window is an ESTIMATE (no announcement dates in the data)
  and says so in the JSON and in every window record.
- r3's fallback is a greedy first-fit cover over a declared grammar
  (periods 2..extent//3, two attempt orders) — a smarter cover might bind
  more; it would still have to survive the same M13 and the external
  scorer. The +0 is measured under THIS declared grammar.
- r2's file was never edited; its 1/20 run stays reproducible (and was
  re-reproduced inside r3's run). 0 LLM calls everywhere.
