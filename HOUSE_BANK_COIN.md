# KingCoin — the constitution of the house bank coin

Christened by the owner 2026-12-10 ("the coin is call KingCoin"). Founded on the
owner directive of the same day: **"the main goal is to make the house bank coin.
this is our money."**
Script: `house_bank_coin.py` · Data: RAW closes (`data/PMGOLD.csv`,
`data/seal_gym/VAS.csv`) · Books: `data/house_bank/`

## What KingCoin IS

**The LP share of the house's liquidity pool** — a constant-product AMM pool
over VAS and PMGOLD, exactly like a Uniswap pair. Reserves x (VAS shares) and
y (PMGOLD shares); the invariant **x·y = k**; the pool's price is y/x; a unit
of KingCoin is a slice of the pool's reserves. Deposits mint 50/50 by value.
COIN:AUD is the unit's NAV in real dollars, replayed from real RAW closes —
never invented. The pool doesn't pick winners and (per Amendment I) doesn't
re-equalise: it drifts, and the divergence between pool price and market price
is the arbitrage a trader earns by swapping against it.

## THE LAWS (owner-authored, 2026-12-10)

1. **The pool is always both legs** — VAS and PMGOLD, 50/50 by value at mint.
2. ~~The founded rule is band-5%~~ — **REPEALED same day by Amendment I.**
3. ~~The minimum move is $500~~ — **DORMANT under Amendment I** (nothing ever
   stages a trade; the law stands for if trading flow is ever legalised).
4. **The founding amount is $10,000 AUD** (owner: "start amount is
   $10,000.00AUD") — minted 2026-12-10, recorded in the mint ledger.
5. **Staging-only** — no machine ever places an order; the human holds the
   submit button.
6. **The books are kept** — under Amendment I the journal is empty by law
   (a drifting pool never disposes); it exists for the day flow returns.

## AMENDMENT I — the pool never re-equalises (owner, 2026-12-10)

*"i think the reequalising shouldnot happen"* · *"its a liquidity pool, like in crypto"*

The band-5% rebalance rule — founded that same morning from the sweep — was
repealed hours later. KingCoin is an AMM: **x·y = k, 50/50 at mint, drift by
design**. The pool never sells the winner to buy the loser; the reserves just
sit, and the market ratio moves around the pool's frozen price.

**What the amendment measures (15.9y replay):**

| | never re-equalise (the law) | repealed band-5% | repealed daily |
|---|---|---|---|
| CAGR | **7.15%** | 7.25% | 7.38% gross / 6.67% net @$11 |
| maxDD | **−25.6%** | −19.6% | −19.0% |
| trades/yr | **0** | 1.0 | 87.8 (post-$500-law) |
| CGT events | **0** | ~1/yr | ~88/yr |
| final NAV per unit | **300.22 AUD** (×3.00) | 304.76 (×3.05) | — |

The honest ledger of the amendment: it costs **0.10pp/yr** of forgone harvest
gross (~$10/yr on the $10k pool — inside noise), it **beats the daily rule net
of brokerage**, and it makes the tax journal empty by law. The price is real:
**maxDD deepens −19.6% → −25.6%**, and on a gold-winning window the no-flow
pool concentrates (replay end weights: VAS 31% / PMGOLD 69%). Still half of
gold-alone's −32.6%.

**What trading flow would earn**: the gap between daily-rebalance gross
(7.38%) and no-flow (7.15%) = **+0.23pp/yr** is the maximum fee revenue the
pool could charge traders before LPs fall back to no-flow parity — at the
historical ~49%/yr turnover that's a breakeven swap fee of ~5bps; a
Uniswap-style 30bps would earn LPs well above parity. The trader Mortar
(#1 goal) swapping against the pool is the flow that turns this live —
measured paper-first.

**Deposits still mint 50/50** (new money, no disposal, no CGT). Withdrawals
burn units FIFO.

## CUSTODY — the ledger stays with the KingCoin broker (owner, 2026-12-10)

*"the leger can stay with the kingcoin broker"* — one custodian keeps the
ledger; **no node network is deployed**. Every event stays signed and
prev-hash chained (tamper-evident: anyone can verify, only the custodian
writes); the k-of-n control-node machinery stays dormant in
`kingcoin_chain.py` / `kingcoin_node.py` for the day distribution is wanted.
The honest trade, stated: a single keeper can alter the ledger — the chain
makes it evident, not impossible.

## THE BANK ARCHITECTURE — never hold AUD (owner, 2026-12-10)

*"its just never have aussy dollars"* — **Aussie dollars are a pipe, not a
store.** The pool was born never holding cash (deposits mint 50/50 instantly,
redemptions pay shares in kind, distributions via DRP, reserves are always
both legs). This law extends it to the household: income swept same/next-day
to the pool (only a minimal operating float of weeks of bills rests in AUD),
spending pays from the float, the float refills by in-kind redemption within
the 20% cap — **sell-to-pay, never sell-to-hold**. Windfalls go straight to
the pool. The price this stops paying is measured: holding AUD decays
~9.34%/yr against gold and ~4.62%/yr against the index (`dollar_theta.py`).
The one-time setup acts (bank sweep transfer, broker recurring investments,
DRP election) are human; everything after mirrors itself.

### The spending rail — the coin has a credit card (owner, 2026-12-10)

*"i think the king coin just has a crditcard"* — the card is the coin's
spending interface: **all daily spending on the card**, income straight to
the pool, and the card bill **direct-debited in full**, funded by a
redemption sized to the bill (in-kind, within the 20%/day cap). The
interest-free float (~44–55 days) means the pool stays fully invested while
spending is outstanding. Guardrails, mechanical: pay in full always (card
interest ~20% would eat the coin's entire return); the 20% cap bounds any
bill the card can force; the card is unsecured debt against a fully-backed
reserve — never the reverse.

## THE SECOND IDENTITY — KingCoin is the true measure of inflation (owner, 2026-12-10)

*"kingcoin is the true measure of inflation"* — the coin is the house's
price index and deflator. **AUD:KingCoin = 1/NAV**: at genesis 1 AUD bought
0.0100 units; today it buys 0.0033 (NAV 300.22) — the dollar lost two-thirds
of its KingCoin purchasing power in 15.9 years, **~6.7%/yr true
wealth-inflation** against the ABS CPI's claimed ~2.5–4%. Why this measure
is truer: real assets only (economy's output + monetary metal — no hedonic
adjustments, no substitution games), real closes daily, and tradeable — a
measurement you can act on. The Fisher decomposition falls out free:
7.15% pool return = real growth + currency decay, with VAS carrying
productivity and PMGOLD carrying the pure monetary decay. Scope honesty: it
deflates wealth against real assets; consumption-specific inflation sits
outside its basket — for the household's savings it is the right deflator.

## AMENDMENT II — the Redemption Protocol (owner, 2026-12-10)

*"so make an easer protical to allow the automatic selling of up to 20% of
there depossit in one day"*

A depositor may sell **up to 20% of their deposit per calendar day,
automatically** — one signature (their own), no quorum, no broker step at the
ledger level. Engine: `kingcoin_protocol.py`; journal:
`data/house_bank/redemptions.jsonl`.

**The mechanism (why "automatic" is safe):**
- Redemption is an **LP exit, not a sale**: units burn, reserves leave
  **pro-rata in kind** — the redeemer receives VAS + PMGOLD shares. The pool
  never sells anything, so **Amendment I stays intact** and the pool's CGT
  journal stays empty by law.
- The pool's price is mathematically unchanged by any redemption: pro-rata
  exit keeps y/x constant; the invariant shrinks exactly as
  **k′ = k·(1−f)²** (verified k_check = 1.000000000 on the founding pool).
- **The cap is the safety**: 20% of deposit per day bounds the drain — worst
  case a depositor is fully out in 5 days, never in one. The 20% cap is
  precisely what makes one-signature (automatic) redemption safe to stand.
- **Floor**: the standing $500 minimum move applies. **Rollover**: unused
  allowance does not carry to the next day.
- The redeemer's CGT event is on **their units at their cost basis** — the
  pool's books are untouched by any exit.

**Worked example on the founding pool** ($10,000 deposit, 32.8127 units):
a full daily redemption of $2,000 burns 6.562541 units at NAV 304.76 and pays
8.8778 VAS + 17.5840 PMGOLD shares in kind; reserves fall to 35.5114 VAS +
70.3358 PMGOLD; 26.2502 units remain outstanding; k: 3902.69 → 2497.72,
exactly (1−f)² of before; pool price 1.9807 before and after.

## The founding (measured, not assumed)

Genesis 2011-01-05 at NAV 100 AUD; 4,034 sessions of real closes to
2026-12-09. The founding sweep replayed ten rebalance rules over the whole
history with honest fixed-$ brokerage per side and a FIFO lot book:

| rule | CAGR% | maxDD% | trades/yr | turn%/yr | net@ $5 | net@ $11 | %sold >365d |
|---|---|---|---|---|---|---|---|
| daily | 7.38 | −19.0 | 253.1 | 68.1 | 6.45 | **5.14** | 88.1% |
| band-2% | 7.28 | −19.0 | 5.8 | 13.3 | 7.26 | 7.23 | 86.8% |
| **band-5%** | **7.25** | **−19.6** | **1.0** | **5.3** | **7.24** | **7.24** | **82.9%** |
| band-10% | 7.25 | −20.3 | 0.25 | 2.7 | 7.25 | 7.24 | 70.0% |
| band-20% | 7.27 | −19.9 | 0.06 | 1.3 | 7.27 | 7.27 | 100% |
| period-week | 7.36 | −19.1 | 52.2 | 30.7 | 7.18 | 6.95 | 90.8% |
| period-month | 7.27 | −19.4 | 12.0 | 14.4 | 7.23 | 7.18 | 91.5% |
| period-quarter | 7.25 | −19.2 | 3.5 | 7.5 | 7.25 | 7.23 | 86.7% |
| period-year | 7.04 | −19.3 | 0.9 | 3.2 | 7.04 | 7.03 | 83.3% |

**Founding law: best net CAGR at $11/side among rules trading ≥ 1×/yr →
band-5%.** The discovery that founded the coin: the daily rule's famous
+0.73%/yr harvest is **eaten alive by retail brokerage at household scale**
(−2.24pp/yr at $11/side) — while band-5% keeps 98% of the harvest trading
once a year, avg $5,302 on a 100k pool. Under the owner's $500 minimum-move
law the daily rule recovers to 6.67% net (its tiniest trades skipped) — band-5%
still wins.

## The coin's numbers (2026-12-09 session)

- NAV: **100 → 304.76 AUD** (×3.05 over 15.9 yrs), CAGR 7.25% net, maxDD −19.6%
- 100k AUD buys 328.13 units; 16 rebalances in 16 years; last trade
  2025-10-14 buy VAS / sell PMGOLD $17,692
- Backfill weights now: VAS 53.5% / PMGOLD 46.5% — drift +3.5pp, inside the
  band, **no rebalance due**
- 82.9% of sold units cleared 365 days (CGT-discount-eligible, FIFO)

## THE LIVE POOL (the real money)

| | |
|---|---|
| Founding deposit | **$10,000.00 AUD on 2026-12-10** |
| Minted | 32.8127 KingCoin units at NAV 304.76 |
| Bought | 44.3892 VAS @ 112.64 + 87.9198 PMGOLD @ 56.87 (2026-12-09 closes, 50/50) |
| Venue fit | IBKR Australia tiered: 0.08% min $5.00 (+GST → $5.50/side). Band-5% costs ~$11/yr ≈ 0.11% of pool — the harvest survives untouched |
| Execution | staging-only; the human places; the coin never submits |

At $10,000 the $500 minimum-move law ≈ the 5pp band exactly (5pp × $10k =
$500): on this pool the two laws are the same constraint, which is honest
symmetry, not a coincidence to hide.

## The honesty (what the coin does NOT claim)

- **It loses to pure gold.** PMGOLD alone beat the bank by 1.96%/yr over the
  window (×4.15 vs ×3.05). The coin buys the drawdown halving (−19.6% vs
  −32.6%) and the end of leg-picking — that is the product, priced honestly.
- **RAW closes, no distributions reinvested** — VAS distributions are the
  holder's cash, not this NAV.
- **CGT is real.** Every rebalance is a disposal in a live account; the FIFO
  journal (`hb_tax_events.csv`) is bookkeeping, not tax advice — the owner's
  accountant owns that line.
- **The backfill is evidence, not history.** The coin's 2011→2026 NAV is a
  replay proving the structure; the live pool's own history starts 2026-12-10.

## The mint ledger

`data/house_bank/mint_ledger.jsonl` — append-only: genesis (2011-01-05,
1,000 units at NAV 100), deposit (2026-12-10, $10,000 → 32.8127 units),
christening (2026-12-10, KingCoin).

## Replay

```
python C:/Users/aaron/mortar/house_bank_coin.py
```

Live lens: `GET /agent/bank` on the Omni agent server (:8760) — NAV, live
pool value, drift, band status, the staged next trade. The morning briefing
card leads with the live pool.
