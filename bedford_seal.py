"""BEDFORD-SEAL lane - the Bedford price-action filter put on trial against
real tape (PMGOLD daily, 2011-01-05 -> 2026-12-09), run the honest way:

  ORGANS    extract_bar_organs: DECISION / INDECISION / REJECTION_LOW/HIGH /
            ENGULF_BULL/BEAR / PIERCING / DARK_CLOUD - the exact gates,
            ported literally (B=body, U/W=upper/lower wick, R=range).
  FILTER    evaluate_bedford_gate - the 3-step Bedford filter:
            G1 lead-up regime (EMA20/EMA50, 15-bar range/ATR <= 2.5),
            G2 key level (+/-0.5*ATR14 of swing high/low or EMA20) with the
               relative-volume law (V/20-bar avg >= 1.5 for breakouts only),
            G3 next-bar confirmation (C_{t+1} > max(O_t,C_t), bear symmetric).
            ANY gate fails -> honest silence (None). No pattern, no trade.
  TRADES    walk-forward, chronological: confirmed setup at bar t enters at
            C_{t+1}, exits at the pattern stop (min wick - delta*ATR14, or
            beneath the broken resistance, symmetric shorts) or after a
            fixed 10-bar horizon - BOTH ledgers reported. Risk-normalized:
            R-multiples only, no position sizing. Decisions use bars <= t+1
            only; no lookahead anywhere.
  DO-GATE   the do-operator confound check: for each rule (organ x regime),
            Delta-do = Expectancy(fires in-regime) - Expectancy(PLACEBO:
            same count of random same-volatility bars in-regime, 200
            shuffles, same trade machinery). Reject the rule if Delta-do <= 0
            or N < 30.
  MONTE CARLO   bootstrap 10,000 equity curves from R-multiples (per rule and
            pooled over admitted rules): median final return, median max
            drawdown, probability of a 20% drawdown (1% risk per trade).
  WALL      rules passing do-gate + MC write signposts into
            data/bedford_rules.seed.json (provenance "autodidact_bedford"),
            then the seed is proven against mortar.py's real wall machinery:
            build_agent_wall -> MortarAgent -> decide -> stitch -> bm25_search.
  HONESTY   every number labeled MEASURED / BOOTSTRAP / SIMULATED; failures
            reported as failures. If the rules do not beat placebo, that IS
            the headline.

Pure python stdlib. Fixed RNG seed (20261209) so every BOOTSTRAP/SIMULATED
number is reproducible. mortar.py is imported READ-ONLY.

Run:  python bedford_seal.py
"""
import csv
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mortar  # read-only engine use: build_agent_wall, MortarAgent, stitch, bm25_search

DATA_CSV = os.path.join(HERE, "data", "PMGOLD.csv")
SEED_PATH = os.path.join(HERE, "data", "bedford_rules.seed.json")
DOMAIN = "bedford"
PROVENANCE = {"source": "autodidact_bedford", "confidence": "mined"}

# --- constants (stated, not magic) -----------------------------------------
ATR_N = 14            # Bedford gate 2: +/-0.5 * ATR14
REGIME_RANGE_N = 15   # gate 1: 15-bar range
CONSOL_MAX_RANGE_ATR = 2.5   # gate 1: consolidation iff range/ATR <= 2.5
KEY_LEVEL_ATR = 0.5   # gate 2: within 0.5 * ATR14 of the level
VOL_LOOKBACK = 20     # gate 2: relative volume vs 20-bar average
VOL_BREAKOUT = 1.5    # gate 2: V / avg >= 1.5 for breakouts
SWING_LOOKBACK = 20   # gate 2: swing high/low = rolling 20-bar extreme
STOP_DELTA = 0.10     # delta buffer: stop = min wick - 0.10 * ATR14
HORIZON = 10          # fixed 10-bar horizon
EMA_FAST, EMA_SLOW = 20, 50
REGIME_SLOPE = 5      # EMA20 rising/falling vs 5 bars ago
MIN_T = 60            # indicator warm-up floor (EMA50 + ATR + windows)
N_FLOOR = 30          # do-gate: reject any rule with N < 30
N_SHUFFLES = 200      # do-gate placebo shuffles
N_BOOTSTRAP = 10000   # monte carlo curves
RISK_PCT = 0.01       # MC: 1% of equity risked per trade
RNG_SEED = 20261209
EPS = 1e-12

BULL_ORGANS = ("DECISION_BULL", "REJECTION_LOW", "ENGULF_BULL", "PIERCING")
BEAR_ORGANS = ("DECISION_BEAR", "REJECTION_HIGH", "ENGULF_BEAR", "DARK_CLOUD")
REGIMES = ("UPTREND", "PULLBACK_IN_UPTREND", "CONSOLIDATION",
           "DOWNTREND", "RALLY_IN_DOWNTREND")


# ---------------------------------------------------------------------------
# tape
# ---------------------------------------------------------------------------
class Bar:
    __slots__ = ("date", "o", "h", "l", "c", "v")

    def __init__(self, date, o, h, l, c, v):
        self.date, self.o, self.h, self.l, self.c, self.v = date, o, h, l, c, v


def load_tape(path=DATA_CSV):
    bars = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            bars.append(Bar(row["Date"], float(row["Open"]), float(row["High"]),
                            float(row["Low"]), float(row["Close"]),
                            float(row["Volume"])))
    return bars


# ---------------------------------------------------------------------------
# indicators - computed from bars <= t only (walk-forward safe)
# ---------------------------------------------------------------------------
def ema_series(values, n):
    out = [None] * len(values)
    if len(values) < n:
        return out
    seed = sum(values[:n]) / n
    out[n - 1] = seed
    k = 2.0 / (n + 1)
    prev = seed
    for i in range(n, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def atr_series(bars, n=ATR_N):
    """Wilder ATR. atr[i] uses bars <= i."""
    out = [None] * len(bars)
    if len(bars) < n + 1:
        return out
    trs = []
    for i in range(1, len(bars)):
        b, pb = bars[i], bars[i - 1]
        trs.append(max(b.h - b.l, abs(b.h - pb.c), abs(b.l - pb.c)))
    out[n] = sum(trs[:n]) / n
    for i in range(n + 1, len(bars)):
        out[i] = (out[i - 1] * (n - 1) + trs[i - 1]) / n
    return out


class Tape:
    """Precomputed per-bar context. Every field at index t is a function of
    bars <= t only - the no-lookahead law holds by construction."""

    def __init__(self, bars):
        self.bars = bars
        self.ema20 = ema_series([b.c for b in bars], EMA_FAST)
        self.ema50 = ema_series([b.c for b in bars], EMA_SLOW)
        self.atr = atr_series(bars, ATR_N)
        self.swing_high = [None] * len(bars)   # rolling SWING_LOOKBACK high, excl. t
        self.swing_low = [None] * len(bars)
        self.vol_avg = [None] * len(bars)      # VOL_LOOKBACK avg volume, excl. t
        for t in range(len(bars)):
            lo = max(0, t - SWING_LOOKBACK)
            if t - lo >= SWING_LOOKBACK // 2:
                self.swing_high[t] = max(b.h for b in bars[lo:t])
                self.swing_low[t] = min(b.l for b in bars[lo:t])
            vlo = max(0, t - VOL_LOOKBACK)
            if t - vlo >= VOL_LOOKBACK // 2:
                self.vol_avg[t] = sum(b.v for b in bars[vlo:t]) / (t - vlo)

    def regime(self, t):
        """Gate 1 - lead-up regime from bars <= t. The three named Bedford
        regimes plus the exact symmetric bear mirror (the filter is stated
        'symmetric shorts' throughout, so the bear side needs its mirror)."""
        if t < MIN_T:
            return None
        a = self.atr[t]
        if not a:
            return None
        lo = t - REGIME_RANGE_N + 1
        rng = max(b.h for b in self.bars[lo:t + 1]) - min(b.l for b in self.bars[lo:t + 1])
        if rng / a <= CONSOL_MAX_RANGE_ATR:
            return "CONSOLIDATION"
        e20, e50 = self.ema20[t], self.ema50[t]
        e20p = self.ema20[t - REGIME_SLOPE]
        if e20 is None or e50 is None or e20p is None:
            return None
        if e20 > e50:
            return "UPTREND" if e20 > e20p else "PULLBACK_IN_UPTREND"
        if e20 < e50:
            return "DOWNTREND" if e20 < e20p else "RALLY_IN_DOWNTREND"
        return None


# ---------------------------------------------------------------------------
# 1. BAR ORGANS - the exact gates, ported literally
# ---------------------------------------------------------------------------
def extract_bar_organs(bars):
    """organs[t] = sorted tuple of organ labels firing at bar t.

    B = |C-O| body, U = upper wick, W = lower wick, R = H-L range.
      DECISION_BULL/BEAR : B/R >= 0.80 and U/R <= 0.10 and W/R <= 0.10
      INDECISION         : B/R <= 0.15
      REJECTION_LOW      : W/(B+eps) >= 2.0 and U/R <= 0.15 and B/R <= 0.35
      REJECTION_HIGH     : U/(B+eps) >= 2.0 and W/R <= 0.15 and B/R <= 0.35
      ENGULF_BULL/BEAR   : dir flip and B_t > B_{t-1} and body containment
      PIERCING/DARK_CLOUD: dir flip and >= 50% mid penetration of prior body
    """
    organs = [()] * len(bars)
    for t in range(1, len(bars)):
        b, p = bars[t], bars[t - 1]
        body = abs(b.c - b.o)
        upper = b.h - max(b.o, b.c)
        lower = min(b.o, b.c) - b.l
        rng = b.h - b.l
        if rng <= EPS:
            continue
        r = rng
        found = []
        if body / r >= 0.80 and upper / r <= 0.10 and lower / r <= 0.10:
            found.append("DECISION_BULL" if b.c > b.o else "DECISION_BEAR")
        if body / r <= 0.15:
            found.append("INDECISION")
        if lower / (body + EPS) >= 2.0 and upper / r <= 0.15 and body / r <= 0.35:
            found.append("REJECTION_LOW")
        if upper / (body + EPS) >= 2.0 and lower / r <= 0.15 and body / r <= 0.35:
            found.append("REJECTION_HIGH")
        p_body = abs(p.c - p.o)
        p_bull, b_bull = p.c > p.o, b.c > b.o
        p_bear, b_bear = p.c < p.o, b.c < b.o
        if p_bear and b_bull and body > p_body:
            if (min(b.o, b.c) <= min(p.o, p.c)) and (max(b.o, b.c) >= max(p.o, p.c)):
                found.append("ENGULF_BULL")
        if p_bull and b_bear and body > p_body:
            if (min(b.o, b.c) <= min(p.o, p.c)) and (max(b.o, b.c) >= max(p.o, p.c)):
                found.append("ENGULF_BEAR")
        if p_bear and b_bull:
            p_rng = p.o - p.c
            if p_rng > EPS and (b.c - p.c) / p_rng >= 0.50:
                found.append("PIERCING")
        if p_bull and b_bear:
            p_rng = p.c - p.o
            if p_rng > EPS and (p.c - b.c) / p_rng >= 0.50:
                found.append("DARK_CLOUD")
        organs[t] = tuple(sorted(found))
    return organs


# ---------------------------------------------------------------------------
# 2. THE 3-STEP FILTER
# ---------------------------------------------------------------------------
def gate2_key_level(tp, t, bullish):
    """Gate 2 - key level (+/-0.5*ATR14 of swing high/low or EMA20) with the
    relative-volume law applied to breakouts only. Returns (ok, kind,
    broken_level) where broken_level is the level pierced for breakout
    entries (the stop goes beneath it), else None."""
    b = tp.bars[t]
    a = tp.atr[t]
    if not a:
        return False, None, None
    near_sh = tp.swing_high[t] is not None and b.h >= tp.swing_high[t] - KEY_LEVEL_ATR * a
    near_sl = tp.swing_low[t] is not None and b.l <= tp.swing_low[t] + KEY_LEVEL_ATR * a
    near_e20 = tp.ema20[t] is not None and abs(b.c - tp.ema20[t]) <= KEY_LEVEL_ATR * a
    rel_vol = (b.v / tp.vol_avg[t]) if tp.vol_avg[t] else 0.0
    if bullish:
        if near_sh and rel_vol < VOL_BREAKOUT:
            return False, None, None          # breakout without the volume - silence
        if near_sh:
            return True, "breakout_resistance", tp.swing_high[t]
        if near_sl:
            return True, "support_test", None
        if near_e20:
            return True, "ema20_test", None
        return False, None, None
    if near_sl and rel_vol < VOL_BREAKOUT:
        return False, None, None              # breakdown without the volume - silence
    if near_sl:
        return True, "breakdown_support", tp.swing_low[t]
    if near_sh:
        return True, "resistance_test", None
    if near_e20:
        return True, "ema20_test", None
    return False, None, None


def gate3_confirmation(bars, t, bullish):
    """Gate 3 - next bar confirms: C_{t+1} > max(O_t, C_t) bullish, symmetric
    bearish. Needs t+1 to exist. Uses bars <= t+1 only."""
    if t + 1 >= len(bars):
        return False
    nxt = bars[t + 1]
    return nxt.c > max(bars[t].o, bars[t].c) if bullish else nxt.c < min(bars[t].o, bars[t].c)


def evaluate_bedford_gate(tp, organs, t, organ):
    """The 3-step filter for one directional organ at bar t. Any gate fails
    -> honest silence (None)."""
    if organ not in organs[t]:
        return None
    bullish = organ in BULL_ORGANS
    regime = tp.regime(t)
    if regime is None:
        return None                                   # gate 1 fails
    ok, kind, broken = gate2_key_level(tp, t, bullish)
    if not ok:
        return None                                   # gate 2 fails
    if not gate3_confirmation(tp.bars, t, bullish):
        return None                                   # gate 3 fails
    b = tp.bars[t]
    a = tp.atr[t]
    entry = tp.bars[t + 1].c                          # enter at C_{t+1}
    if bullish:
        raw = min(b.l, broken) if broken else b.l    # min wick / beneath broken resistance
        stop = raw - STOP_DELTA * a
        risk = entry - stop
    else:
        raw = max(b.h, broken) if broken else b.h    # symmetric shorts
        stop = raw + STOP_DELTA * a
        risk = stop - entry
    if risk <= EPS:
        return None                                  # unsizable - honest silence
    return {"t": t, "organ": organ, "regime": regime, "kind": kind,
            "entry": entry, "stop": stop, "risk": risk, "bullish": bullish,
            "date": b.date, "entry_date": tp.bars[t + 1].date}


# ---------------------------------------------------------------------------
# 3. TRADES - pattern stop or fixed 10-bar horizon, both ledgers
# ---------------------------------------------------------------------------
def simulate_trade(tp, setup, primary_only=False):
    """Enter at setup entry (C_{t+1}), walk forward bar by bar. Stop fills at
    the stop, or at the open when a gap trades through it (the honest fill).
    Primary ledger: stop-or-horizon. Horizon ledger: ignore the stop, exit at
    the close 10 bars after entry. Returns dict with both R-multiples."""
    bars = tp.bars
    entry_idx = setup["t"] + 1
    sign = 1.0 if setup["bullish"] else -1.0
    risk = setup["risk"]
    stop = setup["stop"]
    r_primary, exit_i, why = None, None, None
    last_i = min(entry_idx + HORIZON, len(bars) - 1)
    for i in range(entry_idx + 1, last_i + 1):
        b = bars[i]
        hit = (b.l <= stop) if setup["bullish"] else (b.h >= stop)
        if hit:
            fill = min(stop, b.o) if setup["bullish"] else max(stop, b.o)
            r_primary = sign * (fill - setup["entry"]) / risk
            exit_i, why = i, ("stop_gap" if i > entry_idx + 1 and
                              ((setup["bullish"] and b.o < stop) or
                               (not setup["bullish"] and b.o > stop)) else "stop")
            break
    if r_primary is None:
        exit_i = last_i
        r_primary = sign * (bars[exit_i].c - setup["entry"]) / risk
        why = "data_end" if exit_i < entry_idx + HORIZON else "horizon"
    out = {"r": r_primary, "exit_idx": exit_i, "exit_why": why, "exit_date": bars[exit_i].date}
    if not primary_only:
        hz_i = min(entry_idx + HORIZON, len(bars) - 1)
        r_hz = sign * (bars[hz_i].c - setup["entry"]) / risk
        out["r_horizon"] = r_hz
    return out


# ---------------------------------------------------------------------------
# walk-forward over the whole tape
# ---------------------------------------------------------------------------
def walk_forward(tp, organs):
    """Chronological pass: every organ at every bar goes through the 3-step
    filter; confirmed setups are traded forward. bar t's decision sees bars
    <= t+1 only."""
    by_rule = {}
    n_organs = 0
    for t in range(MIN_T, len(tp.bars) - 1):
        if not organs[t]:
            continue
        for organ in organs[t]:
            if organ == "INDECISION":
                continue                       # no direction - never a trade
            n_organs += 1
            setup = evaluate_bedford_gate(tp, organs, t, organ)
            if setup is None:
                continue                       # a gate stayed silent - honest miss
            setup.update(simulate_trade(tp, setup))
            by_rule.setdefault((organ, setup["regime"]), []).append(setup)
    return by_rule, n_organs


# ---------------------------------------------------------------------------
# 4b. DO-OPERATOR CONFOUND CHECK
# ---------------------------------------------------------------------------
def bar_volatility(tp, t):
    a = tp.atr[t]
    b = tp.bars[t]
    return (b.h - b.l) / a if a else None


def do_gate(tp, organ, regime, fired, rng):
    """Delta-do = Expectancy(rule fires in-regime) - Expectancy(placebo).
    Placebo = same count of random same-volatility in-regime bars, run
    through the SAME trade machinery (enter next close, pattern stop,
    10-bar horizon). Reject if Delta-do <= 0 or N < N_FLOOR."""
    n = len(fired)
    if n < N_FLOOR:
        return {"n": n, "admit": False, "why": "N < %d" % N_FLOOR}
    vols = [bar_volatility(tp, f["t"]) for f in fired]
    vols = [v for v in vols if v is not None]
    vlo, vhi = min(vols), max(vols)
    lo_t = MIN_T
    pool = [t for t in range(lo_t, len(tp.bars) - HORIZON - 2)
            if tp.regime(t) == regime
            and (lambda v: v is not None and vlo <= v <= vhi)(bar_volatility(tp, t))]
    if len(pool) < N_FLOOR:
        return {"n": n, "admit": False, "why": "placebo pool %d < %d" % (len(pool), N_FLOOR)}
    exp_fired = sum(f["r"] for f in fired) / n
    means, beat = [], 0
    for _ in range(N_SHUFFLES):
        rs = []
        for t in rng.sample(pool, n):
            b = tp.bars[t]
            a = tp.atr[t]
            pseudo = {"t": t, "bullish": organ in BULL_ORGANS,
                      "entry": tp.bars[t + 1].c,
                      "stop": (b.l - STOP_DELTA * a) if organ in BULL_ORGANS
                              else (b.h + STOP_DELTA * a),
                      "risk": None}
            sign = 1.0 if pseudo["bullish"] else -1.0
            pseudo["risk"] = sign * (pseudo["entry"] - pseudo["stop"])
            if pseudo["risk"] <= EPS:
                continue                       # unsizable placebo bar - skip honestly
            rs.append(simulate_trade(tp, pseudo, primary_only=True)["r"])
        if not rs:
            continue
        m = sum(rs) / len(rs)
        means.append(m)
        if m >= exp_fired:
            beat += 1
    if not means:
        return {"n": n, "admit": False, "why": "placebo produced no trades"}
    pm = sum(means) / len(means)
    pstd = (sum((m - pm) ** 2 for m in means) / (len(means) - 1)) ** 0.5 if len(means) > 1 else 0.0
    delta = exp_fired - pm
    return {"n": n, "exp": exp_fired, "placebo": pm, "placebo_std": pstd,
            "delta_do": delta, "p_perm": beat / len(means), "pool": len(pool),
            "admit": delta > 0, "why": "" if delta > 0 else "delta-do <= 0"}


# ---------------------------------------------------------------------------
# 4c. MONTE CARLO - bootstrap equity curves from R-multiples
# ---------------------------------------------------------------------------
def monte_carlo(rs, rng, n_curves=N_BOOTSTRAP):
    """Bootstrap rs with replacement into equity curves (1% risk per trade,
    compounded). Returns median final return %, median max drawdown %, and
    P(max drawdown >= 20%). All SIMULATED/BOOTSTRAP numbers."""
    if not rs:
        return None
    finals, mdds, ruin = [], [], 0
    for _ in range(n_curves):
        eq, peak, mdd = 1.0, 1.0, 0.0
        for _ in range(len(rs)):
            eq *= (1.0 + RISK_PCT * rng.choice(rs))
            if eq > peak:
                peak = eq
            dd = 1.0 - eq / peak
            if dd > mdd:
                mdd = dd
        finals.append(eq - 1.0)
        mdds.append(mdd)
        if mdd >= 0.20:
            ruin += 1
    finals.sort()
    mdds.sort()
    return {"trades": len(rs),
            "median_final_ret_pct": finals[len(finals) // 2] * 100.0,
            "p5_final_ret_pct": finals[len(finals) // 20] * 100.0,
            "median_max_dd_pct": mdds[len(mdds) // 2] * 100.0,
            "p_ruin20": ruin / n_curves,
            "sum_r": sum(rs)}


# ---------------------------------------------------------------------------
# 4d. WALL ADMISSION - admitted rules -> seed -> real mortar.py load test
# ---------------------------------------------------------------------------
KEYWORD_HINTS = {
    "DECISION_BULL": (["decision", "bull", "strong", "body"], ["long"]),
    "DECISION_BEAR": (["decision", "bear", "strong", "body"], ["short"]),
    "REJECTION_LOW": (["rejection", "low", "wick", "support", "hammer"], ["long"]),
    "REJECTION_HIGH": (["rejection", "high", "wick", "resistance", "shoot"], ["short"]),
    "ENGULF_BULL": (["engulf", "bull", "wrap", "body"], ["long"]),
    "ENGULF_BEAR": (["engulf", "bear", "wrap", "body"], ["short"]),
    "PIERCING": (["piercing", "bull", "midpoint", "recover"], ["long"]),
    "DARK_CLOUD": (["dark", "cloud", "bear", "midpoint", "cover"], ["short"]),
}


def write_wall_seed(admitted, path=SEED_PATH):
    """One patch per admitted rule: object = pattern, action = side,
    signposts = the rule + its evidence numbers (labeled)."""
    patches = []
    for a in admitted:
        obj_kws, act_kws = KEYWORD_HINTS[a["organ"]]
        regime_words = a["regime"].lower().split("_")
        long_ = act_kws[0] == "long"
        stop_line = ("stop under the pattern low or the broken resistance minus 0.10 ATR buffer"
                     if long_ else
                     "stop over the pattern high or the broken support plus 0.10 ATR buffer")
        s = [
            "%s fires in %s on the key level (%s), next bar confirms, enter next bar "
            "close, %s, exit at stop or a 10 bar horizon"
            % (a["organ"].lower(), a["regime"].lower(), a["kind"].replace("_", " "),
               stop_line),
            "walk-forward trades N=%d on PMGOLD daily 2011-2026, expectancy %+.3f R (%s)"
            % (a["n"], a["exp"], "MEASURED"),
            "placebo same-count same-volatility in-regime bars expectancy %+.3f R, "
            "decoy delta-do %+.3f R, permutation p=%.2f over %d shuffles (%s)"
            % (a["placebo"], a["delta_do"], a["p_perm"], N_SHUFFLES, "BOOTSTRAP"),
            "bootstrap %d curves median final return %+.1f pct, median max drawdown "
            "%.1f pct, P(20 pct drawdown) %.2f (%s)"
            % (N_BOOTSTRAP, a["mc"]["median_final_ret_pct"], a["mc"]["median_max_dd_pct"],
               a["mc"]["p_ruin20"], "SIMULATED"),
        ]
        patches.append({
            "object": a["organ"].lower(),
            "object_keywords": obj_kws + regime_words + ["pmgold", "gold", "bedford"],
            "action": act_kws[0],
            "action_keywords": act_kws + ["enter", "entry", "trade", "buy" if long_ else "sell"],
            "signposts": s,
        })
    seed = {"domain": DOMAIN, "provenance": PROVENANCE, "patches": patches}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(seed, f, indent=1)
    return seed, len(patches)


def wall_load_test(seed_path=SEED_PATH):
    """Prove the seed against mortar.py's real machinery - not a re-implementation."""
    wall_path, n = mortar.build_agent_wall(seed_path)
    agent = mortar.MortarAgent(seed_path)
    con = agent.wall()
    asks = [
        "should I short this dark cloud cover over broken support on gold",
        "decision bear candle at the ema20, is there a short entry here",
        "where are the bedford signposts for a gold short trade",
    ]
    results = []
    for ask in asks:
        hit = mortar.bm25_search(con, ask)
        dec = agent.decide(ask)
        pair = dec if (dec and dec[0] != "nowall") else (hit[:2] if hit else None)
        stitched = mortar.stitch(con, *pair) if pair else None
        prov = agent.provenance(*pair) if pair else None
        results.append((ask, dec, hit, stitched, prov))
    miss = agent.decide("what is the capital of france")
    con.close()
    return wall_path, n, results, miss


# ---------------------------------------------------------------------------
def main():
    rng = random.Random(RNG_SEED)
    print("=" * 74)
    print("BEDFORD-SEAL - the 3-step filter on trial against real PMGOLD tape")
    print("=" * 74)
    bars = load_tape()
    print("[tape] %s -> %s, %d daily bars (MEASURED, Lappy upload "
          "20261209_130600_647_PMGOLD.csv)" % (bars[0].date, bars[-1].date, len(bars)))
    tp = Tape(bars)
    organs = extract_bar_organs(bars)
    counts = {}
    for o in organs:
        for x in o:
            counts[x] = counts.get(x, 0) + 1
    print("[organs] bar counts over tape (MEASURED): " +
          ", ".join("%s=%d" % (k, counts[k]) for k in sorted(counts, key=lambda k: -counts[k])))

    by_rule, n_organs = walk_forward(tp, organs)
    n_trades = sum(len(v) for v in by_rule.values())
    print("[filter] %d directional organ events walked, %d confirmed setups traded "
          "across %d (organ x regime) rules (MEASURED)" % (n_organs, n_trades, len(by_rule)))

    # ---- do-gate per rule ----
    print("\n--- 4b. DO-OPERATOR CONFOUND CHECK (placebo: same-count random "
          "same-volatility in-regime bars, %d shuffles, reject if delta-do <= 0 "
          "or N < %d) ---" % (N_SHUFFLES, N_FLOOR))
    evaluated, admitted = [], []
    for key in sorted(by_rule, key=lambda k: -len(by_rule[k])):
        fired = by_rule[key]
        exp = sum(f["r"] for f in fired) / len(fired)
        exp_hz = sum(f["r_horizon"] for f in fired) / len(fired)
        g = do_gate(tp, key[0], key[1], fired, rng)
        g["exp"] = exp
        evaluated.append((key, fired, g, exp_hz))
        if g["n"] < N_FLOOR:
            print("%-16s %-20s N=%-4d exp %+.3f R (horizon-only %+.3f) | do-gate not "
                  "run: REJECT (%s)" % (key[0], key[1], len(fired), exp, exp_hz, g["why"]))
            continue
        print("%-16s %-20s N=%-4d exp %+.3f R (horizon-only %+.3f) | placebo %+.3f "
              "+/- %.3f | delta-do %+.3f p=%.2f | %s"
              % (key[0], key[1], g["n"], exp, exp_hz,
                 g.get("placebo", float("nan")), g.get("placebo_std", float("nan")),
                 g.get("delta_do", float("nan")), g.get("p_perm", float("nan")),
                 "ADMIT-candidate" if g["admit"] else "REJECT (%s)" % g["why"]))

    # ---- monte carlo gate per do-gate survivor ----
    print("\n--- 4c. MONTE CARLO (bootstrap %d equity curves per rule, 1%% risk "
          "per trade; gate: median final return > 0) ---" % N_BOOTSTRAP)
    for key, fired, g, _exp_hz in evaluated:
        if not g["admit"]:
            continue
        mc = monte_carlo([f["r"] for f in fired], rng)
        g["mc"] = mc
        ok = mc["median_final_ret_pct"] > 0
        g["mc_pass"] = ok
        print("%-16s %-20s N=%-4d median final %+.1f%% (p5 %+.1f%%), median max DD "
              "%.1f%%, P(20%% DD)=%.2f, sum %+.1f R -> %s (%s)"
              % (key[0], key[1], mc["trades"], mc["median_final_ret_pct"],
                 mc["p5_final_ret_pct"], mc["median_max_dd_pct"], mc["p_ruin20"],
                 mc["sum_r"], "PASS" if ok else "FAIL", "SIMULATED/BOOTSTRAP"))
        if ok:
            admitted.append({"organ": key[0], "regime": key[1], "kind": fired[0]["kind"],
                             "n": g["n"], "exp": g["exp"], "placebo": g["placebo"],
                             "delta_do": g["delta_do"], "p_perm": g["p_perm"], "mc": mc})

    # ---- pooled monte carlo over admitted rules ----
    pooled = [f for key, fired, g, _ in evaluated if g.get("mc_pass") for f in fired]
    print("\n--- pooled monte carlo over admitted rules' R-multiples (%s) ---"
          % ("SIMULATED/BOOTSTRAP" if pooled else "no admitted rules - nothing pooled"))
    pooled_mc = monte_carlo([f["r"] for f in pooled], rng) if pooled else None
    if pooled_mc:
        print("pooled: trades=%d, median final return %+.2f%%, median max DD %.2f%%, "
              "P(20%% DD)=%.3f, total %+.1f R"
              % (pooled_mc["trades"], pooled_mc["median_final_ret_pct"],
                 pooled_mc["median_max_dd_pct"], pooled_mc["p_ruin20"], pooled_mc["sum_r"]))

    # ---- headline verdict BEFORE the wall: honesty law ----
    print("\n--- VERDICT ---")
    weak = [a for a in admitted if a["p_perm"] >= 0.05]
    if admitted:
        best = max(admitted, key=lambda a: a["delta_do"])
        print("HEADLINE: %d of %d rules beat their placebo on real tape "
              "(MEASURED + BOOTSTRAP)." % (len(admitted), len(evaluated)))
        print("  best decoy: %s in %s, delta-do %+.3f R over N=%d (expectancy %+.3f vs "
              "placebo %+.3f)" % (best["organ"], best["regime"], best["delta_do"],
                                  best["n"], best["exp"], best["placebo"]))
        if weak:
            print("  HONEST CAVEAT: no admitted rule clears permutation p < 0.05 "
                  "(best p=%.2f) - the positive delta-do is NOT distinguishable from "
                  "shuffle noise on this tape. Spec gates pass; the edge is unproven."
                  % min(a["p_perm"] for a in admitted))
    else:
        print("HEADLINE: NO rule beats its placebo on this tape. The Bedford pattern "
              "edge does not survive the do-operator on PMGOLD 2011-2026.")
        print("  every rule with N >= %d was rejected (delta-do <= 0); rules with "
              "N < %d are rejected as unmeasured, not as true." % (N_FLOOR, N_FLOOR))

    # ---- 4d. wall admission + load test ----
    seed, n_patches = write_wall_seed(admitted)
    print("\n--- 4d. WALL ADMISSION: data/bedford_rules.seed.json (%d patches, "
          "provenance %s/%s)" % (n_patches, PROVENANCE["source"], PROVENANCE["confidence"]))
    wall_path, n_wall, results, miss = wall_load_test()
    print("[wall] mortar.build_agent_wall -> %s (%d patches) - LOADS" % (wall_path, n_wall))
    for ask, dec, hit, stitched, prov in results:
        print("  ask: %-52s decide=%s bm25=%s" % (ask[:52], dec, (hit[0], hit[1], round(hit[3], 2)) if hit else None))
        print("    wall: %s" % (stitched or "")[:150])
        print("    provenance: %s/%s" % (prov["source"], prov["confidence"]))
    print("  honest-miss check: %r (expect None)" % miss)
    ok_load = n_wall == n_patches and all(r[1] and r[1][0] != "nowall" for r in results) and miss is None
    print("[wall load test] %s" % ("PASS" if ok_load else "FAIL"))

    print("\n[numbers] MEASURED = read off the real tape; BOOTSTRAP = resampled "
          "%d times, seed %d; SIMULATED = equity model 1%% risk/trade. Failures "
          "reported as failures." % (N_BOOTSTRAP, RNG_SEED))
    return 0 if ok_load else 1


if __name__ == "__main__":
    sys.exit(main())
