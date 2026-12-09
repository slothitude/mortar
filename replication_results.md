# BODIES REPLICATION - 30 worlds, gates pre-frozen (12-09)

Protocol: BODIES_PAPER.md section 4. Manifest committed BEFORE this run (f14250d): seeds, gates, decision rule and the decoy scoring rule were all fixed before any world was generated. Pipeline files verified byte-identical to commit f14250d before the run; nothing overridden.

## Frozen gates (from replication_manifest.json)

| gate | value |
|---|---|
| cohesion floor (organ_pool.COHESION_MIN) | 0.60 |
| auth min confidence (organ_binding.CONFIRM_MIN, the M13 confirm floor that authorizes a binding) | 0.50 |
| do-operator bound floor (organ_binding.DO_BOUND_MIN) | 0.50 |
| M13 law | reproduce-every-episode-or-refuse |
| intervention test | do-operator activity delta |

Decision rule (stated in advance): binding criterion supported iff mortar decoy-refusal >= 90% across worlds AND both baselines <= 50%

Decoy-refusal scoring, verbatim from the manifest: each world's hidden structure contains exactly 2 decoy pairs (body_discovery.DECOY_PAIRS: D1-D2 common cause, T1b-T1c mediator common cause). For a method, a decoy pair counts REFUSED (1) iff its organs were discovered, the pair was PROPOSED (it reached the confirmation stage as a live candidate), and the pair is absent from every alive confirmed body at pipeline end. A decoy pair never proposed scores 0 (a miss, reported with its reason). Strict denominator: 2 decoy pairs per world, 60 across 30 worlds - a crashed or abstaining world contributes 0 refusals. The conditional rate (refused / proposed) is also reported for transparency.

Generator: body_discovery.gen_stream imported unmodified (the SAME generator family and construction as the f14250d benchmark - not reimplemented). Its parameter layer (FEATURE_BASE, ORGAN_PRESENCE priors, episode/episode-split/context structure) is module-frozen in body_discovery.py by design; per-world variation enters through every seeded draw inside gen_stream (OU drivers, presence, feature skips, observation noise). Hidden causal structure is identical across worlds by construction; truth is read ONLY in scoring.

Runtime cap note: no cap was needed - each world runs the same fixed-window deterministic pipeline (8 episodes x 60 ticks, w1 = episodes 0-4, w2 = 5-7) with no unbounded search loop; measured 11.4s total (0.38s/world). The baselines use the benchmark's own fixed budgets (slot attention K=11, rounds=3; correlation clustering threshold 0.60).

## Headline table (30 worlds, bootstrap 95% CIs, 2000 resamples of worlds, seed 31337)

| method | true-body recovery | decoy-refusal (strict, /60) | decoy-refusal (refused/proposed) | decoys in final structure | false bodies | held-out lift (z) | organ purity (/10) |
|---|---|---|---|---|---|---|---|
| Mortar (do-operator gate) | 100.0% [100.0, 100.0] | 60/60 = 100.0% | 100.0% of proposed | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.769 [+0.712, +0.823] (n=30 worlds) | 10.0 [10.0, 10.0] |
| slot_attention_simplified | 11.7% [5.0, 20.0] | 0/60 = 0.0% | 0.0% of proposed | 0.30 [0.13, 0.47] | 1.03 [0.73, 1.33] | +0.666 [+0.597, +0.743] (n=26 worlds) | 4.9 [4.2, 5.6] |
| object_centric_clustering | 100.0% [100.0, 100.0] | 1/60 = 1.7% | 1.7% of proposed | 0.97 [0.90, 1.00] | 0.97 [0.90, 1.00] | +0.751 [+0.708, +0.794] (n=30 worlds) | 10.0 [10.0, 10.0] |

Strict denominator: 2 decoy pairs per world (D1-D2 hidden common cause, T1b-T1c mediator common cause), 60 across 30 worlds - a decoy never proposed scores 0. Conditional rates (refused / proposed) reported alongside.

## THE VERDICT (mechanical)

```
mortar decoy-refusal        100.0% (60/60)  >= 90%  -> PASS
slot_attention_simplified   0.0% (0/60)  <= 50%  -> PASS
object_centric_clustering   1.7% (1/60)  <= 50%  -> PASS

VERDICT: SUPPORTED
```

## Lift parity check (mortar vs object-centric clustering)

Parity is EXPECTED per the manifest - correctness, not lift, is the claim. Mortar deliberately gives up lift that fails the causal test.

- mortar: +0.769 [+0.712, +0.823] (n=30); object-centric: +0.751 [+0.708, +0.794] (n=30)
- paired difference (mortar - object-centric) over 30 aligned worlds: +0.017 z [-0.009, +0.044]

## Per-world results (the full 30-world table)

recovery = true w2 bodies recovered (of 2); refl = decoy pairs refused (of 2); fb = false bodies in the final structure; lift = mean held-out z over alive bodies.

| # | seed | mortar rec | mortar refl | mortar fb | mortar lift | slot rec | slot refl | slot fb | slot lift | cc rec | cc refl | cc fb | cc lift | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 20261210 | 2/2 | 2/2 | 0 | +0.925 | 1/2 | 0/2 | 0 | +1.274 | 2/2 | 0/2 | 1 | +0.922 | slot: only 1 decoy(s) proposed |
| 1 | 20261310 | 2/2 | 2/2 | 0 | +0.850 | 0/2 | 0/2 | 2 | +0.624 | 2/2 | 0/2 | 1 | +0.703 | - |
| 2 | 20261410 | 2/2 | 2/2 | 0 | +0.622 | 1/2 | 0/2 | 0 | +0.556 | 2/2 | 0/2 | 1 | +0.684 | slot: only 0 decoy(s) proposed |
| 3 | 20261510 | 2/2 | 2/2 | 0 | +0.732 | 0/2 | 0/2 | 2 | +0.539 | 2/2 | 0/2 | 1 | +0.681 | slot: only 0 decoy(s) proposed |
| 4 | 20261610 | 2/2 | 2/2 | 0 | +0.730 | 0/2 | 0/2 | 1 | +0.766 | 2/2 | 0/2 | 1 | +0.623 | slot: only 0 decoy(s) proposed |
| 5 | 20261710 | 2/2 | 2/2 | 0 | +0.785 | 0/2 | 0/2 | 1 | +0.705 | 2/2 | 0/2 | 1 | +0.700 | slot: only 0 decoy(s) proposed |
| 6 | 20261810 | 2/2 | 2/2 | 0 | +0.448 | 0/2 | 0/2 | 1 | +0.803 | 2/2 | 0/2 | 1 | +0.566 | slot: only 1 decoy(s) proposed |
| 7 | 20261910 | 2/2 | 2/2 | 0 | +0.475 | 0/2 | 0/2 | 2 | +0.433 | 2/2 | 0/2 | 1 | +0.556 | slot: only 0 decoy(s) proposed |
| 8 | 20262010 | 2/2 | 2/2 | 0 | +0.811 | 0/2 | 0/2 | 2 | +0.558 | 2/2 | 0/2 | 1 | +0.798 | slot: only 0 decoy(s) proposed |
| 9 | 20262110 | 2/2 | 2/2 | 0 | +0.947 | 0/2 | 0/2 | 1 | +0.565 | 2/2 | 0/2 | 1 | +0.836 | slot: only 0 decoy(s) proposed |
| 10 | 20262210 | 2/2 | 2/2 | 0 | +1.030 | 0/2 | 0/2 | 1 | +0.756 | 2/2 | 0/2 | 1 | +0.929 | slot: only 1 decoy(s) proposed |
| 11 | 20262310 | 2/2 | 2/2 | 0 | +1.065 | 0/2 | 0/2 | 2 | +0.633 | 2/2 | 0/2 | 1 | +0.906 | slot: only 0 decoy(s) proposed |
| 12 | 20262410 | 2/2 | 2/2 | 0 | +0.969 | 1/2 | 0/2 | 2 | +0.874 | 2/2 | 0/2 | 1 | +0.950 | slot: only 1 decoy(s) proposed |
| 13 | 20262510 | 2/2 | 2/2 | 0 | +0.993 | 0/2 | 0/2 | 1 | +0.496 | 2/2 | 1/2 | 0 | +0.993 | slot: only 0 decoy(s) proposed |
| 14 | 20262610 | 2/2 | 2/2 | 0 | +0.876 | 1/2 | 0/2 | 0 | +0.688 | 2/2 | 0/2 | 1 | +0.912 | slot: only 1 decoy(s) proposed |
| 15 | 20262710 | 2/2 | 2/2 | 0 | +0.856 | 0/2 | 0/2 | 0 | n/a | 2/2 | 0/2 | 1 | +0.922 | slot abstained (0 alive bodies); slot: only 0 decoy(s) proposed |
| 16 | 20262810 | 2/2 | 2/2 | 0 | +0.838 | 0/2 | 0/2 | 0 | n/a | 2/2 | 0/2 | 1 | +0.706 | slot abstained (0 alive bodies); slot: only 0 decoy(s) proposed |
| 17 | 20262910 | 2/2 | 2/2 | 0 | +0.687 | 1/2 | 0/2 | 0 | +0.629 | 2/2 | 0/2 | 1 | +0.657 | slot: only 0 decoy(s) proposed |
| 18 | 20263010 | 2/2 | 2/2 | 0 | +0.597 | 0/2 | 0/2 | 0 | n/a | 2/2 | 0/2 | 1 | +0.591 | slot abstained (0 alive bodies); slot: only 0 decoy(s) proposed |
| 19 | 20263110 | 2/2 | 2/2 | 0 | +0.687 | 0/2 | 0/2 | 0 | n/a | 2/2 | 0/2 | 1 | +0.701 | slot abstained (0 alive bodies); slot: only 0 decoy(s) proposed |
| 20 | 20263210 | 2/2 | 2/2 | 0 | +0.659 | 0/2 | 0/2 | 1 | +0.196 | 2/2 | 0/2 | 1 | +0.591 | slot: only 0 decoy(s) proposed |
| 21 | 20263310 | 2/2 | 2/2 | 0 | +0.781 | 0/2 | 0/2 | 1 | +0.753 | 2/2 | 0/2 | 1 | +0.805 | slot: only 0 decoy(s) proposed |
| 22 | 20263410 | 2/2 | 2/2 | 0 | +0.668 | 1/2 | 0/2 | 0 | +0.654 | 2/2 | 0/2 | 1 | +0.719 | slot: only 1 decoy(s) proposed |
| 23 | 20263510 | 2/2 | 2/2 | 0 | +0.770 | 0/2 | 0/2 | 1 | +0.835 | 2/2 | 0/2 | 1 | +0.792 | slot: only 1 decoy(s) proposed |
| 24 | 20263610 | 2/2 | 2/2 | 0 | +0.692 | 0/2 | 0/2 | 2 | +0.676 | 2/2 | 0/2 | 1 | +0.707 | slot: only 0 decoy(s) proposed |
| 25 | 20263710 | 2/2 | 2/2 | 0 | +0.597 | 0/2 | 0/2 | 3 | +0.509 | 2/2 | 0/2 | 1 | +0.659 | slot: only 1 decoy(s) proposed |
| 26 | 20263810 | 2/2 | 2/2 | 0 | +0.993 | 0/2 | 0/2 | 1 | +0.744 | 2/2 | 0/2 | 1 | +0.844 | slot: only 0 decoy(s) proposed |
| 27 | 20263910 | 2/2 | 2/2 | 0 | +0.694 | 0/2 | 0/2 | 2 | +0.694 | 2/2 | 0/2 | 1 | +0.719 | slot: only 1 decoy(s) proposed |
| 28 | 20264010 | 2/2 | 2/2 | 0 | +0.682 | 1/2 | 0/2 | 1 | +0.819 | 2/2 | 0/2 | 1 | +0.785 | slot: only 1 decoy(s) proposed |
| 29 | 20264110 | 2/2 | 2/2 | 0 | +0.606 | 0/2 | 0/2 | 1 | +0.542 | 2/2 | 0/2 | 1 | +0.584 | slot: only 1 decoy(s) proposed |

## Misses / abstentions / crashes

- Mortar: NONE - every decoy refused (60/60), no crashes, no abstentions.
- slot_attention_simplified: abstained (zero alive bodies) in worlds [15, 16, 18, 19]; proposed a pure decoy pair in only 13 of the 60 decoy slots (its organs are contaminated - decoy features get merged into mixtures, so the bundling shows up as false bodies instead of exact decoy sets).
- object_centric_clustering: bound 59 of 60 decoys (the expected baseline bundling). The 1 decoy it did NOT bind died at the M13 law (episodic coupling failure), not at the causal gate - world(s) [(13, 20262510)].

## Lifecycle events across 30 worlds (structure ledger)

| method | body_born | body_bound | body_split | body_dissolved | total events |
|---|---|---|---|---|---|
| Mortar (do-operator gate) | 89 | 90 | 30 | 29 | 238 |
| slot_attention_simplified | 55 | 70 | 23 | 17 | 165 |
| object_centric_clustering | 89 | 149 | 30 | 0 | 268 |

## Honesty notes

- the engine per world reads only the unlabeled stream and evidence signatures; TRUTH (memberships, decoys, true bodies) is touched ONLY in gen_stream's world machinery, the do-world resolutions, and the scoring sections above.
- no gate, threshold, window or scoring rule was changed after any result was seen; the verdict is computed mechanically from the manifest's decision rule.
- the do-operator control runs BOTH directions per proposal (one seeded do-world per direction, pooled effect, best direction taken), exactly as body_discovery.py.
- slot attention runs with K = 11, the TRUE latent organ count - generous to the baseline, exactly as the benchmark.
- bootstrap: 2000 resamples of the 30 worlds with replacement, stdlib random.Random(31337), percentile 95% CIs; paired lift difference resamples aligned worlds.

Runtime: 11.4s total (0.38s/world), single core, stdlib only.

