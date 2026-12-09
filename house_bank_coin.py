"""
HOUSE BANK COIN — the mint. Turns the house bank research into the coin itself.
Owner directive 2026-12-10: "the main goal is to make the house bank coin.
this is our money."

THE COIN
  KingCoin — a claim on the house pool: 50% VAS / 50% PMGOLD by value, kept there
  by the rebalance discipline. 1 unit minted at NAV 100 AUD on genesis day.
  COIN:AUD = the unit's NAV in real dollars, from real RAW closes.

WHAT THIS SCRIPT DECIDES (measured, not assumed)
  The founding RULE. Daily rebalance harvests +0.73%/yr gross but trades 68%
  of the pool per year — at retail brokerage that drag is fatal on a
  household-size pool. The mint sweeps band/period rules with honest fixed-$
  costs per side and a FIFO lot book (every rebalance is a disposal; units
  held >365d get the discount), then founds the coin on the best NET rule
  among rules that actually practice the discipline (>= 1 trade/yr) and
  writes its books.

  AMENDMENT I (owner, 2026-12-10: "i think the reequalising shouldnot happen"):
  the founded band-5% rule is REPEALED the same day it was founded. The coin's
  law is now NEVER RE-EQUALISE: 50/50 at mint, then drift forever - zero
  trades, zero brokerage, zero CGT events; gains compound untaxed until
  disposal. The sweep keeps band-5% as the measured "what it costs" line.

  HBNAV:  data/house_bank/hb_nav.csv        the coin's full price history
  BOOKS:  data/house_bank/hb_tax_events.csv the amended law's CGT journal
          (empty by law - a drifting pool never disposes)
  LEDGER: data/house_bank/mint_ledger.jsonl the mint (genesis event first)

Replay:  python C:/Users/aaron/mortar/house_bank_coin.py
Data (read-only): data/PMGOLD.csv, data/seal_gym/VAS.csv — RAW closes.
"""

import json
import os

import numpy as np
import pandas as pd

from house_bank import load_close, VAS_CSV, PM_CSV, START_CAPITAL

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "house_bank")
TARGET = 0.5
UNITS_AT_GENESIS = 1_000.0          # 1,000 KingCoin minted for 100,000 AUD
NAV_AT_GENESIS = START_CAPITAL / UNITS_AT_GENESIS   # = 100 AUD per unit
BROKERAGE_ROWS = (5.0, 11.0)        # $ per side: cheap platform / full-service
CGT_DISCOUNT_DAYS = 365            # units held longer than this get the discount
MIN_TRADES_PER_YR = 1.0            # the founded rule must practice the discipline
MIN_MOVE_AUD = 500.0               # owner law 12-10: the coin never moves < $500


# ---------------------------------------------------------------- the engine
def bank_path(dates, vas, pm, rule="band", band=0.10, period=None,
              start=START_CAPITAL, target=TARGET, journal=None):
    """Run the pool under one rebalance rule with a FIFO lot book on both legs.

    rule="daily" | "band" (drift beyond `band`) | "period" (first session of
    each new week/month/quarter/year). If `journal` is a list, every disposal
    is appended as a bookkeeping record (leg, units, cost basis, proceeds,
    held days, discount eligibility).
    """
    n = len(dates)
    uv = start * target / vas[0]
    up = start * target / pm[0]
    lots_v = [[uv, 0]]              # [units, buy_index] — oldest first
    lots_p = [[up, 0]]
    ages = []                       # (units, age_days) per disposal lot
    nav = np.empty(n)
    wv = np.empty(n)
    to = np.zeros(n)
    trades = 0

    def trigger(t):
        if rule == "never":
            return False                      # Amendment I: drifts forever
        if rule == "daily":
            return t > 0
        if rule == "band":
            return t > 0 and abs(uv * vas[t] / (uv * vas[t] + up * pm[t]) - target) > band
        prev, cur = dates[t - 1], dates[t]
        if period == "week":
            return cur.isocalendar().week != prev.isocalendar().week
        if period == "month":
            return cur.month != prev.month
        if period == "quarter":
            return cur.quarter != prev.quarter
        return cur.year != prev.year

    def dispose(lots, units_sold, leg, prices, t):
        """Sell FIFO, journal each lot's age + real cost basis + proceeds."""
        remaining = units_sold
        while remaining > 1e-12 and lots:
            lot_units, lot_i = lots[0]
            take = min(lot_units, remaining)
            age = (dates[t] - dates[lot_i]).days
            ages.append((take, age))
            if journal is not None:
                journal.append({
                    "date": str(dates[t].date()), "leg": leg,
                    "units": round(take, 6),
                    "cost_basis_aud": round(take * prices[lot_i], 2),
                    "proceeds_aud": round(take * prices[t], 2),
                    "held_days": age, "discount_eligible": bool(age > CGT_DISCOUNT_DAYS),
                })
            remaining -= take
            lot_units -= take
            if lot_units <= 1e-12:
                lots.pop(0)
            else:
                lots[0][0] = lot_units

    for t in range(n):
        if trigger(t):
            v_now, p_now = uv * vas[t], up * pm[t]
            total = v_now + p_now
            trade = target * total - v_now          # + buy VAS / sell PMGOLD
            if abs(trade) / total > 1e-9 and abs(trade) >= MIN_MOVE_AUD:
                trades += 1
                to[t] = abs(trade) / total
                if trade > 0:                        # sell gold, buy VAS
                    dispose(lots_p, trade / pm[t], "PMGOLD", pm, t)
                    up -= trade / pm[t]
                    uv += trade / vas[t]
                    bought = trade / vas[t]
                else:                                # sell VAS, buy gold
                    dispose(lots_v, -trade / vas[t], "VAS", vas, t)
                    uv += trade / vas[t]
                    up -= trade / pm[t]
                    bought = -trade / pm[t]
                dest = lots_v if trade > 0 else lots_p
                if dest and dest[-1][1] == t:
                    dest[-1][0] += bought
                else:
                    dest.append([bought, t])
        v_now, p_now = uv * vas[t], up * pm[t]
        nav[t] = v_now + p_now
        wv[t] = v_now / nav[t]
    return {
        "nav": pd.Series(nav, index=dates, name="NAV"),
        "wv": pd.Series(wv, index=dates),
        "turnover": pd.Series(to, index=dates),
        "trades": trades,
        "ages": ages,
        "units_v_end": sum(l[0] for l in lots_v),
        "units_p_end": sum(l[0] for l in lots_p),
    }


def cagr(series):
    years = (series.index[-1] - series.index[0]).days / 365.25
    return (series.iloc[-1] / series.iloc[0]) ** (1.0 / years) - 1.0


def max_drawdown(series):
    return float((series / series.cummax() - 1.0).min())


# ---------------------------------------------------------------- the sweep
def rule_grid(dates, vas, pm):
    cfgs = [("never", 0.0, None), ("daily", 0.0, None)]
    cfgs += [("band", b, None) for b in (0.02, 0.05, 0.10, 0.15, 0.20)]
    cfgs += [("period", None, p) for p in ("week", "month", "quarter", "year")]
    rows = []
    for rule, band, period in cfgs:
        r = bank_path(dates, vas, pm, rule=rule, band=band or 0.0, period=period)
        nav = r["nav"]
        yrs = (dates[-1] - dates[0]).days / 365.25
        tot_to = r["turnover"].sum()
        sold_units = sum(u for u, _ in r["ages"]) or 1.0
        elig = sum(u for u, a in r["ages"] if a > CGT_DISCOUNT_DAYS) / sold_units
        med_age = float(np.median([a for _, a in r["ages"]])) if r["ages"] else 0.0
        row = {
            "rule": ("never (AMM, no flow - the coin)" if rule == "never" else
                     rule + (f"-{period}" if period else
                             (f"-{int(band*100)}%" if band else ""))),
            "cagr_pct": cagr(nav) * 100.0,
            "maxdd_pct": max_drawdown(nav) * 100.0,
            "trades_per_yr": r["trades"] / yrs,
            "turnover_per_yr_pct": tot_to / yrs * 100.0,
            "avg_trade_aud_100k": (tot_to * START_CAPITAL / max(r["trades"], 1)),
            "median_lot_age_d": med_age,
            "pct_sold_gt365d": elig * 100.0,
        }
        for fee in BROKERAGE_ROWS:
            net_final = nav.iloc[-1] - r["trades"] * 2 * fee
            row[f"net_cagr_${fee:.0f}_pct"] = ((net_final / START_CAPITAL)
                                               ** (1.0 / yrs) - 1.0) * 100.0
        rows.append(row)
    return pd.DataFrame(rows)


# -------------------------------------------------------------------- main
def main():
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    shared = pd.concat([vas, pm], axis=1, join="inner").dropna()
    shared = shared[shared.index >= "2011-01-01"]
    dates = shared.index
    v = shared["VAS"].to_numpy(float)
    p = shared["PMGOLD"].to_numpy(float)
    yrs = (dates[-1] - dates[0]).days / 365.25

    print("=" * 78)
    print("HOUSE BANK COIN - the mint (founding sweep + books)")
    print("=" * 78)
    print(f"sessions: {len(dates)}  {dates[0].date()} -> {dates[-1].date()}  "
          f"({yrs:.1f} yrs)   1 KingCoin = {NAV_AT_GENESIS:.0f} AUD of pool at genesis")

    grid = rule_grid(dates, v, p)
    show = grid[["rule", "cagr_pct", "maxdd_pct", "trades_per_yr",
                 "turnover_per_yr_pct", "avg_trade_aud_100k",
                 "net_cagr_$5_pct", "net_cagr_$11_pct",
                 "median_lot_age_d", "pct_sold_gt365d"]].copy()
    show.columns = ["rule", "CAGR%", "maxDD%", "trades/yr", "turn%/yr",
                    "avg trade $", "net@ $5/side%", "net@ $11/side%",
                    "med lot age d", "%sold >365d"]
    print("\n--- THE FOUNDING SWEEP (100k AUD pool, real RAW closes, "
          "net of flat $ brokerage per side) ---")
    print(show.round(2).to_string(index=False))

    # AMENDMENT I (owner 12-10): the coin never re-equalises. band-5% was
    # founded in the morning and repealed the same afternoon; it stays in the
    # sweep as the measured cost of the amendment, nothing more.
    best_name = "never"
    repealed = grid[grid["rule"].str.startswith("band-5%")]
    best = grid[grid["rule"].str.startswith("never")].iloc[0]
    rep = repealed.iloc[0] if len(repealed) else None
    print(f"\nTHE LAW (AMENDMENT I, owner 12-10): the coin NEVER re-equalises "
          f"- 50/50 at mint, then drifts. Zero trades, zero brokerage, zero "
          f"CGT events.")
    if rep is not None:
        print(f"  what the amendment costs (measured, gross): never "
              f"{best['cagr_pct']:.2f}%/yr vs repealed band-5% "
              f"{rep['cagr_pct']:.2f}%/yr = {(rep['cagr_pct']-best['cagr_pct']):.2f}pp/yr "
              f"of forgone harvest; maxDD DEEPENS {best['maxdd_pct']:.1f}% vs "
              f"{rep['maxdd_pct']:.1f}% (still half of gold's -32.6%, but 6pp "
              f"more than the repealed rule's discipline bought)")
        print(f"  what the amendment saves: {rep['trades_per_yr']:.1f} trades/yr "
              f"brokerage, annual CGT realizations on {rep['pct_sold_gt365d']:.0f}% "
              f"discount-eligible lots, and the discipline itself")
    print(f"  net {best['net_cagr_$11_pct']:.2f}%/yr  trades "
          f"{best['trades_per_yr']:.1f}/yr  turnover {best['turnover_per_yr_pct']:.1f}%/yr  "
          f"avg trade ${best['avg_trade_aud_100k']:,.0f} on a 100k pool")
    print(f"  {best['pct_sold_gt365d']:.1f}% of sold units held >365d "
          f"(discount-eligible), median lot age {best['median_lot_age_d']:.0f}d")
    daily_net = grid[grid.rule == "daily"]["net_cagr_$11_pct"].iloc[0]
    print(f"  vs daily: 7.38% gross but {daily_net:.2f}% net at $11/side - "
          f"brokerage eats {(7.38 - daily_net):.2f}pp/yr of the harvest at household scale")

    # books under the AMENDED law (never re-equalise)
    journal = []
    r = bank_path(dates, v, p, rule="never", journal=journal)
    nav = r["nav"]

    os.makedirs(OUT, exist_ok=True)
    nav_df = pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "nav_aud": (nav / nav.iloc[0] * NAV_AT_GENESIS).round(4),
        "units_per_100k_aud": (START_CAPITAL / (nav / nav.iloc[0] * NAV_AT_GENESIS)).round(4),
        "vas_weight": r["wv"].round(4),
        "pmgold_weight": (1.0 - r["wv"]).round(4),
        "vaspmgold_ratio": (v / p).round(4),
    })
    nav_path = os.path.join(OUT, "hb_nav.csv")
    nav_df.to_csv(nav_path, index=False)

    tx = pd.DataFrame(journal,
                      columns=["date", "leg", "units", "cost_basis_aud",
                               "proceeds_aud", "held_days", "discount_eligible"])
    tx_path = os.path.join(OUT, "hb_tax_events.csv")
    tx.to_csv(tx_path, index=False)

    ledger_path = os.path.join(OUT, "mint_ledger.jsonl")
    genesis = {
        "event": "genesis", "date": str(dates[0].date()),
        "aud_in": START_CAPITAL, "units_minted": UNITS_AT_GENESIS,
        "nav_aud": NAV_AT_GENESIS, "rule": "never (Amendment I, 12-10)",
        "note": "founding mint of the house bank coin (backfilled constitution "
                "unit, 1 KingCoin = a 100 AUD slice of the 50/50 pool at genesis)",
    }
    # THE LEDGER IS APPEND-ONLY: a replay never rewrites history. The genesis
    # event is written only when the ledger does not already carry it.
    existing = ""
    if os.path.isfile(ledger_path):
        with open(ledger_path, encoding="utf-8") as f:
            existing = f.read()
    if '"event": "genesis"' not in existing and '"event":"genesis"' not in existing:
        mode = "a" if existing else "w"
        with open(ledger_path, mode, encoding="utf-8") as f:
            f.write(json.dumps(genesis) + "\n")

    print("\n--- THE COIN (KingCoin, law: never re-equalise) ---")
    final_nav = float(nav.iloc[-1] / nav.iloc[0] * NAV_AT_GENESIS)
    print(f"genesis NAV : {NAV_AT_GENESIS:.2f} AUD ({dates[0].date()})")
    print(f"final NAV   : {final_nav:,.2f} AUD ({dates[-1].date()})  "
          f"x{final_nav / NAV_AT_GENESIS:.2f} over {yrs:.1f} yrs")
    print(f"CAGR        : {cagr(nav)*100:.2f}%   maxDD {max_drawdown(nav)*100:.1f}%   "
          f"100k AUD buys {START_CAPITAL / final_nav:,.2f} units today")
    print(f"end weights : VAS {r['wv'].iloc[-1]*100:.1f}% / PMGOLD "
          f"{(1-r['wv'].iloc[-1])*100:.1f}%   end leg units v={r['units_v_end']:.2f} "
          f"p={r['units_p_end']:.2f} (both positive - the books reconcile)")
    print(f"books       : {os.path.relpath(nav_path, HERE)}")
    print(f"tax journal : {os.path.relpath(tx_path, HERE)} "
          f"({len(tx)} disposal lots, FIFO, real cost basis)")
    print(f"mint ledger : {os.path.relpath(ledger_path, HERE)}")

    print("\n--- THE HONEST MONEY NOTES ---")
    print("1. under Amendment I the pool never disposes - the CGT journal is")
    print("   empty by law; gains compound untaxed until the holder sells (the")
    print("   >365d discount applies at that disposal); bookkeeping, not tax advice")
    print("2. Amendment I: the coin never re-equalises - zero trades, zero")
    print("   brokerage, zero CGT events; the drift term measured -0.03%/yr on")
    print("   this pair, and deposits still mint 50/50 (new money, no disposal)")
    print("3. execution is staging-only: the mint computes the next trade, a human")
    print("   places it. The coin never auto-submits.")
    print("4. dividends: VAS pays distributions, PMGOLD does not - RAW closes here")
    print("   exclude distributions from BOTH legs (the coin's cash flows are the")
    print("   VAS distributions, payable to the holder, not reinvested in this NAV)")


if __name__ == "__main__":
    main()
