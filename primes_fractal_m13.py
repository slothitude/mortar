"""MORTAR fractal-M13 lane - the owner-directed squaring-chain run.

The owner said: test the squaring-chain fractal, it could be very interesting.
This is PRIMES_DISCOVERY.md section 8, spec'd by the primes lane, now run:
the VALUE-SPACE squaring chain to depth 5 - n_{i+1} = n_i^2 from every rail
prime seed - with M13 rule discovery over the chain set, plus the primes
lane's depth-resolved seed-rate z-drift as the discriminator.

M13 law: a candidate rule must hold at EVERY element of the chain set across
the whole window. One violation disposes it; the disposal is recorded with
the named occurrence. Deterministic, stdlib only, no RNG.

The four candidate rules (PRIMES_DISCOVERY.md section 8):
  (a) rail+ conservation - every square landing sits on rail + (owner T3:
      p^2 = 6 k2 + 1, k2 = 6k^2 +- 2k). Chain depths 2-5 inherit it.
  (b) never-prime - the square of a prime is NEVER prime, every landing,
      every generation (owner section 8 keeps the honest history of this
      test: the first version of it failed as a TEST BUG, "a square is
      composite by construction").
  (c) XOR branch conservation - the sign bit of a composite child of two
      rail primes is the XOR of the parents' sign bits (owner T2 and its
      accumulated-parity corollary: (N) = (a1) XOR ... XOR (am)).
  (d) log-slope - log n_i = 2^i log n_0 exactly (owner section 5: in log
      space the expansion is multiplication by a small integer).
Plus the derived index map k2 = 6k^2 + 2ks fitted from the data and verified
exactly on all elements, and the SEED-RATE Z-DRIFT table at depths 1-5: the
opposite-rail prime rate at each landing against its local density
expectation 3/ln(w), with a partial singular-series correction as a
diagnostic. The twist (owner section 4) is labelled PATTERN by the owner;
this run either promotes it or buries it, per depth.

Cross-references (read-only): the owner's Proof Edition tests (78,496 primes
to 1,000,000, 0 fails) and monad-rh/PROOF.md (chi_1 mod 6 = the XOR sign).

Run: python primes_fractal_m13.py      (~1-2 min; depth-5 MR on ~500-bit n)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from primes_discovery import is_prime as mr_small, build_channels, K, LIMIT

# --- primality over the whole value range ---------------------------------
# mr_small is deterministic for n < 3,215,031,751 (witnesses 2,3,5,7).
# Deeper generations leave that range, so this lane carries its own runner:
# deterministic with 12 witnesses for n < 3.317e24 (Sorenson-Webster),
# strong-probable-prime grade beyond (12 witnesses, error bound < 4^-12).
DET12_BOUND = 3_317_044_064_679_887_385_961_981
W12 = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)

_SMALL_SIEVE_N = 997
_small_primes = []
_sieve = [True] * (_SMALL_SIEVE_N + 1)
for _q in range(2, _SMALL_SIEVE_N + 1):
    if _sieve[_q]:
        _small_primes.append(_q)
        for _m in range(_q * _q, _SMALL_SIEVE_N + 1, _q):
            _sieve[_m] = False


def mr_is_prime(n):
    """Trial division by primes <= 997, then Miller-Rabin with 12 witnesses."""
    if n < 2:
        return False
    for q in _small_primes:
        if n % q == 0:
            return n == q
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for a in W12:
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


def is_prime(n):
    """mr_small in its deterministic range, the 12-witness runner beyond."""
    return mr_small(n) if n < 3_215_031_751 else mr_is_prime(n)


# --- small helpers ---------------------------------------------------------

def sign_bit(v):
    """Owner sign encoding: residue 1 (rail +) -> 0, residue 5 (rail -) -> 1."""
    return {1: 0, 5: 1}[v % 6]


def index_of(v):
    """The index k of a rail value: v = 6k + s."""
    s = 1 if v % 6 == 1 else -1
    return (v - s) // 6, s


def ols(xs, ys):
    """Least-squares slope/intercept."""
    n = len(xs)
    sx, sy = sum(xs), sum(ys)
    sxx = sum(x * x for x in xs)
    sxy = sum(x * y for x, y in zip(xs, ys))
    slope = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    return slope, (sy - slope * sx) / n


def rho_count(depth, q, target, exponent_base):
    """#{x mod q : x^(base^depth) == target mod q}, q prime, q | (2*target) false.

    The per-prime divisibility probability of the chain values w = n^E - target:
    as the seed p runs over primes != q, p mod q runs over the units, so
    P(q | w) = rho / q. rho = 0 means the chain NEVER hits that class - the
    sieve-shift structure the raw 3/ln(w) baseline cannot see.
    """
    e = exponent_base ** depth
    cnt = 0
    for x in range(q):
        if pow(x, e, q) == target:
            cnt += 1
    return cnt


def singular_multiplier(depth, q_lo, q_hi, exponent_base, target):
    """Partial singular-series multiplier: prod over primes q in [q_lo, q_hi]
    of (1 - rho/q) / (1 - 1/q). Squarefree q only, tail omitted - a
    diagnostic, not a prediction."""
    mult = 1.0
    for q in _small_primes:
        if q < q_lo or q > q_hi or q == 2 or q == 3 or target % q == 0:
            continue
        rho = rho_count(depth, q, target % q, exponent_base)
        mult *= (1.0 - rho / q) / (1.0 - 1.0 / q)
    return mult


# ===========================================================================
# THE RUN
# ===========================================================================

CHAIN_K = 10_000          # chain seeds: every marked rail position k <= 10,000
DEPTH = 5                 # squaring-chain depth
CUBE_K = 2_000            # cube control seeds
CUBE_DEPTH = 3            # cube control depth (owner slope 3)


def main():
    print("building the 100k rail channels (primes_discovery builders)...")
    ch = build_channels()
    seeds_all = []                       # (k, s, value) for every window prime
    for k in range(1, K + 1):
        if ch["rail_minus"][k - 1]:
            seeds_all.append((k, -1, 6 * k - 1))
        if ch["rail_plus"][k - 1]:
            seeds_all.append((k, +1, 6 * k + 1))
    chains = [(k, s, v) for (k, s, v) in seeds_all if k <= CHAIN_K]
    cubes = [(k, s, v) for (k, s, v) in seeds_all if k <= CUBE_K]
    print(f"window primes {len(seeds_all)} (rail- {sum(ch['rail_minus'])} / "
          f"rail+ {sum(ch['rail_plus'])}) | chain seeds {len(chains)} "
          f"(k <= {CHAIN_K}) | cube-control seeds {len(cubes)} (k <= {CUBE_K})")

    violations = {}                      # M13: rule -> first named occurrence

    # ---- rule (a): rail+ conservation ------------------------------------
    a1_bad = [(k, s) for (k, s, v) in seeds_all if (v * v) % 6 != 1]
    if a1_bad:
        violations["a"] = ("window square", a1_bad[0])
    chain_a_bad = 0
    for (k, s, n0) in chains:
        n = n0 * n0
        for i in range(2, DEPTH + 1):
            if n % 6 != 1:
                chain_a_bad += 1
                if "a" not in violations:
                    violations["a"] = (f"chain depth {i}", (k, s))
            n = n * n
    a3_bad = []
    for (k, s, v) in cubes:
        n = v
        for _ in range(CUBE_DEPTH):
            n = n * n * n
            res = n % 6                  # cubing PRESERVES the rail (T3):
            rail_s = 1 if s == +1 else 5  # rail + stays residue 1, rail - stays 5
            if res != rail_s:
                a3_bad.append((k, s))
                if "a" not in violations:
                    violations["a"] = ("cube landing", (k, s))
    print(f"\nRULE (a) rail law: window squares {len(seeds_all)} "
          f"tested -> {len(a1_bad)} off rail+ | chain depths 2-{DEPTH} "
          f"{len(chains) * (DEPTH - 1)} landings -> {chain_a_bad} off | "
          f"cube landings {len(cubes) * CUBE_DEPTH} -> {len(a3_bad)} off own rail")

    # ---- rule (b): never-prime -------------------------------------------
    b1_prime = [v for (_, _, v) in seeds_all if is_prime(v * v)]
    if b1_prime:
        violations["b"] = ("window square prime", b1_prime[0])
    # owner T3 arithmetic certificate, independent of MR: p is a proper
    # divisor of p^2 (p | p^2, p^2 > p), hence composite by construction
    b1_cert_bad = [v for (_, _, v) in seeds_all
                   if (v * v) % v != 0 or v * v <= v]
    # depths 2-5: proper-divisor certificate p | n_i, n_i > p (certain)
    b_deep_bad = 0
    for (k, s, n0) in chains:
        n = n0 * n0
        for _ in range(DEPTH - 1):
            n = n * n
            if n % n0 != 0 or n <= n0:
                b_deep_bad += 1
                if "b" not in violations:
                    violations["b"] = ("chain landing", (k, s))
    print(f"RULE (b) never-prime: window squares {len(seeds_all)} MR-tested -> "
          f"{len(b1_prime)} prime | certificate failures {len(b1_cert_bad)} | "
          f"chain landings depths 2-{DEPTH} {len(chains) * (DEPTH - 1)} "
          f"certificate-tested -> {b_deep_bad} failures")

    # ---- rule (c): XOR branch conservation -------------------------------
    vals = sorted(v for (_, _, v) in seeds_all)
    c_pairs = c_ok = 0
    c_first = None
    i = 0
    for i in range(len(vals)):           # composite children of two rail primes
        a = vals[i]
        j = i
        while j < len(vals) and a * vals[j] <= LIMIT:
            prod = a * vals[j]
            sa, sb = sign_bit(a), sign_bit(vals[j])
            c_pairs += 1
            if (sa ^ sb) != sign_bit(prod):
                c_ok += 0
                if c_first is None:
                    c_first = (a, vals[j], prod)
            else:
                c_ok += 1
            j += 1
    if c_first:
        violations["c"] = ("two-prime child", c_first)
    # every chain element = parent x parent: XOR of the two parent sign bits
    c_chain_bad = 0
    for (k, s, n0) in chains:
        n_prev, s_prev = n0, s
        for _ in range(DEPTH):
            n_prev = n_prev * n_prev
            if sign_bit(n_prev) != (s_prev ^ s_prev):
                c_chain_bad += 1
                if "c" not in violations:
                    violations["c"] = ("chain child", (k, s))
            _, s_prev = index_of(n_prev)
    # owner's branching anchor, Proof Edition section 4: 23^2 -> (88,-) -> 527
    anchor = {}
    anchor["23sq_k2"] = index_of(23 * 23)
    anchor["527"] = (527 == 17 * 31, sign_bit(17) ^ sign_bit(31) == sign_bit(527))
    anchor["chain_17"] = index_of(17 * 17)     # owner: (3,-) -> 48, +
    anchor["chain_31"] = index_of(31 * 31)     # owner: (5,+) -> 160, +
    anchor["chain_29"] = index_of(29 * 29)     # owner: (5,-) -> 140, +
    print(f"RULE (c) XOR branch conservation: two-rail-prime children "
          f"{c_pairs} tested -> {c_ok} consistent, "
          f"{c_pairs - c_ok} violations | chain parent XOR "
          f"{len(chains) * DEPTH} elements -> {c_chain_bad} violations")
    print(f"  owner anchors: 23^2 lands at (k,s)={anchor['23sq_k2']} "
          f"(owner 88,+); 527 = 17*31 rail-consistent "
          f"{anchor['527'][0]}/{anchor['527'][1]}; 17^2 -> {anchor['chain_17']} "
          f"(owner 48,+); 31^2 -> {anchor['chain_31']} (owner 160,+); "
          f"29^2 -> {anchor['chain_29']} (owner 140,+)")

    # ---- rule (d): log-slope + the index map ------------------------------
    # exact integer identity first, then the measured OLS slope per depth
    d_exact_bad = 0
    chain_logs = [[] for _ in range(DEPTH + 1)]   # [ln n_0, ..., ln n_5]
    for (k, s, n0) in chains:
        n = n0
        chain_logs[0].append(math.log(n))
        for i in range(1, DEPTH + 1):
            n = n * n
            if n != n0 ** (2 ** i):
                d_exact_bad += 1
                if "d" not in violations:
                    violations["d"] = ("power identity", (k, s))
            chain_logs[i].append(math.log(n))
    slopes_sq = [ols(chain_logs[0], chain_logs[i])[0] for i in range(1, DEPTH + 1)]
    cube_logs = [[] for _ in range(CUBE_DEPTH + 1)]
    for (k, s, v) in cubes:
        n = v
        cube_logs[0].append(math.log(n))
        for i in range(1, CUBE_DEPTH + 1):
            n = n * n * n
            cube_logs[i].append(math.log(n))
    slopes_cu = [ols(cube_logs[0], cube_logs[i])[0] for i in range(1, CUBE_DEPTH + 1)]

    # the index map, fitted from the data then verified exactly on all elements.
    # Balanced design: k2 = k(6k + 2s), so k2/k regressed on k recovers both
    # coefficients without the k / k^2 collinearity of a joint fit.
    fit = {}
    for rail, s in (("minus", -1), ("plus", +1)):
        ks = [k for (k, sg, _) in seeds_all if sg == s]
        k2s = [(v * v - 1) // 6 for (k, sg, v) in seeds_all if sg == s]
        A, B = ols(ks, [k2 / kk for kk, k2 in zip(ks, k2s)])   # k2/k = A k + B
        # exact-form check
        bad = sum(1 for (k, sg, v) in seeds_all
                  if sg == s and (v * v - 1) // 6 != 6 * k * k + 2 * k * s)
        fit[rail] = {"A": A, "B": B, "n": len(ks), "exact_fail": bad}
        if bad:
            violations["map"] = ("index map", (rail, bad))
    map_chain_bad = 0
    for (k, s, n0) in chains:
        ki_prev, si_prev = k, s
        n = n0
        for _ in range(DEPTH):
            n = n * n
            if (n - 1) // 6 != 6 * ki_prev * ki_prev + 2 * ki_prev * si_prev:
                map_chain_bad += 1
                if "map" not in violations:
                    violations["map"] = ("chain map", (k, s))
            ki_prev, si_prev = (n - 1) // 6, +1     # every landing is rail +
    print(f"\nRULE (d) log-slope: exact power identity {len(chains) * DEPTH} "
          f"chain elements -> {d_exact_bad} failures")
    print(f"  squaring OLS slope ln n_i on ln n_0 (expect 2.000): "
          + ", ".join(f"D{i+1} {sl:.6f}" for i, sl in enumerate(slopes_sq)))
    print(f"  cube OLS slope (expect 3.000): "
          + ", ".join(f"D{i+1} {sl:.6f}" for i, sl in enumerate(slopes_cu)))
    print(f"INDEX MAP fitted from data (k2/k = A k + B, i.e. k2 = A k^2 + B k):")
    for rail in ("minus", "plus"):
        f = fit[rail]
        print(f"  rail {rail}: n={f['n']}  A={f['A']:.6f} (owner 6) "
              f"B={f['B']:.6f} (owner {2 * (1 if rail == 'plus' else -1)}) "
              f"| exact-form failures {f['exact_fail']}")
    print(f"  chain recurrence k_i = 6 k_(i-1)^2 + 2 k_(i-1) s_(i-1): "
          f"{len(chains) * DEPTH} elements -> {map_chain_bad} failures")

    # ---- SEED-RATE Z-DRIFT (the discriminator) ----------------------------
    # At each landing n_i (rail +, index k_i) the opposite rail holds
    # w = n_i - 2 (6 k_i - 1). Hits = w prime. Local density expectation for a
    # -1 mod 6 value of size w: 3/ln(w). Ratio != 1 at ALL depths with a flat
    # shape = residue-structure (sieve shift); a ratio that CLIMBS with depth
    # = generation structure the density law does not explain.
    print("\nSEED-RATE Z-DRIFT (opposite-rail prime at each landing; the "
          "twist, owner-labelled PATTERN)")
    print("  depth | landings | hits | raw exp | rate | exp rate | ratio | "
          "z | corr exp* | ratio/corr")
    rows = []

    def drift_row(tag, ws, corr_mult):
        hits = sum(1 for w in ws if is_prime(w))
        exp = sum(3.0 / math.log(w) for w in ws)
        n = len(ws)
        sd = math.sqrt(max(exp * (1 - exp / n), 1e-9))
        z = (hits - exp) / sd if sd else 0.0
        cexp = exp * corr_mult
        row = {"tag": tag, "n": n, "hits": hits, "exp": exp, "rate": hits / n,
               "exp_rate": exp / n, "ratio": hits / max(exp, 1e-9), "z": z,
               "cexp": cexp, "cratio": hits / max(cexp, 1e-9)}
        rows.append(row)
        print(f"  {tag:>5} | {n:8d} | {hits:4d} | {exp:7.2f} | {row['rate']:.4f}"
              f" | {row['exp_rate']:.4f} | {row['ratio']:.3f} | {z:+6.2f}"
              f" | {cexp:8.2f} | {row['cratio']:.3f}")
        return row

    SQ_QLO, SQ_QHI = 5, 241
    # depth 1, FULL window (the best-resolved row: values to 3.6e11)
    drift_row("D1full", [v * v - 2 for (_, _, v) in seeds_all],
              singular_multiplier(1, SQ_QLO, SQ_QHI, 2, 2))
    # chain depths 1-5 (k <= 10,000 seeds; depth 3+ is probable-prime grade)
    for d in range(1, DEPTH + 1):
        ws = []
        for (_, _, n0) in chains:
            n = n0
            for _ in range(d):
                n = n * n
            ws.append(n - 2)
        drift_row(f"D{d}", ws, singular_multiplier(d, SQ_QLO, SQ_QHI, 2, 2))
    print("  * corr exp = raw expectation x partial singular-series multiplier, "
          f"primes q in [{SQ_QLO},{SQ_QHI}], squarefree only, tail omitted "
          "(diagnostic)")
    # cube control: landings preserve the rail, opposite rail value w = n +- 2
    print("  cube control (rail-preserving; target flips with the seed rail):")
    for d in range(1, CUBE_DEPTH + 1):
        ws_m, ws_p = [], []
        for (_, s, v) in cubes:
            n = v
            for _ in range(d):
                n = n * n * n
            (ws_m if s == -1 else ws_p).append(n + 2 if s == -1 else n - 2)
        cm = singular_multiplier(d, SQ_QLO, SQ_QHI, 3, -2)
        cp = singular_multiplier(d, SQ_QLO, SQ_QHI, 3, 2)
        merged = ws_m + ws_p
        drift_row(f"D{d}cube", merged, (cm * len(ws_m) + cp * len(ws_p))
                  / max(1, len(merged)))

    # ---- M13 disposition --------------------------------------------------
    print("\nM13 DISPOSITION (universal disposal; a rule lives only if it "
          "holds at every occurrence)")
    for rule in ("a", "b", "c", "d", "map"):
        if rule in violations:
            print(f"  rule ({rule}) DISPOSED: first violation {violations[rule]}")
        else:
            print(f"  rule ({rule}) SURVIVES: zero violations, full coverage")
    return {"rows": rows, "slopes_sq": slopes_sq, "slopes_cu": slopes_cu,
            "fit": fit, "violations": violations,
            "counts": {"seeds_all": len(seeds_all), "chains": len(chains),
                       "cubes": len(cubes), "pairs": c_pairs, "c_ok": c_ok}}


if __name__ == "__main__":
    main()
