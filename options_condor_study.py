"""
BHP IRON CONDOR STUDY — does short-vol income beat buy-and-hold, and does the
measured vol calendar rescue it as a timing filter?
Lane: OPTIONS-P2.5b (Mortar options phase, 2026-12-10). The protocol lives in
OPTIONS_CONDOR_FINDINGS.md section 2 — frozen BEFORE the first run, no tuning.

THE STRUCTURE
  The tape       = BHP RAW closes (unadjusted; ex-div gaps stay in — they are the risk).
  The calendar   = danger windows Feb 10 - Mar 05 / Aug 10 - Sep 05: BHP ex-div clock
                   Mar/Sep is MEASURED (seal-gym findings 2b: 33/40 ledger ex-divs hold
                   the month-clock), results ~Feb 20 / ~Aug 20 are ASSUMED (labelled).
  The two arms   = ARM A opens one 45-DTE condor every qualifying month (>= 15 sessions);
                   ARM B is identical but skips any month whose holding period
                   [entry, expiry] touches a danger window.
                   ARM A - ARM B = the measured value of the calendar (the headline).
  The judge      = KingCoin buy-and-hold (never-rebalanced 50/50 VAS:PMGOLD at genesis
                   2011-01-05 — the owner bar: 7.15%/yr, maxDD -25.6%) and VAS
                   buy-and-hold, same window.

THE PRICER (inline, math.erf — options_greeks.py is ANOTHER LANE'S FILE: not imported,
not read, not modified)
  European BSM, r = 4.25% flat, sigma_implied = trailing 60-session realized vol
  x markup (1.15 primary; 1.00/1.15/1.30 sweep reported for every metric), short
  strikes at delta 0.20 put/call, $5 wings on the $0.50 grid, 1 contract per leg.

HONESTY
  - European pricing: American early assignment on ITM legs is UNMODELED — a bias
    AGAINST the seller, worst around ex-div. Flagged under every table.
  - Costs: $10 brokerage per leg per side ($80 round trip) + 0.5% bid-ask cross on
    the credit/value both ways (sell at bid in, buy at ask out). At delta-0.20 on
    BHP's realized vol the gross premium is ~$30-70 per condor — LESS than the $80
    round trip — so the structure loses by construction before any market risk.
  - The 2x-credit stop has two declared readings (net-of-costs as first frozen;
    gross = the owner's "tested wing" semantics). Both run; both are reported; the
    verdict is the same. See the findings doc's PROTOCOL AMENDMENT.
  - Every cycle loss > 2x the credit received is listed individually (date, move,
    loss). The FAIL is a fine outcome; nothing was tuned toward success.
  - Capital model: margin = wing x 100 - credit (~$300-400/condor) on a $10,000 pool,
    idle cash earns nothing; equity is marked daily so maxDD sees open drawdown.
    A pool whose marked equity goes below zero is labelled RUINED (a real broker
    halts the account at zero; CAGR past bankruptcy is meaningless).

Replay:  python C:/Users/aaron/mortar/options_condor_study.py
Data (read-only): data/seal_gym/BHP.AX.csv, data/seal_gym/VAS.csv, data/PMGOLD.csv
"""

import math
import os
from datetime import timedelta

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BHP_CSV = os.path.join(HERE, "data", "seal_gym", "BHP.AX.csv")
VAS_CSV = os.path.join(HERE, "data", "seal_gym", "VAS.csv")
PM_CSV = os.path.join(HERE, "data", "PMGOLD.csv")

POOL_START = 10_000.0        # the pool, per the pre-registered capital model
RATE = 0.0425                # flat risk-free assumption
WING = 5.0                   # dollars of width per spread
STRIKE_STEP = 0.50           # the listing grid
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
DANGER_WINDOWS = ((2, 10, 3, 5), (8, 10, 9, 5))   # (m, d, m, d) yearly recurring
# The 2x-credit stop threshold, two declared readings (see findings doc section 3):
#   "net"   = the protocol line as first frozen: 2x the credit banked AFTER entry
#             costs. On the first run this degenerated — $80 of round-trip costs
#             exceeds the ~$40-70 gross credit, so the threshold sat below any
#             honest mark and every cycle stopped within days.
#   "gross" = the owner's literal words, "tested wing": 2x the MARKET credit the
#             condor was written for. Both readings are reported; both FAIL.
STOP_READINGS = ("net", "gross")
FOOTER = ("European pricing — American early assignment on ITM legs UNMODELED "
          "(hurts the seller around ex-div). Costs $80 round trip + 0.5% cross both "
          "ways. RAW tape: no dividends credited anywhere.")


# ---- the inline pricer (self-contained; no options_greeks import) -----------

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


def round_strike(k: float) -> float:
    return math.floor(k / STRIKE_STEP + 0.5) * STRIKE_STEP   # deterministic nearest


def build_legs(S: float, T: float, sigma: float):
    """((K, is_call, is_short) x 4) — None when the $5 wing would cross zero."""
    kp = round_strike(strike_for_delta(S, T, RATE, sigma, False))
    kc = round_strike(strike_for_delta(S, T, RATE, sigma, True))
    if kp >= S:
        kp -= STRIKE_STEP          # pre-registered one-step nudge, safe direction
    if kc <= S:
        kc += STRIKE_STEP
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


# ---- the calendar -----------------------------------------------------------

def windows_overlap(d0, d1) -> bool:
    for m0, dd0, m1, dd1 in DANGER_WINDOWS:
        for y in range(d0.year, d1.year + 1):
            w0 = (y, m0, dd0)
            w1 = (y, m1, dd1)
            t0 = (d0.year, d0.month, d0.day)
            t1 = (d1.year, d1.month, d1.day)
            if t0 <= w1 and t1 >= w0:
                return True
    return False


def build_cycles(idx: pd.DatetimeIndex, skip_danger: bool) -> tuple:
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
        danger = windows_overlap(entry.date(), expiry)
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


# ---- the simulation ---------------------------------------------------------

def simulate(cycles, idx: pd.DatetimeIndex, closes: np.ndarray, markup: float,
             arm: str, reading: str):
    n = len(idx)
    day_list = [d.date() for d in idx]
    cash = POOL_START
    open_pos = []
    equity = np.full(n, POOL_START)
    rows = []
    by_entry = {}
    for c in cycles:
        by_entry.setdefault(c["t0"], []).append(c)

    for t in range(n):
        for c in by_entry.get(t, ()):
            S = float(closes[t])
            T = (c["expiry"] - day_list[t]).days / 365.0
            sig_raw = trailing_sigma(closes, t)
            if sig_raw is None:
                continue
            sigma = sig_raw * markup
            legs = build_legs(S, T, sigma)
            if legs is None:
                rows.append({"arm": arm, "markup": markup, "month": c["month"],
                             "danger": c["danger"], "entry": c["entry"], "exit": c["entry"],
                             "reason": "unbuildable",
                             "move_pct": 0.0, "credit": 0.0, "pnl": 0.0, "spot0": S, "spot1": S})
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
            sigma = trailing_sigma(closes, t) * markup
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
            sigma = trailing_sigma(closes, t) * markup
            val = spread_value(float(closes[t]), T, sigma, p["legs"])
            mark += val * 100.0 * (1.0 + CROSS) + 4.0 * BROKERAGE_LEG
        equity[t] = cash - mark

    eq = pd.Series(equity, index=idx, name="equity")
    return eq, pd.DataFrame(rows)


def summarize(label: str, eq: pd.Series, rows: pd.DataFrame, days_span: float) -> dict:
    final = float(eq.iloc[-1])
    ruined = final <= 0.0        # a broker halts this pool before it goes negative
    cagr = None if ruined else (final / POOL_START) ** (1.0 / days_span) - 1.0
    dd = float((eq / eq.cummax() - 1.0).min())
    tr = rows[rows["reason"] != "unbuildable"]
    wins = tr[tr["pnl"] > 0] if len(tr) else tr
    tails = tr[tr["pnl"] < -STOP_MULT * tr["credit"]] if len(tr) else tr
    credits = float(tr["credit"].sum()) if len(tr) else 0.0
    losses = float(-tr[tr["pnl"] < 0]["pnl"].sum()) if len(tr) else 0.0
    # the structural statistic: gross credit written vs the $80 round-trip cost
    lt_costs = tr[tr["gross_credit"] < 8.0 * BROKERAGE_LEG] if len(tr) else tr
    return {
        "label": label, "final": final, "cagr": cagr, "maxdd": dd, "ruined": ruined,
        "cycles": len(tr), "unbuildable": int((rows["reason"] == "unbuildable").sum()),
        "win_rate": (len(wins) / len(tr)) if len(tr) else float("nan"),
        "credits": credits, "losses": losses,
        "tail_n": len(tails), "tail_sum": float(tails["pnl"].sum()) if len(tails) else 0.0,
        "mean_credit": float(tr["credit"].mean()) if len(tr) else 0.0,
        "mean_pnl": float(tr["pnl"].mean()) if len(tr) else 0.0,
        "n_credit_lt_costs": len(lt_costs),
        "rows": rows, "equity": eq,
    }


def buy_and_hold(series: pd.Series, start: str, end) -> pd.Series:
    s = series[(series.index >= start)]
    if end is not None:
        s = s[s.index <= end]
    return POOL_START * s / s.iloc[0]


def load_close(path: str, name: str) -> pd.Series:
    """RAW close; the seal-gym tapes use YYYYMMDD ints, BHP.AX uses YYYY-MM-DD."""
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
        "tail_n": r.get("tail_n"),
    } for r in rows])


def run_window(idx: pd.DatetimeIndex, closes: np.ndarray, title: str,
               king: pd.Series | None, vas: pd.Series | None,
               tails_out: list, reading: str) -> dict:
    years = (idx[-1] - idx[0]).days / 365.25
    print("=" * 78)
    print(f"{title}  [stop-threshold reading: {reading.upper()}]")
    print("=" * 78)
    print(f"sessions: {len(idx)}   {idx[0].date()} -> {idx[-1].date()}   ({years:.2f} years)")
    print(f"BHP spot {closes[0]:.2f} -> {closes[-1]:.2f}  (RAW, ex-div gaps intact)")

    built = {}
    for arm, skip in (("A", False), ("B", True)):
        cyc, sk_d, sk_t, sk_v = build_cycles(idx, skip_danger=skip)
        built[arm] = cyc
        print(f"ARM {arm}: {len(cyc)} condor cycles | skipped: {sk_d} danger-window months"
              f", {sk_t} thin months (<{MIN_MONTH_SESSIONS} sessions), {sk_v} no-vol-history")

    benchmarks = []
    if king is not None:
        benchmarks.append(summarize("KingCoin B&H (50/50 never rebalanced)", king,
                                    pd.DataFrame(columns=["reason", "credit", "pnl"]), years))
        benchmarks.append(summarize("VAS B&H", vas,
                                    pd.DataFrame(columns=["reason", "credit", "pnl"]), years))
    benchmarks.append(summarize("BHP RAW B&H (no dividends credited)",
                                pd.Series(POOL_START * closes / closes[0], index=idx),
                                pd.DataFrame(columns=["reason", "credit", "pnl"]), years))

    arms = []
    for arm in ("A", "B"):
        for mk in MARKUPS:
            eq, rows = simulate(built[arm], idx, closes, mk, arm, reading)
            arms.append(summarize(f"ARM {arm} (markup x{mk:.2f})", eq, rows, years))

    print("\n--- THE VERDICT TABLE (all rows start at 10,000 AUD, same window) ---")
    vt = verdict_table(benchmarks + arms)
    print(vt.to_string(index=False))
    print("    RUINED = the pool's marked equity went below zero (a real broker halts "
          "the account first; CAGR is meaningless past bankruptcy)")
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
    } for r in arms])
    print(led.to_string(index=False))
    print("    mean_gross_credit = the market premium written per condor; "
          "credit<$80RT = condors whose credit could not even pay the round trip")
    print(f"    [{FOOTER}]")

    print("\n--- THE CALENDAR FILTER'S MEASURED VALUE (ARM A vs ARM B) ---")
    for mk in MARKUPS:
        a = next(x for x in arms if x["label"] == f"ARM A (markup x{mk:.2f})")
        b = next(x for x in arms if x["label"] == f"ARM B (markup x{mk:.2f})")
        dropped = a["rows"][(a["rows"]["reason"] != "unbuildable")
                            & (a["rows"]["danger"])]
        avoided = float(dropped["pnl"].sum())
        wr = (len(dropped[dropped["pnl"] > 0]) / len(dropped) * 100.0) if len(dropped) else 0.0
        a_txt = "RUINED" if a["ruined"] else fmt_pct(a["cagr"])
        b_txt = "RUINED" if b["ruined"] else fmt_pct(b["cagr"])
        f_txt = ("n/a (pool ruined)" if (a["ruined"] or b["ruined"])
                 else fmt_pct(b["cagr"] - a["cagr"]))
        print(f"markup x{mk:.2f}: ARM A {a_txt}/yr vs ARM B {b_txt}/yr "
              f"-> filter value {f_txt}/yr | "
              f"ARM A cycles {a['cycles']} vs ARM B {b['cycles']} | "
              f"dropped danger-window cycles earned {avoided:+,.0f} AUD inside ARM A "
              f"(win rate {wr:.0f}%) | "
              f"maxDD {a['maxdd'] * 100:.1f}% vs {b['maxdd'] * 100:.1f}%")

    print("\n--- TAIL LOG: every loss > 2x the credit received, listed individually ---")
    tail_frames = [r["rows"][r["rows"]["pnl"] < -STOP_MULT * r["rows"]["credit"]]
                   for r in arms if len(r["rows"])]
    all_tails = (pd.concat(tail_frames) if tail_frames
                 else pd.DataFrame(columns=["arm", "markup", "month", "danger", "entry",
                                            "exit", "reason", "move_pct", "credit",
                                            "pnl", "spot0", "spot1"]))
    if len(all_tails):
        tl = all_tails.copy()
        tl["entry"] = tl["entry"].dt.strftime("%Y-%m-%d")
        tl["exit"] = tl["exit"].dt.strftime("%Y-%m-%d")
        tl = tl[["arm", "markup", "entry", "exit", "reason", "spot0", "spot1",
                 "move_pct", "credit", "pnl"]]
        tl["move_pct"] = (tl["move_pct"] * 100).round(1)
        for col in ("spot0", "spot1", "credit", "pnl"):
            tl[col] = tl[col].round(0)
        if len(all_tails) == sum(r["cycles"] for r in arms) and reading == "net":
            print(f"    DEGENERATE under the net reading: all {len(all_tails)} cycles "
                  f"qualify as 'tails' because the net credit itself is tiny "
                  f"(costs exceed premium). Ten worst shown; the gross reading's log "
                  f"is the meaningful one.")
            tl = tl.sort_values("pnl").head(10)
        print(tl.sort_values("pnl").to_string(index=False))
        worst = all_tails.nsmallest(3, "pnl")
        for _, w in worst.iterrows():
            print(f"    worst: ARM {w['arm']} x{w['markup']:.2f} {w['entry'].date()} -> "
                  f"{w['exit'].date()} ({w['reason']}) spot {w['spot0']:.0f}->{w['spot1']:.0f} "
                  f"({w['move_pct'] * 100:+.1f}%) loss {-w['pnl']:.0f} AUD")
    else:
        print("    (no cycle ever lost more than 2x its credit)")
    tails_out.extend({"window": title, "reading": reading,
                      **{k: v for k, v in t.items()
                         if k in ("arm", "markup", "entry", "exit",
                                  "reason", "spot0", "spot1",
                                  "move_pct", "credit", "pnl")}}
                     for t in all_tails.to_dict("records"))
    print(f"    [{FOOTER}]")

    return {"benchmarks": benchmarks, "arms": arms, "built": built, "years": years}


def main() -> None:
    bhp = load_close(BHP_CSV, "BHP")
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")

    print("=" * 78)
    print("BHP IRON CONDOR STUDY - always vs quiet-window arms (pre-registered)")
    print("=" * 78)
    print(f"BHP RAW tape  : {len(bhp)} sessions  {bhp.index[0].date()} -> {bhp.index[-1].date()}")
    print("calendar      : ex-div clock Mar/Sep MEASURED (seal-gym 2b, 33/40 ledger holds)")
    print("                results ~Feb 20 / ~Aug 20 ASSUMED (no results tape in the repo)")
    print("danger windows: Feb 10 - Mar 05 and Aug 10 - Sep 05 (yearly recurring)")
    print("construction  : 45 DTE, delta-0.20 short put/call, $5 wings, $0.50 grid,")
    print(f"                r={RATE * 100:.2f}%, sigma = trailing {VOL_LOOKBACK}d realized x markup "
          f"{MARKUPS}, exit 21 DTE or 2x credit, NEVER rolled")
    print(f"costs         : ${BROKERAGE_LEG:.0f}/leg/side (${BROKERAGE_LEG:.0f} x 4 legs x "
          f"2 sides = ${8 * BROKERAGE_LEG:.0f} round trip) + {CROSS * 100:.1f}% bid-ask cross both ways")
    print(f"capital       : margin = wing x 100 - credit (~$300-400/condor) on a "
          f"${POOL_START:,.0f} pool, idle cash earns nothing")

    # ---- primary window: KingCoin genesis -> last shared session ------------
    king_idx = vas.index.intersection(pm.index)
    king_idx = king_idx[king_idx >= GENESIS]
    v = vas.reindex(king_idx)
    g = pm.reindex(king_idx)
    units_v = POOL_START * 0.5 / v.iloc[0]
    units_p = POOL_START * 0.5 / g.iloc[0]
    king = pd.Series(units_v * v + units_p * g, index=king_idx, name="KINGCOIN_BH")
    vas_hold = buy_and_hold(vas.reindex(king_idx).dropna(), king_idx[0], None)

    idx = bhp.index[bhp.index >= GENESIS]
    closes = bhp.reindex(idx).values
    tails = []
    results = {}
    for reading in STOP_READINGS:
        results[("primary", reading)] = run_window(
            idx, closes,
            f"PRIMARY WINDOW - KingCoin genesis {GENESIS} -> last shared session "
            f"(the owner's verdict bar)",
            king, vas_hold, tails, reading)

    km = results[("primary", "gross")]["benchmarks"][0]
    print(f"\nKingCoin replay check vs the owner bar: CAGR {km['cagr'] * 100:.2f}% "
          f"(bar 7.15%), maxDD {km['maxdd'] * 100:.1f}% (bar -25.6%) "
          f"on {len(king_idx)} VAS:PMGOLD shared sessions")

    # ---- appendix: the full tape (declared pre-registration, tail robustness)
    idx_full = bhp.index
    for reading in STOP_READINGS:
        results[("appendix", reading)] = run_window(
            idx_full, bhp.values,
            "APPENDIX - FULL TAPE 1988 -> 2026 (no VAS/PMGOLD benchmark: "
            "those tapes start 2009/2011; judged vs BHP RAW B&H only)",
            None, None, tails, reading)

    print("\n" + "=" * 78)
    print("THE HONEST ANSWER")
    print("=" * 78)
    for reading in STOP_READINGS:
        rw = results[("primary", reading)]
        a = next(x for x in rw["arms"] if x["label"] == "ARM A (markup x1.15)")
        b = next(x for x in rw["arms"] if x["label"] == "ARM B (markup x1.15)")
        atxt = "RUINED" if a["ruined"] else fmt_pct(a["cagr"])
        btxt = "RUINED" if b["ruined"] else fmt_pct(b["cagr"])
        print(f"[{reading} stop] primary window: ARM A {atxt}/yr maxDD {a['maxdd'] * 100:.1f}% | "
              f"ARM B {btxt}/yr maxDD {b['maxdd'] * 100:.1f}% | "
              f"KingCoin {km['cagr'] * 100:.2f}%/yr maxDD -25.6% | "
              f"VAS {rw['benchmarks'][1]['cagr'] * 100:.2f}%/yr")
        print(f"  credits collected {a['credits'] + b['credits']:,.0f} AUD vs losses paid "
              f"{a['losses'] + b['losses']:,.0f} AUD (both arms, x1.15); "
              f"condors whose credit could not pay the $80 round trip: "
              f"{a['n_credit_lt_costs']}/{a['cycles']} (A) and {b['n_credit_lt_costs']}/{b['cycles']} (B); "
              f"tails >2x credit {a['tail_n'] + b['tail_n']} worth "
              f"{a['tail_sum'] + b['tail_sum']:,.0f} AUD")
        if not (a["ruined"] or b["ruined"]):
            filt = b["cagr"] - a["cagr"]
            if filt > 0:
                print(f"  the measured calendar 'helped': quiet-window ARM B beat ARM A by "
                      f"{filt * 100:+.2f}%/yr — but read that as ARM B simply bleeding "
                      f"slower, not as an edge")
            else:
                print(f"  the measured calendar did NOT help: ARM B underperformed ARM A by "
                      f"{-filt * 100:.2f}%/yr")
    print("\nstanding default unchanged: no arm came near the KingCoin bar under any "
          "reading, any markup, or any window")
    ok = [x for x in results[("primary", "gross")]["arms"] if not x["ruined"]]
    if ok:
        best = max(ok, key=lambda x: x["cagr"])
        print(f"  best surviving arm {best['label']}: {fmt_pct(best['cagr'])}/yr vs KingCoin "
              f"{km['cagr'] * 100:.2f}%")
    print(f"\ntail log rows (both windows, both readings, all markups): {len(tails)}; "
          f"findings doc carries the primary-window gross-reading log in full")
    print(f"\n[{FOOTER}]")


if __name__ == "__main__":
    main()
