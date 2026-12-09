# BHP IRON CONDOR STUDY — always vs quiet-window arms

Lane: OPTIONS-P2.5b (Mortar options phase, 2026-12-10).
Script: `options_condor_study.py` — replay `python C:/Users/aaron/mortar/options_condor_study.py`.
Data (read-only): `data/seal_gym/BHP.AX.csv` (RAW unadjusted closes; the file on disk is
`BHP.AX.csv`, not `BHP.csv` — same tape the seal-gym lane used), `data/seal_gym/VAS.csv`,
`data/PMGOLD.csv` — the KingCoin legs.

THE QUESTION (pre-registered, owner frame): do iron condors on BHP beat buy-and-hold,
and does the MEASURED vol calendar improve them as a timing filter? Standing default:
**NO condor.** The FAIL is a fine outcome; nothing was tuned toward success.

---

## 1. THE CALENDAR (measured vs assumed — stated before any results)

| input | status | source |
|---|---|---|
| BHP ex-div clock **Mar/Sep** | MEASURED | SEAL_GYM_FINDINGS.md §2b: 40 ledger ex-divs, 33/40 hold the month-clock (survival 0.82 vs 0.17 chance); ledger confirms recent dates cluster Mar 3–8 / Sep 1–12 |
| BHP results events ~Feb 20 / ~Aug 20 | **ASSUMED** | no results-date tape in the repo; labelled ASSUMED everywhere it is used |
| DANGER WINDOWS **Feb 10 – Mar 05** and **Aug 10 – Sep 05** | derived from the two rows above | the span a breakout is most likely (results run-up, ex-div gap inside it) |

The filter under test is this calendar, nothing else. ARM B skips months on the
window dates alone — no vol regime, no trend, no discretion.

---

## 2. PRE-REGISTERED PROTOCOL (written before the run; run exactly as written)

1. **Universe**: BHP RAW unadjusted closes (`BHP.AX.csv`, `Close` column; `AdjClose`
   ignored — the ex-div gaps are information). RAW convention matches the KingCoin
   bar (VAS/PMGOLD RAW closes, no dividend credit on any side of the comparison).
2. **Two arms, mechanical**:
   - **ARM A "always"**: every calendar month with >= 15 trading days in the span,
     open ONE iron condor at the month's first session close.
   - **ARM B "quiet-window only"**: identical, EXCEPT skip any month whose holding
     period intersects a danger window. Pre-registered holding-period definition:
     **[entry date, expiry date]** — the full 45-day at-risk window, not the
     planned 24-day exit date. (American early assignment is unmodeled, so risk is
     honestly counted to expiry; this skips MORE months, i.e. it can only help ARM B.)
     Mechanically the window intersection test is date-range overlap against the
     yearly-recurring windows — no hardcoded month list.
3. **Construction (identical both arms)**:
   - 45 calendar DTE at open (expiry = entry date + 45 days).
   - Short strikes at the **delta-0.20 put** and **delta-0.20 call**, computed with an
     inline Black-Scholes pricer (`math.erf` normal CDF, ~30 lines, written in this
     script — `options_greeks.py` is ANOTHER LANE'S FILE and is NOT imported, NOT read,
     NOT modified). Strikes solved by bisection on K, then rounded to the nearest
     $0.50; if rounding parks a put at/above spot or a call at/below spot it is nudged
     one $0.50 step the safe way (mechanical, stated here in advance).
   - Wings **$5 wide** (long put at short_put − $5, long call at short_call + $5),
     1 contract per leg ($100 per point of width).
   - r = 4.25% flat.
   - **sigma_implied = trailing 60-session realized vol (std of log closes,
     annualized x sqrt(252)) x 1.15 markup** as the primary column; sensitivity sweep
     **1.00 / 1.15 / 1.30** — three columns reported for every metric, no cherry-picking.
     The same trailing-realized-x-markup rule prices entries, marks, and exits: one
     consistent inline world.
4. **Exit**: at **21 calendar DTE remaining** (first session on/after entry + 24
   calendar days; exit at that session's close), OR when the spread's inline value
   >= **2x the credit received** (tested wing, take the loss; checked at every session
   close from entry+1 onward), whichever first. Credit received = the net credit
   actually banked after entry costs. **Roll: NEVER** — one cycle per month.
   Cycles whose exit session falls past the data end are marked at the last close and
   labelled `data_end`.
5. **Costs**: **$10 brokerage per leg per side** (4 legs = $80 round trip) + **0.5%
   bid-ask cross on the net credit both ways** — interpreted (stated in advance) as:
   entry proceeds reduced by 0.5% of the entry credit; exit payment increased by 0.5%
   of the closing spread value (sell at bid on the way in, buy at ask on the way out).
6. **Assignment honesty**: everything is priced **European** (inline BSM). **American
   early assignment on ITM legs is UNMODELED** — a known bias AGAINST the seller,
   worst around ex-div when short puts/calls go ITM and the dividend leaves the
   shares. This footnote hangs under every table.
7. **Tail accounting**: every cycle loss > 2x the credit received is listed
   individually (exit date, BHP move over the holding period, loss in AUD) for all
   three markup columns, both arms. The tail log is mandatory.
8. **Capital model**: spread margin = wing width x 100 − credit (~$300–400 per condor)
   on a **$10,000 pool**. Overlapping cycles are allowed (45 DTE > 1 month); peak
   concurrent margin is reported against the pool. Idle cash earns nothing.
   Pool equity is marked **daily**: cash + realized P&L − buy-back cost of open
   positions (inline marks), so maxDD sees intra-trade drawdown, not just closed trades.
9. **Verdict per arm**: CAGR / maxDD / win rate vs **KingCoin buy-and-hold**
   (never-rebalanced 50/50 VAS:PMGOLD at genesis 2011-01-05, the owner's replayable
   bar: 7.15%/yr, maxDD −25.6%) and vs **VAS buy-and-hold**, over the SAME span and
   sessions; total credits collected vs total tail losses; ARM A − ARM B = the
   measured value of the calendar as a filter (the headline number).
10. **Span**: primary verdict window = **2011-01-05 -> last shared session** of
    BHP n VAS n PMGOLD — the KingCoin genesis window, so all three verdict rows are
    same-window and the owner's 7.15% bar is directly replayable. ARM cycles need
    60 prior sessions of vol history, so the first condor opens ~Apr 2011; benchmarks
    still run the full window from genesis (idle cash before that is the arms' cash).
    A **full-tape appendix (1988 -> 2026, BHP only)** is declared HERE, before
    results, as a tail-count robustness cut — it has no VAS/PMGOLD benchmark (those
    tapes start 2009/2011), so it is judged against BHP RAW buy-and-hold only.
11. No parameter was chosen after seeing P&L. Every number in section 3 was fixed
    before the first run.

### PROTOCOL AMENDMENT — the 2x-credit stop threshold (declared BEFORE results)

The protocol as first frozen said the stop threshold is 2x "the credit received",
defined as the credit banked **after entry costs**. The first run exposed a
degeneracy **before any results were recorded**: at delta-0.20 on BHP's realized
vol the gross premium per condor is only ~$30–70, so the $80 round-trip cost
EXCEEDS the premium, the net credit is ~$0–30, and a "2x net credit" threshold
(~$0–60) sits below any honest mark — every cycle stopped within days and the
tail log vacuated. That is itself a finding about the construction (premium <
plumbing), but it makes the stop rule measure nothing.

Amendment, declared before final numbers were recorded: BOTH readings are run and
reported for every table —
- **NET reading** (as first frozen): threshold = 2x credit banked after entry costs.
- **GROSS reading** (the owner's literal words — "tested wing, take the loss"):
  threshold = 2x the MARKET credit the condor was written for.

Nothing else changed. Whichever reading flatters the condor, the verdict uses it
in the condor's favour; the verdict is the same under both.

---

## 3. RESULTS

All rows start at 10,000 AUD on the same window. KingCoin replay check first, since
the whole verdict hangs on it: **CAGR 7.15%, maxDD −25.6%** on 4,034 VAS:PMGOLD shared
sessions 2011-01-05 → 2026-12-09 — **reproduces the owner bar exactly**. VAS B&H
3.97%/yr, maxDD −35.8%; BHP RAW B&H 2.76%/yr, maxDD −69.3% (the RAW tape pays no
dividends, so it understates true BHP holding — the same handicap the condor seller has).

Cycle counts: ARM A opened **188** condors, ARM B **95** (96 danger-window months
skipped: Jan/Feb/Mar/Aug/Sep entries; 1 thin month, 3 no-vol-history months at the
window start). No condor was unbuildable in the primary window.

### 3a. THE STRUCTURAL FINDING — the premium cannot pay the plumbing

The study's dominant fact, visible before any market risk:

| stat (primary window, markup x1.15) | value |
|---|---|
| mean / median / max gross credit per condor | $72 / $67 / $133 |
| round-trip cost (brokerage $80 + 0.5% cross) | ~$80.4 minimum |
| condors whose credit could NOT pay the round trip | **124/188 (ARM A), 59/95 (ARM B)** |
| cycles mathematically capable of a win (credit > $80.4) | 63/188 |
| cycles that actually won | **3 of 188 (ARM A), 3 of 95 (ARM B)** |
| mean net P&L per cycle | −$76 (A) / −$65 (B) |

A delta-0.20 condor on BHP at trailing-realized vol collects ~11–16% of its $5 wing.
At 1 contract that is $32–133, and the $80 of fixed brokerage sits ABOVE the median
credit. Win rate 1–3% is not bad luck — it is arithmetic: a cycle can only profit
if its credit exceeds ~$80.4 AND it decays to almost nothing by 21 DTE. Both arms
lose on virtually every cycle regardless of what BHP does, so the calendar question
becomes "does skipping danger windows lose slower?", not "does it win?".

### 3b. VERDICT TABLE — GROSS reading (2x the market credit written; the "tested wing" semantics)

| strategy | final AUD | CAGR | maxDD | win rate | cycles | tails (>2x credit written) |
|---|---|---|---|---|---|---|
| KingCoin B&H (50/50 never rebalanced) | 30,022 | **7.15%** | −25.6% | — | — | — |
| VAS B&H | 18,594 | 3.97% | −35.8% | — | — | — |
| BHP RAW B&H | 15,434 | 2.76% | −69.3% | — | — | — |
| ARM A x1.00 | −7,145 | RUINED | −172.4% | 1.1% | 188 | 68 |
| ARM A x1.15 | −4,335 | **RUINED** | −144.2% | 1.6% | 188 | 32 |
| ARM A x1.30 | −2,557 | RUINED | −126.3% | 2.7% | 188 | 22 |
| ARM B x1.00 | 2,270 | −8.89%/yr | −78.2% | 2.1% | 95 | 29 |
| ARM B x1.15 | 3,809 | **−5.88%/yr** | −62.7% | 3.2% | 95 | 11 |
| ARM B x1.30 | 4,691 | −4.64%/yr | −53.8% | 4.2% | 95 | 8 |

RUINED = the pool's marked equity went below zero; a real broker halts the account at
zero long before, so CAGR past bankruptcy is meaningless — the strategy is bankrupt
in-sample. maxDD beyond −100% is the same artifact.

Short-vol ledger (gross reading, x1.15): credits collected **$6,012 (A) + $3,210 (B)
= $9,222** vs losses paid **$14,397 + $6,253 = $20,649** — the arms paid out 2.2x what
they collected, before counting that most of the "credits" were consumed by brokerage.

### 3c. VERDICT TABLE — NET reading (as first frozen: 2x credit banked after entry costs)

| strategy | final AUD | CAGR | maxDD | win rate | cycles | tails |
|---|---|---|---|---|---|---|
| ARM A x1.15 | −5,028 | RUINED | −150.3% | 1.6% | 188 | 146 |
| ARM B x1.15 | 3,015 | −7.25%/yr | −69.8% | 3.2% | 95 | 69 |

The frozen reading is slightly WORSE for the condor (smaller thresholds stop more
cycles at a loss, each still paying full brokerage). Both readings, both arms: FAIL.

### 3d. THE CALENDAR FILTER'S MEASURED VALUE (the headline)

| markup | ARM A (always) | ARM B (quiet-window) | what the filter avoided |
|---|---|---|---|
| x1.00 | RUINED (−7,145) | −8.89%/yr, maxDD −78.2% | danger-window cycles lost **−9,415** inside ARM A |
| x1.15 | RUINED (−4,335) | **−5.88%/yr, maxDD −62.7%** | danger-window cycles lost **−8,144** inside ARM A |
| x1.30 | RUINED (−2,557) | −4.64%/yr, maxDD −53.8% | danger-window cycles lost **−7,247** inside ARM A |

The measured calendar IS a real filter — it is not noise: the danger-window condors
lost ~$7–9k of ARM A's total losses, and skipping them keeps the pool alive
(−5.88%/yr vs bankrupt). The single worst tail on the tape — **2020-03-02, the COVID
second leg, spot 30 → 25 (−17.4%), −$326** — was a March entry ARM B did not take
(its Feb condor had already been stopped for −$139 on Feb 26; ARM A then re-entered
into the crash). But the filter's value is **"lose less", not "win"**: ARM B still
loses to every buy-and-hold row by 3–11 points a year. And the mechanism is
unflattering — the quiet months it keeps have credits just as thin ($74 vs $70 mean
gross), so it is simply short fewer losing tickets, not short better ones. The danger
windows are where the crashes live, but they are not where the premium is rich enough
to pay for them.

### 3e. TAIL LOG — every loss > 2x the market credit written (gross criterion, markup x1.15, primary window, both arms)

32 tails (ARM A, −$5,258) + 11 tails (ARM B, −$1,737) = **43 tails, −$6,995** — i.e.
the tested wings alone cost nearly as much as ALL the premium both arms ever
collected ($9,222, credits that were themselves mostly consumed by brokerage).
Sweep: x1.00 → 68+29 tails, −$14,062; x1.30 → 22+8 tails, −$5,111.

| arm | entry | exit | exit reason | spot | move | credit $ | loss $ |
|---|---|---|---|---|---|---|---|
| A | 2011-08-02 | 2011-08-05 | stop 2x | 35 → 32 | −8.3% | 63 | −188 |
| A | 2011-09-01 | 2011-09-22 | stop 2x | 33 → 30 | −10.6% | 72 | −157 |
| A | 2012-05-01 | 2012-05-16 | stop 2x | 30 → 27 | −9.7% | 60 | −185 |
| A | 2012-09-03 | 2012-09-17 | stop 2x | 26 → 28 | +8.7% | 47 | −137 |
| A | 2012-12-03 | 2012-12-27 | time 21dte | 29 → 31 | +7.1% | 45 | −105 |
| A | 2013-03-01 | 2013-03-20 | stop 2x | 31 → 28 | −8.7% | 41 | −164 |
| A | 2014-01-02 | 2014-01-15 | stop 2x | 32 → 30 | −5.9% | 38 | −129 |
| A | 2014-02-03 | 2014-02-18 | stop 2x | 30 → 32 | +6.7% | 50 | −134 |
| A | 2014-07-01 | 2014-07-16 | stop 2x | 30 → 32 | +6.3% | 41 | −128 |
| A | 2014-08-01 | 2014-08-25 | time 21dte | 32 → 31 | −3.0% | 39 | −78 |
| A | 2015-03-02 | 2015-03-13 | stop 2x | 28 → 25 | −12.8% | 81 | −173 |
| A | 2015-08-03 | 2015-08-24 | stop 2x | 23 → 20 | −12.6% | 50 | −164 |
| A | 2015-11-02 | 2015-11-26 | stop 2x | 20 → 17 | −16.9% | 68 | −188 |
| A | 2016-01-04 | 2016-01-12 | stop 2x | 16 → 13 | −15.7% | 58 | −164 |
| A | 2016-11-01 | 2016-11-23 | stop 2x | 20 → 23 | +13.6% | 52 | −144 |
| A | 2017-11-01 | 2017-11-07 | stop 2x | 24 → 26 | +6.7% | 41 | −123 |
| A | 2017-12-01 | 2017-12-27 | time 21dte | 25 → 26 | +6.4% | 36 | −82 |
| A | 2018-10-01 | 2018-10-25 | stop 2x | 31 → 27 | −11.0% | 71 | −180 |
| A | 2019-06-03 | 2019-06-12 | stop 2x | 33 → 35 | +8.0% | 56 | −152 |
| A | 2019-08-01 | 2019-08-05 | stop 2x | 36 → 33 | −6.7% | 66 | −150 |
| A | 2020-02-03 | 2020-02-26 | stop 2x | 34 → 32 | −7.1% | 58 | −139 |
| A | 2020-03-02 | 2020-03-09 | stop 2x | 30 → 25 | −17.4% | 65 | **−326** |
| A | 2020-11-02 | 2020-11-24 | stop 2x | 30 → 34 | +13.3% | 63 | −183 |
| A | 2020-12-01 | 2020-12-17 | stop 2x | 34 → 39 | +12.3% | 72 | −163 |
| A | 2021-08-02 | 2021-08-18 | stop 2x | 48 → 42 | −11.2% | 101 | −209 |
| A | 2021-09-01 | 2021-09-17 | stop 2x | 40 → 35 | −13.0% | 93 | −199 |
| A | 2022-01-04 | 2022-01-13 | stop 2x | 38 → 42 | +10.5% | 70 | −156 |
| A | 2024-01-02 | 2024-01-15 | stop 2x | 51 → 47 | −6.5% | 78 | −167 |
| A | 2024-02-01 | 2024-02-26 | time 21dte | 47 → 44 | −6.7% | 67 | −148 |
| A | 2024-08-01 | 2024-08-15 | stop 2x | 42 → 39 | −7.7% | 74 | −171 |
| A | 2025-04-01 | 2025-04-07 | stop 2x | 39 → 35 | −11.1% | 66 | −233 |
| A | 2026-02-02 | 2026-02-25 | stop 2x | 49 → 57 | +14.3% | 93 | −239 |
| B | 2012-05-01 | 2012-05-16 | stop 2x | 30 → 27 | −9.7% | 60 | −185 |
| B | 2012-12-03 | 2012-12-27 | time 21dte | 29 → 31 | +7.1% | 45 | −105 |
| B | 2015-11-02 | 2015-11-26 | stop 2x | 20 → 17 | −16.9% | 68 | −188 |
| B | 2016-11-01 | 2016-11-23 | stop 2x | 20 → 23 | +13.6% | 52 | −144 |
| B | 2017-11-01 | 2017-11-07 | stop 2x | 24 → 26 | +6.7% | 41 | −123 |
| B | 2017-12-01 | 2017-12-27 | time 21dte | 25 → 26 | +6.4% | 36 | −82 |
| B | 2018-10-01 | 2018-10-25 | stop 2x | 31 → 27 | −11.0% | 71 | −180 |
| B | 2019-06-03 | 2019-06-12 | stop 2x | 33 → 35 | +8.0% | 56 | −152 |
| B | 2020-11-02 | 2020-11-24 | stop 2x | 30 → 34 | +13.3% | 63 | −183 |
| B | 2020-12-01 | 2020-12-17 | stop 2x | 34 → 39 | +12.3% | 72 | −163 |
| B | 2025-04-01 | 2025-04-07 | stop 2x | 39 → 35 | −11.1% | 66 | −233 |

Worst three at the primary markup x1.15 (both arms, primary window): **2020-03-02 →
03-09, −17.4% COVID second leg, −$326 (ARM A)**; **2026-02-02 → 02-25, +14.3% rally
through the call wing, −$239 (ARM A)**; **2025-04-01 → 04-07, −11.1%, −$233**. Across
all three markups the same COVID cycle is the deepest loss on the tape (−$345 at
x1.00, −$305 at x1.30). The tails are two-sided: **19 of the 43** tested the CALL wing
(rallies), not the put wing — the ex-div calendar is not the only way this dies; BHP
just trending up through the short calls kills it too. The full criterion-literal log
(every loss > 2x the net credit, all markups, both windows, both readings — 3,751
rows) prints from the script.

*Every table in section 3 carries the footer: European pricing — American early
assignment on ITM legs UNMODELED (hurts the seller around ex-div, exactly inside the
danger windows ARM B skips); costs $80 round trip + 0.5% cross both ways; RAW tape,
no dividends credited anywhere.*

### 3f. APPENDIX — full tape 1988 → 2026 (38.9 years; declared in the protocol before results)

Same machinery on the whole BHP tape. No VAS/PMGOLD benchmark exists pre-2009/2011,
so the judge is BHP RAW B&H: **8.98%/yr, maxDD −69.3%, ×28.3**.

| arm (markup x1.15) | final AUD | maxDD | win rate | cycles | condors below cost |
|---|---|---|---|---|---|
| ARM A always | −18,294 | RUINED, −283.8% | 1.8% | 379 of 463 built | 289/379 |
| ARM B quiet-window | −2,900 | RUINED, −129.8% | 2.6% | 190 of 232 built | 142/190 |

On the long tape even the quiet-window arm is ruined — the filter only ever delays
bankruptcy. The GFC tails are the new information: Oct 2008 (−21.2%, −$240), Nov 2008
(−29.4%, −$251), Jul 2008 (−17.5%, −$225). BHP traded under ~$10 for much of
1988–2005, where a $5 wing cannot even be built (84 of ARM A's 463 months unbuildable:
the delta-0.20 put minus the wing crosses the zero strike) — those months are counted
as skipped, not as trades.

---

## 4. VERDICT

**NO CONDOR. The FAIL is total and it is structural, not calendar-shaped.**

1. **vs KingCoin (7.15%/yr, maxDD −25.6%)**: both arms lose under every reading,
   every markup, every window. Best case anywhere: quiet-window x1.30 at
   **−4.64%/yr** — 11.8 points a year BELOW the coin it was judged against, with a
   −53.8% drawdown, 4% win rate, and a pool that has paid out $2.2 in losses for
   every $1 of premium collected.
2. **vs VAS (3.97%/yr)**: same. The condor does not even beat the dull leg it is
   implicitly short vol on.
3. **The measured calendar helps, but only as a survivor**: it removes ~$7–9k of
   losses and keeps ARM B out of bankruptcy while ARM A is ruined — the filter's
   measured value is real, roughly **+5–9 points a year of avoided bleed**, every
   point of it coming from NOT trading. It never produces a positive expectancy:
   quiet-month condors collect $74 median credit against $80 of plumbing.
4. **Why (the one-sentence mechanism)**: delta-0.20 strikes on a ~19–30% realized-vol
   stock are only ~2–5% out of the money, so $5 wings collect ~11–16% of width —
   under $80 a turn — and $80 of fixed 1-lot brokerage guarantees the loss before
   BHP moves at all.
5. **Standing default unchanged: NO CONDOR.** This is not "the calendar failed to
   rescue it" — the calendar half-worked; the structure was dead on arrival at
   1-lot scale with retail costs. The owner's FAIL bar is met with the honest
   addition: the failure is plumbing-led (premium < costs), tail-deepened
   (43 tested-wing tails, −$6,995, both wings), and calendar-shaped only in how
   fast it bleeds.

---

## 5. WHAT REAL QUOTES WOULD CHANGE

- **P1 IBKR paper chains**: real per-leg bid/ask would replace the 0.5% flat cross
  (liquid BHP monthlies quote pennies wide — far cheaper than this study assumes on
  the credit legs), and real delta-0.20 strikes exist on the $0.50 grid. But real
  quotes carry the VOL SKEW: BHP puts trade rich to calls, which fattens the put
  credit AND fattens the crash marks — the net effect on a structure this thin is
  unmeasured here. Real quotes also bring the real premium question: at 1 lot the
  $10/leg brokerage is the killer, at 10 lots the cross is — scale, not direction,
  changes.
- **American assignment modeling**: BHP options are American; short ITM legs carry
  early-assignment risk that peaks around ex-div (BHP ex-div MEASURED Mar/Sep, the
  danger windows) — real modeling would make ARM B look BETTER relative to ARM A
  than this study shows, and would make ARM A look worse. It cannot rescue a
  structure whose premium is below its costs.
- **Real implied-vol marks for the stop rule**: this study marks with
  trailing-realized x markup, which explodes exactly when the stop fires; live IV
  marks would stop even faster and harder in crashes.
- If the owner ever wants the structure revisited: the arithmetic says it needs
  credits > $80/condor (wider wings, higher deltas, or multi-lot scale with
  fixed-cost brokerage) — a live-quote question (P1), not a backtest question.

---

## 4. WHAT REAL QUOTES WOULD CHANGE

- **P1 IBKR paper chains**: real mid/bid-ask per leg (the 0.5% flat cross is a guess —
  liquid BHP monthlies typically quote $0.01–0.02 wide, which is FAR cheaper than 0.5%
  of a ~$1.50 credit... but wings and far legs are wider), real delta-0.20 strike
  availability on the $0.50 grid, and real opening credits that carry the skew (BHP
  puts trade RICH to the flat-sigma inline world — a skew term would fatten credits AND
  fatten the crash marks, net effect unmeasured here).
- **American assignment modeling**: BHP options are American; short ITM legs carry
  early-assignment risk that peaks around ex-div — exactly the danger windows ARM B
  skips. Real quotes + assignment modeling would make the calendar filter look BETTER
  than this study shows, not worse.
- Real implied-vol marks for the stop rule instead of trailing-realized-x-markup
  (crash marks here use realized vol, which explodes exactly when the stop fires).
