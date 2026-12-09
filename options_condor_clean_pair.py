"""
CBA + CSL CLEAN-PAIR IRON CONDOR STUDY — the lib sweep's headline claim ("CBA ~$112
and CSL ~$161 condor credits PAYS at 1 lot") gets its pre-registered walk-forward test.
Lane: OPTIONS-P2.5c (Mortar options phase, 2026-12-10). The protocol lives in
OPTIONS_CONDOR_CLEAN_PAIR_FINDINGS.md sections 1-2 — frozen BEFORE the first run,
no tuning. "PAYS" is a premium-vs-cost claim; whether it WINS is what is measured here.

THE STRUCTURE
  The tapes    = CBA + CSL RAW closes (unadjusted; ex-div gaps stay in — they are the
                 risk). CBA 9,010 ISO sessions 1991->2026; CSL 8,313 ISO sessions
                 1994->2026 (detected from the files, stated).
  The calendars= CBA danger Feb 10 - Mar 05 / Aug 10 - Sep 05 (ex-div MEASURED Feb/Aug,
                 results ~Feb 20 / ~Aug 20 ASSUMED); CSL danger Feb 25 - Mar 25 /
                 Aug 25 - Sep 25 (ex-div MEASURED Mar/Sep — CSL pays BOTH months every
                 year, the gym's special case; results ~Feb 25 / ~Aug 25 ASSUMED).
  The four arms= CBA always, CBA quiet, CSL always, CSL quiet. ARM A opens one 45-DTE
                 condor every qualifying month (>= 15 sessions); ARM B is identical but
                 skips any month whose holding period [entry, expiry] touches a window.
                 ARM A - ARM B per ticker = the measured value of the calendar.
  The judge    = KingCoin buy-and-hold (never-rebalanced 50/50 VAS:PMGOLD at genesis
                 2011-01-05 — the owner bar: 7.15%/yr, maxDD -25.6%) and VAS
                 buy-and-hold, same span. Standing default: NO OPTIONS.

THE PRICER (inline, math.erf — options_greeks.py is ANOTHER LANE'S FILE: not imported,
not read, not modified)
  European BSM, r = 4.25% flat, sigma_implied = trailing 60-session realized vol
  x markup (1.15 primary; 1.00/1.15/1.30 sweep reported for every metric), short
  strikes at delta 0.20 put/call, $5 wings, 1 contract per leg.

THE DECLARED DEVIATION FROM BHP — the strike grid
  BHP's lane rounded strikes to the $0.50 grid; $0.50 strikes do not exist at CBA
  ($100-190) or CSL ($200-300) levels. Pre-registered here: nearest $1.00 below $100,
  nearest $2.50 at/above $100 (ASX-style intervals, per strike level; live grids
  UNVERIFIED — a P1 question). Wing width stays $5 exactly (5x$1 or 2x$2.50), so every
  condor is still K and K+-5.

HONESTY
  - European pricing: American early assignment on ITM legs is UNMODELED; the short
    CALLS face assignment into every ex-div (CBA once per Feb/Aug; CSL TWICE a year,
    Mar AND Sep) — a bias AGAINST the seller, worst right before each drop. Flagged
    under every table.
  - Costs: $10 brokerage per leg per side ($80 round trip) + 0.5% bid-ask cross on
    the credit/value both ways. The lib sweep's claim is precisely that CBA/CSL
    credits clear this $80.4 minimum — this study measures the whole distribution,
    not the spot snapshot.
  - The 2x-credit stop has two declared readings (net = 2x credit after entry costs;
    gross = 2x the market credit written). Both run, both reported; primary tables
    are GROSS. The BHP lane discovered this amendment mid-flight; it is adopted up
    front here.
  - Every cycle loss > 2x the credit received is listed individually (date, move,
    loss). Both crash histories must appear: CSL 2020 (fell hard, then doubled) and
    CBA's GFC-era tape (appendix window). The FAIL is a fine outcome.
  - Capital model: margin = wing x 100 - credit (~$350-430/condor here) on a $10,000
    pool, idle cash earns nothing; equity is marked daily so maxDD sees open drawdown;
    peak concurrent margin reported. Marked equity below zero = RUINED.

CODE PROVENANCE: the pricer, cycle builder and simulator below are copied inline from
options_condor_study.py (the BHP iron-condor lane's committed artifact, OPTIONS-P2.5b)
with exactly the pre-registered changes: strike-grid ladder, per-ticker danger windows
and tapes, precomputed trailing-vol (numerically identical), peak-margin tracking.
That file is NOT imported and NOT modified.

Replay:  python C:/Users/aaron/mortar/options_condor_clean_pair.py
Data (read-only): data/seal_gym/{CBA,CSL}.AX.csv, data/seal_gym/VAS.csv, data/PMGOLD.csv
"""

import math
import os
from datetime import timedelta

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
VAS_CSV = os.path.join(HERE, "data", "seal_gym", "VAS.csv")
PM_CSV = os.path.join(HERE, "data", "PMGOLD.csv")

POOL_START = 10_000.0        # the pool, per the pre-registered capital model
RATE = 0.0425                # flat risk-free assumption
WING = 5.0                   # dollars of width per spread (K and K+-5, always)
GRID_SPLIT = 100.0           # strike level where the listing grid changes
GRID_LOW = 1.00              # strike < $100  -> $1.00 grid
GRID_HIGH = 2.50             # strike >= $100 -> $2.50 grid (ASX-style; UNVERIFIED)
DTE_OPEN = 45                # calendar days to expiry at open
DTE_EXIT = 21                # calendar days remaining at the time exit
STOP_MULT = 2.0              # exit when the spread is worth 2x the credit received
BROKERAGE_LEG = 10.0         # $ per leg per side (4 legs = $80 round trip)
CROSS = 0.005                # 0.5% bid-ask cross on the credit/value, both ways
VOL_LOOKBACK = 60            # sessions of trailing realized vol
MIN_MONTH_SESSIONS = 15      # a month qualifies only with >= 15 trading days
DELTA_TARGET = 0.20
MARKUPS = (1.00, 1.15, 1.30)
GENESIS = "2011-01-05"       # KingCoin genesis = the primary verdict window start
STOP_READINGS = ("net", "gross")
PRIMARY_MK = 1.15            # the primary markup column (pre-registered)

# per-ticker configuration, all of it fixed in the findings doc BEFORE the run
TICKERS = {
    "CBA": {
        "csv": os.path.join(HERE, "data", "seal_gym", "CBA.AX.csv"),
        "clock": "Feb/Aug",
        "windows": ((2, 10, 3, 5), (8, 10, 9, 5)),
        "clock_line": ("ex-div clock Feb/Aug MEASURED (seal-gym 2b: 39/39 recent hold; "
                       "ledger 70 ex-divs, 31 Feb + 30 Aug; 9 early-tape rows drift "
                       "Mar/Apr/Sep/Oct OUTSIDE the fixed windows)"),
        "results_line": ("results ~Feb 20 / ~Aug 20 ASSUMED (no results-date tape; CBA "
                         "ex-div follows results within days per the ledger cadence)"),
        "div_line": ("CBA pays once per Feb/Aug pair (semi-annual); the short CALLS face "
                     "pre-ex-div assignment once a year — UNMODELED"),
    },
    "CSL": {
        "csv": os.path.join(HERE, "data", "seal_gym", "CSL.AX.csv"),
        "clock": "Mar/Sep",
        "windows": ((2, 25, 3, 25), (8, 25, 9, 25)),
        "clock_line": ("ex-div clock Mar/Sep MEASURED (seal-gym 2b: 40/40 hold; ledger 65 "
                       "ex-divs, 25 Mar + 28 Sep — CSL pays BOTH months every year, the "
                       "gym's special case; recent cadence Mar 08-10 / Sep 09-11; 12 "
                       "early-tape rows drift Apr/Aug/Oct/Nov OUTSIDE the windows)"),
        "results_line": ("results ~Feb 25 / ~Aug 25 ASSUMED (no results-date tape)"),
        "div_line": ("CSL pays TWICE a year (Mar AND Sep) — the largest aggregate dividend "
                     "in the house; the short CALLS face pre-ex-div assignment twice a "
                     "year — UNMODELED"),
    },
}

FOOTER = ("European pricing — American early assignment on ITM legs UNMODELED; the short "
          "CALLS face assignment into every ex-div (CBA Feb/Aug, CSL Mar AND Sep — hurts "
          "the seller around each drop). Costs $80 round trip + 0.5% cross both ways. "
          "RAW tape: no dividends credited anywhere.")


# ---- the inline pricer (copied from options_condor_study.py, unmodified logic) ----

def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_price(S: float, K: float, T: float, r: float, sigma: float, is_call: bool) -> float:
    if T <= 0.0 or sigma <= 0.0:
        return max(S - K, 0.0) if is_call else max(K - S, 0.0)
    sq = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / sq
    d2 = d1 - sq
    if is_call:
        return S * norm_cdf(d1) - K * math.exp(-r * T) * norm_cdf(d2)
    return K * math.exp(-r * T) * norm_cdf(-d2) - S * norm_cdf(-d1)


def bs_delta(S: float, K: float, T: float, r: float, sigma: float, is_call: bool) -> float:
    if T <= 0.0 or sigma <= 0.0:
        return (1.0 if S > K else 0.0) if is_call else (-1.0 if K > S else 0.0)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    return norm_cdf(d1) if is_call else norm_cdf(d1) - 1.0


def strike_for_delta(S, T, r, sigma, is_call, target=DELTA_TARGET):
    """Bisection on K (delta is monotone decreasing in K for both types)."""
    tgt = target if is_call else -target
    lo, hi = (S, 4.0 * S) if is_call else (0.25 * S, S)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if bs_delta(S, mid, T, r, sigma, is_call) > tgt:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def grid_step(k: float) -> float:
    """Pre-registered listing grid: $1.00 below $100, $2.50 at/above $100."""
    return GRID_LOW if k < GRID_SPLIT else GRID_HIGH


def round_strike(k: float) -> float:
    step = grid_step(k)
    return math.floor(k / step + 0.5) * step   # deterministic nearest


def build_legs(S: float, T: float, sigma: float):
    """((K, is_call, is_short) x 4) — None when the $5 wing would cross zero."""
    kp = round_strike(strike_for_delta(S, T, RATE, sigma, False))
    kc = round_strike(strike_for_delta(S, T, RATE, sigma, True))
    if kp >= S:
        kp -= grid_step(kp)        # pre-registered one-grid-step nudge, safe direction
    if kc <= S:
        kc += grid_step(kc)
    if kp - WING <= 0.0:
        return None
    return ((kp, False, True), (kp - WING, False, False),
            (kc, True, True), (kc + WING, True, False))


def spread_value(S: float, T: float, sigma: float, legs) -> float:
    """Per-share cost to buy the condor back (positive = we are short premium)."""
    v = 0.0
    for K, is_call, is_short in legs:
        p = bs_price(S, K, T, RATE, sigma, is_call)
        v += p if is_short else -p
    return v


def trailing_sigma(closes: np.ndarray, pos: int):
    if pos < VOL_LOOKBACK:
        return None
    w = closes[pos - VOL_LOOKBACK: pos + 1]
    rets = np.diff(np.log(w))
    s = float(rets.std(ddof=0) * math.sqrt(252))
    return s if s > 0 else None


def sigma_series(closes: np.ndarray) -> np.ndarray:
    """Trailing realized vol per session (numerically identical to calling
    trailing_sigma per day; precomputed once so every arm/markup/reading shares it)."""
    out = np.full(len(closes), np.nan)
    for t in range(VOL_LOOKBACK, len(closes)):
        out[t] = trailing_sigma(closes, t)
    return out


# ---- the calendar (copied from options_condor_study.py, windows parameterized) ----

def windows_overlap(d0, d1, windows) -> bool:
    for m0, dd0, m1, dd1 in windows:
        for y in range(d0.year, d1.year + 1):
            w0 = (y, m0, dd0)
            w1 = (y, m1, dd1)
            t0 = (d0.year, d0.month, d0.day)
            t1 = (d1.year, d1.month, d1.day)
            if t0 <= w1 and t1 >= w0:
                return True
    return False


def build_cycles(idx: pd.DatetimeIndex, skip_danger: bool, windows) -> tuple:
    """One cycle per qualifying month; entry at the month's first close."""
    cycles, skipped_danger, skipped_thin, skipped_vol = [], 0, 0, 0
    months = {}
    for i, p in enumerate(idx.to_period("M")):
        months.setdefault(p, []).append(i)
    for p, poss in sorted(months.items()):
        if len(poss) < MIN_MONTH_SESSIONS:
            skipped_thin += 1
            continue
        t0 = poss[0]
        entry = idx[t0]
        expiry = (entry + timedelta(days=DTE_OPEN)).date()
        danger = windows_overlap(entry.date(), expiry, windows)
        if skip_danger and danger:
            skipped_danger += 1
            continue
        if t0 < VOL_LOOKBACK:                      # no trailing vol history yet
            skipped_vol += 1
            continue
        exit_day = entry + timedelta(days=DTE_OPEN - DTE_EXIT)
        exit_pos = int(np.searchsorted(idx.values, np.datetime64(exit_day)))
        forced_end = exit_pos >= len(idx)
        if forced_end:
            exit_pos = len(idx) - 1
        cycles.append({"month": str(p), "t0": t0, "entry": entry, "expiry": expiry,
                       "exit_pos": exit_pos, "forced_end": forced_end, "danger": danger})
    return cycles, skipped_danger, skipped_thin, skipped_vol


# ---- the simulation (copied from options_condor_study.py + peak-margin tracking) ----

def simulate(cycles, idx: pd.DatetimeIndex, closes: np.ndarray, sig: np.ndarray,
             markup: float, arm: str, reading: str):
    n = len(idx)
    day_list = [d.date() for d in idx]
    cash = POOL_START
    open_pos = []
    equity = np.full(n, POOL_START)
    peak_margin, peak_open = 0.0, 0
    rows = []
    by_entry = {}
    for c in cycles:
        by_entry.setdefault(c["t0"], []).append(c)

    for t in range(n):
        for c in by_entry.get(t, ()):
            S = float(closes[t])
            T = (c["expiry"] - day_list[t]).days / 365.0
            sig_raw = sig[t]
            if np.isnan(sig_raw):
                continue
            sigma = sig_raw * markup
            legs = build_legs(S, T, sigma)
            if legs is None:
                rows.append({"arm": arm, "markup": markup, "month": c["month"],
                             "danger": c["danger"], "entry": c["entry"], "exit": c["entry"],
                             "reason": "unbuildable",
                             "move_pct": 0.0, "credit": 0.0, "gross_credit": 0.0,
                             "pnl": 0.0, "spot0": S, "spot1": S})
                continue
            credit_ps = spread_value(S, T, sigma, legs)
            credit_recv = credit_ps * 100.0 * (1.0 - CROSS) - 4.0 * BROKERAGE_LEG
            cash += credit_recv
            open_pos.append({"c": c, "legs": legs, "credit_ps": credit_ps,
                             "credit_recv": credit_recv,
                             "gross_credit": credit_ps * 100.0,
                             "t0": t, "spot0": S})
        keep = []
        for p in open_pos:
            if t == p["t0"]:
                keep.append(p)
                continue
            S = float(closes[t])
            T = (p["c"]["expiry"] - day_list[t]).days / 365.0
            sigma = sig[t] * markup
            val = spread_value(S, T, sigma, p["legs"])
            due = t >= p["c"]["exit_pos"]
            stop_ps = (p["credit_recv"] / 100.0 if reading == "net" else p["credit_ps"])
            stop = val >= STOP_MULT * stop_ps
            if due or stop:
                payment = val * 100.0 * (1.0 + CROSS) + 4.0 * BROKERAGE_LEG
                cash -= payment
                rows.append({
                    "arm": arm, "markup": markup, "month": p["c"]["month"],
                    "danger": p["c"]["danger"],
                    "entry": p["c"]["entry"], "exit": idx[t],
                    "reason": ("stop_2x" if stop else
                               ("data_end" if p["c"]["forced_end"] else "time")),
                    "move_pct": S / p["spot0"] - 1.0,
                    "credit": p["credit_recv"], "gross_credit": p["gross_credit"],
                    "pnl": p["credit_recv"] - payment,
                    "spot0": p["spot0"], "spot1": S})
            else:
                keep.append(p)
        open_pos = keep
        mark = 0.0
        for p in open_pos:
            T = (p["c"]["expiry"] - day_list[t]).days / 365.0
            sigma = sig[t] * markup
            val = spread_value(float(closes[t]), T, sigma, p["legs"])
            mark += val * 100.0 * (1.0 + CROSS) + 4.0 * BROKERAGE_LEG
        if len(open_pos):
            margin = sum(WING * 100.0 - p["credit_recv"] for p in open_pos)
            peak_margin = max(peak_margin, margin)
            peak_open = max(peak_open, len(open_pos))
        equity[t] = cash - mark

    eq = pd.Series(equity, index=idx, name="equity")
    return eq, pd.DataFrame(rows), peak_margin, peak_open


def summarize(label: str, eq: pd.Series, rows: pd.DataFrame, days_span: float,
              peak_margin: float = 0.0, peak_open: int = 0) -> dict:
    final = float(eq.iloc[-1])
    ruined = final <= 0.0        # a broker halts this pool before it goes negative
    cagr = None if ruined else (final / POOL_START) ** (1.0 / days_span) - 1.0
    dd = float((eq / eq.cummax() - 1.0).min())
    tr = rows[rows["reason"] != "unbuildable"] if len(rows) else rows
    wins = tr[tr["pnl"] > 0] if len(tr) else tr
    tails = tr[tr["pnl"] < -STOP_MULT * tr["credit"]] if len(tr) else tr
    credits = float(tr["credit"].sum()) if len(tr) else 0.0
    losses = float(-tr[tr["pnl"] < 0]["pnl"].sum()) if len(tr) else 0.0
    # the structural statistic: gross credit written vs the $80 round-trip cost
    lt_costs = tr[tr["gross_credit"] < 8.0 * BROKERAGE_LEG] if len(tr) else tr
    return {
        "label": label, "final": final, "cagr": cagr, "maxdd": dd, "ruined": ruined,
        "cycles": len(tr), "unbuildable": int((rows["reason"] == "unbuildable").sum()) if len(rows) else 0,
        "win_rate": (len(wins) / len(tr)) if len(tr) else float("nan"),
        "credits": credits, "losses": losses,
        "tail_n": len(tails), "tail_sum": float(tails["pnl"].sum()) if len(tails) else 0.0,
        "mean_credit": float(tr["credit"].mean()) if len(tr) else 0.0,
        "median_credit": float(tr["credit"].median()) if len(tr) else 0.0,
        "max_credit": float(tr["credit"].max()) if len(tr) else 0.0,
        "mean_pnl": float(tr["pnl"].mean()) if len(tr) else 0.0,
        "n_credit_lt_costs": len(lt_costs),
        "peak_margin": peak_margin, "peak_open": peak_open,
        "rows": rows, "equity": eq,
    }


# ---- reporting helpers (copied from options_condor_study.py) --------------------

def buy_and_hold(series: pd.Series, start: str, end) -> pd.Series:
    s = series[(series.index >= start)]
    if end is not None:
        s = s[s.index <= end]
    return POOL_START * s / s.iloc[0]


def load_close(path: str, name: str) -> pd.Series:
    """RAW close; seal-gym tapes are ISO YYYY-MM-DD, VAS/PMGOLD are YYYYMMDD ints."""
    df = pd.read_csv(path)
    raw = df["Date"].astype(str)
    fmt = "%Y%m%d" if raw.iloc[0].isdigit() else "%Y-%m-%d"
    dates = pd.to_datetime(raw, format=fmt)
    s = pd.Series(df["Close"].astype(float).values, index=dates, name=name)
    return s[~s.index.duplicated(keep="last")].sort_index()


def fmt_pct(x):
    return f"{x * 100:+.2f}%"


def verdict_table(rows: list) -> pd.DataFrame:
    return pd.DataFrame([{
        "strategy": r["label"],
        "final_AUD": round(r["final"], 0),
        "CAGR_pct": ("RUINED" if r.get("ruined")
                     else round(r["cagr"] * 100.0, 2) if r.get("cagr") is not None else None),
        "maxDD_pct": round(r["maxdd"] * 100.0, 1),
        "win_rate_pct": round(r["win_rate"] * 100.0, 1) if r.get("cycles") else None,
        "cycles": r.get("cycles"),
        "peak_margin": round(r.get("peak_margin", 0.0), 0),
        "tail_n": r.get("tail_n"),
    } for r in rows])


# ---- one ticker, one window -----------------------------------------------------

def run_ticker(tkr: str, cfg: dict, idx: pd.DatetimeIndex, closes: np.ndarray,
               sig: np.ndarray, title: str, king, vas, tails_out: list,
               reading: str) -> dict:
    years = (idx[-1] - idx[0]).days / 365.25
    print("=" * 78)
    print(f"{tkr} {title}  [stop-threshold reading: {reading.upper()}]")
    print("=" * 78)
    print(f"sessions: {len(idx)}   {idx[0].date()} -> {idx[-1].date()}   ({years:.2f} years)")
    print(f"{tkr} spot {closes[0]:.2f} -> {closes[-1]:.2f}  (RAW, ex-div gaps intact)")
    sv = sig[~np.isnan(sig)]
    print(f"trailing rv{VOL_LOOKBACK} fed to the pricer: mean {sv.mean() * 100:.1f}%  "
          f"median {np.median(sv) * 100:.1f}%  last {sv[-1] * 100:.1f}%")
    print(f"calendar: {cfg['clock_line']}")
    print(f"          {cfg['results_line']}")
    print(f"          danger windows {cfg['windows']}")

    built = {}
    for arm, skip in (("A", False), ("B", True)):
        cyc, sk_d, sk_t, sk_v = build_cycles(idx, skip_danger=skip, windows=cfg["windows"])
        built[arm] = cyc
        print(f"ARM {arm}: {len(cyc)} condor cycles | skipped: {sk_d} danger-window months"
              f", {sk_t} thin months (<{MIN_MONTH_SESSIONS} sessions), {sk_v} no-vol-history")

    benchmarks = []
    if king is not None:
        benchmarks.append(summarize("KingCoin B&H (50/50 never rebalanced)", king,
                                    pd.DataFrame(columns=["reason", "credit", "pnl"]), years))
        benchmarks.append(summarize("VAS B&H", vas,
                                    pd.DataFrame(columns=["reason", "credit", "pnl"]), years))
    benchmarks.append(summarize(f"{tkr} RAW B&H (no dividends credited)",
                                pd.Series(POOL_START * closes / closes[0], index=idx),
                                pd.DataFrame(columns=["reason", "credit", "pnl"]), years))

    arms = []
    for arm in ("A", "B"):
        for mk in MARKUPS:
            eq, rows, pm, po = simulate(built[arm], idx, closes, sig, mk, arm, reading)
            arms.append(summarize(f"ARM {arm} (markup x{mk:.2f})", eq, rows, years, pm, po))

    print("\n--- THE VERDICT TABLE (all rows start at 10,000 AUD, same window) ---")
    vt = verdict_table(benchmarks + arms)
    print(vt.to_string(index=False))
    print("    RUINED = the pool's marked equity went below zero (a real broker halts "
          "the account first; CAGR is meaningless past bankruptcy)")
    print("    peak_margin = largest total spread margin held at once, vs the "
          f"${POOL_START:,.0f} pool")
    print(f"    [{FOOTER}]")

    print("\n--- THE STRUCTURAL FINDING: does the premium pay the $80 plumbing? ---")
    a = next(x for x in arms if x["label"] == f"ARM A (markup x{PRIMARY_MK:.2f})")
    print(f"mean / median / max gross credit per condor (ARM A x{PRIMARY_MK:.2f}): "
          f"${a['mean_credit'] / (1 - CROSS) + 4 * BROKERAGE_LEG:.0f} / "
          f"${a['median_credit'] / (1 - CROSS) + 4 * BROKERAGE_LEG:.0f} / "
          f"${a['max_credit'] / (1 - CROSS) + 4 * BROKERAGE_LEG:.0f}")
    print(f"condors whose gross credit could NOT pay the ~$80.4 round trip: "
          f"{a['n_credit_lt_costs']}/{a['cycles']} (ARM A x{PRIMARY_MK:.2f})")
    print(f"cycles that actually WON: {len(a['rows'][a['rows']['pnl'] > 0])}/{a['cycles']} "
          f"(ARM A x{PRIMARY_MK:.2f})")
    print(f"    [{FOOTER}]")

    print("\n--- CREDITS COLLECTED vs LOSSES PAID (the short-vol ledger) ---")
    led = pd.DataFrame([{
        "arm": r["label"], "cycles": r["cycles"],
        "mean_gross_credit": round(r["mean_credit"] / (1.0 - CROSS) + 4.0 * BROKERAGE_LEG, 0),
        "mean_net_pnl_per_cycle": round(r["mean_pnl"], 0),
        "credits_AUD": round(r["credits"], 0), "losses_AUD": round(r["losses"], 0),
        "net_AUD": round(r["credits"] - r["losses"], 0),
        "win_rate_pct": round(r["win_rate"] * 100.0, 1),
        "credit<$80RT": r["n_credit_lt_costs"],
        "tails_>2x_credit": r["tail_n"], "tail_AUD": round(r["tail_sum"], 0),
        "peak_margin": round(r["peak_margin"], 0),
    } for r in arms])
    print(led.to_string(index=False))
    print("    mean_gross_credit = the market premium written per condor; "
          "credit<$80RT = condors whose credit could not even pay the round trip")
    print(f"    [{FOOTER}]")

    print("\n--- THE CALENDAR FILTER'S MEASURED VALUE (ARM A vs ARM B) ---")
    for mk in MARKUPS:
        aa = next(x for x in arms if x["label"] == f"ARM A (markup x{mk:.2f})")
        bb = next(x for x in arms if x["label"] == f"ARM B (markup x{mk:.2f})")
        dropped = aa["rows"][(aa["rows"]["reason"] != "unbuildable")
                             & (aa["rows"]["danger"])] if len(aa["rows"]) else aa["rows"]
        avoided = float(dropped["pnl"].sum()) if len(dropped) else 0.0
        wr = (len(dropped[dropped["pnl"] > 0]) / len(dropped) * 100.0) if len(dropped) else 0.0
        a_txt = "RUINED" if aa["ruined"] else fmt_pct(aa["cagr"])
        b_txt = "RUINED" if bb["ruined"] else fmt_pct(bb["cagr"])
        f_txt = ("n/a (pool ruined)" if (aa["ruined"] or bb["ruined"])
                 else fmt_pct(bb["cagr"] - aa["cagr"]))
        print(f"markup x{mk:.2f}: ARM A {a_txt}/yr vs ARM B {b_txt}/yr "
              f"-> filter value {f_txt}/yr | "
              f"ARM A cycles {aa['cycles']} vs ARM B {bb['cycles']} | "
              f"dropped danger-window cycles earned {avoided:+,.0f} AUD inside ARM A "
              f"(win rate {wr:.0f}%) | "
              f"maxDD {aa['maxdd'] * 100:.1f}% vs {bb['maxdd'] * 100:.1f}%")

    print("\n--- TAIL LOG: every loss > 2x the credit received ---")
    mk_arms = {mk: [x for x in arms if f"x{mk:.2f}" in x["label"]] for mk in MARKUPS}
    for mk in MARKUPS:
        frames = [r["rows"][r["rows"]["pnl"] < -STOP_MULT * r["rows"]["credit"]]
                  for r in mk_arms[mk] if len(r["rows"])]
        tt = (pd.concat(frames) if frames
              else pd.DataFrame(columns=["arm", "markup", "month", "danger", "entry",
                                         "exit", "reason", "move_pct", "credit",
                                         "gross_credit", "pnl", "spot0", "spot1"]))
        tot = sum(r["tail_n"] for r in mk_arms[mk])
        tsum = sum(r["tail_sum"] for r in mk_arms[mk])
        print(f"markup x{mk:.2f}: {tot} tails, {-tsum:+,.0f} AUD total")
        if len(tt):
            worst = tt.nsmallest(3, "pnl")
            for _, w in worst.iterrows():
                print(f"    worst: ARM {w['arm']} {w['entry'].date()} -> {w['exit'].date()} "
                      f"({w['reason']}) spot {w['spot0']:.0f}->{w['spot1']:.0f} "
                      f"({w['move_pct'] * 100:+.1f}%) credit {w['gross_credit']:.0f} "
                      f"loss {-w['pnl']:.0f} AUD")
        if reading == "gross" and mk == PRIMARY_MK and "PRIMARY" in title:
            if len(tt):
                tl = tt.copy()
                tl["entry"] = tl["entry"].dt.strftime("%Y-%m-%d")
                tl["exit"] = tl["exit"].dt.strftime("%Y-%m-%d")
                tl = tl[["arm", "entry", "exit", "reason", "spot0", "spot1",
                         "move_pct", "gross_credit", "pnl"]]
                tl["move_pct"] = (tl["move_pct"] * 100).round(1)
                for col in ("spot0", "spot1", "gross_credit", "pnl"):
                    tl[col] = tl[col].round(0)
                print(tl.sort_values("pnl").to_string(index=False))
            else:
                print("    (no cycle at the primary markup ever lost more than 2x its credit)")
    tails_out.extend({"ticker": tkr, "window": title, "reading": reading,
                      **{k: v for k, v in t.items()
                         if k in ("arm", "markup", "entry", "exit",
                                  "reason", "spot0", "spot1",
                                  "move_pct", "credit", "pnl")}}
                     for mk in MARKUPS
                     for r in mk_arms[mk] if len(r["rows"])
                     for t in r["rows"][r["rows"]["pnl"] < -STOP_MULT * r["rows"]["credit"]]
                     .to_dict("records"))
    print(f"    [{FOOTER}]")

    return {"benchmarks": benchmarks, "arms": arms, "built": built, "years": years}


# ---- the judge ------------------------------------------------------------------

def build_kingcoin():
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    king_idx = vas.index.intersection(pm.index)
    king_idx = king_idx[king_idx >= GENESIS]
    v = vas.reindex(king_idx)
    g = pm.reindex(king_idx)
    units_v = POOL_START * 0.5 / v.iloc[0]
    units_p = POOL_START * 0.5 / g.iloc[0]
    king = pd.Series(units_v * v + units_p * g, index=king_idx, name="KINGCOIN_BH")
    vas_hold = buy_and_hold(v, king_idx[0], None)
    return king, vas_hold, king_idx


def main() -> None:
    king, vas_hold, king_idx = build_kingcoin()

    print("=" * 78)
    print("CBA + CSL CLEAN-PAIR IRON CONDOR STUDY - always vs quiet arms (pre-registered)")
    print("=" * 78)
    print(f"KingCoin judge : {len(king_idx)} VAS:PMGOLD shared sessions "
          f"{king_idx[0].date()} -> {king_idx[-1].date()} (owner bar 7.15%/yr, maxDD -25.6%)")
    print("construction   : 45 DTE, delta-0.20 short put/call, $5 wings (K and K+-5),")
    print(f"                 strike grid $1 below $100 / $2.50 at-above $100 (UNVERIFIED),")
    print(f"                 r={RATE * 100:.2f}%, sigma = trailing {VOL_LOOKBACK}d realized x markup "
          f"{MARKUPS}, exit 21 DTE or 2x credit, NEVER rolled")
    print(f"costs          : ${BROKERAGE_LEG:.0f}/leg/side (${BROKERAGE_LEG:.0f} x 4 legs x "
          f"2 sides = ${8 * BROKERAGE_LEG:.0f} round trip) + {CROSS * 100:.1f}% bid-ask cross both ways")
    print(f"capital        : margin = wing x 100 - credit (~$350-430/condor) on a "
          f"${POOL_START:,.0f} pool, idle cash earns nothing")
    print(f"stop readings  : both NET (2x credit after costs) and GROSS (2x market credit) run")
    print(f"                 and reported; primary tables GROSS")
    print("lib sweep claim under test: CBA ~$112 / CSL ~$161 condor credit 'PAYS' at 1 lot")

    tails = []
    results = {}
    for tkr in ("CBA", "CSL"):
        cfg = TICKERS[tkr]
        tape = load_close(cfg["csv"], tkr)
        # ---- primary window: KingCoin genesis -> last session (the verdict window)
        idx = tape.index[tape.index >= GENESIS]
        sig = sigma_series(tape.reindex(idx).values)
        for reading in STOP_READINGS:
            results[(tkr, "primary", reading)] = run_ticker(
                tkr, cfg, idx, tape.reindex(idx).values, sig,
                f"PRIMARY WINDOW - KingCoin genesis {GENESIS} -> last session",
                king, vas_hold, tails, reading)
        # ---- appendix: the full tape (declared pre-registration, tail robustness)
        sig_full = sigma_series(tape.values)
        for reading in STOP_READINGS:
            results[(tkr, "appendix", reading)] = run_ticker(
                tkr, cfg, tape.index, tape.values, sig_full,
                "APPENDIX - FULL TAPE (no VAS/PMGOLD benchmark pre-2009/2011: "
                "judged vs its own RAW B&H only)",
                None, None, tails, reading)

    km = results[("CBA", "primary", "gross")]["benchmarks"][0]
    print("\n" + "=" * 78)
    print("THE HONEST ANSWER (primary window, markup x1.15, gross stop reading)")
    print("=" * 78)
    print(f"KingCoin replay check vs the owner bar: CAGR {km['cagr'] * 100:.2f}% "
          f"(bar 7.15%), maxDD {km['maxdd'] * 100:.1f}% (bar -25.6%)")
    print(f"VAS B&H same window: "
          f"{results[('CBA', 'primary', 'gross')]['benchmarks'][1]['cagr'] * 100:.2f}%/yr")
    for tkr in ("CBA", "CSL"):
        rw = results[(tkr, "primary", "gross")]
        a = next(x for x in rw["arms"] if x["label"] == f"ARM A (markup x{PRIMARY_MK:.2f})")
        b = next(x for x in rw["arms"] if x["label"] == f"ARM B (markup x{PRIMARY_MK:.2f})")
        atxt = "RUINED" if a["ruined"] else fmt_pct(a["cagr"])
        btxt = "RUINED" if b["ruined"] else fmt_pct(b["cagr"])
        print(f"\n{tkr}: ARM A {atxt}/yr maxDD {a['maxdd'] * 100:.1f}% win "
              f"{a['win_rate'] * 100:.1f}% | ARM B {btxt}/yr maxDD {b['maxdd'] * 100:.1f}% "
              f"win {b['win_rate'] * 100:.1f}% | vs KingCoin 7.15%/yr, VAS "
              f"{rw['benchmarks'][1]['cagr'] * 100:.2f}%/yr")
        print(f"  credits collected {a['credits'] + b['credits']:,.0f} AUD vs losses paid "
              f"{a['losses'] + b['losses']:,.0f} AUD (both arms x1.15); "
              f"condors below the $80 round trip: {a['n_credit_lt_costs']}/{a['cycles']} (A), "
              f"{b['n_credit_lt_costs']}/{b['cycles']} (B); tails >2x credit "
              f"{a['tail_n'] + b['tail_n']} worth {a['tail_sum'] + b['tail_sum']:,.0f} AUD")
        if not (a["ruined"] or b["ruined"]):
            filt = b["cagr"] - a["cagr"]
            if filt > 0:
                print(f"  the measured calendar 'helped': quiet-window ARM B beat ARM A by "
                      f"{filt * 100:+.2f}%/yr — read that as ARM B bleeding slower, not as an edge")
            else:
                print(f"  the measured calendar did NOT help: ARM B underperformed ARM A by "
                      f"{-filt * 100:.2f}%/yr")
    print("\nstanding default unchanged unless an arm beat the KingCoin bar under every "
          "reading, markup and window - the verdict lines above decide that")
    print(f"\ntail log rows (both tickers, both windows, both readings, all markups): "
          f"{len(tails)}; the findings doc carries the primary-window gross-reading "
          f"x1.15 logs in full")
    print(f"\n[{FOOTER}]")


if __name__ == "__main__":
    main()
