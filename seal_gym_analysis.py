"""SEAL GYM ANALYSIS - the measured testbed on the RAW Market Index bars.

Input:  data/seal_gym/marketindex/<TICKER>.csv  (Date,Open,High,Low,Close,Volume)
        7 tickers, RAW UNADJUSTED OHLCV from Market Index (2007-03-13 .. 2026-12-09).
        CHC-1.csv is a byte-identical duplicate of CHC.csv and is ignored.

DECLARED BEFORE MEASUREMENT (prereg - nothing below is tuned after peeking):

  H1 event metric      : the OVERNIGHT GAP  g[t] = open[t]/close[t-1] - 1.
                         (an ex-dividend step is by construction an overnight gap)
  H2 event threshold   : per ticker, the 2nd percentile of that ticker's own
                         overnight-gap distribution (the worst ~2% tail).
  H3 clock candidates  : period N in [60, 400] calendar days (60d floor kills
                         weekly/noise harmonics, 400d ceiling stays annual-ish).
  H4 tolerance window  : an event "matches" the clock iff, with anchor a and
                         period N, there is an integer k >= 1 with
                         |d - (a + k*N)| <= 14 calendar days - each event must
                         map to its OWN beat (no beat shared, no k=0 escape).
  H5 clock fit         : (N, anchor) maximising the matched fraction; ties
                         broken by lower mean |residual|, then LARGER N (a
                         bigger period is the more falsifiable claim).
  H6 tide definition   : "BHP moving" = |BHP close-to-close return| > 1% on the
                         same date as the NST event.
  H7 EOFY window       : entry = close of the session immediately before the
                         last-10-June block, exit = close of the 10th July
                         session (a contiguous 20-session window, exit-entry=20).
  H8 Bedford organs    : the exact seal_gym.py gates - DECISION body/range >= 0.80
                         (B bull / R red), INDECISION <= 0.15, REJECTION max-wick /
                         body >= 2.0 (top gate, overrides), bullish/bearish
                         ENGULFING, PIERCING, DARK_CLOUD (same formulas).

The Yahoo-lane dividend ledger (data/seal_gym/<SYM>_divledger.csv) is consulted
ONLY AFTERWARDS, as hygiene attribution (steps near ex-div dates) - never in
discovery.  Attribution window: most negative overnight gap within +/-5
calendar days of each ledger ex-div date.

Pure python stdlib.  Deterministic: no RNG, no wall clocks (the time law).

Usage:  python seal_gym_analysis.py
"""
import csv
import math
import os
import statistics
import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "data", "seal_gym", "marketindex")
LEDGER = os.path.join(ROOT, "data", "seal_gym")

TICKERS = ["BHP", "CBA", "WBC", "NST", "CSL", "JBH", "CHC"]

# ---- the declared constants (H1-H8) --------------------------------------
EVENT_PCTILE = 0.02          # H2: 2nd percentile
CLOCK_N_MIN = 60             # H3
CLOCK_N_MAX = 400            # H3
TOL_DAYS = 14                # H4
TIDE_MOVE = 0.01             # H6
EOFY_JUNE_TAIL = 10          # H7
EOFY_JULY_HEAD = 10          # H7
DECISION_RATIO = 0.80        # H8
INDECISION_RATIO = 0.15      # H8
REJECTION_RATIO = 2.00       # H8
ATTR_WINDOW = 5              # post-hoc ledger attribution window (days)


# ---------------------------------------------------------------------------
# io + helpers
# ---------------------------------------------------------------------------
def iso(d):
    return "%04d-%02d-%02d" % (int(d) // 10000, (int(d) // 100) % 100, int(d) % 100)


def ordn(dstr):
    return datetime.date(int(dstr[:4]), int(dstr[5:7]), int(dstr[8:10])).toordinal()


def from_ord(o):
    return datetime.date.fromordinal(o).isoformat()


def load_raw(sym):
    rows = []
    with open(os.path.join(RAW, "%s.csv" % sym)) as f:
        for r in csv.DictReader(f):
            if not r["Date"] or not r["Close"] or not r["Open"]:
                continue
            rows.append({"date": iso(r["Date"]),
                         "o": float(r["Open"]), "h": float(r["High"]),
                         "l": float(r["Low"]), "c": float(r["Close"]),
                         "v": float(r["Volume"]) if r["Volume"] else 0.0})
    return rows


def gaps(rows):
    """overnight gaps g[t] = open[t]/close[t-1] - 1  (H1) -> [(i, g)]."""
    return [(i, rows[i]["o"] / rows[i - 1]["c"] - 1.0)
            for i in range(1, len(rows)) if rows[i - 1]["c"] > 0]


def crets(rows):
    """close-to-close returns -> [(i, r)]."""
    return [(i, rows[i]["c"] / rows[i - 1]["c"] - 1.0)
            for i in range(1, len(rows)) if rows[i - 1]["c"] > 0]


def pctile(vals, p):
    """linear-interpolation percentile."""
    s = sorted(vals)
    if not s:
        return float("nan")
    k = (len(s) - 1) * p
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (k - lo)


def pearson(pairs):
    n = len(pairs)
    if n < 3:
        return float("nan")
    mx = statistics.fmean(x for x, _ in pairs)
    my = statistics.fmean(y for _, y in pairs)
    sxx = math.sqrt(sum((x - mx) ** 2 for x, _ in pairs))
    syy = math.sqrt(sum((y - my) ** 2 for _, y in pairs))
    sxy = sum((x - mx) * (y - my) for x, y in pairs)
    return sxy / (sxx * syy) if sxx > 0 and syy > 0 else float("nan")


def ret_by_date(rows):
    return {rows[i]["date"]: r for i, r in crets(rows)}


def month_hist(dstrs):
    h = {}
    for d in dstrs:
        m = int(d[5:7])
        h[m] = h.get(m, 0) + 1
    return h


def dominant_months(dstrs, frac=0.20):
    h = month_hist(dstrs)
    tot = max(1, len(dstrs))
    return sorted(m for m, c in h.items() if c / tot >= frac)


def month_clock(dstrs, k=2):
    """the calendar-month clock: fraction of events inside the top-k months
    (chance baseline = k/12)."""
    if not dstrs:
        return None
    h = month_hist(dstrs)
    top = sorted(h.items(), key=lambda kv: (-kv[1], kv[0]))[:k]
    hit = sum(c for _m, c in top)
    return {"months": sorted(m for m, _c in top), "hit": hit,
            "n": len(dstrs), "survival": hit / float(len(dstrs)),
            "chance": k / 12.0}


def load_ledger(sym):
    path = os.path.join(LEDGER, "%s.AX_divledger.csv" % sym)
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [(r["Date"], r["Amount_AUD"]) for r in csv.DictReader(f)
                if r["Date"]]


# ---------------------------------------------------------------------------
# blind calendar-clock discovery (H2, H3, H4, H5)
# ---------------------------------------------------------------------------
def detect_events(rows):
    g = gaps(rows)
    thr = pctile([x for _, x in g], EVENT_PCTILE)      # H2 - declared tail
    return thr, [(i, x) for i, x in g if x <= thr]


def fit_clock(ev_dates):
    """H3-H5: scan period N and anchor; survival = fraction of events that map
    to their OWN beat k >= 1 within +/-TOL_DAYS."""
    days = [ordn(d) for d in ev_dates]
    if len(days) < 3:
        return None
    base = days[0]
    best = None
    for n in range(CLOCK_N_MIN, CLOCK_N_MAX + 1):
        for phase in sorted(set((d - base) % n for d in days)):
            anchor = base + phase
            matched, errs, ks = [], [], []
            for d in days:
                k = int(round((d - anchor) / float(n)))
                if k < 1:
                    continue
                off = abs(d - (anchor + k * n))
                if off <= TOL_DAYS:
                    matched.append(d)
                    errs.append(off)
                    ks.append(k)
            frac = len(matched) / float(len(days))
            mean_err = statistics.fmean(errs) if errs else TOL_DAYS + 1.0
            key = (-frac, mean_err, -n)
            if best is None or key < best[0]:
                best = (key, n, anchor, frac, matched, ks)
    _key, n, anchor, frac, matched, ks = best
    # base period: if matched events only ever sit on every g-th beat, the
    # true clock is g*n (e.g. a 182d dividend clock is every 3rd beat of 61d)
    g = 0
    for k in ks:
        g = math.gcd(g, k)
    n_base = n * g if g > 1 else n
    return {"N": n, "N_base": n_base, "beat_gcd": g,
            "anchor": from_ord(anchor), "survival": frac,
            "matched": len(matched), "events": len(days),
            "matched_days": sorted(from_ord(d) for d in matched)}


# ---------------------------------------------------------------------------
# hygiene (RAW verdict) - measure, never assume
# ---------------------------------------------------------------------------
def hygiene(rows, ledger):
    g = [(ordn(rows[i]["date"]), x) for i, x in gaps(rows)]
    g.sort()
    steps, erased = [], 0
    in_range = [d for d, _a in ledger
                if rows[0]["date"] <= d <= rows[-1]["date"]]
    for d in in_range:
        o = ordn(d)
        near = [x for od, x in g if abs(od - o) <= ATTR_WINDOW]
        if near and min(near) <= -0.01:
            steps.append((d, min(near)))
        else:
            erased += 1
    return {"first": rows[0], "last": rows[-1],
            "dup_dates": len(rows) - len(set(r["date"] for r in rows)),
            "zero_vol": sum(1 for r in rows if r["v"] == 0.0),
            "ledger_in_range": len(in_range),
            "steps_seen": steps, "steps_erased": erased}


# ---------------------------------------------------------------------------
# Bedford organs (H8 - exact seal_gym.py gates)
# ---------------------------------------------------------------------------
def bar_organs(rows):
    labels = []
    for b in rows:
        rng = b["h"] - b["l"]
        body = abs(b["c"] - b["o"])
        up = b["h"] - max(b["o"], b["c"])
        dn = min(b["o"], b["c"]) - b["l"]
        lab = {"organ": "BODY", "b": "B" if b["c"] >= b["o"] else "R"}
        if rng > 0 and body / rng >= DECISION_RATIO:
            lab["organ"] = "DECISION"
        elif rng > 0 and body / rng <= INDECISION_RATIO:
            lab["organ"] = "INDECISION"
        if body > 0 and max(up, dn) / body >= REJECTION_RATIO:
            lab["organ"] = "REJECTION"      # top gate: rejection overrides
        labels.append(lab)
    organs = {
        "DECISION": sum(1 for x in labels if x["organ"] == "DECISION"),
        "DECISION_B": sum(1 for x in labels
                          if x["organ"] == "DECISION" and x["b"] == "B"),
        "DECISION_R": sum(1 for x in labels
                          if x["organ"] == "DECISION" and x["b"] == "R"),
        "INDECISION": sum(1 for x in labels if x["organ"] == "INDECISION"),
        "REJECTION": sum(1 for x in labels if x["organ"] == "REJECTION"),
    }
    eng = pierce = dark = 0
    for i in range(1, len(rows)):
        p, b = rows[i - 1], rows[i]
        p_body = abs(p["c"] - p["o"])
        b_body = abs(b["c"] - b["o"])
        if p_body == 0 or b_body == 0:
            continue
        p_red, p_grn = p["c"] < p["o"], p["c"] > p["o"]
        b_red, b_grn = b["c"] < b["o"], b["c"] > b["o"]
        if p_red and b_grn and b["o"] <= p["c"] and b["c"] >= p["o"]:
            eng += 1                        # bullish engulfing
        elif p_grn and b_red and b["o"] >= p["c"] and b["c"] <= p["o"]:
            eng += 1                        # bearish engulfing
        mid1 = (p["o"] + p["c"]) / 2.0
        if p_red and b_grn and b["o"] < p["l"] and mid1 < b["c"] < p["o"]:
            pierce += 1                     # piercing line
        if p_grn and b_red and b["o"] > p["h"] and p["o"] < b["c"] < mid1:
            dark += 1                       # dark cloud cover
    organs["ENGULFING"] = eng
    organs["PIERCING"] = pierce
    organs["DARK_CLOUD"] = dark
    return organs


# ---------------------------------------------------------------------------
# EOFY window (H7)
# ---------------------------------------------------------------------------
def eofy(rows):
    out = []
    years = sorted(set(int(r["date"][:4]) for r in rows))
    for y in years:
        june = [i for i, r in enumerate(rows)
                if int(r["date"][:4]) == y and int(r["date"][5:7]) == 6]
        july = [i for i, r in enumerate(rows)
                if int(r["date"][:4]) == y and int(r["date"][5:7]) == 7]
        if len(june) < EOFY_JUNE_TAIL or len(july) < EOFY_JULY_HEAD:
            continue
        entry = june[-EOFY_JUNE_TAIL:][0] - 1
        exit_ = july[:EOFY_JULY_HEAD][-1]
        if entry < 0 or exit_ - entry != 20:
            continue
        out.append((y, rows[entry]["date"], rows[exit_]["date"],
                    rows[exit_]["c"] / rows[entry]["c"] - 1.0))
    base = [rows[i + 20]["c"] / rows[i]["c"] - 1.0
            for i in range(len(rows) - 20)]
    return out, base


# ---------------------------------------------------------------------------
# main testbed
# ---------------------------------------------------------------------------
def main():
    data = {sym: load_raw(sym) for sym in TICKERS}

    print("=" * 78)
    print("SEAL GYM ANALYSIS - RAW Market Index bars (declared thresholds H1-H8)")
    print("=" * 78)

    # ---------- 0. integrity ----------
    print("\n0. INTEGRITY")
    for sym in TICKERS:
        rows = data[sym]
        print("  %-4s rows=%d span=%s..%s dup_dates=%d zero_vol=%d"
              % (sym, len(rows), rows[0]["date"], rows[-1]["date"],
                 len(rows) - len(set(r["date"] for r in rows)),
                 sum(1 for r in rows if r["v"] == 0.0)))

    # ---------- 1. hygiene: RAW vs ADJUSTED ----------
    print("\n1. HYGIENE - RAW-UNADJUSTED PROBE (dividend step-drops intact?)")
    hyg = {}
    for sym in ("CBA", "WBC"):
        rows = data[sym]
        led = load_ledger(sym)
        h = hygiene(rows, led)
        hyg[sym] = h
        print("  %s: ledger ex-div in range=%d | overnight step <= -1%% within "
              "+/-5d at %d | erased at %d"
              % (sym, h["ledger_in_range"], len(h["steps_seen"]),
                 h["steps_erased"]))
        for d, x in h["steps_seen"][-6:]:
            print("      %s  step %+0.2f%%" % (d, 100 * x))
        mags = [x for _d, x in h["steps_seen"]]
        if mags:
            print("      step magnitudes: min %+.2f%% median %+.2f%% max %+.2f%%"
                  % (100 * min(mags), 100 * statistics.median(mags),
                     100 * max(mags)))
        print("      raw price sanity: first close %.2f (%s) vs last close "
              "%.2f (%s) - both real traded levels"
              % (rows[0]["c"], rows[0]["date"], rows[-1]["c"], rows[-1]["date"]))

    # ---------- 2. blind calendar-clock discovery ----------
    print("\n2a. CALENDAR-CLOCK DISCOVERY, BLIND (thr = 2nd-pct overnight gap; "
          "N in [60,400]d; tol +/-14d; own-beat)")
    clocks = {}
    for sym in TICKERS:
        rows = data[sym]
        thr, ev = detect_events(rows)
        ev_dates = [rows[i]["date"] for i, _x in ev]
        c = fit_clock(ev_dates)
        clocks[sym] = {"thr": thr, "ev_dates": ev_dates, "clock": c}
        if c is None:
            print("  %-4s thr=%+.2f%% events=%d  no clock" % (sym, 100 * thr, len(ev)))
            continue
        chance = min(1.0, (2 * TOL_DAYS + 1) / float(c["N_base"]))
        dom = dominant_months(ev_dates)
        on_dom = dominant_months(c["matched_days"])
        med_int = statistics.median(
            [ordn(ev_dates[k + 1]) - ordn(ev_dates[k])
             for k in range(len(ev_dates) - 1)])
        print("  %-4s thr=%+.2f%% events=%-4d N=%3dd(gcd %d -> base %dd) "
              "anchor=%s survival=%.2f (%d/%d, chance=%.2f) "
              "med-consec-interval=%5.0fd"
              % (sym, 100 * thr, len(ev), c["N"], c["beat_gcd"], c["N_base"],
                 c["anchor"], c["survival"], c["matched"], c["events"],
                 chance, med_int))
        print("       all-event months %s -> dominant %s | on-clock months %s "
              "-> dominant %s" % (month_hist(ev_dates), dom,
                                  month_hist(c["matched_days"]), on_dom))
        mc = month_clock(ev_dates)
        print("       MONTH-CLOCK: top-2 months %s hold %d/%d events "
              "(survival %.2f vs chance %.2f)"
              % (mc["months"], mc["hit"], mc["n"], mc["survival"], mc["chance"]))

    # ---------- 2b. post-hoc attribution stage (declared) ----------
    print("\n2b. DIVIDEND-CLOCK ATTRIBUTION (post-hoc, declared: the same "
          "clock machinery fitted on ledger ex-div dates, not blind)")
    dclocks = {}
    for sym in TICKERS:
        rows = data[sym]
        led = load_ledger(sym)
        in_range = [d for d, _a in led if rows[0]["date"] <= d <= rows[-1]["date"]]
        c = fit_clock(in_range)
        dclocks[sym] = c
        if c is None:
            print("  %-4s ledger ex-div in range=%d  no clock" % (sym, len(in_range)))
            continue
        chance = min(1.0, (2 * TOL_DAYS + 1) / float(c["N_base"]))
        on_dom = dominant_months(c["matched_days"])
        ivs = [ordn(in_range[i + 1]) - ordn(in_range[i])
               for i in range(len(in_range) - 1)]
        mc = month_clock(in_range)
        print("  %-4s ex-div dates=%-3d N=%3dd(gcd %d -> base %dd) anchor=%s "
              "survival=%.2f (%d/%d, chance=%.2f) med-interval=%4.0fd | "
              "MONTH-CLOCK %s holds %d/%d (survival %.2f vs chance %.2f)"
              % (sym, len(in_range), c["N"], c["beat_gcd"], c["N_base"],
                 c["anchor"], c["survival"], c["matched"], c["events"], chance,
                 statistics.median(ivs), mc["months"], mc["hit"], mc["n"],
                 mc["survival"], mc["chance"]))

    cba_m = (dominant_months(dclocks["CBA"]["matched_days"])
             if dclocks["CBA"] else dominant_months(clocks["CBA"]["clock"]["matched_days"]))
    wbc_m = (dominant_months(dclocks["WBC"]["matched_days"])
             if dclocks["WBC"] else dominant_months(clocks["WBC"]["clock"]["matched_days"]))
    print("  OFFSET VERDICT: CBA clock months %s vs WBC %s -> %s"
          % (cba_m, wbc_m,
             "OFFSET (disjoint)" if not set(cba_m) & set(wbc_m)
             else "NOT offset (shared months)"))

    # ---------- 3. tide test ----------
    print("\n3. TIDE TEST (NST vs BHP materials proxy; NST vs CSL null pair)")
    nst_rows = data["NST"]
    thr_n, ev_n = detect_events(nst_rows)
    bhp_r = ret_by_date(data["BHP"])
    csl_r = ret_by_date(data["CSL"])
    nst_r = ret_by_date(nst_rows)
    tide_hit = tide_aligned = 0
    for i, x in ev_n:
        b = bhp_r.get(nst_rows[i]["date"])
        if b is not None and abs(b) > TIDE_MOVE:
            tide_hit += 1
            if (b > 0) == (x < 0):
                tide_aligned += 1
    nst_c = crets(nst_rows)
    pb = [(r, bhp_r[nst_rows[i]["date"]]) for i, r in nst_c
          if nst_rows[i]["date"] in bhp_r]
    pc = [(r, csl_r[nst_rows[i]["date"]]) for i, r in nst_c
          if nst_rows[i]["date"] in csl_r]
    rb, rc = pearson(pb), pearson(pc)
    all_bhp_days = [abs(x) for x in bhp_r.values()]
    base_rate = 100.0 * sum(1 for x in all_bhp_days if x > TIDE_MOVE) / len(all_bhp_days)
    ev_bhp_abs = [abs(bhp_r[nst_rows[i]["date"]]) for i, _x in ev_n
                  if nst_rows[i]["date"] in bhp_r]
    print("  NST drop events=%d (thr %+.2f%%): BHP moved >1%% same day on %d "
          "(%.0f%%) - of those, NST/BHP same-sign %d"
          % (len(ev_n), 100 * thr_n, tide_hit,
             100.0 * tide_hit / max(1, len(ev_n)), tide_aligned))
    print("      BHP >1%% baseline over ALL days: %.0f%% -> enrichment %.2fx | "
          "mean |BHP move| on NST event days %.2f%% vs all days %.2f%%"
          % (base_rate, (100.0 * tide_hit / max(1, len(ev_n))) / base_rate,
             100 * statistics.fmean(ev_bhp_abs),
             100 * statistics.fmean(all_bhp_days)))
    print("  raw daily-return correlation: NST/BHP %.3f | NST/CSL %.3f"
          % (rb, rc))
    thr_b, ev_b = detect_events(data["BHP"])
    hit_b = sum(1 for i, _x in ev_b
                if abs(nst_r.get(data["BHP"][i]["date"], 0.0)) > TIDE_MOVE)
    print("  reverse: BHP drop events=%d (thr %+.2f%%) with NST >1%% same day: "
          "%d (%.0f%%)" % (len(ev_b), 100 * thr_b, hit_b,
                           100.0 * hit_b / max(1, len(ev_b))))

    # ---------- 4. EOFY (JBH) ----------
    print("\n4. EOFY TEST (JBH; last-10-June + first-10-July = 20 sessions)")
    wins, base = eofy(data["JBH"])
    wret = [r for _y, _a, _b, r in wins]
    bw = statistics.fmean(base)
    bp = 100.0 * sum(1 for x in base if x > 0) / len(base)
    wm = statistics.fmean(wret) if wret else float("nan")
    ws = statistics.pstdev(wret) if len(wret) > 1 else float("nan")
    wp = 100.0 * sum(1 for x in wret if x > 0) / max(1, len(wret))
    z = (wm - bw) / (ws / math.sqrt(len(wret))) if ws > 0 else float("nan")
    for y, a, b, r in wins:
        print("  %d  %s -> %s  %+6.2f%%" % (y, a, b, 100 * r))
    print("  EOFY windows n=%d mean %+.2f%% positive %.0f%% | baseline all "
          "20-session windows mean %+.2f%% positive %.0f%% | z=%.2f "
          "(n~%d -> weak stats)"
          % (len(wret), 100 * wm, wp, 100 * bw, bp, z, len(wret)))

    # ---------- 5. Bedford organs ----------
    print("\n5. BEDFORD ORGANS (per 100 bars; DECISION 0.80 B/R | "
          "INDECISION 0.15 | REJECTION 2.0 | engulf/pierce/dark-cloud)")
    organ_tbl = {}
    for sym in TICKERS:
        rows = data[sym]
        o = bar_organs(rows)
        n = len(rows)
        organ_tbl[sym] = o
        print("  %-4s n=%-5d DEC %4.1f (%.1fB/%.1fR) | INDEC %4.1f | "
              "REJ %4.1f | ENG %4.1f PIERCE %4.1f DARK %4.1f"
              % (sym, n,
                 100.0 * o["DECISION"] / n,
                 100.0 * o["DECISION_B"] / n,
                 100.0 * o["DECISION_R"] / n,
                 100.0 * o["INDECISION"] / n,
                 100.0 * o["REJECTION"] / n,
                 100.0 * o["ENGULFING"] / (n - 1),
                 100.0 * o["PIERCING"] / (n - 1),
                 100.0 * o["DARK_CLOUD"] / (n - 1)))

    print("\nREMINDER: thresholds H1-H8 were fixed before any periodicity was "
          "measured; the ledger was opened only for post-hoc attribution.")
    return {"clocks": clocks, "tide": (tide_hit, len(ev_n)), "eofy": wins,
            "organs": organ_tbl}


if __name__ == "__main__":
    main()
