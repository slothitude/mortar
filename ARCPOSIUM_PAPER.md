# ARCPOSIUM PAPER — STRUCTURED DRAFT

2026-12-09. Ideas-track submission skeleton. Status: argument fully formed,
prose passages marked `[EXPAND]` where the skeleton compresses. Every factual
claim cites its file and commit. No claim outruns its citation; where the
evidence is weak or negative, the draft says so in the same breath.

Submission lane: ARC Prize paper track — "ideas matter more than raw score"
is the stated criterion (COMPETITION_PLAN.md §3; 2025 announcement). This
draft is written to that criterion: the contribution is the architecture's
honesty contract and the measurement discipline around it, not the score.

---

## 1. TITLE AND ABSTRACT

### Title

**The Answer That Cites Its Wall: Honest Silence as a Structural Guarantee
in a Zero-Model Answer Path**

Alternates (keep for the submission form):
- "Honest Silence Is a Structure, Not a Score"
- "Mortar: Retrieval-Native Answering with No Model in the Answer Path"

### Abstract (as it would be submitted)

Mortar is a question-answering system that generates no text. Every answer is
retrieved verbatim from pre-built phrase walls by BM25 rank, admitted by a
query-relative term-coverage gate, and returned in under a millisecond on
CPU; when the gate fails, the system's answer is silence — not because a
confidence threshold was tuned low, but because no answer exists on the wall
to give. We make three claims at the strength the committed evidence
supports. First, a complete answer path with zero model components is
workable: routing, recall, gating, traversal, temporal projection and audit
all run without a learned component in the loop (the optional 4B stitcher
smooths joints only, facts preserved exactly; full reply <1 ms without it,
33.9 µs keyed wall reads at fleet scale; README.md §The numbers, commit
eb0334a). Second, honest silence can be a structural property of the answer
mechanism rather than a calibration on a generator — the coverage gate makes
refusal the mechanical outcome of a weak lookup, a design contract rather
than a knob (README.md Law 3; PRIOR_ART.md §Watson for the contrast). Third,
the discipline wrapped around this path is itself a contribution: candidate
rules discovered from raw evidence under a reproduce-every-pair-or-no-rule
law (12/12 predictions true, false-discovery rate 6.9%, commit ea65202);
causal strength admitted only under do-operator control, where a decoy
common-cause collapsed 0.260 → 0.024 while the true cause held (c0bc932);
and projector confidence graded for the first time against held-out external
reality, beating the base-rate null (Brier 0.137 vs 0.170, thresholds frozen
pre-scoring, 39a0d4f). The discipline's honest negatives are reported as
results: rule discovery on real English text is null at current scale, with
the failure mechanism identified (a9fca29); a small trained verifier was
rejected at 63.3% and replaced (6d6bf6a). An ARC-AGI probe — 6/10 on
training tasks with 4 abstentions that name their exact gaps (1402232) —
exposes the paper's central tension: competition scoring forbids abstention
outright, forcing honest systems to abstain inward while emitting best-guess
grids outward. That rule, we argue, is itself a finding: scoring regimes
that price a blank identically to an error have no honesty channel, and the
field's dominant architecture is the one that regime selects for.

*Length check: fits a one-page abstract; trim the numbers parentheticals at
submission per the venue's style.*

---

## 2. THE PROBLEM: GUESSWORK IS STRUCTURALLY DISHONEST

### What we claim

A generated answer cannot cite its wall, because no wall exists. The failure
of current QA systems to be honest is not a calibration problem and not a
prompting problem; it is a property of the mechanism. Any system whose
output is synthesized token-by-token has, at the moment of emission, no
boundary between what was retrieved and what was invented — provenance is
attached after the fact, to a sentence that was not built out of the sources
it cites.

### The argument

1. A transformer's answer is a soft lookup whose weights are learned and
   whose output is generated. The computation is retrieval-shaped — query·key
   scores a memory, weights pick what matters (README.md §The thesis) — but
   the output projection is generation, so the result is a new sentence, not
   a located one.
2. Post-hoc citation cannot repair this: verifying a generated sentence
   against sources is checking an artifact after manufacture. The audit
   trail is reconstructive, not constitutive.
3. Selective prediction — the field's standard honesty answer — layers an
   abstention knob on top of the generator. The goal is established research
   agenda; the mechanism remains a threshold on a system that always has an
   answer to give (PRIOR_ART.md §Selective prediction, verdict OVERLAPPING).
4. Empirical echo from our own build: a 0.5B-class verifier judged as the
   serving gate measured 7.9% no-wall hallucination with real candidates
   (79f919a), and a d1-2B verifier scored 63.3% and was rejected in favor of
   few-shot exemplars in a larger model (6d6bf6a) — small models asked to
   judge generation inherit generation's failure modes rather than fixing
   them.
5. Therefore the alternative worth testing is not better calibration of a
   generator but removal of the generator: an answer path in which the only
   possible outputs are (a) located wall text that carries its provenance
   inherently, or (b) nothing.

`[EXPAND: 1-2 paragraphs on why this matters now — RAG as the mainstream
compromise still feeds a generator (kNN-LM, RETRO: the retrieved content is
conditioning, the output is tokens; PRIOR_ART.md §7), and the hallucination
cost of that design is the field's standing embarrassment.]`

---

## 3. THE ARCHITECTURE

### 3.1 The zero-model answer path

The path is: ask → tense router → wall → BM25 rank → term-coverage gate →
(optional stitcher) → audit trail. Each tier does exactly one job
(README.md §The tiers):

| Tier | Job | Note |
|---|---|---|
| Tense router | dispatches past→ledger, future→Monte Carlo, present→walls | commit c69379c |
| The wall | recalls pre-written signposts keyed by object; SQLite FTS5, mmap'd, SSD-resident | eb0334a |
| BM25 | routes by term match, zero training | eb0334a |
| Coverage gate | accepts only walls that cover the query's words; weak lookup → silence | Law 2, README.md |
| The graph | traverses first-class edges with validity conditions where words don't reach | 65d8c66 |
| The stitcher | optional 4B smoothing of joints only; facts preserved exactly | README.md |
| Ledger | sequences events; happens-before; the log IS the history | 84df92b |
| Monte Carlo | projects N counterfactual ledgers; the future as distribution | 3712de8 |
| Audit | the cognitive ledger: walls probed, evidence selected, gates fired, unknowns named | 1d357e7 |
| Appetite + teacher | refusal clusters become work orders; teacher mines provenance-tagged patches | 79ea6b9, b33912f, 7b669d1 |

Measured (all README.md §The numbers unless noted): full reply <1 ms
(decider µs + keyed read 33.9 µs + stitch µs); keyed wall reads 33.9 µs at
fleet scale, hot-set skewed 9:1; wall build 265k patches/s at 0.21 KB/patch
→ 10M patches ≈ 2 GB on SSD; untrained routing 90.0% on the 80-case gate
bench with 13 walls, exactly at gate (history 98.5% pre-V5 → 95.6% V5 anchor
→ 90.0% after the git wall re-admission — the number moves as the fleet
grows and is reported at each state); coverage gate 96.7% vs a 50% rank
floor, balanced at scale. Python stdlib only (README.md footer).

Claim strength: "zero model components in the answer path" is exact for the
core loop (BM25 + coverage check over pre-written walls). Watson needed
hundreds of learned scorers; kNN-LM/RETRO need the embedding model that
defines their keys; ACT-R needs learned activation (PRIOR_ART.md §The
honest verdict, item 1). The stitcher and the teacher are model-touching and
are outside the core loop by design — the stitcher is optional and
fact-preserving, the teacher runs at wall-build time, never at answer time
(Speed law, README.md).

### 3.2 Honest silence as a structural guarantee

The coverage law: rank saturates on dense walls; query-relative coverage —
did the wall cover *your* words? — separates real lookups from near-wall
noise. Rank ranks, coverage accepts (README.md Law 2). When coverage fails,
the system returns a named refusal ("I have no signposts for that yet") and
the refusal becomes a growth signal for the appetite (README.md example
block; 79ea6b9).

The contrast that defines the claim: Watson *chose* silence by a confidence
threshold and still answered at low confidence when the game demanded
(Final Jeopardy "Toronto?????"); selective prediction tunes a knob. Mortar's
refusal is not a setting — there is no answer on the wall to hedge, so
silence is the mechanical outcome of a weak lookup (PRIOR_ART.md §Watson
difference c; PRIOR_ART.md §Selective prediction difference). This is the
paper's single most load-bearing sentence and the one a skeptical reviewer
will probe hardest; §9.1 gives the experiment that would kill it.

The V5 object-anchor closed a demonstrated hallucination class (constants
proof; bench-verified, adversarially spot-checked — README.md §The numbers).
Silence also had to survive its own verifier layer: the deployed gate now
runs a larger model with fixed few-shot exemplars after the small-verifier
rejection (d48cbd9, 6d6bf6a) — recorded as an honest negative in §4.

### 3.3 Provenance

Every signpost carries its source and confidence: `source=qwen4
confidence=teacher` vs `seed/curated` vs `miner/mined` — "stored" and
"true" stay visibly distinct, and answer behavior is byte-identical with
provenance on (7b11285). The audit trail (the cognitive ledger) records
question asked, walls searched, evidence selected, gates passed or refused,
conclusion, and what remains unknown (README.md §Three memories;
audit.py; 1d357e7). Provenance here is constitutive — the answer is the
located text and its trail together, not a generated sentence with
citations retrofitted.

`[EXPAND: one paragraph on why byte-identical behavior under provenance is
the right ablation — it shows the honesty layer costs the answer path
nothing.]`

### 3.4 Preposition space: the theory of what the walls hold

The walls are not a bag of text; they are coordinates in a space whose axes
are named, not learned (owner-endorsed 12-08; WORLD_MODEL.md §THE SPACE
ITSELF IS PREPOSITION SPACE; commit 2549a9e). Objects are points located by
prepositional coordinates; traversal is motion; the Ledger is the
trajectory log; Monte Carlo samples possible regions. Contrast with
embedding space: every coordinate has a word, every word has a check
(WORLD_MODEL.md, same section).

The P→N invariant: every preposition is a directional retrieval instruction
whose destination is a noun node — prepositions do not connect two
arbitrary objects; they point at a noun destination with the verb supplying
action context (WORLD_MODEL.md §THE P→N INVARIANT; commit 83f5702). Made
executable as relationship records — {subject, operator (9 typed
prepositions), object, valid_when, evidence, provenance, ledger_refs} —
resolving a record walks from the subject, follows the operator, arrives at
the destination's wall evidence, or fails honestly (records.py; 0a34e00;
7d128dd).

Earth and Sky are two navigation modes over ONE graph, not two databases —
physical relations (in/on/under/between) vs abstract relations
(about/for/of/according-to); edge types partition E as overlapping
classifications; navigation switches mid-walk within one sentence
(WORLD_MODEL.md §EARTH AND SKY — THE CORRECTION; commit cc566bf). The
overlap is earned, not asserted: 'from' is genuinely both classes (57d0af5).
Sky, probed as an algebra, is directed relation algebra — closure,
associativity, identity pass over 10,000 random tests; non-commutativity
and no universal inverse are intentional; Sky is not a metric space
(WORLD_MODEL.md §SKY VERDICT; sky_algebra 080d7cb; composition on the real
150-record wall preserved P→N with sense only partial — reported as such,
38fc454).

The rotation experiments are the theory's stress test and its honesty
exhibit (WORLD_MODEL.md §THE ROTATION EXPERIMENTS; commit 9974630): pure
rotation navigates between nouns and composes exactly, but FAILS one-to-many
— two destinations 0.518 units apart cannot both hold under a single
rotation, which is the mower hallucination in geometric form, and the graph
layer's destination resolution is the fix; Earth/Sky rotations do not
commute in 3D, confirming the measured non-commutativity (0.1281;
WORLD_MODEL.md §formal statement). Consequences adopted: the family law
(each preposition defines a family of rotations R_p(θ, c), context-determined
— never a fixed angle per preposition) and the prototype hypothesis (noun
positions derived from the stars by triangulation, never arbitrarily
assigned; WORLD_MODEL.md, same sections).

Positioning of the theory: Gärdenfors' Conceptual Spaces has the named axes
but no navigation; FrameNet has prepositions but as frame triggers; RCC-8
has spatial relations but not as language. "Nothing in the sweep models a
semantic space whose axes are the prepositions and whose traversal is
language" — the genuinely unclaimed piece (PRIOR_ART.md §defensible,
item 3).

### 3.5 The temporal law: Ledger vs Monte Carlo

Foundational rule: never confuse remembered reality with imagined
possibility. The past is the Ledger (what did happen; before = position, not
timestamp); the present is what the evidence currently supports,
continually reconstructed; the future is the Monte Carlo — P(W_{t+1}|L_t),
each trajectory a hypothesis, never a fact (README.md Law 5; WORLD_MODEL.md
§THE TEMPORAL LAW; commits 84df92b, 3712de8, 6d5219e).

Machinery is gated before it is trusted: the projector passed a 5/5
machinery benchmark — determinism, monotonicity, path soundness, degenerate
collapse, silence (mc_bench; 7ec3675). On a real physical system (Lappy
telemetry, streaming, honestly messy — out-of-order, gapped), all three M12
acceptance tests pass: historical reconstruction 5/5 position-cited from
ledger positions only; causal investigation with the do-effect measured at
−1.000 on real interventions, sequence-vs-causation visible in the audit;
prediction verified against later observation (README.md §The numbers;
82b23c9; 22894a8; f2bcff6). The Brier 0.000 from the same period is
explicitly recorded as an honest plateau artifact — self-consistency, not
accuracy (README.md M12 row caveat; ff75442).

### 3.6 The bottom-up layering: WORLD → AIR → BODIES → LANGUAGE

The corrected layering (owner-adopted 12-09; commit e7115f8):
WORLD (observations produce evidence) → AIR (the population of free organs
— distinctions discovered from observations, floating unbound, each known by
its evidence signature) → BODIES (organs bound into coherent assemblies by
recurring interaction, proven by prediction and by the do-operator's
common-cause control) → LANGUAGE (names and navigational signals pointing
into the world). Nouns and verbs are linguistic roles — a noun names a
body, a verb names a binding — not the definition of the medium; language is
the last layer, not the container (WORLD_MODEL.md §AIR — THE CORRECTION).
The correction itself is on the record: an earlier line ("AIR = nouns +
verbs") was replaced as too shallow, and the repo carries both the mistake
and the fix — this is the culture §4 describes, applied to the design doc.

Measured under this layering:

- Organs as a function of observation time — the dynamic organ law,
  k_n(t) = argmin_k [prediction_error + complexity_penalty]: 3 hidden
  compartments recovered at full coverage via BIC; at 70% coverage the
  system honestly selected TWO, because the slow compartment had not yet
  earned discovery. "The system should not invent an organ just because we
  know one exists" (WORLD_MODEL.md §THE DYNAMIC ORGAN LAW; e1b9b58).
- Organs synthetic 7/7 (41acc62); on real data the result is honest refusal
  — confidence withheld, variation refused, 0 invented (8c4380f).
- Unsupervised action discovery: 8 recurring patterns from 4 hidden
  processes, no action names given (ARI 0.657; prediction RMSE 0.122 vs
  baseline 1.928); whether 8 clusters are 8 verbs or 4 verbs with
  parameters is decided by model selection per the dynamic organ law —
  never assumed from English (WORLD_MODEL.md §UNSUPERVISED ACTION
  DISCOVERY; 0dec5d2).
- Temporal entity discovery: 6/6 entities with zero labels — births and
  deaths discovered (E born at tick 100, F died at 120), prediction beats
  the noise floor (5d7e23b).

---

## 4. THE DISCIPLINE

The architecture is half the contribution. The other half is the set of
rules about how claims get made — without which §3 would be an unfalsified
demo.

### 4.1 Rules discovered from evidence, under a reproduction law

The composition RULES were hidden; the rule was DISCOVERED from raw edges
alone — 12/12 predictions true, false-discovery rate 6.9% (README.md §The
numbers; ea65202). This is one level above deduction-within-a-rule: the
earlier composition-discovery result recovered 25 withheld T = R∘S
relationships at 100% precision, degrading honestly under 20–30% missing
observations (17/25, 68% recall, 100% precision, 0 invented), but the
composition RULE itself was supplied — and the repo says so in the same
paragraph (WORLD_MODEL.md §COMPOSITION-DISCOVERY RESULT; d005601;
a3a10e5 for the 5/5 criteria: 4/4 held-out pairs, 0 invented, ambiguity
reported not forced, insufficiency reported).

### 4.2 The M13 law: reproduce every pair or there is no rule

A candidate rule must reproduce EVERY observed pair, else no rule exists —
the candidate is disposed of, not patched (README.md §ARC chapter, "M13
law"; COMPETITION_PLAN.md §2.1 "recurrence law"). The visible consequence:
on the ARC probe, 4 of 10 tasks abstained and each abstention names its
exact gap (1402232). The law's cost is paid visibly: the system reports
what it cannot do rather than rounding a partial fit up to a rule.

### 4.3 Do-operator controls: causation is earned, never assumed

Sequence ≠ causation is enforced structurally: the ledger establishes
order (observations); gates assert causation (rules); they are never
confused (README.md §Three memories, closing law). Causal strength is
admitted by intervention, not correlation: under do-intervention the decoy
common-cause (bell→gull) collapsed from weight 0.260 to 0.024 while the
true cause (valve→pressure) held — the confound kill (c0bc932; README.md
Neurion confound row). The same principle guards the drive system: hunger
and fixation PRIORITIZE behavior and NEITHER validates anything; density is
not truth — promotion from speculation to fact requires the do-operator or
the admission law, never intensity (README.md Law 6; 64411d7;
WORLD_MODEL.md §THE FIXATION LAW).

### 4.4 Held-out truth is never self-graded

The projector's confidence was graded against held-out external reality for
the first time as M14: 15 scenarios, 820 questions, thresholds frozen
pre-scoring, Brier 0.137 vs a 0.170 base-rate null — beats the null on real
data (39a0d4f; README.md M14 row). The design of that experiment is the
point: the earlier calibration bank scored Brier 0.000 and the repo itself
flagged it as a self-consistency plateau, not a win (ff75442; README.md M12
caveat) — the system's first calibration number was its least meaningful,
and the honest move was to say so and then build the external one. The
competition plan carries the same discipline into evaluation: one pass,
external scorer, no tuning after the fact; hold-out discipline is a
milestone with an exit gate (COMPETITION_PLAN.md §3 M5, ±3pp agreement
rule).

### 4.5 The abstention audit is part of the result

Abstentions are not suppressed; they are enumerated with their causes.
ARC: 4 abstentions naming exact gaps (1402232). Organ discovery on real
data: confidence withheld, variation refused, 0 invented (8c4380f).
Refusals are first-class audit lines ("gates passed or refused, what
remains unknown" — 1d3574e/1d357e7; audit.py). The abstention rate is
treated as a measured signal that ranks search budget, selects fallbacks,
and sizes reported confidence (COMPETITION_PLAN.md §4).

### 4.6 Honest negatives are recorded as results

The negative results are load-bearing evidence for the discipline:

- Real-English rule discovery is NULL at current scale — twice: rule_real
  found no rule-like structure in real records (ed3c525), and M15's 9,868
  clause-level records (graph 59×) still NULL, now with a mechanism: hub
  nouns concentrate chains; the discovery criterion rewards diversity real
  docstrings lack (a9fca29; README.md M15 row).
- The small verifier was rejected: d1-2B as gate scored 63.3%; crisp
  criteria are d1's game, exemplar judgment is not (6d6bf6a; README.md
  roadmap). The deployed gate is a larger model with fixed few-shot
  exemplars (d48cbd9).
- Function-granularity walls were admitted but did not move function-hit —
  recorded unchanged (f71a011).
- SWE Tier B/C file-level is saturated by the teacher model's training
  knowledge; the honest ceiling is stated rather than explained away
  (README.md SWE rows; 400ac72; b1e2ec5).
- The prior-art sweep's own method gaps are disclosed in the document:
  fleet search lane down, abstract/page-level reads only, no patent search,
  commercial engines unchecked (PRIOR_ART.md §Method note and §Residual
  gaps).

---

## 5. EVIDENCE TABLE

Every number with its commit. The paper's §5 expands each row to one
paragraph of method; the skeleton keeps the number-commit pairing exact.

| # | Claim | Number | Commit | File |
|---|---|---|---|---|
| 1 | Full reply, no stitch | <1 ms (decider µs + keyed read 33.9 µs) | eb0334a (initial build; numbers aligned 61f133e) | README.md §The numbers |
| 2 | Keyed wall reads at fleet scale | 33.9 µs, hot-set 9:1 | eb0334a / c399081 | README.md |
| 3 | Wall build | 265k patches/s; 0.21 KB/patch; 10M ≈ 2 GB SSD | eb0334a | README.md |
| 4 | Untrained routing on the gate | 90.0% current (13 walls, exactly at gate); history 98.5→95.6→90.0 | eb0334a; V5 anchor in f5d717f-era README | README.md |
| 5 | Coverage gate vs rank floor | 96.7% vs 50% balanced at scale | eb0334a | README.md; coverage.py |
| 6 | V5 object-anchor closed the constants-proof hallucination class | bench-proven, adversarially spot-checked | f5d717f (README canon) | README.md |
| 7 | tev1 verifier dataset | 7,200 lines, zero train/val leakage, three label kinds | eb0334a-era README; tier-2 SFT 79f919a | data/tev1_*.jsonl |
| 8 | Small-verifier hallucination measured | 7.9% no-wall with real candidates | 79f919a | tev1_tier2_eval.py |
| 9 | d1-2B verifier rejected | 63.3% tier-2 eval | 6d6bf6a | tev1_tier2.py |
| 10 | Monte Carlo machinery gate | 5/5 (determinism, monotonicity, path soundness, collapse, silence) | 7ec3675 | mc_bench.py |
| 11 | Neurion confound discrimination | decoy 0.260 → 0.024 under do; true cause held | c0bc932 | intervention.py |
| 12 | Composition discovery | 5/5 criteria; 4/4 held-out pairs; 0 invented | a3a10e5; result d005601 | composition_discovery.py |
| 13 | Rule discovery (rules hidden) | 12/12 predictions true; FDR 6.9% | ea65202 | rule_discovery.py |
| 14 | Temporal entity discovery | 6/6 entities, 0 labels; births/deaths found; beats noise floor | 5d7e23b | entity_persistence.py |
| 15 | Organ system, synthetic | 7/7 | 41acc62 | organs.py |
| 16 | Organ system, real data | honest: confidence withheld, variation refused, 0 invented | 8c4380f | organs_real.py |
| 17 | Dynamic organ law | 3 compartments at full coverage; honest TWO at 70% | e1b9b58 | discovery_validate.py |
| 18 | Action discovery, unsupervised | 8 clusters / 4 processes; ARI 0.657; RMSE 0.122 vs 1.928 | 0dec5d2 | (owner experiment, WORLD_MODEL.md) |
| 19 | M12 Phase 1, reconstruction | 5/5 position-cited over 122 real samples | 22894a8 | m12_reconstruction.py |
| 20 | M12 Phases 2–3 | all three acceptance tests PASS; do-effect −1.000 on real interventions | f2bcff6 | m12_causal.py, m12_prediction.py |
| 21 | External calibration (M14) | Brier 0.137 vs 0.170 base-rate null; 15 scenarios, 820 questions; thresholds frozen pre-scoring | 39a0d4f | calibration_truth.py |
| 22 | Self-consistent calibration (superseded as evidence) | Brier 0.000, honestly flagged plateau | ff75442 | calibration.py |
| 23 | Signpost provenance | stored vs true distinct; behavior byte-identical | 7b11285 | mortar.py, audit.py |
| 24 | Learning wire | refusal → teacher → 5 provenance-tagged patches → admitted → answered | b33912f; autonomy 7b669d1 | teacher.py |
| 25 | Real-English rule discovery | NULL (rule_real); NULL again at clause scale (9,868 records, graph 59×), mechanism: hub-noun concentration | ed3c525; a9fca29 | rule_real.py, clause_miner.py |
| 26 | SWE Tier A | file-hit 12/12 delta on home repo | 9eb9cd6 | swe_harness.py |
| 27 | SWE Tier B | fn-hit Δ+1 on external astroid; file-level saturated by Qwen4 training knowledge | 400ac72 | swe_astroid.py |
| 28 | SWE Tier C | fn-hit 61% vs 35% (23 tasks, 6 repos) | b1e2ec5 | tier_c.py |
| 29 | ARC foundation | 400 training tasks loaded; first honest attempt 0/3 | 6b90a7d | arc_loader.py, arc_adapter.py, arc_solve.py |
| 30 | ARC after drawing vocabulary | 6/10 honest; draw_line/spiral/symmetrize/extend/connect/component_recolor discovered per-task; 4 abstentions name gaps | 1402232 | arc_draw.py, arc_solve.py |
| 31 | Prior-art sweep | 10 systems + open sweep; Watson closest (verdict CLOSE) | bba0ca2 | PRIOR_ART.md |
| 32 | Competition rules reality | exactly-2-outputs; blank = wrong = 0; no partial credit | 03fd370 | COMPETITION_PLAN.md §4 |
| 33 | Fleet deployment | live, Lappy :8765, 26 domains, tense-dispatched, audit trails | c399081; d48cbd9 | serve.py |
| 34 | Rotation experiments | one-to-many FAILS pure rotation (destinations 0.518 apart); Earth/Sky don't commute in 3D | 9974630 | rotation_prototype.py |
| 35 | Earth/Sky overlap law | 'from' genuinely both operator classes | 57d0af5 | records.py |
| 36 | AIR correction | free-organs layering replaces nouns-and-verbs line | e7115f8 | WORLD_MODEL.md |

Notes on claim strength: rows 1–6 are the engineering core and are the
oldest, least-fancy numbers — the paper should lead with them because they
are the least impressive-looking and the hardest to dispute. Rows 12–18 are
synthetic-world results (see §8 limitation L8). Rows 19–21 are the
real-data spine. Rows 25, 8, 9, 22 are negatives and are cited *in the main
text*, not in an appendix (§4.6).

---

## 6. THE ARC POSITION: WHAT FORCED SUBMISSION DOES TO AN HONEST SYSTEM

### The rule, verbatim

"For each task, you should predict exactly 2 outputs for every test input
grid." / "If any of the 2 predicted outputs matches the ground truth
exactly, you score 1 for that task, otherwise 0." (COMPETITION_PLAN.md §1.4,
from the 2026 track page; 2027 rules not yet published — M0 is rules-watch.)

Consequences read carefully (COMPETITION_PLAN.md §4): there is no abstention
channel; a blank scores exactly as a wrong answer; there is no partial grid
credit (pixel overlap exists only as a supplementary diagnostic); the two
attempts are both visible to the scorer, so they should carry two different
hypotheses. Honest abstention is therefore FATAL as submission behavior.

### What Mortar does about it

The resolution is a split, and the split is the honest system's only legal
shape: **abstain inward, emit best-effort outward, disclose the rate.**
Internally the abstention law governs which fallback hypotheses fill the two
slots, ranks where the search budget goes, and sizes the confidence reported
in the writeup. Outwardly it never leaves a blank. "The honesty law governs
what Mortar claims, never whether it shows up" (README.md §ARC chapter).

### Why the tension is itself a finding

1. The scoring regime prices a declared "I don't know" identically to a
   wrong answer. A regime with no honesty channel cannot distinguish a
   system that knows the limits of its knowledge from one that does not —
   it actively selects for architectures that always emit, which is exactly
   the guesswork class §2 indicts.
2. Mortar's ARC probe makes the cost visible instead of hidden: 0/3 with a
   transform-only vocabulary, 6/10 after the drawing-operator vocabulary was
   discovered per-task, 4 abstentions each naming its gap (6b90a7d;
   1402232). Under the leaderboard rule, those 4 abstentions become 4
   certain zeros *as submission behavior* and 4 paragraphs of the paper *as
   measurement*.
3. The general form: any benchmark that scores binary exact-match with no
   abstention option converts an honest system's self-knowledge into pure
   score loss. A field that wants honest systems must either give abstention
   a price between right and wrong, or expect honesty to migrate inward —
   where it is invisible to the leaderboard and visible only in writeups.
   We are not asking for rule changes; we are reporting what the current
   rules cause.
4. Practical corollary we adopt: differences under ~5pp on a 120-task eval
   are noise (0.83pp per task) and are never claimed as progress
   (COMPETITION_PLAN.md §risks) — the same discipline applied to our own
   score trajectory.

`[EXPAND: brief note that the 2026 field context (91.25% winner,
compute-and-team scale; a 76M-param paper-track model at 35.69% public)
sets the realistic tier for this entry — the paper track is the primary
lane; COMPETITION_PLAN.md §1.2, §3.]`

---

## 7. RELATED WORK

Framing sentence for the section (the sweep's own verdict, quoted because
the paper must survive it, not avoid it): "A judge who knows this literature
will say: this is Watson's answer path plus a knowledge graph plus
Gärdenfors, assembled in 2026" (PRIOR_ART.md §THE HONEST VERDICT). The
section is organized as: closest relative first, then the lineage the
contribution is NOT claiming, then the delta that survives.

**Closest prior art — IBM Watson DeepQA (2011), verdict CLOSE.** Extractive,
no-generation answer path: candidates extracted from an external corpus,
evidence scored by parallel algorithms, confidence-gated silence. Watson is
the nearest neighbor on the core path (retrieve → score evidence → emit
stored text or stay silent), and Mortar cannot claim "first no-generation
evidence-scored answer engine" (PRIOR_ART.md §Watson). The delta, exactly
four items: (1) zero model components in the answer path — Watson's scoring
is a large ensemble of learned/statistical algorithms; (2) silence as a
hard structural guarantee rather than a confidence knob — Watson answered
at low confidence when the game demanded ("Toronto?????"); (3) the
preposition-space navigation theory (§3.4); (4) the temporal split
(Ledger/Monte Carlo), the do-operator promotion law, and the
appetite/teacher growth loop as a combined honesty architecture
(PRIOR_ART.md §defensible, items 1–4).

**Lineage the contribution does not claim (all verdicts from PRIOR_ART.md):**
- Retrieve-don't-generate is established: ACT-R declarative retrieval and
  SOAR SMEM (OVERLAPPING — activation is learned subsymbolics; silence is
  incidental, not a law; Soar's impasses trigger *more* reasoning, never
  refusal); case-based reasoning (NOVEL-ADJACENT — the intelligence is in
  adaptation, which Mortar refuses).
- Retrieval feeding a generator: kNN-LM, RETRO, Memorizing Transformers
  (OVERLAPPING — same store-and-retrieve machinery; in all three the
  retrieved content feeds tokens; none has a refusal gate).
- No-generation answering is 20+ years old as an idea: AskMSR (2002)
  (OVERLAPPING).
- Edge-labeled graphs of meaning: WordNet, ConceptNet, RDF (OVERLAPPING —
  the graph is old; the edge schema with validity condition + provenance +
  ledger refs + refusal is the delta).
- Named interpretable axes: Gärdenfors' Conceptual Spaces (NOVEL-ADJACENT —
  similarity theory only; no navigation, no ledger, no engine).
- Refusal under uncertainty: selective prediction / abstention, a live
  field (OVERLAPPING — the goal is established; the mechanism is a knob on
  a generator vs a structural gate on the lookup).
- FrameNet (NOVEL-ADJACENT — prepositions as frame triggers, not edge
  operators), RCC-8 (NOVEL-ADJACENT — formal geometry, never declines),
  blackboard systems (NOVEL-ADJACENT), NARS (NOVEL-ADJACENT — reasons under
  insufficient knowledge by inference, has no mechanism that withholds),
  copy-network/pointer-generator (NOVEL-ADJACENT — copying within a
  generator, the mirror image), expert systems (OVERLAPPING — deterministic
  + explainable, but they infer by firing rules rather than retrieve and
  traverse, and have no coverage law).

**The object-centric lineage — second review (12-09).** A second external
review swept the object-centric / world-model neighbors the first sweep did
not cover; the full rows live in PRIOR_ART.md §Addendum 12-09, and the
review's evidence level (summaries, primaries unread) is disclosed there —
the paper cites them as review-graded until the primary pass lands. What
the sweep found, in the order the paper uses them:

- **GLOM (Hinton 2021) — the ancestor.** Part-whole hierarchies via islands
  of agreement; explicitly an imagined, unbuilt system. Mortar is a small
  running implementation of the same wager's simplest corner.
- **Object-Centric Learning for Part-Whole Hierarchies (2026-11-30) — the
  direct baseline and the opening.** It reports bottom-up grouping as less
  reliable and its learned hierarchies as inconsistent with true
  part-whole structure. This is the strongest published evidence against
  the bottom-up law (§3.6), and the paper opens with it rather than around
  it: Mortar's answer is a designed control that passed on synthetic data
  (decoy 0.260 → 0.024 under do-intervention, c0bc932) plus honest refusal
  on real data (8c4380f) — a wager with a passing control, not a
  demonstrated refutation (see Baselines in flight, below).
- **FOCUS (2025)** — object-centric latent dynamics for robots: starts
  object-centric, no free-organ population. The object-first vs
  discovered-object contrast is the cleanest statement of what the AIR
  layer claims.
- **Cosmos (ICLR 2024)** — symbolic entities bound to interaction rules,
  but the symbols are VLM-given, not emergent from observations.
- **Active Inference (Friston et al.; Sept 2026 work)** — sampling for
  structure discovery + Bayesian model reduction: the nearest neighbor of
  §3.5's Monte Carlo discovery/revision processes, and where their formal
  grounding should come from.
- **Quick rows** — NARS (inference under insufficiency, §7 above),
  OpenCog Hyperon (atoms and rules by design), Sigma
  (architecture-first), Slot Attention (fixed-k feature-driven slots —
  the standard baseline), Capsule Networks (routing-by-agreement, the
  other ancestor).

The framing table the review used, with Mortar's column: what comes first —
the lineage gives objects/slots/symbols; Mortar starts from observations
and discovers free organs. What justifies an assembly — reconstruction
loss or feature similarity there; held-out prediction lift plus causal
intervention here. Where language lives — a grounding layer on a latent
space there; pointing into a discovered world, last layer not medium, here.
How past and future are represented — replay buffers and learned-dynamics
rollouts there; an append-only Ledger of positions and Monte Carlo
counterfactual ledgers whose trajectories are hypotheses, never facts,
here. How uncertainty is kept honest — calibrated confidence there;
provenance, admission gates and structural silence here.

**The thesis this lineage forces.** After both sweeps the contribution
statement is: the CONTRIBUTION IS THE COMBINATION — unsupervised reusable
units + dynamically formed bodies + causal false-association tests +
relational navigation + ledger reconstruction + probabilistic futures +
strict evidence classes. No single mechanism in that list is new, and the
review's own framing is the standard the paper adopts verbatim: *"it
remains to be demonstrated by the running implementation and independent
experiments."* The running implementation's side is §5; the independent
side is §9 and the baseline below.

**Baselines in flight (stated as in-flight, not as results).** The
decisive comparison — slot attention and plain bottom-up grouping on the
SAME common-cause test Mortar passes (c0bc932) — is running now. Its table
becomes the experimental section's centerpiece when it lands; until then
the paper claims no victory on the bottom-up wager, only the wager plus
the control that passed (cross-ref §9 F2, which is the falsification that
baseline would trigger).

**The defensible sentence** (PRIOR_ART.md, quoted verbatim in the paper's
related-work close): *Mortar is not a new type of AI; it is a new assembly —
a retrieval-native answer engine with no model anywhere in its answer path,
honest silence enforced by a coverage gate rather than a confidence knob,
and a preposition-space navigation theory no prior system offers.* Watson is
named as closest prior art and the no-generation lineage acknowledged up
front.

`[EXPAND: formal citations for Watson/DeepQA, AskMSR, ACT-R, SOAR, CBR,
kNN-LM, RETRO, Memorizing Transformers, WordNet, ConceptNet, Gärdenfors,
FrameNet, RCC-8, NARS, See et al. 1704.04368, selective-preservation
survey — the sweep ran at abstract/page level and says so; the paper's
bibliography is where that debt gets paid properly. PRIOR_ART.md §Method
note and §Residual gaps disclose what was NOT checked: patents, commercial
engines, SWE-navigation prior art.]`

---

## 8. LIMITATIONS

Brutally honest, in the order a reviewer would raise them. Each limitation
states what we cannot claim, not merely what is hard.

**L1 — Walls-bound recall, by design.** Mortar can only say what its walls
hold. Recall inside a world is bounded by wall coverage; fluency by the
stitcher; certainty by a threshold (README.md §Honest limits). Any claim of
open-domain competence is out of scope permanently, not temporarily.

**L2 — The real-English null.** Rule discovery has never succeeded on real
English text at committed scale. rule_real found no rule-like structure in
real records (ed3c525); M15's 9,868 clause-level records — graph size 59× —
still NULL, with a named mechanism (hub nouns concentrate chains; the
criterion rewards diversity real docstrings lack) but no fix (a9fca29). The
next lever is named (operator-typed records; README.md roadmap) and is
unproven.

**L3 — Operator vocabulary coverage is narrow and per-task.** The ARC
vocabulary is 5 transform ops + 10 drawing ops, discovered per-task under
the M13 law (1402232; COMPETITION_PLAN.md §2.2). ARC-AGI-2's designed
difficulty axes — symbolic interpretation, compositional rule chains,
contextual rule application — have never been tested; the composition
engine has never composed grid operators into chains. This is a research
gap, not an engineering one (COMPETITION_PLAN.md §3, gap 2). ARC-AGI-2 has
never been run at all: only a 400-task subset of ARC-AGI-1 training is held
(6b90a7d; COMPETITION_PLAN.md §2.2).

**L4 — Small samples, thin tails.** The ARC probe is 10 tasks (3 seed-42 +
7 seed-43, one pass, external scorer — 1402232). Each task on a 120-task
eval is 0.83pp; differences under ~5pp are noise (COMPETITION_PLAN.md
§risks). No trajectory claim in this paper should be read through noise;
none is.

**L5 — The synthetic/real evidence split.** Rows 12–18 of §5
(composition, rule discovery, entity discovery, organs, action discovery)
are synthetic-world results where the hidden structure exists to be found.
The real-data spine is M12 (Lappy telemetry) and M14 (external
calibration). The honest statement: discovery is demonstrated where
structure is planted; on real observations the system refuses rather than
invents (8c4380f) and has not yet discovered rules (a9fca29).

**L6 — Self-grading traps we know about.** The calibration bank's Brier
0.000 is self-consistency, not accuracy (ff75442; README.md M12 caveat).
SWE file-level metrics are saturated by the teacher model's training
knowledge, so the A/B cannot cleanly separate navigation from memorization
above Tier A (400ac72; b1e2ec5; README.md SWE rows).

**L7 — The stitcher and the verifier are models.** The zero-model claim is
exact for the core loop only. The stitcher is a 4B model (optional, joints
only, ~0.7 s when invoked), the serving-gate verifier is a larger model
with fixed few-shot exemplars, and the teacher asks Qwen4 at wall-build
time. The paper must never blur "no model in the answer path" into "no
models in the system" (README.md §tiers; d48cbd9; b33912f).

**L8 — Mined edges are proposals.** 27% in-world rediscovery measured;
traversal plus operator typing upgrade proposals to verified connections
(README.md roadmap). The graph layer currently runs on partially unverified
edges — the validity-condition schema is the mitigation, not a solved
problem.

**L9 — The prior-art sweeps have holes.** First sweep: abstract/page-level
reads only; no patent search; commercial answer engines unchecked; the
fleet corpus lane was down; NARS evidence is from the OpenNARS README, not
primary texts; SWE-navigation prior art not swept (PRIOR_ART.md §Method
note, §Residual gaps). Second sweep: the object-centric lineage rows are
graded from review-level summaries — primary sources unread
(PRIOR_ART.md §Addendum 12-09 provenance note). Both sweeps' novelty
claims are graded to that evidence and must be re-graded against primaries
before a camera-ready.

**L10 — Single-author, hobby-scale, days-old.** The repo is dated
12-08/12-09 across 92 commits. Everything here is reproducible from stdlib
Python on CPU, which is a strength; the corollary is that no result carries
institutional-scale validation, and none should be described as if it did
(git log; README.md footer).

---

## 9. WHAT WOULD FALSIFY THE THESIS

> **F1 STATUS (12-09): RUN — the kill condition is NOT met.** The
> gate-on/gate-off A/B (f1_ablation.py, commit d759a78, bench.py's exact
> case set and committed constants): gate ON 72/80 honest-score (59/65
> answerable accuracy, 13/15 refusal correctness, 2 hallucinations); gate
> OFF 7/80 (7/65 answerable, 0/15, 15 hallucinations — every
> should-refuse case became a wrong answer). 65 of 80 case rows differ,
> every one ON-pass → OFF-fail; gate-off never fixes a gate-on failure.
> **Silence buys correctness (+80.0 pts on answerable accuracy), not
> mere refusal.** F1 is closed as a live risk; it remains in this
> section as the falsification template.

The thesis, stated killably: *honest silence enforced structurally, on a
zero-model answer path, is a better shape for question answering than
generation with calibrated confidence — and the discovery discipline around
it (reproduction law, do-operator controls, external grading) is what makes
the system's claims trustworthy.* Each criterion below names the
observation, the experiment that would produce it, and what dies.

### F1 — The coverage gate is not load-bearing (kills §3.2, the core claim)

Observation: an ablated engine — coverage gate removed, best-BM25-rank wall
text always emitted — matches or beats the gated engine's answer accuracy on
the 80-case bench (route/honest/carry/big-wall classes; bench.py, eb0334a)
while abstaining less. Then honest silence buys refusal, not correctness;
the "structural guarantee" collapses into a tuned threshold with extra
steps, indistinguishable from selective prediction, and the Watson delta
(PRIOR_ART.md item 2) evaporates. The gate-on vs gate-off A/B on wall-less
domains is the cheapest decisive experiment in this paper and has not been
run as a formal ablation — it is scheduled as the paper's first revision
task.

### F2 — Discovery is pattern-matching over planted structure (kills §3.6, §4.1)

Observation: the M13-class results (rule discovery 12/12, entities 6/6,
composition 5/5) fail to transfer when the substrate is real observation
streams — real-English records, real telemetry — at workable scale. The
committed trajectory already points this way: synthetic 12/12 (ea65202)
against real-English NULL twice (ed3c525, a9fca29), with a mechanism but no
fix. If the named lever (operator-typed records) does not close the gap,
the thesis's discovery half — "rules are discovered from evidence, not
given" — is an artifact of synthetic worlds designed to contain that
structure, and §4.1 should be withdrawn or re-scoped to "deduction within a
supplied rule" (which the composition-discovery result honestly already
concedes; d005601). The first concrete instrument is the in-flight
baseline: slot attention and plain bottom-up grouping on the same
common-cause test (§7, Baselines in flight) — if they pass it too, the
control distinguishes nothing and the organ layer's justification must
come from elsewhere (e.g. the dynamic organ law's honest split at 70%
coverage, e1b9b58).

### F3 — Grounded generation closes the gap (kills §2's necessity claim)

Observation: a generative system produces wall-less answers whose every
claim survives answer-time verification against citable evidence, with
provenance checked before emission rather than after. Then the zero-model
path loses its uniqueness: it becomes one implementation of grounding, and
the honest-silence delta reduces to F1's question. We consider this the
most likely way the field defeats the thesis, and the paper should name it
before a reviewer does.

### F4 — The preposition-space theory fails as navigation (kills §3.4)

Observation: destination resolution WITHOUT the walkable graph matches the
graph's destination accuracy on the one-to-many cases that pure rotation
failed (destinations 0.518 units apart; 9974630) — i.e., the graph layer is
not the fix for the underdetermination, and the mower hallucination has
another cure. Or: P→N resolution fails on compound targets (prepositions
pointing at clauses), which the v2 schema types but has not been stress-
tested on (7d128dd; WORLD_MODEL.md §COMPOUND TARGETS). Then preposition
space is a descriptive vocabulary, not a mechanism, and §3.4's "genuinely
unclaimed piece" is unclaimed because it does not earn its keep.

### F5 — The abstention signal is decorative (kills §4.5, §6)

Observation: under forced submission, Mortar's internal abstention rate
does NOT predict which tasks fail — the tasks it abstains on succeed at the
same rate as the tasks it answers. Then the abstention audit measures the
system's self-image, not its performance; the §6 finding ("abstention is
load-bearing inward") collapses, and the honest-readiness claim reduces to
the F1 question again. The check is cheap: correlate per-task abstention
with per-task outcome across the ARC probe and the planned M1/M2 full-set
runs (COMPETITION_PLAN.md §3).

### F6 — External grading stops beating the null (kills §4.4's trajectory)

Observation: on the next external calibration round, the projector's Brier
fails to beat the base-rate null (0.170-class) on held-out reality, or
beats it only within the noise the 15-scenario sample cannot resolve. Then
M14 (39a0d4f) was a favorable draw, the temporal law's projection machinery
carries no verified information advantage, and §3.5 must be downgraded to
machinery-with-a-passing-benchmark.

`[EXPAND: one closing paragraph — the paper's claim to a hearing is not
that these six cannot happen, but that the system is built so that each of
them, if true, is discoverable from its own ledger: refusals are counted,
rules must reproduce every pair, confidence is graded externally, and
negatives are committed with the same ceremony as positives.]`

---

## APPENDIX A — SOURCE MAP

| Paper section | Primary files | Key commits |
|---|---|---|
| §2 Problem | README.md, PRIOR_ART.md | eb0334a, 79f919a, 6d6bf6a, bba0ca2 |
| §3.1 Path | README.md, mortar.py, bench.py | eb0334a, 61f133e, c69379c, d48cbd9 |
| §3.2 Silence | README.md laws, PRIOR_ART.md | f5d717f, bba0ca2 |
| §3.3 Provenance | mortar.py, audit.py | 7b11285, 1d357e7 |
| §3.4 Preposition space | WORLD_MODEL.md, records.py | 2549a9e, 83f5702, 7d128dd, cc566bf, 57d0af5, 9974630, 080d7cb, 38fc454 |
| §3.5 Temporal law | WORLD_MODEL.md, ledger.py, mc.py | 84df92b, 3712de8, 7ec3675, 82b23c9, 22894a8, f2bcff6, ff75442 |
| §3.6 Layering | WORLD_MODEL.md, organs.py | e7115f8, e1b9b58, 0dec5d2, 41acc62, 8c4380f, 5d7e23b |
| §4 Discipline | README.md, rule_discovery.py, intervention.py | ea65202, a3a10e5, d005601, c0bc932, 64411d7, 39a0d4f, ed3c525, a9fca29, 1402232 |
| §5 Evidence | README.md §The numbers | all row commits |
| §6 ARC | COMPETITION_PLAN.md, arc_*.py | 03fd370, 6b90a7d, 1402232, 3307d14 |
| §7 Related work | PRIOR_ART.md + §Addendum 12-09 | bba0ca2; addendum (this draft, review-relayed) |
| §8 Limitations | README.md, COMPETITION_PLAN.md | a9fca29, ed3c525, 400ac72, b1e2ec5 |
| §9 Falsification | bench.py, rule_real*.py, calibration_truth.py | this draft's own proposal |

## APPENDIX B — WRITING RULES FOR THE FULL DRAFT

Carried from the repo's culture, enforced on every `[EXPAND]` pass:
1. No claim without a §5 row; no §5 row without a commit.
2. Negatives are main-text, never appendix (§4.6 is the model).
3. Synthetics are labeled synthetics at first use (L5).
4. Watson is named in the abstract-adjacent text, not buried in related work.
5. No superlatives; the word "first" appears zero times outside the negated
   sentence in §7.
6. Every number keeps its caveat attached (90.0% travels with "exactly at
   gate"; 6/10 travels with "4 abstentions"; Brier 0.137 travels with
   "15 scenarios").
