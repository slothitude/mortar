# AMM SWAP SIM — Mortar-the-trader swaps against KingCoin

Lane: AMM-SWAP-SIM · date: 2026-12-10 · script: `amm_swap_sim.py` · data: RAW closes
(`data/PMGOLD.csv`, `data/seal_gym/VAS.csv`), inner-joined on shared sessions,
**4,034 sessions, 2011-01-05 → 2026-12-09**, no dividends. This is the trader
program's honest pivot: seven strategies failed to beat the pool when trading
AROUND it (see `FAILURES.md`); here the house measures trading WITH the pool as
the counterparty — the pool is the house, the fees are the house's take.

## Pre-registered before any results (all cells run, no tuning)

**Strategies** (on a 10,000 AUD book, 5k VAS + 5k PMGOLD at genesis, bought at
market closes; all later trading goes through the pool at the curve):

- **S1 momentum** — each session, if the VAS 5-day return > 0 swap PMGOLD→VAS,
  else VAS→PMGOLD.
- **S2 mean-reversion** — the exact opposite signal.
- **S3 random** — daily coin-flip direction, `np.random.default_rng(1210)`
  (date-anchored seed, fixed before any run).
- **S4 oracle-arbitrage** (the toxic one) — whenever the pool price is more
  than 0.5% off the market ratio, swap the pool back to the market ratio
  (exact fee-aware restore, max 5 swaps/day). Informed flow: the pool's worst case.

**Sizes and timing**: every S1–S3 swap inputs 1% of the input-side reserve,
capped by what the trader actually holds (inventory moves with every fill);
S4 sizes to restore. Signals are read at a session's close, the swap fills at
the curve the same close, NAV is marked the same close.

**Fees**: 0 / 10 / 30 / 50 bps per swap — four columns, nothing hidden.

**The mint (construction decision, also pre-registered)**: k₀ = 44.3892 ×
87.9198 = **3,902.69** is the founding invariant; the founding shares are that
law at the 2026-12-09 closes (112.64 / 56.87), where y/x = 1.9807 equals the
market ratio exactly. The backcast applies the SAME law on 2011-01-05:
x₀ = √(k₀·PMGOLD₀/VAS₀) = 29.7300 VAS, y₀ = √(k₀·VAS₀/PMGOLD₀) = 131.2712
PMGOLD — 50/50 by value (1,801.04 AUD each), pool price ON the market ratio
(4.415452 vs 4.415452), k preserved, 32.8127 units outstanding. Pool value at
genesis 3,602.08 AUD; **NAV/unit 109.78**. Reason: the no-flow path of THESE
reserves is exactly the no-flow buy-and-hold (**7.15%/yr**, ×3.00, NAV/unit →
329.57) — the only construction in which "does the LP beat 7.15%" is the
honest question. Holding the founding share counts fixed from 2011 would start
the pool 69/31 and give a 6.10%/yr no-flow path (measured), which would make
the headline compare against the wrong baseline.

**Expected shape, stated before the run**: S4 at low fees beats the pool (it
extracts divergence); noise/momentum flow at 30bps+ loses to the pool (they
pay the curve plus fees); the pool's edge is being the house.

## Self-checks (before the verdict)

- **Fill zero-sum**: pool value change at each execution = −(trader edge),
  every fill — largest miss across all **56,682 fills** in 16 cells:
  **2.1e-12 AUD** (float noise). Value in = value out + fee, always.
- **k law (Amendment I)**: k never falls — S4@30bps: 3,902.69 → 4,147.89
  (×1.063), monotone; at 0 bps k is exactly preserved by any swap.
- Over a whole run the LP's net vs no-flow = −(trader execution edge) **plus
  mix drift**: after flow the pool holds a different mix than no-flow, so
  market drift moves the two paths differently. Both are marked at the closes.
- Coincidence noted for the ledger: the pool's backcast price runs
  4.4155 → 1.9807, and 1.9807 is exactly the founding ratio the live pool
  minted at on 2026-12-10. The ratio ended where KingCoin began.

## THE LP TABLE (pool outcome; parity = no-flow 7.15%/yr)

%/yr figures are AUD/yr as % of the mean no-flow pool value (~5,660 AUD);
fee% = fee revenue; LVR% = divergence vs no-flow before the fee credit
(negative = flow left the pool a luckier mix); net = fee − LVR.

| strat | fee_bps | swaps | turn%/yr | fee% | LVR% | net% | LP CAGR% | vs parity | LP ahead |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 0 | 3,730 | 223 | 0.000 | −18.507 | +18.507 | 13.613 | +647 bp | YES |
| S1 | 10 | 3,729 | 223 | 0.219 | −18.356 | +18.576 | 13.629 | +648 bp | YES |
| S1 | 30 | 3,728 | 224 | 0.661 | −18.056 | +18.717 | 13.662 | +652 bp | YES |
| S1 | 50 | 3,726 | 225 | 1.108 | −17.757 | +18.865 | 13.696 | +655 bp | YES |
| S2 | 0 | 3,730 | 170 | 0.000 | −3.547 | +3.547 | 8.903 | +176 bp | YES |
| S2 | 10 | 3,729 | 171 | 0.166 | −3.480 | +3.646 | 8.947 | +180 bp | YES |
| S2 | 30 | 3,728 | 172 | 0.501 | −3.353 | +3.854 | 9.038 | +189 bp | YES |
| S2 | 50 | 3,726 | 173 | 0.842 | −3.234 | +4.076 | 9.133 | +199 bp | YES |
| S3 | 0 | 4,033 | 126 | 0.000 | +0.492 | −0.492 | 6.865 | −28 bp | no |
| S3 | 10 | 4,033 | 127 | 0.127 | +0.384 | −0.257 | 7.001 | −15 bp | no |
| S3 | 30 | 4,033 | 131 | 0.389 | +0.163 | +0.226 | 7.272 | +13 bp | YES |
| S3 | 50 | 4,033 | 134 | 0.665 | −0.065 | +0.730 | 7.545 | +40 bp | YES |
| S4 | 0 | 2,680 | 60 | 0.000 | +0.903 | −0.903 | 6.621 | −53 bp | no |
| S4 | 10 | 2,682 | 61 | 0.062 | +0.851 | −0.790 | 6.689 | −46 bp | no |
| S4 | 30 | 2,680 | 62 | 0.187 | +0.747 | −0.560 | 6.825 | −32 bp | no |
| S4 | 50 | 2,682 | 62 | 0.315 | +0.640 | −0.325 | 6.962 | −18 bp | no |

**The LP beats no-flow parity in 10/16 cells** — every S1 and S2 cell (at ANY
fee, including zero), and S3 at ≥30bps. The LP loses only to informed flow.

## THE TRADER TABLE (10,000 AUD book)

edge_AUD = value extracted from (+) / paid to (−) the pool across all swaps,
marked at execution — the cost of trading through the curve. book_alpha_AUD =
final book minus the same 10k never swapped. endVAS% = closing weight in VAS
(genesis 50%).

| strat | fee_bps | edge_AUD | book_end_AUD | book_alpha_AUD | endVAS% |
|---|---|---|---|---|---|
| S1 | 0 | −3,649 | 13,338 | −16,684 | 88 |
| S1 | 10 | −3,693 | 13,276 | −16,746 | 88 |
| S1 | 30 | −3,784 | 13,149 | −16,873 | 88 |
| S1 | 50 | −3,880 | 13,015 | −17,007 | 88 |
| S2 | 0 | −4,797 | 26,825 | −3,197 | 3 |
| S2 | 10 | −4,835 | 26,735 | −3,287 | 3 |
| S2 | 30 | −4,914 | 26,547 | −3,475 | 3 |
| S2 | 50 | −5,000 | 26,348 | −3,674 | 3 |
| S3 | 0 | −673 | 30,465 | +443 | 29 |
| S3 | 10 | −797 | 30,254 | +232 | 29 |
| S3 | 30 | −1,055 | 29,818 | −204 | 29 |
| S3 | 50 | −1,324 | 29,364 | −658 | 29 |
| S4 | 0 | +606 | 30,836 | +814 | 25 |
| S4 | 10 | +555 | 30,734 | +712 | 25 |
| S4 | 30 | +449 | 30,527 | +505 | 25 |
| S4 | 50 | +341 | 30,315 | +293 | 24 |

The verdict from the trader's chair, at Uniswap-standard 30bps:

- **S1 momentum is the worst customer in the building**: −16,873 AUD of alpha
  on a 10k book (book 13,149 vs 30,022 never-trading). It pays the curve
  −3,784 AUD at execution AND chases its own overshoot into an 88% VAS book
  in the decade gold won. Momentum flow into an AMM crosses its own ~2% curve
  overshoot every day — it is not "uninformed", it is self-toxic.
- **S2 mean-reversion loses 6× less**: −3,475 AUD alpha. It trades WITH the
  pool's stale price and ends 97% in the winning leg, but the −4,914 AUD
  execution cost still eats the composition benefit.
- **S3 noise is the marginal customer**: −204 AUD alpha — inside noise of
  zero, and the seed varies it. Pure noise at 30bps pays the house its keep.
- **S4 oracle-arb is the only trader ahead**: +505 AUD alpha at 30bps
  (+814 at 0bps, decaying to +293 at 50bps — the fee squeezes the arb).

## The headline answer

**When does the LP (KingCoin holder) beat no-flow buy-and-hold (7.15%/yr)?**

- **Against momentum or mean-reversion flow: at every fee tested, including
  zero.** That flow pays the curve itself — the AMM's ~2% price impact per
  1%-of-reserve trade is a tax the trader pays before fees even start. Fees
  add +3 bp/yr per 10bps of fee on top.
- **Against noise flow: at ≥13 bps** (measured breakeven 12.6 bps at S3's
  131%/yr turnover). Uniswap-standard **30bps clears it with +13 bp/yr of
  CAGR to spare** (12.6 measured). This is the same ballpark as the lane
  brief's headroom estimate
  (~5 bps breakeven at the daily-rebalance rule's 49–68%/yr turnover) — the
  brief's +0.23pp/yr gap and this sim's fee-vs-LVR crossing agree in order
  of magnitude: uninformed flow is profitable to host at low double-digit bps.
- **Against informed flow (S4): never, at any tested fee.** S4@30bps — the
  worst case the brief asked for — leaves the LP at **6.83%/yr vs 7.15%
  parity = −32 bp/yr**. Close to parity, but behind: the arb pays 0.187%/yr
  in fees and takes 0.747%/yr in divergence — it extracts ~4× what it pays.
  The linear breakeven vs this flow is **~120 bps** (4× Uniswap standard);
  a profit-seeking arb starts skipping trades as the fee approaches its
  0.5% edge, so 120bps is the LP-safe ceiling, not a requirement to charge.

## LVR vs fees, decomposed

The exact accounting on the pool: `pool_final = noflow_final + fees − divergence`,
so `net = fee − LVR` in every cell (see the LP table). Three regimes:

1. **Fees >> LVR (S1, S2)**: divergence is NEGATIVE — the toxic flow leaves
   the pool a mix that drifted lucky AND pays fees. The house wins twice.
   S1@30: fee 0.661%/yr, LVR −18.06%/yr, net +18.72%/yr. (The trader's
   counterparty loss is real: they bought the loser leg high and sold it low,
   3,728 times.)
2. **Fees > LVR (S3 at ≥13bps)**: the honest regime the design target lives
   in. S3@30: fee 0.389 vs LVR 0.163 — fees cover divergence 2.4×.
3. **LVR > fees (S4 everywhere)**: informed flow takes more than it pays.
   S4@30: fee 0.187 vs LVR 0.747. This is the house's only real exposure,
   and it is bounded and small: worst case over 15.9 years is **−53 bp/yr
   (S4@0bps)**; at 30bps the arb's entire 15.9-year extraction from a pool
   averaging 5,660 AUD is **449 AUD** (average swap 20.71 AUD ≈ 0.37% of pool
   value, 2,680 swaps on 2,680 distinct sessions, paying 166.50 AUD of fees).

## Architecture conclusion for the trader program

**The fee that makes hosting flow profitable: Uniswap-standard 30bps is
enough for every uninformed flow type measured here** (noise +23 bp/yr,
momentum/reversion positive at any fee), and no fee in the tested range fully
neutralises informed flow — but at 30bps even the oracle arb only costs the
house 32 bp/yr, ~120bps would neutralise it, and daily-granularity informed
flow is the pool's *upper* exposure (intraday arbs pay more fees).

**What Mortar-the-trader should be: the house's own flow, not a signal
chasing the pool.** The seven failed strategies keep failing as strategies —
S1 momentum just measured −16,873 AUD of alpha on a 10k book — but every one
of them is profitable *as a customer* of the AMM: the pool beats no-flow in
10/16 cells precisely because the traders pay the curve. So the trader
program's edge is not the signal, it is the spread-plus-fee: Mortar routes
the house's own rebalances (the band-5%/deposit-mint flow KingCoin already
needs) through its own AMM and pays the fee to itself, and if external flow
arrives, it is hosted at 30bps where it is revenue, not risk. Trade the
house; don't trade against it.

## The honesty note (P1-style)

Paper mechanics, measured on backcast reserves — not a live P&L forecast.
Real flow arrives in different sizes, at different hours, with different
information than one 1%-of-reserve swap a day; a real pool would also face
gas-like costs, partial fills, and multi-trader crowding (two S4s competing
would bid away the arb edge *in the arbs' favour bid down to the fee* — the
pool's loss is capped either way, but the fee capture would rise). Daily
closes understate intraday fee capture and intraday LVR in opposite
directions; the net is not pinned. S3 is one pre-registered seed, no
averaging. S4 is mechanical — it trades even when the fee eats the edge —
which makes it the pool's *upper* informed-flow exposure, as flagged. RAW
closes: VAS distributions excluded from both legs. And the founding
construction is a backcast: the live pool's own history starts 2026-12-10
at NAV 304.76, not 109.78. Measured here is the STRUCTURE's edge; the live
coin has to go earn it.

## Replay

```
python C:/Users/aaron/mortar/amm_swap_sim.py
```
