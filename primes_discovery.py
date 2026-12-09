"""MORTAR primes lane - the discovery machinery, blind, on the owner's own object.

The object: THE EXPANSIVE PRIME INDEX FRACTAL (owner; Proof Edition Dec 2026,
proved core T1-T6). Primes above 3 live on two 6k+-1 rails; the object is the
INDEX, not the value: two binary strings, one per rail, plus the twin rungs
(both bits 1 at the same k), sign multiplication as XOR, squaring/cubing as
expansive fractal maps, and the Moebius thirds cut flattened to a rail flip.

THE BLINDING LAW (this run's discipline, matching the house rules in
organ_pool.py / rule_discovery.py):
  - Section BLIND below receives ANONYMOUS bit streams ("chan_x", "chan_y",
    "chan_s", "chan_c"). No prime word, no 6k+-1, no twin, no rail inside the
    blind layer. It is told nothing about how many structures exist.
  - Owner semantics (which channel is which rail, the value v(k,s)=6k+s, the
    proved theorems) appear ONLY in CHANNELS (construction) and SCORE
    (post-hoc grading). The machinery never sees them.
  - Deterministic everywhere: no RNG, matching the organ_pool law.
  - Honest refusal is first-class: candidates that fail the house floors are
    reported with their measured numbers, never promoted.

Machinery applied (the same tiers that work on mortar's sensor streams):
  BLIND A  organ_pool discipline - free organs from co-occurring features
           (mean pairwise Jaccard, complete linkage, COHESION_MIN floor).
  BLIND B  co-regime detection - joint states vs independence, lag scan.
  BLIND C  M13 rule discovery - candidate rules disposed unless they hold at
           EVERY occurrence across the full 100k window (the M13 law).
  BLIND D  parity/distribution probes - k mod m statistics, exchange symmetry.
  BLIND E  periodicity scan - mark rate / gap residue / joint rate by k mod m.
  BLIND F  density fit - binned density vs a 2-parameter logarithmic law.
  SCORE    the four scorecard items vs the proved index maths + honest misses.

Run: python primes_discovery.py      (prints the full report; ~30 s)
"""
import math

# ===========================================================================
# CHANNELS (owner semantics live here; the blind layer never sees this code)
# ===========================================================================

K = 100_000                 # index window
LIMIT = 6 * K + 1           # 600001, largest rail value in the window

_MR_BASES = (2, 3, 5, 7)    # deterministic for n < 3,215,031,751 (n <= 6e5 here)
_SMALL = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def is_prime(n):
    """Deterministic Miller-Rabin, stdlib only, small-prime witnesses."""
    if n < 2:
        return False
    for p in _SMALL:
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for a in _MR_BASES:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def build_channels():
    """Two parallel observation channels plus the derived streams.

    Owner semantics (never passed to the blind layer):
      rail_minus[k] = 1 iff 6k-1 is prime   (the (k,-) bit, B-(k), D2)
      rail_plus[k]  = 1 iff 6k+1 is prime   (the (k,+) bit, B+(k), D2)
      twin[k]       = both bits 1 at k      (the lit rung, T5a)
      square map    = T3: (k,s) -> k2 = 6k^2 + 2ks, always rail + ( expansive)
      cube map      = T3: (k,s) -> k3 = 36k^3 + 18k^2 s + 3ks, rail preserved
    "Representable" = the image index still lands inside the 100k window.
    """
    rail_minus = [1 if is_prime(6 * k - 1) else 0 for k in range(1, K + 1)]
    rail_plus = [1 if is_prime(6 * k + 1) else 0 for k in range(1, K + 1)]
    twin = [a & b for a, b in zip(rail_minus, rail_plus)]

    sq_images, cube_images = [], []      # (k_src, s, k_img)
    sq_chan, cube_chan = [0] * K, [0] * K
    for k in range(1, K + 1):
        for s in (-1, +1):
            bit = rail_minus[k - 1] if s == -1 else rail_plus[k - 1]
            if not bit:
                continue
            k2 = 6 * k * k + 2 * k * s
            if k2 <= K:
                sq_images.append((k, s, k2))
                sq_chan[k2 - 1] = 1
            k3 = 36 * k ** 3 + 18 * k * k * s + 3 * k
            if k3 <= K:
                cube_images.append((k, s, k3))
                cube_chan[k3 - 1] = 1
    sq_seed = [0] * K                    # the twist: opposite rail at the landing
    for (_, _, k2) in sq_images:
        sq_seed[k2 - 1] = rail_minus[k2 - 1]
    return {
        "rail_minus": rail_minus, "rail_plus": rail_plus, "twin": twin,
        "sq_chan": sq_chan, "sq_seed": sq_seed, "cube_chan": cube_chan,
        "sq_images": sq_images, "cube_images": cube_images,
    }


# ===========================================================================
# BLIND LAYER - anonymous bit streams only
# ===========================================================================

# ---- shared blind statistics (stdlib only) --------------------------------

def chi2_uniform(counts):
    """Chi-square of counts vs uniform, plus df."""
    n = sum(counts)
    m = len(counts)
    exp = n / m
    if exp == 0:
        return 0.0, m - 1
    stat = sum((c - exp) ** 2 / exp for c in counts)
    return stat, m - 1


def chi2_threshold(df, z):
    """Wilson-Hilferty approximation of the chi-square quantile."""
    t = 2.0 / (9.0 * df)
    return df * (1 - t + z * math.sqrt(t)) ** 3


def chi2_verdict(stat, df):
    for z, tag in ((3.0902, "p<0.001"), (2.3263, "p<0.01"), (1.6449, "p<0.05")):
        if stat >= chi2_threshold(df, z):
            return tag
    return "flat (p>=0.05)"


def entropy(counts):
    n = sum(counts)
    h = 0.0
    for c in counts:
        if c:
            p = c / n
            h -= p * math.log2(p)
    return h


def mutual_info(joint):
    """Mutual information in bits from a joint count table (list of lists)."""
    n = sum(sum(r) for r in joint)
    rows = [sum(r) for r in joint]
    cols = [sum(c) for c in zip(*joint)]
    mi = 0.0
    for i in range(len(joint)):
        for j in range(len(joint[0])):
            p = joint[i][j] / n
            if p:
                mi += p * math.log2(p / ((rows[i] / n) * (cols[j] / n)))
    return mi


# ---- BLIND A: organ pool discipline (organ_pool.py, on bit streams) -------

COHESION_MIN = 0.60        # house floor, organ_pool.py canon
MIN_SUPPORT = 8            # house: a feature seen too rarely is not evidence
REFUSE_GROUP_MIN = 0.40    # refusals are grouped at this looser floor


def _jaccard(a, b):
    inter = len(a & b)
    union = len(a | b)
    return (inter / union) if union else 0.0


def organ_pool(chan_x, chan_y, chan_s):
    """Free-organ discovery from the unlabeled two-channel stream.

    Features are generic local descriptors of the anonymous streams - no
    prime semantics: channel marks now, one step back, one step forward,
    plus the sparse third stream. Presence = the tick set where the feature
    fires. An organ = a cluster whose EVERY internal pair clears the floor.
    """
    n = len(chan_x)
    feats = {}
    feats["x_now"] = frozenset(k for k in range(n) if chan_x[k])
    feats["y_now"] = frozenset(k for k in range(n) if chan_y[k])
    feats["x_back"] = frozenset(k for k in range(1, n) if chan_x[k - 1])
    feats["y_back"] = frozenset(k for k in range(1, n) if chan_y[k - 1])
    feats["x_ahead"] = frozenset(k for k in range(n - 1) if chan_x[k + 1])
    feats["y_ahead"] = frozenset(k for k in range(n - 1) if chan_y[k + 1])
    feats["s_now"] = frozenset(k for k in range(n) if chan_s[k])
    feats = {f: s for f, s in feats.items() if len(s) >= MIN_SUPPORT}

    names = sorted(feats)
    pairs = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            pairs.append((_jaccard(feats[a], feats[b]), a, b))
    pairs.sort(reverse=True)

    organs, refused = [], []
    used = {}
    for j, a, b in pairs:
        if j >= COHESION_MIN and a not in used and b not in used:
            organs.append({"features": (a, b), "cohesion": j,
                           "support": len(feats[a] & feats[b])})
            used[a] = used[b] = True
        elif j >= REFUSE_GROUP_MIN:
            refused.append((a, b, j))
    return organs, refused, pairs[:6]


# ---- BLIND B: co-regime detection (states + independence + lag scan) ------

STATE_NAMES = {(0, 0): "00", (1, 0): "10", (0, 1): "01", (1, 1): "11"}


def co_regime(chan_x, chan_y):
    """Joint-state table, marginals, independence z, mutual information."""
    n = len(chan_x)
    states = {(0, 0): 0, (1, 0): 0, (0, 1): 0, (1, 1): 0}
    for k in range(n):
        states[(chan_x[k], chan_y[k])] += 1
    px = sum(v for (a, _), v in states.items() if a) / n
    py = sum(v for (_, b), v in states.items() if b) / n
    both = states[(1, 1)]
    exp = n * px * py
    z = (both - exp) / math.sqrt(exp * (1 - px * py)) if exp else 0.0
    ratio = both / exp if exp else 0.0
    joint = [[states[(0, 0)], states[(0, 1)]], [states[(1, 0)], states[(1, 1)]]]
    return {"states": states, "px": px, "py": py, "both": both,
            "expected": exp, "z": z, "ratio": ratio, "mi": mutual_info(joint)}


def lag_scan(chan_x, chan_y, lags=(-2, -1, 0, 1, 2)):
    """Co-occurrence of (feature f at k, channel t at k+lag) vs independence.

    Generic: every ordered (f, t, lag) triple over both anonymous channels,
    same-channel lag 0 excluded (identity). Excess and deficit both count -
    the machinery ranks by |z| and reports the sign honestly.
    """
    n = len(chan_x)
    rows = []
    for f_name, f in (("x", chan_x), ("y", chan_y)):
        for t_name, t in (("x", chan_x), ("y", chan_y)):
            for lag in lags:
                if f_name == t_name and lag == 0:
                    continue
                lo, hi = max(0, -lag), min(n, n - lag)
                cnt = sum(1 for k in range(lo, hi) if f[k] and t[k + lag])
                nv = hi - lo
                pf = sum(f[lo:hi]) / nv
                pt = sum(t[lo:hi]) / nv
                exp = nv * pf * pt
                z = (cnt - exp) / math.sqrt(exp * (1 - pf * pt)) if exp else 0.0
                rows.append({"f": f_name, "t": t_name, "lag": lag,
                             "count": cnt, "expected": exp, "ratio": cnt / exp,
                             "z": z})
    rows.sort(key=lambda r: -abs(r["z"]))
    return rows


# ---- BLIND C: M13 rule discovery (the universal law) -----------------------
#   M13: a rule must hold at EVERY occurrence across the full window.
#   One violation disposes the rule - and the disposal is recorded with the
#   k and the occurrence that killed it (the house abstention law).

def m13_bounded_gap(mark_positions, d):
    """Rule: after a mark, the next mark on the SAME stream is within d."""
    gaps = [b - a for a, b in zip(mark_positions, mark_positions[1:])]
    if not gaps:
        return True, 0, None
    worst = max(gaps)
    return worst <= d, len(gaps), worst


def m13_cross_response(f_pos, t_set, d):
    """Rule: after a mark on f, the other stream answers within d."""
    worst, n = 0, 0
    for k in f_pos:
        dist = 0
        found = False
        while dist <= max(d, 4000):
            if (k - dist) in t_set or (k + dist) in t_set:
                found = True
                break
            dist += 1
        if not found:
            return False, n, None       # no answer in 4000: disposed outright
        worst = max(worst, dist)
        n += 1
    return worst <= d, n, worst


def m13_residue_exclusive(mark_positions, m, c):
    """Rule: every mark sits at k mod m != c (positions 0-based internally).

    A class with NO marks is a pure strike: the rule holds vacuously at
    every occurrence (the strongest kind of survivor). A class whose marks
    all sit in its first few positions survives after warm-up k > w - the
    violation positions are recorded (M13 disposes nothing silently).
    Returns (kind, minimal_w, marks): kind in {"pure", "warm", "dead"}.
    """
    kl = [k for k in mark_positions if k % m == c]
    if not kl:
        return "pure", None, []
    for w in range(6):
        if max(kl) <= w:
            return "warm", w, kl
    return "dead", None, kl[:3]


def m13_run(chan_x, chan_y, twin_pos):
    """Enumerate the candidate rule families blind, dispose, keep survivors."""
    x_pos = [k for k, v in enumerate(chan_x) if v]
    y_pos = [k for k, v in enumerate(chan_y) if v]
    report = {}

    # R1 same-stream bounded next-mark gap
    for name, pos in (("x", x_pos), ("y", y_pos)):
        gaps = [b - a for a, b in zip(pos, pos[1:])]
        worst = max(gaps)
        survivors = [d for d in range(1, 129) if d >= worst]
        disposed = len(range(1, 129)) - len(survivors)
        report[f"R1 stream {name}: next mark within d"] = {
            "candidates": 128, "disposed": disposed,
            "survivor_min_d": survivors[0], "max_gap_observed": worst,
            "coverage": len(gaps),
        }

    # R2 cross-stream response within d
    x_set, y_set = set(x_pos), set(y_pos)
    for fname, fpos, tset in (("x", x_pos, y_set), ("y", y_pos, x_set)):
        _, _, worst = m13_cross_response(fpos, tset, 64)
        survivors = [d for d in range(0, 65) if d >= worst]
        report[f"R2 stream {fname}: other stream answers within d"] = {
            "candidates": 65, "disposed": 65 - len(survivors),
            "survivor_min_d": survivors[0], "max_response_observed": worst,
            "coverage": len(fpos),
        }

    # R2-strict: the other stream answers within {-1, 0, +1} (near-rung law)
    for fname, fpos, tset in (("x", x_pos, y_set), ("y", y_pos, x_set)):
        n_near = sum(1 for k in fpos if (k - 1) in tset or k in tset
                     or (k + 1) in tset)
        report[f"R2-strict stream {fname}: answer within +-1"] = {
            "candidates": 1, "disposed": 1, "survivor_min_d": None,
            "coverage": len(fpos), "violations": len(fpos) - n_near,
        }

    # R3 residue exclusivity: mark at k -> k mod m != c (m = 2..24)
    m13_res = {"pure": [], "warm": [], "dead_moduli": set(), "candidates": 0}
    for name, pos in (("x", x_pos), ("y", y_pos)):
        for m in range(2, 25):
            m13_res["candidates"] += m
            any_dead = False
            for c in range(m):
                kind, w, kl = m13_residue_exclusive(pos, m, c)
                if kind == "pure":
                    m13_res["pure"].append((name, m, c))
                elif kind == "warm":
                    m13_res["warm"].append((name, m, c, w, kl))
                else:
                    any_dead = True
            if any_dead:
                m13_res["dead_moduli"].add(m)
    report["R3 residue exclusivity (m=2..24)"] = m13_res

    # R4 rung (joint-fire) spacing: after a twin, the next twin within d
    gaps = [b - a for a, b in zip(twin_pos, twin_pos[1:])]
    worst = max(gaps)
    survivors = [d for d in range(1, 1200) if d >= worst]
    report["R4 rung: next rung within d"] = {
        "candidates": 1199, "disposed": 1199 - len(survivors),
        "survivor_min_d": survivors[0], "max_gap_observed": worst,
        "coverage": len(gaps),
    }
    # R4-strict: rungs never adjacent (disposed at k=1,2,3 - honest disposal)
    adj = sum(1 for a, b in zip(twin_pos, twin_pos[1:]) if b - a == 1)
    report["R4-strict rung: never adjacent"] = {
        "candidates": 1, "disposed": 1, "coverage": len(twin_pos),
        "violations": adj,
    }
    return report


# ---- BLIND D: parity / distribution probes ---------------------------------

def parity_probes(chan_x, chan_y):
    """Mark distributions over k mod 3 and k mod 6; exchange symmetry."""
    n = len(chan_x)
    out = {}
    for name, ch in (("x", chan_x), ("y", chan_y)):
        for m in (3, 6):
            counts = [0] * m
            for k, v in enumerate(ch):
                if v:
                    counts[k % m] += 1
            stat, df = chi2_uniform(counts)
            out[f"{name} marks by k mod {m}"] = {"counts": counts,
                                                 "chi2": stat, "df": df,
                                                 "verdict": chi2_verdict(stat, df)}
    nx, ny = sum(chan_x), sum(chan_y)
    chi = (nx - ny) ** 2 / (nx + ny)
    out["exchange symmetry (x vs y counts)"] = {
        "n_x": nx, "n_y": ny, "leader": "x" if nx > ny else "y",
        "chi2_1df": chi, "verdict": chi2_verdict(chi, 1)}
    joint = [[sum(1 for k in range(n) if not chan_x[k] and not chan_y[k]),
              sum(1 for k in range(n) if not chan_x[k] and chan_y[k])],
             [sum(1 for k in range(n) if chan_x[k] and not chan_y[k]),
              sum(1 for k in range(n) if chan_x[k] and chan_y[k])]]
    out["redundancy"] = {"mi_bits": mutual_info(joint),
                         "h_x_bits": entropy([joint[0][0] + joint[1][0],
                                              joint[0][1] + joint[1][1]]),
                         "h_joint_bits": entropy([c for r in joint for c in r])}
    return out


# ---- BLIND E: periodicity scan ---------------------------------------------

def periodicity_scan(chan_x, chan_y, twin_pos, x_gaps, y_gaps, max_m=48):
    """Mark rate / gap residue / rung rate by k mod m. Deterministic."""
    out = []
    for m in range(2, max_m + 1):
        row = {"m": m}
        for name, ch in (("x", chan_x), ("y", chan_y)):
            counts = [0] * m
            for k, v in enumerate(ch):
                if v:
                    counts[k % m] += 1
            stat, df = chi2_uniform(counts)
            row[name] = (stat, df)
        counts = [0] * m
        for k in twin_pos:
            counts[k % m] += 1
        row["rung"] = chi2_uniform(counts) if sum(counts) > m else (0.0, m - 1)
        for name, gaps in (("xgap", x_gaps), ("ygap", y_gaps)):
            counts = [0] * m
            for g in gaps:
                counts[g % m] += 1
            row[name] = chi2_uniform(counts)
        out.append(row)
    return out


# ---- BLIND F: density fit ---------------------------------------------------

def density_fit(ch, bins=40):
    """Binned mark density vs the 2-parameter log law  d(k) = c / (ln k + a).

    Fit in log space (multiplicative/geometric least squares) - the honest
    scale for a decay spanning two to a hundred thousand: for each a the
    optimal ln c is the closed-form mean residual; pick a by SSE in log
    space. Deterministic grid, no RNG. A pure power law k^-alpha is fitted
    for comparison (the local shape a blind scan would report). Note the
    parameterisation the fit is blind to: c/(ln k + a) == c/ln(e^a * k), so
    the fitted a IS a scale factor e^a on the position index.
    """
    pts = []
    edges = [2.0]
    for _ in range(bins):
        edges.append(edges[-1] * (K / 2.0) ** (1.0 / bins))
    marks = [k + 1 for k, v in enumerate(ch) if v]
    import bisect
    for bi in range(bins):
        lo, hi = edges[bi], edges[bi + 1]
        cnt = bisect.bisect_left(marks, hi) - bisect.bisect_left(marks, lo)
        if cnt and hi > lo:
            pts.append(((lo + hi) / 2.0, cnt / (hi - lo), cnt))
    # Inverse-variance weighting: a bin with n marks has var(ln d) ~ 1/n,
    # so the weighted fit is driven by the well-measured (regular) regime
    # and the thin irregular head cannot drag the asymptotic law.
    best = None
    for ai in range(301):
        a = ai * 0.01
        num = den = 0.0
        lus = []
        for k, d, cnt in pts:
            lu = math.log(math.log(k) + a)
            lus.append(lu)
            num += cnt * (math.log(d) + lu)
            den += cnt
        ln_c = num / den
        sse = sum(cnt * (math.log(d) - ln_c - lu) ** 2
                  for (k, d, cnt), lu in zip(pts, lus))
        if best is None or sse < best[0]:
            best = (sse, a, math.exp(ln_c))
    sse, a_hat, c_hat = best
    # Degeneracy valley: with c free for each a, the family flexes along a
    # (c, a) trade-off curve. Report the SSE landscape so the report can say
    # plainly how well the window pins the scale factor e^a.
    valley = []
    for a_probe in (0.0, 0.5, 1.0, 1.5, 1.7918, 2.5):
        num = den = 0.0
        for k, d, cnt in pts:
            num += cnt * (math.log(d) + math.log(math.log(k) + a_probe))
            den += cnt
        ln_c = num / den
        sse_p = sum(cnt * (math.log(d) - ln_c
                           - math.log(math.log(k) + a_probe)) ** 2
                    for k, d, cnt in pts)
        valley.append((a_probe, round(math.exp(ln_c), 3),
                       round(sse_p / sse, 3)))
    # regular vs irregular split: the sieve's head (k < 100) vs the tail
    head, tail = [], []
    for k, d, cnt in pts:
        model = c_hat / (math.log(k) + a_hat)
        (head if k < 100 else tail).append((d - model) / model)
    # pure power law for comparison
    n = len(pts)
    sx = sum(math.log(k) for k, _, _ in pts)
    sy = sum(math.log(d) for _, d, _ in pts)
    sxx = sum(math.log(k) ** 2 for k, _, _ in pts)
    sxy = sum(math.log(k) * math.log(d) for k, d, _ in pts)
    alpha = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    return {"c": c_hat, "a": a_hat, "scale_exp_a": math.exp(a_hat),
            "sse": sse, "power_alpha": alpha, "n_bins": len(pts),
            "valley": valley,
            "head_rel_resid": sum(head) / max(1, len(head)),
            "tail_abs_rel_resid": sum(abs(r) for r in tail) / max(1, len(tail))}


# ===========================================================================
# SCORE LAYER - owner semantics return; grade the blind finds vs the proofs
# ===========================================================================

C2 = 0.6601618158468696     # twin prime constant (Hardy-Littlewood)
HL_RUNG_RATIO = 4 * C2 / 3  # expected joint/marginal-product ratio (see MD)


def score(ch, blind):
    s = {}
    nm, np_ = sum(ch["rail_minus"]), sum(ch["rail_plus"])
    twins = sum(ch["twin"])
    s["counts"] = {
        "rail_minus_marks": nm, "rail_plus_marks": np_,
        "pi_window": 2 + nm + np_, "twin_k_to_100k": twins,
        "twin_k_to_1k": sum(ch["twin"][:1000]),
        "owner_twin_5330": twins == 5330, "owner_twin_142": sum(ch["twin"][:1000]) == 142,
    }

    # (iii) XOR: every in-window product of marked positions, sign = XOR (T2)
    vals = sorted([6 * (k + 1) - 1 for k, v in enumerate(ch["rail_minus"]) if v]
                  + [6 * (k + 1) + 1 for k, v in enumerate(ch["rail_plus"]) if v])
    n_ok = n_bad = n_closed = 0
    i = 0
    for i in range(len(vals)):
        a = vals[i]
        j = i
        while j < len(vals) and a * vals[j] <= LIMIT:
            b = vals[j]
            prod = a * b
            rail_bit_actual = 1 if prod % 6 == 5 else (0 if prod % 6 == 1 else None)
            if rail_bit_actual is None:
                n_closed += 1           # product off the rails: closure broken
            else:
                sa = 1 if a % 6 == 5 else 0
                sb = 1 if b % 6 == 5 else 0
                if (sa ^ sb) == rail_bit_actual:
                    n_ok += 1
                else:
                    n_bad += 1
            j += 1
    s["xor"] = {"pairs_tested": n_ok + n_bad, "consistent": n_ok,
                "violations": n_bad, "off_rail_products": n_closed}

    # T3 identity checks + the twist (seed) rate
    sq_ok = cube_ok = 0
    for (k, sn, k2) in ch["sq_images"]:
        if (6 * k + sn) ** 2 == 6 * k2 + 1:
            sq_ok += 1
    for (k, sn, k3) in ch["cube_images"]:
        if (6 * k + sn) ** 3 == 6 * k3 + sn:
            cube_ok += 1
    seed_hits = sum(1 for (_, _, k2) in ch["sq_images"] if ch["rail_minus"][k2 - 1])
    exp_seed = sum(3.0 / math.log(6 * k2) for (_, _, k2) in ch["sq_images"])
    s["fractal_maps"] = {
        "sq_images_in_window": len(ch["sq_images"]), "sq_identity_ok": sq_ok,
        "cube_images_in_window": len(ch["cube_images"]), "cube_identity_ok": cube_ok,
        "seed_hits": seed_hits, "seed_rate": seed_hits / max(1, len(ch["sq_images"])),
        "seed_expected_from_local_density": exp_seed / max(1, len(ch["sq_images"])),
    }

    # T5b crossings: strike-class pairs have exact density 1/(pq)
    def strike_class(rail, p):
        # 6k+s == 0 mod p -> k == -s * 6^-1 (mod p); owner semantics here only
        inv6 = pow(6 % p, -1, p)
        cls_minus = (-1 * inv6) % p     # s = -1
        cls_plus = (+1 * inv6) % p      # s = +1
        return cls_minus if rail == "minus" else cls_plus

    crossings = []
    for (p, q) in ((5, 7), (5, 11), (7, 11)):
        ca, cb = strike_class("minus", p), strike_class("minus", q)
        hits = sum(1 for k in range(1, K + 1) if k % p == ca and k % q == cb)
        crossings.append({"pair": f"{p},{q}", "pq": p * q,
                          "measured": hits / K, "exact": 1.0 / (p * q),
                          "abs_err": abs(hits / K - 1.0 / (p * q))})
    s["crossings"] = crossings

    # density anchors (owner Section 6): combined bits per k at K=100/500/2000
    anchors = {}
    for kk in (100, 500, 2000):
        comb = (sum(ch["rail_minus"][:kk]) + sum(ch["rail_plus"][:kk])) / kk
        anchors[f"K={kk}"] = round(comb, 3)
    s["density_anchors"] = {"combined_bits_per_k": anchors,
                            "owner": "1.08 / 0.86 / 0.72",
                            "per_rail_fit_c": blind["fit_x"]["c"],
                            "per_rail_fit_a": blind["fit_x"]["a"],
                            "per_rail_fit_scale": blind["fit_x"]["scale_exp_a"],
                            "power_alpha_x": blind["fit_x"]["power_alpha"],
                            "hl_rung_ratio_pred": HL_RUNG_RATIO,
                            "hl_rung_ratio_measured": blind["coreg"]["ratio"]}

    # mod-12 verdict (F4 is DEFINITION + PATTERN in the owner's own labels)
    per_m = {row["m"]: row for row in blind["periodicity"]}
    s["mod12"] = {
        "x_chi2_at_12": per_m[12]["x"], "y_chi2_at_12": per_m[12]["y"],
        "rung_chi2_at_12": per_m[12]["rung"],
        "top_mark_period_x": max(per_m, key=lambda m: per_m[m]["x"][0]),
    }
    return s


# ===========================================================================
# REPORT
# ===========================================================================

def main():
    ch = build_channels()
    print(f"channels built: K={K} window, values 5..{LIMIT}")
    print(f"  rail_minus marks {sum(ch['rail_minus'])} | rail_plus marks "
          f"{sum(ch['rail_plus'])} | twin rungs {sum(ch['twin'])}")
    print(f"  square images in window {len(ch['sq_images'])} | cube images "
          f"{len(ch['cube_images'])}")

    # ---- the blind layer (anonymous streams) ----
    x, y, sc = ch["rail_minus"], ch["rail_plus"], ch["sq_chan"]
    x_pos = [k for k, v in enumerate(x) if v]
    y_pos = [k for k, v in enumerate(y) if v]
    twin_pos = [k for k, v in enumerate(ch["twin"]) if v]
    x_gaps = [b - a for a, b in zip(x_pos, x_pos[1:])]
    y_gaps = [b - a for a, b in zip(y_pos, y_pos[1:])]

    print("\n=== BLIND A - organ pool (house floors: cohesion >= 0.60, "
          "support >= 8) ===")
    organs, refused, top_pairs = organ_pool(x, y, sc)
    print(f"  organs formed: {len(organs)}")
    for j, a, b in top_pairs:
        print(f"    top pair {a:8s} + {b:8s}  Jaccard {j:.4f}")
    print(f"  refusals >= {REFUSE_GROUP_MIN} group floor: {len(refused)}")

    print("\n=== BLIND B - co-regime ===")
    coreg = co_regime(x, y)
    print(f"  states {({STATE_NAMES[k]: v for k, v in coreg['states'].items()})}")
    print(f"  marginals px {coreg['px']:.4f} py {coreg['py']:.4f} | "
          f"joint {coreg['both']} vs independence {coreg['expected']:.0f} "
          f"(z {coreg['z']:+.1f}, ratio {coreg['ratio']:.4f}) | MI "
          f"{coreg['mi']:.5f} bits")
    lags = lag_scan(x, y)
    print("  lag scan (all ordered pairs, ranked by ratio):")
    for r in sorted(lags, key=lambda r: -r["ratio"]):
        print(f"    {r['f']}@k & {r['t']}@k{r['lag']:+d}: count {r['count']:6d} "
              f"exp {r['expected']:6.0f} ratio {r['ratio']:.4f} z {r['z']:+7.1f}")
    print(f"  x gap histogram (first 6): "
          f"{[(g, x_gaps.count(g)) for g in sorted(set(x_gaps))[:6]]}")

    print("\n=== BLIND C - M13 rule discovery (universal disposal) ===")
    m13 = m13_run(x, y, twin_pos)
    for rule, r in m13.items():
        if isinstance(r, dict) and "survivors" in r:
            print(f"  {rule}: {r}")
        elif isinstance(r, dict) and rule.startswith("R3"):
            print(f"  {rule}: {r['candidates']} (stream, m, class) candidates | "
                  f"pure strikes {len(r['pure'])} (x {sum(1 for s in r['pure'] if s[0]=='x')}"
                  f" / y {sum(1 for s in r['pure'] if s[0]=='y')}) | "
                  f"warm-up survivors {len(r['warm'])}: "
                  f"{[(s[0], s[1], s[2], 'w=' + str(s[3]), 'viol@pos' + str(s[4][0])) for s in r['warm']]} | "
                  f"moduli with at least one fully-marked class (rule dead): "
                  f"{sorted(r['dead_moduli'])}")
        else:
            print(f"  {rule}: {r}")

    print("\n=== BLIND D - parity / distributions ===")
    par = parity_probes(x, y)
    for k, v in par.items():
        print(f"  {k}: {v if not isinstance(v, dict) or 'counts' not in v else (v['counts'], v['chi2'], v['verdict'])}")

    print("\n=== BLIND E - periodicity scan (m = 2..48) ===")
    per = periodicity_scan(x, y, twin_pos, x_gaps, y_gaps)
    for m in (5, 7, 11, 12, 24, 30, 60):
        if m <= 48:
            row = next(r for r in per if r["m"] == m)
            print(f"  m={m:2d}: x {row['x'][0]:8.1f}/{row['x'][1]} "
                  f"{chi2_verdict(*row['x']):9s} | y {row['y'][0]:8.1f} "
                  f"{chi2_verdict(*row['y']):9s} | rung {row['rung'][0]:7.1f} "
                  f"{chi2_verdict(*row['rung']):9s} | xgap "
                  f"{row['xgap'][0]:7.1f} {chi2_verdict(*row['xgap'])}")
    top_x = max(per, key=lambda r: r["x"][0] / r["x"][1])
    print(f"  strongest x mark-rate period: m={top_x['m']} "
          f"(chi2 {top_x['x'][0]:.0f}, df {top_x['x'][1]})")

    print("\n=== BLIND F - density fit (anonymous stream) ===")
    fit_x, fit_y = density_fit(x), density_fit(y)
    for nm, f in (("x", fit_x), ("y", fit_y)):
        print(f"  stream {nm}: d(k) = {f['c']:.3f}/(ln k + {f['a']:.2f}) "
              f"-> scale e^a = {f['scale_exp_a']:.2f} | head k<100 rel resid "
              f"{f['head_rel_resid']:+.3f}, tail mean |rel resid| "
              f"{f['tail_abs_rel_resid']:.4f} "
              f"(power-law alpha {f['power_alpha']:.3f})")
        print(f"    (c, a) degeneracy valley [(a, c_free, sse/minsse)]: "
              f"{f['valley']}")

    blind = {"coreg": coreg, "periodicity": per, "fit_x": fit_x, "fit_y": fit_y}

    # ---- scorecard vs the proved index maths ----
    print("\n=== SCORE vs the proved index maths (T1-T6) ===")
    sc_res = score(ch, blind)
    c = sc_res["counts"]
    print(f"  pi window {c['pi_window']} (rails hold every prime > 3: "
          f"counts above + 2) | twin k to 100k {c['twin_k_to_100k']} "
          f"(owner 5330: {c['owner_twin_5330']}) | twin k to 1k "
          f"{c['twin_k_to_1k']} (owner 142: {c['owner_twin_142']})")
    x_ = sc_res["xor"]
    print(f"  (iii) XOR sign rule: {x_['pairs_tested']} in-window products, "
          f"{x_['consistent']} consistent, {x_['violations']} violations, "
          f"{x_['off_rail_products']} off-rail (closure)")
    fm = sc_res["fractal_maps"]
    print(f"  T3 identity: square {fm['sq_identity_ok']}/{fm['sq_images_in_window']} ok, "
          f"cube {fm['cube_identity_ok']}/{fm['cube_images_in_window']} ok | "
          f"seed rate {fm['seed_rate']:.3f} vs local-density expectation "
          f"{fm['seed_expected_from_local_density']:.3f}")
    for cr in sc_res["crossings"]:
        print(f"  T5b crossing {cr['pair']}: measured {cr['measured']:.6f} "
              f"vs exact {cr['exact']:.6f} (err {cr['abs_err']:.2e})")
    d = sc_res["density_anchors"]
    print(f"  density: combined bits/k {d['combined_bits_per_k']} "
          f"(owner 1.08/0.86/0.72) | per-rail blind fit c/(ln k + a) -> "
          f"c={d['per_rail_fit_c']:.3f}, a={d['per_rail_fit_a']:.2f}, "
          f"scale e^a={d['per_rail_fit_scale']:.2f} "
          f"(owner form 3/ln(6k): c=3, e^a=6) | rung ratio measured "
          f"{d['hl_rung_ratio_measured']:.4f} vs HL {d['hl_rung_ratio_pred']:.4f}")
    m12 = sc_res["mod12"]
    print(f"  mod-12 bonus: x chi2 {m12['x_chi2_at_12']} y "
          f"{m12['y_chi2_at_12']} rung {m12['rung_chi2_at_12']} at m=12 | "
          f"strongest mark-rate period m={m12['top_mark_period_x']}")


if __name__ == "__main__":
    main()
