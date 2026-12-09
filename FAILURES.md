# FAILURES — the registry of where the architecture struggles

2026-12-09. Owner order (via review): "preserve the failures — the storm hidden
inside the dry organs, the transient verb churn and the 329 rejected fragments
are scientifically valuable. They tell you where the architecture struggles."

Failures are first-class research artifacts here (honest silence, abstention
audits, named gaps). Every entry below was swept from the experiment records
and the commit ledger: BODIES_EXPERIMENT.md, PREPOSITION_STARS.md,
BODIES_PAPER.md, replication_results.md, ARCPOSIUM_PAPER.md (§8 + §9),
COMPETITION_PLAN.md, ARC_AGI2_GAP_ANALYSIS.md, the ARC wave reports (commits
6b90a7d, 1402232, 53ff5ff, fcc70c6), experiment 3's honesty report
(bodies_exp3.py, 957e6b5), the contrarian lane (bodies_contrarian.py,
c546df3), and the SWE/verifier/rule-discovery negatives (79f919a, 6d6bf6a,
ed3c525, a9fca29, 400ac72, b1e2ec5).

Per entry: ID · experiment · what failed/was refused · the named reason ·
the evidence · what would close it · status.

**32 entries: 23 OPEN / 9 CLOSED-by-later-work.**

---

## The ARC lane

### F-001 · ARC first attempt — 0/3 with a transform-only vocabulary
- **Experiment**: arc_solve.py STEP 4, seed-42, 3 training tasks, one pass, external scorer (6b90a7d).
- **What failed**: 0/3 — no rule found on any task.
- **Named reason**: "the 93.5% structural class needs GENERATIVE DRAWING" — the transform vocabulary (dihedral/crop/recolor) covers only 6.5% of train pairs (arc_loader survey).
- **Evidence**: commit 6b90a7d; survey table 93.5% structural (ARC-AGI2_GAP_ANALYSIS §2.1).
- **What would close it**: a generative drawing-operator vocabulary.
- **Status**: **CLOSED-by-later-work** — arc_draw.py's 10 drawing operators, rerun 6/10 (1402232).

### F-002 · wave-1 abstentions ×4 — each naming its exact gap
- **Experiment**: arc_solve.py --draw, 10 tasks (6/10), the 4 abstentions (1402232).
- **What failed**: d22278a0 (weave beyond vocabulary, 164 settings searched) · 3631a71a (region-level symmetry fill) · e179c5f4 (wave pattern) · f8b3ba0a (frequency tally).
- **Named reason**: operator-vocabulary gap — no operator class for those four transformations; the M13 law refuses a partial fit instead of guessing.
- **Evidence**: commit 1402232 abstention audit (every abstention names its gap and its search count).
- **What would close it**: the operator classes the abstentions name.
- **Status**: **PARTIALLY CLOSED** — wave-2 built bounce_wave and count_report, which closed e179c5f4 and f8b3ba0a *exactly*; region_symmetry and staircase_weave were built but still abstain (→ F-003). Wave-1 sample rerun 8/10, no regressions (53ff5ff).

### F-003 · wave-2's two remaining abstentions — built, still refused
- **Experiment**: arc_solve.py --wave2, rerun 2/14 (53ff5ff).
- **What failed**: 3631a71a — region_symmetry reproduces only 3/4 train pairs; d22278a0 — staircase_weave lands within 7 cells across all 4 pairs but does not reproduce them.
- **Named reason**: region symmetry: the axis cells follow the underlying texture, not symmetry — symmetry completes only what symmetry constrains. Weave: the spill/hole resolution where weaves meet remains unsymbolized.
- **Evidence**: commit 53ff5ff body, per-operator parameter grids in arc_draw.py.
- **What would close it**: a texture-carrying completion operator (axis cells as evidence, not zeros) and a weave-composition operator; or the AGI-2 probe that says these classes are not worth the operators.
- **Status**: **OPEN**.

### F-004 · wave-2 fresh sample — 0/10 on unseen structural-majority tasks
- **Experiment**: seed-44 structural-majority sample of 10 fresh tasks (53ff5ff).
- **What failed**: 0/10 — every gap named with nearest-miss evidence.
- **Named reason**: fresh structural tasks fall outside even the expanded 14-operator vocabulary; under M13, a near-miss is a refusal, not a guess.
- **Evidence**: commit 53ff5ff; abstention audit prints nearest-miss per task (arc_solve.py run_wave2).
- **What would close it**: the AGI-2 lane's gap analysis per axis (F-008) — vocabulary widening alone is measured to be insufficient.
- **Status**: **OPEN** — this is the honest shape of the ARC problem at scale.

### F-005 · composition — chains rediscover (3/3) but cannot expand (0/2)
- **Experiment**: arc_compose.py, BFS over 1–3-stage chains, M13 at chain level (fcc70c6).
- **What failed**: PHASE B expansion 0/2 — tasks wave-1 abstained on found no fitting chain either. (Rediscovery 3/3; headline 3/5.)
- **Named reason**: the composite space is a declared superset of wave-1 at length 1, so 0/2 means *no stage combination explains the pairs* — depth-3 ceiling untested against deeper interaction, and the four wave-2 operators are not in the stage vocabulary.
- **Evidence**: commit fcc70c6; ARC_AGI2_GAP_ANALYSIS §3.2 (a)–(c).
- **What would close it**: the seed-matched A/B compose run (10 ARC-1 vs 10 new AGI-2 tasks) with the depth-4 re-run to classify each failure as depth gap vs vocabulary gap.
- **Status**: **OPEN**.

### F-006 · the arc_draw.py:675 IndexError — a crash counted honestly as a crash
- **Experiment**: the composition lane's live wave-1 baseline (fcc70c6).
- **What failed**: the shipped wave-1 engine CRASHED (IndexError) on some tasks instead of abstaining.
- **Named reason**: `ground_region_symmetry` indexed `prim[r][c]`, `g[pr][pc]` and the orbit maps `mp[r][c]` with no bounds guards — a grid smaller than the symmetry primitive's frame raised IndexError.
- **Evidence**: arc_draw.py at fcc70c6 (unguarded block at old lines 666–678); arc_compose.py `wave1_abstains` returns None for crashes and main() prints them separately: "skipped (wave-1 engine crashed on them — that lane's in-flight state, not abstentions)".
- **What would close it**: bounds guards + the frame-exit rule ("outside the primitive's frame: unconstrained cell").
- **Status**: **CLOSED-by-later-work** — the region_symmetry bounds fix (674e5f3); HEAD arc_draw.py carries the guards.

### F-007 · the scoring regime forbids abstention — honesty is fatal outward
- **Experiment**: competition rules-lawyering (COMPETITION_PLAN.md §4).
- **What fails**: "predict exactly 2 outputs… if ANY of the 2 matches… otherwise 0" — no abstention channel; a blank scores identically to a wrong answer; no partial grid credit.
- **Named reason**: an evaluation artifact — a regime that prices "I don't know" at exactly a wrong answer has no honesty channel and selects for architectures that always emit (ARCPOSIUM §6).
- **Evidence**: 2026 rules verbatim (03fd370); the 4 wave-1/2 abstentions would be 4 certain zeros as submission behavior.
- **What would close it**: nothing closes the rule; the adopted resolution is the split — abstain inward (fallback selection, budget ranking, disclosed rate), emit best-effort outward, never leave a blank.
- **Status**: **CLOSED-by-later-work** (policy: README ARC chapter; the tension itself remains a paper finding).

### F-008 · ARC-AGI-2's designed axes — two MISSING, one PARTIAL
- **Experiment**: AGI-2 recon, survey + gap analysis per design axis, no solver run (13a06b2).
- **What fails**: (1) **Symbolic interpretation — MISSING**: the adapter renders every symbol as its literal color name; color-as-variable (roles, per-task lexicons) has no representation to hypothesize over. (2) **Contextual rule application — MISSING**: M13 is global by construction; a correct rule that fires on a subset of cells FAILS the all-pairs check because the untouched remainder differs. (3) **Compositional reasoning — PARTIAL**: chains exist, but depth 3 is an untested ceiling, re-entrant rules are outside a straight pipeline, and the wave-2 operators are not in the stage vocabulary.
- **Evidence**: ARC_AGI2_GAP_ANALYSIS §3.1–3.3; the eval set is 99.2% structural at pair level with near-zero color_remap/geometric — the cheap-vocabulary scoring sets are emptied out.
- **What would close it**: the two declared survey-class probes (color-canonicalization; subset-rule 104-check family) to measure whether the gaps are one operator wide or paradigm-wide, then the M3 milestone.
- **Status**: **OPEN** — the single biggest technical gap, a research gap, not an engineering one.

### F-009 · the split-law hazard — ARC-1's eval split is already burned
- **Experiment**: AGI-2 version-overlap check (ARC_AGI2_GAP_ANALYSIS §1.1).
- **What fails**: 376/400 of ARC-1 *evaluating* reappear inside AGI-2 *training*; 6 tasks sit in both public evals, contaminating any ARC-1-vs-AGI-2 comparison by ~5pp on 120 tasks.
- **Named reason**: evaluation artifact — hold-out contamination by dataset version overlap, discovered before it did damage.
- **Evidence**: ID-set intersection in the recon; M5's ±3pp rule.
- **What would close it**: treat `arc_eval/` as spent from the moment the AGI-2 lane opens; clean hold-outs held back by ID from AGI-2's own training pool.
- **Status**: **OPEN** (managed, not solved — the discipline is the mitigation).

---

## The real-English lane

### F-010 · rule discovery on real records — the honest NEGATIVE
- **Experiment**: rule_real.py on the mined real-record wall (ed3c525).
- **What failed**: no rule-like structure found — chains at permutation baseline (p=0.819), endpoints never recur, the domain-coherent pair fully produced by shuffling.
- **Named reason**: three readings, all named: corpus too sparse / sense collapses at operator granularity / wrong mining granularity. "The machinery works — it found nothing correctly." 33.3% cross-wall contamination stands for governance.
- **Evidence**: commit ed3c525; the 1000× permutation null.
- **What would close it**: density or granularity before rule discovery has power on real data — narrowed to a mechanism by F-011.
- **Status**: **OPEN** (superseded in mechanism by F-011, not closed).

### F-011 · M15 clause granularity — the null again, now WITH a mechanism
- **Experiment**: clause_miner.py re-mines the corpus at clause level; rule_real_v2.py re-runs the M13 machinery unchanged (a9fca29).
- **What failed**: 9,868 clause records — graph 59× (8,819 directed edges / 3,093 nouns, 2.85 edges/noun vs 0.68) — and 0 of 42 recurring cross-operator pairs survive the permutation null (best p=0.672; 26/39 proposals at p>0.95, 13 at p=1.000).
- **Named reason**: hub nouns (git commit, index, configuration file) concentrate chains through few mids, so real pairings show LOWER distinct-mid diversity than random pairing — the opposite of what the M13 criterion rewards. Extraction noise from git docstrings ('be merged', 'bundle lists' as subjects) reported as a limitation, not tuned away.
- **Evidence**: commit a9fca29; thresholds picked exactly as M13 picks them, survival line declared up front.
- **What would close it**: the named next lever — operator-typed records (README roadmap) — unproven. If it does not close the gap, the discovery half of the thesis is an artifact of synthetic worlds (ARCPOSIUM F2) and §4.1 gets withdrawn or re-scoped.
- **Status**: **OPEN** — the highest-value open failure in the repo.

### F-012 · organ discovery on REAL data — the honest refusal is the result
- **Experiment**: organs Phase 4 on real telemetry (8c4380f).
- **What failed/was refused**: cpu_load: 2 compartments, confidence WITHHELD (held-out R² negative); memory: UNTESTABLE (constant holdout); disk: INSUFFICIENT_VARIATION refusal; collapse cause UNKNOWN — 0 invented.
- **Named reason**: real-vs-synthetic measured: no input channel, regime shifts, fragile holdout. Synthetic 7/7 (41acc62) does not transfer because real observations lack the planted structure.
- **Evidence**: commit 8c4380f; ARCPOSIUM L5 (the synthetic/real evidence split).
- **What would close it**: a real observation stream with an honest intervention channel (the M12 Lappy-telemetry spine is the closest existing instrument).
- **Status**: **OPEN** — the refusal behavior is correct; the discovery capability on real data is undemonstrated.

### F-013 · function-granularity walls — admitted twice, function-hit never moved
- **Experiment**: function_miner v1 (f71a011), then v2 code-identifier vocabulary (8c15020).
- **What failed**: 299 + 966 patches admitted — function-hit unchanged at 4/12; v2 raised density 5.89→12.31 kw/patch and function-hit still 4/12, an honest zero with per-case diagnosis of all four misses.
- **Named reason**: v1 — gold functions carry no docstrings, so thin patches lose to dense neighbors; v2 — the residual vocabulary gaps, quantified per case. A meta-docstring poisoning bug was found and fixed along the way.
- **Evidence**: commits f71a011, 8c15020; bench held 75/80 throughout.
- **What would close it**: the named next lever — the no-docstring gap law relaxation.
- **Status**: **OPEN**.

---

## The verifier / evaluation lane

### F-014 · the d1-2B verifier — rejected at 63.3%
- **Experiment**: TEV1_BRAIN=systemone, tier-2 eval over 79 rows of real candidates (6d6bf6a).
- **What failed**: revision-1 wording 36/79 = 45.6%; one-allowed-revision 50/79 = 63.3% (gold 87.1%, no_wall 57.9%, wrong_action 10.0%).
- **Named reason**: d1 conflates absent-object with REJECT and wrong-action with UNKNOWN/VERIFIED; crisp criteria are d1's game, exemplar judgment is not; the brain does not follow the trained-prompt fidelity law (documented in the docstring).
- **Evidence**: commit 6d6bf6a; ARCPOSIUM §2 item 4 — small models asked to judge generation inherit generation's failure modes rather than fixing them.
- **What would close it**: it was closed by replacement — serving brain restored to the larger model with fixed few-shot exemplars (d48cbd9).
- **Status**: **CLOSED-by-later-work**.

### F-015 · the 0.5B verifier's measured hallucination — 7.9% no-wall
- **Experiment**: tev1 tier-2 collision-class SFT + eval harness with real candidates (79f919a).
- **What failed**: 7.9% of answers emitted with no wall behind them — hallucination measured, not assumed.
- **Named reason**: a small verifier judging generation inherits generation's failure modes.
- **Evidence**: commit 79f919a; tev1_tier2_eval.py.
- **What would close it**: the gate moved to the larger few-shot brain (d48cbd9) and the V5 object-anchor closed the constants-proof class.
- **Status**: **CLOSED-by-later-work** (the measurement stands as the reason the gate is not a small model).

### F-016 · Brier 0.000 — the calibration plateau, flagged by the repo itself
- **Experiment**: calibration.py Tier-2 bank (ff75442).
- **What failed**: a perfect score that meant nothing — self-consistency, not accuracy.
- **Named reason**: the system's first calibration number was its least meaningful; the honest move was to say so and then build the external one.
- **Evidence**: commit ff75442; README M12 row caveat; ARCPOSIUM §4.4.
- **What would close it**: closed by M14 — external grading against held-out reality, Brier 0.137 vs 0.170 base-rate null, thresholds frozen pre-scoring (39a0d4f).
- **Status**: **CLOSED-by-later-work** (kept in the record as the self-grading trap it is).

### F-017 · the SWE honest ceiling — file-level saturated, exact-patch 0/23
- **Experiment**: Tier C, 23/23 SWE-bench Lite tasks, both arms (b1e2ec5; 400ac72 for Tier B).
- **What fails**: file-hit 83% vs 78% — delta +1, within the noise rule; the discriminating number is fn-hit 61% vs 35% (+6); EXACT patch 0/23 on BOTH arms; navigation-only file wins 0/23.
- **Named reason**: Qwen4's training knowledge saturates file-level on popular repos (sqlfluff, marshmallow, pvlib-python, astroid, pyvista, pydicom), so the A/B cannot cleanly separate navigation from memorization above Tier A; the solver paraphrases, so nothing lands as an exact patch.
- **Evidence**: commit b1e2ec5; tier_c_run.log overall table; the ceiling stated rather than explained away.
- **What would close it**: memory-fresh repos (post-training-cutoff) as the Tier-D instrument.
- **Status**: **OPEN** (evaluation artifact, honestly bounded).

### F-018 · mined edges are proposals — 27% in-world rediscovery
- **Experiment**: edge quality measurement (README roadmap; ARCPOSIUM L8).
- **What fails**: the graph layer runs on partially unverified edges — only 27% of mined edges are rediscovered in-world.
- **Named reason**: mining proposes; nothing in the miner verifies.
- **Evidence**: README roadmap row; ARCPOSIUM L8.
- **What would close it**: traversal plus operator typing upgrading proposals to verified connections — the validity-condition schema is the mitigation, not a solved problem.
- **Status**: **OPEN**.

---

## The bodies / organs lane

### F-019 · experiment 2's supplied cluster counts — a recorded prop
- **Experiment**: the corrected noun/verb model (BODIES_EXPERIMENT.md exp 2).
- **What was missing**: the learner received cluster counts (K) — recorded as a gap in the same paragraph as the result.
- **Named reason**: scaffolding; "recorded as a gap, removed in experiment 3".
- **Evidence**: BODIES_EXPERIMENT.md header; commit ce6e338.
- **What closed it**: experiment 3's unsupervised K — counts EMERGE (noun 9 vs 8 true, verb 6 vs 6 exact; ARI 0.758/0.687) with never a count consulted (957e6b5).
- **Status**: **CLOSED-by-later-work**.

### F-020 · the storm hidden inside the dry organs — the common cause is visible IN the structure
- **Experiment**: experiment 3, honesty report "[the storm's fingerprint]" (957e6b5).
- **What failed**: the hidden batch-level storm (wet-everything batches + tent/jitter wall-boosts) left its fingerprint inside the discovered structure: the DRY organs' memberships span every noun source — storm-wetting events from all 8 sources land in one verb organ.
- **Named reason**: representation gap — the organ representation has no place for a batch-level context variable, so a world mechanism (the storm wets whatever the sentence is about; causally the storm drives both sampling and events) can only appear as membership contamination. The do-operator audit still refuses tent→dry (delta +0.000) because forcing the noun moves nothing — causation is safe, structure is marked.
- **Evidence**: bodies_exp3.py honesty report; STORM_* constants (P_ON 0.18, P_STAY 0.55, vocab rate 0.60); the planted decoy refused (G5).
- **What would close it**: a context/channel variable at the organ layer (batch-level evidence signatures) so the storm is representable as its own organ rather than as contamination — the natural next experiment, owner-directed territory.
- **Status**: **OPEN** — named first by the owner's review; the highest-representation-value open failure.

### F-021 · transient verb churn at the floor — many organs existed, few stayed
- **Experiment**: experiment 3, honesty report "[verb channel churn]" (957e6b5).
- **What failed**: verb organs sit at the cohesion-floor boundary; storm-driven cohesion dips fire split/regroup cycles, so MANY distinct verb organs existed over the stream while the ALIVE count kept returning to the true scale (6).
- **Named reason**: discovery-threshold artifact — the floor that fails loud (F-023's design choice) also churns; turnover is reported, not smoothed away.
- **Evidence**: bodies_exp3.py honesty report; lifecycle ledger: 368 events (organs born 45, merged 209, dissolved 4; bodies born 19, grown 9, dissolved 12); plateau verb K 6 vs 6 exact, ARI 0.687; G1 records "transient peaks".
- **What would close it**: hysteresis on the cohesion floor (merge/split damping) measured against the same 3-seed stability gate — without smuggling the true K in.
- **Status**: **OPEN**.

### F-022 · the junk organ — a live organ that points at nothing
- **Experiment**: experiment 3, evaluation section (957e6b5).
- **What failed**: a junk-vocabulary organ emerged ALIVE over repeated real action keywords from walls outside the six verbs (firstaid, kitchen, circuits, electronics at JUNK_RATE 0.06); it gained no body.
- **Named reason**: the organ layer admits any recurring transformation; "points at nothing" is only visible at the body layer (no lift, no do-effect).
- **Evidence**: bodies_exp3.py junk_organs printout; JUNK_PATCHES table.
- **What would close it**: an organ-level insufficiency signal (evidence diversity / support spread) that demotes content-free organs before they go alive — without breaking the overpartition-fails-loud design.
- **Status**: **OPEN**.

### F-023 · the 329 refused fragments — honest insufficiency at scale
- **Experiment**: experiment 3, gate G9 + honesty report "[insufficient honest]" (957e6b5).
- **What was refused**: 329 candidate clusters (noun + verb) died unpromoted with measured cohesion in the ledger refusals — mostly 1–3-observation typo-fragment leaders that never cleared the floors.
- **Named reason**: discovery-threshold artifact — the overpartition-then-merge method (chosen because underpartition-then-split silently absorbs bridged multi-modal clusters) necessarily produces a large population of loud, honest refusals.
- **Evidence**: bodies_exp3.py G9 ("failures present" would fire at 0 refusals — refusal is load-bearing); the leader-cluster admission rule in the docstring.
- **What would close it**: a measured answer to "how many true concepts were lost?": a recall-vs-floor sweep showing the 329 contain no missed latents at the current floor — the same threshold-sensitivity discipline BODIES_PAPER §3 obligation 4 demands for the decoys.
- **Status**: **OPEN** — preservation of the population is exactly the review's point.

### F-024 · the battery collision — vocabulary alone cannot separate two walls
- **Experiment**: experiment 3, honesty report "[the battery collision]" (957e6b5).
- **What failed**: garage.car battery and battery.battery share their object word in the fleet's walls; their organs MERGE and their bodies translate to one hidden pair.
- **Named reason**: representation gap — the embedding is a bag of wall words; two distinct sources talking about the same object word are indistinguishable at the organ layer. Reported, not hidden.
- **Evidence**: bodies_exp3.py honesty report; the merge ledger events.
- **What would close it**: provenance-aware embeddings (wall/domain identity as a feature) — the same lever as F-020, from the other side.
- **Status**: **OPEN**.

### F-025 · the benchmark lift penalty — correctness bought with +0.777 z
- **Experiment**: the frozen bodies benchmark at f14250d (BODIES_PAPER §2).
- **What failed**: Mortar's held-out lift (+0.625 z) measured BELOW object-centric clustering (+0.676 z) — and the refused decoy alone was worth +0.777 z. Prediction is not causation, with the number attached; owner order: it must NOT be tuned away.
- **Named reason**: a deliberate architectural trade-off, not a bug — at benchmark scale (2 worlds) the causal gate visibly gives up lift.
- **Evidence**: BODIES_PAPER §2 table; §6 preservation law.
- **What closed it**: the pre-registered 30-world replication — lift parity confirmed: paired difference +0.017 z [−0.009, +0.044], interval straddles zero, with decoy-refusal 60/60 and zero false bodies (2a620bd, dead785).
- **Status**: **CLOSED-by-later-work** (the benchmark number stands frozen; the penalty did not replicate).

### F-026 · the contrarian restructure needs the two-window pipeline shape
- **Experiment**: the contrarian lane — learn → contradict → self-restructure, no human naming the change (c546df3).
- **What was learned about failure**: every earlier lane demonstrated only EXPERIMENTER-driven revision (the world was changed and w2 noticed — BODIES_PAPER §3 obligation 4). True self-restructure worked, but only because the pipeline is shaped as two windows: a frozen freeze-window learn, then the revision stage re-checking every binding against the M13 floor in EVERY episode ever observed while discovery re-runs proposals on the new-evidence window alone — which is what makes every ledger event attributable to the contradiction (2/2 halves; control stable).
- **Named reason**: single-window / streaming restructure — the pipeline revising itself inside one continuous window with no window boundary to propose on — was not demonstrated and is not currently expressible.
- **Evidence**: bodies_contrarian.py ACT 1–4 + the draw-neutrality and source-scan disciplines; commit c546df3.
- **What would close it**: a streaming variant (online windows, no freeze) passing the same ACT 4 control — restructure with zero restructure-events when nothing changed.
- **Status**: **OPEN** (a shape constraint on the architecture's strongest claim).

### F-027 · the dynamic organ law under-disCOVERS at low coverage — by design
- **Experiment**: the dynamic organ law k_n(t) (e1b9b58; ARCPOSIUM §3.6).
- **What failed**: at 70% observation coverage the system honestly selected TWO compartments where three exist — the slow compartment had not yet earned discovery.
- **Named reason**: discovery-threshold artifact in the honest direction: "The system should not invent an organ just because we know one exists" — coverage-dependent under-discovery is the price of never inventing.
- **Evidence**: WORLD_MODEL.md §THE DYNAMIC ORGAN LAW; commit e1b9b58; ARCPOSIUM F2 names this as the organ layer's surviving justification if the baselines pass the common-cause test.
- **What would close it**: a coverage ladder (50/60/70/80/90/100%) showing the third compartment appears exactly when its evidence does — the curve is the finding.
- **Status**: **OPEN** (measured property, not yet charted).

---

## The navigation / language lane

### F-028 · pure rotation FAILS one-to-many — the mower hallucination in geometric form
- **Experiment**: the rotation experiments (9974630).
- **What failed**: pure rotation navigates and composes exactly, but two destinations 0.518 units apart cannot both hold under a single rotation — the geometric form of the mower hallucination. (Also measured: Earth/Sky rotations do not commute in 3D, 0.1281 — recorded as confirmation, not a failure.)
- **Named reason**: representation gap in the rotation-only hypothesis; underdetermined destinations.
- **Evidence**: WORLD_MODEL.md §THE ROTATION EXPERIMENTS; rotation_prototype.py; commit 9974630.
- **What closed it**: the graph layer's destination resolution — adopted as the fix, with the family law (R_p(θ, c), context-determined) and the prototype hypothesis as consequences.
- **Status**: **CLOSED-by-later-work** (F4 of ARCPOSIUM §9 remains the kill test for the fix).

### F-029 · sky composition on the real wall — P→N preserved, sense PARTIAL
- **Experiment**: sky_compose, real-preposition algebra on the 150-record wall (38fc454).
- **What failed**: associativity 100/100, identity 14/14, converse 42/42, non-metric confirmed — but SENSE collapses: FROM = away-from AND out-of, with 7 silent cross-domain false joins.
- **Named reason**: the operator vocabulary is coarser than English prepositions; one surface form carries several senses the algebra cannot split.
- **Evidence**: commit 38fc454; sky_algebra verdict SKY-C (080d7cb).
- **What would close it**: sense-split records (one record per sense, the sense discovered from journey context) — the star-grounding lane's machinery applied to operators.
- **Status**: **OPEN**.

### F-030 · preposition stars — two capabilities never demonstrated
- **Experiment**: PREPOSITION_STARS.md, the graph-traversal test (23da184).
- **What failed**: "Inventing a missing relationship — Not demonstrated"; "Discovering preposition stars from raw language — Not tested". The graph was SUPPLIED; the experiment tests navigation, not autonomous discovery.
- **Named reason**: scope honesty — the stars' meanings were later learned from journeys (star grounding, cd4faea: geometry-only prediction 78.9% Earth / 87.9% Sky → 96.9% with distributional features; THROUGH/PAST cell 26.5%), but star DISCOVERY from raw language remains untested.
- **Evidence**: PREPOSITION_STARS.md results table; commit cd4faea.
- **What would close it**: an experiment that mines stars from raw journeys without a supplied graph — the owner's own "next question" extended one step back.
- **Status**: **OPEN** (partially advanced by cd4faea).

### F-031 · the speed claims' honest caveats — rotations bought correctness, not speed
- **Experiment**: experiment 2's speed measurements (ce6e338; BODIES_EXPERIMENT.md).
- **What failed (as claimed)**: the 149× speed advantage comes from prototype COMPRESSION and ROUTING, not from rotations making computation faster; the prototype index trades away retrieval detail; the rotations acted as orthogonal coordinate transforms — the SEMANTIC navigation advantage is not yet shown; the benchmark is small and not a comparison against the fastest retrieval systems.
- **Named reason**: claim-strength honesty — the mechanism measured is not the mechanism named in the theory.
- **Evidence**: BODIES_EXPERIMENT.md caveats recorded verbatim; 0.190 ms routing, 11.9 KB vs 2.30 MB.
- **What would close it**: a navigation-shaped task where rotation structure beats flat routing — the semantic-navigation experiment the theory predicts.
- **Status**: **OPEN**.

### F-032 · the prior-art sweeps have holes — both of them
- **Experiment**: PRIOR_ART.md sweep + the object-centric addendum (bba0ca2; ARCPOSIUM L9).
- **What fails**: first sweep — abstract/page-level reads only, no patent search, commercial answer engines unchecked, the fleet corpus lane down (connection refused, :8498), NARS evidence from the OpenNARS README not primary texts, SWE-navigation prior art not swept. Second sweep — the object-centric lineage rows are graded from review-level summaries, primaries unread.
- **Named reason**: method honesty — novelty claims are graded to the evidence actually gathered, and both sweeps say so in their own documents.
- **Evidence**: PRIOR_ART.md §Method note and §Residual gaps; §Addendum 12-09 provenance note.
- **What would close it**: the primary-source pass before any camera-ready; re-grade every NOVEL-ADJACENT/CLOSE verdict against full texts.
- **Status**: **OPEN** (a process debt with a named deadline: camera-ready).

---

## Summary 1 — the failure classes

| Class | Count | Entries | The shape |
|---|---|---|---|
| **Vocabulary gaps** | 9 | F-001, F-002, F-003, F-004, F-005, F-008, F-013, F-029, F-030 | The transformation the task needs has no operator/word yet; the M13 law then refuses instead of guessing. Widening the vocabulary measurably helps (0/3 → 6/10 → 8/10 on rerun) but plateaus — F-004's 0/10 is the measured ceiling of widening alone. |
| **Representation gaps** | 6 | F-012, F-018, F-020, F-023, F-028, F-031 | The structure cannot carry the distinction even with the words: no context variable for the storm, no source identity for the battery collision, no sense split for FROM, no verified-edge channel. These are the deep ones — vocabulary work cannot fix them. |
| **Discovery-threshold artifacts** | 5 | F-010, F-011, F-021, F-022, F-027 | The gates' discipline (reproduce-every-pair, cohesion floors, earn-your-organ) produces the failure's shape: 329 loud refusals, verb churn, under-discovery at 70% coverage, and the all-pairs criterion that real English's hub structure defeats. |
| **Evaluation / experiment artifacts** | 12 | F-006, F-007, F-009, F-014, F-015, F-016, F-017, F-019, F-024, F-025, F-026, F-032 | The measurement, not the machine: no abstention channel in the scoring, burned eval splits, self-graded Brier, saturated file-hit, a supplied K, a benchmark-scale lift penalty, an IndexError in the harness, sweep holes. Each was named at the moment it was found. |

One implementation defect in the whole ledger (F-006, the arc_draw IndexError) —
and the repo's own convention held: it was counted as a crash, never disguised
as an abstention.

## Summary 2 — failures that CLOSED themselves via later work

- **F-001 (0/3)** → the drawing-operator vocabulary → **6/10** (1402232); wave-2 rerun **8/10**, no regressions (53ff5ff).
- **F-002 (4 wave-1 abstentions)** → wave-2's operators closed **2 of 4 exactly** (bounce_wave ← wave pattern; count_report ← frequency tally); the other 2 narrowed to named, narrower gaps (F-003).
- **F-006 (IndexError)** → the region_symmetry bounds fix (674e5f3).
- **F-014 (d1-2B 63.3%)** → serving gate replaced by the larger model with fixed few-shot exemplars (d48cbd9).
- **F-015 (0.5B 7.9% no-wall)** → tier-2 SFT + the brain switch (79f919a → d48cbd9).
- **F-016 (Brier 0.000 plateau)** → external calibration, Brier 0.137 vs 0.170 null (39a0d4f).
- **F-019 (supplied K)** → experiment 3's unsupervised K, verb 6 vs 6 exact (957e6b5).
- **F-025 (lift penalty +0.625 vs +0.676)** → replication lift parity +0.017 z [−0.009, +0.044], decoy-refusal 60/60, false bodies 0.00 (2a620bd).
- **F-028 (rotation one-to-many)** → the graph layer's destination resolution + the family law (9974630).
- **F-007 (abstention forbidden by the rules)** → the abstain-inward / emit-outward / disclose split (COMPETITION_PLAN §4).

## Summary 3 — the OPEN registry, ranked by research value

1. **F-011 — the real-English null with a mechanism (0/42 survive; hub nouns).** The discovery half of the thesis lives or dies here (ARCPOSIUM F2). The next lever (operator-typed records) is named and unproven. Twice-null with a mechanism is the most scientifically valuable negative in the repo.
2. **F-008 — ARC-AGI-2's designed axes (2 MISSING, 1 PARTIAL).** Symbolic interpretation and contextual rules are paradigm questions, not engineering; the two declared survey-class probes (color-canonicalization, subset-rule) would measure whether the gaps are one operator wide or paradigm-wide — exactly what M3 needs before any vocabulary is built.
3. **F-020 — the storm visible in the structure.** The owner named it first, and rightly: the causal gate wins (decoy refused at +0.000) while the representation still carries the common cause as contamination across all 8 noun sources. A context variable at the organ layer is the next experiment, and it would likely close F-024 (the battery collision) with the same lever.
4. **F-022 — the 329 refused fragments.** A population this size is either the discipline's cost or a recall hole; nobody has measured which. A recall-vs-floor sweep closes it.
5. **F-004 — 0/10 fresh structural tasks.** The honest shape of the ARC problem: vocabulary widening has a measured ceiling.
6. **F-005 — composition 0/2 on expansion.** Depth-3 vs vocabulary, undecided; the A/B + depth-4 re-run decides it in one pass each.
7. **F-021 — verb churn at the floor.** Threshold hysteresis is the candidate fix; the 3-seed stability gate already exists to judge it.
8. **F-012 — real-data organ discovery refuses.** The synthetic/real split (L5) is the paper's largest limitation; the Lappy-telemetry spine is the existing instrument.
9. **F-017 — the SWE ceiling.** Exact-patch 0/23 both arms and 0 nav-only wins bound navigation's value honestly; memory-fresh repos would discriminate.
10. **F-013 — function walls twice admitted, never effective.** Per-case diagnosis exists; the no-docstring gap law relaxation is named.
11. **F-029 — sky sense collapse (7 silent false joins).** The operator vocabulary is coarser than English; sense-split records are the named lever.
12. **F-026 — the two-window restructure constraint.** Streaming self-restructure is the architecture's strongest untested claim; the ACT 4 control is ready to judge it.
13. **F-030 — star discovery from raw language untested.** Grounding learned from journeys (cd4faea) stops one step short of discovering the stars themselves.
14. **F-003 — the two built-but-refused wave-2 operators.** Narrow named gaps (axis-cell texture; weave spill/hole) — solvable operator work, lowest uncertainty on this list.
15. **F-027 — coverage-dependent under-discovery.** The honesty is the point; the coverage ladder would turn a caveat into a curve.
16. **F-018 — mined edges 27% rediscovered.** Verification channel for proposals; schema is the mitigation, not a solution.
17. **F-009 — the burned ARC-1 eval split.** Managed by discipline; unrecoverable as a hold-out.
18. **F-031 — semantic-navigation advantage not shown.** The theory predicts it; no experiment has looked.
19. **F-010 — the first real-English null.** Superseded by F-011's mechanism, kept for the trajectory.
20. **F-032 — prior-art sweep holes.** A process debt with a camera-ready deadline.

---

*Every entry here is load-bearing: refusals are counted, near-misses are named
with their nearest-miss evidence, crashes are never dressed as abstentions, and
negatives carry the same commit ceremony as positives. That is the culture this
registry exists to preserve.*
