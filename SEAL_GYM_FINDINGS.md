# SEAL GYM FINDINGS — the measured testbed on the RAW Market Index bars

Lane: GYM-ANALYSIS · date: 2026-12-09 · script: `seal_gym_analysis.py` (pure stdlib, deterministic, no RNG / no wall clocks)
Data: `data/seal_gym/marketindex/<TICKER>.csv` — 7 tickers × 5,000 rows, 2007-03-13 .. 2026-12-09 (CHC-1.csv is a byte-identical duplicate of CHC.csv, ignored).

## DECLARATION (prereg — thresholds fixed before any periodicity was measured)

| | constant | value |
|---|---|---|
| H1 | event metric | overnight gap `g[t] = open[t]/close[t-1] − 1` |
| H2 | event threshold | per ticker, 2nd percentile of its own gap distribution |
| H3 | clock candidates | period N ∈ [60, 400] calendar days |
| H4 | tolerance window | ±14 calendar days, each event must map to its OWN beat k ≥ 1 |
| H5 | clock fit | max matched fraction → min mean residual → larger N; base period via gcd of matched beats |
| H6 | tide | "BHP moving" = \|BHP close-to-close\| > 1% same date |
| H7 | EOFY window | close before last-10-June block → close of 10th July session (20 sessions) |
| H8 | organs | exact `seal_gym.py` gates: DECISION body/range ≥ 0.80 (B/R), INDECISION ≤ 0.15, REJECTION max-wick/body ≥ 2.0 (top gate), engulfing / piercing / dark-cloud |

The Yahoo-lane dividend ledger (`data/seal_gym/<SYM>_divledger.csv`) was opened ONLY afterwards, as hygiene attribution.

## 0. INTEGRITY

All 7 series: 5,000 rows, no duplicate dates, span identical. Zero-volume bars: NST 390 (penny-era untraded days — NST opened the sample at $0.115), others ≤ 6.

## 1. HYGIENE — **RAW ✓** (dividend step-drops intact)

Ledger ex-div dates in range vs observed overnight step ≤ −1% within ±5 days:

| | ex-div in range | step seen | "erased" | median step | deepest step |
|---|---|---|---|---|---|
| CBA | 39 | 37 (95%) | 2 | **−2.49%** | −5.17% |
| WBC | 39 | 38 (97%) | 1 | **−3.29%** | −4.79% |

Recent CBA steps: 2023-02-21 −2.78%, 2023-08-16 −3.37%, 2024-02-20 −2.26%, 2025-02-18 −2.37%, 2025-08-20 −1.19%, 2026-08-19 −1.62% — at the ledger Feb/Aug ex-div dates, stable cadence. WBC likewise at May/Nov (2024-05-09 −4.05%, 2026-05-08 −3.66%, 2026-11-04 −1.92%).
Raw-price sanity: CBA $49.64 (2007-03-13) → $172.74 (2026-12-09); WBC $25.77 → $36.97 — both real traded levels, no back-smoothing.

**Verdict: RAW UNADJUSTED — the dividend steps are intact, the calendar test stands.**
Honesty note: the briefed "~5–15%" overnight-drop band overstated it; the measured dividend steps run −1% to −5%, median −2.5% (CBA) / −3.3% (WBC) — they match the actual dividend yield on the raw price.

## 2. CALENDAR-CLOCK DISCOVERY

### 2a. BLIND (threshold = 2nd-pct gap → exactly 100 events per ticker; no ledger consulted)

Per-event **day-lattice clocks FAIL at the declared tail**: fitted N ≈ 60–64d everywhere, survival 0.56–0.61 vs random chance 0.45–0.48 — barely above noise. 2nd-percentile tails are dominated by market weather, not calendars.

But the **calendar-month clock is visible blind** (events inside the top-2 months vs 0.17 chance):

| ticker | thr | events | blind top-2 months | hold | survival vs 0.17 |
|---|---|---|---|---|---|
| BHP | −3.31% | 100 | Mar/Sep | 27/100 | 0.27 |
| **CBA** | −2.42% | 100 | **Feb/Aug** | 36/100 | 0.36 |
| **WBC** | −2.62% | 100 | **May/Nov** | 41/100 | 0.41 |
| NST | −5.71% | 100 | Mar/Nov | 30/100 | 0.30 |
| CSL | −2.27% | 100 | Feb/Aug (Aug 20 alone) | 31/100 | 0.31 |
| JBH | −2.72% | 100 | Feb/Aug (results + div) | 37/100 | 0.37 |
| CHC | −3.33% | 100 | Mar/Jun | 28/100 | 0.28 |

### 2b. ATTRIBUTION (declared post-hoc: same machinery on ledger ex-div dates)

Median ex-div interval = **182–183 days (semi-annual) for every ticker**. A fixed day-lattice cannot pin a calendar-month clock (it drifts ~1d/cycle, so the fit falls onto 61d harmonics, chance 0.48) — the month-clock is the true clock:

| ticker | ex-div dates | month-clock | holds | survival vs 0.17 |
|---|---|---|---|---|
| BHP | 40 | Mar/Sep | 33/40 | 0.82 |
| **CBA** | 39 | **Feb/Aug** | **39/39** | **1.00** |
| **WBC** | 39 | **May/Nov** | **39/39** | **1.00** |
| NST | 30 | Mar/Sep | 25/30 | 0.83 |
| CSL | 40 | Mar/Sep | 40/40 | 1.00 |
| JBH | 40 | Feb/Aug | 39/40 | 0.97 |
| CHC | 39 | Jun/Dec | 39/39 | 1.00 |

**CBA vs WBC OFFSET VERDICT: OFFSET — disjoint clocks.** CBA Feb/Aug vs WBC May/Nov, 0 shared months, both survival 1.00 vs chance 0.17. The two bank tapes step on opposite halves of the year, exactly as the testbed was built to ask. (BHP/CSL/NST all Mar/Sep; JBH Feb/Aug; CHC Jun/Dec.)

## 3. THE TIDE TEST (NST vs BHP; null pair NST vs CSL)

- NST drop events: 100 (thr −5.71% — gold's tail is twice as deep as the banks').
- BHP moved >1% same day on **63/100 (63%)** — but BHP moves >1% on **52% of ALL days** → enrichment only **1.20×**; mean |BHP move| on NST event days 2.14% vs 1.39% all days.
- Of those 63 co-moving days, only **23 same-sign** — most co-moves are BHP up / NST down or vice versa: NST's worst drops are largely **idiosyncratic gold weather**, not the tide.
- Raw daily-return correlation: **NST/BHP 0.166** vs **NST/CSL 0.037** — the materials proxy couples ~4.5× more than the defensive null, but |r| = 0.17 is weak.

**Verdict: the tide confound is real but weak (enrichment 1.20×, r=0.166). The feared confound pair — NST correlating the defensive CSL — is absent (r=0.037 ≈ 0). NST's tape is its own weather; a calendar discovered on NST is mostly NOT a market tide misread. Reverse direction: 65% of BHP's own drop events carry NST >1% same day (shared cyclic beta on crash days — GFC/2020).**

## 4. EOFY TEST (JBH)

20 windows (last-10-June + first-10-July), 2007–2026: mean **+2.93%**, positive **65%** (13/20).
Baseline — all 4,980 rolling 20-session windows: mean **+1.30%**, positive **57%**.
Excess ≈ +1.6pp, z = **1.36**.

**Verdict: the EOFY window leans the right way (bigger mean, better hit rate) but does NOT clear significance — z=1.36 at n≈20 samples.** The tax-loss/rebound signature is folklore-grade, not tradeable, on this evidence. Extremes: 2007 +16.3%, 2017 +10.1%; worst 2010 −5.8%, 2011 −5.5%. Caveat stands: ~20 samples = weak statistics; a single GFC-year would flip the mean.

## 5. BEDFORD ORGANS (per 100 bars; 4,999 bar-pairs for pattern organs)

| ticker | DECISION (B/R) | INDECISION | REJECTION | ENGULF | PIERCE | DARK |
|---|---|---|---|---|---|---|
| BHP | 10.9 (5.3/5.6) | 1.5 | 27.2 | 4.3 | 0.6 | 0.6 |
| CBA | 13.0 (6.6/6.3) | 0.9 | 26.2 | 7.2 | 0.5 | 1.1 |
| WBC | 11.2 (5.6/5.6) | 2.0 | 27.2 | 6.6 | 0.6 | 0.6 |
| **NST** | **14.6 (6.6/8.0)** | **5.0** | **18.3** | 5.8 | 0.5 | 0.5 |
| CSL | 11.3 (5.5/5.8) | 1.2 | 26.8 | 7.6 | 0.8 | 0.9 |
| JBH | 11.6 (6.0/5.6) | 1.7 | 26.9 | **8.5** | 0.6 | 0.7 |
| **CHC** | 12.9 (6.5/6.4) | **7.8** | 23.4 | 8.0 | 0.4 | 0.8 |

**Personality headline: REJECTION is the universal organ (18–27 per 100 bars on every tape — wicks dwarf bodies ~4:1 everywhere). The outliers are the two thin tapes: NST (gold) speaks in DECISION — the most one-way bars, red-lean (8.0R vs 6.6B) — but almost no REJECTION: when gold moves it commits, then leaves doji pockets (INDECISION 5.0, 3–5× the majors). CHC (REIT) is the indecisive tape: 7.8 INDECISION per 100, thinnest volume, bars that open and close where they started. The majors (BHP/CBA/WBC/CSL/JBH) are near-identical profiles — REJECTION ≈ 27, INDECISION ≈ 1–2 — i.e. liquid-tape organs are one personality; the illiquid tapes (gold, REIT) are two others. DARK_CLOUD is rare everywhere (0.4–1.1 per 100) — and with the dividend steps intact, an ex-div gap-down will NOT masquerade as one (the hygiene law holds).**

## Bottom line for the gym

1. Data is RAW — dividend steps intact; candles show true wicks; calendars are testable.
2. Calendars exist but at calendar-MONTH resolution (semi-annual, survival 1.00 vs 0.17), NOT as per-event day-lattices at the 2nd-pct tail (survival ≈ chance). CBA and WBC clocks are offset as designed.
3. The tide confound on NST is weak (1.20×, r=0.166) and the defensive-null confound is absent (r=0.037).
4. EOFY on JBH: right direction, z=1.36 — not significant, report as folklore-grade.
5. Organ profiles: liquid tapes share one personality (REJECTION-heavy), gold is decision-heavy red-lean, the REIT is indecision-heavy — the gym has three distinct organ personalities to learn against.

---

# THE VAS BENCHMARK — the index fund to beat (lane VAS-BENCHMARK, added 2026-12-09)

**STANDING PAIR: VAS:PMGOLD (owner law 12-09) — gold instrument vs the index fund to beat.**
The benchmark is the REAL CLOSE PRICES head-to-head: **VAS close vs PMGOLD close over the
same window — a straight comparison of what the market actually printed.** The pair exists
because the law says use the pair; the real prices are the index. No adjustment theory, no
proxy discussion. Data: `data/seal_gym/VAS.csv` (owner-supplied feed: Date as a YYYYMMDD
int, OHLCV only, no AdjClose, no dividend ledger) and the Bedford lane's `data/PMGOLD.csv`
(same feed shape) — both NEVER fetched, never overwritten by `cmd_fetch`. Section 6 of
`python seal_gym.py run` reproduces everything below; full numbers also in
`data/seal_gym/seal_gym_report.json` under `"vas"`.

## V1. VAS profile (MEASURED)

- Span **2009-05-08 → 2026-12-09, 4,455 sessions**; buy-and-hold **50.61 → 112.64 =
  +122.6% over 17.59 years = CAGR +4.65%/yr**.
- **Max drawdown −35.8%: peak 2020-02-20 → trough 2020-03-23 (COVID), recovered
  2021-05-10** — 15 months underwater. Next four: −22.4% (2010-04-15 → 2011-10-04,
  recovered 2013-02-19), −21.0% (2015-03-20 → 2016-02-12, recovered 2017-11-07),
  −18.0% (2021-08-13 → 2022-10-03, recovered 2024-03-08), −14.4% (2018-08-30 →
  2018-12-21, recovered 2019-05-20).
- **Worst calendar year: 2011, −13.31%** (17 full calendar years scored; best 2019
  +21.62%). Yearly: 2009 +25.5% (partial) · 2010 −1.4% · **2011 −13.3%** · 2012 +14.6% ·
  2013 +14.6% · 2014 +1.5% · 2015 −0.8% · 2016 +8.8% · 2017 +7.5% · 2018 −6.4% ·
  2019 +21.6% · 2020 −0.2% · 2021 +12.4% · **2022 −9.7%** · 2023 +10.0% · 2024 +8.0% ·
  2025 +7.5% · 2026 +4.0% (YTD).
- **Dividend status: RAW — distributions NOT reinvested.** Buy-and-hold here UNDERSTATES
  the true VAS investor return by the distribution yield (**~4-5%/yr, stated not
  measured**) → total-return CAGR **~8.7-9.7%/yr**. Every VAS verdict below is
  price-only and therefore conservatively LOW for the fund.

## V2. The benchmark rule — every system vs VAS over the SAME window

A strategy's worth is now `strategy return over window W` vs `VAS buy-and-hold over the
same W`. Honest zeros: where a system does not span the VAS window head, that span is
stated as an absence — never folded into a return.

| system | window W | system b&h | VAS same W | margin | verdict |
|---|---|---|---|---|---|
| BHP.AX | 2009-05-08 → 2026-12-09 | +96.7% | +122.6% | −25.8pp | **LOST** |
| CBA.AX | same | +372.7% | +122.6% | +250.2pp | BEAT |
| WBC.AX | same | +80.7% | +122.6% | −41.9pp | **LOST** |
| NST.AX | same | +120,712% | +122.6% | +120,590pp | BEAT (honesty note V5) |
| CSL.AX | same | +530.7% | +122.6% | +408.2pp | BEAT |
| JBH.AX | same | +464.4% | +122.6% | +341.8pp | BEAT |
| CHC.AX | same | +1,288.7% | +122.6% | +1,166.1pp | BEAT |
| ^AXJO (price index) | same | +130.5% | +122.6% | +7.9pp | BEAT |
| PMGOLD | **2011-01-05 → 2026-12-09** | +314.5% | +85.9% | +228.6pp | BEAT |

The ^AXJO row is the measured fee/tracking drag: the un-investable price index edges the
investable fund's price line by ~7.9pp over 17.6y (~0.4pp/yr — fees + ASX300-vs-ASX200
sampling). The single-name BEAT rows are hindsight-selected (the gym's roster is 2026's
known winners); they are instruments, not achievable strategy returns — the honest
verdict rows are the tradable ones in V3.

## V3. The standing-pair verdict + the Bedford rules vs the fund

**Allocation headline (VAS:PMGOLD, real close prices, same window 2011-01-05 →
2026-12-09): PMGOLD b&h +314.5% (CAGR +9.34%/yr) vs VAS b&h +85.9% (CAGR +3.97%/yr) —
GOLD BEAT THE FUND by +228.6pp of return (+5.37pp/yr of CAGR).** Crediting VAS's stated
4-5%/yr distribution yield narrows it to **VAS total-return CAGR ~8.0-9.0%/yr vs PMGOLD
+9.34%/yr (gold pays no yield): gold still ahead even on total-return terms, but the
margin collapses from 5.4pp/yr to under ~1.3pp/yr — the pair verdict is "gold ahead,
thin once distributions are counted."**

The two admitted Bedford rules (re-walked on the PMGOLD tape with bedford_seal's own
deterministic walk-forward — both reproduce the recorded wall seed exactly; MC quoted
from the seed, not recomputed):

| rule | N | expectancy | MC median final (BOOTSTRAP, 1% risk/trade) | VAS b&h same tape window | verdict |
|---|---|---|---|---|---|
| DARK_CLOUD / UPTREND short | 68 | +0.33 R | +21.3% | +85.9% | **LOST by 64.6pp** |
| DECISION_BEAR / UPTREND short | 34 | +0.11 R | +3.4% | +85.9% | **LOST by 82.5pp** |

Both admitted rules beat their placebo — and BOTH lost to simply holding the index fund
over the same 2011→2026 window. Honest context: they are SHORT rules that traded against
a +9.3%/yr gold bull market, and the MC return is a sizing-dependent simulation vs a
buy-and-hold path (directional comparison, not path-for-path). Rule active windows:
DARK_CLOUD 2011-05-27 → 2026-03-26 (VAS +75.9% over that W), DECISION_BEAR 2011-06-27 →
2025-07-01 (VAS +82.8%).

## V4. The tide re-measured — VAS as the index line

NST big moves (≥2.5% close-to-close) vs the index line, NST clipped to the fund's common
window (2009-05-08 → 2026-12-09; 1,569 events vs 2,107 full-history). Baselines: the
committed Yahoo-lane tide test (git c55d951) measured **+10.0pp** XJO alignment lift on
full history; the GYM-ANALYSIS lane above (§3) used a BHP proxy (63% co-move, 1.20×
enrichment, NST/BHP r=0.166).

| line | aligned | anti | neutral | tide lift | gold-specific | corr all/event days |
|---|---|---|---|---|---|---|
| ^AXJO full history (committed lane) | 35.0% | 19.1% | 45.9% | **+10.0pp** | 65% | 0.143 / 0.198 |
| ^AXJO same-window (control) | 37.3% | 17.3% | 45.4% | +12.5pp | 63% | 0.177 / 0.236 |
| **VAS same-window (THE line)** | **37.6%** | 17.5% | 44.9% | **+12.2pp** | **62% (979/1569)** | 0.169 / 0.229 |

- VAS ≈ XJO on identical events (+12.2pp vs +12.5pp lift; 62% vs 63% gold-specific) —
  the investable fund and the index tell the same story; there is no proxy gap left.
- Headline moves from +10.0pp to **+12.2pp aligned above chance** — and the same-window
  XJO control shows the extra ~2pp is the WINDOW (2009-2026 was a more correlated era),
  not the index choice. **62% of NST's big moves remain gold-specific.**
- **BHP vs VAS: corr 0.654, beta 1.20, R² 0.427** — 43% of BHP's daily variance is just
  the market fund; BHP closes same-direction as the fund on **84.0%** of fund-moving days
  (|VAS| ≥ 0.5%, n=2,262), and **73.0%** of BHP's own big moves (≥2.5%, n=552) are
  VAS-aligned. BHP's "tide" is mostly the fund plus one extra commodity leg (beta 1.2) —
  a leveraged market proxy, not a separate market.

## V5. Honest gaps (VAS section)

1. VAS.csv and PMGOLD.csv are owner-supplied feeds (Date int, OHLCV, no AdjClose, no
   dividend ledger): the price line, distributions NOT reinvested. The 4-5%/yr
   distribution yield is a STATED band, not measured; every VAS verdict here is
   therefore conservative against the fund.
2. NST's +120,712% is the feed's own line: no split-scale discontinuity exists in the
   series (largest overnight jumps all < 3.5x — measured) and 2008-09 rows are frozen
   zero-volume pads; but it is hindsight-selected survivorship, not an achievable return.
3. Bedford MC median-final returns are BOOTSTRAP equity simulations (1% risk/trade)
   compared against a buy-and-hold path — directional, honestly labeled, not
   path-for-path.
4. VAS starts 2009-05-08, so the tide re-measure clips NST to 1,569 events; PMGOLD
   starts 2011-01-05, so its verdict window starts there and 2009-05-08 → 2011-01-05 of
   the VAS window is reported as an honest absence.

---

# CALENDAR TRADES — the gym's first traded hypothesis (lane CAL-TRADE, added 2026-12-10)

**VERDICT: NEGATIVE — LOST to VAS.** The gym's discovered ex-div clocks are real as
CALENDARS (findings 2b), but the rally-into-ex-div is NOT tradable on this data with
these clocks, walk-forward: win-rate 50.6% (inside the drift band), mean trade +0.13%
vs +0.55% unconditional drift, composite CAGR **+0.42%/yr vs VAS +3.95%/yr → LOST by
3.53pp/yr**. A negative verdict is a legitimate finding — it is the headline.
`python seal_gym.py calendar` (section 7, appended to `seal_gym.py`; pure stdlib,
deterministic, gates printed before results) reproduces everything below.

## THE RULE (one rule, declared before running — no parameter shopping)

- CLOCK (no lookahead): year Y's predicted ex-div date for clock month m = **median
  day-of-year of month-m ledger occurrences in years < Y** (expanding window), mapped
  into year Y, tolerance ±14d (the declared H4 window). Year Y never sees year Y's
  dates; the earliest years trade on whatever history exists — honestly weaker (NST's
  ledger starts late → first trade 2014; CSL/BHP's pre-tape ledger history fires 2007
  trades). The ledger stands in for the public dividend calendar a trader holds.
- TRADE: **LONG entry = 10 sessions before the predicted ex-div date, EXIT = 2
  sessions before it** (out before the drop); 8 sessions held, 100% of the ticker,
  cash earns 0% outside windows; honest skips where no history or no tape sessions.
- CLOCKS traded (findings 2b, fixed before the backtest): CBA Feb/Aug · WBC May/Nov ·
  CHC Jun/Dec · JBH Feb/Aug · BHP Mar/Sep · NST Mar/Sep · CSL Mar/Sep.

## THE GATES (declared before running; the script prints them first)

| gate | declared | measured | verdict |
|---|---|---|---|
| 1 WIN-RATE | % positive vs the ~50-55% drift chance band | **128/253 = 50.6%** | inside the drift band |
| 2 MEAN vs DRIFT | mean trade vs the ticker's unconditional 8-session window mean | **+0.13% vs +0.55%** (edge −0.35pp/trade; vs VAS over the same dates +0.15% → −0.02pp, n=233 matched) | does NOT beat just-holding |
| 3 EX-DROP AVOIDANCE | strategy vs always-in around each ex-div | always-in **−1.73%** mean per ex-div span (j−3→j+2, n=266) vs strategy **−0.24%** → **+1.49pp/span better** | the drop is partially dodged — not enough |
| 4 BENCHMARK | strategy CAGR vs VAS CAGR, 2011-01-01 → 2026-12-09 (15.93y) | **+0.42%/yr vs +3.95%/yr** | **LOST by 3.53pp/yr** |

## PER TICKER (253 trades fired of 280 predicted windows; 27 honest skips)

| ticker | clock | fired | win | mean trade | drift | edge | ate the drop | CAGR 2011+ | vs VAS |
|---|---|---|---|---|---|---|---|---|---|
| CBA | Feb/Aug | 39 | 53.8% | +0.50% | +0.28% | +0.22pp | 11/39 | +0.36%/yr | LOST |
| WBC | May/Nov | 39 | **20.5%** | **−3.34%** | +0.15% | **−3.50pp** | 23/39 | **−5.32%/yr** | LOST |
| CHC | Jun/Dec | 38 | 63.2% | +0.85% | +0.87% | −0.02pp | 0/38 | +2.77%/yr | LOST |
| JBH | Feb/Aug | 37 | 75.7% | +3.89% | +0.53% | **+3.36pp** | 7/37 | **+6.68%/yr** | **BEAT** |
| BHP | Mar/Sep | 35 | 51.4% | −0.50% | +0.25% | −0.75pp | 8/35 | −1.89%/yr | LOST |
| NST | Mar/Sep | 25 | 52.0% | +1.07% | +1.49% | −0.42pp | 12/25 | +1.33%/yr | LOST |
| CSL | Mar/Sep | 40 | 40.0% | −1.03% | +0.31% | −1.34pp | 31/40 | −2.37%/yr | LOST |

Equity curves compound each year's trades per ticker (full-history final equity: CBA
x1.16, WBC x0.25, CHC x1.32, JBH x3.71, BHP x0.81, NST x1.23, CSL x0.65). The yearly
table (per-ticker annual vs VAS over the same calendar years) prints in the script;
the equal-weight composite beats VAS in only 4 of 16 benchmark-span years — 2011,
2015, 2018, 2022, exactly the four VAS-down years: the strategy's only win mode is
being in cash while the market falls.

## WHY IT LOST (measured)

1. **The pre-dividend rally is absent on 6 of 7 tapes.** The trade holds [T−10 → T−2]
   — entirely BEFORE the drop — so any rally-into-ex-div must show up as a positive
   mean. Measured: +0.13%/trade vs +0.55% drift. WBC is the cleanest kill: 20.5%
   win-rate, −3.34%/trade — the May/Nov windows RIDE DOWN into the ex-div.
2. **The clock is too coarse to dodge the drop.** The median day-of-year prediction
   misses the actual ex-div by 2-6 days (median, per ticker) against a 2-session exit
   margin, so **92/253 trades (36.4%) were still holding at the actual ex-div
   session** — CSL worst (31/40; its ex-div day-of-year drifts across years and the
   median lags it). That is why WBC/CSL eat full dividend drops inside "pre-div"
   trades.
3. **The drop is real and the strategy does dodge part of it** — the one genuine
   positive: always-in loses −1.73% around each ex-div, the strategy's same spans
   only −0.24% (+1.49pp/span). But dodging a ~−1.7% event twice a year cannot fund a
   strategy that gives up 3.5pp/yr of market drift.
4. **The only winner is the confound.** JBH (+3.36pp/trade, +6.68%/yr, the single
   BEAT) wins on Feb/Aug — but JBH's Feb/Aug is REPORTING SEASON (results-day
   moves), not a dividend clock. The honest reading is "buy 10 sessions before
   results dates", a different hypothesis than the one traded.

## HONESTY

- Expected-dividend caveat: rally-into-ex-div is a known anomaly. This test asked
  only whether it is tradable on THIS data with THESE clocks, walk-forward, no
  lookahead. It is not.
- Costs NOT modelled (stated): fills assumed at session closes (no overnight-gap
  fill risk), zero brokerage/slippage, no CGT, cash earns 0% outside windows,
  distributions uncollected while in cash. The ticker leg exits BEFORE ex-div so it
  never collects the dividend — it harvests the price rally only. VAS is the price
  line (V1), so the benchmark is price-vs-price and conservatively LOW for the fund
  by its ~4-5%/yr stated yield — the true gap is WIDER than 3.53pp/yr.
- CSL's briefed "every-2nd Mar/Sep" clock is NOT what the ledger measures — CSL pays
  BOTH Mar and Sep every year (e.g. 2026-03-09 + 2026-09-09); the measured
  semi-annual clock traded both windows.
- NST is a hindsight-selected survivor tape (V5); its trades inherit that tilt. Its
  ex-div spans are POSITIVE (+1.08% always-in) — gold rallies through its ex-dates,
  so "avoiding" them cost it.
- Nothing was tuned after peeking: clock months (findings 2b), the ±14d tolerance
  (H4), T−10/T−2, and the four gates were declared before the run.

---

# THE STAGGERED ROTATION — always in the accumulation window (lane ROTATION, added 2026-12-10)

**VERDICT: NEGATIVE — LOST to VAS, and LOST to every no-skill baseline.** The clocks
ARE staggered across the year (findings 2b), but there is no accumulation-window edge
to stagger: the window itself is a negative-expectancy holding (findings 7), so
rotating WHO holds it just rotates the loss. Full-history rotation (net of stated
brokerage) **CAGR −17.53%/yr vs VAS +4.65%/yr → LOST by 22.18pp/yr**; vs equal-weight
all-7 maintained **LOST by 38.33pp/yr**. Max drawdown −97.0% vs the fund's −35.8%.
`python seal_gym.py rotation` (section 8, appended to `seal_gym.py`; pure stdlib,
deterministic, rules printed before results) reproduces everything below.

## THE RULE (one rule, declared — zero new parameters)

- CLOCK: identical walk-forward to section 7 — year Y's predicted ex-div = median
  day-of-year of that month's ledger occurrences in years < Y (expanding, no
  lookahead). Windows mapped: CBA 40 · WBC 39 · CHC 38 · JBH 37 · BHP 35 · NST 25 ·
  CSL 40. NST has no ledger history before 2012 → cannot qualify before 2013
  (honest absence).
- ENGINE: at each session, QUALIFIERS = tickers whose next predicted ex-div is
  2..10 trading sessions away (section 7's [T−10 → T−2] window). Hold the
  equal-weight basket of qualifiers; **if none qualify, hold the previous basket
  (rotation, not forced exit)**; before the first window, cash earns 0%.
- DATA: 7 raw tapes share one identical 5,000-session master calendar
  (2007-03-13 → 2026-12-09); VAS joins all 4,455 sessions from 2009-05-08 — the
  three-way CAGR comparison uses that common window (17.59y).

## THE NUMBERS (common window 2009-05-08 → 2026-12-09, all books price-only)

| book | CAGR | maxDD |
|---|---|---|
| **ROTATION (net $10/leg)** | **−17.53%/yr** (gross −5.11%/yr; full 2007+ tape −25.37%/yr, maxDD −99.8%) | **−97.0%** |
| VAS buy-and-hold (the fund) | +4.65%/yr (+4-5%/yr stated yield NOT counted) | −35.8% |
| Equal-weight all-7 **b&h** | +32.78%/yr | −56.5% |
| Equal-weight **maintained** (daily rebal 1/7, cost-free) | +20.80%/yr | −37.1% |

Verdicts: vs VAS **LOST by 22.18pp/yr** · vs EW b&h **LOST by 50.31pp/yr** · vs EW
maintained **LOST by 38.33pp/yr**.

**EW caveat (V5 bites here):** the equal-weight b&h book drifts to ~90% NST (its
hindsight-selected line does +952x over the window) — that is why +32.78%/yr is NOT
a real baseline; EW maintained is the honest "just holding all seven equally" book.
The rotation loses to BOTH, so the NST caveat cannot rescue it.

## ROTATION MECHANICS (measured)

- **16.2 switches/year** (319 basket→basket switches over 17.59y, 320 spells);
  505 legs traded → **$5,050 brokerage** (5.05% of the $100k book — and the fixed
  $10/leg compounds brutally as the book shrinks: gross −5.11%/yr → net −17.53%/yr).
- **WIN-RATE BY ROTATION: 128/319 = 40.1%** — switches where the newly-held basket
  beat the abandoned one over the new holding period; mean edge **−1.73%/switch**
  (median −0.09%). The timing is a coin that lands against you.
- **Exposure: live windows only 34.9% of sessions; carried 65.1%; cash 0%.** Basket
  size when invested: mean 1.12 (max 3) — the clocks almost never overlap, so the
  "staggered coverage" is mostly sequential single names, not a covered year.
- Held time: CSL 30.8% · CHC 27.7% · WBC 21.7% · CBA 9.3% · NST 8.2% · JBH 7.4% ·
  BHP 6.7%. "Rotation, not forced exit" hands the book to whoever's window fired
  LAST before a quiet stretch — and that is systematically the weakest tape.

## THE HONEST DECOMPOSITION (pp/yr of CAGR, same window)

**rotation − VAS = −22.18 = universe beta (EW − VAS) +28.13 + rotation timing
(rot − EW) −50.31** (−38.33pp/yr vs EW maintained).

- The 7-stock universe is a monster vs the fund (+28pp/yr) — but that is the
  hindsight-selected roster (V5), not an achievable edge.
- **The rotation timing is the whole loss.** The rotation does not add timing
  value, it subtracts ~38-50pp/yr of it.
- And the seed of the failure: **the accumulation window itself is a
  negative-expectancy holding — mean daily return in live windows −0.0217% vs
  carried days −0.0437% (both below zero).** Section 7 already measured the
  rally-into-ex-div as absent on 6/7 tapes; the rotation inherits that and adds
  carrying risk on top.

## WHY IT LOST (measured)

1. **A rotation needs an edge in the thing being rotated INTO.** The [T−10 → T−2]
   window has none (findings 7: mean +0.13%/trade vs +0.55% drift). Staggering six
   negative-expectancy windows across the calendar produces always-invested
   negative expectancy.
2. **Carrying is the poison.** 65.1% of sessions hold a basket whose window has
   PASSED — through the predicted ex-div drop and the drift beyond; carried days
   average −0.0437% (worse than live days). "Not forced exit" means never
   harvesting the only positive the calendar trade had (ex-drop avoidance).
3. **The clock assigns held time perversely.** Long carries land on CSL/CHC/WBC —
   section 7's three worst tapes (WBC −3.34%/trade). WBC alone accounts for
   −196% of log return over the run.

## HONESTY

- Costs STATED: $10 brokerage per leg, fills at session closes, no slippage, no
  CGT; cash earns 0% (it never got the chance — cash sessions 0). Raw price lines
  everywhere: distributions uncollected on ALL books incl. VAS — price-vs-price,
  conservatively LOW for the fund, so the true gap is WIDER than 22pp/yr.
- The rotation holds tickers THROUGH their predicted ex-div dates during carries,
  so in reality it would collect some dividends; the price line does not credit
  them. Measured dividend steps are ~−1% to −5% twice a year per name — not
  remotely enough to close a 22pp/yr gap.
- One rule, zero tuned parameters: the [T−10 → T−2] window and the clock months
  are section 7's declared constants; nothing was changed after peeking at this
  run. A negative verdict is a legitimate finding — it is the headline.
- The staggering is real as a CALENDAR fact (findings 2b: disjoint month clocks,
  survival 1.00) — this test asked only whether it is TRADEABLE. It is not.

