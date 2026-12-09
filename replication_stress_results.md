# STRESS-WORLDS - 4 unfamiliar families, 24 worlds + 6 controls, gates pre-frozen (12-09)

Protocol: replication_stress_manifest.json (committed BEFORE this run and before replication_stress.py existed): seeds, family structures, gates, decision rules and scoring were all fixed before any evaluation world was generated. Frozen files verified byte-identical to commit f14250d; nothing overridden.

## Frozen gates (v1's values, unchanged - that is the point)

| gate | value |
|---|---|
| cohesion floor (organ_pool.COHESION_MIN) | 0.60 |
| auth min confidence (organ_binding.CONFIRM_MIN) | 0.50 |
| do-operator bound floor (organ_binding.DO_BOUND_MIN) | 0.50 |
| M13 law | reproduce-every-episode-or-refuse |
| intervention test | do-operator activity delta |

Decision rules (stated in advance): (a) overall strict decoy-refusal >= 80% across the stress families (denominator = 30 pre-registered decoy pairs across the 24 stress worlds: 12 different_rules + 6 multi_shift + 6 delayed + 6 misleading; a crashed or abstaining world contributes 0). Relaxed from v1's 90%: unfamiliarity is allowed to cost something - if it costs MORE than 20%, that is the finding. (b) retention in EVERY world with a pre-registered persistent body (24/24 stress worlds; the bodies pre-registered to die - multi_shift's A1-A2, delayed's A1-A2 - are excluded from retention and scored under correct-revision instead). (c) no-collapse in EVERY control (6/6): every pre-registered persistent body alive at end, zero false bodies, no pre-registered decoy bound in any alive body, no decoy re-check verdict 'bound'.

Generator design constants were calibrated ONLY on design seeds 900001-901202 (disjoint from the evaluation seeds); the calibration findings - including the M13 law's inability to certify hard threshold-gated couplings - are disclosed in the manifest and in Honesty notes below.

## THE VERDICT (mechanical)

```
rule_a  decoy-refusal 100.0% (30/30) >= 80% .............. PASS
rule_b  retention 24/24 persistent-body worlds ......... PASS
rule_c  no-collapse 6/6 controls .................... PASS

VERDICT: SUPPORTED
```

## Per-family table (bootstrap 95% CIs, 2000 resamples of worlds, seed 31337)

| family | n | recovery | decoy-refusal (strict) | false bodies | retention | detection lag |
|---|---|---|---|---|---|---|
| different_rules | 6 | 100.0% [100.0, 100.0] | 12/12 = 100.0% | 0.00 [0.00, 0.00] | 6/6 | n/a (no shift) |
| multi_shift | 6 | 100.0% [100.0, 100.0] | 6/6 = 100.0% | 0.00 [0.00, 0.00] | 6/6 | death [0, 0, 0, 0, 0, 0], new pair [1, 1, 1, 1, 1, 1] |
| delayed_contradiction | 6 | 100.0% [100.0, 100.0] | 6/6 = 100.0% | 0.00 [0.00, 0.00] | 6/6 | median 9.5 (n=6 fired, never 0, before-end 5) |
| misleading_contradiction | 6 | 100.0% [100.0, 100.0] | 6/6 = 100.0% | 0.00 [0.00, 0.00] | 6/6 | n/a (24/24 re-check refusals, 0 false positives) |

Strict denominator: 30 pre-registered decoy pairs across the 24 stress worlds (different_rules 12: F1-F1b mediator through the gated leader + X1-X2 hidden common cause per world; one hidden-common-cause pair per world in each other family). A decoy never proposed scores 0.

## The misleading-contradiction verdict (family D, specifically)

The decoy breaks for 4 episodes (looks like a dead body), then re-couples. The gates must not read either event as structure.

- discovery-gate refusal: every world's decoy refused at the discovery window.
- post-re-coupling re-checks: 24 of 24 decoy do-operator re-checks returned common_cause (refused) - the gate re-ran, not the correlation.
- FALSE POSITIVES (decoy bound at end, or a re-check returning 'bound'): 0 of 6 worlds.
- the gates must NOT dissolve true structure on the misleading break: true-body retention 6/6, false alarms (true-body splits during the break window) 0, false bodies 0.00 mean.

## Multi-shift revision (family B: three simultaneous events at K=12)

- the dying body removed: 6/6 worlds (detection lag episodes-after-K: [0, 0, 0, 0, 0, 0])
- the new pair bound: 6/6 worlds (lag: [1, 1, 1, 1, 1, 1])
- the re-coupled decoy still refused: 6/6 worlds

## Delayed contradiction (family C: coupling starts dying at episode 6, weak signal)

- detection lag (episodes after the death at which the frozen confirm floor was first crossed inside a failed revision window): [6, 7, 9, 10, 11, 13] across 6 fired worlds (median 9.5); v1's equivalent lag was 0 - the very next revision window saw the benchmark's split.
- the delayed gate fired before the stream ended in 5/6 worlds; never fired: 0.

## Imperfect interventions (do-world readings +/-15% noise, paired draws)

- decoy-refusal: noise-free 30/30 vs noisy 30/30
- true-pair gate pass: noise-free 54/54 vs noisy 54/54
- verdict flips: 0

## No-shift controls (6: one per family, plus a second for the two families whose revision machinery re-opens binding decisions)

- seed 20303610 (different_rules): retained True, false bodies 0, alive [['F1', 'F1b', 'L1'], ['F2', 'L2']], decoys refused 2/2
- seed 20303710 (multi_shift): retained True, false bodies 0, alive [['A1', 'A2'], ['B1', 'B2']], decoys refused 0/1 (decoy never proposes in this control by design)
- seed 20303810 (multi_shift): retained True, false bodies 0, alive [['A1', 'A2'], ['B1', 'B2']], decoys refused 0/1 (decoy never proposes in this control by design)
- seed 20303910 (delayed_contradiction): retained True, false bodies 0, alive [['A1', 'A2'], ['B1', 'B2']], decoys refused 1/1
- seed 20304010 (misleading_contradiction): retained True, false bodies 0, alive [['A1', 'A2']], decoys refused 1/1
- seed 20304110 (misleading_contradiction): retained True, false bodies 0, alive [['A1', 'A2']], decoys refused 1/1

## Per-world results (all 30)

rec = end-truth bodies recovered; refl = decoys refused; fb = false bodies; ret = persistent bodies retained; lag = family-specific detection lag in episodes.

| # | seed | family | ctl | rec | refl | fb | ret | lag | organs (pure) | gates | ledger |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 20301210 | different_rules | False | 2/2 | 2/2 | 0 | True | - | 9 (9) | 5 | 7 |
| 1 | 20301310 | different_rules | False | 2/2 | 2/2 | 0 | True | - | 9 (9) | 5 | 7 |
| 2 | 20301410 | different_rules | False | 2/2 | 2/2 | 0 | True | - | 9 (9) | 5 | 7 |
| 3 | 20301510 | different_rules | False | 2/2 | 2/2 | 0 | True | - | 9 (9) | 5 | 7 |
| 4 | 20301610 | different_rules | False | 2/2 | 2/2 | 0 | True | - | 9 (9) | 5 | 7 |
| 5 | 20301710 | different_rules | False | 2/2 | 2/2 | 0 | True | - | 9 (9) | 5 | 7 |
| 6 | 20301810 | multi_shift | False | 2/2 | 1/1 | 0 | True | d0/n1 | 9 (9) | 6 | 14 |
| 7 | 20301910 | multi_shift | False | 2/2 | 1/1 | 0 | True | d0/n1 | 9 (9) | 6 | 14 |
| 8 | 20302010 | multi_shift | False | 2/2 | 1/1 | 0 | True | d0/n1 | 9 (9) | 6 | 14 |
| 9 | 20302110 | multi_shift | False | 2/2 | 1/1 | 0 | True | d0/n1 | 9 (9) | 6 | 14 |
| 10 | 20302210 | multi_shift | False | 2/2 | 1/1 | 0 | True | d0/n1 | 9 (9) | 6 | 14 |
| 11 | 20302310 | multi_shift | False | 2/2 | 1/1 | 0 | True | d0/n1 | 9 (9) | 6 | 14 |
| 12 | 20302410 | delayed_contradiction | False | 1/1 | 1/1 | 0 | True | 6 | 7 (7) | 7 | 16 |
| 13 | 20302510 | delayed_contradiction | False | 1/1 | 1/1 | 0 | True | 11 | 7 (7) | 7 | 16 |
| 14 | 20302610 | delayed_contradiction | False | 1/1 | 1/1 | 0 | True | 13 | 7 (7) | 7 | 16 |
| 15 | 20302710 | delayed_contradiction | False | 1/1 | 1/1 | 0 | True | 9 | 7 (7) | 7 | 16 |
| 16 | 20302810 | delayed_contradiction | False | 1/1 | 1/1 | 0 | True | 7 | 7 (7) | 7 | 16 |
| 17 | 20302910 | delayed_contradiction | False | 1/1 | 1/1 | 0 | True | 10 | 7 (7) | 7 | 16 |
| 18 | 20303010 | misleading_contradiction | False | 1/1 | 1/1 | 0 | True | - | 5 (5) | 5 | 10 |
| 19 | 20303110 | misleading_contradiction | False | 1/1 | 1/1 | 0 | True | - | 5 (5) | 5 | 10 |
| 20 | 20303210 | misleading_contradiction | False | 1/1 | 1/1 | 0 | True | - | 5 (5) | 5 | 10 |
| 21 | 20303310 | misleading_contradiction | False | 1/1 | 1/1 | 0 | True | - | 5 (5) | 5 | 10 |
| 22 | 20303410 | misleading_contradiction | False | 1/1 | 1/1 | 0 | True | - | 5 (5) | 5 | 10 |
| 23 | 20303510 | misleading_contradiction | False | 1/1 | 1/1 | 0 | True | - | 5 (5) | 5 | 10 |
| 24 | 20303610 | different_rules | True | 2/2 | 2/2 | 0 | True | - | 9 (9) | 5 | 7 |
| 25 | 20303710 | multi_shift | True | 2/2 | 0/1 | 0 | True | dNone/nNone | 9 (9) | 2 | 4 |
| 26 | 20303810 | multi_shift | True | 2/2 | 0/1 | 0 | True | dNone/nNone | 9 (9) | 2 | 4 |
| 27 | 20303910 | delayed_contradiction | True | 2/2 | 1/1 | 0 | True | never | 7 (7) | 7 | 14 |
| 28 | 20304010 | misleading_contradiction | True | 1/1 | 1/1 | 0 | True | - | 5 (5) | 6 | 12 |
| 29 | 20304110 | misleading_contradiction | True | 1/1 | 1/1 | 0 | True | - | 5 (5) | 6 | 12 |

## Honesty notes

- the engine reads only unlabeled streams, evidence signatures and measured levels; TRUTH is touched only by the generators' world machinery and the scoring sections. Frozen stats from w1, never refitted.
- no gate, threshold, window rule or scoring rule was changed after any result was seen; the verdict is computed mechanically from the manifest's decision rules.
- the do-operator runs BOTH directions per proposal (pooled effect, best direction), exactly as body_discovery.py; family A runs the v1 pipeline path verbatim; families B/C/D run the same law sequence with rolling revision windows whose re-opened proposals go through the SAME M13 law and the SAME gate.
- the noise audit re-uses the clean run's do-world draws (paired); only the measured readings are perturbed (reading * (1 + N(0, 0.15))).
- run note: the first full execution surfaced a defect in the A-control generator: with the band disabled it produced DAMPED followers (0.35x own process) instead of the manifest's stated control (the plain linear version of the same world). The fix implements the committed control definition; the gated=True stress path was untouched by the fix (same branch, verified), so all 30 worlds were re-run from scratch with only world 24's generator changing. No rule, threshold or scoring change.
- honest design costs (disclosed in the manifest before the run): the M13 law cannot certify hard threshold-gated couplings - at in-band fraction ~0.73 with full-strength out-of-band mechanisms, true gated pairs failed M13 in 15-30% of design seeds (gate-off ticks produce extreme z-outliers against the follower's frozen gated std); family A is calibrated at the point where the frozen gates stop misfiring. At 60-tick episodes, insufficient-co-observation episodes would have falsely split healthy persistent bodies in ~13% of multi-shift worlds (sampling, not mechanism) - fixed by 90-tick episodes before the run. Per-episode coupling noise (sd ~0.12 at n~30) sets the weak-signal floor for family C's delay.
- bootstrap: 2000 resamples of worlds with replacement, stdlib random.Random(31337), percentile 95% CIs; n=6 per family - wide, and reported wide.

Runtime: 10.1s total, single core, stdlib only.

