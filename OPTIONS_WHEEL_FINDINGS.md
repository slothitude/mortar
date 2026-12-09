# BHP THE WHEEL STUDY — does the CSP -> covered-call loop beat buy-and-hold?

Lane: BHP-WHEEL (Mortar options phase, P2, 2026-12-10).
Script: `options_wheel_study.py` — replay
`python C:/Users/aaron/mortar/options_wheel_study.py` (deterministic, reruns identical).
Data (read-only): `data/seal_gym/BHP.AX.csv` (RAW unadjusted closes — the contract's
"BHP.csv" is this file; ex-div gaps visible and that is information),
`data/seal_gym/BHP.AX_divledger.csv` (ex-div CALENDAR), `data/seal_gym/VAS.csv`,
`data/PMGOLD.csv` — the KingCoin legs.

THE QUESTION (pre-registered, owner frame): does the wheel — sell one cash-secured
put, take assignment when it hits, sell covered calls until called away — beat
buy-and-hold? Judged against **KingCoin buy-and-hold** (never-rebalanced 50/50
VAS:PMGOLD at genesis 2011-01-05; the owner's replayable bar: 7.15%/yr, maxDD
−25.6%) AND against **VAS buy-and-hold** over the same window. Standing default:
**NO OPTIONS.** The FAIL is a fine outcome; nothing was tuned toward success.

---

## 1. PRE-REGISTERED PROTOCOL (written before the run; run exactly as written)

1. **Universe**: BHP RAW unadjusted closes (`Close` column; `AdjClose` ignored —
   the ex-div gaps are information).
2. **Cycle, mechanical**: at each cycle-start close, sell ONE cash-secured put,
   **45 calendar DTE**, strike at **put delta-0.30** (inline Black-Scholes, own
   ~30-line pricer, `math.erf` normal CDF + Acklam inverse + Halley polish —
   `options_greeks.py` is ANOTHER LANE'S FILE: NOT imported, NOT read, NOT
   modified), strike rounded to the **nearest $0.50** (nudged one step OTM if
   rounding crosses spot), cash-secured (strike x 100 held inside the pool).
3. **Expiry**: the first tape session on/after start + DTE (European,
   assignment AT EXPIRY ONLY). If S >= K the put expires worthless, credit
   kept, next cycle starts next session. If S < K — **ASSIGNED**: buy 100
   shares at K (the exercise price), then sell ONE covered call **30 calendar
   DTE** at **call delta-0.30** every cycle until called away at the call
   strike; worthless calls repeat; each call's premium joins the pool.
4. **Dividends** accrue to the pool while holding shares. The ex-div CALENDAR
   comes from the house div ledger (80 dates, all mapped to tape sessions;
   median RAW gap / ledger amount on gap>0 days = 1.013 — dates align).
   **RULE A (the contract's rule, PRIMARY): credit the RAW gap drop
   `prev_close − close`, floored at 0, x 100** on held ex-div sessions.
   **RULE B (declared accuracy variant, headline markup only): credit the
   ledger amount x 100** — the cash a real holder of 100 shares receives
   regardless of how the market moved that day. Known pre-flight property of
   the contract's rule (disclosed before results): **41% of ex-div days closed
   flat/up or fell MORE than the dividend**, so rule A credits 27.71/sh vs
   rule B's 39.56/sh over the tape — rule A structurally gives away ~30% of
   real dividend cash, bias AGAINST the wheel.
5. **Pricing**: r = 4.25% flat (RBA cash-rate assumption);
   `sigma_implied` = trailing 60-session realized vol (std of log closes,
   annualized x sqrt(252)) x **markup** — headline **1.15**, swept
   **1.00 / 1.15 / 1.30**, three columns, no cherry-picking. Open positions are
   re-marked daily at the CURRENT trailing rv x markup (one consistent inline
   world, house rule) so maxDD sees intra-cycle drawdown.
6. **Costs**: **$10 brokerage per leg per side** — charged on all four legs:
   put open, share buy at assignment, call open, share sell at call-away —
   plus a **0.5% bid-ask haircut on every premium credit**. Share legs execute
   at the exercise strike K (how exercise works) with **no slippage anywhere**;
   the only mark at "close" is the tape-end open position, which is not a trade.
7. **Assignment honesty**: everything priced **European**, expiry-only.
   **American early assignment on short calls before ex-div is UNMODELED** — a
   real wheel loses held shares (and their ex-div) days early around results
   and dividends. This footnote hangs under every table.
8. **Tail log (mandatory)**: every cycle ending with the pool below **−20%
   drawdown** listed individually (dates, assignment price, drawdown); **2020
   must appear**. (It did not cross the bar — see §4 for the disclosure table
   and the mechanical reason; the rule itself was NOT touched.)
9. **Capital model**: **$10,000 pool, 1 contract, cash-secured only** (no
   margin, no naked legs). If BHP x 100 > pool the wheel cannot run — it starts
   when it first fits. On this tape BHP x 100 peaks at $6,767 (max close
   $67.67), so the wall never binds and the wheel starts at the 60-session vol
   warm-up (1988-04-22). Idle cash earns **0%**.
10. **Verdict**: wheel CAGR/maxDD vs KingCoin buy-and-hold vs VAS buy-and-hold
    over the SAME window; % cycles assigned; premium income vs assignment-loss
    decomposition; time-in-market (shares held vs cash).
11. **Span**: primary verdict window = **2011-01-05 → 2026-12-09** (KingCoin
    genesis — the only span all three benchmark tapes cover), the wheel run
    FRESH from $10,000 at that date with vol history from the full tape. A
    **full-tape run (1988-04-22 → 2026-12-09)** is declared HERE, before
    results, as the "starts when it fits" run; it has no VAS/PMGOLD benchmark
    pre-2011 and is judged against BHP RAW buy-and-hold only.
12. No parameter was chosen after seeing P&L. The pricer proves itself in the
    run (strike sides, deltas 0.300, put-call parity exact, ncdf_inv exact to
    1e-9, vectorized rv == loop rv) before any result prints.

---

## 2. RESULTS

### 2a. THE VERDICT TABLE (same window 2011-01-05 -> 2026-12-09, $10,000 each)

| strategy | final AUD | CAGR %/yr | maxDD % | time in market |
|---|---|---|---|---|
| **KINGCOIN B&H (50/50, never rebalanced)** | **30,022** | **+7.15** | **−25.60** | 100% |
| VAS B&H (the index fund to beat) | 18,594 | +3.97 | −35.75 | 100% |
| WHEEL CSP/CC x1.30 | 15,714 | +2.89 | −13.34 | 45.8% |
| BHP B&H (the wheel's own underlying, context) | 15,434 | +2.76 | −69.33 | 100% |
| **WHEEL CSP/CC x1.15 (headline)** | **14,028** | **+2.15** | **−15.06** | 44.1% |
| WHEEL CSP/CC x1.00 | 11,445 | +0.86 | −19.98 | 37.1% |

  ^ premiums PROXY-GRADE (inline BS, rv60 x markup); assignment AT EXPIRY ONLY;
  American early assignment on short calls before ex-div is UNMODELED — known
  bias FOR the wheel, worst on ex-div weeks.
  KingCoin standing bar check: the genesis replay reproduces the owner bar
  EXACTLY — 7.15%/yr, maxDD −25.6%.

The verdict is **sweep-robust**: even the most generous implied proxy (x1.30,
+2.89%/yr) loses to KingCoin by 4.3pp/yr and to VAS by 1.1pp/yr. The wheel also
loses to its own underlying — BHP raw buy-and-hold pays +2.76%/yr for a −69.3%
maxDD the wheel never sees only because it is ~56% in cash.

### 2b. FULL-TAPE RUN (1988-04-22 -> 2026-12-09, headline markup — the "starts
when it fits" run; no VAS/PMGOLD benchmark pre-2011)

| | wheel | BHP RAW B&H |
|---|---|---|
| final on $10,000 | 14,726 | — (CAGR form) |
| CAGR | **+1.01%/yr** | **+8.67%/yr** |
| maxDD | −13.8% | −69.3% |
| cycles | 188 CSP (49 assigned, 26.1%) + 168 CC (49 called away, 29.2%) | — |
| gross premium sold | 13,924 AUD | — |
| time in market | 38.3% | 100% |

Across 38.6 years — including the 2000s commodity boom the RAW tape carries in
full — the wheel turned $10,000 into $14,726 (x1.47) while BHP buy-and-hold did
x22. The loop's structure (assigned after falls, called away after bounces)
means the share round trips almost never recapture a trend; the premium drip is
all there is.

### 2c. Assignment statistics (verdict span, headline markup)

- **25.7% of CSP cycles assigned** (18 of 70) — in line with the delta-0.30
  design (~33% ITM under lognormal; this tape runs a little kinder).
- 80 covered-call cycles, **22.5% called away** (18) — ~4.4 call cycles per
  assignment chain.
- 18 share round trips closed, **9 losing (50%)**, realized share P&L
  **−3,650 AUD**; open mark at tape end 0 (flat).
- Time in market **44.1%** — the pool sits in cash earning 0% the other 55.9%.

Every assignment (the wheel's whole risk surface):

| assigned_at | K_in | credit $ | exit | K_out | share P&L $ |
|---|---|---|---|---|---|
| 2011-05-26 | 40.0 | 60 | 2011-10-31 | 31.0 | −900 |
| 2012-03-22 | 30.5 | 54 | 2012-12-31 | 29.5 | −100 |
| 2013-04-05 | 32.0 | 30 | 2013-05-08 | 28.5 | −350 |
| 2013-06-24 | 27.5 | 48 | 2013-07-25 | 27.0 | −50 |
| 2013-12-12 | 30.5 | 30 | 2014-02-13 | 31.0 | +50 |
| 2014-03-31 | 30.5 | 35 | 2015-05-14 | 25.5 | −500 |
| 2015-06-29 | 26.0 | 52 | 2016-03-07 | 16.0 | −1,000 |
| 2017-05-05 | 21.0 | 39 | 2017-08-10 | 23.0 | +200 |
| 2018-04-03 | 26.0 | 34 | 2018-05-04 | 27.0 | +100 |
| 2019-05-16 | 33.5 | 38 | 2019-06-17 | 35.5 | +200 |
| 2019-11-04 | 32.5 | 44 | 2020-01-06 | 34.5 | +200 |
| 2020-04-09 | 32.0 | 40 | 2020-12-21 | 34.0 | +200 |
| 2021-06-25 | 43.5 | 101 | 2021-07-28 | 45.0 | +150 |
| 2021-09-13 | 45.5 | 89 | 2021-12-16 | 34.5 | −1,100 |
| 2023-05-18 | 45.0 | 79 | 2023-11-23 | 45.5 | +50 |
| 2024-02-23 | 47.5 | 48 | 2024-10-03 | 41.0 | −650 |
| 2024-11-18 | 43.0 | 86 | 2025-07-31 | 39.0 | −400 |
| 2026-03-20 | 48.0 | 79 | 2026-04-22 | 50.5 | +250 |

  ^ premiums PROXY-GRADE; assignment AT EXPIRY ONLY; American early assignment
  on short calls before ex-div is UNMODELED.

---

## 3. THE DECOMPOSITION — does premium income survive assignment losses?

Verdict span, headline markup (x1.15):

| component | AUD | share of net |
|---|---|---|
| put premium sold (gross, 70 cycles) | +5,199 | 129.1% |
| call premium sold (gross, 80 cycles) | +3,760 | 93.3% |
| dividends credited (rule A gap-drop) | +625 | 15.5% |
| share P&L realized — winners | +1,400 | 34.8% |
| share P&L realized — **LOSSES** | **−5,050** | −125.4% |
| open share mark at tape end | 0 | 0% |
| leg fees (186 legs x $10: 70 puts, 18 share buys, 80 calls, 18 share sells) | −1,860 | −46.2% |
| bid-ask spread cost | −45 | −1.1% |
| **NET (= final − 10,000)** | **+4,028** | 100% |

Identity residual: 0.00 — the books tie exactly.

**YES — the premium survives, but only just, and it is not enough.** Gross
premium 8,958 AUD; net of spread and option-open fees 7,413 AUD; realized
assignment losses −5,050 AUD → premium alone survives the assignment losses by
**+2,363 AUD**. Add dividends (+625) and the winning round trips (+1,400) and
the pool nets +4,028 over 15.9 years = +2.15%/yr. The honest structure: the
wheel IS a positive-carry machine on this tape — but the carry is a part-time
return on a part-time pool (44% invested, $64 mean credit per 45-day put on a
$10,000 pool), and retail fees eat a fifth of the gross premium. The same
engine at KingCoin's 100% deployment cannot be simulated inside this
contract's capital model; what THIS model measures, it loses 5.0pp/yr to
KingCoin.

---

## 4. TAIL LOG — the mandatory accounting, and why 2020 does NOT cross the bar

**The rule stayed frozen at −20%. Zero cycles in either span ended below it.**
The mandatory log is therefore EMPTY, and 2020 does not appear in it. That
result is itself the finding, and hiding it would be worse than reporting it:

Deepest cycle-end drawdowns, full tape / verdict span (the −20% bar for scale):

| span | deepest cycle-ends (DD %) | 2020's worst cycle end | maxDD trough |
|---|---|---|---|
| full 1988-2026 | 2008-11-20 −13.5 · 2016-02-04 −12.8 · 2002-07-29 −12.0 | 2020-04-09 −3.2% (CSP, assigned) | 2016-01-21 |
| verdict 2011-2026 | 2016-02-04 −14.0 · 2016-01-04 −12.0 · 2015-12-03 −12.0 | 2020-04-09 −3.4% (CSP, assigned) | 2016-01-21 |

The two mechanical reasons the crash never reached the pool:

1. **The capital model caps exposure.** 1 contract, cash-secured on $10,000:
   100 shares of a ~$36 stock is ~$3,600 of exposure — BHP's −40% Feb–Mar 2020
   move cannot produce a −20% pool event when ~60% of the pool is uninvested
   cash (earning 0%). The same cushion that limits the pain limits the engine.
2. **The pre-registered strike rule flees the crash.** Strikes are set from
   trailing rv60 x markup: as Feb–Mar 2020 vol exploded, the delta-0.30 strike
   moved from ~4% OTM to ~12% OTM BELOW an already-crashed spot. The wheel sold
   puts THROUGH the crash and kept the credits; the one 2020 assignment
   (2020-04-09, K 32.0) happened into the RECOVERY, after the bottom, and was
   called away in December for +200. The contract's feared tail — "assigned
   into −40%" — cannot occur under rv-driven strikes; a wheel struck off real
   implied-vol chains could behave differently.

Worst three assignment round trips (the real tails that DID happen, verdict
span): **−1,100 AUD** (assigned 2021-09-13 @ 45.5, carried three months down to
a 34.5 call-away on 2021-12-16); **−1,000 AUD** (assigned 2015-06-29 @ 26.0,
carried eight months to 16.0 on 2016-03-07); **−900 AUD** (assigned 2011-05-26
@ 40.0, exit 31.0 on 2011-10-31). Full-tape worst cycle end was the GFC
(2008-11-20, −13.5%) — still above the bar, same two reasons.

  ^ premiums PROXY-GRADE (inline BS, rv60 x markup); assignment AT EXPIRY ONLY;
  American early assignment on short calls before ex-div is UNMODELED — known
  bias FOR the wheel, worst on ex-div weeks.

---

## 5. THE HONEST VERDICT

**NO WHEEL — the standing default (NO OPTIONS) stands.** Over the same
15.9-year window (2011-01-05 → 2026-12-09), the pre-registered wheel earned
**+2.15%/yr (maxDD −15.1%)** vs **KingCoin buy-and-hold +7.15%/yr (maxDD
−25.6%)** and **VAS buy-and-hold +3.97%/yr (maxDD −35.8%)** — it LOSES to both,
loses to its own underlying BHP (+2.76%/yr), and loses across the whole markup
sweep (+0.86 / +2.15 / +2.89%/yr); even its one comfort, the shallower maxDD,
does not win on return-per-drawdown (0.14 vs KingCoin's 0.28). Its dividends
under the contract's gap rule are ~30% undercounted and fixing that (rule B,
+2.25%/yr) changes nothing. The wheel collected the volatility risk premium and
survived its assignment losses — and still lost the race by a wide, robust
margin. The FAIL is reported, not tuned.

---

## 6. WHAT REAL QUOTES WOULD CHANGE

- **P1 IBKR paper chains**: real delta-0.30 strikes on the real $0.50 grid
  (rounding here moves live deltas between ~0.27 and ~0.33), real bid/ask —
  liquid BHP monthlies quote $0.01–0.02 wide near the money, so the flat 0.5%
  haircut (~$0.45 on a typical $0.90 credit) is roughly the right order but
  would be chain-specific, and real implied vol — BHP's IV runs ABOVE
  rv60 x 1.15 in calm regimes and explodes in crashes, and the put SKew makes
  OTM puts dearer than a flat-sigma world: richer credits AND strikes further
  OTM, net effect unmeasured here but plausibly the single biggest term.
- **American assignment**: BHP options are American; short ITM calls get
  exercised early before ex-div (the holder grabs the dividend), which strips
  held shares — and their ex-div — days before this model's expiry. Unmodeled,
  bias AGAINST the wheel, concentrated around the Mar/Sep ex-div weeks.
- **Real dividends**: rule A (the contract's gap rule) forfeits ~30% of the
  cash a real holder receives; the ledger-amount rule (rule B) is the accurate
  book and adds only +0.10pp/yr.
- **Cash yield**: this model pays 0% on the ~56% idle cash; a real
  cash-secured seller earns the collateral rate (~3-4% AUD) — worth roughly
  +0.5-1.0pp/yr here, the wheel's largest single unmodeled tailwind, and still
  not enough to reach KingCoin's 7.15%.
- **Deployment**: the 1-contract/$10,000 rule is the contract's capital law;
  a real wheel sizes to the pool. More contracts scale BOTH the premium income
  and the crash exposure — this study's shallow maxDD is the capital model's
  achievement, not the strategy's, and must not be read as the wheel being
  "low risk" at full deployment.
