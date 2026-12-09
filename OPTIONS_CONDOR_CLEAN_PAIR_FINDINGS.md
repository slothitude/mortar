# CBA + CSL CLEAN-PAIR IRON CONDOR STUDY — always vs quiet-window arms

Lane: OPTIONS-P2.5c (Mortar options phase, 2026-12-10). The clean-pair lane: the two
tickers the lib sweep cleared on BOTH plumbing tests (REAL clocks + condor credit
> round trip at 1 lot).
Script: `options_condor_clean_pair.py` — replay `python C:/Users/aaron/mortar/options_condor_clean_pair.py`.
Data (read-only): `data/seal_gym/CBA.AX.csv` (ISO-dated, 9,010 sessions
1991-09-30 -> 2026-12-09), `data/seal_gym/CSL.AX.csv` (ISO-dated, 8,313 sessions
1994-05-31 -> 2026-12-09), `data/seal_gym/VAS.csv`, `data/PMGOLD.csv` — the KingCoin legs.
All four RAW unadjusted closes.

THE QUESTION (pre-registered, owner frame): the lib sweep measured that CBA (~$112)
and CSL (~$161) condor credits can pay their $80 plumbing, where BHP's $67 median
could not. Do condors on CBA and CSL actually WIN walk-forward? "PAYS" is a
premium-vs-cost claim only — whether it WINS is what this study measures. Standing
default: **NO OPTIONS.** The FAIL is a fine outcome; nothing was tuned toward success.
Protocol written and frozen BEFORE the first run; results in section 3 came after.

---

## 1. THE CALENDARS (measured vs assumed — stated before any results)

The clean pair's clocks are the strongest in the house (LIB_FINDINGS.md §clocks:
survival 1.00 vs 0.17 chance on both):

| ticker | clock | status | ledger facts (data/seal_gym/*_divledger.csv) | danger windows |
|---|---|---|---|---|
| CBA | **Feb/Aug** | MEASURED (39/39 recent hold, seal-gym 2b) | 70 ledger ex-divs: 31 Feb + 30 Aug; **9 early-tape rows drift** (1 Mar, 3 Apr, 4 Sep, 1 Oct) OUTSIDE the fixed windows — stated, not hidden | **Feb 10 – Mar 05** and **Aug 10 – Sep 05** |
| CSL | **Mar/Sep** | MEASURED (40/40 hold, seal-gym 2b) | 65 ledger ex-divs: 25 Mar + 28 Sep; **CSL pays BOTH months every year** (the gym's special case — two drops/yr, the largest aggregate dividend in the house); recent cadence Mar 08–10 / Sep 09–11; **12 early-tape rows drift** (7 Apr, 1 Aug, 2 Oct, 2 Nov) outside the windows | **Feb 25 – Mar 25** and **Aug 25 – Sep 25** |

Every date assumption, stated:

1. **Ex-div dates**: MEASURED from the ledgers. Recent CBA steps land Feb 17–21 /
   Aug 16–21; recent CSL steps land Mar 08–10 / Sep 09–11.
2. **Results dates**: **ASSUMED** (no results-date tape in the repo). CBA ~Feb 20 /
   ~Aug 20 (its ex-div follows results within days, per the ledger cadence); CSL
   ~Feb 25 / ~Aug 25. Labelled ASSUMED everywhere used.
3. **The windows** are the span a breakout is most likely (results run-up, ex-div
   gap inside it), derived from 1 + 2. They are FIXED YEARLY windows: the pre-2010
   ledger drift (CBA Mar/Apr/Sep/Oct, CSL Apr/Oct/Nov) escapes them — ARM B cannot
   skip what the windows do not see. That is a stated blind spot of the filter,
   identical in spirit to the BHP lane's.
4. **ARM B skip rule**: identical to BHP — skip any month whose holding period
   **[entry date, expiry date]** (the full 45-day at-risk window) intersects a
   danger window. Date-range overlap against the yearly-recurring windows; no
   hardcoded month list.

---

## 2. PRE-REGISTERED PROTOCOL (written before the run; run exactly as written)

Mirror of the BHP iron-condor lane (`options_condor_study.py`, OPTIONS-P2.5b) —
same machinery, copied inline into the script with credit, adapted per ticker in
exactly the three places listed. Nothing else differs.

1. **Universe**: CBA and CSL RAW unadjusted closes (`Close` column; `AdjClose`
   ignored — the ex-div gaps are information). RAW convention matches the KingCoin
   bar (VAS/PMGOLD RAW closes, no dividend credit on any side of the comparison).
2. **Four arms** (two tickers x two calendar arms, all mechanical):
   - **CBA ARM A "always"** / **CSL ARM A "always"**: every calendar month with
     >= 15 trading days in the span, open ONE iron condor at the month's first
     session close.
   - **CBA ARM B "quiet-window"** / **CSL ARM B "quiet-window"**: identical, except
     skip months whose [entry, expiry] touches that ticker's danger windows
     (section 1). ARM A − ARM B per ticker = the measured value of the calendar.
3. **Construction (identical everywhere)**:
   - 45 calendar DTE at open (expiry = entry date + 45 days).
   - Short strikes at the **delta-0.20 put** and **delta-0.20 call**, inline
     Black-Scholes (`math.erf` normal CDF, ~30 lines, in this script —
     `options_greeks.py` is ANOTHER LANE'S FILE: not imported, not read, not
     modified). Bisection on K.
   - **STRIKE GRID — the declared deviation from BHP** (pre-registered, stated
     here in advance): BHP used the $0.50 grid, but $0.50-grid strikes do not
     exist at CBA ($100–190) or CSL ($200–300) price levels. This study rounds
     strikes to **the nearest $1.00 when the strike is below $100, the nearest
     $2.50 at/above $100** — ASX-style listing intervals, per strike level. Exact
     live grids are UNVERIFIED against a chain (a P1 question, section 5). The
     **wing width stays $5 exactly** ($1 grid = 5 steps; $2.50 grid = 2 steps), so
     every condor is still K and K±5. If rounding parks a put at/above spot or a
     call at/below spot it is nudged ONE grid step (of its own band) the safe way
     — mechanical, declared here.
   - Wings $5 wide, 1 contract per leg ($100 per point of width). r = 4.25% flat.
   - **sigma_implied = trailing 60-session realized vol (std of log closes,
     annualized x sqrt(252)) x 1.15 markup** primary; sensitivity sweep
     **1.00 / 1.15 / 1.30** — three columns for every metric, no cherry-picking.
     One consistent inline world for entries, marks, exits. (The lib sweep quotes
     CBA rv60 ~20%, CSL ~27%; the script measures the trailing series it actually
     feeds the pricer and prints mean/median/current.)
4. **Exit**: at **21 calendar DTE remaining** (first session on/after entry + 24
   calendar days, at that close), OR when the spread's inline value >= **2x the
   credit** (tested wing; checked every session close from entry+1), whichever
   first. **Roll: NEVER** — one cycle per month. Cycles whose exit falls past the
   data end are marked at the last close and labelled `data_end`.
   **Stop-threshold readings — both run and reported** (the BHP lane's declared
   amendment, adopted up front rather than discovered): **NET** = 2x the credit
   banked after entry costs; **GROSS** = 2x the market credit the condor was
   written for (the owner's "tested wing" semantics). Primary tables = GROSS.
   With CBA/CSL credits claimed ABOVE the $80 round trip the net reading should
   not degenerate as BHP's did — that is an expectation to check, not a tune.
5. **Costs**: **$10 brokerage per leg per side** (4 legs = $80 round trip) + **0.5%
   bid-ask cross** — entry proceeds reduced by 0.5% of the entry credit; exit
   payment increased by 0.5% of the closing spread value (sell at bid in, buy at
   ask out).
6. **Dividend honesty**: RAW tape — no dividend credited anywhere, to the condor
   or to the buy-and-hold judges. The condor's short CALLS face early assignment
   into every ex-div (CBA once per Feb/Aug pair; CSL TWICE a year, Mar AND Sep) —
   **UNMODELED** (European BSM), a bias against the seller, worst in the weeks
   before each drop — i.e. exactly inside both tickers' danger windows. This
   footnote hangs under every table.
7. **Tail accounting (mandatory)**: every cycle loss > 2x the credit received is
   listed individually (exit date, ticker move over the holding period, loss in
   AUD), all three markups, both arms. Both crash histories must appear in the
   logs: CSL 2020 (it FELL hard early-2020, then doubled) and CBA's GFC-era tape
   (the CBA tape reaches 1991, so 2008 lives in the appendix window).
8. **Capital model**: margin = wing x 100 − credit received (~$350–430 per condor
   on these credits) on a **$10,000 pool**, 1 contract. Overlapping cycles allowed
   (45 DTE > 1 month); **peak concurrent margin and peak open-count are reported
   against the pool**. Idle cash earns nothing. Pool equity is marked **daily**
   (cash − buy-back cost of open positions), so maxDD sees intra-trade drawdown.
   A pool whose marked equity goes below zero is labelled RUINED (a real broker
   halts the account at zero; CAGR past bankruptcy is meaningless).
9. **Verdict per arm per ticker**: CAGR / maxDD / win rate vs **KingCoin
   buy-and-hold** (never-rebalanced 50/50 VAS:PMGOLD at genesis 2011-01-05, the
   owner's replayable bar: **7.15%/yr, maxDD −25.6%**) and vs **VAS buy-and-hold**,
   same span; credits collected vs losses paid; tail count and sum; and
   ARM A − ARM B = the calendar filter's measured value per ticker.
10. **Spans**: **primary verdict window = 2011-01-05 -> last session** (the
    KingCoin genesis window) for both tickers, so all verdict rows are same-window
    and the owner bar is directly replayable. Arms need 60 prior sessions of vol
    history, so the first condor opens ~Apr 2011; benchmarks run the full window
    from genesis. KingCoin/VAS rows are computed on the VAS n PMGOLD shared
    sessions; the arms on each ticker's own tape — one ASX calendar, a handful of
    sessions apart. A **full-tape appendix** (CBA 1991 -> 2026, 35.2 yrs; CSL
    1994 -> 2026, 32.5 yrs) is declared HERE, before results, as the tail-count
    robustness cut — no VAS/PMGOLD benchmark exists pre-2009/2011, so the appendix
    is judged against the ticker's own RAW buy-and-hold only.
11. No parameter was chosen after seeing P&L. Every number in sections 1–2 was
    fixed before the first run.

---

## 3. RESULTS

All rows start at 10,000 AUD on the same window. KingCoin replay check first, since the
whole verdict hangs on it: **CAGR 7.15%, maxDD −25.6%** on 4,034 VAS n PMGOLD shared
sessions 2011-01-05 → 2026-12-09 — **reproduces the owner bar exactly**. VAS B&H
3.97%/yr, maxDD −35.8%. Both tickers' primary windows are 4,031 sessions
2011-01-05 → 2026-12-09 (15.93 yrs) — one ASX calendar, a handful of sessions from the
judge's tape.

Measured inputs the pricer was fed: trailing rv60 mean/median/last — **CBA 19.1% /
17.8% / 20.0%**, **CSL 22.5% / 19.9% / 27.1%**. The lib sweep's snapshots (CBA ~20%,
CSL ~27%) are the *current* vol; the walk-forward average ran lower on both.

Cycle counts (primary): CBA ARM A **188** condors / ARM B **95** (96 danger-window
months skipped — late-Jan, Feb, Mar and Jul, Aug, Sep entries; 1 thin month). CSL ARM A
**188** / ARM B **126** (64 danger-window months skipped — Feb, Mar, Aug, Sep entries;
Jan and Jul first-sessions expire *before* the wide windows and survive). No condor was
unbuildable in either primary window.

### 3a. THE STRUCTURAL FINDING — the lib sweep's "PAYS" claim REPRODUCES

| stat (primary, ARM A x1.15, gross credit per condor) | CBA | CSL | (BHP lane, for context) |
|---|---|---|---|
| mean / median / max gross credit | **$111 / $109 / $179** | **$142 / $162 / $200** | $72 / $67 / $133 |
| lib sweep's spot-snapshot claim | ~$112 | ~$161 | ~$67–72 |
| condors below the ~$80.4 round trip | **27/188 (14%)** | **20/188 (11%)** | 124/188 (66%) |
| cycles that actually WON | 18/188 (9.6%) | 44/188 (23.4%) | 3/188 (1.6%) |
| mean net P&L per cycle | −$76 | −$65 | −$76 |

The sweep's headline is **true**: CBA's measured mean credit $111 vs its claimed $112,
CSL's median $162 vs its claimed $161 — the clean pair really does clear the $80
plumbing that killed BHP, cycle after cycle, at 1 lot. The $80 round trip is no longer
the dominant fact. And yet — section 3b.

### 3b. VERDICT TABLES — GROSS reading (2x the market credit written), primary window

| CBA strategy | final AUD | CAGR | maxDD | win rate | cycles | peak margin | tails |
|---|---|---|---|---|---|---|---|
| KingCoin B&H (50/50 never rebalanced) | 30,022 | **7.15%** | −25.6% | — | — | — | — |
| VAS B&H | 18,594 | 3.97% | −35.8% | — | — | — | — |
| CBA RAW B&H (no dividends credited) | 34,812 | **8.15%** | −43.4% | — | — | — | — |
| ARM A x1.00 | −6,682 | RUINED | −167.6% | 8.0% | 188 | $510 | 70 |
| ARM A x1.15 | −4,244 | **RUINED** | −143.1% | 9.6% | 188 | $496 | 55 |
| ARM A x1.30 | −1,948 | RUINED | −120.3% | 13.8% | 188 | $483 | 36 |
| ARM B x1.00 | 1,807 | −10.19%/yr | −82.7% | 9.5% | 95 | $510 | 36 |
| ARM B x1.15 | 2,835 | **−7.61%/yr** | −72.3% | 9.5% | 95 | $496 | 28 |
| ARM B x1.30 | 4,152 | −5.37%/yr | −59.3% | 12.6% | 95 | $483 | 18 |

| CSL strategy | final AUD | CAGR | maxDD | win rate | cycles | peak margin | tails |
|---|---|---|---|---|---|---|---|
| KingCoin B&H (50/50 never rebalanced) | 30,022 | **7.15%** | −25.6% | — | — | — | — |
| VAS B&H | 18,594 | 3.97% | −35.8% | — | — | — | — |
| CSL RAW B&H (no dividends credited) | 54,685 | **11.26%** | −73.0% | — | — | — | — |
| ARM A x1.00 | −4,928 | RUINED | −151.1% | 21.8% | 188 | $500 | 53 |
| ARM A x1.15 | −2,303 | **RUINED** | −125.1% | 23.4% | 188 | $496 | 33 |
| ARM A x1.30 | −274 | RUINED* | −105.0% | 27.7% | 188 | $488 | 26 |
| ARM B x1.00 | 468 | −17.49%/yr | −97.0% | 23.0% | 126 | $500 | 34 |
| ARM B x1.15 | 2,427 | **−8.51%/yr** | −77.7% | 24.6% | 126 | $496 | 20 |
| ARM B x1.30 | 3,936 | −5.69%/yr | −62.8% | 30.2% | 126 | $484 | 14 |

*CSL ARM A x1.30 finished at +$43 only after its marked equity went BELOW ZERO
intra-window (maxDD −105.0%) — a real broker halts the account at zero; it is
effectively ruined. The frozen ruin rule (final equity <= 0) labels it RUINED under the
net reading (−29.01%/yr, maxDD −101.9%) and shows the same artifact.

RUINED = the pool's marked equity went below zero; a real broker halts first, so CAGR
past bankruptcy is meaningless. maxDD beyond −100% is the same artifact.
**Every table's footer: European pricing — American early assignment on ITM legs
UNMODELED; the short CALLS face assignment into every ex-div (CBA Feb/Aug, CSL Mar AND
Sep — hurts the seller around each drop). Costs $80 round trip + 0.5% cross both ways.
RAW tape: no dividends credited anywhere.**

### 3c. NET reading (2x the credit banked after entry costs, x1.15 primary)

The BHP lane's degeneracy did NOT reappear — with credits above the round trip the net
threshold is a live number (tail counts 51/26 CBA, 32/22 CSL vs the gross logs' 55/28
and 33/20 — the readings differ only at the margin):

| ticker | ARM A x1.15 | ARM B x1.15 |
|---|---|---|
| CBA | −3,529, RUINED, maxDD −136.0%, win 9.6% | 3,052, −7.18%/yr, maxDD −70.2% |
| CSL | −2,825, RUINED, maxDD −130.3%, win 22.9% | 2,189, −9.10%/yr, maxDD −80.0% |

Both readings, both tickers, both arms: **FAIL**.

### 3d. THE CALENDAR FILTER'S MEASURED VALUE (the headline, gross x1.15)

| ticker | ARM A (always) | ARM B (quiet-window) | what the filter avoided |
|---|---|---|---|
| CBA | RUINED (−4,244), maxDD −143.1% | **−7.61%/yr, maxDD −72.3%** | danger-window cycles lost **−7,079** inside ARM A (win rate 10%) |
| CSL | RUINED (−2,303), maxDD −125.1% | **−8.51%/yr, maxDD −77.7%** | danger-window cycles lost **−4,730** inside ARM A (win rate 21%) |

The pattern repeats exactly as at BHP: the REAL clocks are a real filter — skipping the
results+ex-div windows is the difference between bankruptcy and survival on both
tickers, worth roughly +6–11 points a year of avoided bleed at x1.15 (and +23.2
points/yr at CSL x1.30, the one markup where ARM A still had a CAGR to differ from).
But it is again **"lose less", not "win"**: ARM B still loses to KingCoin by ~15–16
points a year and to VAS by ~4–12. And CSL's quiet arm holds MORE of the tape (126
cycles, 67% of ARM A) because its wide windows are the only thing it skips — the
mechanism is trading fewer losing tickets, not better ones.

### 3e. TAIL LOGS — every loss > 2x the market credit written (gross criterion, x1.15, primary window, both arms)

Sweep: CBA x1.00 → 70+36 tails −12,139; x1.30 → 36+18 tails −6,421. CSL x1.00 → 53+34
tails −9,981; x1.30 → 26+14 tails −5,080.

#### CBA x1.15 gross, primary window, both arms (83 tails)

| arm | entry | exit | exit reason | spot | move | credit $ | loss $ |
|---|---|---|---|---|---|---|---|
| A | 2026-02-02 | 2026-02-12 | stop 2x | 151 -> 179 | +18.0% | 168 | 302 |
| A | 2025-11-03 | 2025-11-18 | stop 2x | 176 -> 153 | −12.7% | 175 | 288 |
| B | 2025-11-03 | 2025-11-18 | stop 2x | 176 -> 153 | −12.7% | 175 | 288 |
| A | 2024-11-01 | 2024-11-22 | stop 2x | 142 -> 159 | +11.9% | 154 | 270 |
| B | 2024-11-01 | 2024-11-22 | stop 2x | 142 -> 159 | +11.9% | 154 | 270 |
| B | 2022-06-01 | 2022-06-08 | stop 2x | 107 -> 97 | −8.7% | 127 | 270 |
| A | 2022-06-01 | 2022-06-08 | stop 2x | 107 -> 97 | −8.7% | 127 | 270 |
| A | 2026-08-03 | 2026-08-26 | stop 2x | 178 -> 155 | −12.6% | 166 | 266 |
| A | 2024-08-01 | 2024-08-05 | stop 2x | 136 -> 125 | −8.4% | 121 | 266 |
| A | 2019-08-01 | 2019-08-15 | stop 2x | 82 -> 74 | −9.3% | 114 | 264 |
| B | 2021-05-03 | 2021-05-17 | stop 2x | 90 -> 98 | +9.0% | 122 | 229 |
| A | 2021-05-03 | 2021-05-17 | stop 2x | 90 -> 98 | +9.0% | 122 | 229 |
| A | 2020-11-02 | 2020-11-18 | stop 2x | 69 -> 78 | +12.6% | 109 | 227 |
| B | 2020-11-02 | 2020-11-18 | stop 2x | 69 -> 78 | +12.6% | 109 | 227 |
| A | 2023-01-03 | 2023-01-27 | stop 2x | 101 -> 110 | +8.7% | 106 | 227 |
| A | 2026-10-01 | 2026-10-23 | stop 2x | 150 -> 164 | +9.5% | 139 | 227 |
| B | 2026-10-01 | 2026-10-23 | stop 2x | 150 -> 164 | +9.5% | 139 | 227 |
| A | 2012-05-01 | 2012-05-18 | stop 2x | 53 -> 49 | −6.5% | 48 | 225 |
| B | 2012-05-01 | 2012-05-18 | stop 2x | 53 -> 49 | −6.5% | 48 | 225 |
| A | 2022-03-01 | 2022-03-18 | stop 2x | 95 -> 106 | +12.1% | 142 | 225 |
| A | 2020-02-03 | 2020-02-14 | stop 2x | 85 -> 91 | +7.6% | 103 | 221 |
| A | 2017-08-01 | 2017-08-24 | stop 2x | 85 -> 78 | −8.3% | 110 | 214 |
| A | 2022-10-03 | 2022-10-19 | stop 2x | 91 -> 100 | +10.9% | 123 | 213 |
| B | 2022-10-03 | 2022-10-19 | stop 2x | 91 -> 100 | +10.9% | 123 | 213 |
| B | 2017-05-01 | 2017-05-09 | stop 2x | 87 -> 82 | −6.2% | 94 | 213 |
| A | 2017-05-01 | 2017-05-09 | stop 2x | 87 -> 82 | −6.2% | 94 | 213 |
| A | 2020-03-02 | 2020-03-06 | stop 2x | 80 -> 74 | −8.1% | 106 | 212 |
| A | 2021-11-01 | 2021-11-25 | time 21dte | 106 -> 96 | −9.9% | 144 | 210 |
| B | 2021-11-01 | 2021-11-25 | time 21dte | 106 -> 96 | −9.9% | 144 | 210 |
| A | 2016-01-04 | 2016-01-20 | stop 2x | 84 -> 78 | −8.1% | 118 | 208 |
| A | 2015-08-03 | 2015-08-07 | stop 2x | 87 -> 81 | −6.9% | 116 | 207 |
| A | 2014-09-01 | 2014-09-22 | stop 2x | 81 -> 76 | −6.0% | 74 | 207 |
| A | 2023-02-01 | 2023-02-15 | stop 2x | 110 -> 103 | −6.5% | 109 | 204 |
| A | 2016-02-01 | 2016-02-25 | time 21dte | 78 -> 71 | −9.2% | 115 | 196 |
| B | 2015-05-01 | 2015-05-06 | stop 2x | 88 -> 83 | −6.7% | 109 | 196 |
| A | 2015-05-01 | 2015-05-06 | stop 2x | 88 -> 83 | −6.7% | 109 | 196 |
| A | 2011-10-04 | 2011-10-27 | stop 2x | 43 -> 50 | +14.9% | 100 | 195 |
| B | 2011-10-04 | 2011-10-27 | stop 2x | 43 -> 50 | +14.9% | 100 | 195 |
| A | 2023-08-01 | 2023-08-21 | stop 2x | 106 -> 98 | −7.0% | 96 | 194 |
| A | 2011-08-02 | 2011-08-08 | stop 2x | 49 -> 45 | −7.7% | 84 | 192 |
| A | 2016-11-01 | 2016-11-23 | stop 2x | 73 -> 78 | +7.8% | 98 | 188 |
| B | 2016-11-01 | 2016-11-23 | stop 2x | 73 -> 78 | +7.8% | 98 | 188 |
| B | 2014-12-01 | 2014-12-29 | stop 2x | 79 -> 86 | +7.8% | 98 | 187 |
| A | 2014-12-01 | 2014-12-29 | stop 2x | 79 -> 86 | +7.8% | 98 | 187 |
| A | 2023-11-01 | 2023-11-21 | stop 2x | 97 -> 104 | +7.1% | 95 | 185 |
| B | 2023-11-01 | 2023-11-21 | stop 2x | 97 -> 104 | +7.1% | 95 | 185 |
| B | 2018-10-01 | 2018-10-15 | stop 2x | 70 -> 66 | −6.8% | 86 | 181 |
| A | 2018-10-01 | 2018-10-15 | stop 2x | 70 -> 66 | −6.8% | 86 | 181 |
| A | 2011-09-01 | 2011-09-14 | stop 2x | 48 -> 44 | −8.5% | 87 | 180 |
| B | 2023-12-01 | 2023-12-19 | stop 2x | 104 -> 111 | +6.2% | 85 | 176 |
| A | 2023-12-01 | 2023-12-19 | stop 2x | 104 -> 111 | +6.2% | 85 | 176 |
| B | 2018-06-01 | 2018-06-22 | stop 2x | 69 -> 74 | +7.5% | 85 | 171 |
| A | 2018-06-01 | 2018-06-22 | stop 2x | 69 -> 74 | +7.5% | 85 | 171 |
| A | 2018-02-01 | 2018-02-07 | stop 2x | 80 -> 77 | −4.0% | 81 | 170 |
| A | 2013-10-01 | 2013-10-25 | time 21dte | 71 -> 76 | +6.9% | 89 | 159 |
| B | 2013-10-01 | 2013-10-25 | time 21dte | 71 -> 76 | +6.9% | 89 | 159 |
| B | 2011-05-02 | 2011-05-25 | stop 2x | 53 -> 50 | −7.0% | 68 | 157 |
| A | 2011-05-02 | 2011-05-25 | stop 2x | 53 -> 50 | −7.0% | 68 | 157 |
| A | 2018-03-01 | 2018-03-26 | time 21dte | 76 -> 72 | −5.3% | 81 | 154 |
| A | 2013-05-01 | 2013-05-27 | time 21dte | 73 -> 68 | −6.5% | 101 | 154 |
| B | 2013-05-01 | 2013-05-27 | time 21dte | 73 -> 68 | −6.5% | 101 | 154 |
| B | 2014-10-01 | 2014-10-27 | time 21dte | 76 -> 80 | +5.0% | 81 | 150 |
| A | 2014-10-01 | 2014-10-27 | time 21dte | 76 -> 80 | +5.0% | 81 | 150 |
| A | 2011-07-01 | 2011-07-14 | stop 2x | 52 -> 49 | −5.6% | 53 | 134 |
| A | 2014-01-02 | 2014-01-28 | time 21dte | 77 -> 74 | −4.8% | 81 | 106 |
| A | 2014-08-01 | 2014-08-25 | time 21dte | 82 -> 80 | −2.8% | 72 | 94 |
| A | 2012-08-01 | 2012-08-27 | time 21dte | 57 -> 54 | −4.6% | 62 | 84 |
| B | 2012-06-01 | 2012-06-25 | time 21dte | 49 -> 51 | +3.7% | 56 | 82 |
| A | 2012-06-01 | 2012-06-25 | time 21dte | 49 -> 51 | +3.7% | 56 | 82 |
| A | 2013-01-02 | 2013-01-29 | time 21dte | 62 -> 64 | +3.2% | 56 | 78 |
| B | 2012-04-02 | 2012-04-26 | time 21dte | 50 -> 51 | +3.4% | 44 | 74 |
| A | 2012-04-02 | 2012-04-26 | time 21dte | 50 -> 51 | +3.4% | 44 | 74 |
| A | 2014-07-01 | 2014-07-25 | time 21dte | 80 -> 82 | +2.9% | 70 | 64 |
| B | 2012-12-03 | 2012-12-27 | time 21dte | 60 -> 62 | +2.2% | 48 | 60 |
| A | 2012-12-03 | 2012-12-27 | time 21dte | 60 -> 62 | +2.2% | 48 | 60 |
| A | 2013-02-01 | 2013-02-25 | time 21dte | 65 -> 65 | +1.1% | 64 | 58 |
| B | 2012-11-01 | 2012-11-26 | time 21dte | 57 -> 59 | +3.3% | 48 | 51 |
| A | 2012-11-01 | 2012-11-26 | time 21dte | 57 -> 59 | +3.3% | 48 | 51 |
| A | 2012-09-03 | 2012-09-27 | time 21dte | 55 -> 56 | +1.5% | 55 | 44 |
| B | 2011-06-01 | 2011-06-27 | time 21dte | 50 -> 50 | +0.2% | 55 | 42 |
| A | 2011-06-01 | 2011-06-27 | time 21dte | 50 -> 50 | +0.2% | 55 | 42 |
| A | 2012-10-01 | 2012-10-25 | time 21dte | 56 -> 57 | +2.6% | 55 | 42 |
| B | 2012-10-01 | 2012-10-25 | time 21dte | 56 -> 57 | +2.6% | 55 | 42 |

Worst three (CBA, x1.15, both arms): **2026-02-02 → 02-12, +18.0% results rally through
the call wing, −$302 (ARM A only — ARM B's window skip kept it out)**; **2025-11-03 →
11-18, −12.7%, −$288 (both arms)**; **2024-11-01 → 11-22, +11.9%, −$270 (both arms)**.

#### CSL x1.15 gross, primary window, both arms (53 tails)

| arm | entry | exit | exit reason | spot | move | credit $ | loss $ |
|---|---|---|---|---|---|---|---|
| A | 2026-02-02 | 2026-02-12 | stop 2x | 177 -> 152 | −14.1% | 162 | 321 |
| A | 2018-10-01 | 2018-10-25 | stop 2x | 203 -> 175 | −14.1% | 183 | 307 |
| B | 2018-10-01 | 2018-10-25 | stop 2x | 203 -> 175 | −14.1% | 183 | 307 |
| A | 2025-08-01 | 2025-08-19 | stop 2x | 264 -> 226 | −14.6% | 176 | 306 |
| B | 2021-12-01 | 2021-12-16 | stop 2x | 309 -> 273 | −11.7% | 161 | 306 |
| A | 2021-12-01 | 2021-12-16 | stop 2x | 309 -> 273 | −11.7% | 161 | 306 |
| B | 2026-05-01 | 2026-05-11 | stop 2x | 125 -> 101 | −19.3% | 172 | 305 |
| A | 2026-05-01 | 2026-05-11 | stop 2x | 125 -> 101 | −19.3% | 172 | 305 |
| A | 2018-08-01 | 2018-08-24 | stop 2x | 198 -> 224 | +13.5% | 170 | 294 |
| A | 2020-01-02 | 2020-01-22 | stop 2x | 275 -> 308 | +12.2% | 169 | 282 |
| B | 2020-01-02 | 2020-01-22 | stop 2x | 275 -> 308 | +12.2% | 169 | 282 |
| B | 2017-06-01 | 2017-06-14 | stop 2x | 131 -> 142 | +8.2% | 121 | 271 |
| A | 2017-06-01 | 2017-06-14 | stop 2x | 131 -> 142 | +8.2% | 121 | 271 |
| A | 2025-02-03 | 2025-02-13 | stop 2x | 275 -> 254 | −7.8% | 171 | 263 |
| A | 2018-09-03 | 2018-09-18 | stop 2x | 229 -> 205 | −10.5% | 160 | 256 |
| A | 2023-06-01 | 2023-06-14 | stop 2x | 310 -> 287 | −7.4% | 162 | 253 |
| B | 2023-06-01 | 2023-06-14 | stop 2x | 310 -> 287 | −7.4% | 162 | 253 |
| A | 2016-08-01 | 2016-08-18 | stop 2x | 118 -> 108 | −8.4% | 144 | 248 |
| B | 2017-01-03 | 2017-01-20 | stop 2x | 101 -> 115 | +13.6% | 128 | 243 |
| A | 2017-01-03 | 2017-01-20 | stop 2x | 101 -> 115 | +13.6% | 128 | 243 |
| A | 2016-06-01 | 2016-06-24 | stop 2x | 117 -> 107 | −8.5% | 120 | 234 |
| B | 2016-06-01 | 2016-06-24 | stop 2x | 117 -> 107 | −8.5% | 120 | 234 |
| B | 2015-06-01 | 2015-06-18 | stop 2x | 93 -> 86 | −7.9% | 112 | 234 |
| A | 2015-06-01 | 2015-06-18 | stop 2x | 93 -> 86 | −7.9% | 112 | 234 |
| A | 2014-08-01 | 2014-08-14 | stop 2x | 65 -> 70 | +7.8% | 67 | 226 |
| B | 2018-01-02 | 2018-01-29 | stop 2x | 141 -> 150 | +6.6% | 119 | 215 |
| A | 2018-01-02 | 2018-01-29 | stop 2x | 141 -> 150 | +6.6% | 119 | 215 |
| A | 2015-08-03 | 2015-08-21 | stop 2x | 99 -> 90 | −8.8% | 128 | 213 |
| A | 2018-02-01 | 2018-02-19 | stop 2x | 146 -> 156 | +6.7% | 115 | 196 |
| B | 2014-12-01 | 2014-12-08 | stop 2x | 83 -> 88 | +6.3% | 86 | 184 |
| A | 2014-12-01 | 2014-12-08 | stop 2x | 83 -> 88 | +6.3% | 86 | 184 |
| A | 2014-02-03 | 2014-02-13 | stop 2x | 70 -> 66 | −5.0% | 93 | 182 |
| B | 2016-07-01 | 2016-07-25 | time 21dte | 112 -> 121 | +8.1% | 109 | 176 |
| A | 2016-07-01 | 2016-07-25 | time 21dte | 112 -> 121 | +8.1% | 109 | 176 |
| A | 2011-06-01 | 2011-06-24 | stop 2x | 34 -> 32 | −7.5% | 63 | 169 |
| B | 2011-06-01 | 2011-06-24 | stop 2x | 34 -> 32 | −7.5% | 63 | 169 |
| B | 2014-06-02 | 2014-06-16 | stop 2x | 71 -> 68 | −4.7% | 71 | 167 |
| A | 2014-06-02 | 2014-06-16 | stop 2x | 71 -> 68 | −4.7% | 71 | 167 |
| A | 2011-08-02 | 2011-08-05 | stop 2x | 30 -> 28 | −6.1% | 59 | 143 |
| A | 2013-05-01 | 2013-05-27 | time 21dte | 63 -> 59 | −5.6% | 92 | 106 |
| B | 2013-05-01 | 2013-05-27 | time 21dte | 63 -> 59 | −5.6% | 92 | 106 |
| B | 2012-04-02 | 2012-04-26 | time 21dte | 36 -> 38 | +7.0% | 78 | 96 |
| A | 2012-04-02 | 2012-04-26 | time 21dte | 36 -> 38 | +7.0% | 78 | 96 |
| A | 2012-02-01 | 2012-02-27 | time 21dte | 31 -> 32 | +3.5% | 58 | 67 |
| A | 2011-04-01 | 2011-04-27 | time 21dte | 36 -> 35 | −2.7% | 65 | 59 |
| B | 2011-04-01 | 2011-04-27 | time 21dte | 36 -> 35 | −2.7% | 65 | 59 |
| A | 2012-03-01 | 2012-03-26 | time 21dte | 33 -> 34 | +4.9% | 57 | 59 |
| A | 2012-01-03 | 2012-01-27 | time 21dte | 32 -> 31 | −3.7% | 44 | 57 |
| B | 2012-01-03 | 2012-01-27 | time 21dte | 32 -> 31 | −3.7% | 44 | 57 |
| A | 2011-05-02 | 2011-05-26 | time 21dte | 35 -> 34 | −3.2% | 58 | 54 |
| B | 2011-05-02 | 2011-05-26 | time 21dte | 35 -> 34 | −3.2% | 58 | 54 |
| A | 2011-07-01 | 2011-07-25 | time 21dte | 33 -> 33 | −0.3% | 57 | 45 |
| B | 2011-07-01 | 2011-07-25 | time 21dte | 33 -> 33 | −0.3% | 57 | 45 |

Worst three (CSL, x1.15, both arms): **2026-02-02 → 02-12, −14.1% through the put wing,
−$321 (ARM A)**; **2018-10-01 → 10-25, −14.1%, −$307 (both arms)**; **2025-08-01 →
08-19, −14.6% into the Sep ex-div, −$306**.

#### The mandatory crash-history evidence

**CSL 2020 — it fell hard, then doubled.** The criterion-literal log above catches the
*pre-crash* leg: the 2020-01-02 condor died at +12.2% (rally through the call wing,
−$282). The crash itself sits one dollar outside the 2x bar at x1.15: the 2020-03-02
entry (ARM A only — ARM B's window skip kept it out) stopped at spot 306 → 271
(**−11.3%**) for **−$267** vs a −$275 tail bar, and the 2020-02-03 condor escaped at
−$19 (its Feb 27 exit preceded the March collapse). The recovery then PAID the quiet
months: Apr/May/Jun/Jul 2020 entries won +$16/+$7/+$106/+$13 as CSL doubled. The
crash-to-recovery whipsaw is exactly the two-sided risk the log shows everywhere else.

**CBA GFC-era (full-tape appendix, x1.15 gross, ARM A)** — the 1991 tape reaches 2008,
and the crash appears: 2007-04-02 +6.1% −$146; 2008-01-02 −6.5% −$175; 2008-02-01
**−13.9% −$221**; 2008-07-01 **+18.3% rally −$219**; 2008-11-03 **−21.1% −$248**; plus
seven 2007-09 small time-exit losses. Even the house's strongest bank tape ruined both
appendix arms; GFC's −$1,009 of tested-wing losses on ~$50 credits is the mechanism at
small scale.

#### The tails are two-sided — and on CBA the CALL wing is the bigger killer

| ticker | tails (x1.15, primary) | rallied through the CALL wing | fell through the PUT wing |
|---|---|---|---|
| CBA | 83 | **46 (55%)** | 37 (45%) |
| CSL | 53 | 19 (36%) | **34 (64%)** |

CBA RAW went $49.62 → $172.74 over the window: the short calls were run over by the
trend repeatedly (the single worst tail, +18.0%, is a call-wing death, and ARM A
re-entered into it every month). The ex-div calendar is not the only way this dies.

### 3f. APPENDIX — the full tapes (declared in the protocol before results)

CBA 1991-09-30 → 2026-12-09, 9,010 sessions, 35.19 yrs; judge = CBA RAW B&H
**9.63%/yr, maxDD −61.0% (x25.5)**. CSL 1994-05-31 → 2026-12-09, 8,313 sessions, 32.53
yrs; judge = CSL RAW B&H **18.36%/yr, maxDD −77.7% (x240.7)**. No VAS/PMGOLD benchmark
pre-2009/2011. Gross reading, x1.15:

| arm | final AUD | maxDD | win rate | cycles traded | below round trip | tails |
|---|---|---|---|---|---|---|
| CBA A always | −20,606 | RUINED, −306.7% | 5.7% | 418 of 419 built | 218/418 | 239 |
| CBA B quiet | −4,419 | RUINED, −144.9% | 6.7% | 208 | 107/208 | 115 |
| CSL A always | −11,188 | RUINED, −214.0% | 15.1% | 311 of 387 built | 117/311 | 125 |
| CSL B quiet | −3,474 | RUINED, −136.7% | 15.9% | 208 | 77/208 | 80 |

On the long tapes even the quiet-window arms are ruined on both tickers — the filter
only ever delays bankruptcy. The long-tape structural fact flips: CSL's early tape
(1994-2001, spot under ~$5) makes 76 of ARM A's 387 built months unbuildable (a $5 wing
cannot be constructed — counted as skipped, not trades), and CBA's 1990s-2000s credits
($44-118 mean $76) put **218 of 418** condors below the $80 round trip again — the
clean pair's premium strength is a RECENT-ERA property, not a forever property.

---

## 4. VERDICT

**NO CONDOR. The clean pair's premium strength is real and it is not enough — the FAIL
is total, and this time it is NOT plumbing-led: it is tail-led.**

1. **vs KingCoin (7.15%/yr, maxDD −25.6%)**: both arms on both tickers lose under every
   reading, every markup, both windows. Best case anywhere: CSL quiet-window x1.30 at
   **−5.69%/yr** — 12.8 points a year below the coin, −62.8% drawdown. The always-arms
   are RUINED at every markup on both tickers (CBA −143.1% maxDD, CSL −125.1% at x1.15).
2. **vs VAS (3.97%/yr)**: same — and vs the tickers' own RAW buy-and-hold (CBA 8.15%,
   CSL 11.26%) the condor was short vol on two of the strongest compounders in the
   house while paying $80 a turn to do it.
3. **The lib sweep's claim reproduced, then died in the walk-forward**: CBA mean credit
   $111 (claim $112), CSL median $162 (claim $161) — only 11-14% of condors fail the
   round trip (BHP: 66%). Win rates are real: 9.6% (CBA) and 23.4% (CSL). But 188
   cycles x $80.4 = **$15,115 of toll per 16-year arm**, plus 83/53 tested-wing tails
   worth −$14,412/−$10,299, bury $13,273/$19,057 of collected premium. Paying the
   plumbing is not the same as making money after it.
4. **The measured calendars help, survivor-style** (again): CBA's windows removed
   −$7,079 of danger-window losses, CSL's −$4,730; both quiet arms stayed alive while
   both always-arms went bankrupt — worth +6 to +11 points/yr of avoided bleed — and
   both quiet arms still lost 7.6-8.5%/yr. The REAL clocks are the best filter in the
   house and it still cannot manufacture a positive expectancy.
5. **Why (the mechanism, one sentence)**: a $5 wing on a $100-300 stock pays ~$110-160
   of credit for risking ~$500 of width; the ~$30-60 net per quiet win cannot carry the
   5-20% of months that lose $180-330 through EITHER wing — and on CBA it is the CALL
   wing that dies most (46 of 83 tails are rallies), because you cannot sell vol against
   a 3.5x compounder and keep the premium.

**Standing default unchanged: NO OPTIONS.** The one-sentence honest answer the lane was
built to produce: *the clean pair's premium strength survived the plumbing test —
"CBA/CSL condors can pay their $80" is TRUE — and still lost the walk-forward on every
arm, every markup, both readings, both windows, so "PAYS" remains exactly what the lib
sweep measured: a plumbing claim, not a winning strategy.*

---

## 5. WHAT REAL QUOTES WOULD CHANGE (P1)

- **P1 IBKR/ASX paper chains** settle the three unverified inputs this study had
  to assume: the real strike grid at CBA/CSL price levels ($2.50 vs $1.00 bands),
  real per-leg bid/ask instead of the flat 0.5% cross, and — the big one — the
  VOL SKEW. A flat-sigma inline world pays the call wing and the put wing the
  same; real CBA/CSL skew would fatten one credit and fatten that wing's crash
  marks at the same time. Net effect on a structure this thin: unmeasured here.
- **American assignment modeling**: short ITM legs carry early-assignment risk
  that peaks before ex-div — for CSL TWICE a year. Modeling it would make both
  tickers' ARM A look worse relative to ARM B than this study shows.
- Real implied-vol marks for the stop rule instead of trailing-realized-x-markup
  (crash marks here use realized vol, which explodes exactly when the stop fires).
- Whether the clean pair's premium clears the plumbing at 1 lot with a live
  commission schedule is a live-quote question, not a backtest question.

**P1 STATEMENT: real ASX/IBKR quotes — live chains on CBA and CSL carrying the actual
skew, the real strike grids, per-leg bid/ask, and American assignment — are the only
thing that can settle what this study had to assume; they would re-price every entry,
mark and stop in section 3 and could move the verdict at the margin, but to OVERTURN it
they would have to turn two structures whose always-arms went bankrupt in-sample and
whose quiet-arms lost 7.6-8.5%/yr against a 7.15% coin into a positive expectancy —
that is not a pricing-input question, it is a structural one, and until P1 runs the
standing default holds: NO OPTIONS.**
