"""MORTAR price ingest — the first bridge between market price data and the
observation ledger (owner goal: "get mortar to find the patterns", 2026-12-10).

Reads the house CSVs (READ-ONLY — nothing here edits a csv), computes daily
returns per series, derives a small set of typed events, and writes
data/market_observations.jsonl — one JSON line per event:

  {"series", "date", "etype", "value", "return",
   "provenance": {"source": "<csv filename>", "confidence": "documented"}}

House honesty law: provenance on every line, nothing invented. Every event is
computed from the csv rows alone — no fills, no forward-looking smoothing, no
assumed calendar. The jsonl is REWRITTEN atomically on each ingest: the ledger
is a deterministic function of the csvs, so re-running never duplicates lines.

Series (the three inputs that exist today):
  kingcoin  data/house_bank/hb_nav.csv   nav_aud  ISO dates. The VAS:PMGOLD
            50/50 daily-rebalanced pool NAV (house_bank.py's founding
            backtest), 2011-01-05 -> today.
  pmgold    data/PMGOLD.csv              Close    YYYYMMDD. Byte-identical to
            C:/Users/aaron/omni/.selftest/PMGOLD.csv (md5 377d8cbf...); the
            local copy wins, the omni copy is the READ-ONLY fallback if the
            local one ever moves. Provenance names whichever file was read.
  vas       data/seal_gym/VAS.csv        Close    YYYYMMDD. The index leg of
            the house pair — the same raw closes house_bank.py reads,
            2009-05-08 -> today. RAW closes, no distributions, so its events
            are price events, not total-return events.

Event vocabulary (value means something different per type):
  big_move       |return| >= BIG_MOVE_SIGMA * sigma(returns); value = level
  drawdown_start first day the level sits <= DRAWDOWN_DEPTH under its
                 running high — dated when the excursion becomes KNOWABLE,
                 one per episode; value = level that day
  drawdown_end   first day after that excursion at a new all-time high
                 (recovery); value = level that day. An episode still
                 underwater at the end of the data emits NO end event.
  regime_flip    (kingcoin only) the MA_WINDOW-day mean of daily returns
                 crosses zero; value = that mean

--scan is read-only: it recomputes everything in memory (writes nothing) and
asks whether simple recurring patterns exist — P(next-day up | big-down) vs
the base rate, and friends — printed as a counted table. n and rate only;
anything under MIN_SAMPLES samples is flagged "insufficient evidence" and
deltas are reported but never called an edge. The scan ends with a PAIR
section (owner law: every strategy is judged as PMGOLD vs VAS): vas's own
big-down/big-up rows in the same counted shape, then the one cross-series
row that matters — P(vas up 5d | pmgold big-down) against vas's own base
rate, i.e. does gold dipping tell you anything about the index. A pmgold
gate day vas itself did not trade is dropped, and the pairing gate line
prints how many gate days survived. mortar is imported for its
provenance schema (normalize_provenance) so the ledger's {"source",
"confidence"} shape stays identical to the walls'.

Run:
  python price_ingest.py            # ingest (writes the jsonl) + scan
  python price_ingest.py --scan     # scan only, read-only
  python price_ingest.py --ingest   # ingest only
"""
import json
import os
import sys
from collections import Counter

import numpy as np
import pandas as pd

import mortar

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSONL = os.path.join(HERE, "data", "market_observations.jsonl")

BIG_MOVE_SIGMA = 2.0   # |daily return| >= 2 sigma of that series' own returns
DRAWDOWN_DEPTH = -0.10  # 10% under the running high opens a drawdown episode
MA_WINDOW = 50          # regime-flip mean, in trading days
MIN_SAMPLES = 30        # below this the scan refuses to read a pattern
HORIZONS = (1, 5, 20)   # "next day up", "next 5 days up", "next 20 days up"

PMGOLD_FALLBACK = r"C:\Users\aaron\omni\.selftest\PMGOLD.csv"

SERIES = [
    dict(
        name="kingcoin",
        csv=os.path.join(HERE, "data", "house_bank", "hb_nav.csv"),
        fallback=None,
        date_col="date", date_format="%Y-%m-%d", value_col="nav_aud",
        regime_flips=True,
        note="VAS:PMGOLD 50/50 daily-rebalanced pool NAV (house_bank.py)",
    ),
    dict(
        name="pmgold",
        csv=os.path.join(HERE, "data", "PMGOLD.csv"),
        fallback=PMGOLD_FALLBACK,
        date_col="Date", date_format="%Y%m%d", value_col="Close",
        regime_flips=False,
        note="PMGOLD daily close (gold leg of the pair)",
    ),
    dict(
        name="vas",
        csv=os.path.join(HERE, "data", "seal_gym", "VAS.csv"),
        fallback=None,
        date_col="Date", date_format="%Y%m%d", value_col="Close",
        regime_flips=False,
        note="VAS daily close (index leg of the pair)",
    ),
]


# ---------------------------------------------------------------------------
# Load — one series per spec. Levels must be positive (returns are ratios);
# duplicate dates keep the last row; the index is sorted. The provenance
# source is the basename of the file ACTUALLY read, never an assumed one.
# ---------------------------------------------------------------------------
def resolve_csv(spec):
    if os.path.exists(spec["csv"]):
        return spec["csv"]
    if spec["fallback"] and os.path.exists(spec["fallback"]):
        return spec["fallback"]
    raise FileNotFoundError(
        f"[{spec['name']}] no csv at {spec['csv']} (fallback {spec['fallback']} missing too)"
    )


def build_series(spec):
    src = resolve_csv(spec)
    df = pd.read_csv(src)
    dates = pd.to_datetime(df[spec["date_col"]].astype(str), format=spec["date_format"])
    levels = pd.Series(df[spec["value_col"]].astype(float).values, index=dates,
                       name=spec["name"])
    levels = levels[levels > 0]
    levels = levels[~levels.index.duplicated(keep="last")].sort_index()

    rets = levels.pct_change()          # first day NaN — no prior close
    sigma = float(rets.dropna().std())  # the series' own daily scale
    dd = levels / levels.cummax() - 1.0

    rec = dict(
        spec=spec, source=os.path.basename(src), levels=levels, rets=rets,
        sigma=sigma,
        big_dn=rets <= -BIG_MOVE_SIGMA * sigma,
        big_up=rets >= BIG_MOVE_SIGMA * sigma,
        dd=dd,
        dd_start=pd.Series(False, index=levels.index),
        dd_end=pd.Series(False, index=levels.index),
        flip_up=pd.Series(False, index=levels.index),
        flip_dn=pd.Series(False, index=levels.index),
        ma=pd.Series(np.nan, index=levels.index, dtype=float),
    )

    # regime flips — 50d MA of daily returns crossing zero (kingcoin only)
    if spec["regime_flips"]:
        ma = rets.rolling(MA_WINDOW).mean()
        s = np.sign(ma)
        flip = s.ne(s.shift(1)) & s.notna() & s.shift(1).notna()
        rec["ma"], rec["flip_up"], rec["flip_dn"] = ma, flip & (ma > 0), flip & (ma < 0)

    rec["events"], rec["episodes"] = find_events(rec)
    return rec


# ---------------------------------------------------------------------------
# Events — one walk per series. A drawdown episode opens on the first day the
# level is 10%+ under its running high and closes on the first day back at a
# new high; anything still open at the last row emits no end (honest gap).
# ---------------------------------------------------------------------------
def find_events(rec):
    levels, rets = rec["levels"], rec["rets"]
    sigma, dd = rec["sigma"], rec["dd"]
    events = []
    in_dd = False
    for i in range(len(levels)):
        ts = levels.index[i]
        date = ts.strftime("%Y-%m-%d")
        level = float(levels.iloc[i])
        ret = float(rets.iloc[i]) if pd.notna(rets.iloc[i]) else None

        if ret is not None and abs(ret) >= BIG_MOVE_SIGMA * sigma:
            events.append(_event(rec, date, "big_move", level, ret))

        d = float(dd.iloc[i])
        if not in_dd and d <= DRAWDOWN_DEPTH:
            in_dd = True
            rec["dd_start"].iloc[i] = True
            events.append(_event(rec, date, "drawdown_start", level, ret))
        elif in_dd and d >= 0.0:
            in_dd = False
            rec["dd_end"].iloc[i] = True
            events.append(_event(rec, date, "drawdown_end", level, ret))

        if rec["flip_up"].iloc[i] or rec["flip_dn"].iloc[i]:
            events.append(_event(rec, date, "regime_flip",
                                 float(rec["ma"].iloc[i]), ret))

    events.sort(key=lambda e: (e["date"], e["series"], e["etype"]))
    episodes = {
        "n": int(rec["dd_start"].sum()),
        "open": in_dd,  # last excursion never recovered to a new high
        "deepest": float(dd.min()),
        "deepest_date": dd.idxmin().strftime("%Y-%m-%d"),
    }
    return events, episodes


def _event(rec, date, etype, value, ret):
    return {
        "series": rec["spec"]["name"],
        "date": date,
        "etype": etype,
        "value": round(float(value), 6),
        "return": round(ret, 8) if ret is not None else None,
        "provenance": mortar.normalize_provenance(
            {"source": rec["source"], "confidence": "documented"}),
    }


# ---------------------------------------------------------------------------
# Ingest — rewrite the ledger atomically (tmp file + os.replace): a re-run
# never duplicates and a crash never leaves a half-written ledger.
# ---------------------------------------------------------------------------
def ingest(records):
    events = []
    for rec in records:
        events.extend(rec["events"])
    events.sort(key=lambda e: (e["date"], e["series"], e["etype"]))
    tmp = OUT_JSONL + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    os.replace(tmp, OUT_JSONL)
    return events


# ---------------------------------------------------------------------------
# Scan — read-only conditional rates. Outcome for horizon h is "the level h
# days later is higher than today" (levels.shift, not a single-later return),
# so "next 5 days up" really is the 5-day move. Every row prints n; under
# MIN_SAMPLES the verdict is "insufficient evidence" and the rate is not read.
# ---------------------------------------------------------------------------
def up_after(rec, cond, horizon):
    # validity is "a future level exists" — NaN > x is False in pandas, so the
    # comparison alone cannot mark the tail window invalid
    future = rec["levels"].shift(-horizon)
    up = (future > rec["levels"])
    sel = cond & future.notna()
    n = int(sel.sum())
    rate = float(up[sel].mean()) if n else None
    return n, rate


def base_rate(rec, horizon):
    future = rec["levels"].shift(-horizon)
    n = int(future.notna().sum())
    return n, float((future > rec["levels"]).mean())


def scan(records):
    by_name = {r["spec"]["name"]: r for r in records}
    for rec in records:
        spec, name = rec["spec"], rec["spec"]["name"]
        levels = rec["levels"]
        first, last = levels.index[0].strftime("%Y-%m-%d"), levels.index[-1].strftime("%Y-%m-%d")
        counts = Counter(e["etype"] for e in rec["events"])
        ep = rec["episodes"]
        print(f"\n=== {name} — {spec['note']} ===")
        print(f"  source: {rec['source']}  span {first} -> {last}  "
              f"{len(levels)} rows  daily sigma {rec['sigma']:.4%}  "
              f"2-sigma threshold {BIG_MOVE_SIGMA * rec['sigma']:.4%}")
        print(f"  events: " + ", ".join(f"{k}={counts.get(k, 0)}" for k in
              ("big_move", "drawdown_start", "drawdown_end", "regime_flip")
              if counts.get(k)))
        print(f"  drawdowns >=10%: {ep['n']} episodes, {int(ep['open'])} still open, "
              f"deepest {ep['deepest']:.1%} on {ep['deepest_date']}")

        patterns = [
            ("big-down day", rec["big_dn"], (1, 5)),
            ("big-up day", rec["big_up"], (1, 5)),
            ("drawdown-start day", rec["dd_start"], (1, 5, 20)),
            ("drawdown-end day", rec["dd_end"], (1, 5)),
        ]
        if spec["regime_flips"]:
            patterns.append(("regime-flip up", rec["flip_up"], (1, 5)))
            patterns.append(("regime-flip down", rec["flip_dn"], (1, 5)))

        print(f"  {'pattern':<22}{'outcome':<16}{'n':>6}{'rate':>9}{'base':>9}"
              f"{'delta':>9}  verdict")
        for label, cond, horizons in patterns:
            for h in horizons:
                n, rate = up_after(rec, cond, h)
                bn, base = base_rate(rec, h)
                verdict = ("insufficient evidence" if n < MIN_SAMPLES else "measured")
                delta = (rate - base) if rate is not None else float("nan")
                rate_s = f"{rate:.3f}" if rate is not None else "  -  "
                print(f"  {label:<22}{f'P(up {h}d)':<16}{n:>6}{rate_s:>9}"
                      f"{base:>9.3f}{delta:>+9.3f}  {verdict}")

    # PAIR — owner law: every strategy is judged as PMGOLD vs VAS. The vas
    # rows repeat the pmgold section's shape (its own big-down/big-up gates);
    # the pairing row is the only cross-series one: does a pmgold big-down
    # day tell you anything about vas? The gate fires on pmgold's own dates
    # and is reindexed onto vas's — gate days vas did not trade drop out, and
    # the gate line prints how many survived.
    pm, vas = by_name["pmgold"], by_name["vas"]
    print(f"\n=== PAIR — PMGOLD vs VAS (owner law: judged as the pair) ===")
    rows = []
    for label, cond in (("vas big-down", vas["big_dn"]),
                        ("vas big-up", vas["big_up"])):
        for h in (1, 5):
            n, rate = up_after(vas, cond, h)
            bn, base = base_rate(vas, h)
            rows.append((label, f"P(up {h}d)", n, rate, base))
    gated = int(pm["big_dn"].sum())
    pn, prate = up_after(
        vas, pm["big_dn"].reindex(vas["levels"].index, fill_value=False), 5)
    bn, base = base_rate(vas, 5)
    rows.append(("pmgold big-down", "P(vas up 5d)", pn, prate, base))

    print(f"  {'pattern':<22}{'outcome':<16}{'n':>6}{'rate':>9}{'base':>9}"
          f"{'delta':>9}  verdict")
    for label, outcome, n, rate, base in rows:
        verdict = ("insufficient evidence" if n < MIN_SAMPLES else "measured")
        delta = (rate - base) if rate is not None else float("nan")
        rate_s = f"{rate:.3f}" if rate is not None else "  -  "
        print(f"  {label:<22}{outcome:<16}{n:>6}{rate_s:>9}"
              f"{base:>9.3f}{delta:>+9.3f}  {verdict}")
    print(f"  pairing gate: {gated} pmgold big-down days; {pn} of them carry a "
          f"vas level that day and 5 vas trading days ahead")

    print(f"\n[scan] MIN_SAMPLES={MIN_SAMPLES}: rows under it are counts only, "
          "not patterns. Deltas are observations, not edges.")


def main():
    records = [build_series(spec) for spec in SERIES]
    if "--scan" in sys.argv:
        scan(records)
        return
    if "--ingest" in sys.argv:
        events = ingest(records)
        per = "  ".join(f"{r['spec']['name']}={len(r['events'])}" for r in records)
        print(f"[ingest] {len(events)} events -> data/market_observations.jsonl  ({per})")
        return
    events = ingest(records)
    counts = Counter(e["series"] for e in events)
    print(f"[ingest] {len(events)} events -> data/market_observations.jsonl  "
          + "  ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    scan(records)


if __name__ == "__main__":
    main()
