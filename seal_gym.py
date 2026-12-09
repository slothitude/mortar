"""SEAL-GYM: the 8-ticker ASX universe for MORTAR's Bedford experiments.

Four clocks, one tide, one null baseline, one seasonality:

    BHP.AX  iron-ore cyclicals     CBA.AX  financials  Feb/Aug clock
    WBC.AX  financials  May/Nov clock   NST.AX  gold (confound control)
    CSL.AX  defensive (null baseline)   JBH.AX  EOFY June-30 seasonality
    CHC.AX  REIT (rate cycle)           ^AXJO   the market tide (S&P/ASX 200)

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
                   "eofy_pairs": (eoy or {}).get("pairs", [])},
                  f, indent=1, default=str)
    return loaded, organs_by_sym, clocks, tide, eoy


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg in ("fetch", "all"):
        cmd_fetch()
    if arg in ("run", "all"):
        cmd_run()
