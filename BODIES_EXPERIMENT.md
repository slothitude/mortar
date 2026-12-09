# BODY EMERGENCE — the synthetic closed loop (12-09, owner-run experiment)

## Experiment 2 — the corrected noun/verb model, with speed (12-09, owner-run)

16,000 observations from 8 hidden noun concepts × 6 hidden verb concepts;
each observation = noisy description embedding + associated event. The
learner clustered WITHOUT the individual labels (cluster counts supplied —
recorded as a gap, removed in experiment 3).

| Stage | Result |
|---|---|
| Noun organ discovery | **ARI 0.769** (noun embeddings overlap more — harder) |
| Verb organ discovery | **ARI 0.980** (verb patterns separate cleanly) |
| Noun–verb associations (lift, translated back to hidden labels) | Water*Flows 2.28 · Stone*Falls 3.69 · Bird*Flies 4.87 · Fish*Swims 4.96 · Wind*Moves 3.47 · Fire*Burns 4.77 |
| **The false body** | **Tree → Moves** — strong association, caused by a hidden storm moving tree AND boat. Intervention test: noun=tree vs noun=boat, storm identical → **0.000 difference in predicted movement probability → REFUSED** |
| Speed: full 12,000-embedding scan | 28.37 ms |
| Speed: prototype routing | **0.190 ms — 149× on CPU** |
| Memory: full embeddings vs prototype index + rotations | 2.30 MB vs **11.9 KB** (193×) |

Caveats recorded verbatim: the speed advantage comes from prototype
COMPRESSION and ROUTING, not from rotations making computation faster; the
prototype index trades away retrieval detail; the rotations acted as
orthogonal coordinate transforms in this benchmark — semantic navigation
advantage is not yet shown; the benchmark is small and not a comparison
against the fastest retrieval systems. Bodies were found from co-occurrence
with one subsequent intervention audit, not full causal discovery.

The structure uncovered: noun organs (descriptions + embeddings + evidence),
verb organs (descriptions + embeddings + transformations), emergent
noun–verb bodies (evidence-supported assemblies), Earth + Sky rotations as
two navigation operators over the shared structure.

**Next experiment (owner-directed)**: remove the supplied cluster counts;
natural-language descriptions instead of synthetic embeddings; organs
emerge over time; bodies grow, split and dissolve. "That's where Mortar
starts to become genuinely interesting: not just retrieving words quickly,
but discovering what the words point to and how those things behave."

---

# EXPERIMENT 1 — the transformation closed loop

## The result

End-to-end: raw numerical observations → discovered organs → composed
Earth/Sky navigation → bodies formed by causal intervention → a convincing
false body REFUSED. Known 4-dimensional linear world (deliberate control).
No identity, name, or ground-truth structure given to the learner at any
discovery stage.

| Stage | Result |
|---|---|
| Raw observations → transformation clusters | 6 patterns; **Adjusted Rand 1.000** vs ground truth (evaluation-only) |
| Earth / Sky rotation identification | +28.08° / −41.00° vs generated +28° / −41° — **blind structural selection** (strongest pair of disjoint rotation planes; no ground-truth matching — an earlier ground-truth-matching step was corrected out, revised held-out RMSE 0.001629) |
| Composition of discovered rotations | held-out **RMSE 0.0016** on 500 unseen states |
| Body 1: A → B | **BIND** — 0.488 nats predictive gain; target activity 36.1% → 3.9% under intervention |
| Body 2: C → D | **BIND** — 0.509 nats; target activity 40.8% → 4.1% under intervention |
| Candidate 3: E ↔ F | **REFUSE** — 0.612 nats, the *strongest observational relationship in the experiment*; intervening on E left F at 30.2% activity. A correlation-only system binds this pair. The intervention gate refused it. |

## What this closes (in the synthetic model)

Raw observations → transformations; unsupervised clustering; two
independent rotation planes; composition of discovered rotations; bodies
from causal relationships; common-cause rejection; unseen-composition
prediction.

## What remains unproven (honest)

Discovery from arbitrary real-world observations; automatic semantic
boundaries; bodies that grow/split/merge and return organs to Air;
language grounding through the two rotations; causal discovery when
interventions are expensive or unavailable. The world is 4-D and linear —
a deliberately controlled starting point.

## Doctrine refinement (owner, 12-09)

"Stop thinking of organs as things we have to define. Think of them as
transformations that keep reappearing in observations." — Air is the
population of DISCOVERED TRANSFORMATIONS; bodies are persistent,
causally-supported assemblies of those transformations; Earth and Sky are
the two navigation rotations; language supplies the signposts. (Recorded
in WORLD_MODEL.md, AIR correction.)

## Relation to the running lane

body_discovery.py (organ_pool/organ_binding/bodies) provides the
implementation layer and the BASELINE comparison (slot-attention-style
grouping + plain correlation clustering on the same common-cause test) —
the baselines are predicted to BIND the E↔F-style decoy; the intervention
gate refuses it. That comparative table is the measurable architectural
difference the review demanded.
