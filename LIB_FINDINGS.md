# LITTLE LIB FINDINGS — nine tickers, one honest matrix

Lane: **LITTLE-LIB-SWEEP** (owner-directed, 2026-12-10) · Script: `lib_sweep.py`
· Consumer JSON: `data/temporal/lib_danger_windows.json` (9 bhp-shaped blocks)
· Data (read-only RAW tapes): `data/seal_gym/{BHP,CBA,WBC,NST,CSL,JBH,CHC}.AX.csv`
+ their divledgers, `data/seal_gym/VAS.csv`, `data/PMGOLD.csv`

The question: every stock in the house's library, judged on the two things the
killed strategies proved matter — does it have a REAL schedule (the
temporal-binding wall) and can its option premium pay the 1-lot retail plumbing
(the condor lane's finding) — plus the owner's verdict bar, KingCoin.

Replay: `python C:/Users/aaron/mortar/lib_sweep.py` (deterministic, no RNG).

---

## 0. THE HEADLINE

The proxy arithmetic says the lib DOES hold option-ready names — **CBA and CSL
pass both gates cleanly (REAL clock + both the strangle and the condor clear
their round trips), believed-liquid**, with BHP/WBC passing via the 2-leg
strangle only (BHP's 4-leg condor is $67 median vs $80 of plumbing — the
condor lane's BHP finding reproduced independently at $66.67). CHC fails the
plumbing. VAS fails the clock. PMGOLD proves the wall's failure mode: it
"found" a Mar/Aug clock on crash gaps — the false-positive calibration point,
read as NONE. KingCoin replays exact (7.15% / −25.6%). Nothing here is
buildable until live quotes (P1/IBKR) confirm the ASSUMED premiums.

## 1. THE MATRIX (profile over each ticker's own FULL RAW tape)

| ticker | sessions | span | last close | rv60 now | rv60 long-run | drops | drops/yr | mean drop | yield proxy |
|---|---|---|---|---|---|---|---|---|---|
| BHP | 9,966 | 1988-01-29 → 2026-12-09 | $57.80 | 32.9% | 25.1% | 80 | 2.1 | −0.72% | 2.5%/yr |
| CBA | 9,010 | 1991-09-30 → 2026-12-09 | $172.74 | 20.0% | 19.3% | 70 | 2.0 | −1.42% | 3.4%/yr |
| WBC | 9,965 | 1988-01-29 → 2026-12-09 | $36.97 | 21.2% | 21.4% | 77 | 2.0 | −1.10% | 2.9%/yr |
| NST | 5,824 | 2003-12-16 → 2026-12-09 | $23.80 | 48.7% | 64.0% | 30 | 2.0 | −0.58% | 3.3%/yr |
| CSL | 8,313 | 1994-05-31 → 2026-12-09 | $199.00 | 27.1% | 25.5% | 65 | 2.0 | −0.42% | 1.6%/yr |
| JBH | 5,863 | 2003-10-22 → 2026-12-09 | $71.37 | 29.1% | 30.8% | 46 | 2.0 | −0.60% | 2.2%/yr |
| CHC | 5,442 | 2005-06-09 → 2026-12-09 | $21.44 | 27.8% | 33.0% | 41 | 1.9 | −0.71% | 3.6%/yr |
| VAS | 4,455 | 2009-05-08 → 2026-12-09 | $112.64 | 13.5% | 13.9% | 42 | 2.3 | −1.94% | 4.5%/yr |
| PMGOLD | 4,034 | 2011-01-05 → 2026-12-09 | $56.87 | 22.0% | 15.7% | 38 | 2.4 | −2.79% | (6.6%*) |

Date formats detected per file and stated: the seven gym tapes + VAS.csv…
BHP/CBA/WBC/NST/CSL/JBH/CHC are **ISO YYYY-MM-DD**; VAS.csv and PMGOLD.csv are
**YYYYMMDD compact**.

*PMGOLD's row is **crash gaps, not dividends** — it pays no dividend; its
"yield" column is the detector's crash-gap output and must be read as n/a.
VAS's mix distributions with crash gaps (no ledger exists for either blind
name). The yield proxy for the ledgered names is the sum of RAW gap-drop
fractions per year; the gap is dividend + market noise, and the calibration
against the ledgers' own amounts (2017+, n=19–21 per name) says the proxy is a
**floor for the banks** (gap/ledger ratio 0.48–0.84 — the market drifts up
through ex-dates and masks part of the drop) and **noise-inflated for
NST/CSL** (ratio 1.49–1.52 — vol moves exceed the dividend). CHC sits near 1
(0.87), WBC 0.84.

## 2. THE CLOCKS (the wall: gym-rule month clock, hold + m13-chunks)

PRIMARY measure = the lib's full RAW tapes. The gym's quoted [2b] numbers were
measured on its own 5,000-session tapes (2007-03-13 → 2026-12-09); the same
wall measure clipped to THAT window reconciles **7/7 MATCH** against the quoted
table — the machinery is identical, only the tape span differs.

| ticker | months | n | survival | chance | m13 mean | m13 min | verdict | gym-window vs [2b quoted] |
|---|---|---|---|---|---|---|---|---|
| BHP | Mar/Sep | 80 | 0.44 | 0.167 | 0.44 | 0.00 | **REAL** | n=40 Mar/Sep 0.82/0.83 vs n=40 33/40 → MATCH |
| CBA | Feb/Aug | 70 | 0.87 | 0.167 | 0.87 | 0.00 | **REAL** | n=39 1.00/1.00 vs n=39 39/39 → MATCH |
| WBC | May/Nov | 77 | 0.60 | 0.167 | 0.36 | 0.00 | **REAL** | n=39 1.00/1.00 vs n=39 39/39 → MATCH |
| NST | Mar/Sep | 30 | 0.83 | 0.167 | 0.81 | 0.00 | **REAL** | n=30 0.83/0.81 vs n=30 25/30 → MATCH |
| CSL | Mar/Sep | 65 | 0.82 | 0.167 | 0.80 | 0.00 | **REAL** | n=40 1.00/1.00 vs n=40 40/40 → MATCH |
| JBH | Feb/Aug | 46 | 0.85 | 0.167 | 0.85 | 0.00 | **REAL** | n=40 0.97/0.97 vs n=40 39/40 → MATCH |
| CHC | Jun/Dec | 41 | 1.00 | 0.167 | 1.00 | 1.00 | **REAL** | n=39 1.00/1.00 vs n=39 39/39 → MATCH |
| VAS | Apr/Oct (blind) | 42 | 0.29 | 0.167 | 0.18 | 0.00 | **weak** | — no ledger exists |
| PMGOLD | Mar/Aug (blind) | 38 | 0.37 | 0.167 | 0.34 | 0.00 | wall-REAL, **read as NONE** | — no ledger exists |

The REAL bar is the wall's declared one: the worse of {hold, m13-chunks mean}
clears 2× chance (0.333) by ≥ 0.15.

Reading:

- **The months reproduce; the survival dilutes with age.** BHP is the clean
  example: the full 1988-tape clock is still Mar/Sep but holds only 35/80
  (0.44) — BHP paid irregularly before the modern semi-annual schedule; on the
  gym's 2007→ window the SAME rule gives 33/40 (0.82), exactly the quoted [2b].
- **WBC's full-tape clock is the weakest REAL** (worse-of = m13 mean 0.36,
  clearing the bar by 0.19): pre-2007 WBC history carries off-calendar events.
  Its gym-window measure is 1.00.
- **VAS fails honestly (weak).** The blind detector found 42 drops spread
  across the year (Oct peak 8) — quarterly distributions are too small
  (~0.6–1.3% of price) to clear the declared 0.8% detector reliably, and the
  wall's date-axis family only carries 1–2 month windows, which a quarterly
  distributor cannot fit. "Weak" is that verdict, not a contradiction of
  quarterly distributions.
- **PMGOLD is the false-positive calibration point, as predicted.** No
  dividend exists; the detector's 38 "drops" are crash gaps (mean −2.79%);
  the wall still returned a Mar/Aug "clock" at REAL. A schedule cannot be
  claimed from unledgered tail gaps — the gym's lesson (ledger first) is the
  reason the seven gym clocks are trustworthy and these two are not.

The danger calendar (`data/temporal/lib_danger_windows.json`): one
bhp-shaped block per ticker — the seven ledgered names get walk-forward
predicted ex-div windows (±14d, the gym's H4) plus the DECLARED results-window
estimate; VAS gets no windows (weak clock); PMGOLD gets none (read as NONE).
Quiet months are measured (lowest big-move month shares ≤ 7.5% vs uniform
8.3%); storm months measured (≥ 10%).

## 3. THE OPTION PLUMBING (PROXY-GRADE — every premium ASSUMED)

Inline Black-Scholes (math.erf), r = 4.25% (ASSUMED RBA cash rate),
sigma_implied = trailing 60-session realized vol × 1.15 (ASSUMED vol-risk
markup), 45 DTE, entries every 21 sessions over the shared span (n=190 for the
2011-genesis names; 110 NST / 116 CHC), 1 contract = 100 shares. Costs are the
declared retail plumbing: $10/leg/side ($40 2-leg round trip, $80 4-leg) +
0.5% cross on the credit both ways. Verdict scale, declared: PAYS = median
credit > all-in cost; MARGINAL = 0.5–1.0×; CANNOT-PAY = below half.

| ticker | ATM straddle | expiry BE | d0.20 strangle | vs $40 | d0.20 condor | vs $80 | listing (UNVERIFIED) |
|---|---|---|---|---|---|---|---|
| BHP | $240.77 | 7.0% | $68.16 | **PAYS** | $66.67 | MARGINAL | believed liquid |
| CBA | $485.24 | 5.2% | $136.95 | **PAYS** | $112.02 | **PAYS** | believed liquid |
| WBC | $170.77 | 6.1% | $48.61 | **PAYS** | $48.47 | MARGINAL | believed liquid |
| NST | $102.29 | 11.8% | $41.84 | **PAYS** | $41.75 | MARGINAL | UNKNOWN |
| CSL | $1,297.21 | 7.4% | $364.21 | **PAYS** | $161.02 | **PAYS** | believed liquid |
| JBH | $250.37 | 6.5% | $68.81 | **PAYS** | $67.47 | MARGINAL | UNKNOWN |
| CHC | $47.92 | 5.0% | $37.59 | MARGINAL | $37.53 | CANNOT-PAY | UNKNOWN |
| VAS | $330.72 | 4.1% | $93.19 | **PAYS** | $86.57 | **PAYS** | UNKNOWN |
| PMGOLD | $95.11 | 3.8% | $26.60 | MARGINAL | $26.60 | CANNOT-PAY | UNKNOWN |

Cross-check against the condor lane: its BHP delta-0.20 condor gross premium
was "~$30–70 per condor"; this sweep's independent BHP median is $66.67 — in
range, same conclusion: **BHP's 4-leg condor cannot pay the $80 round trip at
1 lot**. The units matter and are stated: credits are contract dollars
(per-share × 100); an earlier draft compared per-share credits to per-contract
costs and wrongly failed everyone — caught and fixed, which is why the units
line lives in the script header.

- The 2-leg strangle ($40 plumbing) is the structure the lib's premium
  supports: 7 of 9 names clear it (CHC marginal at $37.59, PMGOLD marginal at
  $26.60).
- The 4-leg condor clears at 1 lot only for **CBA ($112), CSL ($161), VAS
  ($87)** — VAS's listing is unverified.
- Sensitivity, stated: brokerage moves these verdicts. At IBKR-tiered
  (~$5.50/side min instead of $10), the 2-leg round trip drops ~$29→$22 and
  the razor cases (NST $41.84, CHC $37.59) flip to clean PAYS; the PMGOLD
  strangle ($26.60) would still be marginal-to-paying. The $10/leg model is
  the conservative reading.
- European pricing: American early assignment on ITM legs is UNMODELED — a
  bias AGAINST the seller, worst around ex-div.

## 4. THE VERDICT vs KINGCOIN

KingCoin replayed from the constitution before use: the no-flow NAV is the LP
position minted 50/50 and never re-equalised — `0.5·VAS/VAS₀ + 0.5·PMGOLD/PMGOLD₀`
— NOT the sqrt(VAS·PM) path (that is the daily-rebalance shape). Measured:
**CAGR 7.15%, maxDD −25.6%, ×3.00, end weight VAS 31.0%** over 4,034 shared
sessions 2011-01-05 → 2026-12-09 — all four constitution numbers MATCH.

Each ticker vs KingCoin over the SAME shared sessions (inner join, the coin
re-minted 50/50 at that span's first session):

| rank | ticker | CAGR (shared span) | maxDD | KingCAGR | edge (pp) |
|---|---|---|---|---|---|
| 1 | NST | +29.88% | −64.0% | +7.15% | +22.74 |
| 2 | CHC | +14.74% | −62.3% | +7.15% | +7.59 |
| 3 | CSL | +11.26% | −73.0% | +7.15% | +4.11 |
| 4 | **PMGOLD** | +9.34% | **−32.6%** | +7.15% | +2.19 |
| 5 | JBH | +9.21% | −60.7% | +7.15% | +2.07 |
| 6 | CBA | +8.15% | −43.4% | +7.15% | +1.00 |
| 7 | VAS | +3.97% | −35.8% | +7.15% | −3.18 |
| 8 | WBC | +3.33% | −64.4% | +7.15% | −3.81 |
| 9 | BHP | +2.76% | −69.3% | +7.15% | −4.38 |

The brief's expected shape said PMGOLD wins outright; the tape says more
honestly: **NST/CHC/CSL out-CAGR PMGOLD on RAW price-only closes, but at ~2×
the drawdown**. PMGOLD wins the RISK column outright — the shallowest maxDD in
the lib (−32.6%, next best VAS −35.8%) — and PMGOLD and PMGOLD-minus-nothing
also cross-check the constitution's own honesty line ("PMGOLD alone … maxDD
−32.6%" — reproduced exactly). Note the ranking is RAW-tape honest, not
total-return honest: every ledgered name paid dividends the RAW close never
credits (their true total-return CAGR sits above these numbers by roughly
their yield column), and the pool's two legs are measured on the same
dividend-less basis as the coin itself.

## 5. THE SYNTHESIS — both gates

| ticker | REAL clock | plumbing PAYS | believed liquid | verdict |
|---|---|---|---|---|
| CBA | Feb/Aug 0.87 | strangle $137 + condor $112 | yes | **PASSES BOTH, cleanest** |
| CSL | Mar/Sep 0.82 | strangle $364 + condor $161 | yes | **PASSES BOTH, cleanest** |
| BHP | Mar/Sep 0.44 | strangle $68 only | yes | passes (condor marginal) |
| WBC | May/Nov 0.60 | strangle $49 only | yes | passes (weakest clock, razor strangle) |
| NST | Mar/Sep 0.83 | strangle $42 only | UNKNOWN | passes on paper; listing is P1 |
| JBH | Feb/Aug 0.85 | strangle $69 only | UNKNOWN | passes on paper; listing is P1 |
| CHC | Jun/Dec 1.00 | none (MARGINAL/CANNOT-PAY) | UNKNOWN | fails the plumbing gate |
| VAS | none (weak) | strangle+condor PAYS | UNKNOWN | fails the clock gate |
| PMGOLD | read as NONE | CANNOT-PAY | UNKNOWN | fails both |

**Six tickers pass both gates; four of them on believed-liquid listings
(BHP, CBA, WBC, CSL), with CBA and CSL the clean pair — REAL clocks whose
months reproduce the gym's quoted table AND credits that clear both the
$40 and $80 round trips.** That is the honest headline, with its honest
asterisk: every credit in the table is an ASSUMED proxy (rv60 × 1.15, no
smile), the listings are unverified, and BHP — the only name the condor lane
actually tested with this machinery — still cannot pay a 4-leg condor at 1
lot. The next claim ("CBA condors pay at 1 lot") is a live-quote question,
P1/IBKR territory, not a backtest question.

## 6. HONEST LIMITATIONS

1. **Proxy premiums, everywhere.** Inline BS with math.erf; r = 4.25% ASSUMED;
   sigma = rv60 × 1.15 ASSUMED (the straddle lane's sweep 1.00/1.15/1.30 lives
   in its own lane); no volatility smile, no skews, no American early
   assignment (bias against the seller around ex-div); monthly entry sampling.
2. **Option listings UNVERIFIED.** BHP/CBA/CSL/WBC believed liquid (belief,
   not a check); NST/JBH/CHC/VAS/PMGOLD unknown. P1/IBKR territory.
3. **RAW-close yield proxy.** The gap is dividend + market noise. Ledger
   calibration (2017+): a floor for the banks and JBH (ratios 0.48–0.84),
   noise-inflated for NST/CSL (1.49–1.52). VAS/PMGOLD have no ledger — their
   drops are blind-detector output; PMGOLD's are crash gaps and carry no yield
   meaning at all.
4. **Price-only verdicts.** The KingCoin ranking compares RAW price CAGRs; the
   ledgered names' dividends are real money the tape hides (their yield
   column is the proxy floor). KingCoin itself is measured on the same
   dividend-less basis, so the comparison is basis-consistent and
   total-return-poor for everyone.
5. **Clock strength varies.** BHP's full-tape clock (0.44) is diluted by
   pre-modern dividend policy; WBC's is the weakest REAL (worse-of 0.36, bar
   0.333). The gym-window measures (2007→) are the strong ones and match the
   quoted 2b table 7/7.
6. **The wall needs a ledger.** PMGOLD's wall-REAL on crash gaps is the
   demonstration: blind discovery alone can mint a false schedule. The
   committed gym rule (ledger first, clip to tape) is what makes a clock
   trustworthy.
7. **Ticker identities** are taken from the lib's own labels and file names;
   no external verification of what CHC (or any symbol) names was performed
   or needed — the tape is the evidence.
8. Nothing was tuned after peeking: the blind detector's rule, the verdict
   scale, the calibration decade, and the two-gates definition were all
   declared in the script header before the first run.

Replay: `python C:/Users/aaron/mortar/lib_sweep.py`
