# OPTIONS GREEKS — FINDINGS

**Lane:** OPTIONS-P0, the pricing foundation for Mortar's options phase, entry asset BHP.
**Engine:** `options_greeks.py` (pure math — stdlib `math` only, no scipy, no pandas).
**Replay:** `python C:/Users/aaron/mortar/options_greeks.py` → **TESTS: 10/10 PASS**.
**Data (read-only):** `data/seal_gym/BHP.AX.csv` (RAW unadjusted Close — the ex-div gaps stay in the tape; the spec's `BHP.csv` name maps to this file, the loader accepts both `YYYY-MM-DD` and `YYYYMMDD` dates) and `data/seal_gym/BHP.AX_divledger.csv` (measured ex-div calendar + amounts).
**Scope law honoured:** this is PRICING ONLY. No backtest, no strategy verdict, no VAS:PMGOLD claim — the standing pair law judges strategies, and there is no strategy here yet.

---

## 1. WHAT THE ENGINE COMPUTES

| piece | what | units |
|---|---|---|
| `norm_cdf` / `norm_pdf` | the normal law off `math.erf` | — |
| `bsm(S,K,T,r,q,sigma,kind)` | European Black-Scholes-Merton with continuous dividend yield q; price + exact closed-form Greeks: delta, gamma, vega, theta, rho | vega **per 1 vol pt** (×100 = the textbook per-unit quote), theta **per calendar day** (/365), rho **per 1 rate pt** |
| `crr_american(..., q_or_divs, ..., steps)` | Cox-Ross-Rubinstein binomial, American exercise checked at every node. `q_or_divs` float → continuous yield; list of `(t_years, amount)` → **Escrowed Dividend Model** (EDM): PV of dividends escrowed off the spot, an ordinary no-dividend American tree runs on the escrowed spot. No add-back step is needed — the escrowed process equals the real process at expiry once the dividends are gone (variants that add the FV of dividends back to terminal nodes price a different contract; we don't) | per share |
| `crr_european(...)` | same tree family with the exercise check off — the control that isolates the exercise effect from O(1/steps) discretization error | per share |
| `early_exercise_boundary(K, t_div, T, r, sigma, D, tau_pay=0)` | the critical price S* just before ex-div above which exercising an American call beats holding, by bisection on the exact single-dividend critical equation: `S* − K + D·e^(−r·tau_pay) = c_BS(S* − D, K, T − t_div, r, σ)` — exercising captures the dividend; holding keeps a European call on the post-drop stock. Returns `None` when exercise is never optimal | per share |
| `implied_vol(price, S, K, T, r, q, kind)` | Newton-Raphson on vega, bisection fallback over [1e-6, 10]; honest `None` when the price is outside the European arbitrage bounds (below discounted-intrinsic floor / above cap) or the solver fails | vol, 0–1 |
| `box_value(S, r, T, K_lo=0, K_hi=S)` | the box spread's riskless law `(K_hi − K_lo)·e^(−rT)` — independent of S, σ and every quote. The 3-arg call reads the [0, S] box: the locked cost today of having S for sure at T (= S·e^(−rT)) | per share |

Conventions: 365-day calendar count; ASX single-stock options are AMERICAN-style, physically settled, 1 contract = 100 shares.

---

## 2. TEST RESULTS — 10/10 PASS

| # | test | measured | gate | verdict |
|---|---|---|---|---|
| 1 | put-call parity, European q=0 (S=101.5, K=97.25, T=0.63, r=4.7%, σ=31%) | C−P = S−Ke^(−rT) to **7.1e-15** | 1e-10 | PASS |
| 2 | American call q=0 == European call, same tree, N=400 | diff **0.00e+00** exactly | 1e-10 | PASS |
| 3 | American put > European put, deep ITM (S=80, K=100, r=6%) | American 20.1937 vs European 17.5201 → premium **2.6737** | > 0 | PASS |
| 4 | CRR convergence, N=200 vs N=2000 (ITM call K=85, q=5%, T=0.25, σ=25%) | diff **8.36e-05**; honest contrast: the same-size ATM case changes **5.56e-03** — CRR error is largest at the money | 1e-4 | PASS |
| 5 | textbook BSM ATM (S=K=100, T=1, r=5%, σ=20%) | price **10.4506** (want 10.4506), delta **0.6368** (want 0.6368), vega **37.524** per unit vol (want 37.524; the engine quotes 0.3752 per 1 vol pt — same thing, ×100) | 1e-4 / 1e-4 / 1e-3 | PASS |
| 6a | a discrete dividend makes a call worth less (A$6.00 @ +0.25y vs none) | 10.0365 vs 14.4379 → the dividend costs the call **4.4014** | with < without | PASS |
| 6b | early exercise becomes optimal (big near dividend) | S* = **84.96** < spot 100 → exercise now pays **16.00** vs the escrowed tree's **10.0365** | S* < S | PASS |
| 7a | implied_vol roundtrip, call and put, q>0 | seeded σ=0.25 recovered to 6 dp; price back to **7.1e-15** | 1e-6 | PASS |
| 7b | implied_vol honest refusal | put at 0.01 under its floor 2.0696 → **None**; call at 500.0 over the cap 57.0963 → **None**. (A call at 0.01 here WOULD solve at a tiny vol and must NOT be refused — the floor is 0.) | both None | PASS |
| 8 | box law: four BSM legs vs closed form (K=50/60, T=0.25, r=4%) | legs 9.900498337492 vs law 9.900498337492, diff **5.3e-15** | 1e-10 | PASS |

Two honest notes on test design: (2) compares tree-American to tree-European on the SAME tree — comparing to BSM-European would mix in O(1/N) discretization error and could never reach 1e-10; (4) the 1e-4 gate holds on the deep-ITM case, and the slower ATM number is printed right next to it so nothing about convergence rate is hidden.

---

## 3. REAL BHP DEMONSTRATION (measured tape, assumed vol)

Tape: **2026-12-09 close A$57.80**. Measured ledger: 2025-03-05 **A$0.7909**, 2025-09-04 **A$0.9193**, 2026-03-04 **A$1.0385**, 2026-09-03 **A$1.3799** — the Mar/Sep clock holds and the amounts are real. Expiry modelled: 2027-03-09, T = 0.2466y (90/365).
**ASSUMED (stated, not measured):** σ = 25%, r = 4.00%, dividend A$1.00 per event (the real 2026 ledger paid more), placed on the measured clock at +0.2356y (Mar) and +0.7342y (Sep).

### 3-month ATM pair (K = A$57.80) — SAME total dividends, two models

| model | 3M ATM call | 3M ATM put |
|---|---|---|
| continuous q = 0.0346 (A$2.00/yr ÷ S) | **2.8728** | **2.7966** |
| discrete A$1.00 @ +0.236y / +0.734y (EDM, N=1500) | **2.6158** | **3.0960** |
| **model gap** (per share / per contract ×100) | **−0.2570 / −A$25.70** | **+0.2994 / +A$29.94** |

The gap is purely model structure — both sides carry the same A$2.00/yr of dividends. Discreteness drops the spot by the PV of the Mar dividend (hurts calls, helps puts); the continuous model spreads the same cash over the whole window. ATM deltas: 0.5245 / −0.4670.

**Why the day matters:** the spec's round timing (+0.25y/+0.75y) puts the Mar dividend exactly ON expiry, where it escrows to nothing and the call prices as a no-dividend call (**3.1388**). The real clock (ledger: Mar ex-divs land 2026-03-04, 2025-03-05, …) puts it **4 days inside** the window. Dividend timing must come from dates, never round fractions.

### Early-exercise boundary, measured on the real stock (Mar div A$1.00, 4 days before expiry)

| strike | S* | spot | verdict | hold after ex-div | exercise now |
|---|---|---|---|---|---|
| A$45.00 (deep ITM) | **44.02** | 57.80 | holder should exercise | 11.82 | **13.80** |
| A$57.80 (ATM) | **56.87** | 57.80 | holder should exercise | 0.23 | **1.00** |

With only 4 days of life after ex-div, even the ATM call sits inside its exercise region — the A$1.00 dividend beats the A$0.23 of remaining time value. Lesson for every later strategy: **a short call straddling an ex-div date gets assigned early.** Dividends push put holders the other way (the drop makes waiting better).

---

## 4. THE HONEST LIMITATIONS

1. **Sigma is ASSUMED (25%), not measured.** There are no option quotes in this lane yet. Every price above is the shape of the book, not the market's premium. Real premiums need real quotes — IBKR paper delayed chains are the planned fix.
2. **EDM bias #1 — vol on the wrong variable.** The escrowed model applies σ to the escrowed price, not the real stock; the model's implied instantaneous vol of the real stock jumps at each ex-div. For BHP-scale dividends (~2% of spot per event) this is small; for a special dividend near spot scale it is not.
3. **EDM bias #2 — the exercise bonus, MEASURED above (test 6b).** The tree's exercise test compares escrowed-spot − K, missing the cum-dividend bonus of exercising just before ex-div. Constructed case: the tree prices **10.0365** while exercising today pays **16.00** — the tree sits **5.96 below the true floor** when the dividend is big and near. This is why `early_exercise_boundary` exists and is the decision tool around ex-div. (Note the demo's BHP-scale case: with the real ~2% dividend the ATM gap is small, but the direction never changes.)
4. **American puts under discrete dividends are approximate** for the same escrow reason — put exercise is driven by the real spot, which the escrowed spot understates by PV(future dividends). The continuous-q American put is exact up to tree error.
5. **`implied_vol` inverts the EUROPEAN formula.** A real ASX quote is American: a quoted put embeds early-exercise premium, so IV from put quotes is approximate until the engine grows an American inverter (calls near the money on dividend payers are effectively European — call IV is fine).
6. **Dividend amounts in the demo are assumptions.** The measured ledger's real amounts (A$1.0385 / A$1.3799 for 2026) are larger than the assumed A$1.00 — using them would widen every dividend effect shown here.
7. **CRR convergence is O(1/N) and worst at the money** (ATM 200-vs-2000 change 5.56e-3). Anything needing sub-0.01 cent precision at the money needs more steps or a better scheme (e.g. Richardson or a Leisen-Reimer tree) — later, only if a use demands it.

---

## 5. WHAT THIS UNLOCKS (the roadmap)

1. **The wheel backtest on BHP** — the engine prices the sold puts/calls honestly across the measured Mar/Sep dividend clocks, including the early-assignment reality measured in section 3. Every verdict will still be judged VAS:PMGOLD per the standing pair law; this engine only supplies the premiums.
2. **Early-exercise boundary studies around the measured clocks** — `early_exercise_boundary` + the ledger's 40 measured ex-div dates: how close to S* does BHP actually trade into each ex-div, and how often would ITM short calls have been assigned (33/40 clock holds, survival 0.82, from SEAL_GYM_FINDINGS 2b).
3. **Box locks for dividend windows** — `box_value` prices the lock; the market-box gap vs `(K_hi−K_lo)·e^(−rT)` is the free-money/trap detector, and the implied financing rate of a real box is the measured r the whole engine currently assumes.
4. **IV surface from IBKR paper chains** — `implied_vol` across strikes × expiries on real delayed quotes gives the first MEASURED σ for BHP, replacing the assumed 25% everywhere; then every model price above becomes a checked prediction against the market.
5. **Later, only on demand:** an American IV inverter (puts), a better dividend tree (Roll-Geske-Whaley exact single-dividend, or node-shifted trees), and multi-dividend boundary maps.
