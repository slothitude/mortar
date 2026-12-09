"""SEAL-GYM: the 8-ticker ASX universe for MORTAR's Bedford experiments.

Four clocks, one tide, one null baseline, one seasonality:

    BHP.AX  iron-ore cyclicals     CBA.AX  financials  Feb/Aug clock
    WBC.AX  financials  May/Nov clock   NST.AX  gold (confound control)
    CSL.AX  defensive (null baseline)   JBH.AX  EOFY June-30 seasonality
    CHC.AX  REIT (rate cycle)           ^AXJO   the market tide (S&P/ASX 200)

    VAS.csv  the VANGUARD AUSTRALIAN SHARES INDEX ETF - THE INDEX FUND TO BEAT.
             Owner-supplied raw feed (Date as YYYYMMDD int, OHLCV only, no
             AdjClose, no dividend ledger): NEVER fetched, never overwritten.
             Owner law 12-09: the STANDING PAIR is VAS:PMGOLD - the real close
             prices ARE the index; every gym strategy is judged against VAS
             buy-and-hold over the SAME window (section 6).

DATA HYGIENE LAW (owner directive): <ticker>.csv holds RAW UNADJUSTED OHLCV
(candlestick anatomy needs the real wicks); every EX_DIVIDEND the source
reports is written as an explicit ledger event <ticker>_divledger.csv so an
ex-div gap-down is never mistaken for a DARK_CLOUD reversal
(EX_DIVIDEND happens-before GAP_DOWN).  Adjust status is MEASURED, not
assumed: if the raw closes show the characteristic dividend step-drop at the
ledger dates the series is raw; if smoothed, the source is ADJUSTED and the
calendar test is impaired - and that gets reported.

CALENDAR-CLOCK DISCOVERY is blind: signature events are found purely from
price anatomy (drop of X% + gap-down + no reversal continuation), the clock
is fitted on the detected events alone, and the M13 test demands the clock
reproduce EVERY detected event.  The dividend ledger is consulted only
afterwards, as hygiene attribution (which events are ex-div, which are
market).

Usage:
    python seal_gym.py fetch     # download 8 tickers -> data/seal_gym/
    python seal_gym.py run       # organs + clocks + tide + EOFY + findings
    python seal_gym.py all

Pure python stdlib.  Deterministic: no RNG, no wall clocks (the time law).
"""
import csv
import json
import os
import re
import statistics
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "seal_gym")

# the universe: ticker -> (sector, expected clock)
UNIVERSE = [
    ("BHP.AX", "iron-ore cyclicals", "semi-annual heavy dividend"),
    ("CBA.AX", "financials", "Feb/Aug reporting+dividend clock"),
    ("WBC.AX", "financials", "May/Nov reporting+dividend clock (offset)"),
    ("NST.AX", "gold miner (confound control)", "semi-annual dividend"),
    ("CSL.AX", "defensive healthcare (null baseline)", "none expected"),
    ("JBH.AX", "consumer seasonality", "EOFY June-30 / July rebound"),
    ("CHC.AX", "REIT (rate cycle)", "quarterly-ish distributions"),
    ("^AXJO", "S&P/ASX 200 index (the tide)", "none (index, no divs)"),
]
TICKERS = [t[0] for t in UNIVERSE]

# ---------------------------------------------------------------------------
# Bedford bar-organ gates (owner spec, verbatim thresholds)
# ---------------------------------------------------------------------------
DECISION_RATIO = 0.80    # body/range >= 0.80 -> DECISION bar (B=bull, R=red)
INDECISION_RATIO = 0.15  # body/range <= 0.15 -> INDECISION bar
REJECTION_RATIO = 2.00   # wick/body >= 2.0 -> REJECTION (pin bar)

# calendar-clock discovery
BIG_MOVE = 0.025         # |close-to-close| >= 2.5% -> a BIG move (tide test)
SIG_MOVE = 0.015         # |close-to-close| >= 1.5% -> signature candidate
GAP_MOVE = 0.005         # open gap <= -0.5% of prior close -> a gap-down
GAP_DOMINANCE = 0.35     # |gap| >= 35% of |ret| -> gap-driven (ex-div shape)
NO_RECOVERY_DAYS = 3     # event day + 3 sessions must NOT reclaim prior close
MIN_CLOCK_EVENTS = 4     # need >= 4 events to call a clock
DOMINANT_MONTH_FRAC = 0.20   # a month holds the clock if >= 20% of events
INTERVAL_TOLERANCE = 0.45    # gaps within +/-45% of the fitted period

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

TIDE_MOVE = 0.005        # |XJO day| >= 0.5% counts as "the tide moved"


# ---------------------------------------------------------------------------
# fetch
# ---------------------------------------------------------------------------
def http_get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:            # noqa: BLE001 - any transport error
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError("fetch failed %s: %s" % (url, last))


def local_date(ts, gmtoff):
    """Yahoo bar timestamps are the exchange-local OPEN epoch; adding the
    exchange UTC offset recovers the local calendar date (the naive gmtime
    read shifts Sydney summer bars a day back - measured, not assumed)."""
    return time.strftime("%Y-%m-%d", time.gmtime(ts + gmtoff))


def fetch_ticker(sym):
    """Full daily history + dividend events from the public chart endpoint."""
    q = sym.replace("^", "%5E")
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s"
           "?period1=0&period2=2147483647&interval=1d&events=div" % q)
    blob = json.loads(http_get(url).decode("utf-8", "replace"))
    res = blob["chart"]["result"][0]
    ts = res["timestamp"]
    gmtoff = res["meta"].get("gmtoffset", 36000)
    q0 = res["indicators"]["quote"][0]
    adj = None
    if res["indicators"].get("adjclose"):
        adj = res["indicators"]["adjclose"][0].get("adjclose")
    os.makedirs(DATA, exist_ok=True)
    slug = sym.replace("^", "X")          # ^AXJO -> XAXJO (filesystem safe)
    path = os.path.join(DATA, "%s.csv" % slug)
    n = 0
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Open", "High", "Low", "Close", "Volume",
                    "AdjClose"])
        for i, t in enumerate(ts):
            o, h, l, c, v = (q0["open"][i], q0["high"][i], q0["low"][i],
                             q0["close"][i], q0["volume"][i])
            if None in (o, h, l, c):
                continue                   # dead padded rows carry nulls
            w.writerow([local_date(t, gmtoff),
                        round(o, 4), round(h, 4), round(l, 4), round(c, 4),
                        v if v is not None else "",
                        round(adj[i], 4) if adj and adj[i] is not None else ""])
            n += 1
    ev = (res.get("events") or {}).get("dividends") or {}
    dpath = os.path.join(DATA, "%s_divledger.csv" % slug)
    with open(dpath, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Event", "Amount_AUD"])
        for row in sorted(ev.values(), key=lambda r: r["date"]):
            w.writerow([time.strftime("%Y-%m-%d", time.gmtime(row["date"])),
                        "EX_DIVIDEND", row.get("amount", "")])
    return path, n, len(ev)


def cmd_fetch():
    os.makedirs(DATA, exist_ok=True)
    for sym, sector, _clock in UNIVERSE:
        try:
            path, n, ndiv = fetch_ticker(sym)
            print("FETCH %-8s %-32s rows=%-6d divs=%-4d -> %s"
                  % (sym, sector, n, ndiv, os.path.basename(path)))
        except Exception as e:            # noqa: BLE001
            print("FETCH %-8s FAILED: %s" % (sym, e))
        time.sleep(2.0)


# ---------------------------------------------------------------------------
# load + helpers
# ---------------------------------------------------------------------------
def load(sym):
    slug = sym.replace("^", "X")
    rows = []
    with open(os.path.join(DATA, "%s.csv" % slug)) as f:
        for r in csv.DictReader(f):
            rows.append({
                "date": r["Date"],
                "o": float(r["Open"]), "h": float(r["High"]),
                "l": float(r["Low"]), "c": float(r["Close"]),
                "v": float(r["Volume"]) if r["Volume"] else 0.0,
                "adj": float(r["AdjClose"]) if r["AdjClose"] else None,
            })
    divs = []
    dpath = os.path.join(DATA, "%s_divledger.csv" % slug)
    if os.path.exists(dpath):
        with open(dpath) as f:
            for r in csv.DictReader(f):
                if r["Date"]:
                    divs.append((r["Date"], float(r["Amount_AUD"])))
    return rows, divs


def idx_ge(dates_sorted, d):
    """Index of first date >= d (the ex-div effective session), else None."""
    import bisect
    i = bisect.bisect_left(dates_sorted, d)
    return i if i < len(dates_sorted) else None


# ---------------------------------------------------------------------------
# Bedford bar-organ extraction
# ---------------------------------------------------------------------------
def bar_organs(rows):
    """DECISION 0.80 B/R | INDECISION 0.15 | REJECTION 2.0 | engulfing |
    piercing | dark cloud - the exact owner gates, over raw unadjusted bars."""
    labels = []
    for b in rows:
        rng = b["h"] - b["l"]
        body = abs(b["c"] - b["o"])
        up = b["h"] - max(b["o"], b["c"])
        dn = min(b["o"], b["c"]) - b["l"]
        lab = {"date": b["date"], "organ": "BODY",
               "b": "B" if b["c"] >= b["o"] else "R"}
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
    return organs, labels


def exdiv_collisions(rows, divs, labels):
    """HYGIENE LAW check: bar-organ signals (dark cloud = bearish reversal)
    that actually sit on an ex-div step - the false reversals the ledger
    exists to catch (EX_DIVIDEND happens-before GAP_DOWN)."""
    import bisect
    dates = [r["date"] for r in rows]
    idxs = set()
    for d, _amt in divs:
        i = idx_ge(dates, d)
        if i is not None:
            for k in range(max(0, i - 1), min(i + 3, len(rows))):
                idxs.add(k)
    dark = [i for i in range(1, len(rows))
            if _is_dark_cloud(rows[i - 1], rows[i])]
    hit = [rows[i]["date"] for i in dark if i in idxs]
    return len(dark), hit


def _is_dark_cloud(p, b):
    if p["c"] <= p["o"] or b["c"] >= b["o"] or b["o"] <= p["h"]:
        return False
    mid1 = (p["o"] + p["c"]) / 2.0
    return p["o"] < b["c"] < mid1


# ---------------------------------------------------------------------------
# adjust-status probe (measure, never assume)
# ---------------------------------------------------------------------------
def adjust_status(rows, divs):
    """Raw closes must show the dividend step-drop NEAR the ledger ex-div
    date; AdjClose must NOT (it is the smoothed twin).

    Measured source quirks (CBA/WBC probed by hand): the event date is coarse
    - often the record date, sometimes a non-trading day (Sundays in the old
    era), and the effective step session can land at -1..+2 sessions around
    it - so the step is tested in a +/-2-session window, not at one offset."""
    dates = [r["date"] for r in rows]
    checked = stepped_raw = stepped_adj = 0
    drops = []
    for d, amt in divs:
        i = idx_ge(dates, d)
        if i is None:
            continue
        exp = amt / rows[i]["c"]            # dividend as a yield of price
        thr = max(0.004, 0.8 * exp)
        hit = False
        ahit = False
        for k in range(max(1, i - 1), min(i + 3, len(rows))):
            r = (rows[k]["c"] - rows[k - 1]["c"]) / rows[k - 1]["c"]
            if r < 0 and abs(r) >= thr:
                hit = True
                drops.append(abs(r))
            if rows[k]["adj"] is not None and rows[k - 1]["adj"]:
                ra = (rows[k]["adj"] - rows[k - 1]["adj"]) / rows[k - 1]["adj"]
                if ra < 0 and abs(ra) >= thr:
                    ahit = True
        checked += 1
        stepped_raw += 1 if hit else 0
        stepped_adj += 1 if ahit else 0
    if checked == 0:
        return {"status": "unknown", "frac": 0.0, "median_step": 0.0,
                "checked": 0}
    frac = stepped_raw / checked
    status = ("RAW/UNADJUSTED" if frac >= 0.7 else
              "PARTIAL-step (%.0f%%)" % (frac * 100) if frac >= 0.3 else
              "ADJUSTED-smoothed (IMPAIRED)")
    return {"status": status, "frac": frac,
            "median_step": statistics.median(drops) if drops else 0.0,
            "checked": checked,
            "adj_also_stepped_frac": stepped_adj / checked}


# ---------------------------------------------------------------------------
# blind calendar-clock discovery
# ---------------------------------------------------------------------------
def detect_signature_events(rows):
    """Blind: drops whose shape is a gap-down with no reversal continuation -
    the ex-div / step-change signature.  Dividend scale (1.5%), not crash
    scale: an ex-div of ~2% must clear the gate.  No calendar, no ledger, no
    month hints."""
    out = []
    for i in range(1, len(rows)):
        prev, b = rows[i - 1], rows[i]
        if prev["c"] <= 0:
            continue
        ret = (b["c"] - prev["c"]) / prev["c"]
        gap = (b["o"] - prev["c"]) / prev["c"]
        if ret > -SIG_MOVE or gap > -GAP_MOVE:
            continue
        if abs(gap) < GAP_DOMINANCE * abs(ret):
            continue                        # drift-crash shape, not a gap
        lim = min(i + NO_RECOVERY_DAYS, len(rows) - 1)
        if any(rows[k]["c"] >= prev["c"] for k in range(i, lim + 1)):
            continue                        # reversed -> NOT the ex-div shape
        out.append({"date": b["date"], "ret": ret, "gap": gap, "i": i})
    return out


def fit_clock(dates):
    """Fit 'a drop of X% recurs every ~N days / months M' from event dates
    alone.  Returns dominant months, median interval, interval regularity and
    the M13 survival (fraction of events the clock reproduces)."""
    days = sorted(dates)
    if len(days) < MIN_CLOCK_EVENTS:
        return {"months": [], "interval_days": None, "cv": None,
                "survival": 0.0, "regular": False}
    t = [time.mktime(time.strptime(d, "%Y-%m-%d")) for d in days]
    gaps = [(t[i + 1] - t[i]) / 86400.0 for i in range(len(t) - 1)]
    med = statistics.median(gaps)
    mean = statistics.mean(gaps)
    sd = statistics.pstdev(gaps) if len(gaps) > 1 else 0.0
    cv = sd / mean if mean else 9e9
    counts = {}
    for d in days:
        counts[int(d[5:7])] = counts.get(int(d[5:7]), 0) + 1
    thresh = max(2.0, DOMINANT_MONTH_FRAC * len(days))
    dom = sorted(m for m, c in counts.items() if c >= thresh)
    in_dom = sum(c for m, c in counts.items() if m in dom)
    surv = in_dom / len(days)
    tol = INTERVAL_TOLERANCE
    regular = bool(gaps) and (sum(1 for g in gaps
                                  if abs(g - med) <= tol * med) / len(gaps)
                              >= 0.7)
    return {"months": dom, "interval_days": med, "cv": cv,
            "survival": surv, "regular": regular, "gaps": gaps}


def month_name(months):
    return "+".join(MONTHS[m - 1] for m in months) if months else "-"


def clock_report(sym, rows, divs):
    """Full per-ticker clock discovery + ledger attribution (post-hoc)."""
    sig = detect_signature_events(rows)
    dates = [r["date"] for r in rows]
    # hygiene attribution: which detected events sit on a ledger EX_DIVIDEND
    for e in sig:
        j = idx_ge(dates, e["date"])
        e["ledger"] = False
        e["amount"] = 0.0
        for d, amt in divs:
            k = idx_ge(dates, d)
            if k is not None and abs(k - e["i"]) <= 1:
                e["ledger"] = True
                e["amount"] = amt
                break
    div_ev = [e for e in sig if e["ledger"]]
    res_ev = [e for e in sig if not e["ledger"]]

    cdiv = fit_clock([e["date"] for e in div_ev])
    cres = fit_clock([e["date"] for e in res_ev])
    xs = [abs(e["ret"]) for e in sig]
    # era split: did the calendar itself shift? (half history each side)
    era = {"early": [], "late": []}
    if div_ev:
        mid = div_ev[len(div_ev) // 2]["date"]
        for e in div_ev:
            era["early" if e["date"] < mid else "late"].append(e["date"])
    era_months = {k: fit_clock(v)["months"] for k, v in era.items()}
    # specials: div-aligned events falling OUTSIDE the fitted clock months
    off_clock = [e for e in div_ev
                 if cdiv["months"] and int(e["date"][5:7]) not in cdiv["months"]]
    # ledger-side check: do the ledger ex-div dates themselves carry the clock?
    led_months = sorted({int(d[5:7]) for d, _ in divs})
    return {
        "ticker": sym,
        "sig_events": len(sig),
        "div_aligned": len(div_ev),
        "residual": len(res_ev),
        "drop_x_pct": statistics.median(xs) * 100.0 if xs else 0.0,
        "div_x_pct": (statistics.median([abs(e["ret"]) for e in div_ev])
                      * 100.0 if div_ev else 0.0),
        "div_clock": cdiv,
        "res_clock": cres,
        "era_months": era_months,
        "off_clock_events": off_clock,
        "ledger_divs": len(divs),
        "ledger_months": led_months,
        # M13 on ledger dates: every ledger ex-div falls in the clock months
        "ledger_m13": (sum(1 for d, _ in divs if int(d[5:7]) in cdiv["months"])
                       / len(divs)) if divs and cdiv["months"] else 0.0,
        "sig_dates": [e["date"] for e in sig],
        "res_dates": [e["date"] for e in res_ev],
    }


def clock_verdict(c):
    """Human verdict per ticker from the discovery result."""
    if c["div_aligned"] >= MIN_CLOCK_EVENTS and c["div_clock"]["months"] \
            and c["div_clock"]["survival"] == 1.0 and c["div_clock"]["regular"]:
        months = month_name(c["div_clock"]["months"])
        per = c["div_clock"]["interval_days"] / 30.44
        return "CLOCK: %s semi-annual (~%.1f mo, X~%.1f%%, M13=%.2f)" \
            % (months, per, c["drop_x_pct"], c["div_clock"]["survival"])
    if c["div_aligned"] >= MIN_CLOCK_EVENTS and c["div_clock"]["months"]:
        em = c["era_months"]
        return ("weak clock: %s (surv %.2f, regular=%s; era split %s -> %s)"
                % (month_name(c["div_clock"]["months"]),
                   c["div_clock"]["survival"], c["div_clock"]["regular"],
                   month_name(em.get("early", [])),
                   month_name(em.get("late", []))))
    if c["div_aligned"] > 0:
        return "div events but no stable clock (%d events)" % c["div_aligned"]
    return "no dividend-scale clock (null)"


# ---------------------------------------------------------------------------
# tide test (do-operator confound): NST big moves vs the XJO tide
# ---------------------------------------------------------------------------
def tide_test(nst, xjo, other=None):
    """Do-operator confound: for every NST big move classify the XJO same-day
    move as tide-aligned / anti-aligned / neutral, against the deterministic
    chance baseline 0.5 * P(|XJO| >= thr) (no RNG).  Plus event-day vs
    all-days correlation, and the NST-vs-BHP confound pair."""
    def triad(pairs, thr):
        a = an = n = 0
        for x, y in pairs:
            if abs(y) < thr:
                n += 1
            elif (y > 0) == (x > 0):
                a += 1
            else:
                an += 1
        tot = max(1, a + an + n)
        return a / tot, an / tot, n / tot

    nr = [(nst[i]["date"], (nst[i]["c"] - nst[i - 1]["c"]) / nst[i - 1]["c"])
          for i in range(1, len(nst))]
    xr = [(xjo[i]["date"], (xjo[i]["c"] - xjo[i - 1]["c"]) / xjo[i - 1]["c"])
          for i in range(1, len(xjo))]
    xmap = dict(xr)
    nmap = dict(nr)

    big = [(d, r) for d, r in nr if abs(r) >= BIG_MOVE]
    ev_pairs = [(r, xmap.get(d, 0.0)) for d, r in big]
    a, an, neu = triad(ev_pairs, TIDE_MOVE)
    moved = sum(1 for _d, x in xr if abs(x) >= TIDE_MOVE) / max(1, len(xr))
    ba = ban = moved / 2.0               # chance: right direction half the time
    bneu = 1.0 - moved

    def corr(pairs):
        if len(pairs) < 10:
            return 0.0
        xs_ = [p[0] for p in pairs]
        ys_ = [p[1] for p in pairs]
        mx, my = statistics.mean(xs_), statistics.mean(ys_)
        cov = sum((p[0] - mx) * (p[1] - my) for p in pairs) / len(pairs)
        sx = statistics.pstdev(xs_)
        sy = statistics.pstdev(ys_)
        return cov / (sx * sy) if sx and sy else 0.0

    common = [(nmap[d], x) for d, x in xr if d in nmap]
    corr_all = corr(common)
    corr_ev = corr(ev_pairs)

    out = {
        "nst_big_moves": len(big),
        "aligned": a, "anti": an, "neutral": neu,
        "base_aligned": ba, "base_anti": ban, "base_neutral": bneu,
        "tide_lift": a - ba,
        "corr_all_days": corr_all,
        "corr_event_days": corr_ev,
        "events": [(d, r, xmap.get(d)) for d, r in big],
    }
    if other is not None:
        br = [(other[i]["date"],
               (other[i]["c"] - other[i - 1]["c"]) / other[i - 1]["c"])
              for i in range(1, len(other))]
        bmap = dict(br)
        co = sum(1 for d, r in big
                 if d in bmap and abs(bmap[d]) >= TIDE_MOVE
                 and (bmap[d] > 0) == (r > 0))
        out["bhp_copilot_rate"] = co / max(1, len(big))
        common_b = [(nmap[d], x) for d, x in br if d in nmap]
        out["corr_nst_bhp"] = corr(common_b)
    return out


# ---------------------------------------------------------------------------
# EOFY seasonality (JBH): June-30 tax-loss selling vs July rebound
# ---------------------------------------------------------------------------
def eofy(rows):
    by_month = {}
    for r in rows:
        by_month.setdefault(r["date"][:7], []).append(r)
    pairs = []
    for ym in sorted(by_month):
        if not ym.endswith("-06"):
            continue
        y = int(ym[:4])
        jn = by_month[ym]
        jl = by_month.get("%d-07" % y)
        if not jl:
            continue
        # the EOFY window: last 5 June sessions vs first 5 July sessions
        tail = jn[-5:]
        head = jl[:5]
        w_tail = (tail[-1]["c"] - tail[0]["o"]) / tail[0]["o"]
        w_head = (head[-1]["c"] - head[0]["o"]) / head[0]["o"]
        m_june = (jn[-1]["c"] - jn[0]["o"]) / jn[0]["o"]
        m_july = (jl[-1]["c"] - jl[0]["o"]) / jl[0]["o"]
        pairs.append({"year": y, "june": m_june, "july": m_july,
                      "tail5": w_tail, "head5": w_head})
    n = len(pairs)

    def med(key):
        return statistics.median([p[key] for p in pairs]) if n else 0.0

    # context: the median month-over-month move of every calendar month
    month_moves = {}
    yms = sorted(by_month)
    for ym in yms:
        m = by_month[ym]
        if len(m) < 2:
            continue
        month_moves.setdefault(ym[5:7], []).append(
            (m[-1]["c"] - m[0]["o"]) / m[0]["o"])
    all_months = statistics.median([statistics.median(v)
                                    for v in month_moves.values()])
    dn = [p for p in pairs if p["june"] < 0]
    dn_up = [p for p in dn if p["july"] > 0]
    dn_tu = [p for p in dn if p["tail5"] < 0 and p["head5"] > 0]
    return {
        "years": n,
        "june_median": med("june"), "july_median": med("july"),
        "tail5_median": med("tail5"), "head5_median": med("head5"),
        "all_months_median": all_months,
        "june_down_years": len(dn),
        "june_down_july_up": len(dn_up),
        "tail_down_head_up": len(dn_tu),
        "pairs": pairs,
    }


# ---------------------------------------------------------------------------
# VAS benchmark - the index fund to beat (owner law 12-09: standing pair
# VAS:PMGOLD; the real close prices ARE the index, no adjustment theory)
# ---------------------------------------------------------------------------
VAS_CSV = os.path.join(DATA, "VAS.csv")                 # owner-supplied, never fetched
PMGOLD_CSV = os.path.join(ROOT, "data", "PMGOLD.csv")   # the bedford_seal tape, read-only here
BEDFORD_SEED = os.path.join(ROOT, "data", "bedford_rules.seed.json")
VAS_DIST_YIELD = (0.04, 0.05)   # stated band, NOT measured: the distribution
                                # yield the raw price line omits (~4-5%/yr)


def load_owner_feed(path):
    """The owner-supplied feed shape (VAS.csv, PMGOLD.csv): Date as a YYYYMMDD
    int, plain OHLCV - no AdjClose and no dividend ledger, i.e. the REAL PRICE
    line, distributions NOT reinvested.  Dates normalized to ISO so every
    date-keyed join in the gym matches the Yahoo lane."""
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f):
            d = (r.get("Date") or "").strip()
            if not d or not r.get("Close"):
                continue
            if "-" not in d:
                d = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
            rows.append({"date": d,
                         "o": float(r["Open"]), "h": float(r["High"]),
                         "l": float(r["Low"]), "c": float(r["Close"]),
                         "v": float(r["Volume"]) if r["Volume"] else 0.0,
                         "adj": None})
    return rows


def _iso_day(d):
    """bedford_seal Bar dates are raw 'YYYYMMDD' strings -> ISO for the joins."""
    return d if "-" in d else "%s-%s-%s" % (d[:4], d[4:6], d[6:])


def bh_return(rows, d0=None, d1=None):
    """Buy-and-hold on closes: buy the first close dated >= d0, exit the last
    close dated <= d1 (None = tape end).  Returns (ret, buy_date, sell_date),
    or (None, None, None) when the window holds fewer than 2 sessions."""
    sub = [r for r in rows
           if (d0 is None or r["date"] >= d0) and (d1 is None or r["date"] <= d1)]
    if len(sub) < 2:
        return None, None, None
    return sub[-1]["c"] / sub[0]["c"] - 1.0, sub[0]["date"], sub[-1]["date"]


def drawdown_episodes(rows):
    """Every peak-to-trough episode on closes: peak date, trough date, depth,
    recovery date (None = still underwater at tape end).  Worst first."""
    eps = []
    peak_c, peak_d = rows[0]["c"], rows[0]["date"]
    trough_c, trough_d = peak_c, peak_d
    for r in rows[1:]:
        if r["c"] >= peak_c:
            if trough_c < peak_c:
                eps.append({"peak": peak_d, "trough": trough_d,
                            "dd": trough_c / peak_c - 1.0,
                            "recovered": r["date"]})
            peak_c, peak_d = r["c"], r["date"]
            trough_c, trough_d = r["c"], r["date"]
        elif r["c"] < trough_c:
            trough_c, trough_d = r["c"], r["date"]
    if trough_c < peak_c:
        eps.append({"peak": peak_d, "trough": trough_d,
                    "dd": trough_c / peak_c - 1.0, "recovered": None})
    eps.sort(key=lambda e: e["dd"])
    return eps


def calendar_years(rows):
    """Calendar-year close-to-close returns.  A year counts as FULL iff it has
    sessions in both its January and its December; the head and tail partial
    years are reported but flagged."""
    by = {}
    for r in rows:
        by.setdefault(r["date"][:4], []).append(r)
    out = {}
    for y in sorted(by):
        s = by[y]
        out[y] = {"ret": s[-1]["c"] / s[0]["c"] - 1.0,
                  "full": s[0]["date"][5:7] == "01" and s[-1]["date"][5:7] == "12",
                  "sessions": len(s)}
    return out


def vas_profile(vas):
    """MEASURED profile of the index fund: span, buy-and-hold, CAGR, the
    drawdown episodes (with dates), the worst calendar year."""
    import datetime
    ret, d0, d1 = bh_return(vas)
    years = ((datetime.date.fromisoformat(d1) -
              datetime.date.fromisoformat(d0)).days) / 365.25
    cagr = (1.0 + ret) ** (1.0 / years) - 1.0
    eps = drawdown_episodes(vas)
    yearly = calendar_years(vas)
    full = {y: v for y, v in yearly.items() if v["full"]}
    worst = min(full, key=lambda y: full[y]["ret"])
    best = max(full, key=lambda y: full[y]["ret"])
    return {"span": [d0, d1], "sessions": len(vas),
            "first_close": vas[0]["c"], "last_close": vas[-1]["c"],
            "bh_ret": ret, "years": years, "cagr": cagr,
            "top_dds": eps[:5], "yearly": yearly, "n_full_years": len(full),
            "worst_year": (worst, full[worst]["ret"]),
            "best_year": (best, full[best]["ret"])}


def gold_specific(events, tide_move=TIDE_MOVE):
    """Tide events where the index line did NOT explain the move: neutral, or
    anti-aligned (or missing).  The gold-specific remainder."""
    return [e for e in events
            if e[2] is None or abs(e[2]) < tide_move or (e[2] > 0) != (e[1] > 0)]


def tide_remeasure(nst, vas, xjo):
    """The NST tide confound with the real index fund as the line.  Three runs
    of the same machinery: ^AXJO full history (the published lane number),
    ^AXJO clipped to the VAS common window (window control), and VAS itself -
    NST events clipped to the common window in the latter two so the
    comparison is same-events."""
    d0 = vas[0]["date"]

    def clip(rows):
        return [r for r in rows if r["date"] >= d0]

    runs = {"xjo_full": tide_test(nst, xjo),
            "xjo_window": tide_test(clip(nst), clip(xjo)),
            "vas_window": tide_test(clip(nst), vas)}
    for t in runs.values():
        t["gold_specific"] = len(gold_specific(t["events"], TIDE_MOVE))
    return runs


def market_link(a_rows, b_rows, big=BIG_MOVE, move=TIDE_MOVE):
    """Pairwise daily-return link over common dates: correlation, beta, R^2,
    co-move on days the fund moved, and alignment on a's big moves.  Used to
    answer 'how much of BHP's tide is just VAS'."""
    def rets(rows):
        return {rows[i]["date"]: (rows[i]["c"] - rows[i - 1]["c"]) / rows[i - 1]["c"]
                for i in range(1, len(rows)) if rows[i - 1]["c"] > 0}
    ar, br = rets(a_rows), rets(b_rows)
    pairs = [(ar[d], br[d]) for d in sorted(set(ar) & set(br))]
    n = len(pairs)
    if n < 10:
        return {"n": n, "corr": 0.0}
    ma = sum(a for a, _b in pairs) / n
    mb = sum(b for _a, b in pairs) / n
    cov = sum((a - ma) * (b - mb) for a, b in pairs) / n
    va = sum((a - ma) ** 2 for a, _b in pairs) / n
    vb = sum((b - mb) ** 2 for _a, b in pairs) / n
    corr = cov / (va ** 0.5 * vb ** 0.5) if va and vb else 0.0
    beta = cov / vb if vb else 0.0
    moved = [(a, b) for a, b in pairs if abs(b) >= move]
    same = sum(1 for a, b in moved if (a > 0) == (b > 0))
    bigs = [(a, b) for a, b in pairs if abs(a) >= big]
    aligned = sum(1 for a, b in bigs
                  if abs(b) >= move and (a > 0) == (b > 0))
    return {"n": n, "corr": corr, "beta": beta, "r2": corr * corr,
            "moved_days": len(moved),
            "same_sign_on_moved": same / max(1, len(moved)),
            "big_moves": len(bigs),
            "big_aligned": aligned / max(1, len(bigs))}


def bedford_rewalk():
    """Read-only re-walk of the Bedford rules on the PMGOLD tape to get each
    rule's TRUE active window (first entry -> last exit) and expectancy.
    Uses bedford_seal's own deterministic walk-forward machinery; the RNG
    gates (do-placebo, monte carlo) are NOT run and nothing is written."""
    try:
        import bedford_seal
    except Exception as e:            # noqa: BLE001
        return None, "bedford_seal not importable: %r" % (e,)
    bars = bedford_seal.load_tape()
    tp = bedford_seal.Tape(bars)
    organs = bedford_seal.extract_bar_organs(bars)
    by_rule, _n = bedford_seal.walk_forward(tp, organs)
    out = []
    for (organ, regime), fired in by_rule.items():
        if len(fired) < bedford_seal.N_FLOOR:
            continue                  # unmeasured rules are not verdict rows
        out.append({"organ": organ, "regime": regime, "n": len(fired),
                    "exp": sum(f["r"] for f in fired) / len(fired),
                    "sum_r": sum(f["r"] for f in fired),
                    "first": _iso_day(min(f["entry_date"] for f in fired)),
                    "last": _iso_day(max(f["exit_date"] for f in fired))})
    out.sort(key=lambda r: -r["n"])
    return out, None


def bedford_seed_rules(path=BEDFORD_SEED):
    """The recorded wall: per admitted patch, the MEASURED expectancy and the
    BOOTSTRAP monte-carlo median final return (1% risk/trade) - quoted from
    the seed bedford_seal wrote, not recomputed here."""
    out = []
    try:
        with open(path) as f:
            seed = json.load(f)
    except Exception:                 # noqa: BLE001
        return out
    for p in seed.get("patches", []):
        row = {"organ": p.get("object"), "action": p.get("action"),
               "regime": None, "n": None, "exp": None, "mc_final": None}
        for line in p.get("signposts", []):
            m = re.search(r"fires in ([a-z_]+) on the key level", line)
            if m:
                row["regime"] = m.group(1).upper()
            m = re.search(r"trades N=(\d+).*?expectancy ([+-]?\d+\.\d+) R", line)
            if m:
                row["n"], row["exp"] = int(m.group(1)), float(m.group(2))
            m = re.search(r"median final return ([+-]?\d+\.\d+) pct", line)
            if m:
                row["mc_final"] = float(m.group(1))
        out.append(row)
    return out


def vas_verdicts(loaded, vas):
    """THE BENCHMARK RULE: every system's worth is its return over its own
    window W vs VAS buy-and-hold over the SAME W.  A system that does not
    span the VAS window head gets that span stated as an honest absence -
    never silently folded into a return."""
    v0, v1 = vas[0]["date"], vas[-1]["date"]
    out = []
    for sym in TICKERS + ["PMGOLD"]:
        if sym == "PMGOLD":
            try:
                srows = load_owner_feed(PMGOLD_CSV)
            except Exception as e:    # noqa: BLE001
                print("    %-8s tape unreadable (%r) - honest zero" % (sym, e))
                continue
        elif sym in loaded:
            srows = loaded[sym][0]
        else:
            print("    %-8s MISSING - honest zero" % sym)
            continue
        w0, w1 = max(v0, srows[0]["date"]), min(v1, srows[-1]["date"])
        sret, sd0, sd1 = bh_return(srows, w0, w1)
        vret, _vd0, _vd1 = bh_return(vas, w0, w1)
        if sret is None or vret is None:
            continue
        out.append({"system": sym, "w0": w0, "w1": w1, "ret": sret,
                    "vas": vret, "gap": sret - vret})
        print("    %-8s W %s -> %s   sys %+8.1f%%  VAS %+7.1f%%  margin %+8.1fpp  %s"
              % (sym, sd0, sd1, 100 * sret, 100 * vret, 100 * (sret - vret),
                 "BEAT" if sret > vret else "LOST"))
        if w0 > v0:
            print("           honest absence: starts %s - %s -> %s of the VAS "
                  "window is unspanned and scored as exactly that"
                  % (srows[0]["date"], v0, w0))
    return out


def vas_benchmark_section(loaded):
    """Section 6 - VAS: the index fund to beat.  6a profile, 6b the benchmark
    rule, 6c the Bedford-PMGOLD rules vs the fund, 6d the tide re-measured."""
    vas = load_owner_feed(VAS_CSV)
    print("=" * 100)
    print("6. VAS BENCHMARK  (the index fund to beat; owner law 12-09 - "
          "STANDING PAIR VAS:PMGOLD, real close prices)")
    print("=" * 100)

    # ---- 6a. the measured profile ----
    prof = vas_profile(vas)
    print("6a. PROFILE  %s -> %s, %d sessions (raw feed: Date int, OHLCV, no "
          "AdjClose - distributions NOT reinvested)"
          % (prof["span"][0], prof["span"][1], prof["sessions"]))
    print("    buy-and-hold %.2f -> %.2f = %+6.1f%% over %.2f years = "
          "CAGR %+.2f%%/yr" % (prof["first_close"], prof["last_close"],
                               100 * prof["bh_ret"], prof["years"],
                               100 * prof["cagr"]))
    for e in prof["top_dds"]:
        rec = ("recovered %s" % e["recovered"]) if e["recovered"] else "NOT recovered by tape end"
        print("    drawdown %+6.1f%%  peak %s -> trough %s  (%s)"
              % (100 * e["dd"], e["peak"], e["trough"], rec))
    wy, by = prof["worst_year"], prof["best_year"]
    print("    worst calendar year %s %+6.2f%%   best %s %+6.2f%%   "
          "(full calendar years only, %d scored)"
          % (wy[0], 100 * wy[1], by[0], 100 * by[1], prof["n_full_years"]))
    print("    yearly: " + "  ".join("%s %+5.1f%%" % (y, 100 * prof["yearly"][y]["ret"])
                                     for y in sorted(prof["yearly"])))
    dlo, dhi = VAS_DIST_YIELD
    print("    DISTRIBUTIONS: this is the raw price line - true VAS investor "
          "return is UNDERSTATED by the distribution yield (~%.0f-%.0f%%/yr, "
          "stated not measured) -> total-return CAGR ~%.1f-%.1f%%/yr"
          % (100 * dlo, 100 * dhi, 100 * prof["cagr"] + 100 * dlo,
             100 * prof["cagr"] + 100 * dhi))

    # ---- 6b. the benchmark rule over the gym ----
    print("-" * 100)
    print("6b. THE BENCHMARK RULE  (every system vs VAS buy-and-hold over the "
          "SAME window W)")
    print("-" * 100)
    verdicts = vas_verdicts(loaded, vas)

    # ---- 6c. the standing pair: PMGOLD strategies vs the fund ----
    print("-" * 100)
    print("6c. STANDING PAIR VAS:PMGOLD  (gold instrument vs the index fund; "
          "the allocation question)")
    print("-" * 100)
    pm = load_owner_feed(PMGOLD_CSV)
    gret, gd0, gd1 = bh_return(pm)
    vret_tape, vd0, vd1 = bh_return(vas, gd0, gd1)
    import datetime
    pyears = ((datetime.date.fromisoformat(gd1) -
               datetime.date.fromisoformat(gd0)).days) / 365.25
    gcagr = (1.0 + gret) ** (1.0 / pyears) - 1.0
    vcagr = (1.0 + vret_tape) ** (1.0 / pyears) - 1.0
    print("    PMGOLD b&h %.2f -> %.2f = %+7.1f%% (CAGR %+.2f%%/yr)"
          % (pm[0]["c"], pm[-1]["c"], 100 * gret, 100 * gcagr))
    print("    VAS    b&h over the SAME %s -> %s = %+7.1f%% (CAGR %+.2f%%/yr)"
          % (gd0, gd1, 100 * vret_tape, 100 * vcagr))
    print("    price verdict: %s by %+.1fpp of return (%+.2fpp/yr of CAGR)"
          % ("GOLD BEAT THE FUND" if gret > vret_tape else "FUND BEAT GOLD",
             100 * (gret - vret_tape), 100 * (gcagr - vcagr)))
    print("    distributions: VAS total-return CAGR ~%.1f-%.1f%%/yr (yield "
          "~%.0f-%.0f%%) vs PMGOLD %+.2f%%/yr (no yield) -> %s"
          % (100 * vcagr + 100 * dlo, 100 * vcagr + 100 * dhi,
             100 * dlo, 100 * dhi, 100 * gcagr,
             "near a tie - the allocation question is OPEN once distributions "
             "are counted" if gcagr <= vcagr + dhi else
             "gold still ahead even on total-return terms"))
    rules, err = bedford_rewalk()
    seed = bedford_seed_rules()
    print("    bedford rules (re-walk %s; MC quoted from the recorded wall seed)"
          % ("MEASURED" if rules is not None else err))
    for s in seed:
        match = next((r for r in (rules or [])
                      if r["organ"].lower() == (s["organ"] or "").lower()
                      and r["regime"] == s["regime"]), None)
        if match is None:
            continue
        ok = match["n"] == s["n"] and abs(match["exp"] - s["exp"]) < 5e-3
        vret_w, w_a, w_b = bh_return(vas, match["first"], match["last"])
        print("    %-13s %-20s N=%-3d exp %+5.2f R (re-walk %s seed %+.2f, %s)"
              % (match["organ"], match["regime"], match["n"], match["exp"],
                 "matches" if ok else "DIFFERS from", s["exp"] or 0.0,
                 "seed MEASURED" if ok else "seed MISMATCH - investigate"))
        if s["mc_final"] is not None and vret_tape is not None:
            gap = s["mc_final"] - 100 * vret_tape
            print("        MC median final %+6.1f%% (BOOTSTRAP, 1%% risk/trade, "
                  "tape %s -> %s) vs VAS b&h %+6.1f%% same window -> %s by "
                  "%.1fpp" % (s["mc_final"], vd0, vd1, 100 * vret_tape,
                              "BEAT" if gap > 0 else "LOST", abs(gap)))
        if vret_w is not None:
            print("        active window %s -> %s: VAS b&h %+6.1f%% over the "
                  "rule's own W" % (match["first"], match["last"], 100 * vret_w))

    # ---- 6d. the tide re-measured ----
    print("-" * 100)
    print("6d. THE TIDE RE-MEASURED  (NST big moves vs the index line; VAS "
          "replaces the earlier proxy)")
    print("-" * 100)
    nst = loaded.get("NST.AX", (None,))[0]
    xjo = loaded.get("^AXJO", (None,))[0]
    bhp = loaded.get("BHP.AX", (None,))[0]
    tide, link = {}, {}
    if nst and xjo:
        tide = tide_remeasure(nst, vas, xjo)
        print("    common window %s -> %s (NST clipped to the fund's span)"
              % (vas[0]["date"], vas[-1]["date"]))
        for k, lab in (("xjo_full", "^AXJO full history (published lane)"),
                       ("xjo_window", "^AXJO same-window   (control)"),
                       ("vas_window", "VAS same-window      (THE line)")):
            t = tide[k]
            ev = t["events"]
            print("    %-34s big=%-4d aligned %5.1f%% anti %5.1f%% neutral "
                  "%5.1f%% lift %+5.1fpp gold-specific %d/%d=%.0f%% "
                  "corr %.3f/%.3f"
                  % (lab, t["nst_big_moves"], 100 * t["aligned"], 100 * t["anti"],
                     100 * t["neutral"], 100 * t["tide_lift"],
                     t["gold_specific"], len(ev),
                     100 * t["gold_specific"] / max(1, len(ev)),
                     t["corr_all_days"], t["corr_event_days"]))
    if bhp:
        link = market_link(bhp, vas)
        print("    BHP vs VAS: corr %.3f  beta %.2f  R^2 %.3f  "
              "same-sign on |VAS|>=0.5%% days %.1f%% (n=%d)  "
              "BHP big moves VAS-aligned %.1f%% (n=%d)"
              % (link["corr"], link["beta"], link["r2"],
                 100 * link["same_sign_on_moved"], link["moved_days"],
                 100 * link["big_aligned"], link["big_moves"]))

    return {"profile": prof, "verdicts": verdicts,
            "pair": {"pmgold_ret": gret, "pmgold_cagr": gcagr, "vas_ret": vret_tape,
                     "vas_cagr": vcagr, "years": pyears, "window": [gd0, gd1]},
            "bedford": {"rules": rules, "seed": seed, "error": err},
            "tide": {k: {kk: vv for kk, vv in t.items() if kk != "events"}
                     for k, t in tide.items()},
            "link": link}


# ---------------------------------------------------------------------------
# the run
# ---------------------------------------------------------------------------
def cmd_run():
    loaded = {}
    for sym in TICKERS:
        try:
            loaded[sym] = load(sym)
        except Exception as e:            # noqa: BLE001
            print("LOAD %s FAILED: %s" % (sym, e))

    print("=" * 100)
    print("1. DATA STATUS  (source: public chart endpoint; adjust status "
          "MEASURED on dividend steps)")
    print("=" * 100)
    data_status = {}
    for sym, _sector, _c in UNIVERSE:
        if sym not in loaded:
            print("%-8s MISSING" % sym)
            continue
        rows, divs = loaded[sym]
        st = adjust_status(rows, divs)
        zvol = sum(1 for r in rows if r["v"] == 0)
        data_status[sym] = {"span": [rows[0]["date"], rows[-1]["date"]],
                            "rows": len(rows), "divs": len(divs),
                            "zero_volume_rows": zvol, **st}
        print("%-8s rows=%-6d span=%s..%s divs=%-4d raw=%-24s "
              "step@window=%.0f%% adj_also_steps=%.0f%% "
              "median_raw_step=%.2f%% zero_vol_rows=%d"
              % (sym, len(rows), rows[0]["date"], rows[-1]["date"],
                 len(divs), st["status"], 100 * st["frac"],
                 100 * st.get("adj_also_stepped_frac", 0.0),
                 100 * st["median_step"], zvol))

    print("=" * 100)
    print("2. BEDFORD BAR ORGANS  (DECISION 0.80 B/R | INDECISION 0.15 | "
          "REJECTION 2.0 | engulfing | piercing | dark cloud)")
    print("=" * 100)
    organs_by_sym = {}
    for sym in TICKERS:
        if sym not in loaded:
            continue
        rows, divs = loaded[sym]
        organs, _labels = bar_organs(rows)
        organs_by_sym[sym] = organs
        n = len(rows)
        modern = [r for r in rows if r["date"] >= "2006-01-01"]
        mo, _ = bar_organs(modern)
        nm = len(modern)
        ndark, dark_dates = exdiv_collisions(rows, divs, _labels)
        organs["DARK_CLOUD_ON_EXDIV"] = len(dark_dates)
        print("%-8s DEC %4d (%.1f%%, B=%4d R=%4d)  INDEC %4d (%.1f%%)  "
              "REJ %4d (%.1f%%)  ENG %4d  PIER %3d  DARK %3d"
              % (sym, organs["DECISION"], 100 * organs["DECISION"] / n,
                 organs["DECISION_B"], organs["DECISION_R"],
                 organs["INDECISION"], 100 * organs["INDECISION"] / n,
                 organs["REJECTION"], 100 * organs["REJECTION"] / n,
                 organs["ENGULFING"], organs["PIERCING"],
                 organs["DARK_CLOUD"]))
        print("%-8s   modern-era 2006+ (n=%d): DEC %.1f%%  INDEC %.1f%%  "
              "REJ %.1f%%  ENG %.2f%%/bar  DARK %.2f%%/bar"
              % ("", nm, 100 * mo["DECISION"] / nm, 100 * mo["INDECISION"] / nm,
                 100 * mo["REJECTION"] / nm, 100 * mo["ENGULFING"] / nm,
                 100 * mo["DARK_CLOUD"] / nm))
        print("%-8s   hygiene: dark-cloud bars landing on an ex-div window "
              "= %d/%d (false reversals the ledger catches)"
              % ("", len(dark_dates), ndark))

    print("=" * 100)
    print("3. CALENDAR CLOCKS  (blind: signature = drop>=2.5% + gap-down>=1% "
          "+ gap-dominated + no reversal in 3 sessions)")
    print("=" * 100)
    clocks = {}
    for sym in TICKERS:
        if sym not in loaded or sym == "^AXJO":
            continue
        rows, divs = loaded[sym]
        c = clock_report(sym, rows, divs)
        clocks[sym] = c
        dc, rc = c["div_clock"], c["res_clock"]
        print("%-8s sig=%-3d (div-aligned=%-3d residual=%-3d) X~%.1f%% | "
              "DIV CLOCK %s ~%.1fmo surv=%.2f reg=%s ledgerM13=%.2f | "
              "RESIDUAL %s"
              % (sym, c["sig_events"], c["div_aligned"], c["residual"],
                 c["div_x_pct"],
                 month_name(dc["months"]), (dc["interval_days"] or 0) / 30.44,
                 dc["survival"], dc["regular"], c["ledger_m13"],
                 (month_name(rc["months"]) + " surv=%.2f" % rc["survival"])
                 if rc["months"] else "none"))
        hist = {}
        for d, _a in divs:
            hist[int(d[5:7])] = hist.get(int(d[5:7]), 0) + 1
        print("        ledger months: %s" % ("  ".join(
            "%s x%d" % (MONTHS[m - 1], n) for m, n in sorted(
                hist.items(), key=lambda kv: -kv[1]))))
        off = c["off_clock_events"]
        if off:
            print("        off-clock div events (specials): %s"
                  % "; ".join("%s ret%+.1f%% amt$%.2f"
                              % (e["date"], 100 * e["ret"], e["amount"])
                              for e in off[:8]))
        print("        verdict: %s" % clock_verdict(c))

    print("-" * 100)
    if "CBA.AX" in clocks and "WBC.AX" in clocks:
        cm = set(clocks["CBA.AX"]["div_clock"]["months"])
        wm = set(clocks["WBC.AX"]["div_clock"]["months"])
        inter = cm & wm
        sep = ("SEPARATED" if cm and wm and not inter else
               "OVERLAP " + month_name(sorted(inter)) if inter else
               "incomplete clocks")
        print("CBA/WBC OFFSET VERDICT: %s   CBA=[%s]  WBC=[%s]"
              % (sep, month_name(sorted(cm)), month_name(sorted(wm))))

    print("-" * 100)
    if "CSL.AX" in clocks:
        c = clocks["CSL.AX"]
        print("CSL NULL BASELINE: div-aligned=%d residual=%d -> %s"
              % (c["div_aligned"], c["residual"],
                 "residual null CLEAN" if c["res_clock"]["months"] == []
                 else "residual has months " + month_name(
                     c["res_clock"]["months"])))

    print("=" * 100)
    print("4. TIDE TEST  (do-operator confound: NST big moves vs ^AXJO)")
    print("=" * 100)
    tide = None
    if "NST.AX" in loaded and "^AXJO" in loaded:
        tide = tide_test(loaded["NST.AX"][0], loaded["^AXJO"][0],
                         other=loaded["BHP.AX"][0] if "BHP.AX" in loaded
                         else None)
        print("NST big moves=%d  | event triad: aligned=%.1f%% "
              "anti=%.1f%% neutral=%.1f%%" % (tide["nst_big_moves"],
                                              100 * tide["aligned"],
                                              100 * tide["anti"],
                                              100 * tide["neutral"]))
        print("ALL-days triad:      aligned=%.1f%% anti=%.1f%% "
              "neutral=%.1f%%  -> tide lift=%+.1fpp"
              % (100 * tide["base_aligned"], 100 * tide["base_anti"],
                 100 * tide["base_neutral"], 100 * tide["tide_lift"]))
        print("corr(NST,XJO) all-days=%.3f   event-days=%.3f   "
              "corr(NST,BHP)=%.3f   NST-BHP co-move=%.1f%%"
              % (tide["corr_all_days"], tide["corr_event_days"],
                 tide.get("corr_nst_bhp", 0.0),
                 100 * tide.get("bhp_copilot_rate", 0.0)))
        gold_specific = [e for e in tide["events"]
                         if e[2] is None or abs(e[2]) < TIDE_MOVE
                         or (e[2] > 0) != (e[1] > 0)]
        print("gold-specific events=%d/%d" % (len(gold_specific),
                                              tide["nst_big_moves"]))

    print("=" * 100)
    print("5. EOFY SEASONALITY  (JBH: June-30 tax-loss selling, July rebound)")
    print("=" * 100)
    eoy = None
    if "JBH.AX" in loaded:
        eoy = eofy(loaded["JBH.AX"][0])
        print("years=%d  June median=%+.2f%%  July median=%+.2f%%  "
              "(typical month=%+.2f%%; EOFY window: last5-June median="
              "%+.2f%%  first5-July median=%+.2f%%)"
              % (eoy["years"], 100 * eoy["june_median"],
                 100 * eoy["july_median"], 100 * eoy["all_months_median"],
                 100 * eoy["tail5_median"], 100 * eoy["head5_median"]))
        print("June-down years=%d/%d   June-down->July-up=%d   "
              "tail-down->head-up=%d"
              % (eoy["june_down_years"], eoy["years"],
                 eoy["june_down_july_up"], eoy["tail_down_head_up"]))
        for p in eoy["pairs"]:
            print("   %d  June %+6.2f%%  July %+6.2f%%   | tail5 %+6.2f%%  "
                  "head5 %+6.2f%%" % (p["year"], 100 * p["june"],
                                      100 * p["july"], 100 * p["tail5"],
                                      100 * p["head5"]))

    vas_out = None
    try:
        vas_out = vas_benchmark_section(loaded)
    except Exception as e:            # noqa: BLE001
        print("VAS BENCHMARK FAILED: %r" % (e,))

    with open(os.path.join(DATA, "seal_gym_report.json"), "w") as f:
        slim_clocks = {}
        for k, v in clocks.items():
            slim_clocks[k] = {kk: vv for kk, vv in v.items()
                              if kk not in ("sig_dates", "res_dates")}
        json.dump({"data": data_status, "organs": organs_by_sym,
                   "clocks": slim_clocks,
                   "tide": {k: v for k, v in (tide or {}).items()
                            if k != "events"},
                   "tide_events": (tide or {}).get("events", []),
                   "eofy": {k: v for k, v in (eoy or {}).items()
                            if k != "pairs"},
                   "eofy_pairs": (eoy or {}).get("pairs", []),
                   "vas": vas_out},
                  f, indent=1, default=str)
    return loaded, organs_by_sym, clocks, tide, eoy, vas_out


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg in ("fetch", "all"):
        cmd_fetch()
    if arg in ("run", "all"):
        cmd_run()
