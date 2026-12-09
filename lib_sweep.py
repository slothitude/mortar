"""LITTLE LIB SWEEP - every name in the house's ticker library, one honest matrix.
Lane: LITTLE-LIB-SWEEP (owner-directed, 2026-12-10).

THE QUESTION
  Nine tickers sit in the house's RAW library: the seal gym's seven ex-div
  names (BHP, CBA, WBC, NST, CSL, JBH, CHC) plus the pool's two legs (VAS,
  PMGOLD).  The killed strategies (CAL-TRADE, the condor lane) proved two
  things decide whether a name is tradeable at 1-lot retail scale: does it
  have a REAL schedule (the temporal-binding wall), and can its option
  premium pay the plumbing ($80 of fixed brokerage a turn).  This sweep asks
  that of every name, plus the owner's verdict bar: does it beat KingCoin?

THE VERDICT BAR (owner law, replayed here -- not assumed)
  KingCoin = the never-rebalanced 50/50 VAS:PMGOLD composite (COIN:AUD,
  sqrt(VAS*PMGOLD) bought at genesis, untouched): 7.15%/yr, maxDD -25.6%
  over shared sessions from genesis 2011-01-05.

THE TWO GATES (the things the killed strategies proved matter)
  CLOCK    : the wall's REAL verdict -- the worse of {hold, m13-chunks mean}
             must clear 2x chance by >= 0.15 (temporal_binding.py, committed).
  PLUMBING : the median delta-0.20 credit must clear the all-in round trip
             ($10/leg/side: $80 4-leg condor, $40 2-leg strangle, + 0.5%
             cross on the credit both ways).  Scale, declared before running:
             PAYS       median credit > all-in cost (a median cycle can win)
             MARGINAL   0.5x..1.0x all-in cost (some cycles clear, most don't)
             CANNOT-PAY median credit < 0.5x all-in cost

HONESTY (declared before running)
  - every premium below is PROXY-GRADE and ASSUMED: inline Black-Scholes
    (math.erf, the house's own 30 lines), r = 4.25% (RBA cash-rate
    assumption), sigma_implied = trailing 60-session realized vol x 1.15
    (the vol-risk-premium markup assumption).  No live quotes anywhere.
    European pricing: American early assignment on ITM legs is UNMODELED.
  - option LISTINGS are UNVERIFIED (P1/IBKR territory): BHP/CBA/CSL/WBC are
    believed liquid; NST/JBH/CHC/VAS/PMGOLD presence unknown.  Carried
    believed-vs-unknown on every row.
  - the dividend signature is a RAW-close proxy.  The seven gym names use
    their divledgers (the wall's stated rule: ex-div dates clipped to the
    tape range) and the tape measures the gap each event produced; the gap
    is dividend + market noise and says so.  VAS and PMGOLD have NO ledger:
    their drops are detected BLIND by the declared rule below.  PMGOLD pays
    no dividend -- if the wall "finds" a PMGOLD clock, that is the
    false-positive calibration point and is reported as such.
  - chance levels travel with every survival; quoted numbers (the gym's 2b
    table, KingCoin's 7.15%) are marked as quoted; nothing is tuned after
    peeking; deterministic; no RNG, no wall clocks.

BLIND DROP DETECTOR (declared before running, deterministic, no tuning)
  An overnight gap g = open/prior_close - 1 is a drop when g <= -0.8% and
  the session CLOSES below the prior close (the gap was not bought back
  intraday); candidates are de-clustered to one per 60 sessions keeping the
  most negative gap, so a crash cluster cannot stack into a fake calendar.

Replay:  python C:/Users/aaron/mortar/lib_sweep.py
Data (read-only): data/seal_gym/{BHP,CBA,WBC,NST,CSL,JBH,CHC}.AX.csv (ISO
  dates) + their .AX_divledger.csv ledgers, data/seal_gym/VAS.csv and
  data/PMGOLD.csv (YYYYMMDD dates).  Writes only:
  data/temporal/lib_danger_windows.json (one bhp-shaped block per ticker).
"""

import math
import os
from collections import Counter
from datetime import timedelta as _timedelta
import datetime as _dt

import numpy as np
import pandas as pd

from temporal_binding import (FINDINGS_2B, MNAMES, TOL_DAYS, _doy_median,
                              _doy_to_date, load_exdiv, month_clock_gym,
                              survival_test)

HERE = os.path.dirname(os.path.abspath(__file__))
GYM = os.path.join(HERE, "data", "seal_gym")
PM_CSV = os.path.join(HERE, "data", "PMGOLD.csv")
OUT_JSON = os.path.join(HERE, "data", "temporal", "lib_danger_windows.json")

LEDGERED = ["BHP", "CBA", "WBC", "NST", "CSL", "JBH", "CHC"]  # gym names, ledger exists
BLIND = ["VAS", "PMGOLD"]                                     # no ledger: blind detectors
LIB = LEDGERED + BLIND
GENESIS = pd.Timestamp("2011-01-05")                          # KingCoin genesis (owner law)
KING_QUOTED = (7.15, -25.6)                                   # quoted, replayed below
GYM_WIN = ("2007-03-13", "2026-12-09")                        # the gym tapes' span: the
# reconciliation window -- the quoted 2b clock numbers were measured THERE,
# on 5,000-session tapes; the lib's RAW tapes run older (1988/1991/1994/2003/2005),
# so every clock is measured BOTH ways and the quoted numbers are marked quoted.

# ---- declared assumptions (PROXY-GRADE, everywhere) ------------------------
R_RATE = 0.0425            # ASSUMED: RBA cash rate, flat
MARKUP = 1.15              # ASSUMED: implied = rv60 x 1.15 (vol risk premium)
RV_WINDOW = 60             # trailing sessions for realized vol
DTE = 45                   # calendar days to expiry at entry
STRIKE_STEP = 0.50         # the listing grid
WING = 5.0                 # dollars of width per condor spread
DELTA_TARGET = 0.20        # short-strike delta (the condor lane's choice)
BROKERAGE_LEG = 10.0       # $ per leg per side (the declared retail plumbing)
CROSS = 0.005              # 0.5% bid-ask cross on the credit, both ways
ENTRY_EVERY = 21           # sample the plumbing once a month of sessions

# option listings: UNVERIFIED (P1/IBKR territory) -- believed vs unknown
LISTING = {
    "BHP": "believed liquid", "CBA": "believed liquid",
    "CSL": "believed liquid", "WBC": "believed liquid",
    "NST": "UNKNOWN", "JBH": "UNKNOWN", "CHC": "UNKNOWN",
    "VAS": "UNKNOWN", "PMGOLD": "UNKNOWN",
}


# ---------------------------------------------------------------------------
# loaders -- RAW tapes, date format detected per file and stated
# ---------------------------------------------------------------------------
def load_tape(path: str, name: str):
    df = pd.read_csv(path)
    raw = df["Date"].astype(str)
    fmt = "%Y-%m-%d" if "-" in raw.iloc[0] else "%Y%m%d"
    df["Date"] = pd.to_datetime(raw, format=fmt)
    df = (df.set_index("Date")[["Open", "Close"]]
            .astype(float).dropna().sort_index())
    df = df[~df.index.duplicated(keep="last")]
    label = "ISO YYYY-MM-DD" if fmt == "%Y-%m-%d" else "YYYYMMDD compact"
    return df, label


def cagr(series: pd.Series) -> float:
    years = (series.index[-1] - series.index[0]).days / 365.25
    return float((series.iloc[-1] / series.iloc[0]) ** (1.0 / years) - 1.0)


def max_drawdown(series: pd.Series) -> float:
    return float((series / series.cummax() - 1.0).min())


def rv_at(closes: np.ndarray, i: int) -> float:
    logs = np.diff(np.log(closes[i - RV_WINDOW:i + 1]))
    return float(np.std(logs, ddof=0) * math.sqrt(252.0))


def long_run_rv(closes: np.ndarray) -> float:
    vals = [rv_at(closes, i) for i in range(RV_WINDOW, len(closes))]
    return float(np.mean(vals))


# ---------------------------------------------------------------------------
# the dividend signature: ledger drops (gym rule) and the blind detector
# ---------------------------------------------------------------------------
def ledger_amounts(sym: str) -> dict:
    """The ledger's own Amount_AUD column, keyed by ISO date (read-only)."""
    out = {}
    with open(os.path.join(GYM, "%s.AX_divledger.csv" % sym)) as f:
        import csv as _csv
        for r in _csv.DictReader(f):
            if r.get("Date"):
                try:
                    out[r["Date"]] = float(r["Amount_AUD"])
                except (TypeError, ValueError):
                    pass
    return out


def ledger_events(df: pd.DataFrame, sym: str):
    """Ledger ex-div dates clipped to the tape range (the gym's stated rule,
    temporal_binding.load_exdiv), then measured ON the RAW tape: the
    overnight gap INTO the ex session (open/prior_close - 1).  Returns
    (session, gap, ledger_amount) triples."""
    lo, hi = df.index[0].strftime("%Y-%m-%d"), df.index[-1].strftime("%Y-%m-%d")
    led = load_exdiv(sym, [{"date": lo}, {"date": hi}])
    amts = ledger_amounts(sym)
    out = []
    for d in led:
        pos = df.index.searchsorted(pd.Timestamp(d))
        if pos >= len(df):
            continue
        t = df.index[pos]
        if (t - pd.Timestamp(d)).days > 7:      # stale ledger date, not a session
            continue
        j = df.index.get_loc(t)
        if j == 0:
            continue
        out.append((t, float(df["Open"].iloc[j] / df["Close"].iloc[j - 1] - 1.0),
                    amts.get(d)))
    return out


def blind_events(df: pd.DataFrame, gap_min: float = -0.008, decluster: int = 60):
    """The declared blind detector (docstring): gap <= -0.8%, close below the
    prior close, one candidate per 60 sessions keeping the most negative."""
    o = df["Open"].to_numpy(float)
    c = df["Close"].to_numpy(float)
    idx = df.index
    cand = [(i, o[i] / c[i - 1] - 1.0)
            for i in range(1, len(df))
            if c[i - 1] > 0 and o[i] / c[i - 1] - 1.0 <= gap_min and c[i] < c[i - 1]]
    kept = []
    for i, g in cand:
        if kept and i - kept[-1][0] < decluster:
            if g < kept[-1][1]:
                kept[-1] = (i, g, None)
        else:
            kept.append((i, g, None))
    return [(idx[i], g, None) for i, g, _z in kept]


def yield_proxy(events) -> dict:
    """sum of gap-drop fractions per calendar year (each drop fraction is
    already dividend/price -- the sum IS the yield proxy), mean over years."""
    if not events:
        return {"n": 0, "drops_per_yr": 0.0, "yield_pct": 0.0}
    per_year = {}
    for t, g, _a in events:
        per_year[t.year] = per_year.get(t.year, 0.0) + abs(g)
    return {"n": len(events),
            "drops_per_yr": len(events) / len(per_year),
            "yield_pct": 100.0 * float(np.mean(list(per_year.values())))}


def proxy_calibration(events) -> dict:
    """Ledgered names only: over the declared recent decade (2017+), the mean
    RAW gap at ledger dates vs the mean ledger amount/price at those dates.
    If the two scales agree the gap proxy is calibrated; if not, the proxy
    is a floor (market drifts through the ex-date) and the ratio says by how
    much."""
    rec = [(t, abs(g), a) for t, g, a in events
           if a is not None and t.year >= 2017]
    if not rec:
        return {"n": 0}
    return {"n": len(rec),
            "gap_pct": 100.0 * float(np.mean([g for _t, g, _a in rec]))}


def proxy_calibration_ledger(df: pd.DataFrame, events) -> float:
    """mean ledger Amount_AUD / close at each recent event -- the ledger-side
    yield per event, on the RAW tape's own price scale."""
    rec = [(a, t) for t, _g, a in events if a is not None and t.year >= 2017]
    if not rec:
        return float("nan")
    vals = []
    for a, t in rec:
        j = df.index.get_loc(t)
        vals.append(a / float(df["Close"].iloc[j]))
    return 100.0 * float(np.mean(vals))


# ---------------------------------------------------------------------------
# the wall: discover + survival per ticker
# ---------------------------------------------------------------------------
def clock_verdict(events, source: str) -> dict:
    """events = (session, gap, amount) triples or bare dates/ISO strings.
    Returns the wall's gym-rule month clock + hold + m13-chunks verdict."""
    dts = []
    for e in events:
        if isinstance(e, tuple):
            e = e[0]
        if isinstance(e, pd.Timestamp):
            dts.append(e.date())
        elif isinstance(e, str):
            dts.append(_dt.date(int(e[:4]), int(e[5:7]), int(e[8:10])))
        else:
            dts.append(e)
    clock = month_clock_gym(dts)
    if clock is None:
        return {"months": [], "verdict": "no-events", "n": 0, "source": source}
    hold = survival_test(clock, dts, method="hold")
    m13 = survival_test(clock, dts, method="m13-chunks")
    hist = Counter(d.month for d in dts)
    return {"clock": clock, "months": list(clock.phases), "n": len(dts),
            "survival": hold["survival"], "chance": hold["chance"],
            "holds": len(clock.members),
            "m13_mean": m13["m13_mean"], "m13_min": m13["m13_min"],
            "phase_agreement": m13["phase_agreement"],
            "verdict": m13["verdict"],          # worse of {hold, m13} vs the bar
            "month_hist": dict(sorted(hist.items())),
            "source": source}


# ---------------------------------------------------------------------------
# the plumbing: proxy-grade inline pricer (the house's 30 lines, ASSUMED)
# ---------------------------------------------------------------------------
def ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_price(S, K, T, r, sigma, is_call):
    if T <= 0.0 or sigma <= 0.0 or S <= 0.0:
        return max(S - K, 0.0) if is_call else max(K - S, 0.0)
    sq = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / sq
    d2 = d1 - sq
    if is_call:
        return S * ncdf(d1) - K * math.exp(-r * T) * ncdf(d2)
    return K * math.exp(-r * T) * ncdf(-d2) - S * ncdf(-d1)


def bs_delta(S, K, T, r, sigma, is_call):
    if T <= 0.0 or sigma <= 0.0:
        return (1.0 if S > K else 0.0) if is_call else (-1.0 if K > S else 0.0)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    return ncdf(d1) if is_call else ncdf(d1) - 1.0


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
    return math.floor(k / STRIKE_STEP + 0.5) * STRIKE_STEP


def plumbing(close: pd.Series) -> dict:
    """Monthly proxy entries over the span: ATM straddle (45DTE), delta-0.20
    strangle, delta-0.20 $5-wing condor.  sigma = rv60 x 1.15 (ASSUMED).
    Credits are CONTRACT dollars -- per-share x 100 -- because the plumbing
    ($10/leg/side) is denominated per contract; the condor lane's "~$30-70
    per condor" is this scale, checked below against its BHP number."""
    c = close.to_numpy(float)
    T = DTE / 365.0
    strad, strang, condor = [], [], []
    for i in range(RV_WINDOW, len(c), ENTRY_EVERY):
        S = c[i]
        sig = rv_at(c, i) * MARKUP                 # ASSUMED implied
        if sig <= 0:
            continue
        k_atm = round_strike(S)
        strad.append(bs_price(S, k_atm, T, R_RATE, sig, True)
                     + bs_price(S, k_atm, T, R_RATE, sig, False))
        kp = round_strike(strike_for_delta(S, T, R_RATE, sig, False))
        kc = round_strike(strike_for_delta(S, T, R_RATE, sig, True))
        if kp <= WING:
            continue
        body = bs_price(S, kp, T, R_RATE, sig, False) \
            + bs_price(S, kc, T, R_RATE, sig, True)
        wings = bs_price(S, kp - WING, T, R_RATE, sig, False) \
            + bs_price(S, kc + WING, T, R_RATE, sig, True)
        strang.append(body)
        condor.append(body - wings)
    med = lambda x: 100.0 * float(np.median(x)) if x else 0.0   # -> contract $
    atm_ps = float(np.median(strad)) if strad else 0.0
    return {"n_entries": min(len(strad), len(strang)),
            "straddle": med(strad),
            "be_move_pct": 100.0 * atm_ps / float(np.mean(c[RV_WINDOW::ENTRY_EVERY])),
            "strangle": med(strang), "condor": med(condor)}


def pays_verdict(median_credit: float, n_legs: int) -> str:
    """Contract dollars in, the declared scale: PAYS = median credit clears
    the all-in round trip ($10/leg/side x legs x 2 + 0.5% cross on the credit
    both ways); MARGINAL = 0.5x..1.0x of it; CANNOT-PAY = below half."""
    fixed = BROKERAGE_LEG * n_legs * 2.0                  # $80 / $40 round trip
    allin = fixed + 2.0 * CROSS * median_credit           # cross on credit in and out
    if median_credit > allin:
        return "PAYS"
    if median_credit >= 0.5 * allin:
        return "MARGINAL"
    return "CANNOT-PAY"


# ---------------------------------------------------------------------------
# the verdict bar: KingCoin, replayed
# ---------------------------------------------------------------------------
def king_coin(vas: pd.Series, pm: pd.Series) -> pd.Series:
    """KingCoin's no-flow NAV (the constitution): an LP position minted 50/50
    by value and never re-equalised -- 0.5 x VAS/VAS0 + 0.5 x PMGOLD/PM0.
    (The sqrt(VAS*PM) path is the DAILY-rebalance shape, not this coin --
    measured: LP-hold replays 7.15%/-25.6%/x3.00/31% VAS end weight, all
    four constitution numbers; sqrt does not.)"""
    both = pd.concat([vas, pm], axis=1, join="inner").dropna()
    both = both[both.index >= GENESIS]
    v = both["VAS"].to_numpy(float)
    p = both["PMGOLD"].to_numpy(float)
    return pd.Series(0.5 * v / v[0] + 0.5 * p / p[0], index=both.index,
                     name="KINGCOIN")


# ---------------------------------------------------------------------------
# the danger calendar (the consumer's output, one bhp-shaped block per ticker)
# ---------------------------------------------------------------------------
def danger_block(sym, df, events, cv, ledgered, fmt_label) -> dict:
    c = df["Close"]
    rets = c.pct_change().dropna().abs()
    big = rets[rets >= 0.02]
    years = len(set(big.index.year))
    bm = Counter(big.index.month)
    share = {m: (bm.get(m, 0) / len(big)) if len(big) else 0.0 for m in range(1, 13)}
    months = cv["months"]
    # the effective verdict the consumer acts on: PMGOLD's wall-REAL is the
    # declared false-positive calibration point (crash gaps, no dividend)
    effective = ("NONE (false-positive)" if sym == "PMGOLD" else cv["verdict"])
    storm = [m for m in range(1, 13) if share[m] >= 0.10]
    quiet = sorted(m for m in range(1, 13) if m not in months and share[m] <= 0.075)

    # measured span drag around each drop (the wall's j-3 -> j+2 window)
    pos = {t: j for j, t in enumerate(df.index)}
    spans = []
    for t, _g, _a in events:
        j = pos.get(t)
        if j is not None and j - 3 >= 0 and j + 2 < len(df):
            spans.append(float(c.iloc[j + 2] / c.iloc[j - 3] - 1.0))
    span_mean = float(np.mean(spans)) if spans else 0.0
    span_neg = sum(1 for s in spans if s < 0)

    # predicted windows, walk-forward median day-of-year, only for a REAL clock
    # that the consumer can actually act on (PMGOLD's is read as NONE)
    windows = []
    if effective == "REAL" and months:
        drop_dates = [t for t, _g, _a in events]
        for year in (2027, 2028):
            for m in months:
                doy = _doy_median([d.date() for d in drop_dates if d.month == m], year)
                if doy is None:
                    continue
                pred = _doy_to_date(year, doy)
                w0 = pred - _timedelta(days=TOL_DAYS)
                w1 = pred + _timedelta(days=TOL_DAYS)
                windows.append({"year": year, "kind": "ex_div_window",
                                "start": w0.isoformat(), "end": w1.isoformat(),
                                "predicted_ex_div": pred.isoformat(),
                                "basis": "walk-forward median day-of-year, %s windows "
                                         "before %d only (the gym's section-7 rule); "
                                         "+/-%dd tolerance (the gym's H4)" % (MNAMES[m], year, TOL_DAYS)})
                if ledgered:
                    windows.append({"year": year, "kind": "results_window_ESTIMATE",
                                    "start": (w0 - _timedelta(days=42)).isoformat(),
                                    "end": (w0 - _timedelta(days=1)).isoformat(),
                                    "basis": "DECLARED, not measured: this name reports "
                                             "ahead of its ex-div; announcement dates are "
                                             "NOT in this data -- convention off the ex-div clock"})
        if not ledgered:
            for w in windows:
                w["basis"] += " (distribution clock: no results window modeled)"

    small_n = cv["n"] < 12
    honesty = [
        "the clock verdict is the wall's, on %d events: survival %.2f vs chance "
        "%.2f, m13-chunks mean %.2f (REAL bar = worse of the two clears 2x "
        "chance by >= 0.15)" % (cv["n"], cv.get("survival", 0.0),
                                cv.get("chance", 0.0), cv.get("m13_mean", 0.0)),
        "premiums are PROXY-GRADE and ASSUMED (inline BS, r=%.2f%%, sigma=rv60 x "
        "%.2f); option listings UNVERIFIED (%s)" % (100 * R_RATE, MARKUP, LISTING[sym]),
        "RAW-close yield proxy: the gap is dividend + market noise; it overstates "
        "nothing it shouldn't but is not a ledger amount" if ledgered else
        "blind detector, declared rule (gap <= -0.8%, close below prior close, "
        "de-clustered 60 sessions); no ledger exists for this name",
    ]
    if small_n:
        honesty.append("SMALL-N: %d events is below the gym clocks' 30-40 -- a "
                       "REAL here is fragile and must not be traded on" % cv["n"])
    if not ledgered and sym == "PMGOLD":
        honesty.append("false-positive calibration point: PMGOLD pays no dividend; "
                       "any clock the wall returns here is built from crash gaps, "
                       "not a schedule -- read the verdict as NONE")

    return _finish_block(sym, cv, fmt_label, months, windows,
                         quiet, storm, share, span_mean, span_neg, len(spans),
                         years, effective, honesty)


def _finish_block(sym, cv, fmt_label, months, windows,
                  quiet, storm, share, span_mean, span_neg, n_spans, years,
                  effective, honesty) -> dict:
    block = {
        "ticker": sym,
        "built": "2026-12-10",
        "built_by": "lib_sweep.py (the little lib sweep, the wall's machinery)",
        "consumer": "condor filter (short-premium entry gating)",
        "law": ("a pattern is a shape with a schedule: %s's usable schedule is %s"
                % (sym, "month-clock " + "/".join(MNAMES[m] for m in months)
                   if effective == "REAL" else
                   "NONE found in its tape (measured; discovered candidate "
                   + (("/".join(MNAMES[m] for m in months)
                       + (" cleared the wall's bar on CRASH GAPS -- read as NONE: "
                          "no dividend exists, this is the false-positive "
                          "calibration point" if sym == "PMGOLD"
                          else " did not clear the REAL bar"))
                      if months else ": no events)"))),
        "clock": {"axis": "date", "period_months": 12, "months": months,
                  "survival": round(cv.get("survival", 0.0), 2),
                  "chance": cv.get("chance", None),
                  "holds": "%d/%d" % (cv.get("holds", 0), cv["n"]) if cv["n"] else "0/0",
                  "m13_chunks_mean": cv.get("m13_mean", None),
                  "m13_chunks_min": cv.get("m13_min", None),
                  "phase_agreement": cv.get("phase_agreement", "n/a"),
                  "verdict": cv["verdict"],
                  "source": cv["source"] + " [tape date format: %s]" % fmt_label,
                  "gym_window_check": cv.get("gym_win")},
        "danger_months": sorted(months) if effective == "REAL" else [],
        "quiet_months": quiet,        "measured_ex_div_span": {
            "window": "close j-3 -> close j+2 around each detected drop",
            "n": n_spans, "mean_pct": round(100 * span_mean, 2),
            "negative": "%d/%d" % (span_neg, n_spans),
            "note": "%s's own RAW tape; %s" % (
                sym, "the drop is real and measured -- the reason these months "
                     "are danger months" if span_neg * 2 > n_spans else
                     "the drops do NOT reliably drag the tape here"),
        },
        "storm_months_measured": {
            "months": storm,
            "basis": "months holding >= 10%% of %s's |close-to-close| >= 2%% "
                     "days (uniform share = 8.3%%)" % sym,
            "finding": "max big-move month share %.1f%% in %s over ~%d years"
                       % (100 * max(share.values()), MNAMES[max(share, key=share.get)], years),
        },
        "danger_windows": windows,
        "filter_rule": {
            "condor_entries": ("no NEW short-premium entry whose expiry lands "
                               "inside any window above" if windows else
                               "no measured calendar to gate on -- the clock "
                               "did not clear the REAL bar"),
            "quiet_calendar": "entries allowed in quiet months %s (measured "
                              "lowest big-move shares, <= 7.5%% vs uniform 8.3%%)"
                              % [MNAMES[m] for m in quiet],
            "hold_through_clock": "never hold the tape through an ex-div window "
                                  "(measured span drag %+.2f%% mean, %s negative)"
                                  % (100 * span_mean, "%d/%d" % (span_neg, n_spans)),
        },
        "honesty": honesty,
    }
    if "calib" in cv:
        block["yield_proxy_calibration"] = cv["calib"]
    if sym == "PMGOLD":
        block["verdict_for_use"] = ("NONE -- no dividend exists; the wall's REAL "
                                    "here is the false-positive calibration point "
                                    "(its events are crash gaps, not a schedule)")
    return block


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    print("=" * 78)
    print("LITTLE LIB SWEEP - 9 tickers x (clock, vol, yield, plumbing, KingCoin)")
    print("=" * 78)

    tapes, formats = {}, {}
    for sym in LEDGERED:
        tapes[sym], formats[sym] = load_tape(os.path.join(GYM, "%s.AX.csv" % sym), sym)
    tapes["VAS"], formats["VAS"] = load_tape(os.path.join(GYM, "VAS.csv"), "VAS")
    tapes["PMGOLD"], formats["PMGOLD"] = load_tape(PM_CSV, "PMGOLD")

    vas = tapes["VAS"]["Close"].rename("VAS")
    pm = tapes["PMGOLD"]["Close"].rename("PMGOLD")
    king = king_coin(vas, pm)
    k_cagr, k_maxdd = cagr(king), max_drawdown(king)
    print("tapes         : " + ", ".join("%s (%s, %d sessions)" % (s, formats[s], len(tapes[s])) for s in LIB))
    print("KINGCOIN      : replayed over %d shared sessions %s -> %s: CAGR %.2f%% "
          "maxDD %.1f%%  [quoted 7.15%% / -25.6%% -- %s]"
          % (len(king), king.index[0].date(), king.index[-1].date(),
             100 * k_cagr, 100 * k_maxdd,
             "MATCH" if abs(100 * k_cagr - KING_QUOTED[0]) < 0.05 else "DIFF -- investigate"))

    # ---- per ticker --------------------------------------------------------
    rows, blocks = [], []
    clocks = {}
    _plumbing_detail = {}
    for sym in LIB:
        df = tapes[sym]
        ledgered = sym in LEDGERED
        events = ledger_events(df, sym) if ledgered else blind_events(df)
        y = yield_proxy(events)
        # the CLOCK is fit on the clipped LEDGER DATES for ledgered names --
        # the gym's rule fits months of the ledger dates themselves (not the
        # tape sessions they map to); blind names fit their detector dates
        lo_iso = df.index[0].strftime("%Y-%m-%d")
        hi_iso = df.index[-1].strftime("%Y-%m-%d")
        led_dates = (load_exdiv(sym, [{"date": lo_iso}, {"date": hi_iso}])
                     if ledgered else [t.strftime("%Y-%m-%d") for t, _g, _a in events])
        cv = clock_verdict(led_dates, "%s (the wall's stated rule)"
                           % ("divledger ex-div dates clipped to the tape range"
                              if ledgered else
                              "BLIND RAW-gap drop detector, declared rule, no ledger"))
        # the quoted-2b reconciliation: the SAME wall measure clipped to the
        # gym tapes' own 2007-03-13 -> 2026-12-09 window (FINDINGS_2B is quoted)
        if ledgered:
            win = [d for d in led_dates if GYM_WIN[0] <= d <= GYM_WIN[1]]
            gv = clock_verdict(win, "gym-window clip %s->%s" % GYM_WIN)
            fn, fm, fh = FINDINGS_2B[sym]
            gv["match_2b"] = (gv["n"] == fn and list(gv["months"]) == list(fm)
                              and gv.get("holds") == fh)
            gv["quoted_2b"] = {"n": fn, "months": list(fm), "holds": fh}
            cv["gym_win"] = {k: gv[k] for k in
                             ("n", "months", "survival", "chance", "holds",
                              "m13_mean", "m13_min", "phase_agreement",
                              "verdict", "match_2b", "quoted_2b", "source")}
        if ledgered:
            led_pct = proxy_calibration_ledger(df, events)
            gp = proxy_calibration(events)
            cv["calib"] = ({"n_events_2017plus": gp.get("n", 0),
                            "gap_pct": round(gp.get("gap_pct", 0.0), 2),
                            "ledger_amount_over_close_pct": round(led_pct, 2),
                            "ratio": round(gp.get("gap_pct", 0.0) / led_pct, 2)
                            if led_pct else None} if gp.get("n") else None)
        clocks[sym] = cv

        # KingCoin verdict on the SHARED span (inner join, from genesis):
        # the coin is re-minted 50/50 at that span's first session -- the
        # like-for-like the owner's bar asks for
        tri = pd.concat([df["Close"], vas, pm], axis=1, join="inner").dropna()
        tri = tri[tri.index >= GENESIS]
        tk = pd.Series(tri.iloc[:, 0].to_numpy(float), index=tri.index)
        tv = tri["VAS"].to_numpy(float)
        tp = tri["PMGOLD"].to_numpy(float)
        kg = pd.Series(0.5 * tv / tv[0] + 0.5 * tp / tp[0], index=tri.index)
        t_cagr, t_maxdd = cagr(tk), max_drawdown(tk)
        k_same = cagr(kg)

        rv_now = 100 * rv_at(df["Close"].to_numpy(float), len(df) - 1)
        rv_lr = 100 * long_run_rv(df["Close"].to_numpy(float))
        sig_pl = plumbing(tri.iloc[:, 0])
        _plumbing_detail[sym] = sig_pl
        rows.append({
            "ticker": sym, "sessions": len(df),
            "span": "%s->%s" % (df.index[0].date(), df.index[-1].date()),
            "last": df["Close"].iloc[-1],
            "CAGR%": 100 * t_cagr, "maxDD%": 100 * t_maxdd,
            "shared_sessions": len(tri),
            "shared_span": "%s->%s" % (tri.index[0].date(), tri.index[-1].date()),
            "KingCAGR%": 100 * k_same, "edge_pp": 100 * (t_cagr - k_same),
            "rv60_now%": rv_now, "rv60_lr%": rv_lr,
            "drops": y["n"], "drops/yr": round(y["drops_per_yr"], 1),
            "yield%": round(y["yield_pct"], 1),
            "mean_drop%": round(100 * float(np.mean([g for _t, g, _a in events])), 2) if events else 0.0,
            "clock": "/".join(MNAMES[m] for m in cv["months"]) or "none",
            "surv": cv.get("survival", 0.0), "chance": cv.get("chance", 0.0),
            "m13": cv.get("m13_mean", 0.0), "clock_v": cv["verdict"],
            "straddle$": round(sig_pl["straddle"], 2),
            "BE%": round(sig_pl["be_move_pct"], 1),
            "strangle$": round(sig_pl["strangle"], 2),
            "condor$": round(sig_pl["condor"], 2),
            "strangle_v": pays_verdict(sig_pl["strangle"], 2),
            "condor_v": pays_verdict(sig_pl["condor"], 4),
            "listing": LISTING[sym],
        })
        blocks.append(danger_block(sym, df, events, cv, ledgered, formats[sym]))

    # ---- the matrix --------------------------------------------------------
    print("\n--- THE PROFILE MATRIX (profile over each ticker's own FULL RAW tape; "
          "verdict columns over the SHARED KingCoin span) ---")
    prof = pd.DataFrame([{k: r[k] for k in ("ticker", "sessions", "span", "last",
                                            "rv60_now%", "rv60_lr%", "drops", "drops/yr",
                                            "mean_drop%", "yield%")} for r in rows])
    print(prof.to_string(index=False))
    print("date formats: " + "; ".join("%s=%s" % (s, formats[s]) for s in LIB))
    print("yield proxy = sum of RAW gap-drop fractions per year, mean over years "
          "(the gap is dividend + market noise; stated, not hidden)")
    print("PMGOLD's drops/yield are CRASH GAPS -- no dividend exists; VAS's mix")
    print("distributions with crash gaps.  Neither has a ledger; both are detector")
    print("output, not dividend records.")
    cal_lines = []
    for r in rows:
        cv = clocks[r["ticker"]]
        if cv.get("calib"):
            c = cv["calib"]
            cal_lines.append("%s: gap %.2f%% vs ledger %.2f%% (ratio %.2f, n=%d)"
                             % (r["ticker"], c["gap_pct"],
                                c["ledger_amount_over_close_pct"], c["ratio"],
                                c["n_events_2017plus"]))
    if cal_lines:
        print("proxy calibration, recent decade (2017+): " + "; ".join(cal_lines))
        print("ratio ~1.0 = the gap proxy tracks the ledger amount; below 1.0 the")
        print("proxy is a FLOOR (the market drifts up through ex-dates and masks")
        print("part of the drop) -- read the yield column as a floor, not a yield.")

    print("\n--- THE CLOCKS (the wall: gym-rule month clock, hold + m13-chunks; "
          "REAL = worse of the two clears 2x chance by >= 0.15) ---")
    print("PRIMARY measure = the lib's FULL RAW tapes; the gym's quoted [2b] numbers")
    print("were measured on its own 5,000-session tapes (%s -> %s) -- the same wall"
          % GYM_WIN)
    print("measure clipped to THAT window is shown for reconciliation.")
    for r in rows:
        cv = clocks[r["ticker"]]
        rec = ""
        if "gym_win" in cv:
            gv = cv["gym_win"]
            rec = (" | gym-window: n=%d %s survival %.2f m13 %.2f vs [2b quoted] "
                   "n=%d %s holds=%d -> %s"
                   % (gv["n"], "/".join(MNAMES[m] for m in gv["months"]) or "-",
                      gv.get("survival", 0.0), gv.get("m13_mean", 0.0),
                      gv["quoted_2b"]["n"],
                      "/".join(MNAMES[m] for m in gv["quoted_2b"]["months"]),
                      gv["quoted_2b"]["holds"],
                      "MATCH" if gv["match_2b"] else "DIFF"))
        print("%-6s clock %-8s n=%-3d survival %.2f vs chance %.3f | m13 mean %.2f min %s "
              "agreement %s -> %s%s%s"
              % (r["ticker"], r["clock"] or "-", r["drops"], r["surv"], r["chance"],
                 r["m13"],
                 cv.get("m13_min", "n/a") if cv.get("m13_min") is not None else "n/a",
                 cv.get("phase_agreement", "n/a"), r["clock_v"],
                 "   [SMALL-N, fragile]" if r["drops"] < 12 else "", rec))
    print("month histograms (blind names): " + "; ".join(
        "%s %s" % (s, clocks[s].get("month_hist", "-")) for s in BLIND))
    print("VAS/PMGOLD clocks are DISCOVERED BLIND (no gym ledger exists).  PMGOLD")
    print("pays no dividend: its drops are CRASH GAPS, its clock REAL is the")
    print("false-positive calibration point, and its verdict is read as NONE.")
    print("The wall's date-axis family carries 1-2 month windows: a quarterly")
    print("distributor cannot clear it cleanly -- VAS 'weak' is that verdict, not")
    print("a contradiction of quarterly distributions.")

    print("\n--- THE OPTION PLUMBING (PROXY-GRADE, ASSUMED: inline BS, r=%.2f%%, "
          "sigma=rv60 x %.2f, %dDTE; entries every %d sessions over the shared span; "
          "credits in CONTRACT dollars, 1 contract = 100 shares; costs "
          "$10/leg/side + 0.5%% cross both ways) ---" % (100 * R_RATE, MARKUP, DTE, ENTRY_EVERY))
    for r in rows:
        pl = _plumbing_detail[r["ticker"]]
        print("%-6s n=%3d entries | ATM straddle $%6.2f (expiry BE %4.1f%% of spot) | "
              "d0.20 strangle $%6.2f vs $40 -> %-10s | d0.20 condor $%6.2f vs $80 "
              "-> %-10s | listing %s"
              % (r["ticker"], pl["n_entries"], r["straddle$"], r["BE%"],
                 r["strangle$"], r["strangle_v"], r["condor$"], r["condor_v"],
                 r["listing"]))

    print("\n--- THE VERDICT vs KINGCOIN (each ticker vs KingCoin over the SAME "
          "shared sessions, inner join from genesis %s) ---" % GENESIS.date())
    rank = sorted(rows, key=lambda r: -r["CAGR%"])
    print("%-6s %-12s %8s %8s %9s %9s %8s" % ("ticker", "shared_span", "CAGR%", "maxDD%",
                                              "KingCAGR%", "edge_pp", "sessions"))
    for r in rank:
        print("%-6s %-12s %+8.2f %+8.1f %+9.2f %+9.2f %8d"
              % (r["ticker"], r["shared_span"], r["CAGR%"], r["maxDD%"],
                 r["KingCAGR%"], r["edge_pp"], r["shared_sessions"]))
    print("KingCoin replay (full genesis span): CAGR %+.2f%% maxDD %.1f%% -- quoted "
          "7.15%% / -25.6%%" % (100 * k_cagr, 100 * k_maxdd))
    print("the brief's expected shape said PMGOLD wins outright -- the tape says:")
    print("NST/CHC/CSL out-CAGR PMGOLD on RAW price-only closes but at ~2x the")
    print("drawdown; PMGOLD wins the RISK column outright (shallowest maxDD in")
    print("the lib, %.1f%%) -- and these are price-only CAGRs: the ledgered names"
          % max(r["maxDD%"] for r in rows))
    print("paid dividends the RAW tape never credits (the yield column is the proxy).")

    # ---- the synthesis -----------------------------------------------------
    print("\n--- THE SYNTHESIS (both gates: plumbing PAYS and a REAL clock) ---")
    # PMGOLD's wall-verdict REAL is the declared false-positive calibration
    # point -- its events are crash gaps, not a schedule -- so its effective
    # clock verdict for the synthesis is NONE.
    def effective_clock(r):
        return "NONE (false-positive)" if r["ticker"] == "PMGOLD" else r["clock_v"]
    both = [r for r in rows
            if effective_clock(r) == "REAL"
            and ("PAYS" in (r["strangle_v"], r["condor_v"]))]
    pl_only = [r for r in rows
               if effective_clock(r) == "REAL" and r not in both and
               ("MARGINAL" in (r["strangle_v"], r["condor_v"]))]
    if both:
        for r in both:
            print("  %-6s passes BOTH gates (clock %s %s; %s) -- listing %s"
                  % (r["ticker"], r["clock"],
                     "REAL %.2f/%.2f" % (r["surv"], r["chance"]),
                     "strangle+condor" if r["strangle_v"] == r["condor_v"] == "PAYS"
                     else ("strangle" if r["strangle_v"] == "PAYS" else "condor"),
                     r["listing"]))
    else:
        print("  NONE: no ticker in the lib passes both gates -- the lib has no "
              "option-ready name at 1-lot retail scale (honest headline)")
    if pl_only:
        print("  clock-REAL but plumbing MARGINAL: " +
              ", ".join("%s (%s)" % (r["ticker"], r["condor_v"]) for r in pl_only))
    real_any = [r["ticker"] for r in rows if effective_clock(r) == "REAL"]
    print("  clock-REAL names: %s | plumbing-PAYS names: %s" % (
        real_any or "none",
        [r["ticker"] for r in rows if "PAYS" in (r["strangle_v"], r["condor_v"])] or "none"))
    liquid = [r["ticker"] for r in both if "believed" in r["listing"]]
    print("  believed-LIQUID names passing both gates: %s" % (liquid or "none"
          "  -- the unknown-listing names are P1/IBKR questions, not buildables now"))

    # ---- write the consumer JSON -------------------------------------------
    doc = {"built": "2026-12-10", "built_by": "lib_sweep.py (the little lib sweep)",
           "consumer": "condor filter (short-premium entry gating)",
           "law": "one block per ticker, the bhp_danger_windows.json shape; clocks "
                  "are the wall's; the seven gym names use their ledgers (the wall's "
                  "stated rule), VAS/PMGOLD are blind-detected; PMGOLD pays no "
                  "dividend and its verdict is the false-positive calibration point",
           "tape_formats": formats,
           "tickers": blocks}
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as f:
        import json
        json.dump(doc, f, indent=2)
    print("\nwritten : %s (%d ticker blocks)" % (os.path.relpath(OUT_JSON, HERE), len(blocks)))

    print()
    print("[law] every number is measured over the named data; quoted numbers (gym "
          "2b, KingCoin) are")
    print("      marked; premiums are PROXY-GRADE and ASSUMED; chance levels travel "
          "with every")
    print("      survival; blind detectors were declared before running; "
          "deterministic, no RNG, no wall clocks.")
    return rows, blocks, king


if __name__ == "__main__":
    main()
