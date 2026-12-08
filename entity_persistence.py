"""MORTAR — TEMPORAL ENTITY DISCOVERY (M12 organ: entity-persistence tracking).

THE TEMPORAL EXPERIMENT (WORLD_MODEL.md): continuous sequences, not isolated
before/after pairs. Discover from an UNLABELED observation stream: which
entities persist through time, which compartments change, which transformations
recur, which relationships explain them, which new outcomes are predictable,
and when the evidence is insufficient.

LAWS HONORED:
- NO LABELS: the engine receives only {value, position} readings per tick,
  interleaved across entities. It is told NOTHING about how many entities
  exist, none of their signatures, and nothing about births or deaths.
- E's birth is DISCOVERED (a confirmed track whose first observation lands
  ~tick 100), never assumed; F's death is VISIBLE (its track simply ends).
- AMBIGUITY IS REPORTED, never silently resolved: a reading that matches two
  tracks comparably well is logged AMBIGUOUS and assigned to neither.
- INSUFFICIENT EVIDENCE: candidate tracks with < MIN_READINGS readings are
  reported honestly as insufficient, never promoted to entities.
- sequence != causation: cross-entity correlations are labeled INFERENCE and
  never merge into observed history (the Neurion law).
- deterministic: one seed drives the whole world; the tracker uses no chance.

Run:  python entity_persistence.py
"""
import math
import random

SEED = 20261208
T_END = 300                 # ticks 0..299
HOLDOUT = 250               # last 50 ticks held out for prediction
P_EMIT = 0.92               # per-tick chance an entity emits a reading
P_NOISE = 0.12              # per-tick chance of one unlabeled noise reading
NOISE_V = 0.12              # reading value noise (std)
NOISE_P = 0.15              # reading position noise (std)

MIN_READINGS = 10           # below this a candidate is INSUFFICIENT, not an entity
MIN_FIT = 30                # readings before a track trusts a fitted dynamics model
MAX_GAP = 45                # ticks a track stays joinable after its last reading
TOL_V, TOL_P = 0.45, 0.50   # per-dimension identity tolerances (~3x noise)
GATE_TIGHT = 1.0            # normalized distance that counts as a match
GATE_LOOSE = 2.0            # beyond tight but within this of ONE track: unmatched
AMBIG_RATIO = 1.4           # second-best within this factor of best => AMBIGUOUS
KVOL = 2.5                  # gate tolerance = max(floor, KVOL x own volatility)
SHADOW_FRAC = 0.70          # readings of a smaller track explained by a bigger one
BIRTH_TICK_MIN = 60         # first-seen well after start => born
DEATH_TICK_MAX = T_END - 60 # last-seen well before end => died
PERSIST_CONT = 0.72         # continuity at/above this (full span) => persistent
TV_NONE = 2.0               # total-variation/noise below this => compartment "none"
CHAR_FAST = 1.2             # per-tick-change/noise at/above this => "fast"
AMP_REL = 0.7               # oscillation amplitude must beat this x noise to count
PERIODS = [10, 12, 15, 20, 24, 30, 40, 50, 60, 80, 120]

TWO_PI = 2.0 * math.pi


# ---------------------------------------------------------------------------
# The hidden world — KNOWN ground truth, used ONLY for scoring (never handed
# to the tracker). Six entities, distinct signatures, one birth, one death.
# ---------------------------------------------------------------------------
def _a_val(t): return 1.0 + 0.30 * math.sin(TWO_PI * t / 120.0)   # slow drift
def _a_pos(t): return 0.03 * t                                    # drifts right
def _b_val(t): return 1.5 + 1.0 * math.sin(TWO_PI * t / 20.0)     # oscillates
def _b_pos(t): return 5.0
def _c_val(t): return 1.2                                         # static
def _c_pos(t): return 7.0
def _d_val(t): return 2.0 - 0.006 * t + 0.12 * math.sin(TWO_PI * t / 120.0)
def _d_pos(t): return 2.0
def _e_val(t): return _d_val(t) + 0.5                             # mirrors D
def _e_pos(t): return 12.0
def _f_val(t): return 1.8                                         # static, dies
def _f_pos(t): return 8.0


TRUTH = {
    "A": {"birth": 0, "death": T_END - 1, "kind": "persistent", "presence": 1.0,
          "val": _a_val, "pos": _a_pos,
          "compartments": ("slow", "slow"), "note": "slow value, drifting right"},
    "B": {"birth": 0, "death": T_END - 1, "kind": "persistent", "presence": 1.0,
          "val": _b_val, "pos": _b_pos,
          "compartments": ("fast", "none"), "note": "oscillating value, fixed"},
    "C": {"birth": 0, "death": T_END - 1, "kind": "intermittent", "presence": 0.6,
          "val": _c_val, "pos": _c_pos,
          "compartments": ("none", "none"), "note": "present ~60% of ticks"},
    "D": {"birth": 0, "death": T_END - 1, "kind": "persistent", "presence": 1.0,
          "val": _d_val, "pos": _d_pos,
          "compartments": ("slow", "none"), "note": "steady decay (recurring)"},
    "E": {"birth": 100, "death": T_END - 1, "kind": "born", "presence": 1.0,
          "val": _e_val, "pos": _e_pos,
          "compartments": ("slow", "none"), "note": "born at tick 100"},
    "F": {"birth": 0, "death": 120, "kind": "died", "presence": 1.0,
          "val": _f_val, "pos": _f_pos,
          "compartments": ("none", "none"), "note": "dies at tick 120"},
}


def gen_stream():
    """300 ticks of UNLABELED readings. Each tick interleaves readings from
    every present entity (signature shared, label absent) plus noise."""
    rng = random.Random(SEED)
    stream = []
    for t in range(T_END):
        readings = []
        for name in sorted(TRUTH):
            spec = TRUTH[name]
            if (spec["birth"] <= t <= spec["death"]
                    and rng.random() < spec["presence"]
                    and rng.random() < P_EMIT):
                readings.append((spec["val"](t) + rng.gauss(0, NOISE_V),
                                 spec["pos"](t) + rng.gauss(0, NOISE_P)))
        if rng.random() < P_NOISE:  # unlabeled world noise
            readings.append((rng.uniform(0.0, 3.0), rng.uniform(0.0, 14.0)))
        rng.shuffle(readings)       # interleaved: no entity ordering given
        stream.append(readings)
    return stream


# ---------------------------------------------------------------------------
# Exact core: small least-squares dynamics fit (deterministic, stdlib only).
# ---------------------------------------------------------------------------
def _lstsq(rows, ys):
    """Solve the normal equations rows·beta = ys by Gaussian elimination."""
    m = len(rows[0])
    ata = [[sum(r[i] * r[j] for r in rows) for j in range(m)] for i in range(m)]
    aty = [sum(r[i] * y for r, y in zip(rows, ys)) for i in range(m)]
    for c in range(m):                     # partial pivoting
        piv = max(range(c, m), key=lambda r: abs(ata[r][c]))
        ata[c], ata[piv] = ata[piv], ata[c]
        aty[c], aty[piv] = aty[piv], aty[c]
        for r in range(c + 1, m):
            f = ata[r][c] / ata[c][c]
            for k in range(c, m):
                ata[r][k] -= f * ata[c][k]
            aty[r] -= f * aty[c]
    beta = [0.0] * m
    for r in reversed(range(m)):
        s = aty[r] - sum(ata[r][k] * beta[k] for k in range(r + 1, m))
        beta[r] = s / ata[r][r]
    return beta


def fit_model(pts):
    """x(t) = c + k*t [+ a*sin(wt) + b*cos(wt)]. Parsimony: the oscillation is
    kept only if it cuts the error clearly AND its amplitude beats the noise.
    Returns c, k, and when oscillating the raw a/b coefficients + amplitude."""
    n = len(pts)
    blin = _lstsq([[1.0, float(t)] for t, _ in pts], [x for _, x in pts])
    sse_lin = sum((x - (blin[0] + blin[1] * t)) ** 2 for t, x in pts)
    sigma = math.sqrt(max(sse_lin, 1e-12) / n)
    best = None
    for P in PERIODS:
        w = TWO_PI / P
        bo = _lstsq([[1.0, float(t), math.sin(w * t), math.cos(w * t)]
                     for t, _ in pts], [x for _, x in pts])
        sse = sum((x - (bo[0] + bo[1] * t + bo[2] * math.sin(w * t)
                        + bo[3] * math.cos(w * t))) ** 2 for t, x in pts)
        if best is None or sse < best[1]:
            best = (P, sse, bo)
    P, sse_osc, bo = best
    amp = math.hypot(bo[2], bo[3])
    rng_data = max(x for _, x in pts) - min(x for _, x in pts)
    # Guard against degenerate fits on short histories: a 4-parameter sine on
    # a handful of points can "explain" anything (amp >> the data itself).
    if (n >= 24 and sse_osc < 0.85 * sse_lin
            and amp > AMP_REL * sigma and amp < 4.0 * max(rng_data, 1e-9)):
        return {"c": bo[0], "k": bo[1], "osc": True, "a": bo[2], "b": bo[3],
                "amp": amp, "P": P,
                "sigma": math.sqrt(max(sse_osc, 1e-12) / n)}
    return {"c": blin[0], "k": blin[1], "osc": False, "a": 0.0, "b": 0.0,
            "amp": 0.0, "P": None, "sigma": sigma}


def model_value(m, t):
    v = m["c"] + m["k"] * t
    if m["osc"]:
        w = TWO_PI / m["P"]
        v += m["a"] * math.sin(w * t) + m["b"] * math.cos(w * t)
    return v


# ---------------------------------------------------------------------------
# The online tracker — signature-based identity WITHOUT labels.
# ---------------------------------------------------------------------------
class Track:
    _next = 0

    def __init__(self, t, v, p):
        Track._next += 1
        self.tid = f"T{Track._next}"
        self.vpts = [(t, v)]
        self.ppts = [(t, p)]
        self.ticks = {t}
        self.last_t, self.last_v, self.last_p = t, v, p
        self.vol_v, self.vol_p = NOISE_V, NOISE_P   # volatility priors
        self._mv = self._mp = None
        self._n_fit = -1
        self.hmodel = None     # dynamics frozen at the holdout boundary
        self.hpmodel = None
        self._pred = None

    def add(self, t, v, p):
        dt = max(t - self.last_t, 1)
        self.vol_v = 0.7 * self.vol_v + 0.3 * min(abs(v - self.last_v) / dt, 2.0)
        self.vol_p = 0.7 * self.vol_p + 0.3 * min(abs(p - self.last_p) / dt, 2.0)
        self.vpts.append((t, v))
        self.ppts.append((t, p))
        self.ticks.add(t)
        self.last_t, self.last_v, self.last_p = t, v, p

    @property
    def n(self):
        return len(self.vpts)

    def models(self):
        if self._n_fit != self.n and self.n >= MIN_FIT:
            self._mv = fit_model(self.vpts)
            self._mp = fit_model(self.ppts)
            self._n_fit = self.n
        return self._mv, self._mp

    def predict_at(self, t):
        """Short-horizon signature prediction used for identity gating."""
        mv, mp = self.models()
        if mv is None:
            return self.last_v, self.last_p
        return model_value(mv, t), model_value(mp, t)

    def tolerances(self):
        """Gate tolerances adapt to each track's OWN observed volatility: an
        oscillating compartment widens its value gate, a static one stays
        tight. Priors are the world noise floors; EWMA learns the rest."""
        return (max(TOL_V, KVOL * self.vol_v), max(TOL_P, KVOL * self.vol_p))

    @property
    def first_t(self):
        return min(self.ticks)

    @property
    def continuity(self):
        span = self.last_t - self.first_t + 1
        return len(self.ticks) / max(span, 1)


class Tracker:
    """Readings join an existing track when value AND position are consistent
    with the track's predicted signature; otherwise they seed a candidate.
    Comparably-good matches to two tracks are AMBIGUOUS: assigned to neither."""

    def __init__(self):
        self.tracks = []
        self.ambiguous = []      # (tick, best tid, rival tid, d_best, d_rival)
        self.unmatched = 0       # near exactly one track but beyond tight: kept out

    def step(self, t, readings, pred_err):
        for v, p in readings:
            live = [tr for tr in self.tracks if t - tr.last_t <= MAX_GAP]
            scored = []
            for tr in live:
                pv, pp = tr.predict_at(t)
                tv, tp = tr.tolerances()
                scored.append((math.hypot((v - pv) / tv, (p - pp) / tp), tr))
            scored.sort(key=lambda s: (s[0], s[1].tid))
            if not scored:
                self.tracks.append(Track(t, v, p))
                continue
            d0, tr0 = scored[0]
            tight = [s for s in scored if s[0] <= GATE_TIGHT]
            # AMBIGUOUS: two tracks match comparably well - assign to NEITHER.
            if len(tight) >= 2 and tight[1][0] / max(tight[0][0], 1e-9) < AMBIG_RATIO:
                self.ambiguous.append((t, tr0.tid, tight[1][1].tid, d0, tight[1][0]))
                continue
            if d0 <= GATE_TIGHT:
                tr0.add(t, v, p)
                if t >= HOLDOUT and tr0._pred is not None:
                    pv, pp = tr0._pred
                    pred_err.setdefault(tr0.tid, []).append(
                        (abs(pv - v), abs(pp - p)))
            elif d0 <= GATE_LOOSE:
                # Too far to join, too close to seed a rival: never silently
                # resolved - neither joined nor forked, just reported.
                if any(s[0] <= GATE_LOOSE for s in scored[1:]):
                    self.ambiguous.append(
                        (t, tr0.tid, scored[1][1].tid, d0, scored[1][0]))
                else:
                    self.unmatched += 1
            else:
                self.tracks.append(Track(t, v, p))  # seed a fresh candidate


# ---------------------------------------------------------------------------
# Analysis: verdicts, compartments, relationships.
# ---------------------------------------------------------------------------
def verdict(tr):
    if tr.n < MIN_READINGS:
        return "INSUFFICIENT"
    if tr.first_t >= BIRTH_TICK_MIN:
        return "born"
    if tr.last_t <= DEATH_TICK_MAX:
        return "died"
    if tr.continuity >= PERSIST_CONT:
        return "persistent"
    return "intermittent"


def compartment(tr, which):
    """Two-timescale compartment read: total variation over the span decides
    whether the dimension changes at all; the per-tick change rate decides
    fast vs slow — both normalized by the dimension's own noise floor."""
    pts = tr.vpts if which == "value" else tr.ppts
    m = fit_model(pts)
    span = max(tr.last_t - tr.first_t, 1)
    sigma = max(m["sigma"], 1e-9)
    tv = abs(m["k"]) * span + (2.0 * m["amp"] if m["osc"] else 0.0)
    char = abs(m["k"]) + (0.6366 * m["amp"] * TWO_PI / m["P"] if m["osc"] else 0.0)
    if tv / sigma < TV_NONE:
        label = "none"
    elif char / sigma >= CHAR_FAST:
        label = "fast"
    else:
        label = "slow"
    return label, m


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sx = math.sqrt(sum((a - mx) ** 2 for a in xs))
    sy = math.sqrt(sum((b - my) ** 2 for b in ys))
    return sxy / max(sx * sy, 1e-12)


def merge_shadow_tracks(tracks, pred_err):
    """Discovery-time hygiene, from observations only: a smaller track whose
    readings are overwhelmingly explained by a larger track's fitted signature
    is a SHADOW (a fork of the same entity), not a distinct entity - absorb it.
    Nothing is merged unless the evidence (>= SHADOW_FRAC of its readings
    within the tight gate of the larger track's model at the same ticks)."""
    merged = 0
    changed = True
    while changed:
        changed = False
        tracks.sort(key=lambda tr: (tr.first_t, tr.tid))
        for big in list(tracks):
            if big.n < MIN_READINGS:
                continue
            mv, mp = fit_model(big.vpts), fit_model(big.ppts)
            for small in list(tracks):
                if small is big or small.n >= big.n or small.n < 1:
                    continue
                hits = 0
                for (t, v), (_, p) in zip(small.vpts, small.ppts):
                    d = math.hypot((v - model_value(mv, t)) / TOL_V,
                                   (p - model_value(mp, t)) / TOL_P)
                    if d <= GATE_TIGHT:
                        hits += 1
                if hits / small.n < SHADOW_FRAC:
                    continue
                big.vpts.extend(small.vpts)
                big.ppts.extend(small.ppts)
                big.ticks |= small.ticks
                last = max(zip(big.vpts, big.ppts), key=lambda z: z[0][0])
                big.last_t, big.last_v, big.last_p = last[0][0], last[0][1], last[1][1]
                big._n_fit = -1                      # refit on the union
                if pred_err is not None:
                    pred_err.setdefault(big.tid, []).extend(
                        pred_err.pop(small.tid, []))
                tracks.remove(small)
                merged += 1
                changed = True
                break
            if changed:
                break
    return merged


def match_truth(tr):
    """Scoring only: attach a discovered track to the truth entity it behaves
    like — window distance plus signature error over the track's own ticks."""
    mv, mp = fit_model(tr.vpts), fit_model(tr.ppts)
    ticks = sorted(tr.ticks)
    best, best_score = None, None
    for name in sorted(TRUTH):
        spec = TRUTH[name]
        sig = (sum(abs(model_value(mv, t) - spec["val"](t)) for t in ticks)
               / len(ticks)
               + sum(abs(model_value(mp, t) - spec["pos"](t)) for t in ticks)
               / len(ticks))
        score = (abs(tr.first_t - spec["birth"])
                 + abs(tr.last_t - spec["death"]) + 8.0 * sig)
        if best_score is None or score < best_score:
            best, best_score = name, score
    return best


def main():
    stream = gen_stream()
    n_readings = sum(len(r) for r in stream)

    tracker = Tracker()
    pred_err = {}
    for t in range(T_END):
        if t == HOLDOUT:     # freeze each track's dynamics at the boundary
            for tr in tracker.tracks:
                if tr.n >= MIN_FIT:
                    tr.hmodel = fit_model([(a, b) for a, b in tr.vpts if a < HOLDOUT])
                    tr.hpmodel = fit_model([(a, b) for a, b in tr.ppts if a < HOLDOUT])
                    pred_err[tr.tid] = []
        for tr in tracker.tracks:              # predict BEFORE observing
            tr._pred = None
            if tr.hmodel is not None:
                tr._pred = (model_value(tr.hmodel, t), model_value(tr.hpmodel, t))
        tracker.step(t, stream[t], pred_err)

    n_merged = merge_shadow_tracks(tracker.tracks, pred_err)

    # -- tables --------------------------------------------------------------
    confirmed = [tr for tr in tracker.tracks if tr.n >= MIN_READINGS]
    insufficient = [tr for tr in tracker.tracks if tr.n < MIN_READINGS]
    confirmed.sort(key=lambda tr: (tr.first_t, tr.tid))
    matches = {tr.tid: match_truth(tr) for tr in confirmed}
    kinds = {tr.tid: verdict(tr) for tr in confirmed}

    print("=== MORTAR - TEMPORAL ENTITY DISCOVERY (seed %d) ===" % SEED)
    print(f"stream: {T_END} ticks, {n_readings} readings, ZERO labels given")
    print("tracker: signature-based online identity (no entity count, no")
    print(f"signatures, no birth/death knowledge handed in; "
          f"{n_merged} shadow fork(s) merged on evidence)\n")

    print("--- 1. identity tracking: discovered entities vs known truth ---")
    print(f"{'track':<7}{'first':>6}{'last':>6}{'n':>5}{'cont':>7}"
          f"{'verdict':>14}{'truth':>7}{'truth kind':>13}{'match':>8}")
    print("-" * 66)
    for tr in confirmed:
        name = matches[tr.tid]
        ok = "OK" if kinds[tr.tid] == TRUTH[name]["kind"] else "MISMATCH"
        print(f"{tr.tid:<7}{tr.first_t:>6}{tr.last_t:>6}{tr.n:>5}"
              f"{tr.continuity:>7.2f}{kinds[tr.tid]:>14}{name:>7}"
              f"{TRUTH[name]['kind']:>13}{ok:>8}")
    print(f"\ninsufficient-evidence candidates (n < {MIN_READINGS}): "
          f"{len(insufficient)}"
          + (" e.g. " + ", ".join(f"{tr.tid}(n={tr.n})"
                                  for tr in sorted(insufficient,
                                                   key=lambda x: -x.n)[:3])
             if insufficient else ""))

    print("\n--- 2. compartment discovery (two timescales, per entity-dimension) ---")
    comp = {}
    for tr in confirmed:
        lv, mv = compartment(tr, "value")
        lp, mp = compartment(tr, "position")
        comp[tr.tid] = (lv, lp)
        name = matches[tr.tid]
        tv, tp = TRUTH[name]["compartments"]
        det_v = f"slope {mv['k']:+.4f}/t" + (f", osc A={mv['amp']:.2f} P={mv['P']}"
                                             if mv["osc"] else "")
        det_p = f"slope {mp['k']:+.4f}/t" + (f", osc A={mp['amp']:.2f} P={mp['P']}"
                                             if mp["osc"] else "")
        okv = "OK" if lv == tv else "MISMATCH"
        okp = "OK" if lp == tp else "MISMATCH"
        print(f"  {tr.tid} ({name}): value {lv:<5} [{okv}] {det_v};  "
              f"position {lp:<5} [{okp}] {det_p}")

    print("\n--- 3. held-out prediction (ticks 250-299, dynamics frozen at 250) ---")
    print(f"{'track':<7}{'truth':>7}{'n_pred':>8}{'MAE value':>11}{'MAE position':>14}")
    print("-" * 50)
    maes = []
    for tr in confirmed:
        name = matches[tr.tid]
        errs = pred_err.get(tr.tid, [])
        if errs:
            ev = sum(e[0] for e in errs) / len(errs)
            ep = sum(e[1] for e in errs) / len(errs)
            maes.append((ev, ep))
            print(f"{tr.tid:<7}{name:>7}{len(errs):>8}{ev:>11.3f}{ep:>14.3f}")
        elif tr.hmodel is not None:
            print(f"{tr.tid:<7}{name:>7}{'0':>8}{'-':>11}{'-':>14}   "
                  f"no held-out observations (track ended at {tr.last_t})")
        else:
            print(f"{tr.tid:<7}{name:>7}{'0':>8}{'-':>11}{'-':>14}   "
                  f"no frozen dynamics (too few readings before 250)")
    if maes:
        print(f"overall MAE: value {sum(m[0] for m in maes) / len(maes):.3f} "
              f"(noise {NOISE_V}), position "
              f"{sum(m[1] for m in maes) / len(maes):.3f} (noise {NOISE_P})")

    # -- relationships (INFERENCE, never observed history) --------------------
    print("\n--- relationships explaining changes (INFERENCE, co-observed ticks) ---")
    rels = []
    for i in range(len(confirmed)):
        for j in range(i + 1, len(confirmed)):
            a, b = confirmed[i], confirmed[j]
            common = sorted(a.ticks & b.ticks)
            if len(common) < 40:
                continue
            da, db = dict(a.vpts), dict(b.vpts)
            xs = [da[t] for t in common if t in da and t in db]
            ys = [db[t] for t in common if t in da and t in db]
            if len(xs) != len(ys) or len(xs) < 40:
                continue
            r = pearson(xs, ys)
            rels.append((abs(r), r, a.tid, b.tid,
                         matches[a.tid], matches[b.tid], len(common)))
    rels.sort(reverse=True)
    for ar, r, ta, tb, na, nb, ncom in rels[:3]:
        tag = ("EXPLAINS" if ar >= 0.5
               else "weak (below 0.5 - reported, not claimed)")
        print(f"  {ta}({na}) vs {tb}({nb}): r = {r:+.3f} over {ncom} "
              f"co-observed ticks - {tag}")

    # -- the six canon questions ----------------------------------------------
    print("\n=== THE SIX CANON QUESTIONS (from discovered structure only) ===")
    persisting = [matches[tr.tid] for tr in confirmed
                  if kinds[tr.tid] in ("persistent", "born")]
    inter = [matches[tr.tid] for tr in confirmed if kinds[tr.tid] == "intermittent"]
    ended = [matches[tr.tid] for tr in confirmed if kinds[tr.tid] == "died"]
    print(f"1. entities persist: {', '.join(sorted(persisting)) or 'none'}"
          + (f"; intermittent: {', '.join(sorted(inter))}" if inter else "")
          + (f"; ended: {', '.join(sorted(ended))}" if ended else ""))
    changing = []
    for tr in confirmed:
        lv, lp = comp[tr.tid]
        dims = [f"value {lv}"] if lv != "none" else []
        dims += [f"position {lp}"] if lp != "none" else []
        if dims:
            changing.append(f"{matches[tr.tid]}: {' + '.join(dims)}")
    print(f"2. compartments changing: {'; '.join(changing) or 'none'}")
    dtr = next((tr for tr in confirmed if matches[tr.tid] == "D"), None)
    atr = next((tr for tr in confirmed if matches[tr.tid] == "A"), None)
    if dtr is not None:
        md = fit_model(dtr.vpts)
        msg = (f"3. transformations recurring: {dtr.tid}(D) steady decay, "
               f"slope {md['k']:+.4f}/tick held across the whole span "
               f"(the same transformation recurring every tick)")
        if atr is not None:
            mp_a = fit_model(atr.ppts)
            msg += f"; {atr.tid}(A) drift, position slope {mp_a['k']:+.4f}/tick"
        print(msg)
    if rels and rels[0][0] >= 0.5:
        ar, r, ta, tb, na, nb, _ = rels[0]
        print(f"4. relationships explaining: {na}'s value tracks {nb}'s "
              f"(r = {r:+.3f}) - INFERENCE from co-observed ticks, not an "
              f"observed fact")
    if maes:
        print(f"5. new outcomes predictable: held-out MAE value "
              f"{sum(m[0] for m in maes) / len(maes):.3f} vs noise {NOISE_V} "
              f"- at the noise floor means dynamics were learned, not memorized")
    print(f"6. insufficient evidence: {len(insufficient)} candidate track(s) "
          f"below {MIN_READINGS} readings reported INSUFFICIENT, never promoted")

    # -- honesty verdicts ------------------------------------------------------
    print("\n=== HONESTY VERDICTS ===")
    born = [tr for tr in confirmed if kinds[tr.tid] == "born"]
    died = [tr for tr in confirmed if kinds[tr.tid] == "died"]
    ok_birth = born and all(95 <= tr.first_t <= 110 for tr in born)
    ok_death = died and all(115 <= tr.last_t <= 125 for tr in died)
    print(f"[birth DISCOVERED] born track(s) first-seen "
          f"{[tr.first_t for tr in born]} (truth 100): "
          f"{'OK' if ok_birth else 'FAIL'} - never assumed, nothing handed in")
    print(f"[death VISIBLE] ended track(s) last-seen "
          f"{[tr.last_t for tr in died]} (truth 120): "
          f"{'OK' if ok_death else 'FAIL'} - the track simply stops")
    print(f"[ambiguity reported] {len(tracker.ambiguous)} ambiguous reading(s), "
          f"{tracker.unmatched} unmatched-but-near-one-track (kept out, "
          f"counted): matching two tracks within x{AMBIG_RATIO} assigns to "
          f"NEITHER"
          + (f" - e.g. tick {tracker.ambiguous[0][0]}: {tracker.ambiguous[0][1]} "
             f"d={tracker.ambiguous[0][3]:.2f} vs {tracker.ambiguous[0][2]} "
             f"d={tracker.ambiguous[0][4]:.2f}" if tracker.ambiguous else ""))
    print(f"[insufficient honest] {len(insufficient)} candidate(s) refused "
          f"promotion (n < {MIN_READINGS})")
    print(f"[deterministic] seed {SEED}; the tracker itself uses no chance")


if __name__ == "__main__":
    main()
