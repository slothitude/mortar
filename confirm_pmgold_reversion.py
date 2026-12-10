"""PMGOLD big-down reversion — PRE-REGISTERED confirmation test.

This file was written BEFORE it was ever run on the out-of-sample half.
Everything below — the split dates, the rule, the outcome window, the
permutation design and its seed, and the pass/fail gates — was fixed here
first so the OOS numbers cannot be tuned after the fact. REFUTED and
NOT CONFIRMED are acceptable verdicts and are reported exactly as computed.

PRE-REGISTRATION (fixed before the first run)
---------------------------------------------
HYPOTHESIS
  PMGOLD mean-reverts after big down days: the probability that the close
  5 trading days after a "big-down" day is HIGHER than that day's close
  exceeds the unconditional 5-day-up base rate — and the effect survives
  out-of-sample. (Discovery observation, full sample 2011->2026: +0.148
  at 1d, +0.158 at 5d, n=88 — counts only, never called an edge.)

DATA (read-only)
  data/PMGOLD.csv — Close column, YYYYMMDD dates. Daily return =
  pct_change of Close (first row NaN). Levels > 0, duplicate dates keep
  the last row, index sorted — identical cleaning to price_ingest.py,
  so this test measures the same quantity the scan measured.

SPLIT (fixed by calendar, not by looking)
  in-sample      2011-01-01 .. 2021-12-31
  out-of-sample  2022-01-01 .. 2026-12-09   (includes the 2026 drawdown)

RULE — derived on the IN-SAMPLE HALF ONLY, then applied FROZEN to OOS
  big-down day = in-window daily return <= -2.0 * sigma_IS, where
  sigma_IS = std() of the in-sample returns ALONE (ddof=1, pandas
  default — the same estimator price_ingest.py uses full-sample).
  The OOS half never sees its own sigma; the IS threshold is carried
  over unchanged.

OUTCOME (both windows measured the same way)
  "up 5d" at date t = Close(t+5) > Close(t), t+5 a trading day WITHIN
  the same window. A window's last 5 trading days therefore have no
  valid outcome and are excluded from the conditional rate AND the base
  rate — which also keeps the two halves independent at the seam.
  base rate = fraction of the window's valid-outcome days that are up 5d.

TEST
  OOS: conditional rate P(up 5d | big-down) vs the OOS base rate; delta
  and n_OOS reported exactly. p-value: shuffle of the day ordering —
  permute the OOS up-indicator 2000x with numpy default_rng(seed
  20261210), the big-down day mask held FIXED (same counts, same n every
  rep), each rep records the rate at the masked positions; p = (1 +
  #{reps >= observed}) / 2001 (add-one, so p is never 0). The shuffle
  preserves the marginal base rate exactly, so the test asks precisely:
  is this subset's rate above the exchangeable null?

PASS GATES (fixed before running; checked in this order)
  CONFIRMED (pending paper)   delta >= +0.05  AND  p <= 0.05  AND  n_OOS >= 40
  NOT CONFIRMED — noise       otherwise, while delta >= 0
  REFUTED OOS                 delta < 0
  n_OOS == 0: the test cannot run — "NOT CONFIRMED — no OOS events".

Run:  python confirm_pmgold_reversion.py    # read-only; prints, writes nothing
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "data", "PMGOLD.csv")

DATE_COL, DATE_FORMAT, VALUE_COL = "Date", "%Y%m%d", "Close"

IS_END = "2021-12-31"      # in-sample last day
OOS_START = "2022-01-01"   # out-of-sample first day
OOS_END = "2026-12-09"     # out-of-sample last day (today)

BIG_MOVE_SIGMA = 2.0       # big-down = return <= -2.0 * sigma_IS
HORIZON = 5                # outcome window, trading days
N_SHUFFLES = 2000          # permutation reps
SEED = 20261210            # fixed before the first run

GATE_DELTA = 0.05
GATE_P = 0.05
GATE_N = 40


# ---------------------------------------------------------------------------
# Load — exactly price_ingest.py's cleaning, nothing added.
# ---------------------------------------------------------------------------
def load_levels():
    df = pd.read_csv(CSV)
    dates = pd.to_datetime(df[DATE_COL].astype(str), format=DATE_FORMAT)
    levels = pd.Series(df[VALUE_COL].astype(float).values, index=dates,
                       name="pmgold")
    levels = levels[levels > 0]
    levels = levels[~levels.index.duplicated(keep="last")].sort_index()
    return levels


# ---------------------------------------------------------------------------
# One window. threshold is passed in (None = derive it here, in-sample only);
# outcomes are measured WITHIN the window so the halves never touch.
# ---------------------------------------------------------------------------
def window_stats(levels, rets, start, end, threshold):
    m = (levels.index >= pd.Timestamp(start)) & (levels.index <= pd.Timestamp(end))
    lv, rt = levels[m], rets[m]
    if threshold is None:
        threshold = -BIG_MOVE_SIGMA * float(rt.dropna().std())
    future = lv.shift(-HORIZON)
    valid = future.notna()
    up = (future > lv)
    big_dn = rt <= threshold
    sel = big_dn & valid
    n = int(sel.sum())
    rate = float(up[sel].mean()) if n else None
    bn = int(valid.sum())
    base = float(up[valid].mean()) if bn else None
    return dict(
        threshold=threshold, rows=len(lv),
        n=n, rate=rate, base_n=bn, base=base,
        delta=(rate - base) if (rate is not None and base is not None) else None,
        up_valid=up[valid].to_numpy(dtype=bool),
        ev_valid=(big_dn & valid)[valid].to_numpy(dtype=bool),
    )


def permutation_p(up_valid, ev_valid, observed):
    n_ev = int(ev_valid.sum())
    if n_ev == 0:
        return None
    rng = np.random.default_rng(SEED)
    hits = 0
    for _ in range(N_SHUFFLES):
        rate_b = up_valid[rng.permutation(up_valid.size)][ev_valid].mean()
        if rate_b >= observed:
            hits += 1
    return (1 + hits) / (N_SHUFFLES + 1)   # add-one: p is never 0


def main():
    levels = load_levels()
    rets = levels.pct_change()
    print(f"=== PMGOLD big-down reversion — pre-registered confirmation ===")
    print(f"  source: data/PMGOLD.csv  rows {len(levels)}  "
          f"span {levels.index[0].date()} -> {levels.index[-1].date()}")
    print(f"  split: in-sample 2011-01-01..{IS_END} | "
          f"out-of-sample {OOS_START}..{OOS_END}")
    print(f"  rule: big-down = return <= -2.0 * sigma_IS (in-sample only), "
          f"outcome = Close(t+{HORIZON}) > Close(t), within-window\n")

    iss = window_stats(levels, rets, "2011-01-01", IS_END, None)
    oos = window_stats(levels, rets, OOS_START, OOS_END, iss["threshold"])

    p = (permutation_p(oos["up_valid"], oos["ev_valid"], oos["rate"])
         if oos["rate"] is not None else None)

    if oos["rate"] is None:
        verdict = "NOT CONFIRMED — no OOS events"
    elif (oos["delta"] >= GATE_DELTA and p <= GATE_P and oos["n"] >= GATE_N):
        verdict = "CONFIRMED (pending paper)"
    elif oos["delta"] >= 0.0:
        verdict = "NOT CONFIRMED — noise"
    else:
        verdict = "REFUTED OOS"

    thr = iss["threshold"]
    print("hypothesis: P(up 5d | big-down day) > base 5d up rate, "
          "out-of-sample (rule frozen from in-sample)")
    print(f"in-sample stat: P(up 5d | big-down) = {iss['rate']:.3f}  "
          f"base = {iss['base']:.3f}  delta = {iss['delta']:+.3f}  "
          f"n = {iss['n']}  (sigma_IS = {float(rets[(levels.index <= pd.Timestamp(IS_END))].dropna().std()):.4%}, "
          f"threshold = {thr:.4%})")
    print(f"OOS stat:       P(up 5d | big-down) = {oos['rate']:.3f}  "
          f"base = {oos['base']:.3f}  delta = {oos['delta']:+.3f}  "
          f"n = {oos['n']}  (threshold applied frozen)")
    print(f"p: {p:.4f}  (permutation: {N_SHUFFLES} shuffles of day ordering, "
          f"mask fixed, seed {SEED})")
    print(f"n: {oos['n']}")
    print(f"VERDICT: {verdict}\n")
    print("Honesty: a confirmed conditional rate is still not a tradeable edge "
          "until costs, execution and the VAS pairing gate pass.")


if __name__ == "__main__":
    main()
