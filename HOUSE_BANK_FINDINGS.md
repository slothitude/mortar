# HOUSE BANK — the founding backtest

Lane: HOUSE-BANK · date: 2026-12-09 · script: `house_bank.py` · data: RAW closes
(`data/PMGOLD.csv`, `data/seal_gym/VAS.csv`), inner-joined on shared sessions,
**4,034 sessions, 2011-01-05 → 2026-12-09**, no dividends, no costs unless stated.
(Note: the lane brief estimated ~3,917 sessions and a 3.65→1.88 ratio; the actual
CSVs give 4,034 sessions and a 4.42→1.98 ratio. Measured numbers below are the real ones.)

## What the house bank IS

- **The pool** = VAS : PMGOLD — the household's wealth held as BOTH sides at once.
  Equities and gold, both priced in AUD, one liquidity pool.
- **The exchange rate** = `VASPMGOLD` — the ratio coin, VAS close / PMGOLD close.
  Genesis 4.4155 → final 1.9807 (gold won the trend: PMGOLD ×4.15, VAS ×1.86).
- **The LP share** = `COIN:AUD` = √(VAS × PMGOLD) — the unrebalanced 50/50 composite,
  bought at genesis and never touched. It drifts with the ratio, holding more of
  whatever leg wins.

> **CORRECTION (2026-12-10, Amendment I era):** the "never rebalanced" label above
> is wrong — the √(VAS×PMGOLD) index compounds like a *continuously rebalanced*
> 50/50 (that is its math), which is why it ran 6.62%/−19.5% and why THE BANK's
> daily trade-rebalance could "beat" it. The truly never-rebalanced pool — the
> coin's law under Amendment I — is **buy-and-hold: fixed share counts, 0.5·VAS/VAS₀
> + 0.5·PMGOLD/PMGOLD₀**, which replays at **7.15%/yr, maxDD −25.6%, ×3.00, ending
> VAS 31%/PMGOLD 69%** (the drift the discipline would have sold down). Every
> downstream document uses the corrected numbers; this founding section is kept
> as written with this note, per the ledger's append-only spirit.

## The founding question

Does the daily rebalance harvest (Shannon's demon) beat the legs and the unrebalanced
composite on 15 years of real closes — or does the pair's trend make the pool a
losing structure?

## THE VERDICT TABLE (all start 100,000 AUD at genesis)

| rank | strategy | final AUD | CAGR | max DD | ann vol |
|---|---|---|---|---|---|
| 1 | HOLD_PMGOLD (pure gold leg) | 414,504 | 9.34% | −32.6% | 16.8% |
| 2 | **THE BANK (daily 50/50 rebalance)** | **310,825** | **7.38%** | **−19.0%** | **10.4%** |
| 3 | COMPOSITE (COIN:AUD, never rebalanced) | 277,617 | 6.62% | −19.5% | 10.4% |
| 4 | HOLD_VAS (pure equities leg) | 185,936 | 3.97% | −35.8% | 14.7% |

## The rebalance bonus, isolated

- Bank CAGR 7.38% vs static-weight average of the legs 6.66% (0.5×VAS 3.97% + 0.5×PMGOLD 9.34%)
  → **volatility harvested = +0.725% / yr**.
- Drifting toward the winner paid the composite **−0.034% / yr** (essentially nil —
  the trend penalty never showed up in the compounding on this pair).
- **NET bank vs composite = +0.759% / yr = +33,208 AUD** over 15 years.

## Turnover (the pool's plumbing)

- 4,032 rebalances (every session after genesis); mean one-way turnover
  **0.269% of pool / day ≈ 68% of pool / year**; 1,084% cumulative over 15y (≈10.8× the pool).
- Cost sensitivity: at 10 bps per side the drag is −0.07% / yr, at 30 bps −0.20% / yr —
  the +0.73% harvest **survives** cheap-vehicle turnover (ETFs in a broker), and would
  need ~73 bps per side before the harvest is eaten.

## 2020 COVID stress (62 sessions, 2020-02-01 → 2020-04-30)

| strategy | window return | window max DD |
|---|---|---|
| HOLD_VAS | −20.2% | −36.2% |
| HOLD_PMGOLD | +10.1% | −4.8% |
| COMPOSITE | −6.3% | −18.1% |
| THE BANK | −5.3% | −17.1% |

The feared **rebalance-into-the-crash cost did not appear vs the composite** — the bank
actually finished +1.0 pp (+11,171 AUD) AHEAD of COIN:AUD, having recycled 45% of the
pool one-way. The real in-crash cost was vs the **gold leg** (+10.1% vs −5.3%): the bank
kept selling the rallying gold to buy the falling VAS, exactly as designed. The pool's
discipline is not free when one leg is a safe haven — it is a hedge-liquidator.

## Sub-period map: when does the bank win?

16 calendar years: 5 rising-VAS-value years (ratio up) vs 11 rising-PMGOLD-value years (ratio down).

| regime | yrs | bank avg | composite avg | bank − composite | bank beat BOTH legs |
|---|---|---|---|---|---|
| rising-VAS years | 5 | +3.7% | +3.1% | **+0.56 pp/yr** | 0 / 5 |
| rising-PMGOLD years | 11 | +9.6% | +8.7% | **+0.84 pp/yr** | 1 / 11 (2020) |

**The bank beat the untouched composite in 16 of 16 years** (+0.33 … +1.97 pp, sum +12.0 pp),
but beat BOTH legs in only 1 of 16. The harvest is regime-independent and small-but-steady;
beating the winning leg is not what the structure does.

## The founder's verdict

Known theory, stated: rebalancing harvests volatility when the pair OSCILLATES and loses
when it TRENDS. The ratio trended hard (4.42 → 1.98, gold won) — and the theory held
exactly as written: **the bank lost to the winning leg by 1.96% / yr (−103,680 AUD vs pure
PMGOLD)**. But the founding question's second half came back the other way: the day-to-day
oscillation of this pair is rich enough that the harvest (+0.73% / yr) more than paid the
trend term (−0.03% / yr), so **the pool beat even the untouched composite by +0.76% / yr**
(+33,208 AUD) while cutting max drawdown to −19.0% (vs −32.6% gold, −35.8% VAS).

**Verdict sentence:** the house bank is a harvesting structure, not a winning-leg beater —
on 15 years of real VAS:PMGOLD closes it reliably beat every 50/50-without-discipline
alternative in every single year, halved the drawdown of either leg alone, and paid for its
own turnover ~10× over; it loses only to whoever holds 100% of the leg that ultimately wins,
and that is the price of never having to guess which one it will be.

### When the bank is the RIGHT structure vs just holding

- Right: the household holds BOTH assets anyway and doesn't know (or won't bet on) which
  leg wins — the pool converts the pair's churn into +0.73% / yr of harvest and −19% max DD.
- Right: the holder values the drawdown halving (−19% vs −33% gold) and the regime-proof
  16/16 edge over the passive composite more than the upside of a correct single-leg bet.
- Wrong: when one leg is a known structural winner and the household can hold it through a
  −33% drawdown — pure PMGOLD beat the bank by 1.96% / yr (2.4× → 4.1× capital) and even
  liquidated the bank's crisis hedge in Feb–Apr 2020.

## Replay

```
python C:/Users/aaron/mortar/house_bank.py
```
