"""
BHP THE WHEEL — does the cash-secured-put -> covered-call loop beat buy-and-hold?
Lane: BHP-WHEEL (Mortar options phase, P2, pre-registered 2026-12).

THE LOOP
  Sell one cash-secured put (45 calendar DTE, delta-0.30). If it expires
  worthless, keep the credit and repeat. If assigned, hold 100 shares, collect
  BHP's dividends, and sell one covered call (30 calendar DTE, delta-0.30)
  every cycle until called away. Rinse. The wheel is SHORT-vol income: it
  collects the volatility risk premium in calm tapes and eats FULL drawdowns
  when assigned into crashes (BHP fell ~40% Feb-Mar 2020 — the loop is
  guaranteed to be holding shares into exactly that window).

THE QUESTION
  Does the loop beat buy-and-hold? Judged (owner law) against KingCoin
  buy-and-hold — the never-rebalanced 50/50 VAS:PMGOLD pool, 7.15%/yr,
  maxDD -25.6% (replayable: 50/50 at genesis 2011-01-05 over shared sessions)
  — AND against VAS buy-and-hold over the SAME window. Standing default is
  NO OPTIONS: the wheel earns a place only by beating both.

THE HONESTY
  Premiums are PROXY-GRADE: inline Black-Scholes (own ~30 lines, math.erf —
  options_greeks.py is ANOTHER LANE'S FILE and is NOT imported, NOT read, NOT
  modified), r = 4.25% (RBA cash-rate assumption), sigma_implied = trailing
  60-session realized vol x markup, swept 1.00 / 1.15 / 1.30 — three columns,
  no cherry-picking. Assignment AT EXPIRY ONLY (European approximation):
  American early assignment on short calls before ex-div is UNMODELED and the
  footnote hangs under every table. The FAIL is a fine outcome; nothing is
  tuned toward success.

Replay:  python C:/Users/aaron/mortar/options_wheel_study.py
Data (read-only): data/seal_gym/BHP.AX.csv (RAW unadjusted closes — ex-div
  gaps are visible and that is information; the contract's "BHP.csv" is this
  file), data/seal_gym/BHP.AX_divledger.csv (the ex-div CALENDAR only),
  data/seal_gym/VAS.csv, data/PMGOLD.csv — the KingCoin legs.
"""

import math
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BHP_CSV = os.path.join(HERE, "data", "seal_gym", "BHP.AX.csv")
DIV_CSV = os.path.join(HERE, "data", "seal_gym", "BHP.AX_divledger.csv")
VAS_CSV = os.path.join(HERE, "data", "seal_gym", "VAS.csv")
PM_CSV = os.path.join(HERE, "data", "PMGOLD.csv")

POOL_START = 10_000.0         # the $10,000 pool (capital model)
CONTRACT = 100                # shares per ASX option contract
STRIKE_STEP = 0.50            # BHP strikes are $0.50-spaced near the money
CSP_DTE = 45                  # calendar days to expiry, short put
CC_DTE = 30                   # calendar days to expiry, covered call
TARGET_DELTA = 0.30           # both legs
R_RATE = 0.0425               # RBA cash-rate assumption, flat through history
RV_WINDOW = 60                # trailing realized-vol window (sessions)
MARKUPS = (1.00, 1.15, 1.30)  # implied-over-realized sweep, no cherry-picking
HEADLINE_MARKUP = 1.15        # the standard markup assumption, headline column
LEG_FEE = 10.0                # $10 brokerage per leg per side
BID_ASK = 0.005               # 0.5% of premium, haircut on every credit
DD_TAIL = -0.20               # tail log threshold: pool 20% off its peak
PMGOLD_GENESIS = "2011-01-05"  # the benchmarkable span starts here (PM tape)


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


def load_exdiv_calendar(path: str) -> pd.Series:
    """Ledger date -> dividend amount per share. Used as the ex-div CALENDAR;
    the cash credited follows the pre-registered rule in run_wheel (rule A)
    with rule B (ledger amounts) as the declared accuracy variant."""
    df = pd.read_csv(path)
    dates = pd.to_datetime(df["Date"])
    s = pd.Series(df["Amount_AUD"].astype(float).values, index=dates, name="div")
    return s[~s.index.duplicated(keep="last")].sort_index()


def cagr(series: pd.Series) -> float:
    years = (series.index[-1] - series.index[0]).days / 365.25
    return (series.iloc[-1] / series.iloc[0]) ** (1.0 / years) - 1.0


def max_drawdown(series: pd.Series) -> float:
    return float((series / series.cummax() - 1.0).min())


# ------------------------------------------------------- proxy-grade pricing
def ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def ncdf_inv(p: float) -> float:
    """Inverse normal CDF (Acklam's rational approximation), one erf polish."""
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411565e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00)
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        x = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    elif p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        x = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    else:
        q = p - 0.5
        r = q * q
        x = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
            (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
    err = ncdf(x) - p                       # one Halley polish on our own erf
    err = err * math.sqrt(2.0 * math.pi) * math.exp(0.5 * x * x)
    return x - err / (1.0 + 0.5 * x * err)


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


def put_strike_delta(S: float, T: float, r: float, sigma: float,
                     delta: float = TARGET_DELTA) -> float:
    """Closed form: put delta N(-d1) = delta => d1 = -z (z = Phi^-1(delta) < 0)
    =>  K = S*exp(+z*sigma*sqrt(T) + (r+sig^2/2)T), strike BELOW spot."""
    z = ncdf_inv(delta)                                   # z = -0.52440 for 0.30
    return S * math.exp(z * sigma * math.sqrt(T) + (r + 0.5 * sigma * sigma) * T)


def call_strike_delta(S: float, T: float, r: float, sigma: float,
                      delta: float = TARGET_DELTA) -> float:
    """Closed form: call delta N(d1) = delta => d1 = z < 0
    =>  K = S*exp(-z*sigma*sqrt(T) + (r+sig^2/2)T), strike ABOVE spot."""
    z = ncdf_inv(delta)
    return S * math.exp(-z * sigma * math.sqrt(T) + (r + 0.5 * sigma * sigma) * T)


def round_strike(K: float) -> float:
    return math.floor(K / STRIKE_STEP + 0.5) * STRIKE_STEP   # nearest $0.50


def trailing_rv(close: np.ndarray, i: int, window: int = RV_WINDOW) -> float:
    """Annualized realized vol of the last `window` log returns ending at i."""
    logs = np.diff(np.log(close[i - window:i + 1]))
    return float(np.std(logs, ddof=0) * math.sqrt(252.0))


def rv_series(close: np.ndarray) -> np.ndarray:
    """Vectorized trailing_rv for every session (matches the loop, spot-checked)."""
    lr = pd.Series(np.diff(np.log(close)))
    out = np.full(len(close), np.nan)
    out[1:] = lr.rolling(RV_WINDOW).std(ddof=0).to_numpy() * math.sqrt(252.0)
    return out


# ------------------------------------------------------------- the dividends
def build_div_arrays(dates: pd.DatetimeIndex, close: np.ndarray,
                     ledger: pd.Series):
    """Map each ledger ex-div date to its tape session. Rule A (the contract's
    rule): the credited dividend is the RAW gap drop prev_close - close,
    floored at 0 (a dividend is never negative). Rule B (accuracy variant):
    the ledger amount itself — the cash a real holder of 100 shares receives
    regardless of how the market moved that day. Returns (ruleA, ruleB,
    diag) where diag reports the rule's known leakage."""
    arr_a = np.zeros(len(dates))
    arr_b = np.zeros(len(dates))
    mapped, gaps, amounts = 0, [], []
    for d, amt in ledger.items():
        j = int(dates.searchsorted(d, side="left"))
        if j <= 0 or j >= len(dates):
            continue
        gap = float(close[j - 1] - close[j])
        arr_a[j] += max(gap, 0.0)                 # rule A: the gap drop
        arr_b[j] += float(amt)                    # rule B: the ledger cash
        mapped += 1
        gaps.append(gap)
        amounts.append(float(amt))
    gaps, amounts = np.array(gaps), np.array(amounts)
    diag = {
        "ledger_dates": len(ledger), "mapped": mapped,
        "neg_gap_pct": float((gaps <= 0).mean()) * 100.0,
        "sum_ruleA": float(arr_a.sum()), "sum_ruleB": float(amounts.sum()),
    }
    pos = gaps > 0
    diag["median_gap_over_amount"] = (
        float(np.median(gaps[pos] / amounts[pos])) if pos.any() else float("nan"))
    return arr_a, arr_b, diag


# --------------------------------------------------------------- the wheel
def expiry_index(dates: pd.DatetimeIndex, i: int, dte: int) -> int:
    """First tape session on/after start + `dte` calendar days (the European
    settlement session). If past the tape, the last session."""
    e = int(dates.searchsorted(dates[i] + pd.Timedelta(days=dte), side="left"))
    return min(e, len(dates) - 1)


def run_wheel(close: np.ndarray, dates: pd.DatetimeIndex, rv: np.ndarray,
              div_arr: np.ndarray, start_i: int, markup: float) -> dict:
    """The mechanical loop. One contract, cash-secured only, $10,000 pool.
    Marks are the inline BS value of the open short option re-marked at the
    CURRENT trailing rv x markup (one consistent inline world, house rule) so
    maxDD sees intra-cycle drawdown. div_arr is the per-session per-share
    dividend credited while holding: rule A (gap drop, the contract's rule)
    or rule B (ledger amounts, declared accuracy variant)."""
    div = div_arr
    n = len(close)
    cash = POOL_START
    holding = False
    eq = np.full(n, np.nan)
    cycles, round_trips = [], []
    leg_fees = spread_cost = prem_put = prem_call = divs = 0.0
    share_realized = 0.0
    hold_sessions = 0
    open_trip = None
    i = start_i
    while i < n:
        if i >= n - 1 and not holding:
            eq[n - 1] = cash
            break
        S = float(close[i])
        sigma = rv[i] * markup
        assert sigma == sigma and sigma > 0, f"no vol history at {dates[i].date()}"

        if not holding:
            # ---- CSP leg: cash-secured put, 45 calendar DTE, delta-0.30 ----
            K = round_strike(put_strike_delta(S, CSP_DTE / 365.0, R_RATE, sigma))
            if K >= S:                       # keep the strike OTM, mechanical
                K -= STRIKE_STEP
            prem = bs_put(S, K, CSP_DTE / 365.0, R_RATE, sigma)
            gross = CONTRACT * prem
            credit = gross * (1.0 - BID_ASK) - LEG_FEE
            cash += credit
            leg_fees += LEG_FEE
            spread_cost += gross * BID_ASK
            prem_put += gross
            eq[i] = cash - CONTRACT * prem   # mark the fresh short put
            e = expiry_index(dates, i, CSP_DTE)
            cyc = {"phase": "CSP", "start_i": i, "expiry_i": e, "S": S, "K": K,
                   "sigma": sigma, "credit": credit, "assigned": False,
                   "outcome": "open"}
            for t in range(i + 1, e + 1):
                Tt = max((dates[i] + pd.Timedelta(days=CSP_DTE)
                          - dates[t]).days, 0) / 365.0
                mark = bs_put(float(close[t]), K, Tt, R_RATE, rv[t] * markup)
                eq[t] = cash - CONTRACT * mark
            S_e = float(close[e])
            if S_e >= K:
                cyc["outcome"] = "expired"
                eq[e] = cash
                cycles.append(cyc)
                i = e + 1
                continue
            # ---- ASSIGNED at expiry: buy 100 shares at K, $10 share leg ----
            cash -= CONTRACT * K + LEG_FEE
            leg_fees += LEG_FEE
            assert cash >= -1e-9, f"pool went negative at {dates[e].date()}"
            holding = True
            hold_sessions += 1          # session e closes with shares held
            cyc["assigned"] = True
            cyc["outcome"] = "assigned"
            cyc["assign_i"] = e
            open_trip = {"assign_date": dates[e], "K_assign": K,
                         "credit_at_assign": credit}
            eq[e] = cash + CONTRACT * S_e
            cycles.append(cyc)
            i = e + 1
        else:
            # ---- covered call leg: 30 calendar DTE, delta-0.30 ----
            hold_sessions += 1
            K = round_strike(call_strike_delta(S, CC_DTE / 365.0, R_RATE, sigma))
            if K <= S:                       # keep the strike OTM, mechanical
                K += STRIKE_STEP
            prem = bs_call(S, K, CC_DTE / 365.0, R_RATE, sigma)
            gross = CONTRACT * prem
            credit = gross * (1.0 - BID_ASK) - LEG_FEE
            cash += credit
            leg_fees += LEG_FEE
            spread_cost += gross * BID_ASK
            prem_call += gross
            if div[i] > 0.0:                 # ex-div lands on a cycle start
                cash += CONTRACT * div[i]
                divs += CONTRACT * div[i]
            eq[i] = cash - CONTRACT * prem + CONTRACT * S
            e = expiry_index(dates, i, CC_DTE)
            cyc = {"phase": "CC", "start_i": i, "expiry_i": e, "S": S, "K": K,
                   "sigma": sigma, "credit": credit, "called": False,
                   "outcome": "open"}
            for t in range(i + 1, e + 1):
                Tt = max((dates[i] + pd.Timedelta(days=CC_DTE)
                          - dates[t]).days, 0) / 365.0
                mark = bs_call(float(close[t]), K, Tt, R_RATE, rv[t] * markup)
                if div is not None and div[t] > 0.0:      # holding on ex-div
                    cash += CONTRACT * div[t]
                    divs += CONTRACT * div[t]
                eq[t] = cash - CONTRACT * mark + CONTRACT * float(close[t])
            hold_sessions += max(e - i, 0)
            S_e = float(close[e])
            if S_e <= K:
                cyc["outcome"] = "expired"
                eq[e] = cash + CONTRACT * S_e
                cycles.append(cyc)
                i = e + 1
                continue
            # ---- CALLED AWAY at expiry: sell 100 shares at K, $10 leg ----
            cash += CONTRACT * K - LEG_FEE
            leg_fees += LEG_FEE
            holding = False
            cyc["called"] = True
            cyc["outcome"] = "called"
            realized = CONTRACT * (K - open_trip["K_assign"])
            share_realized += realized
            round_trips.append({**open_trip, "exit_date": dates[e],
                                "K_exit": K, "realized": realized})
            open_trip = None
            eq[e] = cash
            cycles.append(cyc)
            i = e + 1

    if open_trip is not None:                # still holding at the tape end
        open_mark = CONTRACT * (float(close[n - 1]) - open_trip["K_assign"])
    else:
        open_mark = 0.0
    equity = pd.Series(eq[start_i:], index=dates[start_i:], name="WHEEL_POOL")
    csp = [c for c in cycles if c["phase"] == "CSP"]
    cc = [c for c in cycles if c["phase"] == "CC"]
    return {
        "equity": equity, "cycles": cycles, "round_trips": round_trips,
        "start_i": start_i,
        "final": float(equity.iloc[-1]), "open_mark": open_mark,
        "open_trip": open_trip, "holding_at_end": holding,
        "n_csp": len(csp), "n_cc": len(cc),
        "n_assigned": sum(1 for c in csp if c["assigned"]),
        "n_called": sum(1 for c in cc if c["called"]),
        "prem_put": prem_put, "prem_call": prem_call,
        "leg_fees": leg_fees, "spread_cost": spread_cost,
        "dividends": divs, "share_realized": share_realized,
        "hold_sessions": hold_sessions,
        "sessions": len(equity),
        "identity": (POOL_START + prem_put + prem_call + divs + share_realized
                     + open_mark - leg_fees - spread_cost),
    }


def tail_log(res: dict) -> list:
    """Every cycle whose ENDING session leaves the pool >20% below its peak.
    Mandatory accounting; assignment price = the entry K of the share position
    in force (open round trip) or most recently completed at that date."""
    eq = res["equity"]
    start_i = res["start_i"]
    peak = eq.cummax()
    dd = eq / peak - 1.0
    trips = list(res["round_trips"])
    open_trip = res["open_trip"]
    out = []
    for c in res["cycles"]:
        pos = c["expiry_i"] - start_i
        if pos < 0 or pos >= len(dd):
            continue
        d = float(dd.iloc[pos])
        if d > DD_TAIL:
            continue
        date = eq.index[pos]
        trip = None
        done = [t for t in trips if t["assign_date"] <= date]
        if done:
            trip = done[-1]
        if open_trip is not None and open_trip["assign_date"] <= date:
            trip = open_trip
        out.append({
            "end_date": date, "phase": c["phase"],
            "outcome": c["outcome"], "dd_pct": d * 100.0,
            "assigned_at": None if trip is None else trip["assign_date"],
            "K_assign": None if trip is None else trip["K_assign"],
            "pool": float(eq.iloc[pos]),
        })
    return out


# ------------------------------------------------------------- the benchmarks
def kingcoin_hold(vas: pd.Series, pm: pd.Series, t0, t1) -> pd.Series:
    """KingCoin = the never-rebalanced 50/50 VAS:PMGOLD pool: 50/50 at the
    span's first shared session, then drift forever (Amendment I). RAW closes,
    no distributions reinvested — the owner's replayable bar."""
    sh = pd.concat([vas, pm], axis=1, join="inner").dropna().loc[t0:t1]
    uv = POOL_START * 0.5 / sh["VAS"].iloc[0]
    up = POOL_START * 0.5 / sh["PMGOLD"].iloc[0]
    return uv * sh["VAS"] + up * sh["PMGOLD"]


def hold_series(src: pd.Series, t0, t1) -> pd.Series:
    v = src.loc[t0:t1]
    return POOL_START * v / v.iloc[0]


# ----------------------------------------------------------------- reporting
def table_footer() -> str:
    return ("  ^ premiums PROXY-GRADE (inline BS, rv60 x markup); assignment AT"
            "\n  EXPIRY ONLY; American early assignment on short calls before"
            "\n  ex-div is UNMODELED — known bias FOR the wheel, worst on ex-div weeks")


def print_protocol() -> None:
    print("--- THE PROTOCOL (pre-registered; run exactly as written) ---")
    for line in (
        "1 universe  : BHP RAW unadjusted closes, first session to last",
        "2 cycle     : at each cycle-start close sell 1 cash-secured put, 45",
        "              calendar DTE, strike at put delta-0.30 (inline BS, own",
        "              math.erf pricer), rounded to the nearest $0.50, cash",
        "              secured (strike x 100 inside the $10,000 pool)",
        "3 expiry    : first tape session on/after start + DTE (European);",
        "              S >= K -> worthless, credit kept, next cycle next",
        "              session; S < K -> ASSIGNED: buy 100 shares at K, hold,",
        "              sell 1 covered call 30 calendar DTE at call delta-0.30",
        "              every cycle until called away at the call strike",
        "4 dividends : the ex-div CALENDAR comes from the house div ledger;",
        "              RULE A (the contract's rule, primary): credit the RAW",
        "              gap drop prev_close - close, floored at 0, x 100, while",
        "              holding; RULE B (declared accuracy variant): credit the",
        "              ledger amount x 100 — the cash a real holder receives",
        "5 pricing   : r = 4.25% flat; sigma_implied = trailing 60-session",
        "              realized vol x markup; headline 1.15, swept 1.00/1.30",
        "              (three columns, no cherry-picking); marks re-marked at",
        "              current rv x markup — one consistent inline world",
        "6 costs     : $10 per leg per side (put open, share buy at assignment,",
        "              call open, share sell at call-away) + 0.5% bid-ask",
        "              haircut on every premium credit; share legs at the",
        "              exercise strike K, no slippage anywhere",
        "7 assignment: AT EXPIRY ONLY (European). American early assignment on",
        "              short calls before ex-div is UNMODELED — flagged in",
        "              every table footer",
        "8 tails     : every cycle ending with the pool below -20% drawdown",
        "              listed individually (dates, assignment price, DD);",
        "              2020 must appear",
        "9 capital   : $10,000 pool, 1 contract, cash-secured only; if",
        "              BHP x 100 > pool the wheel cannot run — it starts when",
        "              it first fits and says so; idle cash earns 0%",
        "10 verdict  : wheel CAGR/maxDD vs KingCoin buy-and-hold (50/50",
        "              VAS:PMGOLD at genesis 2011-01-05, never rebalanced)",
        "              vs VAS buy-and-hold over the SAME window; premium vs",
        "              assignment decomposition; time-in-market",
    ):
        print("   " + line)


def print_cycles_summary(tag: str, res: dict) -> None:
    csp = [c for c in res["cycles"] if c["phase"] == "CSP"]
    cc = [c for c in res["cycles"] if c["phase"] == "CC"]
    n_as = res["n_assigned"]
    print(f"[{tag}] cycles: {len(csp)} CSP ({n_as} assigned, "
          f"{n_as / max(len(csp), 1) * 100:.1f}%) + {len(cc)} covered calls "
          f"({res['n_called']} called away, "
          f"{res['n_called'] / max(len(cc), 1) * 100:.1f}%)")
    print(f"[{tag}] gross premium sold: puts {res['prem_put']:,.0f} + calls "
          f"{res['prem_call']:,.0f} = {res['prem_put'] + res['prem_call']:,.0f} "
          f"AUD; dividends credited {res['dividends']:,.0f}; "
          f"leg fees {res['leg_fees']:,.0f}; spread {res['spread_cost']:,.0f}")
    print(f"[{tag}] time in market: {res['hold_sessions']}/{res['sessions']} "
          f"sessions holding shares "
          f"({res['hold_sessions'] / res['sessions'] * 100:.1f}%)")
    csp_c = [c["credit"] for c in csp]
    cc_c = [c["credit"] for c in cc]
    if csp_c and cc_c:
        print(f"[{tag}] mean net credit: CSP {sum(csp_c) / len(csp_c):,.0f} "
              f"AUD/cycle, CC {sum(cc_c) / len(cc_c):,.0f} AUD/cycle "
              f"(1 contract on a {POOL_START:,.0f} pool)")


def cycle_end_dds(res: dict) -> pd.DataFrame:
    """Cycle-end drawdown for EVERY cycle (the disclosure table behind the
    tail log: the -20% rule above stays frozen, this shows how close the
    pool ever came, and where 2020 sits)."""
    eq = res["equity"]
    dd = eq / eq.cummax() - 1.0
    rows = []
    for c in res["cycles"]:
        pos = c["expiry_i"] - res["start_i"]
        if pos < 0 or pos >= len(dd):
            continue
        rows.append({"end_date": eq.index[pos], "phase": c["phase"],
                     "outcome": c["outcome"], "dd_pct": float(dd.iloc[pos]) * 100.0})
    return pd.DataFrame(rows).sort_values("dd_pct")


def deepest_dds(res: dict, tag: str, n: int = 8) -> None:
    dds = cycle_end_dds(res)
    worst = dds.head(n).copy()
    worst["end_date"] = worst["end_date"].dt.strftime("%Y-%m-%d")
    worst["dd_pct"] = worst["dd_pct"].round(1)
    worst.columns = ["cycle_end", "phase", "outcome", "dd%"]
    print(f"[{tag}] deepest {n} cycle-end drawdowns (the -20% line for scale):")
    print(worst.to_string(index=False))
    y20 = dds[dds["end_date"].dt.year == 2020]
    if len(y20):
        w20 = y20.iloc[0]
        print(f"  2020's worst cycle end: {w20['end_date'].date()} "
          f"({w20['phase']}, {w20['outcome']}) at {w20['dd_pct']:.1f}% — "
          f"{'IN' if w20['dd_pct'] <= DD_TAIL * 100 else 'below'} the -20% tail bar")
    else:
        print("  no 2020 cycle-end rows (check the tape)")
    mdd_i = int(np.argmin((res["equity"] / res["equity"].cummax() - 1.0).to_numpy()))
    print(f"  maxDD trough session: {res['equity'].index[mdd_i].date()}")
    print(table_footer())


def print_tail_log(res: dict, tag: str) -> None:
    tl = tail_log(res)
    print(f"[{tag}] TAIL LOG (mandatory, rule frozen at {DD_TAIL:.0%}): "
          f"cycles ending below the bar: {len(tl)}")
    if tl:
        rows = pd.DataFrame(tl)
        rows["end_date"] = rows["end_date"].dt.strftime("%Y-%m-%d")
        rows["assigned_at"] = pd.to_datetime(rows["assigned_at"]).dt.strftime("%Y-%m-%d")
        rows["pool"] = rows["pool"].round(0)
        rows["dd_pct"] = rows["dd_pct"].round(1)
        rows["K_assign"] = rows["K_assign"].round(2)
        rows.columns = ["cycle_end", "phase", "outcome", "dd%",
                        "assigned_at", "K_assign", "pool"]
        print(rows.to_string(index=False))
        yrs = sorted({d.year for d in rows["cycle_end"]})
        hit = "APPEARS" if 2020 in yrs else "DOES NOT APPEAR (check the rule)"
        print(f"  years touched: {yrs} — 2020 {hit}")
    deepest_dds(res, tag)


def print_assigned(res: dict) -> None:
    trips = res["round_trips"]
    if res["open_trip"] is not None:
        trips = trips + [{**res["open_trip"], "exit_date": None,
                          "K_exit": float("nan"), "realized": res["open_mark"]}]
    if not trips:
        print("  no assignments in this span")
        return
    rows = pd.DataFrame(trips)
    rows["assign_date"] = rows["assign_date"].dt.strftime("%Y-%m-%d")
    rows["exit_date"] = rows["exit_date"].apply(
        lambda d: "still holding" if d is None else d.strftime("%Y-%m-%d"))
    for col in ("K_assign", "K_exit", "realized"):
        rows[col] = rows[col].round(2)
    rows.columns = ["assigned_at", "K_in", "credit_$", "exit", "K_out", "share_pnl_$"]
    print(rows.to_string(index=False))
    neg = trips and sum(1 for t in trips if t["realized"] < 0)
    tot = sum(t["realized"] for t in trips)
    print(f"  {len(trips)} share round trips, {neg} losing "
          f"({(neg / len(trips)) * 100 if trips else 0:.0f}%), "
          f"realized share P&L {tot:+,.0f} AUD")


def selfcheck(close: np.ndarray, rv: np.ndarray) -> None:
    """The pricer proves itself before any result: strike sides, deltas,
    put-call parity, and the vectorized rv against the loop version."""
    S, T, sig = 50.0, 45.0 / 365.0, 0.25
    Kp = put_strike_delta(S, T, R_RATE, sig)
    Kc = call_strike_delta(S, T, R_RATE, sig)
    assert Kp < S < Kc, f"strike sides wrong: put {Kp}, call {Kc}"
    sq = sig * math.sqrt(T)
    d1p = (math.log(S / Kp) + (R_RATE + 0.5 * sig * sig) * T) / sq
    d1c = (math.log(S / Kc) + (R_RATE + 0.5 * sig * sig) * T) / sq
    assert abs(ncdf(-d1p) - TARGET_DELTA) < 0.005, f"put delta {ncdf(-d1p):.3f}"
    assert abs(ncdf(d1c) - TARGET_DELTA) < 0.005, f"call delta {ncdf(d1c):.3f}"
    parity = bs_call(S, 50.0, T, R_RATE, sig) - bs_put(S, 50.0, T, R_RATE, sig)
    assert abs(parity - (S - 50.0 * math.exp(-R_RATE * T))) < 1e-9
    assert abs(ncdf_inv(0.30) - (-0.5244005127080407)) < 1e-9
    for i in (100, 5000, 9000):
        assert abs(rv[i] - trailing_rv(close, i)) < 1e-12, f"rv mismatch at {i}"
    print("\n--- PRICER SELF-CHECK ---")
    print(f"delta-30 put strike {Kp:.2f} (delta {ncdf(-d1p):.3f}, OTM below spot), "
          f"delta-30 call strike {Kc:.2f} (delta {ncdf(d1c):.3f}, OTM above spot),")
    print("put-call parity exact, ncdf_inv(0.30) exact to 1e-9, rv vector == rv loop")
    print(f"at S=50, 45 DTE, sigma 25%: put premium {bs_put(S, Kp, T, R_RATE, sig):.2f} "
          f"({bs_put(S, Kp, T, R_RATE, sig) / S:.1%} of spot)")


def main() -> None:
    bhp = load_bhp(BHP_CSV)
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    ledger = load_exdiv_calendar(DIV_CSV)
    close = bhp.to_numpy(float)
    dates = bhp.index
    rv = rv_series(close)

    print("=" * 78)
    print("BHP THE WHEEL - CSP -> covered-call loop, pre-registered, vs buy-and-hold")
    print("=" * 78)
    selfcheck(close, rv)
    print(f"BHP tape (RAW closes): {len(bhp)} sessions  "
          f"{dates[0].date()} -> {dates[-1].date()}")
    print(f"premiums PROXY-GRADE: inline Black-Scholes (own math.erf pricer, "
          f"options_greeks.py untouched),")
    print(f"r={R_RATE:.2%}; sigma_implied = trailing {RV_WINDOW}d realized vol "
          f"x markup (headline {HEADLINE_MARKUP}, swept {MARKUPS})")
    print(f"costs: ${LEG_FEE:.0f}/leg/side + {BID_ASK:.1%} bid-ask on every "
          f"premium credit; shares at the exercise strike, no slippage")
    mx = float(np.nanmax(close))
    print(f"capital check: BHP close x 100 peaks at {mx * CONTRACT:,.0f} AUD "
          f"(max close {mx:.2f}) vs the {POOL_START:,.0f} pool — the wheel "
          f"never hits the 'cannot run' wall; it starts at the 60-session "
          f"vol warm-up")

    print_protocol()

    div_a, div_b, diag = build_div_arrays(dates, close, ledger)
    print("\n--- DIVIDEND RULE PRE-FLIGHT (the ledger as ex-div calendar) ---")
    print(f"ledger dates {diag['ledger_dates']}, mapped to tape sessions "
          f"{diag['mapped']}; median RAW gap / ledger amount on gap>0 days "
          f"{diag['median_gap_over_amount']:.3f} — dates align")
    print(f"but {diag['neg_gap_pct']:.0f}% of ex-div days closed flat/up or "
          f"fell MORE than the dividend: rule A credits "
          f"{diag['sum_ruleA']:.2f}/sh vs rule B {diag['sum_ruleB']:.2f}/sh "
          f"({(1 - diag['sum_ruleA'] / diag['sum_ruleB']) * 100:.0f}% of real "
          f"cash lost by the gap rule)")
    print("rule A is the contract's rule and runs as primary; rule B is the "
          "declared accuracy variant (headline markup only)")

    # =========================== FULL-SPAN RUN (1988 -> 2026) ================
    start_full = next(i for i in range(RV_WINDOW, len(close))
                      if close[i] * CONTRACT <= POOL_START)
    res_full = run_wheel(close, dates, rv, div_a, start_full, HEADLINE_MARKUP)
    eqF = res_full["equity"]
    bhF = pd.Series(POOL_START * close[start_full:] / close[start_full],
                    index=dates[start_full:])
    print(f"\n--- FULL-SPAN WHEEL (headline markup {HEADLINE_MARKUP}; starts "
          f"{eqF.index[0].date()} when vol history exists and BHP x 100 fits; "
          f"{eqF.index[-1].date()}) ---")
    print_cycles_summary("full", res_full)
    print(f"[full] pool {POOL_START:,.0f} -> {eqF.iloc[-1]:,.0f} AUD  "
          f"CAGR {cagr(eqF) * 100:+.2f}%  maxDD {max_drawdown(eqF) * 100:.1f}%")
    print(f"[full] BHP RAW buy-and-hold same span: "
          f"CAGR {cagr(bhF) * 100:+.2f}%  maxDD {max_drawdown(bhF) * 100:.1f}% "
          f"(no VAS/PMGOLD benchmark before {PMGOLD_GENESIS})")
    print(f"[full] ledger identity check: components sum to "
          f"{res_full['identity']:,.2f} vs final {res_full['final']:,.2f}")
    print_tail_log(res_full, "full")

    # ========================= THE VERDICT SPAN (2011 -> 2026) ===============
    start_v = int(dates.searchsorted(pd.Timestamp(PMGOLD_GENESIS), side="left"))
    runs = {}
    for m in MARKUPS:
        runs[m] = run_wheel(close, dates, rv, div_a, start_v, m)
    res = runs[HEADLINE_MARKUP]
    eq = res["equity"]
    t0, t1 = pd.Timestamp(PMGOLD_GENESIS), dates[-1]
    kc = kingcoin_hold(vas, pm, t0, t1)
    hv = hold_series(vas, t0, t1)
    hb = hold_series(bhp, t0, t1)

    print(f"\n--- THE VERDICT SPAN (fresh $10,000 wheel from {t0.date()}, "
          f"vol history from the full tape; {eq.index[0].date()} -> "
          f"{eq.index[-1].date()}) ---")
    print_cycles_summary("verdict", res)
    print(f"[verdict] pool {POOL_START:,.0f} -> {eq.iloc[-1]:,.0f} AUD  "
          f"CAGR {cagr(eq) * 100:+.2f}%  maxDD {max_drawdown(eq) * 100:.1f}%")
    print(f"[verdict] ledger identity check: components sum to "
          f"{res['identity']:,.2f} vs final {res['final']:,.2f}")
    print("\n[verdict] ASSIGNED CYCLES (every assignment, the wheel's risk):")
    print_assigned(res)
    print_tail_log(res, "verdict")

    # ------------------- the markup sweep, three columns ---------------------
    print("\n--- MARKUP SENSITIVITY (verdict span, no cherry-picking) ---")
    sweep = []
    for m in MARKUPS:
        r = runs[m]
        tl = tail_log(r)
        sweep.append({"markup": m, "cycles": r["n_csp"] + r["n_cc"],
                      "assigned": r["n_assigned"],
                      "assign_pct": r["n_assigned"] / max(r["n_csp"], 1) * 100.0,
                      "prem_gross_AUD": r["prem_put"] + r["prem_call"],
                      "final_AUD": r["final"],
                      "CAGR_pct": cagr(r["equity"]) * 100.0,
                      "maxDD_pct": max_drawdown(r["equity"]) * 100.0,
                      "tail_cycles": len(tl)})
    print(pd.DataFrame(sweep).round(2).to_string(index=False))
    print(table_footer())

    # ---------------------- the dividend-rule variant ------------------------
    res_b = run_wheel(close, dates, rv, div_b, start_v, HEADLINE_MARKUP)
    print("\n--- DIVIDEND-RULE VARIANT (accuracy check, headline markup) ---")
    print(f"rule A (gap drop, the contract's rule): final {res['final']:,.0f}, "
          f"CAGR {cagr(res['equity']) * 100:+.2f}%, "
          f"maxDD {max_drawdown(res['equity']) * 100:.1f}%")
    print(f"rule B (ledger amounts, real holder cash): final {res_b['final']:,.0f}, "
          f"CAGR {cagr(res_b['equity']) * 100:+.2f}%, "
          f"maxDD {max_drawdown(res_b['equity']) * 100:.1f}%")

    # ---------------------------- the verdict table --------------------------
    print(f"\n--- THE VERDICT TABLE (same window {t0.date()} -> {t1.date()}, "
          f"10,000 AUD each) ---")
    vrows = [{"strategy": f"WHEEL CSP/CC x{HEADLINE_MARKUP}",
              "final_AUD": float(eq.iloc[-1]),
              "CAGR_pct": cagr(eq) * 100.0,
              "maxDD_pct": max_drawdown(eq) * 100.0,
              "time_in_mkt_pct": res["hold_sessions"] / res["sessions"] * 100.0}]
    for m in MARKUPS:
        if m == HEADLINE_MARKUP:
            continue
        r = runs[m]
        vrows.append({"strategy": f"WHEEL CSP/CC x{m}",
                      "final_AUD": float(r["equity"].iloc[-1]),
                      "CAGR_pct": cagr(r["equity"]) * 100.0,
                      "maxDD_pct": max_drawdown(r["equity"]) * 100.0,
                      "time_in_mkt_pct": r["hold_sessions"] / r["sessions"] * 100.0})
    vrows += [
        {"strategy": "KINGCOIN B&H (50/50, never rebalanced)",
         "final_AUD": float(kc.iloc[-1]), "CAGR_pct": cagr(kc) * 100.0,
         "maxDD_pct": max_drawdown(kc) * 100.0, "time_in_mkt_pct": 100.0},
        {"strategy": "VAS B&H (the index fund to beat)",
         "final_AUD": float(hv.iloc[-1]), "CAGR_pct": cagr(hv) * 100.0,
         "maxDD_pct": max_drawdown(hv) * 100.0, "time_in_mkt_pct": 100.0},
        {"strategy": "BHP B&H (the wheel's own underlying, context)",
         "final_AUD": float(hb.iloc[-1]), "CAGR_pct": cagr(hb) * 100.0,
         "maxDD_pct": max_drawdown(hb) * 100.0, "time_in_mkt_pct": 100.0},
    ]
    vt = pd.DataFrame(vrows).sort_values("final_AUD", ascending=False)
    vt["final_AUD"] = vt["final_AUD"].round(0)
    print(vt.round(2).to_string(index=False))
    print(f"  KingCoin standing bar check (genesis replay): "
          f"{cagr(kc) * 100:.2f}%/yr, maxDD {max_drawdown(kc) * 100:.1f}% "
          f"(owner bar: 7.15%/yr, -25.6%)")
    print(table_footer())

    # ------------------------ the decomposition ------------------------------
    print("\n--- THE DECOMPOSITION (verdict span, headline markup) "
          "---")
    gross = res["prem_put"] + res["prem_call"]
    net_total = res["final"] - POOL_START
    trips = res["round_trips"]
    lost = sum(t["realized"] for t in trips if t["realized"] < 0)
    won = sum(t["realized"] for t in trips if t["realized"] > 0)
    drows = [
        {"component": "put premium sold (gross)", "AUD": res["prem_put"]},
        {"component": "call premium sold (gross)", "AUD": res["prem_call"]},
        {"component": "dividends credited (rule A)", "AUD": res["dividends"]},
        {"component": "share P&L realized - winners", "AUD": won},
        {"component": "share P&L realized - LOSSES", "AUD": lost},
        {"component": "open share mark at tape end", "AUD": res["open_mark"]},
        {"component": "leg fees", "AUD": -res["leg_fees"]},
        {"component": "bid-ask spread cost", "AUD": -res["spread_cost"]},
        {"component": "NET (sum = final - 10,000)", "AUD": net_total},
    ]
    drows.append({"component": "identity residual (should be ~0)",
                  "AUD": net_total - (res["identity"] - POOL_START)})
    dt = pd.DataFrame(drows)
    dt["AUD"] = dt["AUD"].round(0)
    dt["share_of_net_pct"] = (dt["AUD"] / abs(net_total) * 100.0).round(1)
    print(dt.to_string(index=False))
    prem_net = gross - res["spread_cost"] - (res["n_csp"] + res["n_cc"]) * LEG_FEE
    print(f"  premium income gross {gross:,.0f} (net of spread+fees "
          f"{prem_net:,.0f}) vs realized assignment losses {lost:,.0f} -> "
          f"premium alone "
          f"{'SURVIVES' if prem_net + lost > 0 else 'DOES NOT SURVIVE'} the "
          f"assignment losses (gap {prem_net + lost:+,.0f} AUD)")

    # --------------------------- the honest verdict --------------------------
    kw, vw, bw = cagr(kc), cagr(hv), cagr(hb)
    st = cagr(eq)
    beat_k, beat_v = st > kw, st > vw
    print("\n--- THE HONEST ANSWER ---")
    print("Known theory: the wheel SELLS volatility risk premium (implied >")
    print("realized on average) so calm years drip income — and it is")
    print("structurally LONG the underlying into every crash: assignment")
    print("converts the pool to 100 shares exactly as BHP falls.")
    print(f"VERDICT: "
          f"{'the wheel EARNED a place' if (beat_k and beat_v) else 'NO WHEEL - the standing default (NO OPTIONS) stands'}. "
          f"Wheel {st * 100:+.2f}%/yr (maxDD {max_drawdown(eq) * 100:.1f}%) vs "
          f"KingCoin {kw * 100:+.2f}%/yr (maxDD {max_drawdown(kc) * 100:.1f}%) "
          f"{'BEAT' if beat_k else 'LOST'} and VAS {vw * 100:+.2f}%/yr "
          f"(maxDD {max_drawdown(hv) * 100:.1f}%) {'BEAT' if beat_v else 'LOST'} "
          f"over {(eq.index[-1] - eq.index[0]).days / 365.25:.1f} yrs.")
    print(f"vs its own underlying (BHP B&H {bw * 100:+.2f}%/yr): "
          f"{'BEAT' if st > bw else 'LOST'} — the honest second question.")
    print("Caveats: proxy-grade premiums (no real quotes), flat 4.25% rate,")
    print("rule-A dividend accounting loses ~"
          f"{(1 - diag['sum_ruleA'] / diag['sum_ruleB']) * 100:.0f}% of real "
          "dividend cash, expiry-only assignment, cash earns 0%.")
    print(table_footer())


if __name__ == "__main__":
    main()
