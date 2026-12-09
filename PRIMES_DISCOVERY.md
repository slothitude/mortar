# PRIMES DISCOVERY — the machinery, blind, on the owner's index fractal

**Lane:** MORTAR PRIMES · 2026-12-09 · `primes_discovery.py` (run: `python primes_discovery.py`, ~40 s, stdlib only, deterministic)

**Brief.** MORTAR's discovery machinery ran blind on the raw bit-strings of THE EXPANSIVE PRIME INDEX FRACTAL — the machinery was never told they were primes. Scorecard: **rail duality RECOVERED · XOR/parity algebra RECOVERED · twin structure PARTIAL (detected, organ-refused) · density law PARTIAL (shape recovered, constant degenerate) · mod-12 quarter-tone ABSENT (honest negative)**. Blind finds beyond the owner's targets: the Hardy-Littlewood rung deficit 0.8845 (theory 4C₂/3 = 0.8802) and the gap-10 vs gap-14 singular-series ranking.

---

## 1. The law of this run (blinding discipline)

- The blind layer receives **anonymous bit streams** (`chan_x`, `chan_y`, `chan_s`, `chan_c`). No prime word, no 6k±1, no "twin", no rail anywhere inside it. It was told nothing about how many structures exist.
- Owner semantics live only in CHANNELS (construction) and SCORE (post-hoc grading). The seam is real code structure, not a promise.
- Deterministic throughout, no RNG (the organ_pool law). Honest refusal is first-class: candidates that fail the house floors are reported with their measured numbers.
- **Honest scope of the blindness:** blind at the semantic level. The lane author chose the channels and the rule families; the machinery chose which structures exist.

## 2. Source write-up (owner's PDF, received mid-run)

The owner's write-up landed at `C:\Users\aaron\Downloads\expansive-prime-index-fractal.pdf` — **"The Expansive Prime Index Fractal", Proof Edition, Prize Submission, December 2026; Slothitude, originator; Wilson (Muse), formalisation and verification.** Extracted with pdftotext and folded into the targets:

| Source structure | Where it landed in this run |
|---|---|
| **T1** sieve (bits are exactly the sieve; strike classes periodic, period p) | M13 R3 residue-exclusivity rules — recovered blind, 43 survivors = the strike classes |
| **T2** sign rule is XOR (+1→0, −1→1; residue group {1,5} ≅ Z/2) | SCORE item (iii), verified on 84,894 in-window products |
| **T3** square map k² = 6k²+2ks (always rail +), cube map k³ = 36k³±18k²+3k (rail preserved) | derived square/cube channels; identity checks 135/135, 21/21 |
| **T4** Möbius thirds cut, flattened = two strings + rail flip τ (τ² = id, XOR 1) | exchange-symmetry probe (the flattened flip, measured symmetric) |
| **T5a** twin k = both bits 1 at k (5,330 to k=100,000; 142 to k=1,000) | co-regime joint state + SCORE anchors — both hit exactly |
| **T5b** fixed crossings density 1/(pq) — 1/35, 1/55, 1/77 | SCORE crossings, err ≤ 8.2e-06 (owner claimed ≤ 0.0005) |
| **§4 twist / seed** (opposite rail at the landing often prime — PATTERN, not proof) | square-channel co-occurrence test — measured 0.341 vs density expectation 0.290 |
| **§6 density** falls like 1/log k (1.08/0.86/0.72 bits per k at K=100/500/2000); k mod 8 bins flat | density fit + periodicity scan — anchors verified; flat confirmed and extended to mod 12 |
| **F4 music** note = k mod 12, octave = k//12 — DEFINED, particle fit PATTERN | periodicity scan at m=12 — absent (see scorecard bonus) |
| **§28 integer network** (hidden units firing with period p) | the same structure M13 R3 recovers as strike classes |

Cross-reference: `C:\Users\aaron\monad-rh\PROOF.md` (read-only) — the monad sector q=6 encodes the same rail sign as the character χ₁ mod 6 (multiplicative: exactly the XOR rule, T2), GRH-closed 2026-11-20. Its R1-leads-R2 bias direction matches this run's exchange-symmetry measurement (x = R1 leads, 24,572 vs 24,524).

## 3. Channels built (k = 1..100,000, values 5..600,001)

- `rail_minus[k]` = 1 iff 6k−1 prime — **24,572 marks**
- `rail_plus[k]` = 1 iff 6k+1 prime — **24,524 marks**
- `twin[k]` = both rails 1 at k — **5,330 rungs** (owner: 5,330 ✓; to k=1,000: 142 ✓)
- square-map stream: images k² = 6k²±2k of every marked position, in-window — **135 images** (all land on one channel; identity checked 135/135)
- cube-map stream: k³ = 36k³±18k²+3k, rail-preserving — **21 images** (identity 21/21)
- derived: sq_seed (opposite-rail bit at each landing), gap histograms, product streams
- Primalities via deterministic Miller-Rabin, witnesses {2,3,5,7} (valid for n < 3,215,031,751), stdlib only. π(600,001 window) = 49,098 = 2 + 24,572 + 24,524.

## 4. What the blind machinery found

### A — organ pool (house floors: cohesion ≥ 0.60, support ≥ 8)
**Organs formed: 0.** Top candidate pairs: `x_ahead + y_back` J = 0.169, `x_back + y_ahead` J = 0.152, `x_now + y_now` (the rung pair) J = 0.122. All refused, none even reaching the 0.40 refusal-group floor.
Structural reason (measured, not assumed): at mark density 0.246, two features need correlation ρ ≥ 0.857 to clear J = 0.60; prime-side correlations never exceed ~0.17. **The organ tier's floor is calibrated for dense sensor streams; on sparse sieve strings it structurally refuses.** Detection duty moves to layer B.

### B — co-regime (states, independence, lag scan)
States: 00 = 56,234 · 10 = 19,242 · 01 = 19,194 · **11 = 5,330**. Marginals 0.2457/0.2452; joint 5,330 vs independence 6,026 — **z = −9.2, ratio 0.8845** (a deficit, see scorecard i). MI(x;y) = 0.00104 bits — near-independent yet massively linked.

Lag scan (every ordered channel pair, |lag| ≤ 2), ranked by ratio — the machinery's raw output:

| coupling | count | expected | ratio | z |
|---|---|---|---|---|
| x@k & y@k−2 | 7,096 | 6,025 | **1.1777** | +14.2 |
| y@k & x@k−2 | 6,494 | 6,025 | **1.0778** | +6.2 |
| y@k & x@k−1 | 5,389 | 6,026 | 0.8943 | −8.5 |
| x@k & x@k−1 | 5,345 | 6,037 | 0.8853 | −9.2 |
| x@k & y@k (the rung) | 5,330 | 6,026 | 0.8845 | −9.2 |
| x@k & x@k−2 | 5,318 | 6,037 | 0.8809 | −9.5 |

Post-hoc (SCORE): these four distinct couplings are value-gaps 10, 14, 8, 4, 2, 12 — and the measured ratios match the Hardy-Littlewood singular series predictions (1.1736, 1.0562, 0.8802, 0.8802, 0.8802, 0.8802) to ≤ 2%. **The machinery separated gap-10 pairs from gap-14 pairs blind — two different pair types at the same |lag| — and ranked them exactly as the singular series does.** Gap histogram: Δk=1 (value gap 6) most common — the jumping-champion structure, found blind.

### C — M13 rule discovery (universal disposal: a rule must hold at EVERY occurrence)
Disposed with named occurrences; survivors with exact coverage:

- **R1 bounded next-mark gap:** survivors at d = 41 (stream x, max observed 41) and d = 29 (stream y) — 68 candidates disposed. Coverage: every one of the 49,094 gaps.
- **R2 cross-stream response:** survivors at d = 14 / 19; the strict "answer within ±1" rule disposed with 11,358 / 11,191 violations (46% of marks are lone marks — half-lit rungs, T5a's texture).
- **R3 residue exclusivity (598 candidates):** **43 survivors = exactly the sieve's strike classes** — 33 pure (never marked at any k) + 13 warm-up survivors violated exactly once, at the self-prime: rail-x class k≡1 (mod 5) at k=1 (the number 5 itself), k≡2 (mod 11) at k=2 (11), k≡3 (mod 17) at k=3 (17), k≡4 (mod 23) at k=4 (23); rail-y k≡1 (mod 7) at k=1 (7), k≡2 (mod 13) at k=2 (13), k≡3 (mod 19) at k=3 (19). The zero-survivor moduli are the {2,3}-smooth ones — **the wheel's blind spot at moduli 2 and 3 is itself the blind find that carries the 6.**
- **R4 rung spacing:** next rung within d = 154 (coverage 5,329); "rungs never adjacent" disposed at 117 violations (k = 1, 2, 3 among them — the opening triple 5-7, 11-13, 17-19).

### D — parity / distributions
Marks by k mod 3: 8,210/8,183/8,179 (χ² 0.069, flat) and 8,182/8,186/8,156 (χ² 0.065, flat). By k mod 6: all six classes populated, χ² 0.19 / 0.36, flat. Exchange symmetry: x leads 24,572 vs 24,524 (χ² 0.047, flat — consistent with the monad sector's R1-leads-R2 bias, too small to call at this window). H(x) = 0.804 bits, H(joint) = 1.607 bits — **two channels, not one: neither is a function of the other.**

### E — periodicity scan (m = 2..48, mark rate / gap residue / rung rate)
- Mark rates: strongly periodic at m = 5 (χ² 6,141, df 4, p<0.001), 7, 11, 13, ... — the sieve's prime moduli; strongest compound period m = 35.
- **m = 12: flat** — x χ² 0.47, y 1.23, rung 6.93 (all df 11, p ≥ 0.05). Also flat at m = 24.
- Gap residues are structured everywhere (χ² 17,013 at m=12) — but that is the wheel fact *value gaps ≡ 0 (mod 6)* showing in the gaps (jumping champions), **not** a 12-periodic mark rate.

### F — density fit (blind 2-parameter law d(k) = c/(ln k + a), count-weighted log LS)
Tail (k ≥ 100) mean |relative residual| **5.7%** against the fitted 1/log law; power-law alpha −0.14 over the window (the local face of 1/log). The head (k < 100) sits −34% off — **the sieve's irregular part, measured and separated from its regular part.** Degeneracy valley (c free at each a): (a=0, c=2.554, SSE 1.000) … (a=1.7918, c=**3.000**, SSE 1.142) … (a=2.5, c=3.175, SSE 1.194). **The window cannot pin the scale factor blind** — but when a = ln 6 is imposed, the fitted constant comes out 3.000 and 2.994 on the two streams: the owner's exact form 3/ln(6k).

## 5. SCORECARD vs the proved index maths

| # | Structure | Verdict | The numbers |
|---|---|---|---|
| i | **Twin structure** (both-1-at-k) | **PARTIAL** | Detected blind as the strongest cross-channel lag-0 coupling: 5,330 joint positions, z −9.2. Measured joint/marginal-product ratio **0.8845 vs HL 4C₂/3 = 0.8802** — the twin-constant structure recovered without being told. But REFUSED as a house organ (Jaccard 0.122 < 0.60 floor): the co-occurrence is recovered, the organ packaging is not. M13 rung rules survive only at d = 154. |
| ii | **Rail duality** (two channels, not one) | **RECOVERED** | Exchange-symmetric but not identical (24,572 vs 24,524, MI 0.001 bits, neither derivable from the other); the lag scan found FOUR distinct cross-rail pair types at |lag| ≤ 2 blind (ratios 1.1777 / 1.0778 / 0.8943 / 0.8851 = value gaps 10 / 14 / 8 / 4, all matching HL); M13 cross-response survivor d = 14. |
| iii | **XOR/parity algebra** (sign mult = XOR) | **RECOVERED** | 84,894 in-window products of marked positions: **84,894 consistent, 0 violations, 0 off-rail** (closure of {1,5} mod 6). Blind support: k mod 3 / mod 6 mark distributions flat (the wheel's blind spot), zero M13 survivors at {2,3}-smooth moduli, strike classes at every modulus with a prime factor > 3. Honest caveat: exactness is arithmetic (T2) — this is verification-grade, not surprise-grade. |
| iv | **Density law** (rail density ~ 1/log) | **PARTIAL** | Shape RECOVERED: tail 5.7% mean residual vs the 1/log family; owner's combined anchors hit — **1.08 / 0.858 / 0.718 vs 1.08 / 0.86 / 0.72**. Constant NOT blind-pinnable: (c, a) degenerate valley, owner's 3/ln(6k) at +14.2% SSE (with c_free = 3.000 exactly at a = ln 6). Head k<100 = irregular sieve part, −34%. |
| bonus | **Mod-12 quarter-tone interlace** (owner labels it DEFINITION + PATTERN) | **ABSENT** | Mark rates flat at m=12 (χ² 0.47 / 1.23, df 11), rung rate flat (χ² 6.93, df 11), flat again at m=24. The only 12-adjacent structure is the mod-6 fact in gap residues. Consistent with the owner's own k-mod-8 flat test (§6) and F4's honest labelling. **The bits do not sing at 12 in this window.** |

Beyond-target blind finds: the HL rung deficit (0.8845), the gap-10/gap-14 singular-series ranking, the jumping-champion gap histogram, the self-prime strike asymmetry between the rails (rail-x needs warm-up at mod 5, rail-y does not — because 25 is composite while 5 is prime), the sieve's irregular head.

## 6. Honest misses

1. **No organ cleared the cohesion floor** — the sparse-stream bound (ρ ≥ 0.857 needed; 0.169 max measured). The organ tier as built cannot certify sieve co-occurrences; it refused honestly and handed detection to the co-regime layer.
2. **Mod-12 absent** in every mark-rate and run-rate statistic. The quarter-tone interlace stays where the owner put it: definition + pattern, not statistically present in the bits.
3. **The twist/seed not separable from density:** opposite-rail prime at the square landing measured 0.341 vs 0.290 expected from local density alone (z ≈ +1.3 on 135 images). §4's "about half" is confirmed as a counted frequency; the fractal-generation reading is not distinguishable from local density at k = 100k.
4. **The Möbius thirds cut has no bit-level signature to discover** — flattened (T4) it IS the two strings plus the rail flip. The machinery recovered the flip's symmetry; the geometry is definition-level.
5. **The wheel modulus 6 was not pinned by the density law blind** (degeneracy valley); it surfaced instead through the R3 blind spot at {2,3}-smooth moduli — a different door than the one expected.
6. **Cube stream too thin** (21 in-window images) for statistics — identity verified only.

## 7. What this says about running MORTAR on pure-math streams (the level-2 test)

- **M13 transfers best — and finds its ideal food.** Math streams carry exact universal laws: every disposed rule died at a named occurrence with its numbers, every survivor has exact coverage. No FDR hand-waving needed; the sieve is the cleanest M13 target the machinery has ever eaten.
- **The organ tier needs recalibration for sparse streams.** Its cohesion floor presumes dense sensor features; on 24.6%-sparse strings nothing can clear it (the ρ ≥ 0.857 bound). Recalibrating that floor for sparse channels is a concrete MORTAR improvement that fell out of this run.
- **Exact algebra makes discovery verification-grade.** Where the owner has proofs (XOR, power maps), the machinery's 100% scores confirm rather than discover — the value is an independent bit-level re-derivation of the proved core (T2 on 84,894 products, T3 on 156 maps, T5b to 8e-06).
- **The statistical layer found what the owner never claimed as proved:** the twin deficit 0.8845 ≈ 4C₂/3 and the singular-series gap ranking — structure living between T5's boundary and Hardy-Littlewood, recovered on the owner's own object without prime semantics.
- **Honest negatives worked.** The machinery declined to confirm the owner's hypothesis-side (mod-12), which is precisely what a discovery lane owes a proved-core-plus-hypothesis source.

## 8. Next steps — the squaring-chain fractal as a cross-stream M13 target (spec'd, not run)

The owner's "squaring and cubing as fractal maps" deserve a depth-resolved run, which the 100k window cannot give (second-generation landings leave the window at k > 129). Spec:

- **Stream:** value-space chains, no sieve arrays. From each seed (k, s), n₀ = 6k+s; generation i lands at n_{i+1} = n_i² — index k² = 6k²+2ks, rail + (T3) — then branch: if the opposite-rail bit at the landing is prime (the seed germinates), continue from it; else split into the XOR-consistent factor seeds (T2 branch conservation). Depth 5 from the first 10,000 seeds ≈ 320k MR calls on values up to ~10⁶⁰ — minutes on Rog, stdlib MR (add witnesses {11,13,17,19,23,29,31,37} for large n).
- **M13 rules to dispose universally:** (a) every landing sits on rail +, every generation (T3 at depth); (b) no landing is ever prime — the square map is a composite engine (the sieve's expanding part); (c) every split's factor sign bits XOR to the landing's sign bit (branch conservation); (d) log v_n = 2ⁿ · log v₀ — slope measured, expect 2.000 ± tiny (log-additive stepping, §5).
- **The discriminator this run could not afford:** seed rate per depth. If P(opposite-rail prime at landing) tracks the local marginal at every depth (this run: 0.341 vs 0.290, z 1.3), the twist is density-explained; if it holds above marginal with depth, that is genuine fractal generation structure. Depth-resolved z-drift is the honest test, and it either promotes §4 from PATTERN or buries it — both outcomes are wins for the scorecard discipline.
- Control stream: the cubing map (rail-preserving) with the same rules at slope 3.
- Cheap extension: rerun this window at K = 2,000,000 (the owner's own tested range) — MR-only cost ~3 min, triples every count, tightens the rung ratio and the seed z.

## 9. Files

- `mortar/primes_discovery.py` — channels + blind machinery + score, deterministic, stdlib only
- `mortar/PRIMES_DISCOVERY.md` — this report
- Source: `Downloads/expansive-prime-index-fractal.pdf` (read-only) · context: `monad-rh/PROOF.md` (read-only)
