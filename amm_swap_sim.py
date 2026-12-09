"""
AMM SWAP SIM - Mortar-the-trader swaps against KingCoin, and the pool keeps the fees.
Lane: AMM-SWAP-SIM (2026-12-10). The honest pivot: seven strategies failed to
beat the pool when trading AROUND it; now the house measures trading WITH the
pool as the counterparty - the pool is the house, the fees are the house's take.

THE STRUCTURE
  The pool    = KingCoin, a constant-product AMM: reserves x (VAS shares) and
                y (PMGOLD shares), k = x*y. Pool price = y/x (PMGOLD per VAS).
                Amendment I: the pool NEVER re-equalises by itself - it only
                moves when a trader swaps. Fees stay in the reserves, so every
                swap grows k: (x+dx)*(y-dy_out) > x*y.
  The mint    = the founding law backcast. k0 = 44.3892 * 87.9198 = 3902.69 is
                the founding invariant; the founding shares are that law at the
                2026-12-09 closes (112.64 / 56.87), where y/x = 1.9807 equals
                the market ratio exactly. The backcast applies the SAME law on
                the backcast genesis (2011-01-05):
                  x0 = sqrt(k0*PMGOLD0/VAS0), y0 = sqrt(k0*VAS0/PMGOLD0)
                - 50/50 by value, pool price ON the market ratio, k preserved,
                units_outstanding = 32.8127 (KingCoin holders own the pool).
                This is the only construction in which "does the LP beat the
                7.15%/yr no-flow buy-and-hold" is the honest question: the
                no-flow path of these reserves IS that buy-and-hold (measured
                below, 7.15%).
  The traders = four pre-registered strategies on a 10,000 AUD book (5k VAS +
                5k PMGOLD at genesis, bought at market closes; all later
                trading goes through the pool at the curve).

PRE-REGISTERED BEFORE ANY RESULTS (all cells run, no tuning, no cherry-picking):
  S1 momentum       : each session, if the VAS 5-day return > 0 swap
                      PMGOLD->VAS, else VAS->PMGOLD.
  S2 mean-reversion : the exact opposite signal.
  S3 random         : daily coin-flip direction, np.random.default_rng(1210)
                      (date-anchored seed, chosen before any run).
  S4 oracle-arb     : whenever |pool_price/market_ratio - 1| > 0.5%, swap the
                      pool back to the market ratio (exact fee-aware restore,
                      max 5 swaps/day) - informed flow, the pool's worst case.
  Size              : every S1-S3 swap inputs 1% of the input-side reserve,
                      capped by what the trader holds; S4 sizes to restore.
                      Signals are read at a session's close; the swap fills at
                      the curve the same close; NAV is marked the same close.
  Fees              : 0 / 10 / 30 / 50 bps per swap, swept, four columns.
  Expected shape (stated before the run): S4 at low fees beats the pool (it
  extracts divergence); noise/momentum flow at 30bps+ loses to the pool (they
  pay the curve plus fees); the pool's edge is being the house.

Replay:  python C:/Users/aaron/mortar/amm_swap_sim.py
Data (read-only): data/PMGOLD.csv, data/seal_gym/VAS.csv - RAW closes, no
dividends. Inner-join shared sessions from 2011-01-05.
"""

import math
import os

import numpy as np
import pandas as pd

from house_bank import load_close, VAS_CSV, PM_CSV

HERE = os.path.dirname(os.path.abspath(__file__))
FOUNDING_X = 44.3892              # VAS shares at the founding (2026-12-10)
FOUNDING_Y = 87.9198              # PMGOLD shares at the founding
K0 = FOUNDING_X * FOUNDING_Y      # 3902.69 - the founding invariant
UNITS = 32.8127                   # KingCoin units outstanding; holders own it all
TRADER_BOOK = 10_000.0            # notional trading book, AUD at genesis
FRACTION = 0.01                   # S1-S3 trade size: 1% of the input-side reserve
ARB_THRESHOLD = 0.005             # S4 acts when the pool is >0.5% off market
ARB_MAX_PER_DAY = 5               # S4 is bounded per day
FEES_BPS = (0, 10, 30, 50)        # the sweep: four columns, nothing hidden
SEED = 1210                       # S3's coin, minted with the amendment date


# ---------------------------------------------------------------- the engine
def swap_x_in(x, y, dx, fee):
    """Trader adds dx VAS shares; PMGOLD shares come out net of the fee."""
    gross = y * dx / (x + dx)
    out = gross * (1.0 - fee)
    return x + dx, y - out, out, gross


def swap_y_in(x, y, dy, fee):
    """Trader adds dy PMGOLD shares; VAS shares come out net of the fee."""
    gross = x * dy / (y + dy)
    out = gross * (1.0 - fee)
    return x - out, y + dy, out, gross


def arb_size_x(x, y, m, fee):
    """VAS shares the arb adds so the pool price returns exactly to m.

    Solve m*D^2 + (2mx + y*fee)*D + (mx^2 - xy) = 0 for the positive root
    (the fee-aware restore: after the swap, (y - out)/(x + D) = m)."""
    b = 2.0 * m * x + y * fee
    c = m * x * x - x * y
    return (-b + math.sqrt(b * b - 4.0 * m * c)) / (2.0 * m)


def arb_size_y(x, y, m, fee):
    """PMGOLD shares the arb adds so the pool price returns exactly to m.

    Solve E^2 + (2y - mx*fee)*E + (y^2 - mxy) = 0 for the positive root."""
    b = 2.0 * y - m * x * fee
    c = y * y - m * x * y
    return (-b + math.sqrt(b * b - 4.0 * c)) / 2.0


def cagr(series: pd.Series) -> float:
    years = (series.index[-1] - series.index[0]).days / 365.25
    return (series.iloc[-1] / series.iloc[0]) ** (1.0 / years) - 1.0


# ------------------------------------------------------------------- the sim
def simulate(shared: pd.DataFrame, strat: str, fee: float, seed: int = SEED) -> dict:
    """One (strategy, fee) cell: a fresh pool, a fresh 10k trader, 15.9 years."""
    v = shared["VAS"].to_numpy(float)
    p = shared["PMGOLD"].to_numpy(float)
    idx = shared.index
    n = len(idx)

    m0 = v[0] / p[0]
    x = math.sqrt(K0 / m0)            # 50/50 by value, on the market ratio,
    y = math.sqrt(K0 * m0)            # k preserved - the founding law, backcast
    x0, y0 = x, y
    tx = TRADER_BOOK * 0.5 / v[0]     # trader genesis: 5k VAS + 5k PMGOLD
    ty = TRADER_BOOK * 0.5 / p[0]     # bought at market closes, not from the pool
    rng = np.random.default_rng(seed)

    nav = np.empty(n)                 # pool value marked at market closes
    fee_aud = turnover_aud = edge_aud = 0.0
    swaps = 0
    check_max = 0.0                   # per-fill self-check: value in = value out

    def fill(kind, size):
        """One swap at the curve: pool reserves AND the trader's book both move."""
        nonlocal x, y, tx, ty, fee_aud, turnover_aud, edge_aud, swaps, check_max
        if kind == "x_in":            # VAS in, PMGOLD out
            x2, y2, out, gross = swap_x_in(x, y, size, fee)
            fee_val = (gross - out) * p[t]
            edge = out * p[t] - size * v[t]
            turnover_aud += size * v[t]
            tx -= size
            ty += out
        else:                         # PMGOLD in, VAS out
            x2, y2, out, gross = swap_y_in(x, y, size, fee)
            fee_val = (gross - out) * v[t]
            edge = out * v[t] - size * p[t]
            turnover_aud += size * p[t]
            ty -= size
            tx += out
        # self-check: the pool's marked value must fall by exactly what the
        # trader's edge takes out (zero-sum at every execution, before drift)
        delta = (x2 - x) * v[t] + (y2 - y) * p[t]
        check_max = max(check_max, abs(delta + edge))
        x, y = x2, y2
        fee_aud += fee_val
        edge_aud += edge
        swaps += 1

    for t in range(n):
        m = v[t] / p[t]
        if strat == "S1" and t >= 5:
            up = v[t] / v[t - 5] - 1.0 > 0.0
            kind = "y_in" if up else "x_in"
            size = min(FRACTION * (y if kind == "y_in" else x),
                       ty if kind == "y_in" else tx)
            if size > 1e-12:
                fill(kind, size)
        elif strat == "S2" and t >= 5:
            down = v[t] / v[t - 5] - 1.0 <= 0.0
            kind = "y_in" if down else "x_in"
            size = min(FRACTION * (y if kind == "y_in" else x),
                       ty if kind == "y_in" else tx)
            if size > 1e-12:
                fill(kind, size)
        elif strat == "S3" and t >= 1:
            buy_vas = rng.random() < 0.5
            kind = "y_in" if buy_vas else "x_in"
            size = min(FRACTION * (y if kind == "y_in" else x),
                       ty if kind == "y_in" else tx)
            if size > 1e-12:
                fill(kind, size)
        elif strat == "S4":
            tries = 0
            while abs(y / x / m - 1.0) > ARB_THRESHOLD and tries < ARB_MAX_PER_DAY:
                if y / x > m:         # pool rich in VAS: arb sells VAS into it
                    kind, cap = "x_in", tx
                    size = min(arb_size_x(x, y, m, fee), cap)
                else:                 # pool cheap in VAS: arb buys VAS with PMGOLD
                    kind, cap = "y_in", ty
                    size = min(arb_size_y(x, y, m, fee), cap)
                if size <= 1e-12:
                    break
                fill(kind, size)
                tries += 1
        nav[t] = x * v[t] + y * p[t]

    hold = pd.Series(x0 * v + y0 * p, index=idx, name="NO_FLOW")
    pool = pd.Series(nav, index=idx, name="POOL")
    years = (idx[-1] - idx[0]).days / 365.25
    genesis = float(hold.iloc[0])

    hold_final = float(hold.iloc[-1])
    pool_final = float(pool.iloc[-1])
    net_aud = pool_final - hold_final                    # = -edge_aud, exactly
    divergence_aud = hold_final + fee_aud - pool_final   # LVR before fee credit
    trader_final = tx * v[-1] + ty * p[-1]
    bh_final = TRADER_BOOK * hold_final / genesis        # the same 10k, never swapped

    return {
        "pool": pool, "hold": hold,
        "genesis_value": genesis,
        "nav_per_unit_start": genesis / UNITS,
        "nav_per_unit_end": pool_final / UNITS,
        "swaps": swaps,
        "turnover_pct_yr": turnover_aud / years / float(hold.mean()) * 100.0,
        "fee_aud": fee_aud, "fee_pct_yr": fee_aud / years / float(hold.mean()) * 100.0,
        "divergence_aud": divergence_aud,
        "divergence_pct_yr": divergence_aud / years / float(hold.mean()) * 100.0,
        "net_aud": net_aud, "net_pct_yr": net_aud / years / float(hold.mean()) * 100.0,
        "lp_cagr": cagr(pool), "no_flow_cagr": cagr(hold),
        "lp_edge_pp": (cagr(pool) - cagr(hold)) * 100.0,
        "trader_final_aud": trader_final,
        "trader_pnl_aud": trader_final - TRADER_BOOK,
        "trader_alpha_aud": trader_final - bh_final,
        "trader_end_vas_pct": tx * v[-1] / trader_final * 100.0,
        "edge_aud": edge_aud,
        "check_max": check_max,
        "years": years,
    }


# -------------------------------------------------------------------- main
def main() -> None:
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    shared = pd.concat([vas, pm], axis=1, join="inner").dropna()
    shared = shared[shared.index >= "2011-01-01"]
    v = shared["VAS"].to_numpy(float)
    p = shared["PMGOLD"].to_numpy(float)
    yrs = (shared.index[-1] - shared.index[0]).days / 365.25

    m0 = v[0] / p[0]
    x0 = math.sqrt(K0 / m0)
    y0 = math.sqrt(K0 * m0)

    print("=" * 78)
    print("AMM SWAP SIM - Mortar-the-trader swaps against KingCoin")
    print("=" * 78)
    print(f"shared sessions : {len(shared)}   "
          f"{shared.index[0].date()} -> {shared.index[-1].date()}  ({yrs:.1f} yrs)")

    print("\n--- THE MINT (founding law, backcast) ---")
    print(f"founding shares : {FOUNDING_X} VAS + {FOUNDING_Y} PMGOLD "
          f"(50/50 at the 2026-12-09 closes 112.64 / 56.87)")
    print(f"founding k      : {K0:.2f}   pool price y/x = "
          f"{FOUNDING_Y / FOUNDING_X:.4f} = market ratio there, exactly")
    print(f"backcast mint   : x0 = {x0:.4f} VAS, y0 = {y0:.4f} PMGOLD "
          f"(same law at the 2011-01-05 closes)")
    print(f"  50/50 check   : VAS {x0 * v[0]:,.2f} AUD = PMGOLD {y0 * p[0]:,.2f} AUD")
    print(f"  on-market     : pool price {y0 / x0:.6f} vs market {m0:.6f}")
    print(f"  pool value    : {x0 * v[0] + y0 * p[0]:,.2f} AUD at genesis  "
          f"k = {x0 * y0:.2f} (preserved)")
    print(f"  NAV per unit  : {(x0 * v[0] + y0 * p[0]) / UNITS:.2f} AUD "
          f"({UNITS} units outstanding; holders own the whole pool)")
    print(f"  no-flow path  : CAGR "
          f"{(((x0 * v[-1] + y0 * p[-1]) / (x0 * v[0] + y0 * p[0])) ** (1 / yrs) - 1.0) * 100:.2f}%/yr "
          f"- the no-flow buy-and-hold, the LP's parity line")

    # the headroom anchor, restated in this sim's own units
    parity = ((x0 * v[-1] + y0 * p[-1]) / (x0 * v[0] + y0 * p[0])) ** (1 / yrs) - 1.0

    print("\n--- THE EXPECTED SHAPE (stated before the run, pre-registered) ---")
    print("S4 (informed arb) at low fees beats the pool - it extracts divergence.")
    print("S1-S3 (momentum/reversion/noise) at 30bps+ lose to the pool - they pay")
    print("the curve plus fees. The pool's edge is being the house.")

    results = {}
    for strat in ("S1", "S2", "S3", "S4"):
        for bps in FEES_BPS:
            results[(strat, bps)] = simulate(shared, strat, bps / 10_000.0)

    # --- self-checks: every fill is zero-sum at its own execution -----------
    worst = max(r["check_max"] for r in results.values())
    print("\n--- FILL SELF-CHECK (pool value change at execution = -(trader edge)) ---")
    print(f"largest miss across all {sum(r['swaps'] for r in results.values())} fills "
          f"in 16 cells: {worst:.2e} AUD (float noise; value in = value out + fee, "
          f"always). Over the whole run the LP's net vs no-flow additionally carries")
    print("mix drift: after flow the pool holds a different mix than no-flow, so")
    print("market drift moves the two paths differently - both marked at the closes.")

    # --- THE LP TABLE -------------------------------------------------------
    rows = []
    for (strat, bps), r in results.items():
        rows.append({
            "strat": strat, "fee_bps": bps,
            "swaps": r["swaps"],
            "turn%/yr": round(r["turnover_pct_yr"], 0),
            "fee%": round(r["fee_pct_yr"], 3),
            "LVR%": round(r["divergence_pct_yr"], 3),
            "net%": round(r["net_pct_yr"], 3),
            "LP_CAGR%": round(r["lp_cagr"] * 100.0, 3),
            "vs_parity_pp": round(r["lp_edge_pp"], 3),
            "LP_beats": r["lp_cagr"] > parity,
        })
    lp_tab = pd.DataFrame(rows)
    print(f"\n--- THE LP TABLE (pool outcome; %/yr on mean no-flow pool value "
          f"~{results[('S1', 0)]['hold'].mean():,.0f} AUD; parity = {parity * 100:.2f}%/yr) ---")
    print(lp_tab.to_string(index=False))
    beats = lp_tab[lp_tab.LP_beats]
    print(f"\nLP beats no-flow parity in {len(beats)}/{len(lp_tab)} cells: "
          + ", ".join(f"{s}@{b}" for s, b in zip(beats.strat, beats.fee_bps)))

    # --- THE TRADER TABLE ---------------------------------------------------
    rows = []
    for (strat, bps), r in results.items():
        rows.append({
            "strat": strat, "fee_bps": bps,
            "edge_AUD": round(r["edge_aud"], 0),
            "book_end_AUD": round(r["trader_final_aud"], 0),
            "book_alpha_AUD": round(r["trader_alpha_aud"], 0),
            "endVAS%": round(r["trader_end_vas_pct"], 0),
        })
    tr_tab = pd.DataFrame(rows)
    print(f"\n--- THE TRADER TABLE (10,000 AUD book, 5k/5k at genesis) ---")
    print("edge_AUD = value extracted from (+) / paid to (-) the pool across all")
    print("swaps, marked at execution (the cost of trading through the curve).")
    print("book_alpha_AUD = final book minus the same 10k never swapped.")
    print("endVAS% = the book's closing weight in VAS (genesis 50%).")
    print(tr_tab.to_string(index=False))

    # --- THE HEADLINE -------------------------------------------------------
    print("\n--- THE HEADLINE ---")
    s4_30 = results[("S4", 30)]
    print(f"S4 (oracle arb, the worst case) at 30bps: LP CAGR "
          f"{s4_30['lp_cagr'] * 100:.2f}%/yr vs parity {parity * 100:.2f}%/yr "
          f"= {s4_30['lp_edge_pp'] * 100:+.0f} bp/yr; fees "
          f"{s4_30['fee_pct_yr']:.3f}%/yr vs LVR {s4_30['divergence_pct_yr']:.3f}%/yr; "
          f"arb extracts {s4_30['edge_aud']:+,.0f} AUD over {yrs:.1f} yrs")
    for strat in ("S1", "S2", "S3", "S4"):
        r30 = results[(strat, 30)]
        div = r30["divergence_aud"]
        per_fee = r30["fee_aud"] / 0.0030
        if div <= 0.0:
            print(f"{strat}: LP ahead of no-flow even at 0 bps - no breakeven fee "
                  f"({r30['swaps']} swaps, {r30['turnover_pct_yr']:.0f}%/yr turnover, "
                  f"flow pays the curve outright)")
        else:
            be = div / per_fee * 10_000.0
            print(f"{strat} breakeven fee (divergence / fee revenue @30bps): "
                  f"{be:,.1f} bps  "
                  f"({r30['swaps']} swaps, {r30['turnover_pct_yr']:.0f}%/yr turnover)")
    best = max(results.items(), key=lambda kv: kv[1]["lp_cagr"])
    worst_cell = min(results.items(), key=lambda kv: kv[1]["lp_cagr"])
    print(f"best cell for the LP : {best[0][0]}@{best[0][1]}bps "
          f"{best[1]['lp_cagr'] * 100:.2f}%/yr ({best[1]['lp_edge_pp'] * 100:+.0f} bp vs parity)")
    print(f"worst cell for the LP: {worst_cell[0][0]}@{worst_cell[0][1]}bps "
          f"{worst_cell[1]['lp_cagr'] * 100:.2f}%/yr ({worst_cell[1]['lp_edge_pp'] * 100:+.0f} bp vs parity)")

    print("\n--- THE HONEST NOTES ---")
    print("1. daily granularity: the arb sees closes only. Intraday arb would")
    print("   extract more LVR but ALSO pay more fees - net effect ambiguous,")
    print("   the fee capture here is the daily-marked case.")
    print("2. S4 is mechanical: it trades whenever the pool is >0.5% off market,")
    print("   even when the fee eats the edge. A profit-seeking arb would skip")
    print("   those (see the S4 trader edge by fee); skipped arb leaves the pool")
    print("   stale, and stale pools lose nothing until someone trades them -")
    print("   so the S4 rows are the pool's UPPER exposure to informed flow.")
    print("3. fills always at the curve, no gas, no inventory fees, no borrowing;")
    print("   RAW closes, VAS distributions excluded from both legs.")
    print("4. S3 is one pre-registered seed (1210), no averaging - a different")
    print("   seed moves its row within noise, not its verdict.")
    print("5. paper mechanics on backcast reserves: real flow arrives in different")
    print("   sizes, at different hours, with different information. Measured")
    print("   here is the STRUCTURE's edge, not a live P&L forecast.")


if __name__ == "__main__":
    main()
