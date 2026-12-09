# SEAL-GYM FINDINGS — the 8-ticker ASX universe (Bedford calendar-clock lane)

Date: 2026-12-09 · Lane: seal-gym (MORTAR Bedford experiments) · Script: `seal_gym.py` · Data: `data/seal_gym/`
Deterministic, stdlib-only. Reproduce: `python seal_gym.py all` (fetch + run).

## 0. Source reality (the hygiene law, measured not assumed)

- **stooq.com is DEAD for programmatic fetch** — it now serves a JavaScript proof-of-work
  challenge to non-browser clients (curl and plain fetchers both get the challenge page, no CSV).
  REPORTED per the data-hygiene law. Swapped to the public Yahoo Finance chart v8 endpoint
  (`period1=0` full history), which additionally serves an **explicit EX_DIVIDEND event feed**
  — exactly what the ledger law needs.
- **The quote OHLC is RAW/UNADJUSTED** (verified by hand): CBA ledger ex-div 2024-02-20
  ($2.15): raw close 2024-02-20 → 02-21 = **-1.99%** (the dividend step, live in the wicks),
  while the AdjClose column moved only **-0.15%** (smoothed twin). Raw OHLC is stored in
  `<ticker>.csv`; the adjusted twin + the EX_DIVIDEND ledger live alongside
  (`AdjClose` column; `<ticker>_divledger.csv`). Adjusted data was NOT used for anatomy.
- **Ledger dates are coarse**: many are record dates, some are non-trading days (Sundays in the
  old era — e.g. CBA 2003-02-16). The effective step session lands at -1..+2 sessions around
  the ledger date, so step verification uses a ±2-session window: 59-87% of ledger events show
  the raw dividend-scale step (higher in the modern era; pre-2000 rows are partly padded).
- **Old-era padding measured**: zero-volume rows BHP 2899/9966, WBC 2902/9965, CBA 1953/9010,
  ^AXJO 6240/8609 (index volume is synthetic). Bar-organ percentages are therefore reported
  separately for the modern real-data era (2006+), where they are stable.

### Per-ticker data status

| ticker | span | rows | divs | raw step@window | adj also steps | median raw step | zero-vol rows |
|---|---|---|---|---|---|---|---|
| BHP.AX | 1988-01-29 → 2026-12-09 | 9966 | 80 | 55% | 39% | 2.6% | 2899 |
| CBA.AX | 1991-09-30 → 2026-12-09 | 9010 | 70 | 63% | 17% | 2.8% | 1953 |
| WBC.AX | 1988-01-29 → 2026-12-09 | 9965 | 77 | 62% | 19% | 3.0% | 2902 |
| NST.AX | 2003-12-16 → 2026-12-09 | 5824 | 30 | 87% | (80%*) | 2.0% | 683 |
| CSL.AX | 1994-05-31 → 2026-12-09 | 8313 | 65 | 78% | (66%*) | 1.6% | 1251 |
| JBH.AX | 2003-10-22 → 2026-12-09 | 5863 | 46 | 87% | 54% | 2.5% | 14 |
| CHC.AX | 2005-06-09 → 2026-12-09 | 5442 | 41 | 59% | 39% | 2.7% | 27 |
| ^AXJO  | 1992-11-23 → 2026-12-09 | 8609 | 0  | n/a (index) | n/a | n/a | 6240 |

(*) the ±2-session window test is lenient for high-vol names — for NST/CSL ordinary daily
volatility clears the threshold, so their adj-step figures are upper bounds, not evidence.

## 1. Bedford bar-organ extraction (owner gates, verbatim)

DECISION body/range ≥ 0.80 (B=bullish/R=red) · INDECISION body/range ≤ 0.15 ·
REJECTION wick/body ≥ 2.0 · two-bar: engulfing, piercing line, dark cloud cover.
Full history counts (modern-era 2006+ percentages in parens):

| ticker | DECISION | INDECISION | REJECTION | ENGULF | PIERCE | DARK | dark-on-exdiv |
|---|---|---|---|---|---|---|---|
| BHP | 932 9.4% (11.2%) B444/R488 | 164 1.6% (1.5%) | 1814 18.2% (26.9%) | 319 (4.4%/bar) | 35 | 43 | **1/43** |
| CBA | 1023 11.4% (13.0%) B522/R501 | 99 1.1% (1.1%) | 1783 19.8% (25.6%) | 518 (7.5%/bar) | 32 | 69 | **2/69** |
| WBC | 930 9.3% (11.1%) B470/R460 | 165 1.7% (2.1%) | 1866 18.7% (27.3%) | 485 (6.6%/bar) | 42 | 46 | **1/46** |
| NST | 925 15.9% (15.1%) B390/R535 | 276 4.7% (4.9%) | 917 15.7% (17.2%) | 305 (5.5%/bar) | 23 | 27 | 0/27 |
| CSL | 1022 12.3% (11.9%) B482/R540 | 155 1.9% (1.3%) | 1801 21.7% (26.3%) | 536 (7.6%/bar) | 53 | 58 | **1/58** |
| JBH | 745 12.7% (11.9%) B384/R361 | 179 3.1% (1.9%) | 1500 25.6% (26.7%) | 511 (8.6%/bar) | 32 | 41 | **2/41** |
| CHC | 788 14.5% (14.0%) B405/R383 | 467 8.6% (8.2%) | 1185 21.8% (22.3%) | 422 (7.8%/bar) | 19 | 38 | **2/38** |
| ^AXJO | 1829 21.2% (27.2%) B1046/R783 | 10 0.1% (0.1%) | 1540 17.9% (22.8%) | 977 (15.1%/bar) | 16 | 17 | 0/17 |

Hygiene payoff measured: **1-2 dark-cloud "reversals" per ticker (2-5% of all dark-cloud
signals) actually sit inside an ex-div step window** — the dividend ledger is what keeps
them from being read as reversals (EX_DIVIDEND happens-before GAP_DOWN).
REJECTION is the dominant organ on stocks (16-27% of bars); the index is the outlier
(27% DECISION bars, 15% of bars produce engulfing).

## 2. Calendar clocks (blind discovery)

Signature = close-to-close drop ≥ 1.5%, gap-down ≥ 0.5%, gap-dominated (|gap| ≥ 35% of the
move), and no reclaim of the prior close for 3 sessions. No calendar, no ledger months fed
in; the clock (dominant months + median interval) is fitted on the detected events alone;
the ledger is consulted afterwards only for attribution and specials.

| ticker | detected clock | period | M13 survival (detected events) | ledger coverage | residual rhythm |
|---|---|---|---|---|---|
| BHP.AX | Mar+Sep | ~6.1 mo | 0.62 | 0.44 | none |
| CBA.AX | **Feb+Aug** | **~6.0 mo** | **0.91** (42/46; regular ✓) | 0.87 | none |
| WBC.AX | **May+Nov** | **~6.1 mo** | **0.89** (39/44) | 0.60 | none |
| NST.AX | Mar+Sep (n=12, small divs) | ~6.4 mo | 1.00 (tiny n) | 0.83 | **none (504 events)** |
| CSL.AX | Mar+Sep weak (only every 2nd div detected) | ~11.9 mo | 0.88 | 0.82 | **none (252 events)** |
| JBH.AX | Feb+Aug | ~6.0 mo | 0.96 (25/26) | 0.85 | none |
| CHC.AX | **Jun+Dec** | half-yearly | **1.00** | **1.00** | none |

Off-clock detected events are all **named specials** (e.g. CBA 2000-09 $0.72 special,
BHP Oct specials 1988/1992/1997, WBC June era-exits 2001-2004) — not clock noise.

### The CBA/WBC offset verdict: **SEPARATED** (zero month overlap)

- CBA clock = **Feb+Aug**, era-stable (ledger Feb×31 + Aug×30 = 87% of all 70 divs; both
  halves of history agree). Detected-event M13 survival 0.91 and the only regular clock in
  the big names.
- WBC clock = **May+Nov** (2005+ era; ledger May×19 + Nov×22). WBC actually shifted its
  calendar — pre-2005 the ledger is Jun×17 + Dec×9 + Nov×5 — **but it stayed offset from
  CBA in every era** (Jun/Dec → May/Nov, never touching Feb/Aug).
- The blind price-side detector reproduced both clocks and the separation with NO calendar
  input. This is the calendar-clock test's cleanest pass: two same-sector banks, two
  different clocks, separated by three months.

### The CSL null baseline: **CLEAN** (weak dividend clock, no market clock)

CSL pays semi-annually but its dividend steps are small (median raw step 1.6%, ~0.4% of
price in the modern era), so only every second one is detectable at the 1.5% gate — the
detected "clock" is Mar+Sep with an 11.9-month median interval (i.e. NOT a reliable
half-year rhythm in price anatomy). Its 252 market-driven residual drops carry **no month
rhythm** (no month holds ≥20% of events). Non-cyclical name = no strong clock, as predicted.

### NST vs BHP (the confound pair)

NST's ledger clock (Mar+Sep, n=12 detected) is nominal — its dividends are ~1.3-1.5% of
price, mostly sub-threshold. Its 504 market-driven step-downs have **no calendar rhythm**.
BHP shows a semi-annual rhythm (~6.1 mo median interval) whose months have shifted eras
(Feb+Sep → Mar+Sep; the ledger shows four payout calendars since 1988), so a single static
month-pair clock fails strict M13 there (0.62). Gold and iron-ore do not share a clock;
whether they share a tide is §3.

## 3. The tide test (do-operator confound, NST big moves ≥2.5% vs ^AXJO)

NST had **2107 big moves** (it is a genuinely wild name: 36% of sessions move ≥2.5%).

| measure | value |
|---|---|
| XJO same-day aligned with NST move | **35.0%** vs 25.0% chance baseline → **tide lift +10.0pp** |
| XJO anti-aligned | 19.1% (chance 25.0%) |
| XJO neutral (<0.5% move) | 45.9% (chance 50.0%) |
| corr(NST, XJO), all days | **0.143** |
| corr(NST, XJO), event days only | **0.198** |
| corr(NST, BHP) all days | 0.152 · NST-BHP same-direction co-move 49.0% |
| **gold-specific events** | **1369/2107 = 65%** |

**Confound control measured and bounded**: the market tide carries a real but small slice of
NST's big moves (+10pp above chance; event-day correlation 0.198 vs 0.143 baseline).
65% of NST's big moves are gold-specific — a Bedford operator must NOT read NST moves as
the market tide, and must not read its ex-div rhythm as a market clock either.

## 4. EOFY seasonality in JBH (June-30 tax-loss selling): **REFUTED at the monthly scale**

23 Junes measured (2004-2026), month open → month close:

| measure | value |
|---|---|
| June median | **+4.09%** (typical month median: +1.62% — June is an ABOVE-median month) |
| July median | +7.19% |
| June-down years | 6/23 |
| June-down → July-up | 3/6 |
| EOFY window (last-5 June → first-5 July sessions) | last5-June median **+1.55%**, first5-July median **-0.13%**; tail-down-then-head-up only 2/23 |

There is no tax-loss June in JBH: June rallies into June 30 (median +1.55% in the last five
sessions) and July OPENS soft (-0.13% in the first five) — the opposite shape of the
sell-in-June/rebound-in-July story. The only June meltdowns are identifiable macro events
(2015 -10.2%, 2018 -6.1%, 2019 -7.7%, 2022 -16.5%), not a calendar law. The owner-predicted
EOFY clock does not reproduce in the gym; the dividend clock (Feb/Aug, M13 0.96) is JBH's
only real calendar.

## 5. Honest gaps

1. **stooq swap**: the named source is behind a JS challenge; the gym runs on the public
   Yahoo chart endpoint instead (raw OHLC + explicit dividend events). Adjust-status was
   measured, and the raw-series verification is documented above.
2. **Pre-2000 ASX rows are partly padded** (zero-volume, sometimes frozen OHLC — BHP/WBC
   ~29% of rows). Organ percentages and step verification are reported separately for the
   2006+ real-data era.
3. **Ledger dates are coarse** (record-date-ish, sometimes Sundays): ex-div attribution uses
   ±2-session windows; per-event step hit rates 55-87% are a ceiling-quality measure, not
   an exact session match.
4. **Strict M13 (clock reproduces 100% of detected events) passes only on CHC** (and on
   NST's tiny n=12). The big names sit at 0.88-0.96 with every miss individually named
   (special dividends or calendar-era shifts) — reported as measured, not rounded up.
5. The ex-div signature is my operationalization of "gap-down with no reversal
   continuation": drop ≥1.5%, gap ≥0.5% and ≥35% gap-dominated, 3-session no-reclaim.
   Gates are fixed constants of the gym, not fitted per ticker.
6. CHC.AX history starts 2005 (its REIT listing/renaming lineage), JBH 2003 — spans are
   listing-limited, not fetch-limited.

## 6. What the gym is for (Bedford contract)

`data/seal_gym/<ticker>.csv` (Date,Open,High,Low,Close,Volume,AdjClose — RAW OHLC),
`<ticker>_divledger.csv` (Date,Event,Amount_AUD — the EX_DIVIDEND events), and
`seal_gym_report.json` (full machine-readable results) are the fixed corpus for the
bar-organ/calendar-clock tests: known clocks to discover blind (CBA Feb/Aug, WBC May/Nov,
CHC Jun/Dec), a named confound (NST vs the XJO tide), a null (CSL), and a refuted folk
clock (JBH EOFY). A Bedford run that fails to separate CBA from WBC, or that reads NST
as the tide, is not surviving its own gym.
