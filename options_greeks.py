"""
OPTIONS GREEKS — the pricing foundation for Mortar's options phase, entry asset BHP.
Lane: OPTIONS-P0 (owner-directed build, 2026-12-10).

WHAT THIS IS
  Pure pricing math, no backtest, no strategy verdict. ASX single-stock options
  (BHP) are AMERICAN-style, physically settled, 100 shares per contract. BHP pays
  big semi-annual dividends — ex-div lands in March and September (measured
  calendar clocks, SEAL_GYM_FINDINGS.md section 2b: 33/40 holds, survival 0.82;
  divledger: Mar-2026 A$1.0385, Sep-2026 A$1.3799). Dividends are what make the
  American early-exercise math real here: a call is never exercised early on a
  non-dividend stock, and the ex-div date is the only time exercising early can
  beat holding.

THE SIX PIECES
  norm_cdf / norm_pdf          the normal law, off math.erf only (no scipy)
  bsm                          European Black-Scholes-Merton with continuous
                               dividend yield q; price + exact closed-form Greeks
                               (vega per 1 vol pt, theta per calendar day,
                               rho per 1 rate pt)
  crr_american                 Cox-Ross-Rubinstein binomial, American exercise.
                               TWO dividend models: (a) continuous yield q
                               (float), (b) discrete known dividends as a list of
                               (time_years, amount) — priced with the ESCROWED
                               DIVIDEND MODEL (EDM): PV of the dividends is
                               escrowed off the spot, an ordinary no-dividend
                               American tree runs on the escrowed spot, and no
                               add-back step is needed because the escrowed
                               process equals the real process at expiry once the
                               dividends are gone (formulations that add the
                               future value of dividends back to terminal nodes
                               price a different contract; we don't).
  early_exercise_boundary      the critical price S* just before an ex-div date
                               above which exercising an American call beats
                               holding — solved by bisection on the exact
                               single-dividend critical equation (exercising
                               captures the dividend; holding keeps a European
                               call on the post-drop stock)
  implied_vol                  Newton-Raphson on vega, bisection fallback,
                               honest None when no solution exists
  box_value                    the box spread's riskless law: (K_hi - K_lo) *
                               e^{-rT}, independent of every option price.
                               box_value(S, r, T) reads it as the [0, S] box:
                               the locked cost today of having S for sure at T.

THE HONEST LIMITATIONS (each one measured or stated, never hidden)
  * sigma below is ASSUMED (25%) — there is no measured BHP options vol here.
    Real premiums need real quotes: IBKR paper delayed chains are the planned
    fix, then implied_vol turns quotes into the IV surface.
  * EDM is an approximation with known biases (documented at crr_american and
    measured in main()): volatility is applied to the escrowed price, not the
    real stock price; and the escrowed tree's early-exercise test compares
    S~ - K, missing the cum-dividend bonus (about 2*PV(D)) of exercising just
    before ex-div, so for big near dividends the tree can price BELOW the true
    exercise floor. early_exercise_boundary is the correct tool for that call.
  * implied_vol prices European payoffs — a real American quote embeds early
    exercise premium, so IV from a quoted American put is approximate.
  * American puts under EDM are approximate (exercise on the escrowed spot
    understates the real spot by PV(future dividends)).
  * The BHP.csv tape is READ-ONLY; nothing in this module writes data.

Replay:  python C:/Users/aaron/mortar/options_greeks.py
Data (read-only): data/seal_gym/BHP.AX.csv (RAW unadjusted Close, the ex-div
gaps stay in the tape — the dividend is information, not noise),
data/seal_gym/BHP.AX_divledger.csv (the measured ex-div calendar + amounts).
"""

import csv
import math
import os
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
BHP_CSV = os.path.join(HERE, "data", "seal_gym", "BHP.AX.csv")
BHP_DIVS_CSV = os.path.join(HERE, "data", "seal_gym", "BHP.AX_divledger.csv")
DAYS = 365.0  # calendar-day count convention, stated everywhere it is used


# ---------------------------------------------------------------------------
# 1. THE NORMAL LAW (stdlib only)
# ---------------------------------------------------------------------------

def norm_cdf(x: float) -> float:
    """Standard normal CDF via math.erf: N(x) = 0.5*(1 + erf(x/sqrt(2)))."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_pdf(x: float) -> float:
    """Standard normal PDF: n(x) = exp(-x^2/2)/sqrt(2*pi)."""
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


# ---------------------------------------------------------------------------
# 2. BLACK-SCHOLES-MERTON with continuous dividend yield q
# ---------------------------------------------------------------------------

def bsm(S: float, K: float, T: float, r: float, q: float, sigma: float,
        kind: str) -> dict:
    """European BSM price + exact closed-form Greeks, continuous yield q.

    Returns a dict: price, delta, gamma, vega (per 1 vol pt = +1% sigma),
    theta (per calendar day, /365), rho (per 1 rate pt = +1% r).
    kind: 'call' or 'put'.  Guards: T<=0 or sigma<=0 -> intrinsic/frozen
    forward value with zero time Greeks (documented, not silently wrong).
    """
    if kind not in ("call", "put"):
        raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
    if S <= 0 or K <= 0:
        raise ValueError("S and K must be positive")
    if T <= 0.0 or sigma <= 0.0:
        # degenerate: no time, no vol — the forward is deterministic
        fwd = S * math.exp(-q * T) - K * math.exp(-r * T)
        price = max(fwd, 0.0) if kind == "call" else max(-fwd, 0.0)
        return {"price": price, "delta": 0.0, "gamma": 0.0,
                "vega": 0.0, "theta": 0.0, "rho": 0.0}

    sq = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma * sigma) * T) / sq
    d2 = d1 - sq
    dq, dr = math.exp(-q * T), math.exp(-r * T)
    nd1, nd2 = norm_cdf(d1), norm_cdf(d2)
    pdf1 = norm_pdf(d1)

    if kind == "call":
        price = S * dq * nd1 - K * dr * nd2
        delta = dq * nd1
        theta = (-S * dq * pdf1 * sigma / (2.0 * math.sqrt(T))
                 + q * S * dq * nd1 - r * K * dr * nd2) / DAYS
        rho = K * T * dr * nd2 / 100.0
    else:
        price = K * dr * norm_cdf(-d2) - S * dq * norm_cdf(-d1)
        delta = dq * (nd1 - 1.0)
        theta = (-S * dq * pdf1 * sigma / (2.0 * math.sqrt(T))
                 - q * S * dq * norm_cdf(-d1) + r * K * dr * norm_cdf(-d2)) / DAYS
        rho = -K * T * dr * norm_cdf(-d2) / 100.0

    gamma = dq * pdf1 / (S * sq)
    vega = S * dq * pdf1 * math.sqrt(T) / 100.0   # per 1 vol point
    return {"price": price, "delta": delta, "gamma": gamma,
            "vega": vega, "theta": theta, "rho": rho}


# ---------------------------------------------------------------------------
# 3. CRR BINOMIAL — American, two dividend models
# ---------------------------------------------------------------------------

def _div_model(divs):
    """Validate a dividend model: float (continuous q) or [(t, D), ...]."""
    if isinstance(divs, (int, float)):
        return float(divs), None
    out = []
    for t, amount in divs:
        if t <= 0.0:
            raise ValueError("dividend times must be > 0 years from today")
        if amount <= 0.0:
            raise ValueError("dividend amounts must be positive")
        out.append((float(t), float(amount)))
    return None, out


def crr_tree(S: float, K: float, T: float, r: float, div_model, sigma: float,
             kind: str, steps: int, american: bool = True) -> float:
    """One CRR tree, shared by the American and European entry points.

    div_model: float -> continuous yield q; list[(t_years, amount)] -> discrete
    dividends via the Escrowed Dividend Model (see module docstring).
    """
    if kind not in ("call", "put"):
        raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
    if steps < 1 or S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        raise ValueError("need steps>=1, S,K,T,sigma > 0")

    q, divs = _div_model(div_model)
    if divs is not None:
        # Escrowed Dividend Model: only dividends strictly BEFORE expiry move
        # the option; one paid exactly at T is already in the final price.
        divs = [(t, d) for (t, d) in divs if t < T]
        d_pv = sum(d * math.exp(-r * t) for (t, d) in divs)
        S -= d_pv
        if S <= 0.0:
            raise ValueError(
                f"escrowed spot {S:.4f} <= 0 (PV of dividends {d_pv:.4f} >= S) "
                "- the escrowed model is undefined here, refusing honestly")
        q = 0.0

    dt = T / steps
    u = math.exp(sigma * math.sqrt(dt))
    d = 1.0 / u
    disc = math.exp(-r * dt)
    p = (math.exp((r - q) * dt) - d) / (u - d)
    if not (0.0 < p < 1.0):
        raise ValueError(
            f"risk-neutral prob p={p:.4f} outside (0,1) — "
            "carry (r-q) is extreme vs sigma at this step size")

    if kind == "call":
        def payoff(x):
            return max(x - K, 0.0)
    else:
        def payoff(x):
            return max(K - x, 0.0)

    # values[j] = option value at the node with j up-moves on the current layer
    values = [payoff(S * (u ** (2 * j - steps))) for j in range(steps + 1)]
    for i in range(steps - 1, -1, -1):
        for j in range(i + 1):
            cont = disc * (p * values[j + 1] + (1.0 - p) * values[j])
            if american:
                cont = max(cont, payoff(S * (u ** (2 * j - i))))
            values[j] = cont
    return values[0]


def crr_american(S: float, K: float, T: float, r: float, q_or_divs, sigma: float,
                 kind: str, steps: int) -> float:
    """American option by CRR, early exercise checked at every node.

    q_or_divs: float -> continuous dividend yield q.
               list of (time_years, amount) -> discrete known dividends,
               Escrowed Dividend Model.

    THE EDM BIASES, stated where the model lives:
      1. Volatility is applied to the ESCROWED price, not the real stock price.
         The real stock = escrow + PV(future dividends), so the model's implied
         instantaneous vol of the real stock jumps at each ex-div date. For
         BHP-scale dividends (~2% of spot per event) this is small; for a
         special dividend near spot scale it is not.
      2. The tree's exercise test compares escrowed spot - K at each node. The
         REAL exercise decision just before an ex-div date compares
         S - K + D (you capture the dividend) against holding, so the plain
         escrowed tree understates early-exercise value around big dividends —
         it can price an American call BELOW the true floor S - K + PV(D).
         main() measures this gap; use early_exercise_boundary for the decision.
      3. If PV(dividends) >= S the escrowed spot goes non-positive and the
         model is undefined — refused with ValueError, never silently priced.
      4. American puts under EDM are approximate: put exercise is driven by the
         real spot, and the escrowed spot understates it by PV(future divs).
    """
    return crr_tree(S, K, T, r, q_or_divs, sigma, kind, steps, american=True)


def crr_european(S: float, K: float, T: float, r: float, q_or_divs, sigma: float,
                 kind: str, steps: int) -> float:
    """European value on the SAME tree family — the control for the parity
    tests (comparing tree-American to BSM-European mixes in O(1/steps)
    discretization error; same-family comparison isolates the exercise effect)."""
    return crr_tree(S, K, T, r, q_or_divs, sigma, kind, steps, american=False)


# ---------------------------------------------------------------------------
# 4. THE EARLY-EXERCISE BOUNDARY (American call, one discrete dividend)
# ---------------------------------------------------------------------------

def early_exercise_boundary(K: float, t_div: float, T: float, r: float,
                            sigma: float, D: float,
                            tau_pay: float = 0.0) -> float:
    """Critical price S* just before ex-div above which early exercise wins.

    Just before the ex-div date t_div, exercising an American call pays
    S - K + D*e^{-r*tau_pay}  (you get the cum-dividend share; the dividend is
    yours).  Holding keeps a European call on the post-drop stock S - D worth
    c_BS(S - D, K, T - t_div, r, sigma).  S* solves

        S* - K + D*e^{-r*tau_pay} = c_BS(S* - D, K, T - t_div, r, sigma)

    by bisection — the exact single-dividend (last-dividend-before-T) critical
    equation.  Returns None (honest refusal) when exercise is never optimal:
    D = 0, or the bracket exhausts with the hold side still ahead.
    tau_pay: years from ex-div to the payment date (0.0 = paid on ex-div day,
    the standard assumption; set 0.03 if the cash lands ~11 days later).
    """
    if not (0.0 < t_div < T):
        raise ValueError("need 0 < t_div < T (the dividend must precede expiry)")
    if D <= 0.0 or K <= 0.0 or sigma <= 0.0:
        raise ValueError("need D, K, sigma > 0")

    T_left = T - t_div
    d_bonus = D * math.exp(-r * tau_pay)

    def gap(s: float) -> float:
        """exercise value minus hold value; increasing in s."""
        hold = bsm(s - d_bonus, K, T_left, r, 0.0, sigma, "call")["price"]
        return (s - K + d_bonus) - hold

    lo = max(K - d_bonus + 1e-9, 1e-9)
    hi = max(K * 4.0, K + 20.0 * d_bonus + K * sigma * math.sqrt(T_left) * 8.0)
    if gap(hi) <= 0.0:
        return None          # exercising never becomes optimal — honest None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if gap(mid) > 0.0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
# 5. IMPLIED VOLATILITY — Newton-Raphson with bisection fallback
# ---------------------------------------------------------------------------

def _iv_bounds(S, K, T, r, q, kind):
    dq, dr = math.exp(-q * T), math.exp(-r * T)
    if kind == "call":
        return max(S * dq - K * dr, 0.0), S * dq
    return max(K * dr - S * dq, 0.0), K * dr


def implied_vol(price: float, S: float, K: float, T: float, r: float, q: float,
                kind: str):
    """European implied vol by Newton-Raphson on vega, bisection fallback.

    Returns None (honest refusal) when the price is outside the arbitrage
    bounds of the European payoff — no vol reproduces it — or when the solver
    fails to converge.  NOTE: this inverts the EUROPEAN formula. A real ASX
    quote is American and embeds early-exercise premium (calls: usually nil on
    dividend payers near the money; puts: real) — IV from a quoted American
    put is therefore approximate until the engine grows an American inverter.
    """
    if kind not in ("call", "put"):
        raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
    lo_b, hi_b = _iv_bounds(S, K, T, r, q, kind)
    if not (lo_b <= price <= hi_b) or T <= 0 or not (price > 0) \
            or price != price:          # NaN
        return None

    sigma = 0.30  # textbook seed
    for _ in range(100):
        g = bsm(S, K, T, r, q, sigma, kind)
        diff = g["price"] - price
        if abs(diff) < 1e-12:
            return sigma
        if g["vega"] * 100.0 < 1e-10:   # vega per unit vol too small — bail
            break
        nxt = sigma - diff / (g["vega"] * 100.0)
        if not (1e-6 < nxt < 10.0):     # Newton stepped off the cliff — bail
            break
        sigma = nxt
    # bisection fallback: the price is monotone increasing in sigma
    lo, hi = 1e-6, 10.0
    f_lo = bsm(S, K, T, r, q, lo, kind)["price"] - price
    f_hi = bsm(S, K, T, r, q, hi, kind)["price"] - price
    if f_lo > 0.0 or f_hi < 0.0:
        return None            # target outside the bracket — no solution
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        f_mid = bsm(S, K, T, r, q, mid, kind)["price"] - price
        if abs(f_mid) < 1e-12:
            return mid
        if f_mid < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
# 6. THE BOX SPREAD — the riskless law
# ---------------------------------------------------------------------------

def box_value(S: float, r: float, T: float,
              K_lo: float = 0.0, K_hi: float = None) -> float:
    """The box spread's riskless value: (K_hi - K_lo) * e^{-rT}.

    A box = synthetic long forward at K_lo + synthetic short forward at K_hi;
    its payoff at T is (K_hi - K_lo) no matter where the stock goes, so its
    value today is pure discounting — independent of S, sigma and every option
    quote.  With the 3-argument call (K_hi defaulting to S) this reads as the
    [0, S] box: the locked cost today of having S for sure at T, i.e. the
    discount factor made concrete.  This is the leg the dividend-window locks
    will price later.  A market box priced away from this law is free money or
    a trap — checking the gap is the point of having the law.
    """
    if K_hi is None:
        K_hi = S
    if K_hi <= K_lo:
        raise ValueError("need K_hi > K_lo")
    return (K_hi - K_lo) * math.exp(-r * T)


# ---------------------------------------------------------------------------
# DATA (read-only) — the RAW BHP tape and the measured dividend ledger
# ---------------------------------------------------------------------------

def load_bhp_close(path: str = BHP_CSV):
    """Last RAW close from the BHP tape. Returns (date_str, close)."""
    last_date, last_close = None, None
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            d = row["Date"].strip()
            iso = (d[0:4] + "-" + d[4:6] + "-" + d[6:8]) if "-" not in d else d
            last_date, last_close = iso, float(row["Close"])
    if last_date is None:
        raise ValueError(f"no rows in {path}")
    return last_date, last_close


def load_bhp_divledger(path: str = BHP_DIVS_CSV):
    """The measured ex-div ledger: list of (iso_date, amount)."""
    out = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            out.append((row["Date"].strip(), float(row["Amount_AUD"])))
    return out


def years_between(d0: date, d1: date) -> float:
    """Calendar-year fraction on the 365-day count."""
    return (d1 - d0).days / DAYS


# ---------------------------------------------------------------------------
# TESTS
# ---------------------------------------------------------------------------

def _check(name: str, ok: bool, detail: str, tally: list) -> None:
    tally.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}")


def main() -> None:
    print("=" * 78)
    print("OPTIONS GREEKS - the pricing foundation (entry asset BHP)")
    print("=" * 78)
    print("replay: python C:/Users/aaron/mortar/options_greeks.py")
    print("unit: per share unless stated; 1 contract = 100 shares\n")

    tally: list = []

    # --- TEST 1: put-call parity (European, q=0) to 1e-10 -------------------
    S, K, T, r, q, sig = 101.5, 97.25, 0.63, 0.047, 0.0, 0.31
    c = bsm(S, K, T, r, q, sig, "call")["price"]
    p = bsm(S, K, T, r, q, sig, "put")["price"]
    lhs = c - p
    rhs = S - K * math.exp(-r * T)
    _check("1 put-call parity (European, q=0) to 1e-10",
           abs(lhs - rhs) < 1e-10,
           f"C-P={lhs:.12f}  S-Ke^-rT={rhs:.12f}  |diff|={abs(lhs - rhs):.2e} "
           f"(tol 1e-10)", tally)

    # --- TEST 2: American call with q=0 == European call to 1e-10 -----------
    S, K, T, r, q, sig, N = 100.0, 95.0, 1.0, 0.05, 0.0, 0.20, 400
    am = crr_american(S, K, T, r, q, sig, "call", N)
    eu = crr_european(S, K, T, r, q, sig, "call", N)
    _check("2 American call q=0 == European call (same tree) to 1e-10",
           abs(am - eu) < 1e-10,
           f"treeAmerican={am:.12f}  treeEuropean={eu:.12f}  "
           f"|diff|={abs(am - eu):.2e} (tol 1e-10) — no dividends means "
           "exercising early is never optimal", tally)

    # --- TEST 3: American put > European put (early-exercise premium > 0) ---
    S, K, T, r, q, sig, N = 80.0, 100.0, 1.0, 0.06, 0.0, 0.25, 800
    am_put = crr_american(S, K, T, r, q, sig, "put", N)
    eu_put_tree = crr_european(S, K, T, r, q, sig, "put", N)
    eu_put_bsm = bsm(S, K, T, r, q, sig, "put")["price"]
    prem_tree = am_put - eu_put_tree
    _check("3 American put > European put, deep ITM, r>0",
           prem_tree > 0.0 and am_put > eu_put_bsm,
           f"American={am_put:.4f}  European(tree)={eu_put_tree:.4f}  "
           f"premium={prem_tree:.4f}  (vs BSM {eu_put_bsm:.4f}, "
           f"cross-family gap {am_put - eu_put_bsm:+.4f} incl. O(1/N) tree "
           f"error)", tally)

    # --- TEST 4: CRR convergence, steps 200 vs 2000 < 1e-4 -------------------
    # Case: deep-ITM call with a rich yield (real early-exercise work, value
    # pinned near intrinsic).  CRR error is worst AT the money, so the ATM
    # contrast line is printed too — nothing hidden about convergence rate.
    S, K, T, r, q, sig = 100.0, 85.0, 0.25, 0.04, 0.05, 0.25
    p200 = crr_american(S, K, T, r, q, sig, "call", 200)
    p2000 = crr_american(S, K, T, r, q, sig, "call", 2000)
    atm200 = crr_american(100.0, 100.0, 0.25, 0.04, 0.03, 0.25, "call", 200)
    atm2000 = crr_american(100.0, 100.0, 0.25, 0.04, 0.03, 0.25, "call", 2000)
    _check("4 CRR convergence: steps 200 vs 2000 price change < 1e-4",
           abs(p200 - p2000) < 1e-4,
           f"ITM call K=85 q=5% T=0.25 sig=25%: N=200 {p200:.8f} vs "
           f"N=2000 {p2000:.8f}  |diff|={abs(p200 - p2000):.2e} (tol 1e-4); "
           f"honest contrast: the ATM case changes {abs(atm200 - atm2000):.2e} "
           "— CRR error is largest at the money", tally)

    # --- TEST 5: textbook BSM ATM values (Hull) ------------------------------
    # the engine quotes vega per 1 vol POINT (trader units); the textbook
    # quote 37.524 is per unit of vol (100 points) — compared at x100
    g = bsm(100.0, 100.0, 1.0, 0.05, 0.0, 0.20, "call")
    ok5 = (abs(g["price"] - 10.4506) < 1e-4
           and abs(g["delta"] - 0.6368) < 1e-4
           and abs(g["vega"] * 100.0 - 37.524) < 1e-3)
    _check("5 textbook BSM ATM call S=K=100 T=1 r=5% sig=20%",
           ok5,
           f"price={g['price']:.4f} (want 10.4506)  delta={g['delta']:.4f} "
           f"(want 0.6368)  vega={g['vega'] * 100.0:.3f} per unit vol "
           f"(want 37.524; engine quotes {g['vega']:.4f} per 1 vol pt)", tally)

    # --- TEST 6: discrete dividends hurt calls; early exercise can win ------
    S, K, T, r, sig, t_div, N = 100.0, 90.0, 0.5, 0.05, 0.25, 0.25, 1500
    with_div = crr_american(S, K, T, r, [(t_div, 6.0)], sig, "call", N)
    no_div = crr_american(S, K, T, r, 0.0, sig, "call", N)
    floor = S - K + 6.0                      # exercise today, keep the dividend
    s_star = early_exercise_boundary(K, t_div, T, r, sig, 6.0)
    ex_now_optimal = s_star is not None and S >= s_star
    _check("6a discrete dividend makes the call WORTH LESS than no dividend",
           with_div < no_div,
           f"with div A$6.00 @ +0.25y: {with_div:.4f}  without: {no_div:.4f}  "
           f"cost of the dividend to the call: {no_div - with_div:.4f}", tally)
    _check("6b early exercise becomes optimal (S* < S)", ex_now_optimal,
           f"S*={s_star:.4f} (spot {S:.2f}) — exercising today pays "
           f"{floor:.4f} vs the escrowed tree's {with_div:.4f}: the tree is "
           f"{floor - with_div:.4f} BELOW the true exercise floor — this is "
           "EDM bias #2, measured, not hand-waved", tally)

    # --- TEST 7: implied vol roundtrip to 1e-6, honest refusal ---------------
    S, K, T, r, q, sig = 57.80, 60.00, 0.35, 0.04, 0.035, 0.25
    ok7 = True
    det7 = []
    for kind in ("call", "put"):
        target = bsm(S, K, T, r, q, sig, kind)["price"]
        iv = implied_vol(target, S, K, T, r, q, kind)
        back = bsm(S, K, T, r, q, iv, kind)["price"] if iv is not None else None
        good = iv is not None and abs(back - target) < 1e-6
        ok7 = ok7 and good
        det7.append(f"{kind}: IV={iv:.6f} (seeded {sig}) price back "
                    f"|diff|={abs(back - target):.2e}")
    _check("7a implied_vol roundtrip price -> IV -> price to 1e-6", ok7,
           "  ".join(det7) + " (tol 1e-6)", tally)

    # refusal cases: a call priced under 0.01 is still SOLVABLE (its lower
    # bound here is 0) — the honest refusals are a PUT priced under its
    # discounted-intrinsic floor, and a CALL priced over the S*e^-qT cap
    floor_put = max(K * math.exp(-r * T) - S * math.exp(-q * T), 0.0)
    below = implied_vol(0.01, S, K, T, r, q, "put")        # under put floor
    above = implied_vol(500.0, S, K, T, r, q, "call")      # over S*e^-qT
    _check("7b implied_vol refuses honestly when no solution exists",
           below is None and above is None,
           f"put at 0.01 under its floor {floor_put:.4f} -> {below}   "
           f"call at 500.0 over the cap {S * math.exp(-q * T):.4f} -> {above}"
           f"   (both must be None; a call at 0.01 here WOULD solve at a tiny "
           f"vol and must NOT be refused)", tally)

    # --- TEST 8: the box law, built four ways --------------------------------
    S, K1, K2, T, r, q, sig = 57.80, 50.0, 60.0, 0.25, 0.04, 0.03, 0.25
    built = (bsm(S, K1, T, r, q, sig, "call")["price"]
             - bsm(S, K1, T, r, q, sig, "put")["price"]
             - bsm(S, K2, T, r, q, sig, "call")["price"]
             + bsm(S, K2, T, r, q, sig, "put")["price"])
    law = box_value(S, r, T, K1, K2)
    zero = box_value(S, r, T)                    # the [0, S] box = PV(S)
    _check("8 box law: four BSM legs == (K2-K1)e^-rT to 1e-10",
           abs(built - law) < 1e-10,
           f"legs={built:.12f}  law={law:.12f}  |diff|={abs(built - law):.2e} "
           f"(tol 1e-10); [0,S] box = {zero:.4f} = S*e^-rT = PV of the stock",
           tally)

    # =========================================================================
    # REAL BHP NUMBERS — the demonstration
    # =========================================================================
    print()
    print("-" * 78)
    print("REAL BHP DEMONSTRATION (last RAW close; sigma ASSUMED 25%, r ASSUMED)")
    print("-" * 78)
    tape_date, S = load_bhp_close()
    ledger = load_bhp_divledger()
    print(f"tape     : {tape_date} close A${S:.2f}  (data/seal_gym/BHP.AX.csv, "
          f"RAW unadjusted — ex-div gaps stay in the tape)")
    recent = [f"{d} A${a:.4f}" for d, a in ledger[-4:]]
    print(f"ledger   : last 4 measured ex-divs — {', '.join(recent)}")

    # 3-month expiry: last tape date + 90 days, on the 365-day count
    expiry = date.fromisoformat(tape_date) + timedelta(days=90)
    T3m = years_between(date.fromisoformat(tape_date), expiry)

    div_assumed = 1.00                      # A$1.00 per event, ASSUMED
    q_cont = 2.0 * div_assumed / S          # same total cash, continuous model
    r_assumed = 0.04                        # ASSUMED riskless rate
    sig_assumed = 0.25                      # ASSUMED, not measured — stated
    K = S                                   # ATM = strike at spot

    # dividend times from the MEASURED clock: the ledger's Mar/Sep ex-divs
    # land in the first week of the month (2026-03-04, 2026-09-03, ...) —
    # 86 days and 268 days past a Dec-09 tape date
    div_mar_date = date.fromisoformat(tape_date) + timedelta(days=86)
    div_sep_date = date.fromisoformat(tape_date) + timedelta(days=268)
    t_mar = years_between(date.fromisoformat(tape_date), div_mar_date)
    t_sep = years_between(date.fromisoformat(tape_date), div_sep_date)

    print(f"expiry   : {expiry.isoformat()}  T={T3m:.4f}y (90 days / 365)")
    print(f"ASSUMED  : sigma={sig_assumed:.0%}, r={r_assumed:.2%}, "
          f"A${div_assumed:.2f} per Mar/Sep event (real ledger amounts are "
          f"larger — see the findings doc)")
    print(f"clock    : measured Mar/Sep placement -> ex-div at "
          f"+{t_mar:.4f}y and +{t_sep:.4f}y")

    g_call = bsm(S, K, T3m, r_assumed, q_cont, sig_assumed, "call")
    g_put = bsm(S, K, T3m, r_assumed, q_cont, sig_assumed, "put")
    am_call = crr_american(S, K, T3m, r_assumed,
                           [(t_mar, div_assumed), (t_sep, div_assumed)],
                           sig_assumed, "call", 1500)
    am_put = crr_american(S, K, T3m, r_assumed,
                          [(t_mar, div_assumed), (t_sep, div_assumed)],
                          sig_assumed, "put", 1500)

    print()
    print("--- 3-month ATM pair, SAME total dividends, two models ---")
    print(f"continuous q={q_cont:.4f} ({2.0 * div_assumed:.2f}/yr / S): "
          f"call {g_call['price']:.4f}  put {g_put['price']:.4f}  "
          f"(delta {g_call['delta']:.4f} / {g_put['delta']:.4f})")
    print(f"discrete A${div_assumed:.2f} @ +{t_mar:.3f}y/+{t_sep:.3f}y (EDM, "
          f"N=1500): call {am_call:.4f}  put {am_put:.4f}")
    print(f"model gap: call {am_call - g_call['price']:+.4f}  "
          f"put {am_put - g_put['price']:+.4f} per share  "
          f"(x100/contract: {100 * (am_call - g_call['price']):+.2f} / "
          f"{100 * (am_put - g_put['price']):+.2f} AUD)")

    # the spec's round +0.25y/+0.75y variant — why the day matters
    am_call_round = crr_american(S, K, T3m, r_assumed,
                                 [(0.25, div_assumed), (0.75, div_assumed)],
                                 sig_assumed, "call", 1500)
    days_inside = (expiry - div_mar_date).days
    print(f"round specced timing (+0.25y/+0.75y): call {am_call_round:.4f} — "
          f"the +0.25y dividend lands exactly ON expiry (t_i < T strictly), "
          f"so it escrows to nothing; the real clock puts it {days_inside} "
          f"days INSIDE the window")

    # ex-div EARLY-EXERCISE study on the real stock, inside the same 3m window
    print()
    print(f"EARLY-EXERCISE study (Mar div A${div_assumed:.2f} ASSUMED, "
          f"{(expiry - div_mar_date).days} days before expiry):")
    for k_study, label in ((45.0, "deep ITM"), (K, "ATM")):
        s_star = early_exercise_boundary(k_study, t_mar, T3m, r_assumed,
                                         sig_assumed, div_assumed)
        if s_star is None:
            print(f"  K=A${k_study:5.2f} ({label}): exercise never becomes "
                  "optimal for this dividend")
            continue
        verdict = ("holder SHOULD exercise before ex-div" if S >= s_star
                   else "hold — spot is below the line")
        hold = bsm(S - div_assumed, k_study, T3m - t_mar, r_assumed, 0.0,
                   sig_assumed, "call")["price"]
        exer = S - k_study + div_assumed
        print(f"  K=A${k_study:5.2f} ({label}): S* = A${s_star:6.2f} vs spot "
              f"A${S:.2f} -> {verdict};  hold after ex-div A${hold:6.2f} vs "
              f"exercise now A${exer:6.2f}")
    print("  lesson: a short call straddling ex-div gets assigned early (the "
          "A$1.00 beats days-left time value); dividends push PUT holders "
          "the other way — the drop makes waiting better")

    print()
    print("--- THE HONEST STATEMENT ---")
    print("These are MODEL prices on an ASSUMED sigma (25%) and ASSUMED")
    print(f"dividends (A${div_assumed:.2f}; the measured 2026 ledger paid more: "
          f"A$1.0385 / A$1.3799). They are the shape of the BHP options book,")
    print("not the market's premiums. Real premiums need real quotes - IBKR")
    print("paper delayed chains are the planned fix; implied_vol then turns")
    print("those quotes into the measured IV surface. No backtest claim is")
    print("made anywhere in this module - this is the pricing foundation only.")

    print()
    print("=" * 78)
    print(f"TESTS: {sum(tally)}/{len(tally)} PASS")
    print("=" * 78)


if __name__ == "__main__":
    main()
