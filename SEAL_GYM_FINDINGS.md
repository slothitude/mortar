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
