"""
BHP EVENT STRADDLE — do straddles timed by the measured BHP vol clocks beat buy-and-hold?
Lane: BHP-EVENT-STRADDLE (Mortar options phase, P2.5a, pre-registered 2026-12).

THE CLOCK (measured, SEAL_GYM_FINDINGS.md section 2b)
  BHP's calendar-month semi-annual ex-div clock = Mar/Sep (33/40 holds, M13-surviving).
  The results events — mid-Feb (half-year) and late-Aug (full-year) — were NEVER
  gym-measured: their dates are ASSUMED (~20th) and every table that touches them
  says so. The ex-div months are the only measured part of this study.

THE QUESTION
  Four event windows a year (Feb results, Mar ex-div, Aug results, Sep ex-div),
  an ATM straddle entered 20 sessions before each window, win-take at 2x,
  loss-cut at 0.5x, else out at the window end. Does the program beat
  KingCoin buy-and-hold (the never-rebalanced 50/50 VAS:PMGOLD pool, the
  verdict bar) AND VAS buy-and-hold over the same span? Standing default is
  NO straddle: it earns a place only by beating both.

THE HONESTY
  Premiums here are PROXY-GRADE: inline Black-Scholes (own 30 lines, math.erf,
  no imports from options_greeks — another lane owns that file), r = 4.25%
  (RBA cash-rate assumption), sigma_implied = trailing 60-day realized vol
  x markup, swept at 1.00 / 1.15 / 1.30 — no cherry-picking. Long straddles
  historically bleed the vol risk premium (implied > realized on average),
  so the expected answer is LOSS. A FAIL is a fine outcome; nothing is tuned
  toward success. The pricing-free move test (|move| vs straddle cost) is
  reported alongside so the verdict survives even if the premium assumptions
  are wrong.

Replay:  python C:/Users/aaron/mortar/options_straddle_study.py
Data (read-only): data/seal_gym/BHP.AX.csv (RAW unadjusted closes — ex-div gaps
  are visible and that is information), data/seal_gym/VAS.csv, data/PMGOLD.csv.
"""

import math
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BHP_CSV = os.path.join(HERE, "data", "seal_gym", "BHP.AX.csv")
VAS_CSV = os.path.join(HERE, "data", "seal_gym", "VAS.csv")
PM_CSV = os.path.join(HERE, "data", "PMGOLD.csv")

POOL_START = 10_000.0          # the $10,000 pool (capital model)
TARGET_PREMIUM = 1_000.0       # ~1 straddle of premium per window
MAX_PREMIUM_FRAC = 0.20        # skip a window if premium > 20% of the pool
CONTRACT = 100                 # shares per ASX option contract
STRIKE_STEP = 0.50             # BHP strikes are $0.50-spaced near the money
R_RATE = 0.0425                # RBA cash-rate assumption, flat through history
RV_WINDOW = 60                 # trailing realized-vol window (sessions)
ENTRY_LAG = 20                 # sessions before window start
EXPIRY_PAD_DAYS = 10           # expiry = window end + 10 calendar days
BROKERAGE_PER_SIDE = 10.0      # per leg per side -> $40 round trip per straddle
BID_ASK = 0.005                # 0.5% of premium, paid in AND out
MARKUPS = (1.00, 1.15, 1.30)   # implied-over-realized sweep, no cherry-picking
HEADLINE_MARKUP = 1.15         # the standard markup assumption, headline column
WIN_TAKE = 2.0                 # exit when the straddle doubles
LOSS_CUT = 0.5                 # exit when the straddle halves
PMGOLD_GENESIS = "2011-01-05"  # the benchmarkable span starts here (PM tape)

# window label, type, start (m, d), end (m, d) — calendar windows, every year
EVENT_WINDOWS = (
    ("feb_results (ASSUMED ~Feb 20)", "results", 2, 15, 3, 10),
    ("mar_exdiv (MEASURED Mar/Sep)", "exdiv", 3, 1, 3, 31),
    ("aug_results (ASSUMED ~Aug 20)", "results", 8, 15, 9, 10),
    ("sep_exdiv (MEASURED Mar/Sep)", "exdiv", 9, 1, 9, 30),
)


# ---------------------------------------------------------------- market data
def load_bhp(path: str) -> pd.Series:
    df = pd.read_csv(path)
    dates = pd.to_datetime(df["Date"])
    s = pd.Series(df["Close"].astype(float).values, index=dates, name="BHP")
    return s[~s.index.duplicated(keep="last")].sort_index()


def load_close(path: str, name: str) -> pd.Series:
    df = pd.read_csv(path)
    dates = pd.to_datetime(df["Date"].astype(str), format="%Y%m%d")
    s = pd.Series(df["Close"].astype(float).values, index=dates, name=name)
    return s[~s.index.duplicated(keep="last")].sort_index()


def cagr(series: pd.Series) -> float:
    years = (series.index[-1] - series.index[0]).days / 365.25
    return (series.iloc[-1] / series.iloc[0]) ** (1.0 / years) - 1.0


def max_drawdown(series: pd.Series) -> float:
    return float((series / series.cummax() - 1.0).min())


# ------------------------------------------------------- proxy-grade pricing
def ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_call(S: float, K: float, T: float, r: float, sigma: float) -> float:
    if T <= 0.0 or sigma <= 0.0 or S <= 0.0:
        return max(S - K, 0.0)
    sq = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / sq
    d2 = d1 - sq
    return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d2)


def bs_put(S: float, K: float, T: float, r: float, sigma: float) -> float:
    if T <= 0.0 or sigma <= 0.0 or S <= 0.0:
        return max(K - S, 0.0)
    sq = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / sq
    d2 = d1 - sq
    return K * math.exp(-r * T) * ncdf(-d2) - S * ncdf(-d1)


def bs_straddle(S: float, K: float, T: float, r: float, sigma: float) -> float:
    return bs_call(S, K, T, r, sigma) + bs_put(S, K, T, r, sigma)


def trailing_rv(close: np.ndarray, i: int, window: int = RV_WINDOW) -> float:
    """Annualized realized vol of the last `window` log returns ending at i."""
    logs = np.diff(np.log(close[i - window:i + 1]))
    return float(np.std(logs, ddof=0) * math.sqrt(252.0))


# ------------------------------------------------------------- the windows
def build_windows(dates: pd.DatetimeIndex) -> list:
    """Four calendar windows a year, entry 20 sessions before the window start."""
    out = []
    idx = dates
    for year in sorted(set(idx.year)):
        for label, wtype, sm, sd, em, ed in EVENT_WINDOWS:
            start = pd.Timestamp(year, sm, sd)
            end = pd.Timestamp(year, em, ed)
            i_start = int(idx.searchsorted(start, side="left"))
            if i_start >= len(idx):
                continue                          # window after the tape ends
            i_end = int(idx.searchsorted(end, side="right")) - 1
            i_entry = i_start - ENTRY_LAG
            if i_entry < RV_WINDOW:
                out.append({"year": year, "label": label, "type": wtype,
                            "skip": "no 60d vol history"})
                continue
            if i_end <= i_entry or i_end < i_start:
                out.append({"year": year, "label": label, "type": wtype,
                            "skip": "no window sessions after entry"})
                continue
            expiry = end + pd.Timedelta(days=EXPIRY_PAD_DAYS)
            out.append({
                "year": year, "label": label, "type": wtype, "skip": None,
                "entry_i": i_entry, "exit_i": i_end,
                "entry_date": idx[i_entry], "exit_date": idx[i_end],
                "expiry": expiry,
                "t_entry": (expiry - idx[i_entry]).days / 365.0,
            })
    return out


def price_window(w: dict, close: np.ndarray, dates: pd.DatetimeIndex,
                 markup: float) -> dict:
    """One straddle, priced PROXY-GRADE, walked session by session. Mechanical."""
    i0, i1 = w["entry_i"], w["exit_i"]
    S0 = float(close[i0])
    strike = round(S0 / STRIKE_STEP) * STRIKE_STEP     # nearest $0.50
    sigma = trailing_rv(close, i0) * markup            # frozen at entry
    prem_ps = bs_straddle(S0, strike, w["t_entry"], R_RATE, sigma)
    prem_ct = prem_ps * CONTRACT
    contracts = max(1, int(round(TARGET_PREMIUM / prem_ct)))
    gross = contracts * prem_ct
    entry_cost = 2.0 * BROKERAGE_PER_SIDE + BID_ASK * gross

    # walk the window once: mark-to-model path (sigma frozen) drives the exits
    marks = {i0: gross}                                  # at entry: cost, no P&L
    exit_i, reason = i1, "window_end"
    for t in range(i0 + 1, i1 + 1):
        T = max((w["expiry"] - dates[t]).days, 0) / 365.0
        val = bs_straddle(float(close[t]), strike, T, R_RATE, sigma) * CONTRACT * contracts
        marks[t] = val
        if val >= WIN_TAKE * gross:
            exit_i, reason = t, "win_take"
            break
        if val <= LOSS_CUT * gross:
            exit_i, reason = t, "loss_cut"
            break
    exit_val = marks[exit_i]
    exit_ps = exit_val / (CONTRACT * contracts)
    exit_cost = 2.0 * BROKERAGE_PER_SIDE + BID_ASK * exit_val

    move = abs(float(close[exit_i]) / S0 - 1.0)        # pricing-free tape fact
    breakeven = prem_ps / S0                            # straddle cost as a move
    return {
        **{k: w[k] for k in ("year", "label", "type")},
        "entry_date": w["entry_date"], "exit_date": dates[exit_i],
        "held_sessions": exit_i - i0,
        "S_entry": S0, "strike": strike, "sigma_impl": sigma, "contracts": contracts,
        "premium_ps": prem_ps, "gross_premium": gross,
        "entry_cost": entry_cost, "exit_value": exit_val, "exit_cost": exit_cost,
        "pnl_net": exit_val - gross - entry_cost - exit_cost,
        "ret_on_premium": (exit_val - gross - entry_cost - exit_cost) / gross,
        "exit_reason": reason, "exit_i": exit_i, "entry_i": i0,
        "realized_move": move, "breakeven_move": breakeven,
        "move_win": bool(move > breakeven),
        "marks": {t: v for t, v in marks.items() if t < exit_i},  # open marks only
    }


# ------------------------------------------------------------ the pool model
def pool_equity_at(traded: list, d: int, pool_start: float = POOL_START) -> float:
    """Pool equity on session d: cash (realized flows) + open straddle marks."""
    eq = pool_start
    for r in traded:
        if r["entry_i"] <= d:
            eq -= r["gross_premium"] + r["entry_cost"]
        if r["exit_i"] <= d:
            eq += r["exit_value"] - r["exit_cost"]
        if r["entry_i"] <= d < r["exit_i"]:
            eq += r["marks"].get(d, r["exit_value"])
    return eq


def equity_curve(traded: list, dates: pd.DatetimeIndex,
                 pool_start: float = POOL_START) -> pd.Series:
    """Mark-to-market pool equity across every session the program is open."""
    if not traded:
        return pd.Series(dtype=float)
    first = min(r["entry_i"] for r in traded)
    last = max(r["exit_i"] for r in traded)
    eq = [pool_equity_at(traded, d, pool_start) for d in range(first, last + 1)]
    return pd.Series(eq, index=dates[first:last + 1], name="STRADDLE_POOL")


def run_pool(rows: list, dates: pd.DatetimeIndex) -> dict:
    """Chronological capital model: ~$1,000 of premium per window on a $10,000
    pool; skip a window if its premium > 20% of the pool at entry. Cash earns 0%."""
    traded, skipped = [], []
    for r in sorted(rows, key=lambda x: x["entry_i"]):
        if r["gross_premium"] > MAX_PREMIUM_FRAC * pool_equity_at(traded, r["entry_i"]):
            skipped.append(r)
            continue
        traded.append(r)
    return {"traded": traded, "skipped": skipped,
            "curve": equity_curve(traded, dates)}


# ------------------------------------------------------------- the benchmarks
def kingcoin_hold(vas: pd.Series, pm: pd.Series, t0, t1) -> pd.Series:
    """KingCoin = the never-rebalanced 50/50 VAS:PMGOLD pool: 50/50 at the
    span's first session, then drift forever (Amendment I). Shared sessions."""
    sh = pd.concat([vas, pm], axis=1, join="inner").dropna().loc[t0:t1]
    uv = POOL_START * 0.5 / sh["VAS"].iloc[0]
    up = POOL_START * 0.5 / sh["PMGOLD"].iloc[0]
    return uv * sh["VAS"] + up * sh["PMGOLD"]


def hold_vas(vas: pd.Series, t0, t1) -> pd.Series:
    v = vas.loc[t0:t1]
    return POOL_START * v / v.iloc[0]


# ----------------------------------------------------------------- reporting
def tally(rows: list, key: str = "type") -> pd.DataFrame:
    rows_out = []
    for g, sub in pd.DataFrame(rows).groupby(key):
        rows_out.append({
            key: g,
            "n": len(sub),
            "wins": int((sub["pnl_net"] > 0).sum()),
            "win_pct": (sub["pnl_net"] > 0).mean() * 100.0,
            "mean_ret_on_premium_pct": sub["ret_on_premium"].mean() * 100.0,
            "sum_pnl_aud": sub["pnl_net"].sum(),
            "mean_move_pct": sub["realized_move"].mean() * 100.0,
            "mean_breakeven_pct": sub["breakeven_move"].mean() * 100.0,
            "move_wins": int(sub["move_win"].sum()),
            "move_win_pct": sub["move_win"].mean() * 100.0,
            "loss_cuts": int((sub["exit_reason"] == "loss_cut").sum()),
            "win_takes": int((sub["exit_reason"] == "win_take").sum()),
        })
    return pd.DataFrame(rows_out)


def skip_years(skipped: list) -> str:
    """Compact list of the years the 20% capital cap shut windows out."""
    ys = sorted(set(r["year"] for r in skipped))
    if not ys:
        return "none"
    runs, start, prev = [], ys[0], ys[0]
    for y in ys[1:]:
        if y == prev + 1:
            prev = y
            continue
        runs.append(f"{start}-{prev}" if prev > start else f"{start}")
        start = prev = y
    runs.append(f"{start}-{prev}" if prev > start else f"{start}")
    return ", ".join(runs)


def main() -> None:
    bhp = load_bhp(BHP_CSV)
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    close = bhp.to_numpy(float)
    dates = bhp.index

    print("=" * 78)
    print("BHP EVENT STRADDLE - pre-registered walk-forward vs buy-and-hold")
    print("=" * 78)
    print(f"BHP tape (RAW closes): {len(bhp)} sessions  "
          f"{dates[0].date()} -> {dates[-1].date()}")
    print("premiums are PROXY-GRADE: inline Black-Scholes (own math.erf lines), "
          f"r={R_RATE:.2%},")
    print(f"sigma_implied = trailing {RV_WINDOW}d realized vol x markup "
          f"(headline {HEADLINE_MARKUP}, swept {MARKUPS})")
    print(f"costs: ${BROKERAGE_PER_SIDE:.0f}/leg/side (${2 * BROKERAGE_PER_SIDE * 2:.0f} "
          f"round trip) + {BID_ASK:.1%} bid-ask on premium in and out")

    windows = build_windows(dates)
    built = [w for w in windows if not w["skip"]]
    skipped_build = [w for w in windows if w["skip"]]
    print(f"event windows built: {len(built)} "
          f"(4/yr x every year both events exist); honest build skips: "
          f"{len(skipped_build)} {[w['skip'] for w in skipped_build]}")

    # --- THE PROTOCOL, restated before any result -------------------------
    print("\n--- THE PROTOCOL (pre-registered; run exactly as written) ---")
    for line in (
        "1 universe  : BHP RAW closes, first session to last",
        "2 entry     : close 20 sessions before each window start; ATM strike =",
        "              round(S) to the nearest $0.50 (ASX near-money spacing)",
        "3 windows   : Feb results Feb15-Mar10 | Mar ex-div Mar1-31 |",
        "              Aug results Aug15-Sep10 | Sep ex-div Sep1-30 (calendar)",
        "4 exit      : window-end close, or straddle value 2x (win-take), or",
        "              0.5x (loss-cut) - whichever first; marks use the entry sigma",
        "5 pricing   : PROXY-GRADE BS, r=4.25%, T=(expiry-entry)/365, expiry =",
        "              window end + 10d; sigma = rv60 x 1.15 (sweep 1.00/1.30)",
        "6 move test : pricing-free - |S_exit/S_entry - 1| vs premium/S_entry",
        "7 costs     : $10/leg/side ($40 round trip) + 0.5% bid-ask in and out",
        "8 capital   : ~$1,000 premium per window on a $10,000 pool; skip if",
        "              premium > 20% of pool; cash earns 0%; mark-to-market equity",
        "9 verdict   : program CAGR/maxDD vs KingCoin buy-and-hold vs VAS over",
        "              the SAME span (windows entering >= PMGOLD genesis",
        f"              {PMGOLD_GENESIS} - the only span both benchmark tapes cover)",
    ):
        print("   " + line)

    # --- FULL HISTORY (the pre-registered universe, 1988 -> 2026) ---------
    print("\n--- FULL-HISTORY PROGRAM (every window 1988+, headline markup "
          f"{HEADLINE_MARKUP}) ---")
    rows_all = [price_window(w, close, dates, HEADLINE_MARKUP) for w in built]
    pool_all = run_pool(rows_all, dates)
    t = tally(pool_all["traded"], "label")
    print(t.round(2).to_string(index=False))
    tot = pd.DataFrame(pool_all["traded"])
    print(f"traded {len(pool_all['traded'])} of {len(rows_all)} windows "
          f"({len(pool_all['skipped'])} skipped by the 20% cap); "
          f"win {int((tot.pnl_net > 0).sum())}/{len(tot)} "
          f"({(tot.pnl_net > 0).mean() * 100:.1f}%), "
          f"move-test wins {int(tot.move_win.sum())}/{len(tot)} "
          f"({tot.move_win.mean() * 100:.1f}%)")
    print(f"sum net P&L {tot.pnl_net.sum():+,.0f} AUD on "
          f"{tot.gross_premium.sum():,.0f} AUD of premium bought; "
          f"costs paid {(tot.entry_cost + tot.exit_cost).sum():,.0f} AUD")
    if len(pool_all["curve"]):
        c = pool_all["curve"]
        print(f"pool: {POOL_START:,.0f} -> {c.iloc[-1]:,.0f} AUD  "
              f"CAGR {cagr(c) * 100:+.2f}%  maxDD {max_drawdown(c) * 100:.1f}%  "
              f"({c.index[0].date()} -> {c.index[-1].date()})")
    print(f"20%-cap skip years (full history): {skip_years(pool_all['skipped'])}")
    print("tally by type (full history):")
    print(tally(pool_all["traded"], "type").round(2).to_string(index=False))

    # --- THE VERDICT SPAN (both benchmark tapes exist) --------------------
    span_rows = [r for r in rows_all if r["entry_date"] >= pd.Timestamp(PMGOLD_GENESIS)]
    span_rows.sort(key=lambda r: r["entry_date"])
    pool = run_pool(span_rows, dates)
    curve = pool["curve"]
    if not len(curve):
        raise SystemExit("no windows traded in the verdict span - nothing to judge")
    t0, t1 = curve.index[0], curve.index[-1]

    print(f"\n--- THE VERDICT SPAN (windows entering >= {PMGOLD_GENESIS}; "
          f"{t0.date()} -> {t1.date()}) ---")
    print(f"windows: {len(span_rows)} built, {len(pool['traded'])} traded, "
          f"{len(pool['skipped'])} skipped by the 20% cap "
          f"(years: {skip_years(pool['skipped'])})")
    show = pd.DataFrame(pool["traded"])[[
        "year", "label", "entry_date", "exit_date", "held_sessions",
        "S_entry", "strike", "sigma_impl", "contracts", "gross_premium",
        "ret_on_premium", "pnl_net", "exit_reason",
        "realized_move", "breakeven_move", "move_win",
    ]].copy()
    show["entry_date"] = show["entry_date"].dt.strftime("%Y-%m-%d")
    show["exit_date"] = show["exit_date"].dt.strftime("%Y-%m-%d")
    show["sigma_impl"] = (show["sigma_impl"] * 100).round(1)
    show["gross_premium"] = show["gross_premium"].round(0)
    show["ret_on_premium"] = (show["ret_on_premium"] * 100).round(1)
    show["pnl_net"] = show["pnl_net"].round(0)
    show["realized_move"] = (show["realized_move"] * 100).round(1)
    show["breakeven_move"] = (show["breakeven_move"] * 100).round(1)
    show.columns = ["yr", "window", "entry", "exit", "held", "S0", "K", "ivol%",
                    "n_ct", "prem$", "ret%prem", "pnl$", "exit", "move%", "be%",
                    "moveWin"]
    print(show.to_string(index=False))

    print("\n--- TALLY BY WINDOW TYPE (verdict span, headline markup) ---")
    print(tally(pool["traded"], "label").round(2).to_string(index=False))
    print(tally(pool["traded"], "type").round(2).to_string(index=False))

    print("\n--- MARKUP SENSITIVITY (no cherry-picking: all three columns) ---")
    span_windows = [w for w in built if w["entry_date"] >= pd.Timestamp(PMGOLD_GENESIS)]
    sens = []
    for m in MARKUPS:
        rs = sorted([price_window(w, close, dates, m) for w in span_windows],
                    key=lambda r: r["entry_i"])
        pl = run_pool(rs, dates)
        cu = pl["curve"]
        tt = pd.DataFrame(pl["traded"])
        sens.append({
            "markup": m,
            "trades": len(pl["traded"]),
            "cap_skips": len(pl["skipped"]),
            "win_pct": (tt.pnl_net > 0).mean() * 100.0,
            "move_win_pct": tt.move_win.mean() * 100.0,
            "mean_ret_prem_pct": tt.ret_on_premium.mean() * 100.0,
            "final_aud": float(cu.iloc[-1]),
            "CAGR_pct": cagr(cu) * 100.0,
            "maxDD_pct": max_drawdown(cu) * 100.0,
        })
    print(pd.DataFrame(sens).round(2).to_string(index=False))
    print("  (the cap interacts with the markup: dearer premiums trip the 20%")
    print("   rule on a bleeding pool, so columns trade different window sets)")

    # --- THE VERDICT TABLE (same span, all $10,000 at the same first entry)
    kc = kingcoin_hold(vas, pm, t0, t1)
    hv = hold_vas(vas, t0, t1)
    print("\n--- THE VERDICT TABLE (same span, 10,000 AUD each, "
          f"{t0.date()} -> {t1.date()}) ---")
    vrows = [{"strategy": f"STRADDLE x{HEADLINE_MARKUP}",
              "final_AUD": float(curve.iloc[-1]),
              "CAGR_pct": cagr(curve) * 100.0, "maxDD_pct": max_drawdown(curve) * 100.0},
             {"strategy": "KINGCOIN (50/50, never rebalanced)",
              "final_AUD": float(kc.iloc[-1]),
              "CAGR_pct": cagr(kc) * 100.0, "maxDD_pct": max_drawdown(kc) * 100.0},
             {"strategy": "HOLD_VAS (the index fund)",
              "final_AUD": float(hv.iloc[-1]),
              "CAGR_pct": cagr(hv) * 100.0, "maxDD_pct": max_drawdown(hv) * 100.0}]
    for m in MARKUPS:
        if m == HEADLINE_MARKUP:
            continue
        rs = sorted([price_window(w, close, dates, m) for w in span_windows],
                    key=lambda r: r["entry_i"])
        cu = run_pool(rs, dates)["curve"]
        vrows.append({"strategy": f"STRADDLE x{m}", "final_AUD": float(cu.iloc[-1]),
                      "CAGR_pct": cagr(cu) * 100.0, "maxDD_pct": max_drawdown(cu) * 100.0})
    vt = pd.DataFrame(vrows).sort_values("final_AUD", ascending=False)
    vt["final_AUD"] = vt["final_AUD"].round(0)
    print(vt.round(2).to_string(index=False))

    kc_c, hv_c, st_c = cagr(kc), cagr(hv), cagr(curve)
    print(f"\nstraddle vs KINGCOIN : {kc_c * 100:.2f}% - {st_c * 100:.2f}% = "
          f"{(kc_c - st_c) * 100:+.2f} pp/yr "
          f"({'BEAT' if st_c > kc_c else 'LOST'})")
    print(f"straddle vs VAS      : {hv_c * 100:.2f}% - {st_c * 100:.2f}% = "
          f"{(hv_c - st_c) * 100:+.2f} pp/yr "
          f"({'BEAT' if st_c > hv_c else 'LOST'})")
    print("standing KingCoin bar (full genesis replay 2011-01-05 -> today): "
          f"{cagr(kingcoin_hold(vas, pm, '2011-01-01', dates[-1])) * 100:.2f}%/yr, "
          f"maxDD {max_drawdown(kingcoin_hold(vas, pm, '2011-01-01', dates[-1])) * 100:.1f}%")

    # --- THE PRICING-FREE MOVE TEST --------------------------------------
    tot = pd.DataFrame(pool["traded"])
    print("\n--- THE PRICING-FREE MOVE TEST (survives wrong premium assumptions) ---")
    print(f"did BHP move more than the straddle cost? "
          f"{int(tot.move_win.sum())}/{len(tot)} windows "
          f"({tot.move_win.mean() * 100:.1f}%) at markup {HEADLINE_MARKUP} "
          f"(breakeven = premium/S at entry)")
    for g, sub in tot.groupby("type"):
        note = ("  <- RAW closes: this move carries the ex-div gap" if g == "exdiv"
                else "  <- results window, dates ASSUMED (~20th)")
        print(f"  {g:8s}: {int(sub.move_win.sum())}/{len(sub)} "
              f"({sub.move_win.mean() * 100:.1f}%) | mean move "
              f"{sub.realized_move.mean() * 100:.2f}% vs breakeven "
              f"{sub.breakeven_move.mean() * 100:.2f}%{note}")
    for m in MARKUPS:
        be_m = pd.DataFrame([price_window(w, close, dates, m) for w in span_windows])
        print(f"  mean breakeven move at markup {m:.2f}: "
              f"{be_m.breakeven_move.mean() * 100:.2f}% of S at entry")

    # --- THE HONEST ANSWER -------------------------------------------------
    print("\n--- THE HONEST ANSWER ---")
    print("Known theory: long straddles bleed the vol risk premium (implied >")
    print("realized on average); event windows are where implied vol is bid UP")
    print("hardest, so the bleed should be WORST here, not best.")
    beat = st_c > max(kc_c, hv_c)
    print(f"VERDICT: {'the straddle program EARNED a place' if beat else 'NO STRADDLE - the standing default stands'}. "
          f"Program {st_c * 100:+.2f}%/yr (maxDD {max_drawdown(curve) * 100:.1f}%) vs "
          f"KingCoin {kc_c * 100:+.2f}%/yr (maxDD {max_drawdown(kc) * 100:.1f}%) and "
          f"VAS {hv_c * 100:+.2f}%/yr (maxDD {max_drawdown(hv) * 100:.1f}%) over "
          f"{(t1 - t0).days / 365.25:.1f} yrs.")
    print("Caveats: proxy-grade premiums (no real quotes), results-event dates")
    print("ASSUMED (~20th), flat 4.25% rate, sigma frozen at entry, cash earns")
    print("0%, the straddle pool's small maxDD mostly reflects sitting in cash.")


if __name__ == "__main__":
    main()
