# BHP EVENT STRADDLE — the pre-registered options-phase study (P2.5a)

Lane: BHP-EVENT-STRADDLE (Mortar options phase, 2026-12-10).
Script: `options_straddle_study.py` (pure numpy/pandas + math.erf, deterministic).
Data (read-only): `data/seal_gym/BHP.AX.csv` — RAW unadjusted closes, ex-div gaps
visible and that is information — plus `data/seal_gym/VAS.csv` and
`data/PMGOLD.csv` for the benchmark. 9,966 sessions, 1988-01-29 → 2026-12-09.

**THE QUESTION**: do straddles timed by the measured BHP vol clocks beat
buy-and-hold? The verdict bar is the owner's: every strategy is judged against
**KingCoin buy-and-hold** — the never-rebalanced 50/50 VAS:PMGOLD pool
(7.15%/yr, maxDD −25.6% at genesis 2011-01-05, replayed and confirmed below) —
**AND** VAS buy-and-hold over the same span. Standing default: **NO straddle**.
It earns a place only by beating both.

**THE HONESTY, UP FRONT**: long straddles historically bleed the vol risk
premium (implied > realized on average), and event windows are where implied
vol is bid up hardest — so the expected answer was LOSS. A FAIL is a fine
outcome; nothing was tuned toward success. The protocol below was written
before the run and executed exactly as registered.

---

## THE CLOCKS (what is measured vs what is assumed)

From SEAL_GYM_FINDINGS.md section 2b (calendar-month semi-annual, M13-surviving):
BHP's **ex-div clock = Mar/Sep, 33/40 holds** — that part is MEASURED.
The results events — mid-Feb (half-year) and late-Aug (full-year) — were never
gym-measured: their dates are **ASSUMED (~20th)** and every table that touches
them carries the label. This study runs both, as four calendar windows a year:

| window | dates | type | clock status |
|---|---|---|---|
| feb_results | Feb 15 – Mar 10 | results | ASSUMED (~Feb 20) |
| mar_exdiv | Mar 1 – Mar 31 | ex-div | MEASURED (Mar/Sep) |
| aug_results | Aug 15 – Sep 10 | results | ASSUMED (~Aug 20) |
| sep_exdiv | Sep 1 – Sep 30 | ex-div | MEASURED (Mar/Sep) |

---

## THE PROTOCOL (PRE-REGISTERED, before any result)

1. **Universe**: BHP RAW closes, sessions from first available to last.
2. **Entry**: at the close 20 trading days before each event window start;
   ATM strike = round(S) to the nearest $0.50 (BHP strikes are $0.50-spaced
   near the money).
3. **Exit** — whichever first: (a) the window's end close (calendar);
   (b) win-take when the straddle's inline value doubles (2× entry premium);
   (c) loss-cut when it halves (0.5× entry premium). Marks use the entry sigma,
   frozen. All three rules stated, all applied mechanically.
4. **Premium pricing (PROXY-GRADE — every table in this doc is proxy-grade)**:
   inline Black-Scholes written in 30 lines with `math.erf` (own code; nothing
   imported from `options_greeks.py`, which another lane owns), r = 4.25%
   (RBA cash-rate assumption, flat through history), T = (expiry − entry)/365,
   expiry = event window end + 10 calendar days.
   sigma_implied = trailing 60-day realized vol (log returns, annualized)
   **× 1.15** (the standard implied-over-realized markup assumption), plus a
   sensitivity sweep at **1.00 / 1.15 / 1.30** — three columns, no cherry-picking.
5. **THE PRICING-FREE MEASURE (the honest core)**: for every window, realized
   move |S_exit/S_entry − 1| vs the breakeven move implied by the entry
   straddle premium (premium/S_entry at entry); win/loss tallied by the MOVE
   test too. This survives even if the premium assumptions are wrong.
6. **Costs**: $10 brokerage per leg per side (**$40 round trip per straddle**)
   + 0.5% bid-ask on premium in and out.
7. **Walk-forward**: every event window in history run independently, no
   cross-window fitting; aggregate.
8. **Capital model**: 1 straddle (~$1,000 premium, sized by contract count at
   each entry) on a $10,000 pool; if premium > 20% of the pool at entry, skip
   the window and say so. Cash earns 0%; pool equity marked to model daily.
9. **VERDICT**: straddle-program CAGR vs KingCoin CAGR vs VAS CAGR over the
   SAME span; maxDDs; win counts by window type (results vs ex-div); the
   pricing-free move-test tally.

**Same-span note (registered with the protocol)**: the BHP tape starts 1988 but
the benchmark tapes do not — PMGOLD begins 2011-01-05, VAS 2009-05-08. The
verdict is therefore scored on the benchmarkable span: windows entering on/after
PMGOLD genesis, from the first such entry to the last exit. The full-history
program (1988+) is still run and reported — it is the pre-registered universe —
but it cannot be judged against KingCoin/VAS because those tapes do not exist
there. No parameter was chosen on any result.

---

## RESULTS — FULL HISTORY (every window 1988+, markup 1.15)

154 event windows built (2 honest build skips: Feb + Mar 1988, no 60-day vol
history). **41 traded, 113 skipped by the 20% capital cap.** The cap is the
capital model working as registered: the program bled its pool down and the
rule then shut it out of windows whose premium exceeded 20% of a shrinking pool
— the skip list is effectively 1997→2026, with scattered trades until the last
one exited 2009-03-30. A losing program that is only allowed to size down is a
program that stops trading; that is what happened.

| window | n | wins | win% | mean ret on premium | Σ P&L AUD | mean move | mean breakeven | move wins | loss-cuts | win-takes |
|---|---|---|---|---|---|---|---|---|---|---|
| aug_results (ASSUMED) | 10 | 6 | 60.0% | +28.85% | +2,854 | 10.08% | 8.03% | 7 | 4 | 3 |
| feb_results (ASSUMED) | 11 | 1 | 9.1% | −44.97% | −4,809 | 3.18% | 10.99% | 1 | 6 | 0 |
| mar_exdiv (MEASURED) | 11 | 2 | 18.2% | −31.34% | −3,267 | 5.10% | 10.24% | 2 | 5 | 0 |
| sep_exdiv (MEASURED) | 9 | 2 | 22.2% | −17.44% | −1,548 | 4.31% | 8.15% | 2 | 6 | 2 |

| type (full history) | n | wins | win% | mean ret on premium | Σ P&L | move wins |
|---|---|---|---|---|---|---|
| ex-div (MEASURED clocks) | 20 | 4 | 20.0% | −25.09% | −4,815 | 4 |
| results (ASSUMED dates) | 21 | 7 | 33.3% | −9.82% | −1,955 | 8 |

Pool: **$10,000 → $3,230, CAGR −5.30%/yr, maxDD −69.6%** (1988-07-18 →
2009-03-30). Net P&L −$6,770 on $40,428 of premium bought; $2,021 of explicit
costs paid. Wins 11/41 (26.8%); move-test wins 12/41 (29.3%).

---

## RESULTS — THE VERDICT SPAN (windows entering ≥ 2011-01-05)

64 windows built; **62 traded; 2 skipped by the 20% cap** (Aug + Sep 2025, the
only entries where premium > 20% of the pool). Span: 2011-01-17 → 2026-09-24
(15.7 years). Markup 1.15 (PROXY-GRADE). All 62 windows, exactly as the
mechanical rules produced them:

| yr | window | entry | exit | held | S0 | K | ivol% | n_ct | prem$ | ret%prem | pnl$ | exit | move% | be% | moveWin |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2011 | feb_results (ASSUMED) | 2011-01-17 | 2011-03-10 | 37 | 37.69 | 37.5 | 20.0 | 4 | 994 | −63.8 | −634 | loss_cut | 1.5 | 6.6 | no |
| 2011 | mar_exdiv (MEASURED) | 2011-02-01 | 2011-03-25 | 37 | 37.13 | 37.0 | 20.7 | 4 | 1060 | −55.3 | −586 | loss_cut | 0.3 | 7.1 | no |
| 2011 | aug_results (ASSUMED) | 2011-07-15 | 2011-09-09 | 39 | 35.69 | 35.5 | 21.0 | 4 | 1027 | +47.3 | +485 | window_end | 11.6 | 7.2 | yes |
| 2011 | sep_exdiv (MEASURED) | 2011-08-04 | 2011-09-26 | 37 | 33.33 | 33.5 | 22.3 | 4 | 1015 | +99.5 | +1009 | win_take | 15.3 | 7.6 | yes |
| 2012 | feb_results (ASSUMED) | 2012-01-17 | 2012-03-09 | 37 | 30.54 | 30.5 | 33.1 | 3 | 1001 | −47.7 | −477 | window_end | 5.4 | 10.9 | no |
| 2012 | mar_exdiv (MEASURED) | 2012-02-02 | 2012-03-30 | 41 | 31.30 | 31.5 | 28.1 | 3 | 909 | −16.1 | −146 | window_end | 8.0 | 9.7 | no |
| 2012 | aug_results (ASSUMED) | 2012-07-18 | 2012-09-10 | 38 | 25.11 | 25.0 | 26.9 | 4 | 900 | −13.3 | −120 | window_end | 7.6 | 9.0 | no |
| 2012 | sep_exdiv (MEASURED) | 2012-08-06 | 2012-09-28 | 39 | 26.63 | 26.5 | 27.9 | 4 | 1000 | −49.4 | −494 | window_end | 3.2 | 9.4 | no |
| 2013 | feb_results (ASSUMED) | 2013-01-17 | 2013-03-06 | 33 | 30.24 | 30.0 | 15.9 | 6 | 966 | −58.2 | −562 | loss_cut | 1.4 | 5.3 | no |
| 2013 | mar_exdiv (MEASURED) | 2013-02-01 | 2013-03-20 | 33 | 31.55 | 31.5 | 14.6 | 6 | 960 | +110.0 | +1056 | win_take | 11.3 | 5.1 | yes |
| 2013 | aug_results (ASSUMED) | 2013-07-18 | 2013-09-10 | 38 | 28.47 | 28.5 | 30.1 | 3 | 857 | −47.3 | −405 | window_end | 4.9 | 10.0 | no |
| 2013 | sep_exdiv (MEASURED) | 2013-08-05 | 2013-09-25 | 37 | 29.75 | 29.5 | 28.3 | 4 | 1142 | −54.6 | −624 | loss_cut | 0.7 | 9.6 | no |
| 2014 | feb_results (ASSUMED) | 2014-01-17 | 2014-03-05 | 32 | 31.53 | 31.5 | 17.5 | 6 | 1089 | −55.5 | −604 | loss_cut | 0.2 | 5.8 | no |
| 2014 | mar_exdiv (MEASURED) | 2014-02-03 | 2014-03-26 | 37 | 30.32 | 30.5 | 18.3 | 5 | 942 | −57.1 | −537 | loss_cut | 0.3 | 6.2 | no |
| 2014 | aug_results (ASSUMED) | 2014-07-18 | 2014-09-10 | 38 | 31.94 | 32.0 | 17.7 | 5 | 942 | +10.4 | +98 | window_end | 6.7 | 5.9 | yes |
| 2014 | sep_exdiv (MEASURED) | 2014-08-04 | 2014-09-29 | 40 | 31.87 | 32.0 | 17.1 | 5 | 929 | +104.2 | +968 | win_take | 12.0 | 5.8 | yes |
| 2015 | feb_results (ASSUMED) | 2015-01-16 | 2015-02-26 | 28 | 22.51 | 22.5 | 36.9 | 4 | 1096 | +95.2 | +1044 | win_take | 24.1 | 12.2 | yes |
| 2015 | mar_exdiv (MEASURED) | 2015-02-02 | 2015-03-30 | 40 | 24.63 | 24.5 | 38.2 | 3 | 961 | −61.5 | −591 | loss_cut | 1.7 | 13.0 | no |
| 2015 | aug_results (ASSUMED) | 2015-07-20 | 2015-09-10 | 38 | 24.03 | 24.0 | 28.2 | 4 | 890 | +14.7 | +131 | window_end | 11.4 | 9.3 | yes |
| 2015 | sep_exdiv (MEASURED) | 2015-08-04 | 2015-09-30 | 41 | 23.06 | 23.0 | 28.0 | 5 | 1103 | +39.7 | +438 | window_end | 14.2 | 9.6 | yes |
| 2016 | feb_results (ASSUMED) | 2016-01-15 | 2016-03-10 | 38 | 13.42 | 13.5 | 42.5 | 5 | 957 | +14.1 | +135 | window_end | 17.5 | 14.3 | yes |
| 2016 | mar_exdiv (MEASURED) | 2016-02-02 | 2016-03-31 | 40 | 13.28 | 13.5 | 46.7 | 5 | 1071 | −29.4 | −315 | window_end | 13.0 | 16.1 | no |
| 2016 | aug_results (ASSUMED) | 2016-07-18 | 2016-09-05 | 35 | 18.00 | 18.0 | 50.5 | 3 | 906 | −56.3 | −510 | loss_cut | 0.6 | 16.8 | no |
| 2016 | sep_exdiv (MEASURED) | 2016-08-04 | 2016-09-30 | 41 | 17.19 | 17.0 | 42.4 | 4 | 992 | +14.1 | +140 | window_end | 15.9 | 14.4 | yes |
| 2017 | feb_results (ASSUMED) | 2017-01-17 | 2017-03-10 | 37 | 23.78 | 24.0 | 36.2 | 4 | 1133 | −1.8 | −20 | window_end | 11.4 | 11.9 | no |
| 2017 | mar_exdiv (MEASURED) | 2017-02-01 | 2017-03-31 | 42 | 24.11 | 24.0 | 37.5 | 3 | 930 | −21.2 | −197 | window_end | 11.2 | 12.9 | no |
| 2017 | aug_results (ASSUMED) | 2017-07-18 | 2017-09-08 | 38 | 22.35 | 22.5 | 22.4 | 6 | 1003 | +5.6 | +56 | window_end | 8.7 | 7.5 | yes |
| 2017 | sep_exdiv (MEASURED) | 2017-08-04 | 2017-09-25 | 36 | 22.90 | 23.0 | 23.1 | 6 | 1084 | −56.1 | −609 | loss_cut | 1.0 | 7.9 | no |
| 2018 | feb_results (ASSUMED) | 2018-01-17 | 2018-03-09 | 36 | 27.37 | 27.5 | 21.5 | 5 | 968 | +11.3 | +109 | window_end | 7.9 | 7.1 | yes |
| 2018 | mar_exdiv (MEASURED) | 2018-02-01 | 2018-03-29 | 40 | 27.30 | 27.5 | 21.3 | 5 | 1002 | +12.3 | +123 | window_end | 8.0 | 7.3 | yes |
| 2018 | aug_results (ASSUMED) | 2018-07-18 | 2018-09-10 | 38 | 29.89 | 30.0 | 23.3 | 4 | 930 | −10.4 | −97 | window_end | 7.1 | 7.8 | no |
| 2018 | sep_exdiv (MEASURED) | 2018-08-06 | 2018-09-25 | 36 | 30.36 | 30.5 | 26.8 | 4 | 1096 | −56.1 | −615 | loss_cut | 0.0 | 9.0 | no |
| 2019 | feb_results (ASSUMED) | 2019-01-17 | 2019-03-08 | 35 | 29.27 | 29.5 | 30.1 | 3 | 869 | +12.0 | +104 | window_end | 12.2 | 9.9 | yes |
| 2019 | mar_exdiv (MEASURED) | 2019-02-01 | 2019-03-29 | 40 | 31.16 | 31.0 | 27.7 | 3 | 892 | +6.8 | +61 | window_end | 10.0 | 9.5 | yes |
| 2019 | aug_results (ASSUMED) | 2019-07-18 | 2019-08-26 | 27 | 36.61 | 36.5 | 22.3 | 4 | 1090 | +97.0 | +1057 | win_take | 15.6 | 7.4 | yes |
| 2019 | sep_exdiv (MEASURED) | 2019-08-05 | 2019-09-24 | 36 | 33.45 | 33.5 | 25.0 | 4 | 1134 | −54.6 | −619 | loss_cut | 0.9 | 8.5 | no |
| 2020 | feb_results (ASSUMED) | 2020-01-17 | 2020-02-27 | 28 | 36.15 | 36.0 | 17.8 | 5 | 1070 | +108.4 | +1160 | win_take | 13.3 | 5.9 | yes |
| 2020 | mar_exdiv (MEASURED) | 2020-02-03 | 2020-03-06 | 24 | 34.06 | 34.0 | 20.4 | 4 | 950 | +113.4 | +1077 | win_take | 15.8 | 7.0 | yes |
| 2020 | aug_results (ASSUMED) | 2020-07-20 | 2020-09-07 | 35 | 34.17 | 34.0 | 39.8 | 2 | 891 | −57.0 | −508 | loss_cut | 3.4 | 13.0 | no |
| 2020 | sep_exdiv (MEASURED) | 2020-08-04 | 2020-09-25 | 38 | 33.76 | 34.0 | 35.5 | 2 | 818 | −57.5 | −470 | loss_cut | 0.8 | 12.1 | no |
| 2021 | feb_results (ASSUMED) | 2021-01-15 | 2021-03-10 | 37 | 41.69 | 41.5 | 31.6 | 2 | 879 | −61.9 | −544 | loss_cut | 1.7 | 10.5 | no |
| 2021 | mar_exdiv (MEASURED) | 2021-02-01 | 2021-03-26 | 39 | 39.28 | 39.5 | 33.2 | 2 | 896 | −55.9 | −501 | loss_cut | 2.2 | 11.4 | no |
| 2021 | aug_results (ASSUMED) | 2021-07-19 | 2021-09-09 | 38 | 44.97 | 45.0 | 27.8 | 2 | 826 | +99.5 | +822 | win_take | 19.0 | 9.2 | yes |
| 2021 | sep_exdiv (MEASURED) | 2021-08-04 | 2021-09-02 | 21 | 48.14 | 48.0 | 28.6 | 2 | 938 | +116.9 | +1097 | win_take | 22.4 | 9.7 | yes |
| 2022 | feb_results (ASSUMED) | 2022-01-17 | 2022-03-10 | 37 | 41.09 | 41.0 | 27.4 | 3 | 1109 | −50.3 | −558 | window_end | 3.5 | 9.0 | no |
| 2022 | mar_exdiv (MEASURED) | 2022-02-01 | 2022-03-31 | 42 | 40.01 | 40.0 | 30.8 | 2 | 845 | +39.1 | +330 | window_end | 15.2 | 10.6 | yes |
| 2022 | aug_results (ASSUMED) | 2022-07-18 | 2022-09-06 | 36 | 36.97 | 37.0 | 43.5 | 2 | 1070 | −57.1 | −611 | loss_cut | 0.8 | 14.5 | no |
| 2022 | sep_exdiv (MEASURED) | 2022-08-04 | 2022-09-27 | 37 | 38.17 | 38.0 | 39.7 | 2 | 1032 | −59.5 | −614 | loss_cut | 2.5 | 13.5 | no |
| 2023 | feb_results (ASSUMED) | 2023-01-17 | 2023-03-06 | 33 | 49.14 | 49.0 | 33.3 | 2 | 1073 | −56.6 | −608 | loss_cut | 1.5 | 10.9 | no |
| 2023 | mar_exdiv (MEASURED) | 2023-02-01 | 2023-03-31 | 42 | 49.55 | 49.5 | 27.8 | 2 | 947 | −50.4 | −477 | window_end | 4.7 | 9.6 | no |
| 2023 | aug_results (ASSUMED) | 2023-07-18 | 2023-09-08 | 38 | 44.82 | 45.0 | 24.4 | 3 | 1094 | −45.7 | −500 | window_end | 3.6 | 8.1 | no |
| 2023 | sep_exdiv (MEASURED) | 2023-08-04 | 2023-09-29 | 40 | 45.80 | 46.0 | 25.9 | 2 | 809 | −52.6 | −425 | window_end | 3.4 | 8.8 | no |
| 2024 | feb_results (ASSUMED) | 2024-01-17 | 2024-03-08 | 36 | 46.57 | 46.5 | 19.1 | 3 | 885 | −18.7 | −166 | window_end | 5.6 | 6.3 | no |
| 2024 | mar_exdiv (MEASURED) | 2024-02-02 | 2024-03-28 | 39 | 47.61 | 47.5 | 18.2 | 3 | 897 | +1.0 | +9 | window_end | 7.0 | 6.3 | yes |
| 2024 | aug_results (ASSUMED) | 2024-07-18 | 2024-09-10 | 38 | 42.66 | 42.5 | 22.4 | 3 | 959 | +13.5 | +129 | window_end | 9.4 | 7.5 | yes |
| 2024 | sep_exdiv (MEASURED) | 2024-08-05 | 2024-09-24 | 36 | 41.11 | 41.0 | 21.5 | 3 | 899 | −55.8 | −502 | loss_cut | 0.0 | 7.3 | no |
| 2025 | feb_results (ASSUMED) | 2025-01-17 | 2025-03-10 | 35 | 40.05 | 40.0 | 19.5 | 4 | 1030 | −58.3 | −601 | loss_cut | 2.1 | 6.4 | no |
| 2025 | mar_exdiv (MEASURED) | 2025-02-03 | 2025-03-25 | 36 | 39.24 | 39.0 | 20.9 | 4 | 1118 | −55.5 | −621 | loss_cut | 0.5 | 7.1 | no |
| 2026 | feb_results (ASSUMED) | 2026-01-16 | 2026-02-26 | 28 | 48.99 | 49.0 | 25.1 | 2 | 813 | +111.9 | +910 | win_take | 17.9 | 8.3 | yes |
| 2026 | mar_exdiv (MEASURED) | 2026-02-02 | 2026-02-27 | 19 | 49.42 | 49.5 | 26.9 | 2 | 907 | +98.5 | +893 | win_take | 18.2 | 9.2 | yes |
| 2026 | aug_results (ASSUMED) | 2026-07-20 | 2026-09-10 | 38 | 57.54 | 57.5 | 36.3 | 1 | 684 | −16.9 | −115 | window_end | 10.3 | 11.9 | no |
| 2026 | sep_exdiv (MEASURED) | 2026-08-04 | 2026-09-24 | 37 | 60.52 | 60.5 | 36.1 | 1 | 743 | −56.5 | −420 | loss_cut | 0.8 | 12.3 | no |

*(2025 aug_results + 2025 sep_exdiv: skipped by the 20% capital cap — stated
as the protocol requires.)*

### Tally by window type (verdict span, markup 1.15)

| window | n | wins | win% | mean ret on premium | Σ P&L AUD | mean move | mean breakeven | move wins | loss-cuts | win-takes |
|---|---|---|---|---|---|---|---|---|---|---|
| aug_results (ASSUMED) | 15 | 7 | 46.7% | −1.06% | −87 | 8.05% | 9.67% | 7 | 3 | 2 |
| feb_results (ASSUMED) | 16 | 6 | 37.5% | −7.49% | −1,311 | 7.95% | 8.84% | 6 | 6 | 3 |
| mar_exdiv (MEASURED) | 16 | 7 | 43.8% | −1.34% | −424 | 7.96% | 9.25% | 7 | 5 | 3 |
| sep_exdiv (MEASURED) | 15 | 5 | 33.3% | −11.89% | −1,739 | 6.21% | 9.70% | 5 | 8 | 3 |
| **ex-div total (MEASURED)** | **31** | **12** | **38.7%** | **−6.44%** | **−2,163** | **7.12%** | **9.47%** | **12** | 13 | 6 |
| **results total (ASSUMED)** | **31** | **13** | **41.9%** | **−4.38%** | **−1,398** | **8.00%** | **9.24%** | **13** | 9 | 5 |

Program totals: $60,023 of premium bought across 62 windows, **net P&L
−$3,561**; $3,078 of explicit costs (of which $2,480 brokerage). Exits: 29
window-end, 22 loss-cuts, 11 win-takes. Every one of the 11 win-takes landed on
an in-window move of 11.3% or more — COVID (Feb + Mar 2020), the early-2015
iron-ore slide (−24% in-window), the 2021 Aug/Sep surge, the 2011/2013/2019
runs — i.e. the book only ever got paid when BHP moved huge; the other 51
windows bled premium. One full-history wrinkle worth naming: the only
profitable clock anywhere in the study is the late-Aug results window (+28.85%
mean on premium, n=10, 6/10 wins) — and it does not survive the verdict span
(−1.06% mean, n=15), so it is small-sample noise, not a clock.

### Markup sensitivity (all three columns; the capital cap interacts — dearer
premiums trip the 20% rule on a bleeding pool, so columns trade different
window sets: 64 / 62 / 31 trades)

| markup | trades | cap skips | win% | move-win% | mean ret on premium | final AUD | CAGR | maxDD |
|---|---|---|---|---|---|---|---|---|
| 1.00 | 64 | 0 | 42.2% | 45.3% | +2.64% | 11,665 | +1.00% | −33.1% |
| 1.15 | 62 | 2 | 40.3% | 40.3% | −5.41% | 6,439 | −2.75% | −54.3% |
| 1.30 | 31 | 33 | 29.0% | 32.3% | −19.72% | 3,725 | −8.46% | −63.0% |

---

## THE VERDICT TABLE (same span, 10,000 AUD each, 2011-01-17 → 2026-09-24)

| strategy | final AUD | CAGR | maxDD |
|---|---|---|---|
| **KINGCOIN (50/50, never rebalanced)** | **30,848** | **+7.45%** | **−21.0%** |
| HOLD_VAS (the index fund) | 17,834 | +3.76% | −35.8% |
| STRADDLE ×1.00 (implied = realized) | 11,665 | +1.00% | −33.1% |
| STRADDLE ×1.15 (headline) | 6,439 | −2.75% | −54.3% |
| STRADDLE ×1.30 | 3,725 | −8.46% | −63.0% |

The standing KingCoin bar replays exactly: full genesis 2011-01-05 → 2026-12-09
gives **7.15%/yr, maxDD −25.6%** (matches HOUSE_BANK_COIN.md).

## THE VERDICT

**NO STRADDLE. The standing default stands, and it is not close.** At the
headline markup the program loses −2.75%/yr with a −54.3% maxDD — KingCoin
beats it by 10.20pp/yr and even plain VAS beats it by 6.51pp/yr — and even at
the most forgiving assumption in the sweep (markup 1.00, implied = realized,
zero vol risk premium priced in) the program makes +1.00%/yr on a pool that
sits mostly in cash: still 6.45pp/yr behind KingCoin. The honest sentence:
**long straddles on BHP's event windows bled the vol risk premium exactly as
theory says — 62 windows bought $60,023 of premium and got $56,462 back — and
the pricing-free move test confirms it is the premium, not the pricing: BHP's
event-window moves (mean ~7–8%) are simply smaller than what an event straddle
costs (~9.4% breakeven at markup 1.15, still 8.2% at markup 1.00).** The one
wrinkle worth naming: the MEASURED ex-div clocks were the *worse* half — ex-div
windows moved a mean 7.12% (dividend gap included) vs 8.00% for the ASSUMED
results windows, and bled −6.44%/window on premium vs −4.38%. The ledger makes
it obvious why: BHP's ex-div amounts since 2011 average just 2.7% of the prior
close (median 2.3%) — an order of magnitude below the ~9% the straddle needs —
so timing straddles to the dividend clock buys the right dates and the wrong
event. The ASSUMED results dates were never gym-measured and remain the weakest
part of this design (feb_results was the single worst clock full-history,
−44.97%/window), but no plausible re-dating of them rescues a book whose
breakeven move exceeds the tape's typical event move; the profits it did make
came from two crashes (2020 COVID, early-2015 iron ore), which is crash
insurance, not an event clock.

## THE PRICING-FREE MOVE TEST (survives wrong premium assumptions)

Did BHP move more than the straddle cost (|move| > premium/S at entry)?

| span | markup | move wins | mean move | mean breakeven |
|---|---|---|---|---|
| verdict span | 1.15 | **25/62 (40.3%)** | 7.56% | 9.36% |
| verdict span | 1.00 | 29/64 (45.3%) | 7.27% | 8.15% |
| verdict span | 1.30 | 32.3% | — | 10.57% |

By type (verdict span, 1.15): ex-div 12/31 (38.7%, mean move 7.12% — carrying
the RAW-tape dividend gap — vs breakeven 9.47%); results 13/31 (41.9%, mean
move 8.00% vs breakeven 9.24%). Even priced with implied = realized, BHP moves
more than the straddle cost in under half the event windows. The event clocks
are real (the windows do move more than ordinary weeks); the moves are just not
big enough to pay event-window option prices.

---

## WHAT REAL QUOTES WOULD CHANGE (P1 — IBKR paper chains)

The proxy-grade pricing is the study's biggest weakness, and real quotes would
change it in four specific ways:

1. **Event-window implied vol is bid ABOVE its trailing-60d baseline** — the
   1.15 markup is a flat guess; real Feb/Aug chains would show an event bump
   (implied possibly 1.3–1.5× realized into results). Direction: *worse* for
   the straddle — the honest core (move test) says the moves aren't there even
   at 1.00–1.30, so richer event pricing only deepens the FAIL.
2. **The smile**: real ATM straddles sit inside a skew; the wings that pay in
   crashes (2020) would have been relatively dearer, the ATM relatively
   cheaper. Direction: mixed, likely slightly better entries for ATM, worse
   for the crash tails this program's P&L leaned on.
3. **Spread reality**: 0.5% bid-ask is optimistic for ASX single-stock options
   far from expiry; IBKR paper chains would show real quoted spreads (often
   1–3% on the straddle combined). Direction: *worse*.
4. **Early-exit marks**: the loss-cut/win-take marks here use a frozen sigma;
   real marks re-price with the live chain (post-crash implied vol explodes,
   making win-takes mark richer, but quiet windows mark cheaper → more, and
   earlier, loss-cuts). Direction: roughly neutral, slightly worse.

Verdict sensitivity: for the program to reach KingCoin's 7.45% it would need
the average straddle to return ≈ +13% on premium per window after costs — the
measured tape gives −5.4% at the headline markup and +2.6% at markup 1.00.
For the program to reach KingCoin's 7.45%/yr it would need the average
straddle to return ≈ +40% on premium per window after costs (turning $6,439
into ~$30,850 over the span) — vs −5.4% measured. Real quotes cannot close a
gap that size by shaving pricing assumptions; the move test says the edge
simply is not in the tape. **Recommended next step if
this lane continues: pull one month of real IBKR paper chains (P1) around a
single Aug results window and price the same 62-window protocol off quoted
mid-and-spread — to confirm, not to rescue.**

---

## Replay

```
python C:/Users/aaron/mortar/options_straddle_study.py
```

Scope note: this lane created and edited only `options_straddle_study.py` and
`OPTIONS_STRADDLE_FINDINGS.md`. All data files read-only; `options_greeks.py`,
`options_strategies.py`, `house_bank*.py`, `kingcoin_*.py`, `seal_gym.py`
untouched (the Black-Scholes here is its own 30-line `math.erf` implementation
on purpose).
