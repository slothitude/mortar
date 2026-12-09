"""
HOUSE BANK — the founding backtest of the household's liquidity pool.
Lane: HOUSE-BANK (owner-directed design, 2026-12).

THE STRUCTURE
  The pool        = VAS : PMGOLD — the household's wealth held as BOTH sides.
  The exchange    = VASPMGOLD, the ratio coin (VAS close / PMGOLD close).
  The LP share    = COIN:AUD, sqrt(VAS * PMGOLD) — the unrebalanced 50/50 composite.

THE FOUNDING QUESTION
  Does the daily rebalance harvest (Shannon's demon) beat the legs and the
  unrebalanced composite on 15 years of real RAW closes — or does the pair's
  trend make the pool a losing structure?

FOUR STRATEGIES, all 100,000 AUD at genesis, all on shared sessions:
  HOLD_VAS     100% VAS buy-and-hold          (the equities leg)
  HOLD_PMGOLD  100% PMGOLD buy-and-hold       (the gold leg)
  COMPOSITE    50/50 at genesis, never touched (COIN:AUD, drifts with the ratio)
  THE BANK     50/50 by value, rebalanced DAILY (the pool's discipline)

Replay:  python C:/Users/aaron/mortar/house_bank.py
Data (read-only): data/PMGOLD.csv, data/seal_gym/VAS.csv — RAW closes, no dividends.
"""

import math
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
VAS_CSV = os.path.join(HERE, "data", "seal_gym", "VAS.csv")
PM_CSV = os.path.join(HERE, "data", "PMGOLD.csv")
START_CAPITAL = 100_000.0
TARGET = 0.5


def load_close(path: str, name: str) -> pd.Series:
    df = pd.read_csv(path)
    dates = pd.to_datetime(df["Date"].astype(str), format="%Y%m%d")
    s = pd.Series(df["Close"].astype(float).values, index=dates, name=name)
    return s[~s.index.duplicated(keep="last")].sort_index()


def cagr(series: pd.Series) -> float:
    years = (series.index[-1] - series.index[0]).days / 365.25
    return (series.iloc[-1] / series.iloc[0]) ** (1.0 / years) - 1.0


def max_drawdown(series: pd.Series) -> float:
    dd = series / series.cummax() - 1.0
    return float(dd.min())


def ann_vol(returns: pd.Series) -> float:
    return float(returns.std(ddof=0) * math.sqrt(252))


def window_metrics(series: pd.Series) -> dict:
    ret = series.pct_change().dropna()
    return {
        "final": float(series.iloc[-1]),
        "cagr": cagr(series),
        "maxdd": max_drawdown(series),
        "vol": ann_vol(ret),
    }


def simulate(shared: pd.DataFrame) -> dict:
    vas = shared["VAS"].to_numpy(float)
    pm = shared["PMGOLD"].to_numpy(float)
    idx = shared.index
    n = len(shared)

    # --- HOLD_VAS / HOLD_PMGOLD -------------------------------------------
    hold_vas = pd.Series(START_CAPITAL * vas / vas[0], index=idx, name="HOLD_VAS")
    hold_pm = pd.Series(START_CAPITAL * pm / pm[0], index=idx, name="HOLD_PMGOLD")

    # --- COMPOSITE: COIN:AUD = sqrt(VAS*PMGOLD), bought at genesis, untouched
    coin = np.sqrt(vas * pm)
    composite = pd.Series(START_CAPITAL * coin / coin[0], index=idx, name="COMPOSITE")

    # --- THE BANK: rebalance to 50/50 by value at every close --------------
    units_v = START_CAPITAL * TARGET / vas[0]
    units_p = START_CAPITAL * TARGET / pm[0]
    bank_vals = np.empty(n)
    turnover = np.zeros(n)          # one-way % of portfolio traded that day
    bank_v, bank_p = np.empty(n), np.empty(n)
    for t in range(n):
        if t > 0:
            v_now = units_v * vas[t]
            p_now = units_p * pm[t]
            total = v_now + p_now
            # sell the winner to the loser, back to 50/50 by value
            trade = TARGET * total - v_now            # + means buy VAS
            units_v += trade / vas[t]
            units_p -= trade / pm[t]
            turnover[t] = abs(trade) / total
        v_now = units_v * vas[t]
        p_now = units_p * pm[t]
        bank_v[t], bank_p[t] = v_now, p_now
        bank_vals[t] = v_now + p_now
    bank = pd.Series(bank_vals, index=idx, name="THE_BANK")
    turnover_s = pd.Series(turnover, index=idx)

    bank_daily = bank.pct_change().dropna()
    static_weight_daily = (
        TARGET * hold_vas.pct_change() + TARGET * hold_pm.pct_change()
    ).dropna()  # what the bank's daily return IS (0.5/0.5 every day) — sanity line
    comp_daily = composite.pct_change().dropna()

    return {
        "series": {
            "HOLD_VAS": hold_vas,
            "HOLD_PMGOLD": hold_pm,
            "COMPOSITE": composite,
            "THE_BANK": bank,
        },
        "metrics": {k: window_metrics(v) for k, v in {
            "HOLD_VAS": hold_vas, "HOLD_PMGOLD": hold_pm,
            "COMPOSITE": composite, "THE_BANK": bank,
        }.items()},
        "vas": pd.Series(vas, index=idx),
        "pm": pd.Series(pm, index=idx),
        "ratio": pd.Series(vas / pm, index=idx, name="VASPMGOLD"),
        "coin": pd.Series(coin, index=idx, name="COIN_AUD"),
        "bank_daily": bank_daily,
        "static_weight_daily": static_weight_daily,
        "comp_daily": comp_daily,
        "turnover_daily": turnover_s.iloc[1:],          # day 0 = genesis, no trade
        "turnover_total_one_way_pct": float(turnover.sum()) * 100.0,
        "turnover_mean_daily_pct": float(turnover[1:].mean()) * 100.0,
        "turnover_annualized_pct": float(turnover[1:].mean()) * 252.0 * 100.0,
        "trades": int((turnover[1:] > 0).sum()),
        "leg_cagrs": {"VAS": cagr(hold_vas), "PMGOLD": cagr(hold_pm)},
    }


def covid_window(res: dict) -> pd.DataFrame:
    lo, hi = "2020-02-01", "2020-04-30"
    rows = []
    vas, pm = res["vas"], res["pm"]
    vas_w, pm_w = vas.loc[lo:hi], pm.loc[lo:hi]
    for name, s in res["series"].items():
        w = s.loc[lo:hi]
        rows.append({
            "strategy": name,
            "start_val": float(w.iloc[0]),
            "trough_val": float(w.min()),
            "end_val": float(w.iloc[-1]),
            "window_return": float(w.iloc[-1] / w.iloc[0] - 1.0),
            "window_maxdd": max_drawdown(w),
        })
    df = pd.DataFrame(rows)
    # the rebalance-into-the-crash cost: dollars the bank traded in the window
    to_w = res["turnover_daily"].loc[lo:hi]
    return df, {
        "sessions": len(vas_w),
        "vas_leg": float(vas_w.iloc[-1] / vas_w.iloc[0] - 1.0),
        "pm_leg": float(pm_w.iloc[-1] / pm_w.iloc[0] - 1.0),
        "ratio_start": float(res["ratio"].loc[lo:hi].iloc[0]),
        "ratio_end": float(res["ratio"].loc[lo:hi].iloc[-1]),
        "traded_pct_of_start": float(to_w.sum()) * 100.0,
    }


def yearly_slices(res: dict) -> pd.DataFrame:
    """Split by the ratio's trend direction: rising-VAS-value vs rising-PMGOLD years."""
    ratio, idx = res["ratio"], res["series"]["THE_BANK"].index
    rows = []
    years = sorted(set(idx.year))
    for y in years:
        mask = idx.year == y
        sub_idx = idx[mask]
        start_ref = sub_idx[0] if y == years[0] else idx[idx < sub_idx[0]][-1]
        r0, r1 = float(ratio.loc[start_ref]), float(ratio.loc[sub_idx[-1]])
        bank_r = float(res["series"]["THE_BANK"].loc[sub_idx[-1]]
                       / res["series"]["THE_BANK"].loc[start_ref] - 1.0)
        comp_r = float(res["series"]["COMPOSITE"].loc[sub_idx[-1]]
                       / res["series"]["COMPOSITE"].loc[start_ref] - 1.0)
        vas_r = float(res["vas"].loc[sub_idx[-1]] / res["vas"].loc[start_ref] - 1.0)
        pm_r = float(res["pm"].loc[sub_idx[-1]] / res["pm"].loc[start_ref] - 1.0)
        winner = "VAS" if r1 > r0 else ("PMGOLD" if r1 < r0 else "flat")
        rows.append({
            "year": y, "ratio_start": r0, "ratio_end": r1,
            "ratio_chg_pct": (r1 / r0 - 1.0) * 100.0,
            "winner_leg": winner,
            "vas_ret_pct": vas_r * 100.0, "pm_ret_pct": pm_r * 100.0,
            "bank_ret_pct": bank_r * 100.0, "comp_ret_pct": comp_r * 100.0,
            "bank_minus_comp_pct": (bank_r - comp_r) * 100.0,
            "bank_beats_legs": bank_r > max(vas_r, pm_r),
        })
    return pd.DataFrame(rows)


def main() -> None:
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    shared = pd.concat([vas, pm], axis=1, join="inner").dropna()
    shared = shared[shared.index >= "2011-01-01"]

    print("=" * 78)
    print("HOUSE BANK - VAS:PMGOLD pool, founding backtest")
    print("=" * 78)
    print(f"shared sessions : {len(shared)}   "
          f"{shared.index[0].date()} -> {shared.index[-1].date()}")
    print(f"VASPMGOLD genesis ratio : {shared['VAS'].iloc[0] / shared['PMGOLD'].iloc[0]:.4f}")
    print(f"VASPMGOLD final ratio   : {shared['VAS'].iloc[-1] / shared['PMGOLD'].iloc[-1]:.4f}")
    print(f"gold leg x{shared['PMGOLD'].iloc[-1] / shared['PMGOLD'].iloc[0]:.2f}   "
          f"equities leg x{shared['VAS'].iloc[-1] / shared['VAS'].iloc[0]:.2f}")

    res = simulate(shared)

    print("\n--- THE VERDICT TABLE (all start 100,000 AUD at genesis) ---")
    rows = []
    for name, m in res["metrics"].items():
        rows.append({
            "strategy": name,
            "final_AUD": round(m["final"], 0),
            "CAGR_pct": round(m["cagr"] * 100.0, 2),
            "maxDD_pct": round(m["maxdd"] * 100.0, 1),
            "annVol_pct": round(m["vol"] * 100.0, 1),
        })
    verdict = pd.DataFrame(rows).sort_values("final_AUD", ascending=False)
    print(verdict.to_string(index=False))

    bank_c = res["metrics"]["THE_BANK"]["cagr"]
    comp_c = res["metrics"]["COMPOSITE"]["cagr"]
    leg_c = res["leg_cagrs"]
    harvest = bank_c - TARGET * (leg_c["VAS"] + leg_c["PMGOLD"])   # vol-only, textbook
    net = bank_c - comp_c                                          # the all-in number
    drift_edge = comp_c - TARGET * (leg_c["VAS"] + leg_c["PMGOLD"])  # what drifting toward the winner paid

    print("\n--- THE REBALANCE BONUS, ISOLATED ---")
    print(f"bank CAGR                       : {bank_c * 100:+.2f}%")
    print(f"static-weight of the legs       : {TARGET * (leg_c['VAS'] + leg_c['PMGOLD']) * 100:.2f}%"
          f"   (0.5 x VAS {leg_c['VAS'] * 100:.2f}% + 0.5 x PMGOLD {leg_c['PMGOLD'] * 100:.2f}%)")
    print(f"VOLATILITY HARVESTED (bank - static weights) : {harvest * 100:+.3f}% / yr")
    print(f"composite (COIN:AUD, never rebalanced) CAGR  : {comp_c * 100:.2f}%")
    print(f"drift toward the winner paid the composite : {drift_edge * 100:+.3f}% / yr")
    print(f"NET bank vs composite          : {net * 100:+.3f}% / yr   "
          f"(= harvest {harvest * 100:+.2f}% {('minus' if drift_edge < 0 else 'plus')} "
          f"{abs(drift_edge) * 100:.2f}% trend term)")
    print(f"bank vs composite final dollars: "
          f"{res['metrics']['THE_BANK']['final'] - res['metrics']['COMPOSITE']['final']:+,.0f} AUD")

    print("\n--- TURNOVER (the pool's plumbing) ---")
    print(f"rebalances executed      : {res['trades']} (daily, every session after genesis)")
    print(f"mean one-way turnover    : {res['turnover_mean_daily_pct']:.3f}% of pool / day")
    print(f"annualized turnover      : {res['turnover_annualized_pct']:.0f}% of pool / year")
    print(f"total traded over 15y    : {res['turnover_total_one_way_pct']:,.0f}% of pool "
          f"(= {res['turnover_total_one_way_pct'] / 100:.1f}x the pool, one-way)")
    for bps in (10, 30):
        drag_pct = res["turnover_annualized_pct"] * bps / 10000.0   # % of pool per year
        print(f"cost sensitivity @{bps} bps per side: -{drag_pct:.2f}% / yr "
              f"(harvest {harvest * 100:+.2f}% {'survives' if harvest * 100 > drag_pct else 'EATEN'})")

    print("\n--- 2020 COVID STRESS (Feb-Apr 2020: both legs crash, bank rebalances INTO it) ---")
    cov, cmeta = covid_window(res)
    show = cov.copy()
    for col in ("window_return", "window_maxdd"):
        show[col] = (show[col] * 100.0).round(1)
    print(show.round(0).to_string(index=False))
    print(f"window: {cmeta['sessions']} sessions, VAS leg {cmeta['vas_leg'] * 100:+.1f}%, "
          f"PMGOLD leg {cmeta['pm_leg'] * 100:+.1f}%, ratio {cmeta['ratio_start']:.2f}->{cmeta['ratio_end']:.2f}")
    b = cov[cov.strategy == "THE_BANK"].iloc[0]
    c = cov[cov.strategy == "COMPOSITE"].iloc[0]
    print(f"the rebalance-into-the-crash cost: bank {b.window_return * 100:+.1f}% vs composite "
          f"{c.window_return * 100:+.1f}% in-window = {(b.window_return - c.window_return) * 100:+.1f} pp "
          f"({b.end_val - c.end_val:+,.0f} AUD on 100k base); "
          f"the bank sold {cmeta['traded_pct_of_start']:.0f}% of the pool one-way into the falling leg")

    print("\n--- SUB-PERIOD MAP: when does the bank win? (calendar years by ratio trend) ---")
    yearly = yearly_slices(res)
    print(yearly[["year", "ratio_chg_pct", "winner_leg", "vas_ret_pct", "pm_ret_pct",
                  "bank_ret_pct", "comp_ret_pct", "bank_minus_comp_pct"]]
          .round(2).to_string(index=False))
    for side, label in (("VAS", "RISING-VAS-VALUE years (ratio up, gold loses)"),
                        ("PMGOLD", "RISING-PMGOLD-VALUE years (ratio down, gold wins)")):
        g = yearly[yearly.winner_leg == side]
        if len(g) == 0:
            continue
        print(f"{label}: {len(g)} yrs | bank avg {g.bank_ret_pct.mean():+.1f}% vs composite "
              f"{g.comp_ret_pct.mean():+.1f}% | bank-composite avg {g.bank_minus_comp_pct.mean():+.2f} pp "
              f"| bank beat BOTH legs in {int(g.bank_beats_legs.sum())}/{len(g)} yrs")
    wins = yearly[yearly.bank_minus_comp_pct > 0]
    print(f"bank beat the composite in {len(wins)}/{len(yearly)} years "
          f"(sum of yearly edges {yearly.bank_minus_comp_pct.sum():+.1f} pp)")

    print("\n--- THE HONEST ANSWER ---")
    print("Known theory: rebalancing harvests volatility when the pair OSCILLATES")
    print("and loses when it TRENDS. The ratio went "
          f"{shared['VAS'].iloc[0] / shared['PMGOLD'].iloc[0]:.2f} -> "
          f"{shared['VAS'].iloc[-1] / shared['PMGOLD'].iloc[-1]:.2f} (gold won), so the trend")
    print("says the bank must underperform the winner leg; the harvest only decides")
    print("whether it also loses to the untouched composite.")
    if net > 0:
        print(f"VERDICT: the harvest PAID - the bank beat even the unrebalanced composite "
              f"by {net * 100:+.2f}%/yr on this pair, while the winning gold leg still beat "
              f"the bank by {(leg_c['PMGOLD'] - bank_c) * 100:.2f}%/yr "
              f"({res['metrics']['HOLD_PMGOLD']['final'] - res['metrics']['THE_BANK']['final']:,.0f} AUD).")
    else:
        print(f"VERDICT: the trend WON — the bank beat the static-weight legs' average by "
              f"{harvest * 100:+.2f}%/yr (volatility was harvested) but still paid the ratio "
              f"trend {-net * 100:.2f}%/yr, ending {abs(res['metrics']['THE_BANK']['final'] - res['metrics']['COMPOSITE']['final']):,.0f} AUD "
              f"BEHIND the untouched composite.")


if __name__ == "__main__":
    main()
