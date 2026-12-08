"""MORTAR organs — Phase 3. Synthetic system-identification validation.

THE AION CONTRACT (neurion.py's law, generalized): validation is against a
synthetic world with KNOWN latent structure — held-out truth, never self-graded.
The evaluator supplies the truth; the discovery engine only ever sees the
observation series (u, y) and must earn its compartments.

THE MODEL CLASS (evaluator-supplied, first-order per the spec):
    dx_i/dt = (u - x_i) / tau_i        (diagonal A to start — couplings stay
    y      = sum_i g_i x_i + c + eps    sparse/off for the later Ax + Bu step)
Discretized exactly for sample-and-hold input at uniform dt=1:
    x_i[j] = a_i x_i[j-1] + (1 - a_i) u[j],  a_i = exp(-dt/tau_i)
so each candidate compartment's basis is COMPUTED and the observation is LINEAR
in the gains + intercept. The deterministic search, per candidate k = 1..8:
  1. best tau-grid subset — exhaustive for k <= 3 (a full Gram matrix makes
     any subset's OLS a cheap submatrix solve), greedy + swap-to-convergence
     local search for k >= 4 (two deterministic starts);
  2. continuous ladder refinement of the k chosen taus (coordinate descent
     with cached-Gram trial fits) — the BIC curve scores REFINED candidates,
     so no candidate wins by absorbing grid mismatch;
  3. BIC = -2 logL + p ln(N) on the 70% train segment (p = 2k+2), held-out
     prediction error on the last 30%.
STABILITY: the whole pipeline reruns on 3 observation subsamples (even, odd,
first-80%); the BIC argmin must agree, and each compartment's tau must be
recovered within a 2.5x factor in >= 2 of 3 refits.
No RNG in the identification path; RNG only in the seeded synthetic generator.

SELECTION: lowest BIC wins; then each compartment must pass the 5-criteria
canon before it counts as DISCOVERED:
  1 independently measurable  - its tau is separated from every other retained
                                tau by >= TAU_RES (3x): with shared input u,
                                compartments closer than the resolution limit
                                are ONE dimension measured twice -> MERGED into
                                the stronger (corr >= 0.99 is a backstop trigger)
  2 repeatedly observable     - amplitude >= 5% of max|y| and active in >= 10
                                samples of the window
  3 useful for prediction     - removing it worsens HELD-OUT error (>= 1%)
  4 stable                    - tau agreement across subsample refits >= 2/3
  5 traceable                 - carries its evidence refs (>= 3, attached by
                                construction here)

Run: python discovery_validate.py   (acceptance table T1-T7 + honesty report;
                                     deterministic, exit 0)
"""
import itertools
import math
import random
import sys
from pathlib import Path

from organs import (
    NodeOrganism, Compartment, OrganismStore,
    MIN_OBSERVATIONS_FOR_DISCOVERY, MODEL_VERSION,
)

# ---------------------------------------------------------------------------
# Constants (fixed, deterministic — thresholds are evaluator-supplied, declared
# in the honesty report)
# ---------------------------------------------------------------------------
SEED = 11
DT = 1.0
K_MAX = 8
TRAIN_FRAC = 0.70
GRID_N = 26
GRID_LO, GRID_HI = 0.15, 400.0
TAU_GRID = None          # built once below (log-spaced GRID_LO..GRID_HI)

TAU_RES = 3.0            # canon 1: tau-resolution factor (merge trigger)
CORR_MERGE = 0.99        # canon 1 backstop: near-exact duplicate bases merge
AMP_REL_FLOOR = 0.05     # canon 2: amplitude floor relative to max|y|
ACTIVE_MIN = 10          # canon 2: minimum active samples in the window
USEFUL_MARGIN = 1.01     # canon 3: held-out error must worsen >= 1% without it
STABLE_TAU_FACTOR = 2.5  # canon 4: tau recovered within this factor, >= 2/3
MIN_EVIDENCE = 3         # canon 5: evidence refs required
VAR_FLOOR = 1e-12        # MLE variance floor (sigma = 0 worlds)

_LADDER_COARSE = (0.5, 0.65, 0.8, 0.9, 1.1, 1.25, 1.5, 2.0)
_LADDER_FINE = (0.9, 0.95, 0.98, 1.02, 1.05, 1.1)
_REFINE_ROUNDS = (("coarse", _LADDER_COARSE), ("coarse", _LADDER_COARSE),
                  ("fine", _LADDER_FINE), ("fine", _LADDER_FINE))


def _build_grid():
    step = (GRID_HI / GRID_LO) ** (1.0 / (GRID_N - 1))
    return [GRID_LO * step ** i for i in range(GRID_N)]


TAU_GRID = _build_grid()

FAILS = []


def check(label, cond, detail=""):
    FAILS.append((label, bool(cond)))
    print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))


# ---------------------------------------------------------------------------
# Synthetic world — the EVALUATOR side (known truth by construction, seeded)
# ---------------------------------------------------------------------------
def excitation(segments, n):
    """Deterministic input schedule: (length, level) segments, truncated or
    rest-padded to exactly n samples."""
    u = []
    for length, level in segments:
        u.extend([float(level)] * length)
    if len(u) >= n:
        return u[:n]
    return u + [0.0] * (n - len(u))


LEVELS = (0.25, 0.7, 1.2, 1.8, -0.6)


def rich_input(n, seed=5):
    """Amplitude-rich driving signal: seeded run-lengths and levels, including
    long runs so slow compartments are actually excited. A rich spectrum is
    what lets same-input compartments separate at all (a periodic step train
    leaves every low-pass of u nearly collinear)."""
    rng = random.Random(seed)
    u = []
    while len(u) < n:
        run = (rng.choice([1, 1, 2, 2, 3, 4, 6]) if rng.random() < 0.4
               else rng.choice([2, 4, 6, 9, 13, 18, 25, 40, 60]))
        u.extend([rng.choice(LEVELS)] * min(run, n - len(u)))
    return u[:n]


def pulse_train(n):
    """Isolated 1-sample pulses every 10 samples: fast compartments appear as
    sharp spikes with distinct decay tails; a slow compartment stays genuinely
    sub-noise here (its response to a 1-sample pulse is ~1/tau of unit)."""
    return excitation([(1, 1), (9, 0)] * ((n + 9) // 10), n)


def t5_schedule():
    """T5's two windows: 120 samples of isolated pulses (the slow compartment
    is unresolved there — BIC prefers 2 compartments), then 120 more with
    excitation events of three DIFFERENT lengths (10/20/36) plus a 30-sample
    decay tail: a single plateau leaves the mid and slow responses nearly
    proportional, but comparing events of different lengths separates their
    timescales — the 'new information' event."""
    w1 = pulse_train(120)
    w2 = excitation([(2, 1), (8, 0), (10, 1), (8, 0), (20, 1), (6, 0),
                     (36, 1), (30, 0)], 120)
    return (w1 + w2)[:240]


def s240_schedule():
    """Pulse + plateau mix that sums to exactly 240 (plateaus excite the mid
    and slow timescales; the 30-sample tail gives decay room)."""
    return excitation([(2, 1), (8, 0)] * 3 + [(50, 1), (28, 0)]
                      + [(2, 1), (8, 0)] * 2 + [(30, 1), (20, 0)]
                      + [(2, 1), (8, 0)] * 2 + [(12, 1), (30, 0)], 240)


def gen_node(node_id, node_kind, taus, gains, intercept, sigma, u, seed):
    """Simulate the known world: y_j = c + sum_i g_i x_i[j] + N(0, sigma^2)."""
    rng = random.Random(seed)
    xs = [basis(u, t) for t in taus]
    y = []
    for j in range(len(u)):
        val = intercept + sum(g * x[j] for g, x in zip(gains, xs))
        y.append(val + rng.gauss(0.0, sigma))
    obs = [{"seq": j + 1, "u": u[j], "y": y[j], "provenance": "synthetic"}
           for j in range(len(u))]
    return {"node_id": node_id, "node_kind": node_kind, "observations": obs,
            "truth": {"taus": list(taus), "gains": list(gains),
                      "intercept": intercept, "sigma": sigma, "n": len(u)}}


# ---------------------------------------------------------------------------
# Identification core (stdlib + math; deterministic)
# ---------------------------------------------------------------------------
def basis(u, tau):
    """Exact discrete response of dx/dt = (u - x)/tau to sample-and-hold u,
    starting at rest. One column of the candidate design matrix."""
    a = math.exp(-DT / tau)
    x, out = 0.0, []
    for uj in u:
        x = a * x + (1.0 - a) * uj
        out.append(x)
    return out


def _solve(A, b):
    """Gauss-Jordan with partial pivoting; None if (near-)singular.
    The pivot-spectrum check is the honesty guard: near-duplicate tau columns
    (a fast pair both collapsing onto pass-through) produce catastrophic-
    cancellation fits with astronomically opposing gains — those are numerical
    garbage, not compartments, and must never score."""
    n = len(A)
    M = [row[:] + [bv] for row, bv in zip(A, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            return None
        M[c], M[p] = M[p], M[c]
        piv = M[c][c]
        for r in range(n):
            if r == c:
                continue
            f = M[r][c] / piv
            if f:
                Mrow, Prow = M[r], M[c]
                for k in range(c, n + 1):
                    Mrow[k] -= f * Prow[k]
    pivots = [abs(M[i][i]) for i in range(n)]
    if min(pivots) < 1e-12 or min(pivots) < 1e-9 * max(pivots):
        return None
    beta = [M[i][n] / M[i][i] for i in range(n)]
    if max(abs(v) for v in beta) > 1e8:
        return None                     # degenerate blow-up, not a fit
    return beta


def fit_cols(cols, y, idx):
    """OLS of y on full-timeline columns restricted to idx -> (beta, sse)."""
    sub = [[c[m] for m in idx] for c in cols]
    ysub = [y[m] for m in idx]
    m = len(cols)
    XtX = [[math.sumprod(a, b) for b in sub] for a in sub]
    Xty = [math.sumprod(c, ysub) for c in sub]
    Syy = math.sumprod(ysub, ysub)
    beta = _solve(XtX, Xty)
    if beta is None:
        return None
    sse = Syy - 2.0 * math.sumprod(beta, Xty) \
        + sum(beta[i] * beta[j] * XtX[i][j] for i in range(m) for j in range(m))
    return beta, max(sse, 0.0)


def predict_cols(cols, beta, idx):
    return [sum(b * c[mm] for b, c in zip(beta, cols)) for mm in idx]


class FitContext:
    """Gram precomputation for one fit-index set: ANY grid-subset OLS is then
    a cheap submatrix solve (exhaustive small-k search, swap search)."""

    def __init__(self, u, y, fit_idx, grid_bases):
        cols = list(grid_bases) + [[1.0] * len(u)]     # ones = column GRID_N
        self.sub = [[c[mm] for mm in fit_idx] for c in cols]
        self.ysub = [y[mm] for mm in fit_idx]
        m = len(cols)
        XtX = [[math.sumprod(a, b) for b in self.sub] for a in self.sub]
        self.XtX = XtX
        self.Xty = [math.sumprod(c, self.ysub) for c in self.sub]
        self.Syy = math.sumprod(self.ysub, self.ysub)

    def fit(self, grid_ids):
        """OLS of y on the given grid columns (+ intercept) over fit_idx.
        Returns (beta, sse), beta aligned [gains..., intercept], or None."""
        ids = sorted(set(grid_ids)) + [GRID_N]
        m = len(ids)
        A = [[self.XtX[a][b] for b in ids] for a in ids]
        b = [self.Xty[a] for a in ids]
        beta = _solve(A, b)
        if beta is None:
            return None
        sse = self.Syy - 2.0 * math.sumprod(beta, b) \
            + sum(beta[i] * beta[j] * A[i][j] for i in range(m) for j in range(m))
        return beta, max(sse, 0.0)


class TauRefiner:
    """Coordinate-descent refinement of the chosen taus (one column replaced
    per trial; the retained columns' Gram block is reused, so a trial costs
    one new column's dots + one small solve)."""

    def __init__(self, u, y, fit_idx):
        self.u, self.y = u, y
        self.fit_idx = fit_idx
        self.ysub = [y[mm] for mm in fit_idx]
        self.ones = [1.0] * len(u)
        self.ones_sub = [1.0] * len(fit_idx)

    def _col_sub(self, tau):
        c = basis(self.u, tau)
        return [c[mm] for mm in self.fit_idx]

    def _state(self, taus):
        cols_sub = [self._col_sub(t) for t in taus] + [self.ones_sub]
        m = len(cols_sub)
        XtX = [[math.sumprod(a, b) for b in cols_sub] for a in cols_sub]
        Xty = [math.sumprod(c, self.ysub) for c in cols_sub]
        Syy = math.sumprod(self.ysub, self.ysub)
        beta = _solve(XtX, Xty)
        if beta is None:
            return None
        sse = Syy - 2.0 * math.sumprod(beta, Xty) \
            + sum(beta[i] * beta[j] * XtX[i][j] for i in range(m) for j in range(m))
        return {"taus": list(taus), "cols": cols_sub, "XtX": XtX, "Xty": Xty,
                "Syy": Syy, "sse": max(sse, 0.0)}

    def _trial_sse(self, st, i, tau_new):
        """SSE when column i is replaced by tau_new (others + intercept kept)."""
        cols, XtX, Xty, Syy = st["cols"], st["XtX"], st["Xty"], st["Syy"]
        m = len(cols)
        keep = [j for j in range(m) if j != i]
        c = self._col_sub(tau_new)
        base = [[XtX[a][b] for b in keep] for a in keep]
        row = [math.sumprod(c, cols[j]) for j in keep] + [math.sumprod(c, c)]
        A = [base[j] + [row[j]] for j in range(m - 1)] + [row]
        b = [Xty[j] for j in keep] + [math.sumprod(c, self.ysub)]
        beta = _solve(A, b)
        if beta is None:
            return None
        sse = Syy - 2.0 * math.sumprod(beta, b) \
            + sum(beta[a] * beta[bb] * A[a][bb]
                  for a in range(m) for bb in range(m))
        return max(sse, 0.0)

    def refine(self, taus):
        cur = list(taus)
        if not cur:
            return cur
        st = self._state(cur)
        if st is None:
            return cur
        for _name, ladder in _REFINE_ROUNDS:
            improved = False
            for i in range(len(cur)):
                best = None                    # (sse, tau)
                for r in ladder:
                    t_new = cur[i] * r
                    t_new = min(max(t_new, GRID_LO), GRID_HI)   # declared domain
                    if any(min(t_new / t, t / t_new) > 0.98
                           for j, t in enumerate(cur) if j != i):
                        continue               # would collide with a sibling
                    sse = self._trial_sse(st, i, t_new)
                    if sse is not None and sse < st["sse"] - 1e-12 and \
                            (best is None or sse < best[0] - 1e-15):
                        best = (sse, t_new)
                if best is not None:
                    trial_taus = list(cur)
                    trial_taus[i] = best[1]
                    new_st = self._state(trial_taus)
                    if new_st is None:
                        continue               # singular — keep the old tau
                    cur, st = trial_taus, new_st
                    improved = True
            if not improved:
                break
        return cur


def greedy_select(ctx, k):
    """Deterministic forward selection on the grid (ties keep the lower index)."""
    selected = []
    for _ in range(k):
        best = None
        for gi in range(GRID_N):
            if gi in selected:
                continue
            res = ctx.fit(selected + [gi])
            if res and (best is None or res[1] < best[0] - 1e-15):
                best = (res[1], gi)
        if best is None:
            break
        selected.append(best[1])
    return sorted(selected)


def swap_refine(ctx, selected, max_sweeps=8):
    """Swap-to-convergence local search: per sweep take the best single
    column-for-column swap that strictly lowers training SSE."""
    cur = sorted(set(selected))
    res = ctx.fit(cur)
    if res is None:
        return cur
    cur_sse = res[1]
    for _ in range(max_sweeps):
        best = None
        cur_set = set(cur)
        for pos in range(len(cur)):
            for gi in range(GRID_N):
                if gi in cur_set:
                    continue
                trial = sorted(cur[:pos] + [gi] + cur[pos + 1:])
                res = ctx.fit(trial)
                if res and res[1] < cur_sse - 1e-12 and \
                        (best is None or res[1] < best[0] - 1e-15):
                    best = (res[1], trial)
        if best is None:
            break
        cur, cur_sse = best[1], best[0]
    return cur


def candidate_sets(ctx):
    """Best grid subset per k: exhaustive for k=1..3, two deterministic starts
    (greedy-from-scratch, best-(k-1) extended) + swap-to-convergence for k>=4."""
    out = {}
    for k in (1, 2, 3):
        best = None
        for combo in itertools.combinations(range(GRID_N), k):
            res = ctx.fit(list(combo))
            if res and (best is None or res[1] < best[0] - 1e-15):
                best = (res[1], list(combo))
        out[k] = best[1] if best else None
    for k in range(4, K_MAX + 1):
        starts = [greedy_select(ctx, k)]
        prev = out.get(k - 1)
        if prev:
            ext = list(prev)
            best_add = None
            for gi in range(GRID_N):
                if gi in ext:
                    continue
                res = ctx.fit(ext + [gi])
                if res and (best_add is None or res[1] < best_add[0] - 1e-15):
                    best_add = (res[1], gi)
            if best_add:
                ext.append(best_add[1])
                starts.append(ext)
        best = None
        for st in starts:
            if len(st) < k:
                continue
            ref = swap_refine(ctx, st)
            res = ctx.fit(ref)
            if res and (best is None or res[1] < best[0] - 1e-15):
                best = (res[1], ref)
        out[k] = best[1] if best else None
    return out


def bic_of(sse, n, p):
    """BIC = -2 logL + p ln N, Gaussian logL with MLE variance (floored)."""
    s2 = max(sse / n, VAR_FLOOR)
    logl = -0.5 * n * (math.log(2.0 * math.pi * s2) + 1.0)
    return -2.0 * logl + p * math.log(n)


def _r2(sse, y, idx):
    mu = sum(y[m] for m in idx) / len(idx)
    tss = sum((y[m] - mu) ** 2 for m in idx)
    return 1.0 - sse / tss if tss > 0 else float("nan")


def _split(idx):
    k = int(round(TRAIN_FRAC * len(idx)))
    return idx[:k], idx[k:]


def evaluate_candidates(u, y, fit_idx, test_idx, grid_bases):
    """Candidates k=1..8, scored with REFINED taus (BIC never rewards a
    candidate for absorbing grid mismatch). The family is a MONOTONE CHAIN:
    candidate k always also starts from candidate (k-1)'s refined taus plus
    the best single grid column, so SSE(k) <= SSE(k-1) by construction and the
    BIC curve measures the marginal value of each ADDED compartment.
    Starts per k: the fresh grid search (exhaustive k<=3, greedy+swap k>=4)
    and the chain extension; the better refined fit wins."""
    ctx = FitContext(u, y, fit_idx, grid_bases)
    sets = candidate_sets(ctx)
    refiner = TauRefiner(u, y, fit_idx)
    ones_col = [1.0] * len(u)
    out = []
    prev_taus, prev_sse = None, None
    for k in range(1, K_MAX + 1):
        starts = []
        ids = sets.get(k)
        if ids:
            starts.append([TAU_GRID[gi] for gi in ids])
        if prev_taus:
            best_add = None                    # (sse, tau) — extend the chain
            for gi in range(GRID_N):
                t_new = TAU_GRID[gi]
                if any(min(t_new / t, t / t_new) > 1.02 for t in prev_taus):
                    continue                   # near-duplicate of a chain tau
                res = fit_cols([basis(u, t) for t in prev_taus]
                               + [basis(u, t_new), ones_col], y, fit_idx)
                if res and (best_add is None or res[1] < best_add[0] - 1e-15):
                    best_add = (res[1], t_new)
            if best_add is not None:
                starts.append(list(prev_taus) + [best_add[1]])
        best = None                            # (sse, taus, beta)
        for st_taus in starts:
            taus = refiner.refine(st_taus)
            res = fit_cols([basis(u, t) for t in taus] + [ones_col], y, fit_idx)
            if res and (best is None or res[1] < best[0] - 1e-15):
                best = (res[1], taus, res[0])
        if best is None:
            continue
        sse_train, taus, beta = best
        prev_taus, prev_sse = taus, sse_train
        yhat = predict_cols([basis(u, t) for t in taus] + [ones_col], beta, test_idx)
        sse_test = sum((y[mm] - h) ** 2 for mm, h in zip(test_idx, yhat))
        out.append({"k": k, "taus": taus, "ids": ids, "beta": beta,
                    "sse_train": sse_train, "sse_test": sse_test,
                    "bic": bic_of(sse_train, len(fit_idx), 2 * k + 2),
                    "r2_train": _r2(sse_train, y, fit_idx),
                    "r2_test": _r2(sse_test, y, test_idx)})
    return out


def select_best(candidates):
    """Lowest BIC wins; ties keep the smaller k (candidates arrive k-ascending)."""
    best = None
    for c in candidates:
        if best is None or c["bic"] < best["bic"] - 1e-9:
            best = c
    return best


def subsample_fits(u, y, grid_bases):
    """3 deterministic observation subsamples (even, odd, first-80%). Each
    reruns the full pipeline (search + refine + BIC argmin) on its own 70/30
    split; bases stay on the full timeline (the input record is complete —
    which OBSERVATIONS inform the fit is what varies)."""
    N = len(y)
    subs = {"even": list(range(0, N, 2)), "odd": list(range(1, N, 2)),
            "first80": list(range(0, int(0.8 * N)))}
    out = {}
    for name, idx in subs.items():
        fit_idx, test_idx = _split(idx)
        cands = evaluate_candidates(u, y, fit_idx, test_idx, grid_bases)
        best = select_best(cands)
        out[name] = {"k": None, "taus": []} if best is None else \
            {"k": best["k"], "taus": best["taus"]}
    return out


def _pearson(a, b):
    n = len(a)
    ma = sum(a) / n
    mb = sum(b) / n
    cov = sum((x - ma) * (yv - mb) for x, yv in zip(a, b))
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((yv - mb) ** 2 for yv in b)
    if va <= 0 or vb <= 0:
        return 0.0
    return cov / math.sqrt(va * vb)


# ---------------------------------------------------------------------------
# Canon evaluation (the 5 criteria) on the refined selected model
# ---------------------------------------------------------------------------
def canon_eval(u, y, train_idx, test_idx, taus, subs):
    """Fit the refined best-k model (gains on the train segment only), then:
    redundancy resolution FIRST (criterion 1), then the remaining gates for
    the survivors, measured against survivors only."""
    ones = [1.0] * len(u)
    cols = [basis(u, t) for t in taus] + [ones]
    res = fit_cols(cols, y, train_idx)
    if res is None:
        return None
    beta, sse_train = res
    yhat = predict_cols(cols, beta, test_idx)
    sse_test = sum((y[m] - h) ** 2 for m, h in zip(test_idx, yhat))
    k = len(taus)
    amps = [max(abs(v) for v in c) for c in cols[:-1]]
    y_amp = max(abs(v) for v in y)
    active = [sum(1 for v in c if abs(v) > 0.2 * a) for c, a in zip(cols[:-1], amps)]
    corr = [[1.0 if i == j else abs(_pearson(cols[i], cols[j]))
             for j in range(k)] for i in range(k)]

    # -- criterion 1: redundancy resolution (merge, never both retained) -----
    alive = set(range(k))
    merges = {}
    changed = True
    while changed:
        changed = False
        for a in sorted(alive, key=lambda i: (-amps[i], i)):
            if a not in alive:
                continue
            for b in sorted(alive, key=lambda i: (-amps[i], i)):
                if b == a or b not in alive:
                    continue
                ratio = max(taus[a] / taus[b], taus[b] / taus[a])
                if ratio < TAU_RES or corr[a][b] >= CORR_MERGE:
                    merges[b] = a
                    alive.discard(b)
                    changed = True

    # -- remaining gates for survivors --
    verdicts = []
    for i in range(k):
        base = {"tau": taus[i], "gain": beta[i], "amplitude": amps[i],
                "active_n": active[i],
                "corr_row": [round(c, 4) for c in corr[i]]}
        if i in merges:
            base.update({"merged_into": merges[i], "gates": {"merged": True},
                         "passed": False, "stable_n": 0})
            verdicts.append(base)
            continue
        others = sorted(alive - {i})
        corr_others = max([corr[i][j] for j in others] or [0.0])
        tau_ratios = [max(taus[i] / taus[j], taus[j] / taus[i]) for j in others]
        # canon 3: held-out error without this compartment (survivors only)
        if others:
            r2 = fit_cols([cols[j] for j in others] + [ones], y, train_idx)
            if r2 is not None:
                yhat_wo = predict_cols([cols[j] for j in others] + [ones],
                                       r2[0], test_idx)
                sse_wo = sum((y[m] - h) ** 2 for m, h in zip(test_idx, yhat_wo))
            else:
                sse_wo = None
        else:
            mu = sum(y[m] for m in test_idx) / len(test_idx)
            sse_wo = sum((y[m] - mu) ** 2 for m in test_idx)
        useful = sse_wo is not None and sse_wo > USEFUL_MARGIN * sse_test
        stable_n = 0
        for name in ("even", "odd", "first80"):
            for t2 in subs[name]["taus"]:
                if t2 > 0 and taus[i] > 0 and \
                        max(taus[i] / t2, t2 / taus[i]) < STABLE_TAU_FACTOR:
                    stable_n += 1
                    break
        gates = {
            "independent": (not others) or
                           (min(tau_ratios) >= TAU_RES and corr_others < CORR_MERGE),
            "observable": amps[i] >= AMP_REL_FLOOR * y_amp and active[i] >= ACTIVE_MIN,
            "useful": bool(useful),
            "stable": stable_n >= 2,
            "traceable": True,
        }
        base.update({"corr_max": corr_others,
                     "tau_ratio_min": min(tau_ratios) if tau_ratios else None,
                     "sse_test_without": sse_wo, "stable_n": stable_n,
                     "gates": gates, "passed": all(gates.values())})
        verdicts.append(base)
    return {"beta": beta, "sse_train": sse_train, "sse_test": sse_test,
            "r2_train": _r2(sse_train, y, train_idx),
            "r2_test": _r2(sse_test, y, test_idx),
            "y_amp": y_amp, "verdicts": verdicts, "merges": merges}


# ---------------------------------------------------------------------------
# The discovery engine entry point: observations -> honest result
# ---------------------------------------------------------------------------
def discover(node):
    obs = node["observations"]
    N = len(obs)
    if N < MIN_OBSERVATIONS_FOR_DISCOVERY:
        return {"insufficient": True, "n": N,
                "last_seq": obs[-1]["seq"] if obs else None}
    u = [o["u"] for o in obs]
    y = [o["y"] for o in obs]
    grid_bases = [basis(u, t) for t in TAU_GRID]
    train_idx, test_idx = _split(list(range(N)))
    cands = evaluate_candidates(u, y, train_idx, test_idx, grid_bases)
    best = select_best(cands)
    if best is None:
        return {"insufficient": False, "n": N, "failed": "no solvable candidate",
                "last_seq": obs[-1]["seq"], "candidates": []}
    subs = subsample_fits(u, y, grid_bases)
    k_ranks = [subs[n]["k"] for n in ("even", "odd", "first80")]
    # "similar BIC ranking" across subsamples: the argmin k may drift +-1 on a
    # near-tie, but it must stay within +-1 of the full-series argmin in >= 2
    # of the 3 subsample refits (and never vanish).
    close = sum(1 for kk in k_ranks
                if kk is not None and abs(kk - best["k"]) <= 1)
    stability_ok = close >= 2 and all(kk is not None for kk in k_ranks)
    canon = canon_eval(u, y, train_idx, test_idx, best["taus"], subs)
    return {
        "insufficient": False, "n": N, "last_seq": obs[-1]["seq"],
        "k_selected": best["k"], "bic_curve": {c["k"]: c["bic"] for c in cands},
        "candidates": [{"k": c["k"], "taus": c["taus"], "bic": c["bic"],
                        "r2_test": c["r2_test"]} for c in cands],
        "selected_taus": best["taus"], "taus": best["taus"],
        "canon": canon, "subs": subs, "k_ranks": k_ranks,
        "stability_ok": stability_ok,
        "r2_train": canon["r2_train"], "r2_test": canon["r2_test"],
        "sse_test": canon["sse_test"],
    }


# ---------------------------------------------------------------------------
# The Phase 3 -> Phase 2 bridge: result -> NodeOrganism (+ structural signals)
# ---------------------------------------------------------------------------
def build_organism(result, node, store, prev_org=None):
    """Materialize the discovery result as a NodeOrganism through the Phase 2
    schema: born signals on first put, merge signals for redundant dimensions,
    retired signals for canon failures, honest refresh_status at the end."""
    node_id, kind = node["node_id"], node["node_kind"]
    org = NodeOrganism(node_id, kind, model_version=MODEL_VERSION)
    org.note_observations(result["n"], result["last_seq"])

    if result.get("insufficient"):
        org.refresh_status()                       # honest refusal, 0 compartments
        store.put(org, note=f"N={result['n']} below the discovery floor")
        return org

    verdicts = result["canon"]["verdicts"]
    merges = result["canon"]["merges"]

    # labels: reuse a previous alive compartment's label when its tau matches
    # (identity across re-discovery); fresh labels otherwise (T5).
    labels = [None] * len(verdicts)
    used = set()
    if prev_org is not None:
        for prev in sorted((c for c in prev_org.compartments if c.is_alive),
                           key=lambda c: c.compartment_id):
            best_i, best_r = None, None
            for i, v in enumerate(verdicts):
                if labels[i] is not None or v["tau"] <= 0 or \
                        prev.response_time in (None, 0):
                    continue
                r = max(v["tau"] / prev.response_time,
                        prev.response_time / v["tau"])
                if r < STABLE_TAU_FACTOR and (best_r is None or r < best_r):
                    best_i, best_r = i, r
            if best_i is not None:
                labels[best_i] = prev.label
                used.add(prev.label)
    nxt = 1
    for i in range(len(verdicts)):
        if labels[i] is None:
            while f"c{nxt}" in used:
                nxt += 1
            labels[i] = f"c{nxt}"
            used.add(f"c{nxt}")
            nxt += 1

    # Phase A: every selected compartment is born as a candidate (full trace).
    for i, v in enumerate(verdicts):
        cid = org.make_compartment_id(labels[i])
        ev = [
            f"selected tau {result['selected_taus'][i]:.4g} "
            f"(k={result['k_selected']} of {K_MAX} candidates)",
            f"refined tau {v['tau']:.4g} over N={result['n']} obs "
            f"(seq 1..{result['last_seq']})",
            f"subsample tau agreement {v['stable_n']}/3 (even/odd/first80 refits)",
            f"active in {v['active_n']}/{result['n']} samples, "
            f"amplitude {v['amplitude']:.3g}",
            f"basis corr row {v['corr_row']} (merge backstop {CORR_MERGE})",
        ]
        comp = Compartment(cid, node_id, latent_dimension=1,
                           response_time=v["tau"], state=None,
                           evidence=ev, confidence=round(result["r2_test"], 4),
                           status="candidate")
        org.add_compartment(comp)
    store.put(org, note=f"discovery N={result['n']}")

    # Phase B: redundant dimensions merge (never both retained); canon
    # failures retire; survivors confirm.
    for b, a in sorted(merges.items()):
        store.merge(node_id, org.make_compartment_id(labels[a]),
                    org.make_compartment_id(labels[b]),
                    note=f"redundant dimension: tau ratio "
                         f"{max(verdicts[b]['tau'] / verdicts[a]['tau'], verdicts[a]['tau'] / verdicts[b]['tau']):.2f} "
                         f"< TAU_RES {TAU_RES:g} (corr "
                         f"{verdicts[b]['corr_row'][a]:.3f})")
    for i, v in enumerate(verdicts):
        cid = org.make_compartment_id(labels[i])
        if i in merges:
            continue                                # retired by the merge above
        failed = [g for g, ok in v["gates"].items() if not ok]
        if failed:
            org.retire_compartment(cid, "canon failed: " + ",".join(failed))
        else:
            org.confirm_compartment(
                cid, f"canon passed 5/5; held-out R2 {result['r2_test']:.4f}")
    org.model_confidence = round(result["r2_test"], 4)
    org.refresh_status(uncertain=not result["stability_ok"])
    store.put(org, note="canon applied")
    return org


# ---------------------------------------------------------------------------
# Acceptance table
# ---------------------------------------------------------------------------
def fmt_taus(ts):
    return "[" + ", ".join(f"{t:.3g}" for t in ts) + "]"


def main():
    print("=== MORTAR ORGANS — Phase 3: synthetic discovery validation ===")
    print(f"contract: held-out truth, never self-graded (AION law) | "
          f"seed={SEED} | dt={DT:g} | tau grid {TAU_GRID[0]:g}..{TAU_GRID[-1]:g} "
          f"({GRID_N} pts) | k candidates 1..{K_MAX} | BIC on 70% train, "
          f"held-out last 30%\n")

    store_path = Path(__file__).resolve().parent / "data" / "organism_models.json"
    store_path.unlink(missing_ok=True)     # this validator owns its artifact;
    store = OrganismStore()                # regenerated deterministically per run
    results = {}
    u_rich = rich_input(900, seed=5)

    # ---------------- T1: node-count recovery -------------------------------
    print("--- T1  node-count recovery (true k vs discovered k) ---")
    print(f"{'node':<22}{'kind':<6}{'true k':>7}{'BIC k':>7}{'disc k':>8}"
          f"{'fit taus':<36}{'heldout R2':>11}")
    t1_specs = [
        ("workshop.cell1", "noun", [2.0], [1.0], 101),
        ("garage.tyre_change", "verb", [0.5, 5.0], [1.0, 0.7], 102),
        ("workshop.cell3", "noun", [0.5, 5.0, 50.0], [1.0, 0.8, 0.6], 103),
        ("workshop.cell5", "noun", [0.25, 3.0, 15.0, 60.0, 250.0],
         [1.0, 0.9, 0.8, 0.6, 0.5], 104),
    ]
    t1_recovered = 0
    for node_id, kind, taus, gains, seed in t1_specs:
        node = gen_node(node_id, kind, taus, gains, 0.4, 0.05, u_rich, seed)
        res = discover(node)
        results[node_id] = (node, res)
        org = build_organism(res, node, store)
        disc_k = sum(1 for c in org.compartments if c.status == "confirmed")
        fit = fmt_taus([v["tau"] for v in res["canon"]["verdicts"]])
        print(f"{node_id:<22}{kind:<6}{len(taus):>7}{res['k_selected']:>7}"
              f"{disc_k:>8}{fit:<36}{res['r2_test']:>11.4f}"
              + ("" if res["stability_ok"] else "  [BIC rank unstable]"))
        t1_recovered += disc_k == len(taus)
    check("T1 exact recovery 4/4 (k=1,2,3,5)", t1_recovered == 4,
          f"{t1_recovered}/4")

    # ---------------- T2: model selection (BIC curve) -----------------------
    print("\n--- T2  model selection: BIC per candidate k (workshop.cell3, true k=3) ---")
    _node3, res3 = results["workshop.cell3"]
    curve = res3["bic_curve"]
    for kk in sorted(curve):
        print(f"  k={kk}: BIC = {curve[kk]:9.2f}")
    argmin = min(curve, key=lambda kk: (curve[kk], kk))
    check("T2 BIC minimum at the true k (3)", argmin == 3, f"argmin k={argmin}")

    # ---------------- T3: noise resistance ----------------------------------
    print("\n--- T3  noise resistance (cell3 truth, sigma sweep) ---")
    t3_ok = 0
    for sigma, seed in ((0.0, 201), (0.05, 202), (0.2, 203)):
        node = gen_node(f"workshop.cell3_s{str(sigma).replace('.', '')}", "noun",
                        [0.5, 5.0, 50.0], [1.0, 0.8, 0.6], 0.4, sigma,
                        u_rich, seed)
        res = discover(node)
        org = build_organism(res, node, store)
        disc_k = sum(1 for c in org.compartments if c.status == "confirmed")
        n_merged = len(res["canon"]["merges"])
        print(f"  sigma={sigma:<5} BIC k={res['k_selected']} -> discovered "
              f"k={disc_k} (merges={n_merged}, held-out R2={res['r2_test']:.4f})")
        t3_ok += disc_k == 3
    check("T3 discovery stable across sigma in {0, 0.05, 0.2}", t3_ok == 3,
          f"{t3_ok}/3")

    # ---------------- T4: missing observations ------------------------------
    print("\n--- T4  missing observations (N=10, below the discovery floor) ---")
    thin = gen_node("workshop.thin", "noun", [0.5, 5.0], [1.0, 0.7], 0.4, 0.05,
                    u_rich[:10], 301)
    res4 = discover(thin)
    org4 = build_organism(res4, thin, store)
    print(f"  N={len(thin['observations'])} -> discovery_status="
          f"'{org4.discovery_status}', compartments={org4.compartment_count}, "
          f"structural signals={len(store.chain_of('workshop.thin'))}")
    check("T4 insufficient node: honest refusal, 0 invented compartments",
          org4.discovery_status == "insufficient_evidence"
          and org4.compartment_count == 0
          and len(store.chain_of("workshop.thin")) == 0)

    # ---------------- T5: new information (2 -> 3 compartments) --------------
    print("\n--- T5  new information: a third compartment revealed by new observations ---")
    growth = gen_node("workshop.growth", "noun", [0.5, 5.0, 50.0],
                      [1.0, 0.8, 1.3], 0.4, 0.05, t5_schedule(), 401)
    w1 = {"node_id": growth["node_id"], "node_kind": "noun",
          "observations": growth["observations"][:120], "truth": growth["truth"]}
    res5a = discover(w1)
    org5a = build_organism(res5a, w1, store)
    k_a = sum(1 for c in org5a.compartments if c.status == "confirmed")
    print(f"  window 1 (N=120, pulses only): discovered k={k_a} "
          f"(BIC k={res5a['k_selected']}), taus "
          f"{fmt_taus([v['tau'] for v in res5a['canon']['verdicts']])}")
    res5b = discover(growth)
    org5b = build_organism(res5b, growth, store, prev_org=org5a)
    alive = [c for c in org5b.compartments if c.is_alive]
    prev_ids = {c.compartment_id for c in org5a.compartments if c.is_alive}
    new_ids = {c.compartment_id for c in alive} - prev_ids
    tau3 = min((c.response_time for c in alive if c.compartment_id in new_ids),
               default=None)
    born = [s for _, s in store.chain_of("workshop.growth")
            if s["act"] == "compartment born"]
    print(f"  full series (N=240, plateau arrives): discovered k={len(alive)} "
          f"(BIC k={res5b['k_selected']}), taus "
          f"{fmt_taus([c.response_time for c in alive])}")
    print(f"  identity: {len(prev_ids)} prior compartment id(s) retained "
          f"{sorted(prev_ids)}; born {sorted(new_ids)} with tau="
          f"{tau3:.3g} (truth 50); structural log: "
          f"{[s['act'] for _, s in store.chain_of('workshop.growth')]}")
    check("T5 window 1 = 2 compartments (slow one genuinely invisible)",
          k_a == 2 and org5a.discovery_status == "discovered")
    check("T5 re-discovery proposes the additional compartment",
          len(alive) == 3 and len(new_ids) == 1 and tau3 is not None
          and max(tau3 / 50.0, 50.0 / tau3) < STABLE_TAU_FACTOR
          and len(born) == 3 and org5b.discovery_status == "discovered")

    # ---------------- T6: redundant dimensions ------------------------------
    print("\n--- T6  redundant dimensions: correlated candidates are merged, not both kept ---")
    red = gen_node("workshop.redundant", "noun", [2.0, 4.5], [0.9, 0.7],
                   0.3, 0.05, s240_schedule(), 501)
    res6 = discover(red)
    org6 = build_organism(res6, red, store)
    verdicts6 = res6["canon"]["verdicts"]
    alive6 = [c for c in org6.compartments if c.is_alive]
    merged6 = [s for _, s in store.chain_of("workshop.redundant")
               if s["act"] == "merged"]
    k2 = next((c for c in res6["candidates"] if c["k"] == 2), None)
    print(f"  truth taus [2.0, 4.5] (ratio 2.25 < TAU_RES {TAU_RES:g}); "
          f"BIC selected k={res6['k_selected']} -> {len(verdicts6)} candidates")
    for i, v in enumerate(verdicts6):
        g = v["gates"]
        if "merged_into" in v:
            fate = f"MERGED into the tau={verdicts6[v['merged_into']]['tau']:.3g} holder"
        else:
            fate = "gates " + "".join(
                "1" if g.get(x) else "0" for x in
                ("independent", "observable", "useful", "stable", "traceable"))
        print(f"    candidate {i}: tau={v['tau']:.3g} gain={v['gain']:.3g} "
              f"amp={v['amplitude']:.3g} corr_max={max(v['corr_row']):.4f} "
              f"-> {fate}")
    if k2:
        print(f"    2-comp model held-out R2={k2['r2_test']:.4f} vs merged "
              f"1-comp model {res6['r2_test']:.4f} (redundancy: ~equal)")
    print(f"  retained alive={len(alive6)} (compartment_count="
          f"{org6.compartment_count} incl. merged-away), merged signals="
          f"{len(merged6)}, discovery_status='{org6.discovery_status}'")
    check("T6 the engine does not retain both correlated dimensions",
          len(alive6) == 1 and len(merged6) == 1
          and org6.compartment_count == 2
          and org6.discovery_status == "discovered")

    # ---------------- T7: noun/verb id spaces (schema property) --------------
    print("\n--- T7  noun/verb compartment id spaces never share (schema property) ---")
    rep = store.assert_id_spaces_disjoint()
    try:
        noun_org = store.get("workshop.cell1")
        verb_org = store.get("garage.tyre_change")
        noun_org.add_compartment(Compartment(
            verb_org.make_compartment_id("sneak"), "workshop.cell1"))
        sneak_ok = False
    except ValueError:
        sneak_ok = True
    print(f"  noun ids={len(rep['noun'])}, verb ids={len(rep['verb'])}, "
          f"disjoint={rep['disjoint']}; cross-kind attachment raises: {sneak_ok}")
    check("T7 id spaces structurally disjoint + cross-kind attachment refused",
          rep["disjoint"] and sneak_ok)

    # ---------------- store round-trip (deterministic persistence) -----------
    print("\n--- store round-trip (atomic persistence, deterministic bytes) ---")
    saved = store.to_json()
    store2 = OrganismStore()
    ok_rt = store2.to_json() == saved and \
        set(store2.organisms) == set(store.organisms)
    check("persist -> reload reproduces identical organism + signal state",
          ok_rt, f"{len(store2.organisms)} organisms, "
                 f"{len(store2.signals)} structural signals")
    print(f"  persisted: {store_path.name} "
          f"({store_path.stat().st_size} bytes, regenerated deterministically)")

    # ---------------- honesty report -----------------------------------------
    print("\n=== HONESTY REPORT ===")
    print("genuinely recovered (engine output; truth withheld from the engine):")
    for node_id, _kind, taus, _g, _s in t1_specs:
        _n, res = results[node_id]
        print(f"  {node_id:<22} true taus {fmt_taus(taus):<34} -> fitted "
              f"{fmt_taus([v['tau'] for v in res['canon']['verdicts']]):<34} "
              f"held-out R2 {res['r2_test']:.4f}")
    print("supplied by the evaluator (NOT discovered):")
    print("  - the model CLASS itself: first-order dx/dt=(u-x)/tau, diagonal A,")
    print("    linear readout, uniform dt=1, Gaussian noise — discovery searches")
    print("    WITHIN this supplied form, it does not invent the ODE structure")
    print("  - the synthetic excitation u(t) (rich seeded amplitude ladder,")
    print("    pulse/plateau schedules) and the true tau/gain/intercept values")
    print("  - every threshold: TAU_RES 3.0 (resolution — with shared input u,")
    print("    raw basis correlation runs ~0.95+ even for genuinely distinct")
    print("    compartments, so timescale resolution is the meaningful")
    print("    independence measure), corr backstop 0.99, amplitude 5%,")
    print("    useful 1%, tau-stability 2.5x @ 2/3, evidence >= 3, BIC p=2k+2")
    print("remains uncertain:")
    print("  - compartment SEMANTICS: no labels assigned — interpretation is a")
    print("    separate provenance class (teacher.py pass, a later phase)")
    print("  - tau precision is ladder-refinement limited (~1-5%), not exact")
    print("  - at sigma=0 BIC itself over-selects (the tau-refinement residual")
    print("    is fittable); the canon layer absorbs it — reported per test")
    print("  - real sensor-lane data untested (synthetic only); the coupled")
    print("    Ax+Bu form (off-diagonal A) is not exercised — diagonal start")

    failed = [lbl for lbl, ok in FAILS if not ok]
    print(f"\n{'ALL TESTS PASS' if not failed else 'FAILURES: ' + '; '.join(failed)}"
          f"  ({sum(1 for _, ok in FAILS if ok)}/{len(FAILS)} checks)")
    sys.exit(0 if not failed else 1)


if __name__ == "__main__":
    main()
